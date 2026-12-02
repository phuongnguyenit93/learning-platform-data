# Log viewer

Log viewer là giao diện hoặc API cho phép người vận hành tìm kiếm, lọc, xem và xuất log từ ứng dụng, hạ tầng, dịch vụ cloud, identity provider, network device và hệ thống bảo mật. Log viewer có thể là một phần của nền tảng observability/SIEM, giao diện quản trị của một sản phẩm, hoặc công cụ nội bộ truy vấn log đã được tập trung hóa.

Trong admin và operations attack surface, Log viewer là một điểm truy cập có giá trị cao vì log thường chứa dấu vết hoạt động của hệ thống, thông tin định danh, địa chỉ mạng, tên tài nguyên, lỗi ứng dụng và đôi khi cả dữ liệu nhạy cảm bị ghi nhầm. Người có quyền xem log có thể suy ra kiến trúc, phát hiện endpoint, tìm thông tin tài khoản hoặc thu thập dữ liệu khách hàng. Người có quyền truy vấn, xuất hoặc chia sẻ log trên phạm vi rộng có thể vượt qua ranh giới tenant hoặc làm lộ dữ liệu sang hệ thống khác. Ngoài ra, log là dữ liệu không đáng tin cậy: nội dung do người dùng hoặc hệ thống bên ngoài tạo có thể chứa chuỗi gây lỗi giao diện, log injection hoặc stored cross-site scripting nếu được hiển thị không an toàn.

Bảo vệ Log viewer cần quản lý toàn bộ đường đi từ nguồn phát log, ingestion, lưu trữ/index, API truy vấn tới giao diện và chức năng export. Cần kiểm soát danh tính và quyền theo dữ liệu, bảo vệ nội dung khi render, giới hạn truy vấn và tải xuống, ghi audit cho chính hoạt động xem log, đồng thời theo dõi thay đổi cấu hình và quyền. Phạm vi này hỗ trợ mục tiêu của SECURITY_SECURITY_DESIGN_ATTACK_SURFACE: kiểm kê tài sản, điểm vào, luồng dữ liệu, ranh giới tin cậy và đường tấn công để ưu tiên gia cố, kiểm thử có phạm vi và theo dõi thay đổi.

## 1. Log viewer trong kiến trúc logging

Một hệ thống logging thường có nhiều thành phần:

1. **Log source:** ứng dụng, API gateway, database, host, container, cloud control plane, identity provider hoặc network device.
2. **Agent/collector:** thu thập log từ file, socket, event stream hoặc API.
3. **Ingestion endpoint:** nhận log qua agent, HTTP API, syslog, message broker hoặc cloud service.
4. **Pipeline/processor:** parse, enrich, redact, normalize và định tuyến log.
5. **Storage/index:** lưu dữ liệu gốc hoặc dữ liệu đã xử lý, tạo index và metadata.
6. **Query service:** xác thực người dùng, áp dụng authorization và thực thi truy vấn.
7. **Log viewer:** hiển thị kết quả, filter, drill-down, live tail, dashboard hoặc saved search.
8. **Export/integration:** tải file, gửi alert, chia sẻ link hoặc chuyển dữ liệu sang công cụ khác.

Log viewer là một điểm truy cập vào dữ liệu đã thu thập, nhưng rủi ro không chỉ nằm ở giao diện. Query API có thể bị gọi trực tiếp; export endpoint có thể bỏ qua filter của UI; saved search có thể lưu truy vấn rộng; backend index có thể bị truy cập bằng credential riêng. Cần inventory các endpoint và quyền ở từng lớp.

## 2. Xác định tài sản và ranh giới tin cậy

Log viewer thường kết nối nhiều miền bảo mật khác nhau. Một người vận hành có thể được phép xem log ứng dụng nhưng không được xem audit log quản trị, log xác thực hoặc dữ liệu thuộc tenant khác.

Các tài sản cần kiểm kê:

- Web UI, mobile/admin client và query API.
- Identity provider, session store và role mapping.
- Log index, bucket, archive và backup.
- Search cluster, query engine và cache.
- Saved query, dashboard, alert và shared link.
- Export worker, file storage tạm và download endpoint.
- Connector tới cloud logging, SIEM hoặc hệ thống bên ngoài.
- Audit log ghi lại hoạt động của chính Log viewer.
- Secret, token và service identity dùng để truy vấn backend.

Một bản inventory nên ghi owner, environment, endpoint, data classification, tenant scope, authentication method, authorization policy, retention, export capability, integration và thời điểm review. Ghi rõ dữ liệu nào được xem trực tiếp, dữ liệu nào chỉ được tổng hợp hoặc che bớt.

## 3. Luồng dữ liệu và điểm vào

Mô hình hóa các luồng từ nguồn tới người xem:

| Luồng | Điểm vào/đích | Câu hỏi bảo mật |
|---|---|---|
| Log ingestion | Agent/API/syslog → pipeline | Ai được gửi log? Có thể giả mạo source hoặc làm ngập ingestion không? |
| Query | Browser/API client → query service | Identity nào truy vấn được index, tenant và time range nào? |
| Result rendering | Query service → browser | Nội dung log có được encode an toàn không? |
| Export | Viewer → export worker/storage | Quyền export có giống quyền xem không? File tạm được bảo vệ ra sao? |
| Saved search | User → saved query store | Ai sở hữu, ai chia sẻ và truy vấn chạy với quyền của ai? |
| Live tail | Viewer → stream/WebSocket | Kết nối có xác thực lại và giới hạn phạm vi dữ liệu không? |
| Integration | Viewer → SIEM/ticket/chat | Dữ liệu nào được gửi ra ngoài và ai nhận được? |

Không giả định rằng người có quyền truy cập trang Log viewer tự động có quyền với mọi dữ liệu phía sau. Authorization cần được áp dụng tại query service hoặc backend cho từng request, không chỉ ẩn menu hoặc filter trên UI.

## 4. Threat model của Log viewer

Các tình huống tấn công thường gặp:

- Người dùng có quyền thấp truy vấn log của tenant, môi trường hoặc hệ thống khác.
- Query API không kiểm tra quyền khi được gọi trực tiếp, bỏ qua filter UI.
- Export endpoint tạo file từ index rộng hơn quyền xem hiện tại.
- Log chứa HTML hoặc script do attacker đưa vào request, sau đó được render như nội dung tin cậy.
- Nội dung log chứa ký tự xuống dòng giả mạo entry khác hoặc làm sai lệch điều tra.
- Query phức tạp gây tốn CPU, memory, disk I/O hoặc làm cạn search cluster.
- Saved search hoặc shared link làm lộ truy vấn và dữ liệu ngoài phạm vi.
- Token trong URL, browser history hoặc log truy cập bị lộ.
- Người vận hành có quyền xem log nhưng không có audit về việc đã xem hoặc export gì.
- Connector chuyển log sang SaaS hoặc ticketing tool ngoài vùng dữ liệu được duyệt.
- Credential backend dùng chung cho mọi user khiến query service trở thành điểm tập trung đặc quyền.
- Log viewer bị compromise và được dùng để xóa, sửa hoặc che giấu bằng chứng.

Đánh giá từng kịch bản theo actor, điểm vào, identity, resource, quyền, tác động và khả năng phát hiện. Ưu tiên dữ liệu có độ nhạy cảm cao, quyền truy vấn rộng và các chức năng có thể đưa dữ liệu ra ngoài như export, share và integration.

## 5. Authentication và quản lý phiên

Log viewer nên dùng cơ chế đăng nhập tập trung của tổ chức, chẳng hạn SSO qua OIDC hoặc SAML, với MFA cho vai trò có quyền xem dữ liệu nhạy cảm hoặc quản trị.

Cần kiểm soát:

- Issuer/identity provider được tin cậy.
- Audience, chữ ký, expiry và claim của token.
- Ánh xạ user/group sang role có kiểm soát.
- Session cookie dùng Secure, HttpOnly và SameSite phù hợp.
- Session timeout và re-authentication cho thao tác nhạy cảm.
- Logout, revoke và offboarding có hiệu lực.
- CSRF protection cho request thay đổi cấu hình hoặc saved search.
- Không đưa access token hoặc session ID vào URL.
- Không lưu credential trong local storage nếu kiến trúc có lựa chọn an toàn hơn.
- Bảo vệ refresh token và session store.

Không dùng một tài khoản chia sẻ cho cả đội vận hành. Danh tính riêng giúp truy vết ai đã xem, tìm kiếm, export hoặc thay đổi cấu hình. Tài khoản khẩn cấp cần scope, thời hạn và audit riêng.

## 6. Authorization theo vai trò và dữ liệu

Quyền xem log nên được phân tách theo chức năng và phạm vi dữ liệu. RBAC có thể quản lý vai trò tổng quát; ABAC hoặc policy theo thuộc tính có thể giới hạn tenant, environment, application, classification và time range.

Ví dụ ma trận quyền:

| Vai trò | Tìm kiếm log | Xem dữ liệu nhạy cảm | Export | Quản lý saved search | Quản trị nguồn/index |
|---|---|---|---|---|---|
| Application operator | Ứng dụng được giao | Chỉ field đã duyệt | Hạn chế hoặc không | Cá nhân/nhóm | Không |
| Security analyst | Phạm vi điều tra được cấp | Theo case và approval | Có kiểm soát | Nhóm điều tra | Không |
| Auditor | Audit scope | Theo yêu cầu kiểm toán | Có kiểm soát | Đọc | Không |
| Platform administrator | Theo trách nhiệm vận hành | Không mặc nhiên có toàn quyền | Theo policy | Quản lý | Có |
| Break-glass operator | Phạm vi khẩn cấp | Có thể được cấp tạm thời | Có audit tăng cường | Theo incident | Theo approval |

Không mặc định platform administrator cần đọc mọi payload log. Tách quyền quản lý index, cấu hình pipeline và xem dữ liệu khi có thể. Với dữ liệu nhạy cảm, dùng just-in-time access, approval, reason code và thời hạn tự động hết quyền.

## 7. Tenant và environment isolation

Trong hệ thống multi-tenant, tenant boundary phải được thực thi ở backend. Không dựa vào tenant ID hoặc index name do browser gửi lên mà không kiểm tra với danh tính đã xác thực.

Cần:

- Lấy tenant scope từ claim hoặc mapping được tin cậy.
- Kiểm tra user được phép truy cập từng tenant và environment.
- Áp dụng filter bắt buộc tại query service hoặc policy engine.
- Ngăn client tự thay index, namespace hoặc partition để mở rộng phạm vi.
- Kiểm tra quyền khi truy vấn, export, drill-down và live tail.
- Cô lập saved search và dashboard theo owner/tenant.
- Không chia sẻ cache kết quả giữa tenant nếu cache key thiếu identity scope.
- Kiểm thử cross-tenant và cross-environment access.

Một query hợp lệ về cú pháp vẫn có thể vượt ranh giới dữ liệu nếu backend không ràng buộc index. Cần kiểm tra effective query sau khi policy được áp dụng, kể cả khi người dùng dùng API hoặc client khác UI.

## 8. Log là dữ liệu không đáng tin cậy

Log thường chứa giá trị do người dùng, hệ thống bên ngoài hoặc process khác tạo. Các trường như URL, username, user-agent, request body, error message, filename và header có thể bị attacker kiểm soát.

Cần xử lý log như untrusted input:

- Encode nội dung theo đúng context HTML, attribute, JavaScript hoặc URL.
- Dùng text rendering thay cho HTML injection.
- Không đưa message log vào innerHTML hoặc cơ chế render HTML không an toàn.
- Escape ký tự điều khiển và ký tự xuống dòng khi hiển thị dạng text.
- Không tự động mở URL hoặc link được trích từ log.
- Không thực thi lệnh hoặc expression từ nội dung log.
- Không dùng nội dung log làm template hoặc cấu hình query mà không parse an toàn.
- Giới hạn độ dài field và tổng kích thước record.
- Hiển thị rõ nguồn, timestamp và mức độ tin cậy của event.

Nếu log có chứa chuỗi <script> hoặc HTML do attacker gửi, viewer phải hiển thị nó như văn bản. Stored XSS có thể xảy ra khi payload được lưu trong log rồi hiển thị cho operator có quyền cao, biến một request bình thường thành đường chiếm phiên quản trị.

## 9. Log injection và tính toàn vẹn sự kiện

Log injection xảy ra khi input chứa ký tự điều khiển, newline hoặc cấu trúc giả làm sai lệch cách parser và viewer phân tách event. Attacker có thể tạo entry giả, che giấu hoạt động hoặc làm người điều tra hiểu nhầm thứ tự sự kiện.

Biện pháp:

- Dùng structured logging với field riêng thay vì nối chuỗi tự do.
- Escape newline, carriage return và delimiter theo format.
- Ghi timestamp do collector hoặc hệ thống tin cậy bổ sung khi phù hợp.
- Gắn source identity, host/workload ID và request/correlation ID.
- Không tin timestamp hoặc severity do client gửi mà không có provenance.
- Phân biệt event gốc với field đã enrich.
- Giữ raw event theo policy để phục vụ điều tra, đồng thời hiển thị bản đã normalize.
- Phát hiện duplicate, malformed event và source bất thường.
- Bảo vệ quyền sửa/xóa index và audit log.

Viewer nên hiển thị metadata nguồn và trạng thái parsing. Một dòng log được parse thành nhiều field không có nghĩa mọi field đều đã được xác minh. Cần giữ provenance để analyst biết giá trị nào do source gửi và giá trị nào do pipeline bổ sung.

## 10. Redaction và giảm thiểu dữ liệu nhạy cảm

Log có thể chứa password, API key, access token, cookie, session ID, payment data, PII, private key hoặc nội dung request. Tốt nhất là ngăn dữ liệu nhạy cảm đi vào log; redaction ở pipeline là lớp giảm thiểu bổ sung.

Cần:

- Xác định field cấm ghi và field cần masking.
- Redact tại nguồn hoặc pipeline trước khi dữ liệu được index rộng.
- Dùng allowlist field cho log nghiệp vụ nhạy cảm.
- Mask token, cookie, authorization header và thông tin thanh toán.
- Hạn chế log request/response body.
- Kiểm tra exception và stack trace không chứa secret.
- Phân biệt quyền xem dữ liệu đã redact và quyền truy cập bản gốc.
- Có quy trình xử lý khi phát hiện secret đã được index.
- Xác định retention và deletion trên index, archive, cache, export và backup.

Redaction cần được kiểm thử với nhiều định dạng, encoding và cách biểu diễn secret. Regex đơn giản có thể bỏ sót token bị chia nhỏ, URL-encoded hoặc nằm trong nested JSON. Khi secret đã bị ghi vào log, cần xử lý như credential exposure: thu hồi/rotate và đánh giá nơi dữ liệu đã được sao chép.

## 11. Query language và chống query abuse

Log viewer thường cho phép tìm kiếm bằng query language, filter builder hoặc raw query. Query service cần parse và giới hạn truy vấn trước khi gửi tới search backend.

Các biện pháp:

- Dùng parser hoặc query DSL có cấu trúc, tránh nối chuỗi query tùy ý.
- Ràng buộc index, tenant và field theo authorization policy.
- Giới hạn time range mặc định và tối đa theo role.
- Giới hạn số kết quả, page size, aggregation và wildcard.
- Đặt query timeout và cancellation.
- Giới hạn concurrency và rate theo user/tenant.
- Chặn truy vấn không giới hạn hoặc scan toàn bộ archive nếu không được duyệt.
- Giới hạn regex, nested query và pattern có chi phí cao.
- Dùng pagination/cursor an toàn.
- Ghi audit query metadata mà không lưu credential hoặc payload nhạy cảm.

Không chỉ dựa vào giới hạn UI. Người dùng có thể gọi API trực tiếp hoặc sửa request. Backend phải thực thi mọi giới hạn và authorization. Query builder cũng cần tránh injection vào backend query syntax, SQL hoặc expression engine.

## 12. Export, download và chia sẻ kết quả

Export thường làm dữ liệu rời khỏi môi trường Log viewer và có thể tồn tại lâu hơn retention của index. Quyền export nên được xem là quyền riêng, không tự động kế thừa từ quyền xem.

Cần kiểm soát:

- Ai được export và loại dữ liệu nào.
- Giới hạn time range, record count và file size.
- Mask/redact field trước khi export.
- Định dạng an toàn và encoding rõ ràng.
- File tạm lưu ở đâu, mã hóa ra sao và tự xóa khi nào.
- Download URL có thời hạn và gắn với identity không.
- Shared link có thể bị chuyển tiếp hoặc truy cập anonymous không.
- Export được audit với người yêu cầu, query scope, số record và mục đích.
- Không gửi file qua email/chat hoặc storage cá nhân ngoài policy.
- Ngăn spreadsheet formula injection khi export CSV.

Với CSV, giá trị bắt đầu bằng ký tự có thể được spreadsheet diễn giải thành công thức cần được xử lý an toàn theo yêu cầu của định dạng. Không chỉ escape HTML rồi cho rằng file export đã an toàn. Cần kiểm tra cách công cụ đích diễn giải cell.

## 13. Saved search, dashboard và shared link

Saved search và dashboard có thể chứa query, filter, tenant scope, tên index và dữ liệu mẫu. Shared link có thể mang query parameters hoặc token truy cập.

Cần:

- Gắn owner và scope cho mỗi saved search.
- Phân biệt private, team-shared và organization-wide.
- Kiểm tra quyền tại thời điểm mở, không chỉ lúc tạo.
- Không lưu access token hoặc secret trong query string.
- Không cho query được chia sẻ bỏ qua tenant filter.
- Version hoặc audit thay đổi saved query quan trọng.
- Xóa hoặc chuyển owner khi nhân viên rời nhóm.
- Giới hạn quyền tạo public link.
- Có expiry và revoke cho link chia sẻ.
- Không embed raw log data vào dashboard không được bảo vệ.

Saved search có thể chạy với quyền người tạo hoặc quyền người xem tùy hệ thống. Phải hiểu rõ execution identity và kiểm tra rằng một người nhận link không thể dùng quyền của người tạo để đọc dữ liệu vượt phạm vi của mình.

## 14. Live tail, WebSocket và streaming view

Live tail giúp operator xem log mới gần thời gian thực. Kết nối streaming thường tồn tại lâu và có thể tạo rủi ro nếu authorization chỉ được kiểm tra lúc mở socket.

Cần:

- Xác thực handshake và kiểm tra quyền cho từng stream.
- Ràng buộc stream với tenant, index và filter được phép.
- Revalidate session hoặc đóng kết nối khi quyền bị thu hồi.
- Giới hạn số kết nối, subscription và tốc độ event.
- Áp dụng backpressure khi client chậm.
- Không phát event từ tenant khác qua multiplex stream.
- Xử lý reconnect và token expiry an toàn.
- Không đưa token vào WebSocket URL nếu có thể tránh.
- Audit việc mở stream và phạm vi dữ liệu được subscribe.
- Encode log event an toàn trước khi render.

Không giả định quyền được kiểm tra một lần ở lúc mở trang là đủ cho một stream kéo dài nhiều giờ. Quyền có thể thay đổi trong khi kết nối còn mở; session hết hạn hoặc user bị offboard cần làm stream dừng theo policy.

## 15. API, backend và service identity

Browser không nên truy cập trực tiếp search backend bằng credential có quyền rộng. Một query service trung gian có thể xác thực user, áp dụng policy và gọi backend bằng service identity được giới hạn.

Thiết kế cần:

- Tách user identity khỏi backend service identity.
- Không cấp credential admin của search cluster cho browser.
- Giới hạn backend identity theo index, operation và read-only khi phù hợp.
- Áp dụng user/tenant authorization trước khi truy vấn.
- Kiểm tra quyền ở từng endpoint như search, export, field discovery và aggregation.
- Không để debug endpoint hoặc query proxy mở ngoài phạm vi.
- Bảo vệ internal API bằng TLS và workload identity.
- Giới hạn egress của query service tới storage/index cần thiết.
- Quản lý secret trong secret manager và rotation.
- Ghi audit principal gốc cùng service identity đã thực hiện request.

Nếu backend chỉ nhìn thấy một service account chung, audit phải giữ được danh tính người dùng cuối và policy decision tương ứng. Không để việc proxy hóa làm mất khả năng truy vết.

## 16. Cache, pagination và kết quả cũ

Query result có thể được cache để giảm tải. Cache tạo nguy cơ rò rỉ chéo nếu key không bao gồm user, tenant, role, index và filter cần thiết.

Cần:

- Đưa authorization scope vào cache key.
- Không chia sẻ cache giữa tenant hoặc role khác nhau.
- Xóa/invalidate cache khi quyền hoặc dữ liệu thay đổi theo policy.
- Giới hạn TTL theo độ nhạy cảm và tính cập nhật.
- Không cache response chứa token hoặc secret.
- Ràng buộc cursor với query và identity ban đầu.
- Kiểm tra authorization lại khi dùng cursor hoặc tải trang tiếp theo.
- Không để pagination token cho phép sửa index hoặc tenant.
- Audit export từ cache nếu dữ liệu được tải xuống.

Một user có thể bị thu hồi quyền trong khi kết quả cũ vẫn nằm trong cache hoặc tab đang mở. Cần quyết định rõ thời gian hiệu lực của dữ liệu đã truy xuất và cách xử lý khi role/session thay đổi.

## 17. Search backend và storage protection

Log viewer thường dựa trên search engine, database, object storage hoặc SIEM backend. Đây là tài sản có lượng dữ liệu lớn và có thể chứa bản gốc trước redaction.

Cần:

- Private network hoặc endpoint restriction cho backend.
- Authentication riêng cho query service và administrator.
- RBAC index/collection-level.
- Tách quyền read, write, delete, manage và snapshot.
- Encryption at rest và TLS giữa các thành phần.
- Bảo vệ snapshot, archive và backup.
- Giới hạn admin console và management API.
- Theo dõi thay đổi index template, mapping, pipeline và retention.
- Hạn chế quyền xóa hoặc sửa log phục vụ điều tra.
- Kiểm tra khả năng phục hồi và integrity của archive.

Không để browser hoặc user role truy cập trực tiếp backend chỉ vì nó nằm trong mạng private. Một query endpoint có thể làm lộ dữ liệu dù storage không public; ngược lại, backend bị public hoặc credential dùng chung có thể bỏ qua toàn bộ kiểm soát của viewer.

## 18. Audit chính hoạt động của Log viewer

Log viewer vừa đọc log vừa cần tạo audit về chính hoạt động đọc đó. Nếu không ghi lại ai đã xem, tìm kiếm, export hoặc chia sẻ dữ liệu, tổ chức khó điều tra việc lạm dụng quyền.

Các event nên audit:

- Đăng nhập, logout, session failure và role change.
- Query được gửi, phạm vi index/tenant/time range và kết quả tổng quan.
- Truy cập field hoặc record nhạy cảm.
- Export, download và shared link creation/access.
- Tạo, sửa, chia sẻ hoặc xóa saved search/dashboard.
- Mở/đóng live tail hoặc subscription.
- Thay đổi connector, index, retention hoặc masking rule.
- Thay đổi quyền và cấu hình authentication.
- Truy cập break-glass và approval.
- Hành động quản trị backend.

Audit record nên có principal, action, resource scope, purpose/reason, timestamp, source, result và correlation ID. Tránh ghi toàn bộ query nếu query có thể chứa PII hoặc secret; có thể lưu query fingerprint và metadata theo policy. Audit của Log viewer cần được chuyển tới hệ thống độc lập để người quản trị viewer không thể dễ dàng sửa/xóa dấu vết.

## 19. Monitoring và phát hiện hành vi bất thường

Các tín hiệu cần theo dõi:

- Một user truy vấn nhiều index hoặc tenant ngoài hành vi thường lệ.
- Query time range quá rộng hoặc lượng record trả về tăng đột biến.
- Nhiều lần truy cập field nhạy cảm hoặc authentication failure.
- Export lớn, lặp lại hoặc ngoài giờ làm việc.
- Tạo shared link hoặc thay đổi saved search bất thường.
- Truy cập từ thiết bị, địa chỉ hoặc vị trí mới theo policy.
- Query timeout, wildcard scan hoặc aggregation nặng.
- Tăng đột biến live-tail connection hoặc stream subscription.
- Backend service identity thực hiện query ngoài phạm vi.
- Thay đổi masking, retention, index permission hoặc audit policy.
- Ingestion tăng bất thường hoặc source mới gửi log.

Cảnh báo cần kết hợp identity, query metadata, data classification và hành vi lịch sử. Không chỉ dựa vào IP hoặc giờ truy cập vì operator có thể làm việc từ nhiều mạng hợp lệ. Cần có quy trình phân biệt hoạt động điều tra được phê duyệt với truy cập trái phép.

## 20. Availability và resource exhaustion

Log viewer có thể trở thành điểm gây quá tải cho search cluster hoặc storage nếu truy vấn không được giới hạn. Một user hoặc automation có thể vô tình chạy query toàn bộ index, wildcard trên field lớn, aggregation sâu hoặc live tail quá rộng.

Biện pháp:

- Giới hạn time range mặc định và tối đa.
- Giới hạn số record, page size, aggregation bucket và export size.
- Đặt query timeout, cancellation và concurrency quota.
- Dùng rate limit theo user, tenant và role.
- Ưu tiên index/time partition phù hợp.
- Dùng pagination và streaming có backpressure.
- Tách workload điều tra nặng khỏi query vận hành thường ngày.
- Theo dõi CPU, memory, disk I/O, queue depth và query latency.
- Có circuit breaker và graceful degradation.
- Không cho phép người dùng chạy arbitrary backend query nếu không có nhu cầu.

Không tăng tài nguyên backend trước khi xác định query gây tải và quyền của người gửi. Cần giữ khả năng operator truy cập log phục vụ sự cố ngay cả khi hệ thống đang chịu tải cao.

## 21. Retention, privacy và lifecycle dữ liệu

Log có thể chứa dữ liệu cá nhân hoặc thông tin hoạt động nhạy cảm. Thời gian lưu cần dựa trên mục đích, yêu cầu pháp lý/hợp đồng, nhu cầu điều tra và chi phí.

Cần xác định:

- Loại log và data classification.
- Thời hạn lưu theo index, archive, backup và export.
- Quyền legal hold hoặc preservation khi có incident.
- Quy trình xóa dữ liệu hết hạn.
- Cách xử lý yêu cầu xóa hoặc hạn chế dữ liệu cá nhân.
- Khu vực lưu trữ và chuyển dữ liệu xuyên biên giới.
- Quyền truy cập archive và restore.
- Thời gian tồn tại của cache, saved search và shared link.
- Redaction tại source và pipeline.
- Bằng chứng thực thi retention/deletion.

Không kéo dài retention vô hạn chỉ vì storage còn dung lượng. Lưu quá lâu tăng tác động khi tài khoản hoặc backend bị compromise. Ngược lại, xóa quá sớm có thể làm mất bằng chứng; cần có policy rõ ràng và ngoại lệ được phê duyệt.

## 22. Kiểm thử bảo mật Log viewer

Kiểm thử cần bao phủ giao diện, API, authorization, nội dung log, export và backend. Chỉ thực hiện trong tenant, index và môi trường được phê duyệt.

Các nhóm kiểm tra:

1. **Authentication:** session hết hạn, token sai hoặc user đã offboard không truy cập được.
2. **RBAC/ABAC:** user chỉ xem index, tenant, field và environment được cấp.
3. **Direct API access:** gọi query/export API trực tiếp không bỏ qua filter UI.
4. **Cross-tenant:** thay tenant/index/cursor không mở rộng dữ liệu.
5. **Stored XSS:** chuỗi HTML/script trong log được hiển thị như text.
6. **Log injection:** newline/control character không giả mạo event hoặc làm sai parser.
7. **Query abuse:** wildcard, regex, time range và aggregation bị giới hạn.
8. **Export:** quyền, redaction, file size, expiry và CSV formula handling đúng.
9. **Saved search/share:** người nhận link vẫn bị kiểm tra quyền theo identity của họ.
10. **Live tail:** stream dừng khi session/quyền hết hạn và không trộn tenant.
11. **Cache/pagination:** cache key và cursor không làm rò rỉ kết quả chéo.
12. **Secret leakage:** token, cookie, password và PII được che trong UI/export/log.
13. **Backend isolation:** browser không truy cập trực tiếp search backend bằng credential rộng.
14. **Audit:** query, export, share và admin action được ghi nhận.
15. **Availability:** query nặng và export lớn không làm cạn tài nguyên.
16. **Retention:** dữ liệu hết hạn được xử lý đúng ở index, archive, cache và export.

Dùng log giả có payload thử nghiệm và tài khoản test theo từng role. Không chèn payload vào log production hoặc truy vấn dữ liệu ngoài phạm vi. Lưu lại identity, resource scope, policy version, điều kiện và kết quả kiểm thử.

## 23. Incident response khi Log viewer bị lạm dụng

Khi phát hiện truy cập trái phép hoặc rò rỉ qua Log viewer, cần xác định dữ liệu nào đã bị xem hoặc xuất, danh tính nào thực hiện và các đường truy cập có thể bị bỏ qua.

Quy trình tham khảo:

1. Xác định user, session, source, endpoint, query/export ID và thời điểm.
2. Bảo toàn audit log của viewer, identity provider, query service và backend.
3. Thu hồi session/token hoặc tạm khóa tài khoản có dấu hiệu compromise.
4. Giới hạn role, index permission hoặc export capability bị lạm dụng.
5. Xác định tenant, time range, index, field và số record đã truy cập.
6. Kiểm tra file export, shared link, cache và destination integration.
7. Nếu có secret trong log, thu hồi/rotate credential liên quan.
8. Nếu có stored XSS, cô lập payload, sửa render path và rà soát session bị ảnh hưởng.
9. Kiểm tra query backend và storage có bị truy cập trực tiếp không.
10. Bảo toàn bằng chứng trước khi xóa hoặc sửa log.
11. Khôi phục quyền và cấu hình từ nguồn kiểm soát đáng tin cậy.
12. Cập nhật alert, masking, authorization và quy trình review.

Không chỉ xóa shared link hoặc đóng tab rồi kết luận sự cố đã kết thúc. File export có thể đã được tải xuống, cache có thể còn tồn tại và token có thể vẫn hợp lệ ở endpoint khác. Cần đánh giá phạm vi dữ liệu đã rời khỏi hệ thống và thực hiện nghĩa vụ thông báo theo quy trình áp dụng.

## 24. Chỉ số quản lý Log viewer

Có thể theo dõi:

- **Tỷ lệ Log viewer/API có inventory và owner:** đo mức độ bao phủ tài sản.
- **Tỷ lệ truy cập qua SSO/MFA:** theo vai trò và mức độ nhạy cảm.
- **Tỷ lệ index/tenant có authorization backend:** xác minh không chỉ lọc ở UI.
- **Số role có quyền export hoặc xem field nhạy cảm:** theo dõi đặc quyền.
- **Tỷ lệ log đã redacted trước khi index:** giảm dữ liệu nhạy cảm lưu trữ.
- **Số lần query vượt scope hoặc bị từ chối:** phát hiện thử truy cập trái phép.
- **Số export lớn hoặc shared link đang hoạt động:** theo dõi data egress.
- **Tỷ lệ query/export/admin action có audit:** đo khả năng truy vết.
- **Tỷ lệ test stored XSS/log injection/cross-tenant pass:** kiểm tra xử lý input và isolation.
- **Query timeout và resource usage:** theo dõi availability.
- **Tỷ lệ dữ liệu hết hạn được xóa đúng policy:** đo retention lifecycle.
- **Thời gian thu hồi session/credential sau incident:** đo khả năng phản ứng.

Không đánh giá an toàn chỉ bằng số lượng người dùng có MFA hoặc số query bị chặn. Cần kết hợp quyền thực tế, dữ liệu có thể truy cập, export path, audit coverage, khả năng chống XSS và chất lượng vận hành.

## 25. Sai lầm thường gặp

- **Chỉ bảo vệ trang UI:** API trực tiếp hoặc export endpoint vẫn có thể bỏ qua filter.
- **Dùng một backend credential cho mọi user:** mất khả năng áp dụng quyền theo người xem.
- **Tin log là dữ liệu nội bộ đáng tin:** attacker có thể kiểm soát một phần nội dung.
- **Render log như HTML:** tạo stored XSS trong công cụ operator.
- **Không escape newline/control character:** cho phép log injection và giả mạo event.
- **Cho phép query toàn bộ index mặc định:** tăng rủi ro lộ dữ liệu và quá tải.
- **Quyền xem tự động bao gồm export:** làm dữ liệu dễ rời khỏi môi trường kiểm soát.
- **Shared link không expiry:** dữ liệu có thể bị truy cập sau khi mục đích kết thúc.
- **Cache không gắn với identity/tenant:** có thể trả kết quả của người khác.
- **Không audit hành động đọc:** khó điều tra insider misuse hoặc credential compromise.
- **Ghi secret vào log rồi chỉ che ở UI:** dữ liệu gốc vẫn còn trong index/archive.
- **Không bảo vệ saved search/live tail:** quyền có thể bị mở rộng qua query hoặc stream.
- **Không giới hạn query:** một truy vấn có thể làm suy giảm search backend.
- **Coi retention dài là luôn tốt:** tăng lượng dữ liệu có thể bị lộ.
- **Không kiểm tra export CSV:** công cụ spreadsheet có thể diễn giải nội dung thành công thức.
- **Không lưu audit độc lập:** người có quyền admin viewer có thể xóa dấu vết.

## 26. Checklist thực hành

Khi thiết kế hoặc rà soát Log viewer, hãy kiểm tra:

- [ ] UI, query API, export API, live tail, saved search và backend endpoint đã được kiểm kê chưa?
- [ ] Mỗi nguồn log, index và archive có owner, classification và retention không?
- [ ] SSO/MFA, session expiry, logout và offboarding được kiểm soát không?
- [ ] Authorization được thực thi ở backend theo user, tenant, environment, index và field không?
- [ ] Quyền xem, export, share, quản trị pipeline và quản trị index được tách không?
- [ ] Browser không có credential truy cập trực tiếp search backend không?
- [ ] Log được render như text và encode theo context để chống stored XSS không?
- [ ] Newline, control character và delimiter được xử lý để chống log injection không?
- [ ] Query parser, time range, wildcard, regex, aggregation và concurrency có giới hạn không?
- [ ] Export có permission riêng, redaction, expiry, size limit và audit không?
- [ ] CSV export được kiểm tra chống formula injection không?
- [ ] Saved search, dashboard, shared link và live tail được giới hạn theo identity không?
- [ ] Cache key và pagination cursor gắn với authorization scope không?
- [ ] Secret, token, cookie, PII và payment data được ngăn ghi hoặc redacted trước khi index không?
- [ ] Search backend, archive, snapshot và backup có network isolation, TLS và encryption không?
- [ ] Audit ghi query, field nhạy cảm, export, share và admin action không?
- [ ] Audit log được lưu ở hệ thống độc lập và có retention phù hợp không?
- [ ] Có cảnh báo cho truy vấn bất thường, export lớn, cross-tenant attempt và quyền thay đổi không?
- [ ] Có test trực tiếp API, cross-tenant, stored XSS, log injection, cache và availability không?
- [ ] Có quy trình incident để thu hồi session, xác định dữ liệu đã xem/export và rotate secret không?
- [ ] Retention/deletion được áp dụng cho index, archive, cache, saved search và export không?

Log viewer là điểm truy cập vào dữ liệu vận hành và bằng chứng bảo mật, vì vậy quyền xem, truy vấn và export có thể ảnh hưởng trực tiếp tới tính bí mật và khả năng điều tra. Khi inventory bao phủ cả UI lẫn API/backend, authorization được thực thi theo identity và dữ liệu, log được render như input không tin cậy, query/export có giới hạn, hoạt động xem được audit và retention được quản lý, tổ chức có thể giảm nguy cơ lộ dữ liệu, stored XSS, log injection và lạm dụng công cụ vận hành.
