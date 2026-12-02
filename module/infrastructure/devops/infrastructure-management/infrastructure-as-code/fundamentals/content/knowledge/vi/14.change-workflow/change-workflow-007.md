# Gắn việc phê duyệt với đúng phiên bản cấu hình và môi trường

Trong quy trình Infrastructure as Code (IaC), một thay đổi thường đi qua nhiều bước: sửa mã, review pull request, tạo kế hoạch, phê duyệt triển khai, áp dụng và kiểm tra sau triển khai. Những bước này chỉ tạo thành một quy trình đáng tin cậy khi người phê duyệt biết chính xác **mã nào**, **kế hoạch thay đổi nào** và **môi trường nào** sẽ được áp dụng.

Nếu người review xem plan được tạo từ commit A nhưng pipeline lại apply commit B, quyết định phê duyệt không còn gắn với thay đổi thực tế. Tương tự, một plan được duyệt cho staging không thể được dùng làm căn cứ triển khai production; một plan được tạo với state hoặc biến đầu vào cũ có thể không còn phù hợp khi đến thời điểm apply.

Vì vậy, phê duyệt IaC cần gắn với một bộ nhận diện triển khai cụ thể: phiên bản mã nguồn, phụ thuộc, đầu vào, state, workspace, danh tính đích, tài khoản hoặc project, vùng và artifact plan. Sau khi phê duyệt, pipeline phải áp dụng đúng artifact đã được review trong đúng ngữ cảnh đã xác nhận.

## Phân biệt phê duyệt mã và phê duyệt triển khai

Một thay đổi IaC thường cần ít nhất hai quyết định có mục đích khác nhau.

| Loại phê duyệt | Người review cần đánh giá | Câu hỏi chính |
| --- | --- | --- |
| Review mã nguồn (code review) | Diff của cấu hình, module, policy, biến mặc định và kiểm thử | Thay đổi được đề xuất có đúng, an toàn và phù hợp với thiết kế không? |
| Phê duyệt triển khai (deployment approval) | Plan cụ thể, môi trường đích, phạm vi tài nguyên, thời điểm và rủi ro | Có chấp thuận áp dụng chính kế hoạch này vào môi trường này không? |

Code review không tự chứng minh plan cuối cùng sẽ an toàn. Cùng một mã nguồn có thể tạo ra plan khác nhau khi biến đầu vào, provider, state, dữ liệu từ data source hoặc môi trường đích thay đổi.

Ngược lại, plan có vẻ hợp lý cũng không thay thế review mã. Người review cần hiểu nguồn gốc cấu hình và các thay đổi được đề xuất. Với môi trường production, hai quyết định nên được ghi nhận riêng hoặc ít nhất phải phân biệt rõ trong hệ thống phê duyệt.

## Bộ nhận diện của một lần triển khai

Một lần triển khai nên được mô tả bằng một manifest hoặc metadata gắn với artifact plan. Các trường cần thiết tùy hệ thống, nhưng thường gồm:

| Thành phần | Thông tin cần ghi nhận | Mục đích |
| --- | --- | --- |
| Mã nguồn | Repository, commit SHA, pull request hoặc release ID | Xác định chính xác cấu hình được triển khai |
| Module | Phiên bản Registry hoặc Git ref/commit của module | Tránh tải nội dung module khác với bản đã kiểm tra |
| Terraform | Phiên bản CLI và nền tảng runner | Giữ môi trường thực thi có thể tái lập |
| Provider | `.terraform.lock.hcl` và checksum/phụ thuộc đã chọn | Xác định provider được dùng khi lập kế hoạch |
| Đầu vào | Tên file var, hash của file, biến môi trường được cho phép và version ID của secret | Xác định dữ liệu nào tạo ra plan mà không ghi giá trị bí mật vào manifest |
| State | Backend, bucket/container, state key và workspace | Xác định trạng thái mà plan được tạo dựa trên đó |
| Môi trường | dev, staging hoặc production | Gắn quyết định với mục tiêu triển khai |
| Đích hạ tầng | Account, project hoặc subscription; region/zone nếu có | Tránh apply nhầm phạm vi quản lý |
| Danh tính | Role/service account hoặc workload identity được dùng | Truy vết quyền thực thi và xác minh đích |
| Plan artifact | Tên artifact, ID, SHA-256 và thời điểm tạo | Bảo đảm apply dùng đúng kế hoạch đã review |
| Chính sách | Phiên bản policy bundle và kết quả kiểm tra | Xác định bộ quy tắc đã đánh giá plan |
| Phê duyệt | Người phê duyệt, thời điểm, môi trường và plan hash | Chứng minh ai đã chấp thuận nội dung nào |

Không đưa giá trị secret vào manifest. Nếu secret ảnh hưởng đến plan, ghi nhận định danh hoặc phiên bản secret được dùng nếu hệ thống hỗ trợ; giá trị bí mật phải được bảo vệ trong secret manager và artifact plan.

Ví dụ một manifest rút gọn:

```json
{
  "repository": "acme/platform-infrastructure",
  "commit_sha": "7a91d0e4c2b6f83a7c1d5e9f0a2b4c6d8e0f1234",
  "environment": "production",
  "terraform_version": "1.9.8",
  "workspace": "default",
  "backend_key": "production/network/terraform.tfstate",
  "account_id": "333333333333",
  "region": "ap-southeast-1",
  "lockfile_sha256": "<sha256-of-terraform-lockfile>",
  "plan_sha256": "<sha256-of-saved-plan>",
  "policy_bundle": "infra-policy-3.2.0"
}
```

Các giá trị trên chỉ minh họa cấu trúc. Manifest thực tế cần được tạo tự động từ pipeline và nguồn cấu hình đã xác minh; không để người dùng tự nhập account, workspace hoặc plan hash để vượt qua kiểm tra.

## Gắn plan với đúng phiên bản mã nguồn

### Dùng commit bất biến thay cho tên nhánh

Tên nhánh như `main`, `release` hoặc `feature/network-change` là con trỏ có thể di chuyển. Sau khi một plan được tạo, nhánh có thể nhận commit mới. Nếu apply job chỉ checkout tên nhánh, nó có thể chạy trên mã khác với mã đã được review.

Pipeline nên ghi nhận commit SHA và checkout đúng commit đó ở cả bước tạo plan lẫn bước apply. Pull request cần được merge hoặc tạo merge commit theo chính sách của repository trước khi lập kế hoạch triển khai chính thức.

Một trường hợp dễ bỏ sót là plan được tạo từ commit trên pull request, nhưng sau khi merge, repository tạo ra một merge commit khác. Nếu commit sau merge không giống commit đã được dùng để tạo plan, cần tạo plan mới trên commit triển khai thực tế và review lại. Không mang phê duyệt cũ sang một commit khác chỉ vì nội dung thay đổi trông có vẻ giống nhau.

### Ghim phụ thuộc và công cụ

Commit của repository chính chưa đủ để xác định toàn bộ cấu hình. Các module Registry, module Git, provider và công cụ kiểm tra cũng có thể thay đổi.

- Ghim module Registry bằng `version` phù hợp.
- Ghim module Git bằng tag được bảo vệ hoặc commit SHA.
- Dùng `.terraform.lock.hcl` để giữ lựa chọn provider đã kiểm tra.
- Khai báo `required_version` và provider constraints có chủ đích.
- Ghim phiên bản policy bundle, script triển khai và image runner khi chúng ảnh hưởng đến quyết định plan/apply.

Lưu ý rằng `.terraform.lock.hcl` khóa lựa chọn provider, không thay thế việc ghim phiên bản module. Nếu module dùng branch thay đổi liên tục, cùng một commit cấu hình gốc vẫn có thể tải nội dung module khác ở lần chạy sau.

### Xác định đầu vào đã dùng

Plan có thể phụ thuộc vào file `.tfvars`, biến CI, data source, giá trị lấy từ secret manager hoặc thông tin môi trường. Pipeline cần ghi nhận tên và hash của các file đầu vào không bí mật, cùng version ID của secret nếu có. Không ghi giá trị secret vào log hoặc manifest.

Nếu một biến đầu vào thay đổi sau khi plan được tạo, plan đã phê duyệt không đại diện cho cấu hình mới. Cần tạo plan mới, trình bày lại tác động và yêu cầu phê duyệt mới.

## Gắn phê duyệt với đúng môi trường đích

### Tên môi trường không đủ để xác định đích

Giá trị `environment = "prod"` trong file biến chỉ là một đầu vào. Nó không chứng minh provider đang kết nối tới đúng tài khoản production. Credential mặc định, profile, role assumption hoặc biến môi trường trên runner có thể trỏ đến account khác.

Trước khi tạo plan và trước khi apply, pipeline cần xác minh:

- Account ID, project ID hoặc subscription ID thực tế.
- Role hoặc service account đang được sử dụng.
- Region và provider alias.
- Backend, state key và workspace.
- Root module và bộ biến đầu vào.
- Môi trường CI/CD đang được bảo vệ hoặc phê duyệt.

Với AWS, có thể dùng data source `aws_caller_identity` để đọc account ID và ARN mà provider đang sử dụng. Với Azure hoặc Google Cloud, dùng cơ chế tương ứng để xác minh subscription hoặc project. Nếu giá trị thực tế khác với giá trị mong đợi, pipeline phải dừng trước apply.

### Tách role theo môi trường

Role dùng cho dev, staging và production nên có phạm vi riêng. Role production chỉ được cấp cho pipeline và deployment environment được bảo vệ. Trust policy cần ràng buộc repository, branch, workflow hoặc claim OIDC phù hợp, tránh cho một pull request tùy ý đảm nhận role production.

Có thể tách role plan và apply nếu nền tảng cho phép. Dù role plan thường cần quyền đọc state và đọc tài nguyên, role apply mới có quyền ghi thay đổi. Việc tách này giúp giới hạn quyền của job kiểm tra và job triển khai.

### Phân biệt state và môi trường

Một backend có thể chứa nhiều state hoặc workspace. Phê duyệt phải chỉ rõ state nào được tác động. Chỉ ghi “production” là chưa đủ nếu cùng môi trường có nhiều root module như network, database và application.

Ví dụ, `production/network/terraform.tfstate` và `production/application/terraform.tfstate` là hai phạm vi quản lý khác nhau. Approval cho thay đổi mạng không tự động cho phép apply state ứng dụng.

Terraform CLI workspace cũng cần được ghi nhận. Workspace không phải ranh giới bảo mật mạnh; vì vậy, môi trường quan trọng nên có backend, quyền và role phù hợp, đồng thời pipeline phải xác minh workspace đã chọn.

## Tạo saved plan để phê duyệt

Terraform có thể lưu kế hoạch vào file bằng tùy chọn `-out`:

```bash
terraform init -input=false -lockfile=readonly
terraform workspace select production
terraform validate
terraform plan -input=false -out=tfplan
```

`tfplan` là saved plan chứa kế hoạch đã tính toán cùng thông tin cần thiết để áp dụng. Sau khi review và phê duyệt, có thể áp dụng chính file này:

```bash
terraform apply -input=false tfplan
```

Khi truyền saved plan, Terraform áp dụng kế hoạch đã lưu thay vì tự tạo một plan mới tương tác. Đây là cách quan trọng để bảo đảm bước apply dùng đúng nội dung đã được xem xét.

Không dùng lệnh `terraform apply` không có saved plan ở bước triển khai production nếu quy trình yêu cầu phê duyệt plan cụ thể. Nếu apply job tự tạo plan mới sau khi approval đã được cấp, người phê duyệt có thể không biết họ đang chấp thuận những hành động nào.

### Xuất bản plan để con người review

Có thể tạo bản hiển thị dễ đọc:

```bash
terraform show -no-color tfplan > tfplan.txt
```

Người review cần xem số lượng tài nguyên tạo, cập nhật, thay thế và xóa; các thuộc tính quan trọng; thay đổi quyền, mạng, firewall, backup, mã hóa và dữ liệu; cùng mọi cảnh báo policy. Cần làm rõ các hành động thay thế hoặc xóa tài nguyên có stateful data.

`tfplan.txt` giúp đọc plan nhưng không thay thế saved plan binary khi apply. Nếu có nhiều bản biểu diễn, chúng phải được gắn cùng một artifact ID hoặc plan hash để tránh review một file rồi apply file khác.

## Bảo vệ plan artifact và manifest

Saved plan có thể chứa giá trị đầu vào nhạy cảm, dữ liệu cấu hình và thông tin state. Việc đánh dấu `sensitive` trong HCL không làm file plan trở thành dữ liệu an toàn để công khai.

Các biện pháp cần áp dụng:

- Lưu plan trong artifact store riêng tư, mã hóa khi lưu và khi truyền.
- Giới hạn quyền đọc plan cho người review và job apply cần thiết.
- Đặt thời hạn lưu ngắn theo chính sách; xóa artifact khi hết hạn hoặc khi plan bị thay thế.
- Không commit plan vào Git hoặc đưa vào artifact công khai.
- Không in nội dung plan JSON hoặc biến nhạy cảm vào log chung.
- Tính SHA-256 cho saved plan và lưu hash trong manifest, approval record.
- Dùng artifact ID bất biến hoặc cơ chế ký/attestation nếu nền tảng hỗ trợ.
- Bảo vệ manifest và log audit khỏi chỉnh sửa trái phép.

Ví dụ tính hash trên môi trường có tiện ích `sha256sum`:

```bash
sha256sum tfplan > tfplan.sha256
```

Trước apply, kiểm tra lại:

```bash
sha256sum -c tfplan.sha256
```

Nếu hash không khớp, không apply. Cần xác định artifact bị thay thế, tải sai hoặc hỏng, sau đó tạo lại plan và phê duyệt theo quy trình.

## Quy trình phê duyệt gắn với plan và môi trường

Một pipeline có thể được tổ chức theo các giai đoạn sau:

```text
Pull Request
    |
    v
Code review và kiểm tra tự động
    |
    v
Merge vào nhánh được bảo vệ
    |
    v
Chốt commit SHA triển khai
    |
    v
Chọn môi trường + xác minh account/region/state
    |
    v
Terraform plan -> policy checks -> saved plan
    |
    v
Manifest + plan hash + bản plan dễ đọc
    |
    v
Người có thẩm quyền review đúng plan và môi trường
    |
    v
Approval record gắn commit + plan hash + target
    |
    v
Apply job xác minh artifact và ngữ cảnh lần cuối
    |
    v
terraform apply saved-plan
    |
    v
Kiểm tra sau triển khai + lưu audit
```

### Bước 1: review và cố định mã nguồn

Pull request cần có review theo quy tắc repository. Sau khi merge, pipeline ghi nhận commit SHA chính xác được triển khai. Nếu quy trình dùng merge queue hoặc release tag, cần ghi nhận commit cuối cùng mà job triển khai checkout.

### Bước 2: xác định môi trường và ngữ cảnh

Pipeline chọn môi trường thông qua cấu hình được bảo vệ, không dựa vào một giá trị tùy ý từ pull request. Nó khởi tạo backend, chọn workspace, đảm nhận role và xác minh account/project/subscription, region và state key. Nếu bất kỳ thành phần nào không khớp manifest mong đợi, dừng trước khi tạo plan.

### Bước 3: tạo và lưu plan

Pipeline dùng đúng commit, phiên bản Terraform, provider lockfile, module refs và đầu vào đã xác định để tạo saved plan. Sau đó tạo bản review, manifest, hash và policy result. Các artifact được lưu cùng một ID triển khai bất biến.

### Bước 4: phê duyệt đúng artifact

Người phê duyệt cần thấy môi trường đích, account/project, region, state, commit, plan hash, thời điểm tạo, thời hạn hiệu lực và tóm tắt hành động. Approval phải tham chiếu đến artifact ID hoặc hash cụ thể. Một approval chung cho “deploy production” mà không chỉ rõ plan sẽ khó chứng minh nội dung nào đã được duyệt.

### Bước 5: apply đúng saved plan

Apply job tải đúng artifact đã phê duyệt, xác minh hash, checkout đúng commit và thiết lập lại đúng môi trường. Job xác minh danh tính và target lần nữa, sau đó áp dụng saved plan. Không tạo một plan mới âm thầm giữa bước approval và apply.

### Bước 6: xác minh và ghi nhận

Sau apply, pipeline ghi nhận kết quả, danh tính thực thi, commit, plan hash, người phê duyệt, thời gian và tài nguyên bị tác động. Thực hiện kiểm tra health, endpoint, log, metric và trạng thái cần thiết. Apply thành công không thay thế xác minh dịch vụ ở tầng ứng dụng.

## Ví dụ quy trình CI/CD minh họa

Đoạn dưới đây là pseudocode YAML để thể hiện quan hệ giữa các job. Tên khóa và cú pháp approval phụ thuộc nền tảng CI/CD mà tổ chức sử dụng.

```yaml
jobs:
  plan-production:
    environment: production-plan
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - setup-terraform:
          version: "1.9.8"
      - authenticate:
          identity: production-plan-role
      - verify-target:
          account: "333333333333"
          region: "ap-southeast-1"
          state_key: "production/network/terraform.tfstate"
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform workspace select production
      - run: terraform validate
      - run: terraform plan -input=false -out=tfplan
      - run: terraform show -no-color tfplan > tfplan.txt
      - run: sha256sum tfplan > tfplan.sha256
      - publish-artifact:
          files: [tfplan, tfplan.txt, tfplan.sha256, manifest.json]
          immutable: true

  approve-production:
    needs: plan-production
    protected-environment: production
    review:
      artifact: exact-output-from-plan-production
      require-plan-hash: true

  apply-production:
    needs: approve-production
    environment: production
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - setup-terraform:
          version: "1.9.8"
      - authenticate:
          identity: production-apply-role
      - verify-target:
          account: "333333333333"
          region: "ap-southeast-1"
          state_key: "production/network/terraform.tfstate"
      - download-approved-artifact:
          id: exact-output-from-plan-production
      - run: sha256sum -c tfplan.sha256
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform workspace select production
      - run: terraform apply -input=false tfplan
```

Pseudocode giả định pipeline có cơ chế chuyển artifact bất biến giữa job và cung cấp biến `DEPLOY_COMMIT_SHA` từ một nguồn đáng tin cậy. Trong triển khai thật, phải bảo đảm apply job kiểm tra rằng commit, plan hash và metadata trong approval record khớp với artifact vừa tải. Không cho người chạy thay ID artifact hoặc target bằng tham số không được kiểm soát.

## Plan cũ và điều kiện phải phê duyệt lại

Approval không có hiệu lực vô thời hạn. Một plan có thể mất tính phù hợp khi state thay đổi, đầu vào thay đổi hoặc môi trường đích không còn giống lúc tạo plan.

### State thay đổi trong lúc chờ phê duyệt

Terraform giữ khóa trong thời gian tạo plan và giải phóng sau khi lệnh kết thúc; khóa không được giữ suốt thời gian con người review. Một pipeline khác có thể apply trước. Khi apply saved plan, Terraform kiểm tra tính hợp lệ của plan với state hiện tại và có thể từ chối nếu state đã thay đổi.

Khi plan bị stale, không dùng `-lock=false`, không force-unlock để vượt kiểm tra và không cố apply lại cùng artifact. Hãy tạo plan mới từ state hiện tại, review tác động mới và yêu cầu phê duyệt lại.

### Mã nguồn hoặc đầu vào thay đổi

Nếu commit, module ref, provider lockfile, file biến, policy bundle hoặc giá trị cấu hình có ảnh hưởng đến plan thay đổi, artifact cũ không còn đại diện cho cấu hình mới. Cần tạo lại plan và gắn approval mới.

### Môi trường hoặc danh tính thay đổi

Nếu account, project, subscription, region, workspace, backend key hoặc role thực thi thay đổi, phải coi đó là một mục tiêu triển khai khác. Approval cũ không được chuyển sang đích mới, kể cả khi tên môi trường vẫn là `production`.

### Plan hết hạn

Nên đặt thời hạn hiệu lực cho plan theo mức biến động của môi trường. Một plan production chờ quá lâu có thể không còn phản ánh trạng thái thực tế. Khi hết hạn, pipeline yêu cầu tạo plan mới và phê duyệt lại thay vì dùng artifact cũ.

## Concurrency và thứ tự triển khai

Hai lần apply cùng state cần được tuần tự hóa bằng state locking của backend và concurrency group của CI/CD. Nếu một pipeline khác thay đổi state trong khi plan đang chờ phê duyệt, saved plan có thể trở nên stale. Cần tạo lại plan và review lại.

Các state khác nhau có thể chạy song song nếu không có phụ thuộc vận hành. Tuy nhiên, nếu network state cung cấp output cho application state, pipeline cần điều phối thứ tự giữa hai đơn vị. Approval của application phải tham chiếu đúng phiên bản output hoặc release của network mà nó tiêu thụ.

Không nên giữ khóa state trong suốt thời gian chờ con người phê duyệt. Thay vào đó, dùng saved plan, kiểm tra tính mới của state khi apply và yêu cầu re-plan khi không còn hợp lệ.

## Phân quyền và trách nhiệm phê duyệt

Người tạo thay đổi, người review mã, người phê duyệt triển khai và danh tính thực thi có thể là các vai trò khác nhau. Với production hoặc thay đổi có rủi ro cao, tổ chức có thể yêu cầu người phê duyệt độc lập với người tạo thay đổi.

Một ma trận trách nhiệm đơn giản:

| Vai trò | Trách nhiệm | Bằng chứng cần lưu |
| --- | --- | --- |
| Tác giả thay đổi | Giải thích mục tiêu, phạm vi và rủi ro | Pull request, commit và mô tả thay đổi |
| Code reviewer | Đánh giá cấu hình và kiểm thử | Review decision gắn với commit |
| Người review plan | Đánh giá hành động cụ thể trong plan | Plan artifact ID/hash và nhận xét |
| Người phê duyệt môi trường | Cho phép triển khai vào môi trường được giao | Approval record gắn environment và plan hash |
| Pipeline identity | Thực thi plan đã duyệt với quyền được cấp | Role/subject, run ID và log apply |
| Người vận hành | Kiểm tra sức khỏe và xử lý sau triển khai | Kết quả health check, sự cố và xác nhận hoàn tất |

Không phải mọi thay đổi đều cần nhiều cấp phê duyệt. Có thể áp dụng mức kiểm soát theo rủi ro: dev dùng approval nhẹ hoặc tự động; staging yêu cầu review theo nhóm; production yêu cầu người phê duyệt được chỉ định và role apply riêng. Chính sách phải rõ ràng và được thực thi bởi hệ thống CI/CD.

## Policy check trước khi phê duyệt

Ngoài review thủ công, pipeline có thể kiểm tra plan bằng policy as code. Các quy tắc có thể từ chối hoặc yêu cầu phê duyệt bổ sung khi:

- Tạo tài nguyên ở region ngoài danh sách cho phép.
- Mở cổng quản trị hoặc database ra Internet.
- Tắt mã hóa, backup, logging hoặc giám sát bắt buộc.
- Cấp quyền IAM quá rộng.
- Thay thế hoặc xóa cơ sở dữ liệu, bucket hoặc tài nguyên lưu trữ quan trọng.
- Thay đổi account, project, subscription hoặc state key ngoài môi trường được phép.
- Plan có số lượng hành động destroy/replace vượt ngưỡng.

Policy cần được phiên bản hóa và gắn vào manifest. Nếu policy bundle thay đổi sau khi plan được tạo, phải xác định lại kết quả policy; với thay đổi ảnh hưởng quyết định phê duyệt, tạo plan hoặc đánh giá lại theo quy trình mới.

Policy check tự động không thay thế người chịu trách nhiệm cho các quyết định có ngữ cảnh nghiệp vụ. Nó giúp loại bỏ các thay đổi vi phạm quy tắc đã định nghĩa và làm nổi bật rủi ro cần review.

## Audit trail và khả năng truy vết

Sau mỗi lần triển khai, tổ chức cần có thể trả lời:

- Mã nguồn nào đã được triển khai và commit nào được dùng?
- Module, provider và policy version nào đã tham gia?
- Plan artifact nào được review và hash là gì?
- Người nào phê duyệt, phê duyệt lúc nào và cho môi trường nào?
- Pipeline run nào thực hiện apply và dùng danh tính nào?
- Backend, state key, workspace, account/project và region nào bị tác động?
- Kết quả apply và kiểm tra sau triển khai ra sao?
- Có ngoại lệ hoặc thao tác thủ công nào sau triển khai không?

Log nên được gửi đến nơi lưu trữ có kiểm soát truy cập và chống sửa đổi theo yêu cầu của tổ chức. Không ghi secret hoặc nội dung state đầy đủ vào audit log. Liên kết giữa commit, plan hash, approval record và run ID giúp điều tra mà không cần sao chép dữ liệu nhạy cảm.

## Các anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Approve pull request rồi apply branch hiện tại | Branch có thể đã di chuyển sang commit khác | Checkout commit SHA bất biến |
| Review plan dạng text nhưng apply plan file khác | Quyết định không gắn với artifact thực thi | Gắn plan hash và artifact ID vào approval |
| Approve chung cho “deploy production” | Không biết plan, state hoặc account nào được duyệt | Gắn approval với target và plan cụ thể |
| Plan staging nhưng apply bằng credential production | Phạm vi tác động khác với nội dung được review | Xác minh account, region, role và backend trước apply |
| Apply tạo plan mới sau approval | Nội dung thực thi chưa được người phê duyệt xem | Apply saved plan đã duyệt |
| Dùng lại approval sau khi commit hoặc biến thay đổi | Plan không còn đại diện cho cấu hình mới | Tạo plan mới và yêu cầu approval mới |
| Lưu `tfplan` ở artifact công khai | Có thể lộ dữ liệu nhạy cảm | Artifact riêng tư, mã hóa, hạn chế quyền và thời hạn lưu |
| Chỉ dựa vào tên workspace | Workspace không tạo ranh giới bảo mật | Xác minh backend, role và account đích |
| Cho phép người chạy tự chọn role production | Có thể vượt qua chính sách môi trường | Role được ràng buộc với protected environment và workload identity |
| Bỏ qua lỗi stale plan bằng cách tắt locking | Có thể ghi đè state hoặc áp dụng thay đổi cũ | Re-plan, review và approve lại |

## Checklist gắn phê duyệt với đúng cấu hình

Trước khi cho phép apply vào môi trường quan trọng, hãy xác nhận:

- Commit SHA được triển khai có đúng commit đã review không?
- Các module, provider, Terraform CLI và policy bundle có phiên bản đã xác định không?
- File biến và đầu vào có đúng với lần tạo plan không?
- Secret được tham chiếu bằng version phù hợp mà không lộ giá trị không?
- Backend, state key và workspace có đúng phạm vi được duyệt không?
- Account/project/subscription, region và role thực tế có khớp target không?
- Saved plan có artifact ID và SHA-256 được ghi trong manifest không?
- Người phê duyệt có xem đúng bản plan gắn với hash đó không?
- Approval record có ghi người, thời điểm, môi trường và plan hash không?
- Apply job có tải đúng artifact, xác minh hash và dùng đúng commit không?
- State có còn phù hợp với saved plan không; nếu stale đã tạo plan và approval mới chưa?
- Plan artifact và log có được bảo vệ như dữ liệu nhạy cảm không?
- Concurrency và state locking có ngăn apply xung đột không?
- Kết quả apply và kiểm tra sau triển khai có được lưu để audit không?

Phê duyệt IaC chỉ có ý nghĩa khi gắn với đúng phiên bản cấu hình và môi trường. Khi pipeline cố định commit, phụ thuộc và đầu vào; tạo saved plan; xác minh state và đích hạ tầng; bảo vệ artifact; rồi yêu cầu phê duyệt dựa trên plan hash trước khi apply chính artifact đó, tổ chức có thể truy vết quyết định và giảm nguy cơ triển khai khác với điều đã được review.
