# Xử lý vi phạm hợp đồng và phản hồi cho chủ sở hữu nguồn

Trong một nền tảng dữ liệu, lỗi đáng ngại không chỉ là pipeline dừng chạy. Nguy hiểm hơn, pipeline vẫn báo thành công nhưng dữ liệu đầu vào không còn tuân thủ những gì producer và consumer đã thống nhất: cột định danh biến mất, đơn vị tiền tệ thay đổi, sự kiện đến muộn quá ngưỡng, hoặc một trường vốn bắt buộc chuyển thành NULL. Nếu dữ liệu sai tiếp tục đi từ bronze qua silver, gold đến báo cáo, hệ thống có thể khuếch đại sự cố và khiến người sử dụng ra quyết định từ số liệu không đáng tin cậy.

**Hợp đồng dữ liệu (data contract)** tạo ra kỳ vọng có thể kiểm chứng giữa **chủ sở hữu nguồn (producer/source owner)** và các nhóm tiêu thụ dữ liệu. Khi hợp đồng bị vi phạm, nhiệm vụ của Data Engineering không dừng ở việc phát cảnh báo: cần xác định ảnh hưởng, chọn cách cô lập hoặc dừng xuất bản, liên hệ đúng owner, phối hợp khắc phục và xác nhận dữ liệu đã phục hồi.

Bài học thuộc chương **Hợp đồng dữ liệu** trong module **DATA_ENGINEERING**. Các ví dụ đặt trong bối cảnh thiết kế kho dữ liệu và lakehouse, luồng batch/streaming, điều phối công việc, kiểm tra chất lượng, lineage và vận hành DataOps với dbt, Spark cùng các công cụ liên quan.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **vi phạm hợp đồng dữ liệu**, lỗi hạ tầng, lỗi chất lượng dữ liệu và thay đổi hợp đồng được phê duyệt.
2. Chuyển kết quả kiểm tra thành sự kiện vi phạm có **bằng chứng, mức độ ảnh hưởng, owner và hành động khắc phục**.
3. Quyết định khi nào phải chặn publish, khi nào được cách ly từng bản ghi và khi nào chỉ cảnh báo, dựa trên mức nghiêm trọng và điều khoản hợp đồng.
4. Soạn phản hồi ngắn gọn, kiểm chứng được cho chủ sở hữu nguồn; quản lý xác nhận, thời hạn xử lý và ngoại lệ.
5. Thiết kế quy trình sửa, replay/backfill, kiểm chứng phục hồi và kiểm thử hồi quy trong pipeline batch hoặc streaming.

## 2. Nhận biết một vi phạm hợp đồng

Hợp đồng dữ liệu thường mô tả các cam kết có thể đo được:

| Nhóm cam kết | Nội dung ví dụ | Dạng vi phạm |
| --- | --- | --- |
| **Schema** | Tên trường, kiểu dữ liệu, nullability, cấu trúc sự kiện | Xóa cột bắt buộc, đổi kiểu không tương thích |
| **Ngữ nghĩa** | Ý nghĩa trường, đơn vị đo, định nghĩa trạng thái | Trường số tiền chuyển từ đơn vị nhỏ nhất sang đơn vị tiền tệ chính nhưng không thông báo |
| **Chất lượng** | Miền giá trị, tính duy nhất, tham chiếu, độ đầy đủ | Mã tiền tệ không hợp lệ, trùng event_id |
| **Thời gian** | Freshness, lịch cung cấp, giới hạn trễ, cửa sổ cập nhật | Bản dữ liệu đến trễ hơn SLA được thống nhất |
| **Quy trình thay đổi** | Version, thông báo, ngày hiệu lực, deprecation | Producer triển khai breaking change khi chưa được chấp thuận |
| **Bảo vệ và sử dụng** | Phân loại nhạy cảm, mục đích, khả năng chia sẻ | Đưa PII vào trường trước đây chỉ chứa mã tham chiếu |

Không phải mọi sự cố pipeline đều là vi phạm producer. Ví dụ, nguồn cung cấp đúng schema và đúng giờ nhưng job Spark lỗi do cấu hình tài nguyên là **sự cố vận hành của consumer/platform**. Ngược lại, producer gửi trường **amount_minor** dưới dạng chuỗi không parse được, trái điều khoản đã thống nhất, là vi phạm đầu vào. Có thể tồn tại **nhiều nguyên nhân đồng thời**; quy trình triage phải dựa trên bằng chứng, tránh đổ lỗi cho owner khi chưa xác minh.

Tương tự, một thay đổi tương thích trong phạm vi hợp đồng không nhất thiết là vi phạm. Nếu hợp đồng cho phép thêm trường tùy chọn, thông điệp có trường mới có thể hoàn toàn hợp lệ. Cần kiểm tra **version đang có hiệu lực, khả năng tương thích và nghĩa vụ thông báo**, thay vì kết luận chỉ từ việc schema khác trước.

### 2.1. Chú ý ranh giới chịu trách nhiệm

Một hợp đồng nên xác định ít nhất **nguồn cung cấp**, **tài sản đầu ra**, **phiên bản**, **chủ sở hữu**, **người nhận hỗ trợ**, **consumer**, **điều kiện kiểm tra**, **chính sách phản ứng** và **SLA trao đổi/phục hồi**. Những thông tin này giúp tự động định tuyến sự cố.

| Vai trò | Trách nhiệm chính khi có vi phạm |
| --- | --- |
| **Producer/source owner** | Xác nhận ý nghĩa dữ liệu, điều tra thay đổi tại nguồn, sửa tại gốc hoặc đề xuất phiên bản hợp đồng mới |
| **Consumer/data product owner** | Mô tả ảnh hưởng nghiệp vụ, xác nhận yêu cầu tương thích, chấp thuận việc sử dụng dữ liệu sau sửa |
| **Data engineer/platform** | Thu thập bằng chứng, thực thi quality gate, cô lập và bảo vệ dữ liệu, vận hành replay/backfill, kiểm tra lineage |
| **Data steward/governance** | Giải thích quy tắc chất lượng, phân loại nhạy cảm và ngoại lệ theo quy trình |
| **On-call/incident lead** | Điều phối phản ứng, cập nhật tiến độ, quyết định chuyển cấp theo mức ảnh hưởng |

**Không đồng nhất người phát hiện lỗi với người phải sửa lỗi.** Một bài kiểm tra tại silver có thể tìm thấy lỗi bắt nguồn từ producer, từ bước ingestion hoặc từ biến đổi ở silver. Gán owner cuối cùng cần dựa trên điểm đầu tiên mà dữ liệu lệch khỏi hợp đồng.

## 3. Minh họa hợp đồng và quy tắc phản ứng

Giả sử ứng dụng thương mại phát sự kiện **orders.created.v1** vào luồng streaming. Mỗi sự kiện có:

- **event_id:** định danh duy nhất của sự kiện, bắt buộc.
- **order_id:** định danh đơn hàng, bắt buộc; nhiều sự kiện thuộc vòng đời một đơn hàng có thể cùng order_id.
- **customer_id:** khóa khách hàng, bắt buộc.
- **amount_minor:** số tiền bằng đơn vị nhỏ nhất của tiền tệ, kiểu số nguyên, không âm.
- **currency:** trong tập VND hoặc USD đối với luồng giả định này.
- **occurred_at:** thời điểm phát sinh nghiệp vụ theo UTC.

Một hợp đồng mẫu mang tính **minh họa trung lập với công cụ**, không phải cú pháp tiêu chuẩn của mọi registry:

~~~yaml
contract_id: orders.created
version: 1.4.0
producer:
  team: orders-service
  contact: orders-oncall
consumer:
  team: data-platform
  data_product: customer_order_analytics
asset: stream.orders.created.v1
schema:
  event_id: {type: string, nullable: false}
  order_id: {type: string, nullable: false}
  customer_id: {type: string, nullable: false}
  amount_minor: {type: long, nullable: false}
  currency: {type: string, nullable: false}
  occurred_at: {type: timestamp_utc, nullable: false}
rules:
  - id: EVENT_ID_PRESENT
    expression: "event_id is not null and not blank"
    severity: critical
  - id: EVENT_ID_UNIQUE
    expression: "event_id is unique within agreed event identity scope"
    severity: critical
  - id: AMOUNT_NON_NEGATIVE
    expression: "amount_minor >= 0"
    severity: high
  - id: CURRENCY_ALLOWED
    expression: "currency in [VND, USD]"
    severity: high
  - id: ARRIVAL_FRESHNESS
    expression: "producer delivery lag <= 15 minutes"
    severity: high
response:
  critical: stop_publish_and_page
  high: quarantine_or_stop_by_threshold
  warning: record_and_notify
owners:
  incident: data-platform-oncall
  source_fix: orders-service
~~~

Các giá trị **15 phút**, danh sách tiền tệ và hành động tương ứng là **giả định của tình huống học tập**. Hợp đồng thực tế cần chỉ rõ cách đo freshness (mốc phát sinh, mốc phát từ nguồn hay mốc ingest), tập khóa dùng để nhận diện trùng, tỷ lệ lỗi cho phép, cửa sổ quan sát và cơ chế xử lý bản ghi trễ. Việc ký hợp đồng chỉ có ý nghĩa khi các bên thống nhất cách đo.

Lưu ý: **amount_minor = 0** được chấp nhận trong ví dụ vì có thể tồn tại đơn hàng không thu tiền; nếu nghiệp vụ chỉ cho phép giá trị dương, owner phải định nghĩa quy tắc khác. Không đặt quy tắc “đúng” dựa trên phỏng đoán từ tên trường.

## 4. Luồng xử lý từ phát hiện đến đóng sự cố

Một vòng xử lý hoàn chỉnh:

~~~mermaid
flowchart TD
    A[Nhận dữ liệu / thay đổi schema] --> B[Kiểm tra hợp đồng đang hiệu lực]
    B --> C{Có vi phạm?}
    C -- Không --> D[Publish theo quy trình]
    C -- Có --> E[Tạo violation event và giữ bằng chứng]
    E --> F[Phân loại mức độ, phạm vi, nguyên nhân]
    F --> G{Chính sách phản ứng}
    G -- Critical --> H[Chặn publish / cô lập]
    G -- High theo ngưỡng --> H
    G -- Có thể kiểm soát --> I[Cách ly bản ghi lỗi / cảnh báo]
    H --> J[Thông báo owner và consumer]
    I --> J
    J --> K[Sửa nguồn hoặc pipeline]
    K --> L[Replay / backfill an toàn]
    L --> M[Kiểm chứng chất lượng và downstream]
    M --> N{Đạt tiêu chí đóng?}
    N -- Không --> F
    N -- Có --> O[Đóng, ghi post-incident và test hồi quy]
~~~

Các trạng thái đề xuất trong hệ thống theo dõi là **DETECTED → TRIAGED → CONTAINED → ACKNOWLEDGED → MITIGATING → RECOVERED → VERIFIED → CLOSED**. Không bắt buộc mọi công cụ phải dùng đúng tên này; điều quan trọng là người vận hành biết **đã bảo vệ consumer chưa**, **owner đã nhận chưa**, **dữ liệu đã sửa chưa** và **đã có bằng chứng nghiệm thu chưa**.

### Bước 1 — Phát hiện đúng điều khoản

Kiểm tra có thể chạy tại:

1. **Producer/CI:** hợp đồng schema, kiểm tra tương thích khi thay đổi mã hoặc schema registry.
2. **Ingress/bronze:** kiểm tra parse, trường bắt buộc và định dạng trước khi cung cấp rộng.
3. **Silver:** kiểm tra nghĩa vụ dữ liệu sau chuẩn hóa, tham chiếu, uniqueness và ngữ nghĩa.
4. **Pre-publish gold/BI:** kiểm tra ràng buộc phục vụ consumer và freshness của sản phẩm dữ liệu.
5. **Runtime monitoring:** theo dõi nhịp gửi, tỷ lệ lỗi, data drift, late arrival và việc vi phạm SLA.

Việc lựa chọn điểm kiểm tra quyết định **cửa sổ dữ liệu có thể bị ảnh hưởng**. Kiểm tra chỉ ở gold sẽ phát hiện muộn và có thể khiến nhiều bảng trung gian chứa dữ liệu không hợp lệ. Kiểm tra từ ingress giúp giới hạn lan truyền, nhưng các kiểm tra ngữ nghĩa vẫn cần thiết ở những bước sau.

### Bước 2 — Tạo bằng chứng tối thiểu, an toàn

Một violation event nên lưu:

| Thuộc tính | Ví dụ | Mục đích |
| --- | --- | --- |
| **violation_id** | vio-20261216-0042 | Theo dõi duy nhất |
| **contract_id/version** | orders.created / 1.4.0 | Biết quy tắc nào đã áp dụng |
| **rule_id** | CURRENCY_ALLOWED | Điều khoản cụ thể bị vi phạm |
| **asset/partition/run** | stream.orders.created.v1 / partition=2 / batch=481 | Xác định phạm vi |
| **detected_at** | 2026-12-16T09:15:00Z | Mốc vận hành |
| **counts** | 10.000 bản ghi, 70 bản ghi lỗi | Đo tác động và tỷ lệ |
| **severity/status** | high / TRIAGED | Quyết định ưu tiên |
| **producer/consumer owner** | orders-service / data-platform | Định tuyến |
| **evidence_reference** | quality-report://... | Dẫn đến báo cáo có kiểm soát quyền |
| **action/ticket** | hold_gold_publish / INC-042 | Truy xuất hành động |

**Không gửi nguyên giá trị PII, token, số định danh hoặc payload bí mật** vào ticket, email, chat và log cảnh báo. Dùng thống kê, mã lỗi, tên trường, schema fingerprint, ID phiên chạy, object ID hoặc đường dẫn báo cáo có kiểm soát quyền. Mẫu bản ghi chỉ chia sẻ sau khi được giảm nhạy cảm theo chính sách.

Vi phạm lặp qua nhiều lần retry nên được **gộp theo khóa ổn định** như contract + rule + nguồn + cửa sổ + batch/run, còn các lần phát sinh vẫn được lưu để quan sát. Nếu tạo một ticket cho mỗi bản ghi lỗi, kênh cảnh báo nhanh chóng trở nên không sử dụng được.

### Bước 3 — Triage: xác nhận ảnh hưởng trước khi xử lý

Triage cần trả lời:

- Đây là lỗi **schema, dữ liệu, freshness, semantics hay vận hành**? Hợp đồng version nào đang có hiệu lực?
- Producer thật sự gửi giá trị sai, hay parser/consumer đang dùng bản schema cũ?
- Lỗi ảnh hưởng **bao nhiêu sự kiện, phân vùng, batch, ngày dữ liệu và tài sản downstream**?
- Có dữ liệu nào đã tới silver/gold, dashboard, API, hệ thống ML hoặc bản export chưa?
- Các dữ liệu đã publish có thể **tiếp tục sử dụng an toàn** không, hay cần đánh dấu không đáng tin cậy và thông báo consumer?
- Ai chịu trách nhiệm sửa nguyên nhân gốc; ai quyết định đóng băng publish và mở lại luồng?

Kết hợp **lineage**, danh sách consumer và trạng thái từng batch để tìm vùng ảnh hưởng. Với vi phạm nhạy cảm hoặc tác động tài chính lớn, đánh giá hậu quả của dữ liệu **đã tiêu thụ** trước khi cho rằng dừng pipeline là đủ.

## 5. Chọn cách phản ứng: dừng, cách ly hay cảnh báo?

Không có một hành động phù hợp với mọi vi phạm. Cần một **ma trận phản ứng được phê duyệt trước**, tách mức độ nghiêm trọng của quy tắc khỏi mức ảnh hưởng thực tế.

| Mức phản ứng | Tình huống điển hình | Hành động vận hành |
| --- | --- | --- |
| **Critical — chặn ngay** | Trường định danh cốt lõi mất, dữ liệu nhạy cảm xuất hiện ngoài chính sách, thay đổi schema phá vỡ consumer quan trọng | Giữ dữ liệu ở vùng hạn chế, chặn publish/egress, kích hoạt on-call, báo owner và consumer |
| **High — theo gate đã định** | Tỷ lệ tiền tệ không hợp lệ vượt ngưỡng, bản dữ liệu quá hạn làm sai báo cáo | Cách ly hoặc dừng toàn batch; giữ phiên bản dữ liệu đã duyệt trước đó nếu phù hợp |
| **Medium — phục hồi có kiểm soát** | Một phần bản ghi lỗi có thể tách mà không phá ngữ nghĩa tổng hợp, dưới ngưỡng đã duyệt | Cách ly bản ghi lỗi, ghi tỷ lệ và ảnh hưởng, thông báo owner, mở lịch sửa/replay |
| **Warning — quan sát** | Dấu hiệu sắp chạm ngưỡng freshness, trường bổ sung tương thích | Ghi metric, thông báo nếu vượt ngưỡng, theo dõi xu hướng |

**Cách ly từng bản ghi** không luôn an toàn. Ví dụ, loại bỏ 2% đơn hàng khỏi bảng tổng hợp doanh thu có thể tạo báo cáo sai dù 98% bản ghi còn lại hợp lệ. Khi tính đầy đủ có ý nghĩa nghiệp vụ, phải **chặn publish toàn partition/batch** hoặc gắn trạng thái **partial/untrusted** và yêu cầu consumer chấp nhận một cách rõ ràng.

### 5.1. Fail closed, fail open có điều kiện

- **Fail closed:** không mở dữ liệu mới cho consumer khi vi phạm có thể tạo số liệu sai nghiêm trọng hoặc làm lộ dữ liệu. Áp dụng rõ với chính sách bảo vệ, khóa nghiệp vụ bắt buộc, tính nhất quán kế toán.
- **Fail open có kiểm soát:** tiếp tục xử lý phần hợp lệ khi hợp đồng cho phép, ảnh hưởng đã được lượng hóa và consumer chấp thuận. Đường xử lý phải có metadata cho biết phần nào bị loại, thời điểm và giới hạn sử dụng.
- **Degraded mode:** tạm tiếp tục phục vụ **snapshot gold đã xác minh gần nhất**, đồng thời hiển thị độ cũ và trạng thái gián đoạn. Không gắn nhãn “đã cập nhật” cho snapshot cũ.

**Phản ứng tại nguồn và tại điểm publish khác nhau.** Bronze có thể cần giữ sự kiện gốc để tra soát dù gold bị chặn. Không xóa nguồn dữ liệu chỉ vì chúng không hợp lệ; cần tuân thủ quyền truy cập, quy tắc lưu giữ và biện pháp xử lý dữ liệu nhạy cảm.

### 5.2. Batch so với streaming

| Khía cạnh | Batch | Streaming |
| --- | --- | --- |
| Đơn vị kiểm tra | File, partition, run, ngày dữ liệu | Event, micro-batch, topic/partition, cửa sổ thời gian |
| Điểm chặn | Gate trước khi publish bảng/partition hoặc thay view | Validator trước sink/consumer, cách ly event, tạm dừng consumer |
| Bằng chứng | Batch ID, file manifest, input snapshot, job run | Topic/partition/offset, schema ID, consumer group, run ID |
| Khôi phục | Sửa nguồn rồi chạy lại batch/partition trong phạm vi | Replay offset/checkpoint theo quy trình, xử lý trùng và thứ tự |
| Rủi ro | Partial publish, overwrite sai partition | Poison message, event muộn, DLQ quá tải, retry trùng lặp |

Trong streaming, **dead-letter queue (DLQ)** là nơi tách sự kiện không xử lý được, không phải phương án chữa mọi loại lỗi. Cần quy định ai đọc DLQ, thời gian giữ, cách bảo vệ payload, cảnh báo tăng backlog và cách replay. Với nhiều sink độc lập, ghi vào bảng hợp lệ và DLQ **không mặc nhiên là một giao dịch nguyên tử**: thiết kế retry, xác nhận đã ghi và dedup theo event_id/offset để không mất hoặc nhân đôi bản ghi.

## 6. Phản hồi cho chủ sở hữu nguồn sao cho có thể hành động

Thông báo “dữ liệu lỗi, nhờ kiểm tra” khiến producer phải điều tra lại từ đầu. Một phản hồi tốt cần đủ ngữ cảnh để **tái hiện lỗi**, biết **mức ảnh hưởng**, quyết định **thời hạn khắc phục** và phối hợp **kiểm chứng**.

### 6.1. Nội dung cần có trong thông báo

| Thông tin | Câu hỏi người nhận cần trả lời |
| --- | --- |
| **Tiêu đề, mức độ, trạng thái** | Sự cố nào, đang ở giai đoạn nào, có cần phản hồi ngay không? |
| **Nguồn, môi trường, hợp đồng/version** | Hệ thống và quy tắc nào bị ảnh hưởng? |
| **Quy tắc + expected/observed** | Kỳ vọng gì, thực tế quan sát thấy gì? |
| **Thời gian và quy mô** | Bắt đầu lúc nào, batch/partition nào, bao nhiêu bản ghi? |
| **Tác động và xử lý tạm thời** | Dashboard hay API nào bị giữ lại hoặc không đáng tin cậy? |
| **Bằng chứng an toàn** | Link tới báo cáo, query ID, schema diff, không lộ payload |
| **Yêu cầu producer** | Xác nhận nguyên nhân, sửa nguồn, ETA/phiên bản thay đổi, kế hoạch tái gửi |
| **Người liên hệ và mốc cập nhật** | Ai điều phối, khi nào cần xác nhận, kênh phản hồi? |
| **Tiêu chí khôi phục** | Test nào phải đạt trước khi publish lại? |

### 6.2. Mẫu phản hồi minh họa

> **[HIGH] orders.created v1.4.0 — CURRENCY_ALLOWED vượt ngưỡng**
>
> Lúc 09:15 UTC ngày 16/12/2026, kiểm tra tại ingestion phát hiện 70/10.000 sự kiện trong batch 481 có mã tiền tệ nằm ngoài tập được phép hoặc không thể xác thực. Tỷ lệ vi phạm 0,7%, vượt ngưỡng giả định 0,5%.
>
> Chúng tôi đã giữ publish của partition liên quan và lưu tham chiếu báo cáo kiểm tra trong hệ thống nội bộ. Bảng gold được phục vụ từ phiên bản đã xác minh gần nhất; dữ liệu mới của khoảng thời gian này chưa được công bố. Mã sự cố: INC-042.
>
> Nhờ nhóm **orders-service** xác nhận thay đổi phía nguồn, thời điểm bắt đầu và phương án gửi lại dữ liệu hợp lệ. Vui lòng xác nhận đã nhận sự cố và cập nhật kế hoạch xử lý theo thời hạn trong quy trình trực. Chúng tôi sẽ chạy lại validator và đối soát số lượng bản ghi trước khi mở publish.

Đây là **mẫu giao tiếp**, không hàm ý dữ liệu thực hay một thông báo đã được gửi. Trong quy trình tự động, hệ thống có thể đưa nội dung vào incident tracker; hành động gửi ra bên ngoài vẫn cần đi qua cơ chế phân quyền/phê duyệt tương ứng.

### 6.3. Trao đổi hai chiều và xử lý bất đồng

Producer có thể phản hồi: “Chúng tôi đã thêm mã tiền tệ mới theo yêu cầu sản phẩm.” Điều đó **chưa tự làm hợp đồng hiện tại hợp lệ**. Các bên cần xác minh:

1. Thay đổi đã được thông báo/duyệt theo hợp đồng chưa?
2. Consumer, mô hình tính toán và báo cáo có hiểu đúng mã mới không?
3. Có cần phát hành **phiên bản hợp đồng mới**, thêm khả năng tương thích hoặc đổi ngày hiệu lực không?
4. Với sự kiện đã gửi trước khi đạt đồng thuận, có cần replay, mapping hoặc backfill không?

Tránh “sửa cho qua” bằng cách nới whitelist, bỏ test hoặc ép kiểu âm thầm. Nếu có lý do chấp nhận dữ liệu ngoài hợp đồng, dùng **ngoại lệ có phạm vi, người duyệt, thời hạn hết hiệu lực, kế hoạch xử lý và bằng chứng**. Khi hết hạn phải tự động xét lại hoặc quay về chính sách chuẩn.

## 7. Ví dụ kỹ thuật: kiểm tra và cách ly bằng Spark

Ví dụ PySpark sau chạy với DataFrame **đã được parse đúng schema** từ vùng bronze. Nó minh họa kiểm tra chất lượng mức bản ghi, không thay thế kiểm tra schema registry hoặc kiểm soát transaction khi ghi nhiều đích:

~~~python
from pyspark.sql import functions as F

# raw_orders: DataFrame đã xác thực các cột và kiểu dữ liệu bắt buộc.
checked = raw_orders.withColumn(
    "violation_code",
    F.when(
        F.col("event_id").isNull() | (F.trim(F.col("event_id")) == ""),
        F.lit("EVENT_ID_PRESENT"),
    )
    .when(
        F.col("amount_minor").isNull() | (F.col("amount_minor") < 0),
        F.lit("AMOUNT_NON_NEGATIVE"),
    )
    .when(
        F.col("currency").isNull() | (~F.col("currency").isin("VND", "USD")),
        F.lit("CURRENCY_ALLOWED"),
    ),
)

accepted = checked.filter(F.col("violation_code").isNull()).drop("violation_code")
quarantined = checked.filter(F.col("violation_code").isNotNull())

# Ở production: ghi kết quả vào staging/quarantine với quyền phù hợp,
# tổng hợp tỷ lệ lỗi rồi áp quality gate trước khi công bố dữ liệu.
~~~

Các lưu ý quan trọng khi triển khai:

- Đoạn mã ghi **một mã lỗi ưu tiên cho mỗi bản ghi**; nếu cần liệt kê mọi điều khoản bị vi phạm, phải ghi mảng lỗi hoặc bảng kiểm tra theo từng rule. Không suy ra số lỗi bằng số bản ghi một cách thiếu phân biệt.
- Trước khi chạy đoạn mã, kiểm tra sự tồn tại và kiểu của các cột. Nếu payload không parse được hoặc **currency** bị đổi cấu trúc, lỗi cần đi qua đường xử lý **schema violation**, không để job crash rồi mất tín hiệu.
- Dữ liệu đã lọc vào **accepted** chưa chắc được phép publish: quality gate còn phụ thuộc tỷ lệ lỗi toàn batch, uniqueness, completeness và sự đồng thuận của consumer.
- Phải kiểm tra **event_id trùng trên phạm vi phù hợp**, gồm cả dữ liệu đã ghi trước đó, không chỉ trong một micro-batch.
- Khi ghi staging/quarantine, cần khóa batch ID, source offset, thời điểm, policy version và quyền đọc. Không đưa bản ghi chứa dữ liệu khách hàng vào log kiểm tra.
- Nếu kiểm tra có nhiều pass, dùng snapshot/checkpoint và thực thi theo thiết kế để số liệu đếm, tập accepted/quarantined và dữ liệu publish nhất quán; Spark DataFrame đánh giá lười nên một nguồn biến động có thể tạo kết quả khác nhau giữa các action.

### 7.1. dbt: phân biệt contract với data tests

Trong dbt, khai báo model contract có thể kiểm soát **cấu trúc đầu ra** (tên cột, kiểu dữ liệu, ràng buộc tùy khả năng adapter). Các bài **data tests** như **not_null**, **unique** kiểm tra tính chất dữ liệu. Ví dụ metadata của model, cần điều chỉnh theo phiên bản dbt và warehouse đang sử dụng:

~~~yaml
version: 2

models:
  - name: stg_orders_created
    config:
      contract:
        enforced: true
    columns:
      - name: event_id
        data_type: string
        data_tests:
          - not_null
          - unique
      - name: amount_minor
        data_type: bigint
        data_tests:
          - not_null
~~~

Đoạn khai báo này **không tự xác nhận** miền tiền tệ, tính đúng đơn vị số tiền, trễ dữ liệu từ producer hay danh tính owner. Cần thêm kiểm tra nghiệp vụ, giám sát lịch nạp và metadata hợp đồng ở cấp nguồn.

Nếu chạy model thẳng vào bảng đang được BI đọc rồi mới chạy test, consumer có thể thấy dữ liệu lỗi trong khoảng giữa. Một quy trình an toàn hơn là tạo **candidate/staging**, chạy kiểm tra rồi mới **promote/publish** bằng cơ chế phù hợp của warehouse. Cách thực hiện atomic swap hoặc versioned table phụ thuộc engine; không giả định mọi công cụ hỗ trợ giao dịch nhiều bảng.

## 8. Xử lý lỗi schema và thay đổi hợp đồng

Vi phạm schema cần xem xét **khả năng tương thích** và **version** trước khi chọn rollback hoặc rollout:

| Thay đổi từ producer | Rủi ro | Cách xử lý đề xuất |
| --- | --- | --- |
| Thêm trường tùy chọn, consumer cho phép phần mở rộng | Có thể tương thích | Kiểm tra schema policy; cập nhật catalog và consumer nếu cần |
| Xóa trường đang bắt buộc | Breaking change | Chặn phiên bản mới hoặc chuyển sang phiên bản hợp đồng đã đàm phán |
| Đổi **amount_minor** từ số nguyên sang chuỗi | Parser và tính toán có thể sai | Chặn/cách ly, so schema ID và triển khai migration có kiểm thử |
| Đổi nghĩa từ “đơn vị nhỏ nhất” sang “đơn vị chính” nhưng giữ tên/kiểu | Lỗi ngữ nghĩa rất khó phát hiện bằng schema | Kiểm tra quy tắc nghiệp vụ và thỏa thuận version; sửa và backfill |
| Đổi tên **customer_id** thành **customer_key** | Consumer dùng tên cũ bị phá vỡ | Có giai đoạn song song/alias nếu được phê duyệt; đo mức sử dụng trước khi bỏ trường cũ |
| Mở rộng whitelist tiền tệ | Có thể ảnh hưởng logic quy đổi và báo cáo | Đàm phán hợp đồng mới, xác nhận consumer xử lý mã mới, quy định ngày hiệu lực |

**Semantic versioning** có thể dùng như cách giao tiếp mức thay đổi, nhưng các quy tắc **major/minor/patch** chỉ hữu ích khi tổ chức định nghĩa rõ ý nghĩa tương thích và cách quản lý môi trường. Đừng coi việc tăng số version tự động khắc phục breaking change.

Một quy trình thay đổi an toàn:

1. Producer mở đề xuất gồm schema diff, ngữ nghĩa thay đổi, thời điểm dự kiến và tập consumer.
2. Công cụ CI kiểm tra tương thích với version đang vận hành; nhóm sở hữu đánh giá tác động theo lineage.
3. Consumer thử phiên bản mới trên dữ liệu mô phỏng hoặc canary, gồm cả negative test.
4. Hai bên chốt version, thời gian hiệu lực, chiến lược song song/rollback và tiêu chí nghiệm thu.
5. Khi phát hành, theo dõi violation rate và freshness; nếu vượt gate, dùng đường rollback đã kiểm thử.

Nếu thay đổi đã lỡ phát sinh mà chưa thỏa thuận, vẫn phải lưu **sự kiện vi phạm tại thời điểm xảy ra**. Không sửa lịch sử hoặc đổi version hồi tố để chỉ số trông hợp lệ.

## 9. Phục hồi dữ liệu: sửa nguồn, replay, backfill và xác nhận

Một sự cố chỉ nên được coi là **khôi phục** khi cả luồng cung cấp và trạng thái dữ liệu phục vụ consumer đã đạt tiêu chí nghiệm thu.

### 9.1. Sửa nguyên nhân gốc

Tùy bằng chứng, cách sửa có thể là:

- Producer hoàn nguyên thay đổi schema, sửa serialization, sửa mapping tiền tệ hoặc gửi lại dữ liệu thiếu.
- Consumer cập nhật parser/logic vì đã sử dụng version hợp đồng sai hoặc có lỗi transform riêng.
- Platform sửa connector, schema registry mapping, đường nhận sự kiện, quyền truy cập hoặc quy trình kiểm thử.
- Các bên phát hành hợp đồng mới nếu yêu cầu nghiệp vụ thực sự thay đổi và mọi consumer đã sẵn sàng.

Phải phân biệt **điều trị triệu chứng** (ví dụ, bỏ qua giá trị lỗi) và **sửa nguyên nhân**. Bước tạm thời phải có thời hạn và kế hoạch xử lý tồn đọng.

### 9.2. Replay/backfill mà không tạo sai lệch mới

Trước khi xử lý lại dữ liệu:

1. **Khoanh vùng chính xác**: tập event ID, offset, partition, batch, ngày dữ liệu và đầu ra bị ảnh hưởng.
2. **Giữ nguyên bản gốc và bằng chứng** theo chính sách lưu giữ, tránh làm mất khả năng tái hiện.
3. **Chốt phiên bản** mã, hợp đồng và quy tắc kiểm tra dùng khi replay; ghi cả phiên bản trước/sau.
4. **Thiết kế idempotence**: dùng khóa event_id hoặc business key, MERGE/upsert hoặc dedup phù hợp với nghiệp vụ. Cẩn thận với event nhiều phiên bản và thứ tự cập nhật.
5. **Đảm bảo nhất quán đích**: xử lý staging rồi promote có kiểm soát; không mặc định mọi hệ có exactly-once hoặc atomic transaction xuyên nhiều sink.
6. **Đối soát** số record, tổng tiền theo đơn vị/currency, mã kiểm tra và dữ liệu downstream. Chú ý retraction/correction nếu số liệu cũ đã được xuất.
7. **Thông báo consumer** đã bị ảnh hưởng, đặc biệt khi báo cáo, export hoặc API đã dùng dữ liệu chưa đúng.

Không replay mù toàn topic chỉ vì đã sửa một rule. Việc phát lại có thể kích hoạt webhook, tính phí, cảnh báo hoặc tác dụng phụ của consumer. Cần phân biệt xử lý lại vào **kho phân tích** với tái phát sự kiện nghiệp vụ đến **toàn bộ downstream**.

### 9.3. Các tiêu chí đóng sự cố

Một checklist nghiệm thu ví dụ:

- Rule vi phạm đã đạt trên batch/cửa sổ kiểm tra mới và trên phạm vi backfill.
- Producer xác nhận nguyên nhân gốc và cách phòng tái diễn.
- Số liệu trước/sau được đối soát; không có mất bản ghi hoặc trùng ngoài dự kiến.
- Gold/dashboard/API đã cập nhật phiên bản hợp lệ; cảnh báo dữ liệu không đáng tin cậy được gỡ đúng lúc.
- Chủ sở hữu consumer xác nhận tác động đã được xử lý; các bản export cũ có phương án thay thế/đính chính khi cần.
- Incident có timeline, bằng chứng, hành động, owner và test hồi quy.

**ACKNOWLEDGED** (đã nhận thông báo) khác **RECOVERED** (đã xử lý dữ liệu) và khác **VERIFIED/CLOSED** (đã được kiểm chứng, chấp thuận đóng).

## 10. Đo lường hoạt động xử lý vi phạm

Một bảng điều khiển DataOps nên theo dõi:

| Metric | Ý nghĩa | Lưu ý để không đo sai |
| --- | --- | --- |
| **Violation rate** | Bản ghi hoặc batch vi phạm trên tổng bản ghi/batch kiểm tra | Công bố đơn vị đo và mẫu số; tránh cộng lỗi theo rule thành số bản ghi |
| **Time to detect** | Thời gian từ khi dữ liệu bị vi phạm đến khi phát hiện | Xác định event time/ingest time; clock skew và dữ liệu trễ |
| **Time to acknowledge** | Thời gian từ cảnh báo đến khi owner xác nhận | Không nhầm ACK với khắc phục |
| **Time to mitigate/recover** | Thời gian đến lúc chặn ảnh hưởng và đến khi phục hồi | Hai mốc riêng, quan trọng với dữ liệu đã publish |
| **Impacted assets** | Số bảng, dashboard, API và export bị ảnh hưởng | Dựa trên lineage có kiểm chứng; báo rõ phần chưa quan sát |
| **Quarantine backlog/age** | Lượng bản ghi còn cách ly và tuổi tồn đọng | Theo dõi cả quyền truy cập và retention |
| **Recurrence rate** | Mức tái phát của cùng rule/nguồn | Phân biệt duplicate alert với sự cố mới |
| **Exception aging** | Ngoại lệ sắp/quá hạn | Ngoại lệ không được biến thành tắt kiểm tra lâu dài |

Hãy đặt ngưỡng cảnh báo theo mức quan trọng của data product, đồng thời giám sát **sức khỏe của hệ kiểm tra**. Nếu validator bị tắt hoặc không xử lý dữ liệu, “không có vi phạm” chưa chắc là tín hiệu tốt. Nên có heartbeat và metric số lượng bản ghi đã được kiểm tra.

Trong CI/CD, giữ các trường hợp từng gây sự cố làm **hồi quy**: thiếu cột bắt buộc, currency ngoài tập, giá trị âm, duplicate ID, event trễ, schema version không tương thích và trường nhạy cảm xuất hiện ngoài hợp đồng. Kiểm thử nên có **positive case** để tránh chặn sai luồng hợp lệ.

## 11. Bài thực hành: xử lý batch sai hợp đồng đơn hàng

**Tình huống giả định:** Nhóm Data Engineering nhận batch 10.000 bản ghi từ **orders-service** vào bronze lúc **09:15 UTC ngày 16/12/2026**. Hợp đồng **orders.created v1.4.0** quy định:

1. **event_id** không được rỗng, dùng để nhận diện sự kiện.
2. **currency** chỉ nhận VND hoặc USD.
3. Bản ghi vi phạm quy tắc cốt lõi **EVENT_ID_PRESENT** là **critical**; phải giữ publish của batch.
4. Với các rule mức **high**, nếu tỷ lệ **bản ghi không hợp lệ khác nhau** vượt **0,5%**, phải giữ publish toàn batch; nếu nằm trong ngưỡng, việc cách ly rồi xuất phần hợp lệ chỉ được thực hiện sau khi consumer chấp thuận.
5. Trước khi publish gold, cần đối soát số lượng và điều kiện tổng hợp theo tiền tệ.

Báo cáo kiểm tra cho biết:

| Phát hiện | Số bản ghi |
| --- | ---: |
| Thiếu hoặc rỗng **event_id** | 25 |
| **currency** ngoài tập được phép | 45 |
| Bản ghi đồng thời có cả hai loại lỗi trên | 10 |
| Tổng số bản ghi trong batch | 10.000 |

Giả sử không còn loại lỗi nào khác; các bản ghi trong từng nhóm được đếm đúng, không có duplicate từ việc retry validator. Consumer **sales-dashboard** đọc bảng gold doanh thu, còn một job đối tác xuất file cuối ngày từ cùng bảng.

### Nhiệm vụ

1. Tính số **bản ghi không hợp lệ phân biệt** và tỷ lệ vi phạm toàn batch. Vì sao không được cộng thẳng 25 + 45 để báo số record lỗi?
2. Theo các điều khoản đã cho, có được publish 9.940 bản ghi hợp lệ ngay không? Giải thích theo cả ngưỡng 0,5% và quy tắc critical.
3. Lập một violation event gồm **contract_id/version, rule_id, asset, batch, counts, status, impacted consumer, evidence_ref**; chỉ dùng tham chiếu an toàn.
4. Viết nội dung phản hồi ngắn cho producer: điều gì xảy ra, tác động, biện pháp tạm thời, yêu cầu sửa và điều kiện mở lại publish.
5. Giả sử producer sửa dữ liệu và cung cấp lại batch có 10.000 sự kiện hợp lệ. Nêu ba kiểm tra bắt buộc trước khi cập nhật gold và xử lý file đối tác.
6. Nếu sự cố lặp lại sau một tuần, đề xuất một test trong CI producer và một kiểm tra runtime để ngăn lỗi lan rộng.

### Gợi ý tự đối chiếu

**Câu 1.** Số bản ghi vi phạm phân biệt là **25 + 45 − 10 = 60**, tỷ lệ **60 / 10.000 = 0,6%**. Mười bản ghi có hai lỗi không thể tính hai lần khi đo tỷ lệ bản ghi không hợp lệ; tuy nhiên có thể ghi riêng **70 lượt vi phạm rule** nếu metric được đặt tên và giải thích rõ.

**Câu 2.** **Không publish ngay.** Tỷ lệ 0,6% vượt 0,5%; đồng thời 25 sự kiện thiếu event_id đã kích hoạt điều khoản critical. Phải giữ publish batch, cô lập/giữ bằng chứng và liên hệ chủ nguồn. Số bản ghi hợp lệ theo hai rule là **10.000 − 60 = 9.940**, nhưng “hợp lệ từng bản ghi” không tự động đồng nghĩa “an toàn để xuất báo cáo”.

**Câu 3.** Một sự kiện hợp lý có **contract_id = orders.created**, **version = 1.4.0**, batch ID, hai rule và số lỗi riêng, **invalid_distinct = 60**, **violation_rate = 0.006**, **status = CONTAINED**, danh sách consumer bị giữ lại cùng **evidence_ref** đến báo cáo đã giới hạn quyền. Nếu schema ticket chỉ cho một rule_id, tạo nhiều chi tiết dưới cùng incident để không nhân đôi sự cố.

**Câu 4.** Producer cần nhận được **expected/observed**, mốc phát hiện, batch, tỷ lệ, đường tác động tới sales-dashboard/file đối tác, yêu cầu xác nhận nguyên nhân và kế hoạch tái gửi. Tránh gửi raw payload khách hàng.

**Câu 5.** Kiểm tra schema và rule trên phiên bản hợp đồng đúng; xác minh khóa event_id/đối soát tập và số lượng sau replay; kiểm tra tổng hợp gold, currency và dữ liệu/export đã phát hành trước đó. Sau đó mới promote phiên bản gold đã xác minh và trao đổi tình trạng file với consumer.

**Câu 6.** CI producer có test tạo sự kiện thiếu event_id và mã tiền tệ ngoài whitelist, xác nhận build/gate từ chối; runtime monitor có cảnh báo theo cửa sổ cho tỷ lệ rule violations và kiểm tra heartbeat validator. Tạo test hồi quy từ sự cố và theo dõi lặp lại theo contract/version.

## 12. Những sai lầm cần tránh

1. **Âm thầm bỏ dữ liệu xấu:** tổng số liệu downstream có thể thiếu mà không ai biết. Luôn ghi số liệu, đánh giá completeness và quy định rõ điều kiện được xuất phần hợp lệ.
2. **Báo producer trước khi xác nhận contract/version:** có thể lỗi nằm ở consumer dùng parser cũ. Cần xác thực schema ID và thời điểm hiệu lực.
3. **Dùng một lỗi để chặn mọi thứ vô thời hạn:** phải có owner, mức độ, ngưỡng, thời hạn, cơ chế ngoại lệ có phê duyệt và đường khôi phục.
4. **Nới kiểm tra để dashboard xanh trở lại:** che nguyên nhân, khiến hợp đồng mất ý nghĩa. Thay đổi quy tắc phải qua quản trị version và kiểm thử consumer.
5. **Lưu payload lỗi trong log/ticket:** có thể tạo lộ lọt dữ liệu ở hệ thống giám sát. Chỉ gửi metadata và bằng chứng được bảo vệ.
6. **Cho rằng DLQ bảo đảm không mất dữ liệu:** nhiều sink và checkpoint có thể không nguyên tử, cần cơ chế idempotence/dedup và reconciliation.
7. **Coi ACK là đóng sự cố:** producer đã phản hồi chưa đủ; cần sửa nguồn, replay, đối soát và consumer chấp thuận.
8. **Quên tác động tới downstream đã xuất:** một báo cáo gửi ra hôm qua không tự sửa khi bảng gold được backfill hôm nay. Cần theo lineage, thông báo và thay thế khi cần.
9. **Không đo sức khỏe validator:** hệ thống có thể ngừng kiểm tra mà dashboard hiển thị 0 lỗi. Theo dõi số sự kiện kiểm tra, độ trễ và heartbeat.

## 13. Câu hỏi ôn tập

1. Nêu một tình huống mà sự cố xảy ra trong pipeline nhưng producer không vi phạm hợp đồng dữ liệu.
2. Vì sao một thay đổi ngữ nghĩa có thể nguy hiểm hơn thay đổi schema nhưng khó bị công cụ phát hiện tự động?
3. Khi nào có thể cách ly 1% bản ghi và cho phép phần còn lại publish? Cần những xác nhận nào từ consumer?
4. Một micro-batch streaming được retry ba lần. Bạn ngăn việc báo ba sự cố độc lập và nhân đôi dữ liệu khi replay như thế nào?
5. Vì sao cần phân biệt **khôi phục nguồn**, **khôi phục dữ liệu lịch sử** và **đóng sự cố**?
6. Một producer đề nghị tăng version hợp đồng ngay sau sự cố để xem dữ liệu đã gửi là hợp lệ. Bạn sẽ yêu cầu bằng chứng và quy trình gì?
7. Làm thế nào chứng minh hệ thống không còn phát hiện vi phạm vì dữ liệu đã đúng, chứ không phải vì validator đã ngừng chạy?

**Ghi nhớ:** Xử lý vi phạm hợp đồng dữ liệu là một **vòng phản hồi giữa producer và consumer**. Phát hiện phải dẫn tới bằng chứng đáng tin, hành động bảo vệ đúng mức, trao đổi đủ thông tin để sửa gốc, khôi phục không mất/trùng dữ liệu và kiểm chứng tác động trên các tài sản downstream. Khi đặt vòng này vào orchestration, quality gate, lineage, kiểm thử và giám sát DataOps, hợp đồng trở thành một cam kết vận hành thực sự.
