# Đánh giá dữ liệu đến muộn và sự kiện không đúng thứ tự

Một luồng đơn hàng có đủ bốn sự kiện và mọi bản ghi đều đúng định dạng. Tuy nhiên, một sự kiện của khoảng **10:00–10:05** chỉ được tiếp nhận lúc **10:07:15**, sau khi kết quả cửa sổ đã được đánh dấu cuối cùng. Một sự kiện khác cũng đến trễ nhưng trước thời điểm chốt cuối cùng nên vẫn được đưa vào kết quả bằng một **bản cập nhật có phiên bản**. Nếu hệ thống chỉ kiểm tra định dạng hoặc chỉ đếm số event nhận được, nó có thể **bỏ sót giao dịch, ghi đè trạng thái mới bằng trạng thái cũ hoặc công bố số liệu chưa hoàn chỉnh**.

Bài **“Đánh giá dữ liệu đến muộn và sự kiện không đúng thứ tự”** thuộc chương **Kiểm soát luồng** của mô-đun **DATA_QUALITY**. Phạm vi mô-đun là đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu; thực hành profiling, quy tắc, phát hiện bất thường, quản lý dữ liệu lỗi, giám sát pipeline và kiểm soát chất lượng bằng **SQL/Java**, chứ không chỉ kiểm tra cú pháp dữ liệu.

Bài này làm rõ khác biệt giữa **event time, thời điểm nhận, thời điểm xử lý và thời điểm công bố**, cùng hai khái niệm thường bị trộn lẫn: **out-of-order** (sự kiện xuất hiện không theo thứ tự nghiệp vụ) và **late** (đến sau một mốc tiến độ xử lý đã được công bố). Trọng tâm là thiết kế watermark, grace period, event/version identity, cơ chế sửa kết quả và quality gates có thể kiểm toán.

> **Nguyên tắc:** **Đến muộn không tự động là dữ liệu sai, và sai thứ tự không tự động phải bị xóa.** Cần biết sự kiện thuộc **cửa sổ nào**, watermark đã đi tới đâu, state update có **source sequence** nào, kết quả đã công bố ở **revision** nào và consumer có chấp nhận điều chỉnh hay không.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **event time, ingestion time, processing time, publication time** và giải thích vai trò của mỗi mốc.
2. Phân biệt **late arrival, out-of-order, duplicate delivery, missing event, CDC stale update** và lỗi đồng hồ.
3. Dùng **watermark** và **allowed lateness/grace period** để quyết định giữ, cập nhật, cách ly hay công bố lại dữ liệu của một cửa sổ.
4. Tính đúng **window start/end** với khoảng nửa mở `[start,end)` và các trường hợp ở biên.
5. Thiết kế watermark theo partition, hiểu vấn đề **idle partition, clock skew, partition rebalance** và watermark bị đứng.
6. Phân biệt **thứ tự message/offset** và **thứ tự phiên bản nghiệp vụ**; không cho update cũ ghi đè update mới.
7. Thiết lập metric có mẫu số rõ: arrival lag, late-to-window rate, too-late rate, reorder rate, missing source coverage, revision count.
8. Viết truy vấn **PostgreSQL 15+** để phân loại sự kiện theo watermark được lưu tại thời điểm nhận, kiểm tra thứ tự và đối soát đầu ra.
9. Viết ví dụ **Java 17+** phân loại event-time và cập nhật projection theo phiên bản, có idempotency.
10. Áp dụng các checkpoint, readiness gates, incident runbook và bài tập có đáp án.

## 2. Bốn chiếc đồng hồ của một sự kiện

Với một bản ghi `E103`:

```text
event_at          = 2026-12-10T10:02:40Z
ingested_at       = 2026-12-10T10:05:50Z
processed_at      = 2026-12-10T10:05:52Z
published_at      = 2026-12-10T10:05:55Z
```

| Mốc thời gian | Nghĩa | Ví dụ dùng |
|---|---|---|
| **Event time** (`event_at`) | Khi sự kiện xảy ra theo hợp đồng nghiệp vụ | Xếp sự kiện vào cửa sổ 10:00–10:05; chọn reference theo effective date |
| **Ingestion/receipt time** (`ingested_at`) | Khi hệ thống nhận và ghi sự kiện vào nguồn lưu trữ đáng tin | Đo trễ truyền tải và theo dõi nguồn đến muộn |
| **Processing time** (`processed_at`) | Khi operator thực thi kiểm tra/biến đổi | Đo tải, backlog, thời gian xử lý |
| **Publication time** (`published_at`) | Khi consumer có thể đọc kết quả đã commit | Kiểm tra SLA và độ mới dữ liệu đầu ra |

Một số hệ thống dùng thuật ngữ **ingestion time** theo nghĩa thời gian được connector gán; cần ghi rõ đây là mốc broker, storage hay application. Không tự coi tất cả timestamp là cùng độ tin cậy.

### 2.1. Những metric không được đánh đồng

\[
\text{arrival lag}=\text{ingested\_at}-\text{event\_at}
\]

\[
\text{processing latency}=\text{processed\_at}-\text{ingested\_at}
\]

\[
\text{end-to-end publication latency}
=\text{published\_at}-\text{event\_at}
\]

Nếu `E103` đến sau thời điểm xảy ra 3 phút 10 giây, **arrival lag = 190 giây**. Nó có thể chỉ được xử lý 2 giây, nhưng **end-to-end latency** là 195 giây. Ba con số trả lời ba câu hỏi khác nhau.

**Độ mới (*data age*)** ở thời điểm đánh giá `t` thường được xác định theo thời điểm dữ liệu cuối cùng có ý nghĩa được consumer nhận hoặc thời điểm sự kiện mới nhất đã được xác minh; phải công bố công thức. Không dùng `NOW()−MAX(event_at)` khi max event time đến từ timestamp tương lai sai đồng hồ.

### 2.2. Timestamp bất thường không tự động bằng “late”

Nếu `ingested_at < event_at` thì arrival lag âm. Đây có thể do:

- nguồn ghi đồng hồ nhanh hơn đồng hồ nhận;
- timezone bị chuyển đổi sai;
- định nghĩa `event_at` là thời điểm dự kiến trong tương lai;
- dữ liệu thử nghiệm hoặc event scheduling hợp lệ.

Hãy phân loại **CLOCK_SKEW / INVALID_EVENT_TIME / FUTURE_EVENT** theo contract; không tự clamp lag âm thành 0 rồi kết luận dữ liệu đến đúng hạn. Tất cả thời gian phải là **instant có timezone rõ ràng**, và `UTC` nên là định dạng lưu trữ chuẩn cho các timestamp có thể so sánh.

## 3. Phân biệt out-of-order, late, missing và duplicate

| Tình huống | Định nghĩa vận hành | Ví dụ | Xử lý mặc định |
|---|---|---|---|
| **In order** | Thứ tự nhận phù hợp khóa/sequence đã chọn | Version 11 rồi 12 | Bình thường |
| **Out of order** | Một event được nhận sau event có timestamp/version nghiệp vụ **lớn hơn** trong cùng phạm vi so | Version 12 tới trước version 11 | Ghi nhận và sắp thứ tự/state update an toàn |
| **Late relative to watermark** | Event time nằm sau lưng watermark hiện tại theo quy ước của engine | Event `10:02` tới khi watermark `10:05` | Kiểm window/grace policy |
| **Too late for window** | Watermark đã đi qua **hạn cuối nhận sửa** của cửa sổ | WM ≥ window end + grace | Side output/quarantine/restatement |
| **Missing source event** | Theo manifest/sequence, một event được kỳ vọng chưa hiện diện | Thiếu offset nguồn chưa được bù hoặc business key theo manifest | Điều tra source/ingestion |
| **Duplicate delivery** | Cùng event identity/payload được giao nhiều lần | Broker retry E10 với hash giống | Idempotent no-op và audit |
| **Identity conflict** | Cùng event ID nhưng payload khác nhau trái hợp đồng | E10/hash A và E10/hash B | BLOCK, xác minh source version |
| **Stale CDC update** | Update có source version cũ hơn state hiện hành | v11 tới sau v12 | Không ghi đè current state; giữ lịch sử |

**Out-of-order không đồng nghĩa late.** Event `10:02` có thể đến sau event `10:04` nhưng khi watermark mới `10:03`, cửa sổ `10:00–10:05` **vẫn chưa đóng**. Ngược lại, một event có event time mới nhất trong khóa của nó vẫn có thể quá muộn so với một cửa sổ đã final ở operator.

**Late không đồng nghĩa missing.** Một event đã đến muộn là **có dữ liệu và có thể lưu audit**; một event còn thiếu có thể chưa được gửi hoặc mất trên đường. Muốn biết missing phải có **nguồn kỳ vọng độc lập** như manifest, sequence, source offsets kèm tính hoàn chỉnh, heartbeat/partition checklist.

### 3.1. Thứ tự nào đang được so?

Có ít nhất bốn thứ tự:

1. **Broker append/offset order** trong một partition.
2. **Arrival order** ở connector/operator.
3. **Event-time order** từ timestamp nghiệp vụ.
4. **Source sequence/entity version order** của thay đổi trạng thái.

Một broker có thể bảo đảm đọc theo **offset tăng trong cùng partition** nhưng **không bảo đảm thứ tự event time** hay thứ tự toàn cục giữa các partitions. Nếu nhiều sự kiện của một entity đi qua các partitions khác nhau, cần **khóa routing phù hợp hoặc version/sequence từ source**.

Không dùng `event_at` làm source sequence nếu đồng hồ các producer không đồng bộ hoặc nhiều update có cùng timestamp. Đối với CDC, **LSN/transaction sequence/version có thẩm quyền** thường đáng tin hơn để tái lập trạng thái hiện hành.

## 4. Event-time window là khoảng nửa mở

Ví dụ dùng tumbling window **5 phút**, theo UTC:

\[
W_0=[10{:}00{:}00,\ 10{:}05{:}00)
\]

\[
W_1=[10{:}05{:}00,\ 10{:}10{:}00)
\]

- Event xảy ra đúng `10:04:59.999` thuộc `W_0`.
- Event xảy ra đúng `10:05:00.000` thuộc `W_1`.
- Không có event thuộc đồng thời hai tumbling windows trong cùng định nghĩa.
- Với sliding/session window, một event có thể tham gia nhiều cửa sổ; cần contract riêng cho counting/dedup.

**Đừng lấy thời gian đến** để chia window khi mục đích là doanh số tại thời điểm sự kiện. Một đơn xảy ra 10:02 nhưng tới lúc 10:05:50 thuộc `W_0` theo event time, **không phải `W_1`**.

### 4.1. Khái niệm watermark

**Watermark** là phát biểu về **mức tiến độ event time** mà hệ thống tin có thể xử lý: sự kiện có timestamp trước mốc này, nếu còn xuất hiện, được xem là **muộn so với tiến độ**. Nó là một **ước lượng/contract**, **không phải chứng minh rằng nguồn sẽ tuyệt đối không gửi sự kiện cũ**.

Một heuristic bounded out-of-orderness có thể dùng:

\[
WM_p(t)=\max_{\text{observed on partition }p}
(event\_at)-L_p
\]

với `L_p` là mức disorder dự phòng. Trên thực tế cần **watermark đơn điệu không giảm** khi tiến độ tăng; nhiều engine thực hiện tương đương `WM_p^{new}=\max(WM_p^{old},candidate)`.

**Lưu ý:** `L_p` là độ trễ được dự phòng để *tạo watermark*, không nhất thiết bằng thời gian **grace** để *nhận sửa một window đã đóng*. Đừng **trừ allowed lateness hai lần** mà không có thiết kế rõ ràng.

### 4.2. Watermark không phải giờ hiện tại

Một luồng đang backlog có thể có:

```text
wall clock / processing time = 10:10
stream watermark             = 10:04
```

Nếu window `W_0` kết thúc 10:05 thì theo watermark nó **chưa thể chốt**, dù đồng hồ thật đã 10:10. Ngược lại, watermark đã đi xa có thể khiến một event cũ đến chỉ sau vài giây truyền tải vẫn quá hạn của window.

Muốn giải thích lateness, cần lưu **watermark thực tế mà operator đã nhìn thấy lúc nhận event**, không tái tính bằng watermark hiện tại của database vào hôm sau.

## 5. Allowed lateness và grace period: chính sách ví dụ

Trong bài này, sử dụng **một mô hình rõ ràng**:

- Tumbling window `W_0=[10:00,10:05)`.
- **Grace period** `G=2 phút` sau window end.
- Khi `WM <10:05`: window còn mở theo event-time progress.
- Khi `10:05≤WM<10:07`: window đã qua end, **vẫn cho phép sửa** kết quả.
- Khi `WM≥10:07`: window **đã final theo chính sách**, event tới sau thuộc cửa sổ này đi vào **too-late side output** và có thể cần restatement có phê duyệt.

Ký hiệu:

\[
end(W_0)=10{:}05,\quad
final(W_0)=end(W_0)+G=10{:}07
\]

Hàm phân loại dựa trên **watermark được chụp trước khi xử lý event**:

\[
D(e,WM)=
\begin{cases}
\text{WINDOW\_OPEN}, & WM<end(W)\\
\text{LATE\_WITHIN\_GRACE}, & end(W)\le WM<end(W)+G\\
\text{TOO\_LATE}, & WM\ge end(W)+G
\end{cases}
\]

Phân loại này đánh giá **khả năng đưa event vào window theo thời điểm watermark**, không tuyên bố mọi event trong nhánh WINDOW_OPEN đều “không trễ vận chuyển”. Cờ phụ `event\_at<WM` cho biết event **nằm sau lưng event-time progress**, có thể đúng ngay khi window còn mở.

**Các framework có thể khác nhau** về thời điểm emit lần đầu, cho phép late firing, cleanup state và semantic của side output. Bài chọn chính sách trên để có phép đo tái lập; khi triển khai cần map đúng cấu hình engine và hợp đồng consumer.

## 6. Ví dụ xuyên suốt: bốn sự kiện cùng cửa sổ

Bảng dưới xét **chỉ bốn event thuộc W0**. Watermark là mốc thực tế mà operator ghi nhận **trước khi xử lý mỗi event**; chúng có thể được đẩy bởi **những event khác của stream ngoài W0** và hệ thống quản lý tiến độ partition. Không suy các watermark này chỉ từ bốn hàng hiển thị.

| Event | Entity | Event time (UTC) | Received at (UTC) | Watermark lúc nhận | Nhận định |
|---|---|---|---|---|---|
| **E101** | O101 | 10:01:00 | 10:01:05 | 10:00:40 | Window mở |
| **E102** | O102 | 10:04:20 | 10:04:22 | 10:03:55 | Window mở |
| **E103** | O103 | 10:02:40 | 10:05:50 | 10:05:15 | Late, còn grace |
| **E104** | O104 | 10:03:30 | 10:07:15 | 10:07:05 | Quá hạn cuối window |

### 6.1. Phân loại theo watermark

```text
Window W0: [10:00:00, 10:05:00)
Grace:      2 phút
Final:      WM >= 10:07:00

E101: WM 10:00:40 < 10:05        → WINDOW_OPEN
E102: WM 10:03:55 < 10:05        → WINDOW_OPEN
E103: 10:05 <= WM 10:05:15 <10:07 → LATE_WITHIN_GRACE
E104: WM 10:07:05 >=10:07        → TOO_LATE
```

**E103** có event time **trước** E102 nhưng đến **sau**. Nó vừa **out-of-order** theo event time, vừa **late-within-grace** theo window. **E104** có event time **sau E103** nhưng vẫn trước event time lớn nhất đã thấy (`E102=10:04:20`), do đó vẫn bị đánh dấu out-of-order theo **running maximum**, đồng thời **too late** theo watermark.

### 6.2. Độ trễ vật lý và trạng thái cửa sổ là hai phép đo

| Event | `received_at−event_at` | Window disposition |
|---|---:|---|
| E101 | 5 giây | WINDOW_OPEN |
| E102 | 2 giây | WINDOW_OPEN |
| E103 | 3 phút 10 giây = 190 giây | LATE_WITHIN_GRACE |
| E104 | 3 phút 45 giây = 225 giây | TOO_LATE |

**Grace 2 phút không có nghĩa mọi event có arrival lag trên 2 phút đều bị loại.** Grace áp dụng **sau thời điểm window end được watermark đi qua**, không phải phép so `received_at−event_at` độc lập.

### 6.3. Cách sửa kết quả từng revision

Giả định metric chỉ là **số event unique trong W0**, tất cả schema/business checks đều đạt, và E104 không được âm thầm thêm vào bản đã final:

```text
revision 1 (window emit đầu tiên):
  included {E101,E102}
  event_count = 2
  status      = PROVISIONAL

revision 2 (E103 đến trong grace):
  included {E101,E102,E103}
  event_count = 3
  status      = PROVISIONAL / UPDATED

watermark >= 10:07:00:
  included {E101,E102,E103}
  event_count = 3
  status      = FINAL_UNDER_WINDOW_POLICY

E104 đến sau final:
  side_output = TOO_LATE, reason + raw + watermark
  không tự sửa revision cuối; muốn bổ sung phải restate
```

Không phát mỗi revision như một **giao dịch cộng thêm 2, rồi cộng thêm 3**. Nếu sink nhận hai bản kết quả, nó phải hiểu **revision 2 thay thế revision 1** hoặc nhận **delta/retraction** phù hợp contract. Nếu chỉ `INSERT` một hàng aggregate mới không có version và phép trừ, số đếm có thể bị nhân.

### 6.4. Đối soát theo đúng phạm vi

Nếu nguồn có manifest xác nhận **đúng bốn event W0**:

- **Raw unique W0 = 4**; source receipt coverage = 4/4 = **100%**.
- **Window accepted = 3** (E101, E102, E103).
- **Too-late side output = 1** (E104).
- **Accepted + too-late = 4**; không làm mất sự kiện.
- **Published final window count = 3**, nếu output đã đối soát với accepted.
- **Too-late share trên tập raw W0 = 1/4 = 25%**.

Đây là dataset cực nhỏ để minh họa công thức, **không phải SLA có thể suy ra từ thực tế**. Một batch nhỏ có tỷ lệ dao động mạnh; cần báo cả **tử số, mẫu số, số lượng partition, nguồn và cửa sổ quan sát**.

Một consumer yêu cầu **bao gồm đủ bốn giao dịch** sẽ **NOT_READY** cho bản final ban đầu. Consumer có thể xem **bản sơ bộ hoặc có giới hạn** nếu policy cho phép, minh bạch một event quá muộn và có kế hoạch sửa/restate.

## 7. Các mốc biên bắt buộc phải kiểm thử

Cho window `[10:00,10:05)` và `G=2 phút`:

| Watermark trước xử lý | Event trong W0 | Phân loại |
|---|---|---|
| 10:04:59.999 | Có | WINDOW_OPEN |
| 10:05:00.000 | Có | LATE_WITHIN_GRACE |
| 10:06:59.999 | Có | LATE_WITHIN_GRACE |
| 10:07:00.000 | Có | TOO_LATE |
| NULL / không đáng tin | Có | UNKNOWN_WATERMARK |
| 10:05:15 | Event đúng 10:05:00 | Thuộc **W1**, không phải W0 |

**Dấu bằng là quan trọng.** Trong policy minh họa, `WM≥end+G` là quá hạn; nếu dùng `>` thay vì `≥`, một event ở đúng 10:07 sẽ được chấp nhận ngoài ý muốn. Phải test với độ phân giải milli/microsecond mà hệ thống thực dùng.

### 7.1. Grace period không thay thế retention

Một window final sau 2 phút không có nghĩa state/raw có thể bị xóa sau 2 phút. Hệ thống có thể cần lưu:

- immutable raw cho điều tra và replay;
- late side output và reason;
- state/ledger để **restate** có phê duyệt;
- old/new publication versions;
- metadata để consumer biết đã dùng revision nào.

Thời gian lưu giữ phải theo **retention, kiểm toán, quyền riêng tư và khả năng khôi phục**, không đồng nhất với grace.

### 7.2. Tính độ muộn so với deadline riêng

Một consumer Finance có deadline `10:06` cho báo cáo W0. E103 đến `10:05:50`, dù **trong grace**, vẫn cần tính **thời gian xử lý và công bố**; nếu revision xuất bản sau 10:06:00 thì có thể vi phạm SLA. Đừng coi `LATE_WITHIN_GRACE` mặc nhiên là **được phép dùng** cho mọi consumer.

## 8. Watermark theo partition và hệ thống nhiều nguồn

Một luồng có nhiều partitions thường phải tổng hợp tiến độ trước khi chốt cửa sổ. Một lựa chọn bảo thủ:

\[
WM_{\mathrm{effective}}=\min_{p\in ActivePartitions}WM_p
\]

| Partition | Watermark | Trạng thái |
|---|---|---|
| P0 | 10:07:10 | Hoạt động |
| P1 | 10:06:40 | Hoạt động |
| P2 | 10:03:00 | Chưa xác minh idle |

Nếu P2 còn hoạt động theo contract, effective watermark là **10:03:00**; W0 **chưa thể chốt**. Không lấy `MAX(WM_p)` để đi nhanh, vì có thể làm event từ partition chậm bị coi là quá muộn.

### 8.1. Idle partition là ngoại lệ có điều kiện

Nếu một partition thực sự **không có sự kiện dự kiến**, việc đánh dấu `IDLE` có thể giúp các partition khác tiếp tục tiến độ. Nhưng:

1. Phải có heartbeat/idle timeout hoặc evidence có thẩm quyền.
2. **Không tự loại partition** chỉ vì hệ thống mất kết nối hay backpressure.
3. Khi partition hoạt động lại, xử lý các event cũ theo watermark/compensation policy; không âm thầm làm mất.
4. Lưu `idle_since, idle_reason, approval/evidence, resumed_at` và số event bị ảnh hưởng.
5. Khi không có partition active hoặc chưa biết partition nào đủ điều kiện loại, trả `UNKNOWN_PROGRESS`, không suy watermark vô hạn.

Một watermark bị đứng có thể là **sự cố chất lượng/kịp thời** ngay cả khi không có late events được ghi nhận: vì pipeline không final được kết quả.

### 8.2. Watermark và clock skew

Nếu producer đột ngột gửi timestamp **nhiều giờ trong tương lai**, một chiến lược lấy `MAX(event_at)` một cách mù quáng có thể **đẩy watermark đi rất xa**, khiến các event bình thường tiếp theo trở thành too late. Cần:

- giới hạn lệch đồng hồ hợp lý;
- xác minh schema/timezone và hiệu lực event time;
- quarantine hoặc đánh dấu future events;
- không để timestamp lỗi đẩy tiến độ bất thường;
- giám sát `watermark_leap` và `watermark_lag` theo partition.

**Watermark chỉ nên tăng theo input đã được xác thực đủ về time contract**, không bị điều khiển bởi dữ liệu chưa kiểm.

## 9. Out-of-order trong CDC và stateful processing

Luồng cập nhật trạng thái đơn `O9`:

| Event | Source version | Trạng thái | Event time | Arrival |
|---|---:|---|---|---|
| `U12` | 12 | `PAID` | 10:06:00 | 10:06:05 |
| `U11` | 11 | `PENDING` | 10:05:00 | 10:06:10 |

Nếu cập nhật state theo **thứ tự đến**, `U11` sẽ ghi đè `PAID` bằng `PENDING` dù đây là version cũ. Kết quả đúng theo hợp đồng version tăng đơn điệu:

```text
receive U12:
  current.version = 12
  current.status  = PAID

receive U11 later:
  source.version = 11 < current.version = 12
  keep audit, mark STALE_VERSION
  DO NOT overwrite current PAID
```

### 9.1. Source version không phải event ID

- **Event ID**: nhận diện một sự kiện để dedup/replay.
- **Source version / CDC sequence / LSN**: so thứ tự cập nhật của cùng entity.
- **Partition offset**: vị trí trong log của một partition.
- **Event time**: gắn sự kiện với thời gian nghiệp vụ/cửa sổ.

Không tự sử dụng offset từ **hai partitions khác nhau** để sắp toàn bộ cập nhật của một entity; nếu routing thay đổi, cần nguồn sequence có thẩm quyền hoặc cơ chế ordering lại đáng tin.

### 9.2. Hai event cùng version cần điều tra

Nếu hai `event_id` khác nhau cùng claim `entity=O9,source_version=12` nhưng payload khác, không chọn `LAST_VALUE` theo received_at mà chưa có hợp đồng. Có thể là lỗi producer hoặc CDC duplicate. Nên **BLOCK_VERSION_CONFLICT**, xác minh source transaction và giữ cả hai raw events.

### 9.3. Chỉ xử lý stale không giải quyết mọi sự cố

Một source update version **13** có thể đến quá muộn cho **event-time window W** nhưng vẫn là version mới nhất của entity. Quyết định **có được sửa current entity projection hay không** và **có được sửa window aggregate đã final hay không** là **hai contract khác nhau**. Có thể cần cập nhật entity hiện hành nhưng **restate** một window lịch sử; không đồng nhất hai sink.

## 10. Metrics và mẫu số khi đo chất lượng luồng

| Metric | Công thức hoặc định nghĩa | Ý nghĩa |
|---|---|---|
| **Arrival lag** | `ingested_at−event_at` | Độ trễ từ nguồn đến receipt |
| **Processing lag** | `processed_at−ingested_at` | Backlog/compute latency |
| **Publication latency** | `published_at−event_at` | SLA đầu-cuối |
| **Out-of-order rate** | Events có timestamp/version thấp hơn **running max trước đó** / eligible unique events | Disorder quan sát theo phạm vi định nghĩa |
| **Behind-watermark rate** | Events có event time `< arrival watermark` / events có valid WM | Event tới sau tiến độ event-time |
| **Late-within-grace rate** | Accepted events sau window end / eligible window events | Tải correction |
| **Too-late rate** | Too-late unique events / all valid raw unique events của window | Mức dữ liệu bị loại khỏi final theo policy |
| **Source receipt coverage** | Observed unique / manifest expected unique | Dữ liệu nguồn đã đến đủ chưa |
| **Window decision coverage** | `(accepted + side-output + quarantined)/raw unique` | Không làm mất event khi phân loại |
| **Revision count** | Số revision hợp lệ thay thế kết quả cửa sổ | Churn của kết quả consumer |
| **Finalization lag** | `final_publish_at−window_end` | Khi nào số liệu thực sự final |
| **Watermark lag** | `observation_time−watermark_time` trong cùng time semantics | Tiến độ event-time có bị kẹt |
| **Correction backlog age** | Tuổi side-output/chưa restate | Rủi ro tồn đọng |

**Mẫu số là một phần của contract.** `too_late=1/4` của W0 khác với `1/100.000` trên toàn stream. Không dùng tổng **delivery attempts** làm mẫu số unique events khi broker retry nhiều lần; cũng không tự lấy số event đã accepted làm mẫu số quá-muộn, vì nhóm bị loại sẽ biến mất khỏi tỷ lệ.

### 10.1. Out-of-order rate theo khóa nào?

- Theo **source partition + event time**: phản ánh disorder tới một operator, không nhất thiết là vi phạm nghiệp vụ.
- Theo **entity + source sequence**: phản ánh update thứ tự bị đảo theo entity.
- Theo **cross-partition global event time**: cần cực kỳ thận trọng; nhiều producer đồng thời không có total order hợp lệ.

Cần báo `comparison_scope`, `order_field`, `source_version`, `sampling_window` và lượng event có timestamp/sequence hợp lệ. Nếu không có sequence có thẩm quyền, tỷ lệ per-key reorder đo bằng event time chỉ là **proxy**, không tự chứng minh state update sai.

### 10.2. Đừng trộn late share với completeness

Một pipeline có thể có **0 too-late event** vì toàn bộ connector ngừng nhận dữ liệu. Vậy `too_late_rate=0` không nói pipeline tốt. Phải đo đồng thời **source expected coverage, heartbeat, partition health, watermark progress và sink reconciliation**.

### 10.3. Độ bất định và batch nhỏ

Ở W0 chỉ có 4 event, một event too late cho tỷ lệ 25%. Trên vài event, tỷ lệ rất nhạy với một quan sát, nên luôn báo count và ngữ cảnh; với quyết định dài hạn, so theo đủ kỳ, nguồn/cohort và ngưỡng rủi ro được phê duyệt.

## 11. Thiết kế dữ liệu kiểm soát: raw, progress, decision, output

Một mô hình tối thiểu:

```text
RAW DELIVERY LOG (append-only)
  event_id, payload_hash, source partition/offset,
  event_at, ingested_at, source_seq
          │
          ▼
DE-DUPLICATED EVENT SNAPSHOT
  one unique event ID; payload conflict explicitly blocked
          │
          ├── operator watermark captured before decision
          ▼
WINDOW DECISION HISTORY
  event_id, window, policy version, watermark_at,
  WINDOW_OPEN | LATE_WITHIN_GRACE | TOO_LATE | UNKNOWN,
  reason, evaluation_run
          │
          ├── ACCEPTED EVENT ───► versioned window aggregate
          │                        revision+publication hash
          └── SIDE OUTPUT ─────► owner, fix/restate queue
                                   raw evidence preserved
```

Với CDC state:

```text
accepted source update
      │
      ├── immutable attempt/event history
      └── compare source version
             ├── newer → upsert current
             ├── older → STALE_NOOP, retain audit
             └── same version conflicting payload → BLOCK
```

**Raw log**, **window aggregate** và **entity current state** là ba sản phẩm khác nhau. Một event quá muộn cho aggregation không tự động bị xóa khỏi raw hoặc khỏi mọi quy trình sửa trạng thái.

### 11.1. Những metadata phải có

```text
stream_id, source_system, tenant_id
source_partition, source_offset, producer_event_id
business_key, source_entity_version
event_at, ingested_at, processed_at, published_at
payload_hash, schema_version, semantic_version
watermark_at_arrival, watermark_policy_version
window_start, window_end, grace
classification, reason_codes, evidence_refs
evaluation_run, partition_progress_snapshot_id
accepted_version, window_revision, publication_version
late_side_output_id, recovery_owner, incident_id
source_manifest_ref, expected_keys, lineage
```

Không có `watermark_at_arrival`, việc tính lại classification nhiều giờ sau rất dễ cho kết quả khác. Không có source version, không nên khẳng định một update mới hơn chỉ từ thời điểm broker nhận.

## 12. PostgreSQL: lưu quan sát có nguồn gốc và watermark

Ví dụ sử dụng **PostgreSQL 15+**. SQL mô phỏng một **tập event đã được deduplicate an toàn**, lưu watermark đã chụp tại điểm nhận vào operator. Production cần giữ **delivery log raw bất biến**, hash, checkpoint offsets, quyền truy cập và transaction/outbox riêng.

### 12.1. Bảng event duy nhất và watermark tại thời điểm đánh giá

```sql
CREATE TABLE dq_stream_event (
    stream_id TEXT NOT NULL,
    source_partition INT NOT NULL,
    source_offset BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    arrival_watermark TIMESTAMPTZ,
    amount_minor NUMERIC(20,0),
    payload_hash TEXT NOT NULL,
    PRIMARY KEY (stream_id, event_id),
    UNIQUE (stream_id, source_partition, source_offset),
    CHECK (source_partition >= 0),
    CHECK (source_offset >= 0),
    CHECK (source_version >= 0),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(entity_id) <> ''),
    CHECK (BTRIM(payload_hash) <> '')
);
```

**Chú ý:** PK `(stream_id,event_id)` yêu cầu producer event ID duy nhất trong phạm vi stream. Khi nguồn có nhiều producer/tenant sử dụng cùng event ID, mở rộng khóa với **source namespace**; không tùy tiện nới unique constraint và làm mất khả năng dedup.

**Không dùng `ON CONFLICT DO NOTHING` như bằng chứng retry an toàn.** Nếu cùng event ID có hash khác, cần **BLOCK_PAYLOAD_CONFLICT** sau khi so raw delivery log. Bảng này chỉ nên chứa event sau khi tranh chấp identity được giải quyết.

### 12.2. Ví dụ bốn event thuộc W0

```sql
INSERT INTO dq_stream_event (
    stream_id, source_partition, source_offset,
    event_id, entity_id, source_version,
    event_at, received_at, arrival_watermark,
    amount_minor, payload_hash
) VALUES
('orders',0,101,'E101','O101',1,
 '2026-12-10T10:01:00Z','2026-12-10T10:01:05Z',
 '2026-12-10T10:00:40Z',120000,'h101'),
('orders',0,102,'E102','O102',1,
 '2026-12-10T10:04:20Z','2026-12-10T10:04:22Z',
 '2026-12-10T10:03:55Z',200000,'h102'),
('orders',0,103,'E103','O103',1,
 '2026-12-10T10:02:40Z','2026-12-10T10:05:50Z',
 '2026-12-10T10:05:15Z',150000,'h103'),
('orders',0,104,'E104','O104',1,
 '2026-12-10T10:03:30Z','2026-12-10T10:07:15Z',
 '2026-12-10T10:07:05Z',80000,'h104');
```

Số tiền chỉ dùng minh họa đối soát **theo cùng event ID và currency đã cố định trong contract**; hệ thống tiền thật cần có `currency_code`, event type và logic refund. Các hash `h101...` là **ký hiệu minh họa**, không phải SHA-256 đã xác minh.

Giá trị watermark trong dữ liệu thử là **input quan sát đã lưu** từ cơ chế progress của toàn stream; query phân loại **không được tự giả tạo** chúng từ bốn event trong W0.

### 12.3. Manifest nguồn của cửa sổ

```sql
CREATE TABLE dq_stream_window_manifest (
    stream_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    source_window_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (stream_id, window_start),
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

INSERT INTO dq_stream_window_manifest
VALUES (
    'orders',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:05:00Z',
    4, TRUE, TRUE,
    'source-manifest-w0-demo'
);
```

Một manifest có `expected=4` là ví dụ học; thực tế phải do **source đủ thẩm quyền và đã chốt** cung cấp. Nếu thiếu manifest, **không tự suy expected=COUNT(raw)**.

## 13. SQL: phân loại sự kiện theo watermark tại lúc nhận

`DATE_BIN` trong PostgreSQL hỗ trợ cửa sổ thời gian có độ dài cố định. Query dưới dùng origin UTC, mỗi window dài 5 phút và grace 2 phút.

```sql
WITH windowed AS (
    SELECT
        e.*,
        DATE_BIN(
            INTERVAL '5 minutes',
            e.event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start
    FROM dq_stream_event AS e
    WHERE e.stream_id = 'orders'
),
boundaries AS (
    SELECT
        *,
        window_start + INTERVAL '5 minutes'
            AS window_end,
        window_start + INTERVAL '7 minutes'
            AS final_boundary,
        EXTRACT(EPOCH FROM (received_at - event_at))
            AS arrival_lag_seconds
    FROM windowed
),
classified AS (
    SELECT
        *,
        CASE
            WHEN arrival_watermark IS NULL
                THEN 'UNKNOWN_WATERMARK'
            WHEN event_at > received_at
                 + INTERVAL '30 seconds'
                THEN 'INVALID_CLOCK'
            WHEN arrival_watermark >= final_boundary
                THEN 'TOO_LATE'
            WHEN arrival_watermark >= window_end
                THEN 'LATE_WITHIN_GRACE'
            ELSE 'WINDOW_OPEN'
        END AS disposition,
        CASE
            WHEN arrival_watermark IS NULL THEN NULL
            ELSE event_at < arrival_watermark
        END AS behind_watermark
    FROM boundaries
)
SELECT
    event_id,
    event_at,
    received_at,
    arrival_watermark,
    window_start,
    window_end,
    final_boundary,
    arrival_lag_seconds,
    behind_watermark,
    disposition
FROM classified
WHERE window_start =
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
ORDER BY received_at, source_offset;
```

Kết quả mong đợi:

| `event_id` | `arrival_lag_seconds` | `behind_watermark` | `disposition` |
|---|---:|---|---|
| E101 | 5 | FALSE | WINDOW_OPEN |
| E102 | 2 | FALSE | WINDOW_OPEN |
| E103 | 190 | TRUE | LATE_WITHIN_GRACE |
| E104 | 225 | TRUE | TOO_LATE |

### 13.1. Vì sao kiểm tra CLOCK trước TOO_LATE?

Một timestamp nguồn tương lai bất thường có thể bị dùng để tính window/WM sai. Bài sử dụng dung sai **30 giây** như quy ước minh họa; ngưỡng thật phải được phê duyệt theo clock synchronization và domain. Nếu phát hiện clock invalid, **không** cho qua grace logic rồi tự nhận đó là một event đúng ngữ nghĩa thời gian.

### 13.2. Vì sao không dùng received_at thay arrival_watermark?

Nếu dùng:

```sql
CASE
  WHEN received_at >= window_end + INTERVAL '2 minutes'
  THEN 'TOO_LATE'
END
```

thì đang áp một **hạn wall-clock theo timestamp nhận**, không phải chính sách event-time progress ở ví dụ. Một nguồn backlog có WM đứng có thể cần chính sách khác; query như trên sẽ phân loại khác so với engine. Nếu doanh nghiệp muốn deadline tuyệt đối dựa trên đồng hồ, đó là **một gate khác**, cần ghi tên và kiểm tra độc lập.

### 13.3. Vì sao phải lưu watermark lúc nhận?

Khi query chạy lại sau một ngày, watermark hiện tại có thể là `ngày D+1`. Nếu dùng watermark hiện tại, **cả bốn event W0 đều bị xem là TOO_LATE** khi hồi cứu, dù E101/E102/E103 được chấp nhận đúng policy vào lúc chạy. Vì vậy, classification audit phải lưu **arrival watermark, policy version, checkpoint và input snapshot**.

## 14. SQL: phát hiện out-of-order bằng running maximum

Dùng `LAG(event_at)` chỉ so với **event ngay trước** có thể bỏ sót một event nằm sau event gần nhất nhưng vẫn **thấp hơn event-time lớn nhất từng thấy**.

Ví dụ event times theo thứ tự nhận:

```text
10:01:00 → 10:04:20 → 10:02:40 → 10:03:30
```

Event thứ tư `10:03:30` lớn hơn `10:02:40` nhưng vẫn nhỏ hơn **running max 10:04:20**, nên vẫn là out-of-order nếu policy đo với max đã thấy.

```sql
WITH prior_max AS (
    SELECT
        stream_id,
        source_partition,
        source_offset,
        event_id,
        entity_id,
        source_version,
        event_at,
        received_at,
        MAX(event_at) OVER (
            PARTITION BY stream_id, source_partition
            ORDER BY received_at, source_offset, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS previous_max_event_time,
        MAX(source_version) OVER (
            PARTITION BY stream_id, entity_id
            ORDER BY received_at, source_partition,
                     source_offset, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS previous_max_entity_version
    FROM dq_stream_event
    WHERE stream_id = 'orders'
)
SELECT
    event_id,
    event_at,
    previous_max_event_time,
    (
        previous_max_event_time IS NOT NULL
        AND event_at < previous_max_event_time
    ) AS event_time_out_of_order_by_partition,
    previous_max_entity_version,
    (
        previous_max_entity_version IS NOT NULL
        AND source_version < previous_max_entity_version
    ) AS stale_entity_version_by_arrival
FROM prior_max
ORDER BY received_at, source_offset;
```

Với bốn event W0, cờ `event_time_out_of_order_by_partition` theo thứ tự nhận là **FALSE, FALSE, TRUE, TRUE**. Không có stale entity update vì mỗi entity mới xuất hiện một lần.

**Không lấy cờ partition disorder làm lỗi nghiêm trọng mặc định.** Nhiều entity khác nhau có event times không đồng bộ là bình thường. Nguy cơ **ghi đè current state** phải dựa vào **cùng entity và source version**. Nếu data model không bảo đảm source version tăng đơn điệu, phải dùng sequence/transaction order đáng tin hơn hoặc tách đánh giá thành `ORDER_UNKNOWN`.

### 14.1. Không nhầm thứ tự offset với thứ tự business update

Trong ví dụ offset 101–104 tăng đều, nhưng event times `10:04:20→10:02:40` giảm. **Broker order vẫn đúng** vì offset tăng. Việc này không chứng minh broker lỗi; nó cho biết **event-time disorder** trong lưu lượng nguồn.

### 14.2. Cần xử lý tie-breaker và idempotency

Để tái lập thứ tự khi `received_at` bằng nhau, query thêm `source_offset/event_id`. Trong hệ thống nhiều partition, thứ tự so giữa các partitions là **quy ước đánh giá**; source sequence per entity có thẩm quyền hơn nếu muốn giải quyết xung đột current state.

## 15. PostgreSQL: kiểm soát watermark theo partition

Nên ghi **lịch sử watermark** thay vì chỉ giữ giá trị hiện tại.

```sql
CREATE TABLE dq_stream_partition_progress (
    stream_id TEXT NOT NULL,
    partition_id INT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    watermark_at TIMESTAMPTZ,
    is_idle BOOLEAN NOT NULL,
    idle_verified BOOLEAN NOT NULL,
    evidence_ref TEXT,
    PRIMARY KEY (stream_id, partition_id, observed_at),
    CHECK (partition_id >= 0)
);
```

### 15.1. Phát hiện watermark đi lùi

```sql
WITH history AS (
    SELECT
        *,
        LAG(watermark_at) OVER (
            PARTITION BY stream_id, partition_id
            ORDER BY observed_at
        ) AS prior_watermark
    FROM dq_stream_partition_progress
    WHERE stream_id = 'orders'
)
SELECT
    stream_id, partition_id, observed_at,
    prior_watermark, watermark_at
FROM history
WHERE prior_watermark IS NOT NULL
  AND watermark_at IS NOT NULL
  AND watermark_at < prior_watermark;
```

Nếu có hàng trả về, **WATERMARK_REGRESSION** cần điều tra. Trong một engine watermark đơn điệu, tiến độ không được tự đi lùi sau retry/rebalance mà không có một **epoch/partition generation mới** với quy tắc xử lý state rõ ràng.

### 15.2. Lấy effective watermark trong một snapshot progress

```sql
WITH latest AS (
    SELECT DISTINCT ON (stream_id, partition_id)
        stream_id, partition_id, observed_at,
        watermark_at, is_idle,
        idle_verified, evidence_ref
    FROM dq_stream_partition_progress
    WHERE stream_id = 'orders'
      AND observed_at <= $1::TIMESTAMPTZ
    ORDER BY stream_id, partition_id,
             observed_at DESC
),
assessment AS (
    SELECT
        COUNT(*) AS known_partitions,
        COUNT(*) FILTER (
            WHERE is_idle AND NOT idle_verified
        ) AS unverified_idle_partitions,
        COUNT(*) FILTER (
            WHERE NOT is_idle AND watermark_at IS NULL
        ) AS active_without_watermark,
        COUNT(*) FILTER (WHERE NOT is_idle)
            AS active_partitions,
        MIN(watermark_at) FILTER (
            WHERE NOT is_idle
        ) AS effective_watermark
    FROM latest
)
SELECT
    *,
    CASE
        WHEN known_partitions = 0
          OR unverified_idle_partitions > 0
          OR active_without_watermark > 0
          OR active_partitions = 0
        THEN 'UNKNOWN_PROGRESS'
        ELSE 'WATERMARK_AVAILABLE'
    END AS progress_status
FROM assessment;
```

**Giới hạn quan trọng:** query chỉ nhìn các partition **đã có dòng progress**. Phải đối chiếu với **registry/manifest các partition được kỳ vọng** để phát hiện partition chưa bao giờ báo cáo. Nếu 2 partition hiện diện nhưng kỳ vọng 3, query không thể tự nhận đủ.

Không chọn min watermark trên **tập partition thiếu**, và không tự bỏ partition chậm vì idle không được xác minh. Cũng cần kiểm tra freshness của `observed_at` để không dùng watermark quá cũ làm bằng chứng stream khỏe.

## 16. SQL: đối soát raw, side output và fact cuối cửa sổ

### 16.1. Tỷ lệ late phải tính trên event unique đã phân loại

```sql
WITH w AS (
    SELECT
        event_id,
        amount_minor,
        DATE_BIN(
            INTERVAL '5 minutes',
            event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start,
        arrival_watermark
    FROM dq_stream_event
    WHERE stream_id = 'orders'
),
classified AS (
    SELECT
        *,
        CASE
            WHEN arrival_watermark IS NULL
                THEN 'UNKNOWN'
            WHEN arrival_watermark >=
                window_start + INTERVAL '7 minutes'
                THEN 'TOO_LATE'
            WHEN arrival_watermark >=
                window_start + INTERVAL '5 minutes'
                THEN 'LATE_WITHIN_GRACE'
            ELSE 'WINDOW_OPEN'
        END AS status
    FROM w
)
SELECT
    window_start,
    COUNT(*) AS raw_unique_events,
    COUNT(*) FILTER (
        WHERE status = 'WINDOW_OPEN'
    ) AS window_open_events,
    COUNT(*) FILTER (
        WHERE status = 'LATE_WITHIN_GRACE'
    ) AS late_within_grace_events,
    COUNT(*) FILTER (
        WHERE status = 'TOO_LATE'
    ) AS too_late_events,
    COUNT(*) FILTER (
        WHERE status = 'UNKNOWN'
    ) AS unknown_events,
    ROUND(
        COUNT(*) FILTER (
            WHERE status = 'TOO_LATE'
        )::NUMERIC / NULLIF(COUNT(*),0),
        6
    ) AS too_late_share
FROM classified
GROUP BY window_start
ORDER BY window_start;
```

Kết quả W0: `raw=4`, `window_open=2`, `within_grace=1`, `too_late=1`, `unknown=0`, `too_late_share=0.25`.

**Không dùng query đơn giản này để hợp thức hóa timestamp sai đồng hồ**; production phải tái sử dụng **cùng classification chuẩn ở mục 13**, bao gồm `INVALID_CLOCK`, contract version và idempotent raw identity. Đừng định nghĩa disposition khác nhau ở hai điểm trong pipeline mà không ghi version.

### 16.2. Bảng event đã công bố theo revision

```sql
CREATE TABLE dq_stream_published_window_event (
    stream_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0),
    revision BIGINT NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (stream_id, window_start, event_id),
    CHECK (revision > 0)
);
```

Đây là **projection hiện hành theo event** cho cửa sổ, không phải lịch sử revisions. Bảng audit phiên bản publication cần lưu riêng; `PRIMARY KEY` ở đây tránh event được cộng **hai lần** vào cùng window khi retry. Khi revision mới, thay đổi phải được cập nhật bằng transaction/conditional upsert.

### 16.3. Đối soát accepted event keys với published keys

Ví dụ dùng cùng chính sách như mục 13; accepted gồm WINDOW_OPEN và LATE_WITHIN_GRACE.

```sql
WITH accepted AS (
    SELECT
        e.stream_id,
        DATE_BIN(
            INTERVAL '5 minutes',
            e.event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start,
        e.event_id,
        e.amount_minor
    FROM dq_stream_event AS e
    WHERE e.stream_id = 'orders'
      AND e.arrival_watermark IS NOT NULL
      AND e.event_at <= e.received_at
          + INTERVAL '30 seconds'
      AND e.arrival_watermark <
        DATE_BIN(
            INTERVAL '5 minutes',
            e.event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) + INTERVAL '7 minutes'
),
fact AS (
    SELECT
        stream_id, window_start, event_id, amount_minor
    FROM dq_stream_published_window_event
    WHERE stream_id = 'orders'
),
diff AS (
    SELECT
        COALESCE(a.window_start, f.window_start)
            AS window_start,
        CASE
            WHEN a.event_id IS NULL
                THEN 'FACT_WITHOUT_ACCEPTED'
            WHEN f.event_id IS NULL
                THEN 'ACCEPTED_NOT_PUBLISHED'
            WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS result
    FROM accepted a
    FULL OUTER JOIN fact f
      ON f.stream_id = a.stream_id
     AND f.window_start = a.window_start
     AND f.event_id = a.event_id
)
SELECT
    window_start,
    COUNT(*) FILTER (
        WHERE result = 'ACCEPTED_NOT_PUBLISHED'
    ) AS accepted_without_fact,
    COUNT(*) FILTER (
        WHERE result = 'FACT_WITHOUT_ACCEPTED'
    ) AS fact_without_accepted,
    COUNT(*) FILTER (
        WHERE result = 'VALUE_MISMATCH'
    ) AS value_mismatch_keys
FROM diff
GROUP BY window_start
ORDER BY window_start;
```

Nếu published chứa đúng E101/E102/E103 và amount khớp, ba mismatch count của W0 đều 0. **Không thêm E104 vào fact** trước khi có một **restatement** được duyệt sau final. Nếu consumer là bảng order state có CDC nhiều version/order, không dùng một event→một fact như ví dụ; cần reconciliation riêng theo entity version/lineage.

### 16.4. Lưu revision để chống “cộng hai lần”

```sql
-- Pseudopattern: cập nhật bản projection hiện hành bằng
-- revision lớn hơn, không INSERT cộng thêm bản cũ.
INSERT INTO dq_stream_published_window_event (
    stream_id, window_start, event_id,
    amount_minor, revision, published_at
)
VALUES (
    'orders',
    '2026-12-10T10:00:00Z',
    'E103', 150000, 2, NOW()
)
ON CONFLICT (stream_id, window_start, event_id)
DO UPDATE SET
    amount_minor = EXCLUDED.amount_minor,
    revision = EXCLUDED.revision,
    published_at = EXCLUDED.published_at
WHERE dq_stream_published_window_event.revision
      < EXCLUDED.revision;
```

**Không coi đoạn này là exactly-once hoàn chỉnh.** Nếu cùng revision được retry với payload **khác**, điều kiện `<` sẽ bỏ qua thay đổi nhưng không cảnh báo. Production phải so fingerprint và trả **REVISION_CONFLICT**; đồng thời ghi append-only publication audit, dùng outbox/transaction và kiểm tra publication version của consumer.

## 17. Java 17+: phân loại window và state update theo source version

Ví dụ Java sau cố ý tách hai hành vi:

1. **Phân loại event-time window** dựa trên watermark được lưu, không dùng đồng hồ hiện tại.
2. **Cập nhật current entity state** bằng `sourceVersion` tăng đơn điệu, có idempotency theo `eventId/payloadHash`.

Đây là mô phỏng **một luồng xử lý trong bộ nhớ** để học cách áp dụng contract. Trong hệ thống nhiều worker, cần unique constraints, transaction, checkpoint và state store có điều phối; `HashMap` không phải bằng chứng exactly-once phân tán.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class StreamLateAndReorderGate {
    enum WindowState {
        WINDOW_OPEN, LATE_WITHIN_GRACE,
        TOO_LATE, INVALID_CLOCK, UNKNOWN_WATERMARK
    }

    record StreamEvent(
        String eventId, String entityId,
        long sourceVersion,
        Instant eventAt, Instant receivedAt,
        String payloadHash
    ) {}

    record Classification(
        WindowState state,
        Instant windowStart,
        Instant windowEnd,
        Instant finalBoundary,
        boolean behindWatermark,
        long arrivalLagSeconds
    ) {}

    static Classification classify(
            StreamEvent event, Instant watermark,
            Duration grace, Duration maxFutureSkew) {
        Objects.requireNonNull(event);
        Objects.requireNonNull(event.eventAt());
        Objects.requireNonNull(event.receivedAt());
        Objects.requireNonNull(grace);
        Objects.requireNonNull(maxFutureSkew);
        if (grace.isNegative() || maxFutureSkew.isNegative())
            throw new IllegalArgumentException(
                "Negative policy duration"
            );

        // UTC tumbling window 5 phút, origin tại Unix epoch.
        long startSeconds = Math.floorDiv(
            event.eventAt().getEpochSecond(), 300L
        ) * 300L;
        Instant start = Instant.ofEpochSecond(startSeconds);
        Instant end = start.plus(Duration.ofMinutes(5));
        Instant finalBoundary = end.plus(grace);

        long lag = Duration.between(
            event.eventAt(), event.receivedAt()
        ).getSeconds();

        if (watermark == null)
            return new Classification(
                WindowState.UNKNOWN_WATERMARK,
                start, end, finalBoundary, false, lag
            );

        boolean behind = event.eventAt().isBefore(watermark);
        if (event.eventAt().isAfter(
                event.receivedAt().plus(maxFutureSkew)))
            return new Classification(
                WindowState.INVALID_CLOCK,
                start, end, finalBoundary, behind, lag
            );

        WindowState state;
        if (!watermark.isBefore(finalBoundary))
            state = WindowState.TOO_LATE;
        else if (!watermark.isBefore(end))
            state = WindowState.LATE_WITHIN_GRACE;
        else
            state = WindowState.WINDOW_OPEN;

        return new Classification(
            state, start, end, finalBoundary, behind, lag
        );
    }

    static final class VersionedEntityProjection {
        // Demo in-memory; real implementation uses DB transactions.
        private final Map<String, String> hashByEvent = new HashMap<>();
        private final Map<String, String> ownerByEntityVersion =
            new HashMap<>();
        private final Map<String, Long> currentVersion =
            new HashMap<>();
        private final Map<String, Long> largestObservedVersion =
            new HashMap<>();

        record ApplyResult(
            String status,
            boolean outOfOrderBySourceVersion,
            Long currentVersion
        ) {}

        ApplyResult apply(
                StreamEvent event, Classification c) {
            if (event.eventId() == null || event.eventId().isBlank()
                    || event.entityId() == null
                    || event.entityId().isBlank()
                    || event.payloadHash() == null
                    || event.payloadHash().isBlank()
                    || event.sourceVersion() < 0)
                return new ApplyResult("INVALID_IDENTITY", false,
                    currentVersion.get(event.entityId()));

            String existingHash = hashByEvent.get(event.eventId());
            if (existingHash != null) {
                return new ApplyResult(
                    existingHash.equals(event.payloadHash())
                        ? "DUPLICATE_NOOP"
                        : "BLOCK_PAYLOAD_CONFLICT",
                    false, currentVersion.get(event.entityId())
                );
            }

            String versionKey = event.entityId()
                + "#" + event.sourceVersion();
            String priorOwner = ownerByEntityVersion.get(versionKey);
            if (priorOwner != null
                    && !priorOwner.equals(event.eventId()))
                return new ApplyResult(
                    "BLOCK_VERSION_CONFLICT", false,
                    currentVersion.get(event.entityId())
                );

            Long priorMax = largestObservedVersion.get(
                event.entityId()
            );
            boolean reordered = priorMax != null
                && event.sourceVersion() < priorMax;

            hashByEvent.put(event.eventId(), event.payloadHash());
            ownerByEntityVersion.put(versionKey, event.eventId());
            largestObservedVersion.merge(
                event.entityId(), event.sourceVersion(),
                Math::max
            );

            if (c.state() == WindowState.TOO_LATE)
                return new ApplyResult(
                    "SIDE_OUTPUT_TOO_LATE", reordered,
                    currentVersion.get(event.entityId())
                );
            if (c.state() != WindowState.WINDOW_OPEN
                    && c.state() != WindowState.LATE_WITHIN_GRACE)
                return new ApplyResult(
                    "QUARANTINE_OR_UNKNOWN", reordered,
                    currentVersion.get(event.entityId())
                );

            Long old = currentVersion.get(event.entityId());
            if (old != null && event.sourceVersion() <= old)
                return new ApplyResult(
                    "STALE_VERSION_NOOP", reordered, old
                );

            currentVersion.put(
                event.entityId(), event.sourceVersion()
            );
            return new ApplyResult(
                "APPLIED", reordered, event.sourceVersion()
            );
        }
    }

    static StreamEvent event(
            String id, String entity, long version,
            String eventTime, String receivedTime) {
        return new StreamEvent(
            id, entity, version,
            Instant.parse(eventTime),
            Instant.parse(receivedTime), "hash-" + id
        );
    }

    public static void main(String[] args) {
        Duration grace = Duration.ofMinutes(2);
        Duration skew = Duration.ofSeconds(30);

        StreamEvent e101 = event(
            "E101","O101",1,
            "2026-12-10T10:01:00Z",
            "2026-12-10T10:01:05Z"
        );
        StreamEvent e102 = event(
            "E102","O102",1,
            "2026-12-10T10:04:20Z",
            "2026-12-10T10:04:22Z"
        );
        StreamEvent e103 = event(
            "E103","O103",1,
            "2026-12-10T10:02:40Z",
            "2026-12-10T10:05:50Z"
        );
        StreamEvent e104 = event(
            "E104","O104",1,
            "2026-12-10T10:03:30Z",
            "2026-12-10T10:07:15Z"
        );

        StreamEvent[] data = {e101,e102,e103,e104};
        String[] watermarks = {
            "2026-12-10T10:00:40Z",
            "2026-12-10T10:03:55Z",
            "2026-12-10T10:05:15Z",
            "2026-12-10T10:07:05Z"
        };

        VersionedEntityProjection projection =
            new VersionedEntityProjection();
        for (int i = 0; i < data.length; i++) {
            Classification c = classify(
                data[i], Instant.parse(watermarks[i]),
                grace, skew
            );
            VersionedEntityProjection.ApplyResult result =
                projection.apply(data[i], c);
            System.out.println(
                data[i].eventId() + ": "
                + c.state() + ", lag=" + c.arrivalLagSeconds()
                + "s, " + result.status()
            );
        }
        // E101: WINDOW_OPEN, lag=5s, APPLIED
        // E102: WINDOW_OPEN, lag=2s, APPLIED
        // E103: LATE_WITHIN_GRACE, lag=190s, APPLIED
        // E104: TOO_LATE, lag=225s, SIDE_OUTPUT_TOO_LATE

        // CDC ordering demo: version 12 đến trước version 11.
        StreamEvent u12 = event(
            "U12","O9",12,
            "2026-12-10T10:06:00Z",
            "2026-12-10T10:06:05Z"
        );
        StreamEvent u11 = event(
            "U11","O9",11,
            "2026-12-10T10:05:00Z",
            "2026-12-10T10:06:10Z"
        );
        Classification c12 = classify(
            u12, Instant.parse("2026-12-10T10:05:00Z"),
            grace, skew
        );
        Classification c11 = classify(
            u11, Instant.parse("2026-12-10T10:05:30Z"),
            grace, skew
        );

        System.out.println(projection.apply(u12,c12).status());
        // APPLIED (current O9 version=12)
        System.out.println(projection.apply(u11,c11).status());
        // STALE_VERSION_NOOP (current vẫn version=12)
        System.out.println(projection.apply(u12,c12).status());
        // DUPLICATE_NOOP (retry cùng event/hash)
    }
}
```

### 17.1. Giới hạn của ví dụ Java

1. `VersionedEntityProjection` chỉ lưu version hiện hành, không lưu payload/status của entity; khi production phải cập nhật state **atomically** theo source version với unique key và outbox.
2. Bảng `hashByEvent` mô phỏng dedup, nhưng **không lưu raw bytes**. Production phải lưu event bất biến, hash thật và kiểm tra version/tenant namespace.
3. Khi event quá muộn, kết quả `SIDE_OUTPUT_TOO_LATE` chỉ là thông báo; cần **ghi bền vào quarantine/late queue**, có owner, TTL, idempotent replay và link tới publication bị ảnh hưởng.
4. Cờ reorder theo source version **không thay thế** metric event-time disorder theo partition; hai phép đo khác nhau.
5. `classify` chưa kiểm partition watermark đơn điệu, progress snapshot tương thích, schema và event time trust. Các bước này là **preflight bên ngoài**.
6. Ví dụ `getSeconds` làm tròn theo giây khi tính lag; hệ thống SLA mức milli/microsecond cần lưu chính xác `Duration` hoặc timestamp arithmetic có precision đủ.
7. Nếu một event có nguồn version mới nhưng thuộc window đã final, cần policy riêng cho entity current state và window restatement; code cố ý **không tự sửa** current state từ quá-muộn.
8. Không chạy Spark/Flink/Kafka hoặc tạo timer thật; tính đúng về kiến trúc cần mapping các state transitions vào framework và sink có revision semantics.

## 18. Quality gates cho stream và consumer

### 18.1. Các điều kiện cứng và mềm

| Gate | Finance settlement | Ops dashboard sơ bộ |
|---|---|---|
| Payload identity/hash conflict | **0, BLOCK** | **0, BLOCK** |
| Thiếu event source theo manifest | **Không cho** | Có thể cho giới hạn đã phê duyệt |
| Too-late event thuộc kỳ đã final | Yêu cầu sửa/restate trước quyết toán | Có thể công bố với disclaimer, owner, expiry |
| CDC version cũ ghi đè mới | **0, BLOCK** | **0, BLOCK** |
| Trùng business event khi sink retry | **0, BLOCK** | **0, BLOCK** |
| Key/value mismatch accepted→published | **0, BLOCK** | **0, BLOCK** |
| Watermark/partition evidence thiếu | **UNKNOWN**, chưa publish | **UNKNOWN** nếu bắt buộc để hiểu window |
| Late-within-grace event | Nhận theo policy nhưng xét deadline | Có thể sửa phiên bản aggregate |
| Quá hạn SLA publication | **BLOCK** nếu deadline bắt buộc | WARN/BLOCK theo consumer |
| Provisional revision/limitations | Không cho settlement chính thức | Cho phép nếu có banner, owner, TTL |

**Tỷ lệ late thấp không tự tạo quyền phát hành.** Một event có amount lớn bị bỏ sau final có thể tạo rủi ro hơn hàng nghìn event trễ nhỏ. Cần metric theo **business impact** nếu source có chứng cứ giá trị đáng tin; không mặc định amount của event thiếu bằng 0.

### 18.2. Trạng thái vận hành có lý do

| Trạng thái | Điều kiện |
|---|---|
| `PASS` | Đủ bằng chứng, watermark/finality hợp lệ, reconciliation và hard rules đạt |
| `READY_WITH_LIMITATIONS` | Có chênh được policy cho phép, bị giới hạn consumer/field/kỳ, disclosure/expiry được thực thi |
| `BLOCK` | Có lỗi được xác nhận: payload conflict, write trùng, stale overwrite, sai tiền/khóa, vượt hard SLA |
| `UNKNOWN` | Thiếu watermark/manifest/source truth, partition health không rõ, window chưa final theo policy |
| `QUARANTINED_LATE` | Event quá hạn được lưu bền và chờ điều tra/restate |
| `RESTATED` | Một publication mới đã thay thế phiên bản cũ có audit và approval |

Không dùng `NULL→0` để biến missing watermark thành “0 event quá muộn”. Một luồng không đo được late rate cần được đánh giá **UNKNOWN_METRIC**, không phải đạt 100%.

### 18.3. Ba checkpoint của stream

```text
CP1 RECEIPT
  source offsets/manifest, unique identity,
  event_at type/timezone, arrival lag,
  raw hash, partition progress
             │
             ▼
CP2 STREAM PROCESSING
  window selection, captured watermark,
  grace policy, source version ordering,
  accepted vs too-late vs invalid/unknown,
  side outputs and revision audit
             │
             ▼
CP3 PUBLICATION
  key/value reconciliation, revision/upsert,
  finality evidence, consumer deadline,
  access/purpose, publication version,
  correction/restate acknowledgment
```

**CP1 PASS không chứng minh W đã final. CP2 phân loại đủ không chứng minh CP3 đã xuất đúng. CP3 khớp accepted không chứng minh không có sự kiện quá muộn bị loại khỏi kết quả.** Phải giữ reason/counters của cả ba checkpoint và một quyết định readiness theo consumer.

## 19. Chiến lược xử lý event đến muộn

### 19.1. Bốn chính sách phổ biến

1. **Drop có audit:** chỉ phù hợp khi consumer chấp nhận mất event sau hạn. Vẫn phải lưu nguồn/late side output và theo dõi số bản ghi bị loại; không xóa không dấu vết.
2. **Late update trong grace:** sửa aggregate/state bằng revision có key ổn định; consumer hiểu upsert/delta/retraction.
3. **Side output + compensating replay:** đưa too-late events vào queue bền, xác minh nguyên nhân, tái tính window lịch sử bằng run mới.
4. **Chờ lâu hơn trước khi final:** tăng độ trễ công bố để giảm too-late, nhưng ảnh hưởng SLA và kích thước state.

Không có giải pháp luôn tốt: **latency, completeness, correctness, state storage và khả năng chấp nhận sửa số liệu** tạo thành các trade-off cần được owner phê duyệt.

### 19.2. Upsert, retraction và exactly-once effect

Nếu aggregate ban đầu là **2**, late event tăng thành **3**:

- **Upsert/replacement:** ghi `(window=W0, revision=2, count=3)` thay bản `revision=1,count=2`.
- **Delta:** gửi một sự kiện điều chỉnh `+1` kèm idempotency key.
- **Retraction:** hủy đóng góp cũ trước khi áp kết quả mới, nếu framework/sink hỗ trợ.

Không gửi **count=2** rồi **count=3** vào hệ thống chỉ biết `SUM`, vì sẽ thành 5. Với retry, dùng **unique publication key, monotonic revision và transaction/outbox**; nếu cùng revision nhưng nội dung khác, phải báo **REVISION_CONFLICT**.

### 19.3. Khi event tới sau final

Một too-late event nên giữ tối thiểu:

```text
event_id, entity_id, raw_payload_ref/hash
event_at, received_at, arrival_watermark
window_start/end, final_boundary, policy_version
reason = TOO_LATE_AFTER_FINAL
source_partition/offset/version
affected_publication_version
owner, severity, retry/restate_plan_id
assessed_at, evidence_ref
```

Nếu consumer cần completeness tuyệt đối, **BLOCK hoặc restate** trước sử dụng chính thức. Nếu dashboard cho phép số liệu sơ bộ, phải ghi rõ **số event bị loại, impact đã biết, revision, thời hạn, owner và kế hoạch cập nhật**.

### 19.4. Replaying với watermark khác có thể đổi kết luận

Cùng một raw event, nếu khi replay dùng watermark mới thì nó có thể bị đánh giá too late dù lần đầu đúng hạn. Vì vậy cần phân biệt:

- **Recompute historical result:** dùng **captured watermark/policy version** hoặc tái dựng progress deterministically theo run.
- **Reassessment under new policy:** tạo run/version mới, giải thích khác biệt.
- **Restatement:** công bố bản sửa đã phê duyệt; không xóa quyết định cũ.

Không lấy kết quả của hai run khác watermark/policy rồi kết luận stream “cải thiện” chỉ vì tỷ lệ too-late thấp hơn.

## 20. Quan sát sự cố và xử lý nguyên nhân gốc

### 20.1. Những dấu hiệu cần cảnh báo

| Triệu chứng | Giả thuyết | Phép kiểm |
|---|---|---|
| Too-late tăng sau deploy | Watermark đẩy nhanh, clock skew hoặc partition routing đổi | So code/config/WM history và raw event time |
| Watermark đứng lâu | Partition idle chưa đánh dấu, connector bị nghẽn | Progress per partition, heartbeat, backlog |
| Out-of-order per entity tăng | CDC reorder, nhiều partitions, source version không đồng nhất | Source sequence, key routing, offset |
| Revision count tăng mạnh | Grace quá rộng hoặc nguồn bất ổn | Window revision history và source lag |
| Đếm aggregate tăng gấp đôi | Sink cộng replacement như delta | Unique window key/revision và outbox |
| Không có late events nhưng lag cao | Ngừng ingest/thiếu manifest, không có event để đo | Expected events, heartbeat, source coverage |
| Current status lùi từ PAID về PENDING | Update cũ ghi đè update mới | Source version/order guard |
| P95 latency tốt nhưng Finance trễ | Đánh đồng p95 với deadline tuyệt đối | Consumer cutoff và late publication |
| Side output tăng tuổi tồn đọng | Không có owner hoặc replay bị lỗi | Quarantine queue age, retry/incident |
| Nhiều event ở tương lai | Timezone, device clock, producer timestamp contract | Clock-skew policy và raw examples |

### 20.2. Runbook xử lý sự cố

1. **Khoanh phạm vi:** stream, tenant, partition, cửa sổ, source snapshot, consumer, thời gian bắt đầu lỗi.
2. **Đóng băng bằng chứng:** raw deliveries, event IDs/hashes, offsets, event/receipt timestamps, watermark history và publication revisions.
3. **Tách nguyên nhân:** đến muộn thật, bất thường đồng hồ, partition kẹt, CDC reorder, duplicate, nguồn thiếu, sai mapping hay sink lỗi.
4. **Chặn tác động nguy hiểm:** tạm dừng quyết toán hoặc thu hồi publication sai, không xóa raw.
5. **Đo blast radius:** too-late unique events, accepted key gaps, source manifest gaps, amount/currency/tenant bị ảnh hưởng.
6. **Kiểm tra cấu hình:** watermark strategy, idle detection, grace, state TTL, retry/offset commit và policy version.
7. **Dry-run correction:** dùng snapshot bất biến, so kết quả cũ/mới theo keys và amount; kiểm revision và version hiện hành.
8. **Phê duyệt khôi phục:** owner/consumer xác nhận replay/restate, effective date và giới hạn.
9. **Replay idempotent:** version mới, không ghi đè state với source version cũ; side outputs có audit.
10. **Đối soát:** source→raw, raw→accepted/side-output/quarantine, accepted→published, event/entity version và giá trị.
11. **Thông báo consumer:** ai đã đọc bản cũ, publication nào được supersede, deadline/giới hạn của bản mới.
12. **Regression test + monitoring:** kiểm biên window/grace, watermark regression, duplicated deliveries, stale CDC, replay/idempotency; đóng incident khi evidence đạt.

### 20.3. Đừng “chữa” too-late bằng cách tăng grace vô hạn

Tăng grace có thể giảm too-late **được ghi nhận**, nhưng:

- Kéo dài thời gian final, tăng state storage.
- Gây nhiều revisions, làm các báo cáo thay đổi lâu hơn.
- Không sửa được source missing hoặc clock-skew.
- Có thể làm quá deadline consumer.
- Khi không có nguồn kỳ vọng, không có căn cứ chọn ngưỡng.

Hãy phân tích **phân bố arrival lag/late-to-window theo cohort, partition và giờ cao điểm**, rủi ro consumer, và thử nghiệm policy mới trên cùng raw history trước khi thay.

## 21. Bài thực hành có đáp án

### 21.1. Bài tập A — Phân loại bốn event

Cho `W0=[10:00,10:05)`, grace `2 phút` và dữ liệu:

```text
E101 event=10:01:00, received=10:01:05, WM=10:00:40
E102 event=10:04:20, received=10:04:22, WM=10:03:55
E103 event=10:02:40, received=10:05:50, WM=10:05:15
E104 event=10:03:30, received=10:07:15, WM=10:07:05
```

**Yêu cầu:** (1) Tính arrival lag mỗi event. (2) Phân loại window. (3) Cho biết event nào thuộc final W0 nếu không restate.

**Đáp án A:**

- Arrival lag lần lượt **5, 2, 190, 225 giây**.
- Window disposition: **WINDOW_OPEN, WINDOW_OPEN, LATE_WITHIN_GRACE, TOO_LATE**.
- Final W0 chứa **E101, E102, E103**, count **3**; **E104** vào side output có raw/evidence và chỉ được thêm qua restatement được duyệt.

### 21.2. Bài tập B — Phân biệt reorder và lateness

Thứ tự event time được nhận trên cùng partition là:

```text
10:01:00 → 10:04:20 → 10:02:40 → 10:03:30
```

**Câu hỏi:**

1. Nếu so với **running max của những event đã thấy**, event thứ mấy out-of-order?
2. Nếu chỉ dùng `LAG(event_at)`, event nào có thể bị bỏ sót?
3. Có thể kết luận state của mọi entity bị cập nhật sai không?

**Đáp án B:** Event thứ **3 và 4** thấp hơn running max `10:04:20`; `LAG` chỉ thấy event thứ 3 giảm so với `10:04:20`, event thứ 4 tăng so với `10:02:40` nên **bỏ sót event thứ 4**. Không thể kết luận state sai khi các event thuộc entity khác nhau; cần kiểm **source sequence theo entity**.

### 21.3. Bài tập C — Ranh giới watermark và grace

`W=[10:00,10:05)`, `G=2 phút`. Xét watermark ngay trước khi nhận một event có `event_at=10:03`:

1. `WM=10:04:59.999`.
2. `WM=10:05:00.000`.
3. `WM=10:06:59.999`.
4. `WM=10:07:00.000`.
5. `WM=NULL`.

**Đáp án C:** (1) **WINDOW_OPEN**; (2) và (3) **LATE_WITHIN_GRACE**; (4) **TOO_LATE**; (5) **UNKNOWN_WATERMARK**. Event ở đúng `event_at=10:05:00` phải thuộc **W1**, không phải W0.

### 21.4. Bài tập D — Mẫu số nào đo cái gì?

Source manifest W0 xác nhận **4 unique events**. Raw nhận đủ 4; 3 được đưa vào window, 1 quá muộn và ghi side output. Published final window có đúng 3 event keys.

**Yêu cầu:** Tính receipt coverage, decision coverage, too-late share, published/expected coverage. Vì sao output reconciliation PASS không đủ cho Finance?

**Đáp án D:**

```text
Receipt coverage       = 4/4     = 100%
Decision coverage      = (3+1)/4 = 100%
Too-late share         = 1/4     = 25%
Published/expected     = 3/4     = 75%
Accepted↔published keys = 3↔3    = matched
```

Output được ghi **đúng theo chính sách loại too-late**, nhưng Finance yêu cầu đủ cả bốn event thì vẫn **NOT_READY**. Cần sửa/restate E104 theo hợp đồng và xác minh publication mới.

### 21.5. Bài tập E — CDC update ngược thứ tự

`U12(entity=O9,version=12,status=PAID)` đến trước `U11(version=11,status=PENDING)`.

**Câu hỏi:**

1. Current state cuối cùng nên là gì?
2. Có nên bỏ hẳn raw U11 không?
3. Khi hai event khác ID cùng claim `version=12` nhưng payload khác, xử lý ra sao?
4. Có được dùng offset của hai partitions khác nhau như global source sequence không?

**Đáp án E:** Giữ **version 12, status PAID** trong current; U11 là **STALE_VERSION_NOOP**, vẫn lưu raw/audit. Hai event khác ID cùng version có payload xung đột cần **BLOCK_VERSION_CONFLICT**. Không dùng offsets khác partitions làm thứ tự toàn cục; phải có version/LSN/sequence do source quy định.

### 21.6. Bài tập F — Watermark của ba partitions

Ba partitions có watermark lần lượt `10:07:10`, `10:06:40` và `10:03:00`. P2 không có traffic gần đây nhưng **chưa có chứng cứ idle**.

**Yêu cầu:**

1. Effective watermark an toàn theo chính sách min active?
2. Có được final W0 tại `WM≥10:07` không?
3. Nếu P2 được đánh dấu idle có chứng cứ, effective WM là bao nhiêu?
4. Khi P2 resume với event cũ phải làm gì?

**Đáp án F:** (1) **10:03:00**, (2) **chưa được final**. Nếu P2 được loại **đúng policy idle**, effective WM còn **min(10:07:10,10:06:40)=10:06:40**, vẫn **chưa chạm 10:07**. Khi P2 resume, lưu watermark/idle history và xử lý late events theo grace/side-output/restate; không âm thầm loại sự kiện.

### 21.7. Bài tập G — Đếm chồng các phiên bản aggregate

Window W0 emit `revision1,count=2` rồi `revision2,count=3`. Một sink dùng `SUM` trên mọi message nhận được và báo `count=5`.

**Yêu cầu:** Nêu lỗi và hai cách khắc phục; nếu revision 2 bị retry, làm sao không nhân count?

**Đáp án G:** Sink đã xem **hai bản thay thế** như hai giao dịch cộng dồn, nên sai. Dùng **upsert theo `(window,revision)` với current projection thay revision cũ**, hoặc gửi **delta +1/retraction -2 rồi +3** theo định dạng consumer hiểu. Retry có **idempotency key, monotonic revision, fingerprint và transaction/outbox**; cùng revision nhưng content khác phải BLOCK.

### 21.8. Bài tập H — Đến muộn hay dữ liệu không đến?

Một connector không nhận event nào trong 20 phút; dashboard báo **too-late-rate=0%**, trong khi nguồn có heartbeat và expected event count tăng liên tục.

**Yêu cầu:** Có được cho rằng timeliness đạt? Cần điều tra gì?

**Đáp án H:** **Không.** Rate 0% có thể do **không có event nào được quan sát để phân loại**. Phải kiểm expected-vs-observed source coverage, heartbeat, connector/broker offsets, partition progress, watermark lag, source outage và backlog. Nếu thiếu mẫu số/manifest hoặc stream chưa có đủ bằng chứng, kết luận **UNKNOWN/NOT_READY** theo policy, không tự PASS.

### 21.9. Bài tập I — Thiết kế runbook khi too-late tăng đột biến

Sau deployment, too-late rate từ 0,1% lên 8%. Một số producer gửi timestamp tương lai 2 giờ; watermark tăng đột biến rồi phần lớn event bình thường vào side output.

**Yêu cầu:** Đề xuất ít nhất tám bước khôi phục an toàn.

**Đáp án I tham khảo:**

1. Đóng băng deployment/config watermark, partition offsets, source sample và impacted publication versions.
2. So source event time vs broker receipt vs processing time và timezones.
3. Xác định producer/tenant gửi timestamp tương lai, kiểm clock-skew bounds.
4. Đo waterfall watermark per partition, phân biệt leap với idle/backpressure.
5. Chặn việc timestamp chưa xác minh tiếp tục đẩy watermark, theo chính sách có owner.
6. Giữ raw/side outputs và source manifests, không DROP event muộn.
7. Tạo replay plan cho affected windows, pin input/policy version và dry-run event counts/amount.
8. Xin approval của consumer owner để restate; không ghi đè final cũ.
9. Replay idempotent với revision mới, source version guard và outbox.
10. Đối soát source→raw→side/accepted→published theo event/entity key và value.
11. Thông báo các consumer đã dùng publication sai và phát bản superseding.
12. Bổ sung test future clock, watermark leap, partition idle, grace boundaries, source outage và duplicate retry.

### 21.10. Bài tập J — Chọn grace theo SLA thực tế

Consumer A cần báo cáo **trong vòng 1 phút sau window end**. Consumer B chấp nhận báo cáo final sau **10 phút**. Thống kê lịch sử cho biết phần lớn late events vào sau 2 phút nhưng một số kéo dài 8 phút.

**Yêu cầu:** Có nên đặt grace=10 phút cho cả hai consumer rồi tuyên bố cả hai đúng SLA không?

**Đáp án J:** **Không.** Grace=10 phút có thể giảm too-late nhưng khiến **finalization muộn** so với deadline của A. Có thể phát **provisional report** cho A trong 1 phút với disclosure, rồi cập nhật phiên bản nếu policy cho phép; hoặc A cần business fallback/đối soát nguồn khác. B có thể dùng grace dài hơn và final sau 10 phút nếu tất cả gates đạt. Phải đánh giá cùng lúc **lateness distribution, state cost, revision churn, consumer deadline, expected coverage, severity và khả năng chấp nhận correction**, không chỉ tối ưu too-late-rate.

## 22. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Dùng processing time để chia window event-time | Đơn 10:02 tới 10:05 bị đưa nhầm kỳ | Window bằng event time theo contract |
| Coi out-of-order là too-late | Loại event còn hợp lệ trong grace | Tách cờ reorder và window disposition |
| So với giờ hiện tại thay watermark | Sai trạng thái khi backlog hoặc reprocess | Chụp watermark lúc nhận |
| Coi grace là giới hạn arrival lag | Loại nhầm event dù window chưa final | Grace tính từ window end qua watermark |
| Dùng `LAG` thay running max để đo disorder | Bỏ sót event vẫn thấp hơn max đã thấy | Running `MAX(...)` và nguồn order contract |
| Dùng offset của các partition làm total order | Cập nhật sai entity | Source version/LSN hoặc routing đúng key |
| Update current state theo arrival order | Version cũ ghi đè mới | Monotonic entity version/CAS |
| Dedup theo event ID mà bỏ hash/version conflict | Che event khác payload | Identity + fingerprint check |
| Mất too-late event vì drop không audit | Mất dữ liệu, không thể restate | Durable side output + reason |
| Gửi count revisions và cộng tất cả | Nhân số aggregate | Upsert/delta/retraction có version |
| Không kiểm side output khi CP3 PASS | Fact khớp accepted nhưng thiếu event nguồn | Raw→accepted/side-output reconciliation |
| Too-late-rate 0 khi connector chết | KPI giả đẹp | Manifest/heartbeat/watermark health |
| Lấy max partition WM làm effective WM | Chốt trước khi partition chậm đến | Min active có idle evidence |
| Đánh dấu idle mọi partition im lặng | Bỏ mất dữ liệu khi nguồn hỏng | Idle policy và source evidence |
| Để future timestamp đẩy watermark | Hàng loạt event bình thường bị quá hạn | Clock-skew validation trước WM |
| Recompute classification với WM hiện tại | Lịch sử thay đổi không lý do | Captured WM/policy/run version |
| Coi p95 latency tốt là đạt deadline tuyệt đối | Bỏ lỡ kỳ quyết toán quan trọng | Deadline gate riêng |
| `NULL watermark→0 late` | Thiếu chứng cứ được xem là đạt | UNKNOWN và source health |
| Tăng grace vô hạn để giảm quá-muộn | Tăng state và trễ final, che nguồn lỗi | Tối ưu đa mục tiêu theo consumer |
| Thay đổi kết quả final không có revision | Mất audit, downstream sai | Publication version, restatement và notify |

## 23. Ghi nhớ

**Đánh giá dữ liệu đến muộn và sự kiện không đúng thứ tự** là đánh giá **thời gian, thứ tự, đầy đủ và tính đúng đắn của việc cập nhật state** trên cùng một luồng. Phải tách **event time** khỏi **ingestion/processing/publication time**; tách **out-of-order** khỏi **late relative to watermark**, **late within grace** và **too late after final**; tách **event identity** khỏi **entity source version**. Dùng watermark có kiểm chứng theo partition, lưu **watermark tại thời điểm nhận**, xác định window nửa mở và grace policy có version; không tự drop event quá muộn hoặc để update cũ ghi đè mới. Đối soát **source manifest → raw unique → accepted/side output/quarantine → published revision**, báo đúng tử số/mẫu số, clock skew, watermark lag, duplicate/conflict và consumer deadline. Kết quả chỉ sẵn sàng sử dụng khi **đủ bằng chứng, không vi phạm hard gate, có publication version và có khả năng sửa/restate với audit**.
