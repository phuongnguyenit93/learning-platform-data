# Quản lý bí mật bên ngoài mã nguồn và xử lý khi bí mật bị lộ trên Bitbucket

## Mục tiêu học tập

Hoàn thành bài học này, người học có thể:

1. Nhận diện **bí mật (secret)** trong hệ thống Git/DevOps: API token, private key, mật khẩu, signing key, database credential, webhook secret và cloud access key; phân biệt secret với cấu hình thông thường.
2. Xác định các đường rò rỉ từ **repository, Git history, branch/fork, pull request, comment, Bitbucket Pipelines, logs, artifacts, image, runner** và hệ thống tích hợp.
3. Chọn nơi lưu secrets **ngoài mã nguồn**: secret manager, kho bí mật tổ chức, secured workspace/repository/deployment variables của Bitbucket Cloud hoặc credentials ngắn hạn qua **OIDC**.
4. Cấu hình và sử dụng **secured variables** có phạm vi phù hợp mà không đưa giá trị thật vào `bitbucket-pipelines.yml`, CLI arguments, logs hoặc tài liệu.
5. Hiểu giới hạn che log, vòng đời secrets, quyền của người có thể sửa script CI, nguy cơ từ fork/PR chưa tin cậy và sự khác biệt giữa môi trường test, staging, production.
6. Thiết kế quy trình phòng ngừa bằng `.gitignore`, file cấu hình mẫu, code review, pre-commit/CI secret scanning được phê duyệt và quyền tối thiểu.
7. Khi nghi ngờ bị lộ, thực hiện có thứ tự **phát hiện → báo động và phân loại → thu hồi/vô hiệu hóa → cấp lại và cập nhật người dùng → xác minh → làm sạch bản sao → hậu kiểm**.
8. Giải thích tại sao **xóa một dòng trong commit mới, chuyển repository sang private hoặc rewrite Git history** không làm credential đã bị lộ trở lại an toàn.
9. Ghi sự cố và bằng chứng có phân quyền, không đưa **chính giá trị secret** vào ticket, log, chat hoặc báo cáo.
10. Hoàn thành diễn tập trong repository sandbox với **chuỗi giả vô giá trị**, có checklist xác minh và phân công trách nhiệm.

Đây là bài thuộc chương **Bảo mật** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun hướng dẫn cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và phát hành theo nhóm. Quản lý secrets là một yêu cầu xuyên suốt: chỉ cần một credential có quyền rộng xuất hiện trong Git hoặc một pipeline log là khả năng bảo vệ của các bước review/merge phía sau có thể bị vô hiệu hóa.

> **Phạm vi:** Tập trung vào **Bitbucket Cloud** và các thực hành bảo vệ hệ thống tổ chức. Menu, gói sản phẩm và khả năng tích hợp có thể thay đổi; luôn kiểm tra tài liệu Atlassian hiện hành và chính sách nội bộ. Những repository, tài khoản, incident, token và đường dẫn trong bài là **giả định hoặc placeholder vô hại**. **Không dùng secret thật để luyện tập, không cố truy xuất credential của người khác, không cố tình đẩy bí mật lên public repository để thử công cụ.**

## 1. Vì sao secret không được nằm trong mã nguồn?

### 1.1. Thế nào là một secret?

Một **secret** là dữ liệu mà việc biết/sử dụng nó có thể cho phép xác thực, ký một thông điệp, giải mã dữ liệu, mở kết nối hoặc thực hiện hành động cần quyền. Ví dụ:

| Loại | Ví dụ tên biến hoặc file | Tác động nếu lộ |
| --- | --- | --- |
| API access token | `PAYMENTS_API_TOKEN`, `BITBUCKET_ACCESS_TOKEN` | Gọi API và truy cập tài nguyên theo scopes của token. |
| Cloud credential | `AWS_SECRET_ACCESS_KEY`, service account JSON | Đọc/ghi tài nguyên cloud, có thể dẫn tới chi phí hoặc lộ dữ liệu. |
| SSH private key | `id_ed25519`, deploy key private | Git clone/push, truy cập máy chủ hoặc dịch vụ tùy quyền. |
| Database password/DSN | `DB_PASSWORD`, URL chứa user/password | Đọc/sửa dữ liệu, truy cập database. |
| Webhook signing secret | `WEBHOOK_SIGNING_SECRET` | Giả mạo một sự kiện nếu receiver dùng secret để xác thực. |
| OAuth client secret / refresh token | `OAUTH_CLIENT_SECRET`, `REFRESH_TOKEN` | Đổi token hoặc truy cập API dưới danh tính được cấp. |
| JWT/session signing key | `JWT_SIGNING_KEY` | Giả mạo tokens/sessions nếu triển khai tin vào chữ ký đó. |
| Private TLS/PKI key | `tls.key`, `server.key` | Mạo danh dịch vụ hoặc giải mã trong một số tình huống. |
| Encryption master/data key | `KMS_KEY_MATERIAL` | Giải mã dữ liệu hoặc thay đổi trust boundary. |

**Không phải mọi biến môi trường đều là secret.** `APP_ENV=staging`, URL public hoặc cờ tính năng không nhạy cảm có thể được lưu trong YAML khi thích hợp. Điều quan trọng là **quyền và tác động thực tế**, không phải chỉ tên biến.

### 1.2. Vì sao repository private vẫn có rủi ro?

Repository private giúp hạn chế một số đối tượng đọc Git, nhưng không xóa các nguy cơ:

- Thành viên có quyền clone/fork có thể giữ một **bản sao local** lâu dài.
- PR diff, commit patch, notification hoặc công cụ review có thể sao chép chuỗi bí mật.
- CI script, container và tiến trình con có thể **đọc environment variables** nếu được cấp.
- Runner tự quản lý có filesystem/cache/volumes hoặc kết nối mạng nhạy cảm.
- Token có thể nằm trong artifact, Docker layer, logs hoặc bản backup.
- Một tài khoản, máy tính hoặc ứng dụng tích hợp bị xâm nhập có thể đọc dữ liệu từng được truy cập.
- Việc chuyển repo từ public thành private **không thu hồi** bản sao đã được tải về.

Vì thế **bảo vệ secret ở nguồn cấp quyền** quan trọng hơn việc chỉ ẩn dòng chứa secret trên màn hình Git.

### 1.3. Một commit có secret tạo ra bao nhiêu bề mặt?

```mermaid
flowchart TD
    A["Secret bị thêm vào file"] --> B["Git commit local"]
    B --> C["Push lên Bitbucket Cloud"]
    C --> D["Branches / tags / forks / clones"]
    C --> E["Pull request diff & comments"]
    C --> F["Pipelines, runner và build logs"]
    F --> G["Artifacts, cache, image layers"]
    C --> H["Webhooks / tích hợp / backups"]
    D --> I["Bản sao ngoài quyền kiểm soát"]
    E --> I
    G --> I
    H --> I
    I --> J["Thu hồi credential và kiểm tra<br/>quyền/hoạt động đã diễn ra"]
```

Một commit sửa `config.env` thành `API_TOKEN=<removed>` **không xóa secret ở commit trước**, và càng không vô hiệu hóa key trên hệ thống phát hành credential.

### 1.4. Ba nguyên tắc nền tảng

1. **Không đặt secret trong Git**, kể cả file đánh dấu private, nhánh chưa merge hoặc README dành cho nhân viên.
2. **Cấp quyền ít nhất, tồn tại ngắn nhất**: chọn credential chỉ đúng tài nguyên/môi trường, TTL và cách thu hồi khả thi; dùng federated identity/OIDC khi được hỗ trợ.
3. **Giả định secret đã bị lộ thì phải thu hồi hoặc xoay vòng** theo mức độ rủi ro; không coi xóa file, squash PR hay masking log là đủ.

## 2. Lập danh mục và phân loại bí mật trước khi cấp quyền

### 2.1. Lập inventory không lưu giá trị secret

Nhóm nên có **danh sách metadata** bí mật:

```yaml
secret_id: "checkout/staging/api-token"
purpose: "Checkout staging calls sandbox payment API"
owner_team: "Checkout"
provider: "<APPROVED_VAULT_OR_CREDENTIAL_SYSTEM>"
environment: "staging"
scope: "payment-sandbox/read-and-test"
created_or_last_rotated: "<DATE_ONLY>"
expiry_or_ttl: "<TTL_OR_REVIEW_DATE>"
consumers:
  - "Bitbucket pipeline deployment: staging"
  - "Sandbox service checkout-api"
incident_contact: "<SECURITY_OR_ON_CALL_GROUP>"
last_access_review: "<DATE>"
value: "<NEVER_STORE_THE_ACTUAL_SECRET_HERE>"
```

Trong hệ thống inventory thực, **bỏ hẳn field `value`**, chỉ giữ secret ID/path và metadata. Ví dụ trên dùng placeholder để nhấn mạnh thông tin cấm lưu. Inventory nên được phân quyền theo team, không công khai toàn workspace nếu tiết lộ tên dịch vụ/môi trường cũng nhạy cảm.

### 2.2. Gán mức độ rủi ro

| Mức độ tham khảo | Ví dụ | Xử lý khi nghi lộ |
| --- | --- | --- |
| **Critical** | Production signing key, cloud admin key, DB credential chứa dữ liệu nhạy cảm | Incident khẩn cấp, cô lập/thu hồi theo runbook, đánh giá phạm vi và dấu hiệu lạm dụng. |
| **High** | Production deployment token, repository/project write token, webhook signing secret bảo vệ hành động quan trọng | Thu hồi/rotate ưu tiên, kiểm tra API audit, production deploys và consumer. |
| **Medium** | Sandbox API key scope hẹp, test DB password không chứa dữ liệu thật | Rotate và kiểm tra môi trường sandbox, xác định khả năng pivot/lateral movement. |
| **Low/non-secret** | URL public, tên environment, feature flag không nhạy cảm | Không mặc định coi là credential; kiểm tra policy dữ liệu. |

Mức độ thực tế còn phụ thuộc **scopes, tuổi thọ, network reachability, dữ liệu và khả năng phát hành token mới**, không chỉ prefix của tên.

### 2.3. Mỗi secret cần owner và vòng đời

Một secret không có owner rất khó được rotate và có thể tồn tại nhiều năm:

1. **Request:** Team ghi mục đích, tài nguyên, permission cần có.
2. **Issue:** Owner tạo credential trong công cụ được phép.
3. **Store:** Đưa vào secret manager hoặc secured variable phù hợp; không gửi qua chat.
4. **Use:** Chỉ cấp vào runtime/môi trường cần thiết.
5. **Observe:** Theo dõi access logs, bất thường và tình trạng hết hạn.
6. **Rotate:** Chuyển sang credential mới theo lịch hoặc ngay khi có incident.
7. **Revoke:** Vô hiệu hóa credential cũ, xác minh đã mất hiệu lực.
8. **Retire:** Xóa mapping/inventory khi không còn consumers, lưu audit record không nhạy cảm.

### 2.4. Phân biệt ba loại định danh

| Loại | Gắn với ai? | Thực hành |
| --- | --- | --- |
| **User credential** | Tài khoản cá nhân | Không chia sẻ password/API token cá nhân cho CI; có thể thay đổi khi nghỉ việc/2FA. |
| **Machine/service identity** | Ứng dụng hoặc repo dùng cho automation | Scope hẹp, owner rõ, expiry/rotation và revoke được. |
| **Workload identity ngắn hạn** | Một pipeline step/runner hoặc service instance | Ưu tiên OIDC/federated identity để nhận token theo phiên và trust claims. |

Đừng tạo một workspace-wide admin token để mọi repo dùng, chỉ vì thuận tiện. Nếu cần quyền cross-repository, xác định cụ thể repo/project nào cần, với service identity hoặc chính sách được phê duyệt.

## 3. Chọn nơi lưu secrets: bên ngoài Git, đúng phạm vi

### 3.1. Bảng quyết định

| Nơi quản lý | Dùng khi nào? | Lưu ý bảo mật |
| --- | --- | --- |
| **Secret manager tổ chức** | Nhiều hệ thống, rotation/audit/lease, production, yêu cầu tuân thủ | Cần IAM, chính sách đường mạng, token ngắn hạn và audit. |
| **Bitbucket secured deployment variable** | Credential chỉ dùng cho một môi trường, ví dụ staging/production | Chỉ có trong deployment step tương ứng; kết hợp deployment permissions nếu gói hỗ trợ. |
| **Bitbucket secured repository variable** | Token CI dành riêng một repo, dùng nhiều steps được phép | Người có quyền thay pipeline/script có thể tác động quyền sử dụng; giới hạn scopes. |
| **Bitbucket secured workspace variable** | Credential thực sự cần dùng nhiều repo | Phạm vi rộng, tăng blast radius; cân nhắc tách riêng hoặc secret manager. |
| **OIDC federation** | Cloud/vendor có hỗ trợ trust exchange | Không cần lưu long-lived key của cloud trong Bitbucket; cấu hình claims/audience/TTL. |
| **OS keychain/secret store local** | Developer cần phát triển local | Không đưa credential vào dotfile đồng bộ/Git; kiểm soát quyền máy cá nhân. |
| **File `.env` local không track** | Sandbox/dev, khi chưa có secret manager được cấp | Quyền file và `.gitignore`, không coi là kho secrets production. |

**“Ngoài mã nguồn” không có nghĩa “không có rủi ro”.** Secrets trong secured variable vẫn được **cấp cho script khi runtime**. Nếu mã/script chưa tin cậy có quyền chạy với biến đó, việc ẩn giá trị trong UI không ngăn được việc **lạm dụng credential**.

### 3.2. Đường đi an toàn qua các môi trường

```text
Repository source:
  .env.example        # Chỉ tên biến + placeholder an toàn
  bitbucket-pipelines.yml  # Chỉ tham chiếu $VARIABLE_NAME
  application code    # Nhận giá trị qua env/secret provider

Environment:
  developer laptop    -> OS keychain / .env ignored
  CI unit test        -> mock credentials / sandbox scope
  staging             -> staging deployment variable / secret manager
  production          -> production deployment variable / OIDC + IAM
```

Tránh dùng chung `PAYMENT_API_TOKEN` cho cả test, staging và production. Nếu cùng tên biến là cần thiết do ứng dụng, mỗi environment nên có **giá trị khác nhau**, source/cấp quyền khác nhau và sự phân tách được kiểm tra.

### 3.3. Ví dụ cấu trúc repository

```text
checkout-api/
├── .gitignore
├── .env.example
├── bitbucket-pipelines.yml
├── src/
│   └── config.ts
└── test/
    └── config.test.ts
```

Nội dung `.env.example` **chỉ chứa placeholder**:

```dotenv
APP_ENV=local
PAYMENT_API_URL=https://sandbox.example.invalid
PAYMENT_API_TOKEN=REPLACE_WITH_YOUR_OWN_LOCAL_SANDBOX_VALUE
DB_PASSWORD=REPLACE_WITH_LOCAL_TEST_PASSWORD
```

Nội dung `.gitignore` tham khảo:

```gitignore
# Secrets local - do not version these values
.env
.env.*
!.env.example
*.pem
*.key
secrets/
config/credentials.local.json
```

Đây là quy tắc **phòng tránh commit mới**, **không xóa file đã được Git track**. Đừng chặn chung mọi file `*.key`/`*.pem` một cách mù quáng nếu repository quản lý **public key/certificate** có chủ đích; review theo quy ước dự án.

### 3.4. File mẫu và config runtime

Ứng dụng nên:

- Đọc secret từ **environment variable/approved secret provider** khi khởi động hoặc khi cần.
- Kiểm tra **sự hiện diện, định dạng** và báo lỗi **không chứa giá trị**.
- Tách config public/secret ở các lớp dữ liệu khác nhau.
- Không đặt token trong error message, stack trace, analytics event.
- Không copy secret vào source maps/client-side bundle hoặc HTML SSR.
- Tránh để secret ở command-line args vì process listings/telemetry có thể ghi nhận.
- Khi xoay vòng, có cơ chế reload/restart và kiểm tra consumer đã nhận credential mới.

**Cảnh báo:** Biến môi trường không phải phép màu. Trên một máy hoặc container bị xâm nhập, process có quyền tương ứng có thể đọc được nó. Với sản phẩm cần bảo vệ nghiêm ngặt, dùng secret manager, runtime isolation và short-lived identity.

## 4. Quản lý secured variables trong Bitbucket Pipelines

### 4.1. Các loại biến được hỗ trợ

Theo tài liệu **Variables and secrets** của Bitbucket Cloud:

- **Workspace variables:** cấu hình trong **Workspace settings → Pipelines → Workspace variables**; áp dụng cho các repo trong workspace theo phạm vi.
- **Repository variables:** cấu hình trong **Repository settings → Pipelines → Repository variables**; phù hợp credentials riêng repo.
- **Deployment variables:** cấu hình trong **Repository settings → Pipelines → Deployments** theo environment; chỉ dùng trong bước được gắn `deployment`.
- **Runtime/custom pipeline variables:** người dùng có thể nhập khi chạy custom pipeline; **không coi đó là secret store**.
- **Built-in variables:** ví dụ `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER`, `BITBUCKET_REPO_SLUG`; không phải secret do người dùng tự định nghĩa.

Khi biến trùng tên, tài liệu chính thức mô tả **thứ tự ưu tiên tổng quát**:

```text
Pipeline/run-specific
    > Deployment
    > Repository
    > Workspace
```

Các kiểu **output/shared variables** giữa steps có quy tắc ghi đè riêng. Không cố tạo biến cùng tên ở nhiều scope rồi giả định luôn nhận production secret mong muốn; kiểm tra ngữ cảnh từng step và tránh naming collision. Một số bài KB cũ có mô tả khác về precedence; ưu tiên **tài liệu sản phẩm hiện hành** và kiểm nghiệm bằng **giá trị giả** khi có nghi ngờ.

### 4.2. Bật thuộc tính Secured

Ví dụ quản trị một token sandbox ở repository:

1. Mở repository Bitbucket Cloud đúng workspace.
2. Vào **Repository settings → Pipelines → Repository variables**.
3. Chọn **Add variable**.
4. Đặt tên, ví dụ `PAYMENT_SANDBOX_TOKEN`.
5. Nhập **giá trị do secret owner cung cấp qua kênh an toàn**.
6. Bật **Secured** (biểu tượng khóa/checkbox trong giao diện).
7. Lưu; tránh ghi lại giá trị vào screenshot, chat hoặc PR.
8. Kiểm tra CI chỉ tham chiếu bằng `$PAYMENT_SANDBOX_TOKEN`, không copy literal token vào YAML.
9. Ghi inventory **tên biến, scope, owner, ngày rotate**, không ghi value.

Với production, ưu tiên deployment variable riêng ở **production environment**; các hạn chế ai/nhánh nào được deploy là tính năng tùy gói. Atlassian hiện ghi **deployment permissions/restrictions nâng cao là Premium**; phải kiểm tra quyền thật trên workspace, không chỉ dựa vào nhãn `deployment: production`.

### 4.3. Biến secured che được gì và không che được gì?

| Trạng thái | Có thể kỳ vọng | Không được suy |
| --- | --- | --- |
| Biến đánh dấu **Secured** | Bitbucket ẩn/mask giá trị phù hợp trong logs và không hiển thị lại plain value trong settings. | “Không ai có cách nào sử dụng/exfiltrate secret”. |
| CI script nhận biến | Script runtime truy cập được giá trị để gọi dịch vụ đã cấp phép. | “Chỉ maintainer nhìn thấy secret thì script không thể truyền ra ngoài”. |
| Logs hiển thị `$VAR` thay giá trị | Giảm rủi ro lộ trực tiếp đối với các dạng có thể mask. | “Mọi biến thể base64/substring/error dump luôn được che”. |
| Secret được cập nhật | Lần chạy sau có thể dùng giá trị mới theo scope. | “Token cũ đã tự mất hiệu lực ở nhà cung cấp”. |
| Biến repository protected trong UI | Không tiện xem plaintext. | “Người có Write quyền và khả năng sửa pipeline không thể lạm dụng secret”. |

Atlassian cảnh báo **người có quyền ghi repository có thể sử dụng các secured variables qua script**; vì vậy **code review, branch restrictions và giới hạn quyền chạy pipeline** là lớp bảo vệ bắt buộc. Tuyệt đối không cố kiểm tra masking bằng cách `echo` secret thật.

### 4.4. Quy tắc đặt tên và phạm vi

Theo tài liệu, tên biến user-defined:

- Dùng **chữ cái/số/dấu gạch dưới**, **không bắt đầu bằng số**.
- **Phân biệt hoa-thường**.
- Tránh ghi đè biến hệ thống, đặc biệt không đặt tên `PATH`.
- Có giới hạn kích thước giá trị/khối biến theo tài liệu; nếu secret quá lớn, nên dùng secret manager hoặc file cấp ở runtime có quyền và vòng đời thích hợp.
- Tên rõ nghĩa hơn `TOKEN1`/`PASSWORD`, ví dụ `STAGING_PAYMENT_API_TOKEN`.

Không đặt **tên biến** chứa một phần secret; tên thường xuất hiện trong cấu hình và logs.

## 5. Ví dụ cấu hình Bitbucket Pipelines không nhúng secret vào Git

### 5.1. Phân tách unit test và deployment

Mục tiêu: PR có thể chạy unit tests mà **không dùng production secret**; chỉ một deployment step ở môi trường phù hợp được cấp biến staging/production.

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Unit tests without production secrets
          script:
            - npm ci
            - npm test

  branches:
    main:
      - step:
          name: Build and validate
          script:
            - npm ci
            - npm run build

      - step:
          name: Approved staging deployment
          deployment: staging
          trigger: manual
          script:
            - 'test -n "$STAGING_PAYMENT_API_TOKEN"'
            - 'echo "Staging credential is configured; value not shown"'
            - ./scripts/deploy-staging.sh
```

**Điều kiện sử dụng:**

- Repository có `package.json`, scripts `test`, `build` và `scripts/deploy-staging.sh` **đã qua code review**.
- Biến `STAGING_PAYMENT_API_TOKEN` được quản trị riêng trong **staging deployment variables** và đánh dấu **Secured**.
- Nội dung `deploy-staging.sh` phải tránh ghi credential vào log, file/CLI arguments, artifacts hoặc network destinations ngoài phạm vi phê duyệt.
- Quyền chạy staging step và các restrictions được cấu hình trong Bitbucket theo gói/quy trình tổ chức.
- `trigger: manual` không tự thực hiện deployment: nó chỉ chờ người được phép bắt đầu step sau khi step build trước hoàn tất.
- **Không chạy file YAML ví dụ như một script production**; đây là cấu trúc minh họa, chưa có deploy implementation/verification.

Một sai lầm nghiêm trọng là viết:

```yaml
# PHẢN VÍ DỤ - TUYỆT ĐỐI KHÔNG DÙNG CREDENTIAL THẬT
script:
  - 'export PAYMENT_API_TOKEN="THIS_IS_NOT_A_REAL_TOKEN"'
  - echo "Starting checkout integration"
```

Dòng `export` trong YAML sẽ đưa chuỗi literal vào repository và Git history. Với secret thật, nó có thể bị sao chép qua clone/fork/PR và logs. Khi ví dụ phải chứa giá trị giả, dùng placeholder rõ là **vô hiệu** và không giống cấu trúc token thật.

### 5.2. Đừng dùng custom runtime input làm kho bí mật

Trong Bitbucket Cloud, `pipelines.custom` có thể nhận tham số từ người bấm **Run pipeline**, như `TEST_SUITE=smoke` hoặc `RELEASE_ID=abc`. Đây là **đầu vào vận hành**, không phải hệ thống quản lý credential.

Ví dụ chỉ dùng giá trị không nhạy cảm:

```yaml
pipelines:
  custom:
    choose-test-suite:
      - variables:
          - name: TEST_SUITE
            default: smoke
            allowed-values:
              - smoke
              - regression
      - step:
          name: Show selected test suite
          script:
            - 'case "$TEST_SUITE" in smoke|regression) ;; *) exit 1 ;; esac'
            - 'echo "Approved test suite selected"'
```

**Không** nhập password, access token, signing key vào các biến do người dùng điền khi chạy. `allowed-values` giới hạn input được khai báo, nhưng **không phải hàng rào phân quyền** hoặc bảo vệ secrets.

### 5.3. Phạm vi biến theo environment

Giả sử một tổ chức dùng cùng tên `SERVICE_AUTH_TOKEN` cho môi trường khác nhau. Phải bảo đảm:

| Step | `deployment` | Token nào cần? | Không được có |
| --- | --- | --- | --- |
| Unit test PR | Không | Mock/test fixture vô giá trị | Production token. |
| Integration tests sandbox | `test`, nếu cấu hình | Token sandbox quyền hẹp | Staging/prod token. |
| Staging deployment | `staging` | Token staging | Production token. |
| Production deployment | `production` | Token production qua permission gate | Repo-wide credential cấp tràn lan cho mọi PR. |

Chỉ đặt `deployment: production` **không tự bảo đảm** mọi người không thể chạy step ấy. Phải xác minh **deployment permissions**, branch restrictions và người có quyền sửa YAML; một số kiểm soát môi trường yêu cầu Bitbucket Premium.

### 5.4. Các thực hành chống lộ qua script

**Tránh:**

```bash
# Các phản ví dụ - không chạy với secret thật
echo "$SERVICE_AUTH_TOKEN"
env
printenv
set -x
curl "https://example.invalid/api?token=$SERVICE_AUTH_TOKEN"
```

Vì:

- `echo`, `env`, `printenv` có thể xuất plaintext vào log.
- `set -x` in lệnh sau mở rộng biến.
- Secret trong URL/query string có thể lưu trong proxy, browser history, server logs.
- Đưa secret làm command-line argument có thể bị process inspection/logging ghi nhận.
- Pipe, SDK hoặc script bên thứ ba có thể ghi một phần credential vào stderr khi lỗi.

**Thay thế:**

- Tắt debug/xtrace đối với lệnh dùng secrets (và kiểm tra script con).
- Truyền bằng phương thức xác thực được vendor khuyến nghị, ưu tiên **short-lived identity**, header/SDK phù hợp, không URL.
- Kiểm tra **exit code** và thông báo lỗi đã redact, không log request body/headers.
- Chỉ cho phép host đích cần thiết và TLS/certificate validation.
- Hạn chế dependencies/pipes của bên thứ ba truy cập credentials nếu chưa được thẩm định.

`set +x` có thể tắt shell tracing hiện tại nhưng **không bảo đảm** ứng dụng con, proxy hoặc SDK sẽ không ghi secrets; cần giám sát toàn đường đi.

### 5.5. Artifacts, caches và output variables

| Cơ chế | Công dụng đúng | Sai lầm dễ lộ bí mật |
| --- | --- | --- |
| **Artifacts** | Chuyển build output/test report giữa steps | Đưa `.env`, credential JSON, log có token vào `artifacts`. |
| **Caches** | Tăng tốc cài dependencies | Cache cả credentials/registry auth hoặc file cấu hình nhạy cảm. |
| **Output variables** | Chia sẻ metadata **không nhạy cảm** như version, commit reference | Ghi token/password vào `BITBUCKET_PIPELINES_VARIABLES_PATH`. |
| **Docker image/layers** | Phát hành artifact và runtime | `COPY .env`, `ARG PASSWORD` hoặc tạo layer chứa key. |
| **Test reports** | Tổng hợp kết quả kiểm thử | Snapshot HTTP headers hoặc test fixtures có PII/token thật. |

Tài liệu **Variable sharing** quy định output variables có thể hiển thị trong logs và truyền cho bước sau; **không** dùng cơ chế này để chuyển secrets. Nếu cần cấp một secret cho step sau, dùng **secured variable hoặc secret manager ở chính step đó**, có quyền và TTL phù hợp.

### 5.6. Cẩn trọng với shared pipeline configs và external scripts

Nếu workspace dùng tính năng **shared Pipelines configurations**:

- Import YAML từ repo/exporter phải qua review, pin phiên bản/tag khi cần.
- Một thay đổi upstream có thể đưa thêm lệnh vào pipeline của nhiều repo.
- Import configuration **không tự clone scripts từ exporter**; việc tải scripts bổ sung phải theo nguồn được tin cậy.
- Không chạy chuỗi `curl ... | bash` từ URL không được thẩm định khi step có production secrets.
- Reviewer cần xem **YAML thực thi cuối cùng**, image, pipe, step và quyền dữ liệu.

Một cấu hình “dùng chung” không có nghĩa nó tự an toàn hơn: một repo exporter bị chiếm quyền có thể làm tăng blast radius của nhiều importer.

## 6. Dùng OIDC để giảm long-lived cloud credentials

### 6.1. OIDC giải quyết bài toán gì?

**OpenID Connect (OIDC)** cho phép một Bitbucket Pipelines step nhận **ID token** do Bitbucket phát hành và trao đổi với nhà cung cấp tài nguyên được cấu hình tin cậy (ví dụ cloud IAM) để lấy **credential ngắn hạn**. Khi dùng đúng cách, không phải lưu AWS/GCP/Azure key dài hạn trong workspace/repository variables.

```mermaid
sequenceDiagram
    participant B as Bitbucket Pipeline step
    participant I as Bitbucket OIDC issuer
    participant C as Cloud IAM / STS
    participant R as Resource API
    B->>I: Nhận ID token cho step được phép
    I-->>B: ID token có claims/audience/expiry
    B->>C: Trao đổi ID token theo trust policy
    C->>C: Kiểm tra issuer, audience, repo/branch/env
    C-->>B: Session credentials ngắn hạn
    B->>R: Gọi tài nguyên đúng quyền
    R-->>B: Kết quả
    Note over B,C: Không in ID token hoặc session secrets vào log
```

**Điểm mấu chốt:** OIDC không tự làm pipeline an toàn nếu cloud trust policy cho phép **mọi repo/branch** nhận quyền production. Bảo mật nằm ở **issuer + audience + claims + IAM role + workflow permissions**, không phải chỉ ở dòng `oidc: true`.

### 6.2. YAML bật OIDC cho một step

```yaml
image: alpine:3.20

pipelines:
  custom:
    oidc-token-presence-check:
      - step:
          name: Verify OIDC token availability without printing
          oidc: true
          script:
            - 'test -n "$BITBUCKET_STEP_OIDC_TOKEN"'
            - 'echo "OIDC token present for this step (value withheld)"'
```

**Bài lab này chỉ kiểm tra token hiện diện**, không giả lập kết nối cloud, không ghi credential vào Git và không in token. Việc triển khai thực phải cấu hình **Bitbucket identity provider URL, audience, repo/workspace/deployment claims** ở nhà cung cấp tài nguyên và chạy SDK/STS tương ứng.

### 6.3. Quy trình cấu hình trust an toàn

1. Trong **Repository settings → Pipelines → OpenID Connect**, đọc identity provider URL/audience theo tài liệu.
2. Xác định chính xác **workspace UUID**, **repository UUID** và nếu cần **deployment environment UUID**.
3. Tại cloud provider, tạo IAM role/service principal có quyền tối thiểu theo một service/environment.
4. Cấu hình trust policy chỉ tin đúng **issuer**, **audience** và claims được hỗ trợ/đã kiểm chứng.
5. Phân tách **staging** và **production** roles; hạn chế nhánh, environment hoặc đường thực thi được phép.
6. Chỉ đặt `oidc: true` trong step cần sử dụng OIDC và được review.
7. Dùng SDK/STS trao đổi token qua kênh TLS và nhận short-lived credentials, không echo ID token.
8. Kiểm tra **negative tests**: branch/repo không có quyền phải bị từ chối.
9. Xác minh audit logs IAM ghi nhận đúng workload identity, hạn dùng và tài nguyên đã truy cập.
10. Có quy trình thu hồi hoặc sửa trust policy khi nghi bị lộ token/role sai phạm vi.

Đừng chỉ khóa theo **workspace** nếu mọi repository trong workspace không được phép vào production. Trust policy cần thu hẹp theo loại claim nhà cung cấp thật sự xác thực, tránh so chuỗi không đáng tin.

### 6.4. OIDC không thay thế kiểm soát runtime

| Rủi ro | OIDC có giải quyết hoàn toàn? | Bổ sung cần thiết |
| --- | --- | --- |
| Long-lived cloud secret lưu trong Pipelines | Giảm đáng kể khi dùng federation đúng cách | Không để key cũ trong repo hoặc runner. |
| Mã CI độc hại gọi tài nguyên trong phiên hợp lệ | Không | Review scripts, trust restrictions, IAM least privilege. |
| ID token bị log trong bước chạy | Không | Không in env/JWT, audit và redaction. |
| Runner tự quản lý bị xâm nhập | Không | Cô lập runner, update host, giới hạn egress/permissions. |
| IAM trust policy cho phép mọi branch | Không | Restrict claims/audience và negative testing. |
| Pipeline PR từ fork không tin cậy | Không tự động | Hạn chế secrets/roles, kiểm tra điều kiện cho fork. |

OIDC là một **công cụ giảm secret tĩnh**, không phải quyền miễn trừ code review, merge checks hay incident response.

## 7. Kết nối secret manager ngoài Bitbucket

### 7.1. Khi nên dùng

Một tổ chức có thể dùng **HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager** hoặc dịch vụ được phê duyệt khác cho:

- Một secret được nhiều ứng dụng/runner cần nhưng cần audit tập trung.
- Credential có **TTL hoặc cơ chế rotate động**.
- Production secrets không muốn lưu trực tiếp trong Bitbucket variables.
- Tách owner, approval và policy khỏi người có quyền sửa repository.
- Thu hồi quyền nhanh khi một pipeline/runner bị xâm nhập.

Atlassian có tài liệu về **third-party secret providers** cho Pipelines. Tính năng và cách tích hợp có thể yêu cầu cấu hình/middleware/SDK riêng; không suy một lệnh chung áp dụng được cho mọi vault.

### 7.2. Kiến trúc đề xuất

```text
Bitbucket runner
   |
   | OIDC/federated identity, mTLS hoặc định danh ngắn hạn
   v
Approved secret manager
   |
   | Policy: repo/step/environment/role + TTL
   v
Secret chỉ cấp vào bước thực sự cần
   |
   v
External API hoặc deployment orchestrator
```

Tránh lấy token bằng một **vault root token** lưu trong workspace variable; như vậy chỉ chuyển long-lived master secret sang một vị trí khác, không giải quyết vấn đề.

### 7.3. Pseudocode truy xuất bằng workload identity

```text
identity = get_verified_step_identity()
assert expected_repository_and_environment(identity)

lease = secret_manager.exchange_identity(
    identity=identity,
    role="checkout-staging-deploy"
)

assert lease.scope == "checkout/staging"
assert lease.ttl_is_short

try:
    deploy_using_secret_in_memory(lease.credential)
    verify_deployment_health()
finally:
    release_or_expire_lease_as_supported()
    clear_sensitive_temporary_files()
```

Đây là **mã giả**, không phải API Bitbucket hay Vault thực. Cách xóa secret khỏi RAM tùy ngôn ngữ/runtime; đừng tuyên bố một lệnh shell `unset` có thể xóa mọi bản sao trong memory, logs và child processes.

### 7.4. Không tự “bảo vệ” bằng mã hóa rồi commit ciphertext

Một số tổ chức dùng **encrypted files** trong Git với công cụ được thẩm định, nhưng phải quản trị key riêng và giới hạn quyền. Không coi “mã hóa file bằng password đặt ngay trong cùng YAML” là giải pháp. Nếu người có quyền đọc cả ciphertext và key, việc mã hóa gần như không có ý nghĩa đối với mối đe dọa đó.

Đối với bài học nhập môn, phương án mặc định là **không lưu giá trị secret trong repository**; chỉ dùng encrypted configuration trong Git khi có thiết kế key management, rotation và review rõ ràng.

## 8. Phòng ngừa lộ secrets khi dùng Git local

### 8.1. `.gitignore` giúp gì?

`.gitignore` ngăn **các file chưa được track** khớp pattern bị Git đề xuất thêm vào index. Nó **không**:

- Xóa một file đã được commit trước đó.
- Xóa blob trong Git history.
- Thu hồi một token đã bị sao chép.
- Ngăn người dùng cố ý chạy `git add -f` hoặc tạo patch chứa giá trị.
- Ngăn thông tin bị ghi vào PR comment, build log hoặc Docker layer.

**Phân biệt phòng ngừa và xử lý sự cố**: thêm `.env` vào `.gitignore` là cần thiết nhưng không thể là hành động cuối nếu `.env` đã từng được push.

### 8.2. Kiểm tra trước khi commit, không in bí mật

Các lệnh Git **chỉ đọc và không hiển thị nội dung secret**:

```bash
git status --short
git diff --stat
git diff --cached --name-only
git ls-files .env '.env.*' '*.pem' '*.key'
git check-ignore -v .env
```

Giải thích:

- `git status --short` liệt kê đường dẫn được thay đổi, không phải mọi giá trị.
- `git diff --cached --name-only` cho biết file staged; kiểm tra danh sách có `.env` hoặc `credentials.json` không.
- `git ls-files ...` xem các đường dẫn **đang được Git track** khớp patterns.
- `git check-ignore -v .env` giúp biết rule nào đang ignore file (nếu file tồn tại/được bỏ qua); file đã track có thể cần kiểm tra bằng cách khác.

**Không** dán đầu ra `git diff` của file chứa secret vào chat/ticket. Khi cần tìm dấu vết, dùng scanner/report có khả năng **redact** hoặc chỉ xuất filename, line number, finding ID.

### 8.3. Nếu vô tình stage một file nhưng chưa commit/push

Trong một repo sandbox, trường hợp file `.env` bị stage nhưng chưa commit:

```bash
# Chỉ bỏ file khỏi staging; KHÔNG xóa file working tree.
git restore --staged .env

# Xác nhận .env không còn staged và đang bị ignore.
git status --short
git check-ignore -v .env
```

Sau đó thêm rule `.gitignore` nếu cần và review các file khác. **Nếu secret đã vào commit hoặc từng được chia sẻ qua log/PR/chat, mức độ xử lý khác**: xem quy trình incident phần sau, không chỉ bỏ khỏi staging.

### 8.4. Secret bị commit local nhưng chưa push

Đừng vội push, và **không đưa token vào tin nhắn hỗ trợ**. Quy trình:

1. Dừng push và đánh dấu máy/repository đang chứa dữ liệu nhạy cảm.
2. Kiểm tra credential đã từng đi tới remote, CI, PR, công cụ đồng bộ/backup hay chưa.
3. Báo security/owner nếu credential có giá trị thật hoặc có nguy cơ đọc bởi ứng dụng khác.
4. Thu hồi/rotate nếu không thể bảo đảm chưa ai/thiết bị nào tiếp cận.
5. Dọn lịch sử local bằng **workflow Git được tổ chức duyệt**, kiểm tra lại trước khi push.
6. Giữ bằng chứng incident tối thiểu theo policy, không lưu secret thật.

**Không tự chạy `git reset --hard` hoặc xóa `.git`** khi còn dữ liệu làm việc không sao lưu. Sự cố chỉ nằm local có phương án xử lý ít tác động hơn rewrite lịch sử remote, nhưng an toàn credential vẫn là ưu tiên.

## 9. Phòng ngừa trong pull request, Pipelines, webhook và runner

### 9.1. Code review phải kiểm tra nguồn lộ credential

Reviewer nên xem những loại thay đổi sau bằng sự chú ý cao:

- Thêm/sửa `bitbucket-pipelines.yml`, scripts CI, Dockerfile, `pipe` hoặc third-party action.
- Thêm `.env`, JSON credential, PEM/private key, kubeconfig, Terraform variables.
- Thay đổi `logger`, debug tracing, HTTP client interceptors.
- Test fixtures có payload thật, database dump hoặc cURL request chứa token.
- Code xuất config lên browser/client bundle hoặc source map.
- Thêm endpoint nhận credentials hoặc gửi logs sang bên thứ ba.
- Sửa chính sách SSH/Git auth, webhook receiver validation và deployment scripts.

Một PR từ fork/branch chưa tin cậy là **đầu vào được review**, không phải lệnh được phép chạy với secrets production. Gating cần được tổ chức theo quyền, không chỉ dựa vào từ khóa “reviewed”.

### 9.2. Branch restrictions và merge checks

Tối thiểu:

1. Protect `main`/`release`, hạn chế direct push và force-push theo policy.
2. Yêu cầu PR/reviewer phù hợp với repo hoặc đường dẫn CI/infra nhạy cảm.
3. Dùng merge checks để yêu cầu các bài kiểm tra có ý nghĩa và approvals thực.
4. Không cho phép bỏ qua scanner/check chỉ bằng sửa một dòng YAML ở cùng PR mà không có reviewer độc lập.
5. Kiểm tra **source SHA hiện tại**: một scan xanh ở SHA cũ không chứng minh commit mới không có secret.
6. Dùng pipeline thực thi scanner từ nguồn/phiên bản đáng tin, có thể có kiểm soát ở môi trường ngoài repo nếu attacker có thể thay chính YAML.

Merge checks là một lớp quản trị **trước khi merge**, còn secret scanner/scan policies phải bảo vệ **trước push** và **trong/ngoài CI** nếu có thể.

### 9.3. Secret scanning: đừng nhầm Bitbucket Cloud và Data Center

Có thể dùng những công cụ quét secret được tổ chức chấp thuận như **Gitleaks**, **TruffleHog** hoặc công cụ SAST/secret detection tích hợp. Tùy công cụ, nó có thể hỗ trợ:

- Quét working tree, staged changes hoặc commit history.
- Quét khi mở PR/đẩy commit bằng CI.
- Chặn merge theo kết quả scan nếu team có chính sách.
- Gửi cảnh báo qua hệ thống bảo mật và audit.

**Không khẳng định Bitbucket Cloud luôn có built-in secret scanning mặc định** nếu tổ chức chưa xác minh tính năng/gói/tích hợp. Tài liệu Atlassian về **Secret scanning tích hợp Bitbucket Data Center** không tự áp dụng cho **Bitbucket Cloud**. Trên Cloud, hãy kiểm tra chính xác scanner/tích hợp đã được cấp và chính sách áp dụng với repo.

### 9.4. Quét bằng dữ liệu mô phỏng trước khi đưa vào CI

Một lộ trình triển khai scanner an toàn:

1. Chọn tool và **pin phiên bản** do security team phê duyệt.
2. Kiểm tra syntax/options trên tài liệu của đúng phiên bản.
3. Tạo **synthetic canary string** không có quyền, dạng test fixture được cho phép.
4. Quét staged changes hoặc Git history theo phạm vi xác định.
5. Cấu hình báo cáo **redact giá trị**, chỉ ghi loại finding, file, dòng và commit.
6. Thiết lập triage false positives và exception có hạn, có owner phê duyệt.
7. Thử tình huống negative/positive; xác nhận pipeline fail khi có secret pattern được cấu hình.
8. Tích hợp vào PR/merge checks và giám sát lỗi scanner.

**Không tải mọi Git history private lên dịch vụ quét public** nếu chưa được phê duyệt xử lý dữ liệu. Scanner cũng có thể đọc secret thật trong lịch sử, nên log/caches/telemetry của scanner phải được bảo vệ.

### 9.5. Runner, forks và third-party code

Với **self-hosted runner**:

- Xem runner host là **ranh giới tin cậy**. Shell runner chạy code gần trực tiếp trên host, Linux Docker runner vẫn chia sẻ daemon/network tùy cấu hình.
- Không cấp quyền đọc production secret cho repository/branch chưa tin cậy.
- Giới hạn egress/tải container image và packages từ nguồn được tin cậy.
- Cập nhật runner agent/host và loại bỏ filesystem leftovers theo runbook.
- Với PR từ fork, kiểm tra sản phẩm thực tế có cấp secrets hay không, **không giả định luôn cấp hoặc luôn chặn**; dùng policy bảo vệ trước khi test.
- Secret đã đi vào **process/container** có thể bị child process hoặc dependency độc hại đọc; phải quản lý trust của mọi lệnh sẽ chạy.

Với third-party **Pipes**, SDK, plugin, action hoặc AI agent có thể xử lý mã và biến môi trường, phải thẩm định publisher, phiên bản, quyền network và chính sách dữ liệu trước khi cho phép sử dụng secret.

### 9.6. Webhook signing secret và bot credentials

Webhook có thể nhận sự kiện `repo:push`, `pullrequest:created` hoặc `pullrequest:fulfilled`. Nếu receiver dùng HMAC để xác thực, **webhook signing secret** cũng phải lưu trong secret store của **receiver**, không hardcode trong repository.

Khi nghi lộ webhook secret:

1. Xác định webhook URL/receiver/event types/scope bị ảnh hưởng.
2. Thay hoặc thu hồi secret trên cả hai bên theo cơ chế được hỗ trợ.
3. Kiểm tra receiver xác thực chữ ký, timestamp/replay/idempotency đúng.
4. Kiểm tra lịch sử event bất thường, release jobs, bot actions.
5. Đảm bảo đường callback không còn chấp nhận credential cũ sau cutover.

**Thay webhook secret không thay thế kiểm tra các request đã xử lý**. Một request giả mạo có thể đã tạo issue, chạy build hoặc tác động môi trường trước khi secret bị thu hồi.

## 10. Nhận biết và báo cáo một vụ lộ bí mật

### 10.1. Các nguồn phát hiện

| Nguồn | Ví dụ cảnh báo | Bằng chứng tối thiểu |
| --- | --- | --- |
| Developer | Thấy file `.env` được stage/push, comment vô tình chứa token | Tên repo, branch/PR, commit SHA, đường dẫn và thời điểm. |
| Pre-commit scanner | Nhận diện chuỗi có dạng credential | Tool/rule ID, path, line, mã finding, **không phải secret value**. |
| CI/PR scanner | Báo secret pattern trên commit mới | PR ID, run ID, SHA bị ảnh hưởng, phạm vi quét. |
| Provider alert | Cloud/API vendor báo key lộ hoặc truy cập bất thường | Credential ID/scopes/last-used và provider event ID. |
| Log monitoring | Phát hiện authorization header/credential trong build log | Run/step/time và link có quyền, cần hạn chế log exposure. |
| Báo cáo bên ngoài | Security researcher/customer phát hiện chuỗi trên public repo | Kênh báo cáo, URL, timestamp và mức độ phát tán. |
| Incident investigation | Phát hiện credential được copy trong artifact/backup | Artifact ID, quyền đọc, retention và consumers. |

Phát hiện bởi scanner **không tự chứng minh lạm dụng**, nhưng đủ để **đánh giá và ứng phó**. Nếu không chắc đó là secret thật, vẫn không paste nó lên công cụ bên ngoài chỉ để “kiểm tra”.

### 10.2. Cần làm gì trong vài phút đầu?

Khi có dấu hiệu lộ credential **đang hoạt động**:

1. **Không trích lại giá trị bí mật** trong chat/ticket. Ghi **loại**, **ID** (nếu không nhạy cảm), repo, commit/PR, file/line, thời gian, môi trường.
2. **Báo người phụ trách và Security/Incident Response** qua kênh được tổ chức phê duyệt.
3. **Ưu tiên containment và vô hiệu hóa credential bị lộ**, với quyết định theo mức tác động; production/admin key cần phản ứng khẩn cấp.
4. Xem credential còn được những hệ thống nào dùng để có **kế hoạch cutover** nhưng không trì hoãn thu hồi vô hạn vì sợ job lỗi.
5. Giới hạn phân phối thêm: bảo vệ logs/artifacts/ticket và chặn pipeline gây rò rỉ theo quy trình.
6. Tạo timeline ban đầu, giữ evidence cần thiết trong nơi **hạn chế truy cập** theo chính sách.
7. Phân công người kiểm tra audit logs để xác định credential đã bị sử dụng hay chưa.

**Không khuyến nghị đầu tiên là xóa commit hoặc force-push.** Những việc đó không làm token cũ mất hiệu lực và có thể khiến team mất dấu vết để điều tra.

### 10.3. Phân cấp incident thực tế

| Dấu hiệu | Mức ưu tiên tham khảo | Phản ứng |
| --- | --- | --- |
| Production/admin credential được push lên public repository | **Critical/khẩn cấp** | Revoke nhanh qua owner/provider, cô lập quyền, điều tra lạm dụng và tác động dữ liệu. |
| Credential ghi vào CI log mà nhiều người truy cập được | **High** hoặc cao hơn theo scope | Restrict log access, revoke/rotate, truy vết người/ứng dụng đã đọc. |
| Sandbox token scope read-only ở private repo nhiều thành viên | **Medium/High tùy tác động** | Revoke/rotate, rà quyền repo và PR/CI. |
| Placeholder “NOT_A_REAL_TOKEN” do scanner đánh dấu | **False positive nếu chứng minh được** | Đóng với evidence; không bỏ qua mọi finding tương tự. |
| File `.env.example` chỉ chứa tên biến/placeholders vô giá trị | Thường không phải incident | Review để bảo đảm không có giá trị thật, cải thiện scanner exceptions nếu cần. |

Mức độ là **quy tắc ưu tiên nội bộ**, không phải SLA được Atlassian công bố. Một sandbox token có quyền đọc production mirror hoặc pivot sang cloud vẫn có thể là Critical.

### 10.4. Incident record không làm lộ lại secret

Mẫu:

```yaml
incident_id: "SEC-2026-042"
state: "TRIAGE"
reported_at_utc: "<ISO8601>"
reported_by: "<ROLE_OR_SAFE_USER_ID>"
secret_type: "Repository access token"
credential_identifier: "<NON_SECRET_ID_IF_AVAILABLE>"
owner: "Checkout Platform"
exposure:
  workspace: "acme-lab"
  repository: "checkout-api"
  commit: "<FULL_GIT_SHA>"
  pull_request: "<PR_ID_OR_NONE>"
  file_path: "config/credentials.local.json"
  first_possible_exposure_utc: "<ISO8601_OR_UNKNOWN>"
possible_copies:
  - "Git history"
  - "PR diff"
  - "Build logs"
containment: "<PENDING_OR_ACTION_WITH_TIMESTAMP>"
revocation: "<PENDING_OR_CONFIRMED_WITH_EVIDENCE>"
impact_assessment: "<PENDING_OR_FINDINGS>"
evidence_location: "<RESTRICTED_INCIDENT_VAULT_LINK>"
secret_value: "<DO_NOT_RECORD>"
```

**Bỏ field `secret_value` trong hồ sơ thật**. Đoạn minh họa chỉ nhắc điều không được ghi. Những trường chưa xác minh phải giữ `UNKNOWN` hoặc `PENDING` thay vì tự điền `DONE`.

## 11. Runbook ứng phó: ưu tiên vô hiệu hóa quyền, không chỉ ẩn mã

### 11.1. Sơ đồ ứng phó theo thứ tự

```mermaid
flowchart TD
    A["Phát hiện credential nghi bị lộ"] --> B["Báo owner/Security<br/>giới hạn phân phối"]
    B --> C{"Có khả năng secret thật<br/>và còn hiệu lực?"}
    C -- "Chưa chắc" --> D["Triage an toàn, không paste<br/>giá trị; nếu nghi ngờ cao vẫn contain"]
    C -- "Có" --> E["Ưu tiên revoke/disable<br/>hoặc rotate để vô hiệu hóa key cũ"]
    D --> E
    E --> F["Cấp credential mới scope hẹp<br/>cập nhật consumers hợp lệ"]
    F --> G["Kiểm tra key cũ bị từ chối<br/>và hệ thống hoạt động với key mới"]
    G --> H["Điều tra dấu vết sử dụng:<br/>Git, logs, artifacts, API audit"]
    H --> I["Dọn bản sao/historical refs<br/>bằng kế hoạch được phê duyệt"]
    I --> J["Kiểm tra lại + postmortem<br/>scanner/review/rotation"]
```

Đường xử lý thực tế có thể **chạy song song containment và forensic**. Khi việc vô hiệu hóa ngay gây gián đoạn lớn, incident commander phải chọn phương án ưu tiên an toàn như khóa quyền/mạng hoặc rotate có kiểm soát theo nhà cung cấp; không giữ một credential bị lộ hoạt động không thời hạn.

### 11.2. Bước 1 — Triage và xác định phạm vi

Không thu thập secret plaintext vào kho báo cáo. Chỉ xác định:

- **Loại credential:** API token, repository access token, cloud key, DB password, SSH private key, webhook signing secret...
- **Issuer/provider:** Bitbucket, cloud IAM, payment sandbox, database, SSH service, secret manager...
- **Môi trường:** test/staging/prod; region/cluster nếu có.
- **Scopes và permissions:** read/write/admin, tài nguyên và ngày hết hạn.
- **Owner:** đội/app hoặc danh tính cá nhân phụ trách.
- **Lần đầu có thể lộ:** commit đầu tiên, PR, log/artifact, public exposure.
- **Khả năng còn hoạt động:** đã bị revoke/expired chưa, có thể revoke ngay không?
- **Đường lạm dụng:** repo clone, read/writes, payment API, cloud resources, deployment, signing...

Đối với private keys, việc “đã thấy public key có thể dùng được” không có nghĩa private key chưa bị đọc. Nếu **private key** đã xuất hiện trong Git public, hãy xem như bị lộ và **thay cặp khóa** theo quy trình.

### 11.3. Bước 2 — Containment để chặn thiệt hại tiếp diễn

Ví dụ những hành động do owner thực hiện theo quyền:

- **Revoke/disable** credential tại **nhà cung cấp gốc**.
- Tạm giảm scopes hoặc khóa service identity nếu revoke/rotate chưa thể hoàn tất, có kế hoạch phục hồi.
- Tạm dừng job/script tiếp tục in token hoặc gửi nó tới dịch vụ bên thứ ba.
- Giới hạn quyền đọc logs/artifacts có chứa bí mật; ghi incident evidence trong kho bảo mật.
- Tạm khóa thao tác production của runner/identity bị nghi compromised.
- Với cloud credentials, kiểm tra active sessions/temporary tokens và IAM policies theo provider; revoke key tĩnh chưa chắc vô hiệu hóa mọi session đã phát hành.

**Không tự khóa tài khoản hoặc xóa runner của nhiều đội** nếu chưa có quyết định/đánh giá phạm vi. Containment cần có người chịu trách nhiệm và thời điểm ghi nhận.

### 11.4. Bước 3 — Revoke và rotate: hai khái niệm khác nhau

| Hành động | Mục tiêu | Kiểm tra sau thao tác |
| --- | --- | --- |
| **Revoke/disable** | Làm credential **cũ** không còn cấp quyền | Provider báo revoked, negative auth test bị từ chối, audit không có use hợp lệ mới từ key cũ. |
| **Rotate** | Tạo/thiết lập credential **mới**, cập nhật consumers, loại bỏ giá trị cũ | Consumers chạy bằng key mới; key cũ hết hiệu lực theo chính sách. |
| **Narrow scope** | Thu hẹp permission của service identity/token | Token không thể làm hành động ngoài scope; vẫn phải revoke nếu credential đã bị lộ. |
| **Expire TTL** | Giới hạn thời gian còn hiệu lực | Kiểm tra TTL và session phát hành, không dựa vào lịch hết hạn nếu khẩn cấp. |
| **Remove from Git** | Giảm tiếp xúc trong source/history khi phối hợp | Chỉ làm giảm bản sao reachable; **không thay thế revoke**. |

Trong một incident, thường phải **vô hiệu hóa credential cũ** và **cấp/cutover credential mới**. Một số provider có thao tác **Rotate** tự động tạo giá trị mới nhưng **vẫn cho token cũ tồn tại trong khoảng chuyển tiếp**. Phải hiểu chính xác semantics của provider và không coi “đã bấm Rotate” là “key cũ bị vô hiệu hóa ngay”.

### 11.5. Bước 4 — Khôi phục consumers hợp lệ

Sau khi thu hồi credential cũ:

1. Tạo identity/token **mới với scopes tối thiểu**; không nhân đôi token admin.
2. Lưu vào **secret manager/secured variable** phù hợp, không commit vào Git.
3. Cập nhật CI/deployment/service config theo quy trình; dùng **cùng tên biến nhưng giá trị mới** nếu phù hợp.
4. Restart/reload các consumers cần thiết để nhận credential mới.
5. Kiểm tra các chức năng đúng: Git fetch/push, deploy staging, API call, database connection, webhook verification...
6. Giữ audit trail về các thao tác đổi credential/consumer mà không ghi plaintext.
7. Có kế hoạch khi một consumer cũ vẫn dùng key đã bị revoke, thay vì bật lại key lộ.

Không cập nhật lại CI với một credential **copy từ commit cũ**. Nếu hệ thống chưa hỗ trợ rotation tự động, tạm xử lý thủ công có phê duyệt và lập việc cải thiện sau incident.

### 11.6. Bước 5 — Kiểm tra tác động và lạm dụng

Các câu hỏi dành cho Security/owner:

- Có API requests bất thường từ thời điểm có thể lộ không?
- Token đã dùng từ IP/region/user agent không phù hợp bình thường?
- Có Git clone/fetch/push, branch/repo config change hoặc token creation bất thường không?
- Có Pipeline/deployment/webhook trigger lạ, runner activity hoặc artifact download đáng ngờ không?
- Có cloud resources, object storage, IAM policies hoặc dữ liệu bị đọc/sửa không?
- Có sessions khác được phát hành từ credential trước khi revoke không?
- Có thông tin khách hàng bị truy xuất, yêu cầu thông báo/tuân thủ pháp lý theo chính sách không?

**Không tự chạy “thử đăng nhập” bằng secret đã lộ trên hệ thống production** nếu không có owner và kế hoạch an toàn. Negative test có thể dựa trên provider audit/status, tài khoản lab hoặc call tối thiểu có phê duyệt.

### 11.7. Bước 6 — Loại bỏ dấu vết và hậu kiểm

Chỉ sau containment/rotation và đánh giá tác động, tổ chức mới quyết định:

- Xóa chuỗi khỏi working tree/commit mới.
- Thay credentials trong PR description/comment/ticket, CI logs/artifacts và những bản sao được kiểm soát.
- Có cần **Git history rewrite** và phối hợp forks/clones/refs không.
- Điều chỉnh scanner, code review, secrets scope và deploy policy để không tái diễn.

Trong nhiều tình huống, **thu hồi và giám sát** là điều cốt lõi; history cleanup là công việc giảm exposure, không phải bằng chứng credential đã an toàn.

## 12. Thu hồi access token Bitbucket Cloud đúng phạm vi

### 12.1. Repository access token

Atlassian mô tả **repository access token** như credential cho một repository, có scopes, expiry và chủ đích dùng cho automation; token không được xem lại plaintext sau khi tạo.

Nếu token đã bị lộ, **repository admin** có thể vào:

1. Mở đúng repository tại `bitbucket.org`.
2. Chọn **Repository settings**.
3. Trong **Security**, chọn **Access tokens**.
4. Tìm **token ID/name**, đối chiếu owner, scopes và consumers.
5. Chọn **Revoke** và xác nhận theo quy trình sự cố.
6. Cập nhật consumers bằng token mới/phương án identity được phê duyệt.
7. Kiểm tra API/Git operations hợp lệ vẫn chạy, token cũ không còn quyền.

Đường dẫn và nút có thể thay đổi theo UI. **Không** chia sẻ giá trị token để nhờ người khác xác định; dùng **tên/ID**, access audit và secret owner.

### 12.2. Rotation token không nhất thiết vô hiệu hóa lập tức

Bitbucket Cloud hỗ trợ **Rotate** đối với repository access token. Theo tài liệu Atlassian:

- Token đã hết hạn: bản cũ không có hiệu lực.
- Token có thời hạn còn lại **không quá 30 phút**: sau khi rotate, nó có thể tiếp tục có hiệu lực tới khi hết hạn cũ.
- Token còn hạn **trên 30 phút**: token cũ được rút ngắn thời hạn còn lại về **30 phút**, tạo khoảng chuyển tiếp.

**Rất quan trọng khi credential đã bị lộ:** Nếu yêu cầu containment ngay, **đừng chỉ bấm Rotate rồi tuyên bố key cũ đã bị vô hiệu hóa**. Cần phối hợp owner kiểm tra khả năng **revoke ngay** hoặc giảm quyền/cô lập theo quy trình, chấp nhận/giảm gián đoạn thích hợp.

Quy trình rotate cho thay đổi định kỳ khác với **incident revocation**. Trong incident, tiêu chí là **key cũ không còn cấp quyền** trong thời hạn ứng phó yêu cầu.

### 12.3. Project và workspace access tokens

Bitbucket cũng có **project/workspace access tokens** tùy gói; theo Atlassian những cấp này liên quan đến tính năng Premium. Nếu lộ:

- **Project admin** thu hồi token ở **Project settings → Security → Access tokens**.
- **Workspace admin** thu hồi token ở **Workspace settings → Security → Access tokens**.
- Xem phạm vi project/workspace trước khi revoke để xác định **toàn bộ repos và automation consumers** bị ảnh hưởng.
- Một token scope rộng có thể làm tăng độ nghiêm trọng và số hệ thống cần kiểm tra.
- Sau revocation, xác minh các jobs hợp lệ dùng credential mới hoặc workload identity.

Không nhầm repository/project/workspace access token với **Atlassian account API token**, **OAuth token**, **app password** hoặc một vendor-specific credential; mỗi loại có **trang và quy trình revoke riêng**.

### 12.4. Đối với token cloud/vendor bên ngoài

Nếu lộ:

- **AWS IAM access key:** disable/delete key qua IAM theo quy trình, kiểm tra CloudTrail, workloads và sessions.
- **Azure service principal credential:** xoay vòng/revoke credential tại Microsoft Entra và kiểm tra sign-ins/audit.
- **GCP service account key:** disable/delete key tại IAM, kiểm tra Cloud Audit Logs và workloads.
- **Database password:** thay trong DB/auth provider, cập nhật services và monitor connections.
- **SSH private key:** thay cặp key, gỡ public key cũ khỏi authorized endpoints/deploy keys theo quyền.
- **Webhook secret:** thay ở sender/receiver, kiểm tra signature/replay và event history.

Các ví dụ là **loại hành động**, không phải chỉ dẫn vận hành đã kiểm thử cho mọi cloud. Owner/provider chịu trách nhiệm quy trình chính xác; Bitbucket không thể revoke một token AWS bằng cách xóa biến CI chứa token đó.

## 13. Dọn secret khỏi Git: mục tiêu, giới hạn và rủi ro

### 13.1. Bước đầu không phải rewrite history

Một credential đã push có thể còn trong:

```text
Branch HEAD
Historical commits
Tags and release branches
Open/closed PR references and patches
Forks and downstream clones
CI logs, artifacts, caches, Docker layers
Developer laptops and backups
Search/index/third-party integrations
```

Vì vậy:

1. Thu hồi/rotate credential **trước** theo ưu tiên an toàn.
2. Mở incident/audit record, phân quyền xử lý.
3. Sửa mã ở HEAD để **không tiếp tục sử dụng** literal secret.
4. Thêm ignore/scanner policy, tránh commit tiếp.
5. Đánh giá Git history và những nơi sao chép còn có thể truy cập.
6. Chỉ thực hiện rewrite remote khi có **kế hoạch tổ chức, owner và sự phối hợp**.

Một commit thêm `.gitignore` và xóa giá trị trên HEAD là **bước bảo vệ các commit tiếp theo**, không phải xóa bản cũ khỏi toàn bộ lịch sử.

### 13.2. Nếu file đã được track

Sau khi **credential cũ đã được vô hiệu hóa** và owner phê duyệt dọn source, có thể gỡ một file cấu hình local khỏi **Git index ở commit kế tiếp**:

```bash
# Chỉ minh họa khi muốn giữ file local nhưng ngừng track nó.
# Kiểm tra đường dẫn, quyền và dữ liệu trước khi chạy.
git rm --cached config/credentials.local.json

# Kiểm tra danh sách file staged; không in nội dung credential.
git diff --cached --name-status
git status --short
```

Sau đó commit thay đổi theo PR/review. **Lệnh `git rm --cached` không xóa blob trong Git history cũ.** Nó chỉ bỏ file khỏi index của commit sắp tạo, giữ file trong working tree local nếu vẫn còn. Bản sao ở clone/PR/log vẫn tồn tại.

### 13.3. Khi nào cần Git history rewrite?

History rewrite có thể cần khi:

- Nội dung secret còn hiện rõ ở commit cũ và tổ chức phải giảm khả năng đọc qua Git.
- Bản sao private file/PII nặng hoặc dữ liệu không được phép lưu đã bị commit.
- Có yêu cầu pháp lý/tuân thủ hoặc incident response đánh giá cần xử lý lịch sử.

Nhưng nó có các rủi ro:

- **Thay đổi commit SHAs**, có thể ảnh hưởng PR, branch protections, tags, CI, deployment provenance, links, signatures và các bản clone.
- Phải phối hợp **mọi branches/tags/forks** và người dùng đang giữ local clones.
- Có thể tồn tại **hidden refs, PR refs, caches, backup và đối tượng server chưa được garbage collect**.
- Force-push có thể bị policy cấm hoặc phá quy trình cộng tác.
- Một số trạng thái lịch sử trên hosting service không được xóa chỉ bằng force-push; có thể cần liên hệ **Atlassian Support** hoặc xử lý theo chính sách sản phẩm.

**Không cung cấp một lệnh `git push --force --all` như “công thức tự chạy” cho repository nhiều người.** Với công việc này cần chuyên gia Git/owner lên kế hoạch, sao lưu an toàn, dùng công cụ như `git-filter-repo` hoặc BFG theo tài liệu đúng phiên bản, kiểm tra ở mirror sandbox, ấn định freeze window và thông báo team.

### 13.4. Các bước phối hợp history cleanup

1. **Containment đã đạt:** credential cũ không còn cấp quyền.
2. **Xác định refs/đối tượng:** branches, tags, PR refs, forks, clones, backups.
3. **Chọn công cụ và phạm vi:** thay toàn bộ token patterns hay loại bỏ đường dẫn file, có rủi ro tới nội dung hợp lệ không?
4. **Sao lưu và lưu evidence bảo mật:** dùng nơi hạn chế truy cập, tránh tạo bản sao public mới.
5. **Đóng băng thay đổi tạm thời:** thông báo developer và tránh PR merge/force-push đồng thời.
6. **Thử rewrite trong bản copy cô lập:** xác minh CI, Git ref consistency và các lệnh ngoài ý muốn.
7. **Thực thi theo phê duyệt:** owner điều phối cập nhật remote, tags, protections theo kế hoạch.
8. **Phối hợp team re-clone/rebase phù hợp:** tránh vô tình push lại history bẩn từ local clones.
9. **Kiểm tra server/PR/artifact/cache:** xác định còn reference cũ truy cập được không.
10. **Đóng incident với bằng chứng**: secret đã thu hồi, impact đã đánh giá, cần follow-up nào.

Kể cả sau tất cả bước, **không thể khẳng định đã thu hồi mọi bản sao bên ngoài** nếu repository từng công khai hoặc bị clone. Vì vậy revocation vẫn là biện pháp chính.

### 13.5. Quy tắc dành cho PR có secret

Nếu phát hiện token trong một PR đang OPEN:

- **Không merge** PR.
- Báo owner/Security, thu hồi credential.
- Hạn chế thêm những bản sao; không quote literal token trong comment.
- Tác giả thay code/commit để loại secret và sửa pipeline.
- Kiểm tra PR diff và commit history còn lộ hay không; một comment “đã xóa ở commit mới” không làm bản cũ biến mất.
- Nếu cần xóa sâu historical objects, phối hợp admins/Support và kế hoạch rewrite.
- Rerun scanner trên revision đã sửa, nhưng **pass không chứng minh token cũ chưa bị sử dụng**.

## 14. Dọn các bản sao ngoài Git: logs, artifacts, runner và tích hợp

### 14.1. Pipeline log có thể còn lưu secret

Nếu một CI script đã từng in secret:

1. **Xác định pipeline run/step**, repository, commit SHA và khoảng thời gian.
2. Hạn chế quyền truy cập logs theo cơ chế được hỗ trợ, ghi ticket/bằng chứng.
3. **Thu hồi/rotate** credential bị lộ ở nguồn phát hành.
4. Rà có log nào được đưa sang công cụ ngoài như APM, SIEM, chat notifications, issue tracker hoặc email hay không.
5. Đánh giá việc xóa/giảm retention nội dung bị lộ theo quyền và chính sách; không xóa bằng chứng forensic cần thiết thiếu phê duyệt.
6. Sửa script để không in credentials và chạy lại trong sandbox với **synthetic value**.
7. Đảm bảo scanner/monitoring sau sự cố không tự sao chép nguyên giá trị secret vào nơi khác.

**Không** tự gửi log chứa credential cho mọi thành viên nhóm để hỏi “có ai thấy không?”. Người có quyền xem rộng chỉ cần metadata và trạng thái xử lý.

### 14.2. Artifacts và caches

Những file có thể vô tình chứa secrets:

```text
dist/config.json
build/debug-output.txt
coverage/test-fixtures.json
reports/http-requests.log
.npmrc
.docker/config.json
kubeconfig
service-account.json
```

Ngay cả khi một file không được commit, `artifacts` và caches trong Pipelines có thể sao chép nó qua steps, hoặc giữ trong vùng lưu trữ tạm. Khi xảy ra incident:

- Xem `bitbucket-pipelines.yml` và scripts thực sự để biết **file paths nào được lưu**.
- Kiểm tra artifact metadata và quyền đọc theo run.
- Thu hồi secret trước, sau đó xử lý artifacts/caches theo chính sách sản phẩm.
- Cân nhắc image registry/layers nếu file được `COPY` vào container.
- Đảm bảo file đã sanitize trước khi công bố test report hoặc tải artifact.
- Tạo bản build mới không mang secret, có audit và checksum.

Không dùng một lệnh xóa Docker volumes/cache diện rộng trên self-hosted runner khi chưa biết workload khác đang sử dụng.

### 14.3. Logs từ hệ thống ngoài

Một script dùng token làm query string có thể bị ghi ở:

- Reverse proxy, API gateway, web server access logs.
- Network monitoring/APM distributed tracing.
- CLI/debug stdout hoặc shell history.
- Chat bot gửi bản tóm tắt lỗi có raw response.
- Ticket/PR comment/CI artifact.

Nếu token từng đi vào các hệ thống đó, **cần phối hợp owner của hệ thống lưu bản sao**. Xóa Git history không làm sạch proxy log hoặc ticket đã được gửi email.

### 14.4. Đối với local developer machines

Quy tắc giảm rủi ro:

- Dùng keychain/credential manager của OS nếu được tổ chức chấp thuận.
- Không copy private key vào thư mục được đồng bộ công khai hoặc repo khác.
- Bảo vệ file quyền theo hệ điều hành và mã hóa ổ đĩa phù hợp.
- Không lưu secrets trong shell history, clipboard manager hoặc ảnh chụp màn hình.
- Khi máy nghi bị compromise, phối hợp IT/Security kiểm tra, thu hồi credentials, không chỉ xóa một file.
- Khi team dùng `.env` local, mỗi dev có **sandbox identity riêng**, không chia sẻ một token production qua group chat.

**Không coi lệnh `unset TOKEN` là đã thu hồi giá trị**: nó chỉ thay môi trường của một process hiện tại, các process khác và máy chủ cấp token có thể vẫn chấp nhận credential cũ.

## 15. Kiểm chứng sau khi thu hồi và luân chuyển

### 15.1. Tiêu chí containment đã đạt

Với một credential, cần ít nhất:

| Điều kiện | Bằng chứng nên có |
| --- | --- |
| **Credential cũ vô hiệu** | Provider status/audit hoặc negative test có phê duyệt cho biết key cũ bị từ chối. |
| **Consumers hợp lệ hoạt động** | Pipeline/app chạy bằng credential **mới** trên đúng môi trường, không log secret. |
| **Quyền được thu hẹp** | Scopes/IAM policy hiện hành được review, không còn quyền ngoài nhu cầu. |
| **Các bản sao quan trọng được xử lý** | Git HEAD, PR, build log/artifacts/runner và downstream copies có owner/status. |
| **Lạm dụng được đánh giá** | Audit logs và điều tra dấu hiệu bất thường trong cửa sổ có thể lộ. |
| **Nguyên nhân tái diễn đã giảm** | Scanner/checks, .gitignore, review và runtime protections đã được kiểm tra. |

**Không đánh dấu `DONE` chỉ vì token mới đã dùng được.** Nếu key cũ vẫn còn hiệu lực, incident containment chưa hoàn tất.

### 15.2. Negative test phải an toàn

“Negative test” nghĩa là xác minh một identity **không được phép** truy cập tài nguyên. Cách thực hiện:

- Ưu tiên đọc provider status/token revoke record và audit logs.
- Nếu policy cho phép thử xác thực bằng token cũ, thực hiện trên endpoint **chỉ đọc/không nhạy cảm**, đúng scope, bởi owner có quyền và **không ghi token vào CLI history/log**.
- Không dùng token cũ để thử đăng nhập production nhiều lần hoặc chạy write operation.
- Ghi kết quả dạng `DENIED/INVALID/EXPIRED` và timestamp, không lưu token.
- Đối chiếu khả năng **session còn tồn tại** nếu provider cấp token con/session; cần thêm bước thu hồi tương ứng.

Thao tác test phải nằm trong incident response được phê duyệt; **không** bảo người học tự sao chép credential bị lộ vào lệnh `curl`.

### 15.3. Positive test cho secret mới

Một lần CI `Successful` không tự chứng minh credential mới đã được dùng:

- Có thể script bỏ qua API cần credential vì feature flag hoặc test mock.
- Có thể pipeline chạy trên SHA/branch khác.
- Có thể step không nằm trong `deployment: staging` nên dùng biến ở scope khác.
- Có thể credential mới được cấp nhưng service chưa reload/restart.
- Có thể một node vẫn dùng secret cũ, gây lỗi ngắt quãng.

Vì vậy positive test cần:

1. Xác nhận đúng **application/service, environment, consumer và revision**.
2. Kiểm tra hành động được phép ở phạm vi hẹp hoàn tất bằng identity mới.
3. So provider audit với thời điểm test và identity/role mong đợi.
4. Đảm bảo những hoạt động ngoài scope bị từ chối.
5. Quan sát metrics/errors của hệ thống sau cutover.
6. Chỉ công bố “đã khôi phục” khi owner xác nhận điều kiện thật.

### 15.4. Cửa sổ điều tra và audit logs

Một credential có thể đã xuất hiện trong repository từ **T0**, được phát hiện ở **T1** và bị thu hồi ở **T2**:

```text
T0: first possible exposure
    |--------- Audit review window ---------|
T1: discovered                         |
T2: old credential invalidated --------+
T3: new credential live and validated
T4: copies cleaned / postmortem
```

Đội cần xem **hoạt động trong cả T0–T2**, không chỉ sau lúc nhận alert. Nếu không xác định được T0, ghi **UNKNOWN và mở rộng phạm vi hợp lý** theo policy. “Không thấy request đáng ngờ” khi logging không đủ **không chứng minh** credential chưa bị lạm dụng.

### 15.5. Khi có khả năng ảnh hưởng dữ liệu

Nếu quyền bị lộ có thể đọc/sửa dữ liệu:

- Liên hệ Security/privacy/legal và chủ hệ thống theo quy trình incident.
- Đánh giá dữ liệu đã bị truy cập/đổi, backup, audit retention và các nghĩa vụ thông báo có thể phát sinh.
- Giữ evidence trong nơi hạn chế truy cập để bảo đảm điều tra mà không lộ thêm bí mật.
- Không cam kết “không bị lộ dữ liệu” nếu thiếu audit hoặc network evidence.
- Viết remediation plan cho privilege, monitoring, code review, access rotation và thông báo khách hàng khi được yêu cầu.

## 16. Quy trình rotation định kỳ và ngăn phụ thuộc vào key cũ

### 16.1. Routine rotation khác incident rotation

| Tiêu chí | Rotation định kỳ | Rotation do lộ secret |
| --- | --- | --- |
| Mục đích | Giảm tuổi đời credential, tuân thủ policy | **Vô hiệu hóa quyền đã có thể bị kẻ khác biết**. |
| Thời điểm | Có kế hoạch, maintenance window | Ưu tiên khẩn cấp theo mức rủi ro. |
| Cutover | Có thể có khoảng chuyển tiếp kiểm soát | Khoảng key cũ còn hiệu lực là **rủi ro** phải giảm. |
| Kiểm chứng | Consumer hoạt động với key mới; old key expired/revoked | Ngoài kiểm chứng, điều tra khả năng key cũ bị sử dụng. |
| Thay đổi Git history | Thường không cần | Có thể cần nhưng **không thay thế revoke**. |

### 16.2. Mô hình tạo key mới trước khi gỡ key cũ

Với credential không bị lộ và provider hỗ trợ hai keys:

```text
Review scopes / owner
       |
Create new restricted credential
       |
Update secret manager / Bitbucket secured variable
       |
Validate all consumers use new credential
       |
Revoke old credential
       |
Confirm no stale clients, record audit
```

Trong **incident đã lộ key**, có thể cần **revoke sớm hơn** và chấp nhận gián đoạn ngắn để ngăn lạm dụng. Không áp dụng nguyên xi routine rotation nếu security team đã xác định cần containment ngay.

### 16.3. Tự động hóa an toàn

Đội có thể giảm công việc thủ công bằng:

- Secret manager hỗ trợ **automatic rotation, TTL và audit**.
- OIDC/workload federation để tránh keys dài hạn.
- CI jobs kiểm tra ngày hết hạn/quyền access **mà không đọc plaintext** khi có thể.
- Cảnh báo owner trước expiry và sau khi secret không còn consumer.
- Test connectivity trên sandbox/staging trước cutover production.
- Một **access review định kỳ** để phát hiện tokens không còn dùng.
- Quy trình offboarding có thu hồi credential cá nhân và service identity không còn owner.

**Không** viết một scheduled pipeline cứ 24 giờ `echo` mọi biến môi trường để “kiểm tra token” — đó chính là cách tạo ra một kho logs chứa bí mật.

### 16.4. Quản lý sự phụ thuộc liên hệ chéo

Ví dụ `CHECKOUT_SERVICE_TOKEN` có thể được dùng bởi:

```text
Bitbucket staging pipeline
Local QA script
Integration test runner
Webhook receiver
Legacy scheduled job
```

Trước khi rotate, inventory phải chỉ ra consumers nào cần cập nhật. Khi một consumer bị quên, không bật lại old compromised credential; thay vào đó sửa service và theo dõi lỗi. Về dài hạn, tách token cho từng consumer hoặc chuyển sang workload identity.

## 17. Case study: token thanh toán sandbox lọt vào một pull request

### 17.1. Bối cảnh

Đội Checkout dùng Bitbucket Cloud:

```text
Workspace: acme-lab
Repository: checkout-api (private)
Branch: feature/PAY-142-quantity-validation
PR: #84
Pipeline: pull-requests
Environment: staging / payment sandbox
Secret: PAYMENT_SANDBOX_API_TOKEN (credential thật trong kịch bản giả định)
Incident: SEC-2026-042
```

Developer muốn chạy integration test nên vô tình thêm `config/payment.env` chứa token sandbox vào branch. PR #84 mở, scanner báo có chuỗi nhạy cảm ở một file; một build log trước đó còn in dòng header authorization. Trong bài, **không đưa ra token có thể sử dụng**.

### 17.2. Tình trạng lúc phát hiện

| Mục | Quan sát giả định | Điều cần xác minh |
| --- | --- | --- |
| Repository | Private, nhiều dev có quyền read | Có fork/clone/bản sao nào đã đồng bộ không? |
| Token | Sandbox API token có quyền tạo giao dịch test | Token còn hoạt động, scope gì, last-used? |
| Git | File được commit/push một lần | Commit SHA, các refs/PR còn chứa blob? |
| Pipeline | Run #426 đã kết thúc, log có header | Ai có quyền xem log, có log đã được export? |
| Secrets management | Repo CI có secured variable cùng tên nhưng file local đã bị commit | Có consumer nào đang dùng token từ Git không? |
| Business | Chưa thấy giao dịch bất thường | Có audit đầy đủ đủ để kết luận không? |

Những gì **không** được kết luận ngay: “private repo nên không sao”, “token chỉ sandbox nên không quan trọng”, “scanner báo false positive vì pipeline xanh”.

### 17.3. Phút đầu: phát hiện và containment

1. Reviewer **không approve/merge**, báo Security/Checkout owner trong kênh được phép.
2. Ghi PR ID, commit SHA, file path, rule ID và pipeline log link **không chứa plaintext**.
3. Secret owner kiểm tra token provider và **revoke/disable token cũ**, có evidence.
4. Owner cập nhật secret store/Bitbucket **secured staging variable** bằng token mới quyền hẹp.
5. Đội QA chuyển test sandbox sang credential mới; xác minh health và không log token.
6. Giới hạn quyền xem hoặc xử lý logs/artifacts chứa token theo runbook.
7. Security bắt đầu xem audit của sandbox API trong **cửa sổ từ lúc push đến lúc revoke**.

**Không chờ xóa PR mới revoke.** Một token tồn tại trong Git history sau khi PR đóng vẫn có thể dùng được nếu provider chưa thu hồi.

### 17.4. Sửa mã và CI để tránh lặp

Tác giả thực hiện:

- Loại `config/payment.env` khỏi index/commit mới theo quy trình.
- Thêm rule ignore và file `.env.example` chứa placeholder vô giá trị.
- Chuyển test script sang đọc `PAYMENT_SANDBOX_API_TOKEN` từ scoped secured variable hoặc secret manager.
- Xóa mọi `echo`/debug tracing/HTTP URL chứa token trong script.
- Thêm check scanner vào PR và yêu cầu reviewer kiểm tra YAML/scripts.
- Push code sửa, chạy scanner/test trên SHA mới; reviewer xem diff và cập nhật comment.

Nhưng **Git history và build #426 vẫn cần kế hoạch cleanup riêng**. Chỉ thấy PR HEAD sạch không đủ.

### 17.5. Điều tra và phục hồi

Security/owner đối chiếu:

1. Token cũ có trạng thái revoked/invalid không.
2. Có sandbox API call đáng ngờ trước khi revoke không.
3. Có dữ liệu/sandbox resources bị sửa không.
4. Pipelines run và logs/artifacts nào chứa token, những bản sao ở hệ thống ngoài nào.
5. Có cần lịch sử Git rewrite với sự phối hợp team hay có thể giữ old revoked token trong forensic evidence hạn chế truy cập theo chính sách.
6. Repo branch protections và runner permissions có ngăn job mã chưa review dùng credential production không.

Chỉ khi các tiêu chí được chủ incident duyệt mới đánh dấu **CONTAINED/RECOVERED**. Nếu logs không đầy đủ, ghi **ảnh hưởng chưa xác định** chứ không khẳng định không ai sử dụng token.

### 17.6. Hậu kiểm

Nguyên nhân gốc giả định:

- Developer chưa có template `.env.example` và ignore rules.
- PR checks chưa có scanner phù hợp.
- Debug script ghi header authorization.
- Token sandbox dùng chung nhiều developer, khó truy vết cá nhân.

Kế hoạch giảm tái diễn:

- Cung cấp template cấu hình an toàn và pre-commit scanner.
- Bắt buộc review `bitbucket-pipelines.yml` và scripts tích hợp.
- Dùng scoped identity/short-lived token cho mỗi consumer nếu được hỗ trợ.
- Thêm alert sử dụng token bất thường, xác minh log redaction.
- Diễn tập rotation trên sandbox theo chu kỳ.

### 17.7. Bảng quyết định các trường hợp gần giống

| Tình huống | Hành động đúng | Điều không đủ |
| --- | --- | --- |
| Token chưa commit, chỉ vô tình stage | Unstage, sửa ignore, kiểm tra mọi đường chia sẻ | Tự tin 100% chưa có bản sao khác mà không kiểm tra. |
| Token đã push vào private repo | Báo Security, revoke/rotate, audit, cleanup | Chuyển branch sang private (đã private). |
| Token trong public gist/PR | Revoke khẩn, đánh giá public exposure, phối hợp platform | Chỉ xóa web page. |
| Token trong CI log | Revoke, giới hạn log, điều tra copies và job source | Bật masking sau khi đã in token. |
| SSH private key của deploy bot bị lộ | Thay keypair, gỡ trust cũ, audit Git/host access | Chỉ đổi mật khẩu tài khoản Atlassian. |
| Webhook HMAC secret lộ | Rotate cả sender/receiver, audit/replay defense | Xóa secret khỏi Bitbucket YAML nhưng receiver còn chấp nhận nó. |
| Production cloud key lộ | Incident khẩn, disable/revoke, đánh giá sessions/IAM/audit/data | Chờ lịch rotate tháng sau. |

## 18. Bảng xử lý lỗi và những ngộ nhận phổ biến

| Triệu chứng hoặc ngộ nhận | Nguyên nhân/giới hạn | Cách xử lý phù hợp |
| --- | --- | --- |
| “Repo private nên token commit vẫn an toàn” | Người có quyền clone, forks, CI và máy dev đều có thể giữ bản sao. | Thu hồi/rotate nếu secret thật đã bị lộ; kiểm tra phạm vi. |
| “Tôi đã xóa `.env` trong commit mới” | Blob vẫn trong Git history cũ. | Revoke trước, đánh giá history cleanup/refs/copies sau. |
| “Thêm `.env` vào `.gitignore` rồi” | Rule không ảnh hưởng file đã track. | Kiểm tra `git ls-files`, gỡ khỏi index/commit mới và xử lý lịch sử có kiểm soát. |
| “Tôi đã chuyển repo public sang private” | Bản sao đã tải/được index có thể tồn tại. | Revoke/rotate, kiểm tra audit và các bản sao không kiểm soát. |
| “Secret trong secured variable chắc chắn không lộ” | Người có quyền sửa CI có thể dùng secret trong runtime. | Branch restrictions, review scripts, scoping và short-lived identities. |
| “Log đã mask, không cần revoke token” | Secret có thể đã bị exfiltrate theo cách khác, hoặc log đã xuất bản trước masking. | Điều tra sự cố, rotate/revoke nếu nghi exposure. |
| “Token vẫn dùng được sau khi tôi bấm Rotate” | Có thể có **grace period** theo provider. | Kiểm tra semantics; revoke ngay khi incident cần vô hiệu hóa tức thì. |
| “Tôi xóa repository variable, vậy credential không dùng được nữa” | Token được phát hành bởi provider vẫn hoạt động ngoài Bitbucket. | Thu hồi tại issuer/provider, xác minh old key invalid. |
| “Biến production bị dùng trong PR từ fork” | Scope/runner trust/quyền pipeline chưa được bảo vệ. | Cách ly PR jobs, giới hạn secrets/deployment, kiểm tra branch và environment controls. |
| “OIDC đã bật nhưng role production ai cũng nhận” | Trust policy thiếu repo/branch/deployment claim restrictions. | Thu hẹp issuer/audience/subject conditions và IAM permissions, negative tests. |
| “Git scanner báo xanh nên không còn lộ” | Scanner có thể bỏ qua patterns/commits/logs hoặc false negatives. | Kiểm tra phạm vi/quy tắc, revoke credential đã lộ và rà copies. |
| “Scanner gắn cờ placeholder vô giá trị” | False positive hoặc test canary. | Triage với evidence an toàn, tạo exception có review/expiry; không vô hiệu toàn scanner. |
| “Tôi chỉ cần force-push history sạch” | PR refs, forks, clones, backups, caches có thể còn secret. | Kế hoạch cleanup liên hệ owners/Atlassian Support khi cần; không thay revoke. |
| “Đổi cloud key nhưng app vẫn fail” | Consumers chưa cập nhật/restart hoặc scope IAM mới không đủ. | Kiểm tra identity, deployment variables và provider audit; không bật lại key bị lộ. |
| “Token mới hoạt động, incident đã xong” | Old token có thể còn hiệu lực hoặc tác động dữ liệu chưa điều tra. | Positive test + negative/revoke status + forensic review. |
| “Tôi nhập token vào Run pipeline input” | Custom variable không phải secret store. | Đổi token/revoke nếu đã bị lưu/hiển thị; dùng secured variable hoặc OIDC. |
| “Biến ở scope repository dùng thay biến deployment” | Naming collision và precedence khác nhau theo context. | Kiểm tra scope/precedence từ docs hiện hành với dummy values. |
| “Không có nút deployment permission” | Gói/tính năng/chính sách workspace có thể không hỗ trợ. | Kiểm tra Bitbucket Premium, quản trị quyền theo khả năng thực. |
| “Tôi cần upload `.env` như artifact để step sau dùng” | Tăng bề mặt đọc và retention. | Cấp secret riêng cho từng step từ biến secured/provider. |
| “Production runner bị compromise nhưng chỉ token bị rotate” | Host/daemon/cache/process có thể còn quyền khác hoặc mã độc. | Incident response cho host, inventory credential, reimage/isolated recovery theo policy. |
| “API credential bị lộ trong PR comment” | Comment không thuộc Git blob nhưng được lưu/notification. | Revoke, xử lý comment/notifications theo quyền, audit recipients. |
| “Không có request lạ nên không có breach” | Audit có thể thiếu, sampling/retention không đủ. | Ghi giới hạn bằng chứng, điều tra theo phạm vi rủi ro; không khẳng định vô căn cứ. |
| “Job CI cần mọi secrets ở workspace” | Blast radius lớn, nhất là nhiều repo/PR scripts. | Tách per-repo/per-environment service identities, OIDC/manager khi có. |

### 18.1. Chẩn đoán một bước CI không đọc được secret

Khi pipeline báo `SERVICE_AUTH_TOKEN not set`:

1. Xem step đang chạy ở **PR/push/custom/deployment** context nào.
2. Kiểm tra đúng workspace/repository/environment trong Bitbucket settings.
3. Đối chiếu **tên biến chính xác và chữ hoa/thường**.
4. Nếu là deployment variable, step có `deployment: <environment>` đúng không?
5. Nếu là scoped secret manager, identity/claims/role có đúng không?
6. Nếu dùng OIDC, step có bật `oidc: true` và trust policy có cho role không?
7. Nếu dùng runner, network/identity service có được phép truy cập secret manager không?
8. Kiểm tra secret đã bị revoke/expired gần đây hoặc cần consumer restart không.
9. Ghi chỉ **metadata và lỗi đã redact**, không bật `set -x`/`env` để in toàn bộ biến.
10. Xác minh bằng sandbox run và provider audit thay vì gửi token vào PR.

**Không giải quyết lỗi này bằng cách commit secret vào YAML** để “cho pipeline chạy trước”.

### 18.2. Tách lỗi xác thực và lỗi phân quyền

Một request tới API có thể fail vì:

| Mã/tình huống | Gợi ý nguyên nhân | Phản ứng |
| --- | --- | --- |
| **401 Unauthorized** | Credential không hợp lệ/hết hạn/cách xác thực sai | Kiểm tra issuer, rotation, credential store; không log token. |
| **403 Forbidden** | Identity có nhưng thiếu scope/role hoặc resource policy chặn | Xem quyền tối thiểu và access restrictions. |
| **429 Too Many Requests** | Rate limit, không phải nhất thiết credential sai | Backoff theo policy, tránh retry quá mức. |
| **5xx/provider outage** | Dịch vụ ngoài lỗi | Điều tra status/outage; tránh rotate token hàng loạt không cần thiết. |
| **TLS/certificate error** | Network/trust store/mTLS sai | Sửa CA/proxy an toàn; **không** tắt TLS verification để thử. |
| **Unknown/ambiguous** | Thiếu logs hoặc SDK che nguyên nhân | Thu metadata có phân quyền, dùng provider audit và sandbox negative tests. |

Không suy từ một mã HTTP duy nhất rằng credential đã bị đánh cắp hoặc hoàn toàn an toàn.

## 19. Bài thực hành: phòng ngừa và ứng phó bằng dữ liệu giả

**Môi trường lab:** Workspace giả định `devops-lab`, repository `secret-safety-practice`, branch `feature/SEC-LAB-01`. Người học chỉ dùng **chuỗi giả vô giá trị** được giảng viên tạo, không dùng API key/SSH key/DB password đang hoạt động. Nếu không có quyền Git/Bitbucket, làm phần phân tích trên hồ sơ mô phỏng; **không cố tạo public repo để thả key thật**.

### Phần A — Phân loại thông tin

Giảng viên đưa file config mô phỏng:

```dotenv
APP_ENV=local
PUBLIC_STATUS_URL=https://status.example.invalid
DEMO_TOKEN=NOT_A_REAL_TOKEN_LAB_ONLY
PAYMENT_API_TOKEN=REPLACE_WITH_OWN_SANDBOX_TOKEN
DATABASE_URL=REPLACE_WITH_LOCAL_TEST_DSN
```

Học viên:

1. Phân loại biến nào là cấu hình public, biến nào **sẽ chứa secret trong môi trường thật**.
2. Giải thích vì sao chuỗi `NOT_A_REAL_TOKEN_LAB_ONLY` là placeholder, không phải quyền truy cập thật.
3. Đề xuất nơi lưu giá trị thật: secret manager/secured variable/OS keychain.
4. Ghi owner, scope, môi trường, TTL/rotation schedule **không ghi values**.

### Phần B — Thiết lập file mẫu và ignore rules

1. Tạo `.env.example` với **chỉ placeholders**.
2. Dùng `.gitignore` để loại `.env`, `.env.*`, giữ `!.env.example`.
3. Dùng `git status --short` và `git check-ignore -v .env`.
4. Dùng `git ls-files .env` để hiểu ignore không tự loại file đã track.
5. Kiểm tra `git diff --cached --name-only` trước commit.
6. Không tạo token thật, không paste bất kỳ giá trị nhạy cảm nào vào report.

### Phần C — Review một PR mô phỏng

Giảng viên cung cấp diff giả định:

```diff
+# bitbucket-pipelines.yml - example unsafe change
+- 'echo "$STAGING_PAYMENT_API_TOKEN"'
+- 'curl "https://example.invalid/api?token=$STAGING_PAYMENT_API_TOKEN"'
```

Học viên phải:

- Gắn nhãn **BLOCKING** vì script cố in token và đưa vào URL query.
- Viết comment đề xuất xóa hai thao tác này, dùng client/SDK đúng cách.
- Xem xét `set -x`, artifacts/caches và quyền PR/runner.
- Giải thích vì sao **secured variable không làm những lệnh đó trở nên an toàn**.
- Giữ bản comment giả trong bài lab, không gửi token thật.

### Phần D — Thiết kế scoped variables

Trong tài khoản lab nếu có quyền, có thể tạo **biến giả** ở repository hoặc staging environment:

```text
NAME: STAGING_LAB_PLACEHOLDER
VALUE: NOT_A_REAL_SECRET_LAB_ONLY
SECURED: enabled for exercise
SCOPE: staging/repository as assigned
```

Yêu cầu:

1. Không ghi value vào `bitbucket-pipelines.yml`.
2. Dùng một custom pipeline vô hại để kiểm tra **có biến** mà không in value.
3. Giải thích vì sao biến này **không đủ để deploy**, do chỉ là placeholder.
4. Xác định ai có quyền quản lý biến và ai có quyền sửa YAML.
5. Xóa biến lab khi giảng viên/owner xác nhận kết thúc bài tập.

Ví dụ YAML cho lab:

```yaml
image: alpine:3.20

pipelines:
  custom:
    check-lab-variable:
      - step:
          name: Confirm sandbox placeholder exists without printing
          script:
            - 'test -n "$STAGING_LAB_PLACEHOLDER"'
            - 'echo "Sandbox placeholder configured"'
```

Nếu biến lab được đặt **riêng ở staging deployment scope**, step kiểm tra phải gắn `deployment: staging` và chịu controls/permissions theo cấu hình; **không mặc định biến deployment có sẵn trong một custom step thông thường**.

### Phần E — Diễn tập incident theo tình huống giả định

Giả sử:

```text
10:00 UTC  Demo token X được commit vào branch feature
10:02 UTC  Developer push lên repository private sandbox
10:03 UTC  PR #12 được mở
10:05 UTC  Scanner báo finding tại config/payment.env
10:07 UTC  Nhóm nhận ticket SEC-LAB-01
10:09 UTC  Owner mô phỏng revoke X
10:12 UTC  Consumer giả định nhận token Y
10:18 UTC  Negative/positive tests mô phỏng đạt
10:30 UTC  Cleanup & postmortem
```

Học viên:

1. Viết timeline chính xác từ lúc có thể lộ (10:02) đến lúc vô hiệu hóa (10:09).
2. Phân biệt **phát hiện**, **containment**, **rotation**, **cleanup** và **postmortem**.
3. Viết incident record **không chứa X/Y**.
4. Liệt kê những nơi có thể còn bản sao: Git refs, PR, logs, artifacts, forks, clones, backups.
5. Đề xuất cách kiểm tra việc revoked **mà không dùng token thật**.
6. Giải thích vì sao `git rm --cached`/history rewrite không thay thế revocation.
7. Chọn thời điểm và owner thông báo những người bị ảnh hưởng.

### Phần F — Phân tích tình huống thay thế

| Tình huống | Quyết định mong đợi |
| --- | --- |
| Key không dùng được và tồn tại chỉ trong file local chưa chia sẻ | Xác nhận nguồn/validity, xử lý local, ghi policy; vẫn báo nếu không chắc. |
| Production admin key có thể dùng được trong PR public | **Urgent revoke/containment**, incident commander/Security, audit và data impact assessment. |
| Token Bitbucket được Rotate nhưng còn grace period | Không công bố old token invalid; dùng revoke/containment phù hợp. |
| Scanner báo chuỗi canary vô giá trị | Triage false positive có evidence, không tạo incident lộ token thật. |
| Secrets manager vừa được cập nhật nhưng app vẫn dùng key cũ | Kiểm tra consumer reload và provider audit; không khôi phục credential bị lộ. |
| Pull request source SHA mới sạch nhưng commit cũ chứa token | Token phải vô hiệu và xử lý historical refs/copies; không chỉ nhìn diff HEAD. |

### Phần G — Báo cáo diễn tập

Mẫu:

```text
LAB_NAME: Secure secrets outside source code
REPOSITORY: devops-lab/secret-safety-practice (sandbox)
PLACEHOLDERS_ONLY: YES
GITIGNORE_CHECK: [observed outcome]
PIPELINE_RUN: [real link if run; otherwise NOT RUN]
VARIABLE_SCOPE: [observed setting or simulated]
INCIDENT_ID: SEC-LAB-01
FIRST_POSSIBLE_EXPOSURE: [simulated timestamp]
CONTAINMENT_ACTION: [simulated, not actually revoked]
ROTATION_ACTION: [simulated, not actually created]
VALIDATION: [what was and was not verified]
COPIES_TO_REVIEW: [list]
LESSONS_LEARNED: [actions with owner]
NO_REAL_SECRET_USED: YES
```

**Không ghi “token thật đã revoked” nếu bài lab chỉ mô phỏng**. Mọi kết luận phải gắn với nguồn quan sát thật hoặc được đánh dấu giả định.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Phân loại secrets** | Nhận ra token/key/password/webhook secrets và mức độ rủi ro. |
| **Lưu ngoài Git** | Biết chọn secured variables, secret manager, OIDC và OS keychain. |
| **.gitignore** | Hiểu file đã track không tự biến mất và lịch sử không tự được xóa. |
| **Pipelines** | YAML chỉ có tham chiếu biến, không hardcode/print plaintext. |
| **Bảo mật CI** | Biết khác biệt masking, quyền sửa pipeline, fork/runner trust. |
| **Ứng phó** | Ưu tiên revoke/rotate, scope/audit và phục hồi consumers. |
| **Git cleanup** | Nêu rủi ro rewrite history và các bản sao ngoài Git. |
| **Xác minh** | Old key invalid và new key valid theo nguồn evidence thích hợp. |
| **Trung thực** | Chỉ dùng placeholders, ghi rõ mọi bước mô phỏng. |

## 20. Checklist quản trị secrets và ứng phó sự cố

### 20.1. Trước khi tạo hoặc cấp một credential

- [ ] Có owner/team và mục đích sử dụng cụ thể?
- [ ] Đã phân biệt secret thật với cấu hình public?
- [ ] Credential là riêng từng application/service/environment, không dùng chung vô hạn?
- [ ] Scopes/IAM role chỉ đủ thực hiện công việc được duyệt?
- [ ] Có TTL, expiry, rotation schedule hoặc điều kiện thu hồi?
- [ ] Có thể thay long-lived key bằng **OIDC/workload identity** không?
- [ ] Nơi lưu là secret manager, secured deployment/repository variable hoặc OS keychain phù hợp?
- [ ] Không phải workspace-wide admin credential chỉ vì tiện?
- [ ] Inventory ghi **metadata** và owner, không lưu plaintext?
- [ ] Có audit log/truy vết sử dụng credential và người được phép xem?

### 20.2. Trước khi commit/push

- [ ] `.env` và private keys không nằm trong `git status`/staging theo ý muốn?
- [ ] `.gitignore` hợp lý; đã kiểm tra file **đã track** nếu nghi ngờ?
- [ ] Không có API token/password trong `bitbucket-pipelines.yml`, Dockerfile, tests, fixtures, docs?
- [ ] Không có secret trong commit message, branch name hoặc PR description?
- [ ] Không có URL chứa credential hoặc lệnh `echo "$TOKEN"`/`env`/`set -x`?
- [ ] `git diff --cached --name-only` và các diff đã được review an toàn?
- [ ] Scanner được tổ chức phê duyệt chạy trên phạm vi cần thiết, không tự export source/secret ra dịch vụ lạ?
- [ ] Không có exception/allowlist scanner quá rộng, không có mã bỏ qua scan không được review?
- [ ] Nếu đã từng commit/push secret, có mở incident và thu hồi credential theo mức rủi ro?

### 20.3. Trước khi cho CI dùng secret

- [ ] Pipeline step được chạy trên source SHA/branch/trust context hợp lệ?
- [ ] Secret được cấp đúng **workspace/repository/deployment scope**, không lan toàn repo nếu chỉ staging/prod?
- [ ] Có branch restrictions, required code review và merge checks cho thay đổi CI?
- [ ] Người có quyền sửa YAML/scripts đã được kiểm soát?
- [ ] Runner/container/image/Pipe/SDK được thẩm định, không có dependency chưa tin cậy?
- [ ] Không có secret trong output variables, artifacts, caches hoặc image layers?
- [ ] Logs không in headers, tokens, private key, session ID hoặc full environment?
- [ ] OIDC trust policy có ràng buộc issuer/audience/claims và IAM least privilege nếu dùng?
- [ ] Deployment permissions và manual gates được bật/kiểm tra theo khả năng workspace?
- [ ] Có mechanism revoke/rotation và owner trực khi xảy ra sự cố?

### 20.4. Ngay khi phát hiện secret nghi bị lộ

- [ ] Không quote/paste actual secret trong ticket/chat.
- [ ] Có incident ID và kênh báo Security/owner phù hợp?
- [ ] Đã ghi loại credential, repo, SHA, file, thời gian và mức nghiêm trọng?
- [ ] Đã xác định issuer/scopes/consumers và mức ảnh hưởng?
- [ ] Đã **revoke/disable hoặc containment** tại provider theo mức rủi ro?
- [ ] Nếu dùng Rotate có grace period, đã xác minh **key cũ còn sống hay không**?
- [ ] Có kế hoạch thay secret và kiểm tra consumers hợp lệ?
- [ ] Đã bảo vệ logs/artifacts/PR/comment chứa secret khỏi phân phối thêm?
- [ ] Có điều tra dấu hiệu dùng bất thường từ first exposure đến revoke?
- [ ] Đã ghi rõ những giới hạn bằng chứng và dữ liệu chưa xác minh?
- [ ] Không bắt đầu bằng force-push/xóa commit mà bỏ qua revoke?

### 20.5. Sau containment

- [ ] Provider xác nhận **old credential invalid**, negative check có evidence?
- [ ] New credential scope hẹp được cấp qua kênh an toàn và consumers hoạt động?
- [ ] Đã kiểm tra active sessions, tokens con và các quyền downstream có thể tồn tại?
- [ ] Đã kiểm tra Git refs, PR diff/comments, forks/clones và CI logs/artifacts/caches?
- [ ] History rewrite nếu cần có owner, backup, review, freeze, thông báo team và kiểm tra server references?
- [ ] Đã sửa code/scripts để loại nguồn rò rỉ?
- [ ] Đã đánh giá bất kỳ truy cập/sửa dữ liệu bất thường và thông báo theo chính sách?
- [ ] Có postmortem, action items, owners và ngày kiểm tra lại?
- [ ] Trạng thái incident không bị đánh dấu DONE khi old key còn hiệu lực hoặc dữ liệu chưa được đánh giá?

## 21. Câu hỏi tự kiểm tra

**1. Secret là gì?**  
Là dữ liệu có thể dùng để xác thực, ký, giải mã hoặc cấp quyền truy cập, ví dụ API token, private SSH key, database password và webhook signing secret.

**2. URL dịch vụ public có nhất thiết là secret?**  
Không. Tùy chính sách và thông tin chứa trong URL; URL chứa token/query hoặc endpoint nội bộ nhạy cảm cần bảo vệ.

**3. Vì sao repository private vẫn có thể bị rò rỉ secrets?**  
Vì người có quyền clone/fork, CI, runner, log, artifact, backup và thiết bị bị xâm nhập có thể giữ bản sao.

**4. `.gitignore` có xóa file đã commit trước đó không?**  
Không. Nó chủ yếu bỏ qua file chưa được track; không loại file cũ khỏi Git history.

**5. Có nên đưa `.env` chứa password thật vào repository private không?**  
Không. Dùng cấu hình mẫu `.env.example` vô hại; secret thật lưu trong keychain, secret manager hoặc variables phù hợp.

**6. Bitbucket secured repository variable bảo vệ điều gì?**  
Giảm khả năng hiển thị plaintext trong settings/logs với masking theo hỗ trợ, nhưng **runtime script vẫn dùng giá trị** và có thể bị lạm dụng nếu quyền sửa CI không được kiểm soát.

**7. Khi nào dùng secured deployment variable thay vì repository variable?**  
Khi credential chỉ cần trong một môi trường như staging/production và cần giới hạn theo deployment steps/permissions.

**8. Workspace-wide variable có ưu điểm và nguy cơ gì?**  
Giúp dùng chung nhưng mở rộng blast radius đến nhiều repos/jobs; chỉ dùng khi thực sự cần và scope được kiểm soát.

**9. Vì sao không nhập token vào custom Run pipeline input?**  
Vì runtime input là tham số vận hành, không phải secret store đã được kiểm soát/che như secured variables.

**10. Vì sao không in secret để thử log masking?**  
Vì masking không bảo đảm mọi dạng biến đổi/đường log đều che được, có thể tạo một bản sao mới. Dùng dummy value hoặc kiểm tra metadata.

**11. `BITBUCKET_PIPELINES_VARIABLES_PATH` có thích hợp để truyền secret giữa steps không?**  
Không. Output/shared variables dành cho metadata không nhạy cảm; bước dùng secret nên truy xuất độc lập từ secured variable/secret manager.

**12. OIDC thay thế long-lived cloud key theo nguyên lý nào?**  
Bitbucket phát hành ID token cho step được bật; nhà cung cấp tài nguyên xác thực issuer/audience/claims rồi cấp session credentials ngắn hạn với IAM role được giới hạn.

**13. Vì sao `oidc: true` một mình chưa đủ bảo vệ production?**  
Cloud trust policy có thể quá rộng; còn cần repo/branch/environment restrictions, IAM least privilege, code review và runner trust.

**14. Có nên đặt vault root token trong workspace variable để lấy mọi secret không?**  
Không. Nó tạo một master secret có blast radius lớn; dùng identity hẹp, token ngắn hạn hoặc OIDC.

**15. Scanner xanh có chứng minh không còn secret nào không?**  
Không. Scanner có thể bỏ qua loại secret, không quét hết lịch sử/log/artifact hoặc có false negatives.

**16. Có thể khẳng định mọi Bitbucket Cloud repo đều bật secret scanning mặc định không?**  
Không. Phải xác minh tính năng/tích hợp/gói Cloud thực tế; tài liệu built-in scanning của **Data Center** không tự áp dụng Cloud.

**17. Nếu phát hiện credential thật trong PR, hành động đầu tiên là xóa commit hay thu hồi credential?**  
Ưu tiên báo owner/Security, **containment và revoke/rotate credential** theo rủi ro; dọn Git history là bước riêng sau.

**18. Vì sao xóa file ở commit mới không làm token cũ mất hiệu lực?**  
Vì token được xác minh ở issuer/provider; Git history vẫn chứa bản sao và provider vẫn chấp nhận cho đến khi revoke/expire.

**19. Revoke và rotate khác nhau ở đâu?**  
Revoke làm key cũ mất quyền; rotate tạo/chuyển sang key mới. Một số provider vẫn cho key cũ hoạt động trong khoảng chuyển tiếp.

**20. Rotate repository access token trong Bitbucket có thể để token cũ còn sống bao lâu?**  
Theo tài liệu rotate repository token hiện hành, token còn hạn trên 30 phút có thể được rút thời gian sống còn lại thành **30 phút**. Khi cần vô hiệu hóa ngay phải xem **Revoke**/containment, không chỉ Rotate.

**21. Xóa secured variable khỏi Bitbucket có vô hiệu hóa token AWS bên ngoài không?**  
Không. Phải vô hiệu hóa token ở AWS/provider gốc; xóa biến chỉ xóa nơi tham chiếu trong Bitbucket.

**22. Git history rewrite có thu hồi mọi bản sao secret không?**  
Không. Forks, clones, PR refs, backups, caches hoặc đối tượng server có thể vẫn chứa dữ liệu. Cần revoke và phối hợp cleanup có kiểm soát.

**23. Vì sao `git push --force --all` không phải một bước xử lý mặc định?**  
Vì thay đổi SHAs/refs trên remote, ảnh hưởng PR, tags, CI, clone và dữ liệu người khác; cần owner, backup, freeze và kế hoạch.

**24. Nếu token bị lộ trong build log thì làm gì?**  
Revoke/rotate, hạn chế logs, xác định những hệ thống đã sao chép và sửa script gây lộ, điều tra usage từ lúc có thể bị lộ.

**25. Tại sao cần kiểm tra T0–T2 trong incident?**  
T0 là lần đầu có thể lộ, T2 là thời điểm key cũ mất hiệu lực; kẻ khác có thể đã dùng credential trong khoảng này.

**26. “Không thấy request lạ” có chứng minh không có lạm dụng không?**  
Không nếu audit không đủ coverage, bị retention xóa hoặc sự kiện chưa được ghi; phải nêu giới hạn bằng chứng.

**27. Khi nào có thể tuyên bố incident được containment?**  
Khi quyền key cũ đã bị vô hiệu/xử lý theo policy, consumers dùng key mới an toàn, các session/đường access liên quan được đánh giá và có evidence/owner xác nhận.

**28. Vì sao không cho code PR từ fork dùng runner/secret production?**  
Vì code chưa tin cậy có thể thực thi trên host có network/credential mạnh, dẫn tới exfiltration hoặc thao tác trái phép.

**29. Khi phát hiện webhook signing secret lộ, chỉ thay trong Bitbucket có đủ không?**  
Không. Cần đồng bộ sender/receiver, kiểm tra chữ ký/replay/idempotency và audit events đã xử lý.

**30. Trước khi đóng incident có cần dọn sạch Git history không?**  
Tùy policy/rủi ro và khả năng kỹ thuật; **revocation, tác động, kiểm chứng** là điều không thể thay. Nếu cleanup không thể hoàn tất mọi bản sao, phải ghi giới hạn và residual risk rõ ràng.

**31. Khi secret manager đã thay token mà pipeline vẫn báo 401, nên làm gì?**  
Xác minh đúng issuer/secret path/scope, consumer reload, OIDC trust và provider audit; **không** copy token mới vào Git hoặc bật lại token bị lộ.

**32. Vì sao cần lưu secret inventory nhưng không lưu giá trị secret?**  
Inventory giúp biết owner, mục đích, quyền, consumers, expiry và cách revoke/rotate; lưu plaintext sẽ tạo thêm kho bí mật dễ bị lộ.

## Tài liệu tham khảo

1. [Variables and secrets — Bitbucket Cloud / Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Built-in, workspace/repository/deployment variables, Secured, precedence và giới hạn.
2. [Recommended practices for managing secret data in Bitbucket Pipelines — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/recommended-practices-for-managing-secret-data-in-bitbucket-pipelines/) — Secured variables, SSH private keys, nguy cơ người có quyền Write và third-party secret providers.
3. [Integrate Pipelines with resource servers using OIDC — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) — Cấu hình Bitbucket OIDC issuer/audience, role federation và `BITBUCKET_STEP_OIDC_TOKEN`.
4. [Step options — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `oidc: true`, `deployment`, manual trigger, artifacts và lựa chọn runtime.
5. [Set up and monitor deployments — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — Deployment variables và restrictions/permissions theo gói.
6. [Variable sharing — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/) — Output variables, precedence và giới hạn; không dùng để truyền secrets.
7. [YAML templating — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/) — Những biến có thể parse-time substitution; secured/deployment variables không phù hợp với kiểu này.
8. [Repository access tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/) — Scope và cách quản trị machine tokens theo repository.
9. [Revoke a repository access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/) — Các bước admin vô hiệu hóa token bị lộ.
10. [Rotate a repository access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/) — Ý nghĩa rotation và thời gian chuyển tiếp của token cũ.
11. [Revoke a project access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/) — Thu hồi token phạm vi project.
12. [Revoke a workspace access token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/) — Thu hồi token phạm vi workspace.
13. [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks và các bước bảo vệ branch/PR.
14. [Secret scanning — Bitbucket Data Center (không phải Cloud)](https://confluence.atlassian.com/bitbucketserver104/secret-scanning-1822591927.html) — Đối chiếu tính năng và phạm vi sản phẩm, **không suy từ Data Center sang Cloud**.
15. [Git documentation — gitignore](https://git-scm.com/docs/gitignore) — Cơ chế ignore file chưa track và những giới hạn.
16. [Git documentation — git-rm](https://git-scm.com/docs/git-rm) — `git rm --cached` và tác động tới index so với working tree.
17. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — Inventory, least privilege, secret lifecycle, rotation và audit.
18. [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html) — Supply-chain controls, runtime/runner isolation và quyền pipelines.

## Tóm tắt

**Bí mật không thuộc về Git repository.** Trên Bitbucket Cloud, hãy lưu secrets trong **secret manager, secured variables đúng scope** hoặc dùng **OIDC/workload identity ngắn hạn** khi khả thi; mã nguồn, `.env.example` và `bitbucket-pipelines.yml` chỉ chứa **tên biến và placeholders**. Kết hợp `.gitignore`, secret scanning phù hợp Cloud, pull request review, merge checks, runner isolation, deployment permissions và quyền tối thiểu để giảm nguy cơ secret bị dùng bởi mã chưa tin cậy. **Secured variables che giá trị ở một số bề mặt nhưng không chặn mọi cách lạm dụng trong runtime**. Khi credential bị lộ, ưu tiên **báo incident, containment, revoke/rotate tại issuer, cấp lại và kiểm chứng key cũ vô hiệu**, đồng thời điều tra API audit, các bản sao trong Git, PR, logs, artifacts, forks và backups. Xóa file, chuyển repo private hay rewrite lịch sử chỉ giúp **giảm bản sao**, không làm token cũ hết hiệu lực. Một quy trình có owner, timestamp, bằng chứng, kiểm chứng và hậu kiểm giúp đội nhóm DevOps cộng tác trên Bitbucket **bảo vệ bí mật, khôi phục quyền truy cập an toàn và hạn chế thiệt hại khi xảy ra sự cố**.





