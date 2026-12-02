# Luân chuyển, thu hồi thông tin xác thực và xử lý bí mật bị lộ

Infrastructure as Code (IaC) thường tạo và cấu hình tài nguyên cần dùng thông tin xác thực: mật khẩu database, API token, khóa truy cập cloud, SSH key, chứng thư TLS và khóa mã hóa. Những giá trị này cho phép một danh tính hoặc dịch vụ thực hiện hành động được cấp quyền. Nếu bị lộ, thông tin xác thực có thể trở thành đường truy cập trực tiếp vào hạ tầng và dữ liệu.

Quản lý bí mật vì vậy không dừng ở việc cất giá trị vào một secret manager. Nhóm cần biết bí mật nào đang tồn tại, hệ thống nào sử dụng, ai sở hữu, khi nào cần luân chuyển, cách thu hồi khẩn cấp và cách xác minh giá trị cũ không còn được chấp nhận. Khi một secret bị lộ, phải xử lý như một sự cố bảo mật: giới hạn khả năng sử dụng, thay thế thông tin xác thực, cập nhật consumer, điều tra phạm vi ảnh hưởng và ngăn lặp lại.

Bài học này phân biệt luân chuyển (rotation), thay thế (replacement) và thu hồi (revocation), hướng dẫn quy trình rotation có kiểm soát và trình bày cách phối hợp giữa secret manager, IaC, CI/CD và ứng dụng.

## 1. Thông tin xác thực và bí mật là gì?

**Secret** là dữ liệu cần được bảo vệ vì người sở hữu nó có thể dùng để xác thực, cấp quyền, giải mã hoặc ký dữ liệu. **Credential** là thông tin xác thực được dùng để chứng minh danh tính hoặc quyền truy cập. Trong vận hành, hai khái niệm thường giao nhau.

Các loại thường gặp:

- **Mật khẩu:** xác thực người dùng, tài khoản dịch vụ hoặc database.
- **API token:** cho phép ứng dụng gọi một API trong phạm vi quyền được cấp.
- **Cloud access key:** xác thực workload hoặc người dùng với tài khoản cloud.
- **SSH private key:** xác thực khi kết nối tới máy chủ hoặc hệ thống quản trị.
- **TLS certificate và private key:** xác thực endpoint và thiết lập kênh truyền được bảo vệ.
- **Signing key:** ký artifact, token hoặc thông điệp để bên nhận kiểm tra nguồn gốc và tính toàn vẹn.
- **Encryption key:** mã hóa hoặc giải mã dữ liệu.
- **Connection string:** có thể chứa hostname, username, password hoặc token để kết nối dịch vụ.

Không phải mọi thông tin cấu hình đều là secret. Tên resource, region hoặc endpoint công khai có thể không cần bảo vệ như mật khẩu. Tuy nhiên, một chuỗi kết nối có thể chứa cả thông tin định tuyến lẫn credential, vì vậy cần phân loại theo nội dung thực tế.

## 2. Vòng đời của một secret

Một secret có vòng đời từ lúc được tạo đến khi không còn được sử dụng và bị thu hồi hoặc hủy an toàn.

~~~mermaid
flowchart TD
    A["Xác định nhu cầu và owner"] --> B["Tạo credential"]
    B --> C["Lưu trong secret manager"]
    C --> D["Cấp cho workload theo quyền tối thiểu"]
    D --> E["Theo dõi việc sử dụng và thời hạn"]
    E --> F{"Đến kỳ rotation hoặc có dấu hiệu lộ?"}
    F -- "Rotation định kỳ" --> G["Tạo giá trị mới và chuyển consumer"]
    F -- "Bị lộ / nghi bị lộ" --> H["Contain và revoke khẩn cấp"]
    G --> I["Xác minh consumer dùng giá trị mới"]
    H --> J["Cấp credential thay thế và điều tra"]
    I --> K["Thu hồi giá trị cũ"]
    J --> K
    K --> L["Ghi audit và cập nhật inventory"]
~~~

Mỗi secret cần có thông tin quản lý tối thiểu:

| Thuộc tính | Ý nghĩa |
|---|---|
| Secret identifier | Tên hoặc định danh trong secret manager |
| Owner | Nhóm chịu trách nhiệm |
| Purpose | Dịch vụ hoặc chức năng sử dụng |
| Consumers | Ứng dụng, pipeline hoặc người dùng đang phụ thuộc |
| Scope | Tài khoản, API, database hoặc resource được truy cập |
| Created / last rotated | Thời điểm tạo và luân chuyển gần nhất |
| Expiry / rotation policy | Hạn dùng hoặc quy tắc rotation |
| Access policy | Danh tính nào được đọc, cập nhật hoặc thu hồi |
| Incident procedure | Cách vô hiệu hóa và cấp lại khi có sự cố |

Nếu không biết secret đang được dùng ở đâu, rotation có thể làm gián đoạn dịch vụ hoặc để sót một consumer vẫn dùng credential cũ. Inventory và quan hệ phụ thuộc là cơ sở để thay thế có kiểm soát.

## 3. Phân biệt rotation, replacement và revocation

Ba thao tác thường được nhắc cùng nhau nhưng có mục đích khác nhau.

**Rotation (luân chuyển)** là quy trình thay giá trị hiện tại bằng giá trị mới theo kế hoạch, đồng thời chuyển các consumer sang dùng giá trị mới và thu hồi giá trị cũ. Rotation có thể diễn ra định kỳ hoặc sau một sự kiện rủi ro.

**Replacement (thay thế)** là cấp một credential hoặc key mới để thay credential cũ. Replacement là một phần của rotation, nhưng cũng có thể xảy ra khi đổi nhà cung cấp, thay thuật toán, đổi danh tính workload hoặc tái cấu trúc quyền.

**Revocation (thu hồi)** là làm cho credential cũ không còn được chấp nhận. Có thể thực hiện bằng cách deactivate key, xóa token, disable user, revoke certificate hoặc loại bỏ quyền truy cập. Revocation cần thiết khi secret bị lộ hoặc không còn được phép sử dụng.

| Thao tác | Câu hỏi chính | Ví dụ |
|---|---|---|
| Rotation | Làm sao chuyển consumer sang giá trị mới an toàn? | Đổi mật khẩu database theo lịch |
| Replacement | Credential mới nào sẽ đảm nhiệm vai trò cũ? | Tạo API key mới hoặc cấp certificate mới |
| Revocation | Làm sao vô hiệu hóa giá trị cũ? | Disable access key bị lộ |
| Expiration | Khi nào credential tự hết hiệu lực? | Token có thời hạn ngắn |
| Deletion | Khi nào xóa bản ghi hoặc material đã hết nhu cầu? | Xóa secret version theo retention sau khi đã xác minh không còn dùng |

Xóa một secret khỏi giao diện quản trị hoặc repository không đồng nghĩa credential đã bị thu hồi. Nếu token vẫn còn hiệu lực ở hệ thống cấp, người có token vẫn có thể sử dụng nó.

## 4. Thiết kế rotation để hạn chế gián đoạn

Rotation cần tính đến cách dịch vụ xác thực credential. Một số hệ thống cho phép nhiều credential cùng hợp lệ trong một khoảng thời gian; một số hệ thống chỉ cho phép một mật khẩu hiện hành. Cách triển khai phải phù hợp với khả năng của hệ thống đích.

Một quy trình rotation có overlap thường gồm:

1. Tạo credential mới trong hệ thống cấp.
2. Lưu giá trị mới vào secret manager dưới một version mới.
3. Cho phép cả credential cũ và mới hoạt động trong khoảng chuyển tiếp nếu hệ thống hỗ trợ.
4. Cập nhật consumer để lấy hoặc sử dụng version mới.
5. Triển khai lần lượt các consumer và xác minh kết nối.
6. Kiểm tra log xác thực để xác nhận không còn consumer dùng credential cũ.
7. Thu hồi credential cũ.
8. Xác minh credential cũ bị từ chối và dịch vụ vẫn hoạt động.
9. Ghi lại thời điểm, owner, version và kết quả.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant P as Provider / Identity System
    participant S as Secret Manager
    participant A as Application
    O->>P: Tạo credential mới
    P-->>O: Trả credential mới
    O->>S: Lưu version mới
    O->>A: Chuyển consumer sang version mới
    A->>P: Xác thực bằng credential mới
    P-->>A: Xác thực thành công
    O->>P: Thu hồi credential cũ
    A->>P: Kiểm tra hoạt động tiếp
~~~

Không phải hệ thống nào cũng hỗ trợ hai credential song song. Nếu chỉ có một credential hợp lệ tại một thời điểm, cần có kế hoạch bảo trì, cơ chế chuyển đổi nhanh hoặc tạo danh tính dịch vụ thứ hai để thực hiện cutover.

### Ví dụ: rotation mật khẩu database

Một số database cho phép một user có một mật khẩu hiện hành. Nếu đổi mật khẩu ngay, ứng dụng chưa được cập nhật có thể mất kết nối. Có thể dùng hai database user có quyền tương đương trong giai đoạn chuyển đổi:

- Tạo user mới với quyền tối thiểu cần thiết.
- Lưu credential mới trong secret manager.
- Cập nhật một nhóm application instance để dùng user mới.
- Xác minh connection pool và truy vấn hoạt động.
- Chuyển toàn bộ instance còn lại.
- Kiểm tra không còn kết nối từ user cũ.
- Disable user cũ rồi xóa theo chính sách.

Hai user phải có quyền tương đương đúng nhu cầu ứng dụng, không nên cấp quyền quản trị rộng chỉ để rotation thuận tiện. Cần kiểm tra transaction đang mở, connection pool, job nền và consumer không phải ứng dụng chính.

## 5. Khi nào cần rotation định kỳ và khi nào cần rotation khẩn cấp?

Rotation định kỳ giúp giảm thời gian một credential có thể bị lạm dụng nếu bị sao chép mà chưa bị phát hiện. Tuy nhiên, đặt lịch quá dày có thể làm tăng lỗi vận hành nếu consumer không hỗ trợ cập nhật tự động.

Chính sách rotation nên dựa trên:

- Mức độ nhạy cảm của dữ liệu được truy cập.
- Quyền và phạm vi ảnh hưởng của credential.
- Thời hạn hỗ trợ của hệ thống cấp.
- Khả năng cấp credential ngắn hạn.
- Khả năng tự động cập nhật consumer.
- Yêu cầu pháp lý, hợp đồng hoặc chính sách nội bộ.
- Khả năng phát hiện sử dụng bất thường và thu hồi nhanh.

Rotation khẩn cấp cần được kích hoạt khi:

- Secret xuất hiện trong repository, log, ticket hoặc artifact không được bảo vệ.
- Credential được chia sẻ sai người hoặc gửi qua kênh không an toàn.
- Có dấu hiệu đăng nhập, API call hoặc truy cập bất thường.
- Máy chạy pipeline hoặc endpoint lưu secret bị xâm nhập.
- Nhân sự hoặc workload không còn được phép sử dụng credential.
- Nhà cung cấp thông báo credential hoặc thuật toán có rủi ro.

Không nên chờ đến kỳ rotation kế tiếp nếu có bằng chứng hoặc nghi ngờ hợp lý rằng secret đã bị lộ. Credential bị lộ cần được coi là có thể đã bị sao chép.

## 6. Xử lý khi bí mật bị lộ

Khi phát hiện secret bị lộ, ưu tiên đầu tiên là giới hạn khả năng sử dụng credential. Việc xóa dòng chứa secret khỏi file hoặc đóng issue không làm credential mất hiệu lực.

Một quy trình ứng phó:

### Bước 1: Khai báo và phân loại sự cố

- Tạo incident hoặc security ticket theo quy trình.
- Xác định loại secret, hệ thống cấp, owner và mức quyền.
- Ghi nhận nơi secret xuất hiện và khoảng thời gian có thể bị truy cập.
- Xác định secret có thể đã được tải xuống, fork, cache hoặc sao chép không.
- Không dán lại giá trị secret vào ticket hoặc trao đổi để minh họa.

### Bước 2: Contain và thu hồi

- Disable hoặc revoke credential bị lộ nếu có thể thực hiện an toàn.
- Chặn danh tính hoặc session đáng ngờ.
- Giới hạn quyền của workload hoặc tài khoản liên quan.
- Với key có thể bị dùng để tạo credential khác, kiểm tra và thu hồi các credential dẫn xuất.
- Nếu dịch vụ cần tiếp tục hoạt động, cấp credential mới bằng kênh tin cậy và chuyển consumer theo runbook khẩn cấp.

Khi credential có quyền rất rộng, thu hồi sớm thường quan trọng hơn việc chờ điều tra đầy đủ. Tuy nhiên, cần phối hợp với owner dịch vụ để tránh tự tạo ra một sự cố ngừng dịch vụ nghiêm trọng hơn. Nếu hệ thống cho phép, dùng credential mới và cutover nhanh trước khi vô hiệu hóa giá trị cũ; nếu có nguy cơ bị lạm dụng tức thời, ưu tiên chặn quyền và phục hồi theo kế hoạch sự cố.

### Bước 3: Xác định phạm vi ảnh hưởng

Kiểm tra:

- API audit log, identity log và access log.
- Tài khoản, resource và dữ liệu mà credential có thể truy cập.
- Thời điểm sử dụng cuối cùng và địa chỉ nguồn bất thường.
- Secret khác được lưu gần đó hoặc có thể truy cập từ cùng workload.
- CI logs, build artifacts, Terraform plan/state, cache, image và backup.
- Repository forks, pull request, commit history và mirror.

Không kết luận rằng credential chưa bị sử dụng chỉ vì chưa thấy sự kiện trong một log. Log có thể thiếu, hết retention hoặc không bao phủ mọi API.

### Bước 4: Cấp credential mới và cập nhật consumer

- Tạo credential mới từ hệ thống cấp đáng tin cậy.
- Lưu bằng secret manager.
- Cập nhật workload, pipeline và người dùng hợp lệ.
- Xác minh quyền mới chỉ đủ cho tác vụ cần thiết.
- Kiểm tra ứng dụng, kết nối và job nền.
- Thu hồi toàn bộ credential cũ còn hiệu lực.

### Bước 5: Xử lý dấu vết lộ lọt và nguyên nhân gốc

- Loại bỏ secret khỏi file, log hoặc artifact theo chính sách.
- Nếu secret nằm trong Git history, xử lý lịch sử theo quy trình repository; vẫn phải giữ credential đã lộ ở trạng thái revoked.
- Làm sạch hoặc giới hạn quyền truy cập vào artifact, cache, state version và bản sao lưu nếu có thể.
- Kiểm tra cách secret được đưa vào pipeline và vì sao bị ghi ra.
- Bổ sung secret scanning, quyền tối thiểu, thời hạn ngắn và cảnh báo.
- Ghi nhận bằng chứng, quyết định, thời gian thu hồi và bài học sau sự cố.

Việc rewrite Git history có thể giảm khả năng người dùng vô tình nhìn thấy secret trong lịch sử mới, nhưng không thể thu hồi bản clone hoặc fork đã tồn tại. Rotation/revocation mới là hành động làm mất hiệu lực credential.

## 7. Quản lý secret trong IaC và Terraform state

Một nguyên tắc quan trọng là mã IaC nên mô tả cách workload nhận secret và quyền truy cập secret, thay vì chứa trực tiếp giá trị bí mật.

### Tránh hardcode secret

Không đặt mật khẩu, token hoặc private key trực tiếp trong:

- File Terraform được commit.
- Default value của variable.
- File .tfvars nằm trong repository.
- Output dùng để debug.
- Shell command hoặc script được lưu trong log.
- Dockerfile, container image hoặc build artifact.
- PR description, issue, chat hoặc tài liệu vận hành không được bảo vệ.

Biến môi trường hoặc CI secret store có thể giảm nguy cơ commit nhầm, nhưng không tự động an toàn tuyệt đối. Giá trị vẫn có thể xuất hiện trong process environment, debug output, crash dump hoặc log nếu script in toàn bộ môi trường.

### Sensitive không có nghĩa là không lưu

Trong Terraform, khai báo variable hoặc output là sensitive giúp che giá trị trong một số đầu ra CLI và giao diện. Nó không bảo đảm giá trị không được ghi vào state hoặc saved plan.

Ví dụ:

~~~hcl
variable "database_password" {
  type      = string
  sensitive = true
}
~~~

Thuộc tính sensitive hỗ trợ giảm hiển thị vô tình, nhưng nhóm vẫn phải bảo vệ backend state, file plan, backup state và quyền đọc. Nếu provider cần giá trị secret để tạo resource, giá trị đó có thể được lưu trong state tùy resource và provider.

Các biện pháp cần có:

- Dùng remote backend hỗ trợ mã hóa khi lưu và truyền.
- Hạn chế quyền đọc state theo nguyên tắc tối thiểu.
- Bật versioning và kiểm soát retention phù hợp.
- Không đưa file state hoặc saved plan vào repository/artifact công khai.
- Bảo vệ log và giới hạn thời gian lưu.
- Xem xét khả năng write-only hoặc ephemeral input nếu phiên bản Terraform và provider hỗ trợ đúng trường hợp.
- Kiểm tra tài liệu provider để hiểu secret có được ghi vào state hay không.

### Ưu tiên tham chiếu secret thay vì truyền giá trị qua IaC

Một mô hình thường phù hợp là IaC tạo secret container, policy và quyền truy cập; workload lấy giá trị tại runtime từ secret manager bằng danh tính riêng.

Ví dụ khái quát:

~~~hcl
resource "aws_secretsmanager_secret" "database" {
  name = "production/orders/database"
}

resource "aws_iam_role_policy" "app_read_database_secret" {
  name = "read-orders-database-secret"
  role = aws_iam_role.application.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = aws_secretsmanager_secret.database.arn
    }]
  })
}
~~~

Ví dụ này tạo metadata secret và quyền đọc cho role. Giá trị bí mật được tạo, lưu và luân chuyển qua quy trình secret manager riêng. Ứng dụng dùng role hoặc workload identity để đọc secret khi chạy. Cần bổ sung quyền giải mã KMS nếu secret được mã hóa bằng key yêu cầu quyền riêng.

Không nên cấp quyền đọc mọi secret trong account cho một role ứng dụng. Giới hạn theo secret ARN, môi trường và chức năng cần thiết.

## 8. Cấp quyền bằng workload identity và credential ngắn hạn

Credential tĩnh có thể tồn tại lâu và dễ bị sao chép. Khi nền tảng hỗ trợ, nên dùng danh tính workload hoặc cơ chế federation để cấp credential ngắn hạn.

Ví dụ:

- CI runner nhận OIDC token để assume role trong cloud.
- Pod trong Kubernetes dùng service account liên kết với cloud identity.
- Máy ảo dùng managed identity hoặc instance profile.
- Ứng dụng nhận access token có thời hạn ngắn từ identity provider.

Lợi ích:

- Không cần lưu access key dài hạn trong repository hoặc CI variable.
- Credential có thời hạn ngắn và tự hết hiệu lực.
- Quyền có thể gắn với repository, branch, environment hoặc workload identity.
- Có thể thu hồi hoặc giới hạn trust policy mà không phải thay một khóa tĩnh ở nhiều nơi.

Cần giới hạn issuer, audience, subject và điều kiện trust. Nếu trust policy cho phép mọi repository hoặc mọi branch, federation vẫn có thể tạo quyền quá rộng. Token ngắn hạn cũng cần được bảo vệ trong thời gian hiệu lực.

## 9. Luân chuyển API key và cloud access key

Với API key hoặc cloud access key, cần xác định hệ thống có hỗ trợ nhiều key cho cùng một danh tính hay không.

Một quy trình phổ biến:

1. Tạo key thứ hai trong khi key hiện tại vẫn hoạt động.
2. Lưu key mới vào secret manager.
3. Cập nhật từng consumer và triển khai theo đợt.
4. Quan sát log để xác nhận các request đã dùng key mới.
5. Kiểm tra consumer cũ, cron job, runner và script ít chạy.
6. Deactivate key cũ.
7. Theo dõi lỗi xác thực sau khi deactivate.
8. Xóa key cũ sau thời gian xác minh nếu hệ thống có trạng thái deactivate riêng.

Với cloud access key, ưu tiên chuyển sang workload identity hoặc role assumption thay vì tiếp tục xoay khóa dài hạn. Khi key bị lộ, cần kiểm tra cả hành động mà key đã thực hiện và tài nguyên có thể đã bị tạo thêm.

Không chỉ thay key trong pipeline chính. Một credential có thể được dùng bởi nhiều repository, runner, laptop, script vận hành hoặc hệ thống tích hợp. Inventory consumer cần bao phủ các nơi này.

## 10. Luân chuyển chứng thư TLS và khóa ký

Chứng thư và khóa mật mã có quy trình khác với mật khẩu.

### TLS certificate

Một certificate rotation thường gồm:

1. Tạo private key mới trong hệ thống bảo vệ key phù hợp.
2. Tạo CSR và yêu cầu certificate mới từ CA.
3. Cập nhật trust chain nếu CA hoặc intermediate thay đổi.
4. Cài certificate mới lên endpoint hoặc secret store.
5. Triển khai lần lượt và kiểm tra TLS handshake, hostname, chain và thời hạn.
6. Xác nhận client cũ vẫn tin cậy trong giai đoạn chuyển tiếp.
7. Thu hồi certificate cũ nếu cần và xóa private key cũ theo chính sách.

Nếu thay CA hoặc trust bundle, có thể cần giai đoạn tin cậy chồng lấp: triển khai client trust bundle mới trước, sau đó đổi certificate server. Nếu bỏ CA cũ quá sớm, client chưa cập nhật có thể không kết nối được.

### Signing key

Khóa ký được dùng để tạo chữ ký cho token, artifact hoặc thông điệp. Khi rotation, hệ thống thường cần công bố public key mới trước khi bắt đầu ký bằng private key tương ứng. Consumer phải tin cậy cả public key cũ và mới trong thời gian token hoặc artifact cũ còn hợp lệ.

Sau khi hết thời hạn xác minh của dữ liệu cũ và mọi consumer đã chuyển, có thể loại bỏ public key cũ theo chính sách. Private key cũ cần được bảo vệ hoặc hủy an toàn theo yêu cầu kiểm toán.

## 11. Luân chuyển khóa mã hóa

Khóa mã hóa cần được phân biệt theo vai trò:

- **Key Encryption Key (KEK):** khóa dùng để mã hóa hoặc bọc các data key.
- **Data Encryption Key (DEK):** khóa dùng trực tiếp để mã hóa dữ liệu.
- **Master key hoặc KMS key:** khóa gốc do dịch vụ quản lý, có thể tham gia vào cơ chế bảo vệ DEK.

Rotation một KMS key không nhất thiết đồng nghĩa mọi dữ liệu đã mã hóa được mã hóa lại ngay bằng một key material mới. Một số dịch vụ hỗ trợ tự động rotation key material cho các lần mã hóa mới nhưng vẫn cho phép giải mã dữ liệu cũ bằng key phù hợp. Với envelope encryption, có thể cần rewrap DEK hoặc re-encrypt dữ liệu theo thiết kế.

Trước khi disable hoặc xóa key cũ, phải xác định:

- Dữ liệu nào còn được mã hóa bằng key đó?
- Backup, snapshot và archive có cần key cũ để giải mã không?
- Có consumer hoặc region nào chưa cập nhật không?
- Có quy trình rewrap/re-encrypt và xác minh giải mã không?
- Thời hạn lưu giữ dữ liệu có dài hơn vòng đời key không?

Mất key có thể làm dữ liệu không thể giải mã. Không xóa hoặc disable key chỉ vì key đã được thay trong cấu hình IaC; cần xác minh toàn bộ dữ liệu và bản sao lưu còn phụ thuộc vào key.

## 12. Quản lý secret trong CI/CD

Pipeline thường có quyền truy cập repository, cloud API, registry và môi trường triển khai. Nếu secret bị in ra log hoặc lưu trong artifact, người có quyền đọc build có thể sử dụng credential.

Thực hành nên áp dụng:

- Ưu tiên OIDC hoặc workload identity thay cho access key dài hạn.
- Lấy secret từ secret manager tại thời điểm cần dùng.
- Cấp secret theo environment và job, không chia sẻ mặc định giữa mọi workflow.
- Giới hạn quyền chạy job có secret đối với branch hoặc workflow tin cậy.
- Không in biến môi trường hoặc nội dung secret để debug.
- Tắt shell tracing khi có nguy cơ hiển thị tham số nhạy cảm.
- Bảo vệ log, cache, artifact và runner workspace.
- Thu hồi credential sau khi job hoặc môi trường tạm kết thúc nếu phù hợp.
- Dùng secret scanning và policy để chặn commit chứa credential.
- Ghi audit log về danh tính đã đọc secret.

Cơ chế masking trong CI chỉ là lớp giảm rủi ro hiển thị. Nó có thể không nhận diện được giá trị đã biến đổi, mã hóa, chia nhỏ hoặc ghi trong định dạng khác. Không nên dựa vào masking để cho phép script in secret.

## 13. Phát hiện secret trong Git, log, state và artifact

Secret có thể bị lộ ở nhiều nơi hơn file mã nguồn hiện tại:

- Commit mới nhất và lịch sử Git.
- Pull request diff, review comment và fork.
- CI log, test report và debug output.
- Terraform state, state version và saved plan.
- Container image layer và package artifact.
- Cache của runner hoặc thư mục workspace.
- Backup, snapshot và export dữ liệu.
- Ticket, chat, email hoặc tài liệu chia sẻ.
- Shell history và crash dump trên máy phát triển.

Khi secret đã vào Git, xóa dòng hiện tại không loại bỏ các bản sao trong lịch sử, fork hoặc clone. Việc rewrite history cần phối hợp vì có thể ảnh hưởng commit hash và bản sao của cộng tác viên. Trước hết phải revoke/rotate credential; sau đó mới xử lý lịch sử và các bản sao theo quy trình.

Secret scanning nên chạy ở nhiều thời điểm:

- Pre-commit hoặc local scan để phát hiện sớm.
- Pull request scan để chặn thay đổi mới.
- Repository-wide scan để tìm secret tồn tại từ trước.
- Periodic scan cho artifact, image hoặc vị trí lưu trữ có thể kiểm tra.
- Alert khi secret manager hoặc identity log cho thấy truy cập bất thường.

Nếu scanner phát hiện một chuỗi giống secret, cần xác minh loại credential và trạng thái hiệu lực mà không phát tán giá trị đó thêm.

## 14. Runbook rotation định kỳ

Một runbook chuẩn giúp rotation có thể thực hiện lặp lại và có bằng chứng.

### Trước khi rotation

- Xác định owner, secret ID, consumers và quyền của credential.
- Kiểm tra hệ thống cấp hỗ trợ overlap hay cần cutover.
- Kiểm tra thời hạn, quota và giới hạn số credential đang hoạt động.
- Xác nhận secret manager, audit log và rollback path.
- Thông báo cửa sổ thay đổi nếu có nguy cơ gián đoạn.
- Tạo ticket hoặc change record liên kết với lần rotation.

### Trong khi rotation

- Tạo credential mới từ hệ thống cấp.
- Lưu version mới vào secret manager.
- Cập nhật consumer theo thứ tự dependency.
- Triển khai theo đợt nếu có nhiều instance.
- Kiểm tra xác thực và chức năng nghiệp vụ.
- Theo dõi lỗi authentication, connection pool và retry.

### Sau rotation

- Xác minh không còn consumer dùng credential cũ.
- Revoke/deactivate credential cũ.
- Xác minh credential cũ bị từ chối.
- Kiểm tra audit log và cảnh báo.
- Cập nhật inventory, last_rotated và owner.
- Thu hồi bản sao tạm và xóa artifact không cần thiết theo retention.
- Ghi lại kết quả và vấn đề phát sinh.

Không đánh dấu rotation hoàn tất chỉ vì secret manager đã có version mới. Cần xác minh consumer đã dùng giá trị mới và credential cũ không còn được chấp nhận.

## 15. Quy trình rotation khẩn cấp khi secret bị lộ

Với secret bị lộ, quy trình có thể cần rút ngắn và ưu tiên containment:

1. Mở incident bảo mật và chỉ định incident commander/owner.
2. Xác định credential, scope, hệ thống cấp và thời gian có thể bị lộ.
3. Thu hồi hoặc disable credential theo runbook.
4. Chặn session, token hoặc danh tính đáng ngờ nếu cần.
5. Tạo credential mới bằng kênh tin cậy và cấp quyền tối thiểu.
6. Cập nhật các consumer hợp lệ, kiểm tra dịch vụ.
7. Kiểm tra audit log để xác định hành động có thể đã thực hiện.
8. Kiểm tra credential liên quan và quyền có thể bị lạm dụng tiếp.
9. Xử lý secret trong Git history, log, state, artifact và cache.
10. Bổ sung biện pháp phòng ngừa và xác minh không còn đường truy cập cũ.
11. Ghi thời điểm revoke, version thay thế, owner và kết quả điều tra.

Nếu credential có thể tạo hoặc đọc các secret khác, cần xem xét khả năng lộ lan truyền. Ví dụ, cloud access key có quyền đọc secret manager có thể đã được dùng để lấy thêm database password hoặc signing key. Phạm vi xử lý phải dựa trên quyền thực tế của credential, không chỉ vị trí chuỗi secret được tìm thấy.

Không đưa giá trị bí mật vào incident report. Ghi secret identifier, version, fingerprint an toàn nếu chính sách cho phép, thời gian, principal và audit event liên quan.

## 16. Xác minh sau khi thu hồi

Thu hồi thành công cần được kiểm chứng từ cả hệ thống cấp và consumer.

Các kiểm tra:

- Credential cũ ở trạng thái revoked, disabled hoặc expired theo hệ thống cấp.
- Thử xác thực bằng credential cũ trong môi trường kiểm soát để xác nhận bị từ chối, nếu phép thử an toàn.
- Consumer hợp lệ hoạt động bằng credential mới.
- Không còn session hoặc token dài hạn được tạo từ credential cũ nếu hệ thống hỗ trợ revoke session.
- Log không còn request mới từ danh tính cũ sau thời điểm thu hồi.
- Không còn secret cũ trong cấu hình runtime, pipeline variable hoặc cache có thể sử dụng.
- Secret manager ghi nhận version mới và thời điểm cập nhật.
- Các bản sao lưu, plan và state chứa giá trị cũ được bảo vệ theo chính sách.
- Alert và inventory được cập nhật.

Với token có thời hạn ngắn nhưng không có cơ chế revoke tức thời, cần hiểu thời gian còn hiệu lực tối đa và giới hạn quyền trong khoảng đó. Với certificate, cần kiểm tra CRL/OCSP hoặc cơ chế thu hồi mà hệ thống client thực sự sử dụng. Với encryption key, xác minh dữ liệu cũ vẫn giải mã được bằng quy trình được phê duyệt.

## 17. Những sai lầm thường gặp

**Xóa secret khỏi file là đã xử lý xong.** Credential có thể vẫn còn hiệu lực và bản sao có thể tồn tại trong Git history, fork, log hoặc artifact. Cần revoke/rotate trước, sau đó xử lý dấu vết.

**Chỉ tạo version mới trong secret manager.** Consumer có thể vẫn đang dùng version cũ hoặc cache giá trị cũ. Phải xác minh từng consumer và thu hồi credential cũ.

**Rotation luôn cần diễn ra cùng một thời điểm.** Với hệ thống hỗ trợ overlap, chuyển đổi theo đợt giúp giảm downtime. Với hệ thống chỉ có một credential, cần kế hoạch cutover phù hợp.

**Sensitive trong Terraform loại bỏ secret khỏi state.** Sensitive chủ yếu che hiển thị; giá trị vẫn có thể được lưu trong state hoặc plan tùy resource và provider.

**Masking trong CI bảo đảm log không lộ secret.** Giá trị đã biến đổi hoặc được in theo cách khác có thể không được mask. Không in secret là biện pháp chính.

**Một credential mới có nghĩa credential cũ tự mất hiệu lực.** Nhiều hệ thống cho phép nhiều key cùng hoạt động. Cần chủ động revoke hoặc deactivate giá trị cũ.

**Rotation khóa mã hóa luôn mã hóa lại toàn bộ dữ liệu.** Hành vi phụ thuộc KMS, envelope encryption và dịch vụ lưu trữ. Cần kiểm tra quy trình rewrap/re-encrypt trước khi xóa key cũ.

**Thu hồi key là đủ mà không cần điều tra.** Credential có thể đã được dùng để truy cập dữ liệu, tạo principal hoặc phát hành credential khác. Cần xem audit log và phạm vi quyền.

**Đổi credential mà không kiểm tra consumer.** Cron job, runner cũ hoặc ứng dụng ít hoạt động có thể tiếp tục dùng giá trị cũ và thất bại sau khi revoke.

## 18. Checklist quản lý và xử lý secret

Trước khi cấp secret:

- Secret có owner, mục đích và phạm vi quyền rõ ràng không?
- Có thể dùng workload identity hoặc credential ngắn hạn thay cho key tĩnh không?
- Giá trị được lưu trong secret manager có mã hóa và audit không?
- Consumer có được cấp quyền đọc đúng secret cần thiết không?
- Có inventory consumer và quy trình rotation không?
- Secret có bị đưa vào mã, state, output hoặc artifact không?

Khi rotation:

- Hệ thống cấp hỗ trợ overlap hay cần cutover?
- Đã tạo và lưu version mới chưa?
- Consumer đã được cập nhật và kiểm tra chưa?
- Có consumer ít chạy hoặc job nền nào bị bỏ sót không?
- Credential cũ đã bị revoke và kiểm chứng chưa?
- Inventory, audit log và thời điểm rotation đã cập nhật chưa?

Khi secret bị lộ:

- Incident đã được khai báo và có owner chưa?
- Credential đã được disable/revoke chưa?
- Session, token và credential dẫn xuất đã được đánh giá chưa?
- Phạm vi truy cập và hành động đã được điều tra chưa?
- Consumer hợp lệ đã chuyển sang credential mới chưa?
- Git history, logs, state, plans, artifacts, cache và backups đã được xử lý theo chính sách chưa?
- Có xác minh credential cũ không còn hoạt động không?
- Nguyên nhân gốc và biện pháp phòng ngừa đã được ghi nhận chưa?

Luân chuyển và thu hồi thông tin xác thực là một phần của vòng đời hạ tầng. Khi secret có owner, scope, inventory và quy trình rotation rõ ràng; khi IaC tham chiếu secret an toàn thay vì phát tán giá trị; và khi sự cố lộ lọt được xử lý bằng containment, revocation, replacement cùng xác minh, nhóm có thể giảm thời gian credential bị lạm dụng và duy trì dịch vụ ổn định hơn.

