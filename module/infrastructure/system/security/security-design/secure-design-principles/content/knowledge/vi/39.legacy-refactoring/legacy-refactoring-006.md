# Thêm secure default không phá người dùng

> **Chương:** Legacy refactoring  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Bối cảnh:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá các quyết định kiến trúc trước khi triển khai.

## 1. Bài toán: tăng an toàn mặc định trong hệ thống đã có người dùng

Trong một hệ thống mới, đội phát triển có thể thiết kế quyền truy cập, cấu hình, cookie, kết nối và thao tác nhạy cảm theo mặc định an toàn ngay từ đầu. Trong hệ thống **legacy**, những quyết định mặc định yếu hơn có thể đã trở thành sự phụ thuộc không được ghi chép:

- Một API cũ cho phép người dùng đã đăng nhập đọc một số tài nguyên mà không kiểm tra quyền sở hữu theo từng đối tượng.
- Tài khoản được tạo nhiều năm trước chỉ dùng mật khẩu, không có phương thức khôi phục phù hợp nếu bắt buộc MFA ngay lập tức.
- Một ứng dụng mobile đời cũ lưu token theo cơ chế không tương thích với chính sách mới.
- Trình duyệt tích hợp hoặc ứng dụng đối tác phụ thuộc cookie, CORS, redirect hay thuật toán TLS lịch sử.
- Một tác vụ tự động dựa vào quyền mặc định quá rộng, trong khi không còn người chịu trách nhiệm vận hành.
- Cấu hình không khai báo trường bảo mật từng được diễn giải thành "cho phép"; sau nâng cấp, hệ thống muốn coi trường thiếu là "từ chối".

**Secure default** là giá trị và hành vi được chọn khi người dùng hoặc quản trị viên **không chủ động chỉ định một lựa chọn hợp lệ khác**, theo hướng giảm đặc quyền, giảm phơi lộ dữ liệu và ngăn hành động nguy hiểm. Mặc định an toàn không chỉ nằm trong giao diện cài đặt; nó còn xuất hiện ở policy engine, cấu hình triển khai, API, mô hình dữ liệu, xử lý lỗi và quyền của workload.

**"Không phá người dùng"** không có nghĩa là giữ mọi hành vi lịch sử mãi mãi. Mục tiêu là **không vô tình làm gián đoạn các luồng hợp pháp**, đồng thời không giữ lỗ hổng chỉ vì có client cũ đang dựa vào nó. Khi một hành vi cũ không thể tiếp tục an toàn, cần lộ trình chuyển đổi, thông báo, hỗ trợ và đường phục hồi phù hợp.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **secure default**, **compatibility** và **ngoại lệ bảo mật được quản trị**.
2. Lập bản đồ ai đang phụ thuộc vào hành vi mặc định yếu và xác định ranh giới tin cậy bị ảnh hưởng.
3. Viết các bất biến bảo mật trước khi thay cấu hình hoặc refactor code.
4. Chọn chiến lược migration an toàn cho tài khoản, API, client, cookie, quyền dữ liệu và hạ tầng.
5. Triển khai rollout theo nhóm, quan sát, tiêu chí dừng và rollback mà không mở lại lỗ hổng.
6. Thiết kế kiểm thử ca hợp lệ, ca bị chặn, trạng thái cũ, lỗi phụ thuộc và thao tác đồng thời.
7. Đánh giá tác động đến con người: khôi phục tài khoản, accessibility, minh bạch và hỗ trợ.

## 2. Secure default khác với "bật thêm một cờ security"

Một giá trị mặc định chỉ có ý nghĩa khi biết **ai áp dụng nó**, **trong trường hợp nào** và **có đường đi khác bỏ qua nó hay không**.

| Thành phần | Mặc định legacy thường gặp | Secure default mong muốn | Nguy cơ tương thích |
|---|---|---|---|
| Phân quyền | Thiếu policy được hiểu là ALLOW | Thiếu policy thì DENY | Tác vụ cũ không khai báo quyền sẽ bị chặn |
| API | Endpoint mới mặc định public | Endpoint mới bắt buộc xác thực theo policy | Client cũ chưa gửi credential đúng |
| Dữ liệu | Truy vấn dùng object ID không đối chiếu tenant | Mọi truy cập riêng tư kiểm tra owner/tenant | Báo cáo hoặc job legacy có quyền rộng |
| Session | Cookie thiếu `Secure`/`HttpOnly` hoặc cấu hình không rõ | Cookie bảo vệ theo ngữ cảnh và chống CSRF | Một số tích hợp trình duyệt bị thay đổi hành vi |
| Hạ tầng | Ingress/egress mở rộng | Chỉ mở kết nối cần thiết | Batch job, DNS hoặc webhook có thể không hoạt động |
| Secret | Credential dài hạn, cấp chung cho nhiều dịch vụ | Danh tính/khóa riêng, ngắn hạn và quyền tối thiểu | Client không hỗ trợ rotation |
| CORS | Cho phép origin tùy ý | Danh sách origin chính xác theo nhu cầu | Frontend được triển khai ở domain cũ bị chặn |
| Logging | Log trọn request và response | Không ghi credential/dữ liệu nhạy cảm | Đội hỗ trợ mất một số dấu vết chẩn đoán |
| Xử lý lỗi | Xác minh thất bại thì "cho qua" | Fail securely, không cấp quyền mới | Sự cố IdP/PDP có thể ảnh hưởng khả dụng |

Mỗi thay đổi cần có **hợp đồng tương thích** và **bất biến bảo mật**. Chỉ bật cờ "secure" trên một thư viện không chứng minh những luồng khác đã được bảo vệ.

### Hai mục tiêu phải được cân bằng có bằng chứng

- **An toàn:** không còn con đường cấp quyền/tiết lộ dữ liệu trái chính sách.
- **Khả dụng cho người dùng hợp lệ:** những người có quyền vẫn thực hiện được nghiệp vụ, hoặc có quy trình chuyển đổi/phục hồi được công bố rõ ràng.

Nếu một test chỉ chứng minh request không hợp lệ bị từ chối, có thể vô tình tạo hệ thống từ chối mọi thứ. Nếu một test chỉ chứng minh người dùng cũ vẫn đăng nhập, có thể bỏ sót việc người khác vẫn sử dụng cơ chế yếu để chiếm tài khoản.

## 3. Nhận diện "hợp đồng ngầm" của hệ thống legacy

Trước khi sửa hành vi mặc định, điều tra các nơi người dùng và dịch vụ đang thực sự tương tác với hệ thống.

### Danh mục phụ thuộc tối thiểu

| Nhóm | Câu hỏi cần trả lời | Bằng chứng nên thu |
|---|---|---|
| Người dùng | Nhóm nào đang dùng hành vi cũ, tần suất, thiết bị, nhu cầu hỗ trợ? | Thống kê tổng hợp đã bảo vệ riêng tư |
| Ứng dụng khách | Phiên bản nào, API nào, dạng token/cookie nào? | Version telemetry, endpoint usage |
| Đối tác | Có webhook/API client chỉ chạy theo tuần hoặc theo quý? | Đăng ký client, last-used, owner |
| Workload | Service account nào cần đường cũ, có quyền gì? | IAM/policy, call graph, log đã redact |
| Dữ liệu | Bản ghi cũ có thiếu tenant, owner, policy version hoặc trạng thái? | Phân tích schema và dữ liệu tổng hợp |
| Cấu hình | Mặc định được chọn ở thư viện, gateway, service, DB hay IaC? | Configuration inventory |
| Recovery | Người dùng bị chặn có cách lấy lại quyền hợp pháp? | Luồng recovery và test hỗ trợ |
| Vận hành | Có rollback, break-glass, đường admin hoặc script trực tiếp DB? | Runbook, quyền và audit |
| Phụ thuộc ngoài | IdP, KMS, email, DNS, CDN, cache, SDK có điều kiện phiên bản? | SLA, hợp đồng tích hợp và failure mode |

Không cần thu thập mật khẩu, bearer token hoặc dữ liệu riêng tư để lập danh mục. Chỉ cần metadata được phép, định danh phiên bản, loại request và mã kết quả.

### Cẩn trọng với nhóm ít xuất hiện

Một client không có request trong 30 ngày không có nghĩa đã bỏ dùng. Có thể đó là job chạy cuối quý, thiết bị ngoại tuyến, người dùng nghỉ dài hạn hoặc tài khoản chỉ đăng nhập khi có sự cố. Cần xem **chu kỳ hoạt động thực tế** và chuẩn bị phương án cho nhóm chưa nâng cấp.

### Truy tìm mặc định ở mọi lớp

Ví dụ `allowAnonymous` có thể được quyết định tại API gateway, annotation controller, middleware và từng route. Nếu đổi default trong gateway nhưng để nguyên một endpoint quản trị gọi trực tiếp backend, rủi ro chưa được xử lý. Tìm từ **điểm tác động nhạy cảm** ngược về mọi đường vào.

## 4. Xác định bất biến bảo mật trước khi nâng cấp

Bất biến là điều kiện không được phép sai trong cả trạng thái cũ, mới, chuyển tiếp và khi lỗi.

1. **Không cấp quyền vì thiếu cấu hình.** Không có policy hoặc không xác minh được danh tính thì không tự động ALLOW.
2. **Không tăng đặc quyền khi migration.** Một tài khoản hay service sau khi chuyển đổi không được có quyền rộng hơn vì lý do tương thích.
3. **Không dùng dữ liệu caller tự khai làm bằng chứng.** Tenant ID, role, origin hoặc feature flag từ client không được trở thành danh tính đã xác thực.
4. **Không duy trì credential bị lộ.** Kẻ tấn công không được dùng khóa/token đã bị xác nhận mất an toàn chỉ để giữ độ tương thích.
5. **Không hạ mức xác thực vì lỗi phụ thuộc.** IdP, KMS hoặc PDP lỗi không phải lý do bỏ xác minh.
6. **Không ghi secret vào telemetry.** Cơ chế tương thích không được yêu cầu ghi mật khẩu, OTP hoặc token sống.
7. **Không bỏ qua kiểm soát ở đường khác.** API, event consumer, import và admin đều phải giữ các business invariant bắt buộc.
8. **Có đường phục hồi hợp pháp.** Người dùng bị ảnh hưởng được hỗ trợ theo mức bảo đảm tương ứng; hỗ trợ không là bypass.
9. **Có điểm kết thúc legacy.** Cơ chế cũ không trở thành phương án vô thời hạn không ai sở hữu.
10. **Thay đổi có thể chứng minh.** Quyết định rollout và ngoại lệ có owner, thời hạn, bằng chứng và kiểm thử.

### Ví dụ bất biến cho quyền truy cập học liệu

> Không tài khoản nào được đọc tài liệu riêng của tenant khác chỉ vì route cũ mặc định public hoặc vì policy service không phản hồi.

Từ bất biến này suy ra test cho HTTP, export, search, signed URL, cache và event handler. Nó cũng dẫn đến câu hỏi: nếu API cũ từng trả công khai thì những client hợp lệ nào phải chuyển sang một endpoint **public thực sự** với tập dữ liệu được duyệt?

## 5. Chọn mức bảo vệ dựa trên rủi ro và tác động người dùng

Không phải mọi secure default đều cần cùng cách rollout. Độ khẩn cấp phụ thuộc mức độ phơi lộ và khả năng tác động.

| Thay đổi | Tác động bảo mật | Nguy cơ làm gián đoạn | Hướng xử lý |
|---|---|---|---|
| Ngừng log mật khẩu/API key | Giảm rò rỉ bí mật rõ rệt | Công cụ debug phụ thuộc log thô | Loại bỏ ngay secret, thay telemetry an toàn |
| Bắt buộc kiểm tra owner/tenant | Ngăn đọc/ghi chéo đối tượng | Một số báo cáo dùng quyền không đúng | Chặn truy cập trái quyền, tạo quyền nghiệp vụ hợp lệ riêng |
| Tắt giao thức/thuật toán không an toàn | Ngăn downgrade, nghe lén | Client đời cũ không kết nối | Hạn chuyển đổi theo rủi ro; không bật lại nếu không thể bảo vệ |
| Yêu cầu MFA cho admin | Giảm rủi ro takeover | Admin mất thiết bị | Chuẩn bị backup factor và recovery có kiểm soát |
| Thắt chặt CORS | Giảm truy cập cross-origin không chủ đích | Frontend ở origin cũ bị lỗi | Lập allowlist chính xác, công bố origin hợp lệ |
| Mặc định egress deny | Giảm lateral movement/SSRF | Job phụ thuộc DNS/webhook ngoài | Liệt kê đích cần thiết, canary và kiểm thử runtime |
| Giới hạn token và session | Giảm thời gian khai thác credential | Người dùng đăng nhập thường xuyên hơn | Refresh/re-auth UX, cảnh báo, lựa chọn hợp lệ |
| Đổi cookie `SameSite` | Giảm một phần rủi ro CSRF | SSO hoặc iframe cũ | Thiết kế luồng tương thích có CSRF control và HTTPS |

**Không nên dùng "không phá người dùng" để hợp thức hóa một quyền truy cập sai.** Nếu báo cáo cũ cần đọc dữ liệu nhiều tenant, phải mô tả nghiệp vụ, xác minh người thực hiện và cấp quyền phân tích theo scope đúng, thay vì giữ wildcard trên mọi API.

## 6. Chiến lược expand–migrate–contract

Đối với thay đổi rộng và có ảnh hưởng tương thích, chiến lược an toàn thường là triển khai theo pha:

```mermaid
flowchart LR
  A["Inventory + risk analysis"] --> B["Expand: hỗ trợ cách an toàn"]
  B --> C["Observe + chuẩn bị người dùng"]
  C --> D["Migrate: canary theo cohort"]
  D --> E{"Đạt tiêu chí an toàn + khả dụng?"}
  E -->|Chưa| F["Dừng mở rộng; sửa/tổ chức hỗ trợ"]
  F --> D
  E -->|Đạt| G["Contract: cắt đường legacy"]
  G --> H["Dọn mã cũ + theo dõi hậu chuyển đổi"]
```

### Pha 0 — Xác minh hiện trạng

- Viết policy mục tiêu và bất biến.
- Lập danh mục client, user, API, job, dữ liệu và version hiện tại.
- Xác định tác động bảo mật nếu giữ cơ chế cũ trong một thời gian nữa.
- Định nghĩa bộ chỉ số, ngưỡng dừng và người chịu trách nhiệm.
- Chuẩn bị cách phát hiện sử dụng legacy mà **không ghi dữ liệu bí mật**.

### Pha 1 — Expand khả năng mới

Thêm đường an toàn **trước khi** yêu cầu mọi người dùng chuyển: hỗ trợ passkey/MFA dự phòng, API token scope hẹp, endpoint version mới hoặc policy engine có thể phân biệt resource. Giữ tương thích chỉ trong ranh giới được phê duyệt; không thêm đường "tùy chọn tắt xác thực".

### Pha 2 — Migrate theo nhóm

Bắt đầu với nhóm nhỏ được đại diện tốt, theo dõi lỗi và tác động thực. Có thể ưu tiên người dùng tự nguyện hoặc client có owner rõ trước; với thay đổi rủi ro cao có thể cần khóa ngay hành vi không an toàn dù một số client phải chuyển sớm.

### Pha 3 — Contract và loại bỏ legacy

Đặt **ngày kết thúc**, vô hiệu đường cũ ở **điểm thực thi**, thu hồi khóa/role cũ, gỡ config không cần thiết, dọn code và cảnh báo. Không chỉ ẩn nút UI hoặc gửi email thông báo rồi để endpoint cũ chạy mãi.

### Pha 4 — Đối soát

Xác nhận các client không còn dùng cơ chế cũ, các đường bypass đã bị đóng và người dùng hợp lệ còn đường hoạt động. Đối soát trên mọi vùng triển khai, cache, queue và instance có thể chạy bản cũ.

## 7. Chính sách ưu tiên: "mặc định an toàn" phải có thứ tự rõ

Một lỗi legacy thường nằm ở thứ tự ghi đè cấu hình: biến môi trường, feature flag, tenant setting, user setting và library default. Nếu ưu tiên không rõ, client có thể gửi một cờ để mở lại quyền yếu.

### Thứ tự đánh giá được khuyến nghị

1. **Hard security invariant** do máy chủ kiểm soát: không chấp nhận token giả, không mở dữ liệu chéo tenant, không dùng credential bị thu hồi.
2. **Policy tổ chức/môi trường** đã được phê duyệt và có version.
3. **Quyền cụ thể của actor/resource** và trạng thái nghiệp vụ tại thời điểm thực thi.
4. **Ngoại lệ tương thích có kiểm soát**, chỉ cho những hành vi có thể chấp nhận về rủi ro; không được vượt hard invariant.
5. **Cài đặt người dùng hợp lệ**, chỉ trong tập tùy chọn mà policy cho phép.
6. **Secure default**, áp dụng khi không có lựa chọn hợp lệ rõ ràng.

Thứ tự trình bày không có nghĩa user setting ở mục 5 được phép ghi đè policy ở mục 1. Mọi cài đặt đều phải được kiểm tra **trong ranh giới đã cho phép**.

### Mẫu quyết định

```text
effectiveDecision = evaluate(
  verifiedPrincipal,
  action,
  actualResource,
  mandatorySecurityInvariants,
  approvedPolicyVersion,
  boundedCompatibilityException,
  allowedUserPreferences
)

missingOrInvalidEvidence => DENY for sensitive action
```

Không nên dùng cấu hình `allowAll=true` từ môi trường hoặc request làm van an toàn. Nếu có ngoại lệ, phải nêu **chủ thể, hành động, tài nguyên, phạm vi, lý do, thời hạn, phê duyệt và cách giám sát**.

## 8. Phân biệt feature flag rollout và ngoại lệ bảo mật

**Feature flag** thường nhằm chọn nhóm được bật tính năng, giảm rủi ro phát hành. **Security exception** là quyết định tạm thời chấp nhận một rủi ro xác định. Hai khái niệm không tương đương.

| Thuộc tính | Rollout flag | Security exception |
|---|---|---|
| Mục đích | Mở dần hành vi mới cho nhóm xác định | Cho phép ngoại lệ được phê duyệt vì ràng buộc đặc biệt |
| Owner | Đội kỹ thuật/sản phẩm | Chủ rủi ro có thẩm quyền, security/đội liên quan |
| Thời hạn | Hạn rollout và thời điểm gỡ flag | Ngày hết hạn cứng, tái đánh giá nếu cần |
| Ràng buộc | Cohort, phiên bản client, environment | Principal, resource, action, tenant, lý do |
| Kiểm thử | Chạy ca ALLOW/DENY cho mỗi biến thể | Chứng minh không vượt bất biến và không mở rộng phạm vi |
| Audit | Ai thay cờ, tại thời điểm nào | Ai phê duyệt, bằng chứng, hoạt động thực tế |
| Kết thúc | Gỡ biến thể và dead code | Thu hồi quyền/ngoại lệ, kiểm tra hiệu lực |

Một rollout flag có thể định tuyến request sang code cũ trong thời gian canary. Nhưng nếu code cũ chứa bypass nghiêm trọng đã xác định, **không được sử dụng flag làm cớ để giữ bypass**. Khi cần thu hồi ngay, giải quyết hành vi yếu trước rồi khôi phục khả dụng bằng cơ chế an toàn khác.

### Nguyên tắc thiết kế flag

- Flag liên quan đến bảo mật phải được quyết định **phía máy chủ**, không tin giá trị từ URL, cookie hoặc JS client.
- Có owner, policy version, TTL, cảnh báo khi quá hạn.
- Flag không được làm mất authentication hoặc tenant authorization bắt buộc.
- Test đồng nhất giữa các instance, bản triển khai và môi trường.
- Không cho một cờ `legacyMode` tự động tắt tất cả lớp kiểm tra.

## 9. Ví dụ: đổi từ "thiếu quyền = cho phép" sang "thiếu quyền = từ chối"

Giả sử ứng dụng cũ có logic: nếu thiếu bản ghi policy thì coi tài nguyên là có thể đọc. Điều này biến dữ liệu mới hoặc dữ liệu migration thiếu metadata thành public ngoài ý muốn.

### Trạng thái đích

| Resource/policy state | Hành vi đúng |
|---|---|
| `visibility=public` đã được chủ sở hữu/policy cho phép | Người dùng phù hợp có thể đọc theo điều kiện công khai |
| `visibility=private` | Chỉ principal có quyền cụ thể được đọc |
| `visibility=shared` | Chỉ người/nhóm/tenant được cấp quyền hợp lệ |
| `visibility` thiếu hoặc sai giá trị | Không tự public; cần backfill/xử lý dữ liệu |
| Policy source không sẵn sàng | Không tự cấp quyền mới; dùng quyết định cache hợp lệ nếu policy cho phép |

### Pseudocode TypeScript

```typescript
type Visibility = "public" | "private" | "shared";
type Decision = "ALLOW" | "DENY";

type Principal = {
  id: string | null;
  tenantId: string | null;
  scopes: ReadonlySet<string>;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: Visibility | null; // null: dữ liệu legacy chưa phân loại
};

async function mayReadDocument(
  principal: Principal,
  documentId: string,
): Promise<Decision> {
  const resource = await documents.findById(documentId);
  if (!resource) return "DENY";

  // Không bao giờ coi thiếu policy là public.
  if (resource.visibility === null) return "DENY";

  if (resource.visibility === "public") {
    return publicContentPolicy.isApproved(resource) ? "ALLOW" : "DENY";
  }

  // Tài liệu không công khai bắt buộc có principal đã xác minh.
  if (!principal.id || !principal.tenantId) return "DENY";

  if (resource.tenantId !== principal.tenantId &&
      !await sharingPolicy.canCrossTenantRead(principal, resource)) {
    return "DENY";
  }

  if (resource.visibility === "private") {
    return resource.ownerId === principal.id ? "ALLOW" : "DENY";
  }

  if (resource.visibility === "shared") {
    return await sharingPolicy.isGranted(principal, resource)
      ? "ALLOW"
      : "DENY";
  }

  return "DENY";
}
```

Đây là pseudocode để minh họa chính sách, chưa phải hệ thống IAM hoàn chỉnh. Các hàm `sharingPolicy` và `publicContentPolicy` phải được thực thi an toàn, kiểm tra ngữ cảnh thật và được kiểm thử. Đối với đường export, search, cache hoặc bulk read, vẫn cần cùng bất biến; một guard ở endpoint GET không tự bao phủ toàn bộ truy cập dữ liệu.

### Tránh gián đoạn không cần thiết

Nếu có hàng triệu tài liệu thiếu `visibility`, không nên bật `DENY` rồi phát hiện bài học hợp lệ không xem được. Nên phân loại dữ liệu từ nguồn đáng tin, chạy backfill có kiểm soát, kiểm thử dữ liệu mẫu, hiển thị cảnh báo cho owner và cung cấp workflow sửa metadata. Tuy nhiên, **không được gán tất cả record thiếu metadata thành public** chỉ để tránh lỗi.

## 10. Data migration: backfill không được tạo quyền rộng

Thay một default liên quan tới phân quyền thường đòi sửa dữ liệu lịch sử.

### Quy trình an toàn

1. Phân loại trạng thái cũ: giá trị thiếu, trạng thái không hợp lệ, resource vô chủ, tenant không xác định.
2. Định nghĩa cách gán trạng thái mới **dựa trên bằng chứng đáng tin**, ví dụ owner hiện có, loại tài nguyên hoặc hợp đồng xuất bản.
3. Xử lý nhóm rủi ro thấp trước; nhóm không đủ bằng chứng được cách ly hoặc yêu cầu xác nhận.
4. Chạy migration có thể lặp và không ghi đè thay đổi mới từ người dùng.
5. Ghi lại số lượng record đã xử lý, lỗi, nhóm chờ phê duyệt và kết quả đối soát.
6. Đảm bảo các writer mới luôn ghi trạng thái hợp lệ để không tiếp tục sinh dữ liệu thiếu.
7. Kiểm thử query/list/search/export trước và sau chuyển đổi.
8. Thiết kế xử lý khi migration gián đoạn giữa chừng mà không tạo cửa sổ truy cập ngoài quyền.

### Ví dụ SQL an toàn theo điều kiện

```sql
-- Ví dụ: chỉ backfill tài liệu đã có bằng chứng owner/tenant đầy đủ.
UPDATE documents
SET visibility = 'private',
    policy_version = 2
WHERE visibility IS NULL
  AND owner_id IS NOT NULL
  AND tenant_id IS NOT NULL
  AND policy_version = 1
RETURNING id;

-- Các hàng còn thiếu owner/tenant cần được xử lý riêng;
-- không tự động gán public để giữ hành vi cũ.
```

Câu lệnh chỉ minh họa một trường hợp; không được coi là quy tắc migration chung. Với dữ liệu có cột version do ứng dụng cập nhật, cần transaction/compare-and-swap để tránh ghi đè người dùng vừa đổi visibility. Đối với hệ thống lớn, phải xét phân lô, khóa ghi, index và ảnh hưởng tới availability.

### Giữ invariant trong giai đoạn hai schema

Trong chiến lược expand–contract, phiên bản code cũ và mới có thể chạy cùng lúc. Cần thiết kế:

- Writer cũ không thể tạo trạng thái mới vi phạm policy.
- Reader mới xử lý giá trị cũ theo **cách an toàn**, không suy đoán thành ALLOW.
- Migration có thể retry mà không thay đổi những record đã được phân loại đúng.
- Rollback code không vô hiệu constraint hoặc ghi lại quyền rộng do không hiểu schema mới.

## 11. Secure default cho session, cookie và xác thực

Một cải tiến thường gặp là thay cookie và phiên đăng nhập theo hướng bảo vệ tốt hơn.

### Những lựa chọn cần đánh giá

| Thuộc tính | Mục tiêu | Tác động tương thích cần thử |
|---|---|---|
| `Secure` cookie | Cookie chỉ được gửi trên kênh bảo vệ phù hợp | Môi trường HTTP cũ, reverse proxy và các đường development |
| `HttpOnly` | JavaScript không đọc được cookie session | Client cũ từng đọc session cookie để tự thao tác |
| `SameSite=Lax` hoặc `Strict` theo nhu cầu | Giảm một số luồng gửi cookie cross-site | SSO, redirect, iframe hoặc embedded workflow |
| `SameSite=None; Secure` khi cần cross-site hợp lệ | Cho phép workflow cross-site có cookie với yêu cầu Secure | Cần chống CSRF và kiểm soát origin bổ sung |
| Cookie scope và expiry giới hạn | Giảm phơi lộ cookie sang host/path ngoài | Subdomain cũ hoặc session dài hạn |
| Session rotation/revocation | Giảm tác động của session bị lộ | Các tab, API client, phiên đang hoạt động |
| MFA/step-up cho thao tác nhạy cảm | Tăng bảo đảm tại điểm đổi quyền | Người dùng mất thiết bị hoặc không có recovery |

**SameSite không thay thế hoàn toàn chống CSRF**. Các thao tác thay trạng thái nên có kiểm soát CSRF phù hợp, kiểm tra nguồn yêu cầu và quy tắc nội dung thích hợp. CORS cũng không phải cơ chế authorization cho request đến API.

### Làm thế nào để không khóa người dùng hợp lệ?

- Test các trình duyệt và client đang được hỗ trợ, redirect SSO, mobile webview và tích hợp trong iframe có thật.
- Chuẩn bị bản cập nhật client và hướng dẫn rõ trước khi tắt hành vi cũ.
- Có cơ chế đặt lại/session refresh hoặc re-auth được phép, không yêu cầu gửi mật khẩu qua email/hỗ trợ.
- Với thay đổi MFA, cho phép đăng ký yếu tố mới và backup/recovery trước khi bắt buộc ở mức phù hợp.
- Với tài khoản đặc quyền, xử lý ưu tiên theo rủi ro; không duy trì đường yếu chỉ để tránh phiền toái.

Một lựa chọn cookie trước đây "hoạt động" không chứng minh nó an toàn. Nếu môi trường production còn HTTP không mã hóa trên ranh giới không tin cậy, không nên tắt `Secure` để giữ đăng nhập; cần sửa tuyến HTTPS và proxy cho đúng.

## 12. MFA, passkey và legacy authentication

Chuyển sang xác thực mạnh là ví dụ điển hình của secure default có tác động tới nhiều nhóm người dùng.

### Thiết kế theo vòng đời

1. **Nhận diện nhóm:** tài khoản chỉ mật khẩu, tài khoản có MFA, admin, service account và người dùng ít hoạt động.
2. **Cấp khả năng mới:** cho phép đăng ký passkey, khóa bảo mật hoặc MFA được duyệt sau khi xác thực đủ mạnh.
3. **Đường dự phòng:** recovery code, yếu tố dự phòng hoặc quy trình recovery được quản trị; không phụ thuộc duy nhất thiết bị có thể bị mất.
4. **Kiểm tra sử dụng:** xác nhận phương thức mới hoạt động trước khi loại bỏ phương thức cũ.
5. **Thời hạn rõ:** thông báo ngày bắt buộc và cách xử lý nếu chưa nâng cấp.
6. **Cắt legacy tại verifier:** mọi đường đăng nhập cũ phải bị kiểm tra, kể cả endpoint mobile hoặc API ít sử dụng.
7. **Thu hồi và audit:** quản lý session, thay MFA và sự kiện nghi bị chiếm đoạt theo chính sách.

### Rủi ro downgrade

Nếu hệ thống bắt buộc passkey cho admin nhưng vẫn cho "đăng nhập bằng mật khẩu rồi tắt MFA" qua API legacy, secure default chưa có hiệu lực. Đường recovery cần **mức bảo đảm tương xứng**, không thể tự động sử dụng cơ chế yếu hơn mà không có kiểm soát khác.

**Không tự động chuyển private key/passkey từ mật khẩu.** Passkey phải được đăng ký và xác minh qua quy trình thích hợp; hệ thống không thể giải mã password hash để sinh credential thay người dùng.

### Trải nghiệm người dùng

Cần giải thích rõ lợi ích, ngày chuyển đổi, cách đăng ký và sử dụng dự phòng, khả năng hỗ trợ người dùng dùng trình đọc màn hình/thiết bị hạn chế. Thông báo trong sản phẩm nên tránh thúc ép người dùng nhấp link đăng nhập lạ hoặc gửi OTP cho nhân viên.

## 13. Secure default cho API, version và giao thức

Đối với API và client tích hợp, thay default có thể ảnh hưởng hợp đồng trên nhiều phiên bản.

### Các tình huống thường gặp

- Bắt buộc TLS tối thiểu hoặc tắt cipher suite không còn được phép.
- Từ bỏ token/API key tồn tại lâu để dùng credential ngắn hạn và scope hẹp.
- Tắt endpoint không xác thực hoặc chỉ cho phép một số resource public có chủ đích.
- Giới hạn `Content-Type`, kích thước body và schema.
- Từ bỏ response chứa PII ở trường mặc định; dùng endpoint/trường có kiểm soát quyền.
- Đổi CORS từ wildcard sang allowlist origin.
- Đặt timeout, rate limit và quota có giới hạn theo caller.

### Ma trận tương thích theo client

| Client | Hành vi hiện tại | Đường an toàn mới | Điều kiện cắt cũ |
|---|---|---|---|
| Web app hiện đại | Access token đúng audience | Áp dụng authz và token scope mới | Test login, refresh, logout, CSRF đạt |
| Mobile đời cũ | Token cũ, SDK cũ | Cập nhật SDK, token exchange phù hợp | Tỷ lệ adoption đủ và có hỗ trợ phiên bản cũ |
| Batch đối tác | API key chung, không expiry | Key riêng theo client, rotation, scope hẹp | Job định kỳ đã chạy thử bằng key mới |
| Public catalog | Endpoint không cần auth | Tách API public với dữ liệu đã phân loại | Không lộ endpoint riêng tư |
| Webhook | Sender hợp lệ nhưng chưa có anti-replay | Chữ ký/MAC + timestamp/ID | Provider tương thích và consumer xử lý idempotent |

**Không tự suy luận API version mới là an toàn hơn.** Nếu cả version cũ và mới ghi cùng database, phải kiểm tra business invariant ở điểm ghi để version cũ không trở thành bypass.

### Sunset endpoint có kiểm chứng

- Ghi nhận usage theo client ID/phiên bản, không log secret.
- Thông báo tài liệu mới, đường thử nghiệm và ngày ngừng.
- Có owner và escalation cho những client chưa chuyển.
- Hạn chế quyền legacy trong giai đoạn song song; không thêm wildcard để giữ mọi client hoạt động.
- Sau mốc cắt, verify tất cả ingress, gateway, direct RPC và path còn nhận version cũ.
- Gỡ route, credentials và feature flags đã quá hạn.

## 14. CORS, header, TLS và những thay đổi dễ gây sự cố

### CORS là chính sách trình duyệt, không phải ACL API

Nếu một API từng trả `Access-Control-Allow-Origin: *` và nay chỉ phục vụ domain chính thức, cần xác định origin nào hợp lệ, có dùng credential hay không và các luồng SSO/webview nào ảnh hưởng. Không nên dùng phản chiếu bất kỳ `Origin` nào như cách "sửa" lỗi CORS.

Một phản hồi CORS an toàn thường cần xác định allowlist chặt theo environment và loại endpoint; với credentialed requests, áp chính sách origin đúng, `Vary: Origin` khi phù hợp và chống CSRF độc lập. Không coi CORS là bước xác thực; client không phải trình duyệt vẫn có thể gửi request.

### Security header

CSP, HSTS, referrer policy và các header liên quan có thể giảm rủi ro nhưng cũng làm hỏng script, iframe, redirect hoặc tài nguyên tĩnh đã được dùng. Thiết kế:

1. Kiểm kê nguồn script/style, frame, kết nối và domain chính thức.
2. Chọn policy cụ thể, không mở rộng wildcard chỉ để hết lỗi.
3. Khi phù hợp, dùng chế độ **report-only** để quan sát trước một số chính sách có hỗ trợ; không xem report-only là thực thi.
4. Sửa tài nguyên hợp lệ hoặc thiết kế nonce/hash cho nội dung động.
5. Bật enforce theo cohort, giám sát lỗi chức năng và dấu hiệu bypass.
6. Dọn cấu hình legacy, bảo vệ các endpoint tương đương.

HSTS cần cân nhắc phạm vi subdomain, điều kiện HTTPS và tác động lâu dài trước khi bật chính sách mạnh; không triển khai một setting không thể hỗ trợ ở những host hợp lệ.

### TLS

Khi nâng mặc định TLS, cần hiểu những client không còn kết nối được và có giải pháp nâng cấp. Không khuyến khích bật lại giao thức/thuật toán bị đánh giá không an toàn trên public endpoint vì một thiết bị cũ; nếu bắt buộc có giải pháp chuyển tiếp, phải có ranh giới, phê duyệt, hạn cuối và tránh làm giảm an toàn của toàn bộ dịch vụ.

## 15. Least privilege: refactor quyền mặc định mà không chặn nghiệp vụ

Một hệ thống legacy có thể dùng cùng một service account cho mọi tác vụ: xem báo cáo, nhập điểm, xử lý thanh toán và gửi email. Khi chuyển sang **least privilege**, không nên chỉ thu hồi wildcard và chờ lỗi xuất hiện trong production.

### Phương pháp phân rã

1. Liệt kê từng workload, entrypoint, owner và thao tác thực sự cần.
2. Vẽ **permission-to-operation mapping**: quyền nào được dùng để thực hiện công việc nào?
3. Tạo danh tính/role riêng theo chức năng; tách read-only khỏi write/admin.
4. Chạy kiểm tra quyền trong môi trường test và canary với dữ liệu đại diện.
5. Áp deny-by-default cho tài nguyên ngoài phạm vi.
6. Giám sát lỗi `ACCESS_DENIED` theo principal/action, không bật wildcard để sửa nhanh.
7. Thu hồi credential/service account cũ sau khi mọi đường đã đổi.
8. Rà soát định kỳ quyền không được dùng và các exception quá hạn.

### Ví dụ permission matrix

| Workload | Đọc tiến độ học | Ghi điểm | Xem trạng thái thanh toán | Hoàn tiền |
|---|---|---|---|---|
| `student-portal` | Theo quyền học viên | DENY | Theo đơn của mình | DENY |
| `grading-service` | ALLOW trong phạm vi lớp | ALLOW với role giảng viên đã xác thực | DENY | DENY |
| `enrollment-service` | Theo nhiệm vụ | DENY | Read-only, scope theo order | DENY |
| `reporting-worker` | Read-only đã hạn chế tenant | DENY | Dữ liệu đã cho phép | DENY |
| `refund-worker` | DENY | DENY | Đọc đúng giao dịch | Chỉ khi lệnh hoàn tiền đã phê duyệt |

Một workload có credential mTLS hợp lệ chưa được quyền thực hiện mọi operation. Kiểm tra **workload identity + action + actual resource + tenant + business state** tại service đích.

## 16. Secure default cho network và workload

### Chuyển từ allow-all sang default deny

Trong Kubernetes hoặc hạ tầng cloud, việc thêm NetworkPolicy, security group hay egress control giúp giảm bề mặt tấn công. Nhưng một policy quá rộng có thể bỏ lọt rủi ro; một policy quá hẹp có thể ngắt DNS, identity, secret rotation hoặc telemetry.

```yaml
# Mẫu minh họa default-deny ingress/egress trong namespace.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: learning-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Đây là **điểm khởi đầu**, không phải cấu hình sản xuất hoàn chỉnh. Cần thêm các policy allow rõ ràng cho lưu lượng cần thiết. NetworkPolicy cho phép theo tính cộng dồn; policy khác vẫn có thể mở kết nối, và việc thực thi phụ thuộc CNI cũng như trường hợp mạng đặc biệt.

### Các bước rollout

- Inventory traffic hợp lệ trong khoảng đủ dài; xác định đích DNS, IdP, database, queue, KMS, monitoring.
- Test deny/allow từ workload thực, không chỉ kiểm tra file YAML.
- Áp dụng theo namespace/workload canary, quan sát kết nối bị chặn.
- Thêm allow rule chính xác cho dependency hợp lệ, không mở `0.0.0.0/0` một cách tùy tiện.
- Giới hạn hostNetwork, privileged container, hostPath và service account mặc định.
- Xác minh pod mới không thể bỏ qua policy do thiếu sidecar hoặc injection bị tắt.
- Khi rollback, chỉ quay về cấu hình được phê duyệt mà không tái mở các đường đã xác định là nguy hiểm.

**Network default deny không thay authorization.** Một request đi qua đường đã mở vẫn phải có danh tính và quyền thực hiện nghiệp vụ.

## 17. Thiết kế compatibility exception an toàn

Một số người dùng hoặc đối tác có lý do hợp lệ để chuyển chậm. Ngoại lệ có thể cần thiết, nhưng phải khác hoàn toàn với "tắt kiểm soát".

### Thuộc tính ngoại lệ bắt buộc

| Thuộc tính | Ví dụ |
|---|---|
| Chủ thể | Một client ID hoặc service principal cụ thể |
| Phạm vi | Một operation/read-only endpoint; một tenant/resource class |
| Lý do | SDK chưa tương thích; lịch thay thế được phê duyệt |
| Kiểm soát còn giữ | Authn, authorization, tenant isolation, rate limit, audit |
| Kiểm soát bổ sung | IP allowlist hỗ trợ giảm rủi ro, token ngắn hạn, giám sát |
| Chủ sở hữu | Người chịu trách nhiệm xử lý và xác nhận kết thúc |
| Thời điểm hết hạn | Ngày/giờ hoặc sự kiện cắt cụ thể |
| Cách thu hồi | Vô hiệu hóa tại policy/verifier, kiểm tra hiệu lực |
| Bằng chứng | Ticket phê duyệt, test và usage metrics |

IP allowlist chỉ là tín hiệu/hàng rào phụ, **không phải** bằng chứng danh tính hoặc quyền. Ngoại lệ không được bỏ qua bất biến như cấm truy cập chéo tenant hoặc kiểm tra token đã bị thu hồi.

### Trường hợp không nên cho ngoại lệ

- Mật khẩu, token hay khóa đã bị phát hiện rò rỉ.
- Một endpoint không auth cho phép đọc dữ liệu riêng tư của người khác.
- Một account support có thể bỏ MFA và chiếm bất kỳ tài khoản nào.
- Một flag cho phép bỏ qua chữ ký webhook và cấp quyền tài chính.
- Một vai trò rộng hơn cần thiết mà không có cách giám sát/giới hạn.

Trong các trường hợp ấy, cần cung cấp đường thay thế an toàn: thiết lập lại credential, token exchange, workflow hỗ trợ có xác minh hoặc endpoint version mới; không giữ lỗ hổng dưới tên "compatibility mode".

## 18. Pseudocode: secure default với ngoại lệ có ràng buộc

Giả sử một API export tài liệu từng cho phép thiếu scope; muốn đổi sang bắt buộc scope cụ thể và xác minh resource ownership. Đội vận hành có thể hỗ trợ một số client cũ bằng **cách cấp scope đúng sau khi xác minh**, thay vì bỏ authorization.

```typescript
type VerifiedCaller = {
  principalId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
  clientId: string;
};

type ExportResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "confidential";
};

type Decision = { allow: true } | {
  allow: false;
  reason: "MISSING_SCOPE" | "WRONG_TENANT" |
          "UNAUTHORIZED_RESOURCE" | "POLICY_UNAVAILABLE";
};

async function authorizeExport(
  actor: VerifiedCaller,
  resource: ExportResource,
): Promise<Decision> {
  if (actor.tenantId !== resource.tenantId) {
    return { allow: false, reason: "WRONG_TENANT" };
  }

  // Policy được kiểm tra tại service đích, không tin feature flag client.
  const policy = await trustedPolicyStore.getCurrent();
  if (!policy) {
    return { allow: false, reason: "POLICY_UNAVAILABLE" };
  }

  const scopeGranted = actor.scopes.has("documents:export");
  if (!scopeGranted) {
    // Các client cũ phải thực hiện migration để nhận token có scope.
    // Không có nhánh cho phép export chỉ vì "legacyClient=true".
    return { allow: false, reason: "MISSING_SCOPE" };
  }

  const ownershipGranted = await policy.mayExport(
    actor.principalId,
    resource.ownerId,
    resource.classification,
    resource.id,
  );
  if (!ownershipGranted) {
    return { allow: false, reason: "UNAUTHORIZED_RESOURCE" };
  }

  return { allow: true };
}
```

### Đường tương thích ở đâu?

Một endpoint chuyển đổi được bảo vệ có thể kiểm tra client ID, owner, scope và hợp đồng, rồi **cấp token mới đúng quyền** cho client đủ điều kiện. Sau đó client đi qua cùng `authorizeExport`. Như vậy, cơ chế tương thích giúp **thu được bằng chứng hợp lệ**, không sửa kết quả authorization thành ALLOW khi thiếu bằng chứng.

Các hàm trong ví dụ là pseudocode; triển khai thật còn cần xác minh token, quyền tenant, TTL, transaction, audit, rate limit và xử lý cache. Đặc biệt phải kiểm tra lại resource khi export job thực thi nếu dữ liệu/quyền có thể thay đổi sau khi yêu cầu được nhận.

## 19. Fail securely: không để lỗi trở thành bypass

Một số hệ thống cũ có nhánh xử lý như sau:

```typescript
// Ví dụ CHỐNG CHỈ ĐỊNH, không sử dụng:
try {
  return await checkPermissions(request);
} catch {
  return true; // fail open để "người dùng không bị lỗi"
}
```

Nhánh này biến một sự cố của Policy Decision Point thành đường cấp quyền không xác minh. Attacker có thể lợi dụng độ trễ/lỗi phụ thuộc để truy cập ngoài scope.

### Ma trận xử lý lỗi

| Điều kiện | Hành vi an toàn | Cách giảm gián đoạn hợp lệ |
|---|---|---|
| Identity provider tạm lỗi | Không chấp nhận danh tính mới chưa được xác minh | Tiếp tục phiên đã xác thực còn hiệu lực theo chính sách |
| PDP timeout | Không tạo ALLOW mới khi thiếu quyết định | Cache quyết định đã phê duyệt theo actor/action/resource/TTL |
| Secret/KMS không truy cập được | Không bỏ xác minh signature/MAC | Key cache được bảo vệ và chính sách rotate/offline rõ |
| Database thiếu owner/tenant | Không coi resource là public | Trả lỗi có kiểm soát, đưa dữ liệu vào quy trình sửa |
| Rate limiter không hoạt động | Không cho phép lưu lượng không giới hạn vào endpoint nhạy cảm | Ngưỡng bảo vệ dự phòng đã thử |
| Cache permission hết hạn | Không tiếp tục dùng ALLOW vô thời hạn | Revalidate từ nguồn policy đáng tin |
| Network policy chưa đồng bộ | Không dựa vào network làm kiểm soát duy nhất | Authorization tại service đích |
| Consumer nhận event trùng | Không thực hiện side effect lần hai | Inbox/dedupe/idempotency, transaction |

### Cache quyết định phải đủ ngữ cảnh

Một cache key theo mỗi user là không đủ nếu quyền khác nhau giữa từng tài liệu và tenant. Cần ràng buộc principal, action, resource, tenant, context, policy version và expiry phù hợp. Cập nhật quyền hoặc thu hồi identity phải có chính sách invalidation.

**Fail securely** không có nghĩa dừng toàn bộ dịch vụ. Một đường đọc danh mục public có thể tiếp tục phục vụ từ cache hợp lệ, trong khi đường xuất dữ liệu cá nhân hoặc hoàn tiền phải giữ kiểm tra mạnh. Quan trọng là hành vi khi lỗi được **định nghĩa trước và kiểm thử**, không phải nhánh ngẫu nhiên trong exception handler.

## 20. Trải nghiệm người dùng và khả năng truy cập

Secure default không thành công nếu người dùng hợp lệ bị bỏ rơi sau khi thay đổi.

### Trước thay đổi

- Giải thích **điều gì sẽ thay**, **vì sao cần**, **khi nào áp dụng**, và **người dùng cần làm gì**.
- Gửi thông báo qua kênh đáng tin trong sản phẩm và kênh liên hệ đã xác nhận; tránh mẫu thông báo giống phishing.
- Cung cấp khả năng kiểm tra thiết bị/client tương thích và công cụ tự phục vụ khi phù hợp.
- Đảm bảo thao tác mới dùng được bằng bàn phím, trình đọc màn hình và trên thiết bị được hỗ trợ.
- Chuẩn bị quy trình cho người dùng mất thiết bị, tài khoản ít hoạt động, không có số điện thoại hoặc dùng mạng yếu.

### Trong thay đổi

- Không bắt người dùng nhập lại mật khẩu chỉ để đáp ứng yêu cầu bảo mật không liên quan nếu có thể dùng re-auth hợp lệ.
- Cho phép thử phương thức mới trước khi vô hiệu hóa phương thức cũ, khi threat model cho phép.
- Lỗi "không được cấp quyền" phải đủ rõ để người dùng biết có thể yêu cầu quyền nào, nhưng không làm lộ sự tồn tại/dữ liệu của đối tượng ngoài quyền.
- Với thông báo client không tương thích, chỉ hướng tới nguồn nâng cấp chính thức và hỗ trợ.
- Đo tỷ lệ thao tác thành công, session recovery, liên hệ hỗ trợ và trường hợp người dùng bị khóa nhầm.

### Sau thay đổi

- Đối soát các nhóm sử dụng thấp, không chỉ nhóm canary hoạt động thường xuyên.
- Duy trì tài liệu recovery và quy trình hỗ trợ phân quyền.
- Thu hồi các lối đi legacy theo lịch; không để một nút "trợ giúp" trở thành bypass MFA hoặc authorization.
- Sửa thông báo, hướng dẫn và accessibility khi telemetry cho thấy người dùng hợp lệ gặp khó khăn.

## 21. Observability để biết điều gì bị ảnh hưởng

Không thể rollout an toàn nếu không phân biệt **truy cập đáng bị chặn** với **người dùng hợp lệ bị chặn nhầm**.

### Tín hiệu nên thu

| Tín hiệu | Cách sử dụng | Dữ liệu không được thu |
|---|---|---|
| Policy decision ALLOW/DENY | Kiểm tra thay đổi quyền, lỗi theo route và nhóm | Password, OTP, token thô |
| API version/client ID | Xác định phụ thuộc legacy và nhóm cần hỗ trợ | API key sống |
| Session/auth failure | Phát hiện đăng nhập thất bại sau đổi cookie/MFA | Mã xác minh, session cookie |
| Security header/CSP report | Phát hiện frontend hợp lệ bị chặn | Nội dung nhạy cảm trong URL/body |
| Network connection denied | Bổ sung allowlist cần thiết theo identity/đích | Secret, packet payload nhạy cảm |
| Data migration progress | Biết số record thiếu metadata, lỗi dữ liệu | Bản ghi cá nhân không cần thiết |
| Recovery/support event | Phát hiện tài khoản không thể chuyển đổi | Câu trả lời xác minh danh tính, mật khẩu |
| Old endpoint usage | Phát hiện việc vẫn dùng legacy trước và sau sunset | Credential hoặc request body |

Tập telemetry phải giới hạn cardinality, quyền xem, thời gian lưu, ẩn danh khi thích hợp và tuân thủ chính sách dữ liệu. Không bật logging toàn bộ request làm "bước chẩn đoán tạm" sau khi đã đưa secure default.

### Dashboard theo cohort

Một dashboard có thể hiển thị tỷ lệ đăng nhập thành công, tỷ lệ API 4xx/5xx, số client legacy còn hoạt động, số lượng giao dịch bị chặn do quyền, thời gian hỗ trợ và hoạt động nghi ngờ. Cần phân biệt tác động có ý nghĩa bảo mật (ví dụ chặn request không có quyền) với sự cố tính năng hợp lệ (ví dụ token renewal lỗi).

## 22. Canary, shadow evaluation và điều kiện cắt

### Shadow evaluation phù hợp trong trường hợp nào?

Với một số thay đổi authorization, có thể **đánh giá policy mới song song** và log quyết định so sánh trong khi policy cũ vẫn được thực thi, để phát hiện sai khác trước rollout. Tuy nhiên:

- Shadow evaluation **không phải enforcement** và không làm an toàn hơn hành vi cũ.
- Nếu policy cũ có lỗ hổng nghiêm trọng, không tiếp tục cho phép request nguy hiểm chỉ để đo thêm.
- Kết quả shadow phải được bảo vệ khỏi rò dữ liệu, không log nội dung tài nguyên nhạy cảm.
- Kết luận "new DENY, old ALLOW" cần phân loại: hành vi cũ sai quyền hay policy mới từ chối nhầm?
- Cần quan sát cả những đường không có traffic trong thời gian shadow.

### Canaries

1. Chọn nhóm đại diện: browser/mobile, tenant, khu vực, partner, workload, phiên bản dữ liệu.
2. Gắn policy version, feature state và trạng thái client vào telemetry ở mức cần thiết.
3. Chạy trước bộ test allow/deny và đường recovery.
4. Mở theo tỷ lệ nhỏ, theo dõi một số chu kỳ nghiệp vụ đủ đại diện.
5. Dừng tăng rollout nếu tỷ lệ khóa nhầm, lỗi tính năng hoặc sự cố bảo mật vượt ngưỡng đã duyệt.
6. Sau khi sửa, kiểm tra lại nhóm bị ảnh hưởng; không coi tự hết lỗi là đã khắc phục.
7. Tiếp tục mở nhóm khi cả chỉ số security và availability đáp ứng tiêu chí.

### Stop conditions

- Có bằng chứng truy cập chéo tenant hoặc cấp quyền ngoài policy.
- Credential cũ đã thu hồi vẫn được chấp nhận.
- Một đường bypass mới xuất hiện khi bật compatibility flag.
- Tỷ lệ thao tác hợp lệ thất bại vượt ngưỡng đã định, nhất là nhóm người dùng dễ bị ảnh hưởng.
- Rate limit/CPU/PDP trở thành bottleneck gây gián đoạn vượt mục tiêu.
- Không còn khả năng xác minh chính sách do telemetry hoặc test bị hỏng.

**Quyết định dừng rollout** khác với **mở lại hành vi yếu**. Có thể dừng phát hành, khôi phục UI, sửa client, giữ chức năng public hợp lệ hoặc giới hạn phạm vi; không mặc định quay lại cấp quyền vô kiểm soát.

## 23. Rollback không được đồng nghĩa với downgrade bảo mật

Trong hệ thống legacy, rollback có thể an toàn hoặc nguy hiểm tùy thành phần.

| Loại rollback | Có thể chấp nhận khi | Không được làm |
|---|---|---|
| Rollback UX | Giao diện mới lỗi nhưng chính sách bảo mật backend giữ nguyên | Ẩn lỗi bằng cách tắt xác thực |
| Rollback release code | Bản cũ vẫn hiểu policy/dữ liệu mới và thực thi invariant | Chạy code cũ cho phép dữ liệu private thành public |
| Rollback cấu hình | Quay về cấu hình đã phê duyệt, không vượt invariant | Bật `allowAll` hoặc trust mọi origin vô thời hạn |
| Rollback database migration | Có phương án tương thích schema, không làm mất quyền mới | Ghi đè owner/tenant hoặc mở quyền vì thiếu metadata |
| Rollback credential | Có đường recovery/rotation hợp lệ | Tái kích hoạt khóa/password bị thu hồi vì nghi lộ |
| Dừng ép client nâng cấp | Được phép nếu client cũ còn nằm trong policy an toàn | Bật lại thuật toán/endpoint không còn tin cậy |

### Nguyên tắc tiến hóa đơn điệu đối với invariant

Một khi đã đóng một **đường vượt quyền**, việc rollback để phục hồi tính năng không được tự mở lại đường đó. Nếu không thể thỏa điều kiện này bằng phiên bản cũ, cần bản vá tương thích, circuit breaker cho tác vụ không rủi ro hoặc quy trình xử lý an toàn khác.

Trong kế hoạch cutover, xác định rõ **khả năng đảo ngược nào tồn tại**: giao diện có thể quay lại, feature có thể dừng, nhưng trạng thái credential đã bị thu hồi hoặc dữ liệu đã phân loại lại có thể không cho phép trở về semantics cũ.

## 24. Kiểm thử đầy đủ: bảo mật lẫn khả dụng

Một bộ test chỉ chứng minh secure default đã được bật không đủ. Cần test các **hành vi thực tế** với cả client cũ/mới và nhóm dữ liệu cũ/mới.

### Ma trận kiểm thử mẫu

| Tình huống | Principal/client | Kết quả mong đợi |
|---|---|---|
| Tài nguyên private đúng owner | User hợp lệ với policy mới | ALLOW |
| Tài nguyên private khác tenant | User hợp lệ nhưng sai tenant | DENY, không lộ dữ liệu |
| Tài nguyên thiếu metadata | Client bất kỳ | Không tự public, có đường xử lý dữ liệu |
| Client chưa cập nhật API | Đối tác có owner | Nhận lỗi/đường upgrade rõ, không bypass |
| Token sai audience | Token có chữ ký hợp lệ cho service khác | DENY |
| CORS origin không được phép | Browser từ domain không trong allowlist | Browser không được cấp quyền CORS |
| MFA mới thành công | User có yếu tố hợp lệ | Đăng nhập/đổi quyền theo chính sách |
| Mất yếu tố MFA | User có quyền nhưng mất thiết bị | Recovery có kiểm soát, không bỏ MFA vô điều kiện |
| Network egress không cần thiết | Workload thử nghiệm | DENY ở tầng mạng |
| PDP timeout | Endpoint export riêng tư | Không tạo ALLOW mới |
| Cache policy cũ | Quyền đã thu hồi | Không tiếp tục cấp quyền quá hạn |
| Race hai request | Cùng một resource | Không phá business invariant |
| Job chỉ chạy hàng tháng | Client đặc thù đã chuyển | Vẫn hoạt động trong lịch chạy tương ứng |
| Event gửi trùng | Producer hợp lệ | Side effect thực hiện đúng một lần theo hợp đồng |
| Rollback UI | Client quay lại bản giao diện cũ | Invariant backend vẫn được bảo vệ |
| Debug/logging | Request mang secret giả | Không có secret trong log/trace/exception |

### Những loại kiểm thử cần phối hợp

- **Unit test:** policy resolution, default value, parser, authorization checks.
- **Integration test:** client thực, DB, KMS, IdP, proxy, broker và telemetry.
- **End-to-end:** luồng đăng nhập, mua khóa học, export, hồi phục tài khoản, quyền multi-tenant.
- **Migration test:** backfill, restart, retry, schema cũ/mới chạy song song.
- **Negative test:** bypass gateway, sai tenant, missing config, bad signature, revoked credentials.
- **Chaos/fault injection:** IdP/PDP/DB/cache timeout, khóa/connection mất, node dùng policy cũ.
- **Accessibility test:** trải nghiệm bước nâng cấp bảo mật và recovery.
- **Post-deploy verification:** kiểm tra policy và kiểm soát ở runtime, không chỉ ở CI.

Mọi test từ chối nên đối chiếu **side effect thực tế**, không chỉ mã HTTP. Nếu API trả 403 nhưng job đã xuất tệp hoặc outbox đã phát event, invariant đã bị vi phạm.

## 25. Một tình huống đầy đủ: nâng mặc định quyền học liệu

### Bối cảnh

Nền tảng học trực tuyến có nhiều trường. Hệ thống cũ dùng `visibility = NULL` để biểu diễn chưa cài đặt; một số code path hiểu `NULL` là public, số khác hiểu là private. Một ứng dụng mobile cũ gọi API không gửi thông tin tenant trên một số endpoint. Người dùng trả phí cần đọc được nội dung đã mua, còn người không có quyền không được tải nội dung riêng của tenant khác.

Đội phát triển muốn:

- Mặc định mọi tài liệu mới là private nếu chưa có quyết định xuất bản rõ ràng.
- Các tài liệu public phải có trạng thái/policy xác nhận.
- API đọc luôn kiểm tra owner, tenant và entitlement.
- Các client cũ không bị mất quyền học hợp pháp chỉ vì thiếu migration.
- Sau cutover không còn endpoint cũ hoặc cache đưa dữ liệu private ra công khai.

### Phân tích ranh giới tin cậy

```mermaid
flowchart LR
  U["User / mobile / browser"] --> G["Gateway"]
  G --> C["Course API"]
  C --> P["Verified identity + resource policy"]
  P --> DB[("Documents + entitlement DB")]
  C --> X[("CDN / object storage")]
  J["Legacy export job"] --> DB
  E["Event consumer"] --> DB
  A["Admin publish console"] --> DB
```

Các đường `Legacy export job`, `Event consumer` và `Admin publish console` cũng phải được review. Nếu chỉ đổi policy trong `GET /courses` mà quên URL tải file đã cấp hoặc một job export, dữ liệu vẫn có đường rò rỉ.

### Kế hoạch đề xuất

1. **Inventory:** thống kê documents có visibility NULL, chia theo owner/tenant/classification; kiểm tra client usage.
2. **Write contract:** mọi writer mới phải ghi visibility hợp lệ và owner/tenant; reject dữ liệu thiếu.
3. **Backfill:** chỉ gán public cho tài nguyên có bằng chứng xuất bản; những bản ghi thiếu bằng chứng được private hoặc chờ phân loại theo chính sách.
4. **Security invariant:** mọi đường đọc dữ liệu riêng phải kiểm tra resource/tenant, gồm export, signed URL và cache.
5. **Expand:** phát hành API/client mới hỗ trợ verified tenant và entitlement, cung cấp hướng dẫn nâng cấp.
6. **Canary:** đánh giá theo nhóm tenant/client, chạy test cross-tenant, positive purchase và ít hoạt động.
7. **Migrate:** đổi client cũ, hỗ trợ user hợp lệ, cấp token scope đúng thông qua bước chuyển đổi được xác minh.
8. **Contract:** cắt endpoint legacy, invalidation URL/cache, thu hồi scope/token cũ theo chính sách.
9. **Post-cutover:** kiểm tra người dùng hợp lệ vẫn mở được bài học, đồng thời tenant khác không đọc được.
10. **Clean-up:** xóa cờ, code branch NULL=public và quy trình ngoại lệ quá hạn.

### Một mẫu test nghiệp vụ

```typescript
describe("secure default visibility", () => {
  it("does not expose missing-policy documents across tenants", async () => {
    const doc = await fixture.createDocument({
      tenantId: "school-b",
      ownerId: "teacher-b",
      visibility: null,
    });
    const userA = await fixture.loginUser("student-a", "school-a");

    const response = await api.get("/documents/" + doc.id, userA);
    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain("SECRET-B-CANARY");

    const after = await fixture.readDocument(doc.id);
    expect(after.visibility).toBeNull();
    expect(await fixture.countUnauthorizedDownloads(doc.id)).toBe(0);
  });

  it("keeps an approved public catalog item accessible", async () => {
    const doc = await fixture.createApprovedPublicDocument();
    const response = await api.get("/public/documents/" + doc.id);
    expect(response.status).toBe(200);
  });
});
```

Đây là pseudocode dùng cho integration test với dữ liệu giả và API giả định. Test thực tế còn cần đợi các tác vụ bất đồng bộ, kiểm tra cache/CDN và database audit để chứng minh không có side effect ngoài ý muốn.

### Câu hỏi thảo luận

- Nếu một trường trước đây chủ động chia sẻ tài liệu với trường khác, có nên xóa quyền chia sẻ khi đổi secure default? Cần giữ quyền đã được cấp và xác minh hợp lệ, không tự đổi thành public.
- Nếu một client không thể nâng cấp kịp, có thể cho nó dùng token chung không? Không nên; cần đường chuyển đổi được bảo vệ, phạm vi nhỏ, hạn dùng và owner rõ.
- Nếu policy engine lỗi, có thể phục vụ tài liệu private từ cache không? Chỉ khi có quyết định đã được xác thực, đúng resource/principal, còn hiệu lực và policy cho phép.
- Nếu phát hiện URL tải file cũ đã làm lộ dữ liệu, có nên giữ tới hết hạn rollout? Phải đánh giá và thu hồi theo mức rủi ro; không giữ lỗ hổng dưới danh nghĩa tương thích.

## 26. Checklist review trước production

- [ ] Đã định nghĩa cụ thể secure default và ranh giới các lựa chọn người dùng được phép thay đổi.
- [ ] Đã xác định người dùng, client, workload và partner phụ thuộc hành vi cũ.
- [ ] Đã có bất biến bảo mật cho authn/authz, tenant, credential, secret, log và lỗi.
- [ ] Đã phân loại nhóm hành vi legacy không thể duy trì dù có lỗi tương thích.
- [ ] Có migration plan expand–migrate–contract với ngày cắt và owner cụ thể.
- [ ] Policy thiếu/sai không tự trở thành ALLOW hoặc public ngoài chủ đích.
- [ ] Đã backfill dữ liệu từ bằng chứng đáng tin; record mơ hồ không tự public.
- [ ] Các đường đọc/ghi HTTP, broker, batch, support và export thực thi cùng invariant.
- [ ] Feature flag được quyết định server-side, không được bỏ authn hoặc tenant check bắt buộc.
- [ ] Ngoại lệ tương thích có phạm vi, lý do, phê duyệt, thời hạn và audit.
- [ ] Client còn hỗ trợ có đường nâng cấp an toàn, tài liệu và recovery phù hợp.
- [ ] Đã kiểm tra cookie, session, SSO, API version, CORS, TLS và security headers.
- [ ] Đã kiểm tra quyền của service account, IAM, egress và network policy.
- [ ] Lỗi IdP/PDP/KMS/DB/cache không tạo fallback cho phép tất cả.
- [ ] Có test ALLOW cho nghiệp vụ hợp lệ và DENY cho mọi đường vượt quyền quan trọng.
- [ ] Đã kiểm thử transaction, concurrency, replay và idempotency nếu có side effect.
- [ ] Có canary, shadow evaluation khi phù hợp, chỉ số theo cohort và tiêu chí dừng.
- [ ] Rollback không tái bật credential bị thu hồi hoặc đường truy cập không an toàn.
- [ ] Không ghi mật khẩu/token/OTP hoặc dữ liệu nhạy cảm vào telemetry khi debug.
- [ ] Có post-deploy verification và kế hoạch xóa legacy code/flags/roles.
- [ ] Mọi quyết định còn rủi ro có owner và thời hạn; không còn ngoại lệ vô chủ.

## 27. Ghi nhớ

**Thêm secure default không phá người dùng** là một bài toán **tiến hóa kiến trúc an toàn**, không chỉ thay một giá trị cấu hình. Cần biết hành vi legacy nào còn được sử dụng, phân biệt tương thích hợp lệ với bypass, giữ bất biến bảo mật ở mọi đường thực thi, cung cấp đường chuyển đổi và phục hồi cho người dùng, rồi cắt cơ chế cũ theo lịch có thể kiểm chứng.

Một thiết kế tốt thực hiện **đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu** ngay cả trong quá trình migration. Khi gặp lỗi, hệ thống không tự cấp quyền; khi cần rollback, hệ thống không mở lại đường đã biết không an toàn; khi người dùng hợp lệ chưa tương thích, hệ thống cung cấp giải pháp nâng cấp hoặc hỗ trợ được xác minh thay vì một nút "bỏ bảo mật". Thành công được đo bằng **hai bằng chứng đồng thời**: các thao tác trái quyền vẫn bị chặn và những luồng hợp pháp tiếp tục vận hành hoặc được chuyển đổi một cách có trách nhiệm.
