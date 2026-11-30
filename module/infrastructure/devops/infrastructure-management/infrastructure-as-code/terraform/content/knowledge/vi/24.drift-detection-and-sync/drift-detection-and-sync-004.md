# Hiểu ảnh hưởng của -refresh=false tới độ tin cậy của kế hoạch

Terraform lập kế hoạch dựa trên cấu hình HCL, state hiện có và thông tin mà provider đọc được từ hệ thống đích. Theo mặc định, `terraform plan` refresh các resource đang được quản lý trước khi tính toán thay đổi. Bước refresh giúp Terraform phát hiện những khác biệt do người vận hành, controller hoặc hệ thống khác tạo ra bên ngoài Terraform.

Tùy chọn `-refresh=false` bỏ qua bước refresh các resource đã được quản lý trong state khi lập kế hoạch. Khi đó Terraform phải dựa nhiều hơn vào dữ liệu state đã ghi nhận từ lần chạy trước. Nếu hạ tầng thực tế đã thay đổi, plan có thể không phản ánh đúng tình trạng hiện tại và có thể bỏ sót drift. Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, hiểu giới hạn này là điều cần thiết để đánh giá độ tin cậy của plan, nhất là trước khi review hoặc triển khai production.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vai trò của refresh trong quy trình `terraform plan`.
- Mô tả `-refresh=false` thay đổi nguồn dữ liệu đầu vào của plan như thế nào.
- Nhận diện drift có thể bị bỏ sót khi dùng state cũ.
- Phân biệt `-refresh=false` với refresh-only mode và `ignore_changes`.
- Đánh giá tác động tới plan, saved plan, apply và quy trình CI/CD.
- Xác định trường hợp chẩn đoán hạn chế có thể dùng `-refresh=false`.
- Chọn quy trình refresh và reconcile phù hợp khi phát hiện drift.

## 1. Ba nguồn dữ liệu Terraform dùng để lập kế hoạch

Terraform cần kết hợp ba nguồn thông tin:

1. **Cấu hình (configuration):** HCL mô tả trạng thái mong muốn, bao gồm resource, module, biến, lifecycle và dependency.
2. **State:** dữ liệu Terraform đã ghi nhận về resource address, định danh từ provider và các thuộc tính của resource.
3. **Trạng thái thực tế (remote objects):** các resource đang tồn tại trên cloud hoặc hệ thống đích tại thời điểm provider đọc chúng.

Một plan đáng tin cậy cần đối chiếu cấu hình với state đã được cập nhật bằng thông tin thực tế mới nhất có thể lấy được từ provider.

| Nguồn | Ví dụ | Vai trò trong plan |
| --- | --- | --- |
| HCL configuration | `instance_type = "t3.small"` | Mô tả giá trị mong muốn. |
| Terraform state | `instance_type = "t3.small"` được ghi ở lần apply trước | Cho biết Terraform đang ghi nhận điều gì. |
| Remote object | Instance hiện đang là `t3.large` sau khi sửa ngoài Terraform | Cho biết tình trạng thực tế mà provider đọc được khi refresh. |

Nếu state và cấu hình giống nhau nhưng remote object đã đổi, chỉ nhìn hai nguồn đầu sẽ không phát hiện được khác biệt đó. Đây là tình huống `-refresh=false` có thể che khuất.

## 2. Refresh mặc định diễn ra như thế nào?

Khi chạy `terraform plan` thông thường, Terraform gọi provider để đọc trạng thái hiện tại của các resource đang được quản lý. Terraform dùng kết quả đọc này để cập nhật bản state làm việc trong quá trình lập kế hoạch, sau đó so sánh với cấu hình mong muốn để tính ra các hành động.

Quy trình khái quát:

```mermaid
flowchart TD
    A[HCL configuration] --> D[Terraform plan]
    B[Existing state] --> D
    C[Remote resources] --> E[Provider refresh]
    E --> D
    D --> F[Compare desired and refreshed state]
    F --> G[Create / update / destroy / replace]
    G --> H[Review plan]
```

Refresh giúp phát hiện:

- Resource bị thay đổi thuộc tính ngoài Terraform.
- Resource bị xóa thủ công hoặc không còn tồn tại.
- Thuộc tính được provider đọc lại có giá trị khác state.
- Một số thay đổi về định danh hoặc metadata mà provider có thể quan sát.

`terraform plan` thông thường không đồng nghĩa với việc áp dụng thay đổi lên remote infrastructure. Plan đọc dữ liệu và tính toán hành động; state mới được ghi bền vững theo quy trình apply phù hợp. Vì vậy, refresh trong plan giúp đánh giá hiện trạng mà không tự ý sửa hạ tầng.

## 3. -refresh=false bỏ qua điều gì?

Ví dụ:

```bash
terraform plan -refresh=false
```

Tùy chọn này yêu cầu Terraform bỏ qua bước refresh các resource đang được quản lý trong state trước khi tính toán plan. Terraform sử dụng các giá trị đã ghi trong state làm cơ sở cho những resource đó.

Điều này có nghĩa:

- Terraform không kiểm tra đầy đủ các managed resource xem chúng đã bị thay đổi bên ngoài hay chưa.
- State cũ có thể không còn phản ánh remote object.
- Plan có thể báo không có thay đổi dù hạ tầng thực tế đã drift.
- Các giá trị computed hoặc dependency dựa trên state cũ có thể làm plan thiếu thông tin mới.
- Kết quả không phù hợp để kết luận rằng môi trường đang đồng bộ với HCL.

`-refresh=false` không phải chế độ offline tuyệt đối. Terraform vẫn có thể cần tương tác với provider cho các hoạt động lập kế hoạch khác, chẳng hạn đọc data source khi cần và có đủ đầu vào. Tùy chọn này tập trung vào việc bỏ refresh các managed resource, không có nghĩa mọi lệnh gọi API hoặc mọi truy vấn provider đều bị tắt.

## 4. Ví dụ: thay đổi instance bên ngoài Terraform

Giả sử HCL khai báo:

```hcl
resource "aws_instance" "application" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
```

State cũng ghi nhận `instance_type = "t3.small"`. Sau đó, một operator đổi instance type trực tiếp trong cloud console thành `t3.large`.

<table>
  <thead>
    <tr><th>Nguồn</th><th>Giá trị</th></tr>
  </thead>
  <tbody>
    <tr><td>HCL</td><td>`t3.small`</td></tr>
    <tr><td>State cũ</td><td>`t3.small`</td></tr>
    <tr><td>Remote object</td><td>`t3.large`</td></tr>
  </tbody>
</table>

Với plan mặc định, provider refresh instance và đọc được `t3.large`. Terraform có thể đề xuất đưa thuộc tính trở lại `t3.small` theo HCL (hành động cụ thể còn phụ thuộc schema và khả năng update/replace của resource).

Với `terraform plan -refresh=false`, Terraform không đọc lại managed instance trong bước refresh. State vẫn ghi `t3.small`, giống HCL, nên plan có thể báo không có thay đổi. Plan này đã bỏ qua drift `t3.large` đang tồn tại trên cloud.

Đây là một false negative: kết quả plan trông có vẻ sạch nhưng không phản ánh đúng hạ tầng.

## 5. Ví dụ: resource bị xóa bên ngoài Terraform

Giả sử state ghi nhận một bucket hoặc instance đang tồn tại, HCL vẫn khai báo resource đó. Một operator xóa resource trực tiếp trên cloud.

Khi refresh mặc định, provider có thể xác nhận resource không còn tồn tại. Terraform sẽ tính toán hành động để đưa môi trường về cấu hình, thường là đề xuất tạo lại resource nếu cấu hình vẫn còn.

Khi dùng `-refresh=false`, state vẫn cho Terraform biết resource từng tồn tại. Nếu HCL không thay đổi, plan có thể không phát hiện resource đã bị xóa và có thể bỏ qua việc cần tạo lại.

Nếu resource bị xóa là dependency của resource khác, dữ liệu state cũ cũng có thể khiến các tham chiếu và kế hoạch liên quan không phản ánh đầy đủ hiện trạng.

## 6. Những loại drift có thể bị bỏ sót

`-refresh=false` làm giảm khả năng phát hiện mọi thay đổi mà provider chỉ có thể biết bằng cách đọc remote object.

| Tình huống drift | Refresh mặc định | Với `-refresh=false` |
| --- | --- | --- |
| Operator đổi thuộc tính resource | Provider có cơ hội đọc giá trị mới | Có thể tiếp tục dùng giá trị cũ trong state |
| Resource bị xóa ngoài Terraform | Provider có thể phát hiện không còn resource | Có thể vẫn xem resource như còn tồn tại |
| Resource bị thay đổi metadata/tag | Có thể phát hiện nếu provider đọc thuộc tính đó | Có thể bỏ qua thay đổi mới |
| Resource bị thay đổi cấu hình bảo mật | Có thể phát hiện nếu schema/provider đọc được | Có thể không nhận ra drift bảo mật |
| Resource được thay đổi bởi controller/autoscaler | Có thể quan sát giá trị hiện tại | Có thể dựa trên giá trị cũ và đưa ra plan không đầy đủ |
| Thuộc tính computed thay đổi | Có thể cập nhật dữ liệu đọc từ provider | Có thể tiếp tục dùng computed value cũ |

Khả năng phát hiện drift vẫn phụ thuộc provider và API. Ngay cả khi refresh bật, Terraform chỉ phát hiện những thuộc tính mà provider đọc và biểu diễn được. `-refresh=false` còn loại bỏ bước kiểm tra đó đối với managed resource.

## 7. Tác động tới độ tin cậy của plan

Plan với refresh bị tắt có thể không phản ánh trạng thái thực tế theo nhiều cách:

- **Bỏ sót drift:** không hiển thị thay đổi đã xảy ra ngoài Terraform.
- **Đề xuất thay đổi không còn cần thiết:** state cũ khác remote object, khiến hành động được tính từ dữ liệu lỗi thời.
- **Thiếu thông tin để đánh giá dependency:** thuộc tính từ resource khác có thể không còn đúng.
- **Sai đánh giá rủi ro:** reviewer không nhìn thấy thay đổi thực tế về network, IAM, encryption, sizing hoặc availability.
- **Tăng nguy cơ thay đổi ngoài ý muốn:** apply một plan dựa trên giả định không còn đúng có thể gây lỗi vận hành hoặc replacement.

Vì vậy, “No changes” từ một plan có `-refresh=false` chỉ cho biết Terraform không tìm thấy thay đổi dựa trên cấu hình và state hiện có theo chế độ đó. Nó không chứng minh remote infrastructure đang đồng bộ.

## 8. So sánh plan mặc định và plan với -refresh=false

| Tiêu chí | `terraform plan` | `terraform plan -refresh=false` |
| --- | --- | --- |
| Refresh managed resource | Có, theo mặc định | Bỏ qua |
| Phát hiện drift từ remote object | Có thể phát hiện theo dữ liệu provider đọc được | Có thể bỏ sót |
| Dữ liệu làm cơ sở | HCL, state và kết quả refresh | HCL và state hiện có cho managed resource |
| Độ tin cậy để review thay đổi môi trường | Cao hơn khi provider/API đọc được đầy đủ | Thấp hơn nếu có khả năng state đã cũ |
| Phù hợp cho drift detection | Có | Không |
| Dùng làm plan cuối trước production | Thông thường là lựa chọn cần thiết | Không nên |

Refresh mặc định không bảo đảm phát hiện mọi vấn đề, nhưng nó là cơ chế cần thiết để plan có cơ hội đối chiếu state với remote infrastructure.

## 9. -refresh=false không phải công cụ sửa drift

Một hiểu lầm phổ biến là dùng `-refresh=false` để “giữ nguyên hạ tầng” hoặc tránh Terraform thay đổi resource. Thực tế, tùy chọn này chỉ bỏ qua bước refresh khi lập kế hoạch; nó không phải chính sách bảo vệ resource khỏi thay đổi.

Nếu HCL khác state, Terraform vẫn có thể đề xuất thay đổi dựa trên state cũ. Nếu remote object đã drift, plan có thể không phát hiện và vẫn đề xuất hành động không phù hợp với hiện trạng.

Không dùng `-refresh=false` để thay thế:

- `lifecycle.ignore_changes` khi có thuộc tính được chủ đích giao cho hệ thống khác quản lý.
- `terraform plan -refresh-only` khi cần xem state sẽ được cập nhật thế nào theo remote object.
- Quy trình drift detection định kỳ.
- Quy trình review/approval trước apply.
- Cơ chế state backup và locking.

## 10. Phân biệt -refresh=false với ignore_changes

`-refresh=false` tác động tới quá trình đọc managed resource trước khi plan. `ignore_changes` là lifecycle rule khai báo trong resource block để Terraform bỏ qua một số thuộc tính khi so sánh thay đổi theo cấu hình trong các lần update phù hợp.

Ví dụ:

```hcl
resource "aws_autoscaling_group" "application" {
  min_size         = 2
  max_size         = 10
  desired_capacity = 3

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Trong ví dụ, nhóm chủ đích giao quyền điều chỉnh `desired_capacity` cho autoscaler. Terraform vẫn có thể refresh resource và quan sát giá trị hiện tại; lifecycle rule xác định thuộc tính nào không nên bị Terraform điều chỉnh theo cấu hình trong những lần update tương ứng.

| Tiêu chí | `-refresh=false` | `ignore_changes` |
| --- | --- | --- |
| Phạm vi | Một lần chạy plan/apply có tùy chọn | Một resource block và các thuộc tính được khai báo |
| Refresh remote resource | Bỏ qua bước refresh managed resource | Vẫn có thể refresh bình thường |
| Ý định | Dùng state hiện có mà không refresh resource | Giao quyền quản lý một số thuộc tính cho hệ thống khác |
| Drift detection | Có thể bỏ sót drift rộng hơn | Vẫn có thể quan sát remote state, nhưng bỏ qua thay đổi thuộc tính được chỉ định trong diff quản lý |
| Tính lâu dài | Tùy chọn của lần chạy | Chính sách trong cấu hình |

Không dùng `ignore_changes` quá rộng để che giấu drift bảo mật hoặc thay đổi ngoài dự kiến. Chỉ ignore thuộc tính có owner rõ ràng và có cơ chế kiểm soát riêng.

## 11. Phân biệt -refresh=false với refresh-only mode

Refresh-only mode dùng để đánh giá hoặc cập nhật state theo trạng thái hiện tại của remote object mà không yêu cầu Terraform thay đổi remote infrastructure để khớp HCL.

Tạo refresh-only plan:

```bash
terraform plan -refresh-only -out=refresh.tfplan
```

Review plan rồi apply để ghi nhận các giá trị đã refresh vào state:

```bash
terraform show refresh.tfplan
terraform apply refresh.tfplan
```

Refresh-only mode hữu ích khi nhóm chấp nhận một số thay đổi bên ngoài và muốn state ghi nhận tình trạng thực tế. Sau đó cần quyết định có cập nhật HCL để phản ánh trạng thái mới hay không.

| Tiêu chí | `-refresh=false` | `-refresh-only` |
| --- | --- | --- |
| Refresh remote managed resource | Bỏ qua | Thực hiện |
| Mục tiêu | Lập plan dựa trên state đã có | Lập kế hoạch cập nhật state theo remote object |
| Thay đổi remote infrastructure | Không phải mục tiêu của refresh | Không đề xuất thay đổi remote resource để khớp HCL |
| State sau apply | Không tự đồng bộ drift đã bỏ qua | Ghi nhận các thay đổi được refresh vào state |
| Dùng khi | Chẩn đoán hạn chế với state đã biết là đủ mới | Đồng bộ state sau thay đổi ngoài Terraform được chấp nhận |

`terraform refresh` là lệnh cũ có thể thay đổi state trực tiếp; quy trình refresh-only plan/apply cho phép review trước và là cách nên dùng trong workflow hiện đại.

## 12. Data source vẫn có thể được đọc

Không nên hiểu `-refresh=false` là Terraform sẽ không gọi provider hoặc không truy cập API. Data source có quy tắc đọc riêng trong quá trình plan.

Ví dụ:

```hcl
data "aws_ami" "application" {
  most_recent = true

  owners = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }
}
```

Terraform có thể cần đọc data source để lấy AMI phù hợp trong quá trình lập kế hoạch nếu các đầu vào đã biết. Vì vậy, một plan dùng `-refresh=false` vẫn có thể tương tác với provider và hệ thống đích.

Nếu data source phụ thuộc vào giá trị chưa biết cho tới apply, việc đọc có thể bị trì hoãn. Cần đọc output plan và hiểu nguồn dữ liệu nào đã được đọc, nguồn nào chưa.

Tùy chọn này không phải chế độ offline, không bảo đảm tránh API rate limit và không bảo đảm plan chạy được khi provider/backend gặp sự cố.

## 13. Khi nào có thể cân nhắc -refresh=false?

Một số tình huống hạn chế có thể cân nhắc:

- Chẩn đoán nhanh một khác biệt cấu hình trong môi trường lab mà người vận hành biết state vừa được xác nhận.
- So sánh hành vi của plan có refresh và không refresh để hiểu nguồn gốc một thay đổi.
- Điều tra vấn đề provider read trong một môi trường thử nghiệm, với mục tiêu tạo thông tin chẩn đoán chứ không phê duyệt triển khai.
- Giảm các lần đọc managed resource trong một thao tác tạm thời đã có đánh giá rõ ràng về tính đầy đủ của state.

Ngay cả trong những trường hợp này, cần ghi rõ plan được tạo với refresh disabled và không dùng nó như bằng chứng rằng môi trường đã đồng bộ.

Không nên dùng `-refresh=false` khi:

- Chuẩn bị apply production.
- Thực hiện drift detection hoặc audit định kỳ.
- Có thay đổi ngoài Terraform kể từ lần apply/refresh gần nhất.
- Vừa khôi phục state hoặc chuyển backend.
- Resource có rủi ro cao về IAM, network, encryption, database hoặc availability.
- Nhiều hệ thống cùng có quyền thay đổi resource.
- Reviewer cần xác nhận chính xác tác động lên hạ tầng thực tế.

## 14. Tác động tới saved plan và apply

Saved plan chứa kết quả tính toán tại thời điểm plan được tạo, cùng thông tin state và các quyết định liên quan. Nếu plan được tạo với `-refresh=false`, các managed resource chưa được refresh trước khi tính toán. Khi apply saved plan đó, Terraform thực hiện những hành động đã được ghi trong plan; nó không tự chạy lại một vòng refresh và lập kế hoạch mới để bù cho dữ liệu đã bị bỏ qua.

Ví dụ:

```bash
# Plan này không refresh managed resources
terraform plan -refresh=false -out=fast.tfplan

# Hiển thị plan đã lưu
terraform show fast.tfplan

# Apply đúng nội dung plan đã lưu
terraform apply fast.tfplan
```

Ví dụ trên minh họa hành vi, không phải khuyến nghị dùng trong production. Nếu remote object thay đổi sau khi plan được tạo, saved plan có thể không còn phản ánh hiện trạng. Terraform có một số kiểm tra tính hợp lệ của state/plan, nhưng các kiểm tra đó không thay thế việc refresh remote resource ngay trước khi review và triển khai.

Với production:

1. Tạo plan mới với refresh mặc định.
2. Review plan và xác minh backend/workspace/account.
3. Lưu saved plan nếu cần approval.
4. Apply đúng saved plan đã review trong cùng context.
5. Nếu có thay đổi ngoài Terraform hoặc plan đã cũ, tạo plan mới và review lại.

Không dùng saved plan tạo bằng `-refresh=false` làm artifact phê duyệt production chỉ vì plan hiển thị ít thay đổi.

## 15. Quan hệ với -target và các tùy chọn khác

`-target` giới hạn một phần graph được xử lý, còn `-refresh=false` bỏ qua refresh managed resource. Hai tùy chọn có mục đích khác nhau và có thể làm plan thiếu góc nhìn nếu dùng không cẩn thận.

| Tùy chọn | Mục đích | Rủi ro cần hiểu |
| --- | --- | --- |
| `-refresh=false` | Không refresh managed resource trước plan | Có thể bỏ sót drift và dùng state cũ. |
| `-target=ADDRESS` | Tập trung plan vào một địa chỉ và dependency liên quan | Kết quả không phản ánh toàn bộ cấu hình. |
| `-replace=ADDRESS` | Yêu cầu thay thế resource cụ thể | Có thể tạo downtime hoặc chi phí mới. |
| `-refresh-only` | Lập plan cập nhật state theo remote object | Cần review và quyết định có chấp nhận drift không. |

Không kết hợp các tùy chọn chỉ để làm plan ngắn hơn mà bỏ qua ý nghĩa của từng chế độ. Với một thay đổi bình thường, ưu tiên plan đầy đủ, có refresh và không giới hạn target.

## 16. Quy trình phát hiện và xử lý drift

Khi nghi ngờ drift, thực hiện quy trình:

1. Xác nhận đúng root module, backend, workspace và cloud identity.
2. Chạy `terraform plan` với refresh mặc định.
3. Xác định resource và thuộc tính bị thay đổi.
4. Kiểm tra audit log, cloud activity log, controller hoặc người vận hành tạo thay đổi.
5. Xác định thay đổi đó được chấp nhận hay cần hoàn nguyên.
6. Nếu chấp nhận remote state, tạo refresh-only plan và review.
7. Apply refresh-only plan để cập nhật state khi được phê duyệt.
8. Cập nhật HCL để phản ánh trạng thái mong muốn mới nếu thay đổi được chấp nhận lâu dài.
9. Nếu không chấp nhận drift, dùng plan mặc định để đánh giá cách đưa remote resource về HCL.
10. Apply plan đã review và chạy plan mới để xác nhận hội tụ.

```mermaid
flowchart TD
    A[Phát hiện thay đổi ngoài Terraform] --> B[Plan mặc định có refresh]
    B --> C{Thay đổi có được chấp nhận?}
    C -->|Có| D[Refresh-only plan]
    D --> E[Review và apply refresh-only]
    E --> F[Cập nhật HCL nếu cần]
    C -->|Không| G[Plan đưa remote về cấu hình]
    G --> H[Review tác động]
    H --> I[Apply có kiểm soát]
    F --> J[Plan mặc định xác nhận hội tụ]
    I --> J
```

Không dùng `-refresh=false` làm bước đầu tiên trong quy trình drift detection vì nó có thể che giấu chính khác biệt cần tìm.

## 17. Quy trình CI/CD để giữ plan đáng tin cậy

Pipeline triển khai nên giữ refresh mặc định ở bước tạo plan. Có thể đặt chính sách rõ ràng để ngăn biến môi trường hoặc cấu hình CLI vô tình thêm `-refresh=false`.

Checklist pipeline:

- Xác định đúng commit, root module và môi trường.
- Khởi tạo đúng backend và workspace.
- Xác thực cloud identity và quyền provider.
- Dùng state locking/concurrency phù hợp.
- Chạy plan với refresh mặc định.
- Lưu plan và log an toàn; plan có thể chứa dữ liệu nhạy cảm.
- Review create/update/destroy/replace và drift.
- Apply đúng saved plan đã phê duyệt.
- Tạo plan mới nếu có thay đổi ngoài Terraform giữa lúc review và apply.
- Ghi lại phiên bản Terraform/provider, commit, workspace, thời gian và người phê duyệt.

Kiểm tra các thiết lập như `TF_CLI_ARGS` hoặc `TF_CLI_ARGS_plan` trong môi trường chạy. Các biến này có thể tự thêm tùy chọn vào lệnh Terraform. Nếu một pipeline vô tình có `-refresh=false`, reviewer có thể không nhận ra plan được tạo từ state cũ.

Không đặt `-refresh=false` làm default trong alias hoặc wrapper dùng chung cho toàn nhóm. Nếu cần một thao tác chẩn đoán đặc biệt, hãy đặt tùy chọn ngay tại lệnh, ghi nhận lý do và không dùng artifact đó cho approval/apply production.

## 18. Hiệu năng và chi phí của refresh

Refresh có thể làm plan lâu hơn vì Terraform cần gọi provider để đọc nhiều resource. Với môi trường lớn, API có rate limit hoặc provider đọc chậm, thời gian plan có thể tăng đáng kể.

Tuy nhiên, bỏ refresh đánh đổi độ đầy đủ của thông tin để lấy tốc độ. Nếu dùng kết quả thiếu dữ liệu để review hoặc apply, chi phí của một thay đổi sai có thể lớn hơn nhiều so với thời gian đọc API.

Trước khi cân nhắc `-refresh=false`, hãy xem các cách cải thiện an toàn hơn:

- Tách state theo ranh giới quản lý và vòng đời phù hợp.
- Giảm số resource không cần thiết trong root module.
- Tối ưu provider/API và giới hạn concurrency hợp lý.
- Dùng cache hoặc data source phù hợp nếu provider hỗ trợ và semantics cho phép.
- Xử lý lỗi API, timeout và rate limit ở nguyên nhân gốc.
- Chạy drift detection theo lịch và quy trình review riêng.

Không dùng `-target` hoặc `-refresh=false` thường xuyên như cách thay thế thiết kế state tốt.

## 19. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Plan báo `No changes` nhưng cloud console khác HCL | Plan được chạy với `-refresh=false` hoặc provider không đọc được thuộc tính | Chạy plan mặc định và kiểm tra provider read. |
| Drift không xuất hiện trong plan | Managed resource không được refresh | Tạo plan mới với refresh mặc định. |
| Apply theo saved plan tạo kết quả bất ngờ | Saved plan được tạo từ state cũ hoặc remote đã thay đổi sau plan | Dừng promotion, tạo plan mới và review lại. |
| Plan chậm do refresh | Nhiều resource hoặc API/provider chậm | Điều tra API, state boundary và concurrency trước khi tắt refresh. |
| Data source vẫn gọi API khi dùng `-refresh=false` | Tùy chọn không tắt toàn bộ provider interaction | Đọc log và phân biệt data source read với managed resource refresh. |
| Dùng `ignore_changes` nhưng drift vẫn được thấy ở thuộc tính khác | Ignore chỉ áp dụng các thuộc tính được liệt kê | Xác minh ownership và phạm vi ignore cụ thể. |
| State cũ sau thay đổi ngoài Terraform | Chưa refresh/apply refresh-only hoặc chưa reconcile | Chạy plan mặc định; chọn refresh-only nếu chấp nhận remote change. |
| CI luôn tạo plan không refresh | `TF_CLI_ARGS_plan`, wrapper hoặc alias tự thêm flag | Kiểm tra pipeline environment và loại bỏ flag khỏi luồng production. |

## 20. Bài thực hành

Mục tiêu là quan sát sự khác biệt giữa plan mặc định và plan với `-refresh=false` khi một thuộc tính resource bị thay đổi ngoài Terraform. Thực hành trong tài khoản lab có quyền giới hạn; không làm trên production.

Ví dụ cấu hình AWS S3 bucket:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "lab" {
  bucket = "replace-with-unique-lab-bucket-name"

  tags = {
    Environment = "lab"
    Owner       = "terraform"
  }
}
```

Thực hiện:

1. Khởi tạo backend/state riêng cho lab và chạy `terraform init`.
2. Chạy `terraform plan` rồi apply để tạo bucket thử nghiệm.
3. Thay đổi tag `Owner` trực tiếp trong cloud console từ `terraform` thành `console`.
4. Chạy `terraform plan` mặc định và quan sát drift được phát hiện.
5. Chạy `terraform plan -refresh=false` và so sánh kết quả; ghi rõ vì sao plan có thể không hiển thị thay đổi tag ngoài Terraform.
6. Không apply plan tạo bằng `-refresh=false`; đây chỉ là phép so sánh chẩn đoán.
7. Chạy `terraform plan -refresh-only` để xem state sẽ được cập nhật theo remote object như thế nào.
8. Nếu muốn chấp nhận thay đổi tag, apply refresh-only plan rồi cập nhật HCL cho phù hợp; nếu không, dùng plan mặc định để đưa tag về cấu hình mong muốn.
9. Chạy plan mặc định lần nữa để xác nhận HCL, state và remote object đã hội tụ.
10. Dùng `terraform destroy` trong state lab để dọn bucket thử nghiệm theo chính sách dữ liệu.

Nếu không có tài khoản cloud lab, có thể hoàn thành bài bằng cách phân tích tình huống giả định và lập bảng kết quả mong đợi của ba lệnh plan. Không dùng production để thử nghiệm.

## Tự kiểm tra

- Refresh mặc định giúp Terraform phát hiện điều gì trước khi lập plan?
- `-refresh=false` bỏ qua bước nào và vẫn có thể thực hiện loại truy vấn provider nào?
- Vì sao plan có thể báo `No changes` dù remote infrastructure đã drift?
- Điều gì có thể xảy ra nếu resource bị xóa ngoài Terraform nhưng plan dùng state cũ?
- `-refresh=false` khác `ignore_changes` như thế nào?
- `-refresh=false` khác refresh-only mode như thế nào?
- Vì sao saved plan tạo khi không refresh không nên dùng để phê duyệt production?
- Khi nào có thể cân nhắc `-refresh=false` cho mục đích chẩn đoán?
- Làm thế nào để xử lý drift được chấp nhận bằng refresh-only plan?
- Pipeline nên kiểm tra những thiết lập nào để tránh vô tình tắt refresh?
