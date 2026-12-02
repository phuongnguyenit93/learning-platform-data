# Xác định người chịu trách nhiệm hỗ trợ và nâng cấp plugin

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo trải nghiệm tự phục vụ cho lập trình viên. Hệ sinh thái plugin giúp portal tích hợp CI/CD, SCM, Kubernetes, observability, security và nhiều hệ thống nội bộ. Tuy nhiên, cài được một plugin chỉ là bước đầu. Để plugin tiếp tục hoạt động an toàn, tổ chức cần biết ai xử lý lỗi, ai theo dõi upstream, ai kiểm tra tương thích và ai chịu trách nhiệm triển khai bản nâng cấp.

Một plugin có thể có nhiều bên liên quan:

- Nhóm hoặc cá nhân duy trì mã nguồn plugin ở upstream.
- Nhóm Platform Engineering tích hợp plugin vào Backstage và vận hành portal.
- Nhóm sở hữu nghiệp vụ chịu trách nhiệm cấu hình, dữ liệu và cách dùng plugin.
- Nhóm Security đánh giá rủi ro, lỗ hổng và quyền truy cập.
- Nhà cung cấp thương mại, nếu plugin đi kèm dịch vụ hoặc hợp đồng hỗ trợ.

Các vai trò này không tự động thuộc về cùng một nhóm. Backstage core maintainers, community plugin maintainers và đội vận hành Backstage của doanh nghiệp có phạm vi trách nhiệm khác nhau. Nếu không xác định ranh giới từ đầu, issue có thể bị chuyển qua lại, plugin không được nâng cấp trong thời gian dài hoặc một bản phát hành không có người kiểm thử.

Sau bài học, người học có thể:

1. Xác định upstream maintainer, internal owner và operator của từng plugin.
2. Đánh giá nguồn gốc, mức độ duy trì, tài liệu, license và compatibility trước khi cài.
3. Thiết lập ma trận RACI và support tier cho plugin.
4. Quản lý inventory plugin cùng owner, version, dependency và support channel.
5. Lập lịch nâng cấp theo Backstage release và package version policy.
6. Xử lý breaking change, security advisory và plugin ngừng duy trì.
7. Thiết kế quy trình tiếp nhận issue, escalation, rollback và deprecation.

## 2. Vì sao phải xác định ownership?

Plugin thường gồm frontend package, backend package và các package dùng chung. Có plugin chỉ có frontend, có plugin chỉ cung cấp backend module; một số plugin được chia thành nhiều package hoặc phụ thuộc vào API của Backstage. Việc cài package vào app không có nghĩa upstream sẽ hỗ trợ cấu hình riêng, dữ liệu, credential hoặc hạ tầng của doanh nghiệp.

Ví dụ, khi Kubernetes tab không hiển thị workload:

- Upstream maintainer có thể chịu trách nhiệm sửa lỗi trong Kubernetes plugin.
- Platform Engineering kiểm tra backend plugin, cluster locator, deployment và log của portal.
- Nhóm Kubernetes/platform infrastructure kiểm tra API server, RBAC, network và cluster credentials.
- Service owner xác nhận Catalog annotations và label trên workload có khớp nhau không.

Nếu chỉ gửi một issue cho tác giả plugin mà không xác định lỗi nằm ở đâu, thời gian xử lý sẽ kéo dài. Ngược lại, nếu lỗi nằm trong code upstream mà nhóm Platform cứ sửa workaround tại chỗ, tổ chức sẽ phải duy trì một fork lâu dài.

Hãy phân biệt ba câu hỏi:

1. **Ai sở hữu code?** Người hoặc nhóm review PR, phát hành package và sửa lỗi upstream.
2. **Ai sở hữu tích hợp?** Người hoặc nhóm giữ plugin tương thích với Backstage app, cấu hình và hệ thống doanh nghiệp.
3. **Ai sở hữu vận hành?** Người hoặc nhóm theo dõi availability, incident, credential, rollout và rollback.

## 3. Các lớp ownership trong hệ sinh thái Backstage

### 3.1. Backstage core maintainers

Các core maintainers và project area maintainers quản lý những phần nền tảng của dự án Backstage trong phạm vi repository/project area mà họ sở hữu. Các thành phần cốt lõi của Backstage tiếp tục được duy trì trong repository chính để bảo đảm nền tảng và các API chung có đầu mối quản trị rõ ràng.

Khi dùng core plugin hoặc core package, adopter có thể báo lỗi và đóng góp theo quy trình upstream. Tuy nhiên, core maintainers không tự động chịu trách nhiệm cho deployment, cấu hình, database, proxy hoặc tích hợp riêng của doanh nghiệp.

### 3.2. Community Plugin Maintainer

Backstage Community Plugins có vai trò **Plugin Maintainer** được ghi nhận qua CODEOWNERS. Với plugin trong repository `backstage/community-plugins`, maintainer có trách nhiệm:

- Review phần lớn pull request của plugin.
- Phản hồi GitHub issue liên quan tới plugin.
- Giữ plugin cập nhật với Backstage libraries và dependency khác.
- Làm theo quy trình review và hỗ trợ contributor.

Mỗi plugin có thể có một hoặc nhiều code owner. Vai trò này là ownership của plugin trong community repository; không phải lời hứa SLA thương mại cho mọi người sử dụng plugin.

### 3.3. Maintainer của plugin bên ngoài

Plugin được phát hành từ repository riêng, tổ chức khác hoặc vendor có vòng đời riêng. Người dùng cần xem README, package metadata, CODEOWNERS, release history, issue tracker và security policy để tìm đúng đầu mối.

Không nên suy ra một plugin được hỗ trợ chính thức chỉ vì nó xuất hiện trong plugin directory, có nhiều lượt tải hoặc có package trên npm. Directory giúp khám phá plugin; mức hỗ trợ phải được xác minh từ maintainer, repository và thỏa thuận với nhà cung cấp.

### 3.4. System integrator và Platform Engineering

FAQ của Backstage xác định system integrator — thường là nhóm infrastructure trong tổ chức — chịu trách nhiệm duy trì Backstage trong môi trường triển khai của chính tổ chức.

Trong DEVOPS_BACKSTAGE, Platform Engineering thường là owner của:

- Danh mục plugin được phép dùng và quy tắc tiếp nhận plugin mới.
- Phiên bản Backstage app, frontend/backend package và dependency.
- Cấu hình plugin, proxy, secrets, identity và permission integration.
- Build, deploy, monitoring, incident response và rollback.
- Lịch nâng cấp, compatibility matrix và kiểm tra sau nâng cấp.
- Quy trình deprecation và thay thế plugin.

Platform Engineering có thể giao một phần công việc cho nhóm plugin nội bộ, nhưng vẫn cần một owner chịu trách nhiệm cuối cùng cho dịch vụ portal.

### 3.5. Nhóm sở hữu nghiệp vụ và Security

Service owner hoặc nhóm DevOps sử dụng plugin chịu trách nhiệm về ý nghĩa nghiệp vụ của dữ liệu, Catalog metadata, entity relation, mapping tới hệ thống nguồn, tài khoản dịch vụ, quyền truy cập và kiểm thử luồng người dùng.

Security team tư vấn và kiểm soát license, nguồn gốc dependency, quyền OAuth/token/service account, vulnerability, secret handling và quy trình xử lý security advisory theo policy nội bộ.

## 4. Xác định owner trước khi cài plugin

Trước khi đưa plugin vào production, hãy kiểm tra nguồn gốc và khả năng duy trì:

| Nơi kiểm tra | Cần xác minh |
| --- | --- |
| Backstage Plugin Directory | Plugin giải quyết nhu cầu gì, package và repository nào được liên kết |
| Community Plugins documentation | Plugin có nằm trong community repository, workspace và ownership nào |
| Repository README | Cách cài đặt, cấu hình, dependency, giới hạn và support channel |
| CODEOWNERS | Ai được yêu cầu review và sở hữu code |
| GitHub Issues/Discussions | Maintainer có phản hồi issue không, lỗi tồn đọng và cách cộng đồng hỗ trợ |
| Releases/CHANGELOG | Tần suất phát hành, bug fix, breaking change và upgrade path |
| CI workflows | Có build, lint, typecheck, unit/integration test và release automation không |
| package.json | Package name, version, peer dependencies, Node engine và license |
| Security policy/advisories | Cách báo cáo lỗ hổng và lịch sử xử lý bảo mật |

### 4.1. Đánh giá mức độ duy trì

Không dùng một chỉ số duy nhất để kết luận plugin tốt hay xấu. Hãy đánh giá tổng thể:

- **Ownership:** Có maintainer hoặc team chịu trách nhiệm rõ ràng không?
- **Responsiveness:** Issue và PR có được triage, phản hồi và review không?
- **Release activity:** Có bản phát hành tương thích với các release Backstage gần đây không?
- **Compatibility:** Plugin hỗ trợ frontend/backend system mà portal đang dùng không?
- **Test quality:** Có test tự động và quy trình release đáng tin cậy không?
- **Documentation:** Có hướng dẫn cài đặt, cấu hình, authentication, migration và troubleshooting không?
- **Security:** Có security policy, dependency scanning và cách nhận advisory không?
- **License:** License có phù hợp chính sách pháp lý của tổ chức không?
- **Exit path:** Nếu plugin ngừng duy trì, tổ chức có thể fork, thay thế hoặc tự xây dựng không?

Nếu một plugin quan trọng không có owner, không có release trong thời gian dài và issue bảo mật không được phản hồi, hãy xem đó là rủi ro vận hành. Có thể yêu cầu vendor support, nhận ownership nội bộ, fork có kiểm soát hoặc chọn giải pháp khác.

### 4.2. Plugin directory không phải hợp đồng hỗ trợ

Plugin directory giúp khám phá package trong hệ sinh thái. Việc được liệt kê không đồng nghĩa Backstage project bảo đảm plugin tương thích với mọi phiên bản, có SLA phản hồi issue, maintainer phải sửa lỗi theo thời hạn doanh nghiệp mong muốn hoặc được kiểm thử với cấu hình riêng của tổ chức.

Đầu mối support cần được ghi trong hồ sơ plugin của doanh nghiệp. Nếu cần cam kết response time, escalation hoặc security patch window, phải có thỏa thuận nội bộ hoặc hợp đồng vendor riêng.

## 5. Thiết lập ma trận trách nhiệm RACI

RACI phân biệt bốn vai trò:

- **R — Responsible:** trực tiếp thực hiện công việc.
- **A — Accountable:** chịu trách nhiệm cuối cùng và phê duyệt kết quả.
- **C — Consulted:** được tham vấn trước quyết định.
- **I — Informed:** được thông báo.

Một mô hình tham khảo cho DEVOPS_BACKSTAGE:

| Hoạt động | Platform Engineering | Internal plugin owner | Service owner | Security | Upstream/vendor |
| --- | --- | --- | --- | --- | --- |
| Phê duyệt plugin đưa vào portal | A/R | C | C | C | I |
| Đánh giá code và dependency | A | R | C | R/C | C |
| Tích hợp frontend/backend | A | R | C | C | C |
| Cấu hình dữ liệu và entity mapping | C | C | A/R | I | I |
| Vận hành Backstage runtime | A/R | C | I | C | I |
| Triage lỗi deployment/config | A/R | R/C | R/C | C | I |
| Sửa lỗi trong code plugin nội bộ | A | R | C | C | I |
| Sửa lỗi upstream | C | R (reproduce/PR) | I | C nếu liên quan security | A/R theo quy trình upstream |
| Lên kế hoạch nâng cấp package | A | R | C | C | I |
| Kiểm thử luồng nghiệp vụ | C | R/C | A/R | C | I |
| Xử lý lỗ hổng | A | R | I | A/R về policy | R nếu lỗi thuộc upstream |
| Deprecate hoặc thay thế plugin | A/R | R | C/R migration | C | I |

Ma trận này là mẫu nội bộ, không phải phân công bắt buộc của Backstage. Mỗi tổ chức cần điều chỉnh theo cơ cấu team và hợp đồng vendor. Quan trọng là mỗi hoạt động chỉ có một accountable owner rõ ràng.

### 5.1. Không gộp upstream support với internal support

Khi một plugin gặp sự cố, nhóm Platform phải xác định lớp lỗi trước khi escalation:

| Lớp lỗi | Owner đầu tiên |
| --- | --- |
| Backstage deployment, ingress, database, runtime | Platform Engineering |
| Plugin config, frontend extension, backend module wiring | Internal plugin owner/Platform |
| Catalog entity, owner, annotation, source data | Service owner và Catalog owner |
| API/token/permission tới hệ thống ngoài | Owner của integration và Security |
| Bug có thể tái hiện trong code plugin upstream | Upstream maintainer hoặc vendor |
| CVE trong dependency/plugin | Security cùng internal plugin owner và Platform |

Upstream maintainer không có nghĩa vụ sửa cấu hình hoặc triển khai portal của doanh nghiệp. Platform cũng không nên chuyển mọi lỗi hiển thị cho upstream khi chưa tái hiện được lỗi trong plugin.

## 6. Plugin inventory: một nguồn thông tin ownership

Khi portal có nhiều plugin, ownership không thể chỉ nằm trong trí nhớ của một vài kỹ sư. Hãy duy trì inventory tập trung, có thể được quản lý như tài liệu vận hành hoặc Catalog entity.

Mỗi bản ghi nên có:

| Trường | Nội dung |
| --- | --- |
| Plugin ID | ID dùng trong Backstage |
| Package(s) | Tên frontend/backend/common package |
| Source repository | URL repository upstream hoặc nội bộ |
| Origin | Core, community, vendor hoặc internal |
| Installed version | Phiên bản đang chạy trong production |
| Target version | Phiên bản dự kiến nâng cấp |
| Backstage compatibility | Release range hoặc peer dependency đã xác minh |
| Frontend/backend pair | Package nào phải nâng cấp cùng nhau |
| Upstream maintainer | Team/code owner/support channel |
| Internal technical owner | Nhóm chịu trách nhiệm tích hợp và nâng cấp |
| Business owner | Team sử dụng và xác nhận chức năng |
| Support tier | Mức hỗ trợ do tổ chức định nghĩa |
| Last verified | Ngày kiểm tra tương thích gần nhất |
| Last upgrade | Ngày nâng cấp production gần nhất |
| Security status | Advisory/CVE đang mở và hạn xử lý |
| Exit plan | Cách thay thế, fork hoặc gỡ bỏ |

### 6.1. Ví dụ inventory

| Plugin | Nguồn | Internal owner | Support tier | Việc cần theo dõi |
| --- | --- | --- | --- | --- |
| Kubernetes | Backstage core | Platform Engineering | Supported | RBAC, cluster auth, frontend/backend version |
| Tech Radar | Community plugin | Developer Experience | Community-backed | Maintainer, release notes, compatibility |
| Release Insights | Internal | DevOps Enablement | Supported | API contract, tests, owner rotation |

Tên team và support tier trong bảng chỉ là ví dụ minh họa. Tổ chức phải xác nhận owner thật trước khi đưa plugin vào production.

### 6.2. Đưa ownership vào Software Catalog

Có thể biểu diễn plugin như một Component trong Catalog để owner, lifecycle và tài liệu được quản lý theo cùng cách với các thành phần khác:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-plugin-release-insights
  title: Release Insights Plugin
  description: Hiển thị thông tin phát hành từ hệ thống CI/CD nội bộ
  tags:
    - backstage-plugin
    - internal
  links:
    - url: https://git.example.com/platform/release-insights
      title: Source repository
    - url: https://docs.example.com/platform/release-insights
      title: Operations guide
spec:
  type: library
  lifecycle: production
  owner: group:platform-engineering
~~~

Ví dụ này thể hiện owner nội bộ của package. Nếu muốn lưu thêm upstream maintainer, support tier, version hoặc ngày review, tổ chức có thể mở rộng quy ước metadata/annotations theo schema nội bộ và kiểm tra tính nhất quán bằng policy. Không tự coi những field tùy chỉnh này là annotation chuẩn của Backstage.

## 7. Thiết kế support tier cho plugin

Backstage không tự gán SLA cho plugin. Support tier là chính sách nội bộ giúp người dùng biết mức độ cam kết của Platform Engineering.

| Tier | Ý nghĩa | Điều kiện tối thiểu |
| --- | --- | --- |
| **Supported** | Plugin phục vụ năng lực quan trọng của portal và có owner nội bộ | Internal owner, CI, test, tài liệu vận hành, security review, lịch nâng cấp và escalation |
| **Community-backed** | Plugin do community/vendor duy trì, tổ chức tích hợp và theo dõi | Upstream maintainer đã xác minh, compatibility test, internal contact, quy trình báo lỗi |
| **Experimental** | Plugin thử nghiệm hoặc có mức độ quan trọng thấp | Owner thử nghiệm, môi trường giới hạn, cảnh báo rõ và ngày review/deprecation |

Support tier không đồng nghĩa nguồn gốc. Một community plugin có thể được tổ chức xếp Supported nếu Platform nhận ownership, viết test, duy trì fork hoặc có hợp đồng vendor. Một plugin core cũng vẫn cần internal operator chịu trách nhiệm deployment và cấu hình.

### 7.1. Định nghĩa response target

Với mỗi tier, tổ chức có thể quy định thời gian xác nhận issue, triage và xác định severity, cung cấp workaround, cập nhật trạng thái cho người báo lỗi, thời hạn xử lý lỗ hổng và thời gian thông báo deprecation. Các con số cụ thể phải được thống nhất trong policy nội bộ hoặc hợp đồng. Không gán các response target này cho maintainer upstream nếu họ chưa cam kết.

## 8. Hiểu versioning trước khi nâng cấp

Backstage có hai lớp version cần phân biệt:

1. **Backstage release:** tập hợp các package cốt lõi đã được xác minh hoạt động cùng nhau. Main release line có lịch phát hành hàng tháng; next release line phát hành hàng tuần để preview thay đổi sắp tới.
2. **Package version:** mỗi package riêng lẻ dùng semantic versioning (SemVer), độc lập với số phiên bản Backstage release.

Một ứng dụng có thể dùng nhiều package với số version khác nhau. Không nên giả định tất cả package `@backstage/*` phải có cùng chuỗi version; cần tuân theo release policy và dependency constraints.

### 8.1. Các nguyên tắc version skew quan trọng

Theo Backstage Release & Versioning Policy:

- Các package thuộc nhóm App Core trong cùng setup phải cùng Backstage release.
- App Core phải ở cùng hoặc mới hơn Plugin Core và các dependency bắc cầu của plugin.
- Với một plugin, các package thuộc Plugin Core/Library của plugin phải theo cùng Backstage release.
- Frontend plugin và backend plugin tương ứng phải ở cùng release.
- Khi nâng cấp một cặp frontend/backend, backend phải được deploy trước hoặc deploy cùng frontend.

Điều này đặc biệt quan trọng với plugin có cả frontend và backend. Frontend mới có thể gọi API hoặc dựa vào response shape mà backend cũ chưa hỗ trợ.

### 8.2. Release stage của API

Các export của package có thể được đánh dấu:

- `@public`: API ổn định, có thể import từ package entry point chính.
- `@beta`: API thử nghiệm ở mức beta, thường được import qua subpath /beta hoặc /alpha theo package.
- `@alpha`: API còn thay đổi mạnh, cần chấp nhận rủi ro tương thích cao hơn.

Khi plugin dùng API alpha/beta của Backstage, upgrade framework có thể cần thay đổi code ngay cả khi package version chưa có major bump. Trước khi dùng, hãy kiểm tra release stage trong API report và changelog.

### 8.3. Đọc changelog và dependency

Trước khi nâng cấp, kiểm tra breaking changes trong changelog, peer dependencies, Node.js và TypeScript engine requirements, frontend/backend package pair, release stage của API, và plugin có yêu cầu cấu hình mới, migration hoặc quyền mới không.

Đừng chỉ dựa vào việc package manager cài dependency thành công. Cài được package không chứng minh plugin chạy đúng với Backstage app.

## 9. Quy trình nâng cấp plugin có kiểm soát

### 9.1. Bước 1 — Lập danh sách thay đổi

Từ inventory, xác định plugin cần nâng cấp và lý do: security advisory/CVE, bug fix, tính năng cần thiết, Backstage core release mới, dependency hết hỗ trợ hoặc upstream ngừng phát hành phiên bản cũ.

Ghi lại version hiện tại, target version, release notes, dependency tree và người chịu trách nhiệm kiểm thử.

### 9.2. Bước 2 — Kiểm tra compatibility

Đọc README, changelog, peer dependencies, migration guide và issue liên quan. Với plugin có frontend/backend pair, xác định thứ tự deploy và API compatibility. Với plugin cộng đồng, xác nhận maintainer còn hoạt động và release mới có hỗ trợ Backstage version mà tổ chức đang dùng.

Nếu dùng API alpha/beta, kiểm tra diff API và chuẩn bị sửa code tích hợp nếu cần.

### 9.3. Bước 3 — Nâng cấp Backstage packages và plugin

Backstage CLI có lệnh bump các package `@backstage` trong monorepo:

~~~sh
yarn backstage-cli versions:bump
~~~

Lệnh này nâng cấp các package Backstage theo main release line mặc định, giúp giữ quan hệ dependency giữa chúng. Có thể chọn release cụ thể:

~~~sh
yarn backstage-cli versions:bump --release 1.57.0
~~~

Hoặc theo dõi next release line:

~~~sh
yarn backstage-cli versions:bump --release next
~~~

Với plugin ngoài scope `@backstage`, có thể dùng `--pattern` để mở rộng phạm vi bump:

~~~sh
yarn backstage-cli versions:bump --pattern '@{backstage,roadiehq}/*'
~~~

Không dùng `next` cho production nếu tổ chức chưa chấp nhận rủi ro preview/breaking changes. Khi dùng Backstage Yarn plugin, có thể dùng version range `backstage:^` để package version được suy ra từ `backstage.json`; đảm bảo file này có mặt trong CI và container build.

### 9.4. Bước 4 — Dùng Upgrade Helper và codemod

Sau khi bump package:

1. So sánh `backstage.json` trước và sau nâng cấp.
2. Đọc changelog của Backstage release và plugin.
3. Dùng Backstage Upgrade Helper để xem thay đổi giữa hai release.
4. Chạy codemod tương ứng nếu release có cung cấp.
5. Kiểm tra thay đổi từ `create-app` template nếu có.
6. Cập nhật config, backend module registration và frontend extension theo migration guide.

`create-app` template không tự cập nhật cấu trúc app/backend đã tạo trước đó. Vì vậy, khi nâng cấp package cần đọc changelog `@backstage/create-app` và áp dụng các thay đổi template phù hợp.

### 9.5. Bước 5 — Kiểm thử

| Lớp | Ví dụ kiểm tra |
| --- | --- |
| Install/build | Package resolve, TypeScript compile, frontend/backend build |
| Unit | Component, API client, transformer, permission logic |
| Integration | Backend gọi API nguồn, auth flow, database và proxy |
| Contract | Frontend gọi đúng backend API, response schema tương thích |
| End-to-end | Người dùng mở entity page và thực hiện luồng chính |
| Security | Token scope, authorization, secret redaction và dependency scan |
| Upgrade regression | Config cũ, Catalog metadata, TechDocs link và custom extension |

Không chỉ kiểm tra portal khởi động thành công. Hãy chạy các luồng nghiệp vụ mà plugin được cài để phục vụ.

### 9.6. Bước 6 — Deploy staging và production

Quy trình triển khai khuyến nghị:

1. Deploy backend package/module trước hoặc cùng thời điểm frontend package tương ứng.
2. Kiểm tra health endpoint và log sau deploy.
3. Thử với một nhóm user hoặc một tập entity canary.
4. Theo dõi error rate, latency, auth failure và dữ liệu hiển thị.
5. Mở rộng rollout sau khi các tiêu chí đạt yêu cầu.
6. Cập nhật inventory và thông báo owner nghiệp vụ.

Với plugin có migration database hoặc thay đổi config không tương thích ngược, cần có kế hoạch chuyển đổi dữ liệu và rollback riêng.

### 9.7. Bước 7 — Rollback

Rollback phải được chuẩn bị trước khi deploy: giữ artifact/container image phiên bản trước, lockfile và commit cấu hình trước nâng cấp; xác định frontend/backend version pair có thể chạy cùng nhau; có phương án rollback migration nếu migration cho phép; và xác định ngưỡng dừng rollout.

Không rollback riêng frontend khi backend mới đã thay đổi API theo cách không tương thích, trừ khi đã xác minh backend hỗ trợ cả hai phiên bản. Với thay đổi schema hoặc dữ liệu không thể đảo ngược, cần kế hoạch forward-fix hoặc restore riêng.

## 10. Tiếp nhận và xử lý support request

### 10.1. Thu thập thông tin ban đầu

Mỗi issue cần có plugin ID/package name, Backstage release, frontend/backend plugin version, Node.js/package manager version, environment bị ảnh hưởng, thời điểm bắt đầu lỗi và thay đổi gần nhất, các bước tái hiện, log đã loại bỏ token/password/personal data/secret, và kết quả kiểm tra ở staging hoặc phiên bản gần nhất.

Không gửi kubeconfig, OAuth token, private key hoặc payload có dữ liệu nhạy cảm vào GitHub issue công khai.

### 10.2. Triage theo lớp

1. **Portal runtime:** kiểm tra backend/frontend deployment, network, database và proxy.
2. **Plugin integration:** kiểm tra package version, config, feature registration và permission.
3. **Source system:** kiểm tra API, rate limit, credential, network và schema từ hệ thống ngoài.
4. **Plugin code:** tạo reproduction tối thiểu trên version được hỗ trợ.
5. **Upstream:** nếu lỗi thuộc plugin code, tìm issue hiện có hoặc tạo issue/PR theo hướng dẫn repository.

Backstage core policy khuyến nghị bug report phải tái hiện được trên release mới nhất. Với plugin community hoặc vendor, tuân theo support policy riêng của repository/vendor; không giả định tất cả có cùng chính sách.

### 10.3. Escalation

| Mức độ | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| P1 — ảnh hưởng portal diện rộng | Backstage không khởi động, nhiều plugin cốt lõi ngừng hoạt động | Incident process của Platform, rollback hoặc workaround |
| P2 — ảnh hưởng năng lực quan trọng | Kubernetes/SCM integration lỗi với nhiều team | Internal owner triage, escalation upstream/vendor khi đã có reproduction |
| P3 — lỗi giới hạn | Một loại result item hoặc một filter bị lỗi | Tạo issue, workaround và đưa vào chu kỳ sửa |
| P4 — cải tiến | UI polish, metadata hoặc tính năng mới | Product backlog và review định kỳ |

Các mức độ và thời gian phản hồi là ví dụ. Tổ chức cần định nghĩa severity, business impact, on-call và SLA nội bộ của mình.

## 11. Bảo mật và supply chain của plugin

Plugin có thể chạy code ở frontend hoặc backend và truy cập API của hệ thống khác. Vì vậy, plugin là một phần của attack surface của developer portal.

Trước khi cài hoặc nâng cấp:

- Xác minh repository, maintainer và package publisher.
- Kiểm tra license và dependency tree.
- Quét CVE và package độc hại theo quy trình supply chain của tổ chức.
- Kiểm tra quyền OAuth, API token và service account mà plugin yêu cầu.
- Chỉ cấp quyền tối thiểu cho backend identity.
- Không đưa secret vào frontend bundle, Catalog annotation hoặc URL.
- Kiểm tra cách plugin log request/response và xử lý dữ liệu.
- Xác minh authorization được enforce ở backend hoặc hệ thống nguồn; ẩn UI không phải access control.
- Theo dõi security advisory từ upstream và vendor.

Khi phát hiện lỗ hổng, Security đánh giá severity/phạm vi, internal plugin owner xác định package/version/môi trường, Platform kiểm tra bản vá và compatibility, rồi nâng cấp khẩn cấp hoặc áp dụng workaround giảm quyền/chặn endpoint/fork patch. Sau cùng xác minh bản vá trong production và lưu bằng chứng xử lý.

Không chờ chu kỳ nâng cấp định kỳ nếu lỗ hổng có nguy cơ cao và đang ảnh hưởng môi trường thật. Thời hạn xử lý cụ thể phải theo security policy của tổ chức.

## 12. Deprecation, thay thế và ngừng hỗ trợ

Plugin có thể cần ngừng sử dụng khi upstream archived, maintainer không còn phản hồi, dependency không tương thích, có rủi ro bảo mật hoặc chức năng đã được plugin khác thay thế.

Quy trình deprecation:

1. **Đề xuất:** ghi rõ lý do, rủi ro và lựa chọn thay thế.
2. **Impact analysis:** xác định page, entity extension, backend route, template, permission và user đang phụ thuộc.
3. **Owner approval:** Platform và các service owner xác nhận kế hoạch chuyển đổi.
4. **Migration:** chuyển dữ liệu/configuration và kiểm thử plugin thay thế.
5. **Communication:** thông báo ngày ngừng hỗ trợ, hành vi thay đổi và hướng dẫn migration.
6. **Disable:** tắt plugin ở staging trước, sau đó production theo rollout.
7. **Remove:** gỡ package, config, secret, proxy route và resource không còn dùng.
8. **Archive:** lưu migration guide, issue history, version cuối và lý do deprecation.

Nếu plugin được fork nội bộ, cần ghi rõ ai sở hữu fork, cách đồng bộ upstream, security patch responsibility và điều kiện chấm dứt fork. Fork không có owner và release process sẽ trở thành dependency nội bộ khó kiểm soát.

## 13. Ví dụ vận hành: plugin Tech Radar

DEVOPS_BACKSTAGE muốn cài `@backstage-community/plugin-tech-radar` để hiển thị công nghệ được sử dụng trong tổ chức.

Quy trình ownership:

1. **Platform Engineering** tiếp nhận yêu cầu và xác minh plugin, repository, license, maintainer, release history và compatibility.
2. **Developer Experience** nhận internal ownership cho cấu hình radar, dữ liệu và trải nghiệm người dùng.
3. **Upstream community maintainers** là đầu mối cho bug trong code plugin theo quy trình community; không chịu trách nhiệm vận hành portal nội bộ.
4. **Security** review nguồn dữ liệu, quyền truy cập và dependency.
5. **Platform Engineering** cài frontend package, cấu hình route/extension, build và deploy.
6. **Developer Experience** xác nhận dữ liệu radar, nhóm phân loại và luồng người dùng.
7. Mỗi chu kỳ nâng cấp, internal owner kiểm tra changelog/compatibility, Platform chạy CI/staging và Security kiểm tra advisory.

Nếu plugin không còn maintainer upstream, tổ chức có thể chọn nhận ownership qua community process, duy trì fork hoặc thay thế bằng plugin khác. Quyết định này phải được phản ánh trong inventory và support tier.

## 14. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE có 35 plugin frontend/backend. Một số plugin thuộc Backstage core, một số ở Community Plugins, ba plugin do công ty tự phát triển và hai plugin được cung cấp theo hợp đồng vendor. Gần đây một plugin CI/CD ngừng phát hành, một plugin khác có breaking change trong backend API.

**Yêu cầu:**

1. Phân loại từng plugin theo origin: core, community, vendor hoặc internal.
2. Xác định upstream maintainer, internal technical owner và business owner.
3. Tạo plugin inventory gồm package/version, repository, support tier, compatibility và last verified.
4. Xây dựng ma trận RACI cho support, upgrade, security và deprecation.
5. Định nghĩa ba support tier và response target nội bộ.
6. Đọc Backstage Release & Versioning Policy và xác định version skew constraints.
7. Lập kế hoạch nâng cấp frontend/backend pair với thứ tự deploy an toàn.
8. Dùng `yarn backstage-cli versions:bump` và Upgrade Helper trong một nhánh thử nghiệm.
9. Thiết kế CI checks cho build, unit, integration, e2e và security scan.
10. Tạo issue triage template có log đã redacted và reproduction steps.
11. Lập kế hoạch xử lý plugin CI/CD đã ngừng duy trì: upstream contribution, fork hoặc replacement.
12. Viết deprecation notice và migration checklist cho service owner.

**Tiêu chí hoàn thành:** Mỗi plugin production có một internal accountable owner; support channel và upstream maintainer được xác định; version hiện tại/target được ghi nhận; frontend/backend pair tuân thủ release policy; có quy trình kiểm thử, rollout, rollback và deprecation.

## 15. Checklist trước production

- [ ] Đã xác định origin và repository của plugin.
- [ ] Đã tìm được upstream maintainer hoặc support channel.
- [ ] Đã có internal technical owner và business owner.
- [ ] Có RACI cho vận hành, issue, nâng cấp và security.
- [ ] Plugin inventory ghi package, version, compatibility và last verified.
- [ ] License, dependency và security policy đã được review.
- [ ] Support tier và response target được định nghĩa nội bộ.
- [ ] Changelog và peer dependencies đã được kiểm tra.
- [ ] Backstage App Core và Plugin Core tuân thủ version skew policy.
- [ ] Frontend/backend plugin pair có version tương thích và deploy đúng thứ tự.
- [ ] API alpha/beta được nhận diện và chấp nhận rủi ro.
- [ ] CI kiểm tra build, test, contract và security.
- [ ] Có staging/canary, monitoring và rollback plan.
- [ ] Secrets và permission tuân thủ least privilege.
- [ ] Có quy trình escalation tới upstream/vendor.
- [ ] Có kế hoạch nhận ownership hoặc thay thế khi plugin bị bỏ duy trì.
- [ ] Deprecation có migration guide và thông báo cho owner.

## 16. Ghi nhớ

Ownership plugin có ba lớp: **upstream maintainer** sở hữu mã nguồn và phát hành plugin; **internal plugin owner** chịu trách nhiệm tích hợp, kiểm thử, compatibility và nâng cấp trong Backstage của doanh nghiệp; **Platform Engineering** chịu trách nhiệm vận hành portal. Service owner xác nhận dữ liệu và nghiệp vụ, Security kiểm soát rủi ro. Community Plugin Maintainer có trách nhiệm review PR, phản hồi issue và cập nhật plugin trong phạm vi community repository, nhưng điều đó không tự tạo SLA cho adopter. Hãy ghi rõ owner và support tier trong inventory, tuân thủ version skew policy, kiểm thử frontend/backend pair, triển khai backend trước hoặc cùng frontend và chuẩn bị rollback. Khi plugin không còn được duy trì, cần có quyết định nhận ownership, fork hoặc thay thế cùng một kế hoạch deprecation có kiểm soát.

## Tài liệu tham khảo

- [Backstage — Technical FAQ: Who Maintains Backstage?](https://backstage.io/docs/faq/technical/)
- [Backstage — Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/)
- [Backstage — Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/)
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/)
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage Community — Governance](https://github.com/backstage/community/blob/main/GOVERNANCE.md)
- [Backstage Community Plugins — Repository and Workflow](https://github.com/backstage/community-plugins)
- [Backstage Community Plugins — Contributing Guide](https://github.com/backstage/community-plugins/blob/main/CONTRIBUTING.md)
- [Backstage — Plugin Directory](https://backstage.io/plugins/)
