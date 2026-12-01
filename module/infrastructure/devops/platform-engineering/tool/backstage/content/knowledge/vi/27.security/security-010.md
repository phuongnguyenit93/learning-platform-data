# Luân chuyển bí mật, thu hồi quyền và diễn tập ứng phó sự cố

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Nhận diện các loại secret và credential mà Backstage sử dụng.
- Lập inventory để biết secret nào được dùng ở plugin, provider, pipeline và môi trường nào.
- Lưu secret trong secret manager hoặc runtime environment, tránh đưa vào Git, frontend và log.
- Luân chuyển token, OAuth client secret, integration credential và signing key theo quy trình có kiểm soát.
- Thu hồi quyền của người dùng, service account, plugin và hệ thống tích hợp khi không còn nhu cầu hoặc có dấu hiệu bị xâm phạm.
- Hiểu giới hạn của việc revoke Backstage offline session và thời gian sống của access token đã phát hành.
- Phân biệt Backstage user authentication, permission policy và service-to-service authentication.
- Điều phối containment, eradication, recovery và lessons learned khi secret bị lộ.
- Tổ chức tabletop exercise và diễn tập kỹ thuật cho DEVOPS_BACKSTAGE.

## 1. Vì sao cần quản lý vòng đời secret?

DEVOPS_BACKSTAGE kết nối Software Catalog, Software Templates, TechDocs, Git provider, CI/CD, monitoring, incident management và các dịch vụ nội bộ. Những tích hợp này cần credential để xác thực với hệ thống đích. Nếu một token có quyền rộng bị lộ, người khác có thể đọc repository, tạo hoặc sửa tài nguyên, chạy workflow, truy cập dữ liệu vận hành hoặc gọi API dưới danh nghĩa Backstage.

Quản lý secret gồm bốn hoạt động liên tục:

1. **Tạo và cấp phát:** tạo credential riêng cho một mục đích, cấp quyền tối thiểu và đưa tới đúng workload.
2. **Luân chuyển:** thay credential cũ bằng credential mới trước khi hết hạn hoặc theo lịch quản trị.
3. **Thu hồi:** vô hiệu hóa credential hoặc quyền truy cập khi không còn cần thiết hoặc có dấu hiệu bị xâm phạm.
4. **Hết hạn và kiểm toán:** theo dõi ngày hết hạn, lịch sử sử dụng, người sở hữu và mọi thao tác thay đổi.

Luân chuyển định kỳ giúp rút ngắn thời gian một credential bị đánh cắp còn có thể sử dụng. Khi có dấu hiệu xâm phạm, thu hồi phải được ưu tiên theo mức độ rủi ro; không chờ tới lịch rotation tiếp theo.

## 2. Hiểu ranh giới bảo mật của Backstage

Backstage có các nhóm thành phần và credential khác nhau. Trước khi thay secret, cần biết credential đó bảo vệ luồng nào và ai có thể sử dụng.

### 2.1. Các loại credential thường gặp

| Loại | Ví dụ trong DEVOPS_BACKSTAGE | Nơi quản lý |
| --- | --- | --- |
| OAuth/OIDC client secret | Client secret để Auth plugin trao đổi với identity provider. | Identity provider và secret manager của backend. |
| SCM integration credential | GitHub PAT, GitHub App private key, GitLab token hoặc Bitbucket credential. | Git provider và secret manager. |
| External access token | Token cho CI/CD hoặc webhook gọi Backstage backend. | Secret manager của caller và cấu hình backend.auth.externalAccess. |
| Backend service credential | Credential để backend plugin gọi API của hệ thống nội bộ. | Auth Service hoặc secret manager tùy cơ chế tích hợp. |
| Static plugin signing key | Private key cho plugin-to-plugin auth trong một số kiến trúc đặc biệt. | Secret manager và cấu hình backend.auth.pluginKeyStore. |
| Infrastructure credential | Database password, object storage key, Kubernetes credential. | Secret manager của hạ tầng hoặc workload identity. |
| User refresh token | Offline session do Auth backend lưu để cấp access token mới. | Auth backend database và luồng revocation. |
| Backstage signing key | Khóa Auth backend dùng để ký user token. | Cơ chế quản lý khóa của Auth plugin. |

Không gộp tất cả credential vào một token dùng chung. Ví dụ, token chỉ đọc Catalog không nên có quyền tạo repository hoặc chạy workflow. Credential của từng môi trường production, staging và development cũng nên tách biệt.

### 2.2. Backstage token và secret bên ngoài không giống nhau

Backstage Auth plugin phát hành user token có thời hạn ngắn. Các khóa ký token của Auth plugin được xoay vòng liên tục và riêng cho từng installation. Operator không cần tự sao chép khóa ký giữa các installation hoặc lên lịch xoay thủ công cơ chế mặc định này.

Backend plugin cũng có cơ chế ký token service-to-service. Với cơ chế mặc định, mỗi plugin công bố public key để plugin đích xác minh token. Nếu triển khai static key store trong một số kiến trúc đặc biệt, operator phải tự quản lý rotation theo cấu hình khóa.

OAuth client secret, GitHub token, external access token và database credential là credential của hệ thống bên ngoài hoặc cấu hình triển khai. Chúng có vòng đời riêng và cần quy trình rotation/revocation tương ứng.

### 2.3. Authentication không thay thế authorization

Authentication trả lời câu hỏi người dùng hoặc service là ai. Authorization quyết định danh tính đó được phép làm gì và trên tài nguyên nào.

Backstage Threat Model lưu ý rằng người dùng đã đăng nhập thường có thể truy cập nhiều thông tin và thao tác. Nếu cần phân quyền chi tiết, tổ chức phải bật và cấu hình Permission Framework; plugin backend cũng phải thực thi các permission mà nó khai báo.

Vì vậy, thu hồi quyền cần kiểm tra đồng thời:

- Tài khoản và group ở identity provider.
- User/Group entity và ownership trong Catalog.
- Backstage session và token.
- Permission policy và quyền trên resource.
- Credential/service account tại hệ thống đích.

Chỉ ẩn một nút trên frontend hoặc xóa một link trong Catalog không thu hồi được quyền truy cập API.

## 3. Lập inventory và quản lý nơi lưu secret

### 3.1. Tạo secret inventory

Mỗi secret cần có hồ sơ tối thiểu:

| Trường | Nội dung cần ghi |
| --- | --- |
| Secret ID | Mã định danh không chứa giá trị secret. |
| Purpose | Credential được dùng để làm gì. |
| Owner | Nhóm hoặc service chịu trách nhiệm. |
| Consumer | Backend plugin, deployment, workflow hoặc hệ thống nào sử dụng. |
| Provider | GitHub, GitLab, OIDC provider, database, cloud hoặc API nội bộ. |
| Scope | Repository, organization, API, environment hoặc permission được cấp. |
| Storage | Secret manager, Kubernetes Secret, workload identity hoặc nguồn runtime. |
| Created/rotated/expiry | Thời điểm tạo, lần xoay gần nhất và ngày hết hạn. |
| Rotation procedure | Cách tạo credential mới, cập nhật consumer và thu hồi credential cũ. |
| Dependencies | Các workload cần được cập nhật cùng lúc. |
| Incident contact | Nhóm nhận thông báo khi credential bị lộ. |

Không lưu giá trị secret trong inventory, ticket, wiki hoặc spreadsheet. Chỉ lưu secret ID, đường dẫn tham chiếu tới secret manager và metadata vận hành.

### 3.2. Lưu secret bên ngoài source control

Backstage cấu hình tích hợp qua YAML, nhưng giá trị nhạy cảm phải được nạp từ environment variable hoặc secret manager. Ví dụ:

```yaml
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
```

Environment variable trong ví dụ được cấp cho backend process bởi Kubernetes Secret, Vault, cloud secret manager hoặc cơ chế tương đương. File YAML chỉ chứa tên biến tham chiếu; không commit giá trị thật.

Các quy tắc:

- Không đưa secret vào app-config.yaml đã commit, catalog-info.yaml, TechDocs, frontend config hoặc source code.
- Không đưa secret vào URL query string, annotation Catalog, log, error message hoặc telemetry attribute.
- Không dùng cùng một token cho nhiều plugin hoặc nhiều môi trường.
- Giới hạn người và workload có quyền đọc secret manager.
- Bật audit log cho thao tác đọc, cập nhật, xóa và tạo secret.
- Đặt ngày hết hạn khi provider hỗ trợ và theo dõi trước ngày hết hạn.

Backstage có thể đọc cấu hình từ file và environment variable. Tuy nhiên, thay đổi cấu hình của một số provider/integration không được hot reload; backend cần restart để nạp credential mới.

### 3.3. Ưu tiên credential có scope hẹp và thời hạn ngắn

Với GitHub organization, GitHub App thường có mô hình quyền rõ ràng hơn và rate limit cao hơn so với việc dùng một tài khoản bot cùng PAT rộng. Chỉ cấp các permission mà chức năng thực tế cần, ví dụ đọc repository chỉ cần Contents read-only và Metadata read-only. Tác vụ publish template mới cần quyền ghi tương ứng.

Nếu vẫn dùng PAT:

- Dùng token riêng cho từng consumer.
- Chọn fine-grained scope/repository access nhỏ nhất.
- Đặt expiration.
- Ghi rõ owner và workflow chịu trách nhiệm rotation.
- Thu hồi ngay token cũ sau khi xác minh consumer đã chuyển sang token mới.

Đối với CI/CD gọi Backstage, dùng một external access entry riêng cho mỗi caller hoặc workload. Cấu hình accessRestrictions để giới hạn plugin đích và permission nếu endpoint đã bật Permission Framework.

Ví dụ:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${RUNBOOKS_CI_TOKEN}
          subject: runbooks-ci-publisher
        accessRestrictions:
          - plugin: events
```

Nếu bỏ accessRestrictions, static access entry có thể truy cập mọi chức năng của các plugin. Không dùng một token quản trị chung cho mọi pipeline.

## 4. Quy trình luân chuyển secret an toàn

### 4.1. Rotation định kỳ và rotation khẩn cấp

Rotation định kỳ là thay credential trước khi hết hạn hoặc theo lịch đã phê duyệt. Rotation khẩn cấp được kích hoạt khi:

- Token xuất hiện trong Git, log, ticket, screenshot hoặc frontend bundle.
- Có đăng nhập hoặc API call bất thường.
- Một nhân sự có quyền cao rời tổ chức hoặc thiết bị bị mất.
- Secret manager, CI runner, build artifact hoặc máy chủ có dấu hiệu bị xâm nhập.
- Nhà cung cấp thông báo credential bị lộ hoặc thu hồi.

Với rotation khẩn cấp, ưu tiên vô hiệu hóa credential bị lộ và giới hạn blast radius. Có thể cần chấp nhận gián đoạn ngắn nếu provider không hỗ trợ hai credential hoạt động đồng thời.

### 4.2. Trình tự rotation có overlap

Nếu provider cho phép hai credential cùng hợp lệ trong một khoảng chuyển tiếp, thực hiện theo thứ tự:

1. Xác định secret ID, consumer, quyền và owner.
2. Tạo credential mới với scope tối thiểu cần thiết.
3. Lưu credential mới vào secret manager và cập nhật tham chiếu runtime.
4. Deploy/restart backend hoặc workload cần credential mới.
5. Kiểm tra tất cả replica và consumer đã sử dụng credential mới.
6. Kiểm tra API call, integration lookup, scheduled task và log lỗi xác thực.
7. Thu hồi credential cũ tại provider.
8. Xác minh credential cũ không còn hoạt động và audit log ghi nhận việc thu hồi.
9. Cập nhật inventory, ngày rotation và runbook.

Không thu hồi credential cũ ngay sau khi chỉ cập nhật một pod. Khi chạy nhiều replica, phải xác nhận toàn bộ replica đã nạp giá trị mới.

### 4.3. Khi provider không hỗ trợ overlap

Một số provider chỉ cho phép một client secret hoặc private key hoạt động tại một thời điểm. Khi đó:

- Chọn cửa sổ thay đổi có người trực và có thể rollback.
- Chuẩn bị giá trị mới trong secret manager.
- Xác định chính xác backend/plugin cần restart.
- Cập nhật credential ở provider và runtime theo thứ tự mà provider yêu cầu.
- Kiểm tra callback URL, scopes, app installation và endpoint sau khi đổi.
- Có kế hoạch khôi phục nếu credential mới không hoạt động.

Không giả định mọi OAuth provider đều hỗ trợ hai client secret đồng thời. Kiểm tra khả năng overlap, grace period và quy trình revoke của chính provider đó.

### 4.4. Cập nhật Backstage sau khi đổi credential

Backstage Connections Service quản lý cấu hình endpoint và thông tin xác thực tĩnh. Nó không tự kiểm tra token có còn hợp lệ, không tự refresh token tĩnh và không tự nạp lại giá trị secret đã thay đổi bên ngoài process đang chạy.

Khi thay credential tĩnh trong connections hoặc integrations:

1. Cập nhật nguồn cấu hình của môi trường.
2. Cập nhật secret được tham chiếu.
3. Restart backend để service nạp và kiểm tra lại toàn bộ connection.
4. Thử thao tác lookup tới provider bằng plugin tiêu thụ connection.

Nếu nhiều file cấu hình cùng khai báo mảng connections, mảng ở nguồn ưu tiên cao hơn sẽ thay thế toàn bộ mảng thấp hơn. Phải giữ đầy đủ danh sách connection cần thiết trong file override.

Với Kubernetes, cập nhật Secret được mount dưới dạng environment variable không tự thay đổi environment của process đang chạy. Cần rollout/restart pod để backend nhận giá trị mới.

### 4.5. Rotation cho GitHub App

GitHub App tách private key của ứng dụng khỏi installation access token ngắn hạn:

- Private key là credential dài hạn cần được lưu và rotation trong secret manager.
- Installation token được cấp theo app installation và có thời hạn ngắn; credential provider có thể tạo mới khi cần.
- Khi rotate private key, thêm key mới theo quy trình của GitHub App, cập nhật backend, xác minh lấy được installation token mới rồi xóa key cũ.
- Nếu app bị xâm phạm, có thể thu hồi key, gỡ installation hoặc giảm quyền app tùy phạm vi sự cố.

Không nhầm private key của GitHub App với installation token. Nếu chỉ xóa một token ngắn hạn đã hết hạn, private key bị lộ vẫn có thể tạo token mới.

## 5. Thu hồi quyền và credential

### 5.1. Thu hồi quyền của người dùng

Khi một nhân sự rời tổ chức, chuyển nhóm hoặc tài khoản có dấu hiệu bị chiếm quyền:

1. Vô hiệu hóa tài khoản hoặc phiên đăng nhập tại identity provider.
2. Thu hồi session tại identity provider nếu provider hỗ trợ.
3. Loại người dùng khỏi các group/role cấp quyền cao.
4. Cập nhật User/Group và membership trong Catalog theo nguồn dữ liệu tổ chức.
5. Thu hồi Backstage offline sessions nếu tính năng này đang bật.
6. Kiểm tra quyền trong Permission Framework và các hệ thống đích.
7. Thu hồi PAT, SSH key, API key hoặc token cá nhân tại Git provider/cloud/CI nếu người dùng sở hữu chúng.
8. Kiểm tra hoạt động gần đây của danh tính đó và các service credential mà người dùng có thể đã truy cập.

Xóa User entity khỏi Catalog có thể khiến Auth backend từ chối refresh session khi token được làm mới, trừ khi dangerouslyDisableCatalogPresenceCheck được bật. Tuy nhiên, không xem đây là thao tác revoke tức thời cho mọi access token đang tồn tại.

### 5.2. Revoke tất cả offline sessions của một user

Backstage hỗ trợ endpoint:

```http
POST /api/auth/v1/offline-sessions/revoke
Content-Type: application/json

{
  "userEntityRef": "user:default/example.user"
}
```

Endpoint chỉ chấp nhận service credentials. Service gọi endpoint phải tự kiểm tra authorization, ví dụ chỉ cho phép một admin service đã xác thực thực hiện thao tác này. Mỗi lần revoke được ghi thành audit event; response chứa số session đã thu hồi.

Offline access bị tắt mặc định. Nếu bật auth.experimentalRefreshToken.enabled, refresh token được quản lý thành session trong Auth backend database. Người dùng/client có thể revoke refresh token của chính mình qua endpoint /api/auth/v1/revoke; admin service có thể revoke mọi offline session của một user qua endpoint trên.

**Giới hạn quan trọng:** revoke session ngăn client lấy access token mới. Access token đã phát hành vẫn hợp lệ cho tới khi hết hạn. Nếu cần giảm cửa sổ này, cấu hình thời hạn auth.backstageTokenExpiration phù hợp và đồng thời vô hiệu hóa tài khoản tại identity provider.

### 5.3. Thu hồi external access token của CI/CD

Khi một token trong backend.auth.externalAccess bị lộ:

- Xác định subject, caller, plugin đích và quyền được cấp.
- Thu hồi token tại hệ thống quản lý secret/caller.
- Tạo token mới với scope nhỏ nhất cần thiết.
- Cập nhật secret của pipeline và cấu hình Backstage.
- Restart backend để nạp static token mới.
- Thu hồi entry cũ khỏi externalAccess.
- Kiểm tra request bằng token cũ bị từ chối và token mới chỉ gọi được plugin được phép.

Với static access token, nếu không có accessRestrictions, caller có thể truy cập mọi plugin. Sau sự cố, kiểm tra lại toàn bộ restriction, không chỉ thay giá trị token.

### 5.4. Thu hồi service-to-service credential

Trong cấu hình mặc định, Backstage tự tạo và công bố signing key cho từng backend plugin; các key được xoay vòng liên tục. Không cần tạo static key riêng nếu kiến trúc không có yêu cầu đặc biệt.

Nếu hệ thống dùng backend.auth.pluginKeyStore.type: static, key array hỗ trợ rotation theo thứ tự:

- Entry đầu tiên dùng để ký token mới.
- Các entry tiếp theo vẫn được dùng để xác minh token đã ký bằng key cũ.
- Thêm key pair mới ở đầu danh sách và giữ public key cũ trong giai đoạn chuyển tiếp.
- Deploy cùng cấu hình key set tới mọi backend node.
- Sau khi token cũ đã hết hạn và các node đã chuyển sang key mới, loại public key cũ khỏi danh sách xác minh. Private key cũ không còn cần cho việc xác minh.

Không xóa public key cũ ngay khi vừa thêm key mới, vì các node khác có thể vẫn đang nhận token được ký bằng key cũ.

### 5.5. Thu hồi quyền của plugin và service account

Plugin Backstage chạy trên cùng host hoặc chia sẻ database thường không có ranh giới cô lập bảo mật với plugin khác. Khi một plugin bị nghi ngờ xâm phạm:

- Tạm ngừng deploy hoặc disable plugin theo quy trình vận hành.
- Xem lại quyền truy cập database, cache, filesystem, network và secret mà plugin có thể đọc.
- Thu hồi credential ngoài mà plugin đã sử dụng.
- Xem xét tách plugin sang service/database riêng nếu cần ranh giới bảo mật thực sự.
- Kiểm tra package, dependency, build artifact và nguồn phát hành plugin.

Không giả định chỉ gỡ plugin khỏi navigation là đã thu hồi quyền. Backend plugin vẫn có thể chạy và xử lý request nếu package còn được đăng ký trong backend.

## 6. Kiểm soát authorization trong Backstage

### 6.1. Bật Permission Framework

Authentication xác nhận danh tính; Permission Framework kiểm soát hành động. Backstage có thể dùng policy dựa trên RBAC, ABAC hoặc logic riêng. Policy quyết định ALLOW/DENY; plugin backend chịu trách nhiệm thực thi permission tại endpoint và resource.

Ví dụ cấu hình bật permission framework:

```yaml
permission:
  enabled: true
```

Kiểm tra policy mặc định của workspace. Một số template khởi tạo allow-all policy để phát triển; cấu hình này không phải policy production. Hãy thay bằng policy phù hợp, kiểm tra từng plugin có tích hợp permission hay không và thử trực tiếp API backend.

### 6.2. Nguyên tắc khi thu hồi quyền

- Thu hồi group membership ở nguồn identity trước, sau đó xác minh đồng bộ vào Catalog.
- Kiểm tra policy có dùng membership từ Catalog hay claim từ identity provider.
- Thu hồi quyền ở provider đích; Backstage permission không tự thu hồi GitHub/Cloud role.
- Kiểm tra cả API route, tác vụ Scaffolder, Catalog mutation và plugin endpoint.
- Dùng deny-by-default cho hành động nhạy cảm khi policy và plugin hỗ trợ.
- Không dùng một service token có quyền admin để phục vụ mọi frontend request.

### 6.3. Kiểm tra sign-in resolver và identity mapping

Sign-in resolver quyết định external identity nào được ánh xạ thành Backstage user. Resolver sai hoặc quá rộng có thể cho phép account không được phép đăng nhập dưới danh tính nội bộ khác.

Chỉ bật provider cần dùng và số resolver tối thiểu. Khi thay đổi email, username hoặc group mapping, kiểm tra tính ổn định của định danh và đảm bảo một account không thể giả mạo user khác thông qua metadata có thể bị người dùng sửa.

## 7. Quy trình ứng phó khi secret bị lộ

Quy trình dưới đây là cách vận hành cụ thể cho sự cố credential. Có thể ánh xạ nó vào NIST CSF 2.0: Govern, Identify và Protect hỗ trợ chuẩn bị; Detect, Respond và Recover tạo thành các hoạt động ứng phó; Improvement dùng kết quả diễn tập và sự cố để cập nhật kiểm soát.

### 7.1. Phân loại và xác nhận sự cố

Khi phát hiện secret có thể bị lộ, ghi nhận:

- Secret ID và loại credential; không sao chép giá trị secret vào ticket.
- Nguồn phát hiện: Git scan, CI log, alert, provider audit hoặc báo cáo người dùng.
- Thời điểm sớm nhất có thể bị lộ và thời điểm phát hiện.
- Consumer, scope, quyền và tài nguyên bị ảnh hưởng.
- Credential có thể đã được sử dụng bởi caller khác hay chưa.
- Các log/audit source cần bảo toàn.

Đánh giá mức độ theo quyền của secret và bằng chứng sử dụng. Token đọc một repository public có mức ảnh hưởng khác token có quyền quản trị organization, tạo repository hoặc truy cập production.

### 7.2. Containment

Mục tiêu đầu tiên là ngăn credential bị lộ tiếp tục tạo truy cập trái phép:

1. Thu hồi hoặc disable credential tại provider.
2. Disable user/service account hoặc app installation nếu cần.
3. Chặn caller hoặc giới hạn plugin/API đích.
4. Tạm dừng pipeline, scheduled task hoặc integration có thể tiếp tục dùng credential.
5. Bảo toàn audit log, access log, CI log và metadata liên quan; thực hiện song song với revoke khi có thể và không trì hoãn containment để chờ thu thập đủ mọi bằng chứng.
6. Thông báo incident commander, platform owner, security và owner của hệ thống đích.

Nếu credential có quyền rộng hoặc đang bị sử dụng bất thường, containment có thể cần thực hiện trước khi hoàn thành toàn bộ điều tra.

### 7.3. Eradication và rotation

- Tạo credential mới từ provider tin cậy với scope tối thiểu.
- Cập nhật secret manager và consumer.
- Xóa secret khỏi file/config hiện hành, build artifact, CI variable và nơi lưu trữ có thể truy cập.
- Tìm kiếm các bản sao trong Git history, fork, log, cache, artifact và bản sao lưu.
- Xử lý lịch sử Git theo quy trình riêng nếu cần rewrite; việc rewrite không thay thế revoke credential.
- Kiểm tra plugin, workflow hoặc package có thể đã bị sửa để lấy secret mới.

Không đưa secret mới vào cùng kênh đã làm lộ secret cũ. Không gửi token qua chat công khai hoặc dán vào log để test nhanh.

### 7.4. Recovery

- Khôi phục tích hợp bằng credential mới.
- Chạy smoke test từ Backstage tới provider.
- Xác nhận mọi backend replica đã nhận cấu hình mới.
- Chạy lại job bị gián đoạn với dữ liệu đầu vào đã xác minh.
- Kiểm tra Catalog sync, Scaffolder, TechDocs, Search và plugin DevOps liên quan.
- Theo dõi lỗi 401/403, request bất thường và hoạt động của credential cũ.
- Chỉ mở lại quyền hoặc pipeline sau khi owner và incident commander xác nhận.

### 7.5. Lessons learned

Sau khi sự cố được kiểm soát:

- Xác định nguyên nhân gốc và đường đi của secret.
- Đánh giá thời gian từ phát hiện đến revoke và khôi phục.
- Xác định audit log nào có/thiếu và alert nào không phát hiện.
- Cập nhật secret inventory, rotation schedule và runbook.
- Bổ sung scan secret trong pull request, CI và repository history.
- Điều chỉnh scope, expiry, access restriction và owner.
- Ghi nhận hành động khắc phục có người phụ trách và hạn hoàn thành.

## 8. Diễn tập ứng phó sự cố

### 8.1. Mục tiêu diễn tập

Diễn tập không chỉ kiểm tra câu lệnh kỹ thuật. Nhóm cần chứng minh rằng có thể nhận biết, quyết định, thu hồi, luân chuyển, phục hồi và thông báo đúng người trong thời gian chấp nhận được.

Các vai trò:

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối, quyết định mức độ và ưu tiên containment. |
| Security responder | Đánh giá credential, điều tra audit và xác nhận revoke. |
| Backstage operator | Cập nhật cấu hình, secret, rollout và kiểm tra plugin. |
| Provider owner | Thu hồi credential tại Git/IdP/cloud/CI provider. |
| Service owner | Kiểm tra ảnh hưởng tới plugin, pipeline và service. |
| Scribe | Ghi timeline, quyết định, bằng chứng và action item. |

### 8.2. Kịch bản A: GitHub token bị commit vào repository

**Tình huống:** Secret scanning phát hiện token dùng cho GitHub integration trong một commit của repository chứa Backstage config.

Việc nhóm cần thực hiện:

1. Xác định token thuộc GitHub user, PAT hay GitHub App.
2. Tìm repository, workflow và plugin đã sử dụng token.
3. Thu hồi token tại GitHub, đánh giá API activity từ thời điểm nghi ngờ bị lộ.
4. Tạo credential mới có scope tối thiểu.
5. Cập nhật secret manager, rollout backend và kiểm tra GitHub integration.
6. Xử lý bản sao trong Git history, fork, log và artifact.
7. Xác minh token cũ bị từ chối và token mới không có quyền ngoài nhu cầu.

**Câu hỏi điều phối:** Ai có quyền revoke token? Có GitHub App hoặc token thay thế? Làm sao xác minh mọi replica đã nạp secret mới? Có workflow nào dùng cùng token nhưng chưa được inventory ghi nhận?

### 8.3. Kịch bản B: tài khoản operator bị xâm phạm

**Tình huống:** Có cảnh báo đăng nhập bất thường vào tài khoản operator có quyền quản trị Backstage và secret manager.

Việc nhóm cần thực hiện:

1. Disable account và revoke session tại identity provider.
2. Thu hồi offline sessions của Backstage nếu tính năng đang bật.
3. Kiểm tra thời hạn của access token đã phát hành và các API call gần đây.
4. Loại bỏ quyền admin/group membership và xác minh Catalog/permission policy.
5. Xác định secret nào tài khoản có thể đọc; rotate credential có nguy cơ bị truy cập.
6. Kiểm tra thay đổi cấu hình, plugin, permission policy, secret manager và deployment trong khoảng thời gian liên quan.
7. Khôi phục quyền cho tài khoản sạch theo quy trình cấp lại quyền.

**Câu hỏi điều phối:** Ai có thể gọi offline-session revocation endpoint? Endpoint đó có bị lộ ra người dùng thường không? Nhóm xử lý access token đã phát hành như thế nào trong thời gian chờ hết hạn?

### 8.4. Kịch bản C: CI token có quyền quá rộng bị lộ

**Tình huống:** Token của pipeline gọi Backstage bị tìm thấy trong log build. Token được khai báo trong backend.auth.externalAccess nhưng không có accessRestrictions.

Việc nhóm cần thực hiện:

1. Xác định subject, pipeline và quyền thực tế của token.
2. Disable token tại CI secret store và revoke entry ở Backstage.
3. Kiểm tra audit log của các plugin trong phạm vi token có thể truy cập.
4. Tạo token mới với subject riêng và restriction tới đúng plugin/permission.
5. Cập nhật secret CI, cấu hình Backstage và restart backend.
6. Kiểm tra token cũ bị từ chối, token mới bị từ chối khi gọi plugin ngoài allowlist.
7. Thêm masking và secret scanning cho log/pipeline.

### 8.5. Đánh giá sau diễn tập

| Chỉ số | Cách đo |
| --- | --- |
| Time to detect | Từ lúc secret bị lộ giả lập tới lúc alert được tạo. |
| Time to revoke | Từ lúc xác nhận sự cố tới khi provider xác nhận credential vô hiệu. |
| Time to rotate | Từ lúc bắt đầu cấp credential mới tới khi mọi consumer dùng credential mới. |
| Coverage | Tỷ lệ consumer, replica và hệ thống đích được xác định đầy đủ. |
| Blast radius | Số plugin, repository, resource và môi trường có thể bị truy cập. |
| Audit completeness | Có thể xác định ai dùng secret, khi nào, từ đâu và thực hiện hành động gì. |
| Recovery time | Thời gian khôi phục chức năng chính sau containment. |

Đặt mục tiêu thời gian dựa trên mức độ rủi ro của tổ chức. Ghi rõ khoảng trống phát hiện, phê duyệt hoặc quyền truy cập ngăn cản thao tác revoke.

## 9. Kiểm tra và giám sát thường xuyên

### 9.1. Kiểm tra secret inventory

- [ ] Mọi credential production có owner và consumer.
- [ ] Có ngày hết hạn hoặc rotation policy.
- [ ] Secret có scope tối thiểu.
- [ ] Không có credential không rõ nguồn gốc hoặc không còn consumer.
- [ ] Có runbook revoke và contact khi xảy ra sự cố.
- [ ] Có bằng chứng audit cho thao tác tạo, đọc, cập nhật và thu hồi.

### 9.2. Kiểm tra Backstage

- [ ] Chỉ bật auth provider cần thiết.
- [ ] Sign-in resolver ánh xạ identity ổn định và từ chối user không được phép.
- [ ] Permission Framework được bật và policy không còn allow-all ngoài môi trường phát triển.
- [ ] Plugin endpoint nhạy cảm thực thi permission ở backend.
- [ ] Static external access entry có accessRestrictions.
- [ ] Không bật backend.auth.dangerouslyDisableDefaultAuthPolicy trong production.
- [ ] Không để secret trong frontend bundle hoặc proxy header được chia sẻ rộng.
- [ ] Các Git integration dùng GitHub App hoặc token scope hẹp, có expiry.
- [ ] Backend config thay đổi được rollout có kiểm soát.
- [ ] Secret scanning chạy trên Git, CI log và artifact.

### 9.3. Alert nên có

- Secret sắp hết hạn nhưng chưa có rotation plan.
- Credential bị revoke nhưng vẫn có request sử dụng.
- Nhiều lần 401/403 bất thường từ một subject/service account.
- Token mới được tạo hoặc scope được mở rộng ngoài change window.
- Thay đổi permission policy, auth provider hoặc externalAccess.
- Secret được đọc từ workload hoặc principal không thuộc inventory.
- Plugin mới được cài hoặc dependency có advisory bảo mật.

Không log giá trị secret để phục vụ điều tra. Audit log nên ghi secret ID, caller, action, resource, timestamp, kết quả và correlation ID.

## 10. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Backend vẫn dùng token cũ sau khi secret manager cập nhật | Process chưa reload environment/config. | Rollout/restart backend và xác minh từng replica. |
| GitHub integration trả 401 sau rotation | Token mới sai, hết hạn hoặc chưa được cấp cho đúng host. | Kiểm tra provider, host, scope và secret reference. |
| GitHub integration trả 403 | Token hợp lệ nhưng thiếu repository/org permission. | Cấp quyền tối thiểu cần thiết và kiểm tra app installation. |
| OAuth sign-in lỗi sau đổi client secret | Provider config chưa restart hoặc secret mới chưa khớp client ID. | Kiểm tra auth provider config và restart backend. |
| Một số replica vẫn xác minh plugin token cũ thất bại | Static key set chưa đồng nhất hoặc public key cũ bị xóa quá sớm. | Triển khai cùng key array; giữ public key cũ qua giai đoạn chuyển tiếp. |
| User vẫn gọi được API sau khi revoke offline session | Access token đã phát hành vẫn còn hạn. | Vô hiệu hóa user ở IdP, kiểm tra token expiry và giảm lifetime phù hợp. |
| Offline-session revoke trả 401 | Request thiếu service credentials. | Gọi từ backend service được phép với service credential. |
| Offline-session revoke trả 403 | Caller hợp lệ nhưng endpoint wrapper không cho phép admin thực hiện. | Kiểm tra authorization của service gọi và audit log. |
| CI token vẫn gọi được plugin khác | External access entry không có accessRestrictions hoặc restriction quá rộng. | Thu hồi token và cấu hình restriction theo plugin/permission. |
| User bị xóa khỏi Catalog nhưng session vẫn hoạt động | Session chưa refresh hoặc presence check bị disable. | Kiểm tra cấu hình và revoke offline sessions; xử lý access token đang tồn tại theo expiry. |
| User đã rời group nhưng vẫn có quyền | Group membership hoặc permission policy chưa đồng bộ. | Kiểm tra identity resolver, Catalog provider, policy và quyền tại provider đích. |
| Secret xuất hiện trong log | Logger ghi header, config hoặc URL nhạy cảm. | Dừng phát tán log, rotate credential và bổ sung redaction. |
| Secret đã xóa khỏi Git nhưng vẫn bị sử dụng | Credential chưa bị revoke hoặc còn bản sao ở fork/artifact. | Revoke tại provider; tìm mọi bản sao và kiểm tra audit. |
| Tích hợp hỏng sau khi đổi connections | Mảng config bị file ưu tiên cao ghi đè hoặc auth method không tương thích. | Kiểm tra toàn bộ connection list, consumer và restart backend. |

## 11. Bài thực hành: diễn tập rotation và revoke cho DEVOPS_BACKSTAGE

### Đề bài

DEVOPS_BACKSTAGE có ba credential giả lập:

- GitHub integration token chỉ đọc repository runbook.
- CI external access token chỉ được gọi plugin events.
- User offline session của một operator.

Hãy thực hiện rotation và revoke trên môi trường lab với token thử nghiệm, không dùng credential production.

### Bước 1. Chuẩn bị inventory

- Ghi secret ID, owner, consumer, scope và nơi lưu.
- Xác định provider nào có quyền revoke.
- Ghi lại quy trình cập nhật config và restart backend.
- Xác định người được phép phê duyệt và thực hiện thao tác.

### Bước 2. Luân chuyển GitHub integration token

- Tạo token thử nghiệm mới với quyền chỉ đọc repository runbook.
- Đưa token vào secret manager/environment variable.
- Cập nhật config tham chiếu.
- Restart backend và kiểm tra đọc repository.
- Revoke token cũ và xác minh token cũ bị từ chối.

### Bước 3. Thu hẹp CI external access

- Tạo static token thử nghiệm riêng.
- Khai báo subject dễ nhận diện.
- Giới hạn access tới plugin events.
- Gọi endpoint được phép và endpoint không được phép.
- Xác minh endpoint ngoài restriction trả về lỗi từ chối.
- Thu hồi token và kiểm tra token cũ không còn dùng được.

### Bước 4. Revoke offline sessions

- Dùng user thử nghiệm có offline session.
- Gọi admin service endpoint để revoke toàn bộ session của user.
- Kiểm tra revokedCount và audit event.
- Xác minh refresh token không cấp access token mới.
- Kiểm tra thời gian sống của access token đã phát hành trước đó.

### Bước 5. Diễn tập sự cố

- Giả lập secret bị lộ trong log.
- Ghi nhận thời điểm phát hiện.
- Thu hồi credential tại provider.
- Tạo credential mới, cập nhật runtime và xác minh.
- Ghi timeline, người thực hiện và bằng chứng.
- Tổ chức review để tìm khoảng trống trong inventory, alert và quyền admin.

### Tiêu chí hoàn thành

- [ ] Có inventory cho cả ba credential thử nghiệm.
- [ ] GitHub token mới có scope tối thiểu và backend đã nạp token.
- [ ] Token GitHub cũ bị revoke tại provider.
- [ ] CI token chỉ gọi được plugin events.
- [ ] CI token cũ bị từ chối sau revoke.
- [ ] Offline session của user thử nghiệm bị thu hồi.
- [ ] Nhóm hiểu access token đã phát hành còn hiệu lực tới expiry.
- [ ] Secret không xuất hiện trong Git, log hoặc frontend.
- [ ] Có audit evidence và timeline cho toàn bộ thao tác.
- [ ] Có action item và owner sau diễn tập.

### Câu hỏi tự kiểm tra

**1. Rotation khác revocation như thế nào?**

Rotation thay credential đang sử dụng bằng credential mới. Revocation vô hiệu hóa credential cũ để nó không thể tiếp tục truy cập.

**2. Vì sao phải inventory trước khi rotation?**

Để biết consumer, owner, scope và dependency; tránh bỏ sót replica hoặc pipeline vẫn đang sử dụng credential cũ.

**3. Vì sao nên tạo credential mới trước khi revoke credential cũ khi rotation định kỳ?**

Nếu provider hỗ trợ overlap, cách này cho phép cập nhật và kiểm tra consumer trước khi thu hồi credential cũ, giảm gián đoạn. Với credential bị lộ, cần ưu tiên revoke khẩn cấp.

**4. Backstage có tự xoay mọi secret tích hợp không?**

Không. Auth signing key mặc định được xoay liên tục; token tích hợp, OAuth client secret, external access token và database credential có quy trình riêng tại provider/secret manager.

**5. Vì sao thay token trong secret manager chưa đủ?**

Backend có thể vẫn giữ giá trị cũ trong process. Cần reload/restart theo cơ chế cấu hình và xác minh tất cả replica.

**6. Revoke offline session có lập tức vô hiệu hóa access token đang tồn tại không?**

Không. Nó ngăn refresh token cấp access token mới; access token đã phát hành còn hợp lệ tới khi hết hạn.

**7. Vì sao static external access token cần accessRestrictions?**

Nếu không giới hạn, token có thể gọi mọi chức năng của mọi plugin. Restriction giảm blast radius khi token bị lộ.

**8. Plugin-to-plugin signing key mặc định có cần operator tự rotate không?**

Không. Cơ chế mặc định của Backstage tự quản lý key và xoay vòng liên tục. Chỉ static key store trong kiến trúc đặc biệt mới cần operator thực hiện rotation thủ công.

**9. Permission Framework có thay thế việc thu hồi GitHub token không?**

Không. Permission Framework kiểm soát hành động trong Backstage; credential tại GitHub phải được thu hồi tại GitHub.

**10. Vì sao cần diễn tập thay vì chỉ viết runbook?**

Diễn tập chứng minh người trực có thể tìm đúng secret, revoke đúng nơi, cập nhật consumer, kiểm tra quyền và phục hồi trong thời gian mục tiêu.

## Tài liệu tham khảo

- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): ranh giới tin cậy, operator responsibilities, authentication, permission, plugin isolation và secret handling.
- [Backstage — Offline Access](https://backstage.io/docs/auth/offline-access/): refresh session, session revocation, audit event và thời hạn access token.
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): plugin signing key, static key rotation, external static token và accessRestrictions.
- [Backstage — Authentication](https://backstage.io/docs/auth/): user identity, sign-in provider và delegated access.
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/): permission model và tích hợp GitHub App.
- [Backstage — Connections](https://backstage.io/docs/backend-system/core-services/connections/configuring-connections/): cập nhật credential, restart backend và cấu hình connection.
- [Backstage — Permission Overview](https://backstage.io/docs/permissions/overview/): authorization trong Backstage.
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): policy decision, enforcement và resource permissions.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): vòng đời secret, rotation, revocation, audit và incident response.
- [NIST — SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): khuyến nghị ứng phó sự cố theo Cybersecurity Framework 2.0.

## Kết luận

Luân chuyển bí mật và thu hồi quyền trong DEVOPS_BACKSTAGE cần dựa trên inventory rõ ràng về credential, owner, consumer và phạm vi truy cập. Secret được lưu ngoài source control, cấp quyền tối thiểu, cập nhật theo quy trình có kiểm tra và thu hồi tại chính provider phát hành. Backstage có cơ chế tự xoay Auth signing key mặc định và hỗ trợ revoke offline session, nhưng access token đã phát hành vẫn còn hiệu lực tới expiry. Permission Framework kiểm soát hành động trong portal; nó không thay thế việc thu hồi credential ở Git, CI, cloud hoặc identity provider. Diễn tập định kỳ giúp nhóm xác minh thời gian phát hiện, revoke, rotation và recovery trước khi sự cố thật xảy ra.
