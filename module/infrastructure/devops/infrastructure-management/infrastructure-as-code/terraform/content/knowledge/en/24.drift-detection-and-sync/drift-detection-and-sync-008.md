# Lập lịch kiểm tra drift và phân loại mức độ cần xử lý

## 1. Drift trong Terraform là gì?

Drift là sai khác giữa trạng thái hạ tầng thực tế và trạng thái mà Terraform mong đợi hoặc đang ghi nhận. Drift thường xuất hiện khi một người thay đổi tài nguyên trực tiếp trên cloud console/CLI, một hệ thống tự động khác cập nhật tài nguyên, một thao tác triển khai chỉ hoàn tất một phần hoặc tài nguyên bị xóa ngoài Terraform.

Ví dụ, Terraform quản lý một security group cho phép ứng dụng truy cập cổng 443. Sau đó, một người vận hành mở thêm cổng 22 trực tiếp trên cloud console. State Terraform chưa ghi nhận thay đổi này, trong khi hạ tầng thực tế đã khác cấu hình. Lần plan tiếp theo có thể phát hiện khác biệt và đề xuất đưa security group về cấu hình khai báo.

Drift không phải lúc nào cũng là sự cố. Một thay đổi ngoài Terraform có thể đã được phê duyệt trong một incident hoặc là bước bàn giao có chủ đích. Điều quan trọng là phát hiện sớm, xác định nguồn gốc, đánh giá tác động và chọn cách xử lý có kiểm soát.

## 2. Phân biệt configuration, state và remote infrastructure

Để đọc kết quả drift chính xác, cần phân biệt ba trạng thái:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Configuration | Trạng thái mong muốn được khai báo trong HCL | Security group chỉ cho phép HTTPS |
| Terraform state | Snapshot và binding Terraform đang lưu | State ghi nhận security group với rule hiện có |
| Remote infrastructure | Tài nguyên thực tế trên cloud/API | Security group hiện có thêm rule SSH do sửa thủ công |

Trong quá trình plan, Terraform refresh các resource đang quản lý bằng cách đọc thông tin từ provider, sau đó so sánh dữ liệu quan sát được với cấu hình. Một thay đổi thực tế ngoài Terraform có thể xuất hiện trong plan dưới dạng thay đổi bên ngoài, cập nhật tại chỗ, replacement hoặc destroy tùy thuộc vào thuộc tính và cấu hình.

Terraform chỉ refresh các resource đã có binding trong state. Một tài nguyên mới được tạo ngoài Terraform nhưng chưa được import thường không tự xuất hiện trong state và không nhất thiết được phát hiện bởi plan của root module. Để tìm tài nguyên chưa được quản lý, cần thêm cloud inventory, CSPM, asset discovery hoặc công cụ kiểm kê phù hợp.

## 3. Hai cách lập plan phục vụ phát hiện drift

Terraform có thể phát hiện thay đổi ngoài băng thông qua plan thông thường hoặc plan ở chế độ refresh-only. Hai cách trả lời các câu hỏi hơi khác nhau.

**Plan thông thường:**

```bash
terraform plan
```

Terraform refresh dữ liệu resource từ provider rồi so sánh trạng thái quan sát được với cấu hình. Plan có thể đề xuất thay đổi để đưa hạ tầng về trạng thái mong muốn. Kết quả có thể bao gồm cả drift và thay đổi đến từ commit HCL mới, vì vậy reviewer cần tách hai nguồn nguyên nhân.

**Plan refresh-only:**

```bash
terraform plan -refresh-only
```

Chế độ này tập trung trình bày các thay đổi Terraform sẽ ghi nhận vào state dựa trên trạng thái remote đã đọc được. Nó giúp xác định những khác biệt giữa state hiện tại và đối tượng thực tế mà Terraform đang quản lý, mà không đề xuất thay đổi remote object để khớp cấu hình.

`terraform plan -refresh-only` chỉ lập kế hoạch; nó không ghi state lên backend và không thay đổi tài nguyên cloud. `terraform apply -refresh-only` mới ghi nhận các quan sát đó vào state, nhưng không sửa remote infrastructure. Chỉ chạy apply refresh-only sau khi đã xác minh thay đổi ngoài Terraform là có chủ đích và được chấp thuận.

Không dùng lệnh `terraform refresh` cũ trong quy trình mới. Hãy dùng plan/apply với chế độ `-refresh-only` để có thể review kế hoạch trước khi đồng bộ state.

## 4. Thiết kế lịch kiểm tra theo rủi ro

Không có một tần suất phù hợp cho mọi hệ thống. Lịch kiểm tra nên dựa trên mức độ quan trọng của môi trường, tốc độ thay đổi, độ nhạy cảm của dữ liệu, yêu cầu tuân thủ và giới hạn API của provider.

Ví dụ lịch khởi điểm để nhóm điều chỉnh:

| Phạm vi | Tần suất tham khảo | Lý do |
| --- | --- | --- |
| Production chứa dữ liệu nhạy cảm hoặc bề mặt Internet | Hàng ngày; có thể thường xuyên hơn với hệ thống rủi ro cao | Phát hiện sớm thay đổi bảo mật và dữ liệu |
| Production ứng dụng thông thường | Hàng ngày | Cân bằng giữa độ mới và chi phí vận hành |
| Staging / pre-production | Hàng ngày hoặc vài lần mỗi tuần | Phát hiện sai khác trước đợt release |
| Development / sandbox | Hàng tuần hoặc sau các đợt thay đổi lớn | Môi trường thay đổi nhanh và ít rủi ro hơn |
| Tài nguyên nền tảng quan trọng như IAM, network, key management | Theo lịch riêng và sau sự kiện thay đổi | Tác động lớn nếu bị sửa ngoài quy trình |

Các tần suất trên là điểm bắt đầu, không phải SLA chung. Một hệ thống production có thể cần kiểm tra theo giờ hoặc theo sự kiện; một sandbox ngắn hạn có thể chỉ cần kiểm tra trước khi sử dụng lại.

Nên kết hợp lịch định kỳ với kiểm tra theo sự kiện, ví dụ sau thay đổi thủ công khẩn cấp, sau incident, sau migration hoặc khi cloud audit log phát hiện thao tác nhạy cảm. Kiểm tra theo sự kiện giảm thời gian tồn tại của drift mà không cần chạy plan quá dày.

## 5. Chọn phạm vi chạy cho từng lần kiểm tra

Một lần kiểm tra cần xác định rõ root module, backend, state, workspace và môi trường. Không nên chạy một lệnh từ thư mục tổng chứa nhiều root module mà không biết state nào sẽ được kiểm tra.

Metadata tối thiểu của một job drift:

- Module/root directory và repository.
- Môi trường, cloud account/project/subscription và region liên quan.
- Backend/state identity và workspace.
- Commit SHA và nhánh cấu hình được dùng.
- Phiên bản Terraform CLI và provider lock file.
- Danh tính cloud mà job sử dụng.
- Thời điểm bắt đầu/kết thúc và pipeline run ID.

CLI workspace chỉ chọn một state trong backend. Nó không tự chứng minh cloud account đích. Job cần kiểm tra account/project/subscription thực tế bằng danh tính và policy phù hợp trước khi xem kết quả là hợp lệ.

Với môi trường production, nên có cấu hình root module, backend hoặc quyền state riêng để giới hạn phạm vi ảnh hưởng. Mỗi job chỉ nên kiểm tra đúng state được giao.

## 6. Chạy drift check an toàn trong CI/CD

Job định kỳ thường chỉ cần đọc provider và state để lập plan. Dùng danh tính có quyền đọc tối thiểu cần thiết cho refresh; không cấp quyền apply hoặc destroy cho job chỉ phát hiện drift.

Một quy trình tham khảo:

```bash
terraform init -lockfile=readonly
terraform workspace select production
terraform plan -refresh-only -detailed-exitcode -out=drift.tfplan
```

Ví dụ trên giả định root module và workspace đã được cấu hình đúng. Trong pipeline thực tế, workspace cần được chọn tường minh và cloud identity/account phải được xác minh độc lập.

Nếu cần lưu bản hiển thị để reviewer đọc:

```bash
terraform show -no-color drift.tfplan > drift-plan.txt
```

Saved plan và plan text có thể chứa thông tin nhạy cảm. Lưu artifact trong kho có kiểm soát quyền, đặt thời hạn retention và không in toàn bộ plan JSON vào log công khai.

Plan thường không ghi state lên backend và không thực hiện thay đổi tài nguyên. Tuy nhiên, nó có thể đọc dữ liệu qua provider, gọi data source và thực thi external data source theo cấu hình. Vì vậy, runner vẫn cần được quản lý, các data source/external program phải được xem xét và credential nên có quyền tối thiểu.

## 7. Hiểu mã thoát với -detailed-exitcode

Khi chạy `terraform plan -detailed-exitcode`, Terraform trả về ba mã:

| Mã | Ý nghĩa | Hành động trong drift job |
| ---: | --- | --- |
| `0` | Plan thành công, không có thay đổi | Ghi nhận lần kiểm tra sạch |
| `1` | Plan gặp lỗi | Báo lỗi kiểm tra; không kết luận môi trường sạch |
| `2` | Plan thành công, có thay đổi | Lưu kết quả và đưa vào bước phân loại drift |

Mã `2` không cho biết drift nghiêm trọng đến đâu. Nó cũng không chứng minh mọi thay đổi trong plan đều là drift; với plan thông thường, thay đổi có thể đến từ commit HCL. Khi dùng refresh-only, thay đổi thể hiện dữ liệu Terraform sẽ đồng bộ vào state cho các resource đang quản lý.

Ví dụ Bash xử lý mã thoát mà không nhầm mã `2` thành lỗi:

```bash
if terraform plan -refresh-only -detailed-exitcode -out=drift.tfplan; then
  plan_exit_code=0
else
  plan_exit_code=$?
fi

case "$plan_exit_code" in
  0)
    echo "No drift detected for managed resources."
    ;;
  1)
    echo "Drift check failed; investigate the plan error."
    exit 1
    ;;
  2)
    echo "Changes detected; classify the drift before taking action."
    ;;
  *)
    echo "Unexpected Terraform exit code: $plan_exit_code"
    exit 1
    ;;
esac
```

Trong pipeline, nên biểu diễn riêng trạng thái `clean`, `changes_detected` và `check_error`. Không dùng logic “mã khác 0 là drift nghiêm trọng” vì lỗi xác thực, provider hoặc backend cũng trả mã `1`.

## 8. Điều phối lịch và tránh các lần chạy cạnh tranh

Hai job cùng thao tác một state có thể tranh khóa hoặc gây nhiễu trong quá trình điều tra. Backend locking cần được bật và pipeline nên giới hạn concurrency theo state identity.

Ví dụ nguyên tắc điều phối:

- Mỗi backend/state có một concurrency group riêng.
- Job drift chờ hoặc retry có giới hạn khi state đang bị khóa bởi apply hợp lệ.
- Không chạy `-lock=false` để né lock contention.
- Dùng `-lock-timeout` phù hợp với thời gian triển khai thông thường.
- Không chạy đồng thời drift check và migration/recovery trên cùng state.
- Ghi lại job nào đang giữ lock khi một lần kiểm tra phải chờ.

Ví dụ lệnh chờ khóa tối đa năm phút:

```bash
terraform plan -refresh-only -lock-timeout=5m
```

Nếu job không lấy được khóa, ghi nhận là `check_deferred` hoặc `check_error` theo chính sách. Không coi đó là kết quả sạch và cũng không gỡ khóa chỉ để lịch drift tiếp tục chạy.

## 9. Phân loại drift theo mức độ ảnh hưởng

Không phải mọi sai khác đều cần xử lý với cùng mức khẩn cấp. Phân loại nên dựa trên tác động thực tế, không chỉ dựa trên số lượng resource thay đổi.

| Mức độ | Dấu hiệu ví dụ | Phản ứng đề xuất |
| --- | --- | --- |
| Critical | Public exposure ngoài ý muốn, quyền quản trị rộng, encryption bị tắt, thay đổi trái phép trên dữ liệu production hoặc hành vi có dấu hiệu xâm nhập | Mở incident ngay, thông báo security/on-call, giới hạn tác động và giữ bằng chứng |
| High | Thay đổi network/route, IAM, database, backup hoặc tài nguyên production có thể gây gián đoạn/mất dữ liệu | Giao owner xử lý khẩn, đánh giá rollback/restore và yêu cầu phê duyệt |
| Medium | Thay đổi cấu hình production có phạm vi hạn chế hoặc drift ở staging ảnh hưởng release sắp tới | Tạo ticket có hạn xử lý, xác định nguồn gốc và lên kế hoạch đồng bộ |
| Low | Tag, mô tả hoặc metadata không ảnh hưởng runtime, bảo mật hay chi phí đáng kể | Gom vào backlog hoặc đợt chuẩn hóa gần nhất |
| Informational / expected | Thay đổi đã được phê duyệt, thuộc autoscaling hoặc thuộc tính động được thiết kế trước | Liên kết bằng chứng, xác nhận policy và đóng cảnh báo nếu hợp lệ |

Mức độ cụ thể và thời hạn xử lý phải được tổ chức định nghĩa. Một thay đổi tag có thể là Low trong môi trường dev nhưng là Medium nếu tag đó điều khiển billing, policy hoặc ownership bắt buộc.

Nếu chưa xác định được phạm vi ảnh hưởng của thay đổi IAM, network hoặc dữ liệu, không nên tự xếp mức thấp. Tạm chuyển cho owner chuyên môn hoặc on-call đánh giá theo quy trình incident.

## 10. Các tiêu chí đánh giá mức độ

Để phân loại nhất quán, có thể chấm theo các chiều sau:

- **Security exposure:** có mở public access, mở rộng IAM, thay đổi trust policy hoặc tắt encryption/logging không?
- **Data impact:** có tác động database, object storage, backup, retention hoặc key management không?
- **Availability:** có thay đổi load balancer, route, DNS, capacity, autoscaling hoặc failover không?
- **Scope:** một resource, một dịch vụ hay nhiều account/region/môi trường bị ảnh hưởng?
- **Reversibility:** có thể khôi phục tại chỗ hay cần replacement, restore dữ liệu hoặc downtime?
- **Authorization:** thay đổi có gắn với ticket, PR, approval và actor hợp lệ không?
- **Duration:** drift đã tồn tại bao lâu và có tăng mức rủi ro theo thời gian không?

Không nên chỉ dựa vào `Plan: 1 to add, 1 to change, 0 to destroy` để đánh giá severity. Một thay đổi duy nhất trong IAM policy có thể nguy hiểm hơn nhiều thay đổi tag; một thao tác destroy có thể an toàn nếu tài nguyên đã được decommission đúng quy trình.

## 11. Phân biệt drift thật với thay đổi đã được phê duyệt

Khi phát hiện khác biệt, trước tiên đối chiếu với lịch sử thay đổi:

1. Có PR/commit nào vừa thay đổi cấu hình không?
2. Có apply run nào trên state này gần thời điểm drift xuất hiện không?
3. Có ticket hoặc change request khẩn cấp đã được phê duyệt không?
4. Cloud audit log cho biết principal nào đã sửa tài nguyên?
5. Một hệ thống tự động như autoscaling, certificate rotation hoặc platform controller có được phép cập nhật thuộc tính này không?
6. Provider có thay đổi cách đọc/chuẩn hóa thuộc tính hoặc trả về giá trị computed khác không?

Nếu thay đổi đã được phê duyệt, liên kết cảnh báo với ticket/PR và xác nhận cấu hình Terraform đã được cập nhật hoặc có lý do hợp lệ để không quản lý thuộc tính đó. Nếu thay đổi không có nguồn gốc rõ ràng, giữ cảnh báo mở và chuyển owner điều tra.

Đừng dùng `ignore_changes` để đóng cảnh báo hàng loạt. Thuộc tính chỉ nên được bỏ qua khi module có chủ đích giao quyền điều khiển cho hệ thống khác và README giải thích rõ giới hạn đó.

## 12. Chọn cách đồng bộ sau khi phân loại

Sau khi hiểu nguyên nhân, chọn một trong các hướng xử lý:

| Kết luận | Hướng xử lý |
| --- | --- |
| Thay đổi ngoài ý muốn, cấu hình HCL vẫn là chuẩn | Tạo plan thông thường để đưa remote object về cấu hình đã khai báo; review rồi apply |
| Thay đổi ngoài Terraform được phê duyệt và cần giữ lâu dài | Cập nhật HCL để phản ánh trạng thái mong muốn, sau đó tạo plan mới |
| Thay đổi được chấp nhận và chỉ cần đồng bộ state | Review `terraform plan -refresh-only`, sau đó apply refresh-only theo approval |
| Tài nguyên mới cần được Terraform quản lý | Dùng `import` block hoặc `terraform import`, rồi viết cấu hình và kiểm tra plan |
| Tài nguyên cần bàn giao khỏi Terraform | Dùng `removed` với `destroy = false` hoặc `terraform state rm` theo quy trình state migration |
| Không xác định được nguồn gốc hoặc có dấu hiệu xâm nhập | Mở incident, bảo toàn log và không tự động đồng bộ/ghi đè |

`terraform apply -refresh-only` chấp nhận các giá trị remote đã quan sát vào state; nó không đưa remote object về HCL và cũng không xóa thay đổi ngoài ý muốn. Chỉ dùng khi quyết định đúng là cập nhật snapshot state để phản ánh trạng thái thực tế.

Nếu muốn Terraform sửa hạ tầng về cấu hình, dùng plan thông thường và review các thao tác provider sẽ thực hiện. Không tự động apply một plan phát hiện drift chỉ vì job chạy theo lịch.

## 13. Quy trình triage từ cảnh báo đến đóng ticket

Một quy trình xử lý có thể gồm:

1. Nhận cảnh báo kèm environment, state identity, workspace, run ID và plan artifact.
2. Xác nhận job đã kiểm tra đúng account/project/subscription và đúng commit.
3. Kiểm tra có apply, migration hoặc thao tác khác đang chạy trên state không.
4. Xem plan để xác định resource address và thuộc tính thay đổi.
5. Đối chiếu PR, ticket, approval và cloud audit log để tìm actor/nguyên nhân.
6. Đánh giá security, data, availability, scope và khả năng phục hồi.
7. Gán severity, owner và thời hạn xử lý theo policy.
8. Chọn hành động: revert về HCL, cập nhật HCL, refresh-only apply, import hoặc bàn giao.
9. Yêu cầu review/approval trước thao tác làm thay đổi cloud hoặc state.
10. Chạy plan lại sau xử lý và xác minh cảnh báo đã được giải quyết.
11. Lưu bằng chứng, cập nhật ticket và ghi nhận nguyên nhân gốc.

Nếu drift Critical/High có nguy cơ đang bị khai thác hoặc gây mất dữ liệu, chuyển sang quy trình incident response của tổ chức. Không chờ đến lịch drift tiếp theo và không tự ý apply khi chưa hiểu tác động.

## 14. Quản lý nhiễu và false positives

Một số khác biệt có thể xuất hiện do provider hoặc dịch vụ trả về giá trị động, eventual consistency hoặc thuộc tính được hệ thống khác quản lý. Ví dụ:

- Thuộc tính computed được cloud chuẩn hóa sau khi tạo.
- Trường timestamp, trạng thái hoặc metadata thay đổi theo hoạt động nền tảng.
- Autoscaling thay đổi số lượng instance theo tải.
- Controller khác cập nhật tag hoặc annotation theo policy.
- API trả dữ liệu tạm thời chưa nhất quán ngay sau một lần apply.
- Provider mới thay đổi cách chuẩn hóa giá trị hoặc schema.

Không nên tự động bỏ qua mọi thuộc tính thường xuyên thay đổi. Trước tiên xác định hệ thống nào là nguồn sự thật và ai chịu trách nhiệm điều khiển thuộc tính đó.

Nếu thuộc tính được một hệ thống khác quản lý có chủ đích, có thể xem xét `lifecycle.ignore_changes` ở đúng resource/attribute. Tài liệu phải nêu rõ lý do, owner và cách kiểm tra thuộc tính đó ngoài Terraform. `ignore_changes` làm Terraform bỏ qua khác biệt được chỉ định trong quá trình cập nhật; nó không ngăn hệ thống bên ngoài thay đổi tài nguyên và không phải cơ chế bảo mật.

Theo dõi tỷ lệ cảnh báo được xác nhận là drift thật, cảnh báo lặp lại và thời gian xử lý. Nếu một loại false positive xuất hiện thường xuyên, sửa cấu hình, provider hoặc policy ở nguồn thay vì đóng từng ticket thủ công.

## 15. Những giới hạn của drift detection

Drift check không phải công cụ phát hiện mọi thay đổi trên toàn bộ cloud:

- Terraform chỉ refresh resource có trong state của root module đang chạy.
- Tài nguyên mới chưa import có thể không được phát hiện bởi plan của state đó.
- Data source đọc dữ liệu nhưng không tự quản lý vòng đời tài nguyên được truy vấn.
- Provider có thể không expose mọi thuộc tính hoặc API cần thiết.
- Quyền đọc thiếu có thể khiến refresh thất bại hoặc không lấy được dữ liệu đầy đủ.
- `-refresh=false` bỏ qua refresh và không phù hợp cho drift check.
- Một plan thành công không chứng minh không có tài nguyên unmanaged ngoài phạm vi state.
- Một plan không phát hiện drift không thay thế cloud audit log, CSPM, vulnerability scan hoặc asset inventory.

Do đó, drift detection nên là một lớp trong hệ thống quản trị hạ tầng. Kết hợp Terraform plan với cloud inventory, audit event, policy scanning và monitoring để có phạm vi quan sát đầy đủ hơn.

## 16. Bảo vệ state, artifact và danh tính drift job

Job định kỳ cần quyền đủ để đọc state và truy vấn tài nguyên, nhưng không nên có quyền apply nếu mục đích chỉ là phát hiện. Các kiểm soát cần có:

- Danh tính workload riêng cho từng môi trường, ưu tiên short-lived credentials.
- Quyền backend chỉ truy cập state được giao.
- State encryption, locking và backup/versioning theo khả năng backend.
- Giới hạn quyền xem plan, plan JSON và log vì có thể chứa dữ liệu nhạy cảm.
- Retention cho artifact và log theo chính sách.
- Audit log ghi actor, pipeline run, thời điểm, backend/workspace và kết quả.
- Concurrency control để không xung đột với apply/migration.

Không lưu access key dài hạn trong repository hoặc file tfvars được commit. Không chia sẻ cùng credential dev và production. `sensitive = true` chỉ che một số giá trị trong giao diện hiển thị; nó không mã hóa state hoặc saved plan.

## 17. Báo cáo và chỉ số vận hành

Một báo cáo drift hữu ích nên cho biết:

| Trường | Mục đích |
| --- | --- |
| Environment / state identity | Xác định phạm vi kiểm tra |
| Last successful check | Biết lần kiểm tra gần nhất thực sự hoàn tất |
| Exit code / job status | Phân biệt sạch, có thay đổi và lỗi kiểm tra |
| Resource address | Xác định đối tượng bị ảnh hưởng |
| Changed attributes | Hiểu nội dung drift |
| Severity / confidence | Ưu tiên xử lý và mức độ chắc chắn |
| Suspected actor/source | Liên kết cloud audit log hoặc ticket |
| Owner / due date | Giao trách nhiệm và thời hạn |
| Resolution | Ghi nhận revert, HCL update, refresh-only, import hoặc handoff |
| Evidence links | Plan, PR, approval, apply run, log và test |

Các chỉ số có thể theo dõi:

- Tỷ lệ state có drift trên tổng số state được kiểm tra.
- Số drift Critical/High còn mở.
- Thời gian trung vị từ phát hiện đến phân loại và khắc phục.
- Tỷ lệ cảnh báo false positive.
- Tỷ lệ kiểm tra thất bại do credential, backend, provider hoặc lock contention.
- Tỷ lệ drift lặp lại cùng nguyên nhân.
- Tỷ lệ state quá hạn chưa được kiểm tra theo lịch.

Đừng tính một lần job thất bại là một lần kiểm tra sạch. Dashboard cần phân biệt `clean`, `changes_detected`, `check_error`, `check_deferred` và `not_scheduled`.

## 18. Ví dụ lịch drift và luồng xử lý

Ví dụ một lịch tham khảo:

```text
Production:  mỗi ngày 01:00 UTC
Staging:     mỗi ngày 02:00 UTC
Development: mỗi thứ Hai 03:00 UTC
```

Lịch trên chỉ minh họa. Chọn múi giờ rõ ràng, tránh trùng thời điểm backup hoặc maintenance window và điều chỉnh theo tải API, số lượng state cùng yêu cầu rủi ro. Có thể thêm event-triggered check sau thao tác thủ công hoặc incident.

Luồng xử lý:

```mermaid
flowchart TD
  A[Scheduler starts drift job] --> B[Verify backend, workspace and cloud identity]
  B --> C[Run terraform plan -refresh-only]
  C --> D{Exit code}
  D -->|0| E[Record clean check]
  D -->|1| F[Record check error and alert operator]
  D -->|2| G[Save plan evidence and classify changes]
  G --> H{Severity}
  H -->|Critical / High| I[Incident or urgent ticket]
  H -->|Medium / Low| J[Assign owner and due date]
  I --> K[Investigate source and approve resolution]
  J --> K
  K --> L[Apply approved remediation or refresh-only sync]
  L --> M[Run plan again and verify]
```

Scheduler chỉ tạo bằng chứng và cảnh báo. Bước remediation hoặc refresh-only apply cần quyết định có thẩm quyền và plan được review theo chính sách.

## 19. Checklist thiết kế drift detection

- [ ] Mỗi root module/state có lịch và owner rõ ràng.
- [ ] Tần suất dựa trên rủi ro và được ghi nhận cùng múi giờ.
- [ ] Job xác nhận đúng backend, workspace, account/project/subscription.
- [ ] Terraform/provider version được khóa và có thể tái lập.
- [ ] Job dùng danh tính chỉ đọc phù hợp với refresh.
- [ ] Backend locking và concurrency control được bật.
- [ ] Không dùng `-refresh=false` hoặc `-lock=false` cho drift check thông thường.
- [ ] Kết quả phân biệt clean, changes, error và deferred.
- [ ] Plan artifact/log được bảo vệ và có thời hạn lưu giữ.
- [ ] Drift được phân loại theo security, data, availability, scope và reversibility.
- [ ] Critical/High có owner/on-call và quy trình incident.
- [ ] Có đối chiếu PR, ticket, approval và cloud audit log.
- [ ] Không tự động apply hoặc refresh-only apply chỉ vì lịch chạy.
- [ ] Có quy trình cập nhật HCL, restore, import hoặc bàn giao phù hợp.
- [ ] Có kiểm tra sau xử lý và theo dõi drift tái diễn.

## 20. Kết luận

Lập lịch drift check giúp phát hiện sai khác giữa cấu hình, Terraform state và hạ tầng thực tế trước khi chúng trở thành sự cố. `terraform plan` thông thường cho biết Terraform muốn làm gì để khớp cấu hình; `terraform plan -refresh-only` tập trung cho biết state sẽ thay đổi ra sao khi phản ánh các đối tượng đang được quản lý. Mã thoát `0`, `1`, `2` cần được phân biệt thành sạch, lỗi kiểm tra và có thay đổi.

Hãy chọn tần suất theo rủi ro, kiểm tra đúng backend/workspace/account, dùng danh tính đọc tối thiểu và tránh các job cạnh tranh trên cùng state. Khi phát hiện drift, xác minh nguồn gốc rồi phân loại theo bảo mật, dữ liệu, khả dụng, phạm vi và khả năng phục hồi. Chỉ sau khi có owner và approval mới chọn cách đưa hạ tầng về HCL, cập nhật HCL, đồng bộ refresh-only, import hoặc bàn giao. Drift detection có giá trị khi mỗi cảnh báo dẫn tới quyết định có trách nhiệm và được lưu bằng chứng đến khi xác minh hoàn tất.
