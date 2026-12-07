# Phân biệt giá trị null, dữ liệu thiếu và không có token

Trong lập trình **dataflow**, câu hỏi “đã có dữ liệu chưa?” phải được trả lời ở nhiều cấp độ. Một nút có thể **chưa nhận token** trên cạnh đầu vào; hoặc **đã nhận token** nhưng bản ghi thiếu trường bắt buộc; hoặc **đã nhận token có trường hiện diện với giá trị `null`**. Ba trường hợp có thể khiến hệ thống phản ứng rất khác nhau dù màn hình hoặc log đều có vẻ “không có giá trị”.

Bài thuộc chương **Dữ liệu và hợp đồng** của module **DATAFLOW_PROGRAMMING**. Khi tác vụ thực thi theo dòng dữ liệu và quan hệ phụ thuộc được biểu diễn bằng đồ thị, việc phân biệt token, sự hiện diện của trường và giá trị trường là tiền đề để thiết kế pipeline, toán tử ghép luồng, scheduler, backpressure, xử lý phân tán cũng như hiện thực bằng `CompletableFuture` hoặc Reactive Streams.

## 1. Ba khái niệm nằm ở ba cấp khác nhau

**Token** là đơn vị dữ liệu hoặc tín hiệu được truyền qua cạnh/đầu vào của một mô hình dataflow. Một token thường mang payload (giá trị hoặc bản ghi) và có thể kèm khóa tương quan, timestamp, metadata. Ý nghĩa cụ thể của token do runtime hoặc hợp đồng ứng dụng quy định.

Giả sử nút `CalculateDiscount` nhận một token đơn hàng có trường `couponCode`. Ta cần phân biệt:

| Tình huống | Token trên đầu vào? | Trường `couponCode` có mặt? | Giá trị trường | Ý nghĩa điển hình |
| --- | --- | --- | --- | --- |
| **Không có token** | Chưa | Không có payload để kiểm tra | Không áp dụng | Chưa có sự kiện/kết quả đầu vào cho lượt xử lý này |
| **Dữ liệu thiếu** | Có | **Không** | Không áp dụng | Bản ghi không chứa trường cần xét |
| **Giá trị null** | Có | **Có** | `null` | Trường hiện diện nhưng không mang giá trị cụ thể |
| **Có giá trị** | Có | Có | Ví dụ `"WELCOME10"` | Có thể đọc và xử lý giá trị thực |

Hãy kiểm tra theo thứ tự: **có token không**; nếu có, **payload có trường không**; nếu có trường, **giá trị có null không**.

```mermaid
flowchart TD
    A["Đầu vào của nút"] --> B{"Đã có token?"}
    B -->|"Chưa"| C["Chưa đủ dữ liệu theo điều kiện cổng"]
    B -->|"Có"| D{"Payload có trường couponCode?"}
    D -->|"Không"| E["Dữ liệu thiếu: áp dụng hợp đồng schema"]
    D -->|"Có"| F{"Giá trị bằng null?"}
    F -->|"Có"| G["Giá trị null: áp dụng nullability/nghiệp vụ"]
    F -->|"Không"| H["Có giá trị: xử lý bình thường"]
```

Điểm then chốt: **null và dữ liệu thiếu vẫn có thể nằm trong một token đã đến**. Chúng không đương nhiên làm nút “chưa đủ token”. Ngược lại, **không có token** nghĩa là chưa có đối tượng dữ liệu của lượt xử lý để kiểm tra các trường bên trong.

### Ví dụ thực tế

Với sự kiện cập nhật khách hàng:

- Nhận `{"customerId":"C-12","phone":null}`: token tồn tại, trường `phone` hiện diện với giá trị null.
- Nhận `{"customerId":"C-12"}`: token tồn tại, nhưng **thiếu** trường `phone`.
- Không nhận sự kiện nào cho `C-12`: **không có token** cập nhật khách hàng trong khoảng quan sát.

Ba trường hợp chỉ có thể được dùng thay thế nhau khi **hợp đồng ứng dụng định nghĩa rõ** như vậy.

## 2. Giá trị null: có trường, nhưng không có giá trị cụ thể

Trong JSON, `null` là một giá trị hợp lệ của kiểu JSON:

```json
{
  "orderId": "O-101",
  "couponCode": null,
  "totalVnd": 250000
}
```

Token chứa bản ghi này đã được phát và có thể đến nút nhận. Trường `couponCode` **tồn tại**, với giá trị null. Null có thể biểu diễn “chưa biết”, “không áp dụng”, “đã xóa” hoặc “không được cung cấp giá trị”, nhưng **ý nghĩa nào đúng phải do hợp đồng dữ liệu quyết định**.

Null không giống chuỗi rỗng `""`, số `0`, boolean `false`, danh sách rỗng `[]`, trường không xuất hiện trong đối tượng hoặc chưa có token trên cạnh. Chúng là những trạng thái khác nhau, ngay cả khi UI đều có thể hiển thị ô trống.

Nếu hợp đồng cho phép `couponCode: null` nghĩa là “không áp mã”, nút tính tiền có thể lập tức tính giá gốc. Nếu hợp đồng quy định mã giảm giá là bắt buộc và không được null, **token vẫn đã đến**, nhưng nút phải báo lỗi xác thực hoặc chuyển nhánh xử lý không hợp lệ; không nên chờ một token khác chỉ vì trường có null.

### Null trong ngôn ngữ lập trình chưa chắc là null của luồng

Ở Java, biến tham chiếu có thể chứa `null`. Nhưng Reactive Streams **không cho phép `onNext(null)`**: một phần tử phát qua Publisher phải khác null. Muốn mang ý nghĩa “trường này null”, hãy phát **đối tượng token không null**, bên trong chứa trường nullable.

```java
record CustomerUpdate(String customerId, String phone) {}

// Đối tượng CustomerUpdate không null; thuộc tính phone có thể null.
CustomerUpdate token = new CustomerUpdate("C-12", null);

// Publisher có thể phát token này qua onNext(token).
// Không được gọi onNext(null) để biểu diễn dữ liệu rỗng.
```

Trong một mô hình dataflow khác, runtime có thể cho phép token mang giá trị null trực tiếp. Quy tắc đó phải được xác nhận từ đặc tả runtime; không được suy từ Java sang Reactive Streams hoặc ngược lại.

## 3. Dữ liệu thiếu: trường không có trong payload

Trong bản ghi có cấu trúc, **dữ liệu thiếu (missing/absent field)** nghĩa là trường không xuất hiện:

```json
{
  "orderId": "O-101",
  "totalVnd": 250000
}
```

Không có khóa `couponCode`. Đây là khác biệt về **schema/presence**, không phải việc luồng chưa gửi token. Nguyên nhân có thể là trường tùy chọn, phiên bản schema cũ, nguồn chưa hỗ trợ trường mới, dữ liệu bị lược bỏ khi serialize hoặc bản ghi đầu vào không hợp lệ.

### Quy tắc diễn giải phụ thuộc loại hợp đồng

| Loại thông điệp | Trường thiếu có thể mang nghĩa gì? | Trường hiện diện với null có thể mang nghĩa gì? |
| --- | --- | --- |
| **Sự kiện đầy đủ (full snapshot)** | Trường tùy chọn bị bỏ qua, hoặc vi phạm schema nếu bắt buộc | Giá trị null hợp lệ hoặc vi phạm nullability |
| **Bản cập nhật từng phần (partial update)** | Không cập nhật trường đó, nếu hợp đồng quy định | Xóa/đặt null, nếu hợp đồng quy định |
| **Kết quả truy vấn** | Cột không được yêu cầu hoặc bị bỏ khỏi projection | Cột được trả về nhưng có giá trị null |
| **Thông điệp nhiều phiên bản** | Producer cũ chưa gửi trường mới | Producer chủ động gửi trường null |

Ví dụ hợp đồng cập nhật hồ sơ có thể định nghĩa:

```text
PATCH customer C-12
{}                    -> không thay đổi phone
{"phone": null}       -> xóa số điện thoại
{"phone": "090..."}   -> đặt số điện thoại mới
```

**Đây là quy ước của ví dụ PATCH**, không phải ngữ nghĩa mặc định của mọi API, JSON hay hệ thống lưu trữ. Một số giao thức không phân biệt được null và missing sau bước ánh xạ, hoặc gán ngữ nghĩa khác cho null.

### Phát hiện trường thiếu trong Java

Với `Map<String, Object>`, `map.get("phone") == null` không đủ để phân biệt null và missing: cả hai có thể cho kết quả `null`. Dùng `containsKey` trước khi đọc:

```java
import java.util.HashMap;
import java.util.Map;

public class FieldPresence {
    static String describe(Map<String, Object> data, String field) {
        if (!data.containsKey(field)) {
            return "MISSING";
        }
        Object value = data.get(field);
        return value == null ? "NULL" : "VALUE: " + value;
    }

    public static void main(String[] args) {
        Map<String, Object> presentNull = new HashMap<>();
        presentNull.put("phone", null);

        Map<String, Object> missing = new HashMap<>();
        missing.put("customerId", "C-12");

        Map<String, Object> presentValue = new HashMap<>();
        presentValue.put("phone", "0901234567");

        System.out.println(describe(presentNull, "phone"));  // NULL
        System.out.println(describe(missing, "phone"));      // MISSING
        System.out.println(describe(presentValue, "phone")); // VALUE: 0901234567
    }
}
```

`Optional.ofNullable(value)` cũng không giữ được sự phân biệt này vì cả giá trị null lẫn trường không tồn tại đều có thể bị chuyển thành `Optional.empty()`. Khi nghiệp vụ cần ba trạng thái, hãy giữ **thông tin presence riêng** hoặc dùng kiểu biểu diễn có ba trường hợp rõ ràng: `Missing`, `NullValue` và `Present(value)`.

## 4. Không có token: đầu vào chưa nhận phần tử cho lượt xử lý

Trong đồ thị dataflow, nút xử lý thường chỉ được kích hoạt khi đạt **quy tắc sẵn sàng (firing rule)**. Với nút cần token từ cả cổng A và B, chỉ token từ A đến thì B vẫn chưa có token tương ứng. Điều này là **trạng thái của cạnh/cổng đầu vào**, chưa liên quan đến trường null trong payload.

```mermaid
flowchart LR
    A["Nguồn A"] -->|"token A đã đến"| C["Ghép A và B"]
    B["Nguồn B"] -.->|"chưa có token B cho khóa này"| C
    C --> D["Kết quả"]
```

Ví dụ đơn hàng `O-101` đã đến luồng `orders` nhưng chưa có thanh toán khớp khóa trong luồng `payments`:

| Thời điểm | Token đơn hàng | Token thanh toán cùng `orderId` | Trạng thái nút ghép |
| --- | --- | --- | --- |
| 09:00:00 | `Order(O-101)` | Chưa có | Chờ token thanh toán |
| 09:00:01 | Đã lưu trạng thái chờ | Nhận `Payment(O-102)` | Vẫn chưa có token **khớp O-101** |
| 09:00:03 | Đã lưu trạng thái chờ | Nhận `Payment(O-101, note=null)` | Có thể ghép theo khóa; xử lý `note=null` theo schema |

Ở thời điểm 09:00:03, **token thanh toán đã đến** dù trường `note` là null. Nếu `note` không bắt buộc, null không ngăn phép ghép. Nếu trường bắt buộc không được null, phép ghép hoặc bước xác thực báo dữ liệu không hợp lệ; không nên lặng lẽ biến nó thành “chưa có token”.

### Không có token chưa phải hết luồng

Một cổng chưa nhận token có thể do nguồn chưa phát sự kiện, tác vụ upstream chưa xong, bộ lọc loại bỏ phần tử, downstream chưa cấp demand, hoặc dữ liệu đang chờ ghép khóa/cửa sổ thời gian. Trong những trường hợp đó **không thể chỉ từ sự im lặng mà kết luận nguồn đã hết dữ liệu hay báo lỗi**.

Trong Reactive Streams, `onComplete()` và `onError(cause)` là các tín hiệu kết thúc; chúng **không phải token dữ liệu gửi qua `onNext`**. Nếu một upstream kết thúc mà không phát token bắt buộc, runtime/ứng dụng áp dụng chính sách dữ liệu thiếu hoặc kết thúc, tránh chờ vô hạn.

## 5. Tác động đến điều kiện kích hoạt và lập lịch

Xét toán tử `CalculateTotal` có cổng `order` và `promotion`. Quy tắc của nó là **mỗi lượt xử lý cần một token đơn hàng và một token khuyến mãi tương ứng**:

```text
ready(orderId) =
    hasOrderToken(orderId)
    AND hasPromotionToken(orderId)

Sau khi ready:
    validate payload fields
    apply null/missing rules
    calculate and emit output
```

- Nếu **không có token `promotion`**, điều kiện sẵn sàng chưa đạt. Scheduler chưa thể thực hiện phép tính cần cả hai token.
- Nếu token `promotion` đã đến và `percentage=null`, điều kiện **có token** có thể đã đạt. Nút đọc hợp đồng: null nghĩa không có khuyến mãi, báo lỗi hay giá trị dự phòng?
- Nếu token `promotion` đến nhưng **thiếu `percentage`**, nút xử lý theo quy tắc *required/optional/default* của schema.

Một số toán tử không đợi mọi cổng. `merge` có thể phát khi một nhánh có token; `zip` cần phần tử từ mỗi nhánh để tạo cặp; `combineLatest` cần ít nhất một giá trị từ từng nhánh trước khi có thể kết hợp các giá trị mới. **Quy tắc readiness phụ thuộc toán tử**, không thể suy ra chỉ từ việc payload null hay thiếu trường.

Nên tách rõ hai lớp: **điều kiện token để nút đủ dữ liệu** và **điều kiện schema/nghiệp vụ để token hợp lệ**. Một token có đủ để đánh thức nút nhưng có thể bị validation từ chối; đó vẫn là một lần dữ liệu đến.

## 6. Xây dựng hợp đồng dữ liệu đủ rõ

Hợp đồng tốt cần giải quyết các câu hỏi ở cả cấp **luồng** và **payload**:

| Thành phần hợp đồng | Câu hỏi cần trả lời |
| --- | --- |
| Cardinality của token | Mỗi khóa nhận 0, 1 hay nhiều token? Có thứ tự hay không? |
| Khóa tương quan | Token nào thuộc cùng yêu cầu, giao dịch hoặc cửa sổ? |
| Điều kiện sẵn sàng | Cần mọi đầu vào, ít nhất một đầu vào, hay timeout/trigger? |
| Presence của trường | Trường bắt buộc hay có thể bị lược bỏ? |
| Nullability | Trường có thể hiện diện với giá trị null không? Null có nghĩa gì? |
| Default | Giá trị mặc định chỉ áp dụng khi thiếu, khi null, hay cả hai? |
| Kết thúc và lỗi | Nguồn kết thúc mà chưa phát token thì sao? Token sai schema thì sao? |
| Versioning | Producer và consumer có giữ sự khác nhau giữa missing/null qua các phiên bản không? |
| Delivery | Token có thể lặp hoặc đến sai thứ tự? Có cần idempotency/TTL không? |

Ví dụ một **hợp đồng minh họa** cho thông điệp cập nhật khách hàng:

```yaml
message: CustomerPhonePatch
correlationKey: customerId
fields:
  customerId:
    required: true
    nullable: false
  phone:
    required: false
    nullable: true
semantics:
  phoneMissing: leave_existing_value_unchanged
  phoneNull: clear_existing_value
  phonePresent: replace_existing_value
delivery:
  mayBeRetried: true
```

Đây là **đặc tả khái niệm** của bài học, không phải cú pháp cấu hình chuẩn của một framework. Nó giải thích tại sao `phone=null` khác với thiếu `phone`. Nếu **chưa có token `CustomerPhonePatch`**, hệ thống chưa nhận được yêu cầu sửa số điện thoại.

### Tính tương thích khi nâng cấp schema

Khi thêm trường mới, producer cũ có thể không gửi trường đó. Consumer phải quyết định nhận trường thiếu, áp default hay từ chối. Đặc biệt chú ý khi serializer/deserializer tự động:

- Lược bỏ trường có giá trị null khi chuyển thành JSON;
- Gán null cho trường không xuất hiện khi ánh xạ vào POJO;
- Gán mặc định `0`/`false` cho trường primitive;
- Gộp missing và null thành `Optional.empty()`.

Nếu nghiệp vụ cần phân biệt ba trạng thái, hãy kiểm tra **representation tại ranh giới hệ thống**, dùng field-presence metadata hoặc kiểu dữ liệu biểu diễn rõ sự hiện diện. Không đủ nếu chỉ kiểm tra object Java sau khi mọi phân biệt đã bị mất ở bước deserialize.

## 7. Ví dụ Java 17: tách trạng thái token và trạng thái trường

Ví dụ mô hình hóa token bằng đối tượng `EventToken` và một cổng bất đồng bộ bằng `CompletableFuture<EventToken>`. Nó minh họa **không có token** ở mức future đang pending; sau khi nhận token, nó phân biệt **trường thiếu**, **trường null** và **trường có giá trị**.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;

public class TokenAndFieldStates {
    record EventToken(String orderId, Map<String, Object> fields) {}

    static String fieldState(EventToken token, String field) {
        if (!token.fields().containsKey(field)) {
            return "MISSING";
        }
        Object value = token.fields().get(field);
        if (value == null) {
            return "NULL";
        }
        return "VALUE(" + value + ")";
    }

    public static void main(String[] args) {
        // Chưa hoàn tất => chưa có kết quả/token cho bước này.
        CompletableFuture<EventToken> input = new CompletableFuture<>();
        System.out.println("Token sẵn sàng? " + input.isDone());

        CompletableFuture<Void> processed = input.thenAccept(token ->
            System.out.println("O-101: " + fieldState(token, "couponCode"))
        );

        // Token đã đến; trong payload có trường couponCode = null.
        Map<String, Object> nullFields = new HashMap<>();
        nullFields.put("couponCode", null);
        input.complete(new EventToken("O-101", nullFields));
        processed.join();

        // Hai token khác, mỗi token chứa trạng thái field khác nhau.
        EventToken missing = new EventToken("O-102", Map.of());
        EventToken present = new EventToken(
            "O-103", Map.of("couponCode", "WELCOME10")
        );
        System.out.println("O-102: " + fieldState(missing, "couponCode"));
        System.out.println("O-103: " + fieldState(present, "couponCode"));
    }
}
```

Kết quả:

```text
Token sẵn sàng? false
O-101: NULL
O-102: MISSING
O-103: VALUE(WELCOME10)
```

Các điểm cần hiểu:

1. `input.isDone() == false` biểu diễn **future chưa hoàn tất**. Trong ví dụ, ta quy ước future hoàn tất thành công với `EventToken` **khác null** là nhận token.
2. `input.complete(new EventToken(...))` làm bước phụ thuộc đủ điều kiện thực thi. Token đã tồn tại dù `couponCode` là null.
3. `Map.of()` tạo payload không có trường `couponCode`: đó là **missing**, không phải chưa có token.
4. `Map.of("couponCode", "WELCOME10")` là trường có giá trị bình thường.

**Giới hạn cần nhớ:** `CompletableFuture` là một kết quả bất đồng bộ, không phải cổng streaming nhiều sự kiện. Java cho phép `CompletableFuture.completedFuture(null)`: future đã **hoàn tất thành công với kết quả null**; không được coi là pending. Future hoàn tất ngoại lệ và future bị hủy cũng khác việc “không có token”.

## 8. Reactive Streams: không dùng null làm tín hiệu vắng mặt

Trong Reactive Streams, những tình huống sau khác nhau:

```text
1. Không gửi onNext nào lúc này
   -> chưa có token mới tới subscriber

2. onNext(new EventToken("O-101", {"couponCode": null}))
   -> có token; trường couponCode hiện diện với null

3. onNext(new EventToken("O-102", {}))
   -> có token; trường couponCode bị thiếu

4. onComplete()
   -> nguồn kết thúc bình thường, không còn token tiếp theo

5. onError(cause)
   -> nguồn kết thúc bất thường
```

Đây là **các tình huống thay thế**, không phải chuỗi tín hiệu bắt buộc trong một subscription. Sau `onComplete` hoặc `onError` không còn `onNext` trên cùng subscription.

Vì `onNext(null)` bị cấm, không thể “phát null để báo không có token”. Nếu thuộc tính dữ liệu nullable, hãy đóng gói nó trong đối tượng token không null. Nếu muốn báo “không có kết quả hợp lệ”, cần nhánh điều khiển hoặc biểu diễn như `Result`, `Optional` hay thông điệp riêng theo hợp đồng; `Optional` một mình có thể không phân biệt missing và explicit null.

Với **backpressure**, subscriber có thể chưa cấp demand nên upstream không được gửi thêm phần tử, dù đã có dữ liệu trong bộ đệm. Việc không thấy `onNext` vì vậy không chứng minh nguồn hết token hoặc nguồn đã kết thúc.

### Ba cấp độ khi tổng hợp kết quả

Giả sử một pipeline gồm `Publisher<Order> -> validate -> enrich -> Subscriber`:

- Upstream **chưa gửi Order**: toán tử `validate` chưa có token để thực hiện kiểm tra.
- Upstream gửi `Order` **thiếu `customerId`**: `validate` đã nhận token, nên có thể chuyển sang luồng lỗi dữ liệu theo hợp đồng.
- Upstream gửi `Order` **có `customerId=null`**: `validate` đọc đúng trường nhưng áp ràng buộc non-null, có thể báo lỗi dữ liệu.
- Upstream gửi `Order` **hợp lệ**: `enrich` nhận token sau validation và có thể tiếp tục xử lý.

Đừng biến hai trường hợp vi phạm schema thành trạng thái “đợi input” nếu việc chờ không được thiết kế rõ. Nếu không, pipeline có nguy cơ giữ trạng thái vô hạn và khó truy vết nguồn dữ liệu lỗi.

## 9. Lỗi phổ biến trong pipeline và hệ phân tán

| Lỗi thiết kế | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `value == null` để phát hiện trường thiếu | Gộp null tường minh với field absent | Kiểm tra presence trước, rồi mới đọc giá trị |
| Dùng null thay cho “chưa có token” | Đánh đồng dữ liệu với sự kiện điều khiển | Tách cổng/sự kiện, trạng thái pending và payload |
| Gửi `onNext(null)` trong Reactive Streams | Vi phạm hợp đồng luồng | Bọc nullable field trong token không null |
| Token có trường bắt buộc null nhưng hệ thống cứ chờ thêm | Pipeline treo hoặc giữ state vô hạn | Xác thực schema và chuyển nhánh xử lý dữ liệu sai |
| Trường thiếu bị tự động thay bằng default chưa thống nhất | Sai kết quả nghiệp vụ, khó phát hiện producer cũ | Định nghĩa default, versioning và kiểm tra ở ranh giới |
| Im lặng được coi là stream complete | Mất phần tử đến muộn | Chờ terminal signal hoặc chính sách timeout rõ ràng |
| Chuyển mọi lỗi đọc nguồn thành giá trị null | Che giấu sự cố thành “không có dữ liệu” | Dùng kênh lỗi hoặc kiểu kết quả có nguyên nhân |
| Ghép token khác khóa khi chờ đầu vào | Dữ liệu hai yêu cầu bị trộn | Sử dụng khóa tương quan, TTL và giới hạn state |
| Không giữ presence qua serialization | Mất phân biệt null/missing giữa hai dịch vụ | Chọn schema/decoder hỗ trợ presence; test tương thích |

Trong hệ phân tán, token có thể bị trễ, lặp hoặc đến sai thứ tự. **Không có token cho một khóa** có thể chỉ là chưa đến, nhưng cũng có thể là mất dữ liệu do lỗi vận chuyển hoặc do logic lọc. Timeout/TTL, retry và deduplication là **chính sách xử lý** những bất định đó, không phải bằng chứng về giá trị null của payload.

Khi giám sát, nên đo riêng số token nhận được, số bản ghi thiếu field bắt buộc, số field null vi phạm hợp đồng, độ dài hàng đợi, số lần ghép quá hạn và số lỗi. Tránh đưa `orderId` hoặc khóa có cardinality lớn thành nhãn metrics nếu không cần; có thể lưu chúng trong trace/log được kiểm soát.

## 10. Checklist thiết kế hợp đồng và điều kiện kích hoạt

Trước khi nối hai nút dataflow, hãy trả lời:

1. **Token là gì?** Một sự kiện, bản ghi, kết quả future hay nhóm phần tử?
2. **Khi nào cổng được xem là có token?** Cần một phần tử, phần tử cùng khóa, hay tín hiệu hoàn tất?
3. **Trường nào bắt buộc?** Vắng trường thì dùng default, báo lỗi hay bỏ qua?
4. **Trường nào nullable?** Null là “không có”, “chưa biết”, “xóa” hay trạng thái nghiệp vụ khác?
5. **Khi không có token đúng hạn, hệ thống làm gì?** Chờ, timeout, phát kết quả một phần hay đóng nhánh?
6. **Khi nguồn hết hoặc lỗi thì sao?** Có phân biệt completion, error và cancellation không?
7. **Sau serialize/deserialize, presence có còn nguyên không?** Có test đủ missing, null và value không?
8. **Nếu token đến trùng, lệch thứ tự hoặc muộn thì sao?** Có khóa, TTL, idempotency và theo dõi trạng thái chưa?

### Tự kiểm tra

**Câu 1.** Token JSON `{"price":0,"discount":null}` đến nút tính tổng. Trường `discount` thiếu hay null? Có token hay chưa?

*Đáp án:* Token đã đến; `discount` **hiện diện với null**. `price=0` là giá trị số hợp lệ. Cách xử lý discount phụ thuộc hợp đồng.

**Câu 2.** Nút nhận `{"orderId":"O-5"}`, nhưng schema yêu cầu `customerId` bắt buộc và non-null. Có nên chờ thêm token để điền trường còn thiếu không?

*Đáp án:* Đây là **token có payload thiếu trường bắt buộc**. Trừ khi hợp đồng có cơ chế bổ sung trường từ token tiếp theo, nên đánh dấu dữ liệu không hợp lệ hoặc chuyển nhánh lỗi, thay vì coi token chưa đến.

**Câu 3.** `CompletableFuture<String>` đã hoàn tất thành công với `null`. Có đúng khi nói nó chưa nhận kết quả?

*Đáp án:* Không. Future **đã hoàn tất** với kết quả null; trạng thái này khác pending và khác hoàn tất ngoại lệ.

**Câu 4.** Subscriber trong Reactive Streams 20 giây không thấy `onNext`. Điều đó có chứng minh nguồn không có token hay đã kết thúc không?

*Đáp án:* Không. Nguồn có thể chưa có phần tử, phần tử đang đệm, downstream chưa cấp demand hoặc nguồn tạm thời im lặng. Cần xem thêm tín hiệu và trạng thái điều khiển.

**Câu 5.** API cập nhật định nghĩa “thiếu `phone` thì giữ nguyên; `phone=null` thì xóa”. Hai JSON `{}` và `{"phone":null}` có thể cùng ánh xạ sang một POJO chỉ có `String phone` mà không lưu presence không?

*Đáp án:* Có thể cùng cho `phone == null`, nhưng như vậy **mất ngữ nghĩa nghiệp vụ**. Cần cơ chế giữ field presence hoặc kiểu dữ liệu có trạng thái missing/null/value.

## Ghi nhớ

**Không có token** là trạng thái ở cấp cạnh/luồng: nút chưa nhận phần tử cần thiết cho lượt xử lý. **Dữ liệu thiếu** là trạng thái ở cấp cấu trúc payload: token đã đến nhưng không có trường được hỏi. **Giá trị null** là trạng thái ở cấp giá trị trường: token đã đến, trường tồn tại và mang null.

Hợp đồng dataflow cần định nghĩa riêng **điều kiện kích hoạt theo token**, **quy tắc presence/nullability/default của payload** và **tín hiệu kết thúc/lỗi**. Khi phân biệt đúng các lớp này, hệ thống sẽ ghép luồng chính xác, xử lý lỗi rõ ràng, kiểm soát backpressure và bảo toàn ý nghĩa dữ liệu giữa các dịch vụ.
