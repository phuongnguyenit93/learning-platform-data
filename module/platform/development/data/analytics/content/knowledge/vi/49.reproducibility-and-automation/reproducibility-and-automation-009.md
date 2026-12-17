# Lập lịch cập nhật và xử lý khi dữ liệu nguồn đến trễ

Một dashboard doanh thu thường được đặt lịch cập nhật mỗi sáng. Nhưng đúng giờ chạy, một số partition vẫn chưa đến, một số event của ngày hôm trước mới được gửi, hoặc job ingest đã thành công nhưng dữ liệu chưa qua kiểm tra chất lượng. Nếu pipeline vẫn ghi số thiếu thành số cuối cùng, người quản lý có thể ra quyết định từ một báo cáo sai. Nếu cứ chạy lại toàn bộ mà không có kiểm soát, pipeline có thể tạo bản ghi trùng, ghi đè kết quả đã công bố hoặc tính lại lịch sử theo một phiên bản logic khác.

Trong chương **Tái lập và tự động hóa** của dịch vụ **DATA_ANALYTICS**, bài này hướng dẫn thiết kế lịch chạy, cổng kiểm tra độ đầy đủ, retry, backfill và phiên bản kết quả để một phân tích có thể **tái lập được và phản ứng đúng khi nguồn đến trễ**. Mục tiêu không chỉ là tự động chạy một câu lệnh vào 6 giờ sáng; mục tiêu là biết dữ liệu nào đã sẵn sàng, lần chạy dùng snapshot nào, ai được thông báo khi trễ, và làm thế nào cập nhật số liệu mà vẫn giữ được lịch sử.

**Các ngày, số lượng bản ghi, thời gian và trạng thái trong ví dụ đều là dữ liệu tổng hợp để học tập**, không phải số liệu vận hành của một doanh nghiệp thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **event time, ingestion time, processing time và publication time**.
2. Thiết kế lịch cập nhật theo timezone và ngày nghiệp vụ.
3. Giải thích **watermark** và điều kiện dữ liệu được xem là đầy đủ.
4. Phân biệt dữ liệu đến trễ, dữ liệu thiếu, dữ liệu rỗng hợp lệ và job thất bại.
5. Thiết kế schedule, event trigger và hybrid orchestration.
6. Dùng retry có giới hạn, backoff và deadline.
7. Định nghĩa trạng thái run và trạng thái dataset.
8. Xây pipeline **idempotent** để chạy lại không tạo kết quả trùng.
9. Tạo run manifest để tái lập một phiên bản báo cáo.
10. Phân biệt provisional, final và revised outputs.
11. Backfill đúng partition bị ảnh hưởng và ghi nhận thay đổi.
12. Thiết kế quality gate trước khi publish.
13. Giám sát freshness, completeness, success rate và thời gian khôi phục.
14. Viết SQL, Python/pandas và R để kiểm tra lịch chạy và dữ liệu đến trễ.
15. Xử lý late-arriving events, duplicate events, out-of-order updates và schema changes.
16. Xây runbook và SLA để người chịu trách nhiệm biết phải làm gì.

## 2. Lịch chạy không đồng nghĩa dữ liệu đã sẵn sàng

Một lịch chạy cho biết **khi nào hệ thống nên bắt đầu kiểm tra hoặc xử lý**. Nó không chứng minh upstream đã hoàn tất.

Ví dụ:

- Job `daily_bookings` được lên lịch lúc **06:30** mỗi ngày.
- Job ingest của nguồn booking thường hoàn tất khoảng **06:00**.
- Một số thiết bị có thể đồng bộ event chậm sau khi người dùng offline.
- Bảng báo cáo cần dữ liệu tới hết ngày nghiệp vụ hôm trước.

Nếu pipeline chạy lúc 06:30 chỉ vì cron đã đến giờ, nó có thể đọc một partition chưa hoàn chỉnh. Kết quả job có thể là `SUCCESS` ở mức kỹ thuật nhưng **sai về mức độ đầy đủ của dữ liệu**.

Nên phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Schedule** | Thời điểm dự kiến kiểm tra/chạy | 06:30 mỗi ngày |
| **Trigger** | Sự kiện làm workflow bắt đầu | Partition mới xuất hiện |
| **Readiness gate** | Điều kiện cho phép xử lý/publish | Watermark đủ, quality pass |
| **Execution** | Một lần chạy cụ thể | run `2026-12-11T07:30+07` |
| **Publication** | Đưa snapshot tới người dùng | Báo cáo ngày 10/12 được chốt |

**Nguyên tắc:** schedule kích hoạt việc kiểm tra; readiness gate quyết định có thể dùng dữ liệu hay chưa.

## 3. Bốn mốc thời gian cần tách biệt

Một event thường có nhiều timestamp:

1. **Event time:** lúc sự kiện thực sự xảy ra theo nghiệp vụ.
2. **Ingestion time:** lúc hệ thống nhận event.
3. **Processing time:** lúc pipeline xử lý event.
4. **Publication time:** lúc kết quả được công bố cho dashboard/API.

Ví dụ một người dùng đặt chỗ lúc 23:58 ngày 10/12 theo giờ Việt Nam, điện thoại offline và gửi event lúc 06:12 ngày 11/12:

| Timestamp | Thời điểm HCM | Ý nghĩa |
| --- | --- | --- |
| Event time | 10/12 23:58 | Booking thuộc ngày nghiệp vụ 10/12 |
| Ingestion time | 11/12 06:12 | Nguồn nhận event muộn |
| Processing time | 11/12 07:20 | Pipeline xử lý |
| Publication time | 11/12 07:31 | Snapshot được công bố |

Nếu nhóm dữ liệu theo ingestion date, booking sẽ bị tính vào ngày 11/12. Nếu metric là booking theo ngày phát sinh, phải dùng **event time** và timezone nghiệp vụ.

### 3.1. Không dùng timestamp lớn nhất làm watermark một cách máy móc

`MAX(event_time)` chỉ cho biết event có timestamp lớn nhất đã thấy. Nó không chứng minh không còn event cũ hơn đang nằm trên thiết bị offline hoặc trong queue. **Watermark** là một tuyên bố tiến độ của nguồn/stream: hệ thống cho biết mình đã xử lý tới một mốc event-time với giả định/đảm bảo cụ thể về độ trễ.

Watermark cần có:

- Đơn vị thời gian và timezone/UTC instant rõ ràng.
- Nguồn chịu trách nhiệm phát watermark.
- Quy tắc late-arrival và khả năng correction sau watermark.
- Cách xử lý khi watermark đứng yên hoặc lùi.
- Giới hạn đảm bảo: watermark không có nghĩa dữ liệu không bao giờ được sửa.

## 4. Ví dụ xuyên suốt: báo cáo booking ngày 10/12/2026

Một marketplace giả định tổng hợp booking theo **ngày lịch Asia/Ho_Chi_Minh**. Báo cáo ngày 10/12 được xử lý trong ngày 11/12.

**Metric:** số booking có trạng thái cuối cùng `CONFIRMED` theo event date. Mỗi `booking_id` chỉ được đếm một lần trong snapshot.

**Lịch:**

- Lần kiểm tra đầu: **06:30 ngày 11/12**.
- Retry: **mỗi 30 phút** nếu nguồn chưa sẵn sàng.
- Mục tiêu chốt: **trước 08:00**.
- Deadline nghiệp vụ: **10:00**. Nếu chưa đủ dữ liệu, đánh dấu `DELAYED/INCOMPLETE`, thông báo owner và không giả vờ đã chốt.

**Điều kiện completeness:**

- Partition ngày 10/12 đã xuất hiện.
- Watermark của nguồn đạt ít nhất **00:15 ngày 11/12 HCM**.
- Source xác nhận partition hoàn tất.
- Schema contract hợp lệ.
- Reconciliation và quality checks pass.

**Diễn biến tổng hợp:**

| Thời điểm kiểm tra (11/12 HCM) | Rows nhận được | Watermark của nguồn | Source complete | Hành động |
| --- | ---: | --- | --- | --- |
| **06:30** | 96 | 10/12 23:40 | FALSE | Chờ retry |
| **07:00** | 99 | 11/12 00:05 | FALSE | Chờ retry |
| **07:30** | 100 | 11/12 00:20 | TRUE | Quality pass, start final run |
| **09:00** | +2 event muộn | Event time thuộc 10/12 | Correction/late event | Backfill có kiểm soát, publish revision v2 |

Source snapshot as-of 07:30 có **100 booking records**, trong đó 60 `CONFIRMED`, 25 `CANCELLED`, 15 `PENDING`. Pipeline hoàn tất và publish v1 lúc 07:31. Hai event đến sau có một `CONFIRMED` và một `CANCELLED`. Vì vậy:

| Phiên bản | Records | Confirmed | Cancelled | Pending | Trạng thái |
| --- | ---: | ---: | ---: | ---: | --- |
| **v1 lúc 07:31** | 100 | 60 | 25 | 15 | FINAL theo SLA tại thời điểm đó |
| **v2 lúc 09:15** | 102 | 61 | 26 | 15 | REVISED sau late arrivals |

`FINAL` ở đây nghĩa là snapshot đã vượt qua điều kiện chốt của policy. Nó **không bảo đảm không bao giờ có correction**. Khi hai event muộn đến, hệ thống giữ v1 và tạo v2 có audit trail.

### 4.1. Vì sao không chờ vô hạn?

Một số nguồn có thể đến muộn không giới hạn: thiết bị offline, đối tác gửi file trễ, correction từ hệ thống ngoài. Nếu dashboard chờ dữ liệu “hoàn toàn đầy đủ mãi mãi”, báo cáo không bao giờ được phát hành. Do đó cần:

- **Target time:** mục tiêu chốt thông thường.
- **Deadline:** thời điểm phải công bố trạng thái hoặc escalate.
- **Allowed lateness:** khoảng trễ chấp nhận được trong policy.
- **Correction policy:** cách xử lý dữ liệu tới sau khi chốt.

Đây là lựa chọn nghiệp vụ phải được owner đồng ý, không chỉ là một tham số kỹ thuật.

## 5. Chọn ngày nghiệp vụ và timezone trước khi đặt lịch

Cron chạy theo timezone nào? Partition `2026-12-10` là UTC date hay ngày Việt Nam? Nếu không thống nhất, job có thể chạy đúng giờ nhưng lấy sai partition.

Ví dụ:

- Ngày nghiệp vụ: `2026-12-10` tại `Asia/Ho_Chi_Minh`.
- HCM là UTC+07:00.
- Khoảng event-time tương ứng:
  - Bắt đầu: `2026-12-09 17:00:00Z`.
  - Kết thúc loại trừ: `2026-12-10 17:00:00Z`.

Dùng khoảng **[start, end)**: bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc. Cách này tránh một event đúng nửa đêm bị tính vào hai ngày.

### 5.1. Quy tắc đặt lịch

- Ghi timezone tường minh trong scheduler/orchestrator.
- Tạo `business_date` từ calendar nghiệp vụ, không lấy `CURRENT_DATE` tùy timezone session.
- Lưu timestamp ở dạng timezone-aware/UTC instant; chỉ chuyển sang timezone báo cáo khi xác định business date.
- Dùng partition key theo ngày nghiệp vụ đã thống nhất.
- Ghi `scheduled_at`, `started_at`, `finished_at`, `published_at` riêng.
- Kiểm thử ngày đổi tháng/năm, cuối tuần, ngày lễ và thay đổi DST nếu timezone có DST.

`Asia/Ho_Chi_Minh` hiện không có DST, nhưng hệ thống có thể mở rộng sang timezone khác; không hard-code offset `+07` cho mọi thị trường.

## 6. Lập lịch cố định, event-driven hay hybrid?

| Cách kích hoạt | Cách hoạt động | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Time-based schedule** | Cron theo giờ/ngày | Dễ dự đoán, hợp báo cáo định kỳ | Không chứng minh nguồn đã sẵn sàng |
| **Event-driven** | Chạy khi partition/file/event đến | Phản ứng nhanh với nguồn | Event có thể trùng, đến sai thứ tự hoặc thiếu |
| **Hybrid** | Schedule kiểm tra + event báo nguồn + readiness gate | Kết hợp tính đúng giờ và phản ứng theo nguồn | Cần idempotency, state và quan sát tốt |

Với báo cáo hàng ngày, hybrid thường phù hợp:

1. Schedule bắt đầu kiểm tra ngày D−1 vào 06:30.
2. Event nguồn đến có thể đánh thức lại readiness check.
3. Chỉ khi watermark, completeness và quality đều đạt mới chạy/publish.
4. Retry theo lịch có giới hạn tới deadline.
5. Late event sau khi chốt tạo correction/backfill theo policy.

Không nên để mỗi event tới kích hoạt **full rebuild** không giới hạn; một batch 10.000 events có thể tạo 10.000 lần chạy trùng nếu không có debounce/coalescing.

## 7. Thiết kế dependency DAG

~~~mermaid
flowchart TD
  A[Schedule / source event] --> B[Resolve business date]
  B --> C[Check partition and watermark]
  C --> D{Source ready?}
  D -- No, before deadline --> E[Retry with bounded backoff]
  E --> C
  D -- No, deadline reached --> F[Publish delayed status and alert owner]
  D -- Yes --> G[Validate schema and reconciliation]
  G --> H{Quality pass?}
  H -- No --> I[Quarantine / fail and alert]
  H -- Yes --> J[Build deterministic snapshot]
  J --> K[Write manifest and version]
  K --> L[Publish dashboard / notify consumers]
  L --> M[Monitor late arrivals]
  M --> N[Targeted backfill and revised version]
~~~

Mỗi node nên có **input contract, output contract, owner, timeout và retry policy**. Không dùng một DAG thành công ở trạng thái tổng thể để suy ra tất cả nguồn upstream đều đúng; trạng thái quality/readiness cần tách riêng.

### 7.1. Phụ thuộc giữa các nguồn

Nếu một metric cần ba nguồn:

- `booking_events`
- `payment_status`
- `qualified_contacts`

thì readiness của metric là điều kiện tổng hợp theo **từng nguồn bắt buộc**. Nếu booking và payment đã complete nhưng contacts trễ, có thể công bố hai metric độc lập đã đủ điều kiện, trong khi metric liên kết contacts vẫn `INCOMPLETE`. Không dùng một cờ `all_sources_ready` để che mất trạng thái riêng của từng nguồn.

## 8. Phân biệt freshness, completeness và correctness

Ba khái niệm thường bị gộp thành một cờ `data_ready`:

| Thuộc tính | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| **Freshness** | Dữ liệu mới nhất đến lúc nào? | Watermark/last event time |
| **Completeness** | Phạm vi cần có đã được nhận đủ chưa? | Partition complete, expected sources present |
| **Correctness/validity** | Dữ liệu có đúng định nghĩa và hợp lệ không? | Schema, keys, constraints, reconciliation |

Nguồn có thể **fresh nhưng incomplete**: vừa ingest 99/100 rows. Nguồn có thể **complete nhưng invalid**: đã nhận hết file nhưng status code sai schema. Nguồn có thể **complete và hợp lệ nhưng stale**: snapshot cuối cùng đúng, song chưa có bản mới trong 3 ngày.

### 8.1. Completeness không luôn là so sánh row count

Row count hữu ích khi có control total đáng tin. Nhưng số lượng event biến động theo nghiệp vụ; không phải ngày nào cũng phải bằng hôm trước. Một nguồn có thể gửi manifest `complete=true` và control total bằng 0 trong ngày không có giao dịch. Khi đó **0 là kết quả hợp lệ** nếu:

- Partition tồn tại hoặc manifest xác nhận ngày đó đã được xử lý.
- Source xác nhận complete.
- Expected count và observed count đều bằng 0 nếu contract có count.
- Quality checks xác nhận không có lỗi schema/ingestion.

Nếu partition vắng mặt và không có tín hiệu xác nhận complete-empty, **không được biến NULL thành 0**.

## 9. Thiết kế readiness contract cho mỗi nguồn

Một source contract nên mô tả:

| Field | Ví dụ | Mục đích |
| --- | --- | --- |
| `source_name` | `booking_events` | Định danh nguồn |
| `business_date` | `2026-12-10` | Partition nghiệp vụ |
| `partition_present` | TRUE | Đã nhận partition/manifest |
| `observed_watermark` | `2026-12-11T00:20:00+07:00` | Tiến độ event-time |
| `required_watermark` | `2026-12-11T00:15:00+07:00` | Mốc tối thiểu để chốt |
| `source_complete` | TRUE | Nguồn tuyên bố hoàn tất |
| `schema_valid` | TRUE | Schema contract pass |
| `reconciliation_passed` | TRUE | Control totals/keys đối soát |
| `quality_passed` | TRUE | Các quality rules pass |
| `snapshot_id` | `booking-20261210-v1` | Snapshot nguồn |
| `observed_at` | `2026-12-11T07:30:00+07:00` | Thời điểm kiểm tra |

Một biểu thức readiness:

\[
\begin{aligned}
\mathrm{Ready}={}&
\mathrm{PartitionPresent}\\
&\land\mathrm{Watermark}\ge\mathrm{RequiredWatermark}\\
&\land\mathrm{SourceComplete}\\
&\land\mathrm{SchemaValid}\\
&\land\mathrm{ReconciliationPass}\\
&\land\mathrm{QualityPass}.
\end{aligned}
\]

Nếu một điều kiện là `UNKNOWN`, readiness phải là **UNKNOWN/NOT READY**, không tự đổi thành TRUE.

### 9.1. Tách readiness theo metric

Ví dụ:

| Metric | Nguồn bắt buộc | Trạng thái | Có thể publish? |
| --- | --- | --- | --- |
| Booking count | Booking events | READY | Có |
| Confirmed booking value | Booking + payment | Payment INCOMPLETE | Chưa |
| Qualified-contact rate | Eligible + contact events | Contact watermark trễ | Chưa |

Không giữ cả dashboard “đóng băng” nếu một metric độc lập đã sẵn sàng, nhưng cũng không dùng dữ liệu metric A để thay thế nguồn còn thiếu của metric B. Trạng thái phải hiển thị ngay cạnh từng chỉ số.

## 10. State machine: trạng thái run khác trạng thái dataset

Một workflow có thể có các trạng thái:

| Run state | Ý nghĩa | Chuyển tiếp thường gặp |
| --- | --- | --- |
| `SCHEDULED` | Đã tạo lịch chạy | WAITING_FOR_DATA |
| `WAITING_FOR_DATA` | Chờ partition/watermark | READY hoặc TIMED_OUT |
| `READY` | Readiness contract đạt | RUNNING |
| `RUNNING` | Đang xử lý | SUCCEEDED hoặc FAILED |
| `RETRY_WAIT` | Lỗi có thể retry/chưa đến deadline | RUNNING |
| `FAILED` | Lỗi không thể retry tự động hoặc hết retry | Manual recovery |
| `TIMED_OUT` | Deadline chờ dữ liệu đã hết | Delayed status/owner action |
| `SUCCEEDED` | Tính toán hoàn tất | Quality/publish gate |
| `QUALITY_FAILED` | Kiểm tra chất lượng không đạt | Quarantine/owner review |
| `PUBLISHED` | Snapshot đã công bố | Late-data monitoring |
| `SUPERSEDED` | Run/version mới thay phiên bản cũ | Giữ audit history |

Dataset/publication state có thể là:

- `PROVISIONAL`: số liệu tạm thời, chưa đủ điều kiện chốt.
- `FINAL`: đạt policy chốt tại thời điểm công bố.
- `REVISED`: có phiên bản mới do late data/correction.
- `DELAYED`: chưa thể công bố đúng hạn.
- `INVALID`: bị phát hiện sai và cần rút khỏi sử dụng theo policy.

**Run `SUCCEEDED` không đồng nghĩa dataset `FINAL`.** Job có thể chạy xong trên snapshot thiếu, rồi quality gate từ chối publish. Tách hai state giúp dashboard không báo xanh khi dữ liệu còn thiếu.

## 11. Retry: chỉ thử lại lỗi có khả năng tự hồi phục

Retry phù hợp khi:

- Upstream đang ingest và chưa tới watermark.
- Network timeout tạm thời.
- Warehouse bị giới hạn tài nguyên ngắn hạn.
- API nguồn trả lỗi rate limit có hướng dẫn retry.

Không nên retry vô hạn với:

- Schema thay đổi không tương thích.
- Partition bị thiếu sau deadline.
- Credential hết hạn.
- Business rule fail hoặc dữ liệu vi phạm constraint nghiêm trọng.
- Query lỗi cú pháp hoặc code bug.

### 11.1. Backoff và giới hạn

Một lịch retry minh họa:

| Lần | Thời điểm | Mục đích |
| --- | --- | --- |
| 1 | 06:30 | Kiểm tra ban đầu |
| 2 | 07:00 | Chờ thêm 30 phút |
| 3 | 07:30 | Kiểm tra lại sau khi source báo complete |
| 4 | 08:00 | Retry nếu lỗi xử lý tạm thời |
| 5 | 08:30 | Retry cuối trước giai đoạn escalation |
| Deadline | 10:00 | Mark delayed/escalate nếu chưa sẵn sàng |

Sau lần kiểm tra cuối, không poll vô hạn; chờ source event hoặc deadline theo policy. Nếu nguồn phát tín hiệu mới trước deadline, readiness check có thể chạy lại với cùng business date và snapshot logic.

Nếu nguồn có API retry-after, tôn trọng header/contract. Với lỗi dịch vụ tạm thời, có thể dùng exponential backoff và jitter để tránh nhiều job cùng dồn request vào một thời điểm:

\[
t_n=\min(t_{\max},t_0\cdot2^n)+J_n.
\]

Trong đó `J_n` là jitter ngẫu nhiên trong giới hạn đã cấu hình. Lịch 30 phút của ví dụ là **business polling cadence**, không phải công thức exponential backoff.

### 11.2. Timeout và retry budget

Mỗi task cần:

- Connection timeout.
- Execution timeout.
- Maximum attempts.
- Maximum total elapsed time.
- Deadline nghiệp vụ.
- Phân loại retryable/non-retryable errors.

Không retry toàn bộ DAG nếu chỉ một task downstream lỗi; retry đúng task/partition có thể phục hồi, tránh tạo tải và duplicate work cho upstream.

## 12. Xử lý khi hết deadline mà nguồn chưa đủ

Đến 10:00, nếu watermark hoặc completeness chưa đạt:

1. Ghi run state `TIMED_OUT`.
2. Dataset state `DELAYED` hoặc `INCOMPLETE`.
3. Giữ snapshot cũ kèm timestamp; không thay bằng 0.
4. Gửi alert tới source owner và analytics on-call theo severity/SLA.
5. Nêu rõ metric/partition bị ảnh hưởng, watermark hiện tại, lần kiểm tra cuối và next update.
6. Cho phép consumer xem metric khác đã đủ nguồn nếu policy cho phép.
7. Khi nguồn hoàn tất, chạy targeted recovery và publish revision/new snapshot.

**Không** lấy số liệu hôm trước rồi gắn nhãn ngày hôm nay. Nếu cần ước lượng tạm thời, phải ghi `ESTIMATED/PROVISIONAL`, phương pháp và uncertainty; không trộn estimated với observed actual.

### 12.1. Ví dụ thông báo nguồn trễ

> **DELAYED — booking_events / business_date 2026-12-10.** Snapshot chưa được chốt lúc 10:00 HCM. Watermark mới nhất là 09/12 23:50 HCM, thấp hơn required watermark 11/12 00:15. Dashboard đang giữ bản FINAL gần nhất và đánh dấu metric ngày 10/12 là chưa cập nhật. Owner: Data Engineering. Kiểm tra ingestion lag và source manifest; dự kiến cập nhật trạng thái tiếp theo sau lần kiểm tra 10:30. Không diễn giải thiếu partition là không có booking.

Thông báo này nêu **tình trạng nguồn**, không đổ lỗi cho một cá nhân và không đoán thời điểm hoàn tất nếu chưa có tín hiệu.

## 13. Late-arriving data: phân biệt arrival trễ và event phát sinh mới

Một event đến sau khi snapshot đã chốt có thể thuộc:

1. **Late arrival:** event xảy ra trong business date cũ nhưng được ingest muộn.
2. **Late update:** trạng thái booking cũ được sửa sau khi chốt.
3. **Correction/retraction:** nguồn gửi bản sửa hoặc hủy event sai.
4. **New event:** nghiệp vụ thực sự xảy ra ở ngày mới.
5. **Duplicate delivery:** cùng event được gửi lại do retry upstream.

Không xử lý tất cả bằng cách cộng thêm một row vào metric. Cần dùng stable event/entity key, event-time, source update sequence và ingestion timestamp để quyết định **insert, update, retract hay ignore duplicate**.

### 13.1. Allowed lateness và correction window

Policy có thể quy định:

- Trong **15 phút sau event-day close**: chờ late events trước khi final.
- Từ sau watermark tới deadline: retry/check completeness.
- Sau final tới **24 giờ**: cho phép backfill tự động theo late-event trigger.
- Sau 24 giờ: yêu cầu correction workflow hoặc owner approval.

Các khoảng trên chỉ là **ví dụ policy**. Hãy chọn theo nguồn, hành vi late arrival, reporting obligation, chi phí backfill và mức ảnh hưởng nếu sửa số liệu lịch sử.

Watermark/allowed lateness kiểm soát luồng xử lý bình thường; **correction policy** xác định cách xử lý ngoại lệ sau chốt. Hai thứ có liên quan nhưng không đồng nhất.

## 14. Provisional, final và revised: công bố đúng trạng thái

| Trạng thái | Điều kiện | Cách hiển thị |
| --- | --- | --- |
| **PROVISIONAL** | Đã có dữ liệu nhưng chưa đạt watermark/completeness hoặc chưa qua quality gate | Có nhãn tạm thời, as-of và cảnh báo rõ |
| **FINAL** | Đã đạt tất cả điều kiện policy | Chỉ số được dùng theo reporting policy |
| **REVISED** | Có late event/correction làm thay đổi snapshot đã công bố | Version mới, diff và lý do |
| **DELAYED** | Quá deadline, chưa có snapshot đạt chuẩn | Không giả định số 0; hiển thị data unavailable |
| **INVALID** | Snapshot phát hiện sai và không được dùng | Thu hồi/cảnh báo theo quy trình, lưu audit |

### 14.1. Bản FINAL vẫn có thể được sửa

`FINAL` là kết quả của một **cutoff policy**, không phải cam kết bất biến tuyệt đối. Khi correction hợp lệ đến:

- Giữ version cũ để audit/replay.
- Tạo version mới với source snapshot mới.
- Nêu metric nào thay đổi, bao nhiêu và tại sao.
- Ghi người/automation tạo revision và timestamp.
- Cập nhật downstream theo policy, không âm thầm sửa lịch sử.

## 15. Backfill: tính lại đúng phạm vi

Backfill là chạy lại pipeline cho khoảng thời gian/partition đã qua bằng dữ liệu hoặc logic mới. Có hai lý do chính:

- **Data backfill:** nguồn đến trễ hoặc correction làm thay đổi dữ liệu.
- **Code backfill:** logic/bug được sửa, cần tính lại lịch sử.

Trước khi backfill:

1. Xác định danh sách business dates và downstream dependencies bị ảnh hưởng.
2. Chụp source snapshot/version, code version và config version.
3. Xác định output target là revision mới hay thay thế theo policy.
4. Chạy thử một partition và đối soát count/totals.
5. Chạy theo batch giới hạn để kiểm soát tải.
6. So sánh trước/sau, kiểm tra downstream consumers.
7. Publish có audit, thông báo các owner/consumer liên quan.

### 15.1. Không chạy lại cả tháng nếu chỉ một partition thay đổi

Nếu late events chỉ thuộc ngày 10/12, backfill ngày 10/12 và các aggregate phụ thuộc trực tiếp. Nếu báo cáo tháng có tổng bookings, phải tính lại aggregate tháng tương ứng; không nhất thiết chạy lại toàn bộ raw ingestion hoặc mọi tháng trước đó.

Phải có dependency graph để biết phạm vi lan truyền. Nếu metric có rolling 7-day window, một thay đổi ngày 10/12 có thể ảnh hưởng nhiều ngày snapshot kế tiếp; phạm vi backfill cần tính theo **cửa sổ phụ thuộc**, không chỉ partition raw.

## 16. Idempotency: chạy lại không làm sai kết quả

Một pipeline idempotent bảo đảm rằng chạy lại cùng một input snapshot và cùng cấu hình không tạo ra thêm bản ghi hoặc thay đổi kết quả ngoài dự kiến.

Ví dụ một job được retry ba lần vì worker timeout. Nếu mỗi lần đều `INSERT` thêm 60 booking confirmed vào bảng báo cáo, dashboard có thể hiển thị 180. Cách đúng là xác định **run key, partition key và version**, rồi ghi output theo một thao tác an toàn khi lặp lại.

### 16.1. Các thành phần của idempotency key

Một key minh họa:

\[
\mathrm{run\_key}=
(\mathrm{metric\_id},\mathrm{business\_date},
\mathrm{source\_snapshot},\mathrm{code\_version},
\mathrm{config\_version}).
\]

Các lần retry cùng input/config dùng cùng key. Khi nguồn có snapshot mới hoặc code/config thay đổi, tạo key mới để có thể audit và so sánh.

### 16.2. Các kỹ thuật thường dùng

- Upsert theo khóa nghiệp vụ/partition/revision thay vì append mù.
- Deduplicate theo stable event ID hoặc entity ID.
- Ghi staging trước, kiểm tra rồi commit/atomic swap.
- Dùng transaction và unique constraints để chặn duplicate writes.
- Ghi `run_id`/`snapshot_id` vào output.
- Không dùng `now()` làm nội dung metric nếu timestamp đó khiến cùng một run tạo kết quả khác nhau; lưu run metadata riêng.

**Exactly-once** là một đảm bảo khó trong hệ thống phân tán. Trong nhiều pipeline, thực tế triển khai là **at-least-once delivery + idempotent processing/writes** để đạt kết quả hiệu dụng một lần. Không tuyên bố exactly-once chỉ vì scheduler không thấy job chạy trùng.

## 17. Snapshot version và lịch sử công bố

Không nên chỉ lưu một dòng hiện tại cho mỗi ngày nếu số liệu có thể được sửa. Cần mô hình phiên bản:

| Business date | Revision | Snapshot | Confirmed bookings | Status | Supersedes |
| --- | --- | --- | ---: | --- | --- |
| 2026-12-10 | 1 | booking-20261210-v1 | 60 | FINAL | — |
| 2026-12-10 | 2 | booking-20261210-v2 | 61 | REVISED | Revision 1 |

Consumer có thể:

- Xem **latest approved revision** cho dashboard hiện tại.
- Truy vấn **as published at time T** để tái lập báo cáo đã gửi.
- So sánh revision cũ/mới để biết tác động của late data.

### 17.1. Đừng xóa snapshot cũ khi có correction

Snapshot cũ là bằng chứng về những gì hệ thống đã công bố và người dùng đã thấy tại thời điểm đó. Khi revision mới đến:

- Đánh dấu snapshot cũ là `SUPERSEDED`, không xóa.
- Ghi revision mới và quan hệ `supersedes`.
- Lưu change reason, source event IDs và actor/run ID.
- Có policy retention phù hợp với reporting/legal obligations.

## 18. Run manifest: đủ thông tin để tái lập một lần chạy

Mỗi lần tạo snapshot nên ghi một **run manifest** bất biến hoặc versioned:

| Trường | Ví dụ |
| --- | --- |
| `run_id` | `daily-bookings-20261210-r1` |
| `metric_id` | `confirmed_bookings_daily` |
| `business_date` | `2026-12-10` |
| `reporting_timezone` | `Asia/Ho_Chi_Minh` |
| `scheduled_at` | `2026-12-11T06:30:00+07:00` |
| `started_at` | `2026-12-11T07:30:00+07:00` |
| `finished_at` | `2026-12-11T07:30:54+07:00` |
| `published_at` | `2026-12-11T07:31:00+07:00` |
| `source_snapshot_ids` | `booking-20261210-v1` |
| `source_watermark` | `2026-12-11T00:20:00+07:00` |
| `source_as_of` | `2026-12-11T07:30:00+07:00` |
| `code_version` | Git commit SHA |
| `config_version` | `daily-bookings-config-v3` |
| `schema_version` | `booking-events-v5` |
| `query_version` | `confirmed-bookings-sql-v2` |
| `row_count` | 100 |
| `quality_status` | PASS |
| `output_revision` | 1 |
| `status` | FINAL |

Manifest nên còn lưu dependency versions, runtime image/package lock, parameters, control totals, checksum nếu phù hợp và link tới logs có phân quyền.

### 18.1. Vì sao lưu as-of?

Một bảng raw có thể tiếp tục nhận late events sau khi run hoàn tất. Nếu sau này query lại bảng hiện tại mà không giới hạn source snapshot/as-of, bạn có thể nhận 102 records thay vì 100. Vì vậy tái lập cần **cùng input snapshot hoặc time-travel version**, không chỉ cùng SQL.

### 18.2. Không đưa secret vào manifest/log

Manifest có thể được chia sẻ rộng trong đội dữ liệu; chỉ lưu **tham chiếu secret/credential name**, không ghi token, password, connection string có mật khẩu hoặc dữ liệu cá nhân. Log nên có run ID và source ID đủ để điều tra mà không phơi bày PII.

## 19. Python: kiểm tra readiness và quyết định retry

Ví dụ dùng Python 3.10+ với `dataclasses` và `zoneinfo`. Hàm chỉ **đánh giá điều kiện**; scheduler/orchestrator bên ngoài chịu trách nhiệm thực thi lịch và lưu state.

~~~python
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

HCM = ZoneInfo("Asia/Ho_Chi_Minh")

@dataclass(frozen=True)
class SourceSnapshot:
    partition_present: bool
    observed_watermark: datetime | None
    required_watermark: datetime
    source_complete: bool | None
    schema_valid: bool | None
    reconciliation_passed: bool | None
    quality_passed: bool | None
    snapshot_id: str | None

def is_aware(value: datetime | None) -> bool:
    return (
        value is not None
        and value.tzinfo is not None
        and value.utcoffset() is not None
    )

def source_is_ready(source: SourceSnapshot) -> bool:
    if not source.partition_present:
        return False
    if not is_aware(source.observed_watermark):
        return False
    if not is_aware(source.required_watermark):
        return False
    if source.observed_watermark < source.required_watermark:
        return False
    if source.source_complete is not True:
        return False
    if source.schema_valid is not True:
        return False
    if source.reconciliation_passed is not True:
        return False
    if source.quality_passed is not True:
        return False
    if not source.snapshot_id:
        return False
    return True

required = datetime(2026, 12, 11, 0, 15, tzinfo=HCM)

at_0630 = SourceSnapshot(
    partition_present=True,
    observed_watermark=datetime(
        2026, 12, 10, 23, 40, tzinfo=HCM
    ),
    required_watermark=required,
    source_complete=False,
    schema_valid=True,
    reconciliation_passed=None,
    quality_passed=None,
    snapshot_id="booking-20261210-partial-0630",
)

at_0730 = SourceSnapshot(
    partition_present=True,
    observed_watermark=datetime(
        2026, 12, 11, 0, 20, tzinfo=HCM
    ),
    required_watermark=required,
    source_complete=True,
    schema_valid=True,
    reconciliation_passed=True,
    quality_passed=True,
    snapshot_id="booking-20261210-v1",
)

assert source_is_ready(at_0630) is False
assert source_is_ready(at_0730) is True
print("06:30 ready:", source_is_ready(at_0630))
print("07:30 ready:", source_is_ready(at_0730))
~~~

**Điểm quan trọng:** `None` được xem là chưa xác nhận. Không dùng `bool(value)` cho cờ quality có thể thiếu, vì dữ liệu missing có thể bị biến thành một giá trị mặc định không đúng.

### 19.1. Quyết định retry theo deadline

~~~python
def next_action(
    now: datetime,
    deadline: datetime,
    source: SourceSnapshot,
) -> str:
    if not is_aware(now) or not is_aware(deadline):
        raise ValueError("now and deadline must be timezone-aware")
    if source_is_ready(source):
        return "RUN_FINAL_SNAPSHOT"
    if now < deadline:
        return "WAIT_AND_RETRY"
    return "MARK_DELAYED_AND_ALERT"

deadline = datetime(2026, 12, 11, 10, 0, tzinfo=HCM)
assert next_action(
    datetime(2026, 12, 11, 6, 30, tzinfo=HCM),
    deadline,
    at_0630,
) == "WAIT_AND_RETRY"
assert next_action(
    datetime(2026, 12, 11, 10, 0, tzinfo=HCM),
    deadline,
    at_0630,
) == "MARK_DELAYED_AND_ALERT"
assert next_action(
    datetime(2026, 12, 11, 7, 30, tzinfo=HCM),
    deadline,
    at_0730,
) == "RUN_FINAL_SNAPSHOT"
~~~

Trong production cần thêm maximum attempts, error classification, concurrency lock và state persistence. Không để hai scheduler instances cùng tạo hai revision final cho cùng source snapshot.

## 20. Python: run key, revision và so sánh snapshot

~~~python
import hashlib
import json

def make_run_key(
    metric_id: str,
    business_date: str,
    source_snapshot_id: str,
    code_version: str,
    config_version: str,
) -> str:
    payload = {
        "metric_id": metric_id,
        "business_date": business_date,
        "source_snapshot_id": source_snapshot_id,
        "code_version": code_version,
        "config_version": config_version,
    }
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()

run_v1 = make_run_key(
    "confirmed_bookings_daily",
    "2026-12-10",
    "booking-20261210-v1",
    "git:abc123",
    "daily-bookings-config-v3",
)
run_v1_retry = make_run_key(
    "confirmed_bookings_daily",
    "2026-12-10",
    "booking-20261210-v1",
    "git:abc123",
    "daily-bookings-config-v3",
)
run_v2 = make_run_key(
    "confirmed_bookings_daily",
    "2026-12-10",
    "booking-20261210-v2",
    "git:abc123",
    "daily-bookings-config-v3",
)

assert run_v1 == run_v1_retry
assert run_v1 != run_v2
~~~

Key chỉ nhận dạng **cùng một bộ đầu vào và cấu hình**. Nó không thay thế unique constraint ở storage hoặc lock điều phối; hai worker vẫn có thể đồng thời xử lý cùng key nếu không có concurrency control.

### 20.1. So sánh revision

~~~python
import pandas as pd

revisions = pd.DataFrame([
    {
        "business_date": "2026-12-10",
        "revision": 1,
        "source_snapshot_id": "booking-20261210-v1",
        "records": 100,
        "confirmed": 60,
        "cancelled": 25,
        "pending": 15,
        "status": "FINAL",
    },
    {
        "business_date": "2026-12-10",
        "revision": 2,
        "source_snapshot_id": "booking-20261210-v2",
        "records": 102,
        "confirmed": 61,
        "cancelled": 26,
        "pending": 15,
        "status": "REVISED",
    },
])

v1 = revisions.loc[revisions["revision"].eq(1)].iloc[0]
v2 = revisions.loc[revisions["revision"].eq(2)].iloc[0]
diff = {
    "records": int(v2["records"]-v1["records"]),
    "confirmed": int(v2["confirmed"]-v1["confirmed"]),
    "cancelled": int(v2["cancelled"]-v1["cancelled"]),
    "pending": int(v2["pending"]-v1["pending"]),
}
assert diff == {
    "records": 2, "confirmed": 1,
    "cancelled": 1, "pending": 0
}
print(diff)
~~~

Không cộng revision 1 và revision 2 với nhau. Hai dòng là **hai phiên bản của cùng một ngày**, không phải hai ngày độc lập.

## 21. Base R: kiểm tra watermark và lịch retry

Ví dụ base R dưới đây đối chiếu cùng ba lần kiểm tra trong mục 4:

~~~r
tz <- "Asia/Ho_Chi_Minh"

runs <- data.frame(
  check_at = as.POSIXct(c(
    "2026-12-11 06:30:00",
    "2026-12-11 07:00:00",
    "2026-12-11 07:30:00"
  ), tz=tz),
  watermark = as.POSIXct(c(
    "2026-12-10 23:40:00",
    "2026-12-11 00:05:00",
    "2026-12-11 00:20:00"
  ), tz=tz),
  rows = c(96L, 99L, 100L),
  partition_present = TRUE,
  source_complete = c(FALSE,FALSE,TRUE),
  schema_valid = TRUE,
  reconciliation_passed = c(NA,NA,TRUE),
  quality_passed = c(NA,NA,TRUE)
)

required <- as.POSIXct(
  "2026-12-11 00:15:00", tz=tz
)

runs$ready <- with(
  runs,
  partition_present &
    !is.na(watermark) &
    watermark >= required &
    source_complete &
    schema_valid &
    !is.na(reconciliation_passed) &
    reconciliation_passed &
    !is.na(quality_passed) &
    quality_passed
)

stopifnot(
  identical(runs$rows, c(96L,99L,100L)),
  identical(runs$ready, c(FALSE,FALSE,TRUE))
)
print(runs)
~~~

Trong R, `NA` trong một cờ boolean có thể lan thành `NA` khi kết hợp logic. Vì vậy phải xác định rõ **unknown không phải true**, kiểm tra `is.na()` và chỉ publish khi tất cả điều kiện xác nhận.

### 21.1. Tính độ trễ ingest

~~~r
events <- data.frame(
  event_id = c("b-001","b-002","b-003"),
  event_time = as.POSIXct(c(
    "2026-12-10 23:58:00",
    "2026-12-10 21:10:00",
    "2026-12-10 23:45:00"
  ), tz=tz),
  ingested_at = as.POSIXct(c(
    "2026-12-11 06:12:00",
    "2026-12-10 21:11:00",
    "2026-12-11 09:00:00"
  ), tz=tz)
)

events$ingestion_lag_min <- as.numeric(
  difftime(
    events$ingested_at,
    events$event_time,
    units="mins"
  )
)
stopifnot(
  all(events$ingestion_lag_min >= 0),
  events$ingestion_lag_min[1] == 374,
  events$ingestion_lag_min[2] == 1,
  events$ingestion_lag_min[3] == 555
)
print(events)
~~~

Các giá trị là lag của từng event, không phải watermark hay SLA. Để báo cáo p50/p95 lag thật, cần tập event đại diện, xử lý clock skew/negative lag và nêu rõ window.

## 22. PostgreSQL: deduplicate theo event-time và as-of

Giả sử bảng `booking_events` lưu append-only status updates với:

- `booking_id`: khóa entity ổn định.
- `event_time`: thời điểm booking phát sinh, không đổi qua status updates.
- `source_updated_at`: lúc trạng thái nguồn được sửa.
- `ingested_at`: lúc warehouse nhận row.
- `ingestion_id`: khóa duy nhất của lần ingest.
- `status`: trạng thái booking tại source update đó.

Truy vấn dưới đây tái lập snapshot của business date 10/12 HCM tại một `as_of` được truyền vào:

~~~sql
WITH params AS (
  SELECT
    TIMESTAMPTZ '2026-12-09 17:00:00+00' AS start_utc,
    TIMESTAMPTZ '2026-12-10 17:00:00+00' AS end_utc,
    $1::timestamptz AS as_of
),
ranked AS (
  SELECT
    e.booking_id,
    e.event_time,
    e.source_updated_at,
    e.ingested_at,
    e.ingestion_id,
    e.status,
    ROW_NUMBER() OVER (
      PARTITION BY e.booking_id
      ORDER BY
        e.source_updated_at DESC,
        e.ingested_at DESC,
        e.ingestion_id DESC
    ) AS row_num
  FROM booking_events AS e
  CROSS JOIN params AS p
  WHERE e.event_time >= p.start_utc
    AND e.event_time < p.end_utc
    AND e.ingested_at <= p.as_of
),
latest_state AS (
  SELECT *
  FROM ranked
  WHERE row_num = 1
)
SELECT
  COUNT(*) AS booking_records,
  COUNT(*) FILTER (
    WHERE status = 'CONFIRMED'
  ) AS confirmed_bookings,
  COUNT(*) FILTER (
    WHERE status = 'CANCELLED'
  ) AS cancelled_bookings,
  COUNT(*) FILTER (
    WHERE status = 'PENDING'
  ) AS pending_bookings
FROM latest_state;
~~~

Để tái lập **v1**, truyền `as_of = 2026-12-11 07:30:00+07`. Để tính lại sau late arrivals, truyền as-of sau 09:00 và dùng source snapshot/version tương ứng. Truy vấn minh họa giả định source update ordering đáng tin; production phải xử lý tie-breaker, retractions, tombstones và contract của trạng thái cuối.

### 22.1. Kiểm tra partition manifest

Giả sử metadata nguồn có bảng `source_partition_manifest`:

~~~sql
SELECT
  source_name,
  business_date,
  snapshot_id,
  observed_watermark,
  required_watermark,
  partition_present,
  source_complete,
  schema_valid,
  reconciliation_passed,
  quality_passed,
  observed_at,
  (
    partition_present IS TRUE
    AND observed_watermark >= required_watermark
    AND source_complete IS TRUE
    AND schema_valid IS TRUE
    AND reconciliation_passed IS TRUE
    AND quality_passed IS TRUE
  ) AS ready
FROM source_partition_manifest
WHERE source_name = 'booking_events'
  AND business_date = DATE '2026-12-10'
ORDER BY observed_at DESC
LIMIT 1;
~~~

Trong SQL, biểu thức có thể cho ra `NULL` nếu cờ hoặc watermark là NULL. Consumer phải xem `ready IS TRUE` mới được chạy final; không coi `NULL` là pass. Cũng cần kiểm tra record mới nhất đúng source snapshot, không lấy một manifest cũ đã complete rồi áp vào partition vừa được thay thế.

## 23. SQL: ghi output idempotent theo run key

Một bảng snapshot có unique constraint:

~~~sql
CREATE TABLE daily_booking_snapshots (
  business_date DATE NOT NULL,
  revision INTEGER NOT NULL,
  run_key TEXT NOT NULL,
  source_snapshot_id TEXT NOT NULL,
  confirmed_bookings BIGINT NOT NULL,
  output_status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (business_date, revision),
  UNIQUE (business_date, run_key)
);
~~~

Ghi một run đã tính xong:

~~~sql
INSERT INTO daily_booking_snapshots (
  business_date,
  revision,
  run_key,
  source_snapshot_id,
  confirmed_bookings,
  output_status,
  created_at
)
VALUES (
  DATE '2026-12-10',
  1,
  $1,
  'booking-20261210-v1',
  60,
  'FINAL',
  $2
)
ON CONFLICT (business_date, run_key)
DO NOTHING;
~~~

Đây là minh họa **chống ghi trùng cùng run key**. Cấp revision phải được cấp an toàn trong transaction/lock; không dùng `MAX(revision)+1` đồng thời ở nhiều worker mà không khóa vì hai worker có thể nhận cùng số. Nếu cùng run key mà output khác, cần phát hiện deterministic violation thay vì im lặng overwrite.

## 24. Lập lịch trong orchestrator

Một cấu hình minh họa độc lập với nhà cung cấp:

~~~yaml
workflow: daily_bookings
timezone: Asia/Ho_Chi_Minh
schedule:
  cron: "30 6 * * *"
  business_date_offset_days: -1
  first_check: "06:30"
  retry_interval_minutes: 30
  target_publish_time: "08:00"
  hard_deadline: "10:00"
readiness:
  require_partition: true
  required_watermark_grace_minutes: 15
  require_source_complete: true
  require_schema_valid: true
  require_reconciliation: true
  require_quality_pass: true
execution:
  max_attempts: 5
  task_timeout_minutes: 20
  idempotent_write: true
late_data:
  automatic_backfill_window_hours: 24
  publish_revisions: true
  retain_previous_snapshots: true
on_deadline:
  dataset_status: DELAYED
  notify_owner: data_engineering
~~~

Đây là **pseudo-config** để đọc ý nghĩa, không phải file cấu hình sẵn dùng cho Airflow, Dagster hay một scheduler cụ thể. Cú pháp retry, timezone và dependency cần chuyển sang API của orchestrator thực tế.

### 24.1. Cron không quản lý toàn bộ workflow

Cron chỉ tạo trigger theo thời gian. Một orchestrator cần thêm:

- Dependency checks và upstream sensors.
- Retry policy, timeout và concurrency limit.
- Run state persistence.
- Backfill theo partition.
- Logs, metrics, alerts và owner routing.
- Secrets management và deployment version.

Đừng viết một cron job chạy SQL trong Task Scheduler rồi coi đó là toàn bộ hệ thống reproducible nếu không có manifest, quality gate và quy trình phục hồi.

## 25. Xử lý event đến sau khi snapshot đã publish

Một hệ thống tốt không chỉ poll nguồn vào buổi sáng. Nó còn cần phát hiện late arrivals sau khi đã chốt:

1. Source phát event/manifest mới hoặc CDC ghi nhận partition cũ thay đổi.
2. Consumer kiểm tra event_time/business_date thuộc partition nào.
3. Kiểm tra event ID đã tồn tại chưa và source update sequence có mới hơn không.
4. Debounce/coalesce các thay đổi trong một khoảng ngắn để tránh chạy backfill liên tục.
5. Xác định các metric và aggregate downstream phụ thuộc partition.
6. Tạo revision run với source snapshot mới.
7. So sánh output trước/sau và publish change notice.

### 25.1. Event trigger cần chống trùng

Một message broker có thể giao cùng một notification nhiều lần. Hãy lưu event ID/offset đã xử lý hoặc dùng idempotency key. Nếu 100 late events đến trong một batch, có thể gom thành một trigger cho cùng business_date thay vì 100 DAG runs.

### 25.2. Đừng để backfill tự kích hoạt chính nó vô hạn

Khi job backfill ghi partition mới, event trigger có thể nhìn thấy output đó rồi khởi chạy lại backfill. Chỉ subscribe đúng **source change events** cần thiết; gắn origin, run_id và loại event để bỏ qua output do chính workflow tạo. Có debounce, max generations và loop detection.

## 26. Kiểm tra chất lượng trước khi công bố

Một readiness gate nên kiểm tra tối thiểu:

| Nhóm | Kiểm tra | Ví dụ |
| --- | --- | --- |
| **Schema** | Column/type/contract | booking_id không NULL |
| **Uniqueness** | Khóa duy nhất | Không trùng ingestion_id |
| **Referential integrity** | Quan hệ hợp lệ | Booking tham chiếu customer hợp lệ nếu contract yêu cầu |
| **Range/validity** | Giá trị hợp lệ | status thuộc tập cho phép |
| **Reconciliation** | Đối chiếu nguồn đích | Control total hoặc source manifest |
| **Completeness** | Partition và watermark | Đủ mốc event-time |
| **Freshness** | Độ mới | Ingest lag trong SLA |
| **Volume anomaly** | Biến động bất thường | Row count giảm đột ngột cần review |
| **Business invariants** | Quy tắc nghiệp vụ | Confirmed + cancelled + pending phù hợp tổng trạng thái |

Volume anomaly không nhất thiết là lỗi: một ngày không có giao dịch có thể là thật. Quality rule phải xét context và cho phép **zero-with-complete-source**. Không tạo ngưỡng volume cố định rồi tự động sửa số liệu để vượt ngưỡng.

### 26.1. Fail closed cho dữ liệu không đủ điều kiện

Nếu source chưa complete, schema invalid hoặc reconciliation fail, pipeline phải **ngăn publish trạng thái FINAL**. Có thể giữ staging/quarantine để điều tra; không xóa dữ liệu gốc và không biến lỗi thành giá trị 0.

### 26.2. Không publish partial data mà không ghi nhãn

Nếu business cần xem sớm, có thể xuất snapshot provisional với:

- Status PROVISIONAL.
- as_of và watermark hiện tại.
- Completeness/coverage rõ ràng.
- Không đưa vào bảng KPI chính thức hoặc export tài chính nếu policy không cho phép.
- Revision cuối cùng và change notice khi số liệu cập nhật.

## 27. Theo dõi độ trễ nguồn và chất lượng lịch chạy

Một dashboard vận hành pipeline nên theo dõi:

| Metric vận hành | Cách đo | Câu hỏi |
| --- | --- | --- |
| **Freshness lag** | now − latest usable source time | Nguồn mới tới đâu? |
| **Ingestion lag** | ingested_at − event_time | Event thường đến trễ bao lâu? |
| **Watermark lag** | required watermark − observed watermark | Còn thiếu bao nhiêu tiến độ? |
| **On-time publication rate** | Runs publish trước target / scheduled runs | Có đạt giờ báo cáo? |
| **Completeness rate** | Partitions complete / expected partitions | Nguồn có đầy đủ? |
| **Retry rate** | Runs có retry / total runs | Hệ thống thường phải thử lại? |
| **Failure rate** | Failed runs / total runs | Job có ổn định? |
| **Backfill volume** | Partitions/revisions backfilled | Có nhiều correction? |
| **Recovery time** | Detection → restored publication | Sửa sự cố mất bao lâu? |
| **Revision magnitude** | Output vN − vN−1 | Late data thường làm số đổi bao nhiêu? |

### 27.1. Đo lag theo phân vị

Không chỉ nhìn average ingestion lag. Nếu đa số event tới trong 1 phút nhưng 1% đến sau 8 giờ, average có thể che phần đuôi quan trọng. Theo dõi **p50, p90, p95, p99** theo nguồn, loại event, platform hoặc partner khi đủ dữ liệu.

Ví dụ tổng hợp:

| Percentile | Ingestion lag |
| --- | ---: |
| p50 | 2 phút |
| p90 | 12 phút |
| p95 | 35 phút |
| p99 | 6 giờ |

Đây là số minh họa. Nó cho thấy một watermark 15 phút có thể phù hợp với phần lớn event nhưng vẫn có late tail; correction policy vẫn cần thiết.

### 27.2. SLO khác SLA

- **SLO:** mục tiêu nội bộ, ví dụ 99% daily snapshots sẵn sàng trước 08:00 trong 30 ngày.
- **SLA:** cam kết chính thức với người dùng/đối tác, có thể có hệ quả nếu vi phạm.
- **Error budget:** phần không đạt mục tiêu còn chấp nhận được trong kỳ.

Đừng ghi một giờ target lên dashboard rồi gọi đó là SLA nếu chưa có agreement và owner.

## 28. Cảnh báo vận hành: ai nhận và phải làm gì?

| Tình huống | Mức/route minh họa | Hành động đầu tiên |
| --- | --- | --- |
| Watermark chậm nhưng còn trước deadline | Warning tới data pipeline owner | Kiểm tra source lag, lần retry tiếp theo |
| Quá deadline, partition chưa complete | P1 tới source owner + analytics owner | Mark DELAYED, cập nhật consumer |
| Schema breaking change | P1/incident kỹ thuật | Quarantine, kiểm tra contract/version |
| Duplicate spike hoặc reconciliation fail | P1 | Dừng publish, đối soát IDs/control totals |
| Backfill làm thay đổi KPI đã gửi | P1 hoặc business notification theo impact | Publish revision và change notice |
| Hard safety/privacy/financial issue | Theo incident policy riêng | Escalate ngay tới owner có thẩm quyền |

Thông báo nên có:

- Workflow, source, business date và metric bị ảnh hưởng.
- Run ID, source snapshot, last watermark và as_of.
- Trạng thái hiện tại và điều kiện chưa đạt.
- Consumer/report bị ảnh hưởng.
- Owner, next action, next update time.
- Link tới logs/manifest đã phân quyền.

Không page tất cả mọi người cho mọi lần retry; phân tầng warning, ticket và incident theo tác động, urgency và khả năng hành động.

## 29. Runbook khi dữ liệu nguồn đến trễ

**Khi nhận cảnh báo:**

1. Xác định business date, source, partition và metric đang bị ảnh hưởng.
2. Kiểm tra lần ingest cuối, watermark, source manifest và trạng thái upstream.
3. Xác định lỗi là network tạm thời, source chưa hoàn tất, schema change hay reconciliation failure.
4. Kiểm tra các metric khác có thể tiếp tục publish an toàn không.
5. Giữ dataset DELAYED/INCOMPLETE; thông báo consumer về phạm vi.
6. Chờ retry trong retry budget; không chạy full backfill liên tục.
7. Nếu deadline hết, chuyển owner/escalation theo SLA.
8. Khi source complete, chạy quality gate và targeted backfill.
9. So sánh snapshot mới với snapshot gần nhất đã công bố.
10. Publish revision/change notice và đóng incident khi có bằng chứng phục hồi.

### 29.1. Khi nào không nên tự động backfill?

Yêu cầu review thủ công nếu:

- Source gửi correction không có event ID/version đáng tin.
- Số liệu lịch sử đã được gửi cho cơ quan/đối tác theo reporting rules đặc biệt.
- Revision có tác động lớn đến financial reconciliation.
- Backfill làm thay đổi định nghĩa metric hoặc code logic.
- Không xác định được downstream consumers cần cập nhật.
- Data contract hoặc access policy bị vi phạm.

## 30. Bảo mật và quản trị khi tự động hóa

- Dùng service identity/least privilege cho scheduler; không dùng tài khoản cá nhân của analyst.
- Quản lý secrets bằng secret store; không hard-code token/password trong notebook, YAML hoặc log.
- Phân quyền riêng cho raw data, manifests, snapshots và dashboard.
- Không ghi PII hoặc payload nhạy cảm vào retry logs nếu không cần.
- Lưu audit trail: ai/automation nào chạy, version, source snapshot và thay đổi.
- Đặt retention cho logs, raw snapshots và historical revisions theo policy.
- Có kill switch/disable schedule an toàn và quy trình restart có kiểm soát.
- Review quyền của backfill vì nó có thể đọc/ghi phạm vi dữ liệu lớn hơn daily run.

Automation không loại bỏ trách nhiệm quản trị. Một job có thể chạy đúng code nhưng sai quyền, sai phạm vi hoặc làm lộ dữ liệu.

## 31. Kiểm thử khả năng tái lập và phục hồi

Một pipeline tự động không chỉ cần kiểm thử phép tính. Cần kiểm tra cả scheduler, data contract, state transition và hành vi khi retry/backfill.

| Loại kiểm thử | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **Unit** | Watermark thấp hơn required | Readiness FALSE |
| **Unit** | Source complete là UNKNOWN | Không publish FINAL |
| **Unit** | Watermark đủ và quality pass | Readiness TRUE |
| **Contract** | Cột bắt buộc bị đổi type | Quarantine/fail rõ nguyên nhân |
| **Integration** | Partition đến sau lần check đầu | Retry rồi chạy khi đủ |
| **Idempotency** | Cùng run key chạy hai lần | Không tạo duplicate output |
| **Concurrency** | Hai worker cùng xử lý một partition | Chỉ một revision được cấp |
| **Late data** | Event cũ đến sau FINAL | Tạo revision mới, giữ snapshot cũ |
| **Duplicate delivery** | Cùng event ID gửi lại | Không tăng metric |
| **Out of order** | Status cũ đến sau status mới | Chọn state theo source sequence/time contract |
| **Backfill** | Một partition raw được sửa | Chỉ downstream phụ thuộc được tính lại |
| **Recovery** | Worker chết sau write staging | Không publish snapshot dở dang |
| **Time zone** | Event ở đúng nửa đêm HCM | Chỉ thuộc một business date |
| **Zero data** | Source complete và control total 0 | Publish zero hợp lệ |
| **Missing data** | Partition vắng, không có complete manifest | Dataset INCOMPLETE, không là zero |

### 31.1. Replay test

Một cách kiểm tra reproducibility:

1. Lưu source snapshot và manifest đã dùng.
2. Checkout đúng code version và config version.
3. Dùng cùng runtime/dependency lock.
4. Chạy lại với cùng business date và parameters.
5. So sánh row counts, metric outputs và deterministic checksum.
6. Ghi sai khác nếu có; không sửa output lịch sử để ép test pass.

Nếu output khác nhau, điều tra non-determinism: query không có thứ tự ổn định khi cần, nguồn mutable không có snapshot isolation, timezone session khác, random seed, external API thay đổi hoặc dependency version trôi.

### 31.2. Kiểm tra sau khi backfill

Ngoài unit/integration tests, cần so:

- Số bản ghi thêm/sửa/xóa.
- Tổng metric trước và sau.
- Partition downstream bị ảnh hưởng.
- Các consumer đã đọc revision cũ.
- Thời gian backfill và tải warehouse.
- Chênh lệch có nằm trong expected correction policy không.

## 32. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cron tới giờ là publish | Dữ liệu chưa đủ | Readiness gate |
| Dùng ingestion date thay event date | Sai ngày nghiệp vụ | Event-time + timezone |
| Dùng MAX(event_time) làm watermark | Bỏ sót late events | Watermark contract |
| Watermark coi như bất biến tuyệt đối | Correction sau chốt bị bỏ qua | Revision policy |
| NULL/missing đổi thành 0 | Giả dữ liệu không có | Tách zero-complete và unknown |
| Row count hôm nay phải bằng hôm qua | False failure hoặc fake repair | Control total/context |
| Một cờ ready cho toàn dashboard | Metric độc lập bị chặn hoặc publish sai | Readiness theo metric/source |
| Job SUCCESS đồng nghĩa data FINAL | Báo cáo thiếu vẫn xanh | Run state và dataset state riêng |
| Retry vô hạn | Tăng tải, che sự cố | Max attempts/deadline |
| Retry schema breaking change | Lặp cùng lỗi | Non-retryable classification |
| Retry toàn DAG cho một task lỗi | Tốn tài nguyên, duplicate side effects | Retry đúng task/partition |
| Mỗi event trigger một full rebuild | Storm và queue overload | Debounce/coalesce |
| Append khi retry | Duplicate metrics | Idempotent upsert |
| Gọi hệ thống exactly-once tùy tiện | Đảm bảo sai | At-least-once + idempotent writes |
| MAX(revision)+1 không lock | Hai worker cấp trùng revision | Transaction/lock |
| Ghi đè snapshot FINAL | Mất audit/history | Versioned revisions |
| Chỉ lưu SQL, không lưu source snapshot | Không replay được | Run manifest/as-of |
| Manifest chứa secret/PII | Rủi ro bảo mật | Secret references/least privilege |
| Backfill toàn lịch sử cho một ngày | Tốn tải và tăng rủi ro | Dependency-aware targeted backfill |
| Không tính rolling window | Downstream vẫn stale | Propagate dependency window |
| Late event được cộng thẳng vào count | Duplicate/status sai | Stable key, latest state, correction |
| Event cũ đến sau update mới | Regress state | Sequence/version ordering |
| Source complete TRUE nhưng schema fail | Metric sai vẫn publish | Quality gates độc lập |
| Quality rule coi ngày zero là lỗi | False incidents | Complete-empty semantics |
| Dùng dữ liệu hôm trước thay cho hôm nay | Mislabelled report | DELAYED/PROVISIONAL rõ ràng |
| Publish provisional mà không ghi as-of | Consumer tưởng số final | Status/watermark/coverage |
| Không báo revision | Báo cáo và dashboard lệch | Change notice/version |
| Không biết ai nhận alert | Incident không owner | Owner/route/escalation |
| Không có kill switch | Job lỗi lặp liên tục | Pause/resume control |
| Không kiểm thử DST/time boundary | Partition sai ở thị trường khác | Timezone-aware tests |
| Đọc bảng mutable khi replay | Kết quả lịch sử thay đổi | Snapshot isolation/time travel |
| Không lưu code/config/dependency versions | Không tái lập | Run manifest |

## 33. Bài tập thực hành

Các bài **1–18** dùng tình huống tổng hợp ở mục 4. Các bài **19–22** là tình huống độc lập; không cộng số liệu của chúng vào ví dụ chính.

### Bài 1 — Phân biệt timestamp

Một booking phát sinh lúc 23:58 ngày 10/12 HCM, được ingest lúc 06:12 ngày 11/12, xử lý lúc 07:20 và publish lúc 07:31. Hãy ghi bốn timestamp và giải thích ngày nghiệp vụ.

### Bài 2 — Watermark

Required watermark là 00:15 ngày 11/12 HCM. Ở lần kiểm tra 06:30, observed watermark là 23:40 ngày 10/12. Nguồn đã sẵn sàng chưa? Còn thiếu bao nhiêu thời gian so với required watermark?

### Bài 3 — Retry

Vì sao lần 06:30 và 07:00 phải chờ retry, trong khi 07:30 có thể chạy final? Nêu tất cả readiness conditions.

### Bài 4 — Snapshot v1

Ở 07:30 có 100 records gồm 60 confirmed, 25 cancelled, 15 pending. Kiểm tra tổng trạng thái có bằng tổng records không.

### Bài 5 — Late arrivals

Hai event thuộc ngày 10/12 đến lúc 09:00; một confirmed và một cancelled. Tính records/confirmed/cancelled/pending của v2.

### Bài 6 — Revision diff

Tính chênh lệch v2−v1 cho records, confirmed, cancelled và pending. Vì sao không cộng hai revisions?

### Bài 7 — Freshness vs completeness

Nguồn vừa ingest 99/100 records nhưng watermark còn thấp. Nguồn fresh hay complete? Giải thích.

### Bài 8 — Zero hay missing?

Một ngày có partition, source complete TRUE, control total 0, quality pass. Một ngày khác partition vắng và không có manifest. Hai ngày có thể cùng được báo 0 không?

### Bài 9 — Deadline

Đến 10:00 watermark vẫn chưa đủ. Hãy nêu dataset state, run state, thông báo và cách giữ dashboard.

### Bài 10 — Event time và timezone

Ngày 10/12 HCM tương ứng khoảng UTC nào theo ví dụ? Vì sao dùng khoảng [start, end) thay vì BETWEEN inclusive hai đầu?

### Bài 11 — Idempotency

Một job ghi 60 confirmed bookings, bị retry ba lần. Nếu mỗi lần append 60, tổng sai thành bao nhiêu? Nêu hai biện pháp ngăn lỗi.

### Bài 12 — Run key

Hai lần chạy dùng cùng metric, business date, source snapshot, code và config. Run key nên giống hay khác? Khi source snapshot v2 xuất hiện thì sao?

### Bài 13 — Watermark sau FINAL

Tại sao một event có event_time trước watermark vẫn có thể đến sau khi snapshot FINAL? Hệ thống nên làm gì?

### Bài 14 — Backfill

Late events chỉ ảnh hưởng partition 10/12, nhưng dashboard tháng có tổng bookings. Hãy xác định phạm vi tính lại.

### Bài 15 — SQL as-of

Trong truy vấn mục 22, nếu bỏ điều kiện ingested_at <= as_of, vì sao replay v1 có thể cho kết quả v2?

### Bài 16 — Retry classification

Phân loại các lỗi sau là retryable hay non-retryable: network timeout, schema breaking change, rate limit có Retry-After, SQL syntax error.

### Bài 17 — State machine

Một job đã chạy xong trên snapshot thiếu, nhưng quality gate fail. Run state và dataset state nên thể hiện thế nào?

### Bài 18 — Revision notification

Viết thông báo ngắn cho consumer khi v1 có 60 confirmed được cập nhật thành v2 có 61 confirmed; nêu source snapshot, as-of và change reason.

### Bài 19 — Tình huống độc lập: event trùng

Một event ID được gửi ba lần với cùng payload. Metric đếm event unique cần tăng bao nhiêu? Nếu payload lần thứ ba là correction có version mới thì sao?

### Bài 20 — Tình huống độc lập: source rỗng hợp lệ

Một partition có manifest complete, schema pass, control total=0 và không có row. Điều kiện nào cho phép publish metric bằng 0?

### Bài 21 — Tình huống độc lập: DST

Một báo cáo chạy ở timezone có DST. Vì sao lịch cron 02:30 mỗi ngày có thể bị bỏ qua hoặc chạy lặp vào ngày chuyển giờ? Nêu cách xử lý.

### Bài 22 — Thiết kế workflow

Viết một DAG ngắn từ schedule/source event tới publish, retry, delayed state và late-data revision. Nêu owner cho ít nhất ba điểm.

### Bài 23 — Incident review

Một báo cáo bị trễ 90 phút, sau đó backfill làm confirmed bookings tăng 2%. Hãy liệt kê các chỉ số và evidence cần xem trong post-incident review.

### Bài 24 — Reproducibility

Liệt kê ít nhất tám trường trong run manifest cần có để tái lập một snapshot.

### Bài 25 — Decision memo

Viết **6–9 câu** giải thích cho người dùng dashboard vì sao dữ liệu ngày D đang DELAYED, họ có thể dùng metric nào, khi nào sẽ cập nhật tiếp và cách revision được xử lý.

## 34. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở lời giải đầy đủ 25 bài tập</summary>

**Bài 1:** Event time **10/12 23:58 HCM**; ingestion time **11/12 06:12 HCM**; processing time **11/12 07:20 HCM**; publication time **11/12 07:31 HCM**. Booking thuộc **business date 10/12**, vì ngày nghiệp vụ lấy theo thời điểm phát sinh đã chuyển sang timezone HCM, không theo thời điểm ingest.

**Bài 2:** Chưa sẵn sàng. Từ 23:40 ngày 10/12 tới 00:15 ngày 11/12 là **35 phút**. Watermark thấp hơn required watermark và source chưa complete, nên không thể publish FINAL.

**Bài 3:** 06:30 có 96 rows, watermark 23:40 và source_complete FALSE; 07:00 có 99 rows, watermark 00:05 và source_complete FALSE. 07:30 có 100 rows, watermark 00:20 vượt 00:15; source_complete, schema, reconciliation và quality đều TRUE. Chỉ lần 07:30 đủ điều kiện final theo policy ví dụ.

**Bài 4:** `60+25+15=\boxed{100}`. Tổng ba trạng thái khớp 100 records. Điều này là kiểm tra consistency; chưa thay thế việc xác minh unique booking IDs và source completeness.

**Bài 5:** v2 có **102 records**, **61 confirmed**, **26 cancelled**, **15 pending**. Hai event muộn thêm một confirmed và một cancelled.

**Bài 6:** v2−v1: records **+2**; confirmed **+1**; cancelled **+1**; pending **0**. Không cộng revisions vì chúng là hai snapshot của cùng business date; cộng sẽ double-count cùng population.

**Bài 7:** Nguồn vừa ingest dữ liệu nên có thể **fresh hơn**, nhưng vẫn **incomplete** vì mới 99/100 và watermark chưa đạt. Freshness nói về độ mới; completeness nói phạm vi cần có đã hoàn tất hay chưa.

**Bài 8:** Không. Ngày đầu có partition/manifest xác nhận complete, schema pass và control total 0 nên có thể báo **0 hợp lệ**. Ngày thứ hai thiếu partition và không có complete manifest nên là **UNKNOWN/INCOMPLETE**, không được tự gán 0.

**Bài 9:** Run state là **TIMED_OUT**; dataset state **DELAYED/INCOMPLETE**. Giữ snapshot cũ với as-of/status rõ, đánh dấu ngày 10/12 chưa chốt, gửi source owner watermark/partition/last check và next update. Metric độc lập đã đủ nguồn vẫn có thể hiển thị nếu policy cho phép; không lấy số ngày trước hoặc NULL thay bằng 0.

**Bài 10:** Khoảng UTC là **[2026-12-09 17:00:00Z, 2026-12-10 17:00:00Z)**. Dùng end-exclusive để event đúng 17:00:00Z thuộc ngày tiếp theo, tránh được tính hai lần ở hai partition liền nhau.

**Bài 11:** Nếu có **một lần chạy ban đầu và ba lần retry**, mỗi lần append 60 thì tổng sai là **4×60=240**, thay vì 60. Có thể dùng unique constraint/idempotency key, dedup theo booking/event ID, upsert/transaction hoặc atomic publish. Nếu đề bài muốn nói ba executions tổng cộng thì tổng sẽ là 180; cần phân biệt số lần retry và tổng số lần chạy.

**Bài 12:** Cùng metric, business date, source snapshot, code và config thì run key **giống nhau** để retry idempotent. Khi source snapshot đổi sang v2, run key **khác**, tạo một revision mới có thể audit.

**Bài 13:** Watermark là cam kết tiến độ theo giả định allowed lateness, không bảo đảm nguồn không bao giờ gửi correction. Thiết bị offline, replay, sửa trạng thái hoặc upstream correction có thể tạo event-time cũ tới sau. Hệ thống kiểm tra stable ID/version, tạo targeted backfill và revision mới; giữ snapshot FINAL cũ trong lịch sử.

**Bài 14:** Tính lại partition raw ngày 10/12 và các downstream phụ thuộc. Tổng tháng phải được cập nhật vì aggregate tháng chứa ngày 10/12; rolling windows cũng cần tính các ngày bị ảnh hưởng theo dependency graph. Không cần chạy lại raw data của mọi tháng nếu không phụ thuộc.

**Bài 15:** Bỏ filter ingestion-time/as-of khiến query đọc cả hai event muộn được ingest sau snapshot v1. Latest-state logic có thể chọn state mới và cho ra 61 confirmed như v2. Để replay v1, phải giới hạn đúng source snapshot/as-of đã dùng khi publish.

**Bài 16:** Network timeout: thường **retryable** có giới hạn. Schema breaking change: **non-retryable tự động**, cần sửa contract/consumer. Rate limit có Retry-After: **retryable sau thời điểm được chỉ định**. SQL syntax error: **non-retryable** cho tới khi sửa code/query.

**Bài 17:** Transformation run có thể là **SUCCEEDED** nếu tính toán hoàn tất, nhưng quality task là **QUALITY_FAILED**. Dataset không được publish FINAL; chuyển **INVALID/QUARANTINED** hoặc INCOMPLETE tùy loại lỗi, gửi owner và giữ logs/staging để điều tra.

**Bài 18:** Ví dụ: “**REVISED — booking_events / 2026-12-10 HCM.** Snapshot v1 được publish lúc 07:31, ghi nhận 60 confirmed bookings từ source snapshot booking-20261210-v1 (as-of 07:30). Hai late events có event-time thuộc ngày 10/12 được nhận lúc 09:00; sau dedup và quality checks, revision v2 lúc 09:15 ghi nhận 61 confirmed bookings trên 102 records. Chênh lệch confirmed là +1; cancelled tăng +1 và pending không đổi. Dashboard hiện dùng revision v2; v1 vẫn được lưu để replay báo cáo đã công bố trước đó. Consumer dùng snapshot/as-of tương ứng khi đối soát lịch sử.”

**Bài 19:** Cùng event ID và payload được gửi ba lần chỉ tăng metric unique **một lần**. Nếu lần thứ ba là correction có source version mới, áp dụng update/retraction theo entity/event key và source sequence; không đếm như một event nghiệp vụ mới nếu contract định nghĩa đó là bản sửa.

**Bài 20:** Có thể publish 0 khi partition/manifest tồn tại, source xác nhận complete, watermark đạt yêu cầu, control total=0 được source xác nhận, schema/reconciliation/quality pass và snapshot ID/as-of được lưu. Không có row tự nó không chứng minh ngày đó không có hoạt động.

**Bài 21:** Khi DST bắt đầu, 02:30 có thể không tồn tại; khi DST kết thúc, 02:30 có thể xuất hiện hai lần. Dùng scheduler hỗ trợ IANA timezone, quy định cách xử lý nonexistent/ambiguous local times, lưu UTC instants và business date riêng. Có thể kích hoạt theo UTC rồi map sang calendar business timezone nếu cần, nhưng phải bảo toàn yêu cầu “một lần mỗi business date”.

**Bài 22:** Một DAG mẫu: schedule 06:30 hoặc source event → resolve business date → check partition/watermark → retry tới deadline → schema/reconciliation/quality → build idempotent snapshot → write manifest/version → publish → monitor late events → targeted backfill/revision. Data Engineering sở hữu ingest/watermark; Analytics/Data Platform sở hữu transform/quality/manifest; Product/Finance là consumer/decision owner nhận trạng thái và xác nhận policy revision.

**Bài 23:** Xem on-time publication rate, detection/ack/recovery time, watermark lag, ingestion lag p50/p95/p99, retry/failure rate, completeness, revision magnitude và backfill duration. Thu thập source manifests, ingest logs, run IDs, code/config/schema versions, source snapshot/as-of, quality results, output diffs, alert/owner timeline và consumer impact. Tìm nguyên nhân nguồn trễ và lý do v1 cần sửa; xác định liệu deadline/retry/correction policy có phù hợp.

**Bài 24:** Có thể liệt kê: run_id, metric_id, business_date, timezone, scheduled_at, started_at, finished_at, published_at, source_snapshot_ids, source_watermark, source_as_of, code_version, config_version, schema_version, query_version, row_count/control totals, quality_status, output_revision và status. Tối thiểu tám trường, nhưng cần đủ để tái tạo đúng input và logic.

**Bài 25:** Ví dụ 7 câu: “Báo cáo booking cho ngày D đang **DELAYED** vì partition nguồn chưa vượt required watermark và chưa có xác nhận complete. Snapshot cuối cùng được công bố vẫn được giữ với timestamp riêng, không được coi là số liệu của ngày D. Các metric khác có nguồn đã hoàn tất vẫn có thể xem theo trạng thái của từng metric. Data Engineering đang kiểm tra ingestion lag và source manifest; lần cập nhật trạng thái tiếp theo dự kiến lúc 10:30 HCM. Khi source complete và quality checks pass, pipeline sẽ chạy lại đúng partition ngày D. Nếu late data làm thay đổi snapshot đã chốt, hệ thống sẽ tạo revision mới, hiển thị chênh lệch và giữ phiên bản cũ để đối soát. Không diễn giải partition chưa có dữ liệu là không phát sinh booking.”

</details>

## 35. Checklist trước khi đưa lịch cập nhật vào production

- [ ] Business date và reporting timezone được xác định rõ.
- [ ] Event time và ingestion time được lưu riêng.
- [ ] Processing time và publication time được lưu riêng.
- [ ] Khoảng ngày dùng start-inclusive/end-exclusive.
- [ ] Scheduler chạy theo timezone đã cấu hình.
- [ ] Cron trigger không tự được coi là bằng chứng source ready.
- [ ] Có source manifest hoặc cơ chế xác nhận partition.
- [ ] Watermark có owner, semantics và allowed-lateness policy.
- [ ] Watermark yêu cầu không bị suy từ MAX(event_time) một cách máy móc.
- [ ] Freshness, completeness và correctness có chỉ số/trạng thái riêng.
- [ ] Complete-empty được phân biệt với missing partition.
- [ ] Quality gate có schema, uniqueness và reconciliation checks.
- [ ] Readiness được đánh giá riêng cho từng source/metric.
- [ ] Unknown/null không tự chuyển thành pass.
- [ ] Run state tách khỏi dataset/publication state.
- [ ] Có state QUALITY_FAILED/QUARANTINED phù hợp.
- [ ] Có retryable và non-retryable error classification.
- [ ] Retry có max attempts, timeout và total retry budget.
- [ ] Có target time và hard deadline.
- [ ] Hết deadline sẽ publish DELAYED status/alert owner.
- [ ] Không thay missing data bằng 0 hoặc số liệu ngày trước.
- [ ] Provisional data có status, as-of và coverage rõ.
- [ ] Late-arrival/correction policy được business owner phê duyệt.
- [ ] Có stable event/entity ID và source update sequence.
- [ ] Duplicate deliveries được deduplicate.
- [ ] Out-of-order updates không làm lùi trạng thái entity.
- [ ] Idempotency key bao gồm metric/date/snapshot/code/config.
- [ ] Unique constraints hoặc lock ngăn concurrent duplicate writes.
- [ ] Revision number được cấp an toàn trong transaction.
- [ ] Output snapshots được version hóa và lưu lịch sử.
- [ ] Backfill có phạm vi theo dependency graph/rolling windows.
- [ ] Late-event triggers có debounce/coalescing và loop detection.
- [ ] Run manifest lưu source snapshot/as-of và code/config versions.
- [ ] Dependency/runtime versions đủ để tái lập.
- [ ] Logs/manifest không chứa secrets hoặc PII không cần thiết.
- [ ] Có replay, idempotency, late-data và timezone tests.
- [ ] Có giám sát freshness, completeness, retry, failure và revision.
- [ ] Có p50/p95/p99 ingestion lag theo nguồn khi đủ dữ liệu.
- [ ] SLO/SLA và escalation path được thống nhất với consumer.
- [ ] Có owner cho upstream, pipeline, metric và dashboard.
- [ ] Có runbook cho source delay, schema break và correction.
- [ ] Có kill switch và quy trình restart an toàn.
- [ ] Consumer nhận change notice khi revision làm đổi số đã công bố.
- [ ] Có retention/audit policy cho snapshots và manifests.
- [ ] Sau backfill có đối soát downstream và post-incident review.

## 36. Ghi nhớ

Một pipeline đáng tin cậy cần giữ bốn nguyên tắc:

**1. Schedule kiểm tra, readiness quyết định.** Đến giờ chạy không có nghĩa dữ liệu đã đủ. Hãy dùng watermark, source-complete signal, schema và reconciliation để quyết định có được publish hay không.

**2. Retry không được tạo side effects trùng.** Dùng stable keys, idempotent writes, transaction/lock và state persistence. Phân loại lỗi, đặt giới hạn retry và deadline.

**3. Late data phải tạo dấu vết.** Giữ snapshot cũ, tạo revision mới, so sánh chênh lệch và thông báo consumer. Không âm thầm sửa lịch sử hoặc cộng hai revision như hai ngày riêng.

**4. Tái lập cần cả dữ liệu lẫn môi trường chạy.** Lưu source snapshot/as-of, business date/timezone, code/config/schema versions, parameters, dependency versions và quality results trong run manifest.

Với tình huống tổng hợp ngày 10/12:

| Thời điểm | Kết quả | Hành động |
| --- | --- | --- |
| 06:30 | 96 rows, watermark 23:40, incomplete | WAIT/RETRY |
| 07:00 | 99 rows, watermark 00:05, incomplete | WAIT/RETRY |
| 07:30 | 100 rows, watermark 00:20, quality pass | Start final run |
| 07:31 | Final run completed | Publish v1: 60 confirmed |
| 09:00 | Hai event muộn thuộc ngày 10/12 | Trigger targeted backfill |
| 09:15 | 102 records, 61 confirmed | Publish revision v2, giữ v1 |

Quy trình của dịch vụ **DATA_ANALYTICS** không kết thúc khi một scheduled job báo SUCCESS. Nó kết thúc khi dữ liệu đúng ngày nghiệp vụ, đạt điều kiện chất lượng, lần chạy có thể tái lập, người dùng biết snapshot nào đang xem và mọi correction sau đó đều có version/audit trail. Khi nguồn đến trễ, một hệ thống tốt phải **nói rõ điều gì chưa biết, giữ số liệu cũ đúng nhãn và cập nhật có kiểm soát khi bằng chứng mới xuất hiện**.
