# Rà soát plugin cộng đồng hoặc plugin nội bộ trước nâng cấp

## 1. Vì sao phải rà soát plugin trước khi nâng cấp?

Trong module **DEVOPS_BACKSTAGE**, người học xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Portal còn tích hợp plugin DevOps, danh tính và các hệ thống nội bộ. Vì vậy, nâng cấp Backstage không chỉ là thay version của core packages: một thay đổi có thể ảnh hưởng frontend extension, backend API, Catalog processing, permission, cấu hình, dữ liệu và quy trình tự phục vụ.

Plugin cộng đồng có thể được duy trì bên ngoài nhóm Platform; plugin nội bộ có thể phụ thuộc API hoặc service riêng của tổ chức. Cả hai đều có thể ngừng tương thích khi Backstage thay đổi API, backend architecture, package exports hoặc config schema. Một plugin vẫn build được cũng có thể lỗi khi khởi động hoặc trả dữ liệu sai ở runtime.

Trước khi nâng cấp, cần có quyết định dựa trên bằng chứng:

1. Plugin nào đang được sử dụng và quan trọng tới đâu?
2. Ai chịu trách nhiệm bảo trì plugin?
3. Plugin có được duy trì, phát hành và hỗ trợ không?
4. License và chuỗi cung ứng phần mềm có phù hợp không?
5. Plugin tương thích với Backstage release mục tiêu không?
6. Frontend/backend architecture có tương thích không?
7. Config, permission, data contract và migration có thay đổi không?
8. Có CVE hoặc rủi ro bảo mật nào chưa được xử lý không?
9. Test nào chứng minh plugin hoạt động sau nâng cấp?
10. Nếu lỗi, có thể rollback an toàn không?

Bài học này hướng dẫn cách lập inventory, đánh giá plugin cộng đồng và nội bộ, xây dựng compatibility matrix, kiểm tra release notes và dependency graph, thử nâng cấp trong môi trường cô lập, rồi ghi quyết định giữ, nâng cấp, thay thế hoặc loại bỏ plugin.

Sau bài học, người học có thể:

- Lập danh mục plugin và xác định mức độ quan trọng.
- Đánh giá sức khỏe dự án, maintainer, license và release cadence.
- Rà soát dependency, peer dependency và API compatibility.
- Phân biệt frontend plugin, backend plugin và integration service.
- Đánh giá thay đổi config, permission, schema và data contract.
- Kiểm tra CVE, provenance, SBOM và nguồn package.
- Thiết kế test matrix và upgrade rehearsal.
- Chọn chiến lược nâng cấp, thay thế hoặc tự duy trì plugin.
- Xây dựng rollback plan và decision record.
- Đưa ra kết luận có owner, bằng chứng và điều kiện chấp nhận.

## 2. Phạm vi plugin cần rà soát

### 2.1. Plugin cộng đồng

Plugin cộng đồng thường được phát triển công khai, có thể được phát hành qua package registry và có issue tracker/repository riêng. Lợi ích là có thể tái sử dụng công sức của cộng đồng và nhận các cải tiến chung. Rủi ro là lịch phát hành, khả năng phản hồi issue và mức hỗ trợ không nằm hoàn toàn trong quyền kiểm soát của tổ chức.

Cần kiểm tra:

- Repository và package chính thức.
- Maintainer hiện tại.
- Release history và changelog.
- Issue/PR backlog.
- Compatibility statement.
- License.
- Dependency tree.
- Security advisories.
- Quy trình deprecation.
- Khả năng fork hoặc thay thế nếu dự án ngừng hoạt động.

Số lượt tải hoặc số star không chứng minh plugin còn được bảo trì hay tương thích với Backstage release mục tiêu.

### 2.2. Plugin nội bộ

Plugin nội bộ có thể nằm trong monorepo Backstage hoặc repository riêng của tổ chức. Nhóm Platform kiểm soát roadmap và source code, nhưng trách nhiệm bảo trì phải được phân công rõ.

Cần kiểm tra:

- Business owner và technical owner.
- Repository, build pipeline và package publishing.
- API contract với hệ thống nội bộ.
- Backstage API mà plugin sử dụng.
- Team có đủ năng lực duy trì sau upgrade không.
- Test coverage và staging environment.
- Secret, service identity và permission.
- Tài liệu vận hành và incident history.
- Quy trình hỗ trợ khi owner rời nhóm.

Plugin nội bộ không tự động an toàn hơn plugin cộng đồng. Nó vẫn có thể dùng API đã deprecated, dependency dễ tổn thương hoặc quyền truy cập quá rộng.

### 2.3. Các thành phần cần xem xét

| Thành phần | Ví dụ | Rủi ro khi nâng cấp |
|---|---|---|
| Frontend plugin | Catalog card, CI status tab | Extension/API/UI incompatibility |
| Backend plugin | Git integration, deployment API | Backend architecture, service API, route |
| Full-stack plugin | Kubernetes, Scaffolder integration | Contract frontend/backend không khớp |
| Custom action | Scaffolder action nội bộ | Input/output schema, authorization |
| Catalog processor/provider | Đồng bộ entity | Entity schema, ingestion behavior |
| TechDocs integration | Generator/publisher | Build runtime, storage, config |
| Shared library | UI component, API client | Peer dependency và duplicate package |
| Proxy/integration | Gọi hệ thống ngoài | Endpoint, credential, TLS, network |

Không chỉ kiểm tra package có tên plugin. Cần rà soát tất cả package phụ trợ, custom action, processor, provider, shared library và cấu hình liên quan.

## 3. Lập inventory và xác định criticality

### 3.1. Thu thập inventory

Tạo danh sách từ package manifests, lockfile, app registration và backend registration. Đối chiếu với plugin thực sự được sử dụng ở production; package tồn tại trong repository chưa chắc đã được mount hoặc có người dùng.

Inventory nên có:

- Plugin/package name.
- Version hiện tại.
- Nguồn: community, vendor hoặc internal.
- Repository/registry.
- Frontend/backend/both.
- Owner.
- Capability được cung cấp.
- Entity kind hoặc workflow liên quan.
- Downstream dependency.
- Config keys và secrets.
- Permission scope.
- Criticality.
- Test coverage.
- Last successful upgrade.
- Planned target version.

### 3.2. Phân loại criticality

Có thể dùng bốn mức:

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Critical | Portal hoặc workflow trọng yếu không thể vận hành nếu plugin lỗi | Identity/auth, catalog core path, provisioning action |
| High | Nhiều team phụ thuộc, có ảnh hưởng lớn tới developer workflow | Kubernetes, CI/CD, Scaffolder publish |
| Medium | Có workaround nhưng làm giảm hiệu quả | Dashboard, repository metadata card |
| Low | Ít người dùng, không ảnh hưởng luồng chính | Plugin thử nghiệm hoặc tiện ích phụ |

Criticality nên dựa trên impact, số consumer, mức phụ thuộc và khả năng workaround, không chỉ dựa trên tên plugin.

### 3.3. Dependency map

Vẽ quan hệ giữa plugin và hệ thống:

~~~mermaid
flowchart TD
    Portal["Backstage Portal"] --> Catalog["Software Catalog"]
    Portal --> Scaffolder["Software Templates"]
    Portal --> Docs["TechDocs"]
    Portal --> Identity["Identity Provider"]
    Catalog --> Git["Git Provider"]
    Scaffolder --> Git
    Scaffolder --> CI["CI/CD"]
    Docs --> Storage["Object Storage"]
    K8sPlugin["Kubernetes Plugin"] --> K8sAPI["Kubernetes API"]
    CIPlugin["CI Plugin"] --> CI
    Portal --> K8sPlugin
    Portal --> CIPlugin
~~~

Dependency map giúp xác định blast radius. Ví dụ thay đổi identity API có thể ảnh hưởng nhiều plugin dù chỉ một package được nâng cấp.

### 3.4. Xác định blast radius

Với mỗi plugin, hỏi:

- Plugin có chạy trong mọi request portal không?
- Plugin có xử lý entity ingestion không?
- Plugin có tạo repository hoặc provision resource không?
- Plugin có quyền đọc secret hoặc workload metadata không?
- Plugin có thay đổi dữ liệu hoặc gọi API có side effect không?
- Nếu plugin lỗi, portal còn khởi động không?
- Có thể disable plugin độc lập không?
- Có fallback hoặc manual workaround không?

Plugin thực hiện side effect cần kiểm tra kỹ hơn plugin chỉ hiển thị dữ liệu.

## 4. Đánh giá sức khỏe plugin cộng đồng

### 4.1. Maintainer và ownership

Kiểm tra:

- Maintainer chính có hoạt động không.
- Có nhiều maintainer đủ quyền review/release không.
- Issue/PR có phản hồi đều không.
- Có quy trình triage security issue không.
- Có roadmap hoặc release notes không.
- Có bus factor quá thấp không.
- Có hướng dẫn đóng góp và support channel không.

Không dùng một chỉ số duy nhất như last commit để đánh giá. Một dự án ổn định có thể ít commit vì ít thay đổi; nhưng thiếu phản hồi security hoặc không có release tương thích vẫn là rủi ro.

### 4.2. Release cadence và compatibility

Xem:

- Lần phát hành gần nhất.
- Tần suất release.
- Version support policy.
- Backstage release range được hỗ trợ.
- Changelog có nêu breaking changes không.
- Có migration guide không.
- Có patch release cho bug/security không.
- Có package build từ source tương ứng tag không.

Một plugin mới phát hành hôm qua chưa chắc tương thích với Backstage release mới nhất. Cần xác minh bằng peer dependency, code và test.

### 4.3. Issue và pull request

Phân tích backlog:

- Issue liên quan version mục tiêu.
- Bug runtime và regression.
- Security issue.
- Breaking API change.
- PR sửa compatibility đã được merge hay chưa.
- PR tồn đọng có phải bản vá bắt buộc không.
- Có workaround chính thức không.

Nếu plugin có nhiều issue mở nhưng maintainer triage tốt, đó có thể là dự án khỏe. Ngược lại, ít issue nhưng không ai phản hồi cũng là tín hiệu rủi ro.

### 4.4. License và quyền sử dụng

Xác minh:

- License của package chính.
- License của dependency kéo theo.
- Nghĩa vụ attribution/notice.
- Điều kiện phân phối binary/source.
- Quyền sửa đổi và fork.
- Tương thích với policy pháp lý của tổ chức.

Không suy ra license chỉ từ README hoặc tên package. Đọc LICENSE file và kiểm tra dependency license theo quy trình của tổ chức. Trường hợp license không rõ hoặc có điều khoản không phù hợp cần chuyển Legal/OSS governance review.

### 4.5. Bus factor và kế hoạch dự phòng

Nếu chỉ một maintainer biết cách phát hành, dự án có bus factor thấp. Có thể giảm rủi ro bằng:

- Internal fork có owner.
- Pin version và mirror artifact.
- Tài liệu build/release.
- Contract tests.
- Patch queue được theo dõi.
- Phương án thay thế.
- Hợp đồng hỗ trợ nếu cần.

Fork tạo thêm trách nhiệm bảo trì; không xem fork là cách loại bỏ rủi ro miễn phí.

## 5. Đánh giá plugin nội bộ

### 5.1. Ownership rõ ràng

Mỗi plugin nội bộ cần:

- Product owner.
- Technical maintainer.
- Backup maintainer.
- Repository owner.
- Release approver.
- On-call/escalation path.
- Dependency owner.
- Security contact.

Nếu không có người chịu trách nhiệm, plugin không nên được coi là production-ready chỉ vì code đang chạy.

### 5.2. Source và build reproducibility

Kiểm tra:

- Source repository được quản lý.
- Branch protection và code review.
- CI pipeline.
- Lockfile.
- Build artifact provenance.
- Package versioning.
- SBOM.
- Test results.
- Release notes.
- Artifact registry và retention.

Có thể build lại cùng source revision và dependency lock để xác minh kết quả tái lập. Nếu build không reproducible, cần biết nguồn khác biệt trước khi upgrade.

### 5.3. Internal API contract

Plugin nội bộ thường gọi service riêng. Rà soát:

- Endpoint và API version.
- Request/response schema.
- Timeout/retry.
- Authentication/authorization.
- Rate limit.
- Idempotency.
- Error semantics.
- Data classification.
- Deprecation window.
- Consumer compatibility.

Nâng plugin có thể đồng thời thay API client hoặc contract. Nếu backend service cũng đang upgrade, tách thay đổi để biết bên nào gây regression.

### 5.4. Testability

Plugin cần tối thiểu:

- Unit tests cho business logic.
- Contract tests cho downstream API.
- Integration tests cho Backstage API.
- Permission tests.
- Config schema tests.
- Frontend component/route tests nếu có UI.
- Smoke test trong app thật.
- Negative tests cho unauthorized/invalid input.

Test snapshot UI đơn lẻ không chứng minh plugin backend và downstream integration hoạt động.

## 6. Tương thích với Backstage release mục tiêu

### 6.1. Xác định release target

Ghi lại:

- Backstage app baseline.
- Target release hoặc package set.
- Node.js version.
- Package manager/version.
- Frontend framework/toolchain theo app.
- Backend architecture.
- Catalog/Scaffolder/TechDocs package versions.
- Plugin versions.
- Lockfile.

Backstage packages có thể được phát hành độc lập theo release line. Không giả định tất cả package có cùng version number hoặc mọi package đều phải giống nhau.

### 6.2. Peer dependencies và package compatibility

Đọc package metadata để xem plugin yêu cầu phiên bản nào của:

- @backstage/core-plugin-api.
- @backstage/catalog-model.
- @backstage/plugin-catalog-react.
- @backstage/backend-plugin-api.
- @backstage/frontend-plugin-api hoặc extension APIs liên quan.
- Scaffolder/TechDocs API packages.
- Shared UI packages.

Danh sách cụ thể phụ thuộc plugin. Chỉ kiểm tra package thực sự được khai báo trong dependencies/peerDependencies của plugin.

### 6.3. Compatibility matrix

Tạo ma trận:

| Thành phần | Version hiện tại | Version mục tiêu | Compatibility evidence | Trạng thái |
|---|---|---|---|---|
| Backstage app |  |  | Release notes / build |  |
| Frontend plugin |  |  | Peer deps / API |  |
| Backend plugin |  |  | Backend API / startup |  |
| Shared library |  |  | Peer deps / typecheck |  |
| Custom action |  |  | Scaffolder contract |  |
| Catalog provider |  |  | Entity processing test |  |
| TechDocs integration |  |  | Build/publish test |  |
| Node/package manager |  |  | Engine support |  |

Trạng thái nên dùng: PASS, FAIL, UNKNOWN hoặc NOT_APPLICABLE. UNKNOWN không phải PASS; cần có owner và bước xác minh.

### 6.4. Kiểm tra duplicate package

Nhiều version của shared Backstage package có thể gây type identity mismatch, bundle tăng hoặc context/API không đồng nhất.

Dùng package manager để kiểm tra dependency tree. Với Yarn:

~~~bash
yarn why @backstage/core-plugin-api
yarn why @backstage/backend-plugin-api
yarn why @backstage/catalog-model
~~~

Có thể dùng lệnh kiểm tra version do Backstage CLI của release hiện tại cung cấp. Kiểm tra help của CLI trước khi dùng; command có thể khác theo phiên bản.

Không xóa lockfile hoặc chạy dedupe hàng loạt chỉ để làm mất warning. Phân tích package path, peer dependency và compatibility trước khi thay đổi.

## 7. Kiểm tra frontend plugin

### 7.1. Extension API

Frontend plugin có thể sử dụng route, entity page extension, sidebar item, API ref và component extension. Backstage có thể thay đổi cách khai báo extension giữa các release.

Rà soát:

- Import path còn tồn tại không.
- Plugin exports còn tương thích không.
- Extension point được hỗ trợ không.
- Route binding đúng không.
- Entity page tab có đúng kind không.
- API ref và context có đúng type không.
- UI component package có peer dependency phù hợp không.
- Permission integration còn hoạt động không.

### 7.2. Build và runtime

Kiểm tra:

- TypeScript typecheck.
- Lint.
- Unit tests.
- Frontend production build.
- Browser console.
- Route navigation.
- Loading/error/empty states.
- Accessibility cơ bản.
- API request và response handling.

Build thành công chỉ chứng minh compile/build pass; cần smoke test trên portal đã chạy.

### 7.3. API contract với backend

Nếu frontend plugin gọi backend plugin:

- Path có thay đổi không.
- Request/response schema có thay đổi không.
- Error code semantics có đổi không.
- Auth header/session propagation có đổi không.
- Pagination/filter behavior có đổi không.
- Timeout/retry có đổi không.

Frontend và backend nên được nâng theo cặp tương thích. Nếu release yêu cầu deploy đồng thời, ghi rõ thứ tự và thời gian mixed-version được hỗ trợ.

## 8. Kiểm tra backend plugin và kiến trúc backend

### 8.1. Backend architecture

Backstage có các cách tổ chức backend plugin theo kiến trúc cũ và backend system mới. Plugin có thể cung cấp package/entry point khác nhau tùy kiến trúc.

Rà soát:

- Backend app hiện đang dùng architecture nào.
- Plugin có hỗ trợ architecture đó không.
- Có migration guide không.
- Service API cần thiết có sẵn không.
- Plugin có đăng ký route/feature đúng cách không.
- Config schema có thay đổi không.
- Startup order hoặc dependency injection có đổi không.

Không trộn code đăng ký từ hai architecture trong cùng một app mà không có adapter hoặc migration plan rõ ràng.

### 8.2. Router và service API

Kiểm tra:

- Route mount path.
- Auth middleware.
- Permission checks.
- Database/service dependencies.
- Logger/metrics/tracing service.
- Discovery/config service.
- Lifecycle hooks.
- Shutdown behavior.

Nếu plugin dùng API đã deprecated, lên kế hoạch migrate trước khi API bị loại bỏ. Không bỏ qua warning chỉ vì build vẫn thành công.

### 8.3. Runtime verification

Sau upgrade, kiểm tra:

- Backend startup hoàn tất.
- Plugin startup record có mặt.
- Route trả đúng status.
- Health check không bị suy giảm.
- External endpoint có thể truy cập.
- Token/service identity hợp lệ.
- Log không chứa secret.
- Permission test đạt.

Một backend process chạy không chứng minh plugin được khởi tạo đúng.

## 9. Rà soát cấu hình trước upgrade

### 9.1. Config schema

Đọc config schema của plugin version mới. So sánh:

- Key được thêm/bỏ/đổi tên.
- Required field.
- Default value.
- Type thay đổi.
- Secret reference.
- URL/path format.
- Environment overlay.
- Deprecated field.
- Behavior khi field thiếu.

Config cũ có thể parse được nhưng default mới làm thay đổi hành vi. Kiểm tra cả semantic change, không chỉ YAML syntax.

### 9.2. Config migration

Tạo bảng mapping:

| Config cũ | Config mới | Thay đổi | Migration action | Owner |
|---|---|---|---|---|
|  |  |  |  |  |

Nếu key bị loại bỏ, xác định replacement và thời điểm phải xóa. Nếu config mới cần secret, cập nhật secret store và runtime injection trước khi deploy.

### 9.3. Không đưa secret vào diff

Khi review config:

- Chỉ review secret reference/name.
- Không copy giá trị secret vào PR.
- Không in config đầy đủ ra CI log.
- Không attach HAR hoặc debug dump chứa token.
- Kiểm tra secret scanner.
- Xác minh rotation nếu token scope thay đổi.

## 10. Rà soát permission và identity

### 10.1. Permission model

Plugin có thể dùng Backstage permission framework hoặc tự gọi downstream authorization. Kiểm tra:

- Permission name/ref có thay đổi không.
- Resource type có đổi không.
- Policy evaluator có được gọi không.
- Frontend hide/show có tương ứng backend enforcement không.
- Default behavior khi policy chưa cấu hình.
- Deny-by-default và error handling.
- Audit events.

Ẩn button ở frontend không thay thế kiểm tra quyền trong backend.

### 10.2. Identity mapping

Nếu upgrade ảnh hưởng identity API:

- User entity mapping.
- Group membership.
- Ownership relation.
- Token claims.
- Service identity.
- Session behavior.
- Permission cache.
- Logout/session invalidation.

Một thay đổi group mapping có thể làm người dùng mất quyền hoặc nhìn thấy dữ liệu không thuộc phạm vi.

### 10.3. Negative tests

Bên cạnh test user hợp lệ, kiểm tra:

- User không thuộc team.
- User đã bị remove khỏi group.
- Token hết hạn.
- Token sai audience.
- User không có quyền action.
- Resource ở namespace khác.
- Anonymous/unauthenticated request.

Kết quả mong đợi phải là deny an toàn, không lộ dữ liệu hoặc thông tin nội bộ.

## 11. Data contract, Catalog và migration

### 11.1. Catalog entity schema

Kiểm tra plugin có đọc/ghi:

- Kind.
- Namespace.
- Entity reference.
- Annotation.
- Label.
- Relation.
- Processor metadata.
- Location reference.

Một plugin update có thể yêu cầu annotation mới hoặc thay đổi cách resolve entity. Cần kiểm tra cả entity cũ và entity mới.

### 11.2. Catalog processor/provider

Nếu nâng catalog provider hoặc processor:

- Ingestion behavior.
- Refresh interval.
- Error handling.
- Entity deletion/orphan behavior.
- Duplicate entity resolution.
- Ownership mapping.
- Rate limit.
- Permission/source trust.
- Processor order/dependency.

Chạy thử trên catalog fixture hoặc môi trường staging. Không dùng production catalog làm nơi thử migration schema chưa được kiểm chứng.

### 11.3. Database migration

Backend plugin có thể dùng database riêng hoặc schema chung. Kiểm tra:

- Migration files.
- Migration order.
- Backward compatibility.
- Data backfill.
- Locking/downtime.
- Rollback support.
- Backup/PITR.
- Mixed-version access.

Migration destructive cần quy trình riêng. Có thể dùng expand-contract: thêm schema tương thích, deploy code mới, backfill, chuyển read/write, rồi contract trong release sau.

### 11.4. Event và API contract

Nếu plugin phát event hoặc gọi API nội bộ:

- Version event schema.
- Consumer compatibility.
- Required/optional fields.
- Error semantics.
- Idempotency.
- Retry behavior.
- Webhook signature.
- Rate limits.
- Deprecation window.

Không giả định nâng plugin và downstream service cùng lúc là an toàn nếu consumer/producer có thể chạy version khác nhau.

## 12. Security và supply chain review

### 12.1. Package provenance

Xác minh:

- Package lấy từ registry được phê duyệt.
- Repository/source mapping hợp lý.
- Version và integrity hash.
- Maintainer/publisher identity.
- Build provenance nếu có.
- Signature/attestation theo policy.
- SBOM.
- Dependency lock.

Cẩn trọng với package typosquatting hoặc package name gần giống plugin chính thức. Không cài package chỉ dựa vào kết quả tìm kiếm hoặc tên hiển thị.

### 12.2. Vulnerability review

Kiểm tra:

- Direct dependency CVE.
- Transitive dependency CVE.
- Severity và exploitability.
- Runtime reachability.
- Fix version.
- Workaround.
- Exposure của backend endpoint.
- Security advisory của plugin/project.

Không đánh giá CVE chỉ bằng CVSS. Xem plugin có dùng code path dễ tổn thương và service có exposed hay không. Tuy nhiên, critical vulnerability không được bỏ qua chỉ vì chưa thấy exploit.

### 12.3. Permissions và secrets

Plugin cần quyền tối thiểu:

- Git read thay vì write nếu chỉ hiển thị source.
- Kubernetes read-only theo namespace nếu chỉ quan sát.
- CI status read nếu chỉ xem pipeline.
- Scaffolder publish credential chỉ cấp cho action cần tạo repository.
- Secret không nằm trong frontend bundle.
- Token có expiry/rotation và audit.

Nếu plugin yêu cầu quyền rộng hơn mục đích, cần đánh giá lại hoặc thay integration.

### 12.4. SSRF và outbound requests

Plugin nhận URL từ user input hoặc entity metadata có thể tạo SSRF risk. Rà soát:

- URL allowlist.
- Scheme/host validation.
- Private IP/metadata endpoint block.
- Redirect policy.
- DNS rebinding considerations.
- Timeout/response size.
- Egress firewall.
- Credential forwarding rules.

Không cho plugin backend fetch URL tùy ý hoặc chuyển tiếp credential tới host không tin cậy.

### 12.5. License và security gate

Không promotion plugin nếu:

- License chưa xác định hoặc chưa được chấp thuận.
- Package provenance đáng ngờ.
- Critical security finding chưa có phương án.
- Secret scope vượt mục đích.
- Không có owner chịu trách nhiệm.
- Plugin có thể truy cập dữ liệu nhạy cảm mà permission model chưa rõ.

## 13. Đánh giá breaking changes và deprecation

### 13.1. Đọc changelog và migration guide

Tập trung vào:

- Removed/renamed exports.
- API deprecation.
- Backend architecture migration.
- Config key changes.
- Database migration.
- Permission changes.
- Entity schema changes.
- Node/runtime requirements.
- Plugin extension changes.
- Security default changes.

Ghi mỗi thay đổi có thể ảnh hưởng app, không chỉ đọc phần highlights.

### 13.2. Deprecation timeline

Lập bảng:

| API/config/package | Deprecated từ | Dự kiến bị loại bỏ | Plugin bị ảnh hưởng | Migration owner |
|---|---|---|---|---|
|  |  |  |  |  |

Ưu tiên migrate API deprecated trước khi nâng tới release loại bỏ nó. Không chờ tới lúc build fail mới bắt đầu tìm replacement.

### 13.3. Semver không thay thế compatibility testing

Semver giúp diễn giải thay đổi dự kiến, nhưng không đảm bảo mọi plugin ecosystem tuân thủ cùng mức. Package nội bộ có thể phát hành version thiếu chính xác; plugin có peer dependency rộng nhưng chưa test target release.

Dùng semver như tín hiệu ban đầu, sau đó xác minh bằng source, release notes và test.

## 14. Thiết kế test matrix trước nâng cấp

### 14.1. Test theo lớp

| Lớp | Test | Kết quả mong đợi |
|---|---|---|
| Install | Dependency resolution | Không conflict ngoài dự kiến |
| Build | Frontend/backend build | Build pass |
| Type | Typecheck | Không có API/type mismatch |
| Config | Schema validation | Config hợp lệ |
| Startup | Plugin initialization | Không có startup error |
| Catalog | Entity/annotation processing | Entity và relation đúng |
| Frontend | Route/card/tab | Render và navigation đúng |
| Backend | Plugin API | Status/schema đúng |
| Auth | Positive/negative tests | Allow/deny đúng |
| Integration | Downstream contract | Request/response đúng |
| Data | Migration/backfill | Integrity đạt |
| Performance | Latency/resource | Trong SLO |
| Security | Scan/permission | Không có blocker |
| Recovery | Rollback | Khôi phục theo RTO |

### 14.2. Test fixture

Tạo fixture đại diện:

- Entity có annotation đầy đủ.
- Entity thiếu annotation.
- Entity owner unresolved.
- User có quyền.
- User không có quyền.
- Downstream endpoint success.
- Downstream timeout/401/403/429/5xx.
- Config hợp lệ và config thiếu required field.
- Dataset trước/sau migration.

Fixture giúp test cùng điều kiện giữa version hiện tại và version mới.

### 14.3. Contract tests

Contract test xác minh plugin và downstream system hiểu cùng schema/semantics. Có thể kiểm tra:

- API response shape.
- Error code.
- Pagination.
- Webhook payload.
- Entity reference.
- Template input/output.
- Permission decision.
- Migration compatibility.

Contract test không thay thế end-to-end test nhưng phát hiện sớm thay đổi API.

## 15. Quy trình nâng cấp có kiểm soát

### 15.1. Chuẩn bị

1. Chốt Backstage target release.
2. Pin Node/package manager.
3. Tạo branch upgrade riêng.
4. Lưu baseline package manifest/lockfile.
5. Inventory plugin và owner.
6. Đọc release notes/migration guide.
7. Hoàn thiện compatibility matrix.
8. Đánh giá security/license.
9. Chuẩn bị test fixture.
10. Xác định rollback path.

### 15.2. Nâng cấp trong branch

- Nâng Backstage package set theo hướng dẫn của release.
- Nâng plugin tương thích theo dependency graph.
- Cập nhật backend registration nếu cần.
- Cập nhật config schema và environment overlays.
- Cập nhật custom extension/action.
- Giữ diff nhỏ và có thể review.
- Không nâng thêm dependency không liên quan.

### 15.3. Validate local/CI

Chạy các scripts thực tế của repository. Các lệnh thường gặp có thể gồm:

~~~bash
yarn install --immutable
yarn lint
yarn test --watchAll=false
yarn tsc
yarn build:all
~~~

Tên script tùy template và package manager. Kiểm tra package scripts trước khi chạy; không giả định mọi Backstage app có đúng các script trên.

### 15.4. Staging rehearsal

Triển khai vào staging có cấu hình gần production:

- Identity provider test.
- Catalog fixture/representative data.
- Git integration sandbox.
- Kubernetes sandbox.
- TechDocs storage test.
- Template publish repository thử nghiệm.
- Permission policy tương đương.
- Monitoring và alert.

Xác minh workflow end-to-end, không chỉ trang chủ.

### 15.5. Canary hoặc phased rollout

Nếu kiến trúc cho phép, có thể đưa portal mới cho nhóm platform trước hoặc dùng môi trường/canary riêng. Đo:

- Startup errors.
- Plugin API errors.
- Auth/permission.
- Catalog processing.
- Scaffolder success.
- TechDocs build/publish.
- Downstream integration.
- Latency/resource.

Không mở toàn bộ developer nếu nhóm thử nghiệm chưa xác minh các workflow trọng yếu.

## 16. Quyết định giữ, nâng cấp, thay thế hay loại bỏ

### 16.1. Decision matrix

| Điều kiện | Quyết định gợi ý |
|---|---|
| Maintained, compatible, secure, tests pass | Upgrade |
| Có breaking change nhưng migration rõ và owner sẵn sàng | Upgrade with migration |
| Plugin cũ nhưng cần thiết, license phù hợp, có thể fork | Maintain internal fork |
| Không còn maintainer, có replacement tốt | Replace |
| Trùng capability với plugin được hỗ trợ tốt hơn | Consolidate |
| Ít dùng, không critical, không có owner | Deprecate/remove |
| Security/license blocker không thể giảm thiểu | Reject/remove |
| Compatibility chưa rõ | Hold pending evidence |

### 16.2. Weighted score hỗ trợ quyết định

Có thể chấm điểm 1–5 cho:

- Compatibility.
- Maintenance health.
- Security.
- License.
- Test coverage.
- Operational ownership.
- Business value.
- Migration effort.

Ví dụ trọng số:

| Tiêu chí | Trọng số |
|---|---:|
| Compatibility | 20% |
| Security/supply chain | 20% |
| Maintenance health | 15% |
| Ownership/support | 15% |
| Test coverage | 10% |
| Business value | 10% |
| Migration effort | 10% |

Điểm tổng:

~~~text
weighted_score = sum(criteria_score × criteria_weight)
~~~

Score chỉ hỗ trợ so sánh. Một hard gate như license không được chấp thuận, critical vulnerability hoặc không có quyền tối thiểu có thể chặn promotion dù tổng điểm cao.

### 16.3. UNKNOWN không phải PASS

Nếu không biết plugin có tương thích hay không:

- Ghi UNKNOWN.
- Gán owner xác minh.
- Tạo test hoặc spike.
- Đặt deadline.
- Không đưa vào production upgrade cho tới khi hard requirement được xác nhận.

Không biến thiếu bằng chứng thành đánh giá tích cực.

## 17. Rollback và recovery plan

### 17.1. Rollback không chỉ là revert package.json

Cần giữ:

- Previous source commit.
- Previous lockfile.
- Previous build artifact.
- Previous config.
- Plugin registration.
- Secret reference và credential compatibility.
- Database schema compatibility.
- Entity/data migration plan.
- Runtime image.
- Deployment manifest.

Nếu plugin migration đã thay đổi database hoặc external resource, code rollback có thể không đủ.

### 17.2. Compatibility window

Nếu old và new Backstage instances chạy song song:

- Xác định schema/contract dùng chung.
- Không để cả hai cùng chạy destructive migration.
- Đồng bộ feature/config state.
- Đảm bảo downstream API hỗ trợ cả hai.
- Xác định cách xử lý task/session đang chạy.
- Có route/cutover plan.

### 17.3. Rollback gate

Rollback khi:

- Portal không khởi động hoặc plugin critical không hoạt động.
- Authentication/authorization sai.
- Data exposure hoặc permission regression.
- Catalog processing sai diện rộng.
- Template tạo artifact sai hoặc có side effect.
- TechDocs không thể publish/serve trong SLA.
- Error/latency vượt guardrail.
- Không có workaround an toàn.

### 17.4. Recovery verification

Sau rollback:

1. Xác minh portal version và package lock.
2. Kiểm tra plugin startup.
3. Kiểm tra auth và permission.
4. Kiểm tra Catalog và entity relations.
5. Kiểm tra template workflow.
6. Kiểm tra TechDocs.
7. Kiểm tra downstream integration.
8. Kiểm tra data integrity.
9. Kiểm tra alert và error rate.
10. Ghi incident/release decision.

## 18. Upgrade decision record

Mỗi plugin cần một decision record có thể review:

~~~markdown
# Plugin Upgrade Decision

## Identity
- Plugin/package:
- Source: Community / Internal / Vendor
- Current version:
- Target version:
- Backstage target:
- Owner:
- Criticality:

## Usage and dependencies
- Capability:
- Consumers:
- Frontend/backend:
- Downstream systems:
- Config/secrets:
- Permissions:
- Data contracts:

## Maintenance and trust
- Maintainers:
- Last release:
- Release cadence:
- License:
- Provenance:
- SBOM:
- Security findings:
- Support status:

## Compatibility
- Peer dependencies:
- Backend architecture:
- Frontend extension API:
- Config schema:
- Migration:
- Contract tests:
- Compatibility status:

## Decision
- [ ] Upgrade
- [ ] Upgrade with migration
- [ ] Hold
- [ ] Fork and maintain
- [ ] Replace
- [ ] Remove

## Evidence and risk
- Test results:
- Known limitations:
- Mitigations:
- Rollback plan:
- Approval:
- Review date:
~~~

Không điền "PASS" nếu chỉ đọc README mà chưa kiểm tra dependency, config và test.

## 19. Bài thực hành: rà soát plugin trước nâng cấp Backstage

### Mục tiêu

Người học chọn một plugin cộng đồng và một plugin nội bộ trong Backstage lab, đánh giá tình trạng bảo trì, compatibility, security, license, ownership và test readiness trước khi nâng cấp Backstage.

### Chuẩn bị

- Backstage app sandbox.
- Một plugin cộng đồng đang được cài.
- Một plugin nội bộ hoặc plugin mô phỏng trong repository.
- package.json và lockfile.
- Plugin repository/changelog/license.
- Backstage target release đã chọn.
- CI và staging lab.
- Test fixture cho Catalog/Identity/Template/TechDocs.
- Không dùng production secret.

### Kịch bản A — Community plugin review

1. Xác định package và repository chính thức.
2. Ghi current version và target version.
3. Đọc release notes/changelog.
4. Kiểm tra maintainer, issue và PR backlog.
5. Xác minh license.
6. Đọc peerDependencies.
7. Kiểm tra CVE và dependency tree.
8. Đọc migration guide.
9. Chấm compatibility/maintenance/security/ownership.
10. Đề xuất upgrade, hold, fork, replace hoặc remove.

### Kịch bản B — Internal plugin review

1. Xác định owner và backup maintainer.
2. Kiểm tra source repository và CI.
3. Kiểm tra package/API dependencies.
4. Kiểm tra backend architecture.
5. Rà soát config schema và secret references.
6. Rà soát downstream API contract.
7. Kiểm tra permission và service identity.
8. Xác minh unit/contract/integration tests.
9. Đánh giá release/build provenance.
10. Ghi migration và support plan.

### Kịch bản C — Compatibility rehearsal

1. Tạo branch upgrade.
2. Pin target Backstage release.
3. Cập nhật plugin version theo compatibility evidence.
4. Cập nhật backend/frontend registration nếu cần.
5. Cập nhật config.
6. Chạy install/typecheck/lint/test/build.
7. Deploy staging.
8. Chạy Catalog, Template, TechDocs và plugin smoke tests.
9. Thử negative permission tests.
10. Đánh giá error/latency và log.

### Kịch bản D — Quyết định và rollback

1. Hoàn thành compatibility matrix.
2. Xác định hard gates.
3. Ghi risk và mitigation.
4. Viết decision record.
5. Diễn tập rollback source/config/artifact.
6. Xác minh database/data compatibility.
7. Chốt owner và approval.
8. Trình bày quyết định với nhóm Platform.

### Bảng kết quả

| Tiêu chí | Community plugin | Internal plugin |
|---|---|---|
| Owner/maintainer |  |  |
| Current/target version |  |  |
| Backstage compatibility |  |  |
| Frontend/backend architecture |  |  |
| Config migration |  |  |
| Permission/security |  |  |
| License/provenance |  |  |
| Test coverage |  |  |
| Downstream contract |  |  |
| Rollback readiness |  |  |
| Decision |  |  |

### Câu hỏi phân tích

- Vì sao số lượt tải không đủ để đánh giá plugin cộng đồng?
- Plugin nội bộ cần owner và backup maintainer vì sao?
- Peer dependency khác package version đang cài như thế nào?
- Vì sao lockfile quan trọng khi xác minh dependency?
- Backend architecture cũ/mới ảnh hưởng plugin ra sao?
- Vì sao config parse pass chưa đủ chứng minh plugin tương thích?
- Những permission nào cần kiểm tra trước upgrade?
- Khi nào nên fork plugin cộng đồng?
- Khi nào nên thay thế hoặc loại bỏ plugin?
- Vì sao weighted score không thể vượt qua hard security/license gate?
- Database migration có thể khiến rollback code thất bại như thế nào?
- Bằng chứng nào đủ để đánh dấu compatibility PASS?

### Tiêu chí hoàn thành

- Inventory có owner, version và criticality.
- Có dependency map.
- Community plugin được đánh giá maintainer, release, license và security.
- Internal plugin có ownership, CI, contract và support plan.
- Compatibility matrix có evidence.
- Config, permission và data migration được rà soát.
- Test matrix có positive và negative cases.
- Staging rehearsal hoàn tất.
- Decision record có quyết định và risk owner.
- Rollback được diễn tập hoặc có evidence khả thi.

## 20. Troubleshooting khi rà soát plugin

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Install conflict | Peer dependency không tương thích | Dependency tree và package metadata |
| Typecheck lỗi | API/export/type thay đổi | Release notes, import path, package versions |
| Backend không start | Plugin registration hoặc service API mismatch | Startup log và backend architecture |
| Frontend route trống | Extension API/registration thay đổi | App route tree và frontend package |
| Config schema fail | Key/type/required field thay đổi | Plugin config schema và migration guide |
| Plugin trả 401/403 | Credential/permission thay đổi | Service identity, token scope, policy |
| Catalog data sai | Processor/provider hoặc entity contract đổi | Fixture, processing status và relations |
| Template task fail | Custom action/input-output contract | Scaffolder task logs và action schema |
| TechDocs không publish | Generator/publisher/runtime incompatibility | Build/publish logs và storage permissions |
| Build pass nhưng runtime fail | Integration/permission/downstream chưa test | Staging smoke và backend logs |
| Security scan fail | Direct/transitive dependency CVE | SBOM, reachability và fixed version |
| Rollback fail | Migration/config/artifact không tương thích | Previous artifact, schema và secret state |

## 21. Checklist trước khi phê duyệt plugin upgrade

### Inventory và ownership

- [ ] Plugin/package đã được xác định chính xác.
- [ ] Source và repository tin cậy.
- [ ] Current/target version được ghi.
- [ ] Owner và backup maintainer tồn tại.
- [ ] Criticality và consumers được xác định.
- [ ] Downstream dependency được lập bản đồ.

### Maintenance và trust

- [ ] Maintainer/release cadence được xem xét.
- [ ] Issue/PR backlog được đánh giá.
- [ ] License được xác minh.
- [ ] Package provenance/integrity được kiểm tra.
- [ ] SBOM/dependency scan có.
- [ ] Security finding có disposition.
- [ ] Có kế hoạch khi upstream ngừng duy trì.

### Compatibility

- [ ] Backstage target release được pin.
- [ ] Peer dependencies phù hợp.
- [ ] Frontend extension API tương thích.
- [ ] Backend architecture tương thích.
- [ ] Config schema và migration được review.
- [ ] Permission/identity behavior được test.
- [ ] Catalog/Scaffolder/TechDocs contracts được test.
- [ ] Database/event/data migration có plan.
- [ ] Không có duplicate dependency ngoài ý muốn.

### Validation và recovery

- [ ] Install/typecheck/lint/test/build pass.
- [ ] Positive/negative tests pass.
- [ ] Staging rehearsal pass.
- [ ] Performance và error guardrails đạt.
- [ ] Decision record được review.
- [ ] Rollback artifact/config/source sẵn sàng.
- [ ] Data compatibility được xác minh.
- [ ] Owner và approver xác nhận.

## 22. Tự đánh giá

Người học hoàn thành bài khi có thể đưa ra quyết định có bằng chứng về một plugin cộng đồng và một plugin nội bộ trước khi nâng cấp Backstage. Quyết định phải giải thích rõ compatibility, maintenance, security, license, ownership, migration, test coverage và rollback readiness.

**Sai lầm cần tránh:** chọn plugin chỉ vì phổ biến; coi plugin nội bộ mặc nhiên đáng tin; nâng version mà không đọc peer dependency; bỏ qua lockfile; trộn backend architecture; chỉ kiểm tra compile; không kiểm tra config/permission/data migration; dùng force install để che conflict; bỏ qua license/CVE; và rollback code mà không kiểm tra schema hoặc side effect.

Kết quả cuối cùng là một quy trình rà soát plugin có thể tái sử dụng: biết plugin nào quan trọng, ai chịu trách nhiệm, version mục tiêu có tương thích không, rủi ro nào cần giảm thiểu và bằng chứng nào cho phép nâng cấp an toàn.

