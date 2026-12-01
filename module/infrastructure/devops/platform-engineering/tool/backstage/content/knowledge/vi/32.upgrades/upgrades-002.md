# Đọc release notes, thay đổi API và hướng dẫn migration

> **Chương:** Nâng cấp  
> **Mô-đun:** DEVOPS_BACKSTAGE  
> **Phạm vi:** đọc và đánh giá release notes của Backstage cùng plugin, nhận diện thay đổi API và cấu hình, lập kế hoạch migration, kiểm chứng tương thích và triển khai nâng cấp developer portal an toàn.

## 1. Mục tiêu và bối cảnh

Backstage portal được ghép từ nhiều package: app frontend, backend, plugin, thư viện dùng chung, database và các integration tới SCM, CI/CD, Kubernetes, identity provider hoặc hệ thống nội bộ. Một bản nâng cấp có thể thay đổi API mà custom plugin đang dùng, cấu trúc cấu hình, cách đăng ký backend module, schema Catalog, Scaffolder action hoặc database migration.

Vì vậy, đọc release notes không chỉ là xem danh sách tính năng mới. Người nâng cấp cần tìm ra thay đổi nào tác động tới repository, plugin, cấu hình, dữ liệu và quy trình vận hành hiện tại; sau đó đối chiếu migration guide để xác định thứ tự chuyển đổi và bằng chứng cần kiểm tra.

Sau bài này, người học có thể:

1. Xác định chính xác phiên bản Backstage, plugin, runtime và dependency đang chạy.
2. Đọc release notes và changelog theo mức độ ảnh hưởng, thay vì chỉ đọc phần tính năng mới.
3. Nhận diện breaking change, deprecation, behavior change, security fix và migration requirement.
4. Truy vết API bị thay đổi tới các package, plugin và mã tùy biến đang sử dụng.
5. Đánh giá tương thích giữa frontend, backend, plugin, config schema và database.
6. Chuyển migration guide thành danh sách thay đổi có thứ tự, owner và cách kiểm chứng.
7. Nâng cấp theo từng bước trong branch và staging, giữ artifact và dependency lock có thể tái tạo.
8. Lập phương án rollback hoặc roll-forward dựa trên tính tương thích dữ liệu.
9. Lưu release record để người khác có thể review và tái hiện quyết định nâng cấp.

**Nguyên tắc:** không nâng cấp chỉ vì một package có phiên bản mới. Trước tiên phải hiểu release mục tiêu, thay đổi liên quan, dependency graph và điều kiện migration của portal đang vận hành.

## 2. Xác định phiên bản hiện tại và phạm vi nâng cấp

Trước khi đọc release notes, ghi lại trạng thái thực tế. Nếu không biết portal đang chạy commit, image và package nào, rất dễ so sánh nhầm release hoặc kiểm tra một source tree không khớp production.

### 2.1. Lập baseline

Thu thập:

| Thành phần | Thông tin cần ghi |
|---|---|
| Backstage source | Git commit, branch/tag và thời điểm build |
| Frontend/backend image | Image digest đang triển khai |
| Core packages | Tên package và version trong manifest/lockfile |
| Plugins | Package frontend/backend, version và custom extension |
| Runtime | Node.js, package manager và version |
| Workspace | Yarn workspace, lockfile và cấu trúc package |
| Configuration | Config source/commit, schema và secret reference |
| Database | Engine, schema/migration state và backup gần nhất |
| Integrations | SCM, CI/CD, Kubernetes, identity và endpoint |
| Custom code | Plugin nội bộ, backend module, API extension và patch riêng |
| Deployment | Helm/Kustomize/manifests, environment values và rollout strategy |

Phân biệt ba phiên bản:

- **Source version:** code và package được commit trong repository.
- **Built artifact version:** image hoặc bundle được build từ source.
- **Running version:** artifact thực tế đang chạy trong từng môi trường.

Nếu các môi trường đang chạy digest khác nhau, lập inventory riêng trước khi nâng cấp.

### 2.2. Kiểm tra package manifest và lockfile

Trong monorepo Backstage, xem các package manifest liên quan, workspace configuration và lockfile. Xác định:

- Core packages được khai báo trực tiếp ở root hay package con.
- Plugin nào có frontend package, backend package hoặc module riêng.
- Package nào là dependency trực tiếp và package nào chỉ là transitive dependency.
- Có resolutions, override hoặc patch package nào không.
- Có package nội bộ dùng API chưa public hoặc import từ đường dẫn nội bộ không.
- Lockfile có phản ánh đúng manifest hiện tại không.

Không sửa lockfile bằng tay để ép dependency resolver chọn phiên bản mong muốn. Thay đổi manifest theo hướng dẫn tương thích rồi dùng package manager tạo lockfile nhất quán.

### 2.3. Xác định release mục tiêu

Ghi rõ:

- Phiên bản hiện tại và release mục tiêu.
- Khoảng phiên bản cần đi qua nếu không thể nâng cấp trực tiếp.
- Các plugin cần nâng cùng core.
- Runtime và database được hỗ trợ.
- Mốc phát hành dự kiến.
- Môi trường thử nghiệm và người review.

Không giả định mọi package Backstage và plugin có cùng version number hoặc cùng nhịp phát hành. Đánh giá từng package theo dependency range, peer dependency, release notes và compatibility statement của phiên bản đang chọn.

## 3. Tìm và đọc đúng release notes

### 3.1. Thứ tự nguồn cần đọc

Ưu tiên tài liệu gắn trực tiếp với release/package đang dùng:

1. Release notes hoặc changelog của Backstage core.
2. Migration/upgrade guide của Backstage cho khoảng phiên bản cần nâng.
3. Changelog và release notes của từng plugin hoặc backend module đang cài.
4. API reference và migration note của package có thay đổi.
5. Security advisories hoặc thông báo hỗ trợ runtime/database liên quan.
6. Release note của công cụ tích hợp ngoài nếu API hoặc authentication của nó thay đổi.

Tài liệu trên website có thể phản ánh phiên bản mới hơn repository đang chạy. Đối chiếu ngày, tag, version và branch; không áp dụng một hướng dẫn mới cho release cũ nếu tài liệu không nói rõ tương thích.

### 3.2. Đọc changelog theo nhóm ảnh hưởng

Khi đọc mỗi mục release, phân loại:

| Nhóm thay đổi | Ý nghĩa | Việc cần làm |
|---|---|---|
| Added | API, tính năng hoặc package mới | Xác định có cần bật/cấu hình không |
| Changed | Hành vi hoặc mặc định thay đổi | So sánh với hành vi portal hiện tại |
| Deprecated | API vẫn có thể chạy nhưng được khuyến nghị thay thế | Lập kế hoạch chuyển trước khi bị loại bỏ |
| Removed | API, config hoặc behavior bị bỏ | Tìm mọi nơi đang sử dụng và migration |
| Fixed | Lỗi được sửa | Xác định workaround cũ có cần gỡ không |
| Security | Lỗ hổng hoặc hardening | Đánh giá mức độ khẩn cấp và exposure |
| Migration | Thay đổi cần thao tác trước/sau nâng cấp | Viết runbook và rollback condition |
| Breaking | Thay đổi không tương thích | Chặn nâng cấp cho tới khi có cách chuyển đổi |

Không coi mọi mục Changed là breaking; cũng không bỏ qua thay đổi mặc định chỉ vì API vẫn compile. Hành vi runtime có thể đổi dù TypeScript không báo lỗi.

### 3.3. Tạo impact record cho từng mục

Với mỗi thay đổi liên quan, ghi:

- Release/package và link nguồn.
- Mô tả ngắn gọn thay đổi.
- Loại: breaking, deprecated, behavior, security, migration hoặc optional.
- Package/plugin/custom file có thể bị ảnh hưởng.
- Cách xác minh có đang sử dụng API/config đó không.
- Thay đổi cần thực hiện.
- Test bắt buộc.
- Owner và trạng thái.

Ví dụ:

| Release note | Loại | Vùng bị ảnh hưởng | Hành động |
|---|---|---|---|
| Backend plugin registration thay đổi | API/breaking | Backend entrypoint và plugin nội bộ | Chuyển cách đăng ký theo migration guide, chạy startup test |
| Config key đổi tên hoặc schema chặt hơn | Config | app-config và deployment values | Tìm tất cả environment config, cập nhật và validate |
| Catalog processing thay đổi | Behavior/data | Entity provider và processor | Test ingest, relation, ownership và duplicate |
| Scaffolder action thay đổi input | API/behavior | Template YAML và custom action | Kiểm tra schema parameters, action output và task run |
| Plugin yêu cầu Node runtime mới | Platform | Build image và CI | Cập nhật runtime, build/test trong cùng môi trường |
| Database migration mới | Data | Database và backend startup | Backup, xác minh thứ tự và khả năng tương thích |

## 4. Nhận diện API và vùng tương thích

Một API change có thể nằm ở public package, plugin contract, cấu hình, dữ liệu hoặc hành vi giao tiếp giữa service. Tìm đúng lớp giúp tránh sửa nhầm code và bỏ sót thay đổi runtime.

### 4.1. Frontend plugin API

Kiểm tra các thay đổi liên quan:

- Cách tạo plugin, extension, route và entity page.
- API reference được import từ core/plugin packages.
- Component, hook, context và service reference.
- Cách lấy identity, token hoặc permission state.
- Cách đăng ký tab/card trong Catalog entity page.
- Router path, navigation và deep link.
- Cách render loading, error và empty state.

Tìm import của package bị thay đổi trong app và custom plugin. Nếu release note đánh dấu API deprecated, xác định thay thế được khuyến nghị và có thể chuyển theo từng plugin hay không.

### 4.2. Backend plugin API

Đây là vùng có rủi ro cao vì backend plugin thường kết nối database, auth, SCM, Catalog và dịch vụ ngoài.

Kiểm tra:

- Cách tạo và đăng ký backend plugin/module.
- Router mounting và route path.
- Dependency injection/service references.
- Lifecycle, startup và shutdown hooks.
- Database client, transaction và migration.
- Authentication/authorization middleware.
- Scheduler, task runner và background processing.
- Logger, metrics, tracing và error handling.
- Cấu hình plugin và secret access.

Nếu migration guide chuyển từ một mô hình backend cũ sang backend system mới, lập danh sách plugin đã hỗ trợ mô hình mới, plugin cần adapter và plugin chưa thể chuyển. Không chuyển tất cả trong một lần nếu mỗi plugin có thể được migration độc lập và có test xác nhận.

### 4.3. Catalog API và entity model

Đọc thay đổi về:

- Entity schema và validation.
- Entity reference, namespace, kind và relation.
- Processor, provider, location và ingestion.
- Catalog query API và pagination.
- Ownership, Group/User mapping và annotations.
- Permission check trên entity.
- Refresh, orphan cleanup và conflict resolution.

Kiểm tra các entity thực tế và fixture: Component, API, System, Resource, Group và User. Một thay đổi schema có thể khiến entity cũ không còn hợp lệ hoặc relation bị mất mà frontend vẫn tải được.

### 4.4. Scaffolder API và template contract

Kiểm tra:

- Template API version và schema.
- Parameter validation và default.
- Action ID, input/output schema và registration.
- Template filters/extensions.
- Task status, logs và cancellation.
- SCM publish action và Catalog registration.
- Permission và credential scope.

Template là nội dung có thể tồn tại trong nhiều repository, không chỉ repository Backstage. Khi action hoặc schema đổi, tìm các template được quản lý tập trung và template phân tán; lên kế hoạch migration theo mức độ sử dụng.

### 4.5. Auth, permission và identity API

Đánh giá:

- Provider config, callback URL và issuer.
- Sign-in resolver và identity claims.
- User/Group entity mapping.
- Token exchange và credential forwarding.
- Permission definitions, policy và resource rules.
- Frontend permission APIs và backend enforcement.
- Session/cookie behavior và cache.

Một nâng cấp auth có thể ảnh hưởng toàn bộ người dùng portal. Test bằng tài khoản/role khác nhau, bao gồm user thường, owner và admin; xác minh cả truy cập được phép lẫn bị từ chối.

### 4.6. TechDocs và plugin tích hợp

Kiểm tra thay đổi về:

- TechDocs builder, generator, publisher và storage.
- Metadata/annotation liên kết entity với tài liệu.
- Plugin frontend/backend registration.
- SCM/CI/CD/Kubernetes API client.
- Credential format, token scopes và TLS.
- Network egress, proxy và rate limit.

Build TechDocs thành công không tự chứng minh portal đọc được artifact đã publish. Test cả build, publish và đọc từ Backstage.

## 5. Phân biệt breaking change, deprecation và behavior change

### 5.1. Breaking change

Một thay đổi là breaking nếu code/config/dữ liệu hiện tại không còn hoạt động đúng mà không có sửa đổi. Ví dụ:

- Xóa export hoặc đổi signature của API đang được custom plugin sử dụng.
- Thay schema bắt buộc khiến config cũ không validate.
- Đổi route hoặc response shape mà frontend consumer đang dựa vào.
- Bỏ một backend extension hoặc action đang được sử dụng.
- Thay database schema theo cách binary cũ không thể đọc.

Cách xử lý: tìm toàn bộ consumer, chuyển đổi, test tương thích và không triển khai cho tới khi các dependency bắt buộc đã sẵn sàng.

### 5.2. Deprecation

Deprecated API thường vẫn còn trong một khoảng thời gian nhưng có thể bị loại bỏ sau này.

- Xác định phiên bản đánh dấu deprecated.
- Ghi API thay thế và release dự kiến bị loại bỏ nếu tài liệu nêu.
- Tìm usage trong app/plugin.
- Chuyển đổi và thêm test để không tái sử dụng API cũ.
- Theo dõi warning sau nâng cấp.

Không nên bỏ qua warning vì nó có thể trở thành blocker ở release tiếp theo.

### 5.3. Behavior change

Behavior change có thể không gây lỗi compile:

- Default config đổi.
- Retry/timeout thay đổi.
- Entity refresh hoặc processing semantics thay đổi.
- Permission được kiểm tra ở một điểm khác.
- Cách xử lý empty/null/undefined thay đổi.
- Sorting, pagination hoặc caching thay đổi.
- Scheduler chạy theo lifecycle khác.

Test behavior bằng dữ liệu đại diện và so sánh trước/sau. Đừng dựa riêng vào TypeScript compile hoặc unit test của code tùy chỉnh.

### 5.4. Security change

Security fix có thể yêu cầu cấu hình mới hoặc thay đổi quyền. Xác định:

- Phiên bản bị ảnh hưởng và phiên bản đã vá.
- Điều kiện exposure của portal.
- Có cần rotate credential hoặc revoke token không.
- Có log/audit cần kiểm tra không.
- Bản vá có breaking behavior hay không.
- Thời hạn triển khai theo chính sách security.

Nếu rủi ro đang bị khai thác, xử lý theo quy trình incident/security thay vì chờ lịch nâng cấp thông thường.

## 6. Đối chiếu release note với repository

Đọc release notes chỉ tạo ra danh sách nghi vấn. Cần tìm xem portal có thực sự sử dụng API/config bị thay đổi không.

### 6.1. Tìm package và symbol

Trong repository, có thể dùng ripgrep để tìm tên package, API hoặc config key đã được nêu trong changelog:

~~~bash
rg -n "package-or-symbol-name" packages plugins app-config*.yaml
rg -n "deprecated-config-key" .
rg -n "oldActionId|oldApiName" --glob "*.ts" --glob "*.tsx" --glob "*.yaml"
~~~

Thay các placeholder bằng tên package, symbol và config key thật từ release notes. Loại trừ build output, generated files và dependency folders nếu chúng làm nhiễu kết quả.

Tìm cả:

- Import trực tiếp.
- Re-export qua package nội bộ.
- Wrapper/helper che giấu API cũ.
- Config ở mọi môi trường.
- Template và catalog descriptor trong repository khác.
- CI workflow, Helm values và deployment manifest.

### 6.2. Kiểm tra dependency graph

Xác định dependency trực tiếp, peer dependency và transitive dependency. Nếu plugin A yêu cầu khoảng phiên bản core khác với plugin B, không nâng từng package độc lập theo số version mới nhất.

Ghi lại:

- Package gây xung đột.
- Constraint hiện tại và constraint yêu cầu.
- Package nào cần nâng cùng.
- Có plugin nào chưa hỗ trợ release mục tiêu.
- Có patch/fork nội bộ cần cập nhật.
- Có thể chia thành các bước nâng cấp tương thích hay không.

### 6.3. Phân biệt API public và implementation detail

Ưu tiên public exports và API reference. Import từ internal path hoặc dựa vào implementation detail có thể bị phá vỡ mà không có cam kết tương thích như public API.

Nếu custom plugin đang import đường dẫn nội bộ:

1. Xác định lý do trước đây phải dùng internal API.
2. Tìm public API tương đương.
3. Kiểm tra migration guide.
4. Tạo adapter để cô lập dependency nếu chưa thể chuyển ngay.
5. Viết test contract cho adapter.
6. Ghi rủi ro và kế hoạch loại bỏ.

## 7. Đọc migration guide và chuyển thành kế hoạch thực thi

Migration guide là hướng dẫn thao tác cho một đường nâng cấp cụ thể. Đọc theo thứ tự và không bỏ qua precondition.

### 7.1. Kiểm tra điều kiện tiên quyết

Trước khi chạy bất kỳ migration nào, xác định:

- Phiên bản nguồn được hỗ trợ.
- Phiên bản đích và các phiên bản trung gian cần đi qua.
- Node.js và package manager yêu cầu.
- Database engine/version và quyền migration.
- Plugin cần nâng trước hoặc sau core.
- Config key bắt buộc mới.
- Có codemod hoặc script hỗ trợ không.
- Migration có thay đổi dữ liệu hay chỉ thay đổi code.
- Có downtime hoặc rolling compatibility requirement.
- Có bước không thể đảo ngược không.

Nếu migration guide không nói rõ một điều kiện quan trọng, kiểm tra tài liệu của package liên quan hoặc tạo thử nghiệm trên staging; không tự suy diễn.

### 7.2. Tách migration thành các work item

Mỗi mục migration nên có:

| Trường | Ví dụ nội dung |
|---|---|
| ID | MIG-01 |
| Source | Release note/migration guide và version |
| Scope | package, plugin, config, database hoặc template |
| Current state | code/config/data hiện tại |
| Target state | trạng thái sau migration |
| Action | thay đổi cụ thể |
| Dependency | việc cần hoàn tất trước |
| Owner | người phụ trách |
| Verification | test chứng minh đạt |
| Rollback | cách quay lại hoặc điều kiện roll-forward |
| Status | pending/in progress/done/blocked |

Không gom “upgrade Backstage” thành một task lớn không có tiêu chí nghiệm thu.

### 7.3. Sắp xếp theo dependency

Một thứ tự thường dùng, cần điều chỉnh theo migration guide cụ thể:

1. Chuẩn bị branch, backup và baseline.
2. Cập nhật runtime/toolchain nếu release yêu cầu.
3. Cập nhật core packages và dependency resolution.
4. Chuyển API/config đã deprecated hoặc breaking.
5. Cập nhật plugin frontend/backend và custom extension.
6. Cập nhật Catalog provider, Scaffolder template/action và TechDocs integration.
7. Thực hiện database migration theo thứ tự của plugin.
8. Build artifact và kiểm tra trên staging.
9. Rollout và kiểm tra chức năng.
10. Mở rộng rollout khi các gate đạt.

Nếu migration guide quy định thứ tự khác, thứ tự của guide được ưu tiên. Không tự ý chạy database migration trước khi xác định binary tương thích.

## 8. Thực hiện nâng cấp dependency và code

### 8.1. Chuẩn bị branch nâng cấp

- Tạo branch riêng từ commit đã biết tốt.
- Lưu baseline package manifest và lockfile.
- Ghi release target và danh sách package.
- Tách thay đổi formatting/refactor không liên quan khỏi migration.
- Giữ một thay đổi logic trong mỗi commit khi có thể.
- Yêu cầu review từ owner của custom plugin và platform.

### 8.2. Cập nhật package

Dùng đúng package manager được repository chỉ định. Trong một số Backstage workspace dùng Yarn và Backstage CLI có thể cung cấp lệnh hỗ trợ bump version; kiểm tra backstage-cli và hướng dẫn của release mục tiêu trước khi chạy.

Ví dụ minh họa cho workspace Yarn:

~~~bash
yarn backstage-cli versions:bump
yarn install
~~~

Lệnh bump có thể thay đổi package manifest/lockfile theo khả năng của CLI và phiên bản đang cài. Review toàn bộ diff, đặc biệt package plugin, peer dependency, resolution và lockfile. Không coi việc lệnh chạy thành công là bằng chứng tất cả plugin tương thích.

Nếu migration guide chỉ định package version hoặc thứ tự cụ thể, làm theo hướng dẫn đó và cập nhật từng nhóm package có liên quan.

### 8.3. Cập nhật custom plugin

Với mỗi plugin nội bộ:

1. Tìm API bị deprecated/removed.
2. Chuyển import sang public API được hỗ trợ.
3. Cập nhật signature, dependency injection hoặc route.
4. Cập nhật config schema và validation.
5. Kiểm tra auth/permission và error handling.
6. Cập nhật test, mock và fixture.
7. Build package độc lập nếu workspace hỗ trợ.
8. Kiểm tra plugin khi tích hợp trong app thật.

Giữ adapter ở ranh giới giữa custom plugin và API có khả năng thay đổi. Điều này giúp migration sau này tập trung ở một nơi.

### 8.4. Cập nhật cấu hình

Đối chiếu config schema trước/sau:

- Key bị đổi tên hoặc xóa.
- Key mới bắt buộc.
- Kiểu dữ liệu đổi.
- Default value thay đổi.
- Secret reference hoặc credential format thay đổi.
- URL, callback và endpoint mới.
- Cấu hình theo environment bị thiếu.
- Config schema của custom plugin.

Không đưa secret value vào file cấu hình version control. Sau khi đổi key, tìm và cập nhật mọi môi trường, Helm values, deployment manifests, CI variable mapping và secret manager reference.

## 9. Migration database và dữ liệu

### 9.1. Xác định migration thuộc plugin nào

Backstage backend có thể gồm nhiều plugin dùng database hoặc schema riêng. Đọc migration note của từng plugin:

- Migration được chạy tự động khi backend khởi động hay cần lệnh riêng?
- Có yêu cầu quyền DDL không?
- Có lock hoặc thời gian downtime không?
- Migration có chạy lại an toàn không?
- Có thay đổi dữ liệu lớn hoặc cần backfill không?
- Binary cũ có thể chạy với schema mới không?
- Có migration down/rollback được hỗ trợ không?

Không giả định một migration tool chung có thể rollback mọi plugin database.

### 9.2. Backup và rehearsal

Trước khi chạy migration:

1. Ghi database version/schema state.
2. Tạo backup nhất quán.
3. Xác minh backup có thể restore.
4. Restore vào database staging tách biệt.
5. Chạy migration trên bản restore.
6. Kiểm tra row count, constraints, indexes và plugin query.
7. Đo thời gian migration và lock impact.
8. Thử chạy binary mục tiêu.
9. Nếu có thể, thử compatibility của binary cũ với schema mới.
10. Ghi thời gian và kết quả.

Backup chưa được kiểm tra restore không phải bằng chứng phục hồi đầy đủ.

### 9.3. Expand-migrate-contract

Với thay đổi schema cần chạy nhiều phiên bản song song, cân nhắc mô hình:

1. **Expand:** thêm field/table/index tương thích với code hiện tại.
2. **Deploy compatible code:** code mới có thể đọc/ghi schema cũ và mới theo kế hoạch.
3. **Migrate/backfill:** chuyển dữ liệu theo batch có checkpoint.
4. **Switch:** chuyển read/write sang cấu trúc mới.
5. **Observe:** đối soát dữ liệu và theo dõi lỗi.
6. **Contract:** xóa field/cấu trúc cũ khi rollback window kết thúc.

Không phải migration nào cũng có thể dùng mô hình này. Nếu có destructive migration, xác định rõ downtime, data restore hoặc roll-forward strategy.

### 9.4. Kiểm tra dữ liệu sau migration

- Database migration history đúng.
- Schema và index tồn tại.
- Catalog entities và relations không bị mất.
- Scaffolder task history/queue không bị lỗi.
- Plugin settings và integration state đọc/ghi được.
- Không có duplicate hoặc orphan record ngoài dự kiến.
- Query latency và connection pool trong ngưỡng.
- Background jobs không chạy lặp hoặc bỏ sót.

## 10. Kiểm thử trước khi rollout

### 10.1. Test theo lớp

| Lớp kiểm thử | Điều cần xác minh |
|---|---|
| Static/typecheck | API usage và kiểu dữ liệu tương thích |
| Unit | Logic custom plugin và adapter |
| Component | Router, service, lifecycle và config |
| Contract | API request/response, action input/output |
| Integration | Database, SCM, identity, search, TechDocs |
| Catalog | Ingestion, entity refs, owner và relations |
| Scaffolder | Template, action và task execution |
| Auth/permission | User/Group, allow/deny và resource access |
| E2E | Luồng người dùng từ UI tới backend và hệ thống ngoài |
| Migration | Schema/data trước và sau |
| Resilience | Startup, retry, timeout và dependency failure |

### 10.2. Chạy kiểm tra repository

Các lệnh dưới đây là ví dụ; sử dụng scripts thực tế của repository:

~~~bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:all
~~~

Nếu repository không khai báo một script, dùng script/package command tương ứng. Không bỏ qua lỗi typecheck hoặc test vì một plugin chưa tương thích; ghi rõ blocker và xử lý trước khi tiếp tục.

### 10.3. Kiểm tra config và startup

- Validate tất cả config environment.
- Khởi động backend với database staging đã migrate.
- Xác minh plugin/module được đăng ký.
- Kiểm tra log startup, warning và deprecation.
- Xác minh health endpoint theo cấu hình.
- Gọi API read-only cho Catalog, Search và plugin tích hợp.
- Kiểm tra frontend load và route không lỗi.

### 10.4. Test chức năng theo module

**Software Catalog**

- Ingest entity mới.
- Cập nhật metadata owner/lifecycle.
- Kiểm tra relation, location và refresh.
- Xác minh entity không trùng hoặc orphan.

**Software Templates / Scaffolder**

- Render template.
- Validate parameter.
- Chạy task trong SCM sandbox.
- Kiểm tra action input/output và quyền publish.
- Xác minh entity được đăng ký sau khi tạo repository.

**TechDocs**

- Build tài liệu từ repository.
- Publish artifact.
- Mở tài liệu từ entity page.
- Kiểm tra link và quyền đọc.

**Plugin và integration DevOps**

- Load frontend page và backend API.
- Xác minh SCM/CI/CD/Kubernetes connectivity.
- Kiểm tra token scope và permission.
- Kiểm tra timeout/rate limit và error handling.

**Identity và governance**

- Đăng nhập bằng user thường và owner.
- Xác minh User/Group resolver.
- Kiểm tra permission allow/deny.
- Xác minh audit log và secret không bị lộ.

## 11. Rollout theo môi trường và kiểm soát rủi ro

### 11.1. Promote theo từng môi trường

Một luồng tham khảo:

~~~text
Upgrade branch
     |
     v
Dependency + API migration
     |
     v
Build / unit / contract tests
     |
     v
Staging database restore + migration
     |
     v
Staging deployment
     |
     v
Catalog / Auth / Scaffolder / TechDocs / Plugin E2E
     |
     v
Approval + release record
     |
     v
Production rollout
     |
     v
Post-release verification
~~~

Không promote chỉ vì image đã build thành công. Staging cần dùng cấu hình và dependency đủ tương đồng với production để kiểm tra migration.

### 11.2. Chọn rollout strategy

- **Rolling Update:** phù hợp khi các replica và schema có thể tương thích trong thời gian chạy song song; cần kiểm tra readiness, capacity và mixed-version behavior.
- **Blue-Green:** phù hợp khi cần kiểm tra phiên bản mới độc lập trước cutover; cần đánh giá database/shared state và route-back.
- **Canary:** phù hợp khi có cách tách traffic hoặc cohort và có metric đủ tin cậy; cần xác định minimum sample và promotion gate.
- **Recreate:** có thể đơn giản hơn khi không hỗ trợ chạy song song, nhưng phải chấp nhận downtime và kiểm tra startup/recovery.

Backstage portal có thể gồm frontend/backend và worker/background tasks; lựa chọn rollout phải xét tất cả thành phần, không chỉ Deployment backend.

### 11.3. Promotion gate

Trước khi chuyển sang bước tiếp theo, kiểm tra:

- Build từ commit và lockfile đã review.
- Artifact digest được ghi.
- Config validation và secret references đạt.
- Database migration đạt và dữ liệu được đối soát.
- Plugin startup và health đạt.
- Catalog, auth, Scaffolder, TechDocs và integration smoke test đạt.
- Error rate/latency/resource không vượt ngưỡng.
- Không có security blocker chưa xử lý.
- Rollback/roll-forward path được xác nhận.
- Owner và approver đã review evidence.

Nếu thiếu telemetry hoặc không có đủ mẫu, giữ rollout ở trạng thái HOLD/INCONCLUSIVE; không coi thiếu dữ liệu là PASS.

## 12. Rollback, roll-forward và tương thích

### 12.1. Khi rollback có thể an toàn

Rollback binary/config về phiên bản đã biết tốt khi:

- Schema mới vẫn tương thích với binary cũ.
- Migration không xóa hoặc đổi dữ liệu theo cách không thể đọc lại.
- Config/secret cũ vẫn còn hiệu lực.
- Plugin và background task đang chạy có thể xử lý an toàn.
- Artifact digest cũ được lưu.
- Việc quay lại không gây mất dữ liệu mới.

Sau rollback, chạy lại smoke test và xác minh đúng image/config/route đã phục hồi.

### 12.2. Khi cần roll-forward

Roll-forward có thể an toàn hơn khi:

- Database migration không có đường rollback được hỗ trợ.
- Binary cũ không tương thích với schema mới.
- Event hoặc record đã được ghi theo format mới.
- Có side effect không thể đảo ngược bằng cách đổi image.
- Một API hoặc integration ngoài đã thay đổi trạng thái.

Dừng promotion, giới hạn chức năng lỗi, giữ evidence và triển khai forward fix đã kiểm thử. Nếu cần restore database, đánh giá RPO và các thay đổi hợp lệ sau backup trước khi thực hiện.

### 12.3. Không đồng nhất rollback app với rollback toàn hệ thống

Một release Backstage có thể thay đổi đồng thời:

- Container image.
- Config và secret reference.
- Plugin packages.
- Database schema/data.
- Catalog source và template.
- External integration permissions.
- TechDocs artifact hoặc publisher configuration.

Rollback image không tự khôi phục tất cả thành phần này. Release plan cần ghi rõ phần nào có thể revert, phần nào cần compensation/roll-forward và ai phê duyệt.

## 13. Ví dụ đọc release notes thành migration plan

Giả sử portal đang dùng một plugin Catalog custom, một template tạo service và TechDocs publisher. Release mục tiêu thông báo:

1. Một backend API cũ được đánh dấu deprecated.
2. Cấu hình một plugin thay đổi key.
3. Một plugin cần runtime mới.
4. Một database migration bổ sung index.
5. Scaffolder action thay đổi schema output.

Đội nâng cấp thực hiện:

| Bước | Việc cần làm | Bằng chứng |
|---|---|---|
| 1 | Xác định backend package và custom code dùng API deprecated | Search result/code references |
| 2 | Tìm config key cũ trong mọi environment | Config diff và validation |
| 3 | Kiểm tra Node/package manager của CI và image | Runtime matrix |
| 4 | Rehearse database migration trên database restore | Migration log và query checks |
| 5 | Tìm template gọi action cũ | Template inventory |
| 6 | Cập nhật action schema và template consumer | Contract test/task run |
| 7 | Build artifact mới và deploy staging | Image digest, rollout record |
| 8 | Chạy Catalog, Scaffolder, TechDocs và auth E2E | Test report |
| 9 | Review compatibility và rollback plan | Approval record |
| 10 | Promote theo rollout gate | Metrics và release decision |

Điểm quan trọng là mỗi dòng release note được nối với một vùng code/config/data, một hành động và một phép xác minh. Không để ghi chú “đã đọc release notes” trở thành bằng chứng duy nhất.

## 14. Bài thực hành: chuẩn bị một đợt nâng cấp Backstage

**Bối cảnh:** tổ chức vận hành portal gồm Software Catalog, Software Templates, TechDocs và ba plugin nội bộ. Nhóm Platform muốn nâng core và plugin lên một release đã được chọn. Một plugin dùng API deprecated, một template gọi custom action và backend có database riêng.

### Nhiệm vụ

1. Ghi baseline source commit, image digest, core/plugin versions, Node và package manager.
2. Chọn release mục tiêu và thu thập release notes/changelog/migration guide tương ứng.
3. Phân loại ít nhất 10 thay đổi thành breaking, deprecated, behavior, security, migration hoặc optional.
4. Tìm các package, symbol, config key và template bị ảnh hưởng.
5. Lập dependency graph và chỉ ra package/plugin có xung đột.
6. Viết migration work item có owner, precondition, action, verification và rollback condition.
7. Chuyển một API deprecated trong custom plugin bằng public API được hỗ trợ.
8. Cập nhật config key và validate tất cả environment values.
9. Chuyển custom Scaffolder action và template theo schema mới.
10. Restore database vào staging, chạy migration và đối soát dữ liệu.
11. Build/test artifact từ cùng commit và lockfile.
12. Chạy smoke test Catalog, Auth, Scaffolder, TechDocs và plugin.
13. Diễn tập rollback image/config nếu schema cho phép.
14. Xác định trường hợp cần roll-forward nếu migration không thể đảo ngược.
15. Viết release record và đề xuất quyết định promote/hold.

### Mẫu impact record

| Trường | Giá trị |
|---|---|
| Release/package | |
| Source version → target version | |
| Change category | |
| API/config/data affected | |
| Repository references | |
| Migration action | |
| Precondition | |
| Test/verification | |
| Rollback/roll-forward condition | |
| Owner | |
| Status | |

### Câu hỏi tự đánh giá

1. Vì sao cần đọc changelog của plugin ngoài release notes của core?  
   *Vì plugin có release cadence, API, peer dependency và migration riêng.*

2. TypeScript compile thành công có chứng minh behavior không đổi không?  
   *Không. Default config, retry, permission, pagination hoặc lifecycle có thể thay đổi mà code vẫn compile.*

3. Vì sao cần tìm config key trong mọi environment?  
   *Một môi trường có thể giữ key cũ và chỉ lỗi khi deploy, dù local/staging đã được cập nhật.*

4. Vì sao database migration cần rehearsal trên bản restore?  
   *Để xác định thời gian, lock impact, data integrity và khả năng phục hồi trước khi tác động dữ liệu thật.*

5. Khi nào không nên rollback image?  
   *Khi binary cũ không tương thích với schema hoặc dữ liệu mới và rollback có thể gây lỗi/mất dữ liệu.*

6. Bằng chứng nào đủ để promote release?  
   *Build/test, migration, smoke test, permission, integration, metrics và recovery plan đều đạt theo gate đã định nghĩa.*

## 15. Checklist nghiệm thu nâng cấp

**Release notes và phạm vi**

- [ ] Đã ghi current version và target version.
- [ ] Đã đọc release notes của core và các plugin liên quan.
- [ ] Đã đọc migration guide đúng khoảng phiên bản.
- [ ] Breaking, deprecated, behavior, security và migration changes đã được phân loại.
- [ ] Runtime, package manager và database requirement đã được xác minh.

**API và dependency**

- [ ] Đã tìm usage của API/config bị thay đổi.
- [ ] Đã kiểm tra public API và loại bỏ internal import khi có thể.
- [ ] Frontend/backend plugin tương thích.
- [ ] Catalog, Scaffolder, Auth, TechDocs và integration đã được kiểm tra.
- [ ] Manifest và lockfile nhất quán, dependency conflict đã được xử lý.

**Migration và dữ liệu**

- [ ] Config schema đã validate ở mọi môi trường.
- [ ] Database backup đã được kiểm tra restore.
- [ ] Migration đã rehearsal trên staging.
- [ ] Data integrity và plugin query đã được đối soát.
- [ ] Mixed-version compatibility đã được đánh giá.
- [ ] Rollback/roll-forward condition được ghi rõ.

**Release và vận hành**

- [ ] Artifact được build từ commit/lockfile đã review.
- [ ] Unit, contract, integration và E2E test đạt.
- [ ] Staging smoke test đủ các chức năng chính.
- [ ] Promotion gate có metric và owner.
- [ ] Có release record, approver và kế hoạch theo dõi sau deploy.

**Kết quả mong đợi:** đội Platform có thể giải thích mỗi thay đổi trong release notes tác động tới package, plugin, config hoặc dữ liệu nào; có migration work item và test chứng minh đã chuyển đổi; và có quyết định nâng cấp/rollback dựa trên tính tương thích thực tế. Việc đọc release notes, API changes và migration guide trở thành một quy trình có thể review, lặp lại và audit, giúp developer portal duy trì Software Catalog, Software Templates, TechDocs, plugin, identity và tích hợp DevOps ổn định qua các lần nâng cấp.
