# Lưu plan artifact có kiểm soát truy cập và thời hạn sử dụng

## 1. Vì sao saved plan cần được bảo vệ?

Trong quy trình Terraform CI/CD, job plan tạo ra một bản kế hoạch để reviewer kiểm tra trước khi job apply thực hiện thay đổi. Khi muốn bảo đảm apply đúng nội dung đã được review, pipeline có thể lưu saved plan thành artifact, chuyển artifact đó sang job apply và yêu cầu approval trước khi triển khai.

Saved plan là dữ liệu nhạy cảm. Tệp plan nhị phân có thể chứa giá trị cấu hình, giá trị nhạy cảm, dữ liệu đọc từ provider và thông tin chi tiết về hạ tầng. Việc Terraform đánh dấu một biến là `sensitive` giúp che giá trị trong một số giao diện hiển thị, nhưng không mã hóa tệp plan.

Nếu artifact bị tải xuống bởi người không có thẩm quyền, họ có thể đọc được thông tin về hạ tầng hoặc dữ liệu bí mật được đưa vào plan. Nếu artifact bị thay thế, job apply có thể thực thi một kế hoạch khác với nội dung reviewer đã phê duyệt.

Vì vậy, plan artifact cần được quản lý như một bản ghi triển khai có kiểm soát:

- Chỉ đúng người và job được phép mới có thể tải artifact.
- Artifact phải gắn với đúng commit, run, workspace và môi trường.
- Nội dung được review phải là chính nội dung được apply.
- Artifact có thời hạn lưu trữ ngắn, phù hợp với cửa sổ approval.
- Artifact hết hạn, bị thay thế hoặc plan trở nên stale thì phải tạo plan mới và review lại.
- Việc truy cập, phê duyệt, tải xuống và áp dụng phải có thể kiểm toán.

## 2. Phân biệt plan thường và saved plan

Lệnh `terraform plan` hiển thị các thay đổi dự kiến trên terminal. Nếu không ghi plan ra tệp, pipeline chỉ có output để đọc và không có một saved plan cụ thể làm đầu vào cho apply.

Có thể tạo saved plan:

~~~bash
terraform plan -input=false -out=tfplan
~~~

Tệp `tfplan` lưu kế hoạch đã được Terraform tính toán. Sau khi review, có thể áp dụng chính tệp đó:

~~~bash
terraform apply -input=false tfplan
~~~

Khi truyền saved plan vào `terraform apply`, Terraform thực hiện kế hoạch đã lưu mà không yêu cầu xác nhận lại bằng prompt thông thường. Vì vậy, job apply phải kiểm tra đúng artifact đã được phê duyệt trước khi chạy lệnh.

Không dùng `terraform apply` không có plan file nếu quy trình yêu cầu apply đúng saved plan đã review. Nếu apply job tự chạy plan mới, reviewer có thể đã duyệt một nội dung khác với nội dung thực tế được triển khai.

## 3. Plan artifact chứa những gì?

Saved plan là tệp nhị phân do Terraform tạo. Nó không chỉ là bản tóm tắt văn bản. Tùy cấu hình và provider, tệp có thể chứa:

- Kế hoạch tạo, cập nhật, thay thế hoặc xóa resource.
- Giá trị thuộc tính hiện tại và giá trị dự kiến.
- Giá trị input đã được giải quyết.
- Dữ liệu do provider hoặc data source đọc được.
- Giá trị nhạy cảm được dùng trong quá trình lập kế hoạch.
- Metadata cần thiết để Terraform thực hiện kế hoạch.

Có thể xem nội dung saved plan theo dạng dễ đọc:

~~~bash
terraform show tfplan
~~~

Hoặc xuất dạng JSON để công cụ khác xử lý:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

Cả tệp nhị phân lẫn JSON cần được bảo vệ. JSON có thể làm lộ giá trị rõ ràng hơn cho công cụ xử lý và người đọc. Trường đánh dấu `sensitive` không đồng nghĩa mọi bản biểu diễn đều đã được loại bỏ giá trị bí mật.

Không đưa `tfplan`, `tfplan.json`, state hoặc bản dump plan vào repository, issue công khai, chat room mở hoặc artifact không được kiểm soát.

## 4. Sensitive không có nghĩa là đã mã hóa

Trong Terraform, khai báo:

~~~hcl
variable "database_password" {
  type      = string
  sensitive = true
}
~~~

giúp Terraform che giá trị trong một số output của CLI. Tuy nhiên, giá trị vẫn có thể được lưu trong state hoặc saved plan nếu được dùng trong cấu hình và provider/resource.

Cần phân biệt ba biện pháp:

| Biện pháp | Tác dụng |
|---|---|
| `sensitive = true` | Hạn chế hiển thị giá trị trong một số output của Terraform |
| Encryption at rest/in transit | Bảo vệ dữ liệu khi lưu trữ và truyền tải |
| Access control | Giới hạn identity nào có thể đọc, tải xuống, sửa hoặc xóa artifact |

Không biện pháp nào thay thế hoàn toàn hai biện pháp còn lại. Artifact cần được mã hóa và phân quyền, đồng thời tránh đưa secret vào plan nếu kiến trúc có thể lấy secret trực tiếp từ secret manager lúc workload chạy.

## 5. Nguyên tắc gắn artifact với một lần chạy cụ thể

Một plan artifact chỉ có ý nghĩa trong ngữ cảnh mà Terraform đã tạo ra nó. Pipeline cần ghi nhận đủ metadata để xác định artifact thuộc lần chạy nào.

Metadata thường cần:

- Repository và root module path.
- Commit SHA hoặc immutable source revision.
- CI workflow/job và run ID/run attempt.
- Branch hoặc tag.
- Terraform CLI version.
- Provider selections và checksum từ `.terraform.lock.hcl`.
- Backend và workspace/state key hoặc định danh môi trường.
- Thời điểm tạo plan.
- Plan artifact name và digest.
- Người hoặc policy phê duyệt.
- Trạng thái artifact: pending approval, approved, applied, expired hoặc superseded.

Metadata không nên chứa secret, token, nội dung state hoặc giá trị variable nhạy cảm. Chỉ ghi định danh cần thiết để kiểm tra nguồn gốc và ngữ cảnh.

Không đặt tên artifact chung chung như `latest-plan` nếu pipeline có thể chạy song song. Tên nên chứa run ID và attempt để tránh job lấy nhầm artifact từ một lần chạy khác.

## 6. Giữ nguyên commit và toolchain giữa plan và apply

Job apply cần lấy đúng source revision mà job plan đã sử dụng. Nếu mã HCL thay đổi sau khi tạo plan, artifact cũ không còn đại diện cho cấu hình hiện tại.

Nên ràng buộc:

- Apply checkout đúng commit SHA của plan job.
- Dùng cùng Terraform CLI version.
- Dùng đúng provider selections từ lock file.
- Dùng đúng root module.
- Dùng đúng backend, workspace và môi trường.
- Bảo đảm artifact được tạo từ run được phê duyệt.
- Không ghép plan của một commit với source code từ commit khác.

Saved plan được gắn với cấu hình và trạng thái Terraform tại thời điểm tạo. Terraform có thể từ chối áp dụng nếu state đã thay đổi hoặc plan không còn hợp lệ. Không tìm cách bỏ qua stale-plan protection bằng cách sửa state hoặc dùng một artifact khác.

Nếu commit, toolchain, workspace hoặc đầu vào triển khai thay đổi, hãy tạo plan mới và yêu cầu review lại.

## 7. Quy trình plan-review-apply qua artifact

Một quy trình CI/CD điển hình:

~~~mermaid
flowchart TD
    A["Commit đã được kiểm tra"] --> B["Plan job"]
    B --> C["terraform plan -out=tfplan"]
    C --> D["Tính digest và ghi metadata"]
    D --> E["Upload artifact có ACL và TTL"]
    E --> F["Reviewer đọc plan summary"]
    F --> G{"Approval gắn với đúng artifact?"}
    G -->|Không| H["Từ chối / hết hạn / tạo plan mới"]
    G -->|Có| I["Apply job tải artifact theo run ID"]
    I --> J["Kiểm tra nguồn gốc và digest"]
    J --> K["terraform apply tfplan"]
    K --> L["Audit và đánh dấu đã áp dụng"]
    L --> M["Artifact hết hạn hoặc được xóa theo policy"]
~~~

Các bước chính:

1. Plan job checkout source revision đã xác định.
2. Khởi tạo backend và provider theo đúng môi trường.
3. Chạy plan và lưu binary plan.
4. Tạo digest, metadata và bản review phù hợp.
5. Upload artifact vào kho lưu trữ có phân quyền.
6. Reviewer xem summary và phê duyệt đúng run/artifact.
7. Apply job tải artifact đúng run và attempt.
8. Xác minh digest và metadata.
9. Chạy apply bằng chính saved plan.
10. Ghi nhận kết quả, người phê duyệt và thời điểm triển khai.
11. Xóa artifact hoặc để hệ thống tự hết hạn theo retention policy.

## 8. Tạo saved plan trong job plan

Ví dụ lệnh trong CI:

~~~bash
terraform init -input=false
terraform plan -input=false -out=tfplan
terraform show -no-color tfplan > tfplan-review.txt
~~~

Trong đó:

- `terraform init` khởi tạo backend và cài dependency cần thiết.
- `terraform plan -out=tfplan` tạo saved plan.
- `terraform show` tạo bản review dạng văn bản.

Tệp review cũng có thể chứa chi tiết hạ tầng và dữ liệu nhạy cảm. Nếu lưu hoặc upload nó, hãy áp dụng cùng chính sách truy cập và retention như artifact nhạy cảm. Có thể tạo summary đã lọc riêng cho reviewer, nhưng không được làm sai lệch các thay đổi quan trọng như create, update, replace và delete.

Không ghi toàn bộ output plan vào log công khai chỉ để tiện xem. Hãy giới hạn log ở phần summary cần thiết và dùng kho artifact riêng cho dữ liệu chi tiết.

## 9. Upload artifact với tên duy nhất

Tên artifact cần phân biệt các lần chạy đồng thời và các lần retry. Ví dụ:

~~~text
terraform-plan-<run-id>-<run-attempt>
~~~

Không ghi đè artifact của một run đã được review. Nếu pipeline chạy lại plan, hãy tạo artifact mới với run attempt mới và đánh dấu artifact cũ là superseded.

Một số hệ thống artifact cho phép đặt retention theo ngày hoặc theo policy của repository/project. Hãy chọn thời hạn phù hợp với approval window và giới hạn tối đa của nền tảng.

Ví dụ minh họa GitHub Actions:

~~~yaml
- name: Upload saved plan
  uses: actions/upload-artifact@v4
  with:
    name: terraform-plan-${{ github.run_id }}-${{ github.run_attempt }}
    path: |
      tfplan
      plan-metadata.json
    retention-days: 2
    if-no-files-found: error
~~~

Ví dụ dùng retention hai ngày để minh họa artifact ngắn hạn; giá trị thực tế phải phù hợp với thời gian review, chính sách tổ chức và giới hạn của nền tảng. Chỉ upload những file cần thiết. Nếu upload `tfplan-review.txt` hoặc `tfplan.json`, phải coi chúng cũng là dữ liệu nhạy cảm.

Không upload state file, credential, thư mục `.terraform/` hoặc toàn bộ workspace nếu apply job chỉ cần saved plan, metadata và source revision.

## 10. Kiểm soát ai được đọc artifact

Artifact plan thường chỉ cần được truy cập bởi một nhóm nhỏ:

- Plan job có quyền tạo và upload.
- Reviewer có quyền đọc nội dung cần thiết.
- Apply job có quyền tải artifact đã được phê duyệt.
- Auditor có thể đọc metadata và audit record theo chính sách.
- Người dùng hoặc workflow không liên quan không có quyền tải.

Phân quyền cần áp dụng ở cấp repository/project, workflow, environment hoặc artifact nếu nền tảng hỗ trợ. Không dựa vào việc tên artifact khó đoán như một biện pháp bảo mật.

Cần kiểm tra:

- Artifact có công khai với mọi người có quyền đọc repository không?
- Pull request từ fork có thể tải artifact chứa dữ liệu production không?
- Job của branch không được bảo vệ có thể tải plan artifact của production không?
- Người có quyền sửa workflow có thể thay đổi job apply không?
- Token của runner có quyền tải artifact từ những run nào?
- Artifact có thể bị sửa hoặc ghi đè sau khi approval không?

Nếu nền tảng không hỗ trợ ACL riêng cho từng artifact, hãy dùng repository, environment hoặc kho lưu trữ tách biệt để tạo ranh giới quyền.

## 11. Tách quyền upload, review và apply

Có thể phân chia quyền theo vai trò:

| Vai trò | Quyền cần có | Quyền nên tránh |
|---|---|---|
| Plan job | Tạo plan, upload artifact của run hiện tại | Đọc artifact production không liên quan |
| Reviewer | Đọc plan và metadata, ghi nhận approval | Sửa hoặc thay thế artifact |
| Apply job | Tải artifact được duyệt, ghi state và gọi provider API theo policy | Tải mọi artifact trong tổ chức |
| Auditor | Đọc audit metadata và approval record | Ghi đè plan hoặc state |
| Developer thông thường | Xem kết quả review phù hợp với quyền | Đọc binary plan production nếu không cần |

Plan job và apply job có thể dùng token khác nhau. Apply job cần credential để truy cập backend/provider nhưng không nhất thiết phải có quyền quản trị kho artifact.

Tách quyền giúp giảm khả năng một workflow bị sửa có thể vừa tạo plan, tự phê duyệt, thay thế artifact rồi apply mà không có kiểm soát độc lập.

## 12. Approval phải gắn với đúng nội dung

Một approval chỉ có giá trị khi xác định được reviewer đã phê duyệt artifact nào.

Nên ghi lại:

- Run ID và attempt.
- Commit SHA.
- Artifact name.
- SHA-256 digest hoặc định danh nội dung bất biến.
- Workspace/environment.
- Plan summary.
- Người phê duyệt.
- Thời điểm phê duyệt.
- Thời điểm hết hạn approval nếu có.

Nếu artifact bị tạo lại, upload lại hoặc thay thế sau approval, phải yêu cầu review lại. Không áp dụng một approval cũ cho artifact mới chỉ vì tên giống nhau.

Digest giúp phát hiện nội dung artifact thay đổi. Tuy nhiên, digest đơn thuần không chứng minh ai đã tạo artifact. Cần gắn digest với run identity đáng tin cậy và approval record; nếu nền tảng hỗ trợ signature hoặc attestation, có thể dùng để tăng khả năng xác minh nguồn gốc.

## 13. Xác minh artifact trước apply

Sau khi tải artifact, apply job nên kiểm tra:

1. Artifact đến từ đúng run ID và attempt.
2. Commit SHA khớp với source revision đã checkout.
3. Environment/workspace đúng mục tiêu triển khai.
4. Terraform version và provider lock file phù hợp.
5. Digest khớp metadata được ghi nhận khi upload.
6. Approval đang hợp lệ và gắn với digest này.
7. Artifact chưa hết hạn hoặc bị đánh dấu superseded.
8. Không có thay đổi workflow hoặc policy làm mất điều kiện tin cậy.

Ví dụ kiểm tra digest trên runner Linux:

~~~bash
sha256sum tfplan
~~~

Apply job so sánh kết quả với digest đã lưu trong metadata hoặc approval record được bảo vệ. Không lấy digest từ cùng một nguồn có thể bị thay đổi cùng artifact mà không có xác minh độc lập.

Sau khi xác minh, apply đúng file:

~~~bash
terraform apply -input=false tfplan
~~~

Không chạy `terraform plan` lại trong apply job rồi áp dụng kết quả mới nếu mục tiêu là thực hiện chính xác plan đã review. Nếu cần tạo lại plan, phải đưa nó qua review/approval mới.

## 14. Stale plan và artifact hết hạn là hai khái niệm khác nhau

Một artifact có thể còn hạn lưu trữ nhưng plan đã stale. Ngược lại, plan có thể vẫn phù hợp về mặt state nhưng artifact đã hết hạn theo policy.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Artifact còn hạn, plan còn hợp lệ | Có thể tiếp tục nếu approval và metadata còn hợp lệ | Xác minh digest rồi apply |
| Artifact còn hạn, plan stale | State hoặc ngữ cảnh đã thay đổi khiến saved plan không còn dùng được | Tạo plan mới và review lại |
| Artifact hết hạn, plan có thể vẫn hợp lệ | Kho lưu trữ đã xóa hoặc không cho tải artifact | Tạo plan mới; không phục hồi từ nguồn không tin cậy |
| Artifact bị thay thế hoặc digest sai | Nội dung không còn khớp approval | Dừng apply và điều tra |
| Approval hết hạn | Không còn phê duyệt hợp lệ | Review và approval lại theo policy |

Terraform có cơ chế phát hiện saved plan không còn phù hợp với state hiện tại và có thể từ chối apply. Không bỏ qua kiểm tra này bằng cách chỉnh state, thay artifact hoặc ép apply.

## 15. Đặt thời hạn sử dụng theo cửa sổ approval

Retention cần đủ để reviewer có thời gian kiểm tra, nhưng không dài hơn mức cần thiết.

Cân nhắc:

- SLA review của nhóm.
- Thời gian chờ approval production.
- Lịch triển khai và maintenance window.
- Khả năng plan trở nên stale khi state thay đổi.
- Mức nhạy cảm của dữ liệu trong plan.
- Chính sách lưu trữ và yêu cầu audit.

Ví dụ:

| Loại pipeline | Chính sách tham khảo |
|---|---|
| Pull request plan | Lưu ngắn trong thời gian review PR |
| Staging deployment | Lưu đủ thời gian cho approval và cửa sổ triển khai |
| Production plan | Lưu ngắn, gắn với approval cụ thể và run đã xác định |
| Artifact bị superseded | Xóa sớm theo policy |
| Audit record | Có thể giữ lâu hơn nhưng chỉ lưu metadata cần thiết |

Không có một số ngày phù hợp cho mọi tổ chức. Hãy chọn TTL theo thời gian review thực tế và phân loại dữ liệu. Nếu plan không được apply trong cửa sổ đã quy định, tạo plan mới thay vì gia hạn artifact cũ vô hạn.

## 16. Xóa artifact khi không còn cần

Artifact cần được xóa hoặc hết hạn khi:

- Đã apply thành công và không còn nhu cầu rollback/review.
- Approval bị từ chối.
- Plan bị superseded bởi run mới.
- Pull request bị đóng hoặc commit thay đổi.
- Artifact hết thời hạn.
- Có dấu hiệu artifact chứa secret hoặc dữ liệu vượt phạm vi được phép.
- Một sự cố bảo mật yêu cầu thu hồi quyền truy cập.

Một số tổ chức cần giữ bằng chứng triển khai trong thời gian dài. Trong trường hợp đó, giữ metadata, digest, approval record và deployment log theo retention audit; không nhất thiết phải giữ binary plan lâu như audit record.

Xóa artifact khỏi kho không đảm bảo mọi bản sao đã biến mất ngay lập tức nếu nền tảng có backup hoặc replication. Hãy hiểu retention và deletion semantics của dịch vụ lưu trữ đang dùng.

## 17. Không dùng cache thay cho artifact đã phê duyệt

CI cache được thiết kế để tăng tốc, có thể bị thay thế, hết hạn hoặc chia sẻ theo key và phạm vi cache. Nó không phải cơ chế lý tưởng để vận chuyển một plan đã được review.

Plan artifact cần:

- Định danh run rõ ràng.
- Quyền đọc có kiểm soát.
- Nội dung không bị ghi đè.
- Metadata và digest.
- Retention policy.
- Liên kết với approval.

Không lưu `tfplan` vào cache dùng chung hoặc cache theo branch rồi để apply job lấy bản mới nhất. Apply phải tải đúng artifact theo run ID và attempt, không dùng cache key chung.

## 18. Artifact không được lấy từ workflow không tin cậy

Pull request từ fork hoặc branch chưa được bảo vệ có thể chứa thay đổi workflow và mã HCL chưa được review. Nếu workflow đó có thể tạo artifact và job production có thể tải artifact tùy ý, kẻ tấn công có thể tìm cách đưa plan không tin cậy vào apply pipeline.

Các biện pháp:

- Không cấp production OIDC token cho workflow chạy mã fork chưa tin cậy.
- Không cho apply job nhận artifact chỉ dựa trên tên hoặc branch.
- Chỉ nhận artifact từ workflow/run được xác thực.
- Kiểm tra repository, event type, commit SHA và protected ref.
- Approval phải đến từ reviewer có quyền.
- Tách artifact storage hoặc environment cho production.
- Không dùng trigger có quyền cao để chạy mã PR không tin cậy.

Đặc biệt, không dùng workflow event có quyền ghi repository hoặc secret để thực thi mã do fork cung cấp nếu chưa hiểu rõ ranh giới tin cậy.

## 19. Bảo vệ plan summary và log review

Reviewer thường không cần tải binary plan để đọc mọi chi tiết. Pipeline có thể tạo summary về số lượng create/update/delete/replace và các resource address quan trọng.

Tuy nhiên, summary cũng có thể làm lộ:

- Tên resource nội bộ.
- Network CIDR và topology.
- Account/project identifiers.
- Endpoint hoặc DNS name.
- Tags chứa thông tin nội bộ.
- Giá trị thuộc tính nhạy cảm nếu công cụ xử lý không lọc đúng.

Hãy chỉ hiển thị thông tin cần cho quyết định review. Dùng output đã được lọc và phân quyền. Không đăng toàn bộ `terraform show -json` vào pull request hoặc log công khai.

Nếu reviewer cần kiểm tra binary plan, cung cấp quyền truy cập tạm thời vào artifact store và ghi lại việc tải xuống theo chính sách.

## 20. Ví dụ luồng GitHub Actions ở mức khái niệm

Một workflow có thể chia plan và apply thành hai job. Ví dụ sau chỉ minh họa cấu trúc; cần thay action, version, trust policy và điều kiện môi trường theo hệ thống thật.

~~~yaml
name: Terraform deployment

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  plan:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    outputs:
      plan_artifact: ${{ steps.meta.outputs.artifact_name }}
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5

      - name: Initialize
        run: terraform init -input=false

      - name: Create saved plan
        run: terraform plan -input=false -out=tfplan

      - name: Prepare artifact metadata
        id: meta
        run: |
          echo "artifact_name=terraform-plan-${{ github.run_id }}-${{ github.run_attempt }}" >> "$GITHUB_OUTPUT"
          sha256sum tfplan > tfplan.sha256

      - name: Upload plan
        uses: actions/upload-artifact@v4
        with:
          name: terraform-plan-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            tfplan
            tfplan.sha256
          retention-days: 2

  apply:
    needs: plan
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.8.5

      - name: Download plan from this run
        uses: actions/download-artifact@v4
        with:
          name: ${{ needs.plan.outputs.plan_artifact }}

      - name: Initialize
        run: terraform init -input=false

      - name: Verify plan digest
        run: sha256sum --check tfplan.sha256

      - name: Apply reviewed plan
        run: terraform apply -input=false tfplan
~~~

Ví dụ này chưa phải workflow production hoàn chỉnh. Cần bổ sung cơ chế cấp credential, trust conditions, approval, artifact provenance và cách lưu digest được bảo vệ. Đặc biệt, digest đặt cạnh artifact chỉ phát hiện hỏng dữ liệu ngẫu nhiên; nếu một actor có thể thay cả plan lẫn checksum, cần approval record hoặc signature/attestation độc lập để xác minh nội dung đã duyệt.

Với GitHub Actions, environment protection có thể yêu cầu reviewer trước khi job apply chạy. Hãy kiểm tra job-level permissions, branch protection, OIDC subject và nguồn artifact. Không dùng workflow mẫu mà chưa pin action theo chính sách supply-chain của tổ chức.

## 21. Terraform Cloud/HCP Terraform và remote execution

Nếu dùng HCP Terraform hoặc một nền tảng Terraform remote execution, plan và apply có thể diễn ra trong cùng một remote run. Nền tảng quản lý run state, approval, logs và quyền truy cập theo workspace/project.

Trong mô hình đó, không nhất thiết phải tự tải binary plan qua artifact store của CI. Có thể dùng cơ chế run approval và workflow integration do nền tảng cung cấp.

Cần phân biệt:

- **Local execution:** CI runner tạo saved plan và phải bảo vệ artifact khi chuyển sang apply job.
- **Remote execution:** nền tảng giữ plan trong run context và kiểm soát quyền review/apply.
- **Hybrid:** CI kích hoạt remote run và lấy metadata/kết quả, còn plan artifact vẫn được nền tảng giữ.

Không tải plan từ remote workspace xuống kho CI khác nếu không có yêu cầu cụ thể và cơ chế bảo vệ tương đương. Dùng một nguồn sự thật cho approval và artifact giúp giảm rủi ro lệch ngữ cảnh.

## 22. Quản lý nhiều môi trường và nhiều workspace

Mỗi môi trường cần plan artifact riêng. Không dùng cùng một artifact cho dev, staging và production nếu backend, workspace, variables hoặc provider context khác nhau.

Metadata nên xác định rõ:

- Environment.
- Workspace hoặc state key.
- Cloud account/project/subscription.
- Region.
- Root module path.
- Commit và toolchain.
- Run ID và attempt.

Một plan được tạo cho staging không tự trở thành plan production chỉ vì HCL giống nhau. Provider credentials, data source, remote state và giá trị biến có thể khác.

Nếu muốn promote cùng một thay đổi qua nhiều môi trường, hãy tạo plan riêng cho từng môi trường, review và apply theo quy trình tương ứng. Có thể dùng chung source commit, nhưng saved plan cần được tạo trong đúng state và context của mỗi môi trường.

## 23. Xử lý retry và workflow chạy song song

CI có thể chạy nhiều plan cho cùng branch hoặc cùng workspace. Nếu artifact dùng tên cố định, run sau có thể ghi đè artifact run trước hoặc apply job lấy nhầm file.

Cần:

- Dùng run ID và attempt trong tên artifact.
- Không ghi đè artifact đã được approval.
- Ràng buộc apply job với đúng upstream run.
- Dùng concurrency group để tránh các apply xung đột cùng workspace.
- Khi retry plan, đánh dấu artifact cũ superseded.
- Khi retry apply, kiểm tra state và plan còn hợp lệ.
- Không tái sử dụng artifact cũ sau một lần apply thất bại nếu state có thể đã thay đổi.

State locking ngăn một số thao tác ghi đồng thời theo backend, nhưng không thay thế concurrency policy cho toàn bộ workflow. Artifact access và approval cũng cần kiểm soát riêng.

## 24. Lưu metadata và audit record mà không lưu bí mật

Sau khi artifact hết hạn, tổ chức vẫn có thể cần biết lần triển khai nào đã xảy ra và ai phê duyệt.

Có thể giữ audit record gồm:

- Run ID/attempt.
- Commit SHA.
- Artifact digest.
- Workspace/environment.
- Terraform version.
- Provider lock file revision hoặc checksum.
- Plan summary đã lọc.
- Approval identity và timestamp.
- Apply job result và timestamp.
- Artifact expiry/deletion event.

Không lưu binary plan hoặc JSON plan trong audit record dài hạn nếu không cần. Không ghi secret, token, state snapshot hoặc giá trị variable nhạy cảm vào metadata.

Audit record nên được lưu ở nơi có quyền sửa/xóa hạn chế hơn artifact thông thường, theo retention policy của tổ chức.

## 25. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách cải thiện |
|---|---|---|
| Commit `tfplan` vào Git | Lộ dữ liệu hạ tầng và secret; lịch sử khó xóa triệt để | Lưu trong artifact store riêng có TTL |
| Upload plan vào artifact công khai | Người không có thẩm quyền có thể tải | Giới hạn ACL theo run/repository/environment |
| Dùng tên `latest-plan` | Apply có thể lấy nhầm plan | Gắn run ID và attempt |
| Không đặt retention | Artifact tồn tại lâu hơn nhu cầu | TTL ngắn theo approval window |
| Approval chỉ gắn với PR, không gắn artifact | Artifact có thể bị thay sau review | Approval ghi nhận digest/run ID |
| Apply job tự tạo plan mới | Nội dung apply khác nội dung đã review | Apply saved plan đúng artifact |
| Dùng plan của staging cho production | Sai state và môi trường | Tạo plan riêng cho từng workspace/environment |
| Chỉ dựa vào `sensitive = true` | Binary plan vẫn có thể chứa secret | Mã hóa, ACL và hạn chế dữ liệu nhạy cảm |
| Lưu plan vào cache | Cache không bảo đảm provenance/immutability | Dùng artifact có version và policy |
| Giữ artifact superseded | Nhiều plan cũ gây nhầm lẫn | Đánh dấu và xóa sớm |
| Công khai plan JSON trong PR | Có thể lộ thông tin chi tiết | Tạo summary đã lọc và phân quyền |
| Chỉ lưu checksum cạnh artifact | Kẻ có quyền thay cả hai có thể giả mạo | Gắn digest với approval độc lập hoặc signature |
| Apply artifact từ fork/untrusted workflow | Có thể thực thi kế hoạch do mã không tin cậy tạo | Kiểm tra nguồn run và protected identity |

## 26. Checklist bảo vệ plan artifact

**Nguồn gốc và tính toàn vẹn**

- Artifact có gắn với commit SHA, run ID và attempt không?
- Root module, workspace và environment có được xác định không?
- Terraform CLI và provider lock file có khớp không?
- Artifact có tên duy nhất và không bị ghi đè không?
- Digest có được ghi nhận trong approval/audit record không?

**Truy cập và lưu trữ**

- Chỉ plan job, reviewer và apply job cần thiết có quyền truy cập không?
- Artifact có được mã hóa khi truyền và khi lưu không?
- Người không liên quan có bị chặn tải xuống không?
- Artifact có TTL phù hợp với approval window không?
- Artifact superseded và rejected có được xóa không?

**Review và apply**

- Reviewer đã xem đúng plan summary chưa?
- Approval có gắn với artifact digest/run không?
- Apply job có tải đúng artifact từ run được phê duyệt không?
- Digest và metadata đã được xác minh chưa?
- Apply có dùng chính saved plan không?
- Nếu plan stale hoặc artifact hết hạn, pipeline có tạo plan mới và review lại không?

**Bảo mật và audit**

- Binary plan và JSON plan có được coi là dữ liệu nhạy cảm không?
- State, plan, log và cache có bị đưa vào artifact không cần thiết không?
- Pull request từ fork có bị chặn khỏi production artifact không?
- Có audit record cho upload, download, approval, apply và deletion không?
- Có giữ metadata đủ lâu mà không giữ binary plan quá mức không?

## 27. Ghi nhớ

Saved plan là đầu vào thực thi của Terraform và có thể chứa giá trị nhạy cảm. Hãy tạo nó bằng `terraform plan -out=tfplan`, review nội dung phù hợp và apply đúng tệp bằng `terraform apply tfplan`. Không coi `sensitive = true` là mã hóa; binary plan, JSON plan và summary đều cần được phân loại và bảo vệ.

Mỗi artifact phải gắn với đúng commit, run ID/attempt, toolchain, root module, backend và workspace. Phân quyền riêng cho producer, reviewer và apply consumer; approval phải gắn với digest hoặc định danh nội dung bất biến. Dùng TTL ngắn theo cửa sổ review, xóa artifact bị superseded và không dùng cache hoặc tên `latest` để chuyển plan.

Artifact còn hạn không có nghĩa plan vẫn hợp lệ. Nếu state hoặc ngữ cảnh thay đổi, tạo plan mới và review lại. Sau khi apply, giữ audit metadata theo chính sách và xóa binary plan khi không còn cần. Cách làm này giúp pipeline triển khai đúng nội dung đã duyệt, giảm nguy cơ lộ dữ liệu và hạn chế việc apply nhầm artifact.
