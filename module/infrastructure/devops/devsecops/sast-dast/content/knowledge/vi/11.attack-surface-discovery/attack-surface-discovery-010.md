# Đánh giá độ bao phủ theo route, phương thức, vai trò và hành trình

## 1. Vì sao danh sách URL không đủ để kết luận đã kiểm thử?

Một lượt quét **DAST (Dynamic Application Security Testing)** bằng OWASP ZAP có thể tìm thấy hàng trăm URL nhưng vẫn chưa thử chức năng quan trọng nhất của ứng dụng. Chẳng hạn cùng đường dẫn `/api/submissions/{id}` có thể hỗ trợ `GET`, `PATCH` và `DELETE` với chính sách khác nhau; cùng `GET /api/students/{id}/results` có thể trả dữ liệu hợp lệ cho học viên A nhưng phải từ chối học viên B; cùng `POST /api/submissions/{id}/submit` chỉ được phép khi bài nộp còn ở trạng thái `DRAFT`.

Vì vậy, việc **“tìm thấy một route”** không đồng nghĩa **“đã kiểm thử mọi phương thức, vai trò và trạng thái của route đó”**. Để đánh giá bề mặt tấn công có ý nghĩa, cần phân rã thành bốn chiều:

1. **Route:** đường vào nào tồn tại hoặc dự kiến tồn tại?
2. **Phương thức:** thao tác HTTP nào thực sự được hỗ trợ và có ý nghĩa bảo mật?
3. **Vai trò:** ai được phép gọi, gọi trên tài nguyên của ai, trong tenant/lớp học nào?
4. **Hành trình:** endpoint được sử dụng sau những bước nào, với trạng thái đầu/cuối ra sao?

Đây là bài thuộc chương **Khám phá bề mặt** của module `DEVSECOPS_SAST_DAST`. Kiến thức này giúp chọn nơi chạy ZAP/DAST, đối chiếu với **SAST** bằng Semgrep hoặc CodeQL khi cần nhìn đường mã, kiểm chứng cảnh báo và tổ chức các phép kiểm tra có khả năng truy vết trong CI/CD.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Tạo danh mục endpoint chuẩn hóa gồm host, route template, phương thức, xác thực, quyền và dữ liệu quan trọng.
- Xây **ma trận kiểm thử đa chiều** để không bỏ sót endpoint chỉ hoạt động với một vai trò hoặc trạng thái cụ thể.
- Phân biệt `discovered`, `reachable`, `exercised` và `verified` thay vì gom mọi thứ vào “đã quét”.
- Tính tỷ lệ độ bao phủ theo tập ca hợp lệ và giải thích giới hạn của số liệu.
- Xác định khoảng trống do crawler, đăng nhập, CSRF, feature flag, API spec hoặc nghiệp vụ nhiều bước.
- Chọn kiểm tra DAST, API/integration test và SAST bổ sung; thiết kế quality gate CI/CD dựa trên bằng chứng, không chỉ số alert.

## 2. Mô hình bốn chiều

Một **ca kiểm thử dự kiến** có thể được mô tả dưới dạng:

\[
C = (\text{asset},\ \text{route},\ \text{method},\ \text{role},\ \text{journey/state},\ \text{scenario})
\]

Trong đó:

| Chiều | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Asset và route** | Yêu cầu tới host/service nào và đường dẫn được ánh xạ ra sao? | `learning-api: /api/students/{id}/results` |
| **HTTP method** | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` hoặc phương thức có ý nghĩa nào? | `GET` đọc kết quả, `PATCH` chỉnh sửa |
| **Role và phạm vi dữ liệu** | Ai gọi? Đối tượng thuộc chính mình, người khác, lớp mình hoặc tenant khác? | Học viên A đọc điểm A/B; giảng viên xem điểm lớp phụ trách |
| **Hành trình/trạng thái** | Điều kiện trước đó là gì? Lời gọi làm đổi dữ liệu hoặc quyền ra sao? | `DRAFT → SUBMITTED`, token hết hạn, bài đã chấm |
| **Scenario/kỳ vọng** | Kiểm tra điều gì, kết quả nào chứng minh kiểm soát đúng? | `studentA` đọc dữ liệu của B phải bị từ chối, không lộ nội dung |

Các tổ hợp không phải lúc nào cũng có nghĩa. Ví dụ role khách có thể **không được phép tạo bài nộp**, nhưng đó vẫn là một ca **âm** cần xác minh ở endpoint nhạy cảm; trái lại không cần nhân mọi phương thức HTTP với mọi route không hỗ trợ chúng. Hãy xây tập **ca hợp lệ/quan trọng dựa trên hợp đồng API và rủi ro**, thay vì lấy tích Đề-các vô điều kiện để tạo hàng nghìn ca giả.

### 2.1. Hai câu hỏi tách biệt

- **Bề mặt đã khám phá (inventory/discovery coverage):** những route và phương thức dự kiến đã được nhận diện hết chưa?
- **Bề mặt đã kiểm chứng (test/verification coverage):** các tổ hợp role, state và kịch bản quan trọng đã được chạy và có assertion đạt yêu cầu chưa?

Không nên trả lời câu thứ hai bằng cách đưa ra số route crawler tìm thấy.

## 3. Chiều 1 — Route: thống kê theo mẫu đường dẫn và tài sản

Một route nên được ghi theo **mẫu đường dẫn**, không phải theo từng ID cụ thể. `GET /api/students/101/results` và `GET /api/students/202/results` thường thuộc cùng một route template `/api/students/{id}/results`, nhưng hai ID có thể tạo **hai ca kiểm thử quyền khác nhau**.

### 3.1. Các trường nên có trong danh mục

| Thuộc tính | Ví dụ | Lý do cần |
| --- | --- | --- |
| Asset/environment | `learning-api / staging` | Tránh trộn endpoint production, staging hoặc host khác |
| Scheme, host, base path | `https://api.example.test/api` | Giới hạn scope quét chính xác |
| Route template | `/students/{id}/results` | Nhóm các URL cùng chức năng |
| API version | `/v1`, `/v2` | Các phiên bản có thể triển khai kiểm soát khác nhau |
| Entry point type | HTTP, GraphQL operation, WebSocket upgrade, webhook | Không phải mọi điểm vào là URL GET bình thường |
| Chủ sở hữu | Nhóm học tập, nhóm quản trị | Biết ai duyệt scope và khắc phục lỗi |
| Auth policy | Công khai, yêu cầu phiên, role/claim cụ thể | Thiết kế ca hợp lệ và ca từ chối |
| Risk/data | Điểm số, tài khoản, tệp tải lên, token | Ưu tiên độ sâu kiểm thử |
| Source inventory | OpenAPI, gateway, Spring mapping, log đã khử nhạy cảm | Biết route đến từ đâu và mức tin cậy |
| Deployment state | Có trên build hiện tại, feature flag, deprecated | Tránh gọi một route chưa triển khai là lỗi quét |

### 3.2. Nguồn dùng để tạo danh mục route

Có thể đối chiếu các nguồn **đã được nhóm sở hữu phê duyệt**:

1. **OpenAPI/Swagger hoặc hợp đồng API:** route, method, schema, security requirement, response kỳ vọng. Đặc tả có thể cũ hoặc thiếu route nội bộ.
2. **Gateway/Ingress/Reverse proxy:** host, version prefix, rewrite, route được công khai; không cho biết mọi luồng bên trong service.
3. **Spring Controller mappings:** `@RequestMapping`, `@GetMapping`, `@PostMapping` và security configuration; SAST/code review hỗ trợ phân biệt route tồn tại trong code và route có triển khai.
4. **Lịch sử HTTP có quyền truy cập:** request được gửi từ UI, client test hoặc proxy; cho thấy endpoint đã chạy nhưng có thể thiếu nhánh hiếm.
5. **ZAP traditional/AJAX spider và API import:** mở rộng discovery, nhưng phụ thuộc session, JS, link và đặc tả đầu vào.
6. **Sơ đồ dữ liệu/luồng nghiệp vụ:** webhook, upload, worker, queue consumer và job không thể chỉ tìm qua crawler HTTP.

**Đừng tự quét host hoặc domain không được cấp phép.** Một endpoint được liệt kê trong spec nhưng nằm ngoài scope hiện tại cần ghi `out-of-scope`; không tự mở rộng đích quét.

### 3.3. Xử lý khác biệt giữa danh mục và thực tế

| Quan sát | Cách ghi nhận đúng | Bước tiếp theo |
| --- | --- | --- |
| Có trong spec nhưng không thấy trong ZAP | `undiscovered-by-DAST` | Kiểm tra auth, method, feature flag, origin, cấu hình API import |
| ZAP thấy endpoint nhưng không có trong spec | `unmapped-route` | Xác minh host và quyền sở hữu, hỏi nhóm API, cập nhật inventory |
| Có trong mã nhưng không deployed ở staging | `not-deployed-in-target` | Không tính như route staging đã kiểm thử; đưa vào scope build/phát hành tương ứng |
| Route bị gateway chặn | `blocked / unreachable` | Xác định đúng policy hay lỗi cấu hình; không đồng nghĩa đã xác minh backend |
| Route chỉ phục vụ queue/worker nội bộ | `not-http-dast` | Giao cho SAST và integration/security test phù hợp |

## 4. Chiều 2 — HTTP method: cùng đường dẫn không cùng hành vi

HTTP method không chỉ là nhãn giao thức: nó thường quyết định loại thao tác và kiểm soát cần kiểm tra.

| Method | Ý nghĩa thường gặp | Kiểm soát đặc biệt cần đánh giá |
| --- | --- | --- |
| **GET** | Lấy tài nguyên, kỳ vọng không thay đổi trạng thái nghiệp vụ | Authentication/authorization, lộ dữ liệu, IDOR, cache và xử lý query |
| **POST** | Tạo tài nguyên hoặc thực hiện hành động | Chống CSRF khi dùng cookie tự gửi, validation, quyền thao tác, idempotency theo nghiệp vụ |
| **PUT** | Thay thế/cập nhật tài nguyên theo hợp đồng | Ownership, mass assignment, trạng thái hợp lệ và dữ liệu không được sửa |
| **PATCH** | Cập nhật một phần | Whitelist thuộc tính, ràng buộc dữ liệu, quyền theo trường nhạy cảm |
| **DELETE** | Xóa tài nguyên | Đúng role, đúng đối tượng, phê duyệt nếu cần, chống thao tác ngoài ý muốn |
| **HEAD** | Lấy metadata response không có body, khi được server hỗ trợ | Không lộ dữ liệu qua header, xác thực tương ứng route |
| **OPTIONS** | Hỗ trợ capability/preflight theo thiết kế | CORS cấu hình phù hợp; không suy ra các method được phép từ CORS đơn thuần |

Theo semantics HTTP, `GET` và `HEAD` được coi là safe methods và `PUT`, `DELETE` được kỳ vọng idempotent, nhưng **ứng dụng triển khai sai vẫn có thể tạo side effect**. Kiểm thử không nên gửi `GET` tới endpoint làm xóa dữ liệu chỉ vì đó là method “an toàn”; phải xét hành vi thực tế và phê duyệt scope.

### 4.1. Ví dụ cùng route, khác method

```http
GET /api/submissions/501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
```

```http
PATCH /api/submissions/501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
Content-Type: application/json

{"title":"New title"}
```

Hai phép thử không thể thay thế cho nhau. `GET` phải kiểm tra **quyền xem** và các trường phản hồi; `PATCH` phải kiểm tra **quyền sửa**, trường được phép cập nhật, state của bài nộp và kết quả lưu. Một công cụ chỉ gửi GET rồi báo “route đã test” đang bỏ sót kiểm soát của PATCH.

### 4.2. Những lỗi đo độ phủ theo method

- Đếm một route là “đã quét” khi mới thử `GET` và chưa biết `POST`/`PATCH`.
- Dựa vào `OPTIONS` hoặc header `Allow` để suy ra mọi method được bảo vệ đúng.
- Quên các endpoint có **cùng path nhưng handler khác theo media type**, version hoặc query routing.
- Không kiểm tra kết quả của method không được hỗ trợ, chẳng hạn yêu cầu nên được từ chối theo chính sách.
- Gửi `DELETE`/`POST` trong active scan trên dữ liệu không thể phục hồi mà chưa có phê duyệt.

Khi đánh giá, ghi **route + method** là đơn vị cơ bản. Từ đó mới phân nhỏ tiếp theo role và hành trình.

## 5. Chiều 3 — Vai trò, danh tính, đối tượng và tenant

**Đăng nhập thành công không đồng nghĩa có quyền với mọi đối tượng.** Một người dùng hợp lệ có thể bị từ chối với bản ghi của người khác; giảng viên có thể chỉ xem lớp được phân công; tài khoản quản trị có các quyền tác động khác học viên.

### 5.1. Đừng chỉ phân loại “user” và “admin”

| Persona thử nghiệm | Danh tính và dữ liệu | Kịch bản cần có |
| --- | --- | --- |
| **Guest** | Không đăng nhập | Endpoint riêng tư phải từ chối |
| **Student A** | Học viên A, lớp L1, dữ liệu riêng A | Đọc/sửa tài nguyên của A khi đúng trạng thái |
| **Student B** | Học viên B, lớp L1 hoặc L2 | A thử truy cập tài nguyên B phải bị từ chối nếu không được phép |
| **Teacher G1** | Giảng viên phụ trách lớp L1 | Được xem dữ liệu L1 theo chính sách, không được truy cập L2 |
| **Teacher G2** | Giảng viên không phụ trách L1 | Từ chối thao tác trên tài nguyên L1 |
| **Admin (test)** | Chỉ quyền quản trị thuộc phạm vi | Có quyền cần thiết, bị hạn chế ở thao tác vượt chính sách |
| **Service/worker identity** | Token/identity dùng giữa dịch vụ | Chỉ gọi operation được cấp, không thể giả lập tùy tiện qua cookie user |

Đây là các tài khoản **thử nghiệm do nhóm quản lý**, không phải tài khoản thật của người dùng. Các vai trò có thể khác tùy ứng dụng; phải dựa vào **chính sách quyền thực tế**.

### 5.2. Phân biệt xác thực và ủy quyền

```mermaid
flowchart LR
    A["Request + cookie/token"] --> B{"Đã xác thực?"}
    B -->|"Không"| C["401/redirect theo hợp đồng"]
    B -->|"Có"| D{"Role/permission cho hành động?"}
    D -->|"Không"| E["403/404 theo policy"]
    D -->|"Có"| F{"Được phép với đối tượng/tenant/state?"}
    F -->|"Không"| E
    F -->|"Có"| G["Thực thi nghiệp vụ được phép"]
```

Đối với API, `401` thường biểu thị thiếu thông tin xác thực hợp lệ, `403` biểu thị không được phép; `404` cũng có thể được dùng để không tiết lộ sự tồn tại của đối tượng theo hợp đồng. **Kết luận bảo mật** phải dựa vào việc dữ liệu/hành động bị từ chối, không bắt buộc mọi hệ thống phải trả cùng một mã trạng thái.

### 5.3. Kiểm thử quyền theo đối tượng

Giả sử `GET /api/students/{id}/results` được bảo vệ bằng session của Student A:

| Case | ID được yêu cầu | Quyền dự kiến | Kỳ vọng |
| --- | --- | --- | --- |
| A đọc điểm A | `studentA.id` | Cho phép | Dữ liệu đúng học viên A |
| A đọc điểm B | `studentB.id` | Từ chối | Không lộ dữ liệu B |
| Guest đọc điểm A | `studentA.id` | Từ chối | Không trả dữ liệu nhạy cảm |
| G1 đọc điểm A trong L1 | `studentA.id` | Theo chính sách lớp | Trả dữ liệu có giới hạn thích hợp |
| G2 đọc điểm A ngoài lớp phụ trách | `studentA.id` | Từ chối | Không lộ dữ liệu A |

**BOLA/IDOR** khó đánh giá chỉ bằng spider: công cụ cần biết ID nào thuộc người A/B và quan hệ nào được phép. DAST có thể quan sát phản hồi, nhưng **API test có dữ liệu mẫu và assertion rõ ràng** thường đáng tin hơn để chứng minh quyền theo đối tượng.

### 5.4. Những yếu tố quyền ngoài role

Một hệ thống còn có **scope/claim**, trạng thái tài khoản, quyền theo trường dữ liệu, tenant, vùng dữ liệu, chủ sở hữu tài nguyên, quan hệ giảng viên–lớp, quyền ủy quyền tạm thời và feature flag. Nếu chỉ có một tài khoản “admin”, hệ thống dễ có độ phủ nhìn như cao nhưng **không test ranh giới quyền của người dùng thường**.

## 6. Chiều 4 — Hành trình và trạng thái nghiệp vụ

**Hành trình (journey)** là chuỗi hành động có ý nghĩa nghiệp vụ; kết quả bước trước có thể quyết định quyền và kết quả bước sau.

Trong nền tảng học tập giả định:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Tạo bài nộp
    DRAFT --> UPLOADED: Tải file
    UPLOADED --> SUBMITTED: Xác nhận nộp
    SUBMITTED --> GRADING: Job chấm điểm
    GRADING --> GRADED: Lưu kết quả
    GRADED --> [*]
```

Một lời gọi `POST /api/submissions/{id}/submit` ở trạng thái `DRAFT` có thể được phép, nhưng lời gọi tương tự ở `GRADED` phải bị từ chối. Nếu ZAP chưa tạo được bài nộp, thiếu token CSRF hoặc chưa upload file, yêu cầu tới submit có thể trả `409` vì **sai tiền điều kiện**, không chứng minh chính sách submit an toàn.

### 6.1. Ma trận hành trình có ý nghĩa

| Journey | Trước thao tác | Method + route | Role | Kỳ vọng sau thao tác |
| --- | --- | --- | --- | --- |
| **J-01 Tạo bài** | Chưa có bài nộp | `POST /api/submissions` | Học viên A | Tạo `DRAFT` thuộc A |
| **J-02 Upload** | `DRAFT` thuộc A | `POST /api/submissions/{id}/files` | Học viên A | Tệp mẫu được lưu; quyền sở hữu giữ nguyên |
| **J-03 Nộp bài** | `UPLOADED` thuộc A | `POST /api/submissions/{id}/submit` | Học viên A | Chuyển `SUBMITTED` đúng một lần |
| **J-04 Gọi lại nộp** | Đã `SUBMITTED` | Cùng POST | Học viên A | Bị từ chối hoặc idempotent theo hợp đồng, không tạo bản ghi lỗi |
| **J-05 Sửa bài người khác** | `DRAFT` thuộc B | `PATCH /api/submissions/{id}` | Học viên A | Không thay đổi dữ liệu B |
| **J-06 Chấm điểm** | `SUBMITTED` | `POST /api/submissions/{id}/grade` | Giảng viên đúng lớp | Được chấm theo chính sách |
| **J-07 Chấm trái quyền** | `SUBMITTED` | Cùng POST | Học viên A | Không chấm và không thay đổi trạng thái |
| **J-08 Xem kết quả** | `GRADED` | `GET /api/submissions/{id}/result` | Chủ sở hữu/giảng viên có quyền | Trả trường dữ liệu phù hợp |

Một bộ DAST chỉ quét `J-08` chưa chứng minh các chuyển trạng thái trước đó an toàn. Hãy lưu **precondition, hành động, assertion trên response và postcondition ở server**.

### 6.2. Xử lý luồng bất đồng bộ

`POST /submit` có thể trả `202 Accepted` rồi đưa job vào queue. Điều đó chỉ nói hệ thống **đã tiếp nhận yêu cầu** theo hợp đồng, không bảo đảm worker đã xử lý đúng. Cần:

1. Ghi ID bài nộp và correlation ID không chứa bí mật.
2. Poll API trạng thái có giới hạn hoặc dùng test hook được cấp phép.
3. Kiểm tra job chuyển `SUBMITTED → GRADING → GRADED` theo chính sách.
4. Kiểm tra kết quả, số lần ghi và quyền với dữ liệu mẫu.
5. Phân biệt lỗi HTTP, lỗi worker và lỗi logic chuyển trạng thái trong báo cáo.

DAST thuần HTTP có thể không nhìn được queue/worker. SAST cho code consumer, integration test và quan sát nội bộ đã được phân quyền là biện pháp bổ trợ.

### 6.3. Phiên và token cũng là trạng thái

Một hành trình có thể gồm `anonymous → logged-in → privilege changed → logged-out`. Cần kiểm tra:

- Request trước login bị từ chối ở endpoint riêng tư.
- Session ID được thay mới khi đăng nhập hoặc nâng quyền theo thiết kế.
- Cookie/token hết hạn được từ chối.
- Logout thu hồi phiên phía máy chủ; thử lại session cũ trên tài khoản test không còn quyền.
- CSRF token hoặc bước re-authentication được áp dụng cho thao tác nhạy cảm khi kiến trúc yêu cầu.

Một lượt quét chạy bằng **một cookie hợp lệ duy nhất** có thể bỏ sót phần lớn hành trình phiên.

## 7. Định nghĩa các mức độ bao phủ, tránh báo cáo mơ hồ

Đối với từng **ca kiểm thử** thuộc tập đã lên kế hoạch, ghi hai loại thông tin: mức tiến triển đã đạt được và trạng thái kết luận.

### 7.1. Các mức tiến triển

| Mức | Ý nghĩa | Ví dụ bằng chứng |
| --- | --- | --- |
| **Discovered** | Công cụ hoặc inventory biết route/method | Có trong OpenAPI hoặc ZAP site tree |
| **Reachable** | Có thể gửi request tới chức năng đích trong context đúng | Không chỉ nhận trang đăng nhập hay redirect sai |
| **Exercised** | Đã chạy kịch bản với role, input và precondition theo kế hoạch | Request/response, ID fixture, thời điểm |
| **Asserted** | Có so sánh với hành vi mong đợi, kể cả trạng thái dữ liệu | Test assertion cho quyền, status, body, state |
| **Verified** | Kết luận đã được kiểm tra và có bằng chứng đủ, người/tiêu chí đánh giá rõ | Kết quả pass/fail đã xác minh hoặc finding được tái hiện |

Không mặc định **Verified = không có lỗ hổng**. Một case đã kiểm chứng có thể **fail vì phát hiện lỗi thật**; nó vẫn được tính là đã kiểm chứng về mặt coverage, đồng thời là finding cần xử lý.

### 7.2. Các trạng thái không đủ độ phủ

- **Not-tested:** ca thuộc phạm vi nhưng chưa chạy.
- **Blocked:** login/OTP, thiếu fixture, lỗi môi trường hoặc CSRF khiến test không chạm mục tiêu.
- **Partial:** chỉ chạy được một phần journey hoặc chưa xác minh hậu điều kiện.
- **Out-of-scope:** không được cấp quyền kiểm thử; được xác nhận bởi owner.
- **Not-applicable:** tổ hợp không được hợp đồng hỗ trợ hoặc không tồn tại ở bản build này.
- **Scan-failed/incomplete:** công cụ lỗi, timeout hoặc import/crawl không hoàn tất.

Một case `Blocked` **không được tính là Passed**; một case `Not-applicable` chỉ được loại khỏi mẫu số khi đã có lý do và người duyệt, không phải vì muốn làm tỷ lệ đẹp hơn.

## 8. Lập ma trận route × method × role × journey

Trong thực tế, không nên dùng một bảng khổng lồ chỉ để nhân mọi role với mọi endpoint. Hãy tạo **ca theo rủi ro và điều kiện hợp lệ**. Mỗi ca có mã định danh ổn định, ví dụ:

| Case ID | Route + method | Role / đối tượng | Journey/state | Kiểm soát cần xác minh | Mức |
| --- | --- | --- | --- | --- | --- |
| **C01** | `GET /api/me` | Guest | Anonymous | Không tiết lộ dữ liệu | Verified |
| **C02** | `GET /api/me` | Student A | Logged in | Trả đúng danh tính A | Verified |
| **C03** | `GET /api/students/{id}/results` | A / dữ liệu B | GRADED | Từ chối BOLA | Asserted |
| **C04** | Cùng route GET | Teacher G1 / lớp L1 | GRADED | Được xem đúng lớp | Exercised |
| **C05** | Cùng route GET | Teacher G2 / lớp L1 | GRADED | Từ chối ngoài lớp | Not-tested |
| **C06** | `POST /api/submissions/{id}/submit` | A / bài A | UPLOADED | Chuyển state đúng | Verified |
| **C07** | Cùng route POST | A / bài A | GRADED | Không nộp lại trái trạng thái | Blocked |
| **C08** | `PATCH /api/submissions/{id}` | A / bài B | DRAFT | Không sửa dữ liệu của B | Partial |
| **C09** | `DELETE /api/submissions/{id}` | Guest | DRAFT | Không xóa dữ liệu | Not-tested |
| **C10** | Worker chấm điểm | Service account | SUBMITTED | Chỉ xử lý job được cấp quyền | Integration test planned |

**C10 không phải ca DAST HTTP**; đưa vào bảng liên kết coverage tổng thể nhưng loại khỏi **mẫu số DAST HTTP** và giao trách nhiệm cho lớp test thích hợp. Điều này giúp không “gian lận” bằng cách tính một thành phần không thể quét qua HTTP là lỗi hiệu năng của ZAP.

### 8.1. Một bản ghi ca kiểm thử tối thiểu

```yaml
case_id: "C08"
asset: "learning-api-staging"
method: "PATCH"
route: "/api/submissions/{id}"
persona: "student-A"
target_fixture: "submission-owned-by-student-B"
journey: "submission-edit"
precondition:
  state: "DRAFT"
  owner: "student-B"
expected:
  authorization: "deny"
  target_unchanged: true
priority: "high"
coverage:
  discovery: true
  reachable: true
  exercised: true
  asserted: false
  verified: false
  status: "partial"
evidence:
  request_ref: "redacted-run-reference"
  response_ref: "redacted-run-reference"
  state_check: "pending"
owner: "application-security-team"
```

Đây là dữ liệu **giả định**, không phải báo cáo quét thực. Thông tin token, cookie và dữ liệu cá nhân phải được thay bằng ID tham chiếu đã khử nhạy cảm; fixture được làm mới giữa các lần chạy để kết quả không phụ thuộc lẫn nhau.

## 9. Tính và diễn giải coverage đúng mẫu số

### 9.1. Đếm theo tập ca hợp lệ đã được phê duyệt

Gọi `N` là số ca thuộc phạm vi, được chọn theo rủi ro và đã duyệt. Các ca `Not-applicable` hoặc `Out-of-scope` được ghi rõ riêng, không âm thầm đưa vào hoặc loại khỏi mẫu số. Ví dụ với **24 ca DAST HTTP** có ý nghĩa:

- 24 ca đã lên kế hoạch và nằm trong scope.
- 22 ca có thông tin route/method trong inventory.
- 20 ca được gửi request tới đúng chức năng và đã `Exercised`.
- 15 ca có assertion hợp lệ (`Asserted`).
- 13 ca đã `Verified` sau đối chiếu bằng chứng.

Khi các cấp được định nghĩa lồng nhau trên **cùng tập 24 ca**:

\[
\text{Discovery coverage}=\frac{22}{24}\times100\%\approx91{,}7\%
\]

\[
\text{Execution coverage}=\frac{20}{24}\times100\%\approx83{,}3\%
\]

\[
\text{Assertion coverage}=\frac{15}{24}\times100\%=62{,}5\%
\]

\[
\text{Verified coverage}=\frac{13}{24}\times100\%\approx54{,}2\%
\]

Các tỷ lệ là **ví dụ minh họa**, không phải số liệu của ứng dụng đang tồn tại. Chúng cho thấy nếu chỉ báo **91,7% discovery**, đội ngũ có thể hiểu nhầm mức kiểm chứng thực tế: mới khoảng **54,2%** ca được xác minh.

### 9.2. Đếm route riêng với số ca role/journey

Nếu có 10 cặp route–method và ZAP biết 8 cặp, `route–method discovery` là `8/10`, **không phải `22/24`**. Hai chỉ số có **mẫu số và mục đích khác nhau**:

| Chỉ số | Mẫu số | Điều nó chứng minh | Điều nó không chứng minh |
| --- | --- | --- | --- |
| Route coverage | Route template dự kiến thuộc scope | Độ đầy đủ danh mục đường vào | Đúng HTTP method hoặc quyền |
| Route–method coverage | Các cặp route–method được hỗ trợ | Đã khám phá thao tác nào | Kiểm tra được role/state hay chưa |
| Role/ownership coverage | Các ca phân quyền được duyệt | Thử được ranh giới vai trò/đối tượng | Có đi qua chuỗi nghiệp vụ trước đó không |
| Journey coverage | Kịch bản/transition có tiền điều kiện | Test được luồng nhiều bước | Mọi phép injection trên từng tham số |
| Verified scenario coverage | Bộ ca cần xác minh | Bằng chứng kiểm soát cụ thể | Không có lỗ hổng ngoài tập ca |

### 9.3. Trọng số theo rủi ro

Khi có nhiều endpoint ít nhạy cảm và một endpoint quản trị quan trọng, tỷ lệ đếm đơn thuần có thể gây hiểu nhầm. Có thể dùng thước đo bổ sung:

\[
\text{Risk-weighted coverage}
=\frac{\sum_{i\in\text{verified}}w_i}
{\sum_{i\in\text{in-scope}}w_i}\times100\%
\]

Trong đó `w_i` là **trọng số nội bộ được phê duyệt trước**, ví dụ 3 cho ca rất nhạy cảm, 2 cho trung bình và 1 cho thấp. Đây **không phải CVSS hay xác suất khai thác**. Giữ cả tỷ lệ không trọng số lẫn trọng số và công bố cách chọn `w_i`; không được đổi trọng số sau khi thấy kết quả để tạo chỉ số tốt.

Một ca chưa thực thi nhưng có rủi ro cao cần ưu tiên kế hoạch bổ sung, không được “bù” bằng hàng chục ca ít rủi ro.

## 10. Cách dùng ZAP để thu thập bằng chứng thực tế

### 10.1. Phân biệt các nguồn coverage của ZAP

| Cơ chế | Đóng góp | Giới hạn |
| --- | --- | --- |
| **Passive scan** | Đánh giá response/header/cookie đã quan sát | Không chứng minh đã thực hiện thao tác chủ động với mọi tham số |
| **Traditional spider** | Khám phá liên kết và route từ web | Khó thấy route không có link và hành trình JS |
| **AJAX spider** | Hỗ trợ khám phá giao diện động bằng tương tác trình duyệt | Còn phụ thuộc role, state và UI flow |
| **Import OpenAPI/GraphQL** | Đưa thêm operation vào inventory/scan khi được hỗ trợ | Không cung cấp fixture nghiệp vụ hoặc quyền cho từng đối tượng |
| **Context/Users/Authentication** | Duy trì scope và trạng thái đăng nhập để truy cập route bảo vệ | Cấu hình sai có thể khiến mọi request bị redirect về login |
| **Active scan (được phép)** | Thử những vấn đề bảo mật cần payload/hành vi runtime | Có thể thay đổi dữ liệu, gây tải; không tự hiểu quyền nghiệp vụ |
| **Manual/API test** | Kiểm tra journey, role/tenant và state có kỳ vọng rõ | Cần con người thiết kế và duy trì dữ liệu thử |

Một route có trong site tree ZAP thường mới chứng minh `discovered`. Để coi là `exercised` theo case C08, phải có request `PATCH` bằng đúng Student A trên bản ghi thuộc Student B khi đang `DRAFT`, và ghi response; để `verified` còn cần kiểm tra bản ghi B **không thay đổi**.

### 10.2. Trước khi tin kết quả authenticated scan

Xác nhận:

1. Context chỉ chứa host và path **được cấp phép**.
2. Tài khoản mẫu được cấu hình đúng role, tenant, quyền và dữ liệu.
3. Login/session flow thực sự hoạt động; endpoint `/api/me` trả đúng tài khoản thay vì trang login.
4. Phiên không hết hạn giữa scan mà không được phát hiện; token/CSRF token được xử lý đúng.
5. Route chỉ tồn tại dưới feature flag được đánh dấu và điều kiện kích hoạt được ghi.
6. Không có redirect sang host ngoài phạm vi; không gửi credential đến môi trường khác.
7. Active scan chỉ thực hiện trong phạm vi và mức tải được duyệt, có dữ liệu thử nghiệm và khả năng hoàn nguyên.

**Scan thành công về mặt kỹ thuật** không đồng nghĩa đăng nhập được hoặc đã chạy hết journey. Nếu phần lớn request có `302` về login hoặc `403` do token CSRF sai, ghi `coverage-blocked` thay vì `passed`.

### 10.3. Có nên quét toàn bộ method?

Không gửi thử `DELETE`, `PUT`, `PATCH` hoặc `POST` nhạy cảm bừa bãi để “đạt 100%”. Phải thiết kế dữ liệu fixture, cách tạo lại trạng thái, role hạn quyền, giới hạn tốc độ và điều kiện dừng. Với endpoint xóa hoặc xuất dữ liệu hàng loạt, ưu tiên API/integration test trên môi trường cô lập có thể phục hồi. Những endpoint ngoài phê duyệt đánh dấu `out-of-scope` và ghi chủ sở hữu quyết định.

## 11. Xây kịch bản kiểm thử có assertion

Một ca đạt chất lượng cần tách **tiền điều kiện**, **hành động**, **hậu điều kiện** và **cách quan sát**.

### 11.1. Case ủy quyền: Student A không sửa bài của B

**Tiền điều kiện:** bài `submission-B-001` thuộc B, ở trạng thái `DRAFT`. Student A đã đăng nhập đúng môi trường thử nghiệm. API có phương thức PATCH được hỗ trợ.

**Thực thi minh họa** bằng request test đã được phép:

```http
PATCH /api/submissions/submission-B-001 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
Content-Type: application/json

{"title":"Title from unauthorized test"}
```

**Kỳ vọng:** API từ chối theo hợp đồng (thường `403` hoặc `404`), **không thay đổi tiêu đề** bài B. Nếu response là `403` nhưng dữ liệu vẫn bị cập nhật do xử lý sai transaction, kiểm soát vẫn thất bại.

**Bằng chứng:** mã request thử nghiệm, role, ID fixture giả lập, status/body đã khử nhạy cảm và trạng thái bài B trước/sau. Không lưu bearer token gốc.

### 11.2. Case state: nộp lại bài đã chấm

**Tiền điều kiện:** bài A đã `GRADED`. Gửi `POST /submit` bằng chính chủ sở hữu A. Xác minh không tạo event chấm lại, không ghi đè điểm và trạng thái giữ theo chính sách. Một request đơn lẻ trả `409` chỉ có ý nghĩa nếu chắc rằng bài đang `GRADED` và endpoint thực sự nhận request.

### 11.3. Case session: token đã bị thu hồi

**Tiền điều kiện:** dùng tài khoản thử nghiệm tạo session, sau đó logout và xác minh server thu hồi. Gửi lại request bằng ID phiên cũ **do nhóm tạo cho chính mình**; kỳ vọng không truy cập được tài nguyên. Không dùng session thật từ người khác và không công bố cookie.

### 11.4. Case API phản hồi bất đồng bộ

**Tiền điều kiện:** một bài nộp có trạng thái và dữ liệu mẫu được xác định. Gửi request tạo job; nếu nhận `202`, poll endpoint trạng thái với giới hạn số lần. Kết luận sau khi quan sát transition hoặc lỗi có căn cứ, không mặc định `202` nghĩa là nghiệp vụ đã hoàn tất.

## 12. Sai dương, bỏ sót và khoảng trống độ phủ

### 12.1. Phân biệt đúng ba hiện tượng

| Hiện tượng | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **False positive** | ZAP cảnh báo lỗ hổng nhưng kiểm tra độc lập chứng minh kiểm soát phù hợp loại bỏ nguy cơ được báo | Ghi bằng chứng phản bác, phạm vi và reviewer; không chỉ nói “test không lỗi” |
| **False negative** | Có lỗi được xác nhận trong kịch bản thuộc phạm vi scanner/rule lẽ ra cần tìm, nhưng không báo | Phân tích cấu hình, luồng scan, rule, dữ liệu thử và cập nhật test |
| **Coverage gap** | Endpoint chưa được crawler thấy, không đăng nhập được, thiếu role hoặc thiếu state | Ghi `not-tested/blocked`, bổ sung inventory/fixture hoặc giao loại test phù hợp |

Một lỗi **BOLA** được API test phát hiện nhưng ZAP active scan chung không báo có thể là **khoảng trống test nghiệp vụ**; không nhất thiết là false negative của một rule ZAP vốn không được thiết kế để hiểu quyền sở hữu bản ghi. Tương tự, SAST báo nguy cơ ở code nhưng DAST chưa tới nhánh đó không chứng minh SAST sai.

### 12.2. Những tình huống tạo cảm giác độ phủ giả

- Chỉ lấy phần trăm URL spider đã thấy, bỏ qua HTTP method.
- Thử route bằng tài khoản admin rồi xem như đã kiểm tra role học viên.
- Dùng một ID thuộc A cho mọi test, không có thử nghiệm tài nguyên của B.
- Không khởi tạo state/fixture trước request, nên mọi luồng đều bị từ chối ở validation.
- Xem HTTP status là tiêu chí duy nhất, không kiểm tra hậu điều kiện ở server.
- Đếm `out-of-scope` và `not-applicable` là pass để tăng tỷ lệ.
- Lấy `0 High alerts` làm tiêu chí bao phủ thay cho số case có assertion.
- Đếm worker/queue như đã được ZAP quét chỉ vì API tạo job trả `202`.
- Gộp kết quả nhiều build hoặc nhiều môi trường rồi báo một tỷ lệ chung không gắn commit.

## 13. Dùng SAST và kiểm thử tích hợp để bổ sung route coverage

### 13.1. SAST giúp nhìn phần DAST không thấy

Với ứng dụng Java/Spring, rà Controller mappings và đường code vào Service/Repository có thể phát hiện:

- Route có trong code nhưng không xuất hiện ở spider/API spec.
- Nhánh chức năng có xử lý input nguy hiểm dù UI không mở nó.
- Controller dùng `@PostMapping` hoặc `@PatchMapping` nhưng inventory chỉ ghi GET.
- Điểm vào không HTTP: consumer queue, scheduled job, CLI hoặc import file.
- Đường `request → service → SQL/shell/file/HTTP client` cần quy tắc Semgrep/CodeQL.

**Giới hạn:** SAST không tự chứng minh route đã được deploy, gateway cho đi qua, hoặc user có thể chạm nhánh đó. Cần đối chiếu **commit/build/runtime** với DAST.

Ví dụ chạy khảo sát SAST trên đúng repo được phép:

```bash
semgrep scan --config auto --json --output semgrep-results.json .
```

Chọn rule và cấu hình theo ngôn ngữ/framework đang dùng, ghi phiên bản, phạm vi và giới hạn phân tích. CodeQL cần database/build chứa đúng module và query suite; kết quả `0 findings` không đo trực tiếp độ phủ route–role–journey.

### 13.2. API/integration test giúp kiểm tra hậu điều kiện

Ví dụ kiểm tra quyền bằng Spring Security Test (mã minh họa, cần cấu hình fixture/import phù hợp dự án):

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentA_cannot_read_studentB_result() throws Exception {
    mockMvc.perform(get("/api/students/{id}/results", studentBId))
           .andExpect(status().isForbidden());
}
```

Ví dụ giả định ứng dụng trả `403`; nếu hợp đồng dùng `404` để che sự tồn tại đối tượng, test phải đổi kỳ vọng. Nên kiểm tra thêm dữ liệu không lộ và bảo đảm filter/middleware bảo mật **được tải đúng** trong test.

**Không tự cho rằng test ở MockMvc đã chứng minh cấu hình reverse proxy hoặc gateway ở staging.** Hai góc nhìn bổ sung nhau: test bảo vệ logic nghiệp vụ ở trong, DAST kiểm tra hành vi qua điểm vào ngoài.

## 14. Đưa ma trận coverage vào CI/CD

Một pipeline tốt lưu **bộ ca dự kiến** theo release và ghi kết quả thực thi cùng bằng chứng, thay vì dựa vào dashboard có bao nhiêu URL và alert.

### 14.1. Phân lớp chạy kiểm thử

| Giai đoạn | Phạm vi khuyến nghị | Tiêu chí đạt |
| --- | --- | --- |
| **Pull request** | SAST Semgrep/CodeQL, unit/integration test quyền và state, kiểm tra API contract thay đổi | Không bỏ route/method mới khỏi inventory, các test quan trọng chạy thật |
| **Sau build/deploy staging** | Import OpenAPI vào ZAP, spider phù hợp, passive scan, smoke test auth | Đúng host/commit, có thể tới route sau đăng nhập |
| **Security API regression** | Ca role–object–state nhạy cảm: học viên A/B, giảng viên, admin test | Có assertion response và hậu điều kiện |
| **DAST nâng cao theo lịch** | Active scan đã được phê duyệt, kịch bản phức tạp và API cần dữ liệu | Không phá dữ liệu, có coverage và findings được triage |
| **Worker/batch** | SAST và test consumer/queue riêng | Không bị ghi nhận nhầm là HTTP DAST |
| **Sau sửa lỗ hổng** | Test tái hiện finding và quét lại | Xác minh sửa nguyên nhân, không mất coverage |

### 14.2. Một cách quản trị gate

Tách **scan health**, **coverage** và **vulnerability result**:

1. **Scan health:** ZAP chạy thành công, có quyền vào đúng scope, không hết hạn phiên/timeout dẫn đến scan rỗng.
2. **Coverage gate:** các case ưu tiên cao phải `Exercised` và có assertion; một trường hợp `Blocked` cần owner và lý do, không được tự động “pass”.
3. **Security gate:** findings đã xác minh được đánh giá theo mức rủi ro và chính sách; cảnh báo nghi vấn cần triage, không tự đánh đồng với lỗ hổng đã xác nhận.

Ví dụ báo cáo tổng hợp:

```yaml
assessment:
  service: "learning-api-example"
  environment: "staging"
  commit: "commit-under-test"
  in_scope_cases: 24
  discovered_cases: 22
  exercised_cases: 20
  asserted_cases: 15
  verified_cases: 13
scan_health:
  zap_completed: true
  authenticated_paths_reachable: true
coverage:
  high_priority_blocked:
    - "C07"
  not_tested:
    - "C05"
    - "C09"
findings:
  confirmed: 1
  needs_investigation: 2
  false_positive: 1
limitations:
  - "Submission worker tested separately by integration suite"
  - "Teacher G2 role not exercised in this run"
next_actions:
  - "Prepare graded submission fixture for C07"
  - "Run teacher G2 authorization scenario"
```

Đây là số liệu **minh họa**. Dashboard hoặc báo cáo CI cần liên kết từng chỉ số với danh sách case có thể kiểm chứng; tránh nhập một con số coverage mà không có bằng chứng và điều kiện tính.

### 14.3. Chỉ số nên theo dõi theo thời gian

- Số route–method mới so với bản trước; số route chưa xác định owner.
- Tỷ lệ coverage theo `role/tenant`, `journey/state`, và mức `verified` với mẫu số công khai.
- Số case ưu tiên cao `blocked/not-tested`, thời gian chờ sửa fixture/cấu hình.
- Tỷ lệ quét có đủ xác thực và không redirect về login.
- Số finding có bằng chứng, false positive đã xác minh, thời gian triage/khắc phục.
- Phần bề mặt chưa được DAST HTTP phủ: worker, webhook, batch và đường không triển khai.

Không khuyến khích đặt một mục tiêu 100% cho những tổ hợp vô nghĩa; hãy hướng tới **100% ca quan trọng trong tập mục tiêu có chủ đích**, đồng thời ghi rõ giới hạn còn lại.

## 15. Bài tập: đánh giá coverage của một lần quét

Giả sử nhóm có **6 cặp route–method** nằm trong scope (đều là ví dụ):

| ID | Route + method | Vai trò/hành trình cần test | Kết quả |
| --- | --- | --- | --- |
| R1 | `GET /api/me` | Guest + Student A | Hai ca Verified |
| R2 | `GET /api/students/{id}/results` | A xem A; A xem B; Teacher G1 xem L1 | A/A Verified; A/B Asserted; G1 Not-tested |
| R3 | `POST /api/submissions` | Student A tạo `DRAFT` | Verified |
| R4 | `POST /api/submissions/{id}/submit` | A nộp `UPLOADED`; A thử nộp `GRADED` | UPLOADED Verified; GRADED Blocked vì thiếu fixture |
| R5 | `PATCH /api/submissions/{id}` | A sửa bài B | Discovered, chưa Exercised |
| R6 | `DELETE /api/submissions/{id}` | Admin test xóa bài fixture | Out-of-scope theo quyết định owner đợt này |

**Câu hỏi 1:** Có thể báo “5/6 route đã quét an toàn” không?

**Gợi ý:** Không. R5 mới discovered, R4 thiếu state GRADED, R2 thiếu giảng viên; R6 ngoài scope có lý do và không được mặc định an toàn. Phải phân biệt danh mục cặp route–method với tập case có điều kiện, và mô tả đúng tiêu chí “đã quét”.

**Câu hỏi 2:** Với R2, cùng một route GET nhưng sao phải có ba case?

**Gợi ý:** Vì quyền đối với bản ghi và lớp học khác nhau. Thử thành công tài khoản A trên tài nguyên A chưa chứng minh A không thể đọc B hoặc giảng viên bị giới hạn đúng lớp.

**Câu hỏi 3:** R4 trả `409` với bài đã chấm là đã Verified chưa?

**Gợi ý:** Chưa nếu không tạo được fixture `GRADED` hoặc chưa xác minh request chạm endpoint đúng trạng thái. Ghi `Blocked` và lập kế hoạch dựng dữ liệu thử.

**Câu hỏi 4:** Bổ sung CodeQL có thể làm R5 thành Verified không?

**Gợi ý:** Không tự động. CodeQL có thể tìm chỗ thiếu kiểm tra quyền trong code nhưng không thay thế test thực thi `PATCH` với Student A và bản ghi B; cần API/integration test và assertion hậu điều kiện.

**Câu hỏi 5:** Nếu nhóm muốn đo coverage có trọng số, cần làm gì trước?

**Gợi ý:** Duyệt trọng số theo rủi ro từng case **trước lượt quét**, công khai mẫu số và giữ cả chỉ số không trọng số để tránh tối ưu báo cáo thay vì bảo mật.

## 16. Checklist đánh giá độ bao phủ trước khi bàn giao

- [ ] Có danh mục asset, host/origin, API version, route template và owner.
- [ ] Đã đối chiếu route giữa API spec, gateway, code Spring/ứng dụng và các request được ZAP quan sát.
- [ ] Từng route có các HTTP method được hỗ trợ; không gộp GET, POST, PATCH, DELETE thành một phép thử.
- [ ] Có tài khoản test đúng role, lớp/tenant, quyền và tài nguyên A/B.
- [ ] Các hành trình quan trọng được biểu diễn thành trạng thái và precondition rõ ràng.
- [ ] Mỗi ca có ID ổn định, hành động, assertion phản hồi và hậu điều kiện dữ liệu.
- [ ] Phân biệt `Discovered`, `Reachable`, `Exercised`, `Asserted` và `Verified`.
- [ ] Các ca `Blocked`, `Partial`, `Not-tested`, `Out-of-scope` và `Not-applicable` có lý do và owner.
- [ ] Đã kiểm tra ZAP thực sự đăng nhập, duy trì session và tới được route bảo vệ.
- [ ] Active scan chỉ chạy trong scope được phê duyệt; dữ liệu có thể phục hồi và có giới hạn tác động.
- [ ] Các thành phần ngoài HTTP DAST (queue, worker, scheduled job) có SAST/API/integration test riêng.
- [ ] Tỷ lệ coverage nêu rõ mẫu số, môi trường, commit, role, state và cách chọn trọng số.
- [ ] Không lấy “0 alerts” làm bằng chứng thay cho coverage và kiểm chứng quyền nghiệp vụ.
- [ ] Báo cáo có findings đã triage, bằng chứng khử nhạy cảm, khoảng trống và hành động tiếp theo.
- [ ] CI/CD phân biệt scan incomplete, coverage incomplete và finding bảo mật đã xác minh.

**Ghi nhớ:** Độ bao phủ DAST có ý nghĩa không phải “bao nhiêu URL được crawler liệt kê” mà là **bao nhiêu thao tác quan trọng đã được kiểm thử trong đúng vai trò và trạng thái, với bằng chứng hành vi và quyền truy cập**. Đánh giá theo route, phương thức, vai trò và hành trình giúp nhìn thấy phần còn thiếu; kết hợp ZAP, Semgrep, CodeQL và API/integration test giúp thu hẹp khoảng trống, xác minh cảnh báo và xây dựng quality gate CI/CD đáng tin.
