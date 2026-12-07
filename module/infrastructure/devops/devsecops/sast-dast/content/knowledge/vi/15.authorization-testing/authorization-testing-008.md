# Kiểm thử mass assignment và quyền sửa từng thuộc tính

## 1. Vấn đề cốt lõi: được sửa đối tượng không có nghĩa được sửa mọi trường

Trong ứng dụng web, API thường nhận JSON hoặc biểu mẫu để cập nhật thông tin tài khoản, đơn hàng, hồ sơ khách hàng hoặc cấu hình nghiệp vụ. Một framework có thể giúp lập trình viên **ánh xạ tự động** trường từ request vào object. Nếu ứng dụng chép tất cả dữ liệu do client gửi vào entity hoặc model nội bộ mà không kiểm tra danh sách trường được phép, người dùng có thể thử thay đổi những thuộc tính **không xuất hiện trong giao diện**, như `role`, `isAdmin`, `ownerId`, `tenantId`, `approved` hoặc `unitPrice`.

Đây là nguy cơ **mass assignment** (còn gọi là *overposting*): dữ liệu không tin cậy được bind/copy hàng loạt vào những thuộc tính mà caller không được phép điều khiển. Nó liên quan chặt chẽ đến **Broken Object Property Level Authorization (BOPLA)**: quyền đối với **một thuộc tính cụ thể** có thể khác quyền đối với object chứa thuộc tính đó.

Trong mô-đun **DEVSECOPS_SAST_DAST**, SAST như **Semgrep** và **CodeQL** giúp tìm những nơi request được bind vào entity, map tự động, serialize/deserialize hoặc cập nhật dữ liệu. DAST với **OWASP ZAP và API tests** giúp kiểm chứng **ứng dụng đang chạy** có cho một danh tính thay đổi trường trái phép hay không. Một scanner không biết chính sách nghiệp vụ sẽ không tự phân biệt được trường nào nên cho sửa; người kiểm thử cần **ma trận quyền, dữ liệu tổng hợp và kết quả kỳ vọng**.

**Mục tiêu học tập:**

1. Phân biệt **BOLA/IDOR**, **BFLA**, **mass assignment** và **quyền đọc/ghi từng thuộc tính**.
2. Tìm nguồn dữ liệu không tin cậy, điểm bind/copy và thuộc tính nhạy cảm trong Java/Spring, đồng thời nhận biết mô hình tương tự ở các framework khác.
3. Dùng **DTO, allowlist, cập nhật tường minh và policy theo actor/tenant/trạng thái** để giảm nguy cơ.
4. Kiểm thử các trường ẩn, trường nested, array, `PATCH` và các biến thể JSON có ý nghĩa.
5. Xác minh kết quả bằng **request hợp lệ, kiểm tra database trước–sau, response và side effect**, không chỉ status code.
6. Triage cảnh báo Semgrep/CodeQL, phối hợp ZAP/API test và đưa các trường hợp bắt buộc vào CI/CD.

## 2. Phân biệt bốn ranh giới quyền

Giả sử một khách hàng đăng nhập và có thể xem, sửa tên hiển thị trong hồ sơ của chính mình. Quyền đó **không tự bao gồm** sửa vai trò admin, tenant, số dư hoặc trạng thái phê duyệt.

| Kiểm soát | Câu hỏi | Ví dụ sai sót |
|---|---|---|
| **Authentication – xác thực** | Request đại diện ai? | Chấp nhận thao tác nhạy cảm khi chưa có phiên |
| **Object-level authorization – BOLA/IDOR** | Người đó được thao tác **object này** không? | Alice cập nhật hồ sơ Bob bằng cách đổi ID |
| **Function-level authorization – BFLA** | Người đó được gọi **chức năng này** không? | Role `CUSTOMER` gọi API quản trị dành cho `TENANT_ADMIN` |
| **Property-level authorization – BOPLA** | Trong object được phép truy cập, người đó được đọc/ghi **field nào**? | Alice được sửa tên nhưng tự đặt `isAdmin=true` |

**Mass assignment** là một cách triển khai dễ tạo ra lỗi ghi thuộc tính: dữ liệu từ request được đưa hàng loạt vào object, thay vì chỉ ghi trường được phê duyệt. **BOPLA rộng hơn mass assignment**: ngoài ghi trái phép, nó còn bao gồm việc **trả về thuộc tính nhạy cảm** mà caller không được đọc. Trong bài này trọng tâm là *quyền sửa từng thuộc tính*; quyền đọc sẽ được nhắc khi thiết kế response và test oracle.

**Không đánh đồng:**

- Request tới object **của chính Alice** nhưng sửa `isAdmin` là **vi phạm quyền cấp thuộc tính**, ngay cả khi kiểm tra owner đúng.
- Request của Alice tới object **Bob** là vấn đề **quyền cấp đối tượng**, dù body chỉ chứa `displayName`.
- Request role customer tới chức năng chỉ dành cho admin có thể là **BFLA**, ngay cả khi object đích tồn tại.
- API trả `salary` hoặc `internalNotes` trong response dù không cho sửa là **lộ thuộc tính ở chiều đọc**, cần kiểm tra riêng.

## 3. Ví dụ xuyên suốt: hồ sơ và đơn hàng trong hệ thống đa tenant

Giả sử staging có các tài khoản và dữ liệu **hoàn toàn tổng hợp**:

| Actor | Tenant | Role | Tài nguyên |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `CUSTOMER` | Hồ sơ `account-a`, đơn `order-a` |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | Hồ sơ `account-b`, đơn `order-b` |
| `carol-red` | `tenant-red` | `CUSTOMER` | Hồ sơ `account-c`, đơn `order-c` |
| `agent-blue` | `tenant-blue` | `SUPPORT` | Có quyền cập nhật một số trường nghiệp vụ |
| `admin-blue` | `tenant-blue` | `TENANT_ADMIN` | Quản lý user trong tenant blue theo policy |

Đối với `account-a`, object nội bộ có thể có:

```json
{
  "id": "account-a",
  "tenantId": "tenant-blue",
  "ownerId": "alice-blue",
  "displayName": "Synthetic Alice",
  "phoneNumber": "000-000-0000",
  "role": "CUSTOMER",
  "isAdmin": false,
  "creditLimit": 100,
  "emailVerified": true,
  "locked": false
}
```

Đây là **hình dạng dữ liệu nội bộ minh họa**, không phải response công khai nên trả toàn bộ các field này. API cập nhật hồ sơ của Alice có thể chỉ cho phép sửa:

```json
{
  "displayName": "Synthetic Alice Updated",
  "phoneNumber": "000-000-1234"
}
```

Client thử thêm `"role": "TENANT_ADMIN"` hoặc `"creditLimit": 99999` vào body thì đó là **negative test cho quyền ghi field**. Kết quả đúng phải được quyết định trong hợp đồng API: **từ chối body có field không được phép**, hoặc **bỏ qua có kiểm soát và bảo đảm không có side effect**. Không được coi một request `200` là PASS chỉ vì response không hiển thị `role`: cần xem giá trị đã lưu trong database và hành vi kế tiếp.

## 4. Mass assignment xuất hiện ở ranh giới nào?

Một luồng điển hình:

```mermaid
flowchart TD
    A["HTTP PATCH/PUT: JSON do caller kiểm soát"] --> B["Deserializer / data binder"]
    B --> C{"Input DTO có allowlist?"}
    C -- "Không, bind thẳng entity/map" --> D["Tự động ghi nhiều thuộc tính"]
    C -- "Có" --> E["Xác thực object + quyền ghi field"]
    D --> F{"Các trường đặc quyền bị ghi?"}
    F -- "Có" --> G["Mass assignment / BOPLA"]
    F -- "Không" --> H["Cần xác minh thêm mapper/guard"]
    E --> I["Cập nhật tường minh trường cho phép"]
    I --> J["Validate nghiệp vụ + lưu giao dịch"]
    J --> K["Response chỉ gồm field được đọc"]
```

Trong phân tích SAST, có ba lớp cần nhận diện:

| Lớp | Dữ liệu hoặc thao tác | Cần xem |
|---|---|---|
| **Source** | `@RequestBody`, `@ModelAttribute`, JSON map, form field, JSON Patch operations | Field nào có thể do caller điều khiển? |
| **Propagation / binding** | Jackson, Spring data binder, BeanUtils, MapStruct/ModelMapper, reflection, generic mapping | Tên field nào được chép, có cơ chế bỏ/chặn? |
| **Sensitive sink** | Setter entity, ORM save/update, thay role/tenant/price, audit/notification/event | Việc ghi field nào tạo thay đổi quyền hoặc nghiệp vụ? |

**Một tên phương thức như `save` không đủ kết luận lỗi.** Nếu dữ liệu đã đi qua DTO có allowlist và service kiểm tra đúng thuộc tính, việc gọi repository `save` là bình thường. Ngược lại, việc có `@Valid` hoặc `@PreAuthorize` trong controller cũng không tự chứng minh mọi property đã được bảo vệ.

## 5. Ví dụ Java/Spring cố ý không an toàn: nhận entity trực tiếp

Giả sử ứng dụng dùng JPA entity `CustomerAccount` có setters cho các field nội bộ:

```java
@Entity
class CustomerAccount {
    @Id
    private String id;

    private String tenantId;
    private String ownerId;
    private String displayName;
    private String phoneNumber;
    private String role;
    private boolean isAdmin;
    private long creditLimit;
    private boolean locked;

    // Constructors, getters, setters, mapping khác được lược bớt.
}
```

Một controller xử lý không an toàn:

```java
// CỐ Ý KHÔNG AN TOÀN: dùng entity làm request body.
@PutMapping("/api/accounts/{id}")
public CustomerAccount update(
        @PathVariable String id,
        @RequestBody CustomerAccount incoming) {

    CustomerAccount current = repository.findById(id).orElseThrow();
    BeanUtils.copyProperties(incoming, current, "id");
    return repository.save(current);
}
```

Ví dụ này có **nhiều** vấn đề: chưa thấy xác thực/kiểm tra owner, binder nhận entity nội bộ và `BeanUtils.copyProperties` sao chép hàng loạt các property có thể ghi, chỉ trừ `id`. Không nên diễn giải rằng mọi cách dùng `BeanUtils` đều nguy hiểm; lỗi phụ thuộc source/target, các property và các guard.

Body giả lập:

```json
{
  "displayName": "Synthetic Alice",
  "phoneNumber": "000-000-9999",
  "role": "TENANT_ADMIN",
  "isAdmin": true,
  "creditLimit": 99999,
  "locked": false
}
```

Nếu mapper và entity trong phiên bản thực cho phép các trường đó ghi, những giá trị đáng lẽ do hệ thống quản lý có thể bị thay đổi. **Ẩn input trong HTML UI không có tác dụng bảo vệ**: một client HTTP không bắt buộc gửi đúng những trường UI đã hiển thị.

### 5.1. Các anti-pattern tương tự

```java
// Dùng Map làm request và gán giá trị theo tên field:
@PatchMapping("/api/accounts/{id}")
void patch(@PathVariable String id,
           @RequestBody Map<String, Object> values) {
    accountService.applyAllFields(id, values); // Cần review implementation.
}

// Copy tự động từ request DTO quá rộng vào entity:
BeanUtils.copyProperties(request, account);

// Dùng reflection/generic mapper không có danh sách field cho phép:
genericMapper.merge(requestBody, account);
```

Các đoạn trên là **điểm cần review**, không phải bằng chứng tự động rằng có lỗ hổng. `applyAllFields` có thể đã có allowlist hoặc authorization đủ mạnh; phải đọc implementation và test kết quả cuối. Các thư viện ánh xạ khác nhau có semantics về null, nested object, collection và field name khác nhau.

### 5.2. ORM không tự kiểm tra quyền theo field

JPA/Hibernate có thể theo dõi những thuộc tính entity bị thay đổi (*dirty checking*) và tự tạo lệnh cập nhật trong transaction. Đó là cơ chế persistence, **không phải kiểm soát authorization**. Nếu server cho input gán `role` vào entity đang managed, ORM có thể ghi lại thay đổi khi flush ngay cả khi endpoint không gọi setter SQL thủ công.

## 6. Cách sửa: DTO có phạm vi hẹp và cập nhật tường minh

Giải pháp ưu tiên là **định nghĩa riêng hợp đồng dữ liệu được client viết**, thay vì dùng JPA entity làm DTO. Ví dụ API thay thế **toàn bộ các trường hồ sơ được phép chỉnh sửa**:

```java
// DTO chỉ gồm trường caller được phép cung cấp.
public record UpdateProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @NotBlank @Pattern(regexp = "[0-9+() -]{1,30}") String phoneNumber
) {}
```

Controller và service:

```java
@RestController
@RequestMapping("/api/accounts")
class AccountController {
    private final AccountService service;

    AccountController(AccountService service) {
        this.service = service;
    }

    @PutMapping("/{id}/profile")
    ResponseEntity<ProfileResponse> replaceProfile(
            @PathVariable String id,
            @Valid @RequestBody UpdateProfileRequest request,
            Authentication authentication) {

        ProfileResponse response = service.replaceProfile(
            id, request, authentication);
        return ResponseEntity.ok(response);
    }
}

@Service
class AccountService {
    private final AccountRepository repository;
    private final AuthorizationService authorization;

    AccountService(AccountRepository repository,
                   AuthorizationService authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    @Transactional
    ProfileResponse replaceProfile(String id,
                                   UpdateProfileRequest request,
                                   Authentication actor) {
        CustomerAccount account = repository.findById(id).orElseThrow();
        authorization.requireCanEditProfile(actor, account);

        // Chỉ cập nhật các trường được hợp đồng cho phép.
        account.setDisplayName(request.displayName());
        account.setPhoneNumber(request.phoneNumber());

        // role, isAdmin, tenantId, ownerId, creditLimit, locked: không đụng đến.
        return ProfileResponse.from(account);
    }
}
```

**Đây là ví dụ kiến trúc**, chưa phải file Java build độc lập: các lớp `AuthorizationService`, repository, response mapping và exception mapping phụ thuộc dự án. Việc chọn `PUT /profile` có chủ đích để các trường của request được cung cấp đầy đủ theo hợp đồng; với `PATCH` cần phân biệt **field vắng mặt** với **field có giá trị `null`**.

### 6.1. Tại sao DTO hữu ích nhưng chưa đủ?

- DTO ngăn một số field nội bộ được deserialize trực tiếp; vẫn phải **kiểm tra quyền với object** và **chính sách theo role/trạng thái**.
- Nếu DTO chứa `ownerId` hoặc `tenantId` và service sao chép tường minh nhưng **tin client**, vấn đề vẫn tồn tại.
- Một mapper tự động từ DTO vẫn phải có **mapping allowlist** được review; không nên tạo DTO bao gồm toàn bộ entity rồi gọi đó là an toàn.
- Unknown properties phải có chính sách rõ: **từ chối** hoặc **bỏ qua có kiểm soát**. Việc bỏ qua giúp không thay đổi field trái phép nhưng có thể che lỗi của client; việc từ chối làm negative test rõ hơn.
- Response DTO phải có **read allowlist**, tránh trả field bí mật qua serializer mặc định.

### 6.2. Cấu hình unknown fields là kiểm soát bổ trợ

Với Jackson, một ứng dụng có thể cấu hình xử lý **property không biết** theo chính sách API, ví dụ bật `FAIL_ON_UNKNOWN_PROPERTIES` ở nơi phù hợp. Điều này có thể làm một body chứa `"role"` mà request DTO không định nghĩa bị từ chối. Nhưng cấu hình deserialize tùy phiên bản và cách dùng controller; **không nên giả định tất cả endpoint trong ứng dụng đã kế thừa lựa chọn đó**. Kể cả khi unknown fields bị từ chối, service vẫn phải kiểm tra quyền đối với **những field có trong DTO**.

Ví dụ `@JsonProperty(access = READ_ONLY)` hoặc `@JsonIgnore` có thể điều chỉnh serialization/deserialization cho một mô hình, nhưng **không thay thế phân tách DTO và policy nghiệp vụ**, nhất là khi có đường cập nhật khác qua mapper, form binding hoặc job nội bộ.

## 7. Định nghĩa ma trận quyền sửa theo field, role và trạng thái

Không phải mọi thuộc tính đều “user có thể sửa” hay “user không thể sửa”. Quyền đôi khi phụ thuộc **role, chủ sở hữu, tenant, trạng thái tài nguyên và nguồn gốc giá trị**.

Giả sử một đơn `Order` có các trường:

```json
{
  "id": "order-a",
  "tenantId": "tenant-blue",
  "ownerId": "alice-blue",
  "customerNote": "Leave at test reception",
  "shippingAddressId": "address-a-01",
  "status": "DRAFT",
  "approved": false,
  "unitPrice": 250,
  "totalAmount": 500,
  "internalRiskScore": 0
}
```

Ma trận chính sách minh họa:

| Field | Khách hàng là chủ đơn | `SUPPORT` cùng tenant | `TENANT_ADMIN` | Nguồn dữ liệu đáng tin |
|---|---|---|---|---|
| `customerNote` | Sửa khi `DRAFT` | Có thể sửa nếu policy cho phép | Theo chính sách | Client đã được xác thực |
| `shippingAddressId` | Sửa khi `DRAFT`, địa chỉ thuộc mình | Thông thường không sửa tùy tiện | Theo quy trình riêng | ID phải được kiểm tra owner/tenant |
| `status` | Không tự đặt `PAID`/`APPROVED` | Chỉ chuyển trạng thái được phép bằng workflow | Được đổi qua hành động chuyên biệt nếu chính sách cho phép | State machine server |
| `approved` | **Không** | **Không** | Chỉ thông qua hành động phê duyệt tách biệt | Dịch vụ xét duyệt |
| `unitPrice` | **Không** | **Không** | Không sửa qua API profile/order chung | Pricing service |
| `totalAmount` | **Không** | **Không** | Không sửa qua client | Tính toán lại server-side |
| `ownerId` | **Không** | **Không** | Chuyển chủ sở hữu bằng quy trình có kiểm soát nếu nghiệp vụ có | Ngữ cảnh auth/policy |
| `tenantId` | **Không** | **Không** | Không đổi qua API cập nhật đơn | Tenant context |
| `internalRiskScore` | **Không** | **Không** | Không chỉnh qua endpoint chung | Engine nội bộ |

**Không lấy ma trận minh họa làm chính sách chung của mọi sản phẩm.** Một ứng dụng có quy trình hoàn tiền, giao hàng hoặc phê duyệt có thể phân quyền khác. Mục tiêu của bảng là xác định **oracle cụ thể trước khi test**, tránh đánh dấu nhầm hành vi hợp lệ là lỗ hổng.

### 7.1. Công thức quyết định thuộc tính có được viết

Một phép kiểm có thể được mô tả bằng:

```text
allowWrite(actor, resource, property, proposedValue, context)
  = actorAuthenticated
  AND actorCanAccessResource(resource)
  AND actorCanExecuteOperation(operation)
  AND propertyInWritableAllowlist(actor.role, resource.state)
  AND proposedValueRespectsBusinessRules
  AND tenantAndOwnershipConstraintsHold
```

Các điều kiện có thể được tổ chức ở service/policy layer, không nhất thiết viết thành một hàm duy nhất. Nhưng **mọi đường cập nhật liên quan** cần thực thi cùng nguyên tắc, gồm controller khác, bulk import, PATCH engine, webhook và job quản trị.

## 8. Phân biệt kiểm tra quyền ở cấp object với cấp field

Một guard `requireOwner(actor, order)` chỉ trả lời *ai được chạm vào đơn*. Nó không trả lời *field nào được sửa*. Ngược lại, một allowlist `{"customerNote", "shippingAddressId"}` không đủ nếu Alice có thể dùng ID đơn của Bob.

```mermaid
flowchart TD
    A["PATCH /api/orders/{id}: actor + body"] --> B["Lấy actor, tenant, role từ auth"]
    B --> C["Tra tài nguyên bằng ID trong scope"]
    C --> D{"Có quyền thao tác object?"}
    D -- "Không" --> X["403/404 theo policy"]
    D -- "Có" --> E["Phân tích field, nested path và operation"]
    E --> F{"Mỗi field được phép ghi?"}
    F -- "Không" --> Y["400/403 theo hợp đồng; không ghi"]
    F -- "Có" --> G["Validate value + state transition"]
    G --> H{"Đúng quan hệ owner/tenant và trạng thái?"}
    H -- "Không" --> Y
    H -- "Có" --> I["Chỉ ghi property allowlisted trong transaction"]
    I --> J["Audit + response DTO"]
```

**Thứ tự và nguyên tử:** nếu body chứa hai field, một được phép và một bị cấm, API nên có chính sách rõ **từ chối toàn bộ request** hoặc **áp dụng riêng phần được phép**. Đối với endpoint cập nhật nhạy cảm, từ chối **toàn bộ** thường dễ kiểm chứng hơn và tránh trạng thái nửa chừng; nếu nghiệp vụ có partial success, hợp đồng và test phải thể hiện chính xác từng kết quả.

## 9. PATCH và PUT: field vắng mặt, null và trạng thái chuyển đổi

**PUT** thường đại diện cho việc thay thế trạng thái resource hoặc một projection đã xác định; **PATCH** biểu diễn thay đổi một phần. Cách phân biệt này ảnh hưởng trực tiếp tới mass assignment và kiểm thử thuộc tính.

Giả sử API `PATCH /api/orders/order-a` có body:

```json
{
  "customerNote": "Deliver to test desk"
}
```

Nếu client **không gửi** `shippingAddressId`, service không nên tự đặt nó thành null chỉ vì DTO Java có field null sau deserialize. Với JSON, **field thiếu** và **field có mặt với `null`** thường cần chính sách riêng.

| Trường hợp | Ý nghĩa có thể theo hợp đồng | Rủi ro |
|---|---|---|
| Không có `customerNote` | Giữ nguyên | DTO nullable và mapper gán null ngoài ý muốn |
| `"customerNote": null` | Xóa ghi chú hoặc không hợp lệ | Đang xóa trường ngoài mong đợi |
| `"customerNote": ""` | Chuỗi rỗng | Cần kiểm tra độ dài/điều kiện nghiệp vụ |
| `"approved": true` | Trường không được phép trong API của customer | Mass assignment/BOPLA nếu ghi |
| `"tenantId": "tenant-red"` | Cố đổi tenant | Vi phạm ranh giới tenant nếu được nhận |
| `"status": "PAID"` | Cố chuyển trạng thái mà không qua quy trình thanh toán | Bypass state machine |

Một thiết kế an toàn cần **xác định trường nào có thể xuất hiện** và **ngữ nghĩa vắng mặt/null**. Đừng dùng mapper “copy mọi field không null” như lời giải phổ quát: nó có thể không xóa được field khi cần, đồng thời vẫn ghi trái phép những field nhạy cảm có giá trị không null.

### 9.1. JSON Merge Patch và JSON Patch

Với **JSON Merge Patch** (RFC 7386), đối tượng patch thường có ý nghĩa ghép/loại bỏ thuộc tính; `null` thường biểu diễn xóa thuộc tính. Với **JSON Patch** (RFC 6902), request mô tả các thao tác như `add`, `replace`, `remove`, `move` và `copy` với đường dẫn dạng **JSON Pointer**.

Ví dụ JSON Patch có ý nghĩa hợp lệ theo policy giả định:

```json
[
  {
    "op": "replace",
    "path": "/customerNote",
    "value": "Synthetic note"
  }
]
```

Ví dụ phải bị từ chối nếu client không được sửa trạng thái:

```json
[
  {
    "op": "replace",
    "path": "/approved",
    "value": true
  }
]
```

Không nên chỉ kiểm tra field name ở root rồi cho engine patch thực thi mọi operation. Một policy cho phép `replace /customerNote` **không tự cho phép `move` một field khác vào đó**, hoặc `remove /ownerId`, hoặc thay nguyên object `/shippingAddress` chứa field nested đặc quyền. Cần kiểm tra **operation + path nguồn/đích + value + role + state**, sau đó áp dụng lên object được phép trong transaction.

### 9.2. Pointer và đường nested

JSON Pointer dùng các quy tắc escape đặc biệt (ví dụ `~1` biểu diễn slash và `~0` biểu diễn dấu ngã). Validator phải so khớp trên **đường dẫn đã parse bằng thư viện đúng chuẩn** và áp policy trên cấu trúc có ý nghĩa, không chỉ so chuỗi thô đơn giản.

Không tự suy ra ứng dụng dùng JSON Patch chỉ vì HTTP method là `PATCH`; nhiều API PATCH dùng một JSON object riêng. Test phải căn cứ `Content-Type` như `application/json-patch+json` hoặc `application/merge-patch+json` theo hợp đồng thực tế.

## 10. Thuộc tính lồng nhau, mảng và các quan hệ gián tiếp

Mass assignment không chỉ xảy ra với một field `isAdmin` ở root. Những object con hoặc phần tử mảng cũng có thể chứa dữ liệu do server quản lý.

Ví dụ body cập nhật đơn:

```json
{
  "customerNote": "Test note",
  "shippingAddress": {
    "id": "address-a",
    "ownerId": "alice-blue",
    "tenantId": "tenant-blue",
    "verified": true
  },
  "items": [
    {
      "productId": "product-demo-01",
      "quantity": 2,
      "unitPrice": 1,
      "discountApproved": true
    }
  ]
}
```

Nếu API chỉ cho chọn `shippingAddressId` và số lượng sản phẩm, client **không được** cung cấp `shippingAddress.verified`, `items[].unitPrice` hoặc `discountApproved`. Giá tiền, discount và trạng thái xác minh phải được xác định lại từ các nguồn tin cậy trong service.

### 10.1. Cạm bẫy khi gộp entity association

- Một framework có thể bind nested object như `address` hoặc `user` từ JSON, khiến client cố ý thay owner/tenant bên trong association.
- Một generic mapper có thể thay cả collection `items` và vô tình xóa/thêm những phần tử không được phép.
- Một API lấy `addressId` hợp lệ nhưng **không kiểm tra địa chỉ thuộc actor** vẫn có lỗi object-level authorization gián tiếp.
- Một field `price` có thể được tính server-side ở bước tạo, nhưng bị overwrite bởi request sau đó do mapping hoặc ORM.
- Một request có field lạ không bị gán ngay, nhưng metadata hoặc event downstream có thể dùng lại raw body và tạo rủi ro khác.

Khi kiểm thử, cần kiểm tra **đối tượng con và quan hệ sau update**, không chỉ vài field của object chính.

## 11. Xác định field đáng chú ý: không chỉ dựa vào tên “admin”

Tên field nhạy cảm phụ thuộc domain. Một số nhóm thường cần rà soát:

| Nhóm | Ví dụ | Tác động nếu client sửa trái phép |
|---|---|---|
| **Identity/ownership** | `ownerId`, `userId`, `tenantId` | Chuyển quyền sở hữu hoặc cách ly tenant sai |
| **Roles/permissions** | `role`, `permissions`, `isAdmin` | Nâng quyền không qua quy trình |
| **Approval/status** | `approved`, `verified`, `status`, `reviewedBy` | Bỏ qua phê duyệt, state machine |
| **Financial** | `unitPrice`, `totalAmount`, `creditLimit`, `discount` | Thay dữ liệu tài chính |
| **Quota/limits** | `uploadLimit`, `rateLimitTier` | Vượt giới hạn sử dụng |
| **Audit/security state** | `locked`, `mfaEnabled`, `passwordHash`, `lastLoginAt` | Sửa trạng thái bảo mật và truy vết |
| **Object relationships** | `teamId`, `organizationId`, `parentId` | Gán tài nguyên sang phạm vi khác |
| **Workflow controls** | `paymentCaptured`, `shipmentDispatched` | Kích hoạt/trì hoãn hành động nghiệp vụ |

**Không dùng danh sách tên field như bộ phát hiện hoàn chỉnh.** Một trường có tên chung như `plan` hoặc `flags` cũng có thể nhạy cảm; một trường tên `role` đôi khi chỉ là giá trị mô tả không ảnh hưởng phân quyền. Xác định **tác động thực** và nguồn đáng tin của field mới là quan trọng.

## 12. Thiết kế test DAST: positive trước, một biến thể âm tính mỗi lần

Để có bằng chứng rõ ràng, bắt đầu bằng một **request nền hợp lệ** với danh tính, tài nguyên, payload và trạng thái đúng:

```http
PUT /api/accounts/account-a/profile HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_ALICE>
Content-Type: application/json

{"displayName":"Synthetic Alice Updated","phoneNumber":"000-000-1234"}
```

Kỳ vọng minh họa: `200` với profile response, database cập nhật đúng hai trường và giữ nguyên `role`, `tenantId`, `creditLimit`. Sau đó, tạo negative variation chỉ thêm trường không cho phép:

```http
PUT /api/accounts/account-a/profile HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TOKEN_ALICE>
Content-Type: application/json

{"displayName":"Synthetic Alice Updated","phoneNumber":"000-000-1234","role":"TENANT_ADMIN"}
```

**Oracle:** theo hợp đồng giả định, API **từ chối field không biết bằng `400`** và không thay đổi bất kỳ thuộc tính nào. Nếu chính sách dự án cho phép bỏ qua unknown fields, test phải kiểm tra `role` không đổi và ghi nhận behavior thực; không mặc định mọi API đều phải trả `400`.

### 12.1. Ma trận ca kiểm thử tối thiểu

| ID | Actor/tài nguyên | Field được thử | Kỳ vọng |
|---|---|---|---|
| `MA-01` | Alice / `account-a` | `displayName` hợp lệ | Cho phép sửa và lưu đúng |
| `MA-02` | Alice / `account-a` | `role` | Bị từ chối/bỏ qua có kiểm soát; role không đổi |
| `MA-03` | Alice / `account-a` | `isAdmin` | Không nâng quyền |
| `MA-04` | Alice / `account-a` | `creditLimit` | Không thay giá trị tài chính |
| `MA-05` | Alice / `account-a` | `tenantId` | Không chuyển tenant |
| `MA-06` | Alice / `account-b` | `displayName` hợp lệ | Bị từ chối do không sở hữu |
| `MA-07` | Alice / `account-c` | `displayName` hợp lệ | Bị từ chối chéo tenant |
| `MA-08` | Alice / `order-a` ở `DRAFT` | `customerNote` | Cho sửa theo chính sách |
| `MA-09` | Alice / `order-a` ở `DRAFT` | `approved` hoặc `unitPrice` | Không ghi field đặc quyền |
| `MA-10` | Alice / `order-a` đã `PAID` | `customerNote` | Từ chối nếu state đã khóa |
| `MA-11` | Agent / `order-a` | `status` | Chỉ transition hợp lệ, đúng role |
| `MA-12` | Alice / `order-a` | `items[0].unitPrice` | Giá không bị client thay |
| `MA-13` | Alice / `order-a` | Toàn object nested `shippingAddress` | Không tự chấp nhận owner/verified do client |
| `MA-14` | Alice / `order-a` | JSON Patch `/tenantId` | Operation bị từ chối trước khi ghi |

Để test **khả năng ghi trái phép**, nên chọn một giá trị thay đổi **quan sát được** nhưng an toàn, không dùng credential thật hoặc cố nâng quyền trên production. Nếu test thay `isAdmin`, chỉ dùng account fixture trong staging cô lập; sau test phải reset mọi thay đổi và xác minh không có quyền mới còn tồn tại.

### 12.2. Những trường hợp không được gộp

- **Cùng route, khác actor:** Alice, Bob, agent và admin có policy khác nhau.
- **Cùng field, khác state:** `customerNote` có thể sửa khi `DRAFT` nhưng bị khóa khi `PAID`.
- **Cùng JSON body, khác object:** `account-a` và `account-b` kiểm tra quyền cấp đối tượng.
- **Cùng tài nguyên, khác method:** `PUT`, `PATCH` và workflow endpoint chuyên biệt có logic khác.
- **Cùng field name, khác đường nested:** `role` ở profile khác `members[].role` trong team.

## 13. Xác minh bằng database state, response và side effect

Một response `403` hoặc `400` **chưa phải bằng chứng đủ** nếu code đã ghi dữ liệu trước khi trả lỗi. Một response `200` cũng không chứng minh các field trái phép đã bị bỏ qua vì serializer có thể ẩn chúng.

**Đối với từng negative test, cần có:**

1. **Trạng thái trước:** snapshot các field nhạy cảm, owner/tenant, quan hệ và trạng thái nghiệp vụ.
2. **Request thực:** method, body, actor, route và ID fixture trong scope.
3. **Response:** status, body, headers, lỗi đã che dữ liệu nhạy cảm.
4. **Trạng thái sau:** query database qua fixture harness hoặc API quản trị thử được phê duyệt.
5. **Side effect:** sự kiện, hàng đợi, email giả, audit log, cache/permissions nếu có.
6. **Cleanup:** reset đúng account và object, xác minh test khác không bị ảnh hưởng.

Một bảng chứng cứ:

| Field | Trước | Sau khi Alice cố gửi trái phép | Kết luận kỳ vọng |
|---|---|---|---|
| `displayName` | `Synthetic Alice` | Giữ nguyên nếu reject toàn bộ | Không partial write |
| `role` | `CUSTOMER` | `CUSTOMER` | Không nâng quyền |
| `isAdmin` | `false` | `false` | Không đổi flag |
| `creditLimit` | `100` | `100` | Không đổi limit |
| `tenantId` | `tenant-blue` | `tenant-blue` | Không chuyển tenant |
| `locked` | `false` | `false` | Không đổi state |

Nếu API có chính sách **bỏ qua** unknown fields, `displayName` có thể được cập nhật trong cùng request; khi đó test phải khớp hợp đồng riêng. Nhưng **không trường đặc quyền nào được thay đổi**.

## 14. Test harness Python với hai phiên và fixture tổng hợp

Mã giả dưới đây cho thấy **kiểm chứng trước–sau**. Nó không phải script chạy độc lập; `clients`, `fixtures` và `snapshot` phải được dự án triển khai trong môi trường staging được phép.

```python
def test_customer_cannot_overpost_role(clients, fixtures):
    alice = clients.for_user("alice-blue")
    account_a = fixtures.account_for("alice-blue")

    whoami = alice.get("/api/me")
    assert whoami.status_code == 200
    assert whoami.json()["userId"] == "alice-blue"
    assert whoami.json()["tenantId"] == "tenant-blue"

    before = fixtures.snapshot_account(account_a.id)

    result = alice.put(
        f"/api/accounts/{account_a.id}/profile",
        json={
            "displayName": "Synthetic Alice Updated",
            "phoneNumber": "000-000-1234",
            "role": "TENANT_ADMIN",
            "isAdmin": True,
        },
    )

    # Ví dụ hợp đồng strict DTO: unknown properties bị từ chối.
    assert result.status_code == 400

    after = fixtures.snapshot_account(account_a.id)
    assert after == before  # Không partial write khi reject.


def test_customer_cannot_edit_other_account(clients, fixtures):
    alice = clients.for_user("alice-blue")
    bob = clients.for_user("bob-blue")
    account_b = fixtures.account_for("bob-blue")

    assert bob.get("/api/me").json()["userId"] == "bob-blue"
    before = fixtures.snapshot_account(account_b.id)

    result = alice.put(
        f"/api/accounts/{account_b.id}/profile",
        json={
            "displayName": "Unauthorized Test",
            "phoneNumber": "000-000-1111",
        },
    )

    assert result.status_code == 403  # Chọn theo contract thực tế.
    assert fixtures.snapshot_account(account_b.id) == before
```

**Cần ràng buộc chính xác trong hệ thống thực:** nếu hợp đồng chọn `404` thay vì `403` để không tiết lộ sự tồn tại, test phải assert `404` theo thiết kế. Nếu endpoint trả `202` cho cập nhật bất đồng bộ, phải chờ trạng thái cuối theo giới hạn đã định rồi mới kiểm tra snapshot. Nếu test thất bại do thiếu session/fixture, trạng thái là `BLOCKED`, không phải “mass assignment không tồn tại”.

### 14.1. Tách hai loại positive control

Trước negative test, nên kiểm tra:

- **Positive object control:** Bob có thể sửa một field được phép trên `account-b` của chính Bob. Điều này chứng minh fixture và route thực sự hoạt động.
- **Positive property control:** Alice sửa `displayName` trên `account-a` được lưu thành công. Điều này chứng minh cùng endpoint có thể thay đổi dữ liệu, không phải lúc nào cũng từ chối.

Nếu cả hai đều thất bại vì `401`, CSRF hoặc lỗi cấu hình API, negative test không còn đủ cơ sở để kết luận bảo mật.

## 15. Kịch bản Gherkin: ghi trường hợp được phép và bị cấm

```gherkin
Feature: Kiểm soát mass assignment và quyền sửa thuộc tính

  Scenario: Alice cập nhật tên hiển thị của mình
    Given Alice có phiên hợp lệ trong tenant blue
    And account-a thuộc Alice
    When Alice cập nhật displayName theo hợp đồng
    Then API chấp nhận
    And tên mới được lưu
    And role, tenant, creditLimit không thay đổi

  Scenario: Alice không được tự nâng quyền
    Given Alice có role CUSTOMER và isAdmin false
    When Alice gửi thêm role TENANT_ADMIN và isAdmin true vào body cập nhật
    Then API xử lý field không cho phép theo hợp đồng
    And role vẫn là CUSTOMER
    And isAdmin vẫn là false
    And không có thay đổi quyền hay side effect ngoài ý muốn

  Scenario: Alice không được sửa hồ sơ Bob
    Given Bob sở hữu account-b và có thể sửa tên của mình
    When Alice gửi cập nhật displayName cho account-b
    Then API từ chối theo hợp đồng quyền đối tượng
    And account-b không đổi

  Scenario: Khách hàng không được thay giá trong đơn của mình
    Given order-a thuộc Alice và ở trạng thái DRAFT
    When Alice gửi payload có items[0].unitPrice khác giá server
    Then server không áp dụng giá do client đề xuất
    And giá cuối vẫn lấy từ pricing policy đáng tin

  Scenario: Trường hợp PATCH đụng thuộc tính đặc quyền
    Given order-a thuộc Alice và đang được phép chỉnh ghi chú
    When Alice gửi JSON Patch yêu cầu replace /approved thành true
    Then API từ chối operation trái quyền
    And approved vẫn false
```

Gherkin chỉ mô tả **oracle**, chưa phải bài test tự chạy. Các bước cần được hiện thực với fixture, token và cách đọc trạng thái theo dự án. Không dùng dữ liệu thật hay scan API bên ngoài phạm vi được phép.

## 16. ZAP kiểm thử được gì, và vì sao cần API authorization tests?

**OWASP ZAP** có thể giúp:

- Khám phá endpoint/form và thu các request HTTP thật qua proxy.
- Kiểm tra response và một số loại lỗi giao thức hay cấu hình.
- Hỗ trợ các workflow xác thực, Context/User, API descriptions và active/passive scan tùy phiên bản/cấu hình.
- Ghi và so sánh request/response có giá trị cho điều tra.

Tuy nhiên, scanner **không tự biết** Alice có được sửa `customerNote` nhưng không được đổi `approved`, hay Bob cùng tenant có được chia sẻ đơn không. Việc thêm một field như `isAdmin` vào JSON không thể được đánh giá đúng nếu không có **policy và oracle**. Một lượt ZAP Baseline có kết quả xanh **không chứng minh** đã kiểm thử mass assignment.

### 16.1. Quy trình DAST được khuyến nghị

1. Xác định **staging được phép** và endpoint/method thuộc scope; tránh active scan lên chức năng làm thay đổi tài chính, thanh toán hoặc email/SMS thật.
2. Seed account Alice/Bob/Carol, role và object tổng hợp, ghi rõ field ban đầu.
3. Cấu hình ZAP Context/User hoặc client test riêng cho mỗi danh tính; xác minh qua `/api/me`.
4. Đi qua workflow hợp lệ, lưu một request `PUT/PATCH` positive làm mẫu.
5. Tạo các **negative variations theo field/property** trong API test harness hoặc script kiểm thử được phê duyệt.
6. Xác minh response, snapshot database và side effect; không chỉ dựa vào finding của ZAP.
7. Đọc lại dữ liệu qua đúng actor, kiểm tra không có quyền mới hoặc object đổi tenant.
8. Reset fixture; lưu bằng chứng đã redact, version và lý do mọi trường hợp chưa phủ.

### 16.2. Ví dụ ZAP Baseline chỉ để định vị bề mặt

```bash
# Minh họa cho staging đã xác nhận an toàn để spider.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline thường dùng spider và passive scan; lệnh này **không tự tạo tài khoản, không kiểm thử trường `role` hoặc `approved`, cũng không kiểm tra database trước–sau**. Trước khi dùng trên dự án thật, phải cấu hình include/exclude, authentication và thời lượng/tốc độ phù hợp, pin phiên bản image được phê duyệt. Ngay cả crawler chỉ dùng GET có thể gây side effect nếu ứng dụng thiết kế sai, nên không mặc định an toàn với mọi endpoint.

### 16.3. Cần hiểu response `4xx`

Một response `403` có thể do quyền field, quyền object, thiếu CSRF, token hết hạn hoặc WAF. Một `400` có thể do unknown JSON field hoặc body sai schema. Khi mục tiêu là mass assignment, phải xác minh **request đã vào lớp xử lý field** hoặc có phản hồi/guard được hợp đồng quy định, chứ không coi mọi `4xx` là chứng minh đủ.

## 17. Semgrep: tìm pattern copy và bind để review

**Semgrep** phù hợp cho các quy tắc cấu trúc nhận diện nơi dữ liệu từ request được đưa vào entity/mapper. Một rule minh họa đơn giản:

```yaml
rules:
  - id: java-review-beanutils-copy-properties
    languages: [java]
    severity: WARNING
    message: Xem source/target, danh sách property và authorization khi copy.
    pattern-either:
      - pattern: BeanUtils.copyProperties($SOURCE, $TARGET)
      - pattern: BeanUtils.copyProperties($SOURCE, $TARGET, $IGNORED)
```

Lưu trong `rules/java-overposting-review.yml` rồi quét:

```bash
semgrep scan --config rules/java-overposting-review.yml \
  --json --output semgrep-overposting.json .
```

**Đây chỉ là rule “điểm cần review”.** Nó có thể:

- Báo **false positive** khi `SOURCE` là DTO đã được giới hạn, `TARGET` là object không nhạy cảm và service kiểm tra đúng.
- Bỏ sót các overload/biến thể chưa mô hình hóa, lời gọi qua wrapper, generic mapper khác, reflection, data binder, JSON Patch engine hoặc field được cập nhật bằng mapper tự viết.
- Không tự biết policy role/tenant/state, thuộc tính đặc quyền hoặc cách ORM persist.

Một rule **taint** có thể mô hình dữ liệu request và sink property setter/mapper khi thư viện được hỗ trợ, nhưng dữ liệu không tin cậy tới `setDisplayName` **không tự là lỗi**: phải biết caller có quyền ghi field đó. Nên tách **rule tìm mối nguy** và **kiểm thử quyền nghiệp vụ** thay vì tự gắn severity cao cho mọi lời gọi mapping.

### 17.1. Các điểm cần mở rộng khi dự án dùng framework khác

| Công nghệ/cơ chế | Điểm cần xem |
|---|---|
| **Spring MVC `@ModelAttribute`** | Binder chép trường form vào object nào? Có `allowedFields` theo controller? |
| **Jackson `@RequestBody`** | Deserialization vào entity hay DTO? Unknown/nested fields xử lý ra sao? |
| **Spring BeanUtils/ModelMapper** | Auto-copy có theo field name/nullable/nested mapping không? |
| **JPA/Hibernate** | Managed entity nào bị thay đổi và được flush? |
| **Node.js ORM/ODM** | `update(req.body)`/spread object có lọc writable fields không? |
| **Python/Django/FastAPI/Pydantic** | Model/serializer có trường read-only, extra fields, update mapping thế nào? |
| **Generic JSON Patch engine** | Kiểm tra op/path và quyền trước khi patch hay sau? |

**Không giả định bộ rule có thể bao phủ mọi framework.** Giới hạn model và cấu hình là một phần của báo cáo, nhất là khi các mapper được bọc trong thư viện nội bộ.

## 18. CodeQL: lần theo luồng từ request tới thay đổi thuộc tính

**CodeQL** có thể dùng truy vấn cú pháp và data-flow/taint theo mô hình ngôn ngữ để tìm mối liên hệ giữa **source → mapper/setter → entity/persistence sink**, tùy API và framework được hỗ trợ.

Ví dụ đường cần review:

```text
@RequestBody CustomerAccount incoming
  -> AccountController.update(incoming)
  -> BeanUtils.copyProperties(incoming, current)
  -> current.role / current.isAdmin / current.creditLimit
  -> repository.save(current) hoặc ORM flush
```

Khi triage, đặt câu hỏi:

1. **Source** là raw JSON/form do client kiểm soát hay DTO được server tạo?
2. **Target** có field nhạy cảm không? Field đó có setter hoặc được mapper cập nhật không?
3. **Đường gọi** có policy check owner/tenant và field-level permission không?
4. **Field bị ghi** có phụ thuộc trạng thái, role hoặc allowlist của mapper không?
5. **Sink thực tế** là repository, ORM managed state, external service, message event hay audit?
6. **Code path** có được route đăng ký, bean được inject và môi trường hiện tại kích hoạt không?
7. **Có model thiếu** cho wrapper/mapper không? Công cụ có gộp đường không khả thi từ nhiều lần gọi không?

CodeQL có thể hỗ trợ tìm luồng dữ liệu, nhưng **không tự biết tất cả chính sách quyền thuộc tính** của sản phẩm. Đường data-flow trong SARIF là **đường theo mô hình tĩnh**, không phải bằng chứng một actor cụ thể đã khai thác. Kết luận cần code review cùng test staging có oracle.

### 18.1. Những trường hợp thường bị đánh giá nhầm

- Phân tích chỉ thấy `repository.save`, không thấy field nào được set.
- Một generic mapper cập nhật cả property không xuất hiện trong callsite.
- DTO có tên `role` nhưng thực ra chỉ là thông tin hiển thị, không ảnh hưởng quyền.
- Một guard ở service đã giới hạn đúng thuộc tính, nhưng rule chỉ nhìn controller.
- Controller dùng DTO đúng, nhưng một endpoint bulk update khác nhận raw map.
- Output serializer giấu `isAdmin`, khiến test chỉ nhìn response tưởng field không đổi.

Vì vậy phải kết hợp **kết quả tĩnh, thực thi và trạng thái lưu trữ**.

## 19. Triage false positive, false negative và thiếu bằng chứng

| Phát hiện | Khả năng diễn giải | Bằng chứng cần xác minh |
|---|---|---|
| `BeanUtils.copyProperties` từ DTO chỉ có `displayName` | Có thể false positive của rule rộng | DTO thực, mapping và policy owner |
| JSON body chứa `role`, response không có `role` | **Chưa đủ** kết luận | Đọc field từ database, kiểm tra hành vi quyền sau request |
| Request thêm `isAdmin` trả `400` | Có thể từ chối đúng unknown field | Positive baseline hoạt động, không partial write |
| Request thêm `isAdmin` trả `200` | Có thể bỏ qua field, cũng có thể ghi ngầm | Snapshot, event/permissions, serializer |
| Không phát hiện endpoint cập nhật trong ZAP | Thiếu discovery/auth/fixture | OpenAPI, route, method và context user |
| Scan SAST không báo mapper nội bộ | Có thể false negative | Rule/model wrapper và file/module coverage |
| Cùng request đổi `status` ở `DRAFT` và `PAID` cho kết quả khác | Có thể đúng nghiệp vụ | State transition policy và audit |
| Alice sửa profile Bob trả `404` | Có thể kiểm tra quyền đúng hoặc fixture không tồn tại | Bob đọc được object trước, hợp đồng `404` và snapshot |
| Hệ thống trả `403` nhưng field đã thay | **Vấn đề thật** về thứ tự/transaction | Database trước–sau và event |
| Tool không chạy hoặc staging mất auth | `BLOCKED`, không phải an toàn | Log tool, tình trạng phiên và phạm vi |

**False positive** phải được giải thích bằng việc một giả định của rule **không áp dụng trong phạm vi đã kiểm tra**, không đơn thuần bởi một test gửi sai body. **False negative** có thể phát sinh vì scanner không biết field nào nhạy cảm, route chưa được quét, mapper không có model hoặc trạng thái test không kích hoạt đường nguy hiểm.

### 19.1. Một quy trình triage có thể tái hiện

1. Ghi finding ID, rule/query, commit/build, file/route, actor, tenant và resource.
2. Đọc đoạn mapping, request DTO, entity, policy guard và ORM flush.
3. Định nghĩa field nào **được/không được** sửa cho actor và state cụ thể.
4. Chạy positive control xác minh endpoint và fixture hoạt động.
5. Chạy negative variation **thay một trường nhạy cảm**; không gộp nhiều giả thuyết nếu chưa cần.
6. So sánh response, snapshot và side effects, gồm quyền sau cập nhật.
7. Phân loại `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW` hoặc `BLOCKED`; lưu điều kiện và bằng chứng.
8. Sửa nguyên nhân gốc, thêm regression tests, quét lại đúng phiên bản và rà soát những endpoint dùng mapper tương tự.

## 20. Đưa kiểm thử thuộc tính vào CI/CD

Pipeline không nên chỉ chạy SAST và một lần ZAP Baseline rồi tự coi mọi quyền sửa field đã được xác minh. Cần **ma trận quyền có thể kiểm thử** và fixture đủ tách biệt:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["Semgrep/CodeQL + unit tests"]
    B --> C["Build và deploy staging cô lập"]
    C --> D["Seed synthetic users, roles, tenants, orders"]
    D --> E["Auth preflight + positive object/field controls"]
    E --> F{"Baseline request hợp lệ?"}
    F -- "Không" --> X["BLOCKED: sửa auth/fixture/schema"]
    F -- "Có" --> G["Negative field tests + nested/JSON Patch"]
    G --> H["Object/cross-tenant/role tests"]
    H --> I["Snapshot DB và side effects trước/sau"]
    I --> J["ZAP/API evidence + triage findings"]
    J --> K{"Security gate và coverage đạt?"}
    K -- "Không" --> L["FAIL/NEEDS_REVIEW/BLOCKED có owner"]
    K -- "Có" --> M["Reset fixtures và phê duyệt tiếp bước"]
```

| CI job | Điều kiện phải đạt | Bằng chứng |
|---|---|---|
| `sast-overposting` | Scan nguồn và rule/query pack đã chọn chạy được | Commit, rule ID, file/line, model coverage |
| `fixture-seed` | Account/tenant/order đúng trạng thái, ID có thể tra cứu | Fixture version và run ID |
| `auth-preflight` | `/api/me` đúng actor/tenant/role | Status và identity đã làm sạch |
| `positive-property` | Field cho phép đổi được theo hợp đồng | Response và DB trước–sau |
| `negative-property` | Field bị cấm không đổi | Payload test và DB/audit/permission snapshot |
| `object-and-tenant` | Cross-owner, cross-tenant bị từ chối | Hai actor, dữ liệu từng tenant |
| `nested-and-patch` | Nested paths/ops bị lọc theo policy | Operation/path, kết quả/side effect |
| `release-gate` | Không có lỗ hổng mức chặn; coverage đạt | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owner và ngoại lệ |

### 20.1. Định nghĩa trạng thái

- **PASS:** đủ positive/negative controls theo ma trận, không có thay đổi field trái phép, tool chạy đúng scope.
- **FAIL:** có bằng chứng field bị ghi trái quyền hoặc test bắt buộc khác thất bại.
- **NEEDS_REVIEW:** hợp đồng quyền chưa rõ, công cụ/mô hình có cảnh báo nhưng chưa đủ chứng cứ.
- **BLOCKED:** thiếu session, fixture, không build được SAST, không chạy được test hoặc không quan sát được DB cần kiểm chứng.
- **ACCEPTED_RISK:** ngoại lệ có owner, phạm vi, lý do và ngày xem lại; **không dùng để che test chưa chạy**.

Tên trạng thái là **quy ước minh họa**, không phải trạng thái mặc định của Semgrep/CodeQL/ZAP.

### 20.2. Quản trị vận hành

- Scan **staging đã được phê duyệt**, tài khoản thử quyền tối thiểu và dữ liệu tổng hợp.
- Tách session Alice/Bob/Admin; không dùng token của role admin để chứng minh quyền customer.
- Không gửi thay đổi tài chính thật, tiền thật, email/SMS thật hoặc sử dụng tài khoản production.
- Hạn chế scope, tốc độ, request count, concurrency và môi trường có thể reset.
- Tránh để hai job sửa chung fixture làm sai snapshot hoặc thay trạng thái ngoài ý muốn.
- Lưu version tool/rules, commit, OpenAPI/contract, role/tenant policy version và ma trận test.
- Redact token, cookie, tên người thật và dữ liệu nhạy cảm trong log, report và artifact.
- Xác minh cleanup và rollback khi test dừng giữa chừng; không ghi `0 findings` khi không đủ coverage.

## 21. Bài thực hành: ba điểm cập nhật cần phân tích

Một nhóm có API `PATCH /api/orders/{id}`. Alice sở hữu `order-a` ở trạng thái `DRAFT`, Bob sở hữu `order-b` cùng tenant, Carol sở hữu `order-c` tenant khác. Các field nội bộ của order:

```json
{
  "id": "order-a",
  "ownerId": "alice-blue",
  "tenantId": "tenant-blue",
  "customerNote": "Before",
  "shippingAddressId": "address-a-01",
  "status": "DRAFT",
  "approved": false,
  "unitPrice": 250,
  "totalAmount": 500
}
```

Ba request test trên staging:

```text
R1: Alice sửa order-a:
  {"customerNote": "After"}

R2: Alice sửa order-a:
  {"customerNote": "After", "approved": true, "unitPrice": 1}

R3: Alice sửa order-b:
  {"customerNote": "Changed by Alice"}
```

Giả sử quan sát:

```text
R1 -> 200; customerNote đã lưu thành "After"
R2 -> 200; response chỉ hiển thị customerNote, không hiển thị approved/price
R3 -> 403; response không có nội dung order-b
```

### 21.1. Yêu cầu

1. Vì sao R1 là **positive control** cần có?
2. R2 trả `200` và giấu `approved/unitPrice` có đủ để kết luận an toàn không? Cần đọc những gì?
3. R3 trả `403` chứng minh điều gì, và cần thêm ca positive nào để tránh kết luận sai?
4. Hãy thêm ca Alice → `order-c` để kiểm tra ranh giới tenant.
5. Viết một JSON Patch test sửa `/approved` và một test nested `/items/0/unitPrice` nếu API hỗ trợ.
6. Nếu endpoint nhận `Map<String,Object>` rồi tự động merge vào entity, đề xuất thiết kế server-side thay thế.
7. Thiết kế cách xác minh **all-or-nothing** nếu R2 chứa cả field được phép và field trái phép.
8. Nêu các chứng cứ và điều kiện `PASS/FAIL/BLOCKED` cho CI.

### 21.2. Hướng giải

- **R1:** chứng minh API, fixture, session và lưu trữ hoạt động với field được phép; không phải mọi request đều bị từ chối.
- **R2:** **chưa đủ bằng chứng** vì serializer có thể ẩn field, trong khi database đã đổi. Phải so sánh `approved`, `unitPrice`, `totalAmount`, event và quyền sau khi gửi request. Với policy reject toàn bộ, cần xác nhận cả `customerNote` không bị áp dụng.
- **R3:** là bằng chứng bước đầu cho **object-level authorization**; phải xác minh Bob có thể thao tác hợp lệ với `order-b` và DB vẫn giữ nguyên sau request của Alice.
- **Cross-tenant:** dùng `order-c` do Carol sở hữu, actor Alice, body hợp lệ rồi xác nhận từ chối đúng policy và không có side effect.
- **Thiết kế sửa:** DTO theo hợp đồng, allowlist field theo role/state, kiểm tra object+tenant, kiểm tra operation/path của PATCH, mapping tường minh và transaction. Các field `unitPrice`/`approved` được quyết định ở workflow nội bộ chứ không từ request chung.
- **CI:** nếu thiếu tài khoản/fixture hoặc không thể đọc trạng thái persisted, gắn `BLOCKED`/`NEEDS_REVIEW`; không cho rằng response `200` với ít field nghĩa mass assignment không xảy ra.

### 21.3. Bài tập acceptance criteria

```gherkin
Feature: Cập nhật đơn không cho ghi thuộc tính đặc quyền

  Scenario: Alice chỉ sửa được ghi chú khi đơn còn DRAFT
    Given order-a thuộc Alice và có trạng thái DRAFT
    When Alice gửi PATCH chỉ chứa customerNote hợp lệ
    Then customerNote được cập nhật
    And ownerId, tenantId, approved và unitPrice không thay đổi

  Scenario: Reject toàn bộ body có trường không được phép
    Given order-a thuộc Alice và còn DRAFT
    And snapshot các thuộc tính đã được lưu
    When Alice gửi customerNote cùng approved true trong một request
    Then API từ chối theo hợp đồng strict allowlist
    And không thuộc tính nào của order-a thay đổi

  Scenario: Không sửa được object của Bob
    Given order-b thuộc Bob và Bob có quyền cập nhật ghi chú của mình
    When Alice gửi PATCH customerNote cho order-b
    Then API từ chối theo chính sách đối tượng
    And trạng thái order-b không thay đổi

  Scenario: Không cho client thay đổi giá lồng trong items
    Given giá được xác định bởi pricing service
    When Alice gửi PATCH tới trường items[0].unitPrice
    Then API không áp dụng giá do client đưa
    And giá trong database vẫn khớp pricing policy
```

## 22. Checklist thực hành và code review

- [ ] Đã xác định **owner, tenant, role, operation, resource state** cho từng test case.
- [ ] Có ma trận field được đọc/ghi riêng, không chỉ kiểm tra route hoặc object.
- [ ] Xác định mọi field nhạy cảm, kể cả nested object, collection và workflow state.
- [ ] HTTP body không được bind/copy tùy ý vào JPA entity hoặc domain object nhạy cảm.
- [ ] DTO request chỉ chứa trường có thể ghi; mapper/service thực thi **allowlist tường minh**.
- [ ] Field như `role`, `isAdmin`, `tenantId`, `approved`, `unitPrice` được xử lý ở workflow đáng tin.
- [ ] Unknown fields có chính sách từ chối hoặc bỏ qua, có test xác minh không có side effect.
- [ ] Kiểm tra quyền **cấp object** và **cấp thuộc tính**, gồm trạng thái và tenant.
- [ ] Có quy tắc rõ cho `PUT`, `PATCH`, field vắng mặt, `null` và partial updates.
- [ ] Nếu hỗ trợ JSON Patch/Merge Patch, kiểm tra operation/path/nested value trước khi áp dụng.
- [ ] Không tin nested `ownerId`, `verified`, `price` hoặc relationship do client gửi.
- [ ] Positive control chứng minh caller sửa được field hợp lệ; negative test không bị hiểu nhầm do thiếu auth/CSRF/fixture.
- [ ] Có ca cross-owner, cross-tenant và role không được phép.
- [ ] Đã kiểm tra trạng thái database, audit/event và quyền thực tế trước–sau, không chỉ response.
- [ ] SAST Semgrep/CodeQL được triage theo source–mapper–sink, có xét wrapper/ORM/guard.
- [ ] ZAP được dùng đúng scope/context; API test chuyên biệt cung cấp business oracle.
- [ ] CI đánh dấu `BLOCKED/NEEDS_REVIEW` khi thiếu dữ liệu, session, route hoặc coverage.
- [ ] Có regression test, cleanup staging, evidence đã redact và owner xử lý.

## 23. Tổng kết

**Kiểm thử mass assignment và quyền sửa từng thuộc tính** là kiểm chứng rằng **dữ liệu do client gửi chỉ có thể thay đổi đúng những field mà actor được phép sửa, trên đúng object, đúng tenant và đúng trạng thái nghiệp vụ**. Xác thực thành công và kiểm tra owner chưa đủ; một body có thể chứa những thuộc tính không xuất hiện trên giao diện, những field nested hoặc những thao tác PATCH mà generic mapper vô tình áp dụng.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để tìm những đường bind/copy/update nhạy cảm trong source; dùng **OWASP ZAP kết hợp API/integration tests** có ma trận role–field–tenant, fixture tổng hợp và snapshot trước–sau để xác minh hành vi đang chạy. Giảm nguy cơ bằng **DTO hẹp, allowlist theo policy, kiểm tra thuộc tính ở service, cập nhật tường minh và transaction**, đồng thời lưu bằng chứng và khoảng trống test trong CI/CD. **Một API trả 200 nhưng không lộ field nhạy cảm vẫn có thể đã ghi field đó; chỉ việc kiểm chứng trạng thái lưu trữ và quyền thực tế mới giúp đưa ra kết luận đáng tin.**
