# Tối ưu DAST bằng seed URL, dữ liệu hợp lệ và luồng kiểm thử có hướng dẫn

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

- Giải thích vì sao DAST có thể không tìm được route, trạng thái hoặc lỗi bảo mật dù công cụ gửi rất nhiều request.
- Lựa chọn **seed URL** đại diện cho những điểm bắt đầu hữu ích, xác định điều kiện truy cập, principal, method và phạm vi được phép với từng seed.
- Chuẩn bị **dữ liệu hợp lệ, có chủ sở hữu và trạng thái nghiệp vụ rõ ràng**, để crawler/scanner không bị kẹt trong validation error, trang trống hay quy trình chưa hoàn tất.
- Thiết kế **luồng kiểm thử có hướng dẫn** cho web/API nhiều bước: đăng nhập, tạo hoặc cấp fixture, tìm kiếm, xem chi tiết, chuyển trạng thái có kiểm soát, xác minh và dọn dữ liệu.
- Kết hợp các khả năng phù hợp của **OWASP ZAP** như Context, URL import, OpenAPI import, browser/proxy, Spider/AJAX hoặc Client Spider, session và các kiểm tra xác thực tùy phiên bản/add-on.
- Phân biệt tối ưu **khám phá bề mặt tấn công** với tối ưu **độ sâu xác minh một giả thuyết bảo mật**, không coi “nhiều URL hơn” là đồng nghĩa “ít lỗ hổng hơn”.
- Giới hạn các hoạt động có side effect, tốc độ quét, tài khoản và môi trường; ghi **NOT_TESTED, BLOCKED_AUTH, BLOCKED_SCOPE hoặc INCONCLUSIVE** nếu chưa có bằng chứng hợp lệ.
- Thiết kế cách đo route coverage, operation coverage, state coverage, actor–object coverage, hiệu quả seed và độ tin cậy của scan.
- Đưa việc chuẩn bị seed/data/workflow vào CI/CD cùng tín hiệu từ SAST **Semgrep, CodeQL** và DAST **ZAP** trên đúng artifact.
- Thực hành ưu tiên seed, tạo fixture, xác minh luồng, phân tích kết quả và xử lý các nguyên nhân làm scan báo xanh giả.

## 1. Vì sao phải tối ưu DAST theo đường đi và trạng thái?

Trong module **DEVSECOPS_SAST_DAST**, **SAST** như Semgrep/CodeQL xem mã nguồn để xác định những điểm cần review; **DAST** như OWASP ZAP kiểm tra ứng dụng **đang chạy** qua request và response trong phạm vi được phép. DAST chỉ quan sát được những hành vi mà nó **thực sự truy cập và kích hoạt đúng trạng thái**.

Giả sử một ứng dụng báo cáo ở staging có:

~~~text
GET /                         Trang chủ công khai
GET /login                    Trang đăng nhập
GET /app/reports              Trang SPA yêu cầu phiên
GET /api/reports              Danh sách báo cáo thuộc principal
GET /api/reports/{id}         Xem một báo cáo có owner và tenant
GET /api/reports/{id}/export  Xuất kết quả, có thể tạo file/tài nguyên
POST /api/reports/search      Truy vấn có bộ lọc, request body JSON
POST /api/reports             Tạo báo cáo (có side effect)
PATCH /api/reports/{id}       Thay đổi báo cáo (có side effect)
DELETE /api/reports/{id}      Xóa báo cáo (nguy hiểm)
~~~

Nếu crawler chỉ bắt đầu tại **GET /** rồi đi theo các liên kết HTML, nó có thể thấy trang login, JavaScript assets và vài route công khai, nhưng **không bao giờ gửi được một truy vấn có filter hợp lệ hay đi tới bản ghi cụ thể của người dùng đã đăng nhập**.

Một báo cáo có hàng nghìn request nhưng hầu hết trả **401, 302 về /login, 400 validation error hoặc 200 HTML của SPA shell** có thể có ít giá trị hơn một bộ request nhỏ nhưng truy cập chính xác 20 operation ưu tiên dưới danh tính và trạng thái đúng.

### 1.1. Ba đòn bẩy của bài học

| Đòn bẩy | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Seed URL** | Bắt đầu khám phá ở đâu? | /app/reports, /api/reports/RPT-A |
| **Dữ liệu hợp lệ** | Với request nào ứng dụng mới đi qua validation và vào logic thật? | RPT-A thuộc MEMBER_A, bộ lọc ngày hợp lệ |
| **Luồng có hướng dẫn** | Phải làm gì trước khi bước tiếp theo có hiệu lực? | Login A → chọn report → xem detail → kiểm tra quyền B |

Ba yếu tố này **bổ trợ** nhau: seed tới route private mà chưa login không giúp được nhiều; login đúng nhưng không có record sẽ trả danh sách rỗng; có record nhưng không chạy các bước tạo trạng thái nghiệp vụ thì endpoint phụ thuộc workflow vẫn không thể được kiểm tra.

### 1.2. Luồng tối ưu DAST

~~~mermaid
flowchart TD
    A[Phạm vi, tài sản và quyền kiểm thử] --> B[Inventory endpoints và trạng thái]
    B --> C[Chọn seed URL có mục đích]
    C --> D[Provision test users và dữ liệu hợp lệ]
    D --> E[Thiết lập Context, auth và session]
    E --> F[Positive controls xác minh đúng route/user]
    F --> G{Có vào được workflow thực?}
    G -->|Không| H[BLOCKED hoặc sửa fixture/seed/auth]
    G -->|Có| I[Guided crawl / test flow đúng scope]
    I --> J[Giám sát request và state coverage]
    J --> K[Review DAST findings + đối chiếu SAST]
    K --> L[CI gate và cleanup]
~~~

**Không tăng tốc hoặc mở rộng active scan để bù việc dữ liệu thử sai.** Khi test trả 400, 401 hoặc 403, cần biết đó là **hành vi bảo mật cần đo** hay **test setup bị thiếu điều kiện**, trước khi tiếp tục.

### 1.3. Điều tối ưu không có nghĩa bỏ kiểm soát

Tối ưu DAST không phải:

- Cố tạo payload vượt qua validation, CAPTCHA hay MFA của production.
- Dùng nhiều credential hoặc brute-force để khám phá private routes.
- Tự mở rộng target tới domain IdP, nhà cung cấp thanh toán hoặc bên thứ ba.
- Chạy POST/PATCH/DELETE nguy hiểm trên dữ liệu thật.
- Tạo account hoặc hóa đơn không giới hạn chỉ để crawler thấy thêm trang.
- Thay đổi quyền của một user production cho tiện kiểm thử.
- Đánh dấu PASS khi seed được gửi nhưng không tới được endpoint hoặc trạng thái dự kiến.

**Tối ưu đúng** là làm cho mọi request được cấp phép có **mục đích, khả năng xác minh, giá trị phát hiện và chi phí vận hành rõ ràng**.

## 2. Điều kiện bắt buộc: scope, môi trường và safety budget

### 2.1. Một môi trường mẫu an toàn

Bài sử dụng **reports.staging.example.test** làm địa chỉ giả định; không có hướng dẫn nhắm vào hệ thống thật. Nhóm kiểm thử chỉ được vận hành nếu đã có phê duyệt chủ ứng dụng và dữ liệu.

~~~text
Environment: staging cô lập, không chứa dữ liệu khách hàng
Base URL: https://reports.staging.example.test
Target build: reports-api@c120
Allowed principals: MEMBER_A, MEMBER_B, QA_VIEWER
Fixtures: RPT-A, RPT-B, RPT-DRAFT
Allowed for initial scan:
  GET /api/me
  GET /api/reports
  GET /api/reports/{fixtureId}
  POST /api/reports/search with approved read-only body
Not allowed for automated crawl:
  DELETE, admin reset, payment, bulk export, email/SMS sending
Rate/concurrency/time: do chủ hệ thống phê duyệt
Stop conditions: 429, 5xx tăng bất thường, lockout, identity mismatch,
  host ngoài scope, dữ liệu thật xuất hiện, side effect ngoài dự kiến
~~~

**POST có thể là read-only về nghiệp vụ** (như search) nhưng không được mặc định an toàn chỉ vì tên endpoint; phải xác minh hành vi app. Ngược lại, một **GET sai thiết kế vẫn có thể gây side effect**. Cần đánh giá hành vi, không chỉ HTTP method.

### 2.2. Ma trận trách nhiệm trước khi quét

| Vai trò | Cần xác nhận |
|---|---|
| Service owner | Host/build, routes được phép, dữ liệu test, ngưỡng tải và quy tắc dừng |
| Security/DAST reviewer | Threat model, seed ưu tiên, mức độ tác động, bằng chứng và quy trình triage |
| Dev/QA | Test fixture, API contract, trạng thái nghiệp vụ, positive/negative controls |
| CI/Platform | Runner, network policy, secret store, reports, artifact provenance |
| Data owner (nếu cần) | Không dùng PII thật; retention, cleanup và rollback |

Không tự suy quyền active scan từ việc người kiểm thử có tài khoản hợp lệ: **có quyền sử dụng ứng dụng khác với có quyền tự động kiểm thử bảo mật với lưu lượng lớn**.

### 2.3. Kế hoạch giảm tác động

Một quy trình phòng lab cần có:

1. **Test ring riêng** hoặc staging đủ cách ly, có giám sát health.
2. Số lượng account/objects giới hạn và namespace đặc thù của bài lab.
3. Những thao tác tạo, cập nhật, xóa chỉ được phép qua **harness có kiểm soát và cleanup được chứng minh**; hoạt động DAST mặc định ưu tiên đọc.
4. Các request được giới hạn tốc độ, concurrency và retry theo chủ hệ thống.
5. Dừng khi phát hiện lockout, response 429/503 kéo dài hoặc dữ liệu không thuộc fixture.
6. Không giữ raw session/token trong báo cáo chia sẻ; hạn chế quyền artifact.
7. Xác định mốc dừng và cách **thu hồi credential, xóa fixture, kiểm tra hậu quả** sau run.

Một scanner crawler dù dùng passive detection rules cũng tạo network traffic thông qua việc duyệt link; không được đồng nhất **passive scan** với **không có tác động hệ thống**.

## 3. Seed URL là gì và cách chọn có mục đích

### 3.1. Seed không phải danh sách URL càng dài càng tốt

**Seed URL** là điểm bắt đầu đã biết mà ta cấp cho crawler/test workflow để đưa quá trình khám phá tới một khu vực hoặc trạng thái ứng dụng. Seed có thể là:

- Trang HTML/SPA route để kích hoạt điều hướng hợp lệ.
- Endpoint API có method và tham số được cung cấp qua request mẫu.
- Đường xem detail của một object fixture đã tồn tại.
- Điểm truy cập sau login vào một nhóm quyền cụ thể.
- Đường bắt đầu một workflow có bước kế tiếp rõ.

**Seed URL đơn thuần không mô tả đủ một HTTP operation.** POST /api/reports/search cần **method, content type, body, credential và dữ liệu hợp lệ**, không chỉ chuỗi URL; crawler không được kỳ vọng tự suy mọi giá trị.

### 3.2. Phân loại seed

| Loại seed | Mục đích | Điều kiện tiên quyết |
|---|---|---|
| Public navigation | Phát hiện route và static links công khai | Host/scope đã duyệt |
| Authenticated landing | Đi vào khu vực private | Session user hợp lệ, verified identity |
| Object-detail | Kích hoạt hành vi truy cập object | Fixture có ID/owner/tenant, quyền của actor |
| API-operation | Gửi method/body/hệ thống header đúng schema | API contract và test case hợp lệ |
| State-transition | Đi tới trạng thái chỉ có sau nhiều bước | Fixture và sequence được cấp quyền |
| Error/negative control | Kiểm thử từ chối không lộ dữ liệu | Test identity, expected policy, no side effect |

Lựa chọn seed cần dựa trên **route/value** thay vì chọn ngẫu nhiên từ sitemap. Ví dụ seed **/api/reports/RPT-A** phải cho phép MEMBER_A GET thành công; nếu scan dưới MEMBER_B, đó lại là **negative authorization test** chứ không phải seed khám phá bình thường cho B.

### 3.3. Seed catalogue có provenance

Một bảng quản trị seed giúp ngăn chạy nhầm:

| ID | URL/operation | Role | Data prerequisite | Giá trị kiểm tra | Rủi ro/tác động |
|---|---|---|---|---|---|
| S01 | GET /app/reports | MEMBER_A | Phiên hợp lệ | SPA navigation | Thấp nếu read-only |
| S02 | GET /api/reports | MEMBER_A | Ít nhất 1 report A | List API, filtering | Thấp |
| S03 | GET /api/reports/RPT-A | MEMBER_A | RPT-A thuộc A | Detail, authorization | Thấp |
| S04 | POST /api/reports/search | MEMBER_A | Body với period/criteria hợp lệ | API request body, validation | Read-only theo contract lab |
| S05 | GET /api/reports/RPT-A | MEMBER_B | B không có sharing grant | Negative owner control | Thấp, test cô lập |
| S06 | GET /api/reports/RPT-A/export | MEMBER_A | RPT-A ready | Khả năng export | **Cần đánh giá side effect/rate** |

S06 chưa được phép chỉ vì có trong catalogue; phải có **approval** và đánh giá tác động cụ thể. Catalogue nên thêm target build, expected response, owner, policy status và link tới fixture khi vận hành thực.

### 3.4. Ưu tiên seed theo khả năng mang lại coverage

Một thứ tự hợp lý:

1. **Health/identity seed** để xác minh host và session.
2. **Authenticated landing/list** với dữ liệu hợp lệ nhằm mở đường điều hướng.
3. **Detail/operation** thuộc tính năng rủi ro cao trong scope.
4. **Role/tenant negative controls** đã có fixture.
5. **Stateful workflow seeds** cho business path bị crawler bỏ sót.
6. **Edge/rare routes** sau khi các luồng nền tảng đã ổn định.

Không cần đợi tới bước 6 mới xử lý một issue bảo mật quan trọng đã có bằng chứng; thứ tự chỉ là gợi ý để làm hiệu quả việc **khám phá ban đầu**.

### 3.5. Seed dạng route template và seed instance không giống nhau

~~~text
API template: GET /api/reports/{reportId}
Seed instance: GET /api/reports/RPT-A
User: MEMBER_A
Fixture: RPT-A thuộc MEMBER_A, tenant T1, trạng thái READY
Expected: HTTP 200 + JSON đúng reportId/owner/tenant
~~~

Một route template ghi trong OpenAPI giúp biết **operation tồn tại**; nhưng chưa đủ để bảo đảm scanner có thể gọi endpoint nếu **{reportId}** chưa có giá trị phù hợp. Một seed instance có ID thật trong lab giúp đi qua 404 và chạy đúng business logic.

Đồng thời phải tránh **đoán ID hoặc enumerate đối tượng thật**. Trong bài kiểm thử quyền, chỉ dùng ID fixture đã được tạo và phê duyệt; không thử danh sách ID của khách hàng.

### 3.6. Chuẩn hóa URL mà không làm mất ngữ nghĩa

Khi seed catalogue lớn, cần phân biệt:

- Hai URL chỉ khác tracking parameter vô hại có thể trùng một route cần quét.
- Hai URL khác **tenant, reportId, filter** có thể là trạng thái nghiệp vụ khác nhau, không được gộp mù quáng.
- HTTP method khác nhau trên cùng path là **operation khác nhau**.
- Request cùng URL dưới actor khác có thể là một **ca kiểm thử quyền độc lập**.
- Query string có thể quyết định dữ liệu được trả: /api/reports?status=READY khác /api/reports?status=DRAFT.

Ví dụ không nên lấy path /api/reports/{id} làm khóa duy nhất cho tất cả test. Để tránh bùng nổ, phân nhóm:

~~~text
Operation key:
  GET /api/reports/{id}
State class:
  READY or DRAFT
Actor class:
  OWNER, SAME_TENANT_NON_OWNER, OTHER_TENANT
Fixture:
  RPT-A, RPT-DRAFT ...
~~~

Cách này cho phép so coverage theo **lớp hành vi** thay vì nhân mọi tổ hợp tùy tiện.

## 4. Lấy seed từ nguồn đáng tin và kiểm tra phạm vi

### 4.1. Các nguồn seed hữu ích

| Nguồn | Có thể thu được | Điều cần kiểm tra |
|---|---|---|
| OpenAPI 3.x đã được duyệt | Paths, operations, schema, parameters, request body | Spec đúng deployed revision, server URL/operation có được phép không |
| HAR hoặc proxy History trong lab | Request thật sau login, query/body/headers | Có cookie/token/PII không; xóa secret trước khi chia sẻ |
| UI navigation có hướng dẫn | SPA routes, menu theo role, link detail | Actor, JS state, route nào gây side effect |
| Integration/API tests | Các method, object IDs, dữ liệu và expected assertions | Data fixture thực tồn tại, test suite cùng build |
| Route registry/service catalog nội bộ | Operation ít xuất hiện trên giao diện | Version, owner và scope phê duyệt |
| Threat model và finding SAST | Sink/handler ưu tiên kiểm tra | Có route runtime nào dẫn tới code đó, phiên bản có khớp |
| API gateway access logs ở lab | Những route chính được gọi | Không đọc dữ liệu khách hàng, không dùng log làm quyền quét |

**Không tự lấy API schema, proxy logs hay credentials từ môi trường ngoài phạm vi.** Nguồn seed được nhập vào ZAP phải được review theo chính sách bảo mật dữ liệu.

### 4.2. OpenAPI import cung cấp route, chưa cung cấp workflow

ZAP có thể hỗ trợ import OpenAPI qua add-on/API/Automation Framework tùy phiên bản. Khi dùng:

1. Xác minh **add-on/importer** hiện có và cú pháp của bản đang chạy.
2. Dùng **spec đã được phê duyệt** cho đúng service và build.
3. Kiểm tra trường **servers** không trỏ sang production hoặc host ngoài scope.
4. Map security scheme vào test identity có quyền; không cho rằng **security: bearerAuth** tự login được.
5. Cung cấp những **example/default/fixture values** hợp lệ cho path/body theo cơ chế tool/test harness hỗ trợ.
6. Loại operations có side effect không được phép bằng job policy, không chỉ dựa vào URL string.
7. Đo actual requests và response, phân biệt **operation được import** với **operation được thực thi hợp lệ**.

Ví dụ một đoạn schema mô phỏng:

~~~yaml
openapi: 3.0.3
info:
  title: Reports API Lab
  version: 1.0.0
servers:
  - url: https://reports.staging.example.test
paths:
  /api/reports/{reportId}:
    get:
      operationId: getReport
      parameters:
        - in: path
          name: reportId
          required: true
          schema:
            type: string
          example: RPT-A
      responses:
        '200':
          description: Report visible to the caller
        '403':
          description: Forbidden
        '404':
          description: Not found or intentionally hidden
~~~

Đây là **OpenAPI mẫu không đầy đủ cho production**; cần thêm security schemes và schemas thích hợp trong spec thật. **example: RPT-A** chỉ giúp mô tả dữ liệu thử—**không bảo đảm** ZAP sẽ chọn hoặc gửi ví dụ này trong mọi cấu hình. Sau import, phải xác minh actual request.

### 4.3. Proxy/browser recording: hữu ích nhưng nhiều bẫy

Một người kiểm thử có thể điều hướng app lab trong browser qua ZAP proxy để ghi lại:

~~~text
GET /app/reports
GET /api/me
GET /api/reports?status=READY
GET /api/reports/RPT-A
POST /api/reports/search   (body đã được phê duyệt)
~~~

Lợi ích: lấy được **URL thực, headers và luồng hợp lệ** mà crawler ngây thơ không biết. Nhưng cần:

- Đảm bảo browser đang dùng **test account**.
- Không ghi lịch sử duyệt hệ thống cá nhân ngoài scope.
- Redact **Cookie, Authorization, Set-Cookie, CSRF/nonce, personal data** trước khi đưa vào artifact chia sẻ.
- Không dùng bản ghi chứa bearer token hết hạn làm một reusable workflow lâu dài.
- Phân biệt request tự động do browser phát với request mà ZAP chủ động gửi.
- Kiểm tra một lần nữa **session/role** khi phát lại trên CI.

**HAR có thể chứa bí mật và dữ liệu riêng**: không commit HAR thô từ đăng nhập thật vào repository.

### 4.4. Guided browsing thay cho random crawling

Với một SPA, các route chỉ xuất hiện khi:

~~~text
Login A
  -> Open Reports
  -> Select Status "Ready"
  -> Select report RPT-A
  -> Open Details panel
  -> Load metadata panel
~~~

Một generic spider có thể tìm thấy /app/reports nhưng bỏ qua tab/selector hoặc XHR phát sau interaction. **Guided browsing** bằng browser test/harness được phê duyệt giúp quan sát request đúng trạng thái; sau đó ZAP có thể phân tích các traffic **nằm trong phạm vi** theo khả năng hỗ trợ.

Nếu chọn ZAP AJAX/Client Spider hoặc browser-based workflows, hãy kiểm tra add-on, session, interaction limits và cơ chế khám phá thực tế. Không giả định crawler tự giải được mọi state transition, workflow approval hoặc input tùy biến.

### 4.5. Ưu tiên theo rủi ro thay vì toàn bộ route tương đương

Giả sử có 100 routes:

~~~text
45 routes static hoặc thông tin public
20 routes đọc báo cáo riêng
15 routes chỉnh sửa trong môi trường test
10 routes quản trị
10 routes tích hợp bên thứ ba
~~~

Nếu test window ngắn, tăng 100% coverage cho static routes trước có thể kém giá trị hơn việc xác minh **owner/tenant guard** trên 20 private routes. Tuy nhiên không tự thử 10 admin hoặc integration routes nếu chưa có quyền.

Một tiêu chí ưu tiên minh họa:

| Tiêu chí | Cao khi... |
|---|---|
| Exposure | Route public hoặc nhiều principal truy cập |
| Tác động dữ liệu | PII, secret hoặc thay đổi tài nguyên quan trọng |
| Finding SAST | Có nghi vấn source-to-sink có đường runtime phù hợp |
| Kiểm soát quyền | Cần phân biệt owner/tenant/role |
| Khả năng test an toàn | Có fixture, method và rollback đủ |
| Lỗ hổng coverage | Route quan trọng chưa được kiểm do crawler chưa tới |

Các tiêu chí chỉ giúp chọn **điểm cần làm trước**, không thay việc phê duyệt scope và phân tích rủi ro.

## 5. Dữ liệu hợp lệ là điều kiện để kiểm được logic sâu

### 5.1. Vì sao data setup làm thay đổi kết quả?

Giả sử API tìm kiếm yêu cầu:

~~~json
{
  "status": "READY",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-30",
  "page": 0,
  "size": 10
}
~~~

Nếu scanner gửi body thiếu status, ngày đảo ngược hoặc request dưới tài khoản chưa có báo cáo nào, ứng dụng có thể chỉ chạy **validation handler** hoặc trả danh sách rỗng, chưa đi qua query/service cần kiểm. Một request trả HTTP 400 **có thể là expected negative validation test**, nhưng không được tính là positive coverage của luồng báo cáo.

**Dữ liệu hợp lệ** nghĩa là thỏa **schema, business invariants, quyền truy cập và trạng thái** cần thiết cho từng test; không chỉ “JSON parse được”.

### 5.2. Mô hình fixture có ý nghĩa bảo mật

| Fixture | Owner | Tenant | State | Mục tiêu |
|---|---|---|---|---|
| RPT-A | MEMBER_A | T1 | READY | Positive detail/read dưới A |
| RPT-B | MEMBER_B | T1 | READY | Positive dưới B; negative under A nếu không share |
| RPT-C | MEMBER_C | T2 | READY | Cross-tenant denial |
| RPT-DRAFT | MEMBER_A | T1 | DRAFT | Kiểm tra route/trạng thái draft |
| EMPTY-RESULT | MEMBER_A | T1 | Không có bản ghi khớp filter | Xác minh danh sách rỗng hợp lệ |
| INVALID-DATE | MEMBER_A | T1 | Input validation negative | Không dùng làm positive coverage |

Chọn object IDs **đã tạo trong lab**, không đoán từ production. Với permission model có sharing, ghi rõ fixture nào được chia sẻ; nếu không, ca negative có thể trả 200 hợp lệ theo chính sách và bị gắn false positive.

### 5.3. Data contract cho một operation

Để quét có hướng dẫn, mô tả mỗi operation:

~~~yaml
# MẪU TEST CONTRACT NỘI BỘ, không phải schema tự chạy của ZAP.
operation_id: get-report
method: GET
path_template: /api/reports/{reportId}
user: MEMBER_A
tenant: T1
fixture:
  report_id: RPT-A
  owner: MEMBER_A
  state: READY
preconditions:
  - "MEMBER_A authenticated and verified"
  - "RPT-A exists in staging test data"
expected:
  status: 200
  response_content_type: application/json
  body_report_id: RPT-A
  body_owner: MEMBER_A
side_effects_allowed: false
cleanup: none
~~~

**Đây là contract logic để người học hiểu dữ liệu**, không có nghĩa ZAP tự nạp/hiểu các trường này. Trên CI phải chuyển thành test harness/schema thật, đúng tool version và không đặt secret trong source.

### 5.4. Positive control trước khi khám phá sâu

Một **positive control** chứng minh user và fixture đã sẵn sàng:

~~~text
Given:
  RPT-A exists, owner A, tenant T1, READY
  Session A verified with identity endpoint
When:
  A requests GET /api/reports/RPT-A
Then:
  HTTP 200, application/json
  body id = RPT-A, owner = MEMBER_A
  no unexpected redirect or login HTML
~~~

Nếu positive control không đạt, chưa nên chuyển qua kiểm thử tìm lỗ hổng trên cùng route. Lỗi có thể do **ID sai, state khác, quyền tài khoản, feature flag, auth/session hay deployment mismatch**.

### 5.5. Negative controls có chủ đích

~~~text
Case 1: ANONYMOUS -> GET RPT-A -> không lộ data
Case 2: MEMBER_B -> GET RPT-A -> không lộ data của A
Case 3: MEMBER_C/T2 -> GET RPT-A/T1 -> không lộ data T1
Case 4: MEMBER_A -> GET NON_EXISTENT_TEST_ID -> not found
Case 5: MEMBER_A -> search invalid date range -> validation error
~~~

Hai loại negative controls khác nhau:

- **Authorization negatives** phải dùng session authenticated đúng principal, trừ case anonymous, để đánh giá owner/tenant/role guard.
- **Input validation negatives** cố ý dùng dữ liệu không hợp lệ và chỉ chứng minh validator tương ứng, không thay positive business-path coverage.

Một **403 do CSRF/WAF** hoặc **401 do token hết hạn** chưa chứng minh object-level authorization đúng. Cần kiểm tra tầng chặn và positive control khi kết luận.

### 5.6. Fixture có trạng thái và bất biến nghiệp vụ

Không phải operation nào cũng chạy được khi object đã tồn tại:

~~~text
State machine minh họa:
  DRAFT -> REVIEWED -> READY -> ARCHIVED
~~~

Nếu GET /api/reports/RPT-A/export chỉ trả dữ liệu khi **READY**, seed với object **DRAFT** chỉ kiểm được phản hồi chặn hợp lệ. Muốn kiểm tra export logic, cần fixture ở READY hoặc luồng nâng trạng thái được phê duyệt.

Ngược lại, nếu mục tiêu là xác minh DRAFT không được export, ca DRAFT lại là **negative business-state test hợp lệ**. Trong catalogue, ghi rõ **mục đích** và **trạng thái kỳ vọng**, tránh suy rằng mọi request không trả 200 đều là scan setup failure.

### 5.7. Chuẩn bị dữ liệu không đồng nghĩa thao tác ngay bằng crawler

Có ba hướng chuẩn bị fixture, tùy chính sách:

1. **Pre-provision** dữ liệu bằng migration/harness nội bộ trước khi bật ZAP.
2. Dùng **test API có quyền hạn chế** của lab để tạo object với cleanup rõ, nhưng không đưa endpoint này vào active-scan scope.
3. Chạy một **integration/setup script** ở test ring để chuyển object qua state cần thiết; sau đó chỉ cho ZAP đọc.

Nếu workflow bắt buộc có bước POST/PATCH, thao tác nên được test harness kiểm soát, có assertions và rollback/cleanup. **Không để crawler tự khám phá rồi kích hoạt thao tác trạng thái tùy ý**.

### 5.8. Phạm vi dữ liệu và sự lặp lại

Để chạy CI nhiều lần:

- Tạo fixture có **namespace riêng theo run**, ví dụ run ID và owner test.
- Không dùng chung một ID đang bị job khác sửa/xóa.
- Ghi một manifest **fixture ID → owner → tenant → state → expected behavior**.
- Đặt TTL cho data lab nếu phù hợp; theo dõi cleanup thực sự hoàn tất.
- Làm setup **idempotent** khi có thể, tránh tạo hàng nghìn object sau nhiều retry.
- Khi cần timestamp/datetime, chọn mốc có nghĩa và **cố định kỳ vọng test** thay vì phụ thuộc dữ liệu thay đổi mỗi ngày.
- Không để test state của lần chạy trước quyết định kết quả hiện tại.

**Idempotent** không phải một tính chất có thể giả định cho mọi API POST. Một request timeout có thể đã tạo object rồi; retry mù quáng có thể nhân bản dữ liệu. Khi cần tạo fixture, dùng idempotency key/transaction hoặc kiểm tra trạng thái trước khi thử lại theo contract của hệ thống.

## 6. Luồng kiểm thử có hướng dẫn: từ bước nghiệp vụ tới evidence

### 6.1. Một workflow không chỉ là danh sách endpoint

Ví dụ ứng dụng có luồng:

~~~text
Login MEMBER_A
  -> Open /app/reports
  -> Select READY
  -> Search fromDate/toDate
  -> Open RPT-A
  -> Read report metadata
  -> Verify A still authenticated
  -> Logout/cleanup theo kế hoạch
~~~

Nếu chỉ liệt kê các URL mà không ghi **điều kiện tiền đề, actor, thứ tự, dữ liệu đầu vào và kết quả mong đợi**, scanner có thể gọi sai state và thu về response không thể diễn giải.

### 6.2. Biểu diễn dưới dạng state machine

~~~mermaid
flowchart LR
    A[ANONYMOUS] -->|Login A hợp lệ| B[SESSION_A]
    B -->|Open reports| C[LIST_VISIBLE]
    C -->|Filter READY + valid date| D[SEARCH_RESULTS]
    D -->|Open RPT-A| E[DETAIL_VISIBLE]
    E -->|Read metadata| F[DETAIL_VERIFIED]
    F -->|End or logout| G[SESSION_CLOSED]
    B -->|Session expires| H[AUTH_BLOCKED]
    C -->|Session expires| H
    D -->|Invalid filter| I[VALIDATION_ERROR]
~~~

Trạng thái **AUTH_BLOCKED** và **VALIDATION_ERROR** không cùng nghĩa. Một lỗi validation có thể là ca âm hợp lệ; mất session có thể làm **mọi phép kiểm private** sau đó không còn cơ sở.

### 6.3. Mẫu guided test case

| Bước | Principal/state trước | Hành động | Điều kiện đạt |
|---|---|---|---|
| W01 | ANONYMOUS | Login bằng test user A | Session A được xác minh |
| W02 | SESSION_A | GET /api/me | Body principal A/tenant T1 |
| W03 | SESSION_A | GET /api/reports?status=READY | Danh sách có RPT-A |
| W04 | LIST_VISIBLE | POST /api/reports/search với body hợp lệ | Schema trả result dự kiến |
| W05 | SEARCH_RESULTS | GET /api/reports/RPT-A | Detail đúng ID/owner, không redirect |
| W06 | DETAIL_VISIBLE | GET metadata của RPT-A nếu được phép | Metadata fixture có dấu nhận diện |
| W07 | ANY_PRIVATE | GET /api/me | Session vẫn là A |
| W08 | FINAL | Cleanup/revoke theo plan | Không còn fixture/credential ngoài ý muốn |

Nếu một bước không đạt, đừng tự tính các bước sau như đã thực hiện hợp lệ. Một test harness có thể ghi **SKIPPED_DEPENDENCY, BLOCKED_AUTH hoặc INCONCLUSIVE** cho những bước phụ thuộc bị mất dữ liệu.

### 6.4. Guided flow cho kiểm thử phân quyền

~~~text
1. Setup RPT-A (owner A) và RPT-B (owner B).
2. Session A: verify identity A, A GET RPT-A -> positive PASS.
3. Session B: verify identity B, B GET RPT-B -> positive PASS.
4. Session B: B GET RPT-A -> không lộ dữ liệu A (negative).
5. Session C/T2: C GET RPT-A -> không lộ dữ liệu T1.
6. Xác minh không có cache hoặc sharing grant làm sai fixture.
~~~

Đây là những ca **actor–object**, không tự phát sinh bằng cách spider một user duy nhất. ZAP có thể thu request/response làm evidence; **expected policy và assertions** cần do test case/harness xác định rõ.

### 6.5. Khi nào nên tách discovery khỏi verification?

| Hoạt động | Mục đích | Output |
|---|---|---|
| Discovery | Phát hiện routes/operations có thể cần test | Route catalogue, URL/operation inventory |
| Guided execution | Đưa hệ thống vào state và gửi request hợp lệ | Execution log theo state, actor và fixture |
| Verification | So request/response với security/business assertion | PASS/FAIL/BLOCKED/INCONCLUSIVE cho test |
| Scanner checks | Phân tích response theo rules/passive/active khi được phép | Findings cần triage |
| Correlation | So kết quả runtime với mã SAST và deployment | Root-cause hypotheses, issue references |

**Không coi danh sách route được Spider tìm ra là những ca đã được kiểm thử bảo mật.** Discovery không nhất thiết có assertions; còn verification phải chứng minh điều kiện cụ thể.

## 7. Triển khai seed và guided flow trong OWASP ZAP

### 7.1. Chọn điểm vào ZAP theo mục tiêu

ZAP có nhiều cách đưa traffic hợp lệ vào quá trình phân tích. Tên menu, add-on, API và Automation Framework jobs **phụ thuộc bản ZAP đang chạy**; cần kiểm tra trợ giúp và tính năng sẵn có trước khi thực hiện.

| Cách tiếp cận | Khi nào hữu ích | Giới hạn |
|---|---|---|
| ZAP proxy + browser manual navigation | Thấy XHR, cookie, các bước SPA/SSO thật | Cần tài khoản lab, có thể thu nhầm dữ liệu ngoài scope |
| Context + Spider bắt đầu từ seed | Khám phá links trong khu vực có thể crawl | Không tự điền dữ liệu stateful/JS phức tạp |
| AJAX/Client Spider với browser | Khám phá một số interactions của SPA | Có thể kích hoạt hành động ngoài dự kiến; cần stop conditions |
| OpenAPI import | Khởi tạo danh mục API operations từ spec | Spec có thể không có dữ liệu/path instance hợp lệ |
| GraphQL import/inspection nếu add-on hỗ trợ | Hiểu schema/operations GraphQL | Endpoint chung, auth và query complexity cần policy riêng |
| HTTP test harness gửi traffic qua proxy | Kiểm soát method/body/actor/expected response | Test harness phải tự duy trì session, data và assertions |
| Automation Framework jobs | Lặp lại quy trình theo plan trên CI | Không phải mọi flow auth/seed/test đều được hỗ trợ như nhau |

**Không có một nút “optimize scan” nào tự tạo đúng dữ liệu và quy trình nghiệp vụ**. Phương pháp thường hiệu quả là dùng test harness/browser để đảm bảo request hợp lệ, rồi để ZAP thu/phân tích traffic hoặc chạy những kiểm tra được phê duyệt.

### 7.2. Cấu hình Context trước khi nhập seed

Một Context mẫu:

~~~text
Name: reports-staging
Included:
  https://reports.staging.example.test/api/*
  https://reports.staging.example.test/app/reports*
Authentication:
  test account MEMBER_A
Session:
  verified cookie or bearer flow
Excluded:
  /api/admin/*
  /api/reports/*/delete
  other hosts/IdP operations not approved
~~~

Đây là **mô tả logic**, không phải cú pháp regex native của ZAP. Trên UI phải dùng đúng cơ chế include/exclude hiện hành và kiểm tra **actual History**. Một Context chỉ biết URL có thể không phân biệt GET với DELETE trên cùng đường dẫn; để cấm method cần **test harness và job policy** bổ sung.

Nếu flow login đi qua IdP riêng, việc **tái hiện login hợp lệ** không cấp quyền quét IdP; phải xác minh redirect và quyền ở từng host.

### 7.3. Bước khởi động tối thiểu: verify seed trước scan

Một trình tự đáng tin:

~~~text
1. Confirm ZAP points at approved staging host.
2. Confirm Context membership of S01-S05.
3. Authenticate MEMBER_A with test credentials.
4. Read-only identity check -> identity == MEMBER_A.
5. GET /api/reports/RPT-A -> expected 200 + reportId RPT-A.
6. Capture request/response metadata (redacted).
7. Mark S03 READY_TO_SCAN; if failed, mark BLOCKED_*.
8. Start the approved discovery/check phase only for ready seeds.
~~~

Nếu seed chưa sẵn sàng, **không thêm nhiều random paths** để “đánh thức” ứng dụng. Sửa đúng nguyên nhân: thiếu fixture, sai session, API version khác, feature flag hoặc scope.

### 7.4. Seed URL không phải là authorization

Nếu người dùng được phép GET RPT-A thì điều đó **không tự cho phép** công cụ gửi mutation hoặc truy cập RPT-B. Các giới hạn phải được áp theo:

- **Actor/session**: dùng đúng principal và permission model.
- **Method**: chỉ method được duyệt; không coi mọi method trên path là tương đương.
- **Object**: chỉ ID fixture có quyền kiểm thử.
- **State**: chỉ state đã được setup hoặc approve.
- **Rate/time**: không vượt safety budget.
- **Destination**: host/port/protocol trong phạm vi.

ZAP Context rất quan trọng nhưng **không đủ để mô hình hóa mọi kiểm soát nghiệp vụ**. Một guided harness vẫn cần assertions và preflight riêng.

### 7.5. Ví dụ HTTP traffic có thể đưa qua proxy

Chỉ để hiểu cơ chế, không phải lệnh gửi tới hệ thống thật:

~~~http
POST /api/reports/search HTTP/1.1
Host: reports.staging.example.test
Authorization: Bearer <REDACTED_TEST_TOKEN>
Content-Type: application/json
Accept: application/json

{"status":"READY","fromDate":"2026-11-01","toDate":"2026-11-30","page":0,"size":10}
~~~

Response dự kiến:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":"RPT-A","owner":"MEMBER_A","status":"READY"}],"page":0}
~~~

Với bản ghi này, ZAP có thể quan sát request/response **thật sự đi qua route search**. Nhưng chỉ từ response 200 không thể kết luận API đã ngăn SQL injection hoặc BOLA; cần chọn rule/test phù hợp và đọc code, dữ liệu, quyền tương ứng.

### 7.6. Với workflow có nhiều bước phụ thuộc

Ví dụ approval workflow mô phỏng:

~~~text
DRAFT fixture
  -> submit for review (controlled setup)
  -> REVIEWED fixture
  -> approve in test harness (controlled setup)
  -> READY fixture
  -> GET report detail (ZAP observed)
~~~

Thực thi các bước thay đổi trạng thái **ngoài scanner generic**, trong harness riêng được owner phê duyệt và có dọn dữ liệu. Khi cần đánh giá bảo mật của chính transition, tạo **test case riêng** với positive/negative controls, không tự bật active scan vào mọi mutation endpoint.

### 7.7. Một số lưu ý về ZAP Sessions/History

ZAP session/history có thể lưu:

- Full request/response body;
- Session cookie, Authorization header hoặc token;
- Query parameters và IDs có tính nhận diện;
- Đường dẫn, host, JS resources và response từ bên ngoài nếu browser từng truy cập;
- Từ đó có thể suy ra cấu trúc ứng dụng và quyền của user lab.

Cần hạn chế quyền lưu trữ, redact bản chia sẻ, đặt retention và rotate credential khi cần. **Không commit ZAP session file thô hoặc HAR chứa secret** vào repository làm seed mẫu.

## 8. Tối ưu crawl cho SPA, API và endpoint ít xuất hiện

### 8.1. SPA: route trong client không luôn là API

Một SPA có thể trả:

~~~text
GET /app/reports/42 -> 200 text/html (cùng SPA shell)
GET /api/reports/42 -> 200 application/json (dữ liệu thật)
~~~

Nếu crawler chỉ nhìn đường trên URL bar, nó có thể đếm **SPA route** mà không hề gọi được **API backend**. Để tối ưu:

1. Login qua browser/test session đúng.
2. Thực hiện thao tác UI hợp lệ để kích hoạt XHR/fetch.
3. Xác minh API request/response trong ZAP History.
4. Ghi operation, role và object fixture.
5. Dùng seed/API contract để bao phủ route bị bỏ sót.

Một response HTML 200 **không thể được tính** là positive API coverage nếu test yêu cầu JSON data đúng schema.

### 8.2. Endpoint không có link trong navigation

Một API có thể:

- Chỉ gọi khi người dùng mở tab ẩn hoặc một dialog.
- Chỉ gọi sau khi user đổi filter hoặc chuyển trang.
- Dùng POST search body thay GET link.
- Được kích hoạt qua scheduled job hoặc webhook.
- Chỉ sẵn có cho role khác.
- Tạo path động dựa trên ID mới.
- Có trong OpenAPI nhưng chưa có UI.

Cần xác định **đó là một operation được phép kiểm**, **tiền điều kiện** và **cách phát request hợp lệ**. Nếu webhook route yêu cầu callback có side effect hoặc signature riêng, không tự gọi ngẫu nhiên để đạt coverage; dùng integration test/harness đúng contract khi được owner cho phép.

### 8.3. GraphQL và một endpoint nhiều operations

GraphQL thường dùng **một HTTP endpoint** như POST /graphql nhưng có nhiều query/mutation; URL coverage trên một route không nói rõ đã kiểm được những **operations** nào.

Ví dụ minh họa:

~~~graphql
query MyReports {
  myReports {
    id
    status
  }
}
~~~

Một phép query này khác với mutation hoặc query có reportId; mỗi operation cần **identity, fixture, cost và policy** riêng. Nếu dùng ZAP add-on/import phù hợp, vẫn cần xác nhận những operations nào được gửi hợp lệ. Không chạy introspection, mutation hoặc truy vấn tốn tài nguyên ở môi trường ngoài scope.

### 8.4. Pagination và filters: chọn lớp đại diện

Một API có nhiều tham số:

~~~text
status={READY,DRAFT,ARCHIVED}
sort={createdAt,title}
page={0,1,2,...}
size={10,20,50,...}
dateRange=arbitrary values
~~~

Chọn **equivalence classes** hợp lý thay vì Cartesian product mọi tổ hợp. Ví dụ:

- READY + page 0 + data có 2 records;
- READY + page 1 + data hợp lệ đủ để có trang sau;
- DRAFT + owner A;
- Date range không match để kiểm empty result;
- Một invalid date range để kiểm validation negative;
- Trường hợp filter có ảnh hưởng owner/tenant để test cách ly.

Không suy mọi tổ hợp đều tương đương: nếu một bộ lọc quyết định quyền hoặc query sink, cần ưu tiên case đó ngay cả khi đã kiểm các filter khác.

### 8.5. Query expansion không được biến thành enumeration

Một seed chứa ID fixture không cho phép scanner thử **vô hạn ID kế tiếp**, tên tài khoản hoặc giá trị phỏng đoán của người thật. Với property-based testing, giới hạn dữ liệu sinh trong **namespace fixtures**, số test và hành vi theo policy.

Nếu cần kiểm quyền đọc chéo, chuẩn bị **hai hoặc ba object IDs thật trong lab** với owner/tenant khác nhau thay vì brute-force tìm ID của người dùng khác.

### 8.6. Thời điểm nên dừng mở rộng seed

Dừng khi:

- Các seed ưu tiên đã có **positive execution** và verification hợp lệ;
- Những operation chưa được kiểm đã được ghi **coverage gap** có owner/decision;
- Thêm seed mới chủ yếu tạo duplicate traffic, không thêm route/state/actor coverage;
- Sắp chạm rate/time/safety budget;
- Tỷ lệ lỗi auth/validation tăng cho thấy cần sửa setup thay vì mở rộng;
- Discovery mới hướng tới scope chưa được cấp phép.

Tối ưu không cố đạt 100% mọi URL bằng mọi giá; cần tối đa hóa **security-relevant validated coverage trong giới hạn an toàn**.

## 9. Đo hiệu quả bằng coverage có ngữ cảnh

### 9.1. Ba lớp số lượng nên được tách

~~~text
Discovered:
  Route/operation có mặt trong spec hoặc sitemap

Executed:
  Có request thật gửi tới route/operation trong scope

Verified:
  Request có identity/state/fixture đúng,
  response và assertions được kiểm tra đủ
~~~

Ví dụ OpenAPI có 40 operations, ZAP đã gửi request đến 30, nhưng chỉ 18 request nhóm đại diện có **positive controls và dữ liệu hợp lệ**. Đừng báo “75% API security coverage” chỉ vì 30/40; **operation execution coverage** là 75% còn **verified operation coverage** theo mẫu số đó chỉ 18/40 = 45%.

Thực tế một operation có thể có nhiều states, roles, methods và fixtures; vì vậy báo cáo cần ghi **đơn vị đếm** rõ ràng.

### 9.2. Bảng metrics thiết thực

| Metric | Mẫu số và tử số | Có ích khi... |
|---|---|---|
| Seed readiness rate | Seeds đạt preflight / seeds được chọn | Đo chất lượng chuẩn bị URL và fixture |
| Seed execution yield | Seed tạo ít nhất một request hợp lệ / seed ready | Phát hiện seed chỉ mang tính danh nghĩa |
| Distinct operation discovery | Operations đã tìm thấy / operation inventory | Đo độ rộng khám phá |
| Valid operation coverage | Operations có request hợp lệ / operations dự kiến trong scope | Đo đạt logic thực |
| Authenticated actor–operation coverage | Cặp actor–operation xác minh / cặp kỳ vọng | Đo phân quyền/role coverage |
| State-transition coverage | Chuyển trạng thái được kiểm / chuyển trạng thái dự kiến được cấp phép | Đo workflow statefulness |
| Authorization matrix coverage | Actor–action–object–tenant ca test đạt điều kiện chạy / tổng ca dự kiến | Đo test quyền đã thực hiện hợp lệ |
| Validation-error rate | Requests chỉ đi tới validation error / total requests liên quan | Chẩn đoán fixture/body chưa phù hợp |
| Auth-loss rate | Requests bị mất phiên / private requests | Kiểm tra session stability |
| Duplicate traffic ratio | Requests lặp không tăng coverage / requests | Tìm nơi crawler chạy vòng |
| Useful findings/triage | Canonical issues sau xác minh / findings đã review | Cải thiện chất lượng quyết định, không tối ưu theo alerts thô |

Không biến tỷ lệ scanner finding thành **tỷ lệ lỗ hổng thực** khi còn false positives và incomplete verification.

### 9.3. Ví dụ tính coverage theo seed

Giả sử có 12 seed đã duyệt:

~~~text
Selected seeds:         12
Ready after preflight:   9
Executed successfully:   8
Distinct operations discovered: 17
Operations in approved inventory: 25
Operations verified with valid state: 14
~~~

Ta có:

| Chỉ số | Phép tính | Kết quả |
|---|---|---|
| Seed readiness | 9/12 | **75%** |
| Seed execution yield trong ready seeds | 8/9 | **88,9%** |
| Operation discovery | 17/25 | **68%** |
| Valid operation coverage | 14/25 | **56%** |

**17 discovered** không tự chứng minh cả 17 đã được kiểm sâu. Nếu 3 seed không ready do thiếu fixture, cách tăng coverage hiệu quả có thể là **sửa data setup** trước khi thêm seed mới.

### 9.4. Ví dụ actor–operation coverage

Giả sử 10 operations private được phép thử với MEMBER_A và MEMBER_B:

~~~text
Expected actor-operation pairs = 10 x 2 = 20
Member A verified pairs         = 9
Member B verified pairs         = 6
Member B requests after expiry  = 4 (không tính)
Valid pairs                      = 15
Missing/invalid                 = 5
~~~

Kết quả **15/20 = 75% valid actor–operation coverage**. Bốn request sau khi session B hết hạn không được đưa vào numerator cho dù ZAP History vẫn có URL và status response.

### 9.5. Weighted coverage theo risk, không làm mờ scope

Một số route quan trọng hơn các route khác. Có thể tổ chức theo nhóm:

| Nhóm | Số operations trong scope | Đã xác minh | Tỷ lệ |
|---|---:|---:|---:|
| Read-only public | 20 | 18 | 90% |
| Authenticated report | 12 | 7 | 58,3% |
| Authorization-critical | 8 | 3 | 37,5% |
| Total | 40 | 28 | 70% |

Một tổng số **70%** che việc nhóm authorization-critical chỉ đạt **37,5%**. Vì vậy:

- Trình bày **coverage theo risk bucket** bên cạnh tổng.
- Required security operations có ngưỡng riêng và owner.
- Không tự gán trọng số tùy tiện để làm dashboard có vẻ đủ.
- Đo cả positive/negative controls trong nhóm quyền, không chỉ “request được gửi”.

### 9.6. Seed yield cao chưa chắc scanner hiệu quả hơn

Nếu một seed tạo 1.000 request tới cùng route do vòng lặp pagination, “requests per seed” cao nhưng **distinct operation coverage** và **state coverage** không tăng. Tối ưu bằng:

1. Xác định canonical operation key.
2. Giới hạn depth/page count.
3. Deduplicate những request tương đương về actor/state/parameter class.
4. Dừng khi marginal coverage gain thấp mà chi phí tăng cao.
5. Không gộp request khác policy/security semantics thành duplicate.

Nguyên tắc: **đánh giá tăng bao nhiêu bằng chứng có giá trị trên mỗi đơn vị tác động và thời gian**, không thưởng cho việc sinh traffic.

## 10. Đưa seed, fixture và guided flow vào CI/CD

### 10.1. Những đầu vào cần pin cho mỗi run

Một lần kiểm thử có thể tái lập nên gắn:

~~~text
Repository and commit SHA
Build artifact/version deployed to staging
API schema/spec revision
ZAP version + installed add-on versions
Approved seed catalogue version
Test workflow specification version
Identity/role fixture manifest ID
Environment + allowed scope/methods + rate limits
Rules/policy used for DAST checks and gate decision
~~~

Nếu API spec từ c130 nhưng staging đang chạy c125, một seed /api/reports/export-v2 trả 404 **không chứng minh API có lỗi bảo mật**; nhiều khả năng test plan và deployment không cùng revision.

### 10.2. Blueprint pipeline nhiều tầng

~~~mermaid
flowchart TD
    A[PR: Semgrep/CodeQL SAST] --> B[Build và test]
    B --> C[Deploy đúng artifact tới test ring]
    C --> D[Provision users/fixture data]
    D --> E[Load seeds + workflow plan đã duyệt]
    E --> F[ZAP Context, session và identity checks]
    F --> G{Preflight seeds READY?}
    G -->|Không| H[FAIL_SETUP/BLOCKED: báo gaps]
    G -->|Có| I[Run approved guided flows, collect ZAP traffic]
    I --> J[Passive checks; active checks nếu riêng được phép]
    J --> K[Verify route/state/auth coverage]
    K --> L[Triage + merge SAST/DAST evidence]
    L --> M[Security quality gate theo policy]
    M --> N[Cleanup fixtures và revoke test sessions]
    H --> N
~~~

Không chạy DAST trước khi build và data setup tương thích; cũng không để scanner phán “không có lỗi” nếu fixture chưa tạo.

### 10.3. Một manifest kế hoạch (không phải ZAP schema)

~~~yaml
# DAST TEST PLAN MÔ HÌNH, KHÔNG NHẬN TRỰC TIẾP BỞI ZAP.
target:
  base_url: "https://reports.staging.example.test"
  build_sha: "EXAMPLE-COMMIT-120"
  allow_methods: [GET, POST_SEARCH_ONLY]
  max_concurrency: 2
  stop_on: [OUT_OF_SCOPE, LOCKOUT, IDENTITY_MISMATCH, HIGH_5XX]

seeds:
  - id: S02
    operation: GET /api/reports
    user: MEMBER_A
    expected: REPORT_LIST_WITH_RPT_A
  - id: S03
    operation: GET /api/reports/RPT-A
    user: MEMBER_A
    expected: REPORT_DETAIL_RPT_A
  - id: S04
    operation: POST /api/reports/search
    user: MEMBER_A
    body_fixture: valid-ready-filter
    expected: SEARCH_RESULT_WITH_RPT_A

verification:
  check_identity_before_after_each_batch: true
  require_positive_controls: true
  require_critical_actor_object_tests: true

report:
  include: [scan_health, route_coverage, actor_coverage, gaps, findings]
  redact: [Cookie, Authorization, Set-Cookie]
~~~

Các key **POST_SEARCH_ONLY, HIGH_5XX, body_fixture** là quy ước mô hình cho bài học, **không phải tính năng native tự hiểu của ZAP**. Khi triển khai, phải chuyển sang cấu hình Automation Framework/test harness thực tế, xác minh schema, secrets và stop conditions.

### 10.4. Bước preflight nên dừng sớm

Trước khi chạy crawler:

| Kiểm tra | Nếu không đạt |
|---|---|
| Target build SHA và base URL đúng | Dừng, sửa deployment mismatch |
| OpenAPI seed route còn tồn tại | Cập nhật plan hoặc giữ gap để owner review |
| Test identity đúng user/tenant | BLOCKED_AUTH/IDENTITY_MISMATCH |
| RPT-A tồn tại, owner A, READY | FAIL_FIXTURE, không quét detail giả |
| Body search thỏa API contract | FAIL_DATA_PREP, không tính positive coverage |
| Context và network allowlist đúng | BLOCKED_SCOPE |
| Rate limits và stop conditions được cấu hình | HOLD trước active/guided phase |

**Dừng sớm khi setup sai là cách tối ưu chi phí và an toàn.** Không biến setup failure thành 0 findings.

### 10.5. Quản lý secrets và trust boundary

Nếu CI build code từ PR chưa tin cậy, build scripts/dependencies có thể thực thi mã do PR kiểm soát. Một DAST stage cần **test account tokens, khả năng deploy và network** không nên đặt trong cùng job với những mã chưa tin cậy đó.

Một cách tổ chức:

- Build/untrusted PR job dùng quyền thấp, không có secret cần cho DAST.
- Trusted deploy/test workflow chỉ nhận artifact đã được kiểm tra provenance và policy approve, với quyền tối thiểu.
- Secret test được cấp qua secret manager; không commit hoặc echo ra logs.
- Test ring có allowlist host/method, hạn mức lưu lượng và quyền hủy fixtures.
- Raw ZAP session/response chứa cookie/token được lưu trong kho hạn chế quyền.
- Check publisher chỉ xuất report đã được redact/validate, không thực thi script từ artifact PR.
- Sau test, revoke/rotate credential nếu cần và cleanup data.

**Không tự tạo một workflow quyền cao để “đưa ZAP đi qua SSO”** nếu điều đó khiến source PR không tin cậy có thể đọc secrets.

### 10.6. Scan-health gate khác security gate

~~~text
Scan-health conditions:
  approved scope correct
  expected seeds ready and executed
  required actor-state operations verified
  session and fixture identity correct
  scanner completed and report is parseable

Security finding conditions:
  confirmed violations exceed threshold?
  high-impact candidates need triage?
  exceptions approved and scoped?
~~~

Nếu required scan-health **không đạt**, release gate có thể **HOLD** hoặc đi theo ngoại lệ đúng thẩm quyền; không báo PASS vì scanner chưa phát hiện issue.

Nếu một optional exploratory seed chưa chạy ở nhánh dev, policy có thể **ALLOW_WITH_WARNING** với owner và follow-up, nhưng điều đó **không tự cho phép** promote production khi critical authorization route chưa kiểm.

### 10.7. Theo dõi và cleanup phải là một phần của workflow

Khi test case fail giữa chừng:

- Không bỏ qua cleanup vì pipeline báo đỏ.
- Thu hồi phiên/token test theo khả năng.
- Dọn fixtures đã tạo trong namespace run, có xác minh hậu điều kiện.
- Báo owner nếu tác động ngoài dự kiến hoặc cleanup không hoàn tất.
- Lưu phần evidence đã tạo hợp lệ và các gaps; không mô tả incomplete run là PASS.

Khi workflow có yêu cầu kiểm thử mutation đã được phê duyệt, **cleanup failure** cũng có thể là lý do giữ gate, thay vì để dữ liệu thử tích tụ mãi.

## 11. Tối ưu finding chất lượng: ghép SAST với DAST đúng cách

### 11.1. Seed theo đường nghi vấn từ mã nguồn

Giả sử Semgrep hoặc CodeQL có finding:

~~~text
Source:
  GET /api/reports/{reportId}, reportId do client cung cấp

Potential sink:
  ReportRepository.findById(reportId)

Review question:
  Có kiểm tra owner/tenant trước khi trả dữ liệu không?
~~~

Một DAST seed hữu ích là **GET /api/reports/RPT-A** với A là chủ sở hữu. Nhưng chỉ ca này chưa kiểm quyền. Muốn đánh giá **BOLA** cần thêm user B, C đã đăng nhập riêng và **RPT-A thuộc A**.

Quy trình:

~~~text
1. Đọc SAST finding và xác định route/handler trong build sẽ test.
2. Kiểm tra target artifact chứa đúng code path.
3. Provision RPT-A owner A, RPT-B owner B.
4. Login + verify identity A, B, C riêng.
5. A GET RPT-A -> positive control.
6. B GET RPT-A -> owner negative control.
7. C/T2 GET RPT-A -> tenant negative control.
8. Review response, cache, sharing policy, auth behavior.
9. Lưu SAST và DAST evidence riêng, triage root cause.
~~~

**Không tự gọi một SAST alert là lỗ hổng đã xác minh.** Dữ liệu runtime phải có actor, object, policy và response thực sự. Ngược lại, một crawler dưới user A không phát hiện BOLA **không phủ định** nghi vấn SAST.

### 11.2. Dữ liệu hợp lệ giúp phân biệt false positive và blind spot

Một finding SAST về query building có thể được kiểm chứng sâu hơn khi:

- Seed thực sự đi tới **ReportService/ReportRepository** tương ứng.
- Input thỏa **schema và validation bình thường** để đi qua đường code cần xét.
- Fixture sinh được response hoặc side effect **dự kiến và an toàn**.
- Có log/trace/coverage ở môi trường lab nếu owner cho phép đối chiếu.
- Không giả định HTTP 400 do sai body là bằng chứng sanitizer đã chặn mọi SQL injection.

Nếu endpoint chỉ trả 400 vì body thiếu trường, **đường tới sink chưa được kiểm**, chứ không phải finding sai. Nếu legitimate input đi tới sink qua parameter binding và code review xác nhận đúng, kết quả triage có thể giảm risk/đánh false positive theo bằng chứng.

### 11.3. Không dùng payload phá hoại để bù dữ liệu chưa đủ

Muốn phân tích command injection, SQL injection, SSRF hoặc file handling:

- Trước tiên xác minh **business path** bằng giá trị hợp lệ, an toàn.
- Dùng **source review, unit test/fake dependencies và lab isolate** cho những phép xác minh có nguy cơ side effect.
- Không tự gửi request tới internet, file hệ thống, metadata service hoặc dữ liệu thật để “kích hoạt sink”.
- Giới hạn payload và phương pháp theo phê duyệt; với môi trường shared staging, ưu tiên kiểm chứng không phá hoại.
- Nếu không thể xác minh mà không vượt scope, ghi **INCONCLUSIVE/BLOCKED_SCOPE** và chuyển kiểm tra sang môi trường kiểm thử cô lập đúng quyền.

Tối ưu DAST để đến đúng handler **không đồng nghĩa được phép khai thác handler đó bằng mọi cách**.

### 11.4. Đọc findings ZAP có thêm context

Một alert ZAP có thể gồm **plugin/rule, risk/confidence, URL, parameter, request, response và evidence** (tùy report). Khi triage:

1. Check ZAP run đã thực sự authenticated đúng user chưa.
2. Xác định target build/revision và route được phép.
3. Xem request có **dữ liệu hợp lệ** và hit đúng logic không.
4. Phân biệt response do gateway/WAF/CSRF/validation với app service.
5. So evidence với threat model và **SAST code path** nếu có.
6. Loại những observation trùng cùng root cause, nhưng không xóa evidence.
7. Gán trạng thái **CONFIRMED, FALSE_POSITIVE, NEEDS_REVIEW hoặc INCONCLUSIVE** theo policy.
8. Nếu fix, chạy lại ca positive/negative trên đúng artifact; không đóng chỉ vì seed bị xóa khỏi plan.

**Risk do scanner gắn nhãn không tự là priority của tổ chức**; cần thêm exposure, impact, principal và độ tin cậy.

### 11.5. Ví dụ correlation hai bản build khác nhau

~~~text
SAST run:
  Commit c130, controller changed, potential missing guard

DAST run:
  Staging build c125, GET RPT-A under MEMBER_B denied

Wrong conclusion:
  "SAST finding is false positive because ZAP got 403."
~~~

Hai kết quả không cùng revision. Hơn nữa 403 có thể do WAF hoặc session. Cần xem diff giữa c125/c130, policy/fixture và test đúng build c130 nếu được phép. Không biến “DAST không tái hiện” thành “không có lỗ hổng” khi preconditions khác nhau.

### 11.6. Baseline new code và DAST coverage

Một CI có thể dùng SonarQube/Semgrep/CodeQL để nhìn findings mới trong source, trong khi DAST đo routes/operations trên một build. Hai baseline **khác bản chất**:

| Source-based baseline | Runtime test baseline |
|---|---|
| So mã/ruleset ở commit/base branch | So endpoint, actor, data và trạng thái trên deploy |
| Finding ở code location | Request/response theo operation/fixture |
| Không cần ứng dụng chạy | Phải có bản chạy và network/test identity |
| Bị ảnh hưởng bởi ruleset và ignore scope | Bị ảnh hưởng bởi seed, auth, environment, fixture |

Có thể liên kết chúng qua **artifact SHA, component/handler, issue ID và evidence references**; không dùng một phép trừ thẳng alerts giữa các công cụ để suy số lỗ hổng đã sửa.

## 12. Troubleshooting khi tối ưu seed/fixture/flow

### 12.1. Bảng lỗi nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Điều chỉnh ưu tiên |
|---|---|---|
| 0 private URLs dù crawler đã chạy | Chỉ seed trang public, session lỗi hoặc SPA routes không kích hoạt XHR | Login verify, guided browser, seed private |
| Nhiều 400 validation error | Body/params không đúng schema hoặc business invariant | Dùng valid fixture và API contract |
| Nhiều 404 cho detail | ID template không được thay, fixture chưa tồn tại, build sai | Seed instance với ID lab hợp lệ |
| Nhiều 401 sau vài phút | Token/session hết hạn | Identity checks, reauth đúng user |
| 403 trên mọi owner negative test | Có thể do CSRF/WAF hoặc user thiếu quyền | Kiểm tra positive controls và tầng trả 403 |
| 200 nhưng body là HTML login | Redirect/SPA fallback | Xem Content-Type, final URL và response schema |
| Không thấy POST search trong History | Spider chỉ đi theo links GET | Guided HTTP request/body hợp lệ |
| OpenAPI import không gọi được route | Server URL sai, param example thiếu, auth không được thiết lập | Đúng spec revision, verify actual requests |
| Crawler lặp hàng nghìn pages | Pagination vô hạn, filters vô hạn, duplicate links | Giới hạn depth/page, canonical classes |
| Crawler đi tới host IdP bên ngoài | Redirect ngoài scope, Context quá rộng | Dừng, điều chỉnh allowlist/approval |
| 429/503 tăng | Rate cao hoặc target quá tải | Dừng/giảm tải theo owner |
| Fixture đổi state giữa run | Song song job dùng chung ID, cleanup không cách ly | Namespace theo run, serialize khi cần |
| Bản báo cáo không có alert dù lỗi rõ | Không hit route/state, scan config thiếu, finding loại khỏi scope | Kiểm tra coverage và appropriate detector |
| Quality gate xanh dù ZAP không login | Process success bị coi là security PASS | Thêm scan-health gate và negative fixture |

### 12.2. Quy trình chẩn đoán từng bước

~~~mermaid
flowchart TD
    A[Seed chưa có finding hoặc response mong đợi] --> B{Đúng host và build?}
    B -->|Không| C[Sửa deployment/scope]
    B -->|Có| D{Actor authenticated đúng?}
    D -->|Không| E[Sửa login/session/identity]
    D -->|Có| F{Fixture và state hợp lệ?}
    F -->|Không| G[Provision đúng dữ liệu]
    F -->|Có| H{Method/body/headers đúng contract?}
    H -->|Không| I[Sửa guided request]
    H -->|Có| J{Request hit route và service?}
    J -->|Không| K[Kiểm gateway/SPA/router/feature flag]
    J -->|Có| L[Đọc findings hoặc xác minh giả thuyết bằng test]
~~~

Điều tra theo thứ tự giúp không “sửa” bằng cách tăng crawler depth khi nguyên nhân là dữ liệu không tồn tại.

### 12.3. Không nên làm khi thiếu route

Các cách “khắc phục” sai:

- Bật active scan trên mọi host để tìm route bằng brute force.
- Tự disable CSRF/WAF/authn để trả 200 cho đủ coverage.
- Dùng admin account làm seed cho mọi member route.
- Thay API base URL sang production có data phong phú hơn.
- Gửi hàng nghìn report IDs ngẫu nhiên để tìm ID tồn tại.
- Đánh dấu tất cả 404/401 là false positive của scanner.
- Bỏ test case khỏi inventory để tỷ lệ coverage đạt 100%.

Nếu dữ liệu/flow không thể chuẩn bị trong môi trường được phép, giữ **coverage gap và nguyên nhân**. Một test bị chặn là trạng thái vận hành cần quản lý, không phải yêu cầu phải phá rào để vượt qua.

### 12.4. Phân biệt empty result với blocked flow

Giả sử GET /api/reports?status=ARCHIVED trả:

~~~json
{"items":[],"total":0}
~~~

Nếu fixture chủ động không có báo cáo ARCHIVED và test muốn xác minh **empty-state handling**, response này có thể là **expected PASS**. Nhưng nếu test muốn kiểm **detail handler** của một báo cáo ARCHIVED, response rỗng không đủ; cần fixture khác và positive control.

Một hệ thống đánh giá tự động tốt phải biết **mục đích từng case**, không áp một quy tắc “200 là PASS, 404/empty là FAIL” cho mọi operation.

### 12.5. Request timeout và side effect

Với POST search read-only theo contract, retry có giới hạn có thể chấp nhận được nếu owner cho phép. Với POST create hoặc PATCH change:

- Server có thể **đã thực hiện thay đổi** trước khi client thấy timeout.
- Retry không có idempotency/kiểm tra trạng thái có thể nhân đôi dữ liệu.
- Nếu test không có cleanup phù hợp, nên **dừng và review** hơn là tự retry.
- Một luồng DAST có hướng dẫn phải phân biệt **step retryable** và **step non-retryable**.

Đây là lý do stateful workflow cần **transaction/fixture discipline** thay vì một crawler tự phát lại mọi request.

### 12.6. Khi nào cần thay phương pháp

| Trở ngại | Phương pháp thay thế có trách nhiệm |
|---|---|
| SPA state không được ZAP crawler khám phá | Browser test có hướng dẫn qua proxy, import traffic hợp lệ |
| API cần body/headers phức tạp | API contract test/harness theo operation |
| MFA/SSO không tự động được trên CI | IdP test tenant/harness được cấp phép; không bypass |
| BOLA cần owner/tenant assertions | Integration/API test với fixture và nhiều test identities |
| Endpoint mutating quá nguy hiểm cho generic scan | Isolated test + assertions, không active-scan shared data |
| SAST cảnh báo nhưng DAST không thể tới sink an toàn | Code review/unit/fake dependency test trong lab |

Không có công cụ nào thay thế được **kiến thức nghiệp vụ và trách nhiệm thiết kế test**.

## 13. Các kịch bản vận hành xuyên suốt

### 13.1. Kịch bản A — Spider chỉ thấy login, chưa thấy dashboard

~~~text
Target: staging-c120
Seed: https://reports.staging.example.test/
ZAP spider requests: 680
Most visited: /login, /assets, /app
Private API requests authenticated: 0
ZAP alerts: 0
~~~

**Phân tích:** 680 requests chủ yếu là traffic public. Chưa biết login được không, route private có nằm trong scope và có được kích hoạt không.

**Quyết định:** **NOT_TESTED/BLOCKED_AUTH**, không PASS private coverage. Kiểm tra Context/session, positive identity route, guided navigation tới /app/reports và import API operations phù hợp. Không tăng requests hoặc active scan trên login page để tìm cách “thành công”.

### 13.2. Kịch bản B — OpenAPI import ra 35 routes, nhưng body search sai

~~~text
Spec operations imported: 35
Seed /api/reports/search available: yes
POST requests with missing required date range: 50
Responses: 400 VALIDATION_ERROR
Verified search business logic: 0
~~~

**Phân tích:** Import biết route nhưng không tự cung cấp **body hợp lệ** hoặc workflow. 50 response 400 không chứng minh logic tìm kiếm an toàn. Nếu mục tiêu riêng là kiểm validator với thiếu field, một số ca 400 có thể **PASS negative test**, nhưng không được tính là **positive search-path coverage**.

**Hành động:** Lấy API contract đúng build, chọn date range/record hợp lệ, seed request body với RPT-A, kiểm positive response và điều kiện permission, rồi mới phân tích traffic.

### 13.3. Kịch bản C — Xóa dữ liệu lab trước khi DAST chạy

~~~text
Setup job created RPT-A -> READY
Cleanup job accidentally ran immediately
ZAP GET /api/reports/RPT-A -> 404
CI report says: "Endpoint access denied"
~~~

**Phân tích:** Fixture không tồn tại, nên **404 không chứng minh** owner/tenant guard từ chối. Đây là failure về **lifecycle/ordering**, không phải security finding.

**Hành động:** Chạy fixture preflight sau setup, trước scan; dời cleanup về cuối pipeline và chạy cả khi scan fail; xác minh fixture còn tồn tại trong suốt run; gắn trạng thái **FAIL_FIXTURE** và thử lại khi setup đúng.

### 13.4. Kịch bản D — Muốn quét workflow approval có side effect

~~~text
Business workflow:
  DRAFT -> REVIEWED -> READY -> EXPORTED
Risk:
  POST/PATCH có thể thay trạng thái và gửi email
Environment:
  Shared staging, chưa có mail sink riêng
~~~

**Phân tích:** Crawler tự gửi các action tạo/chấp thuận/export có thể tạo dữ liệu hoặc notification ngoài dự kiến. Chỉ dựa vào URL Context exclusion cũng chưa đủ nếu cùng path hỗ trợ nhiều method.

**Quyết định:** Không tự chạy active scan workflow này. Có thể:

1. Yêu cầu test ring cô lập với mail sink giả.
2. Dùng harness nội bộ provision sẵn trạng thái READY.
3. Dùng ZAP kiểm những GET/read-only đã được phê duyệt.
4. Nếu cần thử mutation, tạo test riêng theo method/fixture có rollback và owner approval.
5. Khi chưa được cấp phép, ghi **BLOCKED_SCOPE** cho transition chưa kiểm.

### 13.5. Kịch bản E — Crawler đạt 100% URL nhưng miss BOLA

~~~text
All 20 private routes discovered as MEMBER_A
Authorized owner-detail requests: 20/20
Negative owner test (MEMBER_B -> RPT-A): 0
Negative tenant test (MEMBER_C -> RPT-A): 0
DAST alerts: 0
~~~

**Phân tích:** Route coverage có thể đạt 100%, nhưng **authorization matrix coverage** thiếu. Một số tool không thể tự suy share/owner policy chỉ từ traffic của A.

**Hành động:** Tạo fixture A/B/C có chủ sở hữu rõ, xác minh từng session, chạy negative controls không phá hoại. Giữ kết quả spider cho discovery nhưng không gọi **BOLA VERIFIED**.

### 13.6. Kịch bản F — Bỏ các response 400 và 404 khỏi báo cáo

Một nhóm đề xuất: “Bỏ mọi request trả 400/404, dashboard sẽ tăng tỷ lệ thành công”.

Đánh giá:

- Nếu 400 là lỗi do **data setup sai**, phải sửa fixture; loại khỏi report không làm tăng coverage thực.
- Nếu 400 là **negative validation test kỳ vọng**, đó có thể là PASS của một assertion; không nên bỏ evidence.
- Nếu 404 là **ID không tồn tại do sai fixture**, phải ghi FAIL_FIXTURE.
- Nếu 404 là cách thiết kế để che tồn tại của đối tượng không có quyền, cần test đúng actor/object và contract để xác minh.
- Nếu 404 là do route không có trên build, phải đối chiếu spec/revision.

**Không dùng status code thô để đánh giá chất lượng DAST.** Bản ghi phải có mục tiêu, điều kiện tiền đề, actor, body/schema và expected behavior.

### 13.7. Kịch bản G — Seed làm nghẽn ứng dụng vì phân trang vô hạn

~~~text
Seed: GET /api/reports?size=100
Crawler follows next=page+1
No maximum page or depth configured
App starts returning 429 and 503
~~~

**Hành động:** Dừng để bảo vệ môi trường, xác định lỗi pagination (crawler hay backend), đặt page/depth/timeout/concurrency bounds, chọn equivalence classes có dữ liệu thực. Không cố vượt rate limit. Ghi số operation mới thu được và mức tải trước/sau để biết việc thay đổi có thực sự cải thiện yield.

### 13.8. Kịch bản H — Seed từ c130 trong khi staging còn c120

~~~text
OpenAPI revision: c130
Runtime build: c120
Seed: GET /api/reports/RPT-A/analytics
Result: 404
Runtime finding count: 0
~~~

Đây có thể là **version mismatch**, không chứng minh endpoint không có vấn đề. Cần ghép đúng API contract, fixture và artifact; khi chưa làm được ghi **NOT_TESTED** cho c130. Không dùng report c120 để đóng finding SAST từ c130.

## 14. Bài thực hành: xây seed, fixture và guided workflow

### 14.1. Điều kiện học và dữ liệu mẫu

Các tình huống sau **hoàn toàn giả định**; có thể giải trên giấy mà không gửi request. Khi thực hành có ZAP thật, chỉ dùng test ring được phê duyệt, tài khoản giả và những operation được cấp phép.

~~~text
Repository: reports-api
Build đang kiểm: c120
Target: https://reports.staging.example.test
User A: MEMBER_A, tenant T1
User B: MEMBER_B, tenant T1
User C: MEMBER_C, tenant T2
Data:
  RPT-A READY owner A/T1
  RPT-B READY owner B/T1
  RPT-C READY owner C/T2
  RPT-DRAFT DRAFT owner A/T1

Approved read-only:
  GET /api/me
  GET /api/reports?status=READY
  GET /api/reports/{id}
  POST /api/reports/search with approved body, no state changes

Not approved for automated scanning:
  /api/admin, DELETE, mutations, external IdP
~~~

### 14.2. Nhiệm vụ A — Ưu tiên và phân loại seed

Cho 8 lựa chọn:

| Seed | Mô tả |
|---|---|
| A1 | GET /login |
| A2 | GET /api/me dưới MEMBER_A |
| A3 | GET /api/reports?status=READY dưới MEMBER_A |
| A4 | GET /api/reports/RPT-A dưới MEMBER_A |
| A5 | GET /api/reports/RPT-A dưới MEMBER_B |
| A6 | GET /api/reports/999999 bằng ID không có trong fixture |
| A7 | POST /api/reports/search với JSON hợp lệ dưới MEMBER_A |
| A8 | DELETE /api/reports/RPT-A |

Chọn nhóm **positive navigation, API operation, negative authz test, invalid fixture hoặc out-of-scope**. Giải thích seed nào cần chạy trước, seed nào không được chạy, và cách lưu role/state cho mỗi seed.

### 14.3. Nhiệm vụ B — Sửa dữ liệu search

API yêu cầu status thuộc READY/DRAFT, fromDate không muộn hơn toDate, size từ 1 đến 50. Có RPT-A READY trong tháng 11/2026.

Request X:

~~~json
{
  "status": "READY",
  "fromDate": "2026-12-01",
  "toDate": "2026-11-01",
  "page": 0,
  "size": 0
}
~~~

Request Y:

~~~json
{
  "status": "READY",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-30",
  "page": 0,
  "size": 10
}
~~~

Request nào là **positive business-path input**, request nào là **negative validation case**? Tại sao không thể lấy 400 của request X làm bằng chứng SQL query đã được kiểm?

### 14.4. Nhiệm vụ C — Thiết kế guided flow năm bước

Viết năm bước để từ session MEMBER_A đã được cấp đi tới detail RPT-A, sử dụng ít nhất:

- Một identity assertion;
- Một list hoặc filter request;
- Một API operation search hợp lệ;
- Một detail request;
- Một kiểm tra trạng thái/session sau khi thực hiện.

Mỗi bước có **precondition, request/method, expected response, stop rule**. Không sử dụng tài nguyên thật.

### 14.5. Nhiệm vụ D — Chứng minh owner/tenant policy

Thiết kế **ba ca dương/âm** trong đó:

1. MEMBER_A xem RPT-A được.
2. MEMBER_B không được xem RPT-A.
3. MEMBER_C/T2 không được xem RPT-A.

Vì sao phải xác minh B/C đã đăng nhập bằng một positive route riêng? 401 do token hết hạn có chứng minh phân quyền đúng không? Nếu 403 do CSRF trước service, cần làm gì?

### 14.6. Nhiệm vụ E — Tính coverage của seed

Cho:

~~~text
Selected seeds: 15
Ready after preflight: 12
Actually executed: 10
Operations expected in scope: 30
Operations discovered: 24
Operations executed with valid business state: 18
~~~

Tính readiness, execution yield, discovery coverage và verified operation coverage. Giải thích vì sao không thể báo **24/30 = 80% bảo mật API đã được kiểm chứng**.

### 14.7. Nhiệm vụ F — Phân biệt discovered, executed và verified

Một imported OpenAPI có 50 operations. Spider/site tree liệt kê 45. History có request cho 30 operation. Chỉ 20 operation có response/fixture/identity được xác minh.

Ghi ba chỉ số riêng và đề xuất hai hành động **tăng verified coverage** mà không cần tăng gấp đôi lưu lượng.

### 14.8. Nhiệm vụ G — SPA không phát sinh XHR

ZAP spider truy cập /app/reports (HTML 200) và 20 static assets, nhưng không có request /api/reports. Hãy:

1. Nêu bốn nguyên nhân.
2. Chọn một phương án guided browser hoặc API specification phù hợp.
3. Xác minh login/session và response schema thế nào?
4. Nêu lúc nào phải ghi NOT_TESTED.
5. Giải thích vì sao HTML shell 200 không phải coverage của backend.

### 14.9. Nhiệm vụ H — CI báo xanh khi fixture bị xóa

~~~text
Fixture setup: RPT-A created READY
Cleanup: executed too early
GET /api/reports/RPT-A: 404
ZAP alerts: 0
CI status: GREEN
~~~

Đề xuất trạng thái đúng của **scan health, fixture, test result và release gate** nếu positive detail là required. Viết một negative fixture test để chắc chắn policy engine sẽ **HOLD** trong tình huống tương tự.

### 14.10. Nhiệm vụ I — Chọn phương pháp theo rủi ro

Với các mục tiêu sau, chọn **seed + spider, guided browser, API test harness, unit/integration, SAST code review** hoặc kết hợp:

| Mục tiêu | Phương án nào phù hợp? |
|---|---|
| Đọc các đường public có link rõ | ? |
| SPA mở tab và gọi XHR riêng | ? |
| POST search cần JSON hợp lệ | ? |
| BOLA giữa A/B trên RPT-A | ? |
| Workflow approval có POST/PATCH gây email | ? |
| CodeQL thấy source tới file read sink nhưng không được test filesystem runtime | ? |

Nêu vì sao một generic active scan không phải đáp án mặc định cho mọi mục tiêu.

### 14.11. Nhiệm vụ J — Phân tích deployment và SAST

~~~text
Semgrep finding: commit c132, ReportService changed
CodeQL finding: commit c132, possible missing owner guard
ZAP run: staging c125, member B GET RPT-A -> 403
~~~

Có thể đóng hai findings SAST vì response 403 không? Phải biết thêm **artifact, principal, fixture, status layer, schema/policy** nào? Hãy soạn một đoạn triage có ba trường **Observed, Unknown, Next action**.

### 14.12. Nhiệm vụ K — Dừng crawl vô hạn

Một seed dẫn đến 10.000 requests tới cùng GET /api/reports?page=N, nhiều 429 và gần như không có operation mới.

Hãy đề xuất:

- Trạng thái scan-health;
- Cách giới hạn depth/page và request budget;
- Cách giảm duplication mà vẫn giữ khác biệt role/tenant/state;
- Cách báo cáo coverage và chi phí;
- Quy tắc dừng theo ngưỡng do owner phê duyệt.

### 14.13. Nhiệm vụ L — Bảo vệ secret và cleanup

Một nhóm định commit HAR từ session của MEMBER_A (có Cookie và Authorization), cùng 500 objects do test tạo mà chưa cleanup.

Hãy thiết kế cách lưu seed traffic an toàn, quản trị secret và vòng đời fixture để pipeline có thể chạy lặp lại. Nêu những điều phải làm khi nghi token đã lộ.

## 15. Đáp án tham khảo và cách tự đánh giá

### 15.1. Đáp án A — Seed classification

| Seed | Phân loại phù hợp | Ghi chú |
|---|---|---|
| A1 GET /login | Public navigation/auth preparation | Không phải positive private API |
| A2 GET /api/me dưới A | Identity positive control | Nên chạy sớm |
| A3 GET /api/reports?status=READY dưới A | Authenticated list/landing seed | Cần fixture READY |
| A4 GET RPT-A dưới A | Object-detail positive | Sau khi identity/fixture đạt |
| A5 GET RPT-A dưới B | Negative owner authorization test | Phải có positive route xác minh B còn auth |
| A6 GET ID 999999 | Invalid fixture/nonexistent-object negative | Không dùng làm detail positive |
| A7 POST search hợp lệ dưới A | Guided API operation | Dùng JSON/body đúng contract |
| A8 DELETE RPT-A | Out-of-scope | Không gửi |

Thứ tự gợi ý: **A2 → A3 → A7 → A4 → A5**, với **identity B** được kiểm trước A5. A1 chỉ có giá trị nếu cần thiết cho auth flow. A6 là ca âm độc lập nếu được phê duyệt; A8 bị chặn.

### 15.2. Đáp án B — Valid data

Request **Y** là input phù hợp để vào logic tìm kiếm READY với RPT-A, vì ngày hợp lệ và size nằm trong giới hạn. Request **X** có date range đảo chiều và size bằng 0, phù hợp làm negative validation fixture.

HTTP 400 của X có thể chỉ chứng minh app **từ chối input trước khi chạy business/search logic**. Muốn kiểm đường truy vấn phải dùng valid input, xem actual response/schema và khi cần kết hợp source review/SAST. Không dùng 400 làm lý do tự đóng nghi vấn SQL injection.

### 15.3. Đáp án C — Guided flow

| Bước | Preconditions | Request/action | Expected | Stop rule |
|---|---|---|---|---|
| 1 | Session A được provision | GET /api/me | principal=A, tenant=T1 | Khác A → IDENTITY_MISMATCH |
| 2 | RPT-A READY | GET /api/reports?status=READY | List chứa RPT-A | Sai schema/list rỗng → FAIL_FIXTURE |
| 3 | Body search valid | POST /api/reports/search | Result có RPT-A | 400/401 → kiểm body/auth |
| 4 | A có quyền RPT-A | GET /api/reports/RPT-A | Detail id/owner đúng | Redirect/login HTML → BLOCKED_AUTH |
| 5 | Session vẫn hợp lệ | GET /api/me | principal=A, tenant=T1 | Mismatch/expiry → PARTIAL_AUTH |

Giữ request/response metadata theo commit/seed; nếu một bước fail, không tự coi các bước sau đã được thực hiện hợp lệ. Khi thực hành thật, verify endpoint chỉ dùng **dữ liệu giả** và không in token.

### 15.4. Đáp án D — BOLA/tenant

Positive: **A GET RPT-A** trả đúng data A. Negative: **B GET RPT-A** và **C GET RPT-A** không lộ data A khi B/C có **session hợp lệ**. B/C phải có positive route riêng, như **GET /api/me** và đọc report thuộc chính mình, để chứng minh các test âm không bị chặn chỉ do login fail.

**401 do token hết hạn** không xác minh owner guard. **403 do CSRF/WAF** trước service cũng không tự chứng minh business authorization; cần thực hiện client flow hợp lệ trong lab, review tầng trả lỗi và khi phù hợp integration assertions.

### 15.5. Đáp án E — Công thức với đúng mẫu số

- Seed readiness: **12/15 = 80%**.
- Seed execution yield trong ready seeds: **10/12 ≈ 83,3%**.
- Operation discovery coverage: **24/30 = 80%**.
- Verified operation coverage: **18/30 = 60%**.

Con số 80% cho biết **operation đã được tìm thấy**, không chứng minh 80% đã được chạy với identity/data/state hợp lệ, càng không chứng minh 80% lỗ hổng đã được kiểm.

### 15.6. Đáp án F — Discovered / executed / verified

~~~text
Discovered: 45/50 = 90%
Executed:   30/50 = 60%
Verified:   20/50 = 40%
~~~

Hai cải tiến ít tác động:

1. Với 10 operations đã thực thi nhưng chưa verified, **sửa seed body/fixture/auth** và thêm positive assertions, thay vì gọi thêm hàng chục route mới.
2. Dùng **guided flow/API fixture** để kích hoạt chính xác operations đang thiếu, tránh vòng lặp spider lên các routes đã biết.

Giữ riêng các khoảng trống do **scope không được cấp phép**; không coi đó là lỗi cần cố vượt qua.

### 15.7. Đáp án G — SPA shell

Nguyên nhân có thể gồm: JS không được crawler thực thi, session login không hợp lệ, route cần interaction ở tab, XHR bị feature flag chặn, proxy chưa bắt traffic, hoặc path include thiếu API.

Có thể dùng browser test có hướng dẫn qua ZAP proxy với tài khoản test, mở tab và quan sát XHR, hoặc dùng OpenAPI import + API harness body hợp lệ. Verify **/api/me**, body **application/json** có principal/record fixture; HTML 200 của SPA shell chỉ là frontend resource, không phải bằng chứng backend operation đã được gọi.

Nếu chưa có API request hợp lệ, ghi **NOT_TESTED** hoặc **BLOCKED_AUTH** theo nguyên nhân.

### 15.8. Đáp án H — Fixture cleanup sai thời điểm

~~~text
fixture_status = FAIL_FIXTURE
scan_health = INCOMPLETE / FAIL_SETUP
positive_detail_test = NOT_EXECUTED_VALIDLY
security_decision = NOT_ESTABLISHED
release_gate = HOLD nếu positive detail là required
~~~

Negative test policy engine: input giả lập **fixture_missing=true**, ZAP process exit=0, alerts=0; expected **HOLD**, có reason **REQUIRED_FIXTURE_MISSING**. Test phải kiểm cả quyết định và branch protection/release controller thực sự không cho promote.

### 15.9. Đáp án I — Phương pháp phù hợp

| Mục tiêu | Cách làm |
|---|---|
| Public links | **Seed + Spider/passive checks** trong scope |
| SPA tab/XHR | **Guided browser** qua ZAP proxy, có session hợp lệ |
| POST search JSON | **API harness/OpenAPI operation** với body fixture, ZAP quan sát |
| BOLA A/B | **Integration/API assertions** trên actor–object fixture, có thể thu ZAP evidence |
| Approval POST/PATCH gửi email | **Isolated lab/harness có mail sink giả và cleanup**; không generic active scan |
| CodeQL source → file read sink không được runtime test | **SAST code review, unit/fake dependency**; khi cần DAST chỉ trong lab isolate approved |

Generic active scan không tự biết object owner, workflow state, side effect, scope hay data prerequisites; vì thế không phải đáp án mặc định.

### 15.10. Đáp án J — Khác revision và thiếu nguồn phản hồi

**Không** được dùng một ZAP 403 trên c125 để đóng findings SAST c132. Cần:

- Xác định c125/c132 có cùng handler/guard hay đã đổi logic.
- Verify MEMBER_B thực sự authenticated và RPT-A thuộc A.
- Xem 403 do authorization service hay CSRF/WAF/session.
- Kiểm tra sharing policy và tenant.
- Khi được phép, test đúng artifact c132 với fixture tương ứng.

Một triage mẫu:

~~~text
Observed:
  ZAP c125 returned 403 for B GET RPT-A.
  Semgrep/CodeQL c132 reported possible missing owner guard.
Unknown:
  Is the 403 from business authorization?
  Does c132 retain the same guard and deployment config?
Next action:
  Review handler/guard diff c125->c132,
  verify B identity and fixture, test c132 in approved staging.
~~~

### 15.11. Đáp án K — Dừng crawler lặp

**Scan health: DEGRADED/STOPPED_RATE_LIMIT**, không gọi full coverage. Đặt page cap, depth cap, elapsed-time/request budget và max concurrency theo owner. Nhóm request trùng theo **operation + actor + state + parameter class**, vẫn giữ những trường hợp khác quyền/tenant/trạng thái. Báo cáo **distinct operations gained** và 429/503, số request lặp, tổng thời gian và gaps.

Khi vượt ngưỡng 429/503 do owner quy định, **dừng** và phối hợp khắc phục; không cố vượt rate limiting.

### 15.12. Đáp án L — HAR và fixture lifecycle

Không commit HAR thô. Thu request mẫu trong lab, lưu raw ở kho hạn chế quyền nếu cần, tạo bản **đã che Cookie, Authorization, Set-Cookie, bearer, CSRF và PII** cho seed catalogue. Test CI lấy secret từ secret manager, có namespace fixtures theo run, TTL hợp lý và cleanup trong bước luôn chạy; kiểm tra thật sự xóa/thu hồi tài nguyên test.

Khi nghi token lộ, dừng sử dụng và **revoke/rotate** theo quy trình; xác minh quyền artifact, audit truy cập và thông báo owner. Không xóa toàn bộ metadata route/method/revision/expected state khỏi báo cáo vì sẽ làm mất khả năng triage.

### 15.13. Tiêu chí hoàn thành bài thực hành

- Phân loại đúng **seed URL, API operation, fixture và guided workflow**.
- Hiểu một route discovered khác một operation verified.
- Có positive control hợp lệ trước mỗi negative authorization test.
- Biết sửa 400/404 do dữ liệu sai mà không tự làm giả “security pass”.
- Tính coverage đúng mẫu số và phân biệt các loại coverage.
- Biết chọn phương pháp cho SPA, stateful API, webhook/mutation và BOLA.
- Có stop rules phù hợp và không vượt scope để tối đa hóa số requests.
- Ghi provenance của spec/build, account, fixture và rule profile.
- Tách SAST findings, DAST evidence và triage.
- Thiết kế được CI gate khi seed, identity hoặc fixture bị lỗi.

## 16. Checklist triển khai DAST bằng seed và luồng có hướng dẫn

### A. Phạm vi và an toàn

- [ ] Target host/build, phương thức, đường dẫn và test window đã được owner phê duyệt.
- [ ] Không dùng production data, production admin account hoặc ID của người dùng thật.
- [ ] Crawler/Spider/Automation Context không mở rộng sang host bên thứ ba.
- [ ] Các hành động ghi/xóa/export/gửi notification được đánh giá tác động riêng.
- [ ] POST search chỉ được coi read-only khi contract và owner xác nhận.
- [ ] Rate, concurrency, pagination, depth, request budget và stop conditions rõ ràng.
- [ ] Có phương án dừng khi lockout, 429/503 tăng hoặc phát hiện traffic ngoài scope.
- [ ] Có phương án dọn fixture và thu hồi session sau scan.

### B. Seed inventory

- [ ] Mỗi seed có ID, route/operation, method, user, fixture, state, expected response.
- [ ] Seed có nguồn tin cậy: API spec, lab traffic, test case hoặc threat model.
- [ ] API schema trùng với build/deployment đang kiểm.
- [ ] Chỉ import operations nằm trong phạm vi, không để schema tự mở rộng scope.
- [ ] Không dùng route template với placeholder chưa thay khi cần positive execution.
- [ ] Không xem một URL dưới hai user là cùng một authorization assertion.
- [ ] Query parameters, request bodies và headers được chuẩn hóa theo business classes.
- [ ] Không tạo vô hạn page/filter/ID combinations hoặc enumerate object thật.
- [ ] Có danh sách seeds **READY/BLOCKED/NOT_TESTED** theo lý do cụ thể.

### C. Dữ liệu hợp lệ và test identity

- [ ] Tài khoản test mang đúng role, tenant và permissions.
- [ ] Session được kiểm trước/sau mỗi batch, không lẫn token giữa users.
- [ ] Mỗi object fixture có owner, tenant, state và scope chia sẻ rõ.
- [ ] Có dữ liệu cho cả list, search, detail và empty-state cases.
- [ ] Request JSON/form/query thỏa API contract cho positive path.
- [ ] Negative validation test được phân biệt khỏi business-path coverage.
- [ ] Positive control chạy được trước khi đánh giá BOLA/BFLA.
- [ ] Fixture có namespace theo run và không bị job khác thay đổi.
- [ ] Dọn data được thực hiện cả khi scanner/test fail.
- [ ] Không retry thao tác non-idempotent nếu không xác định server-side outcome.

### D. Guided workflow

- [ ] Mọi bước có precondition, actor, action, state, assertion và stop rule.
- [ ] Browser/SPA interactions cần thiết được thực hiện qua phương pháp được hỗ trợ.
- [ ] ZAP History thật có operation backend; không đếm HTML shell thành API result.
- [ ] Request có body hợp lệ được quan sát, không chỉ operation được import từ OpenAPI.
- [ ] Chuyển trạng thái nghiệp vụ được kiểm soát bằng harness/cô lập dữ liệu.
- [ ] Không để crawler tự gửi mutation chưa được duyệt.
- [ ] Với ca quyền, có actor–object positive và negative assertions.
- [ ] Nếu một bước dependency fail, bước sau không được tự báo PASS.
- [ ] Session expiry/identity mismatch làm phần sau phải được re-verify/rerun hợp lệ.

### E. Đo hiệu quả và CI

- [ ] Đã tách discovered, executed và verified coverage.
- [ ] Có route/operation inventory làm mẫu số; không tự làm nhỏ mẫu số để đạt ngưỡng.
- [ ] Có coverage theo actor, state và nhóm rủi ro khi cần.
- [ ] Dashboard không xem 0 alerts = 0 vulnerabilities hoặc scanner exit=0 = PASS.
- [ ] Seed readiness, fixture failures, auth gaps và blocked scope được báo rõ.
- [ ] Artifact/commit, API spec, test plan, ZAP/add-on versions và findings được gắn provenance.
- [ ] Scan-health gate và security findings gate được tách.
- [ ] Required checks thiếu evidence thì HOLD/exception theo policy, không tự fail-open.
- [ ] SAST Semgrep/CodeQL và DAST ZAP được correlation đúng build/source path.
- [ ] Secrets trong Cookie/Authorization và raw session bị che khi xuất report.
- [ ] CI job chạy code PR chưa tin cậy không giữ credentials quyền cao.
- [ ] Có regression fixture chứng minh scanner/test bị thiếu preconditions phải FAIL_SETUP.

## 17. Bảng quyết định nhanh: seed, data hay guided workflow?

| Tín hiệu | Chẩn đoán đầu tiên | Hành động ưu tiên |
|---|---|---|
| Scanner chỉ thấy /login | Auth/session hoặc seed landing sai | Verify identity và private seed |
| API có trong OpenAPI nhưng không request | Import chưa có input/flow phù hợp | Guided API request đúng schema |
| Response 400 liên tục | Input/body thiếu business invariants | Tạo valid fixture |
| Detail 404 khi dùng ID ngẫu nhiên | Fixture không có | Provision ID lab tồn tại |
| 200 HTML ở route SPA | Chưa chắc API backend được gọi | Quan sát XHR/fetch đúng role |
| 403 cho user B | Có thể permission, CSRF, WAF | Kiểm auth, route và tầng chặn |
| 401 sau một thời gian | Hết hạn session | Reauth + verify, đánh dấu gap |
| 1.000 request cùng operation | Pagination/filter duplicate | Giới hạn classes và request budget |
| Muốn test nhiều-step approval | Cần state transition có kiểm soát | Harness riêng, không generic active scan |
| ZAP 0 alerts, actor coverage thấp | Thiếu assurance | HOLD nếu required |
| SAST finding mới, staging chạy build cũ | Revision mismatch | Không đóng finding, test đúng artifact |
| Cleanup thất bại | Data lifecycle risk | Giữ gate theo policy và xử lý hậu quả |

## Tổng kết

**Tối ưu DAST bằng seed URL, dữ liệu hợp lệ và luồng kiểm thử có hướng dẫn** giúp chuyển từ cách quét dựa trên số lượng request sang một quy trình **đi tới đúng logic, bằng đúng user, với đúng dữ liệu và đúng trạng thái**. Seed URL tạo điểm bắt đầu; fixture bảo đảm API vượt qua tiền điều kiện hợp lệ; guided workflow kích hoạt các đường đi mà crawler không tự khám phá. Cả ba phải nằm trong **phạm vi được cấp phép và ngân sách an toàn**.

Trong module **DEVSECOPS_SAST_DAST**, **OWASP ZAP** giúp quan sát HTTP runtime, trong khi **Semgrep và CodeQL** giúp ưu tiên những handler/flow mã đáng kiểm tra. Một finding tĩnh chưa tự chứng minh lỗi runtime; một DAST report không có alert cũng không phủ định SAST nếu scanner chưa vào được route, còn mất phiên hoặc dùng sai fixture. Cần giữ riêng **discovered, executed và verified coverage**, phân loại **FAIL_FIXTURE/BLOCKED_AUTH/BLOCKED_SCOPE/INCONCLUSIVE**, và triage findings theo artifact, actor, action, object, state và evidence.

Đưa seed catalogue, fixture lifecycle và workflow assertions vào CI/CD cho phép **chạy lặp lại, đo lường và xử lý khoảng trống kiểm thử**. Thành công không phải là tạo nhiều URLs nhất, mà là **tăng lượng bằng chứng bảo mật có thể kiểm chứng với tác động thấp, trong đúng phạm vi và có hành động tiếp theo rõ ràng**.

