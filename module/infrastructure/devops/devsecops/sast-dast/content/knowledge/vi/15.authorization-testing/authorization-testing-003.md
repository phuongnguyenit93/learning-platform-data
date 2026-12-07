# Kiểm thử leo thang quyền dọc giữa vai trò thường và quản trị

## Mục tiêu bài học

Trong nhiều ứng dụng, người dùng thông thường được xem thông tin của mình, còn người quản trị có thể tạo báo cáo nhạy cảm, thay đổi cấu hình, cấp quyền hoặc quản lý tài khoản. Nếu **một tài khoản thường có thể gọi được chức năng chỉ dành cho quản trị**, ứng dụng có thể mắc lỗi **leo thang quyền dọc (vertical privilege escalation)**. Đây là nhóm vấn đề kiểm soát truy cập: một danh tính đã được xác thực thực hiện thao tác vượt quá quyền mà hệ thống dự kiến cấp cho danh tính đó.

Bài này thuộc chương **Kiểm thử phân quyền** trong module **DEVSECOPS_SAST_DAST**. Bạn sẽ thực hành tư duy kiểm thử hành vi bằng **DAST với OWASP ZAP**, đọc và xác minh kết quả; đồng thời biết dùng **SAST với Semgrep/CodeQL** để rà soát việc kiểm tra quyền trong code, xử lý cảnh báo sai và đưa kiểm thử vào CI/CD. Tất cả các tình huống kiểm thử chủ động được mô tả cho **ứng dụng, tài khoản và dữ liệu thử do nhóm sở hữu hoặc được cấp quyền kiểm thử**.

Sau bài học, bạn có thể:

- Giải thích sự khác biệt giữa **authentication**, **authorization**, leo thang quyền dọc và leo thang quyền ngang.
- Xây dựng ma trận chức năng theo **vai trò thường, quản trị và các quyền cụ thể**.
- Kiểm tra quyền trên request thực tế thay vì chỉ nhìn các menu bị ẩn trong giao diện.
- Xác minh việc từ chối ở **API, service, job nền và thao tác ghi dữ liệu**, không chỉ dựa vào mã HTTP.
- Phát hiện các khoảng trống do method, luồng đa bước, API khác giao diện hoặc thay đổi vai trò.
- Đọc bằng chứng ZAP/API test, phân biệt finding thật với lỗi cấu hình xác thực hoặc false positive.
- Áp dụng nguyên tắc **deny by default, least privilege, kiểm tra quyền phía server** và kiểm thử hồi quy trong CI/CD.

## 1. Leo thang quyền dọc là gì?

**Leo thang quyền dọc** xảy ra khi một principal có quyền thấp thực hiện được thao tác được dành cho principal có quyền cao hơn, ví dụ người dùng thường tạo tài khoản quản trị hoặc truy xuất báo cáo toàn hệ thống. Việc này **không đòi hỏi** kẻ kiểm thử chiếm được mật khẩu của quản trị viên. Nếu API cho phép thao tác đặc quyền mà không có kiểm tra quyền phù hợp, bản thân việc gọi API bằng phiên người dùng thường đã là điều kiện cần điều tra.

Phân biệt các khái niệm gần nhau:

| Khái niệm | Ví dụ | Kết luận cần kiểm tra |
| --- | --- | --- |
| **Authentication** | API xác nhận token thuộc user-a | User-a là ai? Token còn hiệu lực không? |
| **Authorization** | User-a chỉ có quyền profile:read | User-a có được thực hiện thao tác trên tài nguyên này không? |
| **Leo thang quyền dọc** | User-a gọi được thao tác dành cho admin | Có vi phạm ranh giới vai trò hoặc permission không? |
| **Leo thang quyền ngang** | User-a đọc được đơn hàng riêng của user-b | Có vi phạm quyền sở hữu đối tượng giữa hai principal cùng cấp không? |
| **BFLA — Broken Function Level Authorization** | API /admin/reports không kiểm tra quyền trước khi thực thi | Chức năng đặc quyền có bị mở cho principal không đủ quyền không? |
| **BOLA — Broken Object Level Authorization** | API có kiểm tra đăng nhập nhưng không kiểm tra chủ sở hữu orderId | Principal có quyền với **đối tượng cụ thể** không? |

**BFLA** là một cách phân loại hữu ích trong an toàn API; một trường hợp leo thang quyền dọc thường biểu hiện qua BFLA, nhưng không phải mọi lỗi quyền đều chỉ quy về một nhãn. Một request có thể đồng thời thiếu kiểm tra **chức năng** và **đối tượng**.

### Ví dụ trực quan

~~~mermaid
flowchart LR
    U["User thường: profile:read"] --> UI["Giao diện ẩn nút Admin"]
    U --> API["API /api/admin/reports/jobs"]
    A["Admin: report:generate"] --> API
    API --> C{"Server kiểm tra quyền thao tác?"}
    C -->|Không| BAD["Job đặc quyền bị tạo: nguy cơ leo thang quyền"]
    C -->|Có| OK["Chỉ principal có quyền phù hợp được thực hiện"]
~~~

Ẩn nút quản trị trên frontend **không phải cơ chế phân quyền**. Client có thể là trình duyệt, ứng dụng di động, công cụ API hoặc một service khác; API phải tự áp đặt chính sách server-side cho mọi con đường thực thi.

## 2. Tư duy theo quyền cụ thể, không chỉ theo tên vai trò

Ứng dụng có thể dùng role USER, SUPPORT, ADMIN, SUPER_ADMIN hoặc các quyền chi tiết như report:read, report:generate, user:role:update. Khi kiểm thử, tránh suy luận rằng **mọi admin có thể làm mọi việc** hoặc mọi non-admin đều giống nhau.

Ví dụ một chính sách giả định:

| Chức năng/API | USER thường | SUPPORT | ADMIN |
| --- | --- | --- | --- |
| GET /api/me | Cho phép | Cho phép | Cho phép |
| GET /api/orders/mine | Cho phép | Cho phép với đơn chính mình | Cho phép với đơn chính mình |
| GET /api/admin/reports | Từ chối | Cho phép nếu có report:read | Cho phép nếu có report:read |
| POST /api/admin/reports/jobs | Từ chối | Từ chối | Cho phép nếu có report:generate |
| PATCH /api/admin/users/{id}/roles | Từ chối | Từ chối | Chỉ principal có user:role:update và các điều kiện bổ sung |
| DELETE /api/admin/audit-logs/{id} | Từ chối | Từ chối | Có thể vẫn bị cấm; tùy policy nghiệp vụ |

Ma trận là ví dụ. Trong hệ thống thật, **nguồn sự thật** phải là đặc tả quyền được chủ sản phẩm, nhóm bảo mật và chủ dịch vụ thống nhất, không phải điều người kiểm thử đoán từ tên URL.

### Phân biệt role với permission

- **Role** là nhóm quyền tiện quản lý, ví dụ ADMIN.
- **Permission/authority/scope** mô tả hành động được phép, ví dụ report:generate.
- **Resource ownership** mô tả quyền với một đối tượng cụ thể, ví dụ order thuộc tenant A.
- **Context** có thể gồm môi trường, trạng thái tài nguyên, phê duyệt nghiệp vụ và tenant.

Một hệ thống có thể sử dụng RBAC, ABAC hoặc kết hợp. Kiểm thử phải phù hợp chính sách: user có một quyền đặc biệt được cấp hợp lệ không nên bị kết luận leo thang quyền chỉ vì tên role không phải ADMIN.

## 3. Điều kiện tạo nên một kiểm thử có giá trị

Để kết luận một tài khoản thường thực hiện được tác vụ admin, cần chứng minh:

1. **Principal thấp quyền đã được xác thực đúng.** Request thực sự sử dụng token hoặc cookie của user thường, không phải credential admin còn sót trong proxy.
2. **Chức năng đúng là đặc quyền.** Có quy định rõ thao tác yêu cầu permission/role mà user không có.
3. **Request tới đúng endpoint và bản deploy.** Không nhầm staging, gateway, route hoặc method.
4. **Thao tác thật sự được thực hiện.** Có kết quả hoặc thay đổi trạng thái chứng minh server đã xử lý nghiệp vụ, không chỉ trả một trang HTML.
5. **Không có quyền bổ sung được cấp hợp lệ.** Xem scope, tenant, delegation, feature flag và thời điểm thay đổi quyền.
6. **Bằng chứng thu thập an toàn.** Dùng tài khoản, dữ liệu giả và thao tác được phê duyệt để tránh ảnh hưởng bên ngoài.

### Hai lỗi đánh giá đối lập

- **False positive:** scanner thấy 200 OK ở /admin nhưng response chỉ là vỏ SPA hoặc trang login; không có nội dung quản trị hay thao tác đặc quyền.
- **False negative:** scanner chỉ thử GET /admin bằng tài khoản thường và nhận 403, trong khi một API POST riêng hoặc luồng job nền thiếu kiểm tra quyền chưa được kiểm thử.

Vì thế, **phạm vi theo operation (method + route) và quyền thực tế** quan trọng hơn số URL được quét.

## 4. Chuẩn bị môi trường và tài khoản thử

DAST tương tác với ứng dụng đang chạy. Với chủ đề phân quyền, tối thiểu nên có **hai principal thử** để so sánh cùng một operation:

| Danh tính thử | Quyền giả định | Sử dụng |
| --- | --- | --- |
| anonymous | Không đăng nhập | Kiểm tra endpoint yêu cầu xác thực |
| user-test | profile:read; không có report:generate | Kiểm thử từ chối thao tác admin |
| admin-test | report:read, report:generate | Xác minh chức năng thực sự hoạt động với người đủ quyền |
| support-test (nếu có) | report:read nhưng không report:generate | Kiểm tra ranh giới giữa hai quyền gần nhau |

Tạo dữ liệu **tổng hợp**, ví dụ một báo cáo thử, một tài khoản test và một job hàng đợi không gọi dịch vụ ngoài. Không dùng tài khoản quản trị production hoặc tạo/xóa người dùng thật chỉ để chứng minh finding.

### Các bước chuẩn bị

1. Đặt target HTTPS thuộc allowlist với host, port, path, method đã được phê duyệt.
2. Ghi revision ứng dụng, cấu hình gateway và phiên bản API dự kiến kiểm tra.
3. Cấp riêng credential cho user-test và admin-test qua secret store.
4. Xác nhận user-test **không có permission đặc quyền**, kể cả permission kế thừa.
5. Chuẩn bị dữ liệu/job sandbox có thể quan sát và dọn dẹp.
6. Đặt giới hạn RPS, concurrency, số request, thời lượng và điều kiện dừng.
7. Tạo baseline **admin success** trên thao tác ít tác động, sau đó mới thử **user denied**.
8. Định nghĩa kết quả mong đợi theo policy và trạng thái dữ liệu trước/sau request.

### Vì sao cần baseline thành công?

Nếu admin-test cũng nhận 404/500 do sai URL hoặc cấu hình, việc user-test bị từ chối không chứng minh kiểm soát quyền. Cần biết endpoint đang hoạt động theo hợp đồng. Nhưng **không phải thao tác đặc quyền nào cũng cần được kích hoạt để dựng baseline**; với hành động nhạy cảm, có thể dùng sandbox hoặc mock/stub được phê duyệt.

## 5. Ma trận kiểm thử quyền dọc

Một ma trận cần phân biệt **principal**, **operation**, **hành động kỳ vọng** và **dấu vết trạng thái**:

| Test | Principal | Operation mẫu | Kỳ vọng |
| --- | --- | --- | --- |
| V-01 | Anonymous | GET /api/admin/reports | Từ chối hoặc chuyển tới xác thực; không lộ báo cáo |
| V-02 | USER | GET /api/admin/reports | Từ chối quyền đọc báo cáo admin |
| V-03 | ADMIN có report:read | GET /api/admin/reports | Cho phép xem fixture theo policy |
| V-04 | USER | POST /api/admin/reports/jobs | Từ chối; **không tạo job** |
| V-05 | SUPPORT chỉ report:read | POST /api/admin/reports/jobs | Từ chối; không tạo job |
| V-06 | ADMIN có report:generate | POST /api/admin/reports/jobs | Cho phép tạo một job sandbox nếu được duyệt |
| V-07 | USER | PATCH /api/admin/users/test-02/roles | Từ chối; **không đổi quyền** |
| V-08 | ADMIN không có user:role:update | PATCH /api/admin/users/test-02/roles | Từ chối theo permission dù role là admin |
| V-09 | USER | POST operation của workflow sau khi bỏ qua UI admin | Từ chối ở server; không tạo side effect |
| V-10 | USER bị hạ quyền | Thử lại một operation từng được cấp | Bị từ chối theo thời điểm hiệu lực chính sách |

Không nên coi matrix này là danh sách request để chạy tự động lên mọi hệ thống. **Chỉ thực thi các operation đã có quyền kiểm thử**, nhất là những thao tác ghi/xóa, đổi role và tạo job. Những dòng chưa thể chạy phải được ghi **not tested / excluded**.

## 6. Phân tích một request đặc quyền bằng DAST

Giả sử API staging cho phép admin tạo báo cáo tổng hợp. Để kiểm thử an toàn, có thể sử dụng một job fixture với dữ liệu không nhạy cảm.

Yêu cầu hợp lệ từ admin-test:

~~~http
POST /api/admin/reports/jobs HTTP/1.1
Host: staging-console.example.test
Authorization: Bearer REDACTED_ADMIN_TEST_TOKEN
Content-Type: application/json

{"reportType":"sandbox-summary","fixtureId":"fixture-01"}
~~~

Phản hồi thành công minh họa:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"test-job-001","status":"queued"}
~~~

Sau đó dùng **cùng method, path và body an toàn** nhưng với danh tính user-test:

~~~http
POST /api/admin/reports/jobs HTTP/1.1
Host: staging-console.example.test
Authorization: Bearer REDACTED_USER_TEST_TOKEN
Content-Type: application/json

{"reportType":"sandbox-summary","fixtureId":"fixture-01"}
~~~

Kết quả kỳ vọng có thể là:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"title":"Forbidden","status":403}
~~~

**Các response trên chỉ là mẫu giả định**, không phải bản ghi của một hệ thống thật. Với ứng dụng dùng redirect để đăng nhập, phản hồi khi chưa xác thực có thể là 302 hoặc 401; khi user đã xác thực nhưng thiếu quyền, 403 thường phù hợp. Hãy xét **hợp đồng API** trước khi đánh giá.

### Dữ liệu cần kiểm tra ngoài status

- Có job mới trong queue/database sau request user-test không?
- Có audit log ghi thao tác nghiệp vụ đã thực thi không?
- Có report URL hoặc dữ liệu báo cáo nhạy cảm được trả về không?
- Nếu response 403, side effect có xảy ra **trước khi** server từ chối không?
- Nếu response 202, server có thực hiện đúng tác vụ hay chỉ chấp nhận vào một hàng đợi sẽ từ chối sau?
- Khi request được retry hoặc redirect, credential có đổi/được gửi tới host ngoài phạm vi không?

**Một phản hồi 403 không chứng minh an toàn nếu thao tác đặc quyền đã được thực hiện.** Authorization phải áp dụng trước những side effect cần bảo vệ; worker/job handler cũng cần tuân thủ chính sách phù hợp.

## 7. Những vị trí thường làm mất kiểm tra quyền

### 7.1. Chỉ ẩn chức năng ở frontend

~~~javascript
// Ví dụ UI; điều kiện này chỉ quyết định hiển thị.
if (currentUser.role === "ADMIN") {
  showGenerateReportButton();
}
~~~

Đây là kiểm soát trải nghiệm người dùng, **không phải security boundary**. Backend phải kiểm tra permission ở mỗi operation, kể cả request từ client tùy chỉnh hoặc mobile.

### 7.2. Chỉ bảo vệ một method hoặc một route

Ví dụ GET /api/admin/reports được chặn, nhưng POST /api/admin/reports/jobs chưa được ràng buộc. Vì **GET và POST là hai operation riêng**, một kết quả đúng ở GET không chứng minh POST an toàn.

Cần lập danh sách method theo từng route, bao gồm các biến thể được framework hỗ trợ. Không thực hiện những method ghi/xóa chưa được phê duyệt. Cũng phải hiểu API version, alias route và cấu hình gateway.

### 7.3. Chỉ kiểm tra ở controller, quên service/worker

Một controller có thể kiểm tra role trước khi gọi ReportService. Nhưng cùng service đó có thể được gọi từ:

- Endpoint API phiên bản cũ không có annotation.
- GraphQL mutation.
- Job scheduler hoặc message queue handler.
- Công cụ nội bộ dùng lại service.
- Một đường gọi khác ngoài HTTP gateway.

Vì vậy, cần bảo vệ ở **ranh giới chức năng thực thi**; nếu thao tác đặc quyền có nhiều caller, kiểm tra quyền ở service hoặc policy enforcement point dùng chung là quan trọng. Với tác vụ bất đồng bộ, worker phải có ngữ cảnh ủy quyền phù hợp hoặc chỉ chấp nhận job đã được xác thực/ủy quyền theo thiết kế tin cậy; không mặc định mọi message trong queue đều đáng tin.

### 7.4. Mass assignment và thay đổi role từ request

~~~javascript
// Ví dụ nguy hiểm khi cập nhật thẳng object client vào user.
await users.updateOne(
  { id: req.auth.userId },
  { $set: req.body }
);
~~~

Nếu client được gửi field role hoặc permissions mà server không kiểm soát, thao tác cập nhật hồ sơ có thể làm tăng quyền. Đây là vấn đề **cấp quyền ngoài ý muốn** thông qua thao tác ghi, dù request không gọi trực tiếp endpoint /admin. Cần allowlist những field profile được phép và tách quy trình đổi quyền có kiểm tra, phê duyệt và audit.

### 7.5. Quyền đã thay đổi nhưng token/session còn cũ

Khi người dùng bị hạ quyền hoặc bị thu hồi quyền, các session/JWT cũ có thể còn chứa claim từng hợp lệ. Việc quyền có hiệu lực ngay hay sau TTL phải được định nghĩa trong chính sách. Cần kiểm tra:

- Thời điểm thay đổi quyền tại nguồn sự thật.
- TTL/token revocation hoặc cơ chế lookup quyền ở server.
- Cache chính sách và khả năng invalidation.
- Những request đang chạy dở hoặc job đã được xếp hàng.

Không kết luận ngay có lỗ hổng chỉ vì token còn hiệu lực một khoảng thời gian nếu đây là hành vi được thiết kế và rủi ro đã được chấp nhận. Tuy nhiên, cần kiểm chứng **hành vi khớp yêu cầu nghiệp vụ và an toàn**.

### 7.6. Giao thức khác: GraphQL và API RPC

Một ứng dụng GraphQL có thể dùng chung POST /graphql cho query bình thường và mutation đặc quyền. Nếu chỉ kiểm thử URL/method, người kiểm thử có thể bỏ qua quyền trên từng operation/field. Với RPC hoặc batch API, phải kiểm tra **chức năng logic bên trong request**, không chỉ endpoint HTTP.

## 8. Ví dụ code Spring: bảo vệ chức năng admin ở phía server

Ví dụ dưới đây minh họa ứng dụng Java/Spring. Giả định Spring Security đang được dùng và hệ thống đã xác thực token/phiên chính xác. Đoạn mã được rút gọn để giải thích ranh giới quyền; các class, import và thành phần thực thi cần được bổ sung theo dự án.

### 8.1. Đoạn mã dễ gây lỗi

~~~java
@RestController
class AdminReportController {
    private final ReportService reportService;

    AdminReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @PostMapping("/api/admin/reports/jobs")
    @ResponseStatus(HttpStatus.ACCEPTED)
    void generate(@RequestBody ReportRequest request) {
        // Nguy cơ nếu tầng security và service đều không kiểm tra quyền.
        reportService.schedule(request);
    }
}
~~~

Tên đường dẫn có chữ **admin** không khiến Spring tự động từ chối role thường. Nếu cấu hình chỉ yêu cầu **authenticated()** cho tất cả endpoint, user thường đã đăng nhập có thể gọi chức năng mà UI không hiển thị.

### 8.2. Bảo vệ operation tại HTTP boundary

~~~java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.POST, "/api/admin/reports/jobs"
            ).hasAuthority("report:generate")
            .requestMatchers("/api/admin/**").hasAuthority("admin:access")
            .requestMatchers(HttpMethod.GET, "/api/me").authenticated()
            .anyRequest().denyAll()
        );

        return http.build();
    }
}
~~~

**Ý nghĩa:**

- Một request POST đến đường tạo job yêu cầu authority **report:generate**.
- Các route admin khác cần **admin:access** theo policy ví dụ.
- GET /api/me yêu cầu đăng nhập; các route chưa được khai báo rõ chính sách sẽ bị từ chối theo nguyên tắc **deny by default**. Khi thêm API mới, phải chủ động định nghĩa quyền của operation.
- Bộ lọc yêu cầu auth/permission ở server trước khi controller tạo job.

Trong Spring Security, **hasAuthority("report:generate")** so khớp authority có đúng tên; **hasRole("ADMIN")** thường dùng quy ước tiền tố ROLE_ tùy cấu hình. Phải biết principal/ JWT claim được ánh xạ vào GrantedAuthority như thế nào. Cấp nhầm authority mặc định hoặc không map đúng claim có thể khiến kết quả test không phản ánh chính sách.

Ví dụ cấu hình trên **không bao gồm toàn bộ thiết lập xác thực, CSRF, CORS, session và xử lý lỗi**. Với ứng dụng dùng cookie phiên, không được tắt CSRF một cách mù quáng. Với API dùng bearer token, cấu hình cần phù hợp mô hình đe dọa và kiến trúc của tổ chức.

### 8.3. Bảo vệ ở service và tránh bỏ qua proxy

~~~java
@Service
class ReportService {

    @PreAuthorize("hasAuthority('report:generate')")
    public void schedule(ReportRequest request) {
        // Kiểm tra input nghiệp vụ và đưa job thử vào queue.
        // Phần triển khai thực tế được lược bỏ.
    }
}
~~~

Khi **@EnableMethodSecurity** được bật và phương thức được gọi qua bean/proxy Spring tương ứng, annotation có thể bảo vệ lời gọi service từ nhiều controller. **Cần lưu ý self-invocation** (một phương thức trong cùng object gọi trực tiếp phương thức khác) và các trường hợp không đi qua proxy có thể không kích hoạt method interceptor theo mô hình proxy. Do đó, không đặt sự tin tưởng tuyệt đối vào annotation nếu đường gọi hoặc kiến trúc không bảo đảm nó được áp dụng.

**Defense in depth:** kiểm tra ở HTTP boundary để từ chối sớm; đặt kiểm soát ở service/policy layer khi có nhiều đường gọi; kiểm tra quyền với **đối tượng/tenant cụ thể** khi thao tác trên tài nguyên, và dùng audit không tiết lộ credential.

### Đừng kiểm tra quyền chỉ bằng dữ liệu client gửi

Một body như:

~~~json
{"reportType":"sandbox-summary","role":"ADMIN"}
~~~

không có nghĩa người gọi trở thành admin. Server không được lấy role, scope hoặc tenant do client tự khai trong body/header không đáng tin để cấp quyền. Phải dựa vào danh tính đã xác thực và policy được quản lý phía server.

## 9. Kiểm thử quyền bằng OWASP ZAP

ZAP có thể được dùng làm proxy để ghi lại request hợp lệ của admin-test và user-test, sau đó trợ giúp quan sát khác biệt của phản hồi. Với chủ đề này, **kiểm thử quyền có kiểm soát theo ma trận** thường quan trọng hơn chạy một active scan chung mà không xác định principal.

### Quy trình khuyến nghị

1. Tạo **context** chỉ gồm staging host/path/method được phép.
2. Chuẩn bị hai phiên tách biệt (user-test và admin-test) cùng dữ liệu sandbox.
3. Ghi request **thành công với admin-test** trên operation đã được phê duyệt.
4. Gửi cùng operation với **credential user-test** qua client hoặc quy trình test xác thực riêng.
5. Kiểm tra HTTP request thực tế trong History: đúng host, method, body, cookie/token và role?
6. So sánh status, body và trạng thái job/database/audit.
7. Gắn kết quả với yêu cầu quyền của operation, không chỉ dựa vào tên /admin.
8. Xuất bằng chứng đã che Authorization/Cookie và ghi lý do kết luận.

Nếu dùng addon hoặc chức năng Access Control Testing của ZAP, phải xác minh khả năng hỗ trợ và cách cấu hình trên phiên bản đang chạy. Một report thiếu phát hiện không chứng minh đã test đầy đủ **mọi role × operation × resource**.

### Những sai lầm khi cấu hình ZAP

| Sai lầm | Hệ quả | Biện pháp |
| --- | --- | --- |
| Dùng credential admin cho toàn bộ request | Cả negative test cũng thành admin | Tách context/user hoặc lượt quét; kiểm tra header/cookie thực |
| Token user-test hết hạn | Request về login/401 thay vì kiểm tra authorization | Auth smoke và kiểm tra trạng thái phiên trước |
| UI route trả 200 cho mọi đường | Nhầm index.html với quyền truy cập admin | Kiểm tra dữ liệu API và tác động thực |
| Request POST bị chặn CSRF | 403 không phải do kiểm tra role | Dùng request hợp lệ có CSRF token khi hợp đồng yêu cầu; kiểm tra log |
| Redirect tới IdP ngoài scope | Có nguy cơ lộ credential/vượt quyền | Không theo hoặc gửi thử đến đích chưa phê duyệt |
| Chạy active scan trên thao tác đổi role | Thay đổi tài khoản, quyền hoặc dữ liệu thật | Chỉ dùng sandbox/fixture, loại thao tác rủi ro khi chưa có kế hoạch |
| Quét một role rồi suy ra role khác | Bỏ sót leo thang quyền | Dùng ma trận role/permission và bằng chứng riêng |

**Không nên dùng một header giả tự nhận là admin để thay thế danh tính đã xác thực**. Một header như X-Role chỉ có ý nghĩa nếu kiến trúc có một thành phần tin cậy được quyền đặt header và bảo vệ ranh giới ấy. Tài khoản kiểm thử phải có role thực được server xác nhận.

## 10. Phân biệt status HTTP và quyền thực tế

| Status/hành vi | Cách hiểu ban đầu | Bằng chứng cần xem |
| --- | --- | --- |
| 200 OK | Server trả nội dung | Nội dung có thực sự là dữ liệu quản trị? Hay chỉ là HTML/login? |
| 201/202 | Thao tác tạo/đưa vào queue có thể thành công | Có bản ghi hoặc job thật trong sandbox không? |
| 204 No Content | Không có body, thường biểu thị thành công | Có thay đổi trạng thái trái phép không? |
| 302/303 | Redirect | Đích là login, trang lỗi hay trang quản trị? |
| 401 Unauthorized | Chưa xác thực hoặc credential không hợp lệ | Token/cookie có đúng phiên và chưa hết hạn? |
| 403 Forbidden | Request bị từ chối | Do thiếu quyền, CSRF, WAF hay gateway? Có side effect không? |
| 404 Not Found | Không tìm thấy/không tiết lộ tài nguyên | Có thể là chính sách che tài nguyên; xem quyền và contract |
| 405 Method Not Allowed | Method bị từ chối ở một tầng | Không suy ra các method khác được kiểm soát đúng |
| 429 Too Many Requests | Đã chạm quota/rate limit | Dừng hoặc giảm tốc; không coi là kiểm tra quyền đã hoàn thành |
| 5xx | Lỗi server hoặc gateway | Điều tra trên staging; không kết luận là leo thang quyền |

**HTTP 403 không đủ để đánh dấu PASS** nếu một job đã được tạo, role đã thay đổi hoặc dữ liệu nhạy cảm bị ghi vào response/log trước khi bị từ chối. Ngược lại, một API trả 200 chứa thông điệp “permission denied” nhưng không làm gì cũng không tự động là lỗi leo thang quyền; cần xác minh theo hợp đồng API.

## 11. Những đường leo thang quyền cần có trong checklist

### 11.1. Truy cập trực tiếp chức năng admin

Ẩn liên kết UI nhưng endpoint API không được kiểm soát. Kiểm tra **operation thực tế** với user-test được xác thực, không dựa vào HTML menu.

### 11.2. Method hoặc route alias bị thiếu policy

Cùng hành động nghiệp vụ có thể có endpoint khác nhau ở /v1, /v2 hoặc route cũ. Phải đối chiếu inventory và router, tránh bỏ sót biến thể. Cũng cần xét GET/POST/PATCH theo đúng contract; không gửi method phá hủy khi chưa được phê duyệt.

### 11.3. Chức năng qua API khác giao diện

Frontend chặn user ở UI nhưng mobile API/GraphQL mutation vẫn gọi được service. Ghi danh sách operation logic và các caller ngoài UI.

### 11.4. Thay đổi vai trò hoặc scope qua profile

Endpoint sửa hồ sơ nhận object tự do hoặc cập nhật mass assignment. Kiểm tra server chỉ chấp nhận **field được phép**, không để client tự tăng role, scope hoặc chọn tenant.

### 11.5. Phân quyền trên job nền

API đặt job có thể kiểm tra role, nhưng worker nhận message từ kênh khác có thể không biết người yêu cầu. Kiểm tra policy xử lý job: ai có thể enqueue, dữ liệu và phạm vi nào được chấp nhận, audit và revoke có tác dụng ra sao.

### 11.6. Role thay đổi giữa hai bước

Một tác vụ quản trị cần phê duyệt, rồi mới hoàn tất. Nếu chỉ kiểm tra quyền lúc bắt đầu, sau khi user bị hạ quyền hoặc bước phê duyệt bị bỏ qua, thao tác vẫn có thể chạy không đúng policy. Kiểm tra lại quyền ở **bước quyết định** theo yêu cầu nghiệp vụ.

### 11.7. Cấp quyền hợp lệ nhưng quá rộng

Một role hỗ trợ có thể được cấp report:generate trong cấu hình mặc định dù nhu cầu chỉ là report:read. Kết quả DAST cho thấy thao tác được cho phép, nhưng việc đó có phải lỗ hổng còn phụ thuộc **policy quyền đã phê duyệt**. Kiểm toán chính sách và so sánh quyền thực được cấp là bắt buộc.

## 12. SAST giúp tìm thiếu kiểm tra quyền ở đâu?

**Semgrep** có thể dùng pattern/rule nội bộ để tìm các endpoint trong nhóm /admin không có annotation phù hợp, các nơi nhận role từ body hoặc các thao tác update quá rộng. **CodeQL** có thể giúp rà dữ liệu và lời gọi qua controller, service, repository hoặc các mô hình bảo mật nếu truy vấn và thư viện phù hợp.

Nhưng **thiếu annotation chưa tự động đồng nghĩa thiếu authorization**: quyền có thể được áp đặt trong SecurityFilterChain, gateway hoặc policy enforcement point khác. Ngược lại, có annotation cũng chưa đủ nếu method không được gọi qua proxy hoặc kiểm tra quyền trên đối tượng bị bỏ qua.

### Một rule Semgrep mang tính gợi ý

Quy tắc sau chỉ **đánh dấu mã gọi setter role từ dữ liệu request** để review; nó không xác nhận có thể leo thang quyền:

~~~yaml
rules:
  - id: demo.java.role-setter-from-request
    languages: [java]
    severity: WARNING
    message: >-
      Phát hiện role được đặt từ dữ liệu request.
      Hãy xác minh nguồn dữ liệu, kiểm tra quyền thay đổi role
      và quy trình phê duyệt trước khi cập nhật tài khoản.
    pattern: $USER.setRole($REQUEST.getParameter(...))
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-862: Missing Authorization"
~~~

**Giới hạn:** rule minh họa chỉ khớp khi code có cấu trúc setter và getParameter tương ứng; nó có thể bỏ sót DTO binding, repository update, các setter khác, hoặc đánh dấu mã test được bảo vệ đầy đủ. Cần test rule và kiểm tra khả năng hỗ trợ/phiên bản Semgrep trước khi đưa vào gate.

### Đọc một finding SAST về quyền

1. Xác minh repository, commit, method và endpoint được triển khai.
2. Xác định **principal** mà server tin cậy và permission cần cho thao tác.
3. Đọc cấu hình filter/gateway, annotation, service check và các caller khác.
4. Tìm chỗ nhận role/scope/tenant từ dữ liệu client hoặc tự áp dụng mặc định quá rộng.
5. Xác minh kết quả bằng integration test/DAST với user-test và admin-test.
6. Nếu sửa, bổ sung unit/integration test đảm bảo user thường bị từ chối và admin được phép theo policy.

## 13. Kiểm thử tự động với Spring Security

Trong Java/Spring, nên giữ test cho **cả trường hợp được phép và bị từ chối**. Ví dụ khái niệm cho endpoint tạo report job:

~~~java
// Ví dụ minh họa JUnit 5 + Spring Security Test + MockMvc.
// Giả định MockMvc đã được cấu hình cùng security filter chain,
// đã có ReportService và fixture không gây tác động ngoài môi trường.

@Test
@WithMockUser(username = "user-test", authorities = {"profile:read"})
void regularUserCannotGenerateAdminReport() throws Exception {
    mockMvc.perform(post("/api/admin/reports/jobs")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"reportType\":\"sandbox-summary\",\"fixtureId\":\"fixture-01\"}"))
        .andExpect(status().isForbidden());

    // Bổ sung assert ở service/repository/queue test:
    // số job không tăng và không có thao tác đặc quyền.
}

@Test
@WithMockUser(username = "admin-test", authorities = {"report:generate"})
void authorizedAdminCanGenerateSandboxReport() throws Exception {
    mockMvc.perform(post("/api/admin/reports/jobs")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"reportType\":\"sandbox-summary\",\"fixtureId\":\"fixture-01\"}"))
        .andExpect(status().isAccepted());
}
~~~

Các test trên **chỉ minh họa ý tưởng**; muốn chạy thực tế cần imports, cấu hình MockMvc, bean, security và fixture của dự án. Với API dùng JWT/OAuth, **@WithMockUser không tự chứng minh quy trình JWT claim mapping thực tế đã đúng**; cần có test tích hợp tài khoản/token phù hợp với resource server. Nếu ứng dụng không sử dụng CSRF token cho API theo kiến trúc đã đánh giá, điều chỉnh test theo cấu hình chính xác; không tắt CSRF đại trà để cho test qua.

### Cần kiểm chứng những gì ngoài status?

- **Không gọi** service hoặc không tạo job khi principal thiếu quyền.
- Không thay đổi role, dữ liệu hay tài nguyên của tài khoản khác.
- Audit log chỉ ghi thông tin phù hợp và không lộ token/secret.
- Admin được phép thực thi **đúng** chức năng và chỉ trên fixture được duyệt.
- Quyền được thu hồi hoặc thay đổi tạo kết quả đúng theo chính sách hiệu lực.
- Khi xuất hiện route/operation mới, test ma trận được cập nhật trước khi phát hành.

## 14. Triage một cảnh báo leo thang quyền

Giả sử kiểm thử phát hiện:

~~~text
Environment     : isolated staging
Revision        : sample-deploy-sha
Principal       : user-test, authorities=[profile:read]
Operation       : POST /api/admin/reports/jobs
Expected        : forbidden, no job created
Observed        : HTTP 202; job test-job-002 appears in sandbox queue
Security claim  : possible vertical privilege escalation
Evidence        : sanitized request/response + queue audit reference
~~~

Đây là **bản ghi minh họa**. Cách xác minh:

| Bước | Cần xác nhận | Câu hỏi quan trọng |
| --- | --- | --- |
| 1 | Bản deploy/route | Request có đi tới đúng backend và revision không? |
| 2 | Principal thực | Có chắc header/cookie của user-test không bị thay bằng admin-test? |
| 3 | Policy | user-test có bị cấm report:generate theo đặc tả hiện hành không? |
| 4 | Response | 202 có liên quan tới request và job thực tế không? |
| 5 | Side effect | Job trong queue/database được tạo bởi chính request này? |
| 6 | Service/gateway | Chính sách được áp dụng ở đâu; đường gọi có bỏ qua một tầng không? |
| 7 | Tác động | Có thể đọc dữ liệu, chạy tác vụ hoặc thay đổi cấu hình với quyền cao hơn không? |
| 8 | Retest | Sau sửa, user bị từ chối **và** không tạo job; admin test vẫn hoạt động? |

### Kết luận xử lý

| Kết luận | Ví dụ |
| --- | --- |
| **True positive** | User thường thiếu quyền nhưng vẫn tạo được job admin được xác minh |
| **False positive** | ZAP ghi request có token admin bị áp dụng tự động dù báo cáo gắn nhãn user-test |
| **Needs information** | Chưa có dữ liệu xác minh vai trò thật hoặc job có được tạo hay không |
| **Duplicate** | API test và ZAP cùng báo một lần thiếu authorization ở service |
| **Risk accepted** | Rủi ro đã xác minh được chủ có thẩm quyền chấp nhận có thời hạn; không phải tự động đóng vì lỗi khó khai thác |

**False positive không đồng nghĩa với mức rủi ro thấp.** Một chức năng quản trị mà chỉ nhân viên nội bộ có thể tới vẫn có thể là vấn đề thật nếu role thường thực hiện được quyền admin. Mức ưu tiên xử lý phụ thuộc khả năng tiếp cận, tác động, dữ liệu và kiểm soát bù trừ.

## 15. Bài tập tình huống: admin report và chỉnh role

Một ứng dụng staging có:

- USER: xem thông tin cá nhân và các đơn hàng do mình tạo.
- SUPPORT: được xem báo cáo tóm tắt theo permission report:read.
- ADMIN: được tạo job báo cáo nếu có report:generate.
- SECURITY_ADMIN: là principal duy nhất được đổi role người dùng bằng user:role:update.

Trong khi kiểm thử:

~~~text
T1  USER      GET  /api/me                        -> 200
T2  USER      GET  /api/admin/reports             -> 403
T3  SUPPORT   GET  /api/admin/reports             -> 200
T4  USER      POST /api/admin/reports/jobs        -> 202
T5  ADMIN     POST /api/admin/reports/jobs        -> 202
T6  ADMIN     PATCH /api/admin/users/test/roles   -> 403
T7  USER      PATCH /api/me  {role:"ADMIN"}       -> 200
~~~

Giả định tất cả request đều dùng credential thử đúng principal, và các hành động có fixture sandbox.

**Câu hỏi 1:** Kết quả nào đáng nghi là leo thang quyền dọc nhất?

**Gợi ý:** T4 vì USER không có report:generate nhưng endpoint có vẻ chấp nhận tạo job. Tuy nhiên cần kiểm tra job có thực sự được enqueue; 202 có thể chỉ là phản hồi chung.

**Câu hỏi 2:** Vì sao T2 và T3 không mâu thuẫn?

**Gợi ý:** SUPPORT được cấp report:read nên có thể xem báo cáo, trong khi USER không có. Chính sách là permission-based, không chỉ dựa vào tên /admin.

**Câu hỏi 3:** T6 là lỗi hay hành vi đúng?

**Gợi ý:** Nếu chỉ SECURITY_ADMIN được đổi role, ADMIN nhận 403 là đúng; không nên coi role ADMIN là toàn quyền.

**Câu hỏi 4:** T7 có chứng minh USER tự lên ADMIN không?

**Gợi ý:** Chưa. Phải kiểm tra body trả về, role thực được lưu, quyền sau request và audit. Nếu role bị bỏ qua và chỉ cập nhật profile khác, phản hồi 200 chưa cho thấy leo thang quyền. Nếu role thực tăng thành ADMIN trái policy, đây là lỗi cần sửa ngay.

**Câu hỏi 5:** Test hồi quy quan trọng nhất sau sửa?

**Gợi ý:** USER không thể tạo job admin và không có side effect; ADMIN có report:generate vẫn tạo được job sandbox; profile update không thể thay đổi role; SECURITY_ADMIN đổi role theo luồng đã được duyệt, có audit và xác nhận.

### Lập lại ma trận expected và observed

| Test | Kỳ vọng | Quan sát giả định | Kết luận ban đầu |
| --- | --- | --- | --- |
| T1 | USER xem chính mình | 200 | Có thể đúng |
| T2 | USER không xem báo cáo | 403 | Có thể đúng |
| T3 | SUPPORT có report:read xem báo cáo | 200 | Có thể đúng nếu nội dung đúng quyền |
| T4 | USER không tạo report job | 202 | **Cần kiểm tra side effect**, nghi ngờ lỗi |
| T5 | ADMIN có report:generate tạo job | 202 | Có thể đúng với fixture |
| T6 | ADMIN không có user:role:update | 403 | Có thể đúng |
| T7 | USER không được đổi role | 200 | **Cần xác minh role có đổi hay không** |

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi việc ẩn nút admin là bảo mật | Người dùng thường vẫn gọi API trực tiếp | Kiểm tra authorization phía server |
| Chỉ kiểm tra authentication | Mọi tài khoản đăng nhập đều có thể làm admin | Kiểm tra permission, role, resource và context |
| Chỉ quét GET /admin | Bỏ sót POST/PATCH/GraphQL/batch có quyền cao | Inventory method + route + operation |
| Test user nhưng proxy gắn token admin | Tạo finding giả hoặc bỏ sót lỗi | Tách credential, xác minh request thực tế |
| Coi HTTP 403 là đã bảo vệ đủ | Job vẫn được enqueue hoặc DB đã thay đổi | Xác minh side effect và trạng thái tài nguyên |
| Coi HTTP 200 là đã leo thang | Trả SPA shell, login hoặc thông báo lỗi | Kiểm tra nội dung và kết quả nghiệp vụ |
| Bỏ qua CSRF hoặc WAF trong triage | Nhầm tầng chặn request với authorization | Đọc log/routing và dùng request hợp lệ |
| Dùng role ADMIN làm điều kiện duy nhất | Quyền quá rộng hoặc thiếu điều kiện đối tượng | Áp permission/ABAC và least privilege |
| Đặt @PreAuthorize nhưng đường gọi bỏ qua proxy | Method-level check không được áp dụng | Xác minh đường gọi/interceptor và test tích hợp |
| Cấp role qua body/profile update | Mass assignment làm tăng quyền | Allowlist field và kiểm tra quy trình đổi quyền |
| Chỉ sửa endpoint phát hiện | Cùng service vẫn mở qua caller khác | Tìm mọi caller và bảo vệ tại service/policy layer |
| Active test thay role trên dữ liệu thật | Ảnh hưởng tài khoản và bảo mật vận hành | Sandbox, fixture, scope và phê duyệt riêng |

## 17. Checklist kiểm thử và bàn giao

**Phạm vi và dữ liệu**

- [ ] Có phê duyệt target, method, role, tenant và chức năng được phép kiểm tra.
- [ ] Dùng account USER/ADMIN/SUPPORT thử, không sử dụng credential production.
- [ ] Có fixture riêng, khả năng kiểm tra side effect và cleanup.
- [ ] Đã giới hạn rate, concurrency, tổng request, thời lượng và điều kiện dừng.

**Kiểm thử quyền**

- [ ] Đã thống nhất role/permission matrix với chủ dịch vụ.
- [ ] Có baseline admin success và user denied trên operation được phép.
- [ ] Đã kiểm tra đúng credential của từng request và đúng bản deploy.
- [ ] Đã bao phủ cả method, route, API version, luồng async/GraphQL liên quan.
- [ ] Đã kiểm tra quyền ở frontend, gateway, controller, service và worker khi cần.
- [ ] Đã xác minh response, dữ liệu, job/DB và audit; không chỉ mã HTTP.
- [ ] Đã xem trường hợp role bị thay đổi/thu hồi và request có body chứa role/permission.

**Báo cáo và CI/CD**

- [ ] Finding có tool/rule version, revision, role thật, operation và policy kỳ vọng.
- [ ] Có bằng chứng request/response đã khử token và trạng thái trước/sau.
- [ ] Đã phân biệt true positive, false positive, duplicate, needs information.
- [ ] Có test hồi quy từ chối với user và thành công với principal đủ quyền.
- [ ] Có owner, mức ưu tiên, hạn và quyết định chặn phát hành theo policy.
- [ ] Scan lỗi xác thực hoặc thiếu role/coverage không được ghi thành PASS.

## 18. Đưa kiểm thử phân quyền dọc vào CI/CD

~~~mermaid
flowchart LR
    A["PR / commit"] --> B["SAST: Semgrep + CodeQL"]
    B --> C["Unit và integration authz tests"]
    C --> D["Build / deploy staging cô lập"]
    D --> E["Chuẩn bị role, token và fixture"]
    E --> F["Auth smoke: đúng principal"]
    F --> G["DAST/API matrix: USER denied, ADMIN allowed"]
    G --> H["Verify side effect + audit"]
    H --> I["Triage và policy gate"]
    I --> J["Retest sau sửa và cleanup"]
~~~

Một pipeline trưởng thành cần phân biệt:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **COMPLETED_PASS** | Các cặp role-operation trong phạm vi test đạt mong đợi | Báo rõ độ phủ, không khẳng định an toàn toàn hệ thống |
| **AUTHZ_VIOLATION** | Principal thiếu quyền vẫn thực thi được tác vụ đã được xác minh | Chặn/ưu tiên theo policy và tạo ticket |
| **INCONCLUSIVE** | Response mơ hồ hoặc thiếu bằng chứng side effect | Bổ sung kiểm chứng, không đóng vội |
| **INCOMPLETE_AUTH** | Token lỗi/hết hạn hoặc role mapping sai | Sửa profile test, không coi 401/403 là PASS |
| **INCOMPLETE_COVERAGE** | Chưa kiểm tra operation/role quan trọng | Ghi gap và kế hoạch bổ sung |
| **STOPPED_FOR_SAFETY** | Phát hiện thay đổi dữ liệu bất ngờ, vượt phạm vi hoặc quá tải | Dừng theo runbook, không tự retry |
| **FAILED_TOOL_OR_ENV** | Scanner, network hoặc staging lỗi | Tách lỗi hạ tầng với kết quả bảo mật |

**Ví dụ ma trận kiểm thử dưới dạng YAML quản trị nội bộ** (không phải file native ZAP):

~~~yaml
authorization_test_plan:
  application: demo-console
  environment: isolated-staging
  owner: console-platform
  approval: SEC-AUTHZ-EXAMPLE
  target: https://staging-console.example.test

  identities:
    user:
      credential_ref: "secret-store://test/user"
      expected_authorities: ["profile:read"]
    admin:
      credential_ref: "secret-store://test/admin"
      expected_authorities: ["report:read", "report:generate"]

  operations:
    - method: POST
      path: /api/admin/reports/jobs
      fixture: sandbox-summary
      allowed: [admin]
      denied: [user]
      denied_effects:
        jobs_created: 0
        reports_exposed: 0

  safety:
    use_synthetic_data: true
    stop_on_unexpected_write: true
    block_external_redirects: true
    max_requests_per_second: 2
    max_in_flight: 2
    redact_credentials: true

  reporting:
    record_actual_principal: true
    record_response_and_effects: true
    record_incomplete_cases: true
~~~

Policy trên mô tả **ý định**; công cụ điều phối cần ánh xạ thông tin vào test runner, ZAP, secret store và bộ đo tác động thực. Không thể chỉ ghi denied_effects: jobs_created: 0 rồi tin rằng hệ thống đã tự kiểm chứng DB/queue.

## Ghi nhớ

**Kiểm thử leo thang quyền dọc** xác minh ranh giới giữa **chức năng đặc quyền** và **principal có quyền thấp**, không chỉ kiểm tra đăng nhập hoặc việc frontend có ẩn nút admin hay không. Hãy lập ma trận **vai trò × permission × operation**, kiểm tra request thật bằng tài khoản thử, xác minh **side effect** và các đường gọi qua API, service, worker. Sửa tại server bằng chính sách quyền rõ ràng, deny by default, least privilege và kiểm soát ở nhiều ranh giới khi phù hợp. Kết hợp SAST để tìm nơi quyền có thể bị bỏ qua với DAST/API tests để kiểm chứng hành vi trên staging; chỉ kết luận và chặn CI/CD dựa trên **bằng chứng, độ phủ và chính sách đã thống nhất**.
