# Thông báo thời hạn ngừng hỗ trợ và cung cấp đường nâng cấp

Trong Internal Developer Platform (IDP), template, runtime profile, API, module Terraform, base image, cluster version và shared service đều có vòng đời. Chúng được tạo ra để giúp developer tự phục vụ, nhưng theo thời gian có thể cần thay thế vì hết hỗ trợ từ nhà cung cấp, có lỗ hổng bảo mật, không còn phù hợp với kiến trúc, tạo chi phí vận hành cao hoặc cản trở khả năng phát triển của platform. Khi một thành phần sắp ngừng hỗ trợ, platform team phải cho các team đang sử dụng biết điều gì sẽ thay đổi, khi nào thay đổi có hiệu lực và họ cần làm gì để tiếp tục vận hành an toàn.

Thông báo deprecation chỉ có giá trị khi đi cùng một đường nâng cấp khả thi. Một thông báo nói rằng phiên bản cũ sẽ bị loại bỏ nhưng không chỉ ra consumer bị ảnh hưởng, phiên bản thay thế, điều kiện tương thích, hướng dẫn migration, cách kiểm chứng và nơi nhận hỗ trợ sẽ đẩy chi phí thay đổi sang từng team. Ngược lại, một migration path rõ ràng giúp team lập kế hoạch, thử nghiệm, chuyển đổi và hoàn tất trước hạn.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, năng lực versioning và evolution cần được quản lý như một phần của sản phẩm nền tảng. Service catalog và inventory xác định ai đang dùng phiên bản nào; policy xác định thời điểm và điều kiện hỗ trợ; portal truyền thông và theo dõi tiến độ; automation cung cấp công cụ nâng cấp; owner chịu trách nhiệm về compatibility, tài liệu và hỗ trợ. Mục tiêu là thay đổi có dự báo, có bằng chứng và có thể hoàn tất mà không gây gián đoạn bất ngờ cho các service phụ thuộc.

## 1. Phân biệt deprecation, end-of-support và retirement

Các thuật ngữ vòng đời cần có ý nghĩa thống nhất. Nếu tổ chức dùng “deprecated”, “sunset” và “end-of-life” thay thế cho nhau, consumer sẽ không biết phiên bản cũ còn được phép chạy hay khi nào bị chặn.

| Trạng thái | Ý nghĩa | Hành vi thông thường |
|---|---|---|
| Active / Current | Phiên bản hiện hành được khuyến nghị | Có hỗ trợ đầy đủ và nhận cải tiến |
| Supported | Vẫn được hỗ trợ nhưng có thể không còn là lựa chọn mặc định | Nhận hỗ trợ và bản vá theo chính sách |
| Deprecated | Đã công bố kế hoạch thay thế và ngừng nhận consumer mới | Consumer hiện hữu có thời gian chuyển đổi |
| Maintenance-only | Chỉ nhận bản vá hoặc hỗ trợ giới hạn | Không thêm tính năng mới; có thể yêu cầu nâng cấp cho lỗi lớn |
| End-of-support (EOS) | Hết hỗ trợ tiêu chuẩn | Không còn cam kết hỗ trợ hoặc bản vá thông thường |
| Retired / Removed | Thành phần bị loại khỏi platform hoặc không còn hoạt động | Provisioning, endpoint hoặc runtime path bị tắt theo kế hoạch |

**Deprecation không đồng nghĩa với việc tắt ngay.** Đây là thông báo rằng một thành phần sẽ được thay thế và consumer cần chuẩn bị. End-of-support là mốc kết thúc cam kết hỗ trợ. Retirement là hành động kết thúc khả năng sử dụng hoặc loại bỏ thành phần. Một số hệ thống có thể dùng thêm thuật ngữ sunset cho mốc ngừng một API hoặc endpoint; cần định nghĩa rõ trong chính sách của tổ chức.

### 1.1. Các loại vòng đời cần quản lý

IDP có thể công bố deprecation cho:
- API version, endpoint hoặc event schema.
- Project template, golden path và scaffolding action.
- Base container image, runtime profile hoặc language toolchain.
- Kubernetes version, cluster profile hoặc node image.
- Terraform module, provider version và infrastructure blueprint.
- Shared service, database engine hoặc message broker.
- CI/CD action, reusable workflow hoặc deployment interface.
- Secret format, identity integration hoặc authentication flow.
- Observability agent, telemetry schema và logging pipeline.
- Portal feature, self-service API hoặc internal CLI.

Mỗi loại có cách nâng cấp khác nhau. Một template thường có thể được cập nhật trong source repository; một database engine cần migration dữ liệu; một API version có thể yêu cầu consumer thay đổi contract; một runtime profile có thể yêu cầu rebuild và redeploy workload.

### 1.2. Không nhầm deprecation với version upgrade thông thường

Một bản minor upgrade tương thích có thể chỉ cần cập nhật dependency theo quy trình bình thường. Deprecation là một quyết định vòng đời có tác động đến consumer: một phiên bản hoặc capability sẽ mất một phần hỗ trợ hoặc bị loại bỏ tại mốc đã công bố. Thông báo cần chỉ rõ đây là bản cập nhật tự nguyện, khuyến nghị nâng cấp hay thay đổi bắt buộc.

## 2. Mục tiêu của chính sách thông báo

Một chính sách deprecation tốt cần đạt các mục tiêu:

1. **Dự báo được:** consumer biết trước mốc ngừng hỗ trợ và mốc retirement.
2. **Có người chịu trách nhiệm:** mỗi thành phần có lifecycle owner và migration contact.
3. **Xác định đúng người bị ảnh hưởng:** thông báo tới service/team thực sự đang dùng phiên bản cũ.
4. **Có đường nâng cấp:** cung cấp target version, prerequisite, migration guide và công cụ.
5. **Có thể kiểm chứng:** định nghĩa điều kiện hoàn tất và evidence.
6. **Có thời gian hợp lý:** thời hạn phù hợp với độ phức tạp và mức độ rủi ro.
7. **Có cơ chế ngoại lệ:** team có lý do hợp lệ được xin gia hạn có kiểm soát.
8. **Không tạo quyền tồn dư:** sau retirement, quyền và resource cũ được thu hồi an toàn.
9. **Đo được tiến độ:** platform biết consumer nào đã nâng cấp, đang blocked hay chưa phản hồi.
10. **Bảo vệ production:** thay đổi được rollout và kiểm soát theo risk, dependency và recovery plan.

Deprecation không chỉ là công việc truyền thông. Nó là workflow quản trị thay đổi có trạng thái, owner, deadline, dependency và audit.

## 3. Xác định phạm vi và consumer bị ảnh hưởng

Trước khi công bố, platform owner cần biết chính xác thành phần nào sẽ thay đổi và ai đang sử dụng nó. Một thông báo gửi tới tất cả developer nhưng không có danh sách affected service sẽ khó chuyển thành hành động.

### 3.1. Nguồn inventory

Có thể kết hợp:
- Service catalog: service owner, team, environment và dependency.
- Deployment inventory: image digest, runtime, cluster version và release metadata.
- API gateway telemetry: endpoint/version được gọi và consumer identity.
- Package registry: module, library, artifact và version đang được dùng.
- Git repository metadata: template source, workflow action và dependency declaration.
- Cloud/Kubernetes inventory: resource profile, annotation và label.
- CI/CD telemetry: pipeline step, action version và build toolchain.
- Support/incident records: consumer có exception hoặc compatibility issue.
- Billing/resource inventory: resource còn tồn tại nhưng không có traffic.

Không một nguồn nào luôn đầy đủ. Service catalog mô tả ownership và quan hệ mong muốn; telemetry phản ánh mức sử dụng thực tế; deployment inventory cho biết phiên bản đang chạy. Cần hợp nhất chúng theo stable service/resource identity.

### 3.2. Xác định consumer trực tiếp và gián tiếp

Consumer trực tiếp gọi API hoặc khai báo version. Consumer gián tiếp phụ thuộc thông qua shared service, template, base image hoặc một service khác. Ví dụ, service A không gọi API cũ trực tiếp nhưng dùng SDK được build từ API client cũ; hoặc workload dùng base image cũ thông qua template do team khác duy trì.

Dependency graph cần biểu diễn:
- Thành phần bị deprecate.
- Consumer trực tiếp.
- Consumer bắc cầu.
- Shared dependency.
- Environment và criticality.
- Owner và escalation contact.
- Phiên bản hiện tại và target version.
- Trạng thái migration.

### 3.3. Phân loại mức ảnh hưởng

| Mức ảnh hưởng | Ví dụ | Cách xử lý |
|---|---|---|
| Thấp | Tool chỉ dùng trong sandbox, không còn consumer active | Thông báo và retire sau thời gian ngắn theo policy |
| Trung bình | Template được nhiều service dev/staging sử dụng | Hướng dẫn nâng cấp, clinic và deadline rõ |
| Cao | Runtime production hoặc API có nhiều consumer | Notice dài hơn, migration tooling, staged rollout và tracking |
| Rất cao | Database engine, identity flow hoặc control plane trọng yếu | Kế hoạch theo từng consumer, rehearsal, rollback và executive escalation nếu cần |

Không đánh giá mức ảnh hưởng chỉ dựa trên số lượng consumer. Một consumer duy nhất có thể là service trọng yếu hoặc xử lý dữ liệu nhạy cảm.

## 4. Lifecycle record cho một thông báo deprecation

Mỗi deprecation nên có một record có cấu trúc trong hệ thống quản lý platform. Record giúp portal, policy engine, notification workflow và dashboard dùng chung dữ liệu.

Các trường nên có:

| Trường | Mục đích |
|---|---|
| Deprecation ID | ID duy nhất của thông báo |
| Component ID | Thành phần hoặc capability bị ảnh hưởng |
| Component type | API, template, runtime, module, service... |
| Current version/range | Phiên bản bị deprecate |
| Replacement | Phiên bản hoặc capability thay thế |
| Lifecycle owner | Team/người chịu trách nhiệm |
| Announcement date | Ngày công bố |
| Deprecation effective date | Ngày bắt đầu trạng thái deprecated |
| End-of-support date | Ngày kết thúc hỗ trợ |
| Retirement date | Ngày ngừng hoạt động hoặc xóa |
| Affected consumers | Danh sách service/team/resource |
| Migration guide | Tài liệu và bước nâng cấp |
| Automation/tool | CLI, PR bot, migration job hoặc script |
| Compatibility notes | Breaking change và prerequisite |
| Support channel | Kênh tiếp nhận câu hỏi |
| Exception policy | Điều kiện và quy trình gia hạn |
| Status | Draft, Announced, Migrating, Completed... |

Ngày tháng nên dùng ISO 8601 và ghi rõ timezone, thường chuẩn hóa theo UTC trong record. Portal có thể hiển thị theo múi giờ người dùng nhưng phải giữ cùng một thời điểm tuyệt đối.

### 4.1. Ví dụ lifecycle record

~~~yaml
apiVersion: platform.example.internal/v1
kind: DeprecationNotice
metadata:
  id: runtime-profile-v1-retirement
  owner: platform-runtime
spec:
  component:
    id: runtime-profile
    type: runtime-profile
    deprecatedVersions:
      - "1.x"
    replacement:
      version: "2.x"
      profile: hardened-runtime-v2
  dates:
    announcedAt: "2026-12-01T00:00:00Z"
    deprecatedAt: "2027-01-15T00:00:00Z"
    endOfSupportAt: "2027-04-30T23:59:59Z"
    retirementAt: "2027-06-30T23:59:59Z"
  migration:
    guide: "docs/platform/runtime-profile-v2-migration.md"
    automation: "runtime-upgrade-assistant"
    compatibilityCheck: "runtime-profile-v2-check"
  audience:
    environments:
      - staging
      - production
  exception:
    maxExtensionDays: 60
    approver:
      - platform-runtime-owner
      - service-owner
~~~

Đây là ví dụ minh họa. Tổ chức cần định nghĩa schema, lifecycle transition, date semantics và nguồn lưu trữ có thẩm quyền.

## 5. Thiết kế timeline và thời gian thông báo

Thời gian thông báo cần phản ánh độ phức tạp thực tế của migration. Thay một version trong file cấu hình có thể mất vài giờ; chuyển database hoặc identity provider có thể cần nhiều sprint.

### 5.1. Các mốc cần phân biệt

- **Announcement date:** ngày công bố kế hoạch.
- **Deprecation date:** ngày phiên bản cũ không còn được khuyến nghị hoặc không nhận consumer mới.
- **Feature freeze date:** ngày dừng thêm tính năng vào phiên bản cũ, nếu có.
- **End-of-support date:** ngày kết thúc hỗ trợ tiêu chuẩn.
- **Enforcement date:** ngày bắt đầu chặn một số thao tác như tạo mới hoặc deploy mới.
- **Retirement date:** ngày endpoint, runtime hoặc resource cũ bị tắt.
- **Exception expiry:** ngày kết thúc gia hạn của từng consumer.

Không nhất thiết phải có tất cả các mốc cho mọi thành phần. Nếu dùng một ngày duy nhất, cần nêu rõ ngày đó có ý nghĩa gì và điều gì xảy ra sau ngày đó.

### 5.2. Thời gian tham khảo

| Loại thay đổi | Thời gian thông báo tham khảo |
|---|---|
| CLI/tooling không chạy production | 2-4 tuần |
| Template hoặc CI action | 4-8 tuần |
| API nội bộ có nhiều consumer | 8-12 tuần hoặc theo contract |
| Runtime/base image production | 1-2 quý tùy số lượng workload |
| Database, identity hoặc control plane | Theo kế hoạch migration riêng, thường cần nhiều giai đoạn |

Đây là gợi ý lập kế hoạch, không phải chuẩn bắt buộc. Chính sách tổ chức cần quy định minimum notice period và quyền phê duyệt ngoại lệ. Security emergency có thể cần thời hạn ngắn hơn, nhưng phải nêu rõ lý do và phương án giảm tác động.

### 5.3. Tính thời hạn theo độ phức tạp

Cần xem xét:
- Số consumer và số team.
- Criticality và SLO của service.
- Breaking change và khối lượng code/config cần sửa.
- Data migration hoặc stateful workload.
- Dependency bắc cầu.
- Khả năng tự động hóa.
- Change freeze và release calendar.
- Yêu cầu kiểm thử, certification hoặc approval.
- Khả năng rollback.
- Năng lực hỗ trợ của platform team.

Không chọn retirement date chỉ vì một quý tài chính kết thúc. Ngày cần phản ánh khả năng consumer hoàn tất migration và platform có đủ capacity hỗ trợ.

## 6. Chuẩn bị trước khi công bố

Một thông báo chưa có target version hoặc migration path sẽ tạo nhiều câu hỏi lặp lại. Trước khi công bố, owner cần chuẩn bị tối thiểu:

1. Xác nhận lý do deprecation và quyết định lifecycle.
2. Chọn replacement đã được hỗ trợ.
3. Kiểm thử compatibility và xác định breaking change.
4. Hoàn thiện migration guide.
5. Xây tool hoặc automation nếu có thể.
6. Chạy thử với một hoặc nhiều pilot consumer.
7. Xác định affected consumer từ inventory.
8. Ước lượng thời gian và rủi ro theo consumer.
9. Chốt ngày announcement, EOS và retirement.
10. Chuẩn bị FAQ, support channel và escalation owner.
11. Xác định exception policy.
12. Thiết lập telemetry theo dõi migration.
13. Chuẩn bị rollback hoặc recovery plan cho platform-side change.

### 6.1. Pilot trước khi công bố rộng

Chọn consumer có workload đại diện, bao gồm một service đơn giản và một service có dependency phức tạp. Pilot giúp tìm ra thiếu sót trong hướng dẫn, script và compatibility checker.

Pilot cần có:
- Baseline trước migration.
- Version source và target.
- Bước thực hiện và thời gian.
- Kết quả build/test/deploy.
- Sự cố và workaround.
- Rollback result.
- Feedback của developer.
- Những thay đổi cần hoàn tất trước general announcement.

Không dùng một pilot thành công trên service đơn giản làm bằng chứng rằng mọi consumer có thể nâng cấp cùng cách.

## 7. Nội dung của một thông báo deprecation

Thông báo cần giúp người nhận trả lời được: cái gì thay đổi, tôi có bị ảnh hưởng không, tôi cần làm gì, khi nào phải hoàn thành và nhận hỗ trợ ở đâu.

Một thông báo đầy đủ nên có:

- Tên và ID của component.
- Version hoặc resource scope bị ảnh hưởng.
- Lý do deprecation.
- Replacement được khuyến nghị.
- Ngày công bố, deprecation, EOS và retirement.
- Consumer/team bị ảnh hưởng.
- Rủi ro nếu không nâng cấp.
- Breaking changes và prerequisite.
- Migration guide và automation tool.
- Cách xác minh hoàn tất.
- Hỗ trợ và escalation contact.
- Quy trình xin exception.
- Cách xử lý nếu team không thể hoàn tất đúng hạn.

### 7.1. Ví dụ thông báo

~~~text
Tiêu đề: Runtime Profile v1 sẽ ngừng hỗ trợ — vui lòng chuyển sang v2

Thành phần: runtime-profile
Phiên bản bị ảnh hưởng: 1.x
Phiên bản thay thế: hardened-runtime-v2

Lý do:
Profile v1 dùng base image và policy cũ, không còn đáp ứng baseline bảo mật
và sẽ không nhận cập nhật sau ngày End of Support.

Các mốc:
- Công bố: 01/12/2026
- Deprecation: 15/01/2027
- End of Support: 30/04/2027
- Retirement: 30/06/2027

Hành động:
1. Kiểm tra service trong danh sách affected consumers.
2. Chạy runtime-upgrade-assistant để tạo báo cáo tương thích.
3. Cập nhật profile sang hardened-runtime-v2.
4. Chạy build, security scan và integration test.
5. Deploy staging, xác minh telemetry và readiness.
6. Lên lịch production rollout và cập nhật service catalog.

Hỗ trợ:
Platform Runtime Team — qua kênh hỗ trợ nội bộ được chỉ định.

Nếu không thể hoàn tất trước hạn:
Tạo exception request, nêu blocker, owner, compensating controls và ngày hoàn tất dự kiến.
~~~

Thông báo cần được sinh từ lifecycle record để tránh mỗi kênh dùng một ngày hoặc một target version khác nhau.

## 8. Phân phối thông báo theo audience

Một thông báo chỉ có ích nếu đến đúng owner và được nhắc lại khi cần. Có thể dùng nhiều kênh:
- Portal notification trên service catalog.
- Dashboard deprecation theo team.
- Pull request hoặc issue tự động trong repository consumer.
- Email hoặc kênh giao tiếp nội bộ theo quy trình tổ chức.
- Release note và changelog.
- CI warning khi build dùng version deprecated.
- Alert tới owner khi gần EOS.
- Báo cáo định kỳ cho platform/service owner.

### 8.1. Phân tầng người nhận

| Audience | Thông tin cần nhận |
|---|---|
| Service owner | Consumer bị ảnh hưởng, deadline, migration status và risk |
| Developer | Bước nâng cấp, code/config diff, test và tài liệu |
| Platform operator | Dependency, rollout, retirement task và monitoring |
| Security/compliance | Lý do, exposure, exception và evidence |
| Engineering manager | Tỷ lệ hoàn tất, blocker và service chưa có kế hoạch |
| Consumer team phụ thuộc | Contract change, compatibility window và ngày cutover |

Không chỉ thông báo cho người tạo request ban đầu. Owner có thể đã thay đổi; service catalog cần xác định owner hiện tại và contact dự phòng.

### 8.2. Nhắc nhở theo mốc

Một cadence tham khảo:
- Khi công bố: gửi notice đầy đủ và mở migration task.
- Khi bắt đầu deprecation: hiển thị warning trong portal/CLI.
- Trước EOS 60 ngày: gửi reminder tới owner và manager.
- Trước EOS 30 ngày: yêu cầu xác nhận migration plan hoặc exception.
- Trước retirement 14 ngày: cảnh báo cuối cùng và xác nhận dependency.
- Sau retirement: thông báo kết quả, resource đã xử lý và hướng dẫn nếu phát hiện consumer còn sót.

Cadence cần điều chỉnh theo risk và notice period. Tránh gửi thông báo quá dày mà không có thông tin mới; mỗi reminder nên thể hiện trạng thái hiện tại và hành động tiếp theo.

## 9. Hiển thị deprecation trong IDP

Portal nên làm cho lifecycle status xuất hiện ngay nơi developer chọn hoặc quản lý component.

Một trang deprecation có thể hiển thị:
- Component và version đang dùng.
- Trạng thái lifecycle hiện tại.
- Ngày EOS và retirement.
- Service/team đang bị ảnh hưởng.
- Target version và migration guide.
- Compatibility check.
- Nút tạo migration task hoặc pull request.
- Owner và support contact.
- Exception status.
- Evidence đã hoàn tất.

### 9.1. Không cho tạo mới từ version deprecated

Khi component chuyển sang Deprecated, policy có thể:
- Ẩn version khỏi default selection.
- Đánh dấu rõ nếu người dùng chọn version cũ.
- Chặn request mới trừ khi có exception.
- Tự động chọn replacement cho template mới.
- Hiển thị migration warning cho consumer hiện hữu.

Cần phân biệt việc tạo mới với việc duy trì workload cũ. Chặn provisioning mới thường ít rủi ro hơn tắt ngay workload đang chạy.

### 9.2. CI/CD feedback

CI có thể phát warning hoặc fail theo lifecycle stage:
- Active: pass.
- Deprecated: warning kèm link migration.
- Maintenance-only: warning hoặc policy gate tùy action.
- EOS: fail cho build/deploy mới nếu policy quy định.
- Retired: reject use hoặc chặn deployment.

Policy cần xét exception còn hiệu lực và loại pipeline. Ví dụ, pipeline phục vụ rollback hoặc forensic có thể cần quyền đặc biệt để dùng artifact cũ trong thời gian ngắn.

## 10. Thiết kế đường nâng cấp

Migration path cần là một hợp đồng có thể thực hiện, không chỉ là một trang mô tả.

Mỗi path cần:
- Source version và target version.
- Supported source range.
- Prerequisite.
- Breaking changes.
- Step-by-step procedure.
- Automated transformation nếu có.
- Validation và acceptance criteria.
- Expected downtime hoặc impact.
- Rollback/forward recovery.
- Evidence cần lưu.
- Owner và support route.

### 10.1. Các kiểu migration path

| Kiểu | Cách làm | Phù hợp khi |
|---|---|---|
| In-place upgrade | Cập nhật version tại chỗ | Component stateless hoặc hỗ trợ upgrade tương thích |
| Rebuild and redeploy | Build artifact mới rồi rollout | Runtime/base image/template |
| Parallel run | Chạy source và target song song, so sánh trước cutover | API, data pipeline hoặc service cần xác minh |
| Blue/green | Chuẩn bị target riêng, chuyển traffic sau validation | Workload cần giảm downtime |
| Data migration | Copy/replicate dữ liệu và chuyển write authority | Database hoặc stateful service |
| Adapter/compatibility layer | Dùng bridge trong thời gian chuyển đổi | Consumer cần thêm thời gian |
| Manual migration | Team thực hiện theo runbook riêng | Hệ thống legacy hoặc ngoại lệ đặc biệt |

### 10.2. Một đường nâng cấp không nên tạo ra trạng thái không được hỗ trợ

Nếu migration cần đi qua nhiều phiên bản trung gian, cần ghi rõ các bước hợp lệ. Ví dụ, version 1 có thể phải nâng lên 1.8 trước khi chuyển sang 2.0; không được giả định mọi version đều có thể nhảy trực tiếp.

Compatibility matrix cần chỉ ra:
- Source → target path hợp lệ.
- Phiên bản runtime/tool cần có.
- Schema/data migration prerequisite.
- Có cần downtime không.
- Có thể rollback đến source version nào.
- Hạn chế của mixed-version operation.

### 10.3. Upgrade assistant

Một upgrade assistant có thể:
1. Phát hiện version hiện tại từ catalog/repository/runtime.
2. Đọc cấu hình và dependency có liên quan.
3. Chạy compatibility checker.
4. Tạo báo cáo blocker và warning.
5. Đề xuất target version.
6. Tạo patch hoặc pull request.
7. Chạy test/build/scan.
8. Gắn kết quả vào migration task.
9. Theo dõi deploy và runtime verification.

Tool phải hiển thị rõ file nào sẽ thay đổi, tham số nào cần developer quyết định và test nào chưa thể tự chạy. Không tự động merge hoặc deploy production chỉ vì migration assistant tạo patch thành công.

## 11. Compatibility và semantic versioning

Semantic Versioning (SemVer) thường biểu diễn version dạng MAJOR.MINOR.PATCH:
- MAJOR: thay đổi không tương thích.
- MINOR: thêm chức năng tương thích ngược.
- PATCH: sửa lỗi tương thích ngược.

SemVer hữu ích cho library hoặc API có contract ổn định, nhưng không đủ để mô tả mọi loại platform component. Một cluster release, base image digest, Terraform module hoặc managed database engine có thể có quy tắc support riêng.

### 11.1. Compatibility contract

Cần xác định:
- API request/response và error semantics.
- Event schema và ordering guarantees.
- Configuration key, default và deprecated field.
- Runtime behavior và resource limits.
- Identity/permission requirement.
- Data schema và migration behavior.
- Network protocol và TLS requirement.
- Observability metric/log schema.
- Supported client/agent version.
- Rollback compatibility.

### 11.2. Contract test

Consumer-driven contract test hoặc compatibility test có thể xác minh target version vẫn đáp ứng consumer contract. Test nên chạy:
- Trước khi công bố target version.
- Trong upgrade assistant.
- Trước production rollout.
- Sau cutover.
- Trong thời gian compatibility window.

Một test pass trên mock không chứng minh runtime provider tương thích. Với thành phần hạ tầng, cần integration test trên môi trường đại diện.

### 11.3. Mixed-version window

Một số migration cần source và target cùng tồn tại tạm thời. Cần giới hạn:
- Thời gian mixed-version.
- Những version pair được hỗ trợ.
- Cách đồng bộ data/config.
- Routing và ownership trong giai đoạn lai.
- Điều kiện kết thúc.
- Hành vi khi một phía lỗi.

Không để compatibility bridge trở thành thành phần vĩnh viễn không có owner hoặc retirement date.

## 12. Chuẩn bị và thực hiện migration

Một quy trình upgrade có thể chia thành các giai đoạn.

### 12.1. Discover

- Xác định consumer và owner.
- Xác nhận version thực tế.
- Thu thập dependency và environment.
- Chạy compatibility checker.
- Phân loại blocker, warning và mức rủi ro.

### 12.2. Plan

- Chọn migration path.
- Xác định thứ tự dependency.
- Ước lượng thời gian và downtime.
- Chốt change window.
- Chuẩn bị rollback hoặc recovery.
- Phân công executor và approver.
- Tạo migration task có deadline.

### 12.3. Prepare

- Backup hoặc snapshot nếu có state.
- Kiểm tra capacity và quota.
- Cấu hình target environment.
- Xác minh secret, identity và network.
- Cập nhật test và deployment manifest.
- Thông báo consumer/downstream team.

### 12.4. Upgrade

- Tạo patch hoặc artifact target.
- Chạy static check, build và test.
- Deploy canary hoặc staging.
- Kiểm tra health, logs, metrics và traces.
- Mở rộng rollout theo batch.
- Cập nhật service catalog và dependency metadata.

### 12.5. Verify

- Xác nhận version target đang chạy.
- Kiểm tra SLO và error budget.
- Xác nhận security scan và policy.
- Kiểm tra data/schema compatibility.
- Xác nhận downstream consumer.
- Lưu evidence và owner acceptance.

### 12.6. Close

- Đánh dấu migration task completed.
- Cập nhật inventory và version metadata.
- Gỡ compatibility bridge không còn cần.
- Đóng exception liên quan.
- Cập nhật runbook và support record.
- Ghi nhận lesson learned.

~~~mermaid
flowchart TD
    A[Discover affected consumer] --> B[Run compatibility check]
    B --> C{Blocker found?}
    C -->|Yes| D[Resolve blocker or request exception]
    D --> B
    C -->|No| E[Plan upgrade and change window]
    E --> F[Prepare backup, target and access]
    F --> G[Upgrade in staging or canary]
    G --> H{Validation passed?}
    H -->|No| I[Rollback or forward-fix]
    I --> G
    H -->|Yes| J[Roll out to remaining consumers]
    J --> K[Verify runtime and update inventory]
    K --> L[Close migration task]
~~~

## 13. Rollback và recovery cho đường nâng cấp

Rollback cần được thiết kế trước khi migration bắt đầu. Không phải thay đổi nào cũng có thể quay lại version cũ.

Cần xác định:
- Source version còn được hỗ trợ đến khi nào.
- Data/schema có tương thích ngược không.
- Có thể chạy old và new version song song không.
- Artifact cũ có còn trong registry không.
- Secret/config có thể restore không.
- Có cần reverse migration hoặc backup restore không.
- Điểm không thể quay lại.
- Ai có quyền quyết định rollback.

### 13.1. Khi rollback khả thi

Ví dụ, một stateless service được deploy bằng image mới có thể chuyển traffic về image cũ nếu database schema vẫn tương thích. Cần giữ artifact digest, config và deployment manifest của release trước.

### 13.2. Khi rollback không an toàn

Một database migration đã ghi dữ liệu theo schema mới có thể không thể quay về schema cũ. Khi đó cần forward recovery, compatibility layer hoặc restore theo recovery plan. Không khuyến khích rollback chỉ vì bản mới có lỗi nếu việc quay lại sẽ làm mất dữ liệu.

### 13.3. Upgrade theo expand-contract

Với API hoặc database schema, có thể:
1. Expand: thêm field/endpoint tương thích.
2. Deploy consumer có thể hiểu cả schema cũ và mới.
3. Backfill hoặc dual-read theo kế hoạch.
4. Chuyển producer/consumer sang contract mới.
5. Xác nhận không còn traffic hoặc reference cũ.
6. Contract: loại bỏ field/endpoint cũ sau compatibility window.

Điều kiện để contract phải dựa trên telemetry và inventory, không chỉ dựa vào việc đã gửi thông báo.

## 14. Theo dõi tiến độ migration

Platform cần một trạng thái cho từng consumer và tổng thể deprecation campaign.

| Trạng thái | Ý nghĩa |
|---|---|
| Notified | Owner đã được thông báo |
| Acknowledged | Owner xác nhận đã nhận thông báo |
| Assessing | Đang đánh giá ảnh hưởng |
| Planned | Có migration plan và ngày thực hiện |
| In-progress | Đang nâng cấp |
| Blocked | Có blocker cần xử lý |
| Exception-requested | Đã xin gia hạn |
| Exception-approved | Có waiver còn hiệu lực |
| Migrated | Đã chuyển sang target version |
| Verified | Runtime/evidence đã xác nhận |
| Closed | Migration task được đóng |
| Overdue | Đã qua deadline mà chưa có trạng thái hoàn tất |

### 14.1. Dashboard theo team

Dashboard cần cho thấy:
- Tổng consumer bị ảnh hưởng.
- Consumer theo version.
- Owner đã acknowledge.
- Migration plan đã có.
- Đang in-progress hoặc blocked.
- Exception đang chờ/đã duyệt/hết hạn.
- Consumer đã migrated và verified.
- Consumer quá hạn.
- Ngày EOS và retirement còn lại.
- Top blocker và team cần hỗ trợ.

Không coi “PR đã merge” là migration hoàn tất. Cần kiểm tra artifact hoặc runtime đang chạy target version.

### 14.2. Completion evidence

Evidence có thể gồm:
- Repository manifest đã nâng version.
- Build/test result.
- Deployment ID và image digest.
- Runtime inventory xác nhận target version.
- Contract test result.
- Security/policy scan.
- Service owner acceptance.
- Downstream consumer confirmation.

Evidence cần liên kết với deprecation ID và service ID.

## 15. Exception và gia hạn thời hạn

Có trường hợp consumer không thể nâng cấp đúng hạn: dependency chưa hỗ trợ target, vendor chưa có bản tương thích, change freeze, migration data quá lớn hoặc có incident ưu tiên cao hơn. Exception giúp xử lý các trường hợp này mà vẫn giữ trách nhiệm rõ ràng.

Một exception request nên có:
- Deprecation ID và affected resource/service.
- Owner và team.
- Lý do không thể hoàn tất.
- Blocker có bằng chứng.
- Risk assessment.
- Compensating controls.
- Migration plan và ngày hoàn tất mới.
- Approver.
- Thời điểm hết hạn.

### 15.1. Nguyên tắc gia hạn

- Chỉ gia hạn cho consumer cụ thể.
- Có deadline mới và owner chịu trách nhiệm.
- Có biện pháp giảm rủi ro trong thời gian chờ.
- Có giới hạn số lần gia hạn hoặc yêu cầu authority cao hơn.
- Không gia hạn nếu phiên bản cũ có lỗ hổng nghiêm trọng mà không có biện pháp kiểm soát đủ mạnh.
- Exception phải tự hết hạn và được audit.

### 15.2. Không dùng exception thay cho kế hoạch migration

Nếu nhiều team cùng bị block bởi một dependency, platform owner cần xử lý root cause ở cấp platform hoặc phối hợp vendor. Không nên tạo hàng loạt waiver riêng cho cùng một vấn đề mà không có kế hoạch giải quyết chung.

## 16. Enforcement theo lifecycle stage

Policy có thể tăng mức enforcement theo các mốc đã công bố.

| Stage | Tạo mới | Existing workload | CI/CD | Support |
|---|---|---|---|---|
| Active | Cho phép | Hỗ trợ đầy đủ | Pass | Full |
| Deprecated | Warning hoặc chặn new adoption | Tiếp tục chạy | Warning | Full/transition |
| Maintenance-only | Chặn một số use case mới | Có điều kiện | Policy gate theo risk | Limited |
| EOS | Chặn deploy/provision mới theo policy | Có thể tiếp tục tạm thời nếu exception | Fail hoặc require exception | Best effort/none theo contract |
| Retired | Reject | Tắt theo kế hoạch | Reject | Không còn hỗ trợ |

Enforcement cần công bố trước và nhất quán giữa portal, API, CLI, CI/CD và provider adapter. Không để portal cảnh báo nhưng API vẫn cho phép tạo mới không giới hạn.

### 16.1. Existing workload và new adoption

Một quyết định quan trọng là có cho workload hiện hữu tiếp tục chạy sau EOS hay không. Có thể chặn việc tạo mới trước, sau đó yêu cầu migration workload cũ theo deadline. Với security emergency, có thể cần isolate hoặc disable sớm hơn.

Mọi hành động tác động production cần đánh giá blast radius, owner, dependency và recovery. Không tự động xóa resource đang chạy chỉ vì ngày retirement đã đến nếu chưa có kế hoạch xử lý data, backup và consumer.

## 17. Bảo đảm an toàn khi retirement

Trước khi tắt component cũ, cần xác minh:
- Không còn consumer active hoặc tất cả có exception được duyệt.
- Traffic/API calls đã về zero trong cửa sổ quan sát phù hợp.
- Không còn deployment manifest hoặc pipeline reference.
- Không còn resource phụ thuộc.
- Backup, data retention và legal hold được xử lý.
- Secret, certificate và credential cũ được revoke.
- DNS, route, firewall và access policy được dọn.
- Alert, dashboard và runbook được cập nhật.
- Owner chấp thuận retirement.
- Có recovery plan trong thời gian giữ lại artifact hoặc snapshot.

### 17.1. Tombstone và thông báo sau retirement

API hoặc package đã retire có thể cần giữ tombstone hoặc endpoint response thông báo rõ rằng phiên bản đã ngừng, kèm link tới migration guide. Không để client nhận lỗi chung chung mà không biết hướng xử lý.

### 17.2. Cleanup theo từng lớp

Có thể chia cleanup:
1. Chặn new adoption.
2. Chặn deployment mới.
3. Chuyển workload hiện hữu.
4. Drain traffic và consumer.
5. Thu hồi credential và access.
6. Archive dữ liệu/evidence.
7. Xóa runtime/resource sau approval.
8. Gỡ tài liệu cũ khỏi default catalog nhưng giữ archive cần thiết.

## 18. Ví dụ: nâng cấp runtime profile v1 lên v2

Một nhóm platform duy trì runtime profile v1 cho container workload. Profile v1 dùng base image cũ, thiếu một số security control và sẽ không nhận patch sau EOS. Profile v2 bổ sung base image mới, non-root default, health probe chuẩn và telemetry thống nhất.

### 18.1. Lập kế hoạch

Platform owner:
- Tạo deprecation record cho runtime-profile 1.x.
- Xác định target hardened-runtime-v2.
- Chạy inventory để tìm service đang dùng v1.
- Phân nhóm theo dev/staging/production và criticality.
- Pilot với hai service đại diện.
- Công bố announcement, EOS và retirement.
- Chuẩn bị upgrade assistant và compatibility check.

### 18.2. Consumer migration

Mỗi service owner:
1. Chạy compatibility checker.
2. Kiểm tra user ID, filesystem permission và startup command.
3. Cập nhật runtime profile trong manifest.
4. Rebuild image và chạy vulnerability scan.
5. Chạy unit/integration test.
6. Deploy staging và kiểm tra readiness, logs, metrics.
7. Canary production.
8. Theo dõi error rate, latency, restart và resource usage.
9. Rollout toàn bộ service.
10. Cập nhật service catalog và evidence.

### 18.3. Xử lý blocker

Một service legacy phụ thuộc binary cần thư viện chỉ có trong image v1. Team gửi exception với:
- Dependency và bằng chứng tương thích.
- Risk nếu tiếp tục dùng v1.
- Network restriction và runtime isolation bổ sung.
- Owner của việc thay binary.
- Ngày migration mới.

Platform owner đánh giá exception có thời hạn và hỗ trợ team tìm base image tương thích. Nếu exception hết hạn mà chưa hoàn tất, policy chuyển trạng thái sang overdue và escalation theo governance.

~~~mermaid
sequenceDiagram
    participant Platform as Platform Runtime owner
    participant Catalog as Service catalog
    participant Team as Consumer team
    participant Portal as IDP portal
    participant CI as CI/CD
    participant Runtime as Production runtime

    Platform->>Catalog: Publish deprecation record for v1
    Catalog-->>Portal: Resolve affected services and owners
    Portal->>Team: Notify dates, target v2 and migration guide
    Team->>Portal: Run compatibility assessment
    Portal-->>Team: Blockers and upgrade plan
    Team->>CI: Build and test v2
    CI-->>Team: Test and scan evidence
    Team->>Runtime: Canary and rollout v2
    Runtime-->>Catalog: Report observed runtime version
    Catalog-->>Portal: Mark consumer verified
    Portal-->>Platform: Update campaign progress
~~~

## 19. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Lifecycle owner | Quyết định deprecation, replacement, dates và support scope |
| Platform product owner | Ưu tiên, truyền thông, theo dõi campaign và xử lý trade-off |
| Platform engineer | Migration tooling, compatibility checker, rollout và retirement |
| Service owner | Xác nhận impact, lập kế hoạch và chịu trách nhiệm nâng cấp service |
| Developer | Thực hiện code/config change và chạy test |
| Security owner | Đánh giá lý do bảo mật, risk và exception |
| Data owner | Xác nhận migration/retention nếu dữ liệu bị ảnh hưởng |
| Approver | Duyệt exception hoặc production change theo policy |
| Support/on-call | Hỗ trợ blocker và incident trong migration window |

Một component cần có một lifecycle owner rõ ràng. Nếu nhiều team cùng quản lý, cần chỉ định một accountable owner cho announcement, date và retirement decision.

## 20. Đo lường chất lượng deprecation campaign

Các chỉ số nên phản ánh cả tiến độ lẫn trải nghiệm developer.

| Chỉ số | Ý nghĩa |
|---|---|
| Affected consumer coverage | Tỷ lệ consumer thực tế được inventory |
| Notice delivery/acknowledgement | Tỷ lệ owner nhận và xác nhận thông báo |
| Time to first migration plan | Thời gian từ announcement đến khi có kế hoạch |
| Migration completion rate | Tỷ lệ consumer đã chuyển |
| Verified migration rate | Tỷ lệ consumer được xác minh target version đang chạy |
| Overdue consumer count | Số consumer quá hạn |
| Exception rate and age | Tỷ lệ và tuổi của waiver |
| Upgrade failure rate | Tỷ lệ migration thất bại |
| Rollback rate | Tỷ lệ cần quay lại hoặc forward recovery |
| Mean time to migrate | Thời gian trung bình từ start đến verified |
| Support request volume | Số yêu cầu hỗ trợ theo blocker |
| Breaking-change defect rate | Lỗi phát sinh do compatibility gap |
| Retired component residual usage | Mức sử dụng còn lại sau retirement |
| Developer effort | Thời gian và công sức team bỏ ra để nâng cấp |

Một campaign có completion rate cao nhưng nhiều rollback hoặc incident vẫn chưa thành công. Cần theo dõi quality và service health sau migration.

## 21. Những sai lầm thường gặp

### 21.1. Công bố ngày retirement trước khi có replacement

Consumer không thể lập kế hoạch nếu chưa biết target version và compatibility. Hoàn thiện replacement và migration guide trước announcement rộng.

### 21.2. Không biết ai đang dùng phiên bản cũ

Nếu inventory thiếu, team có thể bị bỏ sót và workload vẫn chạy sau retirement. Kết hợp catalog, deployment inventory và usage telemetry.

### 21.3. Chỉ gửi một thông báo

Owner có thể bỏ lỡ hoặc thay đổi. Dùng portal status, reminder theo mốc và escalation phù hợp.

### 21.4. Coi pull request là đã nâng cấp

Code đã đổi nhưng runtime có thể chưa deploy. Xác minh observed version và service health.

### 21.5. Không cung cấp đường nâng cấp được kiểm thử

Một tài liệu lý thuyết không đủ cho migration phức tạp. Cần pilot, tool, compatibility check và rollback/recovery plan.

### 21.6. Chặn mọi workload ngay ngày EOS

Điều này có thể gây outage và mất dữ liệu. Phân biệt new adoption với existing workload; áp dụng enforcement theo risk và kế hoạch.

### 21.7. Gia hạn không có giới hạn

Waiver không thời hạn khiến deprecation không bao giờ kết thúc. Exception cần owner, compensating controls và expiry.

### 21.8. Giữ compatibility bridge mãi mãi

Bridge tạo thêm chi phí và attack surface. Đặt owner, telemetry và retirement date cho chính bridge.

### 21.9. Không kiểm tra dependency bắc cầu

Một service có thể vẫn phụ thuộc version cũ qua SDK, template hoặc shared library. Dùng dependency graph và consumer-driven contract test.

### 21.10. Không cập nhật service catalog

Portal sẽ tiếp tục hiển thị version cũ hoặc owner sai. Sau migration, cập nhật inventory và xác minh runtime metadata.

## 22. Lộ trình xây dựng năng lực deprecation trong IDP

1. **Chuẩn hóa lifecycle vocabulary:** định nghĩa Active, Deprecated, EOS, Retired và enforcement semantics.
2. **Tạo deprecation record:** component, version, owner, replacement, dates, migration guide và exception policy.
3. **Xây inventory consumer:** liên kết catalog, repository, deployment, API telemetry và dependency graph.
4. **Tạo impact assessment:** criticality, data, environment, consumer count và migration complexity.
5. **Chuẩn hóa notice template:** nội dung, audience, cadence, support route và action.
6. **Xây migration path catalog:** in-place, rebuild, parallel, blue/green, data migration và adapter.
7. **Phát triển upgrade assistant:** compatibility check, patch generation, test và evidence.
8. **Tích hợp portal/CI:** banner, warning, policy gate và migration status.
9. **Xây exception workflow:** risk owner, compensating control, approver và expiry.
10. **Định nghĩa completion evidence:** repository, build, deploy, runtime và owner acceptance.
11. **Pilot campaign:** thử với một component có consumer đại diện.
12. **Đo lường và cải tiến:** coverage, completion, rollback, support effort và residual usage.
13. **Retire có kiểm soát:** chặn new adoption, drain consumer, revoke access và cleanup.

Bắt đầu với một component có inventory tốt, replacement đã sẵn sàng và migration path có thể kiểm thử. Sau khi campaign đầu tiên hoàn tất, chuẩn hóa các bước thành workflow có thể tái sử dụng cho API, template, runtime, module và shared service.

## 23. Checklist trước khi công bố deprecation

- [ ] Có lifecycle owner và lý do deprecation rõ ràng.
- [ ] Phân biệt deprecation, EOS, enforcement và retirement date.
- [ ] Replacement được hỗ trợ và có version xác định.
- [ ] Inventory đã tìm consumer trực tiếp và dependency bắc cầu.
- [ ] Service owner và contact hiện tại được xác minh.
- [ ] Impact được phân loại theo criticality và data.
- [ ] Migration guide có prerequisite, bước làm và validation.
- [ ] Compatibility matrix và breaking changes được công bố.
- [ ] Upgrade tool đã được pilot nếu có.
- [ ] Rollback hoặc forward-recovery plan đã được kiểm tra.
- [ ] Notice period phù hợp với độ phức tạp.
- [ ] Audience, channel và reminder cadence đã được xác định.
- [ ] Portal/CI có thể hiển thị lifecycle status.
- [ ] Exception workflow có owner, approver và expiry.
- [ ] Completion evidence dựa trên runtime/inventory.
- [ ] Dashboard theo dõi migration và overdue consumer.
- [ ] Retirement checklist bao gồm credential, data, route và dependency cleanup.
- [ ] Có support capacity trong migration window.

## 24. Nguyên tắc thực hành

- Phân biệt rõ Deprecated, End-of-support và Retired.
- Mỗi deprecation có owner, component scope, replacement và các mốc thời gian.
- Tìm consumer bằng catalog, repository, deployment inventory và telemetry.
- Thông báo đúng service owner và người thực hiện migration.
- Công bố migration guide, compatibility matrix và validation criteria cùng announcement.
- Chọn notice period theo criticality và migration complexity.
- Cung cấp upgrade assistant hoặc automation khi có thể.
- Phân biệt chặn new adoption với xử lý workload hiện hữu.
- Gắn approval và exception với consumer cụ thể, risk, compensating controls và expiry.
- Theo dõi runtime version để xác minh migration hoàn tất.
- Thiết kế rollback hoặc forward recovery trước khi thay đổi production.
- Chỉ retire sau khi xử lý consumer, data, credential và dependency.
- Đo completion, rollback, support effort và residual usage.
- Dùng kết quả campaign để cải thiện template, tooling và platform contract.

Thông báo thời hạn ngừng hỗ trợ và cung cấp đường nâng cấp giúp IDP tiến hóa mà các team vẫn có thể dự báo và kiểm soát thay đổi. Lifecycle record xác định phiên bản, owner và mốc thời gian; inventory chỉ ra consumer bị ảnh hưởng; thông báo giải thích lý do và hành động; migration path cung cấp cách chuyển đổi và kiểm chứng; policy quản lý approval, exception và enforcement; runtime evidence xác nhận consumer đã nâng cấp. Khi các phần này được nối thành một workflow, platform có thể loại bỏ thành phần cũ có trách nhiệm, giảm rủi ro vận hành và duy trì trải nghiệm self-service ổn định.

