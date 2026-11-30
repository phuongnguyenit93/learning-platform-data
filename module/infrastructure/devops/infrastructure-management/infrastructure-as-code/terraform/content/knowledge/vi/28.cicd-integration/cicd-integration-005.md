# Yêu cầu phê duyệt và apply đúng kế hoạch đã được chấp thuận

Trong pipeline Terraform, plan mô tả những thay đổi dự kiến đối với hạ tầng tại một thời điểm và trong một môi trường cụ thể. Người review cần hiểu tài nguyên nào sẽ được tạo, cập nhật, thay thế hoặc xóa trước khi pipeline được phép triển khai. Sau khi plan được chấp thuận, bước apply phải thực thi đúng kế hoạch đó để kết quả triển khai khớp với nội dung đã review.

Quy trình này cần kết hợp saved plan, kiểm soát artifact, cổng phê duyệt, danh tính triển khai, state locking và kiểm tra tính hợp lệ của plan. Chỉ có nút Approve trong CI/CD là chưa đủ nếu pipeline sau đó tạo một plan mới hoặc apply một commit khác. Mối liên hệ giữa source commit, môi trường, state, plan artifact và quyết định phê duyệt phải được giữ xuyên suốt.

## 1. Vì sao cần phê duyệt trước khi apply?

Terraform có thể quản lý network, compute, database, IAM, storage và nhiều tài nguyên có ảnh hưởng trực tiếp tới dịch vụ đang chạy. Một thay đổi sai có thể làm gián đoạn kết nối, thay thế database, mở rộng quyền truy cập hoặc xóa dữ liệu.

Review plan trước khi apply giúp xác nhận thay đổi đúng mục tiêu, phát hiện destroy/replacement ngoài dự kiến, kiểm tra tác động tới dữ liệu, mạng, bảo mật và chi phí, xác minh đúng môi trường, đồng thời lưu bằng chứng về plan và người đã phê duyệt.

Phê duyệt cần gắn với một plan cụ thể. Nếu cấu hình, state, provider version hoặc biến đầu vào thay đổi sau khi review, plan cũ có thể không còn đại diện cho hành động sắp thực hiện.

## 2. Phân biệt plan để review và plan được dùng để apply

Trong CI/CD thường có hai loại plan:

| Loại plan | Mục đích | Có thể dùng để apply không? |
|---|---|---|
| Speculative plan | Cho pull request xem tác động dự kiến | Thông thường không dùng làm artifact production |
| Saved plan | Được tạo bằng `terraform plan -out=...` và lưu thành artifact | Có thể apply chính file đó nếu còn hợp lệ |

Một pipeline có thể tạo speculative plan cho từng pull request để reviewer đánh giá sớm. Sau khi merge vào nhánh triển khai, pipeline được bảo vệ tạo saved plan trong đúng môi trường đích, đưa plan đó qua review/approval rồi apply chính artifact đã được chấp thuận.

Không dùng plan của nhánh thử nghiệm hoặc pull request chưa merge để triển khai production. Source commit được apply phải đúng commit đã được kiểm tra và phê duyệt theo chính sách release.

## 3. Quy trình tổng thể từ commit tới apply

~~~text
Pull request / Change request
          |
          v
Static checks and tests
          |
          v
Merge / protected deployment ref
          |
          v
Initialize exact backend and workspace
          |
          v
Create saved plan artifact
          |
          v
Policy checks and human review
          |
          v
Protected approval gate
          |
          v
Verify commit, environment and artifact
          |
          v
Apply the approved saved plan
          |
          v
Post-apply verification and audit record
~~~

Static checks xác minh chất lượng cấu hình; plan cho biết hành động; policy và reviewer đánh giá rủi ro; approval gate cấp quyền tiếp tục; apply thực thi artifact đã được chấp thuận; post-apply kiểm tra kết quả thực tế.

## 4. Chuẩn hóa môi trường trước khi tạo plan

Trước khi chạy, pipeline phải xác định root module, Terraform CLI version, backend type/key, workspace, provider source/version, account/project/subscription, region, input variables, provider identity, commit SHA và module dependency.

Ví dụ các lệnh xác minh:

~~~bash
terraform version
terraform workspace show
terraform providers
~~~

Nếu pipeline dùng workspace, hãy chọn rõ workspace theo environment và kiểm tra lại bằng `terraform workspace show`. Nếu dùng backend key riêng cho từng môi trường, xác minh key đã được khởi tạo đúng. Không suy ra environment chỉ từ tên branch hoặc tên job.

Provider identity cần được xác minh độc lập với workspace. Workspace tên production không bảo đảm provider đang trỏ tới production account. Với AWS có thể kiểm tra account bằng data source aws_caller_identity; với Azure hoặc Google Cloud, dùng cơ chế xác minh subscription/project tương ứng.

## 5. Khởi tạo dependency nhất quán

Pipeline nên dùng lock file đã được review để cài provider version nhất quán:

~~~bash
terraform init -input=false -lockfile=readonly
~~~

`-lockfile=readonly` yêu cầu Terraform không tự cập nhật `.terraform.lock.hcl` trong job. Nếu provider dependency không khớp lock file, pipeline cần báo lỗi để thay đổi dependency được xử lý trong commit riêng.

Nếu dự án dùng remote backend, `terraform init` cần khởi tạo đúng backend. Không dùng `-backend=false` trong job tạo saved plan cho môi trường thật vì khi đó pipeline không đọc state từ backend đích.

Giữ cùng Terraform CLI version, provider lock file, module source/ref và cấu hình trong cả job plan lẫn job apply. Nếu hai job dùng dependency selection khác nhau, không thể bảo đảm apply diễn giải plan theo cùng một bộ công cụ.

## 6. Tạo saved plan bằng terraform plan -out

Sau khi init và xác minh môi trường, tạo saved plan:

~~~bash
terraform plan \
  -input=false \
  -lock-timeout=5m \
  -out=tfplan
~~~

Saved plan chứa kế hoạch cụ thể để Terraform apply. Nó ghi nhận cấu hình, giá trị đầu vào, state trước đó và các thay đổi đã tính toán. Khi dùng file này với `terraform apply`, Terraform áp dụng nội dung đã lưu thay vì tạo một plan mới từ đầu.

Không tạo plan rồi chỉ lưu phần text output nếu pipeline cần bảo đảm apply đúng nội dung đã review. Text output hữu ích cho con người đọc, nhưng saved plan binary mới là artifact dùng trực tiếp cho lệnh apply.

Nếu plan không có thay đổi, pipeline có thể đánh dấu job là không cần apply theo quy ước. Không cần tạo một bước apply rỗng chỉ để hoàn tất pipeline.

## 7. Hiển thị plan cho reviewer

Có thể hiển thị plan đã lưu:

~~~bash
terraform show -no-color tfplan
~~~

Reviewer cần đọc tổng số resource add/change/destroy, resource bị replacement, thuộc tính thay đổi tại chỗ, network/IAM/encryption/backup/retention/database settings, dependency chain, output/endpoint thay đổi, cảnh báo drift và giá trị chưa xác định.

Nếu dùng JSON để tự động kiểm tra:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

JSON có thể cung cấp `resource_changes`, `change.actions`, `before`, `after` và `replace_paths` để policy engine hoặc công cụ review phân tích. Không chỉ dựa vào tổng số thay đổi; một thao tác xóa database có thể quan trọng hơn nhiều thay đổi tag.

## 8. Phân loại mức độ rủi ro trong plan

| Dấu hiệu | Rủi ro thường gặp | Cách xử lý |
|---|---|---|
| Create resource | Chi phí, quota, địa chỉ và policy mới | Xác minh phạm vi và cấu hình |
| Update in-place | Thay đổi behavior của dịch vụ | Đọc thuộc tính before/after |
| Destroy | Mất tài nguyên hoặc dữ liệu | Yêu cầu owner xác nhận và kiểm tra phụ thuộc |
| Replacement | Downtime, đổi ID/IP/endpoint hoặc mất dữ liệu | Review chuyên sâu, backup và kế hoạch cutover |
| IAM/policy change | Mở rộng hoặc thu hẹp quyền | Security review |
| Network rule change | Thay đổi luồng kết nối hoặc bề mặt truy cập | Network/security review |
| Database/storage change | Rủi ro dữ liệu, retention và khả năng phục hồi | Data owner review |

Policy engine có thể tự động chặn destroy production database hoặc mở ingress từ mọi địa chỉ. Policy check không thay thế người review; nó mã hóa các quy tắc đã thống nhất thành kiểm tra có thể lặp lại.

## 9. Cổng phê duyệt trong CI/CD

Approval gate phải nằm giữa bước tạo/review plan và bước apply. Cổng này có thể là protected environment, manual approval, deployment approval hoặc hệ thống change management.

Một approval request nên hiển thị environment, backend/workspace đích, commit SHA, pull request/change request, link tới plan summary/artifact viewer được bảo vệ, số lượng create/update/destroy/replacement, policy result, người tạo plan, thời điểm tạo và reviewer bắt buộc.

Không nên chỉ hiển thị một nút Approve mà thiếu ngữ cảnh. Reviewer cần truy cập được plan đã lưu và biết chính xác artifact nào sẽ được apply sau khi duyệt.

## 10. Phân quyền người tạo plan, người phê duyệt và người apply

Tách nhiệm vụ giúp giảm rủi ro một tài khoản tự tạo thay đổi rồi tự triển khai mà không có review độc lập.

| Vai trò | Trách nhiệm | Quyền thường cần |
|---|---|---|
| Contributor | Đề xuất thay đổi HCL | Commit/pull request, không có quyền apply production |
| Plan runner | Tạo plan và đọc trạng thái cloud | Đọc API cần thiết, truy cập backend và locking |
| Reviewer | Đánh giá plan và tác động | Đọc plan artifact, policy result và source diff |
| Approver | Chấp thuận triển khai | Quyền approve protected environment/change request |
| Apply runner | Thực thi saved plan đã duyệt | Quyền ghi cloud và backend trong phạm vi được cấp |
| Auditor | Kiểm tra bằng chứng và lịch sử | Đọc audit log, approval record và artifact theo chính sách |

Production thường cần người phê duyệt độc lập với người đề xuất hoặc có kiểm soát bổ sung cho thay đổi rủi ro cao. Quy tắc cụ thể phụ thuộc chính sách tổ chức.

## 11. Dùng danh tính triển khai ngắn hạn

Không nên lưu access key dài hạn trong repository hoặc pipeline variable nếu nền tảng hỗ trợ workload identity/OIDC. Plan runner và apply runner có thể dùng role riêng:

- Plan identity có quyền đọc resource và truy cập backend cần thiết.
- Apply identity có quyền tạo, cập nhật hoặc xóa resource trong phạm vi environment.
- Approver không cần cloud credential chỉ để phê duyệt.
- CI token chỉ có quyền truy cập repository/artifact cần thiết.

Credential nên có thời gian sống ngắn và được cấp theo job. Không chia sẻ cùng một secret dài hạn giữa development, staging và production. Khi một job bị lộ hoặc bị chiếm quyền, phạm vi tác động cần được giới hạn.

## 12. Apply đúng saved plan đã được chấp thuận

Sau khi approval gate thành công, apply runner lấy đúng artifact đã được review và chạy:

~~~bash
terraform apply -input=false tfplan
~~~

Khi truyền saved plan file, Terraform áp dụng các hành động đã lưu trong file. Lệnh này không tạo plan mới và không yêu cầu xác nhận tương tác như khi chạy `terraform apply` không có file plan. Vì vậy, pipeline approval gate phải là nơi quyết định có cho phép bước apply chạy hay không.

Không thay bằng:

~~~bash
terraform apply -auto-approve
~~~

Lệnh trên tạo một plan mới từ trạng thái hiện tại rồi apply mà không có prompt tương tác; nó không bảo đảm dùng nội dung saved plan đã được reviewer chấp thuận. Trong quy trình approval, apply job cần nhận file plan cụ thể và truyền file đó cho `terraform apply`.

## 13. Gắn approval với đúng artifact

Để tránh apply nhầm plan, lưu metadata đi cùng artifact:

| Metadata | Mục đích |
|---|---|
| Commit SHA | Xác định chính xác source đã tạo plan |
| Environment | Xác định môi trường đích |
| Backend/workspace | Xác định state mà plan sử dụng |
| Terraform version | Xác định CLI đã tạo plan |
| Lock file hash | Xác định provider selection |
| Plan file checksum | Phát hiện artifact bị thay đổi |
| Run ID | Liên kết plan với pipeline run |
| Approval record | Bằng chứng ai đã chấp thuận và lúc nào |

Có thể tạo checksum:

~~~bash
sha256sum tfplan
~~~

Trên Windows có thể dùng `Get-FileHash -Algorithm SHA256`. Apply job tính lại checksum và so sánh với giá trị đã lưu trong metadata hoặc manifest được bảo vệ.

Checksum giúp phát hiện artifact bị thay đổi ngoài ý muốn; nó không thay thế phân quyền artifact, chữ ký số hoặc kiểm soát nguồn tạo artifact. Người có quyền sửa cả plan lẫn manifest vẫn có thể thay cả hai. Với yêu cầu cao, dùng artifact store bất biến, provenance hoặc chữ ký từ hệ thống build tin cậy.

Saved plan và JSON plan có thể chứa input values, prior state, planned values và dữ liệu nhạy cảm. Lưu chúng trong artifact store có phân quyền, mã hóa khi truyền/lưu, retention ngắn và audit; không commit vào Git hoặc in toàn bộ JSON ra log công khai. Plan summary hiển thị cho reviewer cũng cần loại bỏ secret và giới hạn thông tin hạ tầng theo chính sách.

## 14. Không tái sử dụng plan giữa các môi trường

Plan được tạo cho một backend, state, workspace, provider configuration và input cụ thể. Không dùng saved plan của development để apply staging hoặc production, kể cả khi HCL giống nhau.

~~~text
development/
  plan artifact: dev.tfplan
staging/
  plan artifact: staging.tfplan
production/
  plan artifact: prod.tfplan
~~~

Đây chỉ là ví dụ tên artifact. Mỗi plan phải được tạo bằng đúng backend/workspace và provider identity của môi trường tương ứng, sau đó review/approve theo chính sách của môi trường đó.

## 15. Xử lý plan đã stale

Saved plan chỉ hợp lệ với trạng thái mà nó được tạo. Nếu state thay đổi sau khi plan được tạo, Terraform có thể từ chối apply vì plan đã stale. Thay đổi có thể đến từ pipeline khác, thao tác thủ công, import, state mv, refresh-only apply hoặc deployment khác.

Khi apply báo plan không còn hợp lệ:

1. Dừng apply job và giữ log/artifact để điều tra.
2. Xác định state hoặc hạ tầng đã thay đổi bởi ai và vì sao.
3. Không dùng force, không chỉnh sửa saved plan và không bỏ qua kiểm tra stale.
4. Tạo plan mới trên trạng thái hiện tại.
5. Review lại các hành động và yêu cầu approval mới.
6. Apply artifact mới sau khi được chấp thuận.

Không coi approval cũ là phê duyệt cho plan mới. Nội dung hành động có thể đã thay đổi sau khi state được cập nhật.

## 16. State locking và chạy đồng thời

Backend hỗ trợ locking giúp ngăn nhiều Terraform operation ghi cùng state cùng lúc. CI/CD cũng cần concurrency control ở cấp pipeline: hai run production không nên cùng tạo và apply plan trên một state trong khi run khác đang triển khai. Có thể cấu hình hàng đợi hoặc concurrency group theo backend key/workspace.

Không dùng `-lock=false` để vượt qua lock conflict. Nếu lock bị giữ do job đã chết, xác minh owner và trạng thái operation trước khi dùng quy trình force-unlock được phê duyệt. Không force-unlock khi một process Terraform khác vẫn đang chạy.

Locking chỉ bảo vệ cùng một state. Hai root module dùng hai state khác nhau vẫn có thể cùng quản lý một resource cloud; cần quản lý ownership và phạm vi state để tránh xung đột.

## 17. Thay đổi source sau khi plan đã được duyệt

Nếu commit hoặc cấu hình thay đổi sau khi reviewer approve, pipeline không nên apply plan cũ một cách âm thầm. Ví dụ: pull request được cập nhật thêm commit, module source/provider lock file thay đổi, var-file đổi, backend/workspace hoặc provider identity đổi, hay pipeline checkout nhầm branch.

Apply job cần checkout đúng commit đã tạo plan và xác minh metadata trước khi apply. Nếu source khác commit đã duyệt, hủy approval và yêu cầu tạo plan mới. Không chỉ kiểm tra tên branch; dùng commit SHA để xác định chính xác source.

## 18. Quy trình phê duyệt theo mức độ rủi ro

| Mức rủi ro | Ví dụ | Phê duyệt gợi ý |
|---|---|---|
| Thấp | Tag, mô tả, output không nhạy cảm | Một reviewer hạ tầng |
| Trung bình | Instance size, subnet, policy ứng dụng | Reviewer hạ tầng và service owner |
| Cao | IAM privilege, firewall ingress, encryption, database parameter | Infrastructure/security hoặc data owner |
| Rất cao | Destroy production database, network core, key material | Hai người phê duyệt độc lập và change window |

Ma trận phải phù hợp với quy định tổ chức. Có thể dùng policy-as-code để tự động chặn hành động không được phép, nhưng reviewer vẫn cần xem xét bối cảnh kinh doanh và khả năng phục hồi.

## 19. Ví dụ pipeline tổng quát

Ví dụ dưới đây minh họa cấu trúc các job, không gắn với một CI vendor cụ thể:

~~~yaml
stages:
  - validate
  - plan
  - approve
  - apply

validate:
  script:
    - terraform fmt -check -recursive
    - terraform init -backend=false -lockfile=readonly
    - terraform validate

plan_production:
  environment: production
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform workspace select production
    - terraform plan -input=false -lock-timeout=5m -out=tfplan
    - terraform show -no-color tfplan
  artifacts:
    paths:
      - tfplan
    expire_in: 1 day

approve_production:
  when: manual
  needs:
    - plan_production

apply_production:
  environment: production
  needs:
    - job: plan_production
      artifacts: true
    - job: approve_production
      artifacts: false
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform workspace select production
    - terraform apply -input=false tfplan
~~~

Đây là pseudoconfiguration để minh họa dependency giữa các job. Cú pháp stages, needs, when, artifacts và approval gate thay đổi theo CI platform; cần ánh xạ sang cơ chế chính thức của hệ thống đang dùng.

Pipeline thực tế cần bổ sung checkout commit cố định, xác minh account/provider identity, truyền artifact an toàn giữa job, kiểm tra checksum, phân quyền plan/apply, concurrency group, policy checks và xử lý stale plan. Không dùng ví dụ tối giản này làm pipeline production mà chưa bổ sung các kiểm soát đó.

## 20. Không để pull request không tin cậy chạy với quyền production

Pull request từ fork hoặc nguồn không tin cậy có thể sửa workflow, script hoặc Terraform code. Không cấp credential production cho job chạy code chưa được review.

Một mô hình an toàn:

- Job pull request chỉ chạy static validation và test không cần credential nhạy cảm.
- Nếu cần plan speculative, dùng quyền đọc giới hạn trong môi trường cô lập hoặc dữ liệu mock.
- Saved plan production chỉ được tạo từ protected branch/ref và workflow tin cậy.
- Apply chỉ chạy qua protected environment sau approval.
- Không để contributor tự sửa workflow để bỏ qua approval gate.

Bảo vệ CI configuration cũng quan trọng như bảo vệ HCL. Một workflow có quyền apply production nhưng cho phép code không tin cậy thay đổi có thể trở thành đường vượt qua kiểm soát phê duyệt.

## 21. Audit trail và bằng chứng triển khai

Sau mỗi lần apply, lưu bằng chứng đủ để trả lời ai tạo plan, từ commit nào, cho environment/backend/workspace nào; plan artifact có checksum/provenance gì; policy nào đã chạy; ai review và approve; approval gắn với run ID/change request nào; apply job dùng identity nào; apply thành công hay thất bại; post-apply verification đã xác nhận điều gì.

Audit record cần được lưu ở hệ thống có phân quyền và retention phù hợp. Không lưu nguyên state hoặc plan JSON vào audit log nếu chỉ cần metadata và summary; giảm dữ liệu nhạy cảm được sao chép.

## 22. Xử lý apply thất bại sau approval

Nếu apply bắt đầu nhưng thất bại giữa chừng, state và hạ tầng có thể đã thay đổi một phần. Không chạy lại một cách mù quáng hoặc tái sử dụng plan cũ.

1. Giữ log và xác định resource/action cuối cùng đã thực hiện.
2. Xác minh state hiện tại và remote infrastructure.
3. Kiểm tra state lock đã được giải phóng hay chưa.
4. Chạy plan mới để xác định trạng thái còn lại.
5. Đánh giá resource bị tạo một phần, replacement hoặc dependency bị ảnh hưởng.
6. Tạo change plan mới và review/approve lại nếu có hành động mới.
7. Chỉ apply sau khi hiểu rõ trạng thái và có phương án phục hồi.

Terraform apply có thể ghi state trong quá trình thực thi. Vì vậy, một apply thất bại không có nghĩa mọi resource đều giữ nguyên. Luôn kiểm tra state và cloud trước lần chạy tiếp theo.

## 23. Post-apply verification

Sau khi apply thành công, pipeline nên chạy `terraform plan` lại để phát hiện thay đổi còn lại; kiểm tra resource quan trọng bằng state hoặc provider/API; kiểm tra endpoint, network connectivity và health check; xác minh encryption, backup, retention và IAM policy; kiểm tra monitoring/log và cảnh báo; ghi nhận output cần thiết mà không làm lộ secret.

Plan sau apply không thay thế kiểm tra chức năng của ứng dụng. Với thay đổi database, network hoặc load balancer, cần kiểm tra hành vi thực tế mà người dùng dịch vụ phụ thuộc.

## 24. Những lỗi thường gặp trong approval/apply workflow

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Apply tạo plan mới sau approval | Apply job chạy `terraform apply` không truyền saved plan | Truyền đúng file plan đã duyệt |
| Plan artifact không tồn tại ở apply job | Artifact không được truyền hoặc đã hết retention | Dùng artifact dependency và thời hạn lưu phù hợp |
| Plan stale | State thay đổi sau lúc tạo plan | Tạo plan mới và yêu cầu approval mới |
| Apply nhầm environment | Backend/workspace/provider identity không được xác minh | Kiểm tra metadata và account identity trước apply |
| Provider version khác giữa plan/apply | Lock file hoặc CLI version không đồng nhất | Dùng cùng commit và lock file readonly |
| Approval không gắn với plan | Cổng duyệt chỉ approve job chung | Gắn approval với run ID, commit và plan checksum |
| Hai pipeline chạy đồng thời | Thiếu concurrency control | Serialize theo backend key/workspace |
| Reviewer không xem được nội dung | Artifact permission hoặc report không phù hợp | Cấp quyền đọc tối thiểu và hiển thị plan summary an toàn |
| Secret xuất hiện trong log/artifact | Plan/JSON chứa dữ liệu nhạy cảm | Bảo vệ artifact, lọc log và rotate nếu bị lộ |
| Apply lỗi giữa chừng | API, quota, provider hoặc resource dependency | Kiểm tra state/remote rồi tạo plan mới |

## 25. Checklist trước khi approve

Reviewer nên xác nhận:

- [ ] Đúng repository, commit SHA và change request.
- [ ] Đúng environment, backend key và workspace.
- [ ] Provider identity trỏ tới đúng account/project/subscription.
- [ ] Terraform CLI và provider lock file đúng phiên bản.
- [ ] Plan artifact được tạo từ đúng source và chưa bị thay đổi.
- [ ] Tất cả create/update/destroy/replacement đã được giải thích.
- [ ] Không có destroy hoặc replacement ngoài mục tiêu.
- [ ] IAM, network, encryption và dữ liệu đã được review phù hợp.
- [ ] Policy checks và test bắt buộc đã đạt.
- [ ] Có backup, rollback hoặc cutover plan khi cần.
- [ ] Reviewer có đủ thẩm quyền và độc lập theo chính sách.

## 26. Checklist trước khi apply

Apply runner cần xác nhận:

- [ ] Approval gate đã hoàn tất cho đúng run và đúng artifact.
- [ ] Checkout đúng commit SHA đã tạo plan.
- [ ] Backend, workspace và provider identity vẫn đúng.
- [ ] Terraform CLI và `.terraform.lock.hcl` khớp với job plan.
- [ ] Saved plan tồn tại, checksum/provenance hợp lệ và chưa hết hạn.
- [ ] Không có deployment khác làm thay đổi state sau plan.
- [ ] State lock được sử dụng bình thường.
- [ ] Apply command truyền chính saved plan đã được chấp thuận.
- [ ] Log và artifact được bảo vệ.
- [ ] Có bước post-apply verification và thông báo kết quả.

## 27. Thực hành tốt

Luôn tạo saved plan bằng `terraform plan -out`, hiển thị nội dung cho reviewer và gắn approval với đúng commit, environment, backend/workspace và plan artifact. Sau khi phê duyệt, apply job phải truyền chính file plan đó cho `terraform apply`. Nếu state hoặc source thay đổi làm plan stale, tạo plan mới và review lại thay vì cố dùng artifact cũ.

Tách quyền contributor, plan runner, approver và apply runner; ưu tiên credential ngắn hạn; bảo vệ saved plan như dữ liệu nhạy cảm; dùng locking và concurrency control để tránh nhiều pipeline ghi cùng state. Ghi lại approval, artifact provenance và kết quả apply để có thể kiểm toán.

Phê duyệt và apply đúng kế hoạch giúp pipeline Terraform có thể giải thích được từ thay đổi source tới hành động trên hạ tầng. Khi plan, approval và apply được liên kết chặt chẽ, nhóm giảm nguy cơ triển khai nhầm môi trường, tránh thay đổi chưa được review và duy trì quyền kiểm soát rõ ràng đối với production.
