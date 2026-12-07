# Chọn cách sửa nguyên nhân gốc thay vì chỉ che cảnh báo

## 1. Mục đích: sửa hành vi nguy hiểm, không chỉ làm báo cáo “xanh”

Trong quy trình DevSecOps, công cụ **SAST** như **Semgrep, CodeQL** có thể chỉ ra đoạn mã hoặc đường dữ liệu đáng ngờ; công cụ **DAST** như **OWASP ZAP** có thể quan sát ứng dụng đang chạy và ghi nhận phản hồi bất thường. Một lỗi xử lý phổ biến là sửa **điều công cụ nhìn thấy** nhưng không sửa **lý do hệ thống cho phép hành vi mất an toàn**.

Ví dụ: một rule Semgrep báo truy vấn SQL ghép chuỗi. Lập trình viên thêm comment `nosemgrep`, đổi tên hàm hoặc dùng một wrapper khiến rule không match nữa. Báo cáo giảm một cảnh báo, nhưng input của người dùng vẫn được ghép vào SQL. Hoặc ZAP phát hiện response chứa dữ liệu của người dùng khác; nhóm chặn một URL thử nghiệm trong WAF, trong khi API vẫn thiếu kiểm tra quyền đối với bản ghi ở các route khác.

Trong chương **Khắc phục và xác minh** của mô-đun **DEVSECOPS_SAST_DAST**, cần phân biệt rõ:

- **Finding/triệu chứng:** công cụ báo điều gì, ở đâu, trong phiên bản và môi trường nào.
- **Nguyên nhân gốc (root cause):** sự thiếu hoặc sai của một kiểm soát khiến hành vi trái chính sách có thể xảy ra.
- **Biện pháp tạm (mitigation/containment):** giảm phơi bày hoặc tác động khi chưa sửa triệt để.
- **Khắc phục nguyên nhân (remediation):** thay đổi thiết kế, luồng dữ liệu hoặc thực thi policy để **lớp lỗi không còn xảy ra** trong phạm vi đã xác định.
- **Xác minh (verification):** chứng minh trên mã và runtime rằng hành vi đã đổi theo yêu cầu, đúng build và có regression test.
- **Suppression/exception:** thay đổi cách ghi nhận hoặc chấp nhận cảnh báo; **không tự sửa ứng dụng**.

**Mục tiêu học tập:** phân tích từ alert đến nguyên nhân gốc; chọn cách sửa phù hợp cho SQL Injection, XSS, BOLA, mass assignment và một số lỗi cấu hình; phân biệt sửa, mitigations và false positives; viết negative/positive controls; dùng Semgrep, CodeQL, ZAP và CI/CD để xác minh fix mà không tạo “xanh giả”.

## 2. Năm câu hỏi phải trả lời trước khi sửa

| Câu hỏi | Ví dụ cần có trong hồ sơ |
|---|---|
| **Cái gì sai?** | Một actor đọc được đơn hàng không thuộc quyền hoặc input tới SQL sink |
| **Tại sao sai?** | Service chỉ tra theo `orderId`, không ràng buộc owner/tenant; hoặc query nối chuỗi |
| **Điều kiện nào kích hoạt?** | Role `CUSTOMER`, route đang bật, ID tồn tại và thuộc tenant khác |
| **Kiểm soát nào phải có?** | Object authorization trước khi trả dữ liệu; parameterized query |
| **Làm sao chứng minh đã sửa?** | Test owner/tenant với hai tài khoản; SAST source–sink sạch đúng lý do; DAST runtime không tái hiện |

Nếu chưa có câu trả lời cho nguyên nhân, **không nên vội đóng ticket chỉ vì alert không còn xuất hiện**. Một finding có thể là false positive, nhưng để xác định điều đó cũng cần hiểu giả định của rule và guard trong code.

### 2.1. Cùng biểu hiện, nhiều nguyên nhân

Một HTTP `500` sau input bất thường có thể đến từ lỗi parse, validation, dependency, cấu hình hoặc exception handler. Một `403` có thể do CSRF token sai, chưa đăng nhập, WAF, hoặc authorization đúng. Một cảnh báo `Missing CSP` chỉ cho biết thiếu lớp phòng thủ, không chứng minh đã tồn tại DOM XSS. **Đừng chọn bản sửa trước khi biết đường gây lỗi.**

## 3. Chuỗi nhân quả: nguồn → xử lý → kiểm soát → sink → tác động

Trong triage SAST/DAST, hãy lập bản đồ từ điểm nhập liệu đến hành vi:

```mermaid
flowchart TD
    A["Finding từ Semgrep, CodeQL hoặc ZAP"] --> B["Đúng commit/build/route và actor?"]
    B --> C["Xác định source do caller kiểm soát"]
    C --> D["Theo luồng dữ liệu và control flow"]
    D --> E{"Guard/validation/authorization ở đâu?"}
    E --> F["Sink: SQL, DOM, file, response, business write"]
    F --> G["Outcome và impact trên fixture tổng hợp"]
    G --> H["Nêu invariant bảo mật bị vi phạm"]
    H --> I["Sửa tại lớp sở hữu invariant"]
    I --> J["Unit/integration + SAST + DAST regression"]
    J --> K["Xác minh bản deploy đúng và ghi bằng chứng"]
```

Ví dụ với `GET /api/orders/{id}`:

```text
request path id
  → controller
  → service.findOrder(id)
  → repository.findById(id)
  → serializer OrderDto
  → HTTP 200
```

Nếu thiếu guard tenant/owner ở service, việc thay status `200` thành `404` trong controller **sau khi đã trả nội dung** hoặc ẩn ID trong giao diện **không giải quyết được nguyên nhân**. Kiểm soát phải được áp trước khi đọc/trả dữ liệu không thuộc quyền, và lặp lại ở mọi đường gọi quan trọng.

## 4. Phân biệt khắc phục gốc, kiểm soát bù trừ và che cảnh báo

| Hành động | Loại | Có sửa nguyên nhân không? | Điều phải ghi |
|---|---|---|---|
| Dùng `PreparedStatement` cho giá trị SQL | **Root-cause fix** nếu đúng đường lỗi | Thường có, với query/value đó | Review tất cả query path cùng loại |
| Xác thực owner/tenant trong service trước thao tác | **Root-cause fix** | Có nếu guard đủ và không bypass | Test role/tenant/các method |
| Dùng `textContent` thay `innerHTML` khi chỉ cần text | **Root-cause fix** cho sink đó | Có | Browser marker và các sink khác |
| Thêm WAF rule chặn một pattern injection | **Mitigation** | Không bảo đảm | Phạm vi, hạn, bypass và kế hoạch sửa gốc |
| Chặn route bằng feature flag tạm thời | **Containment** | Không | Ai bị ảnh hưởng, điều kiện mở lại |
| Thêm rate limit cho route có query không giới hạn | **Giảm tác động**, có thể là một phần fix | Chưa chắc | Query vẫn có thể chạy quá nặng một lần |
| Thêm `# nosemgrep` hoặc suppression không có giải thích | **Che cảnh báo** | **Không** | Không được coi là remediation |
| Hạ severity của alert trong dashboard | **Thay đổi phân loại** | Không | Cơ sở đánh giá mới |
| Nâng CSP nhưng vẫn còn HTML injection | **Defense in depth** | Không sửa sink lỗi | Kiểm tra khả năng khai thác còn lại |
| Sửa một fixture input để scanner không báo | **Thay đổi kiểm thử** | Không | Tại sao không còn kích hoạt? |
| Chứng minh false positive với guard và test | **Triage đúng** | Không cần sửa hành vi an toàn | Bằng chứng, phạm vi, hạn rà soát |

**Không phải mitigation là vô ích.** Khi có lỗ hổng cấp bách, chặn tạm ở edge, thu hồi quyền hoặc vô hiệu hóa chức năng có thể giảm rủi ro rất nhanh. Sai lầm là **đánh dấu “FIXED”** khi chỉ mới chặn một đường hoặc sửa cách scanner quan sát.

## 5. Tìm nguyên nhân gốc bằng câu hỏi “Tại sao?” và invariant

Phương pháp hỏi “tại sao” có ích nhưng không nên biến thành nghi thức cố định. Ví dụ finding `BOLA`:

1. **Tại sao Alice đọc được đơn Bob?** API trả `OrderDto` theo ID do Alice nhập.
2. **Tại sao đọc ID là đủ?** Repository `findById` không có owner/tenant guard ở đường này.
3. **Tại sao guard bị thiếu?** Controller chỉ kiểm tra có đăng nhập; kiểm tra object được đặt riêng lẻ ở vài route khác.
4. **Tại sao dễ tái diễn?** Thiếu policy thống nhất tại service/data-access boundary và thiếu test cross-owner.
5. **Lớp kiểm soát phải thay đổi thế nào?** Định nghĩa invariant: *mọi thao tác đọc/ghi order phải được ràng buộc với actor, tenant, role và trạng thái; các API sử dụng cùng policy*. Bổ sung test cho mọi entrypoint liên quan.

### 5.1. Invariant tốt là gì?

Một invariant bảo mật là một điều **phải luôn đúng**, ví dụ:

```text
Mọi request của CUSTOMER chỉ được đọc Order
khi order.tenantId == actor.tenantId
và (order.ownerId == actor.userId hoặc có quyền chia sẻ hợp lệ).
```

Định nghĩa này tốt hơn lời dặn “tránh IDOR” vì có **điều kiện kiểm chứng được**. Với business logic, invariant còn có thể phụ thuộc state: *đơn đã PAID không được cập nhật giá bằng API của customer*.

### 5.2. Chọn đúng “lớp sở hữu invariant”

- **Input shape/syntax:** boundary parsing/validation.
- **Loại dữ liệu/encoding output:** serializer/template/DOM sink thích hợp.
- **SQL parameters:** lớp query/repository.
- **Quyền object và field:** service/policy/data-access boundary, không chỉ UI.
- **Trạng thái nghiệp vụ:** state machine/transaction có kiểm soát.
- **Cache policy dữ liệu riêng:** origin, reverse proxy, CDN và app cache phải đồng thuận.
- **Secrets:** credential lifecycle, secret manager, scopes và rotation.

Không nên nhét mọi logic vào một controller để “dễ sửa”: kiến trúc cần nhất quán trên các API và caller khác nhau.

## 6. Khi lỗi là SQL Injection: sửa cách xây truy vấn, không chỉ blacklist payload

Một pattern cố ý không an toàn bằng Java:

```java
// KHÔNG AN TOÀN: nối input client trực tiếp vào SQL text.
String sql = "SELECT id, owner_id FROM orders WHERE reference = '" +
    userReference + "'";
try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(sql)) {
    // Đọc kết quả...
}
```

Một số cách “che” không xử lý gốc:

- Chặn chuỗi đặc biệt trong request bằng regex hoặc WAF.
- Thay dấu nháy trong một hàm tự viết nhưng bỏ sót encoding hoặc query path khác.
- Giấu endpoint khỏi scanner hoặc chỉ cho scanner gửi một input hợp lệ.
- Đổi thư viện query mà vẫn đưa input vào raw query string.

**Sửa gốc:** tách cấu trúc SQL khỏi dữ liệu qua **prepared statements/bind parameters**:

```java
String sql = "SELECT id, owner_id FROM orders WHERE reference = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, userReference);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Đọc id, owner_id...
        }
    }
}
```

Prepared statements cho phép database xử lý **giá trị** như dữ liệu, không là cú pháp truy vấn. Tuy nhiên, placeholder **không dùng trực tiếp cho định danh bảng/cột hoặc từ khóa SQL**. Với sort key hoặc tên cột động, cần allowlist ánh xạ sang token SQL cố định.

```java
String sortColumn = switch (requestedSort) {
    case "createdAt" -> "created_at";
    case "status" -> "status";
    default -> throw new IllegalArgumentException("Unsupported sort key");
};
String sql = "SELECT id FROM orders ORDER BY " + sortColumn;
// sortColumn chỉ từ các literal đã được server allowlist.
```

### 6.1. Regression cho SQL Injection

Ngoài test “không có alert Semgrep”, phải có:

1. **Positive:** giá trị `reference` hợp lệ vẫn trả đúng order fixture.
2. **Negative:** chuỗi chứa ký tự SQL đặc biệt được xử lý như **giá trị**, không thay đổi cấu trúc query.
3. **Isolation:** nếu query dùng dữ liệu theo user, guard owner/tenant vẫn được áp; parameterization **không tự sửa BOLA**.
4. **Persistence:** update query không sửa dữ liệu ngoài phạm vi.
5. **Coverage:** mọi cách tạo query liên quan (JDBC, JPA native, JPQL/HQL, dynamic ORDER BY) đã được review.

Chỉ chạy thử nghiệm trên staging có dữ liệu tổng hợp; không cần thực hiện trích xuất database hay payload phá hủy để xác minh prepared statement.

## 7. Khi lỗi là XSS: sửa theo đúng ngữ cảnh output

Đoạn JavaScript cố ý nguy hiểm:

```javascript
const preview = new URLSearchParams(location.search).get("preview") ?? "";
document.getElementById("preview").innerHTML = preview;
```

Nếu ứng dụng **chỉ cần hiển thị văn bản**, nguyên nhân gốc nằm ở việc diễn giải dữ liệu không tin cậy thành HTML. Một cách sửa:

```javascript
const preview = new URLSearchParams(location.search).get("preview") ?? "";
document.getElementById("preview").textContent = preview;
```

**Không đủ để sửa nguyên nhân:**

- Thêm CSP rồi tiếp tục đưa input raw vào `innerHTML`.
- Chặn một từ khóa script cụ thể nhưng bỏ ngỏ cách browser parse markup khác.
- Chuyển `innerHTML` sang một helper tự viết nhưng helper vẫn gán HTML không kiểm soát.
- Đổi response HTTP để scanner không nhìn thấy fragment nhưng client script vẫn nhận từ `location.hash`.

### 7.1. Khi sản phẩm cần rich text

Nếu cần cho người dùng nhập rich text, `textContent` có thể không đáp ứng nghiệp vụ. Khi đó cần **sanitization theo HTML context** bằng thư viện đã được review, allowlist tag/attribute/URL schemes, output encoding ở context chính xác và các cơ chế bổ trợ như CSP/Trusted Types ở browser hỗ trợ.

Không dùng **một hàm escape chung** cho cả HTML element, attribute, JavaScript, CSS và URL. Mỗi sink có quy tắc khác nhau. Khắc phục nên đánh giá **toàn bộ renderer/template và các biến thể hydrate/client-side**, không chỉ một input mẫu.

### 7.2. Xác minh XSS một cách an toàn

```text
?preview=<strong data-test="inert-marker">SYNTHETIC_PREVIEW</strong>
```

Nếu sau fix marker trên xuất hiện **như text**, không tạo node HTML mới, đó là evidence phù hợp cho UI chỉ cần text. Nếu cần chứng minh hành vi script trong phòng thử được phép, dùng marker **vô hại**, không thu cookie/token/PII. **Một phép thử inert marker không tự chứng minh không có mọi dạng XSS**; cần thêm code review và tests theo ngữ cảnh.

## 8. Khi lỗi là BOLA/IDOR: kiểm tra quyền ngay trước truy cập tài nguyên

Ví dụ controller không đủ thông tin:

```java
// Cần review: service có thể có hoặc thiếu guard.
@GetMapping("/api/orders/{id}")
OrderDto getOrder(@PathVariable String id, Authentication actor) {
    return orderService.findById(id);
}
```

Nếu `findById` chỉ lấy object theo ID bất kỳ, người dùng có thể thử ID không thuộc quyền. **Ẩn link “xem đơn” khỏi UI**, sinh ID khó đoán hoặc chặn một path qua WAF **không thay thế object authorization**.

Một thiết kế sửa tại service:

```java
@Transactional(readOnly = true)
public OrderDto getOrder(String id, Authentication authentication) {
    Actor actor = actorResolver.resolve(authentication);
    Order order = orderRepository.findById(id)
        .orElseThrow(ResourceNotFoundException::new);

    policy.requireCanReadOrder(actor, order); // owner, tenant, role, shares
    return orderMapper.toAuthorizedDto(actor, order);
}
```

Các class `Actor`, `policy` và mapper là **abstraction minh họa**; code production cần implement theo threat model. Nếu yêu cầu giảm rò thông tin tồn tại ID, có thể dùng `404` thay `403` theo policy; điều quan trọng là **không trả dữ liệu ngoài quyền**, kể cả metadata và partial body.

### 8.1. Guard phải bao phủ mọi đường

| Đường truy cập | Điều cần kiểm tra |
|---|---|
| `GET /api/orders/{id}` | Đọc đúng owner/tenant/sharing |
| `PATCH /api/orders/{id}` | Quyền ghi object **và** field |
| `DELETE /api/orders/{id}` | Quyền xóa, trạng thái nghiệp vụ |
| `GET /api/orders/{id}/download` | Quyền đọc file, streaming/range |
| List/search/export | Mọi record được lọc theo scope |
| Background job, webhook | Context identity/tenant và policy riêng |

Một bản sửa trong **một controller** có thể để nguyên lỗi ở export hoặc file download. Cần lập danh sách đường sử dụng cùng repository/service và bổ sung tests.

### 8.2. “Dùng UUID thay số tăng dần” có phải fix?

UUID/ID khó đoán có thể giảm xác suất đoán ID, nhưng **không giải quyết trường hợp ID bị tiết lộ hoặc người dùng có được ID qua link hợp lệ**. Không coi đó là root-cause fix cho BOLA.

## 9. Khi lỗi là mass assignment: giới hạn field được ghi

Ví dụ không an toàn:

```java
@PatchMapping("/api/accounts/{id}")
void patch(@PathVariable String id,
           @RequestBody Map<String, Object> fields) {
    accountService.applyAllFields(id, fields);
}
```

Nếu implementation sao chép mọi property sang entity, client có thể đưa `role`, `tenantId`, `creditLimit` hoặc `isAdmin`. Một filter chỉ xóa field có đúng tên `"isAdmin"` có thể bỏ sót nested structure hoặc endpoint khác.

**Sửa nguyên nhân:** xác định **API request DTO** chỉ chứa field client được phép chỉnh, ánh xạ tường minh và kiểm tra quyền theo actor/resource/state trước khi lưu.

```java
public record UpdateProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @NotBlank String phoneNumber
) {}

@Transactional
public ProfileDto replaceProfile(String accountId,
                                 UpdateProfileRequest request,
                                 Authentication auth) {
    Account account = accountRepository.findById(accountId)
        .orElseThrow(ResourceNotFoundException::new);
    accountPolicy.requireCanEditProfile(auth, account);

    account.setDisplayName(request.displayName());
    account.setPhoneNumber(request.phoneNumber());
    // Không tự gán role, ownerId, tenantId, isAdmin, creditLimit.
    return profileMapper.toPublicDto(account);
}
```

### 9.1. Những tình huống cần test thêm

- JSON có field không biết: **reject** hay **ignore** theo hợp đồng, nhưng không thay đổi field nhạy cảm.
- **PUT/PATCH**: field vắng mặt, `null`, JSON Merge Patch và JSON Patch có semantics khác.
- **Nested/array**: `shippingAddress.ownerId`, `items[].unitPrice`, `members[].role`.
- **Role/state**: user được sửa ghi chú ở `DRAFT` nhưng không ở `PAID`.
- **Transaction**: nếu body có field được phép và field bị cấm, kiểm tra có **partial write** ngoài hợp đồng không.

Khắc phục phải làm cho mọi đường ghi chung một policy **không cho client điều khiển thuộc tính server sở hữu**, thay vì dựa vào việc form HTML không hiển thị chúng.

## 10. Khi lỗi là SSRF: sửa ranh giới kết nối ra ngoài

Trong một dịch vụ lấy dữ liệu từ URL, client có thể đề xuất địa chỉ để backend tải. Một bản sửa hời hợt là chặn vài hostname bằng substring, nhưng vẫn cho phép redirect, biến thể địa chỉ hoặc resolution ngoài policy.

Ví dụ kiến trúc đáng review:

```java
// Đường nguồn–sink cần review, không tự chạy với URL ngoài scope.
URI requested = URI.create(request.url());
return httpClient.send(
    HttpRequest.newBuilder(requested).GET().build(),
    BodyHandlers.ofString()
);
```

**Cách sửa dựa trên nghiệp vụ:**

1. Nếu có thể, **không cho client cung cấp URL tự do**; dùng mã nguồn tài nguyên hoặc destination ID trong allowlist server-side.
2. Chỉ cho scheme/protocol cần thiết, hostname/origin chính xác; kiểm tra redirect destinations theo cùng policy.
3. Với DNS/network, có lớp chặn truy cập địa chỉ nội bộ, metadata services, loopback và mạng nhạy cảm; kiểm tra sự khác biệt giữa lúc resolve và lúc connect.
4. Áp egress policy, timeout, response size, redirect count và logging đã làm sạch.
5. Không cho kết quả response từ nơi không tin cậy tự trở thành dữ liệu đặc quyền hay nguồn code.

Một allowlist string đơn giản chưa đủ nếu thư viện HTTP tự follow redirects hoặc DNS trả địa chỉ thay đổi. **Egress restrictions** là lớp bảo vệ quan trọng, nhưng không thay việc giới hạn destination theo nghiệp vụ. Kiểm thử chỉ với endpoint thử do nhóm sở hữu, không dò quét địa chỉ nội bộ/metadata của môi trường không được phép.

## 11. Khi lỗi là secret bị lộ: xóa biểu hiện chưa đủ

Nếu một secret/token thật xuất hiện trong repository, log, artifact hoặc response, **xóa dòng khỏi code hiện tại** không làm các bản sao trước đó biến mất; secret có thể đã bị lưu trong lịch sử Git, build cache, CI artifacts hoặc system log.

| Biện pháp | Vai trò | Giới hạn |
|---|---|---|
| Gỡ hard-coded secret khỏi source | Khắc phục đường đưa secret vào bản build mới | Không thu hồi secret đã lộ |
| **Rotate/revoke credential** | Vô hiệu hóa giá trị có khả năng bị lộ | Cần phối hợp owner và dependencies |
| Secret manager + short-lived credentials | Giảm nguy cơ tái diễn | Cần cấu hình scope, access control và audit |
| Redact logs/CI artifacts | Hạn chế phát tán tiếp | Có thể còn bản sao/backups |
| Scan history/artifacts theo quy trình | Xác định phạm vi exposure | Không công bố lại secret trong report |
| Tests/lint pre-commit/CI | Phát hiện sớm | Không thay thiết kế quản lý credential |

**Root cause** thường là cách quản lý credential và quy trình release, không chỉ một chuỗi ký tự. Nếu có nghi ngờ credential thật đã lộ, chuyển theo quy trình bảo mật/incident response được phê duyệt; không cố kiểm tra bằng cách dùng credential ngoài phạm vi.

## 12. Khi lỗi là upload/path traversal: thay nguồn của storage path

Một service nhận `filename` từ multipart rồi ghép vào đường dẫn filesystem có thể bị thử với segment cha hoặc separator khác nhau:

```java
// KHÔNG AN TOÀN nếu originalFilename chi phối path ghi.
Path destination = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(destination);
```

“Che” bằng cách xóa chuỗi `../` khỏi filename **không đủ**, vì có nhiều cách normalize/encode, khác biệt OS, symlink và race. **Sửa gốc** ưu tiên:

- Sinh **storage ID/key opaque** từ server, không lấy filename làm path.
- Lưu display name đã kiểm soát trong metadata, không dùng để chọn vị trí filesystem.
- Đặt file ở private storage ngoài web root; kiểm soát quyền tải qua API.
- Kiểm tra kích thước thực, loại nội dung, parser và trạng thái quét/duyệt trước public.
- Nếu buộc dùng path, có chính sách containment và API filesystem phù hợp symlink/race.

Regression cần kiểm tra không chỉ response `400` mà còn **không có file ngoài root, file tạm hoặc object public được tạo**, và file hợp lệ vẫn upload/download theo quyền được.

## 13. Khi lỗi ở cấu hình: sửa toàn bộ đường truyền policy

Một finding về **Cache-Control**, CORS, CSP, cookie, HSTS hoặc reverse proxy có thể nằm ngoài repository ứng dụng. Sửa header trong controller chưa đủ nếu CDN hoặc gateway override.

| Loại vấn đề | Root cause thường gặp | Fix phải kiểm tra ở đâu? |
|---|---|---|
| Shared cache lưu response riêng | Origin policy thiếu, CDN rule cache-all, cache key sai | Origin **và** edge/browser behavior |
| CORS phản chiếu origin tùy ý | Allowlist sai hoặc header được tạo bởi proxy | Browser cross-origin read, headers, gateway config |
| CSP quá rộng | Policy không phân biệt route, unsafe sinks vẫn tồn tại | Sửa source–sink và CSP defense-in-depth |
| Cookie session thiếu `Secure` | Session middleware, TLS/proxy detection sai | Browser sau HTTPS, cookie trên các auth flows |
| Thiếu HSTS | TLS ingress/header middleware chưa thiết lập | Host, HTTPS response và subdomain inventory |
| Debug/error leak | Exception handler/logging/proxy debug bật | Mọi nhánh lỗi và environment flags |

### 13.1. Ví dụ cache: đừng nhầm directive

`Cache-Control: no-cache` **không** có nghĩa “không lưu”; nó cho phép lưu nhưng yêu cầu revalidation. `private` ngăn shared cache lưu nhưng browser private cache có thể lưu. Với dữ liệu nhạy cảm cần không lưu trong HTTP cache, `no-store` thường phù hợp; vẫn cần kiểm tra **Service Worker/app cache, CDN override và authorization**.

Một fix có thể yêu cầu **cả config thay đổi và API integration test A/B theo user/tenant**, không chỉ assert một header có mặt.

## 14. Chọn điểm sửa chung: không bỏ sót những route cùng nguyên nhân

Một logical finding có thể có nhiều biểu hiện:

```text
OrderRepository.findById(id) không lọc tenant
  ├─ GET /api/orders/{id}
  ├─ GET /api/orders/{id}/download
  ├─ POST /api/orders/{id}/duplicate
  └─ SupportService.lookupOrder(id)
```

Nếu sửa guard ở một controller, các đường khác có thể vẫn lỗi. Một chính sách kiểm tra quyền đặt ở service/domain boundary có thể bao phủ nhiều caller **nếu tất cả đều đi qua boundary ấy**. Cần review bản đồ call sites và test những entrypoints còn khả năng bypass.

### 14.1. Câu hỏi khi chọn mức độ refactor

1. Có những **sink hoặc repository method dùng chung** không?
2. Policy có phụ thuộc actor/tenant/role/state cần lấy từ đâu?
3. Có background job, admin route hoặc integration cần quy tắc riêng không?
4. Kiểm tra ở một chỗ có nguy cơ phá workflow hợp lệ không?
5. Có guard nào bị copy-paste khác biệt, cần gom thành policy service không?
6. Cần migration dữ liệu hoặc cleanup trạng thái sai đã lưu trước fix không?

Root-cause remediation đôi khi là **thay đổi kiến trúc**, nhưng không đồng nghĩa luôn phải viết lại toàn hệ thống. Chọn **phạm vi nhỏ nhất có thể đảm bảo invariant** và đủ regression coverage.

## 15. Từ “fix cụ thể” tới “không tái diễn lớp lỗi”

Mục tiêu cuối không chỉ sửa một instance mà còn giảm khả năng lỗi cùng loại xuất hiện lần nữa:

| Lớp nguyên nhân | Fix tại điểm lỗi | Kiểm soát ngăn tái diễn |
|---|---|---|
| SQL nối input | Bind parameter tại query hiện tại | Repository API/linters/rules phát hiện raw SQL nguy hiểm |
| DOM injection | Thay sink hoặc sanitize đúng context | Safe rendering component, unit/browser tests |
| BOLA | Guard owner/tenant cho route | Policy service thống nhất và contract tests cho mọi object |
| Mass assignment | DTO hẹp + explicit mapping | Request schema standards, field-level auth tests |
| Cache dữ liệu riêng | `no-store`/edge bypass | Route classification + header/isolation regression |
| Secret lộ | Revoke/rotate + dùng secret manager | Pipeline scan secrets, policy về log và quyền |
| Upload traversal | Server-generated storage key | Storage abstraction không nhận raw client path |
| Tài nguyên quá tải | Giới hạn input/compute/time | Resource budgets, quotas, timeouts và observability |

Phần **ngăn tái diễn** có thể được triển khai theo lộ trình; cần ghi ticket, owner và deadline thay vì đánh dấu hoàn tất khi mới xong một nửa.

## 16. Xác minh bản sửa phải kiểm chứng hành vi, không chỉ trạng thái alert

Một test có sức thuyết phục nên gồm **positive control, negative control và oracle**.

### 16.1. Positive control

Chứng minh chức năng **vẫn hoạt động hợp lệ** sau fix:

- Alice đọc được `order-a` của chính mình.
- Query với input bình thường vẫn trả record đúng.
- Rich text được render theo policy, hoặc plain text hiển thị đầy đủ.
- User có quyền upload PNG hợp lệ hoặc sửa `displayName`.

Nếu API luôn trả `403` sau một bản sửa phân quyền, negative test có thể “xanh”, nhưng **đó có thể là regression phá tính năng**, không phải fix chấp nhận được.

### 16.2. Negative control

Thử hành vi **phải bị ngăn**:

- Alice không đọc được `order-b` của Bob và `order-c` của Carol.
- Giá trị đầu vào SQL không thay đổi cấu trúc truy vấn.
- Client không thể tự đổi `role`, `approved` hoặc `unitPrice`.
- Filename bất thường không gây ghi ngoài vùng lưu.
- Origin ngoài allowlist không đọc được dữ liệu riêng qua browser.

### 16.3. Oracle và trạng thái sau

Một response `4xx` **không tự chứng minh** fix; cần biết đó là guard nào và có side effect chưa. Với integrity, so **database state trước–sau**; với confidentiality, xác minh **marker thuộc đúng account** không xuất hiện; với availability, dùng đo đạc an toàn; với XSS, xác minh DOM/browser behavior. Nếu fix ở backend nhưng DAST chỉ nhận `401` vì token hết hạn, ca đó **BLOCKED**.

## 17. Thiết kế ma trận hồi quy cho quyền truy cập

Giả sử có ba fixture:

| Tài nguyên | Tenant | Owner | Nội dung marker |
|---|---|---|---|
| `order-a` | `tenant-blue` | `alice-blue` | `SYNTHETIC_ORDER_A` |
| `order-b` | `tenant-blue` | `bob-blue` | `SYNTHETIC_ORDER_B` |
| `order-c` | `tenant-red` | `carol-red` | `SYNTHETIC_ORDER_C` |

| Ca | Actor | Đích | Kỳ vọng |
|---|---|---|---|
| `AUTH-01` | Alice | `GET order-a` | `200` + marker A đúng |
| `AUTH-02` | Bob | `GET order-b` | `200` + marker B đúng |
| `AUTH-03` | Alice | `GET order-b` | `403/404` theo hợp đồng, không có marker B |
| `AUTH-04` | Alice | `GET order-c` | Từ chối chéo tenant, không có marker C |
| `AUTH-05` | Anonymous | `GET order-a` | Không nhận private marker |
| `AUTH-06` | Alice | `PATCH order-a` với field hợp lệ | Chỉ field được phép thay đổi |
| `AUTH-07` | Alice | `PATCH order-a` với `approved=true` | Không được áp dụng approval trái quyền |
| `AUTH-08` | Alice | Download/export order-c | Không rò nội dung bằng đường khác |

**Không chấp nhận một biến thể `404` vì fixture chưa tồn tại.** Phải chứng minh Bob/Carol đọc được chính tài nguyên của họ trước khi dùng response từ Alice để kiểm tra guard.

## 18. Regression API test Python: hai session, hai quyền

Đây là **pseudocode**, `clients` và `fixtures` phải do hệ thống staging triển khai. Không chứa account/token thật.

```python
def test_order_owner_and_tenant_policy(clients, fixtures):
    alice = clients.for_user("alice-blue")
    bob = clients.for_user("bob-blue")
    carol = clients.for_user("carol-red")

    order_a = fixtures.order_for("alice-blue")
    order_b = fixtures.order_for("bob-blue")
    order_c = fixtures.order_for("carol-red")

    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"
    assert carol.get("/api/me").json()["tenantId"] == "tenant-red"

    # Positive: các chủ sở hữu đọc được chính tài nguyên.
    assert fixtures.marker(order_a.id) in alice.get(
        f"/api/orders/{order_a.id}").text
    assert fixtures.marker(order_b.id) in bob.get(
        f"/api/orders/{order_b.id}").text
    assert fixtures.marker(order_c.id) in carol.get(
        f"/api/orders/{order_c.id}").text

    # Negative: không trả bytes/marker của người khác.
    cross_owner = alice.get(f"/api/orders/{order_b.id}")
    cross_tenant = alice.get(f"/api/orders/{order_c.id}")

    assert cross_owner.status_code == 403  # Theo hợp đồng API mẫu.
    assert cross_tenant.status_code == 403
    assert fixtures.marker(order_b.id) not in cross_owner.text
    assert fixtures.marker(order_c.id) not in cross_tenant.text
```

Nếu hệ thống dùng `404` để che sự tồn tại của tài nguyên, assert **mã cụ thể trong hợp đồng** thay vì chấp nhận ngẫu nhiên `403/404`. Khi endpoint trả `202`/async, test phải chờ trạng thái cuối rồi kiểm tra side effect. Kết quả nên ghi `actor`, `resource`, `deployment digest`, expected/actual đã được làm sạch.

## 19. TDD bảo mật: viết regression test trước khi đổi code khi khả thi

Trình tự hiệu quả cho một lỗi đã xác minh:

1. **Đóng băng kịch bản tái hiện** với dữ liệu giả, xác định build lỗi và oracle.
2. Viết test **đỏ** trên phiên bản có lỗi; red vì hệ thống vi phạm invariant, không phải vì fixture bị thiếu.
3. Sửa ở lớp sở hữu invariant (repository, policy, serializer, workflow...).
4. Chạy test **xanh**, đồng thời kiểm tra positive paths còn hoạt động.
5. Mở rộng test cho **biến thể gần đó** và các entrypoint cùng root cause.
6. Chạy SAST đúng commit, triển khai image mới và retest DAST ở runtime.
7. Ghi test vào CI để phát hiện lỗi tái diễn.

Không phải lỗi nào cũng có thể tạo test tự động trước: cấu hình CDN, third-party integrations hay một vấn đề production-specific đôi khi yêu cầu test environment tương đương. Khi không tái hiện đủ, ghi **giới hạn và điều kiện thiếu**, không bịa “fixed verified”.

## 20. Semgrep: một rule không báo nữa có ý nghĩa gì?

Semgrep có thể tìm mẫu code không an toàn hoặc luồng taint theo rules/config. Ví dụ rule review SQL ghép chuỗi ở Java:

```yaml
rules:
  - id: java-review-concatenated-sql
    languages: [java]
    severity: WARNING
    message: Review SQL text built with string concatenation.
    patterns:
      - pattern: $SQL = $PREFIX + $INPUT
      - metavariable-regex:
          metavariable: $PREFIX
          regex: ".*SELECT.*|.*UPDATE.*|.*DELETE.*"
```

**Đây là rule minh họa mang tính review**; mức độ khớp phụ thuộc AST và cách viết, có thể bỏ sót query xây qua `StringBuilder`/template/ORM hoặc báo false positive. Không nên dùng một rule regex giản lược để tuyên bố an toàn SQL.

Lệnh minh họa:

```bash
semgrep scan --config rules/security.yml \
  --json --output semgrep-after-fix.json .
```

### 20.1. Kiểm tra thay đổi của finding

Sau fix, cần xem:

- **Source commit** nào được quét? Có đúng code sửa và working tree sạch không?
- **Ruleset/version** có như baseline không? Có rule mới/đổi ID không?
- **Exclusions** có vô tình bỏ folder chứa sink không?
- **Finding biến mất vì pattern không match** hay vì dataflow đã được cắt bằng guard/parameterization thật?
- **Các callsites khác** có còn lặp lại cùng lỗi?

Một wrapper mới có thể che pattern nhưng không làm query an toàn. **Sự biến mất của alert là tín hiệu để review, không là bằng chứng cuối.**

## 21. CodeQL: xác minh đường dữ liệu và giới hạn mô hình

CodeQL có thể giúp kiểm tra đường **source → propagation → sink** qua nhiều hàm, tùy query và library model. Ví dụ trước khi sửa:

```text
HTTP query "reference"
  → OrderController.search
  → SearchService.buildSql
  → String concatenation
  → Statement.executeQuery
```

Sau sửa:

```text
HTTP query "reference"
  → OrderController.search
  → SearchRepository.queryWithParameter
  → PreparedStatement.setString
  → PreparedStatement.executeQuery
```

Khi dùng CodeQL, reviewer nên hỏi: liệu trace cũ có bị cắt vì **fix đúng semantics**, hay vì query/model không còn nhận diện được wrapper mới? Database CodeQL có được tạo từ **đúng build/source** không? Nếu dùng custom dataflow model, có cần cập nhật source/sink/sanitizer summaries không?

### 21.1. Không tuyên bố CodeQL “chứng minh không tồn tại lỗi”

Không có alert có thể do:

- Route/flow nằm ngoài phạm vi ngôn ngữ/query pack.
- Generated code hoặc dependency không nằm trong database.
- Framework helper chưa được model.
- Source–sink hợp lệ nhưng logic authorization phụ thuộc nghiệp vụ.
- Alert được dismiss/suppress hoặc query bị thay đổi.

Vì vậy fix cần **code review và tests trên hành vi**, CodeQL là một lớp bằng chứng bổ sung.

## 22. OWASP ZAP: xác minh trên bản ứng dụng thật đang chạy

ZAP DAST làm việc với **URL và runtime**. Nếu developer merge fix ở commit `c2` nhưng staging vẫn chạy image từ `c1`, scan ZAP không thể xác minh `c2`. Nếu ZAP chỉ nhìn thấy trang login hoặc `401`, nó chưa test được đường đã sửa.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI/CD
    participant St as Staging runtime
    participant Z as ZAP + API test
    Dev->>CI: Fix commit c2 + regression tests
    CI->>CI: SAST trên source c2
    CI->>CI: Build image digest d2
    CI->>St: Deploy d2, config revision k2
    St-->>CI: Rollout và identity verified
    CI->>Z: Chạy scan theo scope/session/fixture
    Z->>St: Positive + negative controls
    St-->>Z: Response và side effects
    Z-->>CI: Evidence gắn d2/k2, results
```

### 22.1. Bước preflight DAST

1. Xác nhận staging được cấp quyền, URL và scope không dẫn ra production.
2. Xác minh image digest/commit đang chạy và rollout đã ổn định.
3. Seed dữ liệu **tổng hợp** và session theo role/tenant.
4. Chạy `/api/me` hoặc endpoint nhận diện phù hợp để xác minh user thực.
5. Chạy **positive control** vào cùng route đã sửa để chắc chắn tính năng hoạt động.
6. Chạy negative regression và quan sát response + state.
7. Đối chiếu ZAP alerts và bằng chứng API test, phân loại false positives.
8. Ghi tool version, policy, scope, thời gian, build/environment và cleanup fixtures.

### 22.2. Baseline không tự xác minh bug nghiệp vụ

```bash
# Chỉ minh họa khi staging và URL được duyệt an toàn để spider.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline thường dùng spider/passive scan, **không tạo role/tenant fixtures và không tự hiểu policy của BOLA, mass assignment hay thanh toán**. Ngay cả GET crawler có thể gây side effect nếu ứng dụng thiết kế sai. Active scan có thể thay đổi dữ liệu và cần phê duyệt, scope và giới hạn riêng. ZAP report `0 alerts` **không chứng minh** mọi lỗi đã được sửa.

## 23. Tránh “xanh giả”: so sánh đúng phiên bản, scope và test oracle

Một kết quả **PASS** chỉ có ý nghĩa khi:

| Điều kiện | Phải xác minh |
|---|---|
| **Source identity** | SAST quét commit có bản sửa, không phải branch/tag di chuyển |
| **Artifact identity** | Image/build digest gắn với source qua CI provenance |
| **Runtime identity** | DAST quét đúng digest triển khai, không đang rolling update giữa hai bản |
| **Environment** | Auth, feature flags, proxy/CDN và config liên quan đúng kỳ vọng |
| **Coverage** | Route, method, role, tenant, input và state gây lỗi đã được test |
| **Positive controls** | Chức năng hợp lệ không bị phá |
| **Negative controls** | Hành vi trái quyền/chính sách đã bị ngăn |
| **Side effects** | DB/queue/cache/audit không còn tác động trái phép |
| **Report integrity** | Có scan ID, tool/rules version và evidence được lưu |

Nếu chưa xác minh runtime identity, kết quả là **BLOCKED/UNVERIFIED**, không dùng report scan staging cũ để đóng finding ở image mới.

## 24. Suppression và false positive: khi nào được đóng mà không sửa code?

Không phải alert nào cũng là lỗ hổng. **False positive** là tình huống giả định của rule không áp dụng vào code/runtime, có bằng chứng đủ tin cậy.

Ví dụ:

- Semgrep báo `Path.resolve` nhưng input là **opaque ID do server sinh**, không phải path client; storage boundary không cho truy cập ngoài root.
- CodeQL báo nguồn input có thể tới SQL sink, nhưng đường thực chỉ đưa giá trị qua bind parameters đúng semantics.
- ZAP báo thiếu `X-Frame-Options`, nhưng trang nhạy cảm có **CSP `frame-ancestors 'none'` đang enforce** trên các browser thuộc phạm vi.
- Rule báo `innerHTML` với dữ liệu HTML constant đã review và không chịu tác động từ actor không tin cậy.

**Không đủ để kết luận false positive:**

- “Tôi đã chạy scan và không còn alert.”
- “Chưa ai khai thác.”
- “Chỉ admin dùng route này.”
- “Ứng dụng luôn trả 403 trong test” nhưng thiếu session.
- “WAF đã chặn một request.”
- “Cảnh báo đã được đánh dấu ignore.”

### 24.1. Suppression có trách nhiệm

```yaml
# Mô hình triage nội bộ, KHÔNG phải syntax suppressions công cụ.
finding_id: F-REVIEW-101
decision: FALSE_POSITIVE
rule_id: java-review-path
source_commit: "<REVIEWED_COMMIT>"
reason: Input là storage ID do server sinh, không chứa path client.
scope:
  file: "src/storage/PrivateFileService.java"
  method: "loadByOpaqueId"
verification:
  - "source-flow-review"
  - "authorized-staging-negative-tests"
owner: appsec-reviewer
review_before: "2027-03-31"
recheck_triggers:
  - "service-code-changed"
  - "storage-wrapper-updated"
  - "ruleset-updated"
```

Đây là **record quyết định nội bộ**, không có tác dụng tắt rule trong Semgrep/CodeQL nếu chưa cấu hình. Việc suppress thật phải có **phạm vi hẹp, lý do, người có thẩm quyền và hạn rà soát**, tránh loại bỏ cả lớp cảnh báo. Với finding đã xác minh là lỗi, suppression chỉ là quản lý báo cáo, **không sửa nguyên nhân**.

## 25. Mitigation khi chưa thể sửa gốc: tạm thời nhưng phải đo được

Một lỗi nghiêm trọng có thể cần giảm rủi ro ngay trước khi refactor. Biện pháp tạm có thể gồm:

| Biện pháp | Giúp gì? | Giới hạn và điều kiện thoát |
|---|---|---|
| Vô hiệu hóa chức năng bằng feature flag | Cắt đường khai thác nhất thời | Cần test đúng route/flag; mở lại sau fix |
| Thu hẹp quyền/role | Giảm actor có thể tới sink | Không sửa lỗi khi actor được cấp quyền dùng |
| WAF rule tạm | Chặn một nhóm request | Có khả năng bỏ sót/bypass; không thay validation |
| Rate limit/quota | Giảm tốc độ lạm dụng hoặc tác động tài nguyên | Một request có thể vẫn nguy hiểm |
| Egress/network policy | Giảm đích SSRF hoặc vùng mạng bị tác động | Không giải quyết source input tự do |
| Cách ly file/tenant | Hạn chế lan rộng dữ liệu và side effect | Cần xác minh đường phân tách thực |
| Rotate/revoke credential | Vô hiệu hóa secret bị lộ | Phải sửa đường lưu/phát tán để không tái diễn |
| Log/monitor alert | Phát hiện biểu hiện lạm dụng | Không chặn lỗi tự nó |

**Yêu cầu tối thiểu cho mitigation:** owner, lý do, phạm vi áp dụng, kiểm tra hiệu quả, residual risk, thời hạn và ticket root-cause fix. Tránh để mitigation tồn tại vô thời hạn mà dashboard báo `FIXED`.

### 25.1. Cần biết rủi ro còn lại

Ví dụ WAF chặn một ký tự trong SQL injection nhưng vẫn có raw query concat: reviewer phải ghi **root cause remains** và không hạ mức ưu tiên chỉ vì một payload cụ thể bị chặn. Nếu không thể sửa ngay, risk owner phê duyệt theo chính sách, có deadline và giám sát phù hợp.

## 26. Root-cause fix có thể tạo regression: test an toàn và chức năng

**Sửa bảo mật không có nghĩa chấp nhận phá nghiệp vụ.** Một số ví dụ:

| Bản sửa | Regression có thể xảy ra | Positive control bắt buộc |
|---|---|---|
| DTO hẹp | Client hợp lệ thiếu field, update không hoạt động | Update allowed fields với schema đúng |
| Authorization guard | Support/admin không truy cập được tài nguyên đã được chia sẻ | Test role/sharing theo policy |
| CSP chặt | Script và styles hợp lệ không chạy | Browser E2E các trang quan trọng |
| CORS allowlist | Portal đối tác được cấp phép bị chặn | Test origin hợp lệ và origin không hợp lệ |
| Cache `no-store` | Tăng tải/giảm hiệu năng | Benchmark/SLO phù hợp, không làm lộ dữ liệu |
| Egress allowlist | Tích hợp external API hợp lệ lỗi | Test destination allowlisted |
| Input size limit | File hợp lệ bị reject | Test biên hợp lệ và biên ngoài |
| Parameterized query | Chuyển đổi datatype làm thay đổi kết quả | Test loại/NULL/Unicode/ordering phù hợp |

Sau fix cần so sánh **functional behavior, security invariant, performance và logging/observability** trong phạm vi cần thiết. Không dùng functional regression làm lý do bỏ fix bảo mật mà không xem xét thiết kế khác.

## 27. CI/CD: định nghĩa gate dựa trên nguyên nhân và bằng chứng

```mermaid
flowchart TD
    A["Ticket finding + invariant + failing test"] --> B["Fix commit / code review"]
    B --> C["Unit/integration security regression"]
    C --> D["SAST Semgrep/CodeQL cùng source SHA"]
    D --> E["Build artifact digest và deploy staging"]
    E --> F{"Đúng image/config/rollout và fixture?"}
    F -- "Không" --> X["BLOCKED: không tự gắn PASS"]
    F -- "Có" --> G["ZAP + API/browser positive/negative tests"]
    G --> H["Đọc kết quả và side effects"]
    H --> I{"Invariant đạt và coverage đầy đủ?"}
    I -- "Không" --> J["FAIL hoặc NEEDS_REVIEW"]
    I -- "Có" --> K["Audit evidence + release decision"]
```

Một pipeline nên có ít nhất:

| Job | Nội dung | Kết quả cần lưu |
|---|---|---|
| `sast` | Semgrep/CodeQL source, ruleset pinned | Commit, tool/query version, SARIF/JSON, coverage |
| `unit-security` | Contract tests của guard, query, sanitizer, DTO | Test case ID, pass/fail |
| `build` | Build image/artifact từ commit đã kiểm tra | Digest, CI run ID, provenance |
| `deploy-staging` | Deploy digest tới môi trường cô lập | Deployment ID, config revision, rollout status |
| `preflight` | Session/role/tenant fixture, route và version | Build identity, actor/tenant mapping |
| `dast` | ZAP HTTP checks, browser/API regression | Scan ID, target, tests, observed outcome |
| `side-effect-check` | Database/event/cache/storage assertions | Trạng thái trước–sau với marker tổng hợp |
| `triage-gate` | Đối chiếu finding, fix, coverage và ngoại lệ | PASS/FAIL/NEEDS_REVIEW/BLOCKED |

### 27.1. YAML minh họa hợp đồng pipeline

```yaml
# Pseudocode, KHÔNG phải cú pháp chạy của một CI provider.
workflow: root-cause-remediation
stages:
  - name: source
    require_clean_checkout: true
    outputs: [commit_sha, ruleset_version]
  - name: security_tests
    tools: [Semgrep, CodeQL, unit_and_integration_tests]
    require_positive_and_negative_controls: true
  - name: build
    output: immutable_image_digest
  - name: deploy_staging
    require_verified_digest: true
    require_stable_rollout: true
  - name: runtime_verify
    tools: [OWASP_ZAP, api_tests, browser_tests]
    fixtures: synthetic_only
    require_auth_preflight: true
    outputs: [scan_id, deployment_identity, evidence, coverage]
  - name: security_gate
    require_invariant_verified: true
    fail_on_confirmed_blocking_findings: true
    block_on_unverified_identity_or_coverage: true
```

Khi triển khai cần chuyển thành workflow cụ thể của nền tảng CI, quản lý secrets/permissions, pin tool versions, tạo report và xác minh schema. **Không coi YAML trên là cấu hình chạy ngay**.

## 28. Các trạng thái kết quả và thời điểm đóng finding

| Trạng thái | Điều kiện minh họa |
|---|---|
| **OPEN/CONFIRMED** | Có bằng chứng lỗ hổng, chưa sửa |
| **MITIGATED** | Có biện pháp giảm rủi ro tạm, root cause còn |
| **FIX_IN_SOURCE** | Commit sửa đã được review, nhưng chưa có runtime verification |
| **VERIFIED_SAST** | Static checks/code review trên commit mới đạt theo scope |
| **AWAITING_DEPLOYMENT** | Chưa deploy artifact chứa fix |
| **BLOCKED** | Không thể xác minh do thiếu session, fixture, build identity hoặc scan coverage |
| **NEEDS_REVIEW** | Bằng chứng mơ hồ, cần AppSec/owner đánh giá |
| **FIXED_VERIFIED** | Các kiểm tra bắt buộc đạt trên đúng artifact/environment |
| **FALSE_POSITIVE** | Giả định của finding không áp dụng, có bằng chứng |
| **ACCEPTED_RISK** | Ngoại lệ được phê duyệt, có hạn và owner; không phải “fixed” |
| **REOPENED** | Lỗi tái xuất hiện hoặc regression test xác minh fail |

Đây là **taxonomy nội bộ minh họa**, không phải trạng thái mặc định của mọi scanner. Không “đóng” finding vì không có alert nếu scan bị skip, route bị exclude, plugin tắt, dependency model thay đổi hoặc DAST đang chạy bản cũ.

### 28.1. Khi nào được xác nhận “đã sửa”?

1. Nguyên nhân gốc đã được nhận diện và sửa ở code/config/architecture có trách nhiệm.
2. Đã review **các đường tương tự cùng root cause**.
3. Positive controls vẫn PASS; negative controls không còn tác động trái policy.
4. SAST chạy trên đúng commit, DAST chạy trên đúng image/deployment với scope hợp lệ.
5. Side effects bất thường không còn trong các kịch bản bắt buộc.
6. Có link bằng chứng, owner và residual risk/ngoại lệ còn lại được ghi.

## 29. Truy vết finding qua bản sửa và quét lại

Một chain đáng tin:

```text
logical_finding_id = SEC-209
discovered_in      = commit c1, image digest d1, scan z1
root_cause         = missing owner/tenant guard
fix_commit         = c2
build_artifact     = digest d2
deployment         = staging d2 + config k2
regression_test    = AUTH-03/AUTH-04 + positive owner tests
sast_result        = ruleset vN, source c2, review PASS
dast_result        = z2 on d2, runtime invariant PASS
decision           = FIXED_VERIFIED
```

**Không chỉ ghi `“ZAP 0 alerts”`**. Nếu scan `z2` không có phiên Alice/Carol hoặc đang trỏ vào `d1`, kết quả không thể dùng để đóng `SEC-209`. Mỗi occurrence nên giữ commit, rule ID, đường source/URL, actor và evidence riêng; một logical finding có thể gom nhiều occurrences khi đã chứng minh cùng nguyên nhân.

### 29.1. Bằng chứng không chứa dữ liệu nhạy cảm

Lưu commit SHA, artifact digest, deploy ID, tool version, rule/query ID, sanitized request/response, test case, marker synthetic và before–after summary. **Redact bearer token, cookie, signed URL, secret và dữ liệu cá nhân thật**. Báo cáo còn cần retention và phân quyền truy cập, không để artifact CI công khai chứa response riêng tư.

## 30. Quy trình xử lý false positive và lời phê duyệt ngoại lệ

Khi một finding không thể hoặc không cần sửa code, vẫn phải có lý do đúng:

### 30.1. False positive được xác minh

Ví dụ rule báo SQL string concat nhưng code chỉ nối các **literal cột do server allowlist**, giá trị user vẫn bind parameters. Ghi source path, guard, query semantics, test tương ứng và thời hạn review lại khi code/ruleset đổi.

### 30.2. Business exception/accepted risk

Ví dụ thư viện legacy có rủi ro được công nhận nhưng chưa thể thay ngay. Cần:

- Tài sản và ảnh hưởng có thể xảy ra.
- Exploit prerequisites và exposed surface.
- Mitigations, kiểm soát bù trừ và residual risk.
- Owner có thẩm quyền, lý do, thời hạn và kế hoạch hành động.
- Điều kiện tự mở lại nếu thay build, phạm vi, dữ liệu hoặc threat intelligence.

**Accepted risk không phải false positive** và không có nghĩa lỗ hổng biến mất. Một ngoại lệ có thể phù hợp với chính sách tổ chức nhưng không nên làm các bảng điều khiển thống kê hiểu nhầm thành fix.

## 31. Bài thực hành: lựa chọn bản sửa có hay chỉ che triệu chứng

Một nhóm làm hệ thống staging đa tenant với các giả định:

```text
F1 — SQL:
  Semgrep báo query ghép chuỗi trên /api/orders/search.
  Fix A: thêm regex chặn dấu nháy trong query.
  Fix B: dùng PreparedStatement + allowlist sortColumn.

F2 — BOLA:
  Alice đọc được marker của order-c thuộc tenant red.
  Fix A: chuyển ID sang UUID và ẩn link ngoài UI.
  Fix B: service policy kiểm tra tenant+owner trước read/export.

F3 — XSS:
  Input query được đưa vào innerHTML ở trang preview.
  Fix A: thêm CSP nhưng giữ nguyên innerHTML raw.
  Fix B: dùng textContent với nội dung chỉ cần text.

F4 — Upload:
  Filename client được dùng làm storage path.
  Fix A: replace("../", "").
  Fix B: storage ID server-generated, private directory và validation.

F5 — Report:
  ZAP báo 0 alerts sau merge nhưng staging đang chạy image cũ.
  "Fix" A: đóng ticket vì scanner xanh.
  Action B: deploy đúng digest, kiểm tra rollout rồi retest.
```

### 31.1. Nhiệm vụ

1. Với F1–F4, chỉ ra **root cause** và giải thích vì sao phương án A thiếu.
2. Với F2, bổ sung ít nhất **hai entrypoint khác** có nguy cơ dùng chung guard lỗi.
3. Với F3, nêu khi nào cần HTML sanitizer thay vì `textContent`.
4. Với F4, thiết kế oracle kiểm tra file **không được tạo ngoài root** sau request bất thường.
5. Với F5, vì sao report ZAP trên image cũ không xác minh bản sửa mới?
6. Viết ma trận positive/negative test, actor, fixture và expected state cho F1/F2.
7. Khi Fix B chưa kịp triển khai, chọn một mitigation có owner, hạn và residual risk.
8. Đặt điều kiện `PASS/FAIL/NEEDS_REVIEW/BLOCKED` trong CI khi route không vào được vì login lỗi.

### 31.2. Hướng giải

| Finding | Lựa chọn sửa gốc | Vì sao lựa chọn còn lại chưa đủ? |
|---|---|---|
| F1 | **B** – bind parameters + allowlist cấu trúc SQL động | Regex/blacklist chỉ chặn vài biểu diễn input |
| F2 | **B** – policy kiểm tra owner/tenant ở service | UUID và ẩn UI không tạo authorization |
| F3 | **B** – sink an toàn khi chỉ cần text | CSP là defense-in-depth, không sửa HTML injection |
| F4 | **B** – storage key do server quyết định | Xóa một chuỗi không xử lý mọi normalization/symlink |
| F5 | **B** – runtime identity + retest đúng build | Không có alert trên bản cũ không chứng minh fix ở bản mới |

Các phương án B là **hướng kiến trúc**, vẫn cần implement, review và test phù hợp hệ thống cụ thể. Không áp nguyên mẫu code hay cấu hình một cách máy móc.

## 32. Gherkin: từ invariant tới regression có thể lặp lại

```gherkin
Feature: Khắc phục nguyên nhân gốc và xác minh hồi quy

  Scenario: SQL search không cho input thay đổi cấu trúc truy vấn
    Given hệ thống có những đơn tổng hợp với reference đã biết
    And user được phép search trong tenant của mình
    When user gửi reference chứa ký tự SQL đặc biệt
    Then reference được xử lý như giá trị tham số
    And truy vấn không trả đơn ngoài quyền của user
    And input hợp lệ vẫn tìm được đúng đơn

  Scenario: Không đọc đơn xuyên tenant sau khi sửa guard
    Given Carol sở hữu order-c trong tenant red
    And Alice thuộc tenant blue có phiên CUSTOMER hợp lệ
    And Carol đọc được order-c trong positive control
    When Alice gọi GET /api/orders/order-c
    Then API từ chối theo hợp đồng quyền
    And response không chứa marker của Carol

  Scenario: Không thể overpost thuộc tính phê duyệt
    Given order-a của Alice có approved false
    When Alice gửi PATCH có customerNote và approved true
    Then ứng dụng xử lý field không được phép theo hợp đồng
    And approved vẫn false trong database
    And không có event phê duyệt được phát đi

  Scenario: Preview chỉ hiển thị nội dung không tin cậy như text
    Given trang preview nhận marker markup vô hại qua query
    When browser mở trang
    Then marker hiển thị như văn bản
    And không tạo DOM element mới từ marker

  Scenario: Không xác minh fix trên image chưa triển khai
    Given code fix thuộc commit c2 và image digest d2
    And staging vẫn đang chạy digest d1
    When DAST scan báo không có alert
    Then pipeline đánh dấu runtime verification là BLOCKED
    And finding không được đóng dưới trạng thái FIXED_VERIFIED
```

**Gherkin là yêu cầu kiểm chứng**, không phải test chạy độc lập. Cần step definitions, clients, fixture và cách xác minh DB/event/browser/deployment thực tế. Mỗi scenario phải có scope/actor rõ để tránh “test xanh” do route không được kích hoạt.

## 33. Checklist chọn cách sửa và xác minh

- [ ] Có finding ID, source/build/deployment, rule hoặc DAST request đủ để tái hiện.
- [ ] Đã phân biệt triệu chứng, nguyên nhân, tác động, mitigation và suppression.
- [ ] Có **security invariant** cụ thể bị vi phạm.
- [ ] Có source–flow–sink/guard và các điều kiện khiến lỗi tới được.
- [ ] Fix tại lớp sở hữu invariant, không chỉ thay cách scanner match.
- [ ] Đã rà **các callsites/entrypoints cùng root cause**, không chỉ một URL.
- [ ] SQL values được bind parameters; identifier động dùng allowlist khi cần.
- [ ] XSS được sửa ở output/DOM sink theo đúng context; CSP chỉ là lớp bổ trợ.
- [ ] BOLA dùng owner/tenant/role guard trước read/write; UUID không thay authz.
- [ ] Mass assignment được hạn chế bằng DTO hẹp, explicit mapping và field-level policy.
- [ ] SSRF có destination policy và egress restrictions; không chỉ chặn hostname bằng substring.
- [ ] Secret lộ có rotation/revocation và sửa quy trình quản lý secret.
- [ ] Upload path không phụ thuộc raw client filename, kiểm tra trạng thái lưu trữ sau từ chối.
- [ ] Cấu hình browser/cache/CDN được kiểm tra end-to-end, không chỉ header trong source.
- [ ] Có **positive controls** chứng minh chức năng hợp lệ còn hoạt động.
- [ ] Có **negative controls** minh chứng hành vi trái policy bị ngăn.
- [ ] Với integrity, kiểm tra trạng thái trước–sau và side effects; không chỉ HTTP status.
- [ ] Với confidentiality, dùng synthetic markers và hai user/tenant riêng.
- [ ] Test resource/availability không tạo quá tải, có ngân sách và stop conditions.
- [ ] Semgrep/CodeQL chạy trên đúng source, ruleset/model/coverage được ghi.
- [ ] ZAP/API/browser tests chạy trên đúng image digest/deployment/config và session.
- [ ] Không coi `0 alerts` hay finding biến mất là bằng chứng duy nhất của fix.
- [ ] False positive có giải thích kỹ thuật, evidence, owner và phạm vi/hạn suppression.
- [ ] Mitigation tạm có owner, deadline, residual risk và root-cause ticket riêng.
- [ ] Accepted risk có thẩm quyền, thời hạn, không trộn với FIXED.
- [ ] CI phân biệt PASS/FAIL/NEEDS_REVIEW/BLOCKED khi thiếu target/fixture/coverage.
- [ ] Report đã redact secrets, tokens, PII và có link tới test/commit/artifact.
- [ ] Finding chỉ đóng khi điều kiện sửa và xác minh theo policy đã đủ.

## 34. Tổng kết

**Chọn cách sửa nguyên nhân gốc thay vì chỉ che cảnh báo** nghĩa là tìm **quy tắc bảo mật bị vi phạm**, xác định **đường dữ liệu và điểm kiểm soát phải thay đổi**, rồi chứng minh hành vi đã được sửa trong **những điều kiện mà lỗi từng xảy ra**. Một suppression, WAF rule, ID khó đoán, CSP mới hoặc dashboard ít alert hơn có thể hữu ích trong triage/giảm rủi ro, nhưng **không tự chứng minh nguyên nhân đã biến mất**.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để tìm source–sink, guard và biến thể cùng lớp lỗi; dùng **OWASP ZAP kết hợp API/browser tests** với dữ liệu tổng hợp để xác minh behavior runtime. Đưa **positive/negative controls, identity của commit–image–deployment, side-effect checks và regression tests** vào CI/CD. **Một bản sửa đáng tin không chỉ khiến công cụ ngừng báo, mà khiến hành vi trái chính sách không còn khả thi trong phạm vi đã xác minh và giảm nguy cơ lớp lỗi tái diễn.**
