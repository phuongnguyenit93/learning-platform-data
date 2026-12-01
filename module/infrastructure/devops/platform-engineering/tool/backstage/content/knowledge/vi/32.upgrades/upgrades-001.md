# Quản lý phiên bản Backstage cùng tập package tương thích

**Chương: Nâng cấp**

Backstage là một nền tảng mở rộng bằng nhiều package: core, frontend, backend, plugin chính thức và plugin nội bộ. Một portal có thể chạy ổn định trong thời gian dài nhưng dần phát sinh rủi ro khi package bị lệch phiên bản, plugin không còn tương thích, runtime Node.js thay đổi hoặc một lần nâng cấp kéo theo migration và thay đổi cấu hình.

Quản lý phiên bản Backstage vì vậy không đơn giản là đổi số version trong một package.json. Đội platform cần quản lý **một tập package tương thích**, cùng toolchain, plugin, cấu hình, database và quy trình triển khai. Một release train có thể chứa nhiều package với số phiên bản riêng; không nên ép mọi package `@backstage/*` có cùng một số version. Cần dùng cơ chế versioning của Backstage để chọn các package tương thích, sau đó xác minh bằng lockfile, build và kiểm thử của portal.

Bài học thuộc dịch vụ DEVOPS_BACKSTAGE. Mục tiêu là xây dựng quy trình inventory, chọn phiên bản, nâng cấp có kiểm soát, kiểm tra plugin và migration, triển khai theo môi trường, quan sát sau nâng cấp và phục hồi khi có lỗi.

## 1. Vì sao phải quản lý một tập package tương thích?

Một Backstage application thường có nhiều nhóm package:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| CLI và tooling | `@backstage/cli` | Build, test, package, version management |
| Core frontend | `@backstage/core-app-api`, `@backstage/core-components` | Runtime và component dùng chung |
| Core backend | `@backstage/backend-app-api`, `@backstage/backend-plugin-api` | Backend runtime và extension point |
| Plugin | Catalog, Scaffolder, TechDocs, Kubernetes | Capability của portal |
| Plugin frontend | Plugin UI và API client | Hiển thị và gọi backend |
| Plugin backend | Router, processor, scheduler, integration | Xử lý server-side |
| Internal packages | Shared UI, policy, custom plugin | Quy tắc riêng của tổ chức |
| Toolchain | Node.js, Yarn, TypeScript | Build và runtime |

Một plugin có thể phụ thuộc vào API của core package, một plugin khác hoặc thư viện bên ngoài. Nâng một package có thể làm thay đổi peer dependency hoặc interface mà package khác đang dùng.

Ví dụ: nâng Catalog backend nhưng giữ plugin nội bộ dùng API cũ có thể khiến TypeScript compile fail hoặc plugin khởi động lỗi. Ngược lại, cài được dependency không chứng minh tổ hợp đó tương thích lúc runtime.

## 2. Hiểu release line và nguyên tắc version compatibility

Backstage phát hành nhiều package theo một nhịp phát hành có phối hợp, nhưng mỗi package vẫn có version riêng. Một tập package tương thích có thể gồm các số version khác nhau. Khi nâng cấp, CLI bump các package `@backstage/*` cùng nhau để giữ dependency relationship giữa chúng; điều này không có nghĩa mọi package phải mang cùng một số version.

Quy tắc:

- Không đặt tất cả package `@backstage/*` về cùng một số version theo cảm tính.
- Dùng Backstage CLI/versioning workflow để cập nhật các package thuộc release line tương thích.
- Giữ package nội bộ tương thích với API/peer dependency mà chúng khai báo.
- Không trộn package từ release line stable với `next`, `alpha` hoặc prerelease nếu chưa có kế hoạch thử nghiệm.
- Đọc changelog và breaking changes của package có thay đổi.
- Lưu package manifest và lockfile trong cùng pull request.

Version compatibility không chỉ là semver range. Cần kiểm tra peer dependencies, backend API, frontend API, Node.js, package manager, database migration và cấu hình.

## 3. Phân biệt version khai báo, version được resolve và runtime version

Có ba lớp version cần kiểm soát:

1. **Declared version:** range được ghi trong package.json, ví dụ exact version hoặc semver range.
2. **Resolved version:** version thực tế được khóa trong yarn.lock hoặc lockfile tương ứng.
3. **Runtime artifact:** dependency đã được đóng gói trong image/build đang chạy.

Nếu package.json ghi một range rộng, hai lần cài dependency có thể resolve khác nhau nếu lockfile không được giữ hoặc pipeline cài không theo lockfile. Nếu lockfile đã đổi nhưng image production vẫn là artifact cũ, runtime chưa phản ánh thay đổi.

Mỗi release nên lưu:

- Git commit SHA.
- package.json và lockfile revision.
- Node.js và package manager version.
- Backstage CLI version.
- Container image digest.
- Build ID và environment.
- Migration/config revision.

Khi có sự cố, các thông tin này giúp xác định chính xác artifact nào đang chạy.

## 4. Inventory package trước khi nâng cấp

Trước khi bump version, lập inventory:

| Hạng mục | Cần ghi nhận |
|---|---|
| Backstage app | Repository, app version/release line, commit |
| CLI | `@backstage/cli` version |
| Core packages | Tên và version đã resolve |
| Official plugins | Plugin, frontend/backend, version |
| Internal plugins | Owner, API, peer dependencies, test |
| Third-party dependencies | Version, advisory, compatibility |
| Runtime | Node.js version và base image |
| Package manager | Yarn/npm/pnpm version và lockfile |
| Database | Engine, schema, migration state |
| Config | app-config files, secret references, schema |
| Deployment | Helm/Kubernetes manifests, replicas, rollback target |

Có thể dùng package manager để xem dependency tree và package versions. Ví dụ với Yarn:

~~~bash
yarn list --pattern '@backstage/'
yarn backstage-cli --help
~~~

Lệnh và output có thể khác theo Yarn và Backstage CLI version. Nếu command không tồn tại trong CLI đang cài, kiểm tra trợ giúp của chính phiên bản đó thay vì cài một CLI mới chỉ để chạy inventory.

## 5. Kiểm tra toolchain trước khi đổi package

Backstage build và runtime phụ thuộc vào Node.js, package manager và các native dependency. Một lần nâng package có thể yêu cầu runtime mới hơn.

Kiểm tra:

- Node.js version được dự án và package hỗ trợ.
- Yarn major/version được repository sử dụng.
- TypeScript version và compiler options.
- Python/Docker nếu TechDocs builder hoặc tool khác cần.
- OS/base image và native library.
- CI runner image.
- Local development image và production image có nhất quán không.

Ví dụ ghi version toolchain:

~~~bash
node --version
yarn --version
yarn backstage-cli --version
~~~

Không tự nâng Node.js hoặc Yarn cùng lúc với một đợt package upgrade lớn nếu chưa cần thiết. Tách thay đổi runtime khỏi thay đổi Backstage giúp khoanh vùng nguyên nhân dễ hơn.

## 6. Đọc package.json và lockfile đúng cách

Backstage app thường có package.json ở root và package.json riêng trong workspace packages. Xác định package manager và workspace configuration trước khi sửa.

Ví dụ cấu trúc đơn giản:

~~~text
backstage-portal/
├── package.json
├── yarn.lock
├── app-config.yaml
├── packages/
│   ├── app/
│   │   └── package.json
│   └── backend/
│       └── package.json
└── plugins/
    └── catalog-policy/
        └── package.json
~~~

Cấu trúc thực tế có thể khác. Không giả định mọi repository đều dùng đúng layout trên.

Kiểm tra:

- Dependency được khai báo ở root hay workspace package.
- Có duplicate dependency không.
- Package nào là direct dependency và package nào là transitive.
- Peer dependency warning nào đang tồn tại.
- Có override/resolution ép version không.
- Lockfile có được commit và CI có dùng frozen/immutable install không.
- Script build/test có gọi đúng CLI workspace không.

Không xóa lockfile để “giải quyết” lỗi dependency một cách mù quáng. Việc đó có thể cập nhật hàng trăm package ngoài phạm vi cần thiết.

## 7. Sử dụng Backstage CLI để bump phiên bản

Backstage CLI cung cấp workflow quản lý phiên bản cho package Backstage. Trong repository dùng Yarn, lệnh thường dùng là:

~~~bash
yarn backstage-cli versions:bump
~~~

Mặc định, command cập nhật các package `@backstage/*` theo release line `main`. Có thể chọn `next` để thử release line sớm hơn hoặc chỉ định một version cụ thể đã được phê duyệt. Ví dụ:

~~~bash
yarn backstage-cli versions:bump --release next
yarn backstage-cli versions:bump --pattern '@{backstage,roadiehq}/*'
~~~

Chỉ chạy một lựa chọn phù hợp với mục tiêu của branch; các dòng lệnh trên minh họa những option khác nhau, không phải chuỗi lệnh phải chạy liên tiếp. Có thể dùng `--release <version>` để chọn một release cụ thể đã được phê duyệt. Theo hướng dẫn Backstage hiện tại, `main` là release line chính được cập nhật theo nhịp phát hành hàng tháng, còn `next` là release line sớm hơn với nhịp hàng tuần. Kiểm tra lại lịch và policy trong tài liệu release trước mỗi đợt nâng cấp vì quy trình có thể thay đổi. Downgrade qua nhiều release có thể tạo package mismatch, vì vậy không xem `versions:bump --release` là cơ chế rollback tổng quát.

Nếu repository dùng Backstage Yarn plugin, có thể cài plugin theo hướng dẫn chính thức:

~~~bash
yarn plugin import https://versions.backstage.io/v1/tags/main/yarn-plugin
~~~

Plugin này cho phép dùng descriptor `backstage:^` trong package.json và lấy release version tổng thể từ `backstage.json`. Khi áp dụng, commit cả cấu hình plugin và `backstage.json`; bảo đảm file này được đưa vào CI và container build. Xác minh tính tương thích của Yarn version và plugin trước khi chuyển một monorepo hiện hữu.

Sau khi bump:

1. Đọc diff package.json ở root và các workspace.
2. Kiểm tra các package được thêm, bỏ hoặc đổi version.
3. Xem peer dependency và dependency conflict.
4. Cài dependency theo lockfile/workspace.
5. Xem diff yarn.lock.
6. Xác nhận không có package prerelease ngoài dự kiến.
7. Kiểm tra dependency deduplication bằng lệnh phù hợp với Yarn đang dùng; CLI mới không còn cung cấp `versions:check`.

Không dùng lệnh bump như một thao tác tự động không cần review. CLI giúp chọn version set; đội platform vẫn phải xác minh compatibility của plugin nội bộ và môi trường runtime.

## 8. Chọn chiến lược nâng cấp: patch, minor hay major

| Loại thay đổi | Đặc điểm | Cách tiếp cận |
|---|---|---|
| Patch | Sửa lỗi/vulnerability, thường ít thay đổi API | Gom theo batch nhỏ, chạy regression |
| Minor | Có thể thêm capability hoặc thay đổi tương thích theo semver | Đọc changelog, kiểm tra peer deps và config |
| Major | Có khả năng breaking API hoặc migration lớn | Lập migration plan riêng, chia bước |
| Prerelease | API hoặc behavior có thể thay đổi | Chỉ thử ở sandbox/branch riêng |
| Runtime upgrade | Node.js/package manager/base image đổi | Tách hoặc phối hợp theo ma trận compatibility |

Không đánh giá rủi ro chỉ theo chữ patch/minor/major. Một plugin nội bộ có thể thay đổi behavior đáng kể trong minor release; một patch của dependency quan trọng có thể yêu cầu build image mới và rollout khẩn cấp.

Ưu tiên security advisory và supported runtime, nhưng phải có test và recovery path tương ứng.

## 9. Quản lý plugin chính thức và plugin nội bộ

Với từng plugin, kiểm tra:

- Plugin frontend/backend có cùng release line tương thích không.
- Peer dependency với core packages.
- API đã deprecated hoặc bị xóa.
- Backend extension point và service dependency.
- Config schema mới.
- Permission requirements.
- External provider SDK version.
- Database migration hoặc background task thay đổi.
- Test coverage và owner.

Plugin nội bộ nên khai báo peer dependency rõ ràng thay vì dựa vào dependency tình cờ ở root. Nếu plugin dùng API nội bộ không được hỗ trợ, nâng Backstage có thể làm hỏng plugin dù TypeScript build chưa phát hiện hết behavior runtime.

Một plugin không còn maintainer hoặc không có test nên được đánh dấu là upgrade risk và xử lý trước khi nâng core package.

## 10. Xử lý peer dependency và dependency conflict

Peer dependency mô tả package mà plugin mong đợi host application cung cấp. Khi version không nằm trong range hỗ trợ, package manager có thể cảnh báo hoặc từ chối cài đặt tùy cấu hình.

Quy trình:

1. Đọc thông báo conflict đầy đủ.
2. Xác định package khai báo peer dependency.
3. Kiểm tra version host package đã resolve.
4. Kiểm tra plugin release nào hỗ trợ host version.
5. Nâng plugin hoặc điều chỉnh host package theo release set tương thích.
6. Chỉ dùng override/resolution khi có lý do kỹ thuật, test và owner.
7. Ghi lại thời hạn loại bỏ override nếu đó là giải pháp tạm.

Không dùng `--force` hoặc `--legacy-peer-deps` để che xung đột trong production pipeline. Cài đặt thành công bằng cách bỏ qua peer dependency không chứng minh runtime an toàn.

## 11. Nâng cấp Backend System và migration plugin

Backstage có thể dùng backend system cũ hoặc backend system mới tùy lịch sử ứng dụng. Không nên gộp một migration kiến trúc lớn vào lần bump package thông thường nếu chưa có kế hoạch riêng.

Khi plugin chuyển sang backend system mới, kiểm tra:

- Cách đăng ký plugin và extension.
- Backend services được inject.
- Router và HTTP auth.
- Database service và migration.
- Scheduler, lifecycle và shutdown.
- Permission integration.
- Plugin-to-plugin service credentials.
- Test harness và startup wiring.

Một số plugin có migration database hoặc thay đổi schema. Xác định migration chạy tự động khi startup hay cần bước vận hành riêng theo tài liệu của plugin/version. Không giả định mọi migration đều có thể rollback bằng cách hạ package version.

Nên chia thành các đợt: nâng package tương thích trước, migrate backend system sau hoặc ngược lại theo dependency đã kiểm chứng. Mỗi đợt phải có test và rollback/roll-forward plan riêng.

## 12. Cấu hình và app-config compatibility

Nâng package có thể thêm, đổi hoặc loại bỏ config key. Backstage plugin thường cung cấp config schema; dùng schema validation trong build/startup để phát hiện key sai hoặc thiếu.

Kiểm tra:

- app-config.yaml và các file environment-specific.
- Config schema của plugin mới.
- Environment variable substitution.
- Secret reference và secret manager.
- URL, base path, ingress và proxy.
- Auth provider/sign-in resolver.
- TechDocs builder/publisher.
- Catalog locations/processors.
- Scaffolder actions.
- Kubernetes/cloud integrations.

Không commit secret thật vào app-config. Nếu config key bị đổi, triển khai tương thích theo giai đoạn khi cần, tránh để một số replica dùng cấu hình cũ và số khác dùng cấu hình mới.

## 13. Database và data migration

Database migration là phần có thể làm rollback ứng dụng trở nên không an toàn.

Trước khi upgrade:

- Xác định plugin nào có migration.
- Đọc migration order và yêu cầu backup.
- Kiểm tra database engine/version được hỗ trợ.
- Đánh giá lock, table rewrite, index build và thời gian chạy.
- Ước lượng dung lượng và connection impact.
- Kiểm tra migration có idempotent không.
- Xác định backward compatibility giữa code cũ và schema mới.
- Thực hiện restore test ở môi trường staging.

Nếu migration dùng expand-contract, thứ tự có thể là:

1. Expand schema để code cũ và mới cùng hoạt động.
2. Deploy code có khả năng đọc/ghi schema tương thích.
3. Backfill và validate dữ liệu.
4. Chuyển logic sang cấu trúc mới.
5. Chờ hết rollback window.
6. Contract schema trong một change riêng.

Không chạy destructive migration cùng lúc với cutover nếu vẫn cần khả năng rollback code cũ. Khi schema đã thay đổi không tương thích, chọn roll-forward hoặc restore/compensation theo data recovery plan.

## 14. Xây dựng ma trận compatibility

Trước khi merge, ghi rõ tổ hợp đã được kiểm chứng.

| Thành phần | Current | Candidate | Kiểm tra |
|---|---|---|---|
| Backstage CLI | Version đang chạy | Version dự kiến | Build/version commands |
| Core frontend/backend | Resolved set hiện tại | Release set mới | Compile, startup, API contract |
| Official plugins | Version hiện tại | Compatible versions | Peer deps và plugin tests |
| Internal plugins | API hiện tại | API tương thích | Unit/integration tests |
| Node.js | Runtime hiện tại | Runtime được hỗ trợ | CI và container smoke test |
| Yarn | Package manager hiện tại | Version dự kiến | Immutable install |
| Database | Schema hiện tại | Schema sau migration | Migration/restore/compatibility |
| Config | Keys hiện tại | Keys sau upgrade | Config schema validation |

Đánh dấu từng hàng PASS/FAIL/UNKNOWN. Không phát hành nếu một dependency bắt buộc đang UNKNOWN mà không có quyết định chấp nhận rủi ro rõ ràng.

Ma trận này nên được lưu cùng pull request hoặc release record để lần nâng cấp sau có thể tái sử dụng.

## 15. Quy trình nâng cấp trên branch riêng

Ví dụ workflow với Git:

~~~bash
git checkout -b chore/backstage-upgrade
yarn backstage-cli versions:bump
yarn install
yarn dedupe
git diff -- package.json yarn.lock
~~~

Tên command và cách install phụ thuộc CLI/package manager đang dùng. `versions:check` đã bị loại khỏi Backstage CLI từ các release mới; dùng `yarn dedupe` trên Yarn hỗ trợ lệnh này hoặc công cụ `yarn-deduplicate` phù hợp với Yarn Classic. Xác minh option của package manager hiện tại trước khi đưa dedupe vào CI.

Sau khi cập nhật dependency:

- Review mọi package.json thay đổi.
- Review lockfile diff.
- Không bỏ qua warning peer dependency.
- Chạy formatter/linter và typecheck.
- Chạy unit/integration tests.
- Build frontend và backend.
- Khởi động backend với cấu hình staging.
- Kiểm tra plugin routes và catalog ingestion.
- Thử các journey quan trọng.

Không sửa trực tiếp lockfile bằng tay để ép dependency. Hãy sửa manifest/constraint đúng nguồn rồi chạy package manager để tái tạo lockfile.

Khi cần đối chiếu thay đổi giữa hai release, dùng Backstage Upgrade Helper và đọc changelog của `@backstage/create-app`. Template create-app không tự động cập nhật theo repository đã được tạo trước đó; các thay đổi scaffold và migration có thể cần được áp dụng có chủ đích. Với release có codemod chính thức, chạy recipe đúng version trên branch riêng, review diff và test lại thay vì áp dụng hàng loạt không kiểm soát.

## 16. CI quality gates cho upgrade pull request

Pipeline upgrade nên có các gate:

| Gate | Mục đích | Điều kiện đạt |
|---|---|---|
| Dependency install | Xác minh lockfile tái lập | Frozen/immutable install thành công |
| Version policy | Kiểm tra release set | Không có prerelease/override ngoài policy |
| Peer dependencies | Phát hiện host/plugin mismatch | Không có conflict chưa xử lý |
| Typecheck | Phát hiện API break | TypeScript compile thành công |
| Lint/format | Duy trì chuẩn code | Không có lỗi |
| Unit tests | Kiểm tra behavior | Test pass |
| Integration tests | Kiểm tra plugin interaction | Contract và auth flow pass |
| Build | Kiểm tra bundle/image | Artifact build thành công |
| Config validation | Kiểm tra app-config | Schema validation pass |
| Migration test | Kiểm tra database change | Staging migration/restore test pass |
| Security scan | Kiểm tra dependency advisory | Finding theo policy đã xử lý |

Một pipeline xanh không thay thế staging smoke test. Những lỗi như provider permission, database migration lock hoặc plugin startup ordering có thể chỉ xuất hiện khi ứng dụng chạy thật.

## 17. Triển khai nâng cấp theo môi trường

Không nâng tất cả portal production replicas cùng lúc khi chưa xác minh artifact.

Một trình tự gợi ý:

1. Local/CI: install, typecheck, test và build.
2. Development: kiểm tra plugin và cấu hình tích hợp.
3. Staging: migration, auth, Catalog, TechDocs, Scaffolder và external providers.
4. Pilot/internal users: quan sát journey thực tế.
5. Production: rollout theo chiến lược phù hợp và có rollback reserve.

Với Kubernetes, có thể dùng Rolling Update hoặc Blue-Green cho Backstage application. Nhưng cần đánh giá database migration và plugin compatibility trước khi chạy nhiều version backend đồng thời.

Nếu old/new backend cùng truy cập database, phải xác minh cả hai tương thích schema. Nếu không, dùng maintenance window hoặc chiến lược migration nhiều bước.

## 18. Kiểm tra sau upgrade

Sau khi deploy Candidate, kiểm tra theo journey:

- Người dùng đăng nhập và identity mapping đúng.
- Catalog entity được load, refresh và search.
- Ownership và relation không bị mất.
- Software Template tạo task và repository thành công.
- Scaffolder actions gọi provider đúng quyền.
- TechDocs build/read/publisher hoạt động.
- Kubernetes plugin truy vấn đúng cluster và namespace.
- Permission policy trả quyết định đúng.
- Backend scheduler và background task hoạt động.
- Logs, traces, metrics và alerts có dữ liệu.
- Database migration và plugin startup không còn lỗi.

Đừng chỉ kiểm tra trang chủ tải được. Portal có thể phục vụ frontend nhưng backend plugin quan trọng đã lỗi hoặc task mới không chạy.

## 19. Rollback và roll-forward

Rollback cần được chia theo lớp:

| Lớp | Cách phục hồi | Câu hỏi cần xác minh |
|---|---|---|
| Application image | Redeploy image digest cũ | Artifact cũ còn tồn tại và tương thích runtime? |
| Package set | Build lại từ commit/lockfile tốt | Lockfile và toolchain cũ có tái tạo được? |
| Config | Khôi phục config revision | Secret reference và schema có tương thích? |
| Database | Restore hoặc migration recovery | Migration có destructive không? Có backup/PITR? |
| Plugin integration | Disable/degrade hoặc phục hồi credential/config | Có ảnh hưởng Catalog/TechDocs/Scaffolder khác? |
| Frontend assets | Deploy lại bundle tương thích backend | API giữa frontend/backend có khớp? |

Không chỉ đổi image tag về bản cũ rồi kết luận rollback hoàn tất. Nếu migration đã thay đổi schema, code cũ có thể không chạy. Nếu frontend mới gọi API mà backend cũ không hỗ trợ, cần deploy đồng bộ hoặc có compatibility layer.

Khi rollback không an toàn, chọn roll-forward fix, disable plugin lỗi, compensation hoặc restore theo runbook đã kiểm thử.

## 20. Quản lý security advisory và dependency drift

Không nên chờ đến kỳ nâng cấp lớn mới xử lý vulnerability. Duy trì inventory và theo dõi advisory định kỳ.

Quy trình:

- Quét direct/transitive dependencies.
- Phân loại severity, exploitability và exposure.
- Xác định package bị ảnh hưởng và dependency path.
- Chọn version fix nằm trong compatibility set.
- Chạy test tập trung vào package thay đổi.
- Ghi exception có owner và expiry nếu chưa thể nâng.
- Kiểm tra base image và runtime dependency.
- Tái quét sau build để xác nhận artifact đã cập nhật.

Dependency drift xảy ra khi local, CI và production dùng package/runtime khác nhau. Dùng lockfile, immutable install, pinned toolchain và image digest để giảm drift.

## 21. Runbook nâng cấp Backstage

**Bước 1 – Chuẩn bị**

- Chỉ định upgrade owner và change window.
- Ghi current release, package set, runtime và image digest.
- Inventory official/internal plugins và database migration.
- Xác định SLO, rollback target và communication plan.

**Bước 2 – Chọn compatible set**

- Đọc release notes/changelog.
- Chạy Backstage CLI version workflow.
- Review package.json và lockfile.
- Kiểm tra peer dependency và prerelease.
- Xác minh Node.js/Yarn compatibility.

**Bước 3 – Nâng cấp trên branch**

- Bump package versions.
- Cài dependency theo lockfile.
- Xử lý API/config migration.
- Chạy typecheck, lint, unit/integration tests.
- Build frontend/backend.

**Bước 4 – Kiểm tra staging**

- Backup và thử database migration.
- Deploy Candidate.
- Kiểm tra auth, Catalog, TechDocs, Scaffolder và integrations.
- Kiểm tra logs/metrics/alerts.
- Chạy developer journeys.

**Bước 5 – Phát hành production**

- Xác nhận capacity và migration gate.
- Deploy theo wave hoặc maintenance window.
- Theo dõi error, latency, task completion và plugin health.
- Dừng rollout khi gate fail hoặc telemetry stale.

**Bước 6 – Phục hồi nếu cần**

- Freeze rollout.
- Xác định lỗi thuộc image, package, config, migration hay provider.
- Chọn rollback, roll-forward, degrade hoặc restore.
- Xác minh frontend/backend compatibility và data integrity.

**Bước 7 – Đóng change**

- Ghi version set, image digest và migration state.
- Cập nhật changelog/runbook.
- Theo dõi sau release.
- Tạo action cho dependency/technical debt còn lại.

## 22. Bài thực hành: nâng cấp một Backstage portal staging

Thực hiện trên branch và môi trường staging riêng. Không thay đổi production trong bài lab.

### Phần A – Inventory

1. Ghi Node.js, Yarn và Backstage CLI version.
2. Liệt kê core, official plugin và internal plugin packages.
3. Ghi lockfile và image digest hiện tại.
4. Xác định backend system và database migration của plugin.
5. Lập compatibility matrix.

### Phần B – Chọn version set

1. Đọc release notes/changelog của release mục tiêu.
2. Chạy command bump bằng CLI hiện có.
3. Review package.json và lockfile.
4. Kiểm tra peer dependencies.
5. Xác nhận không có prerelease ngoài kế hoạch.
6. Ghi các API/config migration cần làm.

### Phần C – Build và test

1. Install theo lockfile.
2. Chạy typecheck, lint và unit tests.
3. Chạy integration tests cho Catalog, TechDocs, Scaffolder và auth.
4. Build frontend/backend.
5. Validate app-config.
6. Lưu artifact và image digest.

### Phần D – Staging migration

1. Backup database staging.
2. Chạy migration theo hướng dẫn plugin/version.
3. Kiểm tra startup và scheduler.
4. Kiểm tra entity ingestion, TechDocs publisher và provider credentials.
5. Thử template tạo service.
6. Chạy smoke test và business journey.

### Phần E – Diễn tập recovery

1. Ghi current và candidate image/package set.
2. Mô phỏng một plugin lỗi sau upgrade.
3. Freeze rollout và xác định phạm vi ảnh hưởng.
4. Chọn rollback image, disable plugin hoặc roll-forward.
5. Xác minh database/schema có tương thích với target recovery.
6. Chạy lại journey và kiểm tra dữ liệu.
7. Ghi thời gian phục hồi và bài học.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Current release | Package set, runtime, image digest |
| Target release | Compatible package set và release notes |
| Toolchain | Node.js, Yarn, CLI |
| Plugins | Official/internal, owner, peer deps |
| Lockfile | Diff, immutable install |
| Tests | Typecheck, lint, unit, integration, build |
| Config | Schema validation và secret references |
| Database | Backup, migration, compatibility |
| Staging | Auth, Catalog, TechDocs, Scaffolder, integrations |
| Recovery | Rollback/roll-forward/disable/restore |
| Result | PASS / FAIL / INCONCLUSIVE và action item |

## 23. Tiêu chí hoàn thành

Người học hoàn thành bài khi chứng minh được:

- Phân biệt declared, resolved và runtime version.
- Giải thích vì sao Backstage cần quản lý một tập package tương thích thay vì ép mọi package cùng version.
- Inventory được core, CLI, official/internal plugin và toolchain.
- Sử dụng version workflow của Backstage CLI có review.
- Kiểm tra peer dependency và xử lý conflict có chủ đích.
- Kiểm tra Node.js, Yarn và package manager compatibility.
- Đánh giá backend system, plugin API và config migration.
- Xác định database migration, backup và backward compatibility.
- Tạo compatibility matrix có trạng thái PASS/FAIL/UNKNOWN.
- Thiết lập CI gates cho install, typecheck, test, build, config và security.
- Triển khai staging trước production và kiểm tra developer journeys.
- Phân biệt application rollback với database recovery.
- Có runbook, owner, release evidence và recovery target.
- Theo dõi dependency advisory và dependency drift.

Quản lý phiên bản Backstage là quản lý tính tương thích của toàn bộ portal, không phải chỉ cập nhật một package. Khi release line, lockfile, toolchain, plugin, config và database được kiểm tra cùng nhau, đội platform có thể nâng cấp có kiểm soát và truy vết chính xác artifact đang chạy. Một quy trình tốt luôn kết hợp version workflow, CI quality gates, staging validation, rollout có quan sát và recovery plan đã thử nghiệm.

## 24. Tài liệu tham khảo chính thức

- [Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/) — release line, `versions:bump`, Yarn plugin và hướng dẫn Upgrade Helper.
- [Backstage Upgrade Helper](https://backstage.github.io/upgrade-helper/) — đối chiếu các thay đổi cần áp dụng giữa hai release.
- [Backstage CLI Commands](https://backstage.io/docs/tooling/cli/commands/) — danh sách command của CLI theo tài liệu hiện hành.
- [Backstage v1.32.0 changelog](https://backstage.io/docs/releases/v1.32.0-changelog/) — ghi nhận việc loại bỏ command `versions:check` và hướng thay thế bằng công cụ deduplication của package manager.
