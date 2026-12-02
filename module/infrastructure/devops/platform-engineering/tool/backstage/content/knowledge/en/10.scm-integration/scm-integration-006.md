# Giới hạn quyền đọc Catalog và quyền ghi repository cho Scaffolder

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Hai luồng SCM thường xuyên được sử dụng là:

- **Catalog đọc repository** để lấy `catalog-info.yaml`, khám phá Component và đồng bộ metadata.
- **Scaffolder ghi repository** để tạo project mới, đẩy source code, tạo branch hoặc pull request từ Software Template.

Hai luồng có mục đích và mức rủi ro khác nhau. Catalog thường chỉ cần quyền đọc. Scaffolder có thể cần quyền ghi, tạo repository hoặc tạo pull request. Nếu dùng chung một credential có quyền ghi cho cả hai, một lỗi ở luồng đọc hoặc một plugin bị khai thác có thể tạo ra tác động lớn hơn cần thiết.

Bài học tập trung vào việc **tách credential, giới hạn phạm vi và kiểm soát ai được yêu cầu thao tác ghi**. Sau bài này, người học có thể:

- Phân biệt quyền SCM backend với quyền người dùng trong Backstage.
- Thiết kế credential đọc riêng cho Catalog và credential ghi riêng cho Scaffolder.
- Giới hạn repository, organization, operation và thời hạn của credential.
- Cấu hình luồng đọc/ghi theo khả năng của SCM và plugin.
- Bảo vệ template, action, secret và audit log.
- Kiểm chứng rằng Catalog chỉ đọc và Scaffolder chỉ ghi trong phạm vi được phép.

## 2. Hai luồng SCM có rủi ro khác nhau

### Luồng đọc của Catalog

Catalog backend hoặc provider cần đọc repository để:

- Tải descriptor như `catalog-info.yaml`.
- Phát hiện Component và các entity khác.
- Đọc metadata, branch hoặc nội dung tài liệu nếu integration yêu cầu.
- Đồng bộ thông tin tổ chức từ SCM provider nếu được cấu hình.

Đối với luồng này, credential nên có quyền **read-only** trên các repository và tài nguyên tổ chức thật sự cần thiết.

### Luồng ghi của Scaffolder

Scaffolder backend thực hiện các thao tác thay mặt người dùng khi chạy template, ví dụ:

- Tạo repository mới từ template.
- Ghi source code và file cấu hình.
- Tạo branch/commit.
- Tạo pull request.
- Ghi workflow CI nếu template có bước đó.

Credential của luồng này cần quyền ghi tương ứng với action. Không phải template nào cũng cần quyền tạo repository, ghi workflow hoặc quản trị repository.

### So sánh

| Tiêu chí | Catalog read | Scaffolder write |
| --- | --- | --- |
| Mục tiêu | Đọc và đồng bộ metadata | Khởi tạo hoặc cập nhật source repository |
| Operation | Read contents, metadata, list repositories khi cần | Create repository, write contents, create branch/PR, workflow write khi cần |
| Quyền mặc định nên hướng tới | Read-only | Write tối thiểu theo từng template/action |
| Tần suất | Refresh/discovery theo cấu hình | Khi người dùng chạy template hoặc tác vụ publish |
| Tác động nếu credential bị lộ | Lộ metadata/source trong phạm vi đọc | Có thể sửa mã, tạo repository hoặc workflow |
| Chủ thể vận hành | Catalog backend/provider | Scaffolder backend/action |

~~~mermaid
flowchart LR
  SCM["GitHub / GitLab"]
  ReadCred["Credential A<br/>read-only"]
  WriteCred["Credential B<br/>write scope"]
  Catalog["Catalog backend"]
  Scaffolder["Scaffolder backend"]
  User["Developer"]
  SCM --> ReadCred --> Catalog
  User -->|"run approved template"| Scaffolder
  Scaffolder --> WriteCred --> SCM
~~~

Điểm quan trọng: Catalog và Scaffolder có thể cùng chạy trong một Backstage backend process, nhưng không có nghĩa chúng phải dùng cùng credential hoặc cùng quyền.

## 3. Phân biệt bốn lớp quyền

Khi thiết kế tách quyền, cần phân biệt:

1. **SCM credential permission:** GitHub/GitLab cho phép backend đọc hoặc ghi repository nào.
2. **Backstage permission:** Người dùng nào được phép thực hiện action, dùng template hoặc quản lý entity.
3. **Catalog location/kind rules:** Giới hạn location và loại entity mà Catalog chấp nhận từ một nguồn; đây không phải quyền ghi repository.
4. **Template/action policy:** Kiểm soát template nào được chạy, input nào được phép và action có thể tác động tới đâu.

Ví dụ, một developer có thể được phép chạy template tạo service, nhưng credential của Scaffolder chỉ được tạo repository trong tổ chức `acme-services`. Người dùng không được tự chọn một organization bất kỳ. Catalog backend sử dụng credential đọc riêng để ingest repository được cho phép.

Không nhầm `catalog.rules` hoặc danh sách allowed kinds với SCM authorization. Rule cho phép Catalog nhận `Component` từ location không cấp quyền đọc repository cho backend và cũng không giới hạn quyền ghi của Scaffolder.

## 4. Thiết kế credential riêng cho hai luồng

### 4.1. Credential đọc cho Catalog

Đối với GitHub, một GitHub App read-only hoặc fine-grained PAT được giới hạn repository thường phù hợp hơn classic PAT có scope rộng.

Quyền cần kiểm tra theo chức năng:

| Nhu cầu | GitHub App permission tham khảo |
| --- | --- |
| Đọc descriptor và source | Repository Contents: Read |
| Đọc thông tin repository | Metadata: Read |
| Discovery nhiều repository | Contents: Read, Metadata: Read và quyền tổ chức phù hợp nếu provider cần liệt kê |
| Đọc team/member | Organization Members: Read, nếu dùng Org provider |
| Đọc pull request/commit metadata | Chỉ thêm quyền đọc tương ứng nếu plugin thật sự gọi endpoint đó |

Với GitLab, có thể dùng project/group token hoặc token phù hợp với instance. Scope đọc repository/API cần dựa trên endpoint mà provider và plugin sử dụng. Không cấp `write_repository` cho Catalog chỉ để đọc descriptor.

Credential đọc cần được giới hạn:

- Chỉ host SCM được cấu hình.
- Chỉ organization/repository mà portal cần đọc.
- Chỉ quyền read cần thiết.
- Thời hạn và rotation theo chính sách tổ chức.
- Không được dùng làm credential mặc định cho action publish.

### 4.2. Credential ghi cho Scaffolder

Credential ghi cần được thiết kế theo từng thao tác:

| Action trong template | Quyền có thể cần |
| --- | --- |
| Tạo repository trong organization | Endpoint có thể yêu cầu Organization Administration: Write; đây là quyền rộng nên cần cân nhắc phương án cấp repository trước hoặc broker chuyên trách |
| Đẩy source code | Contents: Read/Write hoặc quyền Git repository write tương ứng |
| Tạo branch/commit | Repository contents write |
| Tạo pull request | Pull requests: Read/Write theo API được dùng |
| Tạo workflow file | Workflows: Write ngoài quyền ghi nội dung cần thiết |
| Thay đổi repository settings | Chỉ cấp Administration hoặc quyền cụ thể nếu yêu cầu thật sự cần |

Credential ghi nên:

- Dùng danh tính máy-máy như GitHub App hoặc token dịch vụ được quản lý.
- Giới hạn organization và repository đích.
- Chỉ có quyền cho action mà template được phép thực hiện.
- Được cấp trong backend runtime hoặc credential broker an toàn.
- Không xuất hiện trong template YAML, form input công khai, task log hoặc output.

Một GitHub App có thể được cài trên các repository cụ thể và cấp repository permissions phù hợp. Nếu template cần tạo repository mới trong organization, endpoint của GitHub có thể yêu cầu Organization Administration: Write. Đây là quyền rộng; hãy cân nhắc tạo repository qua một service/broker riêng có allowlist, hoặc yêu cầu quy trình cấp repository trước, rồi chỉ cấp Contents Write cho publisher trên repository đã tạo. Chỉ cấp Organization Administration: Write cho app nếu use case thực sự cần và tổ chức đã chấp nhận phạm vi rủi ro.

### 4.3. Có nên dùng hai GitHub App riêng?

Với production, một thiết kế rõ ràng là:

- **Catalog Reader App:** chỉ có Metadata Read và Contents Read trên các repository cần ingest.
- **Scaffolder Publisher App:** chỉ cài ở organization/repository đích, có quyền tạo repository/ghi source/PR đúng nhu cầu.

Hai app có App ID/private key/installation scope riêng. Điều này giúp audit và thu hồi quyền độc lập. Nếu tổ chức chọn dùng một app với nhiều quyền, hãy đánh giá kỹ việc credential đó được chia sẻ tới những backend consumer nào.

Về nguyên tắc, nếu private key của app ghi được nạp vào cùng backend process, mọi code/plugin có quyền truy cập cấu hình đó có thể trở thành một phần của trust boundary. Tách app là bước hữu ích; để cô lập mạnh hơn, có thể dùng credential broker hoặc backend service riêng chỉ cấp token ghi cho action đã được xác thực/ủy quyền.

## 5. Cấu hình Catalog chỉ đọc

### 5.1. GitHub integration với read-only token

Ví dụ cấu hình minh họa trong root `app-config.yaml`:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_CATALOG_READ_TOKEN}
~~~

Biến `GITHUB_CATALOG_READ_TOKEN` được cấp từ secret manager/runtime và chỉ có quyền đọc repository cần thiết. Nếu dùng GitHub App, cấu hình app theo tài liệu Backstage và cài app với repository permissions chỉ đọc.

### 5.2. GitHub Enterprise

~~~yaml
integrations:
  github:
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_CATALOG_READ_TOKEN}
~~~

Thay host và base URL bằng thông tin instance thật. Token cần được giới hạn trong GitHub Enterprise organization/repository được phép.

### 5.3. GitLab integration

~~~yaml
integrations:
  gitlab:
    - host: gitlab.example.net
      apiBaseUrl: https://gitlab.example.net/api/v4
      token: ${GITLAB_CATALOG_READ_TOKEN}
~~~

Scope cần thiết phụ thuộc GitLab version, provider và endpoint. Nếu một plugin yêu cầu scope rộng như `api`, hãy kiểm tra xem có thể dùng credential read-only hoặc tách chức năng/plugin hay không trước khi cấp quyền.

### 5.4. Kiểm tra Catalog không cần quyền ghi

Sau khi cấu hình:

1. Kiểm tra Catalog đọc được descriptor trong repository được cho phép.
2. Kiểm tra repository ngoài phạm vi không được discovery/đọc.
3. Kiểm tra provider có đọc team/member nếu use case cần.
4. Xác minh token không có quyền tạo repository, ghi contents hoặc tạo workflow.
5. Theo dõi lỗi 401/403 và processing status.

Không kiểm tra quyền chỉ bằng cách đọc một repository thành công. Cần xác nhận credential không thể thực hiện thao tác ghi bằng cách xem permission đã cấp trong SCM hoặc dùng môi trường kiểm thử an toàn.

## 6. Cấu hình Scaffolder chỉ có quyền ghi theo nhu cầu

### 6.1. Tách credential khỏi token Catalog

Không nên cấu hình một token ghi rộng trong `integrations.github` rồi để mọi consumer sử dụng ngầm. Nếu integration token là credential mặc định cho nhiều backend plugin, Catalog có thể vô tình dùng token có quyền ghi.

Một cách thiết kế là dùng GitHub App/credential riêng cho Scaffolder và cấp credential đó chỉ trong đường thực thi publish action. Tùy phiên bản Backstage, built-in action có thể nhận token đầu vào hoặc sử dụng integration credential theo cơ chế riêng. Hãy kiểm tra action implementation và tài liệu của phiên bản đang dùng để biết credential được chọn từ đâu.

### 6.2. Minh họa publish action

Ví dụ template giới hạn host và owner ngay tại trường chọn repository, sau đó truyền URL đã được chọn vào action publish:

~~~yaml
parameters:
  - title: Repository details
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository location
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme-services
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Repository được tạo từ Backstage Software Template
      defaultBranch: main
      repoVisibility: private
~~~

Ví dụ minh họa field picker và action input thường dùng trong Software Templates; kiểm tra schema action của phiên bản đang cài trước khi dùng. **Giới hạn owner trong template không thay thế quyền SCM**: nếu credential có quyền tạo repository ở nhiều organization, một lỗi template/action vẫn có thể mở rộng tác động. Credential phải tự giới hạn phạm vi tại SCM.

Nếu action hỗ trợ truyền token riêng, hãy cấp token từ secret context/backend runtime được bảo vệ, không yêu cầu developer nhập token cá nhân vào form. Không viết token trực tiếp vào YAML template hoặc đặt giá trị secret trong `parameters`.

### 6.3. Custom action hoặc credential broker

Nếu built-in action không cho phép chọn credential tách biệt theo yêu cầu, có thể thiết kế custom action hoặc một backend service trung gian:

1. Xác minh người dùng đã đăng nhập và có permission chạy template.
2. Kiểm tra template ID, owner đích, tên repository và operation nằm trong allowlist.
3. Yêu cầu broker cấp credential ngắn hạn hoặc thực hiện operation thay mặt backend.
4. Broker chỉ cấp quyền trên organization/repository phù hợp.
5. Ghi audit event gồm user, template, repo đích, action và kết quả; không ghi secret.

Broker không nên nhận một URL hoặc organization tùy ý rồi cấp token quản trị. Nó phải kiểm tra allowlist, danh tính, quyền và input đã được chuẩn hóa.

## 7. Giới hạn template và quyền người dùng

SCM credential chỉ là một lớp kiểm soát. Scaffolder cần thêm guardrail để tránh người dùng khai thác template tạo repository ngoài ý muốn.

### Kiểm soát input

- Giới hạn owner/organization bằng danh sách cho phép.
- Validate repository name và loại project.
- Không cho phép user nhập URL tùy ý để publish tới host ngoài dự kiến.
- Giới hạn visibility (private/internal/public) theo chính sách tổ chức.
- Chỉ cho phép chọn template đã được review và duy trì.

### Kiểm soát action

- Chỉ cài các action cần thiết.
- Kiểm tra action nào có thể ghi repository, tạo PR, quản lý secrets hoặc thay đổi settings.
- Không cho template nhận credential tùy ý từ người dùng.
- Review source code của custom action vì action chạy trong backend với quyền SCM.
- Tách quyền template runner và quyền quản trị template nếu permission model yêu cầu.

### Kiểm soát người dùng

Permission framework có thể giới hạn ai được phép tạo task, xem template hoặc chạy một số template/action theo policy. Hãy xác thực user context và dùng permission framework; không suy ra quyền chỉ từ một giá trị form hoặc tên Group do người dùng gửi lên.

~~~mermaid
flowchart TD
  User["Developer"] --> Auth["Authentication"]
  Auth --> Perm["Backstage permission policy"]
  Perm --> Template["Approved Software Template"]
  Template --> Validate["Validate owner/name/visibility"]
  Validate --> Action["Scaffolder publish action"]
  Action --> Credential["Dedicated write credential"]
  Credential --> SCM["Allowed SCM organization/repositories"]
  Validate -. rejected .-> Deny["Task rejected"]
  Perm -. denied .-> Deny
~~~

## 8. Cách kiểm chứng việc tách quyền

Không chỉ kiểm tra rằng template chạy thành công. Cần xác minh cả quyền được phép và quyền bị từ chối.

| Kiểm thử | Credential Catalog | Credential Scaffolder |
| --- | --- | --- |
| Đọc descriptor ở repo được phép | Thành công | Không cần dùng |
| Đọc repo ngoài phạm vi | Bị từ chối/không được discovery | Không cần dùng |
| Tạo repository | Bị từ chối | Chỉ thành công ở owner được phép |
| Ghi source vào repo đích | Bị từ chối | Thành công theo action |
| Tạo workflow | Bị từ chối | Chỉ thành công nếu template được phép và credential có quyền |
| Quản lý organization/repository settings | Bị từ chối | Bị từ chối trừ khi có use case được phê duyệt |

### Kiểm tra cấu hình và audit

1. Xem danh sách GitHub App permissions hoặc token scopes trong SCM.
2. Xác nhận Catalog Reader không có quyền write.
3. Xác nhận Scaffolder Publisher chỉ có installation/repository access đã duyệt.
4. Chạy template thử trong organization/repository sandbox.
5. Thử owner không được phép và xác nhận task bị chặn trước khi gọi SCM.
6. Xem audit log để xác nhận app/bot đúng đã thực hiện thao tác.
7. Kiểm tra task log và backend log không chứa token/private key.
8. Thu hồi credential thử nghiệm và kiểm tra hệ thống báo lỗi rõ ràng.

Không dùng repository production để thử các thao tác phá hủy hoặc ghi ngoài phạm vi. Dùng sandbox và repository test có thể xóa theo quy trình.

## 9. Lưu trữ và vòng đời credential

### Lưu trữ

- Lưu token, App private key, client secret và webhook secret trong secret manager hoặc secret store của runtime.
- Chỉ inject credential cần thiết vào backend/service tương ứng.
- Không commit file `.env`, JSON private key hoặc YAML chứa secret.
- Không truyền secret qua template parameters, task output hoặc log.
- Hạn chế quyền đọc secret trong CI/CD và quyền truy cập cấu hình production.

Ví dụ `.env.example` chỉ chứa tên biến:

~~~dotenv
GITHUB_CATALOG_READ_TOKEN=
GITHUB_SCAFFOLDER_APP_ID=
GITHUB_SCAFFOLDER_PRIVATE_KEY=
GITHUB_SCAFFOLDER_CLIENT_ID=
GITHUB_SCAFFOLDER_CLIENT_SECRET=
~~~

Tên biến chỉ mang tính gợi ý. Secret thực tế cần được cấp bởi secret manager và chỉ consumer cần thiết mới được truy cập.

### Rotation và thu hồi

1. Tạo credential thay thế với quyền tối thiểu.
2. Cập nhật secret manager hoặc broker.
3. Reload/triển khai backend theo quy trình.
4. Kiểm tra Catalog read và Scaffolder write độc lập.
5. Thu hồi credential cũ sau khi xác nhận không còn consumer sử dụng.
6. Kiểm tra audit log và cập nhật inventory.

Nếu credential bị lộ, thu hồi/rotate ngay theo quy trình ứng phó sự cố, kiểm tra audit log và xử lý lịch sử Git/artifact. Xóa secret trong commit mới không loại bỏ secret khỏi lịch sử.

### Audit

Nên ghi nhận:

- Danh tính người khởi chạy task.
- Template ID và phiên bản.
- Organization/repository đích.
- Operation thực hiện.
- Ứng dụng/bot đã dùng để gọi SCM.
- Thời điểm, kết quả và correlation/task ID.

Audit log không được chứa token, private key, client secret hoặc dữ liệu đầu vào nhạy cảm.

## 10. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Dùng một PAT có quyền `repo` cho mọi plugin | Catalog cũng có credential ghi rộng | Tách read credential và write credential |
| Dùng token đăng nhập GitHub làm token backend | Nhầm auth với SCM integration, quyền và vòng đời khó quản lý | Cấu hình credential backend riêng |
| Giới hạn owner trong form nhưng credential có quyền org rộng | Lỗi template/action có thể ghi sang nơi khác | Giới hạn installation/token ở SCM và validate backend |
| Nghĩ `catalog.rules` chặn quyền ghi | Nhầm ingestion rule với SCM authorization | Dùng SCM permission, Backstage permission và action policy |
| Cho user nhập PAT cá nhân vào template | Secret lộ qua form/task/log và khó audit | Dùng app/service credential được quản lý |
| Cấp Administration để tạo repository | Quyền rộng hơn thao tác cần thiết | Chọn repository creation/permission cụ thể nếu endpoint hỗ trợ |
| Không kiểm tra workflow permission | Template publish source được nhưng ghi workflow thất bại | Chỉ thêm Workflows Write khi cần |
| Dùng credential write trong môi trường dev/prod chung | Tăng blast radius | Tách credential và installation theo môi trường |
| Không có audit hoặc rotation | Khó phát hiện lạm dụng, secret tồn tại lâu | Thiết lập owner, expiry, audit và rotation |

## 11. Bài tập thực hành

**Tình huống:** Backstage của tổ chức cần:

- Đọc `catalog-info.yaml` từ 150 repository thuộc organization `acme-services`.
- Cho phép developer chạy template tạo repository private mới trong `acme-services`.
- Template ghi source code và một GitHub Actions workflow.
- Catalog không được phép ghi repository hoặc thay đổi organization settings.

**Yêu cầu:**

1. Thiết kế Catalog Reader App và Scaffolder Publisher App, nêu permission/repository scope của từng app.
2. Mô tả cách cài đặt app và giới hạn installation repository.
3. Viết cấu hình `integrations.github` cho luồng đọc.
4. Thiết kế cách cấp credential ghi riêng cho publish action mà không đưa secret vào template parameter.
5. Giới hạn owner, visibility và repository name trong template/backend.
6. Xác định Backstage permission cần có để developer chạy template.
7. Thiết kế test dương tính và âm tính cho cả hai credential.
8. Lập kế hoạch rotation, revocation và audit.

**Tiêu chí hoàn thành:** Catalog đọc được các repository được phép nhưng không ghi được; Scaffolder tạo được repository và workflow theo template đã duyệt nhưng không thể tác động organization/repository ngoài phạm vi. Mọi thao tác ghi có user/task/app identity để audit.

## 12. Checklist trước khi triển khai

- [ ] Đã tách use case Catalog read và Scaffolder write.
- [ ] Catalog credential chỉ có quyền đọc cần thiết.
- [ ] Scaffolder credential có quyền ghi theo action cụ thể.
- [ ] Repository/organization installation scope được giới hạn.
- [ ] Không dùng token có quyền ghi làm credential mặc định cho toàn bộ backend nếu có thể tránh.
- [ ] Template giới hạn owner, visibility, tên repository và host.
- [ ] Permission framework kiểm soát ai được chạy template.
- [ ] Custom action kiểm tra input và user context ở backend.
- [ ] Secret chỉ được cấp qua secret manager/runtime/broker.
- [ ] Có test quyền được phép và quyền bị từ chối.
- [ ] Audit log ghi actor, template, repo, operation và app identity.
- [ ] Có rotation, revocation và quy trình xử lý credential bị lộ.

## 13. Ghi nhớ

Catalog và Scaffolder là hai luồng SCM có mức rủi ro khác nhau. **Catalog cần credential đọc giới hạn theo repository; Scaffolder cần credential ghi riêng theo operation và đích publish.** SCM permission quyết định backend có thể làm gì với repository; Backstage permission quyết định ai được khởi chạy hành động; template/action policy giới hạn input và workflow. Khi ba lớp được kiểm soát cùng với secret management, audit và rotation, portal có thể hỗ trợ tự phục vụ mà vẫn giữ phạm vi ghi repository ở mức tối thiểu.

## Tài liệu tham khảo

- [Backstage — GitHub Integrations](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Backstage — Scaffolder Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Scaffolder Permissions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-operations/)
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
- [GitHub — Choosing permissions for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app)
- [GitHub — Managing installations](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app)
