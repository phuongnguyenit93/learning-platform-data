# Thời điểm phát sinh dữ liệu và thời điểm nhận dữ liệu

Trong một pipeline **DATA_PROCESSING**, hai bản ghi có thể được hệ thống nhận theo thứ tự khác với thứ tự chúng thực sự phát sinh. Chẳng hạn, một đơn hàng được tạo lúc 10:00:58 nhưng do mạng chập chờn chỉ đến máy chủ lúc 10:01:12. Nếu tính doanh thu theo phút nhận, đơn hàng này sẽ nằm trong phút 10:01; nếu tính theo phút phát sinh, nó thuộc phút 10:00.

Đây là vấn đề cốt lõi của chương **Mô hình dữ liệu**: dữ liệu phải mang đủ thông tin thời gian để việc chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp tạo ra kết quả đúng về mặt nghiệp vụ. Phân biệt **thời điểm phát sinh dữ liệu** (*event time*) với **thời điểm nhận dữ liệu** (*ingestion time*) còn quyết định cách thiết kế batch, streaming, cửa sổ thời gian, trạng thái, xử lý dữ liệu muộn và kiểm chứng kết quả trong Java Collections, Stream API hoặc hệ thống phân tán.

## 1. Ba loại thời gian thường gặp trong pipeline

| Khái niệm | Ý nghĩa | Ví dụ một đơn hàng | Chủ thể thường ghi nhận |
|---|---|---|---|
| **Event time** — thời điểm phát sinh | Lúc sự kiện thực sự xảy ra theo ý nghĩa nghiệp vụ | Khách đặt hàng lúc **10:00:58** | Thiết bị, hệ thống nguồn hoặc dịch vụ nghiệp vụ |
| **Ingestion time** — thời điểm nhận | Lúc một ranh giới tiếp nhận đã xác định nhận/chấp nhận sự kiện | Gateway nhận đơn lúc **10:01:12** | Gateway, broker, dịch vụ ingest |
| **Processing time** — thời điểm xử lý | Lúc một toán tử hoặc tiến trình thực sự thực thi trên sự kiện | Worker bắt đầu tính tổng lúc **10:01:17** | Công đoạn xử lý đang chạy |

Có thể cần ghi thêm **committedAt/publishedAt**: thời điểm kết quả đã được ghi thành công và sẵn sàng cho bên sử dụng. Nó không đồng nghĩa với processing time.

```text
Nguồn nghiệp vụ                Tiếp nhận                       Xử lý                     Công bố
       |                           |                              |                         |
       v                           v                              v                         v
  10:00:58                    10:01:12                       10:01:17                  10:01:20
 occurredAt                  receivedAt                    processedAt                 committedAt
     |<----- độ trễ đến nơi ----->|<--- chờ xử lý --->|<--- xử lý và commit --->|
     |<--------------------------- độ trễ từ sự kiện đến kết quả ------------------------->|
```

Ví dụ trên có các chênh lệch:

- Độ trễ từ phát sinh tới tiếp nhận: **14 giây**.
- Thời gian từ tiếp nhận tới bắt đầu xử lý: **5 giây**.
- Thời gian từ bắt đầu xử lý tới commit: **3 giây**.
- Độ trễ tổng từ phát sinh tới kết quả: **22 giây**.

Các số trên chỉ là một ví dụ. Trong hệ thống thực tế, timestamp từ nhiều thiết bị có thể bị lệch đồng hồ. Vì thế `receivedAt - occurredAt` là độ trễ **quan sát được từ các timestamp**, chưa chắc bằng độ trễ vật lý chính xác nếu đồng hồ ở nguồn và nơi nhận không đồng bộ.

### Tránh nhầm với thời gian bản ghi được tạo trong cơ sở dữ liệu

Một bảng có các cột `created_at` và `updated_at` chưa chắc đã có event time. `created_at` có thể là lúc server **ghi hàng dữ liệu**, không phải lúc khách hàng thực sự đặt đơn. Tương tự, timestamp của Kafka/broker có thể biểu thị thời điểm producer tạo record hoặc broker tiếp nhận tùy chính sách cấu hình. Luôn ghi rõ **nguồn và ý nghĩa** của mỗi trường thời gian.

## 2. Vì sao cùng một tập dữ liệu cho kết quả khác nhau?

Giả sử bốn sự kiện có giá trị đơn hàng như sau. Tất cả các giờ trong bảng thuộc ngày **29/11/2026**, múi giờ **Asia/Ho_Chi_Minh (UTC+07:00)**:

| ID | Phát sinh (event time) | Tiếp nhận (ingestion time) | Giá trị | Phút phát sinh | Phút tiếp nhận |
|---|---|---|---:|---|---|
| E1 | 10:00:55 | 10:00:57 | 100 | 10:00 | 10:00 |
| E2 | 10:00:58 | 10:01:12 | 200 | 10:00 | 10:01 |
| E3 | 10:01:08 | 10:01:09 | 300 | 10:01 | 10:01 |
| E4 | 10:00:40 | 10:01:45 | 50 | 10:00 | 10:01 |
| **Tổng** | | | **650** | | |

Nếu nhóm theo **event time**, doanh thu phút 10:00 là `100 + 200 + 50 = 350` và phút 10:01 là `300`.

Nếu nhóm theo **ingestion time**, phút 10:00 là `100` và phút 10:01 là `200 + 300 + 50 = 550`.

Cả hai phép tính đều cộng được **650** trên toàn tập dữ liệu, nhưng mô tả **hai câu hỏi khác nhau**:

- “Khách hàng thực sự đặt bao nhiêu giá trị đơn trong từng phút?” → chọn **event time**.
- “Hệ thống ghi nhận bao nhiêu giá trị đơn được tiếp nhận trong từng phút?” → chọn **ingestion time**.

Không nên thay thế trường này bằng trường kia chỉ vì giá trị nào dễ lấy hơn. Chỉ cần đổi khóa nhóm, kết quả của dashboard doanh thu, báo cáo KPI hoặc phát hiện bất thường theo thời gian đã khác.

## 3. Thiết kế mô hình bản ghi mang thông tin thời gian

Một dạng sự kiện có đủ thông tin tối thiểu:

```json
{
  "eventId": "order-5831-created-v1",
  "eventType": "ORDER_CREATED",
  "source": "checkout-service",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T10:00:58+07:00",
  "receivedAt": "2026-11-29T03:01:12Z",
  "orderId": "order-5831",
  "amount": "200.00",
  "currency": "VND"
}
```

`occurredAt` và `receivedAt` ở trên cùng biểu diễn các thời điểm tuyệt đối khác nhau; `10:00:58+07:00` tương đương `03:00:58Z`. Chuỗi thời gian nên có offset/UTC rõ ràng. Đừng dùng một chuỗi mơ hồ như `2026-11-29 10:00:58` mà không có quy ước múi giờ.

| Trường | Mục đích | Quy tắc gợi ý |
|---|---|---|
| `eventId` | Nhận dạng sự kiện để đối soát và chống xử lý lặp | Giữ ổn định khi gửi lại cùng sự kiện |
| `occurredAt` | Phục vụ tính toán theo thời gian nghiệp vụ | Lấy từ nguồn được định nghĩa trong hợp đồng dữ liệu |
| `receivedAt` | Đo độ trễ tiếp nhận, thứ tự vào pipeline | Gắn tại một ranh giới ingest xác định; khi replay giữ timestamp lần nhận ban đầu nếu hợp đồng yêu cầu |
| `processedAt` (nếu có) | Quan sát thời điểm một bước xử lý | Có thể khác ở mỗi stage; không tự động thay thế event time |
| `source` / `schemaVersion` | Biết nguồn, định dạng và độ tin cậy timestamp | Hỗ trợ kiểm soát khi nguồn nâng cấp hoặc đổi schema |
| `orderId` / khóa nghiệp vụ | Join, dedup theo nghiệp vụ hoặc cập nhật trạng thái | Không đánh đồng khóa đơn hàng với ID một sự kiện |

**Giữ timestamp có ý nghĩa nhất quán:**

1. Xác định sự kiện nghiệp vụ nào là mốc phát sinh: lúc người dùng xác nhận đơn, lúc giao dịch được commit hay lúc thiết bị đo ghi mẫu. Không dùng lẫn lộn các mốc cho cùng loại sự kiện.
2. Ghi `receivedAt` tại **điểm tiếp nhận cụ thể**: API gateway, broker ingress hay đầu vào của engine. Nếu pipeline có nhiều hop, có thể có `gatewayReceivedAt`, `brokerReceivedAt` và `workerReceivedAt`; tên phải thể hiện hop.
3. Khi retry/replay, không tự ý đặt lại `occurredAt` theo giờ hiện tại. Nếu cần ghi lần tiếp nhận mới, dùng một trường riêng (`replayedAt` hoặc `attemptReceivedAt`), giữ lại mốc lịch sử phục vụ truy vết.
4. Nếu nguồn không cung cấp thời điểm phát sinh đáng tin, ghi rõ chính sách fallback hoặc trạng thái `eventTimeUnknown`. Không âm thầm suy `occurredAt = receivedAt` rồi khẳng định đó là thời gian nghiệp vụ chính xác.
5. Kiểm tra định dạng, khoảng thời gian hợp lý, thứ tự phiên bản sự kiện và các timestamp từ tương lai. Bản ghi có event time sau receivedAt **không luôn là sai**: có thể do lệch đồng hồ hoặc tác vụ được lên lịch; phải áp dụng quy tắc dựa trên nghiệp vụ.
6. Lưu thời điểm bằng kiểu có timezone/offset hoặc chuẩn UTC ở biên hệ thống; chỉ chuyển sang múi giờ nghiệp vụ khi hiển thị hoặc xác định ngày/giờ lịch.

### Xác định thời gian không làm thay đổi tính duy nhất

Một đơn hàng có thể có nhiều sự kiện như `ORDER_CREATED`, `ORDER_PAID` và `ORDER_CANCELLED` với event time khác nhau. Dùng một `orderId` để dedup tất cả các sự kiện này sẽ làm mất dữ liệu hợp lệ. Cần định nghĩa khóa nhận dạng sự kiện (chẳng hạn `eventId`), phiên bản hoặc số thứ tự nguồn, và quy tắc áp dụng trạng thái khi sự kiện đến lệch thứ tự.

## 4. Áp dụng trong Java Collections và Stream API

Ví dụ Java 17 sau minh họa cùng một danh sách nhưng hai cách gom nhóm. `Instant` biểu diễn thời điểm tuyệt đối, `BigDecimal` giữ giá trị tiền ở dạng thập phân thay vì dùng `double`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class EventTimeVsIngestionTime {
    record OrderEvent(
            String eventId,
            Instant occurredAt,
            Instant receivedAt,
            BigDecimal amount) {

        OrderEvent {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(occurredAt);
            Objects.requireNonNull(receivedAt);
            Objects.requireNonNull(amount);
        }
    }

    static NavigableMap<Instant, BigDecimal> sumByMinute(
            List<OrderEvent> events,
            Function<OrderEvent, Instant> timestamp) {

        return events.stream()
                .collect(Collectors.groupingBy(
                        event -> timestamp.apply(event)
                                .truncatedTo(ChronoUnit.MINUTES),
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                OrderEvent::amount,
                                BigDecimal::add)));
    }

    static void printResult(NavigableMap<Instant, BigDecimal> totals) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        totals.forEach((minute, sum) ->
                System.out.printf("%s -> %s%n",
                        minute.atZone(zone), sum));
    }

    public static void main(String[] args) {
        List<OrderEvent> events = List.of(
                new OrderEvent("E1", Instant.parse("2026-11-29T03:00:55Z"),
                        Instant.parse("2026-11-29T03:00:57Z"),
                        new BigDecimal("100")),
                new OrderEvent("E2", Instant.parse("2026-11-29T03:00:58Z"),
                        Instant.parse("2026-11-29T03:01:12Z"),
                        new BigDecimal("200")),
                new OrderEvent("E3", Instant.parse("2026-11-29T03:01:08Z"),
                        Instant.parse("2026-11-29T03:01:09Z"),
                        new BigDecimal("300")),
                new OrderEvent("E4", Instant.parse("2026-11-29T03:00:40Z"),
                        Instant.parse("2026-11-29T03:01:45Z"),
                        new BigDecimal("50"))
        );

        Map<Instant, BigDecimal> byEventTime =
                sumByMinute(events, OrderEvent::occurredAt);
        Map<Instant, BigDecimal> byIngestionTime =
                sumByMinute(events, OrderEvent::receivedAt);

        System.out.println("Theo event time:");
        printResult(sumByMinute(events, OrderEvent::occurredAt));

        System.out.println("Theo ingestion time:");
        printResult(sumByMinute(events, OrderEvent::receivedAt));
    }
}
```

Kết quả theo phút địa phương (bỏ phần ngày và múi giờ cho dễ đọc):

```text
Theo event time:
10:00 -> 350
10:01 -> 300

Theo ingestion time:
10:00 -> 100
10:01 -> 550
```

Mẫu dùng `Instant.truncatedTo(MINUTES)` để tạo cửa sổ phút cố định; đây là **phép nhóm trên danh sách đã có đủ dữ liệu**. Khi xử lý stream đang đến liên tục, `groupingBy` trên tập hiện có chưa giải quyết việc **khi nào đóng cửa sổ**, **dữ liệu đến muộn** hoặc **cập nhật kết quả đã công bố**. Các phần tiếp theo bổ sung hợp đồng thời gian cho streaming.

Ngoài ra, ví dụ mặc định dữ liệu đầu vào đã hợp lệ và chưa trùng `eventId`. Pipeline sản xuất cần kiểm tra schema, phân biệt hoàn tiền/điều chỉnh, dedup hoặc áp dụng cập nhật theo đúng semantics trước khi cộng dồn.

## 5. Cửa sổ theo thời điểm phát sinh và theo thời điểm nhận

Một **tumbling window** (cửa sổ không chồng lấn) dài 1 phút gồm các khoảng nửa mở:

```text
[10:00:00, 10:01:00)
[10:01:00, 10:02:00)
[10:02:00, 10:03:00)
```

Timestamp bằng đúng **10:01:00** thuộc cửa sổ **[10:01, 10:02)**, không thuộc cửa sổ trước. Quy ước `[start, end)` cần được giữ nhất quán giữa batch, streaming và kiểm thử.

Với E2 phát sinh **10:00:58** và đến **10:01:12**:

- **Cửa sổ event time:** [10:00, 10:01).
- **Cửa sổ ingestion time:** [10:01, 10:02).
- **Cửa sổ processing time:** tùy lúc toán tử xử lý; nếu worker bắt đầu lúc 10:01:17 thì cũng thuộc [10:01, 10:02), nhưng khi backlog lớn có thể bị đẩy sang phút khác.

### Chọn đồng hồ cho đúng câu hỏi

| Bài toán | Mốc phù hợp | Lý do |
|---|---|---|
| Doanh thu theo giờ khách đặt hàng | Event time | Phản ánh giờ giao dịch thực tế |
| Số thông điệp broker tiếp nhận mỗi phút | Ingestion time tại broker | Đo tải nhận vào của broker |
| Thời gian chờ queue và khả năng tiêu thụ | Ingestion + processing/commit timestamps | Đo tắc nghẽn, lag |
| Dữ liệu cảm biến theo thời điểm đo | Event time của thiết bị, với chính sách đánh giá độ tin cậy | Giữ trình tự đo thực tế |
| Số tác vụ worker hoàn tất mỗi phút | Processing/commit time | Phản ánh công suất thực thi |
| Đối soát cuối ngày theo ngày nghiệp vụ | Event time và timezone nghiệp vụ đã thống nhất | Không bị chuyển ngày do gửi trễ |

Cần thận trọng với **ngày theo múi giờ địa phương**. Ngày kinh doanh 29/11/2026 tại Việt Nam là từ `2026-11-28T17:00:00Z` đến trước `2026-11-29T17:00:00Z`. Dùng `Instant.truncatedTo(DAYS)` theo UTC để lập báo cáo “ngày Việt Nam” có thể làm sai biên ngày. Khi xác định ngày theo múi giờ, chuyển `instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate()` trước khi gom nhóm.

Với múi giờ có daylight saving time (DST), ngày địa phương có thể dài 23 hoặc 25 giờ; cửa sổ ngày lịch phải tuân theo quy tắc timezone, không mặc định mọi ngày bằng đúng 86.400 giây.

## 6. Dữ liệu lệch thứ tự và đến muộn

Độ trễ mạng, đồng bộ ngoại tuyến, retry, buffer, phân vùng và thay đổi tải khiến **thứ tự nhận** khác **thứ tự phát sinh**:

```text
Thứ tự phát sinh:    E4 (10:00:40) -> E1 (10:00:55) -> E2 (10:00:58) -> E3 (10:01:08)
Thứ tự tiếp nhận:    E1 (10:00:57) -> E3 (10:01:09) -> E2 (10:01:12) -> E4 (10:01:45)
```

Cần phân biệt hai ý niệm:

- **Out of order:** một bản ghi có event time cũ hơn một số bản ghi đã quan sát trước đó.
- **Late event:** bản ghi đến sau ngưỡng tiến độ event time hoặc chính sách đóng cửa sổ của engine. “Trễ” phụ thuộc **watermark/cửa sổ/chính sách lateness**, không chỉ vào số giây `receivedAt - occurredAt`.

Một sự kiện có độ trễ truyền 1 phút vẫn có thể được nhận trước khi cửa sổ của nó đóng. Ngược lại, với một stream có watermark tiến rất nhanh, bản ghi chỉ chậm vài giây cũng có thể đến sau khi kết quả cửa sổ được chốt.

### Watermark là gì?

**Watermark** biểu thị nhận định của engine về tiến độ event time: khi watermark đã tiến đến mốc `T`, engine thường coi các sự kiện có event time trước `T` là đến trễ tương đối so với tiến độ đã khai báo. Nó **không chứng minh** chắc chắn rằng không còn dữ liệu cũ đang trên đường tới.

Một chiến lược minh họa cho nguồn có mức sai thứ tự giới hạn là:

```text
watermark ≈ max_event_time_observed - out_of_order_bound
```

Ví dụ engine đã thấy event time lớn nhất **10:05:00** và cấu hình biên sai thứ tự **30 giây**, watermark ước tính **10:04:30**. Với cửa sổ [10:03:00, 10:04:00), end là 10:04:00, engine có thể bắt đầu hoàn tất cửa sổ khi watermark đạt hoặc vượt end. Cửa sổ [10:04:00, 10:05:00) chưa đến mốc kết thúc theo watermark này.

Một sự kiện xảy ra lúc **10:03:58** nhưng mới đến sau đó có thể được coi là **late** đối với cửa sổ [10:03, 10:04). Nó sẽ được xử lý thế nào phụ thuộc vào chính sách cho phép nhận trễ, trạng thái cửa sổ còn lưu và khả năng cập nhật kết quả.

Công thức trên chỉ là **chiến lược đơn giản**, không phải quy luật chung của mọi streaming engine. Trong hệ thống có nhiều partition, watermark đầu ra có thể chịu ảnh hưởng bởi partition chậm nhất, dữ liệu không đều, nguồn idle, checkpoint hoặc chính sách kết hợp watermark. Một partition lâu không có sự kiện có thể làm kết quả cửa sổ bị giữ lại nếu không có cơ chế nhận biết partition idle.

### Watermark khác allowed lateness

- **Out-of-order bound** hỗ trợ engine ước lượng tiến độ event time và khi nào nên phát kết quả theo watermark.
- **Allowed lateness** là khoảng bổ sung mà *một số hệ thống* tiếp tục giữ trạng thái và chấp nhận sự kiện trễ để cập nhật lại kết quả. Hành vi chính xác, mốc tính và mặc định phụ thuộc framework.
- **State retention/TTL** quyết định trạng thái cửa sổ tồn tại bao lâu; nếu dọn quá sớm sẽ không thể cập nhật kết quả cho sự kiện đến sau.

Ví dụ về các lựa chọn nghiệp vụ:

| Chính sách với dữ liệu muộn | Lợi ích | Chi phí hoặc đánh đổi |
|---|---|---|
| Bỏ qua sau khi đóng cửa sổ, ghi metric | Đơn giản, thời gian và state có giới hạn | Có thể thiếu số liệu lịch sử |
| Ghi vào side output/dead-letter để đối soát | Không âm thầm mất sự kiện, dễ kiểm toán | Cần luồng xử lý bù riêng |
| Cập nhật lại aggregate cũ khi late event hợp lệ | Dữ liệu lịch sử đầy đủ hơn | Sink phải hỗ trợ upsert/retraction; người đọc thấy kết quả sửa |
| Chờ thêm trước khi chốt | Giảm số lần sửa và tỷ lệ mất | Độ trễ kết quả cuối cao hơn; giữ state lâu hơn |

Nếu mục tiêu là báo cáo tài chính chính xác, có thể cần phát **kết quả sơ bộ** gần thời gian thực rồi **đối soát/chốt lại** bằng batch. Cần công bố rõ trạng thái provisional/final và thời điểm có thể thay đổi số liệu.

## 7. Chọn event time và ingestion time trong batch, streaming, xử lý phân tán

### Batch: đọc lại dữ liệu lịch sử

Batch thường có tập đầu vào hữu hạn, nên có thể nhóm toàn bộ sự kiện theo event time sau khi đọc đủ snapshot. Tuy nhiên “đọc đủ” phải được định nghĩa: batch chạy lúc 00:05 để tổng hợp ngày hôm trước có thể chưa nhận các giao dịch offline được đồng bộ lúc 03:00.

Một thiết kế đối soát nên có:

1. **Ngày nghiệp vụ** xác định theo `occurredAt` và timezone đã thống nhất.
2. **Watermark đầu vào hoặc cutoff tiếp nhận**: ví dụ chỉ lấy những sự kiện đã vào trước thời điểm khóa snapshot. Cutoff này khác biên của ngày nghiệp vụ.
3. **Chính sách bổ sung lịch sử**: late arrival vào ngày cũ cần chạy lại partition, upsert hoặc phát điều chỉnh.
4. **Dedup và idempotency**: khi chạy lại cùng snapshot không làm cộng doanh thu gấp đôi.
5. **Tính nhất quán khi công bố**: chỉ đánh dấu một phiên bản báo cáo là hoàn tất khi đã commit.

**Ví dụ:** đơn phát sinh 23:59 ngày 28/11 nhưng được nhận 00:03 ngày 29/11. Báo cáo doanh thu 28/11 phải nhận diện đơn theo ngày phát sinh; báo cáo tải tiếp nhận 29/11 vẫn ghi nhận lượt nhận lúc 00:03.

### Streaming: điều tiết tải không được làm thay đổi quá khứ

Một worker bị chậm vì downstream quá tải có thể xử lý lúc 10:05 các sự kiện phát sinh lúc 10:00. Nếu dùng processing time để phân cửa sổ, kết quả có thể dồn sang 10:05 chỉ vì hạ tầng chậm.

Với event-time processing, thời điểm phát sinh được giữ nguyên trong từng bản ghi, còn engine cần chính sách watermark và late data để cân bằng **độ đúng của kết quả** với **độ trễ công bố** và **mức tài nguyên giữ trạng thái**.

### Phân tán: thứ tự cục bộ không phải thứ tự toàn cục

Các partition có thể nhận và xử lý sự kiện song song. Thứ tự tăng dần trên một partition không bảo đảm thứ tự tăng dần trên toàn hệ thống. Trường thời gian một mình cũng không đủ suy ra **quan hệ nhân quả** nếu hai nguồn có đồng hồ khác nhau.

Để join hai stream theo event time, cần hợp đồng rõ ràng:

- Join theo khóa nào? Ví dụ `orderId`, không join chỉ vì timestamp gần nhau.
- Khoảng sai lệch thời gian cho phép là bao nhiêu? Ví dụ payment được liên kết với đơn trong 10 phút theo event time.
- Bên nào có thể đến trước? Cần lưu state cho cả hai phía bao lâu?
- Khi một phía đến quá muộn hoặc không bao giờ đến thì làm gì?
- Retraction/cập nhật kết quả cũ và dedup được sink hỗ trợ thế nào?
- Watermark của mỗi nguồn và cách phối hợp chúng có giữ được khả năng ghép các bản ghi hợp lệ?

Nhiều bộ xử lý streaming dùng watermark của nhánh chậm nhất khi phối hợp nguồn. Đây là một nguy cơ giữ state và tăng độ trễ; chi tiết cần xác nhận với framework cụ thể trước khi cấu hình production.

## 8. Một hợp đồng thời gian dữ liệu có thể kiểm chứng

Một hợp đồng minh họa cho đơn hàng; đây là **mẫu diễn đạt yêu cầu**, không phải cấu hình có thể chạy trực tiếp trong Java Stream API:

```yaml
dataset: order-events
event_identity: eventId
time_fields:
  event_time:
    name: occurredAt
    format: ISO-8601 with explicit offset
    meaning: order accepted by checkout service
    origin: source_business_service
  ingestion_time:
    name: receivedAt
    meaning: first successful acceptance at ingest gateway
    clock: gateway_clock
    preserve_on_replay: true
business_calendar:
  timezone: Asia/Ho_Chi_Minh
window:
  time_basis: event_time
  type: tumbling
  size: 1m
  interval_convention: "[start,end)"
streaming_policy:
  max_expected_out_of_order: 30s
  late_event_handling: side_output_and_reconcile
  watermark_strategy: configured_per_source_and_partition
quality_policy:
  missing_event_time: quarantine
  duplicate_event_id: deduplicate
  timestamp_in_future: validate_against_source_clock_policy
  rejected_records: count_and_audit
output:
  aggregation: sum_amount_by_event_minute
  revision_semantics: explicit_version_or_upsert
```

Không nên đặt arbitrary `max_expected_out_of_order: 30s` rồi mặc định đúng. Phải đo phân bố trễ thực tế và khảo sát nguồn có thiết bị ngoại tuyến, lỗi mạng, backlog hoặc replay. Tài liệu này dùng **30 giây làm ví dụ**; số liệu vận hành quyết định giá trị cuối cùng.

Một điểm cần ghi rõ trong hợp đồng: “timestamp từ gateway” và “timestamp từ thiết bị” không cùng mức độ tin cậy. Nếu nguồn gửi timestamp sai năm hoặc nằm ở tương lai, việc đưa thẳng vào watermark có thể khiến engine chốt sớm hàng loạt cửa sổ, dẫn tới bỏ sót dữ liệu hợp lệ. Cần kiểm soát mức chênh, ghi nguyên gốc để điều tra và chọn cách xử lý theo độ tin cậy từng nguồn.

## 9. Đo lường độ trễ, tính mới và chất lượng timestamp

Với từng sự kiện có `occurredAt`, `receivedAt` và `committedAt`:

```text
ingestion_delay    = receivedAt  - occurredAt
processing_delay   = committedAt - receivedAt
end_to_end_delay   = committedAt - occurredAt
```

Các công thức mô tả quan hệ giữa timestamp, không tự bảo đảm phép đo chính xác xuyên máy. Với khoảng thời gian trong cùng một tiến trình, dùng đồng hồ đơn điệu như `System.nanoTime()` để đo elapsed time; không trừ `nanoTime()` của hai máy khác nhau. Với quan sát xuyên dịch vụ, cần đồng bộ đồng hồ, trace/correlation ID và biết sai số của nguồn.

Một vài metric thực tế:

| Metric | Điều gì cần quan sát |
|---|---|
| `ingestion_delay_seconds` | p50/p95/p99 của khoảng cách event time → nhận, gồm cả giá trị âm/ngoại lệ |
| `ingest_to_commit_seconds` | Chờ hàng đợi + xử lý + ghi đích |
| `event_to_commit_seconds` | Dữ liệu đến tay người đọc mới đến đâu so với sự kiện thực |
| `late_event_total`, `late_event_ratio` | Số/tỷ lệ sự kiện vượt chính sách lateness |
| `invalid_event_time_total` | Timestamp thiếu, sai định dạng, quá khứ/tương lai bất hợp lý |
| `duplicate_event_total` | Replay và bản ghi lặp cần khử |
| `watermark_lag_seconds` | Tiến độ watermark chậm hơn nguồn/đồng hồ quan sát |
| `oldest_unprocessed_event_age_seconds` | Tuổi của backlog |
| `window_revision_total` | Bao nhiêu kết quả cửa sổ phải cập nhật lại |
| `state_size_bytes`, `active_windows` | Chi phí bộ nhớ khi chờ sự kiện muộn |

Đừng chỉ báo cáo độ trễ của các bản ghi xử lý thành công. Nếu các bản ghi “rất trễ” bị loại khỏi đầu ra, percentile trông có vẻ tốt trong khi doanh thu theo ngày thiếu. Phải **đối soát số lượng** accepted/processed/rejected/late/duplicate và theo dõi nơi lưu dữ liệu cần xử lý bù.

Tránh sử dụng `eventId` hoặc `orderId` làm nhãn metric vì cardinality quá lớn; dùng log hoặc trace có định danh để điều tra từng trường hợp.

## 10. Các tình huống cần kiểm thử

| Tình huống | Dữ liệu đưa vào | Kỳ vọng |
|---|---|---|
| Sự kiện vào đúng thứ tự | Event time và ingestion time tăng đều | Phân cửa sổ đúng, không phát sinh trễ giả |
| Đến lệch thứ tự | E3 được nhận trước E2 dù xảy ra sau | Tổng event-time vẫn gán E2 về phút 10:00 |
| Vừa đúng ranh giới | Một event tại 10:01:00 | Thuộc cửa sổ [10:01,10:02), không cộng vào phút 10:00 |
| Đến muộn sau watermark | Event ở cửa sổ đã đến ngưỡng đóng | Áp dụng đúng drop/side output/revision được khai báo |
| Retry trùng `eventId` | Hai bản sao của E2 | Không nhân đôi doanh thu nếu hợp đồng đòi dedup |
| Đồng hồ nguồn chạy nhanh | `occurredAt` nằm trong tương lai so với gateway | Phát hiện và xử lý theo chính sách kiểm soát timestamp |
| Timestamp không có timezone | `2026-11-29 10:00:58` | Từ chối hoặc giải mã theo timezone đã khai báo; không đoán âm thầm |
| Batch chạy lại | Cùng snapshot được chạy hai lần | Kết quả ổn định, không cộng lặp |
| Stream bị backlog | Worker chậm vài phút | Event time không bị viết lại thành processing time; độ trễ và lag có metric |
| Partition idle | Một nguồn ngừng gửi, nguồn khác chạy tiếp | Watermark, cửa sổ và chính sách idle diễn biến như đã cấu hình |
| Sự kiện phát sinh trước nửa đêm, nhận sau nửa đêm | Event 23:59, nhận 00:03 | Gán đúng ngày nghiệp vụ và ngày tiếp nhận tương ứng |

Ngoài kiểm thử dữ liệu nhỏ, cần kiểm tra trên dữ liệu có tỷ lệ trễ thật, phân bố khóa lệch, nhiều cửa sổ đồng thời và tải burst. Độ trễ cho phép càng dài thường càng tốn state/retention; nếu hạ tầng không đủ RAM, checkpoint, storage hoặc khả năng upsert, hệ thống có thể thất bại dù quy tắc event time đúng về mặt lý thuyết.

## 11. Lỗi thường gặp và cách tránh

1. **Dùng `LocalDateTime.now()` làm event time.** Nó chỉ phản ánh đồng hồ của máy đang chạy và không có offset/timezone. Với sự kiện nguồn, cần đọc timestamp nghiệp vụ; với ghi nhận mới tại gateway, dùng `Instant.now()` (từ đồng hồ máy) và xác định rõ vai trò là ingestion time.
2. **Dùng thời gian nhận để tính số liệu lịch sử.** Bản ghi đến chậm bị dịch sang ngày/giờ khác; cần group theo event time khi nghiệp vụ yêu cầu thời điểm phát sinh.
3. **Cho rằng receivedAt phải luôn sau occurredAt.** Đồng hồ lệch có thể tạo chênh lệch âm; phân loại, kiểm soát và điều tra trước khi kết luận dữ liệu lỗi.
4. **Cho rằng mọi sự kiện cũ đều là late.** Late là khái niệm gắn với watermark/cửa sổ; thời gian cũ chưa đủ để quyết định.
5. **Đóng cửa sổ ngay theo giờ tường.** Event time và watermark có thể khác giờ hiện tại; phải dùng chính sách tiến độ sự kiện đã chọn.
6. **Chỉ xử lý retry mà không dedup.** Sự kiện đến hai lần có thể bị cộng hai lần vào kết quả.
7. **Không ghi chính sách chỉnh sửa số liệu đã công bố.** Late event cập nhật báo cáo cần cơ chế phiên bản, upsert/retraction hoặc đối soát rõ ràng.
8. **Quên múi giờ ở biên ngày.** Báo cáo 00:00 địa phương không tương đương 00:00 UTC trong nhiều khu vực.
9. **Lưu trạng thái cửa sổ vô hạn để chờ đủ dữ liệu.** Cần giới hạn retention và chính sách xử lý sự kiện đến sau giới hạn đó.

## 12. Checklist thiết kế

- [ ] Xác định rõ câu hỏi nghiệp vụ cần event time, ingestion time hay processing/commit time.
- [ ] Có tên trường, điểm ghi nhận, timezone/offset, độ tin cậy và quy tắc khi timestamp thiếu/sai.
- [ ] Có ID sự kiện để nhận diện bản ghi trùng; phân biệt với khóa thực thể phục vụ join.
- [ ] Có quy ước ranh giới cửa sổ `[start,end)` và lịch nghiệp vụ theo timezone phù hợp.
- [ ] Đã định nghĩa out-of-order, watermark, allowed lateness, window state retention, idle partition và cách xử lý dữ liệu muộn.
- [ ] Có chiến lược khi dữ liệu đến sau khi kết quả đã công bố: sửa, ghi bù, tái xử lý hoặc bỏ có kiểm toán.
- [ ] Có metric về chênh lệch event/ingestion time, backlog, watermark, thiếu/trùng/late và giới hạn tài nguyên.
- [ ] Đã thử replay, tải cao, dữ liệu tương lai, ranh giới phút/ngày và chạy lại batch để xác minh kết quả.

**Ghi nhớ:** Event time trả lời **“sự kiện xảy ra khi nào?”**; ingestion time trả lời **“hệ thống nhận sự kiện khi nào?”**; processing time trả lời **“hệ thống xử lý sự kiện khi nào?”**. Ba thời điểm có thể khác nhau đáng kể. Chọn đúng mốc thời gian và định nghĩa cách xử lý lệch thứ tự, cửa sổ, dữ liệu muộn sẽ quyết định độ tin cậy của toàn pipeline DATA_PROCESSING.
