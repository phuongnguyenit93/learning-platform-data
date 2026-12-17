# Quản lý schema, phiên bản, chất lượng và mức độ tin cậy

Trong hệ thống dữ liệu, một bảng có thể vẫn tồn tại và pipeline vẫn chạy thành công nhưng kết quả phân tích đã sai: cột tiền tệ bị hiểu nhầm, trường bắt buộc bỗng có giá trị `NULL`, sự kiện đến muộn làm báo cáo thiếu số liệu, hoặc một thay đổi tên cột khiến hàng loạt mô hình dbt ngừng chạy. **Quản lý schema, phiên bản, chất lượng và mức độ tin cậy** giúp phát hiện và kiểm soát các rủi ro này trong suốt vòng đời dữ liệu.

Bài học thuộc chương **Metadata và catalog** của module **DATA_ENGINEERING**. Các nguyên tắc được áp dụng cho kho dữ liệu và kiến trúc lakehouse, pipeline thu thập theo lô hoặc thời gian thực, tác vụ biến đổi bằng dbt/Spark và hoạt động DataOps: xác nhận hợp đồng dữ liệu, kiểm thử, ghi nhận nguồn gốc, theo dõi vận hành và cung cấp trạng thái đáng tin cậy cho người sử dụng dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt schema vật lý, schema logic, *data contract*, schema registry và data catalog.
2. Phân tích tác động của thay đổi schema; chọn chính sách tương thích và quy trình triển khai phiên bản an toàn.
3. Thiết kế các quy tắc chất lượng dữ liệu có ngưỡng, phạm vi, cách đo và cách xử lý khi vi phạm.
4. Liên kết metadata, lineage, kiểm thử và chỉ số vận hành để diễn đạt mức độ tin cậy của một dataset.
5. Xử lý tình huống thay đổi schema hoặc suy giảm chất lượng trong pipeline batch/streaming.

## 2. Schema là gì và phải quản lý những gì?

**Schema** mô tả cấu trúc và ràng buộc của dữ liệu. Tuy nhiên, chỉ biết một cột có kiểu `STRING` hay `DECIMAL` là chưa đủ để sử dụng dữ liệu đúng.

| Lớp đặc tả | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Schema vật lý | Dữ liệu lưu dưới kiểu nào, có cho phép `NULL` không, phân vùng theo cột nào? | `amount DECIMAL(18,2) NOT NULL`; phân vùng theo `event_date` |
| Schema logic | Trường biểu diễn khái niệm nghiệp vụ gì? | `amount` là tổng tiền đơn hàng trước giảm giá, không phải doanh thu thực nhận |
| Ràng buộc dữ liệu | Giá trị hợp lệ và quan hệ giữa các trường là gì? | `order_id` duy nhất; `amount >= 0`; `currency` thuộc danh mục cho phép |
| Giao diện trao đổi | Producer gửi dữ liệu theo định dạng và phiên bản nào? | Sự kiện `orders.created` phiên bản 2, mã hóa Avro/JSON |
| Cam kết vận hành | Dữ liệu cập nhật khi nào, ai chịu trách nhiệm? | Dataset phải được xuất bản trước 08:00 hằng ngày; nhóm Orders là owner |

Ví dụ, một pipeline đơn hàng có schema đích như sau:

| Trường | Kiểu logic | Bắt buộc | Ý nghĩa và quy tắc |
|---|---|---|---|
| `order_id` | String | Có | Định danh ổn định, không rỗng, duy nhất theo đơn hàng |
| `customer_id` | String | Có | Mã khách hàng; phải tham chiếu khách hàng hợp lệ theo chính sách nghiệp vụ |
| `event_time` | Timestamp UTC | Có | Thời điểm sự kiện phát sinh tại nguồn |
| `amount` | Decimal(18,2) | Có | Số tiền không âm; phải biết đồng tiền trước khi cộng gộp |
| `currency` | String | Theo phiên bản | Mã đồng tiền, ví dụ `VND`, `USD` |
| `order_status` | String | Có | Một trong các trạng thái đã công bố |
| `ingested_at` | Timestamp UTC | Có | Thời điểm hệ thống thu thập ghi nhận bản ghi |

Hai cột thời gian có vai trò khác nhau: `event_time` phản ánh thời điểm phát sinh dữ liệu, còn `ingested_at` phản ánh thời điểm hệ thống tiếp nhận. Việc pipeline vừa nạp thêm bản ghi **không bảo đảm** nguồn đã gửi đủ các sự kiện mới nhất.

### 2.1. Phân biệt bốn thành phần thường bị nhầm lẫn

- **Schema**: cấu trúc và quy tắc của một dữ liệu tại thời điểm cụ thể.
- **Data contract (hợp đồng dữ liệu)**: thỏa thuận giữa producer và consumer về schema, ý nghĩa, chất lượng, tần suất, trách nhiệm và cách thông báo thay đổi.
- **Schema registry**: nơi đăng ký các phiên bản schema cho thông điệp hoặc dataset; có thể kiểm tra tính tương thích khi đăng ký phiên bản mới. Ví dụ thường gặp là registry cho sự kiện Kafka dùng Avro/Protobuf/JSON Schema.
- **Data catalog**: nơi tìm kiếm, hiểu và quản trị tài sản dữ liệu, kết nối metadata kỹ thuật với mô tả nghiệp vụ, owner, phân loại bảo mật, lineage, chất lượng và chứng nhận.

Registry trả lời “phiên bản schema nào được phép công bố?”. Catalog trả lời “dataset này là gì, ai sở hữu, đến từ đâu, có nên dùng cho mục đích này không?”. Hai hệ thống bổ sung cho nhau; catalog không tự động bảo đảm rằng từng bản ghi hợp lệ.

## 3. Quản lý phiên bản và tương thích schema

Schema thay đổi khi sản phẩm bổ sung trường, sửa quy tắc nghiệp vụ, thay kiểu dữ liệu hoặc tách một thực thể. Mỗi thay đổi cần được đánh giá theo **producer**, **consumer**, dữ liệu lịch sử và cách hệ thống đọc/ghi dữ liệu; không thể kết luận an toàn chỉ từ việc câu lệnh `ALTER TABLE` chạy thành công.

### 3.1. Các mức tương thích

Giả sử “schema cũ” là v1, “schema mới” là v2:

| Chính sách | Điều kiện cần bảo đảm | Ý nghĩa triển khai |
|---|---|---|
| **Backward compatible** | Reader theo v2 đọc được dữ liệu đã ghi theo v1 | Có thể nâng cấp consumer trước rồi mới đổi producer |
| **Forward compatible** | Reader theo v1 đọc được dữ liệu ghi theo v2 | Có thể đổi producer trước nếu các consumer cũ chấp nhận dữ liệu mới |
| **Full compatible** | Thỏa cả hai chiều | Linh hoạt hơn khi producer/consumer nâng cấp lệch thời điểm |
| **Breaking change** | Ít nhất một nhóm consumer/producer không còn đọc/ghi đúng | Cần migration, phiên bản giao diện mới hoặc giai đoạn hỗ trợ song song |

Đây là khái niệm về **khả năng đọc dữ liệu**, không phải bảo đảm tương thích về **ý nghĩa nghiệp vụ**. Một trường vẫn mang kiểu `DECIMAL` nhưng đổi từ “VND” sang “đơn vị tiền nhỏ nhất” là thay đổi phá vỡ hợp đồng nếu consumer không biết.

Mức tương thích thực tế còn phụ thuộc định dạng, luật của registry, default, alias, cài đặt reader và quy tắc riêng của công cụ lưu trữ. Ví dụ, thêm một trường tùy chọn thường dễ tương thích hơn thêm trường bắt buộc, nhưng một reader cũ có chính sách từ chối trường lạ vẫn có thể lỗi.

### 3.2. Đánh giá thay đổi thường gặp

| Thay đổi | Rủi ro chính | Cách xử lý nên cân nhắc |
|---|---|---|
| Thêm `currency` cho v2 | Dữ liệu v1 không có thông tin tiền tệ | Cho phép vắng mặt/`NULL` trong giai đoạn chuyển tiếp; không tự đoán tiền tệ |
| Đổi tên `amount` thành `gross_amount` | Consumer đang tham chiếu tên cũ | Công bố cột mới, duy trì alias/view cũ một thời gian và đo mức sử dụng |
| Đổi `STRING` sang `INTEGER` | Mã có số 0 đầu hoặc ký tự đặc biệt bị mất | Kiểm tra miền giá trị; thường cần cột mới và migration |
| `NULLABLE` thành `NOT NULL` | Bản ghi lịch sử vi phạm ràng buộc | Profiling, xử lý dữ liệu cũ, thêm kiểm thử trước khi siết schema |
| Xóa trường hoặc đổi ý nghĩa | Consumer có thể sai hoặc ngừng chạy | Tạo phiên bản hợp đồng mới, báo trước và chuyển consumer có kiểm soát |
| Đổi kiểu số rộng hơn | Có thể ảnh hưởng ép kiểu, làm tròn, phép tính | Thử nghiệm trên từng engine và cả consumer, không mặc định an toàn |

Trong lakehouse cần phân biệt **schema evolution** và **schema enforcement**. Evolution cho phép thực hiện các thay đổi đã chọn, chẳng hạn thêm cột; enforcement từ chối dữ liệu không tuân thủ cấu trúc mong đợi. Bật tùy chọn tự gộp schema cho mọi nguồn có thể tạo ra hàng loạt cột ngoài ý muốn do lỗi chính tả, nên phải có kiểm soát tại ranh giới thu thập.

### 3.3. Quy trình phát hành schema có kiểm soát

1. **Đề xuất thay đổi:** tạo bản nháp v2, nêu mục đích, khác biệt so với v1, owner và thời điểm mong muốn.
2. **Phân tích tác động:** truy vấn lineage, tìm job Spark/dbt, bảng downstream, dashboard, consumer sự kiện và các chính sách truy cập đang dùng trường thay đổi.
3. **Kiểm tra tương thích:** đối chiếu schema tại registry, dùng dữ liệu mẫu của cả v1/v2, kiểm tra các giả định nghiệp vụ ngoài kiểu dữ liệu.
4. **Mở rộng giao diện:** ưu tiên bổ sung trường mới và duy trì giao diện cũ trong giai đoạn chuyển tiếp; triển khai consumer đọc được cả hai khi cần.
5. **Chuyển dữ liệu và consumer:** backfill nếu có đủ dữ kiện nguồn; đối soát số hàng, tổng hợp và tính đúng đắn; theo dõi ai còn dùng phiên bản cũ.
6. **Thu hẹp giao diện:** chỉ ngừng hỗ trợ trường/phiên bản cũ sau khi có bằng chứng các consumer liên quan đã chuyển, kèm phương án quay lui.
7. **Ghi metadata:** lưu lịch sử phiên bản, trạng thái deprecated, ngày hiệu lực, thay đổi ngữ nghĩa, chủ sở hữu và liên kết đến các lần kiểm thử.

Tên phiên bản như `v1`, `v2` hoặc `1.2.0` là quy ước quản lý; **nhãn phiên bản tự nó không chứng minh tính tương thích**. Muốn bảo vệ consumer phải kiểm tra bằng schema thực tế và bài thử phù hợp.

## 4. Gắn phiên bản schema với metadata và catalog

Một catalog hữu ích cho người dùng dữ liệu cần nối thông tin mô tả với bằng chứng vận hành. Với dataset giả định `analytics.fct_orders`, hồ sơ tối thiểu có thể là:

| Nhóm metadata | Giá trị minh họa |
|---|---|
| Định danh | `analytics.fct_orders`, môi trường `production`, lớp Gold |
| Mô tả nghiệp vụ | Một hàng cho một đơn hàng; `amount` là tổng trước khuyến mãi |
| Owner và liên hệ | Nhóm Data Platform vận hành; nhóm Orders xác nhận ngữ nghĩa |
| Schema/contract | Phiên bản v2, ngày hiệu lực, tài liệu trường và ràng buộc |
| Lineage | `orders.created` → Bronze → Silver → `fct_orders` → dashboard |
| Phân loại dữ liệu | `customer_id` là định danh khách hàng; áp dụng chính sách truy cập phù hợp |
| Chất lượng | Các rule, lần chạy gần nhất, tỷ lệ lỗi, kết quả theo từng rule |
| Vận hành | Lần cập nhật mới nhất, thời hạn xuất bản, lịch sử sự cố và lần backfill |
| Mức chứng nhận | `Draft`, `Monitored`, `Certified` hoặc `Deprecated` theo chính sách tổ chức |

Trạng thái **Certified** nên được cấp theo tiêu chí có thể kiểm chứng, chẳng hạn có owner, hợp đồng còn hiệu lực, lineage đủ đến nguồn chính, kiểm thử bắt buộc đều đạt và SLO gần đây đáp ứng. Đây là **quy định nội bộ cần tự định nghĩa**, không phải một trạng thái được mọi catalog hiểu giống nhau. Tên chứng nhận cũng không thay thế việc hiển thị kết quả kiểm thử mới nhất.

Lưu ý metadata cần có **thời điểm quan sát** và **nguồn bằng chứng**. Một nhãn “Passed” từ tuần trước không đủ để nói rằng bản tải dữ liệu sáng nay đã đạt chuẩn.

```mermaid
flowchart LR
    A["Nguồn / Producer"] --> B["Ingestion: Batch hoặc Stream"]
    B --> C["Bronze / Raw"]
    C --> D["Silver: chuẩn hóa, kiểm thử"]
    D --> E["Gold: mô hình dbt / Data mart"]
    E --> F["Báo cáo / Consumer"]
    G["Schema registry / Data contract"] -. "quy tắc phiên bản" .-> B
    G -. "đặc tả dữ liệu" .-> D
    H["Data catalog: owner, metadata, lineage, chất lượng"] -. "ghi nhận trạng thái" .-> C
    H -. "ghi nhận trạng thái" .-> E
    E --> I["Chỉ số SLI / cảnh báo"]
    I --> H
```

**Lineage** cho biết luồng phụ thuộc, hỗ trợ phân tích “nếu `currency` thay đổi thì những bảng hay báo cáo nào bị ảnh hưởng?”. Với thay đổi phức tạp, lineage cấp bảng có thể chưa đủ; cần lineage cấp cột, logic chuyển đổi và thông tin consumer ngoài hệ thống phân tích.

## 5. Chất lượng dữ liệu: biến kỳ vọng thành phép đo

Chất lượng phải được định nghĩa bằng **quy tắc kiểm tra được**, phạm vi áp dụng, ngưỡng chấp nhận, lịch đo và hành động khi không đạt. Một dataset có schema đúng vẫn có thể chứa dữ liệu trùng, thiếu, cũ hoặc sai nghiệp vụ.

| Chiều chất lượng | Phép đo minh họa | Ví dụ điều kiện |
|---|---|---|
| **Completeness** – đầy đủ | `1 - số bản ghi thiếu order_id / tổng bản ghi` | Ít nhất 99,9% bản ghi có `order_id` |
| **Uniqueness** – duy nhất | Số `order_id` trùng trong phạm vi một bảng kỳ | Không có `order_id` trùng; kiểm tra `NULL` riêng |
| **Validity** – hợp lệ | Tỷ lệ dòng thỏa miền giá trị, kiểu và ràng buộc | `amount >= 0`; `order_status` thuộc tập được công bố |
| **Consistency** – nhất quán | Sai lệch giữa nguồn và đích theo khóa/kỳ | Tổng đơn và tổng tiền đối soát trong ngưỡng được duyệt |
| **Integrity** – toàn vẹn liên kết | Số khóa ngoại không tìm thấy bản ghi tham chiếu hợp lệ | `customer_id` gắn với khách hàng tương ứng |
| **Freshness** – độ mới | Độ trễ giữa thời điểm tham chiếu và mốc dữ liệu mới nhất | `now - max(event_time) <= 30 phút`, nếu nguồn có sự kiện đều |
| **Timeliness** – đúng hạn | Thời điểm dataset sẵn sàng so với lịch cam kết | Bảng Gold sẵn sàng trước 08:00 hằng ngày |

Các công thức trên là **ví dụ**, cần đặt mẫu số và phạm vi rõ ràng. Nếu không có dòng nào trong một lô, tỷ lệ completeness không có ý nghĩa; đó phải là trường hợp cần phát cảnh báo về khối lượng hoặc lịch phát dữ liệu. Nếu nguồn phát sự kiện theo chu kỳ thưa, dùng `max(event_time)` để đo freshness phải xét lịch phát và watermark, tránh báo động giả.

Nên phân chia quy tắc theo mức độ:

- **Critical / chặn xuất bản:** sai khóa định danh, sai ngữ nghĩa tiền tệ, lộ cột dữ liệu nhạy cảm, trùng khóa khiến KPI bị đếm hai lần.
- **Warning / có thể xuất bản kèm cảnh báo:** độ trễ nhỏ hơn ngưỡng chặn, biến động phân phối đáng chú ý, tỷ lệ trường phụ thiếu cao hơn thông thường.
- **Observational / theo dõi xu hướng:** số dòng mỗi giờ, tỷ lệ `NULL` ở trường tùy chọn, độ lệch giá trị trung bình so với tuần trước.

Việc một kiểm thử thuộc Critical hay Warning phụ thuộc tác động thực tế lên người dùng. Ví dụ, quan hệ `customer_id` có thể tạm thiếu trong streaming do sự kiện khách hàng đến sau; chính sách nên cho phép một khoảng trễ hợp lý hoặc áp dụng kiểm tra sau watermark, không kết luận sai ngay tại thời điểm đầu tiên.

### 5.1. Ví dụ kiểm thử tự động với dbt

Giả sử đã có source `shop_raw.orders`, mô hình `fct_orders` và `dim_customers`. Có thể khai báo một phần kiểm thử:

```yaml
version: 2

sources:
  - name: shop_raw
    tables:
      - name: orders
        loaded_at_field: ingested_at
        freshness:
          warn_after: {count: 1, period: hour}
          error_after: {count: 2, period: hour}

models:
  - name: fct_orders
    description: "Một hàng cho một đơn hàng đã chuẩn hóa."
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: customer_id
        data_tests:
          - not_null
          - relationships:
              arguments:
                to: ref('dim_customers')
                field: customer_id
      - name: order_status
        data_tests:
          - accepted_values:
              arguments:
                values: ['created', 'paid', 'cancelled', 'shipped']
```

Khối `arguments` theo cú pháp các bản dbt gần đây; khi triển khai phải khớp phiên bản dbt và adapter đang sử dụng. Các kiểm thử generic như `not_null`, `unique`, `relationships` và `accepted_values` giải quyết các nhóm lỗi phổ biến, nhưng **không xác thực đầy đủ ngữ nghĩa** của dữ liệu.

Ví dụ một kiểm thử singular SQL nhằm ngăn giá trị âm trong mô hình có hợp đồng `amount >= 0`:

```sql
-- tests/assert_order_amount_nonnegative.sql
-- dbt test coi các dòng truy vấn trả về là vi phạm.
select order_id, amount
from {{ ref('fct_orders') }}
where amount < 0
```

Có thể chạy các phép kiểm tra phù hợp bằng `dbt test --select fct_orders` và kiểm tra độ mới của nguồn bằng `dbt source freshness`. Thời điểm chạy test, phạm vi dữ liệu và phiên bản mô hình cần được lưu cùng kết quả; không chỉ ghi một cờ `passed`.

Đặc biệt, `loaded_at_field: ingested_at` trong ví dụ đo **độ mới theo thời điểm nạp vào nguồn dbt**. Nếu upstream ngừng phát sự kiện nhưng vẫn nạp lại bản cũ, phép đo này có thể đạt; phải kiểm tra thêm thời điểm sự kiện hoặc watermark nguồn.

### 5.2. Kiểm tra ở từng lớp của pipeline

| Điểm kiểm soát | Kiểm tra tiêu biểu | Khi thất bại |
|---|---|---|
| Nhận dữ liệu từ producer | Schema/version có được phép không, trường bắt buộc, định dạng timestamp | Từ chối hoặc đưa bản ghi lỗi vào vùng cách ly kèm nguyên nhân |
| Bronze / raw | Bảo toàn payload, `source_id`, thời điểm nhận, khả năng replay | Giữ dữ liệu gốc để điều tra và nạp lại |
| Silver / chuẩn hóa | Ép kiểu có kiểm soát, khóa trùng, ràng buộc nghiệp vụ, số lượng sai lệch | Cách ly bản ghi lỗi; chặn partition khi vi phạm critical |
| Gold / serving | Tính duy nhất, tổng hợp đúng, quan hệ dimension, độ mới và đúng hạn | Không chứng nhận hoặc không công bố bản phát hành lỗi |
| Catalog / giám sát | Kết quả kiểm thử gần nhất, owner, lineage, SLA/SLO, sự cố | Hiển thị cảnh báo và trạng thái tin cậy kèm thời điểm |

Với streaming, cần thêm kiểm soát **late events, event-time watermark, idempotency** và trạng thái xử lý lại. Với batch, cần kiểm tra tính đầy đủ của tập tin/partition, ranh giới ngày kinh doanh và tính lặp lại khi chạy backfill. Cùng một đơn hàng không được cộng hai lần chỉ vì job được retry.

## 6. Mức độ tin cậy: liên kết chất lượng với vận hành

Chất lượng là đặc tính của **dữ liệu đo được**; mức độ tin cậy còn phụ thuộc việc nguồn và pipeline có ổn định, có thể giải thích và có người chịu trách nhiệm khi xảy ra lỗi hay không.

- **SLI (Service Level Indicator):** phép đo thực tế, ví dụ độ trễ cập nhật, tỷ lệ lần chạy thành công, tỷ lệ bản ghi hợp lệ, thời gian khôi phục.
- **SLO (Service Level Objective):** mục tiêu nội bộ đặt lên SLI, ví dụ 99% số ngày trong tháng bảng Gold sẵn sàng trước 08:00.
- **SLA (Service Level Agreement):** cam kết được thống nhất với bên sử dụng, thường kèm phạm vi và hậu quả khi không đạt.
- **Data observability:** theo dõi dấu hiệu bất thường ở độ mới, khối lượng, phân phối trường, schema, lineage và lịch sử các lần chạy.

Ví dụ, một dataset có thể được mô tả bằng:

```text
Dataset: analytics.fct_orders
Owner: Data Platform; nghiệp vụ: Orders
Contract: orders v2
Lịch xuất bản: không muộn hơn 08:00 mỗi ngày (Asia/Ho_Chi_Minh)
SLO: >= 99% số ngày trong tháng xuất bản đúng hạn
Critical rules: order_id NOT NULL + UNIQUE, amount >= 0
Freshness mục tiêu: dữ liệu nguồn mới nhất cách thời điểm kiểm tra <= 30 phút
Trạng thái: lấy từ lần kiểm thử / lần phát hành gần nhất, kèm timestamp
```

**Không nên cộng các chỉ số thành một “điểm tin cậy” duy nhất rồi bỏ qua lỗi critical.** Ví dụ, độ mới tốt và độ đầy đủ 99,99% không bù được việc một đơn hàng bị nhân đôi trong báo cáo thanh toán. Nếu tổ chức vẫn dùng điểm tổng hợp để ưu tiên giám sát, cần công khai trọng số, phạm vi, thời điểm đo và các điều kiện chặn độc lập.

### 6.1. Tình huống đánh giá một lần phát hành

Giả sử một lượt phát hành sáng ngày 16/12/2026 gồm **100.000 dòng**. Lúc 08:10 cùng ngày (giờ Việt Nam), hệ thống quan sát:

| Chỉ báo | Số liệu đo | Ngưỡng | Kết quả |
|---|---:|---:|---|
| Tỷ lệ `order_id` không `NULL` (chỉ số theo dõi) | 99.920/100.000 = **99,92%** | ≥ 99,9% | Đạt |
| Ràng buộc `order_id NOT NULL` (critical) | 80 dòng vi phạm | 0 dòng | **Không đạt** |
| Khóa `order_id` trùng | 15 dòng phát sinh thêm từ các khóa đã xuất hiện, không tính dòng `NULL` | 0 dòng | **Không đạt** |
| Độ mới theo `event_time` | Sự kiện mới nhất lúc 07:50 ⇒ **20 phút** | ≤ 30 phút | Đạt theo phép đo này |
| Thời điểm Gold sẵn sàng | **08:10** | Trước hoặc đúng 08:00 | **Không đạt** |

**Quyết định:** không gắn nhãn Certified cho lần phát hành này vì có lỗi `NOT NULL`, lỗi khóa duy nhất và vi phạm hạn xuất bản, dù một số chỉ số theo dõi vẫn đạt. Cần xác định phần dữ liệu đã ảnh hưởng, ngăn dashboard sử dụng bản phát hành lỗi nếu chính sách yêu cầu, đồng thời ghi lại bản snapshot/lần chạy bị ảnh hưởng.

Phân biệt `completeness` với `uniqueness`: 80 dòng `NULL` thuộc phép đo completeness; việc số khóa trùng là **15 dòng vượt quá số dòng hợp lệ duy nhất** được đo riêng trên các khóa không `NULL`. Không nên lấy `COUNT(DISTINCT order_id) / COUNT(*)` làm phép đo uniqueness duy nhất vì `NULL` và các quy tắc đếm khác nhau giữa các SQL engine.

## 7. Xử lý thay đổi schema và sự cố chất lượng

Quy trình xử lý cần để lại bằng chứng có thể kiểm tra lại:

1. **Phát hiện:** registry từ chối schema mới, test dbt thất bại, rule kiểm tra dòng bất hợp lệ, hoặc SLI vượt ngưỡng.
2. **Khoanh vùng:** xác định phiên bản hợp đồng, khoảng thời gian, partition, job và consumer bị ảnh hưởng qua metadata và lineage.
3. **Kiểm soát lan truyền:** cách ly bản ghi lỗi, dừng publish partition Gold hoặc gắn trạng thái không đáng tin tùy mức độ; giữ raw payload và log.
4. **Khắc phục:** sửa producer hoặc transformation; bổ sung migration có kiểm thử; replay/backfill theo khóa idempotent để tránh trùng lặp.
5. **Đối soát:** kiểm tra lại schema, dữ liệu lịch sử và mới, số dòng, tổng giá trị, tính duy nhất, mốc thời gian và consumer quan trọng.
6. **Cập nhật catalog và đóng sự cố:** ghi root cause, số liệu trước/sau, lần chạy xác nhận, owner, thời điểm khôi phục và các hành động phòng ngừa.

Ví dụ producer đổi `amount` từ số tiền đơn hàng sang số tiền tính theo cent mà không đổi tên cột. Pipeline có thể vẫn vượt qua mọi kiểm tra schema vì kiểu số không đổi. Một **data contract có mô tả đơn vị**, kiểm thử đối soát ngưỡng và rà soát lineage mới phát hiện, xác định được những dashboard đã nhận số liệu sai. Đây là lý do cần quản lý cả **ngữ nghĩa** lẫn kiểu dữ liệu.

Với dữ liệu có tính nhạy cảm, catalog còn cần mô tả phân loại và chính sách truy cập; các thay đổi schema như bổ sung email hoặc địa chỉ phải được đánh giá bảo mật ngay từ bước đề xuất, trước khi được đưa vào vùng phân tích.

## 8. Quy trình thực hành đề xuất

Giả sử bạn được giao đưa topic `orders.created` lên phiên bản v2 bằng cách thêm trường `currency` và đưa dữ liệu vào mô hình `analytics.fct_orders`.

**Bài thực hành:**

1. Lập bảng contract cho v2: tên trường, kiểu, nullable, định nghĩa nghiệp vụ, owner và quy tắc chất lượng. Xử lý rõ các đơn hàng v1 chưa có `currency`.
2. Chỉ ra hai consumer có thể bị ảnh hưởng: một job Spark đọc sự kiện cũ, một mô hình dbt tổng hợp doanh thu theo tiền tệ. Xác định dữ liệu kiểm thử cho v1/v2 và cách kiểm tra từng consumer.
3. Quyết định chiến lược rollout (consumer trước, song song hai phiên bản hoặc tạo topic/view mới) dựa trên tính tương thích thực tế của các reader.
4. Thiết kế ít nhất bốn rule: `order_id` không rỗng, `order_id` duy nhất, `amount >= 0`, `currency` hợp lệ. Ghi rõ xử lý đơn hàng cũ chưa biết tiền tệ.
5. Đề xuất SLO và dashboard giám sát gồm freshness, timeliness, số dòng bị cách ly, tỷ lệ test đạt và phiên bản contract của từng lần phát hành.
6. Viết tiêu chí để catalog đổi trạng thái từ Monitored sang Certified; ghi rõ điều kiện bắt buộc và nguồn bằng chứng.

**Gợi ý tự đối chiếu:**

- Không tự chuyển `currency = NULL` thành `VND` nếu nguồn và quy tắc kinh doanh không chứng minh các đơn hàng cũ đều dùng VND. Có thể giữ trạng thái *unknown*, không cộng tổng xuyên tiền tệ, và backfill khi có bằng chứng.
- Với consumer chưa hỗ trợ v2, đánh giá khả năng bỏ qua trường lạ và đọc bản ghi cũ/mới; không dựa riêng vào nhãn “backward” trong tài liệu.
- Lỗi trùng `order_id` và sai đơn vị `amount` nên là điều kiện chặn xuất bản của báo cáo tài chính. Độ mới chỉ có ý nghĩa khi nêu mốc thời gian, lịch sinh dữ liệu và phạm vi đo.
- Chứng nhận dataset phải có owner, contract hiệu lực, lineage, bằng chứng kiểm thử gần nhất và lịch sử đáp ứng SLO; mọi lần phát hành vẫn phải được giám sát riêng.

## 9. Checklist trước khi cung cấp một dataset cho người khác

- [ ] Schema và data contract có định nghĩa nghiệp vụ, kiểu, nullable, đơn vị, khóa, owner, chính sách thay đổi.
- [ ] Mỗi thay đổi có phiên bản, kiểm tra tương thích, danh sách consumer bị ảnh hưởng và kế hoạch rollback/backfill.
- [ ] Kiểm thử được đặt tại đúng lớp Bronze/Silver/Gold, có ngưỡng, cách đo, phạm vi, lịch chạy và mức nghiêm trọng.
- [ ] SLI/SLO về freshness, timeliness, khối lượng, tính sẵn sàng được ghi nhận bằng dữ liệu vận hành.
- [ ] Catalog hiển thị lineage, kết quả kiểm thử có timestamp, owner, classification và trạng thái chứng nhận có căn cứ.
- [ ] Có phương án cách ly, xử lý lại idempotent, đối soát và khôi phục khi schema hoặc dữ liệu vi phạm hợp đồng.

**Thông điệp cốt lõi:** Schema cho biết hình dạng dữ liệu; phiên bản kiểm soát sự thay đổi; phép đo chất lượng kiểm tra dữ liệu thực tế; còn mức độ tin cậy hình thành khi các bằng chứng đó được liên kết với lineage, owner và hoạt động vận hành có thể kiểm chứng. Kết hợp đủ bốn yếu tố giúp người dùng biết dữ liệu nào có thể sử dụng, tại thời điểm nào và cho mục đích nào.
