# Luân chuyển credential và kiểm tra tác động đến các tính năng phụ thuộc

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Tích hợp SCM  
> **Mục tiêu:** Vận hành tích hợp Backstage với GitHub, GitLab, Bitbucket và các hệ thống quản lý mã nguồn; xây dựng quy trình luân chuyển credential có kiểm soát, xác minh các tính năng phụ thuộc và hạn chế gián đoạn cho Software Catalog, Software Templates, TechDocs và plugin DevOps.

## 1. Vì sao cần luân chuyển credential có kế hoạch?

Backstage cần truy cập SCM để đọc file metadata, duyệt repository, đồng bộ User/Group, tạo repository mới, mở pull request và lấy source code để xây dựng TechDocs. Những thao tác này có thể sử dụng nhiều loại credential khác nhau: Personal Access Token (PAT), GitHub App private key, OAuth client secret, GitLab token, Bitbucket API token, webhook secret hoặc token do người dùng cấp qua luồng đăng nhập.

Credential có thể hết hạn, bị thu hồi, thay đổi quyền, bị lộ hoặc cần thay theo chính sách bảo mật. Khi thay credential mà không biết các tính năng đang sử dụng nó, portal có thể mất khả năng đọc repository, Catalog ngừng cập nhật, template không tạo được project, TechDocs không build được hoặc webhook không còn xác thực được.

Luân chuyển credential vì vậy cần trả lời bốn câu hỏi:

1. **Credential nào** sắp hết hạn, bị thay thế hoặc cần thu hồi?
2. **Ai và thành phần nào** đang sử dụng credential đó?
3. **Thay đổi ở đâu** để backend nhận được credential mới?
4. **Làm sao xác minh** mọi tính năng phụ thuộc vẫn hoạt động trước khi thu hồi credential cũ?

Không phải mọi credential SCM đều có cùng vòng đời. Token tĩnh, GitHub App private key, OAuth client secret, token người dùng và webhook secret cần quy trình chuyển đổi khác nhau.

## 2. Phân loại credential trong tích hợp SCM

Trước khi rotation, cần phân biệt credential theo mục đích. Tên biến môi trường không đủ để xác định credential được dùng ở đâu; phải xem cấu hình và consumer của nó.

| Loại credential | Mục đích | Nơi thường được cấu hình | Vòng đời |
| --- | --- | --- | --- |
| SCM integration token | Backend đọc hoặc ghi repository, tùy scope | integrations trong app-config | Token tĩnh; thay giá trị và nạp lại backend |
| GitHub App private key | Ký JWT để lấy installation token | GitHub App integration | Key dài hạn; có thể tạo key mới rồi chuyển đổi trước khi thu hồi key cũ |
| GitHub App ID / Client ID | Định danh ứng dụng | GitHub App integration | Thường ổn định; thay khi chuyển App hoặc môi trường |
| GitHub App Client Secret | OAuth flow của App | GitHub App integration hoặc auth provider tùy luồng | Có thể rotate độc lập với private key |
| OAuth client secret | Backend xác thực với OAuth provider | auth.providers trong app-config | Dùng cho luồng đăng nhập; không phải token đọc repository |
| SCM user token | Hành động SCM thay mặt người dùng | ScmAuthApi / auth provider | Gắn với người dùng, consent và session |
| Webhook secret | Xác minh chữ ký webhook từ SCM | events.modules hoặc webhook receiver | Phải phối hợp thay đổi ở SCM và receiver |
| CI/CD deploy token | Pipeline hoặc plugin gọi SCM/CI | Secret manager / runtime config | Theo workload và scope riêng |

### 2.1. Phân biệt integration token và OAuth sign-in secret

Một ứng dụng Backstage có thể có cả hai cấu hình sau:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}
~~~

Hai credential có mục đích khác nhau:

- AUTH_GITHUB_CLIENT_ID và AUTH_GITHUB_CLIENT_SECRET phục vụ luồng xác thực người dùng qua GitHub OAuth provider.
- GITHUB_INTEGRATION_TOKEN phục vụ backend tích hợp GitHub, ví dụ đọc file hoặc truy cập API theo cấu hình integration.

Thay PAT integration không tự động thay OAuth client secret. Ngược lại, rotate OAuth client secret không làm token integration mới xuất hiện. Nếu dùng chung tên biến hoặc một credential cho nhiều luồng, việc điều tra sự cố và rotation sẽ khó hơn.

### 2.2. Phân biệt credential máy chủ và credential người dùng

Backstage có thể dùng credential tích hợp phía backend hoặc yêu cầu người dùng cấp credential riêng cho một thao tác SCM.

- **Server-side integration credential:** thuộc workload Backstage, thường được lưu trong secret manager hoặc runtime environment.
- **User-provided SCM credential:** được cấp trong luồng xác thực người dùng và dùng thay mặt người đó cho các thao tác được hỗ trợ.
- **Backstage identity token:** xác định người dùng khi gọi API nội bộ của Backstage; không phải GitHub PAT hay GitLab token.

Một lần rotation PAT máy chủ không làm mới token OAuth của từng người dùng. Tương tự, user đăng nhập lại không thay thế được GitHub App private key mà backend đang dùng.

## 3. Những tính năng Backstage có thể phụ thuộc credential SCM

Cấu hình integration ở root của app-config thường được nhiều core feature và plugin sử dụng. Vì thế một thay đổi credential có thể ảnh hưởng rộng hơn tính năng mà người vận hành đang nghĩ tới.

~~~mermaid
flowchart TD
  SCM["GitHub / GitLab / Bitbucket"]
  Cred["SCM credential<br/>token / App / OAuth"]
  Integration["Backstage SCM Integration"]
  Catalog["Software Catalog<br/>locations, discovery"]
  Import["Catalog Import"]
  Scaffold["Software Templates<br/>fetch / publish actions"]
  Docs["TechDocs<br/>source read / build"]
  Plugins["Custom plugins<br/>URL Reader / API clients"]
  Events["Webhook Events<br/>push / repository"]

  SCM --> Cred
  Cred --> Integration
  Integration --> Catalog
  Integration --> Import
  Integration --> Scaffold
  Integration --> Docs
  Integration --> Plugins
  SCM --> Events
~~~

Bản đồ tác động cần được kiểm tra theo cấu hình thật của từng tổ chức:

| Tính năng | Hoạt động SCM thường dùng | Dấu hiệu khi credential lỗi |
| --- | --- | --- |
| Catalog locations | Đọc catalog-info.yaml và các file được tham chiếu trong repository | Entity không refresh, processing error hoặc không đọc được URL |
| GitHub discovery provider | Duyệt organization/repository và tìm descriptor theo path | Repository/entity mới không được phát hiện; sync lỗi |
| Organization provider | Đọc user, group và membership từ tổ chức | Danh tính hoặc membership không được cập nhật |
| Catalog Import | Tìm repository, đọc descriptor và đăng ký location | Không thể tìm repository, preview hoặc import |
| Software Templates | Đọc skeleton và publish repository/PR | Fetch thất bại, create repository hoặc push/PR bị từ chối |
| TechDocs | Đọc source trong SCM để build/publish tài liệu | Build không lấy được docs, tài liệu mới không được cập nhật |
| Custom plugin / URL Reader | Đọc file hoặc tree từ repository | Plugin trả lỗi khi truy cập private repository |
| SCM auth UI | Lấy token người dùng qua OAuth/ScmAuthApi | Người dùng không thể cấp quyền hoặc thao tác thay mặt họ |
| Webhook Events | Xác minh và nhận push/repository event | Event bị từ chối hoặc Catalog không nhận cập nhật theo event |

Không phải mọi tính năng đều dùng cùng một token. Một plugin có thể dùng integration token; plugin khác dùng user OAuth; provider có thể dùng GitHub App. Khi lập inventory, phải xác định consumer thực tế thay vì suy luận từ tên sản phẩm.

## 4. Inventory trước khi rotation

Không bắt đầu bằng việc sửa secret. Hãy lập danh sách credential và dependency trước.

### 4.1. Mẫu inventory

| Trường cần ghi | Ví dụ |
| --- | --- |
| Credential ID | github-catalog-read-prod |
| SCM host | github.com |
| Loại credential | GitHub App / PAT / OAuth / webhook secret |
| Secret source | Vault path hoặc tên secret CI/CD |
| Biến cấu hình | GITHUB_CATALOG_TOKEN |
| Owner | Platform Engineering |
| Scope/permission | Read repository contents |
| Consumer | Catalog, URL Reader, TechDocs |
| Environment | production |
| Expiration / rotation date | Ngày theo dõi từ secret manager/provider |
| Last verified | Thời điểm kiểm thử gần nhất |
| Rollback credential | Credential cũ còn hiệu lực trong cửa sổ chuyển đổi |
| Rotation status | planned / prepared / deployed / verified / revoked |

Không ghi giá trị secret vào inventory. Chỉ lưu ID, vị trí tham chiếu, owner và metadata phục vụ quản trị.

### 4.2. Tìm consumer của credential

Kiểm tra các khu vực cấu hình và mã nguồn liên quan:

- integrations.github, integrations.gitlab, integrations.bitbucketCloud hoặc integrations.bitbucketServer;
- auth.providers.github/gitlab/bitbucket nếu có đăng nhập qua SCM;
- events.modules.github hoặc cấu hình webhook receiver;
- scaffolder và các publish/fetch actions;
- Catalog provider/discovery;
- TechDocs builder/publisher;
- biến môi trường và secret reference trong CI/CD;
- custom plugin gọi URL Reader, SCM API hoặc API client riêng.

Tìm biến cấu hình trong repository bằng công cụ tìm kiếm mã nguồn, nhưng đừng in giá trị secret ra terminal hoặc log. Chỉ cần ghi tên biến, file cấu hình tham chiếu và consumer.

### 4.3. Xác định phạm vi quyền hiện tại

Một credential đọc repository không nhất thiết đủ quyền tạo repository hoặc ghi workflow. Hãy lập bảng quyền theo tác vụ:

| Tác vụ | Quyền cần đánh giá |
| --- | --- |
| Đọc catalog-info.yaml từ private repository | Read contents/repository |
| Khám phá repository trong organization | Read organization/repository metadata |
| Đồng bộ User/Group | Read organization members và profile theo provider |
| Tạo repository từ template | Create repository và write contents |
| Tạo pull request | Pull request write |
| Ghi workflow GitHub Actions | Workflows write khi template tạo workflow |
| Đọc source TechDocs | Read repository contents |
| Nhận webhook | Secret dùng xác minh chữ ký và cấu hình event subscription |

Không cấp quyền write cho một token chỉ dùng đọc Catalog. Nếu một token đang phục vụ nhiều consumer với quyền khác nhau, cân nhắc tách credential theo plugin hoặc workload trước khi rotation.

## 5. Cấu hình SCM integration theo provider

### 5.1. GitHub với Personal Access Token

Ví dụ cấu hình token đọc GitHub:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}
~~~

Với GitHub Enterprise, có thể cần apiBaseUrl và rawBaseUrl phù hợp:

~~~yaml
integrations:
  github:
    - host: ghe.example.internal
      apiBaseUrl: https://ghe.example.internal/api/v3
      rawBaseUrl: https://ghe.example.internal/raw
      token: ${GHE_INTEGRATION_TOKEN}
~~~

PAT có thể dễ triển khai trong lab, nhưng cần scope tối thiểu, thời hạn rõ ràng, owner và quy trình rotation. Scope cần dựa trên tính năng sử dụng. Ví dụ đọc component, đọc organization data và publish template có yêu cầu khác nhau.

Khi dùng fine-grained PAT, hãy kiểm tra repository access, organization approval và permission cụ thể theo thao tác. Không áp dụng máy móc tên scope của classic PAT cho fine-grained PAT.

### 5.2. GitHub App

Với GitHub organization, GitHub App thường phù hợp cho tích hợp máy chủ vì quyền được cấp theo App installation và có mô hình authorization rõ hơn. Backstage có thể dùng App credentials làm dữ liệu đầu vào cho credential provider.

Ví dụ cấu hình integration:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: ${GITHUB_APP_ID}
          clientId: ${GITHUB_APP_CLIENT_ID}
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
          privateKey: ${GITHUB_APP_PRIVATE_KEY}
          webhookSecret: ${GITHUB_APP_WEBHOOK_SECRET}
~~~

Một GitHub App có thể dùng private key để ký JWT và lấy installation access token. Installation token có thời hạn ngắn; credential provider chịu trách nhiệm lấy, cache và làm mới token theo vòng đời của nó.

Phân biệt:

- App ID nhận diện GitHub App.
- Client ID/Client Secret phục vụ OAuth flow của App.
- Private key dùng ký JWT để lấy installation token.
- Installation token là credential truy cập repository được cấp theo installation và quyền App.
- Webhook secret dùng xác minh payload webhook.

Thay private key không đồng nghĩa thay webhook secret. Thay webhook secret không tự thay installation token. Hãy quản lý chúng như các credential riêng.

### 5.3. GitLab

Ví dụ integration:

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_INTEGRATION_TOKEN}
~~~

Với self-managed GitLab, cần khai báo host và API base URL theo instance thực tế.

Token GitLab cần scope phù hợp. Tài liệu integration của Backstage nêu các scope cần thiết tùy luồng; một số trường hợp sử dụng api, read_repository và write_repository. Hãy xác định quyền tối thiểu dựa trên thao tác Catalog, discovery và Scaffolder mà tổ chức bật.

### 5.4. Bitbucket Cloud

Ví dụ sử dụng API token:

~~~yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_API_TOKEN}
~~~

Tài liệu Backstage hiện hành khuyến nghị API token cho cấu hình Bitbucket Cloud. App Password là cơ chế cũ; các bản phát hành Backstage gần đây đã chuyển hỗ trợ theo lộ trình ngừng App Password. Khi rotation hoặc nâng cấp, kiểm tra phiên bản package integration và ưu tiên API token hoặc OAuth client credentials phù hợp.

Không nhầm API token của Bitbucket Cloud với Atlassian Account API key; hai loại credential không thay thế nhau trong integration này.

## 6. Luân chuyển PAT/token tĩnh theo mô hình overlap

Đây là quy trình phổ biến khi thay GitHub PAT hoặc GitLab/Bitbucket token.

### 6.1. Chuẩn bị credential mới

1. Xác định owner và scope của token hiện tại.
2. Tạo token mới với đúng host, repository access và quyền cần thiết.
3. Đặt expiration theo chính sách của tổ chức.
4. Lưu token mới vào secret manager hoặc secret store của CI/CD.
5. Giữ token cũ còn hiệu lực trong thời gian kiểm tra nếu không có dấu hiệu bị lộ.
6. Ghi lại fingerprint/identifier không nhạy cảm nếu nhà cung cấp hỗ trợ; không ghi token nguyên văn.

### 6.2. Chuyển cấu hình

Cấu hình trong repository nên giữ placeholder:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}
~~~

Cập nhật giá trị của secret GITHUB_INTEGRATION_TOKEN trong môi trường chạy. Nếu dùng secret manager, thay version hoặc alias được workload tham chiếu. Nếu dùng CI/CD protected variable, cập nhật đúng environment và phạm vi job.

Không sửa app-config thành chuỗi token thật rồi commit. Không đưa token vào frontend bundle, template parameters, task output hoặc log.

### 6.3. Nạp lại backend

Credential cấu hình tĩnh được đọc khi backend khởi động. Sau khi secret thay đổi ở môi trường bên ngoài, cần restart/redeploy backend để tiến trình nhận giá trị mới, trừ khi ứng dụng có cơ chế reload riêng đã được xác minh.

Với hệ thống nhiều replica:

1. Cập nhật secret ở nguồn quản lý.
2. Triển khai rolling restart hoặc rollout theo cơ chế của nền tảng.
3. Theo dõi từng replica đã nhận version mới.
4. Xác nhận health/readiness và log tích hợp.
5. Kiểm tra request thực tế tới SCM.

Không chỉ restart frontend. Integration credential thường được sử dụng ở backend.

### 6.4. Kiểm tra trước khi thu hồi token cũ

Thực hiện test trên các consumer phụ thuộc:

- Đọc một file trong public repository và một file trong private repository.
- Refresh entity Catalog có source ở Git.
- Chạy discovery hoặc đồng bộ organization nếu được cấu hình.
- Preview và import một repository trong Catalog Import.
- Chạy template thử nghiệm để fetch skeleton và publish vào repository lab.
- Build TechDocs từ repository private.
- Kiểm tra plugin custom đọc file/tree qua URL Reader.
- Theo dõi lỗi 401, 403, 404, 429 và rate limit.
- Xác nhận không có request nào còn sử dụng token cũ nếu provider hỗ trợ audit.

Khi các kiểm tra quan trọng đều PASS và log không còn dấu hiệu dùng credential cũ, thu hồi token cũ. Nếu credential cũ bị lộ, ưu tiên revoke theo quy trình incident response và rút ngắn hoặc bỏ qua overlap; phải đánh giá khả năng gián đoạn trong lúc xử lý sự cố.

## 7. Luân chuyển GitHub App private key

GitHub App dùng private key dài hạn để tạo JWT và lấy installation token ngắn hạn. Việc đổi private key cần có bước chuyển tiếp rõ ràng.

~~~mermaid
sequenceDiagram
  participant Ops as Operator
  participant GH as GitHub App
  participant Secret as Secret Manager
  participant BS as Backstage Backend
  participant Repo as GitHub Repository

  Ops->>GH: Tạo private key mới
  GH-->>Ops: Tải key mới
  Ops->>Secret: Lưu key mới dưới version mới
  Ops->>BS: Cập nhật secret reference / rollout
  BS->>GH: Ký JWT bằng key mới
  GH-->>BS: Cấp installation token
  BS->>Repo: Đọc hoặc ghi theo App permission
  Repo-->>BS: Kết quả thành công
  Ops->>GH: Thu hồi private key cũ
~~~

Quy trình đề xuất:

1. Xác định App, organization installation và permission hiện tại.
2. Tạo private key mới trong GitHub App settings.
3. Lưu key mới vào secret manager, giới hạn người có thể đọc.
4. Cập nhật biến hoặc secret reference mà Backstage dùng.
5. Restart/redeploy backend để config mới được nạp.
6. Xác minh backend lấy được installation token và đọc repository được cấp quyền.
7. Kiểm tra các tính năng dùng GitHub App: Catalog discovery, URL Reader, Scaffolder publish và plugin liên quan.
8. Thu hồi private key cũ sau khi đã xác nhận chuyển đổi.

Nếu có nhiều App cho nhiều organization, kiểm tra đúng App được chọn cho URL và organization. Việc có key mới không đảm bảo App đã được cài đặt vào organization hoặc có đủ permission cho repository cần truy cập.

### 7.1. Installation token và private key có vòng đời khác nhau

Installation token được tạo từ App credentials và có thời hạn ngắn. Credential provider có thể cache và làm mới token theo vòng đời token. Người vận hành không nên tự copy installation token ngắn hạn vào app-config như một token tĩnh lâu dài.

Khi private key bị thay đổi, token đã cấp có thể còn hiệu lực tới khi hết hạn hoặc bị thu hồi theo cơ chế của nhà cung cấp. Tuy nhiên, backend cần được cập nhật để những lần cấp token tiếp theo dùng key mới. Không đợi tới lúc token cache hết hạn mới bắt đầu kiểm tra.

### 7.2. Các permission cần rà soát

Nếu App chỉ đọc source, thường chỉ cần quyền đọc contents và metadata tương ứng. Nếu App dùng để publish template, có thể cần quyền write contents, pull requests, administration để tạo repository, workflows nếu ghi GitHub Actions, hoặc các quyền khác tùy action.

Không tăng permission toàn App chỉ để chữa một lỗi 403 chưa được điều tra. Kiểm tra repository installation, organization approval, permission change approval và action thực tế trước.

## 8. Luân chuyển webhook secret

Webhook secret dùng để xác minh request gửi từ SCM tới Backstage Events backend. Nó độc lập với PAT và GitHub App private key.

Ví dụ cấu hình:

~~~yaml
events:
  modules:
    github:
      webhookSecret: ${GITHUB_WEBHOOK_SECRET}
~~~

Nếu secret trong GitHub webhook và secret backend không khớp, chữ ký payload sẽ không được xác minh thành công và event có thể bị từ chối.

Quy trình thay đổi:

1. Xác định webhook endpoint, event types và secret source.
2. Chuẩn bị secret mới.
3. Lên thời điểm chuyển đổi phối hợp giữa cấu hình webhook ở SCM và backend.
4. Cập nhật secret ở hai phía theo cách đồng bộ.
5. Restart/redeploy backend nếu cấu hình được nạp khi khởi động.
6. Gửi test delivery từ SCM và kiểm tra response.
7. Xác nhận push/repository event được nhận và xử lý.
8. Theo dõi delivery thất bại, chữ ký không hợp lệ và backlog event.

Không giả định built-in receiver chấp nhận đồng thời hai webhook secret. Nếu cần overlap, chỉ dùng cơ chế dual-secret khi receiver tùy chỉnh đã được thiết kế, kiểm thử và giới hạn thời gian rõ ràng. Nếu không có cơ chế đó, thực hiện cutover có phối hợp và có phương án khôi phục secret cũ.

Webhook event có thể là đường cập nhật nhanh cho Catalog discovery. Khi webhook lỗi, Catalog có thể vẫn cập nhật qua polling/scheduled refresh nếu provider được cấu hình như vậy, nhưng thời gian đồng bộ sẽ khác. Hãy kiểm tra cả webhook delivery lẫn chu kỳ đồng bộ định kỳ.

## 9. Luân chuyển OAuth client secret và user-provided SCM credential

### 9.1. OAuth client secret của sign-in provider

Ví dụ:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

Credential này phục vụ luồng OAuth đăng nhập. Khi rotate:

1. Tạo hoặc phát hành client secret mới tại OAuth App/provider.
2. Cập nhật secret trong secret manager.
3. Nạp lại auth backend theo quy trình của ứng dụng.
4. Kiểm thử sign-in, callback và sign-in resolver.
5. Xác minh session mới hoạt động.
6. Thu hồi secret cũ theo chính sách provider.

Lưu ý session đã được cấp có thể có vòng đời riêng. Rotation client secret không nhất thiết kết thúc mọi session đang hoạt động. Nếu nghi ngờ session/token người dùng bị xâm nhập, phải có quy trình thu hồi session hoặc token riêng.

### 9.2. SCM user credential và ScmAuthApi

ScmAuthApi cung cấp cách xác thực SCM tổng quát cho các frontend plugin. Nó có thể được sử dụng bởi Catalog Import và Scaffolder để lấy credential của người dùng cho host tương ứng.

Credential này không phải server integration PAT. Khi một người dùng hết quyền hoặc thu hồi consent, các thao tác yêu cầu user credential có thể thất bại dù backend integration vẫn hoạt động.

Nếu bật:

~~~yaml
scaffolder:
  requireScmUserCredentials: true
~~~

Backstage yêu cầu các SCM action được hỗ trợ dùng credential do người dùng đăng nhập cung cấp. Điều này thay đổi dependency của Scaffolder: một số publish/fetch action cần user token thay vì dựa vào integration credential của backend. Các custom action không nhận user token không tự động được bao phủ bởi tùy chọn này.

Sau khi thay đổi OAuth provider hoặc SCM user token flow, kiểm tra:

- Người dùng có thể cấp quyền cho host đúng không?
- ScmAuthApi chọn đúng provider theo URL repository không?
- Token có đủ scope/permission cho thao tác không?
- Token được gửi đúng action và không xuất hiện trong frontend log hoặc task output không?
- Người dùng bị thu hồi consent có nhận được lỗi dễ hiểu không?

## 10. Backstage Connections Service và cấu hình tĩnh

Các ứng dụng sử dụng Connections Service có thể khai báo connection theo host và auth method, ví dụ:

~~~yaml
connections:
  - type: github
    title: GitHub production
    host: github.com
    auth:
      - method: token
        title: Catalog read token
        token: ${GITHUB_CATALOG_TOKEN}
        match:
          plugins:
            - catalog
~~~

Connections Service hỗ trợ chọn connection theo host và giới hạn credential theo plugin thông qua match.plugins. Ví dụ Catalog có thể chỉ nhìn thấy read-only token, trong khi Scaffolder dùng credential khác.

Cần lưu ý:

- Connections Service quản lý cấu hình tĩnh và chọn credential phù hợp.
- Nó không tự xác thực token có hết hạn hay không.
- Nó không tự đổi token tĩnh khi secret bên ngoài thay đổi.
- Nó không tự refresh/caching dynamic credential.
- Nếu token được thay ở environment hoặc secret manager, backend đang chạy cần được restart để nạp giá trị mới.
- Với GitHub App, cấu hình App là dữ liệu bootstrap; credential provider chuyên biệt mới lấy/cached/refresh installation token.

Connections framework được tài liệu Backstage đánh dấu experimental ở thời điểm biên soạn bài. Kiểm tra phiên bản dự án và hướng dẫn tương ứng trước khi chuyển từ integrations legacy sang Connections Service. Không khai báo đồng thời hai cấu hình cho cùng provider rồi giả định chúng được merge theo từng host; quy tắc precedence phụ thuộc loại cấu hình và phiên bản framework.

## 11. Kiểm tra tác động sau rotation theo tính năng

Không nên chỉ kiểm tra một request API thành công rồi kết luận toàn bộ tích hợp đã hoạt động. Hãy kiểm tra từng consumer theo bảng.

| Nhóm kiểm thử | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| SCM URL Reader | Đọc README hoặc catalog-info.yaml trong private repo | Backend đọc được nội dung |
| Catalog locations | Refresh entity lấy từ SCM | Entity được cập nhật và không có processing error mới |
| Discovery provider | Chạy sync hoặc chờ chu kỳ discovery | Repository mới/được thay đổi vẫn được phát hiện |
| Organization provider | Đồng bộ User/Group/membership | Dữ liệu tổ chức tiếp tục được cập nhật |
| Catalog Import | Tìm repo và preview entity | Người dùng có thể import theo quyền |
| Scaffolder fetch | Lấy skeleton từ repo private | Task fetch thành công |
| Scaffolder publish | Tạo repo hoặc pull request trong lab | Repository/PR được tạo theo quyền đã cấp |
| TechDocs | Build docs từ repo private | Source được đọc và artifact được publish |
| Webhook | Gửi push/repository test delivery | Receiver xác minh và xử lý event |
| SCM user auth | Người dùng cấp credential và thực hiện thao tác | OAuth/ScmAuthApi trả credential phù hợp |
| Custom plugin | Đọc file/tree hoặc gọi SCM API | Không có 401/403 bất thường |
| Rate limit | Thử tải discovery/đọc nhiều repo | Không phát sinh rate limit bất thường do scope hoặc credential mới |

### 11.1. Phân tích mã lỗi

| Mã/trạng thái | Nguyên nhân thường gặp | Cách điều tra |
| --- | --- | --- |
| 401 Unauthorized | Token sai, hết hạn, bị revoke hoặc sai host | Kiểm tra secret version, credential type và host |
| 403 Forbidden | Token hợp lệ nhưng thiếu scope/permission, App chưa được cài hoặc approval chưa hoàn tất | Kiểm tra scope, repository access, organization policy và App permissions |
| 404 Not Found | Repository/path không tồn tại hoặc provider ẩn tài nguyên mà caller không có quyền | Kiểm tra URL, branch, path và quyền truy cập |
| 429 Too Many Requests | Rate limit hoặc quota của provider | Kiểm tra rate limit headers, cache và số lần discovery/retry |
| Webhook signature invalid | Secret giữa SCM và receiver không khớp | Kiểm tra secret version ở hai phía và payload signature |
| Timeout / network error | DNS, proxy, TLS, firewall hoặc provider gián đoạn | Kiểm tra kết nối từ backend và log mạng |
| Scaffolder action failed | Credential thiếu quyền ghi hoặc action yêu cầu user token | Kiểm tra action, auth mode, scope và task log đã redaction |

Không log Authorization header hoặc token để chẩn đoán. Dùng request ID, provider request ID, tên credential reference, secret version và timestamp để đối chiếu.

## 12. Quy trình rotation tổng thể có rollback

~~~mermaid
flowchart TD
  A["Inventory credential<br/>và consumer"] --> B["Tạo credential mới<br/>scope tối thiểu"]
  B --> C["Lưu secret version mới"]
  C --> D["Cập nhật runtime reference"]
  D --> E["Restart / rollout backend"]
  E --> F["Smoke test từng consumer"]
  F --> G{"Tất cả kiểm tra PASS?"}
  G -->|"Không"| H["Rollback secret reference<br/>và rollout lại"]
  H --> I["Điều tra nguyên nhân<br/>giữ credential cũ"]
  G -->|"Có"| J["Theo dõi log / metrics"]
  J --> K["Thu hồi credential cũ"]
  K --> L["Cập nhật inventory<br/>và bằng chứng rotation"]
~~~

### 12.1. Trước khi thay

- Xác nhận owner, expiry và scope của credential.
- Kiểm tra credential cũ còn hoạt động và chưa bị nghi ngờ lộ.
- Xác định consumer và thời gian ít ảnh hưởng.
- Chuẩn bị secret mới và rollback reference.
- Chuẩn bị test cho Catalog, Scaffolder, TechDocs, webhook và plugin liên quan.

### 12.2. Trong khi thay

- Cập nhật secret manager, không sửa source chứa giá trị bí mật.
- Triển khai backend với version secret mới.
- Kiểm tra từng replica đã nạp đúng version.
- Chạy smoke test ngay sau rollout.
- Theo dõi lỗi provider, Catalog processing, Scaffolder task và TechDocs build.

### 12.3. Khi rollback

Nếu credential mới không hoạt động và credential cũ vẫn an toàn:

1. Khôi phục secret reference về version cũ.
2. Restart/redeploy backend.
3. Xác minh các consumer phục hồi.
4. Giữ credential mới ở trạng thái không sử dụng để điều tra.
5. Kiểm tra lý do thất bại: scope, host, permission, format, App installation hoặc webhook mismatch.

Nếu credential cũ đã bị lộ, không rollback về credential đó chỉ để phục hồi dịch vụ. Hãy dùng credential mới đã được sửa quyền/cấu hình hoặc quy trình khẩn cấp khác; ưu tiên thu hồi credential bị xâm phạm.

### 12.4. Sau khi hoàn tất

- Thu hồi token/private key/client secret cũ theo đúng provider.
- Xóa bản sao không còn cần thiết khỏi secret store, CI variables và máy local theo policy.
- Kiểm tra Git history, logs, build artifacts và task output nếu credential từng bị lộ.
- Cập nhật inventory, owner, expiry và ngày rotation tiếp theo.
- Lưu bằng chứng smoke test và kết quả rollout.
- Theo dõi ít nhất một chu kỳ discovery/TechDocs/Scaffolder phù hợp với lịch vận hành.

## 13. Bài thực hành: rotate GitHub integration token mà không làm gián đoạn Catalog

### Mục tiêu

Thay một GitHub token dùng để đọc private repository. Kiểm tra Catalog, TechDocs và Scaffolder sau khi backend nhận credential mới.

### Bước 1 — Chuẩn bị

1. Tạo repository private trong tổ chức lab, có catalog-info.yaml và thư mục docs.
2. Tạo PAT cũ với quyền chỉ đọc phù hợp.
3. Lưu PAT cũ trong secret manager dưới reference GITHUB_INTEGRATION_TOKEN.
4. Cấu hình Backstage integrations.github dùng biến môi trường tương ứng.
5. Xác nhận Catalog đọc được component và TechDocs đọc được source.

### Bước 2 — Inventory consumer

Ghi lại:

- host: github.com;
- secret reference: GITHUB_INTEGRATION_TOKEN;
- consumer: Catalog URL Reader, TechDocs và plugin đọc repository;
- scope: read-only cho repository lab;
- owner: Platform Engineering;
- rollback version: secret version đang hoạt động.

Nếu Scaffolder publish action cũng dùng credential này, ghi riêng quyền ghi cần thiết và kiểm tra xem có nên tách token không.

### Bước 3 — Tạo token mới

- Tạo PAT mới với cùng phạm vi repository và permission cần thiết.
- Lưu nó dưới version mới trong secret manager.
- Không ghi token vào file hoặc log.
- Kiểm tra quyền repository và organization approval.

### Bước 4 — Chuyển backend

- Cập nhật alias/secret reference cho GITHUB_INTEGRATION_TOKEN sang version mới.
- Rolling restart backend.
- Xác nhận tất cả replica đã chạy với cấu hình mới.
- Kiểm tra log không có lỗi cấu hình hoặc authentication.

### Bước 5 — Kiểm tra consumer

- Refresh entity Catalog lấy từ repository private.
- Chạy discovery provider nếu được bật.
- Build TechDocs cho component.
- Đọc file bằng plugin URL Reader hoặc chức năng liên quan.
- Nếu có Scaffolder, chạy fetch và publish vào repository thử nghiệm.
- Nếu có webhook, gửi test event và kiểm tra receiver.

### Bước 6 — Thu hồi token cũ

Chỉ sau khi mọi test cần thiết đã PASS:

- Revoke PAT cũ.
- Query lại Catalog và kiểm tra không có lỗi mới.
- Chạy thêm một lần TechDocs build hoặc Scaffolder task nếu chu kỳ trước chưa bao phủ.
- Cập nhật inventory và lưu kết quả rotation.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Token mới có scope đúng | Permission/repository access được kiểm tra |
| Backend nhận version mới | Rollout hoàn tất trên tất cả replica |
| Catalog hoạt động | Entity refresh/discovery thành công |
| TechDocs hoạt động | Build đọc được source private |
| Scaffolder hoạt động | Fetch/publish theo đúng credential mode |
| Webhook hoạt động | Test delivery được xác minh nếu có cấu hình |
| Token cũ đã thu hồi | Provider xác nhận token cũ không còn hiệu lực |
| Không rò rỉ secret | Logs, bundle và task output không chứa token |

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Thu hồi token cũ trước khi triển khai token mới | Catalog, TechDocs hoặc template có thể ngừng hoạt động | Dùng overlap khi credential cũ vẫn an toàn |
| Chỉ kiểm tra Catalog UI | Bỏ sót Scaffolder publish, TechDocs và custom plugin | Kiểm tra theo consumer inventory |
| Nhầm OAuth client secret với integration token | Rotate sai credential, lỗi vẫn tồn tại | Phân loại theo auth flow và consumer |
| Thay private key nhưng quên rollout backend | Backend tiếp tục dùng config/key cũ | Restart/redeploy và xác nhận từng replica |
| Nhầm installation token với App private key | Cố cấu hình token ngắn hạn như secret dài hạn | Dùng credential provider cho App token |
| Thay webhook secret chỉ ở một phía | Event bị signature validation từ chối | Cutover đồng bộ và gửi test delivery |
| Cấp scope quá rộng để sửa 403 | Tăng phạm vi ảnh hưởng khi credential bị lộ | Xác định permission tối thiểu theo action |
| Giả định secret manager thay đổi là backend tự nhận | Tiến trình vẫn giữ cấu hình tĩnh cũ | Xác nhận cơ chế reload; restart khi cần |
| Dùng chung token đọc và ghi cho mọi plugin | Khó audit và tăng blast radius | Tách credential, giới hạn theo plugin/workload |
| Không kiểm tra host Enterprise | Credential có thể được chọn sai hoặc URL reader không truy cập được | Kiểm tra host, apiBaseUrl và rawBaseUrl |
| Không theo dõi token người dùng | User OAuth hết consent trong khi service token vẫn tốt | Kiểm tra ScmAuthApi và user sign-in riêng |

## 15. Checklist quản trị credential SCM

- [ ] Có inventory cho mọi credential SCM và webhook.
- [ ] Mỗi credential có owner, consumer, secret reference, scope và expiry.
- [ ] Phân biệt integration token, App private key, OAuth client secret, user token và webhook secret.
- [ ] Credential được lưu trong secret manager hoặc cơ chế runtime an toàn.
- [ ] Không commit secret vào app-config, template, source hoặc file ví dụ.
- [ ] Token đọc và ghi được tách theo nhu cầu.
- [ ] Credential chỉ được cấp cho plugin/workload cần sử dụng.
- [ ] Có kế hoạch overlap, rollback và thu hồi.
- [ ] Backend đã nạp version mới sau khi secret thay đổi.
- [ ] Catalog, discovery, Catalog Import, Scaffolder, TechDocs và custom plugin được kiểm tra theo cấu hình thực tế.
- [ ] Webhook được test sau khi đổi webhook secret.
- [ ] User-provided SCM credential được kiểm tra riêng với server integration token.
- [ ] Log không chứa token, private key, client secret hoặc Authorization header.
- [ ] Có audit trail và lịch rotation tiếp theo.
- [ ] Có quy trình khẩn cấp cho credential bị lộ, không rollback về credential đã bị xâm phạm.

## Tài liệu tham khảo

- [Backstage — Integrations](https://backstage.io/docs/integrations/): cấu hình tích hợp SCM ở root app-config và các provider.
- [Backstage — GitHub Locations](https://backstage.io/docs/integrations/github/locations/): token, host, API URL và scope theo tác vụ.
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/): App ID, private key, installation và permission.
- [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/): discovery provider và webhook events.
- [Backstage — GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/): cấu hình GitLab token và API.
- [Backstage — Bitbucket Cloud Locations](https://backstage.io/docs/integrations/bitbucketCloud/locations/): API token và OAuth credentials.
- [Backstage — URL Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/): backend đọc file/tree qua SCM integrations.
- [Backstage — ScmAuthApi](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html): lấy credential cho SCM resource.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): SCM publish actions và requireScmUserCredentials.
- [Backstage — Connection Concepts](https://backstage.io/docs/backend-system/core-services/connections/concepts/): connection selection, plugin scoping và giới hạn vòng đời credential.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản trị vòng đời secret.

> **Lưu ý phiên bản:** Cấu hình integration, Connections Service, ScmAuthApi và action của Scaffolder có thể thay đổi theo phiên bản Backstage. Ví dụ sử dụng cấu hình tích hợp phổ biến; Connections framework có trạng thái experimental trong tài liệu hiện hành. Hãy kiểm tra package và tài liệu của phiên bản repository đang khóa trước khi thực hiện rotation trong production.
