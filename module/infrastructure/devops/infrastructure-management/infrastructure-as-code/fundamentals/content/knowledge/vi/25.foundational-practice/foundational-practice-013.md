# Kiểm tra khả năng phục hồi trạng thái và thu hồi toàn bộ tài nguyên thử nghiệm

Một quy trình IaC chỉ đáng tin cậy khi nhóm vừa có thể khôi phục khả năng quản lý tài nguyên sau sự cố state, vừa có thể thu hồi sạch các tài nguyên thử nghiệm sau khi hoàn thành công việc. Hai khả năng này liên quan nhưng không giống nhau: state là bản ghi liên kết cấu hình với tài nguyên thật; tài nguyên cloud và dữ liệu của chúng có vòng đời riêng.

Nếu state bị mất, hạ tầng có thể vẫn chạy nhưng Terraform không còn biết resource address nào đang đại diện cho các đối tượng đó. Nếu chỉ xóa state để dọn môi trường, tài nguyên thật vẫn có thể tồn tại và tiếp tục tính phí. Ngược lại, nếu khôi phục một bản state cũ mà không đối chiếu hạ tầng, plan có thể đề xuất tạo, thay thế hoặc xóa tài nguyên không đúng.

Bài thực hành này hướng dẫn xây dựng một môi trường sandbox, tạo bản sao state, diễn tập phục hồi, kiểm tra lại liên kết với remote resource, lập kế hoạch destroy và xác minh toàn bộ tài nguyên thử nghiệm đã được thu hồi. Mục tiêu là có bằng chứng cho cả khả năng phục hồi lẫn khả năng dọn dẹp.

## 1. Phân biệt state recovery, data recovery và service recovery

Trước khi thực hành, cần phân biệt ba lớp phục hồi:

| Lớp | Khôi phục điều gì? | Ví dụ |
|---|---|---|
| State recovery | Bản ghi quản lý của công cụ IaC | Khôi phục state để Terraform nhận diện resource address và remote ID |
| Data recovery | Dữ liệu nghiệp vụ được lưu trong tài nguyên | Restore database, object, volume hoặc snapshot |
| Service recovery | Khả năng phục vụ của hệ thống | Tạo lại network, compute, identity, ứng dụng và routing |

Khôi phục state không tạo lại database đã bị xóa. Khôi phục database không tự sửa state. Khôi phục compute cũng không bảo đảm ứng dụng có thể kết nối tới database hoặc DNS.

Một bài diễn tập state recovery cần giữ nguyên tài nguyên cloud trong lúc kiểm tra state. Một bài diễn tập data recovery cần dùng backup hoặc snapshot và xác minh tính toàn vẹn dữ liệu. Một bài diễn tập service recovery cần kiểm tra thứ tự phụ thuộc để toàn bộ dịch vụ hoạt động lại.

## 2. Mục tiêu và phạm vi của bài thực hành

Sau khi hoàn thành, người học có thể:

- Xác định đúng backend, workspace, state key, account và region.
- Tạo và bảo vệ bản backup state trước thay đổi.
- Khôi phục state trong một môi trường cô lập.
- Kiểm tra lineage, serial, resource address và remote identity.
- Dùng refresh-only plan để phát hiện khác biệt giữa state và tài nguyên thật.
- Phân biệt resource bị mất khỏi state với resource đã bị xóa trên cloud.
- Lập destroy plan và review trước khi thu hồi.
- Xử lý tài nguyên còn sót sau một lần destroy thất bại.
- Xác minh cloud inventory, state, chi phí và dữ liệu sau cleanup.

Bài thực hành phải chạy trong sandbox hoặc tài khoản thử nghiệm được phê duyệt. Không dùng production state, production credentials, database thật hoặc dữ liệu khách hàng để mô phỏng mất state hay destroy toàn bộ tài nguyên.

## 3. Chuẩn bị môi trường sandbox

Chọn một môi trường có phạm vi độc lập:

- Account hoặc project riêng cho thử nghiệm nếu có thể.
- Region được phê duyệt.
- Workspace và state key riêng.
- IAM role giới hạn quyền trong sandbox.
- Backend state có encryption và quyền truy cập phù hợp.
- Budget hoặc cảnh báo chi phí.
- Naming convention và tag để nhận diện tài nguyên lab.
- Thời hạn tồn tại (TTL) và owner chịu trách nhiệm cleanup.

Ví dụ bộ tag:

| Tag | Giá trị minh họa | Mục đích |
|---|---|---|
| Environment | lab | Nhận diện môi trường thử nghiệm |
| Owner | platform-training | Nhóm chịu trách nhiệm |
| Purpose | state-recovery-practice | Lý do tạo tài nguyên |
| ManagedBy | terraform | Công cụ quản lý |
| ExpiresOn | 2026-12-15 | Hạn cần thu hồi |

Ngày hết hạn phải được thay bằng ngày thực tế của buổi thực hành. Tag hỗ trợ inventory và cleanup nhưng không tự xóa tài nguyên; cần có quy trình kiểm tra TTL và owner.

Trước khi chạy lệnh, xác minh danh tính cloud, region, workspace và backend. Không dựa vào tên terminal hoặc tên folder để kết luận đang ở sandbox.

Các lệnh kiểm tra tổng quát:

~~~bash
terraform version
terraform workspace show
terraform state list
terraform providers
~~~

Với cloud CLI, dùng lệnh identity tương ứng của nhà cung cấp để xác nhận account/project hiện tại. Không in token, secret hoặc thông tin xác thực vào log.

## 4. Tách backend state khỏi tài nguyên đang thử nghiệm

Backend state là nơi lưu bản ghi quản lý. Nếu backend được tạo và quản lý bởi chính state đang thử nghiệm, destroy toàn bộ có thể xóa luôn nơi chứa state trước khi hoàn tất cleanup hoặc recovery.

Với bài thực hành, nên giữ backend ở một lớp nền tảng riêng hoặc dùng local backend trong sandbox. Không đặt bucket lưu state và bucket tài nguyên lab trong cùng một vòng đời destroy.

Nếu dùng remote backend:

- Xác định bucket/container, key, workspace và region.
- Bật versioning hoặc cơ chế lưu lịch sử state nếu backend hỗ trợ.
- Bật encryption và giới hạn quyền đọc.
- Bật locking hoặc cơ chế ngăn ghi đồng thời theo backend.
- Xác nhận cách khôi phục phiên bản state được nhà cung cấp hỗ trợ.
- Không cấp quyền xóa backend cho role cleanup của workload.

Nếu dùng local backend cho bài lab, state thường nằm trong file state của root configuration. File backup cần được bảo vệ và không commit vào repository.

## 5. Tạo một tài nguyên sandbox đơn giản

Ví dụ dùng một S3 bucket rỗng để minh họa liên kết giữa state và remote resource. Cấu hình này cần một bucket name duy nhất, region được phê duyệt và provider version đã khóa trong môi trường thật.

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "region" {
  type = string
}

variable "lab_bucket_name" {
  type        = string
  description = "Tên duy nhất cho bucket của bài thực hành"
}

provider "aws" {
  region = var.region
}

resource "aws_s3_bucket" "lab" {
  bucket = var.lab_bucket_name

  tags = {
    Environment = "lab"
    Owner       = "platform-training"
    Purpose     = "state-recovery-practice"
    ManagedBy   = "terraform"
  }
}
~~~

Đây là tài nguyên ví dụ. Không đưa object nghiệp vụ vào bucket. Nếu bài thực hành của tổ chức dùng resource khác, hãy chọn loại có chi phí thấp, có thể xóa an toàn và không chứa dữ liệu cần giữ.

Khởi tạo và kiểm tra cấu hình:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan
~~~

Đọc plan để xác nhận chỉ có resource thử nghiệm dự kiến được tạo. Sau đó apply theo quy trình được phê duyệt:

~~~bash
terraform apply
~~~

Ghi lại bucket name, region, resource address, remote ID và thời điểm tạo. Không dùng một resource thật đang được hệ thống khác quản lý để làm đối tượng thử nghiệm.

## 6. Kiểm kê state sau khi tạo tài nguyên

Sau apply, liệt kê resource trong state:

~~~bash
terraform state list
terraform state show aws_s3_bucket.lab
~~~

Cần xác minh:

- Resource address đúng như cấu hình.
- Remote ID hoặc bucket name đúng với tài nguyên vừa tạo.
- Provider và region đúng.
- State thuộc đúng workspace/backend.
- Không có resource ngoài phạm vi lab.
- Các thuộc tính quan trọng được đọc lại từ provider.

Có thể lưu output state pull vào file backup bảo mật. State có thể chứa secret hoặc dữ liệu nhạy cảm; file này phải được bảo vệ như credential, không được đẩy lên Git, issue công khai hoặc log CI.

## 7. Tạo và bảo vệ bản backup state

Tạo bản sao state trước khi diễn tập:

~~~bash
terraform state pull > state-before-recovery.json
~~~

Với remote backend, ngoài bản xuất này cần biết cách khôi phục phiên bản object/state theo hướng dẫn của backend. Versioning của object lưu state và bản export thủ công có thể bổ trợ nhau.

Bản backup cần có metadata:

- Backend và state key.
- Workspace.
- Account/project và region.
- Commit hoặc phiên bản cấu hình.
- Thời điểm backup.
- Terraform/OpenTofu version.
- Người thực hiện.
- Mục đích và phạm vi diễn tập.

Không đổi tên hoặc ghi đè bản backup theo cách làm mất khả năng xác định phiên bản. Lưu bản sao ở vị trí được mã hóa, có quyền đọc hạn chế và retention rõ ràng.

### Kiểm tra bản backup

Một bản backup chỉ có giá trị khi có thể đọc và xác định đúng state. Trong môi trường thử nghiệm, có thể kiểm tra JSON hợp lệ và các metadata quan trọng mà không in toàn bộ nội dung state ra terminal hoặc log.

Các thông tin cần đối chiếu gồm:

- Lineage: định danh lịch sử của state.
- Serial: số phiên bản state tăng theo thay đổi.
- Resource addresses.
- Provider configuration.
- Remote IDs.
- Workspace và backend tương ứng.

Không sửa trực tiếp JSON state để “làm cho plan pass”. Nếu cần khôi phục, dùng cơ chế được backend và phiên bản Terraform hỗ trợ.

## 8. Diễn tập phục hồi state trong môi trường cô lập

Có hai cách diễn tập phổ biến:

**Cách A — Local backend:** tạo một bản sao root configuration và state trong thư mục lab riêng. Sau khi backup, mô phỏng state file không còn ở vị trí hiện tại, rồi khôi phục bản backup vào vị trí của local backend. Chỉ làm việc này khi Terraform không chạy và không có tiến trình khác ghi state.

**Cách B — Remote backend:** dùng một state key hoặc workspace dành riêng cho diễn tập, tạo phiên bản backup, rồi thực hiện restore theo tính năng versioning/state recovery của backend. Không rollback state key production để thử nghiệm.

Với local backend mặc định, state file thường là terraform.tfstate trong thư mục root. Trong sandbox có thể sao lưu file, đổi tên file hiện tại để mô phỏng mất state, sau đó phục hồi bản backup vào đúng vị trí. Tên và đường dẫn thực tế phụ thuộc cấu hình backend.

Với remote backend, không có một lệnh restore chung cho mọi nhà cung cấp. Một số backend có lịch sử version hoặc state version riêng; hãy dùng cơ chế chính thức và xác minh đúng workspace/key trước khi phục hồi.

### Trình tự diễn tập

1. Dừng apply job và các tiến trình Terraform khác trên state lab.
2. Xác nhận đúng workspace, backend và state key.
3. Lưu bản sao state hiện tại để có thể quay lại.
4. Chọn bản backup đã ghi nhận ở bước trước.
5. Thực hiện restore theo cơ chế local hoặc backend tương ứng.
6. Xác minh state đọc được và lineage/serial hợp lệ.
7. Kiểm tra resource address và remote ID.
8. Chạy refresh-only plan.
9. Đọc mọi khác biệt giữa state và cloud.
10. Chạy normal plan để xác định hành động Terraform dự kiến.
11. Chỉ apply nếu có thay đổi cần thiết, đã review và nằm trong phạm vi bài lab.

Không thực hiện restore khi một apply khác đang chạy. Nếu backend có lock, phải giải quyết nguyên nhân lock theo quy trình; không xóa lock chỉ vì muốn tiếp tục nhanh.

## 9. Hiểu lineage, serial và nguy cơ state cũ

Terraform dùng metadata state để ngăn một số thao tác ghi state không an toàn. Lineage giúp phân biệt lịch sử state; serial thể hiện thứ tự phiên bản. Khi push một state cũ hơn hoặc thuộc lineage khác, Terraform có thể từ chối để tránh ghi đè state mới.

Lệnh terraform state push là thao tác nâng cao, có thể ghi state vào backend. Tùy chọn force có thể bỏ qua một số kiểm tra lineage/serial và gây ghi đè state đúng. Không dùng force như cách sửa lỗi thông thường.

Nếu backup được tạo trước một lần apply mới, phục hồi backup có thể khiến state không còn phản ánh đầy đủ tài nguyên hiện tại. Trong trường hợp đó:

- Không apply ngay.
- Đối chiếu state với cloud inventory.
- Xác định resource được tạo hoặc thay đổi sau thời điểm backup.
- Import resource còn tồn tại nhưng thiếu binding khi phù hợp.
- Xử lý resource trong state nhưng đã bị xóa thực tế.
- Tạo plan mới và review trước mọi thao tác ghi.

Một bản state có serial cao hơn không tự động có nghĩa là bản đúng; cần xét thời điểm, lineage, remote identity và lịch sử thao tác.

## 10. Refresh-only plan sau khi phục hồi

Sau khi khôi phục state, chạy:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only plan giúp đánh giá khác biệt giữa state và thuộc tính mà provider đọc được từ tài nguyên hiện tại. Nó không thay thế normal plan và không phục hồi dữ liệu.

Nếu refresh-only plan cho thấy bucket vẫn tồn tại và các thuộc tính khớp, đó là dấu hiệu state binding được phục hồi đúng. Nếu resource không còn tồn tại, hoặc ID không khớp, cần dừng và điều tra.

Sau đó chạy normal plan:

~~~bash
terraform plan
~~~

Normal plan cho biết cấu hình mong muốn có tạo update, replacement, create hoặc destroy hay không. Với bài diễn tập chỉ kiểm tra state recovery, kỳ vọng là không có thay đổi hạ tầng ngoài dự kiến.

Không apply chỉ để làm sạch plan khi chưa hiểu nguyên nhân. Nếu plan đề xuất destroy/create, kiểm tra workspace, provider, account, region, state lineage, remote ID và cấu hình trước.

## 11. Khi nào cần import hoặc reconcile resource?

Nếu tài nguyên thật vẫn tồn tại nhưng state không có binding, Terraform có thể đề xuất tạo resource mới. Tùy loại resource, thao tác tạo mới có thể thất bại do tên đã tồn tại hoặc gây ra một đối tượng trùng lặp.

Có thể cần import resource hiện có vào đúng địa chỉ Terraform. Import chỉ tạo binding trong state; nó không tự hoàn thiện cấu hình hoặc bảo đảm plan sau đó không có thay đổi.

Nếu state còn resource address nhưng cloud resource đã bị xóa, refresh có thể nhận diện tài nguyên không còn tồn tại và normal plan có thể đề xuất tạo lại. Điều đó có thể đúng nếu cấu hình yêu cầu resource tiếp tục tồn tại, nhưng cần review theo mục tiêu phục hồi.

Không dùng terraform state rm để xóa tài nguyên cloud. Lệnh này chỉ xóa binding khỏi state. Tài nguyên thật vẫn còn và có thể tiếp tục tính phí.

## 12. Chuẩn bị thu hồi toàn bộ tài nguyên thử nghiệm

Sau khi hoàn thành diễn tập state recovery, cần xác định chính xác phạm vi cleanup.

Tạo inventory từ nhiều nguồn:

- Terraform state list và state show.
- Resource graph hoặc plan.
- Cloud console/CLI inventory theo tag và account.
- Các tài nguyên được tạo bởi script, console hoặc công cụ ngoài Terraform.
- Dịch vụ phụ trợ như log group, snapshot, IP, NAT, load balancer và backup.

Một số resource được tạo gián tiếp bởi provider hoặc dịch vụ cloud; chúng có thể không xuất hiện như resource độc lập trong state. Một số tài nguyên ngoài IaC cũng có thể dùng chung tag hoặc naming prefix. Cần xác nhận owner trước khi xóa.

### Xác nhận môi trường đích

Trước khi lập destroy plan, xác nhận lại:

- Account/project sandbox.
- Region.
- Workspace.
- Backend và state key.
- Repository và commit.
- Tên tài nguyên lab.
- Owner và hạn cleanup.
- Không có resource production hoặc shared service trong state.

Có thể dùng quy tắc đặt tên riêng như lab-<team>-<date>-<random> và tag Purpose để phân biệt. Không chỉ dựa vào tên; xác minh ID thật.

## 13. Lập destroy plan và review trước khi thực hiện

Không dùng lệnh destroy trực tiếp trong môi trường có rủi ro cao mà không xem kế hoạch. Hãy tạo saved destroy plan:

~~~bash
terraform plan -destroy -out=cleanup.tfplan
terraform show cleanup.tfplan
~~~

Đọc toàn bộ plan và xác nhận:

- Mọi resource được liệt kê đều thuộc bài lab.
- Không có state key, backend hoặc resource dùng chung bị xóa.
- Không có database, bucket, volume hoặc backup cần giữ.
- Không có DNS, IAM, KMS key hoặc network nền tảng ngoài phạm vi.
- Các phụ thuộc được tháo theo thứ tự hợp lý.
- Không có resource bị bỏ sót vì không nằm trong state.
- Tác động và chi phí của tài nguyên còn sót đã được xem xét.

Nếu plan có resource ngoài phạm vi, dừng lại. Không sửa plan bằng cách bỏ qua resource mà chưa xác định owner.

Sau khi review và được phép, áp dụng đúng saved plan:

~~~bash
terraform apply cleanup.tfplan
~~~

Nếu state thay đổi khiến saved plan không còn hợp lệ, Terraform có thể từ chối. Khi đó kiểm tra state và inventory, tạo destroy plan mới rồi review lại. Không ép dùng plan cũ.

## 14. Hiểu các rào cản khi destroy

Destroy có thể bị chặn hoặc thất bại vì:

- Resource có lifecycle prevent_destroy.
- Database deletion protection vẫn bật.
- Bucket còn object hoặc phiên bản object.
- Snapshot/backup có retention hoặc legal hold.
- KMS key đang được dịch vụ sử dụng hoặc có lịch xóa.
- Volume còn attachment.
- Security group hoặc subnet còn phụ thuộc.
- Resource đang được một state hoặc công cụ khác quản lý.
- IAM role không có quyền xóa.
- API rate limit hoặc dịch vụ tạm thời không khả dụng.

Đây không phải lý do để gỡ bảo vệ hàng loạt. Xác định resource, owner, dependency và yêu cầu retention trước. Nếu tài nguyên thực sự cần thu hồi, thực hiện thay đổi bảo vệ trong một bước được review riêng, backup dữ liệu và xin phê duyệt phù hợp.

Không xóa state backend, backup state hoặc KMS key chỉ để làm cho cleanup hoàn tất. Chúng có thể cần cho kiểm toán, phục hồi hoặc giải mã dữ liệu còn được giữ.

## 15. Xử lý destroy thất bại một phần

Một lần apply destroy có thể xóa thành công một số resource rồi thất bại ở resource khác. Khi đó state thường được cập nhật theo những thao tác Terraform đã ghi nhận, nhưng cần kiểm tra trạng thái thật trước khi chạy lại.

Quy trình:

1. Lưu log và plan artifact của lần cleanup.
2. Xác định thao tác đã thành công và thao tác thất bại.
3. Kiểm tra state list và state show.
4. Kiểm tra cloud inventory để xác nhận resource còn tồn tại hay không.
5. Xác định nguyên nhân: dependency, retention, permission, quota hay API.
6. Sửa nguyên nhân trong cấu hình hoặc quyền theo quy trình.
7. Tạo destroy plan mới.
8. Review lại toàn bộ phần còn lại.
9. Apply plan mới.
10. Lặp lại kiểm tra cho đến khi mọi resource trong phạm vi được xử lý.

Không chạy lại một saved plan cũ sau khi một phần tài nguyên đã bị xóa. Plan cũ có thể dựa trên state và actual infrastructure trước lần apply thất bại.

## 16. Tài nguyên không nằm trong state và tài nguyên còn sót

Terraform chỉ destroy những resource mà state/configuration của nó quản lý và nằm trong phạm vi kế hoạch. Các tài nguyên được tạo thủ công, tạo bởi script hoặc do dịch vụ khác sinh ra có thể không được thu hồi.

Một số ví dụ:

- Elastic IP hoặc public IP được cấp ngoài cấu hình.
- Snapshot tạo thủ công.
- Log group do ứng dụng tạo.
- Object hoặc version còn trong bucket.
- NAT gateway hoặc load balancer từ một stack khác.
- DNS record được quản lý bởi nhóm khác.
- Backup vault hoặc recovery point theo retention.
- Volume bị detach nhưng chưa xóa.
- Image hoặc artifact do pipeline tạo.

Dùng cloud inventory, tag, audit log và billing để tìm các đối tượng này. Xác định owner và công cụ có thẩm quyền trước khi xóa. Nếu tài nguyên thuộc hệ thống khác, yêu cầu owner xử lý hoặc dùng quy trình cleanup của chính hệ thống đó.

Không dùng state rm như thao tác cleanup. Nó chỉ làm Terraform quên resource; không gọi API xóa đối tượng thật.

## 17. Xác minh cleanup hoàn tất

Cleanup chỉ hoàn tất khi cả state và môi trường thật đều được kiểm tra.

### Kiểm tra Terraform state

~~~bash
terraform state list
terraform plan
~~~

State list rỗng là dấu hiệu state không còn resource được quản lý trong root hiện tại. Normal plan không có thay đổi là dấu hiệu cấu hình và state không đề xuất hành động, nhưng cả hai không chứng minh cloud account không còn tài nguyên ngoài state.

### Kiểm tra cloud inventory

Tìm theo account, region, owner, tag và naming prefix. Kiểm tra các loại tài nguyên có thể tiếp tục phát sinh phí:

- Compute instance, node và container service.
- Block volume, file system và object storage.
- Snapshot, backup và recovery point.
- NAT gateway, load balancer, public IP và private endpoint.
- Database, replica và proxy.
- Log group, metric, trace và artifact.
- DNS, certificate, secret và KMS key.
- Network interface và resource phụ thuộc.

Một số dữ liệu billing có độ trễ. Ghi lại thời điểm cleanup và kiểm tra lại cost/billing sau chu kỳ cập nhật phù hợp.

### Kiểm tra dữ liệu và bảo vệ

Xác nhận không xóa nhầm dữ liệu cần giữ, backup dùng cho diễn tập còn theo chính sách, state backup được bảo vệ và các khóa mã hóa cần thiết vẫn còn. Nếu bài lab yêu cầu xóa cả backup, phải có quyết định rõ ràng và xác nhận retention cho phép.

## 18. Khi nào mới xóa state backend và workspace?

Không xóa backend state trước khi:

- Destroy plan đã hoàn tất.
- Cloud inventory xác nhận tài nguyên trong phạm vi đã được thu hồi.
- Tài nguyên ngoài state đã được owner xử lý.
- Chi phí còn lại đã được xem xét.
- Backup và bằng chứng recovery được lưu theo yêu cầu.
- Owner xác nhận có thể kết thúc môi trường.

Nếu state backend được dùng chung cho nhiều workspace hoặc module, không xóa backend chỉ vì một bài lab kết thúc. Với local backend, có thể lưu hoặc xóa state file lab theo chính sách sau khi xác nhận không còn resource và không cần bằng chứng nữa.

State rỗng vẫn có giá trị trong giai đoạn xác minh. Giữ nó đến khi cleanup được xác nhận giúp chứng minh Terraform đã quản lý và thu hồi đúng phạm vi.

## 19. Runbook phục hồi và cleanup mẫu

Một runbook ngắn có thể gồm hai phần.

### State recovery

1. Dừng writer và apply pipeline.
2. Xác nhận backend, key, workspace và account.
3. Sao lưu state hiện tại.
4. Chọn backup có lineage, serial và thời điểm phù hợp.
5. Restore bằng cơ chế backend hỗ trợ.
6. Kiểm tra resource address và remote identity.
7. Chạy refresh-only plan.
8. Chạy normal plan và review.
9. Reconcile/import nếu cần.
10. Ghi nhận kết quả và mở lại pipeline.

### Full cleanup

1. Xác nhận sandbox, owner và danh sách tài nguyên.
2. Kiểm tra backup, retention và resource protection.
3. Tạo destroy plan lưu thành artifact.
4. Review từng resource và dependency.
5. Apply đúng saved destroy plan.
6. Xử lý lỗi một phần bằng plan mới.
7. Kiểm tra state list.
8. Kiểm tra cloud inventory và resource ngoài state.
9. Đối chiếu chi phí sau độ trễ billing.
10. Lưu bằng chứng và đóng môi trường theo chính sách.

~~~mermaid
flowchart TD
    A["Tạo sandbox và resource"] --> B["Backup state"]
    B --> C["Diễn tập restore state"]
    C --> D["Kiểm tra lineage, serial, IDs"]
    D --> E["Refresh-only và normal plan"]
    E --> F["Xác nhận state recovery"]
    F --> G["Inventory tài nguyên lab"]
    G --> H["Tạo và review destroy plan"]
    H --> I{"Đúng toàn bộ phạm vi lab?"}
    I -->|Không| J["Dừng và xác định owner"]
    J --> G
    I -->|Có| K["Apply saved destroy plan"]
    K --> L["Kiểm tra state và cloud inventory"]
    L --> M{"Còn tài nguyên lab?"}
    M -->|Có| N["Điều tra và tạo plan cleanup mới"]
    N --> K
    M -->|Không| O["Đối chiếu cost và lưu bằng chứng"]
~~~

## 20. Bằng chứng cần lưu sau bài thực hành

Kết quả không nên chỉ là một thông báo “thành công”. Hãy lưu một bộ bằng chứng có thể review:

| Bằng chứng | Nội dung cần có |
|---|---|
| Lab scope | Account, region, workspace, state key và owner |
| State backup | Thời điểm, lineage, serial và nơi lưu bảo mật |
| Recovery record | Phiên bản state phục hồi và thao tác đã thực hiện |
| Resource identity | Address và remote ID trước/sau recovery |
| Refresh/normal plan | Kết quả và các khác biệt đã xử lý |
| Destroy plan | Artifact, reviewer, approval và phạm vi xóa |
| Apply result | Log và thời điểm cleanup |
| Final inventory | Kết quả kiểm tra resource còn lại |
| Cost check | Thời điểm đối chiếu và chi phí còn phát sinh |
| Lessons learned | Lỗi, thời gian phục hồi và hành động cải tiến |

Không lưu state hoặc plan nhạy cảm vào nơi công khai chỉ để tạo bằng chứng. Có thể lưu metadata, checksum, log đã lọc và liên kết tới artifact trong kho có kiểm soát.

## 21. Tiêu chí đánh giá bài thực hành

Có thể dùng checklist sau để đánh giá:

- [ ] Đã xác minh sandbox account/project, region, workspace và backend.
- [ ] State backup được tạo và bảo vệ.
- [ ] Đã xác định lineage, serial, resource address và remote ID.
- [ ] Diễn tập restore được thực hiện trong môi trường cô lập.
- [ ] Refresh-only plan không còn khác biệt chưa giải thích.
- [ ] Normal plan không có create/destroy ngoài dự kiến.
- [ ] Destroy plan chỉ chứa tài nguyên thử nghiệm.
- [ ] Saved destroy plan được review trước apply.
- [ ] Không xóa backend, backup hoặc key cần giữ.
- [ ] State list và cloud inventory đã được kiểm tra.
- [ ] Resource ngoài state đã được owner xử lý.
- [ ] Chi phí còn lại được đối chiếu sau độ trễ billing.
- [ ] Bằng chứng recovery và cleanup được lưu.

Nếu một tiêu chí chưa đạt, ghi rõ nguyên nhân và owner. Không đánh dấu hoàn tất chỉ vì lệnh Terraform trả exit code bằng 0.

## 22. Những lỗi thường gặp

**Nhầm state recovery với data recovery.** Khôi phục state chỉ khôi phục liên kết quản lý, không tạo lại dữ liệu đã mất. Backup dữ liệu và state cần quy trình riêng.

**Thử restore trên production.** Một bản state cũ có thể làm mất thông tin về resource mới hoặc tạo plan phá hủy. Diễn tập trong sandbox có backend và resource riêng.

**Khôi phục state mà không dừng writer.** Apply khác có thể ghi đè state trong lúc restore. Freeze pipeline và dùng locking trước khi thao tác.

**Dùng state push force để vượt lỗi serial.** Force có thể ghi đè state mới và làm mất binding. Xác minh lineage, serial và dùng cơ chế recovery của backend.

**Cho rằng state list rỗng nghĩa cloud đã sạch.** Resource ngoài state vẫn tồn tại và có thể tính phí. Kiểm tra cloud inventory theo account, region, tag và owner.

**Dùng state rm để xóa tài nguyên.** Lệnh này chỉ xóa binding. Dùng destroy qua công cụ sở hữu resource hoặc quy trình cleanup đúng.

**Apply destroy mà không review.** Có thể xóa nhầm database, bucket, backup hoặc tài nguyên dùng chung. Tạo saved destroy plan và kiểm tra từng resource.

**Xóa backend trước khi cleanup xong.** Mất state và bằng chứng trong lúc resource vẫn còn. Giữ backend cho đến khi inventory xác nhận hoàn tất.

**Bỏ qua tài nguyên phụ trợ.** IP, NAT, snapshot, log và volume detach có thể tiếp tục tính phí. Dùng inventory và cost check sau cleanup.

**Coi backup job thành công là restore thành công.** Chỉ diễn tập restore mới xác minh được khả năng truy cập, giải mã và sử dụng state/dữ liệu.

**Chạy lại destroy plan cũ sau thất bại một phần.** State và hạ tầng có thể đã thay đổi. Kiểm tra actual state rồi tạo plan mới.

**Gỡ prevent_destroy hoặc deletion protection hàng loạt.** Bảo vệ có thể đang ngăn xóa dữ liệu quan trọng. Chỉ gỡ theo từng resource với owner, backup và approval phù hợp.

## 23. Ghi nhớ

Khả năng phục hồi state và khả năng thu hồi tài nguyên là hai phần của vận hành IaC có trách nhiệm. State backup cần được bảo vệ, có thể khôi phục và được đối chiếu với remote identity. Sau restore, refresh-only plan và normal plan giúp phát hiện sai lệch trước khi apply. Cleanup cần inventory đầy đủ, destroy plan được review, xử lý lỗi từng phần và xác minh cloud inventory ngoài state.

Hãy thực hành trong sandbox, giữ backend tách khỏi resource thử nghiệm, không dùng force để vượt kiểm tra state, không nhầm state rm với destroy và không xóa backup hoặc khóa còn cần thiết. Chỉ kết thúc môi trường khi state, cloud inventory, dữ liệu, chi phí và bằng chứng đều đã được kiểm tra. Khi quy trình này được diễn tập định kỳ, nhóm có thể chứng minh rằng mình vừa khôi phục được khả năng quản lý, vừa thu hồi sạch tài nguyên thử nghiệm mà không ảnh hưởng hệ thống khác.
