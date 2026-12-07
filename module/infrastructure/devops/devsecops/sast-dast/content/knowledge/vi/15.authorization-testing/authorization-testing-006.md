# Kiểm thử phân quyền cấp chức năng và theo phương thức HTTP

Một người dùng có thể được phép **xem đơn hàng** nhưng không được **xóa đơn hàng**; nhân viên hỗ trợ có thể **xem báo cáo** nhưng không được **xuất dữ liệu hàng loạt**; quản trị viên tenant A có thể quản lý tài nguyên của tenant A nhưng không mặc nhiên có quyền của quản trị viên hệ thống. Những quy tắc này phải được thực thi **phía server** cho từng chức năng và thao tác, không dựa vào việc giao diện có ẩn một nút bấm hay không.

Trong chương **Kiểm thử phân quyền** của module **DEVSECOPS_SAST_DAST**, bài học này tập trung vào **Broken Function Level Authorization (BFLA)**: ứng dụng cho phép một principal thực thi chức năng mà chính sách không cấp quyền, đặc biệt khi **HTTP method, route, handler hoặc service method** không được bảo vệ nhất quán. Ta sẽ thiết kế ma trận kiểm thử, áp dụng với REST API/Spring Security, sử dụng **ZAP** để quan sát và kiểm thử có kiểm soát, và liên hệ **Semgrep/CodeQL** để kiểm tra đường mã cần review.

Lớp kiến thức này bổ sung cho BOLA/IDOR: **BFLA trả lời “ai được thực hiện chức năng này?”; BOLA trả lời “ai được thao tác trên đối tượng cụ thể này?”**. Một request có thể vượt cả hai ranh giới; việc chặn một ranh giới không tự giải quyết ranh giới còn lại.

> **Mục tiêu an toàn:** Chỉ sử dụng hệ thống/local lab/staging có quyền kiểm thử, tài khoản và dữ liệu giả, phạm vi HTTP method được phê duyệt. Không dùng tài khoản thật hoặc cố thử thao tác xóa, thanh toán, xuất dữ liệu nhạy cảm trên môi trường chưa được cô lập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt authentication, **function-level authorization**, **object-level authorization** và authorization theo vai trò/phạm vi/thuộc tính.
2. Xây ma trận **route × HTTP method × principal × điều kiện nghiệp vụ**, nêu rõ thao tác nào được phép, thao tác nào phải bị từ chối.
3. Phát hiện sai sót do chỉ bảo vệ GET, chỉ ẩn nút trên UI, matcher Spring Security quá rộng, nhầm authority và thiếu kiểm tra tại service.
4. Phân tích riêng **GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS** cùng rủi ro method override, proxy rewrite và đường dẫn tương đương.
5. Thiết kế test có **positive control** và **negative control** để phân biệt 401/403/404/405/302, CSRF và lỗi dữ liệu test.
6. Dùng **MockMvc, API tests và ZAP** để kiểm hành vi thực, không gây side effect ngoài phạm vi.
7. Sử dụng kết quả **Semgrep/CodeQL** như tín hiệu cần đối chiếu với route, method, principal và policy.
8. Ghi bằng chứng triage, khắc phục đúng ranh giới và đưa regression tests vào CI/CD.

## 1. BFLA là gì và nằm ở đâu trong hành trình request?

**BFLA** là một nhóm lỗi kiểm soát quyền, thường được thảo luận trong rủi ro **OWASP API5:2023 Broken Function Level Authorization**. Trọng tâm là người gọi vượt quyền để thực hiện **một chức năng**: gọi endpoint quản trị, kích hoạt thao tác xóa, sửa trạng thái hoặc truy cập một operation đáng lẽ dành cho role khác.

Ví dụ:
- Một tài khoản buyer thông thường có thể gọi `POST /api/admin/users` mặc dù UI không hiện trang quản trị.
- Endpoint `GET /api/orders/{id}` có kiểm quyền đọc nhưng `DELETE /api/orders/{id}` thiếu kiểm quyền xóa.
- API `POST /api/reports/export` chỉ dùng `authenticated()`, trong khi export phải yêu cầu authority riêng.
- Controller bảo vệ một route, nhưng job, message handler hoặc service khác có thể gọi chức năng mà không đi qua chính sách phù hợp.
- Gateway chặn một method nhưng backend vẫn cho gọi method tương đương qua route khác.

### 1.1. Luồng request và các vị trí kiểm soát

```mermaid
flowchart TD
    U["Client: principal, URL, HTTP method"] --> G["Gateway / reverse proxy"]
    G --> S["Security filter chain"]
    S --> R{"Có quyền gọi operation?"}
    R -- "Không" --> D["Từ chối theo policy"]
    R -- "Có" --> C["Controller / route handler"]
    C --> M["Service method"]
    M --> B{"Có quyền thao tác nghiệp vụ?"}
    B -- "Không" --> D
    B -- "Có" --> O{"Được phép với object/tenant/state?"}
    O -- "Không" --> D
    O -- "Có" --> DB["Repository / side effect"]
    DB --> OUT["Response DTO / event"]
```

Một bộ policy vững chắc có thể đặt kiểm soát tại các tầng khác nhau, nhưng **mọi đường gọi tới cùng chức năng** phải được bao phủ. Không nhất thiết lặp từng check ở mọi lớp; quan trọng là có **chỗ thực thi chính sách đáng tin cậy**, được gọi trước side effect.

### 1.2. BFLA không đồng nghĩa “endpoint không cần đăng nhập”

| Khái niệm | Câu hỏi cần kiểm | Ví dụ |
| --- | --- | --- |
| **Authentication** | Đây là người/ứng dụng nào? | Cookie/JWT hợp lệ của Alice |
| **Function-level authorization** | Alice được gọi chức năng “xuất báo cáo” không? | Authority `REPORT_EXPORT` |
| **Object-level authorization (BOLA)** | Alice được xuất/xem báo cáo của tenant B không? | Policy tenant/object |
| **Field/property authorization** | Alice được thay thuộc tính `status`, `role` hoặc `ownerId` không? | DTO và permission từng trường |
| **Business-state authorization** | Alice được hủy đơn đã giao chưa? | Quy tắc trạng thái `SHIPPED` |
| **Method-level security trong code** | Lời gọi tới service nào được kiểm? | Spring `@PreAuthorize` hoặc permission service |

Một chức năng có thể cần đồng thời **authority + tenant + trạng thái nghiệp vụ**. Ví dụ user có quyền `ORDER_CANCEL` vẫn không được hủy một đơn đã giao nếu policy cấm.

### 1.3. Các mã phân loại thường cần xét

- **CWE-862 – Missing Authorization:** thiếu kiểm soát quyền ở thao tác cần bảo vệ.
- **CWE-863 – Incorrect Authorization:** có kiểm soát nhưng sai điều kiện hoặc không đúng phạm vi.
- **CWE-284 – Improper Access Control:** phạm vi rộng hơn, dùng khi chưa đủ bằng chứng cho mã cụ thể.
- **CWE-639 – Authorization Bypass Through User-Controlled Key:** một dạng vượt quyền thông qua key/ID của đối tượng, thường liên quan BOLA hơn BFLA.

Mã CWE cho phép nhóm và theo dõi vấn đề; **không tự xác nhận mức độ, khả năng khai thác hay CVSS**.

## 2. Phân biệt chức năng với tài nguyên và HTTP method

Trong REST API, **URL** có thể biểu diễn một tài nguyên, còn **HTTP method** chỉ rõ loại thao tác. Nhưng không nên suy máy móc rằng “GET luôn vô hại” hoặc “POST luôn là admin”: ứng dụng cần mô tả semantics nghiệp vụ của từng operation.

Ví dụ:

| Request | Chức năng nghiệp vụ | Phân quyền dự kiến |
| --- | --- | --- |
| `GET /api/orders/A1` | Xem chi tiết đơn | `ORDER_READ` và quyền object |
| `POST /api/orders` | Tạo đơn | `ORDER_CREATE` và quyền theo tenant |
| `PATCH /api/orders/A1` | Sửa địa chỉ/trạng thái | `ORDER_UPDATE`, quyền object và field |
| `DELETE /api/orders/A1` | Xóa/hủy đơn | `ORDER_DELETE` hoặc từ chối theo policy |
| `POST /api/orders/A1/cancel` | Thực hiện workflow hủy | `ORDER_CANCEL`, owner và state |
| `GET /api/reports` | Xem báo cáo tổng hợp | `REPORT_READ` |
| `POST /api/reports/export` | Xuất dữ liệu | `REPORT_EXPORT` và scope dữ liệu |
| `POST /api/admin/users` | Tạo tài khoản người dùng | `USER_ADMIN_CREATE` |

**Không coi GET/POST/PUT/PATCH/DELETE là role.** HTTP method là một chiều xác định **operation**, còn quyền là điều kiện nghiệp vụ gắn với operation và principal.

### 2.1. “Chỉ ẩn nút” là kiểm soát trình bày, không phải authorization

Frontend có thể chỉ hiện nút “Xóa đơn” khi role admin. Người dùng vẫn có thể gửi request bằng client HTTP, test harness hoặc gọi API trực tiếp. Vì vậy:
- UI có thể ẩn/hiện nút để tăng trải nghiệm.
- Server **phải tự quyết định** quyền trên mọi request, không tin một flag `isAdmin` từ browser.
- Thay đổi route/client không được làm quyền server yếu đi.
- Test cần thử request từ principal thiếu quyền **dù UI không cho điều hướng tới chức năng đó**.

Một yêu cầu bị từ chối do frontend không gọi API **không phải** bằng chứng server đang chặn.

## 3. HTTP method và những bẫy khi kiểm thử

### 3.1. GET và HEAD

`GET` thường dùng để đọc tài nguyên, còn `HEAD` yêu cầu phản hồi chỉ có metadata/header, không có response body. Framework có thể hỗ trợ HEAD cho những handler GET, nhưng hành vi cụ thể phụ thuộc framework và cấu hình.

**Điểm cần kiểm:**
- `HEAD` có được server/gateway/framework xử lý như một route có liên quan `GET` không?
- Check authorization áp dụng cho cả những method thật sự được route chấp nhận không?
- Endpoint HEAD có vô tình cung cấp metadata nhạy cảm, như sự tồn tại hoặc kích thước tài nguyên trái quyền không?
- Request được chặn trước khi tới handler hay handler được chạy nhưng body bị bỏ?

Với Spring MVC, một handler `@GetMapping` có thể hỗ trợ HEAD theo cơ chế mapping của framework. Nếu policy chỉ so khớp `HttpMethod.GET`, cần **kiểm thử HEAD tường minh**; không tự cho rằng security check dành cho GET sẽ luôn chặn/cho HEAD giống nhau.

### 3.2. POST

`POST` thường gửi một thao tác tạo hoặc thay đổi trạng thái. Các endpoint như đăng ký, tạo tài khoản, xuất report, reset mật khẩu hay hủy đơn có thể dùng POST; vì vậy phải gắn quyền với **chức năng**, không chỉ với tên method.

**Rủi ro:** scanner active tự động lặp POST có thể tạo hàng trăm đơn, gửi email hoặc kích hoạt webhook. Chỉ chạy với dữ liệu giả, sandbox và giới hạn request được duyệt.

### 3.3. PUT và PATCH

`PUT` thường biểu diễn việc thay thế/ghi trạng thái tài nguyên theo semantics của API; `PATCH` thay đổi một phần. Hai method này có thể cần **quyền khác nhau** và policy theo trường dữ liệu.

Ví dụ người dùng được sửa `deliveryAddress` nhưng không được đặt `status="PAID"` hay `ownerId` tùy ý. Kết quả 200 từ PATCH không chứng minh từng field được kiểm đúng; cần xem **giá trị thực sự thay đổi** trong dữ liệu test.

### 3.4. DELETE

`DELETE` là thao tác có tác dụng phụ rõ rệt. Khi kiểm thử:
- Không gửi DELETE tới dữ liệu người thật hoặc production nếu chưa có phép kiểm được phê duyệt riêng.
- Dùng đối tượng test có thể tạo lại/xóa lại và có cơ chế reset.
- Với request không được phép, cần kiểm **state không đổi**.
- Với request được phép, chỉ thực hiện nếu đã thống nhất tác động và rollback.

Không thể suy “403 ở DELETE” là phân quyền đúng nếu API chưa từng hỗ trợ DELETE hoặc request bị chặn bởi CSRF.

### 3.5. OPTIONS và CORS preflight

Trình duyệt có thể gửi `OPTIONS` trước một số cross-origin request để hỏi CORS policy. **Cho phép preflight phù hợp không có nghĩa cho phép thao tác nghiệp vụ**. Cần:
- Cấu hình CORS đúng origin, method và header được phép.
- Kiểm authorization của **request thực** sau preflight.
- Không dùng `OPTIONS` thành cửa hậu cho route quản trị.
- Không xem header `Access-Control-Allow-Methods` là danh sách những method đã được **server-side authorization** bảo vệ.

**CORS không thay thế authorization.** Browser policy quyết định một số điều kiện đọc/gửi cross-origin; API vẫn phải tự kiểm principal và quyền.

### 3.6. TRACE, CONNECT và method lạ

Một số method ít dùng có thể được xử lý tại web server/proxy/framework. Ứng dụng nên xác định method nào được hỗ trợ và từ chối phương thức ngoài contract. Khi review:
- Không giả định backend sẽ xử lý method lạ giống GET.
- Kiểm có lớp gateway/proxy nào tự đổi method hoặc trả status khác ứng dụng không.
- Không thử phương thức bất thường bừa bãi trên production hoặc hệ thống không thuộc scope.

**Mục tiêu của bài test là xác định policy đúng**, không phải thực hiện fuzzing không giới hạn.

## 4. Xây ma trận chức năng–vai trò trước khi kiểm thử

Một ma trận quyền cần bắt đầu từ **nghiệp vụ**, không suy ra từ annotation hoặc phản hồi hiện tại. Ví dụ ứng dụng đơn hàng có bốn principal:

- **Anonymous:** chưa đăng nhập.
- **Buyer:** đọc/tạo đơn của mình, có thể sửa một số trường theo trạng thái.
- **Support:** đọc/điều chỉnh các đơn thuộc tenant được phân công.
- **System admin:** thực hiện chức năng quản trị đặc thù, không phải mặc định được làm mọi thao tác nghiệp vụ.

### 4.1. Ma trận role × operation

| Operation | Anonymous | Buyer | Support trong tenant | System admin |
| --- | --- | --- | --- | --- |
| `GET /api/catalog` | Cho phép | Cho phép | Cho phép | Cho phép |
| `GET /api/orders/{id}` | Từ chối | Chỉ đối tượng của mình | Theo policy hỗ trợ | Theo policy quản trị |
| `POST /api/orders` | Từ chối | Cho phép | Theo policy | Theo policy |
| `PATCH /api/orders/{id}/address` | Từ chối | Chỉ đơn của mình, còn sửa được | Tùy quyền | Theo policy |
| `POST /api/orders/{id}/cancel` | Từ chối | Chỉ đơn hợp lệ của mình | Theo workflow hỗ trợ | Theo policy |
| `DELETE /api/orders/{id}` | Từ chối | Từ chối | Từ chối | Chỉ nếu có chức năng xóa được duyệt |
| `GET /api/reports` | Từ chối | Từ chối | Nếu có `REPORT_READ` | Nếu có `REPORT_READ` |
| `POST /api/reports/export` | Từ chối | Từ chối | Chỉ nếu có `REPORT_EXPORT` | Chỉ nếu có `REPORT_EXPORT` |
| `POST /api/admin/users` | Từ chối | Từ chối | Từ chối | Nếu có `USER_ADMIN_CREATE` |

Từ “admin” không nên được dùng để tự cho phép tất cả. Ngay cả admin có thể chịu **segregation of duties**, phạm vi tổ chức hoặc yêu cầu phê duyệt hai cấp.

### 4.2. Bổ sung chiều dữ liệu và trạng thái

Ma trận trên chưa đủ cho kiểm thử thực. Với `PATCH /orders/{id}` cần ghi:
- Owner/tenant của đơn.
- Trạng thái `DRAFT`, `PAID`, `SHIPPED`.
- Trường được phép sửa.
- Quyền của principal.
- Điều kiện CSRF và session cho API dùng cookie.
- Kỳ vọng về response và dữ liệu sau thao tác.

Ví dụ “buyer được PATCH đơn của mình” phải đi kèm **“và chỉ những trường/trạng thái mà chính sách cho phép”**.

## 5. Khái niệm “positive control” và “negative control”

**Positive control:** một request hợp lệ, đúng quyền và đủ điều kiện phải hoạt động. **Negative control:** cùng chức năng hoặc cùng bối cảnh nhưng principal thiếu quyền phải bị từ chối.

| Test | Principal | Request | Expected | Mục đích |
| --- | --- | --- | --- | --- |
| P1 | Buyer Alice | `GET /orders/A1` | 200, đúng dữ liệu A1 | Chứng minh route và phiên hoạt động |
| N1 | Anonymous | `GET /orders/A1` | Bị chặn theo auth contract | Kiểm yêu cầu đăng nhập |
| N2 | Buyer Alice | `GET /reports` | 403 hoặc chính sách tương đương | Kiểm cấm chức năng report |
| P2 | Support có `REPORT_READ` | `GET /reports` | Thành công đúng scope | Chứng minh report tồn tại và quyền đọc hợp lệ |
| N3 | Support chỉ có `REPORT_READ` | `POST /reports/export` | Từ chối, không tạo artifact | Kiểm quyền xuất khác quyền đọc |
| P3 | Principal có `REPORT_EXPORT` | Export dữ liệu giả | Thành công khi có fixture | Chứng minh operation được phép hoạt động |
| N4 | Buyer Alice | `DELETE /orders/A1` | Từ chối, DB không đổi | Kiểm chặn xóa |
| N5 | Buyer Alice | `GET /orders/B2` | Bị từ chối | Kiểm BOLA **riêng** |

**Không đánh giá N3 thành “pass” chỉ vì endpoint trả 404** khi P3 cũng trả 404 do route chưa tồn tại. Cần chứng minh đường chức năng được hỗ trợ và có thể đạt dưới một principal được phép.

### 5.1. Đọc mã phản hồi với ngữ cảnh

| HTTP status | Có thể biểu thị | Điều không thể kết luận chỉ từ status |
| --- | --- | --- |
| **200/201/204** | Request được xử lý thành công | Người gọi có quyền theo policy hay tác dụng phụ đúng hay không |
| **401** | Thiếu/sai xác thực trong API sử dụng semantics này | Kiểm soát chức năng đã được thực thi chưa |
| **403** | Bị từ chối; có thể do quyền, CSRF hoặc policy khác | Function-level check chắc chắn đúng hay không |
| **404** | Route/object không có hoặc API cố ý ẩn sự tồn tại | Chức năng đã được phân quyền đúng hay chưa |
| **405** | Method không được hỗ trợ cho route theo xử lý hiện tại | Một method có hỗ trợ ở route khác hoặc qua override hay không |
| **302/303** | Redirect, thường có thể tới login trong ứng dụng web | Request đã qua xác thực và tới handler chưa |
| **500** | Lỗi server | Một lỗi phân quyền đã được chứng minh hay chưa |

**405 Method Not Allowed** và **403 Forbidden** trả lời câu hỏi khác nhau. Hơn nữa, status có thể được trả bởi gateway, filter hay framework trước khi logic nghiệp vụ chạy. Kiểm thử tốt xem **cả đường xử lý**.

## 6. Dấu hiệu BFLA thường gặp ở REST API

### 6.1. Chỉ bảo vệ đường dẫn đọc

Ví dụ:
- `GET /api/orders/{id}` yêu cầu `ORDER_READ`.
- `PATCH /api/orders/{id}` chỉ yêu cầu đăng nhập.
- `DELETE /api/orders/{id}` bị quên trong policy và tới handler mặc định.

Đây là trường hợp policy **không nhất quán giữa method**. Tùy route và filter chain, một method bị thiếu cấu hình có thể bị từ chối hoặc được cho qua; phải xem **fallback policy** và test thực tế.

### 6.2. Bảo vệ URL admin bằng frontend routing

Frontend ẩn menu `/admin` và không gọi API admin từ tài khoản buyer. Nhưng backend `POST /api/admin/users` chỉ kiểm `authenticated()` hoặc không kiểm đúng authority. Đây là ví dụ BFLA rõ vì người dùng đã đăng nhập có thể thực thi chức năng quản trị.

### 6.3. Giả định “tên đường dẫn đã nói lên quyền”

Path `/api/internal/reports` không có nghĩa route tự chỉ nội bộ; một host có thể bị publish nhầm hoặc gateway rewrite. Chỉ dựa vào path name để coi request an toàn sẽ thất bại nếu không có **network/auth/authorization controls thực tế**.

### 6.4. Có route mới, quên bổ sung chính sách

Một PR thêm `POST /api/reports/export` nhưng SecurityFilterChain chỉ cấu hình cho `GET /api/reports/**`. Nếu fallback `authenticated()`, người dùng đăng nhập bất kỳ có thể thử chức năng export mà không có authority phù hợp.

**Giải pháp:** cập nhật ma trận chức năng và regression test cùng lúc với việc thêm route; nên có fallback từ chối đối với operation chưa được chính sách duyệt.

### 6.5. Vai trò quá rộng

`hasRole("USER")` chỉ xác định một nhóm chung, không phân biệt tạo, duyệt, xuất, xóa, khóa tài khoản. Khi cần tách quyền, dùng authority/permission cụ thể từ principal đã được xác minh và kiểm các điều kiện object/tenant đi kèm.

## 7. Spring Security: cấu hình theo HTTP method và route

Ví dụ Java/Spring Security 6 tập trung vào **authorization**. Các class/import, JWT/session provider, lỗi auth và chính sách dữ liệu khác cần được cấu hình trong ứng dụng thực; đây là đoạn minh họa thiết kế.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            // Public data.
            .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                .permitAll()

            // Route cụ thể phải đứng trước pattern rộng.
            .requestMatchers(HttpMethod.GET, "/api/orders/export")
                .hasAuthority("ORDER_EXPORT")
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("ORDER_READ")
            .requestMatchers(HttpMethod.HEAD, "/api/orders/**")
                .hasAuthority("ORDER_READ")

            // Tách quyền tạo, sửa và hủy.
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("ORDER_CREATE")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
                .hasAuthority("ORDER_UPDATE")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("ORDER_CANCEL")

            // Report và quản trị phải có quyền riêng.
            .requestMatchers(HttpMethod.GET, "/api/reports")
                .hasAuthority("REPORT_READ")
            .requestMatchers(HttpMethod.POST, "/api/reports/export")
                .hasAuthority("REPORT_EXPORT")
            .requestMatchers(HttpMethod.POST, "/api/admin/users")
                .hasAuthority("USER_ADMIN_CREATE")

            // Route admin và thao tác chưa khai báo đều bị từ chối.
            .requestMatchers("/api/admin/**")
                .denyAll()
            .anyRequest()
                .denyAll()
        );

        // Authentication, CORS, CSRF và exception handling
        // phải được thiết kế riêng đúng kiến trúc ứng dụng.
        return http.build();
    }
}
```

### 7.1. Những điểm phải review

1. **Thứ tự matcher:** matcher cụ thể như `GET /api/orders/export` phải được xét trước `GET /api/orders/**`; nếu không, quyền `ORDER_READ` có thể vô tình cấp quyền export.
2. **Method riêng:** `GET` và `PATCH` không tự chia sẻ policy; cần xác định từng method hợp lệ.
3. **Fallback:** `anyRequest().denyAll()` giúp từ chối route/method chưa được cấp quyền. `authenticated()` chỉ yêu cầu đăng nhập, không đủ cho chức năng đặc quyền.
4. **Một số đường còn chưa hỗ trợ:** cấu hình phía trên không cấp quyền `DELETE`; điều đó không nói rằng controller phải cung cấp DELETE.
5. **HEAD:** chính sách minh họa cấp `ORDER_READ` cho HEAD trong nhóm order để tránh bỏ sót mapping GET/HEAD; vẫn phải xác minh behavior thực tế.
6. **Role vs authority:** `hasRole("ADMIN")` thường so khớp authority có tiền tố `ROLE_ADMIN` theo cấu hình mặc định; `hasAuthority("USER_ADMIN_CREATE")` so khớp chuỗi cụ thể.
7. **Nhiều filter chain:** nếu có `securityMatcher` và `@Order` cho nhiều `SecurityFilterChain`, phải xác định chain nào xử lý route thực.
8. **CORS preflight:** cần cấu hình CORS hợp lệ cho browser; không dùng phương án mở rộng quyền của toàn API cho `OPTIONS` rồi coi là thay thế policy trên request thực.
9. **Session/CSRF:** không vô hiệu hóa CSRF vô điều kiện. Với ứng dụng dùng cookie tự động, cần test token CSRF; với API stateless bearer, đánh giá theo threat model thực.
10. **Gateway/path rewrite:** nếu reverse proxy đổi đường dẫn, matcher phải phản ánh đường dẫn mà security framework nhìn thấy, không chỉ URI ngoài Internet.

**Lưu ý:** Cấu hình này là ví dụ tổng quát, không phải tệp có thể dán vào dự án mà không kiểm tra authentication, CORS, CSRF, path và business rules.

## 8. Method security trong Java khác với HTTP method

Tên “method” dễ gây nhầm:

- **HTTP method:** GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS — thành phần của request.
- **Java/service method:** `OrderService.cancel()`, `ReportService.export()` — hàm nghiệp vụ trong code.

Một route HTTP có thể gọi một hoặc nhiều Java method; một Java method có thể được gọi từ **nhiều route, job hoặc message listener**. Vì vậy, kiểm tra tại endpoint và tại service bổ sung cho nhau.

### 8.1. Bảo vệ một chức năng nghiệp vụ

```java
@Service
class ReportService {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public ReportSummary summary() {
        return loadSummary();
    }

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public byte[] exportForCurrentScope() {
        // Query và scope object/tenant vẫn phải kiểm riêng.
        return createExport();
    }

    private ReportSummary loadSummary() {
        throw new UnsupportedOperationException("Ví dụ");
    }

    private byte[] createExport() {
        throw new UnsupportedOperationException("Ví dụ");
    }
}
```

Nếu method security được bật và lời gọi đi qua interceptor phù hợp, hai chức năng dùng **hai quyền khác nhau**, dù cùng tài nguyên báo cáo.

**Đừng chỉ thêm `@PreAuthorize` rồi mặc định đã an toàn.** Cần xác minh annotation có hiệu lực, principal có đúng authorities, service được Spring quản lý và object/tenant được kiểm.

### 8.2. Self-invocation có thể bỏ qua interceptor

Trong mô hình Spring method security dùng AOP proxy, lời gọi nội bộ `this.exportForCurrentScope()` từ một phương thức trong cùng bean có thể không đi qua proxy, dẫn đến annotation không được áp.

```java
@Service
class ReportFacade {

    public byte[] quickExport() {
        // Nếu check chỉ nằm tại method dưới, lời gọi nội bộ
        // qua this có thể không đi qua method security proxy.
        return this.securedExport();
    }

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public byte[] securedExport() {
        return new byte[0]; // Ví dụ tối giản.
    }
}
```

Biện pháp sửa có thể là đặt kiểm soát tại **entrypoint nghiệp vụ được gọi**, tách bean và gọi qua Spring proxy phù hợp, hoặc đưa policy vào permission service được gọi tường minh. Cần test trong **Spring application context**, không chỉ dùng `new ReportFacade()`.

### 8.3. Job và message handler không đi qua HTTP filter

Nếu `ReportService.exportForCurrentScope()` còn được gọi từ scheduled job, event listener hoặc queue consumer, HTTP authorization của controller **không tự chạy** ở đường đó. Phải có **service identity, quyền, tenant context và policy** cho từng entrypoint.

Đây là lý do BFLA có thể tồn tại **ngay cả khi tất cả route HTTP đã có `authorizeHttpRequests`**.

## 9. Route matching và chuẩn hóa đường dẫn

Một vấn đề đáng quan tâm là cùng một chức năng có thể được truy cập qua **nhiều dạng URL hoặc nhiều tầng proxy**. Khi kiểm thử cần xem **đường request thật đã được gateway và framework diễn giải như thế nào**.

### 9.1. Những biến thể cần đối chiếu trong phạm vi

- Path có/không trailing slash theo router.
- Query string và matrix/path parameters nếu framework hỗ trợ.
- Context path và servlet path.
- Reverse proxy thêm hoặc bỏ tiền tố `/api`.
- Versioned API như `/v1/...` và `/v2/...`.
- Endpoint alias do backwards compatibility.
- Custom error/forward/include route.
- Các route management/actuator được publish có chủ đích.

Không tự suy rằng một biến thể path chắc chắn vượt quyền. Router/proxy có thể từ chối, chuẩn hóa hoặc chuyển hướng. **Kết luận phải dựa trên request thực, handler thực và policy thực**.

### 9.2. Nhiều filter chain dễ tạo khoảng trống

Ví dụ một chain chỉ dành cho `/api/admin/**` và một chain dành cho `/api/**`. Nếu thứ tự `@Order` hoặc `securityMatcher` không đúng, một route có thể được xử lý theo chain ít hạn chế hơn dự kiến.

Khi triage:
1. Liệt kê chain tương ứng với route.
2. Xem thứ tự và matcher của chain.
3. Xem rule trong chain đã chọn.
4. Kiểm request thực trong staging.
5. Thêm test chứng minh role thấp bị chặn trên route nhạy cảm.

Không dựa duy nhất vào việc một `SecurityFilterChain` trong source có `hasRole("ADMIN")`.

## 10. Method override: một chiều riêng phải review

Một số framework/middleware có thể hỗ trợ **method override**, ví dụ nhận một POST rồi diễn giải method hiệu dụng thành PUT, PATCH hoặc DELETE theo tham số/header đã được cấu hình. Có hệ thống **không bật** tính năng này.

### 10.1. Vì sao cần quan tâm?

Giả sử:
- Gateway có rule chặn DELETE.
- Backend có middleware xử lý một POST theo ý nghĩa DELETE khi nhận phương thức override.
- Authorization ở một lớp dựa vào **method trước khi chuyển đổi**, ở lớp khác dựa vào **method sau chuyển đổi**.

Nếu hai lớp không nhất quán, có thể xảy ra **lệch policy**. Đây là nguy cơ về cấu hình, **không phải bằng chứng mọi hệ thống hỗ trợ override đều có lỗ hổng**.

### 10.2. Cách kiểm có kiểm soát

- Xác minh từ config/source xem có hỗ trợ override không.
- Xác định method nào được phép chuyển đổi và có bị giới hạn ở POST không.
- Kiểm thứ tự các middleware, filter, proxy và method resolver.
- Dùng **fixture riêng** trong staging, không thử override thành DELETE trên dữ liệu thật.
- So sánh quyền của request gốc và method hiệu dụng.
- Khắc phục bằng việc giữ **authorization nhất quán theo operation hiệu dụng**, cấu hình override chặt hoặc tắt nếu không dùng.

**Không gửi tự động một bộ thử biến thể override vào mọi host** chỉ vì một tài liệu nói framework có thể hỗ trợ nó.

## 11. Nhận diện lỗi qua 401, 403, 404, 405 và CSRF

Một bài kiểm chức năng thiếu quyền có thể trả **403** vì thiếu CSRF token, hoặc **404/405** vì method/route không được cấu hình. Những kết quả này chưa chứng minh authorization đúng.

### 11.1. Sơ đồ chẩn đoán

```mermaid
flowchart TD
    A["Negative test nhận 401/403/404/405"] --> B{"Positive control cùng operation có hoạt động?"}
    B -- "Không" --> C["Kiểm route, method, auth, CSRF, fixture, gateway"]
    B -- "Có" --> D{"Principal negative có đúng danh tính?"}
    D -- "Không" --> E["Sửa session/token, role mapping"]
    D -- "Có" --> F{"Request đến đúng handler/policy?"}
    F -- "Không rõ" --> G["Đối chiếu source, logs, trace đã lọc"]
    F -- "Có" --> H["Đối chiếu expected, response và side effect"]
    H --> I["Pass / finding / inconclusive với bằng chứng"]
```

### 11.2. CSRF không thay quyền chức năng

Trong ứng dụng dùng cookie, request POST/PATCH/DELETE có thể cần CSRF token. Nếu buyer không có quyền `REPORT_EXPORT`, một bài kiểm quyền export cần:
1. Phiên buyer hợp lệ.
2. CSRF token đúng (nếu ứng dụng yêu cầu).
3. Body/fixture hợp lệ để handler có thể đến bước kiểm quyền theo đường dự kiến.
4. Kết quả bị từ chối vì quyền chức năng.
5. Không tạo file export hay event ngoài ý muốn.

**Không tắt CSRF** chỉ để làm đẹp test; phải phân biệt test CSRF riêng với test BFLA.

### 11.3. Kết quả “404” có thể là policy cố ý

Có hệ thống dùng 404 để tránh tiết lộ sự tồn tại của một chức năng/tài nguyên. Điều đó có thể hợp lệ theo API contract. Khi test, không ép mọi hệ thống phải trả 403; thay vào đó xác minh:
- Principal đúng.
- Operation tồn tại với người được phép.
- Người thiếu quyền không nhận dữ liệu/không tạo side effect.
- Không có đường bypass khác cùng chức năng.

## 12. Phân biệt BFLA với BOLA trong cùng API

Xét `PATCH /api/orders/B2`:
- **BFLA:** buyer được phép sửa đơn hay chức năng PATCH chỉ dành cho support?
- **BOLA:** nếu buyer được PATCH đơn của mình, Alice có được PATCH đơn B2 thuộc Bob không?
- **Property authorization:** nếu được PATCH, Alice có được sửa `status=PAID` hay chỉ `deliveryAddress`?
- **Business state:** đơn đã giao có còn được sửa địa chỉ không?

### 12.1. Bốn test độc lập

| Test | Principal | Object/input | Mục tiêu |
| --- | --- | --- | --- |
| T1 | Buyer có `ORDER_UPDATE` | Đơn A1, địa chỉ hợp lệ | Positive function+object |
| T2 | Buyer không có `ORDER_UPDATE` | Đơn A1, địa chỉ hợp lệ | **BFLA negative** |
| T3 | Buyer có `ORDER_UPDATE` | Đơn B2 thuộc Bob | **BOLA negative** |
| T4 | Buyer có `ORDER_UPDATE` | Đơn A1, field `status` trái policy | **Property/business negative** |

Nếu test T2 bị từ chối thì **không suy ra** T3 hoặc T4 cũng được bảo vệ. Tương tự, quyền đúng trên GET không chứng minh quyền đúng trên PATCH.

### 12.2. Điều kiện dữ liệu phải chuẩn

- A1 phải thực sự thuộc Alice, B2 thuộc Bob.
- Alice và Bob có session/token khác nhau.
- Role/authority phải phản ánh test case, không dùng admin cho mọi trường hợp.
- Endpoint và object phải tồn tại ở đúng trạng thái.
- Test mutation phải có cơ chế reset và đọc lại DB/event để xác minh không xảy ra thay đổi trái phép.

## 13. Kiểm thử bằng Spring Boot MockMvc

Một phương pháp hiệu quả là viết **integration tests** chạy qua Spring security chain và controller. Ví dụ dưới đây chỉ minh họa logic test, giả định dự án đã có Spring Boot Test, Spring Security Test, endpoint, service và dữ liệu test.

### 13.1. Kiểm chức năng admin và report

```java
@SpringBootTest
@AutoConfigureMockMvc
class FunctionAuthorizationIT {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(
        username = "buyer-a",
        authorities = {"ORDER_READ"}
    )
    void buyerCannotReadReports() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(
        username = "support-a",
        authorities = {"REPORT_READ"}
    )
    void supportCanReadReports() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(
        username = "support-a",
        authorities = {"REPORT_READ"}
    )
    void reportReadDoesNotGrantExport() throws Exception {
        mvc.perform(post("/api/reports/export").with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(
        username = "buyer-a",
        authorities = {"ORDER_READ"}
    )
    void buyerCannotCreateAdminUser() throws Exception {
        mvc.perform(post("/api/admin/users")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"username\":\"test-user\"}"))
            .andExpect(status().isForbidden());
    }
}
```

**Điều cần hiểu:**
- `@WithMockUser` tạo security context giả; test này **không kiểm chữ ký JWT, login flow hay mapping claim thật**.
- `csrf()` minh họa cách cung cấp CSRF token trong Spring Security Test khi mô hình web yêu cầu; phải chỉnh theo ứng dụng.
- `status().isOk()` với report cần controller/fixture thực tế trả 200; không thể sao chép assertion và mặc định dự án khác sẽ pass.
- Với chức năng có side effect, còn cần assert **không có thay đổi trong DB hoặc event** khi role thiếu quyền.
- Muốn kiểm method interceptor, gọi qua **Spring-managed bean/proxy** trong context.
- Với OAuth2/JWT resource server, bổ sung test HTTP có token/mapping thật hoặc cấu hình test resource server thích hợp.

### 13.2. Test quyền theo HTTP method

```java
@Test
@WithMockUser(username = "buyer-a", authorities = {"ORDER_READ"})
void readPrivilegeMustNotAllowOrderPatch() throws Exception {
    mvc.perform(patch("/api/orders/{id}", "A1")
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"deliveryAddress\":\"Test address\"}"))
        .andExpect(status().isForbidden());

    // Bài test thật cần kiểm fixture A1 không bị thay đổi.
}
```

Một quyền đọc không tự cấp quyền cập nhật. Nếu PATCH trả `404` vì route/body/fixture không tồn tại, cần **positive control** với principal có `ORDER_UPDATE` để loại nhiễu.

### 13.3. Kiểm HEAD và method ngoài contract

```java
@Test
@WithMockUser(username = "buyer-a", authorities = {"ORDER_READ"})
void headDoesNotExposeUnexpectedPrivilege() throws Exception {
    mvc.perform(head("/api/orders/{id}", "A1"))
        .andExpect(status().isOk());
}
```

Đây là ví dụ **trường hợp được phép** khi ứng dụng chủ đích hỗ trợ HEAD cho resource. Một ứng dụng khác có thể chủ đích từ chối HEAD; test phải theo API contract, không ép mọi hệ thống trả 200. Cần kiểm thêm principal thiếu `ORDER_READ` đối với HEAD và nếu có metadata nhạy cảm thì đánh giá không rò rỉ.

### 13.4. Khi nào unit test không đủ?

Test trực tiếp `new OrderService(...)` không đi qua filter chain và có thể bỏ qua method security proxy. Nó tốt để kiểm **logic trong service**, nhưng không chứng minh policy HTTP đã hoạt động. Muốn kiểm BFLA ở route:
- Chạy test qua `MockMvc`/HTTP client có filter chain thật.
- Đối chiếu authorities trong principal.
- Bật method security theo cấu hình thực.
- Test cả positive/negative role và method.
- Kiểm các chain/matchers khi ứng dụng có nhiều cấu hình.

## 14. Test API ngoài framework bằng client có kiểm soát

Khi cần kiểm staging, có thể viết test harness nhỏ với **tài khoản giả**. Dưới đây là ví dụ **chỉ gửi GET**, không có thao tác gây thay đổi dữ liệu; bearer token được cấp runtime.

```python
# Example: read-only staging authorization check.
import os
from urllib.parse import urlparse
import requests

BASE = os.environ["DAST_BASE_URL"].rstrip("/")
TOKEN = os.environ["BUYER_A_TEST_ACCESS_TOKEN"]

target = urlparse(BASE)
if target.scheme != "https" or target.hostname != "staging.example.test":
    raise RuntimeError("Target must be approved staging")

headers = {
    "Authorization": "Bearer " + TOKEN,
    "Accept": "application/json",
}

def get_status(path):
    # path được hardcode từ test plan, không nhận URL từ user.
    response = requests.get(
        BASE + path,
        headers=headers,
        timeout=10,
        allow_redirects=False,
    )
    return response.status_code

# Positive control: buyer A có quyền đọc đơn A1 (đã seed trong fixture).
if get_status("/api/orders/A1") != 200:
    raise AssertionError("Positive control failed; do not claim a pass")

# Negative function test: buyer A không có quyền đọc reports.
if get_status("/api/reports") != 403:
    raise AssertionError("Report permission requires triage")

print("Read-only function authorization checks completed")
```

**Giới hạn của ví dụ:**
- `staging.example.test` chỉ là hostname minh họa. Chỉ thay khi có target được phê duyệt và chính sách scope cụ thể.
- Token không hardcode; không ghi `Authorization` vào report/log.
- `403` chỉ là expected theo API contract giả định; các hệ thống dùng 404 hoặc cơ chế khác phải đổi test chính xác.
- Nếu cùng host chứa nhiều ứng dụng, host allowlist chưa đủ; phải kiểm **path và method** theo scope.
- Nếu server trả dữ liệu nhạy cảm trong response lỗi, chỉ assert status chưa đủ; test thật phải xác minh output và có redaction.
- Đừng bật follow redirect hoặc tự động gắn bearer cho domain khác.
- Test không chứng minh JWT được validate: với bài kiểm thực tế cần một kịch bản riêng về authentication/token mapping.

### 14.1. Với thao tác ghi, cần fixture và cleanup

Đối với `POST`, `PUT`, `PATCH`, `DELETE`:
1. Kiểm owner của route và dữ liệu test đã duyệt.
2. Khởi tạo object giả có trạng thái xác định.
3. Dùng token đúng role (positive), token không đủ quyền (negative).
4. Chặn gửi request nếu chưa có rollback/cleanup.
5. So sánh DB state/audit hoặc sự kiện sau request.
6. Dừng ngay khi thấy side effect ngoài dự kiến.
7. Ghi kết quả đã lọc và khôi phục fixture.

**Không chạy active scan hoặc bảng thử mọi method một cách vô điều kiện** vào endpoint có tác dụng phụ.

## 15. Dùng OWASP ZAP để xác minh phân quyền chức năng

ZAP hữu ích khi quan sát request/response, ghi lại traffic khi người dùng test thực hiện workflow và gửi lại request được kiểm soát. Nhưng **không tự biết policy nghiệp vụ**: scanner có thể thấy cả 403 và 200 mà chưa biết response nào đúng cho vai trò nào.

### 15.1. Kế hoạch cấu hình ZAP

- **Context:** host, path, API schema và loại trừ đúng scope.
- **Authentication:** cơ chế cookie/token phù hợp; có healthcheck nhận diện principal.
- **Users:** ít nhất buyer A, buyer B và support/admin test **nếu bài kiểm cần**; mỗi account có quyền tối thiểu.
- **Session handling:** không trộn cookie jar hoặc token giữa các role.
- **Operation inventory:** import OpenAPI hoặc dùng traffic có thật để biết method/route.
- **Rule/scan policy:** chọn những checks được phép; active scan không thay thế các assertion quyền chức năng.
- **Kịch bản API:** một request positive và một request negative cho từng chức năng quan trọng.
- **Bằng chứng:** phương thức, URL, principal alias, status, response và side effect đã lọc.
- **Cleanup:** session/credential, test records, proxy history và artifact chứa thông tin nhạy cảm.

### 15.2. Baseline scan và BFLA là hai câu hỏi khác nhau

```bash
# Chỉ minh họa trên staging được phép, không phải BFLA test đầy đủ.
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

Baseline/passive-oriented scan có thể kiểm một số dấu hiệu HTTP trên traffic được khám phá, nhưng **không tự xác minh role × method**. Nếu ZAP chỉ thấy trang login và catalog, kết quả không có alert **không cho phép** kết luận `POST /api/admin/users` đã được kiểm.

### 15.3. Kịch bản so sánh các principal

```mermaid
sequenceDiagram
    autonumber
    actor T as Người kiểm thử
    participant Z as ZAP / API test client
    participant A as Staging API
    T->>Z: Phiên buyer-a-test
    Z->>A: GET /api/me
    A-->>Z: Buyer A, tenant A
    Z->>A: GET /api/reports
    A-->>Z: 403 (kỳ vọng)
    T->>Z: Phiên support-a có REPORT_READ
    Z->>A: GET /api/me
    A-->>Z: Support A, tenant A
    Z->>A: GET /api/reports
    A-->>Z: 200 (positive control)
    Z->>A: POST /api/reports/export
    A-->>Z: Từ chối nếu không có REPORT_EXPORT
```

Request export ở sơ đồ chỉ nên gửi trong **môi trường có dữ liệu giả và được phê duyệt**, vì có thể tạo artifact. Với API dùng CSRF, phải có token hợp lệ để tách nguyên nhân 403 do thiếu quyền với 403 do CSRF.

### 15.4. Tự động hóa được khi có oracle

Một số tiện ích/add-on hoặc script của ZAP có thể hỗ trợ kiểm thử access control tùy phiên bản, nhưng:
- Không giả định chúng đã cài/bật.
- Cần định nghĩa đúng user và quyền expected trên các URL/operations.
- Phải xác minh scanner đã gửi đúng HTTP method.
- Phải có dữ liệu test và trạng thái nghiệp vụ hợp lệ.
- Các policy theo tenant/object hoặc field có thể cần integration tests riêng.

**Kiểm thử thủ công có thể chuyển thành tự động** khi expected/actual và fixture đã rõ. Lúc đó DAST giúp lặp lại và quan sát; con người vẫn chịu trách nhiệm thiết kế policy.

## 16. API discovery: đủ path chưa chắc đủ operation

Một bộ đếm URL có thể báo “đã quét `/api/orders/A1`” nhưng thực tế chỉ gửi GET. Chức năng PATCH, DELETE hoặc POST action chưa được thử.

### 16.1. Dùng OpenAPI làm inventory ban đầu

Ví dụ trích đoạn OpenAPI minh họa:

```yaml
openapi: 3.0.3
info:
  title: Training Order API
  version: "1.0"
paths:
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order found
    patch:
      operationId: updateOrderAddress
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                deliveryAddress:
                  type: string
      responses:
        "200":
          description: Updated
```

Đặc tả chỉ liệt kê operation và shape. Nó **không tự nói** role/tenant nào được phép, user nào sở hữu ID hay trạng thái nào có thể PATCH. Cần bổ sung ma trận quyền và test fixtures.

### 16.2. Inventory vận hành nên có

| Trường | Mục đích |
| --- | --- |
| Route pattern + HTTP method | Định danh operation |
| Handler/controller | Liên kết tới mã nguồn |
| Required authority/permission | Chính sách cấp chức năng |
| Object/tenant guard | Chính sách dữ liệu |
| State guard | Điều kiện nghiệp vụ |
| Authentication mechanism | Cookie, bearer hoặc service identity |
| Side-effect class | Read-only, write, delete, external service |
| Test principal aliases | Các role/permission sẽ dùng |
| Fixture IDs | Những object có chủ sở hữu/trạng thái xác định |
| Expected response/state | Oracle xác minh |
| DAST/SAST evidence | Bằng chứng và mức bao phủ |

Chỉ khi có inventory này mới có thể nói **phần nào đã được kiểm đủ điều kiện**.

## 17. SAST: review route–method–permission từ mã nguồn

SAST không cần gửi request nên có thể rà soát những route mà DAST chưa đạt. Tuy vậy, SAST **không tự biết toàn bộ policy nghiệp vụ**, nhất là trong ứng dụng dùng custom permission service, gateway hoặc DB RLS.

### 17.1. Các vị trí cần đọc

- `@GetMapping`, `@PostMapping`, `@PutMapping`, `@PatchMapping`, `@DeleteMapping`, `@RequestMapping` và router functions.
- `SecurityFilterChain`: `authorizeHttpRequests`, `requestMatchers`, `anyRequest`, `securityMatcher` và chain order.
- Method security: `@PreAuthorize`, `@PostAuthorize`, `@Secured`, `@RolesAllowed` hoặc programmatic policy.
- Code ánh xạ JWT claims sang authorities, role hierarchy, tenant permissions.
- Service dùng chung với các entrypoint ngoài HTTP.
- Gateway route policy, security headers hoặc method override middleware.
- Repository/sinks có side effect: create, update, delete, export, publish event, send email.

### 17.2. Ví dụ phân tích thủ công

```java
@GetMapping("/reports")
@PreAuthorize("hasAuthority('REPORT_READ')")
ReportSummary summary() { /* ... */ }

@PostMapping("/reports/export")
@PreAuthorize("isAuthenticated()")
byte[] export() { /* ... */ }
```

Đây là một **dấu hiệu cần review**: điều kiện export chỉ yêu cầu đăng nhập. Nhưng chưa thể kết luận lỗ hổng nếu service phía dưới đã có `REPORT_EXPORT` check bắt buộc. Cần truy vết:
1. Controller đang gọi service nào?
2. Có policy export tại service hoặc gateway không?
3. Có self-invocation hoặc đường bypass nào không?
4. Principal nào có thể gọi handler?
5. Export có thể chứa dữ liệu thuộc phạm vi nào?
6. DAST test bằng principal chỉ có `REPORT_READ` cho kết quả gì?

**Chỉ sửa annotation của controller** có thể chưa đủ nếu chức năng export được gọi qua message handler khác.

## 18. Semgrep: rule cấu trúc làm tín hiệu review

Ví dụ Semgrep tìm những handler `@PostMapping` có annotation `@PreAuthorize("isAuthenticated()")` để ưu tiên review. Đây **không phải rule BFLA hoàn chỉnh** và không chứng minh mọi trường hợp match đều thiếu quyền.

```yaml
rules:
  - id: training.spring.review-post-only-authenticated
    languages:
      - java
    severity: WARNING
    message: >-
      Review POST handler chỉ kiểm isAuthenticated().
      Kiểm tra permission theo chức năng tại service/gateway.
    metadata:
      category: security
      cwe:
        - "CWE-862"
      confidence: LOW
    patterns:
      - pattern: |
          @PostMapping(...)
          @PreAuthorize("isAuthenticated()")
          $RET $METHOD(...) {
            ...
          }
```

**Giới hạn cần nêu:**
- Thứ tự annotation, các annotation cùng class, meta-annotation và style code có thể khác; cần test rule với Semgrep version đang dùng.
- Permission có thể ở service, gateway hoặc custom filter.
- Hàm POST có thể là public/authenticated operation hợp lệ, không đòi role đặc biệt.
- Rule không tự nhận biết `@RequestMapping(method=POST)`, router functions hoặc service methods.
- Một security policy ở filter chain có thể bảo vệ route dù handler không có annotation.
- Phân tích đa tầng/call graph cần cách tiếp cận mạnh hơn rule cấu trúc đơn giản.

Lệnh minh họa trên repository **đã có file rule**:

```bash
semgrep scan \
  --config security/review-post-authz.yml \
  --json --output semgrep-authz-review.json .
```

**Không nâng severity của rule heuristic lên “confirmed critical”** chỉ vì nó tìm ra một POST handler.

### 18.1. Test dương/âm cho rule

| Test | Mã hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| P1 | POST handler chỉ kiểm `isAuthenticated()` | Heuristic có thể báo cần review |
| P2 | POST export qua service không có quyền chuyên biệt | Rule nâng cao nên nhận diện khi mô hình được |
| N1 | POST tạo cart hợp lệ cho mọi user đã đăng nhập | Không được gọi lỗ hổng chỉ do match |
| N2 | POST handler gọi service `requirePermission('EXPORT')` | Cần nhận diện check hoặc triage FP |
| N3 | Controller không annotation nhưng filter chain yêu cầu `REPORT_EXPORT` | Không tự kết luận thiếu quyền |
| R1 | `@PreAuthorize` trên method bị self-invocation bypass | Cần kiểm call path và runtime |
| R2 | `@RequestMapping(method=POST)` thay `@PostMapping` | Rule cấu trúc có thể bỏ sót |

Không được dùng kết quả `0 finding` của heuristic làm bằng chứng mọi chức năng đã được bảo vệ.

## 19. CodeQL: đường gọi và kiểm soát quyền

CodeQL có thể trích xuất source Java/Kotlin và hỗ trợ truy vấn về lời gọi, kiểu, annotation hoặc luồng dữ liệu. Việc có sẵn query BFLA theo policy riêng của một ứng dụng **không được mặc định**; thường phải kết hợp queries, code review và test.

Ví dụ CLI tham khảo cho dự án Java dùng Maven Wrapper:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-java.sarif
```

Lệnh giả định đúng version CLI, có Maven Wrapper và build phù hợp. Database có thể thiếu module/code nếu extraction/build không đầy đủ. **Không suy từ SARIF rỗng rằng không có BFLA**.

### 19.1. Cần kiểm trong kết quả

- Entrypoint nhận request method nào?
- Filter chain/matcher nào áp dụng?
- Principal authorities/roles được map như thế nào?
- Java service method nào thực hiện chức năng?
- Có permission guard trước side effect không?
- Guard có thể bị bỏ qua qua self-invocation hoặc entrypoint khác không?
- Đường code có dùng tenant/object scope riêng không?
- Có đường nhánh hoặc exception path bypass không?
- Những module nào đã extract, rule pack nào thực sự chạy?

Một lời gọi `repository.deleteById(id)` có thể hợp lệ khi được bảo vệ đúng; nó chỉ là **sink cần xem**. Cần bằng chứng từ policy hoặc test để gọi là lỗi.

## 20. HTTP method override, CORS và method confusion trong kiến trúc thực

Một ứng dụng có thể có nhiều lớp:

```text
Client → CDN/WAF → API gateway → reverse proxy → Spring Security
       → Controller → Service → Database / queue
```

Mỗi lớp có thể:
- Quyết định HTTP method có được phép không.
- Chuẩn hóa đường dẫn hoặc rewrite prefix.
- Cung cấp CORS response.
- Xử lý method override (nếu bật).
- Áp authentication/authorization.
- Tạo redirect/forward.

### 20.1. Một bài test cần tìm ra “method hiệu dụng”

Nếu client gửi POST nhưng middleware chuyển thành PATCH, người review cần biết:
1. Method nào gateway ghi nhận?
2. Method nào framework đưa tới route handler?
3. Policy authorization kiểm theo method nào?
4. Hành vi thực/side effect của operation là gì?
5. Liệu test harness đang quan sát cùng một request hay bị redirect?

Không kết luận có bypass chỉ vì một header override được phản xạ trong log. **Phải chứng minh request đạt tới thao tác ngoài quyền** trong môi trường thử nghiệm.

### 20.2. CORS preflight không phải permission grant

Nếu server trả:
```http
Access-Control-Allow-Methods: GET, POST, PATCH
```

thì không thể suy buyer được phép POST/PATCH trong nghiệp vụ. CORS là chính sách **giao tiếp cross-origin của browser**; API vẫn phải kiểm quyền trên request có danh tính thực. Test chức năng cần quyền riêng, không dựa vào preflight.

### 20.3. Kiểm route aliases và versioned APIs

Một endpoint quản trị có thể tồn tại đồng thời:
- `/api/v1/admin/reports`.
- `/api/v2/admin/reports`.
- `/internal/reports` qua gateway.
- `/reports/export` trong controller cũ.

Nếu chỉ một route được vá, route khác có thể còn sai chính sách. Phải lập inventory theo **chức năng** chứ không chỉ theo URL trong tài liệu hiện tại.

## 21. Side effect: xác minh từ chối bằng dữ liệu, không chỉ HTTP status

BFLA trên endpoint ghi có thể gây thay đổi dữ liệu **trước khi** lỗi được trả về. Ví dụ service ghi bản ghi rồi throw exception, client nhận 403/500 nhưng transaction hoặc event đã được commit.

### 21.1. Các bất biến cần kiểm

| Chức năng | Principal không có quyền | Bằng chứng phải kiểm |
| --- | --- | --- |
| Tạo user | Buyer không có `USER_ADMIN_CREATE` | Không có user mới trong DB |
| Xuất báo cáo | Support chỉ có `REPORT_READ` | Không tạo artifact/export job |
| Hủy đơn | Buyer không có `ORDER_CANCEL` | Trạng thái đơn không đổi, không gửi email |
| Xóa file | Principal thiếu `FILE_DELETE` | File/object vẫn tồn tại |
| Sửa role | User thiếu `ROLE_ASSIGN` | Role, audit event và token scope không đổi |
| Phê duyệt giao dịch | Người tạo không có quyền approve | Không có trạng thái phê duyệt hoặc event downstream |

Có thể cần **đọc lại DB/test fixture**, audit event hoặc queue snapshot để xác minh, không ghi ra dữ liệu thật. Với hệ thống bất đồng bộ, nên chờ theo điều kiện có giới hạn hoặc dùng test harness kiểm event theo correlation ID, tránh sleep vô hạn.

### 21.2. Tại sao không gửi DELETE để “thử nhanh”?

Nếu DELETE có hiệu lực, hậu quả có thể khó khôi phục. Kiểm thử có trách nhiệm cần một trong những điều kiện:
- Local database trong bộ nhớ.
- Staging sandbox chỉ chứa dữ liệu giả và snapshot có thể restore.
- Test fixture tạo/xóa theo job với quyền rõ.
- Một mock/service stub không gửi side effect ra ngoài.

Nếu không có điều kiện này, ưu tiên **code review, MockMvc/integration test hoặc test kế hoạch chưa thực thi**, ghi rõ coverage gap thay vì thử vào dữ liệu ngoài scope.

## 22. Mẫu hồ sơ triage BFLA

Một finding phải chứng minh không chỉ “role thấp gọi route” mà còn **chức năng bị gọi trái policy**.

```yaml
# Mẫu tài liệu triage; KHÔNG phải schema bắt buộc của ZAP.
finding:
  id: AUTHZ-FUNCTION-006
  category: broken-function-level-authorization
  primary_cwe: CWE-862
  operation: "POST /api/reports/export"
  principal_alias: "buyer-a-test"
  expected_permission: "REPORT_EXPORT"
  actual_permissions: ["ORDER_READ"]
  environment: "isolated-staging"
  deployment_revision: "record-real-commit-and-image"
  preconditions:
    - "valid buyer session"
    - "valid CSRF token if required"
    - "fake report data seeded"
  expected:
    response: "deny according to API contract"
    artifact_created: false
  observed:
    response: "record-after-execution"
    artifact_created: "record-after-execution"
  status: "not-yet-tested"
  evidence:
    - "redacted-request-and-response"
    - "test-artifact-state-or-audit-record"
  source_review:
    controller: "ReportController"
    service: "ReportService"
    policy: "authorization-rule-location"
  remediation:
    - "require REPORT_EXPORT at trusted function boundary"
    - "ensure every entrypoint uses the policy"
    - "add positive and negative regression tests"
```

Đây là hồ sơ mẫu; không tự ghi `confirmed` khi chưa có test hoặc code review đủ mạnh. Với finding thật, chỉ lưu **principal alias**, không lưu cookie, bearer token, mật khẩu hoặc dữ liệu báo cáo nhạy cảm.

### 22.1. Phân loại kết quả

| Kết quả | Điều kiện |
| --- | --- |
| **Confirmed** | Principal thiếu quyền thực thi thành công chức năng trái policy, có bằng chứng |
| **False positive** | Policy được thực thi đúng và alert đã hiểu sai đường gọi/role, có chứng cứ |
| **Inconclusive** | Thiếu tài khoản/fixture/CSRF/route hoặc chưa biết expected |
| **Not tested** | Chưa chạy phép kiểm; chỉ mới đưa vào kế hoạch |
| **Scanner coverage gap** | Scanner chưa đến đúng operation, user hoặc rule |
| **Fixed in code, not deployed** | Có patch/test nhưng bản staging/production chưa nhận bản sửa |

Không nên gọi finding false positive chỉ vì người gọi phải đăng nhập. **Tài khoản đăng nhập nhưng không có quyền chức năng** vẫn có thể thực hiện hành vi trái phép.

## 23. Phương pháp khắc phục bền vững

### 23.1. Lập danh mục quyền theo chức năng

Thay vì chỉ dùng các role chung chung, xác định permission rõ:
- `ORDER_READ`.
- `ORDER_CREATE`.
- `ORDER_UPDATE_ADDRESS`.
- `ORDER_CANCEL`.
- `ORDER_DELETE`.
- `REPORT_READ`.
- `REPORT_EXPORT`.
- `USER_ADMIN_CREATE`.

Các authority chỉ có ý nghĩa khi được cấp bởi identity/authorization system đáng tin; không nhận mảng quyền từ JSON body của client.

### 23.2. Chặn mặc định, cấp quyền tường minh

- Định nghĩa route–method policy và fallback `denyAll` cho operation ngoài danh sách.
- Đặt check ở ranh giới chức năng đáng tin cậy.
- Bảo vệ đường service/job khác khi dùng cùng chức năng.
- Tách quyền đọc, ghi, duyệt, xuất và xóa.
- Kiểm object/tenant/state ở lớp phù hợp.
- Không gộp role admin thành quyền vô hạn mặc định.

### 23.3. Không sửa bằng frontend-only

Ẩn nút, disable form, đổi route hay giấu URL không giải quyết lỗi backend. Server phải kiểm principal/authority trên request thực. Frontend chỉ phản ánh quyền để cải thiện trải nghiệm.

### 23.4. Không sửa chỉ bằng CORS, CSRF hoặc WAF

- **CORS:** điều kiện truy cập cross-origin trong browser, không là chính sách quyền nghiệp vụ.
- **CSRF:** bảo vệ request dùng credential tự động theo mô hình phù hợp, không tách role cho report export.
- **WAF:** có thể hỗ trợ nhưng không hiểu đầy đủ quyền theo tenant và nghiệp vụ.
- **Network ACL:** hạn chế bề mặt truy cập, không thay quyền đối với các user có thể vào network.

Những lớp này có thể hữu ích nhưng **không thay kiểm soát chức năng phía server**.

### 23.5. Đảm bảo tính nhất quán khi có nhiều phiên bản API

Một quyền `REPORT_EXPORT` phải được áp dụng cho mọi entrypoint dẫn tới hành động export, kể cả `/v1`, `/v2`, route admin, job hoặc GraphQL mutation tương ứng. Tạo test inventory để phát hiện route mới có chức năng cũ nhưng thiếu permission guard.

## 24. Kiểm thử BFLA trong các giao thức không chỉ HTTP REST

Bài tập trung HTTP method, nhưng cùng khái niệm cấp chức năng xuất hiện trong những giao thức khác.

### 24.1. GraphQL

Một endpoint HTTP `POST /graphql` có thể chứa nhiều **query và mutation**:
- Buyer được phép `getOrder` nhưng không `approveRefund`.
- Support có thể đọc một vài field nhưng không gọi mutation admin.
- Authorization phải xét operation/resolver và object, không chỉ POST được cho phép.

Đếm `POST /graphql` là một operation duy nhất sẽ **bỏ sót phân quyền theo chức năng GraphQL**.

### 24.2. WebSocket

HTTP handshake trả 101 chưa chứng minh principal được phép gửi message `admin.deleteUser` hoặc subscribe kênh tenant khác. Cần quyền theo **message/command/subscription** và danh tính được kiểm soát.

### 24.3. Queue consumer và scheduled jobs

Không có HTTP method, nhưng vẫn phải kiểm **service identity, scope và quyền gọi hành động**. DAST web có thể không chạm được các đường này; SAST và integration harness phù hợp hơn.

Những trường hợp trên minh họa giới hạn của ma trận HTTP: để kiểm BFLA đầy đủ, cần lấy **operation nghiệp vụ** làm đơn vị cơ bản.

## 25. Đưa kiểm thử phân quyền chức năng vào CI/CD

Một quy trình phù hợp module **DEVSECOPS_SAST_DAST** kết hợp cả kiểm tra tĩnh và động.

```mermaid
flowchart LR
    A["PR: route/method/service thay đổi"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Kiểm ma trận permission / route inventory"]
    C --> D["MockMvc / unit / integration: role×method"]
    D --> E["Build và deploy staging cô lập"]
    E --> F["ZAP/API tests có xác thực"]
    F --> G["Triage BFLA/BOLA, kiểm side effect"]
    G --> H["Fix + regression + release decision"]
```

### 25.1. Chọn test theo giai đoạn

| Giai đoạn | Phép kiểm | Lý do |
| --- | --- | --- |
| **PR** | SAST, method/route authorization tests, permission matrix review | Nhanh và có thể lặp |
| **Build/integration** | Spring context, JWT authority mapping, CSRF và role tests | Kiểm interceptor/filter chain thực |
| **Staging** | API tests với buyer/support/admin test và fixtures | Quan sát hành vi runtime/gateway |
| **Nightly/định kỳ** | Tổ hợp role×method mở rộng, route inventory diff | Phát hiện khoảng trống ngoài PR |
| **Trước release** | Review các chức năng ghi/xóa/export nhạy cảm trong sandbox | Đánh giá rủi ro còn lại |
| **Sau sự cố** | Thêm regression cho cùng chức năng ở mọi entrypoint | Ngăn tái diễn |

**Không cần active scan phá hoại trên mỗi PR.** Kiểm thử có kịch bản và mock/integration tests có thể chứng minh nhiều bất biến quyền an toàn hơn.

### 25.2. Pseudocode policy

```yaml
# Pseudocode nội bộ, KHÔNG phải YAML trực tiếp của ZAP/GitHub Actions.
authorization_validation:
  required_inventory:
    - routes_and_http_methods
    - function_to_permission_mapping
    - object_and_tenant_policy
    - state_changes_and_side_effects

  pull_request:
    run:
      - sast_route_method_review
      - unit_and_mockmvc_permission_tests
      - negative_authorization_regression
    require:
      - scanner_completed_expected_source_scope
      - critical_security_invariants_pass

  staging:
    target: "approved-isolated-staging"
    users: [buyer_a_test, support_a_test, admin_test]
    require:
      - valid_authentication_and_role_healthcheck
      - test_data_fixture_and_cleanup
      - correct_deployment_revision
    tests:
      - route_method_permission_matrix
      - read_only_zap_probes
      - approved_write_operation_tests
    safety:
      - limit_hosts_methods_and_request_rate
      - stop_on_unexpected_side_effect
      - redact_http_reports

  report:
    include:
      - operations_tested_by_method_and_role
      - confirmed_findings
      - false_positives_with_evidence
      - inconclusive_and_untested_cases
      - deployment_and_scanner_versions
```

Đây là thiết kế quy trình, **không phải cấu hình thực thi**. Phải ánh xạ thành CI jobs, test harness, ZAP Context/Automation Framework và rule cụ thể đang sử dụng.

### 25.3. Khi nào một security gate nên fail?

- **Regression thất bại:** principal thiếu quyền vẫn thực hiện được chức năng trong test.
- **Scanner job không đầy đủ:** tool không nạp rule, source/module bị bỏ qua hoặc API tests không xác thực được.
- **Deployment lệch:** SAST quét commit mới, DAST thử image cũ.
- **Chức năng nhạy cảm không có test:** cần xử lý rủi ro trước release theo policy.
- **Finding chưa được xác minh:** triage theo evidence; không mặc định mọi heuristic thành critical, cũng không bỏ qua.

Một pipeline không có finding nhưng **chưa kiểm các operation POST/PATCH/DELETE** không phải bằng chứng các thao tác ghi đã an toàn.

## 26. Các tình huống tự thực hành

### Tình huống A — UI ẩn nút nhưng API mở

Buyer không thấy nút “Tạo user”, nhưng backend `POST /api/admin/users` chỉ kiểm `authenticated()`.

**Phân tích:** Đây là nghi vấn BFLA. Xác định đúng policy, dùng test account thiếu quyền và test fixture để chứng minh server chặn thao tác; sửa authorization tại backend, không chỉ ẩn nút.

### Tình huống B — Quyền xem báo cáo bị dùng cho export

`GET /api/reports` yêu cầu `REPORT_READ`, còn `POST /api/reports/export` cũng dùng `REPORT_READ`.

**Phân tích:** Nếu chính sách cấp quyền xuất riêng, đây là sai logic authorization. Test support chỉ có READ bị chặn export, support được cấp EXPORT có thể xuất dữ liệu giả trong phạm vi.

### Tình huống C — DELETE trả 405

Buyer thử `DELETE /api/orders/A1` nhận 405; reviewer viết “authorization test passed”.

**Phân tích:** 405 gợi ý method không được hỗ trợ trên route được xử lý. Nó không chứng minh role policy đối với chức năng xóa nếu chức năng tồn tại ở route khác. Cần inventory những operation thực có tác dụng xóa/hủy, rồi test tại nơi đúng.

### Tình huống D — POST trả 403 vì CSRF

API dùng session cookie. Test buyer gửi `POST /api/reports/export` thiếu CSRF token và bị 403.

**Phân tích:** Cần thêm positive control với CSRF token hợp lệ, sau đó thử principal thiếu/đủ quyền. Không tắt CSRF hoặc coi CSRF 403 là kết quả cuối của BFLA.

### Tình huống E — GET được bảo vệ, HEAD trả metadata

API `GET /api/private/reports/R1` được bảo vệ, HEAD trả status hoặc kích thước file cho người không có quyền.

**Phân tích:** Kiểm framework có map HEAD→GET và policy có áp đúng. Nếu metadata ngoài quyền lộ theo threat model, cần bảo vệ HEAD tương ứng hoặc từ chối phương thức không được hỗ trợ.

### Tình huống F — Đường dẫn đổi qua gateway

Public route `/v2/admin/users` được gateway rewrite sang `/api/admin/users` nhưng security matcher backend chỉ bảo vệ một dạng path.

**Phân tích:** Xác minh đường handler và policy mà backend thực thấy; sửa matcher/route inventory và test cả qua gateway lẫn backend trong môi trường được phép.

### Tình huống G — Method override được bật

Một backend có middleware hỗ trợ chuyển POST thành PATCH. Gateway policy chỉ dựa vào method ban đầu.

**Phân tích:** Review cấu hình và thứ tự xử lý, chỉ thử với fixture sandbox. Đảm bảo authorization theo **operation hiệu dụng**, không nhầm các method giữa gateway/controller.

### Tình huống H — Admin role sai tiền tố

Token có authority `ADMIN`, code dùng `hasRole("ADMIN")` với quy tắc tiền tố mặc định; test admin bị 403.

**Phân tích:** Đây có thể là lỗi mapping role, không phải BFLA vượt quyền. Kiểm authorities thực, chính sách prefix và regression test; không đổi toàn bộ sang `permitAll` để sửa 403.

### Tình huống I — Service được gọi ngoài HTTP

Controller có `@PreAuthorize` trước khi export, nhưng message listener khác gọi `ReportService.export()` mà không kiểm quyền của service identity.

**Phân tích:** HTTP filter không bảo vệ đường queue. Đưa policy vào ranh giới service hoặc permission guard đáng tin, kiểm mọi entrypoint.

### Tình huống J — MockMvc pass nhưng JWT thật lỗi

Test dùng `@WithMockUser(authorities={"REPORT_EXPORT"})` pass. Trong runtime, JWT claim `scope` không map đúng authority.

**Phân tích:** Test mock principal chỉ chứng minh policy khi đã có authority. Cần integration test với token/authority converter thực của resource server.

### Tình huống K — Chặn PATCH nhưng PUT vẫn sửa được

API chính thức chỉ công bố PATCH để sửa địa chỉ, nhưng backend còn route PUT cũ cho phép cập nhật toàn entity với quyền thấp.

**Phân tích:** Cần inventory cả versioned/deprecated endpoints. Sửa hoặc vô hiệu hóa route cũ và kiểm field authorization; không chỉ vá PATCH mới.

### Tình huống L — Response 403 nhưng event đã được gửi

Một request từ buyer thiếu quyền gọi export nhận 403 sau khi worker job đã được tạo.

**Phân tích:** Authorization phải xảy ra trước side effect. Test cần kiểm queue/artifact cùng response; xử lý giao dịch và thứ tự kiểm soát.

### Tình huống M — GraphQL mutation qua POST

Endpoint `POST /graphql` cho phép mọi user đã đăng nhập, nhưng một mutation quản trị không có permission guard.

**Phân tích:** Phân quyền theo operation/resolver, không chỉ HTTP POST. Test quyền cho mutation cụ thể và object/tenant đi kèm.

### Tình huống N — ZAP không có cảnh báo BFLA

ZAP baseline chỉ crawl catalog, không login vào admin và không gửi POST.

**Phân tích:** Kết quả không có alert không nói gì về function-level authorization của admin POST. Cần authenticated scenarios và policy oracle.

### Tình huống O — Một “admin” không nên có mọi quyền

Admin tenant A được phép quản lý người dùng tenant A nhưng không được gọi chức năng phân phối báo cáo toàn hệ thống.

**Phân tích:** Phân quyền theo scope, tenant và quyền cụ thể, không mở toàn bộ bằng role chung. Test chức năng đúng phạm vi và bị từ chối ngoài phạm vi.

## 27. Checklist kiểm thử phân quyền cấp chức năng

### Trước khi kiểm thử

- [ ] Đã liệt kê **route × HTTP method**, kể cả versioned/alias/admin/export/bulk.
- [ ] Có ma trận chức năng–quyền từ người sở hữu nghiệp vụ.
- [ ] Phân biệt quyền chức năng, quyền object/tenant, quyền field và business-state.
- [ ] Biết phương thức đăng nhập và role/authority thực tế của từng tài khoản test.
- [ ] Có positive control cho từng chức năng nhạy cảm.
- [ ] Có negative control cho principal thiếu quyền.
- [ ] Có staging/local sandbox, dữ liệu giả, cơ chế reset và phạm vi được phê duyệt.
- [ ] Đã xác định nguy cơ side effect với POST/PUT/PATCH/DELETE.
- [ ] Biết gateway/path rewrite, CORS, CSRF và method override có ảnh hưởng hay không.

### Khi thực hiện

- [ ] Kiểm chính xác method đang gửi và handler đang được gọi.
- [ ] Không nhầm 401/302 login hoặc 403 CSRF với kết quả BFLA.
- [ ] Không nhầm 404/405 do route không tồn tại với authorization deny.
- [ ] Đã thử role thấp và role được phép, có session/identity đúng.
- [ ] Với chức năng ghi, có test **state không đổi khi bị từ chối**.
- [ ] Với HEAD/OPTIONS, có phân biệt metadata/preflight với quyền operation.
- [ ] Không tự gửi method override hoặc request xóa vào môi trường ngoài scope.
- [ ] Có log/trace đã làm sạch để giải thích gateway/filter/controller/service nào quyết định.
- [ ] Không lưu token/cookie/PII hoặc toàn bộ response nhạy cảm trong report.

### Sau khi sửa

- [ ] Policy thực thi ở ranh giới chức năng đáng tin, trước mọi side effect.
- [ ] Fallback từ chối operation chưa được khai báo.
- [ ] Quyền đọc, ghi, export, approve, delete được tách đúng policy.
- [ ] Mọi entrypoint của cùng chức năng đều dùng kiểm soát phù hợp.
- [ ] Spring method security/proxy và JWT authority mapping có test thực tế.
- [ ] Có regression tests cho method/role, object/tenant và field/state liên quan.
- [ ] Đã quét lại SAST đúng commit và kiểm staging chạy artifact đã sửa.
- [ ] Đã ghi confirmed/FP/inconclusive/coverage gap có bằng chứng.
- [ ] Môi trường đã cleanup, quyền/test credentials được thu hồi khi cần.

### Ghi nhớ

- **BFLA** là kiểm soát **ai được thực hiện chức năng**; **BOLA** là kiểm soát **ai được thao tác trên đối tượng cụ thể**. Cả hai có thể cùng tồn tại.
- **Cùng URL, khác HTTP method** có thể đòi quyền khác nhau. Đừng chỉ bảo vệ GET rồi quên POST/PATCH/DELETE/HEAD.
- **UI ẩn nút, CORS, CSRF và 405** không thay thế kiểm tra authorization chức năng tại server.
- **Spring Security filter chain và method security** đều phải được kiểm trong **đường gọi thực tế**, gồm matcher order, role mapping và self-invocation.
- **Positive + negative controls** và **quan sát side effect** quyết định chất lượng bằng chứng, không chỉ HTTP status.
- **ZAP/DAST** giúp gửi và quan sát request có xác thực trong phạm vi cho phép; **Semgrep/CodeQL** hỗ trợ tìm những đường code đáng review.
- **0 alerts không đồng nghĩa 0 BFLA** nếu scanner chưa đi tới operation/role cần kiểm.
- Một bài kiểm tốt phải **có quyền, có dữ liệu giả, có oracle, có giới hạn an toàn, có regression và báo cáo minh bạch phần chưa kiểm**.
