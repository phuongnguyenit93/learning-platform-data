# Chu trình kiểm tra IaC khi có đề xuất thay đổi trong Git

Khi hạ tầng được quản lý bằng Infrastructure as Code (IaC), một thay đổi thường bắt đầu từ commit trong Git. Pull request (PR) là thời điểm nhóm xem xét mã, kiểm tra cấu hình và đánh giá tác động trước khi đưa thay đổi vào môi trường dùng chung. Tích hợp IaC với CI/CD giúp tự động hóa chu trình này: kiểm tra mã, chạy test, tạo kế hoạch thay đổi, đánh giá policy, yêu cầu phê duyệt, áp dụng đúng kế hoạch và xác minh kết quả.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, IaC mô tả trạng thái hạ tầng mong muốn, quản lý phụ thuộc, state và sai lệch cấu hình để tái tạo môi trường nhất quán. CI/CD cung cấp quy trình có thể lặp lại và truy vết cho việc thay đổi trạng thái đó. Một pipeline tốt giúp phát hiện lỗi sớm, giới hạn quyền thực thi, tránh các lần apply xung đột và lưu bằng chứng để biết chính xác mã nào đã tạo ra thay đổi nào.

## Git và CI/CD phối hợp như thế nào?

Git lưu lịch sử mã nguồn, nhánh và các đề xuất thay đổi. CI (Continuous Integration) tự động kiểm tra thay đổi khi có commit hoặc PR. CD (Continuous Delivery/Deployment) điều phối việc phát hành thay đổi đã được review và phê duyệt đến môi trường đích.

Với IaC, quy trình thường có hai giai đoạn quan trọng:

- **Trên pull request:** kiểm tra cấu hình, chạy test, tạo Terraform plan và cung cấp bằng chứng để reviewer hiểu thay đổi dự kiến. Giai đoạn này thường không được phép apply vào production.
- **Sau khi thay đổi được merge hoặc phê duyệt:** tạo kế hoạch cuối cùng cho môi trường đích, thực hiện các approval cần thiết, apply theo đúng kế hoạch đã duyệt và kiểm tra hạ tầng sau triển khai.

PR tạo ra một ranh giới review có thể truy vết: ai đề xuất, thay đổi nào được đưa vào, kiểm tra nào đã chạy và ai chấp thuận. CI/CD biến các bước kiểm tra thành quy trình nhất quán thay vì phụ thuộc vào việc từng kỹ sư nhớ chạy lệnh thủ công.

## Chu trình từ commit đến xác minh sau apply

Một chu trình tham khảo:

```mermaid
flowchart TD
    A[Commit thay đổi IaC lên branch] --> B[Mở pull request]
    B --> C[Format, validate, lint và scan]
    C --> D[Unit/module tests]
    D --> E[Khởi tạo Terraform và tạo plan]
    E --> F[Policy checks và phân tích tác động]
    F --> G[Đưa summary và bằng chứng vào PR]
    G --> H{Checks và review đạt?}
    H -- Không --> I[Sửa mã hoặc bổ sung bằng chứng]
    I --> C
    H -- Có --> J[Merge vào protected branch]
    J --> K[Tạo plan cuối cho môi trường đích]
    K --> L[Approval theo môi trường/rủi ro]
    L --> M[Apply đúng saved plan]
    M --> N[Integration, smoke và health checks]
    N --> O[Theo dõi drift và lưu bằng chứng]
```

Các bước có thể được chia thành nhiều workflow hoặc pipeline. Ví dụ, PR pipeline chạy kiểm tra và plan; release pipeline chạy plan production, approval và apply; một workflow theo lịch kiểm tra drift. Dù tổ chức theo cách nào, mỗi bước phải xác định rõ đầu vào, đầu ra, danh tính thực thi và điều kiện để chuyển sang bước tiếp theo.

## 1. Kích hoạt pipeline đúng lúc

Pipeline có thể được kích hoạt khi:

- Có commit mới trên branch đang mở PR.
- PR được mở, đồng bộ hoặc yêu cầu review lại.
- Thay đổi được merge vào branch được bảo vệ như `main`.
- Có yêu cầu phát hành hoặc phê duyệt triển khai một môi trường.
- Đến lịch kiểm tra drift hoặc kiểm tra tuân thủ định kỳ.

Trong repository lớn, có thể dùng path filter để chỉ chạy workflow khi những file liên quan đến IaC thay đổi, chẳng hạn `*.tf`, `*.tfvars`, `.terraform.lock.hcl`, module, policy hoặc script triển khai. Tuy nhiên, filter quá hẹp có thể bỏ sót thay đổi ảnh hưởng gián tiếp. Một module dùng chung thay đổi có thể tác động đến nhiều thư mục môi trường; thay đổi script hoặc policy cũng có thể làm thay đổi hành vi pipeline dù file Terraform không đổi.

Với monorepo, cần xác định quan hệ giữa module và consumer để chọn đúng phạm vi test. Nếu không thể tính chính xác tác động, chạy kiểm tra rộng hơn thường an toàn hơn bỏ sót một consumer bị ảnh hưởng.

## 2. Kiểm tra nguồn và chất lượng mã

Các bước nhanh nên chạy trước khi tạo plan:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

Ý nghĩa:

- `terraform fmt -check -recursive` kiểm tra định dạng HCL mà không sửa file.
- `terraform init -backend=false` tải provider/module cần thiết nhưng không khởi tạo backend state từ xa.
- `terraform validate` kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình.

Có thể bổ sung:

- TFLint để kiểm tra quy tắc Terraform/provider.
- Checkov, Trivy hoặc scanner tương đương để tìm cấu hình có rủi ro bảo mật.
- Kiểm tra phiên bản provider và dependency qua `.terraform.lock.hcl`.
- Unit/module test để xác minh input, output, validation và logic cấu hình.
- Kiểm tra secret để phát hiện credential bị commit nhầm.

Không nên coi `validate` pass là bằng chứng hạ tầng có thể triển khai. Lệnh này không xác minh quyền cloud, quota, trạng thái API, khả năng kết nối hay hành vi ứng dụng. Những điều đó cần plan, kiểm thử tích hợp và kiểm tra sau apply.

## 3. Khởi tạo đúng môi trường và state

Khi tạo plan cho một môi trường thật, pipeline phải biết rõ backend, workspace, account/project, region và tập biến đầu vào. Không để runner tự chọn môi trường mặc định hoặc dựa vào thông tin còn sót từ lần chạy trước.

Ví dụ các bước khái quát:

```bash
terraform init -input=false -lockfile=readonly
terraform workspace select production
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan
```

Tên workspace và cách chọn backend phải phù hợp kiến trúc repository. Một số tổ chức dùng thư mục và backend key riêng cho từng môi trường thay vì Terraform workspace; khi đó pipeline phải chọn đúng working directory và cấu hình backend tương ứng.

Khi truy cập remote state, plan có thể cần đọc state và khóa state trong thời gian thao tác. Quyền của danh tính chạy plan vì thế có thể cần đọc state, thao tác lock/unlock theo backend và đọc thuộc tính tài nguyên qua provider. Hãy cấp đúng các quyền cần thiết cho backend cụ thể; không giả định mọi plan chỉ cần quyền đọc thuần túy.

Không dùng chung một state cho các môi trường cần ranh giới quyền và vòng đời độc lập. State phải được lưu ở backend phù hợp, có kiểm soát truy cập, mã hóa và locking khi backend hỗ trợ. Pipeline cần xác định rõ state nào đang được thao tác trước khi chạy plan hoặc apply.

## 4. Tạo plan và trình bày thay đổi trong pull request

Terraform plan cho biết những hành động dự kiến dựa trên cấu hình, state và thông tin provider đọc được. Pipeline nên lưu plan để có thể xem lại:

```bash
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan
terraform show -json tfplan > tfplan.json
```

Reviewer cần thấy:

- Resource nào sẽ được tạo, cập nhật, thay thế hoặc xóa.
- Thuộc tính nào thay đổi và thay đổi có buộc replacement không.
- Có tài nguyên dữ liệu, mạng dùng chung hoặc IAM nhạy cảm không.
- Có giá trị nào chỉ biết sau apply không.
- Plan có đúng môi trường, state, commit, provider version và đầu vào không.
- Các phụ thuộc ngoài state hoặc qua script có cần kiểm tra riêng không.

Pipeline có thể đăng summary vào PR, ví dụ số resource create/update/destroy và liên kết đến report. Nên tránh đăng toàn bộ plan hoặc JSON plan vào comment nếu chúng có thể chứa giá trị nhạy cảm. Có thể lưu artifact trong kho riêng có phân quyền, thời hạn lưu và liên kết từ PR.

### Hiểu mã thoát của `terraform plan`

Nếu dùng `-detailed-exitcode`, Terraform có quy ước:

| Exit code | Ý nghĩa |
| ---: | --- |
| `0` | Plan thành công, không có thay đổi cần áp dụng |
| `1` | Có lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi được đề xuất |

Pipeline phải xử lý mã `2` như một plan hợp lệ có thay đổi cần review, không nhầm nó với lỗi. Nếu không dùng `-detailed-exitcode`, cần dựa vào kết quả lệnh và plan artifact để phân biệt no-op với plan có thay đổi.

## 5. Policy gate và kiểm tra bảo mật

Sau khi có plan, pipeline có thể chạy Policy as Code để kiểm tra các guardrail:

- Chỉ cho phép triển khai ở region đã phê duyệt.
- Chặn database hoặc storage public trái chính sách.
- Yêu cầu mã hóa cho tài nguyên lưu trữ.
- Chặn ingress quản trị từ `0.0.0.0/0` hoặc `::/0`.
- Yêu cầu tag owner, environment và cost center.
- Chặn thao tác destroy tài nguyên dữ liệu khi chưa có approval phù hợp.
- Phát hiện IAM policy cấp quyền rộng ngoài nhu cầu.

Ví dụ:

```bash
conftest test tfplan.json --policy policy/
```

Policy report nên chỉ rõ resource address, quy tắc vi phạm, mức độ và hướng xử lý. Pipeline cần phân biệt deny, warning, audit và waiver. Không biến mọi finding thành warning chỉ để PR được merge; ngoại lệ phải có phạm vi, owner, lý do và thời hạn.

Policy cần chạy trên đúng plan được review. Nếu mã, state hoặc input thay đổi và plan được tạo lại, cần chạy policy lại trên plan mới.

## 6. Review, branch protection và approval

CI chỉ cung cấp bằng chứng; người có trách nhiệm vẫn cần đánh giá những thay đổi có tác động lớn. Repository có thể dùng branch protection hoặc ruleset để yêu cầu:

- Các status check bắt buộc phải pass.
- Ít nhất một hoặc nhiều reviewer phù hợp phê duyệt.
- CODEOWNERS review cho module, policy hoặc thư mục nhạy cảm.
- Không cho phép push trực tiếp vào branch chính.
- Các cuộc thảo luận hoặc yêu cầu thay đổi phải được giải quyết.
- PR phải được cập nhật và kiểm tra lại nếu branch đích thay đổi.

Với production, approval triển khai nên gắn với môi trường hoặc saved plan cụ thể. Người review cần biết họ đang phê duyệt thay đổi nào, state nào và artifact nào sẽ được apply. Việc merge một PR không nhất thiết là phê duyệt cuối cùng để thay đổi production.

## 7. Apply đúng kế hoạch đã được phê duyệt

Một nguyên tắc quan trọng là apply đúng saved plan đã được review. Nếu pipeline tạo plan rồi đến thời điểm apply lại chạy một `terraform apply` không có plan file, Terraform có thể tính toán một plan mới dựa trên state hoặc đầu vào hiện tại. Khi đó, artifact đã review không còn là hiện vật được thực thi.

Mẫu thao tác:

```bash
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan
# Policy, review và approval diễn ra trước bước sau
terraform apply -input=false tfplan
```

Trong CI/CD, plan file được lưu thành artifact bảo vệ và chuyển sang job apply theo cơ chế có kiểm soát. Job apply phải xác minh artifact thuộc đúng commit, môi trường, phiên bản Terraform và cấu hình provider đã dùng khi tạo plan.

Saved plan có thể trở nên stale nếu state thay đổi sau khi plan được tạo. Terraform có thể từ chối apply plan cũ. Khi đó, tạo plan mới, chạy policy và review lại; không âm thầm tạo plan khác rồi apply dưới approval của plan cũ.

Một số tổ chức tạo plan ở PR để reviewer hiểu thay đổi, sau khi merge tạo một plan cuối cùng trên protected branch và yêu cầu approval cho plan cuối trước khi apply. Cách này bảo đảm kế hoạch được tính lại trên state mới nhất và approval gắn với đúng hiện vật sẽ thực thi.

## 8. Quản lý danh tính và bí mật trong pipeline

Pipeline có thể cần quyền đọc state, truy vấn cloud và áp dụng thay đổi. Không nên lưu access key dài hạn hoặc mật khẩu cloud trực tiếp trong repository.

Ưu tiên:

- OIDC hoặc workload identity để runner nhận credential ngắn hạn.
- Role riêng cho plan và apply với quyền tối thiểu phù hợp.
- Tách quyền đọc/đánh giá khỏi quyền thay đổi tài nguyên khi kiến trúc cho phép.
- Giới hạn role theo repository, branch, workflow, environment và audience.
- Dùng secret manager cho dữ liệu nhạy cảm cần thiết.
- Che giá trị nhạy cảm trong log và output; không đưa secret vào plan comment.
- Không cấp credential production cho workflow chạy mã từ pull request không đáng tin cậy.

Với PR từ fork hoặc nguồn bên ngoài, cần đặc biệt thận trọng. Không cấp secrets hoặc quyền cloud nhạy cảm cho workflow chạy mã do người ngoài kiểm soát. Không dùng cơ chế sự kiện có quyền cao để checkout và thực thi mã PR không tin cậy. Có thể chạy các kiểm tra không cần credential ở giai đoạn này, rồi tạo plan với quyền phù hợp sau khi thay đổi đến nhánh/điều kiện tin cậy.

## 9. Điều phối chạy đồng thời và khóa state

Hai pipeline cùng apply một state có thể tạo xung đột. Backend locking giúp bảo vệ state trong các thao tác được hỗ trợ, nhưng pipeline vẫn cần điều phối để tránh nhiều thay đổi cạnh tranh cùng lúc.

Nên:

- Dùng concurrency group theo state hoặc môi trường, không chỉ theo tên workflow chung.
- Giới hạn một apply đồng thời trên cùng state.
- Cho phép các môi trường/state độc lập chạy song song khi không có phụ thuộc chung.
- Không tự động hủy một apply đang chạy chỉ vì có commit mới, trừ khi có quy trình hủy an toàn đã được kiểm chứng.
- Xử lý lock timeout và stale lock theo runbook; không xóa lock tùy tiện.
- Phối hợp thứ tự giữa các pipeline khi state này cung cấp output cho state khác.

Hủy tiến trình CI không đồng nghĩa thao tác API trên cloud đã được hoàn tác. Nếu runner bị dừng giữa apply, cần kiểm tra state và tài nguyên thực tế trước khi chạy lại. Không giả định retry toàn bộ pipeline là an toàn khi trạng thái lần chạy trước chưa rõ.

## 10. Ví dụ workflow GitHub Actions ở mức tham khảo

Đoạn dưới minh họa cách chia job kiểm tra và plan cho pull request. Đây là khung tham khảo; cần thay phiên bản action, cách cài Terraform, backend, provider credential và tên thư mục theo repository thật.

```yaml
name: IaC Pull Request Checks

on:
  pull_request:
    paths:
      - "infrastructure/**"
      - "modules/**"
      - "policy/**"
      - ".github/workflows/iac.yml"

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: infrastructure
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Format check
        run: terraform fmt -check -recursive
      - name: Initialize without backend
        run: terraform init -backend=false -input=false -lockfile=readonly
      - name: Validate
        run: terraform validate

  plan:
    needs: validate
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Configure trusted plan identity
        run: echo "Configure short-lived cloud identity and backend access here"
      - name: Create plan
        working-directory: infrastructure
        run: |
          terraform init -input=false -lockfile=readonly
          terraform plan -input=false -out=tfplan
          terraform show -no-color tfplan > plan.txt
          terraform show -json tfplan > tfplan.json
      - name: Evaluate policies
        working-directory: infrastructure
        run: conftest test tfplan.json --policy ../policy
```

Khung này chưa phải workflow production hoàn chỉnh: bước cấu hình identity là chỗ giữ chỗ; job plan cần được cấp quyền state/provider phù hợp và không được dùng credential production cho PR không đáng tin cậy. Nếu lưu plan artifact, cần bổ sung bước upload/download an toàn với thời hạn lưu và quyền truy cập giới hạn. Không đăng `tfplan.json` công khai vì nội dung có thể chứa dữ liệu nhạy cảm.

Trong workflow thực tế, cần bổ sung job apply riêng chỉ chạy sau merge/approval, xác minh artifact và môi trường, apply đúng saved plan, rồi chạy integration/smoke test. Production credentials nên được cấp thông qua environment hoặc cơ chế OIDC chỉ cho workflow/branch đã được tin cậy.

## 11. Kiểm tra sau apply và xử lý thất bại

Apply thành công chỉ cho biết Terraform đã hoàn tất các thao tác mà provider báo cáo. Pipeline cần kiểm tra thêm:

- Resource ID và thuộc tính quan trọng qua API hoặc provider.
- DNS, route, firewall và kết nối từ đúng network path.
- IAM/identity bằng positive và negative access test.
- Health endpoint, smoke test và luồng nghiệp vụ cơ bản.
- Log, metric, error rate và latency trong khoảng quan sát phù hợp.
- Tài nguyên tạm đã được dọn dẹp nếu pipeline tạo môi trường test.

Nếu kiểm tra sau triển khai thất bại, cần xác định liệu vấn đề nằm ở cấp phát, readiness, cấu hình, quyền hay ứng dụng. Dùng runbook để rollback hoặc phục hồi. Không tự động xóa mọi tài nguyên vừa tạo nếu có thể làm mất dữ liệu hoặc khiến hệ thống khó phục hồi hơn.

Mỗi lần chạy cần lưu run ID, commit SHA, môi trường, workspace/state identity, Terraform/provider version, plan artifact, policy result, approval, apply result và test report. Artifact có thể chứa thông tin nhạy cảm nên phải được bảo vệ và lưu theo thời hạn đã định.

## 12. Phát hiện drift sau phát hành

Hạ tầng có thể bị thay đổi ngoài Git bởi thao tác console, script khác hoặc một controller khác. Để phát hiện sai lệch, có thể chạy plan định kỳ hoặc dùng dịch vụ compliance/configuration monitoring.

Một workflow drift thường:

1. Chọn đúng state và môi trường.
2. Khởi tạo provider và xác thực bằng danh tính chỉ có quyền cần thiết.
3. Chạy plan/refresh theo chính sách.
4. Phân loại drift theo mức độ và tài nguyên bị ảnh hưởng.
5. Gửi cảnh báo hoặc tạo ticket cho owner.
6. Đưa thay đổi hợp lệ ngoài băng vào mã, hoặc lập kế hoạch khôi phục trạng thái mong muốn.

Không nên tự động apply mọi drift mà không hiểu nguồn gốc. Một thay đổi thủ công có thể là biện pháp ứng phó sự cố đang được thực hiện; tự động ghi đè nó có thể làm tình hình xấu hơn. Cần có quy trình xác nhận owner và điều phối trước remediation.

## 13. Những lỗi thường gặp khi tích hợp IaC với CI/CD

- **Apply trực tiếp từ pull request:** mã chưa được review có thể thay đổi môi trường thật.
- **Chỉ chạy validate:** pipeline không phát hiện hành động destroy, policy vi phạm hoặc lỗi tích hợp.
- **Apply một plan khác với plan đã review:** approval mất liên hệ với hiện vật thực thi.
- **Dùng credential production cho PR từ fork:** mã không tin cậy có thể lấy hoặc lạm dụng quyền.
- **Cho phép nhiều apply cùng state:** dễ tạo cạnh tranh và xung đột state.
- **Hủy apply khi có commit mới:** runner có thể dừng nhưng thao tác cloud vẫn tiếp tục.
- **Bỏ qua plan stale:** state mới có thể khiến kế hoạch cũ không còn đúng.
- **Đưa plan/state vào log hoặc artifact công khai:** có thể làm lộ dữ liệu nhạy cảm.
- **Path filter thiếu module phụ thuộc:** thay đổi module dùng chung nhưng consumer không được kiểm tra.
- **Không kiểm tra sau apply:** hạ tầng được tạo nhưng dịch vụ có thể chưa sẵn sàng.
- **Tự động sửa drift không có owner:** có thể ghi đè thay đổi ứng phó sự cố hoặc ngoại lệ đã được duyệt.

## Bài tập tự kiểm tra

Một PR thay đổi module mạng dùng chung và cập nhật cấu hình production. Hãy thiết kế chu trình CI/CD đáp ứng các điều kiện:

1. Mỗi PR phải chạy format, validate, lint, test module và security scan.
2. Terraform plan phải được tạo trên đúng state và hiển thị được các hành động create/update/replace/destroy.
3. Policy phải chặn public database và ingress quản trị từ Internet.
4. Reviewer phải phê duyệt đúng plan cuối cùng sẽ được apply.
5. Production apply phải dùng danh tính ngắn hạn, có quyền tối thiểu và không chạy từ PR không tin cậy.
6. Không có hai apply đồng thời trên cùng state.
7. Sau apply phải kiểm tra kết nối, health và drift.

Hãy chỉ rõ mỗi bước chạy ở sự kiện nào, đầu vào/đầu ra là gì, ai có quyền thực thi và artifact nào cần lưu. Đặc biệt, giải thích cách xử lý khi state thay đổi sau lúc plan được review hoặc runner bị hủy giữa apply.

Gợi ý: chạy kiểm tra không cần credential trên PR; tạo plan với quyền backend/provider giới hạn và lưu artifact bảo vệ; chạy policy trên đúng plan; dùng branch protection và approval cho protected branch/environment; tạo plan cuối nếu cần sau merge; apply đúng saved plan bằng OIDC/workload identity; điều phối concurrency theo state; sau đó chạy integration/smoke test và lưu report. Nếu plan stale, tạo và review lại; nếu apply bị gián đoạn, kiểm tra state và tài nguyên thực tế trước khi retry.

Tích hợp CI/CD giúp biến thay đổi IaC thành một chu trình có thể kiểm tra và truy vết từ Git đến hạ tầng đang chạy. Khi pipeline xác định đúng môi trường, chạy các kiểm tra phù hợp, đánh giá plan và policy, dùng danh tính tối thiểu, apply đúng kế hoạch đã duyệt và xác minh sau triển khai, nhóm có thể thay đổi hạ tầng an toàn và nhất quán hơn.
