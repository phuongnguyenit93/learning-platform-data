# Bảo đảm nhiều nhất một lần (at-most-once)

Giả sử một consumer Java đọc sự kiện thanh toán từ log, sau đó chuẩn hóa, kiểm tra hợp lệ, lọc `PAID` và cộng doanh thu theo ngày. Consumer **đánh dấu offset đã hoàn tất trước khi ghi kết quả**. Nếu ứng dụng mất điện giữa hai hành động, sự kiện có thể không được xử lý, nhưng lần chạy tiếp theo lại đọc từ offset mới. Người vận hành thấy **không có giao dịch bị xử lý lặp**, trong khi báo cáo vẫn thiếu tiền.

Đây là đánh đổi cốt lõi của **bảo đảm nhiều nhất một lần** (*at-most-once*): với một đơn vị thông điệp và một phạm vi delivery được định nghĩa rõ, hệ thống **không giao lại thông điệp sau khi đã xác nhận/tiến qua nó**, nên có thể **mất xử lý hoặc mất kết quả** khi xảy ra lỗi.

Bài thuộc chương **Bảo đảm kết quả** của module **DATA_PROCESSING**. Nội dung liên hệ trực tiếp với pipeline **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp** bằng **Java 17, Collections và Stream API**, đồng thời xem xét **batch, streaming, xử lý phân tán, state, cửa sổ thời gian, điều tiết tải, retry, lỗi và kiểm chứng kết quả**.

**Phạm vi quan trọng:** “at-most-once” có thể được dùng cho **delivery của một thông điệp trên một chặng**, **lần gọi handler**, hoặc **hiệu ứng nghiệp vụ**. Ba khái niệm này **không tự tương đương**. Bài sẽ luôn nói rõ đang cam kết về phần nào.

## 1. At-most-once nghĩa là gì?

Đối với một logical delivery identifier `m` và một ranh giới nhận cụ thể, **at-most-once delivery** nghĩa là số lần `m` được giao cho phía nhận trong phạm vi được bảo đảm **không vượt quá một**:

```text
deliveryAttempts(m) ∈ {0, 1}

At-most-once không bắt buộc:
deliveryAttempts(m) = 1
```

Vì có thể bằng **0**, at-most-once **không phải** lời hứa rằng mọi thông điệp được xử lý, mọi bản ghi được lưu, mọi giao dịch được ghi vào sink hoặc mọi báo cáo đều đầy đủ. Một message có thể:

- Không đến người nhận vì mất kết nối và nguồn không retry;
- Được nguồn đánh dấu đã đọc rồi ứng dụng crash trước khi xử lý;
- Đi qua handler nhưng chưa ghi được sink và bị bỏ khi lỗi;
- Bị cắt bởi chính sách retention, giới hạn queue hoặc xử lý quá tải theo hợp đồng **cho phép mất**;
- Được giao **một lần** nhưng hiệu ứng ở hệ thống downstream không thành công.

### 1.1. “Không quá một lần” không đồng nghĩa “chính xác một lần”

| Thuộc tính | At-most-once | At-least-once | Exactly-once effect |
| --- | --- | --- | --- |
| Bản ghi có thể không được áp dụng? | **Có** | Không trong phạm vi replay/retention và giả định hệ hồi phục, nếu giao thức đúng | Không trong phạm vi giao dịch/nguồn đủ bền theo hợp đồng |
| Có thể giao lại khi lỗi? | Không trong phạm vi delivery được bảo đảm | **Có** | Delivery vẫn có thể lặp, nhưng hiệu ứng logic được khử trùng |
| Có thể có nhiều delivery của cùng logical message? | Không, theo phạm vi được định nghĩa | Có | Có |
| Có cần dedup/idempotency ở sink? | Vẫn có thể cần để xử lý nguồn gửi trùng hoặc side effect retry độc lập | Thường cần | **Cần cơ chế tương đương** như transaction/unique key/state nhất quán |
| Nguy cơ chủ đạo | **Mất dữ liệu/kết quả** | **Xử lý trùng** | Chi phí phối hợp source–state–sink và phạm vi bảo đảm |
| Chi phí phục hồi | Có thể thấp do không phát lại | Cần giữ/replay trạng thái | Cần giao thức hiệu ứng đúng một lần |

**Exactly-once processing effect** không có nghĩa mỗi packet hoặc mỗi message trên mạng chỉ được truyền đúng một lần. Producer/consumer có thể retry nhiều lần nhưng chỉ một hiệu ứng được **commit**. Ngược lại, at-most-once delivery không tự chứng minh mỗi giao dịch được hạch toán chính xác một lần: nếu producer đã phát **hai event IDs khác nhau cho cùng một giao dịch**, transport có thể giao mỗi event một lần mà downstream vẫn cộng hai lần.

### 1.2. Ba loại định danh cần phân biệt

```text
sourcePosition = (topic="payments", partition=2, offset=105)
deliveryId     = "provider-attempt-998"
businessKey    = (tenantId="T1", eventId="E5")
```

- **Source position:** định danh một vị trí trong nguồn, ví dụ một offset trong một partition; dùng để theo dõi tiến độ đọc.
- **Delivery attempt:** một lần gửi có thể có ID khác khi retry.
- **Business event key:** định danh logical event ổn định để bảo vệ hiệu ứng nghiệp vụ.

Nếu nhà cung cấp tạo `deliveryId` mới cho mỗi webhook retry, dedup theo ID lần gửi có thể **không nhận ra sự kiện trùng**. Nếu hai tenant dùng cùng `eventId`, dedup chỉ theo `eventId` có thể **loại nhầm sự kiện hợp lệ**. Nếu order có revision, `(tenantId,orderId,revision)` có thể định danh thay đổi, còn `(tenantId,orderId)` là khóa của state hiện hành.

### 1.3. “Một lần” phải gắn với ranh giới

Một pipeline có thể có nhiều đoạn:

```mermaid
flowchart LR
    P["Producer"] -->|"delivery A"| B["Broker / inbox"]
    B -->|"delivery B"| C["Java consumer"]
    C -->|"write request C"| S["Database"]
    S --> O["Dashboard / report"]
```

Broker không redeliver message cho consumer ở chặng B **không chứng minh** consumer ghi database thành công ở chặng C. Database chấp nhận một lệnh ghi **không chứng minh** một khoản tiền chỉ được ghi một lần nếu upstream phát hai logical event khác nhau cho cùng giao dịch.

Khi nói “hệ thống at-most-once”, phải trả lời tối thiểu:

1. **Đơn vị gì?** Source record, delivery attempt, event key, side-effect hay snapshot output?
2. **Trong phạm vi nào?** Một consumer group, một partition, một session, một source snapshot hay end-to-end?
3. **Khi nào coi đã xác nhận?** ACK message, commit offset, ghi inbox, thay đổi checkpoint hay ghi sink?
4. **Lỗi nào được xét?** Timeout, restart, network partition, partial batch write, reshard, retry?
5. **Thời gian cam kết bao lâu?** Trong một lần chạy, suốt retention, hay trong toàn vòng đời event?

## 2. Cơ chế phổ biến: xác nhận trước khi xử lý

Một cách dễ thấy để đạt **không giao lại** trên chặng source→consumer là **đánh dấu thông điệp đã được nhận/tiến qua trước khi xử lý**:

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant Q as Source / broker
    participant S as Sink
    C->>Q: Nhận message tại offset 5
    C->>Q: Commit nextOffset=6
    Q-->>C: Commit thành công, đã ghi bền vững
    Note over C: Lỗi/crash trước khi xử lý
    Note over Q: Khi phục hồi, consumer bắt đầu từ 6
    C->>Q: Đọc từ offset 6
    Q-->>C: Message offset 6
    Note over S: Message offset 5 không có hiệu ứng
```

Ở ví dụ này, **cam kết của nguồn đã được ghi bền vững trước khi handler xử lý**. Khi ứng dụng crash, nó không còn cơ hội nhận lại bản offset 5 qua cùng cơ chế replay vì checkpoint nguồn đã tiến đến 6.

> Một dòng gọi `commit()` hoặc `ack()` chưa đủ. Phải xác định **lệnh đã thành công bền vững chưa**, phạm vi commit là gì, và hệ thống nguồn có tôn trọng tiến độ đó khi consumer restart hay không. Nếu commit bị lỗi hoặc timeout không rõ kết quả, không được giả định at-most-once chỉ vì đã gọi hàm.

### 2.1. Các thời điểm có thể mất xử lý

```text
(1) Consumer nhận dữ liệu tại offset n
(2) Ghi bền vững cursor/ACK tiến đến n+1
(3) Parse / validate / normalize
(4) Dùng event để cập nhật group/window state
(5) Ghi sink/audit/quarantine bền vững

Nếu crash giữa (2) và (5), nguồn có thể
không phát lại offset n dù hiệu ứng chưa hoàn tất.
```

| Thời điểm lỗi | Offset đã được đánh dấu? | Khả năng qua restart |
| --- | --- | --- |
| Trước khi xác nhận offset | Chưa | Có thể thử lại theo giao thức nguồn, nếu dữ liệu còn |
| Sau commit offset, trước validate | Đã | **Có thể mất toàn bộ quyết định** cho record |
| Sau validate, trước ghi kết quả | Đã | **Có thể mất hiệu ứng nghiệp vụ** |
| Sau cập nhật state RAM, trước lưu state | Đã | **Có thể mất trạng thái** khi crash |
| Sau sink ghi thành công | Đã | Hiệu ứng có thể tồn tại, nhưng vẫn cần kiểm tra kết quả commit |
| Sau sink timeout không rõ đã commit chưa | Đã | Không thể suy đoán hiệu ứng có/không; cần truy vấn/idempotency nếu nghiệp vụ yêu cầu |

**Không được nhầm “đã đọc” với “đã xử lý thành công”.** Chênh lệch nằm ở thứ tự **ack/commit**, tiến độ đọc, trạng thái nghiệp vụ và cách ghi sink.

### 2.2. ACK trước và ACK sau: nhìn từ một thông điệp

| Cấu hình lý tưởng hóa | Thứ tự | Khi lỗi ở giữa | Đánh đổi |
| --- | --- | --- | --- |
| **ACK/commit trước xử lý** | `ACK → PROCESS → SINK` | Không được phát lại, có thể mất | At-most-once delivery ở chặng đã nêu |
| **ACK/commit sau xử lý bền vững** | `PROCESS → SINK → ACK` | Có thể phát lại nếu ACK chưa thành công | At-least-once ở chặng replay được |
| **Giao thức transaction/idempotency phù hợp** | `PROCESS/STATE/SINK + PROGRESS` có phối hợp | Có thể replay nhưng không nhân hiệu ứng | Exactly-once effect trong phạm vi bảo đảm |

Đây là mô hình sư phạm, **không phải cấu hình tự động được mọi broker cung cấp**. Ví dụ, consumer **auto-commit định kỳ** có thể commit một offset **trước hoặc sau** khi xử lý một số record; gọi chế độ đó là “luôn at-most-once” là không chính xác nếu không kiểm tra trình tự và hợp đồng API cụ thể.

### 2.3. Commit cả batch trước khi xử lý: mất phần đuôi

Giả sử poll một batch `[100,150)` và commit `nextOffset=150` **trước** khi xử lý:

```text
Commit nextOffset=150: DONE
Process offsets 100..119: DONE
Process offset 120: CRASH
Offsets 120..149: không có hiệu ứng
Restart: đọc từ offset 150
```

Batch có 50 bản ghi, chỉ 20 bản đầu hoàn thành; **30 bản còn lại mất xử lý** theo chính sách không phát lại. Cách này có thể làm ít thao tác commit, nhưng **mở rộng cửa sổ mất dữ liệu**. Commit từng record có thể thu nhỏ vùng mất nhưng tăng overhead, và vẫn không bảo đảm không mất record vừa commit.

Ở nguồn nhiều partition, cần xử lý **tiến độ từng partition**. Không lấy offset lớn nhất của một partition làm offset chung rồi bỏ qua các partition khác.

## 3. Điều được bảo đảm và điều không được bảo đảm

### 3.1. Những điều có thể khẳng định khi điều kiện đúng

Khi nguồn và receiver cùng thực thi chính xác at-most-once delivery ở một ranh giới:

- **Một source record sẽ không được redeliver quá một lần** trong phạm vi hợp đồng đó.
- Sau một commit nguồn thành công, consumer có thể tiếp tục từ cursor mới thay vì phát lại record cũ.
- Chi phí replay/reconciliation của riêng tuyến delivery có thể ít hơn.
- Người vận hành chấp nhận rủi ro mất record để đơn giản hóa hoặc giảm độ trễ của một số workload best-effort.

Các điều trên cần **giả định cụ thể**: nguồn tuân thủ ACK/cursor, durable commit, không có hai owner cùng xử lý một record ngoài hợp đồng, và hệ thống không tự phát lại bằng đường khác.

### 3.2. Những điều không thể suy ra

**At-most-once không tự bảo đảm**:

- Mọi record sẽ được giao ít nhất một lần;
- Mọi record sẽ được parse/validate và ghi audit;
- Mọi sự kiện hợp lệ sẽ có mặt trong tổng hợp;
- Không có hai **event khác ID** cùng biểu diễn một giao dịch;
- Không có side effect bị ghi hai lần do ứng dụng tự retry sau timeout;
- Một `HashMap`/`Collector` song song luôn thread-safe;
- Checkpoint, queue RAM, sink và source progress có transaction nhất quán;
- Thứ tự toàn cục giữa các partition hoặc event-time window completeness;
- Không mất dữ liệu khi nguồn/queue đầy, retention hết hạn hoặc worker crash;
- Kết quả có thể được gọi là **exactly-once business effect**.

### 3.3. Không có duplicate không chứng minh dữ liệu đầy đủ

Nếu một hệ thống có 100 source records và chỉ 92 record đi đến sink, nhưng không record nào được ghi hai lần, thì:

```text
duplicateEffects = 0
missingEffects = 8
```

Nó có thể đáp ứng **“không phát lại”** ở chặng source, nhưng **không đáp ứng** một hợp đồng yêu cầu doanh thu của đủ 100 record. Với nguồn có **at-most-once**, metric `duplicateRate≈0` là **không đủ** để tuyên bố hệ thống chính xác.

## 4. Khi nào có thể chấp nhận at-most-once?

Chọn guarantee dựa trên **hậu quả của một event bị bỏ**, không chỉ throughput.

| Loại dữ liệu | At-most-once có thể phù hợp? | Điều kiện quan trọng |
| --- | --- | --- |
| Telemetry best-effort, high-frequency | **Có thể** | Chấp nhận mất mẫu, ghi nhận drop rate và coverage |
| Dashboard tiến độ cập nhật liên tục | **Có thể** | Snapshot mới sẽ thay thế snapshot cũ; vẫn có trạng thái “stale” |
| Vị trí con trỏ chuột/livestream presence | **Có thể** | Giá trị mới hơn có thể khiến bản cũ không còn hữu ích |
| Metrics xấp xỉ từ sampling đã công bố | **Có thể** | Công bố sampling/loss policy và sai số |
| Thông báo phụ trợ có thể tạo lại | **Có thể** | Có đường dựng lại hoặc tự hết hạn |
| Ledger, thanh toán, sổ cái, đối soát doanh thu bắt buộc | **Thường không** | Cần giữ mọi event hợp lệ, replay và idempotency |
| Quản lý tồn kho bắt buộc nhất quán | **Thường không** | Mất một thay đổi có thể làm state sai |
| Audit bảo mật/tuân thủ bắt buộc | **Thường không** | Không được im lặng thiếu bằng chứng |
| Changelog dùng để tạo materialized view chính | **Thường không** | Mất một revision khiến state cuối sai |
| Event time window cần kết quả đầy đủ | **Thường không** | Window có thể thiếu event nhưng vẫn trông hợp lệ |

**Phân biệt loại bỏ có chủ đích với mất bất ngờ.** Sampling 1/10 event theo hợp đồng là một chính sách rõ ràng; mất ngẫu nhiên 10% event do ACK sớm không tạo ra mẫu thống kê không chệch nếu xác suất mất phụ thuộc nhóm, payload, thời điểm cao tải hoặc partition.

### 4.1. Ví dụ telemetry có mất mẫu

Một ứng dụng quan sát FPS phát 60 mẫu/giây, dashboard chỉ cần hiển thị giá trị gần nhất:

- Nếu một mẫu `fps=58` bị bỏ và ngay sau đó có mẫu `fps=59`, người xem có thể chấp nhận chỉ nhìn thấy 59.
- Nếu cần đếm **chính xác số frame dropped** hoặc chẩn đoán một sự cố trong 100 ms, việc mất mẫu lại có thể làm sai phân tích.
- Nếu người dùng phải nhận **cảnh báo an toàn**, không được mặc định đó chỉ là telemetry best-effort.

Không có guarantee nào “tốt nhất” nếu chưa nêu **SLO, dữ liệu bắt buộc và sai số chấp nhận được**.

## 5. Ví dụ dữ liệu: không giao lặp nhưng doanh thu vẫn thiếu

Ta xét **12 source records** có offset `0..11` trong **một partition giả lập**. Mỗi record mang:

```text
sourcePosition = ("payment-events", partition=0, offset)
businessKey    = (tenantId, eventId)
status         = PAID | CANCELLED
amountVnd      = số nguyên không âm
eventTime      = timestamp ISO-8601 có offset
businessDay    = LocalDate(eventTime, Asia/Ho_Chi_Minh)
```

Pipeline tạo doanh thu theo `GroupKey=(businessDay,tenantId)`, chỉ tính bản **PAID hợp lệ duy nhất**. Những bản `CANCELLED` hợp lệ nhưng không tính vào chỉ số; bản gửi trùng cùng business key và payload đã chuẩn hóa không cộng lại; bản sai schema hoặc xung đột được đưa vào nhánh `REJECTED`.

**Dữ liệu đã chốt:**

| Offset | Logical key | Trạng thái | Amount VND | Ngày VN | Diễn giải |
| ---: | --- | --- | ---: | --- | --- |
| 0 | T1/E1 | PAID | 100 | 29/11 | Hợp lệ |
| 1 | T1/E2 | PAID | 200 | 29/11 | Hợp lệ |
| 2 | T2/E1 | PAID | 50 | 29/11 | Hợp lệ, khác tenant |
| 3 | T1/E3 | CANCELLED | 300 | 29/11 | Hợp lệ nhưng loại khỏi doanh thu |
| 4 | T1/E4 | PAID | 80 | **28/11** | Hợp lệ |
| **5** | **T1/E5** | **PAID** | **500** | **29/11** | **Bị mất do crash sau pre-commit** |
| 6 | T2/E2 | PAID | 125 | 29/11 | Hợp lệ |
| 7 | T1/E2 | ` paid ` | 200 | 29/11 | Duplicate của offset 1, cùng `Instant` |
| 8 | T1/E6 | PAID | -5 | 29/11 | REJECTED: tiền âm |
| 9 | T1/E7 | PAID | 75 | 29/11 | Hợp lệ |
| 10 | T2/E3 | PAID | 40 | **28/11** | Hợp lệ |
| 11 | T1/E1 | PAID | 999 | 29/11 | REJECTED: event key xung đột với offset 0 |

**Khi không crash**:

```text
sourceRecords=12
handled=12
acceptedUnique=9
duplicate=1
rejected=2
includedPAID=8
excludedCANCELLED=1
sum=1170 VND
```

**Khi pre-commit offset 5 rồi crash trước handler**:

```text
sourceRecords=12
handled=11
skippedOffsets={5}
acceptedUnique=8
duplicate=1
rejected=2
includedPAID=7
excludedCANCELLED=1
sum=670 VND

lostAmount = 1170 - 670 = 500 VND
```

Không có **offset nào** được handler chạy hai lần trong mô phỏng. Nhưng **offset 5 bị bỏ** và thiếu đúng 500 VND. Điều này minh họa khác biệt giữa **không redelivery** và **đầy đủ kết quả**.

### 5.1. So sánh theo từng nhóm

| GroupKey | Full input count/sum | Sau crash at-most-once | Sai khác |
| --- | --- | --- | --- |
| 2026-11-28 / T1 | 1 / 80 | 1 / 80 | 0 |
| 2026-11-28 / T2 | 1 / 40 | 1 / 40 | 0 |
| 2026-11-29 / T1 | 4 / 875 | **3 / 375** | **Thiếu 1 và 500 VND** |
| 2026-11-29 / T2 | 2 / 175 | 2 / 175 | 0 |
| **Tổng** | **8 / 1.170** | **7 / 670** | **Thiếu 1 và 500 VND** |

Kể cả khi hai tổng bằng nhau, việc so **từng GroupKey** vẫn cần thiết: một event thiếu 100 VND ở T1 và một event thừa 100 VND ở T2 có thể triệt tiêu tổng toàn cục, nhưng báo cáo theo tenant vẫn sai.

## 6. Java 17: mô phỏng pre-commit, crash và khôi phục

Chương trình dưới đây dùng Java Collections và Stream API để tạo **hai kết quả từ cùng snapshot**:

1. **`fullReference`:** duyệt toàn bộ 12 source records theo offset, chuẩn hóa và tổng hợp thành baseline.
2. **`atMostOnce`:** trước khi gọi handler cho mỗi offset, cập nhật `nextCommittedExclusive=offset+1` trong một **checkpoint mô phỏng**; nếu đang ở offset 5 thì giả lập crash sau khi đã cập nhật cursor, **trước khi gọi handler**.
3. Chạy tiếp với **cùng checkpoint mô phỏng** để thấy consumer tiếp tục từ offset 6. Sau cùng, đối soát số handled, những offset đã bỏ, tập sự kiện duy nhất, nhóm và tổng tiền.

**Quan trọng:** `Checkpoint` trong code chỉ là **trạng thái RAM mô phỏng một cursor bền vững**. Lần “restart” là gọi tiếp hàm trong cùng JVM, **không phải kill/restart process**, không ghi broker/database. Vì thế chương trình **minh họa ngữ nghĩa và lỗi có thể xảy ra**, không chứng minh độ bền hay bảo đảm delivery của một hệ thống thực.

### 6.1. Mã nguồn hoàn chỉnh

Lưu thành `AtMostOnceGuaranteeDemo.java` khi thực hành trên Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.IntStream;

public class AtMostOnceGuaranteeDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");
    static final int CRASH_OFFSET = 5;

    record Raw(String tenantId, String eventId, String status,
               String amountVnd, String eventTime) {}
    record Delivery(int offset, Raw raw) {}
    record EventKey(String tenantId, String eventId) {}
    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, LocalDate businessDay) {}

    record GroupKey(LocalDate day, String tenantId)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int dayCompare = day.compareTo(other.day);
            return dayCompare != 0
                ? dayCompare : tenantId.compareTo(other.tenantId);
        }
    }

    // BigDecimal chính xác; record bất biến để tránh shared-state races.
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    record Audit(int offset, String decision, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static final class SimulatedCrash extends RuntimeException {
        SimulatedCrash(int offset) {
            super("CRASH_AFTER_PRECOMMIT_AT_OFFSET_" + offset);
        }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Hợp đồng mẫu: VND nguyên không âm, không floating point.
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        return new Event(
            new EventKey(tenant, id), status, amount, eventTime,
            eventTime.atZone(BUSINESS_ZONE).toLocalDate()
        );
    }

    // State của handler/sink nằm trong RAM: không phải durable ledger.
    static final class Ledger {
        final Map<EventKey, Event> unique = new LinkedHashMap<>();
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final List<Audit> audit = new ArrayList<>();
        final List<Integer> handledOffsets = new ArrayList<>();
        long accepted, duplicate, rejected, included, excluded;

        void process(Delivery delivery) {
            handledOffsets.add(delivery.offset());
            Event event;
            try {
                event = normalize(delivery.raw());
            } catch (DataProblem problem) {
                rejected++;
                audit.add(new Audit(
                    delivery.offset(), "REJECTED", problem.getMessage()));
                return;
            }

            Event old = unique.putIfAbsent(event.key(), event);
            if (old != null) {
                if (old.equals(event)) {
                    duplicate++;
                    audit.add(new Audit(
                        delivery.offset(), "DUPLICATE", "SAME_EVENT"));
                } else {
                    rejected++;
                    audit.add(new Audit(
                        delivery.offset(), "REJECTED", "CONFLICTING_ID"));
                }
                return;
            }

            accepted++;
            audit.add(new Audit(
                delivery.offset(), "ACCEPTED", "VALID_UNIQUE"));
            if (!event.status().equals("PAID")) {
                excluded++;
                return;
            }
            included++;
            GroupKey key = new GroupKey(
                event.businessDay(), event.key().tenantId());
            groups.merge(
                key, new Stats(1, event.amountVnd()), Stats::plus
            );
        }

        BigDecimal totalAmount() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        long totalCount() {
            return groups.values().stream()
                .mapToLong(Stats::count).sum();
        }
        void checkInternalInvariants() {
            if (handledOffsets.size() != audit.size()
                    || handledOffsets.size() !=
                        accepted + duplicate + rejected
                    || unique.size() != accepted
                    || accepted != included + excluded
                    || included != totalCount()) {
                throw new IllegalStateException(
                    "INTERNAL_RECONCILIATION_FAILED");
            }
        }
    }

    // Mô hình giả lập checkpoint đã "được ghi bền".
    // Trên thực tế phải chờ nguồn xác nhận commit thành công.
    static final class Checkpoint {
        int nextCommittedExclusive = 0;

        void precommit(int expectedOffset) {
            if (nextCommittedExclusive != expectedOffset) {
                throw new IllegalStateException(
                    "UNEXPECTED_OFFSET_" + expectedOffset);
            }
            nextCommittedExclusive = expectedOffset + 1;
        }
    }

    // Một lần chạy; nếu crash, caller gọi lại với cùng checkpoint.
    static void processAtMostOnce(
            List<Delivery> source, Checkpoint checkpoint,
            Ledger ledger, int crashOffset) {
        for (int position = checkpoint.nextCommittedExclusive;
             position < source.size(); position++) {
            Delivery delivery = source.get(position);
            if (delivery.offset() != position) {
                throw new IllegalStateException(
                    "SOURCE_OFFSET_NOT_CONTIGUOUS");
            }

            // Điểm quyết định at-most-once:
            // cursor tiến lên TRƯỚC khi handler nhìn thấy record.
            checkpoint.precommit(delivery.offset());

            // Crash ở đây làm offset này không được phát lại.
            if (delivery.offset() == crashOffset) {
                throw new SimulatedCrash(delivery.offset());
            }
            ledger.process(delivery);
        }
    }

    static Ledger fullReference(List<Delivery> source) {
        Ledger result = new Ledger();
        for (Delivery delivery : source) {
            result.process(delivery);
        }
        return result;
    }

    static void expectGroup(
            Ledger ledger, String day, String tenant,
            long count, String amount) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant);
        Stats actual = ledger.groups.get(key);
        if (actual == null || actual.count() != count
                || actual.sum().compareTo(
                    new BigDecimal(amount)) != 0) {
            throw new IllegalStateException(
                "WRONG_GROUP_" + key);
        }
    }

    static void assertNoReprocessing(
            Ledger ledger, int sourceSize) {
        Set<Integer> uniqueOffsets =
            new HashSet<>(ledger.handledOffsets);
        if (uniqueOffsets.size() != ledger.handledOffsets.size()) {
            throw new IllegalStateException(
                "REPROCESSED_SOURCE_OFFSET");
        }
        if (ledger.handledOffsets.stream()
                .anyMatch(i -> i < 0 || i >= sourceSize)) {
            throw new IllegalStateException(
                "HANDLED_UNKNOWN_SOURCE_OFFSET");
        }
    }

    static List<Delivery> sampleSource() {
        List<Raw> raw = List.of(
            new Raw("T1", "E1", "PAID", "100",
                "2026-11-28T17:01:00Z"),
            new Raw("T1", "E2", "PAID", "200",
                "2026-11-28T17:02:00Z"),
            new Raw("T2", "E1", "PAID", "50",
                "2026-11-28T17:03:00Z"),
            new Raw("T1", "E3", "CANCELLED", "300",
                "2026-11-28T17:04:00Z"),
            new Raw("T1", "E4", "PAID", "80",
                "2026-11-28T16:59:00Z"),
            // Offset 5: sẽ mất xử lý sau precommit rồi crash.
            new Raw("T1", "E5", "PAID", "500",
                "2026-11-28T17:05:00Z"),
            new Raw("T2", "E2", "PAID", "125",
                "2026-11-28T17:06:00Z"),
            // Cùng E2/T1, cùng Instant, khác offset biểu diễn.
            new Raw("T1", "E2", " paid ", "200",
                "2026-11-29T00:02:00+07:00"),
            new Raw("T1", "E6", "PAID", "-5",
                "2026-11-28T17:08:00Z"),
            new Raw("T1", "E7", "PAID", "75",
                "2026-11-28T17:09:00Z"),
            new Raw("T2", "E3", "PAID", "40",
                "2026-11-28T16:55:00Z"),
            // Xung đột cùng event key E1/T1 nhưng tiền khác.
            new Raw("T1", "E1", "PAID", "999",
                "2026-11-28T17:01:00Z")
        );
        return IntStream.range(0, raw.size())
            .mapToObj(i -> new Delivery(i, raw.get(i)))
            .toList();
    }

    public static void main(String[] args) {
        List<Delivery> source = sampleSource();
        Ledger baseline = fullReference(source);
        Checkpoint checkpoint = new Checkpoint();
        Ledger reduced = new Ledger();
        int crashes = 0;

        try {
            processAtMostOnce(
                source, checkpoint, reduced, CRASH_OFFSET);
        } catch (SimulatedCrash ex) {
            crashes++;
            System.out.println("SIMULATED_CRASH offset=5"
                + " after=PRECOMMIT before=HANDLER");
        }

        // "Khôi phục" giả lập với checkpoint còn nguyên trong RAM.
        // Không thực hiện restart JVM hoặc đọc durable storage.
        processAtMostOnce(source, checkpoint, reduced, -1);

        baseline.checkInternalInvariants();
        reduced.checkInternalInvariants();
        assertNoReprocessing(reduced, source.size());

        Set<Integer> lostPositions = IntStream
            .range(0, source.size()).boxed()
            .collect(java.util.stream.Collectors.toCollection(
                TreeSet::new));
        lostPositions.removeAll(reduced.handledOffsets);

        if (source.size() != 12 || crashes != 1
                || checkpoint.nextCommittedExclusive != 12
                || !lostPositions.equals(Set.of(5))
                || baseline.handledOffsets.size() != 12
                || reduced.handledOffsets.size() != 11
                || baseline.accepted != 9
                || baseline.duplicate != 1
                || baseline.rejected != 2
                || baseline.included != 8
                || baseline.excluded != 1
                || reduced.accepted != 8
                || reduced.duplicate != 1
                || reduced.rejected != 2
                || reduced.included != 7
                || reduced.excluded != 1
                || baseline.totalAmount().compareTo(
                    new BigDecimal("1170")) != 0
                || reduced.totalAmount().compareTo(
                    new BigDecimal("670")) != 0
                || baseline.groups.size() != 4
                || reduced.groups.size() != 4) {
            throw new IllegalStateException(
                "GOLDEN_EXPECTATION_FAILED");
        }

        expectGroup(baseline, "2026-11-28", "T1", 1, "80");
        expectGroup(baseline, "2026-11-28", "T2", 1, "40");
        expectGroup(baseline, "2026-11-29", "T1", 4, "875");
        expectGroup(baseline, "2026-11-29", "T2", 2, "175");
        expectGroup(reduced, "2026-11-28", "T1", 1, "80");
        expectGroup(reduced, "2026-11-28", "T2", 1, "40");
        expectGroup(reduced, "2026-11-29", "T1", 3, "375");
        expectGroup(reduced, "2026-11-29", "T2", 2, "175");

        System.out.printf(
            "SOURCE records=%d referenceHandled=%d"
            + " accepted=%d included=%d sum=%s%n",
            source.size(), baseline.handledOffsets.size(),
            baseline.accepted, baseline.included,
            baseline.totalAmount().toPlainString());
        System.out.printf(
            "AT_MOST_ONCE nextCommittedExclusive=%d handled=%d"
            + " skipped=%s accepted=%d duplicate=%d rejected=%d"
            + " included=%d excluded=%d sum=%s%n",
            checkpoint.nextCommittedExclusive,
            reduced.handledOffsets.size(), lostPositions,
            reduced.accepted, reduced.duplicate,
            reduced.rejected, reduced.included, reduced.excluded,
            reduced.totalAmount().toPlainString());
        System.out.printf(
            "MISSING_EFFECTS count=%d amount=%s%n",
            baseline.totalCount() - reduced.totalCount(),
            baseline.totalAmount().subtract(
                reduced.totalAmount()).toPlainString());
        reduced.groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(),
                stats.count(), stats.sum().toPlainString()));
        System.out.println("NO_REPROCESSING=PASS");
        System.out.println("COMPLETENESS=FAIL_EXPECTED");
    }
}
```

### 6.2. Cách chạy và kết quả dự kiến

```text
javac AtMostOnceGuaranteeDemo.java
java AtMostOnceGuaranteeDemo
```

```text
SIMULATED_CRASH offset=5 after=PRECOMMIT before=HANDLER
SOURCE records=12 referenceHandled=12 accepted=9 included=8 sum=1170
AT_MOST_ONCE nextCommittedExclusive=12 handled=11 skipped=[5] accepted=8 duplicate=1 rejected=2 included=7 excluded=1 sum=670
MISSING_EFFECTS count=1 amount=500
2026-11-28 | T1 | count=1 sum=80 VND
2026-11-28 | T2 | count=1 sum=40 VND
2026-11-29 | T1 | count=3 sum=375 VND
2026-11-29 | T2 | count=2 sum=175 VND
NO_REPROCESSING=PASS
COMPLETENESS=FAIL_EXPECTED
```

Hai dòng cuối **không mâu thuẫn**: hệ không xử lý offset nào hai lần, nhưng **thiếu một hiệu ứng** so với nguồn đầy đủ.

### 6.3. Giải thích theo từng offset

```text
Đầu tiên: checkpoint.nextCommittedExclusive = 0

offset 0:
  precommit next=1 -> handler -> T1/E1 +100
...
offset 4:
  precommit next=5 -> handler -> T1/E4 +80

offset 5:
  precommit next=6 -> CRASH (KHÔNG GỌI handler)

restart giả lập:
  đọc checkpoint.next=6
offset 6..11:
  precommit từng vị trí -> handler
  không quay lại offset 5

Kết thúc:
  checkpoint.next=12
  sourceRecords=12
  handlerInvocations=11
  skipped=[5]
```

Điểm đặc biệt:

- **Offset 5 thuộc giao dịch hợp lệ 500 VND**, nên mất xử lý làm doanh thu giảm đúng 500.
- Offset 7 là **duplicate business event** của offset 1, dù offset source khác. Transport có thể giao **mỗi offset đúng một lần**, nhưng dữ liệu đầu vào vẫn có hai record cho cùng logical event. Dedup nghiệp vụ là một tầng bảo vệ riêng.
- Offset 8 là **dữ liệu không hợp lệ**; ngay cả trong at-most-once, nếu handler thực sự được gọi, ta vẫn phải phân loại vào `REJECTED`, không gộp nó với bản bị **mất trước xử lý**.
- Offset 11 có event key `T1/E1` nhưng amount khác 100→999; không được coi là delivery trùng nội dung. Quy tắc ví dụ đưa nó vào `REJECTED/CONFLICTING_ID`.
- Ngày của offset 4 và 10 là **28/11 ở Việt Nam**, cho thấy kết quả nhóm phụ thuộc **event time**, không phải thời điểm consumer restart.

### 6.4. Giới hạn và rủi ro của mô phỏng

Chương trình **không** có durable checkpoint, server HTTP, Kafka, queue bền, database transaction hoặc restart thật. `Checkpoint` và `Ledger` vẫn còn trong heap khi hàm ném `SimulatedCrash`. Một process bị kill thực sự sẽ mất các biến đó.

Để triển khai at-most-once qua restart cần tối thiểu **nguồn có checkpoint/ACK bền vững và bảo đảm resume từ vị trí đã chốt**. Nếu source commit fail, application phải quyết định lại theo giao thức; không được coi gọi `precommit()` trong RAM là đã commit thật.

Mã cũng giữ toàn bộ source, audit, dedup map và output map trong RAM, phù hợp **bài toán minh họa hữu hạn**. Nó **không** chứng minh pipeline có thể chạy vô hạn mà không vượt bộ nhớ. Trong môi trường thực cần checkpoint, retention, giới hạn buffer, state backend và quy tắc xử lý lỗi riêng.

## 7. At-most-once trong những giao thức nhận dữ liệu

Không thể khẳng định một sản phẩm hay API “là at-most-once” chỉ từ tên gọi. Phải xem **thứ tự ACK và xử lý**, hợp đồng redelivery và cấu hình của consumer.

### 7.1. Broker/log: commit offset trước khi gọi handler

Một thuật toán **minh họa, không phụ thuộc SDK cụ thể**:

```text
for each partition:
    batch = poll()
    commit position past batch and WAIT_FOR_DURABLE_SUCCESS
    if commit failed or outcome unknown:
        DO NOT process batch under assumed at-most-once
        resolve commit status / follow failure policy
    for record in batch:
        parse -> validate -> transform -> sink

Sau crash:
    resume từ vị trí đã commit
```

Tuyến này có rủi ro **mất mọi record chưa xử lý trong batch đã pre-commit**. Việc xử lý `poll` theo partition, quản lý offset và commit có những chi tiết riêng ở mỗi broker; pseudo-code trên chỉ mô tả chiến lược về mặt ngữ nghĩa.

**Không thể đơn giản bật auto-commit rồi gắn nhãn at-most-once.** Auto-commit theo thời gian có thể chạy **sau** khi handler bắt đầu, đôi khi dẫn đến replay; hoặc chạy quá sớm, làm rơi dữ liệu. Cần kiểm tra ứng dụng thực sự xác định và chốt offset theo đúng trình tự nào, source có thể redeliver trong tình huống rebalance hay không, và phía sink có side effect retry độc lập không.

### 7.2. Message queue: ACK trước khi xử lý

Một API queue có thao tác ACK/xóa thông điệp trước khi xử lý:

```text
message = receive()
ack(message)                // chờ xác nhận kết quả nếu hợp đồng hỗ trợ
doBusinessProcessing(message)
```

Nếu crash sau ACK, message có thể biến mất khỏi queue mặc dù chưa ghi kết quả. Nếu `ack` thất bại hoặc timeout, hành vi phải dựa trên hợp đồng queue; **đừng mặc định một lời gọi ACK là thành công**.

Ngược lại, `process → durable sink → ack` có thể gây **redelivery** sau crash trước ACK, dẫn tới at-least-once delivery nếu queue giữ/retry đúng, và cần idempotency ở downstream.

### 7.3. Webhook push: nguồn gửi một lần, không retry

Producer phát một HTTP POST rồi **không gửi lại** nếu network timeout có thể tạo hành vi best-effort/at-most-once attempt ở phía producer. Nhưng:

- Producer chỉ biết đã **gửi yêu cầu**, không biết chắc endpoint đã ghi thành công.
- Endpoint có thể đã xử lý nhưng response thất lạc; nếu một thành phần khác cũng phát lại, hiệu ứng có thể trùng.
- Nếu producer phát **hai message logical khác nhau** từ cùng giao dịch, một lần gửi mỗi message vẫn có thể gây double count.
- Nếu webhook được nhận vào queue RAM và server trả `2xx` trước khi ghi bền, một crash làm mất event dù phía nguồn tin đã được nhận.

Trước khi gọi webhook pipeline “at-most-once”, cần xác định: **producer có retry không, retry theo status nào, eventId có ổn định không, ingress ACK ở mốc nào, có durable inbox hay không**.

### 7.4. At-most-once của nhiệm vụ scheduled job

Một scheduler có thể cố tránh hai task attempt cho cùng `jobId`. Nhưng nếu task chạy một lần rồi crash trước khi ghi hết output, phần dữ liệu còn lại vẫn thiếu. Ngược lại, nếu scheduler chạy lại task nhưng sink dùng idempotent upsert, **số lần chạy task >1** không có nghĩa **hiệu ứng nghiệp vụ >1**.

Đừng dùng cùng một từ “once” cho **task execution**, **record delivery** và **database effect** nếu chưa xác định rõ đối tượng.

## 8. Kết quả nghiệp vụ: có thể thiếu mà vẫn đúng theo delivery guarantee

At-most-once thường được nói đến như một lựa chọn “không trùng bản ghi”. Nhưng trong module DATA_PROCESSING, phép tính còn có các bước khác:

```mermaid
flowchart LR
    S["Nguồn đã chốt"] --> C["ACK/commit sớm"]
    C --> P["Validate/normalize"]
    P --> D["Dedup/event state"]
    D --> F["Filter"]
    F --> J["Join/enrichment"]
    J --> G["Group/window aggregate"]
    G --> K["Sink"]
    C -. "Crash/mất mốc" .-> L["Thiếu record ở mọi bước sau"]
```

**Thiếu một input có thể tác động nhiều chỉ số**:

- `count` giảm một nếu bản bị thiếu có điều kiện góp vào nhóm.
- `sum` giảm theo số tiền của bản bị thiếu, có thể ảnh hưởng chênh lệch doanh thu hoặc chỉ số rủi ro.
- `min/max` có thể sai nếu bản bị thiếu vốn là cực trị.
- `distinctCustomers` có thể giảm nếu đó là lần xuất hiện duy nhất của khách.
- `average` có thể tăng hoặc giảm tùy giá trị thiếu; không chỉ là phép trừ một giá trị khỏi tử số.
- Một event bị thiếu trước **join** có thể làm mất nhiều cặp kết quả nếu join một–nhiều theo hợp đồng.
- Một event bị thiếu trước **window membership** có thể khiến **nhiều cửa sổ** thiếu đồng thời.
- Một revision bị thiếu có thể làm materialized view giữ **state cũ** dù các delivery trước đó đầy đủ.

### 8.1. Lọc không sửa được mất dữ liệu

Không được gộp bốn tình huống sau thành một nhánh “bỏ bản ghi”:

| Tình huống | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **EXCLUDED_BY_RULE** | Event hợp lệ nhưng không thuộc metric | `CANCELLED` không thuộc doanh thu `PAID` |
| **REJECTED** | Handler đã thấy record và xác định sai hợp đồng | `amountVnd=-5` |
| **DUPLICATE** | Handler đã thấy logical event lặp theo key/payload | `T1/E2` được phát hai lần |
| **MISSING_BEFORE_HANDLER** | Không có quyết định vì record bị bỏ qua sau ACK/commit sớm | Offset 5 trong Java demo |

`REJECTED` có `sourceRef/reason` chỉ khi handler thực sự đã xử lý record và ghi dấu vết phù hợp. Một record **chưa từng vào handler** thường không có audit cấp bản ghi. Muốn biết nó thiếu, phải so với **manifest, log nguồn, offset/record count hoặc nguồn tham chiếu độc lập**.

### 8.2. Dedup state cũng có thể bị ảnh hưởng

Giả sử event `E1` hợp lệ được gửi ở offset 5 nhưng mất trước handler. Sau đó producer gửi một delivery mới của **cùng E1** ở offset 10:

1. Consumer at-most-once có thể xử lý offset 10 đúng một lần.
2. Vì dedup state chưa thấy E1 ở offset 5, offset 10 có thể được nhận làm **lần đầu**.
3. Kết quả **có thể được phục hồi một cách tình cờ** nếu producer gửi lại đúng cùng nội dung, nhưng **đây không phải bảo đảm** của at-most-once.
4. Nếu producer **không gửi lại**, hiệu ứng thiếu vĩnh viễn trong phạm vi nguồn đã chốt.
5. Nếu offset 10 mang revision khác, phải dùng quy tắc revision chứ không xem tất cả cùng `eventId` là bản sao.

Không thể dùng việc một kết quả cuối vô tình đúng làm bằng chứng “mọi delivery đã được xử lý”.

### 8.3. Correction/revision còn nguy hiểm hơn append-only

Giả sử một đơn `T1/O9` có chuỗi thay đổi:

```text
revision 1: PAID 100 VND
revision 2: PAID 150 VND
revision 3: CANCELLED
```

Nếu revision 2 bị mất ở một bước at-most-once, nhưng revision 3 vẫn được áp với trạng thái hiện hành và có logic rút đúng đóng góp, trạng thái cuối có thể vẫn là CANCELLED. Tuy nhiên nếu revision 3 bị mất, hệ có thể giữ `PAID 150` mãi dù đơn đã hủy. Nếu revision 2 mang ngày/segment mới và revision 3 cũng phụ thuộc bản này, việc mất revision 2 còn có thể làm **retraction sai nhóm**.

Vì vậy một materialized view chỉ nhận change stream at-most-once thường cần **full snapshot hoặc periodic reconciliation** nếu nghiệp vụ yêu cầu đúng hoàn toàn. Nếu nguồn không thể replay đủ, đôi khi phải dựng lại từ hệ thống bản ghi gốc thay vì “retry event” vốn đã bị xóa.

## 9. Batch, streaming và xử lý phân tán

### 9.1. Batch: pre-commit lô tạo cửa sổ mất lớn

Trong batch ETL, xử lý file 1.000.000 bản ghi theo các chunk 10.000 dòng. Nếu job đánh dấu chunk số 42 “DONE” **trước** khi ghi output, crash sau khi làm 1.000/10.000 dòng có thể làm mất **9.000 dòng** khi scheduler bỏ qua chunk đã đánh dấu.

Để khắc phục khi **không chấp nhận mất dữ liệu**:

- Đặt chunk vào trạng thái `IN_PROGRESS` và chỉ `DONE` sau khi output/manifest đã commit phù hợp.
- Mọi attempt dùng `runId`, `chunkId` và `attemptId`; chỉ một attempt được công bố.
- Chọn output idempotent theo khóa/version hoặc transaction để có thể retry an toàn.
- Đối soát nguồn file manifest, record count, checksum và tổng theo nhóm.
- Nếu job chỉ yêu cầu best-effort, phải ghi rõ **chính sách bỏ chunk khi lỗi**, tỷ lệ thiếu và tác động tới metric.

Một lần chạy batch với các partial từ nhiều partition **không tự đủ** nếu một partial đã được đánh dấu hoàn tất quá sớm rồi thiếu dữ liệu.

### 9.2. Streaming: offset, retention và state dài hạn

Trong streaming liên tục, nguồn có thể không bao giờ kết thúc. Khi tiêu thụ at-most-once:

- ACK/commit sớm có thể làm mất cả event khi worker crash.
- Consumer vẫn cần giới hạn `maxPollRecords`, `inFlightBytes`, queue size và state cardinality.
- Nếu commit cả nhiều partition, phải theo dõi **vector source positions**, không chỉ một offset chung.
- Một số engine/broker có thể redeliver theo những trường hợp cụ thể mặc dù application thiết kế ACK sớm; không tự tuyên bố guarantee mà chưa thử failure/rebalance thật.
- Nếu một event bị thiếu trước window state, engine có thể phát **kết quả thiếu nhưng vẫn đóng cửa sổ** theo watermark; watermark không thể khôi phục dữ liệu chưa từng đến.
- Nếu cần sửa sau đó, phải có **replay/backfill** từ nguồn tin cậy vẫn giữ event, hoặc đường correction/version có thể đối soát.

**At-most-once không biến mất khi bạn dùng window/aggregation framework**. Một streaming engine có thể bảo đảm checkpoint mạnh, nhưng guarantee end-to-end còn phụ thuộc **cấu hình source, sink, effect và việc commit**.

### 9.3. Event time, watermark và sliding windows

Ví dụ cửa sổ 10 phút trượt mỗi 5 phút:

```text
E5.eventTime = 10:07
E5 thuộc:
  [10:00,10:10)
  [10:05,10:15)

E5 bị mất trước handler:
  cả hai window thiếu contribution của E5.
```

Nếu cùng `E5` sau này được gửi lại dưới một logical revision phù hợp, engine phải dùng **event time gốc**, không gán theo thời gian phát lại. Việc cập nhật hai cửa sổ còn phụ thuộc **allowed lateness**, state retention và chính sách retraction/upsert. **Không được tự cộng bản phát lại vào cửa sổ hiện tại** chỉ vì xử lý lúc 10:30.

Đối soát sliding window phải dùng **membership count** chứ không thể áp `sum(window.count)=includedUnique` cho mọi cấu hình. Nếu event bị mất mà lẽ ra thuộc hai cửa sổ, hai đóng góp sẽ cùng thiếu; event duy nhất vẫn chỉ thiếu **một**.

### 9.4. Phân tán: mỗi partition có thể mất những offset khác nhau

Trong một consumer group có ba partition nguồn:

```text
partition p0: checkpoint nextOffset=101
partition p1: checkpoint nextOffset=260
partition p2: checkpoint nextOffset=44
```

Nếu worker của p1 crash sau khi commit offset 260, một số record trước 260 **có thể chưa được xử lý**. Offset vector nói consumer **định tiếp tục từ đâu**, không chứng minh mọi record trước đó đã có hiệu ứng.

Đổi số worker hoặc rebalance:

- Partition có thể chuyển owner, nhưng event bị đánh dấu qua **không tự xuất hiện lại**.
- Nếu source không đủ retention, thậm chí muốn rebuild sau phát hiện thiếu cũng khó.
- Một partition nóng có thể mất nhiều hơn nếu ứng dụng pre-commit batch lớn đúng lúc nó quá tải.
- **Đổi số threads** không sửa được phần dữ liệu đã bị bỏ qua trước handler.
- **Đổi số partitions** cần migration/checkpoint/fencing để tránh cả mất và nhân state khi rescale.

Nếu business key được route theo `(tenantId,orderId)` nhưng kết quả tổng hợp theo `(day,tenantId,segment)`, việc thiếu một order ở upstream sẽ làm các partial downstream thiếu; shuffle/merge **không tạo lại dữ liệu đã mất**.

## 10. Backpressure và at-most-once: hai vấn đề độc lập

Nguồn có thể gửi nhanh hơn processor/sink. Ví dụ:

```text
offeredRate = 12.000 events/s
sinkEquivalentCapacity = 8.000 events/s
backlogGrowth ≈ 4.000 events/s
after 60 seconds ≈ 240.000 events
```

At-most-once **không phải giải pháp tăng năng lực xử lý**. Nó chỉ định nghĩa hành vi khi giao/nhận và retry. Nếu hệ chọn **drop khi queue đầy**, phải nói rõ đây là **load shedding/vi phạm hoặc áp dụng hợp đồng mất mát đã cho phép**, không phải một lợi ích mặc định của at-most-once.

### 10.1. Queue RAM và ACK sớm

```text
source -> consumer ACK ngay -> bounded RAM queue -> worker -> sink
```

Nếu queue đầy và consumer đã ACK, một record không thể enqueue có thể bị mất. Nếu queue nhận được nhưng tiến trình crash, record đang chờ cũng mất. Một `ArrayBlockingQueue` với capacity cố định giúp chống **OOM** nhưng **không cung cấp durability**.

Các phương án:

- Với **best-effort**, có thể drop có thống kê, nhưng phải công bố `droppedRecords`, lý do, nguồn và sai số.
- Với **data bắt buộc**, thay vì ACK sớm, cần durable inbox, nguồn giữ replay và commit sau effect thích hợp; tức phải xem lại guarantee.
- Khi nguồn/broker hỗ trợ giữ backlog, **giảm poll/nhận, giới hạn in-flight**, không đẩy mọi dữ liệu vào RAM.
- Khi sink chậm, dùng batching, partial aggregation, điều tiết concurrency, state store và theo dõi retention; không khẳng định chúng tự mang lại exactly-once.

### 10.2. Không để retry storm giả tạo duplicate

Nếu một bước downstream độc lập retry HTTP/DB write sau timeout, at-most-once delivery từ nguồn **không ngăn side effect bị thực hiện nhiều lần**. Ví dụ database đã nhận lệnh cộng 100, nhưng response bị mất; worker retry lại `UPDATE total=total+100`, có thể cộng 200 dù source chỉ delivered một lần.

Nếu nghiệp vụ cần **at-most-once effect** tại sink, phải dùng **idempotency key, unique constraint, versioned upsert hoặc transaction** ở ranh giới sink; khi không xác định commit status thì kiểm tra/giải quyết theo hợp đồng, không retry phép cộng không idempotent vô hạn.

## 11. Observability: muốn biết mất dữ liệu phải có nguồn đối chiếu

Một hệ at-most-once không có replay có thể thiếu bản ghi **mà handler không có log về nó**. Vì vậy cần quan sát cả **phía nguồn** và **phía nhận**.

| Metric | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `source_records_emitted` | Số record nguồn đã phát trong snapshot/phạm vi | Không phải lúc nào producer cung cấp được |
| `source_checkpoint_next_offset` | Vị trí nguồn dự định tiếp tục | **Không chứng minh** mọi offset trước đó đã xử lý |
| `handler_invocations` | Số lần handler thực sự được gọi | Không bao gồm record mất trước handler |
| `accepted_unique` | Event hợp lệ được nhận và chống trùng | Không bao gồm record chưa từng đến handler |
| `duplicate_deliveries` | Số lần handler nhận lại business event | Bằng 0 không chứng minh đầy đủ |
| `rejected_by_reason` | Record sai hợp đồng được kiểm tra | Không bao gồm record bị bỏ trước validate |
| `sink_committed_count` | Số quyết định/hiệu ứng đã ghi bền vững | Phải phân biệt row count và event count |
| `precommit_to_handler_gap` | Mức lệch giữa cursor đã chốt và handler đã xử lý | Chỉ có ý nghĩa nếu instrumentation đủ an toàn |
| `skipped_source_positions` | Vị trí nguồn không có quyết định tương ứng | Cần manifest/sequence hoặc reconciliation độc lập |
| `queue_drop_count/by_reason` | Dữ liệu bị drop vì quota/capacity | Cần gắn sourceRef và policy nếu có thể |
| `missing_group_count/sum` | Sai lệch so với full recompute | Cần cùng source snapshot/rule version |
| `source_retention_remaining` | Thời gian còn để replay/backfill | Hết retention có thể không sửa được |
| `sink_latency_p95/p99` | Sink có làm tăng rủi ro lỗi sau ACK không | Latency thấp không chứng minh đủ dữ liệu |

### 11.1. Một phương trình dễ gây hiểu sai

Nếu chỉ đối soát **những record đã vào handler**, ta có thể thấy:

```text
handlerInvocations
    = acceptedUnique + duplicate + rejected

11 = 8 + 1 + 2
```

Phương trình **đúng** nhưng **không phát hiện offset 5 bị mất**, vì cả tử số và mẫu đều chỉ chứa 11 record đã xử lý. Để phát hiện khoảng thiếu cần:

```text
sourceSnapshotRecords
    = handlerInvocations + missingBeforeHandler

12 = 11 + 1
```

Trong đời thực, cần xử lý thêm **pending/in-flight**, failed transactions, source retries và join fanout. Không được so `sourceRecords` đã phát đến offset mới với `handlerInvocations` đang chạy dở rồi kết luận thiếu; phải chốt **cùng phạm vi, cùng thời điểm/cutoff và cùng trạng thái cuối**.

### 11.2. Offset liên tục chưa đủ chứng minh không có gap hiệu ứng

Một checkpoint `nextOffset=12` có thể đến từ:

```text
Đường A: đã xử lý đủ offsets 0..11
Đường B: đã pre-commit đủ 0..11,
         nhưng không xử lý offset 5
```

Cả hai cho cùng `nextOffset=12`. **Checkpoint không thay thế manifest kết quả.** Nếu nguồn đã xóa record 5, không có dữ liệu để full recompute từ nguồn đó thì cần nguồn gốc/bản sao lưu độc lập; đôi khi **không thể sửa đầy đủ**.

### 11.3. Lưu chứng cứ mà không tạo lời hứa sai

Có thể ghi log/metric ở các mốc:

```text
DELIVERED(sourceRef)
PRECOMMITTED(sourceRef)
HANDLER_STARTED(sourceRef)
PROCESSED(sourceRef, decision)
SINK_COMMITTED(sourceRef, outputVersion)
```

Nhưng nếu những log này chỉ ở RAM và dùng cùng process có thể crash, sự vắng mặt của log **không phải bằng chứng tuyệt đối**. Muốn đối soát chuẩn cần **nguồn độc lập đủ bền, audit/manifest bền và cách so theo sourceRef/offset vector**. Chi phí này có thể làm mất lợi thế đơn giản của at-most-once; đó là lý do dữ liệu quan trọng thường cần guarantee mạnh hơn.

## 12. Thiết kế hợp đồng kết quả: chọn guarantee theo hậu quả

Trước khi quyết định at-most-once, cần định nghĩa:

| Câu hỏi | Ví dụ câu trả lời phù hợp |
| --- | --- |
| Record là gì? | Một lần đo nhiệt độ; một yêu cầu thay đổi đơn; một giao dịch thanh toán |
| Hậu quả khi mất một record? | Sai số telemetry nhỏ; mất thông báo; sai sổ cái |
| Có thể dựng lại từ hệ thống gốc? | Có snapshot mới, hoặc source log giữ 30 ngày |
| Có chấp nhận bản ghi trùng không? | Có thể dedup theo `(tenantId,eventId)` |
| Có cần đúng thứ tự theo khóa? | Revision của order phải dùng quy tắc phiên bản |
| Có cần state/window nhất quán? | Cửa sổ 5 phút phải chứa đủ event time theo phạm vi chốt |
| Có cần bảo đảm từng bản ghi đều tạo audit? | Có với sự kiện phục vụ tuân thủ |
| Ai là nguồn sự thật? | Ledger gốc, immutable event log, hoặc snapshot định kỳ |
| Có ngưỡng sai số? | Tối đa 0,1% mẫu telemetry, nhưng không được mất giao dịch tiền |
| SLA phục hồi? | Rebuild được trong 1 giờ từ source snapshot bền |

Một **quyết định kỹ thuật có thể hợp lý** là dùng at-most-once cho **bản tin làm mới giao diện** vì snapshot mới thay thế snapshot cũ, nhưng sử dụng **at-least-once delivery + idempotent sink** cho **giao dịch cần đối soát**. Cùng một ứng dụng có thể dùng hai guarantee khác nhau ở **hai kênh dữ liệu**, miễn hợp đồng và metric không bị lẫn.

### 12.1. At-most-once không cần thiết cho một số bài toán mới nhất

Với dashboard chỉ cần `latest temperature`, nếu bản 10:00:00 bị thiếu nhưng bản 10:00:01 còn, hệ vẫn có thể phục vụ nhu cầu theo dõi. Tuy nhiên, giải pháp **last-write-wins** cần định nghĩa dựa trên **event version/time và quy tắc xung đột**; không được chọn tùy tiện “thread hoàn tất cuối” khi dữ liệu đến lệch.

Nếu dashboard cần **số mẫu vượt ngưỡng trong ngày**, việc mất mẫu có thể gây sai count. Cùng là telemetry nhưng **metric khác nhau dẫn đến guarantee phù hợp khác nhau**.

### 12.2. Cách tăng guarantee khi phát hiện yêu cầu mạnh hơn

Nếu bắt đầu từ một pipeline best-effort, có thể thay đổi từng ranh giới:

1. **Nguồn bền vững:** giữ event log/inbox đủ lâu để replay trong phạm vi SLA.
2. **ACK sau mốc an toàn:** không chốt tiến độ trước khi hiệu ứng được giữ bền vững hoặc có cách phát lại.
3. **Business identity:** chọn khóa dedup/version đúng; phân biệt duplicate với revision.
4. **State/sink:** transaction hoặc idempotent upsert/changelog; khóa output có version.
5. **Reconciliation:** định kỳ đối chiếu với nguồn độc lập trên cùng snapshot/offset/rule version.
6. **Late/correction path:** sửa lại nhóm và cửa sổ đã phát, hoặc backfill theo chính sách.
7. **Failure injection:** thử crash ở từng mốc trước khi tuyên bố guarantee đã đạt.

**Không chỉ đổi nhãn trong cấu hình** từ at-most-once sang exactly-once. Nếu sink chỉ hỗ trợ phép cộng không idempotent, consumer commit sau sink vẫn có cửa sổ retry sinh hiệu ứng trùng.

## 13. Kiểm thử bảo đảm at-most-once đúng phạm vi

Một test chỉ chạy happy path không phát hiện sự khác nhau giữa at-most-once và at-least-once, vì cả hai có thể xử lý đủ dữ liệu khi không có lỗi. Cần **tiêm lỗi tại chính ranh giới commit/handler/sink**.

### 13.1. Ma trận lỗi

| Vị trí tiêm lỗi | Kỳ vọng của một tuyến at-most-once pre-commit hợp lệ | Điều phải kiểm tra |
| --- | --- | --- |
| Trước khi source commit thành công | Không xử lý như đã commit khi trạng thái chưa rõ | Không giả định offset đã tiến |
| **Ngay sau pre-commit, trước handler** | Record có thể thiếu, không được redeliver qua cursor đã chốt | Không có handler invocation; có gap so với nguồn |
| Sau parse, trước state update | Record có thể thiếu hiệu ứng | Audit/ledger đối soát với source |
| Sau state RAM update, trước state snapshot | State có thể mất sau restart | Checkpoint và source cursor lệch nhau |
| Sau sink commit, trước ứng dụng nhận response | Hiệu ứng có thể đã tồn tại dù response thất lạc | Không phát lại phép cộng không idempotent |
| Sau source pre-commit nguyên batch, giữa batch | Đuôi batch chưa xử lý có thể mất | Tính đúng số offset thiếu |
| Source commit timeout không rõ kết quả | Chưa thể khẳng định tiến độ | Không tự chọn diễn giải theo ý muốn |
| Executor queue đầy sau ACK | Event có thể bị bỏ nếu không có đường giữ khác | Metric drop/ACK contract |
| Worker rebalance và owner cũ vẫn chạy | Có nguy cơ vi phạm một lần ở tầng xử lý | Fencing và giao thức ownership |
| Producer gửi hai source records cho cùng event | Transport có thể giao mỗi record một lần | Dedup business key riêng |
| Sink có retry sau timeout | Có thể trùng side effect | Sink idempotency/transaction |
| Watermark đóng window khi event thiếu | Window có thể thiếu dữ liệu mà vẫn phát final | Source completeness/late/backfill |

### 13.2. Kiểm tra không xử lý lại và kiểm tra không mất là hai test khác nhau

**Test không xử lý lại** trong mô phỏng:

```java
Set<Integer> uniqueHandledOffsets = new HashSet<>(
    ledger.handledOffsets
);
if (uniqueHandledOffsets.size()
        != ledger.handledOffsets.size()) {
    throw new AssertionError("SOURCE_OFFSET_HANDLED_TWICE");
}
```

**Test đầy đủ** lại đòi hỏi tập nguồn:

```java
Set<Integer> missing = IntStream.range(0, source.size())
    .boxed()
    .collect(java.util.stream.Collectors.toSet());
missing.removeAll(ledger.handledOffsets);

// Trong demo cố tình tiêm crash ở offset 5:
if (!missing.equals(Set.of(5))) {
    throw new AssertionError("UNEXPECTED_SOURCE_GAP");
}
```

Hai đoạn này là **ý tưởng kiểm chứng trên List hữu hạn**: với broker/cluster thật, việc biết tập offset cần xử lý, trạng thái in-flight, cutoff của từng partition và cách ghi outcome bền vững phức tạp hơn.

### 13.3. Golden dataset để tránh self-consistency giả

Một pipeline có thể tự kiểm:

```text
handled = accepted + duplicate + rejected
```

và vẫn **không phát hiện thiếu trước handler**. Tối thiểu nên có một trong các điểm chuẩn độc lập:

- Snapshot/source manifest chứa danh tính source records và checksum;
- Bảng transaction gốc hoặc hệ thống bản ghi chuẩn;
- Immutable log còn giữ đúng phạm vi và version;
- Full recompute bằng code/SQL kiểm chứng khác nhánh xử lý thường ngày.

Nên so **hợp business event keys**, state cuối, số nhóm, `count`, `sum`, trạng thái revision và watermark/window version, không chỉ nhìn tổng tiền. Chỉ số tổng khớp có thể do lỗi thiếu và lỗi trùng bù trừ nhau.

### 13.4. Tiêu chí PASS/FAIL phải theo hợp đồng, không chỉ theo tên

Trong ví dụ Java:

```text
NO_REPROCESSING=PASS
COMPLETENESS=FAIL_EXPECTED
```

Nếu hợp đồng là **best-effort at-most-once delivery**, tình huống này có thể nằm trong giới hạn chấp nhận được, miễn người vận hành nhận biết và có `loss budget`. Nếu hợp đồng là **không được mất thanh toán**, đây là **FAIL nghiệp vụ**, dù test “không xử lý lại” pass.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “At-most-once = mọi event đúng một lần” | Có thể **0 lần** | Không quá một lần delivery trong phạm vi |
| “Không có duplicate nghĩa là chính xác” | Event có thể bị thiếu trước handler | Cần completeness/reconciliation |
| “Gọi ACK là đã commit” | ACK có thể thất bại/timeout | Chờ xác nhận bền vững theo API |
| “Auto-commit luôn at-most-once” | Thời điểm commit có thể trước/sau processing | Kiểm tra cơ chế và thử crash thật |
| “ACK sớm không làm mất dữ liệu” | Crash giữa ACK và sink | At-most-once chấp nhận khả năng mất |
| “Commit offset đủ chứng minh mọi record đã xử lý” | Offset là tiến độ, không phải outcome manifest | So source positions với handler/sink evidence |
| “Một partition offset = một eventId” | Source position khác business identity | Giữ cả hai khóa |
| “Không source redelivery thì sink không thể double count” | Worker có thể retry side effect | Idempotent sink/transaction |
| “Cứ dùng `HashSet` RAM là đủ dedup” | Restart làm mất set | State bền vững nếu cần guarantee qua crash |
| “Queue hữu hạn nên không mất” | Queue RAM crash hoặc drop khi đầy | ACK contract, durable inbox hoặc loss policy |
| “Thêm threads/partitions chữa mất event” | Sự kiện đã bị pre-commit bỏ qua | Thay guarantee/replay, xử lý bottleneck |
| “Watermark có nghĩa mọi event cũ đã đến” | Watermark là tín hiệu tiến độ có giả định | Late-event/backfill và completeness |
| “`CANCELLED` là record mất” | Nó đã được xử lý nhưng không thuộc chỉ số PAID | Phân biệt excluded với missing |
| “Tất cả source duplicates đều là redelivery” | Nguồn có thể phát nhiều bản độc lập | Dedup theo logical ID, revision policy |
| “At-most-once phù hợp mọi dữ liệu để có latency thấp” | Mất event tài chính/audit có hậu quả lớn | Chọn theo yêu cầu nghiệp vụ |
| “Sum khớp thì mọi nhóm đúng” | Sai khác nhóm có thể triệt tiêu | So union GroupKey + count/sum |
| “Có thể sửa mất mát sau khi nguồn hết retention” | Không còn record để xây lại | Lưu nguồn gốc/backup theo yêu cầu |

## 15. Bài tập vận dụng

**Bài 1 — Ngữ nghĩa.** Với một record `m`, hãy giải thích vì sao `deliveryAttempts(m)=0` vẫn phù hợp at-most-once. Nếu hệ xử lý đủ mọi record đúng một lần thì có thể gọi là at-most-once không? Những điều kiện nào khiến yêu cầu thứ hai mạnh hơn?

**Bài 2 — Thứ tự ACK.** Xét ba bước `commit offset → xử lý dữ liệu → ghi sink`. Nếu crash sau commit mà trước handler, điều gì xảy ra khi consumer khởi động lại? Hãy so với `ghi sink → commit offset` khi crash ở giữa.

**Bài 3 — Batch pre-commit.** Consumer poll `[100,150)`, commit nextOffset 150, xử lý thành công 100..119 rồi crash ở 120. Nếu không replay, bao nhiêu record không có hiệu ứng? Tại sao pre-commit từng record có thể thu hẹp phạm vi mất nhưng không loại bỏ hoàn toàn?

**Bài 4 — Số liệu Java.** Với 12 records của ví dụ, sau crash tại offset 5: có bao nhiêu handler invocations, accepted unique, duplicate, rejected, included và excluded? Tổng doanh thu còn bao nhiêu? Tại sao `nextCommittedExclusive=12` không chứng minh đầy đủ?

**Bài 5 — Dedup khác delivery.** Hai offset khác nhau mang `T1/E2`, cùng amount và cùng `Instant` nhưng khác cách viết timestamp. At-most-once theo **offset** có cho phép handler nhận cả hai không? Vì sao phải có business dedup?

**Bài 6 — Lỗi dữ liệu hay dữ liệu thiếu?** Phân loại: (a) `CANCELLED` hợp lệ, (b) amount âm, (c) delivery trùng event key/nội dung, (d) một source offset bị bỏ sau pre-commit. Trường hợp nào không có audit cấp handler nếu không có nguồn đối chiếu?

**Bài 7 — Sink retry.** Một event có ID E7 được consumer xử lý một lần; lệnh `UPDATE revenue=revenue+75` thực sự commit nhưng client timeout, sau đó ứng dụng retry lệnh. Kết quả có thể sai thế nào? At-most-once source delivery có bảo vệ được sink không?

**Bài 8 — Hai cửa sổ.** Một event E5 thuộc hai sliding windows `[10:00,10:10)` và `[10:05,10:15)`. Nó bị mất ở chặng source trước handler. Đối soát nên báo thiếu bao nhiêu **logical event** và bao nhiêu **window membership**?

**Bài 9 — Backpressure.** Nguồn 12.000 event/s, sink chỉ hoàn tất tương đương 8.000 event/s. Sau 60 giây backlog tăng khoảng bao nhiêu nếu không điều tiết? Tại sao chuyển sang at-most-once và drop khi queue đầy không phải một cách nâng sink capacity?

**Bài 10 — Đúng phạm vi.** Một topic có partition p0 đã pre-commit nextOffset 100, p1 nextOffset 250. Có thể dùng một con số `250` làm “đã xử lý đủ đến đây” cho cả topic không? Hãy nêu các metadata cần giữ để biết đâu là bằng chứng tiến độ và đâu là bằng chứng kết quả.

**Bài 11 — Hai loại metric.** Cùng telemetry nhiệt độ được dùng (a) hiển thị giá trị mới nhất, (b) đếm chính xác số lần vượt ngưỡng. Nếu được phép bỏ một số mẫu, guarantee phù hợp có nhất thiết giống nhau không? Giải thích.

**Bài 12 — Tăng guarantee.** Hệ đang ACK webhook ngay sau khi đưa payload vào RAM, worker cập nhật tổng doanh thu bằng `total=total+amount`. Hãy đề xuất một kế hoạch thay đổi để giảm mất/trùng dữ liệu khi crash, bao gồm nơi ghi bền, source replay, idempotency và đối soát.

**Bài 13 — Crash sau ghi sink.** Consumer đã pre-commit, sink ghi thành công nhưng response bị mất. Tại sao không thể suy luận “sink thất bại” chỉ từ timeout? Nếu không biết hiệu ứng đã áp hay chưa, giải pháp an toàn cho dữ liệu tài chính là gì?

**Bài 14 — Đối soát độc lập.** Source manifest có 1.000 event hợp lệ, handler thấy 990 event và phương trình `handled=accepted+duplicate+rejected` hoàn toàn khớp. Có thể tuyên bố pipeline đã xử lý đủ không? Cần thêm điều kiện gì trước khi báo thiếu 10 event một cách chắc chắn?

**Bài 15 — Lỗi state revision.** Changelog một đơn có rev1 PAID 100, rev2 PAID 150, rev3 CANCELLED. Nếu rev3 bị mất do at-most-once, state còn lại có thể sai ra sao? Tại sao full snapshot/reconciliation có thể cần thiết dù số duplicate bằng 0?

**Gợi ý tự đối chiếu:**

1. At-most-once cho phép **0 hoặc 1**, yêu cầu “đúng một lần” còn đòi **không mất**.
2. Pre-commit có thể mất hiệu ứng; commit sau sink có thể redelivery nếu crash trước ACK, cần idempotency.
3. **30 record** (offsets 120..149) chưa xử lý; commit mỗi record vẫn có cửa sổ mất sau ACK.
4. **11 handled, 8 accepted, 1 duplicate, 2 rejected, 7 included, 1 excluded, tổng 670 VND**; checkpoint cuối không có chứng cứ handler đã chạy offset 5.
5. Hai **source records khác nhau** đều có thể được delivered một lần; business dedup ngăn cộng E2 hai lần.
6. (a) EXCLUDED, (b) REJECTED, (c) DUPLICATE, (d) MISSING_BEFORE_HANDLER; (d) có thể không có audit cấp handler.
7. Có thể cộng **150 thay vì 75 VND**; nguồn không redeliver không ngăn retry side effect.
8. **1 logical event, 2 memberships** bị thiếu.
9. **240.000 event backlog**; drop làm thay đổi mức mất mát, không tăng throughput sink.
10. Cần offset/checkpoint **theo partition**, source snapshot và sink/state outcome evidence.
11. Latest display có thể best-effort, exact threshold count cần dữ liệu đủ hơn.
12. Durable inbox/log trước ACK, nguồn có replay, checkpoint đúng, dedup/idempotent sink và full reconciliation.
13. Timeout không chứng minh commit thất bại; truy vấn trạng thái/khóa idempotency hoặc transaction, không cộng mù.
14. Chưa đủ; cần **cùng source scope/cutoff, xử lý hết in-flight, so manifest/offset/ID**.
15. Có thể giữ **PAID 150** dù đơn đã CANCELLED; đối soát latest state từ nguồn bền vững.

## 16. Checklist trước khi chọn at-most-once

| Kiểm tra | Câu trả lời mong muốn trước triển khai |
| --- | --- |
| **Đơn vị guarantee** | Source record, handler invocation hay side effect được mô tả rõ |
| **Ranh giới ACK/commit** | Có sơ đồ trước/sau xử lý và bằng chứng success |
| **Mức mất chấp nhận được** | Có loss budget/SLO hoặc xác nhận không được mất |
| **Record quan trọng** | Không áp best-effort cho sổ cái/audit bắt buộc nếu không có cơ chế phục hồi |
| **Nguồn tin cậy để đối soát** | Có manifest/log/snapshot độc lập nếu cần phát hiện thiếu |
| **Định danh sự kiện** | Phân biệt source offset, delivery attempt, business event key |
| **Cách xử lý duplicate nguồn** | Có dedup/version policy không phụ thuộc transport |
| **Hạ tầng lỗi** | Có thử crash trước/sau ACK, sink write, rebalance và retry |
| **Hàng đợi và tài nguyên** | Bounded records/bytes, backpressure, drop policy minh bạch |
| **Window/late data** | Event-time state, watermark, correction/backfill nếu cần |
| **Phân vùng/offset** | Có vector tiến độ, partition ownership và quy tắc rescale |
| **Output semantics** | Snapshot/upsert/delta có version; không cộng lại khi downstream retry |
| **Báo cáo kết quả** | Tách `NO_REPROCESSING`, `COMPLETENESS` và `BUSINESS_RECONCILIATION` |

### Ghi nhớ

- **At-most-once là “không quá một lần” tại một ranh giới được xác định**, nên thông điệp có thể được giao **0 lần**. Đây không phải lời hứa **mọi event đều xuất hiện trong kết quả**.
- **Commit/ACK trước xử lý** có thể tránh redelivery nhưng tạo cửa sổ **mất dữ liệu khi crash**, đặc biệt nếu pre-commit cả một batch. Commit/ACK sau khi sink ghi bền thường cho phép retry và cần idempotency.
- **At-most-once delivery khác at-most-once business effect**: producer có thể phát hai source records cho cùng giao dịch, ứng dụng có thể retry sink, và revision/correction phải dùng state/identity riêng.
- Với **batch, streaming, phân tán, join và cửa sổ thời gian**, một record thiếu có thể làm sai nhiều group/window, kể cả khi mọi phương trình chỉ tính từ **handler inputs** vẫn khớp. Muốn biết đủ hay thiếu phải đối chiếu **cùng source snapshot/offset vector/ruleVersion**.
- **Chọn guarantee theo hậu quả mất bản ghi**: at-most-once có thể phù hợp dữ liệu best-effort, còn dữ liệu tài chính hoặc audit bắt buộc thường cần replay, durable state/sink, idempotency và đối soát mạnh hơn.
