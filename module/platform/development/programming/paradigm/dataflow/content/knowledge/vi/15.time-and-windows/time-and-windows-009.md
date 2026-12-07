# Dữ liệu đến muộn và thời gian chấp nhận trễ

> **Ý chính:** Trong xử lý luồng, sự kiện có thể đến sau thời điểm nó thực sự xảy ra. Nếu gom cửa sổ theo event time, một sự kiện đến muộn vẫn có thể thuộc về cửa sổ đã phát kết quả. Watermark giúp runtime ước lượng tiến độ thời gian sự kiện; allowed lateness quy định hệ thống giữ state cửa sổ thêm bao lâu để tiếp nhận và cập nhật dữ liệu trễ. Hai khái niệm này giúp cân bằng độ chính xác, độ trễ kết quả và chi phí lưu trạng thái.

Bài học thuộc chương **Thời gian và cửa sổ** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối dữ liệu đến muộn với đồ thị dataflow, pipeline, lập lịch, ghép luồng, backpressure và xử lý phân tán. Trọng tâm là phân biệt event time với processing time, hiểu vòng đời window, chọn chính sách cho late event và thiết kế kết quả có thể được hiệu chỉnh an toàn.

## 1. Vì sao sự kiện đến muộn?

Một sự kiện thường có ít nhất hai mốc thời gian quan trọng:

- **Event time:** thời điểm sự việc thực sự xảy ra theo timestamp của sự kiện.
- **Processing time:** thời điểm hệ thống xử lý sự kiện.

Ví dụ một thiết bị ghi nhận nhiệt độ lúc 10:03:12 nhưng bị mất kết nối mạng. Thiết bị gửi dữ liệu trở lại lúc 10:06:40. Event time vẫn là 10:03:12, trong khi processing time gần 10:06:40.

~~~text
10:03:12  Thiết bị đo nhiệt độ
    |
    |  mất kết nối / retry / mạng chậm
    |
10:06:40  Sự kiện đến hệ thống xử lý
~~~

Các nguyên nhân phổ biến:

- Mạng chập chờn, thiết bị offline hoặc gửi theo đợt.
- Producer retry sau timeout.
- Nhiều partition có tốc độ phát khác nhau.
- Hệ thống nguồn có đồng hồ lệch hoặc timestamp được tạo ở nhiều nơi.
- Consumer bị quá tải, queue tăng và xử lý chậm.
- Message broker giao lại message hoặc thứ tự sự kiện không được bảo đảm toàn cục.

Dữ liệu đến muộn không nhất thiết là dữ liệu sai. Một giao dịch phát sinh lúc 10:03 nhưng đến lúc 10:06 vẫn có thể cần được tính vào báo cáo của khoảng 10:00–10:05.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao event time và processing time có thể khác nhau.
2. Mô tả vai trò của watermark trong việc xác định tiến độ event time.
3. Phân biệt sự kiện đến trễ, sự kiện nằm trong allowed lateness và sự kiện quá hạn.
4. Chọn chính sách drop, side output, cập nhật kết quả hoặc chạy correction batch.
5. Quản lý state/window retention để cân bằng độ chính xác và bộ nhớ.
6. Thiết kế sink hỗ trợ upsert/retraction, deduplication và replay.

## 2. Ví dụ window event time

Giả sử hệ thống tính tổng doanh thu theo cửa sổ 5 phút:

- Window A: [10:00, 10:05)
- Window B: [10:05, 10:10)
- Window C: [10:10, 10:15)

Ký hiệu khoảng nửa mở nghĩa là thời điểm bắt đầu được tính vào window, còn thời điểm kết thúc thuộc window tiếp theo.

Một giao dịch có event time 10:03:00 thuộc Window A, dù hệ thống nhận nó lúc 10:06:00.

~~~mermaid
flowchart LR
    E["Event time 10:03"] --> W["Window A<br/>10:00–10:05"]
    P["Processing time 10:06"] --> L["Event đến muộn"]
    L --> W
    W --> R["Cập nhật tổng doanh thu"]
~~~

Nếu hệ thống dùng processing time để gán window, giao dịch có thể bị tính vào khoảng 10:05–10:10. Nếu dùng event time, giao dịch vẫn thuộc 10:00–10:05 và có thể yêu cầu cập nhật kết quả đã phát.

Đây là lý do phải xác định rõ loại timestamp dùng để gán window. Không nên trộn event time và processing time trong cùng phép tổng hợp mà không có quy tắc.

## 3. Watermark: ước lượng tiến độ event time

Watermark là một tín hiệu tiến độ do runtime hoặc pipeline tạo ra. Watermark tại thời điểm 10:05 thể hiện runtime tin rằng phần lớn sự kiện có event time nhỏ hơn 10:05 đã được quan sát.

Watermark hỗ trợ runtime quyết định:

- Khi nào window có thể phát kết quả ban đầu.
- Khi nào state của window có thể được dọn.
- Khi nào một event được xem là đến muộn.
- Khi nào một event quá muộn theo chính sách hiện tại.

**Watermark không phải bằng chứng tuyệt đối rằng sẽ không còn event cũ đến.** Một producer có thể offline lâu hơn dự kiến, message có thể được replay hoặc một partition có thể bị chậm.

### 3.1. Watermark khác processing time

Processing time là đồng hồ tại nơi operator chạy. Watermark là ước lượng về tiến độ event time.

Ví dụ:

| Thời điểm | Sự kiện |
| --- | --- |
| 10:03 | Event có event time 10:03 được tạo |
| 10:05 | Runtime nhận các event mới và watermark tiến tới 10:05 |
| 10:06 | Event cũ có event time 10:03 mới đến |
| 10:08 | Watermark có thể đã tiến xa hơn tùy nguồn và chính sách |

Watermark có thể tiến chậm hơn processing time nếu một nguồn/partition chưa phát dữ liệu mới. Một runtime có thể dùng chiến lược phát hiện nguồn idle để tránh một partition không hoạt động giữ watermark toàn cục đứng yên; khi nguồn quay lại, event cũ vẫn cần được xử lý theo late-data policy.

### 3.2. Watermark toàn cục và partition chậm

Trong pipeline phân tán, mỗi partition có thể có tiến độ event time khác nhau. Một cách tổng hợp thường gặp là watermark toàn cục bị chi phối bởi partition có watermark nhỏ nhất:

\[
W_{\text{global}} = \min(W_1,W_2,\ldots,W_n).
\]

Ví dụ:

| Partition | Watermark |
| --- | --- |
| P0 | 10:12 |
| P1 | 10:10 |
| P2 | 10:14 |

Watermark toàn cục là 10:10 theo quy tắc min. P1 đang chậm và có thể khiến các window chưa đóng dù P0/P2 đã tiến xa hơn.

Đánh dấu partition idle có thể giúp tiến độ tiếp tục, nhưng có đánh đổi: khi partition hoạt động trở lại và phát event cũ, chúng có thể trở thành late events. Vì vậy, idle detection phải đi cùng chính sách xử lý dữ liệu trễ.

## 4. Allowed lateness là gì?

**Allowed lateness** là khoảng trễ bổ sung mà hệ thống chấp nhận sau khi watermark đã đi qua thời điểm kết thúc window. Trong khoảng này, state của window vẫn được giữ để sự kiện đến muộn có thể cập nhật kết quả.

Ví dụ:

- Window A kết thúc lúc 10:05.
- Watermark đã vượt 10:05, nên kết quả ban đầu của window có thể được phát.
- Allowed lateness là 2 phút.
- Runtime tiếp tục giữ state cho đến khi watermark vượt ngưỡng dọn state tương ứng với 10:07, theo quy tắc cụ thể của engine.

~~~mermaid
flowchart LR
    A["Window end<br/>10:05"] --> B["Watermark qua 10:05"]
    B --> C["Phát kết quả ban đầu"]
    C --> D["Giữ state trong allowed lateness"]
    D --> E["Watermark qua ngưỡng cleanup"]
    E --> F["Dọn state window"]
~~~

Trong khoảng allowed lateness, event có event time thuộc window cũ có thể được chấp nhận và làm thay đổi kết quả. Sau khi state đã được dọn, event đến muộn thường phải bị drop, chuyển sang side output hoặc xử lý bằng một luồng correction riêng.

Chi tiết mốc cleanup và điều kiện so sánh tại đúng ranh giới có thể khác giữa các engine. Khi triển khai, cần đọc hợp đồng của runtime đang dùng thay vì giả định mọi engine có semantics giống nhau.

### 4.1. Allowed lateness không phải thời gian chờ cố định theo đồng hồ máy

Allowed lateness thường gắn với tiến độ watermark và vòng đời window, không đơn giản là “đợi thêm đúng hai phút trên processing clock”. Nếu watermark đứng yên, state có thể được giữ lâu hơn thời gian thực; nếu watermark tiến nhanh, window có thể được dọn sớm theo event-time progress.

Cần phân biệt:

- **Window duration:** độ dài khoảng event time được tổng hợp.
- **Allowed lateness:** khoảng event-time progress cho phép cập nhật sau khi window kết thúc.
- **Processing delay:** thời gian thực tế từ khi event đến đến khi kết quả được phát.
- **State retention/TTL:** thời gian hoặc điều kiện giữ state trong storage/runtime.

## 5. Phân loại event đúng hạn, trễ và quá hạn

Một cách tư duy tổng quát:

1. Event đến khi watermark chưa vượt window end: event đến trước khi window được xem là trễ.
2. Watermark đã vượt window end nhưng window vẫn trong allowed lateness: event late nhưng còn được chấp nhận.
3. Watermark đã vượt ngưỡng cleanup và state đã hết vòng đời: event quá hạn theo chính sách window hiện tại.

Ví dụ window [10:00, 10:05), allowed lateness 2 phút:

| Tình huống | Event time | Lúc đến | Watermark lúc đến | Xử lý khái niệm |
| --- | --- | --- | --- | --- |
| Đúng hạn | 10:03 | 10:04 | 10:02 | Đưa vào window bình thường |
| Đến trễ, còn state | 10:03 | 10:06 | 10:05:30 | Có thể cập nhật window |
| Quá hạn | 10:03 | 10:10 | 10:08 | State có thể đã bị dọn; áp dụng late-data policy |

Bảng chỉ minh họa logic. Điều kiện biên chính xác phụ thuộc engine, timestamp window và cách engine định nghĩa watermark/cleanup.

### 5.1. Timestamp không hợp lệ

Không phải mọi event có timestamp cũ đều là late event hợp lệ. Có thể là:

- Timestamp bị lỗi format hoặc sai timezone.
- Đồng hồ producer chạy sai.
- Timestamp nằm quá xa trong tương lai.
- Timestamp bị sửa do dữ liệu replay.
- Timestamp không thuộc miền thời gian nghiệp vụ.

Nên kiểm tra timestamp khi ingest, ghi rõ timezone (thường chuẩn hóa UTC), lưu cả event time và ingestion time, đồng thời đặt giới hạn cho timestamp quá cũ/quá tương lai. Nếu sửa timestamp, phải lưu dấu vết để giải thích kết quả.

## 6. Chính sách xử lý dữ liệu đến muộn

Không có một chính sách đúng cho mọi hệ thống. Lựa chọn phụ thuộc vào việc dữ liệu có bắt buộc đầy đủ, kết quả có được phép thay đổi và downstream có hỗ trợ correction hay không.

| Chính sách | Hành vi | Phù hợp khi | Đánh đổi |
| --- | --- | --- | --- |
| **Drop** | Bỏ event quá hạn | Dashboard gần realtime, dữ liệu cũ ít giá trị | Kết quả có thể thiếu |
| **Side output** | Đưa event trễ sang luồng riêng | Cần audit hoặc xử lý ngoại lệ | Cần vận hành thêm một pipeline |
| **Late update** | Cập nhật lại kết quả window | Dashboard chấp nhận kết quả thay đổi | Downstream phải hỗ trợ update |
| **Retraction/correction** | Phát điều chỉnh cho kết quả đã phát | Hệ thống cần phản ánh thay đổi một cách tường minh | Consumer phải hiểu retract/correction |
| **Backfill batch** | Lưu event rồi tính lại lịch sử | Báo cáo cuối cùng cần độ chính xác cao | Kết quả cuối có độ trễ lớn hơn |

### 6.1. Drop

Drop đơn giản và giới hạn state. Tuy nhiên cần đếm số event bị drop, ghi lý do và có ngưỡng cảnh báo. Nếu không quan sát, hệ thống có thể âm thầm tạo báo cáo thiếu.

### 6.2. Side output

Side output tách event trễ khỏi đường xử lý chính. Luồng này có thể lưu vào durable storage, gửi cảnh báo hoặc chạy correction job. Nên giữ event ID, event time, ingestion time, window dự kiến và watermark tại thời điểm phân loại để phục vụ điều tra.

### 6.3. Late update

Nếu engine hỗ trợ update window, event trễ có thể làm thay đổi tổng hợp đã phát trước đó.

Ví dụ tổng doanh thu ban đầu của cửa hàng S là 12 triệu. Một giao dịch 2 triệu đến muộn trong allowed lateness, kết quả mới là 14 triệu. Sink cần biết đây là phiên bản mới của cùng window, không phải một khoản 14 triệu khác cần cộng thêm vào 12 triệu.

Có thể dùng khóa ổn định như (storeId, windowStart, windowEnd) và ghi bằng upsert với version/revision tăng dần.

### 6.4. Retraction và correction

Một số phép tổng hợp có thể cần rút lại kết quả trước đó rồi phát kết quả mới. Ví dụ một event bị gán nhầm window ban đầu, sau khi nhận timestamp đúng thì phải giảm tổng ở window cũ và tăng tổng ở window mới.

Downstream phải hỗ trợ một trong các cách:

- Upsert snapshot mới nhất.
- Nhận delta âm/dương có event ID.
- Nhận cặp retract + add.
- Lưu revision và chọn revision mới nhất.

Nếu sink chỉ append mọi kết quả mà không có semantics correction, late update có thể làm tổng bị cộng hai lần.

## 7. Ví dụ theo dõi một window

Giả sử tính số giao dịch theo cửa sổ 5 phút [10:00, 10:05), allowed lateness 2 phút.

| Processing time | Event time | Nội dung | Watermark | Kết quả |
| --- | --- | --- | --- | --- |
| 10:01 | 10:01 | Giao dịch A | 10:00:30 | Count = 1 |
| 10:04 | 10:04 | Giao dịch B | 10:03 | Count = 2 |
| 10:05:30 | — | Chưa có event mới | 10:05:10 | Có thể phát kết quả ban đầu = 2 |
| 10:06 | 10:03 | Giao dịch C đến muộn | 10:05:20 | Còn allowed lateness; count = 3 |
| 10:08:10 | — | Watermark tiến tiếp | 10:07:05 | Window có thể hết hạn và dọn state |

Watermark và cleanup time trong ví dụ là giả định minh họa. Engine có thể dùng mốc cuối window, timestamp lớn nhất hợp lệ hoặc quy tắc riêng để quyết định thời điểm phát và dọn state.

Điểm cần nhớ là kết quả đã phát lúc 10:05:30 không nhất thiết là kết quả cuối cùng. Nếu downstream nhận late update, phải có cách ghi đè hoặc hiệu chỉnh kết quả cũ.

## 8. Chọn allowed lateness như thế nào?

Allowed lateness quá ngắn làm tăng số event bị drop hoặc phải correction bằng batch. Allowed lateness quá dài làm state tồn tại lâu, tăng bộ nhớ và chi phí checkpoint.

Nên chọn dựa trên dữ liệu đo được:

1. Đo phân phối độ trễ từ event time đến ingestion time.
2. Tách độ trễ do thiết bị, network, broker và consumer.
3. Xem p95/p99 và các trường hợp cực đại có ý nghĩa nghiệp vụ.
4. Xác định mức thiếu dữ liệu có thể chấp nhận cho kết quả realtime.
5. Tính số window và số key phải giữ đồng thời.
6. Đặt giới hạn state và phương án khi vượt ngân sách.
7. Theo dõi late-event rate sau khi triển khai và điều chỉnh có kiểm soát.

Ví dụ, nếu 99% event đến trong vòng 45 giây nhưng 1% có thể đến sau 20 phút, chọn allowed lateness 60 giây giúp phần lớn event được cập nhật realtime; nhóm đến rất muộn có thể được đưa sang side output và batch correction. Đây là lựa chọn theo SLA, không phải quy tắc phổ quát.

### 8.1. Ước lượng state retention

Một ước lượng sơ bộ:

\[
N_{\text{active windows}} \approx
\text{window creation rate} \times
\text{retention duration}.
\]

Nếu mỗi giây tạo 100 window-key combinations và state được giữ trung bình 120 giây, có khoảng 12.000 tổ hợp window-key đang hoạt động, chưa tính window overlap, skew, metadata và bản sao state.

Nếu dùng sliding window, một event có thể thuộc nhiều window. Số state thực tế có thể cao hơn đáng kể. Phải đo state size theo key/window và kiểm tra high-water mark.

## 9. State cleanup, TTL và checkpoint

Khi window hết allowed lateness, runtime có thể dọn state. Nếu không dọn:

- State tăng theo thời gian.
- Checkpoint lớn và chậm hơn.
- Recovery lâu hơn.
- Storage/state backend tốn tài nguyên.
- Các key ít hoạt động vẫn chiếm dung lượng.

State TTL cần phù hợp với semantics của window. TTL quá ngắn có thể xóa state trước khi late event được chấp nhận; TTL quá dài giữ dữ liệu không còn cần thiết.

Checkpoint cần nhất quán với tiến độ nguồn và state window. Khi phục hồi, runtime phải biết watermark và trạng thái window tại thời điểm checkpoint để không phân loại lại event sai. Nếu replay từ offset cũ, duplicate event vẫn có thể xuất hiện; cần deduplication theo event ID hoặc cơ chế exactly-once phù hợp với runtime/sink.

## 10. Event trùng và event đến sai thứ tự

Late event thường đi cùng khả năng duplicate hoặc out-of-order.

Ví dụ producer gửi event E-42, timeout khi chờ ack rồi retry. Consumer có thể nhận hai bản giống nhau. Nếu phép tổng hợp là count hoặc sum, cộng cả hai sẽ tạo kết quả sai.

Biện pháp:

- Gắn event ID ổn định ở nguồn.
- Deduplicate trong phạm vi thời gian phù hợp.
- Lưu sequence number theo entity/partition nếu thứ tự có ý nghĩa.
- Thiết kế sink idempotent.
- Đặt TTL cho dedup state và tính đến replay horizon.
- Phân biệt duplicate với hai event hợp lệ có payload giống nhau.

Không nên deduplicate chỉ bằng cách so sánh payload; hai giao dịch khác nhau có thể có nội dung giống nhau.

## 11. Java: phân loại event theo watermark và allowed lateness

Ví dụ Java 17 sau minh họa quy tắc phân loại ở mức ứng dụng. Nó không phải implementation của một stream-processing engine; runtime thực tế còn quản lý window state, watermark progression và checkpoint.

~~~java
import java.time.Duration;
import java.time.Instant;

public class LateEventPolicy {
    enum Classification {
        ON_TIME,
        LATE_BUT_ACCEPTED,
        TOO_LATE
    }

    static Classification classify(
            Instant eventTime,
            Instant windowEnd,
            Instant watermark,
            Duration allowedLateness) {

        if (!watermark.isAfter(windowEnd)) {
            return Classification.ON_TIME;
        }

        Instant cleanupTime = windowEnd.plus(allowedLateness);
        if (!watermark.isAfter(cleanupTime)) {
            return Classification.LATE_BUT_ACCEPTED;
        }

        return Classification.TOO_LATE;
    }

    public static void main(String[] args) {
        Instant windowEnd = Instant.parse("2026-12-06T10:05:00Z");
        Instant watermark = Instant.parse("2026-12-06T10:06:00Z");
        Instant eventTime = Instant.parse("2026-12-06T10:03:00Z");

        Classification result = classify(
            eventTime,
            windowEnd,
            watermark,
            Duration.ofMinutes(2)
        );

        System.out.println(result); // LATE_BUT_ACCEPTED
    }
}
~~~

Hàm minh họa:

- Watermark chưa vượt window end: event được xem là on-time theo quy tắc đơn giản này.
- Watermark đã vượt window end nhưng chưa vượt cleanup time: event còn trong allowed lateness.
- Watermark vượt cleanup time: event quá hạn theo chính sách.

Trong ứng dụng thực tế cần xử lý boundary semantics chính xác theo engine, window type, timestamp convention và trạng thái window. Phải kiểm tra event thực sự thuộc window đang xét trước khi gọi hàm phân loại.

## 12. Kiểm thử late-data policy

Nên kiểm thử cả trường hợp bình thường và các ranh giới:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Event đến trước watermark | Được tính vào window đúng |
| Event đến sau window end nhưng trong allowed lateness | Kết quả được cập nhật đúng |
| Event đến sau cleanup threshold | Drop/side output/correction theo hợp đồng |
| Event đúng tại boundary | Kiểm tra điều kiện lớn hơn và lớn hơn hoặc bằng theo engine |
| Watermark đứng yên | State không bị dọn sai |
| Một partition idle rồi hoạt động lại | Event cũ được phân loại theo chính sách |
| Duplicate late event | Không cộng hai lần |
| Timestamp sai timezone | Không bị gán nhầm window |
| Restart từ checkpoint | Watermark và state được khôi phục nhất quán |
| Replay lịch sử | Không lặp side effect hoặc correction |

Kiểm thử nên có dữ liệu theo nhiều partition, event đến lệch thứ tự, burst và outage dài hơn giả định. Một test chỉ dùng event đến tuần tự sẽ không phát hiện phần lớn lỗi late-data.

## 13. Quan sát và cảnh báo

Các chỉ số cần theo dõi:

- **Watermark lag:** khoảng cách giữa processing time và watermark, dùng đúng quy ước timestamp.
- **Late event count/rate:** số lượng và tỷ lệ event đến sau window end.
- **Too-late count:** event vượt cleanup threshold.
- **Allowed-lateness updates:** số window được cập nhật sau kết quả ban đầu.
- **Window state size:** số window/key đang hoạt động và dung lượng state.
- **Oldest retained window:** window cũ nhất còn state.
- **Partition watermark:** tiến độ từng partition và partition idle.
- **Correction/retraction rate:** số kết quả bị hiệu chỉnh.
- **Duplicate count:** số event ID được nhận lặp.
- **Checkpoint duration/size:** thời gian và dung lượng checkpoint.

Cảnh báo nên gắn với SLA. Ví dụ late-event rate tăng đột ngột có thể chỉ ra producer offline hoặc consumer lag; watermark đứng lâu ở một partition có thể chỉ ra partition bị kẹt; state size tăng liên tục có thể cho thấy window không được cleanup.

## 14. Quy trình thiết kế chính sách dữ liệu đến muộn

1. **Chọn timestamp:** xác định event time đến từ đâu, timezone và quy tắc kiểm tra.
2. **Định nghĩa window:** loại window, start/end boundary và key tổng hợp.
3. **Xác định watermark:** nguồn phát watermark, cách gộp partition và idle detection.
4. **Đặt allowed lateness:** dựa trên độ trễ đo được và SLA.
5. **Chọn late-data policy:** drop, side output, update, retract hoặc batch correction.
6. **Thiết kế sink:** upsert/revision/delta và idempotency.
7. **Giới hạn state:** retention, TTL, quota và checkpoint.
8. **Kiểm thử boundary:** event đúng hạn, trễ, quá hạn, duplicate, restart và replay.
9. **Quan sát:** watermark lag, late rate, state size và correction rate.
10. **Hiệu chỉnh:** thay đổi lateness theo dữ liệu vận hành và đánh giá lại chi phí state.

Hãy ghi rõ kết quả nào là **provisional/realtime** và kết quả nào là **final/corrected**. Điều này giúp downstream không coi một con số tạm thời là số liệu đã đối soát.

## 15. Bài thực hành: doanh thu theo cửa sổ có giao dịch đến muộn

Một hệ thống tổng hợp doanh thu theo cửa sổ 5 phút. Allowed lateness là 3 phút. Sink hỗ trợ upsert theo khóa (storeId, windowStart) và lưu revision.

Các sự kiện:

~~~text
E1: store=A, amount=100, eventTime=10:01, arrives=10:01
E2: store=A, amount=50,  eventTime=10:04, arrives=10:04
Watermark advances to 10:05:30
E3: store=A, amount=25,  eventTime=10:03, arrives=10:06
Watermark advances beyond cleanup threshold
E4: store=A, amount=10,  eventTime=10:02, arrives=10:10
~~~

Hãy trả lời:

1. E1, E2 và E3 thuộc window nào?
2. Kết quả ban đầu của window là bao nhiêu?
3. Nếu E3 còn trong allowed lateness, sink cần ghi kết quả mới thế nào?
4. E4 đến sau cleanup threshold thì nên được xử lý ra sao?
5. Vì sao sink phải upsert theo window key/revision thay vì cộng snapshot mới vào snapshot cũ?
6. Nếu E3 được retry và đến hai lần, cần cơ chế nào để không cộng hai lần?
7. Chỉ số nào cho biết allowed lateness đang quá ngắn hoặc state retention đang quá dài?

<details>
<summary>Gợi ý lời giải</summary>

Cả E1, E2 và E3 đều có event time trong window [10:00, 10:05). Kết quả ban đầu sau E1 và E2 là 150. Nếu E3 đến khi window vẫn còn trong allowed lateness, tổng mới là 175 và sink upsert revision tiếp theo cho cùng window key.

E4 đến sau cleanup threshold nên không còn state window trong luồng chính theo giả định. Có thể drop có metric, chuyển side output hoặc lưu vào correction/backfill pipeline tùy yêu cầu chính xác. Không nên âm thầm cộng E4 vào window hiện tại nếu không có state/version và quy tắc hiệu chỉnh.

Dùng event ID để deduplicate E3. Theo dõi late-event/too-late rate để đánh giá lateness; theo dõi state size, oldest retained window và checkpoint size để phát hiện retention quá dài.

</details>

### Câu hỏi tự kiểm tra

1. **Event time có phải processing time không?** Không; event time là lúc sự việc xảy ra, processing time là lúc operator xử lý.
2. **Watermark có bảo đảm không còn event cũ không?** Không; nó là ước lượng tiến độ event time.
3. **Allowed lateness dùng để làm gì?** Giữ state window thêm để nhận và cập nhật event đến muộn.
4. **Allowed lateness có đồng nghĩa đợi đúng N phút theo đồng hồ máy không?** Không nhất thiết; thường gắn với tiến độ watermark và semantics của engine.
5. **Late update yêu cầu gì ở sink?** Khả năng upsert/revision hoặc xử lý correction/retraction.
6. **Vì sao cần deduplication?** Retry/replay có thể gửi cùng event nhiều lần và làm sai phép tổng hợp.
7. **Partition idle có thể ảnh hưởng watermark không?** Có; nếu không xử lý, partition chậm có thể giữ watermark toàn cục đứng yên.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra |
| **Processing time** | Thời điểm operator xử lý sự kiện |
| **Ingestion time** | Thời điểm hệ thống nhận sự kiện |
| **Watermark** | Ước lượng tiến độ event time của luồng |
| **Late event** | Event đến sau khi watermark đã đi qua window end |
| **Allowed lateness** | Khoảng event-time progress bổ sung giữ window để nhận late event |
| **Cleanup threshold** | Mốc watermark sau đó state window có thể được dọn |
| **Side output** | Luồng phụ chứa event ngoại lệ hoặc quá hạn |
| **Retraction** | Tín hiệu rút lại kết quả đã phát |
| **Correction** | Kết quả hiệu chỉnh thay cho kết quả trước |
| **Deduplication** | Loại bỏ lần giao lặp dựa trên event identity |
| **State retention** | Chính sách giữ state trước khi dọn |

## 17. Kết luận

Dữ liệu đến muộn là đặc tính bình thường của hệ thống phân tán: thời điểm sự kiện xảy ra không nhất thiết trùng với lúc hệ thống nhận và xử lý nó. Watermark giúp ước lượng tiến độ event time; allowed lateness giữ state window thêm một khoảng để kết quả có thể được cập nhật. Khi vượt cleanup threshold, hệ thống cần chính sách rõ cho event quá hạn như drop, side output hoặc correction batch.

Thiết kế tốt phải cân bằng độ chính xác với latency và chi phí state. Hãy xác định timestamp, window boundary, watermark, lateness, deduplication và semantics của sink; đồng thời đo late-event rate, watermark lag, state size và correction rate. Khi kết quả realtime có thể thay đổi, hãy phân biệt rõ snapshot tạm thời với kết quả cuối cùng đã được hiệu chỉnh.
