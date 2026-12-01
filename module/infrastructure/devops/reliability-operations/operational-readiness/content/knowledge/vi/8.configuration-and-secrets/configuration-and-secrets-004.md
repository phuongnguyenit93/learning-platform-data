# Phân tách cấu hình giữa môi trường và hạn chế sao chép nhầm

Một dịch vụ thường chạy qua nhiều môi trường như development, test, staging và production. Các môi trường có thể dùng cùng một mã nguồn và artifact, nhưng thường cần endpoint, tài nguyên, quyền truy cập, giới hạn tải và dữ liệu khác nhau. Nếu cấu hình bị sao chép nhầm giữa các môi trường, ứng dụng test có thể ghi vào cơ sở dữ liệu production, job staging có thể gửi email thật, hoặc một secret production có thể bị đưa vào log và kho mã nguồn.

Phân tách cấu hình là năng lực vận hành cần được chứng minh trước khi đưa dịch vụ vào production. Đội ngũ phải biết cấu hình nào thuộc về môi trường nào, ai được thay đổi, giá trị được lấy từ đâu, secret được cấp và luân chuyển như thế nào, và hệ thống ngăn ra sao việc dùng nhầm tài nguyên hoặc thông tin xác thực. Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, các kiểm soát này là một phần của ORR, bảo vệ dữ liệu và bàn giao an toàn.

Mục tiêu là để cùng một artifact đã được kiểm thử có thể được triển khai có kiểm soát qua các môi trường với bộ cấu hình và quyền truy cập phù hợp cho từng nơi. Cấu hình phải có thể truy xuất, kiểm tra và khôi phục; secret phải được bảo vệ riêng; thao tác sao chép phải có giới hạn và xác minh rõ ràng.

## 1. Phân biệt cấu hình, secret và artifact

### 1.1. Cấu hình là gì?

Cấu hình là các tham số quyết định cách ứng dụng hoặc hạ tầng hoạt động trong một môi trường. Ví dụ:

- URL của API phụ thuộc, hostname, port và tên database.
- Tên queue, topic, bucket, namespace hoặc cloud resource.
- Feature flag, timeout, retry policy, batch size và giới hạn concurrency.
- Log level, sampling rate, mức cảnh báo và endpoint observability.
- Số replica, CPU/memory request và limit, autoscaling bounds.
- Chính sách CORS, callback URL, domain, locale hoặc múi giờ.

Một giá trị không phải secret chỉ vì nó nằm trong file cấu hình. Ví dụ, tên bucket hoặc hostname nội bộ có thể không phải thông tin xác thực, nhưng vẫn có thể nhạy cảm về kiến trúc và cần giới hạn quyền xem theo chính sách tổ chức.

### 1.2. Secret là gì?

Secret là thông tin có thể cấp quyền truy cập, xác thực, ký hoặc giải mã, chẳng hạn:

- Password, API key, access token, refresh token và client secret.
- Private key, certificate key pair hoặc signing key.
- Database credential, broker credential và thông tin xác thực của nhà cung cấp.
- Encryption key, recovery key và credential dùng cho backup.
- Token truy cập CI/CD, registry, cloud account hoặc hệ thống quản trị.

Secret cần được lưu trong hệ thống quản lý bí mật phù hợp, có phân quyền, audit, thời hạn hoặc quy trình luân chuyển. Không đưa secret vào source code, file cấu hình thông thường, image container, log, ticket công khai hoặc tài liệu bàn giao.

### 1.3. Artifact là gì?

Artifact là gói triển khai được tạo từ mã nguồn, ví dụ container image, binary hoặc package. Một quy trình phát hành đáng tin cậy thường xây dựng artifact một lần, xác định bằng version hoặc digest, kiểm thử và promote chính artifact đó qua các môi trường.

Không nên build lại một artifact khác cho production chỉ để nhúng endpoint hoặc secret production. Việc build lại có thể tạo khác biệt không được kiểm thử. Cấu hình môi trường nên được cung cấp tại thời điểm triển khai hoặc runtime thông qua cơ chế được quản lý, còn secret được lấy từ kho bí mật hoặc identity có phạm vi phù hợp.

### 1.4. Phân loại trước khi lưu

| Loại dữ liệu | Ví dụ | Cách quản lý |
|---|---|---|
| Cấu hình thông thường | Timeout, feature flag, tên queue | File cấu hình hoặc config service có version và review |
| Cấu hình nhạy cảm | Hostname nội bộ, topology, thông tin vận hành hạn chế | Kho cấu hình có kiểm soát quyền truy cập |
| Secret | Password, token, private key | Secret manager, vault hoặc cơ chế cấp credential an toàn |
| Artifact | Image, package, binary | Artifact registry có version, digest và provenance |
| Dữ liệu nghiệp vụ | Đơn hàng, thông tin khách hàng, giao dịch | Kho dữ liệu theo phân loại, retention và quyền truy cập |

Không dùng nhãn “config” để gom mọi loại dữ liệu vào cùng một nơi. Phân loại đúng giúp chọn cách lưu, quyền truy cập, kiểm tra và luân chuyển phù hợp.

## 2. Vì sao phải tách cấu hình theo môi trường?

### 2.1. Ngăn thao tác nhầm vào production

Một lỗi cấu hình có thể gây hậu quả lớn dù mã nguồn không thay đổi. Ví dụ, biến `DATABASE_URL` của staging trỏ tới database production; một tác vụ test chạy lệnh xóa dữ liệu trên môi trường thật; hoặc callback URL của ứng dụng production lại trỏ tới endpoint staging.

Tách môi trường giúp giảm khả năng một thao tác ở nơi này ảnh hưởng nơi khác. Ranh giới cần được thực hiện ở nhiều lớp: cloud account/project, network, database, identity, secret store, namespace, pipeline và quyền phê duyệt. Chỉ đổi tên biến môi trường hoặc thêm hậu tố `-prod` vào resource name chưa đủ để tạo ranh giới an toàn.

### 2.2. Bảo vệ dữ liệu và thông tin xác thực

Production thường chứa dữ liệu thật và credential có quyền lớn. Nếu sao chép cấu hình hoặc secret sang môi trường thấp hơn, một tài khoản test có thể trở thành đường truy cập production. Nếu dùng dữ liệu production để debug ở staging, dữ liệu cá nhân hoặc bí mật nghiệp vụ có thể bị lộ qua log, snapshot hoặc tài khoản nhiều người cùng sử dụng.

Mỗi môi trường cần có credential và danh tính riêng. Môi trường non-production chỉ được truy cập tài nguyên production khi có trường hợp sử dụng được phê duyệt, phạm vi tối thiểu, thời hạn rõ ràng và audit đầy đủ.

### 2.3. Giữ kết quả kiểm thử có ý nghĩa

Staging cần gần production về các đặc tính ảnh hưởng đến hành vi như phiên bản runtime, schema, giao thức, policy mạng và cách cấp secret. Tuy nhiên, staging phải dùng endpoint, dữ liệu và quyền riêng. Nếu staging vô tình dùng chung database hoặc queue production, kết quả kiểm thử có thể làm thay đổi trạng thái thật và không còn là kiểm thử an toàn.

Phân tách cấu hình giúp kiểm thử một artifact trong điều kiện đại diện mà không kết nối nhầm sang hệ thống thật. Mọi khác biệt có chủ đích về quy mô, quota hoặc phụ thuộc phải được ghi nhận để đánh giá giới hạn của kết quả.

## 3. Thiết kế ranh giới giữa các môi trường

### 3.1. Quy ước môi trường và định danh

Tổ chức cần định nghĩa tên môi trường chuẩn, chẳng hạn `dev`, `test`, `staging`, `production` và `dr`. Không trộn lẫn các tên `prod`, `prd`, `live` nếu chúng cùng chỉ một môi trường mà không có quy tắc ánh xạ rõ ràng.

Định danh môi trường nên nhất quán trong:

- Cloud account, subscription, project hoặc tenant.
- Network, VPC/VNet, subnet và private DNS zone.
- Kubernetes cluster, namespace và service account.
- Database, bucket, queue, topic và cache.
- Secret path, identity role và policy.
- Pipeline, approval gate, deployment record và monitoring dashboard.

Tên tài nguyên có thể chứa môi trường để dễ nhận biết, nhưng quyết định bảo vệ phải dựa trên identity, policy và ranh giới hạ tầng, không chỉ dựa vào chuỗi tên.

### 3.2. Tách tài khoản hoặc project khi phù hợp

Với hệ thống cloud, dùng account/subscription/project riêng cho production và non-production thường tạo ranh giới rõ hơn về IAM, quota, billing, network và audit. Một số tổ chức có thể dùng nhiều project trong cùng một account hoặc nhiều namespace trong cluster; khi đó cần đánh giá liệu ranh giới quyền và blast radius có đủ mạnh cho mức rủi ro hay không.

Các tài nguyên dùng chung như DNS, identity provider, artifact registry hoặc observability platform phải có owner nền tảng và mô hình phân quyền rõ. Ghi nhận dịch vụ nào phụ thuộc vào nền tảng dùng chung và cách hoạt động khi nền tảng bị gián đoạn.

### 3.3. Tách mạng và đường kết nối

Production và non-production nên có network boundary phù hợp. Kiểm soát route, firewall, security group, private endpoint và DNS để workload test không thể kết nối tùy ý tới database hoặc management endpoint production.

Nếu có kết nối cross-environment, phải nêu rõ mục đích, nguồn, đích, port/protocol, owner, thời hạn và cách audit. Tránh mở toàn bộ dải mạng chỉ để thuận tiện debug. Dùng đường truy cập quản trị được phê duyệt, có xác thực mạnh và log.

### 3.4. Tách dữ liệu và dịch vụ phụ thuộc

Mỗi môi trường nên có database, queue, bucket, cache và endpoint tích hợp riêng. Nếu một dịch vụ phụ thuộc vào nhà cung cấp bên ngoài, dùng sandbox/test tenant ở môi trường kiểm thử khi có thể. Nếu không có sandbox, cần cơ chế giả lập hoặc giới hạn hành động để không tạo giao dịch thật.

Không dùng chung một database production cho staging chỉ vì muốn dữ liệu giống nhau. Nếu cần dữ liệu đại diện, tạo bản sao đã được phê duyệt, che hoặc khử định danh, giới hạn truy cập và áp dụng retention phù hợp.

## 4. Quản lý cấu hình theo môi trường

### 4.1. Một cấu trúc cấu hình có quy tắc

Ứng dụng nên có schema cấu hình rõ ràng: tên khóa, kiểu dữ liệu, giá trị hợp lệ, mặc định, phạm vi áp dụng và cách xử lý khi thiếu. Cấu hình nên được phân nhóm theo chức năng như database, messaging, external API, observability và feature flags.

Ví dụ cấu trúc minh họa:

```yaml
app:
  environment: <environment-name>
  feature_flags:
    new_checkout: false

http:
  connect_timeout: 2s
  read_timeout: 5s
  max_retries: 2

database:
  host: <environment-specific-host>
  port: 5432
  name: <environment-specific-database>
  credential_ref: <secret-manager-reference>

messaging:
  broker_endpoint: <environment-specific-endpoint>
  topic: <environment-specific-topic>

observability:
  metrics_namespace: <environment-specific-namespace>
  log_level: INFO
```

Đây là ví dụ về cấu hình không chứa credential. `credential_ref` chỉ là tham chiếu tới secret được cấp bằng identity của môi trường; không đặt password hoặc token trực tiếp vào YAML.

### 4.2. Tách cấu hình chung và cấu hình riêng

Có thể tổ chức cấu hình thành các lớp:

1. **Defaults an toàn:** giá trị chung không phụ thuộc môi trường và không làm lộ dữ liệu.
2. **Cấu hình theo môi trường:** endpoint, resource name, feature flag và giới hạn riêng.
3. **Cấu hình runtime:** giá trị được cấp từ deployment platform hoặc config service.
4. **Secret reference:** định danh tham chiếu tới kho bí mật, được phân quyền theo workload.

Tránh sao chép toàn bộ file production để tạo staging rồi sửa vài dòng. Cách đó dễ để sót endpoint hoặc secret production. Nên tạo cấu hình từ schema và template chuẩn, sau đó khai báo các giá trị riêng theo môi trường. Những giá trị nhạy cảm phải được lấy từ secret store, không kế thừa từ file môi trường khác.

### 4.3. Quy định thứ tự ưu tiên

Nếu ứng dụng nhận cấu hình từ nhiều nguồn như defaults, file, environment variables, config service và command-line arguments, phải định nghĩa thứ tự ưu tiên rõ ràng. Ghi lại nguồn cuối cùng của từng giá trị quan trọng hoặc cung cấp cơ chế hiển thị cấu hình đã resolve ở dạng đã che secret.

Thứ tự không rõ có thể khiến đội vận hành sửa file nhưng ứng dụng vẫn dùng biến môi trường cũ. Khi điều tra, cần xác minh giá trị thực sự được ứng dụng nạp, thời điểm nạp và liệu thay đổi có cần restart hoặc reload hay không.

### 4.4. Kiểm tra schema và giá trị hợp lệ

Trước khi triển khai, kiểm tra cấu hình theo schema:

- Khóa bắt buộc có tồn tại và đúng kiểu dữ liệu.
- Endpoint thuộc môi trường mục tiêu và domain được cho phép.
- Port, timeout, retry, pool size và concurrency nằm trong giới hạn.
- Feature flag không bật ngoài phạm vi đã phê duyệt.
- Không có khóa không được nhận diện hoặc cấu hình lỗi thời.
- Secret chỉ xuất hiện dưới dạng reference hoặc được inject từ secret provider.
- Giá trị không chứa placeholder chưa được thay thế.

Nếu cấu hình thiếu hoặc không hợp lệ, nên fail fast trong pipeline hoặc lúc khởi động thay vì dùng giá trị mặc định nguy hiểm. Với cấu hình ảnh hưởng tới dữ liệu hoặc bảo mật, không nên âm thầm fallback sang production endpoint hoặc credential dùng chung.

## 5. Quản lý secret an toàn

### 5.1. Lưu secret trong hệ thống chuyên dụng

Secret nên được lưu trong secret manager hoặc vault có khả năng xác thực workload, kiểm soát quyền, mã hóa, audit và luân chuyển. Mỗi môi trường có path, namespace hoặc secret object riêng. Không đặt secret trong Git, file `.env` được commit, image layer, build argument, log, chat hoặc tài liệu hướng dẫn.

File `.env` có thể hữu ích cho phát triển cục bộ nếu được loại khỏi version control, giới hạn quyền file và dùng giá trị test không nhạy cảm. Không dùng file này làm kho lưu secret production hoặc chia sẻ qua kênh không được bảo vệ.

### 5.2. Dùng identity thay cho credential dài hạn

Khi nền tảng hỗ trợ, ưu tiên workload identity, managed identity hoặc cơ chế cấp token ngắn hạn. Workload xác thực bằng danh tính được gắn với môi trường và nhận quyền đúng phạm vi. Cách này giảm việc phân phối access key tĩnh và hỗ trợ thu hồi quyền tập trung.

Nếu buộc phải dùng credential tĩnh, cần có owner, mục đích, phạm vi quyền tối thiểu, nơi lưu, thời hạn, lịch luân chuyển và quy trình thu hồi. Không dùng chung một credential giữa dev, staging và production.

### 5.3. Phân quyền theo môi trường và workload

Một service account của staging chỉ nên đọc secret staging cần thiết. Nó không nên có quyền liệt kê hoặc đọc toàn bộ secret production. Production workload cũng chỉ nhận các secret cần cho chức năng của nó, thay vì quyền quản trị toàn bộ vault.

Áp dụng least privilege, tách người quản trị kho bí mật khỏi người triển khai ứng dụng khi phù hợp, bật audit log và xem xét quyền định kỳ. Quyền break-glass cần có phê duyệt, thời hạn ngắn, giám sát và ghi nhận sau khi sử dụng.

### 5.4. Inject secret vào runtime

Các cách phổ biến gồm:

- Ứng dụng lấy secret trực tiếp từ secret manager bằng workload identity.
- CSI driver hoặc external secrets controller đồng bộ secret vào workload theo policy.
- Nền tảng triển khai inject secret vào process hoặc volume được bảo vệ.

Chọn cách phù hợp với khả năng reload, rotation, audit và ranh giới bảo mật. Hạn chế truyền secret qua command-line arguments vì có thể xuất hiện trong process list hoặc log. Tránh ghi secret ra file tạm không được bảo vệ.

### 5.5. Luân chuyển và thu hồi

Quy trình rotation cần xác định cách tạo credential mới, cập nhật secret store, chuyển workload, xác minh kết nối, thu hồi credential cũ và xử lý nếu bước chuyển thất bại. Với hệ thống hỗ trợ overlap, có thể duy trì credential cũ trong thời gian ngắn để tránh gián đoạn; thời gian overlap và quyền của credential cũ phải được giới hạn.

Certificate cũng cần được theo dõi hạn dùng, issuer, SAN, private key location và quy trình gia hạn. Khi secret nghi bị lộ, ưu tiên thu hồi hoặc rotate, điều tra phạm vi sử dụng, kiểm tra audit và xác minh credential cũ không còn hiệu lực.

## 6. Ngăn sao chép nhầm giữa môi trường

### 6.1. Không dùng production config làm template cho môi trường thấp hơn

Một nguyên tắc an toàn là cấu hình non-production phải được tạo từ template chuẩn và giá trị riêng của môi trường. Không tải file cấu hình production rồi sửa hostname hoặc credential bằng tay để tạo staging. Cách sao chép này dễ giữ lại endpoint, bucket, queue, callback URL hoặc feature flag production.

Nếu cần tham chiếu cấu hình production để so sánh, dùng công cụ diff có kiểm soát quyền, che secret và chỉ lấy các trường được phép. Không xuất toàn bộ secret hoặc dữ liệu nhạy cảm ra máy cá nhân để so sánh.

### 6.2. Allowlist và denylist endpoint

Pipeline có thể kiểm tra endpoint theo allowlist của môi trường. Ví dụ, cấu hình staging chỉ được phép tham chiếu domain và resource ID thuộc staging; production chỉ được phép tham chiếu tài nguyên production đã đăng ký. Có thể dùng denylist để chặn các domain hoặc IP production trong test, nhưng allowlist thường dễ quản trị hơn khi danh mục tài nguyên rõ.

Kiểm tra cần xét cả hostname sau khi phân giải, CNAME, private endpoint và redirect. Chỉ kiểm tra chuỗi `https://...` có thể bỏ sót trường hợp hostname alias trỏ tới production.

### 6.3. Kiểm tra resource ID và account/project

Không chỉ kiểm tra tên tài nguyên. Pipeline nên đối chiếu account, subscription, project, region, tenant, database ID hoặc cloud resource ID với môi trường được chọn. Một resource có tên `orders-staging` vẫn có thể nằm trong account production hoặc dùng role production.

Đối với Terraform hoặc IaC, tách state và quyền apply theo môi trường. Không để pipeline staging dùng credential có quyền ghi vào state hoặc tài nguyên production. Các thao tác destroy hoặc replace tài nguyên quan trọng cần approval và policy guardrail riêng.

### 6.4. Xác nhận môi trường tại runtime

Ứng dụng có thể log environment name, build version và config revision khi khởi động, nhưng không log secret hoặc giá trị nhạy cảm. Health/info endpoint nội bộ có thể hiển thị metadata đã được phép để hỗ trợ điều tra. Không để client public truy cập endpoint này nếu nó tiết lộ cấu trúc nội bộ.

Khi thực hiện thao tác phá hủy hoặc ghi dữ liệu, có thể yêu cầu kiểm tra chéo environment ID, account ID và resource label trước khi cho phép. Với thao tác quản trị quan trọng, cần xác nhận rõ môi trường và hiển thị cảnh báo nổi bật.

## 7. Quy trình promotion cấu hình và artifact

### 7.1. Phân biệt build, config và deploy

Quy trình nên tách ba hoạt động:

1. **Build:** tạo artifact từ commit đã xác định, tạo checksum/digest và provenance.
2. **Validate config:** kiểm tra schema, policy, endpoint, resource ID và secret reference cho môi trường đích.
3. **Deploy/promote:** triển khai đúng artifact đã kiểm thử với bộ cấu hình và quyền của môi trường đích.

Artifact được promote nên giữ nguyên digest giữa staging và production. Nếu có khác biệt về artifact, cần một lần build và kiểm thử mới có dấu vết, không thay đổi âm thầm trong bước deploy.

### 7.2. Review thay đổi cấu hình

Mỗi thay đổi cấu hình nên có mục đích, owner, môi trường, giá trị trước/sau ở dạng không lộ secret, tác động dự kiến, cách kiểm tra và rollback. Thay đổi ảnh hưởng tới database, DNS, network, identity hoặc feature flag quan trọng cần review bởi owner chuyên môn.

Không đưa giá trị secret vào pull request. Với secret rotation, review tham chiếu, policy và quy trình, còn giá trị bí mật được nhập qua secret manager theo cơ chế bảo vệ.

### 7.3. Approval gate theo môi trường

Development và test có thể triển khai tự động trong giới hạn quyền. Staging có thể yêu cầu kiểm tra tích hợp và xác nhận kết quả. Production nên có approval gate phù hợp với mức rủi ro, người phê duyệt, change record và kiểm tra điều kiện trước khi deploy.

Approval phải gắn với artifact, commit, config revision và môi trường cụ thể. Không dùng một phê duyệt chung cho một gói thay đổi khác sau khi nội dung đã thay đổi.

### 7.4. Rollback cấu hình

Cấu hình nên có version hoặc lịch sử thay đổi để có thể xác định giá trị trước đó. Tuy nhiên, rollback không phải lúc nào cũng an toàn: giá trị cũ có thể chứa endpoint đã ngừng, secret đã bị thu hồi hoặc schema không còn tương thích.

Runbook cần xác định trường nào có thể rollback tự động, trường nào cần phê duyệt, cách xác minh giá trị khôi phục và cách xử lý khi secret đã rotation. Với thay đổi dữ liệu hoặc quyền, có thể cần forward-fix thay vì quay về cấu hình cũ.

## 8. Ví dụ cấu hình theo môi trường

### 8.1. Bảng so sánh minh họa

| Thành phần | Development | Staging | Production |
|---|---|---|---|
| Cloud account/project | Dev account | Pre-prod account | Prod account riêng |
| Database | DB dev, dữ liệu giả lập | DB staging, dữ liệu tổng hợp/đã khử định danh | DB production, dữ liệu thật |
| Message broker | Broker dev | Broker staging | Broker production |
| External API | Mock hoặc sandbox | Sandbox của nhà cung cấp | Endpoint production |
| Secret | Credential test riêng | Credential staging riêng | Secret production riêng, quyền tối thiểu |
| Network | Giới hạn theo dev | Tách pre-prod | Policy production chặt, audit đầy đủ |
| Logging | Debug có kiểm soát, không chứa secret | Gần production | Mức log phù hợp, dữ liệu nhạy cảm được bảo vệ |
| Approval | Tự động theo policy | Gate kiểm thử | Approval theo change và rủi ro |

Bảng là ví dụ thiết kế. Một số hệ thống có thêm QA, performance, DR hoặc sandbox riêng. Mục tiêu là mô tả ranh giới và cách xác minh, không áp dụng tên môi trường cứng nhắc.

### 8.2. Cấu hình Kubernetes minh họa

Có thể dùng ConfigMap cho cấu hình không bí mật và Secret hoặc external secret provider cho thông tin xác thực. Mỗi namespace và service account cần được phân quyền theo môi trường.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-api-config
  namespace: order-staging
data:
  APP_ENV: "staging"
  DATABASE_HOST: "orders-db.staging.internal"
  DATABASE_NAME: "orders_staging"
  MESSAGE_TOPIC: "orders-staging"
---
apiVersion: v1
kind: Secret
metadata:
  name: order-api-credentials
  namespace: order-staging
type: Opaque
stringData:
  # Giá trị minh họa; secret thực phải được cấp qua secret manager.
  DATABASE_PASSWORD: "<injected-at-deploy-time>"
```

Ví dụ cho thấy namespace và endpoint mang định danh staging. Trong production, dùng namespace và resource riêng, secret reference riêng, service account riêng và policy ngăn workload staging đọc secret production. Không commit giá trị secret thật vào manifest; với môi trường production nên cân nhắc external secrets hoặc CSI integration để secret được lấy trực tiếp từ kho bí mật.

Trước khi apply, xác minh context và namespace:

```bash
kubectl config current-context
kubectl config view --minify
kubectl get namespace
kubectl diff -f deployment.yaml
```

Các lệnh này chỉ hỗ trợ xác minh context và khác biệt dự kiến; chúng không thay thế approval hoặc policy. Trong pipeline, context và credentials nên được thiết lập rõ ràng theo môi trường, không phụ thuộc vào context mặc định của máy kỹ sư.

### 8.3. Cấu hình Terraform theo môi trường

Một mô hình IaC có thể dùng module chung và biến riêng theo môi trường:

```text
infra/
  modules/
    order-api/
  environments/
    dev/
      main.tf
      values.tfvars
    staging/
      main.tf
      values.tfvars
    production/
      main.tf
      values.tfvars
```

Mỗi môi trường cần state backend, identity và quyền apply riêng. File biến không nên chứa secret; dùng reference tới secret manager hoặc cơ chế cấp identity. Không chia sẻ state production với pipeline staging nếu điều đó cho phép pipeline staging đọc hoặc sửa tài nguyên production.

## 9. Dữ liệu kiểm thử và sao chép an toàn

### 9.1. Không sao chép dữ liệu production tùy tiện

Database dump, snapshot, object backup và log production có thể chứa dữ liệu cá nhân, thông tin thanh toán, token, email hoặc dữ liệu nghiệp vụ nhạy cảm. Sao chép nguyên trạng sang staging làm mở rộng phạm vi truy cập và retention ngoài mục đích ban đầu.

Ưu tiên dữ liệu tổng hợp hoặc synthetic data. Nếu cần dữ liệu gần thực tế, thực hiện masking hoặc de-identification theo chính sách, đánh giá khả năng tái nhận diện, giới hạn quyền truy cập, mã hóa khi truyền/lưu và đặt thời hạn xóa. Không coi việc đổi tên cột hoặc che một vài trường là đủ nếu dữ liệu vẫn có thể nhận diện cá nhân qua tổ hợp thuộc tính.

### 9.2. Kiểm soát bản sao backup và snapshot

Backup production phải có chính sách truy cập riêng. Không copy snapshot sang account non-production chỉ để tiện debug nếu chưa có phê duyệt, xử lý dữ liệu và kiểm soát khóa. Nếu cần bản sao, dùng quy trình tạo bản sao đã khử định danh, theo dõi người thực hiện, đích đến, mục đích và thời điểm xóa.

Đảm bảo bản sao staging không thể ghi ngược vào production hoặc dùng chung key/credential có quyền production. Sau khi hoàn thành, xóa dữ liệu tạm theo retention và lưu dấu vết xác nhận.

### 9.3. Mock và sandbox cho tích hợp bên ngoài

Trong development/test, dùng mock server hoặc sandbox tenant để tránh tạo thanh toán, gửi email, gửi SMS hoặc cập nhật dữ liệu thật. Mock phải mô phỏng các trường hợp lỗi quan trọng như timeout, rate limit, duplicate callback và lỗi xác thực; chỉ mock happy path sẽ bỏ sót rủi ro vận hành.

Staging nên dùng sandbox của nhà cung cấp nếu có. Nếu buộc phải gọi endpoint thật, cần allowlist chức năng, tài khoản thử riêng, hạn mức, dữ liệu không nhạy cảm và approval rõ ràng. Ghi rõ hành động nào có thể tạo tác động thật.

## 10. Kiểm tra tự động và guardrail

### 10.1. Kiểm tra schema và placeholder

Pipeline nên từ chối cấu hình nếu còn placeholder, khóa bắt buộc thiếu, kiểu dữ liệu sai hoặc giá trị không nằm trong danh mục được phép. Kiểm tra cả file cấu hình, biến môi trường, manifest, Helm values và IaC plan.

### 10.2. Phát hiện secret bị đưa vào repository

Sử dụng secret scanning ở pre-commit, pull request và CI. Khi phát hiện secret, không chỉ xóa dòng khỏi commit mới nhất: secret đã commit cần được xem là có khả năng lộ, phải rotate hoặc revoke, kiểm tra lịch sử và audit theo quy trình ứng phó. Không đưa giá trị secret vào output của scanner hoặc ticket không bảo vệ.

### 10.3. Policy-as-code

Policy có thể kiểm tra:

- Workload staging không tham chiếu account, database, bucket hoặc hostname production.
- Service account non-production không có role production.
- Production secret chỉ được workload được phê duyệt truy cập.
- Resource có tag environment và owner hợp lệ.
- Storage nhạy cảm có encryption, retention và access policy phù hợp.
- Public endpoint hoặc quyền rộng cần ngoại lệ được phê duyệt.
- Artifact được triển khai đúng digest đã qua kiểm thử.

Policy cần dựa trên định danh thực tế như account ID, resource ID, role và network boundary; không chỉ dựa trên tên resource. Có thể dùng chế độ cảnh báo trong giai đoạn đầu để xử lý false positive, sau đó chuyển các kiểm soát quan trọng sang chế độ chặn.

### 10.4. Kiểm tra drift và cấu hình runtime

Định kỳ so sánh desired state với actual state. Khi có drift, xác định đó là thay đổi được phê duyệt, thao tác khẩn cấp hay cấu hình ngoài kiểm soát. Không tự động ghi đè một thay đổi production đang phục vụ khôi phục khi chưa hiểu tác động.

Có thể xuất cấu hình runtime đã resolve để điều tra, nhưng phải mask secret và giới hạn quyền xem. Ghi lại config revision, artifact digest và thời điểm reload để liên kết hành vi ứng dụng với phiên bản cấu hình.

## 11. Quy trình thay đổi cấu hình an toàn

1. **Tạo yêu cầu:** nêu dịch vụ, môi trường, lý do, owner và tài nguyên bị ảnh hưởng.
2. **Phân loại dữ liệu:** xác định thay đổi là config thông thường, cấu hình nhạy cảm, secret hay dữ liệu nghiệp vụ.
3. **Sửa đúng nguồn:** thay đổi file hoặc config service có version; cập nhật secret qua secret manager.
4. **Review:** kiểm tra giá trị, phạm vi, endpoint, account, resource ID, quyền và tác động.
5. **Validate:** chạy schema validation, secret scan, policy check và diff theo môi trường.
6. **Approve:** yêu cầu phê duyệt theo mức rủi ro, đặc biệt với production và thay đổi bảo mật/dữ liệu.
7. **Deploy:** promote artifact đã xác định cùng config revision phù hợp; không sao chép thủ công file production sang môi trường khác.
8. **Verify:** kiểm tra ứng dụng đã nạp đúng config, kết nối đúng endpoint, không dùng nhầm secret và metric ổn định.
9. **Rollback hoặc forward-fix:** thực hiện theo runbook, xác minh trạng thái sau thao tác.
10. **Record:** lưu người thay đổi, người duyệt, revision, môi trường, kết quả và phát hiện.

Thay đổi secret có thể cần quy trình riêng để không lộ giá trị trong review hoặc log. Thay đổi quyền truy cập cần kiểm tra cả quyền cấp mới lẫn quyền cũ đã được thu hồi.

## 12. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Mô hình môi trường | Sơ đồ account/project, network, namespace và resource boundary | Lần theo một workload từ identity tới database/queue đích |
| Cấu hình | Schema, config repository, version và quy tắc precedence | Kiểm tra giá trị đã resolve trong môi trường với secret được mask |
| Secret | Secret manager path, IAM policy, audit và rotation procedure | Xác minh workload chỉ đọc secret đúng môi trường; kiểm tra rotation drill |
| Pipeline | Artifact digest, config revision, validation và approval record | Đối chiếu cùng artifact giữa staging và production promotion |
| Guardrail | Secret scan, policy-as-code, endpoint allowlist và environment checks | Thử cấu hình sai trong môi trường kiểm thử và xác nhận pipeline chặn |
| Dữ liệu | Data classification, masking procedure, retention và access log | Xác minh bản sao staging không chứa dữ liệu production chưa xử lý |
| Runtime | Deployment manifest, service account, config reload và log masking | Kiểm tra workload kết nối đúng endpoint và không lộ secret |
| Khôi phục | Config history, secret rotation/rollback runbook và owner | Diễn tập khôi phục cấu hình mà không dùng credential đã thu hồi |

Bằng chứng phải gắn với đúng dịch vụ, môi trường, artifact và thời điểm. Ảnh chụp một file cấu hình không đủ nếu không biết file đó được nạp vào workload nào. Cần kết hợp repository, deployment record, runtime metadata và kết quả kiểm tra.

## 13. Ví dụ: ngăn staging kết nối nhầm database production

Giả sử Order API có development, staging và production. Một thay đổi gần đây sao chép file `application-production.yml` để tạo cấu hình staging. Người thực hiện đổi hostname database nhưng quên thay `DATABASE_NAME` và secret reference. Khi deploy, staging có thể dùng credential production hoặc truy cập nhầm database thật.

**Phòng ngừa:** cấu hình staging được sinh từ template chung và values riêng của staging. Database hostname, database ID và secret reference đều thuộc staging. Service account staging chỉ có quyền đọc secret staging. Network policy không cho workload staging kết nối database production.

**Kiểm tra pipeline:** policy đối chiếu account ID, hostname sau DNS resolution, database resource ID và secret path với môi trường đích. Pipeline từ chối nếu phát hiện endpoint hoặc role production trong cấu hình staging. Secret scanner kiểm tra repository và manifest để phát hiện credential bị commit.

**Kiểm tra runtime:** ứng dụng báo environment, artifact digest và config revision trong log khởi động đã che dữ liệu nhạy cảm. Health check xác minh kết nối tới database staging và truy vấn một bản ghi synthetic. Không log connection string hoặc password.

**Ứng phó nếu phát hiện sau deploy:** dừng rollout hoặc tắt workload staging, chặn network path nếu cần, xác định liệu credential production đã được đọc hoặc sử dụng, rotate secret nếu có nguy cơ lộ, kiểm tra audit và database logs, sau đó deploy cấu hình đã sửa. Ghi sự cố và cập nhật guardrail để ngăn lặp lại.

**Bằng chứng ORR:** lưu policy test cho cấu hình sai, kết quả kiểm tra IAM, network rule, deployment metadata, audit log và runbook ứng phó. Người đánh giá có thể xác nhận staging không thể ghi vào database production bằng một kiểm tra có kiểm soát.

## 14. Những sai lầm thường gặp

**Sao chép file production rồi sửa vài giá trị.** Có thể sót endpoint, secret reference, callback hoặc feature flag. Tạo cấu hình từ template chuẩn và values riêng của môi trường.

**Dùng chung secret giữa các môi trường.** Một môi trường bị xâm nhập có thể mở đường tới production. Cấp identity và secret riêng, quyền tối thiểu và rotation độc lập.

**Đặt secret trong image hoặc build argument.** Secret có thể tồn tại trong image layer, build log hoặc cache. Lấy secret ở runtime từ kho được bảo vệ.

**Chỉ dựa vào tên tài nguyên.** Tên `db-staging` không chứng minh resource nằm trong account staging. Kiểm tra account, project, resource ID, network và identity.

**Dùng dữ liệu production không xử lý trong staging.** Điều này mở rộng phạm vi dữ liệu nhạy cảm. Dùng synthetic data hoặc quy trình masking đã được phê duyệt.

**Không kiểm tra cấu hình runtime.** File trong repository có thể khác giá trị được inject hoặc override khi chạy. Kiểm tra config đã resolve và che secret.

**Rollback cấu hình mà không xét secret rotation.** Credential cũ có thể đã bị thu hồi. Runbook cần phân biệt rollback config với khôi phục secret và quyền.

**Không có guardrail tự động.** Review thủ công dễ bỏ sót endpoint hoặc resource ID. Kết hợp schema validation, allowlist, policy-as-code và kiểm tra runtime.

**Dùng một approval cho nhiều nội dung khác nhau.** Nếu artifact hoặc config thay đổi sau phê duyệt, approval cũ không còn đại diện. Gắn approval với revision và môi trường cụ thể.

## 15. Checklist phân tách cấu hình trước production

### Môi trường và ranh giới

- [ ] Có tên và định danh môi trường chuẩn.
- [ ] Production và non-production có ranh giới account/project, network và identity phù hợp.
- [ ] Database, queue, bucket và endpoint tích hợp được tách theo môi trường.
- [ ] Kết nối cross-environment có mục đích, owner, phạm vi và audit.
- [ ] Tài nguyên dùng chung có owner và mô hình hỗ trợ rõ ràng.

### Cấu hình và artifact

- [ ] Có schema, giá trị hợp lệ và thứ tự ưu tiên cấu hình.
- [ ] Cấu hình riêng theo môi trường được quản lý có version và review.
- [ ] Artifact được build một lần và promote theo digest đã xác minh.
- [ ] Pipeline kiểm tra endpoint, account, resource ID và placeholder.
- [ ] Cấu hình runtime có thể truy xuất nhưng secret được mask.
- [ ] Rollback config có quy trình và kiểm tra tương thích.

### Secret và dữ liệu

- [ ] Secret nằm trong secret manager hoặc cơ chế bảo vệ tương đương.
- [ ] Mỗi môi trường/workload có identity và quyền tối thiểu riêng.
- [ ] Có rotation, revoke, audit và break-glass procedure.
- [ ] Không có secret trong Git, image, build log, command line hoặc tài liệu.
- [ ] Dữ liệu staging là synthetic hoặc đã được xử lý theo chính sách.
- [ ] Snapshot và backup không được sao chép tùy tiện sang môi trường thấp hơn.

### Kiểm soát và bằng chứng

- [ ] Có secret scanning, schema validation và policy-as-code.
- [ ] Có kiểm tra desired/actual state và drift.
- [ ] Có approval gate gắn với artifact/config revision cụ thể.
- [ ] Có kiểm thử chứng minh staging không thể truy cập tài nguyên production ngoài phạm vi.
- [ ] Có dashboard, runbook và owner cho lỗi cấu hình/secret.
- [ ] Phát hiện còn mở có owner, thời hạn và biện pháp giảm thiểu.

## 16. Duy trì cấu hình và secret trong vòng đời dịch vụ

Khi thêm môi trường, thay đổi nhà cung cấp, đổi database, chuyển vùng, thêm workload hoặc cập nhật quyền, service owner cần rà soát cấu hình và secret liên quan. Mỗi thay đổi phải cập nhật nguồn có thẩm quyền và kiểm tra lại ranh giới. Secret cần được rotation theo chính sách và khi có dấu hiệu lộ; quyền không còn cần thiết phải được thu hồi.

Định kỳ rà soát secret không còn sử dụng, credential sắp hết hạn, role quá rộng, endpoint không còn hợp lệ, config drift và tài nguyên cross-environment. Tự động hóa có thể phát hiện và tạo công việc cho owner, nhưng thao tác thu hồi hoặc thay đổi production cần có quy trình phù hợp với tác động.

Hồ sơ dịch vụ nên liên kết tới config repository, secret manager path, owner, pipeline, policy, dashboard và runbook mà không tiết lộ giá trị bí mật. Khi người nhận bàn giao có thể xác định cấu hình nào thuộc môi trường nào, cách lấy secret đúng quyền và cách xác minh ứng dụng kết nối đúng tài nguyên, đội ngũ có cơ sở tốt hơn để vận hành an toàn và xử lý sự cố.

Phân tách cấu hình không phải một lần đổi tên file. Đó là tập hợp ranh giới kỹ thuật, quy tắc quản lý, kiểm tra tự động, phê duyệt và bằng chứng vận hành. Khi các lớp này hoạt động cùng nhau, cùng một artifact có thể đi qua các môi trường một cách nhất quán mà không kéo theo dữ liệu hoặc quyền truy cập của môi trường khác.
