# Phát hiện trạng thái không hợp lệ trước khi bắt đầu thực thi

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao cần phát hiện dữ liệu và trạng thái không hợp lệ trước khi chạy logic nghiệp vụ hoặc tạo side effect.
- Phân biệt parsing, schema validation, domain validation và kiểm tra điều kiện tại thời điểm thực thi.
- Thiết kế pipeline kiểm tra dữ liệu tại boundary tiếp nhận.
- Dùng kiểu dữ liệu, smart constructor, enum và algebraic data type để giới hạn trạng thái có thể biểu diễn.
- Kết hợp kiểm tra tĩnh, validation runtime và constraint ở database.
- Chọn cách fail-fast hoặc thu thập nhiều lỗi tùy ngữ cảnh.
- Xây dựng thông báo lỗi có cấu trúc để người gọi có thể sửa dữ liệu.
- Bảo vệ invariant trước race condition và cập nhật đồng thời.
- Kiểm thử dữ liệu biên, schema, state transition và các đường đi lỗi.
- Xác định thời điểm validation phải chạy lại vì trạng thái bên ngoài có thể đã thay đổi.

## 1. Vì sao phải phát hiện trạng thái không hợp lệ sớm?

Một hệ thống nhận dữ liệu từ nhiều nguồn: HTTP request, message broker, file, database, biến môi trường, cấu hình triển khai hoặc một thành phần khác trong cùng ứng dụng. Dữ liệu đầu vào có thể thiếu trường, sai kiểu, sai định dạng hoặc vi phạm quy tắc nghiệp vụ.

Ví dụ một yêu cầu chuyển tiền có thể chứa:

~~~json
{
  "fromAccount": "A-100",
  "toAccount": "A-100",
  "amount": -50,
  "currency": "XYZ"
}
~~~

JSON có cú pháp hợp lệ, nhưng yêu cầu không hợp lệ về nghiệp vụ:

- Tài khoản nguồn và đích giống nhau.
- Số tiền âm.
- Mã tiền tệ không được hỗ trợ.

Nếu ứng dụng chỉ phát hiện lỗi sau khi đã ghi ledger, gửi lệnh sang payment service hoặc phát event, việc phục hồi sẽ phức tạp. Một số side effect không thể rollback cùng transaction database.

Do đó, hệ thống nên kiểm tra dữ liệu ở ranh giới tiếp nhận và trước khi thực hiện công việc có tác dụng phụ.

~~~text
Untrusted input
      |
      v
Parse / decode
      |
      v
Structural schema validation
      |
      v
Domain value validation
      |
      v
Business invariant checks
      |
      v
Authorized command
      |
      v
Execute transaction / side effects
~~~

Mỗi bước kiểm tra một loại điều kiện. Không nên gom mọi thứ thành một hàm validate khổng lồ không phân biệt cú pháp, cấu trúc, miền giá trị và trạng thái hiện tại.

### 1.1. Chi phí của việc phát hiện muộn

Phát hiện lỗi càng muộn, phạm vi ảnh hưởng càng rộng:

- Dữ liệu sai có thể được lưu và lan sang nhiều bảng.
- Message không hợp lệ có thể làm consumer lỗi lặp lại.
- Một job có thể tiêu tốn tài nguyên trước khi thất bại.
- Side effect bên ngoài có thể đã xảy ra.
- Log và trace khó xác định nguồn gốc.
- Việc sửa dữ liệu lịch sử có thể cần migration hoặc reconciliation.

Phát hiện sớm giúp giảm chi phí xử lý lỗi và làm rõ thành phần nào chịu trách nhiệm bảo vệ hợp đồng dữ liệu.

### 1.2. "Trước khi thực thi" không có nghĩa chỉ kiểm tra một lần

Một request có thể hợp lệ về cấu trúc và giá trị, nhưng điều kiện nghiệp vụ thay đổi trước khi commit.

Ví dụ tồn kho đang còn một sản phẩm khi người dùng gửi request. Trong lúc request được xử lý, một giao dịch khác có thể đặt sản phẩm cuối cùng. Kiểm tra tồn kho ở đầu request không đủ để bảo đảm có thể trừ kho an toàn.

Vì vậy:

- Kiểm tra cú pháp và schema sớm tại boundary.
- Kiểm tra domain invariant khi tạo đối tượng.
- Kiểm tra lại điều kiện phụ thuộc trạng thái hiện tại bên trong transaction có concurrency control phù hợp.

Validation sớm ngăn dữ liệu sai đi sâu vào hệ thống; transaction và constraint bảo vệ các điều kiện có thể thay đổi đồng thời.

## 2. Phân biệt parsing, schema validation và domain validation

Các bước này thường bị gọi chung là validation nhưng có mục đích khác nhau.

| Bước | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Parsing / decoding | Dữ liệu có thể được đọc thành cấu trúc không? | JSON thiếu dấu ngoặc, số không parse được |
| Schema validation | Cấu trúc và kiểu trường có đúng hợp đồng không? | Thiếu orderId, amount là chuỗi khi cần số |
| Domain validation | Giá trị có ý nghĩa trong miền nghiệp vụ không? | Email sai quy tắc, số tiền âm |
| State / business validation | Thao tác có hợp lệ với trạng thái hiện tại không? | Đơn hàng đã hủy nhưng vẫn yêu cầu thanh toán |
| Authorization | Chủ thể có quyền thực hiện thao tác không? | Người dùng truy cập đơn hàng của người khác |

Authorization là một kiểm tra riêng về quyền. Một dữ liệu hợp lệ không có nghĩa người gửi được phép sử dụng nó.

### 2.1. Parsing

Parsing chuyển biểu diễn bên ngoài thành cấu trúc mà chương trình hiểu.

Ví dụ:

~~~java
Object value = jsonParser.parse(requestBody);
~~~

Parser có thể phát hiện JSON sai cú pháp. Nhưng JSON parse thành công chưa có nghĩa dữ liệu đúng schema.

Một giá trị như object có amount bằng -50 hoàn toàn có thể là JSON hợp lệ.

### 2.2. Schema validation

Schema mô tả cấu trúc:

- Trường nào bắt buộc?
- Trường nào tùy chọn?
- Kiểu của mỗi trường là gì?
- Có trường nào chỉ nhận một tập giá trị không?
- Có giới hạn min/max hoặc pattern không?
- Có cho phép trường chưa biết không?

Schema validation phù hợp để từ chối payload sai hợp đồng trước khi chuyển nó thành domain command.

### 2.3. Domain validation

Domain validation kiểm tra ý nghĩa của giá trị sau khi đã parse.

Ví dụ:

- Số tiền phải lớn hơn 0.
- Ngày kết thúc không được trước ngày bắt đầu.
- Email phải được chuẩn hóa theo chính sách của ứng dụng.
- Mã tiền tệ phải thuộc tập được hỗ trợ.
- Hai tài khoản trong lệnh chuyển tiền phải khác nhau.

Một số quy tắc có thể biểu diễn trong schema, nhưng quy tắc phụ thuộc nhiều trường hoặc kiến thức miền thường phù hợp hơn ở domain layer.

### 2.4. State-dependent validation

Có quy tắc chỉ có thể kiểm tra khi biết trạng thái hiện tại:

- Đơn hàng có đang ở trạng thái cho phép thanh toán không?
- Người dùng còn quota không?
- Phiên bản tài liệu có trùng với version client đã đọc không?
- Kho còn đủ hàng tại thời điểm ghi không?

Các kiểm tra này phải gắn với thao tác đọc/ghi và concurrency control thích hợp. Nếu kiểm tra ở ngoài transaction rồi mới cập nhật, kết quả có thể lỗi thời.

## 3. Kiểu dữ liệu giúp giới hạn trạng thái có thể biểu diễn

Một kiểu dữ liệu không chỉ là cách lưu bit hoặc chuỗi. Nó còn có thể thể hiện tập giá trị hợp lệ mà một phần chương trình chấp nhận.

Ví dụ:

~~~java
String status;
~~~

status có thể chứa bất kỳ chuỗi nào: "PENDING", "DONE", "banana", chuỗi rỗng hoặc null.

Dùng enum:

~~~java
enum OrderStatus {
    DRAFT,
    PENDING,
    CONFIRMED,
    CANCELLED
}
~~~

Giờ đây, code Java chỉ có thể gán một trong các giá trị enum đã định nghĩa, trừ trường hợp null hoặc dữ liệu bên ngoài chưa được parse thành enum.

Kiểu hẹp hơn giúp compiler phát hiện một số lỗi và làm rõ hợp đồng.

### 3.1. Primitive obsession

Nếu mọi khái niệm đều dùng String, int hoặc long, code có thể truyền nhầm giá trị:

~~~java
void transfer(String fromAccount, String toAccount, long amount) {
    // ...
}
~~~

Cả hai tài khoản đều là String. Người gọi có thể truyền nhầm thứ tự mà compiler không phát hiện.

Có thể tạo kiểu miền:

~~~java
record AccountId(String value) {}
record Money(long minorUnits, Currency currency) {}

void transfer(AccountId from, AccountId to, Money amount) {
    // ...
}
~~~

Kiểu riêng giúp phân biệt định danh tài khoản với chuỗi tùy ý, và số tiền với một số nguyên không có đơn vị.

Tuy nhiên, record mặc định chưa tự bảo đảm giá trị hợp lệ. Cần constructor hoặc factory kiểm tra invariant.

### 3.2. Smart constructor

Smart constructor là cách tạo giá trị qua một hàm hoặc constructor kiểm tra điều kiện trước khi trả về object.

~~~java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than zero"
            );
        }
    }
}
~~~

Sau khi object được tạo thành công, các phần code tin cậy có thể giả định value lớn hơn 0, miễn là không có đường tạo object khác bỏ qua kiểm tra.

Với dữ liệu bên ngoài, nên chuyển lỗi constructor thành lỗi validation có cấu trúc ở boundary thay vì để exception nội bộ trở thành HTTP 500 không rõ nghĩa.

### 3.3. Phân biệt parse và tạo domain value

Một factory có thể diễn đạt rõ việc chuyển chuỗi không tin cậy thành kiểu miền:

~~~java
public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }

        value = value.trim();

        if (!value.contains("@")) {
            throw new IllegalArgumentException("Email is invalid");
        }
    }
}
~~~

Đây chỉ là ví dụ kiểm tra đơn giản; kiểm tra email thực tế cần chính sách và thư viện phù hợp, không thể dựa riêng vào việc chuỗi có ký tự @.

Điểm chính là constructor bảo vệ invariant của EmailAddress. Mọi nơi tạo giá trị phải đi qua cùng quy tắc.

## 4. Dùng kiểu để loại bỏ trạng thái bất khả thi

Một mô hình yếu có thể biểu diễn nhiều tổ hợp không hợp lệ.

Ví dụ:

~~~java
class Payment {
    boolean pending;
    boolean approved;
    boolean rejected;
    boolean refunded;
    String authorizationId;
    String rejectionReason;
}
~~~

Có thể xuất hiện:

- pending và approved cùng true.
- rejected và refunded cùng true.
- approved nhưng thiếu authorizationId.
- pending nhưng lại có rejectionReason.

Các trường độc lập cho phép tổ hợp không hợp lệ tồn tại.

### 4.1. Dùng enum cho trạng thái loại trừ nhau

~~~java
enum PaymentStatus {
    PENDING,
    APPROVED,
    REJECTED,
    REFUNDED
}
~~~

Enum loại bỏ việc hai trạng thái cùng true. Nhưng nó chưa thể bảo đảm các trường phụ thuộc trạng thái.

### 4.2. Dùng sealed hierarchy cho các biến thể có dữ liệu khác nhau

Với Java hỗ trợ sealed classes và records:

~~~java
sealed interface PaymentState
    permits Pending, Approved, Rejected, Refunded {}

record Pending(Instant createdAt) implements PaymentState {}

record Approved(String authorizationId)
    implements PaymentState {}

record Rejected(String reason) implements PaymentState {}

record Refunded(String refundId, Money amount) implements PaymentState {}
~~~

Mỗi biến thể mang đúng dữ liệu cần có. Approved không thể tồn tại mà thiếu authorizationId nếu constructor được thiết kế để từ chối giá trị đó.

Đây là cách áp dụng sum type: một giá trị là một trong nhiều biến thể được xác định.

### 4.3. Product type và sum type

- Product type kết hợp nhiều giá trị cùng tồn tại, ví dụ Address gồm street, city và postalCode.
- Sum type biểu diễn một trong nhiều lựa chọn, ví dụ PaymentState là Pending hoặc Approved hoặc Rejected.

Ngôn ngữ khác nhau cung cấp record, struct, sealed class, tagged union, enum hoặc discriminated union để biểu diễn các khái niệm này.

Khi miền giá trị được thể hiện rõ trong kiểu, code phía sau ít cần kiểm tra Boolean rời rạc và ít tạo ra trạng thái mâu thuẫn.

### 4.4. Typestate

Typestate là kỹ thuật dùng kiểu khác nhau để biểu diễn các giai đoạn hợp lệ của một đối tượng hoặc quy trình.

Ví dụ:

~~~java
record DraftOrder(List<OrderLine> lines) {}

record ValidatedOrder(List<OrderLine> lines) {}

record ConfirmedOrder(String orderId, List<OrderLine> lines) {}
~~~

Một hàm có thể yêu cầu ValidatedOrder thay vì nhận DraftOrder tùy ý:

~~~java
ConfirmedOrder confirm(ValidatedOrder order) {
    // ...
}
~~~

Điều này khiến bước validation trở thành điều kiện trước khi gọi confirm. Typestate hữu ích khi quy trình có các giai đoạn rõ ràng và không nên bỏ qua.

Đổi lại, nhiều trạng thái kiểu có thể làm API phức tạp. Chỉ dùng khi ranh giới trạng thái có giá trị rõ ràng cho tính đúng đắn.

## 5. Static checking và runtime validation

Kiểm tra tĩnh và kiểm tra lúc chạy bổ sung cho nhau.

| Cơ chế | Thời điểm | Phát hiện tốt |
|---|---|---|
| Static type checker | Biên dịch hoặc phân tích mã | Sai kiểu, thiếu member, nhiều trường hợp không được xử lý tùy ngôn ngữ |
| Compiler constraints | Biên dịch | Vi phạm quy tắc ngôn ngữ hoặc annotation/compiler check |
| Schema validation | Boundary runtime hoặc build | Sai cấu trúc, kiểu và giới hạn khai báo |
| Domain constructor | Khi tạo domain value | Vi phạm invariant của giá trị |
| Business validation | Khi xử lý command | Quy tắc phụ thuộc ngữ cảnh và trạng thái |
| Database constraint | Khi ghi dữ liệu | Vi phạm integrity tại nơi lưu trữ |

### 5.1. Kiểm tra tĩnh không thể biết mọi dữ liệu runtime

Compiler có thể biết biến có kiểu EmailAddress, nhưng dữ liệu HTTP đến từ bên ngoài chỉ là byte hoặc chuỗi cho đến khi được parse và validate.

Không nên ép kiểu dữ liệu không tin cậy:

~~~java
EmailAddress email = (EmailAddress) request.get("email");
~~~

Việc cast chỉ kiểm tra kiểu runtime của object, không xác minh nội dung chuỗi là email hợp lệ.

Hãy parse, validate rồi mới tạo domain type.

### 5.2. Runtime validation không thay thế type system

Nếu mọi method đều nhận Map hoặc String rồi tự kiểm tra, lỗi có thể lặp lại ở nhiều nơi.

Sau khi dữ liệu được validate tại boundary, hãy chuyển nó thành kiểu miền rõ ràng để phần code bên trong làm việc với hợp đồng đã được bảo vệ.

### 5.3. Static type có thể biểu diễn nhiều invariant hơn

Một số ngôn ngữ hoặc hệ thống type hỗ trợ:

- Non-null type.
- Union hoặc sum type.
- Generic constraints.
- Refinement type.
- Dependent type.
- Compile-time schema generation.

Những cơ chế này có thể đưa thêm quy tắc vào quá trình biên dịch. Tuy nhiên, chúng vẫn không tự xác minh mọi điều kiện phụ thuộc dữ liệu bên ngoài hoặc trạng thái thay đổi đồng thời.

## 6. Schema validation ở boundary

Schema giúp kiểm tra cấu trúc trước khi chuyển payload thành domain object.

Ví dụ JSON Schema:

~~~json
{
  "type": "object",
  "required": ["fromAccount", "toAccount", "amount", "currency"],
  "properties": {
    "fromAccount": {
      "type": "string",
      "minLength": 1
    },
    "toAccount": {
      "type": "string",
      "minLength": 1
    },
    "amount": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["USD", "EUR", "VND"]
    }
  },
  "additionalProperties": false
}
~~~

Schema này có thể phát hiện:

- Thiếu trường bắt buộc.
- amount không phải number.
- amount không lớn hơn 0.
- currency nằm ngoài tập cho phép.
- Có trường không được nhận diện nếu additionalProperties là false.

Schema không tự xác minh fromAccount khác toAccount trong mọi dialect/cấu hình, cũng không kiểm tra tài khoản có tồn tại hoặc có đủ số dư. Những điều kiện đó thuộc domain/business validation.

### 6.1. Schema không phải logic thực thi

JSON Schema mô tả cấu trúc và các assertion có thể kiểm tra. Validator là thành phần đọc schema và kiểm tra instance.

~~~text
JSON payload + JSON Schema
          |
          v
      Validator
          |
      +---+---+
      |       |
    Valid   Invalid
      |       |
      v       v
 Domain     Validation errors
 command
~~~

Nếu không có validator được gọi, schema chỉ là tài liệu. Tương tự annotation Java, metadata khai báo cần một consumer thực hiện quy tắc.

### 6.2. Đóng hay mở schema?

Một schema có thể:

- Từ chối trường chưa biết.
- Cho phép trường mở rộng.
- Bỏ qua trường không nhận diện.
- Lưu trường mở rộng vào map riêng.

Schema đóng giúp phát hiện lỗi chính tả và hạn chế payload ngoài hợp đồng. Schema mở hữu ích khi cần extension hoặc consumer phải chịu được field mới.

Chọn chính sách theo ranh giới hệ thống. Với command nhạy cảm, từ chối field lạ có thể an toàn hơn. Với event consumer cần forward compatibility, bỏ qua field chưa biết có thể phù hợp nếu contract quy định rõ.

### 6.3. Validation format và semantics

Một schema có thể mô tả format như date-time, email hoặc URI. Cách validator thực thi format phụ thuộc dialect và cấu hình; trong một số trường hợp format chỉ là annotation hoặc cần bật assertion riêng.

Không nên cho rằng khai báo format trong schema luôn bảo đảm mọi validator kiểm tra giống nhau. Cần kiểm thử bằng validator và phiên bản thực tế.

## 7. Bean Validation trong Java

Jakarta Bean Validation cung cấp annotation để mô tả constraint trên field, property, parameter hoặc type.

Ví dụ:

~~~java
public record CreateAccountRequest(
    @NotBlank String accountName,
    @NotNull @Positive BigDecimal initialBalance,
    @NotBlank String currency
) {}
~~~

Các constraint thường gặp:

- @NotNull: giá trị không null.
- @NotBlank: chuỗi không null và có ít nhất một ký tự không phải whitespace.
- @NotEmpty: chuỗi, collection hoặc array không rỗng.
- @Positive: số lớn hơn 0.
- @PositiveOrZero: số không âm.
- @Size: giới hạn kích thước.
- @Min và @Max: giới hạn số nguyên.
- @Pattern: khớp biểu thức chính quy.
- @Email: kiểm tra định dạng email theo provider.

Annotation mô tả constraint; một Validator hoặc framework integration cần thực thi chúng.

### 7.1. Kích hoạt validation ở Spring MVC

Ví dụ:

~~~java
@PostMapping("/accounts")
public ResponseEntity<?> create(
        @Valid @RequestBody CreateAccountRequest request) {
    // Xử lý sau khi request validation thành công
    return ResponseEntity.ok().build();
}
~~~

Trong cấu hình Spring MVC phù hợp, @Valid kích hoạt validation cho request body. Khi lỗi, framework có thể trả lỗi binding/validation trước khi gọi logic controller theo luồng thông thường.

Chi tiết exception và method validation phụ thuộc phiên bản Spring, loại argument và cấu hình. Cần chuẩn hóa error response để API có contract ổn định.

### 7.2. Cascade validation

Nếu object chứa object con, có thể dùng @Valid để yêu cầu validator đi sâu:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}

public record OrderLineRequest(
    @NotBlank String productId,
    @Positive int quantity
) {}
~~~

Nếu thiếu cascade validation, constraint ở object con có thể không được kiểm tra khi validate object cha.

### 7.3. Cross-field validation

Một số quy tắc liên quan nhiều trường:

- startDate phải trước endDate.
- fromAccount khác toAccount.
- Một trong phone hoặc email phải được cung cấp.
- Nếu paymentMethod là CARD thì cardToken bắt buộc.

Có thể dùng class-level constraint, custom validator hoặc domain constructor để kiểm tra.

Không nên cố nhồi quy tắc phức tạp vào một biểu thức regex hoặc annotation khó đọc. Quy tắc nghiệp vụ nên có tên, thông báo và test riêng.

## 8. Domain validation và business validation

Domain validation bảo vệ giá trị và đối tượng khỏi trạng thái vô nghĩa.

Ví dụ Money:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("Money is incomplete");
        }
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }
}
~~~

Business validation kiểm tra một command trong ngữ cảnh nghiệp vụ:

~~~java
public TransferResult transfer(
        Account source,
        Account target,
        Money amount) {

    if (source.id().equals(target.id())) {
        throw new InvalidTransferException("Accounts must differ");
    }

    if (!source.currency().equals(amount.currency())) {
        throw new InvalidTransferException("Currency mismatch");
    }

    if (source.balance().compareTo(amount.amount()) < 0) {
        throw new InsufficientFundsException();
    }

    // Thực hiện thay đổi trong transaction phù hợp
    return TransferResult.accepted();
}
~~~

Ví dụ này chưa đủ concurrency control cho production. Kiểm tra số dư rồi ghi cần được bảo vệ bằng transaction, atomic update hoặc locking/version phù hợp.

### 8.1. Domain invariant nên được đặt gần dữ liệu

Nếu Money không bao giờ được âm trong miền, hãy bảo vệ quy tắc đó trong Money thay vì lặp lại ở mọi service.

Nếu OrderLine quantity luôn lớn hơn 0, constructor hoặc factory của OrderLine nên bảo vệ invariant.

Những quy tắc này nên áp dụng cho mọi đường tạo domain object, không chỉ một controller.

### 8.2. Business rule có thể phụ thuộc thời gian hoặc dữ liệu ngoài

Ví dụ coupon hết hạn, quota đã dùng hết hoặc account bị khóa là các điều kiện thay đổi theo thời gian.

Không nên mã hóa những điều kiện động thành kiểu bất biến nếu chúng cần được kiểm tra lại khi thực thi command. Hãy phân biệt:

- Giá trị có thể chứng minh hợp lệ ngay khi tạo object.
- Điều kiện phải kiểm tra với trạng thái mới nhất.
- Điều kiện cần xác minh từ dịch vụ ngoài.

## 9. Fail-fast hay thu thập nhiều lỗi?

Không phải mọi trường hợp đều nên dừng ở lỗi đầu tiên.

### 9.1. Fail-fast

Fail-fast dừng ngay khi phát hiện lỗi khiến không thể tiếp tục an toàn.

Phù hợp khi:

- JSON không parse được.
- Cấu hình bắt buộc bị thiếu.
- Dependency không tồn tại.
- Kiểu dữ liệu không thể chuyển đổi.
- Một invariant cốt lõi bị vi phạm và các bước sau không còn ý nghĩa.

Ví dụ, nếu request body không thể parse thành cấu trúc, không cần tiếp tục kiểm tra field nghiệp vụ.

### 9.2. Thu thập nhiều lỗi

Với biểu mẫu, người dùng thường muốn biết tất cả trường sai trong một lần gửi:

~~~json
{
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Email không đúng định dạng"
    },
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Số lượng phải lớn hơn 0"
    }
  ]
}
~~~

Thu thập nhiều lỗi giúp giảm vòng lặp sửa dữ liệu. Nhưng không nên chạy mọi validator nếu một lỗi trước đó làm các phép kiểm tra sau mất ý nghĩa hoặc gây nguy hiểm.

### 9.3. Validation result có cấu trúc

Thay vì chỉ trả Boolean, có thể biểu diễn:

- Thành công với giá trị đã được chuẩn hóa.
- Thất bại với danh sách lỗi có field path, code và message.
- Lỗi hệ thống không phải lỗi validation.

Ví dụ mô hình khái niệm:

~~~text
ValidationResult<T>
    |
    +--> Valid(value)
    |
    +--> Invalid(errors[])
~~~

Điều này giúp caller phân biệt lỗi đầu vào có thể sửa với lỗi hạ tầng hoặc lỗi lập trình.

### 9.4. Không để exception trở thành API contract ngẫu nhiên

Exception nội bộ có thể chứa stack trace, tên bảng, SQL hoặc thông tin nhạy cảm. Không nên trả nguyên exception cho client.

Hãy chuyển thành error code ổn định và message phù hợp. Log nội bộ có thể giữ correlation ID và nguyên nhân kỹ thuật theo chính sách bảo mật.

## 10. Chuẩn hóa dữ liệu trước khi tạo domain object

Một số dữ liệu cần canonicalization để nhiều biểu diễn tương đương được xử lý nhất quán.

Ví dụ:

- Xóa khoảng trắng ở hai đầu email hoặc mã định danh nếu chính sách cho phép.
- Chuẩn hóa mã quốc gia hoặc currency về chữ hoa.
- Chuẩn hóa Unicode khi so sánh chuỗi theo chính sách.
- Chuyển timestamp về Instant hoặc timezone chuẩn.
- Chuẩn hóa số thập phân và rounding mode.

~~~text
Raw value
   |
   v
Parse
   |
   v
Canonicalize
   |
   v
Validate canonical form
   |
   v
Create domain value
~~~

Thứ tự cụ thể phụ thuộc loại dữ liệu. Không nên tự động sửa dữ liệu theo cách làm thay đổi ý nghĩa, ví dụ tự xóa ký tự hoặc đổi chữ hoa/thường khi giá trị có phân biệt.

Canonicalization cần được định nghĩa như một phần của contract, không nên là thao tác ngầm không có test.

## 11. Database constraint là lớp bảo vệ cuối cho dữ liệu lưu trữ

Validation trong ứng dụng cải thiện thông báo lỗi và phát hiện vấn đề sớm. Nhưng nhiều writer có thể ghi vào cùng database:

- Web API.
- Background worker.
- Batch import.
- Admin tool.
- Service khác.
- Script vận hành.

Nếu chỉ kiểm tra ở một controller, các đường ghi khác có thể bỏ qua quy tắc.

Database constraint giúp bảo vệ integrity tại nơi lưu trữ.

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    sku VARCHAR(64) NOT NULL UNIQUE
);
~~~

Các constraint bảo vệ:

- product_id duy nhất.
- quantity không null và không âm.
- sku không null và duy nhất.

### 11.1. Constraint và validation ứng dụng có vai trò khác nhau

| Lớp | Vai trò |
|---|---|
| API schema | Từ chối payload sai contract |
| Domain type | Bảo vệ invariant của giá trị |
| Business service | Kiểm tra quy tắc theo ngữ cảnh |
| Database constraint | Bảo vệ dữ liệu trước mọi writer |
| Concurrency control | Ngăn các transaction cùng làm hỏng invariant |

Không nên bỏ constraint database chỉ vì ứng dụng đã validate. Hai lớp bổ sung cho nhau.

### 11.2. Check-then-act race condition

Mẫu sau có thể sai khi có concurrency:

~~~text
1. SELECT quantity
2. Nếu quantity > 0 thì tiếp tục
3. UPDATE quantity = quantity - 1
~~~

Hai transaction có thể cùng đọc quantity = 1, cùng cho rằng còn hàng và cùng giảm.

Có thể dùng atomic conditional update:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0;
~~~

Kiểm tra số hàng bị cập nhật. Nếu là 0, không còn hàng hoặc không có bản ghi phù hợp.

Với invariant phức tạp hơn, cần transaction isolation, row lock, version check hoặc cơ chế khác. Validation ở đầu request không thay thế concurrency control.

### 11.3. Constraint liên nhiều hàng

CHECK constraint thông thường phù hợp với điều kiện trên một hàng. Một invariant như tổng reservation của nhiều hàng không vượt quota có thể cần:

- Bảng quota với atomic conditional update.
- Unique/exclusion constraint nếu database hỗ trợ và mô hình phù hợp.
- Trigger hoặc stored procedure.
- Serializable transaction.
- Lock trên hàng đại diện cho invariant.

Chọn cách bảo vệ ở database theo engine cụ thể và kiểm thử bằng transaction đồng thời.

## 12. Validation trong pipeline khai báo

Một pipeline có thể mô tả các bước kiểm tra như một chuỗi transform:

~~~text
Request bytes
    |
    v
Decoder
    |
    v
Schema validator
    |
    v
Normalizer
    |
    v
Domain parser / smart constructor
    |
    v
Business validator
    |
    v
Authorization check
    |
    v
Transaction with concurrency control
    |
    v
Commit
    |
    v
Publish side effect
~~~

Mỗi bước có input/output rõ ràng. Bước sau chỉ nhận dữ liệu đã đạt hợp đồng của bước trước.

Cách tổ chức này có thể triển khai bằng:

- Middleware hoặc request pipeline.
- Functional composition.
- Bean Validation và service layer.
- Type constructor.
- DSL hoặc rule engine.
- Constraint solver.
- Database constraint.

Tính khai báo thể hiện ở việc mô tả các điều kiện hợp lệ và để validator/engine thực hiện kiểm tra theo hợp đồng.

### 12.1. Không để validation làm side effect

Một validator nên trả kết quả hoặc diagnostic. Nó không nên tự gửi email, tạo order, trừ tiền hoặc thay đổi trạng thái bên ngoài.

Nếu validation cần truy vấn database, cần xác định nó chỉ là pre-check hay là phần bảo vệ invariant trong transaction. Một pre-check ngoài transaction có thể lỗi thời.

### 12.2. Tách validation thuần và validation phụ thuộc hạ tầng

Validation thuần:

- Chuỗi có rỗng không?
- Amount có dương không?
- Start date có trước end date không?
- Hai ID có giống nhau không?

Validation phụ thuộc hạ tầng:

- Account có tồn tại không?
- Coupon còn lượt sử dụng không?
- User có quyền trên resource không?
- Inventory hiện tại còn đủ không?

Có thể kiểm tra thuần sớm và kiểm tra phụ thuộc trạng thái trong transaction hoặc qua service phù hợp.

## 13. Trạng thái không hợp lệ trong cấu hình và desired state

Cấu hình cũng là dữ liệu đầu vào và cần được kiểm tra trước khi engine áp dụng.

Ví dụ:

~~~yaml
worker:
  replicas: -3
  concurrency: 0
  retryLimit: -1
~~~

Các giá trị có thể đúng cú pháp YAML nhưng không hợp lệ theo schema:

- replicas phải lớn hơn hoặc bằng 0 hoặc 1 tùy semantics.
- concurrency phải dương.
- retryLimit không được âm.

Một cấu hình desired-state còn có thể có invariant liên trường:

- Nếu TLS bật thì certificate reference phải có.
- Nếu storage mode là persistent thì storage class phải được chỉ định.
- Nếu replicas lớn hơn 1 thì workload phải hỗ trợ shared state hoặc partitioning phù hợp.

Engine nên validate cấu hình trước khi tạo hoặc cập nhật tài nguyên. Với hệ thống reconcile liên tục, validation cũng cần áp dụng cho mọi phiên bản desired state mới.

### 13.1. Admission validation và runtime reconciliation

Trong nền tảng điều phối, một cấu hình có thể đi qua:

1. Parse manifest.
2. Validate schema.
3. Validate policy và quan hệ tài nguyên.
4. Lưu desired state.
5. Controller đọc trạng thái mong muốn.
6. Controller reconcile với trạng thái thực tế.

Một manifest hợp lệ về cấu trúc chưa chắc có thể thực thi thành công: resource quota, quyền truy cập hoặc dependency runtime có thể không sẵn sàng.

Phân biệt lỗi validation với lỗi reconciliation giúp chẩn đoán đúng giai đoạn.

## 14. Message và event schema validation

Message từ broker cũng là dữ liệu không tin cậy đối với consumer. Producer có thể dùng version schema khác, bị lỗi hoặc gửi duplicate.

Consumer nên kiểm tra:

- Event type có được hỗ trợ không?
- Schema version có thể đọc không?
- Field bắt buộc có đủ không?
- ID và timestamp có hợp lệ không?
- Payload có tương ứng với event type không?
- Message có vượt giới hạn kích thước không?

Nếu message không hợp lệ:

- Ghi nhận lỗi có cấu trúc.
- Không chạy business side effect.
- Áp dụng retry chỉ với lỗi tạm thời.
- Chuyển poison message sang dead-letter queue theo chính sách.
- Giữ correlation/event ID để điều tra.

Không retry vô hạn một message sai schema vì mỗi lần retry đều thất bại giống nhau và có thể chặn partition hoặc queue.

## 15. Validation và authorization không thay thế nhau

Một request có thể hoàn toàn hợp lệ về schema và domain nhưng vẫn không được phép thực hiện.

Ví dụ:

- orderId tồn tại.
- trạng thái order là PENDING.
- command CancelOrder có cấu trúc hợp lệ.
- người gửi không sở hữu order và không có quyền quản trị.

Authorization phải kiểm tra danh tính và quyền truy cập trong ngữ cảnh phù hợp. Không nên dùng validation message để tiết lộ tài nguyên mà người gọi không có quyền biết.

Với quyền phụ thuộc trạng thái resource, cần cân nhắc race condition giữa lúc kiểm tra quyền và lúc thực hiện thay đổi.

## 16. Kiểm thử khả năng phát hiện trạng thái không hợp lệ

Một bộ test tốt cần kiểm tra cả dữ liệu hợp lệ, dữ liệu biên và đường đi gây lỗi.

### 16.1. Boundary test

Tạo payload:

- Thiếu trường bắt buộc.
- Trường null.
- Chuỗi rỗng hoặc chỉ có whitespace.
- Sai kiểu.
- Số âm, số 0 và giá trị cực đại.
- Enum không nhận diện.
- Field không được phép.
- Payload quá lớn hoặc lồng nhau quá sâu.

Xác minh parser, schema validator và error response hoạt động đúng.

### 16.2. Domain type test

Với smart constructor:

- Giá trị hợp lệ tạo object.
- Giá trị biên được xử lý đúng.
- Giá trị không hợp lệ không thể tạo object.
- Canonicalization cho kết quả xác định.
- Equality và serialization giữ đúng semantics.

### 16.3. Property-based testing

Property-based testing sinh nhiều input để kiểm tra một thuộc tính tổng quát.

Ví dụ với PositiveQuantity:

- Mọi giá trị được chấp nhận đều lớn hơn 0.
- Mọi giá trị không lớn hơn 0 đều bị từ chối.

Với Money:

- Cộng hai khoản cùng currency giữ currency đó.
- Không cho cộng khác currency nếu chưa có conversion rõ.
- Rounding tuân theo policy được định nghĩa.

Cách này có thể phát hiện edge case mà bộ ví dụ thủ công bỏ sót.

### 16.4. Fuzz testing

Fuzzing đưa dữ liệu ngẫu nhiên hoặc biến đổi vào parser và validator để tìm crash, lỗi tài nguyên hoặc đường xử lý không dự kiến.

Nên kiểm tra:

- Unicode bất thường.
- Chuỗi rất dài.
- Nested object sâu.
- Number ngoài miền.
- Payload thiếu hoặc thừa byte.
- Kiểu dữ liệu sai cấu trúc.

Validator phải giới hạn kích thước và độ sâu phù hợp để tránh denial of service.

### 16.5. Concurrency test

Với invariant phụ thuộc trạng thái hiện tại:

- Khởi tạo dữ liệu sát ngưỡng.
- Dùng barrier để điều phối hai transaction.
- Cho cả hai cùng đọc và cố ghi.
- Xác minh chỉ một thao tác thành công hoặc invariant vẫn đúng.
- Kiểm tra deadlock/serialization failure được xử lý phù hợp.

Không dùng sleep cố định để tạo thứ tự thread; dùng synchronization primitive để test có thể lặp lại.

### 16.6. Test schema evolution

Kiểm thử:

- Payload version cũ.
- Payload version mới.
- Field mới optional.
- Field cũ bị deprecated.
- Enum có giá trị mới.
- Consumer cũ gặp field không biết.
- Migration dữ liệu lịch sử.

Schema validator cần chạy đúng dialect/version và compatibility policy đang triển khai.

## 17. Thiết kế lỗi validation có thể hành động

Một lỗi hữu ích cần giúp người gọi hiểu:

- Trường hoặc đường dẫn nào sai?
- Quy tắc nào bị vi phạm?
- Mã lỗi ổn định là gì?
- Có thể sửa bằng cách nào?
- Lỗi có thể retry hay không?

Ví dụ:

~~~json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "items[2].quantity",
      "rule": "POSITIVE",
      "message": "Số lượng phải lớn hơn 0"
    },
    {
      "path": "currency",
      "rule": "SUPPORTED_VALUE",
      "message": "Mã tiền tệ không được hỗ trợ"
    }
  ],
  "correlationId": "req-82a1"
}
~~~

Không đưa stack trace hoặc SQL nội bộ ra response. Với lỗi liên quan dữ liệu nhạy cảm, không echo toàn bộ giá trị đầu vào.

### 17.1. Phân loại lỗi

Có thể chia:

- Syntax error: payload không parse được.
- Schema error: cấu trúc hoặc kiểu sai.
- Domain error: giá trị không có ý nghĩa.
- State conflict: trạng thái hiện tại không cho phép thao tác.
- Authorization error: không đủ quyền.
- Infrastructure error: dependency hoặc dịch vụ không sẵn sàng.

Phân loại rõ giúp client biết có cần sửa payload, làm mới dữ liệu, xin quyền hay retry sau.

### 17.2. Validation error không phải exception hệ thống

Sai dữ liệu người dùng thường là kết quả nghiệp vụ có thể dự đoán, không nhất thiết là lỗi bất ngờ của chương trình.

Có thể trả ValidationResult hoặc lỗi domain có kiểu. Dành exception không kiểm soát cho tình huống thực sự bất thường và xử lý ở boundary thích hợp.

## 18. Những hiểu lầm thường gặp

**"JSON parse thành công nghĩa là request hợp lệ."** Không đúng. Parse chỉ xác nhận cú pháp; schema và domain vẫn cần kiểm tra.

**"Dùng enum là không thể có trạng thái sai."** Không hoàn toàn. Enum giới hạn tập giá trị nhưng null, dữ liệu deserialize lỗi hoặc transition sai vẫn có thể xảy ra.

**"Static typing loại bỏ nhu cầu runtime validation."** Không đúng. Dữ liệu bên ngoài chỉ trở thành domain type sau khi được parse và kiểm tra.

**"Validation ở frontend là đủ."** Không đúng. Client có thể bị sửa hoặc bỏ qua; server và database vẫn phải bảo vệ hợp đồng.

**"Chỉ cần kiểm tra số dư trước khi ghi."** Không đủ nếu transaction khác có thể thay đổi số dư giữa hai thao tác. Cần atomic update, locking, version hoặc isolation phù hợp.

**"Database constraint thay thế mọi validation ứng dụng."** Không đúng. Constraint bảo vệ integrity nhưng không nhất thiết tạo thông báo lỗi miền tốt hoặc kiểm tra được mọi quy tắc phức tạp.

**"Fail-fast luôn tốt hơn thu thập lỗi."** Không đúng. Parser hoặc cấu hình khởi động có thể cần fail-fast; biểu mẫu thường hữu ích hơn khi trả nhiều lỗi cùng lúc.

**"Annotation nghĩa là validator tự chạy."** Không đúng. Cần framework hoặc Validator được gọi và cấu hình đúng.

**"Mọi lỗi đều nên retry."** Không đúng. Sai schema và constraint violation thường không tự hết khi retry; chỉ lỗi tạm thời hoặc concurrency failure phù hợp mới nên retry.

**"Kiểm tra một lần ở đầu request bảo đảm invariant đến lúc commit."** Không đúng. Trạng thái có thể đổi đồng thời; cần kiểm tra và bảo vệ trong transaction.

**"Schema hợp lệ nghĩa là thao tác sẽ thành công."** Không đúng. Quyền, trạng thái hiện tại, quota, dependency và tài nguyên runtime vẫn có thể không đáp ứng.

## 19. Quy trình phát hiện trạng thái không hợp lệ

Khi thiết kế một command, message hoặc cấu hình, hãy thực hiện theo trình tự:

1. **Xác định boundary**: dữ liệu đến từ HTTP, file, queue, database hay cấu hình?
2. **Parse an toàn**: kiểm tra cú pháp, giới hạn kích thước và độ sâu.
3. **Validate schema**: required, type, enum, range, unknown fields và version.
4. **Canonicalize**: chuẩn hóa dữ liệu theo contract đã công bố.
5. **Tạo domain type**: dùng constructor hoặc factory bảo vệ invariant.
6. **Validate business context**: kiểm tra trạng thái và quy tắc nghiệp vụ.
7. **Authorize**: xác minh chủ thể có quyền trên tài nguyên.
8. **Bắt đầu transaction phù hợp**: đọc và ghi trạng thái cần bảo vệ.
9. **Kiểm soát concurrency**: atomic update, version check, lock hoặc isolation.
10. **Commit trước side effect ngoài transaction**: dùng outbox hoặc workflow phù hợp khi cần.
11. **Trả diagnostic có cấu trúc**: phân biệt lỗi sửa được, conflict, quyền và hạ tầng.
12. **Kiểm thử edge case**: schema, domain, concurrency, retry và compatibility.

## Kết luận

Phát hiện trạng thái không hợp lệ trước khi thực thi là một phần cốt lõi của thiết kế khai báo. Schema mô tả cấu trúc và miền giá trị; type system giới hạn những trạng thái chương trình có thể biểu diễn; validator và domain constructor biến dữ liệu không tin cậy thành giá trị có hợp đồng rõ ràng.

Không có một lớp validation nào đủ cho mọi tình huống. Parsing kiểm tra cú pháp, schema kiểm tra cấu trúc, domain validation bảo vệ ý nghĩa, business validation kiểm tra trạng thái hiện tại, authorization kiểm tra quyền và database constraint bảo vệ dữ liệu trước mọi writer. Những điều kiện có thể thay đổi đồng thời cần được bảo vệ bằng transaction và concurrency control.

Hãy đặt validation ở đúng boundary, dùng kiểu để loại bỏ trạng thái vô nghĩa, trả lỗi có cấu trúc và trì hoãn side effect cho đến khi các điều kiện cần thiết đã được xác minh. Kiểm thử cả dữ liệu biên lẫn interleaving đồng thời sẽ giúp engine thực thi một mô tả khai báo trên những trạng thái đã được kiểm soát và có thể dự đoán.
