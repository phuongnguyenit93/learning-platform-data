# Nhận diện nguyên nhân từ sửa tay, dịch vụ bên ngoài và chính sách tự động

Drift xuất hiện khi trạng thái hạ tầng thực tế khác với trạng thái Terraform mong đợi hoặc đã ghi nhận. Sự khác biệt có thể đến từ người vận hành sửa trực tiếp trên cloud console, một dịch vụ bên ngoài tự điều chỉnh tài nguyên, hoặc chính sách tự động thay đổi cấu hình sau khi Terraform apply. Muốn xử lý đúng, cần tìm được **ai hoặc hệ thống nào đã thay đổi thuộc tính**, thuộc tính đó thuộc quyền quản lý của ai và hành vi thay đổi có phải chủ đích hay không.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, phát hiện drift là một phần của quy trình quản lý hạ tầng có kiểm soát. Bài thuộc chương **Drift và đồng bộ**, tập trung vào cách phân loại nguyên nhân từ sửa tay, dịch vụ bên ngoài và chính sách tự động; đọc dấu hiệu trong plan và audit log; xác định nguồn có thẩm quyền; rồi chọn cách cập nhật cấu hình, state hoặc quyền sở hữu để hệ thống không liên tục sửa qua lại.

## 1. Drift là gì và Terraform nhận diện ra sao?

Drift là sự khác biệt giữa cấu hình Terraform, state và đối tượng thực tế trên nền tảng đích. Một thay đổi bên ngoài có thể làm một thuộc tính không còn giống giá trị trong cấu hình. Terraform cần đọc lại remote object để nhận biết sự khác biệt đó.

Có ba lớp cần phân biệt:

- **Configuration:** HCL mô tả trạng thái mong muốn, gồm resource arguments, module inputs và lifecycle rules.
- **State:** dữ liệu Terraform dùng để ánh xạ resource address với remote object và lưu các thuộc tính đã quan sát.
- **Remote infrastructure:** tài nguyên và thuộc tính đang thực sự tồn tại trong cloud hoặc dịch vụ đích.

Ví dụ, cấu hình khai báo số lượng instance là hai, state ghi nhận hai instance, nhưng người vận hành tăng số lượng trực tiếp trên cloud lên ba. Remote infrastructure đã khác cấu hình và state; lần plan tiếp theo có thể phát hiện sự khác biệt.

### 1.1. Ba kiểu khác biệt cần nhận biết

| Kiểu khác biệt | Ví dụ | Dấu hiệu có thể thấy |
|---|---|---|
| Thay đổi bên ngoài cấu hình | Người vận hành đổi tag hoặc security rule trên cloud | Refresh nhận thấy remote attribute khác state |
| Thay đổi cấu hình Terraform | Developer đổi instance type trong HCL | Plan thể hiện thay đổi mong muốn so với remote |
| Sai lệch hoặc thiếu mapping state | Resource bị xóa ngoài cloud, state vẫn còn mapping | Refresh cho thấy object không còn tồn tại; plan có thể đề xuất tạo lại |

Drift thường được dùng để chỉ thay đổi ngoài Terraform, nhưng khi điều tra cần phân biệt nguyên nhân bên ngoài với thay đổi do chính commit HCL tạo ra. Nếu không phân biệt, nhóm có thể quy nhầm một thay đổi hợp lệ trong pull request thành sự cố vận hành.

### 1.2. Terraform phát hiện drift trong quá trình plan

Theo mặc định, Terraform refresh thông tin resource từ provider trước khi tạo plan. Terraform so sánh remote state vừa đọc với state hiện có và cấu hình mong muốn, sau đó tính các hành động cần thiết.

Lệnh thường dùng:

```shell
terraform plan
```

Plan có thể thể hiện:

- Thuộc tính remote đã đổi ngoài Terraform.
- Resource không còn tồn tại ở nền tảng đích.
- Cấu hình HCL muốn thay đổi thuộc tính.
- Resource cần update tại chỗ hoặc replacement.
- Thay đổi phụ thuộc vào resource khác trong dependency graph.

Plan thông thường không tự sửa hạ tầng. Nó giúp người vận hành xem các hành động dự kiến trước khi apply. Tuy nhiên, plan có thể phản ánh nhiều nguồn khác nhau: drift, thay đổi HCL, provider behavior, data source mới hoặc thay đổi từ state.

Không phải mọi đối tượng được tạo bên ngoài đều tự động xuất hiện trong plan. Terraform chủ yếu refresh các resource đã được quản lý trong state. Một remote object mới chưa có mapping trong state thường cần được import hoặc được phát hiện qua inventory/data source phù hợp.

### 1.3. Refresh không đồng nghĩa với đồng bộ cấu hình

Refresh giúp Terraform đọc lại thông tin từ remote object. Nó không tự quyết định thay đổi bên ngoài là hợp lệ hay cần hoàn tác.

Hai hướng xử lý phổ biến:

- **Reconcile infrastructure:** giữ HCL làm nguồn mong muốn và apply để đưa hạ tầng về cấu hình đã khai báo.
- **Adopt external change:** xác nhận thay đổi bên ngoài là chủ đích, cập nhật HCL hoặc module input để Terraform tiếp tục quản lý theo giá trị mới.

Với trường hợp chỉ muốn cập nhật state để phản ánh remote reality mà không thay đổi hạ tầng, có thể dùng chế độ refresh-only. Đây là thao tác riêng cần review vì nó thay đổi state baseline mà Terraform sẽ dùng cho các plan sau.

## 2. Nhóm nguyên nhân thứ nhất: người vận hành sửa tay

Sửa tay xảy ra khi người dùng thay đổi tài nguyên trực tiếp qua cloud console, CLI, API hoặc một công cụ quản trị khác mà không cập nhật mã Terraform tương ứng.

Ví dụ:

- Đổi instance type để xử lý sự cố hiệu năng.
- Mở thêm inbound rule cho security group.
- Thay tag để phân loại chi phí.
- Tăng dung lượng disk từ console.
- Sửa số lượng instance trong Auto Scaling Group.
- Thay đổi policy, encryption hoặc cấu hình backup.

### 2.1. Vì sao sửa tay tạo drift?

Giả sử Terraform quản lý security group:

```hcl
resource "aws_security_group" "app" {
  name   = "application-sg"
  vpc_id = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

Một người vận hành mở thêm cổng 22 từ dải mạng quản trị bằng console. Remote security group bây giờ có thêm rule, nhưng HCL không mô tả rule này. Lần plan tiếp theo có thể đề xuất xóa rule ngoài cấu hình để đưa security group về trạng thái được khai báo.

Nếu rule được mở trong lúc xử lý sự cố, việc apply ngay có thể đóng đường truy cập mà đội vận hành vẫn cần. Trước khi reconcile, phải xác minh lý do, người thực hiện, thời hạn và người chịu trách nhiệm thay đổi.

### 2.2. Dấu hiệu nhận biết thay đổi thủ công

Một số dấu hiệu hữu ích:

- Plan hiển thị một thuộc tính thay đổi nhưng commit HCL gần nhất không sửa thuộc tính đó.
- Audit log của cloud ghi nhận thao tác từ người dùng hoặc role quản trị.
- Thời điểm thay đổi trùng với incident, ticket hoặc change request.
- Console hiện giá trị khác với giá trị trong cấu hình.
- Một resource chỉ drift ở một môi trường, dù module và input giữa các môi trường tương tự.

Không thể kết luận chỉ từ plan rằng thay đổi là thủ công. Cần đối chiếu audit trail, cloud activity log, change ticket và thông tin owner.

### 2.3. Cách xử lý sửa tay

Sau khi xác minh, chọn một trong các hướng:

1. **Thay đổi không được phê duyệt:** khôi phục cấu hình theo HCL sau khi xác nhận không còn phụ thuộc vận hành; review plan rồi apply.
2. **Thay đổi đã được phê duyệt và cần duy trì:** cập nhật HCL hoặc input variable để mô tả giá trị mới; review và apply theo quy trình.
3. **Thay đổi tạm thời để xử lý sự cố:** ghi nhận thời hạn, người chịu trách nhiệm và cách hoàn nguyên; tránh để ngoại lệ tạm thời trở thành cấu hình không được kiểm soát.
4. **Resource cần chuyển quyền sở hữu:** xác định hệ thống quản lý mới và cập nhật ranh giới quản lý Terraform.

Không dùng một lệnh apply tự động để hoàn tác mọi khác biệt trước khi biết nguyên nhân. Với thay đổi bảo mật, network, database hoặc storage, một hành động reconcile sai có thể gây gián đoạn hoặc mất dữ liệu.

## 3. Truy nguyên nguồn thay đổi bằng bằng chứng

Plan cho biết Terraform nhìn thấy khác biệt nào, nhưng thường không đủ để kết luận ai đã gây ra thay đổi. Muốn xác định nguồn, cần kết hợp nhiều nguồn bằng chứng.

### 3.1. Dùng timeline để đối chiếu

Lập timeline gồm:

- Thời điểm Terraform apply gần nhất.
- Thời điểm plan đầu tiên phát hiện drift.
- Thời điểm remote attribute thay đổi theo audit log.
- Thời điểm policy remediation hoặc controller event chạy.
- Commit hoặc release gần nhất.
- Incident, ticket hoặc change request liên quan.

Nếu remote attribute thay đổi ngay sau một policy remediation event, đó là bằng chứng đáng kiểm tra. Nếu thay đổi trùng với thao tác của một role cá nhân, cần đối chiếu ticket và người thực hiện.

### 3.2. Đối chiếu danh tính và actor

Audit log có thể ghi nhận:

- User hoặc service principal.
- IAM role hoặc workload identity.
- API action được gọi.
- Resource ID và vùng ảnh hưởng.
- Request ID hoặc correlation ID.
- Thời điểm và kết quả thao tác.

Một service role không nhất thiết là dịch vụ cloud gốc; nó có thể được dùng bởi pipeline, controller hoặc automation nội bộ. Cần đối chiếu role với hệ thống đã đăng ký và lịch chạy.

### 3.3. Dùng plan để khoanh vùng thuộc tính

Chạy plan và đọc các thuộc tính khác biệt:

```shell
terraform plan
```

Khi cần lưu lại kết quả để review:

```shell
terraform plan -out=drift-review.tfplan
terraform show -no-color drift-review.tfplan
```

Plan artifact có thể chứa dữ liệu nhạy cảm. Giới hạn quyền truy cập, thời gian lưu và cách chia sẻ. Không đưa file plan hoặc state vào log công khai.

Khi so sánh, ghi rõ:

- Resource address.
- Thuộc tính cũ trong state.
- Giá trị remote vừa refresh.
- Giá trị cấu hình mong muốn.
- Hành động Terraform đề xuất.
- Actor hoặc hệ thống có khả năng đã thay đổi thuộc tính.
- Bằng chứng và mức độ chắc chắn.

Không kết luận nguồn drift chỉ dựa trên một thuộc tính hoặc một lần plan.

## 4. Xác định nguồn có thẩm quyền cho từng resource và thuộc tính

Không phải lúc nào Terraform cũng phải sở hữu mọi field. Một hạ tầng có thể được quản lý bởi nhiều hệ thống, nhưng mỗi phần cần có ranh giới trách nhiệm rõ ràng.

Có thể chọn một trong ba mô hình:

### 4.1. Terraform là nguồn có thẩm quyền

Terraform sở hữu resource và các thuộc tính cấu hình chính. Thay đổi bên ngoài cần được phản ánh vào HCL nếu được chấp thuận, hoặc được hoàn tác qua apply nếu không được phép.

Phù hợp với:

- Network và security baseline.
- Storage encryption và access policy.
- Database configuration do platform team quản lý.
- Resource có vòng đời được kiểm soát qua pull request.

### 4.2. Dịch vụ hoặc controller sở hữu một số thuộc tính

Terraform tạo resource và cấu hình nền, còn dịch vụ khác điều chỉnh một số field trong vận hành.

Ví dụ:

- Auto Scaling sở hữu desired capacity.
- HPA sở hữu replica count.
- Policy engine sở hữu một số tag tuân thủ.
- Managed service sở hữu các giá trị computed hoặc runtime metadata.

Trong mô hình này, cần xác định rõ field nào Terraform bỏ qua hoặc chỉ đọc. Có thể dùng `ignore_changes` cho một số thuộc tính có chủ đích, nhưng cần review phạm vi và ghi nhận owner.

### 4.3. Resource được chuyển sang hệ thống quản lý khác

Nếu một resource không còn thuộc phạm vi Terraform, cần có kế hoạch chuyển ownership. Tùy tình huống, có thể:

- Chuyển resource sang module/state khác bằng quy trình state migration.
- Dùng `terraform state rm` để bỏ mapping state mà không xóa remote object, sau khi xác nhận hệ thống mới đã tiếp nhận.
- Giữ resource ngoài Terraform và dùng data source để đọc thông tin nếu chỉ cần tham chiếu.
- Dùng import để tiếp nhận lại resource nếu ownership quay về Terraform.

Không dùng `state rm` như cách xử lý drift thông thường. Lệnh này chỉ bỏ mapping khỏi state; nó không xóa resource và không giải quyết xung đột quyền sở hữu nếu hệ thống khác chưa tiếp nhận.

## 5. Chọn cách đồng bộ sau khi xác định nguyên nhân

Sau khi biết nguồn thay đổi và owner, chọn hành động phù hợp.

| Kết quả điều tra | Hành động phù hợp |
|---|---|
| Sửa tay không được phê duyệt | Xác nhận không còn phụ thuộc, review plan rồi reconcile về HCL |
| Sửa tay được phê duyệt và sẽ duy trì | Cập nhật HCL/module input, review rồi apply |
| Dịch vụ autoscaling sở hữu desired capacity | Giữ min/max và cấu hình nền trong Terraform; cân nhắc ignore_changes đúng field |
| Policy bổ sung tag bắt buộc | Đồng bộ tag trong HCL hoặc xác định ownership tag và ignore đúng phạm vi |
| Policy sửa cấu hình bảo mật | Cập nhật HCL theo policy; xác nhận policy và Terraform cùng mô tả một trạng thái |
| Resource bị xóa ngoài cloud | Xác định có cần tạo lại không; xem xét tác động và dependency trước apply |
| Resource mới được tạo bên ngoài | Xác định owner; import nếu Terraform tiếp nhận, hoặc để hệ thống khác quản lý |
| Resource chuyển sang controller khác | Chuyển ownership có kế hoạch, cập nhật state và cấu hình tương ứng |

### 5.1. Reconcile về cấu hình Terraform

Nếu Terraform là nguồn có thẩm quyền và drift không được chấp thuận, plan thông thường sẽ đề xuất đưa resource về cấu hình mong muốn.

Quy trình:

1. Xác nhận nguồn thay đổi và owner.
2. Kiểm tra resource có đang được hệ thống khác sử dụng không.
3. Đọc plan và dependency liên quan.
4. Đánh giá update, delete hoặc replacement.
5. Review và phê duyệt.
6. Apply theo quy trình.
7. Plan lại để xác nhận trạng thái ổn định.

Không apply tự động nếu drift liên quan tới security group, route, database, storage hoặc resource có thể gây gián đoạn.

### 5.2. Adopt thay đổi vào HCL

Nếu thay đổi bên ngoài được chấp thuận, cập nhật cấu hình để Terraform mô tả trạng thái mong muốn mới.

Ví dụ, security group đã được phê duyệt mở thêm HTTPS từ một CIDR mới. Cập nhật HCL, review pull request và plan để xác nhận Terraform không còn muốn xóa rule đó.

Không sửa state bằng tay để làm cho plan biến mất trong khi HCL vẫn mô tả giá trị cũ. State không phải nơi duy trì cấu hình mong muốn; HCL và module inputs mới là nguồn khai báo.

### 5.3. Refresh-only khi cần cập nhật state baseline

Nếu remote change được chấp nhận và mục tiêu là cập nhật state để phản ánh remote reality mà không thay đổi hạ tầng, có thể tạo refresh-only plan:

```shell
terraform plan -refresh-only
```

Sau khi review, dùng:

```shell
terraform apply -refresh-only
```

Refresh-only apply cập nhật state theo thông tin provider đọc từ remote objects; nó không thực hiện các thay đổi cấu hình hạ tầng mà một normal apply sẽ đề xuất.

Trước khi dùng, cần hiểu rằng state baseline mới sẽ được dùng trong các lần plan sau. Nếu HCL vẫn khai báo giá trị cũ, một normal plan sau đó vẫn có thể đề xuất đưa hạ tầng về giá trị HCL. Refresh-only không thay thế việc cập nhật cấu hình hoặc xác định ownership.

## 6. Dùng lifecycle ignore_changes có chủ đích

`ignore_changes` cho phép Terraform bỏ qua một số thay đổi thuộc tính khi lập kế hoạch update cho resource. Đây là cơ chế phù hợp khi một hệ thống bên ngoài được giao quyền quản lý một thuộc tính cụ thể.

Ví dụ:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 8
  desired_capacity    = 2
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Trong ví dụ, Terraform vẫn quản lý Auto Scaling Group và các thuộc tính khác. Nó bỏ qua khác biệt của `desired_capacity` để dịch vụ scaling có thể điều chỉnh theo tải.

### 6.1. Khi nào nên dùng?

Chỉ dùng ignore_changes khi:

- Thuộc tính thực sự được hệ thống khác quản lý.
- Owner và trách nhiệm thay đổi đã được xác định.
- Việc bỏ qua drift không tạo ra rủi ro bảo mật hoặc tuân thủ.
- Có cách giám sát thuộc tính đó ở hệ thống có thẩm quyền.
- Nhóm hiểu cách cấu hình ban đầu và các lần update tiếp theo được xử lý.

### 6.2. Rủi ro khi dùng quá rộng

Nếu bỏ qua cả map tags, Terraform có thể không phát hiện một số thay đổi tag mà nhóm cần kiểm soát. Nếu dùng ignore_changes cho nhiều thuộc tính, plan có thể trông ổn định trong khi remote configuration đã lệch khỏi yêu cầu.

Không dùng `ignore_changes = all` để che mọi drift trừ khi resource được thiết kế rõ ràng chỉ để tạo ban đầu và chuyển toàn bộ quyền quản lý cho hệ thống khác. Cách đó làm giảm khả năng Terraform phát hiện thay đổi về sau.

`ignore_changes` không phải cơ chế phân quyền API. Người hoặc service khác vẫn cần quyền thay đổi resource trên cloud; lifecycle rule chỉ ảnh hưởng cách Terraform lập kế hoạch.

## 7. Ngăn vòng lặp drift giữa Terraform và automation

Vòng lặp drift xảy ra khi Terraform và một hệ thống tự động liên tục ghi đè cùng một thuộc tính.

Ví dụ:

```mermaid
flowchart TD
    A["Terraform apply: desired_capacity = 2"]
    B["Autoscaling tăng desired_capacity = 4"]
    C["Terraform plan phát hiện khác biệt"]
    D["Terraform apply đặt lại desired_capacity = 2"]
    E["Autoscaling tăng lại desired_capacity = 4"]
    A --> B --> C --> D --> E --> B
```

Để ngăn vòng lặp:

1. Xác định một owner cho mỗi thuộc tính có thể thay đổi.
2. Đưa policy và yêu cầu automation vào module interface.
3. Dùng `ignore_changes` có giới hạn nếu dịch vụ bên ngoài thực sự sở hữu field.
4. Tránh để nhiều controller cùng quản lý một resource hoặc field.
5. Theo dõi audit log để biết controller nào đã ghi thay đổi.
6. Kiểm tra plan sau khi thay đổi ownership.
7. Tài liệu hóa hành vi expected drift để đội vận hành không xử lý nhầm thành incident.

State locking của Terraform bảo vệ các thao tác ghi state giữa các tiến trình Terraform khi backend hỗ trợ. Nó không khóa API cloud và không ngăn một controller hoặc người dùng sửa resource trong lúc Terraform đang plan/apply. Cần điều phối các hệ thống bên ngoài theo cơ chế riêng.

## 8. Thiết lập quy trình phát hiện drift định kỳ

Drift có thể xuất hiện nhiều giờ hoặc nhiều ngày sau lần apply. Vì vậy, nhóm nên phát hiện định kỳ thay vì chỉ chờ một lần triển khai tiếp theo.

Một quy trình có thể gồm:

- Chạy plan theo lịch trên từng root module và workspace.
- Dùng cùng backend, provider lock file và module source đã review.
- Lưu plan/log ở nơi có kiểm soát truy cập.
- Phân loại thay đổi theo resource, thuộc tính và môi trường.
- Gửi cảnh báo tới owner khi phát hiện thay đổi ngoài dự kiến.
- Liên kết kết quả với audit log, ticket hoặc automation event.
- Theo dõi thời gian từ lúc drift xuất hiện tới lúc được xử lý.
- Không tự apply mọi plan phát hiện drift nếu chưa có policy phê duyệt rõ.

### 8.1. Dùng exit code để phân loại kết quả plan

Trong automation, có thể dùng:

```shell
terraform plan -detailed-exitcode
```

Các mã kết quả thường dùng:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công và không có thay đổi cần thực hiện |
| `1` | Lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi |

Exit code `2` không đồng nghĩa chắc chắn có drift. Nó cũng có thể xuất phát từ thay đổi HCL hoặc dependency. Pipeline cần đọc plan output hoặc dữ liệu plan để phân loại nguyên nhân trước khi mở incident hay tạo yêu cầu phê duyệt.

### 8.2. Refresh-only plan trong lịch kiểm tra

Nếu mục tiêu là quan sát các thay đổi bên ngoài mà không lập kế hoạch reconcile hạ tầng, có thể dùng:

```shell
terraform plan -refresh-only
```

Kết quả này giúp review các khác biệt giữa state và remote objects. Không tự động apply refresh-only plan nếu chưa xác nhận thay đổi đó là hợp lệ và cần cập nhật state baseline.

### 8.3. Bảo vệ plan và log

Plan, state và log có thể chứa tên resource nội bộ, cấu hình network, output nhạy cảm hoặc dữ liệu secret. Quy trình drift detection cần:

- Giới hạn quyền đọc artifact.
- Không gửi toàn bộ plan vào kênh công khai.
- Đặt thời gian lưu phù hợp.
- Che hoặc hạn chế output nhạy cảm.
- Ghi lại commit, workspace, backend và thời điểm plan.
- Dùng plan artifact đúng nguồn khi cần apply, không tái sử dụng plan cũ sau khi remote state đã thay đổi.

## 9. Drift xuất hiện giữa plan và apply

Ngay cả khi plan vừa được review, remote infrastructure vẫn có thể thay đổi trước khi apply. Ví dụ, autoscaling điều chỉnh capacity hoặc policy remediation sửa security group trong khoảng thời gian đó.

Plan artifact được tạo từ một state snapshot và quan sát remote tại thời điểm plan. Nếu state hoặc remote objects thay đổi, Terraform có thể từ chối apply saved plan vì state đã thay đổi; trong một số tình huống, các thay đổi ngoài luồng vẫn có thể xảy ra sau khi plan được tạo.

Khi có thay đổi đáng kể giữa plan và apply:

1. Dừng sử dụng plan cũ nếu nó không còn đại diện cho trạng thái hiện tại.
2. Refresh và tạo plan mới.
3. Đối chiếu thay đổi mới với audit log hoặc controller event.
4. Review lại hành động dự kiến và phê duyệt theo quy trình.
5. Apply plan mới khi đã xác nhận.

Không giả định state lock sẽ ngăn mọi thay đổi từ cloud console hoặc automation. Lock chỉ điều phối các thao tác state của Terraform theo khả năng backend.

## 10. Lỗi thường gặp khi điều tra drift

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Plan muốn xóa tag vừa được thêm | Policy hoặc auto-tagger thêm tag ngoài HCL | Xác định tag owner; cập nhật HCL hoặc ignore đúng thuộc tính |
| Desired capacity liên tục đổi | Autoscaling và Terraform cùng quản lý field | Giao quyền desired capacity cho autoscaling và cấu hình lifecycle phù hợp |
| Plan muốn đóng security rule | Người vận hành hoặc remediation đã thay đổi rule | Đối chiếu audit log, ticket và yêu cầu bảo mật trước khi reconcile |
| Resource bị tạo lại sau khi bị xóa ngoài cloud | Resource còn trong state và HCL | Xác nhận có cần phục hồi resource hay chuyển ownership |
| Không thấy resource mới được tạo thủ công | Resource chưa có trong state | Dùng inventory/data source hoặc import sau khi xác định owner |
| Plan có exit code 2 nhưng không có drift | HCL hoặc dependency đã thay đổi | So sánh commit và plan để phân loại |
| Refresh-only làm state khác trước | Remote values được chấp nhận làm baseline mới | Xác minh HCL và owner trước khi dùng normal plan |
| Drift lặp lại sau mỗi apply | Automation khác tiếp tục sửa cùng field | Xác định một owner và xử lý xung đột reconcile |
| Không biết actor thay đổi resource | Audit log thiếu hoặc retention ngắn | Bổ sung audit, correlation và ownership metadata |
| Apply plan cũ thất bại | State thay đổi sau khi tạo plan | Refresh, tạo plan mới và review lại |

## 11. Quy trình điều tra và đồng bộ drift

Một quy trình có kiểm soát có thể thực hiện theo thứ tự:

1. **Phát hiện:** chạy plan hoặc refresh-only plan và ghi nhận resource/attribute khác biệt.
2. **Khoanh vùng:** xác định module, resource address, workspace và môi trường.
3. **Thu thập bằng chứng:** đối chiếu audit log, cloud activity, controller event, commit và change ticket.
4. **Phân loại nguồn:** sửa tay, managed service, automation/policy, thay đổi HCL hoặc state mapping.
5. **Xác định owner:** quyết định Terraform, dịch vụ ngoài hay controller chịu trách nhiệm cho resource/field.
6. **Chọn hành động:** reconcile, adopt vào HCL, refresh-only, ignore_changes có giới hạn hoặc chuyển ownership.
7. **Review tác động:** đọc plan, dependency, replacement, downtime và ảnh hưởng bảo mật/dữ liệu.
8. **Thực hiện có phê duyệt:** apply hoặc cập nhật state theo quy trình.
9. **Quan sát sau thay đổi:** chạy plan lại và kiểm tra controller/policy có tiếp tục sửa field hay không.
10. **Ghi nhận bài học:** cập nhật module contract, ownership documentation, audit và lịch drift detection.

## 12. Nhóm nguyên nhân thứ hai: dịch vụ bên ngoài tự thay đổi tài nguyên

Một số dịch vụ cloud được thiết kế để điều chỉnh thuộc tính hoặc số lượng tài nguyên trong khi vận hành. Đây là hành vi bình thường của dịch vụ, không nhất thiết là thao tác thủ công.

Ví dụ:

- Auto Scaling thay đổi số lượng EC2 instance theo tải.
- Kubernetes Horizontal Pod Autoscaler thay đổi replica count.
- Managed database tự điều chỉnh storage hoặc maintenance attributes theo cấu hình dịch vụ.
- Load balancer hoặc dịch vụ network cập nhật endpoint và địa chỉ được cấp phát.
- Backup service cập nhật metadata hoặc trạng thái backup.
- Một hệ thống triển khai khác quản lý image, replica hoặc cấu hình runtime.

### 12.1. Auto Scaling thay đổi desired capacity

Giả sử Terraform khai báo Auto Scaling Group với desired capacity bằng hai:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 6
  desired_capacity    = 2
  vpc_zone_identifier = var.subnet_ids
}
```

Khi tải tăng, chính sách scaling có thể tăng desired capacity lên bốn. Terraform refresh sẽ đọc giá trị mới; nếu HCL vẫn khai báo hai, plan có thể đề xuất đưa desired capacity trở lại hai.

Đây là xung đột quyền sở hữu: Auto Scaling cần quyền quyết định số lượng instance theo tải, trong khi Terraform đang khai báo một giá trị cố định.

Nếu Auto Scaling là hệ thống có thẩm quyền đối với desired capacity, có thể để Terraform quản lý các thuộc tính nền tảng như min/max và network, còn dịch vụ scaling quản lý desired capacity:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 6
  desired_capacity    = 2
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

`ignore_changes` yêu cầu Terraform bỏ qua khác biệt của thuộc tính được chỉ định khi lập kế hoạch update cho resource sau khi tạo. Nó không chuyển quyền quản lý resource sang dịch vụ scaling một cách tự động; nhóm vẫn phải xác định rõ dịch vụ nào chịu trách nhiệm thay đổi thuộc tính đó.

Không nên bỏ qua cả resource hoặc nhiều thuộc tính chỉ để plan không còn drift. Hãy giới hạn ignore_changes vào đúng thuộc tính do hệ thống bên ngoài quản lý và ghi rõ owner.

### 12.2. Kubernetes controller và GitOps

Trong Kubernetes, một controller như Horizontal Pod Autoscaler có thể cập nhật số replica của workload. Nếu Terraform cũng liên tục khai báo một số replica cố định, hai hệ thống có thể ghi đè giá trị của nhau.

Tương tự, một GitOps controller có thể liên tục áp dụng manifest từ repository. Nếu Terraform và GitOps cùng quản lý một resource hoặc cùng một field, chúng có thể tạo ra vòng lặp reconcile.

Nguyên tắc tổ chức:

- Xác định một hệ thống làm nguồn có thẩm quyền cho từng resource hoặc field.
- Chia ranh giới rõ giữa hạ tầng nền do Terraform quản lý và workload do GitOps/controller quản lý.
- Không để hai công cụ cùng ghi một thuộc tính nếu không có cơ chế phối hợp được thiết kế rõ.
- Nếu Terraform chỉ cần tạo cluster hoặc namespace, hãy cân nhắc để công cụ workload quản lý deployment và replica.

### 12.3. Thay đổi do managed service

Managed service có thể tự cập nhật một số thuộc tính hoặc metadata trong vòng đời vận hành. Ví dụ, nền tảng có thể gán endpoint, trạng thái maintenance, ID liên kết hoặc metadata do hệ thống cấp.

Cần phân biệt:

- **Computed attribute:** provider đọc giá trị từ remote service; HCL thường không đặt giá trị này.
- **Configurable attribute:** người vận hành có thể đặt giá trị và Terraform có thể quản lý.
- **Service-managed attribute:** dịch vụ tự quyết định giá trị trong phạm vi cấu hình hoặc policy đã khai báo.

Đọc schema và tài liệu resource để biết thuộc tính nào là computed, optional/computed hoặc cần cấu hình rõ. Không cố ghi đè một thuộc tính do dịch vụ quản lý nếu tài liệu provider nói rằng giá trị đó được dịch vụ cấp hoặc điều chỉnh.

## 13. Nhóm nguyên nhân thứ ba: chính sách tự động và công cụ remediation

Chính sách tự động có thể tác động đến resource theo hai cách chính:

- **Preventive control:** chặn thao tác không đáp ứng policy trước khi thay đổi được chấp nhận.
- **Corrective control:** sửa resource sau khi phát hiện vi phạm hoặc sau khi một thay đổi được thực hiện.

Preventive control thường tạo lỗi API hoặc lỗi apply; corrective control có thể làm resource thay đổi sau khi Terraform apply và tạo drift ở lần plan tiếp theo.

### 13.1. Chính sách gắn tag tự động

Một tổ chức có thể dùng policy hoặc automation để thêm tag `CostCenter`, `Owner` hoặc `ComplianceScope` vào resource mới. Terraform tạo resource với các tag trong HCL, sau đó hệ thống tự động bổ sung tag còn thiếu.

Nếu Terraform quản lý toàn bộ tag map và cấu hình không bao gồm tag do policy thêm, plan có thể đề xuất xóa tag đó. Ở lần apply sau, policy có thể thêm lại tag. Kết quả là một vòng lặp thay đổi lặp đi lặp lại.

Cách xử lý:

1. Xác định tag nào do Terraform đặt và tag nào do tổ chức bổ sung.
2. Nếu tag policy là yêu cầu bắt buộc, cân nhắc đưa giá trị đó vào HCL hoặc module input để hai bên thống nhất.
3. Nếu policy thực sự sở hữu một tag riêng, đánh giá ignore_changes ở phạm vi thuộc tính phù hợp.
4. Xác nhận policy không thay đổi những tag khác mà Terraform cần kiểm soát.
5. Theo dõi plan sau khi policy remediation chạy.

### 13.2. Chính sách bảo mật và cấu hình tuân thủ

Ví dụ policy tự động có thể:

- Bật encryption cho storage.
- Chặn public access.
- Bật logging hoặc monitoring.
- Áp dụng backup retention tối thiểu.
- Sửa security group để loại bỏ rule bị cấm.
- Bật một cấu hình bảo vệ trên managed database.

Nếu policy chỉ ngăn cấu hình không hợp lệ, Terraform apply có thể thất bại ngay. Nếu policy tự sửa resource sau khi tạo, Terraform có thể phát hiện drift ở lần refresh tiếp theo.

Cần xác định policy là nguồn yêu cầu bắt buộc hay chỉ là cơ chế remediation. Nếu policy là tiêu chuẩn tổ chức, nên thể hiện yêu cầu đó trong module và input validation khi có thể. Việc để Terraform liên tục áp dụng cấu hình bị policy sửa lại sẽ tạo ra plan không ổn định và khó kiểm soát.

### 13.3. Configuration management và security agent

Các công cụ như configuration management, patch management, security agent hoặc startup automation có thể thay đổi cấu hình hệ điều hành, agent, metadata hay thuộc tính cloud thông qua API.

Không phải mọi thay đổi runtime đều được provider biểu diễn thành resource attribute. Chỉ những thuộc tính nằm trong schema và được provider refresh mới có thể xuất hiện trực tiếp trong plan.

Khi drift không hiện trong Terraform, vẫn cần kiểm tra các hệ thống quan sát và audit log. Terraform không thay thế inventory, configuration management, cloud monitoring hoặc security compliance tools.

## Checklist

- [ ] Đã xác định khác biệt giữa HCL, state và remote infrastructure.
- [ ] Đã phân biệt drift bên ngoài với thay đổi cấu hình trong commit.
- [ ] Đã xác định resource address, workspace và backend liên quan.
- [ ] Đã kiểm tra audit log, actor, service role và thời điểm thay đổi.
- [ ] Đã kiểm tra event từ autoscaling, managed service, controller hoặc GitOps.
- [ ] Đã kiểm tra policy preventive và corrective.
- [ ] Đã xác định owner cho resource và từng thuộc tính có tranh chấp.
- [ ] Đã phân biệt computed attribute với configurable attribute.
- [ ] Đã quyết định reconcile, adopt, refresh-only hoặc chuyển ownership.
- [ ] `ignore_changes` chỉ áp dụng cho thuộc tính được hệ thống ngoài quản lý.
- [ ] Không apply plan chỉ để xóa drift khi chưa hiểu nguồn thay đổi.
- [ ] Đã tạo plan mới nếu remote/state thay đổi sau plan được review.
- [ ] Đã hậu kiểm sau apply hoặc refresh-only.
- [ ] Đã kiểm tra automation không tạo vòng lặp reconcile.
- [ ] Đã bảo vệ plan, state, log và audit evidence.

## Tài liệu tham khảo

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform Language: Resource Lifecycle](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
- [Terraform Language: ignore_changes](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle#ignore_changes)
- [Terraform CLI: state](https://developer.hashicorp.com/terraform/cli/commands/state)
- [Terraform Language: State](https://developer.hashicorp.com/terraform/language/state)
