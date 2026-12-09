# Ràng buộc kiểu khác ràng buộc giá trị hoặc quy tắc nghiệp vụ

Khi mô tả dữ liệu bằng kiểu và schema, ta thường gặp nhiều loại điều kiện: một trường phải là chuỗi, số lượng phải lớn hơn 0, email phải đúng định dạng, hoặc khách hàng chỉ được đặt hàng khi tài khoản đang hoạt động. Các điều kiện này có vẻ giống nhau vì đều có thể khiến dữ liệu bị từ chối, nhưng chúng mô tả những khía cạnh khác nhau.

**Ràng buộc kiểu** xác định loại giá trị hoặc cấu trúc mà một vị trí dữ liệu có thể nhận. **Ràng buộc giá trị** giới hạn những giá trị cụ thể được chấp nhận bên trong kiểu đó. **Quy tắc nghiệp vụ** xác định dữ liệu hoặc hành động có phù hợp với ý nghĩa, chính sách và trạng thái của miền ứng dụng hay không.

Ba lớp có thể giao nhau. Ví dụ, “số lượng phải dương” có thể được biểu diễn bằng một kiểu refinement, một validator hoặc một database `CHECK`. Việc chọn nơi đặt điều kiện phụ thuộc vào mục đích, phạm vi sử dụng, dữ liệu cần để đánh giá và lớp nào có thể bảo vệ nó đáng tin cậy.

## 1. Ba câu hỏi cần phân biệt

Hãy dùng ba câu hỏi sau để phân loại một điều kiện:

1. **Kiểu:** Giá trị thuộc loại nào và có cấu trúc ra sao? Ví dụ: số nguyên, chuỗi, object có trường `id` và `quantity`, hoặc một kiểu `Money`.
2. **Giá trị:** Giá trị cụ thể có nằm trong miền được chấp nhận không? Ví dụ: số nguyên dương, chuỗi dài tối đa 100 ký tự, mã thuộc tập cho phép.
3. **Nghiệp vụ:** Giá trị hoặc hành động có hợp lệ trong ngữ cảnh hiện tại không? Ví dụ: tài khoản có đủ số dư, người dùng có quyền hoàn tiền, sản phẩm còn được phép bán.

Ví dụ request đặt hàng:

```json
{
  "customerId": "C1024",
  "quantity": 3,
  "currency": "VND",
  "shippingAddressId": "ADDR-8"
}
```

| Điều kiện | Loại ràng buộc | Lý do |
| --- | --- | --- |
| `customerId` là chuỗi | Kiểu | Xác định loại dữ liệu. |
| `quantity` là số nguyên | Kiểu | Phân biệt số nguyên với chuỗi hoặc số thập phân. |
| `quantity > 0` | Giá trị | Giới hạn miền số nguyên được chấp nhận. |
| `currency` thuộc tập `VND`, `USD` | Giá trị/hợp đồng | Giới hạn các mã được API chấp nhận. |
| `customerId` phải tồn tại | Nghiệp vụ/dữ liệu miền | Cần tra cứu trạng thái khách hàng. |
| Khách hàng được phép mua sản phẩm này | Nghiệp vụ/authorization | Phụ thuộc chính sách và quan hệ chủ thể-tài nguyên. |
| Sản phẩm còn hàng tại thời điểm giữ hàng | Nghiệp vụ/trạng thái đồng thời | Phụ thuộc trạng thái có thể thay đổi. |

Một request có thể đúng kiểu nhưng sai giá trị; đúng kiểu và giá trị nhưng vẫn vi phạm nghiệp vụ.

## 2. Ràng buộc kiểu xác định hình dạng và loại dữ liệu

Kiểu dữ liệu (*type*) mô tả tập giá trị mà biến, trường hoặc biểu thức có thể đại diện, cùng các thao tác hợp lệ trên chúng theo ngôn ngữ hoặc schema.

Ví dụ:

```java
String customerId = "C1024";
int quantity = 3;
BigDecimal unitPrice = new BigDecimal("125000");
boolean active = true;
```

Ở đây:

- `customerId` có kiểu `String`.
- `quantity` có kiểu `int`.
- `unitPrice` có kiểu `BigDecimal`.
- `active` có kiểu `boolean`.

Compiler Java có thể phát hiện một số lỗi kiểu trước khi chương trình chạy, chẳng hạn gán chuỗi vào biến `int` hoặc gọi một method không tồn tại trên kiểu được khai báo.

### 2.1. Kiểu có thể mô tả cấu trúc

Một kiểu object hoặc record mô tả các trường và kiểu của từng trường:

```java
public record OrderItem(
    String productId,
    int quantity,
    BigDecimal unitPrice
) {}
```

Kiểu này yêu cầu `productId` là `String`, `quantity` là `int`, còn `unitPrice` là `BigDecimal`. Nó chưa bảo đảm chuỗi không rỗng, số lượng dương hoặc giá không âm.

### 2.2. Kiểu giúp giới hạn các thao tác có thể thực hiện

Nếu một biến có kiểu `LocalDate`, compiler và API giúp phân biệt nó với `String` hoặc `BigDecimal`. Các thao tác ngày tháng có thể được biểu diễn rõ hơn và tránh một số phép tính sai kiểu.

Tuy nhiên, `LocalDate` chỉ biểu diễn ngày theo lịch. Nó không tự khẳng định ngày đó là ngày làm việc, ngày giao hàng được hỗ trợ hoặc nằm trong thời hạn hợp đồng.

### 2.3. Kiểu danh nghĩa và kiểu cấu trúc

Với **nominal typing**, hai kiểu được phân biệt bằng khai báo hoặc danh tính kiểu, dù biểu diễn bên trong giống nhau. Ví dụ `CustomerId` và `OrderId` đều có thể chứa chuỗi nhưng đại diện cho hai khái niệm khác nhau.

Với **structural typing**, tính tương thích có thể dựa trên cấu trúc thành viên. Hai object có cùng hình dạng có thể được xem là tương thích theo quy tắc của ngôn ngữ.

Hai cách tiếp cận có trade-off riêng. Kiểu danh nghĩa giúp tránh nhầm lẫn giữa các khái niệm cùng biểu diễn; kiểu cấu trúc thuận tiện khi làm việc với dữ liệu có hình dạng tương thích.

## 3. Ràng buộc giá trị giới hạn miền hợp lệ bên trong một kiểu

Một kiểu thường chứa nhiều giá trị hơn miền ứng dụng muốn chấp nhận.

Ví dụ:

- `int` chứa cả số âm, 0 và số dương.
- `String` có thể rỗng, rất dài hoặc chứa ký tự không phù hợp.
- `BigDecimal` có thể biểu diễn giá trị âm hoặc có scale không mong muốn.
- `LocalDate` có thể là một ngày hợp lệ về lịch nhưng không phù hợp với nghiệp vụ.

Ràng buộc giá trị (*value constraint*) chọn ra một tập con của miền kiểu.

```text
int
  |
  +---- mọi số nguyên có thể biểu diễn
          |
          v
      quantity > 0
          |
          +---- số nguyên dương được chấp nhận
```

Ví dụ điều kiện:

- `quantity >= 1`.
- `discount` nằm trong khoảng 0 đến 100.
- `name` có độ dài từ 1 đến 80 ký tự.
- `currency` thuộc một tập mã được hỗ trợ.
- `postalCode` khớp mẫu của một thị trường cụ thể.
- `startDate` không sau `endDate`.

Các điều kiện này không nhất thiết cần biết database hoặc người dùng hiện tại. Chúng có thể được đánh giá chỉ từ giá trị đầu vào và hợp đồng dữ liệu.

### 3.1. Ràng buộc định lượng

Các giới hạn thường gặp gồm:

| Loại | Ví dụ |
| --- | --- |
| Minimum/maximum | `quantity >= 1`, `age <= 120` |
| Độ dài | `name.length` từ 1 đến 80 |
| Kích thước tập hợp | Danh sách phải có ít nhất một phần tử |
| Precision/scale | Giá tiền tối đa hai chữ số thập phân theo hợp đồng |
| Cardinality | Tập lựa chọn phải có đúng một phần tử |

### 3.2. Ràng buộc tập giá trị

Một trường có thể chỉ nhận một số lựa chọn:

```json
{
  "type": "string",
  "enum": ["PENDING", "APPROVED", "REJECTED"]
}
```

Đây là tập giá trị cho phép trong schema. Nhưng một request gửi `"APPROVED"` vẫn có thể sai nghiệp vụ nếu hóa đơn chưa được gửi duyệt hoặc người gọi không có quyền duyệt.

### 3.3. Ràng buộc định dạng

Một chuỗi có thể cần khớp pattern hoặc format, ví dụ email, mã bưu chính hoặc mã định danh theo quy ước.

Không nên nhầm “đúng pattern” với “có thật” hoặc “được phép sử dụng”. Một chuỗi có hình dạng email hợp lệ không chứng minh mailbox tồn tại; một mã khách hàng đúng pattern không chứng minh khách hàng đã được đăng ký.

## 4. Quy tắc nghiệp vụ phụ thuộc ý nghĩa và ngữ cảnh

Quy tắc nghiệp vụ (*business rule*) diễn đạt điều kiện thuộc lĩnh vực ứng dụng. Nó có thể phụ thuộc vào:

- Trạng thái hiện tại của aggregate hoặc tài nguyên.
- Danh tính, vai trò và quyền của người thực hiện.
- Dữ liệu lưu trữ hoặc dịch vụ bên ngoài.
- Thời điểm, thị trường, hợp đồng hoặc chính sách đang hiệu lực.
- Lịch sử giao dịch hoặc quan hệ giữa nhiều đối tượng.
- Các hành động đã xảy ra hoặc đang diễn ra đồng thời.

Ví dụ:

- Chỉ tài khoản `ACTIVE` mới được rút tiền.
- Người dùng chỉ được hủy đơn trước khi đơn chuyển sang `SHIPPED`.
- Khách hàng VIP được hưởng mức giảm giá riêng.
- Sản phẩm chỉ giao đến vùng có dịch vụ vận chuyển.
- Tổng tiền đơn hàng không vượt hạn mức tín dụng còn lại.
- Một hóa đơn chỉ được duyệt bởi người có hạn mức phù hợp.

Các quy tắc này thường cần domain model/service hoặc policy layer để đánh giá. Một số điều kiện cũng cần được bảo vệ tại database hoặc transaction để tránh race condition.

### 4.1. Cùng một giá trị có thể hợp lệ trong ngữ cảnh này và không hợp lệ trong ngữ cảnh khác

Số lượng `5` là số nguyên dương, nên vượt qua ràng buộc kiểu và giá trị cơ bản. Nhưng:

- Sản phẩm A chỉ còn 2 đơn vị.
- Sản phẩm B có giới hạn tối đa 4 đơn vị mỗi khách hàng.
- Khách hàng hiện tại đang bị giới hạn mua.

Khi đó `quantity = 5` không được chấp nhận trong ngữ cảnh tương ứng dù kiểu và miền giá trị chung đều hợp lệ.

### 4.2. Quy tắc có thể thay đổi theo thời gian

Một chính sách có thể quy định giới hạn mua là 5 hôm nay và 10 từ tháng sau. Kiểu dữ liệu `int` không thay đổi; schema cũng có thể không đổi nếu giới hạn là chính sách nội bộ. Quy tắc nghiệp vụ thay đổi theo phiên bản hoặc ngày hiệu lực.

Đây là lý do không nên mã hóa mọi chính sách động vào type hoặc schema tĩnh.

## 5. Ranh giới không tuyệt đối: phân loại theo mục đích và phạm vi

Một điều kiện có thể được biểu diễn ở nhiều lớp. Ví dụ `quantity > 0` có thể được mô tả bằng:

- Một kiểu refinement `PositiveInt`.
- Annotation `@Positive` trong Java Bean Validation.
- JSON Schema `minimum: 1`.
- SQL `CHECK (quantity > 0)`.
- Một kiểm tra trong domain constructor.

Các cách biểu diễn này có thể bổ trợ nhau. Chúng không nhất thiết thay thế nhau vì mỗi lớp bảo vệ một ranh giới khác nhau.

Để quyết định nơi đặt, hãy hỏi:

1. Điều kiện này thuộc hợp đồng dữ liệu chung hay chính sách riêng của miền?
2. Có thể xác định chỉ từ giá trị hay cần trạng thái/ngữ cảnh?
3. Consumer nào cần biết điều kiện này?
4. Lớp nào có thể thực thi đáng tin cậy trong mọi đường ghi?
5. Điều kiện có thay đổi theo thời gian hoặc tenant không?
6. Khi vi phạm, cần lỗi kiểu, lỗi validation hay lỗi nghiệp vụ?

## 6. Refinement type: mô tả tập con của một kiểu

Refinement type (*kiểu tinh chỉnh*) là cách mô tả một kiểu cơ sở kèm một vị từ (*predicate*) mà giá trị phải thỏa mãn.

Ví dụ khái niệm:

\[
PositiveInt = \{x \in Integer \mid x > 0\}
\]

`PositiveInt` là tập các số nguyên dương. Mọi `PositiveInt` đều là integer, nhưng không phải mọi integer đều là `PositiveInt`.

Một kiểu refinement có thể diễn đạt điều kiện gần với kiểu, giúp giảm việc lặp lại kiểm tra và làm hợp đồng dữ liệu rõ hơn. Tuy nhiên, mức hỗ trợ phụ thuộc ngôn ngữ, compiler và thư viện.

### 6.1. Mô phỏng refinement trong Java bằng value object

Java không có refinement type tổng quát trong hệ thống kiểu chuẩn. Có thể tạo value object để chỉ cho phép tạo giá trị hợp lệ:

```java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be greater than zero"
            );
        }
    }
}
```

Sau khi được khởi tạo, `PositiveQuantity` mang hợp đồng rằng giá trị bên trong là số dương, miễn là không có đường truy cập phá vỡ invariant.

Sử dụng:

```java
PositiveQuantity quantity = new PositiveQuantity(3);
```

Nếu tạo với 0 hoặc số âm, constructor từ chối. Mọi hàm nhận `PositiveQuantity` có thể dựa vào invariant đó thay vì kiểm tra lại ở từng dòng, nhưng vẫn cần xác thực ở ranh giới nhập dữ liệu.

### 6.2. Smart constructor

Một smart constructor kiểm tra điều kiện trước khi tạo giá trị và có thể trả về kiểu kết quả thay vì ném exception:

```java
public record EmailAddress(String value) {
    public static Optional<EmailAddress> parse(String raw) {
        if (raw == null || !looksLikeEmail(raw)) {
            return Optional.empty();
        }
        return Optional.of(new EmailAddress(raw));
    }
}
```

Ví dụ này chỉ kiểm tra hình dạng ở mức minh họa; regex hoặc `looksLikeEmail` không chứng minh địa chỉ tồn tại. Smart constructor giúp gom điều kiện tạo giá trị vào một điểm và làm rõ kết quả parse/validation.

### 6.3. Kiểu có thể làm trạng thái không hợp lệ khó biểu diễn

Thay vì dùng một chuỗi cho nhiều loại định danh:

```java
void transfer(String sourceId, String targetId, String amount) { ... }
```

có thể tạo kiểu riêng:

```java
record AccountId(String value) {}
record Money(BigDecimal amount, Currency currency) {}

void transfer(AccountId source, AccountId target, Money amount) { ... }
```

Thiết kế này giảm nhầm lẫn giữa các trường cùng biểu diễn bằng `String` hoặc `BigDecimal`. Tuy nhiên, constructor của các value object vẫn cần bảo vệ invariant và `transfer` vẫn phải kiểm tra quyền, số dư và trạng thái tài khoản.

## 7. Kiểu tĩnh và validation runtime có trách nhiệm khác nhau

Kiểu tĩnh được compiler kiểm tra trước khi chương trình chạy. Validation runtime kiểm tra dữ liệu thực tế khi nhận request, đọc file, deserialize hoặc truy cập hệ thống.

| Cơ chế | Thời điểm | Ví dụ lỗi có thể phát hiện |
| --- | --- | --- |
| Static type checking | Compile time | Gán `String` vào `int`; gọi method sai kiểu. |
| Schema validation | Khi parse/nhận dữ liệu | Thiếu trường, sai kiểu JSON, giá trị ngoài giới hạn khai báo. |
| Value object constructor | Khi tạo object | `PositiveQuantity(0)` bị từ chối. |
| Domain validation | Khi xử lý use case | Tài khoản không đủ số dư hoặc trạng thái không cho phép. |
| Database constraint | Khi ghi dữ liệu | Trùng khóa unique, vi phạm foreign key hoặc check constraint. |

Không thể dùng compile-time type checking để bảo đảm dữ liệu JSON từ bên ngoài hợp lệ. Compiler không biết nội dung request sẽ đến trong tương lai.

### 7.1. Deserialize không đồng nghĩa với validate đầy đủ

Một thư viện JSON có thể chuyển chuỗi thành object Java nếu kiểu trường tương thích. Điều đó chưa bảo đảm:

- Chuỗi không rỗng.
- Số nằm trong miền nghiệp vụ.
- Định danh tham chiếu đến đối tượng tồn tại.
- Người gọi có quyền thực hiện hành động.
- Dữ liệu vẫn hợp lệ tại thời điểm ghi.

Hãy tách parse/decode khỏi schema/value validation và domain validation để lỗi có thể được phân loại rõ.

## 8. Ví dụ Java: Bean Validation giới hạn giá trị

Java Bean Validation cho phép khai báo constraint trên field, property, parameter hoặc object theo annotation và validator tương ứng.

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items,
    @NotNull @Pattern(regexp = "VND|USD") String currency
) {}

public record OrderItemRequest(
    @NotBlank String productId,
    @Positive int quantity,
    @DecimalMin("0.00") BigDecimal unitPrice
) {}
```

Các annotation trên mô tả điều kiện về sự hiện diện, định dạng và miền giá trị. Chúng không tự xác nhận customer tồn tại hoặc sản phẩm còn hàng.

Một use case có thể tiếp tục kiểm tra domain:

```java
public Order placeOrder(CreateOrderRequest request, User actor) {
    Customer customer = customerRepository.findById(request.customerId())
        .orElseThrow(CustomerNotFoundException::new);

    authorization.requireCanOrder(actor, customer);

    return orderService.createWithAvailableInventory(customer, request.items());
}
```

Ở đây schema/DTO validation xử lý hợp đồng đầu vào; domain service kiểm tra trạng thái và thực hiện hành động. Kiểm tra tồn kho cần được bảo vệ tại điểm reservation để tránh hai request đồng thời cùng tiêu thụ một lượng hàng.

### 8.1. Class-level constraint cho quan hệ giữa trường

Một số điều kiện cần so sánh nhiều thuộc tính, ví dụ `startDate` không sau `endDate`. Có thể dùng class-level constraint với custom validator:

```java
@ValidDateRange
public record BookingRequest(
    LocalDate startDate,
    LocalDate endDate
) {}
```

Validator đọc cả hai trường và đánh giá quan hệ. Điều kiện này có thể thuộc hợp đồng dữ liệu hoặc nghiệp vụ tùy phạm vi: nếu mọi consumer của API đều phải tuân thủ, nó có thể là validation của request; nếu phụ thuộc lịch làm việc hoặc chính sách đặt chỗ, cần domain validation thêm.

## 9. JSON Schema: kiểu và giới hạn giá trị trong hợp đồng dữ liệu

JSON Schema mô tả hình dạng và một số điều kiện trên JSON. Ví dụ:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    }
  },
  "required": ["customerId", "quantity", "currency"],
  "additionalProperties": false
}
```

Trong ví dụ:

- `type` mô tả loại và cấu trúc.
- `minimum` giới hạn giá trị số.
- `minLength` giới hạn độ dài chuỗi.
- `enum` giới hạn tập lựa chọn.
- `required` quy định thuộc tính phải hiện diện.
- `additionalProperties` điều khiển thuộc tính không được khai báo.

Schema có thể kiểm tra các điều kiện này mà không cần truy cập database. Nó không thể tự xác nhận khách hàng đang hoạt động hoặc số lượng còn trong kho.

### 9.1. Kiểu, nullable và missing là ba khái niệm cần phân biệt

Với object JSON:

```json
{}
```

khác với:

```json
{ "note": null }
```

và khác với:

```json
{ "note": "" }
```

Trường hợp đầu là thuộc tính không hiện diện; trường hợp hai là hiện diện với giá trị null; trường hợp ba là chuỗi rỗng. Schema và API contract cần nói rõ mỗi trường hợp có ý nghĩa gì.

Trong JSON Schema, `required` kiểm tra sự hiện diện của property. Để cho phép null, schema cần cho kiểu null theo dialect/keyword phù hợp. Không nên giả định khai báo property tự làm nó bắt buộc hoặc nullable.

### 9.2. Format không phải lúc nào cũng được xác thực nghiêm ngặt

Các format như `date-time` hoặc `email` có thể được validator xử lý khác nhau tùy cấu hình và dialect. Cần kiểm tra validator đang dùng có bật format assertion hay không. Ngay cả khi format được xác thực, nó vẫn chỉ kiểm tra hình dạng/biểu diễn, không xác minh trạng thái nghiệp vụ bên ngoài.

## 10. SQL: kiểu cột, constraint giá trị và quan hệ dữ liệu

Database cũng phân biệt kiểu cột với các ràng buộc dữ liệu.

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);
```

Phân loại:

- `INTEGER`, `DECIMAL`, `BIGINT`: kiểu dữ liệu cột.
- `NOT NULL`: cấm giá trị null.
- `CHECK`: giới hạn giá trị theo biểu thức.
- `PRIMARY KEY`: bảo đảm định danh duy nhất và không null theo semantics database.
- `FOREIGN KEY`: bảo đảm quan hệ tham chiếu đến bản ghi hợp lệ.

Các constraint database bảo vệ tính toàn vẹn trước nhiều đường ghi, kể cả khi ứng dụng có lỗi. Nhưng chúng không thay thế mọi quy tắc nghiệp vụ, ví dụ người gọi có quyền mua hay chính sách giá nào đang hiệu lực.

### 10.1. `CHECK` có phạm vi giới hạn

`CHECK` thường phù hợp với điều kiện trên một hàng hoặc biểu thức được database hỗ trợ. Quy tắc cần truy vấn nhiều hàng, gọi dịch vụ ngoài hoặc phụ thuộc actor có thể cần constraint khác, trigger được thiết kế cẩn thận hoặc application/domain layer.

Hành vi chính xác của `CHECK`, đặc biệt khi biểu thức cho ra `UNKNOWN` do null, phụ thuộc SQL semantics và database. Nếu cần cấm null, kết hợp `NOT NULL` thay vì chỉ dựa vào `CHECK (value > 0)`.

### 10.2. Database constraint giúp xử lý race condition

Kiểm tra `email` chưa tồn tại trong ứng dụng rồi mới insert có thể gặp race: hai transaction cùng thấy email chưa tồn tại. `UNIQUE(email)` ở database bảo vệ invariant tại điểm ghi.

Ứng dụng vẫn có thể kiểm tra trước để báo lỗi thân thiện, nhưng database constraint là lớp bảo vệ cuối cho tính duy nhất.

## 11. Quy tắc nghiệp vụ và bất biến của miền

Một domain invariant là điều kiện phải luôn đúng đối với trạng thái hợp lệ của một đối tượng hoặc miền.

Ví dụ:

- Số dư tài khoản không được thấp hơn giới hạn thấu chi.
- Đơn hàng đã giao không thể quay lại `DRAFT`.
- Tổng phân bổ ngân sách không vượt ngân sách đã phê duyệt.
- Một hóa đơn chỉ có thể được thanh toán một lần.

Invariant có thể được bảo vệ ở nhiều lớp:

- Value object ngăn tạo giá trị sai.
- Domain aggregate kiểm soát chuyển trạng thái.
- Application service điều phối use case và authorization.
- Database constraint bảo vệ dữ liệu trước ghi cạnh tranh.
- Transaction hoặc conditional update bảo vệ điều kiện tại thời điểm commit.

Điều quan trọng là có một nơi thực thi có thẩm quyền. Kiểm tra ở giao diện hoặc API client chỉ giúp phản hồi sớm, không bảo vệ hệ thống khỏi request bị sửa hoặc các tiến trình khác ghi dữ liệu.

### 11.1. Quy tắc theo trạng thái không phải kiểu dữ liệu đơn thuần

Một đơn hàng có thể có kiểu `Order` và trạng thái enum `PENDING`, `PAID`, `SHIPPED`, `CANCELLED`. Enum giới hạn tập giá trị trạng thái có thể biểu diễn.

Nhưng enum không ngăn mọi chuyển đổi sai. Quy tắc “chỉ `PAID` mới được chuyển sang `SHIPPED`” cần được thực thi trong domain transition hoặc command handler.

```java
public void markShipped() {
    if (status != OrderStatus.PAID) {
        throw new InvalidOrderTransitionException(status, "SHIPPED");
    }
    status = OrderStatus.SHIPPED;
}
```

Kiểu enum bảo đảm trạng thái thuộc tập giá trị đã khai báo; method domain bảo đảm chuyển đổi theo quy tắc.

### 11.2. Authorization là quy tắc theo chủ thể và tài nguyên

Một request có kiểu đúng và dữ liệu nằm trong giới hạn vẫn có thể bị từ chối vì người gửi không có quyền. Authorization cần actor đáng tin cậy, resource, action và policy.

Không nên coi trường `role: "ADMIN"` do client gửi là bằng chứng quyền. Quyền phải được lấy từ security context hoặc nguồn tin cậy và được kiểm tra ở phía server.

## 12. Chọn lớp phù hợp cho từng điều kiện

| Điều kiện | Lớp thường phù hợp | Lý do |
| --- | --- | --- |
| `quantity` là số nguyên | Type/schema | Mô tả loại dữ liệu. |
| `quantity > 0` | Value object, schema, Bean Validation, DB `CHECK` | Là miền giá trị có thể xác định từ dữ liệu. |
| Chuỗi có độ dài tối đa | Schema/DTO validation | Là giới hạn hợp đồng đầu vào. |
| `currency` thuộc danh sách API hỗ trợ | Schema nếu ổn định; domain/policy nếu thay đổi động | Phụ thuộc phạm vi và vòng đời danh sách. |
| `startDate <= endDate` | Cross-field validator hoặc domain | Có thể là hợp đồng cấu trúc hoặc quy tắc miền. |
| Khách hàng tồn tại | Domain/application service và FK nếu quan hệ lưu trữ cần bảo vệ | Cần tra cứu dữ liệu miền. |
| Người dùng được phép sửa hồ sơ | Authorization/policy | Phụ thuộc actor và tài nguyên. |
| Số dư đủ tại thời điểm rút | Domain + transaction/conditional update | Trạng thái thay đổi đồng thời. |
| Email không trùng | Kiểm tra sớm và unique constraint | Cần bảo vệ invariant trước race condition. |
| Đơn chỉ chuyển từ `PAID` sang `SHIPPED` | Domain transition và kiểm tra tại điểm ghi | Là quy tắc trạng thái. |

Không có một lớp duy nhất giải quyết tất cả. Cùng một điều kiện có thể được kiểm tra sớm ở client, ở API boundary và được bảo vệ cuối cùng ở domain/database.

## 13. Tránh hai cực đoan khi thiết kế constraint

### 13.1. Chỉ dựa vào kiểu cơ sở

Nếu mọi thứ đều là `String`, `int` hoặc `BigDecimal`, mã nguồn có thể chấp nhận nhiều giá trị không phù hợp. Mỗi nơi phải tự nhớ kiểm tra, dẫn đến logic trùng lặp và lỗi bị bỏ sót.

Ví dụ, dùng `String` cho cả `CustomerId`, `OrderId` và `CurrencyCode` dễ khiến truyền nhầm tham số. Dùng value object hoặc kiểu riêng giúp compiler phát hiện một số nhầm lẫn.

### 13.2. Nhồi mọi chính sách vào schema hoặc type

Nếu schema cố mô tả mọi điều kiện về quyền, tồn kho, hạn mức và trạng thái bên ngoài, nó trở nên phức tạp và khó tái sử dụng. Chính sách thay đổi có thể buộc phát hành schema mới dù cấu trúc payload không đổi.

Hãy để schema mô tả hợp đồng dữ liệu ổn định, value constraint giới hạn miền giá trị, còn domain/policy xử lý điều kiện phụ thuộc ngữ cảnh.

### 13.3. Lặp lại cùng điều kiện nhưng không có nguồn chuẩn

Nếu `quantity <= 10` được kiểm tra ở frontend, backend, batch và database với các giá trị khác nhau, hành vi sẽ không nhất quán.

Nên xác định nguồn quy tắc chuẩn và phân biệt kiểm tra hỗ trợ trải nghiệm với điểm thực thi có thẩm quyền. Có thể sinh schema hoặc tái sử dụng validator khi phù hợp, nhưng server/domain vẫn phải bảo vệ các invariant quan trọng.

## 14. Thiết kế dữ liệu để biểu diễn đúng ý nghĩa

Kiểu dữ liệu tốt không chỉ ngăn lỗi kỹ thuật mà còn làm rõ ý nghĩa miền.

### 14.1. Tiền tệ

Không nên chỉ dùng `BigDecimal` cho mọi giá trị tiền mà bỏ qua currency. `Money` thường cần cả amount và currency:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
```

Kiểu này giúp tránh cộng trực tiếp hai số tiền khác loại tiền. Quy tắc về scale, rounding, số tiền âm hay giới hạn giao dịch vẫn cần được xác định theo miền và chính sách.

### 14.2. Đơn vị đo

Một `double` có thể biểu diễn 5 nhưng không nói 5 là kilogram, mét hay lít. Kiểu có đơn vị hoặc value object riêng giúp giảm lỗi chuyển đổi và so sánh sai đơn vị.

### 14.3. Null, optional và giá trị mặc định

`null`, trường không có mặt, chuỗi rỗng và giá trị mặc định có thể mang ý nghĩa khác nhau. API cần xác định:

- Trường bắt buộc hay tùy chọn?
- Nếu không gửi thì giữ giá trị cũ, dùng mặc định hay báo lỗi?
- Nếu gửi `null` thì có xóa giá trị không?
- Giá trị rỗng có hợp lệ không?

Không nên để framework tự áp dụng default mà không hiểu tác động đến hợp đồng và cập nhật dữ liệu.

## 15. Kiểm thử theo từng lớp ràng buộc

Mỗi lớp có cách kiểm thử phù hợp.

### 15.1. Type checking

- Biên dịch với kiểu dữ liệu mong đợi.
- Kiểm tra API không cho truyền nhầm các loại identifier nếu dùng kiểu danh nghĩa/value object.
- Dùng static analysis hoặc compiler warning phù hợp.

### 15.2. Value constraints

Kiểm thử:

- Giá trị hợp lệ tối thiểu và tối đa.
- Giá trị ngay dưới/trên giới hạn.
- Chuỗi rỗng, null, sai pattern hoặc quá dài.
- Enum không hỗ trợ.
- Quan hệ giữa các trường.
- Constructor hoặc smart constructor từ chối giá trị sai.

### 15.3. Business rules

Kiểm thử theo trạng thái và ngữ cảnh:

- Tài khoản hoạt động và bị khóa.
- Người dùng có và không có quyền.
- Sản phẩm còn hàng và hết hàng.
- Trạng thái cho phép và không cho phép chuyển đổi.
- Chính sách trước và sau ngày hiệu lực.
- Hai request đồng thời cùng tranh tài nguyên.

### 15.4. Database constraints

Integration test nên xác nhận `NOT NULL`, `CHECK`, `UNIQUE` và foreign key thực sự được database thực thi. Kiểm tra race condition bằng transaction cạnh tranh; mock repository không chứng minh được tính nguyên tử của constraint.

## 16. Ví dụ xuyên suốt: chuyển tiền

Một command chuyển tiền có thể được mô tả:

```java
public record TransferCommand(
    AccountId source,
    AccountId destination,
    PositiveMoney amount,
    String reference
) {}
```

Các lớp điều kiện:

**Kiểu:**

- `AccountId` là kiểu định danh tài khoản.
- `PositiveMoney` biểu diễn tiền có amount và currency, với amount dương.
- `reference` là chuỗi.

**Giá trị:**

- Reference không rỗng và có độ dài trong giới hạn.
- Currency thuộc tập tiền tệ được hệ thống hỗ trợ.
- Source và destination không được giống nhau nếu hợp đồng dữ liệu có thể kiểm tra điều đó.

**Nghiệp vụ:**

- Hai tài khoản tồn tại và đang hoạt động.
- Actor có quyền chuyển từ tài khoản nguồn.
- Currency giữa hai tài khoản phù hợp với chính sách chuyển đổi.
- Số dư khả dụng đủ cho tiền và phí.
- Giao dịch chưa được xử lý trước đó.

**Bảo vệ tại điểm ghi:**

- Cập nhật số dư theo transaction/conditional update.
- Bảo vệ không âm hoặc giới hạn thấu chi bằng invariant và constraint phù hợp.
- Dùng idempotency key để xử lý request gửi lại.
- Ghi transfer record và outbox event theo transaction.

Một `TransferCommand` đúng kiểu và giá trị không tự chứng minh rằng giao dịch được phép. Domain service cần đánh giá ngữ cảnh và execution phải bảo vệ điều kiện tại thời điểm commit.

## 17. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Kiểu `int` bảo đảm số lượng dương. | `int` cho phép số âm và 0; cần value constraint riêng. |
| Chuỗi có format email nghĩa là mailbox tồn tại. | Format chỉ kiểm tra hình dạng; xác minh địa chỉ là bước khác. |
| Schema hợp lệ nghĩa là hành động được phép. | Schema không biết đầy đủ quyền, trạng thái và chính sách miền. |
| Mọi điều kiện đều nên đặt trong domain service. | Điều kiện kiểu và hợp đồng cấu trúc nên được kiểm tra sớm ở ranh giới phù hợp. |
| Mọi business rule đều nên đặt trong schema. | Quy tắc phụ thuộc actor, trạng thái hoặc dịch vụ ngoài cần domain/policy. |
| Enum ngăn mọi chuyển trạng thái sai. | Enum giới hạn giá trị trạng thái; domain logic kiểm soát chuyển đổi. |
| `@Positive` bảo vệ database khỏi mọi đường ghi. | Bean Validation chỉ chạy khi được gọi; database constraint bảo vệ các đường ghi khác. |
| Kiểm tra trước khi insert bảo đảm email duy nhất. | Hai transaction có thể cạnh tranh; cần unique constraint ở database. |
| Kiểu refinement thay thế authorization. | Refinement giới hạn giá trị; quyền phụ thuộc actor, resource và policy. |
| Một giá trị đã validate sẽ luôn hợp lệ. | Trạng thái có thể thay đổi; cần kiểm tra lại và bảo vệ invariant tại điểm ghi. |

## 18. Quy trình thiết kế ràng buộc

Khi mô hình hóa một trường hoặc hành động, hãy đi theo các bước:

1. **Chọn kiểu rõ nghĩa:** xác định primitive, record, enum, identifier hoặc value object phù hợp.
2. **Xác định miền giá trị:** minimum, maximum, length, pattern, enum, precision hoặc quan hệ trường.
3. **Tách điều kiện theo ngữ cảnh:** actor, trạng thái, thời gian, dữ liệu ngoài và chính sách.
4. **Chọn nơi thực thi:** type/schema, DTO validator, value object, domain service, policy hoặc database.
5. **Xác định nguồn có thẩm quyền:** lớp nào bảo vệ invariant trong mọi đường ghi?
6. **Thiết kế lỗi:** phân biệt sai kiểu, sai giá trị, vi phạm nghiệp vụ, thiếu quyền và xung đột trạng thái.
7. **Kiểm tra thay đổi theo thời gian:** chính sách nào cần version/effective date?
8. **Kiểm thử từng lớp:** boundary values, trạng thái, quyền, concurrency và database constraint.
9. **Tài liệu hóa hợp đồng:** nêu rõ null/missing/default, đơn vị, currency và phạm vi áp dụng.

## Kết luận

Ràng buộc kiểu xác định loại và cấu trúc dữ liệu; ràng buộc giá trị chọn miền giá trị hợp lệ bên trong kiểu; quy tắc nghiệp vụ đánh giá ý nghĩa của dữ liệu hoặc hành động trong ngữ cảnh miền. Một giá trị có thể vượt qua hai lớp đầu nhưng vẫn bị từ chối vì trạng thái, quyền hoặc chính sách.

Thiết kế tốt dùng kiểu và value object để làm rõ ý nghĩa, schema/validator để kiểm tra hợp đồng đầu vào, domain/policy để bảo vệ quy tắc theo ngữ cảnh, và database constraint/transaction để giữ invariant tại điểm ghi. Các lớp có thể lặp lại một số kiểm tra vì chúng bảo vệ những ranh giới khác nhau. Điều quan trọng là xác định nguồn quy tắc chuẩn và nơi có thẩm quyền cuối cùng, để dữ liệu khai báo vừa rõ ràng vừa đáng tin cậy.
