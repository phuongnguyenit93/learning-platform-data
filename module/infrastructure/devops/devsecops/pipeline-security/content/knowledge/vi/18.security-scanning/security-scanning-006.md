# Kiểm thử động (DAST) trên môi trường được phép kiểm tra

Trong module **DEVSECOPS_PIPELINE_SECURITY**, kiểm thử động (Dynamic Application Security Testing — DAST) đánh giá ứng dụng khi nó đang chạy bằng cách gửi request tới giao diện web, API hoặc dịch vụ được đưa vào phạm vi kiểm tra, sau đó phân tích response và hành vi quan sát được. DAST có thể phát hiện lỗi chỉ xuất hiện khi các thành phần tương tác, chẳng hạn cấu hình HTTP/TLS không an toàn, thiếu security header, kiểm soát truy cập sai, lỗi xác thực, xử lý input không an toàn hoặc endpoint vô tình bị lộ.

DAST tác động trực tiếp lên một hệ thống đang hoạt động. Vì vậy, trước khi chạy phải xác định rõ chủ sở hữu, target, môi trường, thời gian, loại kiểm tra, tài khoản thử nghiệm, giới hạn tải và cách xử lý dữ liệu. Chỉ kiểm tra hệ thống mà tổ chức sở hữu hoặc đã được chủ sở hữu cho phép bằng văn bản/phê duyệt tương ứng. Một URL có thể truy cập công khai không đồng nghĩa với việc được phép quét.

DAST bổ sung cho SAST, SCA và kiểm tra cấu hình. SAST phân tích source; SCA đánh giá dependency; DAST quan sát hành vi của ứng dụng đã triển khai. Không kỹ thuật nào thay thế hoàn toàn kỹ thuật còn lại. Kết quả DAST cần gắn với phiên bản ứng dụng, artifact digest, cấu hình môi trường, thời điểm và phạm vi đã kiểm tra để tránh dùng nhầm report cũ cho release mới.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích DAST kiểm tra ứng dụng đang chạy và phân biệt nó với SAST, SCA và kiểm thử runtime khác.
- Xác định authorization, target scope và rules of engagement trước khi quét.
- Chuẩn bị môi trường staging/ephemeral, dữ liệu thử nghiệm và tài khoản có quyền tối thiểu.
- Chọn chế độ crawl, passive scan và active scan phù hợp với mức độ rủi ro.
- Giới hạn tốc độ, concurrency, request volume và các thao tác có thể làm thay đổi dữ liệu.
- Tích hợp DAST vào CI/CD mà không cấp secret production hoặc quyền deploy cho scanner.
- Phân tích finding, xác minh false positive và gắn kết quả với artifact/deployment cụ thể.
- Lưu bằng chứng, xử lý lỗi scanner và quản lý exception theo policy.

## 1. DAST kiểm tra điều gì?

DAST gửi request tới ứng dụng đang chạy và đánh giá response, luồng điều hướng, cookie, header, lỗi và hành vi endpoint. Nó có thể kiểm tra ứng dụng web, API, dịch vụ HTTP và một số giao thức ứng dụng khác nếu công cụ hỗ trợ.

Các nhóm vấn đề thường được kiểm tra:

- **HTTP/TLS configuration:** HTTPS, certificate, redirect, HSTS, cookie attribute và security header.
- **Authentication:** đăng nhập, session lifecycle, MFA flow, token handling và lỗi xác thực.
- **Authorization:** truy cập tài nguyên theo vai trò, tenant hoặc chủ sở hữu; kiểm tra quyền ở các endpoint.
- **Input handling:** validation, encoding, parsing và xử lý input không tin cậy.
- **Session management:** cookie scope, expiration, logout, session rotation và chống session fixation.
- **Information exposure:** stack trace, debug endpoint, directory listing, server banner hoặc dữ liệu nhạy cảm trong response.
- **API behavior:** schema, method, content type, error handling, rate limit và kiểm soát truy cập.
- **Security configuration:** CORS, cache policy, redirect, response header và endpoint quản trị.
- **Application flow:** các bước nghiệp vụ, chuyển trạng thái và hành vi khi thiếu hoặc sai quyền.

DAST quan sát bề mặt có thể truy cập từ target. Nó có thể không nhìn thấy logic nội bộ, đường code không được gọi, thành phần bị che bởi feature flag hoặc lỗi chỉ xuất hiện với dữ liệu đặc biệt. Kết quả cần được kết hợp với code review, test unit/integration, SAST, SCA và threat modeling.

## 2. Phân biệt DAST với các kiểm tra khác

| Kỹ thuật | Đối tượng | Thời điểm phù hợp | Giới hạn chính |
|---|---|---|---|
| SAST | Source code và data flow | PR, merge và trusted build | Không quan sát đầy đủ cấu hình/runtime thực tế. |
| SCA | Dependency, package và license | Khi thay manifest/lockfile, build và release | Không chứng minh ứng dụng đang cấu hình hoặc sử dụng dependency an toàn. |
| DAST | Ứng dụng đang chạy và endpoint trong scope | Staging, ephemeral environment và kiểm tra định kỳ được phép | Chỉ thấy hành vi có thể tiếp cận trong cấu hình và luồng đã kiểm tra. |
| IAST | Ứng dụng chạy cùng agent/instrumentation | Integration test hoặc staging | Cần tích hợp agent; có thể không phù hợp mọi runtime. |
| RASP/runtime protection | Hành vi trong tiến trình ứng dụng | Khi ứng dụng hoạt động | Là biện pháp phát hiện/chặn runtime, không phải thay thế DAST. |
| API security testing | API contract, authorization và business flow | PR có môi trường test, staging và release | Cần hiểu schema, role và dữ liệu nghiệp vụ. |
| Penetration test | Đánh giá sâu theo phạm vi và rules of engagement | Trước release lớn hoặc theo lịch | Cần người kiểm thử có chuyên môn và phê duyệt phạm vi riêng. |

DAST tự động thường phù hợp với kiểm tra lặp lại, xác định cấu hình và một số lớp lỗi phổ biến. Nó không tự chứng minh ứng dụng không có lỗ hổng và không thay thế penetration test hoặc review logic nghiệp vụ phức tạp.

## 3. Authorization và phạm vi kiểm tra

Trước khi gửi request, xác nhận rõ quyền kiểm tra. Scope phải xác định target và những gì được phép thực hiện. Không suy rộng quyền từ một hostname sang toàn bộ domain, subnet, tenant hoặc hệ thống liên quan.

Hồ sơ authorization cần có:

- Tên ứng dụng/dịch vụ và chủ sở hữu chịu trách nhiệm.
- Môi trường được phép kiểm tra: ephemeral, development, staging hoặc production được phê duyệt riêng.
- Domain, hostname, base URL, API base path và endpoint được phép.
- IP hoặc network segment nếu phạm vi dựa trên địa chỉ mạng.
- Khoảng thời gian, timezone và contact xử lý sự cố.
- Loại kiểm tra được phép: passive, authenticated crawl, active scan hoặc API test.
- Tài khoản, role và tenant thử nghiệm được phép sử dụng.
- Giới hạn request rate, concurrency, thời lượng và dữ liệu có thể thay đổi.
- Endpoint, hành động và hệ thống ngoài phạm vi phải loại trừ.
- Điều kiện dừng, rollback và cách thông báo khi có tác động ngoài dự kiến.
- Người phê duyệt và reference tới ticket/change record.

### Scope phải cụ thể và có thể máy kiểm tra

Một scope tốt dùng allowlist hostname/path và loại trừ rõ ràng các hệ thống không thuộc quyền kiểm tra. Nếu ứng dụng chuyển hướng sang identity provider, payment gateway, analytics hoặc dịch vụ SaaS khác, không tự động quét các host đó. Chỉ kiểm tra chúng khi có authorization riêng từ chủ sở hữu.

Không dùng wildcard domain rộng như `*.example.com` nếu chưa xác định tất cả host con và quyền tương ứng. Không quét địa chỉ IP ngẫu nhiên hoặc các hệ thống được phát hiện trong quá trình crawl nếu chúng nằm ngoài scope.

### Môi trường được phép

Ưu tiên môi trường ephemeral hoặc staging có cấu hình gần production nhưng dùng dữ liệu giả lập và tài khoản test. Nếu chỉ có production, cần authorization cụ thể cho DAST trên production, lịch chạy được phê duyệt, giới hạn thao tác và contact trực vận hành. Không coi việc có quyền truy cập ứng dụng với tài khoản người dùng là quyền thực hiện scan.

## 4. Rules of engagement

Rules of engagement mô tả cách kiểm thử được thực hiện để tránh ảnh hưởng tới dịch vụ và dữ liệu. Đây là thỏa thuận vận hành giữa nhóm security, chủ sở hữu ứng dụng và đội hạ tầng.

Các nội dung cần thống nhất:

- Scan profile và mức độ chủ động của từng kiểm tra.
- Có được gửi request làm thay đổi trạng thái hay chỉ kiểm tra thụ động.
- Có được tạo, sửa hoặc xóa dữ liệu test hay không.
- Những endpoint nhạy cảm phải loại trừ, ví dụ logout, delete, payment, email/SMS gửi thật hoặc admin action.
- Rate limit, concurrency, timeout và thời lượng tối đa.
- Tài khoản/role được dùng và dữ liệu test tương ứng.
- Cách xử lý CAPTCHA, MFA, rate limit và khóa tài khoản.
- Cách bảo vệ dữ liệu thu được, cookie, token và response chứa thông tin nhạy cảm.
- Kênh liên lạc khi scanner gây lỗi hoặc phát hiện vấn đề nghiêm trọng.
- Điều kiện dừng và người có quyền yêu cầu dừng.
- Cách lưu report và thời hạn giữ bằng chứng.

Không cố vượt qua CAPTCHA, MFA, WAF hoặc rate limit bằng cách tăng tốc, thay đổi danh tính hoặc dùng kỹ thuật né tránh ngoài phạm vi được phê duyệt. Nếu cơ chế bảo vệ ngăn scan, ghi nhận giới hạn và phối hợp với owner để có test window hoặc cấu hình staging phù hợp.

## 5. Chuẩn bị môi trường staging hoặc ephemeral

Môi trường kiểm thử nên đủ giống production để kết quả có ý nghĩa, nhưng phải hạn chế hậu quả nếu scanner gửi request không mong muốn.

Checklist chuẩn bị:

- Dùng build/artifact đã xác minh và ghi digest đang được triển khai.
- Dùng cấu hình gần production cho authentication, TLS, routing và security headers.
- Dùng database riêng hoặc snapshot đã ẩn danh.
- Tạo tài khoản test riêng theo role, tenant và quyền cần kiểm tra.
- Tắt gửi email, SMS, webhook hoặc payment thật; thay bằng sandbox/mock endpoint.
- Chặn kết nối tới dịch vụ production và hệ thống không thuộc scope.
- Thiết lập backup/reset dữ liệu test và quy trình khôi phục.
- Ghi nhận feature flag, config version và test data version.
- Bật log ứng dụng, gateway và scanner để liên kết request với finding.
- Xác định người theo dõi môi trường trong suốt scan window.

Không dùng dữ liệu production thật chỉ để tăng độ giống môi trường. Nếu cần dữ liệu đại diện, dùng dữ liệu tổng hợp hoặc snapshot đã được xử lý theo chính sách dữ liệu. Bảo đảm test account không có quyền truy cập tenant hoặc dữ liệu người dùng thật.

## 6. Tạo tài khoản thử nghiệm và kiểm tra quyền

Authenticated DAST giúp kiểm tra các trang và API chỉ hiển thị sau đăng nhập. Tài khoản scanner cần có quyền tối thiểu và dữ liệu riêng.

Nên tạo các role test tương ứng với mô hình ứng dụng, ví dụ:

- Anonymous: chưa đăng nhập.
- Basic user: quyền đọc và thao tác trong tenant test của chính mình.
- Elevated user: một số quyền nghiệp vụ được xác định rõ.
- Read-only operator: xem dữ liệu vận hành nhưng không thay đổi.
- Administrator test: chỉ dùng nếu authorization cho phép kiểm tra chức năng quản trị.

Mỗi account cần có owner, expiry, cách cấp/thu hồi credential và phạm vi dữ liệu. Dùng secret store của CI để cấp credential runtime; không commit password/token vào repository, file scan config hoặc log. Token phải ngắn hạn và chỉ có thể truy cập môi trường test.

### Kiểm tra authorization theo nhiều danh tính

Để kiểm tra quyền truy cập, chuẩn bị ít nhất hai user/tenant test độc lập với dữ liệu giả lập. Xác minh user A không đọc hoặc sửa tài nguyên của user B nếu policy không cho phép. DAST có thể hỗ trợ kiểm tra endpoint và response, nhưng business authorization cần test case được thiết kế từ mô hình quyền của ứng dụng.

Không dùng tài khoản admin để thay thế mọi role. Nếu scanner chỉ đăng nhập bằng admin, nó có thể bỏ qua lỗi phân quyền mà người dùng thông thường gặp phải.

## 7. Crawl và lập bản đồ bề mặt ứng dụng

Trước khi active scan, cần biết những endpoint nào sẽ được truy cập. Crawl thu thập link, form, route và API reference trong phạm vi. Bản đồ tốt giúp scan tập trung và giảm request không cần thiết.

Nguồn tạo endpoint inventory:

- Link và form được crawl từ ứng dụng.
- OpenAPI/Swagger schema hoặc API catalog đã được owner phê duyệt.
- Route list từ build/test metadata.
- Endpoint được ghi nhận trong test case hoặc contract test.
- Danh sách endpoint được owner xác nhận.
- Browser flow cho các ứng dụng dùng JavaScript client-side routing.

Không để crawler theo mọi link ra ngoài target. Cấu hình context/allowlist và kiểm tra redirect. Nếu ứng dụng có URL chứa token, session ID hoặc dữ liệu cá nhân, không ghi nguyên giá trị vào report; dùng redaction.

### Crawl ứng dụng JavaScript

Ứng dụng SPA có thể render route sau khi chạy JavaScript. Cần browser-based crawler hoặc API schema để phát hiện endpoint. Browser automation phải chạy trong profile sạch, không có tài khoản người dùng thật hoặc cookie từ môi trường khác. Giới hạn domain và chặn tải nội dung bên ngoài scope.

## 8. Passive scan và active scan

DAST thường có hai nhóm hoạt động:

- **Passive scan:** phân tích request/response mà không cố tình gửi payload kiểm tra có khả năng thay đổi hành vi. Phù hợp để phát hiện header, cookie, thông tin lộ và một số vấn đề cấu hình.
- **Active scan:** gửi request được tạo hoặc biến đổi để kiểm tra cách ứng dụng xử lý input và quyền. Có thể phát hiện nhiều lớp lỗi hơn nhưng có nguy cơ tạo dữ liệu, kích hoạt nghiệp vụ hoặc làm tải hệ thống.

Hãy bắt đầu bằng crawl và passive scan, xem lại scope/endpoint, sau đó mới chạy active scan khi authorization và rules of engagement cho phép. Active scan cần profile được giới hạn, rate control, tài khoản test và cơ chế dừng. Không dùng cấu hình aggressive mặc định trên hệ thống chưa được xác nhận.

### Chọn mức độ scan

| Chế độ | Mục đích | Điều kiện |
|---|---|---|
| Baseline/passive | Kiểm tra response và cấu hình cơ bản | Target đã được xác nhận; request rate thấp; không thực hiện thao tác thay đổi trạng thái. |
| Authenticated passive | Quan sát endpoint sau đăng nhập | Account test, scope và session handling được xác nhận. |
| Bounded active | Kiểm tra input/endpoint được chọn | Authorization cho active scan, endpoint allowlist, rate limit và dữ liệu test. |
| API-focused | Kiểm tra API theo schema và role | OpenAPI/schema được xác nhận, target và method nằm trong scope. |
| Scheduled deep scan | Kiểm tra sâu hơn theo lịch | Test window, monitoring, owner trực và điều kiện dừng đã được thống nhất. |

Không nâng từ passive lên active chỉ vì report chưa có finding. Phải có quyết định về quyền kiểm tra và tác động trước khi đổi profile.

## 9. Kiểm tra API

API thường chứa nhiều chức năng không xuất hiện qua giao diện web. DAST API cần schema và thông tin xác thực phù hợp để biết endpoint, method, parameter và response mong đợi.

Các điểm kiểm tra:

- Endpoint và method có nằm trong API contract đã phê duyệt không.
- Authentication được yêu cầu đúng ở endpoint nhạy cảm.
- Authorization được kiểm tra ở cấp object, function và tenant.
- Schema validation từ chối dữ liệu sai định dạng hoặc trường không được phép.
- Error response không lộ stack trace, secret hoặc thông tin nội bộ.
- CORS, content type, cache và security header phù hợp.
- Rate limit và abuse protection hoạt động theo policy.
- API version cũ hoặc endpoint không còn hỗ trợ được quản lý đúng.
- HTTP method không cần thiết bị vô hiệu hóa.

Không tự động gọi mọi method có trong schema nếu chúng có thể tạo hoặc xóa dữ liệu. Gắn metadata cho operation có side effect và chỉ kiểm tra trong sandbox với dữ liệu test. Endpoint thanh toán, gửi thông báo, xóa tài khoản hoặc thay đổi quyền cần được loại trừ hoặc có test harness riêng được phê duyệt.

## 10. Kiểm tra authentication và session

Authenticated DAST cần duy trì session hợp lệ nhưng không được làm lộ credential. Cấu hình login script hoặc token injection phải được bảo vệ như một phần của pipeline.

Kiểm tra:

- Login endpoint và luồng xác thực theo account test.
- Session cookie có `Secure`, `HttpOnly` và `SameSite` phù hợp.
- Session hết hạn và logout có hiệu lực.
- Token không xuất hiện trong URL, log hoặc error message.
- Redirect sau login không đưa session tới domain ngoài scope.
- Refresh token và access token có lifetime/scope phù hợp.
- MFA flow được kiểm tra theo cách owner cho phép; không cố bypass MFA.
- Tài khoản test không bị khóa do scanner lặp sai mật khẩu.
- Session của user A không được tái sử dụng để truy cập dữ liệu user B.

Credential scanner nên được cấp qua secret manager ở runtime và không xuất hiện trong command line hoặc debug log. Nếu công cụ lưu session state, đặt file trong workspace tạm có quyền hạn chế và xóa sau khi hoàn tất; giữ lại report đã được lọc thay vì cookie/token thô.

## 11. Kiểm tra authorization và phân tách tenant

Lỗi authorization có thể không được phát hiện bằng một tài khoản duy nhất. Cần thiết kế test case theo vai trò và tài nguyên.

Một ma trận test có thể gồm:

| Người dùng | Tài nguyên | Hành động | Kết quả mong đợi |
|---|---|---|---|
| Anonymous | Endpoint public | Đọc | Chỉ dữ liệu công khai được trả về. |
| Anonymous | Endpoint private | Đọc/sửa | Bị từ chối hoặc yêu cầu xác thực. |
| User A | Tài nguyên của A | Đọc/sửa theo quyền | Cho phép trong phạm vi role. |
| User A | Tài nguyên của B | Đọc/sửa | Bị từ chối nếu không có quyền chia sẻ. |
| Read-only user | Tài nguyên được cấp | Sửa/xóa | Bị từ chối. |
| Elevated user | Chức năng quản trị giới hạn | Thực hiện | Chỉ cho phép hành động thuộc role. |

DAST có thể tự động hóa một phần ma trận qua authenticated context hoặc API test. Tuy nhiên, người thiết kế phải cung cấp quan hệ user-resource và kết quả mong đợi. Không suy luận rằng mọi HTTP 200 đều là lỗi hoặc mọi HTTP 403 đều là đúng; cần xem nội dung response, side effect và business rule.

## 12. Rate limit và giới hạn tác động

Một scanner có thể tạo nhiều request hơn người dùng thông thường. Nếu không giới hạn, nó có thể làm cạn connection pool, queue, CPU, database hoặc kích hoạt rate limit làm khóa tài khoản test.

Đặt các giới hạn:

- Requests per second và concurrency tối đa.
- Số endpoint, parameter và payload được kiểm tra.
- Thời gian scan và timeout từng request.
- Số lần retry và backoff khi nhận 429/503.
- Kích thước response và dữ liệu được tải.
- Giới hạn crawl depth và số URL.
- Số tài khoản test và session đồng thời.
- Thời điểm scan tránh giờ cao điểm.
- Ngưỡng error rate/latency để tự dừng.

Bắt đầu với mức thấp, quan sát metrics và chỉ tăng khi owner xác nhận hệ thống chịu được. Không tăng tốc để vượt rate limit. Khi nhận 429 hoặc tín hiệu throttling, tuân theo backoff và quy tắc của target.

### Điều kiện dừng

Dừng scan khi có một trong các dấu hiệu:

- Error rate hoặc latency vượt ngưỡng đã thống nhất.
- Health check thất bại hoặc dịch vụ không còn đáp ứng.
- Scanner gửi request tới host/path ngoài scope.
- Có dữ liệu thật bị tạo, sửa hoặc xóa ngoài kế hoạch.
- Tài khoản test bị khóa hoặc credential có dấu hiệu bị lộ.
- Owner hoặc incident responder yêu cầu dừng.
- Scanner không thể tuân thủ rate limit hoặc rules of engagement.

Job cần ghi lý do dừng và giữ report một phần với trạng thái incomplete. Không đánh dấu scan PASS khi bị dừng giữa chừng.

## 13. Tích hợp DAST vào CI/CD

DAST có thể chạy trên ephemeral environment cho mỗi PR, trên staging sau trusted build hoặc theo lịch đối với ứng dụng đã triển khai. Chọn vị trí dựa trên thời gian tạo môi trường, dữ liệu test và mức độ chủ động của scan.

Một luồng tham khảo:

1. Build artifact từ commit đã được chấp nhận.
2. Deploy artifact theo digest vào ephemeral/staging environment.
3. Tạo test data và account có quyền tối thiểu.
4. Kiểm tra target health, TLS, scope và authorization reference.
5. Chạy crawl và passive scan.
6. Nếu được phép, chạy active scan giới hạn theo profile và endpoint.
7. Chuẩn hóa findings, lọc dữ liệu nhạy cảm và gắn với commit/digest/environment.
8. Đánh giá gate và tạo ticket cho finding cần remediation.
9. Hủy môi trường test hoặc reset dữ liệu theo lifecycle.
10. Chỉ promote/deploy khi gate và approval bắt buộc đạt.

### DAST theo PR và theo release

| Cách chạy | Ưu điểm | Hạn chế/kiểm soát |
|---|---|---|
| Mỗi PR trên ephemeral app | Phản hồi sớm, gắn finding với thay đổi cụ thể | Tốn thời gian tạo môi trường; phải dùng dữ liệu và identity test; không cấp secret production. |
| Sau merge trên staging | Kiểm tra artifact gần với release, có cấu hình tích hợp hơn | Finding xuất hiện muộn hơn PR; cần liên kết digest và commit. |
| Theo lịch trên staging | Phát hiện regression và vấn đề phát sinh theo cấu hình | Report phải chỉ rõ phiên bản/config tại thời điểm scan. |
| Production được phê duyệt | Quan sát cấu hình thật | Chỉ thực hiện trong scope/time window cụ thể, profile an toàn và monitoring trực tiếp. |

Không chạy active DAST trên production theo lịch mặc định nếu chưa có authorization và rules of engagement. Passive checks có thể ít tác động hơn nhưng vẫn cần scope, bảo vệ dữ liệu và giới hạn request.

## 14. Tách quyền DAST khỏi quyền deploy

Scanner cần truy cập target và có thể cần test credential. Nó không cần quyền ghi source, ký artifact hoặc triển khai production.

Một cách phân tách:

- **Environment provisioner:** tạo ephemeral/staging environment từ artifact digest đã xác minh.
- **DAST job:** chỉ truy cập target trong scope, dùng test identity, ghi report vào store riêng.
- **Result evaluator:** đọc report, áp dụng policy và tạo gate decision.
- **Deployment job:** chỉ chạy sau gate/approval, dùng identity riêng theo environment.
- **Cleanup job:** hủy môi trường test và dữ liệu theo quyền giới hạn.

Nếu DAST job bị khai thác bởi response hoặc parser bug, quyền của nó không nên cho phép sửa source, thay artifact, truy cập production secret hoặc thay đổi môi trường. Runner DAST nên ephemeral, không dùng chung workspace/cache/daemon với signing và deploy job.

### Secret cho authenticated scan

Credential test nên được cấp trực tiếp cho DAST job từ secret manager, scope chỉ tới test environment và hết hạn sau thời gian ngắn. Không truyền token qua command argument hoặc in biến môi trường ra log. Nếu scanner cần lưu cookie/session, dùng file tạm được bảo vệ và xóa sau khi scan.

Không sử dụng production credential để scan staging. Nếu cần test role tương đương production, tạo account test có permission tương đương nhưng dữ liệu và tài nguyên riêng.

## 15. Ví dụ chạy baseline scan với OWASP ZAP

OWASP ZAP có thể chạy baseline scan để crawl và thực hiện các kiểm tra passive. Ví dụ dưới đây minh họa một target staging đã được owner phê duyệt:

```bash
export DAST_TARGET="https://staging.example.internal"

./zap-baseline.py \
  -t "$DAST_TARGET" \
  -m 3 \
  -T 10 \
  -J zap-report.json \
  -r zap-report.html
```

`DAST_TARGET` phải được lấy từ cấu hình môi trường đã phê duyệt, không nhận URL tùy ý từ nội dung PR. Lệnh baseline tập trung vào crawl/passive checks; tùy phiên bản và cấu hình, nó có thể truy cập các URL được phát hiện trong context. Cần cấu hình allowlist/exclude và kiểm tra report trước khi dùng làm gate. Pin ZAP image/tool version và giữ database/rule version để kết quả có thể đối chiếu.

### Active scan chỉ khi có authorization riêng

ZAP cũng hỗ trợ active scan. Active scan có thể gửi request thay đổi input và kích hoạt hành vi ứng dụng. Chỉ bật trong môi trường được cho phép, với scope/endpoint allowlist, test account, rate limit, test data và điều kiện dừng. Không đổi baseline thành active scan chỉ bằng cách thêm một flag mà không cập nhật rules of engagement.

Nếu cần active scan, dùng profile được review trong repository bảo mật hoặc cấu hình scanner được quản trị. Kiểm tra lại target trước khi chạy; không để biến môi trường hoặc parameter từ PR quyết định host đích. Ghi profile ID, scanner version, scope và authorization reference vào report.

## 16. Ví dụ DAST API theo OpenAPI

API scan cần một schema đã được xác minh. OpenAPI file có thể mô tả server URL khác với target staging, do đó phải override/validate server endpoint theo allowlist.

Quy trình tham khảo:

1. Lấy OpenAPI schema từ commit đã được review hoặc API catalog nội bộ.
2. Kiểm tra schema version và server URL; bỏ endpoint ngoài scope.
3. Chọn operation được phép kiểm tra; đánh dấu operation có side effect.
4. Cấp token test theo role và tenant.
5. Chạy API security test với rate limit.
6. Thu thập response/finding đã redaction.
7. Liên kết report với schema digest, target version và application artifact digest.

Không dùng schema do một target không tin cậy trả về để tự mở rộng scope. Schema là input của scanner và cần được xử lý như dữ liệu không tin cậy; không thực thi extension hoặc script nhúng trong tài liệu schema.

## 17. Bảo vệ dữ liệu và bằng chứng DAST

Report DAST có thể chứa URL nội bộ, request/response, cookie, token, email, dữ liệu cá nhân hoặc đoạn nội dung nhạy cảm. Bằng chứng cần được lọc trước khi lưu và giới hạn người có quyền đọc.

Một report record nên có:

- Application/service ID và owner.
- Target environment, base URL đã chuẩn hóa và scope reference.
- Authorization/ticket/change reference.
- Artifact digest, source commit và deployment revision.
- Scanner name/version, scan profile và rule/database version.
- Scan start/end time, timezone, runner identity và job ID.
- Authentication context/role test, không lưu credential value.
- Endpoint coverage, request count, rate/concurrency và trạng thái hoàn tất.
- Finding ID, severity, confidence, evidence đã redaction và remediation.
- Gate decision, policy version, exception và approver.
- Lý do dừng hoặc phần scope chưa kiểm tra.

Không lưu raw Authorization header, session cookie, password, private key hoặc token. Nếu cần request/response đầy đủ cho điều tra, lưu ở kho evidence có mã hóa, access log và retention riêng; report thông thường chỉ chứa bản đã redaction.

## 18. Phân tích finding và xác minh false positive

Scanner có thể tạo finding do cấu hình thực sự yếu, response không đầy đủ, proxy trung gian hoặc hành vi hợp lệ của ứng dụng. Cần xác minh trước khi chấp nhận hoặc loại bỏ finding.

Quy trình:

1. Xác định finding ID, URL/endpoint, parameter, request/response evidence và rule ID.
2. Kiểm tra target, environment, artifact digest và cấu hình tại thời điểm scan.
3. Xem lại request/response đã redaction và log ứng dụng liên quan.
4. Tái hiện bằng test case an toàn trong môi trường được phép.
5. Đánh giá impact, exploitability, exposure và dữ liệu/tài nguyên bị ảnh hưởng.
6. Phân loại confirmed, likely, false positive, accepted risk hoặc inconclusive.
7. Gán owner, remediation action, SLA và retest requirement.
8. Nếu suppression, giới hạn theo rule/endpoint/parameter và đặt ngày xem xét lại.

Không đánh dấu false positive chỉ vì ứng dụng vẫn hoạt động hoặc scanner không tái hiện được trong lần chạy thứ hai. Ghi bằng chứng và lý do. Nếu chưa đủ thông tin, dùng trạng thái inconclusive và yêu cầu kiểm tra thủ công.

### Severity và context

Severity cần kết hợp loại lỗi, khả năng khai thác, mức phơi bày, dữ liệu, quyền của endpoint và khả năng kiểm soát bù trừ. Một thiếu header có thể có mức tác động khác nhau tùy ứng dụng; lỗi authorization giữa tenant có thể nghiêm trọng dù scanner gán mức trung bình.

Gate policy cần định nghĩa ngưỡng cho từng loại ứng dụng. Không nên dùng một severity threshold chung mà bỏ qua business context hoặc exploitability.

## 19. Security gate cho DAST

DAST gate cần đánh giá cả kết quả finding và độ đầy đủ của lần scan. Một scan chỉ bao phủ trang public không thể chứng minh API authenticated đã được kiểm tra.

Các điều kiện gate có thể gồm:

- Target và authorization reference khớp scope đã phê duyệt.
- Scanner version/profile/rule set được chấp nhận.
- Scan hoàn tất trong phạm vi bắt buộc; không bị dừng hoặc thiếu endpoint quan trọng.
- Không có finding vượt ngưỡng severity/exploitability.
- Finding đã được gán owner hoặc có exception hợp lệ.
- Report không chứa secret/token chưa được redaction.
- Kết quả gắn với đúng artifact digest/deployment revision.
- Target health không bị ảnh hưởng bởi scan.
- Approval bổ sung có mặt nếu scan dùng profile active hoặc môi trường nhạy cảm.

### Trạng thái phải phân biệt

| Trạng thái | Ý nghĩa | Quyết định tham khảo |
|---|---|---|
| Passed | Scan bắt buộc hoàn tất và không có finding vượt ngưỡng | Có thể tiếp tục nếu các gate khác cũng đạt. |
| Failed | Có finding chặn theo policy hoặc target không đáp ứng yêu cầu | Chặn promotion/deploy; tạo remediation. |
| Incomplete | Scan bị dừng, thiếu endpoint hoặc coverage thấp hơn yêu cầu | Không coi là PASS; chạy lại hoặc phê duyệt ngoại lệ rõ ràng. |
| Unavailable | Scanner, target hoặc dịch vụ cần thiết không hoạt động | Retry/fallback được duyệt; gate bắt buộc không được tự động bỏ qua. |
| Exception | Người có thẩm quyền chấp nhận rủi ro có giới hạn | Có owner, lý do, scope, compensating control và expiry. |
| Not applicable | Loại kiểm tra không áp dụng với ứng dụng này | Ghi lý do và người xác nhận; không dùng để che job bị thiếu. |

Không dùng exit code duy nhất nếu scanner có nhiều trạng thái. Parser report cần xác định scan complete, coverage, finding severity và lỗi công cụ. Nếu report thiếu hoặc không parse được, trạng thái phải là unavailable/incomplete.

## 20. False positive, suppression và exception

Suppression giúp giảm nhiễu nhưng có thể tạo điểm mù nếu áp dụng quá rộng.

Mỗi suppression/exception cần có:

- Finding/rule ID và target/endpoint cụ thể.
- Lý do kỹ thuật và bằng chứng xác minh.
- Phạm vi chính xác, không loại trừ toàn domain nếu không cần.
- Owner và người phê duyệt.
- Ngày hết hạn hoặc ngày review lại.
- Compensating control và điều kiện cần gỡ exception.
- Liên kết tới ticket/remediation.

Không bỏ qua toàn bộ scanner vì một finding gây false positive. Không dùng wildcard exclude rộng cho `/api/*` hoặc toàn bộ authenticated area nếu chỉ một endpoint được xác minh. Khi ứng dụng hoặc rule set thay đổi, đánh giá lại suppression.

## 21. Bảo vệ scanner và runner DAST

DAST scanner xử lý response, HTML, JavaScript, archive, OpenAPI schema và có thể chạy browser engine. Những dữ liệu này có thể không tin cậy. Scanner cần được bảo vệ như một job xử lý input không tin cậy.

Biện pháp:

- Pin scanner image/binary và phiên bản browser engine.
- Chạy trong container/VM ephemeral, user không đặc quyền.
- Giới hạn CPU, memory, disk, request count và thời gian.
- Không mount Docker socket, host filesystem hoặc thư mục credential dùng chung.
- Chỉ cấp network tới target và service cần thiết; chặn egress ngoài scope.
- Dùng test credential ngắn hạn và scope hẹp.
- Tách report uploader có quyền ghi khỏi scanner nếu cần.
- Cập nhật scanner/rule database qua quy trình được review.
- Giới hạn kích thước response, crawl depth, file download và JavaScript execution.
- Xóa session, cookie, temp file và test data theo lifecycle.

Không chạy scanner privileged hoặc với quyền root trên runner có credential khác. Nếu công cụ cần quyền browser/container đặc biệt, dùng runner pool riêng và ghi rõ quyền được cấp.

## 22. Giám sát target trong khi scan

DAST cần quan sát cả ứng dụng và scanner để phát hiện tác động ngoài dự kiến.

Theo dõi:

- HTTP 5xx, timeout, latency và connection error.
- CPU, memory, thread, connection pool và queue depth.
- Database load, lock, slow query và connection count.
- Authentication failure, account lockout và rate-limit event.
- Error log, crash, restart và health check.
- Số request theo scanner identity/IP và endpoint.
- Egress từ target tới dịch vụ ngoài nếu có bất thường.
- Tăng dữ liệu hoặc side effect trong test database.

Thiết lập baseline trước scan và ngưỡng dừng. Khi vượt ngưỡng, scanner cần dừng hoặc giảm tốc theo policy; owner phải được thông báo. Không tiếp tục chỉ để hoàn thành coverage.

## 23. Xử lý lỗi scanner hoặc target

Scan có thể thất bại vì target không sẵn sàng, certificate sai, authentication flow thay đổi, scanner timeout, rule database lỗi hoặc network policy chặn kết nối.

Quy trình:

1. Ghi trạng thái, target, scan profile, scanner version và lỗi cụ thể.
2. Kiểm tra authorization/scope và target health trước khi retry.
3. Xác định lỗi do scanner, network, identity, application hoặc test data.
4. Retry trong giới hạn, giữ rate/concurrency đã được duyệt.
5. Nếu cần điều chỉnh scope/profile, yêu cầu owner phê duyệt trước khi chạy lại.
6. Nếu scan bắt buộc nhưng không thể hoàn tất, dừng gate hoặc tạo exception có thời hạn.
7. Sau khi sửa, chạy lại và liên kết report mới với cùng artifact digest hoặc deployment revision.

Không chuyển sang target khác hoặc bỏ xác thực TLS để làm scan thành công. Không coi timeout là không có finding. Nếu ứng dụng thay đổi giữa hai lần scan, ghi nhận revision/config tương ứng và không gộp report như cùng một trạng thái.

## 24. Tích hợp kết quả với release và deployment

DAST report cần gắn với phiên bản ứng dụng thực sự được kiểm tra. Một report staging trên artifact digest A không tự áp dụng cho digest B, dù cùng version label.

Liên kết cần có:

- Source commit và build run.
- Artifact/package digest được triển khai vào target.
- Deployment ID, config revision và environment.
- Scanner profile/version/ruleset và authorization reference.
- Target scope, role test và endpoint coverage.
- Findings, gate decision và exception.
- Approval/release record và thời điểm scan.
- Runtime state khi scan (image digest, service revision hoặc package hash).

Nếu artifact thay đổi, cần xác định scan nào phải chạy lại. Nếu chỉ cấu hình môi trường thay đổi, có thể cần DAST lại trên target vì bề mặt tấn công đã đổi. Nếu vulnerability rule/database thay đổi nhưng artifact không đổi, có thể re-evaluate report hoặc chạy lại theo policy.

Không cho phép deployment job tự lấy report mới nhất theo tên ứng dụng mà không kiểm tra digest/revision. Nó phải lấy report gắn với release candidate cụ thể.

## 25. Ví dụ pipeline DAST tách quyền

Ví dụ sau minh họa một job deploy artifact đã được build vào staging và một job DAST độc lập. Tên action/tool là placeholder; cần pin phiên bản, runner và image theo policy của tổ chức.

```yaml
permissions: {}

jobs:
  deploy_staging:
    runs-on: [self-hosted, staging-deploy]
    permissions:
      id-token: write
    steps:
      - name: Deploy approved digest
        run: ./trusted-tools/deploy-by-digest --environment staging

  dast_staging:
    needs: [deploy_staging]
    runs-on: [self-hosted, ephemeral-dast]
    permissions: {}
    steps:
      - name: Validate authorized target
        env:
          DAST_TARGET: ${{ vars.STAGING_DAST_TARGET }}
          SCOPE_ID: ${{ vars.STAGING_DAST_SCOPE_ID }}
        run: ./trusted-tools/validate-dast-scope --target "$DAST_TARGET" --scope "$SCOPE_ID"

      - name: Run baseline scan
        env:
          DAST_TARGET: ${{ vars.STAGING_DAST_TARGET }}
        run: ./trusted-tools/run-zap-baseline --target "$DAST_TARGET" --report dast-report.json

      - name: Evaluate DAST policy
        run: ./trusted-tools/evaluate-dast-report --report dast-report.json --policy security/dast-policy.yml

  promote_release:
    needs: [dast_staging]
    environment: production
    runs-on: [self-hosted, dedicated-release]
    permissions:
      id-token: write
    steps:
      - name: Verify digest and DAST approval
        run: ./trusted-tools/verify-release-evidence-and-promote
```

Đây là ví dụ kiến trúc, không phải workflow hoàn chỉnh. Cần bảo đảm `DAST_TARGET` được cấu hình bởi quản trị viên, không nhận từ PR; `validate-dast-scope` kiểm tra hostname/path với allowlist và authorization record; report được gắn với artifact digest và deployment ID; job promotion xác minh đúng report và approval. `dast-report.json` có thể chứa dữ liệu nhạy cảm nên cần redaction trước khi upload vào report store. Job DAST không nhận production secret hoặc quyền deploy.

Nếu authenticated DAST cần test credential, cấp qua secret manager trong đúng job và chỉ cho staging. Không đưa credential vào biến cấu hình công khai hoặc artifact report.

## 26. Kiểm thử chất lượng quy trình DAST

Định kỳ kiểm tra cả scanner lẫn policy pipeline bằng target thử nghiệm có lỗ hổng mô phỏng và hành vi đã biết. Không tạo lỗ hổng hoặc chạy thử payload trên hệ thống ngoài phạm vi.

Các bài kiểm tra:

| Tình huống | Kết quả mong đợi |
|---|---|
| Target không nằm trong allowlist | Scanner không gửi request; gate báo scope invalid. |
| Target redirect sang domain ngoài scope | Redirect bị chặn hoặc yêu cầu phê duyệt bổ sung. |
| Thiếu authorization reference | Scan không bắt đầu. |
| Test credential hết hạn | Scan báo authentication failure/incomplete, không báo PASS. |
| Scanner vượt rate limit | Backoff hoặc dừng theo rules of engagement. |
| Target latency/error vượt ngưỡng | Scan dừng và thông báo owner. |
| Finding vượt threshold | Gate fail và tạo remediation record. |
| Scanner unavailable | Gate unavailable/incomplete theo policy, không tự PASS. |
| Report có cookie/token | Redaction chặn lưu report thô vào kho thông thường. |
| Artifact digest đổi sau scan | Report cũ không được dùng cho release candidate mới. |
| Side effect ngoài kế hoạch | Dừng scan, khôi phục test data và điều tra. |
| Exception hết hạn | Gate yêu cầu xử lý lại finding hoặc phê duyệt mới. |

Kiểm tra cả audit event: ai yêu cầu scan, ai phê duyệt scope, runner nào chạy, target nào được truy cập, report nào được tạo và gate quyết định ra sao.

## 27. Checklist DAST trên môi trường được phép kiểm tra

- [ ] Có authorization và owner xác nhận target, environment, thời gian và loại scan.
- [ ] Scope allowlist cụ thể theo hostname/path/API; redirect và host ngoài scope bị kiểm soát.
- [ ] Rules of engagement xác định passive/active scan, side effect, rate, concurrency và điều kiện dừng.
- [ ] Ưu tiên ephemeral/staging; production chỉ được kiểm tra khi có phê duyệt cụ thể.
- [ ] Artifact digest, source commit, config revision và deployment ID của target được ghi nhận.
- [ ] Test data và account riêng theo role/tenant; không dùng dữ liệu thật không cần thiết.
- [ ] Credential được cấp qua secret manager, scope hẹp, ngắn hạn và không xuất hiện trong log/report.
- [ ] Crawl/context không tự mở rộng sang host hoặc endpoint ngoài scope.
- [ ] Passive scan và active scan được phân biệt; active scan có authorization và profile riêng.
- [ ] API schema được xác minh; operation có side effect được đánh dấu và kiểm soát.
- [ ] Rate limit, timeout, request volume, health threshold và stop condition được cấu hình.
- [ ] Scanner chạy trên runner ephemeral/sandbox, không có secret production hoặc quyền deploy.
- [ ] Report ghi scanner/rule version, scope, coverage, target revision, digest và thời gian.
- [ ] Response evidence được redaction; report có access control và retention phù hợp.
- [ ] Findings được xác minh, phân severity/context, gán owner và SLA.
- [ ] False positive/suppression/exception có phạm vi hẹp, approver và expiry.
- [ ] Scanner failure, incomplete coverage hoặc target unavailable không được coi là PASS.
- [ ] DAST gate áp dụng cho đúng release candidate; artifact/config thay đổi thì đánh giá lại.
- [ ] Có monitoring target trong scan, quy trình dừng và contact xử lý sự cố.
- [ ] Có kiểm thử negative cho scope, redirect, rate limit, secret redaction và digest mismatch.
- [ ] Audit lưu authorization, scan run, runner identity, target, findings, gate decision và approval.

Nếu một mục chưa đạt, ghi rõ target, environment, scan profile, quyền hoặc bằng chứng còn thiếu, owner và điều kiện cần hoàn tất trước khi dùng kết quả làm release gate. Ưu tiên ngăn scan ngoài scope, bảo vệ test credential và tránh active scan gây side effect trên dữ liệu không phải test.

## Kết luận

DAST cung cấp bằng chứng về hành vi bảo mật của ứng dụng đang chạy, nhưng chỉ có giá trị khi target được phép kiểm tra, scope rõ ràng và mức độ chủ động phù hợp với rules of engagement. Hãy ưu tiên ephemeral/staging, dùng dữ liệu và account test, giới hạn request/rate, tách scanner khỏi quyền deploy và bảo vệ credential/report. Kết quả phải gắn với artifact digest, deployment revision, scanner profile và coverage; finding cần được xác minh và xử lý qua gate có owner/exception rõ ràng. Khi target, quyền và tác động được kiểm soát, DAST có thể bổ sung hiệu quả cho SAST, SCA và các lớp kiểm tra khác trong pipeline CI/CD.
