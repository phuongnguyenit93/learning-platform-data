# Thiết kế pipeline Terraform từ pull request đến thay đổi hạ tầng

## 1. Vai trò của CI/CD trong quản lý hạ tầng

Terraform biến cấu hình HCL thành các thay đổi có thể kiểm tra và thực thi trên hạ tầng. Khi nhiều người cùng sửa cấu hình, chạy plan và apply từ máy cá nhân dễ dẫn đến thiếu review, dùng sai credential, áp dụng nhầm môi trường hoặc ghi state đồng thời.

CI/CD đưa quy trình đó vào một luồng có kiểm soát. Mỗi thay đổi đi qua các bước kiểm tra tự động, tạo plan, review, approval và apply. Pipeline cũng ghi lại commit, người thực hiện, môi trường, kết quả và trạng thái triển khai để nhóm có thể truy vết.

Một pipeline Terraform tốt cần bảo đảm:

- Mọi thay đổi HCL đều được kiểm tra trước khi merge.
- Người review nhìn thấy tác động hạ tầng trước khi apply.
- Apply dùng đúng cấu hình và kế hoạch đã được phê duyệt.
- Credential chỉ được cấp cho job và môi trường cần thiết.
- State backend được truy cập có kiểm soát và có locking.
- Các lần chạy cùng state được điều phối để tránh xung đột.
- Thay đổi production có approval và audit.
- Lỗi một phần được điều tra dựa trên state và plan mới, không retry mù.

Pipeline không thay thế Terraform state, provider, policy hoặc trách nhiệm review. Nó kết nối các cơ chế này thành quy trình triển khai lặp lại được.

## 2. Luồng từ pull request đến hạ tầng

Một luồng phổ biến gồm các giai đoạn:

1. Developer tạo branch và thay đổi HCL.
2. Pull request kích hoạt kiểm tra tĩnh.
3. CI xác minh format, cấu trúc, module/provider và policy.
4. Pipeline tạo plan cho đúng root module và môi trường.
5. Reviewer kiểm tra plan và các cảnh báo.
6. Người có thẩm quyền approval.
7. Apply job tải đúng plan và thực thi.
8. Pipeline lưu kết quả, cập nhật trạng thái và thông báo.
9. Job định kỳ kiểm tra drift hoặc các điều kiện vận hành.

~~~mermaid
flowchart TD
    A["Developer tạo branch"] --> B["Pull request"]
    B --> C["Format / validate / lint / policy"]
    C --> D{"Static checks đạt?"}
    D -->|Không| E["Trả lỗi về PR"]
    D -->|Có| F["Plan đúng root module và environment"]
    F --> G["Review plan"]
    G --> H{"Approval"}
    H -->|Từ chối| I["Yêu cầu sửa hoặc đóng PR"]
    H -->|Chấp thuận| J["Apply job lấy đúng plan"]
    J --> K["Xác minh identity, workspace và artifact"]
    K --> L["terraform apply"]
    L --> M["Audit, kết quả và thông báo"]
~~~

Sơ đồ thể hiện luồng tổng quát. Mỗi nền tảng CI/CD có cách biểu diễn job, approval, artifact và environment khác nhau. Điều quan trọng là các cổng kiểm soát phải được giữ nguyên khi chuyển sang công cụ cụ thể.

## 3. Phân biệt các loại pipeline job

Không nên gom tất cả lệnh Terraform vào một job có quyền rộng. Chia job theo mục đích giúp giới hạn credential và xác định trách nhiệm.

| Job | Mục đích | Quyền thường cần |
|---|---|---|
| Static validation | Format, validate, lint và kiểm tra policy tĩnh | Không cần quyền apply cloud |
| Plan | Đọc state, refresh và tính thay đổi dự kiến | Quyền đọc provider API và backend/locking theo yêu cầu |
| Review | Hiển thị plan summary và nhận approval | Đọc nội dung review theo quyền |
| Apply | Thực hiện saved plan đã duyệt | Quyền ghi state và thay đổi resource trong phạm vi |
| Drift detection | Tạo plan định kỳ để phát hiện sai khác | Quyền đọc provider API và truy cập state |
| Cleanup/test | Dọn tài nguyên test hoặc ephemeral environment | Quyền xóa đúng phạm vi test |

Plan không phải lúc nào cũng chỉ cần quyền read-only tuyệt đối. Backend có thể cần tạo lock record hoặc cập nhật metadata khi chạy plan; provider/data source cũng có thể cần các quyền đọc cụ thể. Hãy thiết kế policy theo hành vi backend/provider thật.

## 4. Ranh giới tin cậy của pull request

Pull request là điểm bắt đầu của quy trình, nhưng mã trong PR chưa chắc đã đáng tin. Contributor có thể thay đổi HCL, provider source, module source, provisioner, external data source hoặc chính file workflow.

Một số thành phần có thể thực thi mã hoặc gọi dịch vụ bên ngoài trong quá trình pipeline:

- Provider plugin được tải và chạy trên runner.
- Module có thể gọi provider, data source hoặc chứa provisioner.
- External data source có thể chạy chương trình bên ngoài.
- `local-exec` và `remote-exec` có thể thực thi lệnh.
- Script CI có thể xử lý dữ liệu do PR cung cấp.
- Workflow thay đổi có thể xin token hoặc truy cập secret nếu quyền được cấp rộng.

Vì vậy, job chạy mã PR không tin cậy không nên nhận production credential, quyền đọc state nhạy cảm hoặc quyền apply. Với PR từ fork, thường chỉ chạy kiểm tra tĩnh không có secret; nếu cần plan có provider thật, phải có trust model riêng và quyền tối thiểu được đánh giá kỹ.

Không cấp credential chỉ vì một PR cần kết quả plan. Có thể dùng mock provider, validation không cần backend hoặc một môi trường test cô lập để kiểm tra phần lớn logic trước.

## 5. Kiểm tra tĩnh trong pull request

Các bước cơ bản thường gồm:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false -input=false
terraform validate
~~~

- `fmt -check` phát hiện file chưa theo format chuẩn.
- `init -backend=false` tải provider/module nhưng không khởi tạo backend từ xa.
- `validate` kiểm tra cú pháp và tính nhất quán cấu hình.

Có thể bổ sung:

- Lint HCL và quy ước naming.
- Kiểm tra version constraints.
- Kiểm tra provider source và lock file.
- Phân tích security posture của resource.
- Kiểm tra policy về encryption, public access, network ingress và IAM.
- Phát hiện secret vô tình được commit.
- Kiểm tra module source và dependency đã pin.

Static checks giúp phát hiện lỗi sớm, nhưng không chứng minh plan hoặc apply sẽ thành công trên cloud. Chúng cũng không thay thế review các thay đổi có tác động thực tế.

## 6. Provider và module dependency trong CI

Pipeline cần dùng cùng dependency selection đã được review. Root module nên commit `.terraform.lock.hcl` để các runner chọn provider version nhất quán.

Trước khi chạy plan/apply, kiểm tra:

- Terraform CLI version nằm trong `required_version`.
- Provider source address đúng namespace.
- Provider constraints giao nhau giữa root và child modules.
- Lock file được commit và không bị thay đổi ngoài ý muốn.
- Module Registry version hoặc Git ref có thể tái tạo.
- CI không chạy `terraform init -upgrade` tùy tiện trong job triển khai.

Thông thường, plan và apply dùng cùng commit cùng lock file. Nếu dependency thay đổi sau khi plan được tạo, cần tạo plan mới và review lại.

Không tải module từ branch mutable như `main` trong production nếu cần tái tạo chính xác. Dùng Registry version hoặc Git ref bất biến theo chính sách repository.

## 7. Chọn root module, backend và workspace chính xác

Một repository có thể chứa nhiều root module: network, database, application hoặc từng môi trường. Mỗi job phải chạy từ đúng thư mục root module.

Cần xác định:

- Root module path.
- Backend type và backend configuration.
- Workspace hoặc state key.
- Cloud account/project/subscription.
- Region hoặc location.
- Environment.
- Provider aliases nếu có.

Không dựa vào tên branch để suy đoán state đích. Pipeline nên có mapping rõ ràng giữa root module và môi trường.

Ví dụ:

~~~text
infra/
  network/
    environments/
      dev/
      prod/
  application/
    environments/
      staging/
      prod/
~~~

Nếu mỗi thư mục là root module riêng, plan/apply job cần khởi tạo backend và chọn workspace đúng với thư mục đang chạy. Việc checkout đúng commit nhưng dùng sai workspace vẫn có thể tác động nhầm môi trường.

## 8. Plan job và saved plan

Plan job tính toán thay đổi và lưu kế hoạch để reviewer kiểm tra:

~~~bash
terraform init -input=false
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan > tfplan-review.txt
~~~

Saved plan giúp apply job thực hiện đúng kế hoạch đã được review:

~~~bash
terraform apply -input=false tfplan
~~~

Nếu apply job chạy plan mới, kết quả có thể khác với plan đã được reviewer phê duyệt. Khi quy trình yêu cầu apply đúng plan, phải chuyển cùng saved plan từ plan job sang apply job và xác minh nguồn gốc.

Plan artifact có thể chứa dữ liệu nhạy cảm. Cần giới hạn quyền đọc, mã hóa, gắn artifact với run ID/commit/workspace, kiểm tra integrity và đặt thời hạn sử dụng. Không commit plan hoặc state vào Git.

Chủ đề lưu plan artifact có kiểm soát truy cập và TTL cần được thực hiện như một chính sách riêng của pipeline; đây là một cổng bảo mật quan trọng giữa review và apply.

## 9. Review plan có ý nghĩa

Một plan review không chỉ đọc dòng tổng kết số lượng resource. Reviewer cần xác định thay đổi có phù hợp với mục tiêu PR và rủi ro của môi trường không.

Các điểm cần xem:

- Resource nào được tạo, cập nhật, thay thế hoặc xóa?
- Có thay đổi nào ngoài phạm vi PR không?
- Có resource production hoặc shared infrastructure bị tác động không?
- Có thuộc tính nào thay đổi do default provider hoặc module?
- Có public network exposure, IAM privilege hoặc encryption setting thay đổi không?
- Có dữ liệu hoặc resource state nhạy cảm bị ảnh hưởng không?
- Có dependency nào bị thay đổi thứ tự hoặc thay thế?
- Plan có chứa unknown value quan trọng cần xác minh sau apply không?

Đặc biệt chú ý ký hiệu replacement và deletion. Một thay đổi nhỏ trong HCL có thể khiến resource bị thay thế, dẫn đến downtime hoặc mất dữ liệu nếu không có migration plan.

Reviewer cần hiểu cả mục tiêu kỹ thuật lẫn tác động vận hành. Không nên approval chỉ vì plan không có lỗi cú pháp.

## 10. Approval và protected environment

Approval nên được đặt tại ranh giới có rủi ro phù hợp. Thay đổi dev có thể tự động apply sau khi kiểm tra đạt; production thường cần reviewer hoặc approver độc lập.

Có thể dùng:

- Protected branch và required status checks.
- CODEOWNERS cho thư mục hạ tầng nhạy cảm.
- Environment protection với reviewer được chỉ định.
- Change window cho production.
- Approval theo loại resource hoặc blast radius.
- Quy tắc từ chối khi plan có destroy/replace vượt ngưỡng.
- Tách người tạo plan và người phê duyệt khi yêu cầu segregation of duties.

Approval phải gắn với commit, run và plan được review. Nếu code, input, dependency hoặc plan thay đổi sau approval, cần review lại.

Không để người sửa workflow tự động bỏ qua approval gate của production. Quyền sửa pipeline và quyền phê duyệt production là một phần của trust boundary.

## 11. Apply job chỉ thực hiện kế hoạch đã được duyệt

Apply job nên:

1. Chạy từ đúng commit SHA.
2. Dùng cùng Terraform CLI và dependency lock file.
3. Khởi tạo đúng backend và workspace.
4. Tải saved plan từ đúng run/attempt.
5. Kiểm tra artifact digest và approval record.
6. Xác minh environment và identity.
7. Chạy apply với plan file.
8. Lưu kết quả và audit metadata.

Ví dụ:

~~~bash
terraform init -input=false
terraform apply -input=false tfplan
~~~

Không chạy `terraform apply -auto-approve` trên production mà không có một approval gate độc lập được kiểm soát. Khi apply saved plan, lệnh đã có kế hoạch cụ thể; approval cần xảy ra trước khi job thực thi.

Nếu apply job phải tạo plan mới vì artifact mất hoặc plan stale, quay lại bước review. Không dùng plan mới mà vẫn giữ approval cũ.

## 12. Short-lived credentials và least privilege

CI runner không nên lưu static access key có quyền rộng. Ưu tiên OIDC hoặc workload identity federation để job nhận credential ngắn hạn sau khi cloud xác minh issuer và claims.

Trust policy nên giới hạn:

- Repository hoặc project.
- Branch/ref hoặc tag.
- Workflow hoặc job nếu nền tảng hỗ trợ.
- Protected environment.
- Audience.
- Event type.
- Thời lượng session.

Tách quyền theo nhiệm vụ:

| Identity | Quyền chính |
|---|---|
| Static validation | Không cần cloud credential |
| Plan | Đọc provider API và state backend/locking theo yêu cầu |
| Apply | Thay đổi resource và ghi state trong phạm vi được giao |
| Drift detection | Đọc hạ tầng và state, gửi cảnh báo |
| Test cleanup | Xóa resource test theo tag hoặc project riêng |

Provider credentials và backend credentials là hai luồng xác thực riêng. Một role có thể được dùng cho cả hai nếu được thiết kế có chủ đích, nhưng phải cấp đúng quyền cho state storage/locking và cloud resource.

## 13. State locking và concurrency trong pipeline

Hai apply chạy đồng thời trên cùng state có thể gây race condition, plan stale hoặc ghi đè state. Backend locking bảo vệ state trong các thao tác được hỗ trợ, nhưng pipeline vẫn cần điều phối ở cấp job.

Nên:

- Dùng concurrency group theo backend + state key/workspace.
- Chỉ cho một apply cùng lúc trên một state.
- Cho phép plan song song nếu phù hợp, nhưng xử lý plan stale khi state đổi.
- Không tắt locking bằng `-lock=false` để tránh chờ.
- Dùng `-lock-timeout` phù hợp với thời gian chờ.
- Điều tra lock cũ trước khi force-unlock.
- Tránh hai root module quản lý cùng một remote object.

Một concurrency key chỉ theo branch thường chưa đủ. Hai branch khác nhau vẫn có thể ghi cùng production state. Khóa nên dựa trên identity của state, không chỉ tên branch.

State locking không thay thế approval hoặc artifact validation. Nó bảo vệ thao tác state, còn pipeline controls bảo vệ ai được chạy và plan nào được áp dụng.

## 14. Môi trường độc lập và promotion

Một thay đổi có thể được triển khai qua dev, staging rồi production. Tuy nhiên, mỗi môi trường có state, credential, variables và có thể cả provider context khác nhau.

Có thể dùng cùng source commit nhưng cần plan riêng cho mỗi môi trường:

1. Merge thay đổi đã review.
2. Tạo plan cho dev.
3. Apply và kiểm tra dev.
4. Tạo plan mới cho staging.
5. Review và apply staging.
6. Tạo plan production trên production state.
7. Review/approval production.
8. Apply saved plan production.

Không tái sử dụng saved plan staging cho production. Saved plan gắn với state và context lúc tạo, không phải một gói cấu hình có thể chuyển tự do giữa các môi trường.

Promotion nên giữ cùng source revision nhưng tạo kế hoạch mới theo từng state. Điều này giúp reviewer nhìn thấy tác động thực tế của từng môi trường.

## 15. Ví dụ cấu trúc GitHub Actions

Ví dụ sau mô tả các job cơ bản. Cần thay action version, credential federation, backend, environment và điều kiện approval theo hệ thống thật.

~~~yaml
name: Terraform CI

on:
  pull_request:
    paths:
      - "infra/**"
      - ".github/workflows/terraform.yml"
  push:
    branches:
      - main
    paths:
      - "infra/**"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5
      - name: Format check
        working-directory: infra/network
        run: terraform fmt -check -recursive
      - name: Init without backend
        working-directory: infra/network
        run: terraform init -backend=false -input=false
      - name: Validate
        working-directory: infra/network
        run: terraform validate

  plan:
    if: github.event_name == 'push' || github.event_name == 'workflow_dispatch'
    needs: validate
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5
      - name: Configure short-lived cloud identity
        run: echo "Configure OIDC federation for the plan role"
      - name: Plan
        working-directory: infra/network
        run: |
          terraform init -input=false
          terraform plan -input=false -out=tfplan
      - name: Upload saved plan
        uses: actions/upload-artifact@v4
        with:
          name: terraform-plan-${{ github.run_id }}-${{ github.run_attempt }}
          path: infra/network/tfplan
          retention-days: 2

  apply:
    if: github.event_name == 'push' || github.event_name == 'workflow_dispatch'
    needs: plan
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5
      - name: Configure short-lived cloud identity
        run: echo "Configure OIDC federation for the apply role"
      - name: Download plan
        uses: actions/download-artifact@v4
        with:
          name: terraform-plan-${{ github.run_id }}-${{ github.run_attempt }}
          path: infra/network
      - name: Initialize
        working-directory: infra/network
        run: terraform init -input=false
      - name: Apply reviewed plan
        working-directory: infra/network
        run: terraform apply -input=false tfplan
~~~

Đây là skeleton minh họa luồng, chưa phải workflow production hoàn chỉnh. Bước cấu hình identity cần được thay bằng action hoặc lệnh federation thật; artifact cần digest/provenance và approval gắn đúng nội dung. Trong hệ thống thật, cũng cần bảo đảm apply job chạy sau approval, không chỉ dựa vào tên job hoặc việc workflow được kích hoạt từ `main`.

Không nên dùng mẫu này nguyên trạng cho mọi repository. Cần thêm path mapping cho các root module, concurrency group theo state, policy check, branch protection, action pinning và xử lý lỗi.

## 16. Xử lý thay đổi theo path trong monorepo

Một repository có thể chứa nhiều root module. Nếu mỗi PR chỉ thay đổi một phần, pipeline có thể xác định root module bị ảnh hưởng để chạy kiểm tra tương ứng.

Ví dụ:

~~~text
infra/
  network/
  database/
  applications/
    billing/
    catalog/
~~~

Có thể dùng path filter để quyết định job nào cần chạy. Nhưng dependency phải được tính đến: thay đổi module dùng chung có thể ảnh hưởng nhiều root module dù file root module không thay đổi.

Quy trình nên:

- Xác định file thay đổi.
- Xác định module phụ thuộc.
- Chạy fmt/validate cho mọi root module liên quan.
- Tạo plan cho từng state bị ảnh hưởng.
- Tránh gộp nhiều state vào một apply job không có ranh giới rõ.
- Ghi rõ root module và workspace trong kết quả PR.

Không nên bỏ qua kiểm tra của một root module chỉ vì file trực tiếp của nó không thay đổi nếu dependency dùng chung đã thay đổi.

## 17. Drift detection và pipeline định kỳ

Drift xảy ra khi hạ tầng thực tế khác với trạng thái mà Terraform configuration/state mô tả, ví dụ có người sửa cloud console hoặc một controller bên ngoài thay đổi thuộc tính.

Pipeline có thể chạy plan định kỳ để phát hiện drift:

~~~bash
terraform init -input=false
terraform plan -detailed-exitcode -input=false
~~~

Với `-detailed-exitcode`:

- Exit code 0: không có thay đổi trong plan.
- Exit code 1: lỗi khi tạo plan.
- Exit code 2: có thay đổi được phát hiện.

Job drift nên phân biệt exit code 2 với lỗi thực thi. Không tự động apply mọi thay đổi được phát hiện: drift có thể là thay đổi khẩn cấp, thay đổi do autoscaling hoặc một thao tác ngoài băng cần điều tra.

Thông thường, drift job tạo cảnh báo hoặc issue cho owner. Nhóm xác định thay đổi nào cần đưa vào HCL, thay đổi nào cần revert, và controller nào có ownership hợp lệ.

## 18. Policy-as-code và guardrails

Ngoài review thủ công, pipeline có thể kiểm tra policy trên cấu hình hoặc JSON plan.

Ví dụ guardrails:

- Không cho phép storage bucket public ngoài ngoại lệ.
- Yêu cầu encryption at rest.
- Không mở SSH/RDP cho toàn Internet.
- Không cấp wildcard admin permission cho workload.
- Production database phải có backup và deletion protection.
- Resource bắt buộc có owner, environment và cost-center tags.
- Không cho phép destroy một số resource quan trọng nếu thiếu approval bổ sung.

Policy có thể chạy trước plan trên HCL hoặc sau plan trên JSON representation. Kiểm tra plan giúp đánh giá thay đổi thực tế mà Terraform dự kiến.

Policy failure nên trả thông báo có thể hành động: resource address, thuộc tính vi phạm và cách khắc phục. Ngoại lệ cần có owner, lý do và thời hạn, tránh biến policy thành một tập rule có thể bỏ qua tùy tiện.

## 19. Test trong pipeline

Terraform test có thể bổ sung vào PR workflow:

- Plan tests kiểm tra input, resource arguments và nhánh cấu hình.
- Mock provider tests giúp kiểm tra logic nhanh mà không gọi cloud thật qua provider mock.
- Apply integration tests xác minh hành vi provider thật trên sandbox.

Không chạy apply tests trên production. Apply test có thể tạo tài nguyên thật, phát sinh chi phí và cần quyền cleanup. Hãy dùng project/account riêng, giới hạn quota, tag nhận diện và theo dõi tài nguyên còn sót.

Một chiến lược cân bằng thường chạy fmt/validate/plan/mock tests trên PR, còn apply integration tests chạy theo lịch hoặc trước release trên môi trường cô lập.

## 20. Xử lý lỗi apply và triển khai một phần

Terraform apply có thể thất bại sau khi một số resource đã được tạo hoặc cập nhật. Không nên giả định một lần apply lỗi sẽ rollback toàn bộ thay đổi.

Khi job apply thất bại:

1. Giữ lại log và run metadata.
2. Xác định backend/workspace và lock state.
3. Kiểm tra trạng thái state hiện tại.
4. Xác minh resource thực tế trên provider.
5. Điều tra lỗi permission, quota, API, dependency hoặc timeout.
6. Tạo plan mới từ state hiện tại.
7. Review thay đổi còn lại.
8. Chỉ tiếp tục apply sau khi có approval phù hợp.

Không retry saved plan cũ một cách mù quáng. State có thể đã được cập nhật một phần và plan có thể stale. Không dùng `terraform state rm` hoặc sửa state để che lỗi nếu chưa xác định ownership và remote identity.

Rollback hạ tầng cũng không đồng nghĩa revert commit Git. Revert HCL có thể tạo ra một plan khác; cần review plan mới và quyết định rõ thao tác phục hồi.

## 21. Observability và audit của pipeline

Một lần chạy cần có đủ thông tin để nhóm trả lời: ai triển khai, commit nào, môi trường nào, plan nào được duyệt và kết quả ra sao?

Nên ghi nhận:

- Repository, commit SHA, branch/ref.
- Workflow, job, run ID và attempt.
- Root module path.
- Terraform CLI version và provider lock file revision.
- Backend/workspace/state key hoặc định danh môi trường.
- Plan summary và artifact digest.
- Approval identity và thời điểm.
- Apply identity/role và session.
- Kết quả apply, thời gian và lỗi.
- Thông tin drift hoặc cảnh báo policy.

Không đưa credential, secret, raw state hoặc binary plan vào log thông thường. Lưu artifact và audit metadata theo retention khác nhau: binary plan cần TTL ngắn, còn metadata triển khai có thể được giữ lâu hơn theo yêu cầu kiểm toán.

Thông báo sau deploy nên có trạng thái rõ ràng, môi trường, commit và liên kết tới run record. Tránh chỉ gửi thông báo “success” mà không chỉ ra thay đổi nào đã được thực hiện.

## 22. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách cải thiện |
|---|---|---|
| Apply trực tiếp từ mọi PR | Mã chưa tin cậy có thể thay đổi hạ tầng | PR chỉ kiểm tra; apply qua protected workflow |
| PR fork nhận production credential | Có thể đọc state hoặc gọi API cloud | Chặn secret/OIDC cho mã không tin cậy |
| Một job vừa plan vừa apply với quyền admin | Khó kiểm soát approval và blast radius | Tách job và identity theo nhiệm vụ |
| Apply tạo plan mới sau review | Nội dung thực thi khác nội dung đã duyệt | Apply đúng saved plan |
| Không pin CLI/provider/module | Kết quả giữa runner khác nhau | Khóa version và commit lock file |
| Dùng artifact tên latest | Apply có thể lấy nhầm plan | Gắn artifact với run ID/attempt |
| Không concurrency theo state | Hai apply cùng state có thể xung đột | Dùng concurrency key theo state identity |
| Dùng plan staging cho production | Sai backend và state context | Plan riêng cho từng môi trường |
| Tự động apply drift không phân loại | Có thể ghi đè thay đổi khẩn cấp hoặc controller | Tạo cảnh báo và review drift |
| Retry plan cũ sau apply lỗi | State có thể đã thay đổi | Kiểm tra state và tạo plan mới |
| Dùng static cloud key dài hạn | Credential dễ bị lộ và khó thu hồi | OIDC/workload identity và session ngắn |
| Không lưu audit metadata | Khó điều tra thay đổi | Liên kết run, commit, approval và apply result |

## 23. Checklist thiết kế pipeline

**Pull request và trust**

- PR có chạy format, validate và lint không?
- Mã từ fork có bị giới hạn khỏi credential và state nhạy cảm không?
- Workflow thay đổi có được review như code hạ tầng không?
- Có CODEOWNERS hoặc required review cho thư mục nhạy cảm không?

**Plan và review**

- Plan chạy đúng root module, backend và workspace không?
- Terraform CLI/provider/module version có được kiểm soát không?
- Reviewer thấy create/update/replace/delete và policy warnings không?
- Plan artifact có access control, integrity và retention không?
- Approval có gắn với đúng commit và plan không?

**Apply**

- Apply job có chạy từ đúng commit không?
- Apply có dùng saved plan đã duyệt không?
- Identity có short-lived credential và least privilege không?
- Production có protected environment và approval không?
- Concurrency có khóa theo state identity không?

**Vận hành**

- Có xử lý plan stale và apply failure không?
- Có drift detection định kỳ không?
- Có audit record và thông báo kết quả không?
- Có runbook phục hồi state và hạ tầng không?
- Có test sandbox và cleanup phù hợp không?

## 24. Ghi nhớ

Pipeline Terraform nối pull request, kiểm tra tĩnh, plan, review, approval và apply thành một quy trình có thể lặp lại và kiểm toán. PR không tin cậy chỉ nên chạy các bước không cần secret hoặc quyền production. Plan job cần đúng backend/provider access; apply job chỉ nên thực thi saved plan đã được review, trên đúng commit, workspace và môi trường.

Hãy tách identity theo nhiệm vụ, dùng OIDC/workload identity và quyền tối thiểu, khóa concurrency theo state, tạo plan riêng cho từng môi trường và kiểm tra drift định kỳ. Khi apply lỗi, state có thể đã thay đổi một phần; hãy xác minh state và tạo plan mới trước khi tiếp tục. Một pipeline tốt không chỉ tự động hóa lệnh Terraform mà còn bảo vệ ranh giới tin cậy, quyền truy cập, nội dung được phê duyệt và khả năng truy vết mọi thay đổi hạ tầng.
