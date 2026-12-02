# Kết hợp JSON với chỉ mục tìm kiếm khi được hỗ trợ trong Redis

## 1. Bài toán: biết key khác với tìm được tài liệu

Redis có thể lưu hồ sơ, sản phẩm và cấu hình dưới dạng JSON. Nếu ứng dụng **đã biết tên key**, việc đọc tài liệu khá trực tiếp: `JSON.GET product:p101 $`. Nhưng hệ thống thương mại điện tử còn cần câu hỏi khác:

- Tìm **các bàn phím** có giá từ 500.000 đến 2.000.000 đồng.
- Lọc sản phẩm theo **hãng**, trạng thái còn hàng và đặc điểm kỹ thuật.
- Tìm văn bản trong **tên/mô tả**, sắp xếp theo giá hoặc điểm liên quan.
- Đếm bao nhiêu sản phẩm thuộc từng hãng để phục vụ bộ lọc giao diện.

Nếu chỉ lưu JSON dưới các key riêng, Redis không tự biết **key nào chứa `category = "keyboard"`**. Đọc từng key rồi parse JSON ở Java sẽ tốn nhiều round trip, bộ nhớ và CPU; duyệt `SCAN` tất cả key trong đường request không phải cách triển khai tìm kiếm có thể mở rộng.

Khi bản phân phối Redis **có cả khả năng xử lý JSON và khả năng Search/Query Engine phù hợp**, ta có thể tạo **chỉ mục thứ cấp** (*secondary index*) trên các đường dẫn JSON được chọn. Redis Search nhận truy vấn theo trường và trả về các key/tài liệu khớp điều kiện mà không bắt ứng dụng quét toàn bộ kho.

Bài này thuộc chương **JSON** của mô-đun Redis: kết hợp lưu trữ dữ liệu, thiết kế key, Java client, hiệu năng, Redis Cluster, TTL và an toàn. Nội dung chỉ áp dụng cho những môi trường **thực sự hỗ trợ JSON và tìm kiếm**; không mặc định Redis core nào cũng có `JSON.*` hay `FT.*`.

Sau bài học, bạn có thể:

1. Phân biệt **RedisJSON**, **Redis Search/Query Engine**, và JSON text nằm trong String.
2. Kiểm tra đúng tập lệnh, bản phân phối, phiên bản, ACL trước khi thiết kế index.
3. Tạo index từ JSONPath bằng `FT.CREATE ... ON JSON ... SCHEMA`.
4. Dùng `FT.SEARCH` để tìm theo TEXT, TAG, NUMERIC; sắp xếp, phân trang và chọn trường trả về.
5. Hiểu thời điểm index được xây dựng/cập nhật, sự khác nhau giữa lookup bằng key và search.
6. Quy hoạch schema, TTL, prefix, tenant, dữ liệu nhạy cảm, bộ nhớ và chiến lược rollback.
7. Viết phần tích hợp Java/Jedis phù hợp với phiên bản và có cách fallback khi môi trường thiếu Search.

## 2. Ba lớp dữ liệu và truy vấn cần tách biệt

Một hệ thống có thể có ba năng lực độc lập:

| Lớp | Lệnh minh họa | Chức năng | Điều **không** tự có |
|---|---|---|---|
| **String chứa JSON text** | `SET`, `GET` | Lưu byte của một JSON document | Server không hiểu JSONPath, không tự lập chỉ mục theo field |
| **RedisJSON** | `JSON.SET`, `JSON.GET` | Lưu và cập nhật tài liệu bằng JSONPath | Không tự tạo index tìm tất cả key có giá/trạng thái phù hợp |
| **Redis Search / Query Engine** | `FT.CREATE`, `FT.SEARCH`, `FT.AGGREGATE` | Tạo index, tìm/lọc/sắp xếp/tổng hợp các tài liệu | Không thay thế nguồn dữ liệu JSON, transaction nghiệp vụ hoặc kiểm soát quyền |

Ví dụ:

~~~redis
SET app:lab:products:text:p101 '{"name":"Ban phim","price":1490000}'
TYPE app:lab:products:text:p101
~~~

Đây là **Redis String**; dù dữ liệu đúng cú pháp JSON, `FT.CREATE ... ON JSON` không mặc nhiên chỉ mục hóa key String đó. Đối với Redis String/Hash, Search có cơ chế indexing thích hợp riêng ở môi trường hỗ trợ; nhưng **`ON JSON` được thiết kế để chỉ mục hóa tài liệu RedisJSON**, không phải mọi String chứa JSON.

Còn:

~~~redis
JSON.SET app:lab:products:p101 $ '{"name":"Ban phim","price":1490000}'
JSON.GET app:lab:products:p101 $.price
~~~

Đây là **RedisJSON document**. Các lệnh JSON giúp truy cập một key theo path, nhưng để tìm **tất cả sản phẩm có price trong một khoảng**, vẫn phải tạo index theo field khi Search được hỗ trợ.

### 2.1. Một index không phải bản sao dữ liệu nghiệp vụ

~~~mermaid
flowchart LR
    A["Ứng dụng: JSON.SET / JSON.GET"] --> B[("Các key RedisJSON")]
    B -->|"Các đường dẫn được chọn"| C[("Search index")]
    D["Ứng dụng: FT.SEARCH"] --> C
    C -->|"Danh sách tài liệu/key khớp"| D
    D -->|"Đọc chi tiết theo key nếu cần"| B
~~~

Dữ liệu JSON là nơi chứa nội dung tài liệu. Index lưu **cấu trúc phục vụ truy vấn** (term, tag, numeric, metadata, v.v.) dựa trên những trường được cấu hình. Nếu cập nhật dữ liệu, index cần được duy trì theo cơ chế của engine.

Điều này làm tăng hiệu quả tìm kiếm nhưng có chi phí thêm về RAM, CPU lúc ghi, thời gian xây index và độ phức tạp vận hành. **Không đánh chỉ mục mọi field chỉ vì có thể làm được.**

## 3. Điều kiện tiên quyết: phải có cả JSON lẫn Search

### 3.1. Không suy từ số phiên bản đơn lẻ

| Môi trường | Điều cần kiểm chứng |
|---|---|
| Redis core 6.x/7.x không nạp module | Thường không có RedisJSON và RediSearch chỉ bằng các lệnh lõi |
| Redis 6.x/7.x có module RedisJSON + Search phù hợp | Cả lệnh `JSON.*` và `FT.*` có được nạp, cấp quyền và tương thích không? |
| Redis Stack | Gói thường cung cấp JSON và Search; vẫn phải xác nhận endpoint đang chạy đúng image/gói |
| Redis 8 hoặc gói Redis hiện đại tích hợp các khả năng này | Kiểm tra **các lệnh thực tế**; không suy rằng mọi build/provider/endpoint cùng tập tính năng |
| Redis Cloud/Enterprise, managed Redis, Redis-compatible server | Phụ thuộc gói dịch vụ, cấu hình, phiên bản, ACL, topology và tập lệnh provider hỗ trợ |

Trên một máy có thể tồn tại container Redis core và container Redis Stack ở các cổng khác nhau. Thấy `redis-server --version` trên host không chứng minh ứng dụng đang kết nối đúng server có Search.

Tương tự, một phiên bản Jedis có API `ftSearch()` không thể tự bổ sung Search cho server. **Khả năng nằm ở endpoint Redis**, không nằm ở tên dependency.

### 3.2. Quy trình capability check tối thiểu

Sau khi xác thực vào đúng endpoint bằng tài khoản tương ứng, trong `redis-cli` có thể kiểm tra:

~~~redis
PING
INFO server
COMMAND INFO JSON.SET
COMMAND INFO JSON.GET
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
COMMAND INFO FT.AGGREGATE
~~~

Nếu `COMMAND INFO` trả metadata cho một lệnh, điều đó cho thấy lệnh được đăng ký theo cơ chế introspection của server; **chưa chứng minh tài khoản hiện tại được phép sử dụng nó**. Nếu trả nil/null cho `FT.SEARCH`, có thể server không đăng ký lệnh hoặc endpoint/proxy không cung cấp tính năng đó.

Nếu được phép xem module:

~~~redis
MODULE LIST
~~~

Trong triển khai truyền thống, có thể thấy RedisJSON và Search qua module. Ở một số bản phân phối mới, cơ chế tích hợp khác với nạp module truyền thống, nên **không chỉ dựa vào `MODULE LIST`** để kết luận có/không có tính năng.

Khi `INFO` hay `MODULE LIST` báo `NOPERM`, đây là dấu hiệu thiếu quyền introspection, **không phải** chứng cứ chắc chắn thiếu Search. Cần phân biệt `NOPERM` với `unknown command`.

**Chỉ thử `FT.CREATE` hay `JSON.SET` trên namespace được phép ghi**, không tạo index thử nghiệm trên prefix production của một hệ thống đang chạy.

### 3.3. Xác minh theo chức năng thực sự cần

Nếu ứng dụng chỉ tìm theo TAG và NUMERIC, kiểm tra `FT.CREATE`, `FT.SEARCH`, `FT.INFO` và JSONPath tương ứng. Nếu cần aggregation, vector search, geospatial hay text analyzer đặc biệt, phải kiểm tra **riêng** tính năng đó và phiên bản/giới hạn triển khai.

Có RedisJSON không đồng nghĩa có Search. Có Search không đồng nghĩa hỗ trợ `ON JSON`, mọi cú pháp query hoặc mọi kiểu field mà bài toán cần. Tính năng tìm kiếm thay đổi theo phiên bản Redis Search/Query Engine.

## 4. Dữ liệu ví dụ: danh mục sản phẩm

Giả sử dùng RedisJSON để quản lý cache tài liệu sản phẩm. Ta cần tìm theo category, brand, price, stock và một số đặc điểm trong cấu trúc lồng nhau.

Các tài liệu mẫu:

~~~json
{
  "id": "p101",
  "name": "Bàn phím cơ K87",
  "description": "Bàn phím cơ cho lập trình",
  "category": "keyboard",
  "brand": "Aster",
  "price": 1490000,
  "stock": 12,
  "specs": {
    "layout": "TKL",
    "switch": "brown"
  },
  "tags": ["mechanical", "compact"]
}
~~~

Hợp đồng:

| Field | Kiểu JSON | Vai trò | Cách index cân nhắc |
|---|---|---|---|
| `id` | String | ID ổn định, đi cùng key | Không nhất thiết index nếu đã lookup theo key |
| `name` | String | Tìm kiếm từ khóa | `TEXT` |
| `description` | String | Tìm kiếm toàn văn | `TEXT`, có thể tốn index RAM |
| `category` | String | Lọc theo giá trị phân loại | `TAG` |
| `brand` | String | Bộ lọc hãng | `TAG` |
| `price` | Number | Lọc khoảng giá, sort theo giá | `NUMERIC SORTABLE` |
| `stock` | Number | Lọc còn hàng | `NUMERIC` |
| `specs.layout` | String | Lọc theo layout | `TAG` |
| `tags` | Array of String | Nhãn đặc điểm | Có thể index qua JSONPath phù hợp khi engine hỗ trợ nhiều giá trị |

**Đơn vị giá là VND nguyên**, tránh các vấn đề số thập phân nhị phân khi biểu diễn tiền bằng float. Với nghiệp vụ tài chính hoặc thay đổi giá có kiểm toán, vẫn cần nguồn giao dịch và quy tắc cập nhật có thẩm quyền.

### 4.1. Mẫu đặt tên key

~~~text
app:lab:products:p101
app:lab:products:p102
app:lab:products:p103
app:lab:products:p104
app:lab:products:p105

Search index:
idx:lab:products:v1
~~~

Dùng prefix riêng để index **chỉ** tài liệu trong namespace dự kiến. Key prefix không tự thực thi bảo mật theo tenant; muốn phân quyền, cần ACL, thiết kế namespace và kiểm tra quyền nghiệp vụ.

## 5. Tạo dữ liệu JSON trong môi trường lab

**Điều kiện:** Redis server có RedisJSON, tài khoản đủ quyền `JSON.SET` và key lab. Các lệnh sau dành cho **redis-cli ở chế độ tương tác**, nơi chuỗi JSON được đặt trong nháy đơn để không phải escape nhiều lớp theo shell.

~~~redis
JSON.SET app:lab:products:p101 $ '{"id":"p101","name":"Bàn phím cơ K87","description":"Bàn phím cơ cho lập trình","category":"keyboard","brand":"Aster","price":1490000,"stock":12,"specs":{"layout":"TKL","switch":"brown"},"tags":["mechanical","compact"]}'
JSON.SET app:lab:products:p102 $ '{"id":"p102","name":"Bàn phím văn phòng B12","description":"Bàn phím có dây","category":"keyboard","brand":"Nova","price":990000,"stock":0,"specs":{"layout":"Full","switch":"membrane"},"tags":["office"]}'
JSON.SET app:lab:products:p103 $ '{"id":"p103","name":"Chuột không dây M2","description":"Chuột nhỏ gọn","category":"mouse","brand":"Aster","price":490000,"stock":30,"specs":{"layout":"NA"},"tags":["wireless"]}'
JSON.SET app:lab:products:p104 $ '{"id":"p104","name":"Bàn phím cơ Pro75","description":"Bàn phím chơi game","category":"keyboard","brand":"Aster","price":2190000,"stock":5,"specs":{"layout":"75%","switch":"red"},"tags":["mechanical","rgb"]}'
JSON.SET app:lab:products:p105 $ '{"id":"p105","name":"Màn hình 24 inch","description":"Màn hình văn phòng","category":"monitor","brand":"Nova","price":2790000,"stock":7,"specs":{"layout":"NA"},"tags":["office"]}'
~~~

Thử đọc một field và cả tài liệu:

~~~redis
JSON.GET app:lab:products:p101 $
JSON.GET app:lab:products:p101 $.price
JSON.GET app:lab:products:p104 $.specs.layout
~~~

Với đường dẫn JSONPath bắt đầu bằng `$`, phản hồi của `JSON.GET` có thể là **mảng các kết quả match**, ngay cả khi chỉ có một giá trị. Client phải parse đúng định dạng theo phiên bản.

**Quan trọng:** tại thời điểm này, các key JSON **chưa tự động có chỉ mục tìm kiếm**. `JSON.GET` hoạt động không đồng nghĩa `FT.SEARCH` đã tìm thấy sản phẩm.

## 6. Tạo chỉ mục bằng FT.CREATE ON JSON

### 6.1. Cú pháp tổng quát

Mẫu phổ biến của Redis Search khi có hỗ trợ JSON:

~~~redis
FT.CREATE index-name ON JSON PREFIX count prefix [prefix ...] SCHEMA path AS alias TYPE [options] ...
~~~

Các thành phần:

- `index-name`: tên index, nên có namespace và phiên bản.
- `ON JSON`: chỉ mục hóa tài liệu RedisJSON.
- `PREFIX`: giới hạn nhóm tên key được index xét tới.
- `SCHEMA`: khai báo các JSONPath cần lập chỉ mục, alias dùng trong query và kiểu index.
- `TEXT`: tìm từ khóa/ngôn ngữ.
- `TAG`: lọc theo nhãn/giá trị phân loại.
- `NUMERIC`: lọc theo khoảng số.
- `SORTABLE`: cho phép sắp xếp hiệu quả theo trường được khai báo; có chi phí bộ nhớ riêng.

Các tùy chọn chính xác có thể khác theo phiên bản Search/Query Engine. Không gán kiểu index dựa chỉ vào kiểu JSON: field `price` là số nên dùng `NUMERIC`; `brand` là nhãn phân loại nên thường dùng `TAG` thay vì `TEXT`.

### 6.2. Index cho ví dụ sản phẩm

~~~redis
FT.CREATE idx:lab:products:v1 ON JSON PREFIX 1 app:lab:products: SCHEMA $.name AS name TEXT $.description AS description TEXT $.category AS category TAG $.brand AS brand TAG $.price AS price NUMERIC SORTABLE $.stock AS stock NUMERIC $.specs.layout AS layout TAG
~~~

Index trên có các tính chất:

| Khai báo | Ý nghĩa khi truy vấn |
|---|---|
| `$.name AS name TEXT` | Dùng `@name:...` để tìm từ trong tên |
| `$.description AS description TEXT` | Dùng `@description:...` cho tìm kiếm toàn văn |
| `$.category AS category TAG` | Dùng `@category:{keyboard}` để lọc phân loại |
| `$.brand AS brand TAG` | Dùng `@brand:{Aster}` để lọc hãng |
| `$.price AS price NUMERIC SORTABLE` | Dùng khoảng số `@price:[min max]` và `SORTBY price` |
| `$.stock AS stock NUMERIC` | Dùng `@stock:[1 +inf]` để lọc hàng còn |
| `$.specs.layout AS layout TAG` | Index một field JSON lồng nhau và tìm qua alias `layout` |

**Alias** như `price`, `category` là tên field trong cú pháp Search, khác với đường dẫn JSONPath `$.price`, `$.category`. Nếu JSONPath thay đổi trong schema mới, phải quản lý version của index và client query.

Lệnh index tạo **index logic và cấu hình schema**. Nếu tài liệu đã tồn tại trước đó, engine có thể phải thực hiện quá trình quét/index ban đầu; với tập dữ liệu lớn, cần theo dõi tiến độ và không mặc định mọi tài liệu xuất hiện ngay tức thì trong Search. Nếu tạo index trước khi nạp dữ liệu, sẽ dễ quan sát các cập nhật phát sinh trong thí nghiệm.

### 6.3. Theo dõi index sau khi tạo

~~~redis
FT.INFO idx:lab:products:v1
FT.SEARCH idx:lab:products:v1 "*" LIMIT 0 0 DIALECT 2
~~~

`FT.INFO` cung cấp metadata/statistics phụ thuộc phiên bản, chẳng hạn số tài liệu đã index, trường schema, kích thước index và tiến độ index ban đầu nếu engine có báo cáo tương ứng.

`FT.SEARCH ... "*" LIMIT 0 0` là cách yêu cầu **tổng số tài liệu khớp query** mà không trả danh sách bản ghi (theo cú pháp engine hỗ trợ). Kết quả chỉ phản ánh phạm vi của index và thời điểm xử lý query; không chứng minh số tài liệu nguồn đã hoàn toàn giống nhau khi đang có ghi/xóa song song.

Nếu lệnh trả `Unknown Index name`, kiểm tra tên index, endpoint, ACL và việc index đã được tạo thành công chưa. **Không tạo lại index nhiều lần chỉ vì kết quả search ban đầu ít hơn kỳ vọng**; hãy kiểm tra tiến độ/indexing errors trước.

## 7. FT.SEARCH theo TAG, NUMERIC và TEXT

### 7.1. Lọc theo TAG

Muốn tìm những tài liệu thuộc category `keyboard`:

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard}" LIMIT 0 10 DIALECT 2
~~~

Theo dữ liệu ví dụ và sau khi index đã nhận đủ tài liệu, tập ID logic phù hợp là **p101, p102, p104**. Thứ tự các kết quả **không được xem là thứ tự nghiệp vụ ổn định** nếu không chỉ định sort.

`TAG` phù hợp với mã phân loại, hãng, trạng thái, nhãn đã chuẩn hóa. Cú pháp `@field:{value}` thể hiện lọc tag, khác cách tìm token của `TEXT`. Các ký tự đặc biệt trong tag cần escaping phù hợp với ngôn ngữ query; không ghép thẳng input người dùng chưa kiểm tra vào query string.

Ví dụ lọc hãng:

~~~redis
FT.SEARCH idx:lab:products:v1 "@brand:{Aster}" LIMIT 0 10 DIALECT 2
~~~

Các sản phẩm dự kiến là p101, p103, p104.

### 7.2. Kết hợp TAG với khoảng NUMERIC

Tìm bàn phím trong khoảng giá 0 đến 2.000.000 đồng, bao gồm hai biên:

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[0 2000000]" LIMIT 0 10 DIALECT 2
~~~

Kết quả logic là **p101** và **p102**, vì p104 có giá 2.190.000 đồng.

Chỉ lấy sản phẩm còn hàng, dùng ngưỡng stock lớn hơn hoặc bằng 1:

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[0 2000000] @stock:[1 +inf]" LIMIT 0 10 DIALECT 2
~~~

Theo dữ liệu mẫu, chỉ **p101** khớp điều kiện; p102 có stock bằng 0.

Cú pháp `[min max]` của Search dùng để lọc giá trị số. Không nhầm với `ZCOUNT` của Sorted Set: cả hai đều có cú pháp khoảng số, nhưng Search đếm/truy vấn các **tài liệu có field numeric được lập chỉ mục**, còn `ZCOUNT` làm việc trên score của một ZSet.

### 7.3. Biên đóng và biên mở cho numeric filter

Một số cú pháp Search thường dùng:

| Điều kiện | Ví dụ query |
|---|---|
| Giá từ 1 triệu đến 2 triệu, tính cả biên | `@price:[1000000 2000000]` |
| Giá lớn hơn 1 triệu | `@price:[(1000000 +inf]` |
| Giá nhỏ hơn 2 triệu | `@price:[-inf (2000000]` |
| Giá không âm | `@price:[0 +inf]` |

Ở cú pháp trên, dấu `(` **đứng ngay trước biên số** để biểu thị biên loại trừ. Không dùng dấu phẩy ngăn cách khoảng theo định dạng locale trong truy vấn; giá nên được lưu nhất quán theo **đơn vị số**.

Chẳng hạn:

~~~redis
FT.SEARCH idx:lab:products:v1 "@price:[(1000000 2000000]" LIMIT 0 10 DIALECT 2
~~~

Kết quả phù hợp với bộ mẫu có p101 (1.490.000 đồng). Nếu business yêu cầu giá trị tiền chính xác, nên dùng số nguyên đồng thay vì số thực lẻ và xây quy tắc scale khi cần.

### 7.4. Tìm kiếm TEXT

Lệnh tìm theo tên sản phẩm:

~~~redis
FT.SEARCH idx:lab:products:v1 "@name:phím" LIMIT 0 10 DIALECT 2
~~~

`TEXT` được xử lý bằng quy tắc phân tích token của Search (tokenization, case handling, stemming/stopwords, ngôn ngữ, dấu Unicode...) theo cấu hình và phiên bản. Không mặc định query “phim” không dấu sẽ luôn tìm được “phím” có dấu, hoặc mọi từ tiếng Việt được tách đúng như ứng dụng mong muốn.

Với tiếng Việt và nhiều ngôn ngữ, hãy tạo bộ test từ khóa thực tế: có dấu/không dấu, từ ghép, khoảng trắng, từ ngắn, chữ viết hoa, tên mã sản phẩm. Khi yêu cầu là tìm đúng **mã sản phẩm**, dùng một trường TAG hay lookup theo ID thường phù hợp hơn TEXT.

### 7.5. TAG khác TEXT như thế nào?

| Nhu cầu | Kiểu field phù hợp | Ví dụ |
|---|---|---|
| Lọc chính xác theo category | TAG | `@category:{keyboard}` |
| Lọc hãng đã chuẩn hóa | TAG | `@brand:{Aster}` |
| Tìm từ trong mô tả | TEXT | `@description:lap` (phụ thuộc tokenization và ngôn ngữ) |
| Tìm theo khoảng giá | NUMERIC | `@price:[0 2000000]` |
| Sắp xếp theo giá | NUMERIC + SORTABLE | `SORTBY price ASC` |

Không biến một field TAG thành TEXT chỉ để tránh escape ký tự; hai kiểu tạo **ngữ nghĩa tìm kiếm khác nhau**. Cũng không index cả TEXT và TAG cho mọi field nếu không có nhu cầu truy vấn tương ứng, vì index tốn bộ nhớ và công ghi.

## 8. Sắp xếp, giới hạn kết quả và chọn trường trả về

### 8.1. Sort theo trường đã khai báo SORTABLE

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard}" RETURN 3 $.name AS name $.price AS price $.brand AS brand SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

Kết quả dự kiến theo giá tăng (khi dữ liệu đầy đủ, không có ghi đồng thời):

1. p102 – 990.000 đồng.
2. p101 – 1.490.000 đồng.
3. p104 – 2.190.000 đồng.

`RETURN` chọn các trường được trả về; số `3` là số biểu thức trường được yêu cầu. `AS` đặt alias trong phản hồi. `SORTBY price ASC` sử dụng field alias `price` được khai báo `SORTABLE` khi tạo index.

Nếu hai sản phẩm có cùng giá, thứ tự giữa chúng không nhất thiết phù hợp với yêu cầu ổn định của API. Với trang kết quả cần thứ tự quyết định, thiết kế thêm tie-break hay chiến lược sort phù hợp với khả năng engine/phiên bản; không dựa vào thứ tự mặc định.

### 8.2. LIMIT là phân trang, không phải bằng chứng snapshot

~~~redis
FT.SEARCH idx:lab:products:v1 "*" LIMIT 0 10 DIALECT 2
FT.SEARCH idx:lab:products:v1 "*" LIMIT 10 10 DIALECT 2
~~~

`LIMIT offset count` trả một cửa sổ kết quả. Đối với kho lớn, offset sâu có thể đắt và khó đảm bảo ổn định khi dữ liệu thay đổi giữa hai truy vấn. Nếu index cập nhật giá/stock trong khi phân trang, tài liệu có thể di chuyển vị trí, dẫn tới lặp/bỏ sót.

Cần giới hạn tối đa page size ở API, sắp xếp nhất quán khi cần và đánh giá chiến lược cursor/keyset hoặc snapshot theo khả năng của engine và yêu cầu nghiệp vụ.

**Không chạy `FT.SEARCH idx "*"` không giới hạn** rồi tải toàn bộ hàng triệu tài liệu về Java để tự lọc. Đây là mục đích chính của một index: thu hẹp truy vấn và giới hạn dữ liệu trả về.

### 8.3. Trả ít field hơn giúp giảm network

Nếu giao diện danh sách chỉ cần tên, giá và hãng, đừng lấy toàn bộ JSON chứa mô tả dài, thông số, dữ liệu nội bộ. Dùng `RETURN` với các path/field cần thiết, hoặc `NOCONTENT` khi chỉ cần danh sách key.

Trong thực tế, có thể tìm danh sách ID/key trước rồi `JSON.GET` chi tiết theo nhu cầu. Cách hai bước này có thêm round trip và có thể quan sát dữ liệu đổi giữa bước tìm và bước đọc; phải xác định yêu cầu nhất quán của API.

## 9. FT.AGGREGATE cho thống kê theo thuộc tính

Khi engine hỗ trợ, `FT.AGGREGATE` có thể tổng hợp tập tài liệu được index theo nhóm, thay vì tải dữ liệu về Java rồi tự phân nhóm.

Ví dụ đếm số sản phẩm keyboard theo brand:

~~~redis
FT.AGGREGATE idx:lab:products:v1 "@category:{keyboard}" GROUPBY 1 @brand REDUCE COUNT 0 AS total DIALECT 2
~~~

Theo dữ liệu mẫu, nhóm **Aster** có 2 sản phẩm (p101, p104), **Nova** có 1 (p102). Thứ tự nhóm trong phản hồi không nhất thiết cố định nếu không sort.

Cần lưu ý:

- `FT.AGGREGATE` sử dụng những field và khả năng pipeline/aggregate mà engine hỗ trợ.
- Aggregation **không tự bảo đảm toàn bộ dữ liệu nguồn bất biến** trong khi nhiều writer đang cập nhật tài liệu.
- Tính toán trên rất nhiều tài liệu vẫn có chi phí; cân nhắc benchmark, giới hạn, cache và materialized result.
- Metric cần chính xác làm nguồn quyết toán hoặc giới hạn cứng nên dùng dữ liệu/transaction có thẩm quyền, không chỉ dựa vào kết quả search index.

Nếu môi trường không có `FT.AGGREGATE`, đừng suy từ việc `FT.SEARCH` hoạt động rằng aggregation nhất định khả dụng; phải kiểm tra riêng.

## 10. JSONPath lồng nhau và mảng nhiều giá trị

### 10.1. Index field lồng nhau

Đường dẫn:

~~~text
$.specs.layout
~~~

đã được khai báo:

~~~text
$.specs.layout AS layout TAG
~~~

Vì vậy có thể lọc layout:

~~~redis
FT.SEARCH idx:lab:products:v1 "@layout:{TKL}" LIMIT 0 10 DIALECT 2
~~~

Dự kiến p101 khớp. Nếu một document thiếu `specs.layout`, việc field đó có được index hay bị bỏ qua phụ thuộc quy tắc lập chỉ mục của engine. Không mặc định field thiếu và giá trị null tương đương một tag rỗng.

### 10.2. Mảng JSON

Ví dụ:

~~~json
{
  "tags": ["mechanical", "rgb", "compact"]
}
~~~

Khi phiên bản Search hỗ trợ index nhiều giá trị từ JSONPath, có thể cân nhắc trường dạng:

~~~text
$.tags[*] AS tags TAG
~~~

và truy vấn:

~~~text
@tags:{mechanical}
~~~

Tuy nhiên, **index mảng, kiểu field nhiều giá trị và cách trả kết quả phụ thuộc phiên bản Search cùng DIALECT**. Cần kiểm thử trên endpoint thực tế và xem tài liệu phiên bản trước khi đưa schema nhiều giá trị vào production.

Đừng thay index đang dùng bằng một schema mới chỉ vì muốn bổ sung `tags[*]`. Nên tạo version index khác trong migration, benchmark chi phí bộ nhớ, quan sát tài liệu cũ được index và kiểm chứng query.

### 10.3. NULL, missing và kiểu dữ liệu không khớp

JSON có thể chứa:

~~~json
{"price": null, "category": "keyboard"}
~~~

hoặc thiếu hẳn `price`. Một field được khai báo `NUMERIC` không thể tự biến mọi giá trị null, chuỗi `"1.000.000"` hoặc object thành một số phù hợp. Index có thể bỏ qua/ghi lỗi tương ứng theo cơ chế engine.

Quy tắc nên được mô tả ở tầng nghiệp vụ:

- `price` phải là JSON Number theo đơn vị VND, không là chuỗi có dấu phân cách hàng nghìn.
- `category` phải là tag đã chuẩn hóa.
- `stock` phải là số nguyên không âm nếu thể hiện lượng tồn kho.
- Field thiếu và null phải có nghĩa rõ ràng; API không tự mặc định thành 0 khi điều đó sai nghiệp vụ.

## 11. Cập nhật JSON và vòng đời của chỉ mục

### 11.1. Cập nhật một field đã index

Thay đổi giá p101 trong lab:

~~~redis
JSON.SET app:lab:products:p101 $.price 1750000
JSON.GET app:lab:products:p101 $.price
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[1700000 1800000]" LIMIT 0 10 DIALECT 2
~~~

Khi engine đã nhận cập nhật theo cơ chế triển khai, p101 phù hợp khoảng giá mới. Lưu ý lệnh cập nhật giá không tự tạo một sản phẩm mới; cùng key tiếp tục biểu diễn cùng thực thể.

Nếu tài liệu bị xóa:

~~~redis
DEL app:lab:products:p103
~~~

Index cũng phải phản ánh việc key nguồn không còn tồn tại theo cơ chế duy trì chỉ mục của engine. Cần kiểm chứng thời điểm kết quả Search thay đổi khi có tải, khởi tạo index, restart hoặc failover; không đưa ra cam kết read-after-write mạnh hơn mức engine và kiến trúc thực tế cung cấp.

### 11.2. Việc index dữ liệu có thể cần thời gian

Khi tạo index trên một prefix đã có rất nhiều tài liệu, engine có thể phải **index/backfill các key cũ** và thực hiện công việc nền. Trước khi xác nhận rollout xong, hãy theo dõi `FT.INFO` hoặc metric liên quan đến tiến độ/indexing errors (theo phiên bản).

Không chỉ dựa vào số key từ `DBSIZE` để kết luận index thiếu dữ liệu: Redis database có nhiều loại key, còn index chỉ xét prefix và tài liệu phù hợp schema. Ngược lại, một index có số lượng tài liệu thấp hơn dự kiến có thể do tài liệu không đúng kiểu, prefix, path hoặc lỗi index, không chỉ do lag.

### 11.3. Thay đổi schema index

Giả sử phiên bản mới cần index `$.rating AS rating NUMERIC`. Các cách cân nhắc:

- Dùng lệnh mở rộng schema index nếu phiên bản Search hỗ trợ, với quy tắc reindex dữ liệu cũ đã được xác minh.
- Hoặc **tạo index mới** `idx:lab:products:v2` với schema đầy đủ, để v1 còn phục vụ query trong lúc xây v2.
- So sánh số tài liệu, truy vấn mẫu, độ trễ, RAM và error count trước khi chuyển ứng dụng sang v2.
- Chuyển qua feature flag/config, duy trì đường rollback.
- Xóa index cũ sau khi hết cửa sổ rollback và không còn client dùng nó.

Không giả định `FT.ALTER` của mọi bản Search tự động backfill mọi field mới theo cùng một cách. Đối với migration quan trọng, kiểm thử trên bản phân phối thực tế; nhiều trường hợp xây lại index có kiểm soát dễ dự đoán hơn.

### 11.4. Xóa index khác xóa tài liệu

Khi muốn thu hồi chỉ mục thử nghiệm:

~~~redis
FT.DROPINDEX idx:lab:products:v1
~~~

Ở những phiên bản Search hỗ trợ cú pháp này, **`FT.DROPINDEX` không kèm `DD`** nhằm xóa index mà không chủ ý xóa các document nguồn. Tùy môi trường, cần kiểm chứng hành vi cụ thể.

**Tránh `FT.DROPINDEX index DD` nếu bạn chỉ muốn bỏ index**: tùy lệnh/phiên bản, tùy chọn `DD` yêu cầu xóa các document gắn với index, có thể làm mất dữ liệu thật. Chỉ dùng khi có kế hoạch xóa dữ liệu được phê duyệt và đã rà soát phạm vi key.

Cũng không dùng `FLUSHDB`, `FLUSHALL` hoặc `KEYS *` để dọn một index thử nghiệm trên hệ thống chung.

## 12. TTL và tính đúng của dữ liệu tìm kiếm

JSON documents có thể có TTL ở **cấp key**:

~~~redis
EXPIRE app:lab:products:p101 3600
TTL app:lab:products:p101
JSON.GET app:lab:products:p101 $.price
~~~

Nếu key hết hạn, tài liệu không còn là dữ liệu hiện hữu để truy vấn. Index phải được duy trì phù hợp với lifecycle của key; nhưng việc một kết quả Search xuất hiện ngay trước lúc TTL hết hạn không phải cam kết dữ liệu vẫn còn khi ứng dụng thực hiện `JSON.GET` sau đó.

Thiết kế API nên xử lý:

1. Search trả một document/key.
2. Key hết hạn hoặc bị cập nhật trước khi ứng dụng đọc chi tiết.
3. `JSON.GET` trả nil hoặc value khác với lúc search.
4. Ứng dụng xử lý như tình huống stale/missing theo hợp đồng, không coi là lỗi “Redis Search hỏng” ngay lập tức.

Nếu một catalog được cache và có thể tái dựng từ database, TTL ngắn có thể chấp nhận được. Nếu RedisJSON là **nguồn dữ liệu quan trọng**, cần xem xét lưu bền, backup, AOF/RDB, replication và failover, không chỉ index.

**Đừng dùng Search index làm nguồn sự thật cho tồn kho khi nhiều đơn hàng cạnh tranh.** Tìm theo `@stock:[1 +inf]` chỉ phục vụ discovery; bước đặt hàng phải kiểm tra và trừ tồn kho bằng transaction nghiệp vụ có thẩm quyền.

## 13. Redis Cluster, phân tán và multi-tenancy

### 13.1. JSON key và Search index không có cùng semantics như một transaction

`JSON.GET`/`JSON.SET` thường thao tác một key. Search index có thể truy vấn nhiều tài liệu trải trên nhiều key và, trong các bản phân phối Search có hỗ trợ clustering, có cơ chế tìm kiếm phân tán tương ứng.

**Không suy rằng một Redis Cluster chỉ vì hỗ trợ `JSON.GET` sẽ tự hỗ trợ index phân tán.** Cần kiểm tra bản phân phối, topology và cách triển khai Search/Query Engine ở môi trường thực tế.

Các lưu ý:

- Engine phải được triển khai tương thích với topology shard/cluster hiện có.
- Các chỉ mục được quản lý theo cơ chế Search của bản phân phối, không đơn thuần là một Redis key để `GET`.
- Tải tìm kiếm có thể phân tán hoặc tạo hotspot tùy dữ liệu, index, query và shard.
- Khi failover/resharding, cần kiểm tra khả năng khôi phục index, thời gian sẵn sàng và tính đầy đủ của kết quả.
- Dùng cùng client cluster/endpoint mà ứng dụng sẽ sử dụng; không thử trên node standalone rồi suy ra toàn cụm.

### 13.2. Prefix và tenant isolation

Ví dụ tổ chức key:

~~~text
app:tenant:t42:products:p101
app:tenant:t42:products:p102
app:tenant:t77:products:p201
~~~

Nếu tạo index với prefix `app:tenant:`, index có thể bao gồm tài liệu từ **nhiều tenant**. Lọc bằng field `tenantId` trong query có thể không đủ cho ranh giới bảo mật nếu ứng dụng quên filter, đặc biệt khi user có thể gửi query phức tạp.

Với dữ liệu cần cô lập mạnh, cân nhắc phân vùng namespace/index theo tenant, quyền lệnh/key, cơ chế authorization ở application gateway và database/network isolation theo yêu cầu. **Không dùng chỉ một điều kiện TAG trong query làm cơ chế bảo vệ duy nhất** cho dữ liệu nhạy cảm.

### 13.3. Không dùng query string làm ACL

Đầu vào API có thể chứa ký tự đặc biệt của Search query language. Ví dụ một giá trị `category` chưa kiểm tra có thể thay đổi ý nghĩa biểu thức truy vấn nếu ghép thẳng:

~~~text
query = "@category:{" + userInput + "}"
~~~

Thay vào đó:

- Áp dụng whitelist cho enum category/brand khi có thể.
- Validate numeric min/max và giới hạn chúng theo nghiệp vụ.
- Escape hoặc tham số hóa input theo API/query dialect mà engine/client hỗ trợ.
- Áp dụng kiểm tra quyền tenant và quyền xem tài liệu **ngoài** query text.
- Giới hạn độ dài query, số filter, page size và thời gian xử lý.

Thậm chí query được escape đúng vẫn có thể gây tải lớn nếu cho phép wildcard rộng hoặc phân trang sâu. Phải kiểm soát cả tài nguyên, không chỉ cú pháp.

## 14. Java/Jedis: tích hợp tìm kiếm có kiểm soát

### 14.1. Client Java phải có cả API và server capability

Với Java, có thể dùng Jedis hoặc một thư viện Redis tương thích cung cấp các API Search. Chữ ký cụ thể thay đổi theo phiên bản; ví dụ sau dùng **mẫu API quen thuộc** của Jedis Search:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.search.Query;
import redis.clients.jedis.search.SearchResult;

public class ProductSearchExample {
    private static final String INDEX = "idx:lab:products:v1";

    public static void main(String[] args) {
        // Chỉ chạy khi Redis server thật sự hỗ trợ FT.SEARCH và đã tạo INDEX.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String expression =
                "@category:{keyboard} @price:[0 2000000] @stock:[1 +inf]";

            Query query = new Query(expression).limit(0, 10);
            SearchResult result = jedis.ftSearch(INDEX, query);

            System.out.println("Matched: " + result.getTotalResults());
            // Duyệt tài liệu theo API của Jedis version đang dùng,
            // chỉ lấy field cần cho DTO, không mặc định mọi field luôn tồn tại.
        }
    }
}
~~~

**Lưu ý phiên bản:** package, overload, lớp `Query`, kiểu result và API trong Jedis có thể khác giữa các thế hệ thư viện. Đoạn trên minh họa luồng truy vấn, không phải một cam kết biên dịch cho mọi version. Cần đối chiếu dependency thực tế và chạy integration test với Redis có Search.

Nếu server thiếu Search, thêm dependency có API `ftSearch` **không xử lý được** lỗi `unknown command 'FT.SEARCH'`.

### 14.2. Không ghép dữ liệu người dùng trực tiếp vào query

Ví dụ ứng dụng nhận `category` và `maxPriceVnd`:

~~~java
String category = requestCategory; // Đầu vào từ API: phải validate.
long maxPriceVnd = requestMaxPrice;

// Chỉ dùng enum/whitelist có sẵn để tránh query injection.
if (!java.util.Set.of("keyboard", "mouse", "monitor")
        .contains(category)) {
    throw new IllegalArgumentException("Invalid category");
}

if (maxPriceVnd < 0 || maxPriceVnd > 100_000_000L) {
    throw new IllegalArgumentException("Invalid price range");
}

String expression = "@category:{" + category
    + "} @price:[0 " + maxPriceVnd + "]";
~~~

Mẫu whitelist giúp ví dụ đơn giản; với tìm kiếm TEXT tự do hoặc TAG có ký tự đặc biệt, phải dùng escape/parameter binding phù hợp engine/client, không áp dụng một quy tắc escape tự phát cho mọi trường.

Nên giới hạn query complexity, timeout, page size, số lượng kết quả và log tránh dữ liệu nhạy cảm. Kết quả Search phải được kiểm soát quyền truy cập trước khi trả tới người dùng.

### 14.3. DTO và lớp truy cập dữ liệu

Một kiến trúc Java hợp lý:

~~~text
ProductSearchService
    |
    +-- checkSupportedCapabilities()
    |
    +-- validateFilters()
    |
    +-- SearchRepository.ftSearch(index, query)
    |
    +-- mapHitsToProductSummary()
    |
    +-- verifyAuthorizationAndHydrateIfNeeded()
    |
    +-- returnPaginatedResponse()
~~~

Nếu application chỉ cần danh sách sản phẩm, hãy tạo DTO tối thiểu như `id`, `name`, `price`. Không serialize toàn bộ dữ liệu nội bộ vào API chỉ vì index có field đó.

Đối với product detail, có thể gọi `JSON.GET` theo key. Phải xử lý key không còn hoặc thay đổi trong khoảng giữa search và lookup.

## 15. Khi thiếu JSON hoặc Search: phương án thay thế

Không phải lúc nào cũng cần Search. Lựa chọn tùy khả năng server và mẫu truy cập:

| Khả năng thực tế | Phương án khả thi | Đánh đổi |
|---|---|---|
| Chỉ có Redis core String | Lưu JSON text bằng `SET`/`GET`; tìm theo ID hoặc index riêng do ứng dụng quản lý | Không có tìm full-text theo field trên server |
| Có Redis Hash | Lưu field phẳng; tạo Set/Sorted Set chỉ mục thủ công theo category/price khi thật sự cần | Phải duy trì tính nhất quán giữa data và secondary keys |
| Có RedisJSON nhưng không Search | Dùng `JSON.SET`/`JSON.GET` theo key, tạo danh sách ID từ nguồn chính | Không có `FT.SEARCH` trên tài liệu |
| Có Search nhưng không có `ON JSON` | Có thể index Hash khi bản phân phối hỗ trợ, hoặc chọn schema khác | Không dùng trực tiếp JSONPath như minh họa |
| Có cả JSON và Search | Dùng `FT.CREATE ON JSON` với schema có kiểm soát | Tốn index RAM, CPU và chi phí vận hành |
| Nhu cầu truy vấn/transaction phức tạp | Database/search engine phù hợp làm nguồn chính | Cần đồng bộ cache/search và quản trị dữ liệu |

**Index thủ công trên Redis Set** ví dụ một Set `category:keyboard:product-ids` có thể trả các ID keyboard chính xác, nhưng filter giá sẽ phải dùng thêm Sorted Set hoặc hệ thống query khác. Mỗi lần update category/price phải cập nhật cả dữ liệu và chỉ mục, cần transaction hoặc reconciliation; Redis không tự đồng bộ những key thủ công đó.

Nếu ứng dụng cần truy vấn rất nhiều điều kiện, facets, relevance ranking, ngôn ngữ đa dạng hoặc phân tích dữ liệu phức tạp, nên đánh giá công cụ tìm kiếm chuyên dụng hoặc database phù hợp thay vì cố mô phỏng đầy đủ bằng `SCAN`/Set.

**Không chuyển sang quét `SCAN` toàn bộ key mỗi request** như một fallback âm thầm. Với dữ liệu lớn, cách này dễ gây p99 cao và phản hồi không nhất quán trong lúc key đang thay đổi.

## 16. Chi phí index, giám sát và benchmark

### 16.1. Vì sao Search cần thêm RAM?

Một JSON document nhỏ có thể tạo nhiều mục index:

- TEXT: từ/token, posting lists và các thông tin liên quan.
- TAG: ánh xạ tag → tập tài liệu.
- NUMERIC: cấu trúc hỗ trợ truy vấn khoảng và sắp xếp.
- SORTABLE: metadata/phần lưu cần cho sắp xếp.
- Metadata của index, tài liệu và đường dẫn.

Do đó, chi phí tổng hệ thống không chỉ là byte JSON. Khi thêm index nhiều field, tổng RAM có thể tăng đáng kể so với chỉ lưu String JSON. Không có quy tắc cố định “index chỉ tốn 10% kích thước JSON” cho mọi workload.

Các phép đo hữu ích:

~~~redis
FT.INFO idx:lab:products:v1
INFO memory
INFO commandstats
INFO clients
SLOWLOG GET 10
~~~

`FT.INFO` cung cấp thống kê của index theo engine; `INFO memory` là bộ nhớ Redis instance; `SLOWLOG` ghi những lệnh vượt ngưỡng thời gian thực thi trên server, **không gồm** toàn bộ thời gian chờ pool/mạng phía Java.

### 16.2. Benchmark theo workload thực tế

| Nhóm chỉ số | Ví dụ kiểm tra |
|---|---|
| Số tài liệu | 10.000, 100.000, 1.000.000 JSON docs với phân bố size đại diện |
| Index size | RAM và metadata sau khi tạo schema tối thiểu, rồi thêm từng field |
| Thời gian build | Thời gian index sẵn sàng, tiến độ và lỗi khi quét dữ liệu cũ |
| Query latency | p50/p95/p99 cho TAG, NUMERIC, TEXT, sort, aggregate |
| Chi phí ghi | Throughput/latency `JSON.SET` khi có và không có index |
| Network | Bytes trả về với `RETURN` hẹp so với cả document |
| TTL/lifecycle | Kết quả khi key hết hạn/xóa, write trong lúc tạo index |
| Cluster | Phân bố query và dữ liệu theo shard, failover/resharding |
| Resource limit | Memory pressure, eviction, timeout, slow query |
| Độ chính xác | So sánh Search với nguồn dữ liệu thật, xử lý missing/error |

Đo với cùng bộ dữ liệu và cùng query trên môi trường đại diện. Nếu thêm index giúp search từ vài giây xuống hàng chục mili giây nhưng làm chậm đáng kể các luồng ghi nóng, cần đánh giá **tổng workload**, không chỉ một con số latency đẹp.

### 16.3. Điều kiện để coi index “đã sẵn sàng”

Một kế hoạch rollout có thể quy định:

1. Server và ACL hỗ trợ đầy đủ lệnh cần thiết.
2. Index v2 đã được tạo, không còn công việc backfill đáng kể và không có indexing error chưa xử lý.
3. Số tài liệu và query mẫu được đối chiếu với nguồn JSON/database.
4. p95/p99, RAM, ghi/đọc và replication trong ngưỡng.
5. Các truy vấn quan trọng (TAG/NUMERIC/TEXT, sort, JSONPath) có integration test PASS.
6. Có feature flag chuyển query về index cũ hoặc phương án tạm khi thiếu khả năng.
7. Kế hoạch rollback không yêu cầu xóa dữ liệu nguồn.

Không đồng nhất “lệnh `FT.CREATE` trả OK” với “index đã được xây đầy đủ và ứng dụng có thể dựa vào kết quả”.

## 17. Lỗi thường gặp và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `unknown command 'FT.CREATE'` | Server không có Search hoặc nhầm endpoint/proxy | `COMMAND INFO FT.CREATE`, kiểm tra bản phân phối |
| `unknown command 'JSON.SET'` | Server không hỗ trợ JSON | Kiểm tra JSON capability độc lập với Search |
| `NOPERM` | ACL không cho phép lệnh/index/key | Kiểm tra chính sách quyền, không mặc định thiếu module |
| `Unknown Index name` | Sai tên index, chưa tạo hoặc nối nhầm Redis | `FT.INFO`, endpoint và config ứng dụng |
| Query trả 0 dù JSON.GET có dữ liệu | Prefix/index/schema/path sai, document chưa được index, lọc sai | `FT.INFO`, kiểm tra document và field type |
| Search trả ít tài liệu hơn dự kiến khi vừa FT.CREATE | Index backfill chưa xong hoặc có lỗi index | Theo dõi tiến độ và index errors |
| `@price:[...]` không khớp | Field chưa index NUMERIC, giá lưu dạng String/null, nhầm đơn vị | Kiểm tra JSON schema và index |
| `@category:{...}` không khớp | TAG thiếu/khác chuẩn, special characters không escape | Kiểm tra alias, document, giá trị tag |
| Tìm tiếng Việt có dấu không như kỳ vọng | Tokenization/normalization/analyzer không phù hợp | Test ngôn ngữ thực tế và cấu hình Search |
| Kết quả phân trang trùng/thiếu | Sort không ổn định hoặc tài liệu cập nhật giữa các trang | Thiết kế sort/pagination và SLA consistency |
| Key trong kết quả Search đã hết hạn khi GET | Race giữa search và đọc chi tiết | Xử lý nil/missing và refresh |
| Index chiếm nhiều RAM | Quá nhiều field, TEXT dài, SORTABLE, nhiều index chồng nhau | `FT.INFO`, benchmark schema tối thiểu |
| `FT.DROPINDEX ... DD` làm mất tài liệu | Dùng biến thể xóa kèm documents | Không dùng DD nếu chỉ cần bỏ index |
| Staging chạy, production không | Khác image, gói tính năng, ACL hoặc topology | Capability check cho từng environment |
| Kết quả trả dữ liệu tenant khác | Index/prefix quá rộng, thiếu authorization | Rà soát ranh giới tenant và quyền ở ứng dụng |

## 18. Bài thực hành

Chỉ thực hiện trên Redis **dành riêng cho thực hành** và prefix `app:lab:`. Các bài có lệnh `FT.CREATE`/`FT.DROPINDEX` cần server có cả JSON và Search; không tự cài module hoặc bật tính năng trên production.

### Bài 1 — Kiểm tra khả năng

~~~redis
PING
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
COMMAND INFO FT.AGGREGATE
MODULE LIST
~~~

**Yêu cầu:** ghi lại lệnh nào hoạt động với tài khoản hiện tại và phân loại `unknown command`, `NOPERM`, server thiếu tính năng hay thiếu quyền introspection. Giải thích vì sao chỉ có `JSON.GET` chưa đủ chứng minh Search được hỗ trợ.

### Bài 2 — Lưu JSON và tạo index

Dùng năm sản phẩm ở phần 5, sau đó tạo index `idx:lab:products:v1` bằng `FT.CREATE ... ON JSON` ở phần 6.

**Yêu cầu:** đọc `FT.INFO`, xác nhận index ghi nhận đủ tài liệu sau khi build ổn định. Giải thích tác dụng của `PREFIX`, `SCHEMA`, JSONPath, alias và `SORTABLE`.

### Bài 3 — Lọc category và giá

~~~redis
FT.SEARCH idx:lab:products:v1 "@category:{keyboard}" LIMIT 0 10 DIALECT 2
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @price:[0 2000000]" LIMIT 0 10 DIALECT 2
FT.SEARCH idx:lab:products:v1 "@category:{keyboard} @stock:[1 +inf]" LIMIT 0 10 DIALECT 2
~~~

**Yêu cầu:** xác định các ID được trả về theo dữ liệu mẫu. Giải thích vì sao lọc bằng TAG/Numeric không cần tải mọi JSON về Java; so sánh với `JSON.GET` theo key.

### Bài 4 — Sắp xếp và giới hạn phản hồi

Thực hiện query category keyboard có `SORTBY price ASC`, `LIMIT 0 2` và `RETURN` chỉ ba field name/price/brand.

**Yêu cầu:** so sánh phản hồi với `FT.SEARCH` mặc định và ghi nhận vấn đề phân trang khi một sản phẩm đổi giá trong lúc truy vấn.

### Bài 5 — Cập nhật JSON sau khi index

~~~redis
JSON.SET app:lab:products:p101 $.price 1750000
FT.SEARCH idx:lab:products:v1 "@price:[1700000 1800000]" LIMIT 0 10 DIALECT 2
JSON.GET app:lab:products:p101 $.price
~~~

**Yêu cầu:** giải thích vì sao thay field JSON cần được phản ánh trong index; cách xử lý khi index mới đang backfill hoặc đã xảy ra race giữa query và lookup.

### Bài 6 — Thiết kế index cho JSON lồng nhau

Cho tài liệu:

~~~json
{
  "id": "course-42",
  "title": "Redis cho Java",
  "level": "intermediate",
  "priceVnd": 1200000,
  "metrics": {"learners": 350},
  "tags": ["redis", "java"]
}
~~~

Hãy chọn field TEXT/TAG/NUMERIC, alias và JSONPath phù hợp cho yêu cầu tìm theo tiêu đề, lọc cấp độ, khoảng giá và số người học tối thiểu. Nếu index tags array, trình bày điều kiện hỗ trợ multi-value của phiên bản và cách kiểm chứng.

### Bài 7 — Tình huống không hỗ trợ Search

Redis managed của dự án hỗ trợ `JSON.GET` nhưng trả `unknown command 'FT.SEARCH'`. Hãy đề xuất giải pháp dùng nguồn database/search engine hoặc index thủ công với Redis Set/Sorted Set cho query có phạm vi nhỏ.

**Yêu cầu:** nêu cách giữ dữ liệu và secondary index nhất quán, tránh `SCAN` toàn keyspace mỗi request, và không tự bật chức năng chưa được provider hỗ trợ.

### Bài 8 — Rollout schema v2 và rollback

Cần thêm `rating`, thêm tag trong `tags[*]` và thay quy tắc tìm tiếng Việt. Hãy lập lộ trình tạo index v2, benchmark/index backfill, chạy canary, kiểm tra phân quyền tenant, đổi feature flag và thu hồi v1 bằng `FT.DROPINDEX` không kèm `DD`.

## 19. Câu hỏi tự kiểm tra

1. Vì sao `JSON.GET key $.price` không đủ để tìm mọi key có giá dưới 2 triệu?
2. RedisJSON và Redis Search có phải cùng một khả năng không? Khi nào cần cả hai?
3. `FT.CREATE ... ON JSON` khác gì với việc `SET` chứa JSON text?
4. Vai trò của `PREFIX`, `SCHEMA`, `AS` và `SORTABLE` là gì?
5. Khi nào chọn field TAG, TEXT hoặc NUMERIC?
6. `FT.SEARCH` có tự đảm bảo mọi tài liệu đang được backfill đều đã xuất hiện không?
7. Cú pháp nào lọc `category = keyboard` và `price` trong khoảng 0–2 triệu?
8. Vì sao giá VND nên lưu như số nguyên có đơn vị rõ ràng?
9. `FT.SEARCH ... LIMIT` có bảo đảm phân trang ổn định khi giá/stock thay đổi không?
10. Vì sao Search index không tự thực thi ranh giới tenant và quyền truy cập nghiệp vụ?
11. Muốn index một trường lồng nhau như `specs.layout` cần khai báo gì?
12. Trước khi index một JSON array nhiều giá trị, cần xác minh điều gì?
13. Điều gì có thể xảy ra nếu key hết TTL sau khi Search nhưng trước `JSON.GET`?
14. Redis Cluster core có JSON có đủ để khẳng định hỗ trợ Search phân tán không?
15. `FT.DROPINDEX idx` khác gì với biến thể có `DD`?
16. Vì sao chỉ số `redis_version` hoặc việc Jedis có API Search không chứng minh server hỗ trợ Search?
17. Khi nào nên dùng database/search engine khác thay cho Redis Search?
18. Những chỉ số nào cần đo khi thêm một index thứ cấp mới?

**Ghi nhớ:** RedisJSON giúp thao tác tài liệu **khi đã biết key**; Search/Query Engine giúp tìm **những key/tài liệu khớp điều kiện** thông qua index thứ cấp. Chỉ sử dụng `FT.CREATE ... ON JSON` khi **server, bản phân phối, quyền ACL và cú pháp được kiểm chứng**. Thiết kế index theo query thật, chọn đúng TEXT/TAG/NUMERIC, giới hạn prefix/tenant và phản hồi, kiểm soát chi phí RAM/ghi và vòng đời index. Search index không thay thế transaction, nguồn dữ liệu có thẩm quyền hoặc kiểm tra quyền; migration cần backfill, đối chiếu, feature flag và rollback không xóa tài liệu nguồn.
