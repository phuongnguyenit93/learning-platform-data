# Quản lý trạng thái kiểm tra và thời gian lưu trạng thái

Một luồng đơn hàng có thể nhận sự kiện **tạo đơn lúc 10:00** và sự kiện **thanh toán cho đơn ấy lúc 10:04**. Tại 10:02, chưa thấy thanh toán **không đủ để kết luận giao dịch sai**: sự kiện có thể chưa phát sinh, đang truyền qua broker hoặc đến lệch thứ tự. Nếu pipeline lập tức ghi `FAIL_MISSING_PAYMENT`, nó sẽ tạo cảnh báo sai. Ngược lại, nếu pipeline giữ `PENDING` mãi mãi để chờ các sự kiện có thể không bao giờ đến, bộ nhớ trạng thái và độ trễ công bố sẽ tăng không giới hạn.

Bài **“Quản lý trạng thái kiểm tra và thời gian lưu trạng thái”** thuộc chương **Kiểm soát luồng** của module **DATA_QUALITY** giải quyết đúng hai quyết định liên quan nhưng không đồng nhất:

1. **Trạng thái đánh giá hiện tại là gì?** Chưa đủ chứng cứ (`PENDING/UNKNOWN`), đã có kết luận tạm thời (`PROVISIONAL`), hay đã chốt một kết luận theo chính sách (`FINAL`)?
2. **Giữ thông tin cần thiết trong bao lâu?** State cho phép join sự kiện, khử trùng, đối chiếu và khôi phục lỗi cần thời gian lưu riêng; **xóa state khỏi bộ nhớ không được đồng nghĩa xóa bằng chứng kiểm toán**.

Người học sẽ phân biệt **event time, processing time, watermark, allowed lateness, deadline, TTL và retention**, xây state machine theo **khóa thực thể**, phân tích hậu quả khi trạng thái bị xóa quá sớm hoặc giữ quá lâu, thực hành SQL **PostgreSQL** để mô phỏng kết quả tại các checkpoint và **Java 17** để xử lý sự kiện có trạng thái. Ví dụ xuyên suốt dùng **5 đơn hàng và 10 lần sự kiện được giao**, trong đó có **một bản giao trùng** và **một sự kiện thanh toán đến sau watermark**.

Trong **DATA_QUALITY**, kiểm soát luồng không chỉ xác nhận dữ liệu đúng kiểu. Các rule có thể đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Cần ghi rõ một giá trị `FAIL` là vi phạm **quy tắc nghiệp vụ** hay chỉ là **sự kiện đến muộn vượt giới hạn xử lý**, đồng thời bảo toàn dấu vết để có thể sửa, đối soát hoặc phát hành lại kết quả khi nhận chứng cứ mới.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **stream processing state**, **quality check status**, **business outcome**, **publication state** và **audit history**.
2. Mô tả một state machine theo `order_id` với `PENDING`, `PASS_PROVISIONAL`, `FAIL_*_PROVISIONAL`, `PASS`, `FAIL_*`, `UNKNOWN`, `REVIEW_LATE`.
3. Tính **deadline nghiệp vụ**, **thời điểm đủ điều kiện chốt theo watermark** và **thời điểm dọn state** từ policy minh bạch.
4. Giải thích watermark là **tiến độ event-time theo giả định**, không phải chứng minh chắc chắn mọi sự kiện cũ đã tới.
5. Lựa chọn thời gian lưu riêng cho **join state, dedup state, finalized-decision index, checkpoint và audit**, gắn với SLA/replay horizon.
6. Thiết kế xử lý **duplicate, out-of-order, late-but-allowed, too-late, orphan events và nguồn tạm ngừng phát**.
7. Biết lúc nào có thể emit `PROVISIONAL`, khi nào `FINAL`, và khi nào một kết quả đã công bố cần **compensation/restatement**.
8. Viết **PostgreSQL** giả lập ba checkpoint bằng timestamp và watermark, đồng thời phân loại một bản giao trùng và một thanh toán quá muộn.
9. Viết **Java 17** xử lý event và watermark, giữ state theo order, tạo quyết định đúng một lần ở lần chốt, đưa late event sang luồng review.
10. Thiết kế chỉ số **pending age, state bytes/keys, TTL expiry, watermark lag/stall, dedup hit rate, late event rate, unknown/finalization rate** và kiểm thử crash/replay.
11. Phân biệt **khôi phục state từ checkpoint** và **retention dữ liệu kiểm toán/decision lâu dài**.
12. Đánh giá tác động của TTL đối với accuracy, completeness, consistency, uniqueness và timeliness của dữ liệu downstream.

## 2. Tại sao kiểm soát luồng khác kiểm soát theo lô?

Trong một batch đã chốt, hệ thống có thể biết **tổng số bản ghi dự kiến** và kiểm tra sau khi toàn bộ input của batch được đóng. Trong streaming, từng sự kiện đến **không đồng thời**; trạng thái của một thực thể có thể thay đổi từ chưa biết đến đủ bằng chứng.

| Vấn đề | Batch được chốt | Stream liên tục |
|---|---|---|
| Phạm vi kiểm tra | Snapshot/partition hữu hạn | Sự kiện và khóa thực thể tiến triển liên tục |
| Khi nào có đủ dữ liệu? | Manifest/source close | Watermark, timer, source contract và deadline |
| Kết quả chưa hoàn chỉnh | Batch `UNKNOWN` hoặc chưa chốt | Per-key `PENDING/PROVISIONAL` |
| Trùng dữ liệu | So khóa trong snapshot | Dedup theo event ID/source offset trong thời gian lưu |
| Sự kiện đến muộn | Backfill snapshot/version | Late side output, state correction/retraction |
| Bộ nhớ xử lý | Có thể tính theo batch | Keyed state có thể tăng mãi nếu không TTL/cleanup |
| Khôi phục sau lỗi | Replay batch/snapshot | Checkpoint + replay offsets + idempotent sinks |
| Quan hệ thời gian | Thường xử lý sau kỳ | Event time vs processing time và watermark |

**Sự kiện đã nhận không đồng nghĩa nghiệp vụ đã hoàn tất.** Một luồng chỉ có event `ORDER_CREATED` không tự có đủ chứng cứ để nói đơn **không được thanh toán** khi hạn xử lý chưa qua. Ngược lại, một payment bị thiếu sau deadline + cửa sổ lateness có thể tạo `FAIL_MISSING_PAYMENT` **theo hợp đồng nguồn**, nhưng đây vẫn là kết luận theo giới hạn thông tin và policy, không phải khẳng định tuyệt đối rằng thanh toán ngoài đời chưa từng xảy ra.

### 2.1. Bốn loại trạng thái hay bị trộn làm một

| Loại state | Ví dụ | Lưu ở đâu, dùng làm gì |
|---|---|---|
| **Processing state** | Đã nhận ORDER; chờ PAYMENT; timer đã đăng ký | Keyed state của stream engine |
| **Quality state** | PENDING, PASS_PROVISIONAL, FAIL_AMOUNT, UNKNOWN | Rule engine/result store theo version |
| **Delivery/publication state** | NOT_PUBLISHED, PUBLISHED, RETRACTED, SUPERSEDED | Serving pointer/outbox/consumer |
| **Audit/recovery state** | Input event, old/new decision, reason, source offset | Append-only ledger, object store/CDC/snapshot |

Một order có thể có **quality=PASS** nhưng **publication=NOT_PUBLISHED** vì kết quả đang chờ giao downstream. Hoặc có **quality=FAIL_MISSING_PAYMENT ở version 1**, rồi nhận bằng chứng muộn và phát hành **decision version 2** theo quy trình correction. Không được xóa version 1 chỉ vì version 2 khác.

## 3. Event time, processing time và watermark

Ký hiệu:

- `event_at`: khi nghiệp vụ phát sinh sự kiện tại nguồn.
- `ingested_at`: khi message được hệ thống nhận/đọc.
- `processed_at`: khi operator thực thi logic.
- `watermark` \(W\): mốc event time mà hệ xử lý tin rằng các sự kiện cũ hơn mốc này **thường đã đến** theo chính sách/quan sát.
- `deadline`: giới hạn nghiệp vụ, ví dụ thời hạn thanh toán sau tạo đơn.
- `allowed_lateness`: biên chờ thêm cho các event đến lệch thứ tự.
- `state_cleanup_at`: mốc đủ điều kiện dọn dữ liệu khỏi keyed state, **khác** thời điểm chốt kết luận.

Một cấu hình minh họa:

\[
\mathrm{payment\_deadline}
=\mathrm{order\_event\_at}+10\ \text{phút}
\]

\[
\mathrm{finalize\_at}
=\mathrm{payment\_deadline}+5\ \text{phút}.
\]

Khi **watermark** tiến tới \(\mathrm{finalize\_at}\), hệ thống có thể chốt theo **hợp đồng hoàn tất nguồn**:

\[
W\ge\mathrm{finalize\_at}
\ \Longrightarrow\ 
\text{đủ điều kiện FINAL theo policy}.
\]

Đây là một **điều kiện vận hành**, không phải bằng chứng không thể xuất hiện event quá muộn. Nếu nguồn vẫn có thể đẩy sự kiện cũ sau watermark, cần **late-event handling** và quy trình điều chỉnh.

### 3.1. Ví dụ một order

Đơn **O104** được tạo lúc **10:02**:

| Mốc | Giá trị |
|---|---|
| Order event time | 10:02 |
| Payment deadline (10 phút) | **10:12** |
| Allowed lateness (5 phút) | 5 phút |
| Finalize when watermark reaches | **10:17** |
| Cleanup buffer minh họa (2 phút event-time) | 2 phút |
| Event-time cleanup target | **10:19** |

Một thanh toán có `event_at=10:09` là **trong hạn nghiệp vụ**. Nhưng nếu nó chỉ tới hệ thống lúc **10:21**, khi watermark **đã là 10:20**, event này **quá muộn so với cửa sổ cho phép**. Hệ thống không được giả vờ đã biết payment lúc 10:17. Nó cần một bản ghi **late evidence** và quyết định có điều chỉnh lại kết quả trước đó không.

### 3.2. Không dùng processing time thay cho event time

Giả sử payment event time là 10:09, ingestion time là 10:21:

- **Tính SLA thanh toán nghiệp vụ** từ `event_at`: 10:09 vẫn nằm trong 10 phút từ 10:02.
- **Tính trễ vận chuyển/ingest** từ `ingested_at - event_at`: 12 phút.
- **Tính có vượt watermark không**: 10:09 trước watermark 10:20, nên không thể nhập vô điều kiện vào kết quả đã FINAL.

Nếu đánh giá payment SLA bằng `ingested_at`, pipeline sẽ gán **trễ thanh toán** cho một giao dịch thực sự thanh toán đúng hạn nhưng **hệ thống nhận trễ**. Hai lỗi thuộc hai loại: **business timeliness** và **pipeline arrival timeliness**.

## 4. Watermark không phải đồng hồ treo tường

Trong nhiều stream engine, watermark có thể được sinh theo độ trễ event-time, đồng bộ giữa partitions/operators và được tác động bởi **idle partitions**. Không thể giả định:

\[
W=\text{wall-clock now}-5\text{ phút}
\]

trong mọi trường hợp. Một input partition im lặng có thể làm watermark toàn operator **kẹt lại**, kể cả khi đồng hồ đã sang ngày khác. Một partition tăng nhanh có thể làm sự kiện của partition chậm bị coi late nếu watermark strategy không phù hợp.

**Hai rủi ro đối nghịch:**

- Watermark **quá nhanh** → finalization sớm, sinh nhiều late events, thiếu bằng chứng, false `FAIL_MISSING`.
- Watermark **quá chậm** → giữ state lâu, `PENDING` tăng, dashboard không có số cuối, checkpoint phình.

Một watermark strategy phải dựa trên **phân phối event lateness, source behavior, skew giữa partitions, SLA, tác động nghiệp vụ và chính sách correction**.

### 4.1. Khi watermark không tiến

Không được kết luận `FAIL_MISSING_PAYMENT` chỉ vì **processing-time timeout** đã qua nếu policy đòi watermark xác nhận completeness. Có thể phát một sự kiện vận hành:

~~~text
quality_status = UNKNOWN
processing_status = STALLED_WATERMARK
reason = INPUT_PARTITION_IDLE_OR_UNAVAILABLE
action = ALERT / REVIEW / FAIL_CLOSED_PUBLICATION
~~~

Processing-time alarm có ích để phát hiện lỗi pipeline, nhưng **không được tự trình bày là chứng cứ order không có payment**.

### 4.2. Khác biệt giữa các engine

Thuật ngữ `watermark`, `window close`, `allowed lateness` và `state TTL` không có hành vi giống hệt giữa Apache Flink, Spark Structured Streaming, Kafka Streams hay operator tự viết. Một số TTL keyed state dựa trên **processing time** và có cơ chế cleanup không đảm bảo đúng ngay tại hạn; một số window/timer dùng **event-time**. Bài dùng **hợp đồng khái niệm** và ví dụ Java tự mô phỏng; khi triển khai thực phải kiểm chứng **API/version và runtime semantics** của engine đang dùng.

## 5. State machine cho kiểm tra một đơn hàng

Quy tắc minh họa:

- Nhận `ORDER_CREATED`: lưu `order_id`, `expected_amount`, `order_event_at`.
- Nhận `PAYMENT_CONFIRMED`: nối theo `order_id`, đối soát amount và thời hạn nghiệp vụ.
- Nếu payment **đến hợp lệ trước cửa sổ đóng**, có thể phát **kết quả tạm thời**.
- Khi watermark đến `order_event_at + 15 phút`, phát **FINAL** cho snapshot trạng thái quan sát.
- Payment đến sau watermark → **late side output**, không mutate FINAL âm thầm.
- Duplicate event ID → **dedup**, không tạo thanh toán hay penalty lần hai.

### 5.1. Các trạng thái

| Trạng thái | Ý nghĩa | Có phải kết quả cuối? |
|---|---|---|
| **PENDING** | Có ORDER, chưa có đủ evidence payment; còn trong cửa sổ | Không |
| **PASS_PROVISIONAL** | Payment match amount và đúng SLA, nhưng chưa qua watermark chốt | Không |
| **FAIL_AMOUNT_PROVISIONAL** | Payment amount lệch expected; chờ cửa sổ hết hoặc review | Không |
| **FAIL_PAYMENT_SLA_PROVISIONAL** | Payment event time sau deadline | Không |
| **PASS** | Đã FINAL theo watermark, payment đúng amount và đúng hạn | Có, theo policy/version |
| **FAIL_AMOUNT_MISMATCH** | FINAL: amount lệch | Có |
| **FAIL_PAYMENT_SLA** | FINAL: payment event time trễ nghiệp vụ | Có |
| **FAIL_MISSING_PAYMENT** | FINAL: chưa thấy payment đủ điều kiện trong cửa sổ | Có, nhưng có thể có late correction |
| **UNKNOWN** | Không đủ cơ sở kết luận: nguồn mất, timestamp bất thường, watermark không đáng tin | Không coi là PASS |
| **REVIEW_LATE** | Có evidence sau FINAL, cần điều tra/version mới | Trạng thái workflow, không ghi đè quyết định cũ |

**PENDING** là kết quả thiếu bằng chứng **tạm thời**, không phải một rule FAIL. **UNKNOWN** biểu thị không thể tin việc kiểm/nguồn; đôi khi PENDING quá SLA vận hành sẽ chuyển sang UNKNOWN để chặn publish.

### 5.2. Sơ đồ chuyển trạng thái

~~~mermaid
flowchart TD
    A["ORDER_CREATED đúng schema"] --> B["PENDING; đăng ký event-time timer"]
    B --> C{"PAYMENT trong cửa sổ, không trùng?"}
    C -- "Có" --> D{"Amount/SLA?"}
    D -- "Khớp và đúng hạn" --> E["PASS_PROVISIONAL"]
    D -- "Lệch amount" --> F["FAIL_AMOUNT_PROVISIONAL"]
    D -- "Trễ SLA nghiệp vụ" --> G["FAIL_PAYMENT_SLA_PROVISIONAL"]
    C -- "Chưa thấy" --> H{"Watermark >= order+15m?"}
    H -- "Chưa" --> B
    H -- "Đủ" --> I["FAIL_MISSING_PAYMENT (FINAL)"]
    E --> J{"Watermark >= order+15m?"}
    F --> J
    G --> J
    J -- "Chưa" --> K["Giữ provisional và state"]
    J -- "Đủ" --> L["Emit FINAL + lưu decision version"]
    I --> M["Retention/cleanup theo policy"]
    L --> M
    M --> N{"Late evidence?"}
    N -- "Có" --> O["Side output → review/correction version"]
    N -- "Không" --> P["Dọn join state theo timer/TTL"]
~~~

Sơ đồ trình bày **hợp đồng trường hợp thông thường**. Với thanh toán nhiều lần, hoàn tiền, hủy đơn, sửa order amount hoặc message `PAYMENT_REVERSED`, không thể chỉ giữ một payment; phải định nghĩa **event algebra, ordering, aggregation và state version** theo domain.

### 5.3. Tại sao có provisional?

Giả sử O101 thanh toán đúng lúc 10:04; hệ thống có thể hiển thị **PASS_PROVISIONAL** để phục vụ giám sát nhanh. Nhưng nếu policy cho phép **payment reversal** hoặc correction trong cửa sổ, kết quả đó có thể thay đổi. Khi watermark qua mốc 10:15, có thể chốt **PASS v1** theo tập evidence đã thấy.

Nếu dịch vụ yêu cầu **chỉ phát kết luận cuối**, có thể không công bố provisional ra downstream chính thức; chỉ giữ nó ở bảng trạng thái vận hành. Cần phân biệt **độ trễ mong muốn** và **rủi ro phải sửa số đã công bố**.

## 6. Mỗi loại state cần thời gian lưu khác nhau

Dùng một `TTL=30 phút` cho **mọi state** thường không đúng. Cần thiết kế retention dựa trên **đơn vị dữ liệu, mục đích, khả năng replay, cost và trách nhiệm kiểm toán**.

| Loại state | Khóa và ví dụ | Mục đích | Chính sách minh họa |
|---|---|---|---|
| **Join state** | `order_id → ORDER/PAYMENT` | Ghép sự kiện và chấm rule | Giữ qua deadline + lateness; cleanup sau FINAL |
| **Pending timer metadata** | `order_id → finalize_at` | Phát hiện khi đủ điều kiện chốt | Giữ đến timer xử lý, checkpoint/recovery đầy đủ |
| **Dedup index** | `(source,event_id)` | Ngăn cùng event gây hiệu ứng hai lần | 24 giờ **processing-time** trong ví dụ, theo replay horizon thực tế |
| **Final decision index** | `(tenant,order_id,version)` | Nhận diện late event và không lùi trạng thái | 7 ngày trong ví dụ hoặc bền vững lâu hơn theo nghiệp vụ |
| **Rule evaluation evidence** | `decision_id,rule_id,evidence_ref` | Giải thích lý do PASS/FAIL | Kho bền vững theo retention/chi phí được duyệt |
| **Audit/event ledger** | Input change, correction, approver, offsets | Truy vết, phục hồi, điều tra | Ví dụ 90 ngày+; **không bị chi phối bởi TTL keyed state** |
| **Checkpoint/savepoint** | State backend + offsets/timers | Restart và nâng cấp | Theo RPO/RTO, số checkpoint đủ khôi phục |
| **Serving/publication pointer** | `order_id → active_decision_version` | Kết quả authoritative hiện hành | Cập nhật version/compensation; không xóa chỉ vì join TTL |
| **Metrics aggregates** | `window/source/rule → count` | Giám sát và score | Theo dashboard/SLA/window/version; tránh giữ vô hạn |

**Các mốc 24 giờ, 7 ngày, 90 ngày chỉ là ví dụ đào tạo**, không phải chuẩn bắt buộc. Dữ liệu có nghĩa vụ pháp lý hoặc quyền riêng tư có thể cần retention khác; không áp dụng một TTL cho mọi quốc gia/nghiệp vụ.

### 6.1. Cleanup timer khác engine TTL

Một ví dụ cho O104:

\[
\mathrm{finalize\_at}=10{:}17
\]

và **buffer dọn state** 2 phút:

\[
\mathrm{eventTimeCleanupAt}=10{:}19.
\]

Đây là một **mốc event-time do ứng dụng tự tính**; timer chỉ fire khi **watermark** đạt mốc tương ứng. Nếu watermark đứng ở 10:11, 10:19 trên đồng hồ treo tường **không tự khiến event-time timer fire**.

Ngược lại, **processing-time state TTL** có thể hết hạn theo thời gian truy cập/cập nhật state, và cleanup có thể **lazy/best-effort** tùy engine. Nếu TTL dọn join state **trước khi event-time finalization timer fire**, hệ thống có thể mất order rồi ghi `PASS/FAIL` sai hoặc không có output.

**Nguyên tắc:** chọn event-time timer phục vụ **điều kiện kết luận**; dùng engine TTL như **hàng rào tài nguyên có kiểm soát**, không mặc định nó là đồng hồ nghiệp vụ.

### 6.2. Retention của dedup phải xét replay horizon

Nếu broker giữ message/replay trong **48 giờ** nhưng dedup state chỉ giữ **1 giờ**, sự kiện `PAYMENT_CONFIRMED` có thể được phát lại sau 2 giờ và bị tính như **event mới** khi event ID đã hết TTL.

Có thể giảm rủi ro bằng:

- Tăng dedup TTL phù hợp replay horizon/độ trễ redelivery.
- Dùng **consumer offset + checkpoint atomicity** theo semantics framework.
- Ghi **idempotency key ở sink bền vững** (`event_id`/`decision_id` unique).
- Thiết kế **event version/correction** riêng, không coi mọi message có order ID cũ là duplicate.
- Giám sát **duplicate beyond TTL** và xử lý review khi không còn đủ chứng cứ.

**Dedup 24 giờ trong ví dụ không đủ** nếu contract thật cho phép redelivery sau 72 giờ mà không có hàng rào khác.

## 7. Retention quá ngắn hoặc quá dài gây lỗi gì?

| Sai cấu hình | Hậu quả đối với DATA_QUALITY |
|---|---|
| Xóa ORDER state trước `finalize_at` | Payment tới đúng hạn nhưng không còn ORDER để join; false missing/orphan |
| Xóa timer khi checkpoint nhưng không restore | Nhiều order PENDING vĩnh viễn |
| Dọn dedup key trước replay horizon | Một payment bị đếm hai lần; phá uniqueness/tổng |
| Giữ FINAL không version và cho late overwrite | Lịch sử không tái lập, dashboard thay đổi âm thầm |
| Giữ PENDING vô hạn khi watermark stall | State store phình, timeliness suy giảm |
| Giữ toàn bộ raw PII trong state quá lâu | Rủi ro quyền riêng tư, attack surface và chi phí |
| Xóa audit cùng thời điểm state TTL | Không giải thích được tại sao một FAIL đã được công bố |
| Dùng wall-clock timeout làm business FAIL | Lỗi hạ tầng bị gán thành lỗi nghiệp vụ |
| Chỉ lưu state trong RAM, không checkpoint | Restart làm mất tiến độ và kết quả giữa chừng |
| Không có retention policy cho late side output | Không thể kiểm soát tỷ lệ bản sửa hồi tố |
| Không có version cho rule/TTL | Replay cùng input nhưng kết quả khác, không biết nguyên nhân |

Quản lý trạng thái là **bài toán chất lượng lẫn vận hành**: một TTL thấp có thể tiết kiệm bộ nhớ nhưng làm giảm accuracy; một TTL quá cao có thể cải thiện khả năng join nhưng khiến pipeline không đáp ứng SLA hoặc vượt ngân sách state store.

## 8. Bộ dữ liệu chính: 5 đơn, 10 lần giao sự kiện

Đặt toàn bộ thời gian theo **Asia/Ho_Chi_Minh**, ngày **2026-12-10**. `event_at` phản ánh nghiệp vụ, `ingested_at` là lúc sự kiện tới operator; `watermark_at_ingest` là **watermark đã biết ngay trước khi event được xử lý** trong ví dụ. Không suy watermark từ một timestamp cố định ở production.

### 8.1. Các ORDER

| Order | Event ID | Order event time | Expected amount (VND) | Payment deadline | Finalize at |
|---|---|---|---:|---|---|
| **O101** | ORD-101 | 10:00 | 120.000 | **10:10** | **10:15** |
| **O102** | ORD-102 | 10:01 | 200.000 | **10:11** | **10:16** |
| **O103** | ORD-103 | 10:03 | 180.000 | **10:13** | **10:18** |
| **O104** | ORD-104 | 10:02 | 90.000 | **10:12** | **10:17** |
| **O105** | ORD-105 | 10:04 | 150.000 | **10:14** | **10:19** |

### 8.2. Các PAYMENT và lặp message

| Event ID | Order | Payment event time | Ingested at | Amount (VND) | Ý nghĩa |
|---|---|---|---|---:|---|
| **PAY-101** | O101 | 10:04 | 10:04:40 | **120.000** | Match, đúng 4 phút |
| **PAY-105** | O105 | 10:07 | 10:07:50 | **140.000** | Sai amount 10.000 |
| **PAY-105** *(giao lại)* | O105 | 10:07 | 10:08:00 | **140.000** | **Duplicate event ID**, không phải payment mới |
| **PAY-102** | O102 | 10:15 | 10:16:10 | **200.000** | Amount khớp nhưng **trễ SLA nghiệp vụ 4 phút** |
| **PAY-104** | O104 | 10:09 | **10:21:00** | **90.000** | Đúng SLA nghiệp vụ nhưng **quá muộn so watermark** |

**O103 không có PAYMENT nào trong stream mẫu.** Payment của O104 có event time 10:09 (trong hạn 10:12) nhưng đến hệ xử lý khi watermark đã qua 10:20. Không được nhập nó như một payment đã có trước lúc chốt 10:17.

### 8.3. Timeline và watermark quan sát

~~~text
Event time (business):
10:00  O101 order ----- PAY-101(10:04) ------ deadline 10:10 - close 10:15
10:01  O102 order -------- deadline 10:11 ---- PAY-102(10:15) - close 10:16
10:02  O104 order ------- PAY-104(10:09) ---- deadline 10:12 - close 10:17
10:03  O103 order -------- deadline 10:13 ----------------------- close 10:18
10:04  O105 order --- PAY-105(10:07; amount mismatch) --- close 10:19

Processing/ingestion:
10:04:40  PAY-101 đến
10:07:50  PAY-105 đến
10:08:00  PAY-105 giao lặp
10:12:00  checkpoint T1, watermark = 10:12
10:16:10  PAY-102 đến (watermark tại arrival = 10:12)
10:20:00  checkpoint T2, watermark = 10:20
10:21:00  PAY-104 đến (watermark tại arrival = 10:20) → TOO_LATE
10:22:00  checkpoint T3, watermark = 10:20
~~~

### 8.4. Chốt qua ba checkpoint

| Order | T1: W=10:12 | T2: W=10:20 | T3: W=10:20, sau PAY-104 |
|---|---|---|---|
| O101 | **PASS_PROVISIONAL** | **PASS** | PASS |
| O102 | **PENDING** | **FAIL_PAYMENT_SLA** | FAIL_PAYMENT_SLA |
| O103 | **PENDING** | **FAIL_MISSING_PAYMENT** | FAIL_MISSING_PAYMENT |
| O104 | **PENDING** | **FAIL_MISSING_PAYMENT** | **FAIL_MISSING_PAYMENT + late evidence cần review** |
| O105 | **FAIL_AMOUNT_PROVISIONAL** | **FAIL_AMOUNT_MISMATCH** | FAIL_AMOUNT_MISMATCH |

Lý do T1:

- O101 và O105 đã có PAYMENT, nhưng watermark 10:12 **chưa đạt thời điểm đóng** 10:15/10:19 nên còn **provisional**.
- O102 chưa nhận PAYMENT ở processing checkpoint T1; deadline nghiệp vụ 10:11 đã qua, nhưng cửa sổ đánh giá **chưa chốt đến watermark 10:16** nên vẫn PENDING.
- O104 có payment event-time 10:09 trong thực tế của bộ mẫu, nhưng **message chưa tới** ở T1 và T2. Tại T2, kết luận hiện hành là FAIL_MISSING theo thông tin nhận trước mốc chốt.
- T3 nhận PAY-104 vượt watermark nên **không sửa lén** status đã FINAL; ghi review/correction event có lineage.

### 8.5. Tổng kết số lượng minh bạch

| Chỉ số | Giá trị mẫu |
|---|---:|
| Số order phân biệt | **5** |
| Số lần message đến operator (raw arrivals) | **10** |
| Số event ID phân biệt | **9** |
| Số bản giao trùng `PAY-105` | **1** |
| Số PAYMENT ID phân biệt | **4** |
| Số PAYMENT được nhận vào logic join chính | **3** |
| Số PAYMENT bị phân loại TOO_LATE | **1** |
| T1: số PENDING | **3** |
| T1: provisional conclusions | **2** |
| T2: số quyết định FINAL | **5** |
| T2: PASS | **1** |
| T2: FAIL_PAYMENT_SLA | **1** |
| T2: FAIL_AMOUNT_MISMATCH | **1** |
| T2: FAIL_MISSING_PAYMENT | **2** |
| T3: late evidence cần review | **1** |

**Không đồng nhất `số lần event đến` với `số đơn`** và không coi một duplicate message là một giao dịch thanh toán thứ hai.

## 9. Business timeliness và ingestion timeliness là hai phép kiểm riêng

Với O102:

\[
\mathrm{payment\_latency}_{business}
=10{:}15-10{:}01=\boxed{14\text{ phút}}.
\]

Giới hạn cho phép 10 phút, nên **FAIL_PAYMENT_SLA** dù message được operator chấp nhận trước khi watermark chốt O102 (10:16).

Với O104:

\[
\mathrm{payment\_latency}_{business}
=10{:}09-10{:}02=\boxed{7\text{ phút}}.
\]

Nếu chứng cứ sự kiện là thật, payment xảy ra **đúng hạn nghiệp vụ**. Nhưng ingest delay:

\[
\mathrm{ingestion\_latency}
=10{:}21-10{:}09=\boxed{12\text{ phút}}.
\]

Payment đến **sau watermark** 10:20, nên operator route `TOO_LATE`. Hai dimension/metric khác nhau:

- `business_payment_sla`: thuộc **tính kịp thời nghiệp vụ** của thanh toán.
- `pipeline_arrival_lateness`: thuộc **tính kịp thời cung cấp dữ liệu**.
- `state_completeness_as_of_watermark`: phản ánh **độ đầy đủ theo phạm vi/chính sách ở thời điểm chốt**.

Sau review, nếu xác nhận PAY-104 hợp lệ, có thể tạo **decision v2** cải chính O104, nhưng vẫn giữ **decision v1 FAIL_MISSING** và sự kiện đã tới trễ để giải thích ảnh hưởng vào báo cáo trước đó.

## 10. Rule dependency: không biến một lỗi nguồn thành nhiều FAIL giả

Nếu ORDER không có `order_id`, không thể dùng nó để join PAYMENT hoặc dedup theo entity. Nếu `event_at` thiếu hoặc không đáng tin, không thể chấm payment SLA bằng event time. Nếu amount của order hoặc payment là NULL, **AMOUNT_MATCH** có thể phải `NOT_EVALUATED`, không mặc định FAIL (trừ khi chính rule completeness đang kiểm NULL).

| Rule | Điều kiện tiên quyết | Nếu thiếu |
|---|---|---|
| **EVENT_ID_PRESENT** | Message có event ID | FAIL của rule completeness |
| **EVENT_ID_UNIQUE_WITHIN_HORIZON** | Event ID đáng tin và dedup state còn hiệu lực | UNKNOWN hoặc review khi ngoài retention |
| **ORDER_ID_PRESENT** | Có khóa đối tượng | FAIL của rule completeness |
| **ORDER_PAYMENT_JOIN** | Có order key và policy thời gian đủ điều kiện | PENDING/UNKNOWN trước lúc chốt |
| **AMOUNT_MATCH** | Có order/payment amount hợp lệ | NOT_EVALUATED khi không đủ đầu vào |
| **PAYMENT_SLA** | Event times hợp lệ và ORDER/PAYMENT đã match | NOT_EVALUATED/UNKNOWN khi không thể tính |
| **ORDER_UNIQUENESS** | Có business key/source namespace | FAIL nếu tìm thấy trùng thực sự |
| **FRESHNESS** | Có event_at, ingested_at và timezone đáng tin | UNKNOWN khi timestamp mất độ tin cậy |

Chất lượng của một record cần được diễn giải **theo tập rule có thể đánh giá**, kèm `evaluation_coverage`. Đừng gọi một order PENDING là **đạt 100%** chỉ vì ba rule đơn giản kiểm schema đã PASS.

## 11. Khi nào cần lưu trạng thái dù đã FINAL?

Sau khi kết luận O104 `FAIL_MISSING_PAYMENT` tại watermark 10:20, hệ thống có thể dọn **payload join** để tiết kiệm bộ nhớ. Nhưng cần giữ tối thiểu:

~~~text
order_id=O104
decision_id=O104:quality:v1
decision_version=1
quality_status=FAIL_MISSING_PAYMENT
order_event_at=2026-12-10T10:02+07:00
business_deadline=2026-12-10T10:12+07:00
closed_by_watermark=2026-12-10T10:20+07:00
policy_version=ORDER_PAYMENT_DQ_V1
source_offsets=...
input_snapshot_or_event_refs=...
result_recorded_at=...
publication_status=...
~~~

Khi PAY-104 đến lúc 10:21, một **finalized-decision index** giúp nhận ra đây là evidence cho order đã chốt. Nếu index đã hết TTL, hệ thống vẫn phải có khả năng tìm thông tin trong **durable decision ledger**, hoặc đưa event vào **UNKNOWN_ORPHAN / REVIEW**, không tự tạo ORDER khác có cùng ID.

**State cleanup là chuyện quản lý tài nguyên; retention dữ liệu gốc/quyết định là chuyện khả năng kiểm toán và phục hồi.** Hai chính sách phải tách biệt.
## 12. PostgreSQL: mô phỏng một luồng có arrival time và watermark

Các câu SQL bên dưới chạy trong **một session PostgreSQL**, dùng **TEMP TABLE/VIEW**; không ghi dữ liệu production. PostgreSQL ở đây là công cụ **mô phỏng snapshot-as-of của stream**, không phải tự nhiên trở thành stream processor có event-time timers hoặc watermark engine. Việc gắn `watermark_at_ingest` vào dữ liệu minh họa giúp diễn đạt **trạng thái watermark khi từng message đến**; trên Flink/Kafka Streams/Spark, watermark và state timers có semantics riêng cần kiểm chứng.

### 12.1. Bảng các lần giao sự kiện

~~~sql
CREATE TEMP TABLE dq_demo_stream_arrivals (
    arrival_seq BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    event_id TEXT NOT NULL,
    event_kind TEXT NOT NULL
        CHECK (event_kind IN ('ORDER','PAYMENT')),
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    watermark_at_ingest TIMESTAMPTZ NOT NULL,
    amount_vnd BIGINT NOT NULL,
    CHECK (amount_vnd > 0)
);

INSERT INTO dq_demo_stream_arrivals
    (event_id,event_kind,order_id,event_at,
     ingested_at,watermark_at_ingest,amount_vnd)
VALUES
-- Năm ORDER, theo thứ tự thực tế tới operator.
('ORD-101','ORDER','O101',
 '2026-12-10 10:00:00+07',
 '2026-12-10 10:00:30+07',
 '2026-12-10 09:55:00+07',120000),

('ORD-102','ORDER','O102',
 '2026-12-10 10:01:00+07',
 '2026-12-10 10:01:15+07',
 '2026-12-10 09:55:00+07',200000),

('ORD-104','ORDER','O104',
 '2026-12-10 10:02:00+07',
 '2026-12-10 10:02:20+07',
 '2026-12-10 09:55:00+07',90000),

('ORD-103','ORDER','O103',
 '2026-12-10 10:03:00+07',
 '2026-12-10 10:03:30+07',
 '2026-12-10 10:00:00+07',180000),

('ORD-105','ORDER','O105',
 '2026-12-10 10:04:00+07',
 '2026-12-10 10:04:30+07',
 '2026-12-10 10:00:00+07',150000),

-- Thanh toán đúng hạn và khớp amount.
('PAY-101','PAYMENT','O101',
 '2026-12-10 10:04:00+07',
 '2026-12-10 10:04:40+07',
 '2026-12-10 10:00:00+07',120000),

-- Thanh toán sai amount, dù đến trong cửa sổ.
('PAY-105','PAYMENT','O105',
 '2026-12-10 10:07:00+07',
 '2026-12-10 10:07:50+07',
 '2026-12-10 10:04:00+07',140000),

-- Redelivery cùng event ID và payload nghiệp vụ.
('PAY-105','PAYMENT','O105',
 '2026-12-10 10:07:00+07',
 '2026-12-10 10:08:00+07',
 '2026-12-10 10:04:00+07',140000),

-- Đến trước watermark finalization nhưng trễ SLA.
('PAY-102','PAYMENT','O102',
 '2026-12-10 10:15:00+07',
 '2026-12-10 10:16:10+07',
 '2026-12-10 10:12:00+07',200000),

-- Đến SAU khi watermark đã qua 10:20:
-- event time 10:09 < watermark_at_ingest 10:20.
('PAY-104','PAYMENT','O104',
 '2026-12-10 10:09:00+07',
 '2026-12-10 10:21:00+07',
 '2026-12-10 10:20:00+07',90000);
~~~

Bảng có **10 lần message tới** nhưng **9 event ID riêng**, vì `PAY-105` được giao hai lần. Không đặt `UNIQUE(event_id)` ở lớp raw arrivals, vì nếu từ chối bản giao lại ngay từ landing thì dashboard sẽ **mất số liệu về trùng message**. Lớp xử lý có dedup state riêng, còn raw giữ cả hai delivery.

### 12.2. Kiểm dữ liệu trùng và khả năng event ID collision

~~~sql
SELECT
    event_id,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT (
        event_kind,order_id,event_at,amount_vnd
    )) AS distinct_business_payloads
FROM dq_demo_stream_arrivals
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY event_id;
~~~

Kết quả:

| event_id | deliveries | distinct_business_payloads |
|---|---:|---:|
| **PAY-105** | **2** | **1** |

`distinct_business_payloads=1` cho thấy đây là **redelivery của cùng nội dung nghiệp vụ** trong dataset mẫu. Nếu cùng `event_id` nhưng **payload khác**, không bỏ một bản tùy tiện: phải coi là **ID collision/source corruption**, giữ evidence và báo `CONFLICT`. Trong hệ thống nhiều source/tenant, khóa dedup nên là `(source,tenant,event_id)` hoặc namespace có contract, không mặc định ID duy nhất toàn công ty.

### 12.3. Phát hiện event đã quá watermark khi đến

~~~sql
SELECT
    event_id,order_id,event_kind,
    event_at,ingested_at,watermark_at_ingest,
    EXTRACT(
        EPOCH FROM (ingested_at-event_at)
    ) / 60.0 AS ingestion_delay_minutes
FROM dq_demo_stream_arrivals
WHERE event_kind='PAYMENT'
  AND event_at < watermark_at_ingest
ORDER BY ingested_at;
~~~

Chỉ có `PAY-104`: event time **10:09**, watermark khi đến **10:20**, ingestion delay **12 phút**. Không tự kết luận `PAYMENT_SLA=FAIL` vì business event time vẫn trong hạn; đây là **TOO_LATE_FOR_MAIN_EVALUATION**, cần late side output.

**So sánh ranh giới:** bài định nghĩa event `event_at < watermark_at_ingest` là late; event đúng bằng watermark được chấp nhận. Trong stream engine thật, quy tắc **inclusive/exclusive boundary** phải theo API và policy đang dùng. Những ca sát ranh giới cần có unit test riêng.

## 13. PostgreSQL: ba checkpoint và trạng thái từng order

Tạo ba checkpoint:

| Checkpoint | Thời điểm đã nhận đến | Watermark | Mục đích |
|---|---|---|---|
| **T1** | 10:12 | 10:12 | Đang có pending/provisional |
| **T2** | 10:20 | 10:20 | Đủ chốt cả năm đơn |
| **T3** | 10:22 | 10:20 | Đã nhận PAY-104 quá muộn |

Một quan trọng: thanh toán `PAY-102` được nhận khi watermark **10:12**, nên nó **được logic chính chấp nhận** dù ở thời điểm checkpoint T2 watermark đã tiến đến 10:20. Không được lấy watermark **hiện tại** để loại bỏ hồi tố mọi event có event time cũ hơn; phải dùng **trạng thái watermark tại lúc event được xử lý**.

### 13.1. View tính trạng thái theo checkpoint

~~~sql
CREATE TEMP VIEW dq_demo_stream_status_by_checkpoint AS
WITH checkpoints AS (
    SELECT
        checkpoint_name,
        as_of_ingest::TIMESTAMPTZ AS as_of_ingest,
        watermark_at::TIMESTAMPTZ AS watermark_at
    FROM (
        VALUES
        (
            'T1',
            '2026-12-10 10:12:00+07',
            '2026-12-10 10:12:00+07'
        ),
        (
            'T2',
            '2026-12-10 10:20:00+07',
            '2026-12-10 10:20:00+07'
        ),
        (
            'T3',
            '2026-12-10 10:22:00+07',
            '2026-12-10 10:20:00+07'
        )
    ) AS input(
        checkpoint_name,as_of_ingest,watermark_at
    )
),
visible AS (
    SELECT
        cp.checkpoint_name,
        cp.watermark_at,
        a.arrival_seq,a.event_id,a.event_kind,
        a.order_id,a.event_at,a.ingested_at,
        a.watermark_at_ingest,a.amount_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY cp.checkpoint_name,a.event_id
            ORDER BY a.ingested_at,a.arrival_seq
        ) AS event_delivery_rank
    FROM checkpoints AS cp
    JOIN dq_demo_stream_arrivals AS a
      ON a.ingested_at <= cp.as_of_ingest
),
dedup AS (
    SELECT *
    FROM visible
    WHERE event_delivery_rank=1
),
order_events AS (
    SELECT
        checkpoint_name,watermark_at,order_id,
        event_at AS order_at,
        amount_vnd AS expected_amount
    FROM dedup
    WHERE event_kind='ORDER'
),
accepted_payments AS (
    SELECT *
    FROM dedup
    WHERE event_kind='PAYMENT'
      AND event_at >= watermark_at_ingest
),
payment_per_order AS (
    SELECT
        checkpoint_name,order_id,
        COUNT(*) AS payment_count,
        MIN(event_at) AS paid_at,
        MIN(amount_vnd) AS paid_amount
    FROM accepted_payments
    GROUP BY checkpoint_name,order_id
)
SELECT
    o.checkpoint_name,
    o.watermark_at,
    o.order_id,
    o.order_at,
    o.expected_amount,
    o.order_at + INTERVAL '10 minutes'
        AS payment_deadline,
    o.order_at + INTERVAL '15 minutes'
        AS finalize_at,
    COALESCE(p.payment_count,0) AS payment_count,
    p.paid_at,p.paid_amount,
    CASE
        WHEN COALESCE(p.payment_count,0) > 1
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_MULTIPLE_PAYMENTS'
            ELSE 'FAIL_MULTIPLE_PAYMENTS_PROVISIONAL'
        END

        WHEN p.payment_count=1
         AND p.paid_amount IS DISTINCT FROM
             o.expected_amount
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_AMOUNT_MISMATCH'
            ELSE 'FAIL_AMOUNT_PROVISIONAL'
        END

        WHEN p.payment_count=1
         AND p.paid_at < o.order_at
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_EVENT_ORDER'
            ELSE 'FAIL_EVENT_ORDER_PROVISIONAL'
        END

        WHEN p.payment_count=1
         AND p.paid_at >
             o.order_at+INTERVAL '10 minutes'
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_PAYMENT_SLA'
            ELSE 'FAIL_PAYMENT_SLA_PROVISIONAL'
        END

        WHEN p.payment_count=1
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'PASS'
            ELSE 'PASS_PROVISIONAL'
        END

        WHEN o.watermark_at >=
             o.order_at+INTERVAL '15 minutes'
            THEN 'FAIL_MISSING_PAYMENT'
        ELSE 'PENDING'
    END AS quality_status
FROM order_events AS o
LEFT JOIN payment_per_order AS p
  ON p.checkpoint_name=o.checkpoint_name
 AND p.order_id=o.order_id;
~~~

**Phạm vi mô phỏng:** mỗi order có đúng **một ORDER event**, một payment logic tối đa trong các case thực tế, duplicate có **cùng event ID**. Nhánh `FAIL_MULTIPLE_PAYMENTS` phòng trường hợp xuất hiện hai payment ID khác nhau, nhưng production cần policy về **partial payment, refund, payment retry, amount sum, event revisions**. Đồng thời, mô phỏng SQL snapshot không thể thay thế tính đúng của timers/checkpoint một runtime streaming thực.

### 13.2. Kiểm kết quả chi tiết

~~~sql
SELECT
    checkpoint_name,order_id,
    payment_count,quality_status
FROM dq_demo_stream_status_by_checkpoint
ORDER BY checkpoint_name,order_id;
~~~

Kết quả dự kiến:

| Checkpoint | O101 | O102 | O103 | O104 | O105 |
|---|---|---|---|---|---|
| **T1** | PASS_PROVISIONAL | PENDING | PENDING | PENDING | FAIL_AMOUNT_PROVISIONAL |
| **T2** | PASS | FAIL_PAYMENT_SLA | FAIL_MISSING_PAYMENT | FAIL_MISSING_PAYMENT | FAIL_AMOUNT_MISMATCH |
| **T3** | PASS | FAIL_PAYMENT_SLA | FAIL_MISSING_PAYMENT | FAIL_MISSING_PAYMENT | FAIL_AMOUNT_MISMATCH |

Ở T3, `PAY-104` đã được **nhìn thấy trong raw arrivals**, nhưng không được cho vào `accepted_payments`, vì nó đã tới **sau watermark**. Muốn xem bằng chứng này, đọc **late side output** thay vì sửa kết quả của query chính.

### 13.3. Tổng hợp trạng thái theo checkpoint

~~~sql
SELECT
    checkpoint_name,
    quality_status,
    COUNT(*) AS order_count
FROM dq_demo_stream_status_by_checkpoint
GROUP BY checkpoint_name,quality_status
ORDER BY checkpoint_name,quality_status;
~~~

Các tổng:

| Checkpoint | PENDING | Provisional outcomes | FINAL outcomes |
|---|---:|---:|---:|
| T1 | **3** | **2** | **0** |
| T2 | 0 | 0 | **5** |
| T3 | 0 | 0 | **5** |

Tại T2 và T3, trong 5 FINAL có **1 PASS** và **4 FAIL** theo policy. Đó là tỷ lệ `PASS/FINAL = 1/5 = 20%` trên **bộ đơn mô phỏng**, không phải tỷ lệ thanh toán đúng hạn của hệ thống thật.

### 13.4. Phân biệt duplicate delivery và duplicate payment

Nếu thấy `PAY-105` được giao hai lần:

- **Duplicate delivery:** cùng `event_id`, cùng payload, nên chỉ một payment logic đi vào state.
- **Two distinct payments:** hai `event_id` khác nhau cùng `order_id`; có thể là sai trùng thanh toán, hoặc **partial payments hợp lệ**, cần business contract để quyết định.
- **Conflicting event ID:** cùng `event_id` nhưng payload khác, không thể silent dedup.

**Dedup key theo transport event không thay thế business uniqueness.** Một lần retry payment có thể được phát thành event ID mới nhưng vẫn là cùng `payment_transaction_id`; muốn dedup chính xác cần định danh nghiệp vụ thích hợp, không chỉ ID của message broker.

## 14. PostgreSQL: lưu quyết định FINAL cùng sự kiện outbox

Trong thực tế, việc ghi `quality_decision` và phát tín hiệu tới downstream phải có **atomicity trong một database** và **idempotency ở consumer**. Ví dụ này ghi một **decision v1** cho từng order ở checkpoint T2, cùng **outbox record** trong một transaction PostgreSQL.

~~~sql
CREATE TEMP TABLE dq_demo_final_decisions (
    order_id TEXT NOT NULL,
    decision_version INTEGER NOT NULL
        CHECK (decision_version>=1),
    quality_status TEXT NOT NULL
        CHECK (quality_status IN (
            'PASS','FAIL_PAYMENT_SLA',
            'FAIL_AMOUNT_MISMATCH',
            'FAIL_MISSING_PAYMENT',
            'FAIL_MULTIPLE_PAYMENTS','FAIL_EVENT_ORDER'
        )),
    finalized_at_watermark TIMESTAMPTZ NOT NULL,
    policy_version TEXT NOT NULL,
    reference_checkpoint TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    PRIMARY KEY (order_id,decision_version)
);

CREATE TEMP TABLE dq_demo_decision_outbox (
    event_key TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    decision_version INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    delivered_at TIMESTAMPTZ,
    FOREIGN KEY (order_id,decision_version)
        REFERENCES dq_demo_final_decisions
            (order_id,decision_version)
);

BEGIN;

INSERT INTO dq_demo_final_decisions (
    order_id,decision_version,quality_status,
    finalized_at_watermark,policy_version,
    reference_checkpoint
)
SELECT
    order_id,1,quality_status,
    watermark_at,'ORDER_PAYMENT_DQ_V1','T2'
FROM dq_demo_stream_status_by_checkpoint
WHERE checkpoint_name='T2'
  AND (
      quality_status='PASS'
      OR quality_status LIKE 'FAIL_%'
  );

-- Cùng transaction với quyết định FINAL ở trên.
INSERT INTO dq_demo_decision_outbox (
    event_key,order_id,decision_version,
    event_type,payload
)
SELECT
    'QUALITY_DECISION|' || order_id || '|v1',
    order_id,decision_version,
    'QUALITY_DECISION_FINALIZED',
    jsonb_build_object(
        'order_id',order_id,
        'decision_version',decision_version,
        'quality_status',quality_status,
        'policy_version',policy_version,
        'finalized_at_watermark',
            finalized_at_watermark
    )
FROM dq_demo_final_decisions
WHERE reference_checkpoint='T2';

COMMIT;
~~~

Kết quả:

- **5 final-decision records** với `decision_version=1`.
- **5 outbox records** có `delivered_at=NULL` cho đến khi relay/consumer xác nhận.
- Không có update nào lên raw arrivals.
- Một client đọc decision store thấy trạng thái sau COMMIT; event delivery bên ngoài DB có thể tới sau.

**Giới hạn rõ ràng:** ví dụ giả định chỉ chạy một lần, dữ liệu trong một session; nếu chạy lại nguyên INSERT, khóa PK sẽ **báo trùng**. Production cần `request_id` ổn định, payload hash, conflict detection, compare-and-swap trên decision version và retry trả kết quả đã commit; **không** tự động `ON CONFLICT DO NOTHING` rồi tuyên bố thành công nếu payload đã đổi.

Nếu việc tính trạng thái dựa trên DB khác hoặc state store khác, transaction ở đây chỉ bảo vệ **decision/outbox trong PostgreSQL**; không tạo atomic commit tuyệt đối với checkpoint của stream engine. Cần **transactional sink/checkpoint integration, idempotent upserts hoặc externalized exactly-once pattern** phù hợp hệ thống cụ thể.

### 14.1. Kiểm tra reconciliation

~~~sql
SELECT
    (SELECT COUNT(*)
     FROM dq_demo_final_decisions)
        AS final_decision_rows,

    (SELECT COUNT(*)
     FROM dq_demo_decision_outbox)
        AS outbox_rows,

    (SELECT COUNT(*)
     FROM dq_demo_final_decisions
     WHERE quality_status='PASS')
        AS pass_rows,

    (SELECT COUNT(*)
     FROM dq_demo_final_decisions
     WHERE quality_status LIKE 'FAIL_%')
        AS fail_rows;
~~~

Kết quả: **5 decisions, 5 outbox events, 1 PASS, 4 FAIL**.

Đừng biến `outbox_rows=5` thành `consumer_processed_rows=5`. Event chỉ được coi là giao thành công sau khi có **delivery evidence** hoặc consumer acknowledgment theo contract.

## 15. PostgreSQL: ghi sự kiện đến muộn mà không ghi đè FINAL

Một late event có thể là **bằng chứng mới**, không phải bản ghi không hợp lệ về nghiệp vụ. Cần bảo toàn nó cùng thời điểm nhận và watermark để reviewer phân biệt **business timeliness** với **data arrival timeliness**.

~~~sql
CREATE TEMP TABLE dq_demo_late_evidence (
    event_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    watermark_at_ingest TIMESTAMPTZ NOT NULL,
    amount_vnd BIGINT NOT NULL,
    prior_decision_status TEXT,
    reason_code TEXT NOT NULL,
    review_status TEXT NOT NULL
        CHECK (review_status IN (
            'PENDING_REVIEW','CONFIRMED',
            'REJECTED','SUPERSEDED'
        ))
);

INSERT INTO dq_demo_late_evidence (
    event_id,order_id,event_at,ingested_at,
    watermark_at_ingest,amount_vnd,
    prior_decision_status,reason_code,review_status
)
SELECT
    e.event_id,e.order_id,e.event_at,e.ingested_at,
    e.watermark_at_ingest,e.amount_vnd,
    d.quality_status,
    'EVENT_TIME_BEFORE_WATERMARK',
    'PENDING_REVIEW'
FROM dq_demo_stream_arrivals AS e
LEFT JOIN dq_demo_final_decisions AS d
  ON d.order_id=e.order_id
 AND d.decision_version=1
WHERE e.event_kind='PAYMENT'
  AND e.event_at < e.watermark_at_ingest;
~~~

Kết quả:

| event_id | order_id | prior_decision_status | review_status |
|---|---|---|---|
| **PAY-104** | **O104** | **FAIL_MISSING_PAYMENT** | **PENDING_REVIEW** |

Sau khi xác minh nguồn, reviewer có thể tạo **decision v2** với reason `LATE_EVIDENCE_CONFIRMED`, tham chiếu quyết định v1 và `PAY-104`. Nếu điều chỉnh dẫn tới `PASS`, cần **outbox/correction event** và xem lại báo cáo đã dùng v1. **Không UPDATE trực tiếp quality_status của decision v1**: nó đúng theo mốc quan sát T2 và policy lúc đó.

### 15.1. Vì sao không kéo dài cửa sổ vô hạn?

Nếu cứ reopen một state cũ bất kỳ khi gặp payment quá muộn, hệ thống có thể:

- Phải giữ keyed state vô hạn.
- Không biết lúc nào report có thể chốt.
- Sửa hàng loạt metrics cũ và phá reproducibility.
- Nhận event không hợp lệ hoặc duplicate từ một replay dài ngày.
- Tạo chi phí correction và audit không giới hạn.

Lối đi bền vững hơn là **operational finality theo một watermark contract rõ**, cộng với **late-evidence review và versioned correction** cho trường hợp ngoại lệ đáng xử lý.

## 16. Thiết kế cleanup theo event-time timer và retention an toàn

Với mỗi order:

\[
\mathrm{cleanupTarget}
=\mathrm{orderAt}+10m+5m+2m
=\mathrm{orderAt}+17m.
\]

| Order | Finalize when W >= | Cleanup target when W >= |
|---|---|---|
| O101 | **10:15** | **10:17** |
| O102 | **10:16** | **10:18** |
| O103 | **10:18** | **10:20** |
| O104 | **10:17** | **10:19** |
| O105 | **10:19** | **10:21** |

Tại T2, watermark đạt **10:20** nên đủ thời gian **chốt cả năm**. Theo công thức timer, **join-state payload O101/O102/O103/O104** đã có thể dọn (sau khi output/decision được checkpoint/ghi bền vững). **O105** còn có thể giữ qua `cleanupTarget=10:21` dù đã FINAL.

Đây là phép tính **event-time cleanup target**, **không phải phép lập trình engine TTL built-in**. Trong một số engine, muốn xóa theo event time phải **đăng ký timer và clear state** rõ ràng; TTL built-in chỉ chạy theo processing time hoặc cleanup không bảo đảm ngay tại mốc. Cần thử thực tế với engine/version đang triển khai.

### 16.1. Khi nào không nên dọn cả keyed state?

Nếu nghiệp vụ có **refund/chargeback trong 30 ngày**, việc dọn mọi thông tin order sau 17 phút sẽ không đủ để đánh giá những rule liên quan đến lifecycle thanh toán. Nên tách state:

- **Join state ngắn hạn** cho kiểm tra payment ban đầu.
- **Lifecycle/payment status state dài hơn** cho refund/chargeback.
- **Durable ledger** cho quyết định/audit.
- **Dedup state** theo replay horizon của từng event type.
- **Reference/enrichment cache** theo TTL của dữ liệu tham chiếu, không theo payment deadline.

Thời gian lưu của từng loại state phải bám **cửa sổ rule cần dữ liệu**, không copy nguyên một con số TTL từ dashboard cấu hình khác.

### 16.2. Mốc giữ state để hỗ trợ missing detection

Nếu cleanup được đặt:

\[
\mathrm{cleanupAt}<\mathrm{finalizeAt},
\]

timer chốt có thể fire khi ORDER state đã mất. Nếu không lưu order time/expected amount trong một nơi đủ bền, hệ thống không thể biết cần phát `FAIL_MISSING_PAYMENT` cho order nào. Nên đảm bảo:

\[
\boxed{
\mathrm{cleanupAt}
\ \ge\
\mathrm{finalizeAt}
+\mathrm{requiredFlush/CheckpointMargin}
}
\]

ở mức thiết kế, **và** không dựa vào engine TTL best-effort làm điều kiện kích hoạt business result. Buffer phải được định lượng theo latency, checkpoint semantics, workload và hậu quả sự cố, không có giá trị chuẩn chung là 2 phút.

## 17. Quản lý khôi phục sau crash, checkpoint và replay

Một stateful stream operator phải trả lời:

- Nếu process chết sau khi đã nhận PAYMENT nhưng trước khi ghi kết quả, state có được restore đúng không?
- Nếu checkpoint đã hoàn tất nhưng sink chưa commit, replay có nhân đôi decision không?
- Nếu timer đã được đăng ký rồi process restart, timer có được phục hồi?
- Nếu input partition được đọc lại từ offset cũ, `event_id` có còn trong dedup state/ledger?
- Nếu policy version hoặc schema thay đổi giữa lúc một order đang PENDING, state cũ được migrate hoặc đánh UNKNOWN thế nào?

### 17.1. Checkpoint không thay thế audit

**Checkpoint** chứa state backend, offsets/timers hoặc thông tin phục hồi operator tùy engine. Nó phục vụ **restart và consistency của pipeline**. Checkpoint có retention hữu hạn và có thể bị dọn sau các lần deploy.

**Audit ledger** chứa raw event, status transitions, evidence, source offsets, quyết định/version và correction. Nó phục vụ **giải thích, điều tra và tái lập kết quả đã công bố**. Không thể trả lời một yêu cầu kiểm toán sáu tháng sau bằng cách hy vọng checkpoint sáu tháng trước vẫn còn.

### 17.2. Phân biệt các mức đảm bảo

| Mức | Ý nghĩa | Rủi ro còn lại |
|---|---|---|
| **At-most-once** | Có thể bỏ lỡ xử lý khi crash | Thiếu sự kiện/decision |
| **At-least-once** | Sự kiện có thể được xử lý lại | Cần dedup/idempotent effects |
| **Exactly-once state processing** | Engine nhất quán state/checkpoint trong phạm vi đảm bảo của nó | Sink bên ngoài có thể vẫn nhận duplicate |
| **Effectively-once business outcome** | Replays cho ra một tác động business nhờ idempotency/version | Cần contract/key và kiểm thử downstream |

Không công bố **“end-to-end exactly-once”** chỉ vì stream framework có checkpoint. Nếu sink là PostgreSQL/HTTP/payment API, phải xác minh **transactional connector, uniqueness, outbox/inbox, retries và commit coordination**.

### 17.3. Retry cùng event có thể đến sau TTL

Giả sử `PAY-101` được broker phát lại sau 2 ngày trong khi dedup TTL chỉ 24 giờ:

- State có thể không còn `event_id=PAY-101`.
- Nhưng **decision v1 của O101 đã tồn tại** ở durable ledger.
- Pipeline phải **không tạo lại payment/decision v1**; dùng khóa bền vững hoặc route replay vào review.
- Nếu replay là một lần backfill chủ đích, chạy với `replay_run_id`, `policy_version` và cô lập sink/version; không hòa lẫn như live input mới.

Vì vậy TTL state và idempotency bền vững phải bổ trợ nhau, không thể chọn TTL “vừa đủ” chỉ theo tốc độ message bình thường.

## 18. State store partitioning, memory và độ lệch khóa

Quy mô state thường phụ thuộc vào:

\[
\mathrm{stateKeys}
\approx
\mathrm{arrivalRate}\times
\mathrm{meanRetentionDuration}
\]

(ước lượng thô khi tốc độ ổn định, mỗi record cần một keyed state; **không phải công thức chính xác** cho nhiều loại event/khóa hoặc state backend có tombstones).

Ví dụ có **1.000 order/phút** và trung bình join state tồn tại **17 phút**, số order state đồng thời có thể xấp xỉ **17.000**, trước khi cộng payment buffers, dedup IDs, timers, index và overhead. Nếu tăng retention từ 17 lên 60 phút, xấp xỉ thành **60.000** order states theo cùng giả định.

Cần giám sát:

- **Key cardinality** theo source/partition và theo tenant.
- **Hot keys**: một ID được gửi rất nhiều events hoặc join fan-out.
- **State bytes, heap/off-heap, RocksDB disk**, tùy engine.
- **Checkpoint duration/size**, restore latency và lỗi deserialize state.
- **Expiry vs eviction**: có state bị dọn theo policy hay bị loại vì thiếu tài nguyên?
- **Watermark skew và idle sources**: partition chậm giữ nhiều timers.
- **State cleanup effectiveness**: các key đã final nhưng vẫn lưu.
- **Reference cache TTL**: dữ liệu tham chiếu hết hiệu lực nhưng vẫn được dùng để chấm.

**Không dùng cơ chế eviction không kiểm soát** như một cách tối ưu bộ nhớ: nếu key bị xóa trước khi kết luận được ghi, kết quả kiểm tra có thể biến mất hoặc sai.

## 19. Kiểm soát nguồn trễ, orphan payment và timestamp không đáng tin

Ví dụ đơn giản có ORDER tới trước PAYMENT, nhưng production không được mặc định luôn vậy.

### 19.1. Payment đến trước ORDER

Nếu payment `P301` đến trước `ORDER O301`, có thể cần lưu một **payment buffer** theo `order_id` hoặc `payment_reference`. Buffer cũng có TTL/timer, source offset và reason. Nếu ORDER không đến sau giới hạn, **không tự gán payment cho order gần nhất**; đưa `ORPHAN_PAYMENT/UNKNOWN` vào review theo chính sách.

### 19.2. ORDER hoặc PAYMENT có event time ở tương lai

Nếu producer clock bị lệch, event timestamp có thể quá xa tương lai. Không nên để một timestamp lỗi kéo watermark/timer của toàn pipeline. Cần policy:

- Kiểm clock skew và timezone.
- Giới hạn timestamp hợp lệ theo source contract.
- Dùng `EVENT_TIME_INVALID` hoặc `UNKNOWN` thay vì tự sửa timestamp không có chứng cứ.
- Không dùng timestamp bất thường để nâng watermark toàn cục.
- Lưu raw timestamp và normalized time cùng version quy tắc.

### 19.3. Source tạm dừng hoặc watermark bị kẹt

Nếu nguồn PAYMENT ngừng phát trong 3 giờ, order state không nên bị “chốt FAIL” chỉ vì wall-clock qua hạn khi hợp đồng yêu cầu watermark. Nên:

1. Phát **operational alert** cho source partition idle/stall.
2. Giữ hoặc snapshot pending state phù hợp RPO.
3. Báo **UNKNOWN/DEGRADED** cho dữ liệu chưa đủ đánh giá.
4. Quyết định fail-closed publication/serving theo SLA.
5. Khi nguồn phục hồi, reconcile offset, event-time progress, late events và state recovery.
6. Nếu backlog vượt khả năng, dùng backfill có version thay vì làm rơi evidence.

**Độ trễ xử lý** là sự cố vận hành; **độ trễ nghiệp vụ** là vi phạm business SLA. Cần đánh giá riêng, không cộng thành một tỷ lệ chung vô nghĩa.
## 20. Java 17: state machine với watermark, duplicate và late event

Chương trình sau tự chạy bằng **JDK 17**, không cần thư viện ngoài. Nó diễn giải một **operator theo order_id** với ba nơi lưu dữ liệu riêng:

- `joinStates`: trạng thái ORDER/PAYMENT có thể dọn sau deadline + lateness + cleanup buffer.
- `finalDecisions`: bản quyết định cuối **không bị dọn khi join state hết hạn**, trong mô phỏng lưu ở RAM để dễ đọc.
- `lateEvents`: các event đã đến sau watermark cần review, **không mutate quyết định FINAL**.

Ngoài ra, `seenPayloadByEventId` giúp dedup theo event ID và kiểm tra **cùng ID có payload khác**. Các lần advance watermark sẽ chốt những order đủ điều kiện và dọn join state sau khi đã emit quyết định.

**Điều kiện giản lược của demo:** ORDER đến trước PAYMENT cho cùng order; một order kỳ vọng **đúng một payment đầy đủ**, không xử lý partial payment/refund; event time của input là đáng tin; watermark được cấp thủ công. Production cần thêm **orphan payment buffer, dedup theo business transaction ID, durability, checkpoint và schema/version migration**.

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class StreamQualityStateDemo {
    enum Kind { ORDER, PAYMENT }

    enum Status {
        PENDING,
        PASS_PROVISIONAL,
        FAIL_AMOUNT_PROVISIONAL,
        FAIL_PAYMENT_SLA_PROVISIONAL,
        FAIL_EVENT_ORDER_PROVISIONAL,
        FAIL_MULTIPLE_PROVISIONAL,
        PASS,
        FAIL_AMOUNT_MISMATCH,
        FAIL_PAYMENT_SLA,
        FAIL_EVENT_ORDER,
        FAIL_MULTIPLE_PAYMENTS,
        FAIL_MISSING_PAYMENT
    }

    record Payload(
        Kind kind, String orderId,
        Instant eventAt, long amountVnd
    ) {}

    record Arrival(
        String eventId,
        Payload payload,
        Instant ingestedAt,
        Instant watermarkAtIngest
    ) {}

    record Decision(
        String orderId,
        int version,
        Status status,
        Instant finalizedAtWatermark
    ) {}

    static final class OrderState {
        final String orderId;
        final Instant orderAt;
        final long expectedAmount;

        Instant paidAt;
        Long paidAmount;
        int extraPayments;
        boolean finalized;

        OrderState(
            String orderId,
            Instant orderAt,
            long expectedAmount
        ) {
            this.orderId = orderId;
            this.orderAt = orderAt;
            this.expectedAmount = expectedAmount;
        }

        Instant deadline() {
            return orderAt.plus(10, ChronoUnit.MINUTES);
        }

        Instant finalizationAt() {
            return orderAt.plus(15, ChronoUnit.MINUTES);
        }

        Instant cleanupAt() {
            return orderAt.plus(17, ChronoUnit.MINUTES);
        }
    }

    static final class Engine {
        private Instant watermark = Instant.MIN;

        private final Map<String, OrderState> joinStates =
            new LinkedHashMap<>();

        private final Map<String, Payload> seenPayloadByEventId =
            new HashMap<>();

        private final Map<String, Decision> finalDecisions =
            new LinkedHashMap<>();

        private final List<Arrival> lateEvents =
            new ArrayList<>();

        private final List<Arrival> orphanEvents =
            new ArrayList<>();

        private final List<String> outboxKeys =
            new ArrayList<>();

        private int rawArrivals;
        private int dedupHits;

        void ingest(Arrival a) {
            rawArrivals++;

            // Watermark được cập nhật trước khi xét event này,
            // phản ánh wmAtIngest đã được lưu trong fixture.
            advanceWatermark(a.watermarkAtIngest());

            Payload old = seenPayloadByEventId.putIfAbsent(
                a.eventId(), a.payload());

            if (old != null) {
                if (!old.equals(a.payload())) {
                    throw new IllegalStateException(
                        "EVENT_ID_COLLISION: " + a.eventId());
                }
                dedupHits++;
                return; // Một redelivery, không có business effect.
            }

            if (a.payload().eventAt().isBefore(watermark)) {
                lateEvents.add(a);
                return; // Tuyệt đối không sửa FINAL ở đây.
            }

            if (a.payload().kind() == Kind.ORDER) {
                OrderState inserted = new OrderState(
                    a.payload().orderId(),
                    a.payload().eventAt(),
                    a.payload().amountVnd());

                if (joinStates.putIfAbsent(
                    inserted.orderId, inserted) != null
                    || finalDecisions.containsKey(
                        inserted.orderId)) {
                    throw new IllegalStateException(
                        "DUPLICATE_ORDER_BUSINESS_KEY");
                }
                return;
            }

            OrderState state = joinStates.get(
                a.payload().orderId());

            if (state == null || state.finalized
                    || finalDecisions.containsKey(
                        a.payload().orderId())) {
                // Demo không xử lý payment-before-order.
                // Production phải có orphan buffer + review.
                orphanEvents.add(a);
                return;
            }

            if (state.paidAt != null) {
                // Hai payment có ID khác nhau; domain mẫu
                // yêu cầu đúng một payment toàn phần.
                state.extraPayments++;
                return;
            }

            state.paidAt = a.payload().eventAt();
            state.paidAmount = a.payload().amountVnd();
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalStateException(
                    "WATERMARK_REGRESSION");
            }

            watermark = next;

            // Finalize trước, rồi mới cleanup.
            for (OrderState s : joinStates.values()) {
                if (!s.finalized
                        && !watermark.isBefore(
                            s.finalizationAt())) {
                    s.finalized = true;
                    Status finalStatus = classify(s, true);

                    if (finalDecisions.putIfAbsent(
                        s.orderId,
                        new Decision(
                            s.orderId, 1, finalStatus,
                            watermark)) != null) {
                        throw new IllegalStateException(
                            "DUPLICATE_FINAL_DECISION");
                    }

                    // Minh họa event key; production phải
                    // ghi decision + outbox qua DB transaction.
                    outboxKeys.add(
                        "QUALITY_DECISION|" + s.orderId + "|v1");
                }
            }

            Iterator<Map.Entry<String, OrderState>> it =
                joinStates.entrySet().iterator();

            while (it.hasNext()) {
                OrderState s = it.next().getValue();
                if (s.finalized
                        && !watermark.isBefore(
                            s.cleanupAt())) {
                    it.remove(); // Chỉ dọn join-state payload.
                }
            }
        }

        private static Status classify(
            OrderState s, boolean isFinal
        ) {
            if (s.paidAt == null) {
                return isFinal
                    ? Status.FAIL_MISSING_PAYMENT
                    : Status.PENDING;
            }

            if (s.extraPayments > 0) {
                return isFinal
                    ? Status.FAIL_MULTIPLE_PAYMENTS
                    : Status.FAIL_MULTIPLE_PROVISIONAL;
            }

            if (s.paidAmount != s.expectedAmount) {
                return isFinal
                    ? Status.FAIL_AMOUNT_MISMATCH
                    : Status.FAIL_AMOUNT_PROVISIONAL;
            }

            if (s.paidAt.isBefore(s.orderAt)) {
                return isFinal
                    ? Status.FAIL_EVENT_ORDER
                    : Status.FAIL_EVENT_ORDER_PROVISIONAL;
            }

            if (s.paidAt.isAfter(s.deadline())) {
                return isFinal
                    ? Status.FAIL_PAYMENT_SLA
                    : Status.FAIL_PAYMENT_SLA_PROVISIONAL;
            }

            return isFinal
                ? Status.PASS
                : Status.PASS_PROVISIONAL;
        }

        Status statusOf(String orderId) {
            Decision finalDecision = finalDecisions.get(orderId);
            if (finalDecision != null) {
                return finalDecision.status();
            }

            OrderState pending = joinStates.get(orderId);
            if (pending == null) {
                throw new IllegalArgumentException(
                    "Order state unknown: " + orderId);
            }
            return classify(pending, false);
        }

        void show(String checkpointName) {
            System.out.println(checkpointName);
            for (String id : List.of(
                    "O101","O102","O103","O104","O105")) {
                System.out.println(
                    "  " + id + "=" + statusOf(id));
            }
            System.out.printf(
                "  final=%d join_state_keys=%d "
                    + "dedup_hits=%d late=%d outbox=%d%n",
                finalDecisions.size(),
                joinStates.size(),
                dedupHits,
                lateEvents.size(),
                outboxKeys.size());
        }

        void summary() {
            long pass = finalDecisions.values().stream()
                .filter(d -> d.status() == Status.PASS)
                .count();
            long fail = finalDecisions.size() - pass;

            System.out.printf(
                "arrivals=%d unique_event_ids=%d "
                    + "duplicates=%d late_events=%d "
                    + "final=%d pass=%d fail=%d "
                    + "orphan_events=%d%n",
                rawArrivals,
                seenPayloadByEventId.size(),
                dedupHits,
                lateEvents.size(),
                finalDecisions.size(),
                pass,fail,orphanEvents.size());
        }
    }

    static Instant at(String time) {
        // Cố định ngày 10/12/2026 và timezone UTC+07
        // để kết quả độc lập timezone của máy chạy.
        return LocalDateTime.parse(
                "2026-12-10T" + time)
            .atOffset(ZoneOffset.ofHours(7))
            .toInstant();
    }

    static Arrival event(
        String id, Kind kind, String orderId,
        String eventTime, String ingestTime,
        String watermarkAtIngest, long amountVnd
    ) {
        return new Arrival(
            id,
            new Payload(
                kind,orderId,at(eventTime),amountVnd),
            at(ingestTime),
            at(watermarkAtIngest)
        );
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        // ORDER events trước; watermark từng arrival
        // không được giảm theo ingestion order.
        engine.ingest(event(
            "ORD-101",Kind.ORDER,"O101",
            "10:00:00","10:00:30","09:55:00",120000));
        engine.ingest(event(
            "ORD-102",Kind.ORDER,"O102",
            "10:01:00","10:01:15","09:55:00",200000));
        engine.ingest(event(
            "ORD-104",Kind.ORDER,"O104",
            "10:02:00","10:02:20","09:55:00",90000));
        engine.ingest(event(
            "ORD-103",Kind.ORDER,"O103",
            "10:03:00","10:03:30","10:00:00",180000));
        engine.ingest(event(
            "ORD-105",Kind.ORDER,"O105",
            "10:04:00","10:04:30","10:00:00",150000));

        engine.ingest(event(
            "PAY-101",Kind.PAYMENT,"O101",
            "10:04:00","10:04:40","10:00:00",120000));
        engine.ingest(event(
            "PAY-105",Kind.PAYMENT,"O105",
            "10:07:00","10:07:50","10:04:00",140000));

        // Cùng event ID và business payload: dedup.
        engine.ingest(event(
            "PAY-105",Kind.PAYMENT,"O105",
            "10:07:00","10:08:00","10:04:00",140000));

        engine.advanceWatermark(at("10:12:00"));
        engine.show("T1 watermark=10:12");

        // PAYMENT nghiệp vụ chậm 14 phút, nhưng
        // lúc ingest watermark còn 10:12: được nhận.
        engine.ingest(event(
            "PAY-102",Kind.PAYMENT,"O102",
            "10:15:00","10:16:10","10:12:00",200000));

        engine.advanceWatermark(at("10:20:00"));
        engine.show("T2 watermark=10:20");

        // PAYMENT đúng hạn nghiệp vụ nhưng quá muộn
        // theo watermark tại lúc đến: route late.
        engine.ingest(event(
            "PAY-104",Kind.PAYMENT,"O104",
            "10:09:00","10:21:00","10:20:00",90000));

        engine.show("T3 after late PAY-104");
        engine.summary();
    }
}
~~~

Đầu ra kỳ vọng (rút gọn):

~~~text
T1 watermark=10:12
  O101=PASS_PROVISIONAL
  O102=PENDING
  O103=PENDING
  O104=PENDING
  O105=FAIL_AMOUNT_PROVISIONAL
  final=0 join_state_keys=5 dedup_hits=1 late=0 outbox=0

T2 watermark=10:20
  O101=PASS
  O102=FAIL_PAYMENT_SLA
  O103=FAIL_MISSING_PAYMENT
  O104=FAIL_MISSING_PAYMENT
  O105=FAIL_AMOUNT_MISMATCH
  final=5 join_state_keys=1 dedup_hits=1 late=0 outbox=5

T3 after late PAY-104
  O101=PASS
  O102=FAIL_PAYMENT_SLA
  O103=FAIL_MISSING_PAYMENT
  O104=FAIL_MISSING_PAYMENT
  O105=FAIL_AMOUNT_MISMATCH
  final=5 join_state_keys=1 dedup_hits=1 late=1 outbox=5

arrivals=10 unique_event_ids=9 duplicates=1 late_events=1 final=5 pass=1 fail=4 orphan_events=0
~~~

### 20.1. Vì sao join_state_keys chỉ còn một ở T2?

Khi watermark = 10:20:

- O101 cleanup target 10:17 → đã đến hạn dọn.
- O102 cleanup target 10:18 → đã đến hạn dọn.
- O103 cleanup target 10:20 → đã đến hạn dọn.
- O104 cleanup target 10:19 → đã đến hạn dọn.
- O105 cleanup target 10:21 → **chưa** đến hạn dọn.

Tất cả **5 final decisions vẫn được giữ** trong `finalDecisions`. Do đó người đọc có thể truy vấn O104 đã bị chốt FAIL_MISSING, dù payload ORDER/PAYMENT ở `joinStates` đã dọn. `PAY-104` được route late mà **không mở lại O104**.

### 20.2. Những giới hạn an toàn cần nhớ

- `Engine` là một mô phỏng **single-thread, single-process**; `Map`, `List` **không có durability**, không có checkpoint hay restore.
- `advanceWatermark` được gọi thủ công từ fixture; không mô phỏng cách tạo/đồng bộ watermark thực sự giữa partitions.
- `outboxKeys.add` không có DB transaction; production phải ghi **decision và outbox nguyên tử**.
- `seenPayloadByEventId` không dọn TTL để code dễ kiểm; production cần TTL, namespace và hàng rào durable idempotency.
- `orphanEvents` chỉ lưu để review; chưa làm buffered join cho trường hợp payment-before-order.
- Với hai payment ID khác nhau, code coi là lỗi **multiple payments** theo policy một thanh toán toàn phần; không áp vào partial payment hợp lệ.
- `statusOf` đọc FINAL từ map riêng nên không phụ thuộc payload join state; production cần durable decision store/version.
- Nếu operator restart, mọi state trong ví dụ mất; framework checkpoint/transactional sinks mới là giải pháp thực.

Chương trình có thể chạy bằng `javac StreamQualityStateDemo.java` và `java StreamQualityStateDemo` trong môi trường JDK 17. Các đoạn SQL trước đó và mã Java **là hai cách minh họa cùng hợp đồng**, không đòi hỏi Java kết nối tới PostgreSQL.

## 21. Chọn TTL từ yêu cầu nghiệp vụ, không chọn vì cấu hình mặc định

Một quy trình ra quyết định gồm:

1. **Khai báo grain và loại state**: keyed by order/payment ID, source, tenant, event type.
2. **Khai báo rule cần state**: join, dedup, aggregation, reference validation, sequence, SLA.
3. **Định nghĩa deadline event-time** và **allowed lateness** theo phân phối/độ tin cậy nguồn.
4. **Dựng bảng trạng thái**: PENDING/PROVISIONAL/FINAL/UNKNOWN; chỉ rõ điều kiện finalization.
5. **Định nghĩa event-time cleanup target** với buffer hợp lý sau final/checkpoint/sink commit.
6. **Chọn engine TTL** phù hợp semantics của backend, có đo lường và cảnh báo, không tự biến expiry thành FAIL.
7. **Định nghĩa replay/redelivery horizon** cho dedup, kết hợp idempotency bền vững.
8. **Tách decision/audit retention** theo rủi ro, legal/privacy và khả năng restatement.
9. **Định nghĩa late side output** và SLO review/correction; không vứt evidence.
10. **Kiểm thử fault scenarios**: restart, watermark stall, duplicate sau TTL, event-time skew, out-of-order, sink timeout.
11. **Giám sát sau triển khai**: state bytes, keys, timer backlog, lateness distribution và false-final rate.
12. **Version policy** khi thay lateness, TTL, rule logic, dedup key và checkpoint interval.

### 21.1. Bảng hợp đồng minh họa

| Trường policy | Giá trị bài học | Tại sao |
|---|---|---|
| `business_deadline` | 10 phút sau ORDER | SLA nghiệp vụ giả định |
| `allowed_lateness` | 5 phút | Chờ sự kiện lệch thứ tự |
| `finalize_trigger` | Watermark ≥ order + 15 phút | Chốt theo event time |
| `cleanup_buffer` | 2 phút event time | Bảo vệ khoảng chờ flush/checkpoint minh họa |
| `dedup_retention` | 24 giờ processing time | Chỉ hợp lệ nếu replay horizon/phòng vệ sink phù hợp |
| `final_decision_index_retention` | 7 ngày | Tra nhanh event đến sau chốt |
| `audit_retention` | 90 ngày hoặc theo hợp đồng | Không phụ thuộc TTL keyed state |
| `watermark_stall_alert` | Ví dụ 10 phút không tiến | Signal vận hành, không phải business FAIL |
| `too_late_action` | PENDING_REVIEW + correction version | Không silently overwrite FINAL |
| `publication_policy` | Chỉ FINAL PASS được phát hành tự động | Hard gate demo; không phải mọi tổ chức |
| `state_policy_version` | ORDER_PAYMENT_DQ_V1 | Tái lập quyết định cũ |

Các con số không phải khuyến nghị mặc định. Một hệ thống cảnh báo gian lận theo giây có thể cần timeout ngắn; hệ thống tài chính có đối soát vài ngày có thể cần **cửa sổ dài hơn hoặc reconciliation chạy ngoài stream state**.

## 22. Khi thay TTL hoặc lateness giữa lúc state đang sống

Đây là tình huống dễ tạo inconsistency.

Ví dụ policy V1 cho allowed lateness **5 phút**, policy V2 tăng lên **15 phút**. Một ORDER đã chốt ở 10:17 theo V1 không tự trở thành “chưa chốt” chỉ vì deploy V2 lúc 10:18.

Cần quyết định:

- **Existing states pinned to V1** cho tới khi kết thúc vòng đời; state mới theo V2?
- Có **re-evaluate/backfill** các order đã final theo V1 để so sánh không?
- Các timer đã đăng ký theo V1 có được migrate không, và có thể đăng ký lại đúng mốc không?
- Có cần **state schema migration/savepoint compatibility** không?
- Policy V2 có hiệu lực theo **processing-time deploy**, **business-time** hay **source/tenant cohort**?
- Nếu publication đã diễn ra, bản sửa theo V2 có cần **decision version mới và restatement**?

**Không chỉnh TTL từ 30 phút xuống 3 phút ngay trên production** khi chưa biết state nào có thể bị xóa mà chưa chốt. Nên chạy **canary/shadow comparison**, đo pending/final/late/retractions và có rollback kế hoạch.

### 22.1. Chính sách chuyển phiên bản gợi ý

~~~text
rule_version=PAYMENT_SLA_V1
state_policy_version=STATE_TTL_V1
watermark_policy_version=WATERMARK_V1
dedup_policy_version=DEDUP_ID_V1
source_event_schema_version=EVENT_V1
decision_version=1
...
new deployment:
  input state migration checked
  new order states use V2
  old states follow pinned V1 or are migrated with audit
  prior FINAL remains reproducible
~~~

Việc dùng một cột `policy_version` tổng hợp vẫn có thể chấp nhận nếu nó **tham chiếu manifest chứa đủ các thành phần trên**, thay vì là tên chuỗi mơ hồ không truy ra cấu hình.

## 23. KPI giám sát chất lượng state và thời gian lưu

| KPI | Cách đo | Ý nghĩa/rủi ro |
|---|---|---|
| **PENDING key count** | Số order chưa có quyết định FINAL | Không để tăng vô hạn |
| **PENDING age P95/P99** | Phân phối tuổi theo processing/event-time | Phát hiện source trễ/kẹt |
| **Watermark lag** | Độ lệch so clock/event-time reference theo source | Nguy cơ finalization chậm |
| **Watermark stall duration** | Thời gian watermark không tiến | Source idle/partition stuck |
| **Timer backlog** | Timers đã đến hạn logic nhưng chưa fire | Tài nguyên/engine behavior |
| **Join state key/byte count** | Số key và dung lượng state backend | Capacity planning |
| **State expiry count** | Số key đã dọn theo policy | Có dọn đúng thời điểm không? |
| **Pre-final eviction incidents** | State bị mất trước khi emit FINAL bền vững | Sự cố nghiêm trọng |
| **Duplicate delivery hit rate** | Số redeliveries / total arrivals | Chẩn đoán broker và source retries |
| **Event-ID collision rate** | Cùng ID khác payload / event IDs | Sai nguồn định danh |
| **Late-event rate** | Too-late events / accepted+late events trong scope | Watermark strategy và arrival quality |
| **Late-correction rate** | FINAL decisions được restate / FINAL decisions | Kết quả ổn định đến đâu |
| **Finalization latency** | Processing time finalize − business deadline | Timeliness của kết quả |
| **UNKNOWN/PROVISIONAL share** | State thiếu kết luận / state trong scope | Không che thiếu chứng cứ |
| **Dedup beyond-TTL incidents** | Duplicate xuất hiện sau expiry / late replay scope | Cần durable idempotency |
| **Checkpoint duration/size** | Dung lượng, thời gian snapshot state | Recovery năng lực |
| **Checkpoint failure rate** | Thất bại / checkpoint attempts | Nguy cơ mất tính liên tục |
| **Restore/replay correctness** | Đối chiếu decisions trước/sau restart | Exactly/effectively-once scope |
| **Outbox pending age** | Thời gian event chưa giao | Delivery không đồng bộ |
| **Audit linkage coverage** | Decisions có event refs/policy/version / decisions | Khả năng giải thích |

### 23.1. Metric ở bộ ví dụ

Với **10 arrivals**, có **1 duplicate delivery**:

\[
\mathrm{duplicateArrivalRate}
=\frac1{10}=\boxed{10\%}.
\]

Có **4 payment IDs phân biệt**, trong đó **1 too-late**:

\[
\mathrm{tooLatePaymentShare}
=\frac1{4}=\boxed{25\%}.
\]

Tỷ lệ này chỉ được tính trên **4 payment IDs mô phỏng**, **không phải 25% toàn hệ thống** và không thay cho sự thật rằng O104 đã thanh toán đúng hạn theo event time.

Tại T2:

\[
\mathrm{finalizedShare}
=\frac5{5}=\boxed{100\%}.
\]

Nhưng chỉ **1/5 = 20% FINAL PASS** dưới policy cụ thể. Có **2 FAIL_MISSING_PAYMENT** ở lần chốt vận hành; sau PAY-104, cần phân biệt **“đã biết có late evidence”** với **“số bản ghi có chứng cứ đã được revalidate”**. Không tự giảm failure count trước khi correction version được phê duyệt.

### 23.2. Cảnh báo theo mức độ tác động

| Mức | Điều kiện minh họa | Hành động |
|---|---|---|
| **CRITICAL** | Đã publish trạng thái PENDING/UNKNOWN như FINAL PASS | Chặn/retract serving, điều tra |
| **CRITICAL** | State bị dọn trước FINAL, không còn evidence | Khôi phục checkpoint/raw, đánh UNKNOWN, backfill |
| **HIGH** | Watermark stall vượt SLA vận hành | Cảnh báo source/operator, kiểm input partitions |
| **HIGH** | Late events tăng sau đổi watermark | Tạm dừng thay đổi, so baseline và review |
| **HIGH** | Replay làm nhân đôi thanh toán/quyết định | Chặn consumer, sửa idempotency và reconcile |
| **WARNING** | PENDING P95 và state bytes tăng | Capacity/timer/source lag analysis |
| **WARNING** | Dedup TTL gần thấp hơn replay horizon | Xem cấu hình và sink uniqueness |
| **UNKNOWN** | Không có nguồn tin cậy cho event_at hoặc reference | Không công bố quality PASS chắc chắn |

Ngưỡng cảnh báo cần được xác định theo workload và mức tác động, **không sao chép mức 10%/25% từ bộ ví dụ**.

## 24. Ma trận kiểm thử bắt buộc

| Kịch bản | Kỳ vọng |
|---|---|
| ORDER tới, chưa có PAYMENT, W trước close | PENDING; không FAIL_MISSING sớm |
| PAYMENT đúng amount, đúng SLA, W chưa close | PASS_PROVISIONAL |
| W đạt close sau PAYMENT đúng | Emit PASS FINAL đúng một lần |
| PAYMENT event-time trễ SLA nhưng arrival trước watermark | FAIL_PAYMENT_SLA, không nhầm arrival lateness |
| PAYMENT đúng SLA nhưng đến sau watermark | Late side output; FINAL cũ không âm thầm đổi |
| Duplicate cùng event ID/payload | Dedup; một payment/business effect |
| Cùng event ID, payload khác | CONFLICT; không silent drop |
| Hai payment ID khác nhau cho một order | Theo business policy; ví dụ một payment thì FAIL_MULTIPLE |
| Payment đến trước ORDER | Orphan buffer + eventual join hoặc UNKNOWN/review |
| Watermark bị kẹt | Cảnh báo vận hành; không dùng wall-clock timeout thành business FAIL |
| Watermark lùi | Reject/ignore theo engine semantics, không rewind timer |
| Cleanup target trước finalize | Config reject/invariant test |
| State TTL hết trước checkpoint/FINAL | Phát hiện mất state, fail closed và điều tra |
| Dedup redelivery sau TTL | Durable sink uniqueness hoặc review |
| Crash trước output commit | Restore/replay không mất hoặc nhân đôi decision |
| Crash sau outbox commit trước ACK | Retry/idempotent consumer |
| Change watermark/TTL policy | Policy version, migration/canary, không sửa lịch sử |
| Source event time lệch giờ nghiêm trọng | INVALID_TIMESTAMP/UNKNOWN, không kéo watermark sai |
| Idle partition kéo watermark toàn stream | Idle detection/alert theo engine contract |
| Ảnh hưởng khi retraction | New decision version + compensating event + downstream retest |

**Failure injection** nên kiểm chứng cả **state backend, checkpoint offsets, output sink và audit ledger**, không chỉ assert số đếm trên một unit test in-memory.
## 25. Bài tập thực hành

Một hệ thống streaming khác giám sát thanh toán với policy:

- `payment_deadline = order_event_at + 10 phút`.
- `allowed_lateness = 3 phút`.
- `finalize_at = order_event_at + 13 phút`.
- `cleanup_target = finalize_at + 2 phút` (**event-time**, cần watermark để dọn).
- Một order kỳ vọng đúng một payment đầy đủ, amount phải khớp, `event_at` đáng tin.
- Message giao trùng cùng `event_id` và payload chỉ được xử lý một lần.
- Khi event `event_at < watermark_at_ingest`, route **too-late** và không tự sửa FINAL.

Ngày nghiệp vụ là **2026-12-10** theo timezone đã chốt.

### 25.1. Dữ liệu đầu vào

| Order | ORDER event time | Expected amount | Payment deadline | Finalize at |
|---|---|---:|---|---|
| **Q1** | 09:00 | 100.000 | 09:10 | **09:13** |
| **Q2** | 09:02 | 200.000 | 09:12 | **09:15** |
| **Q3** | 09:04 | 150.000 | 09:14 | **09:17** |
| **Q4** | 09:05 | 300.000 | 09:15 | **09:18** |

Các payment events:

| Event ID | Order | Payment event time | Ingested at | Watermark tại arrival | Amount |
|---|---|---|---|---|---:|
| **P-Q1** | Q1 | 09:08 | 09:09 | 09:05 | 100.000 |
| **P-Q1** *(redelivery)* | Q1 | 09:08 | 09:10 | 09:05 | 100.000 |
| **P-Q3** | Q3 | **09:16** | 09:17 | **09:11** | 150.000 |
| **P-Q4** | Q4 | **09:09** | **09:20** | **09:19** | 300.000 |

Q2 không có payment trong dữ liệu mẫu. Giả định mọi ORDER event đều đã đến trước các checkpoint, không có event time invalid. Hai checkpoint chính:

- **C1**: processing checkpoint **09:12**, watermark = **09:12**. Lúc này mới nhận P-Q1 và bản giao lặp.
- **C2**: processing checkpoint **09:18**, watermark = **09:18**. Lúc này đã nhận P-Q3, **chưa** nhận P-Q4.

Sau C2, P-Q4 đến lúc 09:20 với watermark tại arrival = 09:19.

### 25.2. Câu hỏi

1. Tính `payment_deadline`, `finalize_at` và `cleanup_target` cho Q1–Q4.
2. Tại C1, trạng thái quality của mỗi order là gì? Có được chốt FAIL của Q2 chỉ vì deadline 09:12 đã đến không?
3. Tại C2, trạng thái FINAL của Q1–Q4 là gì?
4. P-Q3 có business-payment latency bao nhiêu phút và trễ SLA bao nhiêu phút?
5. Vì sao P-Q3 vẫn **được logic join nhận** dù payment event time 09:16 nhỏ hơn watermark **C2=09:18**?
6. P-Q4 có business-payment latency và ingestion latency bao nhiêu phút? Vì sao vẫn quá muộn cho state chính?
7. Sau P-Q4, có được `UPDATE Q4 SET status='PASS'` ngay trên quyết định FINAL v1 không?
8. Có bao nhiêu **raw arrival messages**, bao nhiêu **event IDs phân biệt**, bao nhiêu **duplicate deliveries** sau khi P-Q4 đã đến?
9. Có bao nhiêu payment IDs được logic chính nhận trước khi chốt, và bao nhiêu payment IDs ở late side output?
10. Tại C2, theo event-time cleanup target, keyed join state của những order nào đã đủ điều kiện dọn? Có được dọn luôn audit ledger không?
11. Nếu watermark bị kẹt ở 09:11 đến tận 10:00 do source mất kết nối, xử lý quality/publishing thế nào?
12. Nếu dedup TTL là **6 giờ** nhưng nguồn có thể replay message sau **24 giờ**, lỗ hổng gì xuất hiện?
13. Mô tả ba trường hợp mà một event ID trùng **không nên** bị bỏ qua vô điều kiện.
14. Nêu khác nhau giữa **business SLA failure**, **late arrival** và **processing-time stall**.
15. Nếu một payment có `event_at=09:10` nhưng `ingested_at=09:11` và watermark lúc nhận là **09:10**, theo hợp đồng `event_at < watermark` nó có bị loại không?
16. Giả sử throughput trung bình **200 order/phút**, mean join-state residence **18 phút**. Ước tính số state đồng thời theo công thức Little's law xấp xỉ.
17. Nêu ít nhất **12 metadata** cần lưu để giải thích một quyết định FINAL cũ và một late correction sau này.
18. Phác thảo SQL lấy các quyết định theo `order_id,decision_version` và phân loại event `event_at < watermark_at_ingest`.
19. Lập danh sách ít nhất **sáu kiểm thử lỗi** cho checkpoint/replay/TTL, với expected outcomes.
20. Nếu allowed lateness đổi từ 3 phút thành 8 phút trong lúc một số Q đã FINAL, phải quản lý version và restatement ra sao?

### 25.3. Đáp án gợi ý

**Câu 1.** Mốc close và cleanup:

| Order | Deadline | Finalize (deadline +3m) | Cleanup (+2m) |
|---|---|---|---|
| Q1 | 09:10 | **09:13** | **09:15** |
| Q2 | 09:12 | **09:15** | **09:17** |
| Q3 | 09:14 | **09:17** | **09:19** |
| Q4 | 09:15 | **09:18** | **09:20** |

**Câu 2.** Tại C1/W=09:12:

| Order | Status | Lý do |
|---|---|---|
| Q1 | **PASS_PROVISIONAL** | P-Q1 đã đến, đúng amount/SLA; W chưa tới 09:13 |
| Q2 | **PENDING** | Chưa có payment, W chưa tới close 09:15 |
| Q3 | **PENDING** | Chưa có P-Q3, W chưa tới close 09:17 |
| Q4 | **PENDING** | Chưa có P-Q4, W chưa tới close 09:18 |

Q2 không bị FINAL FAIL tại 09:12 vì policy còn **3 phút lateness**. Processing clock hoặc business deadline đơn lẻ không thay `finalize_at` đã thỏa thuận.

**Câu 3.** Tại C2/W=09:18:

| Order | FINAL status | Lý do |
|---|---|---|
| Q1 | **PASS** | P-Q1 event time 09:08, amount khớp |
| Q2 | **FAIL_MISSING_PAYMENT** | Không có payment đủ điều kiện, W ≥09:15 |
| Q3 | **FAIL_PAYMENT_SLA** | P-Q3 event time 09:16, sau deadline 09:14 |
| Q4 | **FAIL_MISSING_PAYMENT** | P-Q4 chưa đến lúc C2, W ≥09:18 |

Có **4 FINAL**: 1 PASS và 3 FAIL theo bằng chứng được phép xét trong cửa sổ.

**Câu 4.** P-Q3 event time 09:16, ORDER Q3 at 09:04:

\[
\mathrm{businessLatency}=12\text{ phút},
\quad\mathrm{overSLA}=12-10=\boxed{2\text{ phút}}.
\]

Đây là **business timeliness FAIL**, dù message tới lúc 09:17 trước checkpoint chốt C2.

**Câu 5.** P-Q3 được nhận khi **watermark tại arrival = 09:11**, nhỏ hơn `event_at=09:16`. Việc watermark về sau đạt 09:18 **không xóa hồi tố payment đã được chấp nhận trong state**. Dùng `watermark_at_ingest` lúc event đến, không dùng watermark mới để loại tất cả sự kiện quá khứ.

**Câu 6.** Q4 event time 09:05 và payment event time 09:09:

\[
\mathrm{businessLatency}=\boxed{4\text{ phút}}.
\]

P-Q4 ingested lúc 09:20, event time 09:09:

\[
\mathrm{ingestionLatency}=\boxed{11\text{ phút}}.
\]

Nó đến khi watermark **09:19**, mà `09:09 < 09:19`. Vì vậy đi **late side output**, không vào state chính; Q4 đã FINAL FAIL_MISSING tại C2.

**Câu 7.** **Không.** Giữ decision v1 `FAIL_MISSING_PAYMENT` theo watermark C2, đưa P-Q4 vào `PENDING_REVIEW`. Nếu chứng cứ nguồn xác nhận payment thật, phát **decision v2** có reason, evidence, policy/as-of và compensation/restatement downstream. Không ghi đè sự thật “ở C2 operator chưa có payment”.

**Câu 8.** Có **4 ORDER arrivals** và **4 PAYMENT arrivals** (gồm một bản P-Q1 giao lặp) = **8 raw arrivals**. Event IDs phân biệt: 4 order IDs + 3 payment IDs = **7**. Duplicate deliveries = **1**.

**Câu 9.** Trong logic chính, payment ID **P-Q1** và **P-Q3** được nhận = **2**. P-Q4 vào late side output = **1**. Bản giao lặp P-Q1 **không tạo payment logic thứ hai**.

**Câu 10.** C2 watermark 09:18:

- Q1 cleanup at 09:15 → **đủ điều kiện dọn**.
- Q2 cleanup at 09:17 → **đủ điều kiện dọn**.
- Q3 cleanup at 09:19 → **chưa**.
- Q4 cleanup at 09:20 → **chưa**.

Chỉ dọn **join-state payload sau khi kết luận đã ghi an toàn**, không xóa durable decisions hoặc audit cùng TTL.

**Câu 11.** Nếu W kẹt ở 09:11, chưa đủ event-time evidence để chốt các order theo policy. Ghi **watermark stall alert/UNKNOWN hoặc DEGRADED**, giữ/checkpoint pending phù hợp, xem idle partitions và source SLA, fail-closed publication nếu cần. **Không tự đổi thành business FAIL vì đồng hồ đã 10:00**.

**Câu 12.** Một redelivery sau 12 giờ có thể lọt qua dedup index đã hết TTL 6 giờ, tạo **double payment** hoặc **double decision/outbox**. Cần tăng TTL theo replay horizon, hoặc bổ sung **durable idempotency** tại sink/decision ledger và policy xử lý replay cũ; kiểm thử trường hợp sau TTL.

**Câu 13.** Các ví dụ:

- Cùng ID nhưng **payload khác**: event-ID collision/data corruption, phải cảnh báo.
- Cùng order ID nhưng **payment transaction ID khác**: có thể là hai khoản thanh toán thật, không dedup như transport duplicate.
- Một event cũ được gửi trong **replay/backfill có version/purpose khác**: cần xác định scope, output và idempotency rõ, không lén nhập vào live.
- Cùng event ID ở **hai tenant/source**: có thể không cùng sự kiện; cần namespace cho dedup key.

**Câu 14.**

- Business SLA FAIL: `payment.event_at - order.event_at > 10 phút`.
- Late arrival: `event_at < watermark_at_ingest` theo contract kiểm soát của pipeline.
- Processing-time stall: operator/partition/watermark không tiến; là lỗi vận hành **không tự kết luận thanh toán đã vi phạm SLA**.

**Câu 15.** Không bị loại nếu policy dùng so sánh **strict** `event_at < watermark`: `09:10 = 09:10` không nhỏ hơn. Tuy nhiên, phải theo đúng **boundary semantics** của engine production; kiểm thử ranh giới bằng event có timestamp bằng watermark.

**Câu 16.** Ước lượng:

\[
200\ \text{order/phút}\times18\ \text{phút}
=\boxed{3600\text{ keyed states}}.
\]

Chỉ là xấp xỉ nếu arrival rate và mean residence ổn định; chưa tính payment buffer, dedup state, timers, metadata và overhead.

**Câu 17.** Ví dụ `source_system`, `tenant_id`, `event_id`, `order_id`, `payment_transaction_id`, `source_partition`, `source_offset`, `event_at`, `ingested_at`, `watermark_at_ingest`, `business_deadline`, `allowed_lateness`, `finalize_at`, `finalized_at_watermark`, `state_policy_version`, `rule_version`, `decision_id`, `decision_version`, `quality_status`, `evaluation_evidence_ref`, `late_event_ref`, `review_status`, `correction_reason`, `published_at`, `outbox_event_key`, `supersedes_decision_id`.

**Câu 18.** Phác thảo:

~~~sql
SELECT
    d.order_id,d.decision_version,
    d.quality_status,d.finalized_at_watermark
FROM final_decisions AS d
ORDER BY d.order_id,d.decision_version;

SELECT
    event_id,order_id,event_at,
    watermark_at_ingest
FROM stream_arrivals
WHERE event_kind='PAYMENT'
  AND event_at < watermark_at_ingest;
~~~

Trong production `final_decisions` phải là ledger có version (không overwrite), event ID có namespace, duplicate deliveries được quản lý và late side output có reason/evidence.

**Câu 19.** Ví dụ:

1. Crash trước khi checkpoint/decision commit → restore/replay không mất hoặc nhân đôi quyết định.
2. Crash sau decision/outbox commit trước HTTP ACK → retry cùng key trả kết quả cũ.
3. Dedup TTL hết trước redelivery → durable sink idempotency chặn double effect.
4. Watermark stall → alert và UNKNOWN, không business FAIL giả.
5. Timer fire sau khi state đã bị cleanup sai → phát hiện invariant breach, fail closed và khôi phục.
6. Event quá watermark → late side output, FINAL version cũ không bị overwrite.
7. Two payment IDs cùng order → xử lý theo partial-payment/business policy, không im lặng cộng.
8. Restart sau đổi state schema → restore/migrate đúng version hoặc chặn deploy.

**Câu 20.** Giữ decision theo policy V1 là **lịch sử**, khai báo V2 có lateness 8 phút và thời gian hiệu lực. Các state đang sống phải **pin V1 hoặc migrate có kiểm thử**; các decision đã FINAL không tự mở lại. Muốn đánh giá lại, tạo evaluation/decision **version mới**, ghi reason/reference và quyết định downstream restatement/risk acceptance theo phê duyệt. Không âm thầm đổi `finalize_at` của các kết quả cũ.

## 26. Checklist triển khai

- [ ] Đã định nghĩa **event time, ingestion time, processing time, watermark và timezone**.
- [ ] Đã phân biệt **PENDING, PROVISIONAL, FINAL, UNKNOWN và late review**.
- [ ] Đã gắn status với **entity key, source, tenant, event refs và policy version**.
- [ ] Đã chốt **business deadline, allowed lateness, finalize trigger, cleanup target**.
- [ ] Đã chọn watermark strategy theo **latency distribution, idle partitions và skew**.
- [ ] Đã biết engine TTL chạy theo **processing time hay event time**, không suy đoán.
- [ ] Đã ngăn **state TTL dọn dữ liệu trước event-time finalization**.
- [ ] Đã tách retention cho **join state, dedup index, final decision, audit, checkpoint và metrics**.
- [ ] Đã kiểm `dedup_retention` với **replay/redelivery horizon** và durable idempotency.
- [ ] Đã định nghĩa xử lý **duplicate same payload, ID collision, multiple payment IDs, orphan events**.
- [ ] Đã bảo vệ **ORDER/PAYMENT join** khỏi out-of-order và late events.
- [ ] Đã đưa event **sau watermark** vào late side output có evidence, không silently drop.
- [ ] Đã giữ FINAL có **decision version**, late correction phải tạo version mới.
- [ ] Đã tách **quality result** khỏi **processing status** và **publication/delivery state**.
- [ ] Đã có **checkpoint/recovery** cho keyed state, timers, offsets và sink idempotency.
- [ ] Đã có **transactional sink/outbox** và consumer dedup/fencing khi phát ra ngoài DB.
- [ ] Đã xử lý timestamp bất thường, clock skew và reference freshness.
- [ ] Đã giám sát **pending age, state count/bytes, watermark lag/stall, timer backlog, late rate**.
- [ ] Đã đo **duplicate rate, TTL expiry, pre-final eviction và corrections after FINAL**.
- [ ] Đã có **fault injection tests** và kiểm thử boundary watermark/deadline.
- [ ] Đã version hóa **rule/TTL/lateness/watermark policies** và có migration/canary plan.
- [ ] Đã đặt **quyền truy cập, retention/erasure và bảo vệ thông tin nhạy cảm** phù hợp.
- [ ] Đã cho phép **reconciliation/replay có chứng cứ** sau sự cố nguồn hoặc thay đổi rule.
- [ ] Đã phân biệt **business SLA failure** với **ingestion/processing lateness** khi báo cáo.

## 27. Ghi nhớ

- **Kiểm tra một sự kiện và chốt một đối tượng là hai bước khác nhau.** ORDER chưa có PAYMENT lúc 10:02 vẫn có thể PENDING, không phải FAIL.
- **Watermark là chính sách tiến độ event time**, không phải bảo đảm không có message cũ tới nữa; vì thế cần late side output và correction version.
- **Deadline, allowed lateness và cleanup buffer có mục đích khác nhau**. Trong ví dụ, order 10:02 có deadline 10:12, chốt theo watermark 10:17, cleanup target 10:19.
- **Event-time timer và engine state TTL không đương nhiên giống nhau**: nhiều backend TTL tính theo processing time hoặc cleanup không chính xác tại thời điểm hết hạn.
- **Một TTL không phù hợp cho mọi state.** Join, dedup, quyết định cuối, checkpoint, audit và serving pointer có tuổi thọ khác nhau.
- **Xóa state không có nghĩa xóa lịch sử.** Final decision, evidence, policy và source offsets cần được giữ theo hợp đồng riêng.
- **Duplicate delivery khác multiple business payments**; đếm theo event ID và business transaction ID với namespace đúng.
- **Payment đúng SLA nhưng đến sau watermark** không được tự động nhập vào kết luận đã FINAL: phải lưu late evidence và quy trình versioned correction.
- **Watermark bị kẹt** là vấn đề timeliness vận hành; không tự đổi PENDING thành business FAIL bằng đồng hồ treo tường.
- Ví dụ 5 order/10 arrivals có **1 duplicate delivery, 1 too-late payment, 5 FINAL: 1 PASS và 4 FAIL** trước khi review late evidence.
- **Checkpoint bảo vệ phục hồi state**, còn durable decision/audit và outbox/inbox bảo vệ truy vết, replay và tác động ở downstream.
- Đổi TTL, grace hoặc watermark policy phải có **version, backtesting, migration/replay và khả năng giải thích những quyết định đã công bố**.

Trong **DATA_QUALITY**, quản lý trạng thái kiểm tra và thời gian lưu trạng thái là cách cân bằng ba mục tiêu: **chốt kết luận đủ sớm để phục vụ nghiệp vụ**, **giữ chứng cứ đủ lâu để đánh giá đúng**, và **không tích lũy state vô hạn**. Khi một kết quả luôn gắn với event-time policy, watermark, nguồn chứng cứ và phiên bản; mọi event trùng/đến muộn được xử lý có dấu vết; và TTL chỉ dọn dữ liệu đã có đường phục hồi, streaming pipeline mới có thể giữ được **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** trong điều kiện sự kiện đến liên tục, lệch thứ tự hoặc bị phát lại.
