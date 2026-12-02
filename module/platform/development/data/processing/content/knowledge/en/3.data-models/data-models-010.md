# Tương thích lược đồ khi nguồn hoặc bộ xử lý đổi phiên bản

## 1. Bối cảnh và mục tiêu

Một pipeline xử lý dữ liệu thường không được nâng cấp đồng thời từ đầu đến cuối. Ứng dụng phát sự kiện có thể chuyển sang phiên bản mới vào sáng nay, trong khi dịch vụ tổng hợp vẫn dùng mã cũ; dữ liệu lưu trong data lake có thể được ghi từ nhiều tháng trước. Khi đó, **lược đồ dữ liệu (schema)** trở thành hợp đồng giữa nguồn dữ liệu, bộ xử lý, nơi lưu trữ và hệ thống tiêu thụ kết quả.

Trong phạm vi **DATA_PROCESSING**, việc kiểm tra tương thích lược đồ gắn trực tiếp với các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Một pipeline dùng Java Collections hoặc Stream API có thể chạy đúng về cú pháp nhưng vẫn tạo kết quả sai nếu một trường đổi đơn vị, đổi ý nghĩa, đổi tên hoặc không còn xuất hiện.

Sau bài này, người học có thể:

- Phân biệt tương thích ngược, tương thích xuôi, tương thích hai chiều và tính tương thích qua nhiều phiên bản.
- Đánh giá một thay đổi schema trên cả cấu trúc dữ liệu **và** ý nghĩa nghiệp vụ.
- Thiết kế lớp chuyển đổi dữ liệu theo phiên bản về mô hình chuẩn (canonical model), tránh buộc mỗi bộ xử lý phải hiểu mọi phiên bản nguồn.
- Lập kế hoạch nâng cấp producer/consumer an toàn cho batch, streaming và pipeline phân tán.
- Thiết kế kiểm thử hợp đồng và cách xử lý bản ghi không tương thích, bao gồm kiểm soát replay, trạng thái và tính đúng đắn của kết quả.

## 2. Schema là hợp đồng gì?

Schema mô tả hình dạng của bản ghi: tên trường, kiểu dữ liệu, trường bắt buộc hay tùy chọn, giá trị mặc định, cấu trúc lồng nhau và các ràng buộc. Trong thực tế, hợp đồng còn bao gồm các **quy tắc ngữ nghĩa** mà công cụ so sánh schema thuần túy có thể không nhận biết.

Ví dụ về hợp đồng cho một sự kiện thanh toán:

| Thành phần | Hợp đồng cần công bố | Nguy cơ khi thay đổi |
| --- | --- | --- |
| Định danh sự kiện | **eventId** ổn định, duy nhất theo sự kiện | Trùng đếm khi replay hoặc retry |
| Khách hàng | **customerId** là định danh dùng để join | Join hụt khi đổi quy tắc định danh |
| Số tiền | Đơn vị tiền, kiểu số, số chữ số thập phân | Tổng tiền sai dù phép cộng vẫn chạy |
| Thời gian sự kiện | Timestamp ISO-8601, múi giờ UTC | Cửa sổ thời gian hoặc watermark sai |
| Phiên bản | **schemaVersion** xác định cấu trúc | Không biết áp dụng adapter nào |
| Khả năng thiếu dữ liệu | Quy tắc null, default và trường tùy chọn | Phát sinh lỗi hoặc dữ liệu mặc định sai |

Có ba vị trí cần tách biệt:

1. **Writer / producer**: thành phần ghi một bản ghi theo schema nào.
2. **Reader / consumer**: thành phần đọc bản ghi, bao gồm parser, validator và logic nghiệp vụ.
3. **Dữ liệu đã lưu hoặc đang truyền**: bản ghi cũ vẫn có thể xuất hiện sau khi dịch vụ đã được nâng cấp, đặc biệt qua batch replay, queue backlog hoặc event log có retention dài.

Một thay đổi an toàn cần được xét trên toàn bộ đường đi, không chỉ qua việc mã Java mới có biên dịch thành công hay không.

## 3. Các dạng tương thích phiên bản

Giả sử **writer v1** tạo dữ liệu theo schema S1, **writer v2** theo S2; **reader v1** và **reader v2** là các bộ đọc tương ứng.

| Kiểu tương thích | Câu hỏi kiểm tra | Ý nghĩa khi triển khai |
| --- | --- | --- |
| **Backward** (tương thích ngược) | Reader v2 có đọc được dữ liệu do writer v1 ghi không? | Có thể nâng cấp reader trước khi toàn bộ producer chuyển phiên bản |
| **Forward** (tương thích xuôi) | Reader v1 có đọc được dữ liệu do writer v2 ghi không? | Producer mới có thể cùng tồn tại với consumer cũ |
| **Full** (hai chiều) | Cả hai chiều trên đều hoạt động không? | Hỗ trợ vận hành đồng thời hai thế hệ tốt hơn |
| **None / breaking** | Một hoặc cả hai chiều không hoạt động? | Cần adapter, giai đoạn chuyển tiếp hoặc chuyển đổi dữ liệu |

**Đọc được** phải bao gồm cả việc giải mã, kiểm tra hợp lệ và giữ đúng ý nghĩa nghiệp vụ. Một reader không báo lỗi nhưng âm thầm đổi tiền từ cent sang đơn vị tiền chính vẫn là thất bại về tương thích.

Trong schema registry, các tên như **BACKWARD**, **FORWARD**, **FULL** thường dùng để quy định cách kiểm tra schema mới so với schema đã đăng ký. Hậu tố **_TRANSITIVE** yêu cầu so sánh qua toàn bộ các phiên bản trước đó, còn chế độ không transitive thường chỉ so với phiên bản gần nhất; chi tiết có thể khác giữa các công cụ và định dạng dữ liệu. Ví dụ: v3 đọc được v2 nhưng không đọc được v1 thì một phép kiểm tra chỉ với v2 chưa chứng minh hệ thống có thể replay dữ liệu v1.

Đừng suy diễn rằng định dạng tự động bảo đảm tương thích:

- **Avro** có cơ chế schema resolution và default ở reader; nhiều trường hợp thêm trường mới với default giúp reader mới đọc dữ liệu cũ. Cần kiểm tra quy tắc thực tế và alias nếu đổi tên.
- **Protocol Buffers** dùng số hiệu trường trên wire. Không tái sử dụng số hiệu đã bỏ; đánh dấu **reserved** khi cần. Tương thích wire vẫn có thể khác tương thích trong mã nguồn hoặc ngữ nghĩa.
- **JSON / JSON Schema** phụ thuộc cách parser và validator xử lý trường lạ, trường thiếu, kiểu số, **additionalProperties** và **required**. Không thể giả định consumer cũ luôn bỏ qua trường mới.

## 4. Phân loại thay đổi schema

| Thay đổi | Đánh giá ban đầu | Điều kiện hoặc cách xử lý |
| --- | --- | --- |
| Thêm trường tùy chọn | Thường dễ tương thích | Reader cũ phải chấp nhận trường lạ; reader mới có quy tắc khi trường vắng mặt |
| Thêm trường bắt buộc | Có nguy cơ breaking | Dữ liệu cũ không có trường; cần default hợp lệ hoặc giai đoạn bổ sung dữ liệu |
| Xóa trường | Có nguy cơ breaking | Consumer cũ có thể đang yêu cầu trường đó |
| Đổi tên trường | Thường breaking | Dùng alias được hỗ trợ hoặc tạm ghi cả hai tên, rồi chuyển dần consumer |
| Đổi kiểu số / kiểu chuỗi | Phụ thuộc định dạng và dữ liệu | Kiểm tra chuyển kiểu, tràn số, mất độ chính xác và giá trị thực tế |
| Nới / siết ràng buộc | Phụ thuộc hướng thay đổi | Giá trị hợp lệ với schema mới có thể bị validator cũ từ chối |
| Thêm giá trị enum | Có nguy cơ với reader cũ | Cần trường hợp **UNKNOWN** hoặc cơ chế fallback rõ ràng |
| Đổi đơn vị, múi giờ, ý nghĩa trường | Breaking về ngữ nghĩa | Cần chuyển đổi minh bạch và kiểm thử nghiệp vụ |
| Đổi khóa partition hoặc join | Ảnh hưởng cả vận hành | Cần đánh giá key, trạng thái lưu, số lần xử lý và dữ liệu đến muộn |

**Default không phải giải pháp vạn năng.** Nếu dữ liệu v1 chưa từng ghi mã tiền tệ và hợp đồng v1 không xác nhận tất cả giao dịch đều là USD, tự điền **USD** sẽ làm sai kết quả. Tương tự, điền timestamp hiện tại cho trường thời gian sự kiện bị thiếu sẽ làm sai phân nhóm theo cửa sổ.

Một câu hỏi hữu ích trước mỗi thay đổi: **“Dữ liệu cũ, dữ liệu mới và bộ xử lý chưa cập nhật sẽ gặp điều gì trong thời gian chạy song song?”**

## 5. Ví dụ xuyên suốt: hai phiên bản sự kiện thanh toán

Giả sử nguồn v1 có hợp đồng xác nhận mọi khoản tiền đều tính bằng **USD cent**:

~~~json
{
  "schemaVersion": 1,
  "event_id": "pay-101",
  "customer_id": "cus-7",
  "amount_cents": 1250,
  "event_time": "2026-11-29T01:00:00Z"
}
~~~

Phiên bản v2 đổi quy ước đặt tên, cho phép nhiều loại tiền và biểu diễn số tiền dưới dạng chuỗi thập phân nhằm tránh mất độ chính xác khi trao đổi qua JSON:

~~~json
{
  "schemaVersion": 2,
  "eventId": "pay-102",
  "customerId": "cus-7",
  "amount": "7.25",
  "currency": "USD",
  "occurredAt": "2026-11-29T01:01:00Z"
}
~~~

Hai bản ghi đều hợp lệ trong hợp đồng riêng của chúng, nhưng việc đổi tên **customer_id → customerId**, **event_time → occurredAt** và **amount_cents → amount** có thể khiến reader v1 từ chối v2. Riêng **amount** thay đổi cả **đơn vị và cách biểu diễn**; chỉ đổi tên biến trong Java là không đủ.

### 5.1. Chuẩn hóa về một mô hình nội bộ

Một hướng xử lý là đặt lớp nhận dạng phiên bản ở ranh giới ingestion, rồi đưa tất cả bản ghi về một mô hình chuẩn. Các bước downstream chỉ phụ thuộc vào mô hình đó.

~~~mermaid
flowchart LR
    A["Nguồn / dữ liệu lưu v1, v2"] --> B["Parse và đọc schemaVersion"]
    B --> C{"Phiên bản được hỗ trợ?"}
    C -->|Có| D["Adapter v1 / Adapter v2"]
    C -->|Không| X["Quarantine / DLQ"]
    D --> E["Kiểm tra hợp đồng ngữ nghĩa"]
    E -->|Hợp lệ| F["CanonicalPayment"]
    E -->|Không hợp lệ| X
    F --> G["Lọc, join, group, aggregate"]
    G --> H["Kết quả và đối soát"]
~~~

**CanonicalPayment** nên ổn định theo nhu cầu xử lý, không nhất thiết trùng với cấu trúc phát ra của phiên bản nguồn mới nhất. Trong ví dụ này, canonical chứa **eventId**, **customerId**, **amount** dạng BigDecimal, **currency** và **eventTime** dạng Instant.

Đoạn mã sau sử dụng **Java 17+**. Giả định bản ghi JSON đã được parser chuyển thành **Map<String, Object>**; phần nhận JSON không nằm trong ví dụ. Các điều kiện về USD của v1 và tối đa hai chữ số thập phân là **hợp đồng giả định đã được xác nhận**, không phải mặc định áp dụng cho mọi hệ thống.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class PaymentProcessing {

    record CanonicalPayment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime
    ) {}

    static Object required(Map<String, Object> row, String field) {
        Object value = row.get(field);
        if (value == null) {
            throw new IllegalArgumentException("Missing field: " + field);
        }
        return value;
    }

    static String stringField(Map<String, Object> row, String field) {
        Object value = required(row, field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException("Invalid string: " + field);
        }
        return s;
    }

    static CanonicalPayment normalize(Map<String, Object> row) {
        int version;
        try {
            version = Integer.parseInt(required(row, "schemaVersion").toString());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Invalid schemaVersion", ex);
        }

        CanonicalPayment payment = switch (version) {
            case 1 -> new CanonicalPayment(
                stringField(row, "event_id"),
                stringField(row, "customer_id"),
                BigDecimal.valueOf(
                    Long.parseLong(required(row, "amount_cents").toString()), 2),
                "USD", // Chỉ đúng vì hợp đồng v1 bảo đảm tất cả là USD.
                Instant.parse(stringField(row, "event_time"))
            );
            case 2 -> new CanonicalPayment(
                stringField(row, "eventId"),
                stringField(row, "customerId"),
                new BigDecimal(stringField(row, "amount")),
                stringField(row, "currency"),
                Instant.parse(stringField(row, "occurredAt"))
            );
            default -> throw new IllegalArgumentException(
                "Unsupported schemaVersion: " + version);
        };

        if (payment.amount().signum() < 0 || payment.amount().scale() > 2) {
            throw new IllegalArgumentException("Invalid payment amount");
        }
        if (!payment.currency().matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency format");
        }
        return payment;
    }

    static Map<String, BigDecimal> totalByCurrency(
            List<Map<String, Object>> rows) {
        return rows.stream()
            .map(PaymentProcessing::normalize)
            .collect(Collectors.groupingBy(
                CanonicalPayment::currency,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    CanonicalPayment::amount,
                    BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        Map<String, Object> v1 = Map.of(
            "schemaVersion", 1,
            "event_id", "pay-101",
            "customer_id", "cus-7",
            "amount_cents", 1250,
            "event_time", "2026-11-29T01:00:00Z"
        );
        Map<String, Object> v2 = Map.of(
            "schemaVersion", 2,
            "eventId", "pay-102",
            "customerId", "cus-7",
            "amount", "7.25",
            "currency", "USD",
            "occurredAt", "2026-11-29T01:01:00Z"
        );

        System.out.println(totalByCurrency(List.of(v1, v2)));
        // {USD=19.75}
    }
}
~~~

Trong ví dụ trên:

- **Map** biểu diễn bản ghi sau parse; **switch** tách logic phiên bản; **record** biểu diễn mô hình dữ liệu nội bộ.
- **BigDecimal** giúp tổng hợp tiền chính xác theo quy tắc thập phân. Tránh dùng **double** để cộng giá trị tiền.
- **Instant** giữ mốc thời gian có múi giờ UTC rõ ràng; về sau có thể chuyển sang cửa sổ thời gian sự kiện.
- **Collectors.groupingBy** và **Collectors.reducing** cộng riêng theo từng loại tiền; không được cộng trực tiếp USD với EUR.
- Reader báo lỗi khi thiếu trường, khi giá trị không đạt hợp đồng hoặc khi gặp phiên bản chưa hỗ trợ. Trong sản xuất, cần chuyển bản ghi lỗi có kiểm soát sang nơi cách ly hoặc DLQ, kèm mã lỗi, phiên bản và thông tin truy vết phù hợp.

Ví dụ minh họa chuẩn hóa, **chưa thực hiện khử trùng lặp**. Nếu nguồn có retry hoặc bảo đảm giao hàng at-least-once, hai bản ghi cùng **eventId** có thể làm tổng tiền tăng sai. Hệ thống thực tế phải thiết kế dedup/idempotency trước tổng hợp và xác định phạm vi duy nhất của eventId.

Một bước nâng cấp thường tiếp theo là bổ sung **channel** (web/mobile/pos) vào v2 hoặc v3. Nếu báo cáo cũ không cần trường này, mô hình chuẩn có thể chưa cần thay đổi. Nếu phân tích theo channel được yêu cầu, hãy bổ sung trường canonical có chiến lược xử lý v1 như **UNKNOWN** chỉ khi nghiệp vụ chấp nhận trạng thái không biết, thay vì tự đoán một kênh phát sinh.

### 5.2. Dữ liệu sai hợp đồng đi đâu?

Không nên bọc toàn bộ luồng trong **catch** rồi bỏ qua lỗi. Thiết kế rõ các nhánh:

| Tình huống | Hành động đề xuất | Lý do |
| --- | --- | --- |
| Phiên bản hợp lệ, chuyển đổi thành công | Xử lý tiếp, ghi số liệu thành công theo version | Có thể theo dõi quá trình di trú |
| Thiếu trường bắt buộc / sai kiểu | Đưa vào quarantine/DLQ có giới hạn truy cập | Tránh làm bẩn tổng hợp |
| Phiên bản tương lai chưa được hỗ trợ | Dừng xử lý hoặc cách ly theo chính sách; cảnh báo | Tránh diễn giải nhầm dữ liệu mới |
| Hệ thống schema registry tạm lỗi | Retry có backoff và giới hạn; giữ trạng thái offset/checkpoint | Lỗi hạ tầng có thể phục hồi |
| Bản ghi trùng **eventId** | Dedup theo khóa và thời hạn được xác định | Tránh tổng trùng khi replay |

DLQ cần có thể truy xuất lại bản ghi sau khi sửa adapter. Chú ý che giấu dữ liệu nhạy cảm trong log và định nghĩa việc xác nhận offset sao cho bản ghi đã cách ly không bị xử lý trùng vô hạn.

## 6. Đổi phiên bản trong môi trường thực tế

### 6.1. Chọn thứ tự triển khai

**Trường hợp backward:** Reader mới xử lý được dữ liệu cũ. Có thể nâng cấp reader trước, tiếp tục đọc dữ liệu v1, rồi lần lượt chuyển producer sang v2. Đây là cách thường dễ kiểm soát khi hàng đợi hoặc kho lưu trữ còn dữ liệu v1.

**Trường hợp forward:** Reader cũ xử lý được dữ liệu v2. Có thể chuyển một số producer trước trong lúc consumer cũ còn chạy. Nhưng khi chuyển consumer, vẫn phải kiểm tra xem nó có đọc được dữ liệu lịch sử v1 hay không.

**Trường hợp breaking:** Nếu hai phiên bản không thể đọc chéo, phải có giai đoạn chuyển tiếp như adapter đọc cả v1/v2, dual-write hai trường trong khoảng thời gian xác định, topic/version endpoint riêng hoặc backfill dữ liệu. Việc chọn cách nào phụ thuộc lượng dữ liệu cũ và khả năng rollback.

Ví dụ đổi **customer_id** sang **customerId**:

1. Công bố schema v2 và bảng ánh xạ, xác nhận độ ổn định của customer ID.
2. Cập nhật consumer có thể nhận cả tên cũ lẫn mới; kiểm thử với dữ liệu lịch sử.
3. Nếu consumer cũ chưa thể nâng cấp, producer tạm phát cả hai tên theo hợp đồng chuyển tiếp và đảm bảo hai giá trị nhất quán.
4. Chuyển producer sang v2, theo dõi lượng bản ghi qua từng phiên bản và số lỗi.
5. Sau khi hết consumer phụ thuộc vào tên cũ **và** hết thời gian cần replay dữ liệu liên quan, mới xem xét bỏ tên cũ.

Trong các hệ thống có schema registry, quy tắc và cách đặt default/alias phải phù hợp định dạng cụ thể. Dual-write một trường cũng có chi phí và nguy cơ hai giá trị lệch nhau; cần kiểm tra tính nhất quán khi dùng chiến lược này.

### 6.2. Kế hoạch triển khai có thể rollback

| Giai đoạn | Việc làm cụ thể | Bằng chứng chấp nhận |
| --- | --- | --- |
| Khảo sát | Liệt kê writers, readers, schema đã lưu, retention, jobs batch và dữ liệu replay | Có ma trận phiên bản / hệ tiêu thụ |
| Định nghĩa hợp đồng | Xác định field/type/default/đơn vị, key, timestamp, ràng buộc ngữ nghĩa | Có schema, mẫu dữ liệu và quy tắc chuyển đổi |
| Mở rộng khả năng đọc | Triển khai reader/adapter hiểu v1 và v2 | Kiểm thử contract và replay v1 đạt |
| Chuyển nguồn dần | Canary theo producer/partition, ghi metric theo version | Không tăng lỗi, sai lệch hoặc DLQ bất thường |
| Đối soát | So tổng số bản ghi, bản ghi duy nhất và tổng tiền theo currency | Chênh lệch trong ngưỡng chấp nhận đã định |
| Thu gọn | Ngừng phát trường cũ sau hạn tương thích; xóa adapter cũ có kiểm soát | Không còn nhu cầu từ consumer hoặc dữ liệu lịch sử |

Rollback producer không đủ nếu reader vừa được chỉnh để chỉ nhận v2. Vì vậy, trong giai đoạn chuyển tiếp, reader nên hỗ trợ song song các phiên bản cần thiết cho rollback và replay. Nếu đã thay đổi cấu trúc dữ liệu lưu trạng thái, còn phải lên phương án phục hồi snapshot/checkpoint tương thích.

## 7. Điểm cần chú ý với batch, streaming và xử lý phân tán

### 7.1. Batch và dữ liệu lịch sử

Một batch job hôm nay có thể đọc hàng năm dữ liệu với nhiều schema khác nhau. Cần kiểm tra:

- Schema được gắn trên từng file/partition hoặc bản ghi; không suy đoán version từ ngày ghi nếu có khả năng ghi trễ.
- Job đọc được các phiên bản đã có trong phạm vi backfill và có thể chạy lại cho cùng kết quả.
- Nếu dữ liệu cũ được chuyển đổi sang định dạng mới, xác định có ghi đè hay tạo phiên bản mới, cách kiểm tra checksum/tổng hợp và khả năng truy xuất nguồn gốc.
- Thay đổi ý nghĩa trường phải được kiểm chứng trên dữ liệu thật; kiểm tra schema ở cấp cú pháp sẽ không phát hiện mọi sai lệch.

Ví dụ, đổi đơn vị **amount_cents** thành **amount** mà vẫn giữ số **1250** khiến báo cáo phóng đại gấp 100 lần. Quy tắc chuyển đổi phải thuộc adapter và được kiểm tra bằng kết quả kỳ vọng như **1250 cent = 12.50 USD**.

### 7.2. Streaming, thời gian sự kiện và trạng thái

Streaming làm quá trình di trú phức tạp hơn vì dữ liệu v1/v2 có thể đan xen trong cùng một khoảng thời gian. Trường thời gian sự kiện cần giữ cùng ý nghĩa để window, watermark và xử lý sự kiện đến muộn vẫn đúng.

Nếu v1 dùng **event_time** UTC còn v2 dùng **occurredAt** UTC, adapter có thể chuẩn hóa cả hai thành **eventTime**. Nhưng nếu v2 đổi sang thời gian địa phương không có thông tin múi giờ thì không thể tự suy ra một **Instant** đáng tin cậy.

Đặc biệt chú ý:

- **Keyed state:** Đổi cách sinh **customerId** hoặc khóa tổng hợp có thể khiến dữ liệu cùng khách hàng rơi vào state khác hoặc partition khác, tạo kết quả sai.
- **Window và watermark:** Thay đổi đơn vị timestamp từ giây sang mili giây hoặc chuyển event-time sang processing-time làm thay đổi phân nhóm; cần kiểm tra dữ liệu đến muộn.
- **Join hai luồng:** Cả hai phía phải chuẩn hóa key, kiểu timestamp và quy tắc null. Chỉ một phía nâng schema có thể làm tỷ lệ join giảm mà không gây exception.
- **Checkpoint / snapshot:** Schema của dữ liệu vào và schema **serialization của state** là hai vấn đề khác nhau. Nâng code reader không mặc nhiên bảo đảm khôi phục state cũ.
- **Backpressure và retry:** Adapter phức tạp hoặc registry lỗi có thể gây nghẽn; cần metric về độ trễ, queue lag, retry và DLQ.
- **Replay:** Khi chạy lại sự kiện, phải kiểm soát idempotency, dedup, sink và thời hạn giữ trạng thái; việc đọc được schema cũ chưa bảo đảm kết quả không bị cộng hai lần.

Trong hệ thống phân tán, không giả định thứ tự xuất hiện v1/v2 thống nhất giữa mọi partition. Không nên suy phiên bản từ “bản ghi gần nhất là v2”. Phiên bản cần đi cùng bản ghi, schema ID, hoặc metadata đáng tin cậy của container/file.

### 7.3. Đo được tính đúng đắn

Thước đo **pipeline không lỗi** chưa đủ. Nên theo dõi ít nhất các chỉ số: tỷ lệ bản ghi theo version, tỷ lệ parse/validation lỗi, tỷ lệ quarantine, lag, bản ghi trùng, tỷ lệ join thành công, số bản ghi vào/ra từng tầng và chênh lệch tổng hợp theo khoảng thời gian/currency.

Ví dụ sau khi bật v2, nếu tỷ lệ join với bảng khách hàng giảm từ 99% xuống 70% mà không có lỗi Java, khả năng cao là hợp đồng customer ID đã bị thay đổi về kiểu hoặc ý nghĩa.

## 8. Ma trận kiểm thử tương thích

Kiểm thử nên chạy trên **cặp writer × reader** thực tế và đối chiếu với các schema từng tồn tại trong phạm vi retention/replay.

| Dữ liệu đầu vào / điều kiện | Điều mong đợi |
| --- | --- |
| Bản ghi v1 hợp lệ | Reader mới chuẩn hóa đúng sang canonical; 1250 cent thành 12.50 USD |
| Bản ghi v2 hợp lệ | Reader mới chuẩn hóa đúng 7.25 USD |
| Trộn v1/v2 trong một batch | Tổng theo USD là 19.75; không phụ thuộc thứ tự hai phiên bản |
| Reader v1 gặp bản ghi v2 | Hành vi đúng với hợp đồng đã công bố: đọc được hoặc bị từ chối có kiểm soát |
| Thiếu **customerId** trong v2 | Bản ghi bị từ chối, không âm thầm thành chuỗi rỗng |
| **schemaVersion** không hỗ trợ | Quarantine/DLQ và metric tăng; không tự xử lý như v2 |
| **amount** sai định dạng hoặc quá hai số thập phân | Bị từ chối theo hợp đồng thanh toán |
| Dữ liệu v1 không thể xác nhận USD | Không gán USD mặc định; báo lỗi hợp đồng/chuyển đổi |
| Cùng **eventId** xuất hiện hai lần | Tầng dedup/idempotency ngăn tổng lặp |
| Trễ thời gian, replay qua checkpoint | Kết quả window/state không sai lệch theo chính sách đã định |
| Join v1/v2 theo khóa khách hàng | Khóa chuẩn hóa dẫn đến đúng tỷ lệ join kỳ vọng |
| Schema v3 thử nghiệm đọc dữ liệu v1 | Đạt nếu hệ thống tuyên bố hỗ trợ backward transitive |

Đối với schema registry, kết hợp **kiểm thử cấu trúc** bằng schema compatibility check với **kiểm thử ngữ nghĩa** bằng dữ liệu mẫu và kết quả nghiệp vụ. Một check PASS không thay thế kiểm thử chuyển đổi đơn vị, ràng buộc miền giá trị hoặc tình huống bản ghi trùng.

Có thể tổ chức kiểm thử theo ba lớp:

1. **Unit test cho adapter:** Mỗi version có mẫu hợp lệ, thiếu field, sai kiểu và giá trị biên.
2. **Contract test cho producer/consumer:** Producer thật phát mẫu, reader đang triển khai đọc mẫu; kiểm tra cả phiên bản cũ còn trong retention.
3. **Integration/replay test:** Chạy một tập dữ liệu chứa nhiều phiên bản qua parse → normalize → join → aggregate → sink, rồi đối soát tổng số bản ghi và giá trị.

## 9. Các sai lầm phổ biến

**Chỉ so sánh tên và kiểu trường.** Hai schema cùng có trường **amount: number** vẫn không tương thích nếu một bên dùng cent còn bên kia dùng đơn vị chính.

**Nâng toàn bộ consumer trong một lần mà không kiểm tra backlog.** Dữ liệu cũ có thể đến sau triển khai hàng giờ hoặc khi chạy lại batch nhiều tháng sau.

**Dùng default tiện lợi nhưng không có cơ sở.** Các giá trị như **currency = USD**, **eventTime = now()**, **customerId = unknown** có thể ngụy trang lỗi dữ liệu thành giao dịch hợp lệ.

**Bỏ bản ghi lỗi khỏi Stream mà không có số liệu.** Ví dụ lọc **map**/parse thất bại rồi bỏ qua có thể làm báo cáo giảm doanh thu nhưng dashboard vận hành vẫn báo thành công.

**Tái sử dụng tên trường hoặc số hiệu trường với ý nghĩa khác.** Đặc biệt nguy hiểm khi kiểm tra schema ở mức wire format cho kết quả “compatible”.

**Bỏ adapter cũ ngay khi producer ngừng phát v1.** Backfill, replay, event log và snapshot vẫn có thể chứa dữ liệu v1.

## 10. Bài tập vận dụng

Một hệ thống ghi nhận đơn hàng đang có hai luồng:

- Producer v1 phát **order_id**, **user_id**, **total_cents**, **created_at**.
- Producer v2 phát **orderId**, **customerId**, **totalAmount** và **currency**; dữ liệu cũ có thể được replay trong 90 ngày.
- Job streaming tính tổng tiền theo khách hàng mỗi 15 phút và join với bảng hồ sơ khách hàng.

Yêu cầu: xác định điểm breaking; đề xuất mô hình canonical, cách triển khai để giữ xử lý v1/v2 song song; xây dựng bộ test chứng minh tổng hợp đúng và không làm tăng số bản ghi không join được.

**Gợi ý hướng giải:**

1. Đổi tên **order_id**, **user_id** và chuyển **total_cents → totalAmount** cần adapter; riêng **user_id → customerId** phải xác nhận có cùng không gian định danh hay không.
2. Canonical có thể gồm **orderId**, **customerId**, **amount**, **currency**, **eventTime**, **schemaVersion gốc** để truy vết. Với dữ liệu v1, chỉ gán tiền tệ mặc định nếu hợp đồng v1 đã xác nhận.
3. Đưa reader hỗ trợ song song hai version vào trước, kiểm thử replay 90 ngày và kiểm tra join theo khóa canonical.
4. Kiểm thử dữ liệu trùng **orderId**, đơn hàng đến muộn, ranh giới cửa sổ 15 phút, thay đổi watermark và phục hồi checkpoint.
5. Sau triển khai, đối soát số đơn hàng duy nhất, tỷ lệ join, tổng tiền theo currency và chênh lệch kết quả so với tập dữ liệu chuẩn.

## 11. Checklist trước khi chấp nhận một schema mới

- Đã xác định rõ **writer**, **reader**, bản ghi lịch sử và thời gian giữ dữ liệu.
- Đã ghi rõ trường bắt buộc, kiểu, default, enum, ý nghĩa nghiệp vụ, đơn vị, múi giờ và khóa.
- Đã xác định chiều tương thích mong muốn và kiểm tra đúng số phiên bản cần hỗ trợ.
- Đã có adapter hoặc kế hoạch chuyển tiếp cho các thay đổi breaking.
- Đã kiểm tra ảnh hưởng lên batch replay, streaming window, join, partition, checkpoint và idempotency.
- Đã có test với bản ghi cũ/mới, bản ghi lỗi và dữ liệu hỗn hợp; có kết quả tổng hợp đối soát được.
- Đã có metric, cảnh báo, quarantine/DLQ, kế hoạch rollback và điều kiện kết thúc giai đoạn hỗ trợ phiên bản cũ.

**Kết luận:** Tương thích lược đồ là khả năng các thế hệ nguồn và bộ xử lý cùng vận hành mà vẫn giữ nguyên ý nghĩa dữ liệu. Lớp chuẩn hóa theo phiên bản, hợp đồng ngữ nghĩa tường minh, kiểm thử writer/reader cùng dữ liệu lịch sử và đối soát kết quả là nền tảng để nâng cấp pipeline Java một cách an toàn.
