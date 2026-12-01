# ID token và OIDC để liên kết danh tính với dịch vụ bên ngoài

Pipeline CI/CD thường cần truy cập registry, kho bí mật, tài khoản cloud hoặc cluster để build và triển khai phần mềm. Cách làm truyền thống là lưu access key hoặc token dài hạn trong biến CI/CD rồi cấp cho job. Cách này tạo ra một bí mật phải lưu trữ, xoay vòng và bảo vệ; nếu job hoặc log làm lộ giá trị, người khác có thể sử dụng nó cho đến khi credentials bị thu hồi.

OpenID Connect (OIDC) cho phép GitLab chứng minh danh tính của job với một dịch vụ bên ngoài bằng ID token được ký. Dịch vụ nhận token có thể xác minh token đến từ GitLab, kiểm tra project, branch, pipeline hoặc môi trường được phép, rồi cấp credentials ngắn hạn. Nhờ đó, pipeline có thể sử dụng danh tính workload để truy cập tài nguyên mà không cần lưu một access key dài hạn trong repository.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Bí mật và danh tính, người học sẽ tìm hiểu cách GitLab phát hành ID token, cách OIDC liên kết danh tính với dịch vụ bên ngoài và cách thiết kế điều kiện tin cậy để chỉ job phù hợp mới được cấp quyền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ID token OIDC với CI/CD variable, CI_JOB_TOKEN và OAuth access token.
- Giải thích vai trò của issuer, audience, subject và các claim trong JWT.
- Khai báo ID token bằng từ khóa `id_tokens` trong job của GitLab CI/CD.
- Mô tả cách dịch vụ bên ngoài xác minh chữ ký, issuer, audience, thời hạn và claim của token.
- Thiết kế chính sách tin cậy giới hạn theo project, ref được bảo vệ và môi trường triển khai.
- Giải thích cách trao đổi ID token lấy credentials ngắn hạn và bảo vệ token trong job log.

## ID token và OIDC giải quyết vấn đề gì?

Hãy hình dung một job cần triển khai ứng dụng lên tài khoản AWS. Nếu nhóm lưu access key dài hạn trong CI/CD variables, job nhận được khóa đó mỗi lần chạy. Nhóm phải bảo vệ khóa, giới hạn nơi được cấp, theo dõi việc sử dụng và thay khóa khi có người rời nhóm hoặc nghi ngờ bị lộ.

Với OIDC, GitLab có thể phát hành một ID token cho job. Token chứa thông tin nhận diện và ngữ cảnh của lần chạy, được ký bởi GitLab. AWS xác minh token và kiểm tra điều kiện tin cậy, chẳng hạn token phải đến từ đúng GitLab instance, dành cho AWS STS, thuộc project cụ thể và được tạo từ branch phát hành được phép. Nếu điều kiện đạt, AWS cấp credentials tạm thời cho role đã cấu hình.

Luồng tổng quát:

~~~mermaid
sequenceDiagram
    participant J as GitLab CI job
    participant G as GitLab OIDC issuer
    participant R as Dịch vụ bên ngoài
    participant P as Tài nguyên đích
    J->>G: Yêu cầu ID token theo id_tokens
    G-->>J: JWT đã ký, có issuer và audience
    J->>R: Gửi ID token
    R->>R: Xác minh chữ ký và các claim
    R-->>J: Cấp credentials ngắn hạn
    J->>P: Truy cập bằng credentials tạm thời
~~~

ID token chứng minh danh tính và ngữ cảnh của job. Bản thân token không tự cấp quyền truy cập mọi tài nguyên. Dịch vụ bên ngoài phải có chính sách tin cậy và chính sách quyền riêng để quyết định token nào được chấp nhận, được đổi thành credentials nào và credentials đó có thể làm gì.

## Phân biệt ID token, CI_JOB_TOKEN và access token

Các loại token trong GitLab có mục đích khác nhau:

| Loại | Mục đích chính | Phạm vi sử dụng |
|---|---|---|
| OIDC ID token | Chứng minh danh tính job/pipeline với relying party | Dịch vụ bên ngoài xác minh token và có thể cấp credentials ngắn hạn |
| CI_JOB_TOKEN | Cấp quyền giới hạn cho một số thao tác với GitLab và tài nguyên được GitLab hỗ trợ | API, repository, package hoặc artifact theo quyền và cấu hình cho phép |
| OAuth access token | Đại diện quyền truy cập đã được cấp cho client hoặc người dùng | Gọi API của resource server theo scope và thời hạn của token |
| CI/CD variable chứa secret | Truyền giá trị cấu hình hoặc credentials vào job | Phụ thuộc nguồn biến, phạm vi, quyền và cách job sử dụng |

OIDC là lớp nhận diện được xây dựng trên OAuth 2.0. ID token thường có định dạng JWT, chứa các claim về issuer, audience và chủ thể. OAuth access token được dùng để truy cập API; ID token chủ yếu cung cấp bằng chứng về danh tính và ngữ cảnh. Một hệ thống có thể nhận ID token, xác minh nó rồi cấp access token hoặc credentials riêng.

CI_JOB_TOKEN không thay thế ID token OIDC. Job token chủ yếu phục vụ tích hợp với GitLab và các dịch vụ GitLab cho phép; ID token được thiết kế để một relying party bên ngoài xác minh danh tính của job. Cũng không nên xem ID token như một secret tĩnh có thể lưu để tái sử dụng lâu dài.

## JWT chứa những thông tin gì?

JWT thường gồm ba phần được mã hóa Base64URL và ngăn cách bằng dấu chấm:

1. **Header:** cho biết loại token và thuật toán ký.
2. **Payload:** chứa các claim mô tả issuer, audience, subject, thời hạn và ngữ cảnh.
3. **Signature:** chữ ký giúp bên nhận xác minh token được phát hành bởi issuer có khóa ký tương ứng và nội dung chưa bị thay đổi.

JWT đã ký không đồng nghĩa với dữ liệu được mã hóa. Người có token thường có thể giải mã header và payload để đọc claim. Vì vậy, không đặt mật khẩu, private key hay dữ liệu bí mật vào payload. Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành; nó không làm nội dung trở nên bí mật.

Một số claim quan trọng:

| Claim | Ý nghĩa | Cách relying party sử dụng |
|---|---|---|
| `iss` | Issuer, tổ chức hoặc hệ thống phát hành token | Chỉ chấp nhận đúng GitLab instance đã cấu hình |
| `aud` | Audience, dịch vụ hoặc bên nhận mà token hướng tới | Từ chối token không dành cho dịch vụ này |
| `sub` | Subject, chủ thể được token đại diện | Ràng buộc project, ref hoặc chủ thể theo mẫu đã cấu hình |
| `iat` | Thời điểm phát hành | Kiểm tra token được tạo trong khoảng hợp lệ |
| `nbf` | Thời điểm token bắt đầu có hiệu lực, nếu có | Không chấp nhận token trước thời điểm này |
| `exp` | Thời điểm hết hạn | Từ chối token đã hết hạn |
| `jti` | Định danh duy nhất của token | Hỗ trợ nhận diện từng token trong hệ thống xác minh hoặc kiểm toán |

GitLab ID token còn có thể chứa các claim về project, namespace, pipeline, job, người kích hoạt, ref và môi trường, tùy loại pipeline, cấu hình và phiên bản GitLab. Ví dụ thường gặp là `project_id`, `namespace_id`, `pipeline_id`, `job_id`, `ref`, `ref_type`, `ref_protected`, `environment` và `environment_protected`.

Không phải mọi claim đều có mặt trong mọi token. Ví dụ, claim về environment chỉ có ý nghĩa khi job được cấu hình với environment tương ứng. Relying party cần dựa vào claim được GitLab phát hành trong ngữ cảnh thực tế, không giả định một trường luôn tồn tại.

## GitLab là OIDC issuer

GitLab đóng vai trò OpenID Connect issuer cho ID token của CI/CD. Mỗi GitLab instance có issuer URL riêng. Với GitLab.com, issuer thường là:

~~~text
https://gitlab.com
~~~

Với GitLab Self-Managed, issuer là URL gốc của instance, ví dụ:

~~~text
https://gitlab.example.com
~~~

Relying party thường sử dụng tài liệu discovery OIDC tại đường dẫn `/.well-known/openid-configuration` để tìm metadata của issuer, bao gồm endpoint lấy khóa công khai (JWKS URI). Ví dụ trên GitLab.com:

~~~text
https://gitlab.com/.well-known/openid-configuration
~~~

Metadata discovery cho biết cách kiểm tra token và lấy khóa xác minh. Dịch vụ bên ngoài dùng JWKS để xác minh chữ ký JWT thay vì tin vào nội dung token chỉ vì job đã gửi nó. Với Self-Managed, endpoint phải có thể truy cập an toàn từ relying party và phải trỏ đến đúng instance.

Khi cấu hình trust provider, cần dùng chính xác issuer URL. Không dùng URL của một GitLab instance khác hoặc nhầm URL project với issuer. Nếu instance thay đổi domain, cần rà soát cấu hình OIDC provider và chính sách tin cậy ở dịch vụ bên ngoài.

## Audience giới hạn nơi token được chấp nhận

Audience (`aud`) cho biết token được phát hành cho bên nhận nào. Khi khai báo ID token trong GitLab, job chỉ định audience mà dịch vụ bên ngoài mong đợi. Dịch vụ phải kiểm tra claim này và từ chối token có audience không phù hợp.

Ví dụ, một job cần gửi token đến Vault:

~~~yaml
read_secret:
  stage: deploy
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
  script:
    - ./scripts/read-secret-from-vault.sh
~~~

Trong ví dụ, GitLab cung cấp token trong biến môi trường `VAULT_ID_TOKEN`, với audience hướng đến Vault. Vault cần được cấu hình để chấp nhận đúng issuer và audience đó.

Nếu một job cần truy cập hai dịch vụ độc lập, nên khai báo token riêng cho từng audience:

~~~yaml
deploy:
  stage: deploy
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
    AWS_ID_TOKEN:
      aud: sts.amazonaws.com
  script:
    - ./scripts/deploy-with-vault-and-aws.sh
~~~

Mỗi relying party chỉ chấp nhận audience mà nó đã cấu hình. Không nên dùng một audience chung rộng rãi cho nhiều hệ thống nếu các hệ thống có thể được tách riêng. Audience không thay thế kiểm tra subject hoặc claim; nó chỉ là một phần của chính sách tin cậy.

## Subject và các claim giúp giới hạn quyền

Mặc định, claim `sub` của GitLab ID token thường thể hiện đường dẫn project cùng loại ref và tên ref. Dạng thường gặp:

~~~text
project_path:my-group/my-project:ref_type:branch:ref:main
~~~

Điều này giúp relying party giới hạn token theo project và branch. Ví dụ, role triển khai production có thể chỉ chấp nhận token từ project `my-group/my-project` trên branch phát hành được phép, trong khi job kiểm thử được phép chạy trên nhiều branch nhưng không có quyền triển khai.

Các claim bổ sung như `project_id`, `namespace_id`, `ref_protected` hoặc `environment_protected` có thể giúp xây dựng chính sách chặt hơn nếu dịch vụ bên ngoài hỗ trợ ánh xạ và kiểm tra chúng. Cần kiểm tra cấu trúc claim thực tế của token và khả năng biểu đạt điều kiện của relying party.

Chính sách tin cậy nên giới hạn ít nhất:

- Đúng issuer: GitLab instance mà tổ chức quản lý.
- Đúng audience: dịch vụ đang xác minh token.
- Đúng project hoặc namespace: chỉ repository được phép.
- Đúng ref: branch hoặc tag phát hành được bảo vệ.
- Đúng môi trường: job triển khai staging hoặc production theo quyền riêng.
- Đúng thời hạn: token chưa hết hạn và đã đến thời điểm có hiệu lực.

Không nên cấp quyền chỉ dựa trên tên người kích hoạt hoặc một claim dễ thay đổi nếu mục tiêu là ràng buộc workload. Hãy xác định tài nguyên mà job cần và ràng buộc identity ở mức project, ref, environment phù hợp.

## Khai báo ID token bằng id_tokens

GitLab hỗ trợ từ khóa `id_tokens` ở cấp job. Mỗi mục đặt tên cho biến môi trường nhận JWT và khai báo `aud` cho token đó.

Ví dụ tối giản:

~~~yaml
request_identity:
  stage: deploy
  id_tokens:
    EXTERNAL_ID_TOKEN:
      aud: https://service.example.com
  script:
    - set +x
    - ./scripts/exchange-identity-token.sh
~~~

Trong ví dụ:

1. `request_identity` là job cần danh tính để truy cập dịch vụ.
2. `id_tokens` yêu cầu GitLab phát hành ID token cho job.
3. `EXTERNAL_ID_TOKEN` là tên biến môi trường chứa token.
4. `aud` xác định dịch vụ mà token hướng đến.
5. Script sử dụng token để xác thực với dịch vụ đã cấu hình.

Token chỉ được cung cấp cho job có khai báo tương ứng. Job khác không tự động nhận token chỉ vì chúng nằm trong cùng pipeline. Khi một job cần nhiều dịch vụ, hãy khai báo audience riêng cho từng token và giới hạn quyền sử dụng trong script.

ID token là bearer credential: người nắm giữ token có thể thử sử dụng nó trong thời gian token còn hiệu lực nếu dịch vụ chấp nhận. Không in token, không đưa vào artifact hoặc cache, không ghi vào file log và không truyền cho script không đáng tin cậy.

## Xác minh ID token ở dịch vụ bên ngoài

Relying party không nên chỉ giải mã payload rồi tin các claim. Nó cần xác minh token theo quy trình phù hợp với OIDC/JWT:

1. **Nhận token qua kênh bảo vệ:** chỉ nhận token từ endpoint hoặc giao thức xác thực được thiết kế cho workload.
2. **Kiểm tra định dạng:** xác nhận token có cấu trúc JWT hợp lệ và thuật toán ký được phép.
3. **Xác minh chữ ký:** lấy khóa công khai từ JWKS của issuer và xác minh chữ ký.
4. **Kiểm tra issuer:** claim `iss` phải khớp chính xác issuer đã cấu hình.
5. **Kiểm tra audience:** claim `aud` phải chứa audience mà relying party mong đợi.
6. **Kiểm tra thời hạn:** xác minh `exp`, `nbf` và các claim thời gian liên quan, có xử lý sai lệch đồng hồ hợp lý.
7. **Kiểm tra chủ thể và ngữ cảnh:** ràng buộc `sub`, project, ref, protected status hoặc environment theo chính sách.
8. **Áp dụng quyền tối thiểu:** chỉ cấp quyền trên tài nguyên và hành động mà job cần.

Việc kiểm tra chữ ký là bắt buộc. Nếu chỉ đọc `sub` hoặc `project_id` từ payload mà không xác minh chữ ký, kẻ tấn công có thể tự tạo JWT giả với claim tùy ý.

Relying party nên dùng thư viện OIDC/JWT được duy trì thay vì tự viết thuật toán xác minh. Thư viện cần xử lý đúng việc tải và làm mới JWKS, chọn khóa theo `kid`, xác minh thuật toán, issuer, audience và thời gian. Không chấp nhận `alg=none` hoặc tự động tin thuật toán do token đề xuất mà không có allowlist.

## Ví dụ: dùng GitLab ID token để nhận quyền AWS tạm thời

AWS STS hỗ trợ `AssumeRoleWithWebIdentity`. Job gửi ID token đến AWS STS; AWS xác minh token qua OIDC provider đã cấu hình và cấp credentials tạm thời cho IAM role nếu trust policy khớp.

### Cấu hình OIDC provider và trust policy

Với GitLab.com, quản trị viên AWS tạo IAM OIDC identity provider có URL issuer là `https://gitlab.com` và audience client ID là `sts.amazonaws.com`. Với GitLab Self-Managed, dùng issuer URL của instance và bảo đảm AWS có thể truy cập metadata discovery/JWKS tương ứng.

Trust policy của role cần giới hạn provider, audience và subject. Ví dụ minh họa:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/gitlab.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "gitlab.com:aud": "sts.amazonaws.com",
          "gitlab.com:sub": "project_path:my-group/my-project:ref_type:branch:ref:main"
        }
      }
    }
  ]
}
~~~

Các giá trị `123456789012`, `my-group/my-project` và `main` là giá trị mẫu cần thay bằng account, project path và branch thực tế. IAM role cũng cần policy quyền riêng giới hạn những tài nguyên mà job được phép truy cập. Trust policy quyết định ai có thể nhận role; permission policy quyết định role làm được gì.

Với Self-Managed, tên khóa điều kiện trong AWS phụ thuộc host issuer đã đăng ký, vì vậy cần thay `gitlab.com` bằng hostname phù hợp. Nếu dự án đổi đường dẫn hoặc ref, điều kiện `sub` phải được rà soát và cập nhật có kiểm soát.

### Job nhận token và để AWS CLI đổi credentials

Đặt biến CI/CD `AWS_ROLE_ARN` ở project hoặc group settings với giá trị ARN của role. Biến này không phải access key bí mật, nhưng vẫn nên giới hạn phạm vi và quản lý thay đổi. Job khai báo token với audience `sts.amazonaws.com`:

~~~yaml
deploy_aws:
  stage: deploy
  image:
    name: amazon/aws-cli:2
    entrypoint: [""]
  id_tokens:
    AWS_ID_TOKEN:
      aud: sts.amazonaws.com
  script:
    - |
      set +x
      if [ -z "$AWS_ROLE_ARN" ] || [ -z "$AWS_ID_TOKEN" ]; then
        printf 'error=missing_oidc_configuration\n' >&2
        exit 1
      fi

      umask 077
      token_file="$(mktemp)"
      trap 'rm -f "$token_file"' EXIT
      printf '%s' "$AWS_ID_TOKEN" > "$token_file"

      export AWS_WEB_IDENTITY_TOKEN_FILE="$token_file"
      export AWS_ROLE_SESSION_NAME="gitlab-$CI_PROJECT_ID-$CI_PIPELINE_ID"

      aws sts get-caller-identity
      ./scripts/deploy-to-aws.sh
~~~

AWS CLI sử dụng `AWS_ROLE_ARN` cùng `AWS_WEB_IDENTITY_TOKEN_FILE` để gọi STS và nhận credentials tạm thời. Token được ghi vào file tạm với quyền hạn chế; `trap` xóa file khi shell kết thúc. `set +x` tránh shell in lệnh và giá trị đã mở rộng trong log. Không bật chế độ debug của AWS CLI trong job này nếu chưa đánh giá nguy cơ lộ token hoặc thông tin xác thực.

Ví dụ giả định Runner hỗ trợ Linux shell và image có `aws` CLI cùng các công cụ cần thiết. Trong môi trường thực tế, cần kiểm tra khả năng truy cập mạng tới STS, cấu hình role ARN, trust policy và permission policy. Không ghi token vào artifacts hoặc cache.

## Ví dụ: liên kết với Vault

HashiCorp Vault có thể xác minh GitLab ID token thông qua JWT auth method. Quản trị viên cấu hình Vault để tin cậy issuer của GitLab, lấy khóa xác minh từ metadata/JWKS và tạo role với các điều kiện như:

- `bound_issuer`: issuer URL của GitLab instance.
- `bound_audiences`: audience mà job khai báo trong `id_tokens`.
- `bound_claims`: project, ref, protected status hoặc claim khác mà Vault cần giới hạn.
- `user_claim`: claim được dùng làm danh tính hiển thị hoặc audit identity.
- `policies` và TTL: quyền Vault được cấp và thời hạn của Vault token sau khi đăng nhập.

Job khai báo audience hướng đến Vault:

~~~yaml
read_deploy_secret:
  stage: deploy
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
  script:
    - set +x
    - ./scripts/login-to-vault-and-read-secret.sh
~~~

Script gửi `VAULT_ID_TOKEN` đến endpoint JWT login của Vault theo giao thức đã cấu hình, nhận Vault token ngắn hạn rồi đọc đúng secret path được policy cho phép. Không in ID token, Vault token hoặc nội dung secret ra log. Vault role cần ràng buộc claim cụ thể; chỉ cấu hình issuer và audience mà không giới hạn project/ref có thể cho phép workload rộng hơn dự kiến.

## Bảo vệ ID token trong pipeline

ID token có thời hạn ngắn nhưng vẫn là credentials dạng bearer. Bất kỳ ai lấy được token khi nó còn hiệu lực có thể thử gửi token đến relying party. Vì vậy, cần bảo vệ token như một secret trong toàn bộ thời gian sử dụng:

- Không dùng `echo`, `printf` hoặc lệnh debug để in token.
- Tắt shell tracing (`set -x`) trong đoạn xử lý token.
- Không đưa token vào artifacts, cache, báo cáo kiểm thử hoặc commit.
- Không truyền token cho script từ merge request không đáng tin cậy nếu script có thể gửi token ra ngoài.
- Chỉ khai báo `id_tokens` trong job thực sự cần liên kết với dịch vụ bên ngoài.
- Dùng audience riêng và trust policy giới hạn theo project, ref và environment.
- Tránh lưu token trong file lâu hơn cần thiết; nếu phải ghi file, giới hạn quyền và xóa sau khi dùng.
- Không bật debug trace hoặc verbose logging khi chưa biết công cụ có in headers hay credentials không.

Đặc biệt chú ý pipeline từ fork hoặc branch không được bảo vệ. Mã nguồn trong merge request có thể sửa script của job; nếu job nhận token có quyền truy cập cloud hoặc Vault, mã độc có thể gửi token đến bên ngoài. Không cấp ID token có audience và quyền nhạy cảm cho pipeline không tin cậy. Dùng protected refs, rules, protected environments và Runner phù hợp để kiểm soát đường chạy.

## Thiết kế chính sách tin cậy theo nguyên tắc quyền tối thiểu

Một cấu hình OIDC an toàn cần cả điều kiện ở GitLab lẫn chính sách tại relying party. Chỉ giới hạn một phía có thể chưa đủ.

| Lớp kiểm soát | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Job CI/CD | Job nào thực sự cần ID token? | Chỉ job `deploy_production` khai báo token |
| Audience | Token dành cho dịch vụ nào? | `sts.amazonaws.com` hoặc URL Vault |
| Issuer | Hệ thống nào được phép phát hành? | GitLab.com hoặc URL GitLab Self-Managed |
| Subject/project | Project nào được tin cậy? | Chỉ `my-group/my-project` |
| Ref | Ref nào được phép yêu cầu quyền? | Protected branch `main` hoặc protected tag phát hành |
| Environment | Môi trường nào được triển khai? | Chỉ environment `production` đã bảo vệ |
| Permission policy | Credentials đổi được có quyền gì? | Chỉ cập nhật tài nguyên của một ứng dụng |
| Thời hạn | Token và credentials có hiệu lực bao lâu? | Chỉ đủ thời gian hoàn thành tác vụ |

Trust policy cần chặt hơn với production so với môi trường thử nghiệm. Ví dụ, role production chỉ tin project phát hành, protected branch hoặc tag được phép và job gắn environment production. Job kiểm thử có thể dùng một role khác với quyền đọc hoặc ghi trên tài nguyên thử nghiệm.

Nếu project path có thể thay đổi, hãy xem xét khả năng ràng buộc bằng claim ID ổn định nếu relying party hỗ trợ. Nếu chính sách dùng đường dẫn trong `sub`, cần cập nhật trust policy khi đổi namespace hoặc project path. Luôn kiểm tra token thực tế và chính sách sau mỗi thay đổi định danh.

## Thời hạn token và credentials tạm thời

ID token có các claim thời gian như `iat`, `nbf` (nếu có) và `exp`. Relying party phải kiểm tra chúng và từ chối token không còn hiệu lực. Thời hạn của credentials được cấp sau khi trao đổi là chính sách riêng của dịch vụ bên ngoài; nó có thể ngắn hơn hoặc khác thời hạn của ID token.

Không giả định token có một thời lượng cố định áp dụng cho mọi GitLab instance hoặc cấu hình. Hãy đọc claim `exp` từ token trong quá trình kiểm thử an toàn và đối chiếu với chính sách của relying party. Tránh phụ thuộc vào một giá trị thời gian được mã hóa cứng trong script.

Credentials tạm thời cũng cần quyền tối thiểu. Việc token OIDC ngắn hạn không làm cho một IAM role toàn quyền trở nên an toàn. Nếu role có thể xóa mọi tài nguyên hoặc đọc toàn bộ dữ liệu, job vẫn có phạm vi tác động lớn trong thời gian credentials còn hiệu lực.

## Di chuyển khỏi các JWT CI cũ

Các biến JWT `CI_JOB_JWT` và `CI_JOB_JWT_V2` trước đây được dùng để tích hợp với dịch vụ OIDC/JWT bên ngoài. GitLab đã loại bỏ các biến legacy này từ GitLab 17.0. Với cấu hình mới, hãy dùng từ khóa `id_tokens` để khai báo token và audience một cách rõ ràng trong từng job.

Khi di chuyển:

1. Xác định job đang đọc `CI_JOB_JWT` hoặc `CI_JOB_JWT_V2`.
2. Xác định relying party mong đợi issuer, audience và claim nào.
3. Khai báo `id_tokens` với audience chính xác.
4. Cập nhật trust policy của dịch vụ bên ngoài để chấp nhận token mới và giới hạn project/ref phù hợp.
5. Chạy thử trên môi trường ít quyền, xác minh chữ ký và claim, rồi mới chuyển job phát hành.
6. Xóa cấu hình cũ và thu hồi credentials tĩnh không còn cần thiết.

Không thay một biến JWT cũ bằng token mới mà bỏ qua kiểm tra audience hoặc trust policy. Các dịch vụ có thể yêu cầu audience khác nhau; cấu hình `aud` phải khớp với relying party.

## Lỗi thường gặp và cách khắc phục

### Audience không khớp

Relying party từ chối token nếu `aud` không chứa giá trị mà nó mong đợi. Kiểm tra `aud` trong `id_tokens` và cấu hình audience tại dịch vụ. Không nới lỏng kiểm tra audience để khắc phục nhanh; hãy xác định đúng audience dành cho từng dịch vụ.

### Issuer không đúng GitLab instance

Token từ GitLab Self-Managed có issuer khác GitLab.com. Xác nhận `iss`, discovery URL và JWKS URI của instance. Relying party phải tin đúng issuer và có thể truy cập metadata cần thiết.

### Chữ ký không xác minh được

Kiểm tra relying party lấy đúng JWKS, hỗ trợ thuật toán ký, chọn đúng khóa theo `kid` và cập nhật khóa khi issuer luân chuyển signing key. Không bỏ qua xác minh chữ ký hoặc tự chấp nhận khóa do token cung cấp.

### Subject hoặc claim không khớp

Một branch, project path hoặc ref có thể không đúng với trust policy. Kiểm tra claim `sub` và các claim bổ sung trong token của job tương ứng. Nếu project hoặc namespace đã đổi tên, rà soát điều kiện ràng buộc theo đường dẫn.

### Token hết hạn hoặc chưa có hiệu lực

Relying party cần kiểm tra `exp` và `nbf` cùng đồng hồ hệ thống. Đồng hồ lệch đáng kể có thể làm token bị từ chối. Không kéo dài thời hạn hoặc bỏ kiểm tra chỉ để che lỗi đồng bộ thời gian.

### Job không nhận được ID token

Xác nhận job có khai báo `id_tokens` đúng cấp, tên biến được tham chiếu chính xác và pipeline đang chạy trên cấu hình mới. Job khác không tự động nhận token nếu không khai báo.

### Token bị lộ trong log

Nếu token xuất hiện trong log, coi token là đã bị lộ. Thu hồi hoặc vô hiệu hóa quyền liên quan ở relying party nếu có thể, kiểm tra audit log, rà soát artifact/cache và sửa script để ngăn in token. Với token ngắn hạn, vẫn cần xác định thời gian hiệu lực và quyền mà token có thể đổi được.

### Token hợp lệ nhưng vẫn bị từ chối quyền

Xác minh thành công chỉ chứng minh token được phát hành bởi issuer tin cậy và đáp ứng các kiểm tra xác thực. Relying party vẫn có thể từ chối do trust policy hoặc permission policy. Kiểm tra cả điều kiện nhận role lẫn quyền của role sau khi được cấp.

## Quy trình triển khai OIDC cho một job

Khi tích hợp một dịch vụ mới, có thể làm theo trình tự:

1. **Xác định tài nguyên:** job cần truy cập dịch vụ nào, hành động gì và trong environment nào.
2. **Chọn issuer:** xác định GitLab.com hay GitLab Self-Managed và URL issuer chính xác.
3. **Cấu hình relying party:** đăng ký issuer, discovery/JWKS, audience và trust policy.
4. **Giới hạn danh tính:** ràng buộc project, subject, ref được bảo vệ và environment phù hợp.
5. **Khai báo token:** thêm `id_tokens` ở job và đặt audience theo yêu cầu của dịch vụ.
6. **Trao đổi token:** dùng giao thức hoặc SDK được dịch vụ hỗ trợ để nhận credentials ngắn hạn.
7. **Giới hạn quyền:** cấp quyền tối thiểu và thời hạn phù hợp cho credentials nhận được.
8. **Kiểm tra an toàn:** xác minh chữ ký, issuer, audience, claim, thời hạn và log; thử cả trường hợp bị từ chối.
9. **Đưa vào vận hành:** theo dõi audit log, rà soát trust policy và cập nhật khi project path, branch hoặc environment thay đổi.

## Ghi nhớ

- GitLab ID token là JWT được GitLab ký, dùng để chứng minh danh tính job/pipeline với relying party bên ngoài.
- OIDC liên kết danh tính; ID token không tự cấp quyền truy cập tài nguyên.
- `iss` xác định issuer, `aud` xác định bên nhận, `sub` xác định chủ thể; `exp` và `nbf` giới hạn thời gian hiệu lực.
- `id_tokens` khai báo token ở cấp job và cung cấp token qua biến môi trường theo audience được chọn.
- Relying party phải xác minh chữ ký bằng JWKS, issuer, audience, thời hạn và claim trước khi cấp quyền.
- Dùng trust policy giới hạn project, ref được bảo vệ và environment; permission policy của credentials nhận được cũng phải theo quyền tối thiểu.
- ID token là bearer credential: không in, không lưu artifact/cache và không cấp cho pipeline không tin cậy.
- Dùng `id_tokens` thay cho các biến JWT `CI_JOB_JWT` và `CI_JOB_JWT_V2` đã bị loại bỏ.

## Câu hỏi tự kiểm tra

1. ID token OIDC khác `CI_JOB_TOKEN` và OAuth access token ở mục đích sử dụng như thế nào?
2. Vì sao relying party phải kiểm tra cả chữ ký, issuer và audience thay vì chỉ giải mã payload?
3. Một job khai báo `aud: sts.amazonaws.com`. Điều kiện nào ở AWS cần khớp với audience này?
4. Vì sao trust policy nên ràng buộc project và ref được bảo vệ thay vì chỉ chấp nhận mọi token từ GitLab?
5. Nếu ID token được xác minh thành công nhưng job vẫn không thể triển khai, cần kiểm tra những chính sách nào tiếp theo?

