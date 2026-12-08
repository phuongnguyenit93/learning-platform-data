# Đánh giá Git Sync theo tính năng và điều kiện hỗ trợ

## 1. Mục tiêu: chọn Git Sync dựa trên năng lực thực tế, không chỉ tên tính năng

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Dashboard bằng mã**, bài này hướng dẫn **đánh giá Git Sync theo các tính năng thực sự hỗ trợ, điều kiện triển khai và giới hạn vận hành**, rồi quyết định có nên áp dụng cho dashboard của đội hay không.

Ví dụ: nhóm nền tảng quản lý 200 dashboard cho checkout, payments và search. Họ muốn:
- Người sửa dashboard trên Grafana UI vẫn có lịch sử Git.
- Dashboard production có thể được review qua pull request.
- CI/CD kiểm tra query, links, datasource UIDs trước khi thay đổi.
- Có thể khôi phục dashboard theo commit.
- Giảm tình trạng dashboard chỉ tồn tại trong cơ sở dữ liệu Grafana.

Git Sync có thể giúp đồng bộ **dashboard và folder** giữa Grafana và Git, bao gồm hướng **Git → Grafana** và, khi có quyền/cấu hình phù hợp, **Grafana UI → Git**. Nhưng Git Sync **không phải công cụ đồng bộ mọi tài nguyên Grafana**. Không thể tự coi việc kết nối repository thành công đồng nghĩa datasources, alert rules, notification policies, permissions và secrets đều đã được version-control.

Kết thúc bài, người học có thể:
1. Phân biệt **Git Sync, file provisioning, dashboard JSON export và CI/CD/API/Terraform**.
2. Kiểm tra **Grafana Cloud/OSS/Enterprise, phiên bản, feature toggles, Git provider và quyền** trước khi chọn Git Sync.
3. Nhận diện workflows hai chiều, direct commit, pull request, branch preview, polling và webhook.
4. Đọc bảng tương thích provider, giới hạn resources, folder depth và các resource chưa được hỗ trợ.
5. Xây quyết định dựa trên nguồn sự thật, bảo mật repo, rollback và quy trình vận hành.
6. Lập kế hoạch migration mà không phá UID, links hoặc quyền hiện có.
7. Kiểm tra dashboard Grafana dùng Prometheus/Loki/Tempo sau đồng bộ, không chỉ nhìn trạng thái “Synced”.
8. Viết checklist thử nghiệm sandbox, negative tests, runbook và kế hoạch fallback nếu tính năng chưa phù hợp.

> **Độ mới thông tin:** Tài liệu chính thức Grafana `latest` được đối chiếu khi soạn bài (ngày 08/12/2026, trang hiện hiển thị Grafana v13.3). Git Sync đang được Grafana tiếp tục phát triển. Các ma trận dưới đây là **mốc kiểm tra**, không phải cam kết mọi môi trường đang chạy cùng phiên bản hoặc cùng entitlement. Với hệ thống pin version, luôn kiểm tra tài liệu đúng version và tính năng đã bật tại runtime.

## 2. Git Sync thực chất là gì?

Git Sync là cơ chế kết nối Grafana với kho Git để quản lý các tài nguyên được hỗ trợ bằng các file định nghĩa (chẳng hạn dashboard JSON) và đồng bộ chúng qua quy trình Git.

```mermaid
flowchart LR
    A["Grafana editor / dashboard UI"] --> B["Git Sync"]
    B --> C["Nhánh Git hoặc Pull Request"]
    C --> D["Review và kiểm tra CI"]
    D --> E["Merge vào nhánh cấu hình"]
    E --> F["Grafana đồng bộ từ repository"]
    F --> G["Dashboard và folder trong Grafana"]
    H["Developer sửa JSON trong Git"] --> C
```

Đây là mô hình **hai chiều** ở phạm vi hỗ trợ:
- Thay đổi trong **Git** được Grafana đồng bộ về nội dung dashboard/folder.
- Thay đổi trên **Grafana UI** có thể được đẩy sang Git dưới dạng commit hoặc pull request tùy tích hợp, quyền và bảo vệ nhánh.
- Một repository có thể là nguồn sự thật cho **provisioned folders** được Git Sync quản lý; các dashboards không provisioned có thể tồn tại bên ngoài vùng đó.

Git Sync không tự động sửa query vì Prometheus đổi metric name, không tạo lại logs Loki đã hết retention và không xuất các spans Tempo bị drop do sampling. Nó quản lý **cấu hình hiển thị và tổ chức dashboard** trong giới hạn tài nguyên được hỗ trợ.

### 2.1. Phân biệt provisioning với quản lý vòng đời

- **Provisioning:** tạo/nạp resource vào Grafana từ nguồn bên ngoài.
- **Git Sync:** vừa nạp resource, vừa tiếp tục quản lý các thay đổi theo vòng đời đồng bộ Git.
- **Unmanaged dashboard:** dashboard tạo/chỉnh ngoài repository sync; không mặc định có file Git hay auto-convert khi bật Git Sync.

Không giả định tất cả dashboards trong Grafana đều lập tức trở thành Git-managed chỉ vì người quản trị cấu hình một repository.

## 3. So sánh Git Sync với các cách quản lý dashboard bằng mã khác

| Cách tiếp cận | Nguồn cấu hình | Chiều thay đổi chính | Điểm mạnh | Giới hạn đáng chú ý |
| --- | --- | --- | --- | --- |
| **Git Sync** | Git repository được kết nối | Git ↔ Grafana UI cho resources được hỗ trợ | Git history, review, PR và workflow ngay trong UI | Chỉ dashboards/folders; hạn chế provider/plan/version |
| **File provisioning truyền thống** | JSON và provider YAML ở local filesystem | File → Grafana | Đơn giản, hợp với image/container/Kubernetes | UI edits không tự ghi ngược file; Git PR nằm ngoài Grafana |
| **CI/CD + Grafana API** | Git/JSON/SDK generated artifacts | Pipeline → Grafana | Chủ động validation, deploy, policy theo tổ chức | Phải tự xây logic drift, API compatibility, rollback |
| **Terraform/GitOps controller** | IaC state/manifest ở Git | Desired state → Grafana | Quản nhiều loại resources và dependencies | Phải quản state/provider permissions, tránh xung đột |
| **Export JSON thủ công** | File snapshot được export | Thủ công hai chiều | Hữu ích để backup/migrate từng dashboard | Không tự sync, dễ stale, phụ thuộc mapping UID/data sources |
| **Library panels / reusable templates** | Cơ chế tái sử dụng bên trong Grafana | Theo tính năng | Tái sử dụng UI; giảm duplication | Không đồng nghĩa Git Sync hỗ trợ “panels” như resource riêng |

Chọn công cụ theo **resource lifecycle và nguồn sự thật**, không theo độ mới của sản phẩm. Nếu tổ chức cần Git-versioning **alert rules, contact points, datasources và credentials** cùng dashboard, Git Sync đơn lẻ hiện **không đủ**. Có thể kết hợp Terraform/API/provisioning nhưng cần phân định trách nhiệm từng resource, tránh hai controller cùng ghi một đối tượng.

## 4. Điều kiện tối thiểu trước khi xem xét triển khai

Theo hướng dẫn hiện hành, cần:
1. Một **Grafana instance** phù hợp: Cloud, OSS hoặc Enterprise.
2. **Quyền quản trị trong Grafana organization/stack** để thiết lập Git Sync repository/connection.
3. Một **Git provider/repository** hỗ trợ cơ chế kết nối đã chọn.
4. Credentials hoặc GitHub App/OAuth/token có quyền phù hợp với workflow.
5. **Kết nối mạng** từ Grafana tới Git provider cho các thao tác pull/push.
6. Nếu muốn **webhook-driven sync** hoặc PR image preview có endpoint nhận callback, phải kiểm tra yêu cầu truy cập mạng từ Git provider vào Grafana.
7. Quyền folder/dashboard cho Editors và Viewers theo mô hình vận hành.
8. Cơ chế review, rollback, backup và giới hạn repository/resources đã được tính trước.

Không bật Git Sync trong production trước khi xác minh phiên bản, repository compatibility, dữ liệu hiện có và điều kiện phục hồi. Những điều kiện “có Grafana + có Git” chỉ là điều kiện bắt đầu, chưa đủ để kết luận áp dụng an toàn.

### 4.1. Bảng kiểm thực tế

| Cần biết | Cách kiểm tra | Kết quả cần ghi |
| --- | --- | --- |
| Grafana edition/plan | About/stack admin/licensing | Cloud Free, Cloud paid, OSS, Enterprise |
| Grafana version | UI/version của server | Ví dụ v12.4.x hoặc v13.x |
| Provisioning Git Sync feature | Administration → General → Provisioning hoặc cấu hình | Có hiển thị/được bật? |
| Git provider | Loại và giao thức | GitHub, GitLab, Bitbucket, Pure Git |
| Authentication | GitHub App, PAT, OAuth... | Đã có quyền đúng scope? |
| Network | Egress, firewall, proxy, webhooks | Pull/push và callback thông? |
| Resource count | Kiểm kê dashboards/folders | Có vượt tier/performance limit? |
| Existing dashboard UIDs | Export/kiểm tra metadata được phép | Có xung đột unmanaged UID? |
| Governance | Branch protection/PR/review | Có quy trình duyệt trước deploy? |
| Security | Repo ACL, token scope, audit | Không mở credentials/data ngoài phạm vi? |

## 5. Theo ấn bản và phiên bản: không dùng thông báo năm 2025 cho mọi năm sau

Git Sync xuất hiện trong các tài liệu Grafana v12 ban đầu dưới dạng **experimental** và từng cần feature toggles như `provisioning`, `kubernetesDashboards`. Tuy nhiên, không nên kết luận “Git Sync chỉ dành cho Enterprise” hoặc “chỉ có GitHub” từ bài viết lúc ra mắt.

Tài liệu chính thức hiện hành ghi:
- **Grafana Cloud:** `provisioning` feature toggle được bật mặc định.
- **Grafana OSS và Enterprise từ v13:** `provisioning` được bật mặc định.
- **Các bản v12.x:** có thể cần enable feature flags và các repository types theo điều kiện của version; không dùng config của v13 để suy tính năng ở v12.0.
- **Pure Git, GitLab, Bitbucket:** hỗ trợ từ **v12.4.x** trong những edition tương ứng; cần xem provider enablement với self-managed v12.4.
- **Provider GitHub:** được hỗ trợ rộng hơn, nhưng các tích hợp nâng cao và Cloud/Enterprise provider choices có khác nhau.

### 5.1. Ma trận quyết định theo phiên bản

| Tình huống | Nhận định |
| --- | --- |
| Grafana OSS v11 hoặc v12 rất cũ | Không giả định Git Sync có mặt hoặc production-ready; kiểm tra release notes đúng version |
| Grafana v12.0–12.3 | Kiểm tra experimental status, toggles và provider subset; thử sandbox |
| Grafana OSS/Enterprise v12.4.x | Kiểm tra `provisioning` toggle và `repository_types`; provider availability khác Cloud |
| Grafana OSS/Enterprise v13+ | `provisioning` bật mặc định theo tài liệu; vẫn cần quyền, provider, kết nối và hạn mức |
| Grafana Cloud | Kiểm tra plan Free/paid, limits, provider và quyền tổ chức; không áp on-prem flags cho Cloud |

**Kết luận:** “Có Git Sync” khác “workflow này được hỗ trợ và phù hợp production”. Luôn nêu cụ thể **edition + version + provider + plan/limits + trạng thái tính năng** khi báo cáo lựa chọn kiến trúc.

## 6. Git providers: đừng đánh đồng GitHub với mọi Git server

Bảng tổng hợp từ trang **Usage and performance limitations** của Grafana v13.3:

| Provider | Cloud | Self-managed OSS | Self-managed Enterprise | Ghi chú |
| --- | --- | --- | --- | --- |
| **GitHub** | Có | Có | Có | Tích hợp nâng cao bằng provider APIs |
| **GitHub Enterprise Server/Cloud** | Có | Không theo bảng provider chuyên biệt | Có | Tùy connectivity/auth |
| **GitLab** | Có | Không theo bảng provider chuyên biệt | Có | Từ v12.4.x |
| **Bitbucket** | Có | Không theo bảng provider chuyên biệt | Có | Từ v12.4.x |
| **Pure Git** | Có | Có | Có | Từ v12.4.x; Git over HTTPS Smart HTTP v2 |

Nếu OSS cần truy cập một GitLab server, có thể xem xét **Pure Git** nếu GitLab server thực sự hỗ trợ giao thức cần thiết; nhưng **không có nghĩa** OSS có mọi tính năng tích hợp GitLab native.

### 6.1. Pure Git: ưu điểm và giới hạn

Pure Git dùng **Git Smart HTTP protocol v2 qua HTTPS**, không dùng provider-specific APIs:
- Có thể đồng bộ dashboard/folder từ repository theo workflow Git cơ bản.
- Có thể hỗ trợ những Git providers tương thích protocol v2, không chỉ nhà cung cấp có tên riêng.
- **Không hỗ trợ SSH transport** hoặc protocol v0/v1.
- Không có webhook-driven instant sync, PR comments/preview integration hay deep links tự động theo provider như enhanced adapters.
- Không phù hợp với Git server chỉ có Git Smart HTTP v1 (một số triển khai Azure DevOps được Grafana nêu là không tương thích).

**Kiểm tra điều kiện giao thức trước khi quyết định.** Chỉ vì `git clone` qua SSH thành công không chứng minh Pure Git mode tương thích.

## 7. Provider authentication và quyền trên repository

Git Sync cần quyền tại **hai hệ thống**:
1. Grafana kiểm soát ai được cấu hình repository và sửa dashboards.
2. Git provider kiểm soát ai/ứng dụng có thể đọc, push, mở PR và tạo webhooks.

Với GitHub, tài liệu hiện hành hướng dẫn các cách như Personal Access Token (PAT), GitHub App hoặc OAuth App. Quyền cụ thể phụ thuộc phương thức và feature, nhưng ví dụ workflow đầy đủ có thể cần:
- Contents read/write.
- Metadata read.
- Pull requests read/write.
- Webhooks read/write cho setup webhook.
- Administration read để kiểm tra branch protection nếu áp dụng.

**Không cấp token rộng chỉ vì muốn “cho chắc”.** Phải dùng đúng quyền mà chế độ setup thực sự cần; quyền tạo webhook/PR khác quyền chỉ pull repository.

Thực hành:
- Ưu tiên GitHub App hoặc danh tính automation chuyên biệt nếu chính sách cho phép.
- Giới hạn token theo một repository/installation và thời hạn hợp lý.
- Không commit PAT, private keys, OAuth secrets vào dashboard JSON hoặc repository.
- Bảo vệ secret trong nơi lưu credential của Grafana và secret manager.
- Áp dụng branch protection, review bắt buộc và CI tests với nhánh production.
- Theo dõi audit ở cả Grafana và Git provider.

Nếu pull được nhưng push/PR không được, kiểm tra **Git credential permissions** thay vì mở mọi quyền ở Grafana. Ngược lại, nếu Editors không có quyền sửa dashboard/folder, thêm GitHub write permission sẽ không sửa được ranh giới Grafana đó.

## 8. Kết nối mạng: polling và webhook là hai đường khác nhau

Theo tài liệu:
- **Pull/push:** Grafana kết nối **ra ngoài** tới Git provider.
- **Webhook:** Git provider kết nối **vào** endpoint Grafana để thông báo thay đổi nhanh.
- **Image rendering/PR previews:** có thể cần renderer service và đường callback phù hợp.

Cơ chế polling vẫn hoạt động nếu không có webhook. Theo phần thiết lập Git Sync ở thời điểm tham chiếu, khoảng mặc định là **300 giây trên Grafana Cloud** và **60 giây trên OSS/Enterprise self-managed**; đây là default có thể cấu hình, không phải cam kết dữ liệu sẽ đồng bộ chính xác sau từng khoảng đó.

```mermaid
flowchart LR
    G["Grafana stack"] -->|"HTTPS pull/push"| R["Git repository"]
    R -->|"Webhook tùy chọn"| G
    G -->|"poll định kỳ nếu không webhook"| R
    V["Users"] -->|"Xem dashboards"| G
```

Các lỗi thường gặp:
- Grafana egress bị chặn bởi firewall/proxy.
- Git server allowlist IP của Grafana Cloud chưa đúng.
- Webhook không reach được Grafana do URL hoặc inbound policy.
- TLS/certificate không tin cậy.
- PAT/GitHub App hết hạn.
- Repository branch/path sai.
- Git server private/internal không được policy cho phép.
- Dùng **Private Data Source Connect/PrivateLink** và lầm tưởng nó cũng định tuyến Git Sync: docs phân biệt Git Sync network path với data source query path.

Nếu không có endpoint inbound public, **không tự kết luận Git Sync không thể dùng**: polling có thể phù hợp, nhưng instant webhook sync không có. Đánh giá yêu cầu độ trễ, bảo mật mạng và provider integration trước.

## 9. Scope hiện hỗ trợ: dashboards và folders, không phải toàn bộ Grafana

Bảng phạm vi cần thuộc lòng:

| Resource/tính năng | Git Sync theo tài liệu hiện hành | Nên quản lý bằng gì nếu chưa hỗ trợ? |
| --- | --- | --- |
| **Dashboards** | Hỗ trợ | Git Sync |
| **Folders** | Hỗ trợ | Git Sync |
| **Panel nằm trong dashboard JSON** | Đồng bộ như nội dung dashboard | Không phải resource panel độc lập |
| **Library panels / standalone panel resource** | Chưa được liệt kê là resource được Git Sync quản lý riêng | Xác minh feature; cân nhắc API/IaC |
| **Data sources** | Chưa hỗ trợ trong Git Sync | Provisioning/Terraform/API |
| **Alert rules** | Chưa hỗ trợ trong Git Sync | Alerting provisioning/API/Terraform |
| **Contact points / notification policies** | Chưa hỗ trợ trong Git Sync | Alerting provisioning/API/Terraform |
| **User/team/folder permission assignments** | Permissions không sync qua Git | Quản lý Grafana/RBAC/IaC riêng |
| **Secrets/backend credentials** | Không quản lý qua dashboard Git Sync | Secret manager/IAM/backend config |

Đừng quảng bá “Git Sync đồng bộ cấu hình quan sát end-to-end” khi chỉ kiểm soát dashboard/folder. Các dashboard có thể query Prometheus/Loki/Tempo nhưng **datasource UIDs và credentials** vẫn là dependency phải được provision/quản lý riêng.

### 9.1. Tại sao không được bỏ qua datasource UID?

Một dashboard JSON có tham chiếu tới `prom-prod`. Git Sync có thể đẩy dashboard sang một Grafana stack không có UID đó, làm panel hiển thị No data/datasource not found dù sync “thành công”.

Tương tự, Loki `loki-prod` và Tempo `tempo-prod` phải tồn tại và user có quyền tương ứng. Dashboard variables, derived field links, trace lookup, data links và alert panels còn phụ thuộc data schemas/permissions thực tế. **Git Sync kiểm soát cấu hình dashboard, không bảo đảm mọi dependency tồn tại ở đích**.

## 10. Giới hạn dung lượng/quota: đọc đúng tier

Tài liệu Grafana v13.3 nêu các giới hạn/giá trị mặc định sau:

| Triển khai | Số repository connections | Resources mỗi repository | Ý nghĩa |
| --- | ---: | ---: | --- |
| **Grafana Cloud Free** | 1 | 20 | Giới hạn theo tier |
| **Grafana Cloud các tier khác** | 10 | 1.000 | Giới hạn theo tier/stack; hỏi Support nếu cần |
| **Self-managed OSS** | 10 mặc định | Không giới hạn mặc định | Có thể chỉnh cấu hình, nhưng phải xét hiệu năng |
| **Self-managed Enterprise** | 10 mặc định | Không giới hạn mặc định | Có thể chỉnh cấu hình, nhưng phải xét hiệu năng |

Đây là **snapshot giới hạn theo tài liệu tham chiếu**, không phải định mức vĩnh viễn. Với self-managed:
- `[provisioning] max_repositories` kiểm soát số connections.
- `max_resources_per_repository = 0` thường biểu thị không đặt giới hạn số resource mặc định.
- “Không giới hạn mặc định” **không** có nghĩa máy chủ sẽ chịu được số resource vô hạn.
- Tài liệu khuyên **không sync hơn khoảng 1.000 resources/connection** vì tăng database load và thời gian đồng bộ.
- Với Cloud, limits tùy tier; không chỉnh trực tiếp bằng `grafana.ini`.

Ví dụ đội có 240 dashboards và 20 folders:
- **Cloud Free 20 resources/repository** không đáp ứng toàn bộ chỉ bằng một connection.
- **Cloud paid 1.000/resources connection** có thể đáp ứng về số lượng, nhưng vẫn cần kiểm tra tốc độ sync, branch strategy, owners và security.
- **Self-managed không hard cap** có thể đồng bộ 260 resources, nhưng phải benchmark trong staging trước khi quyết định production.

Không ước tính chỉ theo số dashboards; **folders cũng là resources** liên quan trong Git Sync.

## 11. Giới hạn folder depth và compatibility

Theo bảng giới hạn hiện hành:
- Git Sync hỗ trợ **tối đa 4 cấp nested folders** trong một repository.
- Một số dashboards/folders được hỗ trợ về mặt resource type nhưng có **data format không tương thích** ở self-managed OSS/Enterprise; sync có thể bị chặn.
- **Full-instance sync** còn được tài liệu mô tả là **experimental**.
- Việc migrate một lượng lớn resources có thể làm tăng tải hoặc có cửa sổ chưa export đầy đủ mọi thay đổi.
- Tình trạng các tính năng có thể được thay đổi bởi migrations/release mới.

Ví dụ:
```text
root/
  teams/
    commerce/
      checkout/
        production/
          overview/
            dashboards/
```

Nếu thiết kế dùng nhiều cấp folder, kiểm tra việc tính số levels theo convention thực tế của repository và giới hạn version. Không cố nới folder depth bằng đổi tên folder thành chuỗi có dấu `/`; điều đó không thay thế một kiến trúc quản lý thư mục rõ ràng.

### 11.1. “Hỗ trợ resource” chưa đồng nghĩa “import mọi JSON”

Một dashboard có thể thuộc loại được hỗ trợ nhưng dùng data model/schema chưa tương thích, plugin thiếu hoặc UID xung đột. Trước migration:
1. Lấy danh sách resources và UIDs hiện có.
2. Kiểm tra file format của phiên bản Grafana.
3. Test import/sync một dashboard mẫu.
4. Xem job status/errors, không chỉ đếm files trong Git.
5. Đối chiếu runtime dashboards/folders thực sự tạo ra.

## 12. Branch protection: direct commit và pull request khác nhau

Một Git Sync setup có thể chọn workflow tùy repository và cấu hình:
- **Direct commit:** Editor được phép save thay đổi và push vào nhánh cấu hình theo policy.
- **Pull request:** Thay đổi tạo nhánh/PR, reviewer duyệt và merge theo branch protection, sau đó nhánh cấu hình được đồng bộ lại.
- **Branch preview:** người sửa/reviewer có thể thấy phiên bản chưa merge trên một nhánh/PR (nếu provider integration hỗ trợ).
- **Git-originated change:** developer sửa file JSON trong Git, tạo PR, chạy CI rồi merge; Grafana poll/webhook sync kết quả.

Ví dụ luồng production:

```mermaid
flowchart TD
    A["Editor sửa Checkout dashboard"] --> B["Save -> branch/PR"]
    B --> C["CI: JSON/schema + policy + review"]
    C --> D{"Review đạt?"}
    D -->|Có| E["Merge protected branch"]
    D -->|Không| F["Sửa dashboard / PR"]
    F --> C
    E --> G["Grafana pull + apply"]
    G --> H["Kiểm tra runtime metrics/logs/traces"]
```

**Không coi “Save trên UI” luôn đồng nghĩa đã publish vào production.** Với branch protection, thay đổi có thể đang ở preview, người khác vẫn nhìn thấy bản trên configured branch. Người trực ca cần biết mình đang xem production branch hay preview context.

Không khẳng định Pure Git có cùng trải nghiệm PR preview/comments như GitHub enhanced integration; các tính năng phụ thuộc provider API.

## 13. Quyền Grafana và quyền Git provider là hai hệ độc lập

Git Sync yêu cầu quyền ở cả hai nơi:

| Vai trò | Grafana | Git provider |
| --- | --- | --- |
| **Provisioning Admin** | Cấu hình repository/connection, kiểm tra jobs và sync | Credential/app đủ quyền cần cho thao tác |
| **Folder/dashboard Editor** | Sửa resources được cấp quyền | Có thể push/PR qua workflow Git Sync mà không cần quản lý repository config |
| **Viewer** | Xem provisioned dashboards được cấp quyền | Không mặc định được ghi Git |
| **Automation/deployer** | Chỉ tác vụ theo API/RBAC cần thiết | Access token/app scope hẹp |

Theo tài liệu Git Sync permissions hiện hành:
- **Administrators** cấu hình repository/connection, manual pull sync và xử lý orphan resources.
- **Editors** có thể thay đổi dashboards/folders trong phạm vi được cấp quyền; có thể push changes hoặc mở PR thông qua jobs.
- **Viewers** chủ yếu xem resource được cấp quyền.
- Với Enterprise/Cloud có **fine-grained RBAC**, các actions như `provisioning.repositories:write`, `provisioning.jobs:create` hoặc `dashboards:write` có thể giúp tinh chỉnh permissions theo scope.

**Quyền folder/dashboard không được đồng bộ qua Git.** Cùng một Git repository dùng cho dev và production không có nghĩa Viewer permissions hai Grafana instances giống nhau. Phải cấu hình quyền tương ứng trong mỗi instance.

### 13.1. Không cho CI hoặc Editor quyền quá rộng

- Có quyền push dashboard không đồng nghĩa cần quyền tạo datasource hoặc quản trị users.
- Có quyền chỉnh dashboard có thể khiến queries tham chiếu dữ liệu nhạy cảm; dữ liệu vẫn phải được bảo vệ ở datasource/backend.
- Một GitHub token có scope repository rộng có thể làm tăng blast radius nếu lộ.
- Viewer thấy preview nhưng không thể tự tạo PR nếu không có quyền resource/job.
- Branch protection phải được thực thi ở Git provider, không chỉ bằng quy ước trong team.

## 14. Vấn đề quan trọng khi migrate dashboard cũ

**Không được tự động import/take ownership một dashboard unmanaged trùng UID**.

Theo tài liệu Grafana, Git Sync **không thể nhận ownership** của một resource khi đã có unmanaged resource **cùng UID** trong Grafana. Migrating có thể cần import tool, export JSON, commit file hoặc CLI `gcx` theo đường được hỗ trợ. Xóa resource cũ để giải quyết xung đột UID có thể gây rủi ro với folder links, references và người dùng đang mở dashboard.

Quy trình chuẩn bị:
1. Inventory dashboards/folders và UIDs đang có.
2. Tạo mapping: resource hiện tại → file Git → owner/team → datasource UIDs.
3. Xác nhận nguồn sự thật trước/sau migration.
4. Backup JSON và quyền folder/dashboard riêng nếu cần.
5. Thử một nhóm nhỏ trên sandbox/staging.
6. Kiểm tra UIDs và links giữa dashboard trước khi thay ownership.
7. Tổ chức cutover window và freeze edits nếu cần.
8. Không delete dashboard production chỉ vì Git Sync báo trùng UID mà chưa có phương án khôi phục.
9. Theo dõi job status và rollback plan.

Đừng lầm tưởng “file JSON tồn tại trong Git” là “Grafana đã quản lý đúng dashboard đó”. Cần đối chiếu UID, folder và trạng thái provisioned/runtime.

## 15. Git Sync không phải nút khôi phục mọi phiên bản trong UI

Theo trang **Usage and performance limitations**, tại thời điểm tham chiếu:
- **Restore resources từ Git Sync UI chưa được hỗ trợ.**
- Cách thay thế là **khôi phục dashboard trong repository** (ví dụ một PR/revert commit), để Grafana đồng bộ bản đã phục hồi.
- Git history là nền tảng review/rollback, nhưng restore production cần tuân thủ branch protection và xác minh runtime.

Ví dụ xem lịch sử và tạo PR rollback trên bản sao repo được phép:

```bash
git log --oneline -- dashboards/checkout-overview.json
git diff <good-commit> <current-commit> -- dashboards/checkout-overview.json
git revert <bad-commit>
```

Các placeholders `<good-commit>`, `<current-commit>` và `<bad-commit>` không phải mã commit có thể chạy nguyên xi. `git revert` tạo commit đảo ngược để review; không dùng `git reset --hard` trên branch chung như một cách rollback mặc định.

Sau merge:
- Chờ polling/webhook và xác nhận sync job thành công.
- Reload dashboard, so UID/panels/variables.
- Xác minh PromQL/LogQL/TraceQL và data links dùng đúng datasource.
- Kiểm tra Viewer permissions và trạng thái Alerting **riêng**, không suy theo dashboard sync.

Một dashboard có thể đã revert thành công trong Git nhưng Grafana vẫn đang hiển thị bản cũ nếu sync thất bại, branch/path sai hoặc controller đang chạy một repository khác.

## 16. Quy trình thiết lập Git Sync qua UI trong môi trường thử nghiệm

Tại thời điểm tài liệu tham chiếu, người quản trị có thể đi theo giao diện **Administration → General → Provisioning** và thực hiện:

1. Xác minh tính năng Git Sync đang khả dụng trên edition/version.
2. Chọn provider: GitHub, GitHub Enterprise, GitLab, Bitbucket hoặc Pure Git theo ma trận.
3. Kết nối bằng credential/token/app được phê duyệt.
4. Chọn **repository URL, branch và path/subdirectory** chứa tài nguyên.
5. Chọn nơi hiển thị provisioned folder trong Grafana.
6. Xem resource count/compatibility và các cảnh báo migration.
7. Bắt đầu synchronization trong **sandbox hoặc staging**.
8. Kiểm tra danh sách dashboards/folders và trạng thái sync.
9. Thiết lập thêm lịch sync, read-only, direct push, PR hoặc previews nếu provider hỗ trợ.
10. Kiểm tra thực tế cả hai chiều và ghi lại cấu hình cuối cùng.

### 16.1. Những cài đặt không được xem nhẹ

| Tùy chọn | Ý nghĩa | Điều cần quyết định |
| --- | --- | --- |
| **Branch** | Nhánh nguồn được Grafana theo dõi | Nhánh main/prod riêng? Ai có quyền merge? |
| **Path** | Phần repository chứa resource | Có đụng tài nguyên thuộc team khác? |
| **Sync interval** | Chu kỳ polling tự động | Chấp nhận độ trễ bao lâu, DB load thế nào? |
| **Read only** | Không cho sửa resources trên Grafana UI | Tổ chức muốn Git-only hay bidirectional? |
| **Enable pull request option** | Cho workflow PR khi Save | Review bắt buộc hay tùy chọn? |
| **Enable push to configured branch** | Cho phép direct commits khi điều kiện hợp lệ | Có xung đột branch protection không? |
| **Generate dashboard previews** | Tạo PR preview/image | Renderer và truy cập ngoài có đáp ứng không? |

Trong trang thiết lập hiện hành, **sync interval mặc định được nêu 300 giây trên Grafana Cloud và 60 giây trên OSS/Enterprise self-managed**. Các trang giới thiệu khác có thể mô tả 60 giây như default chung; nên ưu tiên **giá trị thực trong UI/config của stack đang dùng** thay vì khẳng định một default bất biến.

### 16.2. Read-only hay bidirectional?

**Read-only** hợp với mô hình:
- Developers đổi JSON trong Git, PR review rồi merge.
- Grafana là nơi đọc dữ liệu và hiển thị dashboard.
- Không muốn người chỉnh UI vô tình push cấu hình production.

**Bidirectional** hợp khi:
- Team dùng panel editor Grafana để thiết kế.
- Muốn mọi Save tạo commit/PR.
- Có quyền Editor/folder phù hợp, PR approvals và xử lý conflict.
- Có người sở hữu repository và quy trình review.

Không bật direct push vào protected production branch chỉ để bỏ qua review. Cũng không chọn read-only nếu quy trình công việc thực sự đòi editors làm dashboard bằng UI nhưng chưa có đường xuất thay đổi về Git.

## 17. Thiết lập bằng Terraform hoặc Grafana CLI: kiểm soát hạ tầng tốt hơn

Tài liệu Grafana hỗ trợ thiết lập Git Sync qua **UI, Terraform hoặc as-code** bằng Grafana CLI `gcx` / application platform resources. Với Terraform, repo connection và Git provider credentials là những resources cần quản lý theo schema/version tương ứng.

Theo trang Terraform Git Sync được tham chiếu, môi trường có thể yêu cầu **Terraform 1.11+** và provider Grafana có version đủ mới (tài liệu ví dụ `grafana/grafana >= 4.28.1`). Không xem con số đó là tối thiểu vĩnh viễn; pin và kiểm tra provider schema trước khi viết plan.

Các thành phần phải xét:
- Git **Connection**: danh tính/credential để kết nối provider.
- Git **Repository**: URL, branch/path, sync settings và target folder.
- Grafana **service account token**: quyền phù hợp để tạo/sửa provisioning resources.
- Secret manager và CI state/backend encryption.
- Grafana Cloud `stack_id` khác self-managed `org_id` trong một số workflows.

Bảng mô tả khai báo, **không phải Terraform HCL deploy được**:

```text
connection:
  provider = GitHub App
  secret   = secret-manager://grafana/git-sync/checkout
repository:
  url      = github.com/example/observability-dashboards
  branch   = main
  path     = apps/checkout
  target   = folder checkout-observability
  mode     = PR-reviewed
```

Nếu dùng Terraform quản lý Git Sync repository, không để cùng CI pipeline đồng thời import và ghi đè dashboard JSON qua một controller khác mà không phân quyền ownership. Quản lý **một resource bằng nhiều automation controllers** có thể tạo vòng lặp ghi đè/trạng thái bất định.

### 17.1. Khi nào chọn UI và khi nào chọn IaC?

- **UI sandbox:** phù hợp thử nghiệm, đào tạo, kiểm tra tính năng thực tế.
- **Terraform/gcx:** phù hợp triển khai lặp lại nhiều environments/organizations và review cấu hình đồng bộ.
- **File provisioning:** phù hợp container/local path khi không cần Git Sync hai chiều.
- **CI + API:** phù hợp khi cần kiểm soát toàn quy trình validation/deploy hoặc resources ngoài phạm vi Git Sync.

Bất kể phương thức nào, lưu các quyết định **owner, token, branch, data sources, permissions và rollback** trong tài liệu vận hành được kiểm soát.

## 18. Thiết kế cấu trúc repository: một nguồn sự thật dễ review

Một cấu trúc ví dụ cho dashboard của nhóm ứng dụng:

```text
observability-dashboards/
├── README.md
├── apps/
│   ├── checkout/
│   │   ├── overview.json
│   │   ├── payments-dependency.json
│   │   └── notes.md
│   ├── catalog/
│   │   └── overview.json
│   └── search/
│       └── overview.json
├── platform/
│   ├── ingress-overview.json
│   └── cluster-health.json
└── ci/
    └── validation-guide.md
```

Đây là mô tả cấu trúc repository cho người học, **không phải cam kết Git Sync chấp nhận mọi file bất kỳ** trong folder được cấu hình. Git Sync đọc resources theo format/resource conventions nó hỗ trợ. Không đặt markdown policy files trực tiếp trong phần path sync nếu cơ chế chỉ chấp nhận file resources nhất định; tách phần tài liệu/CI khỏi path sync khi cần.

### 18.1. Cách chọn số repository connections

Một repository cho từng microservice có ưu điểm ownership rõ, nhưng dễ vượt giới hạn connections của Cloud tier. Một repository khổng lồ có thể giảm số connections nhưng tăng blast radius, số resources và thời gian sync.

Mô hình cân bằng:
- Một repo cho một domain/team với ownership ổn định.
- Subdirectory mỗi service, nếu cấu trúc Git Sync target hỗ trợ.
- Tách dev/staging/prod theo branch hoặc repository/connection tùy chính sách.
- CI review theo thay đổi trong path có trách nhiệm.
- Không để token của một nhóm có write access ngoài phạm vi cần thiết.
- Đo đồng bộ khi repository tiến gần ngưỡng hiệu năng.

**Một repository per service** không mặc định tốt hơn **một repository per team**. Quyết định dựa trên quotas, review ownership, latency và blast radius.

## 19. Quản lý dashboard UID và datasource references khi Git hóa

Một file dashboard có thể chứa:
- `uid`: định danh dashboard dùng bởi links/URLs.
- `title`, `tags`, `panels`.
- `templating`/variables.
- Datasource refs theo `type` và `uid`.
- Panel IDs, data links, transformations và field overrides.
- Metadata schema/version phụ thuộc format Grafana.

Ví dụ JSON **rút gọn minh họa, không phải dashboard hoàn chỉnh và không đưa thẳng vào sync**:

```json
{
  "uid": "checkout-overview",
  "title": "Checkout · Overview",
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP 5xx ratio",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-prod"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\",status=~\"5..\"}[5m]))"
        }
      ]
    }
  ]
}
```

Query trong ví dụ trên là **số lỗi/giây, không phải tỷ lệ 5xx**: title cố tình tạo một lỗi dễ phát hiện để luyện validation. Muốn ra tỷ lệ, phải có denominator tổng requests cùng scope rồi nhân 100. Đây là minh họa vì sao CI/PR review không thể chỉ kiểm tra JSON parse thành công.

### 19.1. Những tình huống cần review trước merge

- UID bị đổi: dashboard links có thể đứt hoặc trùng resource.
- Panel ID đổi: panel links/annotations có thể không còn đúng.
- Datasource UID `prom-prod` không có ở staging.
- Loki/Tempo UIDs chưa provision, làm data links lỗi.
- Query đổi `status` thành `http_status` nhưng metric không có label đó.
- Dashboard variable `environment` default là production dù file được sync vào staging.
- Giao diện hiển thị ms nhưng PromQL latency trả seconds.
- Dashboard folder permission chưa được cấp tại Grafana instance đích.

Git version-control giúp phát hiện **diff cấu hình**, còn query semantic correctness và effective access phải kiểm tra bổ sung.

## 20. CI checks nên kiểm tra gì trước PR merge?

Có thể thiết kế pipeline theo độ sâu kiểm tra:

| Tầng | Kiểm tra | Ví dụ |
| --- | --- | --- |
| **Syntax** | JSON parse, encoding, schema cơ bản | Không có JSON lỗi |
| **Structure** | UID/title, panel IDs, mandatory fields | UID ổn định, panel ID không vô ý trùng |
| **Conventions** | Naming, units, labels, variable naming | `service`, `environment` nhất quán |
| **Datasource references** | Datasource UIDs hợp lệ theo môi trường đích | Prometheus/Loki/Tempo mapping |
| **PromQL/LogQL/TraceQL** | Cú pháp và logic truy vấn trên datasource thử nghiệm | Rate, 5xx denominator, histogram buckets |
| **Drilldown links** | Data links, variable interpolation, trace ID links | Không trỏ prod ↔ staging |
| **Security** | Không chứa token/secret, URLs nhạy cảm, public exposure | Quét repo và policy review |
| **Render/smoke** | Dashboard mở, panels không lỗi | Screenshot/renderer hoặc browser test |
| **Operational behavior** | Sync, permissions, rollback, Viewer access | Negative/positive controls trong staging |

Một pipeline tối thiểu có thể chạy các lệnh **chỉ đọc/kiểm tra** trên bản sao repo:

```bash
git diff --check
git status --short
git diff -- dashboards/
```

`git diff --check` chỉ giúp phát hiện lỗi whitespace trong patch, **không** chứng minh dashboard valid. Với query semantic, có thể kiểm tra trên Prometheus/Loki/Tempo sandbox, dùng test fixtures, dashboards-as-code SDK hoặc công cụ nội bộ đã được phép. Không chạy queries production ngoài phạm vi cấp quyền chỉ để chứng minh PR.

### 20.1. Smoke test phải đo điều gì?

Với dashboard Checkout:
- RPS đúng đơn vị req/s và không âm do sai counter reset handling.
- Error ratio = 5xx numerator / total denominator cùng scope.
- p95 từ histogram buckets nếu metric có buckets.
- Variables service/environment/region được interpolate đúng.
- Loki Logs panel dùng selectors thuộc đúng tenant.
- Tempo trace link gửi **trace ID**, không phải span ID.
- Dashboard width/mobile legend không che panel critical.
- Viewer có quyền đọc data sources cần thiết.

Với một dashboard mới, “tất cả panels có dữ liệu” cũng không phải điều kiện tuyệt đối: một panel Alerts có thể không có sự kiện vì hệ thống khỏe. Phải phân biệt **No data hợp lệ** và query lỗi/permission denied.

## 21. Theo dõi Git Sync: sync status chưa phải data correctness

Sau setup, theo tài liệu Grafana có thể vào **Administration → General → Provisioning → Repositories** để xem:
- Repository/connection status.
- Sync jobs và lịch sử thao tác.
- Thống kê, health và kết quả pull.
- Tình trạng webhook.
- Số resources và files liên quan.
- Lỗi auth, conflict, incompatible resources.

Mỗi lần triển khai dashboard nên xác minh **ba trạng thái khác nhau**:

| Trạng thái | Câu hỏi |
| --- | --- |
| **Git state** | Commit/PR mong muốn đã merge vào đúng branch/path chưa? |
| **Grafana sync state** | Repository pull/apply job đã hoàn tất không lỗi chưa? |
| **Runtime dashboard state** | UID/panels/queries/variables trên Grafana đang là nội dung đúng chưa? |

Nếu PR đã merge nhưng dashboard chưa đổi, kiểm tra sync interval, webhook, branch/path, credentials và job errors. Nếu sync job thành công nhưng panel No data, kiểm tra datasource UIDs, Prometheus/Loki/Tempo data schema và permissions.

Không khẳng định “Git Sync đảm bảo strong consistency tức thời” khi cơ chế còn polling, webhook, multi-system network và các trạng thái lỗi.

### 21.1. Metrics vận hành Git Sync

Khi triển khai production, đội nền tảng nên theo dõi:
- Tỷ lệ sync jobs thành công/thất bại.
- Thời gian từ merge tới runtime update.
- Số resources bị block bởi incompatibility/conflict.
- Kết nối Git provider/token sắp hết hạn.
- Tác động tới Grafana database CPU/storage.
- Số PR bị từ chối do schema/security policy.
- Tần suất cần rollback và nguyên nhân.

Tùy edition, phải tự xây dashboard/logging/alerts cho các chỉ số này nếu Grafana không cung cấp metric chuyên biệt. **Không tự bịa tên metric nội bộ của Git Sync** khi chưa nhìn thấy exposition thực tế.

## 22. Bảo mật: dashboard JSON không nên chứa bí mật

Một repository dashboard có thể làm lộ:
- Hostname và service topology.
- Query PromQL/LogQL chứa customer identifiers.
- Data links sang hệ thống nội bộ.
- Tên tenant/environment.
- Sensitive annotations hoặc hard-coded filter.
- URL kèm token trong query parameters.
- Datasource UID và internal route names.

Quy tắc:
1. **Không commit access token/password/private key** trong dashboard JSON, Git credentials, screenshots hoặc PR comments.
2. Dùng credential management của Grafana/Git provider và secret store.
3. Đặt repo private nếu nội dung không nên công khai; dùng least-privilege read/write roles.
4. Bật branch protection và reviews với protected/prod branches.
5. Xem Git Sync connection token là tài sản có quyền ghi cấu hình dashboards, không chỉ đọc.
6. Kiểm tra quyền đối với **PR previews/image rendering**; ảnh chụp dashboard có thể chứa dữ liệu production.
7. Không dùng Git repo ACL thay cho Grafana folder/dashboard/datasource/backend RBAC.
8. Không dùng dashboard variables hoặc read-only display làm cơ chế cô lập tenant.
9. Giám sát audit changes, token rotation và tài khoản automation.
10. Kiểm tra liệu dashboards trên nhiều Grafana instances có quyền Viewer khác nhau dù dùng chung Git repo.

Git Sync có thể tạo history minh bạch, nhưng cũng có thể tạo **một kho thông tin nhạy cảm tập trung**. Review repository visibility và compliance trước khi sync nhiều nguồn production.

## 23. Git Sync không đồng bộ permissions: một nguồn drift quan trọng

Theo trang Git Sync permissions:
- **Folder/dashboard permissions được quản lý tại Grafana**, không sync vào Git.
- Các Grafana instances cùng dùng một repo **có thể có quyền khác nhau**.
- Dashboard/folder editing phụ thuộc effective permissions của user.
- Admin quản Git Sync repository/connection, Editor thường chỉ sửa resources mà họ được quyền chỉnh.
- Fine-grained RBAC ở Enterprise/Cloud cung cấp phạm vi actions/scopes chi tiết hơn khi có entitlement.

Ví dụ:
- Dev stack cho tất cả Editors xem dashboard Checkout.
- Prod stack chỉ team Checkout và SRE có quyền.
- Cả hai cùng sync một file `checkout-overview.json`.
- Git Sync thành công không thay đổi cấu hình RBAC prod/dev.

Khi rollout, cần danh sách owners của **Grafana permissions**, **datasource permissions**, **Git provider permissions**, **backend tenancy** riêng biệt. Một PR đổi dashboard không thể tự chặn người đang có quyền query datasource rộng ở Grafana/backend.

## 24. Nhiều môi trường và nhiều Grafana stacks: không coi “chung Git” là đủ

Mẫu triển khai phổ biến:

```mermaid
flowchart TD
    G["Git: dashboards repo"] --> D["Staging Grafana"]
    G --> P["Production Grafana"]
    I["IaC: datasource/permissions config"] --> D
    I --> P
    D --> SD["Prometheus/Loki/Tempo staging"]
    P --> PD["Prometheus/Loki/Tempo production"]
```

Với mỗi môi trường cần kiểm tra:
- Chọn branch/path và ownership phù hợp.
- Đảm bảo không có **hai connections/controllers** cùng sở hữu một dashboard UID trong một instance.
- Mapping datasource UIDs nhất quán hoặc có quá trình render/env substitution được kiểm chứng.
- Variables default không để `environment="prod"` trên staging.
- Folder/dashboard permissions được áp riêng.
- Plugins và Grafana schema tương thích.
- Rollback branch riêng không gây cập nhật đồng thời ngoài ý muốn nhiều stacks.
- Đảm bảo PR previews không query dữ liệu production nhạy cảm trái policy.

### 24.1. Một repo, nhiều branch hay nhiều repo?

Không có một câu trả lời cố định:
- **Một repo + hai branches** có thể phù hợp release promotion, nhưng cần kiểm soát merge/cherry-pick.
- **Một repo + subdirs** dễ chia teams, nhưng cần đảm bảo Git Sync path ownership và giới hạn folder depth.
- **Hai repos** tách rõ trust boundary, nhưng tăng connection count và overhead.
- **Một pipeline tạo JSON theo môi trường** có thể cần nếu datasource UIDs/schema khác, nhưng phải review generated output.

Chọn mô hình mà **ai cập nhật production và vì sao** được thể hiện bằng audit trail rõ ràng.

## 25. Chọn Git Sync khi nào, chọn giải pháp khác khi nào?

| Nhu cầu | Git Sync có phù hợp? | Điều kiện quyết định |
| --- | --- | --- |
| Dashboard edits trên UI phải lưu lại vào Git | Rất phù hợp | Bidirectional provider, quyền Editor, PR/direct commit policy |
| Review dashboard qua PR trước production | Phù hợp | Enhanced integration/branch protection hoặc workflow Git thủ công |
| Chỉ cần deploy dashboard JSON từ container image | Không bắt buộc | File provisioning có thể đơn giản hơn |
| Muốn đồng bộ cả datasources + alert rules + users | **Không đủ nếu dùng một mình** | Kết hợp IaC/API/provisioning khác |
| Grafana OSS cũ không có Git Sync | Không | Upgrade hoặc file provisioning/CI |
| Git server chỉ hỗ trợ SSH/HTTP v1 | Pure Git không phù hợp | Chọn provider tương thích hoặc pipeline khác |
| Muốn quản lý 1.200 dashboards trong một Cloud Free repo | Không | Vượt giới hạn; thay tier/kiến trúc |
| Không thể cho Git provider webhook gọi Grafana | Vẫn có thể | Polling, chấp nhận trễ và kiểm tra egress |
| Tổ chức bắt buộc reviewer phê duyệt | Phù hợp khi được thiết lập | PR mode, branch protection, CI gates |
| Dashboard phải immutable ở production | Có thể phù hợp | Read-only + Git-originated deploy |
| Team muốn thử nghiệm nhanh một dashboard | Có thể chưa cần | Sandbox UI + export JSON |
| Migrate nhiều dashboard unmanaged trùng UID | Cần kế hoạch | Không được take ownership khi conflict UID |
| Cần rollback trong UI bằng một nút | Chưa phù hợp theo docs | Rollback qua Git PR/revert |
| Cần đồng bộ quyền folder giữa 3 stacks | Git Sync không làm việc này | Policy/IaC riêng |

**Gợi ý lựa chọn:** Bắt đầu bằng “tài nguyên nào phải được quản lý?”, rồi “ai chỉnh nó?”, “cần review ra sao?”, “có provider/version/plan phù hợp không?”, cuối cùng mới là “dùng Git Sync hay file provisioning/API?”.

## 26. Case study: ba đội, 260 resources và hai lỗi triển khai

### 26.1. Bối cảnh

Tổ chức giả định có:
- 240 dashboards ứng dụng.
- 20 folders.
- Grafana Cloud Free đang dùng cho pilot.
- GitLab self-managed làm Git provider.
- Mục tiêu: UI edits → Git review → production; query Prometheus/Loki/Tempo.

### 26.2. Đánh giá ban đầu

| Câu hỏi | Dữ liệu từ scenario | Kết luận |
| --- | --- | --- |
| Có vượt Cloud Free resource limit không? | 260 resources muốn sync | **Có**, 20 resources/repo và 1 connection của Cloud Free không đủ |
| Có cần GitLab enhanced integration không? | Muốn native PR comments/previews | Cần kiểm tra provider enhanced trên Cloud và permissions |
| GitLab có hỗ trợ Pure Git HTTP v2 không? | Chưa xác minh | Chưa thể chọn Pure Git chỉ bằng tên provider |
| Có datasource/alert rules cần Git hóa không? | Có | Git Sync không hỗ trợ chúng trực tiếp |
| Có UID conflict không? | 240 dashboards đã tồn tại unmanaged | Cần inventory và migration plan |
| Có thể rollback từ Git Sync UI không? | Team mong muốn | Theo docs đang tham chiếu, **chưa**; dùng Git revert/PR |
| Có thể triển khai ngay production không? | Chưa có staging test | Không nên |

**Không** kết luận “Git Sync không phù hợp toàn tổ chức” chỉ vì Cloud Free không đủ. Tính năng có thể phù hợp trên tier khác/kiến trúc khác sau khi tính quota, provider và rủi ro.

### 26.3. Đề xuất lộ trình pilot

1. Chọn 5 dashboards + 1 folder phi nhạy cảm, không có alerts phụ thuộc trực tiếp.
2. Xác định Grafana Cloud plan phù hợp với giới hạn.
3. Dùng repo sandbox có PR protection và quyền hạn chế.
4. Kiểm tra kết nối GitLab (enhanced nếu có, Pure Git chỉ khi HTTPS v2 hỗ trợ).
5. Backup JSON/UID và xác định dữ liệu unmanaged hiện tại.
6. Sync/migrate một dashboard đầu tiên không gây xung đột.
7. Thực hiện một lần edit UI → PR, review → merge → Grafana runtime.
8. Thực hiện một thay đổi trực tiếp trong Git → sync và reload.
9. Test wrong datasource UID, permissions và missing metric labels.
10. Thử rollback qua PR/revert, đo thời gian hội tụ.
11. Quan sát DB/sync load rồi mới tăng resources và connections.
12. Quản datasources, alerts và permissions ngoài Git Sync qua cơ chế riêng.

**Kết luận case:** Một lựa chọn tốt có thể là Git Sync cho dashboards/folders sau khi nâng plan hoặc phân chia resources hợp lý, kết hợp Terraform/alert provisioning và policy review. Nhưng phải xác minh điều kiện trước khi mở rộng.

## 27. Runbook khi Git Sync lỗi hoặc dashboard không khớp Git

```mermaid
flowchart TD
    A["Merge PR / Save dashboard"] --> B{"Sync job OK?"}
    B -->|Không| C["Kiểm tra auth, branch, path, network, limits"]
    C --> D["Sửa theo source và chạy lại được phê duyệt"]
    B -->|Có| E{"UID và nội dung runtime khớp?"}
    E -->|Không| F["Kiểm tra UID conflict, provisioning ownership, schema"]
    E -->|Có| G{"Prometheus/Loki/Tempo panels đúng?"}
    G -->|Không| H["Datasource UID, labels, tenant, permissions, query"]
    G -->|Có| I["Ghi audit và đóng deployment"]
    D --> B
    F --> E
    H --> G
```

Các bước ưu tiên khi phát hiện sự cố:
1. Ghi **Grafana URL/stack, repository, branch, path, commit và dashboard UID**.
2. Không sửa trực tiếp production UI nếu nó có thể push sai branch hoặc gây overwrite.
3. Kiểm tra **Admin → Provisioning → Repositories** và job errors.
4. Xác minh Git provider token/permissions, webhook và egress.
5. Kiểm tra giới hạn và resource compatibility.
6. Nếu conflict UID, dừng migration và đối chiếu ownership.
7. Nếu sync OK nhưng panel lỗi, mở Explore với datasource/schema đúng.
8. Rollback bằng Git PR/revert khi cần; theo dõi apply status.
9. Kiểm tra Viewer và data links sau rollback.
10. Ghi nguyên nhân, impact, thời gian phục hồi và biện pháp ngừa tái phát.

**Không nhầm lỗi sync với lỗi metric ingestion**. Git Sync không sửa một Prometheus target DOWN, Loki tenant sai hay Tempo trace bị sampling.

## 28. Bài thực hành sandbox: kiểm tra một dashboard qua Git Sync

Thực hiện trong một **Grafana sandbox** có quyền Admin và một Git repository thử nghiệm. Nếu bạn chỉ có Viewer/Editor, làm phần đọc/đánh giá và nhờ quản trị viên xử lý thiết lập connection. Không dùng production repo/tokens thật cho bài thực hành.

### Bước 1 — Ghi điều kiện

Ghi Grafana edition/version/plan, Git provider, loại authentication, feature toggle, sync limits, permissions và resource type. Nếu không biết một mục, ghi **Unknown**, không đoán.

### Bước 2 — Chuẩn bị repository thử nghiệm

Tạo repo riêng với protected branch hoặc PR flow theo quy trình. Chọn tên rõ và cấp access tối thiểu. Không đưa secrets hoặc dashboard chứa PII vào repo.

### Bước 3 — Kiểm tra provider tương thích

Nếu dùng Pure Git, xác minh Git HTTPS Smart HTTP v2; không nhầm với SSH clone. Nếu dùng GitHub/GitLab/Bitbucket integration, kiểm tra edition/version và quyền PAT/App cần thiết.

### Bước 4 — Tạo kết nối

Trong Administration → General → Provisioning, chọn provider và cấu hình repository, branch, path, target folder. Bật tùy chọn read-only hoặc PR mode phù hợp sandbox. Lưu thông tin connection **không chứa credentials** vào ghi chép.

### Bước 5 — Sync dashboard mẫu

Chỉ sync 1–2 dashboards với UID duy nhất, không đụng resource unmanaged trùng UID. Xem job logs/status và kiểm tra dashboard thực sự có trong Grafana, không chỉ nhìn tên file.

### Bước 6 — Sửa bằng Grafana UI

Nếu mode cho phép, đổi panel title hoặc description của bản sandbox. Save và quan sát commit/PR mà Git Sync tạo ra. Nếu đang read-only, ghi nhận việc UI edit không được phép như expected behavior.

### Bước 7 — Review rồi merge

Kiểm tra diff, CI validation và branch protection. Merge PR thử nghiệm rồi chờ polling/webhook; xác minh Grafana runtime hiển thị bản đã merge.

### Bước 8 — Sửa từ Git

Thay đổi panel description trong Git, tạo PR, merge. Kiểm tra Grafana cập nhật từ Git. Ghi thời gian delay và trạng thái sync job.

### Bước 9 — Thử lỗi được kiểm soát

Trong sandbox, thử một thay đổi chỉ metadata UI hoặc thay datasource UID tới giá trị giả/không tồn tại. Xác minh Git Sync có thể vẫn đồng bộ cấu hình nhưng panel báo datasource error. **Không** tạo token/credential lỗi trên production.

### Bước 10 — Kiểm tra signals

Trên dashboard sandbox có nguồn thử:
- Prometheus request rate/error ratio hiển thị đúng.
- Loki logs query đúng service/environment.
- Tempo trace link mở trace ID hợp lệ nếu có dữ liệu.
- Variables và data links không đổi scope khi sync.

### Bước 11 — Rollback

Dùng PR/revert trong repository để quay về bản tốt, merge và xác minh Git → Grafana apply. Không dựa vào nút Restore trong Git Sync UI nếu phiên bản không hỗ trợ.

### Bước 12 — Kiểm tra quyền và báo cáo

Thử Viewer xem dashboard, Editor sửa trong phạm vi được cấp; kiểm tra permissions **không đi theo Git**. Viết báo cáo: edition/version/provider, limits, sync mode, commit hash, UID, tests, failures, recovery và đề xuất.

## 29. Bảng xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra/hướng xử lý |
| --- | --- | --- |
| Không thấy Git Sync trong Grafana | Version, feature toggle, role, license hoặc UI | Kiểm tra docs đúng version và Admin permissions |
| v12.4 không thấy GitLab/Bitbucket | Provider types chưa enable hoặc edition không hỗ trợ | Kiểm tra `repository_types` và edition |
| Pure Git lỗi kết nối | Git server không hỗ trợ Smart HTTP v2 hoặc chỉ có SSH | Xác minh giao thức HTTPS v2 |
| Git provider trả 401/403 | PAT/App/OAuth scope hoặc project access sai | Xem connection credentials, token lifetime |
| Git clone URL không đúng với Bitbucket | Dùng browser URL thay HTTPS clone URL | Lấy clone URL chính thức |
| Git Sync poll mãi không cập nhật | Wrong branch/path, egress, interval, job errors | Kiểm tra repository settings/status |
| Webhook không chạy nhưng polling được | Inbound URL/firewall/secret webhook chưa đúng | Kiểm tra webhook và mạng |
| Preview không có ảnh | Renderer/public callback không khả dụng | Xem image rendering settings |
| Editor không save được provisioned dashboard | Folder/dashboard permission hoặc Read-only | Xem quyền/mode |
| Editor save được nhưng không có PR | Push/PR setting hoặc provider behavior | Xem branch protection và job logs |
| PR merge xong nhưng dashboard cũ | Sync chưa chạy, job lỗi hoặc wrong stack | So commit, branch, runtime UID |
| Git file có nhưng Grafana không tạo dashboard | Format incompatibility, folder depth, UID conflict | Xem resource errors và ownership |
| Migrate báo UID conflict | Unmanaged dashboard đã tồn tại cùng UID | Backup, mapping và migration được duyệt |
| Restore qua Git Sync UI không có | Theo docs hiện tại chưa hỗ trợ | PR/revert trên repo, verify sync |
| Folder permissions khác giữa dev/prod | Permissions không sync | Quản permissions từng Grafana instance |
| Dashboard sync nhưng Prometheus No data | Datasource UID sai hoặc metric/label schema khác | Explore, datasource mapping |
| Loki/Tempo link mở sai tenant | Data link và datasource khác environment | Kiểm tra UID, permissions, trace ID |
| Cloud Free vượt quota | Quá connections/resources của tier | Giảm phạm vi pilot hoặc chọn plan khác |
| Self-managed nhiều resources chạy chậm | Vượt ngưỡng performance, DB load | Chia connections, benchmark |
| Hai controllers liên tục ghi đè | Git Sync và Terraform/API cùng quản ownership | Một source of truth/resource |
| Dashboard thay đổi ngoài ý muốn | Direct push không được review hoặc repo write rộng | Branch protection, audit và PR mode |
| Rollback commit xong nhưng chưa phục hồi | Git đã revert nhưng runtime chưa sync hoặc dependency khác | Xem job + dashboard + datasource |

## 30. Checklist đánh giá Git Sync trước production

- [ ] Tôi biết **Grafana edition/plan/version** thực tế, không dùng tin phát hành v12.0 để kết luận cho v13.
- [ ] Tôi đã kiểm tra Git Sync **có bật**, các feature flags và repository types nếu cần.
- [ ] Git provider nằm trong **ma trận edition/version** được hỗ trợ.
- [ ] Pure Git (nếu dùng) hỗ trợ **HTTPS Smart HTTP v2**; không giả định SSH clone tương đương.
- [ ] Credentials và token scopes phù hợp, không lưu secrets trong dashboard JSON.
- [ ] Đã kiểm tra egress, ingress/webhook (nếu cần), TLS và IP allowlisting.
- [ ] Tôi phân biệt **polling** với **webhook-driven updates** và chấp nhận sync delay.
- [ ] Tôi biết Git Sync hiện hỗ trợ **dashboards/folders**, chưa hỗ trợ datasource/alert rules độc lập.
- [ ] Tài nguyên còn lại có owner/IaC/provisioning riêng.
- [ ] Số connections/resources phù hợp Cloud tier hoặc self-managed limits.
- [ ] Tôi đã kiểm tra giới hạn **4 nested folder levels** và tương thích JSON/schema.
- [ ] Dashboard UIDs hiện có không xung đột unmanaged resource; migration có backup và cutover.
- [ ] Tôi đã chọn rõ **read-only, PR hoặc direct push**; không để production policy mơ hồ.
- [ ] Git branch protection và CI validation đang được thực thi.
- [ ] Tôi hiểu **permissions folder/dashboard không sync theo Git**.
- [ ] Grafana RBAC và Git provider permissions đều đạt least privilege.
- [ ] Datasource UIDs, variables, metric names/labels, plugins và links đã kiểm tra trong môi trường đích.
- [ ] Đã thử UI → Git và Git → Grafana theo đúng mode được chọn.
- [ ] Đã thử Viewer, Editor và Admin theo quyền thực tế.
- [ ] Đã kiểm tra job status/errors và runtime dashboard sau merge.
- [ ] Có runbook cho token expiry, network, UID conflict, wrong branch/path và sync failure.
- [ ] Có phương án rollback bằng PR/revert theo docs, không phụ thuộc một nút restore chưa hỗ trợ.
- [ ] Thử nghiệm staging đo được sync latency, DB load và behavior ở quy mô dự kiến.
- [ ] Đã ghi quyết định dùng hoặc không dùng Git Sync cùng các giới hạn còn tồn tại.

## 31. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — phạm vi:** Git Sync hiện đồng bộ những resource nào? Có tự quản lý datasource credentials và Grafana alert rules không?

**Câu hỏi 2 — hai chiều:** Git Sync khác file provisioning truyền thống thế nào về thay đổi từ Grafana UI?

**Câu hỏi 3 — phiên bản:** Vì sao phải phân biệt bài thông báo experimental v12.0 với tài liệu v13? Điều gì thay đổi với `provisioning` toggle?

**Câu hỏi 4 — provider:** OSS dùng GitLab có thể chọn GitLab enhanced adapter giống Enterprise không? Pure Git cần giao thức nào?

**Câu hỏi 5 — quota:** Cloud Free có một repo connection và 20 resources/repo theo snapshot docs. Có thể dùng một connection để sync 200 dashboards không?

**Câu hỏi 6 — Topology:** Vì sao polling Git Sync và webhooks cần network paths khác nhau? Không có webhook thì sao?

**Câu hỏi 7 — Git vs Grafana rights:** Editor có quyền sửa dashboard nhưng GitHub token không đủ quyền PR. Sửa ở đâu? Có nên nâng user thành Grafana Admin không?

**Câu hỏi 8 — migration:** Git Sync báo dashboard UID đã tồn tại unmanaged. Vì sao không xóa ngay dashboard production cũ?

**Câu hỏi 9 — rollback:** PR đã revert một dashboard JSON và merge nhưng panel vẫn lỗi. Cần kiểm tra những lớp nào?

**Câu hỏi 10 — multi-env:** Hai Grafana stacks cùng sync một repository. Có tự có cùng permissions và datasource UIDs không?

**Câu hỏi 11 — performance:** Vì sao “self-managed không giới hạn resources mặc định” không đồng nghĩa nên sync 5.000 dashboards vào một connection?

**Câu hỏi 12 — an toàn:** Nếu Git Sync có PR image previews dùng dữ liệu production, nguy cơ bảo mật nào cần xem trước khi bật?

### 31.1. Đáp án định hướng

1. Dashboard và folder resources; datasources, alerts, contact points, secrets và permissions không tự được Git Sync quản lý như những resource độc lập.
2. Git Sync hỗ trợ đồng bộ hai chiều cho resources được quản lý và UI Save có thể tạo Git commit/PR; file provisioning truyền thống là file → Grafana, UI changes không tự ghi ngược file.
3. Git Sync phát triển qua nhiều releases. Docs hiện hành nói `provisioning` bật mặc định Cloud và OSS/Enterprise từ v13; v12.x cần kiểm tra toggles/provider support riêng.
4. Theo bảng provider, GitLab enhanced dùng Cloud/Enterprise, không phải OSS; OSS có thể dùng Pure Git nếu Git server hỗ trợ **Smart HTTP v2 qua HTTPS**, không phải SSH/v1.
5. Không với quota đó. Cần giảm pilot scope, thay tier hoặc thiết kế lại topology theo giới hạn hiện hành.
6. Pull/push là egress Grafana → Git; webhook là inbound Git → Grafana. Không có webhook vẫn có polling nếu kết nối và quyền phù hợp.
7. Xem Git provider credential/App token, PR/webhook scopes và branch policy. Nâng Grafana Admin không sửa thiếu quyền ở Git provider và còn tăng quyền không cần.
8. Có thể phá UID/share links/ownership và làm gián đoạn dashboard người trực đang dùng. Cần backup, mapping, dry run và migration plan được duyệt.
9. Kiểm tra Git target branch/path và commit, sync job errors, UID và runtime content, rồi datasource UIDs, query labels/units, permissions và actual telemetry.
10. Không. Permissions và datasources là resources/dependencies riêng; cần cấu hình/mapping và test từng instance.
11. Giới hạn default và năng lực xử lý khác nhau; docs khuyến cáo khoảng 1.000 resources/connection để tránh database load/sync latency, cần benchmark.
12. PR previews/images có thể lộ topology, labels, customer data hoặc secrets vô tình hiển thị; phải giới hạn repo/preview access và dữ liệu được render.

## 32. Tài liệu Grafana chính thức để kiểm tra trước triển khai

Các đường dẫn dưới đây cho phiên bản `latest` tại thời điểm biên soạn; với deployment pin v12/v13.x nên chọn tài liệu tương ứng:

- [Introduction to Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/) — khái niệm và hướng đồng bộ.
- [Before you begin](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/set-up-before/) — điều kiện, feature toggles, network.
- [Set up Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/) — wizard UI, providers, auth, branch/path, sync mode.
- [Usage and performance limitations](https://grafana.com/docs/grafana/latest/as-code/git-sync/usage-limits/) — edition/provider matrix, quotas, limits, migration, rollback.
- [Git Sync permissions and access control](https://grafana.com/docs/grafana/latest/as-code/git-sync/permissions-grafana/) — Grafana roles/RBAC và Git provider permissions.
- [Work with provisioned dashboards](https://grafana.com/docs/grafana/latest/as-code/git-sync/provisioned-dashboards/) — UI Save, preview và managed resources.
- [Work with provisioned repositories](https://grafana.com/docs/grafana/latest/as-code/git-sync/use-git-sync/) — repository status/jobs và troubleshooting.
- [Set up Git Sync as code](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/set-up-code/) — Grafana CLI `gcx`/resource definitions.
- [Set up Git Sync with Terraform](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/set-up-terraform/) — Terraform provider và prerequisites.

**Cách sử dụng nguồn:** Khi đưa ra quyết định, ghi lại **ngày đối chiếu tài liệu, Grafana version đang chạy, plan, provider và phần feature đã kiểm thử**. Đừng dùng bảng giới hạn của trang `latest` làm bằng chứng cho một Grafana version đã pin từ nhiều năm trước.

## 33. Tổng kết: “hỗ trợ Git Sync” chỉ là điểm bắt đầu

Git Sync hữu ích khi tổ chức cần đưa dashboard/folder vào Git mà vẫn cho phép một workflow gắn với Grafana UI. Nó đặc biệt có giá trị khi có PR review, branch protection, CI checks và lịch sử thay đổi rõ. Nhưng khả năng thành công phụ thuộc năm lớp:

1. **Sản phẩm và phiên bản:** OSS/Enterprise/Cloud, release, feature toggles, license/plan.
2. **Git provider và kết nối:** GitHub/GitLab/Bitbucket/Pure Git, auth, Smart HTTP v2, polling/webhook.
3. **Phạm vi và limits:** dashboards/folders, quotas/connections, folder depth và resource compatibility.
4. **Quản trị và bảo mật:** Grafana + Git roles, secrets, repository protection, RBAC và source of truth.
5. **Kiểm chứng vận hành:** UID, datasource mapping, variables, queries, links, Viewer access, sync jobs và rollback.

Đừng chọn Git Sync chỉ vì nó cho phép “đặt JSON vào Git”. Hãy chọn khi **quy trình làm việc hai chiều, tính năng provider, giới hạn tier và đường khôi phục** thực sự đáp ứng nhu cầu của team. Nếu cần toàn bộ observability stack dưới dạng mã hoặc phiên bản không hỗ trợ, hãy kết hợp hoặc thay bằng file provisioning, Terraform, API và CI/CD với ownership rõ ràng.

**Ghi nhớ:** **Git Sync đồng bộ cấu hình dashboard được hỗ trợ, chứ không đồng bộ toàn bộ hệ thống observability**. Quyết định đúng phải nêu rõ *những gì đồng bộ được, điều kiện nào phải thỏa, điều gì còn nằm ngoài phạm vi và cách chứng minh dashboard chạy đúng sau sync*.


