# Nâng cấp trong môi trường thử rồi triển khai theo phạm vi tăng dần

Backstage là một portal gồm nhiều thành phần cùng thay đổi theo thời gian: frontend, backend, plugin, package nội bộ, cấu hình, database, catalog integration, authentication provider, Scaffolder actions và TechDocs. Một lần nâng cấp có thể sửa lỗi bảo mật hoặc bổ sung tính năng, nhưng cũng có thể thay đổi API giữa plugin, schema cấu hình, hành vi migration hoặc yêu cầu runtime. Nếu đưa toàn bộ thay đổi lên production trước khi kiểm tra, lỗi có thể làm portal không khởi động, catalog ngừng đồng bộ, developer không tạo được repository hoặc luồng đăng nhập bị gián đoạn.

Quy trình an toàn là nâng cấp qua các môi trường theo phạm vi tăng dần: development để phát hiện lỗi build và API; staging để kiểm thử tích hợp với cấu hình gần production; canary hoặc nhóm người dùng giới hạn để quan sát tác động thực tế; sau đó mới mở rộng production. Mỗi giai đoạn có tiêu chí vào, tiêu chí ra, bằng chứng và người chịu trách nhiệm. Việc chuyển giai đoạn dựa trên kết quả kiểm chứng, không chỉ dựa trên việc pipeline build thành công.

```mermaid
flowchart LR
    A[Inventory + upgrade notes] --> B[Development: build / unit / contract]
    B --> C{Dev gates pass?}
    C -->|No| X[Fix / hold]
    C -->|Yes| D[Staging: migration + regression + restore rehearsal]
    D --> E{Staging gates pass?}
    E -->|No| X
    E -->|Yes| F[Canary: pilot cohort / limited route]
    F --> G{SLO + workflows + data gates pass?}
    G -->|No| H[Pause / rollback / roll-forward]
    G -->|Yes| I[Expand production in stages]
    I --> J[Observe + close rollback window]
```

Bài học này trình bày cách lập kế hoạch và thực hiện nâng cấp Backstage có kiểm soát, bao gồm version inventory, dependency compatibility, config/schema, database migration, plugin, frontend/backend deployment, CI/CD, progressive rollout, rollback và runbook. Các ví dụ dùng một portal chạy trong Kubernetes hoặc container; điều chỉnh lệnh, package manager và topology theo repository thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập inventory version của Backstage core, frontend, backend, plugin, Node.js, package manager và database.
2. Đọc upgrade notes và xác định upgrade path, breaking changes, deprecations và migration bắt buộc.
3. Tạo nhánh nâng cấp có lockfile nhất quán và build artifact bất biến.
4. Kiểm thử plugin/API/config compatibility và các workflow quan trọng của developer portal.
5. Lập kế hoạch backup, database migration, session/auth và rollback compatibility.
6. Nâng cấp lần lượt ở development, staging, canary và production.
7. Đặt quality gate dựa trên health, error rate, latency, task success và catalog freshness.
8. Quyết định pause, rollback hoặc roll-forward khi gặp regression.
9. Thu thập evidence bundle và ghi nhận kết quả nâng cấp có thể kiểm tra lại.

## 1. Hiểu phạm vi một lần nâng cấp Backstage

### 1.1. Những thành phần có thể thay đổi

Một Backstage deployment thường có nhiều lớp:

| Lớp | Ví dụ | Rủi ro khi nâng cấp |
|---|---|---|
| Backstage framework | `@backstage/core-app-api`, `@backstage/backend-app-api` | API hoặc runtime behavior thay đổi |
| Frontend app | App package, routing, theme, identity context | UI build lỗi hoặc plugin frontend không tương thích |
| Backend | Backend app, service APIs, backend features | Startup, lifecycle, auth hoặc API behavior thay đổi |
| Plugins/modules | Catalog, Scaffolder, TechDocs, Kubernetes, GitHub integration | Plugin API, action, permission hoặc schema thay đổi |
| Internal packages | Plugin nội bộ, shared library, custom actions | Phụ thuộc vào API đã deprecated hoặc package khác version |
| Runtime/toolchain | Node.js, Yarn, TypeScript, compiler | Build/runtime không còn được hỗ trợ |
| Configuration | `app-config.yaml`, schema, env vars, secrets | Key bị xóa/đổi tên hoặc validation chặt hơn |
| Database | PostgreSQL, migration của plugin | Schema/data thay đổi, rollback binary không đủ |
| Integrations | GitHub, SCM, auth provider, Kubernetes, CI | Token scope, API hoặc callback behavior thay đổi |
| Documentation/search | TechDocs builder, storage, search index | Build hoặc truy xuất tài liệu bị lỗi |

Không xem Backstage như một binary đơn lẻ. Một frontend bundle mới có thể gọi backend API mà backend cũ chưa hỗ trợ; một plugin backend mới có thể yêu cầu migration hoặc config mới; một custom plugin có thể compile nhưng lỗi khi chạy vì contract runtime thay đổi.

### 1.2. Phân biệt patch, minor và major

Versioning và chính sách tương thích phụ thuộc package cụ thể. Thông thường:

- **Patch update:** tập trung sửa lỗi và bảo mật, nhưng vẫn đọc release notes để tìm thay đổi đáng chú ý.
- **Minor update:** có thể thêm API/tính năng và deprecation; kiểm tra peer dependency, plugin compatibility và config schema.
- **Major update:** có thể chứa breaking changes, migration hoặc yêu cầu runtime mới; cần upgrade path và kế hoạch kiểm thử rộng hơn.

Không suy ra mọi package Backstage có cùng compatibility chỉ từ số version. Kiểm tra peer dependencies và release notes của package thực tế. Không nhảy qua nhiều major release nếu tài liệu yêu cầu nâng cấp theo từng mốc trung gian.

### 1.3. Phân loại rủi ro nâng cấp

| Mức | Thay đổi | Kiểm thử tối thiểu |
|---|---|---|
| Thấp | Patch không đổi schema/config/API theo release notes | Build, unit, smoke, startup và health |
| Trung bình | Minor, plugin update hoặc thay đổi cấu hình có migration đơn giản | Integration, contract, catalog/Scaffolder/TechDocs workflow và staging |
| Cao | Major, backend architecture, auth, database hoặc Node/toolchain change | Upgrade rehearsal, data backup/restore test, full regression, canary và rollback/roll-forward plan |
| Rất cao | Migration destructive, nhiều plugin nội bộ, thay identity/session hoặc thay topology | Chia thành nhiều release, compatibility phase, recovery rehearsal và phê duyệt change |

Mức rủi ro cần dựa trên impact và khả năng phục hồi của portal, không chỉ dựa trên nhãn patch/minor/major.

## 2. Lập inventory trước khi nâng cấp

### 2.1. Ghi lại trạng thái hiện tại

Trước khi sửa dependency, lưu:

- Backstage release line và package version.
- Phiên bản Node.js, Yarn/npm và TypeScript.
- Frontend/backend package entrypoint và build command.
- Danh sách plugin chính thức, plugin community và plugin nội bộ.
- Plugin backend modules và custom Scaffolder actions.
- Cấu hình database, migration state và backup policy.
- Auth provider, session secret, callback URL và identity resolver.
- Catalog locations, processors, providers và refresh cadence.
- TechDocs builder, publisher, storage và search integration.
- Kubernetes/Ingress/Helm/container image/deployment topology.
- Secret source, environment variable và config overlays.

Các lệnh tham khảo trong repository:

```bash
node --version
yarn --version
yarn backstage-cli info
yarn backstage-cli versions:check
```

Lệnh có thể khác theo phiên bản CLI và package manager. Nếu command không tồn tại, xem script trong `package.json` và CLI được pin trong lockfile; không cài CLI global tùy ý để làm inventory.

### 2.2. Kiểm tra dependency tree

Với Yarn, có thể dùng:

```bash
yarn why @backstage/core-app-api
yarn why @backstage/backend-app-api
yarn why @backstage/plugin-catalog
yarn why @backstage/plugin-scaffolder
```

Kiểm tra:

- Nhiều version của cùng package có bị kéo vào tree không.
- Peer dependency có yêu cầu version khác không.
- Package nội bộ đang import API deprecated nào.
- Plugin frontend/backend có cùng release line và tương thích với core không.
- Custom plugin có build theo API contract hiện tại không.

Không ép một dependency version bằng `resolutions` chỉ để làm mất cảnh báo peer dependency nếu chưa xác minh tương thích runtime. Resolution sai có thể làm build qua nhưng lỗi khi plugin được load.

### 2.3. Tạo bảng inventory có owner

| Thành phần | Version hiện tại | Version đích | Owner | Rủi ro/việc cần làm |
|---|---|---|---|---|
| Backstage core | Ghi từ lockfile | Theo release target | Platform | Upgrade notes, peer deps |
| Frontend plugins | Ghi từ lockfile | Theo compatibility | Portal team | UI/route regression |
| Backend plugins | Ghi từ lockfile | Theo compatibility | Platform | API, migrations, startup |
| Custom plugins | Commit/tag hiện tại | Commit/tag đích | Plugin owner | Refactor API/deprecation |
| Node.js | Runtime hiện tại | Phiên bản được hỗ trợ | Runtime team | Docker base image, CI |
| Database | Engine/version | Version hỗ trợ | DBA/platform | Backup, migration, restore |
| TechDocs | Builder/publisher | Target version | Docs platform | Build/storage/index |

Mỗi dòng cần có owner chịu trách nhiệm xác nhận. Không để các dependency quan trọng ở trạng thái “tự động nâng cấp” mà không có người review.

## 3. Đọc upgrade notes và xác định upgrade path

### 3.1. Thu thập nguồn thay đổi

Trước khi bump package, đọc:

- Backstage release notes và upgrade documentation cho release target.
- Changelog của plugin có thay đổi version.
- Migration guide của backend architecture hoặc package API nếu có.
- Node.js/Yarn/TypeScript support matrix.
- Database migration notes và yêu cầu về thứ tự deploy.
- Breaking changes/deprecations của auth, catalog, scaffolder và TechDocs.
- Security advisories của dependency quan trọng.

Ghi lại mỗi thay đổi thành action item: package/file bị ảnh hưởng, owner, cách kiểm thử, có migration hay không và cách phục hồi.

### 3.2. Tạo upgrade matrix

| Thay đổi | Ảnh hưởng | Hành động | Evidence |
|---|---|---|---|
| Core API deprecated | Custom plugin/backend module | Chuyển sang API được hỗ trợ | Build + unit/integration |
| Config key đổi schema | `app-config*.yaml` | Cập nhật key và overlay | `config:check` |
| Plugin yêu cầu migration | Database | Backup, chạy/review migration theo hướng dẫn | Migration log + schema check |
| Node runtime tăng minimum | Docker/CI | Đồng bộ Node version và image | Build/test trong cùng runtime |
| Auth provider thay callback behavior | OAuth config/proxy | Cập nhật callback, CORS và session test | Login/logout/refresh test |
| TechDocs builder thay dependency | Builder/storage | Rebuild docs và xác minh publication | Build report + portal check |

### 3.3. Chia upgrade lớn thành các bước nhỏ

Nếu upgrade gồm nhiều thay đổi độc lập, tách chúng thành các pull request/release có thể kiểm tra:

1. Nâng runtime/toolchain trước nếu release target yêu cầu.
2. Sửa deprecation hoặc custom plugin API trong khi vẫn giữ runtime hiện tại nếu có thể.
3. Nâng core và plugin theo compatibility matrix.
4. Cập nhật config/schema và secret reference.
5. Xử lý migration database theo kế hoạch riêng.
6. Build/deploy frontend và backend tương thích.
7. Nâng TechDocs builder/search hoặc integration phụ trợ nếu cần.

Thứ tự thực tế phải tuân theo migration guide. Không tách bước nếu một bước trung gian tạo ra trạng thái không được hỗ trợ.

## 4. Tạo nhánh nâng cấp và cập nhật dependency có kiểm soát

### 4.1. Tạo branch và lưu baseline

```bash
git status --short
git switch -c chore/backstage-upgrade-target
git rev-parse HEAD
```

Đảm bảo working tree sạch hoặc đã commit/stash các thay đổi thuộc về bạn theo quy trình nhóm. Lưu commit baseline để so sánh và phục hồi. Không reset hoặc ghi đè thay đổi chưa được xác định owner.

### 4.2. Nâng package bằng công cụ của repository

Backstage CLI có lệnh hỗ trợ đồng bộ version package, ví dụ:

```bash
yarn backstage-cli versions:bump
```

Đọc help của CLI đang cài và release notes trước khi chạy. Một số repository dùng option để chọn release hoặc nâng các package theo nhóm; cú pháp và khả năng phụ thuộc phiên bản CLI. Không đoán flag và không dùng lệnh nâng cấp toàn bộ dependency ngoài Backstage mà không review.

Sau khi bump:

1. Review `package.json` ở root và workspace packages.
2. Kiểm tra peer dependencies và package bị deprecated.
3. Chạy install bằng đúng package manager/version đã pin.
4. Commit lockfile cùng manifest.
5. Xác minh CI tái lập được install từ lockfile.

Ví dụ với Yarn Berry:

```bash
yarn install --immutable
```

Với Yarn Classic, quy trình thường dùng `yarn install --frozen-lockfile`. Chọn đúng command theo `packageManager`/Yarn version trong repository; không dùng lẫn hai chế độ.

### 4.3. Không để lockfile lệch manifest

Nếu `package.json` thay đổi nhưng lockfile không được cập nhật, CI có thể resolve dependency khác máy developer. Nếu lockfile thay đổi bất thường, kiểm tra nguyên nhân thay vì commit toàn bộ diff không review.

Kiểm tra:

- Dependency mới có source/maintainer đáng tin cậy không.
- Có package version bị downgrade ngoài ý muốn không.
- Có duplicate major version của package lõi không.
- Lockfile có thay đổi registry hoặc integrity ngoài dự kiến không.
- Docker build dùng cùng package manager và lockfile với CI.

## 5. Nâng cấp plugin và custom code

### 5.1. Plugin chính thức và plugin community

Với mỗi plugin:

- Xác nhận version tương thích với core/backend/frontend target.
- Đọc migration/deprecation note riêng.
- Kiểm tra package frontend và backend có cần nâng đồng bộ không.
- Kiểm tra action/API mà các workflow đang dùng.
- Xác minh permission policy và auth requirement.
- Kiểm tra plugin có migration database hoặc thay đổi config không.

Plugin community có thể có lịch release khác Backstage core. Nếu chưa có bản tương thích, cân nhắc giữ phiên bản đã được chứng minh, fork/patch có owner hoặc trì hoãn nâng cấp; không ép cài một version không tương thích.

### 5.2. Custom plugin và backend module

Custom plugin thường là nơi gặp lỗi khi framework API thay đổi. Tìm import API cũ, service API cũ, extension point hoặc lifecycle hook đã deprecated. Chuyển đổi theo hướng dẫn migration của release target.

Kiểm thử riêng:

- Frontend plugin compile và render route.
- Backend plugin được đăng ký và khởi động.
- API route và permission policy hoạt động.
- Plugin không phụ thuộc internal API ngoài contract công khai.
- Unit/integration test dùng đúng mock/service implementation.
- Plugin không tạo side effect hoặc migration khi startup ngoài ý muốn.

### 5.3. Scaffolder templates và custom actions

Software Templates là workflow quan trọng của developer portal. Nâng cấp có thể làm thay đổi action input/output hoặc template schema.

Kiểm tra:

- Các action đang được gọi có tồn tại và đã đăng ký.
- Input bắt buộc/default/enum và output reference vẫn đúng.
- Custom action được build và load trên backend mới.
- Template có thể fetch skeleton, render, publish repository và register Component.
- Quyền user và secret handling không bị mở rộng ngoài ý muốn.
- Task đang chạy trước rollout được xử lý theo compatibility policy.

Không chạy hàng loạt template thật chỉ để test. Dùng organization/repository sandbox và dữ liệu không nhạy cảm.

### 5.4. Catalog processors và providers

Catalog là nguồn metadata cho owner, system, component và dependency. Kiểm thử:

- Entity ingestion từ GitHub/SCM và static locations.
- Processor/custom entity provider khởi tạo.
- Entity validation và relation generation.
- Refresh interval, error handling và stale entity behavior.
- Permission/filtering theo user identity.
- Catalog refresh không tạo duplicate entity hoặc xóa nhầm entity.

Theo dõi catalog freshness và số entity lỗi; số lượng entity không giảm bất thường sau upgrade.

## 6. Cập nhật cấu hình, secrets và runtime

### 6.1. Kiểm tra config schema sau upgrade

Schema có thể chặt hơn hoặc key bị đổi. Chạy config validation với đúng lớp file và env cần thiết:

```bash
yarn backstage-cli config:check --config app-config.yaml --config app-config.production.yaml
```

Đảm bảo command tương thích với CLI version và file config thực sự được process nạp. Kiểm tra tất cả environment overlays, không chỉ local. Không in resolved config chứa secret vào CI log.

### 6.2. Phân loại thay đổi cấu hình

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Required key mới | Plugin yêu cầu thêm cấu hình | Cấp giá trị an toàn ở mọi environment trước deploy |
| Deprecated key | Key cũ vẫn chạy nhưng sẽ bị xóa | Chuyển sang key mới, giữ compatibility theo release note |
| Type change | String thành list/object | Sửa YAML và validate schema |
| URL behavior | Base URL/callback thay đổi | Test browser, proxy, CORS và OAuth |
| Secret requirement | Token scope hoặc secret mới | Cấp secret qua secret manager, test và rotate có kiểm soát |
| Default change | Hành vi mặc định thay đổi | Đặt config tường minh nếu cần giữ behavior đã duyệt |

### 6.3. Node.js và package manager

Đồng bộ phiên bản Node.js/Yarn giữa local, CI và Docker image. Nếu release target yêu cầu Node mới:

- Cập nhật `.nvmrc`, `package.json` engines hoặc toolchain file theo convention repository.
- Cập nhật CI setup-node và cache key.
- Cập nhật Docker build/runtime image.
- Kiểm tra native dependency, OpenSSL/TLS và memory behavior.
- Build/test bằng cùng runtime với production.

Không nâng Node ở production trước khi image mới đã được build, scan và kiểm thử trong staging.

### 6.4. Secrets và identity

Kiểm tra token scope, auth provider config, callback URL, backend secret và identity resolver. Không đổi signing/session secret chỉ vì đang nâng package nếu không có kế hoạch chuyển session; thay secret có thể làm người dùng bị logout hoặc invalid session.

Nếu secret cần rotate, tách thành thay đổi có kiểm soát: cấp secret mới, xác minh process nhận được, theo dõi auth/integration, sau đó mới thu hồi secret cũ theo policy. Không in giá trị secret vào log.

## 7. Database migration và khả năng rollback

### 7.1. Vì sao database là rủi ro riêng?

Backend/plugin có thể cần thay đổi schema hoặc dữ liệu khi nâng cấp. Rollback container image không tự hoàn tác migration đã commit. Một bản mới có thể thêm bảng/cột, đổi index, chuyển dữ liệu hoặc xóa cấu trúc cũ; bản cũ có thể không đọc được schema mới.

Không giả định tất cả plugin dùng cùng cơ chế migration. Đọc hướng dẫn của plugin/database và xác minh migration nào chạy tự động khi startup, migration nào phải chạy thủ công, có lock hay không và có thể chạy lại an toàn không.

### 7.2. Lập migration inventory

| Migration | Thay đổi | Reversible? | Tác động | Kế hoạch |
|---|---|---|---|---|
| Add column/table | Mở rộng schema | Thường dễ giữ lại | Storage/index | Backup, deploy compatible code |
| Backfill | Cập nhật dữ liệu cũ | Cần checkpoint/repair | DB load, lock | Batch, idempotency, reconciliation |
| Change representation | Đổi format/meaning | Có thể khó đảo ngược | Application/data | Dual-read/write hoặc adapter |
| Drop/rename | Xóa cấu trúc cũ | Thường không rollback đơn giản | Code cũ có thể lỗi | Chỉ làm sau rollback window |
| Index rebuild | Tạo lại index | Tùy DB/operation | Lock/IO/performance | Theo tài liệu DB và maintenance plan |

### 7.3. Ưu tiên expand-migrate-contract

Một quy trình tương thích:

1. **Expand:** thêm cột/bảng/field mới mà code hiện tại vẫn chạy.
2. **Deploy compatible code:** phiên bản mới đọc được schema cũ và mới; bản cũ vẫn hoạt động.
3. **Migrate/backfill:** chuyển dữ liệu theo batch, có checkpoint và reconciliation.
4. **Switch reads/writes:** chuyển sang representation mới sau khi dữ liệu đã sẵn sàng.
5. **Observe:** giữ khả năng chạy code cũ trong rollback window nếu yêu cầu.
6. **Contract:** xóa field cũ sau khi rollback window kết thúc và không còn consumer cũ.

Không chạy contract migration cùng thời điểm với bước cutover nếu còn khả năng phải rollback binary về phiên bản cũ.

### 7.4. Backup và restore rehearsal

Trước migration production:

- Xác minh backup mới nhất và phạm vi database/schema.
- Kiểm tra encryption, retention và quyền truy cập backup.
- Thử restore vào môi trường cô lập.
- Đo thời gian restore và xác minh application có thể dùng dữ liệu đã restore.
- Ghi RPO/RTO thực tế và người chịu trách nhiệm.
- Xác định cách dừng/tiếp tục migration nếu job thất bại giữa chừng.

Backup chưa từng restore thử không phải bằng chứng đủ cho recovery. Restore database production có thể làm mất dữ liệu mới; chỉ thực hiện theo recovery plan và quyền phê duyệt rõ ràng.

### 7.5. Khi rollback binary không an toàn

Nếu migration destructive đã chạy hoặc dữ liệu mới không tương thích code cũ, chọn roll-forward, adapter hoặc repair migration. Không tự động quay lại image cũ chỉ vì health check fail. Trước hết containment traffic, xác định data state và chọn hướng phục hồi có thể bảo toàn dữ liệu.

## 8. Kiểm thử trong development

Development là nơi phát hiện nhanh lỗi compile, type, config và plugin API. Môi trường này không nhất thiết có dữ liệu giống production, nhưng phải dùng cùng version toolchain và dependency quan trọng.

### 8.1. Build và static checks

Các lệnh tham khảo tùy workspace scripts:

```bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:backend
```

Một số repository có package scripts riêng hoặc yêu cầu build frontend/backend theo cách khác. Dùng script được định nghĩa trong `package.json`; không giả định mọi lệnh trên có sẵn ở root.

### 8.2. Functional checks

- Backend start và shutdown bình thường.
- Frontend load và route hoạt động.
- Catalog entity list và detail mở được.
- Search hoạt động nếu portal bật search.
- Scaffolder hiển thị template và chạy task sandbox.
- TechDocs build và hiển thị tài liệu.
- Auth login/logout/refresh hoạt động.
- Permission policy vẫn chặn đúng thao tác.
- Plugin proxy và integration gọi đúng downstream.

### 8.3. Unit/integration/contract tests

Tăng kiểm thử ở khu vực có thay đổi:

- Unit test cho custom plugin/action.
- Integration test cho backend service API và database adapter.
- Contract test cho frontend/backend API.
- Template test cho input/output và generated repository.
- Catalog processor/provider test.
- Auth resolver/permission test.
- Migration test trên database version gần production.

Không chỉ chạy test cũ rồi kết luận an toàn nếu test suite không bao phủ plugin hoặc workflow bị ảnh hưởng.

## 9. Kiểm thử trong staging

### 9.1. Staging phải đại diện cho production

Staging nên gần production về:

- Backstage topology, replica count và ingress/proxy.
- Node runtime, container image và package manager.
- Database engine/version và migration state tương ứng.
- Auth provider mode, callback routing và session config.
- Plugin list, backend modules, catalog providers và integrations.
- Secret shape/scope (dùng credential staging, không copy secret production).
- TechDocs builder/storage/search và scheduled jobs.

Data có thể được anonymize hoặc tạo synthetic. Không copy dữ liệu nhạy cảm sang staging nếu không được phép.

### 9.2. Rehearsal nâng cấp

Chạy cùng artifact và migration sequence dự kiến cho production:

1. Ghi baseline health, latency, catalog freshness và task success.
2. Tạo backup/restore point theo kế hoạch.
3. Deploy version mới trong staging.
4. Chạy migration đúng thứ tự.
5. Xác minh frontend/backend/plugin startup.
6. Chạy regression suite cho workflow quan trọng.
7. Kiểm tra log, metric và alert.
8. Diễn tập rollback hoặc roll-forward trên database copy.
9. Ghi thời gian thực tế, issue và action item.

Không đánh dấu rehearsal pass nếu migration bị skip, integration sandbox không tương đương hoặc workflow critical chưa được chạy.

### 9.3. Regression matrix cho Backstage

| Workflow | Kiểm thử | Bằng chứng |
|---|---|---|
| Sign-in | Login/logout, refresh, identity resolution | Auth result, callback trace |
| Catalog | Ingest, refresh, entity detail, relation | Entity count/freshness/error |
| Scaffolder | Chạy template test, publish sandbox repo, register Component | Task log, repo và entity ref |
| TechDocs | Build, publish, đọc trang và navigation | Build result, storage URL, portal page |
| Search | Index/refresh/query | Index status và query smoke |
| Permission | Allow/deny theo role/group | Authorization test matrix |
| Integrations | GitHub/SCM/Kubernetes/CI API | Status, latency, error rate |
| Custom plugins | Route, API, extension point và data | Unit/integration/trace |
| Database | Migration, query, pool, backup restore | Migration log và DB metrics |
| Operations | Startup, readiness, restart, scale, shutdown | Pod events và SLO dashboard |

### 9.4. So sánh baseline và candidate

Thu thập cùng loại metric trước và sau nâng cấp:

- Backend startup time và restart count.
- API 4xx/5xx/timeout và p95/p99 latency.
- Catalog ingestion errors và freshness.
- Scaffolder task success/failure/duration.
- TechDocs build success và publish latency.
- Auth callback/login failure.
- Database connections, query latency, lock và migration duration.
- CPU/memory/GC và resource saturation.

Phân tách metric theo route/plugin/version khi có thể. Một portal vẫn trả HTTP 200 ở homepage nhưng Scaffolder task fail thì không được coi là nâng cấp thành công.

## 10. Triển khai canary và production theo phạm vi tăng dần

### 10.1. Chọn cách canary phù hợp với kiến trúc Backstage

Có thể giới hạn rollout bằng:

- Nhóm developer/owner được chọn.
- Một hostname hoặc route nội bộ.
- Một replica/backend pool mới nhận một phần traffic.
- Một môi trường/tenant nội bộ trước khi mở rộng.
- Một workflow thử nghiệm trước khi mở toàn portal.

Tuy nhiên, chạy hai version backend cùng dùng một database cần đặc biệt thận trọng. Nếu migration hoặc schema không tương thích giữa hai version, không chia traffic ngẫu nhiên giữa chúng. Dùng database/schema riêng cho canary, hoặc chỉ canary frontend/read-only route khi contract cho phép, hoặc nâng backend theo chiến lược đã được migration guide hỗ trợ.

Scaffolder là workflow có side effect như tạo repository và đăng ký catalog entity. Không mirror hoặc gửi cùng một task tới cả hai version để “canary” vì có thể tạo tài nguyên trùng. Canary task cần test repo sandbox, quyền giới hạn và idempotency phù hợp.

### 10.2. Thứ tự rollout gợi ý

Một kế hoạch mẫu:

1. Development: nâng package, build, unit và contract tests.
2. Staging: chạy migration rehearsal và toàn bộ regression workflow.
3. Internal canary: nhóm platform team hoặc developer pilot dùng portal mới.
4. Limited production: mở một cohort/route phù hợp và theo dõi SLO.
5. Broad rollout: tăng dần tỷ lệ hoặc replica sau khi từng gate pass.
6. Complete: kết thúc rollback window, cleanup version cũ và cập nhật runbook.

Tỷ lệ như 5%, 25%, 50%, 100% chỉ là ví dụ; Backstage portal có traffic thấp và workflow không đồng đều, vì vậy cohort/route và sample floor có thể hữu ích hơn phần trăm request thuần túy.

### 10.3. Điều kiện trước mỗi bước tăng phạm vi

- Build artifact/digest đúng với bản đã test.
- Backend/frontend/plugin version tương thích.
- Database migration state được xác minh.
- Health/readiness và synthetic checks pass.
- Error/latency trong SLO và không có regression critical.
- Catalog freshness và Scaffolder task success ổn định.
- Auth, permission và TechDocs hoạt động.
- Telemetry fresh và có release/version dimension.
- Rollback/roll-forward path còn khả thi.

Nếu telemetry thiếu hoặc sample không đủ, Hold. Nếu có lỗi bảo mật, mất dữ liệu, authorization bypass hoặc migration corruption, Fail và kích hoạt incident process.

### 10.4. Quan sát sau mỗi stage

Không tăng phạm vi chỉ vì hết timer. Observation window phải bao phủ:

- Sample floor của các API/workflow quan trọng.
- Catalog refresh cycle.
- Ít nhất một lượt Scaffolder sandbox task.
- TechDocs build/publish cycle nếu workflow thay đổi.
- Auth session/refresh behavior.
- Scheduled job/worker cycle nếu có.
- Telemetry freshness và alert evaluation.

Portal ít traffic có thể cần thời gian dài hơn để thu đủ sample. Bổ sung synthetic tests có kiểm soát nếu traffic thật không đại diện.

## 11. Database và backend rollout khi có nhiều replica

### 11.1. Tránh migration chạy đồng thời ngoài ý muốn

Nếu plugin tự chạy migration lúc backend startup, nhiều replica khởi động cùng lúc có thể cùng cố chạy migration. Cơ chế lock/coordination tùy database và plugin; xác minh behavior thay vì giả định. Với migration cần thao tác riêng, chạy theo hướng dẫn plugin trong một job/step được kiểm soát trước khi rollout backend.

### 11.2. Phân biệt migration hoàn tất và ứng dụng healthy

Migration hoàn tất không chứng minh backend healthy. Kiểm tra:

- Schema/version migration đã áp dụng.
- Query chính chạy được.
- Connection pool hoạt động.
- Catalog/plugin service khởi tạo.
- Không có error lặp lại trong startup.
- Background job không xử lý dữ liệu sai sau schema change.

### 11.3. Trạng thái mixed-version

Chỉ cho phép mixed-version backend khi:

- API/service contract tương thích.
- Schema dùng chung tương thích cả hai version.
- Migration không phá code cũ.
- Task/session/queue semantics không bị thay đổi nguy hiểm.
- Cấu hình/secret được hỗ trợ bởi cả hai version trong thời gian overlap.

Nếu không chứng minh được các điều kiện này, dùng maintenance window hoặc deploy đồng bộ theo kế hoạch downtime đã duyệt.

## 12. Rollback và roll-forward

### 12.1. Chuẩn bị trước khi deploy

Ghi lại:

- Artifact digest của version hiện tại và version mới.
- Config revision và secret version (không ghi secret value).
- Database backup/snapshot và migration state.
- Image/container/frontend static bundle cũ.
- Deployment revision/Helm release/GitOps commit.
- Rollback command/runbook và người phê duyệt.
- RTO/RPO và điều kiện không được rollback.

### 12.2. Khi rollback binary phù hợp

Rollback có thể dùng khi code mới lỗi nhưng schema/config/data vẫn tương thích version cũ. Thực hiện theo thứ tự phù hợp topology:

1. Pause rollout hoặc ngừng mở rộng canary.
2. Giữ đủ healthy capacity và xác định version đang nhận traffic.
3. Chuyển frontend/backend về artifact đã biết tốt theo compatibility.
4. Không revert migration destructive nếu chưa có recovery plan.
5. Kiểm tra auth, catalog, Scaffolder, TechDocs và API.
6. Đo tới khi workflow quan trọng phục hồi, không chỉ tới khi Pod Ready.

### 12.3. Khi phải roll-forward

Chọn roll-forward nếu migration đã phá tương thích hoặc candidate đã ghi dữ liệu mà version cũ không đọc được. Giữ traffic ở trạng thái an toàn, áp dụng fix tương thích, adapter hoặc repair migration. Thực hiện reconciliation trước khi tiếp tục task ghi dữ liệu.

### 12.4. Rollback frontend và backend cần phối hợp

Frontend mới có thể gọi API chỉ có ở backend mới; backend cũ có thể không hiểu request từ frontend mới. Khi rollback, cần xác định ma trận tương thích frontend/backend. Một số hệ thống phục vụ static assets qua CDN, nên browser có thể giữ bundle cũ/mới trong cache; versioned asset và cache invalidation phải nằm trong plan.

### 12.5. Đo recovery time

\[
T_{recovery} = T_{detect} + T_{decision} + T_{execute} + T_{verify}
\]

Đo từ khi regression bắt đầu hoặc trigger theo định nghĩa incident tới khi portal và workflow quan trọng phục hồi trong SLO. Không dừng đồng hồ ở lúc lệnh rollback trả về thành công.

## 13. Quality gates và decision framework

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| `PASS` | Regression suite, SLO, data integrity và workflow critical đạt; telemetry đủ | Tăng phạm vi theo kế hoạch |
| `WARN` | Regression nhỏ trong tolerance hoặc có issue không critical đã có owner | Giữ stage, review và theo dõi |
| `HOLD` | Sample/window chưa đủ, telemetry stale hoặc migration chưa xác minh | Không tăng phạm vi; bổ sung evidence |
| `FAIL` | Hard threshold, data corruption, security/auth bypass hoặc critical workflow fail | Pause/contain; rollback hoặc roll-forward |
| `UNKNOWN` | Version mapping/evaluator/log không đáng tin | Không promote; khôi phục quan sát |

Không dùng điểm tổng hợp cho phép metric tốt bù lỗi critical. Ví dụ homepage latency tốt không thể bù cho permission bypass hoặc Scaffolder tạo repository sai organization.

### 13.1. Ví dụ ngưỡng cần định nghĩa trước

| Nhóm | Metric/guardrail | Ví dụ cách đặt gate |
|---|---|---|
| Availability | Backend health, API success rate | Không thấp hơn SLO trong observation window |
| Latency | p95/p99 theo API critical | Không vượt regression budget |
| Catalog | Entity processing errors/freshness | Không có tăng lỗi critical; refresh nằm trong SLA |
| Scaffolder | Task success/failure/duration | Sandbox task thành công, không có duplicate publish |
| Auth | Login/callback/refresh failures | Không có regression auth hoặc session corruption |
| TechDocs | Build/publish/read success | Tài liệu critical đọc được và build không lỗi |
| Data | Migration/reconciliation | Không có data loss/corruption ngoài policy |
| Security | Permission/secret exposure | Không có critical violation |

Các ngưỡng số phải được xác định từ SLO và baseline thực tế của portal, không lấy ví dụ làm mặc định production.

## 14. Runbook nâng cấp theo giai đoạn

| Giai đoạn | Hành động | Evidence đầu ra | Gate để tiếp tục |
|---|---|---|---|
| Plan | Inventory, upgrade notes, dependency matrix, risk review | Upgrade plan và owner list | Upgrade path rõ, blocker đã xử lý |
| Development | Bump packages, config, custom code, build/test | Lockfile, CI report, config check | Build/unit/contract pass |
| Staging | Migration rehearsal, regression workflow, backup restore test | Test report, migration log, restore result | Workflow critical và data checks pass |
| Canary | Pilot cohort/route, theo dõi SLO và task | Dashboard, traces, task result | Sample/window đủ, không có critical regression |
| Production expansion | Tăng replica/cohort/traffic từng bước | Stage decision, rollout events | Gate từng stage pass |
| Complete | Đóng rollback window, cleanup và cập nhật docs | Final release report | Owner chấp thuận, recovery path rõ |

### 14.1. Checklist trước production

- [ ] Upgrade notes và breaking changes đã được review.
- [ ] Dependency/Node/Yarn/TypeScript versions đã pin.
- [ ] Lockfile reproducible và artifact digest đã ghi.
- [ ] Custom plugin/backend module đã build và test.
- [ ] Config overlays đã validate.
- [ ] Secrets/auth callback và identity flow đã test.
- [ ] Database backup đã restore rehearsal.
- [ ] Migration có thứ tự, owner, lock behavior và recovery plan.
- [ ] Catalog, Scaffolder, TechDocs, search và integrations đã regression test.
- [ ] Frontend/backend compatibility đã xác minh.
- [ ] Canary cohort, observation window và kill switch đã xác định.
- [ ] Rollback/roll-forward plan và RTO/RPO đã được duyệt.

### 14.2. Checklist sau mỗi stage

- [ ] Artifact/version thực tế khớp release manifest.
- [ ] Replica health/readiness ổn định.
- [ ] API error/latency trong ngưỡng.
- [ ] Catalog freshness và entity errors trong ngưỡng.
- [ ] Scaffolder sandbox task pass.
- [ ] TechDocs build/publish/read pass.
- [ ] Auth/permission test pass.
- [ ] Database pool/query/migration metrics ổn định.
- [ ] Telemetry fresh và đủ sample.
- [ ] Decision được ghi rõ Pass/Warn/Hold/Fail/Unknown.

## 15. Evidence bundle và báo cáo nâng cấp

Mỗi lần nâng cấp cần một bundle đủ để reviewer xác định chính xác version nào đã được kiểm tra và ở môi trường nào:

1. **Release manifest:** Backstage release, package versions, commit, image digest, Node/Yarn version.
2. **Upgrade matrix:** breaking changes, deprecations, migrations và owner.
3. **Config evidence:** config revision, validation result và secret version reference.
4. **Build/test evidence:** install, typecheck, lint, unit, integration và contract report.
5. **Database evidence:** backup/restore rehearsal, migration state, duration và reconciliation.
6. **Functional evidence:** catalog, Scaffolder, TechDocs, search, auth và integration test.
7. **Observability:** health, error/latency, task metrics, resource và database metrics.
8. **Rollout evidence:** environment, cohort, timestamps, replica/traffic state và stage decisions.
9. **Recovery evidence:** rollback/roll-forward rehearsal, measured RTO/RPO và data compatibility.
10. **Decision record:** Pass/Warn/Hold/Fail/Unknown, approver, owner và follow-up.

### 15.1. Mẫu release decision record

```yaml
backstageUpgrade:
  releaseId: backstage-2026-11-30-01
  sourceCommit: <source-commit>
  targetCommit: <target-commit>
  targetImageDigest: sha256:<verified-digest>
  environment: staging
  runtime:
    node: <verified-version>
    packageManager: <verified-version>
  checks:
    configValidation: PASS
    buildAndUnitTests: PASS
    pluginCompatibility: PASS
    databaseMigration: PASS
    catalogWorkflow: PASS
    scaffolderWorkflow: PASS
    techdocsWorkflow: PASS
    authentication: PASS
    rollbackReadiness: PASS
  observation:
    startedAt: "<UTC timestamp>"
    endedAt: "<UTC timestamp>"
    telemetryFresh: true
    sampleCoverage: <verified-summary>
  decision: PASS
  approvedBy: <release-owner>
```

Đây là mẫu schema, không phải kết quả của một deployment thực tế. Thay placeholder bằng version, digest và timestamp đã xác minh. Không ghi secret value vào decision record.

### 15.2. Mẫu kết luận

“Backstage target commit X đã build và test trong staging với Node/Yarn version Y. Catalog refresh, Scaffolder sandbox publish/register, TechDocs build/read và GitHub auth đều pass. Migration M hoàn tất trên database staging đã restore từ backup test; chưa có migration destructive. Canary nhóm Platform chạy trong observation window W với API error/latency trong SLO và không có permission regression. Quyết định mở rộng production theo stage; rollback binary còn tương thích với schema hiện tại trong rollback window đã định.”

Chỉ ghi kết luận tương tự khi evidence hỗ trợ từng câu. Nếu không có database restore rehearsal hoặc task chưa được chạy, phải nêu rõ giới hạn.

## 16. Tình huống thực tế và cách quyết định

### Tình huống A — Build pass nhưng plugin backend không khởi động

CI build thành công, nhưng production startup báo không resolve được service API do custom plugin còn dùng API cũ.

**Hướng xử lý:** pause rollout; kiểm tra startup log và plugin registration; sửa custom plugin theo API migration guide; thêm integration test khởi động backend. Không tăng replica để che lỗi startup.

### Tình huống B — Catalog refresh lỗi sau nâng cấp

Portal load bình thường nhưng entity từ GitHub không cập nhật, freshness vượt SLA.

**Hướng xử lý:** kiểm tra provider/processor, token scope, rate limit, schedule và log ingestion. So sánh entity error trước/sau. Nếu dữ liệu catalog sai hoặc mất quan hệ quan trọng, giữ stage và khôi phục plugin/config đã biết tốt.

### Tình huống C — Scaffolder tạo repository trùng

Sau nâng cấp action, một task retry tạo repository mới thay vì nhận diện publish trước đó đã thành công.

**Hướng xử lý:** pause template workflow, xác minh task log và repository state; bổ sung idempotency/duplicate handling và kiểm thử task retry. Không xóa repository tự động.

### Tình huống D — Migration chạy nhưng code cũ không tương thích

Backend mới đã thêm schema field và ghi dữ liệu mới. Rollback image cũ khiến query fail.

**Hướng xử lý:** không rollback binary máy móc; đánh giá data state, dùng adapter/roll-forward hoặc repair migration. Lần nâng cấp sau phải dùng expand-migrate-contract và rehearsal với cả hai version.

### Tình huống E — OAuth callback lỗi chỉ ở production

Staging login thành công nhưng production trả `redirect_uri_mismatch` sau khi đổi domain.

**Hướng xử lý:** kiểm tra `app.baseUrl`, `backend.baseUrl`, callback URL đã đăng ký, ingress TLS và forwarded headers. Không thay client secret nếu bằng chứng cho thấy redirect URI mới là nguyên nhân.

### Tình huống F — TechDocs build thành công nhưng portal không hiển thị

Builder tạo output nhưng Component page báo không tìm thấy tài liệu.

**Hướng xử lý:** kiểm tra annotation `backstage.io/techdocs-ref`, publisher/storage URL, permission và entity location. Phân biệt lỗi build với lỗi publish hoặc lỗi đọc tài liệu.

### Tình huống G — Canary có ít request, chưa đủ bằng chứng

Nhóm pilot chỉ dùng portal vài lần; dashboard không thấy error.

**Hướng xử lý:** Hold, không kết luận pass từ sample nhỏ. Chạy synthetic workflow có kiểm soát cho catalog, Scaffolder, auth và TechDocs; tiếp tục quan sát theo chu kỳ refresh/task.

### Tình huống H — Secret mới chỉ được một số Pod nhận

Một replica dùng token mới, replica khác vẫn trả 401.

**Hướng xử lý:** kiểm tra Secret version, Pod template/revision và rollout status; hoàn tất rollout đồng nhất, test integration trên từng replica qua routing hoặc health diagnostic. Không log token.

## 17. Bài tập thực hành

### Bài tập 1 — Lập upgrade inventory

Portal có Backstage core, 12 plugin, 3 custom backend modules, Node.js, PostgreSQL và TechDocs builder. Hãy tạo inventory có owner, version hiện tại/đích và risk cho từng thành phần.

**Gợi ý:** chia nhóm core/frontend/backend/plugin/runtime/database/docs; ghi release notes, peer dependencies, config và migration. Mọi thành phần quan trọng cần owner và evidence kiểm thử.

### Bài tập 2 — Phát hiện mixed-version không an toàn

Backend v2 chạy migration đổi cấu trúc bảng; backend v1 vẫn còn một replica nhận traffic trong canary. Hãy nêu điều kiện cần xác minh trước khi cho phép rollout này.

**Gợi ý:** schema phải tương thích cả hai version, migration không phá query cũ, task/worker không xử lý sai dữ liệu. Nếu không chứng minh được, dùng schema riêng/maintenance hoặc deploy theo thứ tự được migration guide hỗ trợ.

### Bài tập 3 — Quyết định rollback hay roll-forward

Sau production upgrade, backend mới lỗi khi đọc một số record đã được chuyển sang format mới. Image cũ không hiểu format này. Hãy đề xuất hướng phục hồi.

**Gợi ý:** containment và dừng write path nguy hiểm; không rollback binary máy móc. Dùng adapter/roll-forward hoặc repair migration, đối soát dữ liệu và kiểm thử trên bản sao trước khi tiếp tục.

### Bài tập 4 — Thiết kế canary cho Scaffolder

Bạn muốn cho 10% developer dùng backend mới. Scaffolder task tạo repository và đăng ký Component. Hãy thiết kế canary để không tạo side effect trùng.

**Gợi ý:** chọn cohort rõ, dùng organization/repository sandbox, không mirror task sang hai backend, đảm bảo task routing tới đúng version, xử lý retry/idempotency và quan sát task success/failure trước khi mở rộng.

### Bài tập 5 — Xác định observation window

Portal có catalog refresh mỗi 20 phút, TechDocs build mỗi giờ và nhóm pilot chỉ có 15 người. Bạn định quan sát 10 phút rồi mở 100%. Hãy đánh giá kế hoạch.

**Gợi ý:** 10 phút không bao phủ catalog và TechDocs cycle. Bổ sung synthetic test, chờ các workflow cycle cần thiết và đặt sample floor. Nếu thiếu evidence, Hold thay vì dựa vào timer.

## 18. Checklist bàn giao nâng cấp

### Trước nâng cấp

- [ ] Inventory version và owner đầy đủ.
- [ ] Release notes, breaking changes và upgrade path được review.
- [ ] Dependency/peer dependency và runtime compatibility đã xác minh.
- [ ] Branch, lockfile và artifact reproducible.
- [ ] Config/schema/env/secret changes được lập danh sách.
- [ ] Database migration và backup/restore rehearsal hoàn tất.
- [ ] Rollback/roll-forward plan được duyệt.

### Trong development và staging

- [ ] Build, typecheck, lint, unit và integration tests pass.
- [ ] Custom plugins/backend modules tương thích.
- [ ] Catalog, Scaffolder, TechDocs, search, auth và integrations regression pass.
- [ ] Migration chạy đúng thứ tự và data reconciliation pass.
- [ ] Staging topology/runtime gần production.
- [ ] Alert, dashboard và telemetry có release/version dimension.

### Trong canary và production

- [ ] Cohort/route và rollout stage được xác định.
- [ ] Không chạy mixed-version database nếu compatibility chưa chứng minh.
- [ ] Scaffolder side effect được kiểm soát.
- [ ] SLO, sample, observation window và hard gates đạt.
- [ ] Pause/kill switch và rollback path sẵn sàng.
- [ ] Mỗi stage có decision record và approver.

### Sau nâng cấp

- [ ] Portal và workflow quan trọng ổn định qua observation window.
- [ ] Catalog freshness, Scaffolder task success và TechDocs availability đạt.
- [ ] Migration/data integrity được xác nhận.
- [ ] Rollback window kết thúc theo tiêu chí, không chỉ theo lịch.
- [ ] Cleanup version cũ và cập nhật runbook/documentation.
- [ ] Ghi lại issue, action owner và bài học cho lần nâng cấp tiếp theo.

## Ghi nhớ

- Backstage gồm frontend, backend, plugin, runtime, config, database và integration; phải nâng cấp như một hệ thống nhiều thành phần.
- Inventory version và đọc upgrade notes trước khi bump dependency.
- Giữ package manager, Node runtime và lockfile nhất quán giữa local, CI và container.
- Kiểm thử plugin nội bộ, Scaffolder actions, catalog processors, auth và TechDocs chứ không chỉ kiểm tra homepage.
- Database migration có thể làm rollback binary không an toàn; ưu tiên expand-migrate-contract và restore rehearsal.
- Không chạy mixed-version backend trên shared database nếu chưa chứng minh schema/API compatibility.
- Canary Scaffolder cần kiểm soát side effect; không mirror task tạo repository sang hai backend.
- Mở rộng theo development → staging → canary → production, mỗi bước có gate và evidence.
- Hold khi thiếu sample/telemetry; Fail khi có data corruption, security bypass hoặc workflow critical lỗi.
- Rollback phải đo tới khi portal và workflow nghiệp vụ phục hồi; nếu dữ liệu không tương thích, chọn roll-forward/repair.
