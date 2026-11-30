# Liên kết pull request với plan, thay đổi thực tế và yêu cầu công việc

## 1. Vì sao cần liên kết các dấu vết thay đổi?

Một thay đổi hạ tầng thường bắt đầu từ yêu cầu công việc, được thực hiện trong một nhánh mã nguồn, xem xét qua pull request (PR), đánh giá bằng `terraform plan`, sau đó được phê duyệt và áp dụng vào môi trường. Sau triển khai, nhóm cần xác nhận tài nguyên thực tế đã thay đổi đúng như kế hoạch.

Nếu các bước này không được liên kết, người vận hành khó trả lời những câu hỏi cơ bản: thay đổi này phục vụ yêu cầu nào, ai đề xuất, commit nào tạo ra plan, plan nào đã được duyệt, pipeline nào đã apply và hạ tầng thực tế hiện ra sao. Khi có sự cố, thiếu liên kết khiến việc điều tra và rollback mất nhiều thời gian.

Một quy trình cộng tác tốt duy trì chuỗi truy vết từ đầu đến cuối:

```mermaid
flowchart LR
  W[Work item / Ticket] --> P[Pull request]
  P --> C[Commit SHA]
  C --> T[Terraform plan artifact]
  T --> A[Review / Approval]
  A --> R[Apply run]
  R --> E[Evidence: outputs, tests, actual resources]
  E --> W
```

Mỗi mắt xích cần có định danh có thể tra cứu và liên kết tới bằng chứng của bước kế tiếp. Mục tiêu là để một người không tham gia triển khai vẫn có thể lần theo lịch sử thay đổi từ yêu cầu ban đầu đến kết quả trên hạ tầng.

## 2. Vai trò của từng thành phần trong chuỗi truy vết

| Thành phần | Vai trò | Thông tin cần liên kết |
| --- | --- | --- |
| Work item / ticket | Mô tả nhu cầu, lý do và tiêu chí hoàn thành | ID yêu cầu, người yêu cầu, mức ưu tiên, phạm vi và điều kiện nghiệm thu |
| Pull request | Đề xuất thay đổi mã nguồn để thực hiện yêu cầu | PR ID/URL, reviewer, quyết định review, commit và ticket liên quan |
| Commit | Đóng băng nội dung mã nguồn tại một thời điểm | Commit SHA, repository, nhánh và tác giả |
| Terraform plan | Mô tả thay đổi Terraform dự kiến | Plan artifact, commit nguồn, môi trường, workspace, backend và provider lock |
| Approval | Xác nhận plan cụ thể được phép triển khai | Danh tính approver, thời điểm, quyết định, lý do và plan hash |
| Apply run | Thực thi plan đã duyệt | Pipeline run ID, actor, artifact được apply, thời gian và kết quả |
| Bằng chứng sau triển khai | Xác nhận kết quả thực tế | Resource address/ID, output, kiểm thử, log, health check và ticket cập nhật |

PR mô tả thay đổi mã nguồn, còn plan mô tả tác động Terraform dự kiến đối với state và hạ tầng ở một môi trường cụ thể. Apply run ghi nhận thao tác thực thi, trong khi kiểm tra sau triển khai xác nhận dịch vụ thực tế hoạt động như mong đợi. Không nên xem một trong các thành phần này là thay thế cho những thành phần còn lại.

## 3. Bắt đầu từ yêu cầu công việc

Work item hoặc ticket nên mô tả vấn đề và kết quả mong muốn thay vì chỉ ghi tên kỹ thuật của thay đổi. Ví dụ, yêu cầu “tạo subnet private cho dịch vụ báo cáo” cần nêu thêm:

- Môi trường và hệ thống chịu ảnh hưởng.
- Lý do cần subnet mới và workload sẽ sử dụng nó.
- CIDR dự kiến, quy tắc định tuyến và yêu cầu kết nối.
- Điều kiện bảo mật, logging và giám sát.
- Phụ thuộc vào VPC, NAT gateway, route table hoặc security group.
- Tác động chi phí và giới hạn địa chỉ IP.
- Cách kiểm tra sau triển khai và tiêu chí nghiệm thu.

Yêu cầu cần có ID duy nhất, ví dụ `INFRA-482`. Dùng ID này trong tiêu đề hoặc mô tả PR, commit message, pipeline metadata và bản ghi triển khai để các hệ thống có thể liên kết tự động hoặc tra cứu thủ công.

Một work item tốt cũng xác định người sở hữu dịch vụ và người có quyền chấp thuận nếu thay đổi chạm tới môi trường quan trọng. Nếu phạm vi thay đổi vượt quá yêu cầu ban đầu, cần cập nhật ticket hoặc mở yêu cầu bổ sung trước khi triển khai.

## 4. Liên kết pull request với work item

PR là nơi reviewer xem xét thay đổi mã nguồn, lý do, cách triển khai và rủi ro. Phần mô tả PR nên chứa liên kết trực tiếp tới ticket, thay vì chỉ ghi một câu chung chung như “update Terraform”.

Ví dụ mẫu nội dung PR:

```markdown
## Work item
- Ticket: INFRA-482
- Mục tiêu: Tạo private subnet cho reporting service
- Owner dịch vụ: Data Platform

## Phạm vi thay đổi
- Thêm subnet private trong VPC hiện tại
- Cập nhật route table association
- Gắn tag owner và environment

## Terraform plan
- Environment: staging
- Workspace: staging
- Plan artifact: terraform-staging-tfplan
- Pipeline run: infra-plan-5831

## Rủi ro và kiểm tra
- Không thay thế VPC hiện tại
- Xác minh route và CIDR không chồng lấn
- Kiểm tra kết nối từ reporting service sau apply

## Phê duyệt và triển khai
- Reviewer kỹ thuật: pending
- Approver môi trường: pending
- Apply run: pending
```

Các giá trị trên là ví dụ. Khi dùng thực tế, thay bằng ID và liên kết của hệ thống đang vận hành. Không điền trạng thái approve hoặc apply trước khi các hành động đó thực sự hoàn tất.

PR nên có các liên kết tới pipeline kiểm tra, plan artifact hoặc trang review plan. Nếu nền tảng hỗ trợ, có thể dùng automation để hiển thị trạng thái plan và approval ngay trong PR.

## 5. Gắn plan với đúng commit

Plan chỉ có ý nghĩa khi biết nó được tạo từ phiên bản cấu hình nào. Pipeline nên ghi nhận ít nhất repository, commit SHA, PR ID, Terraform version, provider lock file, thư mục root module, backend, workspace và bộ biến đầu vào.

Ví dụ tạo plan trong pipeline:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform show -no-color tfplan > plan.txt
```

Pipeline lưu `tfplan` như artifact được bảo vệ và liên kết artifact với commit SHA của lần chạy. `plan.txt` giúp reviewer đọc nội dung, còn `tfplan` là saved plan được Terraform dùng ở bước apply.

Không nên tạo plan từ một commit rồi gắn nó vào PR đã thay đổi thêm commit mới mà không tạo lại plan. Nếu nội dung PR thay đổi sau khi plan được tạo, plan cũ không còn đại diện cho mã nguồn đang được review. Cần chạy lại plan trên commit mới và review artifact mới.

### 5.1. Phân biệt commit của nhánh và commit được triển khai

Một số hệ thống CI tạo plan từ merge commit giả lập giữa nhánh PR và nhánh đích; hệ thống khác tạo plan từ head commit của nhánh PR. Khi PR được merge, commit cuối cùng có thể khác commit đã tạo plan.

Quy trình phải ghi rõ plan được tạo từ commit nào và apply artifact đó trong ngữ cảnh nào. Nếu chính sách yêu cầu triển khai đúng commit sau merge, pipeline cần tạo plan cho commit sau merge rồi thực hiện review/approval tương ứng. Không giả định plan từ nhánh PR tự động đại diện cho mã nguồn đã merge.

### 5.2. Một commit có thể tạo nhiều plan

Cùng một commit có thể tạo các plan khác nhau cho dev, staging và production vì backend, workspace, biến, provider credentials hoặc dữ liệu thực tế khác nhau. Do đó, commit SHA một mình chưa đủ nhận diện plan.

Mỗi plan cần gắn với môi trường, workspace, backend/state identity, thời điểm tạo và artifact hash. Approval cho plan staging không mặc nhiên cho phép apply plan production.

## 6. Liên kết plan artifact và approval

Saved plan được tạo bằng `terraform plan -out=tfplan` chứa kế hoạch đã tính toán. Người review có thể xem bằng:

```bash
terraform show -no-color tfplan
```

Hoặc xuất JSON để công cụ policy phân tích:

```bash
terraform show -json tfplan > tfplan.json
```

Approval cần gắn với đúng artifact đã được review. Có thể tính SHA-256 của tệp plan:

```bash
sha256sum tfplan
```

Lưu hash cùng commit SHA, PR ID, pipeline run ID, môi trường và danh tính approver. Bước apply tải đúng artifact, xác minh hash và chạy:

```bash
terraform apply tfplan
```

Nếu hash không khớp, artifact bị thay thế, approval đã hết hạn hoặc plan không còn hợp lệ với state hiện tại, pipeline phải dừng và yêu cầu tạo plan mới. Không tạo plan mới âm thầm rồi áp dụng dưới approval của artifact cũ.

Tệp `tfplan` và JSON plan có thể chứa dữ liệu nhạy cảm. Cần giới hạn quyền tải xuống, tránh đưa vào log công khai, đặt thời hạn lưu giữ và không commit artifact vào repository.

## 7. Review nội dung plan trong ngữ cảnh yêu cầu

Reviewer nên so sánh plan với mục tiêu và tiêu chí nghiệm thu của ticket. Ví dụ ticket yêu cầu thêm một subnet private thì plan cần được kiểm tra để xác nhận:

- Đúng VPC và region.
- CIDR không xung đột với subnet hiện có.
- Subnet mới không vô tình có route trực tiếp ra Internet.
- Route table và network ACL đúng yêu cầu.
- Tag owner, environment và cost center đầy đủ.
- Không có thao tác thay thế hoặc xóa tài nguyên ngoài phạm vi.
- Tác động chi phí phù hợp với yêu cầu.

Nếu plan chứa thao tác không giải thích được bằng ticket hoặc PR, cần yêu cầu làm rõ trước khi approve. Không nên chấp thuận một plan chỉ vì pipeline xanh hoặc số lượng tài nguyên tạo/xóa có vẻ nhỏ.

Đối với thay đổi IAM, security group, encryption, database hoặc storage, cần reviewer có chuyên môn phù hợp. Thay đổi rủi ro cao có thể cần người phê duyệt tách biệt với người tạo plan và người viết PR.

## 8. Phân biệt thay đổi dự kiến, thay đổi đã apply và trạng thái thực tế

Ba giai đoạn cần được ghi nhận riêng:

| Giai đoạn | Bằng chứng | Ý nghĩa |
| --- | --- | --- |
| Planned | Saved plan và nội dung `terraform show` | Terraform dự định thực hiện thao tác nào |
| Applied | Apply run, log và kết quả lệnh apply | Terraform đã thực thi những thao tác nào và lệnh kết thúc ra sao |
| Observed | Cloud inventory, health check, output, test và log dịch vụ | Hạ tầng/dịch vụ thực tế đang ở trạng thái nào |

Một plan có thể được approve nhưng apply thất bại giữa chừng. Apply có thể thành công nhưng dịch vụ vẫn chưa khỏe do lỗi ứng dụng hoặc phụ thuộc bên ngoài. Ngược lại, một thao tác có thể hoàn tất nhưng trạng thái thực tế sau đó bị thay đổi thủ công.

Vì vậy, không cập nhật ticket thành “hoàn tất” chỉ vì plan được duyệt hoặc pipeline bắt đầu apply. Cần kiểm tra kết quả apply và các tiêu chí nghiệm thu sau triển khai.

## 9. Ghi nhận thay đổi thực tế sau apply

Sau khi pipeline áp dụng saved plan, cần lưu lại:

- Apply run ID và liên kết log.
- Actor hoặc service identity thực hiện apply.
- Thời gian bắt đầu/kết thúc và trạng thái thành công/thất bại.
- Commit SHA, PR ID và plan artifact hash đã được apply.
- Workspace, backend/state identity và môi trường.
- Các resource address có thay đổi và ID thực tế do provider trả về.
- Output cần thiết cho hệ thống phụ thuộc, được xử lý theo chính sách bảo mật.
- Kết quả kiểm thử sau triển khai và ngoại lệ nếu có.

Có thể dùng `terraform output` để đọc các giá trị output đã lưu trong state sau apply:

```bash
terraform output
terraform output -json
```

Output là bằng chứng hữu ích nhưng không thay thế việc kiểm tra dịch vụ. Ví dụ, lấy được load balancer DNS name không chứng minh ứng dụng đã phục vụ request thành công. Cần bổ sung health check, kiểm thử kết nối hoặc xác nhận từ hệ thống giám sát phù hợp.

Nếu apply thất bại, ghi nhận phần thao tác đã hoàn tất, thông báo lỗi và trạng thái state. Không giả định toàn bộ plan được rollback tự động; Terraform có thể đã tạo hoặc cập nhật một số tài nguyên trước khi gặp lỗi. Cần chạy plan mới và đánh giá trạng thái hiện tại trước khi tiếp tục.

## 10. Đối chiếu plan với thực tế và phát hiện drift

Sau triển khai, trạng thái thực tế có thể khác plan vì thay đổi thủ công, automation khác hoặc hành vi của dịch vụ. Nhóm cần có quy trình phát hiện và xử lý drift.

Một số dấu hiệu cần kiểm tra:

- Resource bị sửa trực tiếp trên cloud console hoặc CLI.
- Có tài nguyên được tạo ngoài Terraform trong phạm vi Terraform quản lý.
- Có tài nguyên bị xóa hoặc thay đổi thuộc tính sau apply.
- Output, địa chỉ IP, endpoint hoặc trạng thái dịch vụ khác với kỳ vọng.
- Lần plan tiếp theo phát hiện thay đổi dù repository không có commit mới.

Khi phát hiện drift, không nên tự động apply ngay mà chưa xác định nguồn gốc. Cần phân biệt thay đổi ngoài ý muốn với thay đổi khẩn cấp có chủ đích. Nếu thay đổi là hợp lệ, cập nhật cấu hình hoặc quy trình quản lý để phản ánh trạng thái mong muốn; nếu không hợp lệ, lập kế hoạch đưa hạ tầng về chuẩn và review tác động.

Gắn báo cáo drift với ticket hoặc incident mới, đồng thời liên kết commit/PR nếu cần thay đổi mã nguồn. Điều này giúp giữ lịch sử giải thích tại sao hạ tầng thực tế khác với cấu hình trước đó.

## 11. Cập nhật PR và work item sau triển khai

Sau apply, PR hoặc ticket nên được cập nhật bằng bằng chứng thực tế:

- Plan artifact và hash đã được phê duyệt.
- Approval record và danh tính người chấp thuận.
- Apply run ID, actor, thời gian và kết quả.
- Resource ID hoặc output cần thiết để hệ thống khác sử dụng.
- Kết quả health check, smoke test hoặc kiểm thử tích hợp.
- Các cảnh báo, drift hoặc bước theo dõi còn lại.
- Liên kết tới dashboard, log hoặc change record có liên quan.

Không đưa secret, state file hoặc toàn bộ plan JSON vào comment PR. Chỉ cung cấp liên kết đến artifact có kiểm soát quyền truy cập và các thông tin cần thiết để reviewer/owner hiểu kết quả.

Nếu triển khai một phần hoặc cần xử lý tiếp, ticket nên giữ trạng thái đang thực hiện hoặc bị chặn và ghi rõ bước còn lại. Nếu phải mở incident, liên kết incident với PR và pipeline run để bảo toàn chuỗi truy vết.

## 12. Phân vai và kiểm soát thay đổi trong nhóm

Để chuỗi truy vết đáng tin cậy, nhóm cần xác định ai chịu trách nhiệm cho từng bước:

| Hoạt động | Người chịu trách nhiệm chính | Bằng chứng |
| --- | --- | --- |
| Mô tả nhu cầu | Requester/service owner | Work item có mục tiêu và tiêu chí nghiệm thu |
| Viết cấu hình | Engineer | Commit và PR |
| Tạo plan | CI service identity hoặc operator được cấp quyền | Plan artifact và metadata |
| Review kỹ thuật | Reviewer | Comment/decision trong PR hoặc hệ thống review |
| Phê duyệt môi trường | Approver có thẩm quyền | Approval record gắn với artifact |
| Apply | Deployment pipeline/service identity | Apply run và log |
| Xác minh sau triển khai | Service owner/operations | Health check, test và cập nhật ticket |

Với production, nên tách quyền viết mã, quyền approve và quyền apply theo chính sách. Pipeline có thể tự động apply sau approval nhưng cần bảo đảm approval được xác thực, chưa bị thu hồi và gắn đúng artifact.

Không chia sẻ credential dùng chung giữa các kỹ sư để “đơn giản hóa” truy vết. Sử dụng danh tính cá nhân cho review và danh tính workload riêng cho pipeline; lưu actor của mỗi thao tác để audit có thể phân biệt người quyết định với hệ thống thực thi.

## 13. Mẫu manifest liên kết work item, PR, plan và apply

Tổ chức có thể lưu metadata triển khai trong hệ thống ticket, CI/CD hoặc kho audit. Ví dụ YAML minh họa:

```yaml
change:
  work_item: INFRA-482
  repository: infrastructure-live
  pull_request: 284
  commit_sha: 7f3a1d9c...
  environment: staging
  workspace: staging
  backend_ref: staging-state/terraform.tfstate

plan:
  pipeline_run: infra-plan-5831
  terraform_version: 1.9.x
  provider_lock_digest: sha256:...
  artifact: tfplan
  sha256: 4b1c...
  created_at: 2026-11-30T09:30:00Z

approval:
  reviewer: reviewer@example.org
  approver: approver@example.org
  decision: approved
  approved_at: 2026-11-30T10:00:00Z

apply:
  pipeline_run: infra-apply-5832
  actor: deployment-service
  artifact_sha256: 4b1c...
  completed_at: 2026-11-30T10:12:00Z
  result: succeeded

verification:
  health_check: passed
  work_item_updated: true
```

Các giá trị là dữ liệu giả lập để minh họa cấu trúc. Trong môi trường thật, dùng định danh và timestamp từ hệ thống; không ghi password, token, access key hoặc giá trị sensitive vào manifest. `backend_ref` chỉ nên chứa định danh an toàn, không chứa thông tin xác thực.

## 14. Các trường hợp cần tạo plan và approval mới

Plan đã được review không thể dùng làm sự chấp thuận chung cho mọi thay đổi tiếp theo. Cần tạo plan mới và review lại khi:

- Có commit mới làm thay đổi cấu hình Terraform.
- Provider version hoặc `.terraform.lock.hcl` thay đổi.
- Bộ biến đầu vào hoặc cấu hình môi trường thay đổi.
- Backend/workspace hoặc state đích thay đổi.
- Plan artifact bị thay thế hoặc hash không khớp.
- Saved plan hết hạn theo chính sách hoặc không còn hợp lệ với state hiện tại.
- Có thay đổi lớn trong thực tế sau khi plan được tạo.
- Approval bị thu hồi hoặc phạm vi thay đổi đã được duyệt không còn đúng.

Nếu chỉ sửa tài liệu PR mà không thay đổi mã nguồn hoặc đầu vào, nhóm có thể giữ nguyên plan nếu chính sách cho phép. Tuy nhiên, cần bảo đảm reviewer vẫn đang xem đúng artifact và nội dung giải thích không che giấu thay đổi kỹ thuật.

## 15. Lỗi thường gặp khi liên kết các hệ thống

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| PR không có work item ID | Không rõ lý do kinh doanh của thay đổi | Bắt buộc liên kết ticket trong template hoặc policy |
| Plan không gắn commit SHA | Không biết mã nguồn nào tạo ra plan | Ghi repository, commit và pipeline run vào metadata |
| Dùng plan của commit cũ | Apply nội dung khác với PR đang review | Tạo plan mới sau mỗi thay đổi mã nguồn liên quan |
| Chỉ lưu ảnh chụp plan | Thiếu artifact có thể kiểm tra và dùng để apply | Lưu saved plan và bản hiển thị được bảo vệ |
| Approval không gắn plan hash | Không chứng minh được artifact nào đã được duyệt | Lưu hash và xác minh lại trước apply |
| Apply tạo plan mới sau approval | Kết quả thực thi có thể khác kế hoạch được review | Apply đúng saved plan đã được phê duyệt |
| Ticket đóng ngay sau khi plan pass | Chưa chứng minh tài nguyên đã apply và dịch vụ hoạt động | Chỉ hoàn tất sau apply và kiểm tra nghiệm thu |
| Không lưu apply run ID | Khó truy vết actor và kết quả thực tế | Ghi pipeline run, actor, thời gian và log |
| Bỏ qua drift | Hạ tầng thực tế lệch khỏi cấu hình mà nhóm không biết | Lập lịch plan/kiểm tra drift và liên kết incident hoặc PR |
| Đưa plan/state vào comment công khai | Có thể lộ dữ liệu nhạy cảm | Dùng artifact store có kiểm soát quyền và link an toàn |

## 16. Quy trình cộng tác thực hành

Một quy trình mẫu cho thay đổi hạ tầng có thể thực hiện như sau:

1. Requester mở work item, mô tả mục tiêu, môi trường, rủi ro và tiêu chí nghiệm thu.
2. Engineer tạo nhánh, cập nhật HCL và commit với work item ID trong thông điệp hoặc metadata.
3. Engineer mở PR, liên kết ticket, giải thích phạm vi và nêu các tác động dự kiến.
4. CI chạy format, validate, policy check và tạo saved plan cho đúng commit/môi trường.
5. CI lưu plan artifact, bản hiển thị, commit SHA, pipeline run ID và hash.
6. Reviewer so sánh plan với yêu cầu, kiểm tra security, data, dependency, replacement, destroy và chi phí.
7. Approver có thẩm quyền chấp thuận đúng artifact; hệ thống lưu danh tính, thời điểm và quyết định.
8. Pipeline apply tải lại artifact, xác minh hash và chạy `terraform apply tfplan`.
9. Operations/service owner kiểm tra resource, output, health check và log thực tế.
10. PR/ticket được cập nhật với apply run ID, kết quả, bằng chứng và các công việc theo dõi.
11. Nếu phát hiện drift hoặc triển khai một phần, mở incident/ follow-up ticket và liên kết với PR/pipeline gốc.

Quy trình này có thể được tự động hóa ở các nền tảng khác nhau. Dù công cụ khác nhau, các định danh quan trọng vẫn cần được giữ xuyên suốt và approval phải gắn với plan cụ thể.

## 17. Checklist truy vết end-to-end

- [ ] Work item mô tả mục tiêu, phạm vi, owner và tiêu chí nghiệm thu.
- [ ] PR liên kết đúng work item và giải thích thay đổi HCL.
- [ ] Commit SHA của mã nguồn tạo plan được ghi nhận.
- [ ] Plan gắn với đúng backend, workspace, môi trường và provider lock.
- [ ] Saved plan và bản hiển thị được lưu ở nơi có kiểm soát quyền.
- [ ] Reviewer đã kiểm tra thao tác create, update, replace và destroy.
- [ ] Approval lưu danh tính, thời điểm, quyết định và plan hash.
- [ ] Apply run sử dụng đúng artifact đã duyệt và xác minh hash.
- [ ] Apply log lưu actor, thời gian, kết quả và resource liên quan.
- [ ] Kiểm tra sau triển khai xác nhận trạng thái thực tế và tiêu chí nghiệm thu.
- [ ] PR/ticket được cập nhật bằng bằng chứng và liên kết tới pipeline.
- [ ] Drift, lỗi hoặc phần việc còn lại được ghi thành follow-up có liên kết.
- [ ] Artifact và log nhạy cảm được bảo vệ theo chính sách.

## 18. Kết luận

Liên kết work item, pull request, commit, Terraform plan, approval, apply run và bằng chứng sau triển khai tạo thành chuỗi truy vết đầy đủ cho thay đổi hạ tầng. Ticket giải thích vì sao cần thay đổi; PR cho biết mã nguồn nào được đề xuất; plan cho biết Terraform dự kiến làm gì; approval xác nhận đúng artifact được phép triển khai; apply run và kiểm tra sau triển khai chứng minh điều gì đã xảy ra.

Hãy gắn từng bước với định danh ổn định như ticket ID, PR ID, commit SHA, pipeline run ID và plan hash. Tạo plan lại khi commit hoặc môi trường thay đổi, apply đúng saved plan đã duyệt, ghi nhận actor và kết quả thực tế, đồng thời liên kết drift hoặc sự cố với yêu cầu gốc. Cách làm này giúp nhóm cộng tác minh bạch, điều tra nhanh và kiểm toán được toàn bộ vòng đời của một thay đổi Terraform.
