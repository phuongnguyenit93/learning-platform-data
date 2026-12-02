# Kiểm tra cấu hình, bí mật và quyền truy cập cần thiết

Trước khi đưa một phiên bản ứng dụng vào môi trường đích, đội triển khai cần xác nhận ứng dụng có đủ cấu hình, secret và quyền để khởi động và phục vụ đúng chức năng. Một artifact đã build thành công vẫn có thể thất bại nếu thiếu biến môi trường, tham chiếu nhầm endpoint, dùng credential hết hạn hoặc không có quyền truy cập database, queue hay object storage. Nguy hiểm hơn, cấu hình sai có thể khiến ứng dụng kết nối nhầm môi trường, công khai dịch vụ nội bộ hoặc cấp quyền rộng hơn cần thiết.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, kiểm tra trước triển khai là cổng kiểm soát giúp phát hiện những vấn đề này trước khi rollout ảnh hưởng đến người dùng. Việc kiểm tra cần xác minh cả tính hợp lệ của cấu hình, khả năng lấy secret, danh tính thực thi và quyền thực tế của workload. Kết quả cần được ghi nhận đủ để truy vết, nhưng không được làm lộ giá trị nhạy cảm.

## 1. Phạm vi kiểm tra trước triển khai

Một preflight check nên trả lời bốn câu hỏi:

1. Ứng dụng có nhận đúng cấu hình cho môi trường đích không?
2. Các secret cần thiết có tồn tại, còn hiệu lực và có thể được workload lấy an toàn không?
3. Danh tính triển khai và danh tính runtime có đúng, được giới hạn quyền và có thể truy cập các tài nguyên cần thiết không?
4. Các kết nối, chứng thư, chính sách mạng và phụ thuộc có sẵn sàng để ứng dụng hoạt động không?

Phạm vi có thể gồm:

- Cấu hình ứng dụng: endpoint, timeout, retry, feature flag, tên queue, cổng và giới hạn tài nguyên.
- Secret: password, token, private key, certificate và credential của service account.
- Danh tính: tài khoản pipeline, workload identity, service account, user và group.
- Quyền: RBAC, IAM policy, quyền trên database, queue, bucket, registry và cluster.
- Kết nối: DNS, route, firewall, network policy, TLS và khả năng truy cập dịch vụ phụ thuộc.
- Điều kiện môi trường: namespace, quota, resource limit, schema database và phiên bản runtime.

Không phải mọi thành phần đều có thể kiểm tra đầy đủ khi pipeline chưa chạy trong môi trường đích. Cần phân biệt kiểm tra tĩnh trong pipeline với kiểm tra động bằng danh tính và network context tương ứng. Một kết quả kiểm tra trong runner CI không tự động chứng minh workload production có cùng quyền hoặc đường mạng.

## 2. Kiểm tra cấu hình theo môi trường

Cấu hình quyết định ứng dụng kết nối đến đâu và hoạt động như thế nào. Vì vậy, kiểm tra cấu hình cần xác nhận cả cấu trúc lẫn ý nghĩa của từng giá trị.

### Xác thực cấu trúc và kiểu dữ liệu

Trước tiên, kiểm tra file hoặc bundle cấu hình có đúng schema:

- Trường bắt buộc có tồn tại.
- Kiểu dữ liệu đúng, ví dụ số nguyên cho timeout và boolean cho feature flag.
- Giá trị nằm trong khoảng được cho phép.
- Không có key bị đánh máy sai hoặc trường không được hỗ trợ.
- Các trường phụ thuộc lẫn nhau có tổ hợp hợp lệ.
- Phiên bản schema tương thích với phiên bản ứng dụng.

Ví dụ một phần cấu hình:

~~~yaml
service:
  name: orders-api
  environment: production
  port: 3000
  requestTimeoutMs: 2500
  retry:
    maxAttempts: 3
    initialDelayMs: 200
dependencies:
  database:
    host: orders-db.production.internal
    port: 5432
  queue:
    name: orders-production
~~~

Ví dụ này chỉ minh họa cấu trúc và không chứa credential. Một validator có thể từ chối cấu hình nếu requestTimeoutMs là chuỗi, maxAttempts âm hoặc tên môi trường không khớp target đã chọn.

### Kiểm tra tính phù hợp với môi trường đích

Cấu hình hợp lệ về cú pháp vẫn có thể trỏ sai môi trường. Pipeline nên đối chiếu các trường nhạy cảm về vận hành với metadata của target:

- Environment trong cấu hình phải khớp môi trường triển khai.
- Endpoint database, queue và storage phải thuộc môi trường dự kiến.
- Feature flag production phải tuân theo chính sách phê duyệt.
- Tên namespace, tenant, account hoặc project phải khớp target.
- Cấu hình debug hoặc endpoint quản trị không được bật ngoài môi trường được phép.
- Timeout, retry và resource limit phải nằm trong ngưỡng của môi trường.

Không nên chỉ so sánh chuỗi tên môi trường. Có thể cần kiểm tra hostname thuộc domain được cho phép, account ID, cluster identity hoặc metadata do nền tảng xác nhận.

### Kiểm tra nguồn và revision

Pipeline nên dùng một revision cấu hình cụ thể, ví dụ commit SHA hoặc config bundle version. Tên nhánh như main hoặc alias latest có thể thay đổi nên không đủ để tái hiện chính xác lần triển khai.

Release record cần liên kết:

- Artifact digest hoặc checksum.
- Config repository và revision.
- Môi trường đích.
- Phiên bản schema cấu hình.
- Pipeline run và approval ID.
- Kết quả kiểm tra trước triển khai.

Nếu cấu hình chứa secret, chỉ lưu tham chiếu và version ID an toàn. Không ghi toàn bộ cấu hình đã render vào log hoặc artifact debug khi chưa loại bỏ trường nhạy cảm.

## 3. Kiểm tra secret và cách phân phối

Secret là thông tin có thể cấp quyền hoặc làm lộ dữ liệu nếu bị tiết lộ. Preflight cần xác minh ứng dụng có thể lấy đúng secret mà không đưa giá trị bí mật qua những kênh không an toàn.

### Xác minh tham chiếu secret

Với mỗi secret cần thiết, kiểm tra:

- Tham chiếu có tồn tại trong secret manager hoặc hệ thống được phê duyệt không?
- Secret có thuộc đúng môi trường, tenant và workload không?
- Version được yêu cầu có tồn tại và đang ở trạng thái được phép sử dụng không?
- Workload identity có quyền đọc đúng secret đó không?
- Secret có thời hạn hoặc chính sách rotation cần lưu ý không?
- Định dạng và loại secret có phù hợp với ứng dụng không?

Nếu ứng dụng dùng alias như current hoặc active, pipeline nên xác định version thực tế được phân giải tại thời điểm phát hành và ghi lại version ID nếu chính sách cho phép. Chỉ lưu alias có thể gây khó khăn khi điều tra sau khi alias đã được chuyển sang version khác.

### Cấp secret tại runtime

Các cách phân phối secret thường gặp:

- Workload truy cập secret manager trực tiếp bằng workload identity.
- Agent hoặc sidecar lấy secret và cung cấp qua file được bảo vệ.
- External secret controller đồng bộ secret từ hệ thống chuyên dụng vào nền tảng điều phối.
- Nền tảng cung cấp secret qua cơ chế tích hợp có kiểm soát.

Nên ưu tiên cơ chế tránh lưu secret lâu dài trong source code, image, manifest công khai hoặc biến pipeline dùng chung. Nếu secret được cung cấp qua environment variable, cần hiểu rằng nó có thể xuất hiện trong dump tiến trình, công cụ debug hoặc log nếu ứng dụng ghi toàn bộ environment. File mount hoặc API truy cập secret có thể phù hợp hơn tùy runtime và mô hình bảo mật.

### Không kiểm tra bằng cách in giá trị

Preflight chỉ cần biết secret có thể được truy cập và sử dụng đúng hay không. Không cần in password, token hoặc private key để chứng minh điều đó.

Có thể ghi metadata an toàn:

~~~text
secret_reference=production/orders-api/database
secret_version=42
access_check=passed
credential_validation=passed
~~~

Không ghi:

~~~text
DATABASE_PASSWORD=...
ACCESS_TOKEN=...
PRIVATE_KEY=...
~~~

Các ví dụ dòng cuối biểu thị loại dữ liệu cần loại khỏi log. Nếu kiểm tra xác thực thất bại, ghi mã lỗi, dịch vụ đích, correlation ID và tên tham chiếu đã được kiểm soát; không ghi request header hoặc response body chứa credential.

### Rotation và thời hạn

Secret có thể hết hạn, bị thu hồi hoặc được rotation trong khi ứng dụng đang chạy. Preflight nên xác minh version được tham chiếu còn hiệu lực và thời gian sống đủ đáp ứng quy trình triển khai. Nếu rotation đang diễn ra, cần xác định workload có thể chuyển đổi an toàn hay không.

Không nên tự động thu hồi version cũ ngay sau khi tạo version mới. Trước hết phải xác minh các replica đã nạp version mới và các kết nối đang sử dụng credential cũ đã được xử lý theo kế hoạch.

## 4. Kiểm tra danh tính và quyền truy cập

Hai danh tính thường xuất hiện trong một lần triển khai:

- **Deployment identity:** danh tính pipeline hoặc người thực hiện thao tác cập nhật tài nguyên trên môi trường đích.
- **Runtime identity:** danh tính mà ứng dụng sử dụng khi chạy để truy cập database, queue, storage, API hoặc dịch vụ khác.

Hai danh tính này có mục đích khác nhau và không nên dùng chung một credential quản trị.

### Deployment identity

Trước khi triển khai, xác minh:

- Pipeline đang xác thực bằng đúng account hoặc service principal.
- Credential hoặc token được cấp từ nguồn tin cậy và còn hiệu lực.
- Quyền chỉ bao gồm thao tác cần thiết trên target đã chọn.
- Pipeline không có quyền rộng hơn cần thiết ở các môi trường khác.
- Thao tác production đáp ứng điều kiện phê duyệt và policy.
- Hoạt động triển khai được ghi lại trong audit log.

Credential ngắn hạn, federation hoặc workload identity thường giảm rủi ro hơn credential tĩnh có thời hạn dài. Nếu cần credential tĩnh, phải có quy trình lưu trữ, rotation, thu hồi và kiểm toán rõ ràng.

### Runtime identity

Ứng dụng cần danh tính riêng để truy cập tài nguyên. Ví dụ, orders API có thể được phép đọc và ghi vào database orders, gửi message vào queue orders, nhưng không cần quyền quản trị cluster hoặc đọc secret của payment service.

Một bảng quyền mẫu:

| Thành phần | Quyền cần thiết | Quyền không nên cấp mặc định |
| --- | --- | --- |
| Pipeline deploy | Cập nhật workload được chỉ định, đọc trạng thái rollout | Quản trị toàn bộ cloud account hoặc đọc mọi secret |
| Orders API | Kết nối database orders, gửi/nhận message theo chức năng | Quản trị cluster, đọc credential của dịch vụ khác |
| Migration job | Thực hiện schema migration đã được phê duyệt | Quyền quản trị database không giới hạn sau khi migration hoàn tất |
| Monitoring agent | Đọc metric và trạng thái cần giám sát | Ghi dữ liệu nghiệp vụ hoặc đọc secret ứng dụng |

### Nguyên tắc đặc quyền tối thiểu

Least privilege nghĩa là mỗi danh tính chỉ được cấp quyền cần cho nhiệm vụ cụ thể. Khi thiết kế quyền:

1. Xác định tài nguyên và hành động thực sự cần.
2. Giới hạn phạm vi theo environment, namespace, project hoặc resource.
3. Tách quyền đọc, ghi, xóa và quản trị khi có thể.
4. Dùng role hoặc policy có thể tái sử dụng và review.
5. Loại bỏ quyền tạm sau khi công việc hoàn tất.
6. Kiểm tra quyền hiệu lực, không chỉ kiểm tra file policy đã được tạo.

Quyền trong một policy có thể bị ảnh hưởng bởi nhiều lớp: IAM, RBAC, resource policy, network policy, database grant và cấu hình của dịch vụ đích. Vì vậy, kiểm tra một role riêng lẻ chưa chắc cho biết quyền hiệu lực cuối cùng.

## 5. Kiểm tra kết nối và bảo vệ kênh truyền

Ứng dụng có thể có cấu hình và quyền đúng nhưng vẫn không kết nối được do DNS, route, firewall, network policy hoặc TLS.

Preflight nên kiểm tra các điểm sau:

- DNS phân giải hostname thành địa chỉ dự kiến.
- Route và firewall cho phép kết nối từ đúng workload hoặc subnet.
- Network policy cho phép luồng truy cập cần thiết và chặn luồng không cần thiết.
- Cổng dịch vụ đúng và listener đang hoạt động.
- TLS certificate còn hiệu lực, đúng hostname và có chuỗi tin cậy.
- Ứng dụng xác thực server và kiểm tra chứng thư theo chính sách.
- Proxy, service mesh hoặc egress gateway có cấu hình tương thích.

Một kiểm tra TCP thành công chỉ chứng minh có thể mở kết nối đến cổng, không chứng minh credential hợp lệ hoặc nghiệp vụ hoạt động. Tương tự, TLS handshake thành công không chứng minh ứng dụng có quyền thực hiện thao tác trên database. Cần phân tầng kiểm tra từ network, TLS, authentication đến authorization và business operation.

Không nên bỏ qua xác minh chứng thư bằng cách tắt kiểm tra TLS trong production để làm preflight vượt qua. Nếu chứng thư lỗi, cần sửa hostname, trust chain, thời hạn hoặc quy trình cấp phát chứng thư.

## 6. Kiểm tra quyền trên từng loại tài nguyên

Mỗi dịch vụ phụ thuộc có mô hình quyền riêng. Một số ví dụ:

| Tài nguyên | Kiểm tra cần thực hiện |
| --- | --- |
| Container registry | Node hoặc runtime có quyền pull đúng repository và digest |
| Database | User có quyền kết nối và thao tác đúng schema/table cần thiết |
| Message queue | Workload có quyền publish hoặc consume đúng queue/topic |
| Object storage | Role chỉ được đọc/ghi đúng bucket và prefix cần dùng |
| Cloud API | Service identity có action cần thiết trên resource cụ thể |
| Kubernetes API | Service account có verbs và resource scope cần thiết |
| Secret manager | Workload chỉ được đọc secret và version được chỉ định |
| External API | Credential hợp lệ, quota và scope đáp ứng chức năng |

Nên kiểm tra quyền bằng danh tính tương đương với danh tính thực thi. Một người quản trị chạy thử lệnh thành công không chứng minh service account của ứng dụng cũng có quyền tương tự.

## 7. Tự động hóa preflight trong CI/CD

Preflight nên là một nhóm bước có thể lặp lại và trả về kết quả rõ ràng. Có thể tổ chức thành các lớp:

1. **Static validation:** kiểm tra schema, kiểu dữ liệu, giá trị bắt buộc và chính sách cấu hình.
2. **Target validation:** đối chiếu environment, account, region, cluster, namespace và workload.
3. **Artifact validation:** xác minh digest/checksum, registry access, chữ ký và trạng thái scan.
4. **Secret validation:** kiểm tra tham chiếu, version, quyền đọc và trạng thái hiệu lực mà không xuất giá trị.
5. **Identity validation:** xác minh pipeline identity và runtime identity.
6. **Permission validation:** kiểm tra quyền hiệu lực trên tài nguyên cần thiết.
7. **Connectivity validation:** kiểm tra DNS, network, TLS và authentication đến dependency.
8. **Policy gate:** tổng hợp kết quả và quyết định có cho phép rollout hay không.

Sơ đồ luồng:

~~~mermaid
flowchart TD
    A["Release manifest"] --> B["Validate config schema"]
    B --> C["Validate target"]
    C --> D["Verify artifact"]
    D --> E["Resolve secret references"]
    E --> F["Check deployment and runtime identity"]
    F --> G["Check effective permissions"]
    G --> H["Check DNS, network and TLS"]
    H --> I{"All required checks pass?"}
    I -- "No" --> J["Block rollout and report safe diagnostics"]
    I -- "Yes" --> K["Allow deployment"]
    K --> L["Post-deployment verification"]
~~~

### Kết quả kiểm tra có cấu trúc

Mỗi bước nên trả về trạng thái và thông tin chẩn đoán không nhạy cảm. Ví dụ:

~~~yaml
preflight:
  configSchema: passed
  targetEnvironment: passed
  artifactDigest: passed
  secretReferences: passed
  deploymentIdentity: passed
  runtimePermissions: passed
  databaseConnectivity: passed
  tlsValidation: passed
  overall: passed
~~~

Nếu một bước thất bại, pipeline nên dừng trước rollout và chỉ ra thành phần, mã lỗi, bước kiểm tra và hướng xử lý. Không nên trả lại giá trị secret, token hoặc toàn bộ cấu hình để giúp người vận hành debug.

### Fail closed với điều kiện quan trọng

Với các kiểm tra bảo mật quan trọng, nếu không thể xác minh thì không nên coi là đạt. Ví dụ, nếu secret manager không phản hồi, pipeline không thể xác nhận secret có sẵn; nếu policy engine không thể đánh giá quyền production, rollout nên bị chặn theo chính sách.

Có thể cho phép một số kiểm tra không thiết yếu tiếp tục trong chế độ cảnh báo nếu tổ chức đã quy định. Nhưng các ngoại lệ phải có phạm vi, người phê duyệt, thời hạn và dấu vết audit. Không nên có một cờ bỏ qua chung có thể vô hiệu hóa mọi preflight.

## 8. Phân biệt kiểm tra trước triển khai và kiểm tra sau triển khai

Preflight xác nhận điều kiện cần trước khi thay đổi môi trường. Post-deployment verification xác nhận ứng dụng thực tế đã hoạt động đúng sau khi thay đổi.

| Nội dung | Trước triển khai | Sau triển khai |
| --- | --- | --- |
| Cấu hình | Schema, revision, target mapping và policy | Ứng dụng đã nạp revision dự kiến |
| Secret | Reference, version, quyền đọc và thời hạn | Workload xác thực thành công bằng credential dự kiến |
| Quyền | Policy và quyền hiệu lực dự kiến | Thao tác thực tế được cho phép và bị giới hạn đúng |
| Kết nối | DNS, route, firewall, TLS và khả năng truy cập | Giao dịch thật hoặc smoke test qua dependency |
| Runtime | Phiên bản runtime và tài nguyên có sẵn | Tiến trình sẵn sàng, không restart bất thường |
| Rollout | Điều kiện dừng, capacity và chiến lược đã định | Replica mới healthy, lỗi và độ trễ trong ngưỡng |

Một preflight đạt không phải là bảo đảm tuyệt đối. Trạng thái secret, quyền, network hoặc dependency có thể thay đổi giữa lúc kiểm tra và lúc ứng dụng bắt đầu chạy. Vì vậy, vẫn cần xác minh sau triển khai và giám sát liên tục.

## 9. Ví dụ: kiểm tra trước triển khai orders API

Một nhóm chuẩn bị đưa phiên bản mới của orders API vào production. Artifact đã được build và kiểm thử ở staging. Trước rollout, pipeline thực hiện các kiểm tra:

**Cấu hình:** pipeline xác nhận config revision được phê duyệt, environment là production, database endpoint thuộc production domain, queue là orders-production và timeout nằm trong giới hạn.

**Secret:** pipeline xác minh tham chiếu database credential và payment token tồn tại, version được phép dùng và workload identity có quyền lấy đúng hai secret đó. Giá trị bí mật không được đọc ra log.

**Deployment identity:** pipeline dùng danh tính ngắn hạn, có quyền cập nhật workload orders-api trong namespace orders. Nó không có quyền đọc mọi secret hoặc quản trị cluster.

**Runtime identity:** service account của orders API có quyền kết nối database orders và gửi message vào queue cần thiết. Nó không có quyền truy cập payment secret nếu payment token được một thành phần khác quản lý.

**Kết nối:** kiểm tra DNS, network policy và TLS đến database và queue. Kiểm tra xác thực bằng một thao tác không phá hủy phù hợp với dịch vụ.

**Policy gate:** tất cả điều kiện bắt buộc đạt thì pipeline mới cho phép rollout. Nếu config trỏ đến database staging, secret version không tồn tại hoặc deployment identity thiếu quyền, pipeline dừng và báo lỗi có cấu trúc.

Sau rollout, hệ thống xác minh replica mới sẵn sàng, kết nối database thành công, thao tác tạo đơn hàng thử hoạt động và các chỉ số lỗi/độ trễ nằm trong ngưỡng. Kết quả preflight và post-deployment được liên kết với cùng release ID.

## 10. Những sai lầm thường gặp

**Chỉ kiểm tra cấu hình có đúng cú pháp:** schema hợp lệ không chứng minh endpoint, quyền hoặc secret phù hợp môi trường. Cần thêm kiểm tra ngữ nghĩa và tích hợp.

**In secret để xác nhận secret đã được nạp:** việc này tạo thêm bản sao nhạy cảm trong log và hệ thống thu thập. Chỉ ghi tham chiếu, version ID và kết quả xác minh.

**Dùng credential của quản trị viên để chạy preflight:** kết quả không phản ánh quyền thật của pipeline hoặc workload. Dùng danh tính tương đương với danh tính sẽ thực thi.

**Cấp quyền rộng để tránh lỗi permission:** quyền quá rộng làm tăng blast radius. Xác định action và resource cụ thể, sau đó cấp quyền tối thiểu.

**Chỉ kiểm tra quyền khai báo:** policy có thể bị giới hạn hoặc mở rộng bởi các lớp IAM, RBAC và resource policy khác. Cần kiểm tra quyền hiệu lực.

**Cho rằng kiểm tra từ CI runner chứng minh workload kết nối được:** runner và workload có thể nằm ở subnet, identity hoặc network context khác nhau. Kiểm tra bằng context phù hợp.

**Tắt TLS verification để vượt preflight:** điều này che giấu lỗi trust và tạo nguy cơ man-in-the-middle. Sửa chứng thư hoặc trust chain thay vì bỏ kiểm tra.

**Cho phép rollout khi hệ thống kiểm tra không phản hồi:** với điều kiện bảo mật bắt buộc, không thể xác minh phải được xem là chưa đạt.

## 11. Checklist trước khi cho phép rollout

- [ ] Config revision đúng môi trường, schema hợp lệ và các giá trị nằm trong giới hạn.
- [ ] Endpoint, queue, bucket, namespace và feature flag khớp target đã chọn.
- [ ] Không có secret value trong source, manifest, build artifact hoặc log.
- [ ] Secret reference tồn tại, version hợp lệ và có thể được workload lấy theo đúng quyền.
- [ ] Deployment identity là danh tính được phê duyệt và có quyền tối thiểu.
- [ ] Runtime identity được cấu hình riêng và chỉ truy cập tài nguyên cần thiết.
- [ ] Quyền hiệu lực trên database, queue, storage, registry và API đã được kiểm tra.
- [ ] DNS, route, firewall, network policy và TLS đáp ứng yêu cầu.
- [ ] Resource quota, runtime, kiến trúc và dependency tương thích.
- [ ] Điều kiện phê duyệt và policy gate đã đạt.
- [ ] Kết quả preflight được ghi lại bằng metadata không nhạy cảm.
- [ ] Có kế hoạch xác minh sau rollout và dừng/khôi phục khi kiểm tra thất bại.

## Kết luận

Kiểm tra cấu hình, bí mật và quyền truy cập trước triển khai giúp phát hiện sớm lỗi có thể làm ứng dụng không khởi động, kết nối sai môi trường hoặc truy cập vượt quyền. Một preflight hiệu quả xác minh revision cấu hình, secret reference, danh tính triển khai, danh tính runtime, quyền hiệu lực và đường kết nối. Các kết quả cần được ghi nhận bằng metadata an toàn, còn giá trị secret phải luôn nằm trong cơ chế bảo vệ chuyên dụng. Khi những kiểm tra bắt buộc được tự động hóa thành policy gate và tiếp nối bằng xác minh sau rollout, đội triển khai có thể phát hành với phạm vi rủi ro được kiểm soát tốt hơn.
