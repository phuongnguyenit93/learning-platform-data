# Ngôn ngữ truy vấn, dialect và ký tự cần thoát

## 1. Vì sao cú pháp truy vấn quan trọng trong Redis Search?

Redis là hệ thống dữ liệu khóa–giá trị, nhưng ứng dụng thường cần nhiều hơn việc đọc một khóa xác định. Chẳng hạn, một dịch vụ bán hàng muốn tìm sản phẩm có tên chứa `redis`, thuộc một danh mục, giá trong một khoảng, rồi xếp kết quả theo mức độ liên quan hoặc độ gần của vector embedding. Truy vấn tìm kiếm như vậy không phải `GET product:42`; nó cần **chỉ mục (index)** và **ngôn ngữ truy vấn**.

Redis Search cung cấp các lệnh như `FT.CREATE`, `FT.SEARCH`, `FT.AGGREGATE` và `FT.EXPLAINCLI` trên môi trường có khả năng Search. Các cú pháp dành cho **TEXT**, **TAG**, **NUMERIC**, **GEO** và **VECTOR** có dấu đặc biệt. Một ký tự có thể là dữ liệu người dùng trong ngữ cảnh này nhưng lại là toán tử trong ngữ cảnh khác:

- `|` biểu thị **OR** giữa các biểu thức hoặc các tag.
- `-` ở đầu biểu thức có thể là **NOT**.
- `@field:` xác định một trường được tìm kiếm.
- `[min max]` mô tả phạm vi số.
- `{tag}` mô tả bộ lọc TAG.
- `"..."` trong *query language* mô tả cụm từ.
- `=>[KNN ...]` mô tả truy vấn vector tìm hàng xóm gần nhất.
- `$name` tham chiếu tham số với `PARAMS` ở ngữ cảnh hỗ trợ.

Nếu ghép chuỗi truy vấn mà không hiểu ký tự đặc biệt, ứng dụng có thể **tìm sai**, trả quá nhiều kết quả, phát sinh lỗi parser hoặc tạo lỗ hổng chèn biểu thức tìm kiếm (*query injection*). Nếu thay `DIALECT`, cùng chuỗi truy vấn còn có thể được parse theo cách khác.

### Mục tiêu bài học

Sau khi hoàn thành, người học có thể:

1. Tạo một index nhỏ và thực thi truy vấn `FT.SEARCH` có TEXT/TAG/NUMERIC.
2. Sử dụng AND, OR, NOT, nhóm `(...)`, cụm từ `"..."` và bộ lọc theo trường.
3. Giải thích vì sao `DIALECT 1` và `DIALECT 2` có thể hiểu khác một biểu thức.
4. Phân biệt escape ở **Redis query parser**, ở **redis-cli/shell** và ở **Java String**.
5. Viết bộ lọc TAG chứa khoảng trắng, dấu gạch nối, dấu ngoặc hoặc ký tự `|` theo đúng ngữ nghĩa.
6. Dùng `PARAMS` và truy vấn KNN vector với byte blob đúng định dạng.
7. Xây query builder ở Java bằng allowlist và kiểm soát độ phức tạp của truy vấn.

## 2. Điều kiện tiên quyết: Search không đồng nghĩa Redis String

`FT.SEARCH` yêu cầu môi trường Redis có khả năng Search và một index đã được tạo. Tùy phiên bản, tính năng Search có thể được cung cấp bởi Redis Stack, module Search hoặc bản Redis tích hợp. Một Redis chỉ hỗ trợ các lệnh String/Hash cơ bản **không mặc nhiên** có `FT.SEARCH`.

Kiểm tra trong môi trường thực hành đã được cấp quyền:

~~~redis
PING
COMMAND INFO FT.SEARCH
COMMAND INFO FT.CREATE
~~~

Nếu lệnh chưa được hỗ trợ, hãy sử dụng instance Redis thích hợp với Search; đừng sửa cấu hình server production hoặc tự cài module khi không có quyền. Trong môi trường có ACL, việc không truy vấn được metadata/lệnh cũng có thể do thiếu quyền.

### RedisJSON khác với Search

RedisJSON giúp **lưu và thao tác tài liệu JSON theo path**. Redis Search giúp **lập chỉ mục và tìm qua nhiều tài liệu**. Hai tính năng có thể dùng cùng nhau, nhưng `JSON.GET key $.field` không phải truy vấn tìm hàng nghìn key có field trùng nhau; ngược lại, `FT.SEARCH` chỉ tìm trên những field **được schema index hỗ trợ**.

Trong bài này, ta chủ yếu dùng **HASH** cho ví dụ để tập trung vào cú pháp truy vấn, sau đó giải thích sự khác biệt khi lập chỉ mục JSON và VECTOR.

## 3. Bộ dữ liệu thực hành: một chỉ mục nhỏ có TEXT, TAG, NUMERIC

Trước tiên tạo một index cho namespace lab. Các lệnh dưới đây dành cho Redis có Search và dùng các khóa giả định chưa được ứng dụng khác sở hữu:

~~~redis
FT.CREATE idx:lab:catalog ON HASH PREFIX 1 lab:search:product: SCHEMA title TEXT brand TAG category TAG sku TAG price NUMERIC
~~~

Thêm bốn tài liệu HASH:

~~~redis
HSET lab:search:product:1 title "Redis Cache Handbook" brand "Acme Labs" category "data tools" sku "A-100" price 120
HSET lab:search:product:2 title "Redis Search Guide" brand "Acme Labs" category "data tools" sku "A-200" price 180
HSET lab:search:product:3 title "Java Performance Guide" brand "Book House" category "books" sku "B-300" price 220
HSET lab:search:product:4 title "Data Engineering Notes" brand "R&D|Lab" category "books" sku "C-400" price 90
~~~

Các field có vai trò khác nhau:

| Field | Loại trong index | Thao tác thường dùng |
|---|---|---|
| `title` | TEXT | Tìm từ, cụm từ, prefix, điểm liên quan |
| `brand` | TAG | Lọc đúng nhãn thương hiệu, có thể có dấu cách |
| `category` | TAG | Lọc danh mục, giá trị có thể nhiều từ |
| `sku` | TAG | Khớp mã định danh như `A-100` |
| `price` | NUMERIC | Điều kiện khoảng giá, so sánh số |

Trong **HASH**, field TAG mặc định có thể được tách thành nhiều tag theo **dấu phẩy**. Vì dữ liệu ví dụ không dùng dấu phẩy trong các giá trị brand/category/sku, mỗi field tương ứng một tag. Với **JSON**, không nên mặc định rằng dấu phẩy được tách giống HASH; việc tách tag phụ thuộc schema, `SEPARATOR` và kiểu dữ liệu được index.

Kiểm tra:

~~~redis
FT.SEARCH idx:lab:catalog "*" NOCONTENT LIMIT 0 10 DIALECT 2
~~~

Truy vấn `*` đơn lẻ ở đây có nghĩa lấy mọi tài liệu được lập chỉ mục; nó không cần tokenizer phân tích một từ cụ thể. `NOCONTENT` chỉ trả ID tài liệu và số lượng thay vì toàn bộ field, hữu ích khi kiểm tra index. Truy vấn toàn tập trên index lớn có thể tốn tài nguyên; hãy dùng prefix lab và `LIMIT` thích hợp.

### Không mặc định thứ tự kết quả

Khi không `SORTBY`, thứ tự của các kết quả không phải thứ tự tạo HASH, thứ tự key hay thứ tự ổn định được bảo đảm cho phân trang. Nếu cần phân trang chính xác và tái lập được, phải có chiến lược sắp xếp rõ ràng, đặc biệt khi dữ liệu thay đổi đồng thời.

## 4. Cú pháp cơ bản FT.SEARCH

Dạng tổng quát:

~~~text
FT.SEARCH index query [tùy chọn...] [DIALECT n]
~~~

Ví dụ:

~~~redis
FT.SEARCH idx:lab:catalog "redis" DIALECT 2

FT.SEARCH idx:lab:catalog "@title:redis" DIALECT 2

FT.SEARCH idx:lab:catalog "@price:[100 200]" DIALECT 2
~~~

- `index` là tên **chỉ mục Search**, không phải key của một sản phẩm.
- `query` là một **đối số chuỗi truy vấn**, có cú pháp parser riêng.
- `DIALECT 2` chỉ định cách parser diễn giải biểu thức cho lần gọi này.
- Những tùy chọn sau query như `RETURN`, `SORTBY`, `LIMIT`, `PARAMS` ảnh hưởng hình dạng kết quả, sắp xếp hoặc cách bind giá trị.

Nếu gõ trong `redis-cli`:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" RETURN 2 title price LIMIT 0 10 DIALECT 2
~~~

Toàn bộ biểu thức `@title:(redis cache)` phải được truyền thành **một argument**. Dấu nháy kép bên ngoài thuộc cách nhập lệnh trong CLI, còn dấu ngoặc bên trong thuộc cú pháp Search.

## 5. TEXT: token, AND, OR và cụm từ

Field `TEXT` thường được tách thành các từ (*token*) khi lập chỉ mục. Tìm:

~~~redis
FT.SEARCH idx:lab:catalog "redis" DIALECT 2
~~~

thường tìm tài liệu có token `redis` trong field TEXT được lập chỉ mục phù hợp. Đây **không** phải tìm một chuỗi con tùy ý của mọi byte trong HASH.

### AND mặc định giữa các từ

~~~redis
FT.SEARCH idx:lab:catalog "redis cache" DIALECT 2
~~~

Hai token cách nhau bằng khoảng trắng thường biểu thị **AND**. Tài liệu phải thỏa cả hai token theo phạm vi field đang được áp dụng. Điều này **không** đồng nghĩa hai từ phải đứng liền nhau đúng thứ tự.

### OR với dấu |

~~~redis
FT.SEARCH idx:lab:catalog "redis|java" DIALECT 2
~~~

Trả tài liệu khớp token `redis` **hoặc** `java`. Khi có nhiều AND/OR phối hợp, nên thêm dấu ngoặc để ý định rõ ràng:

~~~redis
FT.SEARCH idx:lab:catalog "(redis|java) guide" DIALECT 2
~~~

### NOT với dấu - phía trước biểu thức

~~~redis
FT.SEARCH idx:lab:catalog "redis -handbook" DIALECT 2
~~~

Tìm tài liệu khớp `redis` nhưng loại tài liệu khớp token `handbook` trong phạm vi tương ứng. Dấu `-` ở đầu một biểu thức được coi là toán tử **phủ định**, không nên được hiểu mặc định là dấu gạch nối trong tên sản phẩm.

### Cụm từ chính xác

Trong ngôn ngữ Search, dấu nháy kép **nằm trong nội dung query** dùng biểu diễn một phrase:

~~~text
@title:"Redis Cache"
~~~

Khi truyền qua CLI dưới dạng đối số có dấu nháy kép, phải escape dấu nháy **nội bộ**:

~~~redis
FT.SEARCH idx:lab:catalog "@title:\"Redis Cache\"" DIALECT 2
~~~

Điều này có thể khớp tài liệu có các token tương ứng trong thứ tự của cụm từ. “Cụm từ chính xác” trong full-text search vẫn chịu các quy tắc tokenizer, stemming, stopwords và cấu hình index; nó **không** nhất thiết là phép so sánh byte-for-byte như TAG hoặc Redis String.

## 6. @field: giới hạn phạm vi và cạm bẫy DIALECT

Biểu thức `@title:redis` chỉ tìm token trong field TEXT có tên alias `title`. Khi yêu cầu hai token **cùng nằm trong title**, viết:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

Điểm đáng chú ý: trong **DIALECT 2**, biểu thức:

~~~text
@title:redis cache
~~~

được hiểu gần với:

~~~text
(@title:redis) cache
~~~

Nghĩa là `redis` bị ràng buộc vào title, còn `cache` được tìm trong các TEXT field áp dụng mặc định. Nó **không** mặc nhiên có nghĩa cả hai token chỉ được tìm trong title.

Trong **DIALECT 1**, phạm vi field trước nhiều từ có hành vi khác; vì vậy chuyển dialect có thể làm kết quả thay đổi dù câu truy vấn không sửa.

**Quy tắc thực hành:** khi một trường phải chứa nhiều từ/điều kiện, luôn **nhóm rõ bằng `@field:(...)`**, thay vì trông cậy parser đoán phạm vi cho các từ đứng sau.

## 7. Dấu ngoặc và thứ tự ưu tiên: đừng dựa vào suy đoán

So sánh các ý định nghiệp vụ:

~~~text
(redis|java) guide
    => (redis OR java) AND guide

redis (cache|search)
    => redis AND (cache OR search)

-(redis|java) guide
    => NOT (redis OR java), đồng thời cần guide
~~~

Điều này đặc biệt quan trọng khi có các toán tử `-`, `~`, `|` và phrase. Một ví dụ khác biệt trong lịch sử dialect:

~~~text
-hello world
~~~

Ở **DIALECT 2**, `-` chỉ áp dụng vào `hello`, rồi AND với `world`. Ở **DIALECT 1**, phạm vi phủ định của mẫu trên khác và có thể loại cả cụm từ. Nếu muốn phủ định hai từ như một nhóm trong DIALECT 2, diễn đạt rõ:

~~~text
-(hello world)
~~~

Nếu muốn loại từng từ riêng biệt:

~~~text
-hello -world
~~~

**Không nên dùng cú pháp dễ mơ hồ trong những truy vấn liên quan quyền truy cập, lọc tenant hoặc chính sách dữ liệu.** Hãy dùng nhóm ngoặc và kiểm tra kế hoạch parse với `FT.EXPLAINCLI`.

## 8. Bộ lọc TAG: tìm khớp giá trị nhãn, không phải token TEXT

Field `TAG` dành cho điều kiện phân loại như `status`, `brand`, `category`, `tenantId` hoặc `sku`. Cú pháp:

~~~text
@field:{tag}
@field:{tag1 | tag2}
~~~

Ví dụ:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" DIALECT 2

FT.SEARCH idx:lab:catalog "@category:{books}" DIALECT 2

FT.SEARCH idx:lab:catalog "@category:{books | data tools}" DIALECT 2
~~~

Với DIALECT 2 và Redis Search tương thích, khoảng trắng **bên trong giá trị TAG có nhiều từ** có thể xuất hiện mà không cần escape từng dấu cách. Với dialect đời cũ hoặc Redis Search trước phiên bản có hỗ trợ, có thể cần `\ ` (backslash-space); đừng đem một bộ escaping duy nhất dùng cho mọi phiên bản.

### OR trong một TAG clause, AND khi lặp lại clause

~~~text
@category:{books | data tools}
    => category là books HOẶC data tools

@tag:{java} @tag:{redis}
    => tài liệu phải chứa cả tag java VÀ tag redis
~~~

Để tìm tài liệu có **tất cả tag**, có thể cần nhiều clause `@tag:{...}` khác nhau. Một clause chứa dấu `|` thể hiện lựa chọn **bất kỳ tag** trong danh sách, không phải yêu cầu tất cả.

### Chọn đúng loại trường

`@title:redis` là truy vấn TEXT; `@brand:{Acme Labs}` là truy vấn TAG. Một field trong schema khai báo là TAG không tự trở thành TEXT để truy vấn token riêng lẻ và ngược lại. Nếu cần cả tìm full-text và lọc exact, có thể thiết kế các alias/index field tương ứng trong schema.

## 9. NUMERIC: khoảng đóng, mở và giá trị vô hạn

Field `price` được index là `NUMERIC`. Cú pháp kinh điển:

~~~text
@price:[min max]
~~~

Hai đầu mút mặc định **bao gồm**:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 200]" DIALECT 2
~~~

Với bộ dữ liệu lab, điều kiện bao gồm sản phẩm giá 120 và 180. Nếu muốn loại mốc 100:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[(100 200]" DIALECT 2
~~~

Ký tự `(` đặt **trước giá trị min** nghĩa là đầu mút min **mở**. Muốn loại mốc max:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 (200]" DIALECT 2
~~~

Các ví dụ khác:

| Nhu cầu | Biểu thức |
|---|---|
| `price = 120` | `@price:[120 120]` |
| `price >= 120` | `@price:[120 +inf]` |
| `price > 120` | `@price:[(120 +inf]` |
| `price < 200` | `@price:[-inf (200]` |
| `100 <= price < 200` | `@price:[100 (200]` |

### So sánh kiểu mới trong một số bản Search

Một số phiên bản Redis Search đã bổ sung dạng `@price>=120`, `@price<200` hoặc `@price==120`. Đừng mặc định chúng hoạt động trên mọi deployment: cú pháp so sánh rút gọn phụ thuộc **phiên bản Search và dialect**. Với bài học cần tính tương thích, dạng `@price:[min max]` giúp thể hiện rõ logic khoảng giá.

**Không dùng quy tắc escape TAG cho số.** Dấu `-` trong `-inf` hoặc số âm ở vị trí số có ý nghĩa khác toán tử phủ định đứng đầu một biểu thức Search.

## 10. GEO: vị trí và đơn vị là một phần cú pháp

Khi index có field `GEO`, bộ lọc hình tròn thường dùng:

~~~text
@location:[longitude latitude radius unit]
~~~

Ví dụ minh họa (chỉ chạy nếu schema của index có `location GEO`):

~~~redis
FT.SEARCH idx:geo:stores "@location:[106.7 10.8 5 km]" DIALECT 2
~~~

Phải phân biệt thứ tự **kinh độ rồi vĩ độ**, bán kính và đơn vị như `m` hoặc `km`. Không lấy URL “lat,lon” rồi đưa thẳng vào truy vấn mà không kiểm tra thứ tự. Nếu tọa độ/đơn vị được nhận từ API, xác thực kiểu và miền giá trị trước khi tạo query.

Redis Search GEO là dạng truy vấn theo chỉ mục đã tạo, không phải lệnh `GEOSEARCH` trên một khóa Redis Geospatial thông thường. Hai API có mô hình dữ liệu, cú pháp và giới hạn riêng.

## 11. Tại sao dấu đặc biệt trong truy vấn không phải dữ liệu nguyên văn?

Xét giá trị SKU:

~~~text
A-100
~~~

Người dùng muốn tìm đúng SKU này, nhưng ký tự `-` trong ngôn ngữ Search có thể biểu thị phủ định. Nếu ghép thẳng:

~~~text
@sku:{A-100}
~~~

parser của TAG có thể đòi escape một số dấu câu. Tương tự, một tag có giá trị `R&D|Lab` chứa ký tự `|`, còn `|` là toán tử OR trong clause TAG.

Vì vậy phải phân biệt:

1. **Giá trị muốn tìm**: `A-100` hoặc `R&D|Lab`.
2. **Chuỗi query mà parser nhận**: chứa dấu gạch chéo ngược để đánh dấu ký tự literal.
3. **Chuỗi gõ trong redis-cli hoặc Java**: có thể cần thêm lớp escape để chuyển được ký tự `\` cho parser.

Không hiểu ba lớp này là nguồn gốc của hầu hết các lỗi “query chạy nhưng không ra đúng member” hoặc “đã escape mà vẫn sai”.

## 12. Escape trong TAG: tập ký tự cần chú ý

Trong clause TAG, nhiều dấu câu có thể ảnh hưởng parser. Theo cú pháp Redis Search, những ký tự thường cần escape khi muốn tìm nguyên văn gồm:

| Ký tự dữ liệu | Vì sao cần chú ý | Dạng đưa đến Search parser |
|---|---|---|
| `|` | Toán tử OR giữa các TAG | `\|` |
| `{` và `}` | Ranh giới clause TAG | `\{` và `\}` |
| `\` | Ký tự escape | `\\` |
| `$` | Ký hiệu tham số trong ngữ cảnh hỗ trợ | `\$` |
| `-` | Dấu toán tử/ngữ pháp | `\-` |
| `'` | Dấu câu có thể cần escape trong TAG | `\'` |
| `(` và `)` | Dùng để nhóm biểu thức | `\(` và `\)` |
| `[` và `]` | Có ngữ nghĩa trong cú pháp khác | `\[` và `\]` |

Đây là **danh sách dấu quan trọng để minh họa**, không phải đặc tả hoàn chỉnh cho mọi dialect/phiên bản. Quy tắc đầy đủ phụ thuộc **loại field, query grammar và client**. Với input tự do, ưu tiên dùng một hàm escape TAG đã được kiểm thử hoặc chỉ cho phép tập ký tự đơn giản theo schema.

### Ví dụ tìm SKU có dấu gạch nối

Chuỗi mà Redis query parser **phải nhận**:

~~~text
@sku:{A\-100}
~~~

Khi gõ trong `redis-cli` với **dấu nháy kép bao query**:

~~~redis
FT.SEARCH idx:lab:catalog "@sku:{A\\-100}" DIALECT 2
~~~

Ở đây `\\` trong chuỗi nhập CLI dùng để truyền **một** ký tự `\` thật sang query parser. Bản parser sau đó xem `\-` là dấu gạch nối literal trong tag, không phải cú pháp khác.

### Ví dụ tìm TAG chứa dấu |

Giá trị của `brand` là `R&D|Lab`:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{R&D\\|Lab}" DIALECT 2
~~~

Nếu bỏ escape và viết `@brand:{R&D|Lab}`, parser có thể hiểu đây là **hai lựa chọn TAG**, không phải một tên thương hiệu có ký tự pipe.

### Ví dụ TAG có khoảng trắng

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" DIALECT 2
~~~

Ở DIALECT 2 trên bản Search tương thích, **không bắt buộc escape dấu cách** giữa `Acme` và `Labs`. Điều này khác nhiều phiên bản cũ khi người học có thể thấy cú pháp `Acme\ Labs` trong tài liệu lịch sử.

## 13. Escape và tokenization của TEXT khác TAG

Redis Search TEXT dùng **tokenization**: nhiều dấu câu được dùng để chia từ, dấu gạch dưới có thể được giữ cùng token. Ví dụ:

~~~text
foo-bar.baz
~~~

trong TEXT thường được tách thành các token gần với:

~~~text
foo, bar, baz
~~~

Điều này có nghĩa một truy vấn:

~~~redis
FT.SEARCH idx:lab:catalog "@title:redis" DIALECT 2
~~~

là truy vấn theo token TEXT, không phải phép so sánh byte với toàn bộ value `title`.

### Escape dấu phân tách có thể ảnh hưởng token

Nếu thực sự cần coi một dấu phân tách như một phần của token tìm kiếm, cú pháp escape của TEXT có thể sử dụng `\`. Tuy nhiên, **escape query không thể tự làm thay đổi cách document đã được tokenized lúc lập chỉ mục**. Nếu tài liệu gốc được index thành nhiều token, việc escape ở phía query không bảo đảm tìm được một token literal vốn không có trong index.

Với mã SKU, email, định danh hoặc tên thương hiệu cần **exact match**, thường nên lưu thêm field **TAG** thay vì cố ép TEXT mô phỏng so sánh nguyên chuỗi.

### Unicode và tiếng Việt

Redis Search xử lý chuỗi UTF-8, nhưng tokenization, stopwords, stemming, biến thể dấu và ngôn ngữ có thể ảnh hưởng kết quả tìm kiếm tiếng Việt. Không tự khẳng định câu `"điện thoại"` luôn được phân tích thành cùng token trong mọi cấu hình. Nên:

- Đảm bảo dữ liệu và query cùng UTF-8.
- Thử với văn bản có dấu, không dấu, chữ hoa/chữ thường và các ký tự kết hợp.
- Xác định khi nào cần exact tag so với full-text.
- Cân nhắc normalizer riêng ở ứng dụng khi yêu cầu tìm không dấu, nhưng không làm mất dữ liệu gốc.

## 14. Ba lớp escape: query language, redis-cli và Java String

Ví dụ người dùng nhập:

~~~text
A-100
~~~

Ta muốn Redis Search parser nhận:

~~~text
@sku:{A\-100}
~~~

Nhưng khi đưa chuỗi trên qua nhiều môi trường:

| Lớp | Ví dụ | Giải thích |
|---|---|---|
| Giá trị nghiệp vụ | `A-100` | Giá trị cần khớp |
| Chuỗi do Redis query parser đọc | `@sku:{A\-100}` | Dùng backslash để giữ `-` literal |
| Lệnh gõ vào redis-cli với dấu nháy kép | `"@sku:{A\\-100}"` | CLI nhận `\\` rồi chuyển `\` cho Redis |
| Java source literal | `"@sku:{A\\-100}"` | Java compiler biến `\\` thành `\` runtime |
| Java runtime String | `@sku:{A\-100}` | Dữ liệu query thực gửi tới Redis |

Đặc biệt: *source Java literal* và *chuỗi gõ CLI* có thể trông giống nhau ở ví dụ này, nhưng do hai tầng parser khác nhau xử lý. Nếu lại truyền Java qua shell script, JSON HTTP hoặc một thư viện tự escape, có thể phát sinh **thêm lớp** escape.

### Lỗi escape hai lần

Nếu hàm escape TAG đã biến `A-100` thành `A\-100`, không nên gọi hàm đó lần thứ hai rồi gửi ra `A\\-100` ở **runtime query**. Kết quả có thể được hiểu là ký tự backslash literal và dấu gạch nối vẫn còn vai trò cú pháp.

Giữ API nội bộ rõ ràng:

~~~text
rawTagValue -> escapeTagOnce(rawTagValue) -> buildQuery -> execute
~~~

Không dùng một biến `query` vừa để chỉ “raw user input” vừa để chỉ “query đã escape”.

## 15. Đừng lấy quy tắc quote của shell làm quy tắc Redis

Trong Redis CLI tương tác, dấu nháy dùng để gom **toàn bộ truy vấn** thành một argument:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

Nhưng trong ngôn ngữ Search, `"redis cache"` ở **bên trong query** mô tả cụm từ:

~~~redis
FT.SEARCH idx:lab:catalog "@title:\"Redis Cache\"" DIALECT 2
~~~

Hai lệnh có ý nghĩa tìm kiếm khác nhau:

- `@title:(redis cache)`: token `redis` và `cache` cùng trong title, không nhất thiết liền nhau.
- `@title:"Redis Cache"`: phrase có thứ tự liền nhau theo quy tắc full-text.

Khi sử dụng bash, PowerShell, URL hoặc JSON HTTP, cách viết literal để truyền chính xác query còn phụ thuộc parser của **môi trường bên ngoài**. Không copy mù quáng cú pháp đã chạy trong một shell sang shell khác rồi cho rằng Redis nhận cùng số byte.

**Cách kiểm tra đáng tin cậy:** log hoặc inspect query runtime sau khi đã loại bỏ dữ liệu nhạy cảm; xác minh byte thực sự gửi cho Redis bằng test, không chỉ nhìn chuỗi trong source code.

## 16. Prefix, wildcard và fuzzy search có ký tự đặc biệt

Redis Search có những cú pháp TEXT linh hoạt:

~~~redis
FT.SEARCH idx:lab:catalog "@title:redi*" DIALECT 2
~~~

Hậu tố `*` có thể dùng cho **prefix matching** theo cấu hình/ngữ nghĩa Search. Nhưng không phải mọi wildcard đều có nghĩa SQL `LIKE '%x%'`, và chi phí truy vấn wildcard có thể tăng khi từ điển token lớn.

Trong một số phiên bản hỗ trợ wildcard pattern, có cú pháp dạng:

~~~text
w'foo*bar?'
~~~

Mẫu này nằm trong query và thường được đặt trong dấu nháy kép theo cú pháp tài liệu của Search. Ví dụ diễn giải:

~~~text
"w'foo*bar?'"
~~~

Nó có nghĩa tìm theo **mẫu token** chứ không phải tìm regex tùy ý trên mọi tài liệu.

### Fuzzy

Truy vấn fuzzy có thể dùng cặp `%`:

~~~redis
FT.SEARCH idx:lab:catalog "%rediss%" DIALECT 2
~~~

Đây là cơ chế tìm token gần giống theo khoảng cách chỉnh sửa và khả năng hỗ trợ của version; **không** đồng nghĩa truy vấn sẽ luôn trả sản phẩm đúng như ý người dùng. Prefix, wildcard, fuzzy, pure negative và truy vấn toàn tập có thể tốn CPU cao. Đặt giới hạn độ dài từ, số lựa chọn OR, `LIMIT`, timeout và kiểm soát quyền sử dụng.

## 17. Dialect là phiên bản ngữ nghĩa parser, không phải phiên bản Redis server

`DIALECT` chọn quy tắc phân tích cú pháp khi thực thi lệnh tìm kiếm. Ví dụ:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

Có hai lớp version cần phân biệt:

1. **Phiên bản Redis/Search**: quyết định những lệnh và tính năng được hỗ trợ.
2. **Query dialect**: quyết định cách parser hiểu một query và một số khác biệt về response.

Chúng không phải một. Một server có thể hỗ trợ nhiều dialect để tương thích truy vấn cũ. Nếu không chỉ định `DIALECT`, Redis Search sử dụng **default dialect** được cấu hình cho deployment, nên cùng một câu query trên hai môi trường có thể có hành vi khác nhau.

### Cách làm tốt cho ứng dụng

- Chọn dialect mục tiêu theo tính năng và phiên bản server đang chạy.
- Viết `DIALECT n` **tường minh trong truy vấn quan trọng**.
- Không thay đổi default dialect của cả hệ thống khi chưa rà soát ứng dụng khác.
- Khi nâng cấp Redis/Search, chạy bộ test truy vấn có đủ case TEXT, TAG, NUMERIC, JSON multi-value và VECTOR.

## 18. DIALECT 1 và DIALECT 2: ba khác biệt dễ gây lỗi

**DIALECT 1** là dialect lịch sử được nhiều hệ thống dùng vì tương thích. **DIALECT 2** được giới thiệu để làm rõ một số điểm ngữ pháp và là lựa chọn thường được chỉ định khi dùng vector search.

| Truy vấn | Ý nghĩa đáng chú ý ở DIALECT 1 | Ý nghĩa ở DIALECT 2 |
|---|---|---|
| `@name:James Brown` | Cách áp phạm vi field có thể bao cả nhiều từ | Chỉ `James` bị ràng buộc vào `name`; `Brown` tìm ở các TEXT field mặc định |
| `-hello world` | Phủ định có thể áp dụng cho nhóm từ rộng hơn | Chỉ phủ định `hello`, AND với `world` |
| `hello world | "goodbye" moon` | Quy tắc nhóm OR khác | Hiểu như hai nhánh lớn `hello world` OR `"goodbye" moon` |

Để chủ động tránh khác biệt:

~~~text
@name:(James Brown)
-(hello world)
(hello world) | ("goodbye" moon)
~~~

**Không nên suy rằng mọi truy vấn DIALECT 1 và DIALECT 2 đều khác nhau**; nhiều query đơn giản tương đương. Nhưng các query phụ thuộc độ ưu tiên toán tử hoặc phạm vi field cần được kiểm thử trước khi đổi dialect.

### DIALECT 2 và khoảng trắng trong TAG

Với Redis Search phiên bản tương thích, `DIALECT 2` cho phép:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" DIALECT 2
~~~

thay vì buộc escape khoảng trắng theo quy tắc cũ. Dù vậy, những dấu cú pháp như `|`, `{`, `}` và `\` vẫn cần chú ý khi chúng là một phần literal của tag.

## 19. DIALECT 3, DIALECT 4 và tương thích phiên bản

Các dialect đời sau có những thay đổi đáng chú ý:

- **DIALECT 3**: gắn với khả năng trả các thuộc tính đa giá trị từ JSONPath ở dạng **JSON chứa nhiều giá trị**, thay vì chỉ một scalar đại diện. Điều này ảnh hưởng trực tiếp cách Java parse response của `FT.SEARCH`.
- **DIALECT 4**: được giới thiệu với các tối ưu về **sắp xếp/truy vấn** trên những phiên bản Search hỗ trợ.

Tài liệu Redis Open Source mới cho Redis 8 ghi nhận **DIALECT 1, 3 và 4 ở trạng thái deprecated**, dù một số vẫn tồn tại để tương thích, và **DIALECT 1 vẫn có thể là default**. Không hiểu “deprecated” là “lệnh đã bị xóa ở mọi instance”; kiểm tra sản phẩm/phiên bản được vận hành và kế hoạch tương thích.

Không tự động “nâng tất cả truy vấn lên DIALECT 4 cho nhanh hơn” hoặc “dùng DIALECT 3 chỉ vì số lớn hơn 2”. Dialect là **hợp đồng về cách parse và một số hình dạng dữ liệu**, không phải một thang tốc độ đơn giản.

### Ví dụ khác biệt multi-value khi tìm trên JSON

Giả sử index JSON:

~~~redis
FT.CREATE idx:lab:json-tags ON JSON PREFIX 1 lab:search:article: SCHEMA $.authors[*] AS author TAG

JSON.SET lab:search:article:1 $ '{"authors":["An","Binh"],"title":"Redis"}'
~~~

Khi truy vấn với `RETURN 1 author`, hình dạng giá trị được trả trên phiên bản hỗ trợ multi-value có thể khác giữa dialect cũ và `DIALECT 3`; ở dialect hỗ trợ trả mọi match, trường có thể là chuỗi JSON mô tả **mảng các giá trị**, không phải một String tác giả đơn lẻ. Hãy viết test response shape trước khi nâng cấp dialect hoặc Java mapper.

## 20. FT.EXPLAINCLI: xem Redis hiểu query như thế nào

Khi kết quả khác kỳ vọng, đừng đoán bằng mắt. Công cụ giải thích kế hoạch truy vấn:

~~~redis
FT.EXPLAINCLI idx:lab:catalog "@title:redis cache" DIALECT 2

FT.EXPLAINCLI idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

Hai kết quả có thể cho thấy **phạm vi field khác nhau**. Có thể thử một truy vấn theo dialect khác khi server hỗ trợ:

~~~redis
FT.EXPLAINCLI idx:lab:catalog "-redis cache" DIALECT 1
FT.EXPLAINCLI idx:lab:catalog "-redis cache" DIALECT 2
~~~

`FT.EXPLAINCLI` giúp xem biểu thức parser tạo ra, nhưng nó **không đảm bảo query chạy nhanh** và không chứng minh truy vấn đáp ứng đúng mọi quy tắc bảo mật của ứng dụng. Kết hợp với bộ dữ liệu test có đáp án biết trước, `FT.SEARCH` và quan sát hiệu năng để kiểm chứng.

Các công cụ khác:

~~~redis
FT.INFO idx:lab:catalog
FT.SEARCH idx:lab:catalog "@price:[100 200]" NOCONTENT LIMIT 0 10 DIALECT 2
~~~

`FT.INFO` có thể giúp xem thông tin index và trạng thái lập chỉ mục; các trường kết quả khác nhau giữa phiên bản Search. Không cần quét toàn bộ keyspace bằng `KEYS *` để chẩn đoán một index Search.

## 21. PARAMS: truyền giá trị thay vì ghép tất cả vào chuỗi query

`FT.SEARCH` cho phép truyền tham số với cú pháp:

~~~text
FT.SEARCH index query PARAMS nargs name value [name value ...] DIALECT 2
~~~

Trong đó:

- Query chứa tham chiếu như `$min`, `$max` hoặc `$BLOB`.
- `nargs` là **số đối số theo sau** trong phần PARAMS, không phải số cặp. Một cặp tên/giá trị dùng `2`, hai cặp dùng `4`.
- Tham số phải đặt tại **vị trí được cú pháp hỗ trợ**; không thể dùng thay tùy ý cho tên field như `@price`.
- `PARAMS` yêu cầu phiên bản Search/dialect hỗ trợ; thông dụng là `DIALECT 2` trở lên.

Ví dụ khoảng giá:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[$min $max]" PARAMS 4 min 100 max 200 DIALECT 2
~~~

Redis nhận `min=100` và `max=200` như các giá trị tham số. Khi Java xây request, nên ưu tiên binding có kiểu và validation thay vì ghép trực tiếp text của user vào mọi vị trí của query.

### PARAMS có phải “SQL prepared statement” tuyệt đối an toàn?

Không nên đồng nhất `PARAMS` của Search với mọi tính chất của prepared statement SQL. Nó **không tự cho phép thay tên field/index, từ khóa cú pháp hay điều kiện bất kỳ**, và không tự thực hiện mọi chính sách an toàn/escape cho từng ngữ cảnh. Query builder vẫn phải:

1. Chọn tên field từ **allowlist** do server kiểm soát.
2. Validate kiểu, miền số, kích thước và đơn vị của giá trị.
3. Escape ký tự theo ngữ cảnh nếu phải nội suy text hoặc TAG.
4. Giới hạn số clause, kích thước query, kết quả trả về và timeout.
5. Không cho input người dùng thay đổi tự do các cấu trúc như `*`, `-`, `|` hoặc `KNN` khi API không cho phép.

Khi có hỗ trợ parameter binding phù hợp, dùng nó; khi không, tự tạo chuỗi một cách có kiểm soát với hàm escape **đã được kiểm thử**.

## 22. Query injection: một chuỗi đầu vào có thể làm thay đổi logic

Giả sử API cho phép lọc theo category và có cách ghép không an toàn:

~~~text
query = "@category:{" + userInput + "}"
~~~

Nếu input là:

~~~text
books | data tools
~~~

chuỗi:

~~~text
@category:{books | data tools}
~~~

có ý nghĩa **OR giữa hai tag**, không còn là tìm **một** tag có chứa ký tự pipe. Đây có thể là thao tác truy vấn hợp lệ khi người dùng chọn nhiều category, nhưng là lỗi nếu hợp đồng API chỉ cho tìm một tag nguyên văn.

Nghiêm trọng hơn, nếu ghép input vào các vị trí cú pháp khác mà không kiểm soát, người gọi có thể thay đổi phạm vi OR/NOT hoặc dùng wildcard để **mở rộng tập kết quả** ngoài ý định.

### Phòng vệ nhiều lớp

- **Không** để client quyết định tên index hoặc tên field tùy ý.
- Dùng một query builder nhận input có kiểu: categoryTag, priceMin, priceMax, pageSize, vectorK.
- Escape tag literal và quote text đúng ngữ cảnh thay vì dùng một hàm `replace("'", "...")` đơn giản.
- Thực thi lọc **tenant và quyền truy cập** do server xác định, không tin thông số tenant do client gửi.
- Lưu ý index có thể chứa dữ liệu nhiều tenant; một query lỗi có thể tiết lộ kết quả trái phép.
- Áp ACL Redis, key/index access pattern phù hợp và nguyên tắc quyền tối thiểu.
- Có quota/rate limit và giới hạn độ phức tạp cho query của người dùng.

**Escaping chỉ là một lớp kiểm soát cú pháp, không thay thế phân quyền.** Một lệnh Search được parse hợp lệ không mặc nhiên được phép trả mọi tài liệu của index.

## 23. Query builder Java: giữ field cố định và escape TAG một lần

Ví dụ sau chỉ xây **chuỗi truy vấn**, không phụ thuộc thư viện Redis. Cấu trúc Java minh họa cách tách đầu vào nghiệp vụ khỏi cú pháp Search; sử dụng `DIALECT 2` tương ứng khi thực thi.

~~~java
import java.util.Set;

public final class SafeSearchQuery {
    private static final int MAX_TAG_CHARS = 128;
    private static final Set<Character> TAG_META = Set.of(
        '\\', '$', '{', '}', '|', '-', '\'', '"',
        '(', ')', '[', ']'
    );

    private SafeSearchQuery() {}

    // Minh họa cho literal TAG có dấu thông dụng.
    // Production cần test với dialect/version, schema và Unicode cụ thể.
    public static String escapeTag(String raw) {
        if (raw == null || raw.isBlank() || raw.length() > MAX_TAG_CHARS) {
            throw new IllegalArgumentException("Invalid tag length");
        }
        StringBuilder out = new StringBuilder(raw.length() + 16);
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (Character.isISOControl(c)) {
                throw new IllegalArgumentException("Control characters not allowed");
            }
            if (c == ',') {
                // Index lab ON HASH TAG mặc định tách dấu phẩy.
                throw new IllegalArgumentException("Comma not allowed by this schema");
            }
            if (TAG_META.contains(c)) {
                out.append('\\');
            }
            out.append(c);
        }
        return out.toString();
    }

    public static String byBrandAndPrice(
            String brand, long minPrice, long maxPrice) {
        if (minPrice < 0 || maxPrice < minPrice || maxPrice > 1_000_000) {
            throw new IllegalArgumentException("Invalid price bounds");
        }

        // Tên field do server xác định, không do người dùng truyền vào.
        return "@brand:{" + escapeTag(brand) + "} " +
               "@price:[" + minPrice + " " + maxPrice + "]";
    }

    public static void main(String[] args) {
        System.out.println(byBrandAndPrice("Acme Labs", 100, 200));
        System.out.println(byBrandAndPrice("R&D|Lab", 50, 150));
        System.out.println(byBrandAndPrice("A-100", 0, 200));
    }
}
~~~

Các chuỗi được in ra ở **runtime** (không còn lớp Java source escaping):

~~~text
@brand:{Acme Labs} @price:[100 200]
@brand:{R&D\|Lab} @price:[50 150]
@brand:{A\-100} @price:[0 200]
~~~

Lưu ý ví dụ dòng cuối chỉ minh họa escaping của `A-100` với field `brand`; nếu thực tế tìm SKU, phải dùng field `@sku` do server chọn. **Không dùng một tên field bất kỳ nhận từ request** để đưa vào `@" + userField + ":...`.

### Không nhầm Java source với CLI

Trong Java source, `'\\'` là ký tự backslash trong char literal. Lệnh `out.append('\\')` thêm **một** ký tự backslash vào runtime query. Nếu copy runtime query này thành lệnh `redis-cli` có dấu nháy kép, CLI có thể cần **hai backslash** để truyền một backslash qua một lớp parse nữa.

Hàm trên là **mẫu kỹ thuật có rào chắn**, không phải lời hứa escape hoàn chỉnh cho mọi chức năng (TEXT, TAG, vector, JSONPath, wildcard và mọi phiên bản). Truy vấn TEXT nên có builder/validation riêng; giá trị vector là **byte blob**, không phải text đưa qua `escapeTag`.

## 24. Những input không nên biến thành tên field/biểu thức

So sánh:

~~~text
Input dạng dữ liệu:
    brand = "Acme Labs"
    minPrice = 100
    maxPrice = 200

Input cấu trúc không nên nhận tự do:
    fieldName = "@whatever"
    operator = "|"
    rawClause = "(-@tenant:{...})"
    dialect = 1 / 2 / 3 / 4
    indexName = "idx:any"
~~~

Thiết kế endpoint:

~~~text
GET /products?brand=Acme%20Labs&minPrice=100&maxPrice=200
~~~

Ứng dụng tự xây query an toàn:

~~~text
@brand:{Acme Labs} @price:[100 200]
~~~

Không xây:

~~~text
FT.SEARCH idx:<request.index> "<request.rawQuery>"
~~~

trừ khi đang thiết kế một **công cụ truy vấn dành cho người quản trị đã được phân quyền** với giới hạn tài nguyên, audit và cách ly phù hợp.

### Quy tắc lọc tenant

Nếu index chung nhiều tenant, một bộ lọc như:

~~~text
@tenantId:{42}
~~~

phải do server thiết lập từ danh tính đã xác thực. Cần nhóm điều kiện để mọi nhánh OR của query đều **bị giới hạn tenant**. Ví dụ:

~~~text
@tenantId:{42} (@title:redis | @title:java)
~~~

Đừng ghép sai thành:

~~~text
(@tenantId:{42} @title:redis) | @title:java
~~~

vì nhánh `@title:java` có thể thoát khỏi bộ lọc tenant nếu được thực thi như một nhánh độc lập.

## 25. KNN vector: cú pháp có parser đặc biệt

Với index có field **VECTOR**, Redis Search hỗ trợ truy vấn K-nearest neighbors (KNN). Cấu trúc điển hình:

~~~text
<filter_query>=>[KNN <k> @<vector_field> $<blob_param> AS <distance_alias>]
~~~

Ví dụ minh họa (phải có index vector và byte blob thực):

~~~text
FT.SEARCH idx:lab:vectors
  "(*)=>[KNN 5 @embedding $BLOB AS vector_distance]"
  PARAMS 2 BLOB <BINARY_VECTOR_BYTES>
  SORTBY vector_distance ASC
  RETURN 2 title vector_distance
  DIALECT 2
~~~

**Đây là cú pháp mẫu**, không phải lệnh có thể copy nguyên văn rồi chạy: `<BINARY_VECTOR_BYTES>` phải được thay bằng **dãy byte** phù hợp field vector, thông qua client hỗ trợ dữ liệu nhị phân. Các dòng được trình bày tách để dễ đọc; khi gửi Redis, phần query là **một argument**.

Ý nghĩa:

- `(*)`: không giới hạn tài liệu bằng pre-filter.
- `=>[...]`: áp phép tìm vector sau biểu thức lọc.
- `KNN 5`: tìm nhiều nhất năm hàng xóm gần nhất theo cấu hình.
- `@embedding`: field vector được khai báo trong schema của index.
- `$BLOB`: placeholder cho dữ liệu vector truyền qua `PARAMS`.
- `AS vector_distance`: đặt tên trường distance để trả và sort.
- `SORTBY vector_distance ASC`: gần trước theo **khoảng cách** tương ứng metric được index.
- `DIALECT 2`: yêu cầu tối thiểu phổ biến cho cú pháp vector search.

Không nên đổi `ASC` thành `DESC` nếu muốn kết quả gần nhất theo metric distance, vì **distance càng nhỏ càng gần** trong các metric được mô tả như khoảng cách.

## 26. Một index VECTOR cần đúng TYPE, DIM và metric

Ví dụ schema một vector 4 chiều FLOAT32 lưu trong HASH (chỉ tạo index khi server hỗ trợ Search VECTOR):

~~~redis
FT.CREATE idx:lab:vectors ON HASH PREFIX 1 lab:vector:doc: SCHEMA title TEXT category TAG embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
~~~

`FLAT` là kiểu chỉ mục tìm vector theo phương pháp phù hợp với dữ liệu/thiết lập; `HNSW` là một loại chỉ mục vector khác, thường được dùng cho tìm kiếm gần đúng và có các tham số riêng. Số `6` trong `VECTOR FLAT 6` là **số thành phần đối số cấu hình** theo mẫu ba cặp `TYPE value`, `DIM value`, `DISTANCE_METRIC value`; **không** phải số chiều vector.

Nếu schema yêu cầu:

~~~text
TYPE FLOAT32
DIM 4
~~~

thì một query vector cần 4 phần tử số thực 32-bit, tức **16 byte** ở dạng blob thích hợp; không phải chuỗi văn bản:

~~~text
"0.1,0.2,0.3,0.4"
~~~

### Java tạo vector FLOAT32 dưới dạng binary

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorBlob {
    public static byte[] float32(float[] vector, int expectedDim) {
        if (vector == null || vector.length != expectedDim) {
            throw new IllegalArgumentException("Dimension mismatch");
        }

        ByteBuffer buffer = ByteBuffer.allocate(vector.length * Float.BYTES)
            .order(ByteOrder.LITTLE_ENDIAN);
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Non-finite vector value");
            }
            buffer.putFloat(value);
        }
        return buffer.array();
    }
}
~~~

Sau đó client Redis phải truyền `byte[]` **nguyên trạng** làm giá trị `BLOB`. Đừng chuyển byte array sang String UTF-8, dùng `new String(bytes)`, hoặc đặt base64 trong query nếu server đang mong vector raw bytes. Với metric COSINE, còn cần đảm bảo đúng quy ước embedding/normalization theo model và chính sách ứng dụng.

## 27. Hybrid search: pre-filter TEXT/TAG/NUMERIC trước KNN

Truy vấn vector thường cần lọc ngữ cảnh:

~~~text
(@category:{books} @price:[0 250])
   =>[KNN 5 @embedding $BLOB AS vector_distance]
~~~

Lệnh mẫu:

~~~text
FT.SEARCH idx:lab:vectors
  "(@category:{books})=>[KNN 5 @embedding $BLOB AS vector_distance]"
  PARAMS 2 BLOB <BINARY_VECTOR_BYTES>
  SORTBY vector_distance ASC
  DIALECT 2
~~~

Chỉ dùng field **có trong index vector tương ứng**. Nếu index đã khai báo `category TAG`, bộ lọc category đúng cú pháp TAG. Nếu phải lọc theo tenant, áp predicate tenant **trước** KNN và kiểm tra toàn bộ biểu thức nhóm, không để nhánh OR tùy ý vượt qua tenant.

### Một số điều cần kiểm soát

1. `k` là số nguyên dương được **giới hạn** theo quota API; không cho caller nhập một `KNN 1000000` tùy ý.
2. Độ dài blob phải khớp `DIM × byteWidth(TYPE)` và đúng kiểu byte.
3. Sử dụng **cùng embedding model/space** giữa dữ liệu được index và query.
4. Metric ảnh hưởng diễn giải khoảng cách; đừng so sánh score giữa các index/model khác nhau một cách vô điều kiện.
5. Với các thuật toán gần đúng, kết quả có thể đánh đổi latency/recall theo cấu hình index/search.
6. Pre-filter quá hẹp có thể trả ít hơn `k` kết quả, kể cả khi index tổng có rất nhiều vector.

Đừng dùng `escapeTag` cho `BLOB`: đó là dữ liệu **nhị phân** chứ không phải một literal TAG.

## 28. PARAMS của vector không có nghĩa giá trị BLOB là text

Phần query:

~~~text
... @embedding $BLOB ...
~~~

và phần tham số:

~~~text
PARAMS 2 BLOB <raw bytes>
~~~

cho phép Redis nhận tên tham số và dữ liệu vector. Khi dùng Java client:

~~~text
queryString = "(*)=>[KNN 5 @embedding $BLOB AS dist]"
params["BLOB"] = byte[] của vector đã encode đúng
dialect = 2
~~~

Không thể thay bằng:

~~~text
params["BLOB"] = "[0.1, 0.2, 0.3, 0.4]"
~~~

trừ khi thư viện có một bước **serialize được xác nhận** sang định dạng nhị phân server mong đợi. Đây là lỗi thường gặp khi người học nhìn thấy embedding dưới dạng mảng JSON ở Python/Java mà tưởng Redis vector field chấp nhận nguyên chuỗi JSON ấy như BLOB.

## 29. RETURN, LIMIT, SORTBY và dialect làm thay đổi response

Một query không chỉ có chuỗi tìm kiếm mà còn có cách trả dữ liệu:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 200]" RETURN 3 title brand price SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

- `RETURN 3 ...`: yêu cầu trả ba field; `3` là **số field/identifier** theo sau.
- `SORTBY price ASC`: sắp xếp tăng theo price, thường cần field/index được khai báo phù hợp.
- `LIMIT 0 10`: trả nhiều nhất 10 tài liệu bắt đầu từ offset 0.
- `DIALECT`: chọn cách parser và một số hành vi đầu ra được hỗ trợ.

Khi không cần nội dung:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" NOCONTENT LIMIT 0 10 DIALECT 2
~~~

Khi chỉ cần đếm theo giao diện lệnh:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" LIMIT 0 0 DIALECT 2
~~~

`LIMIT 0 0` không trả tài liệu chi tiết nhưng vẫn phải xử lý điều kiện tìm kiếm để xác định số match; **không** đồng nghĩa query miễn phí.

### Pagination trên dữ liệu biến động

Khi index được cập nhật giữa các trang, offset pagination có thể bỏ qua hoặc lặp tài liệu. Nếu `SORTBY` không xác định thứ tự duy nhất, kết quả còn có thể không ổn định. Thiết kế phân trang quan trọng nên cân nhắc field có khả năng tiebreak, chiến lược cursor hoặc snapshot/consistency phù hợp; không coi các lần `FT.SEARCH LIMIT` độc lập là một snapshot toàn bộ index.

## 30. Một truy vấn FT.AGGREGATE cũng phụ thuộc dialect

`FT.AGGREGATE` hỗ trợ các pipeline kết hợp lọc, gom nhóm và tính toán:

~~~redis
FT.AGGREGATE idx:lab:catalog "@price:[0 250]" GROUPBY 1 @category REDUCE COUNT 0 AS count DIALECT 2
~~~

Ví dụ này đếm số tài liệu trong mỗi category thỏa điều kiện giá, khi schema/tính năng server hỗ trợ pipeline tương ứng.

Không phải mọi cú pháp `FT.SEARCH` được sao chép nguyên xi sang mọi phần của `FT.AGGREGATE`; mỗi lệnh có bộ tùy chọn và kiểu phản hồi riêng. Quan trọng với chủ đề bài học: **query string dùng cùng họ query parser**, nên nhóm ngoặc, TAG escaping và DIALECT vẫn cần được kiểm soát.

## 31. Những lỗi parser và dữ liệu thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `unknown command FT.SEARCH` | Redis không có Search hoặc lệnh không khả dụng | Kiểm tra phiên bản/server, `COMMAND INFO` |
| `Unknown Index name` | Index sai tên hoặc chưa được tạo | Kiểm tra `FT.INFO`, migration/index lifecycle |
| Query có syntax error | Thiếu ngoặc, nhầm `{...}`/`[...]`, escape sai | Kiểm tra query runtime, `FT.EXPLAINCLI` |
| Query TEXT có hai từ trả quá nhiều kết quả | Không nhóm field sau `@title:` | Dùng `@title:(word1 word2)` ở DIALECT 2 |
| TAG có dấu pipe trả quá nhiều | `|` bị hiểu thành OR | Escape thành `\|` trong query parser |
| Không tìm thấy SKU có dấu `-` | Query escape chưa đúng hoặc schema là TEXT | Dùng TAG và kiểm tra lớp escape |
| Tag có dấu cách không khớp | Dialect/version hoặc schema separator khác | Chọn dialect và kiểm tra cách tách TAG |
| Numeric filter cho kết quả khác | Nhầm đầu mở/đóng hoặc field NUMERIC | Kiểm tra `@price:[min max]` |
| Chữ có dấu tìm không khớp | UTF-8/tokenizer/normalization không đồng nhất | Thử với dữ liệu và phiên bản thực |
| `PARAMS` báo lỗi | Nhầm nargs, name/value hoặc dialect | Số đối số `2 × số cặp` và vị trí hỗ trợ |
| KNN không chạy | Dialect thấp, thiếu VECTOR index, blob sai dimension/type | `DIALECT 2`, kiểm tra `DIM`/`TYPE` |
| Vector trả thứ tự không mong muốn | SORTBY DESC, metric hoặc model không phù hợp | Kiểm tra distance metric, sort và embedding |
| Response multi-value parse lỗi | Dialect thay đổi hình dạng dữ liệu JSON | Test mapper với DIALECT 3 và version mục tiêu |
| Query quá chậm | Wildcard rộng, phủ định toàn tập, trả quá nhiều field | Giới hạn query, TIMEOUT/LIMIT, tối ưu schema |
| `NOAUTH` / `NOPERM` | Chưa xác thực hoặc thiếu quyền ACL | Cấu hình secret/TLS/ACL đúng phạm vi |

## 32. Hiệu năng: cú pháp đúng vẫn có thể là query rất đắt

Những biểu thức sau có thể hợp lệ nhưng cần giới hạn:

~~~text
*
-@status:{blocked}
@title:*
@title:redi*
"w'*foo*'"
%verybroad%
~~~

Khả năng hỗ trợ cụ thể khác nhau giữa version và field type, nhưng điểm chung là truy vấn quá rộng có thể phải duyệt nhiều posting list hoặc từ điển, rank nhiều tài liệu, tải field của kết quả và truyền response lớn.

**Một số chỉ số cần đo:**

- P50/P95/P99 latency của `FT.SEARCH` theo loại query.
- Kích thước index, số tài liệu, số token và phân phối tag.
- Kích thước response, `RETURN` và `LIMIT` thực tế.
- Query timeout và error rate.
- CPU, memory headroom và tải trên từng shard trong Redis Cluster.
- Số truy vấn vector, `k`, pre-filter selectivity và thời gian encode embedding.

### Giới hạn ở phía ứng dụng

1. Cho phép tập field và toán tử cụ thể thay vì raw Search DSL.
2. Giới hạn `LIMIT`, `KNN k`, số OR clause và chiều dài input.
3. Kiểm tra numeric range hợp lệ và có cận.
4. Dùng `TIMEOUT` của Search khi server hỗ trợ, đồng thời có client command timeout phù hợp.
5. Tránh query không có bộ lọc tenant trong index đa tenant.
6. Sử dụng cache hoặc pre-computation khi truy vấn tổng hợp lặp thường xuyên.

Thêm `LIMIT 0 10` chỉ giảm số tài liệu **được trả**, không bảo đảm chi phí tính toán Search đã nhỏ. Tương tự, hạn chế `KNN` giúp nhưng không xóa chi phí index và pre-filter.

## 33. Redis Cluster, index và quyền truy cập

Với Redis Cluster/Redis Enterprise hoặc triển khai phân tán có Search, việc tạo và truy vấn index phụ thuộc topology và sản phẩm. Các lệnh `FT.SEARCH` có thể cần cơ chế điều phối truy vấn/index trên các shard; không suy luận rằng `FT.SEARCH` tương đương thao tác đa-key như `MGET` hay rằng mọi khả năng phân tán đều giống Redis standalone.

**Đặc biệt với dữ liệu multi-tenant:**

- Tên index phải được server chọn theo ứng dụng/tenant được phép.
- Field tenant trong schema phải index đúng kiểu (thường TAG).
- Mọi nhánh OR phải chịu cùng predicate tenant khi dùng chung index.
- ACL, key prefix và quyền dữ liệu của ứng dụng phải được thiết kế đồng bộ.
- Việc một user Redis có quyền `FT.SEARCH` **không có nghĩa** ứng dụng được phép bỏ qua kiểm tra truy cập ở tầng HTTP/Java.
- Phải đánh giá cả **số kết quả và field được trả**, vì `RETURN` có thể chứa thuộc tính không dự kiến lộ ra.

Không sửa `DEFAULT_DIALECT`, index schema hoặc ACL trên Redis dùng chung chỉ để khắc phục một query lab; những thay đổi cấu hình toàn cục có thể ảnh hưởng các dịch vụ khác.

## 34. Bài thực hành A — Tạo index và phân biệt TEXT với TAG

Dùng bộ dữ liệu ở mục 3. Thực thi:

~~~redis
FT.SEARCH idx:lab:catalog "@title:redis" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@title:(redis cache)" NOCONTENT DIALECT 2
~~~

**Câu hỏi:**

1. Vì sao `@title:redis` không cùng ý nghĩa với `@brand:{redis}`?
2. Nếu muốn cả hai từ `redis` và `cache` đều nằm trong title, tại sao nên đặt ngoặc?
3. Tại sao danh sách kết quả không được coi là đã sắp theo ID tăng?

**Đáp án gợi ý:** TEXT tìm token; TAG lọc nhãn; nhóm ngoặc xác định phạm vi field trong DIALECT 2; thứ tự không có bảo đảm theo ID nếu chưa có điều kiện sắp xếp.

## 35. Bài thực hành B — AND, OR, NOT và grouping

~~~redis
FT.SEARCH idx:lab:catalog "redis|java" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "(redis|java) guide" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "redis -handbook" NOCONTENT DIALECT 2
~~~

**Kỳ vọng:** truy vấn đầu tìm các tài liệu có token `redis` hoặc `java`; truy vấn thứ hai còn yêu cầu token `guide`; truy vấn thứ ba loại tài liệu có token `handbook` khi đã có `redis`.

**Nâng cao:** so sánh kế hoạch parse của `-redis java` và `-(redis java)` bằng `FT.EXPLAINCLI`; giải thích sự khác nhau.

## 36. Bài thực hành C — TAG có dấu cách và dấu câu

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@sku:{A\\-100}" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@brand:{R&D\\|Lab}" NOCONTENT DIALECT 2
~~~

**Kỳ vọng:** lần lượt có tài liệu brand `Acme Labs`, SKU `A-100` và brand `R&D|Lab`. Các lệnh dùng dấu nháy kép bên ngoài trong redis-cli; `\\` được CLI chuyển thành `\` trong chuỗi query gửi cho Redis.

**Tự kiểm tra:** thử xóa một dấu `\` trong lệnh tìm SKU, quan sát Redis hiểu chuỗi khác thế nào. Chỉ chạy trên dữ liệu lab.

## 37. Bài thực hành D — NUMERIC và tham số

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 200]" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@price:[(100 200]" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@price:[$min $max]" PARAMS 4 min 100 max 200 NOCONTENT DIALECT 2
~~~

**Kỳ vọng:** hai truy vấn đầu trùng kết quả trên tập lab vì không có sản phẩm giá đúng 100; truy vấn thứ ba có cùng điều kiện như truy vấn đầu.

**Câu hỏi:** `PARAMS 4` có bao nhiêu cặp name/value? Đáp án: **2 cặp**.

## 38. Bài thực hành E — DIALECT 1 và 2 có thể hiểu khác nhau

~~~redis
FT.EXPLAINCLI idx:lab:catalog "@title:redis guide" DIALECT 1
FT.EXPLAINCLI idx:lab:catalog "@title:redis guide" DIALECT 2
FT.EXPLAINCLI idx:lab:catalog "@title:(redis guide)" DIALECT 2
~~~

**Kỳ vọng về mặt khái niệm:** trên DIALECT 2, biểu thức thứ hai ràng buộc `redis` vào `title` nhưng `guide` được tìm trong phạm vi TEXT mặc định; biểu thức thứ ba ràng buộc **cả hai từ** vào `title`. Dialect 1 có quy tắc mở rộng field khác.

**Bài học:** không đổi dialect theo kiểu “phiên bản càng cao càng tốt” nếu chưa có test kết quả và parser.

## 39. Bài thực hành F — Kiểm soát input độc hại

Một API nhận `brand` từ người dùng. Cho ba giá trị:

~~~text
Acme Labs
R&D|Lab
books | data tools
~~~

Hãy phân loại:

1. Tìm **một brand chính xác** có chứa các ký tự này.
2. Tìm **nhiều category theo OR** do UI cung cấp như một danh sách có cấu trúc.

**Đáp án gợi ý:** trường hợp (1) cần escape TAG literal theo từng ký tự đặc biệt và xác định field `brand` cố định. Trường hợp (2) nên nhận `List<String> categories` đã validate, escape **từng giá trị** rồi chủ động ghép bằng `|`. Không lấy một chuỗi raw của người dùng làm toàn bộ cú pháp OR.

## 40. Bài thực hành G — Đọc một vector query mẫu

Cho:

~~~text
(@category:{books})=>[KNN 5 @embedding $BLOB AS dist]
PARAMS 2 BLOB <raw-binary-vector>
SORTBY dist ASC
DIALECT 2
~~~

**Câu hỏi:**

1. `KNN 5` tìm bao nhiêu kết quả tối đa?
2. `@category:{books}` được áp làm gì?
3. Tại sao không truyền `"[0.1,0.2,0.3,0.4]"` khi index cần FLOAT32/DIM 4?
4. Vì sao `PARAMS 2` chỉ có một cặp?
5. Nếu user muốn các vector gần nhất nhưng dùng `SORTBY dist DESC`, có điều gì sai?

**Đáp án:** tối đa 5; category là pre-filter; BLOB phải là đúng 16 byte cho FLOAT32/DIM 4; một cặp tham số; distance tăng nghĩa là xa hơn trong metric khoảng cách thông thường.

## 41. Bài thực hành H — Thiết kế truy vấn đa tenant

Yêu cầu: khách thuộc tenant `t42` muốn tìm sản phẩm có title chứa `redis` hoặc `java`, giá từ 100 đến 200.

**Query an toàn về phạm vi logic** (khi schema có `tenantId TAG`):

~~~text
@tenantId:{t42} (@title:redis | @title:java) @price:[100 200]
~~~

**Query nguy hiểm do nhóm OR sai:**

~~~text
(@tenantId:{t42} @title:redis) | (@title:java @price:[100 200])
~~~

Nhánh thứ hai có thể bỏ qua tenant. **Câu hỏi:** tại sao escaping tốt vẫn chưa đủ? Vì một truy vấn có cú pháp hoàn toàn hợp lệ vẫn có thể sai **logic phân quyền**. Tenant filter phải do server kiểm soát, còn ACL/quyền ứng dụng phải giới hạn được các tài liệu có thể trả.

## 42. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “FT.SEARCH chạy trên mọi Redis mà không cần index.” | Cần môi trường có Search và chỉ mục phù hợp. |
| “Chuỗi query có khoảng trắng là phrase chính xác.” | Khoảng trắng thường biểu thị AND; phrase dùng dấu nháy nội bộ. |
| “@title:foo bar luôn tìm cả foo và bar trong title.” | DIALECT 2 chỉ ràng buộc từ đầu; dùng `@title:(foo bar)`. |
| “Dấu `|` luôn chỉ là dữ liệu text.” | Đây có thể là toán tử OR, đặc biệt bên trong TAG clause. |
| “TAG và TEXT dùng chung escape/semantics.” | TAG lọc nhãn, TEXT dựa vào tokenization và query grammar khác. |
| “Acme Labs phải escape dấu cách trong mọi dialect.” | DIALECT 2 ở phiên bản hỗ trợ cho phép khoảng trắng trực tiếp trong tag. |
| “Một backslash trong source Java là một backslash trong runtime.” | Java source thường cần viết `\\` để tạo một ký tự `\`. |
| “Một backslash gõ trong dấu nháy kép redis-cli luôn tới được query parser.” | CLI còn có lớp parsing; cần kiểm tra dấu `\\`. |
| “Escape query là đủ để bảo vệ mọi dữ liệu tenant.” | Cần cả phân quyền, allowlist và nhóm biểu thức đúng. |
| “PARAMS 4 nghĩa là 4 cặp tên/giá trị.” | `4` đếm số đối số, tức **2 cặp**. |
| “PARAMS tự thay tên field và cú pháp bất kỳ.” | Chỉ thay tham số ở vị trí parser hỗ trợ. |
| “DIALECT là Redis server version.” | Dialect là phiên bản ngữ nghĩa parser/response. |
| “DIALECT 4 chắc chắn tốt hơn DIALECT 2.” | Dialect có thay đổi tương thích/tối ưu tùy phiên bản, không phải bảng xếp hạng. |
| “DIALECT 3 không đổi response.” | Có thể thay hình dạng multi-value JSON khi trả kết quả. |
| “KNN dùng mảng JSON/string embedding.” | VECTOR field thường cần **binary blob** đúng type/dimension. |
| “SORTBY distance DESC cho nearest neighbors.” | Nếu distance càng nhỏ càng gần thì cần `ASC`. |
| “Prefix/wildcard/fuzzy luôn rẻ.” | Truy vấn rộng có thể gây tải CPU, memory, response lớn. |
| “LIMIT 10 làm toàn bộ truy vấn chỉ xử lý 10 document.” | LIMIT chủ yếu giới hạn output; chi phí tìm/rank vẫn có thể lớn. |
| “Escape dấu gạch nối TAG sẽ thay tokenizer TEXT.” | Index TEXT đã được tokenized; escape query không tái index dữ liệu. |

## 43. Checklist thiết kế query an toàn và ổn định

- [ ] Redis/Search server có hỗ trợ `FT.CREATE`, `FT.SEARCH` và tính năng đang dùng không?
- [ ] Index schema có đúng alias và kiểu `TEXT`, `TAG`, `NUMERIC`, `GEO`, `VECTOR`?
- [ ] Query có `DIALECT` tường minh và đã kiểm thử với phiên bản server?
- [ ] Mọi biểu thức AND/OR/NOT đều có ngoặc đủ rõ, đặc biệt khi áp bộ lọc tenant?
- [ ] Dùng `@field:(...)` nếu nhiều token phải thuộc cùng một field?
- [ ] Đã phân biệt phrase, token AND, TAG exact match và numeric range?
- [ ] Giá trị TAG có ký tự `|`, `-`, `{`, `}` hoặc `\` đã escape đúng chưa?
- [ ] Đã kiểm tra ba lớp escape: Redis parser, CLI/shell, Java source/runtime?
- [ ] Có tránh escape hai lần hoặc áp cùng escape function cho TEXT/TAG/vector không?
- [ ] Danh sách tên field/index/operator là allowlist do server kiểm soát?
- [ ] Input số, khoảng giá, tọa độ và các tham số đều có validation và giới hạn hợp lý?
- [ ] `PARAMS nargs` đếm đúng đối số và nằm ở ngữ cảnh hỗ trợ?
- [ ] Với KNN, `DIM`/`TYPE`/byte order đúng và embedding model thống nhất?
- [ ] `SORTBY`/`LIMIT` có thiết kế phân trang, tie-breaking và timeouts phù hợp?
- [ ] Có giới hạn wildcard, fuzzy, pure negative, query length và số OR clause?
- [ ] `FT.EXPLAINCLI` đã được dùng cho những truy vấn phức tạp, có bộ test kỳ vọng?
- [ ] Với JSON multi-value, response mapper có test theo dialect/version?
- [ ] Có theo dõi index size, latency p95/p99, timeout, số result và tải shard?
- [ ] ACL/TLS và quyền nghiệp vụ có ngăn truy cập trái phép dù query hợp lệ về cú pháp?

## 44. Tổng kết

Redis Search sử dụng một ngôn ngữ truy vấn riêng để kết hợp **TEXT**, **TAG**, **NUMERIC**, **GEO** và **VECTOR**. Các ký hiệu `@field:`, `(...)`, `|`, `-`, `"..."`, `[...]` và `{...}` mang ý nghĩa cấu trúc, nên **không thể ghép tùy ý dữ liệu đầu vào thành query rồi mong parser luôn hiểu đó là literal**.

`DIALECT` quyết định cách Redis Search phân tích query và một số hình dạng response; khác biệt giữa DIALECT 1 và DIALECT 2 đặc biệt dễ thấy với **phạm vi field, phép phủ định và thứ tự ưu tiên OR**. Khi thêm Java, shell hoặc JSON HTTP, phải tính thêm các lớp escape để chuỗi runtime mà Redis thực nhận giữ đúng dấu backslash. Với vector search, `PARAMS` thường mang **byte blob embedding**, không phải chuỗi JSON, và `DIALECT 2` là nền tảng phổ biến cho KNN.

Thực hành tốt là **chọn index/field có kiểm soát, nhóm biểu thức tường minh, escape theo ngữ cảnh, validate input, bind tham số đúng chỗ, kiểm thử parser bằng FT.EXPLAINCLI và đo hiệu năng thực tế**. Cùng với ACL, lọc tenant và chính sách tài nguyên, đó là cách xây truy vấn Redis vừa đúng nghiệp vụ, vừa an toàn và có khả năng vận hành.

## Tài liệu tham khảo chính thức

- [Redis Search — Query syntax](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/) — toán tử, nhóm biểu thức, TAG, NUMERIC, GEO và query string.
- [Redis Search — Query dialects](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/dialects/) — DIALECT 1/2/3/4, khác biệt parser và tình trạng tương thích.
- [Redis Search — Tag fields](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/tags/) — TAG vs TEXT, khoảng trắng và dấu câu cần escape.
- [Redis Search — Tokenization](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/escaping/) — tokenizer TEXT, dấu câu và các tầng escaping.
- [Redis — FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/) — cú pháp RETURN, LIMIT, PARAMS, DIALECT và ví dụ.
- [Redis — Vector search](https://redis.io/docs/latest/develop/ai/search-and-query/query/vector-search/) — KNN, binary vector và hybrid filtering.
