# Thiết kế quy trình phê duyệt riêng cho thay đổi có tính phá hủy

**Chương: Vòng đời tài nguyên**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Một thay đổi cấu hình có thể chỉ cập nhật tag, nhưng cũng có thể xóa database, thay thế load balancer, thu hẹp cluster hoặc làm mất volume đang chứa dữ liệu. Những thay đổi có tính phá hủy cần được nhận diện, đánh giá và phê duyệt theo quy trình riêng trước khi apply.

Terraform tạo execution plan để mô tả các thao tác dự kiến. Plan là cơ sở kỹ thuật quan trọng cho việc review, nhưng quy trình an toàn còn cần phân loại rủi ro, xác định người phê duyệt, bảo vệ artifact, kiểm tra điều kiện khôi phục và bảo đảm lệnh apply thực hiện đúng plan đã được duyệt. Bài học này trình bày cách thiết kế các cổng kiểm soát đó trong môi trường làm việc cá nhân và CI/CD.

## 1. Thế nào là thay đổi có tính phá hủy?

Một thay đổi có tính phá hủy là thay đổi có thể xóa một đối tượng đang tồn tại, thay thế đối tượng bằng một đối tượng mới hoặc làm mất dữ liệu, khả năng truy cập hay dịch vụ đang được sử dụng.

Trong Terraform, những trường hợp thường gặp gồm:

- Xóa resource khỏi cấu hình trong khi resource vẫn tồn tại trong state.
- Giảm **count** hoặc bỏ một khóa khỏi tập **for_each**, khiến một hay nhiều instance không còn thuộc cấu hình mong muốn.
- Thay đổi thuộc tính mà provider yêu cầu thay thế resource thay vì cập nhật tại chỗ.
- Chạy **terraform destroy** hoặc **terraform plan -destroy**.
- Dùng tùy chọn **-replace** để buộc Terraform thay thế một resource.
- Thay đổi module hoặc địa chỉ resource khiến Terraform hiểu nhầm đối tượng cũ cần xóa và đối tượng mới cần tạo.
- Thay đổi cấu hình storage, database, network hoặc IAM có thể gây mất dữ liệu, gián đoạn hoặc khóa quyền truy cập.

Không phải mọi replacement đều làm mất dữ liệu, nhưng replacement có thể tạo khoảng gián đoạn, đổi endpoint, thay đổi địa chỉ IP hoặc xóa đối tượng cũ sau khi tạo đối tượng mới. Vì vậy, cần đánh giá tác động thực tế theo loại resource và hành vi của provider.

## 2. Nhận diện thao tác trong Terraform plan

Plan hiển thị hành động Terraform dự kiến thực hiện trên từng resource. Các ký hiệu phổ biến:

| Ký hiệu | Ý nghĩa | Mức cần chú ý |
|---|---|---|
| **+** | Tạo resource mới | Thường thấp hơn, nhưng có thể tạo chi phí hoặc mở quyền |
| **~** | Cập nhật tại chỗ | Kiểm tra thuộc tính và tác động vận hành |
| **-** | Xóa resource | Có tính phá hủy |
| **-/+** | Xóa resource cũ rồi tạo resource thay thế | Có thể gây gián đoạn hoặc mất dữ liệu |
| **+/-** | Tạo resource thay thế trước rồi xóa resource cũ | Vẫn là replacement, cần kiểm tra khả năng cùng tồn tại |

Ví dụ plan có thể cho thấy:

~~~text
# aws_db_instance.application must be replaced
-/+ resource "aws_db_instance" "application" {
      identifier = "application-db"
      ...
    }
~~~

Ký hiệu **-/+** cho biết Terraform dự kiến hủy đối tượng hiện tại rồi tạo đối tượng thay thế. Nếu resource chứa dữ liệu, cần xem xét snapshot, backup, chính sách lưu trữ, thời gian phục hồi và khả năng chuyển dữ liệu trước khi phê duyệt.

Không chỉ đọc phần tổng kết cuối plan. Hãy xem từng resource có hành động delete hoặc replacement, thuộc tính nào gây thay thế, những tài nguyên phụ thuộc nào cũng bị thay đổi và có thuộc tính nhạy cảm nào đang bị che.

## 3. Những nguyên nhân thường dẫn đến xóa hoặc replacement

### 3.1. Xóa khỏi cấu hình hoặc thay đổi số lượng

Nếu resource block bị xóa khỏi cấu hình nhưng đối tượng vẫn nằm trong state, Terraform thường lập kế hoạch xóa đối tượng đó. Tương tự, nếu giảm count hoặc bỏ khóa khỏi for_each, instance tương ứng sẽ không còn trong cấu hình mong muốn.

Ví dụ:

~~~hcl
variable "worker_count" {
  type    = number
  default = 2
}

resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.small"
}
~~~

Khi worker_count giảm từ 2 xuống 1, Terraform sẽ loại instance có index không còn nằm trong phạm vi count. Người review cần xác định instance cụ thể nào bị xóa và workload có đang chạy trên instance đó hay không.

Với for_each, bỏ một khóa khỏi map cũng có thể dẫn tới xóa instance tương ứng. Hãy review địa chỉ resource theo khóa thay vì chỉ nhìn số lượng tổng.

### 3.2. Thay đổi thuộc tính yêu cầu thay thế

Một số thuộc tính của provider không thể thay đổi tại chỗ. Khi giá trị thay đổi, provider đánh dấu resource cần replacement. Quy tắc phụ thuộc loại resource và phiên bản provider.

Ví dụ, thay đổi một trường định danh hoặc thuộc tính network có thể yêu cầu tạo đối tượng mới. Không nên suy luận chỉ từ tên thuộc tính; hãy xem dấu hiệu replacement trong plan và tài liệu schema của provider.

### 3.3. Thay đổi địa chỉ resource hoặc module

Di chuyển resource sang module khác, đổi tên local name hoặc đổi khóa for_each có thể làm địa chỉ state thay đổi. Nếu Terraform không nhận ra đó là cùng một đối tượng, plan có thể đề xuất xóa địa chỉ cũ và tạo địa chỉ mới.

Khi chỉ thay đổi địa chỉ mà muốn giữ nguyên đối tượng, cân nhắc dùng **moved block** hoặc lệnh state phù hợp theo quy trình được kiểm soát. Luôn review plan để xác nhận Terraform nhận diện đúng việc di chuyển.

### 3.4. Yêu cầu thay thế chủ động

Tùy chọn **-replace=ADDRESS** yêu cầu Terraform thay thế một resource ngay cả khi không có thuộc tính nào buộc phải thay thế:

~~~bash
terraform plan -replace="aws_instance.application"
~~~

Đây là thao tác có chủ đích và cần được review như một thay đổi phá hủy. Hãy ghi rõ lý do, mục tiêu, tác động downtime và cách xác nhận instance mới hoạt động trước khi instance cũ bị loại bỏ.

## 4. Thiết lập hàng rào prevent_destroy

Lifecycle meta-argument **prevent_destroy** có thể chặn các thao tác destroy khi resource block còn khai báo lifecycle này:

~~~hcl
resource "aws_db_instance" "production" {
  identifier        = "production-db"
  engine            = "postgres"
  instance_class    = "db.t3.large"
  allocated_storage = 100

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Nếu plan cần xóa hoặc thay thế resource này, Terraform sẽ báo lỗi thay vì thực hiện hành động phá hủy. Đây là một hàng rào hữu ích cho tài nguyên quan trọng như database hoặc storage.

Tuy nhiên, **prevent_destroy** có giới hạn:

- Nó chỉ có tác dụng khi resource block còn tồn tại trong cấu hình với lifecycle rule đó.
- Nếu xóa hẳn resource block khỏi cấu hình, lifecycle rule cũng không còn để chặn thao tác xóa.
- Nó không thay thế backup, deletion protection của dịch vụ, quyền IAM hoặc quy trình phê duyệt.
- Nó không ngăn thao tác xóa được thực hiện trực tiếp ngoài Terraform.

Vì vậy, hãy dùng prevent_destroy như một lớp bảo vệ trong cấu hình. Đối với database production, có thể kết hợp với deletion protection do dịch vụ cung cấp, chính sách IAM hạn chế quyền xóa và quy trình phê duyệt độc lập.

Không nên bật prevent_destroy đại trà cho mọi resource. Khi cần thay thế có kiểm soát, người vận hành phải hiểu rõ cách tháo hàng rào, kế hoạch thay đổi và điều kiện phê duyệt trước khi sửa lifecycle rule.

## 5. Các lifecycle rule khác không phải cơ chế phê duyệt

Một số lifecycle meta-argument điều chỉnh cách Terraform xử lý thay đổi, nhưng không thay thế cổng phê duyệt:

| Meta-argument | Tác dụng | Giới hạn |
|---|---|---|
| **prevent_destroy** | Chặn destroy khi resource block còn rule này | Có thể mất tác dụng khi xóa block khỏi cấu hình |
| **create_before_destroy** | Tạo đối tượng mới trước khi xóa đối tượng cũ khi replacement | Cần khả năng coexist và quota; vẫn là thay đổi phá hủy |
| **ignore_changes** | Bỏ qua một số thay đổi thuộc tính khi lập kế hoạch | Không bảo vệ resource khỏi destroy hoặc replacement do nguyên nhân khác |
| **replace_triggered_by** | Yêu cầu replacement khi đối tượng được tham chiếu thay đổi | Có thể tạo thêm replacement cần review |

Ví dụ create_before_destroy:

~~~hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Tạo mới trước có thể giảm gián đoạn, nhưng không có nghĩa thay đổi đã an toàn để tự động phê duyệt. Hãy xác minh quota, tên tài nguyên, kết nối, health check và cách chuyển traffic.

## 6. Phân loại mức rủi ro trước khi phê duyệt

Không nên yêu cầu cùng một cấp phê duyệt cho mọi thay đổi. Có thể xây dựng ma trận rủi ro dựa trên loại hành động, môi trường, dữ liệu và phạm vi ảnh hưởng.

| Mức | Ví dụ | Kiểm soát đề xuất |
|---|---|---|
| Thấp | Xóa resource thử nghiệm không chứa dữ liệu, trong workspace sandbox | Review bởi người phụ trách môi trường |
| Trung bình | Replacement instance không lưu trạng thái, có thể khôi phục từ image | Review plan và xác nhận health check |
| Cao | Thay đổi network, IAM, load balancer hoặc storage dùng chung | Reviewer độc lập, kiểm tra phụ thuộc và thời gian triển khai |
| Rất cao | Xóa database production, volume dữ liệu hoặc thay đổi ảnh hưởng nhiều hệ thống | Phê duyệt nhiều bên, backup/restore đã xác minh, maintenance window và kế hoạch rollback |

Các tiêu chí phân loại nên bao gồm:

- Môi trường: development, staging hay production.
- Hành động: delete, replacement, update tại chỗ hay thay đổi quyền.
- Loại dữ liệu: dữ liệu có thể tái tạo hay dữ liệu nghiệp vụ quan trọng.
- Phạm vi: một instance, một module, một vùng hay nhiều tài khoản.
- Tác động: downtime, mất dữ liệu, gián đoạn kết nối hoặc ảnh hưởng bảo mật.
- Khả năng khôi phục: backup có sẵn, RTO/RPO và người chịu trách nhiệm phục hồi.

Ngưỡng rủi ro và cấp phê duyệt phải được tổ chức xác định rõ, lưu thành chính sách và áp dụng nhất quán trong CI/CD.

## 7. Quy trình phê duyệt riêng cho thay đổi phá hủy

Một quy trình thực tế có thể chia thành các cổng sau:

1. **Tạo thay đổi:** người thực hiện cập nhật cấu hình và mô tả mục đích, phạm vi, lý do thay đổi.
2. **Tạo plan:** chạy plan với đúng workspace, backend, phiên bản provider và bộ biến của môi trường đích.
3. **Phân tích destructive actions:** xác định mọi resource có delete hoặc replacement, bao gồm thay đổi gián tiếp ở module phụ thuộc.
4. **Đánh giá rủi ro:** xác định dữ liệu, downtime, quota, phụ thuộc và khả năng phục hồi.
5. **Kiểm tra tự động:** áp dụng policy để chặn hoặc yêu cầu review khi có hành động vượt ngưỡng.
6. **Phê duyệt độc lập:** người có quyền phù hợp review plan, bằng chứng backup và kế hoạch vận hành.
7. **Apply đúng plan:** dùng chính saved plan đã được phê duyệt, trong đúng môi trường và trong thời hạn cho phép.
8. **Xác minh sau apply:** kiểm tra trạng thái resource, health check, kết nối, dữ liệu và log.
9. **Lưu bằng chứng:** lưu commit, plan artifact, kết quả policy, danh tính approver và kết quả apply theo chính sách audit.

~~~mermaid
flowchart TD
    A[Commit cấu hình] --> B[Terraform plan đã lưu]
    B --> C{Có delete hoặc replacement?}
    C -->|Không| D[Review thông thường]
    C -->|Có| E[Phân loại rủi ro và kiểm tra backup]
    E --> F{Policy và approver chấp thuận?}
    F -->|Không| G[Chặn hoặc yêu cầu sửa]
    F -->|Có| H[Apply đúng saved plan]
    D --> H
    H --> I[Kiểm tra sau triển khai và lưu audit]
~~~

Nếu plan thay đổi sau khi review, quy trình phải quay lại bước tạo plan và phê duyệt. Không sử dụng phê duyệt cũ cho một plan khác.

## 8. Tạo và bảo vệ saved plan

Để review một thay đổi cụ thể rồi apply chính thay đổi đó, có thể lưu plan ra file:

~~~bash
terraform init
terraform plan -out="production.tfplan"
terraform show "production.tfplan"
~~~

**terraform plan -out** tạo một saved plan chứa kế hoạch Terraform đã tính toán. **terraform show** hiển thị nội dung để người review kiểm tra. Khi đã được duyệt, có thể apply chính file đó:

~~~bash
terraform apply "production.tfplan"
~~~

Apply saved plan sẽ thực hiện kế hoạch đã lưu và không hỏi lại xác nhận tương tác. Vì vậy, cổng phê duyệt phải diễn ra trước lệnh apply. Không để job apply tự chạy ngay sau plan nếu quy trình yêu cầu người có thẩm quyền xem xét destructive actions.

Saved plan có thể chứa dữ liệu nhạy cảm, kể cả khi CLI che các giá trị sensitive. Hãy bảo vệ artifact như state:

- Lưu trong kho artifact riêng tư với quyền truy cập tối thiểu.
- Gắn plan với commit, workspace, backend và bộ biến đã dùng để tạo nó.
- Giới hạn thời hạn lưu và xóa artifact theo chính sách.
- Không commit plan vào repository hoặc gửi qua kênh chia sẻ công khai.
- Không in nội dung JSON của plan vào log rộng quyền truy cập.

Nếu state đã thay đổi sau khi tạo plan, Terraform có thể từ chối apply vì saved plan đã stale. Khi đó cần tạo plan mới, review và phê duyệt lại; không tìm cách bỏ qua kiểm tra tính hợp lệ.

## 9. Đọc plan bằng công cụ tự động

Terraform có thể xuất plan sang JSON để công cụ CI/CD hoặc policy engine phân tích:

~~~bash
terraform show -json "production.tfplan" > "production-plan.json"
~~~

Trong JSON plan, mỗi resource change có trường **change.actions** mô tả hành động dự kiến. Các giá trị có thể gồm **create**, **read**, **update**, **delete**; replacement thường được biểu diễn bằng một chuỗi hành động có cả **delete** và **create**.

Ví dụ minh họa cấu trúc:

~~~json
{
  "address": "aws_db_instance.application",
  "change": {
    "actions": ["delete", "create"]
  }
}
~~~

Một policy có thể tìm các resource có hành động delete hoặc replacement, sau đó áp dụng quy tắc dựa trên môi trường, loại resource hoặc tag. Cần phân tích cấu trúc JSON theo schema của Terraform version đang dùng; không nên chỉ tìm chuỗi ký tự delete trong toàn bộ file vì có thể bỏ sót ngữ cảnh hoặc phân loại sai.

JSON plan có thể chứa giá trị nhạy cảm. Nếu dùng trong pipeline, hãy xử lý trong job có quyền tối thiểu, không ghi toàn bộ JSON ra log và chỉ lưu kết quả kiểm tra đã được làm sạch.

## 10. Xây dựng policy gate cho hành động phá hủy

Policy gate là lớp kiểm soát tự động để đánh giá plan trước khi cho phép apply. Có thể triển khai bằng:

- **Sentinel** trong HCP Terraform/Terraform Enterprise để kiểm tra policy theo workspace và quy trình run.
- **Open Policy Agent (OPA)** hoặc công cụ tương thích để đánh giá JSON plan trong pipeline.
- Quy tắc nội bộ của CI/CD để phân loại destructive actions và yêu cầu manual approval.

Một số chính sách có thể áp dụng:

1. Không cho phép xóa database production nếu thiếu phê duyệt của chủ sở hữu dữ liệu.
2. Không cho phép destroy storage có tag **DataClass=critical** nếu chưa xác nhận backup.
3. Yêu cầu hai approver độc lập cho thay đổi ảnh hưởng nhiều vùng.
4. Chặn replacement của resource có deletion protection khi chưa có change request được phê duyệt.
5. Yêu cầu maintenance window khi thay đổi có downtime dự kiến.
6. Chặn apply nếu plan artifact không thuộc commit hoặc workspace đã được review.

Policy gate cần có cả kết quả pass, fail và lý do dễ hiểu. Nếu policy chỉ chặn mà không chỉ ra resource và điều kiện vi phạm, người thực hiện khó sửa cấu hình đúng cách.

## 11. Thiết kế manual approval trong CI/CD

Một pipeline có thể chia thành các job:

| Job | Nhiệm vụ | Điều kiện chạy |
|---|---|---|
| Validate | Format, validate và kiểm tra đầu vào | Sau khi commit hoặc pull request |
| Plan | Tạo saved plan và báo cáo thay đổi | Validate thành công |
| Policy | Phân tích delete/replacement, kiểm tra quy tắc | Có plan artifact |
| Approval | Yêu cầu reviewer xác nhận destructive actions | Policy cho phép tiếp tục |
| Apply | Apply đúng saved plan đã duyệt | Có phê duyệt hợp lệ |
| Verify | Kiểm tra health, trạng thái và kết quả triển khai | Apply thành công |

Nên tách quyền tạo plan và quyền apply production. Người viết thay đổi không nhất thiết là người phê duyệt cuối cùng. Cổng phê duyệt có thể dựa trên protected environment, required reviewers hoặc cơ chế approval của nền tảng CI/CD.

Không coi việc chạy **terraform apply -auto-approve** là một cơ chế phê duyệt. Tùy chọn này bỏ qua xác nhận tương tác của Terraform. Nếu tổ chức dùng tự động hóa, cổng approval phải được thực thi độc lập trước job apply và job chỉ được nhận plan artifact đã được duyệt.

## 12. Nội dung reviewer cần kiểm tra

Reviewer cần xem cả tác động kỹ thuật và khả năng vận hành:

**Phạm vi thay đổi**

- Resource nào bị xóa hoặc thay thế?
- Có resource nào bị ảnh hưởng gián tiếp do dependency hoặc module?
- Có thay đổi nào ở tài khoản, region, workspace hoặc backend ngoài dự kiến?

**Dữ liệu và dịch vụ**

- Resource có chứa dữ liệu quan trọng không?
- Backup/snapshot gần nhất có thành công và có thể khôi phục không?
- Có downtime, đổi endpoint, IP hoặc DNS không?
- Dịch vụ phụ thuộc có cần cập nhật cấu hình hoặc chuyển traffic không?

**Khả năng khôi phục**

- Có kế hoạch rollback hoặc forward-fix?
- Ai chịu trách nhiệm thực hiện?
- RTO/RPO có đáp ứng yêu cầu nghiệp vụ?
- Có maintenance window và thông báo cho bên liên quan?

**Tính toàn vẹn của plan**

- Plan được tạo từ commit nào?
- Đúng workspace, backend và bộ biến môi trường chưa?
- Artifact có còn hợp lệ và chưa bị thay thế?
- Có thay đổi nào xảy ra sau khi plan được phê duyệt?

## 13. Backup và kế hoạch khôi phục

Phê duyệt destructive change cần bằng chứng rằng dữ liệu hoặc dịch vụ có thể khôi phục khi cần. Chỉ thấy một snapshot tồn tại không đủ để chứng minh backup dùng được.

Trước khi xóa hoặc thay thế tài nguyên có dữ liệu, cần xác nhận:

- Backup hoặc snapshot được tạo trước thời điểm thay đổi.
- Backup thuộc đúng tài khoản, region, database hoặc volume.
- Chính sách retention giữ backup đủ lâu.
- Quyền truy cập backup được bảo vệ độc lập với resource sắp xóa.
- Quy trình restore đã được thử nghiệm và có người chịu trách nhiệm.
- Thời gian khôi phục phù hợp với RTO và điểm dữ liệu khôi phục phù hợp với RPO.

Đối với dịch vụ stateful, có thể cần kế hoạch chuyển dữ liệu, đồng bộ cuối, kiểm tra tính toàn vẹn và chuyển traffic. **create_before_destroy** chỉ sắp xếp thứ tự tạo/xóa; nó không tự sao chép dữ liệu hay bảo đảm ứng dụng chuyển sang đối tượng mới an toàn.

## 14. Các cơ chế bảo vệ bổ sung và giới hạn

Không có một lifecycle rule đơn lẻ nào thay thế được quy trình phê duyệt:

| Cơ chế | Vai trò | Điều cần nhớ |
|---|---|---|
| **prevent_destroy** | Chặn destroy từ cấu hình Terraform khi rule còn hiện diện | Không phải hàng rào tuyệt đối nếu resource block bị xóa |
| Deletion protection của dịch vụ | Ngăn một số thao tác xóa ở lớp dịch vụ | Cần biết cách bật/tắt và quyền nào được phép thay đổi |
| IAM/RBAC | Giới hạn ai có quyền xóa hoặc thay đổi tài nguyên | Phải áp dụng cả cho console, API và pipeline |
| State locking | Tránh nhiều lần ghi đồng thời lên cùng state khi backend hỗ trợ | Không thay thế phê duyệt hoặc giới hạn API |
| Backup và snapshot | Hỗ trợ phục hồi dữ liệu | Cần kiểm tra khả năng restore |
| Manual approval và policy | Kiểm soát ai và điều kiện nào được phép apply | Phải gắn với đúng saved plan |

**ignore_changes** không phải cách bảo vệ tài nguyên khỏi bị xóa. Nó chỉ bỏ qua thay đổi ở các thuộc tính được chỉ định trong quá trình lập kế hoạch. Tương tự, **terraform state rm** không xóa đối tượng ở nền tảng; lệnh này loại địa chỉ khỏi state và khiến Terraform ngừng quản lý đối tượng đó. Đây không phải giải pháp thay thế cho phê duyệt destroy.

Một số provider có thuộc tính như **force_destroy** hoặc deletion protection riêng. Đây là hành vi theo schema provider/dịch vụ; cần kiểm tra tài liệu chính thức và plan trước khi thay đổi.

## 15. Xử lý khi plan thay đổi sau phê duyệt

Plan đã duyệt chỉ có ý nghĩa đối với nội dung cụ thể được tạo ra tại thời điểm plan. Nếu có một trong các thay đổi sau, cần xem xét tạo plan mới và phê duyệt lại:

- Có commit mới làm thay đổi HCL hoặc module source.
- Input variable, workspace hoặc provider configuration thay đổi.
- State bị cập nhật bởi một lần apply khác.
- Artifact plan bị thay thế, hết hạn hoặc không còn liên kết được với commit gốc.
- Policy hoặc ngưỡng rủi ro thay đổi.
- Có thay đổi ngoài băng trong tài nguyên cloud làm ảnh hưởng kết quả.

Không chạy một lệnh plan mới rồi apply kết quả mới mà giữ nguyên approval cũ. Plan mới có thể chứa thêm resource bị xóa, replacement hoặc thay đổi quyền mà reviewer chưa từng xem.

Nếu saved plan bị stale, tạo plan mới và quay lại các bước policy/review/approval. Không bỏ qua lỗi stale plan để cố tiếp tục triển khai.

## 16. Quy trình khẩn cấp

Đôi khi cần thay đổi phá hủy để xử lý sự cố, thu hồi credential bị lộ hoặc ngăn sự cố bảo mật lan rộng. Quy trình khẩn cấp nên được thiết kế trước:

1. Xác định người có quyền tuyên bố emergency change.
2. Ghi rõ sự cố, tài nguyên bị ảnh hưởng và lý do không thể chờ quy trình thông thường.
3. Yêu cầu tối thiểu một reviewer độc lập nếu tình huống cho phép.
4. Tạo và review plan trong phạm vi khả thi; tránh thao tác ngoài phạm vi sự cố.
5. Apply theo quyền khẩn cấp đã định nghĩa.
6. Kiểm tra trạng thái sau thay đổi và khôi phục dịch vụ.
7. Hoàn thiện hồ sơ, audit log và review hậu kiểm sau sự cố.

Emergency path không nên trở thành lối tắt thường xuyên để bỏ qua approval. Mọi ngoại lệ cần có người chịu trách nhiệm, lý do và thời hạn rõ ràng.

## 17. Lỗi thường gặp khi phê duyệt destructive change

| Lỗi | Rủi ro | Cách khắc phục |
|---|---|---|
| Chỉ review số lượng resource thay đổi | Bỏ sót database hoặc resource quan trọng bị xóa | Đọc từng action delete/replacement và địa chỉ resource |
| Cho rằng replacement luôn an toàn | Có thể mất dữ liệu hoặc downtime | Kiểm tra hành vi provider, backup và khả năng coexist |
| Chỉ dựa vào **prevent_destroy** | Resource block bị xóa thì rule không còn tác dụng | Kết hợp IAM, deletion protection và approval gate |
| Approve một plan rồi tạo plan khác để apply | Nội dung apply không còn khớp nội dung được duyệt | Apply đúng saved plan hoặc re-approve plan mới |
| Lưu plan artifact công khai | Có thể lộ dữ liệu nhạy cảm | Giới hạn quyền và thời hạn lưu artifact |
| Dùng **-auto-approve** mà không có gate ngoài | Bỏ qua xác nhận tương tác | Thực thi manual approval/policy gate độc lập |
| Cho cùng người tạo và duyệt thay đổi production | Thiếu kiểm soát độc lập | Tách vai trò requester, reviewer và approver |
| Xem snapshot là đủ điều kiện xóa | Backup có thể không restore được | Kiểm tra bằng chứng và thử nghiệm restore |
| Dùng **ignore_changes** để né plan | Che drift hoặc thay đổi thuộc tính | Xác định nguyên nhân và xử lý theo chính sách |
| Dùng **state rm** để tránh destroy | Terraform ngừng theo dõi nhưng đối tượng vẫn tồn tại | Chỉ dùng state rm trong quy trình chuyển ownership có kiểm soát |

## 18. Checklist trước khi duyệt thay đổi có tính phá hủy

- [ ] Đã xác định mọi resource có action delete hoặc replacement.
- [ ] Đã xác nhận đúng workspace, backend, account và region.
- [ ] Đã hiểu nguyên nhân khiến Terraform yêu cầu xóa hoặc thay thế.
- [ ] Đã đánh giá dependency và tác động đến dịch vụ liên quan.
- [ ] Đã xác định dữ liệu có thể mất và kiểm tra backup/restore.
- [ ] Đã có kế hoạch downtime, chuyển traffic hoặc bảo trì nếu cần.
- [ ] Đã chạy policy gate và xử lý mọi vi phạm.
- [ ] Người phê duyệt độc lập đã review đúng saved plan.
- [ ] Plan artifact được bảo vệ và gắn với commit cụ thể.
- [ ] Job apply sẽ dùng chính plan đã duyệt.
- [ ] Có người chịu trách nhiệm xác minh sau apply và xử lý sự cố.

## 19. Kết luận

Thay đổi có tính phá hủy cần được xem là một nhóm thay đổi có kiểm soát riêng. Terraform plan giúp nhận diện delete và replacement, còn lifecycle rule như **prevent_destroy** chỉ là một lớp bảo vệ trong cấu hình. Quy trình phê duyệt cần phân loại rủi ro, kiểm tra dữ liệu và dependency, xác minh backup, đánh giá policy, yêu cầu reviewer độc lập và áp dụng đúng saved plan đã được duyệt.

Khi tích hợp các cổng kiểm soát vào CI/CD, tổ chức có thể giảm nguy cơ xóa nhầm tài nguyên production, mất dữ liệu hoặc triển khai một plan khác với plan đã review. Việc lưu bằng chứng, xác minh sau apply và có quy trình khẩn cấp rõ ràng giúp thay đổi hạ tầng vừa có thể tự động hóa vừa có trách nhiệm giải trình.
