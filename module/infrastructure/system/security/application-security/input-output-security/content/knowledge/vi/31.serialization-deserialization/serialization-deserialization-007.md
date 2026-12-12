# Tách dữ liệu từ client khỏi object domain trực tiếp

Khi nhận request, ứng dụng không nên deserialize JSON trực tiếp thành entity hoặc object domain rồi lưu object đó. Cách làm này khiến cấu trúc nội bộ của hệ thống trở thành hợp đồng đầu vào ngoài ý muốn. Client có thể gửi thêm những thuộc tính mà giao diện không hiển thị nhưng entity vẫn có thể nhận, chẳng hạn `role`, `tenantId`, `isAdmin`, `balance`, `ownerId`, `passwordHash` hoặc `approved`. Nếu framework tự động bind các trường này vào object, một request thông thường có thể thay đổi dữ liệu mà người gửi không được phép kiểm soát. Lỗ hổng này thường được gọi là mass assignment hoặc over-posting.

Hãy dùng một kiểu dữ liệu đầu vào riêng cho từng thao tác, thường gọi là request DTO (Data Transfer Object). DTO chỉ chứa các trường mà client được phép gửi trong thao tác đó. Sau khi parse và validate DTO, tầng ứng dụng kiểm tra danh tính, quyền và quy tắc nghiệp vụ, rồi ánh xạ tường minh những giá trị được phép vào domain object thông qua constructor hoặc phương thức nghiệp vụ. Khi trả dữ liệu, tạo response DTO riêng để chỉ công bố các trường mà API cho phép người gọi nhìn thấy.

Đây là một kiểm soát quan trọng trong bảo mật input/output của ứng dụng: dữ liệu bên ngoài phải đi qua một ranh giới có chủ đích trước khi trở thành trạng thái nội bộ. DTO giúp thu hẹp ranh giới đó, nhưng bản thân DTO không thay thế xác thực, phân quyền, kiểm tra nghiệp vụ hay output encoding theo ngữ cảnh.

## 1. Vì sao không bind request trực tiếp vào domain object?

Giả sử API cho phép người dùng cập nhật thông tin hồ sơ. Giao diện chỉ hiển thị tên và email, nhưng entity trong hệ thống có thêm các trường nội bộ:

```java
public class Account {
    private UUID id;
    private UUID tenantId;
    private String displayName;
    private String email;
    private String passwordHash;
    private String role;
    private boolean locked;
    private boolean verified;
    private Instant createdAt;
    private Instant updatedAt;
}
```

Nếu controller nhận trực tiếp `Account`:

```java
// Không an toàn: request có thể bind vào các thuộc tính nội bộ.
@PutMapping("/accounts/{id}")
public Account update(@PathVariable UUID id, @RequestBody Account account) {
    account.setId(id);
    return accountRepository.save(account);
}
```

người gọi có thể thử gửi payload như sau:

```json
{
  "displayName": "Nguyen Van A",
  "email": "a@example.test",
  "role": "ADMIN",
  "tenantId": "d0a80111-1111-4111-8111-111111111111",
  "locked": false,
  "verified": true
}
```

Nếu các trường đó được bind và lưu mà không có kiểm tra riêng, client có thể tự nâng quyền, chuyển tài nguyên sang tenant khác hoặc thay đổi trạng thái xác minh. Việc giao diện không cung cấp trường `role` không phải là một biện pháp bảo vệ: request HTTP có thể được tạo thủ công bằng bất kỳ công cụ nào.

Bind trực tiếp vào domain object còn gây ra những rủi ro khác:

- **Vượt qua quy tắc nghiệp vụ:** entity có thể bị sửa trường trạng thái mà lẽ ra chỉ được thay đổi qua quy trình phê duyệt hoặc chuyển trạng thái hợp lệ.
- **Thay đổi quan hệ ngoài ý muốn:** object lồng nhau hoặc danh sách ID có thể ghi đè quan hệ, thay chủ sở hữu hoặc đưa một entity không được phép vào aggregate.
- **Lộ cấu trúc nội bộ:** thay đổi entity hoặc schema persistence có thể vô tình thay đổi API công khai.
- **Rò rỉ dữ liệu khi phản hồi:** serialize toàn bộ entity có thể làm lộ password hash, token, ghi chú nội bộ, cờ vận hành hoặc thông tin tenant.
- **Khó kiểm soát cập nhật từng phần:** client bỏ qua một trường có thể khiến framework ghi giá trị mặc định hoặc `null` lên trạng thái hiện tại.

Domain object đại diện cho trạng thái và quy tắc của hệ thống. Request DTO đại diện cho dữ liệu mà một thao tác API cụ thể chấp nhận. Hai mô hình có mục đích khác nhau và không nên dùng thay thế cho nhau.

## 2. Thiết kế request DTO theo từng thao tác

Một DTO tốt mô tả chính xác hợp đồng của thao tác, thay vì sao chép tất cả thuộc tính của entity. Ví dụ, các thao tác sau nên có kiểu đầu vào riêng:

| Thao tác | Trường client có thể gửi | Trường do hệ thống kiểm soát |
|---|---|---|
| Tạo tài khoản | Tên hiển thị, email, mật khẩu ban đầu | ID, tenant, role mặc định, trạng thái xác minh, thời điểm tạo, password hash |
| Cập nhật hồ sơ | Tên hiển thị, email theo chính sách | ID, chủ sở hữu, role, trạng thái khóa, thời điểm cập nhật |
| Đổi mật khẩu | Mật khẩu hiện tại và mật khẩu mới, hoặc token đổi mật khẩu hợp lệ | Password hash, thời điểm đổi, lịch sử mật khẩu |
| Phê duyệt tài khoản | Lý do hoặc dữ liệu nghiệp vụ được phép | Người phê duyệt lấy từ principal, trạng thái phê duyệt do domain quyết định |
| Chuyển tiền | Tài khoản nhận và số tiền | Tài khoản nguồn từ ngữ cảnh được phép, người khởi tạo, trạng thái giao dịch, dấu vết kiểm toán |

Không tạo một `AccountRequest` chung chứa mọi trường rồi dùng cho tất cả endpoint. DTO dùng chung quá rộng thường dần tích lũy các trường chỉ hợp lệ ở một số thao tác, khiến một endpoint vô tình nhận được quyền ghi ngoài dự kiến. Tạo, cập nhật hồ sơ, đổi mật khẩu và quản trị tài khoản nên có hợp đồng riêng.

Ví dụ với Java và Spring, request tạo tài khoản có thể được định nghĩa bằng record:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateAccountRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email,

    @NotBlank
    @Size(min = 12, max = 128)
    String password
) {}
```

DTO này không có `id`, `tenantId`, `role`, `locked`, `verified` hay `passwordHash`, nên các trường đó không thể được gán qua hợp đồng request này. Giới hạn kích thước giúp kiểm soát đầu vào trước khi xử lý sâu hơn; kiểm tra định dạng email chỉ là kiểm tra hình dạng cơ bản, còn việc xác minh quyền sở hữu email là một quy trình riêng. Chính sách mật khẩu cũng cần được thực thi ở tầng phù hợp, và mật khẩu phải được băm bằng thuật toán chuyên dụng trước khi lưu.

Với cập nhật hồ sơ, dùng DTO khác:

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email
) {}
```

Nếu email cần quy trình xác minh, service không nên lập tức đánh dấu email mới là đã xác minh. Domain có thể giữ email đang hoạt động, lưu email chờ xác minh và phát hành quy trình xác nhận. DTO chỉ cung cấp dữ liệu yêu cầu; domain quyết định trạng thái hợp lệ.

## 3. Ánh xạ tường minh vào domain và giữ quy tắc nghiệp vụ

Controller nhận DTO, yêu cầu framework validate, rồi chuyển dữ liệu cho service. Service lấy danh tính người gọi từ ngữ cảnh đã xác thực, kiểm tra quyền trên tài nguyên và gọi phương thức domain có ý nghĩa nghiệp vụ. Ví dụ:

```java
@RestController
@RequestMapping("/accounts")
public class AccountController {
    private final AccountService accountService;

    public AccountController(AccountService accountService) {
        this.accountService = accountService;
    }

    @PostMapping
    public AccountResponse create(
        @Valid @RequestBody CreateAccountRequest request,
        @AuthenticationPrincipal AppPrincipal principal
    ) {
        return accountService.create(principal.userId(), request);
    }
}
```

Phần service ánh xạ rõ từng trường được chấp nhận:

```java
@Service
public class AccountService {
    private final AccountRepository accountRepository;
    private final PasswordEncoder passwordEncoder;

    public AccountService(
        AccountRepository accountRepository,
        PasswordEncoder passwordEncoder
    ) {
        this.accountRepository = accountRepository;
        this.passwordEncoder = passwordEncoder;
    }

    @Transactional
    public AccountResponse create(UUID actorId, CreateAccountRequest request) {
        String passwordHash = passwordEncoder.encode(request.password());

        // Tenant/chủ sở hữu lấy từ danh tính đã xác thực hoặc ngữ cảnh server.
        Account account = Account.register(
            actorId,
            request.displayName(),
            request.email(),
            passwordHash
        );

        accountRepository.save(account);
        return AccountResponse.from(account);
    }
}
```

Phương thức `Account.register` nên thiết lập các giá trị mặc định đáng tin cậy, chẳng hạn role ban đầu và trạng thái chưa xác minh. Client không được tự chọn các giá trị đó. Trong hệ thống đa tenant, `actorId` chỉ là ví dụ về ngữ cảnh đã xác thực; service phải xác định tenant theo membership hoặc context đáng tin cậy và kiểm tra người gọi có quyền tạo tài khoản trong tenant đó.

Khi cập nhật một tài nguyên đã tồn tại, tìm domain object từ kho dữ liệu, kiểm tra quyền trên chính object đó, rồi gọi phương thức nghiệp vụ:

```java
@Transactional
public AccountResponse updateProfile(
    UUID accountId,
    UUID actorId,
    UpdateProfileRequest request
) {
    Account account = accountRepository.findById(accountId)
        .orElseThrow(AccountNotFoundException::new);

    authorization.requireCanEditProfile(actorId, account);
    account.changeProfile(request.displayName(), request.email());

    return AccountResponse.from(account);
}
```

Ở đây, ID trên URL chỉ xác định tài nguyên cần tìm. Nó không chứng minh người gọi sở hữu tài nguyên. Service phải kiểm tra quyền sau khi tải object trong đúng ngữ cảnh tenant. Phương thức `changeProfile` có thể kiểm tra trạng thái tài khoản, quy tắc đổi email và các invariant khác trước khi cập nhật. Tránh gọi setter tùy tiện cho mọi trường chỉ vì framework có thể bind chúng.

Không nên dùng thao tác sao chép tổng quát như `BeanUtils.copyProperties`, `ObjectMapper.updateValue` hoặc mapper tự động không có allowlist để chép toàn bộ request vào entity. Một thay đổi entity trong tương lai có thể vô tình mở rộng những trường được ghi từ client. Nếu dùng MapStruct hoặc công cụ mapping, cấu hình mapping tường minh, bỏ qua mặc định các trường không khai báo và review mỗi trường được phép ghi. Với thuộc tính nhạy cảm, lời gọi phương thức domain có tên cụ thể thường dễ kiểm tra hơn một phép copy tổng quát.

## 4. Kiểm soát object lồng nhau và tham chiếu tài nguyên

Một DTO an toàn không nên chứa nguyên object domain lồng nhau. Ví dụ, request tạo đơn hàng không nên nhận một object `Customer` hoặc `Product` đầy đủ rồi gắn trực tiếp vào entity. Thay vào đó, nhận những dữ liệu cần thiết như mã sản phẩm và số lượng:

```java
public record OrderLineRequest(
    @NotNull UUID productId,
    @Min(1) @Max(100) int quantity
) {}

public record CreateOrderRequest(
    @NotEmpty @Size(max = 50)
    List<@Valid OrderLineRequest> lines
) {}
```

Service tải từng sản phẩm bằng `productId`, kiểm tra sản phẩm đang được phép bán trong tenant hiện tại, kiểm tra số lượng và giá theo nguồn dữ liệu đáng tin cậy, rồi tạo dòng đơn hàng qua domain. Không tin giá, chiết khấu, tổng tiền, `customerId` hoặc `ownerId` do client gửi nếu các giá trị đó phải do hệ thống xác định.

Một ID hợp lệ về cú pháp vẫn có thể tham chiếu tài nguyên mà người gọi không được quyền truy cập. Vì vậy, ngoài schema validation, cần kiểm tra quyền trên từng quan hệ. Không gắn một object tìm thấy theo ID vào aggregate chỉ vì repository trả về kết quả. Hãy xác minh tenant, chủ sở hữu, trạng thái và quyền thực hiện thao tác.

Với danh sách hoặc collection, xác định rõ ý nghĩa của request: thay thế toàn bộ danh sách, thêm phần tử, xóa phần tử hay cập nhật một tập con. Giới hạn số lượng phần tử và kích thước lồng nhau. Nếu API chỉ cho phép thêm một thành viên vào nhóm, DTO nên chứa ID thành viên và service gọi `group.addMember(...)` sau khi kiểm tra quyền; không bind một `Group` đầy đủ với danh sách thành viên do client điều khiển.

Các DTO lồng nhau cũng cần có giới hạn riêng. Validate đệ quy bằng cơ chế phù hợp của framework, giới hạn độ sâu và số phần tử, và tránh cho phép object tùy ý có thể lồng không giới hạn. Với tệp tải lên, request metadata chỉ nên chứa các trường có chủ đích; nội dung tệp phải đi qua quy trình kiểm tra loại thực tế, kích thước, lưu trữ an toàn và quét theo chính sách.

## 5. Xử lý cập nhật từng phần và phân biệt thiếu với null

`PUT` thường biểu diễn thay thế tài nguyên theo hợp đồng đã định nghĩa, còn `PATCH` biểu diễn thay đổi một phần. Dù dùng phương thức nào, API phải xác định rõ ý nghĩa của trường bị bỏ qua và trường được gửi với giá trị `null`.

Ví dụ, trong request cập nhật hồ sơ:

- Trường `displayName` bị bỏ qua có thể có nghĩa là giữ nguyên tên hiện tại.
- `displayName: null` có thể bị từ chối vì tên là bắt buộc.
- `avatarId: null` có thể có nghĩa là xóa ảnh đại diện nếu hợp đồng quy định như vậy.
- `avatarId` bị bỏ qua có thể có nghĩa là giữ ảnh hiện tại.

Nếu framework deserialize cả trường bị thiếu và trường `null` thành cùng một giá trị Java `null`, service không thể phân biệt hai ý nghĩa này. Khi cần cập nhật từng phần, dùng một biểu diễn có trạng thái hiện diện rõ ràng, một thư viện hỗ trợ giá trị nullable có phân biệt presence, hoặc một định dạng patch được đặc tả. Không dựa vào `Optional<T>` một cách máy móc nếu thư viện binding không bảo toàn sự khác nhau giữa thiếu và `null`.

Không deserialize patch trực tiếp vào entity đang được quản lý bởi ORM rồi lưu lại. Cách đó có thể thay đổi các thuộc tính không được phép, gây lỗi khi xử lý quan hệ hoặc vô tình bỏ qua invariant. Thay vào đó, parse thành DTO patch, kiểm tra các trường được phép thay đổi, tải domain object, kiểm tra quyền và áp dụng từng thay đổi thông qua phương thức domain.

## 6. Kiểm soát deserialization và kiểu dữ liệu đa hình

DTO giới hạn các trường mà request có thể cung cấp, nhưng kiểu đích khi deserialize cũng cần được kiểm soát. Với JSON, bind vào một kiểu request cụ thể do ứng dụng định nghĩa. Không cho client gửi tên lớp Java, tên kiểu tùy ý hoặc metadata có thể khiến thư viện tạo instance của lớp bất kỳ. Tránh bật cơ chế polymorphic typing mặc định trên dữ liệu không tin cậy; một số cấu hình có thể dẫn đến tạo object ngoài dự kiến hoặc thực thi hành vi nguy hiểm trong quá trình khởi tạo.

Nếu API thực sự cần nhiều biến thể payload, dùng discriminator có tập giá trị allowlist, ví dụ `paymentMethod` chỉ nhận `CARD` hoặc `BANK_TRANSFER`, rồi ánh xạ từng loại vào DTO cụ thể. Kiểm tra loại đó có được phép trong thao tác và tenant hiện tại hay không. Không dùng một trường `class`, `@type` hoặc class name do client điều khiển để tải kiểu động.

Không dùng Java native deserialization cho dữ liệu do client hoặc hệ thống bên ngoài kiểm soát. Nếu phải tương tác với định dạng serialization cũ, cần cơ chế xác thực nguồn, giới hạn kích thước và đồ thị object, allowlist kiểu nghiêm ngặt cùng kế hoạch loại bỏ. Chỉ kiểm tra chữ ký hoặc nguồn gửi cũng không tự làm một định dạng object graph phức tạp trở nên an toàn nếu lớp được phép deserialize có hành vi nguy hiểm.

Schema validation và DTO binding nên được kết hợp: giới hạn byte trước parse, kiểm tra encoding và cú pháp, bind vào kiểu cụ thể, validate trường bắt buộc/kiểu/miền giá trị, rồi mới kiểm tra nghiệp vụ và quyền. Đừng tải schema hoặc kiểu dữ liệu từ URL do payload cung cấp.

## 7. Dùng response DTO riêng khi xuất dữ liệu

Ranh giới dữ liệu cần được kiểm soát ở cả chiều ra. Nếu controller trả trực tiếp entity, một thay đổi nội bộ có thể làm API lộ trường mới mà không có chủ ý. Ví dụ, response tài khoản không nên chứa `passwordHash`, token đặt lại mật khẩu, cờ khóa nội bộ, ghi chú quản trị hoặc thông tin tenant không dành cho người gọi.

Hãy định nghĩa response DTO chỉ với các trường được phép công bố:

```java
public record AccountResponse(
    UUID id,
    String displayName,
    String email,
    Instant createdAt
) {
    public static AccountResponse from(Account account) {
        return new AccountResponse(
            account.getId(),
            account.getDisplayName(),
            account.getEmail(),
            account.getCreatedAt()
        );
    }
}
```

Trong ví dụ này, phép ánh xạ chỉ chọn bốn trường được công bố. Các trường nhạy cảm không có trong kiểu response nên serializer không thể vô tình xuất chúng. API quản trị có thể cần một response DTO khác với quyền truy cập chặt chẽ; không mở rộng response chung cho mọi vai trò.

Response DTO cũng không thay thế output encoding. Khi trả JSON, dùng serializer chuẩn của framework thay vì nối chuỗi JSON thủ công. Khi dữ liệu JSON được đưa vào HTML, JavaScript, URL hoặc shell ở hệ thống khác, nơi tiêu thụ phải encode hoặc truyền tham số theo đúng ngữ cảnh. Không HTML-escape mọi dữ liệu ngay trong DTO vì cùng một giá trị có thể được dùng ở nhiều ngữ cảnh khác nhau. DTO xác định trường được phép xuất; output encoding bảo vệ cách biểu diễn ở điểm sử dụng.

Log cũng là một đầu ra. Không log toàn bộ request/response DTO một cách tự động nếu chúng có mật khẩu, token, thông tin cá nhân hoặc dữ liệu nhạy cảm. Dùng danh sách trường được phép ghi, che hoặc loại bỏ giá trị bí mật và kiểm soát quyền truy cập log.

## 8. Kiểm thử chống mass assignment và rò rỉ dữ liệu

Kiểm thử nên tập trung vào ranh giới API và các tác dụng phụ thực tế. Một bộ kiểm thử hữu ích gồm:

- Gửi request hợp lệ chỉ chứa các trường được phép; xác nhận service tạo hoặc cập nhật domain đúng quy tắc.
- Gửi thêm `role`, `isAdmin`, `tenantId`, `ownerId`, `verified`, `locked`, `balance` hoặc `passwordHash`; xác nhận các trường này không thể bị thay đổi qua thao tác đó. Tùy chính sách API, trường lạ có thể bị từ chối hoặc bị bỏ qua có chủ đích, nhưng không được bind vào domain.
- Gửi sai kiểu, `null` ở trường bắt buộc, chuỗi quá dài, số ngoài miền, mảng quá lớn và object lồng nhau không hợp lệ; xác nhận request bị từ chối trước khi có tác dụng phụ.
- Dùng ID của tài nguyên thuộc tenant hoặc người dùng khác; xác nhận service từ chối theo quyền, kể cả khi ID tồn tại và đúng định dạng.
- Thử thay đổi quan hệ, danh sách thành viên, giá, chiết khấu và trạng thái bằng các trường không thuộc DTO; xác nhận domain tự xác định giá trị có thẩm quyền.
- Với PATCH, kiểm tra riêng trường bị thiếu, trường `null` và giá trị hợp lệ; xác nhận mỗi trường có đúng ngữ nghĩa được công bố.
- Kiểm tra response không chứa password hash, token, cờ nội bộ, thuộc tính ORM hoặc dữ liệu của tenant khác.
- Kiểm tra payload có discriminator hoặc metadata kiểu bất thường không thể khởi tạo lớp ngoài allowlist.

Ngoài unit test cho mapper và domain method, nên có integration test gửi HTTP request thực tế qua framework binding. Điều này giúp phát hiện cấu hình serializer, binder hoặc mapper tự động có thể làm thay đổi hành vi so với dự kiến. Với các endpoint nhạy cảm, kiểm tra cả trạng thái cơ sở dữ liệu và event được phát ra sau request bị từ chối để bảo đảm không có tác dụng phụ một phần.

## Checklist thiết kế ranh giới request và domain

- [ ] Mỗi thao tác ghi có request DTO riêng với allowlist trường rõ ràng.
- [ ] Không bind request trực tiếp vào entity, ORM model hoặc aggregate domain.
- [ ] Giới hạn kích thước, kiểu, miền giá trị, độ dài và cấu trúc lồng nhau trước khi xử lý sâu.
- [ ] Ánh xạ tường minh các trường được phép; không dùng phép copy tổng quát có thể mở rộng quyền ghi.
- [ ] ID và quan hệ được tải từ nguồn đáng tin cậy, sau đó kiểm tra quyền và tenant.
- [ ] Giá, role, owner, trạng thái, password hash và metadata nội bộ do server/domain kiểm soát.
- [ ] Cập nhật từng phần phân biệt rõ trường bị thiếu với trường `null`.
- [ ] Deserialization dùng kiểu cụ thể và discriminator allowlist; không bật polymorphic typing không an toàn hoặc native deserialization cho dữ liệu không tin cậy.
- [ ] Response DTO chỉ xuất trường được phép; log không làm lộ bí mật.
- [ ] Kiểm thử mass assignment, truy cập chéo tenant, nested object, PATCH và rò rỉ response.

Tách DTO khỏi domain object giúp API công bố một hợp đồng đầu vào nhỏ, ổn định và có thể kiểm tra. Khi mọi thay đổi đều đi qua ánh xạ có allowlist, kiểm tra quyền và phương thức nghiệp vụ, client chỉ có thể yêu cầu những thay đổi mà thao tác đó cho phép; domain vẫn giữ quyền quyết định trạng thái hợp lệ của hệ thống.
