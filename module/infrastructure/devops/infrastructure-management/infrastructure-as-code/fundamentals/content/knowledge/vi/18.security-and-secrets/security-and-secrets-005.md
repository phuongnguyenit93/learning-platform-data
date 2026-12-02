# Lấy bí mật từ hệ thống quản lý bí mật theo phạm vi cần thiết

Infrastructure as Code (IaC) thường cần tham chiếu đến mật khẩu database, token API, khóa mã hóa hoặc thông tin xác thực để tạo và vận hành hạ tầng. Nếu các giá trị này được ghi trực tiếp vào mã nguồn, file biến, image container hoặc log CI/CD, chúng có thể bị sao chép qua nhiều repository, bản build và môi trường. Khi một bí mật bị lộ, tổ chức phải xác định mọi nơi đã nhận giá trị đó, thu hồi hoặc xoay vòng và đánh giá các lần truy cập.

Cách tiếp cận an toàn là lưu bí mật trong một hệ thống quản lý bí mật (secrets manager) và cấp quyền cho đúng danh tính cần sử dụng. Workload hoặc pipeline chỉ lấy đúng bí mật cần thiết, trong đúng môi trường và khoảng thời gian cần thiết. IaC có thể tạo secret metadata, policy, role và liên kết quyền; ứng dụng thường nên đọc giá trị bí mật tại runtime bằng danh tính workload của nó.

Nguyên tắc cốt lõi là **giảm phạm vi truy cập**: một workload chỉ được đọc đúng secret, với đúng thao tác, trong đúng môi trường, bằng credential có vòng đời phù hợp. Có quyền truy cập secrets manager không có nghĩa là được đọc mọi bí mật trong tài khoản hoặc tổ chức.

## Bí mật là gì và vì sao cần quản lý tập trung?

Bí mật (secret) là dữ liệu mà người hoặc workload không được phép biết rộng rãi vì việc tiết lộ có thể cho phép truy cập, giả mạo danh tính, giải mã dữ liệu hoặc thay đổi hệ thống. Một số loại thường gặp:

- Mật khẩu database, cache, message broker hoặc tài khoản dịch vụ.
- API key, access token, refresh token và webhook signing secret.
- Private key, chứng chỉ và khóa dùng để ký.
- Credential của dịch vụ bên thứ ba.
- Khóa mã hóa hoặc thông tin cần để truy cập khóa.
- Chuỗi kết nối có chứa username/password.
- Credential của pipeline hoặc công cụ triển khai.

Không phải mọi thông tin cấu hình đều là secret. Region, tên resource, account ID hoặc endpoint nội bộ có thể cần bảo vệ theo chính sách tổ chức nhưng không nhất thiết có cùng mức nhạy cảm với mật khẩu hay private key. Phân loại đúng giúp chọn quyền, nơi lưu và cách truyền phù hợp.

### Rủi ro khi lưu secret trong mã nguồn hoặc biến thông thường

Một secret hard-code có thể xuất hiện trong:

- Git commit, branch, tag, pull request và lịch sử repository.
- File `.tfvars`, YAML, JSON, shell script hoặc file cấu hình.
- Terraform plan và state.
- Log CI/CD, output của lệnh, artifact và cache.
- Image container, layer build hoặc file bootstrap.
- Terminal history, process arguments và crash dump.
- Bản sao lưu, hệ thống hỗ trợ và ticket điều tra.

Xóa secret khỏi file ở commit mới không xóa các bản sao trong lịch sử Git, artifact cũ hoặc log. Nếu secret thực đã bị lộ, phải coi nó có thể đã bị sử dụng và thực hiện quy trình thu hồi/rotation, thay vì chỉ xóa dòng chứa giá trị.

### Secrets manager giải quyết vấn đề nào?

Secrets manager là dịch vụ hoặc nền tảng tập trung để lưu, kiểm soát, phân phối và theo dõi việc sử dụng bí mật. Tùy sản phẩm, nó có thể cung cấp:

- Mã hóa khi lưu và khi truyền.
- Kiểm soát truy cập theo danh tính, secret, hành động và điều kiện.
- Phiên bản secret, rotation và lịch sử thay đổi.
- Audit log về việc đọc, cập nhật và xóa.
- Secret tạm thời hoặc credential động có thời hạn.
- Tích hợp với workload identity, KMS và CI/CD.
- Chính sách replication, retention và khôi phục.

Secrets manager không tự động làm cho mọi cách sử dụng secret trở nên an toàn. Nếu ứng dụng ghi secret vào log, đưa nó vào URL hoặc lưu trong Terraform state, việc lưu ban đầu trong một kho an toàn không ngăn được rò rỉ ở bước tiếp theo.

## Nguyên tắc cấp quyền theo phạm vi cần thiết

Quyền đọc secret cần được giới hạn theo nhiều chiều, không chỉ theo tên môi trường.

| Chiều giới hạn | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Danh tính | Ai hoặc workload nào được đọc? | Role của service `catalog-api` |
| Secret | Được đọc chính xác secret nào? | `prod/catalog/database` |
| Hành động | Được làm gì với secret? | Chỉ `GetSecretValue`, không được tạo hoặc xóa secret |
| Môi trường | Secret thuộc môi trường nào? | Production role không dùng secret dev |
| Thời gian | Quyền hoặc credential có hiệu lực bao lâu? | Token ngắn hạn, role session có thời hạn |
| Phiên bản | Được đọc phiên bản hoặc stage nào? | Bản hiện hành `AWSCURRENT` hoặc version đã được ghim |
| Mạng và ngữ cảnh | Từ đâu và trong điều kiện nào được truy cập? | Private endpoint, VPC endpoint hoặc claim workload cụ thể |
| Quản trị | Ai được tạo, đổi policy, rotate hoặc xóa? | Nhóm platform/security được phân quyền riêng |

Một role của ứng dụng thường chỉ cần đọc một vài secret. Không cấp quyền liệt kê toàn bộ secret nếu ứng dụng đã biết tên hoặc ARN cần đọc. Không cấp `PutSecretValue`, `UpdateSecret`, `DeleteSecret` cho workload chỉ có nhiệm vụ lấy thông tin kết nối.

### Tách quyền quản trị và quyền sử dụng

Nên phân biệt ít nhất hai nhóm trách nhiệm:

- **Secret administrators/owners:** tạo secret, đặt policy, quản lý KMS key, cấu hình rotation, xử lý sự cố và xóa theo quy trình.
- **Secret consumers:** ứng dụng hoặc pipeline chỉ đọc secret được giao, không được thay đổi policy hoặc nội dung.

Pipeline triển khai hạ tầng có thể cần tạo secret metadata hoặc policy nhưng không nhất thiết cần đọc giá trị mật khẩu. Workload runtime cần đọc giá trị để kết nối dịch vụ nhưng không cần quyền xóa secret. Tách vai trò làm giảm hậu quả nếu một job hoặc workload bị xâm phạm.

### Tách secret theo môi trường và workload

Đặt tên hoặc phân vùng secret theo môi trường và ứng dụng giúp dễ áp dụng policy. Ví dụ:

```text
/dev/catalog/database
/staging/catalog/database
/prod/catalog/database
/prod/billing/payment-provider
```

Tên có cấu trúc giúp người vận hành nhận biết phạm vi, nhưng tên riêng không thay thế IAM policy. Role `catalog-api-prod` cần được giới hạn vào secret production của catalog; nó không nên đọc secret billing hoặc staging chỉ vì chúng cùng nằm trong một secrets manager.

Không dùng cùng một mật khẩu hoặc API key giữa dev, staging và production. Credential riêng giúp thu hồi một môi trường mà không buộc thay credential ở tất cả môi trường khác.

## Danh tính workload và xác thực không dùng khóa tĩnh

### Dùng workload identity khi có thể

Workload identity cho phép một ứng dụng, máy ảo, container hoặc CI job nhận danh tính từ nền tảng chạy mà không cần nhúng access key dài hạn vào mã. Danh tính đó được dùng để yêu cầu quyền đọc secret.

Ví dụ, một ứng dụng chạy trên AWS có thể dùng IAM role gắn với workload; một workload trên Kubernetes có thể dùng cơ chế liên kết service account với cloud identity; một pipeline có thể dùng OIDC federation để đảm nhận role theo repository, branch hoặc protected environment.

Luồng khái quát:

```text
Workload khởi động
       |
       v
Nền tảng cấp danh tính workload
       |
       v
Workload nhận credential tạm thời
       |
       v
Secrets manager kiểm tra danh tính và policy
       |
       v
Chỉ trả secret được phép đọc
       |
       v
Ứng dụng dùng secret trong bộ nhớ
```

Credential tạm thời vẫn cần bảo vệ. Không in token vào log, không lưu trong artifact và không truyền nó cho tiến trình không cần thiết. Khi credential hết hạn, workload nên dùng cơ chế cấp lại do nền tảng hỗ trợ.

### Hạn chế access key dài hạn

Nếu nền tảng chưa hỗ trợ workload identity, credential tĩnh phải được lưu trong kho bí mật dành cho CI hoặc hệ thống quản lý credential, có quyền đọc giới hạn và rotation. Không lưu access key trong repository, file `.tfvars` được commit, Dockerfile, image build hoặc biến pipeline có quyền đọc rộng.

Nếu buộc phải dùng secret làm bootstrap credential để truy cập secrets manager, cần xác định rõ vòng đời, người sở hữu, nơi cấp phát, cách xoay vòng và quy trình thu hồi. Đây là một secret gốc có rủi ro cao, không nên chia sẻ giữa nhiều workload.

## Mô hình truy cập secret trong vòng đời ứng dụng

Một ứng dụng thường cần secret tại runtime, khi mở kết nối tới database hoặc gọi API bên ngoài. Có một số cách phân phối:

### Ứng dụng lấy secret trực tiếp qua SDK/API

Ứng dụng dùng workload identity gọi API của secrets manager và nhận giá trị trong bộ nhớ. Cách này cho phép ứng dụng kiểm soát cache, retry, refresh và xử lý lỗi. Nó cũng giúp tránh ghi secret vào file cấu hình hoặc biến môi trường nếu ứng dụng được thiết kế phù hợp.

Ứng dụng cần xử lý trường hợp secret đổi phiên bản hoặc credential hết hạn. Với secret được rotate, connection pool có thể cần tạo kết nối mới bằng thông tin xác thực mới; chỉ lấy secret một lần khi process khởi động có thể khiến ứng dụng tiếp tục dùng credential cũ sau rotation.

### Agent hoặc sidecar lấy secret

Một agent/sidecar có thể xác thực thay ứng dụng, lấy secret và cung cấp qua file trong volume chỉ đọc hoặc local socket. Cách này giảm lượng mã tích hợp secrets manager trong ứng dụng, nhưng cần bảo vệ file, quyền filesystem, socket, log và vòng đời agent.

Nếu secret được ghi ra file, cần đặt permission chỉ cho user/group của workload, dùng filesystem hoặc volume phù hợp, tránh ghi vào image và xóa/ghi đè an toàn khi vòng đời kết thúc theo khả năng nền tảng.

### CSI driver hoặc external secret integration

Trong Kubernetes, CSI Secrets Store hoặc controller tích hợp external secret có thể lấy dữ liệu từ secret manager và mount vào pod hoặc đồng bộ thành Kubernetes Secret. Cần hiểu cách triển khai cụ thể:

- Secret được mount trực tiếp hay được sao chép vào Kubernetes Secret?
- Dữ liệu có được ghi vào etcd và etcd đã bật encryption at rest chưa?
- Pod nào có thể mount secret và service account nào được phép lấy?
- Rotation có tự cập nhật file hay cần restart workload?
- Pod có thể đọc secret của namespace khác không?

Không nên giả định rằng dùng external secrets đồng nghĩa secret không bao giờ xuất hiện trong Kubernetes API hoặc etcd. Hãy kiểm tra chế độ đồng bộ và chính sách của controller đang sử dụng.

### Biến môi trường và file cấu hình

Một số runtime chỉ hỗ trợ secret qua biến môi trường hoặc file. Đây là cách phân phối tiện lợi nhưng có rủi ro:

- Biến môi trường có thể bị đọc bởi process con, diagnostic endpoint hoặc công cụ debug.
- File có thể bị đưa vào image, backup hoặc artifact nếu đặt sai vị trí.
- Lệnh shell có thể ghi giá trị ra command history hoặc log.
- Crash dump hoặc bộ thu thập cấu hình có thể chứa dữ liệu bí mật.

Nếu phải dùng biến môi trường, chỉ truyền cho tiến trình cần thiết và tránh hiển thị môi trường đầy đủ. Nếu dùng file, giới hạn quyền truy cập, đặt trong volume runtime, không commit và không đóng gói vào image.

## Terraform và secrets manager: nên quản lý phần nào?

Terraform phù hợp để quản lý hạ tầng xung quanh secret: tạo secret container, policy, role, KMS key, rotation schedule, endpoint và liên kết quyền. Cần cân nhắc kỹ trước khi để Terraform đọc hoặc ghi giá trị bí mật.

### Mẫu ưu tiên: Terraform tạo secret metadata, workload lấy giá trị

Ví dụ AWS dưới đây tạo một secret container và policy cho phép đúng role của ứng dụng đọc secret:

```hcl
resource "aws_secretsmanager_secret" "catalog_db" {
  name                    = "prod/catalog/database"
  description             = "Database credential for catalog API"
  recovery_window_in_days = 30
}

data "aws_iam_policy_document" "read_catalog_db_secret" {
  statement {
    sid       = "ReadOnlyCatalogDatabaseSecret"
    effect    = "Allow"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.catalog_db.arn]
  }
}

resource "aws_iam_policy" "read_catalog_db_secret" {
  name   = "catalog-api-read-database-secret"
  policy = data.aws_iam_policy_document.read_catalog_db_secret.json
}

resource "aws_iam_role_policy_attachment" "catalog_db_secret" {
  role       = aws_iam_role.catalog_api.name
  policy_arn = aws_iam_policy.read_catalog_db_secret.arn
}

output "catalog_db_secret_arn" {
  description = "ARN của secret để workload truy cập runtime"
  value       = aws_secretsmanager_secret.catalog_db.arn
}
```

Ví dụ chỉ cấp `secretsmanager:GetSecretValue` trên đúng secret ARN. Role và trust relationship của `aws_iam_role.catalog_api` cần được cấu hình để đúng workload đảm nhận. Nếu secret dùng customer-managed KMS key, workload còn cần quyền giải mã phù hợp trên đúng key; quyền này cũng phải được giới hạn.

Terraform không cần đọc nội dung secret để tạo policy hoặc công bố ARN. Ứng dụng dùng role của nó để lấy secret lúc chạy. Output ARN là thông tin định danh, không phải giá trị bí mật; vẫn nên giới hạn việc công bố theo nhu cầu vận hành.

### Tránh đọc secret value vào Terraform nếu không cần

Terraform có thể đọc secret qua data source, ví dụ AWS Secrets Manager secret version. Cách này tiện khi một cấu hình khác cần giá trị trong quá trình plan, nhưng giá trị đọc được có thể xuất hiện trong Terraform state và saved plan. Đánh dấu output hoặc biến là `sensitive` chủ yếu che hiển thị; nó không bảo đảm dữ liệu không được lưu.

```hcl
# Chỉ dùng khi thực sự cần và đã đánh giá rủi ro state/plan.
data "aws_secretsmanager_secret_version" "database" {
  secret_id = aws_secretsmanager_secret.catalog_db.id
}

output "database_secret_value" {
  value     = data.aws_secretsmanager_secret_version.database.secret_string
  sensitive = true
}
```

Ví dụ trên minh họa khả năng đọc secret, không phải mẫu khuyến nghị cho ứng dụng. Nó có thể đưa secret value vào state; output `sensitive` không làm giá trị biến mất khỏi state. Nếu chỉ cần ứng dụng kết nối database, hãy để ứng dụng đọc trực tiếp secret bằng workload identity.

Một số phiên bản Terraform và provider hỗ trợ ephemeral values/resources hoặc write-only arguments để giảm việc lưu dữ liệu nhạy cảm trong state. Khả năng cụ thể phụ thuộc phiên bản Terraform, provider và resource. Chỉ sử dụng khi tài liệu phiên bản đang dùng xác nhận rằng giá trị không bị lưu vào state/plan theo cách mong muốn; không suy luận rằng mọi thuộc tính có tên `sensitive` đều là write-only.

### Không đưa secret vào output hoặc remote state

Không công bố mật khẩu, token hoặc private key qua root output để module khác lấy lại. Output có thể được đọc bằng CLI hoặc thông qua remote state; người có quyền đọc state có thể tiếp cận dữ liệu lưu trong đó.

Thay vào đó, công bố ARN, secret name hoặc đường dẫn định danh. Workload tiêu thụ nhận quyền đọc trực tiếp từ secrets manager. Cách này tạo một ranh giới rõ giữa quyền quản lý hạ tầng và quyền sử dụng bí mật.

## Ví dụ policy giới hạn quyền đọc theo secret

Policy minh họa AWS IAM dưới đây cho phép đọc một secret cụ thể:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadOneApplicationSecret",
      "Effect": "Allow",
      "Action": ["secretsmanager:GetSecretValue"],
      "Resource": "arn:aws:secretsmanager:ap-southeast-1:333333333333:secret:prod/catalog/database-AbCdEf"
    }
  ]
}
```

ARN ở trên là ví dụ giả định. Trong cấu hình thực tế, nên tham chiếu ARN từ resource hoặc một nguồn cấu hình được kiểm soát, không sao chép ARN giả vào môi trường thật. Nếu secret dùng customer-managed KMS key, bổ sung quyền `kms:Decrypt` với resource là key cụ thể và điều kiện phù hợp, ví dụ giới hạn theo dịch vụ gọi nếu nền tảng hỗ trợ.

Không cấp `secretsmanager:*` hoặc `Resource: "*"` cho ứng dụng chỉ cần đọc một secret. Các quyền `ListSecrets`, `DescribeSecret`, `PutSecretValue`, `UpdateSecret`, `RotateSecret` và `DeleteSecret` chỉ nên cấp khi chức năng thực tế yêu cầu. Nhiều ứng dụng không cần quyền liệt kê vì đã biết secret ARN.

## Phiên bản secret và rotation

Secret thay đổi theo thời gian. Một mật khẩu có thể được rotate định kỳ, một token có thể bị thu hồi hoặc một chứng chỉ có thể hết hạn. Ứng dụng cần biết cách lấy phiên bản phù hợp và chuyển sang credential mới.

### Phiên bản và nhãn phiên bản

Secrets manager thường lưu nhiều phiên bản của cùng một secret và cung cấp nhãn để chỉ bản hiện hành hoặc bản đang chờ. Ví dụ, AWS Secrets Manager dùng version stages như `AWSCURRENT` và `AWSPREVIOUS`. Workload thường lấy bản hiện hành, trừ khi quy trình triển khai cần một version cụ thể.

Ghim cứng một version ID có thể giúp tái lập trong một số quy trình, nhưng nếu secret được rotate, workload có thể tiếp tục đọc credential cũ. Cần chọn rõ mục tiêu: dùng bản hiện hành tự động hay dùng một version được triển khai có kiểm soát. Không để một ứng dụng dùng version cũ vô thời hạn mà không có kế hoạch chuyển đổi.

### Rotation tự động

Rotation thường gồm các bước: tạo credential mới, cập nhật ở hệ thống đích, kiểm tra credential mới, chuyển nhãn hiện hành và vô hiệu hóa credential cũ khi an toàn. Trình tự chính xác phụ thuộc dịch vụ và cơ chế rotation.

Ứng dụng cần có cách tiếp nhận secret mới. Có thể refresh theo chu kỳ, khi nhận tín hiệu rotation hoặc khi kết nối bị từ chối. Nếu ứng dụng cache secret, TTL của cache phải phù hợp với chu kỳ rotation và thời gian credential cũ còn được chấp nhận.

### Tránh downtime khi rotate

Với database hoặc dịch vụ không hỗ trợ đồng thời hai credential, rotation có thể làm gián đoạn kết nối. Cần thiết kế quy trình phối hợp giữa secret manager và dịch vụ đích, có thể dùng hai user/credential trong giai đoạn chuyển tiếp:

1. Tạo credential mới với quyền tương đương nhưng phạm vi tối thiểu.
2. Cập nhật secret sang phiên bản mới theo cơ chế staging.
3. Kiểm tra workload có thể kết nối bằng credential mới.
4. Chuyển ứng dụng sang bản hiện hành và làm mới connection pool.
5. Thu hồi credential cũ sau khi xác nhận không còn workload sử dụng.
6. Ghi nhận kết quả và xử lý nếu một workload vẫn dùng credential cũ.

Không thu hồi credential cũ ngay khi vừa tạo bản mới nếu chưa xác minh ứng dụng đã chuyển. Ngược lại, không để hai credential cùng hoạt động lâu hơn mức cần thiết.

### Dynamic secrets và TTL

Một số hệ thống như Vault có thể cấp credential động cho database hoặc dịch vụ. Credential được tạo khi client yêu cầu, có TTL và có thể tự thu hồi khi hết hạn. Mô hình này giảm nhu cầu chia sẻ một mật khẩu tĩnh giữa nhiều workload.

Workload phải xử lý việc gia hạn hoặc lấy credential mới trước khi TTL hết hạn. Nếu ứng dụng không refresh đúng lúc, kết nối mới có thể thất bại khi credential bị thu hồi. Cần theo dõi TTL, lỗi cấp phát và tỷ lệ rotation.

## Lấy secret theo phạm vi cần thiết trong CI/CD

Pipeline có thể cần secret để truy cập registry, ký artifact hoặc triển khai. Hãy phân biệt secret của pipeline với secret runtime của ứng dụng.

### Dùng OIDC/workload federation cho pipeline

Nếu CI hỗ trợ OIDC federation, pipeline có thể nhận token có claim về repository, branch, workflow hoặc protected environment rồi đảm nhận role tạm thời trong cloud. Role đó có thể được phép đọc một secret hoặc gọi API cần thiết.

Trust policy cần giới hạn đúng issuer, audience và claim. Không chỉ tin mọi token do một issuer phát hành. Với production, có thể yêu cầu job chạy từ nhánh được bảo vệ và environment có approval.

### Chỉ lấy secret ở job cần dùng

Không nạp tất cả secret vào toàn bộ pipeline. Job lint hoặc source scan thường không cần cloud credential. Job plan có thể cần quyền đọc state và một số API; job apply cần quyền ghi; job publish artifact có thể chỉ cần token registry. Mỗi job nên có danh tính và secret scope riêng.

Ví dụ phân tách:

| Job | Quyền hoặc bí mật cần thiết | Không nên được cấp |
| --- | --- | --- |
| Format/lint/source scan | Không cần cloud secret | Production role, database password |
| Terraform plan | Quyền đọc state và đọc metadata cloud cần thiết | Quyền xóa tài nguyên hoặc đọc mọi application secret |
| Terraform apply | Role triển khai đúng môi trường, thời hạn ngắn | Secret runtime của mọi ứng dụng |
| Build/publish image | Token ghi đúng container registry hoặc workload identity | Quyền quản trị cloud toàn tài khoản |
| Runtime application | Đọc secret cụ thể của ứng dụng | Quyền quản lý hoặc xóa secret |

### Tránh secret trong log và command line

Không dùng `echo`, `set -x` hoặc debug log để hiển thị secret. Tránh truyền secret như đối số dòng lệnh nếu hệ điều hành hoặc CI có thể ghi process arguments vào log hoặc process list. Ưu tiên input qua file descriptor, stdin, SDK hoặc cơ chế secret mount do nền tảng hỗ trợ.

Nếu một job cần tạo file cấu hình tạm, đặt file trong thư mục tạm được bảo vệ, giới hạn quyền truy cập và xóa khi kết thúc. Xóa file không bảo đảm mọi bản sao đã biến mất khỏi disk snapshot hoặc runner cache; runner tạm thời và chính sách cleanup giúp giảm rủi ro tồn dư.

## Truy cập secret giữa tài khoản hoặc project

Một số tổ chức tập trung secrets manager ở tài khoản bảo mật riêng. Workload trong account ứng dụng cần được cấp quyền đọc secret cross-account hoặc cross-project.

Thiết kế cần kiểm soát cả hai phía:

- Policy của secret cho phép đúng principal từ account/project tiêu thụ.
- Identity policy của workload cho phép đúng hành động trên secret ARN.
- KMS key policy cho phép giải mã nếu dùng khóa do khách hàng quản lý.
- Trust relationship cho phép workload đảm nhận role đúng điều kiện.
- Network path tới endpoint của secrets manager được giới hạn và giám sát.

Không dùng wildcard principal hoặc policy mở cho toàn tổ chức nếu chỉ một workload cần truy cập. Khi có nhiều account, cần ghi rõ account nguồn, account chứa secret, role đích và chủ sở hữu secret.

## Xử lý lỗi khi lấy secret

Ứng dụng và pipeline cần phân biệt lỗi xác thực, lỗi phân quyền, lỗi không tìm thấy secret, lỗi mạng, throttling và secret đã hết hạn.

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Access denied | Principal không có quyền hoặc resource policy/KMS key policy không cho phép | Xác minh caller identity, secret ARN, action và key policy; không mở rộng quyền hàng loạt |
| Secret not found | Sai tên, region, account hoặc secret đã bị xóa/đổi tên | Kiểm tra định danh và môi trường; không fallback sang secret production khác |
| Decryption failure | Thiếu quyền KMS hoặc key không còn khả dụng | Kiểm tra key ARN, policy, grant và trạng thái key |
| Credential expired | Token workload hoặc dynamic secret hết TTL | Lấy credential mới theo cơ chế xác thực; refresh kết nối |
| Throttling/timeout | Quá nhiều request hoặc sự cố mạng/dịch vụ | Retry có backoff và jitter, giới hạn số lần; dùng cache có TTL hợp lý |
| Ứng dụng vẫn dùng mật khẩu cũ | Cache hoặc connection pool chưa refresh | Kiểm tra version đang dùng, làm mới connection và xác nhận rotation hoàn tất |
| Secret xuất hiện trong log | Debug hoặc xử lý lỗi in giá trị | Dừng phát tán log, giới hạn quyền truy cập, thu hồi/rotate secret và điều tra phạm vi lộ lọt |

Không ghi secret value vào thông báo lỗi. Log nên ghi secret ARN hoặc định danh đã được phép, request ID, workload identity, thời điểm và loại lỗi; tránh ghi nội dung response chứa secret.

### Retry và cache

Retry giúp xử lý lỗi mạng tạm thời nhưng cần backoff, jitter và giới hạn số lần. Không retry liên tục lỗi AccessDenied hoặc secret không tồn tại vì thường không tự hết khi chờ.

Cache giảm request và độ trễ nhưng làm chậm khả năng nhận rotation. TTL cache nên ngắn hơn hoặc phù hợp với chu kỳ rotate và yêu cầu bảo mật. Với credential động, cache không được vượt quá TTL của credential. Khi secret đổi, ứng dụng cần đóng kết nối cũ và tạo kết nối mới khi có thể.

## Audit, giám sát và phát hiện truy cập bất thường

Secrets manager thường cung cấp audit event hoặc log truy cập. Nên ghi nhận:

- Danh tính principal và workload.
- Secret ARN hoặc định danh secret được truy cập.
- Hành động đọc, cập nhật, rotate hoặc xóa.
- Thời điểm, nguồn truy cập và request ID.
- Kết quả thành công/thất bại.
- Phiên bản hoặc stage được yêu cầu nếu dịch vụ ghi nhận.

Theo dõi các dấu hiệu bất thường như workload dev đọc secret production, một principal đọc số lượng secret lớn bất thường, truy cập từ region lạ, nhiều lần AccessDenied hoặc thao tác xóa/rotate ngoài lịch.

Log audit cũng có thể chứa thông tin nhạy cảm về tên secret, tài khoản và kiến trúc. Cần giới hạn người đọc, mã hóa và có retention. Không ghi secret value vào audit event hoặc hệ thống quan sát.

## Quy trình khi secret bị lộ

Khi nghi ngờ secret đã bị lộ, không chỉ xóa giá trị khỏi mã nguồn. Cần thực hiện một quy trình phản ứng có thứ tự:

1. **Xác định secret và phạm vi:** loại credential, secret ID, môi trường, workload và nơi có thể đã nhận bản sao.
2. **Ngăn truy cập tiếp theo:** thu hồi token, disable credential hoặc tạm dừng principal bị xâm phạm theo kế hoạch ứng phó.
3. **Xoay vòng:** tạo credential mới, cập nhật secret manager và chuyển workload sang bản mới.
4. **Thu hồi bản cũ:** chỉ vô hiệu hóa sau khi xác nhận dịch vụ và workload đã chuyển, trừ trường hợp cần thu hồi khẩn cấp.
5. **Điều tra:** xem audit log, Git history, CI artifacts, logs, runner, image và nơi lưu trữ có thể chứa bản sao.
6. **Làm sạch và giảm phát tán:** hạn chế quyền truy cập bản sao, xóa artifact/log theo chính sách và xử lý lịch sử repository nếu cần.
7. **Xác minh:** kiểm tra credential cũ không còn hoạt động, workload dùng credential mới và không có truy cập bất thường tiếp diễn.
8. **Cải thiện:** xác định nguyên nhân gốc, bổ sung scanner, policy, rotation, quyền tối thiểu hoặc kiểm soát pipeline.

Nếu credential có thể bị sử dụng ngay để truy cập hệ thống quan trọng, cần phối hợp với quy trình incident response của tổ chức. Không trì hoãn thu hồi chỉ để hoàn tất một thay đổi mã nguồn đẹp hơn.

## Ví dụ luồng ứng dụng lấy database secret lúc runtime

Giả sử Terraform tạo secret container và cấp role đọc cho ứng dụng. Ứng dụng chạy bằng workload identity, lấy ARN từ cấu hình không bí mật và gọi SDK để đọc secret.

```text
Terraform
   |
   +--> Tạo secret metadata
   |
   +--> Tạo IAM policy chỉ cho phép GetSecretValue trên ARN cụ thể
   |
   +--> Gắn policy vào role của catalog-api
                |
                v
          catalog-api chạy
                |
                v
       Nhận workload identity
                |
                v
       Đọc đúng secret ARN
                |
                v
       Parse credential trong bộ nhớ
                |
                v
       Kết nối database
```

Trong thiết kế này, Terraform không cần nhận mật khẩu database và không cần đưa mật khẩu vào output. Secret value được tạo và quản lý qua quy trình bảo mật riêng; workload nhận quyền đọc đúng secret khi chạy. Khi rotate, secret manager cập nhật phiên bản và ứng dụng refresh theo chính sách.

Nếu Terraform cần tạo secret version ban đầu, hãy đánh giá kỹ provider resource và cách giá trị được lưu trong state/plan. Có thể dùng quy trình bootstrap riêng hoặc cơ chế write-only/ephemeral đã được xác nhận hỗ trợ. Dù dùng cách nào, cần bảo vệ state và plan như dữ liệu nhạy cảm nếu chúng có thể chứa secret.

## Checklist thiết kế truy cập secret

Trước khi cấp quyền cho workload hoặc pipeline, hãy kiểm tra:

- Secret đã được phân loại và có chủ sở hữu chưa?
- Có lưu trong secrets manager được tổ chức phê duyệt không?
- Mỗi môi trường và workload có secret riêng không?
- Workload dùng identity/federation và credential ngắn hạn chưa?
- Policy giới hạn đúng principal, secret ARN, action và môi trường chưa?
- Có tránh quyền liệt kê, ghi, rotate hoặc xóa khi không cần không?
- Nếu dùng customer-managed KMS key, quyền giải mã có được giới hạn đúng key không?
- Secret được lấy lúc runtime hay bị đưa vào Terraform state/plan?
- `sensitive` có bị hiểu nhầm là không lưu state không?
- Secret có bị đưa vào output, log, command line, artifact, image hoặc cache không?
- Rotation có quy trình chuyển workload và thu hồi bản cũ không?
- Cache/connection pool có refresh trước khi credential hết hạn không?
- Audit log có ghi principal và secret ID mà không ghi giá trị bí mật không?
- Có retry/backoff và xử lý rõ AccessDenied, throttling, timeout không?
- Có runbook thu hồi, rotate và điều tra khi secret bị lộ không?

## Checklist vận hành và kiểm tra định kỳ

- Rà soát principal nào đã đọc từng secret và thu hồi quyền không còn cần.
- Kiểm tra secret không có owner hoặc đã quá hạn sử dụng.
- Xác minh rotation chạy thành công và ứng dụng đã dùng version hiện hành.
- Kiểm tra secret cũ đã bị vô hiệu hóa đúng thời điểm.
- Quét repository, image, artifact và log để tìm credential bị lộ.
- Kiểm tra state và saved plan có chứa secret value; giới hạn quyền đọc tương ứng.
- Kiểm tra cross-account policy, KMS key policy và workload trust policy.
- Theo dõi truy cập bất thường, lỗi xác thực và request vượt tần suất.
- Thử nghiệm quy trình restore hoặc khôi phục secret metadata theo yêu cầu dịch vụ.
- Diễn tập phản ứng sự cố để xác nhận có thể thu hồi và cấp credential mới trong thời gian mục tiêu.

Lấy bí mật từ hệ thống quản lý bí mật theo phạm vi cần thiết giúp giảm số bản sao, giới hạn quyền và tăng khả năng truy vết. Khi Terraform quản lý hạ tầng và quyền truy cập, còn workload lấy secret bằng danh tính riêng tại runtime, tổ chức có thể giữ secret ngoài mã nguồn, hạn chế dữ liệu nhạy cảm trong state/plan và xoay vòng credential mà không phải chia sẻ một khóa tĩnh cho mọi thành phần.
