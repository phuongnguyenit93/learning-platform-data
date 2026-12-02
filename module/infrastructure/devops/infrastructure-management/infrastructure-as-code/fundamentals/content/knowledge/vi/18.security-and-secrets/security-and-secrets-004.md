# Dùng thông tin xác thực ngắn hạn và cơ chế liên kết danh tính

Infrastructure as Code (IaC) thường chạy trong máy phát triển, pipeline CI/CD hoặc workload tự động. Những tiến trình này cần xác thực với cloud provider, registry, backend lưu state và các dịch vụ liên quan. Nếu dùng access key hoặc mật khẩu dài hạn được lưu trong biến môi trường, file cấu hình hay hệ thống CI, thông tin xác thực có thể bị sao chép, quên thu hồi hoặc bị lộ qua log và artifact.

Một cách an toàn hơn là dùng **thông tin xác thực ngắn hạn** kết hợp **liên kết danh tính (identity federation)**. Tiến trình chứng minh danh tính với một Identity Provider (IdP) đáng tin cậy, sau đó đổi token nhận dạng lấy quyền truy cập tạm thời ở nền tảng đích. Nhóm có thể giới hạn quyền theo repository, branch, environment, workload hoặc danh tính người dùng mà không phải phát hành một khóa cloud cố định cho mỗi pipeline.

## 1. Danh tính, xác thực và quyền truy cập

Ba khái niệm cần phân biệt:

- **Danh tính (identity):** xác định ai hoặc tiến trình nào đang yêu cầu truy cập, ví dụ người dùng, service account, workload hoặc pipeline.
- **Xác thực (authentication):** chứng minh danh tính thông qua mật khẩu, khóa, chứng thư hoặc token do một IdP cấp.
- **Ủy quyền (authorization):** quyết định danh tính đã xác thực được phép thực hiện hành động nào trên tài nguyên nào.

Token nhận dạng và thông tin truy cập không phải cùng một thứ:

| Thành phần | Mục đích | Có trực tiếp cấp quyền gọi API cloud không? |
|---|---|---|
| OIDC ID token | Chứng minh danh tính và các claim với bên tin cậy | Thường không; token được dùng để liên kết hoặc đổi lấy quyền truy cập |
| SAML assertion | Chuyển thông tin xác thực giữa IdP và dịch vụ nhận | Không tự nó là access key cloud |
| OAuth access token | Cho phép gọi API của resource server theo audience và scope | Có thể, nếu token được dịch vụ đích chấp nhận |
| Temporary cloud credentials | Thông tin xác thực tạm thời do cloud security token service cấp | Có, trong thời hạn và phạm vi quyền được cấp |
| Static access key | Thông tin xác thực dài hạn gắn với danh tính hoặc tài khoản | Có, cho đến khi bị vô hiệu hóa hoặc thu hồi |

OIDC ID token thường chứa các claim như issuer, subject, audience, thời điểm phát hành và thời điểm hết hạn. Cloud provider kiểm tra chữ ký, issuer, audience và điều kiện tin cậy trước khi cho phép đổi token lấy session credentials hoặc impersonate một danh tính dịch vụ.

Việc token chứng minh một pipeline đến từ repository nào không có nghĩa pipeline được phép làm mọi việc. Quyền thực tế vẫn được quyết định bởi role, policy và các ràng buộc ở nền tảng đích.

## 2. Rủi ro của thông tin xác thực dài hạn

Access key dài hạn thuận tiện để bắt đầu tự động hóa nhưng làm tăng phạm vi rủi ro:

- Khóa có thể tồn tại trong repository, file .env, biến pipeline hoặc bản sao lưu.
- Một lần lộ khóa có thể cho phép truy cập lâu sau khi pipeline kết thúc.
- Nhiều nhóm có thể dùng chung một khóa, khiến khó xác định ai thực hiện hành động.
- Luân chuyển khóa đòi hỏi cập nhật nhiều hệ thống và có thể gây gián đoạn.
- Khóa có thể vô tình xuất hiện trong log, debug output, plan artifact hoặc state.
- Việc thu hồi một khóa dùng chung có thể ảnh hưởng nhiều workload cùng lúc.

Thông tin xác thực ngắn hạn làm giảm thời gian một thông tin bị lộ còn có thể sử dụng. Tuy nhiên, thời hạn ngắn không thay thế quyền tối thiểu, kiểm soát nguồn token và giám sát hoạt động. Một token bị đánh cắp vẫn có thể bị lạm dụng trong khoảng thời gian còn hiệu lực.

Nếu hệ thống cũ bắt buộc dùng khóa dài hạn, cần giới hạn quyền, lưu trong secret manager, luân chuyển theo lịch, không dùng chung giữa môi trường và có quy trình thu hồi khi nghi ngờ bị lộ. Nên lập kế hoạch chuyển sang federation khi nền tảng hỗ trợ.

## 3. Vòng đời của thông tin xác thực ngắn hạn

Một luồng liên kết danh tính điển hình:

1. Người dùng hoặc workload bắt đầu một tiến trình đã được xác định, ví dụ job triển khai từ branch được phép.
2. IdP xác thực tiến trình và cấp token có chữ ký, thời hạn và claim phù hợp.
3. Tiến trình gửi token đến dịch vụ liên kết danh tính hoặc Security Token Service của cloud.
4. Cloud xác minh issuer, audience, subject, chữ ký, thời hạn và trust policy.
5. Nếu điều kiện đạt, cloud cấp temporary credentials hoặc cho phép impersonate role/service account.
6. IaC dùng thông tin xác thực tạm thời để gọi API và thực hiện các thao tác được cấp quyền.
7. Khi session hết hạn, SDK hoặc công cụ lấy session mới theo cơ chế được cấu hình; nếu không thể làm mới, thao tác tiếp theo phải xác thực lại.

~~~mermaid
sequenceDiagram
    participant W as Pipeline / Workload
    participant I as Identity Provider
    participant F as Federation / STS
    participant C as Cloud API
    W->>I: Yêu cầu ID token
    I-->>W: Token có issuer, subject, audience, expiry
    W->>F: Đổi token lấy quyền truy cập
    F->>F: Kiểm tra chữ ký và trust conditions
    F-->>W: Temporary credentials / session
    W->>C: Gọi API bằng session credentials
    C-->>W: Kết quả theo policy của role
~~~

Temporary credentials thường gồm access key tạm thời, secret tương ứng và session token hoặc một access token tương đương tùy nền tảng. Chúng có thời hạn hữu hạn và gắn với một danh tính/role cụ thể. Không ghi chúng vào mã nguồn, output, state, artifact hoặc log.

## 4. Liên kết danh tính bằng OIDC cho CI/CD

OpenID Connect (OIDC) là lớp nhận dạng xây dựng trên OAuth 2.0. Trong CI/CD, runner có thể yêu cầu IdP của nền tảng CI cấp một ID token cho job. Cloud provider được cấu hình tin cậy issuer đó và chỉ chấp nhận những claim đáp ứng trust policy.

Các claim cần chú ý:

- **iss (issuer):** IdP đã phát hành token.
- **sub (subject):** danh tính hoặc ngữ cảnh cụ thể, ví dụ repository, branch, environment hoặc workload.
- **aud (audience):** bên nhận dự kiến của token; giúp ngăn token được dùng sai mục đích.
- **exp (expiration):** thời điểm token hết hạn.
- **iat (issued at):** thời điểm token được phát hành.
- **nbf (not before):** thời điểm token bắt đầu có hiệu lực nếu claim được cung cấp.

Trust policy nên giới hạn cụ thể issuer, audience và subject. Không nên tin cậy mọi repository hoặc mọi branch thuộc một tổ chức nếu chỉ một pipeline triển khai production cần quyền. Điều kiện càng rộng thì càng nhiều job có thể cố gắng nhận role.

### Ví dụ luồng GitHub Actions và AWS

Một job có thể yêu cầu OIDC token và dùng action xác thực để nhận role AWS:

~~~yaml
name: Deploy infrastructure

on:
  push:
    branches:
      - main

permissions:
  contents: read
  id-token: write

jobs:
  deploy:
    environment: production
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Obtain temporary AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/iac-production-deploy
          aws-region: ap-southeast-1
          role-session-name: iac-pipeline-run

      - name: Verify caller identity
        run: aws sts get-caller-identity

      - name: Plan infrastructure
        run: terraform plan
~~~

Ví dụ này minh họa cơ chế; trong pipeline được bảo vệ nghiêm ngặt, nên pin action bên thứ ba theo commit SHA đã rà soát thay vì chỉ dựa vào tag có thể thay đổi. Job chỉ được cấp quyền yêu cầu ID token nhờ id-token: write. Action lấy token từ GitHub và đổi token thành session credentials qua AWS STS.

Trust relationship của IAM role AWS cần tin cậy OIDC provider tương ứng và giới hạn audience, subject. Ví dụ policy minh họa:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:ORG/REPO:environment:production"
        }
      }
    }
  ]
}
~~~

Các giá trị account, organization và repository ở đây là chỗ giữ chỗ. Subject thực tế phụ thuộc cách workflow được kích hoạt; job dùng GitHub Environment có subject khác job chỉ ràng buộc branch. Hãy kiểm tra claim thực tế và cấu hình đúng chuỗi, không sao chép điều kiện ví dụ một cách máy móc.

Role được tin cậy còn cần permission policy quy định tài nguyên và hành động mà pipeline được phép thực hiện. Trust policy trả lời “ai có thể nhận role”; permission policy trả lời “role đó được làm gì”.

## 5. Workload identity federation trên các cloud

Các nền tảng cloud có tên gọi và cấu hình khác nhau nhưng cùng hướng đến việc dùng danh tính từ một IdP thay cho khóa dịch vụ dài hạn.

| Nền tảng | Cơ chế thường dùng | Kết quả |
|---|---|---|
| AWS | IAM OIDC provider và STS AssumeRoleWithWebIdentity | Session credentials gắn với IAM role |
| Microsoft Azure | Workload identity federation với Microsoft Entra ID | Token để đăng nhập service principal hoặc managed identity theo cấu hình liên kết |
| Google Cloud | Workload Identity Federation và service account impersonation | Token hoặc credentials ngắn hạn đại diện service account |

### Microsoft Azure

Với Azure, một federated identity credential liên kết issuer và subject của IdP bên ngoài với application registration hoặc managed identity. Job CI dùng token OIDC để đăng nhập qua cơ chế federation, sau đó truy cập tài nguyên theo role assignment được cấp.

Các giá trị như tenant ID, client ID và subscription ID thường là định danh, không phải secret. Bí mật cần bảo vệ là token và credential có quyền truy cập. Không nên đưa client secret dài hạn vào pipeline nếu có thể dùng workload identity federation.

Subject cần giới hạn theo repository, branch hoặc environment phù hợp. Role assignment nên giới hạn scope ở resource group hoặc tài nguyên cần thiết thay vì cấp quyền quản trị toàn subscription.

### Google Cloud

Google Cloud Workload Identity Federation cho phép workload bên ngoài trao đổi token từ IdP đáng tin cậy để nhận quyền truy cập Google Cloud. Nhóm cấu hình workload identity pool và provider, ánh xạ claim thành attribute, sau đó đặt attribute condition để chỉ chấp nhận workload được phép.

Có thể cho phép principal liên kết trực tiếp với tài nguyên hoặc impersonate service account. Nếu dùng service account, cần giới hạn ai được impersonate và chỉ cấp các role cần thiết cho service account đó.

### AWS

AWS IAM OIDC provider tin cậy issuer bên ngoài. Role trust policy quy định audience và subject được phép gọi AssumeRoleWithWebIdentity. STS cấp session credentials theo permission policy của role và các giới hạn session tương ứng.

Trong cả ba nền tảng, cần quản lý riêng hai lớp: cấu hình tin cậy danh tính và quyền trên tài nguyên. Một trust policy quá rộng có thể cho phép workload không mong muốn nhận role; một permission policy quá rộng làm tăng tác động nếu role bị lạm dụng.

## 6. Liên kết danh tính cho workload trong Kubernetes

Ứng dụng chạy trong Kubernetes đôi khi cần gọi API cloud để đọc secret, ghi object, lấy thông tin cấu hình hoặc quản lý dịch vụ. Cách cũ thường gắn access key dài hạn vào Kubernetes Secret rồi đưa vào Pod. Nếu cluster, namespace hoặc Pod bị xâm nhập, khóa có thể bị lấy và sử dụng bên ngoài cluster.

Workload identity cho phép gắn danh tính Kubernetes với danh tính cloud:

- AWS EKS có thể dùng IAM Roles for Service Accounts (IRSA) hoặc EKS Pod Identity tùy kiến trúc.
- Google Kubernetes Engine hỗ trợ Workload Identity Federation cho workload.
- Azure Kubernetes Service hỗ trợ Microsoft Entra Workload ID.

Luồng tổng quát:

1. Pod chạy với Kubernetes ServiceAccount được chỉ định.
2. Kubernetes hoặc cơ chế tích hợp cấp projected token cho workload.
3. Cloud provider xác minh token và ánh xạ ServiceAccount đến role hoặc service account cloud.
4. Workload nhận credential ngắn hạn và gọi API theo quyền được cấp.

Ví dụ manifest Kubernetes chỉ định ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-worker
  namespace: production
~~~

Danh tính cloud được liên kết qua cấu hình riêng của nền tảng, chẳng hạn annotation hoặc trust mapping. Manifest trên tự nó chưa cấp quyền cloud; cần cấu hình federation, role binding và permission policy tương ứng.

Nên tạo danh tính riêng cho từng workload hoặc nhóm workload có cùng nhu cầu quyền. Tránh dùng một ServiceAccount có quyền rộng cho tất cả Pod trong namespace. Cũng cần kiểm soát ai được tạo Pod hoặc thay đổi ServiceAccount, vì quyền tạo workload có thể gián tiếp cho phép sử dụng danh tính đã liên kết.

## 7. Xác thực cho người vận hành

Người phát triển và người vận hành cũng nên dùng danh tính liên kết thay vì access key cá nhân dài hạn:

- Đăng nhập qua SSO hoặc identity center của tổ chức.
- Bật MFA theo chính sách.
- Nhận role tạm thời theo nhiệm vụ và môi trường.
- Dùng profile hoặc credential process của CLI để lấy và làm mới session theo cơ chế của nền tảng.
- Tách quyền đọc/plan khỏi quyền apply hoặc quản trị.
- Dùng tài khoản break-glass riêng, kiểm soát nghiêm ngặt và ghi audit khi cần truy cập khẩn cấp.

Ví dụ, một kỹ sư có thể đăng nhập qua AWS IAM Identity Center bằng CLI, rồi chạy Terraform bằng credential tạm thời từ profile. Với Azure CLI hoặc Google Cloud CLI, người dùng có thể xác thực qua tài khoản tổ chức và dùng token ngắn hạn. Cách đăng nhập và thời hạn session tùy cấu hình của tổ chức.

Không nên chia sẻ session token giữa người dùng. Không lưu token trong shell history, file cấu hình được commit hoặc tài liệu hướng dẫn chung.

## 8. Cấu hình Terraform sử dụng danh tính liên kết

Terraform có thể lấy credential thông qua chuỗi xác thực chuẩn của SDK/provider, ví dụ biến môi trường, profile đăng nhập, web identity token hoặc role assumption. Cách cấu hình phụ thuộc provider và backend.

Ví dụ provider AWS dùng role đích:

~~~hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  type = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
~~~

Trong pipeline, danh tính runner có thể được liên kết qua OIDC để nhận credential nguồn tạm thời; provider sau đó assume role triển khai theo cấu hình. ARN của role và region là thông tin cấu hình, không phải secret. Token và session credentials phải được cung cấp qua cơ chế xác thực, không đưa vào biến Terraform hoặc tệp tfvars.

Với AWS SDK, web identity thường có thể được cấu hình qua các biến môi trường như AWS_ROLE_ARN và AWS_WEB_IDENTITY_TOKEN_FILE khi runner hoặc action tạo token file phù hợp. Provider sử dụng SDK để trao đổi token lấy session credentials. Cách triển khai chính xác cần khớp phiên bản provider, SDK và môi trường CI.

### Backend và provider là hai đường xác thực riêng

Terraform backend được khởi tạo trong giai đoạn init, trước khi provider của cấu hình được dùng để quản lý tài nguyên. Vì vậy:

- Credential để đọc/ghi state backend phải được cấu hình riêng theo cơ chế backend hỗ trợ.
- Credential cho provider quản lý tài nguyên được cấu hình theo provider và SDK tương ứng.
- Không giả định provider đã assume role thì backend tự động dùng cùng role.
- Không giả định biến Terraform hoặc output có thể được dùng để cấu hình backend.

Ví dụ, backend S3 cần quyền đọc/ghi object state và có thể cần quyền khóa state theo cơ chế backend đang sử dụng. IAM role cho provider có thể cần quyền tạo VPC hoặc máy chủ. Hai tập quyền có thể khác nhau và nên được thiết kế riêng nếu quy trình hỗ trợ.

## 9. Thiết kế trust policy chặt chẽ

Federation chuyển một phần ranh giới bảo mật sang mối quan hệ tin cậy giữa IdP và cloud. Cần giới hạn điều kiện nhận dạng một cách cụ thể:

- Chỉ tin cậy issuer chính xác, có HTTPS và metadata/JWKS phù hợp.
- Kiểm tra audience đúng với dịch vụ nhận token.
- Giới hạn subject theo repository, branch, environment, namespace hoặc ServiceAccount.
- Ưu tiên điều kiện khớp chính xác thay vì wildcard rộng.
- Tách role cho development, staging và production.
- Yêu cầu approval hoặc protected environment trước job triển khai production.
- Rà soát claim mapping và attribute condition khi thay đổi cấu trúc repository hoặc pipeline.
- Thu hồi federation provider hoặc trust mapping khi IdP, repository hay workload không còn được tin cậy.

Không nên chỉ kiểm tra tên repository nếu cùng repository có nhiều branch với mức độ tin cậy khác nhau. Ví dụ, job chạy từ pull request của fork không nên nhận role production. Với workflow dùng environment, cần bảo vệ quyền thay đổi environment và người có quyền phê duyệt deployment.

## 10. Quyền tối thiểu và phân tách vai trò

Sau khi xác thực thành công, role hoặc service account cần có quyền tối thiểu:

| Vai trò | Quyền thường cần | Giới hạn nên áp dụng |
|---|---|---|
| Validate/lint | Đọc repository và dependency cần thiết | Không cần quyền thay đổi cloud |
| Plan | Đọc tài nguyên, đọc state và tạo plan | Hạn chế quyền ghi/xóa; có thể cần quyền đọc API để refresh |
| Apply | Tạo hoặc cập nhật tài nguyên thuộc phạm vi triển khai | Chỉ cấp cho môi trường và resource cần thiết |
| Cleanup test | Xóa tài nguyên thử nghiệm do lần chạy tạo | Giới hạn bằng account, tag hoặc namespace test |
| Workload runtime | Gọi API cần thiết cho chức năng ứng dụng | Không cấp quyền triển khai hạ tầng nếu không cần |

Plan không phải lúc nào cũng chỉ cần quyền đọc tuyệt đối: một số provider hoặc quy trình có thể cần quyền bổ sung để đọc metadata hoặc truy vấn dịch vụ. Cần kiểm tra quyền thực tế của từng provider và giới hạn theo resource/action phù hợp.

Có thể dùng role khác nhau cho plan và apply. Nếu dùng cùng một role, hãy đảm bảo pipeline chỉ thực hiện apply sau khi plan được rà soát và phê duyệt theo quy trình. Với production, danh tính apply nên bị giới hạn theo protected branch/environment và có audit.

## 11. Thời hạn, làm mới token và lỗi xác thực

Temporary credentials có thời hạn. Pipeline hoặc workload phải hoàn thành thao tác trong thời hạn session hoặc có khả năng lấy credential mới theo cơ chế được hỗ trợ.

Các tình huống thường gặp:

- Token IdP đã hết hạn trước khi được đổi lấy session.
- Session cloud hết hạn giữa một lần triển khai dài.
- Runner không còn token file hoặc không thể gọi endpoint lấy token.
- Audience hoặc subject không khớp trust policy.
- Thời gian hệ thống lệch khiến token bị xem là chưa có hiệu lực hoặc đã hết hạn.
- Role trust hợp lệ nhưng permission policy thiếu quyền trên tài nguyên.
- Credential nguồn có thể nhận role nhưng role đích hoặc trust relationship bị thay đổi.

Khi xử lý lỗi:

1. Xác định lỗi xảy ra ở bước lấy ID token, đổi token, assume role hay gọi API tài nguyên.
2. Kiểm tra issuer, audience, subject và thời hạn token mà không in toàn bộ token vào log.
3. Xác minh role trust policy và permission policy riêng biệt.
4. Kiểm tra runner có quyền yêu cầu token và truy cập endpoint federation không.
5. Kiểm tra session duration và khả năng SDK làm mới credential.
6. Nếu session đã hết hạn, xác thực lại và tạo plan mới khi trạng thái có thể đã thay đổi.

Không nên giải quyết lỗi bằng cách tăng thời hạn token vô hạn hoặc chuyển sang khóa dài hạn có quyền rộng. Hãy tìm nguyên nhân ở trust, claim, quyền và cơ chế refresh.

## 12. Bảo vệ token và session trong pipeline

Token ngắn hạn vẫn là bí mật trong thời gian hiệu lực. Các thực hành cần áp dụng:

- Không in JWT, access key, secret key hoặc session token vào log.
- Không lưu token trong artifact hoặc cache dùng chung.
- Hạn chế quyền truy cập runner và cô lập job chạy mã không đáng tin cậy.
- Không cho pull request từ fork truy cập secret hoặc role triển khai nhạy cảm.
- Dùng action/plugin đã rà soát và pin phiên bản hoặc commit.
- Không chia sẻ workspace hoặc filesystem giữa job có mức tin cậy khác nhau nếu có thể tránh.
- Dùng session name hoặc source identity để truy vết pipeline, commit và lần chạy.
- Thu hồi trust hoặc role khi repository, runner hay workload bị xâm nhập.

Nếu token bị lộ, hãy xác định issuer, subject, audience, thời hạn và role có thể nhận được. Thu hồi hoặc vô hiệu hóa trust mapping khi cần, giới hạn role policy, kiểm tra audit log và điều tra những hành động đã thực hiện. Việc token sắp hết hạn không thay thế điều tra sự cố.

## 13. Ghi nhận và kiểm toán hoạt động

Danh tính liên kết giúp audit log thể hiện rõ hơn workload hoặc pipeline nào đã thực hiện thao tác. Nên đặt session name hoặc source identity chứa thông tin có thể truy vết như:

- Tên repository và workflow.
- Commit hoặc release ID.
- Pipeline run ID.
- Môi trường triển khai.
- Tên workload hoặc Kubernetes ServiceAccount.

Tránh đưa dữ liệu nhạy cảm hoặc token vào tên session. Các log như AWS CloudTrail, Azure Activity Log và Google Cloud Audit Logs có thể ghi nhận việc nhận role và các thao tác API sau đó. Cần liên kết sự kiện federation với hành động tài nguyên để điều tra toàn bộ chuỗi.

Định kỳ rà soát:

- Role nào không còn được sử dụng?
- Trust policy có wildcard hoặc subject quá rộng không?
- Role có quyền vượt quá nhu cầu của pipeline không?
- Có danh tính nào dùng chung giữa production và non-production không?
- Có hoạt động nhận role ngoài branch, repository hoặc workload dự kiến không?
- Session name và audit log có đủ dữ liệu để truy vết không?

## 14. Ví dụ kiến trúc triển khai IaC bằng federation

Một quy trình CI/CD có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    A["Commit vào protected branch"] --> B["CI runner"]
    B --> C["IdP cấp OIDC token"]
    C --> D["Cloud kiểm tra issuer, audience, subject"]
    D --> E["Cấp session ngắn hạn"]
    E --> F["Terraform init: backend identity"]
    E --> G["Terraform provider: deployment role"]
    F --> H["Đọc / ghi state theo quyền backend"]
    G --> I["Plan và apply theo permission policy"]
    I --> J["Cloud audit logs"]
~~~

Trong kiến trúc này, CI runner không lưu access key cloud dài hạn. Trust policy giới hạn repository và environment được nhận role. Backend có quyền truy cập state riêng; provider có quyền quản lý tài nguyên. Plan được rà soát trước khi apply, và audit log ghi nhận session cùng các thao tác.

Nếu runner cần hai role khác nhau cho backend và provider, cần cấu hình rõ đường xác thực của từng thành phần. Có thể dùng một role tách quyền theo thiết kế tổ chức, nhưng không nên gộp quyền rộng chỉ để giảm số bước cấu hình.

## 15. Lộ trình chuyển từ khóa dài hạn sang federation

Việc chuyển đổi nên được thực hiện theo từng workload:

1. **Kiểm kê:** xác định pipeline, người dùng và workload đang dùng access key hoặc secret dài hạn.
2. **Xác định quyền hiện tại:** ghi nhận API, resource và hành động thực tế mà mỗi danh tính cần.
3. **Tạo trust provider:** cấu hình issuer, audience và claim mapping cho IdP được chọn.
4. **Tạo role riêng:** xây dựng trust policy chặt và permission policy tối thiểu cho từng môi trường.
5. **Thử nghiệm:** chạy pipeline hoặc workload test, xác minh danh tính nhận được và thao tác API.
6. **Chuyển đổi:** thay cơ chế lấy credential trong pipeline; loại bỏ khóa dài hạn khỏi cấu hình chạy.
7. **Giám sát:** kiểm tra audit log, lỗi hết hạn, quyền thiếu và hoạt động ngoài dự kiến.
8. **Thu hồi:** vô hiệu hóa access key cũ sau khi xác nhận không còn consumer phụ thuộc.
9. **Rà soát định kỳ:** kiểm tra trust policy, role, thời hạn và danh tính không còn sử dụng.

Không xóa khóa cũ trước khi biết pipeline nào còn phụ thuộc, nhưng cũng không để khóa cũ tiếp tục có quyền rộng sau khi chuyển đổi thành công. Giai đoạn chuyển tiếp cần có thời hạn và chủ sở hữu rõ ràng.

## 16. Nguyên tắc sử dụng thông tin xác thực ngắn hạn

- Ưu tiên OIDC/SAML federation hoặc cơ chế workload identity do nền tảng hỗ trợ.
- Phân biệt ID token, access token và temporary cloud credentials.
- Giới hạn trust theo issuer, audience, subject, repository, branch, environment hoặc workload.
- Tách trust policy khỏi permission policy; xác thực đúng không đồng nghĩa được cấp quyền rộng.
- Dùng role/service account riêng theo môi trường và trách nhiệm.
- Cấu hình backend và provider Terraform theo đường xác thực riêng của từng thành phần.
- Không lưu token hoặc session credentials trong mã nguồn, state, output, artifact và log.
- Bảo đảm SDK có thể làm mới session hoặc pipeline có thể xác thực lại khi cần.
- Gắn session với thông tin truy vết và theo dõi qua audit log.
- Chuyển đổi và thu hồi khóa dài hạn theo lộ trình có kiểm soát.

Thông tin xác thực ngắn hạn kết hợp liên kết danh tính giúp IaC và CI/CD truy cập cloud mà không phải phân phối khóa dài hạn cho từng tiến trình. Khi trust policy được giới hạn chính xác, role có quyền tối thiểu và hoạt động được ghi nhận đầy đủ, nhóm có thể giảm nguy cơ lộ credential và kiểm soát rõ danh tính nào được phép thay đổi hạ tầng.
