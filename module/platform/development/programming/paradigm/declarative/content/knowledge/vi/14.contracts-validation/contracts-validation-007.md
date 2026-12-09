# Validation group và lựa chọn tập điều kiện theo ca sử dụng

Trong **Declarative Programming (lập trình khai báo)**, hợp đồng dữ liệu mô tả điều kiện mà một giá trị hoặc đối tượng phải thỏa mãn. Bộ kiểm tra (validation engine) đánh giá các điều kiện đó và trả về kết quả, thay vì để mỗi nơi trong ứng dụng tự viết lại các câu lệnh kiểm tra. Tuy nhiên, một đối tượng có thể đi qua nhiều ca sử dụng khác nhau: tạo mới, cập nhật, gửi duyệt, xuất bản, nhập dữ liệu hoặc chuyển trạng thái. Mỗi ca sử dụng có thể yêu cầu một tập điều kiện khác nhau.

**Validation group** là cơ chế của Jakarta Bean Validation để gom các constraint vào những nhóm có tên. Khi gọi validator, ứng dụng chọn một hoặc nhiều nhóm phù hợp với thao tác hiện tại. Nhờ đó, cùng một mô hình dữ liệu có thể được kiểm tra theo các hợp đồng khác nhau mà không phải chạy tất cả điều kiện trong mọi tình huống.

Ví dụ, một bài viết có thể cần:

- Khi tạo mới: không được gửi ID, tiêu đề và nội dung phải có giá trị.
- Khi cập nhật: phải có ID để xác định bài viết; các điều kiện cơ bản vẫn áp dụng.
- Khi xuất bản: ngoài điều kiện cơ bản, bài viết phải được duyệt và có thời điểm xuất bản hợp lệ.

~~~mermaid
flowchart TD
    A[Article command] --> B{Ca sử dụng}
    B -->|Create| C[OnCreate]
    B -->|Update| D[OnUpdate]
    B -->|Publish| E[PublishChecks]
    C --> F[Validation engine]
    D --> F
    E --> F
    F --> G[Kết quả: violations hoặc hợp lệ]
~~~

Validation group chỉ lựa chọn **tập constraint cần đánh giá**. Nó không tự thực hiện thao tác tạo, cập nhật hay xuất bản; cũng không thay thế kiểm tra quyền truy cập, kiểm tra trạng thái trong database hoặc xử lý nghiệp vụ.

## 1. Constraint và group trong Jakarta Bean Validation

Jakarta Bean Validation định nghĩa một API chuẩn để khai báo và thực thi các constraint trên bean, property, method parameter, return value và phần tử collection. Các implementation phổ biến gồm Hibernate Validator. Trong ứng dụng mới dùng package jakarta.validation; ứng dụng cũ có thể dùng javax.validation. Hai namespace này thuộc các thế hệ API khác nhau, không nên trộn annotation và provider giữa chúng.

Một constraint thường được khai báo bằng annotation:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class UserInput {
    @NotBlank
    @Size(max = 80)
    private String displayName;
}
~~~

Khi không chỉ định groups, constraint thuộc nhóm mặc định Default. Vì vậy, lệnh:

~~~java
validator.validate(input);
~~~

tương đương việc validate theo Default.

Một constraint có thể được gán vào một hay nhiều nhóm:

~~~java
@NotNull(groups = OnUpdate.class)
private Long id;
~~~

Constraint này chỉ được đánh giá khi OnUpdate được chọn, hoặc khi một nhóm được chọn kế thừa nhóm chứa constraint đó.

### Những constraint thường gặp

| Constraint | Điều kiện | Lưu ý về null |
|---|---|---|
| @NotNull | Giá trị không được null | Dùng khi null không hợp lệ |
| @NotEmpty | Không null và không rỗng theo kiểu được hỗ trợ | Hợp lệ với chuỗi/list/map có ít nhất một phần tử |
| @NotBlank | Chuỗi không null và có ít nhất một ký tự không phải whitespace | Chỉ áp dụng cho CharSequence |
| @Size | Độ dài/kích thước nằm trong giới hạn | Thường xem null là hợp lệ |
| @Pattern | Chuỗi khớp regex | Null thường hợp lệ |
| @Positive | Số lớn hơn 0 | Null thường hợp lệ |
| @Past, @Future | Thời điểm nằm trước/sau hiện tại | Null thường hợp lệ |

Nhiều constraint kiểm tra nội dung nhưng không tự yêu cầu giá trị khác null. Ví dụ, nếu trường vừa bắt buộc vừa phải có tối đa 80 ký tự, thường cần kết hợp @NotBlank và @Size(max = 80). Không nên giả định @Size hoặc @Pattern tự từ chối null.

## 2. Đặt tên group theo ca sử dụng

Group thường được khai báo bằng interface rỗng. Tên group nên thể hiện **lý do validate** hoặc thao tác đang thực hiện:

Ví dụ dưới đây minh họa cách đặt tên. Nếu một use case cũng phải chạy các constraint Default, group tương ứng có thể kế thừa Default như phần tiếp theo.

~~~java
public interface OnCreate {}
public interface OnUpdate {}
public interface OnPublish {}
public interface OnImport {}
~~~

Một constraint có thể thuộc nhiều group:

~~~java
@NotBlank(groups = {OnCreate.class, OnUpdate.class})
private String title;
~~~

Nhưng nếu điều kiện áp dụng cho hầu hết các ca sử dụng, đặt nó ở Default thường gọn hơn. Sau đó, group theo use case chỉ bổ sung những điều kiện riêng.

| Ca sử dụng | Điều kiện thường gặp |
|---|---|
| Create | Không nhận ID do server sinh; trường bắt buộc phải có |
| Update | Có ID hoặc version để xác định bản ghi; kiểm tra dữ liệu được phép sửa |
| Patch | Chỉ kiểm tra trường được gửi, sau đó kiểm tra invariant của đối tượng sau khi merge |
| Publish | Nội dung hoàn chỉnh, trạng thái đã được duyệt, thời điểm xuất bản hợp lệ |
| Import | Định dạng nguồn, mã tham chiếu và các điều kiện đặc thù của dữ liệu nhập |

Không nên tạo group cho mọi biến thể nhỏ nếu các constraint không thực sự khác nhau. Quá nhiều group làm hợp đồng khó hiểu và khiến việc chọn group trở thành một dạng cấu hình phức tạp.

## 3. Nhóm mặc định và group kế thừa

Mọi constraint không chỉ định groups đều thuộc jakarta.validation.groups.Default. Nếu một group interface kế thừa Default, khi validate group đó, các constraint thuộc Default cũng được áp dụng.

Ví dụ:

~~~java
import jakarta.validation.groups.Default;

public interface OnCreate extends Default {}
public interface OnUpdate extends Default {}
~~~

Khai báo constraint:

~~~java
public class ArticleCommand {
    @NotBlank
    private String title;

    @Null(groups = OnCreate.class)
    @NotNull(groups = OnUpdate.class)
    private Long id;
}
~~~

Khi gọi:

~~~java
validator.validate(command, OnCreate.class);
~~~

validator đánh giá các constraint thuộc Default cùng các constraint thuộc OnCreate. Vì OnCreate kế thừa Default, tiêu đề vẫn được kiểm tra, còn ID phải null khi tạo mới.

Tương tự:

~~~java
validator.validate(command, OnUpdate.class);
~~~

Lệnh này đánh giá constraint Default và OnUpdate, nên title vẫn bắt buộc và ID phải khác null.

Nếu group không kế thừa Default, chọn group đó **không tự động chạy** các constraint mặc định. Khi đó, có thể truyền nhiều group cùng lúc:

~~~java
validator.validate(command, Default.class, OnPublish.class);
~~~

Hoặc định nghĩa một group sequence nếu cần thứ tự kiểm tra. Cần chọn một cách nhất quán để không vô tình bỏ qua các constraint cơ bản.

### Kế thừa group khác với group sequence

Hai cơ chế này giải quyết hai nhu cầu khác nhau:

- **Group inheritance:** group con bao gồm constraint của group cha. Đây là quan hệ thành viên, không quy định thứ tự thực thi.
- **Group sequence:** quy định thứ tự đánh giá các group; nếu group trước có violation, các group sau trong sequence không được chạy.

Không nên dùng kế thừa group để giả định thứ tự validation. Nếu thứ tự có ý nghĩa, dùng @GroupSequence.

## 4. Ví dụ: cùng một Article cho create, update và publish

Ta định nghĩa các group:

~~~java
import jakarta.validation.groups.Default;

public interface OnCreate extends Default {}
public interface OnUpdate extends Default {}
public interface OnPublish {}
~~~

Mô hình đầu vào:

~~~java
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Null;
import jakarta.validation.constraints.Size;
import java.time.Instant;

public class ArticleCommand {
    @Null(groups = OnCreate.class)
    @NotNull(groups = OnUpdate.class)
    private Long id;

    @NotBlank
    @Size(max = 120)
    private String title;

    @NotBlank
    private String body;

    @NotNull(groups = OnPublish.class)
    private Instant publicationTime;

    @AssertTrue(groups = OnPublish.class)
    public boolean isReadyToPublish() {
        return statusApproved && body != null && !body.isBlank();
    }

    private boolean statusApproved;

    // Getter/setter được lược bỏ để tập trung vào validation.
}
~~~

Các điều kiện có ý nghĩa:

- title và body thuộc Default, nên áp dụng trong cả create và update vì hai group đó kế thừa Default.
- ID phải null trong OnCreate, nhưng bắt buộc khác null trong OnUpdate.
- publicationTime và điều kiện isReadyToPublish chỉ được đánh giá khi chọn OnPublish.

Lựa chọn group tại điểm xử lý:

~~~java
Set<ConstraintViolation<ArticleCommand>> createErrors =
    validator.validate(command, OnCreate.class);

Set<ConstraintViolation<ArticleCommand>> updateErrors =
    validator.validate(command, OnUpdate.class);

Set<ConstraintViolation<ArticleCommand>> publishErrors =
    validator.validate(command, Default.class, OnPublish.class);
~~~

Đây là ví dụ minh họa. Trong ứng dụng thật, trạng thái đã duyệt nên được lấy từ nguồn dữ liệu có thẩm quyền, không nên tin một boolean do client tự gửi. Validation group không phải cơ chế bảo vệ dữ liệu hoặc phân quyền.

## 5. Chọn group ở ranh giới của use case

Một nguyên tắc dễ bảo trì là để controller hoặc application service chọn group dựa trên thao tác đã xác định. Không nên để client gửi tên group tùy ý trong payload rồi server thực thi trực tiếp, vì như vậy client có thể bỏ qua những điều kiện mà server yêu cầu.

Ví dụ với service:

~~~java
public Article create(ArticleCommand command) {
    validate(command, OnCreate.class);
    return articleRepository.create(command);
}

public Article update(ArticleCommand command) {
    validate(command, OnUpdate.class);
    return articleRepository.update(command);
}

private void validate(
    ArticleCommand command,
    Class<?> group
) {
    Set<ConstraintViolation<ArticleCommand>> violations =
        validator.validate(command, group);

    if (!violations.isEmpty()) {
        throw new ConstraintViolationException(violations);
    }
}
~~~

Đoạn code rút gọn để thể hiện cách chọn group; một triển khai tổng quát có thể nhận Class<?>... groups và chuẩn hóa lỗi theo hợp đồng API.

### Với Spring

Trong ứng dụng Spring tích hợp Bean Validation, @Validated có thể chỉ định group ở điểm nhận request:

~~~java
@PostMapping("/articles")
public Article create(
    @RequestBody @Validated(OnCreate.class) ArticleCommand command
) {
    return articleService.create(command);
}
~~~

@Valid thường dùng để kích hoạt validation và cascade theo nhóm mặc định; @Validated của Spring hỗ trợ khai báo group ở một số điểm tích hợp. Cách kích hoạt cụ thể phụ thuộc phiên bản Spring, vị trí annotation và cấu hình method validation. Nếu cần kiểm soát rõ ràng giữa nhiều use case, có thể gọi Validator trong application service.

### Method validation

Jakarta Bean Validation còn có ExecutableValidator để kiểm tra tham số và giá trị trả về của method/constructor. Các group cũng có thể được truyền khi validate method parameters hoặc return value. Điều này hữu ích khi hợp đồng nằm ở API service method thay vì chỉ ở DTO. Framework có thể cung cấp tích hợp tự động, nhưng cần xác nhận proxy/interceptor thực sự đang bật.

## 6. Group sequence: kiểm tra theo thứ tự và dừng sớm

Có những tình huống cần chạy các bước kiểm tra theo thứ tự. Ví dụ:

1. Kiểm tra dữ liệu cơ bản.
2. Chỉ khi dữ liệu cơ bản hợp lệ mới chạy các kiểm tra tốn kém hơn hoặc phụ thuộc vào trạng thái nghiệp vụ.

@GroupSequence định nghĩa thứ tự đó:

~~~java
import jakarta.validation.GroupSequence;
import jakarta.validation.groups.Default;

@GroupSequence({
    Default.class,
    OnPublish.class
})
public interface PublishChecks {}
~~~

Khi validate:

~~~java
Set<ConstraintViolation<ArticleCommand>> errors =
    validator.validate(command, PublishChecks.class);
~~~

Validator đánh giá Default trước. Nếu có ít nhất một violation trong nhóm này, OnPublish sẽ không được đánh giá. Nếu nhóm đầu không có lỗi, validator mới chạy các constraint của OnPublish.

Group sequence giúp:

- Tránh chạy kiểm tra sau khi dữ liệu cơ bản đã không hợp lệ.
- Làm rõ thứ tự trong hợp đồng validation.
- Giảm một số thao tác tốn kém nếu được triển khai trong custom validator.

Tuy nhiên, không nên dùng sequence chỉ để mong các constraint được báo lỗi theo thứ tự đẹp hơn. Việc dừng sớm có nghĩa người dùng có thể phải sửa lỗi ở bước trước rồi mới thấy lỗi ở bước sau. Hãy chọn dựa trên yêu cầu nghiệp vụ và chi phí thực thi.

### Gọi nhiều group cùng lúc không tạo sequence

~~~java
validator.validate(command, Default.class, OnPublish.class);
~~~

Lệnh này yêu cầu validate cả hai group, nhưng không quy định thứ tự giữa chúng. Nếu cần bảo đảm Default chạy trước và có lỗi thì dừng trước OnPublish, phải dùng group sequence.

### Quy tắc tránh vòng lặp sequence

Group sequence không được tham chiếu vòng lại chính nó qua các group hoặc sequence khác. Sequence lồng nhau có thể được mở rộng theo định nghĩa của Bean Validation, nhưng cấu trúc chu kỳ là không hợp lệ và có thể dẫn tới GroupDefinitionException. Hãy giữ đồ thị sequence đơn giản và kiểm thử cấu hình group khi khởi động ứng dụng.

## 7. Redefine Default group sequence cho một class

Ngoài sequence interface riêng, một class có thể định nghĩa lại sequence của chính nhóm Default bằng @GroupSequence đặt trên class. Khi làm vậy, sequence bắt buộc phải chứa chính class đó để đại diện cho các constraint mặc định của class:

~~~java
@GroupSequence({
    Booking.class,
    BookingChecks.class
})
public class Booking {
    @NotNull
    private String customerId;

    @AssertTrue(groups = BookingChecks.class)
    private boolean capacityAvailable;
}
~~~

Nhóm bổ sung được khai báo riêng:

~~~java
public interface BookingChecks {}
~~~

Ở đây, Booking.class trong sequence đại diện cho phần constraint mặc định của class; BookingChecks là nhóm bổ sung. Khi validate Default trên Booking, provider áp dụng sequence được định nghĩa cho class.

Đây là kỹ thuật nâng cao. Nếu quên đưa class vào sequence hoặc đưa nhầm Default.class theo cách tạo chu kỳ, định nghĩa có thể không hợp lệ. Với nhiều use case độc lập, sequence interface riêng thường dễ đọc và ít gây bất ngờ hơn.

## 8. Cascade validation và group conversion

Một object có thể chứa object khác. Annotation @Valid yêu cầu validator tiếp tục kiểm tra object lồng nhau. Theo mặc định, group đang được validate trên object cha sẽ được truyền sang object con.

~~~java
public class CustomerCommand {
    @NotBlank
    private String name;

    @Valid
    private Address address;
}

public class Address {
    @NotBlank
    private String street;
    @NotBlank
    private String city;
}
~~~

Khi validate CustomerCommand theo Default, validator cũng kiểm tra các constraint Default của Address.

Nếu object con có một hợp đồng khác với object cha, có thể dùng @ConvertGroup để chuyển group khi cascade:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.groups.ConvertGroup;
import jakarta.validation.groups.Default;

public interface AddressChecks {}

public class Address {
    @NotBlank(groups = AddressChecks.class)
    private String street;

    @NotBlank(groups = AddressChecks.class)
    private String city;
}

public class CustomerCommand {
    @Valid
    @ConvertGroup(
        from = Default.class,
        to = AddressChecks.class
    )
    private Address address;
}
~~~

Trong ví dụ, khi cha được validate theo Default, group truyền xuống Address được chuyển thành AddressChecks. Có thể dùng @ConvertGroup.List khi cần nhiều ánh xạ. Group conversion chỉ có tác dụng tại điểm cascade có @Valid; nó không phải cơ chế đổi group toàn cục.

Hãy xác định rõ group nào được truyền xuống và group nào được chuyển đổi. Nếu cha được validate bằng OnCreate nhưng chỉ khai báo conversion từ Default, mapping đó không tự động chuyển OnCreate; muốn chuyển group create, cần ánh xạ tương ứng hoặc thiết kế group inheritance phù hợp.

### Cascade trên collection và container element

@Valid có thể đặt trên phần tử collection để kiểm tra từng object con:

~~~java
public class OrderCommand {
    @NotEmpty
    private List<@Valid OrderLine> lines;
}
~~~

Các constraint đặt trên container element cũng có thể chỉ định group:

~~~java
public class OrderCommand {
    private List<@NotBlank(groups = OnCreate.class) String> tags;
}
~~~

Khi dùng container element constraints, cần kiểm tra phiên bản Jakarta Bean Validation và provider hỗ trợ. Với các kiểu generic lồng nhau, hãy kiểm thử cả trường hợp collection null, rỗng và có phần tử không hợp lệ.

## 9. Cross-field validation và custom constraint

Một số quy tắc liên quan nhiều trường không thể diễn đạt bằng annotation trên một property riêng lẻ. Ví dụ:

- startDate phải trước endDate.
- discount chỉ được dùng khi couponCode hiện diện.
- Trạng thái APPROVED yêu cầu có reviewerId.

Có thể dùng class-level constraint và gán nó vào group phù hợp:

~~~java
@ValidDateRange(groups = OnCreate.class)
public class BookingCommand {
    private LocalDate startDate;
    private LocalDate endDate;
}
~~~

Annotation ValidDateRange cần được định nghĩa với @Constraint và một ConstraintValidator<ValidDateRange, BookingCommand>. Validator đọc cả hai trường và trả kết quả hợp lệ/không hợp lệ. Nếu quy tắc chỉ áp dụng khi tạo mới, gán groups = OnCreate.class; nếu áp dụng ở mọi nơi, để mặc định là Default.

Với custom constraint, nên:

- Xử lý null theo chính sách rõ ràng; đừng để null gây NullPointerException.
- Trả violation có property path và message template hữu ích.
- Không thực hiện side effect như ghi database hoặc gửi request bên ngoài.
- Tránh truy vấn database cho từng field nếu có thể kiểm tra ở application/domain service một cách nhất quán hơn.
- Giữ validator thread-safe; provider có thể tái sử dụng instance validator.

Validation là bước kiểm tra hợp đồng. Những quy tắc phụ thuộc trạng thái mới nhất trong database, quyền của người dùng hoặc cạnh tranh đồng thời thường cần được xác nhận lại trong service/transaction, vì kết quả validation có thể lỗi thời trước khi ghi dữ liệu.

## 10. Lựa chọn group cho từng loại thao tác

### Create

Khi tạo mới, một số trường do server sinh ra phải vắng mặt hoặc không được client điều khiển. Dùng @Null(groups = OnCreate.class) cho trường ID là một ví dụ. Các trường bắt buộc và định dạng cơ bản có thể thuộc Default, rồi OnCreate kế thừa Default.

### Update

Khi cập nhật toàn bộ, ID hoặc version có thể bắt buộc để xác định tài nguyên và kiểm soát optimistic locking. Tuy nhiên, validation group không tự xác nhận tài nguyên tồn tại; service vẫn phải truy vấn và kiểm tra version khi ghi.

### Patch

PATCH thường có ý nghĩa chỉ cập nhật các trường được gửi. DTO PATCH cần giữ thông tin presence để phân biệt absent, null, empty và giá trị cụ thể. Không nên áp dụng máy móc toàn bộ constraint của DTO create lên một payload PATCH, vì payload một phần có thể thiếu các trường bắt buộc của tài nguyên hoàn chỉnh.

Một cách làm phổ biến:

1. Validate kiểu và cú pháp của các trường thực sự có trong patch.
2. Áp dụng patch vào bản hiện tại theo semantics đã định nghĩa.
3. Validate invariant trên trạng thái kết quả sau merge.
4. Trong transaction, kiểm tra lại quyền và điều kiện cạnh tranh trước khi lưu.

Group có thể giúp chọn constraint ở bước 1 và 3, nhưng không thay thế cơ chế presence hoặc semantics của PATCH.

### Publish / approve

Một lệnh xuất bản thường yêu cầu thêm điều kiện nghiệp vụ: nội dung phải đầy đủ, trạng thái đã được duyệt, thời điểm hợp lệ. Group riêng như OnPublish làm rõ những constraint này và tránh áp dụng chúng khi người dùng chỉ đang lưu bản nháp.

Tuy nhiên, việc người dùng có quyền xuất bản hay không là authorization. Không được xem việc OnPublish validation thành công là bằng chứng người dùng có quyền thực hiện thao tác.

### Import

Dữ liệu nhập từ file có thể cần group riêng để kiểm tra mã ngoài, trường bắt buộc của nguồn, quy tắc mapping và định dạng. Sau khi import, domain invariant vẫn phải được bảo vệ như khi tạo dữ liệu qua API thông thường.

## 11. Group không thay thế domain model hoặc authorization

Validation group là cách chọn constraint, không phải mô hình trạng thái của đối tượng. Tránh dùng group như một workflow engine:

- OnCreate không có nghĩa đối tượng chắc chắn được tạo.
- OnApprove không có nghĩa người gọi đã được cấp quyền duyệt.
- OnDelete không xác nhận rằng xóa là an toàn hoặc đã hoàn tất.
- OnPublish không thay thế kiểm tra trạng thái hiện tại và điều kiện đồng thời.

Những điều kiện thuộc domain cần được bảo vệ trong domain model hoặc application service. Những điều kiện về quyền cần được kiểm tra bằng authorization. Những ràng buộc cuối cùng về dữ liệu nên được bảo vệ thêm ở database khi phù hợp.

Một request có thể vượt qua Bean Validation nhưng thất bại vì:

- Bản ghi tham chiếu không tồn tại.
- Người dùng không có quyền.
- Version đã thay đổi.
- Trạng thái nghiệp vụ không còn cho phép thao tác.
- Unique constraint bị vi phạm do request đồng thời.

Đó không phải là lý do để nhồi mọi quy tắc vào custom validator; cần đặt mỗi quy tắc ở tầng có đủ thông tin và có thể bảo đảm tính đúng đắn.

## 12. Group selection và lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Group use case không kế thừa Default nhưng quên chọn Default | Constraint cơ bản không chạy | Kế thừa Default hoặc truyền cả hai group |
| Nghĩ group inheritance tạo thứ tự | Các constraint có thể chạy theo thứ tự không xác định | Dùng group sequence nếu cần short-circuit |
| Gọi nhiều group và mong group đầu chạy trước | Không có bảo đảm thứ tự | Dùng @GroupSequence |
| Dùng @Valid nhưng không hiểu group propagation | Constraint lồng nhau có thể không được chọn như mong muốn | Kiểm tra group truyền xuống và dùng @ConvertGroup |
| Dùng group để biểu diễn quyền | Có thể tạo lỗ hổng authorization | Kiểm tra quyền ở security/application layer |
| Dùng DTO PATCH giống DTO create | Payload một phần bị từ chối hoặc dữ liệu bị xóa nhầm | Giữ presence, validate patch rồi validate trạng thái sau merge |
| Đặt constraint tốn kém vào mọi group | Tăng độ trễ không cần thiết | Chọn group phù hợp, tránh side effect trong validator |
| Để client tự chọn group | Client có thể bỏ qua hợp đồng bắt buộc | Server chọn group theo endpoint/use case |
| Quên kiểm tra group sequence khi khởi động | Có thể gặp lỗi định nghĩa group lúc runtime | Kiểm thử và khởi tạo validator sớm |

### Null và group là hai trục khác nhau

Group quyết định **khi nào** constraint được chạy. Constraint quyết định **điều kiện nào** phải đúng. Ví dụ, @NotNull(groups = OnUpdate.class) nghĩa là trường không được null khi kiểm tra theo OnUpdate; nó không có nghĩa mọi trường thuộc OnUpdate đều không được null.

Một field có thể:

- Không có constraint ở group đang chọn.
- Có constraint @NotNull ở group đang chọn.
- Có constraint khác như @Size chấp nhận null.
- Được kiểm tra qua custom class-level constraint.

Hãy xem cả group membership và semantics của từng constraint khi đọc kết quả.

## 13. Kiểm thử validation group

Một bộ test tốt cần xác nhận cả việc constraint chạy và việc constraint không chạy trong group khác.

Ví dụ với ArticleCommand:

~~~java
@Test
void createRejectsClientSuppliedId() {
    ArticleCommand command = validCommand();
    command.setId(10L);

    Set<ConstraintViolation<ArticleCommand>> errors =
        validator.validate(command, OnCreate.class);

    assertTrue(errors.stream()
        .anyMatch(error -> error.getPropertyPath().toString().equals("id")));
}

@Test
void updateRequiresId() {
    ArticleCommand command = validCommand();
    command.setId(null);

    Set<ConstraintViolation<ArticleCommand>> errors =
        validator.validate(command, OnUpdate.class);

    assertTrue(errors.stream()
        .anyMatch(error -> error.getPropertyPath().toString().equals("id")));
}

@Test
void draftDoesNotRequirePublicationTime() {
    ArticleCommand command = validCommand();
    command.setPublicationTime(null);

    Set<ConstraintViolation<ArticleCommand>> errors =
        validator.validate(command, OnCreate.class);

    assertTrue(errors.isEmpty());
}
~~~

Đây là mã minh họa; cần bổ sung import, factory và fixture phù hợp với dự án. Các test quan trọng nên bao gồm:

1. **Group isolation:** constraint của OnCreate không vô tình chạy ở OnUpdate nếu không được kế thừa.
2. **Default inclusion:** group kế thừa Default thực sự chạy constraint cơ bản.
3. **Group sequence:** group sau không chạy khi group trước có violation.
4. **Cascade:** object con được validate theo group mong muốn.
5. **Group conversion:** group được chuyển đúng tại điểm @Valid.
6. **Cross-field constraint:** các tổ hợp trường hợp lệ/không hợp lệ được kiểm tra.
7. **Null/empty cases:** kiểm tra null, chuỗi rỗng, whitespace, collection rỗng và giá trị cụ thể.
8. **Use-case boundary:** endpoint/service chọn đúng group cho từng thao tác.

Không nên assert thứ tự các violation trong Set<ConstraintViolation<?>> khi không có group sequence quy định thứ tự. Thứ tự duyệt kết quả thông thường không phải hợp đồng ổn định.

## 14. Tổ chức group để dễ bảo trì

Khi số lượng use case tăng, có thể áp dụng một số quy tắc:

- Đặt group interface ở package gần DTO hoặc hợp đồng API sử dụng chúng.
- Dùng tên thể hiện thao tác, ví dụ OnCreate, OnUpdate, OnPublish.
- Để constraint dùng chung trong Default nếu phù hợp.
- Tránh tạo group chỉ để phân loại thông báo lỗi; message template và error code có thể giải quyết việc đó.
- Không tạo một group tổng hợp quá rộng khiến các endpoint vô tình chạy thêm constraint không cần thiết.
- Dùng group sequence cho thứ tự, không dùng thứ tự khai báo annotation để suy luận.
- Giữ custom validator thuần, nhanh và không có side effect.

### Khi nào nên dùng DTO riêng?

Nếu create, update và publish có cấu trúc dữ liệu khác nhau đáng kể, dùng DTO riêng có thể rõ ràng hơn một DTO lớn với nhiều group:

| DTO | Hợp đồng |
|---|---|
| CreateArticleRequest | Trường client được phép gửi khi tạo |
| UpdateArticleRequest | ID/version và các trường cập nhật |
| PublishArticleRequest | Thông tin cần thiết để xuất bản |

Validation group hữu ích khi các cấu trúc gần giống nhau và phần lớn constraint được dùng chung. DTO riêng phù hợp khi payload, quyền sở hữu trường hoặc semantics cập nhật khác biệt lớn. Hai kỹ thuật có thể kết hợp.

## 15. Validation group trong bức tranh lập trình khai báo

Validation group là một cách mô tả tập điều kiện cần thỏa cho một ngữ cảnh. Nó có điểm chung với các mô hình khai báo khác: người viết chỉ rõ điều kiện, còn engine đánh giá. Tuy vậy, mỗi công cụ có phạm vi và thời điểm áp dụng khác nhau:

| Cách tiếp cận | Điều kiện được mô tả | Phạm vi đánh giá |
|---|---|---|
| Bean Validation group | Constraint của một bean theo use case | Ở ranh giới API/service hoặc khi validate bean |
| SQL CHECK/NOT NULL | Ràng buộc dữ liệu phải giữ trong bảng | Khi database thực hiện thao tác dữ liệu |
| Java if/else | Điều kiện và nhánh xử lý cụ thể | Theo luồng lệnh của chương trình |
| Logic/constraint solver | Quan hệ và điều kiện giữa biến/giá trị | Khi truy vấn hoặc giải bài toán |
| DSL nghiệp vụ | Quy tắc của một miền cụ thể | Theo interpreter/compiler của DSL |

Một constraint như “capacity phải lớn hơn 0” có thể được kiểm tra ở Bean Validation để trả lỗi thân thiện trước khi xử lý, đồng thời được bảo vệ bằng CHECK constraint trong database để duy trì tính toàn vẹn khi dữ liệu đến từ nhiều ứng dụng. Hai lớp có mục tiêu khác nhau và bổ sung cho nhau.

Trong SQL, một CHECK condition có kết quả UNKNOWN do NULL thường không bị xem là FALSE; vì vậy CHECK (capacity > 0) không nhất thiết loại bỏ hàng có capacity là NULL. Nếu cột bắt buộc phải có giá trị, cần thêm NOT NULL.

Validation group đặc biệt hữu ích khi tập constraint phụ thuộc use case, còn ràng buộc database thường bảo vệ invariant chung của dữ liệu. Không nên chuyển mọi điều kiện nghiệp vụ thành group, hoặc kỳ vọng group có thể thay thế các ràng buộc bền vững ở tầng lưu trữ.

## 16. Câu hỏi tự kiểm tra

Một hệ thống quản lý khóa học có ba thao tác:

- Tạo khóa học: ID do server sinh, title bắt buộc, capacity phải lớn hơn 0.
- Cập nhật khóa học: ID bắt buộc, title và capacity vẫn phải hợp lệ.
- Mở đăng ký: ngoài các điều kiện cơ bản, khóa học phải có startDate, endDate và startDate phải trước endDate.

Hãy thiết kế:

- Các group phù hợp cho create, update và open-registration.
- Những constraint thuộc Default và những constraint chỉ thuộc một use case.
- Một group sequence để kiểm tra dữ liệu cơ bản trước khi kiểm tra điều kiện mở đăng ký.
- Cách cascade validation cho object Schedule lồng trong Course.
- Cách chọn group ở controller hoặc application service.
- Các test xác nhận create không nhận ID, update bắt buộc ID và open-registration kiểm tra khoảng ngày.

Sau đó giải thích:

- Vì sao gọi validate(bean, Default.class, OnPublish.class) không bảo đảm Default chạy trước?
- Khi nào cần group inheritance, khi nào cần group sequence?
- Vì sao group OnPublish không thay thế authorization?
- Nếu một request PATCH chỉ gửi capacity, vì sao cần giữ presence và validate trạng thái sau khi merge?
- Khi nào nên tách DTO thay vì thêm nhiều group vào một class?

Validation group giúp một hợp đồng dữ liệu có thể được đánh giá theo đúng ngữ cảnh sử dụng. Khi group được chọn ở ranh giới use case, constraint dùng chung được giữ ở Default, sequence chỉ dùng khi thật sự cần thứ tự, và cascade được cấu hình rõ ràng, hệ thống có thể tái sử dụng quy tắc mà vẫn giữ đúng yêu cầu của từng thao tác. Đây là cách diễn đạt khai báo tập điều kiện cần thỏa, còn validation engine chịu trách nhiệm đánh giá chúng.
