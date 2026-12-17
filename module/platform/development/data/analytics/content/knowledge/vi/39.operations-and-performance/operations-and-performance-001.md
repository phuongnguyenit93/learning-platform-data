# Chuyển quy trình vận hành thành các bước, thời điểm và trạng thái

> **Chương:** Vận hành và hiệu suất  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** biến mô tả quy trình thành mô hình **case → bước/hoạt động → sự kiện → trạng thái → khoảng thời gian** có thể kiểm toán; xây event log và kiểm tính hợp lệ của chuyển trạng thái; đo lead time, queue time, thời gian xử lý, thời gian chờ bên ngoài, WIP, throughput, reopen và SLA; xử lý quy trình còn mở, chuyển trạng thái lặp, thời gian theo múi giờ, chốt dữ liệu và tác vụ song song; lập báo cáo bằng Python, R và SQL, sau đó đề xuất cải tiến có căn cứ.

## 1. Từ “quy trình chạy chậm” đến một câu hỏi có thể đo được

Đội vận hành một sản phẩm số nói:

> “Các yêu cầu hỗ trợ thường bị xử lý chậm, nhất là khi phải chờ đối tác trả lời. Một số yêu cầu đã giải quyết lại bị mở lại. Hãy cho biết chính xác đang chậm ở bước nào và mức độ vi phạm thời hạn xử lý.”

Câu nói này **chưa đủ** để chạy một truy vấn chính xác. Cần biết:

- **Một trường hợp (case)** là một yêu cầu, một đơn hàng, một phiên giao vận hay một tác vụ con?
- Thời điểm nào đánh dấu **bắt đầu đo**? Lúc khách tạo yêu cầu, lúc nhân viên tiếp nhận hay lúc chuyển tới đội xử lý?
- **Bước hoạt động** nào có người thực sự làm việc? Trạng thái `IN_PROGRESS` có chắc nghĩa là nhân viên đang xử lý liên tục không?
- Mỗi yêu cầu có thể **chờ bên ngoài, quay lại một bước hoặc mở lại** sau khi đã được giải quyết lần đầu không?
- **Hoàn tất** là `RESOLVED` (đề xuất giải pháp) hay `CLOSED` (đã đóng hồ sơ)?
- Khi còn yêu cầu chưa xong tại snapshot, có được đưa vào mẫu số với thời gian xử lý **0 phút** không?
- SLA tính theo **giờ thực (elapsed time)** hay **giờ làm việc**, có cho dừng đồng hồ khi chờ khách hàng không?
- Đã đủ dữ liệu để nói ticket đúng hạn/chậm hạn hay một số event còn đến muộn?

Để trả lời được, cần chuyển **lời mô tả công việc** thành **định nghĩa event và trạng thái có dấu thời gian**, rồi mới tính chỉ số.

### 1.1. Đầu ra mong muốn của một phân tích vận hành

Một báo cáo tốt trả lời ít nhất ba tầng:

| Tầng | Câu hỏi | Đầu ra |
|:--|:--|:--|
| **Mô tả quy trình** | Các bước đi theo thứ tự nào, có nhánh nào, ai thực hiện, khi nào? | Sơ đồ trạng thái và event log. |
| **Đo hiệu suất** | Bao nhiêu yêu cầu đã xong/còn mở, chờ ở đâu, mất bao lâu, có đúng SLA không? | Case-level metrics, bảng thời gian, WIP, SLA. |
| **Giải thích và quyết định** | Bước nào là ứng viên gây tắc nghẽn; cần thêm dữ liệu hay thử giải pháp nào? | Giả thuyết, kiểm tra chất lượng, đề xuất và tiêu chí theo dõi. |

**Lưu ý:** từ việc thấy một trạng thái có thời gian chờ cao **không suy ra chắc chắn nguyên nhân nhân quả**, và không nên vội kết luận đội phụ trách trạng thái đó làm việc kém. Có thể do loại yêu cầu phức tạp, phụ thuộc hệ thống ngoài, ưu tiên xử lý khác nhau hoặc cách log sự kiện.

## 2. Sáu thành phần phải định nghĩa trước khi đo

### 2.1. Case, activity, event, state, transition và timestamp

| Khái niệm | Định nghĩa trong phân tích | Ví dụ |
|:--|:--|:--|
| **Case** | Đối tượng xuyên suốt một lần đi qua quy trình. | Một `ticket_id=T101`. |
| **Activity (bước công việc)** | Hành động có đầu vào, đầu ra và người/hệ thống thực hiện. | Phân loại yêu cầu, kiểm tra lỗi, yêu cầu bổ sung thông tin. |
| **Event** | Bản ghi **điều đã xảy ra**, có ID và thời điểm. | T101 chuyển sang `WAITING_EXTERNAL` lúc 10:30. |
| **State (trạng thái)** | Tình trạng có ý nghĩa tại một thời điểm hoặc khoảng thời gian. | `IN_PROGRESS`, `WAITING_EXTERNAL`, `RESOLVED`. |
| **Transition** | Thay đổi từ trạng thái cũ sang trạng thái mới theo quy tắc hợp lệ. | `IN_PROGRESS → WAITING_EXTERNAL`. |
| **Timestamp** | Thời điểm event có hiệu lực, có múi giờ và độ chính xác. | `2026-11-04T10:30:00+07:00`. |

**Một event không phải một case**, và một case có thể tạo nhiều event. **Một state không phải một hoạt động kéo dài chính xác bằng công sức lao động**: yêu cầu nằm ở `IN_PROGRESS` một giờ nhưng nhân viên có thể đang xử lý xen kẽ nhiều yêu cầu.

### 2.2. Grain và khóa nhận diện

Trong bài:

```text
Entity chính:
  case_id (ticket) duy nhất cho một yêu cầu hỗ trợ.

Event log:
  một dòng = một state-entered event của một ticket.
  event_id duy nhất trong nguồn/tenant.
  một ticket có nhiều event theo thời gian.

Interval:
  một dòng = [time-enter-state, time-exit-state)
  của một lần đi qua trạng thái.
  ticket có thể có nhiều interval IN_PROGRESS hoặc QUEUED.

Case summary:
  một dòng = một ticket, với created_at,
  first_resolved_at, final_resolved_at, closed_at,
  status_as_of, durations và SLA.
```

**Không** tổng hợp bằng `COUNT(*)` của event log rồi bảo đó là số yêu cầu. Nếu một ticket có 10 sự kiện và ticket khác có 5 sự kiện, `COUNT(*)=15` không có nghĩa 15 ticket.

### 2.3. Quy trình chuẩn khác với chuỗi thực tế

**Quy trình chuẩn (reference flow)** mô tả các chuyển trạng thái được phép; **actual trace** là danh sách state transitions từng case thực đã có. Sự khác nhau có thể do ngoại lệ nghiệp vụ hợp lệ, cách logging, lỗi thao tác hoặc thiếu event.

Ví dụ, mô hình có đường chờ đối tác nhưng không phải mọi ticket đi qua `WAITING_EXTERNAL`. **Không ép** ticket không cần chờ phải có một event waiting 0 phút chỉ để đủ cột.

## 3. Dựng state machine cho xử lý yêu cầu

### 3.1. Từ mô tả của nhân viên đến sơ đồ chuyển trạng thái

Giả định quy trình:

1. Khách tạo yêu cầu: `CREATED`.
2. Nhân viên bắt đầu phân loại: `TRIAGING`.
3. Yêu cầu đã phân loại, vào hàng đợi xử lý: `QUEUED`.
4. Nhân viên bắt đầu xử lý: `IN_PROGRESS`.
5. Nếu cần phản hồi từ đối tác: `WAITING_EXTERNAL`; khi có kết quả quay lại `IN_PROGRESS`.
6. Nhân viên đưa ra giải pháp: `RESOLVED`.
7. Khi xác nhận không còn vấn đề: `CLOSED`.
8. Nếu giải pháp trước đó chưa đạt: `RESOLVED → REOPENED → QUEUED → IN_PROGRESS → RESOLVED` rồi mới đóng.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> TRIAGING
    TRIAGING --> QUEUED
    QUEUED --> IN_PROGRESS
    IN_PROGRESS --> WAITING_EXTERNAL
    WAITING_EXTERNAL --> IN_PROGRESS
    IN_PROGRESS --> RESOLVED
    RESOLVED --> CLOSED
    RESOLVED --> REOPENED
    REOPENED --> QUEUED
    CLOSED --> [*]
```

**Trong chính sách minh họa**, `CLOSED` là trạng thái cuối. Nếu khách liên hệ lại sau khi đóng, một yêu cầu **mới có liên kết** được tạo ra. Một doanh nghiệp khác có thể cho phép `CLOSED → REOPENED`; khi đó **phải version hóa state machine**, không coi dữ liệu của doanh nghiệp ấy sai chỉ vì khác ví dụ.

### 3.2. Bảng chuyển trạng thái được phép

| State trước | State sau được phép | Ý nghĩa/điều kiện |
|:--|:--|:--|
| **Không có state** | `CREATED` | Case được tạo, bắt đầu đồng hồ. |
| `CREATED` | `TRIAGING` | Bắt đầu bước phân loại. |
| `TRIAGING` | `QUEUED` | Phân loại xong, vào hàng đợi. |
| `QUEUED` | `IN_PROGRESS` | Được nhận xử lý. |
| `IN_PROGRESS` | `WAITING_EXTERNAL` hoặc `RESOLVED` | Chờ bên ngoài hoặc có giải pháp. |
| `WAITING_EXTERNAL` | `IN_PROGRESS` | Nhận được phản hồi/đủ điều kiện làm tiếp. |
| `RESOLVED` | `CLOSED` hoặc `REOPENED` | Đóng hoặc mở lại vì chưa đạt. |
| `REOPENED` | `QUEUED` | Đưa ticket về hàng đợi xử lý lại. |
| `CLOSED` | Không có state mới trong cùng case | Đã kết thúc vòng đời. |

Trong dữ liệu thực, transition có thể có **guard** như quyền của actor, reason code, điều kiện đầy đủ thông tin hoặc **không có incident đang giữ khóa**. Event log analytics ghi nhận **kết quả thực tế**, còn state machine vận hành cần đảm bảo guard thông qua phần mềm và quy trình.

### 3.3. Phân biệt thời gian theo state với thời gian theo activity

Ở mô hình này:

- Khoảng `CREATED → TRIAGING`: thời gian **chờ bắt đầu phân loại**, không phải “phân loại đã kéo dài”.
- Khoảng `TRIAGING → QUEUED`: thời gian **ở bước phân loại** theo log; chưa chắc toàn bộ là active labor.
- Khoảng `QUEUED → IN_PROGRESS`: thời gian **trong hàng đợi**.
- Khoảng `IN_PROGRESS → WAITING_EXTERNAL/RESOLVED`: thời gian **trạng thái đang xử lý**.
- Khoảng `WAITING_EXTERNAL → IN_PROGRESS`: thời gian **chờ phản hồi bên ngoài**.
- Khoảng `RESOLVED → CLOSED`: thời gian **chờ đóng/đồng ý** sau khi có giải pháp.
- Khoảng `RESOLVED → REOPENED`: thời gian case nằm ở trạng thái đã giải quyết **trước khi bị mở lại**; nếu KPI đo **final resolution**, khoảng này thuộc thời gian trước kết quả cuối.

Không được lấy `IN_PROGRESS dwell` làm **năng suất giờ lao động** hay tính “nhân sự đã làm 8 giờ” nếu chỉ có state logs; cần thêm start/stop work logs, task allocations hoặc time tracking đáng tin.

### 3.4. Khi nào event chỉ là mốc, khi nào là trạng thái kéo dài?

Một event kiểu `customer_commented` có thời điểm nhưng không nhất thiết đổi state. Nếu tất cả event đều bị chuyển thành một state mới, mô hình sẽ phức tạp và duration không rõ nghĩa.

Nên có:

```text
State-change event:
  entered_state=WAITING_EXTERNAL
  event_type=STATE_CHANGED
  reason_code=NEED_PROVIDER_RESPONSE

Milestone/event bổ sung:
  event_type=CUSTOMER_COMMENTED
  current_state=WAITING_EXTERNAL  # không tự đổi state
  event_at=...

Measurement:
  state intervals dựng CHỈ từ các state-change events
  đã xác minh và sắp thứ tự.
```

Một quy trình có thể có **tác vụ song song** bên trong ticket; những tác vụ ấy cần `task_id` hoặc `subcase_id` và dependency graph, không xếp tuần tự cả hai chỉ vì ta gom hết về một danh sách event của ticket.

## 4. Hợp đồng timestamp và snapshot trước khi dựng khoảng thời gian

### 4.1. Năm thời điểm cần tách

| Trường | Ý nghĩa | Có dùng làm effective transition không? |
|:--|:--|:--|
| `event_at_utc` | Khi state change **thực sự có hiệu lực**. | **Có**, nếu nguồn đáng tin. |
| `recorded_at_utc` | Khi hệ thống nguồn ghi event. | Chỉ dùng thay thế khi policy đã chốt. |
| `ingested_at_utc` | Khi event vào warehouse. | **Không** mặc định; dùng cho watermark và backfill. |
| `snapshot_at_utc` | Thời điểm cắt dữ liệu báo cáo. | Dùng để cắt interval chưa đóng. |
| `due_at_utc` | Deadline/SLA của case. | Tính theo SLA contract từ mốc bắt đầu. |

Ví dụ: ticket vào `WAITING_EXTERNAL` lúc **10:30 giờ Việt Nam**, nhưng integration gửi webhook đến warehouse lúc **10:35**. Nếu lấy `ingested_at`, ta báo xử lý dài thêm 5 phút và chờ bên ngoài ngắn đi 5 phút. Đây là **độ trễ thu thập dữ liệu**, không phải cải tiến quy trình.

### 4.2. Múi giờ và khoảng nửa mở

Bài học dùng **ngày 04/11/2026**, timezone hiển thị `Asia/Ho_Chi_Minh` (UTC+07), và snapshot:

```text
Snapshot local:
  2026-11-04 16:00:00 Asia/Ho_Chi_Minh
Snapshot UTC:
  2026-11-04T09:00:00Z.

Một event tại local 10:30:
  2026-11-04T10:30:00+07:00
  = 2026-11-04T03:30:00Z.
```

Tính duration từ **UTC instants**:

\[
\mathrm{DurationMinutes}
=\frac{t_{\mathrm{end,UTC}}-t_{\mathrm{start,UTC}}}{60\ \mathrm{s}}.
\]

Biểu diễn mỗi interval là `[entered_at, exited_at)`: event tại `10:30` thuộc state **mới** bắt đầu từ 10:30, không thuộc state cũ sau thời điểm đó. Đây là cách tránh đếm gấp đôi ở điểm chuyển trạng thái.

**Không** trừ hai chuỗi giờ local có timezone khác nhau hoặc sử dụng chênh số ngày lịch làm duration. Với timezone có DST, một ngày lịch có thể không phải đúng 24 giờ. Nếu SLA dùng giờ làm việc, cần mô hình lịch riêng.

### 4.3. Sắp thứ tự event và xử lý đồng thời

Trước khi dùng `LEAD` hoặc `shift(-1)`:

1. Định danh unique event bằng `provider + tenant + event_id` (hoặc khóa đã chốt).
2. Loại **callback retry** cho cùng event identity; giữ raw log bất biến cho audit.
3. Xác định effective timestamp và **source sequence/version** nếu nhiều state changes cùng timestamp.
4. Sắp xếp theo `case_id, event_at, source_sequence`; **không** dùng thứ tự warehouse ingest làm thứ tự nghiệp vụ.
5. Nếu hai event cùng timestamp và thiếu sequence đáng tin, flag **AMBIGUOUS_ORDER** thay vì tự đoán transition.
6. Nếu thiếu state lúc đầu, có interval âm hoặc event sau snapshot, flag **DATA_ISSUE** và truy vấn nguồn.

Trạng thái có thể đến muộn sau kỳ báo cáo; lưu snapshot/version để báo cáo as-of cũ **tái lập được**.

## 5. Bộ dữ liệu giả định: sáu ticket trong một ngày

**Tất cả dữ liệu và quy tắc bên dưới đều được dựng để học, không phải số liệu công ty thật.** Một bộ phận tiếp nhận 6 ticket `T101–T106` cùng ngày **04/11/2026**. Bảng này ghi **lần bắt đầu vào mỗi trạng thái** (state-entry events), giờ theo `Asia/Ho_Chi_Minh`. Không có event trước/sau nào bị bỏ khỏi bộ giả định đến snapshot 16:00; mỗi transition có `event_id` riêng.

### 5.1. Event log đầy đủ — đọc theo từng case

| Case | Chuỗi state-entry events: giờ địa phương → state |
|:--|:--|
| **T101** | 09:00 `CREATED` → 09:10 `TRIAGING` → 09:20 `QUEUED` → 10:00 `IN_PROGRESS` → 10:30 `WAITING_EXTERNAL` → 11:30 `IN_PROGRESS` → 12:00 `RESOLVED` → 12:10 `CLOSED` |
| **T102** | 09:15 `CREATED` → 09:30 `TRIAGING` → 09:45 `QUEUED` → 10:15 `IN_PROGRESS` → 11:00 `RESOLVED` → 11:15 `CLOSED` |
| **T103** | 10:00 `CREATED` → 10:20 `TRIAGING` → 10:30 `QUEUED` → 11:00 `IN_PROGRESS` → 12:00 `RESOLVED` → 12:30 `REOPENED` → 12:40 `QUEUED` → 13:00 `IN_PROGRESS` → 14:00 `RESOLVED` → 14:20 `CLOSED` |
| **T104** | 10:30 `CREATED` → 10:45 `TRIAGING` → 11:00 `QUEUED` → 11:30 `IN_PROGRESS` → 12:00 `WAITING_EXTERNAL` → 14:00 `IN_PROGRESS` → 15:00 `RESOLVED` → 15:15 `CLOSED` |
| **T105** | 11:00 `CREATED` → 11:10 `TRIAGING` → 11:20 `QUEUED` → 12:00 `IN_PROGRESS` → 13:00 `RESOLVED` → 13:10 `CLOSED` |
| **T106** | 13:00 `CREATED` → 13:15 `TRIAGING` → 13:30 `QUEUED` → 14:00 `IN_PROGRESS` → 14:30 `WAITING_EXTERNAL` → **16:00 vẫn WAITING_EXTERNAL** (snapshot, **không phải event RESOLVED**) |

Tổng số **state-entry events = 8 + 6 + 10 + 8 + 6 + 5 = 43**; tổng **6 ticket**. T106 chưa có `RESOLVED` hoặc `CLOSED`, vì vậy:

- **Không thêm event đóng giả** tại 16:00.
- Có thể cắt **interval đang mở** của T106 ở snapshot để tính thời gian quan sát đến lúc đó.
- **Không dùng 16:00 làm resolution time** hoặc coi ticket này vi phạm SLA khi deadline chưa tới.

### 5.2. Một số trường dữ liệu raw tương ứng

Ví dụ ba event của T101:

| `event_id` | `case_id` | `entered_state` | `event_at` local | `event_at_utc` |
|:--|:--|:--|:--|:--|
| `EV-001` | T101 | CREATED | 04/11 09:00 +07 | 04/11 02:00 UTC |
| `EV-002` | T101 | TRIAGING | 04/11 09:10 +07 | 04/11 02:10 UTC |
| `EV-003` | T101 | QUEUED | 04/11 09:20 +07 | 04/11 02:20 UTC |

Với **43 event** thực tế, triển khai nên lưu thêm `event_type, from_state, actor_role, event_source, source_sequence, correlation_id, reason_code, process_version, recorded_at, ingested_at`. Bộ số chính đủ tối thiểu `case_id, event_id, entered_state, event_at` để tính interval; những trường khác cần cho QA và drill-down ngoài ví dụ.

### 5.3. Chọn đúng điểm bắt đầu và điểm kết thúc

- `t_0` = lần vào `CREATED` đầu tiên của mỗi ticket.
- `first_resolved_at` = lần đầu vào `RESOLVED`.
- `final_resolved_at` = **lần cuối vào `RESOLVED` trước khi kết thúc case** trong dữ liệu snapshot, chỉ dùng làm kết quả đã hoàn tất khi không còn reopen sau đó và policy cho phép xác nhận `RESOLVED`. Với dữ liệu đang mở sau một lần `RESOLVED`, cần xác định **provisional vs final** theo outcome policy.
- `closed_at` = lần vào `CLOSED`, một mốc khác final resolution.
- `current_state_as_of` = state sau event mới nhất **trước hoặc đúng** snapshot; riêng T106 là `WAITING_EXTERNAL`.

**Trong bộ giả định**, cả 5 ticket có `RESOLVED` cuối đều đã `CLOSED` trước snapshot, nên thời điểm final resolution là chắc chắn theo chính sách. Không suy rằng mọi hệ thống có thể biết “final resolved” của một case **ngay khi** sự kiện `RESOLVED` xảy ra: nó có thể bị reopen sau đó.

## 6. Từ các event đến interval có thời lượng

### 6.1. Quy tắc dựng interval

Với sự kiện thứ `j` của một case:

\[
\mathrm{interval}_j
=[t_j,t_{j+1}),
\qquad
d_j=t_{j+1}-t_j.
\]

Nếu `j` là event cuối và case chưa đóng tại snapshot:

\[
\mathrm{interval}_{last}
=[t_{last},t_{snapshot}),
\]

gắn `is_censored=true` vì thời điểm kết thúc state chưa biết.

Nếu case đã `CLOSED`, event cuối `CLOSED` là **trạng thái terminal**, không cộng `[closed_at,snapshot)` vào thời gian xử lý. Thời gian từ `RESOLVED` đến `CLOSED` là **post-resolution confirmation**, có thể báo riêng.

### 6.2. Ví dụ T101: tách hết 180 phút tới resolution

| Khoảng local | State trong khoảng | Thời lượng (phút) |
|:--|:--|--:|
| **09:00–09:10** | CREATED | **10** |
| **09:10–09:20** | TRIAGING | **10** |
| **09:20–10:00** | QUEUED | **40** |
| **10:00–10:30** | IN_PROGRESS | **30** |
| **10:30–11:30** | WAITING_EXTERNAL | **60** |
| **11:30–12:00** | IN_PROGRESS | **30** |
| **12:00–12:10** | RESOLVED trước khi CLOSED | **10** — **không** nằm trong lead-to-resolution |
| **Tổng tới 12:00** | `created → resolved` | **180** |
| **Tổng tới 12:10** | `created → closed` | **190** |

Kiểm:

\[
10+10+40+30+60+30=\boxed{180\ \mathrm{phút}},
\]

\[
180+10=\boxed{190\ \mathrm{phút}}.
\]

Nếu chỉ tính lần `IN_PROGRESS` đầu tiên (30 phút), bỏ giai đoạn quay lại làm tiếp 11:30–12:00 sẽ đánh giá thiếu **30 phút state-in-progress** của T101.

### 6.3. Ví dụ T103: mở lại không phải một ticket mới

T103 có **hai lần RESOLVED**:

```text
10:00 CREATED.
11:00 IN_PROGRESS lần 1.
12:00 RESOLVED lần 1.
12:30 REOPENED.
12:40 QUEUED lần 2.
13:00 IN_PROGRESS lần 2.
14:00 RESOLVED lần cuối.
14:20 CLOSED.

Time-to-first-resolution = 12:00−10:00 = 120 phút.
Time-to-final-resolution = 14:00−10:00 = 240 phút.
Time-to-close             = 14:20−10:00 = 260 phút.
Reopen count              = 1.
```

Phân rã **240 phút** tới final resolution:

| State | Các interval liên quan | Tổng (phút) |
|:--|:--|--:|
| CREATED | 10:00–10:20 | **20** |
| TRIAGING | 10:20–10:30 | **10** |
| QUEUED | 10:30–11:00 và 12:40–13:00 | **30+20=50** |
| IN_PROGRESS | 11:00–12:00 và 13:00–14:00 | **60+60=120** |
| RESOLVED (trước khi reopen) | 12:00–12:30 | **30** |
| REOPENED | 12:30–12:40 | **10** |
| **Tổng** | | **240** |

**Đừng tính một ticket T103 thành “hai ticket đã giải quyết” chỉ vì có hai event RESOLVED.** Có thể báo “2 resolution events”, nhưng **cases finally resolved** chỉ có 1; reopen rate phải có mẫu số định nghĩa rõ.

### 6.4. Ví dụ T106: state đang mở tại snapshot

```text
13:00–13:15 CREATED          = 15 phút.
13:15–13:30 TRIAGING         = 15 phút.
13:30–14:00 QUEUED           = 30 phút.
14:00–14:30 IN_PROGRESS      = 30 phút.
14:30–16:00 WAITING_EXTERNAL = 90 phút đang chờ,
                                 interval right-censored.

Tổng elapsed as-of 16:00 = 180 phút.
Final resolution time     = UNKNOWN.
Closed time               = UNKNOWN.
SLA due                    = 17:00, chưa tới.
```

T106 **đã trôi qua 180 phút** nhưng chưa hoàn thành. Nó là một dữ kiện về **aging/WIP và chờ bên ngoài**, không phải một quan sát “lead time bằng 180 phút” của nhóm ticket hoàn tất và càng không phải “lead time bằng 0”.

## 7. Bảng case-level: chọn đúng mẫu số cho từng KPI

### 7.1. Kết quả trực tiếp từ sáu trace

| Ticket | Created | First RESOLVED | Final RESOLVED | CLOSED | Lead-to-final (phút) | QUEUED (phút) | IN_PROGRESS (phút) | WAIT_EXTERNAL (phút) |
|:--|:--|:--|:--|:--|--:|--:|--:|--:|
| **T101** | 09:00 | 12:00 | 12:00 | 12:10 | **180** | **40** | **60** | **60** |
| **T102** | 09:15 | 11:00 | 11:00 | 11:15 | **105** | **30** | **45** | **0** |
| **T103** | 10:00 | 12:00 | 14:00 | 14:20 | **240** | **50** | **120** | **0** |
| **T104** | 10:30 | 15:00 | 15:00 | 15:15 | **270** | **30** | **90** | **120** |
| **T105** | 11:00 | 13:00 | 13:00 | 13:10 | **120** | **40** | **60** | **0** |
| **T106** | 13:00 | — | — | — | **Chưa biết** | **30** | **30** | **90 tính tới snapshot** |

Tính đến **04/11 16:00 giờ Việt Nam**, có **6 ticket được tạo**, **5 ticket đã closed**, **1 ticket đang mở ở WAITING_EXTERNAL**. Tính chất này đúng với bộ số giả định: không có backlog từ trước và không có ticket nào bị loại khỏi mẫu.

### 7.2. Lead time hoàn tất, mean và median

Trong **5 ticket có final RESOLVED và CLOSED**:

\[
\mathrm{LeadMinutes}
=[180,105,240,270,120].
\]

Trung bình:

\[
\bar t=\frac{180+105+240+270+120}{5}
=\frac{915}{5}
=\boxed{183\ \mathrm{phút}}.
\]

Sắp xếp: `[105,120,180,240,270]`, nên **median = 180 phút**.

**Mẫu số là 5 ticket hoàn tất, không phải 6 ticket tạo.** Đây là chỉ số theo **completed cohort tại snapshot**, có thể **thiên lệch về ticket giải quyết nhanh** nếu còn nhiều ticket lâu chưa xong. Để đánh giá một cohort intake nhất định có right-censoring, cần kèm tỷ lệ hoàn thành/maturity hoặc phương pháp time-to-event phù hợp.

### 7.3. Tổng/mean thời gian theo trạng thái

Chỉ tính **interval trước final resolution** của năm ticket hoàn tất:

| Thành phần thời gian | Tổng (phút) | Trung bình trên 5 ticket (phút) |
|:--|--:|--:|
| CREATED (chờ triage bắt đầu) | **70** | **14** |
| TRIAGING (ở bước phân loại) | **60** | **12** |
| QUEUED (hàng đợi) | **190** | **38** |
| IN_PROGRESS (trạng thái xử lý) | **375** | **75** |
| WAITING_EXTERNAL | **180** | **36** |
| RESOLVED chờ reopen (T103) | **30** | **6** |
| REOPENED chờ queue (T103) | **10** | **2** |
| **Tổng** | **915** | **183** |

Kiểm:

\[
70+60+190+375+180+30+10
=\boxed{915\ \mathrm{phút}}.
\]

**Các state times ở đây là thời gian đồng hồ một ticket nằm trong state**, không phải giờ công. Nếu hai ticket cùng `IN_PROGRESS` trong một khoảng, cộng state durations có thể lớn hơn số phút đồng hồ của một nhân viên.

**T106 đang mở** đóng góp thêm 15 +15 +30 +30 +90 = **180 phút quan sát** tới snapshot, nhưng **không** nằm trong bảng trung bình của 5 case hoàn tất. Nếu tính WIP burden theo cả 6 case, phải ghi rõ đây là phần **tính đến snapshot**, không phải tổng duration đầy đủ.

### 7.4. Queue và external wait nói lên điều gì?

Trong 5 ticket hoàn tất:

```text
Total queued = 40+30+50+30+40 = 190 phút.
Mean queued = 190/5 = 38 phút.
Median queued = median(30,30,40,40,50) = 40 phút.

Total external wait = 60+0+0+120+0 = 180 phút.
Mean external wait over ALL completed cases = 180/5
                                         = 36 phút.
Among 2 completed cases that ever waited externally:
  mean external wait = (60+120)/2 = 90 phút.
```

**36 và 90 phút là hai chỉ số khác nhau do mẫu số khác nhau.** Không ghi “thời gian chờ đối tác trung bình 36 phút ở những ticket có chờ” khi thực tế 36 phút là trung bình **trên tất cả ticket hoàn tất**, kể cả ticket không chờ.

T104 có chờ bên ngoài **120 phút**, dài nhất trong các ticket hoàn tất. Đây là điểm cần điều tra **đầu tiên**, không phải chứng minh đội đối tác đang làm chậm mọi ticket hoặc tạo ra toàn bộ độ trễ.

### 7.5. Throughput, arrival volume và WIP

Trong bộ giả định này, không có backlog đầu ngày:

\[
\mathrm{EndingWIP}
=\mathrm{StartingWIP}+\mathrm{Arrivals}
-\mathrm{Closed}
=0+6-5=\boxed{1\ \mathrm{ticket}}.
\]

Tại snapshot:

```text
Arrivals (CREATED)      = 6 ticket.
Final resolved & closed = 5 ticket.
Currently open WIP      = 1 ticket (T106 WAITING_EXTERNAL).
Reopen transitions      = 1 (T103).
Cases ever reopened     = 1/6 = 16,67% trên tất cả arrivals.
Reopen among closed     = 1/5 = 20,00% trong các case closed.
```

Không dùng **16,67%** và **20,00%** như hai cách viết cho cùng một tỷ lệ — định nghĩa mẫu số khác nhau. Cả hai là tỷ lệ *as-of*, có thể thay đổi khi case mới đủ thời gian để bị reopen. Với đội dịch vụ muốn đo “reopen trong 7 ngày sau resolved”, cần cohort đủ 7 ngày sau giải quyết và quy tắc reopen window, tránh đánh giá sai ticket mới resolved.

### 7.6. WIP theo trạng thái chứ không chỉ tổng

Tại 16:00:

| State | Số ticket đang ở state đó |
|:--|--:|
| CREATED | 0 |
| TRIAGING | 0 |
| QUEUED | 0 |
| IN_PROGRESS | 0 |
| WAITING_EXTERNAL | **1** |
| RESOLVED chưa CLOSED | 0 |
| REOPENED | 0 |
| CLOSED | **5**, **không** tính là WIP |

**WIP=1** không có nghĩa “chỉ có một ticket được xử lý cả ngày”; nó là **stock ở thời điểm snapshot**. Throughput là **flow qua một khoảng thời gian**. Hai loại số không thể hoán đổi.

## 8. SLA: deadline, cửa sổ trưởng thành và trường hợp đang mở

### 8.1. Hợp đồng SLA giả định

Trong bài:

- **SLA objective:** ticket có final resolution **không quá 240 phút** kể từ `CREATED`.
- **Clock:** giờ thực liên tục (**elapsed calendar minutes**), **không tạm dừng** khi `WAITING_EXTERNAL`.
- **Deadline:** `due_at = created_at + 240 phút`.
- **Boundary:** final resolution **đúng `due_at`** được tính **đạt**; sau deadline là không đạt.
- **Final outcome:** ticket đã `CLOSED` mà không có reopen trước snapshot, lấy lần `RESOLVED` cuối. Case chưa hoàn thành có outcome **pending**, không gán lead time 0.
- **Snapshot:** 04/11/2026 **16:00** giờ Việt Nam. Maturity để kết luận pass/fail cho cohort intake: `due_at ≤ snapshot` **và** dữ liệu event đã được đối soát đầy đủ tới snapshot theo giả định.

Đây là chính sách **minh họa**. Trong sản phẩm thật, SLA có thể theo ưu tiên, kênh, lịch 8×5, ngày nghỉ, pause rule, ngoại lệ và loại ticket; chỉ số phải dựa trên **SLA policy version đã được duyệt**.

### 8.2. Từng deadline

| Ticket | Created | Due = Created + 240m | Final RESOLVED | SLA as-of 16:00 |
|:--|:--|:--|:--|:--|
| **T101** | 09:00 | **13:00** | **12:00** | **PASS** (sớm 60m) |
| **T102** | 09:15 | **13:15** | **11:00** | **PASS** (sớm 135m) |
| **T103** | 10:00 | **14:00** | **14:00** | **PASS** (đúng ranh giới) |
| **T104** | 10:30 | **14:30** | **15:00** | **BREACH** (trễ 30m) |
| **T105** | 11:00 | **15:00** | **13:00** | **PASS** (sớm 120m) |
| **T106** | 13:00 | **17:00** | **Chưa có** | **PENDING** (deadline tương lai) |

Nếu một dashboard lấy **first resolution** của T103 là 12:00, cũng báo PASS, nhưng sẽ **không thể giải thích đúng lead time và reopen**. Một case khác hoàn toàn có thể first resolved đúng hạn rồi **final resolved sau hạn**; vì vậy cần khóa **first vs final** theo hợp đồng.

### 8.3. Tỷ lệ SLA tại snapshot

Có **5 ticket đã qua deadline và có outcome chốt** (T101–T105):

\[
\mathrm{SLAPassRate}_{\mathrm{matured}}
=\frac{4}{5}
=\boxed{80\%}.
\]

**T106 còn chưa tới deadline 17:00**, không được mặc định **FAIL** hoặc **PASS** ở snapshot 16:00. Nếu lấy mẫu số cả 6 sẽ thành `4/6=66,67\%`, một phép đo sai với KPI “SLA của những ticket đã đủ cơ hội đánh giá” tại snapshot.

**Lưu ý về chọn mẫu:** Trong bộ ví dụ, 5 ticket đã qua due đều closed, nên “4/5 completed” tình cờ bằng “4/5 matured”. Trong dữ liệu thật:

- Có ticket **đã quá due nhưng vẫn OPEN** → phải tính **BREACH**, không loại khỏi mẫu số để làm đẹp SLA.
- Có ticket **đang OPEN nhưng chưa tới due** → **PENDING**.
- Có ticket **resolved chưa closed** → status phụ thuộc metric contract về final resolution, reopen grace và closure.

Một biểu thức vận hành hữu ích (khi source complete):

```text
MATURED case:
  due_at <= snapshot

PASS:
  reliable final_resolved_at <= due_at
  và outcome đã được xác nhận theo policy.

BREACH:
  matured nhưng không có một final resolution đúng hạn,
  bao gồm OPEN quá due và case final_resolved_at > due_at.

PENDING:
  chưa tới due và chưa thể quyết định outcome cuối.

DATA_ISSUE:
  thiếu created timestamp, xung đột transitions,
  không biết policy hoặc source watermark chưa đạt.
```

**Không** sử dụng `first_resolved_at` làm final resolution trong phép phân loại nếu hợp đồng SLA yêu cầu **giải pháp cuối được chấp nhận**.

### 8.4. Nếu SLA tạm dừng trong WAITING_EXTERNAL?

Nếu quy tắc thật cho phép pause khi chờ đối tác, T104 có wait **120 phút**; elapsed lead 270, nhưng **running SLA time** theo giả định pause toàn bộ wait chỉ còn `270−120=150 phút`, có thể từ BREACH chuyển thành PASS.

Vì vậy **bản chất SLA khác nhau**:

- **Elapsed SLA:** 270 phút, không pause → **BREACH** nếu giới hạn 240.
- **Pause-eligible SLA:** 150 phút tích lũy (giả sử waiting được pause hoàn toàn) → **PASS** nếu giới hạn 240.

Không đổi chính sách SLA sau khi thấy số bất lợi. Cần định nghĩa trước **state nào pause**, timestamp bắt đầu/kết thúc pause, **tối đa bao lâu**, ngày làm việc và cách báo cho khách hàng. Trong bài, **SLA chính** là **không pause**.

### 8.5. Một case chưa hoàn thành có thể đã vi phạm

T106 đang chờ ở 16:00 nhưng deadline là 17:00 nên `PENDING`. Nếu snapshot thành 18:00 và T106 vẫn chưa resolved:

\[
\mathrm{Elapsed}=18{:}00-13{:}00=300\ \mathrm{phút}>240,
\]

nên **BREACH** dù chưa có event RESOLVED. Không đợi ticket đóng mới phát hiện trễ hạn; cần alert **time-to-due/overdue** trên WIP theo trạng thái.

## 9. Những bẫy diễn giải thường gặp

### 9.1. “Thời gian chờ” có nhiều nghĩa

| Metric | Định nghĩa trong bài | Giá trị minh họa |
|:--|:--|:--|
| **Queue time** | Tổng dwell trong `QUEUED` trước final resolved. | T103 **50 phút** qua 2 lượt. |
| **External waiting** | Tổng dwell trong `WAITING_EXTERNAL` trước final resolved. | T104 **120 phút**. |
| **Time to first handling** | `first IN_PROGRESS − CREATED`. | T101 **60 phút**. |
| **Time to final resolution** | `final RESOLVED − CREATED`. | T103 **240 phút**. |
| **Time to closure** | `CLOSED − CREATED`. | T103 **260 phút**. |
| **Aging of open WIP** | `snapshot − CREATED` với case còn mở. | T106 **180 phút**, chưa phải resolution. |
| **Post-resolution closure lag** | `CLOSED − final RESOLVED`. | T103 **20 phút**. |

Không gọi tất cả là “processing time” rồi so giữa các nhóm. Mỗi KPI có **tử số/mẫu số/time zero và censoring rule** riêng.

### 9.2. Cộng thời gian các bước song song có thể đếm đôi

Ví dụ một ticket sau triage khởi tạo **hai kiểm tra song song**:

```text
10:00: Task X bắt đầu, kết thúc 11:00 (60 phút).
10:15: Task Y bắt đầu, kết thúc 11:15 (60 phút).
11:15: Cả hai đã xong, ticket được chuyển bước tiếp.
```

Tổng **task durations** = `60+60=120 phút công việc theo task states`, nhưng **elapsed wall-clock từ 10:00 đến 11:15 chỉ 75 phút**. Nếu ticket phải chờ cả X và Y, phần nằm trên **critical path** quyết định thời điểm tiếp tục; không cộng hai branch song song để giả thời gian khách phải chờ.

Để đo quy trình có parallelism, cần `task_id, parent_case_id, start/end, dependencies, branch_id` và một logic **join/gateway**. Chỉ sắp event của hai task theo timestamp thành một chuỗi case có thể làm sai ngữ nghĩa.

### 9.3. “Đã giải quyết” khác “đã đóng”, reopen và chuyển ngược

T103 đã vào `RESOLVED` hai lần; nếu đếm `COUNT(events WHERE state='RESOLVED')=2` thành hai ticket hoàn tất, throughput sẽ bị thổi phồng. Nếu lấy **lần đầu resolved** làm lead-time cuối, ta bỏ sót 120 phút từ lần resolved thứ nhất đến lần cuối.

Khi có reopen, cần quyết định:

- Throughput dựa trên **case_id duy nhất** hay số **resolution actions**?
- SLA kết thúc tại **first meaningful response** hay **final accepted solution**?
- Reopen window là 24h, 7 ngày hay không giới hạn?
- Khi case CLOSED bị reopen, cùng case hay tạo follow-up case theo policy?

Mọi bảng KPI phải ghi rõ định nghĩa này, không dùng một trường `status='done'` chung cho tất cả.

### 9.4. Case mix và ưu tiên ảnh hưởng so sánh

Giả sử nhóm A xử lý ticket đơn giản, nhóm B xử lý ticket có đối tác; mean lead time của B có thể cao hơn **mà không phải B vận hành kém hơn**. Trước khi so năng suất giữa đội/người:

- Phân tầng theo severity, channel, product, customer tier, cần đối tác hay không — **ưu tiên các thuộc tính đã biết trước khi xử lý**.
- So cùng **SLA policy** và calendar.
- Kiểm thay đổi tỷ lệ ticket complex và volume.
- Hiển thị cả mean, median, phân phối, percentiles và tail WIP aging khi có đủ mẫu.
- Cân nhắc assignment fairness; đội xử lý nhiều case khó có thể có total time cao nhưng giá trị xử lý cũng cao.

Không kết luận nguyên nhân chỉ từ thứ hạng leaderboards.

## 10. Thiết kế event log và bảng kết quả đủ dùng trong production

### 10.1. Event log bất biến (append-only)

Một bảng `workflow_events_raw` nên chứa:

| Trường | Kiểu/ý nghĩa | Kiểm tra |
|:--|:--|:--|
| `tenant_id` | Chủ sở hữu case/event, nếu đa khách hàng. | Có namespace rõ; không join khác tenant. |
| `event_id` | Định danh kinh tế của event, không phải request retry. | Unique trong namespace của nguồn. |
| `case_id` | ID ticket xuyên chu kỳ, ổn định khi reopen. | Không null, có case được đăng ký. |
| `event_type` | `STATE_ENTERED`, `COMMENTED`, `ASSIGNED`, `SLA_PAUSED`... | Phân biệt state transition với event chỉ là mốc. |
| `from_state` / `to_state` | State trước/sau nếu event là transition. | Theo transition matrix và process version. |
| `effective_at_utc` | Thời điểm nghiệp vụ thực sự diễn ra. | Timezone-aware, không tương lai bất hợp lệ. |
| `source_sequence` | Thứ tự do nguồn đảm bảo khi timestamp trùng. | Không suy từ warehouse ingestion nếu thiếu. |
| `recorded_at_utc` / `ingested_at_utc` | Thời điểm hệ thống ghi/nhận dữ liệu. | Đo event delay, watermark, revisions. |
| `actor_id` / `actor_role` | Người/hệ thống thực hiện chuyển trạng thái. | Có privacy/access controls thích hợp. |
| `reason_code` | Lý do chờ, reopen, escalated, cancel... | Có danh mục chuẩn và unknown code. |
| `process_version` | Phiên bản state machine/guard. | Tránh dùng policy mới cho dữ liệu cũ. |
| `correlation_id` / `task_id` | Liên kết tới tác vụ con/call đối tác. | Phân biệt parallelism và retry. |

Không nên tự **sửa lịch sử raw events** khi có callback đến muộn. Hãy dùng:

1. **Raw immutable log** để giữ nguồn và phản hồi thực tế.
2. **Canonical event table** để dedup, version và chọn effective timestamp tin cậy.
3. **Intervals fact** từ canonical state transitions.
4. **Case summary mart** theo `snapshot_at`, metric version và policy version.

Mỗi lớp có grain riêng và quy tắc kiểm riêng. Một lỗi ở nguồn phải được phát hiện trước khi trở thành insight cuối.

### 10.2. Bảng interval hỗ trợ truy vấn như thế nào?

```text
case_id | state            | entered_at_utc | exited_at_utc | censored
------- | ---------------- | -------------- | ------------- | --------
T101    | QUEUED           | 02:20Z         | 03:00Z       | false
T101    | IN_PROGRESS      | 03:00Z         | 03:30Z       | false
T101    | WAITING_EXTERNAL | 03:30Z         | 04:30Z       | false
T101    | IN_PROGRESS      | 04:30Z         | 05:00Z       | false
T106    | WAITING_EXTERNAL | 07:30Z         | 09:00Z       | true

Tất cả giờ Z trên cùng ngày UTC 04/11/2026.
T106: exited_at_utc=09:00Z là mốc CẮT SNAPSHOT,
      không phải một STATE_EXIT event thật.
```

Truy vấn theo interval có thể tính **state duration, interval overlap, WIP tại một thời điểm**, nhưng cần luôn giữ `is_censored` để không nhầm mốc snapshot với chuyển trạng thái thực.

### 10.3. Bảng case summary và metric contract

Một bảng `workflow_case_metrics` ở grain:

```text
tenant_id
case_id
process_version
metric_version
snapshot_at_utc
created_at_utc
first_resolved_at_utc
final_resolved_at_utc (nullable)
closed_at_utc (nullable)
current_state_as_of
first_handling_at_utc (nullable)
lead_to_final_minutes (nullable)
elapsed_open_minutes (nullable)
queue_minutes_as_of
in_progress_minutes_as_of
external_wait_minutes_as_of
reopen_count
due_at_utc
sla_status = PASS / BREACH / PENDING / DATA_ISSUE
source_complete_through_utc
```

**Không dùng một field `duration_minutes` không có hậu tố** để vừa biểu thị completed lead time vừa biểu thị aging của open cases. Nếu cùng bảng có cả hai, một cột là `lead_to_final_minutes` (NULL khi chưa final), một cột là `elapsed_open_minutes` (NULL khi đã closed hoặc theo hợp đồng). Dashboard phải đọc đúng cột.

### 10.4. Tách các thời gian theo “calendar vs business hours”

Với time interval thực:

\[
\mathrm{ElapsedMinutes}
=t_{\mathrm{end}}-t_{\mathrm{start}}
\]

theo UTC instants.

Nếu SLA tính **giờ làm việc**, cần hàm:

\[
\mathrm{BusinessMinutes}
=\sum_{d}\mathrm{Overlap}(
[t_{start},t_{end}),\mathrm{WorkingWindows}_d),
\]

sau khi xử lý calendar IANA timezone, ngày nghỉ, ca đêm và rule pause. Cách tính `\text{end}−\text{start}` có thể **quá lớn** nếu qua cuối tuần, hoặc khác biệt khi DST.

Trong bộ số hiện tại, tất cả event nằm trong ngày và SLA được định nghĩa là **elapsed**, nên không cần business calendar. Không lén thay bằng `8h working day`.

### 10.5. Kiểm conformance và process variants

Các case có chuỗi riêng:

```text
T101: Created → Triaging → Queued → InProgress
      → WaitingExternal → InProgress → Resolved → Closed.

T102: Created → Triaging → Queued → InProgress
      → Resolved → Closed.

T103: Created → Triaging → Queued → InProgress
      → Resolved → Reopened → Queued → InProgress
      → Resolved → Closed.

T104: giống T101, khác thời gian.
T105: giống T102, khác thời gian.
T106: Created → Triaging → Queued → InProgress
      → WaitingExternal (đang mở).
```

Ở snapshot:

- **Path không external, không reopen, đóng xong:** T102, T105 → **2 case**.
- **Path có external, đóng xong:** T101, T104 → **2 case**.
- **Path reopen, đóng xong:** T103 → **1 case**.
- **Path external, vẫn đang mở:** T106 → **1 case**, **không** coi là một completed variant ngang với các case đã đóng.

Nếu phân tích process mining, có thể tạo **directly-follows graph**, nhưng tần suất cạnh phải nói rõ đếm theo **sự kiện chuyển tiếp** hay theo **case chứa cạnh**. Một case có thể đi qua cạnh `QUEUED→IN_PROGRESS` nhiều lần; cộng cạnh không phải số ticket.

## 11. Python/pandas: dựng event log và trạng thái có thể tái lập

Ví dụ dưới đây **tự tạo đúng 43 state-entry events** từ mục 5. Mọi timestamp dùng UTC sau khi parse offset `+07:00`. Code được viết để học viên tự chạy trong môi trường có `pandas` và `numpy`; trong quy trình soạn bài này **không thực thi mã mẫu**.

### 11.1. Khai báo trace và chuẩn hóa event time

```python
import numpy as np
import pandas as pd

SNAPSHOT = pd.Timestamp("2026-11-04T16:00:00+07:00").tz_convert("UTC")
SLA_MINUTES = 240

# Một tuple = một state-entry event của case, không phải
# một bản ghi mỗi phút. Toàn bộ giờ là địa phương VN.
traces = {
    "T101": [
        ("09:00", "CREATED"),
        ("09:10", "TRIAGING"),
        ("09:20", "QUEUED"),
        ("10:00", "IN_PROGRESS"),
        ("10:30", "WAITING_EXTERNAL"),
        ("11:30", "IN_PROGRESS"),
        ("12:00", "RESOLVED"),
        ("12:10", "CLOSED"),
    ],
    "T102": [
        ("09:15", "CREATED"),
        ("09:30", "TRIAGING"),
        ("09:45", "QUEUED"),
        ("10:15", "IN_PROGRESS"),
        ("11:00", "RESOLVED"),
        ("11:15", "CLOSED"),
    ],
    "T103": [
        ("10:00", "CREATED"),
        ("10:20", "TRIAGING"),
        ("10:30", "QUEUED"),
        ("11:00", "IN_PROGRESS"),
        ("12:00", "RESOLVED"),
        ("12:30", "REOPENED"),
        ("12:40", "QUEUED"),
        ("13:00", "IN_PROGRESS"),
        ("14:00", "RESOLVED"),
        ("14:20", "CLOSED"),
    ],
    "T104": [
        ("10:30", "CREATED"),
        ("10:45", "TRIAGING"),
        ("11:00", "QUEUED"),
        ("11:30", "IN_PROGRESS"),
        ("12:00", "WAITING_EXTERNAL"),
        ("14:00", "IN_PROGRESS"),
        ("15:00", "RESOLVED"),
        ("15:15", "CLOSED"),
    ],
    "T105": [
        ("11:00", "CREATED"),
        ("11:10", "TRIAGING"),
        ("11:20", "QUEUED"),
        ("12:00", "IN_PROGRESS"),
        ("13:00", "RESOLVED"),
        ("13:10", "CLOSED"),
    ],
    "T106": [
        ("13:00", "CREATED"),
        ("13:15", "TRIAGING"),
        ("13:30", "QUEUED"),
        ("14:00", "IN_PROGRESS"),
        ("14:30", "WAITING_EXTERNAL"),
    ],
}

rows = []
for case_id, transitions in traces.items():
    for local_hm, state in transitions:
        rows.append((case_id, local_hm, state))

events = pd.DataFrame(
    rows, columns=["case_id", "local_hm", "state"]
)
events["event_id"] = [
    f"EV-{i:03d}" for i in range(1, len(events)+1)
]
events["event_at_utc"] = pd.to_datetime(
    "2026-11-04T" + events["local_hm"] + ":00+07:00",
    utc=True,
)
events = events.sort_values(
    ["case_id", "event_at_utc", "event_id"]
).reset_index(drop=True)

assert len(events) == 43
assert events["event_id"].is_unique
assert events["case_id"].nunique() == 6
assert events["event_at_utc"].le(SNAPSHOT).all()
assert not events.duplicated(
    ["case_id", "event_at_utc"]
).any()  # Ví dụ không có ties; dữ liệu thật cần sequence.
assert events["event_at_utc"].notna().all()

print(events[[
    "event_id", "case_id", "state", "event_at_utc"
]].head(8).to_string(index=False))
```

### 11.2. Kiểm state machine trước khi đo duration

```python
# "from_state -> tập to_state" theo policy minh họa.
allowed = {
    "CREATED": {"TRIAGING"},
    "TRIAGING": {"QUEUED"},
    "QUEUED": {"IN_PROGRESS"},
    "IN_PROGRESS": {"WAITING_EXTERNAL", "RESOLVED"},
    "WAITING_EXTERNAL": {"IN_PROGRESS"},
    "RESOLVED": {"REOPENED", "CLOSED"},
    "REOPENED": {"QUEUED"},
    "CLOSED": set(),
}

def validate_trace(one_case):
    seq = one_case["state"].tolist()
    assert len(seq) > 0 and seq[0] == "CREATED"
    assert all(s in allowed for s in seq)
    for previous, current in zip(seq[:-1], seq[1:]):
        assert current in allowed[previous], (
            f"Invalid transition: {previous} -> {current}"
        )
    assert all(
        a < b for a, b in zip(
            one_case["event_at_utc"].iloc[:-1],
            one_case["event_at_utc"].iloc[1:]
        )
    )

for _, one in events.groupby("case_id", sort=False):
    validate_trace(one)

# Chỉ ticket T103 có một event REOPENED.
reopen_counts = (
    events.loc[events.state.eq("REOPENED")]
    .groupby("case_id").size()
)
assert reopen_counts.to_dict() == {"T103": 1}
```

**Caveat:** ở hệ thống thật có thể có SLA cancel, reassignment hoặc escalation không đổi state. Hãy xây đúng transition matrix của process version tương ứng; code minh họa sẽ raise khi gặp transition ngoài mô hình, **không** có nghĩa mọi path thực tế đó sai nghiệp vụ.

### 11.3. Dựng interval bằng `shift(-1)` và cắt case chưa kết thúc ở snapshot

```python
events["next_at_utc"] = (
    events.groupby("case_id")["event_at_utc"].shift(-1)
)
events["is_right_censored"] = (
    events["next_at_utc"].isna()
    & events["state"].ne("CLOSED")
)
events["interval_end_utc"] = (
    events["next_at_utc"].fillna(SNAPSHOT)
)

# CLOSED terminal KHÔNG có processing dwell tới snapshot.
events.loc[
    events["state"].eq("CLOSED"), "interval_end_utc"
] = pd.NaT
events["dwell_minutes"] = (
    events["interval_end_utc"] - events["event_at_utc"]
).dt.total_seconds() / 60

valid = events["state"].ne("CLOSED")
assert events.loc[valid, "dwell_minutes"].ge(0).all()
assert events.loc[~valid, "dwell_minutes"].isna().all()
assert events["is_right_censored"].sum() == 1
assert events.loc[
    events["is_right_censored"], "case_id"
].tolist() == ["T106"]
assert events.loc[
    events["is_right_censored"], "state"
].tolist() == ["WAITING_EXTERNAL"]
assert events.loc[
    events["is_right_censored"], "dwell_minutes"
].iloc[0] == 90

# Các interval của một ticket không đè lên nhau;
# 16:00 ở T106 là mốc cắt, KHÔNG phải event mới.
assert len(events.loc[events.case_id.eq("T106")]) == 5
```

### 11.4. Case-level summary: first/final resolution khác nhau

```python
def summarize_case(one):
    case_id = one["case_id"].iloc[0]
    created = one.loc[
        one["state"].eq("CREATED"), "event_at_utc"
    ].iloc[0]
    resolves = one.loc[
        one["state"].eq("RESOLVED"), "event_at_utc"
    ]
    closes = one.loc[
        one["state"].eq("CLOSED"), "event_at_utc"
    ]

    # Trong bộ dữ liệu: ticket có final resolved đều CLOSED.
    # Không gán một RESOLVED còn mở là "final" không chắc chắn.
    final_resolved = (
        resolves.max() if len(closes) and len(resolves)
        else pd.NaT
    )
    return {
        "case_id": case_id,
        "created_at": created,
        "first_resolved_at": (
            resolves.min() if len(resolves) else pd.NaT
        ),
        "final_resolved_at": final_resolved,
        "closed_at": (
            closes.min() if len(closes) else pd.NaT
        ),
        "current_state": one["state"].iloc[-1],
        "reopen_count": int(one["state"].eq("REOPENED").sum()),
    }

case_rows = [
    summarize_case(one)
    for _, one in events.groupby("case_id", sort=False)
]
cases = pd.DataFrame(case_rows).sort_values(
    "case_id"
).reset_index(drop=True)
for col in (
    "created_at", "first_resolved_at",
    "final_resolved_at", "closed_at"
):
    cases[col] = pd.to_datetime(cases[col], utc=True)

cases["lead_final_min"] = (
    cases["final_resolved_at"] - cases["created_at"]
).dt.total_seconds() / 60
cases["lead_first_min"] = (
    cases["first_resolved_at"] - cases["created_at"]
).dt.total_seconds() / 60
cases["age_as_of_min"] = (
    SNAPSHOT - cases["created_at"]
).dt.total_seconds() / 60
cases["due_at"] = (
    cases["created_at"] + pd.Timedelta(minutes=SLA_MINUTES)
)
cases["closed_flag"] = cases["closed_at"].notna()

expected_leads = {
    "T101": 180.0, "T102": 105.0,
    "T103": 240.0, "T104": 270.0,
    "T105": 120.0,
}
for case_id, minutes in expected_leads.items():
    actual_value = cases.loc[
        cases.case_id.eq(case_id), "lead_final_min"
    ].iloc[0]
    assert actual_value == minutes
assert pd.isna(
    cases.loc[cases.case_id.eq("T106"), "lead_final_min"].iloc[0]
)
assert cases["closed_flag"].sum() == 5
assert cases.loc[
    cases.case_id.eq("T103"), "lead_first_min"
].iloc[0] == 120
assert cases.loc[
    cases.case_id.eq("T103"), "lead_final_min"
].iloc[0] == 240
assert cases.loc[
    cases.case_id.eq("T106"), "age_as_of_min"
].iloc[0] == 180
```

### 11.5. Tính state durations **trước final resolution**

```python
resolved_lookup = (
    cases.set_index("case_id")["final_resolved_at"]
)
events["final_resolved_at"] = (
    events["case_id"].map(resolved_lookup)
)
pre_final = events.loc[
    events["final_resolved_at"].notna()
    & events["event_at_utc"].lt(events["final_resolved_at"])
    & events["state"].ne("CLOSED")
].copy()

state_matrix = (
    pre_final.groupby(["case_id", "state"])["dwell_minutes"]
    .sum().unstack(fill_value=0)
)

for state in [
    "CREATED", "TRIAGING", "QUEUED", "IN_PROGRESS",
    "WAITING_EXTERNAL", "RESOLVED", "REOPENED"
]:
    if state not in state_matrix.columns:
        state_matrix[state] = 0

assert state_matrix.loc["T101", "QUEUED"] == 40
assert state_matrix.loc["T101", "IN_PROGRESS"] == 60
assert state_matrix.loc["T101", "WAITING_EXTERNAL"] == 60
assert state_matrix.loc["T103", "QUEUED"] == 50
assert state_matrix.loc["T103", "IN_PROGRESS"] == 120
assert state_matrix.loc["T103", "RESOLVED"] == 30
assert state_matrix.loc["T103", "REOPENED"] == 10
assert state_matrix.loc["T104", "WAITING_EXTERNAL"] == 120

assert state_matrix["QUEUED"].sum() == 190
assert state_matrix["IN_PROGRESS"].sum() == 375
assert state_matrix["WAITING_EXTERNAL"].sum() == 180
assert state_matrix["CREATED"].sum() == 70
assert state_matrix["TRIAGING"].sum() == 60
assert state_matrix["RESOLVED"].sum() == 30
assert state_matrix["REOPENED"].sum() == 10
assert state_matrix.to_numpy().sum() == 915

for case_id, expected in expected_leads.items():
    assert state_matrix.loc[case_id].sum() == expected

finished = cases.loc[cases["closed_flag"]]
assert finished["lead_final_min"].mean() == 183
assert finished["lead_final_min"].median() == 180
assert state_matrix["QUEUED"].mean() == 38
assert state_matrix["IN_PROGRESS"].mean() == 75
assert state_matrix["WAITING_EXTERNAL"].mean() == 36
print(state_matrix.to_string())
```

**Hai điểm phải giữ đúng:**

1. Với T103, event `RESOLVED` **đầu tiên** là một interval có 30 phút trước khi reopen, nên nó nằm trong lead tới **final resolution**. Event `RESOLVED` **cuối** tại 14:00 **không** tính dwell trước final resolution.
2. Với T106, không có final resolved, nên nó không vào `state_matrix` của những case hoàn tất. Muốn báo WIP burden, tính intervals as-of của T106 **riêng**.

### 11.6. SLA và WIP as-of

```python
# SLA chính: elapsed 240 phút, không pause khi external wait.
cases["due_matured"] = cases["due_at"].le(SNAPSHOT)
cases["sla_status"] = np.select(
    [
        cases["due_matured"]
        & cases["closed_flag"]
        & cases["final_resolved_at"].le(cases["due_at"]),
        cases["due_matured"],
    ],
    ["PASS", "BREACH"],
    default="PENDING",
)

assert cases.set_index("case_id")["sla_status"].to_dict() == {
    "T101": "PASS",
    "T102": "PASS",
    "T103": "PASS",
    "T104": "BREACH",
    "T105": "PASS",
    "T106": "PENDING",
}
assert cases["due_matured"].sum() == 5
assert cases["sla_status"].eq("PASS").sum() == 4
assert cases["sla_status"].eq("BREACH").sum() == 1
assert 4 / 5 == 0.8

# Current state = sự kiện state-entry sau cùng cho mỗi case.
last_events = (
    events.sort_values(["case_id", "event_at_utc"])
    .groupby("case_id", sort=False).tail(1)
)
assert last_events.set_index("case_id")["state"].to_dict() == {
    "T101": "CLOSED", "T102": "CLOSED",
    "T103": "CLOSED", "T104": "CLOSED",
    "T105": "CLOSED", "T106": "WAITING_EXTERNAL",
}

arrivals = int(events["state"].eq("CREATED").sum())
closed = int(last_events["state"].eq("CLOSED").sum())
wip = int(last_events["state"].ne("CLOSED").sum())
assert arrivals == 6
assert closed == 5
assert wip == 1
assert arrivals - closed == wip

print(cases[[
    "case_id", "current_state", "lead_first_min",
    "lead_final_min", "age_as_of_min", "sla_status"
]].to_string(index=False))
print(f"Arrivals={arrivals} Closed={closed} WIP={wip}")
print("SLA pass rate matured:", 4/5)
```

**Cảnh báo khi áp dụng code:** biểu thức `due_matured` trong ví dụ cố tình tạo **cohort đã qua deadline** để tính tỷ lệ SLA. Một ticket **đóng sớm** trước deadline có thể đã xác nhận PASS ngay cả khi due chưa tới; nếu báo trạng thái operational thì tách **early confirmed PASS** khỏi mẫu **due-matured KPI**. Bộ dữ liệu này không có ticket nào closed sớm mà due chưa qua tại snapshot nên kết quả không xung đột.

## 12. Dùng kết quả để tìm điểm nghẽn thay vì chỉ vẽ biểu đồ

### 12.1. Bốn góc nhìn bổ sung

| Góc nhìn | Số từ bộ ví dụ | Câu hỏi bổ sung |
|:--|:--|:--|
| **Lead time hoàn tất** | Mean **183m**, median **180m** / 5 case closed. | Tail có dài hơn khi nhiều case phức tạp hơn không? |
| **Queue** | Mean **38m**/case closed. | Đến vì thiếu nhân sự, ưu tiên kém hay batch dispatch? |
| **External wait** | T104 **120m**, T101 **60m**; T106 **90m** đến snapshot. | Đối tác nào, reason code nào, có chủ động nhắc không? |
| **Rework/reopen** | T103 reopened một lần, lead final **240m**. | Vì giải pháp chưa đủ, thiếu thông tin hay policy đóng sớm? |

Một bản báo cáo có thể bắt đầu bằng câu:

> “Sáu ticket được tạo trước 16:00; năm đã đóng và một đang chờ bên ngoài. Trong năm ticket đóng, trung bình tới final resolution là **183 phút**, queue trung bình **38 phút** và external wait trung bình **36 phút** tính trên **toàn bộ năm case**. Theo SLA elapsed 240 phút, **4/5 case đủ hạn đạt**, T104 vi phạm 30 phút; T106 chưa tới due và vẫn chờ bên ngoài. T103 được giải quyết lần đầu sau 120 phút nhưng phải reopen, nên final resolution là **240 phút**.”

Đây là báo cáo **mô tả bộ dữ liệu giả định**, không phải kết quả suy rộng đáng tin cho cả tháng chỉ từ sáu trường hợp.

### 12.2. Ưu tiên điều tra dựa trên bằng chứng, không phải suy diễn

- **External wait T104 dài:** kiểm `reason_code, vendor, thời gian request/response, SLA nhà cung cấp; có thể có cơ hội escalation.
- **T103 reopen:** kiểm chất lượng giải pháp lần đầu, điều kiện nghiệm thu, churn sau resolution và handoff; cần biết nguyên nhân reopen.
- **QUEUED xuất hiện nhiều lượt:** kiểm workload theo phút, số agent online, batch process, mức ưu tiên và chuyển đội.
- **T106 đang chờ:** đặt alert trước due 17:00; không coi chờ từ 14:30 là breach trước hạn nếu policy không quy định.
- **Mean duration:** phân tầng theo severity/channel và kỳ khác trước khi so đội A/B, vì thành phần ticket có thể khác.

### 12.3. Quy trình cải tiến có thể kiểm chứng

```mermaid
flowchart TD
    A["Map event/state và QA"] --> B["Định nghĩa KPI + SLA version"]
    B --> C["Tách completed vs open/censored"]
    C --> D["Phân tầng lý do chờ, loại ticket, đội"]
    D --> E{"Có bằng chứng điểm nghẽn?"}
    E -->|Chưa| F["Bổ sung event, audit hoặc sampling"]
    E -->|Có| G["Chọn biện pháp + metric guardrails"]
    G --> H["Pilot/rollout có nhóm so sánh nếu khả thi"]
    H --> I["Theo dõi lead, SLA, WIP, chất lượng"]
    F --> D
```

Ví dụ một biện pháp là tự động gửi reminder cho đối tác sau 30 phút chờ. **Không được tự khẳng định sẽ tiết kiệm 90 phút** từ việc thấy T104 đợi 120 phút: đối tác có thể không trả lời sớm hơn, hoặc reminder gây thêm tải. Nên đo **before/after có kiểm soát mùa vụ** hoặc dùng thử nghiệm khi đủ đơn vị, theo dõi response time, chất lượng xử lý và tỷ lệ reopen.

## 13. R cơ bản: tái tạo intervals, lead time và SLA

Ví dụ sau sử dụng **base R**, không phụ thuộc package ngoài, và tái tạo chính xác bộ số sáu ticket. Timezone dùng `Asia/Ho_Chi_Minh`; trên môi trường Windows cần bảo đảm IANA timezone được hỗ trợ đúng. Mã dành cho học viên tự thực hành; **không chạy R trong quá trình soạn bài**.

### 13.1. Tạo event log từ các trace

```r
TZ <- "Asia/Ho_Chi_Minh"
day <- "2026-11-04"
snapshot <- as.POSIXct(
  paste(day, "16:00"),
  format="%Y-%m-%d %H:%M", tz=TZ
)

# Mỗi chuỗi gồm "HH:MM STATE" của một state-entry event.
traces <- list(
  T101=c(
    "09:00 CREATED", "09:10 TRIAGING", "09:20 QUEUED",
    "10:00 IN_PROGRESS", "10:30 WAITING_EXTERNAL",
    "11:30 IN_PROGRESS", "12:00 RESOLVED", "12:10 CLOSED"
  ),
  T102=c(
    "09:15 CREATED", "09:30 TRIAGING", "09:45 QUEUED",
    "10:15 IN_PROGRESS", "11:00 RESOLVED", "11:15 CLOSED"
  ),
  T103=c(
    "10:00 CREATED", "10:20 TRIAGING", "10:30 QUEUED",
    "11:00 IN_PROGRESS", "12:00 RESOLVED",
    "12:30 REOPENED", "12:40 QUEUED",
    "13:00 IN_PROGRESS", "14:00 RESOLVED", "14:20 CLOSED"
  ),
  T104=c(
    "10:30 CREATED", "10:45 TRIAGING", "11:00 QUEUED",
    "11:30 IN_PROGRESS", "12:00 WAITING_EXTERNAL",
    "14:00 IN_PROGRESS", "15:00 RESOLVED", "15:15 CLOSED"
  ),
  T105=c(
    "11:00 CREATED", "11:10 TRIAGING", "11:20 QUEUED",
    "12:00 IN_PROGRESS", "13:00 RESOLVED", "13:10 CLOSED"
  ),
  T106=c(
    "13:00 CREATED", "13:15 TRIAGING", "13:30 QUEUED",
    "14:00 IN_PROGRESS", "14:30 WAITING_EXTERNAL"
  )
)

rows <- list()
for (id in names(traces)) {
  for (entry in traces[[id]]) {
    parts <- strsplit(entry," ",fixed=TRUE)[[1]]
    rows[[length(rows)+1L]] <- data.frame(
      case_id=id, hm=parts[1], state=parts[2],
      stringsAsFactors=FALSE
    )
  }
}
events <- do.call(rbind,rows)
events$event_id <- sprintf(
  "EV-%03d",seq_len(nrow(events))
)
events$at <- as.POSIXct(
  paste(day,events$hm),
  format="%Y-%m-%d %H:%M",tz=TZ
)
events <- events[order(events$case_id,events$at),]
rownames(events) <- NULL
stopifnot(
  nrow(events)==43,
  length(unique(events$event_id))==43,
  length(unique(events$case_id))==6,
  all(!is.na(events$at)),
  all(events$at<=snapshot)
)
```

### 13.2. Kiểm chuyển trạng thái và dựng dwell interval

```r
allowed <- list(
  CREATED="TRIAGING",
  TRIAGING="QUEUED",
  QUEUED="IN_PROGRESS",
  IN_PROGRESS=c("WAITING_EXTERNAL","RESOLVED"),
  WAITING_EXTERNAL="IN_PROGRESS",
  RESOLVED=c("CLOSED","REOPENED"),
  REOPENED="QUEUED",
  CLOSED=character(0)
)

by_case <- split(events,events$case_id)
for (id in names(by_case)) {
  z <- by_case[[id]]
  stopifnot(z$state[1]=="CREATED")
  stopifnot(all(diff(as.numeric(z$at))>0))
  if (nrow(z)>1) {
    for (j in 2:nrow(z)) {
      stopifnot(
        z$state[j] %in% allowed[[z$state[j-1]]]
      )
    }
  }
}

# Khoảng cuối của OPEN case cắt ở snapshot.
# CLOSED là terminal nên không có duration sau closed.
pieces <- list()
for (id in names(by_case)) {
  z <- by_case[[id]]
  n <- nrow(z)
  last_end <- if (z$state[n]=="CLOSED") {
    as.POSIXct(NA_real_,origin="1970-01-01",tz=TZ)
  } else {
    snapshot
  }
  z$end_at <- c(z$at[-1],last_end)
  z$dwell_minutes <- as.numeric(
    difftime(z$end_at,z$at,units="mins")
  )
  z$right_censored <- is.na(
    c(z$at[-1],as.POSIXct(
      NA_real_,origin="1970-01-01",tz=TZ
    ))
  ) & z$state!="CLOSED"
  pieces[[id]] <- z
}
intervals <- do.call(rbind,pieces)
stopifnot(
  sum(intervals$right_censored)==1,
  intervals$case_id[intervals$right_censored]=="T106",
  intervals$state[intervals$right_censored]=="WAITING_EXTERNAL",
  intervals$dwell_minutes[intervals$right_censored]==90,
  all(intervals$dwell_minutes[
    intervals$state!="CLOSED"
  ]>=0)
)
```

**Phân biệt:** `right_censored=TRUE` ở T106 nghĩa là **interval bị cắt tại snapshot**, không nghĩa hệ thống tự chuyển khỏi WAITING_EXTERNAL lúc 16:00.

### 13.3. Case summaries và state totals

```r
na_time <- function() {
  as.POSIXct(NA_real_,origin="1970-01-01",tz=TZ)
}

case_rows <- list()
for (id in names(by_case)) {
  z <- by_case[[id]]
  created <- z$at[z$state=="CREATED"][1]
  rt <- z$at[z$state=="RESOLVED"]
  ct <- z$at[z$state=="CLOSED"]
  first_res <- if(length(rt)>0) min(rt) else na_time()
  final_res <- if(length(rt)>0 && length(ct)>0) {
    max(rt)
  } else {
    na_time()
  }
  closed <- if(length(ct)>0) min(ct) else na_time()
  case_rows[[id]] <- data.frame(
    case_id=id,created=created,first_res=first_res,
    final_res=final_res,closed=closed,
    last_state=tail(z$state,1),
    reopen_count=sum(z$state=="REOPENED"),
    stringsAsFactors=FALSE
  )
}
cases <- do.call(rbind,case_rows)
rownames(cases) <- NULL
cases$lead_final <- as.numeric(
  difftime(cases$final_res,cases$created,units="mins")
)
cases$lead_first <- as.numeric(
  difftime(cases$first_res,cases$created,units="mins")
)
cases$age_as_of <- as.numeric(
  difftime(snapshot,cases$created,units="mins")
)
cases$due <- cases$created+240*60

expected_leads <- c(
  T101=180,T102=105,T103=240,T104=270,T105=120
)
found <- cases$lead_final[
  match(names(expected_leads),cases$case_id)
]
stopifnot(
  all(found==unname(expected_leads)),
  is.na(cases$lead_final[cases$case_id=="T106"]),
  sum(!is.na(cases$closed))==5,
  cases$lead_first[cases$case_id=="T103"]==120,
  cases$lead_final[cases$case_id=="T103"]==240,
  cases$age_as_of[cases$case_id=="T106"]==180
)

states <- c(
  "CREATED","TRIAGING","QUEUED","IN_PROGRESS",
  "WAITING_EXTERNAL","RESOLVED","REOPENED"
)
totals <- list()
for (id in names(by_case)) {
  fin <- cases$final_res[cases$case_id==id]
  if (is.na(fin)) next  # Chưa final; không dùng như lead.
  z <- intervals[intervals$case_id==id &
                   intervals$at<fin,]
  values <- vapply(states,function(st) {
    sum(z$dwell_minutes[z$state==st],na.rm=TRUE)
  },numeric(1))
  totals[[id]] <- values
}
state_matrix <- do.call(rbind,totals)
stopifnot(
  nrow(state_matrix)==5,
  sum(state_matrix[,"QUEUED"])==190,
  sum(state_matrix[,"IN_PROGRESS"])==375,
  sum(state_matrix[,"WAITING_EXTERNAL"])==180,
  sum(state_matrix[,"CREATED"])==70,
  sum(state_matrix[,"TRIAGING"])==60,
  sum(state_matrix[,"RESOLVED"])==30,
  sum(state_matrix[,"REOPENED"])==10,
  sum(state_matrix)==915,
  all(rowSums(state_matrix)==expected_leads[
    rownames(state_matrix)
  ])
)

completed <- cases[!is.na(cases$closed),]
stopifnot(
  mean(completed$lead_final)==183,
  median(completed$lead_final)==180,
  mean(state_matrix[,"QUEUED"])==38,
  mean(state_matrix[,"IN_PROGRESS"])==75,
  mean(state_matrix[,"WAITING_EXTERNAL"])==36
)
```

### 13.4. SLA và WIP tại snapshot

```r
cases$due_matured <- cases$due<=snapshot
cases$sla <- ifelse(
  cases$due_matured,
  ifelse(
    !is.na(cases$closed) &
    !is.na(cases$final_res) &
    cases$final_res<=cases$due,
    "PASS","BREACH"
  ),
  "PENDING"
)

expected_sla <- c(
  T101="PASS",T102="PASS",T103="PASS",
  T104="BREACH",T105="PASS",T106="PENDING"
)
stopifnot(
  identical(
    as.character(cases$sla[
      match(names(expected_sla),cases$case_id)
    ]),
    unname(expected_sla)
  ),
  sum(cases$due_matured)==5,
  sum(cases$sla=="PASS")==4,
  sum(cases$sla=="BREACH")==1,
  sum(cases$sla=="PENDING")==1
)

closed_n <- sum(cases$last_state=="CLOSED")
wip_n <- sum(cases$last_state!="CLOSED")
arrivals <- nrow(cases)
stopifnot(
  arrivals==6,closed_n==5,wip_n==1,
  arrivals-closed_n==wip_n
)
print(cases[,c(
  "case_id","last_state","lead_first","lead_final",
  "age_as_of","sla"
)])
print(state_matrix)
cat("Mean lead final:",mean(completed$lead_final),"\n")
cat("SLA pass/matured:",4/5,"\n")
cat("Arrivals/closed/WIP:",arrivals,closed_n,wip_n,"\n")
```

**Giới hạn của mã R:** duration được xác định từ state-entry, không có timestamp đồng thời và mọi event đủ tới snapshot. Production cần source sequence, uniqueness theo namespace, as-of handling, QA clock skew, business calendar, hierarchical task và policy version. Không dùng script demo để xử lý mọi transition có thể xảy ra mà chưa kiểm process contract.

## 14. SQL/PostgreSQL: tạo lead intervals và SLA bằng window functions

SQL phù hợp khi event log nằm trong warehouse, nhưng cần **một dòng trên mỗi state-change event** trước khi dùng `LEAD`. Ví dụ PostgreSQL sau **tự chứa 43 event qua VALUES**, có `timestamptz` và tính theo event time timezone-aware.

### 14.1. Truy vấn hoàn chỉnh

```sql
-- PostgreSQL, dữ liệu giả định 04/11/2026 giờ Việt Nam.
-- Query tính một dòng/case. Không thay thế các QA provider.
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-04 16:00:00+07:00' AS as_of,
        INTERVAL '240 minutes' AS sla_interval
),
raw(case_id,local_hm,entered_state) AS (
    VALUES
    ('T101','09:00','CREATED'),
    ('T101','09:10','TRIAGING'),
    ('T101','09:20','QUEUED'),
    ('T101','10:00','IN_PROGRESS'),
    ('T101','10:30','WAITING_EXTERNAL'),
    ('T101','11:30','IN_PROGRESS'),
    ('T101','12:00','RESOLVED'),
    ('T101','12:10','CLOSED'),
    ('T102','09:15','CREATED'),
    ('T102','09:30','TRIAGING'),
    ('T102','09:45','QUEUED'),
    ('T102','10:15','IN_PROGRESS'),
    ('T102','11:00','RESOLVED'),
    ('T102','11:15','CLOSED'),
    ('T103','10:00','CREATED'),
    ('T103','10:20','TRIAGING'),
    ('T103','10:30','QUEUED'),
    ('T103','11:00','IN_PROGRESS'),
    ('T103','12:00','RESOLVED'),
    ('T103','12:30','REOPENED'),
    ('T103','12:40','QUEUED'),
    ('T103','13:00','IN_PROGRESS'),
    ('T103','14:00','RESOLVED'),
    ('T103','14:20','CLOSED'),
    ('T104','10:30','CREATED'),
    ('T104','10:45','TRIAGING'),
    ('T104','11:00','QUEUED'),
    ('T104','11:30','IN_PROGRESS'),
    ('T104','12:00','WAITING_EXTERNAL'),
    ('T104','14:00','IN_PROGRESS'),
    ('T104','15:00','RESOLVED'),
    ('T104','15:15','CLOSED'),
    ('T105','11:00','CREATED'),
    ('T105','11:10','TRIAGING'),
    ('T105','11:20','QUEUED'),
    ('T105','12:00','IN_PROGRESS'),
    ('T105','13:00','RESOLVED'),
    ('T105','13:10','CLOSED'),
    ('T106','13:00','CREATED'),
    ('T106','13:15','TRIAGING'),
    ('T106','13:30','QUEUED'),
    ('T106','14:00','IN_PROGRESS'),
    ('T106','14:30','WAITING_EXTERNAL')
),
events AS (
    SELECT
        r.case_id,r.entered_state,
        (
            '2026-11-04 ' || r.local_hm || ':00+07:00'
        )::timestamptz AS at_utc
    FROM raw r
),
ordered AS (
    SELECT
        *,
        LEAD(at_utc) OVER (
            PARTITION BY case_id ORDER BY at_utc
        ) AS next_at_utc,
        ROW_NUMBER() OVER (
            PARTITION BY case_id ORDER BY at_utc DESC
        ) AS reverse_rank
    FROM events
),
case_marks AS (
    SELECT
        case_id,
        MIN(at_utc) FILTER (
            WHERE entered_state='CREATED'
        ) AS created_at,
        MIN(at_utc) FILTER (
            WHERE entered_state='RESOLVED'
        ) AS first_resolved_at,
        MAX(at_utc) FILTER (
            WHERE entered_state='RESOLVED'
        ) AS last_resolved_at,
        MIN(at_utc) FILTER (
            WHERE entered_state='CLOSED'
        ) AS closed_at,
        COUNT(*) FILTER (
            WHERE entered_state='REOPENED'
        ) AS reopen_count
    FROM events
    GROUP BY case_id
),
intervals AS (
    SELECT
        o.case_id,o.entered_state,o.at_utc,o.next_at_utc,
        c.created_at,c.last_resolved_at,c.closed_at,
        CASE
            WHEN o.entered_state='CLOSED' THEN NULL::numeric
            ELSE (
                EXTRACT(
                    EPOCH FROM (
                        COALESCE(o.next_at_utc,p.as_of)
                        -o.at_utc
                    )
                ) / 60
            )::numeric
        END AS dwell_minutes,
        (
            o.next_at_utc IS NULL
            AND o.entered_state <> 'CLOSED'
        ) AS right_censored
    FROM ordered o
    JOIN case_marks c USING(case_id)
    CROSS JOIN params p
),
pre_final AS (
    SELECT *
    FROM intervals
    WHERE closed_at IS NOT NULL
      AND last_resolved_at IS NOT NULL
      AND at_utc < last_resolved_at
),
state_before_final AS (
    SELECT
        case_id,
        SUM(dwell_minutes) AS lead_component_sum,
        COALESCE(SUM(dwell_minutes) FILTER (
            WHERE entered_state='QUEUED'
        ),0) AS queued_minutes,
        COALESCE(SUM(dwell_minutes) FILTER (
            WHERE entered_state='IN_PROGRESS'
        ),0) AS in_progress_minutes,
        COALESCE(SUM(dwell_minutes) FILTER (
            WHERE entered_state='WAITING_EXTERNAL'
        ),0) AS external_wait_minutes
    FROM pre_final
    GROUP BY case_id
),
all_intervals AS (
    SELECT
        case_id,
        COALESCE(SUM(dwell_minutes) FILTER (
            WHERE entered_state='WAITING_EXTERNAL'
        ),0) AS external_wait_as_of
    FROM intervals
    GROUP BY case_id
),
current_state AS (
    SELECT case_id,entered_state AS state_as_of
    FROM ordered
    WHERE reverse_rank=1
)
SELECT
    c.case_id,
    s.state_as_of,
    c.reopen_count,
    (
        EXTRACT(EPOCH FROM (
            c.first_resolved_at-c.created_at
        ))/60
    )::numeric AS first_resolved_minutes,
    CASE
        WHEN c.closed_at IS NOT NULL
        THEN (
            EXTRACT(EPOCH FROM (
                c.last_resolved_at-c.created_at
            ))/60
        )::numeric
        ELSE NULL::numeric
    END AS final_resolved_minutes,
    b.queued_minutes,
    b.in_progress_minutes,
    b.external_wait_minutes,
    a.external_wait_as_of,
    b.lead_component_sum,
    c.created_at+p.sla_interval AS due_at,
    CASE
        WHEN c.created_at+p.sla_interval > p.as_of
            THEN 'PENDING'
        WHEN c.closed_at IS NOT NULL
         AND c.last_resolved_at <= c.created_at+p.sla_interval
            THEN 'PASS'
        ELSE 'BREACH'
    END AS sla_status
FROM case_marks c
JOIN current_state s USING(case_id)
LEFT JOIN state_before_final b USING(case_id)
JOIN all_intervals a USING(case_id)
CROSS JOIN params p
ORDER BY c.case_id;
```

**Kết quả kỳ vọng:**

| Case | State as-of | First resolved (m) | Final resolved (m) | Queue (m) | In progress (m) | External completed (m) | External as-of (m) | SLA |
|:--|:--|--:|--:|--:|--:|--:|--:|:--|
| T101 | CLOSED | **180** | **180** | **40** | **60** | **60** | **60** | PASS |
| T102 | CLOSED | **105** | **105** | **30** | **45** | **0** | **0** | PASS |
| T103 | CLOSED | **120** | **240** | **50** | **120** | **0** | **0** | PASS |
| T104 | CLOSED | **270** | **270** | **30** | **90** | **120** | **120** | BREACH |
| T105 | CLOSED | **120** | **120** | **40** | **60** | **0** | **0** | PASS |
| T106 | WAITING_EXTERNAL | NULL | **NULL** | NULL | NULL | NULL | **90** | PENDING |

Ở T106, `external_wait_as_of=90` là **đã quan sát đến snapshot**, trong khi các trường “completed” vẫn **NULL**. Đây là khác biệt cần giữ trong semantic layer; `NULL` không phải `0`.

### 14.2. Cẩn trọng với dữ liệu thực

- Query dùng `ORDER BY at_utc` vì bộ số **không có events trùng timestamp**; trong production cần `source_sequence` đáng tin hoặc flag ambiguous ties.
- Query demo không có `event_id` trong `raw` vì dữ liệu tự chứa đã unique; bảng thực phải có **event identity và idempotency policy** trước `LEAD`.
- Không thay `raw` bằng join many-to-many giữa ticket, comments, tasks và audit logs; chuẩn hóa state events một dòng/transition trước.
- Không dùng `MIN(resolved_at)` cho “final” khi case reopen; dùng last resolution **chỉ khi outcome có thể xác nhận** theo process contract.
- Không lấy `COALESCE(final_resolved_minutes,0)` rồi tính mean cho toàn bộ arrivals.
- Với SLA business hours hoặc pause khi waiting, thay logic deadline chứ không sửa kết quả thủ công.
- Nếu phải giữ lịch sử `as_of`, lọc các event đã được biết/đủ watermark tại snapshot, có version và restatement; query này giả định mọi event trong ví dụ đã có đủ.
- Với task song song, state-level elapsed ở ticket không phản ánh tổng giờ người làm; cần bảng task intervals riêng.

### 14.3. SQL QA cần chạy trước bảng KPI

Đối với bảng production có `event_id` và `source_sequence`, nên có các kiểm tra riêng:

```sql
-- Pseudocode/SQL mẫu, phải thay tên bảng sản xuất.
-- 1. Trùng identity: cùng tenant/source/event_id nhiều bản.
SELECT tenant_id,source_id,event_id,COUNT(*) AS n
FROM workflow_events_raw
GROUP BY tenant_id,source_id,event_id
HAVING COUNT(*)>1;

-- 2. Trùng timestamp với thứ tự không thể phân giải.
SELECT tenant_id,case_id,effective_at_utc,
       COUNT(*) AS n
FROM workflow_canonical_state_events
GROUP BY tenant_id,case_id,effective_at_utc
HAVING COUNT(*)>1;

-- 3. Event có thời gian hiệu lực sau snapshot dữ liệu.
SELECT *
FROM workflow_canonical_state_events
WHERE effective_at_utc > :snapshot_at_utc;
```

Không phải mọi bản trùng raw đều là lỗi tiền/quy trình; có thể chỉ là retry notification, nhưng phải canonicalize **trước khi tính duration**. Các queries QA phụ thuộc bảng thực có trường và phạm vi phù hợp; trong bộ `VALUES` minh họa không có các bảng này.

## 15. Khi các biến cố chưa quan sát đủ: censoring, completion bias và aging

### 15.1. Completed-only lead time có thể trông tốt giả

Giả sử một ngày có 100 ticket, 20 ticket nhanh đã đóng, 80 ticket phức tạp đang mở. Tính mean chỉ trên 20 case đóng có thể cho số rất thấp, nhưng **không thể** kết luận quy trình đã cải thiện. Trong bộ số này, T106 đang chờ ở snapshot chưa ảnh hưởng mean **183 phút**, dù nó đã tồn tại **180 phút** và có thể tiếp tục rất lâu.

Vì vậy nên hiển thị chung:

- **Arrivals** và cohort intake.
- **Completion rate** tại snapshot với denominator rõ.
- **Aging** của toàn bộ WIP chưa hoàn tất.
- **Lead-to-final** trên completed cases với số mẫu.
- **SLA matured breach**, gồm cả case đang mở quá hạn.
- Khi đủ dữ liệu và giả định, **time-to-resolution/survival** hoặc các cách xử lý censoring thích hợp.

### 15.2. Survival analysis chỉ phù hợp khi câu hỏi và giả định rõ

Đặt `T_i` là thời gian tới final resolution (theo outcome contract), `C_i` là thời gian theo dõi trước snapshot hoặc mất quan sát. Nếu ticket chưa final khi đến snapshot, quan sát `Y_i=\min(T_i,C_i)` và cờ event `\delta_i`.

Kaplan–Meier có thể ước lượng phân phối time-to-resolution nếu censoring phù hợp. Tuy nhiên:

- Ticket khó có thể vào hệ thống muộn hoặc tập trung ở một cohort mới, làm censoring phụ thuộc severity/time.
- Reopen khiến “first resolved” và “final resolved” khác nhau; nếu finality chỉ biết sau một **reopen observation window**, định nghĩa event và censor phải phản ánh điều đó.
- Chuyển đội, chờ khách hoặc hủy case có thể là **competing events** hoặc time-varying covariates; không thể tự gán mất quan sát như resolution.
- Nếu source delay và snapshot chưa đủ, cần audit event completeness trước thống kê.

Trong bài học nhập môn quy trình này, lựa chọn minh bạch là **phân biệt completed và WIP, kèm aging và SLA maturity**. Survival là hướng mở rộng, không tự áp Kaplan–Meier rồi gán kết quả thành causal effect.

### 15.3. WIP là stock, throughput là flow

Với một thời điểm `t`:

\[
\mathrm{WIP}(t)
=\#\{\mathrm{case\ đã\ vào\ quy\ trình\ trước}\ t
\ \mathrm{nhưng\ chưa\ tới\ trạng\ thái\ thoát}\}.
\]

Throughput trong `[t_a,t_b)`:

\[
\mathrm{Throughput}
=\#\{\mathrm{case\ đạt\ CLOSED\ lần\ đầu\ trong}\ [t_a,t_b)\}.
\]

Quan hệ bảo toàn khi không có route out khác:

\[
\mathrm{WIP}_{end}
=\mathrm{WIP}_{start}+\mathrm{Arrivals}
-\mathrm{Departures}.
\]

**Không** dùng Little's Law `L=\lambda W` như đẳng thức cho mọi snapshot nhỏ: nó cần giả định ổn định dài hạn và định nghĩa arrivals/departures/average time nhất quán. Nếu có backlog tăng hoặc dịch vụ đang triển khai mới, dùng số WIP cuối ngày thay cho **WIP trung bình** có thể dẫn đến suy luận sai.

### 15.4. Chọn thời gian khảo sát tránh Simpson's paradox

Một báo cáo tổng “SLA cải thiện” có thể do kỳ sau nhận nhiều case dễ hơn, dù trong từng nhóm severity SLA không tăng. Luôn kiểm:

1. Số case theo severity/loại yêu cầu/kênh.
2. Tỷ lệ WIP quá hạn theo cohort.
3. Hệ thống có đổi SLA policy hoặc lịch làm việc không?
4. Case mix phân bố theo team và quá trình reassignment.
5. Thời gian quan sát đã đủ và nguồn event hoàn chỉnh chưa?

**Không** đánh giá năng suất từng người chỉ bằng số case closed, vì ticket có độ phức tạp rất khác nhau và có thể chịu nhiều reassignments.

## 16. Xây dashboard vận hành và ra quyết định

### 16.1. Chọn bảng chỉ số theo đối tượng dùng

| Người dùng | Câu hỏi | Chỉ số cần | Lưu ý |
|:--|:--|:--|:--|
| **Trưởng ca** | Hiện còn bao nhiêu ticket, ticket nào sắp quá hạn? | WIP theo state, age, due countdown, overdue queue. | Cần gần thời gian thực, không chờ case đóng. |
| **Quản lý quy trình** | Bước nào mất nhiều thời gian, có lặp lại? | Dwell theo state, variant, reopen, handoff. | Tách thời gian state với actual work effort. |
| **Quản lý chất lượng** | Giải pháp có bền vững không? | Reopen within H days, escalation, complaints. | Cohort phải đủ window theo dõi. |
| **Data analyst** | Có đo đúng và so sánh được không? | Event QA, cohort, SLA maturity, source completeness, distribution. | Không tự sửa logic do số không đẹp. |
| **Lãnh đạo** | Có cần đầu tư tự động hóa/nhân sự? | SLA, throughput, WIP, cost-to-serve, quality, segment mix. | Không suy nhân quả từ một kỳ mô tả. |

**Mỗi thẻ dashboard nên có:** kỳ, timezone, snapshot, process/metric/SLA version, denominator, trạng thái dữ liệu, hướng drill-down. Không chỉ đặt “83% SLA” mà không nói 83% **của tập nào**, chốt đến khi nào.

### 16.2. Một layout báo cáo tối thiểu

```text
┌───────────────────────────────────────────────────────┐
│ 04/11/2026 16:00 Asia/Ho_Chi_Minh — SAMPLE / giả định │
│ CASES IN 6   CLOSED 5   WIP 1   SLA MATURED 4/5 = 80% │
├───────────────────────────────────────────────────────┤
│ LEAD-TO-FINAL (completed 5): mean183m / median180m    │
│ QUEUE (completed 5): mean38m                           │
│ WAIT_EXTERNAL (completed 5): mean36m; 2/5 có chờ      │
├───────────────────────────────────────────────────────┤
│ Exceptions                                             │
│ T104: SLA breach 30m, external wait 120m               │
│ T103: reopened 1 lần, first120m, final240m             │
│ T106: WIP WAITING_EXTERNAL, age180m, due17:00          │
├───────────────────────────────────────────────────────┤
│ Data status: EVENT LOG COMPLETE trong ví dụ           │
│ SLA: elapsed 240m, no pause; due boundary inclusive    │
└───────────────────────────────────────────────────────┘
```

Chữ **SAMPLE/giả định** bảo đảm người đọc không nhầm bộ 6 ticket thành KPI của một tổ chức thật.

### 16.3. Theo dõi cải tiến sau khi sửa quy trình

Giả sử thử giảm queue bằng routing tự động. Trước khi triển khai:

1. Định nghĩa **eligible tickets**, trigger và routing logic.
2. Chốt primary metric như `time to first handling` hoặc `time in QUEUED`.
3. Có guardrails: reopen rate, escalation, misrouting, customer satisfaction.
4. Nếu khả thi, **randomized rollout** theo ticket/nhóm độc lập hoặc rollout có đối chứng phù hợp; kiểm interference và cluster.
5. Đánh giá các cohort đủ thời hạn, không so tháng mới có ticket mở với tháng cũ đã closed hết.
6. Phân tích confidence interval và ảnh hưởng theo severity, tránh chỉ nhìn tổng trung bình.

**Ví dụ dự báo chỉ là giả định:** nếu queue mỗi ticket giảm từ 38 xuống 28 phút **trong điều kiện mọi thứ khác giữ nguyên**, lead có thể giảm 10 phút/case, nhưng thời gian làm việc, retry, chất lượng và backlog có thể thay đổi theo hành động. **Không** suy diễn tiết kiệm tiền/năng suất trực tiếp từ phép trừ 10 phút khi không có log nhân sự hoặc chi phí.

### 16.4. Khi hệ thống có nhiều cấp case/subtask

Quy trình đặt hàng có thể gồm:

```text
order_id O-1
  ├── payment task P-1
  ├── inventory reservation R-1
  ├── packing task PK-1
  └── courier handoff H-1
```

Khi payment và reservation chạy **song song**, không thể lấy mọi event có `order_id=O-1` rồi giả chúng là một chuỗi chuyển state tuần tự. Phải giữ **parent/child mapping**, dependency và join condition (cần cả hai xong hay chỉ một nhánh xong?). Ở process event schema, thêm `entity_type, entity_id, parent_case_id, correlation_id` để không đo sai lead time và critical path.

## 17. Bài tập độc lập: quy trình hỗ trợ bốn ticket

**Đây là tình huống mới, không cộng với sáu ticket T101–T106.** Một đội hỗ trợ có cùng state machine như mục 3, nhưng SLA **180 phút** từ `CREATED` tới **final resolution**, tính theo elapsed time **không pause khi WAITING_EXTERNAL**.

- **Ngày:** 05/11/2026, timezone `Asia/Ho_Chi_Minh`.
- **Snapshot:** 05/11/2026 **16:00 giờ địa phương**.
- Dữ liệu state-entry được giả định đã ghi nhận đầy đủ tới snapshot, không còn callback muộn.
- Không có ticket tồn từ trước và không có loại closure khác ngoài `CLOSED`.
- `CLOSED` là terminal; case reopen **trước CLOSED** được giữ cùng case ID.
- Khoảng state dùng `[entered_at,next_entered_at)`; case đang mở bị cắt tại snapshot.

### 17.1. Event log của bài tập

| Case | Chuỗi state-entry events: giờ địa phương → state |
|:--|:--|
| **S201** | 09:00 `CREATED` → 09:10 `TRIAGING` → 09:20 `QUEUED` → 09:40 `IN_PROGRESS` → 10:40 `RESOLVED` → 10:50 `CLOSED` |
| **S202** | 09:30 `CREATED` → 09:45 `TRIAGING` → 10:00 `QUEUED` → 10:30 `IN_PROGRESS` → 11:00 `WAITING_EXTERNAL` → 12:00 `IN_PROGRESS` → 13:00 `RESOLVED` → 13:10 `CLOSED` |
| **S203** | 10:00 `CREATED` → 10:15 `TRIAGING` → 10:30 `QUEUED` → 11:00 `IN_PROGRESS` → 11:50 `RESOLVED` → 12:10 `REOPENED` → 12:20 `QUEUED` → 12:40 `IN_PROGRESS` → 13:30 `RESOLVED` → 13:40 `CLOSED` |
| **S204** | 14:00 `CREATED` → 14:10 `TRIAGING` → 14:30 `QUEUED` → 15:00 `IN_PROGRESS` → 15:30 `WAITING_EXTERNAL` → **16:00 vẫn ở WAITING_EXTERNAL** |

Các mã `S201–S204` là **case IDs**; mỗi mốc ghi trong chuỗi là một **state-entry event** khác nhau. Event IDs thực cần unique theo log nguồn, nhưng bảng rút gọn không in từng ID.

### 17.2. Câu hỏi tự giải

1. **Mô hình dữ liệu:** trường nào tối thiểu cần cho event log và case summary? Đâu là grain đúng cho hai bảng?
2. Có **bao nhiêu case** và bao nhiêu **state-entry events** trong bảng bài tập? Vì sao hai con số khác nhau?
3. Viết **due time** của mỗi case với SLA 180 phút.
4. Tính **time-to-first-resolution** và **time-to-final-resolution** của S203, **time-to-close**, và số lần reopen.
5. Dựng interval của S202 và S204. Tính dwell của `QUEUED, IN_PROGRESS, WAITING_EXTERNAL`; chỉ ra interval nào **right-censored** tại snapshot.
6. Tính **lead-to-final** của S201, S202, S203; mean, median của **completed cases** và mẫu số đúng. S204 có lead-to-final bằng 0 hay không?
7. Tính tổng **QUEUED, IN_PROGRESS, WAITING_EXTERNAL** trên **ba case hoàn tất**, và kiểm tổng mọi state intervals trước final bằng tổng lead.
8. Phân loại `PASS/BREACH/PENDING` cho cả bốn case theo SLA chính **không pause**. Tính tỷ lệ PASS **trong case đã đủ hạn**, nêu vì sao không lấy `PASS/4` một cách máy móc.
9. Tại snapshot, xác định **arrivals, closed, WIP, current state của WIP** và reopen rate với mẫu số **all arrivals** và **closed cases**.
10. Nếu đổi sang chính sách giả định **cho pause toàn bộ WAITING_EXTERNAL**, SLA của S202 sẽ thay đổi ra sao? Kết luận chính cần dùng chính sách nào?
11. Nếu snapshot chuyển đến **18:00** nhưng S204 vẫn chưa có event mới, SLA của S204 là gì và elapsed age bao nhiêu?
12. Viết một đoạn kết luận **3–5 câu** cho trưởng nhóm, có số chính, hạn chế và hai hướng kiểm chứng/cải tiến.

**Tự kiểm trước đáp án:** đếm mỗi case đúng một lần; dừng lead ở **final RESOLVED**, không ở CLOSED; cộng **mọi lần QUEUED/IN_PROGRESS** nếu case quay lại; event `WAITING_EXTERNAL` cuối của S204 **không kết thúc** tại snapshot dù duration đang quan sát có thể tính.

## 18. Lời giải bài tập và kiểm toán độc lập

### 18.1. Grain, event count và deadline

**1. Grain:**

```text
Event log:
  một dòng mỗi state-entry event đã canonicalized.
  Fields: event_id, case_id, entered_state,
          event_at_utc, source_sequence/process_version.

Case summary:
  một dòng mỗi case_id tại một snapshot/version.
  Fields: created_at, first/final_resolved_at,
          closed_at, current_state, duration,
          reopen_count, due_at, sla_status.
```

**2. Đếm case và event:**

```text
S201 = 6 events.
S202 = 8 events.
S203 = 10 events.
S204 = 5 events.

Total = 29 state-entry events của 4 case.
```

**3. Deadline SLA 180 phút:**

| Case | Created | Due local | Kết quả đã biết |
|:--|:--|:--|:--|
| S201 | 09:00 | **12:00** | Resolved 10:40. |
| S202 | 09:30 | **12:30** | Resolved 13:00. |
| S203 | 10:00 | **13:00** | Final resolved 13:30. |
| S204 | 14:00 | **17:00** | Chưa resolved tại 16:00. |

### 18.2. First vs final resolution và interval

**4. S203:**

```text
Created 10:00.
First RESOLVED 11:50:
  11:50−10:00 = 110 phút.

REOPENED 12:10.
Final RESOLVED 13:30:
  13:30−10:00 = 210 phút.

CLOSED 13:40:
  13:40−10:00 = 220 phút.

Reopen count = 1.
```

Nếu dùng first RESOLVED, S203 có vẻ **đạt SLA180**, nhưng hợp đồng hỏi **final resolution** nên S203 thực tế **trễ 30 phút**.

**5. S202:**

| Khoảng local | State | Phút |
|:--|:--|--:|
| 09:30–09:45 | CREATED | **15** |
| 09:45–10:00 | TRIAGING | **15** |
| 10:00–10:30 | QUEUED | **30** |
| 10:30–11:00 | IN_PROGRESS | **30** |
| 11:00–12:00 | WAITING_EXTERNAL | **60** |
| 12:00–13:00 | IN_PROGRESS | **60** |
| 13:00–13:10 | RESOLVED chờ CLOSED | **10**, ngoài lead-to-final |
| **Tổng tới 13:00** | | **210** |

Do đó S202 **QUEUED30**, **IN_PROGRESS90**, **WAITING_EXTERNAL60**.

**S204:**

```text
14:00–14:10 CREATED           10 phút.
14:10–14:30 TRIAGING          20 phút.
14:30–15:00 QUEUED            30 phút.
15:00–15:30 IN_PROGRESS       30 phút.
15:30–16:00 WAITING_EXTERNAL  30 phút as-of snapshot.

Elapsed as-of = 120 phút.
Final resolution = UNKNOWN.
WAITING_EXTERNAL last interval = RIGHT-CENSORED.
```

Không ghi state-change event `WAITING_EXTERNAL→RESOLVED` tại 16:00 chỉ vì báo cáo đã kết thúc.

### 18.3. Lead mean/median và đối chiếu state duration

**6. Lead-to-final completed:**

```text
S201: 10:40−09:00 = 100 phút.
S202: 13:00−09:30 = 210 phút.
S203: 13:30−10:00 = 210 phút.
S204: chưa final resolution → NULL.

Completed n = 3.
Mean = (100+210+210)/3 = 520/3 ≈ 173,33 phút.
Median = median(100,210,210) = 210 phút.
```

S204 là một **WIP case 120 phút tuổi tại snapshot**, không phải completed lead bằng 0 hoặc bằng 120.

**7. State duration chỉ trong ba completed cases:**

| State | S201 | S202 | S203 | Tổng (phút) |
|:--|--:|--:|--:|--:|
| CREATED | 10 | 15 | 15 | **40** |
| TRIAGING | 10 | 15 | 15 | **40** |
| QUEUED | 20 | 30 | 50 | **100** |
| IN_PROGRESS | 60 | 90 | 100 | **250** |
| WAITING_EXTERNAL | 0 | 60 | 0 | **60** |
| RESOLVED chờ reopen (S203) | 0 | 0 | 20 | **20** |
| REOPENED | 0 | 0 | 10 | **10** |
| **Tổng** | **100** | **210** | **210** | **520** |

Kiểm:

\[
40+40+100+250+60+20+10
=\boxed{520\ \mathrm{phút}}.
\]

Tổng queue **100 phút** → trung bình **100/3≈33,33 phút/case hoàn tất**. Tổng state-in-progress **250 phút** → trung bình **83,33 phút/case**. Tổng chờ bên ngoài trong completed cohort **60 phút** → trung bình **20 phút trên cả ba**, nhưng trong case có chờ (chỉ S202) là **60 phút**.

### 18.4. SLA, WIP và thay đổi chính sách

**8. SLA180 không pause:**

| Case | Lead-to-final | Due | SLA |
|:--|--:|:--|:--|
| S201 | **100m** | 12:00 | **PASS** |
| S202 | **210m** | 12:30 | **BREACH**, trễ 30m |
| S203 | **210m** | 13:00 | **BREACH**, trễ 30m |
| S204 | **Chưa final** | 17:00 (sau snapshot) | **PENDING** |

Có **3 case đã đủ deadline** lúc 16:00; `1/3≈33,33\%` đạt SLA. Phép chia `1/4=25\%` là sai cho KPI **đã tới hạn** vì S204 chưa được kết luận.

**9. Throughput/WIP:**

```text
Arrivals  = 4.
Closed    = 3.
WIP       = 1 (S204 WAITING_EXTERNAL).
Starting WIP giả định = 0.
0+4−3 = 1.

Reopened cases:
  S203, một lần.

Reopen as-of over all arrivals:
  1/4 = 25%.

Reopen as-of among closed cases:
  1/3 ≈ 33,33%.
```

**10. Nếu policy cho phép pause toàn bộ external wait:**

S202 có elapsed 210 phút và external waiting **60 phút**, nên:

\[
\mathrm{SLAClock}_{S202}
=210-60=150\ \mathrm{phút}.
\]

Theo **chính sách mới giả định**, S202 sẽ **PASS**. S203 vẫn có `210` phút và không chờ bên ngoài, nên vẫn **BREACH**; S201 vẫn PASS, tạo tỷ lệ minh họa `2/3≈66,67\%` trên ba case matured. **Kết quả chính của bài vẫn dùng hợp đồng không pause từ trước là 1/3**; không được đổi SLA policy để làm đẹp thành tích.

**11. Nếu as-of 18:00 và S204 vẫn không có event mới:**

```text
Age = 18:00−14:00 = 240 phút.
Due = 17:00, đã quá deadline 60 phút.
Chưa final resolved, nên SLA=BREACH.
Nếu ba case khác không đổi, matured n=4,
PASS=1, BREACH=3, rate=1/4=25%.
```

Đây là **tình huống giả định khác snapshot 16:00**, không cộng thêm một S204 mới vào bảng gốc.

### 18.5. Kết luận mẫu và hướng hành động

**12. Một kết luận đúng phạm vi:**

> “Tới 16:00 ngày 05/11/2026, đội nhận **4 ticket**, đã đóng **3**, còn **1 ticket S204** chờ bên ngoài. Trong ba ticket đóng, time-to-final-resolution trung bình **173,33 phút** (median **210 phút**); SLA elapsed 180 phút đạt **1/3 case đã tới hạn**, do S202 và S203 đều trễ 30 phút. S202 có 60 phút chờ bên ngoài, còn S203 từng RESOLVED đúng sớm nhưng sau đó REOPENED khiến kết quả cuối trễ hạn; hai cơ chế khác nhau cần điều tra riêng. Nên kiểm nguồn event/time và reason code rồi thử cải tiến handoff bên ngoài hoặc chất lượng resolution đầu tiên; chưa đủ dữ liệu để khẳng định một thay đổi nào sẽ giảm SLA breach.”

### 18.6. Python ngắn tự kiểm bài tập, không cần pandas

Đoạn dưới kiểm **số học đáp án**, không thay các phép QA state log thực:

```python
from statistics import mean, median

# Chỉ 3 ticket completed trong bài tập độc lập.
completed_leads = {
    "S201": 100,
    "S202": 210,
    "S203": 210,
}
state_minutes = {
    "S201": {
        "CREATED": 10, "TRIAGING": 10,
        "QUEUED": 20, "IN_PROGRESS": 60,
    },
    "S202": {
        "CREATED": 15, "TRIAGING": 15,
        "QUEUED": 30, "IN_PROGRESS": 90,
        "WAITING_EXTERNAL": 60,
    },
    "S203": {
        "CREATED": 15, "TRIAGING": 15,
        "QUEUED": 50, "IN_PROGRESS": 100,
        "RESOLVED": 20, "REOPENED": 10,
    },
}
for case_id, lead in completed_leads.items():
    assert sum(state_minutes[case_id].values()) == lead

assert sum(completed_leads.values()) == 520
assert abs(mean(completed_leads.values())-520/3)<1e-12
assert median(completed_leads.values()) == 210
assert sum(x.get("QUEUED", 0) for x in
           state_minutes.values()) == 100
assert sum(x.get("IN_PROGRESS", 0) for x in
           state_minutes.values()) == 250
assert sum(x.get("WAITING_EXTERNAL", 0) for x in
           state_minutes.values()) == 60

# SLA 180m, completed 3 đã qua deadline tại snapshot.
sla_pass_n = sum(v<=180 for v in completed_leads.values())
sla_matured_n = len(completed_leads)
assert sla_pass_n == 1
assert sla_matured_n == 3
assert sla_pass_n / sla_matured_n == 1/3
assert 4-3 == 1  # Arrivals−closed = WIP.

# Tình huống chờ được phép pause (KHÔNG phải policy chính).
assert completed_leads["S202"]-60 == 150
print("Completed lead mean:",mean(completed_leads.values()))
print("Completed lead median:",median(completed_leads.values()))
print("Main SLA matured pass rate:",1/3)
```

## 19. Checklist trước khi công bố báo cáo vận hành

- [ ] Đã xác định **case/entity grain** và khóa ổn định; không coi số events là số cases.
- [ ] Có mô tả **process start/end**, terminal state và quy tắc reopen/cancel/escalate.
- [ ] Vẽ **state machine** với transitions hợp lệ, guards và `process_version`.
- [ ] Tách **activity/milestone event** khỏi state transition có khoảng dwell.
- [ ] Một state-entry event có `event_id, case_id, entered_state, effective_at, source/sequence` đáng tin.
- [ ] Raw callback retry được giữ để audit nhưng **dedup** trong canonical event log trước tính.
- [ ] Kiểm **ties, source sequence, clock skew, missing transitions, timestamp đảo chiều** trước dùng `LEAD`/`shift`.
- [ ] Thời điểm được chuyển thành **UTC instant**, timezone hiển thị và calendar chính sách đã chốt.
- [ ] Dùng `[entered_at,next_entered_at)`; tại điểm chuyển state không tính hai lần.
- [ ] Terminal `CLOSED` không tạo processing dwell kéo đến snapshot.
- [ ] Case đang mở có **right-censored interval** tới snapshot, không sinh event RESOLVED/CLOSED giả.
- [ ] Phân biệt **first resolution, final resolution, closure** và mọi lần `REOPENED`.
- [ ] Khi case reopen, cộng duration của **mọi lượt** QUEUED/IN_PROGRESS phù hợp; không chỉ lượt đầu.
- [ ] Không coi `IN_PROGRESS dwell` là công sức thực làm việc nếu không có time tracking chi tiết.
- [ ] Không cộng thời lượng **parallel tasks** thành elapsed lead của case mà không xét dependency/critical path.
- [ ] Ghi rõ lead time đang tính trên **completed cohort** và kèm sample size, WIP aging, completion rate.
- [ ] State duration trung bình chỉ rõ mẫu số là **tất cả cases** hay **cases từng ghé state**.
- [ ] SLA có **time zero, deadline formula, boundary, calendar, pause rule, eligible cohort** và version cố định.
- [ ] SLA matured denominator chứa cả case **OPEN nhưng đã quá due**, không lọc chỉ case closed.
- [ ] Case chưa tới due được ghi **PENDING**; case log thiếu/nguồn không đủ là **DATA_ISSUE**, không tự gán pass/fail.
- [ ] Có watermark/chính sách **late-event arrival**, as-of snapshot, trạng thái FINAL/PROVISIONAL và restatement.
- [ ] Kiểm `Starting WIP + Arrivals − Departures = Ending WIP` đúng với flow/cancellation scope.
- [ ] Kiểm mỗi case completed: **tổng pre-final state dwell = final_resolved_at − created_at**.
- [ ] Kiểm consistency giữa số case tạo, case closed, reopened transitions, WIP theo state và status as-of.
- [ ] Phân tầng severity/channel/team và period để giảm selection/case-mix bias trước khi so hiệu suất.
- [ ] Không dùng chênh trước/sau như **bằng chứng nhân quả** nếu chưa bảo vệ thiết kế so sánh.
- [ ] Báo cáo có **đơn vị phút/giờ, timezone, process/KPI/SLA version, sample size, snapshot và giới hạn dữ liệu**.
- [ ] Lưu truy vấn/mã, event manifest và QA log để người khác tái tạo kết quả.

**Ghi nhớ:** Biến quy trình vận hành thành dữ liệu không phải chỉ tạo một cột `status` trong bảng ticket. Cần định nghĩa **case, bước, state, transition, timestamp, interval, snapshot, outcome và SLA** sao cho mỗi phép đo có mẫu số và thời điểm rõ. Trong ví dụ, 6 ticket có **43 state-entry events**; 5 đã đóng, 1 còn chờ; lead-to-final của 5 ticket đóng là **183 phút trung bình**, còn SLA elapsed 240 phút đạt **4/5 ticket đã đủ hạn**. Ticket T103 có **hai lần RESOLVED nhưng chỉ là một case**, và T106 **chưa hoàn tất không phải thất bại hay lead time bằng 0**. DATA_ANALYTICS sử dụng mô hình có thể kiểm toán này để tìm **điểm cần điều tra**, so sánh công bằng và thiết kế cải tiến vận hành có căn cứ — không tự biến thời gian chờ thành lời khẳng định nhân quả.



