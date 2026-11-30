# Thiết kế tài khoản riêng cho máy build và tự động hóa

## 1. Vì sao CI/CD cần danh tính riêng?

Trong chuỗi build và phát hành, nhiều tiến trình cần truy cập **Sonatype Nexus Repository** mà không có người trực tiếp đăng nhập: máy build tải dependency, pipeline phát hành package, job kiểm tra image, công cụ đồng bộ artifact hoặc tác vụ bảo trì. Nếu tất cả dùng tài khoản quản trị hoặc credential cá nhân của developer, việc kiểm soát quyền, truy vết và thu hồi sẽ khó khăn.

Một credential dùng chung cho nhiều pipeline tạo ra ba vấn đề:

- Không biết pipeline/job nào đã thực hiện thao tác khi sự cố xảy ra.
- Một job chỉ cần tải package có thể vô tình sở hữu quyền publish hoặc xóa artifact.
- Khi nhân sự đổi vai trò hoặc token bị lộ, việc thu hồi có thể làm gián đoạn nhiều hệ thống cùng lúc.

Giải pháp là thiết kế **danh tính dành riêng cho máy build và tự động hóa**. Mỗi danh tính đại diện cho một workload cụ thể, có chủ sở hữu, mục đích, role, repository scope, thời hạn credential và quy trình thu hồi rõ ràng.

Bài học nằm trong chương **Xác thực**, thuộc module học vận hành Nexus Repository để quản lý, phân phối và kiểm soát artifact trong build/release. Nội dung tập trung vào cách thiết kế service identity, phân quyền tối thiểu, cấp và sử dụng token, quản lý bí mật trong CI, xoay vòng credential và xử lý khi pipeline bị lộ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt user của Nexus, service account token và tài khoản hệ điều hành chạy Nexus.
2. Xác định workload nào cần đọc, publish, quản trị hoặc chỉ tra cứu metadata.
3. Tạo role hẹp và danh tính riêng cho từng pipeline/environment.
4. Chọn service account token hay user token theo phiên bản, edition và client.
5. Lưu credential trong secret manager, cấp vào job đúng lúc và không làm lộ qua log/cache.
6. Xây quy trình rotate, revoke, audit và khôi phục pipeline sau sự cố.

> **Phạm vi:** Bài dùng Nexus Repository 3 self-hosted làm ví dụ. Một số tính năng service account token phụ thuộc edition và phiên bản; Sonatype đánh dấu tính năng này từ 3.97.0 cho các edition được hỗ trợ. Hãy đối chiếu release/edition thực tế trước khi triển khai.

## 2. Phân biệt các loại danh tính

Một hệ thống build có thể chứa nhiều identity khác nhau. Không nên gọi tất cả là “service account” rồi cấp quyền giống nhau.

| Danh tính | Tồn tại ở đâu | Dùng để làm gì | Ví dụ |
|---|---|---|---|
| **Nexus user** | Security realm của Nexus, local hoặc LDAP/IdP | Xác thực người dùng hay workload theo user account và role | ci-nexus-reader |
| **Nexus service account token** | Nexus Repository | Token có tên, gắn với role, dành cho automation/CI | gh-payments-release |
| **Nexus user token** | Gắn với một Nexus user | Credential thay thế password của user trong một số client/format | User token của ci-nexus-reader |
| **OS service account** | Hệ điều hành host/container chạy Nexus | Chạy tiến trình Nexus với quyền file/process cần thiết | Linux user nexus |
| **CI runner identity** | GitHub Actions/GitLab/Jenkins hoặc nền tảng CI | Xác định runner/job được phép lấy secret và thực hiện pipeline | GitLab protected runner |
| **Workload identity của cloud** | Cloud IAM/OIDC provider | Cho phép runner lấy quyền truy cập tài nguyên cloud | OIDC role của release runner |

**Hai danh tính không được nhầm lẫn:**

- Tài khoản hệ điều hành chạy Nexus cần quyền đọc/ghi thư mục cài đặt và data directory theo yêu cầu vận hành. Nó không phải tài khoản mà Maven, npm, dotnet hay Docker dùng để tải package.
- Nexus service account/token dùng để gọi repository API hoặc download/upload artifact. Nó không cần quyền shell, quyền quản trị máy chủ hay quyền đọc trực tiếp blob store.

### 2.1. Mô hình danh tính theo luồng công việc

~~~mermaid
flowchart TD
    DEV["Developer"] -->|"SSO / user identity"| NEXUS["Nexus Repository"]
    RUNNER["CI runner"] -->|"OIDC / CI identity"| SECRETS["CI Secret Manager"]
    SECRETS -->|"Nexus token at runtime"| JOB["Build or release job"]
    JOB -->|"read role"| GROUP["Group / proxy endpoint"]
    JOB -->|"publish role"| HOSTED["Hosted repository"]
    ADMIN["Nexus operator"] -->|"admin identity + approval"| NEXUS
    OS["OS account: nexus"] -->|"process/file permissions"| PROCESS["Nexus process and data directory"]
~~~

Developer, runner, job, Nexus token và OS process là những lớp riêng. Mỗi lớp cần xác thực và quyền tối thiểu phù hợp với trách nhiệm của nó.

## 3. Thiết kế identity từ workload

Trước khi tạo tài khoản, hãy ghi nhận **workload** nào sẽ dùng nó. Một token nên đại diện cho một mục đích có thể giải thích và thu hồi độc lập.

### 3.1. Phân nhóm workload thường gặp

| Workload | Tác vụ | Quyền Nexus thường cần |
|---|---|---|
| CI build application | Restore dependency Maven/npm/NuGet/PyPI qua group | Read trên group cần dùng |
| CI build container | Pull base image và dependency | Read trên Docker group/proxy |
| Release pipeline | Publish package/image vào kho release | Add trên hosted target; read nếu cần verify |
| Snapshot/nightly build | Publish artifact thử nghiệm | Add vào hosted snapshot riêng |
| Security scanner | Đọc image/package để quét | Read trên repository được kiểm tra |
| Promotion job | Đọc artifact nguồn và ghi repository đích hoặc gọi quy trình promotion | Read nguồn và add/write đích theo cơ chế được phê duyệt |
| Metadata/reporting job | Search/browse component metadata | Search/browse privileges thích hợp, không tự động cấp download |
| Repository operator automation | Tạo/sửa repository, group, cleanup task | Privilege quản trị cụ thể; tách khỏi pipeline build |

Không phải job nào cũng cần cùng một credential. Một build job restore dependency không cần quyền publish; release job không cần sửa repository configuration; scanner không cần quyền xóa artifact.

### 3.2. Ví dụ ma trận identity

| Service identity | Mục đích | Role | Môi trường |
|---|---|---|---|
| ci-payments-read | Restore dependency của Payments | role-payments-read | CI build |
| ci-payments-release | Publish bản release Payments | role-payments-publish | Protected release |
| ci-payments-snapshot | Publish snapshot/nightly | role-payments-snapshot | Nightly |
| scan-images-read | Pull image để quét | role-container-scan-read | Security scan |
| nexus-audit-read | Đọc metadata phục vụ inventory | role-nexus-audit-read | Reporting |

Tên chỉ là ví dụ. Điều quan trọng là nhìn tên có thể biết owner, hệ thống và mục đích; không dùng tên chung như jenkins, build-user hoặc automation cho mọi workload.

### 3.3. Quy tắc một danh tính cho một ranh giới vận hành

Nên tách identity khi có một trong các khác biệt sau:

- Project/team có quyền đọc hoặc publish khác nhau.
- Build và release có mức tin cậy khác nhau.
- Development, staging và production có vòng đời/approval khác nhau.
- Runner do team khác quản lý.
- Token cần thu hồi mà không làm gián đoạn workload còn lại.
- Log/audit phải xác định được pipeline sở hữu hành động.

Có thể dùng chung một role template nếu quyền giống nhau, nhưng tạo token/account riêng theo workload để việc thu hồi và truy vết độc lập.

## 4. Thiết kế role theo least privilege

Nexus sử dụng mô hình role-based access control (RBAC). Privilege được gom vào role, role được gán cho user/service account. Quyền đã được cấp thường **cộng dồn** qua các role; một role hẹp không thể dùng để phủ định quyền rộng đã cấp từ role khác.

### 4.1. Tách action

| Action | Ý nghĩa | Workload thường cần |
|---|---|---|
| read | Download nội dung/artifact theo repository view | Build, scanner, developer |
| browse | Duyệt nội dung theo khả năng của format/UI | Operator, inventory |
| add | Thêm nội dung vào repository theo format | Publisher |
| edit | Sửa nội dung đã có nếu format/policy cho phép | Một số quy trình quản trị artifact |
| delete | Xóa nội dung | Operator/cleanup có kiểm soát |
| Repository admin | Tạo/sửa/xóa repository và cấu hình/group | Repository administrator |
| Search | Tìm kiếm metadata | Inventory/reporting |

Từ Nexus 3.76.0, chức năng search/browse có thể được cấp qua nx-search-read và privilege browse tương ứng mà không cần cấp read/download chỉ để xem kết quả. Điều này hữu ích cho inventory/reporting chỉ cần metadata.

Ví dụ privilege view (cần xác nhận tên format/repository trong instance):

~~~text
nx-repository-view-maven2-maven-public-read
nx-repository-view-maven2-payments-releases-add
nx-repository-view-maven2-payments-snapshots-add
nx-repository-view-docker-docker-team-a-read
~~~

### 4.2. Thiết kế role theo job

**Role read-only**

~~~text
role-payments-read
  - read: maven-public
  - read: npm-team-a
  - read: nuget-group
~~~

**Role publisher**

~~~text
role-payments-publish
  - add: payments-releases
  - read: payments-releases (nếu cần verify)
~~~

**Role snapshot publisher**

~~~text
role-payments-snapshot
  - add: payments-snapshots
  - read: payments-snapshots (nếu cần verify)
~~~

**Role metadata auditor**

~~~text
role-nexus-audit-read
  - nx-search-read
  - browse: repositories được duyệt
~~~

Đây là mô hình quyền minh họa, không phải cú pháp để paste nguyên vào role editor. Khi tạo role, chọn privilege đúng format, repository và action từ giao diện/API của phiên bản đang chạy.

### 4.3. Không cấp wildcard để “làm cho pipeline chạy”

Các privilege rộng như read trên mọi repository, wildcard add, repository admin hoặc nx-admin có thể khiến một token bị lộ gây ảnh hưởng toàn bộ instance. Nếu pipeline bị 403:

1. Xác định endpoint mà client thực sự gọi.
2. Xác định action (read, add, browse, search).
3. Xác định repository/format cụ thể.
4. Cấp privilege hẹp đúng use case.
5. Kiểm thử lại cả request được phép và request phải bị từ chối.

Không giải quyết lỗi permission bằng cách gán administrator role nếu chưa hiểu nguyên nhân.

### 4.4. Group repository cũng là ranh giới quyền

Nếu một service identity có read trên group, nội dung của member có thể được đọc **qua group endpoint**, bao gồm member lồng nhau theo cơ chế group. Quyền group không tự cấp quyền gọi direct URL của member, nhưng private member đặt trong group được đọc rộng có thể xuất hiện qua group.

Vì vậy không đưa private repository vào group public/team-wide nếu các team đó không được phép xem nội dung; tách group theo team/environment/data classification; duyệt nested group trước khi gán read; kiểm thử cả group URL lẫn member URL.

Nguồn: [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html), [Privileges](https://help.sonatype.com/en/privileges.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 5. Chọn loại credential: service account token hay user token?

### 5.1. Nexus service account token

Service account token là credential có tên, gắn với một Nexus role, được thiết kế cho application, automation và CI/CD mà không cần dùng credential của một cá nhân. Sonatype đánh dấu tính năng này **mới từ Nexus Repository 3.97.0** và chỉ có trên các edition/deployment được hỗ trợ.

Đặc điểm:

- Mỗi token có tên và role được gán.
- Có thể đặt expiration date hoặc chọn Never.
- Token được hiển thị **một lần** sau khi tạo; không thể xem lại giá trị sau khi đóng dialog.
- Token có thể được revoke; sau khi revoke, nó không còn xác thực được.
- Trang quản lý hiển thị tên, role, người tạo, ngày hết hạn và Last Used.
- Audit event được tạo khi token được tạo, revoke hoặc bị dọn bởi expiration cleanup.

Nexus service account token có dạng giá trị bắt đầu bằng sat. Khi dùng Basic auth, username là service account name và password là token; khi format/client hỗ trợ Bearer, gửi token trong Authorization header.

### 5.2. Nexus user token

User token gắn với một user Nexus (local/LDAP tùy cấu hình), thường được dùng thay username/password thông thường trong các client hỗ trợ user-token flow. Credential kế thừa role của user nên quyền có thể rộng hơn dự kiến nếu user đang giữ nhiều role.

User token có thể là lựa chọn tương thích cho client/format cũ, hoặc khi edition/version không có service account token. Nhưng nếu dùng một user chung cho nhiều pipeline, khả năng thu hồi và truy vết vẫn kém hơn identity riêng.

### 5.3. So sánh

| Tiêu chí | Service account token | User token |
|---|---|---|
| Identity | Token có tên gắn role độc lập | Token gắn Nexus user |
| Quyền | Role được chọn cho token | Kế thừa role của user |
| Tên workload | Có thể đặt riêng cho CI/job | Thường là username của user |
| Expiration | Chọn khi tạo theo tùy chọn Nexus | Theo cơ chế user-token của instance |
| Revoke | Revoke đúng token độc lập | Reset/revoke token của user theo phạm vi API/realm |
| Phù hợp | CI/CD, automation, bot | Tương thích client cũ hoặc trường hợp cần user token |
| Điều kiện | Edition/version hỗ trợ, Service Account Realm | User-token support và client tương thích |

**Khuyến nghị:** Nếu Nexus deployment hỗ trợ service account token và client tương thích, ưu tiên tạo token riêng theo workload. Nếu không, dùng một Nexus technical user chuyên biệt có role hẹp và user token riêng; tránh dùng tài khoản cá nhân hay admin.

## 6. Bật và quản lý Service Account Realm

### 6.1. Điều kiện

Trên self-hosted deployment, administrator cần bật **Service Account Realm** trong Security → Realms và đưa vào Active Realms. Theo tài liệu Sonatype, thay đổi này có hiệu lực ngay và không cần restart. Với Nexus Repository Cloud, realm có thể đã active sẵn.

Người quản trị thao tác token cũng cần quyền xem/tạo/quản lý service account tương ứng:

| Privilege | Khả năng |
|---|---|
| nx-sa-viewer | Xem service account và token |
| nx-sa-admin | Tạo, xem và revoke service account token |
| nx-roles-read | Xem danh sách role có thể gán trong luồng tạo token |

Không cấp nx-sa-admin cho pipeline build. Quyền này là quyền quản lý credential, không phải quyền download artifact.

### 6.2. Tạo token trong giao diện

Quy trình khái quát theo Nexus UI:

1. Mở **Settings → Security → Service Account Tokens**.
2. Chọn **Create Token**.
3. Đặt tên token theo workload, ví dụ gh-payments-release.
4. Chọn role hẹp đã được review.
5. Chọn expiration.
6. Ghi mô tả gồm owner/team, pipeline và môi trường.
7. Tạo token.
8. Copy token ngay tại màn hình hiển thị và lưu trực tiếp vào secret manager.
9. Đóng dialog sau khi đã xác nhận token được lưu an toàn.

Giá trị chỉ hiển thị một lần. Nếu thất lạc, phải tạo token mới và xử lý token cũ theo quy trình; không có nút xem lại giá trị.

### 6.3. Quy tắc đặt tên

Sonatype quy định tên service account token tối đa 128 ký tự, dùng chữ cái, chữ số, dấu gạch ngang và underscore. Nên áp dụng thêm quy ước nội bộ:

~~~text
<ci-platform>-<team>-<project>-<purpose>-<environment>

gh-payments-api-read-prod
gitlab-platform-release-staging
jenkins-security-scan-prod
~~~

Tên phải xác định được owner và purpose. Không đưa secret, hostname nhạy cảm hoặc thông tin cá nhân vào tên.

### 6.4. Chọn expiration

UI của Nexus cung cấp các lựa chọn expiration được tài liệu hóa như 30 ngày, 60 ngày, 90 ngày, 1 năm và Never. Hãy chọn thời hạn theo chu kỳ release, mức độ nhạy cảm và khả năng rotate.

| Workload | Thời hạn gợi ý để bắt đầu |
|---|---|
| Pull-only CI chạy thường xuyên | 90 ngày hoặc ngắn hơn theo chính sách |
| Release credential | 30–90 ngày, gắn approval và rotation |
| Thử nghiệm tạm thời | 30 ngày hoặc ngắn hơn |
| Automation ổn định, ít thay đổi | 90 ngày/1 năm nếu quy trình rotation đã có |
| Never expire | Chỉ ngoại lệ được owner/security phê duyệt, có rà soát định kỳ |

Đây là gợi ý thiết kế, không phải expiration mặc định bắt buộc. Tài liệu Sonatype nêu expired-token cleanup task chạy hằng ngày theo mặc định; token Never expire không nằm trong cleanup này.

## 7. Dùng service account token trong client

### 7.1. Basic authentication

Khi client hỗ trợ username/password, cấu hình:

~~~text
Username: <service-account-name>
Password: sat.<token-value>
~~~

HTTP Basic sẽ encode cặp username/password vào Authorization header. Vì header có thể bị lộ qua proxy/debug log, chỉ dùng HTTPS và không in header ra log.

Ví dụ kiểm tra endpoint đọc bằng curl:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT:$NEXUS_SERVICE_TOKEN" \
  https://nexus.example.com/repository/maven-public/
~~~

Đặt NEXUS_SERVICE_ACCOUNT và NEXUS_SERVICE_TOKEN trong secret manager/CI environment. Không viết token literal vào câu lệnh hoặc file source. Với một số format, URL cần thêm path cụ thể để kiểm tra metadata/component.

### 7.2. Bearer authentication

Khi format/client hỗ trợ Bearer:

~~~http
Authorization: Bearer sat.<token-value>
~~~

Ví dụ curl:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $NEXUS_SERVICE_TOKEN" \
  https://nexus.example.com/repository/go-proxy/
~~~

Không tự chọn Bearer chỉ vì một client có cờ token; một số client dùng token theo định dạng riêng hoặc chỉ hỗ trợ Basic. Kiểm tra ma trận service account token theo format, tài liệu client và request thực tế.

### 7.3. Format/client compatibility

Sonatype công bố bảng khả năng sử dụng Basic/Bearer cho standard client tooling. Theo bảng hiện hành:

| Format | Basic | Bearer |
|---|---:|---:|
| Cargo | Có | Có |
| Composer | Có | Có |
| Docker | Có | Không |
| Go | Có | Có |
| Helm | Có | Không |
| Maven | Có | Có |
| npm | Có | Có |
| NuGet | Có | Không |
| PyPI | Có | Không |
| Raw | Có | Có |
| RubyGems | Có | Không |
| Terraform | Không | Có |
| Yum | Có | Không |

Danh sách chỉ trích các format quen thuộc; xem bảng đầy đủ trong tài liệu Sonatype cho các định dạng khác. Hỗ trợ phía Nexus không thay thế bước kiểm tra client: client phải thực sự gửi header/credential theo cách Nexus mong đợi.

**Một số ví dụ đặc thù:**

- Maven/Gradle thường cấu hình user/password trong settings.xml/repository credentials; token service account có thể đặt làm password cho Basic.
- Docker standard CLI dùng Basic credential để đăng nhập registry; registry có thể trả Bearer challenge riêng trong protocol flow. Không nhầm challenge đó với việc tự gửi service account token qua Bearer.
- Terraform/OpenTofu dùng Bearer token trong credentials block, không dùng username/password pair cho service account token.
- Go có thể dùng .netrc/GOAUTH cho Basic hoặc helper command để trả header Bearer, tùy phiên bản Go.
- PyPI/Twine, Helm, NuGet theo bảng chuẩn client dùng Basic; cấu hình đúng file/source credential của client.

Nguồn: [Sonatype – Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

## 8. Thiết kế tài khoản cho pipeline CI/CD

### 8.1. Tách build reader và release publisher

~~~mermaid
flowchart LR
    BUILD["Build job"] -->|"ci-payments-read"| GROUP["maven-public group"]
    GROUP --> CENTRAL["maven-central proxy"]
    GROUP --> INTERNAL["payments-libs hosted"]
    RELEASE["Release job"] -->|"ci-payments-release"| HOSTED["payments-releases hosted"]
    SECRET["CI Secret Manager"] -.-> BUILD
    SECRET -.-> RELEASE
~~~

Build job chỉ cần đọc group. Release job đọc dependency và ghi vào đúng hosted release. Nếu build thường và release dùng chung token có add quyền, một script bị chiếm quyền trong build cũng có thể publish artifact giả mạo.

### 8.2. Ví dụ Maven settings.xml

Ví dụ file settings.xml chỉ chứa placeholder tên biến; pipeline tạo file thực tế từ secret store:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-read</id>
      <username>NEXUS_READ_ACCOUNT_VALUE</username>
      <password>NEXUS_READ_TOKEN_VALUE</password>
    </server>
    <server>
      <id>nexus-publish</id>
      <username>NEXUS_PUBLISH_ACCOUNT_VALUE</username>
      <password>NEXUS_PUBLISH_TOKEN_VALUE</password>
    </server>
  </servers>
</settings>
~~~

Repository/mirror ID trong POM hoặc mirror config phải khớp chính xác server.id. Pipeline thay placeholder trong file tạm bằng secret runtime; không commit file đã render có token. Với service account token dùng Basic, username là account name và password là token bắt đầu bằng sat.

### 8.3. Ví dụ Docker login

Tránh truyền token bằng tham số hiển thị trong shell history. Dùng stdin:

~~~bash
printf '%s' "$NEXUS_SERVICE_TOKEN" |
  docker login nexus.example.com \
    --username "$NEXUS_SERVICE_ACCOUNT" \
    --password-stdin
~~~

Docker login sẽ lưu credential trong Docker config/credential helper của user runner. Với runner dùng lại, cần xóa credential sau job hoặc dùng ephemeral home/credential helper phù hợp. Không upload thư mục .docker vào build artifact.

### 8.4. Ví dụ Terraform

Terraform dùng Bearer token cho service account:

~~~hcl
credentials "nexus.example.com" {
  token = "sat.<token-value>"
}
~~~

Trong pipeline, tạo Terraform CLI config tạm từ secret store hoặc dùng credential helper được hỗ trợ; không commit file .terraformrc có token. Không cấu hình user/password pair cho service account token của Terraform.

### 8.5. GitLab/Jenkins/GitHub Actions

Không phụ thuộc tên nền tảng CI; áp dụng các nguyên tắc:

- Lưu token trong protected/masked secret hoặc credentials vault.
- Chỉ inject token publisher vào protected release job.
- Không cấp token cho pull request từ fork hoặc code chưa tin cậy.
- Giới hạn runner có thể đọc secret; ưu tiên ephemeral runner.
- Chỉ bật environment/release approval cho job ghi production.
- Không cho người không tin cậy thay đổi script có quyền đọc secret production.
- Dọn credential file, Docker config và package manager config sau job.

Nếu CI platform hỗ trợ OIDC/workload identity, có thể dùng để xác thực runner với secret manager mà không lưu cloud credential dài hạn. Tuy nhiên, không mặc định Nexus tự chấp nhận OIDC của CI làm Nexus credential; token Nexus vẫn cần được cấp qua cơ chế được Nexus/edition hỗ trợ.

## 9. Quản lý vòng đời token

### 9.1. Tạo – sử dụng – kiểm tra – thu hồi

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Created
    Created --> Stored
    Stored --> Active
    Active --> Rotating
    Rotating --> Active: Token mới đã kiểm thử
    Active --> Revoked: Workload nghỉ hoặc sự cố
    Rotating --> Revoked: Token cũ
    Active --> Expired: Hết hạn
    Revoked --> [*]
    Expired --> [*]
~~~

Một token chỉ nên active khi workload còn tồn tại, owner chịu trách nhiệm và quyền được rà soát.

### 9.2. Quy trình cấp mới

1. Workload owner gửi mục đích, project, repository cần truy cập, môi trường và thời hạn.
2. Nexus operator kiểm tra role/privilege, group membership và endpoint.
3. Security/owner review nếu token có quyền publish/delete/admin.
4. Tạo token với tên và expiration theo chuẩn.
5. Lưu secret vào đúng project/environment trong secret manager.
6. Thử bằng account đó: read thành công; publish chỉ trong repository đã cấp.
7. Ghi lại token ID/name, owner, role, expiry và vị trí secret (không ghi giá trị token).

### 9.3. Rotation chủ động

Nếu có thể duy trì hai credential trong thời gian chuyển tiếp:

1. Tạo token mới với cùng role hẹp và expiration phù hợp.
2. Cập nhật secret manager.
3. Chạy một pipeline canary/read-only để xác nhận credential mới.
4. Chạy release test có kiểm soát nếu token publish.
5. Thu hồi token cũ.
6. Kiểm tra Last Used và audit event.

Nếu Nexus/format chỉ cho một token cùng loại hoặc rotation có thể ảnh hưởng ngay, lập change window và runbook rollback trước khi revoke.

### 9.4. Revoke khi sự cố

Thu hồi token ngay khi token xuất hiện trong Git/CI log/ticket/chat/artifact, runner bị compromise, owner không còn phụ trách workload, job bị xóa hoặc token có hoạt động bất thường.

Service account token có thể được revoke từ Settings → Security → Service Account Tokens; thao tác này làm token mất hiệu lực xác thực. Xóa secret ở CI mà không revoke trên Nexus chưa đủ.

### 9.5. Token hết hạn và cleanup

Nexus có expiration cleanup task chạy hằng ngày theo mặc định. Token hết hạn sẽ không còn dùng để xác thực; token Never expire không được cleanup tự động. Vì vậy không dựa riêng vào cleanup hằng ngày để xử lý token đã lộ; dùng revoke ngay cho sự cố; rà soát token Never expire định kỳ; theo dõi expiry sắp tới để cập nhật CI secret trước hạn.

## 10. Audit và theo dõi hoạt động

### 10.1. Trường dữ liệu cần theo dõi

Tạo inventory token gồm:

| Trường | Ví dụ |
|---|---|
| Token/service identity | gh-payments-release |
| Owner/team | Payments Platform |
| Purpose | Publish release package |
| Nexus role | role-payments-publish |
| Repository scope | payments-releases |
| Environment | Production |
| CI project/workflow | payments-api / release.yml |
| Created by | Nexus operator |
| Created at | Timestamp |
| Expires | Ngày hết hạn |
| Last used | Theo trang quản lý nếu có |
| Secret location | Secret path/variable name, không phải giá trị |
| Rotation contact | Team/owner chịu trách nhiệm |

Không ghi token value vào inventory, CMDB, ticket hoặc audit note.

### 10.2. Audit event

Sonatype nêu audit event cho service account token khi token được tạo, revoke hoặc xóa bởi expiration cleanup. Audit log là bằng chứng quan trọng sau revoke vì token không còn khả năng xác thực và không thể lấy lại giá trị. Định kỳ đối chiếu sự kiện create/revoke với change ticket và inventory để phát hiện token không có owner hoặc token bị bỏ quên.

### 10.3. Last Used không thay thế access review

Last Used giúp nhận biết token có hoạt động gần đây, nhưng không chứng minh mọi request của token đều hợp lệ; không cho biết token chỉ truy cập đúng namespace nếu log không ghi chi tiết request; một token không được dùng trong thời gian ngắn có thể thuộc workload theo lịch tháng/quý.

Kết hợp token inventory, CI run history, Nexus request/audit log, permission review và lịch release để quyết định giữ, hạ quyền hay revoke.

## 11. Quản lý token bằng REST API

Tùy Nexus version/edition, service account token có REST API riêng. Tài liệu hiện hành công bố các route dưới /v1/security/service-account-tokens:

| Method | Path | Permission API |
|---|---|---|
| GET | /v1/security/service-account-tokens | nexus:service-accounts:read |
| POST | /v1/security/service-account-tokens | nexus:service-accounts:create |
| DELETE | /v1/security/service-account-tokens/{id} | nexus:service-accounts:delete |

Tên permission API không nhất thiết là tên privilege UI; dùng đúng OpenAPI/API Reference của Nexus đang chạy để xem payload, authentication và field.

### 11.1. Liệt kê token

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_TOKEN" \
  https://nexus.example.com/v1/security/service-account-tokens
~~~

Đây là ví dụ minh họa; tài khoản gọi API cần quyền quản lý service account/token phù hợp. Hạn chế output vì response có thể chứa metadata nhạy cảm về identity/role. Không export token secret (giá trị token không thể đọc lại).

### 11.2. Tạo và revoke qua API

Trước khi tự động hóa POST/DELETE:

1. Đọc OpenAPI của đúng version/edition.
2. Xác nhận payload fields, enum expiration và role ID/name.
3. Thử tạo token lab trong staging.
4. Đảm bảo response token chỉ được ghi vào secret manager, không log.
5. Revoke bằng ID đúng; xác minh request tiếp theo bị 401.

Không tự suy ra request body từ tên route. Sai payload hoặc nhầm token ID có thể gây tạo credential không đúng hoặc thu hồi nhầm workload.

### 11.3. Phân quyền quản trị API

Tài khoản tạo/revoke token là danh tính quản trị credential. Tách nó khỏi các identity build/read/publish; build pipeline không cần quyền tạo token hoặc gọi API quản lý token.

Nguồn: [Sonatype – Service Account Tokens REST API](https://help.sonatype.com/en/service-account-tokens-905815.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

## 12. Các lỗi thiết kế thường gặp

| Cách làm sai | Rủi ro | Cách thiết kế lại |
|---|---|---|
| Dùng admin cho mọi pipeline | Token bị lộ có thể quản trị/xóa/sửa toàn Nexus | Role riêng theo job và repository |
| Một token dùng cho dev, staging và prod | Khó revoke riêng; quyền và log bị trộn | Tách token theo environment |
| Dùng một tài khoản cá nhân làm CI identity | Phụ thuộc nhân sự, quyền cá nhân có thể rộng | Service account/user chuyên biệt |
| Cấp wildcard read/write để chữa 403 | Mở rộng quyền ngoài mục tiêu | Kiểm tra endpoint/action rồi cấp privilege hẹp |
| Dùng cùng token read và publish | Build job có thể phát hành package giả mạo | Tách reader và publisher |
| Không đặt expiry | Token bị bỏ quên lâu dài | Expiry ngắn hợp lý, rotation có lịch |
| Chỉ xóa secret trong CI khi token lộ | Token vẫn hợp lệ ở Nexus | Revoke server-side và kiểm tra audit |
| Ghi token trong npmrc, settings.xml, docker config đã commit | Credential nằm trong Git history/fork | Secret manager + file tạm |
| Dùng token Basic như Bearer hoặc ngược lại | Client 401 dù token đúng | Theo format/client compatibility |
| Dùng chung account để tạo token và build | Build job có quyền quản lý credential | Tách admin workflow |
| Đưa private member vào group công khai | User group có thể đọc package riêng tư qua group | Tách group theo ranh giới dữ liệu |
| Không kiểm tra owner/Last Used | Credential orphan tồn tại lâu dài | Inventory và access review định kỳ |

## 13. Runbook xử lý token bị lộ

### 13.1. Phản ứng ban đầu

1. Xác định token name, workload, owner, role và repository scope. Không copy giá trị token vào ticket.
2. Revoke token tại Nexus càng sớm càng tốt.
3. Khóa/thu hồi bản secret tương ứng ở CI secret manager.
4. Xác định thời điểm đầu tiên token có thể bị lộ và các job đã chạy sau thời điểm đó.
5. Kiểm tra Nexus audit/request log, CI logs, Git history, artifact, cache và runner.

### 13.2. Đánh giá tác động

| Câu hỏi | Bằng chứng cần thu thập |
|---|---|
| Token có quyền gì? | Role snapshot/privileges tại thời điểm lộ |
| Token có truy cập repository nào? | Request logs, repository names và timestamp |
| Có publish package/image mới không? | Component created/modified, version/tag/digest |
| Có xóa/thay artifact không? | Audit event và repository operation logs |
| Có lộ package private không? | Group membership, request history, account scope |
| Secret có nằm trong Git/log/cache không? | Commit, pipeline artifact, runner filesystem |
| Có credential upstream bên trong artifact không? | Scan package/image và secret scanning |

Nếu token chỉ có read, nguy cơ chính là truy cập trái phép vào artifact/metadata. Nếu có add/edit/delete hoặc repository admin, phải đánh giá khả năng supply-chain tampering và thay thế package.

### 13.3. Khôi phục

1. Sửa nguyên nhân khiến token bị lộ (log masking, file permission, runner trust, commit).
2. Tạo token mới với role tối thiểu và expiry.
3. Cập nhật secret trong protected environment.
4. Chạy canary read/publish theo quy trình release.
5. Kiểm tra artifact mới bằng checksum/digest và provenance khi có.
6. Kiểm tra các pipeline liên quan không còn sử dụng token cũ.
7. Cập nhật inventory, audit note và post-incident action.

### 13.4. Kiểm thử thu hồi

Với một token lab, sau khi revoke:

- Request trước revoke phải thành công với quyền phù hợp.
- Revoke token trên Nexus.
- Request tiếp theo bằng token cũ phải nhận 401 Unauthorized.
- Token mới (nếu đã cấp) phải hoạt động theo role mới.
- Build/read token không được phép publish vào hosted.

Không thử revoke token production đang phục vụ pipeline nếu chưa có change/incident procedure phù hợp.

## 14. Lab: thiết kế reader và publisher cho một project

### Điều kiện

- Có Nexus staging hoặc môi trường lab được phê duyệt.
- Có hosted và group repository thử nghiệm.
- Có quyền quản trị tạo role/service account token.
- Có CI secret store hoặc môi trường shell có kiểm soát.
- Không dùng package/image nhạy cảm hoặc tài khoản admin cho request thử.

### Bước 1 — Xác định workload

Project payments-api có hai workload:

| Job | Nhu cầu |
|---|---|
| Pull request/build | Restore package từ maven-public |
| Release tag | Restore package và publish vào payments-releases |

### Bước 2 — Tạo role

Tạo role-payments-read có read trên group cần dùng. Tạo role-payments-publish có read group và add hosted release nếu release job cần restore dependency trước publish.

Không gán nx-admin, wildcard add hoặc delete.

### Bước 3 — Tạo token riêng

| Name | Role | Expiration | Secret |
|---|---|---|---|
| ci-payments-read | role-payments-read | 90 ngày | NEXUS_PAYMENTS_READ_TOKEN |
| ci-payments-release | role-payments-publish | 60 ngày | NEXUS_PAYMENTS_RELEASE_TOKEN |

Copy giá trị token một lần vào secret store. Không lưu token trong Markdown, ticket hoặc file source.

### Bước 4 — Kiểm thử âm tính/dương tính

| Kiểm thử | Read token | Release token |
|---|---|---|
| GET group artifact | Cho phép | Cho phép |
| GET direct hosted nếu không có direct read | Không mặc định cho phép | Theo role được gán |
| Publish hosted release | Từ chối | Cho phép |
| Delete artifact | Từ chối | Từ chối |
| Sửa repository/group config | Từ chối | Từ chối |

Kết quả phụ thuộc đúng endpoint, repository/format và các role khác của account. Kiểm tra effective privileges, anonymous access và group membership để tránh kết quả giả do quyền được cấp ở nơi khác.

### Bước 5 — Đưa vào pipeline

Build job chỉ nhận NEXUS_PAYMENTS_READ_TOKEN. Release job chỉ nhận token release ở protected tag/environment. Cả hai lấy credential từ secret store tại runtime và cleanup config file sau job.

### Bước 6 — Rotate/revoke

Tạo token mới, cập nhật secret, chạy canary, revoke token cũ. Dùng credential cũ thử request để xác nhận 401; ghi lại expiry, last-used và owner.

### Mẫu biên bản nghiệm thu

| Trường | Giá trị |
|---|---|
| Project/team | |
| Workload/CI project | |
| Nexus URL và version/edition | |
| Token name | |
| Role/privileges | |
| Repository scope | |
| Auth method/client | |
| Expiration | |
| Secret manager path | |
| Positive tests | |
| Negative tests | |
| Rotation/revoke test | |
| Owner/review date | |

Không ghi token value vào biên bản.

## 15. Checklist vận hành

### Danh tính

- [ ] Mỗi pipeline/workload có identity riêng theo ranh giới tin cậy.
- [ ] Không dùng admin hoặc tài khoản cá nhân cho CI.
- [ ] Tách OS account chạy Nexus khỏi repository service identity.
- [ ] Có owner/team, project, purpose và environment rõ ràng cho từng token.

### Quyền

- [ ] Role chỉ chứa privilege cần thiết theo format/repository/action.
- [ ] Reader không có add/edit/delete.
- [ ] Publisher chỉ ghi vào hosted target đã duyệt.
- [ ] Token manager/admin không được gắn vào build job.
- [ ] Group và nested member không làm lộ private repository.
- [ ] Đã kiểm tra toàn bộ role cộng dồn, wildcard privilege và anonymous access.

### Credential

- [ ] Service Account Realm được bật nếu dùng Nexus service account token.
- [ ] Edition/version hỗ trợ và client có đúng Basic/Bearer behavior.
- [ ] Token value chỉ được copy một lần vào secret manager.
- [ ] Token có expiration phù hợp; Never expire có phê duyệt ngoại lệ.
- [ ] Không commit token/config đã render; không log Authorization header.
- [ ] Token cũ được revoke server-side khi rotation/incident.

### Audit và phục hồi

- [ ] Có inventory token với owner, role, expiry, Last Used và secret path.
- [ ] Audit event create/revoke/expiration cleanup được theo dõi.
- [ ] Có lịch access review và kiểm tra token không còn owner/workload.
- [ ] Đã kiểm thử dương tính/âm tính cho reader và publisher.
- [ ] Có runbook revoke, rotate, khôi phục và đánh giá artifact bị ảnh hưởng.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao tài khoản hệ điều hành chạy Nexus không nên được dùng làm credential cho Maven/npm/Docker client?

*Gợi ý:* OS account quản lý process và filesystem; client repository cần identity Nexus có role theo repository/action.

**Câu 2.** Một build job chỉ chạy package và tải dependency có cần quyền add vào hosted release không?

*Gợi ý:* Không. Build reader chỉ cần read trên group/repository được duyệt; publish là trách nhiệm của release job.

**Câu 3.** Một service account token có role read-only nhưng vẫn nhận 403 khi tải package. Cần kiểm tra gì trước khi gán admin?

*Gợi ý:* Endpoint/format, repository scope, auth method, group membership, anonymous/role và privilege thực tế.

**Câu 4.** Sau khi xóa token khỏi CI secret store, token cũ có còn dùng được không?

*Gợi ý:* Có thể còn. Phải revoke token tại Nexus để chặn xác thực server-side.

**Câu 5.** Vì sao một token cho cả staging và production gây khó khăn?

*Gợi ý:* Không thể thu hồi hoặc giới hạn một môi trường độc lập; sự cố staging có thể ảnh hưởng production.

**Câu 6.** Khi nào cần Basic, khi nào cần Bearer cho service account token?

*Gợi ý:* Theo compatibility matrix của Sonatype và khả năng của client/format; không chọn theo phỏng đoán.

### Ghi nhớ cuối bài

Tài khoản riêng cho máy build và tự động hóa phải đại diện cho **một workload rõ ràng**, có owner, role hẹp, repository scope và thời hạn credential. Tách build reader khỏi release publisher; tách token manager khỏi pipeline; lưu token trong secret manager và chỉ inject khi job cần. Với Nexus service account token, bật realm đúng điều kiện, chọn Basic/Bearer theo format/client, copy token một lần, theo dõi audit/Last Used và revoke ngay khi không còn cần hoặc nghi ngờ lộ. Một hệ thống an toàn phải kiểm tra cả thao tác được phép lẫn thao tác bị từ chối.

## 17. Tài liệu tham khảo

1. [Sonatype – Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): tạo, expiration, xác thực Basic/Bearer, revoke và audit.
2. [Sonatype – Service Account Tokens REST API](https://help.sonatype.com/en/service-account-tokens-905815.html): endpoint quản lý token và permissions.
3. [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html): least privilege, role, permission và access review.
4. [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html): repository read/browse/add/edit/delete và role assignment.
5. [Sonatype – Roles](https://help.sonatype.com/en/roles.html): gộp privilege và gán role.
6. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group và quyền qua group.
7. [Sonatype – Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html): bảo vệ instance và OS service account.
8. [Sonatype – User Tokens](https://help.sonatype.com/en/user-tokens.html): user token và reset/revocation.
9. [Sonatype Support – Troubleshooting service account token role options](https://support.sonatype.com/hc/en-us/articles/57178295528979-Troubleshooting-service-account-token-role-options-in-Nexus-Repository): lưu ý UI role list ở một số phiên bản/LDAP.
