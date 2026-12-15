# Theo dõi thay đổi sản phẩm, API và thông báo ngừng hỗ trợ trong Bitbucket Cloud

Bitbucket Cloud là dịch vụ SaaS: Atlassian có thể cập nhật giao diện, quyền, Git endpoint, REST API, sự kiện webhook/Forge, Bitbucket Pipelines và cơ chế xác thực mà nhóm **không tự chọn thời điểm nâng cấp máy chủ**. Nếu chỉ biết thay đổi khi lệnh Git, bot review hay pipeline bắt đầu lỗi, một thông báo ngừng hỗ trợ có thể trở thành sự cố phát hành.

Bài thuộc chương **Quản trị Cloud** của mô-đun **COLLABORATION_BITBUCKET**. Trong quy trình cộng tác qua workspace, repository, branch, pull request (PR), code review, merge checks, Pipelines, webhook, runner và bảo mật, quản trị thay đổi giúp nhóm chủ động xác định **thông tin nào có hiệu lực, thành phần nào bị ảnh hưởng, ai phụ trách và khi nào phải chuyển đổi**.

> **Phạm vi và thời điểm:** Bitbucket **Cloud**; không áp dụng lịch nâng cấp riêng của Bitbucket Data Center. Các ví dụ lịch sử bên dưới dựa trên thông báo Atlassian được đối chiếu đến **15/12/2026**. Thông báo mới có thể sửa thời hạn hoặc phương án thay thế: khi thực hiện thật, luôn mở **bài gốc và bản cập nhật mới nhất**, không dùng bảng thời hạn trong tài liệu như lịch vĩnh viễn. Tên nhóm, ticket và repository trong bài là ví dụ, không phải dữ liệu thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **product release/update**, **API changelog**, **deprecation notice**, **breaking change**, **removal/EOL**, **brownout** và **sự cố vận hành**.
2. Tìm các nguồn chính thức của Atlassian cho Bitbucket Cloud: changelog sản phẩm, developer changelog, REST API reference, Community announcements, Support và Statuspage.
3. Thiết lập thói quen nhận thông tin bằng **RSS, email hoặc status subscriptions** mà không nhầm kênh thông báo sự cố với kênh deprecation.
4. Đọc một notice có ngày công bố, ngày bắt đầu ảnh hưởng, deadline, phạm vi, loại tích hợp, endpoint/credential và giải pháp thay thế.
5. Xây dựng inventory những thành phần phụ thuộc Bitbucket: Git remotes, OAuth/token, scripts REST, webhooks, Forge/Connect apps, Pipelines, runners và integrations.
6. Đánh giá mức độ ưu tiên dựa trên **deadline, môi trường, khả năng gián đoạn, phạm vi người dùng và mức độ xác thực**.
7. Lập change register có người sở hữu, nguồn tham chiếu, hạn xử lý, kế hoạch test, rollout, rollback và bằng chứng đóng việc.
8. Viết contract/compatibility tests cho REST API và event payload theo nguyên tắc **chấp nhận thay đổi bổ sung nhưng phát hiện phá vỡ hợp đồng**.
9. Phân tích các ví dụ năm 2026: app password → API token; Code Search API cũ → API mới; SSH hostname mới; payload Forge và OAuth token claims.
10. Truyền thông rủi ro tới reviewer, admin và đội vận hành, tránh coi một pipeline xanh là bằng chứng mọi tích hợp vẫn an toàn.

## 2. Vì sao quản trị Cloud khác nâng cấp một máy chủ Git?

Với Bitbucket Data Center, tổ chức thường quyết định thời điểm cài đặt phiên bản, cấu hình cluster và nâng cấp. Với **Bitbucket Cloud**, Atlassian triển khai các thay đổi dịch vụ theo kế hoạch của họ; người dùng chịu trách nhiệm **theo dõi thay đổi và điều chỉnh hệ thống phụ thuộc**.

| Thành phần | Thay đổi có thể xảy ra | Ai cần quan tâm |
| --- | --- | --- |
| **UI / workspace / repository settings** | Mục cấu hình, quyền, luồng mời thành viên hoặc thay đổi gói. | Workspace admin, repo admin, DevEx. |
| **Git SSH/HTTPS** | Hostname, giao thức, chứng chỉ, phương thức xác thực. | Developer, build agent, mirror/backup service. |
| **REST API 2.0** | Endpoint bị thay thế, method/schema/scope thay đổi, pagination. | API integration owner, bot, internal dashboard. |
| **Forge / Connect apps** | Event payload, scope, module hoặc nền tảng tích hợp. | App developer, vendor/Marketplace owner. |
| **Webhooks** | Tên event, trường payload, retry/delivery hoặc ký nhận. | Integration owner, security team. |
| **Pipelines / runners** | Image runtime, build features, limits, auth, deployment checks. | CI/CD owners, release engineer, security. |
| **Packages / deploy** | Registry features, quyền, artifact policy và cơ chế phát hành. | Package owner, SRE, release manager. |
| **Billing / plan** | Quyền dùng tính năng/giới hạn/điều khoản. | Workspace owner, procurement, finance. |

Không phải mọi cập nhật đều breaking. Thêm một thuộc tính không bắt buộc vào JSON có thể là thay đổi tương thích; nhưng hệ thống tự viết validator “cấm mọi trường lạ” vẫn có thể thất bại. Vì thế ảnh hưởng phụ thuộc cả **thiết kế integration của nhóm**, không chỉ nhãn của changelog.

## 3. Nguồn thông tin nào dùng cho vấn đề nào?

**Chọn nguồn theo câu hỏi**, sau đó dẫn link gốc vào bản ghi thay đổi.

| Kênh | Địa chỉ chính thức | Dùng để tìm |
| --- | --- | --- |
| **Bitbucket Cloud developer changelog** | https://developer.atlassian.com/cloud/bitbucket/changelog/ | Thay đổi **Bitbucket API và Connect API**, notices, endpoint migration, sự kiện dành cho app developers. |
| **Atlassian developer changelog** | https://developer.atlassian.com/changelog/ | Thay đổi trên nhiều sản phẩm/nền tảng Atlassian, **Forge**, filters và RSS. |
| **Bitbucket Cloud REST API reference** | https://developer.atlassian.com/cloud/bitbucket/rest/ | Contract hiện hành: method/path, auth, scopes, request/response, pagination. |
| **Bitbucket Cloud Support** | https://support.atlassian.com/bitbucket-cloud/ | Hướng dẫn sản phẩm, knowledge base, Community, link **What's new**. |
| **Atlassian Cloud updates/blog** | https://confluence.atlassian.com/cloud/blog | Cập nhật trải nghiệm/tính năng Cloud và bài viết release notes. |
| **Bitbucket Community** | https://community.atlassian.com/ | Bài thông báo cụ thể và **cập nhật kế hoạch/FAQ/brownout** từ Atlassian Team. |
| **Bitbucket Statuspage** | https://bitbucket.status.atlassian.com/ | Incidents, planned maintenance, tình trạng Web/API/Git/Pipelines/Webhooks/Packages. |
| **Developer Statuspage** | https://developer.status.atlassian.com/ | Các thành phần developer platform, Forge, API, app installation/webhooks. |
| **Atlassian Support ticket** | https://support.atlassian.com/ | Xác minh trường hợp account/gói hoặc tài liệu mâu thuẫn. |

Changelog Bitbucket tự mô tả là **nguồn chuẩn cho thay đổi Bitbucket API và Connect API**. Tuy nhiên một vấn đề liên quan **Forge platform** có thể xuất hiện ở developer changelog chung. **Statuspage không phải danh sách breaking changes**; nó dùng để biết hệ thống có sự cố/bảo trì trong khoảng thời gian cụ thể.

### Độ tin cậy và mức cập nhật

1. **Thông báo chính thức có ngày và hướng dẫn chuyển đổi**, gồm bài cập nhật mới hơn, nên được ưu tiên.
2. **API reference hiện hành** xác định contract đang hỗ trợ; changelog giải thích *vì sao/khi nào* thay đổi.
3. **Support KB / Community bài từ nhân viên Atlassian** bổ sung điều kiện, workaround, deadline đã điều chỉnh.
4. Bài tổng hợp bên thứ ba chỉ làm gợi ý; không dùng làm nguồn duy nhất cho deadline, hostname hoặc phương thức auth.
5. Khi tài liệu mâu thuẫn, ghi rõ **ngày công bố – ngày cập nhật – link** và hỏi Atlassian Support nếu quyết định gây rủi ro lớn.

**Không tự đặt “thời gian hỗ trợ chung 3 hay 6 tháng”** cho mọi API. Chỉ dùng lịch nêu trong notice hoặc chính sách được dẫn cụ thể; preview/beta có thể có điều kiện khác.

## 4. Hiểu các nhãn thay đổi và vòng đời

| Khái niệm | Ý nghĩa thực tế | Việc nhóm cần làm |
| --- | --- | --- |
| **Added / Improved** | Tính năng/trường/endpoint mới. | Đánh giá cơ hội; contract test nếu schema cứng có thể bị ảnh hưởng. |
| **Announcement** | Thông tin kế hoạch hoặc vận hành, có thể chưa bắt đầu ảnh hưởng. | Đọc phần “What you need to do” và các mốc ngày. |
| **Deprecation notice** | Cơ chế cũ được thông báo sẽ bị ngừng/không nên dùng. | Inventory consumers, tìm replacement và deadline. |
| **Breaking change** | Thay đổi có thể làm client hiện hữu thất bại. | Thử tương thích và lập phương án migrate. |
| **Brownout** | **Khoảng tạm thời cố ý vô hiệu hóa** tính năng cũ để phát hiện bên còn phụ thuộc. | Kiểm thử tích hợp, xem lỗi có chữ ký/mã tương ứng; không coi là sự cố ngẫu nhiên. |
| **Removed / End of life (EOL)** | Tính năng/endpoint không còn được cung cấp hoặc hỗ trợ. | Không kỳ vọng rollback phía Atlassian; cần dùng replacement. |
| **Preview / Beta** | Tính năng thử nghiệm theo điều kiện riêng. | Kiểm tra maturity, scope và thỏa thuận hỗ trợ; không mặc định có SLA như GA. |
| **Incident / maintenance** | Suy giảm hoặc hoạt động bảo trì dịch vụ. | Theo Statuspage, xử lý sự cố theo thời điểm, không coi đây là lịch deprecation. |

Một thông báo có thể thay đổi qua nhiều pha:

```mermaid
flowchart LR
    A["Announcement"] --> B["Deprecation notice"]
    B --> C["Migration window"]
    C --> D["Brownout / pilot / cảnh báo"]
    D --> E["EOL / removed"]
    B --> F["Updated deadline"]
    F --> C
    A --> G["Added / compatible"]
```

Không phải mọi thông báo đi qua đủ mọi bước. Một thay đổi có thể xuất hiện đột ngột do bảo mật, một API thử nghiệm có thể thay nhanh, hoặc nhà cung cấp gia hạn deadline sau phản hồi khách hàng.

## 5. Theo dõi chủ động bằng RSS, email và lịch rà soát

### Tổ chức nguồn nhận thông báo

1. Mở **Atlassian developer changelog**.
2. Dùng filter **Bitbucket REST APIs**, **Forge – Bitbucket**, **Forge Core Platform** hoặc những mục nhóm thực sự dùng.
3. Dùng **RSS feed** đi kèm filter của trang; Atlassian xác nhận feed nhận chính những điều kiện lọc ấy.
4. Đưa feed vào công cụ theo dõi nội bộ/Slack RSS hoặc hệ thống ticket được duyệt, tránh phụ thuộc một hộp thư cá nhân.
5. Theo dõi riêng **Bitbucket developer changelog** và Community notices của những tính năng nhóm sử dụng.
6. Đăng ký **Bitbucket Statuspage** để nhận incident/maintenance qua các kênh được cung cấp (email, Slack/webhook tùy lựa chọn trang).
7. Phân công người kiểm tra cả feed lẫn inbox/billing/admin notices; có người dự phòng khi owner nghỉ.

**Ví dụ Slack:** Trang developer changelog mô tả có thể dùng ứng dụng RSS với lệnh `/feed <FEED URL>`. Không tự đoán một URL RSS tĩnh; **copy feed do UI cung cấp sau khi lọc**, rồi dùng theo chính sách ứng dụng của tổ chức.

### Cadence gợi ý của một đội nhỏ

| Chu kỳ đề xuất | Hoạt động | Deliverable |
| --- | --- | --- |
| Mỗi ngày làm việc | Kiểm tra thông báo Breaking/Deprecation và các alert ảnh hưởng ngay. | Ticket khẩn có owner/deadline. |
| Mỗi tuần | Triaging Added/Changed, so với inventory integrations. | Change register đã cập nhật. |
| Mỗi sprint | Lập kế hoạch migration, test, PR và merge checks. | Hạng mục sprint/epic có acceptance criteria. |
| Mỗi tháng | Kiểm kê app/tokens/API endpoints, xem lịch EOL 30–90 ngày tới. | Báo cáo readiness và điểm phụ thuộc chưa rõ. |
| Trước release lớn | Xem những thay đổi đã có hiệu lực/tương lai gần. | Checklist release kèm kiểm tra tích hợp. |

Đây là **quy trình vận hành đề xuất**, không phải lịch bắt buộc của Atlassian. Khi có notice deadline ngắn, phải tăng tần suất kiểm tra.

## 6. Inventory: biết mình đang phụ thuộc vào cái gì

Không có inventory thì rất khó biết một thay đổi API/hostname/auth liên quan bao nhiêu hệ thống.

| Nhóm phụ thuộc | Ví dụ | Bằng chứng / nơi quản lý |
| --- | --- | --- |
| **Git SSH remotes** | `git@bitbucket.org:acme-dev/orders-api.git` | Remotes, mirror configs, Jenkins job, build templates. |
| **Git HTTPS auth** | Bot clone bằng credential đã cấp. | Secret manager và service account registry; **không ghi giá trị secret**. |
| **REST clients** | Script lấy PR, commit, code search, branch restrictions. | Codebase, API inventory, dependency manifests, network logs. |
| **Webhook consumers** | Jira integration, CI trigger, ticket bot. | Webhook subscriptions, event schemas, receiver logs. |
| **Forge/Connect apps** | App đọc events, scope claims, merge checks. | App manifest, vendor docs, app owner, deployed versions. |
| **Pipelines YAML** | `bitbucket-pipelines.yml`, pipes, image, caches, deployments. | Repo CI configuration và build logs. |
| **Runners / infra** | Self-hosted runners, Git/Java/Docker versions, allowed domains. | Runner registry, host inventory, proxy/firewall config. |
| **Packages/releases** | Package registry publish/consume và rollback images. | Package refs, release manifests, deployment history. |
| **User/admin workflows** | Workspace members, groups, 2SV, IP allowlist, billing. | Admin settings, policy documents, access reviews. |

### Inventory mẫu cho một REST integration

```yaml
# Ví dụ mô hình ghi nhận; KHÔNG phải cấu hình Bitbucket.
integration_id: bb-code-search-report
owner_team: dev-platform
environment: production
bitbucket_surface: REST API 2.0
method: GET
endpoint_template: /2.0/workspaces/{workspace}/search/code
auth_kind: scoped-api-token
secret_location: vault-reference-only
dependent_jobs:
  - nightly-code-index
  - audit-dashboard
fallback: disable-search-widget-not-core-git
contract_test: tests/contract/bitbucket-code-search
last_verified: 2026-10-20
```

`endpoint_template` trên là **endpoint cũ trong ví dụ lịch sử**, không phải API nên triển khai mới. Các key và values của bảng inventory **do nhóm tự thiết kế**; không phải schema Bitbucket. `secret_location` chỉ là **tham chiếu tới secret manager**, không chứa token.

### Kỹ thuật inventory an toàn

- Tìm các URL/endpoint/hostname **trong repository và cấu hình mà nhóm sở hữu**, gồm build scripts và CI templates.
- Hỏi owners của vendor integrations; code của bên thứ ba có thể không nằm trong repo.
- Kiểm tra proxy/HTTP access logs **đã che dữ liệu nhạy cảm** để xác định còn lưu lượng tới endpoint cũ.
- Đối chiếu các environment (test, staging, production) và scheduled jobs hiếm khi chạy.
- Không quét/sao chép giá trị token, private key hoặc toàn bộ `env` vào ticket để “kiểm tra nhanh”.
- Ghi rõ những khu vực chưa tìm đủ bằng chứng thay vì kết luận “không có consumer”.

## 7. Quy trình xử lý một notice từ phát hiện đến đóng việc

```mermaid
flowchart TD
    A["Notice mới (link, ngày, loại)"] --> B["Đọc nguồn gốc & bản cập nhật"]
    B --> C["Inventory hệ thống bị ảnh hưởng"]
    C --> D{"Có consumer còn dùng?"}
    D -->|"Không, có bằng chứng"| E["Ghi không áp dụng + ngày kiểm tra"]
    D -->|"Có / chưa rõ"| F["Chấm độ ưu tiên + deadline"]
    F --> G["Owner, migration plan, acceptance criteria"]
    G --> H["Implement trong branch + review PR"]
    H --> I["Contract/integration tests tại sandbox"]
    I --> J{"Pass và có rollout plan?"}
    J -->|"Chưa"| G
    J -->|"Có"| K["Triển khai theo kiểm soát thay đổi"]
    K --> L["Monitor, tắt legacy path, audit"]
    L --> M["Đóng ticket kèm bằng chứng"]
```

### Tám trường bắt buộc của một change ticket

1. **Notice title + canonical URL + ngày công bố/ngày cập nhật**.
2. **Deadline có múi giờ rõ ràng**, phân biệt bắt đầu brownout và EOL.
3. **Affected surface:** Bitbucket API, Forge event, SSH Git, auth, Pipelines, UI, v.v.
4. **Inventory/consumer list:** repository, ứng dụng, pipeline, vendor và môi trường.
5. **Risk/severity/owner:** mức ảnh hưởng nghiệp vụ và người chịu trách nhiệm.
6. **Replacement/changes:** method, endpoint, auth, permission, payload hoặc hostname.
7. **Validation/rollout/rollback:** test âm/dương, PR, triển khai và xử lý lỗi.
8. **Evidence of closure:** bản ghi test trên phiên bản mới và kiểm tra không còn gọi legacy interface.

### Phân chia trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Cloud/Workspace admin** | Theo dõi notices ảnh hưởng quyền, plan, authentication; xác nhận cấu hình workspace. |
| **Platform/DevEx owner** | Duy trì inventory APIs, Pipelines templates, shared tooling, runner. |
| **Integration owner** | Viết migration, thử hợp đồng, sửa webhook/REST client hoặc vendor connector. |
| **Security owner** | Đánh giá token scopes, bí mật, rủi ro auth/host/TLS, audit. |
| **Release/SRE** | Kiểm tra staging/production, monitoring, rollout và khôi phục dịch vụ. |
| **Reviewer/approver** | Kiểm tra PR, merge checks, evidence và quyền trước khi merge/deploy. |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng **mỗi notice ảnh hưởng hệ thống thật vẫn phải có owner rõ ràng**.

## 8. Phân loại mức độ ưu tiên và deadline

| Mức đề xuất | Dấu hiệu | Hành động |
| --- | --- | --- |
| **P0 — Đang gián đoạn** | Endpoint đã removed; Git auth lỗi; production integration dừng. | Incident response, khôi phục hoạt động, liên hệ Support khi cần. |
| **P1 — Deadline rất gần / ảnh hưởng lớn** | EOL trong chu kỳ release hiện tại; webhook/CI critical. | Ưu tiên migration, có người trực và kiểm tra thường xuyên. |
| **P2 — Có thời gian chuyển đổi** | API cũ còn hỗ trợ nhưng sẽ ngừng; có replacement. | Lập ticket, sprint, staging tests và rollout trước brownout. |
| **P3 — Thay đổi bổ sung / tối ưu** | Added field, tính năng tùy chọn, UI enhancement. | Kiểm tra schema cứng và ghi nhận khi không áp dụng. |

Đây là **quy ước nội bộ minh họa**. Không cố xếp mọi Added vào P3 nếu một strict schema hiện có khiến webhook receiver fail. Ngược lại, một API đã Removed có thể không áp dụng nếu inventory chứng minh nhóm không sử dụng.

### Lịch thay đổi không phải một ngày duy nhất

```text
Announced:          nhà cung cấp công bố
Deprecation starts: hạn chế tạo mới, cảnh báo hoặc hỗ trợ bị thay đổi
Brownout begins:    gián đoạn tạm thời có kế hoạch
End of life:        phiên bản/endpoint/credential không còn hoạt động
Internal deadline:  mốc do nhóm tự đặt TRƯỚC khi dịch vụ bị gián đoạn
```

**Đặt internal deadline sớm hơn vendor deadline** để còn thời gian kiểm thử, review, rollout và xử lý unexpected failures. Không đợi đúng ngày EOL mới đổi credential.

## 9. Tình huống 2026: ngừng hỗ trợ Bitbucket app passwords

Đây là minh họa về **notice được cập nhật thời hạn** — lý do change register phải có *last checked*.

### Timeline chính thức theo các thông báo có ngày

| Mốc | Nội dung | Cách hiểu |
| --- | --- | --- |
| **09/06/2025** | Atlassian công bố kế hoạch chuyển app passwords sang API tokens. | Bắt đầu chuẩn bị migration. |
| **09/09/2025** | Ngừng **tạo mới** app passwords. | Các tích hợp mới phải dùng cơ chế thay thế. |
| **09/06/2026** | Theo kế hoạch ban đầu là ngày tắt app passwords; thông báo **19/05/2026, cập nhật 03/06/2026** mô tả bắt đầu brownouts. | Đừng lặp lại ngày cũ như final EOL nếu có notice cập nhật. |
| **09/06–27/07/2026** | Các brownouts app passwords: API auth trả **401**, Git HTTPS dùng app password trả **410** trong khung thử. | Dùng telemetry để phát hiện các consumer chưa migrate. |
| **28/07/2026** | Bài Atlassian Team cập nhật xác nhận **end-of-life/loại bỏ app passwords**. | Tích hợp phụ thuộc app password cần chuyển sang API token. |

**Nguồn:** [Atlassian announcement ban đầu (09/06/2025)](https://www.atlassian.com/blog/bitbucket/bitbucket-cloud-transitions-to-api-tokens-enhancing-security-with-app-password-deprecation), [Atlassian Team — brownout và lịch cuối cùng (bài 19/05/2026, cập nhật 03/06/2026)](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps), [support về app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/).

### Quy trình migration

1. Inventory Git-over-HTTPS clients, scripts, IDEs, automation, vendor connectors dùng **app passwords cũ**.
2. Tạo **Bitbucket API token có scopes** và thời hạn theo đúng hướng dẫn cho loại tích hợp; không chia sẻ token.
3. Kiểm tra **kiểu xác thực** mới: Git HTTPS và REST có thể có yêu cầu username/token hoặc header khác nhau.
4. Chuyển credential qua secret manager/CI secured variables, dùng least privilege.
5. Chạy Git clone/fetch/push hoặc API contract tests trong sandbox với token mới.
6. Chuyển từng consumer, theo dõi `401`/`403`/`410` và logs đã che bí mật.
7. Thu hồi credential cũ theo chính sách, ghi ngày owner xác nhận hoàn tất.

**Không dùng thời hạn cũ chỉ vì một KB còn chưa được sửa.** Nếu một notice và support page mâu thuẫn, ưu tiên công bố chính thức **mới hơn** với lịch rõ ràng; lưu cả hai link vào ticket và xác minh với Support khi cần.

## 10. Tình huống 2026: Bitbucket Cloud Code Search API bị thay thế

Bitbucket developer changelog ngày **26/10/2026** thông báo các endpoint Code Search cũ sẽ có **brownouts từ 03/11/2026** và **ngừng hoạt động vĩnh viễn ngày 15/11/2026 lúc 00:00 UTC**.

### Những endpoint cũ bị ảnh hưởng

```http
GET /2.0/users/{user}/search/code
GET /2.0/teams/{team}/search/code
GET /2.0/workspaces/{workspace}/search/code
```

API thay thế được Atlassian nêu:

```http
POST /2.0/workspaces/{workspace}/codesearch
```

**Không chỉ thay URL.** Endpoint mới sử dụng **HTTP POST** và **request format khác**; client phải làm theo [Workspaces API — Search code in a workspace](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/#api-workspaces-workspace-codesearch-post) và test response/schema/pagination thực tế.

### Mã lỗi theo thông báo

Trong brownout, các endpoint cũ có thể trả **HTTP 410 Gone**, kèm thông điệp tới tài liệu API thay thế. Sau mốc removal, chúng không còn được hỗ trợ. Nếu hệ thống nhận 410, đừng viết retry vô hạn để “đợi server hồi phục”: **đây có thể là dấu hiệu intentional removal** chứ không phải outage ngẫu nhiên.

### Ma trận ảnh hưởng minh họa

| Consumer | Dùng endpoint cũ? | Tác động | Thao tác |
| --- | --- | --- | --- |
| Bot lập chỉ mục tìm mã mỗi đêm | Có | Search results mất, scheduled job fail. | Chuyển sang POST workspace codesearch. |
| Dashboard quản lý PR chỉ dùng `/pullrequests` | Không | Không bị ảnh hưởng trực tiếp bởi Code Search notice. | Ghi **Not applicable** kèm bằng chứng. |
| Extension nội bộ gọi `/teams/{team}/search/code` | Có | 410/không còn API; dễ bị ẩn trong client SDK. | Cập nhật SDK/endpoint và request contract. |
| Script dùng giao diện Search của Bitbucket | Chưa rõ | Cần biết script dùng UI hay REST endpoint nào. | Inventory rồi mới kết luận. |

**Nguồn gốc:** [Bitbucket Cloud developer changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — mục 26/10/2026. Ví dụ cho thấy một API migration có thể thay **path, method, body, auth scope, kết quả**; test chỉ kiểm tra status code 200 chưa đủ.

## 11. Tình huống 2026: chuyển hostname Git SSH

Atlassian đã thông báo **SSH Git qua `bitbucket.org`** được thay bằng **`ssh.bitbucket.org`** để tách lưu lượng HTTPS/SSH. Bài Atlassian Team ngày **12/05/2026**, cập nhật **21/10/2026**, gia hạn thời gian chuyển đổi từ mốc cũ **12/11/2026** tới **10/12/2026**, đồng thời công bố brownout trong khoảng gia hạn.

### Remote cũ và mới

```text
# Cũ: SSH traffic nhắm vào bitbucket.org
git@bitbucket.org:acme-dev/orders-api.git

# Mới: SSH traffic nhắm vào ssh.bitbucket.org
git@ssh.bitbucket.org:acme-dev/orders-api.git

# HTTPS là giao thức khác; không tự bị thay thành SSH
https://bitbucket.org/acme-dev/orders-api.git
```

### Kiểm tra ở repository sandbox

```bash
# Chỉ đọc.
git remote -v
git config --get remote.origin.url

# Nếu người dùng được phép cập nhật đúng remote:
git remote set-url origin git@ssh.bitbucket.org:acme-dev/orders-api.git

# Kiểm tra kết nối không thay đổi mã nguồn.
git ls-remote origin HEAD
```

`acme-dev/orders-api` là ví dụ, không phải repository thật. Trước khi sửa remote hàng loạt phải kiểm tra **host keys/fingerprints từ nguồn Atlassian**, SSH config, network firewall, mirror jobs, Jenkins/runner, Git submodules và CI templates. Không tắt `StrictHostKeyChecking` để tránh lỗi xác minh SSH.

**Nguồn:** [Atlassian Team — SSH hostname và bản cập nhật 21/10/2026](https://community.atlassian.com/forums/discussion/3234032/upcoming-change-to-bitbucket-cloud-ssh-access-move-from-bitbucket-org-to-ssh-bitbucket-org), [Bitbucket developer changelog — 28/10/2026](https://developer.atlassian.com/cloud/bitbucket/changelog/).

## 12. Tình huống 2026: thay đổi bổ sung vào Forge event payload

Changelog Bitbucket ngày **15/12/2026** ghi nhận **thêm trường** vào một số sự kiện Forge:

- `actor.displayName` — tên hiển thị của actor trong những event được hỗ trợ.
- `workspace.slug` — workspace slug trong một số event repo push/PR.

Đây là **thay đổi bổ sung**, giữ các trường cũ và được Atlassian mô tả tương thích ngược. Tuy vậy, receiver có **strict schema** hoặc JSON decoder từ chối thuộc tính lạ có thể tự tạo lỗi.

### Sai lầm thường gặp

```text
Payload thực:    { ..., "actor": { ..., "displayName": "..." } }
Validator cứng: chỉ cho các keys cũ → reject event
Tác động:        webhook/Forge handler không chạy dù thông báo là Added
```

### Hướng xử lý đúng

1. Xác định app có subscribe event nằm trong danh sách đã thêm trường không.
2. Nếu parser chỉ đọc trường cần thiết, có thể **không phải sửa**.
3. Nếu dùng JSON Schema `additionalProperties: false` hoặc decoder strict, cập nhật schema cho phần có trường mới.
4. Vẫn xác thực **event origin/signature** theo cơ chế tương ứng, loại event và các trường bắt buộc.
5. Test bằng payload trước/sau ở sandbox; không bỏ toàn bộ validation chỉ để bỏ lỗi strict schema.

**Nguồn:** [Bitbucket Cloud developer changelog — 15/12/2026](https://developer.atlassian.com/cloud/bitbucket/changelog/). Bài học: nhãn **Added** không đủ để khẳng định “không có tác động” với mọi consumer.

## 13. Tình huống 2026: thay đổi thông tin OAuth token claim

Ngày **10/12/2026**, Bitbucket developer changelog công bố thay đổi liên quan `scope` claim của **OAuth access token** dùng với Atlassian APIs: token có thể không còn liệt kê toàn bộ permission scopes ở claim dạng văn bản, mà chuyển một phần quyền vào claim mã hóa/opaque.

### Anti-pattern

```text
Sai: decode JWT bằng base64, đọc trực tiếp scope claim,
     lấy đó làm nguồn duy nhất để quyết định app có quyền nào.
```

Nhà cung cấp **không cam kết cấu trúc access token như stable contract**. Khi cần kiểm tra scope, dùng **public introspection endpoint** hoặc phương pháp được Atlassian công bố cho loại token, không tự suy từ JWT layout.

### Kiểm tra tác động

- App/SDK có đọc thẳng claims để phân quyền hay chỉ gửi token cho API?
- App có lưu token structure trong DB/cache không?
- Phần parse có phụ thuộc delimiter, order, số lượng scopes hoặc opaque claim không?
- Scopes trong app manifest/API vẫn phù hợp least privilege không?
- Có kiểm thử trong môi trường phù hợp khi vendor rollout chưa có thời điểm chính xác không?

**Nguồn:** [Bitbucket developer changelog — 10/12/2026](https://developer.atlassian.com/cloud/bitbucket/changelog/). Khi vendor nói “upcoming” mà không có deadline cố định, **không tự bịa ngày EOL**; ghi tình trạng và theo dõi thông báo tiếp theo.

## 14. Kiểm thử contract trước khi API bị ngừng hỗ trợ

Migration an toàn không chỉ thay path. Với một endpoint, cần so sánh:

| Mặt kiểm tra | Ví dụ |
| --- | --- |
| **HTTP method/path** | GET → POST, route và query/body. |
| **Auth** | OAuth, API token, service/resource access token; quy tắc header/username phù hợp. |
| **Scopes / permission** | `read:...:bitbucket` của API token khác với OAuth 2.0 scopes truyền thống; xem API reference. |
| **Input contract** | Request body, encoding, filter, sort, workspace UUID/slug. |
| **Output contract** | Các trường bắt buộc, optional, arrays, errors. |
| **Pagination** | Bitbucket API 2.0 thường trả `values` và `next`; **theo URL `next`**, đừng tự xây page URL. |
| **HTTP status** | 401 (auth), 403 (permission), 404 (path/rights), 410 (gone), 429 (rate limit), 5xx. |
| **Data semantics** | Tập kết quả, quyền hiển thị và dữ liệu phân trang, không chỉ response 200. |
| **Compatibility** | Field mới có làm strict parser fail không; field bị bỏ thì có fallback không? |
| **Performance** | Rate limit, retry/backoff, timeout, caching và thời gian thực thi Pipelines. |

### Ví dụ kiểm tra response bằng Python (minh họa, không gọi mạng)

```python
# Response đã được lấy từ môi trường test với quyền hợp lệ.
def validate_search_response(body: object) -> None:
    assert isinstance(body, dict)
    values = body.get("values")
    assert isinstance(values, list), "missing values array"
    for item in values:
        assert isinstance(item, dict), "result must be object"
        # Chỉ yêu cầu các trường mà ứng dụng thực sự sử dụng;
        # KHÔNG chặn mọi field bổ sung trong payload.
    next_url = body.get("next")
    assert next_url is None or isinstance(next_url, str)
```

Ví dụ kiểm tra cấu trúc **chung của paginated responses**; **không phải schema đầy đủ của workspace code search API**. Mỗi endpoint phải đối chiếu response mẫu mới thực tế và khả năng phân trang của API đó.

### Test tối thiểu

1. **Happy path:** dữ liệu có kết quả hợp lệ.
2. **Empty result:** không có match, app không crash.
3. **Pagination:** có `next`, nhiều trang, không lặp vô hạn.
4. **Invalid auth/insufficient scope:** 401/403 có thông báo và retry phù hợp.
5. **Unknown field:** parser chấp nhận thay đổi bổ sung.
6. **Timeout/rate limit:** retry/backoff có giới hạn, không overload vendor.
7. **Old endpoint removed:** test phát hiện 410/404 đúng, không fallback vô hạn.
8. **Security:** không in token, request body nhạy cảm hoặc response private vào CI logs.

## 15. Quản trị thay đổi Pipelines, webhooks và runners

### Pipelines

- Kiểm tra **image/runtime**, `bitbucket-pipelines.yml`, pipes phiên bản cụ thể, services và resource limits.
- Hỏi vendor khi một pipe hoặc action do bên thứ ba dùng API cũ mà repo không có trực tiếp URL.
- Khi thay token hoặc hostname, kiểm tra **branch, PR, tag, custom scheduled pipelines** và steps trên runner tự quản lý.
- Trên PR, build status phải thuộc **commit HEAD mới nhất**, không lấy bản xanh cũ làm bằng chứng.
- Tránh commit secret trong script; thay bằng secured variables/secret manager, review thay đổi qua PR.

### Webhooks, Forge và Connect

- Inventory **event types**, receiver URLs, signatures, strict JSON schemas và retry semantics.
- Changelog Bitbucket API/Connect và Atlassian developer changelog có thể chứa thay đổi ở các cấp khác nhau; cần theo **cả hai** khi có app Forge/Connect.
- Khi payload thêm trường, test compatibility; khi scope đổi, test installation/authorization.
- Webhook delivery error có thể là incident mạng riêng, không nhất thiết là API EOL.
- Marketplace app cần theo cả **vendor changelog và security advisories**.

### Self-hosted runners

- Kiểm tra runner **version/OS/toolchain**, outbound proxy/DNS, Git remotes, certificate trust.
- Nếu SSH hostname đổi, máy runner và CI templates phải được cập nhật, không chỉ máy developer.
- Phân biệt runner **Offline/không khớp labels** với lỗi API được thông báo ngừng hỗ trợ.
- Nếu cloud API authentication đổi, kiểm tra scopes của bot chạy trên host; đừng cấp quyền admin rộng để sửa 403.

### Releases và Deployments

- Đánh giá artifact/provenance, image/package registry và đường rollback trước khi đổi integration.
- Thay đổi trong PR chưa có nghĩa đã deploy; tra Deployments history và production runtime.
- Với API vendor đã removed, **rollback app của mình** về phiên bản còn gọi API cũ **không khôi phục endpoint vendor**. Cần chọn phiên bản/feature flag có client mới hoặc disable chức năng bị ảnh hưởng.

## 16. Thông báo ngừng hỗ trợ khác outage và brownout

Một pipeline lỗi lúc 00:00 UTC trong ngày Atlassian đã công bố brownout có thể do **kiểm tra EOL**, nhưng cũng có thể là một incident khác. Không kết luận chỉ từ thời điểm; cần đối chiếu **endpoint, HTTP status, response body, logs và notice**.

| Triệu chứng | Khả năng | Bằng chứng để phân biệt |
| --- | --- | --- |
| `410 Gone` trên Code Search cũ trong brownout tháng 11/2026 | Deprecation đã công bố. | URI trùng danh sách, UTC window, response link tới replacement. |
| `401 Unauthorized` sau thay credential | Token expired/sai loại/scopes; hoặc app password brownout 2026. | Loại credential, thời điểm, message, thông báo chính thức. |
| `403 Forbidden` ở PR API | Thiếu quyền repository, scopes, allowlist hoặc policy. | Access controls, API docs và response chi tiết. |
| `429 Too Many Requests` | Rate limit / quota. | Rate-limit headers, retry-after, usage pattern. |
| `502/503/504` trên nhiều API mới lẫn cũ | Outage/degradation hoặc proxy/network. | Bitbucket Statuspage, vendor incidents, logs nội bộ. |
| Git SSH fail với `bitbucket.org` sau lịch chuyển host | Cấu hình hostname cũ. | Remote URL/SSH config, Atlassian SSH notice và network logs. |
| Forge event parser reject thêm `workspace.slug` | Strict JSON schema. | Changelog 15/12/2026 và payload type. |
| Pipelines runner Offline | Hạ tầng runner. | Runner status, labels, host logs, không quy về API deprecation. |

**Statuspage** có thể được dùng để đăng ký nhận thông báo **email, Slack hoặc webhook**, tùy khả năng của trang. Không đánh dấu một incident “đã được nhà cung cấp xử lý” là nhiệm vụ migration đã đóng.

## 17. Quy trình triển khai thay đổi có rủi ro

### Giai đoạn 1 — Design

- Xác minh **contract hiện hành** và notice mới nhất; lập bản đồ consumer.
- Xác định cách migrate (dual support, feature flag, adapter layer, SDK update).
- Giữ nguyên phạm vi permission tối thiểu, tránh tăng token scopes bừa bãi.
- Đặt mốc internal deadline, owner, review/security approvals.

### Giai đoạn 2 — Build + test

- Cập nhật client code ở branch thử nghiệm.
- Tạo contract tests cho API mới, event schema và các HTTP errors.
- Dùng môi trường sandbox/test account và **test token với scopes hẹp**.
- Chạy Pipelines, đọc log/test artifacts, bảo đảm không lộ credential.
- Xác nhận SDK/dependency của bên thứ ba thực sự sử dụng API mới.

### Giai đoạn 3 — Rollout

- Deploy theo đợt, canary hoặc cấu hình chọn luồng nếu hệ thống cho phép.
- Theo dõi success/error rates theo endpoint, không chỉ tổng build xanh.
- Xác nhận Git/REST/webhook/runner/deploy trên môi trường quan trọng.
- Duy trì phương án rollback về **client hỗ trợ API mới** hoặc disable feature nếu API cũ đã EOL.
- Cập nhật tài liệu vận hành, chia sẻ với team sử dụng.

### Giai đoạn 4 — Closure

- Xem log sau deploy, xác minh không còn request vào endpoint cũ.
- Bỏ deprecated credential/feature flags sau khi đã chắc chắn.
- Ghi build/PR/deployment link, API evidence, ngày owner xác nhận.
- Chỉ đóng ticket khi đã **kiểm chứng trên môi trường thực cần hỗ trợ**, không đóng vì “đã merge PR”.

## 18. Giao tiếp thay đổi tới các nhóm sử dụng Bitbucket

Thông báo nội bộ nên ngắn, có hành động rõ ràng, link nguồn và trách nhiệm.

### Mẫu thông báo thay đổi

> **Chủ đề:** [Bitbucket Cloud] Cần chuyển đổi API/credential trước mốc [ngày UTC].
>
> **Thông báo gốc:** [Atlassian URL], công bố [ngày], cập nhật lần cuối [ngày].
>
> **Điều thay đổi:** [endpoint/hostname/credential/event field] sẽ [đổi/không còn hỗ trợ].
>
> **Hệ thống chịu ảnh hưởng:** [repository/CI bot/app/deploy env].
>
> **Owner và thời hạn nội bộ:** [team/người] — [ngày].
>
> **Hành động:** [thay thế method/path/token, kiểm thử staging, PR cần review].
>
> **Rủi ro nếu không chuyển đổi:** [Git fail, API 410, webhook reject, pipeline không publish].
>
> **Bằng chứng hoàn thành:** [test, PR, pipeline, production metrics].
>
> **Liên hệ khẩn:** [kênh vận hành được tổ chức phê duyệt].

Trong thực tế nên gửi thông báo có **múi giờ cụ thể** và ghi tình trạng **đã xác minh/chưa xác minh**. Không phát tán URL có secret hoặc auth headers.

## 19. Sự cố thường gặp trong quản trị thay đổi

| Triệu chứng | Nguyên nhân thường gặp | Giải pháp |
| --- | --- | --- |
| Không ai thấy thông báo cho đến khi service lỗi. | Không subscribe / không có owner đọc feed. | Thiết lập feed/status subscription và người trực dự phòng. |
| Dùng deadline cũ dù vendor đã gia hạn. | Không theo Community/updated notice. | Ghi source date, last checked và cập nhật register. |
| Nghĩ changelog “Added” không ảnh hưởng. | Client strict schema. | Test JSON field bổ sung, đổi schema có kiểm soát. |
| Tìm trong status page nhưng không thấy EOL. | Statuspage dành cho tình trạng hệ thống. | Xem developer changelog và deprecation notice. |
| API cũ trả 410, retry vô hạn. | Client coi Gone như timeout. | Chuyển replacement, không retry lỗi permanent. |
| Chỉ sửa developer laptop, Jenkins vẫn fail SSH. | Không inventory CI/mirrors/runner. | Inventory theo consumer, cập nhật templates và host configs. |
| API token mới 403. | Sai auth type/scopes/quyền. | Xem API reference và policy thay vì cấp Admin đại trà. |
| Pull request có build xanh nhưng production vẫn gọi API cũ. | PR chưa deploy hoặc background job khác. | Tra runtime/Deployments, kiểm tra logs thực tế. |
| Forge app gửi event mới bị reject. | Validator không chấp nhận optional fields. | Cập nhật contract, vẫn giữ required-field validation. |
| Cứ thấy 5xx thì cho là breaking change. | Có thể là vendor incident/proxy. | Đối chiếu Statuspage, trace, API error, thời điểm. |
| Không có kế hoạch rollback sau EOL. | Nhầm rollback code với rollback vendor API. | Thiết kế disable/fallback sang client mới. |
| Ticket được đóng ngay sau code merge. | Chưa có bằng chứng staging/production. | Đặt acceptance criteria và hậu kiểm. |

## 20. Bài thực hành theo ba thông báo Atlassian

**Bối cảnh giả định:** Nhóm `acme-dev` có một bot Code Search, Jenkins mirror Git SSH, ứng dụng Forge nhận PR events và tài khoản API scripts. Không có hệ thống thật nào được chỉnh trong bài thực hành.

### Phần A — Phân tích notice API

Atlassian công bố ngày **26/10/2026** rằng Code Search API cũ dừng vào **15/11/2026**.

1. Xác định các endpoint cũ và replacement method/path.
2. Viết inventory tối thiểu cho một bot dùng `GET /2.0/workspaces/{workspace}/search/code`.
3. Phân loại brownout khác outage và diễn giải HTTP 410.
4. Đề xuất contract tests, PR review và internal deadline trước brownout.
5. Viết tiêu chí đóng ticket có production evidence.

### Phần B — Theo dõi notice cập nhật

Bạn tìm bài app password ngày 09/06/2025, Support KB còn nhắc 09/06/2026, và bài Atlassian Team cập nhật 03/06/2026 ghi EOL **28/07/2026**.

1. Bản ghi thay đổi cần lưu những trường ngày nào?
2. Nguồn nào nên dùng để cập nhật final deadline và vì sao?
3. Khi API dùng app password trả 401 vào brownout, có phải Atlassian outage không?
4. Các bước chuyển credential được ưu tiên thế nào để giảm rủi ro?
5. Ai cần ký duyệt thu hồi app password và xác nhận scripts không còn dùng?

### Phần C — Thay đổi tương thích nhưng app lỗi

Một Forge event mới có `actor.displayName`, `workspace.slug`. App đang reject mọi field không nằm trong schema cũ.

1. Đây là nhãn thay đổi nào trên changelog?
2. Cần sửa parser ra sao mà vẫn giữ những kiểm tra bảo mật?
3. Vì sao test chỉ với payload cũ không phát hiện vấn đề?
4. Pipeline Successful có đủ chứng minh event receiver đang xử lý event mới không?

### Phần D — Mẫu change register

| ID | Notice source | Published/updated | Effective/EOL | Consumers | Priority | Owner | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BB-2026-001 | App passwords | 2025 / 2026 | 28/07/2026 | API scripts, Git bots | P0/P1 theo thời điểm | ... | ... | ... |
| BB-2026-002 | Code Search API | 26/10/2026 | 15/11/2026 | Search bot | P0/P1 theo thời điểm | ... | ... | ... |
| BB-2026-003 | Forge event fields | 15/12/2026 | Additive rollout | Strict parser | P2 nếu fail | ... | ... | ... |
| BB-2026-004 | Git SSH hostname | 12/05, 21/10 update | 10/12/2026 | Jenkins/mirrors | P0/P1 theo thời điểm | ... | ... | ... |

**Đáp án định hướng:** (A) phải đổi GET sang POST và kiểm tra request format; 410 là Gone theo notice; (B) dùng notice cập nhật chính thức mới nhất, lưu version lịch sử và kiểm tra bot credentials; (C) chấp nhận trường bổ sung nhưng vẫn kiểm tra required keys/signature; (D) điền owner, link, deadline, kết quả trên môi trường thật, không tự đánh dấu Done.

## 21. Checklist quản trị Cloud và migration

- [ ] Có ít nhất một người và một dự phòng theo dõi Bitbucket developer changelog.
- [ ] Đã cấu hình bộ lọc/RSS Atlassian developer changelog cho các components nhóm dùng.
- [ ] Có Statuspage subscription **riêng** cho outage/maintenance.
- [ ] Mỗi notice có canonical URL, published/updated date và effective/EOL date.
- [ ] Có inventory Git SSH/HTTPS, API, webhooks, Forge/Connect apps, Pipelines và runners.
- [ ] Đã rà soát code/config, vendor apps và scheduled jobs ngoài default branch.
- [ ] Đã phân biệt product feature update với deprecation/removed/brownout.
- [ ] Không khẳng định một thời hạn chung nếu thông báo không ghi.
- [ ] Không dùng deadline cũ khi Atlassian đã phát hành thông báo cập nhật.
- [ ] Mỗi thay đổi ảnh hưởng hệ thống có owner, risk priority và internal deadline.
- [ ] Đã kiểm tra auth loại token/scopes mới mà không làm lộ credential.
- [ ] Migration có contract tests cho method/path/body/schema/errors/pagination.
- [ ] Parser xử lý optional/additive fields không làm mất các kiểm tra bắt buộc.
- [ ] Có Git/CI/PR checks và production rollout/monitoring phù hợp.
- [ ] Với API đã EOL, rollback không quay về client phụ thuộc endpoint cũ.
- [ ] Có plan xử lý khi vendor outage khác với planned brownout.
- [ ] PR và merge checks của đúng commit đã đạt, có deployment evidence.
- [ ] Change register ghi cả kết quả Not applicable với bằng chứng.
- [ ] Sau deploy không còn traffic đến API/hostname/credential cũ nếu đã ngừng hỗ trợ.
- [ ] Đã báo các nhóm sử dụng và lưu runbook/evidence theo quyền phù hợp.

## 22. Tài liệu Atlassian tham khảo

1. [Bitbucket Cloud developer changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — nguồn thay đổi Bitbucket API/Connect, notices, mốc thời gian và cách migrate; được kiểm tra đến 15/12/2026.
2. [Atlassian developer changelog + filtered RSS](https://developer.atlassian.com/changelog/) — thông báo Forge/platform và RSS có thể theo filter.
3. [Bitbucket Cloud REST API reference](https://developer.atlassian.com/cloud/bitbucket/rest/) — endpoint, HTTP methods, auth, scopes, pagination và schemas.
4. [Bitbucket Cloud support](https://support.atlassian.com/bitbucket-cloud/) — tài liệu, KB, What's new, Community và trang status.
5. [Atlassian Cloud updates](https://confluence.atlassian.com/cloud/blog) — blog cập nhật tính năng/sản phẩm.
6. [Bitbucket status](https://bitbucket.status.atlassian.com/) — tình trạng Git HTTPS/SSH, API, Pipelines, Webhooks, Packages, maintenance/incident.
7. [Atlassian developer status](https://developer.status.atlassian.com/) — tình trạng developer/Forge platform.
8. [Các cách nhận maintenance/incident reports](https://support.atlassian.com/bitbucket-cloud/kb/what-are-the-different-ways-to-get-bitbucket-cloud-maintenance-incident-reports/) — email, Slack, webhook và lựa chọn khác.
9. [Thông báo ban đầu về Bitbucket app passwords](https://www.atlassian.com/blog/bitbucket/bitbucket-cloud-transitions-to-api-tokens-enhancing-security-with-app-password-deprecation) — kế hoạch ngày 09/06/2025.
10. [App password brownouts và cập nhật EOL 28/07/2026](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps) — Atlassian Team.
11. [Thông báo chuyển SSH hostname và cập nhật 21/10/2026](https://community.atlassian.com/forums/discussion/3234032/upcoming-change-to-bitbucket-cloud-ssh-access-move-from-bitbucket-org-to-ssh-bitbucket-org) — brownout và mốc 10/12/2026.
12. [Scopes của Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/) — đối chiếu OAuth và các scope tích hợp; kiểm tra docs của endpoint thực tế.
13. [Bitbucket Community](https://community.atlassian.com/) — các bài từ Atlassian Team và FAQ cập nhật.

## Tổng kết

Quản trị Bitbucket Cloud không dừng ở việc cấu hình quyền repository. Đội vận hành cần **theo dõi các kênh chính thức**, phân biệt **cập nhật tính năng, API contract, deprecation, brownout, EOL và incident**, duy trì **inventory các tích hợp**, rồi chuyển từng notice thành **ticket có owner, deadline, kế hoạch kiểm thử và bằng chứng hoàn tất**. Các tình huống 2026 cho thấy deadline có thể được cập nhật, API thay đổi cả method/body, hostname Git có thể chuyển và trường JSON mới có thể làm client strict schema lỗi. Vì vậy, hãy **đối chiếu thông báo mới nhất với hệ thống đang chạy**, triển khai qua PR/merge checks, theo dõi production và đóng việc chỉ khi không còn phụ thuộc cơ chế đã ngừng hỗ trợ.
