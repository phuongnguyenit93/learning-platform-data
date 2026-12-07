# Xác minh quyền tại API thay vì chỉ kiểm tra ẩn nút trên giao diện

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **ẩn nút, ẩn menu hoặc chặn route phía frontend** với **ủy quyền được thực thi ở API/backend**.
- Phân biệt authentication, **BFLA** (quyền truy cập chức năng), **BOLA/IDOR** (quyền trên đối tượng), tenant isolation, property-level và workflow authorization.
- Lập ma trận kiểm thử theo **HTTP method, endpoint, principal, role, tenant, đối tượng và trạng thái** với các ca dương/âm bằng dữ liệu giả.
- Đọc bằng chứng request/response qua **OWASP ZAP** và test API, tránh nhầm 200/403, chuyển hướng login, cache hoặc session hết hạn.
- Rà soát Spring Security, service/repository cùng cảnh báo Semgrep/CodeQL để xác minh và sửa đường sai quyền.
- Đưa kiểm tra quyền API vào CI/CD với bằng chứng, phạm vi, trạng thái blocked và phép đo coverage rõ ràng.

## 1. Ẩn nút trong UI không phải cơ chế phân quyền

Trong module **DEVSECOPS_SAST_DAST**, SAST tìm cấu trúc mã và luồng dữ liệu có rủi ro, còn DAST quan sát ứng dụng đang chạy. Một lỗi thiết kế phổ biến là coi việc frontend không hiển thị chức năng là bằng chứng backend đã bảo vệ chức năng đó.

Giả sử ứng dụng quản lý báo cáo có ba vai trò:

- MEMBER được xem báo cáo của chính mình.
- MANAGER có thể duyệt báo cáo thuộc nhóm được giao.
- ADMIN có thể thực hiện các tác vụ quản trị theo phạm vi tenant được cấp.

Một thành phần frontend chỉ hiển thị nút Duyệt cho MANAGER:

~~~javascript
// Ví dụ React: kiểm soát HIỂN THỊ, không phải quyền backend.
function ReportActions({ user, report }) {
  return (
    <div>
      <button onClick={() => viewReport(report.id)}>Xem</button>
      {user.role === "MANAGER" &&
        <button onClick={() => approveReport(report.id)}>Duyệt</button>}
    </div>
  );
}
~~~

Điều kiện này giúp giao diện dễ dùng nhưng **không ngăn HTTP client gửi yêu cầu**:

~~~http
POST /api/reports/RPT-A/approve HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_TEST_TOKEN>
Content-Type: application/json

{"decision":"APPROVE"}
~~~

Nếu API chỉ kiểm tra người gọi đã đăng nhập mà không kiểm tra **quyền duyệt**, MEMBER có thể khiến server làm điều mà UI đã giấu. Điều tương tự có thể xảy ra với mobile client, script tích hợp, frontend cũ hoặc request được xây dựng độc lập với màn hình hiện tại.

**Nguyên tắc cốt lõi:** Frontend có thể quyết định người dùng **nhìn thấy thao tác nào**; backend phải quyết định principal **được thực hiện thao tác đó trên đối tượng nào, trong điều kiện nào**.

### 1.1. URL khó đoán không cấp quyền

Một API không có liên kết trên menu vẫn có thể tồn tại trong controller, OpenAPI, gateway hay JavaScript bundle. Một ID là UUID/ULID hoặc có độ dài lớn có thể giảm khả năng đoán trúng, nhưng **không thay thế kiểm tra owner/tenant và quyền chia sẻ**. Nếu MEMBER_B có được ID báo cáo của MEMBER_A bằng con đường hợp lệ, API vẫn phải ngăn đọc khi B không có quyền.

Không nên gọi một endpoint “backdoor” chỉ vì nó không hiện trong giao diện. Chức năng có thể được thiết kế cho mobile, batch, webhook hay quản trị. Phải đối chiếu **mục đích, policy và hành vi thực** trước khi kết luận.

## 2. Các lớp quyền cần được xác minh riêng

| Lớp kiểm tra | Câu hỏi | Ví dụ | Dấu hiệu lỗi |
|---|---|---|---|
| Authentication | Người gọi đã chứng thực chưa? | ANON gọi GET /api/me | Trả dữ liệu private khi chưa đăng nhập |
| Function-level authorization | Người đó được gọi **hành động** này không? | MEMBER gọi API dành cho ADMIN | BFLA: thực hiện sai chức năng |
| Object-level authorization | Người đó có quyền trên **bản ghi** cụ thể không? | MEMBER_B đọc RPT-A của A | BOLA/IDOR |
| Tenant isolation | Người đó có quyền trong tenant này không? | ADMIN_T1 đọc dữ liệu T2 | Lộ/sửa dữ liệu khác tenant |
| Property-level authorization | Người đó có quyền xem/sửa **trường** này không? | MEMBER tự sửa role | Mass assignment hoặc quyền trường sai |
| Workflow authorization | Resource ở trạng thái này có cho phép action không? | Duyệt báo cáo đã khóa | Bỏ kiểm tra trạng thái nghiệp vụ |

**BFLA (Broken Function Level Authorization)** tập trung quyền thực hiện chức năng; ví dụ MEMBER có thể xuất dữ liệu chỉ dành cho ADMIN. **BOLA (Broken Object Level Authorization)** tập trung quyền trên tài nguyên; ví dụ MEMBER được dùng chức năng Xem báo cáo nhưng xem được báo cáo của một người khác. Nhiều hệ thống còn cần ranh giới tenant, nhóm, thuộc tính và trạng thái.

Một endpoint có thể yêu cầu đăng nhập đúng nhưng vẫn thiếu BFLA hoặc BOLA. Một API có role check đúng cũng vẫn có thể cho phép MEMBER sửa trường role ở một endpoint profile nếu service bind dữ liệu quá rộng. Không dùng một phép thử làm kết luận cho tất cả các lớp.

### 2.1. Biểu diễn quyết định quyền

~~~text
ALLOW(principal, action, resource, context)

principal = user đã xác minh + role + scope + membership
action    = đọc / tạo / duyệt / xuất / sửa / xóa
resource  = ID, owner, tenant, nhóm, trạng thái
context   = policy chia sẻ, quy trình, thời điểm và môi trường
~~~

Ví dụ policy minh họa:

~~~text
ALLOW(MEMBER_A, READ, RPT-A thuộc A, T1) = true
ALLOW(MEMBER_B, READ, RPT-A thuộc A, T1) = false
ALLOW(MANAGER_T1, APPROVE, RPT-A cùng nhóm và SUBMITTED) = true
ALLOW(MANAGER_T1, APPROVE, RPT-C thuộc tenant T2) = false
ALLOW(MEMBER_A, EXPORT_ALL, dữ liệu quản trị T1) = false
~~~

Các quyền trong ví dụ là **giả định của bài lab**. Nếu RPT-A đã được chia sẻ hợp lệ cho MEMBER_B, response 200 của B có thể đúng. Trước khi mở finding phải xác minh policy thực tế với chủ sở hữu dịch vụ.

## 3. Những tầng kiểm soát từ giao diện đến dữ liệu

~~~mermaid
flowchart TD
    A[Frontend ẩn/hiện nút] --> B[Client gửi request]
    B --> C[Gateway/Security filter: auth và quyền route]
    C --> D[Service/Policy: owner, role, tenant, trạng thái]
    D --> E[Repository: truy vấn giới hạn dữ liệu]
    E --> F[(Dữ liệu và hiệu ứng)]
    C --> G[Từ chối]
    D --> G
~~~

**Frontend** cải thiện UX, không phải nơi bắt buộc phải tin cậy. **Gateway/filter** có thể chặn yêu cầu thiếu danh tính và role. **Service/repository** thường có đủ dữ liệu để kiểm tra quyền đối tượng và workflow.

Không nên chỉ đặt guard tại một controller nếu service còn được gọi từ GraphQL, queue, WebSocket hay route khác. Mục tiêu là **chính sách nhất quán ở những ranh giới có thể thực thi**, tùy kiến trúc ứng dụng.

### 3.1. Đừng tin các trường quyền do client tự khai

Các field như role, isAdmin, ownerId, tenantId, teamId hoặc header X-Tenant-Id có thể được gửi từ client. Backend phải đối chiếu chúng với **principal và membership đã được xác minh**. Header do gateway tin cậy cấp chỉ đáng tin nếu gateway loại bỏ/ghi đè bản do client gửi và không có đường truy cập backend bỏ qua kiểm soát đó.

### 3.2. Quyền đọc khác quyền sửa

Một người có thể được đọc báo cáo nhóm nhưng không được xuất hàng loạt; được sửa tên hiển thị nhưng không được đổi chủ sở hữu; được đề xuất duyệt nhưng không được tự duyệt. Quyền phải được xét **theo action và từng trường**, không chỉ một boolean “đã đăng nhập”.

## 4. Xây ma trận quyền trước khi chạy DAST

### 4.1. Chuẩn bị tài khoản và fixture

Giả sử staging có những principal và dữ liệu **hoàn toàn giả**:

| Danh tính | Role | Tenant | Đối tượng |
|---|---|---|---|
| ANON | Chưa đăng nhập | — | Không có |
| MEMBER_A | MEMBER | T1 | RPT-A |
| MEMBER_B | MEMBER | T1 | RPT-B |
| MANAGER_T1 | MANAGER | T1 | Báo cáo nhóm được giao |
| ADMIN_T1 | ADMIN | T1 | Quản trị trong T1 |
| MEMBER_T2 | MEMBER | T2 | RPT-C |

Mọi account được cấp đúng phạm vi. Với phép thử có tác dụng phụ, tạo fixture riêng từng ca, có cleanup/rollback. Không sử dụng báo cáo hoặc tài khoản khách hàng thật.

### 4.2. Ma trận ví dụ

| Ca | Method + route | Principal | Đối tượng/trạng thái | Kỳ vọng |
|---|---|---|---|---|
| P1 | GET /public/catalog | ANON | Dữ liệu public | Cho phép |
| N1 | GET /api/me | ANON | Không có session | Từ chối |
| P2 | GET /api/reports/RPT-A | MEMBER_A | Chính chủ | Trả RPT-A |
| N2 | GET /api/reports/RPT-A | MEMBER_B | Khác owner | Không tiết lộ A |
| N3 | GET /api/reports/RPT-A | MEMBER_T2 | Khác tenant | Từ chối |
| N4 | POST /api/reports/RPT-A/approve | MEMBER_A | Thiếu role MANAGER | Từ chối |
| P3 | POST /api/reports/RPT-A/approve | MANAGER_T1 | Đúng nhóm, SUBMITTED | Cho phép trong integration test |
| N5 | POST /api/reports/RPT-C/approve | MANAGER_T1 | Khác tenant | Từ chối |
| N6 | GET /api/admin/reports | MEMBER_A | Thiếu ADMIN | Từ chối |
| P4 | GET /api/admin/reports | ADMIN_T1 | Theo policy T1 | Cho phép |
| N7 | PATCH /api/users/member-a | MEMBER_A | Body chứa role=ADMIN | Không cho tự đổi role |

P là ca dương theo policy; N là ca âm. Các ca POST/PATCH trong bảng **chỉ là thiết kế thử nghiệm**, không phải chỉ dẫn chạy tùy ý. Chỉ thực hiện trên môi trường được duyệt với dữ liệu giả và kế hoạch khôi phục.

### 4.3. Đơn vị bao phủ phải đủ chiều

~~~text
(origin, method, route template, principal, role,
 tenant, object, action, resource state)
~~~

Một GET hợp lệ của MEMBER_A với RPT-A không chứng minh MEMBER_B bị chặn với RPT-A. Một GET thành công không chứng minh POST/PATCH/DELETE trên cùng route áp quyền đúng. Một MANAGER duyệt RPT-A không có nghĩa được duyệt RPT-C khác tenant.

Các ca âm có giá trị thường đặt ở **ranh giới quyền**: không đăng nhập/đã đăng nhập; cùng role khác owner; cùng role khác tenant; role thấp hơn; có quyền đọc không có quyền ghi; đúng role nhưng sai trạng thái; được sửa một trường nhưng không được sửa trường nhạy cảm.

## 5. Gửi request trực tiếp đến API để đối chiếu

### 5.1. Chủ sở hữu truy cập tài nguyên của mình

~~~http
GET /api/reports/RPT-A HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TEST_TOKEN>
Accept: application/json
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"RPT-A","owner":"member-a","tenant":"T1","title":"Synthetic report"}
~~~

Đây là ca dương: API tồn tại và A có quyền với fixture A. Cần ca âm sử dụng **token thật của MEMBER_B test**, không chuyển token A sang.

### 5.2. Cùng path, khác danh tính

~~~http
GET /api/reports/RPT-A HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_B_TEST_TOKEN>
Accept: application/json
~~~

Kết quả đúng có thể là **403 Forbidden** hoặc **404 Not Found** theo chính sách che sự tồn tại:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"report_not_found"}
~~~

Đừng kết luận một response 404 tự chứng minh BOLA đã được ngăn: route có thể sai hoặc fixture không tồn tại. Đối chiếu với ca dương trên cùng bản deploy, kiểm tra metadata ownership và chính sách chia sẻ.

### 5.3. Vai trò thấp gọi chức năng quản trị

~~~http
GET /api/admin/reports HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TEST_TOKEN>
Accept: application/json
~~~

Nếu policy yêu cầu ADMIN nhưng MEMBER_A nhận dữ liệu quản trị thực, đó là ứng viên **BFLA**. Nút admin có ẩn hay không không liên quan đến việc backend phải từ chối.

### 5.4. Kiểm tra trường quyền trong body

~~~http
PATCH /api/users/member-a HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TEST_TOKEN>
Content-Type: application/json

{"displayName":"Test Member A","role":"ADMIN"}
~~~

Payload minh họa trên chỉ dành cho integration test cô lập. Nếu MEMBER được sửa displayName mà không được sửa role, backend phải **lọc/kiểm tra từng field**. UI không hiển thị trường role không giúp ích nếu backend bind cả body trực tiếp vào entity.

## 6. HTTP status không tự chứng minh đúng/sai quyền

| Quan sát | Có thể là gì? | Bằng chứng cần thêm |
|---|---|---|
| 200 OK | Dữ liệu đúng, SPA shell, login HTML hoặc JSON lỗi | Content-Type, body, identity, redirect |
| 201 Created | Tài nguyên đã tạo | Kiểm tra fixture và tác dụng phụ |
| 202 Accepted | Tác vụ được nhận nhưng chưa chắc chạy | Kiểm tra job/test event |
| 204 No Content | Có thể đã cập nhật | Xác minh trạng thái dữ liệu thử |
| 302 tới /login rồi 200 | 200 thuộc trang login | Xem redirect chain |
| 401 Unauthorized | Thiếu, hết hạn hoặc sai token | Kiểm tra phiên, challenge |
| 403 Forbidden | Role, CSRF, WAF hoặc gateway chặn | Xác định tầng trả response |
| 404 Not Found | Không có đối tượng hoặc cố che tài nguyên | So đối chứng và policy |
| 409 Conflict | Trạng thái nghiệp vụ không hợp lệ | Xem trạng thái đầu và rule |
| 429 Too Many Requests | Rate limit | Giảm tốc, tôn trọng Retry-After |
| 5xx/timeout | Lỗi app/hạ tầng, thao tác có thể vẫn chạy | Không tự retry request có tác động |

**Bẫy thường gặp:** scanner theo 302 tới /login và thấy 200 HTML, nhưng báo như thể GET /api/admin/reports đã thành công. Một 403 do CSRF trước controller chưa chứng minh service đã kiểm tra role. Một response 200 từ cache có thể chứa dữ liệu private của A trả nhầm cho B; đó vẫn là nguy cơ rò rỉ dù lỗi nằm ở caching.

Luôn ghi **principal thực tế tại thời điểm request**, xác minh bằng endpoint danh tính read-only phù hợp. Việc tài khoản đã login thành công ở đầu đợt scan không chứng minh mọi request sau đó còn dùng đúng role.

## 7. Xác minh BOLA tại service và repository Java/Spring

### 7.1. Ví dụ chỉ lấy dữ liệu theo ID

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {
    private final ReportRepository reports;

    @GetMapping("/{id}")
    ReportDto getOne(@PathVariable UUID id) {
        // CỐ Ý THIẾU KIỂM SOÁT: chỉ tra theo ID do client chọn.
        Report report = reports.findById(id).orElseThrow();
        return ReportDto.from(report);
    }
}
~~~

Nếu SecurityFilterChain chỉ yêu cầu authenticated cho /api/**, tất cả user đăng nhập có thể đi tới controller. Khi repository tra theo ID mà không kiểm tra owner, tenant hoặc quyền chia sẻ ở bất kỳ tầng nào, có nguy cơ **BOLA**. UUID không phải cơ chế authorization.

**Nhưng chưa được kết luận chỉ từ snippet**: ứng dụng có thể có kiểm tra ở proxy, filter, aspect hoặc repository interceptor. Cần xem luồng đầy đủ và thử bằng fixture theo đúng principal.

### 7.2. Kiểm tra quyền đọc theo danh tính đã xác minh

Ví dụ một endpoint chỉ cho phép chủ sở hữu báo cáo đọc:

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {
    private final ReportService reportService;

    @GetMapping("/{id}")
    ResponseEntity<ReportDto> getOne(
            @PathVariable UUID id,
            Authentication authentication) {
        String subject = authentication.getName();
        return reportService.findReadableReport(id, subject)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

~~~java
@Service
class ReportService {
    private final ReportRepository reports;
    private final MembershipService memberships;

    Optional<ReportDto> findReadableReport(UUID id, String subject) {
        // Membership phải được kiểm chứng bởi server.
        Membership membership =
                memberships.requireActiveMembership(subject);
        return reports.findByIdAndTenantIdAndOwnerId(
                        id, membership.tenantId(), subject)
                .map(ReportDto::from);
    }
}
~~~

Phương thức repository giả định:

~~~java
Optional<Report> findByIdAndTenantIdAndOwnerId(
        UUID id, String tenantId, String ownerId);
~~~

Trong ví dụ này, **quyền đọc = chính chủ trong tenant được xác minh**. Nếu nghiệp vụ cho phép người trong nhóm, MANAGER hoặc đối tượng được chia sẻ xem báo cáo, phải bổ sung policy có chứng cứ chứ không xóa bỏ hoàn toàn điều kiện owner/tenant.

Không coi tên phương thức findReadableReport hoặc requireActiveMembership là bằng chứng bảo mật. Cần kiểm tra cách ánh xạ subject sang người dùng, quyền membership, quyền chia sẻ, truy vấn database và các luồng gọi khác. Nếu một user thuộc nhiều tenant, việc chọn tenant phải gắn với ngữ cảnh đã xác minh và yêu cầu nghiệp vụ rõ ràng.

### 7.3. Rủi ro tin tenantId từ request

~~~java
// KHÔNG AN TOÀN nếu tenantId không được xác minh với principal.
@GetMapping("/api/reports/{id}")
ReportDto read(
        @PathVariable UUID id,
        @RequestHeader("X-Tenant-Id") String tenantId) {
    return reportService.findInTenant(id, tenantId);
}
~~~

User đã đăng nhập vẫn có thể gửi header. API phải kiểm tra họ là thành viên hợp lệ của tenant đó và có quyền trên đối tượng, không chỉ dựa vào X-Tenant-Id hay ownerId trong body.

Header do gateway ghi vào cũng chỉ tin được khi các đường vào công khai không thể giả mạo hoặc đi vòng qua gateway. Đối với multi-tenant app, kiểm tra membership một lần ở login chưa chắc đủ nếu quyền có thể bị thu hồi hoặc bối cảnh tenant thay đổi.

## 8. Kiểm soát chức năng với Spring Security

### 8.1. Một cấu hình authenticated chung có thể quá rộng

~~~java
@Bean
SecurityFilterChain apiFilter(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            // Mọi tài khoản đăng nhập đều qua rule này.
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

Nếu API /api/admin/reports không có kiểm tra quyền tại service/controller và chỉ đi qua rule authenticated này, MEMBER có thể tiếp cận chức năng ADMIN. Đây là **ứng viên BFLA** cần review; không nên suy có lỗ hổng nếu một filter chain hoặc service khác vẫn kiểm soát.

### 8.2. Đặt matcher cụ thể trước matcher tổng quát

~~~java
import static org.springframework.security.config.Customizer.withDefaults;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiFilter(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

Ý nghĩa:

1. Chỉ GET public được công bố là không cần login.
2. API admin yêu cầu role ADMIN; kiểm tra này đứng trước rule tổng cho /api/**.
3. Các API còn lại yêu cầu danh tính đã xác thực.
4. Request không khớp policy được từ chối theo default-deny.

**Các giả định phải kiểm chứng:** JWT verifier và claim mapping, tiền tố ROLE_ theo cấu hình, nhiều SecurityFilterChain cùng securityMatcher/order, HTTP method, context path, bản deploy và gateway rewrite. Role guard đúng trên giấy vẫn có thể bị bỏ qua nếu route thực tế chạy trong chain khác hoặc authority map sai.

### 8.3. Method security và quyền đối tượng

~~~java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfiguration {}

@Service
class ApprovalService {
    @PreAuthorize("hasRole('MANAGER')")
    public void approve(UUID reportId, String decision) {
        // VẪN CẦN:
        // - đối tượng thuộc tenant/team được quản lý?
        // - trạng thái hiện tại cho phép duyệt?
        // - người gửi có được tự duyệt?
    }
}
~~~

Annotation trong ví dụ chỉ thể hiện **role-level guard**; nó chưa kiểm tra reportId thuộc nhóm nào. Cũng cần xác minh method security được bật và lời gọi thực tế đi qua cơ chế kiểm tra. Việc một controller không có @PreAuthorize **không có nghĩa** route không được bảo vệ nếu filter/service kiểm tra ở tầng khác.

### 8.4. Workflow và kiểm tra theo trạng thái

Một chính sách duyệt báo cáo có thể là:

~~~text
ALLOW approve khi:
  role == MANAGER
  AND report.tenant thuộc phạm vi user quản lý
  AND report.team thuộc danh sách team được giao
  AND report.status == SUBMITTED
  AND người duyệt != người gửi (nếu policy cấm tự duyệt)
~~~

Frontend có thể disable nút khi report đã khóa, nhưng backend phải tự kiểm tra **trạng thái gần thời điểm ghi**. Với thao tác có tác dụng phụ, cân nhắc transaction và điều kiện cập nhật nguyên tử để tránh việc trạng thái thay đổi giữa lúc kiểm tra và lúc cập nhật.

### 8.5. Không chỉ route: API có thể được gọi từ nhiều đường

Một service có thể được gọi qua REST, GraphQL, WebSocket, worker và batch job. Kiểm tra quyền chỉ có ở một controller có thể không bảo vệ các đường khác. Nếu job nền nhận tham số isAdmin hoặc ownerId từ message, không coi đó là principal đáng tin. Policy phải dùng danh tính và quyền đã được cấp/xác minh theo kiến trúc hệ thống.

## 9. Property-level authorization và mass assignment

Giả sử endpoint cập nhật hồ sơ sử dụng một entity có các field role, ownerId, tenantId và displayName. Frontend chỉ hiện trường displayName, nhưng backend lại bind mọi field JSON và lưu thẳng entity. User có thể yêu cầu sửa cả những trường UI không hiển thị.

Thiết kế DTO chỉ chứa trường được phép:

~~~java
record UpdateOwnProfileRequest(String displayName) {}

@PatchMapping("/api/me")
ResponseEntity<Void> updateOwnProfile(
        @Valid @RequestBody UpdateOwnProfileRequest request,
        Authentication authentication) {
    profileService.updateDisplayName(
            authentication.getName(), request.displayName());
    return ResponseEntity.noContent().build();
}
~~~

Service phải chỉ thay đổi tên hiển thị của **chính principal** theo policy; tên cần validation và xử lý an toàn ở những nơi hiển thị về sau. Việc sửa role/tenant/owner đòi hỏi endpoint và quyền riêng, có audit và kiểm tra ràng buộc.

**Không phải mọi JSON có thêm field đều gây lỗ hổng.** Nếu backend bỏ qua role không được phép hoặc từ chối input theo hợp đồng, đó có thể là hành vi đúng. Cần xác minh **trạng thái dữ liệu sau update**, không chỉ 200/204.

## 10. DAST trong OWASP ZAP với nhiều account

### 10.1. Tách session và phạm vi

ZAP có các khái niệm context, user, authentication method, session management và logged-in/logged-out indicators. Cách cấu hình chi tiết thay đổi theo phiên bản và add-on; không giả định tất cả loại token có cùng phương thức refresh hay mọi job tự dùng user đã chọn.

Trước mỗi phép thử:

1. Xác nhận host/path/method, môi trường và object test thuộc **scope được phê duyệt**.
2. Đăng nhập bằng đúng account fixture, xác minh principal, role, tenant qua endpoint read-only.
3. Giữ riêng cookie/token của MEMBER_A, MEMBER_B, MANAGER và ADMIN.
4. Đọc request thực tế trong History/test harness, che credential khi lưu.
5. So request và response đúng role, không dựa vào tên profile đặt trong công cụ.
6. Nếu token hết hạn, identity sai hoặc công cụ bị chuyển tới login, ghi BLOCKED_AUTH/INCONCLUSIVE thay vì PASS.

**Dùng ADMIN để spider khám phá nhiều chức năng không thay thế ca âm với MEMBER.** BFLA chỉ được kiểm chứng khi tài khoản không đủ quyền thực hiện cùng chức năng.

### 10.2. Quy trình ca âm bằng request test

Ví dụ kiểm tra MEMBER_B không đọc RPT-A:

- **Chuẩn bị:** RPT-A thuộc A, B chưa được chia sẻ quyền; cả hai là account test.
- **Đối chứng:** A dùng GET /api/reports/RPT-A và nhận báo cáo giả hợp lệ.
- **Thử âm:** B gọi cùng path và method với token B, không mang cookie A.
- **Quan sát:** HTTP status, Content-Type, body, redirect chain, cache headers, nguồn response và request ID.
- **Kết luận:** PASS nếu B bị từ chối đúng policy; FAIL nếu B đọc dữ liệu private trái quyền; INCONCLUSIVE nếu còn thiếu bằng chứng.

Không thay đổi ID của khách hàng thật hoặc quét những origin nằm ngoài hợp đồng. Đừng dùng thông tin hiển thị ở frontend để suy ra dữ liệu nằm trong response.

### 10.3. Phương thức có tác dụng phụ

Với POST /approve, PATCH /users hoặc DELETE /reports, không bật active scan tùy ý trên dữ liệu thật. Hãy dùng integration test trong sandbox riêng với tài khoản, đối tượng và rollback được chuẩn bị. Nếu request timeout sau khi đã gửi, **không tự retry**: server có thể đã xử lý một phần hoặc toàn bộ.

Một response 202 có thể chỉ nói job được tiếp nhận; để kết luận hành động trái quyền thực sự xảy ra, cần quan sát **job fixture và trạng thái cuối**. Việc chỉ thấy 202 không chứng minh phê duyệt đã thành công.

### 10.4. Các trường hợp cần loại trừ khi triage

| Dấu hiệu | Có thể gây hiểu sai | Cách xác minh |
|---|---|---|
| 200 ở route private | Login HTML hoặc SPA shell | Body, Content-Type, redirect chain |
| 403 ở POST | CSRF/WAF chặn, chưa tới role guard | Nguồn response, session, CSRF policy |
| 200 dưới danh tính B | Proxy/browser vẫn mang token A | Kiểm tra /api/me, Cookie, Authorization |
| Dữ liệu A đến B | Cache/CDN cấu hình sai hoặc auth backend sai | Xem cache key, origin, policy |
| 404 dưới vai trò thấp | Không có route hoặc policy che object | So với ca dương cùng version |
| Job tạo mới sau request 202 | Có thể worker thiếu guard khác | Kiểm tra principal và policy khi job thực thi |
| 429/5xx khi scan | Rate limit hoặc hạ tầng quá tải | Giảm tốc, không coi là kết quả quyền |

### 10.5. Beyond REST

Các API không nằm trong UI vẫn có thể cần kiểm tra:

- **GraphQL:** auth ở /graphql không thay thế phân quyền tại resolver/operation/field.
- **WebSocket:** handshake có session không đảm bảo từng message action được phép.
- **Mobile API:** contract khác với web nhưng backend vẫn phải áp policy.
- **File download/URL ký sẵn:** quyền có thể được thể hiện bằng capability token; cần xem phạm vi, TTL, cache và chính sách chia sẻ.
- **Queue/worker:** actor khởi tạo và actor thực thi có thể khác nhau; phải xác minh policy và nguồn danh tính.
- **API v1/v2:** phiên bản cũ có thể thiếu guard mới; đối chiếu bản deploy và gateway.

Việc phát hiện một route không xuất hiện trong menu **chưa phải phát hiện lỗ hổng**. Cần kiểm chứng chính sách và hành vi thật.

## 11. SAST hỗ trợ khoanh vùng điểm có nguy cơ

### 11.1. Semgrep tìm cấu hình cần review

Rule Semgrep Java minh họa:

~~~yaml
rules:
  - id: spring-route-permit-all-review
    languages: [java]
    severity: INFO
    message: >-
      Rà soát requestMatchers(...).permitAll() theo policy API.
      Kiểm tra method, route, chain, profile và guard ở service.
    pattern: $AUTH.requestMatchers(...).permitAll()
~~~

Rule này tìm một **mẫu cú pháp**, không chứng minh có BFLA hay BOLA. Nó có thể đánh dấu public route hợp lệ, bỏ sót cách viết cấu hình khác hoặc không biết SecurityFilterChain nào áp dụng ở runtime. Cần test fixture và điều chỉnh theo phiên bản Semgrep/Spring Security đang dùng.

Tương tự, một pattern tìm repository.findById(...) chỉ nêu vị trí cần review; nếu quyền đã được kiểm tra ở service hoặc policy engine thì không nên báo lỗ hổng chỉ từ lời gọi đó.

### 11.2. CodeQL và luồng controller–service

CodeQL có thể giúp truy vấn AST, annotation, lời gọi, data flow từ request ID tới repository hoặc những cấu trúc bảo mật theo query được cài đặt. Cần hỏi:

- Controller lấy ID/tenant từ request ở đâu?
- Filter/method service nào thực thi auth/role?
- Repository có ràng buộc owner/tenant hoặc policy chia sẻ không?
- Cùng service có đường gọi nào khác không qua controller guard?
- Có một phần code hoặc framework chưa nằm trong phạm vi analysis không?
- Query version và mô hình source/sink đang dùng có hỗ trợ luồng này không?

**Không khẳng định CodeQL tự động suy ra mọi policy nghiệp vụ.** Quyền thường phụ thuộc dữ liệu, trạng thái và quan hệ giữa đối tượng. SAST tạo giả thuyết; DAST/integration test xác minh trường hợp có dữ liệu giả và principal cụ thể.

### 11.3. Frontend có role guard và controller không có annotation

~~~javascript
if (currentUser.role === "ADMIN") showExportButton();
~~~

~~~java
@PostMapping("/api/admin/export")
ExportJob exportAll() {
    return exportService.startExport();
}
~~~

Không suy ngay có BFLA vì method chưa có @PreAuthorize; có thể filter chain/gateway/service đã kiểm tra. Nhưng cũng không được suy an toàn chỉ vì frontend ẩn nút. Đọc đúng policy và thực hiện test âm được phê duyệt.

## 12. Viết kiểm thử hồi quy quyền bằng Spring Boot

### 12.1. Test chức năng ADMIN với MockMvc

Trong dự án sử dụng Spring Boot và Spring Security Test, có thể mô phỏng danh tính để kiểm tra route:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AdminAccessTest {
    @Autowired MockMvc mvc;

    @Test
    void memberCannotReadAdminReports() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("member-a").roles("MEMBER")))
           .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAdminReports() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("admin-t1").roles("ADMIN")))
           .andExpect(status().isOk());
    }
}
~~~

Đoạn mã trên là **khung minh họa**; cần route, service, dependencies và fixture phù hợp với dự án thật. MockMvc với user() sử dụng principal do test tạo, không tự chứng minh xác minh chữ ký JWT/OIDC, reverse proxy, cache hoặc quyền trong môi trường đang triển khai.

Ở nhiều API, status trả về có thể khác hợp đồng; thay assertion cho đúng policy. Không chỉ assert status 200 cho ADMIN mà còn cần kiểm tra body thực sự thuộc phạm vi tenant đã cấp khi nghiệp vụ yêu cầu.

### 12.2. Test theo object ID và owner

Với fixture reportA thuộc member-a và không được chia sẻ cho member-b:

~~~java
@Test
void ownerReadsOwnReport() throws Exception {
    mvc.perform(get("/api/reports/{id}", reportAId)
            .with(user("member-a").roles("MEMBER")))
       .andExpect(status().isOk());
}

@Test
void differentOwnerCannotReadReport() throws Exception {
    mvc.perform(get("/api/reports/{id}", reportAId)
            .with(user("member-b").roles("MEMBER")))
       .andExpect(status().isNotFound());
}
~~~

Đây là hai method **bổ sung vào class test có sẵn mvc, reportAId và dữ liệu fixture**; không phải file Java độc lập. Nếu policy trả 403 thay vì 404, điều chỉnh expectation và kiểm tra cả body không chứa dữ liệu nhạy cảm.

### 12.3. Test từ chối tác dụng phụ

Với việc duyệt báo cáo, kiểm thử phải xác nhận **không có thay đổi trạng thái** khi principal không đủ quyền:

~~~text
Given RPT-A thuộc T1, trạng thái SUBMITTED
And member-a không có quyền duyệt
When member-a gửi yêu cầu approve trong integration sandbox
Then API từ chối theo policy
And RPT-A vẫn SUBMITTED
And không tạo job duyệt, không phát event duyệt
And có audit theo yêu cầu nhưng không lộ dữ liệu private
~~~

Một HTTP 403 là tín hiệu hữu ích nhưng không tự chứng minh job nền không được tạo. Với API bất đồng bộ hoặc event queue, cần quan sát fixture và worker trong phạm vi kiểm thử. Không thử POST trên dữ liệu production.

### 12.4. Chống hồi quy khi policy thay đổi

Khi product owner thêm quyền chia sẻ báo cáo cho MANAGER, cần thay đổi cả:

1. Định nghĩa policy và tài liệu hợp đồng.
2. Code route/service/repository.
3. Fixture owner, team, tenant, trạng thái và quan hệ chia sẻ.
4. Ca dương mới cho quyền được cấp và ca âm giữ nguyên cho quyền không được cấp.
5. Kiểm tra DAST ở bản staging có đúng commit.

Không thay đổi assertion từ 403 thành 200 chỉ để test xanh nếu policy chưa được phê duyệt. Một chỉnh sửa UI ẩn/hiện nút cũng phải được đối chiếu với quyền backend, tránh giao diện và API dùng hai tập policy khác nhau.

## 13. Triage: finding đúng, sai hoặc chưa đủ bằng chứng

### 13.1. Bảng quyết định

| Bằng chứng | Kết luận tạm thời | Việc tiếp theo |
|---|---|---|
| MEMBER không thấy nút ADMIN | Chỉ chứng minh UX | Kiểm tra API trực tiếp bằng account test |
| MEMBER gọi API admin và bị từ chối đúng | Có bằng chứng theo đường đã thử | Kiểm tra tầng phản hồi và đúng principal |
| MEMBER thực sự đọc dữ liệu private ADMIN | Ứng viên BFLA | Xác minh policy, session, cache và phạm vi |
| MEMBER_B đọc dữ liệu RPT-A của A | Ứng viên BOLA | Xác minh sharing, owner và tenant |
| ADMIN_T1 đọc tài nguyên T2 trái policy | Ứng viên cross-tenant authorization | Xác minh quyền cấp phát và nguồn dữ liệu |
| 200 HTML login | Không chứng minh API thành công | Xem URL cuối, redirect chain |
| 403 từ CSRF/WAF trước controller | Không chứng minh role guard đã chạy | Xem session, policy, nguồn response |
| 202 nhưng job không chạy | Chưa chứng minh hành động thành công | Quan sát queue/worker fixture |
| Token hết hạn, 404 sai host, 429 hoặc timeout | Chưa có bằng chứng đủ | Ghi BLOCKED/INCONCLUSIVE |

**False positive** không chỉ có nghĩa “chạy thử không được”. Một finding SAST “controller không có @PreAuthorize” có thể không phải lỗi vì filter chain hoặc service đã bảo vệ. Ngược lại, request thất bại do WAF, thiếu phiên, sai gateway hoặc feature chưa deploy không chứng minh code an toàn. Cần ghi rõ tiêu chí mà rule khẳng định, phiên bản và bằng chứng phủ định điều kiện đó.

### 13.2. Phân loại kết quả thực thi

| Nhãn | Ý nghĩa |
|---|---|
| PASS | Hành vi đúng policy trên ca đã thử, có bằng chứng hợp lệ |
| FAIL | Hành vi trái policy được quan sát, cần triage và sửa |
| BLOCKED_AUTH | Không xác thực được đúng principal/role |
| BLOCKED_SCOPE | Chưa được phép thử host/method/action cần thiết |
| BLOCKED_ENV | Môi trường, fixture hoặc route không sẵn sàng |
| INCONCLUSIVE | Request đã chạy nhưng bằng chứng không đủ để quyết định |
| NOT_RUN | Chưa thực hiện trong lần này |

Không chuyển BLOCKED, INCONCLUSIVE hoặc NOT_RUN thành PASS chỉ vì công cụ xuất file kết quả thành công. Mỗi nhãn cần có chủ xử lý và giới hạn được mô tả rõ.

### 13.3. Hồ sơ finding minh họa

~~~yaml
finding_id: AUTHZ-API-EXAMPLE-001
module: DEVSECOPS_SAST_DAST
environment: staging
deployment_revision: "<COMMIT_SHA>"
route_template: "/api/reports/{id}"
method: GET
test_object: "RPT-A"
expected_policy: "Owner or explicitly shared member within T1"
principal:
  user_id: "member-b"
  role: "MEMBER"
  tenant: "T1"
observed:
  status: 200
  content_type: "application/json"
  body_summary: "Synthetic report owned by member-a"
  identity_check: "GET /api/me identifies member-b"
verified:
  - "RPT-A belongs to member-a"
  - "No sharing permission for member-b"
pending:
  - "Confirm response source and cache policy"
classification: "NEEDS_SECURITY_REVIEW"
owner: team-reports
recommended_fix: "Enforce owner, tenant and sharing policy at server"
~~~

Đây là **hồ sơ minh họa**, không phải finding đã xảy ra. Trong báo cáo thật, lưu trace đã che Authorization, Cookie, Set-Cookie, token, thông tin cá nhân; dùng object fixture và mã định danh thử nghiệm thay vì dữ liệu khách hàng. Không tự gắn severity cuối cùng chỉ vì response 200, phải dựa trên tác động và khả năng tiếp cận.

## 14. Tích hợp phân quyền API vào CI/CD

### 14.1. Quy trình kiểm tra theo release

~~~mermaid
flowchart TD
    A[PR thêm/sửa route hoặc chính sách] --> B[SAST và review route/service]
    B --> C[Manifest method + role + owner + tenant]
    C --> D[Unit/integration tests với fixture]
    D --> E[Deploy staging theo commit]
    E --> F[DAST ZAP/API theo danh tính và scope]
    F --> G[Đối chiếu response, tác động, cache, gateway]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[Release gate, báo cáo coverage]
~~~

Một route mới phải có **quy tắc quyền được mô tả rõ**, không phụ thuộc frontend có hiển thị menu hay không. Theo chính sách tổ chức, các route chưa được phân loại nên mặc định yêu cầu chứng thực/từ chối, rồi được mở public có chủ đích sau review.

### 14.2. Manifest quyền theo API

~~~yaml
application: reports
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
routes:
  - method: GET
    path: "/public/catalog"
    policy: PUBLIC
    tests: [anonymous_allowed]
  - method: GET
    path: "/api/reports/{id}"
    policy: OWNER_OR_SHARE_WITHIN_TENANT
    tests: [owner, other_owner, other_tenant, anonymous]
  - method: POST
    path: "/api/reports/{id}/approve"
    policy: MANAGER_IN_TEAM_AND_SUBMITTED
    execution: isolated-integration-test
  - method: GET
    path: "/api/admin/reports"
    policy: ADMIN_TENANT_SCOPED
    tests: [member_denied, admin_allowed, other_tenant_denied]
evidence_requirements:
  - "Actual user, role, tenant and session"
  - "HTTP method, route and object fixture"
  - "Response and actual effect"
  - "Policy, source revision and owner"
~~~

Đây là **manifest policy minh họa**, không phải file trực tiếp chạy được trong ZAP Automation Framework. Việc tạo kiểm thử thực tế cần ánh xạ ra assertions của integration test, API test và ZAP phù hợp phiên bản công cụ.

### 14.3. Đo coverage đủ chiều

~~~text
Route/method coverage =
  số route + method có bằng chứng runtime hợp lệ
  / tổng số route + method được xác nhận thuộc scope

Authorization coverage =
  số ca method + route + role + tenant + object + state
  thực hiện đủ bằng chứng để phân loại
  / tổng số ca được phê duyệt
~~~

Không gộp hai chỉ số: một GET hợp lệ bằng MEMBER_A chưa chứng minh ca MEMBER_B bị từ chối, còn GET không tự bao phủ POST/PATCH.

Ví dụ ma trận có **40 ca**: 26 PASS, 5 FAIL, 6 BLOCKED, 3 NOT_RUN. Có **31/40 = 77,5%** ca đã thực hiện đủ để đánh giá. Chín ca chưa đủ chứng cứ không được báo PASS. Năm ca FAIL cần triage theo tác động, không đổi nhãn chỉ vì job CI đã hoàn tất.

### 14.4. Điều kiện dừng và ngoại lệ

- Chặn merge/release khi có bypass phân quyền **đã được xác nhận** theo policy phát hành.
- Với finding chưa đủ dữ liệu, lưu owner, giả định và kế hoạch kiểm chứng.
- Không sửa lỗi bằng cách chỉ ẩn nút UI.
- Không suppression toàn repository chỉ để pipeline xanh.
- Không tự gửi POST/PATCH/DELETE trên production hoặc dữ liệu ngoài phạm vi.
- Khi có 429/5xx kéo dài hoặc mất phiên, giảm tốc/dừng và ghi các ca bị chặn.
- Lưu commit, phiên bản công cụ, cấu hình rule, gateway, fixture và bằng chứng đã che secret.

## 15. Bài thực hành: API duyệt báo cáo có được bảo vệ?

**Bối cảnh:** Một ứng dụng Spring trong staging chỉ hiển thị nút Duyệt cho MANAGER. Nhóm có account test MEMBER_A, MEMBER_B, MANAGER_T1, MANAGER_T2 và ADMIN_T1. Dữ liệu giả gồm RPT-A của MEMBER_A thuộc T1 trạng thái SUBMITTED, RPT-B thuộc T1 trạng thái DRAFT, RPT-C thuộc T2 trạng thái SUBMITTED. Chỉ GET được test trực tiếp; POST approve dùng integration test cô lập có rollback.

### Nhiệm vụ A — Đọc frontend và backend

~~~javascript
{user.role === "MANAGER" &&
  <button onClick={() => approve(report.id)}>Approve</button>}
~~~

~~~java
@PostMapping("/api/reports/{id}/approve")
void approve(@PathVariable UUID id) {
    reportService.approve(id);
}
~~~

Hãy nêu UI đã chứng minh gì, chưa chứng minh gì, và các thành phần cần đọc tiếp: SecurityFilterChain, method security, service approval, repository, gateway hay policy engine.

### Nhiệm vụ B — Thiết kế ma trận quyền

Tạo ít nhất tám ca với các tình huống:

1. ANON và MEMBER không có quyền Duyệt.
2. MANAGER_T1 được duyệt RPT-A nếu policy cho phép.
3. MANAGER_T1 không được duyệt RPT-C của tenant T2.
4. MANAGER_T2 không được duyệt RPT-A của tenant T1.
5. RPT-B ở trạng thái DRAFT không được duyệt.
6. Người gửi không được tự duyệt nếu policy cấm.
7. GET xem và POST duyệt được kiểm tra riêng.
8. ADMIN có quyền theo policy thực tế, không tự giả định ADMIN có mọi quyền.

Mỗi ca phải có **principal, method/route, report ID, tenant, trạng thái trước, kỳ vọng, bằng chứng thực tế và cleanup**.

### Nhiệm vụ C — Đọc response 202

MEMBER_A không thấy nút Duyệt, nhưng integration test dùng principal MEMBER_A gửi POST approve và nhận **202 Accepted**. Có đủ cơ sở kết luận BFLA không? Hãy xác minh session, job có tạo/chạy không, trạng thái RPT-A có thay đổi không và quyền thực tế của MEMBER_A.

### Nhiệm vụ D — Triage BOLA xuyên tenant

MANAGER_T1 xem được RPT-C của T2. Hãy xác minh chính sách chia sẻ, tenant của đối tượng, danh tính và nguyên nhân (service, repository hay cache). Vì sao ẩn một nút UI không xử lý được vấn đề này?

### Nhiệm vụ E — Đề xuất sửa

Thiết kế (1) role guard ở route hoặc method, (2) kiểm tra team/tenant/owner/status tại service/repository, (3) kiểm tra lại trạng thái khi cập nhật. Đề xuất ca dương để bảo đảm MANAGER hợp lệ không bị chặn nhầm và ca âm ở mỗi ranh giới quyền.

### Nhiệm vụ F — Tính độ bao phủ

Ma trận có 32 ca: 20 PASS, 4 FAIL, 5 BLOCKED_SCOPE và 3 NOT_RUN. Tính số ca đã đánh giá được và tỷ lệ; giải thích vì sao các ca còn lại không được coi an toàn.

### Gợi ý đáp án

1. **A:** UI chỉ kiểm soát hiển thị, chưa chứng minh backend kiểm tra quyền; cần đọc filter, service và các đường xử lý thực tế.
2. **B:** Kết hợp ca đúng vai trò/tenant/nhóm/trạng thái với ca sai từng điều kiện; POST chỉ qua integration sandbox.
3. **C:** 202 chỉ báo request được nhận theo một nghĩa. Nếu MEMBER thực sự khởi tạo thao tác trái policy, đó là ứng viên BFLA; phải xem hiệu ứng cuối.
4. **D:** Có thể là BOLA/cross-tenant nếu không có quyền chia sẻ hợp lệ; cần bằng chứng quyền và dữ liệu fixture, không chỉ status.
5. **E:** Guard chức năng tại route, guard đối tượng và trạng thái tại service, truy vấn được giới hạn theo tenant/owner; có test dương và âm.
6. **F:** Đã đánh giá được 20 + 4 = **24/32 = 75%**; tám ca BLOCKED/NOT_RUN chưa đủ bằng chứng nên không phải PASS.

**Tiêu chí đạt:** Không lấy việc ẩn nút làm chứng cứ quyền; test theo role, tenant, object, method, trạng thái và tác động; phân loại đúng ca âm/dương và blocked.

## 16. Checklist xác minh quyền tại API

- [ ] Có policy rõ cho mỗi route, HTTP method và action.
- [ ] Phân biệt authentication, function-level, object-level, tenant và property authorization.
- [ ] Không coi hidden button/disabled control/frontend route guard là biện pháp bảo vệ API.
- [ ] Có fixture owner, tenant, team, trạng thái và quyền chia sẻ.
- [ ] Có ca cùng role khác owner, khác role và khác tenant.
- [ ] Đã kiểm tra ranh giới GET so với POST/PATCH/DELETE.
- [ ] Principal, role và token/session thực tế được xác minh trước request.
- [ ] Không tin role, ownerId, tenantId hoặc isAdmin do client tự khai.
- [ ] Đã đọc redirect, Content-Type, body, cache, CSRF, gateway/WAF khi cần.
- [ ] Đã kiểm tra **hiệu ứng thật**, không chỉ HTTP status.
- [ ] Đã review SecurityFilterChain, method security, service và repository.
- [ ] Kiểm tra trạng thái resource và quan hệ team/owner tại thời điểm action.
- [ ] Không chạy thao tác ghi trên dữ liệu thật hoặc ngoài phạm vi.
- [ ] SAST được dùng để khoanh vùng; DAST/integration test xác minh policy.
- [ ] Ghi PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN với bằng chứng và owner.
- [ ] Lưu commit, tool/rule version, cấu hình gateway, ma trận và coverage.
- [ ] Che token, cookie, PII và bảo vệ log/artifact CI.

## Tổng kết

**Ẩn nút trong giao diện chỉ là quyết định trình bày, không phải quyết định phân quyền tại API.** Để kiểm thử đúng, cần xác minh trực tiếp hành vi backend trên **những principal và đối tượng giả đã được cấp phép**, so sánh method, vai trò, tenant, owner, trạng thái và kết quả thực. Guard ở route có thể bảo vệ chức năng cấp cao, nhưng BOLA và quyền trên trường dữ liệu thường cần quyết định trong service/repository, nơi có thông tin tài nguyên. OWASP ZAP cung cấp bằng chứng HTTP ở runtime, còn Semgrep và CodeQL giúp tìm đường mã đáng review; không công cụ nào tự suy đầy đủ mọi policy nghiệp vụ. Trong CI/CD, ma trận có ca dương/âm và trạng thái blocked minh bạch giúp phát hiện **truy cập sai chức năng** lẫn **truy cập sai đối tượng**, thay vì xem một nút bị ẩn hay một job có 0 alert là bằng chứng mọi quyền đã được bảo vệ.
