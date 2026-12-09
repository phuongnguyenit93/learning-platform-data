# Kiểm tra lồng nhau và hợp thành các nhóm ràng buộc

Một đối tượng nghiệp vụ thường không đứng riêng lẻ. Đơn hàng có khách hàng, địa chỉ giao hàng và danh sách dòng hàng; mỗi dòng hàng lại tham chiếu sản phẩm và số lượng. Khi kiểm tra một đơn hàng, hệ thống cần xác nhận cả dữ liệu ở cấp đơn hàng lẫn các đối tượng con. Ngoài ra, có thể cần chạy các nhóm quy tắc khác nhau theo giai đoạn, hoặc kết hợp nhiều điều kiện nhỏ thành một ràng buộc có ý nghĩa nghiệp vụ.

Trong lập trình khai báo, ta mô tả các điều kiện cần thỏa và để validation engine duyệt cấu trúc đối tượng, áp dụng quy tắc và thu thập vi phạm. Hai cơ chế quan trọng là:

- **Kiểm tra lồng nhau (cascaded/nested validation):** từ một đối tượng, tiếp tục kiểm tra các đối tượng con được đánh dấu.
- **Hợp thành ràng buộc (constraint composition):** tạo một ràng buộc lớn từ nhiều ràng buộc nhỏ.

Nhóm ràng buộc (validation groups) và group sequence quyết định tập điều kiện nào được áp dụng và thứ tự giữa các giai đoạn. Các cơ chế này liên quan nhưng không thay thế nhau. Hiểu đúng ranh giới giúp mô hình hợp đồng dữ liệu rõ ràng, tránh bỏ sót validation và tránh tạo ra thứ tự kiểm tra ngầm khó dự đoán.

## 1. Từ một object đến toàn bộ object graph

Giả sử một hệ thống đặt hàng có mô hình:

~~~text
Order
├── orderNumber
├── customer
│   ├── name
│   └── email
├── shippingAddress
│   ├── street
│   ├── city
│   └── postalCode
└── items
    ├── LineItem
    │   ├── productCode
    │   └── quantity
    └── LineItem
        ├── productCode
        └── quantity
~~~

Nếu chỉ kiểm tra các trường trực tiếp của Order, lỗi trong Customer, ShippingAddress hoặc LineItem có thể lọt qua. Hệ thống cần một cách duyệt object graph và áp dụng quy tắc tại từng nút.

Trong Jakarta Bean Validation, một constraint có thể đặt trên field, getter, tham số hoặc class. Annotation **@Valid** đánh dấu một quan hệ cần cascade validation. Khi validator kiểm tra đối tượng cha, nó tiếp tục kiểm tra đối tượng con được đánh dấu theo các nhóm đang áp dụng.

Ví dụ:

~~~java
public class Order {
    @NotBlank
    private String orderNumber;

    @NotNull
    @Valid
    private Customer customer;

    @NotNull
    @Valid
    private Address shippingAddress;

    @NotEmpty
    private List<@NotNull @Valid LineItem> items;
}
~~~

Khi gọi validator trên Order, engine có thể kiểm tra orderNumber, customer, shippingAddress, danh sách items và từng LineItem trong danh sách. Các constraint được khai báo ở lớp con cũng được áp dụng khi cascade đến lớp đó.

### @Valid không đồng nghĩa @NotNull

Hai annotation có vai trò khác nhau:

- **@Valid** yêu cầu cascade vào giá trị tham chiếu nếu có đối tượng để kiểm tra.
- **@NotNull** yêu cầu bản thân giá trị không được null.

Nếu shippingAddress là null, @Valid không tự báo lỗi rằng địa chỉ bị thiếu. Muốn bắt buộc có địa chỉ, cần thêm @NotNull. Nếu địa chỉ tồn tại, @Valid mới làm validator đi sâu vào các trường của Address.

Ví dụ:

~~~java
@NotNull
@Valid
private Address shippingAddress;
~~~

Có thể đọc như hai điều kiện: phải có một đối tượng địa chỉ, và khi có đối tượng thì các constraint bên trong nó cũng phải hợp lệ.

## 2. Cascade validation qua thuộc tính, collection và container

Object graph không chỉ gồm một thuộc tính tham chiếu. Nó có thể chứa danh sách, tập hợp, map hoặc container như Optional.

Ví dụ:

~~~java
public class Order {
    @NotEmpty
    private List<@NotNull @Valid LineItem> items;

    private Map<
        @NotBlank String,
        @NotNull @Valid Address
    > deliveryPoints;
}
~~~

Với container element constraints, quy tắc có thể áp dụng trực tiếp cho phần tử:

- @NotEmpty trên items kiểm tra danh sách có phần tử.
- @NotNull trên từng phần tử ngăn phần tử null.
- @Valid trên từng LineItem tiếp tục cascade vào object đó.
- @NotBlank trên key của map kiểm tra tên điểm giao hàng.
- @Valid trên value Address tiếp tục kiểm tra các trường địa chỉ.

Đây là cách diễn đạt chính xác hơn việc chỉ kiểm tra collection có tồn tại. Một danh sách không rỗng vẫn có thể chứa phần tử null hoặc một LineItem có quantity không hợp lệ.

### Kiểm tra container và kiểm tra phần tử là hai lớp

| Vị trí | Constraint minh họa | Ý nghĩa |
|---|---|---|
| Collection | @NotNull | Collection phải tồn tại |
| Collection | @NotEmpty | Collection phải có ít nhất một phần tử |
| Element | @NotNull | Mỗi phần tử phải khác null |
| Element | @Valid | Kiểm tra tiếp các constraint trong object phần tử |
| Map key | @NotBlank | Key phải có nội dung |
| Map value | @Valid | Kiểm tra object ở value |

Nếu yêu cầu là “phải có ít nhất một dòng hàng và mọi dòng hàng phải hợp lệ”, cần diễn đạt cả điều kiện ở collection lẫn điều kiện ở phần tử.

### Các container có hỗ trợ validation

Jakarta Bean Validation hỗ trợ container element constraints thông qua value extractor cho các kiểu container được chuẩn hóa và các kiểu mở rộng có extractor tương ứng. Khi dùng container tùy chỉnh, cần đăng ký ValueExtractor thích hợp để engine biết cách lấy phần tử cần kiểm tra.

Không nên giả định mọi kiểu wrapper hoặc container tự định nghĩa đều được tự động duyệt. Hãy xác minh kiểu dữ liệu có value extractor tương ứng trong provider đang sử dụng.

## 3. Constraint ở cấp field và constraint ở cấp class

Constraint trên field thường kiểm tra một giá trị riêng lẻ:

~~~java
public class LineItem {
    @NotBlank
    private String productCode;

    @Min(1)
    @Max(100)
    private int quantity;
}
~~~

Các quy tắc này không cần biết những field khác. Nhưng một số điều kiện phụ thuộc vào nhiều thuộc tính:

- ngày bắt đầu không được sau ngày kết thúc;
- ngày sinh phải phù hợp với loại giấy tờ;
- tổng số lượng không vượt hạn mức đơn hàng;
- ít nhất một trong hai số điện thoại hoặc email phải được cung cấp.

Đây là **class-level constraint** hoặc cross-field validation. Constraint được đặt trên class, validator nhận toàn bộ object và đánh giá quan hệ giữa các field.

Ví dụ:

~~~java
@ValidDateRange
public class Booking {
    private LocalDate startDate;
    private LocalDate endDate;
}
~~~

Validator có thể thực hiện:

~~~java
public class ValidDateRangeValidator
        implements ConstraintValidator<ValidDateRange, Booking> {

    @Override
    public boolean isValid(
            Booking booking,
            ConstraintValidatorContext context) {
        if (booking == null
                || booking.getStartDate() == null
                || booking.getEndDate() == null) {
            return true;
        }

        return !booking.getStartDate()
                .isAfter(booking.getEndDate());
    }
}
~~~

Ví dụ này coi null là trách nhiệm của constraint khác. Nếu nghiệp vụ yêu cầu hai ngày bắt buộc có giá trị, đặt @NotNull trên từng field. Tách constraint giúp mỗi quy tắc có một ý nghĩa rõ và có thể tái sử dụng.

Nếu cần gắn lỗi vào một field cụ thể, validator có thể tùy chỉnh ConstraintValidatorContext để tạo property node tương ứng. Nếu lỗi thực sự thuộc quan hệ giữa nhiều field, có thể giữ violation ở cấp object để client hiểu đây là lỗi liên trường.

## 4. Validation group: chọn tập ràng buộc cần chạy

Không phải lúc nào mọi quy tắc cũng cần chạy trong mọi tình huống. Một form có thể được kiểm tra ở bước lưu nháp và kiểm tra chặt hơn khi gửi chính thức. Một API có thể có nhóm quy tắc cho thao tác tạo mới và nhóm khác cho cập nhật.

Jakarta Bean Validation cho phép khai báo group bằng marker interface:

~~~java
public interface DraftChecks {}
public interface SubmitChecks {}
~~~

Constraint không chỉ định groups mặc định thuộc nhóm **Default**. Constraint chỉ định groups sẽ chạy khi group tương ứng được yêu cầu.

Ví dụ:

~~~java
public class Application {
    @NotBlank
    private String applicantName;

    @Email(groups = SubmitChecks.class)
    private String email;

    @NotNull(groups = SubmitChecks.class)
    private LocalDate acceptedTermsAt;
}
~~~

Khi validate theo Default, engine kiểm tra applicantName. Khi validate theo SubmitChecks, engine kiểm tra email và acceptedTermsAt. Nếu cần chạy cả hai tập, có thể truyền cả hai group hoặc định nghĩa một group sequence phù hợp.

### Group không phải là điều kiện if trong code

Group là metadata khai báo cho biết constraint thuộc tập kiểm tra nào. Ứng dụng chọn group khi gọi validator; engine tìm và chạy các constraint phù hợp.

Không nên dùng group để thay thế mọi logic nghiệp vụ. Nếu một quy tắc luôn phải đúng bất kể thao tác nào, hãy để nó ở Default hoặc một hợp đồng nền tảng luôn được gọi. Nếu chỉ một thao tác có điều kiện riêng, group có thể biểu đạt sự khác nhau đó.

### Ví dụ các nhóm theo giai đoạn

| Giai đoạn | Nhóm | Ví dụ điều kiện |
|---|---|---|
| Lưu nháp | DraftChecks | Tên đã nhập, dữ liệu có cấu trúc hợp lệ |
| Gửi hồ sơ | SubmitChecks | Email hợp lệ, chấp thuận điều khoản, địa chỉ đầy đủ |
| Duyệt | ApprovalChecks | Có mã xác minh, đáp ứng điều kiện phê duyệt |

Tên nhóm nên thể hiện mục đích nghiệp vụ hoặc giai đoạn sử dụng. Nếu nhóm được tạo theo từng endpoint tùy tiện, mô hình validation có thể trở nên khó hiểu và khó tái sử dụng.

## 5. Group sequence: điều khiển thứ tự giữa các giai đoạn

Truyền nhiều group trực tiếp không có nghĩa engine phải chạy chúng theo một thứ tự xác định. Nếu cần quy tắc “chỉ chạy kiểm tra nâng cao sau khi kiểm tra cơ bản không có lỗi”, hãy định nghĩa group sequence.

Ví dụ:

~~~java
public interface BasicChecks {}
public interface ConsistencyChecks {}
public interface ExternalReferenceChecks {}

@GroupSequence({
    BasicChecks.class,
    ConsistencyChecks.class,
    ExternalReferenceChecks.class
})
public interface CompleteChecks {}
~~~

Khi gọi:

~~~java
validator.validate(application, CompleteChecks.class);
~~~

validator chạy BasicChecks trước. Nếu nhóm này có violation, các nhóm sau trong sequence không được chạy. Nếu không có violation, engine tiếp tục ConsistencyChecks rồi ExternalReferenceChecks. Nếu một nhóm trong sequence có lỗi, các nhóm đứng sau nó bị bỏ qua.

### Group sequence không sắp thứ tự constraint trong cùng một group

Sequence chỉ điều khiển thứ tự giữa các group. Không nên dựa vào thứ tự thực thi của hai constraint cùng group để tạo phụ thuộc.

Ví dụ, nếu một validator cần một field đã được chuẩn hóa bởi validator khác, đó là thiết kế có vấn đề. Validation nên kiểm tra dữ liệu, không âm thầm biến đổi dữ liệu để validator tiếp theo phụ thuộc vào kết quả.

### Sequence và danh sách group trực tiếp khác nhau

~~~java
validator.validate(application,
    BasicChecks.class,
    ConsistencyChecks.class);
~~~

Lời gọi này yêu cầu cả hai nhóm nhưng không biểu đạt quy tắc short-circuit theo thứ tự như CompleteChecks. Nếu cần thứ tự và dừng khi một giai đoạn có lỗi, phải truyền group sequence.

### Redefine Default group sequence trên class

Một class có thể định nghĩa lại sequence cho nhóm Default bằng @GroupSequence đặt trên chính class. Khi làm vậy, sequence phải chứa class đó để đại diện cho nhóm Default của nó.

Ví dụ minh họa:

~~~java
@GroupSequence({
    Registration.class,
    AdvancedRegistrationChecks.class
})
public class Registration {
    @NotBlank
    private String name;
}
~~~

Đây là một cơ chế chuyên biệt và cần đọc kỹ quy tắc của Jakarta Bean Validation. Không được đặt một sequence tùy ý lên class rồi bỏ class đó khỏi danh sách; việc định nghĩa lại Default có quy tắc riêng và sequence không hợp lệ sẽ gây lỗi cấu hình validation.

## 6. Hợp thành constraint: nhiều điều kiện tạo thành một quy tắc

Một constraint có thể được định nghĩa bằng cách kết hợp các constraint khác trên cùng một phần tử. Đây là constraint composition.

Ví dụ mã xác nhận cần:

- không null;
- chỉ chứa chữ in hoa và chữ số;
- có độ dài từ 8 đến 12 ký tự.

Có thể tạo annotation riêng:

~~~java
@NotNull
@Pattern(regexp = "[A-Z0-9]+")
@Size(min = 8, max = 12)
@Constraint(validatedBy = {})
@Target({
    ElementType.FIELD,
    ElementType.METHOD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidReferenceCode {
    String message() default "Reference code is invalid";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

Mặc định, các composing constraints được kết hợp theo phép AND: tất cả điều kiện thành phần đều phải hợp lệ. Annotation ValidReferenceCode tạo một hợp đồng có tên nghiệp vụ thay vì lặp lại ba annotation ở nhiều nơi.

### Composition không phải cascade

Hai cơ chế giải quyết hai bài toán khác nhau:

| Cơ chế | Phạm vi | Cách hoạt động |
|---|---|---|
| Constraint composition | Cùng một phần tử hoặc đối tượng được constraint đánh dấu | Kết hợp nhiều điều kiện nhỏ thành một constraint |
| Cascade validation | Đối tượng được tham chiếu hoặc phần tử trong container | Đi sâu vào object graph và chạy constraint của đối tượng con |
| Validation group | Tập constraint được chọn | Chỉ chạy constraint thuộc group được yêu cầu |
| Group sequence | Thứ tự giữa các group | Chạy tuần tự và dừng các group sau nếu group hiện tại có lỗi |

Một class có thể dùng đồng thời cả bốn cơ chế: constraint composition trên field, @Valid trên object con, groups trên các constraint và sequence ở lời gọi validate.

### Report một violation tổng hợp

Mặc định, khi một composing constraint thất bại, validator có thể báo các violation thành phần. Nếu muốn API chỉ báo một lỗi ở mức constraint tổng hợp, có thể dùng **@ReportAsSingleViolation** trên annotation composition.

Ví dụ:

~~~java
@NotNull
@Pattern(regexp = "[A-Z0-9]+")
@Size(min = 8, max = 12)
@ReportAsSingleViolation
@Constraint(validatedBy = {})
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidReferenceCode {
    String message() default "Reference code is invalid";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

Khi đó, người dùng nhận thông báo tổng hợp của ValidReferenceCode thay vì chi tiết từng constraint con. Chọn cách báo lỗi theo nhu cầu:

- Báo chi tiết giúp người dùng biết điều kiện nào sai.
- Báo một lỗi tổng hợp giữ API gọn và tránh phơi bày quy tắc nội bộ.

### OR và phủ định toàn bộ: cần chú ý khả năng tương thích

Composition chuẩn của Jakarta Bean Validation mặc định dùng AND. Một số provider, chẳng hạn Hibernate Validator, cung cấp extension như **@ConstraintComposition** với OR hoặc ALL_FALSE để thay đổi phép kết hợp.

Ví dụ ý tưởng OR:

~~~java
@ConstraintComposition(CompositionType.OR)
@Email
@Pattern(regexp = "^[A-Z0-9-]+$")
@Constraint(validatedBy = {})
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface EmailOrReference {
    String message() default "Value must be an email or a reference";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

Đây là ví dụ dùng extension của provider, không phải annotation portable có sẵn trong mọi triển khai Jakarta Bean Validation. Nếu ứng dụng cần chạy trên nhiều provider, hãy kiểm tra extension đang dùng hoặc viết một custom ConstraintValidator thể hiện OR một cách tường minh. Các constraint định dạng như Email và Pattern thường xem null là hợp lệ; nếu giá trị bắt buộc, đặt thêm @NotNull riêng tại nơi sử dụng composition.

Ví dụ dùng composition trên một field bắt buộc:

~~~java
@NotNull
@EmailOrReference
private String contact;
~~~

## 7. Custom validator cho quy tắc hợp thành phức tạp

Khi điều kiện có quan hệ giữa nhiều field, cần gọi dịch vụ hoặc cần giải thích lỗi riêng, custom validator thường phù hợp hơn việc lồng nhiều annotation.

Ví dụ một hồ sơ phải có ít nhất một phương thức liên hệ:

~~~java
@AtLeastOneContact
public class ContactDetails {
    private String email;
    private String phone;
}
~~~

Validator:

~~~java
public class AtLeastOneContactValidator
        implements ConstraintValidator<AtLeastOneContact, ContactDetails> {

    @Override
    public boolean isValid(
            ContactDetails value,
            ConstraintValidatorContext context) {
        if (value == null) {
            return true;
        }

        boolean hasEmail = value.getEmail() != null
                && !value.getEmail().isBlank();
        boolean hasPhone = value.getPhone() != null
                && !value.getPhone().isBlank();

        return hasEmail || hasPhone;
    }
}
~~~

Các constraint @Email và @Pattern có thể tiếp tục kiểm tra định dạng riêng của email và phone. Class-level validator chỉ kiểm tra quan hệ “ít nhất một trường có giá trị”.

Không nên gọi dịch vụ bên ngoài hoặc thực hiện I/O không kiểm soát trong validator. Validation có thể chạy nhiều lần, trong nhiều luồng hoặc ở các giai đoạn khác nhau. Nếu cần kiểm tra dữ liệu tham chiếu bên ngoài, hãy xác định rõ chi phí, timeout, cache và cách xử lý khi dịch vụ không khả dụng; đôi khi kiểm tra đó nên nằm ở service/domain layer thay vì Bean Validation.

## 8. Group conversion khi cascade sang object con

Một object cha và object con có thể dùng những group khác nhau. Ví dụ, API validate Order theo SubmitChecks, nhưng Address lại tổ chức constraint theo AddressSubmissionChecks.

Jakarta Bean Validation hỗ trợ **@ConvertGroup** tại điểm cascade để ánh xạ group từ cha sang group dùng cho object con.

Ví dụ:

~~~java
public interface SubmitChecks {}
public interface AddressSubmissionChecks {}

public class Order {
    @NotNull(groups = SubmitChecks.class)
    private String orderNumber;

    @Valid
    @ConvertGroup(
        from = SubmitChecks.class,
        to = AddressSubmissionChecks.class
    )
    private Address shippingAddress;
}

public class Address {
    @NotBlank(groups = AddressSubmissionChecks.class)
    private String street;

    @NotBlank(groups = AddressSubmissionChecks.class)
    private String city;
}
~~~

Khi validate Order theo SubmitChecks, constraint trên orderNumber chạy trong group SubmitChecks. Khi cascade qua shippingAddress, group SubmitChecks được chuyển thành AddressSubmissionChecks cho object con.

Group conversion chỉ có ý nghĩa tại điểm cascade và cần có @Valid. Nó không đổi group cho các constraint đặt trực tiếp trên object cha.

### Vì sao cần conversion?

- Object con có thể được dùng ở nhiều ngữ cảnh.
- Mỗi ngữ cảnh có thể yêu cầu mức kiểm tra khác nhau.
- Không cần buộc class con biết tên group của mọi class cha.
- Có thể giữ hợp đồng validation của object con độc lập hơn.

Conversion cần được thiết kế rõ để tránh một group ở cha vô tình kích hoạt quá ít hoặc quá nhiều constraint ở con.

## 9. Kết hợp cascade, group và sequence trong một object graph

Hãy xét quy trình gửi đơn hàng:

1. Kiểm tra dữ liệu cơ bản của đơn hàng.
2. Kiểm tra tính nhất quán giữa các dòng hàng.
3. Kiểm tra địa chỉ và thông tin giao hàng.

Có thể khai báo:

~~~java
public interface BasicChecks {}
public interface ConsistencyChecks {}
public interface ShippingChecks {}

@GroupSequence({
    BasicChecks.class,
    ConsistencyChecks.class,
    ShippingChecks.class
})
public interface SubmitOrderChecks {}
~~~

Order:

~~~java
public interface AddressChecks {}

@ValidOrderTotals(groups = ConsistencyChecks.class)
public class Order {
    @NotBlank(groups = BasicChecks.class)
    private String orderNumber;

    @NotEmpty(groups = BasicChecks.class)
    private List<@NotNull @Valid LineItem> items;

    @NotNull(groups = BasicChecks.class)
    @Valid
    @ConvertGroup(
        from = ShippingChecks.class,
        to = AddressChecks.class
    )
    private Address shippingAddress;
}
~~~

Constraint class-level được đặt trực tiếp trên class để validator nhận toàn bộ Order và kiểm tra quan hệ giữa các field. Các constraint của LineItem cần thuộc BasicChecks nếu muốn chúng chạy ở giai đoạn đầu khi cascade từ Order theo group này. Ví dụ:

~~~java
public class LineItem {
    @NotBlank(groups = BasicChecks.class)
    private String productCode;

    @Min(value = 1, groups = BasicChecks.class)
    private int quantity;
}
~~~

~~~java
public class Address {
    @NotBlank(groups = AddressChecks.class)
    private String street;

    @NotBlank(groups = AddressChecks.class)
    private String city;
}
~~~

Khi chạy SubmitOrderChecks, engine:

- Chạy BasicChecks trên Order và cascade theo group tương ứng nếu có.
- Nếu không có lỗi, chạy ConsistencyChecks.
- Nếu không có lỗi, chạy ShippingChecks; tại quan hệ shippingAddress, group được chuyển thành AddressChecks.

Để AddressChecks có tác dụng, class Address phải khai báo các constraint thuộc nhóm đó và quan hệ phải được đánh dấu @Valid. Nếu thiếu @Valid, group conversion không tự kích hoạt cascade.

Các constraint thuộc Default không tự động được thêm vào sequence này. Nếu cần kiểm tra chúng, hãy đưa Default.class vào sequence hoặc thiết kế group conversion/nhóm cụ thể phù hợp; không nên giả định mọi lần cascade đều tự chạy cả Default lẫn group hiện tại.

Một điểm thiết kế quan trọng: group sequence chỉ điều khiển thứ tự giữa các giai đoạn. Nó không tự tạo ra quan hệ cha-con; @Valid mới làm điều đó.

## 10. Cross-field và cross-object constraints

Có những quy tắc không nằm gọn trong một field hoặc một object:

- Tổng tiền của Order phải bằng tổng các LineItem.
- Ngày giao dự kiến phải sau ngày đặt hàng.
- Địa chỉ giao hàng phải thuộc khu vực phục vụ của cửa hàng.
- Một sản phẩm chỉ được đặt nếu còn đủ tồn kho.

Có thể phân loại:

| Loại | Phạm vi | Ví dụ |
|---|---|---|
| Field constraint | Một field | quantity >= 1 |
| Class-level constraint | Nhiều field cùng object | startDate <= endDate |
| Cascaded constraint | Object con | Address.city không rỗng |
| Aggregate/domain invariant | Nhiều object hoặc dữ liệu bên ngoài | Tổng đơn hàng khớp các dòng hàng và tồn kho |

Jakarta Bean Validation phù hợp với validation cấu trúc và nhiều quy tắc trong object graph. Nhưng invariant cần truy vấn database, kiểm tra trạng thái tồn kho thay đổi liên tục hoặc phối hợp nhiều aggregate thường thuộc domain/service layer. Kết quả validation tại thời điểm T không bảo đảm điều kiện vẫn đúng tại thời điểm ghi dữ liệu T+1.

Ví dụ kiểm tra tồn kho ở thời điểm nhận request có thể thành công, nhưng một giao dịch khác tiêu thụ hàng trước khi đơn hàng được commit. Muốn bảo đảm invariant, cần transaction, locking, optimistic concurrency hoặc cơ chế reservation phù hợp. Annotation validation không thay thế tính nhất quán giao dịch.

## 11. Thứ tự kiểm tra, fail-fast và thu thập nhiều lỗi

Có hai nhu cầu phổ biến:

- Phát hiện một lỗi đầu tiên để dừng sớm.
- Thu thập tất cả lỗi hữu ích để người dùng sửa trong một lần.

Group sequence giải quyết thứ tự giữa các giai đoạn. Fail-fast là một chế độ của provider để dừng khi phát hiện violation đầu tiên. Hai cơ chế không giống nhau.

| Cơ chế | Phạm vi điều khiển | Hành vi |
|---|---|---|
| Nhiều group trong validate | Tập constraint cần chạy | Không bảo đảm thứ tự giữa các group |
| Group sequence | Thứ tự group | Dừng các group sau nếu group hiện tại có lỗi |
| Fail-fast mode | Số violation được báo trong một lần validate | Dừng khi phát hiện violation đầu tiên theo provider |
| Default validation | Constraint thuộc nhóm Default | Chạy tập mặc định |

Fail-fast thường là tính năng cấu hình của provider và có thể không portable giữa các triển khai. Nếu API cần trả toàn bộ lỗi để người dùng sửa form, không nên bật fail-fast một cách vô tình.

Ngay cả khi không bật fail-fast, thứ tự các violation trong cùng một group thường không nên được xem là thứ tự ổn định. Client nên xử lý danh sách lỗi theo property path và mã lỗi, không phụ thuộc thứ tự trả về.

## 12. Thiết kế thông báo lỗi cho object graph

Khi validation lồng nhau, đường dẫn lỗi giúp xác định chính xác dữ liệu sai:

~~~text
shippingAddress.postalCode
items[1].quantity
deliveryPoints[warehouse].city
~~~

Một API có thể chuẩn hóa violation thành cấu trúc:

~~~json
{
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "path": "items[1].quantity",
      "constraint": "Min",
      "message": "Quantity must be at least 1"
    },
    {
      "path": "shippingAddress.city",
      "constraint": "NotBlank",
      "message": "City is required"
    }
  ]
}
~~~

Thông tin nên đủ để client gắn lỗi vào field tương ứng. Không nên trả stack trace, dữ liệu nhạy cảm hoặc chi tiết triển khai validator.

Với constraint composition có @ReportAsSingleViolation, đường dẫn có thể trỏ tới field được đánh dấu và mã constraint tổng hợp. Với class-level constraint, đường dẫn có thể ở cấp object hoặc được tùy chỉnh thành property node nếu lỗi phù hợp với một field cụ thể.

## 13. Những lỗi thiết kế thường gặp

### Chỉ đặt @Valid mà quên @NotNull

Object con null sẽ không có nội dung để cascade. Nếu quan hệ bắt buộc, cần constraint yêu cầu giá trị tồn tại.

### Kiểm tra collection nhưng bỏ qua phần tử

@NotEmpty chỉ xác nhận collection có phần tử. Nó không tự xác nhận từng phần tử khác null hoặc hợp lệ. Cần container element constraints và cascade.

### Nhầm composition với group

Composition kết hợp nhiều constraint thành một constraint. Group chọn tập constraint cần chạy. Một constraint tổng hợp vẫn có thể thuộc một hoặc nhiều group.

### Nhầm group sequence với thứ tự annotation

Thứ tự khai báo field hoặc annotation không phải cơ chế điều phối validation. Dùng group sequence khi cần thứ tự giữa các giai đoạn.

### Dùng validator để sửa dữ liệu

Validator nên kiểm tra và báo vi phạm. Chuẩn hóa hoặc biến đổi dữ liệu nên nằm trong mapper, constructor, domain method hoặc pipeline xử lý riêng. Nếu validator vừa sửa vừa kiểm tra, kết quả phụ thuộc thứ tự và khó tái hiện.

### Đưa mọi quy tắc vào Bean Validation

Các điều kiện phụ thuộc transaction, trạng thái bên ngoài hoặc truy vấn tốn kém có thể cần service/domain logic. Validation annotation không phải nơi thay thế mọi invariant của hệ thống.

### Dùng extension mà quên tính portable

OR composition và một số tính năng nâng cao có thể là extension của provider. Nếu ứng dụng đổi provider, behavior có thể không còn. Ghi rõ dependency hoặc dùng custom validator portable.

### Tạo quá nhiều group

Group theo từng endpoint hoặc từng màn hình có thể làm mô hình khó bảo trì. Chỉ tạo group khi thực sự có tập quy tắc khác nhau; giữ các quy tắc bất biến cốt lõi trong nhóm luôn được chạy.

## 14. Kiểm thử nested validation và constraint composition

Kiểm thử cần xác nhận cả đường đi của object graph, tập group được chọn và phép kết hợp constraint.

### Ma trận kiểm thử cơ bản

| Trường hợp | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Object con hợp lệ | Address có đủ field | Cascade không phát sinh violation |
| Object con null, quan hệ bắt buộc | shippingAddress = null | @NotNull báo lỗi |
| Object con null, quan hệ tùy chọn | optionalAddress = null | Không có lỗi cascade nếu không có constraint bắt buộc |
| Collection rỗng | items = [] | @NotEmpty báo lỗi |
| Phần tử null | items chứa null | @NotNull trên element báo lỗi |
| Phần tử sai field | LineItem.quantity = 0 | Constraint của LineItem báo lỗi |
| Group cơ bản thất bại | Thiếu orderNumber | Sequence dừng trước group sau |
| Group cơ bản đạt | Dữ liệu nền hợp lệ | Sequence tiếp tục consistency checks |
| Group conversion | Cha dùng SubmitChecks, con nhận AddressChecks | Constraint đúng group ở con được chạy |
| Composition AND | Một thành phần không đạt | Constraint tổng hợp thất bại |
| Report single violation | Composition có @ReportAsSingleViolation | Kết quả hiển thị lỗi tổng hợp theo cấu hình |
| Cross-field | startDate sau endDate | Class-level constraint báo lỗi |

### Kiểm thử đường dẫn lỗi

Không chỉ kiểm tra số lượng violation. Hãy xác nhận:

- Property path chỉ đúng field hoặc phần tử.
- Index collection tương ứng với phần tử sai.
- Group và constraint được mong đợi đã chạy.
- Thông báo lỗi không làm lộ dữ liệu nhạy cảm.
- API mapping giữ được mã lỗi ổn định.

### Kiểm thử với provider thật

Nếu dùng extension như OR composition hoặc fail-fast, cần có integration test chạy với provider thực tế và cấu hình tương ứng. Unit test cho custom validator không đủ để xác nhận metadata annotation, group conversion hoặc cascade hoạt động đúng.

Nên kiểm tra cả:

- Phiên bản Jakarta Bean Validation API.
- Provider được cài đặt.
- Value extractor cho container tùy chỉnh.
- Cấu hình fail-fast nếu sử dụng.
- Cách framework tích hợp validation ở controller, service hoặc persistence boundary.

## 15. Quy trình thiết kế validation cho một aggregate

Khi xây dựng validation cho một mô hình nhiều lớp, có thể đi theo trình tự:

1. Vẽ object graph và xác định quan hệ bắt buộc/tùy chọn.
2. Đặt constraint đơn giản tại field tương ứng.
3. Dùng @NotNull hoặc constraint tương đương cho quan hệ bắt buộc.
4. Dùng @Valid tại quan hệ cần cascade.
5. Với collection, kiểm tra cả container, từng phần tử và object graph của phần tử.
6. Đặt cross-field constraint ở cấp class.
7. Tách các tập kiểm tra theo mục đích thực sự khác nhau bằng group.
8. Dùng group sequence nếu cần các giai đoạn có short-circuit.
9. Dùng group conversion khi object con có hợp đồng group riêng.
10. Dùng composition để tái sử dụng nhóm điều kiện có cùng ý nghĩa.
11. Đưa invariant phụ thuộc transaction hoặc hệ thống ngoài về domain/service layer.
12. Kiểm thử cả violation, đường dẫn lỗi, group và provider behavior.

Sơ đồ tổng quát:

~~~text
Validate Order
      |
      v
Order constraints
      |
      +------ @Valid ------> Customer constraints
      |
      +------ @Valid ------> Address constraints
      |                         |
      |                         +--> Group conversion (nếu khai báo)
      |
      +------ @Valid ------> List<LineItem>
                                |
                                +--> Element constraints
                                |
                                +--> LineItem constraints
      |
      v
Collect violations / apply group sequence rules
      |
      v
Validation result
~~~

## Kết luận

Nested validation mở rộng việc kiểm tra từ một object sang toàn bộ object graph thông qua cascade, thường được kích hoạt bằng @Valid. Constraint composition kết hợp nhiều điều kiện nhỏ thành một quy tắc có tên; mặc định composition của Jakarta Bean Validation dùng AND, còn OR/ALL_FALSE có thể phụ thuộc extension của provider. Validation groups chọn tập quy tắc, group sequence điều khiển thứ tự giữa các giai đoạn và group conversion ánh xạ nhóm khi cascade sang object con. Hãy phân biệt rõ các cơ chế này, kết hợp constraint ở field với class-level invariant, kiểm tra cả collection lẫn phần tử và giữ quy tắc phụ thuộc transaction ở đúng tầng. Khi đó, hợp đồng dữ liệu có thể được mô tả theo cấu trúc, tái sử dụng và kiểm thử một cách nhất quán.
