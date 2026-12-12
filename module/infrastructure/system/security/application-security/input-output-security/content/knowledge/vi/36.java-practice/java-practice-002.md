# Jackson cấu hình allowlist type và giới hạn input

Jackson thường được dùng để chuyển JSON thành object Java trong API, message consumer và các luồng tích hợp. Khi dữ liệu đến từ client hoặc hệ thống bên ngoài, quá trình deserialize là một ranh giới bảo mật: payload có thể khai báo kiểu không mong đợi, lồng object quá sâu, chứa chuỗi hoặc số rất lớn, có nhiều phần tử, hoặc cố tình làm parser và ứng dụng tiêu thụ quá nhiều CPU/bộ nhớ.

Hai nhóm kiểm soát cần được cấu hình cùng nhau:

- **Allowlist type:** nếu hợp đồng thật sự cần nhiều kiểu object, chỉ chấp nhận những kiểu đã định nghĩa và có tên logic cố định. Không để payload chọn tên lớp Java tùy ý.
- **Giới hạn input:** giới hạn byte của request trước khi parse, giới hạn độ sâu và kích thước token trong parser, kiểm tra số phần tử và kích thước trường theo hợp đồng, sau đó mới chuyển dữ liệu vào nghiệp vụ.

Với API thông thường, lựa chọn an toàn nhất là deserialize vào DTO cụ thể, có cấu trúc cố định và không bật polymorphic default typing toàn cục. Chỉ dùng polymorphism tại trường thực sự cần nhiều biến thể, với discriminator và danh sách subtype được kiểm soát trong mã nguồn.

## 1. Rủi ro khi cho payload quyết định kiểu Java

JSON tự nó chỉ mô tả object, array, string, number, boolean và null. Một thư viện có thể bổ sung metadata kiểu để biết nên tạo instance Java nào. Nếu ứng dụng bật default typing rộng hoặc dùng `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)`, dữ liệu đầu vào có thể chứa tên lớp cần deserialize.

Ví dụ, payload có metadata kiểu như sau:

```json
{
  "@class": "com.example.SomeJavaType",
  "value": "..."
}
```

Nếu ứng dụng cho phép class name do người gửi cung cấp, attacker có thể thử chọn một lớp nằm trên classpath mà quá trình khởi tạo hoặc xử lý thuộc tính gây tác dụng phụ nguy hiểm. Đây là một trong các điều kiện dẫn tới deserialization gadget chain. Khả năng khai thác cụ thể phụ thuộc vào phiên bản Jackson, lớp có mặt trên classpath, cấu hình và luồng xử lý; không nên dựa vào việc hiện tại chưa thấy gadget để xem cấu hình mở là an toàn.

Các cấu hình cần tránh với dữ liệu không tin cậy gồm:

- `ObjectMapper.enableDefaultTyping(...)` hoặc `activateDefaultTyping(...)` với validator quá rộng.
- `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` hay `Id.MINIMAL_CLASS` trên kiểu được nhận trực tiếp từ client.
- Cho phép mọi lớp trong một package lớn chỉ vì package đó thuộc ứng dụng.
- Dùng class name, tên package hoặc tên implementation do payload gửi để gọi `Class.forName`, reflection hay khởi tạo object.
- Chấp nhận metadata kiểu từ một trường tùy ý rồi chuyển object đó vào tầng domain.

Ngay cả khi đã kiểm tra chữ ký hoặc xác thực nguồn gửi, vẫn nên giữ allowlist kiểu và giới hạn tài nguyên. Producer hợp lệ có thể bị xâm nhập, bị cấu hình sai hoặc gửi message quá lớn ngoài dự kiến.

## 2. Ưu tiên DTO cụ thể khi không cần polymorphism

Nếu endpoint chỉ nhận một hình dạng dữ liệu, hãy khai báo một request DTO rõ ràng. Không cần metadata kiểu trong JSON:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateNoteRequest(
    @NotBlank
    @Size(max = 200)
    String title,

    @NotBlank
    @Size(max = 10_000)
    String body
) {}
```

Controller nhận đúng DTO đã định nghĩa:

```java
@PostMapping("/notes")
public NoteResponse create(@Valid @RequestBody CreateNoteRequest request) {
    return noteService.create(request.title(), request.body());
}
```

DTO cụ thể giúp giới hạn trường được bind và giảm số kiểu mà Jackson phải khởi tạo. Các trường như `ownerId`, `tenantId`, `role`, `approved` hoặc `createdAt` nên được lấy từ ngữ cảnh xác thực và domain, không được nhận chỉ vì entity có các thuộc tính đó. Kiểm tra quyền và quy tắc nghiệp vụ vẫn cần thực hiện sau khi DTO được deserialize.

Nếu hợp đồng không cho phép thuộc tính lạ, có thể cấu hình Jackson từ chối unknown property. Với một API version cụ thể, hành vi từ chối thường giúp phát hiện producer gửi sai schema và ngăn trường nhạy cảm bị âm thầm bỏ qua. Nếu hợp đồng cần khả năng tương thích mở rộng, hãy xác định rõ vùng extension có giới hạn thay vì mở toàn bộ object.

## 3. Dùng discriminator logic và allowlist subtype

Một số API thực sự cần trường payload có nhiều dạng, ví dụ phương thức thanh toán. Khi đó, dùng một discriminator có tên logic cố định như `kind`, không dùng tên lớp Java. `@JsonSubTypes` khai báo rõ các subtype được phép:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPaymentRequest.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransferRequest.class, name = "bank_transfer")
})
public sealed interface PaymentMethodRequest
    permits CardPaymentRequest, BankTransferRequest {}

public record CardPaymentRequest(
    @NotBlank @Size(max = 40) String paymentToken
) implements PaymentMethodRequest {}

public record BankTransferRequest(
    @NotBlank @Size(max = 34) String accountReference,
    @NotBlank @Pattern(regexp = "^[A-Z]{2}$") String countryCode
) implements PaymentMethodRequest {}

public record CreatePaymentRequest(
    @jakarta.validation.constraints.NotNull
    @jakarta.validation.Valid
    PaymentMethodRequest method
) {}
```

Payload hợp lệ có thể là:

```json
{
  "kind": "card",
  "paymentToken": "tok_example_123"
}
```

Hoặc:

```json
{
  "kind": "bank_transfer",
  "accountReference": "acct_92831",
  "countryCode": "VN"
}
```

Jackson chỉ ánh xạ `card` và `bank_transfer` sang hai lớp được khai báo. Một giá trị như `kind: "com.example.OtherClass"` không được hiểu là class name; nó không khớp tên logic và phải bị từ chối. Không thêm subtype chỉ để giải quyết một payload lạ mà chưa xác định lý do nghiệp vụ.

Khai báo `sealed interface` trong Java giúp giới hạn các implementation được phép ở cấp ngôn ngữ, nhưng allowlist của Jackson vẫn đến từ `@JsonSubTypes`. Nếu dự án dùng Java hoặc Jackson cũ hơn, có thể dùng interface/class thông thường; cần bảo đảm danh sách subtype vẫn được khai báo tường minh. Cũng cần kiểm tra kiểu con có constructor, setter hoặc custom deserializer nào tạo tác dụng phụ hay không.

Sau deserialize, validate biến thể cụ thể và kiểm tra loại phương thức có được phép trong ngữ cảnh hiện tại hay không. Việc `kind: "card"` hợp lệ về schema không có nghĩa người dùng được phép thanh toán bằng thẻ trong mọi tài khoản hoặc mọi tenant.

## 4. Cấu hình Jackson giới hạn parser

Giới hạn ở tầng parser giúp ngăn một số payload làm tiêu thụ tài nguyên quá mức trước khi bean validation chạy. Với Jackson Core 2.15 trở lên, `StreamReadConstraints` hỗ trợ giới hạn độ sâu lồng nhau, độ dài string và độ dài number. Có thể kết hợp với phát hiện khóa JSON trùng lặp và các tính năng deserialize nghiêm ngặt:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class JsonConfiguration {
    private JsonConfiguration() {}

    public static ObjectMapper createObjectMapper() {
        StreamReadConstraints constraints = StreamReadConstraints.builder()
            .maxNestingDepth(100)
            .maxStringLength(100_000)
            .maxNumberLength(1_000)
            .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(constraints)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        return new ObjectMapper(factory)
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
            .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
    }
}
```

Các giới hạn trong ví dụ là giá trị minh họa, cần điều chỉnh theo hợp đồng và tải thực tế. `maxNestingDepth` chặn cấu trúc object/array lồng quá sâu; `maxStringLength` và `maxNumberLength` giới hạn token riêng lẻ. `STRICT_DUPLICATE_DETECTION` giúp từ chối object có cùng tên khóa lặp lại, tránh các hệ thống khác nhau diễn giải payload khác nhau. `FAIL_ON_TRAILING_TOKENS` ngăn parser chấp nhận một JSON hợp lệ rồi bỏ qua dữ liệu JSON hoặc token còn dư phía sau.

`FAIL_ON_UNKNOWN_PROPERTIES` làm Jackson từ chối trường không có trong DTO. `FAIL_ON_INVALID_SUBTYPE` bảo đảm subtype không nhận diện được không bị chuyển thành một giá trị thiếu hoặc null theo cấu hình khác. `FAIL_ON_NULL_FOR_PRIMITIVES` tránh trường primitive bị gán giá trị mặc định như `0` hoặc `false` khi payload gửi `null`. Với kiểu wrapper và trường bắt buộc, dùng thêm Bean Validation như `@NotNull`, `@NotBlank`, `@Size`, `@Min`, `@Max`.

Các tính năng này giải quyết những lớp vấn đề khác nhau. Parser constraint giới hạn token và cấu trúc trước khi tạo object; Bean Validation kiểm tra dữ liệu sau khi deserialize; kiểm tra nghiệp vụ xác định giá trị có hợp lệ trong trạng thái hệ thống hay không. Không thay thế lớp này bằng lớp khác.

## 5. Giới hạn byte request trước khi Jackson parse

Parser constraint không thay thế giới hạn tổng kích thước request. Một JSON có thể gồm rất nhiều trường hoặc phần tử nhỏ, mỗi token đều dưới giới hạn nhưng tổng body vẫn rất lớn. Hãy đặt giới hạn byte ở reverse proxy/API gateway và ở ứng dụng. Đối với request có `Content-Length`, kiểm tra giá trị này sớm nhưng không dựa hoàn toàn vào nó: request có thể dùng streaming hoặc transfer encoding khiến header không thể hiện kích thước cuối cùng. Bộ đọc body phải đếm byte thực tế và dừng khi vượt giới hạn.

Nếu hệ thống cho phép nén request, giới hạn cả số byte nén và số byte sau giải nén. Nếu chỉ giới hạn dữ liệu nén, payload có tỷ lệ nén bất thường có thể tiêu thụ nhiều bộ nhớ hoặc CPU sau khi giải nén. Đặt timeout đọc body và giới hạn số request đồng thời để giảm nguy cơ slow request hoặc cạn tài nguyên.

Ví dụ cấu hình ở tầng servlet container hoặc gateway tùy framework và phiên bản; không có một thuộc tính Spring Boot duy nhất áp dụng giống nhau cho mọi server và mọi cách đọc request. Hãy kiểm tra đúng container đang dùng, đồng thời có giới hạn tại ingress. Nếu tự đọc `InputStream`, dùng bộ đếm byte giới hạn thay vì đọc toàn bộ body vào `byte[]` rồi mới kiểm tra độ dài.

## 6. Giới hạn collection và kiểm tra DTO sau deserialize

`StreamReadConstraints` giới hạn một số đặc tính của token, nhưng không tự áp đặt mọi giới hạn nghiệp vụ như số dòng trong đơn hàng, số ID trong danh sách hoặc tổng số object con. Dùng Bean Validation để giới hạn collection trong DTO:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;

public record CreateBatchRequest(
    @NotEmpty
    @Size(max = 100)
    List<@Valid BatchItemRequest> items
) {}

public record BatchItemRequest(
    @NotNull UUID resourceId,
    @Min(1) @Max(20) int quantity
) {}
```

Controller phải kích hoạt validation:

```java
@PostMapping("/batches")
public BatchResponse createBatch(@Valid @RequestBody CreateBatchRequest request) {
    return batchService.create(request);
}
```

Lưu ý `@Size(max = 100)` được kiểm tra sau khi Jackson đã tạo list. Nó giúp chặn dữ liệu sai trước khi đi vào nghiệp vụ nhưng không ngăn parser phải tạo một list rất lớn trước đó. Giới hạn tổng byte request vẫn rất quan trọng. Với định dạng hoặc luồng có collection cực lớn, cân nhắc parser streaming và đếm phần tử khi đọc, thay vì deserialize toàn bộ vào bộ nhớ.

Không chỉ giới hạn số phần tử mà còn cần giới hạn độ dài từng chuỗi, số chữ số, phạm vi số, độ sâu nested DTO và số tham chiếu được xử lý. Nếu mỗi phần tử kích hoạt truy vấn database hoặc gọi API ngoài, đặt giới hạn batch thấp phù hợp với chi phí đó và dùng cơ chế xử lý theo lô có kiểm soát.

## 7. Không bật default typing rộng để xử lý dữ liệu đa hình

Jackson có `activateDefaultTyping` và `PolymorphicTypeValidator` cho các hệ thống cũ cần metadata kiểu trên nhiều object. Đây là cấu hình nhạy cảm vì nó có thể mở rộng việc tạo kiểu sang nhiều vị trí trong object graph. Không dùng default typing như cách tiện lợi để deserialize mọi lớp.

Với hệ thống mới, ưu tiên `Id.NAME` và danh sách subtype tường minh như ví dụ ở trên. Nếu bắt buộc phải hỗ trợ định dạng cũ, trước hết giới hạn nó vào một ranh giới dữ liệu riêng, một base type cụ thể và các subtype thực sự cần. `PolymorphicTypeValidator` phải từ chối mặc định và chỉ cho phép các lớp đã đánh giá. Tránh các quy tắc như cho phép mọi lớp trong package chung, mọi lớp có tên bắt đầu bằng tiền tố rộng hoặc mọi lớp có thể gán vào `Object`.

Ví dụ dưới đây chỉ minh họa vị trí của validator trong API Jackson; allowlist cần được xác định bằng các lớp cụ thể của ứng dụng và kiểm thử theo đúng phiên bản Jackson đang dùng:

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.PolymorphicTypeValidator;
import com.fasterxml.jackson.databind.jsontype.impl.BasicPolymorphicTypeValidator;

PolymorphicTypeValidator typeValidator =
    BasicPolymorphicTypeValidator.builder()
        // Chỉ thêm các subtype cụ thể đã được đánh giá; hai lớp này phải final.
        .allowIfSubType(LegacyInvoiceEvent.class)
        .allowIfSubType(LegacyPaymentEvent.class)
        .build();

ObjectMapper legacyMapper = new ObjectMapper();
legacyMapper.activateDefaultTyping(
    typeValidator,
    ObjectMapper.DefaultTyping.NON_FINAL,
    JsonTypeInfo.As.PROPERTY
);
```

Đoạn code này chỉ phù hợp như minh họa cho một luồng legacy đã cô lập. Không sao chép cấu hình vào `ObjectMapper` dùng chung cho mọi API: `DefaultTyping.NON_FINAL` vẫn áp dụng metadata kiểu cho nhiều kiểu không final, và validator phải được xác minh thực tế để không cho phép lớp ngoài danh sách. Nếu có thể thay đổi hợp đồng, hãy loại bỏ default typing và dùng discriminator logic với `@JsonSubTypes`. Không cho phép subtype có thể được điều khiển gián tiếp bởi dữ liệu từ người dùng.

Nếu dùng `PolymorphicTypeValidator`, import các lớp tương ứng từ `com.fasterxml.jackson.databind.jsontype` và `com.fasterxml.jackson.databind.jsontype.impl`. API và quy tắc đánh giá subtype cần được kiểm tra với phiên bản Jackson cụ thể; không suy luận rằng một đoạn cấu hình cũ vẫn an toàn sau khi nâng cấp thư viện hoặc thêm dependency mới vào classpath.

## 8. Tách cấu hình theo ranh giới tin cậy

Không phải mọi dữ liệu JSON đều có cùng mức độ tin cậy hoặc cùng hợp đồng. API công khai, message nội bộ, file import và dữ liệu cấu hình quản trị có thể cần DTO và policy khác nhau. Tổ chức `ObjectMapper` hoặc `ObjectReader` theo mục đích cụ thể nếu cần khác biệt về schema, nhưng không tạo ra một mapper dễ dãi dùng chung cho dữ liệu bên ngoài.

Một số nguyên tắc thực tế:

- API công khai: DTO cố định, từ chối subtype lạ và trường ngoài hợp đồng, giới hạn body chặt, validate mọi trường trước nghiệp vụ.
- Message queue: schema version rõ ràng, allowlist subtype theo event type, giới hạn kích thước message và số lần retry; message sai được cách ly.
- Import file: giới hạn byte, số dòng/record, độ dài từng trường và thời gian xử lý; không cho file tự khai báo class cần khởi tạo.
- Cấu hình nội bộ: chỉ tin cậy khi nguồn, quyền ghi và quy trình triển khai được kiểm soát; vẫn kiểm tra schema vì cấu hình sai có thể làm hỏng dịch vụ.

Không nhận `Object`, `Map<String, Object>` hoặc `JsonNode` tùy ý rồi chuyển tiếp sâu vào domain mà không kiểm tra schema và allowlist. Các kiểu linh hoạt này hữu ích cho một số parser hoặc công cụ, nhưng làm mất nhiều bảo đảm kiểu của DTO và dễ tạo đường dẫn xử lý không được kiểm soát.

## 9. Kiểm thử cấu hình và theo dõi lỗi deserialize

Kiểm thử cần chứng minh payload hợp lệ được chấp nhận và payload bất thường bị từ chối trước khi có tác dụng phụ:

- Gửi từng `kind` hợp lệ; xác nhận Jackson tạo đúng subtype đã khai báo.
- Gửi class name, subtype không khai báo, discriminator bị thiếu hoặc sai; xác nhận request bị từ chối.
- Gửi thuộc tính lạ, trường bắt buộc bị thiếu, `null` cho primitive, sai kiểu và token còn dư sau JSON; xác nhận không có nghiệp vụ nào được thực hiện.
- Gửi JSON có khóa trùng lặp, chuỗi vượt giới hạn, số quá dài và cấu trúc lồng quá sâu; xác nhận parser dừng với lỗi được xử lý.
- Gửi body vượt giới hạn byte, body streaming không có `Content-Length`, body nén có kích thước sau giải nén lớn và collection có quá nhiều phần tử.
- Kiểm tra trường hợp subtype hợp lệ nhưng người gọi không có quyền dùng subtype hoặc tham chiếu tài nguyên đó.
- Kiểm tra lỗi deserialize không trả stack trace, classpath, tên lớp nội bộ hoặc payload chứa bí mật ra response và log.

Nên có integration test qua đúng HTTP server và cấu hình Jackson production. Unit test cho `ObjectMapper` riêng lẻ không chứng minh ingress đã giới hạn body hoặc framework thực sự dùng mapper đó. Khi nâng Jackson hoặc thêm dependency, chạy lại bộ test subtype và giới hạn input vì classpath và hành vi parser có thể thay đổi.

Log nên ghi mã request/message, endpoint hoặc consumer, loại lỗi, đường dẫn JSON và quy tắc validation khi phù hợp. Không ghi toàn bộ body, mật khẩu, token, thông tin cá nhân hoặc giá trị nhạy cảm chỉ để chẩn đoán. Theo dõi tỷ lệ lỗi parse, subtype không hỗ trợ, request vượt giới hạn và thời gian deserialize; cảnh báo khi có đột biến có thể chỉ ra producer sai hợp đồng hoặc hoạt động tấn công.

## Checklist trước khi đưa Jackson vào production

- [ ] API dùng DTO cụ thể và không bật polymorphic default typing toàn cục.
- [ ] Nếu cần đa hình, dùng discriminator logic `Id.NAME` và danh sách subtype được khai báo tường minh.
- [ ] Không dùng class name từ payload (`Id.CLASS`, `Id.MINIMAL_CLASS`) cho dữ liệu không tin cậy.
- [ ] Unknown subtype, unknown property và trailing token bị xử lý theo chính sách rõ ràng.
- [ ] Có giới hạn byte body ở gateway và ứng dụng, kể cả request streaming hoặc sau giải nén.
- [ ] Có parser constraints cho độ sâu, độ dài string và number phù hợp phiên bản Jackson.
- [ ] Có giới hạn số phần tử, độ dài trường và miền giá trị trong DTO; batch lớn được xử lý streaming hoặc theo lô.
- [ ] Bean Validation được kích hoạt trước khi gọi nghiệp vụ; quyền và quan hệ được kiểm tra riêng.
- [ ] Mapper cho legacy typing được cô lập, validator từ chối mặc định và chỉ cho phép subtype đã kiểm thử.
- [ ] Log lỗi deserialize không làm lộ payload, bí mật hoặc chi tiết nội bộ.

Allowlist type giúp Jackson chỉ khởi tạo những biến thể mà hợp đồng cho phép; giới hạn input giúp parser và ứng dụng xử lý dữ liệu trong ngân sách tài nguyên dự kiến. Khi kết hợp DTO cụ thể, parser constraints, giới hạn byte và kiểm tra nghiệp vụ, quá trình deserialize trở thành một ranh giới có thể kiểm soát thay vì một điểm vào tự do cho object bất kỳ.
