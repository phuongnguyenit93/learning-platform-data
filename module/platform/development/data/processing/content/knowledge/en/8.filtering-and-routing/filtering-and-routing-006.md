# Định tuyến bản ghi hợp lệ, bị loại và cần kiểm tra

## 1. Mục đích của định tuyến trong pipeline dữ liệu

Trong module **DATA_PROCESSING**, một pipeline đọc dữ liệu từ collection, tệp, truy vấn hoặc luồng sự kiện, sau đó chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp. Không phải bản ghi đầu vào nào cũng đủ điều kiện đi tiếp đến kết quả cuối cùng. Có bản ghi hoàn toàn hợp lệ, có bản ghi đã xác định không đáp ứng hợp đồng hoặc chính sách, và có bản ghi cần thêm bằng chứng hay xét duyệt.

**Định tuyến bản ghi** (*record routing*) là quá trình đánh giá một bản ghi theo bộ quy tắc được công bố và chuyển nó tới nhánh xử lý phù hợp. Trong bài học, ta sử dụng ba nhánh nghiệp vụ:

1. **VALID / hợp lệ:** đủ trường bắt buộc, đạt các ràng buộc và được phép xử lý tiếp.
2. **REJECTED / bị loại:** có cơ sở xác định không được đưa vào luồng kết quả; lý do bị loại phải rõ ràng.
3. **REVIEW / cần kiểm tra:** chưa thể đưa ra quyết định cuối cùng hoặc có tín hiệu cần thẩm định theo chính sách; giữ bản ghi ở luồng chờ để xử lý bổ sung.

Ví dụ một hệ thống tiếp nhận thanh toán:

| Bản ghi | Điều kiện | Tuyến | Hành động |
| --- | --- | --- | --- |
| Giao dịch USD có đủ ID, số tiền dương, điểm rủi ro 10 | Đạt hợp đồng và chính sách | VALID | Chuyển sang join/tổng hợp và ghi đích |
| Giao dịch thiếu `eventId` | Thiếu khóa để kiểm soát trùng lặp | REJECTED | Lưu thông tin lỗi và cách ly theo quy định |
| Giao dịch của tài khoản bị chặn | Chính sách xác nhận không được xử lý | REJECTED | Lưu quyết định từ chối, không tính vào tổng tiền |
| Giao dịch hợp lệ nhưng điểm rủi ro 90 | Cần xét duyệt theo ngưỡng rủi ro | REVIEW | Đưa vào hàng chờ kiểm tra |
| Giao dịch thiếu điểm rủi ro nhưng đủ thông tin khác | Chính sách cho phép xét duyệt khi thiếu kết quả đánh giá | REVIEW | Chờ bổ sung thông tin hoặc quyết định |
| Kho dữ liệu đánh giá rủi ro tạm mất kết nối | Lỗi hạ tầng chưa tạo được quyết định | Chưa phân tuyến nghiệp vụ | Retry có backoff, pause hoặc dừng theo chính sách |

Điều cốt lõi là **mỗi nhánh có một ý nghĩa và vòng đời riêng**. Một bản ghi đi vào REVIEW chưa phải giao dịch hợp lệ; một bản ghi REJECTED vì sai hợp đồng khác với một bản ghi bị từ chối bởi quy định nghiệp vụ. Vì vậy, ngoài tên tuyến cần giữ **mã lý do** và thông tin nguồn gốc.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt `filter`, `validate`, `classify` và `route`; thiết kế kết quả phân loại không mơ hồ.
- Xây dựng bảng quy tắc với thứ tự ưu tiên, điều kiện thiếu dữ liệu và đường xử lý lỗi.
- Viết bộ định tuyến ba nhánh bằng Java 17, Java Collections và Stream API.
- Duy trì metadata, reason code, khả năng kiểm tra và xét duyệt lại.
- Thiết kế đường ghi đầu ra, checkpoint và idempotency cho batch, streaming và xử lý phân tán.
- Đối soát số bản ghi, thử nghiệm các ca biên và phát hiện việc rơi mất dữ liệu giữa các tuyến.

## 2. Phân biệt lọc, kiểm tra hợp lệ, phân loại và định tuyến

Các thao tác này thường được viết nối nhau nhưng trả lời những câu hỏi khác nhau.

| Thao tác | Câu hỏi | Kết quả điển hình |
| --- | --- | --- |
| `filter(predicate)` | Bản ghi có thỏa điều kiện để giữ trong luồng này? | Giữ hoặc bỏ khỏi Stream hiện tại |
| Validation | Bản ghi có đúng schema, kiểu, miền giá trị, điều kiện liên trường? | Hợp lệ hoặc danh sách lỗi |
| Classification | Bản ghi thuộc nhóm nào dựa trên chính sách? | VALID, REJECTED, REVIEW kèm lý do |
| Routing | Quyết định đó phải đến sink/queue/hàng chờ nào? | Ghi bản ghi, kết quả và metadata đến đích tương ứng |

Ví dụ:

~~~java
List<Payment> accepted = payments.stream()
    .filter(p -> p.amount().signum() > 0)
    .toList();
~~~

Đoạn mã này **không lưu lý do** vì sao một giao dịch bị bỏ khỏi tập kết quả; nếu dùng như một bước kiểm tra tính hợp lệ trong sản xuất, rất khó đối soát giao dịch thất bại. Khi cần theo dõi mọi bản ghi, hãy dùng **hàm phân loại trả về quyết định có cấu trúc**, rồi tách nhánh dựa trên quyết định đó.

Với đúng **hai nhóm** và chính sách đơn giản, `Collectors.partitioningBy` có thể phù hợp. Với **ba tuyến**, `Collectors.groupingBy` theo một `enum` hoặc bộ gom có cấu trúc sẽ rõ ràng hơn. `Stream.filter` vẫn hữu ích ở **sau** bước phân loại để lấy bản ghi đã thuộc một nhánh xác định.

### 2.1. “Bị loại” không đồng nghĩa với “bị lỗi kỹ thuật”

Phân biệt ít nhất bốn tình huống:

- **Dữ liệu không đúng hợp đồng**: thiếu field bắt buộc, giá trị không parse được, timestamp không hợp lệ. Có thể định tuyến REJECTED và đưa vào quarantine để sửa nguồn hoặc nhập lại.
- **Từ chối theo chính sách nghiệp vụ**: thông tin đúng cấu trúc nhưng giao dịch vi phạm quy định được xác nhận. Cần mã lý do và bản ghi audit.
- **Cần thẩm định**: dữ liệu đủ để nhận biết sự kiện nhưng chưa đủ để chấp thuận/từ chối, hoặc đạt ngưỡng phải kiểm tra. Định tuyến REVIEW.
- **Lỗi vận hành tạm thời**: mất kết nối broker, timeout database, dịch vụ phụ thuộc không sẵn sàng. Nên **retry/pause** theo chính sách, không tự xem đây là lý do nghiệp vụ để loại một bản ghi.

Một triển khai có thể có nhiều sink vật lý như accepted topic, rejected archive, review queue, technical retry queue và DLQ. Việc bài học dùng **ba tuyến nghiệp vụ** không có nghĩa mọi lỗi đều phải bị ép thành một trong ba tuyến.

## 3. Hợp đồng đầu vào và đầu ra của bộ định tuyến

Để định tuyến nhất quán, cần công bố **hợp đồng đầu vào**:

- `eventId` dùng nhận diện sự kiện và hỗ trợ idempotency.
- `customerId` là khóa khách hàng đã được chuẩn hóa theo hợp đồng.
- `amount` được biểu diễn dạng decimal chính xác, có đơn vị tiền rõ ràng.
- `currency` thuộc tập mã được phép.
- `riskScore` có thể thiếu theo hợp đồng ví dụ; khi có phải trong khoảng 0–100.
- `blocked` là trạng thái chặn được xác nhận từ chính sách tại thời điểm đánh giá.
- `eventTime` xác định thời điểm sự kiện, không mặc nhiên là thời điểm hệ thống nhận.

**Đầu ra** không chỉ là `boolean`. Một kết quả phân loại nên có:

| Thành phần | Vai trò |
| --- | --- |
| `route` | VALID, REJECTED hoặc REVIEW |
| `reasonCode` | Mã máy đọc được như `INVALID_AMOUNT`, `BLOCKED_ACCOUNT`, `HIGH_RISK` |
| `sourceId` / `eventId` | Dùng truy vết và đối chiếu với bản ghi nguồn |
| `normalizedRecord` | Bản ghi đã được chuyển sang mô hình chuẩn, khi chuyển đổi thành công |
| `schemaVersion` | Phiên bản schema của payload |
| `policyVersion` | Phiên bản luật dùng để phân tuyến |
| `sourcePosition` | Tệp + dòng, truy vấn + cursor hoặc topic/partition/offset |
| `decisionTime` | Thời điểm quyết định để phục vụ audit; không nên ảnh hưởng ngầm đến nội dung quyết định |
| `errorDetails` | Thông tin chẩn đoán đã giới hạn và bảo vệ dữ liệu nhạy cảm |

Ví dụ envelope định tuyến:

~~~json
{
  "eventId": "pay-102",
  "route": "REVIEW",
  "reasonCode": "HIGH_RISK",
  "schemaVersion": 2,
  "policyVersion": "risk-policy-v3",
  "source": {
    "type": "event",
    "topic": "payments",
    "partition": 1,
    "offset": 10520
  }
}
~~~

Đây chỉ là metadata minh họa, **không thay thế payload gốc** cần lưu an toàn nếu quy trình kiểm tra lại yêu cầu dữ liệu đó. Không ghi đầy đủ thông tin thanh toán hoặc dữ liệu cá nhân nhạy cảm vào log công khai.

## 4. Thiết kế quy tắc phân loại và thứ tự ưu tiên

Một bộ định tuyến cần tạo đúng một **quyết định cuối cùng ở thời điểm đánh giá** cho mỗi bản ghi đã đủ điều kiện để phân loại. Khi có nhiều điều kiện cùng đúng, phải biết điều kiện nào ưu tiên.

Chính sách minh họa của bài:

1. **Thiếu hoặc sai hợp đồng cốt lõi** như `eventId` trống, số tiền không hợp lệ: REJECTED.
2. **Bị cấm theo quy định nghiệp vụ** như tài khoản đã bị chặn: REJECTED.
3. **Thiếu kết quả đánh giá có thể bổ sung** như `riskScore == null`: REVIEW.
4. **Điểm rủi ro trong khoảng hợp lệ và >= 80**: REVIEW.
5. **Còn lại**: VALID.

Đây là ví dụ giả định cho giáo dục. Trong sản phẩm thực tế, điểm rủi ro, điều kiện chặn, ý nghĩa của giá trị thiếu và quyền quyết định phải do nghiệp vụ, an toàn dữ liệu và vận hành xác nhận.

### 4.1. Bảng quyết định

| Điều kiện cốt lõi | Tài khoản bị chặn | Điểm rủi ro | Quyết định | Lý do |
| --- | --- | --- | --- | --- |
| Không hợp lệ | Bất kỳ | Bất kỳ | REJECTED | `INVALID_* / MISSING_FIELD` |
| Hợp lệ | Có | Bất kỳ | REJECTED | `BLOCKED_ACCOUNT` |
| Hợp lệ | Không | Thiếu (`null`) | REVIEW | `MISSING_RISK_SCORE` |
| Hợp lệ | Không | Ngoài 0–100 | REJECTED | `INVALID_RISK_SCORE` |
| Hợp lệ | Không | Từ 80 đến 100 | REVIEW | `HIGH_RISK` |
| Hợp lệ | Không | Từ 0 đến 79 | VALID | `ACCEPTED` |

Nếu một bản ghi vừa có `amount` sai vừa bị chặn, **nhánh cốt lõi sai hợp đồng** thắng trong chính sách này. Lý do phụ vẫn có thể được ghi an toàn để điều tra, nhưng chỉ xuất một **mã lý do chính** nhằm giữ quyết định rõ ràng. Nếu nghiệp vụ muốn lưu tất cả lỗi, có thể trả về danh sách `Violation` kèm `primaryReason` được chọn bằng thứ tự ưu tiên công bố.

Điểm đáng chú ý: giá trị `riskScore` là một trường tùy chọn **theo hợp đồng ví dụ**. Thiếu `amount` thì REJECTED, nhưng thiếu điểm rủi ro thì REVIEW. Không có quy tắc chung rằng `null` luôn là lỗi hay luôn được thay bằng giá trị mặc định.

### 4.2. Tính đầy đủ, không chồng lấn và ổn định

Một bộ quy tắc tốt cần có ba thuộc tính:

- **Đầy đủ** (*exhaustive*): mọi input có thể phân loại đều đến một tuyến hợp lệ hoặc một nhánh lỗi kỹ thuật đã được định nghĩa.
- **Duy nhất tại thời điểm đánh giá** (*exclusive outcome*): không vừa phát bản ghi vào VALID vừa phát vào REVIEW do hai điều kiện cạnh tranh; nếu cần nhiều mục đích giao hàng, phải đặt chúng sau một quyết định thống nhất.
- **Ổn định** (*deterministic*) với cùng input và `policyVersion`: tránh kết quả phụ thuộc thứ tự duyệt của `HashMap`, locale mặc định, `LocalDate.now()` hoặc dữ liệu tham chiếu thay đổi mà không ghi nhận phiên bản.

Quyết định có thể thay đổi **sau khi có thông tin mới** hoặc sau quá trình duyệt; sự thay đổi đó là một sự kiện trạng thái mới, không có nghĩa một lần đánh giá được phép trả về hai tuyến đồng thời.

~~~mermaid
flowchart TD
    A["Bản ghi + metadata nguồn"] --> B["Parse / chuẩn hóa / validate"]
    B -->|Sai hợp đồng| R["REJECTED: reason + quarantine"]
    B -->|Đạt| C{"Bị chặn theo chính sách?"}
    C -->|Có| R2["REJECTED: quyết định nghiệp vụ"]
    C -->|Không| D{"Thiếu riskScore?"}
    D -->|Có| Q["REVIEW: cần bổ sung"]
    D -->|Không| E{"Điểm ngoài 0–100?"}
    E -->|Có| R
    E -->|Không| F{"Điểm >= 80?"}
    F -->|Có| Q
    F -->|Không| V["VALID: xử lý tiếp"]
~~~

## 5. Triển khai Java 17: quyết định ba nhánh

Ví dụ sau dùng `record`, `enum`, `BigDecimal`, `List` và Stream API của Java 17. **Chỉ hỗ trợ USD**, số tiền dương tối đa hai chữ số thập phân và ngưỡng xem xét 80. Đây là hợp đồng giả định của bài.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class ThreeWayRoutingExample {

    enum Route { VALID, REJECTED, REVIEW }

    enum Reason {
        ACCEPTED,
        NULL_RECORD,
        MISSING_REQUIRED_FIELD,
        INVALID_AMOUNT,
        UNSUPPORTED_CURRENCY,
        MISSING_EVENT_TIME,
        BLOCKED_ACCOUNT,
        INVALID_RISK_SCORE,
        MISSING_RISK_SCORE,
        HIGH_RISK
    }

    record RawPayment(
        String eventId,
        String customerId,
        String amountText,
        String currency,
        Integer riskScore,
        boolean blocked,
        Instant eventTime
    ) {}

    record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Integer riskScore,
        Instant eventTime
    ) {}

    record Decision(
        Route route,
        Reason reason,
        RawPayment source,
        Payment normalized
    ) {}

    static boolean missing(String text) {
        return text == null || text.isBlank();
    }

    static Decision rejected(RawPayment row, Reason reason) {
        return new Decision(Route.REJECTED, reason, row, null);
    }

    static Decision classify(RawPayment row) {
        if (row == null) {
            return rejected(null, Reason.NULL_RECORD);
        }
        if (missing(row.eventId()) || missing(row.customerId())
                || missing(row.amountText()) || missing(row.currency())) {
            return rejected(row, Reason.MISSING_REQUIRED_FIELD);
        }
        if (row.eventTime() == null) {
            return rejected(row, Reason.MISSING_EVENT_TIME);
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(row.amountText());
        } catch (NumberFormatException ex) {
            return rejected(row, Reason.INVALID_AMOUNT);
        }
        if (amount.signum() <= 0 || amount.scale() > 2) {
            return rejected(row, Reason.INVALID_AMOUNT);
        }
        if (!"USD".equals(row.currency())) {
            return rejected(row, Reason.UNSUPPORTED_CURRENCY);
        }
        if (row.blocked()) {
            return rejected(row, Reason.BLOCKED_ACCOUNT);
        }

        Integer risk = row.riskScore();
        if (risk != null && (risk < 0 || risk > 100)) {
            return rejected(row, Reason.INVALID_RISK_SCORE);
        }

        Payment normalized = new Payment(
            row.eventId(), row.customerId(), amount,
            row.currency(), risk, row.eventTime()
        );
        if (risk == null) {
            return new Decision(
                Route.REVIEW, Reason.MISSING_RISK_SCORE, row, normalized
            );
        }
        if (risk >= 80) {
            return new Decision(
                Route.REVIEW, Reason.HIGH_RISK, row, normalized
            );
        }
        return new Decision(
            Route.VALID, Reason.ACCEPTED, row, normalized
        );
    }

    static Map<Route, List<Decision>> routeBatch(
            List<RawPayment> rows) {
        // Mỗi input được phân loại một lần trước khi chia tuyến.
        return rows.stream()
            .map(ThreeWayRoutingExample::classify)
            .collect(Collectors.groupingBy(Decision::route));
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-29T01:00:00Z");
        List<RawPayment> rows = List.of(
            new RawPayment("p-1", "c-1", "12.50",
                "USD", 10, false, time),
            new RawPayment("p-2", "c-1", "7.25",
                "USD", 20, false, time),
            new RawPayment("p-3", "c-2", "9.00",
                "USD", 10, true, time),
            new RawPayment("p-4", "c-2", "abc",
                "USD", 10, false, time),
            new RawPayment("p-5", "c-3", "20.00",
                "USD", 90, false, time),
            new RawPayment("p-6", "c-3", "15.00",
                "USD", null, false, time)
        );

        Map<Route, List<Decision>> buckets = routeBatch(rows);
        for (Route route : Route.values()) {
            System.out.println(route + ": "
                + buckets.getOrDefault(route, List.of()).size());
        }
        // VALID: 2
        // REJECTED: 2
        // REVIEW: 2

        BigDecimal acceptedTotal = buckets
            .getOrDefault(Route.VALID, List.of()).stream()
            .map(d -> d.normalized().amount())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println(acceptedTotal); // 19.75
    }
}
~~~

### 5.1. Tại sao ví dụ dùng Decision?

`Decision` giữ **tuyến**, **mã lý do**, **bản ghi nguồn** và **bản ghi đã chuẩn hóa nếu có**. Cấu trúc này giúp:

- Tách quyết định nghiệp vụ khỏi cách ghi vào tệp, database hoặc topic.
- Tính metric theo `route` và `reason`, thay vì chỉ đếm số phần tử còn lại sau `filter`.
- Đưa REVIEW tới bước bổ sung thông tin mà vẫn biết nguồn phát sinh.
- Phân biệt bản ghi không parse được (`normalized == null`) với bản ghi đã chuẩn hóa nhưng đang chờ xét duyệt.
- Kiểm thử hàm `classify` như một phép biến đổi không gây side effect.

**Không in hoặc log nguyên bản `Decision` trong sản xuất** nếu `RawPayment` chứa dữ liệu nhạy cảm. Ví dụ sử dụng dữ liệu giả và chỉ in số lượng, tổng tiền.

### 5.2. Vì sao không ghi sink ngay trong map?

Có thể viết:

~~~java
rows.stream().map(row -> {
    Decision result = classify(row);
    sendToDestination(result); // Side effect, ví dụ minh họa không triển khai.
    return result;
});
~~~

Nhưng biểu thức trung gian `map` **không chạy** nếu không có terminal operation; hơn nữa khi retry hoặc chạy song song, side effect có thể thực hiện lại, sai thứ tự hoặc bị bỏ dở. Thiết kế tốt hơn là **phân loại trước**, sau đó dùng một bước ghi đầu ra rõ ràng với cơ chế retry, transaction và idempotency phù hợp. Với dữ liệu lớn hoặc streaming, không nhất thiết phải gom toàn bộ `Decision` vào `Map` trong RAM; có thể xử lý theo từng lô giới hạn hoặc framework streaming.

### 5.3. Nếu không muốn giữ toàn bộ bản ghi trong bộ nhớ

`routeBatch` dùng `groupingBy` để giải thích rõ ba nhánh, nhưng sẽ giữ mọi kết quả trong RAM. Một pipeline nhập tệp lớn có thể thực hiện:

1. Đọc một bản ghi.
2. Gọi `classify` đúng một lần.
3. Đưa `Decision` vào buffer có giới hạn của tuyến tương ứng.
4. Flush buffer sang sink theo lô; chỉ đánh dấu tiến độ sau khi mọi tuyến liên quan đã ghi bền vững.
5. Cập nhật metric và tiếp tục bản ghi tiếp theo.

Nếu một tuyến như REVIEW ghi chậm hơn hai tuyến còn lại, cần **backpressure hoặc buffer giới hạn**; không được âm thầm bỏ bản ghi REVIEW để cho VALID tiếp tục vô hạn.

## 6. Quy tắc quyết định: ưu tiên, nhiều lỗi và trường hợp chưa biết

### 6.1. Chọn một lý do chính hay nhiều lý do?

Một bản ghi có thể đồng thời vi phạm nhiều điều kiện: thiếu `customerId`, `amount` sai và `riskScore` không thuộc miền hợp lệ. Hai chiến lược:

- **Fail-fast**: trả về lý do đầu tiên theo thứ tự ưu tiên. Đơn giản, rẻ và có hành vi xác định.
- **Collect-all**: thu thập tất cả vi phạm có thể xác định an toàn, rồi chọn `primaryReason` theo một thứ tự ưu tiên cố định. Hữu ích cho việc sửa dữ liệu hàng loạt.

Khi collect-all, không nên gọi dịch vụ phụ thuộc tốn chi phí hoặc có side effect chỉ để thu đủ lý do nếu bản ghi đã sai hợp đồng cốt lõi. Cũng không nên công khai mọi chi tiết xác minh rủi ro trong kết quả trả về cho bên không có quyền.

### 6.2. Phân biệt không biết với sai

Với một trường `riskScore`, ba trạng thái khác nhau:

- `riskScore = 20`: có kết quả và hợp lệ.
- `riskScore = null`: thiếu kết quả đánh giá; ví dụ cho phép REVIEW.
- `riskScore = -10`: kết quả có giá trị nhưng vi phạm miền dữ liệu; REJECTED.

Nếu bất kỳ trường thiếu nào cũng được đổi thành 0, bản ghi chưa được đánh giá rủi ro sẽ bị nhận là rủi ro thấp và đi nhầm tuyến VALID.

**Hệ thống phụ thuộc tạm lỗi** cũng khác với `riskScore = null` đã được công bố trong payload. Nếu không lấy được riskScore vì API timeout, trước tiên cần có chính sách retry/timeout/circuit breaker; chỉ chuyển REVIEW khi doanh nghiệp cho phép một quyết định chờ được tạo từ sự cố phụ thuộc đó.

### 6.3. Khi chính sách thay đổi

Nếu ngưỡng REVIEW đổi từ 80 xuống 70, cùng bản ghi `riskScore = 75` có thể chuyển từ VALID sang REVIEW. Bởi vậy cần:

- Gắn `policyVersion` vào quyết định, lưu ngày hiệu lực và người/luồng phê duyệt chính sách.
- Khi replay, xác định muốn tái lập **quyết định lịch sử** theo luật cũ hay tái đánh giá theo luật hiện tại.
- Kiểm thử ảnh hưởng đến số bản ghi từng tuyến và các tổng hợp đã công bố.
- Định nghĩa cách xử lý những quyết định VALID đã ghi xuống sink nếu cần rút lại sau khi tái đánh giá.

Không tự cập nhật ngưỡng cục bộ ở từng worker phân tán trong khi các node khác vẫn dùng quy tắc cũ mà không có cơ chế phối hợp.

## 7. Tổ chức đầu ra và vòng đời của ba tuyến

### 7.1. VALID: tuyến đi tiếp vào xử lý dữ liệu

Bản ghi VALID có thể tiếp tục:

- Chuẩn hóa cuối cùng, biến đổi, tính thuộc tính dẫn xuất.
- Join với dữ liệu tham chiếu, phân nhóm theo khóa hoặc thời gian.
- Tổng hợp theo currency, customer hoặc window.
- Ghi vào database, tệp xuất hoặc topic kết quả.

Điều kiện để nhận VALID phải đủ mạnh cho các thao tác downstream. Ví dụ một thanh toán `currency == "USD"` và số tiền hợp lệ có thể được cộng vào tổng USD; nếu hỗ trợ thêm EUR, phải nhóm theo currency hoặc có bước chuyển đổi tỷ giá được định nghĩa. Không được cộng USD và EUR chỉ vì cả hai đều có `BigDecimal`.

### 7.2. REJECTED: lý do và khả năng điều tra

Tuyến REJECTED có thể cần hai cách lưu trữ tùy loại lý do:

| Loại bị loại | Nơi lưu gợi ý | Khả năng xử lý lại |
| --- | --- | --- |
| Sai schema/định dạng | Quarantine có metadata nguồn và thông tin lỗi | Có thể reprocess sau khi sửa parser/dữ liệu |
| Vi phạm ràng buộc chắc chắn | Bảng lỗi dữ liệu và bộ đếm | Reprocess khi nguồn được sửa có kiểm soát |
| Bị chặn theo chính sách | Audit của quyết định từ chối | Cần quyết định mới/điều kiện mới trước khi đổi tuyến |
| Bản ghi trùng đã xử lý | Dấu vết duplicate/dedup theo khóa | Không cộng lại; có thể trả kết quả idempotent |

**DLQ (Dead Letter Queue)** thường dùng để cách ly bản ghi không xử lý được sau chính sách retry hoặc lỗi có tính cố định. Đây là một cơ chế vận hành, không phải tên đồng nghĩa với “bị từ chối” về nghiệp vụ. Có thể dùng DLQ cho lỗi parse, nhưng không tự đưa mọi giao dịch bị chặn vào DLQ và mặc định retry vô hạn.

### 7.3. REVIEW: hàng đợi xét duyệt và trạng thái quyết định

Bản ghi REVIEW cần một vòng đời riêng, chẳng hạn:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_REVIEW
    PENDING_REVIEW --> NEEDS_INFORMATION: Thiếu tài liệu
    NEEDS_INFORMATION --> PENDING_REVIEW: Đã bổ sung
    PENDING_REVIEW --> APPROVED: Quyết định duyệt
    PENDING_REVIEW --> DECLINED: Quyết định từ chối
    PENDING_REVIEW --> EXPIRED: Quá hạn theo chính sách
    APPROVED --> [*]
    DECLINED --> [*]
    EXPIRED --> [*]
~~~

Khi **APPROVED**, hệ thống phải áp dụng điều kiện đã được duyệt để phát hành bản ghi tới downstream **đúng một lần theo khóa nghiệp vụ**, không chỉ copy lại bản ghi vào tuyến VALID mà bỏ qua kiểm tra dữ liệu đã đổi phiên bản. Khi **DECLINED**, ghi quyết định với mã lý do; khi **EXPIRED**, xử lý theo quy định được công bố, không mặc định phê duyệt.

Hồ sơ REVIEW nên có `reviewId`, `eventId`, `policyVersion`, trạng thái, thời điểm tạo, hạn xử lý, bằng chứng và dấu vết người/hệ thống quyết định theo phân quyền. Cần chống hai người phê duyệt đồng thời bằng version/optimistic locking hoặc transaction phù hợp.

Nếu người dùng/nhân viên sửa dữ liệu nguồn trong quá trình duyệt, hãy ghi nhận phiên bản bản ghi đã xét; khi dữ liệu đổi, có thể cần đánh giá lại thay vì sử dụng kết luận của phiên bản cũ.

## 8. Định tuyến trong batch: đảm bảo không rơi mất bản ghi

Batch thường nhận một tập hữu hạn: một tệp, snapshot truy vấn hoặc `List`. Mục tiêu là khi batch được đánh dấu hoàn tất, mọi bản ghi đã đọc phải có kết quả rõ ràng.

Một thiết kế khả thi:

~~~mermaid
flowchart LR
    S["Batch input + batchId"] --> C["Classify một lần"]
    C --> V["VALID sink"]
    C --> R["REJECTED archive"]
    C --> Q["REVIEW queue"]
    V --> K["Đối soát + commit batch"]
    R --> K
    Q --> K
~~~

Bước **commit batch** chỉ nên thực hiện khi các sink cần thiết đã xác nhận kết quả bền vững. Nếu ghi VALID thành công nhưng ghi REVIEW thất bại, đánh dấu cả batch hoàn thành sẽ làm mất những bản ghi REVIEW.

Giải pháp tùy hạ tầng gồm transaction trong cùng hệ CSDL, staging + atomic publish, outbox hoặc mỗi sink dùng khóa idempotency để chấp nhận ghi lại. Không có cơ chế chung bảo đảm transaction xuyên qua ba hệ thống độc lập; cần mô tả rõ **phạm vi atomicity** đang có.

### 8.1. Công thức đối soát số lượng

Nếu mỗi bản ghi đã đọc được **phân tuyến đúng một lần theo lần xử lý cuối cùng** và chưa có nhánh đang chờ retry, ta có:

\[
N_{\mathrm{input}}
= N_{\mathrm{VALID}}
+ N_{\mathrm{REJECTED}}
+ N_{\mathrm{REVIEW}}
\]

Ví dụ batch 6 bản ghi từ mã Java ở mục 5:

\[
6 = 2 + 2 + 2
\]

Nếu có bản ghi tạm thời chưa phân loại vì lỗi hạ tầng, công thức cần thêm `N_pending` và trạng thái chưa hoàn tất; nếu có duplicate event trong đầu vào, cần phân biệt đếm theo **lần xuất hiện của bản ghi** với đếm theo **eventId duy nhất**.

Trong hệ thống có retry, một bản ghi có thể được đọc nhiều lần; metric `processing_attempts` không thể thay cho `unique_input_records`. Đối soát nên dựa trên batch ID + vị trí nguồn hoặc khóa hợp đồng, đồng thời có bộ đếm riêng cho số lần retry.

### 8.2. Đối soát giá trị

Ngoài đếm số bản ghi, với các giao dịch hợp lệ phải kiểm tra **tổng tiền theo currency** trước/sau các bước transform hoặc aggregation. Tổng tiền ở tuyến VALID không được bao gồm khoản đang chờ REVIEW hay bản ghi REJECTED. Nếu các bản ghi REVIEW được duyệt sau đó, kết quả tổng hợp cần có cơ chế cập nhật hoặc bổ sung idempotent theo ngày/cửa sổ phù hợp.

Một báo cáo cần nói rõ liệu số liệu là **đã duyệt**, **đang chờ duyệt** hay **tổng yêu cầu tiếp nhận**, tránh gộp các trạng thái có ý nghĩa khác nhau.

## 9. Định tuyến trên luồng sự kiện và hệ thống phân tán

### 9.1. At-least-once, offset và ghi vào nhiều đích

Trong streaming, broker có thể phát lại một sự kiện sau restart, consumer rebalance hoặc retry. Với cơ chế **at-least-once**, bản ghi có thể được xử lý nhiều lần dù đầu vào logic chỉ có một sự kiện.

Giả sử consumer đọc offset 128:

1. Đọc bản ghi và metadata `topic/partition/offset`.
2. Giải mã schema và phân loại thành một `Decision`.
3. Ghi quyết định vào tuyến tương ứng bằng khóa idempotent, ví dụ `eventId + policyVersion` theo hợp đồng.
4. Đợi sink ghi thành công bền vững.
5. Commit offset/checkpoint theo thứ tự đã xử lý của partition.

Nếu consumer dừng sau bước 3 nhưng trước bước 5, bản ghi có thể phát lại; sink phải nhận biết đây là lần ghi trùng chứ không tạo thêm giao dịch hoặc thêm hồ sơ REVIEW không cần thiết.

**Không thể suy ra exactly-once cho mọi sink chỉ từ việc broker có transaction.** Phải xác định ranh giới của các thao tác được transaction bảo vệ, cách kết hợp với database/queue bên ngoài, và có cần outbox hoặc upsert idempotent hay không.

### 9.2. Ordering, keyed state và thay đổi kết luận

Cùng một `eventId` có thể có phiên bản trạng thái khác nhau: ban đầu REVIEW, sau đó APPROVED hoặc DECLINED. Đó là **các sự kiện nghiệp vụ khác nhau**, không phải hai bản ghi trùng cần loại bừa bãi.

Cần khóa trạng thái theo `reviewId` hoặc khóa nghiệp vụ phù hợp, cùng số phiên bản cập nhật để từ chối các bản tin cũ đến sau bản tin mới. Ví dụ `reviewVersion=3` không được bị ghi đè bởi bản tin `reviewVersion=2` đến trễ.

Trong hệ thống phân tán:

- Quy tắc phân loại phải đồng nhất giữa các worker, kể cả phiên bản chính sách và dữ liệu tham chiếu.
- Key partition cần ổn định nếu quyết định cùng thực thể phải được xử lý theo thứ tự.
- Rebalance hoặc scale-out không được làm mất trạng thái chờ REVIEW hay bản ghi chưa commit.
- Hệ thống có thể phải tách **source offset** khỏi **business event identity**: cùng event có thể xuất hiện ở offset khác khi replay hoặc re-publish.
- Nếu một nhánh đầy/backpressure, không được thả bản ghi khỏi bộ nhớ rồi commit offset khi nó chưa được ghi bền vững.

### 9.3. Event time, cửa sổ và dữ liệu đến muộn

Khi phân tuyến liên quan đến cửa sổ thời gian, cần phân biệt:

- `eventTime`: thời điểm sự kiện xảy ra.
- `ingestTime`: thời điểm hệ thống tiếp nhận.
- `decisionTime`: thời điểm bộ quy tắc tạo quyết định hoặc người duyệt ra quyết định.

Giả sử đơn đặt hàng lúc 09:02 nhưng được duyệt lúc 09:20. Nếu báo cáo doanh thu theo **thời điểm đơn được tạo**, khoản đó có thể cần điều chỉnh cửa sổ `[09:00,09:05)`; nếu theo **thời điểm phê duyệt**, khoản đó thuộc cửa sổ khác. Chọn một ý nghĩa và công bố; không lẫn hai trường thời gian.

Streaming framework có thể dùng **watermark**, allowed lateness và update/retraction để xử lý kết quả đến sau khi cửa sổ đã đóng. Không mặc định chỉ cần gọi `filter` và `groupingBy` của Java Stream API là có các tính năng này.

### 9.4. Backpressure và nhánh REVIEW chậm

REVIEW thường chậm do cần dịch vụ bổ sung hoặc con người xử lý. Nếu hệ thống ghi REVIEW queue nhanh hơn tốc độ giải quyết, độ dài hàng đợi sẽ tăng. Cần theo dõi queue depth, tuổi bản ghi, tỷ lệ quá hạn và tốc độ hoàn tất; xác định TTL/SLA và chiến lược leo thang.

Nếu nguồn vào nhanh hơn sink bất kỳ, cần giới hạn buffer, batch size, concurrency hoặc tạm dừng tiêu thụ. **Bỏ bản ghi REVIEW hoặc tự chuyển VALID khi queue đầy** không phải cơ chế giảm tải chấp nhận được trừ khi hợp đồng nghiệp vụ công bố rõ hành vi đó và chấp nhận hệ quả.

## 10. Thực thi quy tắc có thể thay đổi và kiểm chứng được

### 10.1. Cố định phiên bản và tham số

Các tham số như `riskThreshold=80`, tập currency hỗ trợ, tập trạng thái blocked hay quy tắc thiếu risk score cần được xem là **chính sách có phiên bản**. Để bảo đảm kết quả lặp lại được:

- Truyền policy vào classifier hoặc gắn `policyVersion` cho từng batch/checkpoint.
- Không gọi `Locale.getDefault()` hoặc `LocalDate.now()` như một điều kiện ẩn nếu không có yêu cầu.
- Với bảng tham chiếu (ví dụ trạng thái chặn), lưu `snapshotId` hoặc cách xác định thời điểm hiệu lực.
- Nếu policy đổi giữa batch, phải xác định bắt đầu áp dụng từ điểm cắt nào, tránh một batch chứa kết quả không giải thích được.

### 10.2. Phân tách logic thuần và kết nối bên ngoài

Hàm `classify(row)` trong ví dụ là **pure transformation** trong phạm vi dữ liệu được cung cấp: không ghi database, không gọi HTTP và không dùng biến trạng thái toàn cục. Nếu cần kiểm tra trạng thái bị chặn qua một dịch vụ bên ngoài, hãy lấy kết quả qua một bước enrichment riêng, kiểm soát timeout/retry và đưa dữ liệu đó cùng version vào classifier.

Cách tổ chức này giúp test nhanh, nhất quán giữa batch và streaming, đồng thời tránh việc mỗi lần replay lại hỏi một dịch vụ theo dữ liệu hiện tại rồi nhận kết quả khác mà không biết lý do.

### 10.3. Bảo vệ dữ liệu và quyền truy cập

Bản ghi REVIEW hoặc REJECTED có thể chứa dữ liệu không hợp lệ, nhạy cảm hoặc thông tin cho biết hệ thống đánh giá gian lận. Vì vậy:

- Ghi lý do bằng mã máy đọc được, tránh lưu toàn bộ payload trong log mở.
- Hạn chế quyền đọc queue và hồ sơ REVIEW; ghi audit đối với người xem và người đưa ra quyết định.
- Không đưa thông tin đánh giá rủi ro chi tiết vào phản hồi mà đối tượng không có quyền truy cập.
- Xác định thời hạn lưu trữ, xử lý xóa dữ liệu và giới hạn số lần retry theo chính sách nội bộ.

## 11. Các lỗi thiết kế thường gặp

**Dùng `filter` làm mất dấu vết.** Dữ liệu sai hợp đồng biến mất khỏi Stream; báo cáo chỉ còn số VALID và không biết vì sao thiếu.

**Xem REVIEW là VALID tạm thời.** Bản ghi chưa được duyệt đi vào tổng hợp, sau đó rất khó sửa khi bị từ chối.

**Xem mọi lỗi là REJECTED.** Timeout kết nối bị tính là từ chối nghiệp vụ; retry vô hạn có thể gây hư số liệu và tăng chi phí.

**Quy tắc chồng lấn không có ưu tiên.** Hai nhánh cùng nhận một giao dịch khi vừa blocked vừa high-risk; kết quả bị đếm đôi.

**Mặc định null bằng giá trị an toàn giả tạo.** Điểm rủi ro thiếu bị đổi thành 0; thay vì REVIEW lại thành VALID.

**Commit offset quá sớm.** Consumer xác nhận đã đọc trước khi REVIEW queue lưu thành công, khiến bản ghi mất khi worker dừng.

**Không kiểm soát bản ghi trùng.** Replay tạo nhiều hồ sơ REVIEW và thậm chí cộng lặp doanh thu khi được duyệt.

**Không lưu phiên bản chính sách.** Một giao dịch được duyệt và bị từ chối trong hai lần chạy mà không thể giải thích sự khác biệt.

**Gộp lỗi sai schema và từ chối nghiệp vụ vào cùng dashboard không có mã lý do.** Đội vận hành không phân biệt cần sửa producer hay cần xem chính sách.

## 12. Ma trận kiểm thử định tuyến

Các test nên kiểm tra **tuyến, mã lý do, số lần phát, dữ liệu sink** và khả năng chạy lại.

| Test | Đầu vào hoặc tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | USD, amount `12.50`, risk `10`, không blocked | VALID / `ACCEPTED` |
| T02 | USD, amount `7.25`, risk `20`, không blocked | VALID / `ACCEPTED` |
| T03 | Account blocked, input khác hợp lệ | REJECTED / `BLOCKED_ACCOUNT` |
| T04 | Amount là `"abc"` | REJECTED / `INVALID_AMOUNT` |
| T05 | Risk `90` | REVIEW / `HIGH_RISK` |
| T06 | Risk `null` theo hợp đồng | REVIEW / `MISSING_RISK_SCORE` |
| T07 | Risk `-1` hoặc `101` | REJECTED / `INVALID_RISK_SCORE` |
| T08 | Thiếu `eventId`, đồng thời risk cao | REJECTED / `MISSING_REQUIRED_FIELD`; đúng thứ tự ưu tiên |
| T09 | `eventTime == null` | REJECTED / `MISSING_EVENT_TIME` |
| T10 | Currency không hỗ trợ | REJECTED / `UNSUPPORTED_CURRENCY` |
| T11 | Amount bằng 0 hoặc âm | REJECTED / `INVALID_AMOUNT` |
| T12 | Amount có hơn hai chữ số thập phân theo format policy | REJECTED / `INVALID_AMOUNT` |
| T13 | Batch gồm 6 bản ghi ví dụ | VALID 2, REJECTED 2, REVIEW 2; tổng VALID 19.75 USD |
| T14 | Duplicate event khi broker replay | Không ghi trùng quyết định hoặc tính trùng vào sink |
| T15 | Ghi VALID thành công, ghi REVIEW thất bại | Không commit toàn batch; retry an toàn |
| T16 | Phê duyệt cùng hồ sơ REVIEW hai lần | Downstream chỉ áp dụng một lần theo khóa idempotent |
| T17 | Bản tin xét duyệt phiên bản cũ đến sau bản tin mới | Không ghi đè quyết định mới |
| T18 | Thay policy từ ngưỡng 80 xuống 70 | Kết quả thay đổi có lý do và policyVersion |
| T19 | Dữ liệu đến muộn vào cửa sổ đã đóng | Cập nhật/retract/cách ly theo hợp đồng về event time |
| T20 | Queue REVIEW đầy hoặc sink chậm | Backpressure, retry, metric; không tự chuyển nhánh |

### 12.1. Kiểm tra bất biến và metric

Ngoài test riêng từng trường hợp, nên theo dõi:

- `input_records`, `classified_valid`, `classified_rejected`, `classified_review`.
- `invalid_schema_count`, `blocked_count`, `missing_risk_count`, `high_risk_count`.
- `retry_attempts`, `pending_unclassified`, `route_write_failures`, `duplicate_events`.
- `review_queue_depth`, `review_age_p95`, `review_approved`, `review_declined`, `review_expired`.
- `valid_amount_total` theo currency, số bản ghi trước/sau join, độ trễ và backlog mỗi partition.
- Số quyết định theo `policyVersion` và `schemaVersion`.

Một bất biến mạnh cho hàm phân loại là **mỗi input đã phân loại phát đúng một kết quả phân loại có route thuộc tập ba giá trị**. Một bất biến khác ở cấp batch đã hoàn tất là tổng số quyết định của ba tuyến bằng số bản ghi đầu vào thuộc phạm vi batch, sau khi quy định rõ cách đếm trùng và bản ghi lỗi đọc chưa thể phân loại.

Metric theo **attempt** và metric theo **sự kiện nghiệp vụ duy nhất** cần được tách rõ: retry có thể làm tăng số lần thử mà không làm tăng số giao dịch thực tế.

## 13. Bài tập vận dụng: hệ thống giao dịch cần kiểm tra

Một nền tảng thương mại điện tử nhận sự kiện thanh toán từ ba nguồn: file batch lịch sử, truy vấn database và topic phát sự kiện mới. Mỗi sự kiện có `eventId`, `orderId`, `customerId`, `amount`, `currency`, `eventTime` và dữ liệu đánh giá rủi ro.

Chính sách nghiệp vụ giả định:

- Bản ghi thiếu khóa hoặc có số tiền sai: REJECTED.
- Giao dịch từ tài khoản đã xác nhận bị chặn: REJECTED.
- Bản ghi còn thiếu tài liệu xác minh, hoặc điểm rủi ro >= 80: REVIEW.
- Các bản ghi còn lại: VALID.

**Yêu cầu thực hành:**

1. Thiết kế `Payment`, `Decision`, `Route`, `ReasonCode` và bảng quyết định có thứ tự ưu tiên.
2. Cài đặt hàm phân loại bằng Java thuần, không ghi sink trong hàm.
3. Dùng Stream API phân loại tập mẫu rồi nhóm theo route; chứng minh không bản ghi nào mất.
4. Thiết kế sink cho từng tuyến, xác định khóa idempotency và cách commit tiến độ khi file/DB/broker được xử lý lại.
5. Định nghĩa quy trình REVIEW từ chờ xử lý đến được duyệt, bị từ chối hoặc quá hạn.
6. Thử tình huống duplicate event, sửa thông tin rủi ro, policy đổi ngưỡng và một sink ghi lỗi.
7. Kiểm tra kết quả tổng tiền của VALID theo currency, thời gian nghiệp vụ và trạng thái duyệt.

**Gợi ý hướng giải:**

- Đưa parser và validator ở trước bộ phân loại; giữ `sourcePosition` và `schemaVersion` để truy vết.
- Ưu tiên REJECTED cho điều kiện sai hợp đồng hoặc bị cấm chắc chắn, REVIEW cho thiếu thông tin được phép bổ sung; khi tất cả điều kiện đạt thì VALID.
- Không tính doanh thu của REVIEW cho đến khi có quyết định APPROVED và bản ghi được phát hành qua sink idempotent.
- Khi phê duyệt sau thời gian dài, lựa chọn rõ báo cáo theo `eventTime` hay `approvalTime`; nếu báo cáo theo event time cần cơ chế cập nhật cửa sổ cũ.
- Chỉ đánh dấu batch/checkpoint hoàn tất khi mọi đầu ra cần thiết đã lưu bền vững, hoặc có transaction/outbox đáp ứng mức đảm bảo đã công bố.

## 14. Checklist trước khi vận hành định tuyến

- [ ] Đã công bố rõ ý nghĩa VALID, REJECTED, REVIEW và khác biệt với lỗi kỹ thuật cần retry.
- [ ] Có hợp đồng schema, luật nghiệp vụ, ngưỡng, giá trị thiếu và thứ tự ưu tiên.
- [ ] Mỗi lần đánh giá tạo một `Decision` có `route`, `reasonCode` và metadata truy vết.
- [ ] Các bước parse, normalize, validate và enrich được đặt đúng trước khi phân tuyến.
- [ ] Hàm phân loại xác định được với cùng input + phiên bản policy, tránh side effect.
- [ ] Có sink/quarantine/DLQ/review queue phù hợp từng loại kết quả và kiểm soát quyền truy cập.
- [ ] Có quy trình REVIEW, trạng thái kết thúc, SLA và điều kiện phát hành lại sang VALID.
- [ ] Có cơ chế idempotency, retry, atomicity/checkpoint phù hợp khi ghi nhiều đích.
- [ ] Có xử lý event time, dữ liệu đến muộn, state, partition và backpressure khi streaming.
- [ ] Đã kiểm thử bảng quyết định, trường hợp chồng lấn, dữ liệu thiếu, lỗi sink, replay và policy version.
- [ ] Có đối soát số bản ghi qua ba nhánh và các tổng hợp nghiệp vụ sau phê duyệt.

**Kết luận:** Định tuyến đúng giúp pipeline xử lý dữ liệu giữ được cả **kết quả hợp lệ**, **lý do loại bỏ** và **những bản ghi cần quyết định bổ sung**. Khi xây dựng luật phân loại có ưu tiên rõ ràng, lưu lý do và metadata, kiểm soát việc ghi nhiều tuyến và hỗ trợ replay/idempotency, các bước lọc, biến đổi, join và tổng hợp trong Java Collections, Stream API, batch hoặc streaming phân tán đều có cơ sở để tạo kết quả đáng tin cậy.
