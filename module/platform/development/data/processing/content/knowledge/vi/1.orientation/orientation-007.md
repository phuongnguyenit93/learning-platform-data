# Xử lý theo lô, vi lô và luồng sự kiện

> **Chương:** Định hướng  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **xử lý theo lô (batch)**, **xử lý vi lô (micro-batch)** và **xử lý luồng sự kiện liên tục (event streaming)** theo dữ liệu đầu vào, cách kích hoạt, độ trễ và cách khôi phục.
2. Nhận diện các công đoạn chung của một pipeline: đọc dữ liệu, chuẩn hóa, kiểm tra hợp lệ, lọc, loại trùng, biến đổi, join, gom nhóm, tổng hợp và ghi kết quả.
3. Hiểu tại sao **event time**, **processing time**, cửa sổ thời gian, trạng thái, checkpoint và backpressure ảnh hưởng trực tiếp đến tính đúng đắn.
4. Chọn mô hình phù hợp với yêu cầu nghiệp vụ; thiết kế các phép kiểm tra khi có bản ghi trùng, đến muộn, lỗi hoặc cần chạy lại.

## 2. Cùng một bài toán, ba cách xử lý

Giả sử hệ thống thanh toán phát sinh sự kiện `PaymentSucceeded`. Báo cáo cần tính **tổng tiền thanh toán thành công của mỗi tài khoản theo từng phút**, dựa trên thời điểm giao dịch thực sự xảy ra.

Một chuỗi sự kiện minh họa (thời gian theo UTC):

| Sự kiện | Thời điểm xảy ra (`eventTime`) | Thời điểm hệ thống nhận | Tài khoản | Giá trị (nghìn đồng) | Ghi chú |
| --- | --- | --- | --- | ---: | --- |
| E01 | 10:00:05 | 10:00:06 | A | 100 | Hợp lệ |
| E02 | 10:00:40 | 10:00:42 | A | 200 | Hợp lệ |
| E03 | 10:01:10 | 10:01:11 | A | 50 | Hợp lệ |
| E02 | 10:00:40 | 10:01:13 | A | 200 | Bản gửi lại của E02 |
| E04 | 10:00:55 | 10:02:15 | A | 80 | Đến muộn |

Nếu mỗi `eventId` xác định duy nhất một giao dịch và tất cả bản ghi hợp lệ được tính theo **event time**, kết quả cuối cùng là:

- Tài khoản A, cửa sổ **[10:00, 10:01)**: `100 + 200 + 80 = 380` nghìn đồng.
- Tài khoản A, cửa sổ **[10:01, 10:02)**: `50` nghìn đồng.
- Bản gửi lại E02 **không được cộng hai lần**.

Cả ba mô hình đều có thể tạo ra kết quả đó. Khác biệt nằm ở **khi nào** hệ thống có dữ liệu để tính, **khi nào** kết quả được công bố, và **làm thế nào** giữ kết quả đúng khi dữ liệu không đến theo thứ tự.

Một pipeline nghiệp vụ có thể hình dung như sau:

~~~mermaid
flowchart LR
    S["Dữ liệu đầu vào"] --> N["Đọc và chuẩn hóa"]
    N --> V["Kiểm tra và lọc"]
    V --> D["Loại trùng"]
    D --> J["Join dữ liệu tham chiếu"]
    J --> A["Gom nhóm và tổng hợp"]
    A --> O["Ghi kết quả"]
~~~

Trình tự trên là **logic** nghiệp vụ. Trên thực tế, một số phép lọc hoặc join có thể được hoán đổi để tối ưu, miễn không làm thay đổi ý nghĩa dữ liệu. Cả batch, micro-batch và streaming đều có thể sử dụng các bước này.

## 3. Xử lý theo lô (batch processing)

### 3.1. Nguyên lý

Batch xử lý **một tập dữ liệu đã xác định ranh giới**: một tệp CSV, một bảng dữ liệu tại thời điểm chốt sổ, hoặc các giao dịch trong ngày trước một mốc giờ. Job được kích hoạt theo lịch, theo yêu cầu, hoặc khi một bộ dữ liệu đã sẵn sàng.

Quy trình thường là:

1. Xác định phạm vi đầu vào: ví dụ giao dịch từ 00:00 đến trước 24:00 ngày D.
2. Đọc tất cả phân vùng/tệp cần thiết; chuẩn hóa và loại bản ghi lỗi.
3. Loại trùng theo khóa nghiệp vụ, join dữ liệu tham chiếu nếu cần, sau đó tổng hợp.
4. Ghi ra bảng/tệp kết quả; ghi nhận phiên bản job, phạm vi và trạng thái hoàn tất.
5. Nếu phát hiện lỗi hoặc dữ liệu bổ sung, chạy lại phạm vi bị ảnh hưởng (`backfill`).

**Ưu điểm:** dễ đối soát với tập đầu vào cố định; thuận tiện chạy lại và tính toán khối lượng lớn theo lịch; thường tận dụng tài nguyên hiệu quả khi không cần kết quả tức thời.

**Giới hạn:** dữ liệu mới có thể phải đợi đến lô tiếp theo; các lô lớn cần đủ bộ nhớ, đĩa và thời gian xử lý; thay đổi dữ liệu sau khi chốt lô đòi hỏi chính sách tính lại.

### 3.2. Ví dụ Java Collections và Stream API

Đoạn Java 17 dưới đây mô phỏng một batch gồm năm bản ghi từ bảng trên. Chương trình loại trùng theo `eventId` rồi tính tổng theo tài khoản và phút xảy ra sự kiện.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class BatchProcessingExample {
    record Payment(String eventId, String accountId,
                   Instant eventTime, long amountThousands) {}

    record WindowKey(String accountId, Instant minuteStart) {}

    public static void main(String[] args) {
        List<Payment> input = List.of(
            new Payment("E01", "A", Instant.parse("2026-11-29T10:00:05Z"), 100),
            new Payment("E02", "A", Instant.parse("2026-11-29T10:00:40Z"), 200),
            new Payment("E03", "A", Instant.parse("2026-11-29T10:01:10Z"), 50),
            new Payment("E02", "A", Instant.parse("2026-11-29T10:00:40Z"), 200),
            new Payment("E04", "A", Instant.parse("2026-11-29T10:00:55Z"), 80)
        );

        // Ví dụ giả định: cùng eventId nghĩa là cùng một giao dịch.
        Map<String, Payment> unique = input.stream()
            .filter(p -> p.amountThousands() > 0)
            .collect(Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, duplicate) -> first,
                LinkedHashMap::new
            ));

        Map<WindowKey, Long> totals = unique.values().stream()
            .collect(Collectors.groupingBy(
                p -> new WindowKey(
                    p.accountId(),
                    p.eventTime().truncatedTo(ChronoUnit.MINUTES)
                ),
                Collectors.summingLong(Payment::amountThousands)
            ));

        totals.entrySet().stream()
            .sorted(Comparator.comparing(e -> e.getKey().minuteStart()))
            .forEach(e -> System.out.printf(
                "%s | %s | %d%n",
                e.getKey().accountId(),
                e.getKey().minuteStart(),
                e.getValue()
            ));
    }
}
~~~

Kết quả:

~~~text
A | 2026-11-29T10:00:00Z | 380
A | 2026-11-29T10:01:00Z | 50
~~~

**Các chi tiết cần chú ý:**

- `filter` loại giao dịch không thỏa điều kiện; `toMap` dùng khóa `eventId` để loại trùng; `groupingBy` và `summingLong` thực hiện tổng hợp.
- `Instant.truncatedTo(ChronoUnit.MINUTES)` tạo **cửa sổ cố định một phút theo UTC** cho ví dụ này. Trong thực tế phải quy định rõ múi giờ, ranh giới cửa sổ và kiểu thời gian nghiệp vụ.
- Mã chỉ dùng bộ nhớ của **một tiến trình Java**, phù hợp để học các thao tác tập hợp. `java.util.stream.Stream` duyệt và biến đổi dữ liệu trong chương trình; tên **Stream API** không đồng nghĩa với một hệ thống event streaming liên tục hoặc phân tán.
- Khi có hai bản ghi cùng `eventId` nhưng **nội dung khác nhau**, không nên âm thầm giữ bản đầu như ví dụ: phải xác định luật xung đột, kiểm tra hoặc chuyển dữ liệu đi điều tra.
- Tập đầu vào lớn có thể cần đọc theo phân vùng, thực hiện tổng hợp cục bộ và hợp nhất kết quả bằng công cụ xử lý phân tán hoặc truy vấn dữ liệu phù hợp, thay vì nạp toàn bộ vào `List`.

## 4. Xử lý vi lô (micro-batch processing)

### 4.1. Nguyên lý

Micro-batch chia dữ liệu đang tiếp tục đến thành **nhiều lô nhỏ liên tiếp**. Mỗi lô có ranh giới rõ ràng, chẳng hạn “tối đa 500 sự kiện hoặc chờ tối đa 2 giây”, rồi được thực thi như một lượt xử lý ngắn.

Ví dụ:

~~~text
Dòng sự kiện đến:
[E01, E02] ---- [E03, E02 gửi lại] ---- [E04] ---- ...

Lô #1         Lô #2                   Lô #3
đọc -> xử lý  đọc -> xử lý            đọc -> xử lý
ghi/checkpoint rồi chuyển sang lô tiếp theo
~~~

Khác với batch định kỳ theo ngày, micro-batch có thể chạy liên tục suốt thời gian dịch vụ hoạt động. Khác với xử lý từng sự kiện, nó **gom nhiều sự kiện thành một đơn vị thực thi** để giảm chi phí lập lịch, trao đổi dữ liệu hoặc ghi xuống hệ thống đích.

Độ trễ quan sát được thường gồm: **thời gian chờ gom lô + thời gian xử lý + thời gian ghi**. Mốc 2 giây chỉ là cấu hình gom lô, **không phải cam kết mọi kết quả sẽ có sau đúng 2 giây**: tải lớn, lỗi hoặc backlog vẫn có thể khiến kết quả đến chậm.

### 4.2. Checkpoint, offset và tính lặp lại an toàn

Một micro-batch thường cần nhớ **đã đọc tới đâu** trong nguồn và **trạng thái tổng hợp tới thời điểm nào**. Sơ đồ mã giả:

~~~text
while (serviceIsRunning) {
    batch = source.poll(maxRecords = 500, maxWait = 2 seconds)
    if (batch.isEmpty()) continue

    validated = normalizeValidateAndFilter(batch)
    changes = deduplicateAndAggregate(validated, persistentState)
    sink.upsertByBusinessKeyAndVersion(changes)

    checkpoint.commitStateAndSourceOffsets(batch.lastOffsets)
}
~~~

Đây là **mã giả mô tả quy trình**, không phải cú pháp Java hoặc API của một framework cụ thể. Thứ tự ghi/commit thực tế phải thiết kế theo khả năng giao dịch của nguồn, nơi lưu trạng thái và đích.

Tình huống: hệ thống **ghi kết quả xong nhưng chết trước khi lưu checkpoint**. Khi khởi động lại, lô có thể bị đọc lại. Nếu đích cộng dồn lần nữa một cách mù quáng, tổng tiền sẽ sai. Một thiết kế an toàn có thể dùng **upsert theo khóa ổn định và phiên bản**, cùng checkpoint trạng thái/offset nhất quán; hoặc giao dịch bao trùm các bước nếu hạ tầng hỗ trợ. Chỉ commit offset trước khi ghi thành công cũng nguy hiểm: lỗi sau commit có thể làm mất kết quả.

**Đừng nhầm hai loại cửa sổ:**

- **Lô thực thi:** nhóm bản ghi được xử lý trong một lần chạy, ví dụ các bản ghi nhận trong 2 giây.
- **Cửa sổ nghiệp vụ:** nhóm giao dịch có `eventTime` thuộc [10:00, 10:01), bất kể chúng nằm ở lô thực thi số mấy.

Cửa sổ nghiệp vụ có thể **trải qua nhiều micro-batch**. Vì vậy trạng thái tổng hợp thường phải tồn tại qua các lô, cùng cơ chế chờ dữ liệu muộn.

### 4.3. Khi nào micro-batch phù hợp?

Micro-batch hữu ích khi hệ thống cần báo cáo được cập nhật vài giây hoặc vài phút một lần, dữ liệu đến liên tục nhưng xử lý theo nhóm thuận tiện hơn, và đích ghi hiệu quả hơn khi ghi nhiều bản ghi cùng lúc. Tuy nhiên, khi một lô luôn xử lý chậm hơn tốc độ dữ liệu mới đến, backlog sẽ tăng; cần điều tiết tải và theo dõi thời gian hoàn thành từng lô.

## 5. Xử lý luồng sự kiện liên tục (event streaming)

### 5.1. Nguyên lý

Event streaming tiếp nhận một **dòng dữ liệu có thể không có điểm kết thúc**. Các bộ xử lý duy trì hoạt động và phản ứng với từng sự kiện khi chúng xuất hiện. Chúng có thể lọc, biến đổi, định tuyến, join hoặc cập nhật phép tổng hợp có trạng thái mà không cần đợi chốt một lô theo lịch.

Ví dụ: khi E01 được xử lý, tổng tạm thời của A trong phút 10:00 là 100; nhận E02 thì thành 300; bản E02 gửi lại bị bỏ qua; nhận E04 (dù đến muộn) có thể nâng tổng thành 380, **nếu chính sách thời gian cho phép cập nhật cửa sổ**.

Xử lý liên tục thường phù hợp với cảnh báo gian lận, giám sát hành vi, theo dõi thiết bị và màn hình vận hành gần thời gian thực. Dù xử lý theo sự kiện, độ trễ thực tế còn phụ thuộc mạng, hàng đợi, trạng thái, checkpoint và đích ghi; **event streaming không tự động đảm bảo độ trễ mili giây**.

### 5.2. Thời gian sự kiện, thời gian xử lý và watermark

Ba khái niệm rất dễ bị nhầm:

| Khái niệm | Ý nghĩa | Trong ví dụ E04 |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra, thường lấy từ dữ liệu nguồn | 10:00:55 |
| **Processing time** | Thời điểm bộ xử lý nhận/xử lý sự kiện | Khoảng 10:02:15 hoặc muộn hơn |
| **Watermark** | Mốc thời gian do hệ thống dùng để ước lượng rằng phần lớn sự kiện sớm hơn mốc đó đã đến | Giúp quyết định thời điểm công bố/đóng cửa sổ theo quy tắc |

Nếu nhóm theo processing time, E04 có thể bị tính vào phút 10:02 thay vì 10:00. Điều này không phù hợp với yêu cầu “doanh thu theo phút giao dịch thực sự xảy ra”.

Một **tumbling window** một phút chia thời gian thành các khoảng không chồng lấn:

~~~text
[10:00:00, 10:01:00) -> E01, E02, E04
[10:01:00, 10:02:00) -> E03
~~~

Dấu `[` nghĩa là lấy đầu khoảng, `)` nghĩa là **không** lấy cuối khoảng. Ngoài cửa sổ cố định, còn có **sliding window** (các cửa sổ chồng lấn) và **session window** (nhóm theo khoảng hoạt động, tách nhau bởi thời gian không có sự kiện).

Watermark **không chứng minh chắc chắn** rằng mọi sự kiện cũ đã đến. Nó thể hiện chính sách tiến triển thời gian của hệ thống. Với dữ liệu đến muộn sau thời điểm công bố, cần chọn rõ một trong các cách:

- **Chấp nhận cập nhật/chỉnh sửa kết quả** trong thời gian cho phép đến muộn; nơi nhận phải chấp nhận bản sửa hoặc upsert.
- **Chốt kết quả và đưa sự kiện quá muộn sang luồng xử lý riêng** để đối soát/backfill.
- **Bỏ sự kiện quá muộn** nếu được yêu cầu nghiệp vụ cho phép và đã đo được mức ảnh hưởng.

“Cho phép đến muộn 2 phút” phải được định nghĩa theo cơ chế watermark/retention thực tế; không nên suy ra đơn giản rằng mọi sự kiện có thời gian nhận trễ dưới 2 phút chắc chắn được tính.

### 5.3. Trạng thái và vòng đời cửa sổ

Tính tổng theo tài khoản mỗi phút đòi hỏi lưu trạng thái tương tự:

~~~text
(accountId = A, windowStart = 10:00) -> sum = 300
(accountId = A, windowStart = 10:01) -> sum = 50
seenEventIds -> {E01, E02, E03, ...}
~~~

Bộ xử lý thường thực hiện chu trình logic sau (mã giả):

~~~text
onEvent(raw):
    event = normalizeAndValidate(raw)
    if event is invalid: sendToErrorStream(raw); return
    if alreadyProcessed(event.eventId): return

    window = minuteWindowOf(event.eventTime)
    if windowIsTooLate(window, currentWatermark):
        sendToLateEventStream(event); return

    atomicallyUpdateState:
        markProcessed(event.eventId)
        windowSum[event.accountId, window] += event.amount

onWatermarkAdvance(watermark):
    for each window eligibleForEmission(watermark):
        sink.upsert(window.key, windowSum[window.key], revision)
    evictStateOnlyWhenLateEventPolicyAllows()
~~~

**Điểm quan trọng:** thao tác đánh dấu đã xử lý và cập nhật tổng cần **nhất quán khi lỗi và khôi phục**. Đánh dấu E02 đã xử lý trước rồi gặp lỗi khi cộng tiền có thể gây mất số liệu; cộng tiền xong nhưng quên dấu loại trùng có thể gây cộng đôi.

Trạng thái phải có giới hạn vòng đời: cửa sổ đã hoàn tất, khóa loại trùng cũ và dữ liệu join tham chiếu phải được dọn theo quy tắc. Nếu giữ mọi `eventId` mãi mãi trong bộ nhớ, hệ thống có thể cạn tài nguyên. Thời gian lưu khóa loại trùng phải phù hợp với thời gian có khả năng phát lại sự kiện.

### 5.4. Phân vùng và xử lý phân tán

Khi có nhiều bộ xử lý song song, hệ thống thường **phân vùng theo khóa** (`accountId`, hoặc khóa phù hợp với phép tổng hợp) để các sự kiện của cùng một tài khoản gặp cùng nơi quản lý trạng thái. Điều này giảm nhu cầu đồng bộ các bộ cộng dồn, nhưng một tài khoản quá “nóng” vẫn có thể trở thành nút nghẽn.

Không nên giả định thứ tự toàn cục của mọi sự kiện. Nguồn dữ liệu có thể duy trì thứ tự **trong một phân vùng** nhưng không đảm bảo thứ tự giữa các phân vùng. Với join dữ liệu thay đổi theo thời gian, phải quyết định dùng **giá trị hiện tại**, **snapshot tại thời điểm xử lý** hay **phiên bản có hiệu lực tại event time**; ba cách có thể cho kết quả khác nhau.

## 6. So sánh ba mô hình

| Tiêu chí | Batch | Micro-batch | Event streaming liên tục |
| --- | --- | --- | --- |
| **Đầu vào** | Tập dữ liệu có ranh giới | Dòng dữ liệu chia thành lô thực thi nhỏ | Dòng sự kiện có thể vô hạn |
| **Kích hoạt** | Theo lịch, thủ công, hoặc khi có dữ liệu đủ | Theo chu kỳ ngắn, kích thước hoặc điều kiện gom lô | Theo sự kiện/tiến triển của luồng |
| **Độ trễ thường gặp** | Theo chu kỳ job: phút đến giờ hoặc lâu hơn | Thời gian chờ gom lô cộng thời gian xử lý | Có thể thấp, nhưng phụ thuộc kiến trúc và tải |
| **Đơn vị thực thi** | Job xử lý phạm vi lớn | Một lượt xử lý cho nhóm sự kiện | Sự kiện và các phép xử lý có trạng thái |
| **Lưu trạng thái** | Kết quả trung gian của job; lưu ngoài để chạy lại | Trạng thái qua nhiều lô, checkpoint/offset | Trạng thái liên tục, checkpoint, watermark |
| **Dữ liệu muộn** | Chạy lại hoặc hiệu chỉnh batch đã chốt | Áp dụng cửa sổ event time và cập nhật qua lô | Chính sách late event và bản cập nhật kết quả |
| **Khôi phục** | Chạy lại phân vùng/job một cách xác định | Phát lại lô từ checkpoint | Phát lại nguồn và phục hồi trạng thái/checkpoint |
| **Ví dụ** | Đối soát cuối ngày, báo cáo lịch sử | Dashboard cập nhật vài giây/phút | Cảnh báo giao dịch bất thường tức thời |

Đây là **các mô hình thực thi**, không phải ba hệ thống hoàn toàn tách biệt. Một nền tảng có thể hỗ trợ nhiều mô hình; một kiến trúc thực tế cũng có thể dùng streaming cho cảnh báo và batch cho đối soát cuối ngày.

## 7. Những vấn đề chung quyết định tính đúng đắn

### 7.1. Chất lượng dữ liệu và phép biến đổi

Dù dùng mô hình nào, nên xác định rõ hợp đồng dữ liệu đầu vào và cách xử lý lỗi:

- **Chuẩn hóa:** kiểu thời gian, mã tiền tệ, đơn vị tiền, chữ hoa/thường của khóa, định dạng `accountId`.
- **Xác thực:** `eventId` không rỗng; số tiền có kiểu, miền giá trị và quy tắc làm tròn hợp lệ; sự kiện đúng phiên bản schema.
- **Lọc:** chỉ tính trạng thái đã thành công; loại hoặc chuyển riêng bản ghi hủy/hoàn tiền theo quy tắc nghiệp vụ.
- **Loại trùng:** cần khóa nhận diện giao dịch có độ ổn định qua retry, restart và phân vùng.
- **Join:** kiểm tra bản ghi không tìm thấy dữ liệu tham chiếu và cách xử lý thay đổi phiên bản.
- **Tổng hợp:** định nghĩa khóa nhóm, cửa sổ, đơn vị tiền và khả năng cập nhật lại kết quả đã công bố.

Ví dụ, `amount = 100` không đủ ý nghĩa nếu thiếu đơn vị; việc cộng trực tiếp VND với USD tạo ra một con số sai dù code không báo lỗi.

### 7.2. Lỗi, phát lại và “exactly once”

Trong các hệ thống truyền dữ liệu, sự kiện có thể được gửi hoặc đọc lại khi timeout, restart hay mạng gián đoạn. Cần phân biệt:

- **At-most-once:** có thể mất sự kiện, ít nguy cơ xử lý trùng do phát lại.
- **At-least-once:** ưu tiên không mất dữ liệu nhờ phát lại, nhưng có thể gặp trùng.
- **Exactly-once:** muốn hiệu ứng nghiệp vụ quan sát được đúng một lần thì phải phối hợp được **nguồn, trạng thái và đích ghi**, hoặc thiết kế thao tác idempotent. Việc một framework hỗ trợ exactly-once cho phần trạng thái nội bộ **chưa đủ để mặc nhiên bảo đảm** mọi API và hệ thống ngoài cũng đúng một lần.

Trong phép tổng hợp thanh toán, một `upsert` với khóa `(accountId, windowStart)` và phiên bản kết quả có thể an toàn hơn thao tác “cộng thêm 200” mỗi khi nhận lại thông điệp. Khả năng chạy lại cùng đầu vào và cho cùng kết quả (**determinism/idempotency**) cần được thiết kế từ đầu.

Đối với lỗi bản ghi (sai schema, thiếu trường), có thể chuyển sang **dead-letter queue** hoặc kho cách ly kèm nguyên nhân. Đối với lỗi tạm thời (mạng, đích quá tải), có thể **retry với giới hạn và backoff**. Retry vô hạn một bản ghi lỗi cố định có thể khiến cả pipeline ngừng tiến triển.

### 7.3. Backpressure và năng lực xử lý

Giả sử đầu vào có 10.000 sự kiện/giây nhưng toàn bộ pipeline chỉ xử lý ổn định 7.000 sự kiện/giây. Backlog sẽ tăng khoảng **3.000 sự kiện/giây** nếu tốc độ không đổi. Việc chia thành micro-batch không làm mất chênh lệch năng lực này.

Cách ứng phó tùy hạ tầng gồm: tăng số bộ xử lý hoặc phân vùng, giảm phép tính/tối ưu join, giới hạn tốc độ nguồn, dùng bộ đệm có giới hạn, phân phối lại khóa nóng hoặc áp dụng chính sách từ chối/rơi dữ liệu **khi nghiệp vụ cho phép**. Cần theo dõi **input rate, processing rate, consumer lag, thời gian hoàn thành batch, độ trễ end-to-end, kích thước trạng thái, lỗi và số sự kiện quá muộn**.

### 7.4. Kiểm chứng kết quả

Một pipeline “chạy không lỗi” vẫn có thể tính sai. Hãy kiểm tra cả số liệu lẫn khả năng phục hồi.

| Tình huống kiểm thử | Kỳ vọng |
| --- | --- |
| Đầu vào đúng gồm E01, E02, E03, E04 | Phút 10:00 = 380; phút 10:01 = 50 |
| E02 bị gửi lại | Tổng không tăng thành 580 |
| E04 đến muộn trước khi cửa sổ bị chốt | Được tính vào phút 10:00 theo event time |
| E04 đến sau chính sách late event | Được cập nhật, cách ly hoặc loại theo hợp đồng đã định nghĩa; có số liệu giám sát |
| Restart sau khi ghi đích nhưng trước checkpoint | Chạy lại không cộng đôi hoặc làm mất dữ liệu |
| Bản ghi sai schema, số âm bất hợp lệ, thiếu khóa | Không âm thầm làm sai tổng; có nhật ký/luồng lỗi |
| Tốc độ đầu vào vượt năng lực xử lý | Backlog/độ trễ được đo, cơ chế điều tiết hoạt động như thiết kế |
| Chạy lại batch trên cùng snapshot | Kết quả cuối cùng tương đương lần chạy trước |

Các bất biến (invariant) hữu ích: **tổng đầu vào hợp lệ sau loại trùng = tổng các nhóm đầu ra** nếu không có phép lọc giá trị khác; **mỗi khóa cửa sổ có kết quả nhất quán qua retry**; và **số bản ghi lỗi/loại trùng/đến muộn được thống kê riêng**. Khi dùng số thực cho tiền, nên chọn kiểu dữ liệu và quy tắc làm tròn phù hợp thay vì cộng tùy tiện kiểu `double`.

## 8. Chọn cách xử lý từ yêu cầu nghiệp vụ

Hãy trả lời bốn câu hỏi trước khi chọn công cụ:

1. **Cần biết kết quả khi nào?** Đối soát mỗi ngày có thể dùng batch; báo cáo vài giây có thể dùng micro-batch; phát hiện gian lận ngay khi sự kiện đến thường đòi hỏi streaming liên tục.
2. **Dữ liệu có đến muộn, gửi lại hoặc đổi trạng thái không?** Nếu có, phải thiết kế dedup, event time, cách sửa kết quả và backfill, bất kể mô hình.
3. **Cần xử lý bao nhiêu dữ liệu và trạng thái?** Một tập nhỏ có thể dùng Java Collections/Stream API; luồng lớn hoặc vô hạn cần cơ chế lưu trạng thái bền vững, phân vùng và khôi phục.
4. **Đầu ra có chịu được việc ghi lại không?** Cần xác định khóa idempotency, commit/checkpoint, version và cách hợp nhất khi chạy lại.

Một giải pháp thực tế cho bài toán thanh toán có thể kết hợp **streaming** để phát hiện giao dịch đáng ngờ, **micro-batch** để cập nhật dashboard, và **batch** để đối soát số liệu đã chốt. Các kết quả phải dùng cùng định nghĩa “giao dịch hợp lệ”, “sự kiện duy nhất”, múi giờ và chính sách điều chỉnh để có thể so sánh.

## 9. Tự kiểm tra

**Câu 1.** Micro-batch gom bản ghi mỗi 5 giây. Báo cáo theo cửa sổ event time dài 1 phút có nhất thiết cần đúng 12 lô rồi đóng cửa sổ không?

**Đáp án:** Không. Sự kiện đến muộn có thể thuộc cửa sổ cũ, và thời điểm đóng cửa sổ phụ thuộc watermark/chính sách late event, không chỉ số lô hay thời gian đồng hồ.

**Câu 2.** Một consumer xử lý E02, ghi tổng lên cơ sở dữ liệu rồi mất kết nối trước khi xác nhận offset. Sau khi restart, E02 được đọc lại. Cần tính chất gì ở thao tác đích?

**Đáp án:** Cần thao tác ghi **idempotent** hoặc cơ chế giao dịch/checkpoint nhất quán để việc đọc lại không làm tăng tổng lần thứ hai. Chỉ dựa vào việc nguồn có thứ tự chưa giải quyết được.

**Câu 3.** Vì sao `List<Payment>.stream()` trong Java không tự biến chương trình thành event streaming?

**Đáp án:** Đó là API thao tác trên một tập dữ liệu hữu hạn trong tiến trình đang chạy. Bản thân nó không cung cấp nguồn sự kiện vô hạn, lưu offset, checkpoint bền vững, watermark hay khôi phục phân tán.

**Câu 4.** Hai hệ thống đều báo “tổng giao dịch phút 10:00”, nhưng hệ thống A dùng thời gian nhận, hệ thống B dùng thời gian xảy ra. Với E04, điều gì xảy ra?

**Đáp án:** A có thể đưa E04 vào phút 10:02; B đưa E04 vào phút 10:00 nếu chính sách nhận sự kiện muộn cho phép. Trước khi so sánh báo cáo phải thống nhất **ngữ nghĩa thời gian**.

---

**Ghi nhớ:** Batch, micro-batch và event streaming khác nhau chủ yếu ở **cách chia và kích hoạt công việc**, **độ trễ kết quả** và **cách duy trì/khôi phục trạng thái**. Tính đúng đắn của pipeline vẫn phải được bảo vệ xuyên suốt: chuẩn hóa → kiểm tra → loại trùng → join → tổng hợp → ghi và kiểm chứng kết quả.
