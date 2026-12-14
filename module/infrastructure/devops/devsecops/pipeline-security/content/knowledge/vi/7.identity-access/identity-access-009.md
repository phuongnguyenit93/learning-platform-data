# Xem xét quyền của tích hợp, ứng dụng và khóa triển khai

## Mục tiêu và phạm vi

Pipeline CI/CD thường kết nối với nhiều hệ thống bên ngoài và nội bộ: nền tảng quản lý mã, registry, cloud, secret manager, hệ thống ticket, công cụ quét bảo mật, dịch vụ ký artifact và môi trường triển khai. Mỗi kết nối có thể sử dụng một ứng dụng, service account, OAuth token, installation token, SSH deploy key hoặc credential khác. Nếu quyền được cấp quá rộng, tồn tại quá lâu hoặc không còn người chịu trách nhiệm, một tích hợp bị xâm phạm có thể trở thành đường truy cập vào nhiều repository, artifact và môi trường production.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào **xem xét quyền của tích hợp, ứng dụng và khóa triển khai**. Nội dung bao gồm kiểm kê danh tính máy, phân tích quyền hiệu lực, rà soát scope và phạm vi tài nguyên, đánh giá ứng dụng OAuth/GitHub App và service account, kiểm soát deploy key, quản lý credential, audit, thu hồi và tái chứng nhận quyền theo vòng đời.

Mục tiêu là bảo đảm mỗi tích hợp chỉ có đúng quyền cần thiết cho chức năng được phê duyệt, chỉ truy cập đúng tài nguyên, chỉ hoạt động trong thời gian cần thiết và để lại bằng chứng có thể kiểm toán. Việc một ứng dụng được cài đặt hoặc một khóa kết nối thành công không chứng minh quyền của nó phù hợp với mục đích sử dụng.

Sau khi học, người học có thể:

- Lập danh mục tích hợp, ứng dụng, service account, token và deploy key được pipeline sử dụng.
- Phân biệt danh tính, credential, scope, permission, role và phạm vi tài nguyên.
- Đánh giá quyền trực tiếp và quyền hiệu lực khi tích hợp gọi dịch vụ khác.
- Rà soát ứng dụng OAuth, ứng dụng cài đặt trên nền tảng quản lý mã và tài khoản dịch vụ.
- Đánh giá quyền đọc/ghi, phạm vi repository, quyền webhook và quyền triển khai của deploy key.
- Thiết kế quy trình cấp quyền, phê duyệt, luân chuyển, thu hồi và tái chứng nhận.
- Kiểm chứng quyền thực tế bằng audit, thử nghiệm truy cập và bằng chứng runtime.
- Xử lý credential không còn chủ sở hữu, quyền không sử dụng và tích hợp có dấu hiệu bị xâm phạm.

## 1. Hiểu mô hình danh tính và quyền của tích hợp

### 1.1. Danh tính máy trong pipeline

Không phải mọi hoạt động trong pipeline đều do người dùng thực hiện trực tiếp. Nhiều thao tác chạy bằng danh tính máy:

- Ứng dụng được cài đặt vào một tổ chức hoặc repository.
- Service account dùng để publish package hoặc triển khai.
- OAuth client đại diện cho một ứng dụng tích hợp.
- Token ngắn hạn được cấp cho một job.
- SSH deploy key cho phép checkout hoặc truy cập repository.
- Workload identity/OIDC cho phép job đổi token lấy credential cloud.
- Runner identity hoặc managed identity truy cập tài nguyên hạ tầng.

Danh tính máy cần có chủ sở hữu nghiệp vụ và kỹ thuật. Chủ sở hữu phải biết tích hợp phục vụ hệ thống nào, ai phê duyệt quyền, ai theo dõi hoạt động và ai có thể thu hồi khi cần.

Không dùng tài khoản cá nhân làm danh tính tích hợp lâu dài nếu nền tảng cung cấp ứng dụng hoặc service identity phù hợp. Credential gắn với cá nhân có thể tiếp tục tồn tại sau khi người đó chuyển nhóm hoặc rời tổ chức, đồng thời làm audit khó phân biệt thao tác tự động và thao tác của người dùng.

### 1.2. Phân biệt các khái niệm

Các khái niệm thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Principal / danh tính | Thực thể được xác thực | GitHub App, service account, workload |
| Credential | Vật chứng dùng để chứng minh danh tính | Token, private key, certificate |
| Scope | Nhóm hành động hoặc API mà credential có thể yêu cầu | contents read, package write |
| Permission | Quyền trên một loại tài nguyên hoặc thao tác | Đọc repository, tạo deployment |
| Role | Tập hợp permission được gán theo vai trò | Release operator, registry writer |
| Resource scope | Phạm vi đối tượng được phép truy cập | Một repository, một project, một namespace |
| Audience | Dịch vụ dự kiến nhận token | Registry API hoặc cloud STS |
| Delegation | Quyền được sử dụng thông qua thành phần khác | Pipeline gọi publish service |
| Lifetime | Khoảng thời gian credential có hiệu lực | Token job ngắn hạn, SSH key dài hạn |

Một token có scope hẹp nhưng được cấp trên toàn tổ chức vẫn có thể có phạm vi ảnh hưởng lớn. Ngược lại, một role rộng nhưng chỉ áp dụng cho tài nguyên thử nghiệm có thể có tác động nhỏ hơn. Cần đánh giá đồng thời hành động, tài nguyên, danh tính, ngữ cảnh và thời hạn.

### 1.3. Quyền hiệu lực không chỉ là quyền khai báo

Quyền hiệu lực của một tích hợp là toàn bộ hành động mà nó có thể thực hiện trực tiếp hoặc khiến thành phần khác thực hiện thay. Ví dụ:

1. Một ứng dụng có quyền đọc repository.
2. Ứng dụng gọi workflow nội bộ.
3. Workflow sử dụng service account có quyền ghi registry.
4. Service account publish artifact theo tham số do ứng dụng gửi.

Ứng dụng có thể không sở hữu permission ghi registry trực tiếp, nhưng vẫn có khả năng kích hoạt thao tác publish nếu workflow không kiểm tra caller và nguồn artifact.

Khi review, hãy lần theo chuỗi lời gọi tới tài nguyên cuối cùng. Đừng kết luận read-only chỉ từ một permission hiển thị nếu tích hợp còn có thể gọi API hoặc dịch vụ dùng danh tính khác.

### 1.4. Nguyên tắc cấp quyền tối thiểu

Mỗi quyền phải gắn với một nhu cầu cụ thể:

- **Principal:** tích hợp nào cần quyền?
- **Action:** đọc, ghi, tạo, xóa, ký hay triển khai?
- **Resource:** repository, package, project hoặc environment nào?
- **Context:** workflow, branch, event và approval nào?
- **Time:** quyền tồn tại bao lâu?
- **Owner:** ai chịu trách nhiệm?
- **Evidence:** bằng chứng nào xác nhận quyền được dùng đúng mục đích?

Không cấp quyền quản trị chỉ để tránh lỗi permission. Khi gặp lỗi truy cập, xác định thao tác cụ thể bị từ chối và cấp đúng quyền tối thiểu cần thiết.

## 2. Lập kiểm kê tích hợp và credential

### 2.1. Những thành phần cần kiểm kê

Tìm trong cấu hình pipeline, nền tảng quản lý mã, cloud IAM, registry và secret manager:

| Loại | Ví dụ | Thông tin cần ghi |
|---|---|---|
| Ứng dụng cài đặt | GitHub App hoặc ứng dụng SCM tương đương | Owner, installation, repository access, permission, event subscription |
| OAuth application | Ứng dụng dùng OAuth authorization | Client owner, redirect URI, scopes, grant và token lifecycle |
| Service account | Tài khoản publish hoặc deploy | Role, resource, credential, owner và hoạt động gần nhất |
| Personal access token | Token người dùng dùng trong automation | Chủ tài khoản, scope, expiration và nơi sử dụng |
| Deploy key | SSH public key gắn với repository | Repository, read/write, fingerprint và ngày tạo |
| Workload identity | OIDC principal của job | Issuer, subject, audience và trust condition |
| API key | Credential gọi dịch vụ nội bộ | Service, scope, expiration và nơi lưu |
| Certificate | Chứng thư client hoặc ký | Subject, issuer, key usage, expiration và rotation owner |
| Runner identity | Danh tính máy thực thi | Role, network access và resource được phép |

Kiểm kê cả credential đang hoạt động lẫn credential được lưu nhưng có thể không còn dùng. Một khóa không xuất hiện trong workflow hiện tại vẫn có thể còn quyền tại repository hoặc cloud.

### 2.2. Nguồn dữ liệu để lập inventory

Kết hợp nhiều nguồn:

- Danh sách ứng dụng đã cài đặt và quyền installation.
- OAuth app grants và danh sách token được cấp.
- Repository settings và deploy keys.
- Tổ chức/team membership và service account.
- Cloud IAM role binding và workload identity trust policy.
- Secret manager metadata, owner và thời điểm cập nhật.
- Registry access policy và audit log.
- Cấu hình workflow, action và biến môi trường.
- Log xác thực và hoạt động API.

Không giả định một nguồn duy nhất có đầy đủ dữ liệu. Ví dụ, repository settings có thể cho biết deploy key được thêm vào repository, nhưng không cho biết private key đang nằm ở secret manager nào hoặc còn được dùng trong workflow nào.

### 2.3. Trường thông tin bắt buộc

Mỗi bản ghi inventory nên có:

- Tên và loại tích hợp.
- Principal hoặc application ID.
- Owner nghiệp vụ và owner kỹ thuật.
- Mục đích và hệ thống phụ thuộc.
- Repository, organization, project hoặc environment được truy cập.
- Permission và scope hiện tại.
- Credential type và vị trí lưu secret reference.
- Ngày cấp, ngày hết hạn hoặc ngày review tiếp theo.
- Lần sử dụng gần nhất và nguồn audit.
- Quy trình rotation và revoke.
- Mức độ quan trọng và tác động khi bị xâm phạm.
- Trạng thái: active, pending review, deprecated, revoked.

Không ghi giá trị token, private key hoặc secret vào inventory. Chỉ lưu identifier, fingerprint hoặc tham chiếu an toàn tới secret manager.

### 2.4. Xác định owner và mục đích

Một tích hợp không có owner là một khoản nợ quyền truy cập. Không giữ ứng dụng hoặc khóa chỉ vì có thể còn cần.

Owner phải trả lời:

- Tích hợp đang phục vụ pipeline hoặc dịch vụ nào?
- Có consumer nào khác sử dụng không?
- Quyền nào là bắt buộc và tại sao?
- Có thể thay bằng OIDC hoặc token ngắn hạn không?
- Ai phê duyệt quyền mới?
- Ai nhận cảnh báo khi credential sắp hết hạn?
- Ai có quyền thu hồi khi có sự cố?
- Khi thành phần ngừng sử dụng, quy trình xóa quyền ở đâu?

Nếu không xác định được owner hoặc mục đích, đưa tích hợp vào trạng thái cần điều tra và giới hạn quyền theo quy trình quản trị. Với quyền có thể tác động production, cần đánh giá rủi ro trước khi tiếp tục duy trì.

## 3. Đánh giá quyền của ứng dụng tích hợp

### 3.1. Ứng dụng cài đặt trên nền tảng quản lý mã

Ứng dụng cài đặt có thể nhận quyền ở cấp tổ chức hoặc repository. Khi review, kiểm tra:

- Ứng dụng do tổ chức nào sở hữu?
- Ai có quyền quản trị cấu hình ứng dụng?
- Ứng dụng được cài vào repository nào?
- Có quyền truy cập tất cả repository hay chỉ danh sách chọn?
- Permission đọc/ghi được cấp cho loại tài nguyên nào?
- Ứng dụng đăng ký nhận những event nào?
- Token installation có thời hạn bao lâu?
- Private key hoặc credential ký token được lưu ở đâu?
- Có thể thu hồi installation mà không ảnh hưởng tích hợp khác không?

Ưu tiên cài ứng dụng vào đúng repository cần thiết thay vì toàn tổ chức. Nếu nền tảng hỗ trợ quyền theo từng loại tài nguyên, chỉ cấp quyền cần dùng. Ví dụ, ứng dụng chỉ đọc trạng thái commit không nên có quyền ghi nội dung repository hoặc tạo release.

### 3.2. Rà soát permission theo chức năng

Không đánh giá permission chỉ bằng tên. Hãy đối chiếu từng permission với thao tác thực tế:

| Nhu cầu | Quyền có thể cần | Câu hỏi review |
|---|---|---|
| Checkout mã | Repository contents read | Có cần truy cập tất cả repository không? |
| Đăng trạng thái kiểm tra | Commit/status checks write | Có thể chỉ ghi trạng thái cho repository được cài không? |
| Tạo pull request | Pull requests write | Ứng dụng có cần sửa nội dung hoặc merge không? |
| Publish package | Packages write | Có thể giới hạn namespace hoặc registry không? |
| Tạo deployment record | Deployments write | Có được phép kích hoạt deploy thật không? |
| Đọc metadata | Metadata read | Có thể giới hạn repository installation không? |

Tên permission và phạm vi khác nhau giữa nền tảng. Sử dụng ma trận permission chính thức của nhà cung cấp để xác nhận quyền bao gồm những API và hành động nào.

### 3.3. Quyền đọc và ghi phải được phân biệt

Quyền ghi thường tạo tác động lớn hơn quyền đọc. Đặc biệt xem xét:

- Ghi nội dung repository.
- Sửa workflow hoặc branch protection.
- Tạo/xóa tag và release.
- Ghi package hoặc container image.
- Tạo deployment hoặc thay đổi environment.
- Quản lý secret, variable hoặc key.
- Quản trị ứng dụng và quyền cài đặt.

Không cấp quyền ghi chỉ vì một thao tác đọc thất bại. Hãy xác định endpoint cần dùng và kiểm tra xem permission đọc cụ thể có đủ hay không.

### 3.4. Kiểm soát event subscription

Ứng dụng có thể nhận webhook hoặc event từ repository. Subscription rộng làm tăng lượng dữ liệu được xử lý và có thể tạo đường kích hoạt workflow ngoài dự kiến.

Review:

- Event type nào thực sự cần?
- Có thể giới hạn installation hoặc repository không?
- Payload có chứa dữ liệu nhạy cảm không?
- Webhook có xác minh chữ ký và chống replay không?
- Có giới hạn request size và rate không?
- Consumer có deduplicate event không?
- Ứng dụng có thể tạo event mới và kích hoạt chính nó không?

Không đăng ký mọi event để phòng khi cần. Mỗi subscription cần mục đích và owner.

### 3.5. OAuth application và delegated access

OAuth thường đại diện cho quyền được người dùng hoặc tổ chức ủy quyền cho ứng dụng. Cần kiểm tra:

- Client ID và chủ sở hữu ứng dụng.
- Redirect URI có được giới hạn chính xác không?
- Scope nào được yêu cầu?
- Grant thuộc người dùng hay tổ chức?
- Refresh token có được cấp không?
- Access token và refresh token có thời hạn và cơ chế revoke nào?
- Ứng dụng có sử dụng PKCE hoặc cơ chế bảo vệ authorization flow phù hợp không?
- Có lưu token trong log, URL, browser storage hoặc CI variable không?

Không yêu cầu scope rộng hơn chức năng cần thiết. Nếu ứng dụng chỉ cần đọc trạng thái build, tránh xin quyền ghi repository. Khi scope thay đổi, yêu cầu review và phê duyệt lại; không coi consent cũ là chấp thuận vô thời hạn cho quyền mới.

### 3.6. Personal access token trong automation

Personal access token (PAT) gắn với tài khoản người dùng và có thể kế thừa phạm vi quyền của tài khoản cùng scope được cấp. Đây là lựa chọn rủi ro khi dùng làm credential dài hạn cho pipeline.

Nếu PAT đang được sử dụng:

- Xác định tài khoản chủ sở hữu và mục đích.
- Kiểm tra loại token, scope, resource owner và expiration.
- Xác định repository hoặc tổ chức được truy cập.
- Kiểm tra vị trí lưu và các workflow sử dụng.
- Đặt ngày hết hạn ngắn nhất phù hợp.
- Lập kế hoạch chuyển sang app identity hoặc workload identity nếu có thể.
- Theo dõi audit và thu hồi khi owner thay đổi vai trò.

Không tạo PAT của một quản trị viên để giải quyết nhanh lỗi permission trong pipeline. Token đó có thể mang quyền rộng hơn rất nhiều so với thao tác cần thực hiện.

## 4. Đánh giá service account và workload identity

### 4.1. Service account

Service account thường được dùng để thực hiện thao tác tự động trên cloud, registry hoặc hệ thống nội bộ. Khi review, kiểm tra:

- Tài khoản có phải danh tính riêng cho workload không?
- Role được gán ở cấp tổ chức, project, resource group hay resource?
- Có quyền quản trị hoặc wildcard không?
- Có thể tách role theo build, publish, sign và deploy không?
- Credential là tĩnh hay được cấp ngắn hạn?
- Có interactive login hoặc quyền không cần thiết không?
- Audit có nhận diện được workload thực tế sử dụng tài khoản không?

Tạo service account riêng theo chức năng hoặc ranh giới tin cậy. Tránh dùng một tài khoản chung cho mọi repository và mọi môi trường vì sự cố tại một job có thể ảnh hưởng toàn bộ hệ thống.

### 4.2. Tách danh tính theo giai đoạn pipeline

Một thiết kế thường gặp:

| Giai đoạn | Danh tính | Quyền phù hợp |
|---|---|---|
| Kiểm thử pull request | Job identity ít quyền | Đọc mã và ghi kết quả kiểm tra giới hạn |
| Build | Builder identity | Đọc dependency, ghi artifact thử nghiệm |
| Publish | Release identity | Ghi đúng package/namespace phát hành |
| Ký | Signing workload | Ký digest đáp ứng policy |
| Deploy staging | Staging deploy identity | Triển khai vào staging |
| Deploy production | Production deploy identity | Triển khai production sau approval |

Tách danh tính giúp thu hẹp tác động khi một job bị xâm phạm. Không dùng credential production trong job chạy mã từ pull request không tin cậy.

### 4.3. Workload identity và OIDC

OIDC cho phép workload nhận token có claim về nguồn chạy, sau đó đổi token lấy credential ở hệ thống đích. Cách này có thể giảm nhu cầu lưu khóa dài hạn, nhưng chỉ an toàn khi trust policy giới hạn đúng workload.

Rà soát:

- Issuer có đúng nhà cung cấp CI được tin cậy không?
- Audience có dành riêng cho dịch vụ nhận token không?
- Subject có ràng buộc repository hoặc project không?
- Workflow identity hoặc workflow path có được giới hạn không?
- Ref, branch, tag hoặc environment có nằm trong điều kiện tin cậy không?
- Token có thời hạn ngắn và được kiểm tra đúng không?
- Role đích có đúng scope và resource không?
- Có thể dùng token từ pull request fork để nhận quyền không?

Không chỉ kiểm tra issuer. Nếu trust policy chấp nhận mọi workflow từ một tổ chức rộng, một repository ít tin cậy có thể nhận credential của dịch vụ production.

### 4.4. Không dùng claim do caller tự khai

Một service không nên tin repository, branch hoặc environment được gửi trong JSON body nếu các trường đó không được ràng buộc với token đã xác thực. Dùng claim đã ký và metadata từ nền tảng hoặc xác minh độc lập qua API đáng tin cậy.

Ví dụ, deployment service cần xác minh subject và audience của token, rồi đối chiếu repository, workflow và environment với policy. Trường environment production trong request chỉ là dữ liệu yêu cầu, không phải bằng chứng caller được phép deploy production.

## 5. Rà soát deploy key và SSH credential

### 5.1. Deploy key là gì?

Deploy key thường là cặp khóa SSH được gắn với một repository hoặc một phạm vi truy cập cụ thể để máy hoặc automation kết nối mà không cần tài khoản người dùng tương tác. Một số nền tảng hỗ trợ deploy key chỉ đọc và một số hỗ trợ quyền ghi.

Deploy key có thể phù hợp với một workload cần truy cập repository riêng lẻ, nhưng thường là credential tồn tại lâu hơn token job ngắn hạn. Nếu private key bị lộ, người khác có thể sử dụng quyền của khóa cho tới khi khóa bị thu hồi hoặc vô hiệu hóa.

Không nhầm deploy key với SSH key cá nhân của nhà phát triển. Khóa cá nhân đại diện người dùng; deploy key đại diện cho một tích hợp hoặc workload.

### 5.2. Rà soát phạm vi repository

Với từng deploy key, xác định:

- Repository hoặc tài nguyên được gắn khóa.
- Quyền chỉ đọc hay có quyền ghi.
- Workflow hoặc host nào sử dụng private key.
- Ai tạo và ai phê duyệt khóa.
- Private key được lưu ở đâu.
- Có được sao chép sang repository khác không?
- Lần sử dụng gần nhất và hoạt động tương ứng.
- Ngày tạo, ngày review và kế hoạch rotation.

Ưu tiên khóa riêng cho từng repository hoặc workload theo khả năng nền tảng. Không tái sử dụng cùng private key cho nhiều repository vì khi phải thu hồi, phạm vi ảnh hưởng và điều tra sẽ khó xác định.

### 5.3. Quyền read-only và write

Nếu pipeline chỉ cần checkout hoặc fetch mã, deploy key nên có quyền đọc. Quyền ghi chỉ được cấp khi có yêu cầu cụ thể như push một thay đổi do automation tạo ra.

Trước khi cấp write, hỏi:

- Có thể dùng API với quyền hẹp hơn không?
- Có thể tạo pull request bằng ứng dụng thay vì push trực tiếp không?
- Có cần ghi vào nhánh được bảo vệ không?
- Có thể giới hạn ghi vào một repository hoặc ref không?
- Có cần quyền ghi trong mọi lần chạy không?
- Có cơ chế review và audit cho nội dung được push không?

Nếu workflow tạo commit tự động, cân nhắc dùng ứng dụng với permission cụ thể và branch protection thay vì deploy key ghi rộng. Nếu bắt buộc dùng SSH key, giới hạn repository và quyền, đồng thời kiểm soát nhánh đích ở phía repository.

### 5.4. Bảo vệ private key

Private key cần được lưu trong secret manager hoặc kho bí mật của nền tảng CI. Không commit key vào repository, image, artifact hoặc log.

- Chỉ cấp key cho job cần dùng.
- Không đưa key vào pull request workflow không tin cậy.
- Hạn chế thời gian tồn tại trong runner.
- Không ghi key ra workspace dùng chung.
- Dùng runner tạm thời khi có thể.
- Hạn chế quyền filesystem của tệp key.
- Không bật SSH agent forwarding nếu không cần.
- Xác minh host key của máy chủ SSH thay vì tắt kiểm tra host.
- Theo dõi fingerprint public key và liên kết với inventory.

Việc ẩn giá trị trong log không bảo đảm key không bị đọc bởi process khác trong cùng runner. Cần cô lập job và giới hạn quyền truy cập hệ điều hành.

### 5.5. Rotation và thu hồi deploy key

Khi rotate:

1. Tạo key pair mới theo quy trình được phê duyệt.
2. Đăng ký public key mới ở repository đích.
3. Cập nhật secret reference trong đúng workflow.
4. Kiểm tra kết nối và quyền bằng một thao tác an toàn, giới hạn.
5. Xác nhận pipeline không còn sử dụng key cũ.
6. Thu hồi key cũ ở repository.
7. Xóa private key cũ khỏi secret manager theo chính sách.
8. Ghi nhận thời điểm, owner và bằng chứng kiểm tra.

Không xóa key cũ trước khi xác nhận key mới hoạt động nếu điều đó có thể làm gián đoạn pipeline. Tuy nhiên, khi key cũ có dấu hiệu bị lộ, ưu tiên thu hồi và ứng phó sự cố; thực hiện chuyển đổi khẩn cấp theo runbook.

## 6. Đánh giá credential và nơi lưu trữ

### 6.1. Ưu tiên credential ngắn hạn

Thứ tự lựa chọn thường nên ưu tiên:

1. Credential workload ngắn hạn được cấp theo danh tính job.
2. Token ứng dụng có thời hạn ngắn và scope hẹp.
3. Credential được quản lý và tự động luân chuyển.
4. Secret tĩnh có thời hạn và quy trình rotation rõ ràng.
5. Credential dài hạn chỉ khi có lý do kỹ thuật được phê duyệt.

Không phải nền tảng nào cũng hỗ trợ mọi lựa chọn. Ghi nhận lý do khi phải dùng credential tĩnh và ngày đánh giá lại.

### 6.2. Private key của ứng dụng

Ứng dụng cài đặt có thể sử dụng private key để ký hoặc tạo token. Private key là tài sản có mức ảnh hưởng cao vì người sở hữu key có thể đại diện cho ứng dụng theo quyền mà ứng dụng được cấp.

Kiểm soát:

- Lưu key trong secret manager hoặc HSM/KMS phù hợp.
- Giới hạn ai có thể đọc hoặc sử dụng key.
- Ưu tiên ký trong dịch vụ quản lý khóa nếu có.
- Không đưa key vào source, image hoặc artifact.
- Theo dõi thời điểm tạo, sử dụng và rotation.
- Thu hồi key cũ sau khi xác nhận key mới.
- Kiểm tra token được cấp có scope và thời hạn phù hợp.

Không dùng cùng một private key cho nhiều ứng dụng không liên quan. Việc chia sẻ làm mất khả năng cô lập và tăng phạm vi ảnh hưởng khi key bị lộ.

### 6.3. Secret manager và secret reference

Một workflow nên nhận tham chiếu tới secret theo chính sách thay vì tự chọn tên secret tùy ý. Rà soát:

- Secret thuộc environment hoặc repository nào?
- Principal nào được đọc?
- Có kế thừa xuống job con không?
- Có thể truy cập từ fork hoặc pull request không?
- Có được xuất ra log hoặc artifact không?
- Có rotation và expiration không?
- Có audit về lần truy cập không?

Secret scope phải khớp với trust boundary. Một secret production không nên được đặt ở cấp tổ chức nếu chỉ một deployment workflow cần dùng, trừ khi nền tảng và policy bảo đảm phạm vi truy cập chặt chẽ.

### 6.4. Tránh credential xuất hiện trong output

Không truyền token hoặc private key qua:

- Workflow output thông thường.
- Artifact hoặc cache.
- Command-line argument.
- URL hoặc query string.
- Log và test report.
- Environment của job không liên quan.
- Tệp cấu hình được commit hoặc publish.

Nếu credential cần chuyển giữa các bước, dùng secret manager hoặc cơ chế cấp token mới tại bước nhận. Không lưu credential dài hạn trong output chỉ để thuận tiện.

## 7. Xác định quyền dư thừa và bất thường

### 7.1. So sánh quyền được cấp với quyền được sử dụng

Một tích hợp có thể giữ permission rộng dù chỉ dùng một phần nhỏ. So sánh:

- Permission khai báo.
- Resource scope được cấp.
- API hoặc hành động thực tế xuất hiện trong audit.
- Workflow và repository sử dụng.
- Thời điểm hoạt động gần nhất.
- Hành động thất bại do thiếu quyền.
- Hành động có quyền nhưng không có nhu cầu nghiệp vụ.

Không tự động xóa permission chỉ vì không thấy log trong một khoảng ngắn; một thao tác phát hành có thể chỉ chạy hàng tháng. Xác minh với owner và chu kỳ nghiệp vụ trước khi giảm quyền.

### 7.2. Dấu hiệu quyền quá rộng

- Ứng dụng được cài vào toàn tổ chức dù chỉ một repository sử dụng.
- PAT thuộc tài khoản quản trị.
- Deploy key có write trong khi pipeline chỉ checkout.
- Service account có quyền owner hoặc administrator.
- Một credential được dùng bởi nhiều repository và môi trường.
- Workflow kiểm thử có secret production.
- Token không có expiration hoặc không có lịch rotation.
- Ứng dụng nhận event không liên quan.
- Permission không có owner hoặc mục đích.
- Tích hợp không còn hoạt động nhưng vẫn có quyền.

### 7.3. Dấu hiệu bị xâm phạm hoặc sử dụng sai

- API call từ repository hoặc IP không mong đợi.
- Token được dùng ngoài thời gian chạy workflow.
- Permission mới được cấp mà không có yêu cầu.
- Deploy key được dùng để push vào nhánh không dự kiến.
- Ứng dụng tạo release hoặc deployment bất thường.
- Private key hoặc token xuất hiện trong log hoặc artifact.
- Tần suất truy cập tăng đột biến.
- Một service account gọi resource ngoài scope đã công bố.
- Credential tiếp tục hoạt động sau khi owner hoặc workflow bị xóa.

Khi có dấu hiệu nghiêm trọng, không chờ tới kỳ review định kỳ. Thu hồi hoặc giới hạn credential theo quy trình ứng phó và bảo toàn audit cần thiết.

## 8. Quy trình cấp, review và tái chứng nhận quyền

### 8.1. Yêu cầu cấp quyền

Một yêu cầu tích hợp mới cần nêu:

- Hệ thống và mục đích nghiệp vụ.
- Principal hoặc ứng dụng dự kiến.
- Repository, project và environment cần truy cập.
- Hành động cụ thể cần thực hiện.
- Permission và scope đề xuất.
- Credential type và lifetime.
- Owner kỹ thuật và owner nghiệp vụ.
- Cách lưu secret và audit.
- Phương án revoke và xử lý sự cố.
- Kiểm thử chứng minh quyền tối thiểu.

Người phê duyệt cần hiểu tác động nếu credential bị lộ. Với quyền ghi package, ký artifact hoặc deploy production, yêu cầu review từ owner của tài nguyên và nhóm bảo mật theo chính sách.

### 8.2. Phê duyệt theo rủi ro

Có thể phân cấp:

| Mức | Ví dụ | Review phù hợp |
|---|---|---|
| Thấp | Đọc metadata của một repository | Repository owner hoặc platform owner |
| Trung bình | Đọc nội dung nhiều repository hoặc ghi trạng thái | SCM platform owner và service owner |
| Cao | Ghi package, tạo release hoặc thay đổi workflow | Platform owner, release owner và AppSec |
| Rất cao | Quản trị tổ chức, đọc secret production, ký hoặc deploy production | Security/IAM owner, resource owner và phê duyệt tách nhiệm vụ |

Mức cụ thể cần phù hợp với mô hình quản trị của tổ chức. Không dùng bảng này để thay thế ma trận quyền chính thức hoặc quy trình approval hiện hành.

### 8.3. Review định kỳ

Đặt chu kỳ review theo mức rủi ro và tốc độ thay đổi. Trong mỗi lần review, owner xác nhận:

- Tích hợp còn cần thiết không?
- Owner và consumer còn đúng không?
- Permission còn tối thiểu không?
- Resource scope có thể thu hẹp không?
- Credential có thời hạn và rotation phù hợp không?
- Có thể chuyển sang workload identity không?
- Audit có hoạt động không?
- Có quyền bypass hoặc quyền quản trị không cần thiết không?
- Có thay đổi trong workflow, runner hoặc dịch vụ phụ thuộc không?

Một review chỉ có giá trị khi có quyết định rõ: giữ nguyên, giảm quyền, rotate, chuyển đổi, tạm khóa hoặc thu hồi. Ghi lại người review, thời điểm, bằng chứng và ngày xem xét tiếp theo.

### 8.4. Khi owner thay đổi hoặc tích hợp ngừng dùng

Khi một nhóm hoặc cá nhân chuyển vai trò:

1. Chỉ định owner mới.
2. Bàn giao mục đích, quyền và consumer.
3. Xác minh quyền truy cập secret manager.
4. Xoay vòng credential nếu không thể chứng minh kiểm soát liên tục.
5. Cập nhật inventory và liên hệ sự cố.
6. Thu hồi quyền của owner cũ khi không còn cần.

Khi tích hợp ngừng dùng:

- Dừng workflow hoặc trigger gọi nó.
- Thu hồi installation, token, OAuth grant hoặc deploy key.
- Xóa role binding và secret reference không còn cần.
- Kiểm tra credential không còn hiệu lực.
- Giữ lại audit theo retention.
- Cập nhật trạng thái inventory và lý do ngừng sử dụng.

Xóa secret khỏi kho lưu trữ mà không thu hồi quyền ở hệ thống đích không bảo đảm credential đã vô hiệu hóa.

## 9. Audit và bằng chứng quyền

### 9.1. Dữ liệu audit cần lưu

Với mỗi hoạt động nhạy cảm, ghi nhận:

- Principal và loại tích hợp.
- Application ID, service account hoặc key fingerprint.
- Caller/workflow/repository đã khởi tạo.
- Action và resource được truy cập.
- Permission hoặc role được sử dụng.
- Token audience, subject hoặc scope cần thiết để điều tra; không ghi token value.
- Thời điểm, nguồn và request/correlation ID.
- Kết quả allow/deny và lý do.
- Thay đổi quyền, người phê duyệt và thời điểm.
- Rotation, revoke và kết quả xác minh.

Không ghi private key, access token, refresh token hoặc secret vào audit log.

### 9.2. Kiểm tra quyền thực tế

Đối chiếu ba lớp:

1. **Cấu hình:** permission, scope, role binding, installation và repository access.
2. **Runtime:** token claim, principal, audience, runner identity và credential được tiến trình nhận.
3. **Kết quả:** thao tác thực tế được cho phép hay từ chối, trên resource nào.

Nếu cấu hình nói read-only nhưng runtime token có quyền ghi, cần điều tra nguồn kế thừa quyền. Nếu token có scope đúng nhưng API vẫn cho phép truy cập resource ngoài dự kiến, kiểm tra resource policy và quyền của service trung gian.

### 9.3. Kiểm thử truy cập âm

Thực hiện trong sandbox hoặc tài nguyên thử nghiệm:

- Ứng dụng đọc repository không được cài đặt.
- Deploy key read-only thử push.
- Service account staging thử deploy production.
- Token có audience sai gọi dịch vụ đích.
- Workflow pull request thử đọc secret production.
- Ứng dụng không có package write thử publish.
- Credential hết hạn hoặc đã revoke thử truy cập.
- Principal hợp lệ yêu cầu resource ngoài scope.

Kết quả đạt là thao tác bị từ chối, không tạo tác dụng phụ và có audit event phù hợp. Không kiểm thử bằng cách cố tình sửa hoặc xóa dữ liệu production.

## 10. Rotation, thu hồi và ứng phó sự cố

### 10.1. Rotation theo loại credential

| Credential | Cách luân chuyển cần xem xét |
|---|---|
| OAuth access token | Thu hồi và cấp lại theo grant, scope và policy |
| OAuth refresh token | Rotation/revoke theo cơ chế nhà cung cấp |
| App private key | Thêm key mới, xác minh hoạt động, sau đó thu hồi key cũ |
| Installation/job token | Ưu tiên cấp tự động, thời hạn ngắn và không lưu lâu |
| PAT | Thay bằng app/workload identity nếu có; nếu tiếp tục dùng, đặt expiration và owner |
| SSH deploy key | Tạo key pair mới, cập nhật public key và secret, kiểm tra rồi xóa key cũ |
| API key | Tạo credential mới, chuyển consumer, thu hồi credential cũ |
| Certificate | Phát hành certificate mới, triển khai, kiểm tra chain và thu hồi certificate cũ khi phù hợp |

Không có một quy trình rotation chung cho mọi credential. Phải hiểu khả năng overlap, expiration và revoke của nhà cung cấp. Lưu bằng chứng rằng consumer đã chuyển sang credential mới trước khi thu hồi credential cũ, trừ trường hợp cần revoke khẩn cấp.

### 10.2. Khi credential bị lộ

Khi phát hiện token, key hoặc certificate có thể bị lộ:

1. Xác định credential identifier, principal và resource scope.
2. Thu hồi credential hoặc vô hiệu hóa quyền liên quan theo runbook.
3. Dừng workflow và runner có thể tiếp tục sử dụng credential.
4. Xoay vòng credential phụ thuộc nếu có nguy cơ bị truy cập.
5. Xem audit từ thời điểm có khả năng lộ.
6. Xác định repository, package, artifact và environment bị tác động.
7. Kiểm tra commit, release, chữ ký và deployment liên quan.
8. Khôi phục tài nguyên và quyền theo trạng thái đã xác minh.
9. Cập nhật inventory, owner và biện pháp phòng ngừa.
10. Ghi lại thời điểm phát hiện, thu hồi và xác minh.

Không chỉ xóa secret khỏi log hoặc repository. Credential có thể đã được sao chép; thu hồi ở hệ thống phát hành là bước cần thiết.

### 10.3. Thu hẹp phạm vi ảnh hưởng

Nếu một credential được chia sẻ giữa nhiều consumer, việc thu hồi có thể làm gián đoạn nhiều pipeline. Đây là lý do cần credential riêng theo repository, workload hoặc environment.

Trong sự cố:

- Xác định consumer nào thực sự dùng credential.
- Tạm khóa resource hoặc permission bị lạm dụng.
- Dùng credential thay thế có scope hẹp cho consumer hợp lệ.
- Ưu tiên bảo vệ production và signing authority.
- Theo dõi các lần sử dụng credential cũ sau khi đã thu hồi.
- Xác minh rằng không còn bản sao hoạt động ở runner, cache hoặc máy build.

## 11. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Ứng dụng truy cập toàn tổ chức | Giới hạn installation theo repository | Kiểm tra resource access và thử repository ngoài danh sách | Request ngoài scope bị từ chối |
| OAuth scope quá rộng | Scope tối thiểu và review grant | So sánh scope với API thực tế cần dùng | Chỉ còn scope được phê duyệt |
| PAT của quản trị viên dùng trong CI | Chuyển sang app/workload identity | Kiểm tra credential owner và workflow | Không còn PAT cá nhân quyền rộng |
| Service account có quyền admin | Role tối thiểu theo resource | Thử hành động ngoài nhiệm vụ | Hành động bị từ chối |
| Deploy key có write không cần thiết | Chuyển sang read-only | Thử push trong repository thử nghiệm | Push bị từ chối |
| Private key dùng chung nhiều repository | Tách key theo workload/repository | Đối chiếu fingerprint và inventory | Mỗi key có phạm vi và owner rõ |
| OIDC trust policy quá rộng | Ràng buộc issuer, audience, subject và environment | Dùng token từ workflow ngoài phạm vi | Không nhận được credential |
| Credential không có owner | Inventory và recertification | Rà soát bản ghi thiếu owner | Có owner hoặc credential được thu hồi |
| Credential bị lộ | Revoke, rotation và audit | Thử dùng credential đã thu hồi | Truy cập bị từ chối |
| Quyền tồn tại sau khi tích hợp nghỉ | Decommission checklist | Kiểm tra installation, role và key sau ngừng dùng | Không còn quyền hoạt động |

## 12. Những sai lầm thường gặp

**Dùng một PAT quyền rộng cho nhiều workflow.** Một credential bị lộ có thể ảnh hưởng nhiều repository và môi trường. Tách danh tính và quyền theo workload.

**Cài ứng dụng vào toàn tổ chức theo mặc định.** Phạm vi ảnh hưởng lớn hơn nhu cầu. Chọn repository cần thiết và rà soát lại khi consumer thay đổi.

**Coi read-only là an toàn tuyệt đối.** Quyền đọc có thể làm lộ mã nguồn riêng, cấu hình và metadata nhạy cảm. Vẫn cần giới hạn resource và audit.

**Cấp write để giải quyết nhanh lỗi pipeline.** Quyền ghi có thể cho phép thay đổi workflow, release hoặc artifact. Xác định API và hành động cụ thể trước khi cấp.

**Dùng deploy key ghi khi chỉ cần checkout.** Private key tồn tại lâu có thể bị sao chép. Dùng read-only hoặc credential ngắn hạn khi phù hợp.

**Chia sẻ private key giữa nhiều repository.** Khó thu hồi và điều tra theo từng consumer. Dùng key riêng và quản lý fingerprint.

**Chỉ kiểm tra issuer của OIDC.** Token từ workflow khác trong cùng tổ chức có thể được chấp nhận ngoài ý muốn. Ràng buộc subject, audience, repository, workflow và environment.

**Không kiểm tra quyền kế thừa.** Role ở cấp tổ chức hoặc project có thể mở rộng quyền của service account. Đối chiếu cấu hình và quyền runtime.

**Chỉ xóa secret khi decommission.** Credential có thể vẫn hợp lệ ở hệ thống đích. Thu hồi token, key, installation và role binding.

**Không ghi lại caller của hành động do service account thực hiện.** Audit chỉ hiện danh tính dịch vụ và mất dấu workflow khởi tạo. Giữ caller context và correlation ID.

**Không tái chứng nhận quyền.** Tích hợp cũ tiếp tục giữ quyền dù chức năng hoặc owner đã thay đổi. Đặt chu kỳ review và quyết định giữ, giảm, rotate hoặc revoke.

## 13. Danh sách tự kiểm tra

Trước khi phê duyệt hoặc tiếp tục duy trì một tích hợp, ứng dụng hay deploy key, hãy xác nhận:

- [ ] Có inventory đầy đủ cho app, OAuth grant, service account, token, deploy key và workload identity.
- [ ] Mỗi principal có owner nghiệp vụ, owner kỹ thuật và mục đích rõ ràng.
- [ ] Permission được đối chiếu với hành động thực tế cần thực hiện.
- [ ] Resource scope giới hạn theo repository, project, package và environment.
- [ ] Quyền đọc/ghi và quyền quản trị được phân biệt.
- [ ] Event subscription chỉ bao gồm sự kiện cần thiết.
- [ ] OAuth redirect URI, scope, grant và refresh token được rà soát.
- [ ] PAT cá nhân được loại bỏ hoặc có owner, expiration và kế hoạch chuyển đổi.
- [ ] Service account được tách theo build, publish, sign và deploy khi phù hợp.
- [ ] OIDC trust policy giới hạn issuer, audience, subject, workflow và environment.
- [ ] Deploy key có repository scope, read/write và fingerprint được ghi nhận.
- [ ] Private key được lưu an toàn, không xuất hiện trong log, image hoặc artifact.
- [ ] Credential có lifetime, rotation và revoke procedure.
- [ ] Secret reference chỉ được cấp cho job cần dùng.
- [ ] Quyền hiệu lực qua các service trung gian đã được phân tích.
- [ ] Audit liên kết principal, caller, action và resource.
- [ ] Đã thử truy cập hợp lệ và các trường hợp ngoài scope trong sandbox.
- [ ] Tích hợp không còn dùng đã được thu hồi ở cả secret store lẫn hệ thống đích.
- [ ] Có lịch tái chứng nhận quyền và quy trình xử lý owner thay đổi.

## Kết luận

Xem xét quyền của tích hợp, ứng dụng và khóa triển khai cần đánh giá đồng thời danh tính, credential, permission, resource scope, ngữ cảnh và thời hạn. Ứng dụng cài đặt, OAuth grant, service account và deploy key đều có thể trở thành đường truy cập vào mã nguồn, registry hoặc môi trường phát hành nếu quyền không được giới hạn. Inventory có owner, permission review, workload identity, credential ngắn hạn, rotation và audit giúp duy trì đặc quyền tối thiểu trong suốt vòng đời tích hợp. Mỗi lần cấp, thay đổi hoặc thu hồi quyền cần có lý do, người phê duyệt và bằng chứng runtime để pipeline có thể truy vết ai đã yêu cầu hành động, danh tính nào thực hiện và tài nguyên nào bị tác động.

