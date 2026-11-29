# Đánh đổi giữa chờ, loại bỏ, gộp hoặc lưu tạm dữ liệu

> **Chương:** Điều tiết tải  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời kiểm soát trạng thái, cửa sổ thời gian, lỗi và kiểm chứng kết quả.

Một pipeline nhận 12.000 sự kiện mỗi giây từ nguồn, nhưng công đoạn join dữ liệu tham chiếu rồi ghi vào cơ sở dữ liệu chỉ xử lý ổn định 9.000 sự kiện mỗi giây. Lúc đầu, mọi thứ vẫn hoạt động: hàng đợi hấp thụ được một đợt tăng tải. Sau vài phút, hàng đợi phình to, bộ nhớ tăng, GC chậm, độ trễ vượt SLA và tiến độ watermark bị giữ lại. Nếu tiếp tục nhận vô hạn, hệ thống có thể hết RAM hoặc đĩa. Nếu xóa bớt sự kiện cho nhanh, báo cáo có thể mất giao dịch. Nếu gộp các sự kiện, thứ tự và ý nghĩa của chúng có thể bị thay đổi.

Để điều tiết tải (*load regulation*), kỹ sư phải quyết định **làm gì khi tốc độ vào vượt năng lực xử lý hoặc tài nguyên đã gần giới hạn**. Bốn nhóm chiến lược phổ biến là:

1. **Chờ / tạo backpressure:** không nhận thêm ngay, yêu cầu upstream chậm lại.
2. **Loại bỏ / shed load:** chủ động bỏ bớt công việc theo quy tắc được phép.
3. **Gộp / coalesce:** hợp nhất nhiều cập nhật thành một kết quả đại diện khi ngữ nghĩa cho phép.
4. **Lưu tạm / buffer hoặc spill:** giữ dữ liệu chờ xử lý ở RAM, đĩa hoặc hàng đợi bền vững.

Không có chiến lược mặc định đúng cho mọi loại dữ liệu. **Sự kiện thanh toán**, **bản đo nhiệt độ**, **trạng thái hiển thị mới nhất** và **bản ghi debug** có các ràng buộc mất dữ liệu, thứ tự, thời gian và khả năng phát lại khác nhau. Mục tiêu của bài không chỉ là giữ cho chương trình “không crash”, mà là chọn chính sách bảo toàn đúng các bất biến nghiệp vụ trong giới hạn tài nguyên có thể đo và kiểm chứng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt tốc độ tiếp nhận, năng lực phục vụ, backlog, queueing latency, backpressure, drop và data loss thực sự.
2. Phân tích ưu/nhược của **wait**, **drop**, **coalesce** và **spill/buffer** theo tính đúng, latency, throughput, RAM/đĩa và khả năng recovery.
3. Chọn chính sách riêng cho sự kiện không thể mất, bản cập nhật trạng thái có thể thay thế, dữ liệu đo có thể aggregate và dữ liệu log có thể sampling.
4. Triển khai ví dụ Java 17 dùng `ArrayDeque`, `LinkedHashMap`, `BufferedWriter`/`BufferedReader` và file tạm để minh họa bốn lựa chọn, cùng các bất biến đối soát.
5. Dùng `BlockingQueue`, `offer` có timeout, `Semaphore`, `ExecutorService` và ranh giới ownership để tạo backpressure đúng cách.
6. Nhận biết trường hợp **gộp làm sai** event sourcing, tiền, max/min, thứ tự cập nhật, revision và cửa sổ event time.
7. Thiết kế lưu tạm có giới hạn, thứ tự phát lại, quota, backoff, checkpoint, retry, idempotency và cleanup an toàn.
8. Kiểm chứng tình huống burst, consumer chậm, poison event, shutdown, restart, nhiều partition, key skew và overflow bằng metric cùng test có chủ đích.

## 2. Định nghĩa vấn đề: một hàng đợi không thể hấp thụ chênh lệch mãi mãi

Gọi:

- `λ` (*lambda*): tốc độ **đến** trung bình, đơn vị record/giây.
- `μ` (*mu*): tốc độ xử lý **hoàn tất** của stage, cùng đơn vị.
- `B(t)`: số record đang chờ ở thời điểm `t`, theo cùng một phạm vi đo.
- `C`: số vị trí chờ hoặc số byte mà bộ đệm được phép chiếm.
- `L_q`: thời gian một record phải đợi trong hàng đợi, không tính riêng thời gian xử lý.
- `S`: độ lớn trung bình của bản ghi đã serialize; thực tế kích thước có phân bố, không phải hằng số cố định.

Nếu trong một khoảng hệ thống luôn nhận ở tốc độ `λ` và xử lý ở `μ`, với `λ > μ`, backlog tăng xấp xỉ:

\[
\Delta B \approx (\lambda-\mu)\,\Delta t,
\]

**chỉ khi** đơn vị, tốc độ và giả định nguồn/worker giữ tương đối ổn định. Ví dụ, 12.000 vào và 9.000 ra mỗi giây tạo thêm khoảng 3.000 record/giây; sau 60 giây là khoảng 180.000 record chờ nếu không có giới hạn hoặc phương án điều tiết khác.

Không thể kết luận từ đó rằng đúng 180.000 Java object được giữ trong heap: có thể dữ liệu nằm ở broker, network buffer, disk, hoặc bản ghi được gom/lọc ở một công đoạn. Tuy nhiên, *phần việc chưa giải quyết* không tự biến mất.

### Tăng số worker có phải là lời giải?

Tăng worker chỉ hiệu quả nếu bottleneck thật sự có thể song song hóa. Nếu DB chỉ chịu được 9.000 write/giây, tăng từ 8 lên 80 task có thể chỉ làm tăng contention, số kết nối chờ và retry. Một partition có *hot key* hoặc một lock toàn cục cũng có thể khiến thêm worker không tăng `μ`.

Cần đo riêng từng stage: tốc độ nhận, tốc độ **đã commit**, CPU, kết nối DB, thời gian chờ, queue depth và retry. Không dùng `tasksSubmittedPerSecond` làm năng lực thực: “đã giao task cho executor” chưa có nghĩa “đã xử lý xong”.

### Một burst ngắn khác tải quá mức kéo dài

Hàng đợi có ích khi tải tăng đột biến nhưng nhanh chóng giảm lại. Ví dụ 20.000 record/giây trong 2 giây, sau đó 1.000 record/giây, có thể xử lý bằng một buffer hữu hạn nếu downstream đủ năng lực bắt kịp. Với `λ > μ` kéo dài vô hạn, **không bộ đệm hữu hạn nào đủ**; cuối cùng phải chặn nguồn, giảm tải, tăng năng lực thực, hoặc từ chối/mất dữ liệu theo chính sách.

## 3. Bốn chiến lược và điều gì thực sự được bảo toàn

| Chiến lược | Cách phản ứng khi đầy | Lợi ích | Chi phí/rủi ro | Loại dữ liệu phù hợp |
| --- | --- | --- | --- | --- |
| **Chờ (wait/backpressure)** | Producer dừng/đợi tới khi còn chỗ | Không tự ý bỏ input; kiểm soát số task đang giữ | Độ trễ producer tăng; timeout hoặc lan tắc nghẽn upstream | Payment/audit cần xử lý đủ, nguồn hỗ trợ pause/replay |
| **Loại bỏ (drop/shedding)** | Từ chối/bỏ theo chính sách | Bảo vệ RAM, giảm latency cho phần được giữ | Mất thông tin; có thể thiên lệch mẫu và sai số liệu | Log debug, telemetry được phép sampling, request ưu tiên thấp |
| **Gộp (coalesce)** | Thay nhiều update bằng một đại diện theo key | Giảm số record chờ; có thể giữ “trạng thái mới nhất” | Có thể mất trung gian, đảo nghĩa cập nhật, sai order/version | Snapshot giá trị hiện tại, một số accumulator có phép merge hợp lệ |
| **Lưu tạm (buffer/spill)** | Đưa dữ liệu sang một vùng chờ khác | Hấp thụ burst, tách tốc độ producer–consumer | Tốn RAM/đĩa/network; backlog, cleanup, crash recovery phức tạp | Batch spill, queue bền vững, event log cần phát lại |

**Mỗi chiến lược cần một hợp đồng cụ thể.** “Drop” có thể là bỏ bản mới, bỏ bản cũ, ưu tiên theo độ quan trọng hoặc lấy mẫu. “Gộp” có thể là giữ cập nhật mới nhất, cộng delta, lấy min/max hoặc tổng hợp theo cửa sổ; các phép ấy **không tương đương**. “Lưu tạm” trên RAM không hề mang cùng bảo đảm phục hồi như hàng đợi có replication và acknowledged write bền vững.

### Sơ đồ chọn chính sách

```mermaid
flowchart TD
    A["Downstream chậm / queue gần giới hạn"] --> B{"Dữ liệu có được phép mất không?"}
    B -->|Không| C{"Source có thể pause/replay?"}
    C -->|Có| D["Chờ + bounded backlog + checkpoint"]
    C -->|Không| E["Durable queue/spill có quota + cảnh báo"]
    B -->|Có điều kiện| F{"Các update có thể thay thế/gộp an toàn?"}
    F -->|Có| G["Coalesce theo key/version/window"]
    F -->|Không| H["Drop theo policy/priority/sampling"]
    D --> I["Đo latency và xử lý timeout"]
    E --> J["Đo disk/quota/recovery"]
    G --> K["Đối chiếu original và suppressed update"]
    H --> L["Ghi drop reason và lượng thông tin mất"]
```

Nếu vừa **không được mất dữ liệu**, vừa **không thể pause producer**, vừa **không có nơi lưu bền đủ dung lượng**, thì các ràng buộc đang mâu thuẫn. Hệ thống phải **báo quá tải hoặc từ chối tại một ranh giới rõ ràng**, không tự hứa đã nhận an toàn rồi lặng lẽ bỏ.

## 4. Chờ: backpressure bảo vệ tính đầy đủ nhưng chuyển chi phí sang độ trễ

Backpressure làm cho bên tạo công việc nhận được tín hiệu rằng downstream chưa sẵn sàng. Tín hiệu có thể là:

- `BlockingQueue.put` chờ tới khi còn chỗ.
- `offer(item, timeout, unit)` đợi có giới hạn rồi trả `false` khi quá hạn.
- `Semaphore` giới hạn số request in-flight.
- `pause`/`resume` partition của broker, điều khiển demand trong reactive streams.
- Giới hạn số chunk batch được nạp trước khi chunk cũ đã commit.

Với một queue có dung lượng `C`, áp lực ngược giúp giới hạn **số phần tử trong queue**, nhưng không tự giới hạn tổng số task ở thread pool, request đang chờ socket hoặc kết quả đã hoàn tất nhưng chưa ghi sink. Cần tính **toàn bộ phần việc outstanding** theo kiến trúc.

### Java 17 với queue có giới hạn

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

BlockingQueue<Event> queue = new ArrayBlockingQueue<>(200);

// Đợi tối đa 100 ms để nhận một vị trí.
boolean accepted = queue.offer(event, 100, TimeUnit.MILLISECONDS);

if (!accepted) {
    // Không đồng nghĩa "đã xử lý" hoặc "đã drop hợp lệ".
    // Từ chối upstream / retry / đưa sang durable spill.
    recordOverload(event);
}
```

Đây là **snippet theo ngữ cảnh**: `Event`, `event` và `recordOverload` do ứng dụng định nghĩa. Nếu `offer` trả `false`, ứng dụng phải trả lời cho upstream rằng event **chưa được nhận vào phạm vi cam kết**, hoặc chuyển nó thành một quyết định có dấu vết theo chính sách. Không được trả mã thành công rồi vứt bản ghi.

### `put` có thể chờ vô hạn: cần lifecycle

Một producer gọi `queue.put(event)` có thể bị chặn lâu khi consumer chết. Trong Java 17, `put` hỗ trợ interruption, nhưng hệ thống phải quản lý:

1. Chính sách timeout/deadline và cancellation.
2. Không giữ lock lớn khi chờ queue, tránh tạo deadlock giữa producer và consumer.
3. Không dùng số thread producer không giới hạn chỉ để “chờ”.
4. Dừng nhận mới khi shutdown; drain/ack các bản đã nhận.
5. Nếu broker có khả năng replay, không commit offset qua bản ghi chưa xử lý hoặc chưa được lưu bền.

**Backpressure không có nghĩa throughput tăng**. Nó chủ yếu giảm tốc độ tạo công việc cho phù hợp `μ`, đổi lại độ trễ gửi và số lượng request bị từ chối ở ranh giới upstream có thể tăng.

## 5. Loại bỏ: chọn bản nào bị bỏ và phải ghi dấu vết gì?

Loại bỏ dữ liệu chỉ nên dùng khi **ngữ nghĩa cho phép** và người vận hành biết điều gì đã mất. Các chính sách khác nhau:

| Chính sách | Quy tắc | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| **Drop newest** | Khi đầy, từ chối bản vừa đến | Giữ các bản đã xếp hàng, dễ bảo toàn thứ tự nguồn | Dữ liệu mới có thể quan trọng hơn dữ liệu cũ |
| **Drop oldest** | Bỏ bản cũ nhất để lấy bản mới | Tốt cho màn hình chỉ cần trạng thái tương đối mới | Mất lịch sử/sự kiện đã chờ, có thể phá offset order |
| **Priority shedding** | Bỏ công việc ưu tiên thấp | Bảo vệ nghiệp vụ quan trọng | Nguy cơ starvation, khó chọn priority công bằng |
| **Sampling** | Chỉ giữ một phần theo tỷ lệ/thuật toán | Giảm khối lượng phân tích/telemetry | Có sai số, thiên lệch, cần mô tả mẫu số |
| **Drop expired** | Bỏ bản đã quá deadline hữu ích | Giảm xử lý công việc không còn giá trị | Deadline phải là hợp đồng, không áp tùy tiện với tiền |
| **Dead-letter/quarantine** | Chuyển bản lỗi/không xử lý được sang nơi khác | Có thể giữ bằng chứng | Đây là **chuyển tuyến**, không phải bỏ mất; phải đợi xác nhận nơi lưu |

Không gọi một event bị drop là `SUCCESS` chỉ để các bộ đếm khớp. Có thể ghi `REJECTED_OVERLOAD` hoặc `DROPPED_BY_POLICY`, cùng reason, source position, policy version, thời điểm và số đếm.

### Không bỏ sự kiện giao dịch như một bản đo hiển thị

Nếu một hệ thống thanh toán nhận ba lệnh `+100`, `-40` và `+10`, bỏ bản `-40` để giảm tải sẽ làm sai số dư. Chọn drop oldest có thể đặc biệt nguy hiểm khi mỗi event phụ thuộc event trước đó.

Với telemetry, cũng phải phân biệt:

- **Sample đo lường thời điểm**: có thể lấy mẫu theo policy, với sai số/độ phủ được công bố.
- **Tổng số lượng sự cố**: drop message làm số sự cố có thể bị thiếu.
- **Dấu vết audit pháp lý**: không được tự drop nếu yêu cầu bảo toàn đầy đủ.

Một hệ thống có thể giảm **độ chi tiết** nhưng vẫn bảo toàn **thông tin tổng hợp** nếu phép gộp được thiết kế đúng. Đây là trường hợp của coalescing/aggregation, **không phải** ngẫu nhiên bỏ bớt record.

### Khi nào được ack một record đã drop?

Trong pipeline nguồn phát lại được, nếu drop là một **quyết định terminal đã được phép** và những bằng chứng/metric/quarantine bắt buộc đã ghi bền, record có thể đủ điều kiện tiến checkpoint. Nếu policy yêu cầu không mất dữ liệu, không được ack qua bản chưa xử lý chỉ vì queue đầy.

Nếu đã commit offset trước khi quyết định/drop được ghi bền, crash có thể khiến event biến mất khỏi cả sink và audit. Ngữ nghĩa source–state–sink phải được thiết kế chứ không thể sửa bằng một counter RAM.

## 6. Gộp: “ít record hơn” không chắc “cùng kết quả”

Coalescing thay nhiều cập nhật bằng một bản đại diện. Nhưng **cần xác định gộp loại gì**, không suy từ việc các record có cùng `key`.

### 6.1. Giữ trạng thái cuối (*latest-state wins*)

Ví dụ thiết bị phát snapshot hiện tại:

```text
device-7 / revision 10 / temperature=23
device-7 / revision 11 / temperature=24
device-7 / revision 12 / temperature=22
```

Nếu consumer chỉ cần **nhiệt độ hiện tại ở revision mới nhất**, có thể thay cả ba bằng `revision 12, temperature 22`. Tuy nhiên, không được dùng **thứ tự hoàn thành task** hoặc “message đến sau” làm winner khi hệ thống có out-of-order/replay. Dùng revision đáng tin cậy, source sequence hoặc `eventTime` cộng tie-break theo hợp đồng.

Kết quả latest-state **không bảo toàn** lịch sử biến động. Vì vậy không được dùng nó cho câu hỏi “nhiệt độ trung bình 10 phút”, “đã vượt ngưỡng 25 độ bao lâu” hoặc “bao nhiêu lần thiết bị bật/tắt” trừ khi giữ thêm thông tin cần thiết.

### 6.2. Cộng dồn các delta có điều kiện

Nếu nhiều bản ghi là đóng góp cộng độc lập và cần **tổng cuối**, một accumulator `(sum,count)` có thể gộp:

```text
HCM / window [10:00,10:05):
  +100
  +50
  -20 (correction hợp lệ)
  → sum=130, count/delta semantics cần được xác định
```

Lưu ý:

- Cần cùng đơn vị tiền, quy tắc currency và scale.
- Cần dedup theo event ID để retry không tạo thêm delta.
- Phải biết correction là **delta** hay **giá trị thay thế**. Không cộng `newValue=120` như delta `+120` nếu trước đó đã ghi 100.
- Nếu consumer cần chi tiết từng giao dịch hoặc audit, chỉ lưu tổng là không đủ.
- Với `double`, thứ tự cộng có thể thay đổi sai số làm tròn; tiền nên dùng `BigDecimal` với policy nhất quán.

### 6.3. Min/max/last khác nhau

| Phép gộp | Giữ lại thông tin gì? | Mất gì hoặc cần điều kiện nào? |
| --- | --- | --- |
| Latest by revision | Snapshot cuối | Mất trung gian, cần version/tie-break tin cậy |
| Sum of deltas | Tổng đóng góp | Cần dedup, currency, khả năng correction |
| Count | Số sự kiện hợp lệ | Cần xác định “mỗi event đóng góp một lần” |
| Min/max | Biên nhỏ nhất/lớn nhất | Mất thời điểm/chuỗi biến động nếu không giữ metadata |
| Average | `(sum,count)` | Không thể chỉ lấy trung bình các average con khác trọng số |
| Set union | Tập giá trị duy nhất | Cần identity, retention và xử lý kích thước tập |
| Last arrival | Bản đến sau cùng | Không ổn định dưới retry/reorder, chỉ dùng nếu chính policy chấp nhận |

**Đừng gọi coalesce là lossless chỉ vì số tổng đúng.** Một phép gộp có thể bảo toàn một truy vấn (ví dụ sum) nhưng không bảo toàn toàn bộ khả năng truy vết dữ liệu gốc.

### Gộp theo key, window và phiên bản

Nếu pipeline tổng hợp theo `(tenantId, region, windowStart)`, không thể chỉ gộp theo `region`. Hai tenant hoặc hai cửa sổ khác nhau phải có state riêng. Với event-time window, một sự kiện muộn có thể đến sau khi cửa sổ đã phát; cần allowed lateness, upsert/retraction và TTL phù hợp.

Nếu cần xử lý các revision mâu thuẫn, phải phân giải trước khi cộng hoặc lưu đóng góp cũ để trừ. Một `Map.merge` chỉ cộng tiền không thể tự quyết định phiên bản nào hợp lệ.

## 7. Lưu tạm: chuyển chi phí chờ sang bộ nhớ, đĩa hoặc dịch vụ hàng đợi

Một bộ đệm hữu hạn giúp hấp thụ burst. Nhưng luôn phải trả lời:

1. **Đặt ở đâu?** Heap, local disk, shared disk, durable broker hay state store?
2. **Dung lượng giới hạn thế nào?** Theo số record, byte, số file, quota/người dùng/tenant?
3. **Bao lâu được giữ?** Deadline, TTL, window retention, chính sách pháp lý?
4. **Khi đầy thì sao?** Quay lại wait, trả lỗi, shed theo policy, hay gửi sang tầng dự phòng?
5. **Khôi phục sau crash bằng cách nào?** Bản tạm đã được fsync/replicate/checkpoint chưa?
6. **Thứ tự phát lại ra sao?** Giữ FIFO theo partition/sequence, không để bản mới vượt backlog cũ?
7. **Ai sở hữu dữ liệu tạm?** Một run, một attempt hay hệ thống chia sẻ?
8. **Khi nào được xóa?** Chỉ sau khi tác động đầu ra đã commit và tiến độ được xác nhận.

### 7.1. RAM buffer

`ArrayDeque`, `ArrayBlockingQueue` hoặc collector tạm đơn giản và nhanh nhưng mất khi process chết. Heap buffer cần giới hạn rõ và tính cả payload lớn, overhead object, các task in-flight, callback response, deserialization và GC.

**Một queue có capacity 1.000 chỉ chặn số slot**, không chứng minh RAM tối đa bằng 1.000 × kích thước trung bình của event nếu event có payload lên tới nhiều MB hoặc còn nhiều copy ở stage khác.

### 7.2. Local disk spill

Khi RAM giới hạn, stage có thể ghi *spill file* ra đĩa. Hữu ích cho external sort, hash join, batch shuffle, hoặc tạm giữ dữ liệu khi sink chậm. Đổi lại:

- Tăng I/O, serialize/deserialize và độ trễ.
- Có thể hết dung lượng đĩa/inode hoặc mở quá nhiều file.
- Cần tên file riêng theo run/attempt; không cho hai job ghi đè.
- Cần checksum/record framing, xử lý file ghi dang dở.
- Cần cleanup sau success/failure/cancel; sau crash cần orphan reaper hoặc cơ chế phục hồi.
- Phải bảo vệ dữ liệu nhạy cảm trong scratch.

**File tạm local không mặc nhiên là hàng đợi bền vững.** Một file vừa được `BufferedWriter.close()` chưa đồng nghĩa đã có chính sách phục hồi, atomic commit, replication hay bảo đảm survive mọi loại crash. Nếu nguồn không thể replay và không được mất dữ liệu, cần storage/transaction protocol thích hợp trước khi ack upstream.

### 7.3. Durable queue / log

Một broker với retention, replication và consumer offset có thể tách producer/consumer tốt hơn và hỗ trợ replay. Tuy nhiên, nó chỉ dời backlog sang nơi khác, không làm downstream tăng throughput. Cần quản lý lag, disk quota, retention, message age, dead-letter và trường hợp checkpoint trỏ tới offset đã hết hạn.

**Backpressure end-to-end không kết thúc ở một queue.** Khi broker đầy hoặc retention sắp mất bản ghi chưa đọc, hệ thống vẫn phải có hành vi rõ ràng ở phía producer và người vận hành.

## 8. Ví dụ Java 17: cùng một burst, bốn kết quả khác nhau

Ví dụ sau mô phỏng một nguồn phát **bảy snapshot trạng thái** của các thiết bị, có sequence theo thứ tự đến:

```text
sequence   key       state
0          device-A  ON
1          device-B  LOW
2          device-A  OFF
3          device-B  HOT
4          device-C  READY
5          device-A  STANDBY
6          device-D  DOWN
```

Bộ đệm RAM có `capacity=2`; giả định giai đoạn nhận burst **không có consumer đồng thời**. Mô phỏng bốn chính sách:

- **WAIT:** khi đầy, producer phải để consumer giải phóng một vị trí trước khi nhận bản tiếp theo. Để tái lập không phụ thuộc thread scheduling, code **mô phỏng** việc chờ bằng cách xử lý một phần tử từ queue ngay lúc đầy; nó không đo thời gian block thực.
- **DROP_NEWEST:** giữ hai bản đầu; bản tới khi đầy bị loại.
- **COALESCE_LATEST:** giữ nhiều nhất hai **khóa thiết bị**, thay bản cũ bằng snapshot revision/sequence mới hơn của cùng khóa. Khóa mới bị loại nếu đã đầy. Output chỉ có trạng thái mới nhất **trong số bản đã giữ** và không bảo toàn thứ tự mọi update.
- **SPILL_TO_DISK:** giữ hai bản đầu trong RAM, ghi các bản còn lại vào file tạm, rồi đọc lại khi có thể. Trong **mô phỏng nhận hết burst trước khi drain**, các bản trên disk nằm sau hai bản trong RAM theo thứ tự nguồn.

Chương trình tự kiểm chứng các bất biến số lượng và state. Lưu thành `LoadRegulationTradeoffsDemo.java`; dùng Java 17+:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class LoadRegulationTradeoffsDemo {
    record Event(long sequence, String key, String state) {
        Event {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(state, "state");
            if (sequence < 0 ||
                    !key.matches("[A-Za-z0-9_-]{1,30}") ||
                    !state.matches("[A-Za-z0-9_-]{1,30}")) {
                throw new IllegalArgumentException("Bad event");
            }
        }
    }

    record Outcome(
        String policy,
        List<Event> emitted,
        int dropped,
        int superseded,
        int waitSignals,
        int spilled
    ) {
        Outcome {
            emitted = List.copyOf(emitted);
        }

        int accounted() {
            return emitted.size() + dropped + superseded;
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static Outcome waitWithBackpressure(
        List<Event> input, int capacity
    ) {
        ArrayDeque<Event> queue = new ArrayDeque<>();
        List<Event> emitted = new ArrayList<>();
        int waits = 0;

        for (Event event : input) {
            if (queue.size() == capacity) {
                // Giả lập consumer lấy 1 bản để giải phóng slot:
                // producer phải CHỜ trong hệ thống thật.
                emitted.add(queue.removeFirst());
                waits++;
            }
            queue.addLast(event);
        }
        while (!queue.isEmpty()) {
            emitted.add(queue.removeFirst());
        }
        return new Outcome(
            "WAIT", emitted, 0, 0, waits, 0);
    }

    static Outcome dropNewest(
        List<Event> input, int capacity
    ) {
        ArrayDeque<Event> queue = new ArrayDeque<>();
        int dropped = 0;
        for (Event event : input) {
            if (queue.size() >= capacity) {
                dropped++;
            } else {
                queue.addLast(event);
            }
        }
        return new Outcome(
            "DROP_NEWEST", new ArrayList<>(queue),
            dropped, 0, 0, 0);
    }

    static Outcome coalesceLatest(
        List<Event> input, int capacity
    ) {
        // LinkedHashMap giữ thứ tự các KEY xuất hiện đầu,
        // KHÔNG có nghĩa giữ thứ tự mọi update nguồn.
        Map<String, Event> latest = new LinkedHashMap<>();
        int dropped = 0;
        int superseded = 0;

        for (Event event : input) {
            Event previous = latest.get(event.key());

            if (previous != null) {
                if (event.sequence() > previous.sequence()) {
                    latest.put(event.key(), event);
                    superseded++;
                } else {
                    dropped++; // Bản cũ, không thay bản mới.
                }
            } else if (latest.size() < capacity) {
                latest.put(event.key(), event);
            } else {
                dropped++; // Key mới không còn slot.
            }
        }

        return new Outcome(
            "COALESCE_LATEST", new ArrayList<>(latest.values()),
            dropped, superseded, 0, 0);
    }

    static String serialize(Event event) {
        // Key/state được validate không chứa tab hoặc newline.
        return event.sequence() + "\t"
            + event.key() + "\t" + event.state();
    }

    static Event parseSpillLine(String line) throws IOException {
        String[] fields = line.split("\\t", -1);
        if (fields.length != 3) {
            throw new IOException("Corrupt spill record");
        }

        try {
            return new Event(
                Long.parseLong(fields[0]),
                fields[1],
                fields[2]
            );
        } catch (RuntimeException invalid) {
            throw new IOException("Invalid spill record", invalid);
        }
    }

    static Outcome spillToDisk(
        List<Event> input, int capacity
    ) throws IOException {
        ArrayDeque<Event> memory = new ArrayDeque<>();
        List<Event> emitted = new ArrayList<>();
        int spilled = 0;

        // Tài nguyên thuộc về đúng lần gọi này.
        Path spill = Files.createTempFile(
            "load-regulation-", ".tsv");

        try {
            // Không drain trong lúc nhận burst:
            // các bản vượt capacity đều đi ra đĩa.
            try (BufferedWriter writer = Files.newBufferedWriter(
                    spill, StandardCharsets.UTF_8)) {
                for (Event event : input) {
                    if (memory.size() < capacity) {
                        memory.addLast(event);
                    } else {
                        writer.write(serialize(event));
                        writer.newLine();
                        spilled++;
                    }
                }
            }

            while (!memory.isEmpty()) {
                emitted.add(memory.removeFirst());
            }

            try (BufferedReader reader = Files.newBufferedReader(
                    spill, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    emitted.add(parseSpillLine(line));
                }
            }

            return new Outcome(
                "SPILL_TO_DISK", emitted, 0, 0, 0, spilled);
        } finally {
            // Demo: cleanup tệp tạm đã được close.
            // Production cần quota, durable commit/recovery
            // và chính sách khi cleanup cũng thất bại.
            Files.deleteIfExists(spill);
        }
    }

    static void print(Outcome outcome) {
        System.out.println(
            outcome.policy() + ": emitted="
            + outcome.emitted().size()
            + ", dropped=" + outcome.dropped()
            + ", superseded=" + outcome.superseded()
            + ", waits=" + outcome.waitSignals()
            + ", spilled=" + outcome.spilled());
    }

    public static void main(String[] args) throws IOException {
        List<Event> input = List.of(
            new Event(0, "device-A", "ON"),
            new Event(1, "device-B", "LOW"),
            new Event(2, "device-A", "OFF"),
            new Event(3, "device-B", "HOT"),
            new Event(4, "device-C", "READY"),
            new Event(5, "device-A", "STANDBY"),
            new Event(6, "device-D", "DOWN")
        );
        int capacity = 2;

        Outcome wait = waitWithBackpressure(input, capacity);
        Outcome drop = dropNewest(input, capacity);
        Outcome latest = coalesceLatest(input, capacity);
        Outcome spill = spillToDisk(input, capacity);

        check(wait.emitted().equals(input),
            "WAIT must preserve all records and FIFO");
        check(wait.waitSignals() == 5,
            "Expected five simulated waits");

        check(drop.emitted().equals(input.subList(0, 2))
                && drop.dropped() == 5,
            "Drop-newest policy mismatch");

        check(latest.emitted().size() == 2
                && latest.superseded() == 3
                && latest.dropped() == 2,
            "Coalescing accounting mismatch");

        Map<String, Event> latestByKey = new LinkedHashMap<>();
        for (Event event : latest.emitted()) {
            latestByKey.put(event.key(), event);
        }
        check(latestByKey.get("device-A").state()
                .equals("STANDBY"),
            "Wrong latest state for device-A");
        check(latestByKey.get("device-B").state()
                .equals("HOT"),
            "Wrong latest state for device-B");

        check(spill.emitted().equals(input)
                && spill.spilled() == 5,
            "Spill must preserve FIFO in this finite demo");

        for (Outcome outcome :
                List.of(wait, drop, latest, spill)) {
            check(outcome.accounted() == input.size(),
                "Input reconciliation failed: " + outcome.policy());
            print(outcome);
        }

        System.out.println("Reconciliation: PASS");
    }
}
```

Kết quả dự kiến:

```text
WAIT: emitted=7, dropped=0, superseded=0, waits=5, spilled=0
DROP_NEWEST: emitted=2, dropped=5, superseded=0, waits=0, spilled=0
COALESCE_LATEST: emitted=2, dropped=2, superseded=3, waits=0, spilled=0
SPILL_TO_DISK: emitted=7, dropped=0, superseded=0, waits=0, spilled=5
Reconciliation: PASS
```

### 8.1. Ý nghĩa của phép đối soát

Với chính sách mô phỏng, mỗi input có một kết cục: được phát, bị bỏ, hoặc được thay thế bởi phiên bản mới theo cùng khóa. Vì vậy:

\[
N_{\mathrm{input}}
=N_{\mathrm{emitted}}
+N_{\mathrm{dropped}}
+N_{\mathrm{superseded}}.
\]

`spilled` **không phải loại trừ thứ tư**: đó là số sự kiện **đã đi qua đĩa**, rồi cuối cùng được phát. Nếu cộng `spilled` vào phương trình trên, ta sẽ đếm cùng một record hai lần. Tương tự, `waitSignals` là số lần producer phải nhường chỗ trong mô phỏng, không phải số record bị mất.

Ví dụ gộp có bảy input nhưng chỉ xuất hai trạng thái đại diện, ba trạng thái cũ được thay thế, hai key mới bị loại do hết chỗ. Do đó **coalescing trong ví dụ cũng có drop**, không thể công bố “đã giữ toàn bộ trạng thái mới nhất của mọi thiết bị”. Muốn giữ bản mới nhất cho mọi key, cần đủ bộ nhớ cho số khóa hoặc một kho trạng thái/spill có quota và backpressure tương ứng.

### 8.2. Vì sao ví dụ dùng mô phỏng tuần tự?

Mục tiêu là so sánh **ngữ nghĩa chính sách** với cùng một burst, không đo scheduler hoặc tốc độ đĩa thật. Nếu dùng `Thread.sleep` và hàng đợi nhiều thread, thứ tự và số lần đầy có thể thay đổi qua mỗi lần chạy, khiến khó kiểm chứng phép đối soát cơ bản.

Trong WAIT, khi đầy, hàm lấy một record ra trước để nhường slot; đây là **thao tác đại diện cho consumer đã hoàn tất**, không phải một lời gọi `BlockingQueue.put` thực sự phải đợi. Production sẽ cần một producer–consumer có giới hạn, timeout, shutdown và xác nhận sink. Đừng dùng kết quả của demo này làm benchmark latency hoặc bằng chứng exactly-once.

### 8.3. Điều gì chưa được bảo đảm?

- `DROP_NEWEST` và `COALESCE_LATEST` chỉ hợp lệ với workload **snapshot thiết bị** nếu contract chấp nhận bỏ/thay thế. Không dùng chúng để bỏ sự kiện thanh toán hoặc log audit.
- `sequence` trong demo là thứ tự input ổn định, không phải timestamp được nguồn chứng thực. Nếu dữ liệu đến lệch thứ tự hoặc có nhiều partition, cần revision/sequence trong đúng namespace.
- File spill ở đĩa local là **tạm thời và được xóa trước khi hàm trả về**; không có fsync, durable queue, recovery khi process chết hay source checkpoint.
- Toàn bộ `input` và `emitted` vẫn nằm trong `List` để so sánh, nên **tổng bộ nhớ của ví dụ là O(N)**. Chỉ **vùng memory queue của SPILL** có giới hạn capacity=2.
- Quá trình thực chạy song song có thể để event mới vào memory sau khi event cũ đã spill. Nếu không có giao thức phát FIFO, bản mới có thể **vượt bản cũ còn nằm trên đĩa**.
- `Files.deleteIfExists` trong `finally` cố xóa file nhưng nếu xóa lỗi, exception từ cleanup có thể che lỗi xử lý trước đó. Với hệ thống thật, cần giữ lỗi chính, ghi nhận cleanup failure và có orphan-reaper an toàn.

## 9. Phối hợp các chiến lược: một hệ thống thường không chọn chỉ một

Một chính sách thực dụng có thể xếp theo tầng:

```mermaid
flowchart TD
    S["Source event"] --> V["Validate / dedup theo contract"]
    V --> Q{"RAM queue còn quota?"}
    Q -->|Có| R["Bounded memory queue"]
    Q -->|Không| C{"Có thể gộp an toàn theo key/window?"}
    C -->|Có| M["Coalesce / partial aggregate"]
    C -->|Không| D{"Có durable spill còn quota?"}
    D -->|Có| P["Spill / durable queue"]
    D -->|Không| B{"Source pause/retry được?"}
    B -->|Có| W["Backpressure + timeout"]
    B -->|Không| X["Từ chối ở admission boundary / theo loss policy"]
    R --> K["Consumer → commit sink"]
    M --> K
    P --> K
    W --> Q
    K --> A["Checkpoint source khi đủ điều kiện"]
```

Sơ đồ mô tả khả năng quyết định, **không** bắt buộc mọi pipeline phải theo thứ tự đó. Ví dụ, nhiều hệ thống chọn backpressure trước khi đụng disk; hệ thống logging có thể drop dữ liệu debug từ sớm, trong khi payment không chấp nhận mất bản ghi.

Điều quan trọng là mỗi trạng thái quá tải có **hành vi hữu hạn, quan sát được và không âm thầm phá hợp đồng**.

### Khi nào tạm dừng nguồn là phương án tốt nhất?

Nếu broker giữ bản ghi bền vững trong retention và consumer có thể pause partition, ta có thể ngừng fetch khi downstream queue đầy. Source backlog tăng tại broker nhưng consumer không phải giữ tất cả trong heap. Tuy nhiên, cần đảm bảo heartbeat/rebalance của consumer theo giao thức nguồn; pause không đồng nghĩa tắt mọi hoạt động và không được commit offset của record chưa xử lý.

Nếu source là HTTP request đồng bộ, không thể “pause vô hạn”: cần trả response quá tải có quy tắc retry/backoff rõ, và chỉ coi request đã nhận khi dữ liệu thực sự được lưu theo cam kết.

## 10. Quyết định theo loại dữ liệu và yêu cầu nghiệp vụ

| Nguồn dữ liệu | Mục tiêu chính | Chiến lược thường cân nhắc | Không nên làm |
| --- | --- | --- | --- |
| Thanh toán, chuyển tiền | Không mất, không nhân, truy vết được | Admission control, bounded queue, durable log, idempotent sink | Drop hoặc “latest wins” các lệnh tiền |
| Đơn hàng/correction | Có version, có khả năng replay/sửa | Durable queue, dedup, resolver revision, backpressure | Gộp bằng arrival order và xóa bản cũ trước khi có delta |
| Trạng thái kết nối thiết bị | Chỉ cần trạng thái mới nhất cho UI | Coalesce theo device/version, giới hạn key, snapshot | Dùng snapshot gộp làm lịch sử chi tiết |
| Nhiệt độ đo mỗi giây | Trạng thái hiện tại hoặc phân tích thống kê | Latest cho UI; window sum/count/min/max cho báo cáo | Bỏ mẫu rồi gọi trung bình chính xác nếu không có phương pháp |
| Debug logs | Quan sát với budget giới hạn | Sampling, drop theo mức ưu tiên, tách audit logs | Gộp log bảo mật với debug và bỏ hết khi queue đầy |
| Metrics monitoring | Tổng/đếm hoặc thống kê khoảng thời gian | Aggregate theo cửa sổ, downsampling có metadata | Coalesce bằng last-value cho counter tích lũy mà không giữ delta |
| ETL batch dữ liệu lớn | Đầu ra đầy đủ, có thể retry | Spill external sort/hash partition, bounded parallelism | Đánh rơi dòng để tránh OOM mà vẫn báo batch complete |
| Video/live preview | Ưu tiên khung mới, deadline nghiêm ngặt | Drop frame cũ theo chính sách, bounded queue | Cố phát mọi frame rất cũ làm trễ màn hình mãi |
| Audit trail | Đầy đủ, chính xác, retention rõ | Durable log, backpressure, fail-closed/admission rejection | Drop ngầm hoặc sampling không được cho phép |

Một tổ chức có thể có nhiều mức SLA: kênh cập nhật UI chấp nhận mất trạng thái trung gian, nhưng luồng kế toán phải lưu toàn bộ bản ghi. Tách **đường dữ liệu có ràng buộc khác nhau** thường hiệu quả hơn ép tất cả dùng một queue và một drop policy.

## 11. Điều tiết tải có trạng thái: batch, window và correction

### 11.1. Batch hữu hạn

Batch có thể chia chunk, dùng một số worker cố định và áp giới hạn số chunk chờ. Nếu RAM không đủ cho sort/join, có thể spill kết quả tạm theo run rồi merge. Vì input hữu hạn, batch có thể:

1. Xác định manifest và input snapshot.
2. Đọc một chunk có size giới hạn.
3. Chuẩn hóa, lọc, join và aggregate theo contract.
4. Ghi spill/staging nếu cần.
5. Đối chiếu số bản ghi và amount.
6. Commit output final khi toàn batch hợp lệ.
7. Cleanup scratch chỉ sau khi dữ liệu cần giữ đã an toàn.

Chính sách **drop newest** thường không phù hợp ETL cần đầy đủ. Nếu memory không đủ và spill cũng đầy, job phải **fail có thông báo, giữ khả năng retry** thay vì im lặng bỏ chunk rồi xuất file trông như hoàn tất.

### 11.2. Streaming không giới hạn

Với stream vô hạn, tốc độ dài hạn `λ` không thể vượt `μ` mãi mà không có một cơ chế giảm lượng công việc. Điều tiết nên đặt tại các ranh giới:

- Consumer/broker fetch và partition pause.
- Queue giữa normalize và join/enrichment.
- Connection pool của lookup ngoài.
- Số key-window active và TTL/allowed lateness.
- Sink commit concurrency.
- Checkpoint/changelog/state store.

Một stage bị backpressure có thể khiến event đến downstream muộn, watermark tiến chậm và các window cần giữ state lâu hơn. **Backpressure trong processing time không được tự đổi event time** của record. Nếu window dựa trên `Instant` của sự kiện, nó vẫn thuộc cửa sổ cũ dù được xử lý trễ.

### 11.3. Window aggregation là một cách giảm dữ liệu khi đúng hợp đồng

Giả sử 10.000 bản đo mỗi giây chỉ cần hiển thị **trung bình nhiệt độ mỗi 5 phút**. Có thể lưu accumulator `(sum,count)` theo `(deviceId, windowStart)` và phát một kết quả khi cửa sổ đủ điều kiện. Khi ấy số update đầu vào lớn nhưng số kết quả thấp.

Tuy nhiên:

- Kết quả là **tổng hợp**, không còn raw sensor history.
- Cần dữ liệu đã được khử trùng lặp theo policy.
- Một cửa sổ có thể nhận late event và phải cập nhật/upsert.
- Window state theo `(key,window)` có thể tăng lớn nếu cardinality cao hoặc watermark bị kẹt.
- Khi muốn so sánh cực trị, phải giữ min/max; khi muốn percentiles có thể phải giữ cấu trúc khác hoặc dùng phương pháp xấp xỉ có công bố sai số.

### 11.4. Coalesce “latest” và event-time window là hai mục tiêu khác nhau

Giữ last-value cho một key có thể hợp lệ khi báo cáo **trạng thái hiện tại**, nhưng không thay cho event-time aggregation theo lịch sử. Một chuỗi snapshot `10, 100, 10` có last-value 10 nhưng max là 100 và average không phải 10. Nếu bỏ cả hai giá trị đầu, mọi phân tích vượt ngưỡng sẽ sai.

## 12. Thứ tự, checkpoint và retry không được bị đánh đổi ngầm

Có thể queue đầy nhưng dữ liệu vẫn đang được **đọc trước** (*prefetch*) từ broker. Một consumer có vị trí đọc 500 nhưng chỉ commit kết quả tới 450; 50 bản còn lại ở memory/spill. Nếu checkpoint lên 500 chỉ vì “đã đưa vào buffer”, crash có thể bỏ mất 50 bản.

**Quy tắc:** chỉ xác nhận offset/position theo **tiền tố đã có quyết định và tác động bền vững**. Buffering, scheduling, coalescing hoặc drop theo chính sách chưa đủ để ack nếu hợp đồng còn yêu cầu commit/quarantine.

### Lưu spill trước hay ack trước?

Nếu nguồn có thể replay, một lựa chọn là **không ack qua bản chưa xử lý**, để crash đọc lại. Nếu hệ thống dựa vào spool để làm điểm nhận bền vững rồi ack nguồn, spool phải có **giao thức commit và recovery** đủ tin cậy. Một `FileWriter` local chưa sync không thay thế được transaction giữa broker và sink.

### Khi retry, không được cộng số tiền hai lần

Ví dụ:

```text
eventId=pay-007, amount=100
attempt A: ghi sink thành công -> mất xác nhận
attempt B: nguồn phát lại cùng eventId
```

Nếu sink cộng `total += 100` lần nữa, doanh thu bị nhân đôi. Có thể dùng idempotency key `(tenantId,eventId,revision)` và quy tắc conflict/correction, hoặc giao thức transactional/changelog của engine tương ứng.

Coalescing không tự xử lý duplicate do retry. Một `Map<key,lastValue>` có thể che xung đột hoặc ghi đè revision mới bằng bản cũ nếu thiếu comparator tin cậy.

### Reorder sau spill

Khi một record ở đĩa đang chờ, nhưng record mới được đưa vào RAM và xử lý ngay, thứ tự đầu ra có thể đảo. Nếu nghiệp vụ yêu cầu thứ tự theo partition hoặc key:

- Có sequence/offset gắn với mỗi record.
- Thiết kế drain theo **FIFO liên tục**, không ưu tiên RAM mới hơn backlog cũ một cách tình cờ.
- Nếu phát theo completion order để tăng throughput, commit offset theo contiguous prefix.
- Dùng watermark và late-data policy khi cần **event-time ordering toàn cục**, không dùng offset độc lập của nhiều partition như một thứ tự chung.

## 13. Backpressure và fair scheduling trong xử lý phân tán

Một hệ phân tán có `P` worker và nhiều partition. Một partition có hot key nhận 70% số event có thể chặn worker trong khi những partition khác nhàn rỗi. Tăng số worker có thể không hiệu quả nếu cùng key phải xử lý tuần tự.

Các câu hỏi cần đặt ra:

1. Queue có giới hạn theo **worker**, **partition**, **tenant**, **key** hay toàn ứng dụng?
2. Một tenant có thể lấp đầy hết quota và khiến tenant khác không được xử lý không?
3. Thứ tự theo khóa có bắt buộc không, hay có thể partial aggregate rồi merge?
4. Khi rebalance, ai sở hữu bản đã buffered/spilled?
5. Retry attempt cũ có thể ghi sau khi worker mới đã nhận partition không?
6. Các worker có dùng cùng version của normalization/join reference không?

### Per-tenant quota và ưu tiên

Với multi-tenant pipeline, tổng giới hạn `maxInFlight=10.000` vẫn có thể bị một tenant chiếm hết. Có thể kết hợp per-tenant token/quota, fair queueing, ưu tiên có aging hoặc phân chia worker theo nhóm SLA.

Nhưng **priority** không phải lý do tự ý drop dữ liệu của tenant ưu tiên thấp nếu hợp đồng hứa bảo toàn. Có thể **từ chối nhận thêm ở admission boundary**, yêu cầu retry, hoặc đưa vào hàng đợi bền vững có retention phù hợp.

### Local coalesce trước shuffle

Nếu dữ liệu cho phép gộp bằng một phép kết hợp đúng, mỗi worker có thể partial aggregate theo key, giảm số dòng shuffle từ `N` về khoảng tổng số key cục bộ. Nhưng phải kiểm tra:

- Phép merge có tính kết hợp và bản identity đúng.
- Có thể cần tính giao hoán nếu thứ tự worker thay đổi.
- Mỗi event chỉ đóng góp đúng một lần.
- Không mất metadata cần phục vụ correction hoặc traceability.
- Các partition dùng cùng quy tắc key/window và policy version.

Không dùng partial aggregate để chọn “event sau cùng” chỉ bằng tốc độ hoàn thành task; winner cần sequence/version đáng tin.

## 14. Độ trễ và Little's Law: dùng đúng phạm vi và giả định

Với một hệ thống ổn định, theo điều kiện phù hợp của Little's Law:

\[
L = \lambda_{\mathrm{eff}} W,
\]

trong đó `L` là số item trung bình **trong hệ thống đo**, `λ_eff` là tốc độ hoàn tất/đến hiệu dụng ở trạng thái ổn định, và `W` là thời gian trung bình item lưu trong cùng hệ thống ấy.

Nếu chỉ đo **queue** (không gồm processing), hãy dùng `L_q = λ_eff W_q` với cùng phạm vi. Ví dụ throughput ổn định 4.000 record/s và mục tiêu trung bình chờ queue 0,25 s cho số queue item trung bình khoảng 1.000. Đây là **quan hệ trung bình khi ổn định**, không phải công thức đảm bảo p99 hay quy tắc rằng “capacity=1000 là đủ mọi burst”.

Khi λ > μ kéo dài, backlog tăng và hệ thống **không ở trạng thái cân bằng**; không thể dùng Little's Law dạng steady-state để suy ra SLA ổn định trong khi queue vẫn tăng.

### Bộ đệm tính theo byte, không chỉ record

Giả sử mỗi event sau serialize trung bình 2 KiB và cần giữ 100.000 event:

\[
\text{payloadBytes} \approx 100.000 \times 2\ \text{KiB}
\approx 195{,}3\ \text{MiB}.
\]

Đây chỉ là payload, chưa tính heap object, map nodes, queue pointers, compression, CRC, metadata, buffer và các bản sao. Với phân phối kích thước dài đuôi, dùng **peak/P95/P99 size** và giới hạn payload tối đa, không chỉ số trung bình.

Khi spill, chi phí thêm gồm số lần serialize, byte ghi/đọc, độ trễ flush, fsync/commit, checkpoint và số file. Nên đo trực tiếp `spill_bytes`, `disk_used`, `recovery_duration` và `spill_backlog_age`.

### Định nghĩa queue capacity theo ngữ cảnh

Giới hạn `C` có thể là:

- `C_record`: tối đa số record đang chờ.
- `C_byte`: tối đa tổng byte chưa giải phóng.
- `C_task`: tối đa số tác vụ in-flight.
- `C_window`: tối đa số key-window state.
- `C_time`: tối đa thời gian giữ trước deadline/TTL.

Một hệ thống vững thường cần **nhiều giới hạn**. Nếu chỉ giới hạn `C_record`, một sự kiện payload cực lớn vẫn có thể làm OOM. Nếu chỉ giới hạn RAM, disk spool có thể đầy.

## 15. Tình huống quá tải và quyết định có căn cứ

### 15.1. Payment processor bị chậm

**Yêu cầu:** không mất giao dịch, không double count, có audit đầy đủ.

Chính sách thường hợp lý: giới hạn in-flight, để nguồn/broker giữ backlog trong retention, tăng backpressure/admission rejection theo hợp đồng, dùng durable log và idempotent sink. Nếu mọi nơi lưu đều đầy, **trả lỗi không nhận** thay vì trả thành công rồi drop.

Không dùng “latest payment wins”, không sample lệnh chuyển tiền, không tự xóa event cũ.

### 15.2. Dashboard trạng thái thiết bị

**Yêu cầu:** người xem chỉ cần trạng thái hiện tại mỗi thiết bị; trễ nhỏ quan trọng hơn giữ mọi trạng thái trung gian.

Có thể coalesce theo `deviceId` và revision, giữ snapshot mới nhất; đánh dấu update bị thay thế. Nếu số thiết bị quá nhiều, cần memory/key quota và durable/reference store, không hứa coalesce luôn giữ đủ mọi thiết bị với bộ nhớ cố định.

Nếu có alert “đã từng vượt ngưỡng”, phải tính alert trước khi bỏ trạng thái trung gian, hoặc lưu dữ liệu cần để kiểm chứng.

### 15.3. ETL cuối ngày cần sorted report

**Yêu cầu:** đủ tất cả record hợp lệ, đối soát được, batch có thể chạy lại.

Có thể đọc theo chunk và spill sort, dùng bounded parallel worker, staging report và manifest output. Nếu không còn disk, fail run có thể retry, không âm thầm loại bản ghi.

### 15.4. Metrics agent đang cạn mạng

**Yêu cầu:** thu thập giá trị phục vụ vận hành trong budget cố định, loss policy đã công bố.

Có thể tăng mức aggregation/downsampling, sampling dữ liệu ít quan trọng, drop log debug theo priority, giữ metrics critical và ghi số bản bị giảm độ chi tiết. Nhưng trong sự cố, chính các metric bị mất cũng có thể quan trọng; cần báo **độ phủ quan sát** chứ không chỉ xuất một dashboard “còn đẹp”.

## 16. Lỗi, timeout và dừng có kiểm soát

Khi source nhận lệnh dừng:

1. Ngừng admission/poll công việc mới.
2. Xác định bản nào trong queue RAM, disk spill, đang chạy và đã commit.
3. Đặt deadline drain phù hợp; không block mãi trong `put` hoặc lock.
4. Hoàn tất tác động có thể hoàn tất, commit sink và checkpoint an toàn.
5. Với bản chưa hoàn tất, giữ vị trí nguồn để replay hoặc lưu chuyển giao bền vững theo hợp đồng.
6. Đóng reader/writer/connection/executor do run sở hữu, cleanup scratch đúng scope.
7. Ghi lại trạng thái `STOPPED`, `PARTIAL_DRAIN` hoặc `FAILED` có nguyên nhân; không giả vờ queue đã rỗng nếu task còn chạy.

### `BlockingQueue` và poison pill

Một pattern truyền `POISON_PILL` để báo consumer dừng có thể bị kẹt nếu queue đầy, hoặc một consumer dừng trước khi xử lý hết backlog. Nếu có nhiều consumer, một marker cũng không đương nhiên đủ. Cần hợp đồng shutdown rõ hơn: dừng producer, drain/đóng queue theo API, gửi đủ terminal markers hoặc dùng cancellation signal và đảm bảo offset/ack.

### Timeout không tự đồng nghĩa drop

Một `offer(..., 100ms)` trả false chỉ cho biết **không thêm được vào queue trước hạn**. Ứng dụng phải trả lỗi/admission rejection hoặc chuyển sang phương án thay thế đúng nghiệp vụ. Không tự gọi đây là “dữ liệu lỗi” khi thực chất là **quá tải hệ thống**.

### Khi cleanup lỗi

Nếu dọn spill file thất bại, không được che lỗi chính của job hoặc xóa nhầm checkpoint/output đã commit. Tạo scratch riêng theo `runId/attemptId`, ghi cleanup failure và có orphan-reaper kiểm soát tuổi/owner. Nếu cần giữ spool phục hồi, **không xóa file trước khi xác nhận dữ liệu đã được xử lý bền vững**.

## 17. Đối soát và metric cho từng chính sách

Một pipeline đáng tin phải giải thích được các record đã đi đâu, không chỉ có tốc độ cao.

| Metric | Ý nghĩa / phạm vi |
| --- | --- |
| `input_received_total` | Số record đã nhận tại ranh giới cam kết, không đồng nghĩa lượt fetch |
| `admission_rejected_total` | Số request/event **chưa được nhận** do quá tải |
| `queue_depth_records` | Số record đang chờ trong RAM |
| `queue_bytes` | Số byte payload/metadata đang chờ theo policy đo |
| `in_flight_tasks` | Số công việc đã giao nhưng chưa có quyết định terminal |
| `backpressure_wait_seconds` | Thời gian producer phải chờ do downstream đầy |
| `offer_timeout_total` | Số lần không vào queue trước deadline |
| `dropped_total{reason}` | Số record bị loại **theo policy cho phép**, phân loại reason |
| `coalesced_superseded_total` | Số cập nhật bị snapshot mới thay thế |
| `coalesced_active_keys` | Số khóa hiện giữ latest state |
| `spill_records_total`, `spill_bytes_total` | Lượt/byte được đưa ra đĩa |
| `spill_backlog_age` | Độ tuổi phần tử cũ nhất chưa phát trong spill |
| `scratch_bytes_live`, `disk_quota_remaining` | Ngân sách lưu tạm còn lại |
| `consumer_committed_rate` | Thông lượng bền vững của sink |
| `input_to_commit_latency` | Độ trễ end-to-end, gồm chờ và commit |
| `retry_total`, `replay_total` | Tác động của lỗi/restart |
| `dedup_hit_total` | Bản phát lại được ngăn nhân đóng góp |
| `event_time_lag`, `watermark_lag` | Chậm tiến độ cửa sổ; phải rõ mốc so sánh |
| `active_window_keys`, `state_bytes` | Cardinality/key-window state còn sống |
| `checkpoint_duration`, `checkpoint_age` | Khả năng snapshot/khôi phục |
| `drop_revenue_or_coverage_estimate` | Chỉ dùng nếu có cách ước lượng đáng tin và công bố sai số |

Metric cần tách **logical event**, **lượt xử lý/retry**, **số output sau coalesce** và **số bản đã đi qua spill**. Một event được ghi spill rồi phát không phải hai input mới.

### Bốn loại bất biến

**Bất biến phân loại cuối** với một phạm vi input đã xử lý đầy đủ và mọi bản có một kết cục:

\[
N_{\mathrm{input}} =
N_{\mathrm{emitted}}+
N_{\mathrm{dropped}}+
N_{\mathrm{superseded}}+
N_{\mathrm{failedTerminal}}
\]

khi đây là bốn nhóm loại trừ được thiết kế rõ. Trong ví dụ Java, không có `failedTerminal` nên số đó bằng 0. Với input còn pending/queued khi job dừng, phải thêm `N_{\mathrm{pending}}`; không tự biến chúng thành dropped.

**Bất biến số tiền**: với payment, tổng tiền cuối trong sink theo event ID/revision phải bằng tổng đóng góp nghiệp vụ hợp lệ; không được nhân vì retry. Chỉ sử dụng khi chính sách cho phép và tập đầu vào đã xác định.

**Bất biến thứ tự**: với nguồn yêu cầu FIFO, các record được emit (sau khi loại những bản có quyết định hợp lệ) không được đảo thứ tự so với sequence trong phạm vi tương ứng. Với coalesce latest-state, output có thể sắp theo key hoặc version; không tuyên bố giữ toàn bộ thứ tự input.

**Bất biến phục hồi**: checkpoint không được xác nhận vượt qua record chưa được xử lý hoặc chưa có một quyết định/tác động bền vững mà hợp đồng yêu cầu; spill tạm không thay durable ack nếu chưa có giao thức bảo vệ.

### Dấu hiệu cảnh báo

- `queue_depth` tăng liên tục dù worker đã mở rộng: `μ` thực không theo kịp `λ` hoặc có hot key.
- `backpressure_wait` và p99 commit latency tăng: nguồn đang bị kéo chậm.
- `dropped_total` đột ngột tăng: cần biết có được phép mất loại dữ liệu ấy không.
- `coalesced_active_keys` tăng gần số unique event ID: gộp theo khóa quá chi tiết, không giúp giảm state.
- `spill_bytes` tăng trong khi disk quota giảm: backlog đang được **dời** chứ chưa được giải quyết.
- `watermark_lag` tăng cùng queue backlog: cửa sổ event time có thể bị giữ, không được đổi timestamp để làm “đẹp”.
- `replay_total` tăng và sink amount tăng hơn kỳ vọng: nghi duplicate/checkpoint/idempotency.

## 18. Kiểm thử tải và ngữ nghĩa

Test cần vừa tạo được quá tải **có thể tái lập** vừa kiểm tra kết quả không sai. Đừng chỉ chứng minh chương trình chưa OOM.

| Tình huống | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Input rỗng | Không có record | Bốn chính sách không phát record giả |
| Queue không đầy | `N ≤ capacity` | Không chờ/drop/spill không cần thiết |
| Burst vượt capacity | N=7, capacity=2 | Đối soát chính xác như demo |
| Chờ và consumer khỏe | Queue đầy rồi drain | Không mất input đã nhận; producer được tiếp tục |
| Producer bị interrupt khi `put` | Hủy đúng lúc đang chờ | Không ack nhầm, có cleanup |
| `offer` timeout | Queue không có slot trước deadline | Upstream được từ chối/retry rõ |
| Drop newest | Queue đầy | Bản mới bị drop đúng reason, count chính xác |
| Drop oldest | Chọn policy khác | Bản bị bỏ có danh tính/audit; thứ tự còn lại hợp đồng |
| Sampling | Nhiều record loại khác nhau | Ước lượng/độ phủ có mẫu số và sai số công bố |
| Latest-state cùng key | A v1/v2/v3 | Chỉ chọn phiên bản đúng; count superseded |
| Latest-state key mới | Buffer đầy với key khác | Ghi drop/admission reason; không hứa đủ mọi thiết bị |
| Update out of order | A revision 5 rồi 4 | Không ghi đè snapshot mới bằng bản cũ |
| Duplicate retry | Cùng eventId lặp | Không cộng tiền hai lần |
| Counter delta | `+100,+20,-10` | Gộp đúng 110 nếu contract là delta |
| Snapshot vs delta | `100→120` là thay thế | Không cộng thành 220 |
| Float rounding | Đổi thứ tự partial sums | Đánh giá sai số hoặc dùng `BigDecimal` đúng policy |
| Fan-out join | Một input sinh 3 output | Metric input khác output; không báo thất thoát giả |
| Disk quota đầy | Spill không ghi được | Backpressure/fail rõ, không drop im lặng |
| File spill corrupt | Thiếu trường/checksum sai | Báo lỗi/quarantine, không phát record sai |
| Crash trước spool commit | Dữ liệu chưa bền | Replay từ source hoặc báo giới hạn bảo đảm |
| Crash sau sink trước ack | Event được phát lại | Idempotent sink giữ kết quả đúng |
| FIFO qua RAM/disk | Bản cũ ở spill, bản mới vào RAM | Không đảo sequence khi hợp đồng cần thứ tự |
| Hot key / skew | Một key nhận 80% input | Không vượt quota, fairness theo policy |
| Tất cả window pending | Watermark bị kẹt | State size được đo, không dọn TTL sai |
| Late event sau coalesce | Event-time window cũ được sửa | Upsert/retraction đúng policy |
| Concurrent shutdown | Đang ghi spill/đang chờ queue | Không báo complete khi còn task, không xóa file đang dùng |
| Rebalance partition | Worker cũ vẫn có callback | Owner fencing, không commit/output chồng |
| Batch retry | Run mới sau partial failure | Không kế thừa accumulator/staging cũ |
| Multi-tenant quota | Tenant A tràn queue | Tenant B vẫn có năng lực phục vụ theo policy |

### Đo hiệu năng có kiểm soát

Thiết lập hai pha:

1. **Pha burst:** tăng tốc độ vào lên trên tốc độ xử lý, đo queue, memory, disk, wait và drop/coalesce.
2. **Pha phục hồi:** giảm tốc độ vào xuống dưới tốc độ xử lý, đo thời gian drain/backlog về 0 và tỷ lệ phục hồi.

Lặp lại với workload có phân bố key khác nhau: `K` nhỏ (dễ coalesce) và `K≈N` (rất ít gộp được). Giữ cùng source snapshot/rule/reference version để so sánh correctness.

Một test throughput đẹp nhưng mất 1% payment event **không phải tối ưu thành công**. Ngược lại, một dashboard trạng thái có thể giảm event trung gian hàng trăm lần mà vẫn đúng nếu hợp đồng chỉ cần trạng thái cuối và có kiểm chứng revision.

## 19. Bài tập vận dụng

Một công ty vận hành hai pipeline cùng dùng hạ tầng:

- **Luồng A:** thanh toán và điều chỉnh số tiền theo `(tenantId,eventId,revision)`. Yêu cầu không mất đóng góp, không nhân khi retry, có audit.
- **Luồng B:** 300.000 cảm biến gửi snapshot nhiệt độ/trạng thái, UI chỉ cần giá trị hiện tại, nhưng bộ phận thống kê cần min/max/trung bình theo cửa sổ event time 5 phút.

Mỗi luồng có nhiều partition; downstream sink đôi lúc chỉ xử lý được 60% tải đầu vào trong 5 phút. Memory có giới hạn, disk spool có quota, và một partition có key nóng. Trên hệ thống có lỗi mạng, source rebalance và các event đến muộn sau watermark.

Hãy thực hiện:

1. Đặt các giả định về `λ`, `μ`, burst duration, size record, `K`, `Q` (key-window state), quota RAM/đĩa và SLA latency trước khi chọn chính sách.
2. Chọn cơ chế cho A khi broker còn retention, khi broker gần hết quota, và khi DB commit chưa chắc thành công. Giải thích vì sao không dùng drop/latest-state.
3. Tách B thành một output **snapshot hiện tại** và một output **thống kê lịch sử**. Với mỗi output, chỉ ra coalescing nào làm mất thông tin quan trọng.
4. Thiết kế admission control bằng `BlockingQueue.offer(timeout)` hoặc `Semaphore`; phân biệt event đã nhận bền vững, đang chờ, bị từ chối và đã commit.
5. Đề xuất bounded RAM queue và spill/queue bền vững với giới hạn theo byte, file, age và tenant. Khi cả RAM lẫn disk đầy, hệ thống phải báo gì?
6. Viết Java 17 dùng `Map<deviceId, Snapshot>` chọn revision mới nhất có tie-break xác định; thiết kế cách tránh version cũ đến sau ghi đè.
7. Viết accumulator `(sum,count,min,max)` theo `(deviceId, windowStart)`, giải thích khi nào phép merge kết hợp được và tác động của duplicate/correction.
8. Thiết kế một workload burst có 100.000 event và 100 key, sau đó 100.000 event và 95.000 key; so sánh hiệu quả coalesce, state bytes, throughput và p99 latency.
9. Thiết kế chính sách FIFO qua hai tầng RAM/disk để event đã spill không bị event mới vượt qua khi cần thứ tự.
10. Mô tả checkpoint/ack per partition khi 20 event đang trong RAM, 30 event đã spill nhưng chưa commit và 5 event đã ghi sink mà mất phản hồi.
11. Thiết kế dừng có kiểm soát khi consumer đang blocked trong `put`, worker đang ghi file spill, và một attempt cũ bị rebalance.
12. Thiết kế ít nhất 12 ca kiểm thử gồm burst, timeout, lost ack, duplicate, revision đảo, disk full, poison event, late window, TTL, cancel, retry và fairness.
13. Xây bảng metric gồm `admission_rejected`, `dropped_by_policy`, `superseded`, `spilled`, `committed`, `replayed`, `queue_age`, `watermark_lag` và `state_bytes`. Chỉ rõ metric nào có thể chồng lấp.
14. Lập một *decision record* ngắn giải thích vì sao chọn hoặc không chọn **wait, drop, coalesce, spill** cho từng luồng; nêu mất mát thông tin được chấp nhận và điều kiện rollback.

**Tiêu chí hoàn thành:** reviewer nhìn được hành vi **khi queue đầy, khi quota đĩa đầy, khi source không dừng được, khi một event bị thay thế, khi crash giữa sink–ack và khi nguồn có sự kiện đến muộn**; đồng thời có cách đối soát số bản ghi, tổng tiền, độ phủ và tài nguyên theo cùng ranh giới.

## Ghi nhớ

**Chờ, loại bỏ, gộp và lưu tạm là bốn cách chuyển hoặc chấp nhận chi phí quá tải khác nhau, không phải bốn lời giải tương đương.** Chờ bảo vệ dữ liệu đã được nhận theo hợp đồng nhưng tăng độ trễ; drop làm mất thông tin cần được cho phép và ghi nhận; coalesce chỉ bảo toàn đại lượng đã được xác định; spill/buffer dời backlog sang RAM/đĩa/broker và cần quota, cleanup cùng khả năng phục hồi.

Trong DATA_PROCESSING, hãy giới hạn queue, in-flight và state, kiểm soát áp lực ngược tới upstream, phân biệt sự kiện nghiệp vụ với snapshot hiển thị, giữ event time và window khi bị chậm, phối hợp checkpoint với sink và tính toán đúng khi retry/correction. **Một chính sách điều tiết tải tốt phải nói rõ dữ liệu nào còn, dữ liệu nào mất hoặc được thay thế, công việc nào chỉ đang chờ, và bằng chứng nào chứng minh kết quả cuối vẫn đúng với hợp đồng nghiệp vụ.**

