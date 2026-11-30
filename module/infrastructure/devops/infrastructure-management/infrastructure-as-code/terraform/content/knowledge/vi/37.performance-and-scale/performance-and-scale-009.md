# Đánh giá chi phí bảo trì khi tăng số module, workspace và pipeline

Khi hệ thống Terraform phát triển, số module, workspace và pipeline thường tăng cùng lúc. Mỗi thành phần mới tạo thêm cấu hình cần nâng cấp, kiểm thử, phân quyền, quan sát và hỗ trợ. Chi phí không chỉ đến từ số lượng thành phần; nó còn đến từ các quan hệ giữa chúng: một module được nhiều workspace tiêu thụ, nhiều pipeline cùng quản lý một state, hoặc một thay đổi provider phải được xác minh qua nhiều môi trường.

Đánh giá khả năng mở rộng vì vậy cần xem cả chi phí trực tiếp và chi phí phối hợp. Mục tiêu không phải giữ số module hay workspace ở mức thấp nhất, mà là tổ chức chúng theo ownership, lifecycle và ranh giới thay đổi để mỗi phần có thể được bảo trì với effort dự đoán được.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt module, workspace và pipeline trong mô hình vận hành Terraform.
- Nhận diện các nguồn chi phí bảo trì trực tiếp và chi phí phát sinh từ quan hệ giữa các thành phần.
- Ước lượng effort theo số lượng, tần suất thay đổi, mức độ phụ thuộc và số môi trường.
- Đánh giá module reuse, versioning, compatibility và chi phí nâng cấp consumer.
- Đánh giá workspace sprawl, state ownership, permissions và drift.
- Đánh giá pipeline duplication, CI templates, runner, secrets và approval workflows.
- Xây dựng chỉ số theo dõi maintenance burden và operational reliability.
- Chọn thời điểm tách hoặc gộp module, workspace và pipeline.
- Lập kế hoạch mở rộng theo ownership, lifecycle và blast radius.
- So sánh chi phí vận hành với lợi ích của isolation, reuse và automation.

## 2. Ba thành phần có chi phí khác nhau

### 2.1. Module

Module là đơn vị đóng gói cấu hình Terraform. Một module có thể chứa resources, child modules, variables và outputs. Module reusable thường được nhiều root modules hoặc workspace tiêu thụ.

Chi phí bảo trì module gồm:

- Thiết kế input/output contract và giữ tương thích ngược.
- Nâng cấp provider constraints và module dependencies.
- Kiểm thử plan, validation, examples và integration behavior.
- Quản lý version, release notes và migration guidance.
- Xử lý bug được phát hiện ở nhiều consumer.
- Theo dõi consumer đang dùng phiên bản nào.

Một module dùng chung có thể giảm duplication, nhưng mỗi lần thay đổi contract có thể tạo công việc cho nhiều consumer.

### 2.2. Workspace

Workspace đại diện cho một state và phạm vi triển khai cụ thể trong backend hoặc nền tảng quản lý. Workspace thường gắn với environment, service, region hoặc một đơn vị ownership.

Chi phí bảo trì workspace gồm:

- Quản lý state, locking, backup và recovery.
- Cấu hình variables, variable sets, credentials và provider identity.
- Phân quyền team, approval và policy.
- Theo dõi drift, run history và failed runs.
- Nâng cấp Terraform/provider versions.
- Quản lý lifecycle, decommission và state retention.

Workspace tạo isolation và audit boundary, nhưng mỗi workspace cũng cần được cấu hình, quan sát và quản trị.

### 2.3. Pipeline

Pipeline tự động hóa các bước format, validate, test, plan, review, apply và thông báo kết quả. Pipeline có thể được định nghĩa riêng cho từng root module hoặc tái sử dụng từ template.

Chi phí bảo trì pipeline gồm:

- Duy trì workflow definitions, reusable actions và templates.
- Cập nhật runner image, Terraform CLI và provider cache.
- Quản lý credentials, OIDC trust, secrets và permissions.
- Duy trì artifact retention, logs và plan approval.
- Xử lý flaky jobs, timeout, concurrency và API throttling.
- Đồng bộ quy trình giữa các repository và nhóm.

Pipeline riêng tăng khả năng tùy biến nhưng có thể nhân bản logic. Template dùng chung giảm duplication nhưng cần versioning và compatibility.

### 2.4. Bảng so sánh

| Thành phần | Đơn vị cần bảo trì | Chi phí chính | Rủi ro khi tăng nhanh |
|---|---|---|---|
| Module | Contract và release | Tests, versioning, consumer upgrades | Breaking changes lan rộng |
| Workspace | State và deployment boundary | Variables, permissions, drift, lifecycle | Workspace sprawl và state ownership mơ hồ |
| Pipeline | Automation workflow | Runner, secrets, templates, artifacts | Workflow duplication và CI drift |

## 3. Nguồn chi phí bảo trì

### 3.1. Chi phí nền tảng

Mỗi thành phần cần một mức effort cố định để thiết lập và duy trì: owner, documentation, access, monitoring, naming, lifecycle và incident response.

Ví dụ, một workspace mới có thể cần backend/state setup, team access, provider identity, variable configuration, policy assignment, notification và runbook.

### 3.2. Chi phí thay đổi

Khi Terraform CLI, provider, module contract hoặc cloud API thay đổi, cần đánh giá những thành phần bị ảnh hưởng. Một thay đổi provider có thể yêu cầu update lock file, test plan và rollout qua nhiều workspace.

Chi phí thay đổi tăng theo số consumer và mức khác biệt giữa các môi trường.

### 3.3. Chi phí phối hợp

Chi phí phối hợp xuất hiện khi nhiều nhóm cùng sở hữu hoặc tiêu thụ một thành phần:

- Xác định ai được merge và release module.
- Xác định workspace nào cần nâng cấp trước.
- Phê duyệt apply ở môi trường production.
- Điều phối migration giữa các root states.
- Xử lý pipeline dùng chung bị lỗi.
- Thông báo breaking change và theo dõi adoption.

Đây là phần dễ bị bỏ sót nếu chỉ đếm số file HCL hoặc số workflow.

### 3.4. Chi phí lỗi và khắc phục

Mỗi thành phần mới có thể tạo thêm failure mode: invalid input, provider incompatibility, permission error, state lock, drift, API throttling, failed approval hoặc artifact expiry.

Chi phí thực tế cần tính cả thời gian phát hiện, chẩn đoán, khôi phục và ngăn lỗi tái diễn.

### 3.5. Chi phí không đồng đều

Không phải module, workspace hay pipeline nào cũng tốn công như nhau. Một module ổn định, ít consumer có thể gần như không cần hỗ trợ hàng tháng. Một module nền tảng được hàng chục workspace sử dụng có thể cần review và compatibility work thường xuyên.

Vì vậy, dùng trọng số theo mức độ quan trọng, tần suất thay đổi, số consumer và yêu cầu SLA thay vì giả định mọi thành phần có cùng chi phí.

## 4. Chi phí tương tác giữa module, workspace và pipeline

### 4.1. Module × workspace

Nếu một module được dùng trong nhiều workspace, một release mới có thể cần:

- Kiểm tra input/output compatibility.
- Tạo plan ở từng workspace consumer.
- Xác minh provider version và cloud permissions.
- Rollout theo thứ tự dev, staging rồi production.
- Theo dõi workspace chưa nâng cấp.

Module reuse tiết kiệm công viết lại cấu hình nhưng tăng công quản lý compatibility và adoption.

### 4.2. Workspace × pipeline

Nếu mỗi workspace có một pipeline riêng, số workflow có thể tăng gần bằng số workspace. Khi thay đổi reusable pipeline template, cần biết workspace nào đang dùng template version cũ, job nào có custom override và quyền apply nào khác nhau.

Nhiều pipeline cùng chạy có thể cạnh tranh API quota hoặc cùng truy cập shared resources. CI concurrency groups và state locking giải quyết các phạm vi khác nhau, nên cần phối hợp.

### 4.3. Module × pipeline

Pipeline cần hiểu cách module được kiểm thử và phát hành. Module reusable có thể cần pipeline publish riêng, trong khi root module consumer có pipeline plan/apply.

Nếu mọi module tự định nghĩa workflow khác nhau, nâng cấp runner hoặc security policy trở nên tốn công. Nếu mọi module buộc dùng một template quá cứng, ngoại lệ của module đặc thù lại khó vận hành.

### 4.4. Ba chiều cùng lúc

Ví dụ một module networking được dùng bởi 12 workspaces và có 12 pipeline riêng. Một thay đổi output có thể yêu cầu:

1. Cập nhật module và test contract.
2. Publish module version.
3. Tạo plan cho 12 consumer workspaces.
4. Review tác động riêng theo từng environment.
5. Điều phối approval và apply theo thứ tự.
6. Cập nhật 12 pipeline nếu workflow interface cũng thay đổi.

Maintenance burden đến từ toàn bộ chuỗi này, không chỉ từ việc sửa một file module.

## 5. Mô hình ước lượng maintenance effort

### 5.1. Phân rã theo nhóm công việc

Có thể ước lượng effort theo tháng hoặc quý:

```text
Maintenance effort =
  module upkeep
  + workspace operations
  + pipeline upkeep
  + cross-component coordination
  + incident and recovery effort
  + planned upgrades and migrations
```

Đây là mô hình phân rã để lập kế hoạch, không phải công thức dự báo chính xác. Ghi effort thực tế trong một vài chu kỳ rồi hiệu chỉnh giả định.

### 5.2. Công thức định hướng

Có thể biểu diễn các yếu tố chính như sau:

\[
E = N_m C_m + N_w C_w + N_p C_p + I_{mw}C_{mw} + I_{wp}C_{wp} + I_{mp}C_{mp} + E_i
\]

Trong đó:

- \(N_m, N_w, N_p\): số module, workspace và pipeline.
- \(C_m, C_w, C_p\): effort nền trung bình cho mỗi thành phần.
- \(I_{mw}, I_{wp}, I_{mp}\): số quan hệ module-workspace, workspace-pipeline và module-pipeline cần quản lý.
- \(C_{mw}, C_{wp}, C_{mp}\): effort trung bình cho mỗi quan hệ.
- \(E_i\): effort cho incident, recovery, upgrade và công việc chung chưa tính ở các nhóm trên.

Giá trị của các hệ số phải lấy từ dữ liệu vận hành của tổ chức. Công thức giúp nhận diện chi phí tương tác; không nên dùng số đếm đơn thuần để khẳng định effort sẽ tăng tuyến tính.

### 5.3. Ví dụ ước lượng

Giả sử một nhóm quản lý 8 modules, 20 workspaces và 16 pipelines. Một quý có các công việc:

| Công việc | Effort giả định |
|---|---:|
| Module releases và compatibility tests | 24 giờ |
| Workspace access, variables và drift review | 30 giờ |
| Pipeline templates, runner và secrets | 20 giờ |
| Điều phối nâng cấp giữa consumer/workspace | 18 giờ |
| Incident và recovery | 12 giờ |
| Tổng | 104 giờ/quý |

Các số giờ chỉ minh họa cách gom effort. Khi áp dụng, dùng time logs hoặc ticket estimates thực tế, tách planned work khỏi unplanned incidents.

### 5.4. Tính chi phí cơ hội

Maintenance effort có thể lấy thời gian của platform engineers khỏi công việc tạo giá trị khác như cải thiện module, security controls hoặc self-service onboarding.

Nếu effort vận hành tăng nhanh hơn khả năng của team, thời gian chờ review, thời gian xử lý incident và lead time triển khai sẽ tăng dù hệ thống vẫn chạy.

## 6. Đánh giá chi phí module khi tăng số lượng

### 6.1. Module reusable cần contract rõ

Module càng được tái sử dụng rộng, contract càng quan trọng:

- Inputs có type, validation và defaults hợp lý.
- Outputs có tên ổn định và chỉ công bố metadata cần thiết.
- Provider requirements và version constraints rõ ràng.
- README/examples mô tả use cases và limitations.
- Tests bao phủ default behavior và edge cases.
- Migration guide nêu thay đổi breaking.

Contract tốt giảm số lần consumer cần hỏi tác giả và giảm lỗi do cách dùng không thống nhất.

### 6.2. Chi phí versioning

Module versioning tạo khả năng nâng cấp có kiểm soát nhưng cần quy tắc:

- Dùng semantic versioning hoặc quy ước version rõ ràng.
- Không thay đổi behavior phá vỡ tương thích trong patch release.
- Nêu rõ breaking changes và migration steps.
- Có thời gian hỗ trợ version cũ.
- Theo dõi consumer đang dùng version nào.

Ví dụ consumer pin một module version:

```hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "2.4.1"

  name       = "orders-prod"
  cidr_block = "10.40.0.0/16"
}
```

Pin version giúp plan tái lập. Nó cũng có nghĩa consumer không tự nhận bug fixes hoặc security updates cho tới khi nâng cấp.

### 6.3. Ma trận compatibility

Khi module có nhiều consumers, cần biết:

| Thành phần | Câu hỏi review |
|---|---|
| Terraform CLI | Consumer có dùng version được module hỗ trợ? |
| Provider | Provider constraints có giao nhau và lock file hợp lệ? |
| Module inputs | Consumer có truyền đủ input mới? |
| Module outputs | Consumer có phụ thuộc output bị đổi tên/kiểu? |
| Cloud service | Resource behavior có khác theo region/account? |
| Tests | Có fixture đại diện cho các consumer quan trọng? |

Không cần test mọi tổ hợp nếu có thể phân nhóm consumers theo cùng contract. Nhưng phải có coverage cho các biến thể thực sự khác.

### 6.4. Tránh module fragmentation

Tạo module cho mọi resource nhỏ có thể làm tăng số version, documentation và dependency edges mà không tạo thêm reuse có ý nghĩa.

Module hóa khi có ít nhất một lý do rõ: logic lặp lại, lifecycle chung, security boundary, ownership riêng hoặc contract cần kiểm soát. Giữ resource đơn giản trong root module nếu abstraction không giảm độ phức tạp.

## 7. Đánh giá chi phí workspace khi tăng số lượng

### 7.1. Workspace là một đơn vị vận hành

Mỗi workspace có thể cần:

- State backend và locking.
- Variables, variable sets và secrets.
- Provider identity và access permissions.
- Execution mode, agent pool hoặc runner.
- Policy assignments và approval rules.
- Notifications, run history và drift monitoring.
- Backup, recovery và decommission procedure.

Vì vậy, tạo workspace mới cần checklist onboarding và owner, không chỉ tạo một tên workspace.

### 7.2. Khi nào nên tách workspace?

Tách workspace khi có ranh giới khác biệt rõ về:

- Lifecycle hoặc lịch deploy.
- Owner/team và quyền apply.
- Environment hoặc cloud account.
- State size và blast radius.
- Provider identity, compliance hoặc data residency.
- Khả năng cần destroy/restore độc lập.

### 7.3. Khi nào không nên tách?

Không tạo workspace riêng chỉ vì mỗi resource có một tên khác. Nếu resource luôn thay đổi cùng nhau, cùng owner, cùng approval và cùng lifecycle, tách chúng có thể làm tăng cross-workspace dependencies và run coordination.

### 7.4. Workspace sprawl

Dấu hiệu workspace sprawl:

- Workspace không có owner hoặc không rõ mục đích.
- Nhiều workspace gần như giống nhau nhưng variables khác nhỏ.
- Workspace cũ vẫn giữ state và credentials dù môi trường đã ngừng.
- Không biết workspace nào đang dùng module/provider version nào.
- Drift hoặc failed runs không được xử lý.
- Pipeline hoặc policy settings khác nhau mà không có lý do.

Định kỳ inventory workspace, xác định owner, trạng thái active/retired và ngày review.

### 7.5. Chi phí state và permissions

Thêm workspace tạo thêm state cần bảo vệ, backup và retention. Quyền đọc state có thể lộ thông tin nhạy cảm; quyền apply có thể thay đổi hạ tầng.

Không sao chép cùng một token admin vào mọi workspace. Ưu tiên identity riêng hoặc role có scope theo environment/service.

## 8. Đánh giá chi phí pipeline khi tăng số lượng

### 8.1. Pipeline duplication

Nếu mỗi repository copy một workflow file, các thay đổi như cập nhật Terraform CLI, runner image, OIDC permissions hoặc artifact retention phải được lặp lại nhiều lần.

Độ lệch giữa pipelines làm một số repository có validation mới, số khác vẫn dùng quy trình cũ.

### 8.2. Reusable workflows và templates

Template dùng chung có thể chuẩn hóa:

- Terraform init/validate/plan/apply stages.
- Provider cache và dependency lock file.
- OIDC authentication và secret handling.
- Plan artifact protection và approval.
- Policy checks, notifications và concurrency groups.
- Logging, retry và failure reporting.

Ví dụ workflow consumer gọi reusable workflow theo chuẩn tổ chức:

```yaml
jobs:
  terraform:
    uses: acme-platform/ci-templates/.github/workflows/terraform.yml@v3
    with:
      working-directory: infrastructure/prod
      terraform-version: "1.9.8"
      parallelism: 5
```

Đây là ví dụ cấu trúc GitHub Actions; repository, inputs và permissions cần được định nghĩa trong reusable workflow thực tế.

### 8.3. Template cũng có chi phí

Reusable workflow cần:

- Owner và release process.
- Version pinning và changelog.
- Backward compatibility cho consumers.
- Test trên các repository/runner variations.
- Quy trình nâng cấp version và deprecation.

Template dùng chung giảm chi phí duplication nhưng tạo một dependency trung tâm. Nếu template có breaking change, nhiều pipelines có thể bị ảnh hưởng cùng lúc.

### 8.4. Không ép mọi pipeline giống hệt

Chuẩn hóa phần chung như authentication, artifact handling, policy và audit. Cho phép extension có kiểm soát cho workload đặc thù như Kubernetes, database migration hoặc network teardown.

Phân biệt customization cần thiết với copy-paste không có owner.

## 9. Tác động của số lượng quan hệ

### 9.1. Đếm edges thay vì chỉ đếm nodes

Một module được dùng bởi một workspace có ít quan hệ cần điều phối. Cùng module đó được dùng bởi 40 workspaces có thể cần 40 lần plan/approval/adoption tùy workflow.

Tương tự, một pipeline template được dùng bởi nhiều repository tạo thêm consumer edges cần version compatibility.

### 9.2. Mô hình quan hệ

```text
Reusable module A ----+---- Workspace dev ---- Pipeline dev
                     +---- Workspace stage -- Pipeline stage
                     +---- Workspace prod --- Pipeline prod

Reusable module B -------- Workspace shared -- Pipeline shared
```

Thay đổi ở module A có thể tác động nhiều workspace và pipeline. Nếu không biết các quan hệ này, estimate effort sẽ thấp hơn thực tế.

### 9.3. Dependency fan-out

Fan-out là số consumer phụ thuộc vào một thành phần. Thành phần có fan-out cao cần:

- Compatibility tests tốt hơn.
- Release notes và migration guidance rõ hơn.
- Canary rollout hoặc staged adoption.
- Deprecation window.
- Observability về version adoption.

Không nhất thiết tránh fan-out cao; cần nhận diện và quản lý nó.

### 9.4. Dependency fan-in

Fan-in là số thành phần upstream mà một workspace hoặc pipeline cần phối hợp. Fan-in cao có thể làm run phụ thuộc vào nhiều version, output contract, credentials hoặc hệ thống ngoài.

Giảm fan-in bằng cách công bố contract ổn định và chỉ truyền metadata cần thiết.

## 10. Chỉ số theo dõi maintenance burden

Không dùng một metric duy nhất. Kết hợp chỉ số về effort, reliability, change và governance.

| Chỉ số | Cách đo | Dấu hiệu cần xem xét |
|---|---|---|
| Module adoption | Số consumer theo module version | Consumer cũ tồn tại lâu |
| Upgrade lag | Thời gian từ release đến adoption | Security/bug fixes chậm tới môi trường |
| Workspace ownership coverage | Tỷ lệ workspace có owner và purpose | Workspace mồ côi |
| Drift resolution time | Thời gian từ phát hiện đến xử lý drift | State/configuration không đáng tin cậy |
| Pipeline duplication | Số workflow có logic tương tự nhưng khác nhau | Chi phí nâng cấp lặp |
| Pipeline failure rate | Failed runs trên tổng runs | CI không ổn định hoặc dependency lỗi |
| Change lead time | Từ pull request đến apply hoàn tất | Approval/coordination bottleneck |
| Change failure rate | Tỷ lệ thay đổi gây rollback/incident | Release process hoặc testing yếu |
| Toil hours | Giờ thao tác lặp lại mỗi chu kỳ | Cơ hội automation |
| Mean time to recover | Thời gian phục hồi run/state/resource | Runbook và ownership chưa đủ |

### 10.1. Đo theo xu hướng

So sánh theo tháng/quý và theo nhóm service. Một workspace có nhiều failed runs chưa chắc là vấn đề nếu đang được dùng để thử nghiệm; cần phân loại environment và mức độ quan trọng.

### 10.2. Gắn metric với owner

Mỗi chỉ số cần có owner chịu trách nhiệm và hành động khi vượt ngưỡng. Dashboard không có owner hoặc không dẫn đến quyết định sẽ chỉ tạo thêm chi phí quan sát.

## 11. Tối ưu cấu trúc để giảm chi phí

### 11.1. Module theo capability và lifecycle

Nhóm resources vào module khi chúng có cùng purpose, owner, lifecycle hoặc security contract. Tránh module quá lớn bao gồm network, database, cluster và application chỉ vì chúng cùng thuộc một sản phẩm.

### 11.2. Workspace theo ownership và blast radius

Tạo workspace boundary theo team, environment, account, compliance hoặc lifecycle. Giữ resource cần thay đổi cùng nhau trong một state khi dependency và ownership phù hợp.

### 11.3. Pipeline theo reusable stages

Tạo template dùng chung cho authentication, init, validation, plan artifact, approval và apply. Cho phép truyền inputs có schema và version rõ ràng.

### 11.4. Registry và version constraints

Dùng private module registry hoặc Git source có version/commit pinning. Tránh branch trôi nổi cho production consumer nếu cần reproducibility.

### 11.5. Inventory và catalog

Duy trì catalog cho:

- Module owner, version, source và supported Terraform/provider range.
- Workspace name, project, environment, owner và backend.
- Pipeline template version, repository và permissions.
- Consumer relationships và dependency contracts.
- Lifecycle status và ngày review.

Catalog giúp biết thành phần nào cần nâng cấp khi có security advisory hoặc provider deprecation.

## 12. Ví dụ đánh giá trước và sau khi mở rộng

### 12.1. Trạng thái ban đầu

Một nhóm platform quản lý 3 modules, 4 workspaces và 4 pipelines. Mỗi module có owner; pipeline dùng chung một template; workspace có naming và permission convention thống nhất.

Maintenance burden chủ yếu là nâng cấp provider, xử lý drift và review plan.

### 12.2. Sau khi mở rộng

Nhóm phát triển lên 18 modules, 30 workspaces và 30 pipelines. Các nhóm sản phẩm copy workflow riêng; một module network có nhiều consumers; một số workspace không có owner rõ.

Chi phí tăng do:

- Nhiều module cần release notes, tests và compatibility tracking.
- Provider upgrade phải được xác minh qua nhiều workspace.
- Workflow copies phải được sửa lặp lại.
- Team access và variables cần audit ở nhiều nơi.
- Cross-workspace dependencies làm rollout cần điều phối.
- Workspace cũ tạo state, secrets và monitoring overhead.

### 12.3. Kế hoạch giảm chi phí

1. Inventory module/workspace/pipeline và gán owner.
2. Xác định module có fan-out cao và thêm compatibility tests.
3. Gom workflow chung vào reusable template có version.
4. Retire workspace không còn consumer sau khi xác minh state/resource lifecycle.
5. Chuẩn hóa provider/CLI upgrade cadence.
6. Tạo dashboard adoption, drift, failed runs và toil.
7. Rollout thay đổi theo dev, staging và production.

### 12.4. Đo lại

So sánh effort trước/sau theo cùng chu kỳ:

- Giờ nâng cấp pipeline.
- Giờ xử lý module consumer migration.
- Số workspace không có owner.
- Failed runs và recovery time.
- Thời gian từ module release đến production adoption.

Không đánh giá thành công chỉ bằng số workflow hoặc số module giảm. Cần kiểm tra lead time, reliability và blast radius có còn phù hợp.

## 13. Quyết định tách hay gộp

| Tình huống | Hướng cân nhắc | Lý do |
|---|---|---|
| Resources có cùng lifecycle và owner | Giữ cùng root/workspace | Giảm orchestration không cần thiết |
| Team và approval khác nhau | Tách workspace/state | Quyền và blast radius rõ hơn |
| Logic lặp lại ổn định ở nhiều consumers | Tạo reusable module | Giảm duplication và chuẩn hóa contract |
| Module chỉ bọc một resource không thêm value | Giữ cấu hình đơn giản | Tránh abstraction overhead |
| Pipelines có cùng stages/security model | Dùng reusable workflow | Giảm copy-paste và drift |
| Pipeline có deployment semantics khác nhau | Extension có kiểm soát | Giữ phần chung, hỗ trợ nhu cầu riêng |
| Workspace không còn resource/owner | Decommission có kiểm soát | Giảm state, secrets và monitoring overhead |

Trước khi gộp workspace hoặc state, đánh giá state migration, resource address mapping, permissions, backend locking và rollback. Trước khi tách, xác định output contracts, dependency ordering và pipeline orchestration.

## 14. Quản trị thay đổi khi quy mô tăng

### 14.1. Upgrade calendar

Lập lịch nâng cấp Terraform CLI, providers, module versions và reusable workflows. Có cửa sổ thử nghiệm, rollout theo nhóm và deadline xử lý security fixes.

### 14.2. Compatibility policy

Định nghĩa phiên bản được hỗ trợ, thời gian deprecation và điều kiện bắt buộc nâng cấp. Không để mỗi workspace tự chọn version mà không có inventory.

### 14.3. Release channels

Có thể dùng:

- Canary consumers để thử module/provider release mới.
- Stable channel cho production workspaces.
- Emergency patch channel cho security fixes.

Release channel cần tiêu chí promote/rollback và owner rõ ràng.

### 14.4. Exception management

Workspace hoặc pipeline có thể cần exception do provider/API limitation. Exception cần:

- Lý do và owner.
- Scope cụ thể.
- Ngày hết hạn hoặc review date.
- Biện pháp bù trừ.
- Kế hoạch đưa về chuẩn.

Exception không có ngày review sẽ dễ trở thành cấu hình riêng vĩnh viễn.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Đếm số module mà bỏ qua consumers | Ước lượng thiếu effort upgrade | Theo dõi fan-out và compatibility matrix |
| Tạo workspace cho mọi resource | Nhiều state và dependency coordination | Tách theo owner/lifecycle/blast radius |
| Copy pipeline cho từng repo | Workflow drift và sửa lặp | Reusable templates có version |
| Dùng template trung tâm không có compatibility | Một thay đổi làm nhiều pipeline hỏng | Canary, version pin và migration window |
| Không gán owner workspace/module | Incident và upgrade không có người xử lý | Ownership catalog và review định kỳ |
| Không inventory module versions | Consumer cũ không được nâng cấp | Version adoption dashboard |
| Tách state chỉ để tăng tốc | Tăng output contracts và orchestration | Tách theo lifecycle và quyền thực tế |
| Gộp mọi thứ vào một state | Blast radius và review scope quá lớn | Chia theo ownership và lifecycle |
| Không đo toil | Chi phí tăng nhưng không thấy nguyên nhân | Time tracking và operational metrics |
| Giữ workspace retired | State, secret và monitoring overhead | Decommission có kiểm tra và audit |

## 16. Checklist đánh giá trước khi mở rộng

- [ ] Mỗi module có owner, purpose, source và version policy.
- [ ] Inputs/outputs có contract, validation và compatibility tests.
- [ ] Biết module nào có fan-out cao và consumer nào đang dùng version cũ.
- [ ] Mỗi workspace có owner, environment, project và lifecycle status.
- [ ] Backend/state, locking, backup và recovery được chuẩn hóa.
- [ ] Variables, secrets và provider identity có scope tối thiểu.
- [ ] Workspace permissions và approvals có convention thống nhất.
- [ ] Mỗi pipeline có owner và template version.
- [ ] Logic CI chung được tái sử dụng, ngoại lệ có lý do.
- [ ] Runner, Terraform CLI, provider cache và lock files có kế hoạch nâng cấp.
- [ ] Pipeline concurrency phù hợp với state và API quota.
- [ ] Có metric cho drift, failed runs, upgrade lag, lead time và toil.
- [ ] Cross-component dependencies được ghi trong catalog.
- [ ] Có quy trình retire module, workspace và pipeline.
- [ ] Có rollout/canary và rollback cho thay đổi dùng chung.
- [ ] Effort estimate được đối chiếu với dữ liệu thực tế theo quý.

## 17. Câu hỏi tự đánh giá

1. Module, workspace và pipeline tạo ra các loại chi phí bảo trì nào?
2. Vì sao số lượng thành phần không phản ánh đầy đủ maintenance burden?
3. Module reuse giảm duplication nhưng làm tăng loại chi phí nào?
4. Những điều kiện nào biện minh cho việc tách workspace?
5. Workspace sprawl có những dấu hiệu nào?
6. Reusable workflow giảm duplication và tạo dependency mới ra sao?
7. Fan-out và fan-in ảnh hưởng upgrade coordination như thế nào?
8. Những metric nào giúp phát hiện maintenance burden tăng?
9. Vì sao cần inventory version adoption và ownership?
10. Khi nào nên giữ resource trong root module thay vì tạo module riêng?
11. Trước khi gộp hoặc tách state cần kiểm tra điều gì?
12. Làm thế nào đánh giá lợi ích của mở rộng so với effort vận hành?

Người học sẵn sàng đánh giá khả năng mở rộng Terraform khi có thể ước lượng effort theo module, workspace, pipeline và các quan hệ giữa chúng; dùng metric thực tế để tìm bottleneck; và tổ chức reuse, isolation cùng automation theo ownership và lifecycle.
