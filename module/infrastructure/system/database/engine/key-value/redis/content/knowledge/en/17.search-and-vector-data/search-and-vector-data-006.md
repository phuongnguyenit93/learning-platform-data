# FT.AGGREGATE và tổng hợp dữ liệu trong Redis

Trong một nền tảng học trực tuyến, việc tìm một khóa học theo tên là một bài toán **search**; nhưng những câu hỏi như “mỗi danh mục có bao nhiêu đơn hàng đã thanh toán?”, “doanh thu từng danh mục là bao nhiêu?”, “học viên nào chi nhiều nhất?” lại là bài toán **aggregation (tổng hợp)**. Redis cung cấp `FT.AGGREGATE` trong **Redis Search / Redis Query Engine** để lọc những tài liệu đã lập chỉ mục rồi xử lý chúng qua một *pipeline* gồm đọc thuộc tính, tính toán, nhóm, tổng hợp, sắp xếp và giới hạn kết quả.

`FT.AGGREGATE` hữu ích cho các thống kê trực tiếp trên dữ liệu Redis Hash hoặc RedisJSON, ví dụ dashboard học tập, đơn hàng, báo cáo sản phẩm, chỉ số hoạt động và phân tích metadata gắn với tài liệu được tìm kiếm. Tuy nhiên, nó **không tự tạo chỉ mục, không thay thế database giao dịch, không tự join mọi key và không biến Redis thành hệ thống phân tích dữ liệu không giới hạn**.

Bài học thuộc chương **Tìm kiếm và vector** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Chúng ta sẽ tập trung vào `FT.AGGREGATE`, từ cú pháp và dữ liệu thử nghiệm tới `GROUPBY`/`REDUCE`, `LOAD`/`APPLY`/`FILTER`, `SORTBY`/`LIMIT`, cursor, Java client, chi phí vận hành và tương quan với tìm kiếm/vector. Mục tiêu là có thể **viết, giải thích, dự đoán và kiểm tra** kết quả của một truy vấn tổng hợp thay vì chỉ sao chép lệnh.

## 1. Điều kiện tiên quyết: FT.AGGREGATE không có trong mọi Redis

`FT.AGGREGATE` là lệnh thuộc **khả năng Search/Query Engine**. Trong các phiên bản/kiểu phân phối Redis khác nhau, khả năng này có thể đến từ Redis Stack/RediSearch hoặc được tích hợp trong bản Redis mới. Một Redis chỉ có các lệnh lõi `GET`, `HGETALL`, `SCAN` không mặc nhiên hiểu `FT.AGGREGATE`.

Kiểm tra trên **đúng Redis server** ứng dụng sẽ kết nối:

```redis
PING
INFO server
COMMAND INFO FT.CREATE
COMMAND INFO FT.AGGREGATE
COMMAND INFO FT.CURSOR
```

| Kiểm tra | Điều cần xác minh |
| --- | --- |
| `INFO server` | Phiên bản của **server**, không chỉ phiên bản `redis-cli` |
| `COMMAND INFO FT.AGGREGATE` | Lệnh có được server công bố không |
| `FT.CREATE` | Có thể tạo index trước khi aggregate không |
| Redis ACL | Tài khoản có quyền tạo index, tìm kiếm và đọc dữ liệu phù hợp không |
| Java client | Thư viện Jedis/Lettuce/Spring Data Redis có API tương ứng hay cần phương thức gửi lệnh chung |

Nếu gặp `ERR unknown command 'FT.AGGREGATE'`, trước hết kiểm tra khả năng Search của Redis đang chạy, không chỉ nâng cấp code Java. Nếu lệnh tồn tại nhưng bị từ chối quyền, cần xử lý ACL theo đúng quy trình vận hành; **không tự mở quyền quản trị trên production**.

Để thực hành nhất quán, bài này dùng một container **Redis Stack Server** độc lập, có tính năng Search và đủ quyền trong lab. Không thực thi lệnh tạo index hoặc xóa dữ liệu thử nghiệm trên Redis dùng chung.

## 2. FT.SEARCH khác FT.AGGREGATE thế nào?

Giả sử có tám đơn hàng được lưu thành Redis Hash. `FT.SEARCH` chủ yếu trả tài liệu thỏa điều kiện, còn `FT.AGGREGATE` biến các tài liệu thỏa điều kiện thành **các dòng số liệu tổng hợp**.

| Nhu cầu | Lựa chọn phù hợp | Kết quả thường cần |
| --- | --- | --- |
| Tìm từng đơn hàng đã thanh toán | `FT.SEARCH` | ID tài liệu và thuộc tính |
| Đếm số đơn theo danh mục | `FT.AGGREGATE ... GROUPBY ... COUNT` | Một dòng cho mỗi danh mục |
| Tính tổng tiền của từng danh mục | `FT.AGGREGATE ... SUM` | Tổng số tiền theo nhóm |
| Tính giá trị đơn hàng từ hai field | `FT.AGGREGATE ... APPLY` | Thuộc tính dẫn xuất |
| Lọc nhóm có tổng tiền vượt ngưỡng | `FT.AGGREGATE ... FILTER` **sau GROUPBY** | Những nhóm đã qua điều kiện |
| Tìm nhiều tài liệu theo ngữ nghĩa vector | Query trên index VECTOR phù hợp | Các match và độ tương tự |

Một truy vấn `FT.AGGREGATE` bắt đầu bằng **tìm tài liệu theo query của Search**, sau đó chạy các bước tổng hợp. Nó **không tự làm GROUP BY trên mọi key trong Redis** nếu chưa tạo index phù hợp.

```mermaid
flowchart LR
    H["Redis Hash / JSON documents"] --> I["FT.CREATE index"]
    I --> Q["Base query: tenant, status, category..."]
    Q --> L["LOAD / APPLY / FILTER"]
    L --> G["GROUPBY + REDUCE"]
    G --> S["SORTBY / LIMIT hoặc WITHCURSOR"]
    S --> R["Kết quả tổng hợp cho Java API"]
```

**Từ vựng:** *document* là một key Hash/JSON đã được index; *row* là dòng dữ liệu đi qua pipeline; *group* là tập các row có chung giá trị thuộc tính; *reducer* là phép tổng hợp như đếm, cộng hoặc trung bình.

## 3. Cú pháp và những bước trong pipeline

Cấu trúc thường gặp:

```text
FT.AGGREGATE index query
  [LOAD n @field ...]
  [APPLY "expression" AS alias]
  [FILTER "predicate"]
  [GROUPBY n @property ...
      REDUCE function nargs [@argument ...] AS alias
      [REDUCE ...]]
  [SORTBY n @property [ASC|DESC] ... [MAX number]]
  [LIMIT offset count]
  [WITHCURSOR COUNT read_size MAXIDLE milliseconds]
  [PARAMS nargs name value ...]
  [DIALECT version]
```

Đây là **mẫu trình bày để đọc**, không phải một câu lệnh nhiều dòng cho `redis-cli`. Phần thực hành sẽ dùng **mỗi câu lệnh trên một dòng** để có thể sao chép vào CLI.

| Thành phần | Ý nghĩa | Bẫy thường gặp |
| --- | --- | --- |
| `index` | Tên Search index đã tạo | Không phải tên một Hash/JSON key |
| `query` | Lọc tài liệu ban đầu bằng cú pháp Search | `*` lấy tất cả tài liệu của index, dễ quá rộng |
| `LOAD` | Tải thuộc tính tài liệu vào pipeline | Quá nhiều field/row làm tăng tải |
| `APPLY` | Tính một thuộc tính mới cho mỗi row | Phải chọn alias và kiểu dữ liệu phù hợp |
| `FILTER` | Giữ row thỏa biểu thức tại vị trí hiện tại của pipeline | Không phải filter có index như base query |
| `GROUPBY` | Nhóm theo một hoặc nhiều thuộc tính | `GROUPBY 0` có nghĩa gom toàn bộ thành một nhóm |
| `REDUCE` | Tính COUNT, SUM, AVG, MIN, MAX... | Sai `nargs` hoặc alias làm lệnh lỗi |
| `SORTBY` | Sắp thứ tự các row/group kết quả | Sắp xếp lớn có thể tốn bộ nhớ |
| `LIMIT` | Chỉ lấy một đoạn output | Không làm mọi bước GROUPBY trước nó trở thành O(1) |
| `WITHCURSOR` | Đọc kết quả theo các lô có cursor phía server | Cần đọc tiếp và giải phóng cursor |
| `DIALECT` | Chọn cú pháp/khả năng query của phiên bản tương ứng | Không nên mặc định mọi server có cùng dialect |

**Quan trọng:** pipeline là một chuỗi có thứ tự. `APPLY` có thể tạo `@line_total` để `GROUPBY`/`REDUCE` ở bước sau sử dụng; `FILTER` trước GROUPBY khác `FILTER` sau GROUPBY. `LOAD` lấy thuộc tính nguồn trước những bước cần chúng, không tùy ý đặt `LOAD` sau nhóm/tổng hợp. `DIALECT` thường nằm ở cuối lệnh.

## 4. Tạo index và dữ liệu lab có kết quả tính tay

Để kiểm chứng một truy vấn tổng hợp, cần tập dữ liệu nhỏ có kết quả tính trước. Ta sẽ dùng **8 đơn hàng** thuộc hai tenant; một đơn chưa thanh toán để phân biệt bộ lọc.

| Đơn | Tenant | Danh mục | Trạng thái | Học viên | Đơn giá (`amount`) | Số lượng (`quantity`) | Rating |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| 1 | acme | redis | paid | s7 | 100 | 2 | 5 |
| 2 | acme | redis | paid | s8 | 150 | 1 | 4 |
| 3 | acme | java | paid | s7 | 80 | 1 | 5 |
| 4 | acme | java | pending | s9 | 120 | 1 | 3 |
| 5 | acme | redis | paid | s9 | 120 | 3 | 4 |
| 6 | acme | java | paid | s10 | 200 | 2 | 4 |
| 7 | beta | redis | paid | s11 | 999 | 1 | 1 |
| 8 | acme | java | paid | s8 | 60 | 2 | 5 |

Với dữ liệu này:

- Tenant `acme` có **7** đơn, trong đó **6 paid** và **1 pending**.
- Sáu đơn `acme + paid` chia đều **3 redis, 3 java**.
- Tổng cột `amount` theo danh mục: `redis = 370`, `java = 340`.
- Nếu mỗi đơn có giá trị `line_total = amount × quantity`: `redis = 710`, `java = 600`, tổng **1.310**.
- Hai danh mục đều có 3 học viên khác nhau; toàn bộ 6 đơn paid có **4 học viên khác nhau** (`s7, s8, s9, s10`).

### 4.1. Tạo index Search cho các Hash

Chạy lệnh dưới đây trong Redis CLI có Search capability:

```redis
FT.CREATE idx:lab:orders ON HASH PREFIX 1 lab:aggr:order: SCHEMA tenant TAG SORTABLE status TAG SORTABLE category TAG SORTABLE student TAG SORTABLE amount NUMERIC SORTABLE quantity NUMERIC SORTABLE rating NUMERIC SORTABLE
```

Giải thích:

- `idx:lab:orders` là **tên index**, không phải Redis Hash có cùng tên.
- `ON HASH` chọn index tài liệu Hash. Search cũng có thể index JSON với `ON JSON` và schema JSONPath.
- `PREFIX 1 lab:aggr:order:` chỉ lấy các key bắt đầu bằng tiền tố lab này.
- `TAG` cho các field định danh/trạng thái có thể lọc chính xác như `@tenant:{acme}`; `NUMERIC` dùng cho số.
- `SORTABLE` cho các thuộc tính dự định được sử dụng thường xuyên trong sort/group/reducer để chúng sẵn trong pipeline với chi phí đọc thấp hơn; đổi lại **tăng bộ nhớ index**.

Một index không cần `SORTABLE` ở tất cả field trong mọi ứng dụng: chỉ bật theo nhu cầu truy vấn thực. Bài lab dùng `SORTABLE` rộng hơn để các bước tổng hợp dễ quan sát và tránh lỗi thiếu thuộc tính.

### 4.2. Nạp đúng tám Hash

```redis
HSET lab:aggr:order:1 tenant acme status paid category redis student s7 amount 100 quantity 2 rating 5
HSET lab:aggr:order:2 tenant acme status paid category redis student s8 amount 150 quantity 1 rating 4
HSET lab:aggr:order:3 tenant acme status paid category java student s7 amount 80 quantity 1 rating 5
HSET lab:aggr:order:4 tenant acme status pending category java student s9 amount 120 quantity 1 rating 3
HSET lab:aggr:order:5 tenant acme status paid category redis student s9 amount 120 quantity 3 rating 4
HSET lab:aggr:order:6 tenant acme status paid category java student s10 amount 200 quantity 2 rating 4
HSET lab:aggr:order:7 tenant beta status paid category redis student s11 amount 999 quantity 1 rating 1
HSET lab:aggr:order:8 tenant acme status paid category java student s8 amount 60 quantity 2 rating 5
```

Sau khi dữ liệu được index, kiểm tra:

```redis
FT.INFO idx:lab:orders
FT.SEARCH idx:lab:orders '@tenant:{acme} @status:{paid}' LIMIT 0 10 DIALECT 2
```

Truy vấn Search sẽ có **6 tài liệu** thỏa điều kiện tenant `acme` và trạng thái `paid`. Nó **không** gồm đơn 4 (`pending`) hay đơn 7 (tenant `beta`). `FT.INFO` cho số liệu index; khi mới nạp, cần phân biệt việc index chưa cập nhật xong trong cấu hình cụ thể với lỗi dữ liệu.

**Lưu ý an toàn:** mọi câu lệnh tạo/xóa ở đây dành cho Redis thực hành riêng. Trên production, chỉ dùng index name và prefix đã được review, không tạo một index bao phủ toàn bộ keyspace ngoài ý muốn.

## 5. GROUPBY và REDUCE COUNT: đếm theo nhóm

Bắt đầu từ câu hỏi đơn giản nhất: có bao nhiêu đơn đã thanh toán theo danh mục?

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @orders DESC LIMIT 0 10 DIALECT 2
```

Cách đọc lệnh:

1. `idx:lab:orders`: chọn index đã tạo.
2. `'@tenant:{acme} @status:{paid}'`: lấy đúng **6** tài liệu.
3. `GROUPBY 1 @category`: chia theo **một** thuộc tính là `category`.
4. `REDUCE COUNT 0 AS orders`: đếm số row mỗi nhóm; `COUNT` **không cần tham số field**, nên `nargs = 0`.
5. `SORTBY 2 @orders DESC`: sắp theo cột `orders` giảm dần. Con số **2** là số token của tiêu chí sort (`@orders` và `DESC`), không phải số nhóm.
6. `LIMIT 0 10`: trả tối đa 10 dòng bắt đầu ở offset 0.

Kết quả nghiệp vụ:

| category | orders |
| --- | ---: |
| redis | 3 |
| java | 3 |

Vì cùng số lượng, **thứ tự giữa hai nhóm không được đảm bảo** nếu chỉ sort theo `orders`. Nếu UI phải ổn định, thêm tiêu chí thứ hai:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 4 @orders DESC @category ASC LIMIT 0 10 DIALECT 2
```

Khi đó, trong tình huống cùng count, thứ tự theo danh mục tăng dần là `java` trước `redis`. Đừng dựa vào thứ tự mặc định của kết quả GROUPBY để tạo phân trang ổn định.

### Một kết quả tổng hợp có hình dạng khác FT.SEARCH

`FT.AGGREGATE` thường trả **số dòng kết quả** ở phần đầu phản hồi và sau đó là những row thuộc tính–giá trị. Sau GROUPBY, mỗi row đại diện **một nhóm**, không còn là một đơn hàng riêng.

Ví dụ minh họa về mặt ý nghĩa:

```text
2 rows:
  {category: "java",  orders: "3"}
  {category: "redis", orders: "3"}
```

Giá trị số có thể được thư viện client hiển thị dưới dạng chuỗi trong các row. Hãy parse và kiểm tra kiểu dữ liệu thay vì giả định mọi reducer trả Java `long` trực tiếp.

## 6. SUM, AVG, MIN, MAX và COUNT_DISTINCT

Với một GROUPBY, có thể đặt **nhiều REDUCE** để tạo nhiều chỉ số:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS sum_amount REDUCE AVG 1 @rating AS avg_rating REDUCE MIN 1 @amount AS min_amount REDUCE MAX 1 @amount AS max_amount SORTBY 2 @sum_amount DESC LIMIT 0 10 DIALECT 2
```

| category | orders | sum_amount | avg_rating | min_amount | max_amount |
| --- | ---: | ---: | ---: | ---: | ---: |
| redis | 3 | 370 | ≈ 4,3333 | 100 | 150 |
| java | 3 | 340 | ≈ 4,6667 | 60 | 200 |

Phân biệt:

- `COUNT` đếm **row trong nhóm**.
- `SUM` cộng giá trị số của một field.
- `AVG` tính trung bình các giá trị số có mặt và hợp lệ.
- `MIN`/`MAX` lấy nhỏ nhất/lớn nhất của field.
- `COUNT_DISTINCT` đếm số giá trị **phân biệt** của một thuộc tính, khác số row.

Ví dụ đếm số học viên khác nhau theo danh mục:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders REDUCE COUNT_DISTINCT 1 @student AS unique_students SORTBY 2 @category ASC DIALECT 2
```

Kết quả: cả `java` và `redis` đều có **3 đơn** và **3 học viên khác nhau**. Nhưng tổng số học viên khác nhau của **toàn bộ** 6 đơn không phải 6, vì một học viên có thể xuất hiện trong nhiều danh mục.

### GROUPBY 0: tính thống kê toàn bộ tập match

`GROUPBY 0` gom tất cả row thành **một nhóm duy nhất**:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 0 REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS total_amount REDUCE COUNT_DISTINCT 1 @student AS unique_students DIALECT 2
```

Kết quả: `orders = 6`, `total_amount = 710` và `unique_students = 4`. Tổng `total_amount` ở đây chỉ là **tổng cột amount**, **chưa nhân số lượng**. Muốn doanh thu theo dòng đơn hàng, phần tiếp theo sẽ dùng `APPLY`.

**Dữ liệu bẩn ảnh hưởng số liệu:** nếu `amount` bị thiếu, sai kiểu hoặc không được index, reducer có thể cho kết quả hoặc lỗi không như dự đoán. Với production, cần validate schema, xác định quy tắc xử lý field null/missing và kiểm thử sai lệch giữa nguồn dữ liệu và index.

## 7. LOAD và APPLY: tính thuộc tính mới trước khi GROUPBY

Giả sử cột `amount` là **đơn giá** còn `quantity` là **số lượng**. Doanh thu của mỗi dòng đơn hàng:

\[
\text{line\_total} = \text{amount} \times \text{quantity}
\]

Sử dụng `APPLY` để tính thuộc tính dẫn xuất trên từng row:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total SORTBY 2 @line_total DESC LIMIT 0 10 DIALECT 2
```

Ý nghĩa:

- `LOAD 3 @category @amount @quantity` đưa ba thuộc tính của document vào pipeline.
- `APPLY '@amount * @quantity' AS line_total` tạo cột `line_total`.
- `SORTBY 2 @line_total DESC` sắp theo giá trị cột vừa tính.

Với dữ liệu `acme + paid`, sáu `line_total` là **200, 150, 80, 360, 400, 120**. Giá trị lớn nhất là **400** (đơn 6), tiếp theo **360** (đơn 5). Cần phân biệt `line_total` là giá trị mỗi dòng, còn `revenue` ở phần dưới là tổng của nhiều dòng trong nhóm.

### Tổng doanh thu theo danh mục

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue REDUCE COUNT 0 AS orders SORTBY 2 @revenue DESC LIMIT 0 10 DIALECT 2
```

| category | orders | revenue |
| --- | ---: | ---: |
| redis | 3 | 710 |
| java | 3 | 600 |

Kiểm chứng bằng phép tính tay:

```text
redis = 100×2 + 150×1 + 120×3 = 200 + 150 + 360 = 710
java  =  80×1 + 200×2 +  60×2 =  80 + 400 + 120 = 600
tổng  = 710 + 600 = 1310
```

### LOAD có luôn bắt buộc không?

Không. Thuộc tính khai báo `SORTABLE` có thể sẵn trong pipeline cho GROUPBY, SORTBY và các phép giảm mà không phải tải lại document. `LOAD` hữu ích khi cần giá trị nguồn chưa sẵn hoặc muốn chủ động đem một số field vào phép biến đổi. Nhưng **LOAD toàn bộ field trên hàng triệu document có thể tốn nhiều chi phí**, vì Redis phải đọc nội dung gốc cho từng row.

Trong bài lab, dùng `LOAD` có chủ đích để làm rõ dữ liệu đầu vào của `APPLY`. Trong production, nên đo hai phương án và chỉ bật `SORTABLE`/`LOAD` cho các thuộc tính thực sự cần thiết.

## 8. FILTER: lọc trước và sau tổng hợp cho kết quả khác nhau

`FILTER` đánh giá một biểu thức dựa trên **row hiện có tại vị trí của pipeline**. Nó khác **base query** chạy qua search index ở đầu câu lệnh.

### 8.1. FILTER trước GROUPBY: loại từng đơn hàng

Ví dụ chỉ tính những đơn paid, thuộc acme, có `amount >= 100`:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 1 @amount FILTER '@amount >= 100' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @category ASC DIALECT 2
```

Trong sáu đơn paid của acme, những đơn đủ ngưỡng là **1, 2, 5, 6**. Kết quả nhóm: `redis = 3`, `java = 1`. Hai đơn paid có amount 80 và 60 đã bị loại **trước khi đếm**.

Điều kiện này cũng có thể diễn đạt ở base query bằng **numeric range được index**:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid} @amount:[100 +inf]' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @category ASC DIALECT 2
```

Hai lệnh có cùng **kết quả nghiệp vụ** trên fixture này, nhưng cách thực thi khác: numeric range trong base query có thể tận dụng index để giảm tài liệu cần xử lý, trong khi `FILTER` là bước **hậu truy vấn**. Với dữ liệu lớn, **đẩy những điều kiện đã index lên query** thường hiệu quả hơn.

### 8.2. FILTER sau GROUPBY: loại nhóm theo chỉ số tổng

Nếu mục tiêu là “chỉ hiển thị danh mục có **doanh thu ít nhất 650**”, lọc phải diễn ra **sau khi đã tính revenue**:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue FILTER '@revenue >= 650' SORTBY 2 @revenue DESC DIALECT 2
```

Kết quả chỉ còn nhóm `redis` với doanh thu **710**; nhóm `java` có doanh thu 600 nên bị loại.

**Bẫy logic:** nếu đưa điều kiện `@line_total >= 650` trước GROUPBY, tất cả sáu đơn đều nhỏ hơn 650 và không còn row nào để tổng hợp. Một điều kiện trên **từng dòng** khác với một điều kiện trên **tổng của nhóm**.

Có thể diễn đạt sự khác biệt như:

```text
Base query / FILTER trước GROUPBY  -> điều kiện trên đơn hàng
GROUPBY + REDUCE                   -> tính số liệu theo danh mục
FILTER sau GROUPBY                 -> điều kiện trên số liệu danh mục
```

## 9. Nhiều thuộc tính GROUPBY và nhóm toàn cục

Khi báo cáo cần xem doanh thu theo **danh mục và trạng thái**, dùng nhiều thuộc tính:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme}' GROUPBY 2 @category @status REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS total_amount SORTBY 4 @category ASC @status ASC DIALECT 2
```

Kết quả:

| category | status | orders | total_amount |
| --- | --- | ---: | ---: |
| java | paid | 3 | 340 |
| java | pending | 1 | 120 |
| redis | paid | 3 | 370 |

`GROUPBY 2 @category @status` có **hai thuộc tính nhóm**. Redis không tự thêm dòng tổng cộng `ALL` kiểu SQL `ROLLUP` cho mỗi danh mục; nếu muốn tổng toàn cục, có thể chạy `GROUPBY 0` hoặc xây các bước tổng hợp tiếp theo.

### Pipeline có thể có nhiều GROUPBY

Ví dụ trước tiên tính revenue theo category, rồi cộng tất cả revenue nhóm:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue GROUPBY 0 REDUCE SUM 1 @revenue AS total_revenue DIALECT 2
```

Kết quả có **một dòng** với `total_revenue = 1310`. Phép `SUM` cuối làm việc trên **hai row đã nhóm** (710 và 600), không phải trực tiếp trên tám Hash ban đầu.

Chaining nhiều `GROUPBY`/`APPLY` có thể rất mạnh, nhưng pipeline càng dài càng cần tài liệu hóa rõ từng loại row ở từng bước. Đặt alias theo ý nghĩa nghiệp vụ (`line_total`, `revenue`, `total_revenue`), tránh dùng tên `sum1`, `tmp2` khó kiểm chứng.

## 10. SORTBY, LIMIT và phân trang kết quả tổng hợp

### SORTBY đếm số token, không phải số field

`SORTBY` có phần `nargs` là **số token mô tả tiêu chí sort**, bao gồm cả `ASC`/`DESC`:

| Ví dụ | Ý nghĩa |
| --- | --- |
| `SORTBY 1 @revenue` | Sắp tăng dần theo revenue mặc định |
| `SORTBY 2 @revenue DESC` | Sắp giảm dần theo revenue |
| `SORTBY 4 @orders DESC @category ASC` | Sắp theo count, rồi tên nhóm |

Nếu ghi `SORTBY 1 @revenue DESC`, bạn đã khai báo sai số token, có thể nhận lỗi cú pháp hoặc Redis hiểu phần còn lại sai.

### LIMIT trả một phần output, không giảm mọi chi phí trung gian

`LIMIT 0 10` trả tối đa 10 row; `LIMIT 10 10` bỏ qua 10 row đầu. Nếu chỉ có hai nhóm, `LIMIT 0 1` trả một nhóm, nhưng `GROUPBY` vẫn có thể phải xử lý toàn bộ tài liệu thỏa điều kiện để tính số liệu đúng.

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount SORTBY 2 @total_amount DESC LIMIT 0 1 DIALECT 2
```

Kết quả là nhóm `redis` (370). Việc chỉ trả một dòng **không có nghĩa** Redis chỉ cần đọc một đơn hàng.

### SORTBY MAX giúp tối ưu những truy vấn Top N

Với các truy vấn chỉ cần N nhóm lớn nhất, có thể dùng `MAX`:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount SORTBY 2 @total_amount DESC MAX 2 LIMIT 0 2 DIALECT 2
```

`MAX 2` cho phép tối ưu giữ tập phần tử đứng đầu trong quá trình sort, không phải giới hạn số document được xét trước GROUPBY. Với tập dữ liệu lớn, chọn `MAX` theo số kết quả Top N thật sự cần, đo RAM/CPU và tránh offset cực lớn.

**Phân trang ổn định:** nếu dữ liệu nguồn thay đổi giữa hai lần chạy, thứ tự nhóm/doanh thu có thể đổi. `LIMIT 0 10` rồi `LIMIT 10 10` qua hai request không tạo snapshot; nếu cần báo cáo nhất quán tại một thời điểm, thiết kế snapshot/phiên bản hoặc dùng cursor với giới hạn phù hợp.

## 11. WITHCURSOR và FT.CURSOR: đọc kết quả theo lô

Khi kết quả aggregate có nhiều nhóm, dùng `WITHCURSOR` để lấy từng phần thay vì trả hết trong một response:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme}' GROUPBY 2 @category @status REDUCE COUNT 0 AS orders SORTBY 4 @category ASC @status ASC WITHCURSOR COUNT 2 MAXIDLE 30000 DIALECT 2
```

Phản hồi có **phần dữ liệu của lô đầu** và một **cursor ID** do server cấp. Sao chép chính cursor ID được trả về (không phải số tự đặt trong ví dụ) để đọc phần tiếp theo:

```text
FT.CURSOR READ idx:lab:orders <cursor-id-thật> COUNT 2
FT.CURSOR READ idx:lab:orders <cursor-id-trả-về-tiếp> COUNT 2
```

Các dòng trong khối trên là **mẫu cần thay placeholder**, không thể chạy nguyên xi. Lặp lại `FT.CURSOR READ` tới khi cursor ID trả về bằng **0** (đã đọc hết). Nếu không cần cursor nữa, xóa nó:

```text
FT.CURSOR DEL idx:lab:orders <cursor-id-thật>
```

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `WITHCURSOR` | Yêu cầu chế độ trả kết quả theo cursor |
| `COUNT 2` | Gợi ý kích thước đọc mỗi lần, không phải tổng số nhóm |
| `MAXIDLE 30000` | Thời gian cursor được phép idle theo mili giây, tùy giới hạn phiên bản |
| `FT.CURSOR READ` | Đọc những row tiếp theo |
| `FT.CURSOR DEL` | Giải phóng tài nguyên của cursor còn tồn tại |

Cursor giữ trạng thái trên server và chiếm tài nguyên; nó có timeout và **không nên giữ lâu**. Khi key/index đổi, rebalance hoặc dữ liệu cập nhật, không mặc định cursor là ảnh chụp giao dịch hoàn toàn bất biến trong mọi mô hình triển khai. Chọn `LIMIT` cho kết quả nhỏ/Top N và cursor khi thật sự cần tuần tự tiêu thụ nhiều row.

## 12. Thống kê theo tenant, phân quyền và độ mới dữ liệu

Khi một index chứa nhiều tenant, **`*` rất nguy hiểm** nếu API không tự giới hạn phạm vi truy cập:

```redis
FT.AGGREGATE idx:lab:orders '*' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount DIALECT 2
```

Lệnh minh họa này tính tổng trên cả `acme` và `beta`. Vì đơn 7 của `beta` có amount **999**, số liệu không còn là báo cáo riêng của `acme`. Nếu endpoint của khách hàng acme gửi truy vấn đó, có thể gây **rò rỉ dữ liệu tổng hợp giữa tenant**.

Thay vì vậy, dùng điều kiện tenant ở **base query** được xây dựng từ danh tính đã xác thực:

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE SUM 1 @amount AS total_amount DIALECT 2
```

**Tên index, PREFIX và Redis ACL không tự thay thế kiểm soát phân quyền theo tenant ở ứng dụng.** Nếu các tenant có yêu cầu cách ly mạnh, cân nhắc tách namespace/index và quyền truy cập ở tầng dữ liệu. Không cho client HTTP truyền trực tiếp tên index hoặc biểu thức Search tùy ý với quyền Redis rộng.

Một số điều kiện về độ tin cậy của số liệu:

- **Thời điểm cập nhật:** Hash/JSON nguồn thay đổi sẽ ảnh hưởng đến index theo cơ chế Search; cần kiểm tra độ trễ cập nhật và cách đọc trong môi trường thực tế, nhất là khi có replica/failover.
- **TTL/eviction:** key nguồn hết hạn hoặc bị loại do memory policy sẽ làm tập tài liệu thay đổi, khiến tổng số liệu giảm không phải vì đơn hàng bị hủy.
- **Độ bền:** Redis persistence/replication không tự bảo đảm số liệu kế toán đúng yêu cầu pháp lý. Database giao dịch, event log hoặc kho phân tích có thể là nguồn có thẩm quyền.
- **Giao dịch chéo hệ thống:** `FT.AGGREGATE` không tạo một giao dịch nhất quán với PostgreSQL/MySQL khi nguồn đang ghi.
- **Schema:** một field thiếu, sai kiểu hoặc ngoài index có thể làm thống kê bị thiếu hoặc reducer tính sai.

Đối với doanh thu, nên định nghĩa rõ “đã thanh toán”, đơn bị hoàn tiền, đơn nhiều dòng, tiền tệ, thuế và thời điểm ghi nhận doanh thu. Fixture này chỉ tính `amount × quantity` để minh họa **cú pháp aggregate**, không phải mô hình kế toán sản xuất.

## 13. Dữ liệu JSON, vector và vị trí của FT.AGGREGATE

### Index dữ liệu JSON

Redis Query Engine cũng có thể index các field từ RedisJSON nếu server hỗ trợ:

```text
FT.CREATE idx:course:json ON JSON PREFIX 1 course:json:
  SCHEMA $.category AS category TAG SORTABLE
         $.price AS price NUMERIC SORTABLE
         $.status AS status TAG
```

Đoạn trên chỉ là **minh họa dạng nhiều dòng**; khi chạy trên `redis-cli` tương tác, đặt toàn bộ thành một lệnh và bảo đảm server có khả năng JSON. Sau khi tạo index, có thể `FT.AGGREGATE idx:course:json ... GROUPBY 1 @category REDUCE AVG 1 @price AS avg_price` tương tự Hash.

Khác biệt chính nằm ở **schema index và nguồn field**: với JSON, `FT.CREATE` dùng JSONPath và alias `AS`; nếu `LOAD` giá trị từ JSON, biểu thức path/alias phải tuân theo quy tắc của phiên bản Search đang chạy. Không mặc định mọi JSONPath phức tạp đều có thể đưa vào GROUPBY trực tiếp mà không chuẩn hóa schema.

### Kết hợp với tìm kiếm vector

Trong chương **Tìm kiếm và vector**, vector index phục vụ bài toán tìm các tài liệu tương tự theo embedding (KNN). `FT.AGGREGATE` lại phục vụ **biến đổi và tổng hợp các row** dựa trên tập match của query và những thuộc tính đã index/LOAD. Chúng giải quyết những khía cạnh khác nhau:

| Câu hỏi | Thành phần chính |
| --- | --- |
| Tìm khóa học gần một embedding truy vấn | Search với field VECTOR / KNN |
| Tìm tất cả khóa học thuộc danh mục `redis` | TAG/TEXT query trên index |
| Đếm khóa học theo danh mục trong tập match | `FT.AGGREGATE GROUPBY ... COUNT` |
| Tính điểm trung bình metadata của nhóm match | `FT.AGGREGATE ... AVG` |
| Cộng trực tiếp hàng nghìn vector thành một centroid chính xác | Không mặc định dùng reducer số thông thường cho dữ liệu vector nhị phân |

Việc kết hợp một query vector với pipeline tổng hợp phụ thuộc **cú pháp KNN, DIALECT, field VECTOR và tính năng Query Engine** đang dùng. Khi làm vector search, phải chú ý số candidate K, filter metadata và ý nghĩa thống kê chỉ trên **tập match**; không suy rằng tổng hợp Top K vector đại diện cho toàn bộ tập dữ liệu.

## 14. Tích hợp Java và kiểm chứng kết quả

Trong Java có thể dùng Jedis, Lettuce hoặc Spring Data Redis; tên API cho `FT.AGGREGATE` khác nhau theo phiên bản. Thay vì phụ thuộc một chữ ký chưa xác minh, ví dụ sau là **pseudocode** về quy trình tích hợp:

```java
// Pseudocode: không phải chương trình biên dịch nguyên xi.
String index = "idx:lab:orders";
String tenant = authenticatedPrincipal.tenantId(); // không lấy mù từ HTTP body
String status = "paid";

// Validate/escape TAG values hoặc dùng parameterized query khi client hỗ trợ.
String query = searchQueryBuilder.andTag("tenant", tenant)
                                 .andTag("status", status);

var rows = searchClient.aggregate(
    index,
    query,
    groupBy("category")
        .count("orders")
        .sum("amount", "total_amount")
        .sortDesc("total_amount")
        .limit(0, 20)
);

for (var row : rows) {
    String category = row.string("category");
    long orders = row.longValue("orders");
    double total = row.doubleValue("total_amount");
    metrics.recordAggregateRow(category, orders, total);
}
```

Trong một triển khai thực tế:

1. **Xác minh server:** chạy đúng index, đúng Search capability, phiên bản dialect và ACL.
2. **Xác minh client:** API aggregator có đủ reducers, alias, filter, cursor; nếu thiếu, xem giao diện gửi lệnh tương ứng của SDK.
3. **Validate input:** tenant, status, category, giới hạn số nhóm, số trang; không nối biểu thức Search từ input không tin cậy mà không escape/parameterize.
4. **Parse output:** kiểm tra row thuộc tính–giá trị, kiểu số, trường thiếu; phân biệt số dòng nhóm với số tài liệu đầu vào.
5. **Giới hạn tài nguyên:** timeout, batch, cursor lifetime, số nhóm tối đa, payload, retry có kiểm soát và metric.
6. **Đối soát dữ liệu:** dùng fixture tính tay và một tập nguồn có thẩm quyền để kiểm tra tổng tiền, nhất là khi có cập nhật đồng thời.

### Vì sao không dùng DOUBLE cho tiền tệ production?

Redis aggregate có thể xử lý các trường numeric dưới dạng số thực. Nhưng tiền tệ cần quy tắc **làm tròn, đơn vị nhỏ nhất, thuế và độ chính xác** phù hợp. Ví dụ học thuật dùng số nguyên `amount` để tránh nhiễu. Với ứng dụng thực, có thể lưu tiền theo đơn vị nhỏ nhất (ví dụ đồng hoặc cent tùy tiền tệ) trong giới hạn an toàn và tính toán/đối soát bằng kiểu decimal chính xác ở tầng có thẩm quyền.

## 15. Tối ưu hiệu năng và quan sát vận hành

Lệnh aggregate có thể phải xét nhiều document, tải field và duy trì state của group. `LIMIT` nhỏ **không** bảo đảm CPU/RAM luôn nhỏ, vì phép tổng hợp có thể xảy ra trước khi output bị giới hạn.

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra/giảm rủi ro |
| --- | --- | --- |
| Truy vấn chậm dù trả 10 nhóm | Base query quét nhiều match; GROUPBY xử lý nhiều row | Thu hẹp filter dùng index; benchmark số match |
| RAM tăng khi GROUPBY | Quá nhiều nhóm khác nhau hoặc reducer tốn bộ nhớ | Giới hạn cardinality, tránh GROUPBY ID tùy ý |
| `LOAD *` làm query chậm | Phải tải nhiều field từ mỗi Hash/JSON | Chỉ LOAD field cần, cân nhắc SORTABLE |
| Sort chậm ở hàng nghìn nhóm | Sắp xếp nhiều row trước LIMIT | `SORTBY ... MAX N` nếu chỉ cần Top N |
| Cursor tồn tại quá lâu | Client không đọc hết và không DEL | Theo dõi cursor timeout, xóa khi không dùng |
| Tổng số liệu bất thường | Sai tenant, status, data type, TTL hoặc index | Đối soát fixture, kiểm tra query và `FT.INFO` |
| Dashboard lệch database | Redis đóng vai trò cache/index chưa đồng bộ hoặc dữ liệu bị eviction | Xác định độ mới, cơ chế rebuild và nguồn sự thật |
| Truy vấn lúc cao điểm làm tăng p99 | Aggregate dài chiếm tài nguyên server | Rate limit, timeout, tách workload/phân vùng phù hợp |

Các lệnh kiểm tra trong lab:

```redis
FT.INFO idx:lab:orders
INFO memory
INFO stats
MEMORY USAGE lab:aggr:order:1
```

`FT.INFO` giúp xem trạng thái, quy mô và đặc điểm index; `MEMORY USAGE` chỉ ước tính bộ nhớ **một Hash**, không bao gồm toàn bộ chi phí index Search. Cần đo cả RAM index, p95/p99 của API, latency, timeout, số match/group và tính đúng của kết quả.

### Quy tắc thiết kế trước khi đưa vào production

- **Lọc càng sớm càng tốt:** điều kiện index trong base query, điều kiện hậu tính toán trong `FILTER` đúng vị trí.
- **Cân nhắc SORTABLE:** tăng memory nhưng giúp nhiều thao tác group/sort tránh tải lại field.
- **Đặt alias rõ nghĩa:** `orders`, `revenue`, `avg_rating`; không dựa vào tên mặc định của reducer.
- **Kiểm soát nhóm:** GROUPBY trên ID gần như duy nhất có thể tạo số nhóm rất lớn; chỉ nhóm theo chiều thật sự hữu ích.
- **Giới hạn phản hồi:** `LIMIT` hoặc cursor, timeout và kích thước batch phù hợp.
- **Không dùng một aggregate cache như nguồn kế toán duy nhất:** xây cơ chế đối soát, snapshot hoặc kết xuất chính thức khi cần.
- **Tôn trọng Redis Cluster:** chỉ mục, phân mảnh, client và triển khai Query Engine cần được kiểm thử theo sản phẩm/thực tế, không tự suy từ một node local.

## 16. Bài lab từ đầu đến cuối

Thực hiện trên **Redis thử nghiệm riêng**, không phải production. Với Docker, một cách khởi tạo server có Search capability:

```bash
docker pull redis/redis-stack-server:latest
docker run --name redis-aggregate-lab --rm -d redis/redis-stack-server:latest
docker exec redis-aggregate-lab redis-cli PING
docker exec -it redis-aggregate-lab redis-cli
```

Container ví dụ không publish cổng Redis ra host. Tag `latest` chỉ thích hợp cho lab; khi cần tái hiện kết quả hoặc triển khai, phải **pin phiên bản/image digest** và kiểm tra tập lệnh hỗ trợ. Sau dòng `docker exec -it ... redis-cli`, nhập các lệnh `redis` dưới đây trong phiên CLI tương tác.

### Bước A — Tạo index và nạp fixture

Chạy đúng lệnh `FT.CREATE` và tám lệnh `HSET` ở mục 4. Nếu đã tạo index ở một lần chạy trước, `FT.CREATE` sẽ báo index tồn tại; không tự động xóa index không rõ quyền sở hữu. Với container lab mới, tên index ban đầu chưa có.

```redis
FT.SEARCH idx:lab:orders '@tenant:{acme} @status:{paid}' LIMIT 0 10 DIALECT 2
```

Mục tiêu của bước này là xác nhận tập đầu vào có **6** tài liệu. Nếu con số khác, kiểm tra `FT.INFO`, key prefix, status/tenant và việc index đã xử lý dữ liệu hay chưa, trước khi kiểm tra phép cộng.

### Bước B — Đếm và tổng amount theo danh mục

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 1 @category REDUCE COUNT 0 AS orders REDUCE SUM 1 @amount AS sum_amount SORTBY 2 @sum_amount DESC DIALECT 2
```

Dự kiến **redis: 3 đơn, sum_amount 370**; **java: 3 đơn, sum_amount 340**.

### Bước C — Tính doanh thu từng dòng rồi tổng hợp

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue SORTBY 2 @revenue DESC DIALECT 2
```

Dự kiến **redis = 710, java = 600**. Nếu kết quả khác, đọc lại bảng fixture và kiểm tra có lẫn đơn 4 chưa thanh toán hay đơn 7 của tenant beta không.

### Bước D — So sánh FILTER trước và sau GROUPBY

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 1 @amount FILTER '@amount >= 100' GROUPBY 1 @category REDUCE COUNT 0 AS orders SORTBY 2 @category ASC DIALECT 2
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' LOAD 3 @category @amount @quantity APPLY '@amount * @quantity' AS line_total GROUPBY 1 @category REDUCE SUM 1 @line_total AS revenue FILTER '@revenue >= 650' SORTBY 2 @revenue DESC DIALECT 2
```

Truy vấn đầu còn **4 đơn** (redis 3, java 1). Truy vấn sau chỉ còn **1 nhóm** (redis 710). Hai kết quả khác nhau vì **vị trí FILTER** trong pipeline.

### Bước E — Tổng toàn cục và học viên distinct

```redis
FT.AGGREGATE idx:lab:orders '@tenant:{acme} @status:{paid}' GROUPBY 0 REDUCE COUNT 0 AS orders REDUCE COUNT_DISTINCT 1 @student AS unique_students REDUCE SUM 1 @amount AS total_amount DIALECT 2
```

Dự kiến: **orders 6**, **unique_students 4**, **total_amount 710**. Lưu ý `total_amount 710` **trùng tình cờ** với revenue của riêng danh mục redis (710) trong fixture này; hai con số có nguồn gốc khác nhau. Đừng đánh đồng `SUM(amount)` với `SUM(amount × quantity)`.

### Bước F — Dọn đúng index và key của lab

Trên container thực hành do bạn tạo, xóa index **không kèm `DD`** rồi gỡ chính xác tám Hash:

```redis
FT.DROPINDEX idx:lab:orders
UNLINK lab:aggr:order:1 lab:aggr:order:2 lab:aggr:order:3 lab:aggr:order:4 lab:aggr:order:5 lab:aggr:order:6 lab:aggr:order:7 lab:aggr:order:8
```

`FT.DROPINDEX` không có `DD` chỉ gỡ **index**, không mặc định xóa Hash nguồn; `UNLINK` mới gỡ những key đã chỉ định. Không chạy `FT.DROPINDEX` đối với index đang phục vụ người khác, không dùng `FLUSHALL`/`FLUSHDB` trên Redis chia sẻ.

Thoát `redis-cli` bằng `exit` rồi dừng container lab (nếu chính bạn tạo nó) trên terminal host:

```bash
docker stop redis-aggregate-lab
```

## 17. Lỗi thường gặp và câu hỏi vận dụng

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `ERR unknown command 'FT.AGGREGATE'` | Server thiếu Search/Query Engine | Xác minh loại Redis và `COMMAND INFO` |
| `Unknown Index name` | Chưa `FT.CREATE`, sai index hoặc index bị xóa | `FT.INFO idx:lab:orders`, kiểm tra tên và quyền |
| Không có kết quả dù Hash đang tồn tại | Sai PREFIX/schema, filter không khớp, index chưa sẵn sàng | Kiểm tra `FT.SEARCH` rồi mới aggregate |
| `GROUPBY` hoặc `REDUCE` thiếu thuộc tính | Field không có trong pipeline, tên alias sai | Xem `SORTABLE`, `LOAD` và thứ tự các bước |
| `SORTBY` báo lỗi | Đếm sai `nargs` (quên ASC/DESC) | `SORTBY 2 @revenue DESC` hoặc `SORTBY 4 ...` |
| Tổng doanh thu ra 710 thay vì 1310 | Chỉ `SUM(amount)`, chưa nhân quantity | `APPLY '@amount * @quantity' AS line_total` rồi SUM |
| Số nhóm đúng nhưng thứ tự khác | Không sort hoặc hòa giá trị sort | Thêm trường sort phụ để ổn định |
| FILTER không làm truy vấn nhanh | FILTER được thực thi sau base query | Đưa điều kiện đã index vào base query nếu có thể |
| Khác biệt giữa `COUNT` và `COUNT_DISTINCT` | Một học viên có nhiều đơn | Phân biệt số row với số giá trị khác nhau |
| Truy vấn trả 2 dòng nhưng có 6 đơn | Sau GROUPBY là số **nhóm**, không phải số document | Xem pipeline và kết quả từ FT.SEARCH |
| Kết quả rò dữ liệu tenant khác | Quên giới hạn tenant trong base query | Bắt buộc filter tenant từ danh tính xác thực |
| Cursor không còn dùng được | Đã đọc hết, hết idle timeout hoặc xóa | Quản lý vòng đời cursor và retry có giới hạn |
| RAM/latency tăng khi LOAD hoặc GROUPBY | Quá nhiều row/nhóm, đọc nhiều field | Thu hẹp query, field, batch, giới hạn tài nguyên |

Tự trả lời:

1. `FT.AGGREGATE` cần gì trước khi chạy được trên Redis? Vì sao `HSET` có dữ liệu không đồng nghĩa Search index đã tồn tại?
2. `FT.SEARCH` và `FT.AGGREGATE` khác nhau như thế nào về mục tiêu và hình dạng phản hồi?
3. Trong `GROUPBY 1 @category REDUCE COUNT 0 AS orders`, các số `1` và `0` biểu thị điều gì?
4. Vì sao `SORTBY 2 @revenue DESC` có `nargs = 2`, còn sort hai tiêu chí mỗi tiêu chí có một hướng cần `SORTBY 4`?
5. Trên fixture, sáu đơn paid của acme có `SUM(amount)` bằng bao nhiêu? Nếu nhân quantity, tổng revenue bằng bao nhiêu?
6. Vì sao `FILTER '@amount >= 100'` trước GROUPBY khác `FILTER '@revenue >= 650'` sau GROUPBY?
7. `GROUPBY 0` dùng để làm gì? Khi nào `COUNT_DISTINCT` khác `COUNT`?
8. `LOAD` và `SORTABLE` có liên hệ gì tới CPU/RAM của một pipeline?
9. `LIMIT 0 1` có đảm bảo Redis chỉ xử lý một tài liệu không? `SORTBY ... MAX N` giúp việc gì?
10. Khi nào nên dùng `WITHCURSOR`? Vì sao client cần đọc đến cursor ID 0 hoặc xóa cursor khi bỏ dở?
11. Nếu index chứa cả tenant acme và beta, tại sao query `*` có thể gây sai số liệu hoặc rò rỉ thông tin?
12. Khi tổng hợp metadata của các tài liệu tìm kiếm theo vector, tại sao thống kê trên Top K không đương nhiên đại diện cho toàn bộ kho dữ liệu?

**Ghi nhớ:** `FT.AGGREGATE` thực hiện **query trên Search index** rồi chạy một pipeline tổng hợp. `LOAD` đưa dữ liệu nguồn vào, `APPLY` tạo field dẫn xuất, `FILTER` lọc row ở vị trí hiện tại, `GROUPBY` nhóm, `REDUCE` tính COUNT/SUM/AVG và các hàm khác, `SORTBY` sắp xếp, `LIMIT` hoặc `WITHCURSOR` giới hạn/duyệt kết quả. Đúng thứ tự pipeline, đúng ý nghĩa field, đúng phạm vi tenant và đúng chiến lược index là nền tảng để tạo báo cáo Redis nhanh và đáng tin.

### Tài liệu tham khảo chính thức

- [FT.AGGREGATE — cú pháp, reducers và ví dụ](https://redis.io/docs/latest/commands/ft.aggregate/).
- [FT.CREATE — cách tạo index và schema HASH/JSON](https://redis.io/docs/latest/commands/ft.create/).
- [Aggregations — pipeline, FILTER và cursor](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/aggregations/).
- [FT.AGGREGATE order of operations — thứ tự và ràng buộc cú pháp](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/aggregations-syntax/).
