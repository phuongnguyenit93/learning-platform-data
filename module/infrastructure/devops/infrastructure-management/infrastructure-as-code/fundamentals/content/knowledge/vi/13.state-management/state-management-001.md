# Phân biệt cấu hình mong muốn, tài nguyên thực và trạng thái do công cụ lưu

Khi dùng Infrastructure as Code (IaC), nhóm viết mã để mô tả hạ tầng cần có, công cụ IaC làm việc với API của nền tảng để tạo hoặc thay đổi tài nguyên, đồng thời lưu thông tin giúp nhận diện những tài nguyên mà công cụ đang quản lý. Ba phần này liên quan chặt chẽ nhưng không phải là một: **cấu hình mong muốn**, **tài nguyên thực tế** và **state do công cụ lưu**.

Nếu nhầm lẫn ba phần, người vận hành có thể nghĩ rằng sửa mã đã làm thay đổi hạ tầng, cho rằng state là bản sao đầy đủ của hệ thống đang chạy, hoặc xóa state để xử lý một lỗi mà không hiểu hậu quả. Cách hiểu đúng giúp đọc Terraform plan, xử lý configuration drift, tiếp nhận tài nguyên có sẵn và bảo vệ dữ liệu state an toàn hơn.

## Ba phần cốt lõi của một hệ thống IaC

### Cấu hình mong muốn (desired configuration)

Cấu hình mong muốn là định nghĩa mà nhóm viết trong mã IaC để mô tả tài nguyên cần có và những thuộc tính mà nhóm muốn kiểm soát. Với Terraform, cấu hình thường nằm trong các tệp `.tf` và có thể gồm resource, data source, module, variable, local, output, provider và các khối cấu hình khác.

Ví dụ:

```hcl
resource "aws_instance" "web" {
  ami           = var.web_ami_id
  instance_type = "t3.small"

  tags = {
    Name        = "web-server"
    Environment = var.environment
  }
}
```

Đoạn mã này mô tả một máy ảo AWS với image ID, loại máy và một số tag được chỉ định. Nó thể hiện ý định cấu hình của nhóm. Chỉ viết hoặc commit đoạn mã không có nghĩa máy ảo đã được tạo hay đã được cập nhật trên AWS.

Cấu hình mong muốn thường được quản lý trong Git để có lịch sử thay đổi, review và khả năng tái lập. Các giá trị thay đổi theo môi trường có thể được truyền qua biến, tệp cấu hình hoặc pipeline. Một cấu hình có thể chứa thuộc tính được tính toán khi triển khai; không phải mọi giá trị đều biết trước khi công cụ truy vấn provider hoặc tạo tài nguyên.

### Tài nguyên thực tế (real infrastructure)

Tài nguyên thực tế là những đối tượng đang tồn tại hoặc đang được nền tảng cung cấp, chẳng hạn máy ảo, mạng ảo, subnet, bucket, database, IAM role, firewall rule hoặc volume. Trạng thái thực tế được quản lý bởi API của cloud provider, nền tảng ảo hóa, thiết bị mạng hoặc hệ thống đích.

Tài nguyên thực tế có thể được tạo bởi:

- Công cụ IaC đang xét, sau khi một lần apply thành công.
- Một công cụ IaC khác hoặc một stack khác.
- Người vận hành thao tác trực tiếp trên giao diện quản trị hoặc CLI.
- Một dịch vụ tự động, hệ thống autoscaling hoặc quy trình của nhà cung cấp.
- Quy trình cũ đã tồn tại trước khi tổ chức áp dụng IaC.

Vì vậy, không phải mọi tài nguyên trong tài khoản cloud đều thuộc quyền quản lý của một cấu hình Terraform cụ thể. Nhóm cần xác định rõ tài nguyên nào do stack nào sở hữu và ai có quyền thay đổi chúng.

### State do công cụ lưu (tool state)

State là dữ liệu mà công cụ IaC lưu để ghi nhận mối liên hệ giữa các khai báo trong mã và những đối tượng hạ tầng mà công cụ quản lý. Với Terraform, state thường lưu địa chỉ resource trong cấu hình, định danh đối tượng từ provider và các thuộc tính mà provider đã đọc hoặc công cụ đã biết.

Ví dụ, địa chỉ `aws_instance.web` trong cấu hình có thể được ánh xạ tới một EC2 instance ID cụ thể. Nhờ ánh xạ này, Terraform biết rằng khai báo `aws_instance.web` đang đại diện cho máy ảo nào trong AWS, thay vì tạo thêm một máy mới mỗi lần chạy.

State không phải là mã cấu hình và cũng không phải bản sao hoàn chỉnh, luôn mới của mọi chi tiết hạ tầng. Nó là dữ liệu quản lý cần thiết cho quá trình lập kế hoạch và thực thi. Một số thuộc tính có thể được provider đọc lại khi refresh; một số giá trị được tính trong quá trình apply; một số thông tin có thể không được provider hỗ trợ hoặc không được lưu theo cách người vận hành mong đợi.

## Ba phần liên hệ với nhau như thế nào?

Có thể hình dung một vòng lặp IaC như sau:

```mermaid
flowchart TD
    A[Cấu hình mong muốn trong mã] --> C[Công cụ IaC]
    B[State đã lưu] --> C
    D[Tài nguyên thực tế qua API] <--> C
    C --> E[Plan: tạo, cập nhật, thay thế hoặc xóa]
    E --> F[Review và phê duyệt]
    F --> G[Apply]
    G --> D
    G --> B
```

Trong quá trình lập kế hoạch, công cụ sử dụng cấu hình mong muốn, state hiện có và thông tin đọc được từ hệ thống đích để tính toán hành động cần thiết. Khi apply thành công, công cụ thay đổi tài nguyên thực tế và cập nhật state để phản ánh kết quả quản lý mới.

Ba phần có thể lệch nhau trong nhiều tình huống:

- Mã đã thay đổi nhưng chưa apply: cấu hình mong muốn mới khác với tài nguyên thực tế.
- Người vận hành sửa tài nguyên ngoài IaC: tài nguyên thực tế khác với cấu hình và thông tin state trước đó.
- State bị mất hoặc sai lệch: tài nguyên vẫn tồn tại nhưng công cụ không còn ánh xạ đúng tới nó.
- Tài nguyên mới được tạo ngoài công cụ: hạ tầng có đối tượng mà state của stack chưa quản lý.

Việc đọc plan và điều tra sai lệch cần xem xét cả ba phần, không chỉ mở tệp mã hoặc nhìn giao diện cloud.

## Ví dụ một tài nguyên qua ba phần

Giả sử cấu hình Terraform khai báo máy ảo web:

```hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"

  tags = {
    Name = "web-server"
  }
}
```

Sau khi apply thành công, ví dụ minh họa có thể được diễn giải như sau:

| Phần | Nội dung |
|---|---|
| Cấu hình mong muốn | Một resource có địa chỉ `aws_instance.web`, image ID đã khai báo, loại máy `t3.small` và tag `Name=web-server` |
| Tài nguyên thực tế | Một EC2 instance đang tồn tại trong AWS, có instance ID như `i-0abc123...` cùng các thuộc tính thực tế của nó |
| State | Ghi nhận `aws_instance.web` ánh xạ tới instance ID đó và các thuộc tính mà provider lưu để quản lý |

Nếu người vận hành đổi loại máy trực tiếp trên AWS thành `t3.medium`, tài nguyên thực tế đã khác cấu hình. State có thể vẫn chứa giá trị đã biết từ lần chạy trước cho đến khi công cụ đọc lại thông tin. Trong lần plan tiếp theo, Terraform có thể phát hiện khác biệt và đề xuất cập nhật máy về `t3.small`, hoặc có hành vi khác tùy thuộc thuộc tính, provider và lifecycle rule.

Nếu người vận hành chỉ sửa mã từ `t3.small` thành `t3.medium` nhưng chưa apply, tài nguyên thực tế vẫn đang chạy `t3.small`. State cũng chưa đại diện cho một lần apply của cấu hình mới. Plan sẽ thể hiện hành động dự kiến để đưa tài nguyên về cấu hình mới.

## Resource address và định danh tài nguyên

Terraform cần một địa chỉ ổn định trong cấu hình để quản lý mỗi instance của resource. Địa chỉ này được hình thành từ module path, loại resource, tên resource và có thể gồm key hoặc index nếu dùng `count` hoặc `for_each`.

Ví dụ:

| Địa chỉ trong cấu hình | Ý nghĩa |
|---|---|
| `aws_vpc.main` | Resource VPC tên `main` ở root module |
| `aws_instance.web[0]` | Instance đầu tiên của resource dùng `count` |
| `aws_instance.web["frontend"]` | Instance có key `frontend` của resource dùng `for_each` |
| `module.network.aws_vpc.main` | Resource VPC `main` bên trong module `network` |
| `module.app["blue"].aws_instance.web` | Resource bên trong module instance có key `blue` |

Resource address là tên định danh trong cấu hình và state; nó không nhất thiết giống tên hoặc ID do nhà cung cấp gán. Provider ID thường là định danh của đối tượng thực tế, chẳng hạn instance ID, ARN, resource ID hoặc tên đối tượng theo API.

Khi đổi tên resource hoặc di chuyển nó sang module khác, Terraform có thể hiểu địa chỉ cũ đã bị loại bỏ và địa chỉ mới là tài nguyên khác. Nếu không hướng dẫn công cụ về việc di chuyển địa chỉ, plan có thể đề xuất destroy tài nguyên cũ và create tài nguyên mới. Với thay đổi chỉ mang tính cấu trúc, `moved` block hoặc lệnh state phù hợp có thể giúp giữ liên kết giữa địa chỉ cũ và mới.

Ví dụ:

```hcl
moved {
  from = aws_instance.web
  to   = module.compute.aws_instance.web
}
```

`moved` block khai báo rằng resource được chuyển địa chỉ trong cấu hình. Cần kiểm tra phiên bản Terraform hỗ trợ và đọc plan để xác nhận thao tác là move trong state thay vì thay thế máy ảo. Không xóa resource hoặc chỉnh state thủ công chỉ để làm mất một dòng destroy trong plan.

## Terraform dùng state trong quá trình plan như thế nào?

Khi chạy `terraform plan`, Terraform đọc cấu hình, state và truy vấn provider để cập nhật thông tin về các tài nguyên được quản lý (quá trình refresh, trừ khi bị tắt bằng tùy chọn tương ứng). Sau đó công cụ so sánh cấu hình mong muốn với trạng thái đã biết và tính toán thay đổi dự kiến.

Một cách đơn giản để hiểu luồng này:

1. Đọc cấu hình trong root module và các module được tham chiếu.
2. Đọc state từ backend đã cấu hình.
3. Dùng provider để truy vấn các đối tượng mà state đang ánh xạ, cập nhật thông tin quan sát được.
4. Xây dựng dependency graph và tính toán các hành động cần thiết.
5. Hiển thị plan gồm resource cần tạo, cập nhật, thay thế hoặc xóa.
6. Nếu plan được apply và thao tác thành công, ghi state mới vào backend.

Trong thực tế, một số giá trị chỉ biết được sau khi tài nguyên được tạo. Plan có thể hiển thị `known after apply` cho những thuộc tính này. Đây không nhất thiết là lỗi; đó là thông tin chưa thể xác định trước khi provider thực hiện thao tác.

Terraform plan không phải lúc nào cũng nhìn thấy mọi thuộc tính của mọi hệ thống. Khả năng refresh và phát hiện drift phụ thuộc provider, API, quyền đọc và cách thuộc tính được mô hình hóa. Vì vậy, plan không có thay đổi không chứng minh toàn bộ môi trường không có sai lệch.

## Các trạng thái thường gặp khi ba phần không khớp

### Mã thay đổi, hạ tầng chưa thay đổi

Một pull request đã được merge và cấu hình mới nằm trong Git, nhưng pipeline chưa apply. Cấu hình mong muốn đã đổi trong khi tài nguyên thực tế vẫn ở trạng thái cũ.

Ví dụ, nhóm đổi `instance_type` từ `t3.small` sang `t3.medium`. Trước khi apply, máy ảo vẫn chạy loại máy cũ. Plan giúp xác định liệu thay đổi sẽ được thực hiện tại chỗ hay cần thay thế tài nguyên, tùy thuộc thuộc tính và provider.

### Hạ tầng bị sửa ngoài IaC

Người vận hành hoặc một hệ thống khác thay đổi tài nguyên trực tiếp. Đây là một nguồn phổ biến của configuration drift. State có thể chưa phản ánh thay đổi đó; lần refresh tiếp theo có thể đọc được thuộc tính mới.

Nhóm cần xác định thay đổi ngoài mã có được phê duyệt hay không. Nếu thay đổi hợp lệ, cập nhật cấu hình để phản ánh trạng thái đã chấp thuận. Nếu thay đổi không hợp lệ, tạo plan để khôi phục trạng thái theo mã sau khi đã đánh giá tác động.

### Tài nguyên có sẵn nhưng chưa được state quản lý

Một máy ảo hoặc mạng đã tồn tại trước khi nhóm đưa dự án vào Terraform. Nếu chỉ khai báo resource mới mà không import đối tượng hiện có, Terraform có thể đề xuất tạo thêm một tài nguyên khác.

Quy trình tiếp nhận tài nguyên thường gồm:

1. Xác định chính xác đối tượng hiện có và ID từ provider.
2. Viết resource block mô tả thuộc tính mong muốn.
3. Dùng `import` block hoặc lệnh import phù hợp để liên kết resource address với đối tượng hiện có.
4. Chạy plan và điều chỉnh cấu hình để khớp với thuộc tính được quản lý.
5. Review để bảo đảm công cụ không đề xuất thay thế hoặc xóa tài nguyên ngoài ý muốn.

Import đưa tài nguyên vào phạm vi state của Terraform; nó không tự động viết toàn bộ cấu hình mong muốn cho nhóm. Người vận hành vẫn phải kiểm tra resource block và plan trước khi apply.

### State bị mất hoặc hỏng

Nếu tệp state bị xóa, hỏng hoặc backend không thể truy cập, tài nguyên thực tế không tự biến mất. Tuy nhiên, Terraform có thể mất ánh xạ giữa resource address và đối tượng provider. Nếu tiếp tục apply mà không khôi phục hoặc tái lập liên kết đúng cách, công cụ có thể đề xuất tạo trùng, bỏ sót hoặc xử lý sai tài nguyên.

Khi state gặp sự cố, dừng các lần apply liên quan, xác định backend và phiên bản state gần nhất, kiểm tra backup và phục hồi theo quy trình. Không xóa state hoặc tạo state rỗng để “làm sạch” lỗi nếu chưa đánh giá tài nguyên đang tồn tại.

## Configuration drift và vai trò của state

Configuration drift là sự khác biệt giữa trạng thái thực tế và trạng thái được mô tả hoặc mong đợi trong mã. State tham gia vào việc phát hiện và quản lý khác biệt, nhưng không phải là nguồn duy nhất quyết định sự thật.

Có thể phân biệt:

- **Desired configuration:** điều nhóm muốn duy trì, được mô tả trong mã và đầu vào.
- **Observed infrastructure:** thuộc tính mà công cụ đọc được từ API hoặc hệ thống đích tại thời điểm refresh.
- **Stored state:** dữ liệu công cụ giữ để ánh xạ resource address với đối tượng và lưu các thuộc tính cần thiết.

Khi plan phát hiện khác biệt, hành động đề xuất phụ thuộc vào cấu hình, state, provider và lifecycle rules. Có thể là cập nhật tài nguyên về giá trị trong mã, thay thế resource, bỏ qua một thuộc tính được cấu hình `ignore_changes`, hoặc không thể xác định thay đổi nếu provider không đọc được thuộc tính đó.

Không nên mặc định rằng mọi drift đều cần tự động ghi đè. Một thay đổi trực tiếp có thể là biện pháp khắc phục khẩn cấp đã được phê duyệt. Trước khi apply, hãy tìm nguồn thay đổi, xác định người sở hữu và quyết định liệu mã cần cập nhật hay hạ tầng cần được hội tụ trở lại.

## State không phải là bản sao lưu hạ tầng

State giúp công cụ quản lý mối liên hệ với tài nguyên, nhưng không thay thế backup dữ liệu hoặc cấu hình của dịch vụ. Ví dụ, state có thể ghi nhận database instance ID và thuộc tính cấu hình, nhưng không chứa bản sao đầy đủ các bản ghi nghiệp vụ trong database.

Nhóm cần có các loại bảo vệ riêng:

| Loại dữ liệu | Mục đích | Cách bảo vệ |
|---|---|---|
| Mã IaC | Mô tả trạng thái mong muốn và lịch sử thay đổi | Git, branch protection, review và backup repository |
| State | Ánh xạ cấu hình với tài nguyên được quản lý | Backend bảo mật, versioning, locking, backup và RBAC |
| Dữ liệu ứng dụng | Bảo toàn nội dung nghiệp vụ | Backup database, snapshot, replication và kiểm thử phục hồi |
| Artifact triển khai | Ghi nhận plan, image, package hoặc binary | Registry/artifact store, checksum, quyền truy cập và retention |

Khôi phục state không khôi phục dữ liệu database. Khôi phục database cũng không tự khôi phục state. Kế hoạch phục hồi cần xử lý các lớp này theo đúng thứ tự và quan hệ phụ thuộc.

## Vì sao state cần được bảo vệ?

State có thể chứa định danh tài nguyên, địa chỉ nội bộ, cấu hình mạng, thông tin kết nối và giá trị nhạy cảm mà provider trả về. Một số giá trị được đánh dấu `sensitive` vẫn có thể xuất hiện trong state hoặc plan file.

Các nguyên tắc bảo vệ:

- Dùng remote backend phù hợp cho môi trường nhóm và giới hạn quyền truy cập.
- Bật mã hóa khi lưu và khi truyền theo khả năng backend.
- Bật versioning hoặc cơ chế backup để có thể phục hồi phiên bản state trước.
- Dùng locking nếu backend hỗ trợ để tránh nhiều tiến trình ghi đồng thời.
- Tách state theo môi trường, tài khoản hoặc ranh giới sở hữu để giới hạn phạm vi ảnh hưởng.
- Không commit `terraform.tfstate`, state backup hoặc plan artifact vào repository thông thường.
- Không in state hoặc secret vào CI log và bình luận pull request.
- Ghi log truy cập backend và định kỳ rà soát danh tính có quyền đọc/ghi.

Quyền đọc state cũng cần được kiểm soát vì người có quyền đọc có thể xem những dữ liệu nhạy cảm đã được lưu. Không nên chỉ tập trung bảo vệ quyền ghi.

## Ví dụ đọc plan để xác định phần nào đang lệch

Giả sử mã khai báo một security group chỉ cho phép SSH từ dải IP quản trị. Một người đã sửa trực tiếp trên cloud console để mở SSH từ mọi địa chỉ. Khi chạy plan, Terraform có thể hiển thị một thay đổi đưa CIDR trở lại dải được khai báo trong mã.

Người review cần đặt các câu hỏi:

1. Cấu hình mong muốn trong Git hiện quy định CIDR nào?
2. API đang trả về CIDR thực tế nào?
3. State đang ánh xạ security group với ID nào và lần gần nhất được cập nhật khi nào?
4. Ai đã mở rộng rule và vì sao?
5. Có incident hoặc phê duyệt khẩn cấp liên quan không?
6. Plan có chỉ sửa rule đó hay còn thay đổi những rule khác?
7. Nên cập nhật mã để giữ thay đổi mới hay apply để khôi phục quy tắc đã duyệt?

Plan cho biết hành động dự kiến, nhưng quyết định cuối cùng cần dựa trên bối cảnh vận hành và bảo mật. Nếu thao tác thủ công là một thay đổi khẩn cấp hợp lệ, nhóm nên cập nhật mã sau khi xác nhận để nguồn sự thật phản ánh trạng thái được chấp thuận.

## Những thao tác có thể làm thay đổi mối liên hệ state

Một số thao tác cần được thực hiện cẩn thận vì ảnh hưởng tới cách công cụ nhận diện tài nguyên:

- **Import:** đưa tài nguyên có sẵn vào state để công cụ bắt đầu quản lý.
- **Move:** đổi resource address hoặc module path mà vẫn giữ liên kết tới cùng tài nguyên, thường dùng `moved` block hoặc lệnh state phù hợp.
- **Remove from state:** bỏ ánh xạ quản lý khỏi state. Tùy lệnh và phiên bản, tài nguyên thực tế có thể vẫn tồn tại; cần hiểu rõ hành vi trước khi thao tác.
- **Replace:** tạo tài nguyên mới và xóa tài nguyên cũ theo kế hoạch. Đây là thay đổi hạ tầng thực, không chỉ là đổi metadata state.
- **Refresh:** đọc lại thông tin từ provider để cập nhật dữ liệu state về các thuộc tính quan sát được.

Không dùng `state rm` để xóa một tài nguyên khỏi cloud. Lệnh này loại bỏ ánh xạ khỏi state và có thể khiến công cụ không còn quản lý tài nguyên đó. Nếu mục tiêu là xóa tài nguyên, hãy dùng cấu hình và plan có kiểm soát. Nếu mục tiêu là ngừng quản lý nhưng giữ tài nguyên, cần quy trình tách quyền sở hữu rõ ràng và xác minh sau thao tác.

## Ví dụ tổng hợp: ba phần qua một lần thay đổi

Một nhóm đang quản lý máy ảo web bằng Terraform. Ban đầu cấu hình mong muốn khai báo `t3.small`, state ánh xạ `aws_instance.web` tới instance ID `i-0abc123`, và AWS báo máy đang chạy `t3.small`.

Sau đó có ba tình huống:

| Tình huống | Cấu hình mong muốn | Tài nguyên thực tế | State và hành động cần xem xét |
|---|---|---|---|
| Nhóm đổi mã thành `t3.medium` | `t3.medium` | Vẫn `t3.small` trước apply | Plan đề xuất thay đổi theo hành vi provider; review rồi apply |
| Người vận hành đổi trực tiếp thành `t3.large` | Vẫn `t3.small` | `t3.large` | Refresh/plan có thể phát hiện drift; điều tra lý do rồi quyết định hội tụ hoặc cập nhật mã |
| State bị mất | `t3.small` | `t3.large` vẫn tồn tại | Khôi phục state hoặc import đúng đối tượng; không apply mù để tạo máy mới |

Trong cả ba tình huống, tài nguyên thực tế không tự thay đổi chỉ vì mã hoặc state thay đổi. Công cụ cần thực hiện thao tác có kiểm soát qua provider để thay đổi hạ tầng. State được cập nhật sau khi công cụ quản lý thành công, còn mã vẫn là định nghĩa mong muốn mà nhóm cần review và duy trì.

## Những nhầm lẫn thường gặp

- **Coi cấu hình là hạ tầng:** commit mã không tự tạo tài nguyên. Cần plan, apply và xác minh kết quả.
- **Coi state là nguồn sự thật duy nhất:** state có thể cũ, thiếu hoặc không chứa mọi thuộc tính. Cần đọc dữ liệu từ API và so sánh với mã.
- **Coi state là backup dữ liệu ứng dụng:** state không chứa bản sao đầy đủ dữ liệu nghiệp vụ. Cần backup riêng cho database và storage.
- **Xóa state để sửa lỗi:** tài nguyên có thể vẫn tồn tại nhưng bị mất ánh xạ quản lý. Hãy khôi phục hoặc import theo quy trình.
- **Cho rằng mọi tài nguyên trong cloud đều thuộc Terraform:** chỉ những tài nguyên được quản lý trong state của stack mới nằm trong phạm vi quản lý đó.
- **Không đọc plan sau khi sửa trực tiếp trên cloud:** thay đổi thủ công có thể bị lần apply sau ghi đè hoặc dẫn đến thay thế tài nguyên.
- **Đổi resource name mà không xử lý address:** công cụ có thể hiểu đó là xóa tài nguyên cũ và tạo tài nguyên mới. Dùng `moved` block khi phù hợp.
- **Cho rằng plan rỗng nghĩa là toàn hệ thống không drift:** provider chỉ quan sát được những thuộc tính được hỗ trợ và có quyền đọc.
- **Để nhiều stack cùng sở hữu một tài nguyên:** state có thể xung đột và các lần apply ghi đè lẫn nhau. Xác định một chủ sở hữu cho mỗi tài nguyên.

## Checklist khi đọc và xử lý state

Trước khi thay đổi hoặc phục hồi một tài nguyên, hãy xác nhận:

- Cấu hình mong muốn nằm ở commit và root module nào?
- Tài nguyên thực tế tồn tại ở account, project, region hoặc endpoint nào?
- Resource address trong cấu hình là gì?
- State đang ánh xạ address đó tới provider ID nào?
- Provider có đọc được những thuộc tính quan trọng không?
- Plan đề xuất create, update, replace hay destroy?
- Có drift hoặc thay đổi ngoài mã cần điều tra không?
- Tài nguyên có đang được stack hoặc công cụ khác quản lý không?
- State và plan có được bảo vệ, sao lưu và khóa đúng cách không?
- Sau thao tác, có thể xác minh cả tài nguyên thực tế lẫn state đã cập nhật không?

## Kết luận

Cấu hình mong muốn mô tả điều nhóm muốn có; tài nguyên thực tế là những đối tượng đang tồn tại trên nền tảng; state là dữ liệu công cụ dùng để liên kết cấu hình với những đối tượng mà nó quản lý. Công cụ IaC đọc và so sánh ba phần để lập kế hoạch, sau đó thay đổi hạ tầng và cập nhật state khi apply.

Hiểu đúng sự khác biệt này giúp nhóm xử lý thay đổi mã chưa apply, configuration drift, tài nguyên tạo ngoài IaC, thay đổi resource address và sự cố state một cách an toàn. Mã cần được review như nguồn định nghĩa mong muốn, tài nguyên cần được xác minh qua hệ thống đích, còn state cần được bảo vệ như dữ liệu quản lý quan trọng trong toàn bộ vòng đời IaC.
