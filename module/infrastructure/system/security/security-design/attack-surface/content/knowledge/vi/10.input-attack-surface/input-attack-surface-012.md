# Configuration input

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện cấu hình như một loại đầu vào ảnh hưởng trực tiếp đến hành vi và quyền của ứng dụng, lập bản đồ nguồn cấu hình và thứ tự ưu tiên, phân biệt dữ liệu cấu hình thông thường với secret, đồng thời đánh giá rủi ro khi cấu hình được nạp, phân tích, ghép chuỗi hoặc cập nhật lúc chạy. Bạn cũng sẽ biết cách xác thực cấu hình theo schema, áp dụng mặc định an toàn, bảo vệ tính toàn vẹn và nguồn gốc, quản lý thay đổi, phát hiện drift và kiểm thử trong phạm vi được phê duyệt.

## 1. Configuration input là gì?

**Configuration input** là giá trị hoặc tập giá trị được cung cấp cho ứng dụng để quyết định cách ứng dụng khởi tạo, vận hành, kết nối dịch vụ, xử lý dữ liệu và áp dụng chính sách. Cấu hình có thể được đọc khi build, khi khởi động hoặc được cập nhật trong lúc ứng dụng đang chạy.

Ví dụ cấu hình thường gặp:

- Biến môi trường như `APP_ENV`, `LOG_LEVEL`, `DATABASE_URL` hoặc `FEATURE_X_ENABLED`.
- Tệp cấu hình YAML, JSON, TOML, INI hoặc định dạng riêng của ứng dụng.
- Tham số dòng lệnh và tham số khởi động container.
- Giá trị trong ConfigMap, secret store, parameter store hoặc hệ thống quản lý cấu hình tập trung.
- Cấu hình được tải từ API hoặc remote configuration service.
- Cấu hình hạ tầng dưới dạng mã (IaC), manifest Kubernetes, Helm values và pipeline variables.
- Cấu hình tenant, chính sách sản phẩm, feature flag và thiết lập do quản trị viên thay đổi.
- Metadata từ cloud, orchestrator, service discovery hoặc hệ thống triển khai.

Cấu hình không chỉ là dữ liệu vận hành vô hại. Một giá trị có thể quyết định ứng dụng lắng nghe trên địa chỉ nào, gọi đến máy chủ nào, tin CA nào, bật chức năng quản trị nào, dùng role nào, ghi log dữ liệu gì hoặc cho phép kết nối đến tài nguyên nào. Nếu nguồn cấu hình bị kiểm soát, cấu hình bị sửa hoặc ứng dụng diễn giải giá trị không an toàn, kẻ tấn công có thể thay đổi hành vi hệ thống mà không cần sửa mã nguồn.

Do đó, configuration input cần được xem như một phần của bề mặt tấn công và được quản lý với cùng sự nghiêm túc như dữ liệu từ request, API hoặc tệp người dùng tải lên.

## 2. Các loại cấu hình và mức độ nhạy cảm

Không phải mọi cấu hình đều có cùng tính chất. Hãy phân loại theo chức năng, nguồn gốc, khả năng thay đổi và tác động khi bị sửa.

| Loại cấu hình | Ví dụ | Tác động nếu sai hoặc bị sửa |
|---|---|---|
| Runtime behavior | Log level, timeout, worker count | Lộ thông tin, cạn tài nguyên hoặc gián đoạn dịch vụ |
| Network endpoint | Hostname, port, proxy, callback URL | Kết nối sai đích, SSRF hoặc rò rỉ dữ liệu |
| Security policy | CORS, CSP, TLS, authentication mode | Mở rộng quyền hoặc làm suy yếu bảo vệ |
| Authorization mapping | Role, group, tenant policy | Cấp quyền sai hoặc truy cập chéo tenant |
| Feature flag | Bật/tắt tính năng, beta endpoint | Lộ chức năng chưa sẵn sàng hoặc bỏ qua kiểm soát |
| Data handling | Retention, export, cache, masking | Lưu quá lâu, lộ dữ liệu hoặc xóa nhầm |
| Secret reference/value | API key, password, private key, token | Chiếm quyền dịch vụ hoặc truy cập dữ liệu |
| Build/deployment | Image tag, artifact source, deployment target | Triển khai mã hoặc cấu hình không đáng tin cậy |
| Tenant/user setting | Webhook URL, branding, workflow rule | Lạm dụng tích hợp hoặc ảnh hưởng tenant khác |
| Cloud/IaC | IAM role, bucket policy, security group | Mở rộng quyền hoặc phơi lộ tài nguyên |

Một số cấu hình có thể được người dùng hoặc quản trị viên thay đổi qua giao diện. Khi đó, giá trị vẫn là input và cần xác thực ở server. Không nên tin cấu hình chỉ vì nó được nhập từ trang quản trị; tài khoản quản trị có thể bị chiếm hoặc có quyền hạn chế hơn quyền hệ thống.

### 2.1. Cấu hình thông thường và secret

Cấu hình thông thường có thể được hiển thị hoặc lưu trong repository nếu chính sách cho phép, ví dụ log level hoặc tên dịch vụ. Secret là giá trị cho phép xác thực, ký, giải mã hoặc truy cập tài nguyên, chẳng hạn password, API key, access token, refresh token, private key và connection string có credential.

Không nên nhúng secret trực tiếp vào tệp cấu hình, image, source code, ticket hoặc log. Tệp cấu hình nên tham chiếu đến secret manager hoặc cơ chế cấp credential phù hợp. Nếu secret được truyền qua biến môi trường, cần hiểu rằng biến môi trường có thể bị lộ qua dump tiến trình, debug endpoint, crash report, child process hoặc công cụ vận hành.

### 2.2. Cấu hình tĩnh và cấu hình động

Cấu hình tĩnh thường được đóng gói hoặc nạp khi khởi động. Cấu hình động có thể được thay đổi mà không cần triển khai lại, ví dụ feature flag, tenant policy hoặc remote configuration. Cấu hình động giúp phản ứng nhanh nhưng làm tăng nhu cầu xác thực nguồn, phân quyền thay đổi, kiểm soát phiên bản và audit.

Với cấu hình động, cần biết giá trị nào có hiệu lực, khi nào được cập nhật, các node có đồng bộ không và hành vi ra sao nếu dịch vụ cấu hình không khả dụng. Một thay đổi chỉ xuất hiện ở một số instance có thể tạo ra chính sách không nhất quán.

## 3. Nguồn cấu hình và ranh giới tin cậy

Ứng dụng thường hợp nhất cấu hình từ nhiều nguồn. Mỗi nguồn có mức tin cậy, quyền ghi và chu kỳ thay đổi khác nhau.

```mermaid
flowchart TD
    A[Repository / build defaults] --> M[Configuration loader]
    B[Deployment manifest / IaC] --> M
    C[Environment variables / CLI] --> M
    D[Config file / ConfigMap] --> M
    E[Secret manager] --> M
    F[Remote config service] --> M
    G[Admin / tenant settings] --> M
    M --> V[Parse, validate and authorize]
    V --> R[Effective runtime configuration]
    R --> APP[Application components]
    R --> AUDIT[Version, source and audit record]
```

Các ranh giới cần xem xét:

- **Repository sang build:** ai có thể thay đổi default, script hoặc cấu hình được đóng gói?
- **CI/CD sang deployment:** pipeline nào có quyền đặt biến môi trường, image và tham số triển khai?
- **Orchestrator sang workload:** ai có thể sửa ConfigMap, Secret, pod spec hoặc service account?
- **Secret manager sang ứng dụng:** workload nào được phép đọc secret nào và credential được cấp ra sao?
- **Remote config sang runtime:** ứng dụng xác minh nguồn, chữ ký, phiên bản và tính toàn vẹn như thế nào?
- **Admin UI sang policy store:** người quản trị được phép thay đổi trường nào, trong tenant nào và có cần phê duyệt không?
- **Tenant input sang shared service:** cấu hình của một tenant có thể ảnh hưởng tenant khác hoặc tài nguyên dùng chung không?

Không nên coi mọi nguồn nội bộ là đáng tin cậy như nhau. Một biến môi trường được đưa vào bởi pipeline có quyền cao; một trường webhook URL do tenant nhập; và một default được review trong repository có mức tin cậy khác nhau. Hãy xác định ai có thể ghi từng nguồn, ai có thể đọc, cách xác minh và hậu quả nếu nguồn bị xâm nhập.

## 4. Thứ tự ưu tiên và hợp nhất cấu hình

Ứng dụng thường hợp nhất nhiều nguồn cấu hình. Ví dụ, giá trị mặc định trong code có thể bị ghi đè bởi file cấu hình, rồi biến môi trường hoặc tham số dòng lệnh. Remote config có thể cập nhật một số giá trị trong runtime.

Thứ tự ưu tiên phải được xác định rõ và tài liệu hóa. Nếu không, người vận hành có thể nghĩ rằng một policy đang có hiệu lực trong khi một nguồn khác ghi đè nó.

Ví dụ thứ tự minh họa:

```text
Default trong ứng dụng
    < Tệp cấu hình
    < Deployment/environment setting
    < Tham số khởi động được cho phép
    < Remote policy có xác thực và phiên bản
```

Đây chỉ là ví dụ. Thứ tự thực tế tùy framework và ứng dụng; không nên sao chép thứ tự này nếu chưa xác minh. Với mỗi key, cần biết nguồn nào có quyền ghi đè và liệu một nguồn ít tin cậy có thể ghi đè một giá trị bảo mật hay không.

### 4.1. Tránh cấu hình bảo mật bị ghi đè ngoài ý muốn

Không nên cho một biến môi trường tùy tiện ghi đè chính sách quan trọng như bật anonymous admin, bỏ xác minh TLS hoặc tắt audit. Nếu cần override khẩn cấp, hãy yêu cầu quyền đặc biệt, thời hạn, lý do, audit và quy trình hoàn nguyên.

Tách cấu hình theo môi trường và phạm vi. Một giá trị dành cho development không được vô tình áp dụng cho production. Các giá trị như debug mode, permissive CORS, test credential và endpoint giả lập cần bị chặn hoặc cảnh báo khi xuất hiện trong production.

### 4.2. Xử lý giá trị thiếu và mặc định

Khi cấu hình thiếu hoặc không hợp lệ, ứng dụng cần hành vi mặc định an toàn. Ví dụ, nếu không xác định được policy xác thực, hệ thống không nên tự chuyển sang anonymous access. Nếu không thể xác minh TLS peer, không nên âm thầm bỏ qua kiểm tra chứng thư.

Với cấu hình không thiết yếu, ứng dụng có thể dùng default đã được review. Với cấu hình bảo mật trọng yếu, nên fail closed hoặc không khởi động thành phần phụ thuộc cho đến khi có giá trị hợp lệ. Tránh dùng một chuỗi rỗng hoặc giá trị mặc định chung cho nhiều môi trường mà không hiểu tác động.

## 5. Xác thực cấu hình theo schema

Mọi cấu hình cần được phân tích và xác thực trước khi được sử dụng. Schema giúp xác định key hợp lệ, kiểu dữ liệu, trường bắt buộc, miền giá trị và quan hệ giữa các trường.

Các kiểm tra cơ bản:

- **Allowlist key:** chỉ chấp nhận key đã được định nghĩa; từ chối hoặc cách ly key không biết.
- **Kiểu dữ liệu:** xác nhận boolean, integer, string, list, map hoặc object đúng kiểu.
- **Miền giá trị:** giới hạn port, timeout, kích thước, số worker, URL scheme và mức log.
- **Định dạng:** kiểm tra hostname, URI, certificate reference, enum và identifier.
- **Trường bắt buộc:** bảo đảm cấu hình quan trọng có mặt và không rỗng.
- **Quan hệ giữa trường:** ví dụ `min_workers` không lớn hơn `max_workers`, hoặc endpoint production yêu cầu TLS.
- **Phạm vi:** kiểm tra key áp dụng cho đúng môi trường, tenant hoặc service.
- **Phiên bản:** xác định schema version và cách xử lý cấu hình cũ.

Không nên chỉ kiểm tra kiểu dữ liệu. Một giá trị string có thể đúng kiểu nhưng chứa URL ngoài allowlist, đường dẫn filesystem nhạy cảm hoặc mẫu biểu thức gây tiêu thụ tài nguyên. Cần xác thực theo ngữ cảnh sử dụng.

Ví dụ schema khái niệm:

```yaml
service:
  name: orders-api
  environment: production
network:
  listen_port: 8443
  outbound_hosts:
    - payments.internal.example
security:
  require_tls: true
  debug_mode: false
limits:
  request_timeout_seconds: 10
  max_workers: 8
```

Các giá trị chỉ minh họa. Trong triển khai thực tế, cần kiểm tra host đích, port, timeout và quan hệ giữa trường theo policy của tổ chức. Không dùng ví dụ này như cấu hình production hoàn chỉnh.

### 5.1. Parse an toàn

Chọn parser được duy trì và cấu hình chế độ an toàn. Với YAML, tránh bật cơ chế deserialize có thể khởi tạo object hoặc gọi hành vi tùy ý từ nội dung đầu vào; ưu tiên safe loader chỉ tạo kiểu dữ liệu cơ bản. Với JSON, giới hạn kích thước, độ sâu lồng nhau và số phần tử để tránh tiêu thụ tài nguyên quá mức.

Không deserialize dữ liệu cấu hình không đáng tin cậy thành object tùy ý bằng cơ chế có thể thực thi constructor hoặc code. Không dùng `eval`, dynamic import hoặc shell để diễn giải chuỗi cấu hình. Nếu cần biểu thức hoặc template, dùng ngôn ngữ giới hạn có grammar và sandbox phù hợp, đồng thời đặt giới hạn thời gian và tài nguyên.

### 5.2. Kiểm tra đường dẫn và file reference

Nếu cấu hình chứa đường dẫn file, certificate, plugin hoặc template, cần xác minh đường dẫn nằm trong thư mục được phép, xử lý symlink và path normalization đúng cách, và giới hạn quyền đọc. Không nối chuỗi trực tiếp từ input vào path rồi mở file tùy ý.

Nếu ứng dụng cho phép cấu hình plugin hoặc module, chỉ nạp từ registry hoặc thư mục được kiểm soát, xác minh nguồn gốc và chữ ký nếu phù hợp. Không cho tenant hoặc người dùng thường chọn đường dẫn module tùy ý trên máy chủ.

## 6. Rủi ro từ interpolation, template và command

Cấu hình thường chứa placeholder, template hoặc giá trị được ghép vào câu lệnh. Đây là nơi dữ liệu có thể chuyển thành cú pháp thực thi.

Các tình huống cần rà soát:

- Ghép biến cấu hình vào shell command.
- Đưa cấu hình vào SQL hoặc truy vấn NoSQL bằng string concatenation.
- Dùng template engine để render cấu hình do tenant cung cấp.
- Tạo URL từ hostname, path hoặc query parameter không được kiểm tra.
- Dùng cấu hình làm biểu thức regular expression hoặc filter động.
- Dùng tên class, package hoặc module từ cấu hình để dynamic load.

Ví dụ minh họa cách truyền tham số an toàn cho tiến trình:

```python
import subprocess

allowed_modes = {"check", "report"}
mode = config["operation_mode"]

if mode not in allowed_modes:
    raise ValueError("Unsupported operation mode")

subprocess.run(
    ["report-tool", "--mode", mode],
    check=True,
    shell=False,
    timeout=10,
)
```

Ví dụ này dùng allowlist, truyền đối số riêng và không bật shell. Trong hệ thống thực tế, cần xác minh executable, quyền tiến trình, thư mục làm việc và các tham số khác. Tránh nhận cả một chuỗi command từ cấu hình rồi chuyển cho shell.

Với SQL, dùng parameterized query. Với template, escape theo ngữ cảnh hoặc giới hạn template language. Với regex, giới hạn độ dài và thời gian xử lý để giảm nguy cơ ReDoS. Với URL, xác minh scheme, host, port, redirect và địa chỉ IP theo policy trước khi ứng dụng kết nối.

## 7. Cấu hình URL và nguy cơ SSRF

Một số ứng dụng cho phép cấu hình webhook destination, callback URL, image fetch URL, proxy hoặc endpoint tích hợp. Nếu server thực hiện request đến URL do người dùng hoặc tenant kiểm soát, cấu hình có thể trở thành đầu vào SSRF.

Rủi ro gồm kết nối đến địa chỉ loopback, mạng riêng, metadata service của cloud, control plane, cổng quản trị hoặc hostname nội bộ. Chỉ kiểm tra chuỗi URL không đủ vì DNS resolution, redirect, IPv4/IPv6 và cách biểu diễn địa chỉ có thể làm thay đổi đích thực tế.

Biện pháp giảm thiểu:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Dùng allowlist hostname hoặc registry endpoint đã được phê duyệt khi phù hợp.
- Chặn loopback, link-local, private và địa chỉ metadata theo chính sách mạng.
- Kiểm tra DNS resolution và đích sau redirect; tránh để redirect đi đến mạng bị cấm.
- Giới hạn port, thời gian, kích thước response và số lần redirect.
- Áp dụng egress filtering ở mạng/workload như lớp bảo vệ bổ sung.
- Không gửi credential nội bộ hoặc header nhạy cảm đến URL do tenant cấu hình.
- Ghi nhận owner, mục đích và phạm vi của webhook hoặc callback.

Nếu nghiệp vụ yêu cầu kết nối đến endpoint tùy chỉnh, nên dùng quy trình xác minh và phê duyệt destination, kiểm tra lại khi DNS hoặc cấu hình thay đổi và cung cấp cơ chế thu hồi. Không dựa vào một lần kiểm tra URL lúc tạo cấu hình nếu hostname có thể thay đổi đích về sau.

## 8. Cấu hình bảo mật và phân quyền

Một số cấu hình trực tiếp quyết định mức bảo vệ của ứng dụng. Những giá trị này cần được coi là policy, có owner và quy trình thay đổi rõ ràng.

Ví dụ:

- Authentication mode và danh sách issuer/audience được tin cậy.
- CORS allowed origins, CSP directives và cookie attributes.
- TLS minimum version, CA bundle và certificate validation.
- IAM role, service account, permission boundary và network policy.
- Session timeout, MFA requirement, password policy và token lifetime.
- Tenant isolation, data export và retention policy.
- Audit logging, alert routing và incident response settings.

Các kiểm soát nên có:

- Chỉ cho phép nhóm hoặc pipeline được chỉ định thay đổi policy.
- Dùng allowlist và enum thay vì chuỗi tự do khi có thể.
- Tách quyền đọc, sửa, phê duyệt và triển khai cấu hình nhạy cảm.
- Yêu cầu review hoặc phê duyệt bổ sung cho thay đổi làm giảm mức bảo vệ.
- Ghi audit trước/sau thay đổi, người thực hiện, lý do và ticket liên quan.
- Kiểm tra policy sau khi nạp và định kỳ đối chiếu với baseline.
- Cảnh báo khi cấu hình production bật debug, tắt TLS verification hoặc mở quyền ngoài chuẩn.

Không nên đặt một boolean chung như `security_enabled` để điều khiển nhiều kiểm soát khác nhau. Tách cấu hình theo mục đích để giảm nguy cơ một thay đổi vô tình tắt nhiều lớp bảo vệ.

## 9. Quản lý secret trong cấu hình

Secret có thể xuất hiện trong environment variables, file, container environment, CI/CD variables, command line, remote config hoặc hệ thống quản lý cấu hình. Cần xác định nơi secret được tạo, lưu, phân phối, sử dụng, xoay vòng và thu hồi.

Nguyên tắc:

- Dùng secret manager, KMS hoặc HSM phù hợp thay vì lưu secret trong repository.
- Cấp credential ngắn hạn hoặc workload identity khi có thể.
- Giới hạn quyền đọc secret theo workload, môi trường và mục đích.
- Không đưa secret vào image, artifact, source map, crash dump hoặc log.
- Tránh truyền secret qua command line vì có thể xuất hiện trong process listing hoặc shell history.
- Nếu dùng environment variable, hạn chế quyền đọc tiến trình, debug và dump; đánh giá cách secret được truyền đến child process.
- Xoay vòng và thu hồi credential khi thay đổi owner, phát hiện lộ hoặc kết thúc vòng đời tài sản.
- Theo dõi truy cập secret và cảnh báo hành vi bất thường.

Tệp cấu hình có thể chứa tham chiếu như `secret://payments/prod/api-key`, nhưng tham chiếu cũng cần được kiểm tra quyền và phạm vi. Không để một workload có thể thay secret reference thành secret của dịch vụ khác mà không qua policy.

Nếu secret bị commit hoặc đóng gói vào artifact, xóa khỏi file ở commit mới chưa đủ. Cần thu hồi/rotate secret, xác định lịch sử và artifact đã phát hành, kiểm tra log/cache và xác minh không còn bản triển khai sử dụng credential cũ.

## 10. Remote configuration và tính toàn vẹn

Remote configuration service cho phép thay đổi hành vi ứng dụng mà không cần phát hành binary mới. Điều này có thể hữu ích cho feature flag, rollout, policy hoặc điều chỉnh vận hành, nhưng tạo thêm một nguồn có khả năng tác động trực tiếp đến runtime.

Hãy xác định:

- Dịch vụ nào được quyền phát hành cấu hình và client nào được phép nhận?
- Request và response có xác thực, mã hóa và ràng buộc tenant/environment không?
- Cấu hình có chữ ký hoặc cơ chế xác minh integrity phù hợp không?
- Phiên bản, timestamp hoặc sequence number có được kiểm tra để chống replay không?
- Cấu hình cũ có thể bị phát lại hoặc rollback trái phép không?
- Node xử lý thế nào khi không thể tải cấu hình mới?
- Thay đổi nào cần phê duyệt, canary hoặc kiểm tra trước khi áp dụng?
- Có audit log và khả năng xác định cấu hình hiệu lực trên từng instance không?

Nếu dùng chữ ký, cần xác minh danh tính ký và key rotation, không chỉ kiểm tra rằng chữ ký tồn tại. Chữ ký hợp lệ chứng minh nội dung gắn với khóa ký được xác nhận; nó không chứng minh giá trị là an toàn hoặc người phê duyệt có thẩm quyền. Cần kết hợp kiểm tra policy và quyền phát hành.

### 10.1. Versioning và chống rollback

Mỗi bản cấu hình nên có version hoặc revision ổn định, nguồn, thời điểm và người/automation phát hành. Với policy bảo mật, cần ngăn cấu hình cũ yếu hơn bị phát lại ngoài quy trình. Có thể dùng monotonic version, approval record hoặc baseline đã ký. Rollback hợp lệ cần được ghi nhận như một thay đổi có chủ đích, có lý do và giới hạn thời gian.

### 10.2. Hành vi khi remote config không khả dụng

Ứng dụng cần có chiến lược rõ khi dịch vụ cấu hình bị lỗi: tiếp tục dùng bản cuối đã xác minh, dùng default an toàn hoặc từ chối khởi động một chức năng nhạy cảm. Không nên tải cấu hình từ nguồn dự phòng không được xác minh hoặc tự chuyển sang chế độ ít bảo vệ hơn chỉ để duy trì availability.

## 11. IaC, container và orchestration configuration

Infrastructure as Code, Dockerfile, Helm chart, Kubernetes manifest và pipeline YAML là cấu hình có thể tạo hoặc thay đổi tài nguyên production. Sai sót trong các tệp này có thể mở network, cấp IAM quá rộng, công khai storage hoặc đưa secret vào workload.

Những mục cần rà soát:

- IAM role và policy có quyền tối thiểu không?
- Security group, firewall và network policy có mở đúng luồng cần thiết không?
- Storage, database và dashboard có bị công khai ngoài dự kiến không?
- Container chạy với user không đặc quyền, filesystem và capability phù hợp không?
- Pod có service account và quyền Kubernetes cần thiết không?
- Secret có được tham chiếu từ secret manager và tránh lưu plaintext không?
- Image được tham chiếu bằng digest hoặc nguồn tin cậy không?
- Pipeline có quyền sửa cấu hình production hoặc đọc secret vượt nhu cầu không?
- Policy admission và kiểm tra IaC có chặn cấu hình nguy hiểm trước khi triển khai không?

Review IaC nên được tích hợp vào pull request và CI. Công cụ scan hỗ trợ tìm cấu hình sai nhưng cần người có trách nhiệm đánh giá ngữ cảnh, ngoại lệ và tác động. Không tự động áp dụng thay đổi phá hủy lên production chỉ vì một scanner báo lỗi; cần quy trình sửa và kiểm chứng.

## 12. Cấu hình do tenant hoặc quản trị viên cung cấp

Ứng dụng SaaS thường cho phép tenant cấu hình webhook, domain tùy chỉnh, workflow, role mapping, integration, retention hoặc feature flag. Đây là input có thể ảnh hưởng đến dịch vụ dùng chung.

Các nguyên tắc:

- Xác thực tenant từ danh tính đã xác thực; không tin tenant ID tùy ý trong payload.
- Kiểm tra người thao tác có quyền thay đổi loại cấu hình đó.
- Tách cấu hình theo tenant và kiểm tra mọi truy vấn/consumer theo tenant context.
- Giới hạn trường được phép, kích thước, định dạng, số lượng và miền giá trị.
- Không cho tenant đặt hostname, callback hoặc file path tùy ý nếu chưa có kiểm soát phù hợp.
- Xem xét ảnh hưởng đến các tenant khác, shared worker, queue và tài nguyên chung.
- Audit thay đổi và hỗ trợ khôi phục phiên bản trước.
- Có quy trình xác minh domain hoặc endpoint trước khi kích hoạt tích hợp.

Ví dụ, một tenant có thể cấu hình webhook URL. Khi worker gửi sự kiện, cần xác minh destination theo policy, không gửi credential nội bộ, giới hạn redirect và ghi nhận kết quả. Cấu hình của tenant A không được làm thay đổi egress policy hoặc secret mà worker dùng cho tenant B.

## 13. Configuration drift và đối chiếu baseline

**Configuration drift** là trạng thái cấu hình thực tế khác với cấu hình đã được phê duyệt hoặc khai báo trong nguồn chuẩn. Drift có thể xuất hiện do thao tác thủ công, automation lỗi, thay đổi khẩn cấp, tài nguyên tạo ngoài IaC hoặc một tài khoản bị xâm nhập.

Ví dụ:

- Security group production được mở thêm port nhưng không có thay đổi trong IaC.
- Debug mode được bật trên một instance.
- Một workload được cấp role rộng hơn baseline.
- CORS allowlist có thêm origin không được phê duyệt.
- Một tenant webhook bị đổi sang destination không mong muốn.
- Remote config trên một số node không đồng bộ với version hiện hành.

Quy trình quản lý drift:

1. Xác định baseline có thẩm quyền và owner của từng cấu hình.
2. Thu thập trạng thái thực tế từ runtime, cloud API, orchestrator và hệ thống cấu hình.
3. Chuẩn hóa và so sánh theo key, version, môi trường và phạm vi.
4. Phân loại khác biệt: thay đổi đã phê duyệt, ngoại lệ tạm thời, sai lệch vận hành hoặc dấu hiệu xâm nhập.
5. Giao owner xác minh tác động và quyết định hoàn nguyên hoặc cập nhật baseline.
6. Ghi lại phê duyệt, thời hạn ngoại lệ và bằng chứng.
7. Kiểm tra lại sau khắc phục và theo dõi tái diễn.

Không phải mọi khác biệt đều là sự cố. Một thay đổi khẩn cấp có thể hợp lệ nhưng cần ticket, owner, thời hạn và kế hoạch đưa vào nguồn chuẩn. Drift kéo dài không có owner là rủi ro vì tổ chức không biết chính sách nào đang thực sự có hiệu lực.

## 14. Quy trình thay đổi cấu hình an toàn

Một thay đổi cấu hình có thể làm thay đổi quyền, luồng dữ liệu hoặc khả năng tiếp cận hệ thống. Quy trình nên tương xứng với mức độ tác động.

```mermaid
flowchart TD
    A[Yêu cầu thay đổi] --> B[Xác định owner, phạm vi và mục đích]
    B --> C[Validate schema và policy]
    C --> D[Review / approval theo rủi ro]
    D --> E[Kiểm thử trong môi trường phù hợp]
    E --> F[Phát hành có version và audit]
    F --> G[Canary / rollout]
    G --> H[Quan sát và xác minh hiệu lực]
    H --> I{Ổn định và đúng policy?}
    I -->|Có| J[Hoàn tất và cập nhật inventory]
    I -->|Không| K[Rollback an toàn / khắc phục]
    K --> H
```

Các bước quan trọng:

1. Xác định mục đích, tài sản, môi trường, tenant và người chịu trách nhiệm.
2. Đánh giá ảnh hưởng đến xác thực, phân quyền, mạng, dữ liệu và secret.
3. Xác thực schema, kiểu, miền giá trị và quan hệ giữa trường.
4. Review thay đổi và yêu cầu phê duyệt bổ sung nếu giảm mức bảo vệ.
5. Kiểm thử trong môi trường phù hợp bằng dữ liệu không nhạy cảm.
6. Phát hành có version, nguồn và audit record.
7. Rollout theo nhóm hoặc canary khi có thể; theo dõi lỗi và policy.
8. Xác nhận cấu hình hiệu lực trên các instance.
9. Có rollback được kiểm tra trước và bảo đảm rollback không khôi phục secret hoặc policy đã bị thu hồi.
10. Cập nhật inventory, baseline và tài liệu vận hành.

## 15. Kiểm thử configuration input có kiểm soát

Kiểm thử cần có scope rõ: ứng dụng, repository, môi trường, nguồn cấu hình, quyền được cấp, loại thay đổi và giới hạn tác động. Không thử sửa cấu hình production hoặc thay đổi network/IAM thật nếu chưa có phê duyệt cụ thể.

Các tình huống kiểm tra an toàn:

| Tình huống | Điều cần xác minh |
|---|---|
| Thiếu key bắt buộc | Ứng dụng từ chối khởi động hoặc dùng default an toàn đã định nghĩa |
| Sai kiểu hoặc ngoài miền giá trị | Parser/schema validation từ chối trước khi áp dụng |
| Key không được biết | Hệ thống từ chối hoặc cảnh báo theo policy; không âm thầm kích hoạt hành vi khác |
| Cấu hình debug trong production | CI/policy hoặc runtime chặn và cảnh báo |
| URL đích không được phép | Allowlist, DNS/redirect và egress policy ngăn kết nối |
| YAML/object không an toàn | Safe parser không thực thi constructor hoặc code tùy ý |
| Secret reference sai phạm vi | Workload không thể đọc secret của dịch vụ/tenant khác |
| Remote config có chữ ký/version sai | Client từ chối cấu hình và ghi nhận sự kiện |
| Cấu hình cũ bị phát lại | Version/anti-rollback policy phát hiện và từ chối |
| Drift ngoài IaC | Hệ thống phát hiện, phân loại và giao owner xử lý |
| Tenant thay đổi trường nhạy cảm | Server kiểm tra quyền và allowlist; không cấp role hoặc tenant tùy ý |
| Rollback | Trạng thái quay lại đúng phiên bản được phê duyệt và không hồi sinh secret/policy đã thu hồi |

Ưu tiên static review, schema tests, policy-as-code, test fixture và staging. Khi cần kiểm tra runtime, dùng giá trị giả, endpoint thử nghiệm và tài khoản có quyền giới hạn. Không dùng payload gây cạn tài nguyên hoặc URL nhắm đến metadata/internal service thật để chứng minh SSRF nếu chưa có môi trường mô phỏng được phê duyệt.

## 16. Ghi nhận phát hiện và ưu tiên khắc phục

Một phát hiện cấu hình cần cho biết key, nguồn, giá trị đã che, môi trường, owner, hành vi bị ảnh hưởng và bằng chứng. Không đưa secret nguyên dạng vào ticket hoặc báo cáo.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Debug mode bật trong production | Lộ thông tin hoặc mở chức năng chẩn đoán | Chặn qua baseline và yêu cầu approval ngoại lệ |
| URL webhook tùy ý | SSRF hoặc gửi dữ liệu đến đích ngoài dự kiến | Allowlist, xác minh DNS/redirect và egress control |
| Secret lưu trong file hoặc image | Chiếm credential | Rotate, chuyển sang secret manager và kiểm tra artifact đã phát hành |
| Role hoặc tenant lấy từ input client | Cấp quyền sai hoặc truy cập chéo tenant | Tính toán ở server từ context đáng tin cậy |
| Parser deserialize không an toàn | Thực thi hành vi không mong muốn | Safe parser, schema validation và giới hạn dữ liệu |
| Remote config không xác minh integrity | Thay đổi runtime trái phép | Xác thực nguồn, chữ ký, version và audit |
| Cấu hình drift không owner | Policy không nhất quán và khó điều tra | Gán owner, phân loại và hoàn nguyên/cập nhật baseline |
| TLS verification bị tắt | Kết nối không xác minh peer | Chặn trong production và kiểm tra CA/certificate đúng cách |

Ưu tiên theo khả năng tác động đến quyền, dữ liệu, kết nối, thực thi mã, phạm vi tenant và môi trường production. Một giá trị cấu hình có thể mở đường đến nhiều tài sản cùng lúc nên cần đánh giá đường tấn công và quyền của workload sử dụng cấu hình.

## 17. Ví dụ: cấu hình webhook cho SaaS

Giả sử một nền tảng SaaS cho phép tenant khai báo URL để nhận sự kiện đơn hàng. Giá trị được lưu trong tenant settings và worker dùng nó để gửi webhook.

Thiết kế cần bảo đảm:

1. Người thay đổi URL phải có quyền quản lý tích hợp của đúng tenant.
2. Server kiểm tra scheme, hostname, port và destination theo policy; không tin URL chỉ vì được lưu trong database.
3. Destination được xác minh và kiểm tra lại khi DNS hoặc redirect thay đổi.
4. Worker dùng egress policy, timeout, giới hạn response và không gửi credential nội bộ.
5. Secret ký webhook được quản lý riêng theo tenant và không nằm trong URL.
6. Thay đổi URL được audit, có thể rollback và có thể tạm ngừng tích hợp.
7. Log chỉ ghi hostname hoặc reference đã được chuẩn hóa, không ghi secret hoặc payload nhạy cảm không cần thiết.

Nếu tenant đổi URL sang một hostname không được phép, server từ chối lưu hoặc đánh dấu chờ phê duyệt theo policy. Nếu hostname được phép nhưng DNS sau đó trỏ đến địa chỉ bị cấm, worker cần ngăn kết nối ở thời điểm thực thi. Điều này cho thấy kiểm tra cấu hình lúc nhập và kiểm soát mạng lúc sử dụng cần phối hợp với nhau.

## 18. Theo dõi và chỉ số vận hành

Configuration security cần được duy trì liên tục vì giá trị và nguồn cấu hình thay đổi theo release, tenant, cloud và vận hành.

Các sự kiện nên theo dõi:

- Thay đổi key bảo mật, IAM, network, CORS, TLS, authentication hoặc retention.
- Thay đổi remote config, version, signature hoặc nguồn phát hành.
- Secret được đọc từ workload hoặc principal ngoài dự kiến.
- Debug mode hoặc cấu hình permissive xuất hiện trong production.
- Cấu hình URL/webhook mới hoặc destination thay đổi.
- Drift giữa IaC, baseline và runtime.
- Thay đổi role, tenant policy hoặc feature flag nhạy cảm.
- Cấu hình bị từ chối do schema, signature, version hoặc policy không hợp lệ.
- Rollback, emergency override và ngoại lệ quá hạn.

Chỉ số có thể gồm:

- Tỷ lệ cấu hình quan trọng có owner và schema/baseline.
- Số drift chưa được xác nhận hoặc vượt thời hạn xử lý.
- Số secret bị phát hiện trong repository, image hoặc log.
- Tỷ lệ remote config có version, nguồn và integrity verification.
- Số thay đổi policy nhạy cảm thiếu phê duyệt hoặc audit.
- Số cấu hình production không an toàn bị chặn trước triển khai.
- Thời gian trung bình từ phát hiện drift đến khi xử lý.
- Số tenant endpoint không đáp ứng policy destination.

Log cần ghi ai hoặc automation nào thay đổi cấu hình, key nào thay đổi, nguồn và version, lý do, phê duyệt và kết quả. Với secret, chỉ ghi metadata và reference; không ghi giá trị. Với dữ liệu tenant, giới hạn nội dung log theo mục đích và quyền riêng tư.

## 19. Những hiểu lầm thường gặp

- **“Cấu hình nội bộ luôn đáng tin.”** Nguồn nội bộ có thể bị sửa bởi pipeline, tài khoản quản trị hoặc workload bị xâm nhập.
- **“File YAML/JSON chỉ là dữ liệu.”** Parser hoặc cách ghép chuỗi không an toàn có thể biến dữ liệu thành hành vi thực thi.
- **“Biến môi trường an toàn hơn file.”** Chúng vẫn có thể lộ qua process, dump, debug hoặc child process.
- **“Chỉ cần validate khi người dùng nhập.”** Cấu hình có thể thay đổi sau đó, bị sửa trực tiếp hoặc đến từ remote service; cần validate khi nạp và trước khi sử dụng nhạy cảm.
- **“URL đã được lưu thì có thể gọi.”** DNS, redirect và địa chỉ đích có thể thay đổi; cần kiểm soát SSRF tại thời điểm kết nối.
- **“Chữ ký hợp lệ nghĩa là cấu hình an toàn.”** Cần xác minh danh tính ký, quyền phát hành, schema và policy.
- **“Default tiện dụng có thể dùng ở production.”** Default phải được đánh giá theo môi trường và mức rủi ro; debug hoặc permissive mode không nên tự bật.
- **“IaC nghĩa là không có drift.”** Thay đổi thủ công và automation khác vẫn có thể làm runtime lệch nguồn chuẩn.
- **“Rollback luôn an toàn.”** Rollback có thể hồi sinh policy yếu hoặc secret đã thu hồi nếu không kiểm soát phiên bản và vòng đời.

## 20. Checklist configuration input review

- [ ] Đã liệt kê biến môi trường, file, CLI, remote config, secret, IaC và tenant settings chưa?
- [ ] Mỗi nguồn có owner, quyền đọc/ghi và ranh giới tin cậy rõ ràng chưa?
- [ ] Thứ tự ưu tiên cấu hình và nguồn được phép override đã được tài liệu hóa chưa?
- [ ] Cấu hình có schema, allowlist key, kiểu, miền giá trị và kiểm tra quan hệ giữa trường không?
- [ ] Parser dùng chế độ an toàn, giới hạn kích thước/độ sâu và không thực thi input tùy ý chưa?
- [ ] Interpolation, template, SQL, command, regex, module load và file path có được xử lý theo ngữ cảnh an toàn không?
- [ ] URL/webhook có allowlist, kiểm tra DNS/redirect, giới hạn port và egress policy chống SSRF không?
- [ ] Secret có nằm trong secret manager hoặc cơ chế được phê duyệt, với quyền tối thiểu và rotation không?
- [ ] Cấu hình security policy, IAM, TLS, CORS và authentication có review/approval/audit không?
- [ ] Remote config có xác thực nguồn, integrity, version và chống rollback không?
- [ ] IaC/container/orchestration config có được scan và review trước triển khai không?
- [ ] Cấu hình tenant được phân quyền và cách ly, không ảnh hưởng tenant khác không?
- [ ] Có baseline, drift detection, owner và quy trình xử lý ngoại lệ không?
- [ ] Rollout, canary và rollback có được kiểm tra, có audit và không hồi sinh secret/policy đã thu hồi không?
- [ ] Log/monitoring có đủ bằng chứng mà không lưu secret hoặc dữ liệu nhạy cảm nguyên dạng không?
- [ ] Kiểm thử dùng fixture, staging và giá trị giả trong phạm vi được phê duyệt chưa?

## Kết luận

Configuration input quyết định cách ứng dụng vận hành, kết nối, xác thực và áp dụng quyền, nên mọi nguồn cấu hình đều cần được xem xét như một phần của bề mặt tấn công. Khi lập bản đồ nguồn và thứ tự ưu tiên, xác thực theo schema, parse an toàn, bảo vệ secret, kiểm tra URL và policy, xác minh integrity của remote config, quản lý IaC và phát hiện drift, đội ngũ có thể ngăn cấu hình sai hoặc bị can thiệp làm suy yếu bảo mật và duy trì trạng thái runtime có thể kiểm chứng.
