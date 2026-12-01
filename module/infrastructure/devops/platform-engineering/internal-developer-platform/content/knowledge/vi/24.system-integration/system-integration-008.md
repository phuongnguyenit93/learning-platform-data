# Giới hạn quyền, bí mật và kết nối mạng của mỗi tích hợp

## 1. Vì sao mỗi tích hợp cần ranh giới bảo vệ riêng?

Internal Developer Platform (IDP) thường kết nối với nhiều hệ thống để cung cấp trải nghiệm tự phục vụ: Git provider để đọc repository và webhook, CI/CD để chạy pipeline, cloud provider để cấp tài nguyên, artifact registry để lưu image, secret manager để cấp credential, ticketing để theo dõi yêu cầu và observability platform để gửi telemetry. Mỗi tích hợp mở ra một đường trao đổi dữ liệu và một tập quyền mới.

Nếu mọi tích hợp dùng chung một tài khoản quản trị, một token có scope rộng hoặc một network path mở tới toàn bộ hệ thống nội bộ, lỗi ở một connector có thể ảnh hưởng nhiều dịch vụ. Một webhook giả mạo có thể kích hoạt workflow; một token bị lộ có thể đọc repository ngoài phạm vi; một integration worker bị khai thác có thể truy cập metadata endpoint hoặc hệ thống nội bộ; một connector ghi log request có thể làm lộ secret.

Vì vậy, mỗi tích hợp cần có ranh giới rõ về **danh tính, quyền, bí mật, dữ liệu và mạng**. IDP cần xác định tích hợp đại diện cho ai, được thực hiện hành động gì, trên tài nguyên nào, kết nối tới endpoint nào, credential được lưu và xoay vòng ra sao, dữ liệu nào được trao đổi và ai chịu trách nhiệm.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, tích hợp hệ thống là capability dùng chung nhưng không nên có quyền dùng chung vô hạn. Một Git connector, cloud provisioner hay ticketing integration cần identity, scope, network policy và lifecycle riêng theo mục đích. Điều này giới hạn phạm vi ảnh hưởng khi xảy ra lỗi hoặc credential bị xâm phạm.

## 2. Lập inventory và mô hình trust boundary cho tích hợp

Trước khi cấu hình quyền, cần biết IDP đang kết nối với hệ thống nào và vì sao. Một integration record nên mô tả:

- Tên, loại và owner của integration.
- Hệ thống đích, tenant/account/project và environment.
- Luồng dữ liệu vào/ra và loại dữ liệu được trao đổi.
- Danh tính dùng để kết nối: human delegated identity, service principal, workload identity hoặc certificate.
- Các hành động và resource scope được phép.
- Credential reference, issuer, audience và thời hạn nếu có.
- Endpoint, protocol, port, DNS name và network path.
- Cơ chế xác thực callback/webhook nếu có.
- Data classification, retention và yêu cầu audit.
- Ngày review, trạng thái, owner và quy trình decommission.

### 2.1. Xác định trust boundary

Trust boundary là ranh giới nơi dữ liệu hoặc quyền đi từ một miền kiểm soát sang miền khác. Ví dụ, IDP nhận webhook từ Git provider, gửi API request tới cloud control plane hoặc chuyển log sang observability platform. Mỗi lần vượt ranh giới cần xác thực, phân quyền, kiểm tra dữ liệu và giới hạn network.

Không nên xem một hệ thống là đáng tin chỉ vì nó nằm trong mạng nội bộ. Một workload nội bộ vẫn có thể bị xâm phạm; một connector có thể nhận dữ liệu do user kiểm soát; một service account có thể bị cấu hình quyền quá rộng. Trust phải dựa trên identity, policy và mục đích cụ thể.

### 2.2. Phân loại tích hợp theo hướng kết nối

| Kiểu tích hợp | Ví dụ | Rủi ro cần kiểm soát |
|---|---|---|
| IDP gọi API bên ngoài | Cloud API, Git API, ticketing API | Credential theft, egress tới endpoint giả, scope quá rộng |
| Hệ thống bên ngoài gọi IDP | Webhook, callback, event push | Giả mạo request, replay, payload độc hại và abuse |
| Hai bên gọi lẫn nhau | Service-to-service automation | Identity mapping, mTLS, authorization và vòng đời certificate |
| Đồng bộ dữ liệu định kỳ | Import repository, catalog, user/group | Data over-collection, stale permission và dữ liệu sai nguồn |
| Agent/runner kết nối ngược | Self-hosted runner, cluster agent | Agent compromise, quyền truy cập mạng và credential tại runtime |

Mỗi kiểu có điểm kiểm soát khác nhau. Một webhook inbound cần xác minh chữ ký và chống replay; một API client outbound cần kiểm tra endpoint, TLS, audience và quyền của token.

## 3. Thiết kế danh tính riêng cho từng integration

Không dùng một credential hoặc service account duy nhất cho mọi connector. Tạo identity riêng theo integration, environment và tenant khi mức độ rủi ro yêu cầu.

Ví dụ:

- Git catalog sync chỉ cần đọc metadata repository được chọn.
- CI trigger integration chỉ cần kích hoạt workflow trong project được phép.
- Cloud provisioner chỉ cần tạo loại resource được IDP hỗ trợ trong project/account cụ thể.
- Artifact publisher cần quyền ghi vào repository image được chỉ định, không cần quyền xóa toàn registry.
- Observability exporter chỉ cần gửi telemetry vào tenant/service tương ứng.

Identity nên có owner và mục đích rõ. Nếu integration được cấu hình theo team, cần xác định nó đại diện cho tổ chức, team hay từng người dùng. Delegated user token có thể phù hợp với thao tác cần quyền của người dùng; service identity phù hợp với tác vụ tự động có owner và scope độc lập.

### 3.1. Human delegation và service identity

Với delegated access, người dùng cấp quyền cho IDP thực hiện một số thao tác thay mặt họ. Quyền có thể bị ảnh hưởng khi người dùng rời tổ chức, thu hồi consent hoặc đổi role. IDP cần thể hiện rõ thao tác nào chạy dưới danh tính người dùng và thao tác nào chạy dưới service identity.

Với service identity, connector chạy dưới danh tính của hệ thống. Cần tránh biến service principal thành tài khoản quản trị chung. Mỗi integration nên có scope nhỏ và có thể thu hồi độc lập.

### 3.2. Tách identity theo environment

Development, staging và production nên dùng identity hoặc trust binding riêng. Connector thử nghiệm không nên giữ credential có thể thay đổi production. Nếu một integration phải hoạt động ở nhiều môi trường, policy cần kiểm tra environment ở phía server và resource server, không chỉ dựa vào tên hiển thị trong portal.

## 4. Least privilege cho API scope và resource permission

Least privilege nghĩa là chỉ cấp quyền cần thiết để hoàn thành nhiệm vụ. Khi cấu hình integration, cần chuyển yêu cầu nghiệp vụ thành danh sách hành động cụ thể và resource cụ thể.

Ví dụ, một Git integration có thể cần đọc repository metadata, đọc file cấu hình và nhận webhook cho repository được chọn. Nó không nhất thiết cần quyền xóa repository, quản lý organization member hoặc thay đổi branch protection.

Một cloud provisioner có thể cần tạo database, network binding và secret reference trong project được phép. Nó không nên có quyền quản trị toàn bộ organization nếu workflow chỉ tạo một số loại resource.

| Tích hợp | Quyền tối thiểu có thể cần | Quyền nên tránh nếu không có nhu cầu |
|---|---|---|
| Git catalog sync | Read metadata/content trong repository được chọn | Delete repository, manage organization, bypass branch protection |
| CI trigger | Trigger workflow hoặc đọc trạng thái run trong project được phép | Sửa mọi workflow, đọc toàn bộ secret, quản trị runner |
| Artifact publisher | Push vào repository/package namespace xác định | Xóa toàn registry hoặc thay đổi quyền registry |
| Cloud provisioner | Tạo/cập nhật loại resource được hỗ trợ trong project cụ thể | Organization admin hoặc quyền wildcard trên mọi resource |
| Secret manager connector | Đọc/ghi secret path được cấp và metadata cần thiết | List/read mọi secret trong toàn bộ tenant |
| Observability exporter | Ingest telemetry vào tenant hoặc endpoint xác định | Query/export dữ liệu của mọi team |
| Ticketing integration | Tạo và cập nhật issue trong project được cấu hình | Quản trị user, xóa project hoặc đọc mọi ticket nhạy cảm |

Scope cần được review định kỳ. Nếu một integration không còn dùng một quyền, thu hồi quyền đó thay vì giữ lại vì “có thể cần sau này”.

## 5. OAuth scopes, audience và authorization ở resource server

OAuth scope mô tả quyền mà client yêu cầu hoặc được cấp, nhưng ý nghĩa cụ thể phụ thuộc authorization server và API. Scope rộng như `admin`, `full_access` hoặc quyền toàn tổ chức cần được xem xét kỹ.

Khi dùng access token:

- Chọn scope theo hành động thực tế.
- Giới hạn resource hoặc tenant nếu provider hỗ trợ.
- Kiểm tra audience để token chỉ được dùng với API dự định.
- Dùng thời hạn ngắn và refresh mechanism phù hợp.
- Không coi token hợp lệ là bằng chứng mọi hành động đều được phép.
- Resource server phải kiểm tra quyền trên từng resource và action.

Một token có scope `repository:read` vẫn không nên đọc mọi repository nếu user chỉ kết nối một project. Có thể cần kết hợp scope với installation, tenant, repository allowlist hoặc policy phía IDP.

Với API nội bộ, authorization nên xét subject, action, resource và context: integration identity nào, gọi endpoint nào, resource thuộc team nào, môi trường nào và approval có hiệu lực hay không.

## 6. Quản lý secrets và credential của integration

Credential của integration có thể là OAuth client secret, refresh token, API key, password, private key, certificate hoặc cloud temporary credential. Những dữ liệu này cần được xem là secret và có vòng đời rõ.

### 6.1. Lưu trữ và phân phối

- Lưu credential trong secret manager hoặc vault được tổ chức phê duyệt.
- Chỉ lưu reference và metadata trong cấu hình ứng dụng; không lưu giá trị secret trong Git, YAML template, ticket hoặc log.
- Cấp secret lúc runtime qua identity đã xác thực.
- Giới hạn quyền đọc secret theo integration identity và environment.
- Không đưa secret vào container image hoặc build artifact.
- Hạn chế hiển thị secret trong portal; nếu cần nhập, chỉ gửi qua kênh bảo vệ và không trả lại giá trị sau khi lưu.
- Tách credential cho từng integration để có thể revoke mà không ảnh hưởng connector khác.

### 6.2. Ưu tiên credential ngắn hạn

Nếu provider hỗ trợ workload identity federation, OAuth token exchange, signed assertion hoặc certificate ngắn hạn, ưu tiên cách đó thay cho API key dài hạn. IDP có thể dùng identity của workload để lấy token đúng audience và scope.

Không phải hệ thống nào cũng hỗ trợ short-lived credentials. Với hệ thống cũ, dùng secret manager cùng rotation, scope nhỏ và audit truy cập là biện pháp chuyển tiếp. Cần ghi rõ credential nào còn tĩnh và có kế hoạch giảm phụ thuộc khi khả thi.

### 6.3. Rotation và revocation

Credential cần có owner, thời hạn hoặc lịch rotation, nơi sử dụng và quy trình thu hồi. Rotation nên hỗ trợ giai đoạn overlap có giới hạn nếu provider cần thời gian chuyển đổi. Sau khi consumer đã dùng credential mới, credential cũ phải được revoke và xác minh không còn request sử dụng.

Khi có dấu hiệu lộ secret:

1. Xác định integration, tenant và resource scope bị ảnh hưởng.
2. Tạm dừng connector hoặc disable credential nếu cần.
3. Revoke token/key/certificate cũ và tạo credential mới qua quy trình tin cậy.
4. Kiểm tra audit log để xác định hành động đã thực hiện.
5. Kiểm tra log, workflow, repository và cấu hình có thể đã chứa secret.
6. Làm sạch bản sao và cập nhật consumer.
7. Khôi phục integration sau khi xác minh quyền và network policy.

Với token tự chứa, revocation có thể không có hiệu lực tức thời ở mọi resource server. TTL ngắn, audience chặt và khả năng disable identity tại gateway/resource server giúp giảm thời gian rủi ro.

## 7. Bảo vệ webhook và callback inbound

Webhook cho phép hệ thống bên ngoài gửi sự kiện tới IDP, ví dụ repository được tạo, pull request được cập nhật hoặc pipeline hoàn tất. Endpoint inbound cần xác minh request trước khi tạo side effect.

Các kiểm soát quan trọng:

- Xác minh chữ ký HMAC hoặc chữ ký bất đối xứng theo giao thức của provider.
- So sánh chữ ký theo cách an toàn và dùng secret riêng cho endpoint/tenant khi hỗ trợ.
- Kiểm tra timestamp và nonce/event ID để chống replay.
- Giới hạn kích thước payload, content type và thời gian xử lý.
- Xác minh event type, repository/tenant ID và resource owner.
- Áp dụng rate limit và protection trước request flood.
- Xử lý idempotently để retry không tạo tác dụng phụ trùng.
- Đưa xử lý nặng vào queue sau khi request được xác thực.
- Không thực thi lệnh hoặc biểu thức từ payload mà chưa validate.

IP allowlist có thể là lớp bổ sung nếu provider công bố dải IP ổn định, nhưng không thay thế chữ ký và xác minh event. Một request từ IP được phép vẫn có thể giả mạo payload nếu endpoint không kiểm tra tính xác thực.

### 7.1. Chống replay và xử lý event trùng

Webhook provider có thể retry khi không nhận được response. IDP cần lưu event ID hoặc idempotency key trong thời hạn phù hợp và phát hiện event đã xử lý. Timestamp giúp giới hạn request cũ, nhưng cần tính clock skew và retry window được provider hỗ trợ.

Không nên đánh dấu event đã xử lý trước khi trạng thái công việc được lưu bền vững. Nếu worker chết giữa chừng, queue và idempotency record cần cho phép retry an toàn.

### 7.2. Tách xác thực webhook khỏi quyền thực hiện hành động

Chữ ký hợp lệ chỉ chứng minh request đến từ nguồn có khóa tương ứng và payload không bị sửa theo cơ chế ký. Nó không tự cấp quyền thực hiện mọi thao tác. IDP vẫn phải kiểm tra repository, tenant, event type, policy và trạng thái workflow trước khi kích hoạt deployment hoặc thay đổi resource.

## 8. Bảo vệ kết nối outbound và egress

Connector thường cần gọi API bên ngoài hoặc hệ thống nội bộ. Nếu integration worker có thể kết nối tới mọi địa chỉ, lỗi SSRF hoặc compromise có thể trở thành đường truy cập vào metadata service, control plane hoặc mạng riêng.

Một chính sách egress nên xác định:

- Hostname/FQDN hoặc service identity được phép.
- Port và protocol cần thiết.
- DNS resolution và cách xử lý địa chỉ IP.
- Proxy hoặc egress gateway được sử dụng.
- TLS validation và certificate trust.
- Timeout, retry, connection limit và rate limit.
- Environment và tenant được phép kết nối.
- Cách cập nhật allowlist khi provider thay đổi endpoint.

Không nên cho phép connector tùy ý nhập URL rồi để worker truy cập trực tiếp. Nếu người dùng cấu hình endpoint, backend cần validate scheme, hostname, port, resolved IP và redirect chain theo policy.

### 8.1. Phòng chống SSRF

Server-Side Request Forgery (SSRF) xảy ra khi attacker điều khiển URL hoặc địa chỉ mà server truy cập, khiến server gọi tới tài nguyên không được dự định. Integration có chức năng fetch repository metadata, callback URL, package source hoặc custom endpoint cần đặc biệt cẩn thận.

Biện pháp giảm thiểu:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Chặn loopback, link-local, private address hoặc metadata endpoint nếu không có nhu cầu được phê duyệt.
- Kiểm tra cả IPv4 và IPv6 sau DNS resolution.
- Xử lý DNS rebinding và thay đổi kết quả DNS giữa validation và connect.
- Không theo redirect tới host không được phép; kiểm tra lại từng redirect.
- Dùng egress proxy/gateway để enforce policy tại điểm kết nối.
- Không chuyển credential của host ban đầu sang redirect host.
- Giới hạn response size, timeout và content type.

Chỉ kiểm tra chuỗi URL ban đầu là chưa đủ; hostname có thể resolve tới IP nội bộ hoặc thay đổi sau khi được xác thực. Policy cần được áp dụng gần thời điểm kết nối và trong network layer.

## 9. TLS, mTLS và quản lý certificate

Kết nối tới API hoặc service cần mã hóa và xác minh danh tính peer. TLS bảo vệ dữ liệu trên đường truyền và xác minh server theo certificate chain cùng hostname. Với service-to-service, mTLS có thể xác thực cả client và server.

Các yêu cầu:

- Bật TLS với protocol và cipher suite được hỗ trợ.
- Xác minh certificate chain và hostname; không tắt verification để khắc phục lỗi tạm thời.
- Quản lý trust bundle và cập nhật khi CA thay đổi.
- Dùng certificate riêng cho từng integration hoặc workload khi phù hợp.
- Tự động renew trước expiry và theo dõi certificate sắp hết hạn.
- Thu hồi hoặc thay certificate khi private key bị lộ.
- Giới hạn quyền đọc private key và không ghi key vào log hoặc image.
- Có kế hoạch overlap khi rotate CA hoặc certificate để tránh downtime.

mTLS xác thực peer ở tầng kết nối, nhưng không thay thế authorization ở API. Sau khi TLS handshake thành công, service vẫn cần xác định client được phép gọi endpoint nào và truy cập resource nào.

## 10. Phân vùng mạng và triển khai integration worker

Không phải mọi connector đều cần chạy trong cùng network zone. Một integration worker xử lý webhook công khai có yêu cầu khác với cloud provisioner truy cập control plane nội bộ.

Có thể phân vùng theo chức năng:

- **Ingress zone:** nhận webhook/callback qua gateway có WAF, rate limit và xác minh chữ ký.
- **Integration execution zone:** chạy connector với egress allowlist, không có quyền truy cập mạng quản trị rộng.
- **Privileged provisioning zone:** xử lý các thao tác cloud/control plane với identity riêng, network path giới hạn và audit chặt.
- **Data/secret zone:** cung cấp secret manager hoặc token broker qua endpoint được kiểm soát.
- **Management zone:** quản lý control plane, policy và vận hành; không cho workload thông thường truy cập trực tiếp.

Tách zone giúp giới hạn đường đi khi một connector bị compromise. Tuy nhiên, phân vùng cần dựa trên luồng thực tế và khả năng vận hành; quá nhiều network segment mà không có owner sẽ làm tăng độ phức tạp và dễ tạo rule tạm thời không được dọn.

### 10.1. Network policy theo integration

Mỗi integration nên có egress policy riêng. Ví dụ Git connector chỉ cần tới Git API và identity provider; cloud provisioner chỉ cần tới STS/token broker và cloud API; telemetry exporter chỉ cần tới ingest endpoint.

Không dùng một allowlist chung chứa mọi domain của tổ chức cho tất cả connector. Nếu một connector cần endpoint mới, owner phải khai báo mục đích, protocol, data flow và thời hạn; policy được review rồi cập nhật qua change có audit.

## 11. Tách dữ liệu và tenant giữa các tích hợp

Một integration platform có thể phục vụ nhiều organization hoặc team. Credential và dữ liệu trả về từ provider phải được gắn với tenant đúng để tránh lộ dữ liệu chéo tenant.

Các nguyên tắc:

- Mỗi installation hoặc tenant có credential và configuration scope riêng khi provider hỗ trợ.
- Lưu mapping giữa provider tenant ID và IDP organization/project bằng nguồn có thẩm quyền.
- Mọi truy vấn và cache phải có tenant key; không cache dữ liệu chỉ theo repository name hoặc username nếu tên có thể trùng.
- Kiểm tra quyền trên từng resource trước khi trả dữ liệu cho người dùng.
- Không để một webhook tenant này kích hoạt workflow cho tenant khác.
- Phân vùng log, trace, event và audit theo access policy.
- Xóa hoặc retention dữ liệu khi integration bị disconnect theo policy.

Nếu provider chỉ cấp một credential tổ chức có thể nhìn thấy nhiều tenant, IDP cần tự enforce tenant boundary ở mọi API và storage access. Không nên dựa vào UI filter để ngăn truy cập chéo tenant.

## 12. Giới hạn dữ liệu trao đổi và bảo vệ log

Một integration chỉ nên thu thập dữ liệu cần thiết cho capability. Ví dụ service catalog sync có thể cần repository name, description, owner mapping và file metadata; nó không nhất thiết cần tải toàn bộ issue, commit diff hoặc secret scan result nếu chức năng không sử dụng.

Trước khi bật integration, cần xác định:

- Trường dữ liệu nào được đọc, ghi hoặc chuyển tiếp.
- Mục đích sử dụng và hệ thống nhận dữ liệu.
- Data classification, retention và vùng lưu trữ.
- Dữ liệu nào cần masking hoặc redaction.
- Ai được xem kết quả đồng bộ.
- Cách xử lý dữ liệu khi integration bị ngắt kết nối.

Không ghi access token, refresh token, API key, private key, password hoặc authorization header vào application log. Nếu cần chẩn đoán, log metadata như integration ID, tenant ID, endpoint class, status code và correlation ID; tránh ghi raw payload nếu chứa dữ liệu nhạy cảm.

## 13. Rate limit, timeout và retry để tránh gây hại cho hệ thống đích

Một integration có quyền hợp lệ vẫn có thể gây sự cố nếu gửi quá nhiều request hoặc retry không kiểm soát. Connector cần tôn trọng rate limit của provider và bảo vệ cả hệ thống đích lẫn IDP.

- Đặt timeout kết nối và timeout toàn request.
- Dùng exponential backoff với jitter cho lỗi tạm thời.
- Tôn trọng `Retry-After` nếu provider hỗ trợ.
- Giới hạn concurrency, queue depth và số request theo tenant.
- Không retry vô hạn với lỗi authorization hoặc validation.
- Dùng idempotency key cho thao tác tạo/cập nhật có side effect nếu API hỗ trợ.
- Có circuit breaker hoặc cơ chế tạm dừng khi provider liên tục lỗi.
- Phân biệt rate limit theo integration/tenant để một nhóm không làm cạn quota chung.

Retry phải xét loại thao tác. GET thường có thể retry an toàn hơn một POST tạo resource hoặc trigger deployment. Với thao tác có side effect, cần idempotency hoặc truy vấn trạng thái trước khi gửi lại.

## 14. Audit và quan sát hoạt động của integration

Mỗi integration cần audit được cả cấu hình và hoạt động runtime. Khi xảy ra sự cố, đội vận hành phải biết connector nào đã kết nối, dùng identity nào, gọi endpoint nào, tác động lên resource nào và dữ liệu nào đã trao đổi ở mức được phép lưu.

Audit record nên bao gồm:

- Integration ID, version và owner.
- Tenant, project và environment.
- Subject/workload identity và credential reference, không phải raw secret.
- Action, endpoint class, resource ID và decision.
- Thời điểm, correlation ID và operation ID.
- Kết quả, status code và reason code.
- Policy version, approval hoặc exception reference.
- Thay đổi scope, endpoint, certificate và network rule.

Các chỉ số vận hành hữu ích:

| Nhóm | Chỉ số |
|---|---|
| Availability | Connector success rate, provider availability, queue lag |
| Latency | API latency, webhook processing time, token exchange time |
| Security | Auth failure, signature failure, denied scope, suspicious egress |
| Credential | Credential age, rotation status, expiry warning, revoke completion |
| Network | Egress deny, TLS failure, DNS failure, connection timeout |
| Abuse | Rate limit hit, payload rejection, replay detection, duplicate event |
| Data | Sync volume, tenant mismatch, redaction count, retention cleanup |

Alert cần có owner và runbook. Một đợt token expiry hàng loạt cần thông báo tới integration owner; một webhook signature failure tăng bất thường có thể cần điều tra giả mạo hoặc cấu hình secret sai.

## 15. Vòng đời kết nối và quy trình thu hồi

Integration không nên tồn tại vô thời hạn chỉ vì credential đã được tạo. IDP cần quản lý từ lúc đăng ký tới khi disconnect.

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> validated
    validated --> connected
    connected --> active
    active --> rotating: credential or certificate renewal
    rotating --> active
    active --> suspended: policy violation or incident
    suspended --> active: reviewed and restored
    active --> disconnecting
    suspended --> disconnecting
    disconnecting --> revoked
    revoked --> archived
    archived --> [*]
```

Các bước chính:

1. **Request:** owner chọn provider, tenant và capability cần tích hợp.
2. **Validate:** IDP xác minh owner, scope, data flow, network và policy.
3. **Connect:** cấp identity/credential hoặc thiết lập trust federation.
4. **Operate:** connector thực hiện tác vụ trong giới hạn đã phê duyệt.
5. **Review:** kiểm tra scope, owner, endpoint, usage và credential age định kỳ.
6. **Rotate:** thay token, key hoặc certificate theo lịch hoặc khi có rủi ro.
7. **Suspend:** tạm dừng khi có incident, policy violation hoặc owner không xác định.
8. **Disconnect:** ngừng job/webhook, thu hồi credential, certificate và network binding.
9. **Archive:** lưu audit/metadata theo retention và xóa dữ liệu không còn cần.

Khi disconnect, cần xác minh provider đã revoke grant hoặc installation permission nếu có. Xóa credential khỏi secret manager mà không thu hồi quyền ở provider có thể để lại một integration còn hiệu lực ngoài dự kiến.

## 16. Xử lý sự cố và break-glass cho integration

Khi integration bị compromise hoặc gây ảnh hưởng, cần có khả năng cô lập nhanh mà không phải tắt toàn bộ IDP.

Quy trình phản ứng có thể gồm:

- Disable integration hoặc tenant binding bị ảnh hưởng.
- Chặn egress tới endpoint nghi vấn.
- Revoke token/key/certificate và thu hồi provider grant.
- Tạm dừng webhook hoặc queue consumer.
- Xác định resource đã bị đọc, tạo, sửa hoặc xóa.
- Kiểm tra dữ liệu đã gửi ra ngoài và log có chứa secret hay không.
- Rotate credential liên quan và kiểm tra các connector dùng chung trust.
- Khôi phục từng capability sau khi xác minh policy và network.

Break-glass chỉ dành cho sự cố khẩn cấp có owner, lý do, scope, thời hạn và audit. Không dùng một credential quản trị vĩnh viễn làm phương án dự phòng cho mọi connector. Nếu cần quyền khẩn cấp, cấp qua workflow riêng và thu hồi ngay sau khi xử lý.

## 17. Ví dụ xuyên suốt: Git integration kích hoạt deployment qua cloud

Nhóm Commerce kết nối repository `order-status-api` với IDP. Khi pull request được merge, Git provider gửi webhook tới IDP; IDP xác thực event, yêu cầu CI build artifact và sau khi approval hợp lệ, pipeline deploy lên cloud.

**Git integration:** IDP dùng identity riêng chỉ đọc metadata/content cần thiết và nhận webhook từ repository được chọn. Webhook được xác minh chữ ký, timestamp và event ID. Payload được validate để xác định đúng repository và branch.

**CI integration:** IDP trigger workflow bằng credential có scope giới hạn vào project. Build job dùng pipeline identity riêng để đọc source và publish artifact; không nhận cloud production credential.

**Artifact registry:** publisher identity chỉ được push vào namespace của service. Artifact được ký và gắn digest, SBOM cùng provenance.

**Cloud deployment:** deploy job lấy temporary credential qua federation sau khi approval và policy check đạt. Role chỉ cho phép cập nhật workload của service trong production project; không có quyền quản trị toàn cloud account.

**Network:** webhook ingress đi qua gateway; integration worker chỉ egress tới Git API, CI API và token broker. Deploy runner có network path riêng tới cloud API. Không có connector nào được phép truy cập metadata endpoint hoặc mạng quản trị không liên quan.

**Audit:** operation liên kết webhook event, commit SHA, artifact digest, approval, cloud identity và deployment result. Nếu Git token bị lộ, có thể thu hồi riêng Git integration mà không phải rotate credential của cloud provisioner.

| Thành phần | Identity và quyền | Network boundary |
|---|---|---|
| Git webhook receiver | Xác minh chữ ký; chỉ chấp nhận repository/event đã đăng ký | Ingress gateway, rate limit và payload limits |
| Git catalog/trigger connector | Read metadata và trigger workflow trong project | Egress tới Git API qua HTTPS |
| CI build job | Đọc source, publish artifact | Runner zone, không có quyền cloud production |
| Artifact publisher | Push vào namespace service cụ thể | Registry endpoint được allowlist |
| Production deploy job | Temporary role sau approval, scope service/environment | Egress tới token broker và cloud API cần thiết |
| Audit pipeline | Ghi operation và decision metadata | Endpoint audit/telemetry riêng, không chứa raw secret |

Ví dụ này cho thấy mỗi mắt xích có identity và quyền riêng. Nếu một connector bị xâm phạm, blast radius được giới hạn theo scope và network path của nó.

## 18. Mẫu cấu hình integration có kiểm soát

Một cấu hình khai báo có thể giúp IDP review tích hợp trước khi cấp credential hoặc network path.

```yaml
apiVersion: platform.example/v1
kind: SystemIntegration
metadata:
  name: commerce-git-catalog
  owner: team-commerce
spec:
  provider: git-provider
  tenant: commerce-org
  environment: production
  identity:
    mode: workload-federation
    subject: platform://commerce/production/git-catalog
    audience: git-api-broker
  permissions:
    - repository.metadata.read
    - repository.content.read
    - webhook.events.receive
  network:
    egress:
      - host: api.git.example
        port: 443
        protocol: https
      - host: identity.example
        port: 443
        protocol: https
  data:
    classification: internal
    retentionDays: 30
  security:
    verifyTls: true
    verifyWebhookSignature: true
    replayProtection: true
    auditEnabled: true
  lifecycle:
    ownerReviewDays: 90
```

Đây là schema minh họa, không phải định dạng chuẩn. Trong triển khai thực tế, secret reference, policy version, endpoint identity, tenant mapping và approval phải được xác minh từ nguồn tin cậy. Cấu hình không được chứa giá trị secret thật.

## 19. Những sai lầm thường gặp

- **Dùng một service account cho mọi connector:** một credential bị lộ có thể ảnh hưởng toàn nền tảng. Hãy tách identity theo integration, tenant và environment.
- **Cấp scope rộng để tránh lỗi permission:** tăng blast radius. Hãy bắt đầu từ hành động tối thiểu và mở rộng qua review.
- **Lưu token trong YAML hoặc repository:** credential có thể bị sao chép và tồn tại lâu. Hãy dùng secret manager hoặc federation.
- **Chỉ kiểm tra IP của webhook:** request giả mạo vẫn có thể lọt qua. Hãy xác minh chữ ký, timestamp và event ID.
- **Tin chữ ký webhook là đủ để deploy:** chữ ký không thay thế authorization và policy check. Hãy xác minh repository, branch, environment và approval.
- **Cho phép connector gọi URL tùy ý:** mở đường SSRF. Hãy kiểm tra hostname/IP/redirect và enforce egress qua gateway.
- **Tắt TLS verification khi gặp lỗi certificate:** làm mất xác thực server. Hãy sửa trust bundle và quy trình certificate rotation.
- **Dùng một egress allowlist chung:** connector có thể truy cập endpoint không cần thiết. Hãy giới hạn theo từng integration.
- **Không phân tách dữ liệu tenant:** cache hoặc webhook có thể lộ dữ liệu chéo tenant. Hãy gắn tenant context và kiểm tra quyền ở backend.
- **Retry vô hạn:** gây quá tải provider và tạo side effect trùng. Hãy dùng backoff, jitter, idempotency và circuit breaker.
- **Ngắt integration nhưng không revoke ở provider:** grant vẫn có thể tồn tại. Hãy xác minh thu hồi ở cả hai phía.
- **Không có owner và review date:** scope và endpoint cũ tồn tại lâu. Hãy quản lý lifecycle và review định kỳ.

## 20. Kết luận

Mỗi integration của IDP cần có identity, quyền, secret, data flow và network boundary riêng. Least privilege phải được áp dụng tới từng action và resource; credential cần được lưu trong secret manager hoặc cấp ngắn hạn qua federation; webhook inbound phải xác minh chữ ký, chống replay và kiểm tra authorization; outbound connection phải giới hạn endpoint, xác minh TLS và phòng chống SSRF.

IDP nên quản lý các kiểm soát này qua integration inventory, policy-as-code, secret lifecycle, egress gateway, audit và quy trình disconnect. Khi một connector chỉ có quyền và đường mạng cần thiết, credential có thể thu hồi độc lập và mọi hoạt động đều truy vết được, nền tảng có thể tích hợp nhiều hệ thống mà không mở rộng ranh giới tin cậy vượt quá nhu cầu.
