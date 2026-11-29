# Trường văn bản, TAG, NUMERIC và GEO trong Redis Search

Redis không chỉ phục vụ truy cập theo **key**. Khi có **Redis Search / Redis Query Engine**, ứng dụng có thể định nghĩa một **chỉ mục (index)** trên các thuộc tính của Hash hoặc JSON rồi tìm kiếm bằng từ khóa, lọc danh mục, khoảng số và khoảng cách địa lý. Bốn loại trường quan trọng trong một schema tìm kiếm là **`TEXT`, `TAG`, `NUMERIC` và `GEO`**. Chúng có cách phân tích dữ liệu, ngữ nghĩa truy vấn và chi phí vận hành khác nhau.

Trong chương **Tìm kiếm và vector** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bài này giải thích cách chọn đúng kiểu trường và kết hợp chúng với các lệnh `FT.CREATE`, `FT.SEARCH`, `FT.INFO` trong Redis. Kiến thức được đặt trong bối cảnh thiết kế khóa, bộ nhớ, TTL, Redis Cluster, Java client, caching và hiệu năng. **Trường VECTOR** phục vụ embedding/nearest-neighbor là một chủ đề liên quan nhưng **không thay thế** bốn loại trường được học ở đây.

**Mục tiêu học tập:** sau bài này, bạn có thể:

1. Tạo index và phân biệt kiểu dữ liệu gốc Hash/JSON với kiểu trường trong **schema tìm kiếm**.
2. Chọn `TEXT` để tìm từ/ngữ, `TAG` để so khớp nhãn, `NUMERIC` để lọc khoảng giá trị và `GEO` để lọc điểm trong bán kính.
3. Viết và kiểm tra những truy vấn `FT.SEARCH` kết hợp nhiều điều kiện, giới hạn kết quả và sắp xếp.
4. Hiểu vấn đề phân tích từ, escape cú pháp, đơn vị giá trị, thứ tự tọa độ, dữ liệu thiếu và quyền truy cập.
5. Nhận diện chi phí lập chỉ mục, cập nhật dữ liệu, truy vấn có độ chọn lọc thấp và những giới hạn của Redis Search trong production.
6. Tích hợp lệnh tìm kiếm vào Java theo cách có kiểm soát và thử nghiệm trên Redis riêng.

## 1. Phân biệt Redis core, dữ liệu nguồn và Search index

Một key Hash có thể chứa các field `title`, `category`, `price` và `location`. Nếu ứng dụng chỉ dùng Redis core, ta đọc field bằng `HGET`/`HMGET`; Redis **không tự hiểu** rằng cần tìm tất cả sản phẩm có `price` trong khoảng 500.000–1.000.000.

Khi Search được bật, ứng dụng có thể định nghĩa schema:

```text
Redis Hash key: lab:search:product:1001
  title      = "Ban phim co"
  category   = "keyboard,gaming"
  price      = "1250000"
  location   = "106.7009,10.7769"

Search index: idx:lab:products
  title      -> TEXT
  category   -> TAG
  price      -> NUMERIC
  location   -> GEO
```

`FT.SEARCH` dùng index để tìm tài liệu thỏa điều kiện mà không cần ứng dụng quét thủ công mọi Redis key.

### 1.1. Search có sẵn trên mọi Redis server không?

Không phải mọi bản cài Redis cũ đều hỗ trợ `FT.CREATE`/`FT.SEARCH`. Trước đây những lệnh này đến từ **RedisSearch** (thường phân phối qua Redis Stack hoặc module tương ứng); trên các nhánh Redis mới có Redis Query Engine tích hợp, khả năng cụ thể còn phụ thuộc bản phân phối và cấu hình.

Trước khi thực hành, kiểm tra trên server **đã bật Search**:

```redis
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
```

Nếu server báo `unknown command` với `FT.CREATE`, **không thể sửa bằng cách gọi `HSET` khác**; cần môi trường Redis có chức năng Search tương ứng. Cú pháp và một số tùy chọn có thể khác giữa các phiên bản, vì vậy các ví dụ nên được đối chiếu trên phiên bản đang triển khai.

### 1.2. Kiểu field không đồng nghĩa kiểu key Redis

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Redis key | `lab:search:product:1001` | Định danh một tài liệu |
| Kiểu dữ liệu nguồn | `HASH` hoặc `JSON` | Nơi lưu thuộc tính gốc |
| Index | `idx:lab:products` | Cấu trúc phục vụ truy vấn trên các tài liệu khớp quy tắc |
| Trường `TEXT` | `title` | Được phân tích thành từ/token để tìm kiếm |
| Trường `TAG` | `category` | Danh mục hoặc nhãn để lọc |
| Trường `NUMERIC` | `price` | Số để lọc theo khoảng |
| Trường `GEO` | `location` | Tọa độ điểm để lọc theo vùng gần |

`TYPE lab:search:product:1001` vẫn trả `hash`, không phải `text`/`tag`/`numeric`/`geo`. Bốn tên ở trên là **kiểu khai báo trong Search schema**.

## 2. Chuẩn bị bộ dữ liệu thử nghiệm nhất quán

Ví dụ xuyên suốt dùng một danh mục sản phẩm giả lập. Các giá trị chỉ nhằm học truy vấn; không đại diện giá bán hoặc địa điểm của doanh nghiệp có thật.

| ID | Title | Category (TAG) | Price (VND) | Stock | Location |
| --- | --- | --- | ---: | ---: | --- |
| 1001 | Ban phim co | keyboard, gaming | 1.250.000 | 15 | 106.7009,10.7769 |
| 1002 | Ban phim van phong | keyboard, office | 650.000 | 20 | 106.7050,10.7800 |
| 1003 | Chuot gaming | mouse, gaming | 890.000 | 30 | 106.6900,10.7700 |
| 1004 | Tai nghe Bluetooth | audio, wireless | 1.490.000 | 8 | 106.7200,10.7950 |

Trong các ví dụ, tiền được lưu là **số nguyên VND**, không có dấu phân cách hàng nghìn. Tọa độ luôn theo thứ tự **longitude,latitude** (*kinh độ, vĩ độ*).

### 2.1. Tạo index trên Hash

Chạy các lệnh dưới đây trong một phiên `redis-cli` nối tới Redis hỗ trợ Search. Cần tạo index **trước khi** thêm bộ dữ liệu để dễ thấy dữ liệu mới được ghi được lập chỉ mục. Nếu đã có index tên trùng, hãy dùng một tên index lab khác hoặc làm sạch đúng tài nguyên lab đã tạo.

```redis
FT.CREATE idx:lab:products ON HASH PREFIX 1 "lab:search:product:" SCHEMA title TEXT WEIGHT 2.0 SORTABLE description TEXT category TAG SEPARATOR "," brand TAG SEPARATOR "," price NUMERIC SORTABLE stock NUMERIC location GEO
```

Ý nghĩa các phần:

- `idx:lab:products`: tên **index**, không phải tên một Hash sản phẩm.
- `ON HASH`: chỉ mục lấy dữ liệu từ các key Redis Hash.
- `PREFIX 1 "lab:search:product:"`: xét các key khớp tiền tố này.
- `SCHEMA`: mô tả field nào cần lập chỉ mục và cách xử lý từng field.
- `title TEXT WEIGHT 2.0`: dùng `title` cho tìm kiếm toàn văn, có trọng số cao hơn mặc định khi tính độ liên quan.
- `category TAG SEPARATOR ","`: tách nhãn từ chuỗi dấu phẩy trên Hash.
- `price NUMERIC SORTABLE`: lọc khoảng giá, cho phép dùng trường này trong `SORTBY`.
- `location GEO`: hiểu chuỗi tọa độ theo định dạng kinh độ–vĩ độ.

**Chú ý:** Redis không tự tạo index cho mọi Hash khác tiền tố. Những key nằm ngoài `lab:search:product:` có thể vẫn tồn tại nhưng **không được tìm bằng index này**.

### 2.2. Thêm bốn tài liệu nguồn

```redis
HSET lab:search:product:1001 title "Ban phim co" description "Ban phim gaming co hoc" category "keyboard,gaming" brand "Nexa" price 1250000 stock 15 location "106.7009,10.7769"
HSET lab:search:product:1002 title "Ban phim van phong" description "Ban phim lam viec em" category "keyboard,office" brand "Nexa" price 650000 stock 20 location "106.7050,10.7800"
HSET lab:search:product:1003 title "Chuot gaming" description "Chuot cho game thu" category "mouse,gaming" brand "Lumo" price 890000 stock 30 location "106.6900,10.7700"
HSET lab:search:product:1004 title "Tai nghe Bluetooth" description "Tai nghe khong day" category "audio,wireless" brand "Lumo" price 1490000 stock 8 location "106.7200,10.7950"
```

Đọc dữ liệu gốc bằng:

```redis
HGETALL lab:search:product:1001
TYPE lab:search:product:1001
FT.INFO idx:lab:products
FT.SEARCH idx:lab:products "*" LIMIT 0 10
```

`FT.SEARCH ... "*"` là truy vấn **tất cả tài liệu mà index đang nhận diện**, hữu ích trên bộ lab nhỏ nhưng có thể rất nặng trên index lớn. Nếu index vừa tạo trên kho dữ liệu đã tồn tại, quá trình xây chỉ mục ban đầu có thể mất thời gian; cần xem thông tin index và kiểm tra lại thay vì lập tức kết luận dữ liệu đã mất.

## 3. TEXT: trường tìm kiếm văn bản toàn phần

`TEXT` thích hợp với title, mô tả và nội dung cần tìm theo **từ khóa**, nhiều từ, cụm từ hoặc cấu trúc truy vấn toàn văn. Search engine thường phân tích văn bản thành token, có thể áp dụng normalization, stemming hoặc stopwords tùy ngôn ngữ, cấu hình và phiên bản.

Ví dụ khai báo trong schema:

```text
title TEXT WEIGHT 2.0 SORTABLE
description TEXT
```

### 3.1. Tìm theo token và trường cụ thể

```redis
FT.SEARCH idx:lab:products "gaming"
FT.SEARCH idx:lab:products "@title:phim"
FT.SEARCH idx:lab:products "@description:game"
```

Mục đích:

- `"gaming"`: tìm trong những trường `TEXT` được index mà không chỉ đích danh trường.
- `@title:phim`: chỉ tìm token theo trường `title`.
- `@description:game`: chỉ tìm trong `description`.

Kết quả thật có thể chịu ảnh hưởng tokenizer, stemming và ngôn ngữ. Đặc biệt, tiếng Việt có đặc điểm ghép tiếng bằng dấu cách; **không nên mặc định một Search configuration được tối ưu cho tiếng Anh đã hiểu đúng phân đoạn từ tiếng Việt**. Cần thử tập dữ liệu mẫu có dấu, không dấu, từ ghép và trường hợp viết tắt để chọn analyzer và cách chuẩn hóa đầu vào phù hợp.

### 3.2. Nhiều từ, cụm từ và độ liên quan

```redis
FT.SEARCH idx:lab:products "ban phim"
FT.SEARCH idx:lab:products "@title:(ban phim)"
FT.SEARCH idx:lab:products '@title:"ban phim"'
```

Các biểu thức có ý nghĩa khác nhau:

- `ban phim`: tìm bằng hai thuật ngữ theo ngữ nghĩa truy vấn toàn văn mặc định.
- `@title:(ban phim)`: ràng buộc nhóm từ khóa vào trường `title`.
- `@title:"ban phim"`: tìm **cụm từ** trong `title`, nhạy hơn với quan hệ vị trí token.

Không dựa vào thứ tự trả về mặc định để suy rằng sản phẩm đầu tiên luôn có giá thấp nhất. Relevance ranking dùng cơ chế chấm điểm của Search; nếu nghiệp vụ yêu cầu sắp xếp theo giá, dùng `SORTBY price` trên trường có đánh dấu `SORTABLE`.

### 3.3. Stemming, stopwords và NOSTEM

Khi tạo schema, có thể khai báo:

```text
title TEXT NOSTEM
```

`NOSTEM` tắt stemming cho trường, hữu ích với mã thuật ngữ hoặc tên riêng không nên mở rộng dạng từ. Nhưng nó **không biến TEXT thành exact equality**. Cần so khớp SKU, trạng thái hoặc nhãn chính xác thường phù hợp với `TAG` hơn.

Một số ngôn ngữ có xử lý stemming/stopwords riêng; độ hỗ trợ và hành vi thực tế cần kiểm tra theo phiên bản Redis Search đang dùng. Với dữ liệu tiếng Việt, nên thử nghiệm trực tiếp trước khi cam kết chất lượng tìm kiếm đa ngôn ngữ.

### 3.4. TEXT không phù hợp với mọi điều kiện

Chẳng hạn field `status` chỉ có `active`/`inactive`, hoặc `sku` phải khớp chính xác `KB-1001`. Nếu dùng TEXT, tokenizer có thể tách dấu gạch ngang, dẫn tới kết quả không tương ứng với yêu cầu **so sánh nguyên chuỗi**. Khi mục tiêu là lọc những giá trị rời rạc, hãy dùng TAG hoặc cách tra key trực tiếp.

## 4. TAG: nhãn, danh mục và giá trị rời rạc

`TAG` được thiết kế để lọc những giá trị như:

- Danh mục hàng hóa (`keyboard`, `mouse`, `audio`).
- Nhãn đặc tính (`gaming`, `wireless`).
- Trạng thái (`published`, `draft`).
- Mã quốc gia, mã khu vực, tenant hoặc SKU khi cần so khớp theo giá trị.

Khác `TEXT`, TAG không thực hiện stemming như tìm kiếm từ ngữ thông thường. Giá trị TAG thường được chuẩn hóa cho lọc **theo nhãn**, thay vì coi mỗi từ trong mô tả là từ khóa.

### 4.1. Khai báo TAG và dấu phân cách trên Hash

Trong schema lab:

```text
category TAG SEPARATOR ","
brand TAG SEPARATOR ","
```

Ví dụ nguồn:

```text
category = "keyboard,gaming"
```

Redis Search hiểu đó là hai tag `keyboard` và `gaming` theo dấu phân cách đã khai báo. Với Hash, trường TAG thường dùng **dấu phẩy** để chứa nhiều tag; việc quy định `SEPARATOR ","` rõ ràng giúp schema dễ đọc.

**Đừng tự mặc định quy tắc tách TAG của JSON giống Hash.** Với dữ liệu JSON, có thể khai báo JSONPath tới phần tử của mảng và ánh xạ mỗi phần tử thành tag; cần kiểm tra cách lập index theo JSONPath và phiên bản được hỗ trợ.

### 4.2. Truy vấn TAG với ngoặc nhọn

```redis
FT.SEARCH idx:lab:products "@category:{keyboard}"
FT.SEARCH idx:lab:products "@category:{gaming}"
FT.SEARCH idx:lab:products "@category:{keyboard|mouse}"
FT.SEARCH idx:lab:products "@brand:{Nexa}"
```

Trong bộ dữ liệu:

- `@category:{keyboard}` khớp các sản phẩm 1001 và 1002.
- `@category:{gaming}` khớp 1001 và 1003.
- `@category:{keyboard|mouse}` khớp các tài liệu có **một trong hai nhãn**.
- `@brand:{Nexa}` khớp 1001 và 1002.

Thông thường TAG là **không phân biệt chữ hoa/chữ thường** theo cấu hình mặc định; schema có thể hỗ trợ `CASESENSITIVE` khi cần. Đừng tự giả định normalization Unicode, dấu tiếng Việt hoặc khoảng trắng luôn giống nhau trong mọi phiên bản.

### 4.3. Escape ký tự đặc biệt và tag có nhiều từ

Ký tự như khoảng trắng, dấu `-`, `|`, `{`, `}` hoặc dấu gạch chéo có thể mang ý nghĩa trong cú pháp truy vấn. Khi tag có nhiều từ, ví dụ `smart home`, câu truy vấn cần escape đúng theo dialect và parser:

```text
@category:{smart\ home}
```

Trong ví dụ trên dấu `\` trước dấu cách là **một phần của chuỗi truy vấn gửi tới Redis**, không phải ký tự dùng để phân tách tên key.

Nguyên tắc thực tế:

1. Chuẩn hóa tag ở bước ghi (ví dụ mã `smart_home` hoặc một danh mục dùng enum).
2. Dùng hàm escape query của client đã kiểm thử; không ghép trực tiếp dữ liệu người dùng vào biểu thức `@field:{...}`.
3. Chỉ cho phép field name nằm trong **allowlist**, không nhận toàn bộ đoạn query do client bên ngoài cung cấp khi không có mục đích mở advanced search.
4. Kiểm tra dialect Search đang dùng vì quy tắc xử lý tag có nhiều từ và ký tự đặc biệt có thể khác.

### 4.4. TAG không phải Redis Set

Trong ví dụ, `category` là **một field của Hash** được index kiểu TAG. Nó **không** biến `lab:search:product:1001` thành một Redis Set:

```redis
TYPE lab:search:product:1001
HGET lab:search:product:1001 category
```

`TYPE` vẫn là `hash`. Nếu cần thêm/bớt tag trong Hash, ứng dụng cập nhật field tương ứng bằng `HSET`, sau đó Search cập nhật index theo cơ chế của phiên bản đang dùng. Nó khác `SADD`/`SREM` trên một key Redis Set độc lập.

## 5. NUMERIC: giá trị số và truy vấn theo khoảng

`NUMERIC` thích hợp với giá tiền, điểm, tồn kho, số lượng, độ tuổi (khi việc xử lý dữ liệu phù hợp quy định), hoặc timestamp được biểu diễn thành số. Search đánh chỉ mục giá trị dưới dạng **số**, không theo thứ tự ký tự của chuỗi.

Trong schema lab:

```text
price NUMERIC SORTABLE
stock NUMERIC
```

Trong Hash, dữ liệu gốc có thể được ghi bằng chuỗi ký tự `"1250000"`, nhưng schema `NUMERIC` quyết định cách dùng nó khi Search lập chỉ mục.

### 5.1. Lọc khoảng bao gồm hai đầu

Cú pháp phổ biến:

```text
@field:[min max]
```

```redis
FT.SEARCH idx:lab:products "@price:[500000 1000000]"
FT.SEARCH idx:lab:products "@stock:[10 30]"
FT.SEARCH idx:lab:products "@price:[1000000 +inf]"
FT.SEARCH idx:lab:products "@price:[-inf 700000]"
```

Với bộ dữ liệu lab:

- Giá 500.000–1.000.000 VND: sản phẩm 1002 (650.000) và 1003 (890.000).
- Tồn kho 10–30: sản phẩm 1001, 1002, 1003.
- Giá từ 1.000.000 trở lên: sản phẩm 1001 và 1004.
- Giá không quá 700.000: sản phẩm 1002.

Giới hạn mặc định của khoảng số là **bao gồm hai đầu**. `-inf` và `+inf` là cận vô hạn trong cú pháp truy vấn, **không phải các mức giá thật được lưu vào Hash**.

### 5.2. Điều kiện lớn hơn/nhỏ hơn nghiêm ngặt

Redis Search hỗ trợ cú pháp mở cận bằng dấu ngoặc đơn gắn trước giá trị cận, ví dụ:

```text
@price:[(1000000 +inf]
```

Ý nghĩa: `price > 1000000`. Khác với `@price:[1000000 +inf]`, giá đúng 1.000.000 không được tính. Khi xây query từ Java, cần kiểm soát trường hợp cận bằng nhau, cận đảo thứ tự và giá trị không phải số.

### 5.3. Sắp xếp theo số

Vì `price` được khai báo `SORTABLE`, có thể:

```redis
FT.SEARCH idx:lab:products "*" SORTBY price ASC LIMIT 0 4
FT.SEARCH idx:lab:products "@category:{keyboard}" SORTBY price DESC LIMIT 0 10
```

Lệnh đầu sắp xếp giá tăng dần: 1002, 1003, 1001, 1004. Lệnh thứ hai chỉ xét các sản phẩm keyboard và sắp xếp giá giảm dần: 1001 rồi 1002.

**Phân biệt:** `NUMERIC` giúp **lọc theo số**, còn `SORTABLE` cho phép sắp xếp theo field. Nếu thiết kế một trường để sort, hãy khai báo phù hợp từ đầu và tính cả overhead lưu dữ liệu phục vụ sắp xếp.

### 5.4. Đơn vị, precision và dữ liệu sai định dạng

Redis Search dùng biểu diễn số thực cho numeric index. Vì vậy:

- Với tiền tệ, phải quy định **một đơn vị nhất quán** (ví dụ VND nguyên hoặc số xu) và giới hạn miền hợp lệ.
- Không truyền giá kiểu `"1.250.000"` nếu schema đang mong số theo cú pháp lập chỉ mục; dấu phân cách hàng nghìn có thể làm giá trị không được hiểu đúng.
- Đừng coi numeric floating-point index là công cụ thay thế các phép tính kế toán decimal chính xác tùy ý. Những số nguyên cực lớn vượt phạm vi chính xác của double có thể bị làm tròn.
- Timestamp nên dùng đơn vị nhất quán (giây hay mili giây) và loại bỏ giá trị không hợp lệ trước khi ghi.
- Khi một field không có hoặc không lập chỉ mục được thành NUMERIC, không nên giả định tài liệu sẽ khớp các điều kiện numeric.

Với tác vụ kế toán hoặc số liệu phải kiểm toán, hệ thống nguồn có kiểu decimal/transaction phù hợp vẫn là nơi quyết định tính đúng đắn.

## 6. GEO: tọa độ địa lý và tìm kiếm trong bán kính

`GEO` trong schema Search cho phép lưu một **điểm địa lý** trong field và dùng nó để lọc tài liệu nằm trong bán kính quanh một tọa độ trung tâm.

Định dạng giá trị cho field `GEO` trong ví dụ Hash là:

```text
longitude,latitude
106.7009,10.7769
```

Đây là **kinh độ trước, vĩ độ sau**, khác thói quen mô tả “vĩ độ, kinh độ” trong một số API bản đồ. Vị trí mẫu được chọn để minh họa phép đo khoảng cách, không đại diện vị trí kinh doanh có thật.

### 6.1. Khai báo và truy vấn bán kính

Schema:

```text
location GEO
```

Biểu thức tìm kiếm:

```text
@field:[longitude latitude radius unit]
```

Ví dụ:

```redis
FT.SEARCH idx:lab:products "@location:[106.7009 10.7769 2 km]"
FT.SEARCH idx:lab:products "@location:[106.7009 10.7769 5 km]"
FT.SEARCH idx:lab:products "@category:{keyboard} @location:[106.7009 10.7769 5 km]"
```

Truy vấn cuối lọc tài liệu **vừa mang TAG keyboard vừa có điểm địa lý trong vòng 5 km** tính từ trung tâm đã chỉ định.

Các đơn vị khoảng cách phổ biến:

| Đơn vị | Cách viết | Ý nghĩa |
| --- | --- | --- |
| Mét | `m` | Meter |
| Kilômét | `km` | Kilometer |
| Dặm Anh | `mi` | Mile |
| Feet | `ft` | Foot |

### 6.2. GEO không tự sắp xếp gần nhất trước

Một điều kiện `@location:[... 5 km]` là **bộ lọc vùng**, không phải lời yêu cầu “trả theo khoảng cách tăng dần”. Nếu muốn xếp hàng kết quả từ gần đến xa, bạn cần cơ chế tính/sort khoảng cách phù hợp với phiên bản, hoặc xử lý khoảng cách dựa trên tọa độ ở ứng dụng sau khi đã giới hạn số kết quả.

Không lẫn:

- **Redis Search GEO field**: `FT.SEARCH idx "@location:[lon lat radius km]"` tìm tài liệu qua index.
- **Redis geospatial commands trên Sorted Set**: `GEOADD`, `GEOSEARCH` và các lệnh liên quan làm việc trên một key geospatial riêng.

Hai cơ chế có thể phục vụ bài toán gần nhau nhưng **không tự chia sẻ cùng một chỉ mục**. Một Hash field `location` được lập index GEO không tự đồng nghĩa có dữ liệu trong key dùng `GEOSEARCH`.

### 6.3. Tọa độ hợp lệ và dữ liệu thiếu

Khi ghi, ứng dụng phải kiểm tra:

1. Kinh độ, vĩ độ nằm trong miền được engine cho phép.
2. Dấu phân cách và thứ tự đúng: `"106.7009,10.7769"` chứ không phải `"10.7769,106.7009"`.
3. Không chấp nhận NaN, chuỗi sai định dạng hoặc các tọa độ chưa được chuẩn hóa.
4. Không kết luận “không nằm trong bán kính” nếu tài liệu thực chất **không có tọa độ**.
5. Xác định rõ nguồn tọa độ (điểm cửa hàng, điểm giao hàng, vị trí thiết bị...) để không ghép dữ liệu sai ngữ nghĩa.

GEO là lọc **khoảng cách địa lý**, không tính tuyến đường thực tế, thời gian di chuyển, giao thông, ranh giới hành chính hoặc khả năng giao hàng. Tìm “cửa hàng trong 5 km” theo đường chim bay khác tìm “cửa hàng đi xe trong 15 phút”.

## 7. Bảng chọn TEXT, TAG, NUMERIC, GEO

| Câu hỏi nghiệp vụ | Kiểu trường | Ví dụ FT.SEARCH |
| --- | --- | --- |
| Title có từ khóa “gaming” không? | `TEXT` | `"@title:gaming"` |
| Sản phẩm thuộc danh mục “keyboard” không? | `TAG` | `"@category:{keyboard}"` |
| Sản phẩm có giá trong khoảng 500k–1M? | `NUMERIC` | `"@price:[500000 1000000]"` |
| Điểm bán ở trong bán kính 5 km? | `GEO` | `"@location:[106.7009 10.7769 5 km]"` |
| Mã SKU có khớp một giá trị? | `TAG` (hoặc truy cập key theo ID) | `"@sku:{KB1001}"` nếu có field này |
| Sắp xếp theo giá tăng dần? | `NUMERIC SORTABLE` | `SORTBY price ASC` |
| Tìm nhiều từ/cụm từ trong mô tả? | `TEXT` | `@description:(ban phim)` |

**Không chọn kiểu chỉ theo “dữ liệu đang ở dạng String”.** Hash field `price` chứa chuỗi `"1250000"` nhưng vẫn nên là `NUMERIC` nếu cần so sánh số. Tương tự `category` chứa chữ nhưng phù hợp `TAG` vì nghiệp vụ muốn lọc theo nhãn, không tìm từ trong đoạn văn.

## 8. Kết hợp nhiều kiểu trường trong một truy vấn

Đây là lợi ích chính của Redis Search: những điều kiện có thể kết hợp ngay trên index thay vì tải hàng loạt Hash về Java để lọc.

### 8.1. Kết hợp TAG và NUMERIC

```redis
FT.SEARCH idx:lab:products "@category:{keyboard} @price:[500000 1300000]" LIMIT 0 10
```

Nghĩa là: sản phẩm có tag `keyboard` **và** giá từ 500.000 đến 1.300.000 VND. Với bộ lab, hai sản phẩm bàn phím thỏa mãn.

### 8.2. Kết hợp TEXT, TAG, NUMERIC và GEO

```redis
FT.SEARCH idx:lab:products "@title:(ban phim) @category:{keyboard} @price:[500000 1500000] @location:[106.7009 10.7769 5 km]" RETURN 4 title category price location SORTBY price ASC LIMIT 0 10 DIALECT 2
```

Biểu thức thể hiện đồng thời:

1. `TEXT`: trường `title` chứa các token liên quan `ban` và `phim`.
2. `TAG`: tài liệu có nhãn `keyboard`.
3. `NUMERIC`: giá trong phạm vi đã định.
4. `GEO`: vị trí nằm trong bán kính 5 km.
5. `RETURN 4 ...`: chỉ lấy bốn field đã nêu.
6. `SORTBY price ASC`: sắp xếp giá tăng dần.
7. `LIMIT 0 10`: lấy tối đa 10 kết quả đầu.
8. `DIALECT 2`: yêu cầu một dialect query được hỗ trợ; trên môi trường khác có thể chọn phiên bản dialect phù hợp.

Thường các điều kiện được đặt cạnh nhau trong chuỗi query tạo phép **AND** theo ngữ nghĩa parser; dùng ngoặc hoặc toán tử rõ ràng khi kết hợp OR để tránh nhầm precedence.

### 8.3. OR trong TAG khác OR giữa toàn bộ nhóm điều kiện

```redis
FT.SEARCH idx:lab:products "(@category:{keyboard|mouse}) @price:[500000 1300000]" LIMIT 0 20 DIALECT 2
```

Biểu thức ở trên lọc **(keyboard hoặc mouse) và price trong khoảng**. Không nên viết một biểu thức dài với `|` mà không có ngoặc rồi giả định bộ lọc giá áp dụng đều cho mọi nhánh OR; hãy nhóm điều kiện và kiểm tra query parser của dialect đang dùng.

### 8.4. RETURN, NOCONTENT và LIMIT

Một số tùy chọn hữu ích:

```redis
FT.SEARCH idx:lab:products "@category:{gaming}" RETURN 2 title price LIMIT 0 10
FT.SEARCH idx:lab:products "@category:{gaming}" NOCONTENT LIMIT 0 10
FT.SEARCH idx:lab:products "*" LIMIT 0 0
```

- `RETURN` giới hạn field trong kết quả, tránh vận chuyển toàn bộ nội dung không cần thiết.
- `NOCONTENT` chỉ trả ID tài liệu thay vì các field được lưu, hữu ích khi chỉ cần danh sách key.
- `LIMIT 0 0` thường dùng để xem tổng số tài liệu khớp mà không nhận payload tài liệu.

**Cẩn thận:** tổng số hit, điều kiện LIMIT, thứ tự sort và ngữ nghĩa tối ưu index có thể chịu ảnh hưởng của phiên bản/dialect và giới hạn truy vấn. Với workload lớn, không nên dùng tổng hit của một truy vấn không giới hạn như phép thống kê thường xuyên khi có thể thiết kế metric chuyên biệt.

## 9. Trường SORTABLE và sự khác nhau giữa lọc, xếp hạng, sắp xếp

Ba khái niệm:

- **Filtering:** loại tài liệu không khớp, ví dụ `@price:[500000 1000000]`.
- **Relevance scoring:** Search đánh giá mức phù hợp với từ khóa TEXT; không nhất thiết cùng thứ tự giá hoặc thời gian.
- **Sorting:** yêu cầu tường minh `SORTBY price ASC` hoặc `SORTBY title ASC` khi schema hỗ trợ.

Schema:

```text
title TEXT WEIGHT 2.0 SORTABLE
price NUMERIC SORTABLE
```

Trọng số `WEIGHT 2.0` ảnh hưởng cách TEXT góp phần vào độ liên quan, **không** làm giá tiền được nhân đôi. `SORTABLE` mang thêm chi phí lưu trữ phục vụ sort, nên chỉ bật với các field thật sự cần sắp xếp.

Khi nhiều tài liệu có giá bằng nhau, thứ tự giữa chúng không nên được coi là ổn định trừ khi ứng dụng có cơ chế tie-break phù hợp. Với phân trang, dữ liệu cập nhật giữa các request cũng có thể khiến kết quả bị lặp hoặc bỏ qua khi dùng offset.

## 10. HASH và JSON: hai nguồn dữ liệu, hai cách ánh xạ schema

Lab đang dùng `ON HASH`. Redis Search còn có khả năng lập index trên JSON khi môi trường có hỗ trợ JSON:

```text
FT.CREATE idx:lab:products-json ON JSON
  PREFIX 1 "lab:search:json:"
  SCHEMA
    $.title AS title TEXT
    $.category[*] AS category TAG
    $.price AS price NUMERIC SORTABLE
    $.location AS location GEO
```

Ví dụ này chia dòng để dễ đọc cú pháp; thực tế hãy gửi thành một lệnh `FT.CREATE` hợp lệ theo Redis client đang dùng. Với JSON, `$.title`/`$.category[*]` là **JSONPath**, còn `AS title`/`AS category` là tên field được đưa vào index.

**Lưu ý:**

- JSON document có thể chứa mảng, object và các field lồng nhau; Hash chỉ là các field–value phẳng.
- Ánh xạ mảng `category[*]` phù hợp khi muốn index từng tag trong một mảng JSON; không coi chuỗi chứa dấu phẩy là mảng nếu schema không xử lý nó như vậy.
- `price` cần là giá trị số được Search chấp nhận; `location` phải có biểu diễn GEO được engine hỗ trợ.
- `FT.SEARCH` làm việc qua **schema đã định nghĩa**, không phải tự động truy vấn mọi field tùy ý của JSON.
- Redis Search và RedisJSON có lịch sử phiên bản/packaging khác nhau; kiểm tra khả năng `ON JSON`, JSONPath và client trước khi dùng các ví dụ này.

### 10.1. Chọn HASH hay JSON cho dữ liệu nguồn?

| Tiêu chí | Hash | JSON |
| --- | --- | --- |
| Dữ liệu phẳng, ít field | Đơn giản, thường phù hợp | Cũng có thể dùng |
| Dữ liệu lồng nhau | Phải tự mã hóa hoặc tách cấu trúc | JSONPath thuận tiện |
| TAG chứa nhiều giá trị | Chuỗi và separator trong schema | Có thể ánh xạ mảng qua JSONPath |
| Cập nhật field | `HSET`/`HDEL` | Các lệnh `JSON.*` theo đường dẫn |
| Search field type | TEXT/TAG/NUMERIC/GEO theo schema | TEXT/TAG/NUMERIC/GEO theo JSONPath/schema |
| Chi phí bộ nhớ và serializer | Phụ thuộc số field/encoding | Phụ thuộc cấu trúc JSON/triển khai |

Không có lựa chọn “JSON luôn tốt hơn Hash” hay ngược lại. Cần benchmark với payload, số field, tần suất cập nhật và câu truy vấn thật.

## 11. Cập nhật tài liệu, TTL và sự nhất quán của index

Khi Hash nằm trong phạm vi một Search index được cập nhật bằng `HSET`/`HDEL`, Search sẽ duy trì chỉ mục để phản ánh dữ liệu nguồn theo cơ chế của engine. Nếu xóa key hoặc key hết TTL, tài liệu không nên tiếp tục được coi là bản ghi còn hợp lệ trong truy vấn.

Ví dụ:

```redis
HSET lab:search:product:1001 price 990000
FT.SEARCH idx:lab:products "@price:[900000 1000000]" RETURN 2 title price

EXPIRE lab:search:product:1004 120
TTL lab:search:product:1004
```

Sau khi `price` của 1001 được cập nhật thành 990.000, truy vấn giá tương ứng có thể tìm thấy nó khi index đã phản ánh thay đổi. Vì vậy cần nghĩ đến:

1. **Nguồn dữ liệu:** Hash/JSON là nơi chứa giá trị thực tế.
2. **Index:** cấu trúc phục vụ tìm kiếm, có chi phí RAM/CPU và trạng thái indexing.
3. **TTL:** thường gắn vào **key tài liệu**, không tự đặt TTL riêng cho từng field TEXT/TAG/NUMERIC/GEO.
4. **Đọc sau ghi:** với ingestion/backfill, cập nhật và cluster, phải xác minh hành vi nhất quán theo phiên bản/sản phẩm; không giả định mọi quan sát qua index tức thời trong mọi kiến trúc.

Khi một tài liệu hết hạn, việc “không còn kết quả” trong Search không tự động giải quyết nhiệm vụ nghiệp vụ như phát thông báo, xóa bản sao dữ liệu trong hệ thống khác hoặc phục hồi giao dịch.

### 11.1. Không dùng FT.DROPINDEX thiếu kiểm soát

Lệnh `FT.DROPINDEX` xóa **index**, và tùy chọn `DD` có thể xóa cả tài liệu nguồn liên quan. Khi dọn lab, **không** dùng `DD` nếu mục đích chỉ là xóa chỉ mục, đặc biệt khi dùng chung môi trường.

Đừng chạy lệnh xóa index production chỉ để khắc phục một câu query sai. Chẩn đoán bằng `FT.INFO`, dữ liệu nguồn, cú pháp schema và quyền truy cập trước.

## 12. Tính sẵn có, Redis Cluster và chia dữ liệu

Redis Search là khả năng mở rộng so với tra key đơn giản. Khi triển khai trên Redis Cluster hoặc dịch vụ managed, cần đánh giá:

- Index có được hỗ trợ trên cấu hình cluster đang dùng không?
- Query có được phân phối/điều phối qua các shard theo cách sản phẩm triển khai không?
- Các giới hạn và kiểu field có tương đương giữa node/phiên bản không?
- Khi topology thay đổi, chính sách cập nhật index, độ trễ và tính sẵn có của Search ra sao?

**Không suy luận mọi câu `FT.SEARCH` sẽ hoạt động giống lệnh core đa-key**. Khả năng search phân tán và cluster routing phụ thuộc bản phân phối Redis Search/Query Engine. Ngược lại, cũng không nên tự động khẳng định Search chỉ chạy được trên standalone; nhiều hệ thống hỗ trợ search trên triển khai cluster theo cơ chế riêng.

Với key theo tenant:

```text
lab:search:tenant42:product:1001
lab:search:tenant43:product:1002
```

Chỉ mục dùng `PREFIX` để hạn chế tập dữ liệu theo namespace; cần tính số index nếu tách mỗi tenant, hoặc thêm field tenant làm **TAG filter** nếu dùng index chung. Lựa chọn ảnh hưởng hiệu năng, vận hành và **phân quyền**:

- TAG tenant trong truy vấn là **điều kiện ứng dụng**, không phải cơ chế ACL cô lập dữ liệu đủ mạnh nếu user có quyền gửi query tùy ý.
- Với dữ liệu nhiều tenant, cần kiểm tra danh tính và ép điều kiện tenant ở phía server, thiết lập quyền Redis phù hợp, tránh cho client trực tiếp thao tác Search index ngoài phạm vi.
- Thiết kế index theo tenant cũng phải cân đối số lượng index và chi phí metadata.

## 13. Hiệu năng của từng kiểu trường

Index tăng tốc một số lớp truy vấn nhưng **không miễn phí**. Lưu Search schema và dữ liệu phục vụ index tạo overhead ngoài Hash/JSON nguồn.

| Kiểu trường | Chi phí/đặc tính nổi bật | Tối ưu thường gặp |
| --- | --- | --- |
| `TEXT` | Phân tích token, inverted index, scoring; từ phổ biến có posting list lớn | Chọn đúng field, hạn chế nội dung quá dài, đánh giá tokenizer |
| `TAG` | Lưu các nhãn để tìm tập tài liệu khớp; nhãn quá phổ biến có độ chọn lọc thấp | Chuẩn hóa giá trị, lọc bằng tag chọn lọc, quản lý số tag |
| `NUMERIC` | Index phục vụ range; thay đổi giá/tồn kho nhiều có chi phí cập nhật | Chỉ index field cần query, kiểm soát update rate |
| `GEO` | Lưu cấu trúc không gian để lọc bán kính | Giới hạn radius, lọc bổ sung theo category/tenant |
| `SORTABLE` | Lưu thêm dữ liệu cho sorting | Chỉ đặt trên trường cần sort thực tế |

Ví dụ `@category:{all}` có thể khớp gần như toàn bộ catalog; bản thân điều kiện TAG không tạo phép màu nếu kết quả quá lớn. Tương tự, query GEO với bán kính khổng lồ có thể gần tương đương quét tập tài liệu lớn.

### 13.1. Những điều cần đo khi benchmark

1. **Thời gian tạo index** và mức tăng RAM trước/sau.
2. **Tốc độ ingestion/update** bằng `HSET`/`JSON.SET` khi index đang hoạt động.
3. Độ trễ `FT.SEARCH` p50/p95/p99 với query phổ biến và query worst-case.
4. Số lượng kết quả và **byte trả về**; giới hạn `RETURN`/`NOCONTENT`/`LIMIT` giúp giảm băng thông.
5. Sự khác nhau giữa query TEXT nhiều token, TAG chọn lọc và GEO radius lớn.
6. Áp lực GC/JVM khi Java client phải deserialize hàng nghìn Hash.
7. Độ trễ rebuild/khôi phục index khi restart, nâng cấp hoặc thay đổi schema.

Lệnh chẩn đoán:

```redis
FT.INFO idx:lab:products
FT.SEARCH idx:lab:products "@category:{keyboard}" NOCONTENT LIMIT 0 10
FT.SEARCH idx:lab:products "@price:[500000 1000000]" RETURN 2 title price LIMIT 0 10
```

`FT.INFO` cung cấp thông tin về index và thống kê theo phiên bản. Một số môi trường có thêm lệnh profile/explain của Search; chỉ dùng chúng sau khi xác minh hỗ trợ và có kế hoạch giới hạn tải trên production.

### 13.2. Sắp xếp, phân trang và tính ổn định

`LIMIT offset count` là **phân trang theo offset**. Khi các sản phẩm được cập nhật/xóa/thêm giữa hai request, kết quả có thể chuyển vị trí. Để xây API trang ổn định, cần xác định sắp xếp nhất quán, tie-break và xử lý thay đổi dữ liệu.

Không mặc định `LIMIT 100000 10` có chi phí như `LIMIT 0 10`; phân trang sâu có thể phát sinh công việc lớn. Nếu yêu cầu duyệt nhiều tài liệu theo batch, cần đánh giá API cursor/search được phiên bản hỗ trợ và backpressure phía ứng dụng.

## 14. Java: xây query an toàn và gọi Search qua Redis client

Với Java, các thư viện như Jedis, Lettuce hoặc Spring Data Redis có thể gửi lệnh Redis Search, nhưng **API Search cụ thể phụ thuộc phiên bản thư viện**. Không nên coi `opsForHash().get(...)` là tự động hỗ trợ `FT.SEARCH`: phương thức này chỉ đọc Hash theo key.

Ví dụ dưới đây dùng `StringRedisTemplate` gọi **lệnh thô** thông qua `RedisCallback`, minh họa cách giới hạn query và không nhận chuỗi Search bất kỳ từ request HTTP:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductSearchGateway {
    private static final String INDEX = "idx:lab:products";
    private final StringRedisTemplate redis;

    public ProductSearchGateway(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    // Demo: chỉ lọc danh mục cố định và giá được validate từ ứng dụng.
    // Trả Object vì kiểu reply thô phụ thuộc Redis client/RESP.
    public Object searchKeyboards(long minPrice, long maxPrice) {
        if (minPrice < 0 || maxPrice < minPrice || maxPrice > 50_000_000L) {
            throw new IllegalArgumentException("Invalid price range");
        }

        String query = "@category:{keyboard} @price:[" +
            minPrice + " " + maxPrice + "]";

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "FT.SEARCH",
                utf8(INDEX),
                utf8(query),
                utf8("RETURN"), utf8("2"), utf8("title"), utf8("price"),
                utf8("LIMIT"), utf8("0"), utf8("20"),
                utf8("DIALECT"), utf8("2")
            )
        );
    }
}
```

Đoạn mã trên thể hiện:

- Điều kiện TAG `keyboard` cố định, tránh nhận biểu thức tìm kiếm từ người dùng mà không escape.
- Cận số là kiểu `long` đã validate, không phải chuỗi được ghép tùy ý vào query.
- `RETURN 2` và `LIMIT 0 20` giúp giảm payload và bảo vệ tài nguyên.
- Lời gọi raw `execute("FT.SEARCH", ...)` cần server hỗ trợ Search và client cho phép gửi lệnh này.
- Kết quả `Object` **chưa được parse** thành domain model; với RESP2/RESP3 hoặc thư viện khác nhau, cấu trúc phản hồi có thể là danh sách/mảng dạng byte hoặc đối tượng riêng. Production nên dùng API Search typed của client phù hợp hoặc viết decoder có kiểm thử theo phiên bản.

**Không trả trực tiếp kết quả raw từ gateway ra API công khai.** Cần xác minh kiểu dữ liệu, chuẩn hóa output, phân trang, quyền tenant, timeout và xử lý các trường hợp Search chưa sẵn sàng.

### 14.1. Lọc TAG từ input người dùng

Nếu API cho phép `category` biến thiên, nên ưu tiên map tới giá trị whitelist:

```java
public static String categoryPredicate(String category) {
    return switch (category) {
        case "keyboard" -> "@category:{keyboard}";
        case "mouse" -> "@category:{mouse}";
        case "audio" -> "@category:{audio}";
        default -> throw new IllegalArgumentException("Unsupported category");
    };
}
```

Ví dụ `switch` expression cần Java phiên bản hỗ trợ cú pháp tương ứng. Nếu sản phẩm cho phép nhãn tự do, cần một hàm escape/tag-query builder **được kiểm thử** thay vì chỉ thay `" "` bằng `"\ "` theo kiểu thủ công; những ký tự đặc biệt khác vẫn có thể làm thay đổi ngữ nghĩa truy vấn.

### 14.2. GEO và validation Java

```java
public static String geoPredicate(
        double longitude, double latitude, double radiusKm) {

    if (!Double.isFinite(longitude) || !Double.isFinite(latitude) ||
        !Double.isFinite(radiusKm) ||
        longitude < -180 || longitude > 180 ||
        latitude < -85 || latitude > 85 ||
        radiusKm <= 0 || radiusKm > 50) {
        throw new IllegalArgumentException("Invalid geo filter");
    }

    return String.format(
        java.util.Locale.ROOT,
        "@location:[%.6f %.6f %.2f km]",
        longitude, latitude, radiusKm
    );
}
```

`Locale.ROOT` giúp chuỗi số dùng dấu chấm thập phân bất kể locale JVM. Giới hạn vĩ độ trong ví dụ là **chính sách thận trọng của ứng dụng**; biên hợp lệ cụ thể của engine cần đối chiếu tài liệu của phiên bản triển khai. Bán kính được giới hạn để tránh query vô tình quét vùng quá rộng.

## 15. Bảo mật, quyền truy cập và dữ liệu cá nhân

Redis Search có thể trả thông tin từ nhiều key qua một query. Vì thế cần đánh giá quyền truy cập khác với API `GET key` đơn thuần:

- **Không cho phép query injection:** escape user input, allowlist field, giới hạn cú pháp nâng cao hoặc chỉ cung cấp bộ lọc cấu trúc do backend sinh.
- **Tenant isolation:** không tin tưởng `tenantId` do client gửi; lấy tenant từ danh tính đã xác thực và áp đặt trên namespace/index/query.
- **Data minimization:** dùng `RETURN` để chỉ đưa những thuộc tính cần thiết ra API, không trả field có token, dữ liệu bí mật hoặc thông tin định vị chi tiết khi không được phép.
- **Location privacy:** điểm GEO có thể là vị trí con người, thiết bị hoặc cơ sở vật chất nhạy cảm; phải có mục đích rõ ràng, retention và quyền truy cập phù hợp.
- **ACL/network:** cấp quyền Redis Search phù hợp cho service và hạn chế truy cập trực tiếp tới Redis.
- **Resource abuse:** cap `LIMIT`, số điều kiện OR, độ dài từ khóa, bán kính GEO và tần suất truy vấn để tránh khai thác tài nguyên.

Với ứng dụng yêu cầu bảo mật cao, Redis Search index là **công cụ tìm kiếm**, không thay thế hệ thống authorization và audit của nguồn dữ liệu chính.

## 16. Lỗi thường gặp và quy trình chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| `ERR unknown command FT.CREATE` | Redis chưa có Search capability | Kiểm tra bản phân phối/phiên bản và lệnh hỗ trợ |
| `FT.SEARCH` báo index không tồn tại | Sai tên index, chưa tạo hoặc index đã bị xóa | `FT.INFO` với đúng tên; xem bootstrap index |
| Hash có dữ liệu nhưng Search không tìm ra | Key không khớp `PREFIX`; field không nằm trong schema; index chưa xong | `TYPE`, `HGETALL`, `FT.INFO`, kiểm tra field |
| `@category:keyboard` không cho kết quả như mong muốn | Dùng cú pháp TEXT cho TAG | Dùng `@category:{keyboard}` |
| Tìm mã SKU qua TEXT cho kết quả lạ | Tokenizer/normalization | Dùng TAG để so khớp nhãn, kiểm tra escaping |
| Lọc giá sai | String chứa dấu chấm hàng nghìn hoặc sai đơn vị | Lưu số hợp lệ, chuẩn hóa VND/đơn vị |
| `SORTBY price` lỗi hoặc không đúng | Schema không có `SORTABLE` hoặc field dữ liệu không hợp lệ | Kiểm tra lại schema/index và giá |
| GEO không thấy điểm gần đó | Nhầm latitude/longitude; sai đơn vị; tọa độ thiếu | Xác minh `"lon,lat"` và cú pháp bán kính |
| TAG có khoảng trắng không khớp | Chưa escape hoặc khác dialect | Chuẩn hóa tag, dùng query builder/escape đúng |
| Query chậm khi nhiều điều kiện | Điều kiện quá rộng, result lớn, index lớn, sort/paging sâu | Giới hạn query, profile/benchmark, giảm payload |
| Search thấy dữ liệu cũ | Backfill/indexing chưa xong, cache stale, độ trễ cập nhật | Xem tình trạng index, dữ liệu nguồn, cache và phiên bản |
| Dùng GEO filter rồi tưởng đã sort theo khoảng cách | GEO trong query chỉ lọc bán kính | Tính/sort khoảng cách bằng cơ chế bổ sung |
| `FT.DROPINDEX ... DD` gây mất dữ liệu | Dùng tùy chọn xóa cả document | Chỉ dùng thao tác destructive trên tài nguyên được phép |

### 16.1. Quy trình xử lý một query không có kết quả

1. Xác nhận server **có** `FT.CREATE`/`FT.SEARCH`.
2. Kiểm tra `FT.INFO idx:lab:products` có index đang tồn tại và đúng schema không.
3. Đọc một Hash nguồn bằng `TYPE`/`HGETALL`; đối chiếu chính xác tên field và giá trị.
4. Tạm tìm một điều kiện đơn giản như `@category:{keyboard}`, rồi thêm `NUMERIC` và `GEO` từng bước.
5. Xác minh dữ liệu nằm trong tiền tố `PREFIX` và index không bỏ qua key cần tìm.
6. Kiểm tra `DIALECT`, escaping, dấu tiếng Việt, tọa độ và đơn vị giá.
7. Nếu kết quả khác kỳ vọng sau cập nhật, chờ/kiểm tra trạng thái indexing hoặc tác động của cache trước khi kết luận lỗi engine.

## 17. Lab có thể chạy theo từng bước

Chạy trên Redis **thử nghiệm có Search**, dùng namespace `lab:search:product:` và index `idx:lab:products`. Không chạy lệnh dọn dữ liệu trên production.

### Bài A — Tạo index và tài liệu

Thực hiện lại mục 2.1 và 2.2 trên môi trường lab sạch, sau đó:

```redis
FT.INFO idx:lab:products
FT.SEARCH idx:lab:products "*" LIMIT 0 10
```

Kiểm tra được bốn tài liệu và các field được index đúng. Nếu danh sách thiếu, kiểm tra `PREFIX` và việc xây index ban đầu.

### Bài B — So sánh TEXT và TAG

```redis
FT.SEARCH idx:lab:products "@title:phim" NOCONTENT
FT.SEARCH idx:lab:products "@category:{keyboard}" NOCONTENT
FT.SEARCH idx:lab:products "@category:{gaming}" NOCONTENT
```

Giải thích vì sao `@title:phim` dùng TEXT token, còn `@category:{gaming}` dùng TAG membership; so sánh tập key trả về, không suy từ thứ tự hiển thị.

### Bài C — Lọc NUMERIC và sắp xếp

```redis
FT.SEARCH idx:lab:products "@price:[500000 1000000]" RETURN 2 title price SORTBY price ASC LIMIT 0 10
FT.SEARCH idx:lab:products "@stock:[10 30]" NOCONTENT LIMIT 0 10
```

Dự đoán truy vấn đầu trả 1002 rồi 1003; truy vấn thứ hai khớp 1001, 1002, 1003 (thứ tự có thể thay đổi vì không có `SORTBY`).

### Bài D — Tìm trong bán kính GEO

```redis
FT.SEARCH idx:lab:products "@location:[106.7009 10.7769 5 km]" RETURN 2 title location LIMIT 0 10
FT.SEARCH idx:lab:products "@category:{keyboard} @location:[106.7009 10.7769 5 km]" RETURN 2 title location LIMIT 0 10
```

Đối chiếu sự khác nhau giữa “mọi sản phẩm gần vị trí” và “sản phẩm keyboard gần vị trí”. Hãy giải thích vì sao kết quả GEO chưa tự sắp theo khoảng cách.

### Bài E — Kết hợp đủ bốn kiểu

```redis
FT.SEARCH idx:lab:products "@title:(ban phim) @category:{keyboard} @price:[500000 1500000] @location:[106.7009 10.7769 5 km]" SORTBY price ASC LIMIT 0 10 DIALECT 2
```

Hãy dự đoán số tài liệu khớp dựa trên dữ liệu mẫu. Thử thu hẹp khoảng giá xuống `[1000000 1500000]`; tài liệu nào còn và vì sao?

### Bài F — Cập nhật và quan sát index

```redis
HSET lab:search:product:1001 category "keyboard,office" price 990000
FT.SEARCH idx:lab:products "@category:{gaming}" NOCONTENT LIMIT 0 10
FT.SEARCH idx:lab:products "@price:[900000 1000000]" RETURN 2 title price
```

Lúc này 1001 không còn tag `gaming` và có giá 990.000; nếu kết quả không tương ứng, kiểm tra dữ liệu gốc, schema và trạng thái cập nhật index.

### Bài G — An toàn khi dọn tài nguyên lab

Khi kết thúc lab, có thể xóa **chỉ mục riêng của lab** bằng `FT.DROPINDEX idx:lab:products` trên môi trường được phép. **Không dùng `DD`** nếu không có chủ đích xóa tài liệu nguồn. Chỉ xóa các Hash có tiền tố lab đã tự tạo và đã xác minh quyền sở hữu; tránh dùng mẫu xóa rộng trên instance dùng chung.

## 18. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Vì sao một Redis Hash có thể chứa `price="1250000"` nhưng schema Search lại khai báo `price NUMERIC`?
2. `TEXT` và `TAG` khác nhau thế nào khi tìm tên sản phẩm và khi lọc danh mục?
3. Nếu `category="keyboard,gaming"` với separator dấu phẩy, `@category:{gaming}` có khớp hay không? Vì sao?
4. Tại sao một từ có dấu gạch ngang hoặc khoảng trắng phải được xử lý cẩn thận trong cú pháp TAG?
5. `@price:[500000 1000000]` gồm những biên nào? Muốn chỉ nhận giá **lớn hơn** 500.000 thì viết biểu thức ra sao?
6. Một ứng dụng lưu giá theo VND nhưng một producer khác dùng đơn vị nghìn VND. Kết quả truy vấn NUMERIC sai thế nào và nên chuẩn hóa ở đâu?
7. Cặp `106.7009,10.7769` trong field GEO mang thứ tự gì? Nếu đảo thành `10.7769,106.7009` thì rủi ro gì?
8. GEO radius filter có tự trả sản phẩm gần nhất trước không? Muốn định vị thời gian giao hàng thực tế thì cần thêm dữ liệu/cơ chế nào?
9. `SORTABLE` khác `WEIGHT` ở đâu? Tại sao không nên thêm SORTABLE cho mọi field?
10. Một truy vấn có TEXT, TAG, NUMERIC và GEO. Hãy viết `FT.SEARCH` để tìm keyboard có title “ban phim”, giá 500.000–1.500.000 trong bán kính 5 km quanh một tọa độ.
11. Vì sao `FT.SEARCH idx "*"` là công cụ debug thuận tiện trên lab nhưng có thể không phù hợp với API production?
12. Trong Redis Cluster, thiết kế Search index và query routing phụ thuộc những yếu tố nào? Tại sao không nên tự cho rằng mọi lệnh FT.* tuân theo cùng quy tắc với core Redis đa-key?
13. Nếu dùng JSON thay Hash, bạn sẽ ánh xạ `$.tags[*]` thành `TAG` như thế nào và vì sao cần phân biệt chuỗi dấu phẩy với JSON array?
14. Một field `title` có nội dung tiếng Việt có dấu. Những bài kiểm tra tokenizer, stemming và normalization nào cần làm trước khi vận hành tìm kiếm toàn văn?
15. Khi người dùng thay đổi category của sản phẩm nhưng trang Search vẫn trả kết quả cũ, bạn kiểm tra những lớp nào theo thứ tự?
16. Hãy thiết kế một Search API nhiều tenant: index/prefix, field tenant, allowlist, giới hạn query, quyền truy cập và thông tin nhạy cảm được phép trả.
17. Nếu kết quả có hàng trăm nghìn tài liệu, bạn sẽ giới hạn payload và xử lý phân trang/streaming như thế nào mà không tải hết vào Java?
18. Một sản phẩm có tọa độ rỗng, giá sai định dạng và category hợp lệ. Những điều kiện nào vẫn có thể khớp và những điều kiện nào không nên kỳ vọng khớp?

**Ghi nhớ:** `TEXT` dùng cho **tìm kiếm từ/cụm từ** và có thể chịu tác động của tokenizer/stemming; `TAG` phục vụ **lọc danh mục/nhãn**; `NUMERIC` phục vụ **so sánh số và khoảng giá trị**; `GEO` phục vụ **lọc điểm theo vị trí và bán kính**. Tất cả đều là **kiểu trường trong schema Redis Search**, không phải kiểu của Redis key gốc. Hãy tạo index có chủ đích trên HASH/JSON, chuẩn hóa đơn vị và tọa độ, escape query, giới hạn kết quả và giám sát chi phí lập chỉ mục. Với Java production, tách rõ logic tìm kiếm, nguồn dữ liệu nghiệp vụ, quyền tenant và giới hạn Redis Search thay vì coi `FT.SEARCH` là một `GET` theo key.
