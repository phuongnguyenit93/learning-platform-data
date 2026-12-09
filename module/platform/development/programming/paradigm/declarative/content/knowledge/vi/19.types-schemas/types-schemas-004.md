# Biểu diễn lựa chọn, dữ liệu tùy chọn và trường hợp lỗi

Một hợp đồng dữ liệu thường có nhiều hơn một hình dạng hợp lệ. Người dùng có thể chọn thanh toán bằng thẻ hoặc chuyển khoản; một hồ sơ có thể có hoặc không có số điện thoại; một thao tác có thể thành công, thất bại do dữ liệu sai hoặc không thực hiện được vì hệ thống ngoài đang lỗi. Nếu biểu diễn những trường hợp này bằng một object có nhiều field nullable, chuỗi rỗng hoặc giá trị sentinel, chương trình dễ tạo ra trạng thái mâu thuẫn và buộc mọi nơi sử dụng phải tự đoán ý nghĩa.

Thiết kế kiểu và schema tốt làm rõ những trạng thái nào được phép, trường nào bắt buộc, lựa chọn nào loại trừ nhau và lỗi nào là một phần của kết quả. Trong Java, có thể dùng class/record, enum, Optional, sealed interface và kiểu Result. Ở ranh giới trao đổi dữ liệu, JSON Schema, OpenAPI, Avro hoặc Protocol Buffers mô tả cấu trúc để parser, validator, code generator và service khác cùng hiểu.

Đây là một phần quan trọng của lập trình khai báo: schema mô tả hình dạng dữ liệu hợp lệ, type system giới hạn trạng thái mà code có thể biểu diễn, còn runtime validator và application logic kiểm tra các điều kiện cần thiết. Bài này tập trung vào cách biểu diễn lựa chọn, dữ liệu tùy chọn và trường hợp lỗi sao cho ý nghĩa rõ ràng, có thể kiểm tra và tiến hóa an toàn.

## 1. Product type và sum type

Hai cấu trúc cơ bản giúp mô tả dữ liệu là product type và sum type.

**Product type** kết hợp nhiều thành phần; một giá trị chứa đồng thời các field đó. Java record là một ví dụ:

```java
public record Customer(
    String id,
    String name,
    String email
) {}
```

Một Customer gồm cả id, name và email. Có thể xem đây là tích của các kiểu thành phần: một giá trị có một String id, một String name và một String email.

**Sum type** biểu diễn một giá trị thuộc đúng một trong nhiều biến thể. Ví dụ, phương thức thanh toán có thể là thẻ hoặc chuyển khoản:

```java
public sealed interface PaymentMethod
        permits CardPayment, BankTransfer {}

public record CardPayment(
    String token,
    String lastFourDigits
) implements PaymentMethod {}

public record BankTransfer(
    String bankCode,
    String accountReference
) implements PaymentMethod {}
```

Một PaymentMethod là CardPayment hoặc BankTransfer. Mỗi biến thể có field riêng nên không thể vô tình tạo một object vừa có token thẻ vừa có thông tin chuyển khoản theo cùng một cấu trúc nullable.

Sealed type giới hạn các biến thể được phép, nhưng Java reference vẫn có thể là null và record vẫn có thể chứa field null nếu constructor không kiểm tra. Nếu các giá trị bắt buộc, hãy dùng constructor invariant, validation hoặc cơ chế non-null analysis phù hợp. Type shape giảm trạng thái sai nhưng không tự kiểm tra mọi quy tắc dữ liệu.

Product type phù hợp khi các thành phần cùng tồn tại. Sum type phù hợp khi dữ liệu có nhiều dạng loại trừ nhau. Một mô hình thực tế thường kết hợp cả hai: mỗi biến thể của sum type lại là một product type.

## 2. Vì sao nhiều field nullable dễ tạo trạng thái không hợp lệ?

Một cách biểu diễn kém rõ ràng có thể là:

```java
public record PaymentRequest(
    String method,
    String cardToken,
    String bankCode,
    String accountReference
) {}
```

Object này có thể rơi vào nhiều trạng thái:

- method là CARD và chỉ cardToken có giá trị.
- method là BANK và chỉ bankCode/accountReference có giá trị.
- method là CARD nhưng cardToken null.
- method là BANK nhưng lại có cả cardToken.
- method không nhận diện được nhưng các field khác vẫn có dữ liệu.
- Tất cả field đều null hoặc rỗng.

Nếu có ba field boolean hoặc nullable khác nhau, số tổ hợp có thể tăng nhanh, trong khi chỉ một vài tổ hợp thực sự hợp lệ. Mọi nơi sử dụng phải kiểm tra lại quy tắc kết hợp.

Sum type giảm số trạng thái có thể biểu diễn. Với sealed interface và record, compiler có thể giúp nhận diện các biến thể đã biết; validator vẫn cần kiểm tra nội dung của từng biến thể, nhưng cấu trúc tổng thể đã loại bỏ nhiều tổ hợp mâu thuẫn.

## 3. Enum phù hợp với tập lựa chọn đóng và đơn giản

Nếu lựa chọn chỉ là một trong vài giá trị không mang dữ liệu riêng, enum là cách biểu diễn phù hợp:

```java
public enum OrderStatus {
    PENDING,
    CONFIRMED,
    CANCELLED,
    COMPLETED
}
```

Field status của Order chỉ có thể chứa một trong các hằng số được định nghĩa, thay vì bất kỳ chuỗi nào:

```java
public record OrderSummary(
    String orderId,
    OrderStatus status
) {}
```

Enum giúp tránh các lỗi như viết nhầm CONFIMED hoặc dùng chuỗi rỗng để biểu diễn trạng thái chưa xác định. Nó cũng giúp IDE gợi ý và compiler kiểm tra các nhánh xử lý.

Tuy nhiên, enum không tự mô tả dữ liệu khác nhau giữa các lựa chọn. Nếu CARD cần token, còn BANK_TRANSFER cần bankCode và accountReference, một enum cộng nhiều field nullable không thể hiện hợp đồng tốt bằng sum type.

Khi enum được tuần tự hóa ra JSON hoặc lưu trong database, nên chọn cách biểu diễn ổn định như tên hằng hoặc mã rõ ràng. Không nên mặc định dùng ordinal vì thêm hoặc sắp xếp lại hằng số có thể làm thay đổi ý nghĩa dữ liệu cũ.

## 4. Sealed interface và record biểu diễn lựa chọn có kiểu

Java sealed types cho phép giới hạn các lớp trực tiếp được phép triển khai một interface hoặc kế thừa một class. Kết hợp với record, ta có thể mô hình hóa các biến thể dữ liệu bất biến và có tên rõ.

```java
public sealed interface ShippingOption
        permits HomeDelivery, StorePickup {}

public record HomeDelivery(
    String addressId,
    String deliveryWindow
) implements ShippingOption {}

public record StorePickup(
    String storeId
) implements ShippingOption {}
```

Code sử dụng có thể phân nhánh theo loại:

```java
if (option instanceof HomeDelivery home) {
    scheduleDelivery(home.addressId(), home.deliveryWindow());
} else if (option instanceof StorePickup pickup) {
    reserveAtStore(pickup.storeId());
}
```

Ví dụ dùng pattern matching for instanceof, có từ Java 16. Sealed classes/interfaces có từ Java 17. Pattern matching for switch được chuẩn hóa ở Java 21; nếu dùng switch pattern trong dự án, cần xác định Java toolchain phù hợp.

Sealed types giúp compiler và người đọc biết tập biến thể được cho phép trong module/package theo quy tắc khai báo. Khi thêm một biến thể mới, các điểm xử lý exhaustive có thể cần được cập nhật. Đây là lợi ích khi thay đổi mô hình: compiler có thể giúp phát hiện những nơi chưa xử lý trường hợp mới.

## 5. Discriminated union ở ranh giới JSON

Khi gửi sum type qua JSON, cần một discriminator để xác định biến thể. Ví dụ:

```json
{
  "kind": "card",
  "token": "tok_123",
  "lastFourDigits": "4242"
}
```

Hoặc:

```json
{
  "kind": "bankTransfer",
  "bankCode": "VCB",
  "accountReference": "acct_789"
}
```

Field kind phân biệt hai schema. Đây là discriminated union: parser đọc discriminator rồi chọn kiểu biến thể tương ứng.

Việc khai báo sealed interface trong Java không tự động khiến JSON có field kind. Serializer/deserializer cần được cấu hình polymorphic type handling, custom mapping hoặc DTO riêng để ghi và đọc discriminator theo đúng schema công khai.

Một schema JSON minh họa:

```json
{
  "oneOf": [
    {
      "type": "object",
      "properties": {
        "kind": { "const": "card" },
        "token": { "type": "string", "minLength": 1 },
        "lastFourDigits": {
          "type": "string",
          "pattern": "^[0-9]{4}$"
        }
      },
      "required": ["kind", "token", "lastFourDigits"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "kind": { "const": "bankTransfer" },
        "bankCode": { "type": "string", "minLength": 1 },
        "accountReference": { "type": "string", "minLength": 1 }
      },
      "required": ["kind", "bankCode", "accountReference"],
      "additionalProperties": false
    }
  ]
}
```

Trong JSON Schema, oneOf yêu cầu instance khớp chính xác một schema con. Nếu không khớp schema nào hoặc khớp nhiều hơn một schema, dữ liệu không hợp lệ. Discriminator giúp parser và công cụ định tuyến biến thể rõ hơn; trong OpenAPI, có thể khai báo discriminator propertyName cùng mapping nếu cần.

Không nên chỉ dựa vào tên field xuất hiện để đoán loại nếu hai biến thể có field trùng nhau hoặc schema có thể mở rộng. Một discriminator ổn định làm hợp đồng rõ ràng hơn.

## 6. Optional biểu diễn giá trị có thể vắng mặt

Trong Java, Optional<T> biểu diễn một giá trị có thể có hoặc không có:

```java
Optional<String> nickname = findNickname(customerId);


String displayName = nickname.orElse("Khách hàng");
```

Có thể hiểu Optional gần với sum type:

```text
Optional<T> = Empty | Present(T)
```

Optional giúp caller xử lý trường hợp không có giá trị một cách tường minh thay vì dereference null và gặp NullPointerException. Các thao tác thường dùng gồm isPresent, ifPresent, map, flatMap, orElse, orElseGet và orElseThrow.

Java thiết kế Optional chủ yếu để biểu diễn kết quả trả về có thể không tồn tại. Dùng Optional làm field, phần tử collection hoặc tham số method cần cân nhắc vì serializer, ORM và framework có thể có hỗ trợ khác nhau. Một DTO hoặc API schema thường cần biểu diễn rõ absent/null bằng cấu trúc dữ liệu phù hợp với giao thức.

Optional không thay thế validation. Optional.empty() có thể là hợp lệ nếu field tùy chọn; nó là lỗi nếu use case yêu cầu field đó bắt buộc. Quy tắc bắt buộc thuộc schema hoặc validation ở boundary.

## 7. Null, missing và empty là ba trạng thái khác nhau

Ở ranh giới dữ liệu, cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Missing | Field không xuất hiện trong payload hoặc nguồn dữ liệu |
| Null | Field có mặt nhưng giá trị được đặt rõ là null |
| Empty string | Field là chuỗi có độ dài bằng 0 |
| Empty collection | Field có mặt và chứa collection rỗng |
| Present value | Field có giá trị cụ thể |

Ví dụ JSON:

```json
{}
```

Không có field nickname.

```json
{ "nickname": null }
```

Field nickname hiện diện với giá trị null.

```json
{ "nickname": "" }
```

Field nickname là chuỗi rỗng.

```json
{ "tags": [] }
```

Field tags là collection rỗng, không phải missing.

Parser hoặc binder có thể ánh xạ một số trạng thái này về cùng một giá trị Java nếu không được cấu hình đặc biệt. Nếu nghiệp vụ cần phân biệt, schema và DTO phải giữ được sự khác biệt đó.

## 8. Optional và nullable không đồng nghĩa

Trong JSON Schema, property có thể không nằm trong danh sách required nhưng vẫn được phép có mặt. Nếu property có type string, null không tự động là giá trị hợp lệ.

Ví dụ property optional nhưng không nullable:

```json
{
  "type": "object",
  "properties": {
    "nickname": { "type": "string" }
  }
}
```

Vì nickname không nằm trong required, payload có thể bỏ qua field. Nếu có field thì phải là string.

Nếu muốn cho phép null, schema cần biểu diễn rõ:

```json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    }
  }
}
```

Như vậy, optional là câu hỏi field có bắt buộc xuất hiện không; nullable là câu hỏi null có phải một giá trị hợp lệ không. Hai trục này độc lập.

Trong OpenAPI 3.1, schema theo JSON Schema cho phép dùng type union như trên. OpenAPI 3.0 dùng cơ chế nullable: true theo dialect của phiên bản đó. Khi viết schema, cần theo đúng phiên bản OpenAPI và công cụ sinh code đang dùng.

## 9. Optional collection và collection rỗng

Một field danh sách có thể có các ý nghĩa khác nhau:

- Missing: caller không cung cấp danh sách, có thể hiểu là không yêu cầu thay đổi.
- Null: caller chủ động gửi null, nếu schema cho phép.
- Empty list: caller cung cấp danh sách rỗng, có thể có nghĩa là xóa hết hoặc không chọn phần tử nào.
- Non-empty list: caller cung cấp các phần tử cụ thể.

Không nên tự động chuyển tất cả trường hợp thành List.of(). Nếu missing và empty mang ý nghĩa khác nhau, việc chuẩn hóa sớm sẽ làm mất thông tin.

Trong Java, Optional<List<T>> có thể biểu diễn absent so với present collection, nhưng vẫn cần xác định null có được phép hay không và serializer/deserializer xử lý ra sao. Nếu dữ liệu đi qua PATCH hoặc cần ba trạng thái, một kiểu cập nhật tường minh thường rõ hơn.

## 10. PATCH cần phân biệt không gửi field với xóa field

Với API cập nhật từng phần, ba trạng thái thường cần được biểu diễn:

1. Không gửi field: giữ nguyên giá trị hiện tại.
2. Gửi null: xóa hoặc đặt giá trị về null nếu hợp đồng cho phép.
3. Gửi giá trị: cập nhật thành giá trị mới.

Ví dụ người dùng cập nhật hồ sơ:

```json
{}
```

Không thay đổi email.

```json
{ "email": null }
```

Xóa email nếu nghiệp vụ cho phép.

```json
{ "email": "new@example.com" }
```

Đặt email mới.

Nếu binder chuyển cả missing và null thành Optional.empty(), ứng dụng không thể biết caller muốn giữ nguyên hay xóa. Cần dùng representation hỗ trợ tri-state, ví dụ wrapper riêng, JsonNullable hoặc một DTO cập nhật được deserialize với thông tin field presence.

## 11. Kiểu tri-state cho cập nhật từng phần

Có thể mô hình hóa rõ ba trạng thái bằng sealed interface:

```java
import java.util.Objects;

public sealed interface FieldPatch<T>
        permits Unchanged, Clear, SetValue {}

public record Unchanged<T>() implements FieldPatch<T> {}

public record Clear<T>() implements FieldPatch<T> {}

public record SetValue<T>(T value) implements FieldPatch<T> {
    public SetValue {
        Objects.requireNonNull(value);
    }
}
```

Ý nghĩa:

- Unchanged: không cập nhật field.
- Clear: xóa giá trị hiện tại.
- SetValue(value): thay bằng giá trị mới.

Kiểu này làm cho ý định của caller rõ ở tầng application. Việc deserialize JSON thành FieldPatch cần custom deserializer hoặc thư viện hỗ trợ; không nên giả định Jackson tự hiểu tri-state chỉ từ sealed interface.

Khi áp dụng:

```java
Objects.requireNonNull(patch);

if (patch instanceof Unchanged<?>) {
    // Giữ nguyên.
} else if (patch instanceof Clear<?>) {
    profile.clearEmail();
} else if (patch instanceof SetValue<?> set) {
    // patch có kiểu FieldPatch<String>, nên value ở đây phải là String.
    profile.changeEmail((String) set.value());
}
```

Các wildcard pattern ở đây tránh dùng parameterized type không reifiable trong instanceof. Vì patch có kiểu FieldPatch<String>, việc ép kiểu value về String dựa trên invariant của kiểu ở thời điểm biên dịch; không nên truyền raw type hoặc phá generic contract ở nơi khác.

## 12. Giá trị mặc định không giống với Optional

Một field có default là một field mà hệ thống cung cấp giá trị khi caller không khai báo. Một field optional có thể không tồn tại và ứng dụng giữ nguyên trạng thái absent.

Ví dụ:

```java
int pageSize = request.pageSize().orElse(20);
```

Ở đây, Optional cho biết request có cung cấp pageSize hay không; ứng dụng chọn default 20 khi không có. Default là chính sách của use case hoặc schema, không phải bản chất của Optional.

Không nên dùng default để che dữ liệu sai. Nếu pageSize là -5, không nên tự động thay thành 20 trừ khi hợp đồng công bố rõ quy tắc clamp. Thường nên validate miền giá trị và trả lỗi phù hợp.

Với cấu hình, cần phân biệt default ở schema, default ở binder và default ở application code. Nếu nhiều lớp cùng đặt default, phải xác định thứ tự và nguồn sự thật.

## 13. Sentinel value thường làm mờ ý nghĩa

Một số chương trình dùng giá trị đặc biệt để biểu diễn không có dữ liệu:

```java
int age = -1;             // -1 nghĩa là không biết?
String phone = "";       // chuỗi rỗng nghĩa là không có?
OrderStatus status = null; // chưa xác định hay lỗi?
```

Sentinel value tiết kiệm một kiểu dữ liệu, nhưng ý nghĩa của nó thường chỉ tồn tại trong quy ước ngầm. Một nơi có thể hiểu -1 là chưa nhập; nơi khác có thể coi đó là dữ liệu lỗi; một phép tính có thể vô tình dùng -1 như số hợp lệ.

Nên biểu diễn trạng thái vắng mặt bằng Optional hoặc kiểu riêng, trạng thái chưa biết bằng một biến thể có tên, và lỗi bằng kiểu lỗi phù hợp. Nếu -1 thực sự là một giá trị hợp lệ trong miền, càng không nên dùng nó để đại diện cho absent.

## 14. Result/Either biểu diễn thành công hoặc thất bại như dữ liệu

Optional chỉ phân biệt có giá trị và không có giá trị. Nó không cho biết vì sao không có. Với một thao tác có nhiều kết quả, có thể dùng Result hoặc Either:

```java
import java.util.Objects;

public sealed interface Result<T, E>
        permits Success, Failure {}

public record Success<T, E>(T value) implements Result<T, E> {
    public Success {
        Objects.requireNonNull(value);
    }
}

public record Failure<T, E>(E error) implements Result<T, E> {
    public Failure {
        Objects.requireNonNull(error);
    }
}
```

Một use case có thể trả:

```java
Result<Order, PlaceOrderError> placeOrder(PlaceOrderCommand command);
```

PlaceOrderError có thể là một sum type:

```java
public sealed interface PlaceOrderError
        permits InvalidOrder, ProductUnavailable, CreditLimitExceeded {}

public record InvalidOrder(String reason) implements PlaceOrderError {}

public record ProductUnavailable(String productId)
        implements PlaceOrderError {}

public record CreditLimitExceeded(String customerId)
        implements PlaceOrderError {}
```

Kết quả cho biết thao tác thành công với Order hoặc thất bại bằng một lỗi đã được định nghĩa. Caller phải xử lý hai nhánh thay vì giả định luôn có kết quả.

Result/Either không phải kiểu có sẵn trong JDK với đúng API trên; đây là mô hình minh họa có thể tự định nghĩa hoặc dùng thư viện functional phù hợp.

## 15. Phân biệt absent với error

Không tìm thấy dữ liệu có thể là một kết quả bình thường hoặc một lỗi tùy ngữ cảnh:

- Tìm nickname tùy chọn: không có nickname có thể là hợp lệ, phù hợp với Optional.
- Tìm order theo ID trong trang chi tiết: không tìm thấy có thể là lỗi nghiệp vụ NotFound.
- Tìm user để đăng nhập: không tìm thấy có thể được ánh xạ thành lỗi xác thực chung, tránh tiết lộ tài khoản tồn tại hay không.

Optional chỉ nên dùng khi “không có” là trạng thái đủ thông tin cho caller. Nếu caller cần biết nguyên nhân, loại lỗi hoặc cách xử lý tiếp, dùng Result/Either hoặc exception có kiểu phù hợp.

Không nên biến mọi lỗi thành Optional.empty(). Làm vậy có thể khiến lỗi database, timeout hoặc lỗi lập trình bị hiểu nhầm thành “không có dữ liệu”.

## 16. Lỗi kỳ vọng và exception

Có thể chia lỗi thành hai nhóm khái quát:

**Kết quả thất bại có thể dự đoán** là một phần của hợp đồng use case, ví dụ dữ liệu không hợp lệ, sản phẩm hết hàng hoặc hạn mức không đủ. Có thể biểu diễn bằng Result/Either hoặc một response có discriminated union.

**Sự cố bất thường hoặc hạ tầng** như database unavailable, network timeout, lỗi cấu hình hoặc bug thường được biểu diễn bằng exception, error channel hoặc cơ chế tương đương của framework.

Ranh giới không tuyệt đối. Một thư viện có thể biểu diễn timeout bằng Result; một ứng dụng có thể dùng exception có kiểu cho lỗi nghiệp vụ. Điều quan trọng là caller biết trường hợp nào cần xử lý như một nhánh bình thường, trường hợp nào cần retry, báo lỗi hoặc để lỗi lan tới boundary.

Không nên bắt mọi exception rồi chuyển thành một giá trị null. Cách đó làm mất nguyên nhân và có thể biến sự cố hệ thống thành dữ liệu vắng mặt.

## 17. Error type có cấu trúc giúp caller xử lý rõ ràng

Một error type nên chứa mã ổn định và dữ liệu cần thiết để xử lý, không chỉ một chuỗi thông báo:

```java
import java.time.Duration;

public sealed interface PaymentError
        permits CardDeclined, PaymentProviderUnavailable,
                InvalidPaymentRequest {}

public record CardDeclined(String providerCode)
        implements PaymentError {}

public record PaymentProviderUnavailable(Duration retryAfter)
        implements PaymentError {}

public record InvalidPaymentRequest(String field, String code)
        implements PaymentError {}
```

Caller có thể xử lý từng trường hợp:

```java
if (result instanceof Failure<?, ?> failure) {
    PaymentError error = (PaymentError) failure.error();

    if (error instanceof CardDeclined declined) {
        // Yêu cầu người dùng chọn phương thức khác.
    } else if (error instanceof PaymentProviderUnavailable unavailable) {
        // Có thể retry theo retryAfter và chính sách idempotency.
    } else if (error instanceof InvalidPaymentRequest invalid) {
        // Trả lỗi validation cho field tương ứng.
    }
}
```

Error code nên ổn định hơn message để client có thể xử lý mà không phải phân tích chuỗi theo ngôn ngữ. Không đưa stack trace, SQL, token hoặc thông tin nội bộ vào error payload công khai.

## 18. Validation kiểm tra dữ liệu so với schema

Schema mô tả hình dạng dữ liệu và một số ràng buộc: field bắt buộc, kiểu, giới hạn, enum, pattern hoặc các biến thể. Validator kiểm tra một instance có tuân theo schema đó hay không.

Ví dụ Java:

```java
public record CreateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Email
    String email,

    @Min(0)
    @Max(130)
    Integer age
) {}
```

Bean Validation có thể kiểm tra các điều kiện khai báo khi được gọi qua Validator hoặc tích hợp framework. Tuy nhiên, một annotation như @Email không xác minh email thực sự tồn tại; @Min không chứng minh người dùng có quyền thực hiện thao tác.

Validation nên diễn ra ở boundary để từ chối payload sai trước khi vào use case. Domain model vẫn cần bảo vệ invariant cốt lõi vì object có thể được tạo từ nhiều đường khác nhau ngoài HTTP.

## 19. JSON Schema và OpenAPI mô tả cấu trúc trao đổi

JSON Schema có thể mô tả object, required properties, kiểu dữ liệu, giới hạn, pattern và các tổ hợp schema. OpenAPI sử dụng schema để mô tả request/response của API, đồng thời thêm path, operation, security và response status.

Các tổ hợp phổ biến:

| Từ khóa | Ý nghĩa |
|---|---|
| allOf | Instance phải thỏa tất cả schema con |
| anyOf | Instance phải thỏa ít nhất một schema con |
| oneOf | Instance phải thỏa chính xác một schema con |
| not | Instance không được thỏa schema con |
| enum | Giá trị phải thuộc danh sách cho phép |
| const | Giá trị phải bằng một giá trị cố định |
| required | Các property được liệt kê phải xuất hiện |
| additionalProperties | Kiểm soát property không được khai báo rõ |

Schema giúp client, server, code generator và công cụ kiểm thử dùng chung hợp đồng. Tuy nhiên, không phải mọi quy tắc nghiệp vụ đều biểu diễn tốt trong JSON Schema. Những điều kiện phụ thuộc dữ liệu database, quyền hoặc thời gian thực thi vẫn cần application/domain logic.

## 20. Thiết kế response lỗi HTTP như một hợp đồng

API nên trả lỗi có cấu trúc, mã ổn định và status phù hợp. Ví dụ:

```json
{
  "type": "https://api.example/problems/validation",
  "title": "Request không hợp lệ",
  "status": 400,
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Email không đúng định dạng"
    }
  ]
}
```

Một response lỗi có thể phân biệt:

- Validation error: payload sai cấu trúc hoặc miền giá trị.
- Not found: tài nguyên không tồn tại hoặc không được phép tiết lộ.
- Conflict: trạng thái hiện tại không cho phép thao tác.
- Unauthorized/Forbidden: thiếu xác thực hoặc quyền.
- Rate limited: vượt giới hạn yêu cầu.
- Internal/Unavailable: sự cố kỹ thuật cần xử lý ở mức hệ thống.

Không nên ánh xạ mọi thất bại thành HTTP 400. Lỗi client, lỗi nghiệp vụ, lỗi xác thực và lỗi hạ tầng có ý nghĩa khác nhau. Cũng không nên trả 500 cho một lỗi validation thông thường.

## 21. SQL NULL và logic ba giá trị

SQL dùng NULL để biểu diễn dữ liệu chưa biết hoặc không áp dụng trong một số ngữ cảnh. So sánh với NULL thường tạo kết quả UNKNOWN thay vì TRUE/FALSE:

```sql
SELECT *
FROM customer
WHERE email = NULL;
```

Điều kiện trên không đúng cách để tìm giá trị null; cần dùng:

```sql
SELECT *
FROM customer
WHERE email IS NULL;
```

Vì SQL có logic ba giá trị, biểu thức trong WHERE chỉ giữ hàng khi điều kiện là TRUE; FALSE và UNKNOWN đều không được chọn. Điều này khác với boolean hai giá trị trong Java và có thể gây bất ngờ khi kết hợp NOT, AND, OR.

Nếu schema cho phép null, cần xác định null nghĩa là chưa biết, chưa cung cấp hay không áp dụng. Không nên dùng NULL thay cho mọi trạng thái vắng mặt hoặc lỗi. Với quan hệ và constraint database, cần hiểu semantics cụ thể của hệ quản trị; ví dụ cách UNIQUE xử lý nhiều giá trị NULL có thể khác giữa các database.

## 22. Tiến hóa schema và khả năng tương thích

Schema là hợp đồng giữa producer và consumer. Thay đổi schema có thể ảnh hưởng đến client cũ, dữ liệu đã lưu và các dịch vụ đang triển khai lệch phiên bản.

Một số thay đổi thường gặp:

| Thay đổi | Rủi ro tương thích |
|---|---|
| Thêm field optional | Thường dễ tương thích nếu consumer bỏ qua field lạ |
| Thêm field required | Consumer cũ hoặc producer cũ có thể không đáp ứng |
| Đổi tên field | Có thể làm client cũ không đọc được |
| Đổi kiểu field | Parser và code sinh có thể lỗi |
| Thêm enum value | Consumer exhaustive hoặc enum parser cũ có thể thất bại |
| Thêm biến thể sum type | Consumer cũ có thể không biết cách xử lý |
| Thu hẹp miền giá trị | Dữ liệu trước đây hợp lệ có thể bị từ chối |
| Đổi ý nghĩa null/default | Có thể thay đổi hành vi dù cấu trúc không đổi |

Thêm một biến thể vào sealed union có thể là thay đổi phá vỡ đối với consumer giả định chỉ có tập biến thể cũ. Với giao thức cần tương thích dài hạn, cần chiến lược unknown variant, versioning hoặc quy tắc consumer phải bỏ qua/giữ lại loại chưa biết nếu format hỗ trợ.

## 23. Forward compatibility và backward compatibility

**Backward compatibility** hỏi: phiên bản mới có đọc/hiểu dữ liệu được tạo bởi phiên bản cũ không?

**Forward compatibility** hỏi: consumer cũ có thể tiếp tục xử lý dữ liệu do producer mới tạo không?

Ví dụ, consumer cũ đọc enum status bằng cách parse tên thành Java enum. Nếu producer mới gửi một status chưa biết, parser có thể thất bại. Một chiến lược khác là lưu raw string và có nhánh UNKNOWN, nhưng điều đó làm mô hình type an toàn hơn cần thêm xử lý.

Với sum type, có thể định nghĩa một biến thể Unknown chứa raw payload hoặc discriminator chưa nhận diện nếu giao thức và thư viện hỗ trợ. Điều này giúp proxy hoặc consumer trung gian giữ dữ liệu chưa hiểu mà không làm mất nội dung.

Không nên thêm giá trị default tùy tiện cho biến thể chưa biết nếu việc đó khiến client hiểu sai ý nghĩa nghiệp vụ. Unknown nên được giữ như một trạng thái riêng, không giả làm biến thể đã biết.

## 24. Versioning và migration

Khi hợp đồng thay đổi lớn, có thể:

- Dùng endpoint version như /v1 và /v2.
- Dùng version field trong message/event.
- Tạo schema mới và hỗ trợ đọc song song trong giai đoạn chuyển đổi.
- Thêm field mới trước, triển khai consumer hiểu field, rồi mới bắt đầu producer gửi dữ liệu đó.
- Migration dữ liệu theo batch với kiểm tra và khả năng rollback.

Với event schema, cần cân nhắc dữ liệu lịch sử còn được replay trong tương lai. Consumer mới có thể phải đọc event cũ; consumer cũ có thể nhận event mới trong thời gian rolling deployment.

Schema registry hoặc compatibility checker có thể kiểm tra thay đổi trước khi publish. Nhưng kết quả checker phụ thuộc policy được chọn (BACKWARD, FORWARD, FULL hoặc biến thể theo nền tảng); không có một nhãn tương thích duy nhất phù hợp mọi hệ thống.

## 25. Chọn representation theo ý nghĩa nghiệp vụ

| Nhu cầu | Representation thường phù hợp |
|---|---|
| Tập trạng thái nhỏ, không có payload riêng | enum |
| Một trong nhiều biến thể có dữ liệu riêng | sealed interface/record và discriminated union |
| Giá trị có thể không tồn tại, không cần nguyên nhân | Optional<T> |
| Field cập nhật có ba trạng thái giữ/xóa/đặt | tri-state patch type |
| Thành công hoặc lỗi có kiểu | Result<T,E>/Either |
| Lỗi bất thường của hạ tầng | exception hoặc error channel |
| Hợp đồng JSON/API | JSON Schema/OpenAPI |
| Ràng buộc lưu trữ | database constraints và migration |
| Dữ liệu tùy chọn có default | optional field kết hợp chính sách default rõ ràng |

Trước khi chọn kiểu, hãy viết ra các trạng thái hợp lệ bằng ngôn ngữ nghiệp vụ. Nếu một object có nhiều tổ hợp field nhưng chỉ một vài tổ hợp hợp lệ, cân nhắc sum type. Nếu cần phân biệt missing và null, kiểm tra khả năng của serializer và schema. Nếu caller cần biết lý do thất bại, Optional có thể không đủ.

## 26. Kiểm thử lựa chọn, optional và error cases

Kiểm thử nên bao phủ các nhánh và ranh giới của hợp đồng:

1. Mỗi biến thể sum type được parse và xử lý đúng.
2. Discriminator thiếu, sai hoặc không được hỗ trợ được xử lý theo policy.
3. Field required bị thiếu phải tạo lỗi.
4. Field optional bị thiếu phải giữ đúng semantics.
5. Null, empty string và empty collection được phân biệt khi hợp đồng yêu cầu.
6. PATCH không gửi field, gửi null và gửi giá trị tạo ba hành vi đúng.
7. Enum không nhận diện được được xử lý an toàn.
8. Result success và từng error variant được xử lý đầy đủ.
9. Error response không làm lộ dữ liệu nhạy cảm.
10. Schema cũ và mới được kiểm tra tương thích theo policy.
11. SQL NULL được kiểm tra với truy vấn và constraint thực tế.
12. Consumer có thể xử lý unknown variant theo hợp đồng.

Property-based testing có thể sinh nhiều tổ hợp dữ liệu để tìm trường hợp không hợp lệ mà test ví dụ đơn lẻ bỏ sót. Contract test giữa producer và consumer giúp phát hiện schema drift trước khi triển khai.

## 27. Những lỗi thiết kế thường gặp

- Dùng nhiều field nullable để biểu diễn các lựa chọn loại trừ nhau.
- Dùng chuỗi tự do thay enum hoặc discriminator mà không có validation.
- Dùng null, chuỗi rỗng hoặc số sentinel để đại diện cho nhiều ý nghĩa.
- Coi optional và nullable là cùng một khái niệm.
- Dùng Optional.empty() để che lỗi kỹ thuật hoặc lỗi nghiệp vụ.
- Dùng Optional<List<T>> mà không xác định absent và empty khác nhau ra sao.
- Dùng DTO PATCH không giữ được thông tin field có được gửi hay không.
- Dùng một exception chung cho mọi trường hợp thất bại.
- Trả message nội bộ hoặc invalid value nhạy cảm cho client.
- Thêm enum/union variant mà không kiểm tra consumer cũ.
- Đổi default hoặc semantics của null mà không version hóa hợp đồng.
- Cho rằng schema validation thay thế domain invariant hoặc database constraint.

## 28. Cách đọc một type và schema contract

Khi xem một DTO, record, sealed interface hoặc schema, hãy hỏi:

1. Dữ liệu là product type hay sum type?
2. Những field nào bắt buộc và field nào có thể vắng mặt?
3. Null có hợp lệ không, và nó có ý nghĩa gì?
4. Empty string hoặc empty collection khác missing như thế nào?
5. Có discriminator ổn định cho từng biến thể không?
6. Một biến thể có field nào bắt buộc riêng?
7. Optional có đủ diễn đạt hay cần tri-state?
8. Kết quả thất bại là absent, Result/Either hay exception?
9. Error code có ổn định và đủ dữ liệu để caller xử lý không?
10. Schema có kiểm tra đúng kiểu, miền giá trị và tổ hợp không?
11. Domain model và database có bảo vệ invariant quan trọng không?
12. Thay đổi schema có tương thích với producer/consumer cũ không?

Biểu diễn lựa chọn, dữ liệu tùy chọn và trường hợp lỗi tốt giúp loại bỏ trạng thái mơ hồ ngay từ hợp đồng. Product type mô tả các thành phần cùng tồn tại; sum type mô tả các biến thể loại trừ nhau; Optional mô tả sự vắng mặt; tri-state giữ được ý nghĩa của PATCH; Result/Either biểu diễn thất bại có kiểu; schema xác định cấu trúc trao đổi và validation kiểm tra dữ liệu thực tế. Khi mỗi trạng thái có tên và ý nghĩa rõ ràng, compiler, validator, engine và consumer có thể phối hợp để phát hiện lỗi sớm và tiến hóa hợp đồng an toàn hơn.
