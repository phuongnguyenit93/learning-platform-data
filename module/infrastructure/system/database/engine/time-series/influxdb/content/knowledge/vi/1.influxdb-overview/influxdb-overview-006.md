# Giới hạn khi dùng InfluxDB cho giao dịch nghiệp vụ và quan hệ dữ liệu phức tạp

> **Phạm vi bài học – Tổng quan InfluxDB:** InfluxDB là cơ sở dữ liệu tối ưu cho dữ liệu chuỗi thời gian như metrics, số đo cảm biến và sự kiện có mốc thời gian. Bài này xác định khi nào InfluxDB phù hợp, vì sao không nên dùng nó làm hệ thống ghi nhận giao dịch nghiệp vụ (system of record), và cách kết hợp InfluxDB với cơ sở dữ liệu quan hệ. Các điểm khác biệt giữa InfluxDB 1.x, 2.x và InfluxDB 3 Core được nêu rõ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mô hình **measurement/table, tags, fields, timestamp** và phân biệt dữ liệu quan sát theo thời gian với trạng thái nghiệp vụ cần tính toàn vẹn.
2. Nhận diện nhu cầu về **ACID, ràng buộc khóa chính/khóa ngoại, giao dịch nhiều bản ghi, cập nhật và truy vấn quan hệ** mà InfluxDB không được thiết kế để thay thế một RDBMS giao dịch.
3. Tránh ngộ nhận rằng **SQL `JOIN` trong InfluxDB 3** đồng nghĩa với toàn bộ tính năng của PostgreSQL/MySQL; xác định đúng khả năng của InfluxQL, Flux và SQL theo phiên bản.
4. Đề xuất kiến trúc dùng **OLTP làm nguồn sự thật** và InfluxDB làm kho telemetry/phân tích thời gian, gồm thu thập bằng Telegraf, retention, cảnh báo và kiểm soát lỗi đồng bộ.

## 2. InfluxDB giải quyết bài toán nào?

Hãy xem hệ thống bán hàng có hai nhóm dữ liệu:

- **Nghiệp vụ:** khách hàng C07 đặt đơn O1001, đơn gồm hai sản phẩm, kho giảm số lượng, thanh toán được đối soát. Các bước phải giữ nguyên bất biến kinh doanh; không được tự phát sinh hai đơn giống nhau do gửi lại yêu cầu.
- **Quan sát:** dịch vụ checkout xử lý 150 yêu cầu/phút, độ trễ p95 là 280 ms, CPU máy chủ là 72%, số lỗi thanh toán tăng lúc 10:05. Những mẫu này được ghi liên tục, thường hỏi theo khoảng thời gian, nhóm theo host/service và tổng hợp theo cửa sổ.

InfluxDB được xây dựng chủ yếu cho nhóm thứ hai. Với dòng dữ liệu đến dày đặc, truy vấn điển hình là “nhiệt độ trung bình trong 15 phút”, “tỷ lệ lỗi của từng dịch vụ trong giờ qua”, hoặc “máy nào vượt ngưỡng CPU”. Các câu hỏi này tự nhiên có điều kiện theo thời gian và phép tổng hợp.

Một điểm InfluxDB thường được biểu diễn bằng **line protocol**:

```text
# measurement,tag_key=tag_value field_key=field_value[,field_key=field_value] timestamp
device_metrics,site=hcm,device_id=s01 temperature_c=29.5,humidity_pct=67.0 1735689600000000000
```

| Thành phần | Vai trò | Ví dụ | Lưu ý thiết kế |
|---|---|---|---|
| Measurement (1.x/2.x), table (3 Core) | Nhóm các điểm cùng loại | `device_metrics` | Không đồng nghĩa với bảng quan hệ có khóa ngoại. |
| Tags | Thuộc tính để phân nhóm/lọc, lưu dưới dạng chuỗi | `site=hcm`, `device_id=s01` | Tránh đưa các giá trị thay đổi liên tục hoặc mã giao dịch vào tag một cách vô tội vạ; đánh giá cardinality theo phiên bản và tải thực tế. |
| Fields | Giá trị đo hoặc dữ liệu đi kèm | `temperature_c=29.5` | Fields không tạo ra quy tắc `CHECK`, `UNIQUE`, hay `FOREIGN KEY` như RDBMS. |
| Timestamp | Thời điểm của mẫu | `1735689600000000000` (nanosecond Unix) | Phải quản lý độ chính xác, múi giờ, đồng hồ lệch và dữ liệu đến muộn. |

**Series** trong mô hình 1.x/2.x gắn với measurement và tập tag; số lượng tổ hợp tag có thể gây vấn đề cardinality ở động cơ TSM. InfluxDB 3 có kiến trúc khác, hỗ trợ các mô hình tag cardinality cao hơn, nhưng lựa chọn tags vẫn ảnh hưởng kích thước dữ liệu, truy vấn và chi phí. Với InfluxDB 3 Core, khóa định danh điểm dựa trên **table + tập tag + time**; điều này phục vụ xác định điểm chuỗi thời gian chứ **không** thay cho khóa chính nghiệp vụ của đơn hàng.

### Câu hỏi định hướng chọn kho

- “CPU trung bình theo máy, mỗi 5 phút?” → InfluxDB.
- “Người dùng nào có quyền sở hữu đơn hàng này, và tổng tiền có bằng tổng dòng hàng?” → RDBMS giao dịch.
- “Số đơn thành công mỗi 5 phút, theo khu vực?” → tạo sự kiện/metrics từ nghiệp vụ, sau đó truy vấn InfluxDB.
- “Chuyển 200.000 đồng từ ví A sang ví B, hoặc không chuyển gì cả?” → kho hỗ trợ giao dịch và ràng buộc nghiệp vụ, **không dùng hai thao tác ghi telemetry để mô phỏng chuyển tiền**.

## 3. Vì sao InfluxDB không phù hợp để làm nguồn sự thật giao dịch?

### 3.1. Không có mô hình giao dịch nhiều bản ghi cho bất biến nghiệp vụ

Một đơn hàng có thể đồng thời yêu cầu:

- Tạo `orders` và các dòng `order_items`.
- Trừ tồn kho chỉ khi số lượng còn đủ.
- Ngăn tạo hai đơn với cùng khóa idempotency.
- Ghi sự kiện vào outbox trong **cùng một transaction** với thay đổi trạng thái.
- Nếu bất kỳ bước nào lỗi, hoàn tác cả chuỗi.

Trong RDBMS giao dịch, ứng dụng có thể dùng transaction để bảo đảm tính nguyên tử và kiểm tra kết quả:

```sql
-- Ví dụ minh họa trong PostgreSQL, KHÔNG chạy trên InfluxDB.
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42' AND available >= 1;

-- Ứng dụng PHẢI kiểm tra UPDATE ảnh hưởng đúng 1 dòng.
-- Nếu bằng 0, ROLLBACK và trả kết quả hết hàng.

INSERT INTO orders (order_id, customer_id, status)
VALUES ('O1001', 'C07', 'RESERVED');

INSERT INTO outbox (event_id, event_type, aggregate_id)
VALUES ('E1001', 'OrderReserved', 'O1001');

COMMIT;
```

Ở đây, `orders.order_id` nên có `PRIMARY KEY`, `customer_id` có thể tham chiếu `customers` bằng `FOREIGN KEY`, và `event_id` là duy nhất. Nếu `INSERT` thất bại do trùng khóa, transaction có thể rollback cả cập nhật tồn kho. Đây là các bảo đảm nghiệp vụ cần thiết, không phải đặc điểm của một điểm dữ liệu chuỗi thời gian.

Trong InfluxDB, bạn có thể ghi một điểm “đã đặt hàng” hoặc “kho còn 9”, nhưng không có cơ chế transaction OLTP tương đương để kiểm tra và cam kết nguyên tử *đơn hàng + tồn kho + thanh toán + outbox*. Nếu các lần ghi xảy ra ở hai thời điểm, một lần có thể thành công và lần kia lỗi, tạo ra dữ liệu không đồng bộ. **Điểm quan sát chỉ phản ánh trạng thái mà hệ thống nguồn đã xác nhận.**

> Lưu ý: Trong hệ phân tán, ngay cả RDBMS cũng không tự tạo ra transaction nguyên tử giữa database và cổng thanh toán bên ngoài. Thường phải dùng state machine, idempotency, outbox/inbox và nghiệp vụ bù trừ (saga) khi phù hợp.

### 3.2. “Ghi trùng điểm” không tương đương UPDATE/UPSERT nghiệp vụ

Một điểm có cùng measurement (hoặc table), cùng tập tags và cùng timestamp được xem là trùng danh tính điểm. Cách xử lý khác nhau theo động cơ:

**InfluxDB 1.x/2.x (TSM):** ghi trùng sẽ hợp nhất tập fields; nếu trùng cả tên field, giá trị trong điểm mới thay thế giá trị cũ. Ví dụ:

```text
# Lần ghi 1
order_state,order_id=O1001 status="CREATED",amount=100i 1735689600000000000

# Lần ghi 2: cùng measurement + tag set + timestamp
order_state,order_id=O1001 status="PAID" 1735689600000000000

# Dữ liệu truy vấn tương ứng có thể chứa:
# status="PAID", amount=100i
```

Đó là quy tắc xử lý điểm trùng, **không** phải transaction có kiểm tra “chỉ chuyển CREATED → PAID nếu đã xác minh thanh toán”. Việc thêm `order_id` vào tag cũng không tạo ràng buộc khóa ngoại.

**InfluxDB 3 Core:** dù vẫn nhận diện điểm trùng theo table + tags + timestamp và hợp nhất field sets, **nếu cùng một field bị ghi nhiều giá trị, không có bảo đảm bản ghi sau cùng sẽ thắng**; kết quả có thể phụ thuộc thời điểm flush, compaction và cách dữ liệu được ghi. Vì thế không dùng kỹ thuật “ghi lại cùng timestamp” để mô phỏng cập nhật trạng thái đơn hàng.

Khi cần lưu lịch sử trạng thái ở InfluxDB để giám sát, hãy ghi sự kiện mới với timestamp riêng và một event identifier phù hợp; việc **xác định trạng thái kinh doanh cuối cùng** vẫn do hệ thống nguồn chịu trách nhiệm. Đồng hồ hoặc timestamp khác nhau không bảo đảm độc lập khả năng chống sự kiện lặp ở tầng nghiệp vụ.

### 3.3. Khóa ngoại, tính duy nhất và quan hệ nhiều-nhiều không được thực thi như RDBMS

Dữ liệu ứng dụng thường có các quan hệ:

```mermaid
erDiagram
  CUSTOMERS ||--o{ ORDERS : places
  ORDERS ||--|{ ORDER_ITEMS : contains
  PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
  ORDERS ||--o{ PAYMENTS : has
```

Trong một cơ sở dữ liệu quan hệ, có thể yêu cầu mỗi `order_item.order_id` phải tồn tại trong `orders`, mỗi `product_id` phải có sản phẩm hợp lệ, và một khóa đơn hàng không được trùng. InfluxDB không cung cấp cùng tập ràng buộc quan hệ/giao dịch này cho dữ liệu điểm như một OLTP RDBMS.

Nếu đưa cả khách hàng, sản phẩm, khuyến mãi và đơn hàng vào nhiều measurements rồi ghép chúng ở tầng query, ứng dụng phải tự giải quyết:

1. **Tính đúng đắn tham chiếu:** bản ghi con không có cha; mã sản phẩm bị xóa/đổi.
2. **Bất biến xuyên nhiều bản ghi:** tổng tiền dòng hàng phải bằng tổng tiền đơn.
3. **Cạnh tranh đồng thời:** hai yêu cầu cùng mua món cuối cùng.
4. **Trạng thái thay đổi:** sửa địa chỉ, hoàn tiền, hủy đơn, đồng bộ với sự kiện đến muộn.
5. **Truy vấn quan hệ mở rộng:** tìm khách hàng, nhóm sản phẩm và chiến dịch tác động đến đơn, với nhiều điều kiện và nhiều bảng.

InfluxDB đặc biệt không phù hợp khi bộ dữ liệu phần lớn là **current state có nhiều lần UPDATE**, cần tìm theo khóa nghiệp vụ bất kỳ, phải duy trì rất nhiều mối quan hệ và hiếm khi lọc theo thời gian.

### 3.4. Retention tự động có thể xung đột yêu cầu lưu chứng từ

Hệ thống metrics thường chỉ cần dữ liệu thô trong 7–30 ngày; sau đó có thể tổng hợp theo giờ hoặc xóa để tiết kiệm chi phí. Ngược lại, phiếu xuất kho, chứng từ thanh toán hay sổ cái có thể phải lưu nhiều năm theo quy trình và quy định áp dụng.

- **InfluxDB 1.x:** retention policy theo database.
- **InfluxDB 2.x OSS:** retention gắn với bucket.
- **InfluxDB 3 Core:** retention gắn với database và tính tuổi dựa trên **timestamp của điểm**; dữ liệu hết hạn sẽ bị loại khỏi truy vấn, còn việc dọn storage có thể diễn ra sau. InfluxDB 3 Enterprise có thêm khả năng retention theo table.

Như vậy, một bản ghi giao dịch được “nhét” vào dòng dữ liệu quan sát có thể biến mất khỏi truy vấn khi chính sách retention hết hạn. Lưu trữ bắt buộc và khả năng tái lập giao dịch phải nằm ở hệ thống có vòng đời dữ liệu, backup, phân quyền và kiểm toán phù hợp.

### 3.5. Telemetry không đồng nghĩa nhật ký kiểm toán tài chính

Một điểm `payment_attempts,status=failed count=1i ...` rất hữu ích để phát hiện lỗi thanh toán. Nó không thay thế bản ghi thanh toán có:

- `payment_id` duy nhất và khả năng chống ghi hai lần;
- số tiền, tiền tệ, tỷ giá và quy tắc làm tròn rõ ràng;
- trạng thái xác nhận từ nhà cung cấp;
- liên kết đến đơn hàng/hoàn tiền/đối soát;
- lịch sử thay đổi với quyền ghi và kiểm toán.

InfluxDB có thể giữ **bản sao sự kiện để phân tích hoặc alert**, nhưng việc có một điểm telemetry không chứng minh rằng giao dịch đã hoàn tất.

## 4. Phải phân biệt các thế hệ InfluxDB khi bàn về JOIN

Không thể nói chung “InfluxDB không hỗ trợ JOIN” cho mọi phiên bản. Khả năng truy vấn đã thay đổi đáng kể:

| Phiên bản / họ sản phẩm | Mô hình lưu trữ và ngôn ngữ thường dùng | Kết hợp dữ liệu | Kết luận với bài toán nghiệp vụ |
|---|---|---|---|
| **InfluxDB 1.x OSS (TSM)** | Database + retention policy + measurement; chủ yếu **InfluxQL** | InfluxQL **không có JOIN** giữa measurements. Một số bản triển khai hỗ trợ Flux riêng nhưng không nên giả định mặc định. | Không phù hợp làm OLTP; nhu cầu JOIN thường phải xử lý ở ứng dụng/kho khác. |
| **InfluxDB 2.x OSS (TSM)** | Organization + bucket + measurement; chủ yếu **Flux** | Flux hỗ trợ `join()`, `join.time()`, `pivot()`, `union()`; có thể phức tạp và tốn chi phí khi ghép nhiều luồng. Một số API InfluxQL phụ thuộc thiết lập tương thích. | Có JOIN/phép biến đổi nhưng không có ràng buộc và transaction OLTP cho đơn hàng. |
| **InfluxDB 3 Core (IOx/Parquet)** | Database + table, các cột time/tag/field; **SQL** hoặc **InfluxQL** | SQL hỗ trợ `INNER`/`LEFT`/`RIGHT`/`FULL JOIN`, `UNION` và các khả năng phân tích khác; InfluxQL vẫn không có JOIN. Flux **không phải** ngôn ngữ truy vấn của Core. | JOIN phục vụ đọc/phân tích chuỗi thời gian, không biến hệ thống thành OLTP RDBMS. |

**Lưu ý tương thích:** “InfluxDB 3” gồm các dòng Core, Enterprise và dịch vụ cloud với tính năng/quy trình quản trị khác nhau. Trước khi áp dụng cú pháp hoặc phương án migration, kiểm tra đúng sản phẩm, phiên bản và API đang chạy.

### 4.1. Truy vấn phù hợp với InfluxQL 1.x: tổng hợp theo khoảng thời gian

```sql
-- InfluxQL trên InfluxDB 1.x; giả định measurement env có
-- tag site, device_id và field temperature_c.
SELECT MEAN("temperature_c")
FROM "env"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m), "device_id" fill(none)
```

Đây là truy vấn thế mạnh của InfluxDB: chọn cửa sổ thời gian, lọc theo tag và tính trung bình. Việc muốn `JOIN customers` với `orders` và kiểm tra khóa ngoại **không thể thực hiện bằng InfluxQL 1.x** như trong SQL quan hệ.

### 4.2. Truy vấn Flux 2.x: ghép các field cùng mốc thời gian

```flux
// Flux trên InfluxDB 2.x OSS; bucket sensors đã có
// measurement env, tag device_id, fields temperature_c, humidity_pct.
from(bucket: "sensors")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "env")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "humidity_pct"
    )
    |> pivot(
        rowKey: ["_time", "device_id"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Trong Flux, dữ liệu thường trả về theo nhiều bảng/luồng và các field có thể ở các hàng riêng; `pivot()` tạo hàng chứa nhiều field cho cùng timestamp và device. Khi cần ghép **hai nguồn khác nhau**, Flux có `join.time()`/`join()`, nhưng phải quản lý group keys, khóa ghép, độ lệch timestamp và kích thước kết quả. Nếu cùng measurement và field cùng thời điểm, `pivot()` thường trực tiếp hơn một phép join.

Ngay cả khi ghép được, kết quả query không thể tự động áp `FOREIGN KEY` hay rollback một chuỗi ghi lỗi.

### 4.3. SQL JOIN trong InfluxDB 3 Core: có thật, nhưng là JOIN truy vấn

Giả sử ở InfluxDB 3 Core có hai tables `device_metrics` và `device_alerts`, mỗi table chứa `device_id` là tag và `time` là timestamp. Cặp điểm có cùng `device_id` và **chính xác cùng `time`** có thể ghép:

```sql
-- SQL trên InfluxDB 3 Core, KHÔNG phải InfluxQL 1.x.
SELECT m.time, m.device_id, m.temperature_c, a.level
FROM device_metrics AS m
INNER JOIN device_alerts AS a
    ON m.device_id = a.device_id AND m.time = a.time
WHERE m.time >= now() - INTERVAL '24 hours'
ORDER BY m.time DESC
```

Cú pháp JOIN này được hỗ trợ trong InfluxDB 3 Core. Tuy nhiên, nếu alert được ghi lúc 10:05:01 còn metric lúc 10:05:00, **JOIN bằng `time` chính xác sẽ không ghép được**. Ghép theo `device_id` đơn lẻ có thể nhân số hàng khi mỗi bên chứa hàng nghìn điểm của một thiết bị. Trong thực tế phải thiết kế quy tắc tương quan thời gian (window, bucket, giới hạn khoảng cách, hoặc xử lý trước ở ứng dụng).

Đặc biệt:

- **JOIN đọc được dữ liệu không đồng nghĩa có `FOREIGN KEY`**; nguồn có thể chứa alert với device ID không tồn tại ở bảng khác.
- **SQL query trong InfluxDB 3 Core là công cụ truy vấn dữ liệu chuỗi thời gian**, không phải cam kết rằng có toàn bộ SQL DML, transaction `BEGIN/COMMIT`, khóa hàng hay quy tắc cập nhật như PostgreSQL.
- Tính đúng đắn quan hệ phải do cơ sở dữ liệu nguồn hoặc tầng xử lý dữ liệu bảo đảm.

## 5. Thí dụ sai và cách thiết kế đúng

### Tình huống A – Dùng InfluxDB làm bảng `orders`

**Thiết kế không phù hợp:** mỗi đơn là một series có tag `order_id`; cập nhật `status` qua lần ghi tiếp theo; truy vấn trạng thái đơn bằng lấy điểm mới nhất.

Rủi ro:

1. Không có unique constraint nghiệp vụ chống tạo hai đơn logic cùng idempotency key.
2. Không bảo đảm chuyển trạng thái hợp lệ theo quy tắc (chẳng hạn `CANCELLED` không được sang `PAID` nếu chưa qua quy trình bù trừ).
3. Trạng thái có thể bị ảnh hưởng bởi sự kiện đến muộn, ghi trùng, clock skew; InfluxDB 3 Core không cho phép giả định overwrite trùng điểm là “last write wins”.
4. Không khóa đồng thời tồn kho và dòng hàng trong một giao dịch nguyên tử.
5. `order_id` làm tag cho từng giao dịch có thể tạo số lượng tổ hợp tag lớn; hệ quả chi phí khác nhau theo động cơ.

**Thiết kế phù hợp:** lưu `orders`, `order_items`, `inventory`, `payments` trong RDBMS giao dịch. Khi đơn chuyển trạng thái hợp lệ, phát một sự kiện đã commit để tạo telemetry về lượng đơn, thời gian xử lý, tỷ lệ lỗi:

```text
# Metrics sau khi hệ thống nguồn xác nhận đơn đã được xử lý.
checkout_requests,service=checkout,result=success duration_ms=241.0 1735689600000000000
checkout_requests,service=checkout,result=error duration_ms=802.0 1735689605000000000
```

Đây là các **quan sát về quá trình xử lý**. Không dùng tổng số điểm trong metric làm sổ cái doanh thu trừ khi pipeline đã có cơ chế chuẩn hóa, khử trùng lặp và đối soát được thiết kế riêng.

### Tình huống B – Muốn phân tích “đơn chậm và CPU tăng”

Có thể lấy thời gian xử lý đơn (được phát dưới dạng telemetry) và metrics CPU cùng khoảng thời gian, rồi tổng hợp theo từng phút. Với bài toán phân tích này, InfluxDB là lựa chọn hợp lý. Nếu cần đối chiếu “khách hàng nào mua nhóm sản phẩm nào trong chiến dịch nào” với nhiều bảng chiều (dimensions), thường nên truy vấn kho OLTP/warehouse hoặc đưa dữ liệu đã chuẩn hóa đến hệ phân tích phù hợp.

**Mấu chốt:** hãy xem JOIN analytics ở InfluxDB 3 như khả năng bổ sung cho phân tích telemetry, không phải lý do chuyển toàn bộ mô hình customer–order–product sang InfluxDB.

### Tình huống C – Tính tồn kho từ điểm cảm biến hoặc sự kiện

Một dòng `inventory_delta` (+5, −2, −1) trông giống lịch sử cập nhật. Nhưng nếu sự kiện được gửi hai lần hoặc đến lệch thứ tự, phép cộng sẽ cho số tồn sai. Dù dữ liệu chuỗi thời gian có thể lưu lại lịch sử, muốn bảo đảm “không bán âm kho” vẫn cần cơ chế concurrency control/idempotency từ hệ thống giao dịch. Nếu cần báo cáo biến động tồn kho theo giờ, hãy **xuất các thay đổi đã commit** sang kho phân tích theo thời gian.

## 6. Kiến trúc kết hợp: OLTP làm nguồn sự thật, InfluxDB làm tầng quan sát

```mermaid
flowchart LR
    A["Ứng dụng / API"] --> B["OLTP: orders, payments, inventory"]
    B --> C["Transactional outbox / CDC"]
    C --> D["Broker hoặc worker xử lý"]
    D --> E["Chuẩn hóa và khử trùng lặp sự kiện"]
    E --> F["InfluxDB: metrics / events theo thời gian"]
    G["Hệ điều hành, thiết bị, ứng dụng"] --> H["Telegraf / collector"]
    H --> F
    F --> I["Dashboard / cảnh báo / phân tích"]
    B --> J["Tra cứu giao dịch / đối soát / kiểm toán"]
```

**Luồng ghi nghiệp vụ:**

1. API kiểm tra xác thực, quyền, đầu vào và idempotency key.
2. Transaction trong OLTP cập nhật dữ liệu nghiệp vụ và ghi outbox cùng một lần commit.
3. Worker/CDC đọc outbox, xuất dữ liệu phân tích đã chuẩn hóa. Broker hoặc worker có thể giao sự kiện hơn một lần; consumer xử lý idempotency phù hợp.
4. InfluxDB nhận metrics/sự kiện theo timestamp. Dashboard và cảnh báo truy vấn điểm thời gian; tra cứu giao dịch gốc vẫn từ OLTP.

Vì ghi sang hai kho có độ trễ, **không nên chờ dashboard InfluxDB phản ánh đồng bộ tức thời transaction vừa commit**. Cần đo `event_lag_seconds`, số sự kiện pending/retry/dead-letter, và có cơ chế replay/backfill. Khi mục tiêu là số liệu tài chính chuẩn, nên đối soát với nguồn sự thật thay vì coi một bảng telemetry là chính xác tuyệt đối.

**Luồng thu thập telemetry:** dùng Telegraf hoặc agent phù hợp thu metrics hệ điều hành, Prometheus, MQTT/sensor…; lưu InfluxDB rồi biểu diễn bằng dashboard và rule cảnh báo. Telegraf hữu ích để gom số đo, nhưng không thay thế lớp kiểm tra nghiệp vụ.

### 6.1. Ví dụ cấu hình Telegraf theo phiên bản

**InfluxDB 2.x OSS – output `influxdb_v2`:**

```toml
# Ví dụ telegraf.conf: chỉ chọn output cho đích triển khai.
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "example-org"
  bucket = "observability"
```

**InfluxDB 3 Core – output `influxdb_v3` (Telegraf 1.38+):**

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "observability"
```

Dùng biến môi trường/secret store để cấp token; cấu hình trên là hai ví dụ **cho hai đích khác nhau**, không gộp cả hai output nếu không chủ đích gửi sang hai nơi. Đối với Telegraf cũ, InfluxDB 3 Core còn hỗ trợ các API tương thích v1/v2, nhưng endpoint và các trường cấu hình khác với output v3 native. Đo cả độ trễ lấy mẫu, lỗi ghi và backlog để phát hiện mất telemetry.

### 6.2. Giữ dữ liệu theo nhu cầu, không theo thói quen

Ví dụ quyết định retention:

| Loại dữ liệu | Nơi lưu gốc | Chiến lược hợp lý |
|---|---|---|
| CPU/ram/network mỗi 10 giây | InfluxDB | Giữ thô 7–30 ngày tùy mục tiêu; có thể lưu bản tổng hợp lâu hơn. |
| Nhiệt độ máy móc, điểm cảm biến | InfluxDB hoặc kho chuyên dụng có yêu cầu phù hợp | Xác định thời gian lưu, chất lượng dữ liệu, late arrival và độ chính xác timestamp. |
| Lượng yêu cầu, tỉ lệ lỗi, độ trễ API | InfluxDB | Dashboard theo cửa sổ thời gian và alert theo ngưỡng/sự thay đổi. |
| Đơn hàng, thanh toán, xuất nhập kho, sổ cái | OLTP và hệ lưu chứng từ/kiểm toán theo quy định | Retention và backup theo nhu cầu nghiệp vụ và pháp lý; phát metrics/sự kiện phụ sang InfluxDB. |

**Cảnh báo:** “p95 latency vượt 500 ms trong 5 phút” là tín hiệu vận hành cần phản hồi. “Tài khoản được phép rút tiền” hay “đơn hàng đã thanh toán” là **quyết định nghiệp vụ** cần kiểm tra nguồn sự thật; đừng dùng trạng thái alert để ra quyết định đó.

## 7. Giới hạn vận hành và các ngộ nhận thường gặp

| Ngộ nhận | Thực tế cần áp dụng |
|---|---|
| “InfluxDB có SQL nên giống PostgreSQL.” | SQL của InfluxDB 3 Core có thể JOIN và tổng hợp, nhưng không cung cấp mô hình ràng buộc/giao dịch OLTP tương đương. |
| “InfluxDB không bao giờ JOIN được.” | InfluxQL 1.x không JOIN; Flux 2.x có các phép join; SQL 3 Core hỗ trợ JOIN. Phải nêu phiên bản/ngôn ngữ. |
| “Ghi lại đúng timestamp là UPDATE an toàn.” | 1.x/2.x có quy tắc hợp nhất field và giá trị mới khi trùng field; InfluxDB 3 Core không bảo đảm thứ tự thắng khi trùng. Không dựa vào cách này để cập nhật trạng thái giao dịch. |
| “Có tag `customer_id` nghĩa là đã có khóa ngoại.” | Tag chỉ là nhãn dữ liệu, không ràng buộc tham chiếu đến khách hàng. |
| “Lưu mọi thứ thành tag cho nhanh.” | Cardinality, kích thước dữ liệu và hiệu quả truy vấn phụ thuộc hệ lưu trữ và mẫu truy vấn; cần thiết kế và thử tải. |
| “Dùng retention sẽ bảo toàn chứng từ.” | Retention tự động loại dữ liệu cũ theo timestamp; không phù hợp nếu chứng từ phải giữ đến khi nghiệp vụ cho phép xóa. |
| “Điểm đã xuất hiện trong dashboard nghĩa là đã đối soát.” | Pipeline có độ trễ, retry, điểm trùng và khả năng thiếu dữ liệu; cần reconciliation với OLTP. |

**Gợi ý vận hành khi dùng InfluxDB đúng mục đích:**

- Quy định schema cho measurement/table, tên field, đơn vị (`ms`, `°C`, `bytes`) và tags nhất quán; dùng UTC và ghi rõ precision khi cần.
- Lọc theo **khoảng thời gian hữu hạn** để giảm lượng dữ liệu quét; đo tốc độ truy vấn, bộ nhớ và độ trễ dashboard trên dữ liệu thực.
- Đánh giá cardinality và số lượng points trước khi đưa `request_id`/`order_id` vào tag. Phiên bản 1.x/2.x TSM nhạy với series cardinality cao; InfluxDB 3 có đặc tính khác nhưng không miễn phí.
- Giám sát lỗi ghi, retry, drop, clock skew, sự kiện đến muộn và lịch retention; có kịch bản backfill sau sự cố.
- Với bảng quan hệ nhiều-nhiều, dữ liệu cần thay đổi thường xuyên hoặc yêu cầu truy vấn theo khóa nghiệp vụ, chọn hệ lưu trữ phù hợp với bất biến và tần suất cập nhật.

## 8. Thực hành ra quyết định

### Bài tập 1 – Phân loại dữ liệu

Xếp dữ liệu sau vào **OLTP**, **InfluxDB**, hoặc **cả hai với vai trò khác nhau**:

| Dữ liệu | Đáp án gợi ý | Vì sao? |
|---|---|---|
| Số dư tài khoản sau chuyển tiền | **OLTP** | Cần giao dịch nguyên tử, chống cập nhật cạnh tranh và đối soát. |
| CPU trung bình theo host mỗi phút | **InfluxDB** | Dòng metrics theo thời gian, tổng hợp theo cửa sổ. |
| Mỗi lần checkout thất bại và độ trễ | **Cả hai, nếu có nghiệp vụ liên quan** | OLTP giữ kết quả giao dịch nếu cần; InfluxDB giữ sự kiện/metrics để phân tích và cảnh báo. |
| Dòng `order_items` tham chiếu `products` | **OLTP** | Cần khóa ngoại, giá tại thời điểm mua, quy tắc nhất quán. |
| Nhiệt độ cảm biến tại mỗi 10 giây | **InfluxDB** | Ghi liên tục, truy vấn theo thời gian và thiết bị. |

### Bài tập 2 – Phân biệt năng lực JOIN

Yêu cầu: ghép dữ liệu `device_metrics` và `device_alerts` theo thiết bị và timestamp.

- Nếu đang dùng **InfluxQL trên InfluxDB 1.x**, không viết được `JOIN` SQL giữa hai measurements.
- Nếu dùng **Flux trên InfluxDB 2.x**, có thể dùng `join.time()` khi dữ liệu và group keys tương thích; cân nhắc `pivot()` nếu chỉ ghép các fields cùng measurement.
- Nếu dùng **SQL trên InfluxDB 3 Core**, dùng `JOIN ... ON ...` như mục 4.3; phải quyết định cách xử lý timestamp không trùng và quy mô kết quả.

**Câu hỏi kiểm tra:** JOIN được như trên có chứng minh `device_id` tham chiếu một dòng thiết bị hợp lệ không? **Không.** Đó là kết hợp kết quả truy vấn, không phải ràng buộc tham chiếu khi ghi.

### Bài tập 3 – Thiết kế pipeline chống mất/nhân đôi sự kiện

Một đơn được commit lúc 10:00:00. Worker xuất telemetry lỗi mạng, retry và ghi trùng sự kiện lúc 10:00:15. Đề xuất các bước:

1. **Trong OLTP:** khóa idempotency cho request, transaction ghi đơn và outbox.
2. **Trong consumer:** dùng event ID để khử trùng lặp khi tạo **chỉ số đếm chính xác** hoặc tính doanh thu, có trạng thái đã xử lý và retry an toàn; không mặc nhiên tin vào xử lý điểm trùng ở InfluxDB.
3. **Trong InfluxDB:** lưu metrics/sự kiện phục vụ xu hướng, có timestamp thực tế và thời gian nhận nếu cần đo lag; tránh dùng cùng timestamp để “ghi đè trạng thái”.
4. **Trong vận hành:** đo backlog, cảnh báo khi lag vượt ngưỡng, định kỳ đối soát số liệu đã xử lý với đơn đã commit.

## 9. Kết luận và tiêu chí chọn nhanh

**Chọn InfluxDB** khi cấu trúc dữ liệu xoay quanh **thời gian**, dòng ghi nhiều, nhu cầu chủ yếu là lọc theo tag, tổng hợp theo cửa sổ, giám sát, cảnh báo và phân tích biến thiên. **Chọn RDBMS giao dịch** khi yêu cầu quan trọng là **ACID, tính duy nhất, khóa ngoại, cập nhật đồng thời, ràng buộc dữ liệu và nhiều quan hệ nghiệp vụ**. Trong kiến trúc thực tế, hai loại kho thường cùng xuất hiện: **OLTP chịu trách nhiệm “điều gì thực sự đã xảy ra về mặt nghiệp vụ”; InfluxDB giúp trả lời “hệ thống đã vận hành như thế nào theo thời gian”.**

Khi đọc ví dụ trên internet, luôn kiểm tra sản phẩm InfluxDB và query language: **InfluxQL 1.x ≠ Flux 2.x ≠ SQL 3 Core**. Đặc biệt, SQL JOIN trong 3 Core là tính năng phân tích có giá trị nhưng không xóa bỏ ranh giới giữa TSDB và RDBMS giao dịch.

## Tài liệu tham khảo chính thức

- InfluxData, *InfluxDB 1.x – Flux vs InfluxQL* (phần JOIN): https://docs.influxdata.com/influxdb/v1/flux/flux-vs-influxql/
- InfluxData, *InfluxDB 2.x – Join data with Flux*: https://docs.influxdata.com/influxdb/v2/query-data/flux/join/
- InfluxData, *InfluxDB 2.x – Handle duplicate points*: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/
- InfluxData, *InfluxDB 3 Core – Data model*: https://docs.influxdata.com/influxdb3/core/get-started/
- InfluxData, *InfluxDB 3 Core – SQL JOIN*: https://docs.influxdata.com/influxdb3/core/reference/sql/join/
- InfluxData, *InfluxDB 3 Core – Line protocol and duplicate points*: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
- InfluxData, *InfluxDB 3 Core – Data retention*: https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/
- InfluxData, *InfluxDB 3 Core – Configure Telegraf*: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
