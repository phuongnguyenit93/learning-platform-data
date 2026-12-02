# Kiểm tra bản xem trước để nhận diện thay đổi ngoài dự kiến

Trong quy trình Infrastructure as Code (IaC), bản xem trước thay đổi (*plan preview*) cho biết công cụ dự định thực hiện những hành động nào trước khi thay đổi hạ tầng thật. Với Terraform, `terraform plan` so sánh cấu hình, state và trạng thái tài nguyên mà provider đọc được, sau đó trình bày các thao tác dự kiến như tạo, cập nhật, thay thế hoặc xóa tài nguyên.

Đọc plan là một bước kiểm soát quan trọng trước `apply`. Một thay đổi nhỏ trong mã có thể khiến Terraform thay thế máy chủ, xóa database, mở rộng quyền IAM hoặc thay đổi tuyến mạng. Người review cần hiểu từng hành động, xác định thay đổi có đúng mục đích không, tìm các tác động phụ và yêu cầu làm rõ khi plan chứa hành động ngoài dự kiến.

## 1. Plan preview cho biết điều gì?

Terraform plan tạo ra một bản dự kiến về những thay đổi cần thiết để đưa hạ tầng về cấu hình khai báo. Quá trình này thường gồm:

1. Đọc cấu hình Terraform và các module được gọi.
2. Đọc state hiện tại từ backend.
3. Refresh thông tin tài nguyên qua provider, trừ khi refresh bị tắt hoặc giới hạn.
4. Tính toán khác biệt giữa cấu hình mong muốn và trạng thái được quan sát.
5. Xây dựng kế hoạch hành động theo quan hệ phụ thuộc.
6. Hiển thị các thay đổi dự kiến để người vận hành review.

Plan có thể phát hiện thay đổi do mã nguồn, thay đổi thủ công ngoài IaC, khác biệt do provider hoặc thay đổi trong đầu vào. Tuy nhiên, plan chỉ phản ánh thông tin mà Terraform và provider biết tại thời điểm tạo plan. Nó không chứng minh ứng dụng sẽ hoạt động tốt sau triển khai và không thể phát hiện mọi thay đổi bên ngoài mà provider không đọc được.

## 2. Nhận diện các loại hành động trong plan

Trong phần hiển thị theo từng resource, Terraform dùng ký hiệu để mô tả hành động dự kiến:

| Ký hiệu thường thấy | Hành động | Ý nghĩa khi review |
|---|---|---|
| `+` | Create | Tạo tài nguyên mới; kiểm tra tên, vùng, mạng, chi phí và quyền |
| `~` | Update in-place | Cập nhật thuộc tính mà không thay thế resource; kiểm tra gián đoạn hoặc tác động runtime |
| `-` | Destroy | Xóa tài nguyên; xác minh dữ liệu, phụ thuộc và lý do xóa |
| `-/+` | Destroy rồi create | Thay thế resource; có thể gây downtime hoặc mất dữ liệu nếu không có chiến lược bảo vệ |
| `+/-` | Create rồi destroy | Tạo resource mới trước rồi xóa resource cũ khi thứ tự này được áp dụng; vẫn cần kiểm tra chuyển đổi và phụ thuộc |
| `<=` | Read/data source | Đọc dữ liệu; kiểm tra nguồn dữ liệu và thời điểm giá trị được xác định |

Ký hiệu có thể khác đôi chút theo ngữ cảnh và phiên bản Terraform, vì vậy cần đọc cả phần mô tả hành động và các thuộc tính bên dưới. Đặc biệt, đừng chỉ đếm số resource được thêm hoặc sửa; một hành động replace hoặc destroy có thể quan trọng hơn nhiều thay đổi in-place.

### Create

Tài nguyên mới có thể làm tăng chi phí, mở thêm bề mặt tấn công hoặc tạo kết nối mới. Hãy kiểm tra:

- Resource có đúng môi trường, account/project và region không?
- CIDR, subnet, firewall rule và public endpoint có phù hợp không?
- IAM role/policy có quyền tối thiểu không?
- Kích thước, số lượng, retention và cấu hình backup có đúng không?
- Tài nguyên có tên hoặc định danh trùng với đối tượng đã tồn tại không?

### Update in-place

Update in-place không đồng nghĩa không có downtime. Thay đổi database parameter, listener, certificate, firewall rule, storage policy hoặc cấu hình máy chủ có thể làm gián đoạn kết nối hay thay đổi hành vi ứng dụng. Cần đọc thuộc tính cũ và mới, xem tài liệu provider về tác động và xác định có cần cửa sổ bảo trì hay không.

### Destroy và replace

Destroy hoặc replace thường cần mức review cao hơn. Hãy kiểm tra:

- Resource có chứa dữ liệu hoặc giữ định danh quan trọng không?
- Thao tác có ảnh hưởng đến DNS, IP, endpoint, volume, database hoặc tài nguyên phụ thuộc không?
- Provider có yêu cầu thay thế vì một thuộc tính bất biến không?
- Có backup, restore hoặc migration cần thực hiện trước không?
- Có chiến lược `create_before_destroy` phù hợp không, và có đủ quota/tên/địa chỉ để tạo song song không?

Một resource bị replace có thể tạo ra resource mới với ID khác. Những hệ thống phụ thuộc vào ID, IP hoặc endpoint cũ cần được đánh giá riêng.

## 3. Đọc phần thuộc tính thay đổi, không chỉ dòng tiêu đề

Sau dòng mô tả resource, plan cho biết các thuộc tính cũ và mới. Người review nên tìm các thay đổi liên quan trực tiếp đến bảo mật, mạng, dữ liệu, khả năng sẵn sàng và chi phí.

Ví dụ minh họa:

```text
# aws_security_group_rule.app_https will be created
+ resource "aws_security_group_rule" "app_https" {
    + type        = "ingress"
    + protocol    = "tcp"
    + from_port   = 443
    + to_port     = 443
    + cidr_blocks = ["0.0.0.0/0"]
  }
```

Plan này tạo rule HTTPS từ mọi địa chỉ IPv4. Đó có thể là chủ đích cho một load balancer công khai, nhưng sẽ đáng ngờ nếu resource thuộc máy chủ database hoặc một dịch vụ chỉ dành cho mạng nội bộ. Cần đối chiếu với kiến trúc và tiêu chí bảo mật của môi trường.

Ví dụ khác:

```text
# aws_db_instance.primary must be replaced
-/+ resource "aws_db_instance" "primary" {
      identifier = "orders-db"
      # ...
  }
```

Dòng `must be replaced` cho biết Terraform dự kiến thay thế database. Cần mở rộng phần plan để tìm thuộc tính nào buộc replacement, xác định cách provider thực hiện thay thế và đánh giá backup, restore, endpoint, replication, downtime cũng như nguy cơ mất dữ liệu. Không phê duyệt chỉ vì tên resource và cấu hình tổng thể có vẻ quen thuộc.

## 4. Tìm nguyên nhân khiến resource bị thay thế

Một số thuộc tính của provider có thể được cập nhật tại chỗ; một số thuộc tính khác không thể thay đổi sau khi tạo. Khi thuộc tính thuộc nhóm thứ hai thay đổi, Terraform có thể lên kế hoạch thay thế resource.

Các nguyên nhân thường gặp:

- Đổi subnet, availability zone hoặc một thuộc tính định danh không thể sửa tại chỗ.
- Đổi AMI/image hoặc cấu hình khởi tạo khiến instance phải tạo lại.
- Đổi tên hoặc thuộc tính mà API/provider coi là bất biến.
- Thay đổi một trường có quan hệ phụ thuộc khiến resource downstream phải thay thế.
- Nâng cấp provider làm thay đổi cách schema hoặc thuộc tính được quản lý.
- Refactor địa chỉ resource mà không khai báo việc di chuyển địa chỉ phù hợp.

Trong plan, Terraform thường chỉ rõ thuộc tính gây replacement bằng chú thích như `forces replacement` hoặc phần giải thích tương ứng. Hãy tìm đúng thuộc tính đó và kiểm tra tài liệu provider đang được khóa trong dự án.

Nếu chỉ đổi địa chỉ resource trong mã mà resource thực tế không đổi, hãy xem xét `moved` block để Terraform hiểu đây là thao tác chuyển địa chỉ quản lý. Không nên để một refactor tên module hoặc resource vô tình bị diễn giải thành destroy/create.

## 5. Nhận diện giá trị chưa xác định tại thời điểm plan

Một số giá trị chỉ có thể biết sau khi tài nguyên được tạo hoặc sau khi một thao tác khác hoàn tất. Terraform thường hiển thị các giá trị này là `(known after apply)`.

Ví dụ:

```text
  + resource "aws_lb" "app" {
      + arn      = (known after apply)
      + dns_name = (known after apply)
      + name     = "orders-app"
    }
```

Đây không tự động là lỗi. ARN hoặc DNS name thường do nhà cung cấp tạo ra. Tuy nhiên, cần xem giá trị chưa biết có ảnh hưởng đến quyết định quan trọng nào không:

- Có đang dùng output chưa biết để tạo DNS, policy hoặc resource phụ thuộc không?
- Có thể xác định trước phạm vi quyền, network rule hoặc endpoint cần mở không?
- Một data source bị trì hoãn đến apply có khiến plan không hiển thị đầy đủ tác động không?
- Người review có đủ thông tin để hiểu ranh giới bảo mật và chi phí dù giá trị cuối chưa có không?

Nếu giá trị chưa biết khiến không thể đánh giá an toàn, hãy tách thay đổi thành các giai đoạn, tạo tài nguyên nền trước hoặc bổ sung kiểm tra sau apply trước khi tiếp tục promotion.

## 6. Nhận diện drift và thay đổi ngoài mã nguồn

Plan có thể hiển thị khác biệt do tài nguyên bị sửa thủ công hoặc một công cụ khác đã cập nhật. Ví dụ:

- Security group được mở thêm cổng từ console.
- Số lượng instance thay đổi do autoscaler.
- IAM policy được pipeline khác cập nhật.
- Kubernetes controller thay đổi số replica.
- Database parameter bị chỉnh trực tiếp để xử lý sự cố.

Không phải mọi khác biệt đều cần hoàn nguyên. Cần xác định thuộc tính nào do Terraform sở hữu và thuộc tính nào do controller runtime quản lý. Nếu autoscaler được phép thay đổi `desired_capacity`, plan có thể phản ánh khác biệt đó; thiết kế nên giới hạn rõ quyền sở hữu và cân nhắc `ignore_changes` chỉ cho đúng thuộc tính được bàn giao.

Đối với thay đổi thủ công, hãy truy tìm audit log, change ticket và người thực hiện trước khi quyết định. Nếu thay đổi hợp lệ và cần giữ lại, cập nhật mã IaC qua pull request. Nếu thay đổi không được phép, plan có thể đề xuất đưa tài nguyên về trạng thái mong muốn sau khi đánh giá tác động.

Không dùng `terraform plan -refresh=false` như cách mặc định để làm plan ngắn hơn. Tắt refresh có thể khiến plan không nhận ra drift mới trên hạ tầng. Chỉ dùng khi đã hiểu rõ lý do và có một quy trình kiểm soát khác bù đắp.

## 7. Kiểm tra phụ thuộc và tác động lan truyền

Một thay đổi ở resource gốc có thể ảnh hưởng nhiều resource phụ thuộc. Ví dụ, thay VPC hoặc subnet có thể kéo theo máy chủ, load balancer, database, route và security group. Đổi IAM role có thể làm nhiều workload mất quyền truy cập.

Khi review, cần kiểm tra:

- Những resource nào được tạo, cập nhật, thay thế hoặc xóa cùng thay đổi?
- Thay đổi có lan sang module, state hoặc môi trường khác không?
- Output nào thay đổi và consumer nào đang sử dụng output đó?
- Có dependency nào bị tháo trước khi consumer được cập nhật không?
- Thứ tự create/destroy có gây gián đoạn hoặc mất đường truy cập không?
- Có quota, giới hạn tên hoặc địa chỉ khiến việc tạo song song thất bại không?

Plan là nơi kiểm tra đồ thị hành động dự kiến, nhưng người review vẫn cần hiểu quan hệ kiến trúc. Một plan có nhiều resource thay đổi có thể là hợp lý nếu tất cả cùng thuộc một thay đổi nền tảng; một plan chỉ có một dòng cũng có thể rất nguy hiểm nếu dòng đó thay thế database production.

## 8. Đánh giá tác động bảo mật, dữ liệu và chi phí

Nên có một lượt review tập trung vào các nhóm rủi ro sau:

| Nhóm | Những thay đổi cần chú ý |
|---|---|
| Network | CIDR, public IP, route, ingress/egress, firewall, endpoint và peering |
| Identity | Principal, trust policy, quyền IAM, service account và quyền đọc secret |
| Data | Database replacement, disk, encryption, backup, retention và deletion protection |
| Availability | Replica count, autoscaling limit, health check, zone và load balancer target |
| Cost | Instance size, số lượng, loại dịch vụ, storage capacity và tài nguyên mới |
| Compliance | Region, tagging, encryption, public access và policy bắt buộc |
| Secrets | Giá trị nhạy cảm, secret reference, output và dữ liệu có thể xuất hiện trong plan |

Saved plan và các dạng xuất JSON có thể chứa thông tin nhạy cảm. Không đưa plan, state hoặc `terraform show -json` vào log công khai hay comment pull request. Hãy lưu artifact trong kho được phân quyền, giới hạn thời gian lưu và chỉ chia sẻ phần tóm tắt đã loại bỏ bí mật.

## 9. Quy trình tạo và review plan an toàn

Một quy trình cơ bản với Terraform:

```bash
# Khởi tạo backend và provider theo cấu hình dự án
terraform init

# Kiểm tra cấu hình
terraform fmt -check -recursive
terraform validate

# Tạo saved plan
terraform plan -var-file="env/production.tfvars" -out="tfplan"

# Xem nội dung plan đã lưu trong môi trường có quyền phù hợp
terraform show tfplan
```

Sau khi review và phê duyệt, pipeline apply đúng saved plan:

```bash
terraform apply -input=false tfplan
```

Dùng saved plan giúp apply chính kế hoạch đã được review. Tuy nhiên, saved plan có thể trở nên lỗi thời nếu state hoặc điều kiện liên quan thay đổi; Terraform có thể từ chối apply plan cũ. Khi đó cần tạo plan mới và review lại, không tìm cách ép apply một kế hoạch đã cũ.

Các kiểm soát quan trọng:

1. Dùng phiên bản Terraform và provider đã được khóa, ví dụ thông qua `.terraform.lock.hcl`.
2. Chạy plan trên đúng root module, backend, workspace/account và môi trường.
3. Dùng state locking và giới hạn các job có thể ghi cùng state.
4. Gắn saved plan với commit SHA, pipeline run và môi trường đích.
5. Review hành động destroy/replace và các thay đổi network, IAM, database trước.
6. Bảo vệ saved plan và log như dữ liệu nhạy cảm.
7. Chỉ apply artifact đã được phê duyệt; nếu plan phải tạo lại, quay lại bước review.

## 10. Dùng exit code và tự động hóa kiểm tra

Terraform hỗ trợ `-detailed-exitcode` để pipeline phân biệt có thay đổi hay không:

| Exit code | Ý nghĩa |
|---:|---|
| `0` | Plan thành công và không có thay đổi cần thực hiện |
| `1` | Lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi |

Ví dụ shell:

```bash
set +e
terraform plan -detailed-exitcode -out=tfplan
plan_status=$?
set -e

case "$plan_status" in
  0)
    echo "Không có thay đổi."
    ;;
  1)
    echo "Tạo plan thất bại." >&2
    exit 1
    ;;
  2)
    echo "Có thay đổi cần review và phê duyệt."
    ;;
  *)
    echo "Exit code không mong đợi: $plan_status" >&2
    exit "$plan_status"
    ;;
esac
```

Pipeline cần xử lý exit code `2` như một plan thành công có thay đổi, không nhầm nó với lỗi. Ví dụ trên minh họa shell; cần điều chỉnh cú pháp và cách lưu trạng thái cho runner thực tế.

Plan JSON có thể được phân tích tự động để áp dụng policy, ví dụ chặn xóa database production, cấm security group mở SSH từ Internet hoặc yêu cầu encryption cho storage. `terraform show -json tfplan` có thể tiết lộ dữ liệu nhạy cảm, vì vậy bước phân tích cần chạy trong môi trường tin cậy và không in toàn bộ JSON ra log.

Một policy check nên trả lời rõ:

- Hành động nào bị cấm tuyệt đối?
- Hành động nào cần phê duyệt bổ sung?
- Thuộc tính nào bắt buộc phải giữ nguyên?
- Có ngoại lệ nào được phép và ai có quyền duyệt?
- Bằng chứng nào cần lưu lại để kiểm toán?

Tự động hóa có thể phát hiện mẫu rủi ro, nhưng không thay thế review kiến trúc đối với thay đổi phức tạp.

## 11. Các lỗi review plan thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ xem tổng số resource thay đổi | Bỏ qua một hành động destroy/replace nguy hiểm | Đọc từng hành động quan trọng và thuộc tính liên quan |
| Chỉ xem dòng `Plan: ...` cuối | Không hiểu lý do resource bị thay thế | Tìm thuộc tính `forces replacement` và dependency |
| Coi update in-place là không có downtime | Dịch vụ có thể gián đoạn khi đổi cấu hình | Kiểm tra hành vi API/provider và yêu cầu vận hành |
| Bỏ qua `(known after apply)` | Không đánh giá được tác động của giá trị chưa xác định | Xác định nguồn và cách xác minh sau apply |
| Apply plan được tạo từ lâu | Kế hoạch không còn phù hợp với state hiện tại | Tạo plan mới nếu plan cũ stale hoặc bị từ chối |
| Tắt refresh để giảm diff | Không thấy drift mới | Giữ refresh mặc định và điều tra khác biệt |
| Dùng `-target` thường xuyên | Chỉ thấy một phần đồ thị thay đổi | Dùng plan đầy đủ; chỉ target khi có lý do vận hành cụ thể |
| Đăng plan/JSON lên nơi công khai | Có thể lộ state và secret | Bảo vệ artifact, lọc nội dung và giới hạn người xem |
| Tin rằng policy check đủ thay con người | Bỏ qua ngữ cảnh và tác động nghiệp vụ | Kết hợp policy, review và tiêu chí chấp nhận |

## 12. Danh sách kiểm tra trước khi phê duyệt plan

- [ ] Plan được tạo từ đúng commit, root module, backend, account và môi trường.
- [ ] Phiên bản Terraform/provider phù hợp và đã được khóa.
- [ ] Không có resource destroy/replace ngoài dự kiến.
- [ ] Mọi create/update đều đúng phạm vi và có lý do.
- [ ] Đã kiểm tra thuộc tính gây replacement và quan hệ phụ thuộc.
- [ ] Giá trị `(known after apply)` không che khuất quyết định bảo mật hoặc vận hành quan trọng.
- [ ] Drift và thay đổi ngoài mã nguồn đã được truy tìm, phân loại.
- [ ] Network, IAM, data protection, availability và chi phí đáp ứng yêu cầu.
- [ ] Saved plan và JSON output được bảo vệ như dữ liệu nhạy cảm.
- [ ] Policy check và phê duyệt bổ sung đã hoàn tất khi cần.
- [ ] Plan còn hợp lệ tại thời điểm apply và pipeline sẽ dùng đúng artifact đã duyệt.
- [ ] Có kế hoạch xác minh sau apply cho những thay đổi ảnh hưởng dịch vụ.

Plan preview là cơ hội cuối để hiểu tác động trước khi thay đổi hạ tầng thật. Bằng cách đọc từng hành động, tìm nguyên nhân replacement, xem xét giá trị chưa xác định, kiểm tra drift và đánh giá phụ thuộc, người review có thể phát hiện thay đổi ngoài dự kiến trước khi chúng gây downtime, mất dữ liệu, mở rộng quyền hoặc tăng chi phí. Kết hợp review của con người với policy check và saved plan được bảo vệ giúp quy trình IaC có thể kiểm soát và truy vết tốt hơn.
