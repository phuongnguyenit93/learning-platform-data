# Kiểm thử dữ liệu trả về vượt nhu cầu và thuộc tính nhạy cảm

## Mục tiêu bài học

Một API có thể xác thực tài khoản đúng, giới hạn quyền truy cập endpoint đúng và vẫn để lộ thông tin vượt nhu cầu. Ví dụ, màn hình danh sách nhân viên chỉ cần **mã hiển thị, tên và ảnh đại diện**, nhưng API lại trả toàn bộ đối tượng từ database, bao gồm email riêng, số điện thoại, ghi chú nội bộ, trạng thái kiểm duyệt hoặc thông tin bí mật của tài khoản. Giao diện frontend có thể không hiển thị các trường đó, nhưng người gọi vẫn đọc được chúng trong HTTP response.

Đó là vấn đề **dữ liệu trả về quá mức (excessive data exposure)**. Trong hệ thống có nhiều vai trò và tài nguyên, nó còn liên quan đến việc không kiểm soát **quyền truy cập từng thuộc tính của đối tượng**. Bảo vệ endpoint hoặc chỉ ẩn trường trong giao diện **không đủ**: server phải quyết định người gọi được nhận trường nào trước khi tạo response.

Bài học thuộc chương **Bảo mật API** của module **DEVSECOPS_SAST_DAST**, kết hợp tư duy **SAST** (Semgrep, CodeQL) để tìm đường dữ liệu trong mã và **DAST** (OWASP ZAP, kiểm thử HTTP/API) để quan sát thực tế. Sau bài học, bạn có thể:

- Phân biệt dữ liệu cần cho chức năng với dữ liệu nhạy cảm hoặc chỉ dành cho vai trò khác.
- Giải thích quan hệ giữa **Excessive Data Exposure**, **Broken Object Property Level Authorization (BOPLA)**, **BOLA** và **Broken Function Level Authorization (BFLA)**.
- Xây dựng hợp đồng response theo **operation, principal, role, tenant và mục đích sử dụng**.
- Phát hiện lỗi serialize nguyên entity, trả về object lồng nhau, endpoint batch, GraphQL field và các nguồn rò rỉ ngoài body.
- Viết ví dụ server-side DTO, projection, allowlist trường và kiểm tra quyền đúng mức.
- Tạo ma trận kiểm thử DAST với nhiều tài khoản thử; đọc JSON/header và xác minh từng trường được phép.
- Triage false positive/false negative, thiết kế test hồi quy và tích hợp vào CI/CD với bằng chứng đã khử thông tin nhạy cảm.

## 1. Thế nào là “trả về vượt nhu cầu”?

Một response là **vượt nhu cầu** khi nó chứa dữ liệu mà người gọi hoặc chức năng hiện tại **không cần và/hoặc không được phép biết** theo hợp đồng API và chính sách bảo mật. Có hai câu hỏi bổ sung:

1. **Tối thiểu hóa dữ liệu:** chức năng này cần trả trường nào để hoạt động?
2. **Phân quyền thuộc tính:** principal này có quyền nhận chính những trường đó trên đối tượng này không?

Ví dụ dữ liệu mẫu:

~~~json
{
  "id": "user-test-101",
  "displayName": "Lan Demo",
  "avatarUrl": "/assets/avatar-demo.png",
  "email": "lan-demo@example.test",
  "phone": "000-000-000",
  "passwordHash": "[REDACTED_TEST_HASH]",
  "mfaSecret": "[REDACTED_TEST_SECRET]",
  "internalRiskScore": 72,
  "supportNotes": "Dữ liệu ghi chú tổng hợp",
  "tenantId": "tenant-test-a"
}
~~~

Màn hình hồ sơ công khai có thể chỉ cần **id, displayName, avatarUrl**. API dành cho chính chủ tài khoản có thể cần thêm **email** theo yêu cầu nghiệp vụ. Một nhân viên hỗ trợ được ủy quyền có thể cần một số **supportNotes**, nhưng vẫn không được nhận passwordHash, mfaSecret hoặc token khôi phục.

**Chú ý:** các trường passwordHash và mfaSecret trong ví dụ là giá trị giả đã che. Trong hệ thống thật, ngay cả password hash cũng là dữ liệu nhạy cảm và **không nên được gửi ra response chỉ vì chủ tài khoản đã đăng nhập**.

### Vì sao frontend ẩn trường không bảo vệ dữ liệu?

~~~mermaid
flowchart LR
    DB["Database: đối tượng có trường nội bộ"] --> API["Backend API"]
    API --> R["JSON response: nhiều trường"]
    R --> UI["UI chỉ hiển thị tên + avatar"]
    R --> CLIENT["Người gọi xem Network/API response"]
    CLIENT --> LEAK["Trường thừa vẫn quan sát được"]
~~~

Một người có quyền đọc response có thể dùng DevTools, client HTTP hoặc SDK để xem toàn bộ JSON, dù ứng dụng web chỉ render ba trường. Vì vậy **ẩn thành phần UI hoặc xóa trường bằng JavaScript sau khi tải không phải là phân quyền server-side**.

## 2. Phân biệt excessive data exposure với các lỗi quyền khác

Theo tên gọi của **OWASP API Security Top 10 phiên bản 2019**, **API3:2019 Excessive Data Exposure** nêu rủi ro API trả quá nhiều thuộc tính và dựa vào client để lọc. Ở **OWASP API Security Top 10 năm 2023**, nhóm tương ứng được mở rộng dưới **API3:2023 Broken Object Property Level Authorization**, bao gồm các rủi ro **đọc thuộc tính không được phép** và **ghi thuộc tính không được phép** (mass assignment trước đây được nêu riêng). Không nên dùng các nhãn này như thể chúng là hai lỗi hoàn toàn độc lập trong mọi bối cảnh.

| Khái niệm | Ranh giới bảo vệ | Ví dụ minh họa |
| --- | --- | --- |
| **Excessive Data Exposure** | Dữ liệu response so với nhu cầu thực tế | GET /users trả cả ghi chú nội bộ dù UI chỉ cần tên |
| **BOPLA (property-level)** | Quyền đọc/ghi từng thuộc tính của object | USER đọc được internalRiskScore; hoặc sửa được isAdmin qua body |
| **BOLA (object-level)** | Quyền với **đối tượng cụ thể** | User A xem hồ sơ riêng của User B |
| **BFLA (function-level)** | Quyền thực hiện **chức năng/operation** | USER gọi được chức năng xuất dữ liệu dành cho ADMIN |
| **Sensitive data exposure qua vận hành** | Bí mật đi qua header, log, cache, report | Token hoặc dữ liệu cá nhân xuất hiện trong log CI hay error response |

Một sự cố có thể liên quan nhiều lớp. Nếu user A đọc được hồ sơ B **và** response của B chứa mfaSecret, có cả vấn đề quyền trên **đối tượng** lẫn quyền với **thuộc tính**. Khi triage nên mô tả hai nguyên nhân và hai tác động, tránh đóng một finding rồi bỏ sót phần còn lại.

### Trả dư dữ liệu không tự động đồng nghĩa đã xảy ra rò rỉ công khai

Nếu endpoint chỉ dành cho admin nhưng trả quá nhiều trường, cần xem **admin có thật sự được phép thấy những trường đó hay không**. Nếu đối tượng chỉ có thông tin công khai theo thiết kế, trả một vài trường không dùng tới có thể là vấn đề tối thiểu hóa dữ liệu, kích thước response hoặc hợp đồng API chứ chưa chắc là một lỗ hổng nhạy cảm. **Bằng chứng, chính sách và đối tượng dữ liệu** quyết định mức độ.

## 3. Phân loại thuộc tính trước khi kiểm thử

Nên lập **data classification** cho từng thuộc tính hoặc nhóm thuộc tính. Không chỉ dựa vào tên field: cùng một trường email có thể công khai trong danh bạ nghề nghiệp nhưng riêng tư trong hệ thống y tế.

| Nhóm | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| Công khai | id công khai, displayName, avatarUrl | Chỉ trả khi cần chức năng; bảo đảm giá trị không tiết lộ định danh nội bộ ngoài dự kiến |
| Chính chủ | email cá nhân, cài đặt thông báo, một phần thông tin liên hệ | Chỉ principal được xác minh và được phép đọc |
| Nội bộ theo vai trò | supportNotes, trạng thái xử lý, cờ kiểm duyệt | Yêu cầu quyền cụ thể như support:notes:read |
| Theo tenant | báo cáo của tổ chức, số liệu tài chính | Kiểm tra quyền với đối tượng và tenant trước khi xuất |
| Bí mật xác thực | passwordHash, mfaSecret, resetToken, apiKey, privateKey | **Không xuất trong API hồ sơ thông thường**, kể cả với chính chủ/admin |
| Định danh/cá nhân nhạy cảm | số giấy tờ, thông tin sức khỏe, địa chỉ riêng | Chỉ xử lý theo mục đích, quy định và quyền đã phê duyệt |
| Dữ liệu kỹ thuật nội bộ | internalFlags, fraudScore, policyDecision, debug metadata | Có thể tiết lộ logic nội bộ hoặc trạng thái xử lý; phải xem chính sách |

### Một bảng mục đích–thuộc tính

| Operation | Ai gọi? | Trường dự kiến trả | Trường không được trả |
| --- | --- | --- | --- |
| GET /api/users/{id}/public | Anonymous hoặc user đã đăng nhập | id, displayName, avatarUrl | email riêng, ghi chú hỗ trợ, token |
| GET /api/me | Chính chủ | id, displayName, avatarUrl, email | passwordHash, mfaSecret, supportNotes |
| GET /api/support/users/{id} | SUPPORT có quyền trên đối tượng | id, displayName, email được phép, supportNotes theo policy | passwordHash, resetToken, mfaSecret |
| GET /api/admin/users | ADMIN quản trị danh sách | id, trạng thái, role theo policy | token, khóa, trường nhạy cảm không phục vụ công việc |
| GET /api/reports/tenant | Principal có report:read và thuộc tenant | các số liệu được phê duyệt | dữ liệu cá nhân không cần thiết, dữ liệu tenant khác |

**Quyền “ADMIN” không tự động đồng nghĩa được xem mọi secret**. Cấp quyền theo chức năng, dữ liệu và mức cần biết; nếu cần thao tác bảo mật nhạy cảm, dùng luồng chuyên biệt có audit và kiểm soát riêng.

## 4. Những đường dữ liệu dễ rò khi xây response

### 4.1. Serialize nguyên entity từ database

Một mẫu mã đáng review:

~~~javascript
app.get("/api/me", requireAuthenticatedUser, async (req, res) => {
  const account = await accounts.findOne({ id: req.auth.userId });
  if (!account) {
    return res.sendStatus(404);
  }

  // RỦI RO: trả nguyên document với các thuộc tính nội bộ.
  return res.json(account);
});
~~~

Điểm cần chú ý: **authentication đã tồn tại**, endpoint /me có thể chỉ truy vấn đúng người dùng nhưng **field-level exposure vẫn có thể xảy ra**. Dữ liệu trong collection có thể chứa passwordHash, token recovery, thông tin kiểm soát gian lận, ghi chú hỗ trợ hoặc trường được thêm sau này.

### 4.2. Object spread hoặc DTO tổng quát

~~~javascript
const response = {
  ...account,
  displayLabel: account.displayName
};
res.json(response);
~~~

Việc thêm một trường displayLabel **không xóa các trường khác**. Tương tự, copy toàn bộ object sang “response DTO” bằng một công cụ mapping tự động mà không chỉ định trường cũng có thể đưa dữ liệu ngoài ý định ra client.

### 4.3. Quan hệ lồng nhau và danh sách

~~~json
{
  "orderId": "order-test-001",
  "status": "created",
  "customer": {
    "id": "customer-test-a",
    "displayName": "Demo A",
    "email": "a@example.test",
    "internalNotes": "Nội dung thử"
  },
  "items": [
    {
      "sku": "sample-01",
      "title": "Sample item",
      "supplierInternalCost": 120
    }
  ]
}
~~~

Ngay cả khi object chính chỉ chứa trường hợp lệ, **customer.internalNotes** hoặc **items[].supplierInternalCost** có thể là thông tin thừa. Đánh giá response phải **đệ quy trên object, array, nested DTO**, không chỉ top-level keys.

### 4.4. Endpoint batch, export và lỗi

Một endpoint danh sách có thể dùng mapper an toàn nhưng endpoint xuất CSV hoặc tải báo cáo lại sử dụng serializer khác; một endpoint batch có thể trả tất cả thuộc tính theo mặc định. Cũng phải kiểm tra **error responses**: stack trace, object context, request headers hoặc thông điệp lỗi chi tiết có thể làm lộ dữ liệu không phục vụ client.

### 4.5. Header, redirect và cache

Response body không phải nơi duy nhất có thể lộ thông tin. Các header như **Location**, **Set-Cookie**, **Link**, header debug tùy chỉnh hoặc metadata lỗi có thể chứa định danh hay token. Cache CDN/browser/proxy cấu hình không đúng còn có thể làm response cá nhân hóa bị trả cho người khác.

**Cache-Control: no-store** có thể thích hợp với response rất nhạy cảm, nhưng cache header **không thay thế việc loại trường thừa**. Với dữ liệu phân quyền, cần xét thiết kế cache key, Vary, auth và chính sách của CDN theo kiến trúc.

## 5. Nguyên tắc sửa: chỉ chọn trường server muốn trả

Biện pháp nền tảng là **positive allowlist**: server xác định rõ những thuộc tính hợp lệ trong response của từng operation và từng loại principal. Không dùng danh sách chặn các secret đã biết rồi cho phép mọi trường còn lại.

### 5.1. Cách sửa Node.js/Express bằng response DTO

~~~javascript
function toSelfProfileResponse(account) {
  return {
    id: account.id,
    displayName: account.displayName,
    avatarUrl: account.avatarUrl ?? null,
    email: account.email
  };
}

app.get("/api/me", requireAuthenticatedUser, async (req, res) => {
  const account = await accounts.findOne(
    { id: req.auth.userId },
    {
      projection: {
        _id: 0,
        id: 1,
        displayName: 1,
        avatarUrl: 1,
        email: 1
      }
    }
  );

  if (!account) {
    return res.sendStatus(404);
  }

  res.set("Cache-Control", "no-store");
  return res.json(toSelfProfileResponse(account));
});
~~~

Trong ví dụ:

- **req.auth.userId** phải do middleware xác thực đáng tin cậy cung cấp; không lấy từ body/header client tự khai.
- **projection** giới hạn trường đọc từ MongoDB, giảm dữ liệu không cần thiết di chuyển tới application.
- **toSelfProfileResponse** tạo object mới với danh sách trường rõ ràng, ngăn trường database mới tự tràn vào JSON.
- Response chỉ được tạo cho **chính chủ**; nếu muốn lấy tài khoản của người khác, phải kiểm tra quyền đối tượng riêng.

Đây là mã minh họa, chưa bao gồm đầy đủ xử lý lỗi kết nối, định dạng ID, database index, rate limit và kiểm soát tenant. Projection giúp giảm dữ liệu đi qua ứng dụng nhưng **không thay thế phân quyền**; server vẫn cần bảo đảm query chỉ chọn tài khoản được phép.

### 5.2. Tại sao blacklist kém an toàn?

~~~javascript
// Không khuyến nghị: chỉ xóa hai thuộc tính hiện biết.
const response = { ...account };
delete response.passwordHash;
delete response.mfaSecret;
res.json(response);
~~~

Nếu tuần sau database được thêm **recoveryCodes**, **accessKey** hoặc **fraudDecision**, đoạn code trên có thể tự đưa trường mới ra API. **Allowlist** buộc nhà phát triển xem lại hợp đồng khi muốn công khai một thuộc tính mới.

### 5.3. Không dùng “che chuỗi” thay cho hạn chế dữ liệu

~~~json
{
  "email": "l***@example.test",
  "passwordHash": "[MASKED]",
  "mfaSecret": "[MASKED]"
}
~~~

Masking có thể phù hợp với một số mục đích hiển thị, nhưng việc **vẫn đưa tên trường và metadata bí mật vào response** thường không có lý do. Nếu người dùng không cần trường, **bỏ hẳn trường** là lựa chọn tốt hơn. Với dữ liệu nhạy cảm mà người dùng được phép xem một phần, phải xác định mức che và quyền theo nghiệp vụ; tránh dùng cùng một mask cho mọi loại dữ liệu.

## 6. Ví dụ Java/Spring: DTO và ranh giới serialization

Trong Java/Spring, trả trực tiếp **JPA entity** từ controller có thể làm lộ các property nội bộ khi Jackson serialize object. Ngoài nguy cơ lộ dữ liệu, việc truy cập getter/quan hệ lười tải (lazy loading) có thể tạo side effect hiệu năng hoặc chu kỳ tham chiếu.

### 6.1. Mẫu dễ sai

~~~java
@RestController
class ProfileController {
    private final UserAccountRepository repository;

    ProfileController(UserAccountRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/me")
    UserAccount me(Authentication authentication) {
        // RỦI RO: trả nguyên entity bao gồm property nội bộ.
        return repository.findByUsername(authentication.getName())
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Account not found"));
    }
}
~~~

Giả định endpoint yêu cầu đăng nhập đúng cách. Dù authentication.getName() trỏ đúng tài khoản, việc return entity có thể khiến passwordHash hoặc internalNotes bị serialize nếu getter và cấu hình mapper cho phép.

### 6.2. DTO chỉ chứa thuộc tính phục vụ chức năng

~~~java
public record SelfProfileResponse(
    String id,
    String displayName,
    String avatarUrl,
    String email
) {}

@RestController
class ProfileController {
    private final UserAccountRepository repository;

    ProfileController(UserAccountRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/me")
    SelfProfileResponse me(Authentication authentication) {
        UserAccount account = repository
            .findByUsername(authentication.getName())
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Account not found"));

        // Chỉ chọn trường được phép ở response hiện tại.
        return new SelfProfileResponse(
            account.getId(),
            account.getDisplayName(),
            account.getAvatarUrl(),
            account.getEmail()
        );
    }
}
~~~

**Ưu điểm:** kiểu response công khai danh sách trường một cách tường minh; trường mới trong entity **không tự xuất hiện** trong API. Có thể tạo DTO khác cho hồ sơ công khai, hồ sơ của chính chủ và nghiệp vụ hỗ trợ, với authorization riêng.

**Chú ý:** DTO không bảo đảm an toàn nếu coder đặt secret vào DTO hoặc để principal sai quyền gọi endpoint. Cần test cả **kiểu DTO được serialize** và **đường kiểm tra quyền**. Annotation như @JsonIgnore trên entity có thể hỗ trợ một số trường hợp nhưng không thay thế việc thiết kế DTO/response contract rõ ràng.

### 6.3. Chính sách truy cập theo vai trò và đối tượng

Nếu có endpoint đọc hồ sơ của người khác:

~~~java
@GetMapping("/api/users/{id}/public")
PublicProfileResponse publicProfile(@PathVariable String id) {
    UserAccount account = repository.findById(id)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND, "Not found"));

    return new PublicProfileResponse(
        account.getId(),
        account.getDisplayName(),
        account.getAvatarUrl()
    );
}
~~~

Giả định đã khai báo PublicProfileResponse chỉ chứa id/displayName/avatarUrl và endpoint thật sự được phép công khai các trường này. Nếu ngay cả sự tồn tại của profile cũng bị giới hạn, phải kiểm tra **quyền xem đối tượng** trước khi trả dữ liệu. Với profile riêng tư hoặc dữ liệu theo tenant, không dùng route công khai như một cách né policy.

### 6.4. Quản lý serializer và mapping

- Không dựa vào tên field có chữ private, internal hoặc secret để mặc định serializer sẽ loại bỏ.
- Rà các getter tự sinh, record component, Lombok, annotation Jackson, cấu hình visibility và mapper chung.
- Nếu dùng @JsonView hoặc nhóm serializer khác, test **đúng view** cho từng endpoint và tránh fallback vô tình.
- Không dùng ObjectMapper để serialize toàn bộ entity rồi lọc text kết quả; cách đó dễ sai với nested object.
- Nếu repository thực thi projection sớm, vẫn cần response DTO, không trả projection động do client tự quyết định.

## 7. Phân quyền đọc thuộc tính: hơn cả allowlist tĩnh

Một số trường được phép với chính chủ hoặc SUPPORT nhưng không dành cho người ngoài. Vì thế hợp đồng response có thể khác theo **người gọi**, song không nên tự động trả nhiều trường chỉ vì request có một role chung chung.

### Ví dụ ma trận quyền

| Trường | Anonymous | USER xem người khác | USER xem chính mình | SUPPORT được ủy quyền |
| --- | --- | --- | --- | --- |
| id công khai | Cho phép | Cho phép | Cho phép | Cho phép |
| displayName | Cho phép | Cho phép | Cho phép | Cho phép |
| avatarUrl | Cho phép | Cho phép | Cho phép | Cho phép |
| email riêng | Không | Không | Có, theo policy | Chỉ nếu có quyền hỗ trợ phù hợp |
| phone riêng | Không | Không | Có, nếu chức năng cần | Chỉ nếu chính sách cho phép |
| supportNotes | Không | Không | Không | Chỉ với support:notes:read |
| passwordHash / mfaSecret | Không | Không | Không | Không |

Đây chỉ là ma trận minh họa. Cần có chính sách đã phê duyệt cho mỗi loại dữ liệu; dữ liệu được bảo vệ có thể phụ thuộc tenant, vùng pháp lý, mục đích, trạng thái hồ sơ hoặc mối quan hệ giữa principal và đối tượng.

### Những sai lầm thường gặp

- **Kiểm tra quyền ở UI:** ẩn email nhưng API vẫn trả email.
- **Chỉ kiểm tra role:** SUPPORT có role nhưng không được phép xem ghi chú của tenant khác.
- **Chỉ kiểm tra object ownership:** chính chủ được xem mọi field, kể cả passwordHash.
- **Dùng request query fields để tự quyết:** client thêm fields=secret và server trả mà không kiểm tra từng field.
- **Dùng serializer chung:** response admin và response public dùng cùng một entity, chỉ frontend bỏ bớt trường.

**Nguyên tắc an toàn:** quyền truy cập object, quyền truy cập operation và quyền truy cập property là **ba câu hỏi riêng** cần được thỏa mãn trước khi dữ liệu rời server.

## 8. Trường động, field selector và sparse fieldsets

Nhiều API cho phép client chọn trường để giảm băng thông:

~~~http
GET /api/users/user-test-101?fields=id,displayName HTTP/1.1
Host: staging-api.example.test
Authorization: Bearer REDACTED_TEST_TOKEN
~~~

Feature này **không nguy hiểm nếu server chỉ cho chọn trong tập field mà principal đã được phép đọc**. Nguy cơ xảy ra khi request được chuyển thành projection động mà không kiểm tra quyền:

~~~javascript
// RỦI RO: client tự quyết định mọi field được trả.
const selected = String(req.query.fields || "").split(",");
const projection = Object.fromEntries(selected.map((field) => [field, 1]));
const account = await accounts.findOne({ id: req.params.id }, { projection });
res.json(account);
~~~

Ví dụ có thêm rủi ro đọc sai object nếu req.params.id không được phân quyền.

### Cách thiết kế tốt hơn

1. Server tính **allowedFields** từ operation, principal và đối tượng đã xác minh.
2. Client chỉ được yêu cầu tập con của allowedFields.
3. Trường không được cấp quyền phải bị từ chối hoặc xử lý theo hợp đồng, không được đọc rồi lọc ở frontend.
4. Projection/database query chỉ bao gồm các field được phép.
5. DTO/serializer cuối cùng vẫn có **allowlist**, không mặc định trả mọi property mới.
6. Mọi API version hoặc route alias phải dùng chính sách tương đương.

~~~javascript
const publicFields = new Set(["id", "displayName", "avatarUrl"]);
const selfFields = new Set(["id", "displayName", "avatarUrl", "email"]);

function chooseFields(requested, isSelf) {
  const allowed = isSelf ? selfFields : publicFields;
  const values = requested === undefined
    ? [...allowed]
    : String(requested).split(",").map((value) => value.trim());

  if (values.length === 0 ||
      values.some((field) => !allowed.has(field))) {
    return null;
  }
  return [...new Set(values)];
}
~~~

Hàm trên chỉ minh họa **chọn tập field được phép**. Trong ứng dụng thật phải tính isSelf từ principal/đối tượng do server xác minh, không từ flag client tự gửi, và giới hạn độ dài/độ phức tạp của danh sách requested.

## 9. GraphQL: client chọn field nhưng server vẫn chịu trách nhiệm

GraphQL cho phép client yêu cầu các field cụ thể. Điều này **không tự động giải quyết data exposure**: server phải kiểm soát field nào tồn tại trong schema, resolver nào thực thi và mỗi principal được phép đọc gì.

### 9.1. Schema có field nhạy cảm

~~~graphql
# Ví dụ minh họa một schema cần review.
type User {
  id: ID!
  displayName: String!
  email: String
  internalNotes: String
  mfaSecret: String
}

type Query {
  user(id: ID!): User
}
~~~

Nếu kiểu User công khai cả **mfaSecret** và resolver/default field resolution trả giá trị đó cho client không được phép, có nguy cơ rò rỉ nghiêm trọng. **Ẩn field trong GraphQL playground hoặc giao diện frontend không bảo vệ resolver**.

### 9.2. Thiết kế an toàn hơn

- **Không đưa mfaSecret/passwordHash/resetToken** vào GraphQL schema dành cho client thông thường.
- Đặt **field authorization** ở resolver/policy layer cho email, internalNotes và các field theo tenant.
- Nếu dùng nhiều schema/types cho những lớp dữ liệu khác nhau, tránh tự động expose toàn bộ entity.
- Với field không được phép, áp dụng hành vi từ chối/null/error theo GraphQL contract đã định nghĩa; bảo đảm error không chứa giá trị bí mật.
- Xem **nested traversal, fragments, alias, batching và list queries**: một field nhạy cảm có thể được yêu cầu qua nhiều đường.
- Đặt giới hạn depth/complexity/request phù hợp để bảo vệ tài nguyên, nhưng đây **không thay thế field authorization**.

**Tắt introspection không phải một cơ chế kiểm soát quyền field.** Nó có thể thay đổi khả năng khám phá schema ở một môi trường, nhưng resolver vẫn phải thực thi policy.

### 9.3. Thử nghiệm đơn giản

~~~graphql
query TestPublicUser {
  user(id: "user-test-101") {
    id
    displayName
    email
    internalNotes
  }
}
~~~

Chỉ chạy query như trên với **tài khoản/đối tượng thử được cấp phép**. Kỳ vọng theo chính sách: những field không được phép phải **không trả giá trị nhạy cảm** cho user thường; hệ thống có thể từ chối query/field theo contract. Không dùng query chứa secret thật hoặc dựa vào việc frontend không yêu cầu field đó.

## 10. Những kênh rò rỉ khác JSON chính

### 10.1. Endpoint danh sách và tìm kiếm

Một endpoint GET /users/{id} có DTO đúng nhưng GET /users?search= lại dùng MongoDB/JPA entity chung. Phải rà cả list, search, filter, pagination, sort, batch và bulk export.

**Không đếm một URL đã kiểm tra để suy ra tất cả operation liên quan đã an toàn.**

### 10.2. Báo cáo, CSV và file download

API báo cáo có thể cung cấp cùng dữ liệu qua CSV, Excel, PDF hoặc file download. Từng format có thể dùng đường mapping khác và vô tình thêm cột riêng tư. Bài này tập trung vào **thuộc tính được trả về**, nhưng vẫn phải xét các file export là một dạng response cần data minimization và authorization.

### 10.3. Lỗi xác thực, validation và debug

Thông điệp lỗi như “User not found: [nguyên object đã serialize]” hoặc log trả qua debug endpoint có thể lộ field nhạy cảm. Test cả **đường thành công và đường lỗi**, bao gồm lỗi parse, 400/401/403/404/500, nhưng không cố gây lỗi phá hủy hay quá tải.

### 10.4. Cache và shared intermediaries

Một response profile có thể được cache với khóa không bao gồm principal, rồi trả cho người dùng khác. Tình huống này không chỉ là “trả thừa field” mà còn là **cross-user data leakage do caching**. Cần kiểm tra auth-aware caching và chính sách Cache-Control cho dữ liệu riêng tư.

### 10.5. Log và công cụ quét

Lưu raw HTTP traffic để phân tích quá mức cũng có thể làm lộ dữ liệu trong **artifact CI, ZAP history, HAR, bug tracker hoặc công cụ quan sát**. Cần chính sách redaction, TTL retention, RBAC truy cập báo cáo và bằng chứng tối thiểu. Không chép secret thật vào ticket chỉ để chứng minh finding.

## 11. Kiểm thử DAST: kế hoạch trước khi gửi request

DAST kiểm tra **response thực tế của ứng dụng đang chạy**. Với excessive data exposure, phần khó thường không phải tạo request, mà là xác định **field nào đáng lẽ không xuất hiện**. Một scanner có thể quan sát JSON nhưng **không tự biết chính sách nghiệp vụ của từng trường**.

### 11.1. Tiền điều kiện

- Có phê duyệt môi trường **staging cô lập**, host, port, endpoint, method và thời gian kiểm thử.
- Có **dữ liệu tổng hợp** chứa những field đủ để kiểm tra bị lộ hay không; không dùng dữ liệu thật.
- Có tài khoản test **anonymous, user A, user B, SUPPORT hoặc ADMIN** theo policy.
- Có bảng các field **allowed/denied** cho từng operation và principal.
- Có baseline request thành công hợp lệ với tài khoản thử để phân biệt lỗi 401/403 do cấu hình.
- Có giới hạn RPS, concurrency, request budget, timeout và cơ chế dừng khi ảnh hưởng hệ thống.
- Không cho scanner tự theo redirect ra miền bên thứ ba; không sử dụng key production.

### 11.2. Bản ghi đối chiếu contract

| Case | Principal | Operation | Dữ liệu thử | Phải có | Không được có |
| --- | --- | --- | --- | --- | --- |
| E-01 | Anonymous | GET /users/A/public | User A | id, displayName, avatarUrl | email, notes, secret |
| E-02 | User A | GET /api/me | User A | id, displayName, email | passwordHash, mfaSecret |
| E-03 | User A | GET /users/B/public | User B | field public | email B, phone B, notes B |
| E-04 | SUPPORT được phép | GET /support/users/A | User A | field support đã duyệt | secret xác thực |
| E-05 | ADMIN thiếu quyền hỗ trợ | GET /support/users/A | User A | response theo policy | supportNotes nếu không có quyền |
| E-06 | User A | GET /users/A?fields=internalNotes | User A | từ chối field hoặc request theo contract | giá trị internalNotes |
| E-07 | User A | GraphQL user(id:B) | User B | field public nếu cho phép | email riêng, notes, secret |
| E-08 | User A | GET /orders/mine | Order A có nested user | field đúng trong order và nested user | nested supportNotes, supplierCost |

**Quan trọng:** các trường và endpoint ở trên là ví dụ. Nếu policy thật cho phép email công khai, kết luận khác; nếu bản thân profile B là riêng tư, E-03 phải bị từ chối **cả object**. Không dùng ma trận giả định để tự mở rộng quyền truy cập.

## 12. Thực hành kiểm chứng HTTP/JSON

### 12.1. Request hợp lệ trên tài khoản thử

~~~http
GET /api/me HTTP/1.1
Host: staging-api.example.test
Authorization: Bearer REDACTED_TEST_TOKEN_A
Accept: application/json
~~~

Response mẫu an toàn theo hợp đồng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "user-test-101",
  "displayName": "Lan Demo",
  "avatarUrl": "/assets/avatar-demo.png",
  "email": "lan-demo@example.test"
}
~~~

Response cần review:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "user-test-101",
  "displayName": "Lan Demo",
  "email": "lan-demo@example.test",
  "passwordHash": "[REDACTED_TEST_HASH]",
  "mfaSecret": "[REDACTED_TEST_SECRET]",
  "internalRiskScore": 72
}
~~~

Các giá trị trên là **dữ liệu giả**. Với response thứ hai, không cần chứng minh khả năng đăng nhập trái phép để kết luận server đã đưa thuộc tính nhạy cảm ra client. Tuy nhiên, phải xác minh data classification, principal và bản deploy trước khi chốt mức độ rủi ro.

### 12.2. Đọc kết quả theo ba chiều

1. **Object:** request được phép truy cập đúng user/tenant/tài nguyên chưa?
2. **Operation:** principal được phép gọi endpoint hoặc loại truy vấn đó chưa?
3. **Property:** trong object được phép đọc, từng field/nested field có được phép trả cho principal và mục đích hiện tại không?

Ví dụ cùng một status **200 OK** có thể là hành vi hợp lệ đối với GET /api/me nhưng response vẫn vi phạm **property-level** khi có passwordHash.

### 12.3. Kiểm tra hiện diện trường khác với giá trị bị che

| Quan sát | Có thể kết luận gì? |
| --- | --- |
| JSON **không có** field secret | Phù hợp với contract loại trường; cần kiểm tra các route khác |
| Field secret là null | Không có giá trị ở mẫu hiện tại; chưa chứng minh sẽ không lộ khi database có giá trị |
| Field secret là "[MASKED]" | Có xử lý masking; xem việc hiện diện field có cần thiết và mọi đường đi có áp dụng không |
| Field chứa giá trị test nhạy cảm thật | Bằng chứng mạnh về rò rỉ field nếu principal không được phép |
| Field public có dữ liệu của tenant B | Cần kiểm tra thêm BOLA/tenant authorization |
| Response 401/403 vì thiếu credential | Chưa kiểm thử được property của luồng đăng nhập thành công |

Để kiểm chứng đáng tin, fixture nên chứa **giá trị tổng hợp khác rỗng** ở các thuộc tính cần kiểm tra, và bằng chứng có thể được biểu diễn bằng **tên field + boolean/giá trị băm không đảo ngược phù hợp** thay vì lưu nguyên nội dung bí mật.

## 13. Sử dụng OWASP ZAP trong kiểm thử thuộc tính API

**ZAP** hữu ích để proxy và quan sát request/response, nhập OpenAPI, thực hiện spider và các phép kiểm tra web/API trong môi trường cho phép. Tuy nhiên, cơ chế **field-level authorization** thường cần test có kiến thức về **hợp đồng và vai trò**; đừng giả định passive hay active scan mặc định tự nhận diện mọi dữ liệu không cần thiết.

### Quy trình gợi ý

1. Xác định context đúng **scheme/host/path/method** đã phê duyệt.
2. Import OpenAPI của đúng bản staging hoặc ghi request từ client thử hợp lệ.
3. Tạo phiên riêng cho user A, user B và role hỗ trợ; không dùng token admin cho tất cả.
4. Chạy baseline GET /api/me hoặc operation ít tác động, xác minh principal thật.
5. Ghi HTTP History; đọc **response body, header, nested JSON, response lỗi và cache**.
6. Đối chiếu từng field theo contract, không chỉ status, severity hoặc tên endpoint.
7. Thử các field selectors/GraphQL queries đã được phê duyệt; không truy cập dữ liệu thật ngoài quyền.
8. Theo dõi 401/403/429/5xx, độ trễ, mức tiêu thụ request và dấu hiệu mất phiên.
9. Xuất bằng chứng đã redacted, ghi role, revision, tool version, endpoint và phần chưa kiểm tra.

### Passive scanning và active scanning

- **Passive scan** phân tích message đã ghi; nó không tự biết tất cả thuộc tính nhạy cảm của doanh nghiệp.
- **Spider/API exploration** tạo request để khám phá, dù sau đó phân tích passive; vẫn phải đặt ngân sách và giới hạn phạm vi.
- **Active scan** gửi thêm request thử nghiệm; với các API ghi dữ liệu hoặc trường nhạy cảm, chỉ bật khi đã được phê duyệt và có fixture an toàn.
- **API contract / authorization tests** bổ sung tiêu chí chính xác: những field nào được phép cho mỗi principal.

Một cảnh báo kiểu “sensitive information in response” có thể là manh mối, nhưng việc quyết định **field có thực sự nhạy cảm và bị trả sai quyền hay không** phải gắn với dữ liệu, chính sách và ứng dụng cụ thể.

## 14. Tự động kiểm tra response bằng allowlist

Một test chỉ kiểm tra **không có passwordHash** dễ bỏ sót một trường mới như recoveryCodes. Nên dùng **allowlist chính xác** cho response hoặc schema có chính sách đối với field bổ sung.

### 14.1. Jest/Supertest với endpoint chính chủ

~~~javascript
// Ví dụ Jest/Supertest: app và test token đã có trong môi trường CI.
test("self profile returns only approved properties", async () => {
  const response = await request(app)
    .get("/api/me")
    .set("Authorization", "Bearer " + TEST_USER_A_TOKEN)
    .expect(200);

  const allowed = ["avatarUrl", "displayName", "email", "id"];
  expect(Object.keys(response.body).sort()).toEqual(allowed);

  expect(response.body.id).toBe("user-test-101");
  expect(response.body).not.toHaveProperty("passwordHash");
  expect(response.body).not.toHaveProperty("mfaSecret");
  expect(response.body).not.toHaveProperty("supportNotes");
});
~~~

Đây là ví dụ test cần được tích hợp vào dự án; **TEST_USER_A_TOKEN** lấy từ fixture/secret store, không commit. Việc so sánh **tập key chính xác** có ích khi hợp đồng được quản lý chặt; nếu API có trường tùy chọn hoặc versioning, cần thiết kế schema/allowlist phản ánh đúng điều đó.

### 14.2. Test đệ quy nested JSON

~~~javascript
function collectPropertyPaths(value, prefix = "") {
  if (Array.isArray(value)) {
    return value.flatMap((item) => collectPropertyPaths(item, prefix + "[]"));
  }
  if (value === null || typeof value !== "object") {
    return [];
  }
  return Object.entries(value).flatMap(([key, nested]) => {
    const path = prefix ? prefix + "." + key : key;
    return [path, ...collectPropertyPaths(nested, path)];
  });
}

test("order response excludes internal nested fields", async () => {
  const response = await request(app)
    .get("/api/orders/mine")
    .set("Authorization", "Bearer " + TEST_USER_A_TOKEN)
    .expect(200);

  const paths = collectPropertyPaths(response.body);
  expect(paths).not.toContain("orders[].customer.supportNotes");
  expect(paths).not.toContain("orders[].items[].supplierInternalCost");
});
~~~

**Lưu ý:** ví dụ hàm thu thập path giúp minh họa nested field nhưng test production nên kiểm tra **schema đầy đủ theo từng loại object**, kể cả những nhánh không có trong fixture. Nếu API trả array gốc hoặc một cấu trúc khác, điều chỉnh expectation và test data để các đường nested thật sự được tạo.

### 14.3. JSON Schema hoặc OpenAPI response validation

Một schema response có thể quy định rõ:

~~~json
{
  "type": "object",
  "required": ["id", "displayName"],
  "properties": {
    "id": { "type": "string" },
    "displayName": { "type": "string" },
    "avatarUrl": { "type": ["string", "null"] }
  },
  "additionalProperties": false
}
~~~

Trong **JSON Schema**, additionalProperties: false giới hạn các key ngoài danh sách tại **object đang kiểm tra**; muốn kiểm tra nested object phải định nghĩa schema ở mức nested tương ứng. Nếu dùng OpenAPI 3.0, cú pháp nullable có khác với JSON Schema hiện đại/OpenAPI 3.1: phải chọn đúng dialect/schema theo tool.

**Quan trọng:** khai báo schema trong OpenAPI **không tự bảo đảm server chỉ trả các trường đó**. Phải có kiểm tra runtime/test hợp đồng; các thuộc tính như readOnly/writeOnly trong tài liệu cũng không thay thế phân quyền property thực tế.

### 14.4. Test theo ma trận người gọi

Một bộ test hoàn chỉnh nên bao gồm:

- Anonymous → public DTO.
- User A → self DTO.
- User A → public DTO của user B, nếu được phép.
- User A → không đọc được private DTO của B.
- SUPPORT đúng quyền → các field hỗ trợ được duyệt.
- SUPPORT không có quyền hoặc khác tenant → không đọc được notes.
- ADMIN → chỉ những trường đã được cấp phép, không nhận secret xác thực.
- Field selector hoặc GraphQL query → không mở rộng field so với policy.

Chỉ kiểm tra status và tên endpoint mà bỏ **tập key trả về** sẽ không phát hiện nhiều lỗi excessive data exposure.

## 15. SAST: những nơi Semgrep và CodeQL có thể giúp

SAST không nhìn trực tiếp response của bản staging đang chạy, nhưng giúp tìm các **đường truyền từ entity/secret tới điểm xuất HTTP/serialization**.

### 15.1. Source, propagation và sink

| Vị trí | Ví dụ | Cần xem |
| --- | --- | --- |
| Source | Entity database, token/credential, đối tượng chứa PII | Thuộc tính nào nhạy cảm theo data classification? |
| Propagation | DTO mapper, spread, object mapping, nested relationship | Có copy trường quá rộng hay kiểm tra quyền không? |
| Sink | res.json, Spring controller return, GraphQL field resolver, export file | Những thuộc tính nào cuối cùng được serialize? |
| Guard | Allowlist DTO, projection, field permission, authz policy | Có áp dụng trên đúng operation và mọi đường gọi không? |

### 15.2. Rule Semgrep gợi ý review

~~~yaml
rules:
  - id: demo.javascript.response-entire-object
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Có lệnh trả một object trực tiếp qua res.json.
      Kiểm tra object có chứa trường nội bộ/secret không;
      dùng DTO allowlist và xác minh quyền theo từng property.
    pattern: res.json($DATA)
    metadata:
      category: security
      confidence: LOW
      cwe:
        - "CWE-200: Exposure of Sensitive Information to an Unauthorized Actor"
~~~

Rule này **cố ý rộng để học cách triage**: res.json với object đã được mapper an toàn vẫn khớp; nó không biết field nào nhạy cảm hoặc được phép. Do đó **không dùng như bằng chứng lỗ hổng hoặc gate chặn ngay lập tức**. Muốn tăng độ chính xác, có thể viết rule kiểm tra cách tạo response (ví dụ spread entity/return trực tiếp entity), sử dụng taint/dataflow nếu được hỗ trợ và kết hợp schema của API.

### 15.3. CodeQL và rà soát liên hàm

Với truy vấn/ngôn ngữ được mô hình hóa phù hợp, CodeQL có thể hỗ trợ tìm dữ liệu nhạy cảm được truyền qua mapper/controller/serializer hoặc các pattern không an toàn. Tuy vậy, một công cụ phân tích tĩnh **không mặc định biết** email nào là công khai, SUPPORT nào có quyền notes, hoặc một custom serializer thực tế tạo JSON gì ở runtime.

Quy trình đọc finding:

1. Đúng repository, commit, bản build và phiên bản rule?
2. Field được gắn nhãn nhạy cảm dựa trên policy nào?
3. Dataflow có đi từ entity/secret qua mapper tới response thực không?
4. Có DTO/projection và field authorization trên đường đi không?
5. Có serializer hoặc route khác có hành vi khác?
6. Đã xác minh HTTP response bằng account/fixture phù hợp chưa?

**Không coi kết quả không có finding của SAST là chứng minh không có dữ liệu thừa**; lỗi thuộc về hợp đồng dữ liệu và ngữ cảnh nghiệp vụ, không phải lúc nào cũng phát hiện được bằng pattern.

## 16. Đọc finding, xử lý false positive và ưu tiên khắc phục

Giả sử một bản ghi DAST/API test cho biết:

~~~text
Environment    : isolated staging
Revision       : sample-deploy-sha
Operation      : GET /api/me
Principal      : user-test-A
Finding        : sensitive object properties in API response
Observed keys  : id, displayName, email, passwordHash, mfaSecret
Expected keys  : id, displayName, email
Evidence       : sanitized JSON keys + trace/request ID
Status         : needs verification
~~~

### Quy trình xác minh

1. **Xác minh đích:** request thực sự đến đúng backend/revision, không phải mock hoặc bản cũ?
2. **Xác minh principal:** token/cookie có thuộc user-test-A? Scanner có gắn credential admin ngoài ý muốn không?
3. **Kiểm tra fixture:** các field có giá trị không rỗng trong dữ liệu thử hay chỉ xuất hiện vì object schema?
4. **Kiểm tra policy:** field đó có được trả cho principal/chức năng này không?
5. **Kiểm tra response:** field có trong **body thực**, header, nested object hay chỉ là tên trong schema?
6. **Rà đường code:** controller → service → repository → DTO/serializer → response.
7. **Đánh giá tác động:** dữ liệu xác thực, PII, tenant khác, nội bộ, cache hoặc lộ thông tin công khai?
8. **Đề xuất sửa:** DTO allowlist, field authorization, projection và test đầy đủ.
9. **Retest:** chạy cùng request trên commit đã sửa và so sánh keys/dữ liệu cho nhiều principal.
10. **Đóng có bằng chứng:** lưu kết luận, owner, phạm vi, phần chưa quét và liên kết đã redacted.

### Các trạng thái kết luận

| Trạng thái | Tiêu chí |
| --- | --- |
| **True positive** | Thuộc tính nhạy cảm/không được phép xuất hiện thật trong response của principal test |
| **False positive** | Rule hiểu nhầm tên trường trong tài liệu/schema là field được trả; hoặc field là dữ liệu công khai theo policy được chứng minh |
| **Needs information** | Chưa rõ principal, data classification, response thật hoặc chính sách |
| **Duplicate** | Hai scanner báo cùng thuộc tính, cùng endpoint, cùng nguyên nhân |
| **Risk accepted** | Rủi ro được xác nhận và chủ có thẩm quyền chấp nhận có điều kiện/thời hạn |

**False positive không có nghĩa “rủi ro thấp”**. Một email riêng chỉ lộ cho một nhóm nhỏ nhưng ngoài quyền vẫn là phát hiện thật, dù mức ưu tiên có thể thấp hơn việc gửi mfaSecret cho mọi người.

### Ưu tiên theo tác động

Thông thường, **khóa bí mật, thông tin xác thực, dữ liệu cá nhân đặc biệt, thông tin tài chính hoặc dữ liệu tenant khác** cần ưu tiên cao hơn một trường UI công khai bị thừa. Nhưng mọi quyết định còn phụ thuộc khả năng tiếp cận, số đối tượng bị ảnh hưởng, độ nhạy, phạm vi và biện pháp bù trừ đã xác minh. Severity của tool là **đầu vào triage**, không phải kết luận tự động.

## 17. Tích hợp kiểm tra property vào CI/CD

~~~mermaid
flowchart LR
    A["Commit / pull request"] --> B["Semgrep / CodeQL: serialization và field flow"]
    B --> C["Unit: DTO + mapping + allowlist"]
    C --> D["Build / deploy staging"]
    D --> E["Fixture A/B và principal theo role"]
    E --> F["API contract tests: field + object + function"]
    F --> G["ZAP / DAST trên phạm vi được duyệt"]
    G --> H["Triage, coverage và policy gate"]
    H --> I["Fix / retest / cleanup"]
~~~

| Bước | Kiểm tra | Bằng chứng |
| --- | --- | --- |
| PR/SAST | Entity bị return trực tiếp, object spread, unsafe serializer hoặc GraphQL field thiếu policy | Rule ID, file/dòng, commit |
| Unit test | DTO chính xác, không tự động có secret khi entity được thêm field | Tập key/schema và test mapper |
| Integration/API test | Role/tenant/user A–B, endpoint public/private, nested fields | Response đã khử dữ liệu thật, expected/observed |
| Staging DAST | HTTP header/body, lỗi, cache, operation thật | Target, tool version, coverage, request ID |
| Gate | Finding đã xác minh có vượt policy không? | Quyết định, owner, mức ưu tiên và ngoại lệ có hạn |
| Retest | Đóng nguyên nhân gốc và không làm hỏng chức năng hợp lệ | Kết quả thử nhiều role, commit mới |

### Giữ trạng thái rõ ràng

- **COMPLETED_NO_FINDINGS:** không tìm thấy lỗi trong phần đã quét/test; không phải cam kết toàn API an toàn.
- **COMPLETED_WITH_FINDINGS:** có cảnh báo cần triage, xác minh dữ liệu và quyền.
- **INCOMPLETE_AUTH:** scanner không vào được operation yêu cầu tài khoản thử.
- **INCOMPLETE_COVERAGE:** thiếu role, API version, nested response, GraphQL hoặc export format.
- **FAILED_TOOL_OR_ENV:** lỗi công cụ/môi trường, không phải bài test bảo mật đạt.
- **STOPPED_FOR_SAFETY:** dừng vì quá tải, vượt phạm vi hoặc dữ liệu bị thay đổi ngoài kế hoạch.

Một test contract đỏ vì response có field mới không nhất thiết đồng nghĩa lỗ hổng nghiêm trọng, nhưng là **tín hiệu bắt buộc review** trước khi công bố field đó. Ngược lại, nếu field mới là passwordHash hoặc token, cần xử lý theo mức nhạy cảm cao ngay cả khi frontend không sử dụng.

## 18. Bài tập: hồ sơ công khai, hồ sơ chính chủ và hỗ trợ

Ứng dụng staging có ba endpoint:

~~~text
GET /api/users/{id}/public
GET /api/me
GET /api/support/users/{id}
~~~

Chính sách: public chỉ được xem id, displayName, avatarUrl; chính chủ được xem thêm email; SUPPORT có quyền notes:read được xem supportNotes của đối tượng thuộc phạm vi hỗ trợ. Không endpoint nào được trả passwordHash hoặc resetToken.

Kết quả giả định:

~~~text
T1 Anonymous GET /users/A/public
   -> 200; keys: id, displayName, avatarUrl, email

T2 User A GET /api/me
   -> 200; keys: id, displayName, avatarUrl, email, passwordHash

T3 User A GET /users/B/public
   -> 200; keys: id, displayName, avatarUrl

T4 SUPPORT with notes:read GET /support/users/A
   -> 200; keys: id, displayName, email, supportNotes

T5 SUPPORT without notes:read GET /support/users/A
   -> 200; keys: id, displayName, email, supportNotes

T6 User A GET /api/me?fields=id,resetToken
   -> 200; keys: id, resetToken
~~~

### Câu hỏi

1. T1 vi phạm điều gì nếu email riêng không được công khai?
2. T2 có an toàn vì user A xem chính mình không?
3. T3 có chứng minh toàn bộ cơ chế phân quyền đã đúng không?
4. T4 và T5 cần được phân biệt như thế nào?
5. T6 có thể sửa bằng cách xóa tham số fields khỏi frontend không?
6. Bạn sẽ thêm test nào để tránh lỗi tái xuất hiện khi database có trường mới?

### Đáp án tham khảo

| Tình huống | Phân tích | Hướng xử lý |
| --- | --- | --- |
| **T1** | Public endpoint trả email ngoài contract | Chỉ dùng PublicProfile DTO với các field công khai |
| **T2** | passwordHash vẫn là secret, không dành cho API self profile | Loại khỏi DTO và serializer, thêm test deny |
| **T3** | Chỉ chứng minh một trường hợp trả public fields đúng | Test thêm object authorization, role khác, route khác và nested data |
| **T4** | SUPPORT có notes:read đúng phạm vi có thể xem ghi chú | Ghi policy và xác minh object thuộc phạm vi |
| **T5** | SUPPORT thiếu notes:read nhưng vẫn thấy ghi chú là nghi vấn BOPLA | Kiểm tra field authorization phía server |
| **T6** | Client tự yêu cầu resetToken là lỗi nếu server chấp nhận | Field selector chỉ chọn trong allowlist theo principal, không sửa bằng UI |

Để ngăn hồi quy, thêm **contract test so sánh tập key**, schema với additionalProperties: false ở các object ổn định, test property-level theo role và kiểm tra serializer sau mỗi thay đổi schema/entity.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Trả entity/database document trực tiếp | Trường mới hoặc secret có thể tự xuất hiện | DTO allowlist + projection |
| Ẩn field ở frontend | Dữ liệu vẫn có trong HTTP response | Lọc và phân quyền ở server |
| Chỉ xóa passwordHash từ object | Bỏ sót mfaSecret/recoveryCodes hoặc trường mới | Chọn rõ từng field được phép |
| Coi admin xem được mọi trường | Lộ secret không phục vụ nghiệp vụ | Permission theo property, least privilege |
| Chỉ kiểm tra object ID | Vẫn trả trường nội bộ của object được phép | Property-level authorization riêng |
| Chỉ kiểm tra top-level JSON | Bỏ sót nested notes/costs | Kiểm tra đệ quy theo schema |
| Cho client tự quyết fields/projection | Có thể yêu cầu field nội bộ | Intersect/validate với allowlist server-side |
| Coi GraphQL client chọn field là bảo mật | Resolver trả field ngoài quyền nếu được hỏi | Schema tối thiểu và field-level checks |
| Tin rằng ẩn GraphQL introspection đủ | Resolver vẫn có thể mở field | Phân quyền ở resolver/service |
| Chỉ kiểm tra HTTP 200/403 | Không biết body có trường cấm hay không | So sánh response keys và nội dung thử |
| DAST không báo lỗi nên kết luận an toàn | Scanner không biết nhu cầu dữ liệu nghiệp vụ | API contract tests và SAST/triage |
| Chỉ kiểm tra GET /me | Bỏ sót list, export, error, batch, cache | Inventory mọi operation và format |
| Lưu response nhạy cảm nguyên vẹn trong CI | Rò dữ liệu qua artifact/log | Redact, RBAC, retention và tối thiểu hóa bằng chứng |
| Suppress vì trường không được UI render | Không xử lý nguy cơ ở server | Xác minh response và sửa serializer/DTO |

## 20. Checklist trước khi đóng finding

**Hợp đồng và phân quyền**

- [ ] Có danh sách trường được phép cho từng operation, role, principal và loại đối tượng.
- [ ] Đã phân loại dữ liệu công khai, riêng tư, nội bộ và secret theo nghiệp vụ.
- [ ] Đã kiểm tra object-level, function-level và property-level authorization khi liên quan.
- [ ] Không trả passwordHash, token, mfaSecret hoặc bí mật tương đương trong API thông thường.
- [ ] Field selector, GraphQL resolver và response nested không mở rộng quyền.

**Mã nguồn và serialization**

- [ ] Không serialize nguyên entity/document chứa trường không được phép.
- [ ] Response DTO/mapper dùng positive allowlist, không chỉ xóa một vài secret.
- [ ] Projection và field authorization áp dụng trước khi trả response.
- [ ] Đã kiểm tra list/search/batch/export, lỗi, header và cache khi liên quan.
- [ ] Có test cho cả field mới trong entity và các DTO public/self/support.

**DAST và vận hành**

- [ ] Kiểm thử trên môi trường có quyền, tài khoản và dữ liệu tổng hợp.
- [ ] Có ma trận role/tenant, expected keys và actual response cho từng case.
- [ ] Scanner thực sự đăng nhập đúng principal và tới đúng bản deploy.
- [ ] Đã xem body, nested JSON, header và output khác; không chỉ HTTP status.
- [ ] Lưu bằng chứng tối thiểu đã che credential/dữ liệu nhạy cảm.
- [ ] Giới hạn tải, tổng request, thời gian, redirect và điều kiện dừng.

**Bàn giao**

- [ ] Finding có tool/rule version, commit, endpoint, principal, field, policy và bằng chứng.
- [ ] Kết luận true positive/false positive/duplicate/needs information có lý do rõ.
- [ ] Có owner, mức ưu tiên, kế hoạch sửa và test hồi quy cho nhiều role.
- [ ] Trạng thái scan thiếu quyền/thiếu độ phủ không bị coi là PASS.
- [ ] Retest xác nhận field cấm **không còn trong response** trên đúng bản sửa.

## Ghi nhớ

**Bảo mật response của API không chỉ là trả HTTP 200 cho đúng người gọi.** Sau khi kiểm tra người dùng được phép truy cập **chức năng** và **đối tượng**, server còn phải quyết định **từng thuộc tính nào được phép rời hệ thống**. Hãy dùng **DTO và projection theo allowlist, field-level authorization, schema/contract tests và dữ liệu thử theo vai trò**, thay vì serialize nguyên entity rồi trông chờ frontend ẩn trường. Semgrep/CodeQL hỗ trợ tìm đường dữ liệu nhạy cảm đến serializer; ZAP và các API tests xác minh JSON/header thật trên bản staging. Kết luận và cổng CI/CD phải dựa trên chính sách, bằng chứng và độ phủ, đồng thời bảo vệ dữ liệu nhạy cảm ngay trong báo cáo kiểm thử.
