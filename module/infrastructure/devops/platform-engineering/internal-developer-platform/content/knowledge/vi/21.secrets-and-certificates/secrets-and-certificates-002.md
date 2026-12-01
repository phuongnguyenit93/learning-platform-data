# Tích hợp kho bí mật và cung cấp tham chiếu an toàn cho ứng dụng

Ứng dụng thường cần mật khẩu database, API token, private key, chứng chỉ TLS hoặc thông tin xác thực để gọi dịch vụ bên ngoài. Nếu các giá trị này được đặt trực tiếp trong source code, file cấu hình, pipeline log hoặc image, chúng có thể bị sao chép qua nhiều hệ thống và khó thu hồi khi lộ lọt. Internal Developer Platform (IDP) cần cung cấp một cách thống nhất để workload nhận đúng bí mật mà không buộc developer tự quản lý credential dài hạn.

**Secret store** là hệ thống lưu trữ và kiểm soát truy cập các giá trị nhạy cảm. **Secret reference** là định danh hoặc tham chiếu đến một giá trị trong kho bí mật; manifest và service catalog lưu tham chiếu này thay vì lưu nội dung secret. Runtime sử dụng danh tính workload để xác thực với secret store, kiểm tra policy và lấy giá trị khi cần.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP cần tích hợp secret store như một năng lực dùng chung: cung cấp quy ước đặt tên, binding với workload, quyền truy cập tối thiểu, cơ chế phân phối, rotation, thu hồi và audit. Developer khai báo ứng dụng cần secret nào; nền tảng bảo đảm đúng workload được nhận đúng giá trị trong đúng môi trường.

## Vì sao cần secret store và secret reference?

Secret là dữ liệu cho phép một principal thực hiện hành động được bảo vệ. Ví dụ: password kết nối database, token truy cập registry, API key của payment provider, private key ký request hoặc certificate xác thực service-to-service.

Khi secret được truyền qua nhiều nơi, mỗi bản sao trở thành một điểm có thể bị lộ:

- Source code và lịch sử Git.
- File cấu hình trong repository.
- CI/CD variable hoặc build log.
- Container image và image layer.
- Manifest triển khai, Helm values hoặc Terraform state.
- Environment variable và process dump.
- Log, trace, crash report hoặc support bundle.
- Backup, snapshot và máy trạm developer.

Secret store tập trung giúp quản lý quyền, phiên bản, rotation và audit. Secret reference giúp manifest có thể được review và version hóa mà không chứa giá trị bí mật. Tuy nhiên, chỉ dùng reference không tự động bảo vệ secret: runtime identity, authorization, đường truyền, cache và log vẫn phải được kiểm soát.

## Phân biệt configuration, secret và certificate

Các loại dữ liệu này có vòng đời và yêu cầu bảo vệ khác nhau.

| Loại | Ví dụ | Đặc điểm |
|---|---|---|
| Configuration | Log level, feature flag, endpoint không nhạy cảm | Có thể version hóa trong cấu hình ứng dụng |
| Secret | Password, API token, signing key, private key | Cần kiểm soát truy cập, phân phối và rotation |
| Certificate | Chứng chỉ TLS, certificate chain | Có thời hạn, issuer, subject, trust chain và quy trình gia hạn |
| Secret reference | Đường dẫn và version của secret | Là định danh để runtime lấy giá trị, không phải giá trị bí mật |

Certificate thường gồm phần công khai và phần private key. Certificate công khai có thể được phân phối rộng hơn, nhưng private key cần được bảo vệ như secret. Trust bundle chứa CA certificate có thể được quản lý như cấu hình tin cậy; private key của workload phải có policy riêng.

Không nên đặt mọi giá trị nhạy cảm vào cùng một nhóm chung mà không có phân loại. Secret database production, token đọc artifact và private key ký release có phạm vi tác động khác nhau, vì vậy cần policy và owner phù hợp.

## Kiến trúc tích hợp secret store trong IDP

Một kiến trúc thường có các thành phần:

- **Developer portal/CLI:** cho phép chọn secret đã được cấp quyền hoặc khai báo yêu cầu binding.
- **Self-service API:** xác thực caller, kiểm tra owner và tạo operation.
- **Policy engine:** quyết định workload nào được đọc secret nào trong environment nào.
- **Secret store:** lưu secret, version, metadata và policy truy cập.
- **KMS/HSM:** bảo vệ encryption key hoặc private key theo mô hình triển khai.
- **Workload identity provider:** cấp danh tính ngắn hạn cho workload.
- **Runtime agent, CSI driver hoặc secret broker:** lấy và phân phối secret cho process.
- **Audit pipeline:** ghi nhận ai hoặc workload nào đã yêu cầu truy cập.
- **Service catalog:** liên kết workload, owner, secret reference và trạng thái binding.

Luồng điển hình:

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as Portal / Self-service API
    participant Policy as Policy engine
    participant Store as Secret store
    participant IdP as Workload identity
    participant Agent as Runtime agent
    participant App as Application

    Dev->>IDP: Declare secret reference
    IDP->>Policy: Validate owner, environment and scope
    Policy-->>IDP: Binding allowed
    IDP->>App: Publish workload configuration
    App->>Agent: Start with workload identity
    Agent->>IdP: Obtain short-lived identity token
    IdP-->>Agent: Signed workload identity
    Agent->>Store: Read authorized secret version
    Store->>Policy: Evaluate workload access
    Policy-->>Store: Allow
    Store-->>Agent: Secret value
    Agent->>App: Mount or deliver secret
~~~

Developer không cần biết credential quản trị của secret store. Runtime identity chứng minh workload là ai; policy xác định workload được đọc secret nào; secret store trả về giá trị qua kênh được bảo vệ. Mỗi thành phần chỉ nên có quyền tối thiểu cần cho vai trò của nó.

### Bảo vệ backend của secret store

Secret store cũng là một hệ thống trọng yếu và cần được bảo vệ như một production service:

- Dùng TLS cho kết nối giữa client, agent, broker và secret store; xác minh endpoint và trust chain.
- Mã hóa dữ liệu lưu trữ bằng envelope encryption: data encryption key bảo vệ secret, còn key-encryption key được quản lý qua KMS hoặc HSM.
- Giới hạn ai được dùng key để encrypt/decrypt; quyền quản trị key không đồng nghĩa với quyền đọc mọi secret.
- Xoay vòng key mã hóa theo policy và bảo đảm dữ liệu cũ vẫn có thể được giải mã trong thời gian chuyển đổi.
- Mã hóa backup, snapshot và replication; kiểm tra quyền khôi phục và lưu audit cho thao tác restore.
- Tách môi trường và tenant theo namespace, policy và khi cần cả key boundary.
- Giám sát availability, latency, failed authorization, unusual read volume và thay đổi policy.
- Giữ break-glass access có giới hạn, phê duyệt, cảnh báo và hậu kiểm.

Encryption at rest không thay thế authorization. Một operator hoặc workload có quyền gọi decrypt vẫn có thể đọc dữ liệu; vì vậy cần bảo vệ cả key usage, identity và audit path. Secret store cũng cần có kế hoạch availability: nếu backend tạm thời không truy cập được, workload phải biết có thể tiếp tục dùng cache hiện tại trong bao lâu, khi nào fail closed và thao tác nào cần dừng.

## Mô hình secret reference

Một reference nên định danh được secret và phạm vi sử dụng mà không nhúng giá trị. Tùy secret store, reference có thể chứa path, resource ID, mount, key name hoặc version.

Ví dụ manifest khái niệm:

~~~yaml
apiVersion: platform.example/v1
kind: Workload
metadata:
  name: orders-api
  owner: team-commerce
  environment: production
spec:
  identity:
    workloadIdentity: orders-api-production
  secrets:
    - name: database-password
      source:
        provider: central-secret-store
        path: teams/commerce/orders-api/database
        key: password
        version: current
      delivery:
        mode: file
        mountPath: /var/run/secrets/database
        fileName: password
        permissions: "0400"
~~~

Đây là manifest minh họa, không phải schema chuẩn. Contract thực tế cần quy định provider, namespace, key, version semantics, delivery mode, file permissions và policy. Trường version current có thể trỏ tới version mới nhất được phê duyệt; với release cần tái lập chính xác, có thể pin một version cụ thể.

### Reference cần có scope

Một secret path không nên chỉ là tên dễ đoán như database-password. Reference nên phản ánh owner, application, environment và mục đích, ví dụ:

~~~text
teams/commerce/orders-api/development/database
teams/commerce/orders-api/production/database
teams/commerce/orders-api/production/payment-provider
~~~

Quy ước này giúp quản lý quyền và audit. Tuy nhiên, path không phải cơ chế authorization. Secret store vẫn phải kiểm tra workload identity, policy và resource scope ở mỗi lần đọc.

### Stable reference và version pinning

Có hai cách tham chiếu phổ biến:

- **Stable reference:** workload trỏ tới một alias hoặc path ổn định; secret version có thể được rotation mà ứng dụng tiếp tục dùng cùng reference.
- **Pinned version:** workload chỉ định version cụ thể để kiểm soát chính xác giá trị được sử dụng.

Stable reference thuận tiện cho rotation tự động nhưng cần cơ chế refresh và quan sát version thực tế. Pinned version giúp tái lập deployment nhưng yêu cầu cập nhật manifest hoặc binding khi muốn chuyển sang version mới. Nền tảng cần công bố rõ semantics và không được âm thầm thay đổi version trong lúc một release cần tính tái lập.

## Xác thực workload với secret store

Ứng dụng không nên dùng một master token hoặc credential dài hạn được nhúng trong image để đọc mọi secret. Thay vào đó, workload cần có danh tính được xác minh bởi môi trường chạy.

Các lựa chọn thường gặp:

- Kubernetes service account token được liên kết với identity provider.
- Cloud workload identity hoặc managed identity.
- SPIFFE/SPIRE workload identity.
- Certificate ngắn hạn hoặc token exchange.
- Secret broker cấp credential ngắn hạn dựa trên workload identity.

Mô hình cụ thể phụ thuộc runtime, nhưng cần giữ các nguyên tắc:

1. Identity được gắn với workload và environment cụ thể.
2. Token có audience, issuer, thời hạn và subject rõ.
3. Secret store xác minh chữ ký hoặc trust chain.
4. Policy giới hạn secret path, key và hành động.
5. Credential có thời hạn ngắn và có thể thu hồi.
6. Workload không được tự khai một identity khác trong request.
7. Identity của development không được đọc secret production.

### Không nhầm identity của developer với identity của ứng dụng

Developer có thể được phép tạo binding hoặc yêu cầu quyền truy cập qua portal. Nhưng ứng dụng chạy trong production cần dùng workload identity riêng. Nếu ứng dụng dùng token cá nhân của developer, quyền có thể mất khi nhân sự rời tổ chức hoặc vượt quá phạm vi cần thiết.

IDP cần tách hai quyết định:

- Developer có quyền yêu cầu workload sử dụng một secret hay không?
- Workload đang chạy có quyền đọc secret đó tại thời điểm thực thi hay không?

Cả hai đều cần được kiểm tra. Việc developer tạo được binding không có nghĩa runtime được đọc mọi secret trong cùng team.

## Authorization và least privilege

Secret store cần kiểm tra quyền theo workload, secret, environment và operation. Một policy chỉ cấp quyền đọc đúng secret cụ thể sẽ giảm phạm vi ảnh hưởng nếu workload bị xâm phạm.

Các chiều policy có thể gồm:

- Principal/workload identity.
- Owner/team và service ID.
- Environment và runtime cluster.
- Secret path, key và version.
- Hành động: read, list metadata, rotate, write hoặc delete.
- Thời gian, network boundary và risk context.
- Mức phân loại dữ liệu.

Ví dụ policy khái niệm:

~~~yaml
policy:
  name: orders-api-production-secrets
  subject:
    workloadIdentity: orders-api-production
    environment: production
  resources:
    allow:
      - path: teams/commerce/orders-api/production/database
        keys:
          - username
          - password
      - path: teams/commerce/orders-api/production/payment-provider
        keys:
          - api-token
  actions:
    - read
  deny:
    - list-all
    - write
    - delete
~~~

Policy này chỉ minh họa ý tưởng. Secret store cần thực thi authorization ở phía server; không được chỉ dựa vào việc portal ẩn các path khác. Quyền list cũng cần cân nhắc riêng vì metadata và tên secret có thể tiết lộ thông tin nội bộ.

### Phân tách quyền đọc và quản trị

Một workload thường chỉ cần đọc secret đã được cấp. Nó không nên có quyền tạo, sửa, xóa hoặc cấp quyền cho secret. Những thao tác quản trị cần danh tính và vai trò riêng:

| Vai trò | Quyền phù hợp |
|---|---|
| Workload runtime | Đọc các secret đã bind trong phạm vi workload |
| Service owner | Yêu cầu binding, rotation hoặc thu hồi cho service mình sở hữu |
| Secret administrator | Tạo namespace, quản lý policy và backend |
| Security operator | Audit, điều tra và xử lý sự cố theo quyền được cấp |
| Platform controller | Tạo binding hoặc đồng bộ policy bằng identity giới hạn |
| Approver | Phê duyệt truy cập nhạy cảm hoặc ngoại lệ theo policy |

Không nên cấp quyền đọc mọi secret cho platform controller chỉ vì nó quản lý nhiều workload. Controller nên dùng delegation hoặc token có scope theo từng operation.

## Các cách phân phối secret tới ứng dụng

Secret có thể được phân phối theo nhiều cách. Không có một lựa chọn phù hợp cho mọi workload; cần cân nhắc khả năng reload, rủi ro lộ lọt, độ trễ và semantics của runtime.

| Phương thức | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| File mount/volume | Agent hoặc CSI mount secret thành file | Không đặt secret trong manifest; phù hợp private key và file config | Cần bảo vệ filesystem, permission và refresh |
| Environment variable | Runtime inject secret vào environment process | Dễ tích hợp với ứng dụng cũ | Có thể lộ qua process inspection, dump hoặc diagnostic |
| Sidecar/agent API | Ứng dụng đọc từ local endpoint được bảo vệ | Hỗ trợ refresh và cache | Tăng thành phần vận hành, cần xác thực local channel |
| SDK trực tiếp | Ứng dụng gọi secret store | Kiểm soát refresh và version trong code | Ứng dụng phụ thuộc SDK và phải xử lý auth/retry |
| Init container | Lấy secret trước khi ứng dụng khởi động | Đơn giản với secret tĩnh cho một lần chạy | Không tự refresh sau khi process đã chạy |
| Dynamic credential | Secret store cấp credential ngắn hạn | Giảm thời gian tồn tại của credential | Cần xử lý lease, renew và revoke |

### File mount

File mount thường phù hợp cho TLS private key, certificate, database password hoặc cấu hình mà ứng dụng có thể đọc từ file. Directory và file cần quyền truy cập tối thiểu; tránh mount vào path có thể được phục vụ công khai hoặc thu thập vào support bundle.

Khi secret được cập nhật, agent/CSI có thể cập nhật file hoặc tạo symlink sang version mới. Ứng dụng phải hỗ trợ reload hoặc được restart theo policy. Không phải mọi runtime đều bảo đảm file update là atomic theo cách ứng dụng mong đợi; cần kiểm tra semantics của driver và cách ứng dụng mở file.

### Environment variable

Environment variable dễ dùng nhưng có thể xuất hiện trong process inspection, crash dump, debug output hoặc child process. Nếu chọn cách này, chỉ inject cho process cần dùng, hạn chế quyền truy cập host/container, không bật debug dump chứa environment và không in toàn bộ environment vào log.

Environment variable thường chỉ được đọc lúc process khởi động. Rotation có thể yêu cầu restart workload hoặc tạo process mới. IDP cần phản ánh điều này trong operation plan.

### Agent hoặc sidecar

Agent có thể xác thực bằng workload identity, đọc secret theo policy, cache trong memory hoặc ghi ra volume được bảo vệ. Ứng dụng có thể nhận thông báo khi version thay đổi hoặc đọc qua local socket.

Agent không được trở thành một endpoint cho phép mọi process trong node đọc mọi secret. Local channel cần xác thực caller hoặc giới hạn bằng filesystem/socket permission, namespace và process boundary.

### SDK trực tiếp

Ứng dụng có thể gọi secret store thông qua SDK. Cách này cho phép chọn version, xử lý refresh và dynamic credentials theo logic ứng dụng. Tuy nhiên, mỗi service phải xử lý timeout, retry, cache, token refresh và lỗi permission. Nền tảng nên cung cấp thư viện chuẩn hoặc wrapper để giảm sự khác biệt.

## Không đưa secret vào các bề mặt dễ rò rỉ

Một secret có thể bị lộ dù secret store được cấu hình đúng nếu runtime hoặc pipeline ghi giá trị ra nơi không an toàn.

Các vị trí cần kiểm soát:

- Log ứng dụng, log agent và audit event.
- Trace attribute, span event và metric label.
- HTTP error body và exception message.
- Shell history, command line argument và process dump.
- CI output, test report và artifact.
- Debug endpoint, heap dump và crash dump.
- Temporary file, workspace và container layer.
- Backup hoặc snapshot không được mã hóa đúng.
- Portal response và browser cache.

Không nên log giá trị secret để debug. Log nên ghi secret reference ID, version, operation ID và mã lỗi, nhưng không ghi secret content. Redaction chỉ là lớp bảo vệ bổ sung; thiết kế tốt là không đưa secret vào log từ đầu.

Khi cần hỗ trợ sự cố, support bundle cần loại bỏ secret, token, private key và dữ liệu nhạy cảm trước khi tải lên hệ thống khác. Test fixture nên dùng giá trị giả lập, không dùng credential production.

## Rotation và cập nhật secret

Rotation thay giá trị secret theo lịch hoặc khi có sự kiện như nghi ngờ lộ lọt, nhân sự rời nhóm, thay provider hoặc yêu cầu compliance. Rotation không chỉ là ghi giá trị mới vào store; cần bảo đảm consumer chuyển sang version mới và credential cũ bị thu hồi đúng thời điểm.

Một quy trình rotation có thể gồm:

1. Tạo version mới hoặc yêu cầu provider cấp credential mới.
2. Cập nhật secret store và metadata version.
3. Xác minh workload identity vẫn có quyền đọc version mới.
4. Phân phối secret mới qua agent, mount, SDK hoặc restart.
5. Xác minh ứng dụng đã kết nối thành công bằng credential mới.
6. Theo dõi lỗi xác thực và hành vi của dependency.
7. Thu hồi credential cũ sau khi consumer đã chuyển.
8. Ghi audit và cập nhật trạng thái rotation.

### Overlap window

Với database hoặc API hỗ trợ hai credential cùng tồn tại, có thể tạo credential mới trước, chuyển consumer, sau đó thu hồi credential cũ. Khoảng thời gian overlap giúp giảm downtime.

Không phải provider nào cũng hỗ trợ overlap. Nếu chỉ có một password duy nhất, cần kế hoạch phối hợp giữa đổi password và cập nhật consumer, có thể cần maintenance window hoặc credential broker.

### Rotation không đồng nghĩa với refresh

Secret store có thể đã có version mới nhưng process vẫn giữ giá trị cũ trong memory. Cần phân biệt:

- Secret đã được cập nhật trong store.
- Agent đã nhận version mới.
- File hoặc endpoint đã hiển thị version mới.
- Ứng dụng đã reload và dùng version mới.
- Credential cũ đã bị revoke.

Portal nên hiển thị trạng thái theo từng bước thay vì báo Rotated ngay khi write thành công.

### Dynamic secrets và lease

Một số secret store có thể tạo credential động theo yêu cầu, ví dụ database user có TTL hoặc cloud credential ngắn hạn. Khi đó, secret có lease:

- Thời hạn hết hiệu lực.
- Có thể renew trong giới hạn.
- Có thể revoke trước thời hạn.
- Có lease ID để theo dõi.
- Consumer cần xử lý refresh trước expiry.

Ứng dụng phải có cơ chế cập nhật credential khi lease được gia hạn hoặc thay mới. Nếu credential hết hạn mà pool connection vẫn giữ kết nối cũ, hành vi có thể khác tùy driver; cần kiểm thử kết nối mới và kết nối đang tồn tại.

## Quản lý certificate và private key

Certificate là một phần quan trọng của danh mục secret. IDP có thể tích hợp certificate authority hoặc service cấp certificate để workload có TLS identity, mTLS và mã hóa kết nối.

Một certificate lifecycle thường gồm:

1. Workload khai báo identity, DNS name hoặc service principal cần chứng chỉ.
2. Policy xác minh owner, namespace và SAN được phép.
3. CA cấp certificate và private key hoặc workload tạo key tại nơi an toàn.
4. Runtime nhận certificate chain và key qua kênh bảo vệ.
5. Agent theo dõi thời hạn và yêu cầu gia hạn trước khi hết hạn.
6. Ứng dụng reload certificate hoặc rollout theo policy.
7. Certificate cũ được thu hồi hoặc hết hạn theo quy định.

Private key nên được tạo và giữ trong HSM hoặc KMS khi yêu cầu bảo vệ cao; không nhất thiết phải xuất key ra file nếu runtime có thể ký hoặc giải mã qua API. Nếu key phải được mount, quyền file cần giới hạn và không được đóng gói vào image.

Các trường cần theo dõi gồm issuer, subject, SAN, serial number, notBefore, notAfter, chain status, key algorithm và owner. Cảnh báo nên được tạo trước expiry đủ lâu để xử lý lỗi gia hạn hoặc trust chain.

## Xử lý sự cố và thu hồi khẩn cấp

Khi nghi ngờ secret bị lộ, cần thu hẹp thời gian phơi nhiễm và phạm vi ảnh hưởng. Chỉ xóa secret khỏi repository hiện tại là chưa đủ vì giá trị có thể còn trong Git history, image, cache, log hoặc backup.

Một quy trình incident response có thể gồm:

- Xác định secret, owner, provider và workload đang sử dụng.
- Thu hồi hoặc disable credential bị ảnh hưởng theo mức độ khẩn cấp.
- Cấp secret mới và cập nhật binding.
- Xác minh workload đã chuyển sang credential mới.
- Kiểm tra audit và log truy cập để xác định phạm vi sử dụng.
- Tìm bản sao trong repository, pipeline, image, log và backup.
- Xóa hoặc làm mất hiệu lực các bản sao theo quy trình.
- Kiểm tra các credential liên quan có dùng chung giá trị hay không.
- Ghi nhận incident, thời gian phát hiện, thời gian revoke và thời gian khôi phục.

Không nên chờ hết quy trình điều tra mới revoke credential đang bị lộ. Nhưng thu hồi ngay có thể làm gián đoạn workload; cần ưu tiên mức độ rủi ro, khả năng cấp credential thay thế và kế hoạch chuyển đổi.

## Audit, inventory và quản trị vòng đời

Secret store cần ghi nhận hoạt động mà không ghi giá trị secret. Audit event có thể bao gồm:

- Principal hoặc workload identity.
- Secret reference, path và version.
- Hành động read, write, rotate, revoke hoặc delete.
- Thời gian, nguồn request và environment.
- Policy decision và reason code.
- Operation ID, correlation ID và kết quả.
- Người yêu cầu, người phê duyệt và owner.

Inventory cần giúp trả lời secret nào còn được sử dụng, workload nào đang bind, ai là owner, version nào đang được tiêu thụ và khi nào rotation tiếp theo đến hạn.

Secret không còn binding có thể được đánh dấu orphaned để owner xem xét. Không nên tự động xóa ngay khi không thấy truy cập trong một khoảng thời gian ngắn; scheduled job, disaster recovery hoặc workload theo mùa có thể chỉ dùng secret định kỳ. Retention và deletion phải theo policy và có xác nhận phù hợp.

## Tích hợp self-service vào IDP

Một workflow self-service có thể cho developer chọn một secret reference đã được cấp hoặc yêu cầu binding mới.

Quy trình đề xuất:

1. Developer chọn workload và environment trong portal.
2. Developer chọn secret reference từ catalog được phép hoặc khai báo nhu cầu mới.
3. IDP xác minh service owner, data classification và quyền của caller.
4. Policy engine đánh giá workload có được truy cập secret path/key đó không.
5. Nếu cần, approver duyệt quyền hoặc ngoại lệ có thời hạn.
6. IDP tạo binding và cấu hình workload identity.
7. Runtime agent hoặc SDK lấy secret từ store khi workload khởi động.
8. Health check xác minh ứng dụng đã kết nối thành công.
9. Catalog lưu binding metadata, version state, owner và audit reference.

Các API minh họa:

| Method | Endpoint | Mục đích |
|---|---|---|
| GET | /v1/secret-references | Liệt kê reference caller được phép xem |
| POST | /v1/workloads/{id}/secret-bindings | Yêu cầu binding |
| GET | /v1/secret-bindings/{id} | Xem trạng thái binding |
| POST | /v1/secret-bindings/{id}/rotate | Yêu cầu rotation |
| DELETE | /v1/secret-bindings/{id} | Thu hồi binding |
| GET | /v1/operations/{id} | Theo dõi operation bất đồng bộ |

API không nên trả secret value trong response của portal. Portal chỉ cần hiển thị reference, owner, version state, delivery mode và trạng thái binding. Secret value chỉ được cung cấp cho workload runtime qua kênh đã xác thực.

## Ví dụ: kết nối orders-api với PostgreSQL

Giả sử orders-api chạy trong production và cần password để kết nối database. Developer tạo manifest tham chiếu đến secret đã được quản lý.

~~~yaml
apiVersion: platform.example/v1
kind: Workload
metadata:
  name: orders-api
  owner: team-commerce
  environment: production
spec:
  identity:
    workloadIdentity: orders-api-production
  secretBindings:
    - name: orders-database
      reference: teams/commerce/orders-api/production/database
      key: password
      version: current
      delivery:
        mode: file
        path: /var/run/secrets/orders-db/password
        permissions: "0400"
~~~

Luồng vận hành:

1. Pipeline gửi manifest và artifact digest đến IDP.
2. API xác minh owner, environment và caller.
3. Policy kiểm tra workload identity chỉ được đọc secret database của orders-api production.
4. Controller tạo binding và cấu hình runtime agent.
5. Khi workload khởi động, agent lấy token workload identity ngắn hạn.
6. Agent dùng token để đọc secret version được phép.
7. Secret được mount vào file với quyền chỉ process cần thiết đọc được.
8. Ứng dụng đọc password và kết nối database.
9. Khi rotation tạo version mới, agent cập nhật file; ứng dụng reload hoặc được restart rolling.
10. Sau khi kết nối bằng version mới được xác minh, credential cũ bị revoke.

~~~mermaid
flowchart TD
    A["Developer declares secret reference"] --> B["IDP validates owner and environment"]
    B --> C["Policy authorizes workload binding"]
    C --> D["Runtime identity is issued"]
    D --> E["Agent reads authorized secret version"]
    E --> F["Secret delivered through protected file"]
    F --> G["Application connects to database"]
    G --> H["Rotation publishes new version"]
    H --> I["Agent refreshes delivery"]
    I --> J["Application reloads and verifies"]
    J --> K["Old credential is revoked"]
~~~

Manifest không chứa password. Nếu developer đổi workload sang environment development, policy cần chặn reference production dù tên secret có thể được biết. Nếu một workload khác cố dùng reference này, secret store phải từ chối vì identity không khớp.

## Kiểm thử tích hợp và vận hành

Tích hợp secret store cần kiểm thử cả đường đi thành công lẫn các tình huống bị từ chối hoặc gián đoạn.

| Kịch bản | Điều cần xác minh |
|---|---|
| Workload hợp lệ đọc secret đã bind | Chỉ đọc đúng path/key/version được cấp |
| Workload khác đọc secret production | Bị từ chối ở secret store |
| Developer không có quyền tạo binding | API từ chối và ghi audit |
| Secret reference sai hoặc không tồn tại | Operation báo lỗi có thể hành động |
| Secret store tạm thời không khả dụng | Workload xử lý timeout và retry theo policy |
| Token hết hạn | Agent refresh identity an toàn |
| Secret rotation | Workload nhận version mới và xác minh ứng dụng đã reload |
| Credential cũ bị revoke | Kết nối mới dùng credential mới; credential cũ không còn được chấp nhận |
| Agent restart | Secret được lấy lại theo identity và policy |
| Log/trace/debug | Không có secret value hoặc token bị ghi ra |
| Environment mismatch | Workload development không đọc được secret production |
| Certificate gần hết hạn | Gia hạn và reload diễn ra trước expiry |
| Binding bị thu hồi | Runtime mất quyền truy cập theo thời gian mục tiêu |
| Secret không còn consumer | Inventory đánh dấu để owner xử lý theo retention |

Cần có fault injection cho timeout, DNS lỗi, token service gián đoạn và secret version thay đổi trong lúc workload đang chạy. Kiểm thử không chỉ xác nhận agent nhận được secret mà còn xác nhận ứng dụng dùng đúng version và không bị gián đoạn ngoài mục tiêu.

## Những sai lầm thường gặp

- **Đặt secret trong source code hoặc manifest:** giá trị có thể đi vào Git, review và lịch sử thay đổi.
- **Lưu secret trong image:** image được sao chép đến nhiều registry, node và môi trường.
- **Dùng một credential cho nhiều workload:** khó thu hồi độc lập và tăng blast radius.
- **Dùng token dài hạn trong workload:** token có thể tồn tại lâu sau khi workload hoặc quyền đã thay đổi.
- **Chỉ kiểm tra quyền ở portal:** API hoặc secret store vẫn có thể bị gọi trực tiếp.
- **Cho workload list hoặc đọc toàn bộ namespace:** vượt quá nhu cầu thực tế.
- **Ghi secret vào log để debug:** tạo thêm bản sao khó kiểm soát.
- **Không phân biệt store version với version ứng dụng đang dùng:** rotation có thể được coi là xong dù process vẫn giữ credential cũ.
- **Thu hồi credential cũ quá sớm:** consumer chưa chuyển xong và bị gián đoạn.
- **Giữ credential cũ quá lâu:** tăng thời gian phơi nhiễm sau rotation.
- **Coi file mount tự động cập nhật là ứng dụng đã reload:** process có thể vẫn giữ giá trị cũ trong memory.
- **Không có owner cho secret:** secret tồn tại nhưng không ai chịu trách nhiệm rotation hoặc xóa.
- **Không theo dõi certificate expiry:** TLS handshake có thể thất bại khi certificate hết hạn.
- **Dùng backup thay cho rotation:** bản backup vẫn có thể chứa credential đã bị lộ.
- **Tự động xóa secret chỉ vì không thấy truy cập gần đây:** có thể phá scheduled job hoặc disaster recovery.

## Checklist thiết kế secret integration

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Classification | Configuration, secret, certificate và private key đã được phân loại chưa? |
| Reference | Manifest chỉ lưu reference, không chứa secret value chứ? |
| Identity | Workload có identity riêng, ngắn hạn và gắn với environment không? |
| Authorization | Policy có giới hạn theo workload, path, key, version và action không? |
| Delivery | File, environment, agent hay SDK phù hợp với runtime và rủi ro không? |
| Exposure | Log, trace, dump, image và support bundle có được bảo vệ không? |
| Version | Stable reference và pinned version có semantics rõ không? |
| Rotation | Có quy trình tạo version mới, refresh, verify và revoke không? |
| Dynamic credential | Lease, renew và revoke có được xử lý trước expiry không? |
| Certificate | Issuer, SAN, chain, private key và expiry có được theo dõi không? |
| Recovery | Có cách xử lý secret store outage và credential compromise không? |
| Audit | Có ghi principal, reference, version, action, policy decision và owner không? |
| Inventory | Có biết secret nào còn được dùng và consumer nào đang bind không? |
| Lifecycle | Binding, orphaned secret, retention và deletion có được quản lý không? |
| Testing | Có kiểm thử access denied, rotation, revocation và secret leakage không? |

## Kết luận

Tích hợp secret store giúp IDP cung cấp bí mật cho ứng dụng theo một hợp đồng thống nhất. Developer khai báo secret reference trong workload; workload identity xác thực runtime; policy giới hạn đúng path, key và version; agent, CSI hoặc SDK phân phối giá trị qua kênh phù hợp. Secret value không cần xuất hiện trong source code, manifest hoặc portal response.

Đội platform engineering cần quản lý toàn bộ vòng đời từ tạo reference và binding, cấp quyền, phân phối, rotation, gia hạn certificate đến thu hồi và xóa. Khi version thực tế được quan sát, audit không chứa giá trị bí mật, workload có identity riêng và ứng dụng xác minh đã chuyển sang credential mới, nền tảng giảm rủi ro lộ lọt mà vẫn giữ trải nghiệm self-service thuận tiện.

