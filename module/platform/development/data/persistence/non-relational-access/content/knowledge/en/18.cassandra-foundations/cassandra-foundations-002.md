# Khóa phân vùng, khóa sắp xếp và câu truy vấn được mô hình hỗ trợ

## 1. Tư duy Cassandra: bắt đầu bằng câu truy vấn, không bắt đầu bằng ERD

Giả sử dịch vụ Java phải phục vụ các yêu cầu:

1. Lấy **20 sự kiện gần nhất** của đơn hàng `O-1024` thuộc tenant `T-01`.
2. Lấy sự kiện của chính đơn đó **trong một khoảng thời gian**.
3. Tra cứu một sự kiện theo **ID duy nhất**.
4. Liệt kê **đơn hàng mới nhất của một khách** theo tháng.
5. Tìm mọi sự kiện loại `PAYMENT_FAILED` của toàn hệ thống.

Trong cơ sở dữ liệu quan hệ, ta có thể thiết kế một bảng dữ liệu tương đối chuẩn hóa rồi tạo thêm index cho từng truy vấn. Với **Apache Cassandra**, điểm xuất phát hợp lý thường là **query-first modeling**: mỗi bảng được thiết kế để truy cập hiệu quả một hoặc một nhóm *query shapes* xác định. Lý do là Cassandra phân tán các hàng theo **partition key**, còn **clustering columns** sắp thứ tự các hàng *bên trong cùng một partition*. Không có một thứ tự toàn cục áp dụng cho mọi partition.

Bài này thuộc chương **Cassandra căn bản**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát Java truy cập các mô hình NoSQL như document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j), đồng thời thực hành driver, chỉ mục, đọc/ghi, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trọng tâm ở đây là **khóa phân vùng, khóa sắp xếp và những câu truy vấn mà khóa đã chọn thực sự hỗ trợ**; các kho khác xuất hiện để làm rõ trách nhiệm nguồn dữ liệu và read model.

**Sau bài học, bạn có thể:**

- Phân biệt **CQL primary key**, **partition key đơn/kép**, **clustering column** và **regular column**.
- Đọc `PRIMARY KEY (a,b,c)` so với `PRIMARY KEY ((a,b),c)`, chỉ rõ vị trí dữ liệu và thứ tự đọc.
- Viết `CREATE TABLE`, `INSERT` và `SELECT` phù hợp với truy vấn theo partition, prefix clustering và range.
- Nhận ra truy vấn cần quét rộng, `ALLOW FILTERING`, fan-out hay một bảng read model khác.
- Thiết kế bucketing để tránh partition quá nóng/quá lớn, đồng thời hiểu chi phí của việc đọc nhiều bucket.
- Dùng Java Driver 4.x chuẩn bị truy vấn, ràng buộc tham số, đặt consistency/page size, đọc các trang và xử lý lỗi.

## 2. Bốn khái niệm cần phân biệt

| Khái niệm | Vai trò trong CQL | Câu hỏi nó giải quyết |
|---|---|---|
| **Partition key** | Xác định partition/token và cách dữ liệu được phân phối, nhân bản | Hàng thuộc **nhóm lưu trữ** nào? |
| **Clustering columns** | Xác định danh tính các hàng còn lại và thứ tự *trong một partition* | Các hàng trong nhóm **sắp như thế nào**? |
| **PRIMARY KEY** | Gồm partition key và toàn bộ clustering columns; định danh hàng | Làm sao xác định **một hàng cụ thể**? |
| **Regular columns** | Chứa dữ liệu ngoài khóa | Cần trả thông tin nào sau khi tìm hàng? |

Một CQL table có **một định nghĩa PRIMARY KEY**, nhưng partition key có thể gồm **nhiều cột**, và sau đó có thể có **nhiều clustering columns**. Với `PRIMARY KEY ((tenant_id,order_id),event_ts,event_id)`:

- Partition key là cặp **`(tenant_id,order_id)`**.
- Clustering columns theo thứ tự là **`event_ts`, `event_id`**.
- Full primary key gồm **cả bốn giá trị**; hai sự kiện khác nhau cùng đơn và cùng thời gian vẫn có thể khác `event_id`.
- Các cột như `event_type`, `payload_json` không tham gia trực tiếp vào việc chọn partition/sắp xếp.

~~~mermaid
flowchart TD
    Q["SELECT theo tenant_id + order_id"] --> H["Hash partition key → token"]
    H --> N["Replica set / node phụ trách token range"]
    N --> P["Partition: T-01 / O-1024"]
    P --> A["event_ts=11:04, event_id=e3"]
    P --> B["event_ts=11:02, event_id=e2"]
    P --> C["event_ts=10:59, event_id=e1"]
    D["Clustering order DESC chỉ bên trong partition"] --> P
~~~

Diagram là **mô hình logic**, không phải sơ đồ vị trí đĩa cứng cố định. Cassandra dùng partitioner/token và cơ chế replication để xác định các replica lưu dữ liệu. Không suy rằng một partition luôn chỉ được lưu trên đúng một máy vật lý; nó có các bản sao tùy replication factor và topology.

## 3. Cú pháp PRIMARY KEY: dấu ngoặc quyết định ranh giới partition

### 3.1. Ba định nghĩa tưởng giống nhưng khác hẳn

~~~sql
-- A: một partition cho mỗi tenant_id; không có clustering.
PRIMARY KEY (tenant_id)

-- B: tenant_id là partition key; order_id và event_ts
-- là hai clustering columns.
PRIMARY KEY (tenant_id, order_id, event_ts)

-- C: (tenant_id,order_id) là composite partition key;
-- event_ts là clustering column.
PRIMARY KEY ((tenant_id, order_id), event_ts)
~~~

| Định nghĩa | Partition key | Clustering columns | Hệ quả |
|---|---|---|---|
| `PRIMARY KEY (tenant_id)` | `tenant_id` | Không có | Một hàng định danh theo mỗi tenant trong bảng đó |
| `PRIMARY KEY (tenant_id, order_id, event_ts)` | `tenant_id` | `order_id`, `event_ts` | **Tất cả đơn của tenant** nằm chung partition; có thể cực lớn |
| `PRIMARY KEY ((tenant_id,order_id),event_ts)` | `tenant_id + order_id` | `event_ts` | Mỗi **đơn trong tenant** có partition riêng |

**Sai lầm điển hình:** lập trình viên muốn partition theo hai cột nhưng viết `PRIMARY KEY (tenant_id,order_id,...)` mà không có **ngoặc đôi** cho composite partition key. Khi tenant có hàng triệu đơn, một partition theo `tenant_id` có thể trở nên quá lớn/hot.

### 3.2. Hash token không tạo thứ tự theo tenant hoặc order

Cassandra dùng giá trị partition key để tính token theo partitioner. Hai ID gần nhau theo từ điển **không bắt buộc nằm gần nhau** trên ring. Do đó truy vấn “mọi đơn có order_id từ O-100 đến O-200” **không được hỗ trợ trực tiếp bằng cách range-scan partition key** như range trên một clustering column.

Partition key phù hợp nhất khi có thể **xác định cụ thể** một partition hoặc tập nhỏ partition để truy vấn. Cơ chế `token(...)` có thể phục vụ quét theo token range trong công cụ bảo trì/phân tán công việc, nhưng **không phải index tìm kiếm theo business range**.

## 4. Thiết kế bảng sự kiện theo đơn hàng

Giả sử nghiệp vụ cần liệt kê lịch sử theo đơn, mới nhất trước, với event ID để loại trùng và phân biệt các sự kiện cùng timestamp.

~~~sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    source_version bigint,
    payload_json text,
    PRIMARY KEY ((tenant_id, order_id), event_ts, event_id)
) WITH CLUSTERING ORDER BY (
    event_ts DESC,
    event_id DESC
);
~~~

**Đọc DDL theo thứ tự:**

1. Cặp `(tenant_id,order_id)` xác định **một partition**. Đơn trùng ID ở tenant khác vẫn tách được.
2. `event_ts` là clustering column đầu, được sắp **giảm dần**.
3. `event_id` là clustering column thứ hai; giúp định danh khi hai event cùng thời gian và tạo thứ tự xác định khi timestamp trùng.
4. `event_type`, `source_version` và `payload_json` là các cột ngoài khóa. Không thể dùng chúng để lọc hiệu quả **chỉ vì chúng được khai báo trong bảng**.
5. `timestamp` có độ chính xác mili giây ở BSON/CQL timestamp-style; `event_id uuid` dùng làm tie-break độc lập, **không nên ngầm cho rằng UUID ngẫu nhiên phản ánh thời gian tạo**.

Trong Cassandra, định nghĩa khóa và thứ tự clustering phải phù hợp **trước khi nạp dữ liệu**. Thay đổi khóa chính/`CLUSTERING ORDER BY` về sau thường đòi **bảng mới + migration**, không chỉ một lệnh sửa column option đơn giản.

### 4.1. Dữ liệu mẫu

~~~sql
INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id,
     event_type, source_version, payload_json)
VALUES (
    'T-01', 'O-1024', '2026-11-29T11:04:00Z',
    00000000-0000-4000-8000-000000000003,
    'OrderPaid', 3, '{"status":"PAID"}'
);

INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id,
     event_type, source_version, payload_json)
VALUES (
    'T-01', 'O-1024', '2026-11-29T11:02:00Z',
    00000000-0000-4000-8000-000000000002,
    'OrderCreated', 2, '{"status":"PENDING"}'
);
~~~

Các UUID và thời điểm chỉ để minh họa. Với hệ thống thực, `event_id` phải được tạo ổn định theo **identity của sự kiện** trước khi publish/retry; nếu retry sinh ID mới, một sự kiện có thể thành hai hàng, khiến timeline bị trùng.

## 5. Những câu truy vấn bảng vừa thiết kế hỗ trợ tốt

### 5.1. Liệt kê sự kiện mới nhất trong một partition

~~~sql
SELECT event_ts, event_id, event_type, source_version
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
LIMIT 20;
~~~

Đây là **query shape chủ đạo**: xác định toàn bộ composite partition key, đọc theo clustering order đã khai báo và dừng khi đủ 20 hàng phù hợp. Nếu không có giới hạn hoặc partition chứa nhiều dữ liệu/tombstone, chi phí có thể lớn.

### 5.2. Đọc trong khoảng thời gian của một đơn

~~~sql
SELECT event_ts, event_id, event_type
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
  AND event_ts >= '2026-11-01T00:00:00Z'
  AND event_ts <  '2026-12-01T00:00:00Z';
~~~

Vì đã xác định partition, điều kiện range trên **clustering column đầu** `event_ts` có thể chọn một khoảng liên tục bên trong partition. Đây chính là kiểu truy vấn cần tính đến khi định nghĩa clustering key.

### 5.3. Đọc chính xác một sự kiện theo toàn khóa

~~~sql
SELECT event_type, payload_json
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
  AND event_ts = '2026-11-29T11:04:00Z'
  AND event_id = 00000000-0000-4000-8000-000000000003;
~~~

Câu lệnh xác định toàn bộ PRIMARY KEY. Nếu API **chỉ biết event_id** mà không biết tenant/order/time, bảng này **không có đường lookup trực tiếp bằng event_id**. Có thể cần một bảng `event_by_id` riêng nếu đó là query quan trọng.

### 5.4. Sắp theo clustering order

~~~sql
SELECT event_ts, event_id, event_type
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
ORDER BY event_ts DESC, event_id DESC
LIMIT 20;
~~~

Theo thiết kế này, kết quả tương ứng với clustering order đã khai báo. Cassandra hỗ trợ một số dạng `ORDER BY` bị **ràng buộc bởi clustering columns, thứ tự và chiều** đã định nghĩa; không cho phép tùy ý sắp xếp theo mọi regular column như một công cụ báo cáo SQL tổng quát.

## 6. Ma trận truy vấn: có đường truy cập hay không?

Với `order_events_by_order`:

| Nhu cầu | Ví dụ điều kiện | Đánh giá | Giải pháp |
|---|---|---|---|
| 20 event mới nhất một đơn | `tenant_id=? AND order_id=? LIMIT 20` | **Tốt** | Đọc một partition theo clustering order |
| Event trong tháng của một đơn | Full partition key + `event_ts` range | **Tốt nếu partition được quản lý kích thước** | Duyệt khoảng clustering có giới hạn |
| Tìm event theo full key | Partition + `event_ts=? AND event_id=?` | **Tốt** | Truy cập theo primary key |
| Chỉ có tenant, không có order ID | `tenant_id=?` | **Không đủ composite partition key** | Bảng theo tenant/bucket hoặc tập partition xác định |
| Chỉ có order ID | `order_id=?` | **Không có tenant scope** | Phải biết tenant hoặc bổ sung lookup có kiểm soát |
| Tìm mọi event loại `OrderPaid` | `event_type=?` | **Không được khóa này hỗ trợ trực tiếp** | Thiết kế bảng theo event type/bucket; xem SAI theo trường hợp |
| Lấy 20 event gần nhất toàn hệ | `ORDER BY event_ts DESC LIMIT 20` | **Không có global order theo partition** | Read model riêng, top-k fanout có giới hạn |
| Sort theo payload/amount | `ORDER BY payload_json` | **Không hợp clustering order** | Đổi mô hình/read model; không ép sắp toàn cluster |
| Lọc theo khách và khoảng ngày | `customer_id=? AND event_ts...` | **Không có partition key đó** | Tạo bảng truy vấn theo khách |
| Đếm toàn hệ thống mỗi request | `SELECT COUNT(*)` thiếu partition | **Không phù hợp với hot-path** | Counter/precomputed aggregation có quy tắc |

**Quy tắc đọc bảng:** một index hay lựa chọn consistency khác không thể tự biến mọi cột thành clustering column. Nếu nghiệp vụ cần truy vấn theo cách khác thường xuyên, hãy thiết kế **một đường đọc khác**.

## 7. Prefix và giới hạn của điều kiện clustering

Trong một partition, clustering columns sắp theo thứ tự khai báo: `event_ts` trước rồi `event_id`. Các điều kiện thường phải chọn **một dải liên tục theo thứ tự clustering**.

~~~text
Partition (T-01,O-1024):
  (11:04, e3) → OrderPaid
  (11:04, e1) → NoteAdded
  (11:02, e2) → OrderCreated
  (10:59, e4) → AddressChanged
~~~

Các ví dụ:

| WHERE | Ý nghĩa / lưu ý |
|---|---|
| Full partition key | Đọc một partition theo thứ tự clustering |
| Full partition key + `event_ts=?` | Nhóm sự kiện ở một thời điểm, có thể khác event ID |
| Full partition key + `event_ts>=?` | Một khoảng clustering liên tục |
| Full partition key + `event_ts=? AND event_id=?` | Một hàng cụ thể |
| Full partition key + **chỉ** `event_id=?` | Bỏ qua clustering prefix; không phải truy vấn tự nhiên |
| Full partition key + range trên `event_ts` rồi tùy ý filter `event_id` | Có thể không được CQL chấp nhận hoặc không có đường đọc hiệu quả theo query shape; xem tuple restrictions/phiên bản |

**Không viết một truy vấn rồi mặc định Cassandra sẽ chạy kế hoạch quét mọi hàng như SQL.** CQL có các ràng buộc đối với partition/clustering selection để tránh các truy vấn vô tình lan toàn cụm. Với query không được hỗ trợ, hãy điều chỉnh mô hình hoặc tạo bảng mới.

### 7.1. Truy vấn tuple theo clustering

Cassandra hỗ trợ một số dạng quan hệ trên tuple clustering columns, ví dụ `(c1,c2) > (?,?)`, theo các điều kiện và khả năng của CQL. Đây là công cụ nâng cao để chọn dải clustering **không phải giấy phép lọc tùy ý các cột không thuộc khóa**. Nếu dùng tuple cho keyset pagination, phải kiểm chứng **clustering direction, kiểu dữ liệu, bound và kết quả khi timestamp trùng** trong phiên bản Cassandra triển khai.

## 8. ORDER BY chỉ có ý nghĩa theo clustering order

Trong nhiều RDBMS, `ORDER BY arbitrary_field` có thể thực hiện nhờ index hoặc sort kết quả. Cassandra được tối ưu để đọc **một partition đã có thứ tự**:

- `ORDER BY` trên **clustering columns**; cách sắp được phép phụ thuộc thứ tự và hướng định nghĩa trong `CLUSTERING ORDER BY` hoặc chiều ngược tương ứng.
- Không có index toàn cục cung cấp `ORDER BY event_ts DESC` trên mọi partition.
- Đổi sort chính từ thời gian sang `event_type` không phải chỉ đổi câu SELECT; thường cần bảng khác.
- Khi truy vấn nhiều partition, **đừng mặc định** có một global sorted stream và hiệu năng giống một partition, kể cả khi một số dạng `IN` hợp lệ.

### 8.1. Vì sao một clustering key `event_ts` chưa đủ?

Nếu hai sự kiện của một đơn có cùng millisecond timestamp và khóa chỉ là `((tenant_id,order_id),event_ts)`, chúng có **cùng full primary key**. `INSERT` tiếp theo có thể **upsert** cùng hàng thay vì tạo sự kiện thứ hai. Thêm `event_id` làm clustering column thứ hai để phân biệt. Đồng thời cần event ID **ổn định khi retry**.

### 8.2. Hướng sắp xếp khác yêu cầu thêm bảng?

Nếu API chỉ cần đọc **cùng các clustering columns theo chiều ngược**, Cassandra có thể hỗ trợ thứ tự reverse tương ứng. Nhưng nếu muốn sắp theo **cột khác**, ví dụ `total_amount DESC` hay `event_type`, đổi thứ tự clustering trong câu query thường không đủ. Hãy cân nhắc bảng/materialized projection riêng và đánh giá tính nhất quán khi nhân bản.

## 9. Partition key: độ phân bố, kích thước và hot spot

Một partition key **phân bố đều** không tự động đảm bảo hệ thống tốt: còn phải kiểm tra **số hàng trong mỗi partition, bytes/partition, tốc độ ghi và số lượt đọc**.

### 9.1. Thiết kế quá thô: tất cả dữ liệu của tenant trong một partition

~~~sql
-- Ví dụ KHÔNG phù hợp khi mỗi tenant có lượng đơn rất lớn.
CREATE TABLE order_events_bad (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_type text,
    PRIMARY KEY (tenant_id, order_id, event_ts)
);
~~~

Vì partition key chỉ là `tenant_id`, một tenant lớn có thể sinh **partition cực rộng**, làm tăng áp lực lên replica phụ trách token tương ứng. Truy vấn một đơn phải duyệt logic clustering `order_id + event_ts` trong partition tenant thay vì định vị partition của một order. Một số query có thể vẫn hoạt động, nhưng thiết kế này sẽ **lệch tải và khó quản lý vòng đời** khi dữ liệu tăng.

### 9.2. Thiết kế quá mịn: một partition cho mỗi hàng

~~~sql
-- Không tận dụng được việc các event của một order
-- nằm cùng partition để đọc tuần tự theo thời gian.
PRIMARY KEY ((tenant_id, order_id, event_id))
~~~

Trong cấu trúc trên, mỗi sự kiện có partition key riêng. Muốn xem toàn bộ timeline của một đơn, ứng dụng không thể đọc một partition theo clustering order; nó cần biết các event ID hoặc một bảng lookup khác.

**Chọn “độ hạt” của partition theo query phổ biến**: nhóm các hàng thường được đọc cùng nhau, nhưng giới hạn kích thước nhóm trong điều kiện tải thực.

### 9.3. Độ chọn lọc không phải vấn đề duy nhất

| Phương án partition key | Ưu điểm | Rủi ro |
|---|---|---|
| `tenant_id` | Query toàn tenant có thể gần một partition | Hot partition/cực rộng ở tenant lớn |
| `(tenant_id,order_id)` | Timeline một đơn đọc hiệu quả | Một đơn có lịch sử vô hạn vẫn có thể lớn |
| `(tenant_id,order_id,day_bucket)` | Chặn tăng trưởng mỗi bucket khi phù hợp | Đọc lịch sử nhiều ngày cần fan-out |
| `(tenant_id,customer_id,month_bucket)` | Đơn theo khách và tháng, giữ thứ tự thời gian | Query nhiều tháng phải hợp nhất |
| `(tenant_id,event_type,date_bucket)` | Tra sự kiện theo loại trong khoảng ngày | Loại sự kiện rất nóng vẫn có thể lệch tải |

Với một ứng dụng, **nhiều bảng hợp lý hơn một bảng “đa năng”**. Không đo bằng số bảng nhiều hay ít mà bằng **số partition mỗi query phải chạm, kích thước partition và khả năng duy trì read models**.

## 10. Bucketing: giới hạn partition dài hạn

Giả sử một đơn có lịch sử hàng triệu sự kiện do workflow hoặc hệ thống telemetry. `(tenant_id,order_id)` vẫn có thể tạo partition lớn. Một giải pháp là **time bucketing**:

~~~sql
CREATE TABLE order_events_by_order_day (
    tenant_id text,
    order_id text,
    day_bucket date,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    source_version bigint,
    PRIMARY KEY (
        (tenant_id, order_id, day_bucket),
        event_ts,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_ts DESC, event_id DESC
);
~~~

Ở đây toàn bộ bộ ba `(tenant_id,order_id,day_bucket)` là partition key. Sự kiện cùng đơn trong một ngày nằm cùng partition; sang ngày khác sẽ sang một partition khác.

### 10.1. Query một bucket

~~~sql
SELECT event_ts, event_id, event_type
FROM order_events_by_order_day
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
  AND day_bucket = '2026-11-29'
LIMIT 20;
~~~

Đọc timeline nhiều ngày yêu cầu biết các ngày/bucket cần quét, gửi một tập request **được giới hạn** và hợp nhất kết quả theo timestamp + event ID ở application. Cassandra không tự sắp toàn bộ các bucket như thể là một partition duy nhất.

### 10.2. Chọn kích thước bucket bằng số đo

- Một event mỗi phút → khoảng 1.440 event/ngày cho một order rất năng động.
- Một event mỗi giây → khoảng 86.400 event/ngày.
- Một event mỗi mili giây → khoảng 86,4 triệu event/ngày, **bucket theo ngày có thể vẫn quá lớn**.

Các con số chỉ là phép tính minh họa về **số bản ghi lý thuyết**, không phải benchmark partition size. Kích thước thực phụ thuộc payload, cột, tombstone, TTL, compaction và workload. Khi thiết kế, đo **bytes/partition và rows/partition phân vị cao**, không chỉ số trung bình. Với tải cực lớn, có thể dùng hourly bucket hoặc sharding có kiểm soát, đổi lại phải hỗ trợ fan-out/merge.

### 10.3. Bucket phải suy ra được một cách nhất quán

Time bucket cần định nghĩa rõ UTC hay timezone nghiệp vụ. Nếu Java ghi event vào ngày `2026-11-30` theo timezone địa phương nhưng API tính bucket UTC `2026-11-29`, có thể **truy vấn sai partition** dù event vẫn tồn tại. Lưu thời điểm dưới dạng `Instant` và tính bucket theo quy ước được công bố; test thời điểm giáp ngày/tháng.

Nếu dùng hash shard thay cho time bucket, phải lưu hoặc suy được shard key khi đọc. Ngẫu nhiên chia quá nhiều shard khiến query “20 mới nhất” phải chạm tất cả shard, triệt tiêu ưu điểm của một partition query.

## 11. Thiết kế thêm bảng theo một truy vấn khác

Query mới: “20 đơn hàng mới nhất của customer C-71 trong tháng 11/2026, tenant T-01”. Bảng timeline theo order ID **không hỗ trợ trực tiếp** truy vấn này. Thiết kế read table riêng:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket int,
    created_at timestamp,
    order_id text,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

### 11.1. Query khớp đúng khóa

~~~sql
SELECT created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = 'T-01'
  AND customer_id = 'C-71'
  AND month_bucket = 202611
LIMIT 20;
~~~

**Điểm then chốt:**

- Partition key đầy đủ là tenant + customer + tháng.
- Thứ tự trong partition là `created_at DESC,order_id DESC`.
- `month_bucket` là một thành phần của **partition key**, không phải một cột để query range như clustering column.
- Muốn xem 3 tháng cần xác định 3 bucket và hợp nhất theo thứ tự có kiểm soát, không tự có global ORDER BY.

### 11.2. Cần giữ dữ liệu hai bảng như thế nào?

~~~mermaid
flowchart TD
    CMD["Order command / nguồn có thẩm quyền"] --> SRC[("MongoDB orders hoặc owner service")]
    SRC --> E["Outbox event: OrderCreated/OrderUpdated"]
    E --> CON["Idempotent projector"]
    CON --> A[("Cassandra order_events_by_order")]
    CON --> B[("Cassandra orders_by_customer_month")]
    CON --> R[("Redis cache")]
    CON --> N[("Neo4j graph")]
~~~

Một service có thể chọn Cassandra là **nguồn có thẩm quyền** cho một use case khác, nhưng với bối cảnh này MongoDB là owner đơn hàng, còn Cassandra là read model/timeline. **Đừng hai lần ghi MongoDB + Cassandra trong cùng method rồi gọi đó là một transaction xuyên kho**. Dùng outbox/CDC, event ID, source version và idempotent projection nếu yêu cầu đáng tin cậy.

Việc lặp dữ liệu giữa các bảng Cassandra có chi phí ghi và đối soát, nhưng giúp đọc hiệu quả cho những query shapes cụ thể. Không cập nhật các bảng theo những đường độc lập thiếu nhất quán rồi mặc định dữ liệu luôn đúng.

### 11.3. Lookup theo event ID

Nếu ứng dụng bắt buộc truy vấn bằng `(tenant_id,event_id)` mà **không biết order/time**, thêm một bảng locator:

~~~sql
CREATE TABLE event_locator_by_id (
    tenant_id text,
    event_id uuid,
    order_id text,
    event_ts timestamp,
    PRIMARY KEY ((tenant_id, event_id))
);
~~~

~~~sql
SELECT order_id, event_ts
FROM event_locator_by_id
WHERE tenant_id = 'T-01'
  AND event_id = 00000000-0000-4000-8000-000000000003;
~~~

Ứng dụng sau đó có thể đọc event từ `order_events_by_order` bằng toàn khóa. Bảng locator cần được đồng bộ cùng **source event identity**. Nếu yêu cầu consistency mạnh giữa nhiều bảng/nguồn, cần thiết kế transaction/đối soát/idempotency tương ứng; đừng suy rằng hai `INSERT` rời nhau là atomic.

## 12. ALLOW FILTERING, secondary index và Storage-Attached Index (SAI)

### 12.1. Không dùng ALLOW FILTERING như “công tắc tối ưu”

Một truy vấn thiếu partition key:

~~~sql
-- Không phải query shape được thiết kế cho bảng này.
SELECT *
FROM order_events_by_order
WHERE event_type = 'OrderPaid'
ALLOW FILTERING;
~~~

`ALLOW FILTERING` có thể cho phép các truy vấn vốn bị Cassandra từ chối vì phải lọc/quét quá rộng. **Cho phép chạy không đồng nghĩa hiệu quả hay có latency ổn định**. Khi lượng dữ liệu tăng, việc quét nhiều partition và loại phần lớn hàng có thể gây read amplification lớn, timeout và ảnh hưởng cluster.

Một điều kiện thêm vào `WHERE` không có nghĩa Cassandra có thêm đường truy cập index theo trường đó.

### 12.2. Có thể dùng index thay cho bảng đọc mới không?

Cassandra có các cơ chế indexing tùy phiên bản/triển khai, như secondary indexes và **Storage-Attached Index (SAI)** trong Cassandra 5.x. Index có thể hỗ trợ một số truy vấn trên regular columns, nhưng phải kiểm tra:

1. Phiên bản Cassandra triển khai **thực sự hỗ trợ index loại đó** và data type/operator tương ứng.
2. Truy vấn có độ chọn lọc hợp lý hay trả một tập rất rộng?
3. Có yêu cầu `ORDER BY` tùy ý không? **Index không tự tạo global clustering order**.
4. Có kết hợp tenant scope, range, pagination và consistency đúng nghĩa không?
5. Chi phí ghi, compaction, rebuild, storage và vận hành index có chấp nhận được không?

**Quy tắc thực dụng:** khi một truy vấn quyết định luồng nghiệp vụ và có tần suất cao, ưu tiên thiết kế partition/clustering **tự nhiên cho truy vấn đó**; index là công cụ bổ sung có giới hạn, không thay thế việc hiểu primary key.

### 12.3. Sai lầm “đổi ALLOW FILTERING thành LIMIT 20”

~~~sql
SELECT *
FROM order_events_by_order
WHERE event_type = 'OrderPaid'
LIMIT 20
ALLOW FILTERING;
~~~

Giới hạn số hàng **trả về** không chứng minh server chỉ phải đọc 20 hàng. Nếu bản ghi phù hợp hiếm và phân bố rộng, cluster vẫn phải làm nhiều việc để tìm đủ kết quả. Cần thiết kế đường đọc theo `event_type`/date bucket hoặc read model tổng hợp.

## 13. IN, quét nhiều partition và bài toán global top-N

Trong một số điều kiện, CQL cho phép `IN` trên thành phần khóa được hỗ trợ, kể cả thành phần partition key ở vị trí nhất định. Nó không tự biến nhiều partition thành **một dải được sắp xếp toàn cục miễn phí**.

Ví dụ có thể được cho phép tùy ràng buộc CQL:

~~~sql
SELECT event_ts, event_type
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id IN ('O-1024', 'O-1025');
~~~

Đây là một query chạm **hai giá trị composite partition key**. Nếu danh sách chứa 10.000 order IDs, fan-out/độ trễ/độ lớn response có thể rất khác hai partition.

**Không dùng `IN` quá lớn chỉ để né thiết kế bảng phù hợp.** Một bảng query theo customer/month có thể phục vụ “20 đơn mới nhất của khách” bằng một partition query, trong khi hàng nghìn lần tra cứu theo order ID + merge sẽ tốn tài nguyên và khó kiểm soát p99.

### 13.1. Muốn 20 sự kiện gần nhất toàn tenant?

Bảng `order_events_by_order` sắp trong **mỗi đơn**, không có thứ tự chung cho tenant. Các lựa chọn:

- Tạo một bảng theo `(tenant_id,day_bucket)` + `event_ts,event_id` nếu lượng event/day và hot partition cho phép.
- Nếu tenant quá lớn, chia nhiều bucket/shard rồi làm **bounded fan-out + k-way merge** ở application hoặc một tầng read service.
- Dùng pipeline tổng hợp/search engine phù hợp cho truy vấn phân tích tùy ý.

Đọc 20 hàng từ 100 partition và merge vẫn không bảo đảm rẻ; cần đo số partition/chunk, concurrency, memory và thời gian tối đa.

## 14. LIMIT, paging state và API phân trang

### 14.1. LIMIT không giống page size

| Khái niệm | Ngữ nghĩa |
|---|---|
| `LIMIT 20` trong CQL | Giới hạn tổng số hàng được trả cho một lệnh SELECT theo semantics CQL |
| Driver page size 50 | Số hàng mục tiêu trong **mỗi network page**; là gợi ý, không nhất thiết chính xác |
| Paging state | Token opaque giúp tiếp tục result set ở vị trí đã dừng |
| ORDER BY clustering | Thứ tự hàng **trong partition** đã được thiết kế |
| Offset/`SKIP 100000` | Không phải primitive offset pagination tự nhiên, rẻ của Cassandra |

Ví dụ query 20 sự kiện gần nhất chỉ cần `LIMIT 20`. Nếu timeline kéo dài và giao diện muốn nhiều trang, dùng **driver paging** hoặc cursor dựa trên clustering key được thiết kế/test phù hợp.

### 14.2. Opaque paging state phải được bảo vệ

- Không đoán hoặc sửa nội dung paging state từ client.
- Ràng buộc paging token với **query shape, tenant, quyền, filter và page size**; không cho client dùng token của tenant khác.
- Token có thể phụ thuộc vào phiên bản driver/protocol/trạng thái dữ liệu; cần chiến lược hết hạn và xử lý token không hợp lệ.
- Paging không đồng nghĩa snapshot bất biến nếu dữ liệu bị thêm/sửa/xóa trong lúc duyệt nhiều trang.
- Không lưu tùy tiện paging state vào log công khai vì nó có thể lộ cấu trúc truy vấn/metadata.

Với Java Driver 4.x, API đồng bộ có thể **tự tải trang kế tiếp khi iterator duyệt hết trang hiện tại**; API bất đồng bộ trả `AsyncResultSet` và yêu cầu gọi `fetchNextPage()` chủ động. Đừng chạy vòng lặp toàn result set chỉ vì nghĩ page size sẽ giới hạn **tổng** số hàng.

### 14.3. Keyset cursor theo clustering columns

Một giao diện muốn trang kế tiếp sau `(event_ts,event_id)` phải dùng điều kiện phản ánh **đúng thứ tự tuple**. Chỉ lọc `event_ts < lastTimestamp` có thể **bỏ sót sự kiện có cùng timestamp**. Dùng paging state hoặc tuple restriction đã được kiểm chứng theo chiều clustering và phiên bản CQL, với tie-break deterministic. Không tự áp cú pháp kiểu SQL `OFFSET` vào Cassandra.

## 15. TTL, tombstone và phần chi phí ẩn của partition read

### 15.1. Vì sao partition read chậm dù có đúng key?

Cassandra dựa trên kiến trúc LSM với memtables/SSTables, compaction và cơ chế tombstone để biểu diễn xóa/hết hạn. Một partition có nhiều dữ liệu đã xóa hoặc hết TTL có thể khiến truy vấn phải xử lý **tombstones** trước khi tìm được các hàng còn sống.

Giả sử partition theo order lưu 10 năm, mỗi ngày rất nhiều event bị TTL:

- `LIMIT 20` chưa chắc chỉ cần xử lý 20 storage entries.
- Tombstone scan, compaction backlog và kích thước partition có thể làm tail latency tăng.
- Dữ liệu cũ có thể tiếp tục được giữ vật lý theo chính sách tombstone/compaction ngay sau khi logic TTL hết hạn.

### 15.2. TTL và bucket gắn với vòng đời truy vấn

~~~sql
INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id,
     event_type, source_version)
VALUES (?, ?, ?, ?, ?, ?)
USING TTL 2592000;
~~~

`USING TTL 2592000` là ví dụ hạn 30 ngày tính theo giây. Không áp TTL cho timeline audit bắt buộc giữ lâu chỉ vì muốn giảm dung lượng. Cần xác định retention theo nghiệp vụ/pháp lý và xây phép đọc tương thích với dữ liệu đã hết hạn.

Chọn bucket theo vòng đời có thể giúp giảm partition quá lớn; các chiến lược compaction như **TimeWindowCompactionStrategy** có thể hữu ích cho workload time-series với TTL phù hợp, nhưng chỉ quyết định sau khi hiểu kích thước window, thời điểm ghi trễ, tombstones và đặc tính đọc. **Compaction không sửa được partition key sai.**

### 15.3. Không dùng COUNT(*) làm chỉ số tài nguyên miễn phí

`SELECT COUNT(*)` trên tập hàng lớn có thể buộc database xử lý nhiều dữ liệu, không tương đương việc đọc một metadata count luôn có sẵn. Với tổng hợp hiển thị thường xuyên, dùng bảng thống kê/read model có quy tắc cập nhật/idempotency rõ ràng thay vì đếm toàn bộ cluster trên mỗi HTTP request.

## 16. INSERT cùng primary key, uniqueness và cập nhật có điều kiện

Trong Cassandra, `INSERT` thường có ngữ nghĩa **upsert**, không tự ném duplicate key exception khi cùng primary key đã tồn tại:

~~~sql
INSERT INTO event_locator_by_id
    (tenant_id, event_id, order_id, event_ts)
VALUES (
    'T-01',
    00000000-0000-4000-8000-000000000003,
    'O-1024',
    '2026-11-29T11:04:00Z'
);
~~~

Nếu gửi lại với cùng `(tenant_id,event_id)`, Cassandra thường ghi/update các ô của hàng đó theo semantics timestamps, chứ không tự “tạo hàng thứ hai” hoặc báo trùng như MongoDB unique index.

### 16.1. Khi cần create-if-absent: LWT

~~~sql
INSERT INTO event_locator_by_id
    (tenant_id, event_id, order_id, event_ts)
VALUES (
    'T-01',
    00000000-0000-4000-8000-000000000003,
    'O-1024',
    '2026-11-29T11:04:00Z'
)
IF NOT EXISTS;
~~~

Đây là **lightweight transaction (LWT)** dùng điều kiện, trả thông tin `[applied]`. Nếu `[applied]=false`, row đã có hoặc điều kiện không thỏa; đó là **kết quả nghiệp vụ có điều kiện**, không phải timeout hạ tầng. LWT có chi phí phối hợp, nên không dùng ở mọi lệnh ghi chỉ vì muốn cú pháp “insert-only”.

LWT bảo vệ **phạm vi điều kiện/partition phù hợp của thao tác**, không tạo unique constraint toàn cluster cho một regular column tùy ý; nếu muốn unique email theo tenant, cần thiết kế bảng reservation có primary key đúng, owner và giao thức nhất quán.

### 16.2. Event identity và xử lý lặp

Muốn timeline không bị trùng khi relay gửi lại:

- Sự kiện phải có một `event_id` **ổn định** được xác định trước retry.
- Partition/clustering phải bảo đảm cùng sự kiện dùng **cùng full primary key** qua mọi lần insert.
- Consumer phải xác định event trùng nên bỏ qua, cập nhật hay báo lỗi dựa trên payload/version.
- Nếu upsert cùng khóa nhưng payload khác, chỉ “không có hàng trùng” chưa đủ chứng minh tính đúng; cần validation/checksum hoặc guard phù hợp.

`event_ts` thường là **event time của domain**, không phải timestamp dùng trong cơ chế last-write-wins của Cassandra. Không đồng nhất hai khái niệm này khi xử lý event đến sai thứ tự.

## 17. Java Driver 4.x: kết nối, prepared statement và truy vấn theo partition

Java Driver 4.x dùng các API như `CqlSession`, `PreparedStatement`, `BoundStatement`, `ResultSet` và `AsyncResultSet` trong namespace `com.datastax.oss.driver.api...`. Từ nhánh 4.18, driver do Apache Software Foundation duy trì; cần xác định phiên bản thư viện phù hợp với Cassandra server và framework trước khi chọn dependency.

### 17.1. Tạo session một lần theo vòng đời service

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

// Ví dụ cấu hình để thử trong một môi trường Cassandra có sẵn.
// datacenter1 và keyspace demo phải khớp cluster thực tế.
try (CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("datacenter1")
    .withKeyspace("demo")
    .build()) {
    System.out.println("Cassandra session ready");
}
~~~

Đoạn trên là **program fragment cho môi trường thử nghiệm**, không phải một cấu hình production hoàn chỉnh. Với dịch vụ Spring/Java thật:

- Tái sử dụng **`CqlSession`** theo vòng đời application; không mở session mới cho mỗi request.
- Cấu hình contact points, local datacenter, TLS/credential/authorization, timeout, consistency, metrics và policy theo deployment.
- Dùng secrets từ môi trường/secret manager; không hardcode password vào source.
- Với managed Cassandra service có secure connect bundle, sử dụng cách kết nối do nhà cung cấp/driver hỗ trợ thay vì giả định địa chỉ localhost.
- Session/driver có cơ chế load-balancing/token-aware routing dựa trên metadata và routing key; truy vấn có **đủ partition key** giúp hệ thống định tuyến hiệu quả hơn.

### 17.2. Prepared statement cho query chủ đạo

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

record OrderEvent(
    Instant eventTime,
    UUID eventId,
    String eventType,
    long sourceVersion
) {}

final class CassandraOrderEventReader {
    private final CqlSession session;
    private final PreparedStatement latest;

    CassandraOrderEventReader(CqlSession session) {
        this.session = session;
        this.latest = session.prepare(
            "SELECT event_ts, event_id, event_type, source_version " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ? LIMIT ?"
        );
    }

    List<OrderEvent> latestEvents(
        String tenantId, String orderId, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        BoundStatement statement = latest.bind(
            tenantId, orderId, limit
        ).setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM
        ).setPageSize(100);

        ResultSet rs = session.execute(statement);
        List<OrderEvent> result = new ArrayList<>();
        for (Row row : rs) {
            result.add(new OrderEvent(
                row.getInstant("event_ts"),
                row.getUuid("event_id"),
                row.getString("event_type"),
                row.getLong("source_version")
            ));
        }
        return List.copyOf(result);
    }
}
~~~

**Lưu ý:**

1. `LIMIT ?` ràng buộc số hàng tối đa ứng dụng cho phép; Java check bảo vệ không chấp nhận 1 triệu hàng từ tham số HTTP.
2. Partition key **gồm đủ `tenant_id` và `order_id`** trong prepared statement. Query shape được thiết kế phục vụ bởi table.
3. Vì bảng có `CLUSTERING ORDER BY (event_ts DESC,event_id DESC)`, API đọc mới nhất không cần tự `ORDER BY` nếu sử dụng thứ tự đã khai báo.
4. `setPageSize(100)` là **page size hint**, không phải tổng số hàng; trong ví dụ, tổng bị khống chế bởi `LIMIT ≤ 100`.
5. `LOCAL_QUORUM` chỉ là **một lựa chọn cấu hình minh họa**; phải kiểm tra replication factor/datacenter/consistency SLO thật.
6. Code giả định `source_version` không null và có kiểu bigint. Nếu dữ liệu cũ thiếu field, adapter cần schema validation/conversion thay vì coi `getLong(...)` mặc định là version hợp lệ.

### 17.3. Driver 4.x có statement immutable

~~~java
BoundStatement statement = latest.bind(tenantId, orderId, 20);

// ĐÚNG: giữ lại bản mới được trả về.
statement = statement.setPageSize(20);

// SAI: lệnh dưới đây không đổi object statement ban đầu.
// statement.setPageSize(20);
~~~

Nhiều API builder/modifier của Java Driver 4.x trả về **statement mới**, không mutate tại chỗ. Bỏ qua return value khiến timeout/consistency/page size chưa chắc được áp dụng như developer nghĩ. Cách này đặc biệt nguy hiểm nếu service tưởng mình đã đặt CL mạnh hơn nhưng thực tế vẫn dùng cấu hình mặc định.

## 18. Ghi sự kiện từ Java và bảo vệ danh tính

Prepared insert giúp giữ query ổn định và tránh ghép CQL từ dữ liệu không tin cậy:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;

final class CassandraOrderEventWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    CassandraOrderEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO order_events_by_order " +
            "(tenant_id, order_id, event_ts, event_id, " +
            "event_type, source_version, payload_json) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?)"
        );
    }

    void append(
        String tenantId,
        String orderId,
        Instant eventTime,
        UUID eventId,
        String eventType,
        long sourceVersion,
        String payloadJson
    ) {
        session.execute(insert.bind(
            tenantId,
            orderId,
            eventTime,
            eventId,
            eventType,
            sourceVersion,
            payloadJson
        ));
    }
}
~~~

Trong Java Driver 4.x, các codec chuẩn có thể ánh xạ CQL `timestamp` ↔ Java `Instant` và CQL `uuid` ↔ Java `UUID`. Phải kiểm tra version driver và kiểu schema thực. Khi gọi `append` lại:

- Dùng **cùng event ID và event time** nếu là cùng sự kiện nghiệp vụ.
- Tránh tạo ID/time mới ở mỗi retry vì sẽ làm xuất hiện hàng khác.
- Nếu sự kiện đã có nhưng payload khác, phải xem là xung đột dữ liệu/ownership, không chỉ “một insert idempotent”.
- Cân nhắc TTL/retention và source-version schema của event.

Việc `session.execute` trả thành công xác nhận kết quả ở mức consistency/write policy cấu hình; không đồng nghĩa projection MongoDB, Redis, Neo4j đã cùng commit.

## 19. Async paging và tránh tải toàn bộ timeline vào JVM

Java Driver 4.x có **`AsyncResultSet`**. Với API bất đồng bộ, `currentPage()` chỉ chứa trang hiện tại; để tiếp tục, ứng dụng phải gọi `fetchNextPage()`.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Consumer;

final class AsyncEventScan {
    private final CqlSession session;
    private final PreparedStatement byOrder;

    AsyncEventScan(CqlSession session) {
        this.session = session;
        this.byOrder = session.prepare(
            "SELECT event_ts, event_id, event_type " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ?"
        );
    }

    CompletionStage<AsyncResultSet> firstPage(
        String tenantId, String orderId
    ) {
        return session.executeAsync(
            byOrder.bind(tenantId, orderId).setPageSize(50)
        );
    }

    CompletionStage<Void> processPages(
        AsyncResultSet page, Consumer<Row> rowHandler
    ) {
        for (Row row : page.currentPage()) {
            rowHandler.accept(row);
        }
        if (!page.hasMorePages()) {
            return CompletableFuture.completedFuture(null);
        }
        return page.fetchNextPage()
            .thenCompose(next -> processPages(next, rowHandler));
    }
}
~~~

**Đây là skeleton để minh họa cơ chế paging**, chưa có giới hạn tổng số trang, deadline, backpressure cho xử lý nặng hoặc xử lý lỗi/retry. Trong production:

- Không dùng nó để quét toàn bộ lịch sử cho mỗi HTTP request.
- Tách phần xử lý nặng khỏi I/O thread của driver (dùng executor nếu cần).
- Dừng sau số hàng/trang theo hợp đồng thay vì đi đến hết partition vô hạn.
- Với API nhiều trang, lưu **paging state opaque** phù hợp với query + tenant + quyền, không xem kết quả nhiều trang là một snapshot bất biến.
- Nếu dùng reactive facade, không chặn thread I/O bằng `get()`/`join()` hay gọi synchronous Cassandra API trong callback nặng.

### 19.1. Vì sao không dùng LIMIT như page size?

Nếu query CQL là `SELECT ... LIMIT 20`, dù driver page size 5 hay 50 thì **tổng** kết quả không vượt 20 theo ngữ nghĩa query. Nếu query không có LIMIT và page size 20, iterator đồng bộ có thể **tiếp tục tải nhiều trang** cho tới hết; page size không bảo vệ API khỏi việc vô tình đọc toàn bộ partition.

## 20. Consistency, replication và cách hiểu kết quả truy vấn

Một partition được sao chép theo replication strategy/factor. **Consistency level (CL)** cho biết mức yêu cầu phản hồi từ các replica cho từng thao tác, không thay đổi partition key hoặc clustering order.

| Khái niệm | Ảnh hưởng | Không giải quyết |
|---|---|---|
| `LOCAL_ONE` | Có thể đọc với ít replica trong local DC, thường latency thấp | Không bảo đảm luôn mới nhất sau failover/ghi đồng thời |
| `LOCAL_QUORUM` | Đòi phản hồi từ quorum local DC theo policy | Không biến Cassandra thành giao dịch ACID xuyên kho |
| `EACH_QUORUM`/CL khác | Yêu cầu phối hợp khác theo replication/topology | Không sửa primary key không hỗ trợ truy vấn |
| `LOCAL_SERIAL`/`SERIAL` | Serial consistency cho điều kiện LWT thích hợp | Không thay mọi write thành LWT |

Chọn CL phải xét **replication factor, network topology, SLO về độ mới và khả dụng**. Đơn giản hóa theo công thức quorum có thể giúp tư duy nhưng không thay thế kiểm tra write/read timestamps, concurrent updates, repair, failover và LWT semantics.

### 20.1. Không tìm thấy không phải lúc nào cũng “không tồn tại ở nguồn”

Nếu Cassandra là read model nhận sự kiện từ MongoDB, một query theo full key trả **0 row** có thể nghĩa:

- Không có sự kiện hợp lệ cho đơn đó ở nguồn.
- Consumer chưa nhận event (projection lag).
- Event đã hết TTL hoặc bị xóa theo retention.
- Query tính sai bucket/ngày hoặc tenant scope.
- Đường đọc hiện tại chưa thấy write theo consistency policy.

Không dùng Cassandra timeline miss để khẳng định Order không tồn tại nếu MongoDB Order Service vẫn là nguồn có thẩm quyền. Nếu API yêu cầu `minVersion`, có thể chờ/fallback/trả pending theo hợp đồng.

### 20.2. LWT và retry sau timeout

`IF NOT EXISTS` có thể trả `[applied]=false` nếu một hàng/condition đã có. Đây là **conditional result**. Nhưng nếu lệnh đã gửi rồi client timeout, **không có kết quả được xác nhận**; server có thể đã áp dụng thao tác. Retry với cùng event ID/khóa và đọc lại dữ liệu hoặc command receipt khi cần xác minh.

Không dùng `ALLOW FILTERING` để “sửa” một lỗi timeout do partition key sai; thay đổi consistency cũng không biến query thiếu khóa thành truy cập chọn lọc.

## 21. Chẩn đoán query chậm và kiểm tra hotspot

### 21.1. Các câu hỏi trước khi tối ưu Java

1. Query có **đầy đủ partition key** không? Nếu composite, có đủ từng thành phần và đúng kiểu?
2. Có fan-out bao nhiêu partition/bucket? Một giá trị tenant/customer nóng hơn bình thường?
3. Clustering restriction có chọn khoảng nhỏ hay đọc gần hết partition?
4. Partition lớn bao nhiêu rows/bytes? Có nhiều tombstone/TTL?
5. `LIMIT` và projection có giảm payload không? Có truy vấn `SELECT *` vô tình lấy JSON lớn?
6. Consistency/replica placement/compaction/GC/network có góp phần vào p95/p99?
7. Connection pool, driver request timeout, speculative execution hoặc retry có làm tăng tải?
8. Có data model phục vụ query khác nhưng code cố dùng lại bảng hiện tại?

### 21.2. Một mẫu “query budget” có thể kiểm thử

~~~text
Endpoint: GET /orders/{id}/events?limit=20
Source role: Cassandra timeline projection
Partition key: (tenant_id, order_id)
Clustering: (event_ts DESC, event_id DESC)
Max partitions per request: 1
Max returned rows: 20
Max response size: configured
Read CL: per product policy, e.g. LOCAL_QUORUM
Timeout + p95/p99: measured under load
Paging: none for first page; opaque token if browsing history
Projection freshness: consumer lag / sourceVersion
~~~

Các giá trị trên là **hợp đồng thiết kế và giới hạn minh họa**, không phải số đo đã thực hiện. Một query “1 partition, LIMIT 20” vẫn có thể chậm khi partition cực lớn/tombstone nhiều hoặc Cassandra cluster đang quá tải.

### 21.3. Metrics hữu ích

| Metric | Mục đích |
|---|---|
| `cassandra_request_latency_p95/p99` | Độ trễ theo query shape và CL |
| `cassandra_request_timeout_total` | Phân biệt timeout đọc/ghi |
| `partition_size_p95/p99` | Phát hiện partition tăng vượt dự kiến |
| `partition_rows_p95/p99` | Chú ý phân phối lệch |
| `tombstone_scanned_total` hoặc diagnostics tương ứng | Tìm read amplification |
| `query_partitions_touched` | Bắt fan-out do thiết kế query |
| `projection_lag_seconds` | Không nhầm Cassandra miss với source không có |
| `lwt_not_applied_total` | Điều kiện không thỏa, không gộp với lỗi mạng |
| `retry_attempts_total` | Nhận biết retry storm |
| `driver_inflight_requests` | Sức chứa/pool và backpressure |

Tên metric tùy framework, exporter và cấu hình observability; bảng là **hợp đồng quan sát đề xuất**. Không đưa raw `orderId`, `customerId` hoặc email thành label metric. Dùng trace/correlation ID và log có redaction để điều tra từng command.

## 22. Kiểm thử khóa, câu truy vấn, phân vùng và xử lý lỗi

### 22.1. Ma trận kiểm thử tích hợp

| Bài thử | Điều phải chứng minh |
|---|---|
| DDL `((tenant_id,order_id),event_ts,event_id)` | Full partition key gồm đúng tenant+order |
| Hai tenant có cùng order ID | Tách partition/không trộn dữ liệu |
| Hai event cùng timestamp khác UUID | Cả hai cùng tồn tại, thứ tự tie-break xác định |
| Query full partition key | Đọc đúng timeline một order |
| Query range event_ts | Chỉ lấy khoảng thời gian trong partition |
| Query chỉ theo tenant | Không được giả là truy cập đúng một partition |
| Query chỉ theo event_id | Cần locator/read table thích hợp |
| ORDER BY event_type | Không tự được clustering order hỗ trợ |
| `LIMIT 20` và driver page size 5 | Không nhầm tổng LIMIT với network page |
| Bucket chuyển ngày UTC | Không làm mất sự kiện giáp ngày |
| Quét nhiều bucket | Merge đúng thứ tự, bounded fan-out |
| Duplicate event ID | Không tạo hai dòng nếu full key giống |
| LWT `IF NOT EXISTS` lần thứ hai | `[applied]=false` khác timeout |
| TTL hết hạn / tombstones | Độ trễ và tính đúng của read path |
| Timeout sau insert đã áp dụng | Giữ event ID và đối soát; không nhân đôi |
| MongoDB đã commit nhưng projection chưa đến | Không trả “Order không tồn tại” từ Cassandra miss |
| Writer/reader CL khác nhau | Kỳ vọng về freshness được kiểm thử |
| Load 1000 writes/s vào một order | Phát hiện hot partition, điều chỉnh bucket nếu cần |

### 22.2. Không chỉ dùng unit test cho CQL

Unit test có thể xác minh builder Java gắn đủ tenant/order ID và giới hạn API, nhưng **không chứng minh CQL thật được Cassandra chấp nhận** hoặc clustering order đúng. Cần integration test trên cluster/test container tương thích với phiên bản triển khai để xác nhận:

- `CREATE TABLE` và query forms được server chấp nhận.
- Dữ liệu cùng timestamp, uuid, TTL và bucket được đọc đúng.
- Query thiếu partition key bị từ chối/chuyển đúng read path.
- Prepared statements, page size, CL và mapping `Instant/UUID` hoạt động.
- Độ trễ khi dữ liệu lớn, tombstones, concurrent writers và failover.

Không coi việc chọn `ALLOW FILTERING` rồi “query chạy được trên 100 row” là test hiệu năng có giá trị khi production có hàng triệu row.

## 23. Bài tập thiết kế theo truy vấn

**Bối cảnh:** dịch vụ Order Platform bằng Java ghi đơn ở MongoDB, cache ngắn hạn trong Redis, đồng bộ sự kiện qua outbox tới Cassandra timeline và cập nhật Neo4j graph. Cassandra nhận khoảng 20 triệu sự kiện/ngày từ nhiều tenant; một số tenant có quy mô lớn hơn hàng trăm lần tenant nhỏ. Những con số này là **giả định của bài tập**, không phải khuyến nghị capacity mặc định.

### Bài A — Đọc PRIMARY KEY và phát hiện partition quá rộng

Cho:

~~~sql
CREATE TABLE events_bad (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY (tenant_id, order_id, event_ts, event_id)
);
~~~

**Câu hỏi:** partition key thực là gì? Nếu T-01 có 10 triệu sự kiện, chúng sẽ tập trung ra sao? Sửa lại để một đơn là một partition, sắp sự kiện mới nhất trước và không làm mất hai event có cùng timestamp.

### Bài B — Chọn query phù hợp

Với `order_events_by_order`, phân loại các câu hỏi:

1. Lấy 20 sự kiện mới nhất của `(T-01,O-42)`.
2. Lấy sự kiện của đơn đó từ `2026-11-01` đến `2026-11-30`.
3. Lấy mọi sự kiện `OrderPaid` của tenant `T-01`.
4. Tìm một event khi chỉ biết `event_id`.
5. Lấy 50 đơn mới nhất của khách `C-71` trong tháng 11.

**Yêu cầu:** câu nào dùng bảng hiện tại, câu nào cần một **query table** hoặc index được kiểm chứng? Viết CQL cho câu 1, 2 và một DDL mẫu cho câu 5.

### Bài C — Bucket có giá phải trả

Một order rất lớn tạo 120.000 event/ngày, trung bình 1 KiB/event trước overhead. Một nhóm đề xuất partition key `(tenant_id,order_id)`; nhóm khác đề xuất `(tenant_id,order_id,day_bucket)`.

**Yêu cầu:**

- Ước lượng dung lượng dữ liệu thô/ngày, chưa bao gồm metadata/replication/compaction.
- Phân tích nóng/partition size nếu không bucket.
- Nếu API lấy 20 event gần nhất **qua ranh giới ngày**, ứng dụng phải xử lý gì?
- Chọn cách đo thực tế trước khi quyết định daily hay hourly bucket.

### Bài D — Các kiểu lỗi thường bị nhầm

1. `INSERT` hai lần cùng full primary key.
2. `INSERT ... IF NOT EXISTS` khi row đã có.
3. Java Driver timeout sau khi gửi insert.
4. Cassandra không thấy event dù MongoDB vừa commit.
5. Reader dùng sai `day_bucket` theo timezone.

**Yêu cầu:** phân biệt **UPSERT**, **CONDITION_NOT_MET**, **UNKNOWN_OUTCOME**, **PROJECTION_LAG**, **WRONG_PARTITION**. Không trả tất cả thành 404 hoặc “database chậm”.

### Bài E — Java và pagination

Viết một `CassandraOrderEventReader` dùng `CqlSession`, `PreparedStatement`, full composite partition key và `LIMIT 20`. Sau đó viết API đọc nhiều trang bằng `AsyncResultSet`. Giải thích:

- Vì sao `setPageSize(20)` không tương đương `LIMIT 20`.
- Vì sao một paging state cần gắn với tenant/filter/authorization.
- Vì sao cursor chỉ chứa timestamp có thể bỏ sót event có timestamp trùng.
- Vì sao `BoundStatement` phải nhận lại giá trị từ `setPageSize`/`setConsistencyLevel`.

### Hướng giải tham khảo

**A:** `PRIMARY KEY (tenant_id,...)` nghĩa chỉ `tenant_id` là partition key. Sửa thành `PRIMARY KEY ((tenant_id,order_id),event_ts,event_id) WITH CLUSTERING ORDER BY (event_ts DESC,event_id DESC)`. Hai event cùng timestamp khác event_id vẫn là hai hàng.

**B:** Query 1–2 dùng một partition và clustering range. Query 3 cần bảng theo loại sự kiện và bucket hoặc một index được đánh giá đúng workload. Query 4 cần locator `(tenant_id,event_id)` nếu tenant đã biết; query 5 dùng `orders_by_customer_month`.

**C:** 120.000 KiB/ngày xấp xỉ 117 MiB/ngày dữ liệu thô (chưa nhân replication/overhead). Theo nhiều tháng, một partition theo order tăng rất lớn. Daily bucket giảm ranh giới mỗi partition nhưng query qua ngày phải xác định các ngày cần đọc rồi merge có giới hạn. Cần đo p95/p99 rows/bytes/partition, write rate, tombstones và latency thực.

**D:** Upsert cùng key không tự báo duplicate; LWT không áp dụng trả `[applied]=false`; timeout sau gửi có thể là unknown outcome; projection lag khác source absence; tính sai bucket là query sai vị trí lưu trữ.

**E:** Prepared query phải có đủ `tenant_id` và `order_id`, bind an toàn, limit và page size tách biệt. Paging state dùng như **token opaque**, không dùng offset tùy ý và không cho token của tenant khác đọc chéo.

## 24. Checklist khi review thiết kế Cassandra

1. **Query inventory:** đã liệt kê từng query shape với filter, sort, limit, range, pagination và tần suất?
2. **Source of truth:** Cassandra là nguồn chính hay projection từ MongoDB/service khác; có công bố độ trễ không?
3. **PRIMARY KEY:** có đọc đúng ngoặc đôi của composite partition key?
4. **Distribution:** token và partition key có tránh hot tenant/hot order/bucket?
5. **Partition size:** đã ước tính **rows/bytes trên phân vị cao**, không chỉ trung bình?
6. **Clustering:** thứ tự cột có khớp equality/range và sort phổ biến?
7. **Tie-break:** full primary key có tránh ghi đè hai event cùng thời điểm?
8. **Query support:** mỗi query có biết đầy đủ partition key hoặc đường index đã kiểm chứng?
9. **Anti-pattern:** có `ALLOW FILTERING`, global sort hay IN cực lớn không được đo?
10. **Multiple tables:** dữ liệu lặp phục vụ query nào, được đồng bộ/idempotent/reconcile ra sao?
11. **Bucketing:** ranh giới ngày/tháng, timezone, fan-out và merge được định nghĩa?
12. **TTL/tombstone:** retention, đọc dữ liệu cũ, compaction và timeout có kế hoạch?
13. **Consistency:** read/write CL, replication factor, local DC và LWT serial CL có phù hợp?
14. **Concurrency:** upsert có đủ hay cần `IF NOT EXISTS`, version/conditional update?
15. **Driver:** dùng session chung, prepared statements, token-aware routing và kiểu CQL/Java đúng?
16. **Paging:** đã phân biệt CQL LIMIT với page size; bảo vệ paging token và giới hạn số trang?
17. **Retry:** ghi sau timeout có command/event ID bền, không tự nhân đôi side effect?
18. **Safety:** không log PII/raw payload, query luôn giới hạn tenant và phân quyền trước khi truy xuất?
19. **Observability:** query p99, large partition, tombstones, timeout, fan-out, replica lag và projection lag?
20. **Tests:** query forms, same-timestamp events, legacy schema, concurrent writers, bucket boundary và integration trên Cassandra thật?

## 25. Ghi nhớ

Trong Cassandra, **PRIMARY KEY không chỉ là một ràng buộc duy nhất**. Cấu trúc khóa là quyết định kiến trúc truy cập: **partition key** quyết định dữ liệu nằm trong nhóm phân phối nào, còn **clustering columns** quyết định thứ tự các hàng **bên trong partition**. `PRIMARY KEY (a,b,c)` và `PRIMARY KEY ((a,b),c)` có ý nghĩa khác nhau; chọn sai có thể tạo partition cực lớn hoặc làm câu truy vấn chủ đạo không thể dùng đường đọc tối ưu.

Hãy thiết kế CQL từ **truy vấn thực tế**: equality của partition key, clustering prefix/range, sort tương thích và giới hạn kết quả. Nếu một API cần query theo khách, event type hoặc global top-N, thường phải thiết kế **read table/index thích hợp** thay vì ép `ALLOW FILTERING` lên bảng timeline theo order. Bucketing, denormalization và fan-out đều có giá phải trả; cần đo kích thước partition, tombstones, latency và write amplification.

Trong Java, tái sử dụng **`CqlSession`**, dùng **prepared/bound statements**, khai báo CL/page size rõ ràng, giữ event identity ổn định và tránh retry mù sau timeout. Cassandra có ngữ nghĩa upsert/LWT/consistency riêng, không phải một MongoDB collection hay Redis Sorted Set được đổi tên. Một mô hình Cassandra tốt phải **hỗ trợ đúng câu truy vấn, giữ partition trong phạm vi vận hành và có thể giải thích vì sao đọc/ghi vẫn đúng khi hệ thống phân tán mở rộng**.

### Tài liệu tham khảo chính thức

- [Apache Cassandra — CQL Data Definition: Primary Key và Clustering Order](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html)
- [Apache Cassandra — CQL Data Manipulation: WHERE, ORDER BY, LIMIT, ALLOW FILTERING](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html)
- [Apache Cassandra — Data Modeling: Introduction](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Java Driver for Apache Cassandra 4.18 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Java Driver for Apache Cassandra 4.18 — Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Java Driver for Apache Cassandra 4.18 — Async Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
