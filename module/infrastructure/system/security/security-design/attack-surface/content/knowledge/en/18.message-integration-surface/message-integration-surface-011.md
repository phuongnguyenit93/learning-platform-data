# Third-party API

Third-party API là giao diện lập trình do một tổ chức bên ngoài cung cấp hoặc vận hành, được ứng dụng sử dụng để trao đổi dữ liệu hay yêu cầu thực hiện một chức năng. Ví dụ gồm cổng thanh toán, dịch vụ định danh, nền tảng gửi email/SMS, bản đồ, vận chuyển, phân tích dữ liệu, lưu trữ, kiểm tra gian lận và API của đối tác kinh doanh. Tích hợp có thể là ứng dụng nội bộ chủ động gọi API của nhà cung cấp, hoặc nhà cung cấp gọi webhook/API callback do tổ chức công bố.

Trong message và integration attack surface, mỗi tích hợp tạo thêm một ranh giới tin cậy. Ứng dụng có thể gửi dữ liệu nội bộ ra ngoài, nhận dữ liệu do bên thứ ba kiểm soát, cấp credential cho nhà cung cấp hoặc cho phép hệ thống bên ngoài kích hoạt hành động trong môi trường của mình. API có TLS và token hợp lệ vẫn có thể trả dữ liệu sai, bị compromise, thay đổi hành vi hoặc ngừng hoạt động. Vì vậy, cần kiểm soát cả request đi ra, response đi vào, webhook đi vào và vòng đời của đối tác.

Quản lý Third-party API an toàn cần kiểm kê nhà cung cấp và endpoint, xác định mục đích và dữ liệu trao đổi, giới hạn danh tính và quyền, kiểm soát network egress, xác minh response và webhook, xử lý lỗi có giới hạn, bảo vệ log/secret, theo dõi thay đổi hợp đồng API và chuẩn bị quy trình thu hồi tích hợp khi có sự cố.

## 1. Các mô hình tích hợp phổ biến

Third-party API có thể tham gia vào hệ thống theo nhiều cách:

| Mô hình | Luồng chính | Rủi ro cần kiểm soát |
|---|---|---|
| Outbound request | Ứng dụng gọi API của nhà cung cấp | Lộ credential/dữ liệu, SSRF, response độc hại |
| Inbound webhook | Nhà cung cấp gọi endpoint của tổ chức | Giả mạo request, replay, payload độc hại |
| Bidirectional integration | Hai bên gọi API của nhau | Quyền hai chiều và trách nhiệm xử lý không rõ |
| API gateway/aggregator | Một dịch vụ trung gian gọi nhiều nhà cung cấp | Tập trung credential và dữ liệu, blast radius lớn |
| SDK/client library | Ứng dụng dùng thư viện do nhà cung cấp phát hành | Supply-chain risk, dependency và telemetry |
| Embedded/managed integration | Nền tảng SaaS kết nối trực tiếp tới hệ thống nội bộ | Quyền delegated, token dài hạn và data sharing |
| Batch/file API | Trao đổi file qua API hoặc storage endpoint | File độc hại, dữ liệu thừa và xử lý bất đồng bộ |

Một tích hợp có thể dùng nhiều mô hình cùng lúc. Ví dụ, ứng dụng gửi request tạo giao dịch, sau đó nhà cung cấp gửi webhook thông báo kết quả. Cần mô hình hóa toàn bộ vòng đời thay vì chỉ kiểm tra request outbound đầu tiên.

## 2. Inventory và ownership của tích hợp

Mỗi tích hợp cần có hồ sơ giúp xác định ai chịu trách nhiệm, endpoint nào được dùng và dữ liệu nào rời khỏi hoặc đi vào tổ chức.

| Trường | Nội dung cần ghi |
|---|---|
| Integration ID | Định danh duy nhất |
| Provider | Tên nhà cung cấp và dịch vụ |
| Business owner | Nhóm nghiệp vụ chịu trách nhiệm |
| Technical owner | Nhóm kỹ thuật vận hành tích hợp |
| Purpose | Mục đích và chức năng được sử dụng |
| API base URL | Hostname, môi trường và API version |
| Direction | Outbound, inbound webhook hoặc hai chiều |
| Identity | OAuth client, API key, mTLS certificate hoặc workload identity |
| Scopes/permissions | Quyền và tài nguyên được truy cập |
| Data exchanged | Request, response, webhook và phân loại dữ liệu |
| Network path | Egress proxy, firewall, DNS và ingress gateway |
| Dependencies | SDK, gateway, queue, secret manager và downstream |
| Contract | SLA, rate limit, retention và điều khoản hỗ trợ |
| Lifecycle | Ngày bắt đầu, review, expiry và quy trình offboarding |
| Evidence | Approval, test, security review và audit reference |

Inventory cần bao gồm cả tích hợp do developer tự thêm bằng SDK, automation, low-code tool hoặc SaaS connector. Nếu chỉ dựa vào danh sách procurement, có thể bỏ sót API key được tạo trực tiếp, endpoint thử nghiệm hoặc webhook cũ.

## 3. Threat model và trust boundary

Xác định các actor và tài sản trước khi thiết kế tích hợp:

- Ứng dụng hoặc workload nội bộ gọi API.
- Nhà cung cấp và hệ thống vận hành của họ.
- Nhân viên hoặc quản trị viên có quyền cấu hình tích hợp.
- CI/CD và secret manager giữ credential.
- API gateway, proxy hoặc adapter trung gian.
- Người dùng cuối có thể kích hoạt request hoặc cung cấp dữ liệu.
- Attacker kiểm soát endpoint, DNS, SDK, credential hoặc tài khoản đối tác.

Các kịch bản cần đánh giá:

- API key hoặc OAuth client secret bị lộ trong source, log hoặc pipeline.
- Credential có quyền quá rộng cho phép truy cập dữ liệu ngoài mục đích.
- Response của nhà cung cấp chứa dữ liệu sai định dạng hoặc nội dung độc hại.
- DNS, redirect hoặc URL đầu vào khiến ứng dụng gửi request tới mạng nội bộ.
- Webhook giả mạo hoặc replay làm thay đổi trạng thái giao dịch.
- Nhà cung cấp bị compromise và phát tán dữ liệu hoặc lệnh độc hại.
- API version thay đổi làm client xử lý sai hoặc bỏ qua kiểm tra.
- Retry storm gây quá tải hệ thống của tổ chức hoặc nhà cung cấp.
- Tích hợp ngừng hoạt động nhưng credential và quyền vẫn còn hiệu lực.
- Dữ liệu cá nhân được gửi vượt mục đích hoặc retention đã phê duyệt.

Với mỗi kịch bản, ghi nguồn, đích, identity, dữ liệu, quyền, tác động, khả năng phát hiện và biện pháp giảm thiểu. Không giả định bên thứ ba đáng tin cậy chỉ vì đã qua procurement hoặc có chứng chỉ bảo mật.

## 4. Xác minh nhà cung cấp và phạm vi dịch vụ

Trước khi tích hợp, xác định chính xác pháp nhân, sản phẩm, môi trường và endpoint chính thức. Nhà cung cấp có thể có nhiều API host cho production, sandbox, region hoặc sản phẩm khác nhau.

Cần làm rõ:

- Tên pháp nhân và đơn vị vận hành dịch vụ.
- API hostname và tài liệu chính thức.
- Môi trường sandbox/test và production.
- Khu vực lưu trữ và xử lý dữ liệu.
- Subprocessor hoặc dịch vụ phụ thuộc.
- Quy trình thông báo sự cố và thay đổi bảo mật.
- SLA, rate limit, support channel và maintenance window.
- Chính sách retention, export và xóa dữ liệu.
- Cơ chế xác thực, rotation và thu hồi credential.
- Quy trình ngừng dịch vụ và chuyển đổi nhà cung cấp.

Không dùng endpoint lấy từ email, ticket hoặc tài liệu không xác minh nếu nó có thể nhận credential hoặc dữ liệu production. Quản lý allowlist hostname và certificate theo nguồn chính thức, có review khi nhà cung cấp thay đổi.

## 5. Authentication và lựa chọn credential

Cơ chế xác thực cần phù hợp với loại tích hợp và khả năng của nhà cung cấp:

- **OAuth 2.0 client credentials:** phù hợp cho service-to-service khi client đại diện cho ứng dụng, không phải người dùng.
- **OAuth authorization code:** phù hợp khi ứng dụng cần quyền delegated thay mặt người dùng; nên dùng PKCE cho public client theo mô hình hỗ trợ.
- **API key:** thường xác định ứng dụng hoặc project; cần scope, rotation và hạn chế quyền.
- **mTLS:** xác thực client bằng certificate ở tầng kết nối.
- **HMAC request signing:** xác minh tính toàn vẹn và nguồn request theo secret dùng chung.
- **Workload identity/federation:** trao đổi danh tính workload lấy credential ngắn hạn khi nhà cung cấp hỗ trợ.

Không chọn cơ chế chỉ vì dễ triển khai. Cần xem credential đại diện cho ai, có thể truy cập resource nào, thời hạn bao lâu, cách thu hồi và có thể giới hạn theo môi trường hoặc network không.

Tách credential production khỏi sandbox, developer và CI. Không dùng API key cá nhân của nhân viên cho tích hợp chạy lâu dài. Mỗi ứng dụng hoặc môi trường nên có client identity riêng để dễ thu hồi và điều tra.

## 6. OAuth scope, audience và token lifecycle

Với OAuth, cần giới hạn quyền theo scope và audience phù hợp. Scope xác định loại quyền được cấp; audience xác định resource server hoặc API dự kiến nhận token. Token được phát hành cho một API không nên được chấp nhận ở API khác chỉ vì cùng issuer.

Cần kiểm tra:

- Authorization server/issuer được tin cậy.
- Client ID và phương thức xác thực client.
- Scope chỉ gồm quyền tích hợp cần thiết.
- Audience khớp API đích.
- Thời hạn access token ngắn phù hợp.
- Refresh token được bảo vệ và chỉ cấp khi cần.
- Token cache không chia sẻ sai giữa user, tenant hoặc môi trường.
- Quy trình revoke, rotate secret và xử lý client bị compromise.
- Claim và chữ ký được xác minh theo metadata chính thức.

Không tự giải mã JWT rồi tin claim mà không xác minh chữ ký, issuer, audience, expiry và các điều kiện cần thiết. Không đưa access token vào URL query string vì URL có thể xuất hiện trong log, browser history hoặc referrer.

## 7. Lưu trữ và xoay vòng API key/secret

API key, client secret, private key và HMAC secret là credential có thể cấp quyền truy cập hệ thống bên ngoài. Cần bảo vệ chúng như dữ liệu nhạy cảm.

Các biện pháp:

- Lưu trong secret manager hoặc kho credential được kiểm soát.
- Chỉ workload cần thiết mới được đọc secret.
- Không hardcode trong source, Dockerfile, image, config public hoặc notebook.
- Không commit vào Git kể cả repository private.
- Không in credential trong log, exception hoặc telemetry.
- Tránh truyền secret qua command line nếu có thể bị ghi vào process listing.
- Dùng credential riêng cho từng integration và environment.
- Xoay vòng định kỳ hoặc theo policy; hỗ trợ overlap ngắn khi chuyển key.
- Thu hồi ngay khi nghi ngờ lộ hoặc khi tích hợp kết thúc.
- Kiểm tra backup, cache và CI artifact có chứa secret cũ không.

Rotation cần có quy trình vận hành: tạo credential mới, cập nhật secret store, xác minh request thành công, thu hồi credential cũ và kiểm tra log. Không để hai key cùng hoạt động vô thời hạn nếu không có lý do.

## 8. TLS, certificate và endpoint validation

Outbound API cần dùng HTTPS/TLS và xác minh certificate chain cùng hostname. Không bỏ qua lỗi certificate, dùng chế độ insecure hoặc tự chấp nhận mọi certificate trong production.

Cần:

- Dùng hostname chính thức và kiểm tra certificate.
- Duy trì trust store và quy trình CA rotation.
- Theo dõi certificate expiry và thay đổi endpoint.
- Dùng mTLS nếu nhà cung cấp yêu cầu hoặc mô hình threat phù hợp.
- Bảo vệ private key của client certificate.
- Kiểm tra redirect và không chuyển credential sang host khác.
- Hạn chế TLS version/cipher theo baseline được hỗ trợ.
- Xác minh TLS ở mọi hop nếu có proxy hoặc gateway.
- Không giả định TLS chấm dứt tại proxy đồng nghĩa traffic nội bộ sau proxy đã được bảo vệ.

TLS bảo vệ kênh truyền tới endpoint đã xác minh. Nó không xác nhận response đúng về nghiệp vụ, không bảo đảm nhà cung cấp xử lý dữ liệu đúng mục đích và không thay thế authorization.

## 9. Network egress và kiểm soát đích outbound

Ứng dụng gọi third-party API thường cần egress ra Internet hoặc mạng đối tác. Nếu mọi workload được phép kết nối tới mọi địa chỉ, một lỗi SSRF hoặc credential compromise có thể tạo đường truy cập rộng.

Thiết kế nên:

- Chỉ cho phép workload cần tích hợp có egress.
- Dùng egress proxy hoặc gateway tập trung khi phù hợp.
- Allowlist hostname/domain và port của nhà cung cấp theo nhu cầu.
- Theo dõi DNS resolution và thay đổi địa chỉ IP.
- Hạn chế truy cập tới loopback, link-local, private network và cloud metadata endpoint.
- Không cho service có dữ liệu nhạy cảm gọi URL tùy ý từ request người dùng.
- Ghi nhận destination, identity và integration ID.
- Rà soát IPv4/IPv6, proxy bypass và đường egress trực tiếp.
- Tách egress production khỏi development và sandbox.

Allowlist IP tĩnh có thể không phù hợp với nhà cung cấp dùng CDN hoặc dải IP thay đổi. Khi đó, dùng proxy/FQDN-aware control nếu có, kết hợp xác minh TLS hostname và quản lý cập nhật endpoint theo nguồn chính thức. Không mở toàn bộ dải cloud provider chỉ để tránh phải cập nhật allowlist.

## 10. SSRF, redirect và URL manipulation

Nếu ứng dụng nhận URL từ người dùng hoặc message rồi dùng URL đó để gọi third-party API, attacker có thể lợi dụng request để truy cập dịch vụ nội bộ hoặc metadata endpoint.

Các kiểm soát:

- Ưu tiên chọn provider/endpoint từ cấu hình tin cậy, không nhận base URL tùy ý.
- Parse URL bằng thư viện chuẩn, không kiểm tra bằng substring.
- Allowlist scheme, hostname, port và path cần thiết.
- Chặn loopback, link-local, private IP và metadata endpoint nếu không có use case.
- Kiểm tra DNS resolution và địa chỉ thực tế trước kết nối.
- Xử lý DNS rebinding và thay đổi IP trong thời gian kết nối theo khả năng của HTTP client/proxy.
- Tắt redirect hoặc giới hạn redirect; kiểm tra lại host ở mỗi bước.
- Không chuyển Authorization header hoặc client credential sang host khác.
- Đặt timeout, response size limit và giới hạn số redirect.
- Giới hạn egress ở tầng network để có defense in depth.

Không coi URL có hostname hợp lệ ban đầu là an toàn nếu client tự động theo redirect sang địa chỉ khác. Cần kiểm tra đích cuối và bảo đảm credential không bị chuyển tiếp.

## 11. Request construction và data minimization

Chỉ gửi trường dữ liệu cần thiết cho chức năng đã phê duyệt. Mỗi request cần có schema, mục đích và phân loại dữ liệu rõ ràng.

Cần rà soát:

- Có gửi PII, payment data, credential hoặc dữ liệu nội bộ không cần thiết không?
- Có thể dùng reference/tokenized ID thay cho dữ liệu đầy đủ không?
- Query parameter có chứa secret hoặc dữ liệu cá nhân không?
- Header có chứa thông tin nội bộ, hostname hoặc user identity không cần thiết không?
- Request body có chứa field debug hoặc metadata thừa không?
- Có giới hạn kích thước và số lượng record không?
- Có xác minh consent, purpose và tenant trước khi gửi không?
- Có mã hóa hoặc tokenization ở tầng ứng dụng khi cần không?

Data minimization giảm tác động khi nhà cung cấp, log hoặc API credential bị compromise. Không gửi toàn bộ object nội bộ chỉ vì API có thể nhận nó. Chỉ ánh xạ field được phép qua adapter và review schema khi provider thêm trường mới.

## 12. Response validation và xử lý dữ liệu trả về

Response từ third-party API là input không đáng tin cậy. Provider có thể bị compromise, trả lỗi sai định dạng, thay đổi schema hoặc phản hồi dữ liệu do một nguồn khác kiểm soát.

Cần:

- Xác minh HTTP status và Content-Type.
- Giới hạn response size, nesting depth và số phần tử.
- Parse bằng thư viện được cập nhật.
- Validate schema, kiểu dữ liệu, range và business invariant.
- Xử lý field thiếu, field lạ và API version khác.
- Không tin ID, tenant, role hoặc trạng thái chỉ vì provider trả về.
- Không dùng response trực tiếp trong SQL, shell, template, file path hoặc URL.
- Xác minh chữ ký hoặc checksum nếu giao thức cung cấp.
- Không hiển thị error body nguyên vẹn cho người dùng.
- Lưu provider request ID để hỗ trợ điều tra mà không ghi payload nhạy cảm.

Một HTTP 200 chỉ cho biết request được xử lý ở tầng giao thức. Nó không chứng minh dữ liệu đúng, giao dịch đã hoàn tất hoặc trạng thái nghiệp vụ hợp lệ. Cần kiểm tra business status và đối soát khi hành động có tác động tài chính hoặc dữ liệu quan trọng.

## 13. Webhook inbound và xác minh chữ ký

Webhook là request do nhà cung cấp gửi tới endpoint của tổ chức khi một sự kiện xảy ra. Endpoint webhook cần xác minh nguồn request trước khi thực hiện side effect.

Các biện pháp:

- Dùng HTTPS và endpoint riêng cho từng integration khi phù hợp.
- Xác minh chữ ký HMAC hoặc chữ ký bất đối xứng theo tài liệu provider.
- Tính chữ ký trên đúng raw request body và canonicalization được quy định.
- Dùng constant-time comparison khi so sánh MAC.
- Xác minh timestamp và giới hạn thời gian chấp nhận để giảm replay.
- Dùng event ID để deduplicate.
- Xác minh account/merchant/tenant reference theo dữ liệu đã đăng ký.
- Không tin IP source đơn lẻ nếu provider không cam kết và duy trì dải IP.
- Trả response nhanh sau khi xác minh và đưa xử lý nặng vào queue an toàn.
- Không thực hiện hành động nghiệp vụ trước khi xác minh chữ ký.

Nếu provider dùng shared secret, cần quản lý key version và rotation. Nếu dùng public key hoặc certificate, xác minh issuer, key ID và quy trình thay key. Khi hỗ trợ nhiều provider, không dùng một secret chung cho mọi webhook.

## 14. Chống replay và xử lý webhook trùng

Webhook có thể được gửi lại do timeout, retry của provider hoặc hành vi replay độc hại. Consumer webhook cần thiết kế idempotent.

Cần:

- Xác minh timestamp hoặc nonce theo giao thức.
- Dùng event ID duy nhất và lưu trạng thái đã xử lý.
- Đặt unique constraint cho event key phù hợp.
- Không chỉ dựa vào thứ tự nhận webhook.
- Xác minh trạng thái giao dịch qua API chính thức khi event quan trọng.
- Ghi nhận duplicate mà không thực hiện side effect lần nữa.
- Có retention cho deduplication record phù hợp với retry window.
- Xử lý event đến muộn và event trạng thái cũ.
- Đối soát giao dịch định kỳ với provider nếu nghiệp vụ yêu cầu.

Không giả định provider chỉ gửi một lần hoặc gửi theo đúng thứ tự. Ví dụ, webhook payment có thể đến lặp hoặc trạng thái cập nhật có thể đến sau trạng thái hoàn tất. Cần dùng state machine và version/sequence khi có thể.

## 15. Rate limit, timeout và retry

Third-party API thường có quota, rate limit và giới hạn concurrency. Client cần xử lý các giới hạn này để không gây quá tải hoặc tạo lỗi dây chuyền.

Nguyên tắc:

- Đặt connect timeout, read timeout và overall deadline.
- Tôn trọng HTTP 429 và Retry-After nếu có.
- Dùng exponential backoff với jitter cho lỗi tạm thời.
- Giới hạn số lần retry và tổng thời gian.
- Chỉ retry method/operation có thể retry an toàn.
- Dùng idempotency key cho thao tác tạo giao dịch nếu provider hỗ trợ.
- Không retry lỗi validation, authentication hoặc authorization như lỗi transient.
- Dùng circuit breaker và bulkhead để cô lập provider lỗi.
- Giới hạn concurrency và queue depth.
- Theo dõi quota theo client, tenant và provider.

Retry một POST không có idempotency có thể tạo giao dịch trùng nếu provider đã xử lý request nhưng response bị mất. Với thao tác quan trọng, cần dùng idempotency key, query trạng thái hoặc reconciliation thay vì gửi lại mù quáng.

## 16. Pagination, batch và response size

API list hoặc export có thể trả lượng dữ liệu lớn. Consumer cần giới hạn số trang, page size, thời gian và tổng dung lượng.

Cần:

- Dùng page size theo giới hạn provider.
- Kiểm tra cursor/next link trước khi gọi tiếp.
- Giới hạn số trang và overall deadline.
- Xác minh next URL thuộc hostname được phép.
- Tránh tải toàn bộ dữ liệu vào memory.
- Xử lý checkpoint để tiếp tục an toàn khi job bị gián đoạn.
- Deduplicate record giữa các trang hoặc batch.
- Giới hạn kích thước file và số record.
- Kiểm tra compression ratio để tránh decompression bomb.
- Không lưu export vào storage public hoặc vị trí không được bảo vệ.

Nếu provider trả next link trong response, không tự động gọi URL tùy ý. Parse và xác minh host/path, hoặc chỉ dùng cursor token với base URL được cấu hình.

## 17. API versioning và contract management

Third-party API có thể thay đổi endpoint, schema, authentication, field semantics hoặc deprecate phiên bản. Thay đổi nhỏ ở provider có thể làm client xử lý sai hoặc vô tình mở rộng dữ liệu.

Cần quản lý:

- API version và ngày sunset.
- OpenAPI/schema hoặc contract reference.
- Changelog và kênh thông báo thay đổi.
- Compatibility test trong sandbox.
- Quy tắc xử lý field mới hoặc không biết.
- Version pin trong SDK/client library.
- Rollback hoặc fallback strategy.
- Owner theo dõi thông báo provider.
- Thời hạn cập nhật trước khi version bị ngừng.

Không tự động chấp nhận mọi thay đổi schema mà không review. Field mới có thể chứa dữ liệu nhạy cảm, trạng thái mới hoặc thay đổi ý nghĩa của trường hiện tại. Contract test nên phát hiện thay đổi không tương thích trước khi deploy.

## 18. SDK và supply-chain risk

SDK giúp tích hợp nhanh nhưng cũng thêm dependency và code chạy với quyền của ứng dụng. SDK có thể chứa lỗ hổng, telemetry ngoài dự kiến, dependency bắc cầu hoặc cơ chế tự động gửi dữ liệu.

Trước khi dùng SDK:

- Xác minh nguồn phát hành và repository chính thức.
- Kiểm tra maintainer, release cadence và security advisory.
- Pin version và quản lý lockfile.
- Scan dependency trực tiếp và bắc cầu.
- Review permission, network destination và telemetry.
- Tránh tải executable hoặc plugin động ngoài pipeline kiểm soát.
- Kiểm tra cách SDK lưu token, retry và log request.
- Theo dõi thay đổi license và dependency.
- Có khả năng thay SDK bằng HTTP client hoặc adapter khi cần.

Không giả định SDK chính thức luôn an toàn. Cần đánh giá đúng package name, namespace và nguồn phân phối để tránh dependency confusion hoặc package giả mạo.

## 19. API gateway, adapter và cô lập tích hợp

Một adapter hoặc integration service riêng có thể cô lập logic third-party khỏi domain application. Adapter chịu trách nhiệm xác thực provider, ánh xạ schema, chuẩn hóa lỗi, giới hạn dữ liệu và áp dụng retry.

Thiết kế nên:

- Dùng interface nội bộ ổn định, không để domain model phụ thuộc trực tiếp provider schema.
- Lưu credential trong secret manager và chỉ adapter được đọc.
- Giới hạn network egress của adapter tới provider cần thiết.
- Đặt timeout, rate limit, circuit breaker và request size limit.
- Chuẩn hóa error code và provider request ID.
- Không truyền provider response thô tới client.
- Tách queue và worker theo provider nếu cần isolation.
- Ghi audit integration ID và business correlation ID.
- Có feature flag để tắt tích hợp khi provider gặp sự cố.
- Tránh adapter trở thành proxy tùy ý tới mọi URL.

API gateway có thể áp dụng authentication, quota và logging, nhưng không thay thế validation nghiệp vụ hoặc quyền ở service đích. Cần hiểu nơi nào thực thi từng kiểm soát để tránh khoảng trống giữa gateway và adapter.

## 20. Logging, privacy và observability

Log tích hợp giúp điều tra lỗi và theo dõi provider, nhưng request/response thường chứa dữ liệu nhạy cảm.

Nên ghi:

- Integration ID và provider.
- Endpoint path đã chuẩn hóa, không gồm secret query.
- HTTP method và status.
- Latency, retry count và timeout.
- Provider request/correlation ID.
- Principal hoặc workload identity đã được xác minh.
- Kết quả xác thực webhook và chữ ký.
- API version và schema version.
- Data classification hoặc loại nghiệp vụ.
- Error category và outcome.

Không ghi mặc định:

- Authorization header, API key, access/refresh token.
- Cookie, private key hoặc HMAC secret.
- Payment data hoặc PII đầy đủ.
- Webhook signature nếu có thể tái sử dụng.
- Full request/response body.
- URL query có token hoặc dữ liệu cá nhân.

Redact trước khi log, không chỉ che khi hiển thị dashboard. Cần xác định retention, quyền truy cập log, vùng lưu trữ và cách xử lý yêu cầu xóa dữ liệu. Metrics nên tránh label có high cardinality như user ID, token hoặc toàn bộ URL.

## 21. Availability, fallback và business continuity

Third-party API có thể chậm, gián đoạn, giới hạn quota hoặc ngừng dịch vụ. Tích hợp cần xác định hành vi khi provider không khả dụng.

Cần làm rõ:

- Chức năng nào có thể tiếp tục hoạt động khi provider lỗi?
- Có thể queue request để xử lý sau hay không?
- Dữ liệu nào cần cache và trong bao lâu?
- Fallback có làm giảm tính chính xác hoặc tăng rủi ro không?
- Khi nào cần fail closed thay vì dùng dữ liệu cũ?
- Có provider dự phòng hoặc quy trình thủ công không?
- Làm sao đối soát request đã gửi nhưng chưa nhận response?
- Ai quyết định bật/tắt tích hợp và thông báo người dùng?

Không dùng stale response cho quyết định nhạy cảm như quyền truy cập, trạng thái thanh toán hoặc xác minh danh tính nếu nghiệp vụ không cho phép. Fallback cần được review như một nhánh logic bảo mật riêng.

## 22. Kiểm thử bảo mật tích hợp

Kiểm thử nên bao phủ cả client request, provider response, webhook và vận hành credential.

Các nhóm kiểm tra:

1. **Endpoint allowlist:** client chỉ gọi hostname và path đã được phê duyệt.
2. **TLS:** xác minh certificate, hostname và redirect.
3. **Authentication:** token sai, hết hạn, sai audience hoặc credential bị thu hồi bị từ chối.
4. **Authorization:** scope và quyền provider chỉ đủ cho mục đích tích hợp.
5. **Secret handling:** credential không xuất hiện trong source, image, log hoặc artifact.
6. **SSRF:** URL/redirect/DNS không thể dẫn tới metadata hoặc mạng nội bộ ngoài phạm vi.
7. **Request minimization:** chỉ field cần thiết được gửi đi.
8. **Response validation:** status, Content-Type, schema, size và business invariant được kiểm tra.
9. **Webhook signature:** payload bị sửa hoặc signature sai bị từ chối.
10. **Replay/duplicate:** event lặp hoặc timestamp cũ không tạo side effect trùng.
11. **Retry/idempotency:** timeout sau khi provider đã xử lý không tạo giao dịch trùng.
12. **Rate limit:** 429, Retry-After và quota được xử lý đúng.
13. **Pagination:** next link ngoài host allowlist bị từ chối.
14. **Version compatibility:** thay đổi schema/API được phát hiện trước release.
15. **Failure mode:** timeout, 5xx, DNS failure và provider outage không làm sập hệ thống nội bộ.
16. **Logging:** token và payload nhạy cảm được redact.
17. **Offboarding:** credential và webhook cũ bị thu hồi khi tích hợp ngừng.

Dùng sandbox hoặc mock server với dữ liệu giả. Không thử tải dữ liệu lớn, gửi giao dịch thật hoặc gây tải lên endpoint production của nhà cung cấp nếu chưa có phạm vi và phê duyệt rõ ràng.

## 23. Vendor lifecycle và offboarding

Tích hợp cần được rà soát trong suốt vòng đời, không chỉ ở thời điểm onboarding.

Các mốc cần review:

- Thay đổi mục đích hoặc loại dữ liệu được gửi.
- Thêm scope, endpoint, webhook hoặc SDK.
- Chuyển region hoặc thay subprocessor.
- Thay đổi authentication, certificate hoặc API version.
- Provider thông báo incident hoặc security advisory.
- SLA hoặc quota thay đổi.
- Tích hợp không còn được sử dụng.
- Hợp đồng hết hạn hoặc tổ chức đổi nhà cung cấp.

Khi offboarding:

1. Dừng request và webhook theo kế hoạch.
2. Thu hồi OAuth client, API key, certificate và webhook secret.
3. Xóa hoặc vô hiệu hóa subscription, callback và allowlist.
4. Gỡ quyền egress/ingress không còn cần.
5. Xóa token cache và credential khỏi secret store, CI và runtime.
6. Xác nhận dữ liệu đã được export hoặc xóa theo thỏa thuận.
7. Xóa SDK/config nếu không còn sử dụng.
8. Giữ audit evidence và cập nhật inventory.
9. Kiểm tra không còn retry queue hoặc scheduled job gọi provider.
10. Theo dõi traffic sau khi tắt để phát hiện client còn sót.

Không chỉ xóa API key khỏi ứng dụng. Webhook, IP allowlist, OAuth grant, provider-side service account và bản sao dữ liệu có thể vẫn còn hiệu lực.

## 24. Incident response khi provider hoặc tích hợp bị compromise

Khi phát hiện provider bị compromise, credential bị lộ hoặc dữ liệu trao đổi bất thường, cần giới hạn luồng và xác định phạm vi ảnh hưởng.

Quy trình tham khảo:

1. Xác định integration ID, provider, endpoint, credential và workload liên quan.
2. Bảo toàn log request/response metadata, webhook event, audit và provider notice.
3. Tạm dừng hoặc giới hạn tích hợp nếu tiếp tục trao đổi có thể gây hại.
4. Thu hồi hoặc rotate credential, certificate và webhook secret.
5. Chặn endpoint hoặc scope bị ảnh hưởng theo policy.
6. Xác định dữ liệu đã gửi, nhận, truy cập hoặc lưu tại provider.
7. Kiểm tra webhook giả mạo, replay, response bất thường và side effect.
8. Đối soát giao dịch hoặc trạng thái nghiệp vụ với nguồn dữ liệu đáng tin cậy.
9. Khôi phục từ credential và endpoint đã xác minh.
10. Thực hiện nghĩa vụ thông báo theo hợp đồng và quy định áp dụng.
11. Cập nhật threat model, vendor review và monitoring.
12. Xác nhận traffic và quyền cũ đã được thu hồi.

Không giả định provider sẽ phát hiện và thông báo đầy đủ mọi sự cố. Tổ chức cần telemetry riêng để phát hiện thay đổi volume, destination, response pattern và quyền sử dụng credential.

## 25. Chỉ số quản lý Third-party API

Có thể theo dõi:

- **Tỷ lệ tích hợp có owner và inventory:** đo mức độ quản lý.
- **Tỷ lệ tích hợp có security review:** theo mức nhạy cảm và quyền được cấp.
- **Tỷ lệ credential riêng và ngắn hạn:** giảm secret dùng chung.
- **Số scope/API key có quyền vượt mục đích:** theo dõi least privilege.
- **Tỷ lệ outbound endpoint nằm trong allowlist:** đo kiểm soát egress.
- **Tỷ lệ webhook xác minh chữ ký và chống replay:** đo bảo vệ inbound.
- **Tỷ lệ request/response có schema validation:** giảm dữ liệu sai định dạng.
- **Số request bị timeout, 429 và 5xx:** theo dõi độ ổn định provider.
- **Tỷ lệ operation có idempotency/reconciliation:** giảm side effect trùng.
- **Tỷ lệ log đã redact:** giảm lộ credential và dữ liệu cá nhân.
- **Số tích hợp dùng API/SDK sắp sunset:** hỗ trợ lifecycle.
- **Thời gian thu hồi credential khi incident/offboarding:** đo khả năng phản ứng.

Không nên đánh giá tích hợp chỉ bằng uptime của provider hoặc số lỗi HTTP. Cần kết hợp tính đúng đắn nghiệp vụ, quyền, dữ liệu, khả năng phục hồi và mức độ kiểm soát vòng đời.

## 26. Sai lầm thường gặp

- **Tin nhà cung cấp vì có hợp đồng:** bỏ qua response, credential và thay đổi vận hành.
- **Dùng API key cá nhân:** khó quản lý và thu hồi khi nhân sự rời tổ chức.
- **Cấp scope rộng:** credential bị lộ có thể truy cập nhiều dữ liệu hơn mục đích.
- **Dùng chung credential giữa sandbox và production:** tăng phạm vi ảnh hưởng.
- **Bỏ qua TLS validation:** cho phép kết nối tới endpoint giả mạo.
- **Cho URL tùy ý:** tạo đường SSRF hoặc chuyển credential qua redirect.
- **Tin HTTP 200:** không kiểm tra schema và trạng thái nghiệp vụ.
- **Tin webhook chỉ vì IP nguồn:** bỏ qua chữ ký và replay.
- **Retry mọi request:** có thể tạo giao dịch hoặc side effect trùng.
- **Không tôn trọng rate limit:** làm provider từ chối hoặc khóa client.
- **Ghi toàn bộ payload:** lộ token và dữ liệu nhạy cảm qua log.
- **Dùng SDK không pin version:** mở rộng supply-chain risk.
- **Không kiểm soát pagination link:** gọi host ngoài dự kiến.
- **Quên offboarding:** credential và webhook cũ vẫn hoạt động.
- **Không đối soát sau sự cố:** trạng thái nội bộ có thể khác trạng thái provider.

## 27. Checklist thực hành

Khi thiết kế hoặc rà soát Third-party API, hãy kiểm tra:

- [ ] Mỗi tích hợp có provider, owner, purpose, environment và inventory không?
- [ ] Endpoint production/sandbox đã được xác minh từ nguồn chính thức chưa?
- [ ] Đã mô hình hóa outbound request, inbound webhook và luồng dữ liệu hai chiều chưa?
- [ ] Credential riêng cho từng ứng dụng/môi trường và được cấp least privilege không?
- [ ] OAuth scope, audience, issuer, expiry và refresh token được xác minh không?
- [ ] API key, client secret và private key được lưu trong secret manager và có rotation không?
- [ ] TLS certificate và hostname được xác minh ở mọi hop không?
- [ ] Egress chỉ tới hostname/port cần thiết và có kiểm soát DNS/IPv6 không?
- [ ] URL, redirect và pagination link được kiểm tra để chống SSRF không?
- [ ] Request chỉ gửi dữ liệu tối thiểu theo mục đích được phê duyệt không?
- [ ] Response được kiểm tra status, Content-Type, schema, size và business invariant không?
- [ ] Webhook xác minh chữ ký, timestamp, event ID và tenant/account context không?
- [ ] Duplicate event và retry được xử lý idempotent không?
- [ ] Timeout, backoff, Retry-After, circuit breaker và concurrency limit được cấu hình không?
- [ ] SDK/dependency có nguồn chính thức, version pin và vulnerability review không?
- [ ] Log/trace redact token, PII, payment data và payload nhạy cảm không?
- [ ] API version, changelog, sunset và contract test có owner theo dõi không?
- [ ] Có fallback và reconciliation cho provider outage hoặc response không xác định không?
- [ ] Có quy trình offboarding để thu hồi key, webhook, grant và network rule không?
- [ ] Có incident playbook để tạm dừng tích hợp, rotate credential và đánh giá dữ liệu không?

Third-party API mở rộng năng lực ứng dụng nhưng đồng thời mở rộng ranh giới tin cậy, đường truyền dữ liệu và số danh tính có quyền truy cập. Khi tích hợp được kiểm kê, endpoint được xác minh, credential và scope được giới hạn, egress/SSRF được kiểm soát, response và webhook được xác thực, retry có idempotency, dữ liệu được tối thiểu hóa và vòng đời nhà cung cấp được quản lý, tổ chức có thể giảm nguy cơ lộ dữ liệu, giả mạo sự kiện và phụ thuộc không kiểm soát vào hệ thống bên ngoài.
