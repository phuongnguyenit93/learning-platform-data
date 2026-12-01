# Lưu thông tin bí mật ngoài repository

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Pipeline thường cần thông tin xác thực để tải dependency riêng tư, truy cập registry, kết nối database hoặc triển khai ứng dụng. Những dữ liệu như mật khẩu, access token, private key, signing key và certificate riêng là **secrets**. Nếu lưu chúng trực tiếp trong repository, chúng có thể tồn tại lâu dài trong lịch sử Git, bản fork, bản sao cục bộ, log và artifact ngay cả khi đã xóa khỏi phiên bản mới nhất.

Nguyên tắc quan trọng là lưu secrets trong một hệ thống quản lý riêng, chỉ cấp cho job cần dùng, trong thời gian cần thiết và qua danh tính được kiểm soát. GitLab CI/CD hỗ trợ quản lý CI/CD variables, file variables và tích hợp với external secret managers. Các cơ chế này giúp tách cấu hình nhạy cảm khỏi mã nguồn, nhưng vẫn cần thiết kế quyền runner, ref, environment và log phù hợp.

Sau bài học, người học có thể phân loại dữ liệu bí mật, lưu chúng ngoài repository bằng CI/CD settings hoặc secret manager, cấu hình thuộc tính bảo vệ, sử dụng secrets trong job mà không ghi giá trị ra log, và xử lý rotation/revocation khi thông tin bị lộ hoặc hết hạn.

## 1. Phân biệt secrets với cấu hình thông thường

Không phải mọi biến CI/CD đều là bí mật. Hãy phân loại theo mức độ nhạy cảm và tác động nếu giá trị bị lộ:

| Loại dữ liệu | Ví dụ | Cách quản lý phù hợp |
| --- | --- | --- |
| Cấu hình công khai hoặc ít nhạy cảm | `APP_ENV=staging`, tên thư mục output, cờ bật/tắt test | Có thể khai báo trong `.gitlab-ci.yml` hoặc CI/CD variables thông thường |
| Thông tin xác thực | Password, deploy token, API token, registry credential | Lưu trong CI/CD variables được bảo vệ hoặc secret manager |
| Khóa mật mã | Private SSH key, signing key, client private key | Secret manager hoặc file variable với quyền truy cập rất hẹp; ưu tiên khóa ngắn hạn khi có thể |
| Certificate và dữ liệu kết nối | Client certificate, private CA bundle, database credential | Secret manager hoặc file variable; quản lý hạn dùng và phạm vi môi trường |
| Token do nền tảng cấp | `CI_JOB_TOKEN`, OIDC ID token | Dùng đúng phạm vi và thời hạn mà GitLab cấp; không lưu bản sao lâu dài |

Ví dụ, `APP_ENV=staging` có thể là biến cấu hình bình thường. `DEPLOY_TOKEN` có thể cho phép ghi vào registry hoặc triển khai ứng dụng, nên phải được bảo vệ như thông tin xác thực. Một biến có tên không nhạy cảm vẫn có thể chứa secret; hãy phân loại theo giá trị và quyền mà nó cấp.

### Vì sao không lưu secret trong repository?

Một secret được commit có thể xuất hiện trong:

- Lịch sử commit và các branch/tag cũ, kể cả sau khi xóa dòng chứa secret ở commit mới.
- Pull/fork/clone của repository và bản sao trên máy lập trình viên.
- Log của pipeline, output debug, thông báo lỗi hoặc command line.
- Artifact, cache, báo cáo kiểm thử, image container hoặc gói phát hành.
- Bản sao do công cụ tìm kiếm mã nguồn, backup hoặc tích hợp bên ngoài tạo ra.

Xóa secret khỏi file hiện tại không thu hồi quyền mà secret đó cấp. Nếu secret đã được commit hoặc xuất hiện trong log, hãy coi nó là đã bị lộ: thu hồi hoặc rotate trước, sau đó mới xử lý lịch sử Git và các bản sao theo quy trình của tổ chức.

## 2. Lưu secrets bằng CI/CD variables trong GitLab

GitLab cho phép quản lý CI/CD variables trong phần cài đặt của project, group hoặc instance. Người có quyền phù hợp có thể tạo biến với tên, giá trị, môi trường áp dụng và các thuộc tính bảo vệ. Giá trị được cung cấp cho job dưới dạng biến môi trường hoặc đường dẫn đến tệp, tùy loại biến.

Đường dẫn giao diện thường nằm ở **Settings > CI/CD > Variables** của project. Group và instance cũng có thể quản lý variables ở phạm vi tương ứng. Tên mục có thể thay đổi nhẹ theo phiên bản GitLab và quyền của người dùng.

Ví dụ, quản trị viên tạo các biến sau trong GitLab Settings, không ghi giá trị thật vào `.gitlab-ci.yml`:

| Key | Ví dụ về mục đích | Thiết lập gợi ý |
| --- | --- | --- |
| `STAGING_DEPLOY_TOKEN` | Token triển khai staging | Masked, hidden nếu được hỗ trợ, environment scope `staging` |
| `PROD_DEPLOY_TOKEN` | Token triển khai production | Masked, hidden, protected, environment scope `production` |
| `REGISTRY_PASSWORD` | Credential truy cập registry riêng tư | Masked, protected nếu chỉ dùng trên protected ref |
| `SSH_PRIVATE_KEY` | Khóa SSH dùng cho deploy | Type `File`, protected, scope hẹp theo môi trường |

Job chỉ tham chiếu tên biến:

```yaml
deploy-staging:
  stage: deploy
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/deploy.sh --environment staging
```

Script có thể đọc `STAGING_DEPLOY_TOKEN` từ môi trường khi cần xác thực. Không cần và không nên ghi giá trị token vào file YAML. Nếu biến không có trong môi trường job, kiểm tra phạm vi biến, protected ref, environment scope và quyền của người khởi chạy.

### Project, group và instance variables

Chọn phạm vi nhỏ nhất đáp ứng nhu cầu:

- **Project variable** chỉ phục vụ một project. Đây thường là lựa chọn tốt khi secret chỉ dùng cho một ứng dụng.
- **Group variable** có thể dùng chung cho các project trong group. Chỉ dùng khi các project có cùng mức tin cậy và thực sự cần cùng credential.
- **Instance variable** có phạm vi rộng hơn và do quản trị viên instance kiểm soát. Tránh đặt credential có quyền lớn ở phạm vi toàn instance nếu chỉ một vài project cần dùng.

Khi nhiều nguồn khai báo cùng một key, GitLab áp dụng thứ tự ưu tiên biến CI/CD. Vì vậy, không nên dựa vào giả định rằng biến ở group hoặc project luôn thắng biến truyền từ pipeline. Hạn chế quyền truyền pipeline variables và chọn tên biến rõ ràng để tránh ghi đè ngoài ý muốn.

## 3. Các thuộc tính bảo vệ của CI/CD variable

GitLab cung cấp các thuộc tính giúp hạn chế cách và nơi variable được sử dụng. Chúng giải quyết những vấn đề khác nhau, nên cần chọn kết hợp phù hợp.

| Thuộc tính | Tác dụng | Giới hạn cần hiểu |
| --- | --- | --- |
| Masked | Cố gắng che giá trị nguyên dạng trong job log | Không ngăn script đọc hoặc gửi secret ra ngoài; không bảo đảm che được giá trị đã biến đổi hoặc chia nhỏ |
| Hidden | Ẩn giá trị khỏi việc xem lại trong giao diện sau khi lưu, nếu phiên bản và điều kiện hỗ trợ | Không ngăn job được cấp biến sử dụng secret; không thay thế masked hoặc protected |
| Protected | Chỉ cung cấp variable trong ngữ cảnh ref được bảo vệ theo quy tắc GitLab | Cần cấu hình protected branch/tag đúng; không tự giới hạn mọi loại pipeline hoặc mọi môi trường |
| Environment scope | Giới hạn variable theo tên environment của job | Job phải khai báo environment khớp scope; scope không thay thế quyền truy cập môi trường |
| Variable type `File` | Lưu nội dung trong tệp tạm và đặt biến thành đường dẫn đến tệp đó | Job vẫn có thể đọc và làm lộ nội dung; phải bảo vệ tệp và không upload vào artifact |

### Masked không phải là cơ chế bảo mật hoàn chỉnh

Masked giúp giảm nguy cơ giá trị xuất hiện trực tiếp trong log, nhưng job vẫn nhận được secret dưới dạng biến hoặc tệp. Mã độc hoặc script bị sửa có thể gửi giá trị qua mạng, ghi vào artifact, encode trước khi in hoặc đưa vào thông báo lỗi. Vì vậy, masked là lớp giảm rò rỉ vô ý, không phải ranh giới tin cậy.

Giá trị masked phải đáp ứng các điều kiện định dạng do GitLab yêu cầu. Nếu GitLab từ chối bật masked, hãy kiểm tra độ dài, ký tự và định dạng của giá trị theo phiên bản đang sử dụng; không tự nới lỏng yêu cầu chỉ để che một chuỗi bất kỳ. Với secret nhiều dòng như private key, cân nhắc variable type `File` hoặc secret manager.

### Protected giới hạn theo ref

Protected variables được thiết kế cho branch/tag được bảo vệ. Ví dụ, credential production chỉ nên cấp cho job trên branch/tag phát hành được bảo vệ. Nếu pipeline chạy từ branch không được bảo vệ, biến có thể không xuất hiện trong job.

Một số cấu hình GitLab cho phép điều chỉnh việc protected variables có được cung cấp cho merge request pipeline hay không. Đây là quyết định bảo mật quan trọng: merge request từ fork hoặc mã chưa được tin cậy có thể thay đổi script để lấy secret. Chỉ bật khả năng này khi hiểu rõ mô hình quyền, nguồn merge request và mức độ tin cậy của mã.

### Environment scope

Environment scope giúp phân tách credential theo môi trường. Ví dụ, `STAGING_DEPLOY_TOKEN` chỉ áp dụng cho environment `staging`, còn `PROD_DEPLOY_TOKEN` chỉ áp dụng cho `production`. Job phải khai báo `environment:name` khớp với scope thì variable mới được cấp theo cấu hình.

Scope có thể dùng wildcard theo quy tắc GitLab. Hãy tránh scope `*` cho secret production nếu chỉ một environment cần dùng. Cần nhớ environment scope kiểm soát việc cấp biến theo tên environment; quyền ai được deploy vẫn cần được quản lý bằng protected environments, approvals và quyền project.

## 4. Dùng File variable cho khóa và chứng thư

Một số secret có nhiều dòng hoặc được công cụ yêu cầu dưới dạng tệp, ví dụ SSH private key, certificate hoặc cấu hình client. Với variable type `File`, GitLab ghi nội dung biến vào một tệp tạm trong job và đặt giá trị biến thành đường dẫn tới tệp đó.

Ví dụ tạo variable `SSH_PRIVATE_KEY` với type `File` trong Settings > CI/CD > Variables. Job có thể dùng đường dẫn biến như sau:

```yaml
deploy-over-ssh:
  stage: deploy
  variables:
    GIT_STRATEGY: fetch
  script:
    - chmod 600 "$SSH_PRIVATE_KEY"
    - ssh -i "$SSH_PRIVATE_KEY" -o StrictHostKeyChecking=yes deploy@staging.example.invalid "./deploy.sh"
```

Trong ví dụ, `$SSH_PRIVATE_KEY` là đường dẫn tệp tạm, không phải nội dung private key. `chmod 600` giới hạn quyền đọc/ghi cho owner trên hệ Unix. `StrictHostKeyChecking=yes` yêu cầu xác minh host key đã được tin cậy; hãy quản lý `known_hosts` qua cấu hình an toàn, không tắt kiểm tra host key chỉ để lệnh SSH chạy được.

Sau job, GitLab/Runner quản lý vòng đời tệp theo cơ chế thực thi. Không copy tệp secret vào thư mục project, artifact hoặc cache. Nếu script tạo bản sao, hãy xóa trong cùng job và bảo đảm không ghi nội dung ra log. File variable vẫn được cấp cho tiến trình job; job độc hại có thể đọc nó.

## 5. Lấy secret từ external secret manager

Với hệ thống lớn, secrets thường được lưu trong một dịch vụ chuyên dụng như HashiCorp Vault, cloud secret manager hoặc nền tảng quản lý khóa của tổ chức. GitLab có thể tích hợp với các nhà cung cấp được hỗ trợ để job lấy secret khi chạy.

Lợi ích của secret manager:

- Lưu trữ và kiểm soát quyền truy cập tập trung.
- Theo dõi việc truy cập, phiên bản và thay đổi secret.
- Hỗ trợ rotation và thu hồi theo chính sách.
- Cấp credential ngắn hạn hoặc dynamic secret thay vì dùng một token tĩnh lâu dài.
- Tách quyền truy cập theo project, environment, workload identity hoặc danh tính job.

### Dùng danh tính workload thay cho secret bootstrap lâu dài

Một cách tích hợp an toàn là dùng OpenID Connect (OIDC) ID token do GitLab cấp cho job. Job trình token cho secret manager; nhà cung cấp xác minh issuer, audience và claims rồi quyết định có cấp secret hay không. Khi cấu hình đúng, pipeline không cần lưu sẵn một mật khẩu dài hạn để đăng nhập vào secret manager.

```mermaid
sequenceDiagram
    participant J as GitLab job
    participant G as GitLab OIDC
    participant S as Secret manager
    participant A as Ứng dụng/service
    J->>G: Yêu cầu ID token với audience
    G-->>J: Cấp token ngắn hạn
    J->>S: Gửi token để xác thực workload
    S->>S: Kiểm tra issuer, audience và claims
    S-->>J: Cấp secret hoặc credential ngắn hạn
    J->>A: Dùng secret để xác thực
```

Ví dụ khai báo OIDC ID token trong job:

```yaml
deploy-production:
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.invalid
  secrets:
    DEPLOY_PASSWORD:
      vault: production/deploy/password@ops
      token: $VAULT_ID_TOKEN
  script:
    - ./scripts/deploy.sh
```

Đây là ví dụ tích hợp GitLab với Vault; đường dẫn secret, mount/engine, policy, audience và cấu hình xác thực phải khớp với Vault thực tế. Mặc định secret được đưa vào job dưới dạng file variable trong các cấu hình hỗ trợ; khi cần chuỗi trực tiếp, có thể cấu hình `file: false` nếu phù hợp. Không ghi token OIDC hoặc nội dung secret ra log.

Ở phía secret manager, chỉ cho phép issuer/audience mong đợi và ràng buộc claims phù hợp như project, namespace, ref hoặc environment theo khả năng nền tảng. Không chấp nhận token chỉ vì chữ ký hợp lệ; cần giới hạn workload nào được truy cập từng path. Nếu job từ branch thử nghiệm có thể lấy credential production, policy của secret manager đang quá rộng.

## 6. Giới hạn danh tính và quyền của job

Secret chỉ an toàn khi job được cấp nó là job đáng tin cậy. Một pipeline có thể chạy script tùy ý từ repository, vì vậy người có quyền sửa `.gitlab-ci.yml` hoặc script được gọi có thể tác động đến secrets mà job nhận.

Hãy áp dụng các biện pháp sau:

1. Chỉ cấp secret cho job thực sự cần; không đặt credential production ở cấp instance nếu chỉ một project dùng.
2. Tách credential staging và production; dùng environment scope và protected environments để giới hạn người triển khai.
3. Dùng protected variables cho ref được bảo vệ; đánh giá kỹ pipeline từ fork và merge request không tin cậy.
4. Hạn chế người có quyền sửa CI config, quản lý variables và chạy pipeline với biến tùy ý.
5. Giới hạn quyền của deploy token, registry token, database account và cloud role theo hành động cần thực hiện.
6. Ưu tiên token ngắn hạn, OIDC federation và dynamic credentials thay cho credential tĩnh không hết hạn.
7. Tách runner có quyền truy cập production khỏi runner chạy mã không tin cậy; không dùng runner privileged dùng chung cho mọi pipeline.

### Pipeline variables và nguy cơ ghi đè

Người dùng có quyền phù hợp có thể truyền pipeline variables khi khởi chạy pipeline. GitLab áp dụng thứ tự ưu tiên khi nhiều nguồn khai báo cùng một tên. Nếu một biến quan trọng bị ghi đè, job có thể nhận giá trị ngoài dự kiến.

Với các tham số lựa chọn như môi trường hoặc chế độ test, ưu tiên pipeline inputs có kiểu và danh sách giá trị hợp lệ khi phiên bản GitLab hỗ trợ. Hạn chế quyền truyền pipeline variables theo mức vai trò tối thiểu phù hợp. Không dùng một biến đầu vào do người dùng tự do cung cấp để quyết định credential hoặc bỏ qua kiểm soát production.

### `CI_JOB_TOKEN` và token do GitLab cấp

GitLab cung cấp `CI_JOB_TOKEN` trong job để một số thao tác xác thực với GitLab và các tài nguyên được cho phép. Token này có thời hạn gắn với job và quyền được giới hạn theo chính sách GitLab. Khi dùng, hãy cấu hình job token permissions/allowlist phù hợp và chỉ cấp quyền truy cập project cần thiết.

Không lưu `CI_JOB_TOKEN` vào CI/CD variables hoặc artifact. Không coi token này là credential có thể dùng ở mọi API; phạm vi và endpoint được phép thay đổi theo phiên bản, cấu hình project và loại thao tác. Dùng token chuyên dụng hoặc OIDC cho tích hợp bên ngoài khi phù hợp, với quyền nhỏ và vòng đời ngắn.

## 7. Những nơi secrets có thể vô tình bị lộ

Ngay cả khi secret được lưu ngoài repository, job vẫn có thể làm lộ nó. Các điểm cần kiểm tra:

| Nơi rò rỉ | Ví dụ | Biện pháp giảm thiểu |
| --- | --- | --- |
| Job log | `echo "$DEPLOY_TOKEN"`, bật shell trace hoặc debug trace | Không in giá trị; tránh `set -x` quanh lệnh dùng secret; giới hạn quyền đọc log |
| Command line/process list | Truyền token dưới dạng tham số `--password secret` | Dùng file descriptor, file variable hoặc cơ chế stdin/config được bảo vệ nếu công cụ hỗ trợ |
| Artifact | Copy `.env`, private key hoặc config chứa password vào thư mục artifact | Kiểm tra `artifacts:paths`, chỉ upload đầu ra cần thiết và loại bỏ file nhạy cảm |
| Cache | Cache cả thư mục home có credential hoặc file cấu hình | Cache đúng thư mục dependency; không cache credential, key hoặc thư mục chứa secret |
| Container image | Đưa secret vào Dockerfile `ARG`, `ENV` hoặc layer khi build | Dùng cơ chế secret của builder/registry; không bake credential vào image |
| Báo cáo và thông báo | Đính kèm request header hoặc environment vào test report | Redact dữ liệu nhạy cảm trước khi xuất báo cáo |
| Mạng | Script gửi secret đến endpoint không đáng tin cậy | Giới hạn egress, xác minh TLS và chỉ gọi dịch vụ được phép |
| Workspace | Copy secret file vào repository hoặc thư mục dùng chung | Dùng file variable/secret mount và dọn bản sao tạm |

Ví dụ an toàn hơn là dùng biến trong lệnh mà không in nó:

```yaml
publish-package:
  script:
    - npm config set //registry.example.invalid/:_authToken "$NPM_PUBLISH_TOKEN"
    - npm publish
    - rm -f .npmrc
```

Ví dụ này vẫn cần xem xét vị trí `.npmrc`, quyền workspace và hành vi log của công cụ. Tốt hơn nữa, dùng file cấu hình tạm với quyền hạn chế, bảo đảm không được upload thành artifact/cache và xóa khi hoàn tất. Không bật shell tracing cho đoạn script đang xử lý secret.

## 8. Rotation, expiration và revocation

Secret cần vòng đời quản lý rõ ràng. Một credential lâu dài không được rotate sẽ trở thành điểm yếu nếu bị sao chép hoặc nhân viên thay đổi vai trò.

- **Tạo:** sinh credential trong hệ thống đích hoặc secret manager; dùng quyền nhỏ nhất cần thiết.
- **Lưu:** nhập vào CI/CD variable hoặc secret manager qua kênh quản trị an toàn; không commit vào repository.
- **Cấp:** giới hạn project, environment, ref, job và runner được phép sử dụng.
- **Theo dõi:** ghi nhận chủ sở hữu, mục đích, ngày tạo, hạn dùng và nơi đang sử dụng.
- **Rotate:** tạo credential mới, cập nhật nơi cấp, xác minh pipeline thành công rồi thu hồi credential cũ theo quy trình chuyển đổi.
- **Revoke:** thu hồi ngay khi nghi ngờ bị lộ, tài khoản không còn cần quyền hoặc có sự cố bảo mật.
- **Xác minh:** tìm trong log, artifact, cache và lịch sử repository để xử lý bản sao bị lộ; nhớ rằng xóa khỏi Git không thay thế việc revoke.

Với token có thời hạn, đặt lịch thay mới trước ngày hết hạn và cảnh báo khi token gần hết hạn. Với dynamic secret, giảm thời gian sống và quyền truy cập theo thời lượng job. Không để một job triển khai phụ thuộc vào credential cá nhân của một nhân viên.

## 9. Chẩn đoán khi job không nhận được secret

Khi job báo biến rỗng, không tìm thấy file hoặc xác thực thất bại, hãy kiểm tra theo thứ tự:

1. **Tên key:** job tham chiếu đúng chính tả và chữ hoa/thường của variable chưa?
2. **Phạm vi:** variable được tạo ở project, group hay instance; project hiện tại có nằm trong phạm vi không?
3. **Protected:** pipeline chạy trên ref được bảo vệ hay không; variable có được đánh dấu protected không?
4. **Environment scope:** job có khai báo `environment:name` khớp scope của variable không?
5. **Loại biến:** biến là Variable hay File; nếu là File, script có dùng giá trị như đường dẫn không?
6. **Thứ tự ưu tiên:** có pipeline variable hoặc biến cấp job nào ghi đè cùng key không?
7. **Secret manager:** OIDC audience, issuer, claims, policy và đường dẫn secret có khớp không; token còn hạn không?
8. **Quyền truy cập:** người khởi chạy, runner và job có được phép dùng biến/secret ở ngữ cảnh đó không?

Không in giá trị biến để “kiểm tra xem có đúng không”. Có thể kiểm tra biến đã tồn tại mà không hiển thị nội dung:

```yaml
check-secret-presence:
  script:
    - test -n "${DEPLOY_TOKEN:-}" || { echo "DEPLOY_TOKEN is not available"; exit 1; }
    - echo "DEPLOY_TOKEN is available"
```

Đối với File variable, kiểm tra đường dẫn và quyền đọc mà không in nội dung:

```yaml
check-key-file:
  script:
    - test -n "${SSH_PRIVATE_KEY:-}" || { echo "SSH_PRIVATE_KEY path is missing"; exit 1; }
    - test -f "$SSH_PRIVATE_KEY" || { echo "Key file does not exist"; exit 1; }
    - test -r "$SSH_PRIVATE_KEY" || { echo "Key file is not readable"; exit 1; }
```

Các ví dụ trên dùng shell kiểu POSIX; runner Windows cần cú pháp kiểm tra tương ứng. Không dùng `cat`, `env`, `printenv` hoặc `set` để in nội dung secret trong log.

## 10. Checklist thiết kế secrets cho pipeline

- Secrets không nằm trong `.gitlab-ci.yml`, source code, Dockerfile, file `.env` được commit hoặc test fixture.
- Mỗi secret có owner, mục đích, quyền, phạm vi và vòng đời rõ ràng.
- CI/CD variables có masked/hidden/protected/environment scope phù hợp; hiểu rõ giới hạn của từng thuộc tính.
- Secret nhiều dòng hoặc dạng tệp được lưu bằng File variable hoặc secret manager, không copy vào artifact/cache.
- Job chỉ nhận secrets cần thiết; staging và production dùng credential riêng.
- Pipeline từ fork/MR và runner không tin cậy không thể truy cập secrets production.
- Ưu tiên OIDC/dynamic credentials; giới hạn quyền và thời gian sống của token.
- Log, artifact, cache, image và báo cáo không chứa secret; debug trace chỉ bật khi đã đánh giá rủi ro.
- Có quy trình rotate/revoke và xử lý khi secret bị commit hoặc lộ.

Lưu secrets ngoài repository là bước đầu để bảo vệ thông tin xác thực. Một pipeline an toàn còn phải kiểm soát ai có thể sửa job, job nào được cấp secret, runner nào thực thi mã và dữ liệu nào được lưu lại sau khi job kết thúc. Khi những ranh giới này được thiết kế rõ ràng, CI/CD có thể tự động hóa build và triển khai mà không biến repository hoặc log thành nơi lưu credential lâu dài.
