# Tài sản thông tin xác thực (Credential asset)

Tài sản thông tin xác thực (credential asset) là dữ liệu, khóa hoặc vật mang tin cậy được dùng để chứng minh danh tính, thiết lập phiên, ký thông điệp hoặc cho phép một chủ thể truy cập tài nguyên. Ví dụ gồm mật khẩu, khóa API, access token, refresh token, khóa SSH, khóa riêng của chứng chỉ TLS, client secret, khóa ký và thông tin đăng nhập cơ sở dữ liệu.

Một credential có thể chỉ cấp quyền đọc một API, nhưng cũng có thể cho phép quản trị toàn bộ tài khoản cloud, phát hành phần mềm hoặc giải mã dữ liệu. Vì vậy, cần quản lý credential như tài sản có chủ sở hữu, phạm vi sử dụng, vòng đời, mức độ nhạy cảm và quy trình xử lý sự cố. Không thể bảo vệ credential chỉ bằng cách lưu nó trong một kho bí mật; nhóm còn phải biết credential thuộc về ai, được dùng ở đâu, cấp quyền gì, ai có thể truy cập và cách thu hồi khi không còn cần thiết.

Bài học này tập trung vào cách nhận diện và kiểm kê credential asset, xác định chủ sở hữu và người quản lý, đánh giá mức độ rủi ro, liên kết credential với danh tính và tài nguyên, lưu trữ và phân phối an toàn, quản lý vòng đời, xoay vòng, thu hồi, giám sát và ứng phó khi credential bị lộ.

## 1. Credential asset là gì?

**Credential** là bằng chứng hoặc vật mang thông tin xác thực mà một hệ thống dùng để xác minh chủ thể hoặc cấp quyền truy cập. **Credential asset** là credential cùng các thuộc tính quản lý cần thiết để kiểm soát việc tạo, sử dụng, bảo vệ, thay thế và thu hồi nó.

Credential có thể đại diện cho:

- Một người dùng đăng nhập vào ứng dụng.
- Một dịch vụ gọi API của dịch vụ khác.
- Một workload truy cập cơ sở dữ liệu hoặc kho lưu trữ.
- Một quản trị viên truy cập máy chủ hoặc cloud control plane.
- Một hệ thống ký artifact, chứng chỉ hoặc thông điệp.
- Một nhà cung cấp tích hợp với nền tảng của tổ chức.

Một credential có thể là bí mật, chẳng hạn mật khẩu hoặc private key; cũng có thể là token có thời hạn, mã khôi phục, chứng chỉ hoặc một yếu tố phần cứng. Có loại credential được dùng trực tiếp, có loại được dùng để phát hành credential khác. Ví dụ, một khóa ký có thể ký token; token đó lại được dùng để truy cập API.

Cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Danh tính (identity) | Chủ thể được hệ thống nhận diện | Người dùng, service account, workload |
| Credential | Bằng chứng dùng để xác thực hoặc thiết lập quyền truy cập | Mật khẩu, token, private key, passkey |
| Quyền (permission) | Hành động chủ thể được phép thực hiện | Đọc object, triển khai workload, sửa policy |
| Phiên (session) | Trạng thái truy cập được thiết lập sau xác thực | Cookie phiên, session token |
| Credential asset | Đối tượng được quản lý với chủ sở hữu, phạm vi, vị trí, vòng đời và trạng thái | API key của dịch vụ báo cáo, do nhóm Data Platform quản lý |

Một chuỗi xác thực thường liên kết nhiều đối tượng: danh tính được xác minh bằng credential, sau đó hệ thống tạo phiên hoặc token, rồi token được dùng để thực hiện hành động theo quyền. Khi quản lý tài sản, cần ghi nhận quan hệ này để biết một credential bị lộ có thể ảnh hưởng tới những phiên, dịch vụ và tài nguyên nào.

Không nên coi mọi chuỗi ký tự giống bí mật là một credential độc lập. Một mã định danh công khai, tên người dùng hoặc certificate public key thường không đủ để xác thực nếu đứng riêng. Tuy vậy, metadata của chứng chỉ, khóa công khai và cặp khóa vẫn có thể là tài sản cần theo dõi vì chúng giúp xác minh danh tính, thời hạn và quan hệ tin cậy.

## 2. Các loại credential cần kiểm kê

Credential xuất hiện trong nhiều lớp của hệ thống. Kiểm kê cần bao gồm tài khoản con người, workload, nền tảng, nhà cung cấp và quy trình phát hành.

| Nhóm | Ví dụ | Tác động nếu bị lộ hoặc lạm dụng |
|---|---|---|
| Mật khẩu và yếu tố khôi phục | Mật khẩu, recovery code, MFA seed, mã dự phòng | Chiếm tài khoản hoặc vượt qua khôi phục danh tính |
| Khóa và token API | API key, bearer token, personal access token | Gọi API trong phạm vi quyền được cấp |
| OAuth/OIDC | Client secret, refresh token, access token | Mạo danh client hoặc duy trì quyền truy cập |
| Credential cơ sở dữ liệu | Database password, connection credential | Đọc, sửa hoặc xóa dữ liệu |
| Khóa truy cập hạ tầng | Cloud access key, SSH private key, RDP credential | Quản trị cloud hoặc truy cập máy chủ |
| Credential workload | Service account key, workload token, managed identity binding | Cho phép dịch vụ gọi tài nguyên khác |
| Chứng chỉ và khóa riêng | TLS private key, client certificate, certificate authority key | Giả mạo endpoint, thiết lập kết nối hoặc cấp chứng chỉ |
| Khóa ký | Code-signing key, artifact signing key, JWT signing key | Ký mã, token hoặc thông điệp giả mạo |
| Secret tích hợp | Webhook signing secret, SMTP credential, vendor API key | Giả mạo sự kiện hoặc truy cập hệ thống đối tác |
| Phiên truy cập | Session cookie, refresh token, device token | Duy trì phiên của người dùng hoặc thiết bị |

Một số điểm cần chú ý:

- **Credential của con người:** mật khẩu và yếu tố khôi phục gắn với tài khoản cá nhân; việc dùng chung làm mất khả năng quy trách nhiệm.
- **Credential máy:** thường được lưu trong cấu hình, pipeline, biến môi trường hoặc secret manager; cần có workload owner và phạm vi quyền rõ ràng.
- **Credential có quyền ký:** private key ký có thể tạo ra nội dung được hệ thống khác tin cậy. Quyền ký đôi khi có tác động lớn hơn quyền đọc dữ liệu.
- **Credential của nhà cung cấp:** có thể nằm ngoài hạ tầng do tổ chức quản trị nhưng vẫn cấp quyền vào dữ liệu hoặc dịch vụ nội bộ.
- **Credential tạm thời:** có thời hạn ngắn nhưng vẫn có thể bị lạm dụng trong thời gian còn hiệu lực. Không bỏ qua việc giám sát token và session chỉ vì chúng tự hết hạn.

## 3. Xác định phạm vi kiểm kê

Bắt đầu từ danh tính và tài sản cần bảo vệ, sau đó lần theo cách chúng xác thực với nhau. Một ứng dụng có thể có credential trong frontend, backend, worker, database, cloud, CI/CD, hệ thống giám sát và các tích hợp. Kiểm kê chỉ repository hoặc chỉ secret manager sẽ bỏ sót nhiều đường sử dụng.

### 3.1. Xác định chủ thể và hệ thống

Lập danh sách:

- Người dùng, quản trị viên, nhà thầu và tài khoản hỗ trợ.
- Service account, workload identity, robot account và job nền.
- Ứng dụng, API, database, cluster, máy chủ và kho dữ liệu.
- Repository, build runner, pipeline, registry và hệ thống ký artifact.
- IdP, hệ thống MFA, PAM, secret manager, KMS và HSM.
- Nhà cung cấp SaaS, đối tác API và dịch vụ bên ngoài.
- Quy trình backup, khôi phục, phát hành và xử lý sự cố.

Với từng chủ thể, xác định nó cần credential để truy cập tài sản nào và vì mục đích gì. Với từng tài sản, xác định các credential có thể mở đường truy cập vào nó.

### 3.2. Nguồn phát hiện

Kết hợp nhiều nguồn để tìm credential đã cấp và credential có thể đang tồn tại:

| Nguồn | Dấu hiệu cần rà soát |
|---|---|
| IdP và IAM | Tài khoản, key, token, app registration, service principal và phương thức xác thực |
| Secret manager | Secret đang hoạt động, phiên bản cũ, owner, policy và lịch xoay vòng |
| Cloud inventory | Access key, role, workload identity, certificate và quyền liên tài khoản |
| Repository | Secret vô tình được commit, file cấu hình, lịch sử commit và mẫu credential |
| CI/CD | Pipeline variable, runner secret, deploy key, token và log build |
| Container và artifact | Secret trong image layer, manifest, package hoặc artifact |
| Runtime và cấu hình | Biến môi trường, file cấu hình, mounted secret và connection string |
| Hệ thống máy chủ | SSH key, local account, scheduled task và credential lưu trong agent |
| Database | User, password, certificate, connection pool và quyền của ứng dụng |
| SaaS và tích hợp | API key, OAuth grant, webhook secret và tài khoản nhà cung cấp |
| PKI và KMS | Certificate, private key, key alias, key usage, expiry và quyền sử dụng |
| Log và hệ thống phát hiện | Dấu hiệu credential bị in ra, truy cập bất thường hoặc sử dụng sau khi thay thế |

Khi tìm kiếm credential, tránh in giá trị bí mật ra terminal, báo cáo hoặc ticket. Công cụ phát hiện nên trả về loại phát hiện, vị trí, fingerprint đã che một phần và đường dẫn xử lý. Nếu phát hiện một secret trong repository, không sao chép nó sang nơi khác để "xác minh"; bảo toàn bằng chứng tối thiểu và xử lý theo quy trình lộ lọt credential.

Chỉ quét hệ thống, repository, tài khoản và môi trường mà nhóm có quyền kiểm tra. Việc tìm credential trong hệ thống của nhà cung cấp hoặc tổ chức khác cần có phạm vi và cho phép phù hợp.

### 3.3. Xác định ranh giới sở hữu

Một credential có thể được tạo bởi một nhóm, lưu trong nền tảng do nhóm khác quản lý và được workload của nhóm thứ ba sử dụng. Vì vậy, phải phân biệt các vai trò:

- **Chủ sở hữu nghiệp vụ (business owner):** chịu trách nhiệm về mục đích, nhu cầu và mức rủi ro chấp nhận được.
- **Chủ sở hữu kỹ thuật (technical owner):** chịu trách nhiệm về hệ thống hoặc workload sử dụng credential.
- **Người quản lý (custodian):** vận hành kho lưu trữ, phát hành, xoay vòng và thu hồi credential.
- **Người phê duyệt:** cho phép tạo hoặc mở rộng credential theo chính sách.
- **Người sử dụng:** con người hoặc workload thực sự tiêu thụ credential.
- **Đầu mối an ninh:** giám sát, tư vấn kiểm soát và phối hợp xử lý sự cố.

Một cá nhân có thể đảm nhiệm nhiều vai trò trong hệ thống nhỏ, nhưng trách nhiệm phải được ghi rõ. Với credential có quyền cao, nên tách người yêu cầu, người phê duyệt và người vận hành khi điều kiện cho phép.

## 4. Lập sổ đăng ký credential asset

Sổ đăng ký là nguồn thông tin để biết credential nào tồn tại, ai chịu trách nhiệm, nó được dùng ở đâu và cần làm gì khi thay đổi. Sổ đăng ký không phải nơi lưu giá trị secret. Giá trị thực phải nằm trong hệ thống lưu trữ được bảo vệ; sổ chỉ giữ metadata và tham chiếu.

### 4.1. Trường thông tin đề xuất

| Trường | Mục đích |
|---|---|
| Asset ID | Định danh duy nhất, không chứa giá trị secret |
| Tên và loại | Tên dễ hiểu, loại credential |
| Principal | Người dùng, service account, client hoặc workload sở hữu danh tính |
| Owner | Nhóm chịu trách nhiệm về mục đích và rủi ro |
| Custodian | Nhóm quản lý phát hành, lưu trữ và vòng đời |
| Consumer | Ứng dụng, job, thiết bị hoặc dịch vụ sử dụng |
| Target | API, database, cloud account hoặc hệ thống đích |
| Environment | Development, staging, production hoặc môi trường khác |
| Scope và permission | API scope, role, resource và hành động được phép |
| Secret location | Tham chiếu tới vault, KMS, HSM hoặc hệ thống quản lý |
| Issuer | Hệ thống hoặc nhà cung cấp đã phát hành credential |
| Created / expiry | Ngày tạo và thời điểm hết hạn |
| Last used | Lần sử dụng gần nhất nếu nguồn dữ liệu hỗ trợ |
| Rotation policy | Chu kỳ, điều kiện và quy trình thay thế |
| Revocation method | Cách vô hiệu hóa credential và phiên liên quan |
| Dependencies | Credential hoặc hệ thống khác cần để sử dụng hoặc thay thế |
| Classification | Mức độ nhạy cảm và tác động nếu bị lộ |
| Status | Requested, active, suspended, revoked, expired hoặc retired |
| Evidence | Nguồn xác minh và thời điểm kiểm tra gần nhất |

Không phải mọi loại credential đều có đầy đủ mọi trường. Nếu nền tảng không cung cấp thông tin lần sử dụng gần nhất, ghi rõ "không có dữ liệu" thay vì suy ra rằng credential không được dùng. Nếu không thể xác định owner, đánh dấu là khoảng trống cần xử lý và đặt thời hạn tìm chủ sở hữu.

### 4.2. Ví dụ bản ghi không chứa secret

~~~yaml
asset_id: CRED-PROD-ORDER-API-01
name: Order service partner API credential
type: api_key
principal: workload/order-service
owner: team-commerce
custodian: team-platform
consumer:
  - order-service-production
target:
  - partner-order-api
environment: production
scope:
  - orders.read
  - orders.submit
secret_location: vault://production/commerce/order-partner-api
issuer: partner-credential-portal
created_at: "2026-10-01"
expires_at: "2026-12-01"
rotation_policy: rotate_on_expiry_or_exposure
revocation_method: partner-console-and-api
classification: restricted
status: active
last_verified: "2026-11-15"
~~~

Đây là dữ liệu minh họa. Đường dẫn vault chỉ là tham chiếu giả định; không ghi token, mật khẩu hoặc private key thật vào bản ghi. Trong môi trường thực tế, dùng mã định danh tài sản và tham chiếu có thể phân giải theo quyền phù hợp.

### 4.3. Tránh trùng lặp và bản ghi lỗi thời

Một credential có thể xuất hiện trong nhiều hệ thống: vault, CI/CD, cấu hình workload và sổ tài sản. Hãy dùng một Asset ID nhất quán để liên kết các biểu diễn đó. Phân biệt một credential với các bản sao được phân phối tới nhiều consumer; mỗi bản sao cần được kiểm soát nhưng không nên bị hiểu nhầm là một credential mới nếu cùng dùng một giá trị và quyền.

Khi credential được thay thế, giữ metadata về phiên bản cũ và trạng thái thu hồi để phục vụ điều tra, nhưng không giữ lại giá trị secret cũ trong sổ đăng ký. Bản ghi ở trạng thái retired phải cho biết lý do, thời điểm và bằng chứng đã thu hồi.

## 5. Đánh giá mức độ nhạy cảm và rủi ro

Không phải credential nào cũng có tác động như nhau. Một API key chỉ đọc dữ liệu thử nghiệm có thể có rủi ro thấp hơn khóa ký artifact hoặc tài khoản quản trị cloud. Cần đánh giá theo quyền thực tế và các đường đi mà credential mở ra.

Các yếu tố đánh giá:

1. **Mức đặc quyền:** credential có quyền người dùng, quản trị, triển khai, ký hay cấp quyền khác?
2. **Phạm vi tài nguyên:** nó truy cập một đối tượng, một tenant, một project hay toàn bộ tổ chức?
3. **Độ nhạy cảm dữ liệu:** dữ liệu đích có chứa thông tin cá nhân, tài chính, bí mật kinh doanh hoặc secret khác không?
4. **Khả năng lan rộng:** credential có thể tạo credential mới, sửa trust policy hoặc truy cập hệ thống khác không?
5. **Thời hạn:** credential tồn tại bao lâu, token có thể được gia hạn không?
6. **Mức phơi lộ:** credential nằm trong vault, runtime, repository, image, log hay thiết bị người dùng?
7. **Khả năng phát hiện:** có log, cảnh báo và dữ liệu để nhận biết sử dụng bất thường không?
8. **Khả năng thu hồi:** có thể vô hiệu hóa ngay không, hay phụ thuộc nhà cung cấp hoặc chu kỳ chứng chỉ?
9. **Tính phụ thuộc:** nhiều dịch vụ có dùng chung một credential không?
10. **Khả năng khôi phục:** có thể phát hành credential thay thế mà không gây gián đoạn lớn không?

Có thể phân nhóm để xác định kiểm soát tối thiểu:

| Mức | Đặc điểm | Kiểm soát gợi ý |
|---|---|---|
| Thấp | Phạm vi hẹp, môi trường thử nghiệm, dữ liệu không nhạy cảm | Owner rõ ràng, lưu trữ có kiểm soát, hạn dùng |
| Trung bình | Truy cập dịch vụ nội bộ hoặc dữ liệu nghiệp vụ giới hạn | Vault, quyền tối thiểu, xoay vòng, audit |
| Cao | Production, dữ liệu nhạy cảm, quyền ghi hoặc truy cập nhiều tài nguyên | Vault có kiểm soát chặt, JIT hoặc credential ngắn hạn, phê duyệt và cảnh báo |
| Rất cao | Quản trị diện rộng, ký, cấp quyền, root, khóa CA hoặc khóa mã hóa trọng yếu | HSM hoặc cơ chế bảo vệ tương đương khi phù hợp, dual control, giám sát độc lập, quy trình khẩn cấp và diễn tập thu hồi |

Đây là phân loại định hướng; tổ chức cần điều chỉnh theo mô hình đe dọa và chính sách nội bộ. Một credential có quyền thấp nhưng được dùng ở hàng trăm workload có thể tạo tác động tổng hợp lớn. Ngược lại, credential có quyền cao nhưng bị giới hạn bằng thời gian, điều kiện và tài nguyên có thể có phạm vi ảnh hưởng nhỏ hơn.

## 6. Mô hình hóa quan hệ giữa credential và tài sản

Để hiểu credential mở ra đường truy cập nào, mô hình hóa quan hệ thay vì chỉ giữ danh sách phẳng.

Một đồ thị credential có thể gồm:

- **Principal:** người dùng, service account hoặc workload.
- **Credential:** khóa, token, certificate hoặc mật khẩu.
- **Consumer:** ứng dụng, pipeline, thiết bị hoặc job sử dụng credential.
- **Target:** API, database, cloud resource hoặc nhà cung cấp.
- **Permission:** hành động được phép.
- **Trust relationship:** cơ chế tin cậy hoặc liên kết danh tính.
- **Owner:** nhóm chịu trách nhiệm.
- **Storage:** vị trí lưu và cơ chế phân phối.

Ví dụ:

~~~mermaid
flowchart LR
    OWNER[Nhóm Commerce] -->|Sở hữu| PRINCIPAL[Workload identity: order-service]
    PRINCIPAL -->|Sử dụng| CRED[API credential]
    CRED -->|Được lưu tại| VAULT[Secret manager]
    VAULT -->|Cấp cho| APP[Order service production]
    APP -->|Gọi với scope orders.read| API[Partner Order API]
    API -->|Trả dữ liệu| APP
    CUST[Nhóm Platform] -->|Quản lý vault và rotation| VAULT
    SEC[Nhóm Security] -->|Giám sát phát hiện| LOG[Audit log]
    VAULT -->|Ghi sự kiện| LOG
    API -->|Ghi nhận lần dùng| LOG
~~~

Khi credential bị lộ, đồ thị cho biết consumer nào cần cập nhật, target nào cần kiểm tra log, owner nào cần tham gia và credential hoặc phiên nào cần thu hồi. Khi một service account bị xóa, đồ thị giúp tìm credential và automation còn phụ thuộc để tránh lỗi vận hành.

Cần phân biệt quyền trực tiếp với quyền gián tiếp. Ví dụ, một deploy token có thể chỉ được phép ghi artifact nhưng pipeline dùng token đó có quyền triển khai production. Tác động của credential phải được đánh giá theo toàn bộ chuỗi sử dụng, không chỉ theo nhãn scope ban đầu.

## 7. Lưu trữ và bảo vệ credential

Credential phải được lưu tại nơi có thể kiểm soát truy cập, mã hóa, ghi nhận hoạt động và hỗ trợ vòng đời. Chọn cơ chế theo loại credential, mức độ nhạy cảm và khả năng của nền tảng.

### 7.1. Secret manager, KMS và HSM

- **Secret manager / vault:** lưu secret, kiểm soát ai hoặc workload nào có thể đọc, quản lý phiên bản và hỗ trợ xoay vòng.
- **KMS:** quản lý khóa mật mã và thực hiện thao tác mã hóa, giải mã hoặc ký theo policy.
- **HSM:** bảo vệ khóa trong phần cứng chuyên dụng, phù hợp với khóa có mức độ quan trọng cao hoặc yêu cầu kiểm soát chặt.
- **Certificate manager / PKI:** phát hành, gia hạn, thu hồi và theo dõi chứng chỉ.
- **PAM:** kiểm soát credential đặc quyền, phiên truy cập và hoạt động checkout.

Các công cụ này không thay thế việc xác định owner, quyền và consumer. Một vault có mã hóa tốt nhưng cho phép mọi workload đọc mọi secret vẫn tạo ra rủi ro lớn.

### 7.2. Nguyên tắc lưu trữ

- Không commit secret vào source code, file cấu hình mẫu hoặc repository.
- Không nhúng secret vào image container, package, artifact hoặc frontend bundle.
- Không lưu secret trong tài liệu, ticket, chat, bảng tính hoặc hệ thống theo dõi lỗi.
- Không ghi token, password, private key hoặc header xác thực vào log.
- Hạn chế quyền đọc secret theo workload, môi trường và mục đích.
- Mã hóa khi lưu và khi truyền; bảo vệ khóa mã hóa độc lập với dữ liệu.
- Theo dõi việc đọc, thay đổi, xuất và xóa secret.
- Giới hạn khả năng tải xuống hoặc sao chép secret nếu không cần.
- Dùng credential ngắn hạn hoặc workload identity khi nền tảng hỗ trợ.
- Có bản sao lưu và quy trình phục hồi phù hợp với khóa hoặc secret trọng yếu.

Biến môi trường có thể thuận tiện nhưng có nguy cơ bị lộ qua dump tiến trình, debug endpoint, crash report hoặc công cụ quan sát. Nếu dùng, cần kiểm soát quyền truy cập tiến trình, tránh hiển thị cấu hình trong log và ưu tiên cơ chế inject secret an toàn của nền tảng.

### 7.3. Phân phối tới consumer

Chỉ consumer được chỉ định mới được nhận credential. Ưu tiên cấp trực tiếp từ secret manager hoặc thông qua workload identity, tránh gửi secret thủ công qua email hoặc chat.

Khi phân phối:

1. Xác minh danh tính consumer.
2. Kiểm tra owner, mục đích và scope.
3. Cấp credential riêng cho từng consumer khi có thể.
4. Ghi nhận tham chiếu, thời điểm và phiên bản đã cấp.
5. Hạn chế lưu trong bộ nhớ hoặc trên đĩa lâu hơn cần thiết.
6. Có cơ chế thu hồi và thay thế.
7. Kiểm tra rằng credential không xuất hiện trong log, crash dump hoặc artifact.

Không dùng chung một API key giữa development, staging và production. Việc tách credential theo môi trường giúp giảm phạm vi ảnh hưởng và cho phép thu hồi một môi trường mà không làm gián đoạn các môi trường khác.

## 8. Giới hạn quyền và phạm vi credential

Credential chỉ nên có quyền cần thiết để consumer thực hiện nhiệm vụ. Scope cần được xác định cụ thể theo:

- **Tài nguyên:** tenant, project, database, bucket, endpoint hoặc đối tượng.
- **Hành động:** read, write, delete, deploy, sign, administer.
- **Điều kiện:** môi trường, nguồn truy cập, thiết bị, thời gian hoặc network context.
- **Thời hạn:** thời điểm hết hạn và cách gia hạn.
- **Số lượng consumer:** workload nào được phép sử dụng.
- **Khả năng tạo quyền mới:** credential có được cấp thêm role, phát hành token hoặc thay đổi policy không?

Ví dụ, một dịch vụ chỉ cần gửi trạng thái đơn hàng tới đối tác không nên dùng API key có quyền quản trị toàn bộ tài khoản đối tác. Một pipeline chỉ cần triển khai một workload trong một project không nên giữ quyền owner trên toàn bộ cloud organization.

Nếu nhà cung cấp chỉ hỗ trợ API key có quyền rộng, cần xem xét lớp proxy hoặc broker để giới hạn endpoint và hành động, tách tài khoản theo môi trường, giới hạn thời gian và giám sát chặt. Ghi nhận rõ hạn chế của nhà cung cấp và kế hoạch giảm thiểu.

## 9. Vòng đời credential

Mỗi credential cần có trạng thái và quy trình rõ ràng từ khi yêu cầu đến khi loại bỏ. Vòng đời không kết thúc khi secret được tạo hoặc khi người dùng rời tổ chức.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Issued
    Issued --> Active
    Active --> Rotating
    Rotating --> Active
    Active --> Suspended
    Suspended --> Active
    Active --> Revoked
    Rotating --> Revoked
    Active --> Expired
    Expired --> Revoked
    Revoked --> Retired
    Retired --> [*]
~~~

### 9.1. Yêu cầu và phê duyệt

Yêu cầu credential cần nêu mục đích, owner, consumer, target, scope, môi trường, thời hạn và phương thức thu hồi. Người phê duyệt kiểm tra nhu cầu nghiệp vụ và quyền được đề xuất. Credential có quyền cao hoặc tác động lớn cần phê duyệt độc lập.

### 9.2. Phát hành và kích hoạt

Credential nên được tạo bởi hệ thống hoặc nhà cung cấp có thẩm quyền, dùng thuật toán và độ dài phù hợp với loại credential. Tránh tự tạo khóa yếu hoặc dùng chung một giá trị giữa nhiều hệ thống.

Sau khi phát hành:

- Lưu vào nơi được phê duyệt.
- Chỉ phân phối cho consumer đã xác định.
- Xác minh quyền và kết nối bằng thao tác tối thiểu.
- Ghi lại metadata và ngày hết hạn.
- Kiểm tra log xác thực ban đầu.
- Không lưu giá trị secret trong bản ghi quản lý.

### 9.3. Sử dụng và rà soát

Trong thời gian hoạt động, kiểm tra credential còn cần thiết, đúng owner, đúng consumer và đúng scope. Credential không có lần sử dụng gần đây cần được điều tra trước khi xóa; có thể nó phục vụ khôi phục, tác vụ định kỳ hoặc hệ thống ít dùng. Không kết luận chỉ từ trường lần sử dụng gần nhất nếu nguồn dữ liệu không đầy đủ.

### 9.4. Xoay vòng (rotation)

Xoay vòng là thay credential hiện tại bằng credential mới để giảm thời gian một giá trị có thể bị lạm dụng. Có thể xoay theo lịch, khi thay đổi nhân sự hoặc owner, khi thay đổi nhà cung cấp, khi nghi ngờ lộ lọt hoặc khi chính sách yêu cầu.

Quy trình xoay vòng an toàn:

1. Xác định tất cả consumer và dependency của credential.
2. Tạo credential mới với scope tương đương hoặc hẹp hơn.
3. Lưu credential mới trong secret manager.
4. Cập nhật consumer theo kế hoạch và kiểm tra kết nối.
5. Theo dõi lỗi xác thực và lưu lượng sử dụng credential cũ.
6. Thu hồi credential cũ khi các consumer đã chuyển đổi.
7. Xác minh credential cũ không còn được sử dụng.
8. Cập nhật sổ tài sản, phiên bản và bằng chứng hoàn tất.

Một số hệ thống hỗ trợ hai credential hoạt động song song trong thời gian chuyển đổi. Cần giới hạn thời gian overlap và không để credential cũ tồn tại vô thời hạn. Nếu nền tảng chỉ cho phép một credential, cần lập kế hoạch chuyển đổi để tránh gián đoạn.

Không áp dụng một chu kỳ xoay vòng giống nhau cho mọi loại credential. Với token ngắn hạn, cơ chế cấp mới thường quan trọng hơn việc xoay vòng thủ công. Với khóa CA hoặc khóa ký gốc, thay đổi có thể ảnh hưởng diện rộng và cần quy trình kiểm soát, backup, dual control và kế hoạch chuyển tiếp riêng.

### 9.5. Hết hạn, thu hồi và loại bỏ

Hết hạn là trạng thái theo thời gian; thu hồi là hành động vô hiệu hóa có chủ đích. Không giả định credential hết hạn tự động sẽ chấm dứt mọi phiên hoặc token đã được phát hành trước đó.

Khi thu hồi, xem xét:

- Vô hiệu hóa credential tại issuer hoặc hệ thống đích.
- Thu hồi refresh token và session nếu có.
- Xóa hoặc vô hiệu hóa API key, SSH key, client secret và access key.
- Cập nhật trust policy và quyền liên kết.
- Thu hồi hoặc thay chứng chỉ theo cơ chế PKI phù hợp.
- Xoay khóa ký và xử lý token được ký bằng khóa cũ theo thiết kế xác minh.
- Cập nhật consumer để ngừng thử dùng credential cũ.
- Kiểm tra log để phát hiện sử dụng sau thời điểm thu hồi.

Khi loại bỏ, ghi nhận thời điểm, lý do, owner xác nhận, kết quả thu hồi và dependency đã được xử lý. Không xóa bản ghi metadata cần thiết cho điều tra và kiểm toán.

## 10. Quản lý token, session và chứng chỉ

Các loại credential có hành vi và cách thu hồi khác nhau; cần hiểu rõ giới hạn của từng cơ chế.

### 10.1. Access token và refresh token

Access token thường có thời hạn ngắn và chứa hoặc tham chiếu quyền truy cập. Refresh token có thể dùng để phát hành access token mới nên thường có giá trị cao hơn. Bảo vệ refresh token như credential nhạy cảm, giới hạn audience và scope, dùng rotation hoặc phát hiện tái sử dụng nếu nền tảng hỗ trợ.

Khi nghi ngờ token bị lộ, cần xác định issuer, client, subject, audience, scope, thời hạn, session liên quan và cơ chế revocation. Nếu hệ thống dùng JWT tự xác minh mà không kiểm tra trạng thái thu hồi trực tuyến, token có thể vẫn được chấp nhận đến khi hết hạn. Cần thiết kế thời hạn ngắn, key rotation, denylist hoặc cơ chế introspection phù hợp với yêu cầu.

### 10.2. Session cookie

Session cookie là vật mang quyền truy cập của phiên, dù người dùng không phải nhập lại mật khẩu. Cần đặt thuộc tính bảo vệ phù hợp như `Secure`, `HttpOnly` và `SameSite`, giới hạn thời hạn, tái tạo session sau xác thực hoặc thay đổi quyền, và thu hồi khi đăng xuất hoặc khi phát hiện sự cố.

Không ghi cookie vào log hoặc gửi trong URL. Tránh dùng session identifier cố định trước và sau khi đăng nhập vì có thể tạo điều kiện cho session fixation.

### 10.3. Chứng chỉ và private key

Chứng chỉ công khai chứa thông tin nhận dạng và khóa công khai; private key tương ứng là bí mật cần bảo vệ. Theo dõi subject/SAN, issuer, serial, key usage, nơi cài đặt, ngày hết hạn và hệ thống sử dụng.

Private key TLS bị lộ có thể cho phép giả mạo endpoint trong một số điều kiện hoặc giải mã lưu lượng tùy giao thức và cấu hình. Cần thu hồi hoặc thay chứng chỉ, thay private key, cập nhật mọi endpoint và kiểm tra việc xác minh chứng chỉ ở phía client.

Với khóa CA, khóa ký phần mềm hoặc khóa mã hóa gốc, cần kiểm soát chặt hơn: lưu trong HSM khi phù hợp, phân tách quyền sử dụng và quản trị, ghi nhận mọi thao tác ký hoặc xuất, có backup và quy trình khôi phục được kiểm soát.

## 11. Ứng phó khi credential bị lộ

Coi credential bị lộ là một sự cố có thể cho phép truy cập trái phép. Mục tiêu là chặn việc sử dụng, xác định phạm vi, thay thế an toàn và ngăn tái diễn.

### 11.1. Dấu hiệu phát hiện

- Secret scanner tìm thấy credential trong repository hoặc artifact.
- Credential xuất hiện trong log, ticket, chat hoặc crash dump.
- Có đăng nhập hoặc API call từ nguồn bất thường.
- Credential được dùng ngoài thời gian, môi trường hoặc scope dự kiến.
- Có nhiều lần xác thực thất bại hoặc token refresh bất thường.
- Một key bị sử dụng sau khi đã được thay thế.
- Nhà cung cấp thông báo credential hoặc tenant bị ảnh hưởng.
- Một tài khoản hoặc workload tạo credential mới không có yêu cầu hợp lệ.

### 11.2. Các bước xử lý

1. **Xác nhận loại credential và owner:** xác định issuer, principal, consumer, target và mức quyền bằng metadata, tránh sao chép giá trị secret vào báo cáo.
2. **Khoanh vùng:** xác định môi trường, dịch vụ và tài nguyên có thể bị truy cập.
3. **Chặn sử dụng:** vô hiệu hóa hoặc thu hồi credential; cân nhắc khóa session, refresh token và quyền liên quan.
4. **Bảo toàn bằng chứng:** giữ audit log, thời điểm phát hiện, vị trí lộ lọt và các request liên quan theo quy trình ứng phó.
5. **Kiểm tra phạm vi ảnh hưởng:** tìm cách credential đã được sử dụng, dữ liệu đã truy cập và quyền nào đã thay đổi.
6. **Phát hành credential thay thế:** tạo credential mới với scope tối thiểu, lưu và phân phối an toàn.
7. **Cập nhật consumer:** chuyển workload sang credential mới, kiểm tra hoạt động và lỗi xác thực.
8. **Xác minh thu hồi:** xác nhận credential cũ và phiên liên quan không còn được chấp nhận.
9. **Khắc phục nguyên nhân:** loại bỏ secret khỏi nguồn rò rỉ, sửa pipeline hoặc quyền truy cập đã dẫn tới sự cố.
10. **Rà soát và báo cáo:** cập nhật sổ tài sản, ghi nhận quyết định, tác động và biện pháp phòng ngừa.

Không thử sử dụng credential bị lộ để "xem nó còn hoạt động không". Kiểm tra bằng API quản lý, trạng thái issuer hoặc quy trình được phê duyệt. Không xóa dấu vết trước khi bảo toàn bằng chứng. Nếu secret đã commit vào Git, xóa khỏi phiên bản hiện tại chưa đủ vì giá trị có thể vẫn còn trong lịch sử, fork, cache hoặc bản clone; cần thu hồi credential và xử lý lịch sử theo quy trình phù hợp.

### 11.3. Phạm vi kiểm tra sau sự cố

Kiểm tra không chỉ tài nguyên đích trực tiếp mà cả các quyền gián tiếp: credential có thể tạo key mới, sửa policy, đọc secret khác, triển khai workload hoặc truy cập tenant khác hay không. Xác định liệu log có bị thay đổi và liệu credential có được dùng chung với hệ thống khác.

## 12. Credential trong CI/CD và chuỗi cung ứng

CI/CD thường cần quyền đọc repository, lấy dependency, đẩy artifact và triển khai. Nếu dùng một token dài hạn có quyền rộng cho mọi pipeline, một dự án hoặc runner bị xâm nhập có thể ảnh hưởng đến nhiều hệ thống.

Thiết kế an toàn cần:

- Tách credential theo repository, dự án, môi trường và nhiệm vụ.
- Ưu tiên OIDC hoặc workload identity để đổi danh tính pipeline lấy token ngắn hạn.
- Giới hạn token theo audience, subject, branch, environment và workflow khi nền tảng hỗ trợ.
- Không cấp quyền triển khai production cho pipeline chạy từ nhánh hoặc nguồn không tin cậy.
- Tách quyền sửa workflow, phê duyệt và triển khai.
- Dùng runner cô lập, hạn chế quyền truy cập filesystem và network.
- Không đưa secret vào output, debug log hoặc artifact.
- Xoay vòng và thu hồi token khi runner hoặc repository bị xâm nhập.
- Theo dõi việc phát hành token, thay đổi secret và sử dụng quyền triển khai.

Với fork hoặc pull request từ bên ngoài, không cấp secret production cho job có thể chạy mã không tin cậy. Tách bước kiểm tra mã với bước triển khai có quyền, đồng thời xác minh nguồn gốc và tính toàn vẹn artifact.

## 13. Credential của nhà cung cấp và tích hợp

Credential tích hợp thường được tạo trong portal của nhà cung cấp rồi lưu ở phía tổ chức. Cần quản lý cả hai đầu: nơi phát hành và nơi sử dụng.

Với mỗi tích hợp, ghi nhận:

- Nhà cung cấp, tenant và hợp đồng liên quan.
- Chủ sở hữu nội bộ và đầu mối kỹ thuật của nhà cung cấp.
- Client ID hoặc định danh công khai cần thiết để quản lý.
- Secret hoặc token tham chiếu trong vault.
- OAuth scope, API permission, webhook và IP allowlist nếu có.
- Dữ liệu được gửi hoặc nhận.
- Thời hạn, chu kỳ xoay vòng và cách thu hồi.
- Quy trình thông báo khi credential bị lộ hoặc nhân sự nhà cung cấp thay đổi.
- Cách xác minh credential cũ đã bị vô hiệu hóa ở phía nhà cung cấp.

Không dùng chung một credential cho nhiều tích hợp hoặc nhiều tenant nếu có thể tách riêng. Khi chấm dứt dịch vụ, thu hồi OAuth grant, API key, webhook secret, user account và mọi quyền liên kết; xác minh dữ liệu và token còn tồn tại theo quy trình chấm dứt.

## 14. Giám sát và rà soát định kỳ

Quản lý credential cần liên tục vì quyền, owner, workload và nhà cung cấp thay đổi. Kết hợp kiểm tra tự động với rà soát của người chịu trách nhiệm.

Các sự kiện cần theo dõi:

- Credential mới được tạo hoặc cấp thêm scope.
- Secret được đọc từ vị trí hoặc principal bất thường.
- Credential không có owner hoặc không có ngày hết hạn.
- Key dài hạn không có lần sử dụng gần đây.
- Credential được dùng từ môi trường khác dự kiến.
- Một principal sử dụng credential ngoài giờ hoặc từ thiết bị bất thường.
- Secret bị sao chép vào repository, image, log hoặc artifact.
- Xoay vòng thất bại hoặc credential cũ vẫn còn hoạt động.
- Quyền của ứng dụng hoặc nhà cung cấp thay đổi.
- Credential được dùng sau khi nhân sự hoặc workload đã bị ngừng hoạt động.

Một số chỉ số quản lý:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ credential có owner | Đo mức độ đầy đủ của trách nhiệm |
| Tỷ lệ credential có scope và expiry | Đo chất lượng metadata và kiểm soát quyền |
| Số credential đặc quyền tồn tại thường trực | Nhận diện bề mặt rủi ro cao |
| Số credential quá hạn hoặc không rõ trạng thái | Phát hiện nợ quản lý |
| Thời gian từ phát hiện lộ lọt đến thu hồi | Đo khả năng phản ứng |
| Tỷ lệ xoay vòng thành công | Đo độ tin cậy của quy trình thay thế |
| Số secret phát hiện trong repository hoặc artifact | Đo hiệu quả ngăn ngừa rò rỉ |
| Số credential không có consumer rõ ràng | Phát hiện tài sản mồ côi |
| Tỷ lệ credential có log sử dụng | Đo khả năng điều tra |

Chỉ số cần được diễn giải cùng bối cảnh. Một credential không có dữ liệu lần sử dụng gần nhất không nhất thiết là thừa; một tỷ lệ xoay vòng cao không có nghĩa là quyền đã được thu hẹp. Mục tiêu là giảm credential không cần thiết, giới hạn quyền và cải thiện khả năng phát hiện, thu hồi.

## 15. Ví dụ: quản lý credential triển khai production

Một nhóm vận hành dịch vụ đơn hàng. Pipeline cần triển khai container lên môi trường production. Trước đây, nhóm lưu một cloud access key dài hạn trong CI/CD secret dùng chung cho nhiều repository.

Rủi ro của thiết kế cũ:

- Nhiều pipeline có thể đọc cùng một key.
- Khó xác định pipeline nào đã sử dụng key.
- Key có quyền triển khai trên nhiều tài nguyên.
- Nếu repository hoặc runner bị xâm nhập, tác nhân có thể lấy key.
- Xoay vòng đòi hỏi cập nhật nhiều consumer và có nguy cơ gián đoạn.
- Việc xóa secret khỏi giao diện CI/CD không chứng minh key đã bị vô hiệu hóa.

Thiết kế được cải thiện:

1. Mỗi pipeline có danh tính workload riêng.
2. Pipeline xác thực với IdP bằng OIDC theo điều kiện repository, branch và environment.
3. IAM chỉ cấp quyền triển khai vào workload và project được chỉ định.
4. Token có thời hạn ngắn và audience giới hạn.
5. Production deployment yêu cầu phê duyệt độc lập.
6. Audit log ghi lại principal, workflow, tài nguyên và hành động.
7. Nhóm Platform quản lý policy và cơ chế cấp quyền; nhóm ứng dụng chịu trách nhiệm về consumer.
8. Quy trình thu hồi có thể vô hiệu hóa trust relationship hoặc role khi pipeline bị xâm nhập.

Sơ đồ:

~~~mermaid
flowchart LR
    DEV[Nhà phát triển] --> REPO[Repository]
    REPO -->|Workflow được phê duyệt| CI[CI runner cô lập]
    CI -->|OIDC assertion| IDP[Identity provider]
    IDP -->|Token ngắn hạn| IAM[Cloud IAM]
    IAM -->|Quyền triển khai hẹp| DEPLOY[Deployment service]
    DEPLOY --> APP[Workload production]
    CI -->|Workflow log| LOG[Audit platform]
    IAM -->|Credential issuance log| LOG
    DEPLOY -->|Deployment event| LOG
    OWNER[Nhóm Platform] -->|Quản lý trust policy| IAM
    TEAM[Nhóm ứng dụng] -->|Sở hữu workload| APP
~~~

Trong mô hình này, OIDC assertion và token ngắn hạn vẫn là credential cần được bảo vệ. Không nên ghi token vào log hoặc artifact. Nếu runner bị xâm nhập, nhóm cần thu hồi phiên hoặc trust policy, kiểm tra deployment event, xác định artifact đã phát hành và xác minh workload production.

## 16. Checklist quản lý credential asset

- [ ] Đã kiểm kê credential của người dùng, workload, hạ tầng, CI/CD và nhà cung cấp.
- [ ] Mỗi credential có Asset ID và loại rõ ràng.
- [ ] Có owner, custodian, consumer và target.
- [ ] Có scope, quyền, môi trường và mức độ nhạy cảm.
- [ ] Giá trị secret không nằm trong sổ đăng ký hoặc tài liệu thông thường.
- [ ] Secret được lưu trong hệ thống được phê duyệt và có kiểm soát truy cập.
- [ ] Credential được phân phối chỉ tới consumer cần thiết.
- [ ] Ưu tiên credential ngắn hạn hoặc workload identity khi phù hợp.
- [ ] Có ngày hết hạn, chính sách xoay vòng và cách thu hồi.
- [ ] Credential dùng chung hoặc không rõ owner đã được xử lý.
- [ ] Token, session và credential liên quan được xem xét khi thu hồi.
- [ ] Có log về cấp, đọc, thay đổi, sử dụng và thu hồi.
- [ ] Có cảnh báo cho sử dụng bất thường và lộ secret.
- [ ] CI/CD và tích hợp bên ngoài có credential tách biệt theo phạm vi.
- [ ] Có quy trình ứng phó và kiểm tra sau khi credential bị lộ.
- [ ] Sổ đăng ký được cập nhật khi owner, consumer, scope hoặc trạng thái thay đổi.

## 17. Sai lầm thường gặp

**Chỉ kiểm kê secret manager.** Credential có thể nằm trong CI/CD, repository, image, máy chủ, trình duyệt, SaaS hoặc thiết bị. Kết hợp nhiều nguồn phát hiện.

**Lưu giá trị secret trong CMDB hoặc bảng kiểm kê.** Sổ tài sản cần tham chiếu đến nơi lưu secret, không trở thành một kho bí mật thứ hai.

**Không xác định owner.** Khi credential bị lộ hoặc cần xoay vòng, không rõ ai quyết định và ai cập nhật consumer. Gắn owner và custodian ngay khi phát hành.

**Dùng một credential cho nhiều dịch vụ.** Việc dùng chung làm tăng phạm vi ảnh hưởng và gây khó khăn khi thu hồi. Tách credential theo consumer và môi trường.

**Cấp scope rộng để tránh lỗi vận hành.** Quyền quá rộng làm tăng tác động khi credential bị lộ. Cấp đúng tài nguyên và hành động cần thiết.

**Cho rằng token ngắn hạn không cần giám sát.** Token vẫn có thể bị lạm dụng trong thời hạn còn hiệu lực và có thể được dùng để phát hành token mới nếu quyền refresh quá rộng.

**Xóa secret khỏi repository nhưng không thu hồi.** Lịch sử Git, fork, cache và bản clone có thể còn giá trị cũ. Thu hồi trước, sau đó xử lý bản sao và lịch sử theo quy trình.

**Xoay vòng mà không biết consumer.** Một consumer bị bỏ sót có thể tiếp tục dùng credential cũ hoặc gây gián đoạn khi key bị thu hồi. Duy trì quan hệ dependency trước khi thay thế.

**Coi hết hạn là thu hồi hoàn toàn.** Session hoặc token đã phát hành có thể còn hiệu lực. Kiểm tra cơ chế thu hồi của issuer và hệ thống đích.

**Không quản lý credential của nhà cung cấp.** API key hoặc OAuth grant có thể vẫn tồn tại sau khi hợp đồng kết thúc. Đưa việc thu hồi vào quy trình offboarding.

**Không kiểm tra khóa ký và chứng chỉ.** Khóa ký, CA key và private key có thể tạo tác động diện rộng. Quản lý riêng theo mức độ quan trọng và khả năng khôi phục.

## 18. Đầu ra cần có

Một quy trình quản lý credential asset có chất lượng nên tạo ra:

1. **Danh mục credential:** Asset ID, loại, trạng thái, môi trường và nguồn xác minh.
2. **Bản đồ quan hệ:** principal, credential, consumer, target, permission và dependency.
3. **Ma trận sở hữu:** owner, custodian, người phê duyệt và đầu mối an ninh.
4. **Đánh giá rủi ro:** mức đặc quyền, scope, thời hạn, độ nhạy cảm và khả năng thu hồi.
5. **Chính sách lưu trữ và phân phối:** secret manager, KMS/HSM, workload identity và quyền đọc.
6. **Quy trình vòng đời:** yêu cầu, phê duyệt, phát hành, sử dụng, xoay vòng, thu hồi và loại bỏ.
7. **Kế hoạch ứng phó:** phát hiện, containment, bảo toàn bằng chứng, thay thế và xác minh.
8. **Kế hoạch giám sát:** log, cảnh báo, chỉ số và lịch rà soát.
9. **Danh sách ngoại lệ:** credential cũ, dùng chung, không có owner hoặc chưa thể xoay vòng, kèm người chịu trách nhiệm và hạn xử lý.

Các đầu ra này phải được cập nhật cùng thay đổi của hệ thống. Khi một workload mới được tạo, một nhà cung cấp được tích hợp hoặc một pipeline được cấp quyền triển khai, credential liên quan cần được đăng ký trước khi đưa vào sử dụng. Khi nhân sự, consumer hoặc quyền thay đổi, owner phải rà soát lại phạm vi và trạng thái.

Quản lý credential asset là quản lý cả giá trị xác thực lẫn khả năng sử dụng nó. Khi tổ chức biết credential thuộc về ai, được lưu ở đâu, cấp quyền gì, được workload nào sử dụng và có thể thu hồi ra sao, nhóm có thể giảm credential tồn tại không cần thiết, giới hạn phạm vi ảnh hưởng và xử lý lộ lọt nhanh hơn.

