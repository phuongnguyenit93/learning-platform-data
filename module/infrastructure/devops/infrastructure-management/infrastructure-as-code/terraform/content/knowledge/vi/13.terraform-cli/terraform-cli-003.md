# Tạo kế hoạch thay đổi với terraform plan

`terraform plan` là bước giúp người vận hành xem trước những thay đổi Terraform dự kiến thực hiện đối với hạ tầng. Lệnh đọc cấu hình, state hiện tại, làm mới thông tin từ provider theo mặc định, rồi tính toán sự khác biệt giữa trạng thái thực tế và trạng thái mà cấu hình mô tả. Kết quả là một kế hoạch gồm các thao tác tạo, cập nhật, thay thế hoặc hủy tài nguyên.

Trong quy trình quản lý hạ tầng bằng Terraform, plan tạo cơ sở để review trước khi apply. Người review có thể xác nhận đúng tài khoản và workspace, hiểu nguyên nhân thay đổi, kiểm tra tác động đến dependency graph, phát hiện drift, đánh giá dữ liệu nhạy cảm và quyết định có cho phép triển khai hay không. Một kế hoạch được tạo thành công chưa có nghĩa thay đổi đã xảy ra; hạ tầng chỉ được thay đổi khi một lệnh apply được thực hiện.

Sau bài học này, người học có thể:

- Giải thích mục đích và các bước chính khi chạy `terraform plan`.
- Chuẩn bị đúng thư mục, backend, workspace, provider và biến đầu vào trước khi lập kế hoạch.
- Đọc ký hiệu tạo, cập nhật, thay thế và hủy trong plan.
- Phân biệt thay đổi mong muốn với drift phát hiện từ hạ tầng.
- Sử dụng các tùy chọn thường gặp như `-var-file`, `-out`, `-replace`, `-refresh-only` và `-detailed-exitcode`.
- Lưu, xem lại và bảo vệ saved plan trước khi apply.
- Review plan theo quy trình an toàn trong môi trường phát triển và CI/CD.

## 1. `terraform plan` làm gì?

Terraform cần so sánh ba nguồn thông tin:

1. **Cấu hình:** các file `.tf` mô tả trạng thái mong muốn của hạ tầng.
2. **State:** bản ghi Terraform đang quản lý, gồm địa chỉ resource và các thuộc tính đã biết.
3. **Hạ tầng thực tế:** thông tin provider đọc từ nền tảng bên ngoài khi refresh được bật.

Từ những thông tin này, Terraform xây dựng kế hoạch để đưa hạ tầng về trạng thái mà cấu hình yêu cầu. Một lệnh cơ bản:

```bash
terraform plan
```

Lệnh không tạo, cập nhật hoặc hủy resource được quản lý. Nó đánh giá những gì sẽ cần làm và in ra kết quả để người dùng xem xét.

### Plan không chỉ là so sánh file cấu hình với state

State có thể cũ so với hạ tầng thực tế do thay đổi thủ công, thao tác từ một hệ thống khác hoặc một lần apply trước đó chưa cập nhật đầy đủ. Vì vậy, Terraform mặc định refresh thông tin từ provider trong quá trình plan. Việc refresh giúp kế hoạch phản ánh gần hơn trạng thái hiện tại của tài nguyên.

Plan cũng có thể đọc data source, đánh giá biểu thức và xác định các giá trị chưa biết cho đến apply. Nếu một resource mới cung cấp ID mà data source cần dùng, Terraform có thể ghi nhận data source sẽ được đọc trong apply và đánh dấu kết quả liên quan là unknown.

### Luồng cơ bản

```mermaid
flowchart TD
    A[Đọc cấu hình và biến đầu vào] --> B[Đọc backend, workspace và state]
    B --> C[Refresh thông tin từ provider]
    C --> D[Đánh giá data source và biểu thức]
    D --> E[So sánh trạng thái hiện tại với cấu hình]
    E --> F[Xây dựng dependency graph và kế hoạch]
    F --> G[Hiển thị kết quả để review]
    G --> H{Có chấp thuận triển khai?}
    H -- Không --> I[Điều chỉnh cấu hình hoặc dừng]
    H -- Có --> J[Apply theo quy trình được phê duyệt]
```

Các bước nội bộ có thể đan xen theo dependency graph; sơ đồ trên mô tả luồng khái niệm để người học dễ theo dõi.

## 2. Chuẩn bị trước khi lập kế hoạch

Plan chỉ có ý nghĩa khi được tạo từ đúng cấu hình và đúng ngữ cảnh triển khai. Trước khi chạy lệnh, hãy xác nhận thư mục làm việc, backend, workspace, provider và các biến đầu vào.

### Chọn đúng root module

Chạy Terraform trong thư mục chứa root module mà bạn định triển khai. Nếu chạy nhầm thư mục, Terraform có thể không tìm thấy cấu hình hoặc tạo kế hoạch cho một module khác.

```bash
cd infrastructure/production
```

Trong repository có nhiều môi trường, hãy xác định rõ thư mục root module và cách tổ chức biến của từng môi trường. Không nên dựa vào tên terminal hoặc vị trí file đang mở để đoán thư mục hiện tại.

### Khởi tạo backend và provider

```bash
terraform init
```

`init` chuẩn bị backend, tải provider và module theo cấu hình. Trong pipeline có lock file được review, có thể yêu cầu không thay đổi lựa chọn dependency:

```bash
terraform init -lockfile=readonly
```

Nếu cấu hình backend thay đổi có chủ đích, hãy thực hiện quy trình migration backend riêng và review kết quả trước khi tiếp tục. Không dùng `init -reconfigure` hoặc `-migrate-state` chỉ để xử lý một lỗi plan mà chưa hiểu ảnh hưởng đến state.

### Kiểm tra định dạng và tính hợp lệ

```bash
terraform fmt -check -recursive
terraform validate
```

`fmt -check` kiểm tra định dạng HCL; `validate` kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình sau khi khởi tạo. Hai lệnh này không thay thế plan: chúng không xác nhận rằng credential có quyền truy cập hạ tầng, data source trả về đúng dữ liệu hay thay đổi thực tế an toàn.

### Xác nhận workspace và provider target

```bash
terraform workspace show
terraform providers
```

Workspace xác định state đang được sử dụng trong backend hỗ trợ workspace. Provider configuration xác định vùng, tài khoản, endpoint hoặc vai trò mà resource và data source sử dụng. Trước khi lập kế hoạch production, hãy đối chiếu các thông tin này với mục tiêu triển khai được phê duyệt.

Nếu module sử dụng nhiều provider alias, hãy kiểm tra resource và data source được gắn đúng provider configuration. Một plan hợp lệ về cú pháp vẫn có thể nhắm nhầm tài khoản hoặc vùng nếu cấu hình provider sai.

## 3. Truyền biến đầu vào cho plan

Terraform có thể nhận giá trị biến từ default trong khai báo, tệp biến, biến môi trường hoặc đối số CLI. Với nhiều môi trường, truyền rõ tệp biến giúp người review biết kế hoạch được tạo bằng dữ liệu nào.

Ví dụ `production.tfvars`:

```hcl
environment = "production"
region      = "ap-southeast-1"
instance_type = "t3.small"
replicas     = 3
```

Lập kế hoạch với tệp biến:

```bash
terraform plan -var-file="production.tfvars"
```

Có thể truyền biến đơn lẻ:

```bash
terraform plan -var="environment=staging" -var="replicas=2"
```

Khi cần dùng biến môi trường, Terraform hỗ trợ quy ước `TF_VAR_name`, ví dụ `TF_VAR_environment`. Cần chú ý quy tắc đặt tên và cách escape giá trị theo shell hoặc hệ thống CI đang sử dụng.

Nếu truyền nhiều tệp `-var-file`, hãy kiểm tra thứ tự và giá trị cuối cùng được áp dụng khi có khóa trùng. Không để pipeline vô tình dùng tệp biến production cho workspace staging hoặc ngược lại.

### Biến nhạy cảm

Không nên truyền mật khẩu, token hoặc access key trực tiếp trên dòng lệnh vì chúng có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình. Ưu tiên secret manager và cơ chế cấp credential của nền tảng CI/CD. Đặt `sensitive = true` cho biến nhạy cảm giúp Terraform hạn chế hiển thị giá trị ở một số đầu ra, nhưng không có nghĩa giá trị được loại khỏi state hoặc saved plan.

## 4. Đọc các thao tác trong plan

Terraform dùng ký hiệu để cho biết hành động dự kiến với mỗi resource. Các ký hiệu phổ biến:

| Ký hiệu | Ý nghĩa | Hành vi |
| --- | --- | --- |
| `+` | Create | Tạo resource mới. |
| `~` | Update in-place | Cập nhật resource hiện có mà không thay thế. |
| `-` | Destroy | Hủy resource. |
| `-/+` | Destroy then create | Hủy bản cũ rồi tạo bản mới. |
| `+/-` | Create then destroy | Tạo bản mới trước rồi hủy bản cũ, thường do `create_before_destroy`. |
| `<=` | Read | Đọc data source. |

Ví dụ một plan có thể hiển thị:

```text
  # aws_security_group.application will be created
  + resource "aws_security_group" "application" {
      + name   = "application-sg"
      + vpc_id = "vpc-0123456789abcdef0"
    }

  # aws_instance.application will be updated in-place
  ~ resource "aws_instance" "application" {
      ~ instance_type = "t3.small" -> "t3.medium"
    }

  # aws_instance.worker must be replaced
  -/+ resource "aws_instance" "worker" {
      ~ ami = "ami-old" -> "ami-new" # forces replacement
    }

Plan: 1 to add, 1 to change, 1 to destroy.
```

Đây là ví dụ minh họa định dạng. Kết quả thực tế phụ thuộc provider, phiên bản Terraform, state và cấu hình.

### Phân biệt update và replacement

Một thuộc tính có thể cập nhật tại chỗ hoặc buộc thay thế tùy schema của provider và API dịch vụ. Không nên kết luận chỉ dựa trên tên thuộc tính. Hãy đọc phần diff và chú thích `forces replacement` hoặc thông báo tương ứng của Terraform.

Nếu resource được cấu hình `create_before_destroy`, plan có thể hiển thị `+/-` để chỉ thứ tự tạo mới trước rồi hủy cũ. Cần xác nhận nền tảng cho phép hai resource cùng tồn tại và có đủ tên, quota, IP hoặc dung lượng cho giai đoạn chuyển tiếp.

### Đọc số lượng tổng kết

Cuối plan thường có tổng số resource sẽ thêm, thay đổi và hủy. Số liệu này là cách tóm tắt nhanh, không thay thế việc đọc từng resource. Một kế hoạch chỉ có một resource bị hủy vẫn có thể rất rủi ro nếu đó là database, mạng dùng chung hoặc tài nguyên chứa dữ liệu quan trọng.

## 5. Đọc data source và giá trị unknown

Data source có thể được đọc ngay trong plan khi các đối số đã biết và không phải chờ dependency đang thay đổi. Nếu đối số phụ thuộc vào resource mới hoặc data source có `depends_on` tới đối tượng đang thay đổi, Terraform có thể trì hoãn thao tác đọc đến apply.

Ví dụ:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
```

Nếu VPC đang được tạo mới, ID chưa biết trong plan. Data source sẽ được đọc sau khi ID có giá trị trong apply. Plan có thể ghi:

```text
# data.aws_subnets.application will be read during apply
# (config refers to values not yet known)
```

Unknown không đồng nghĩa với `null` hoặc collection rỗng. Nó chỉ có nghĩa Terraform chưa xác định được giá trị tại thời điểm lập kế hoạch. Các thuộc tính resource có thể chứa unknown nếu Terraform vẫn xác định được địa chỉ instance; ngược lại, `count` và khóa `for_each` cần được biết trong plan để Terraform lập kế hoạch instance.

Khi review unknown, hãy lần theo nguồn của nó:

- ID hoặc ARN do resource mới tạo cấp.
- Kết quả data source bị trì hoãn.
- Output của module phụ thuộc vào thao tác chưa hoàn tất.
- Biểu thức hoặc điều kiện phụ thuộc vào giá trị chỉ biết sau apply.

Unknown có thể hoàn toàn bình thường. Tuy nhiên, nếu unknown ảnh hưởng đến số lượng hoặc địa chỉ resource, cần kiểm tra thiết kế trước khi apply.

## 6. Nhận biết drift trong plan

Drift là sự khác biệt giữa hạ tầng thực tế và trạng thái mà Terraform đang ghi nhận hoặc cấu hình mong muốn. Drift có thể xuất hiện khi một người thay đổi resource ngoài Terraform, một công cụ khác cập nhật cấu hình, hoặc một thuộc tính bị nền tảng điều chỉnh.

Với hành vi mặc định, `terraform plan` refresh thông tin từ provider rồi so sánh với cấu hình. Vì vậy, plan có thể phát hiện thay đổi ngoài băng và đề xuất đưa hạ tầng về trạng thái được mô tả trong code.

Ví dụ, cấu hình yêu cầu hai replica nhưng một người đã tăng số lượng thủ công lên ba. Plan có thể cho thấy Terraform sẽ giảm số lượng về hai. Trước khi apply, cần xác định thay đổi thủ công có phải chủ đích vận hành không. Nếu đó là thay đổi mong muốn, hãy cập nhật cấu hình và quy trình quản lý để tránh Terraform liên tục đảo ngược.

### Phân biệt drift với thay đổi do code

| Tình huống | Dấu hiệu thường gặp | Hành động review |
| --- | --- | --- |
| Thay đổi do code | Plan phản ánh khác biệt giữa cấu hình mới và state/hạ tầng hiện tại. | Xác nhận yêu cầu thay đổi và tác động. |
| Drift ngoài Terraform | Refresh phát hiện thuộc tính thực tế khác với state hoặc cấu hình. | Tìm nguồn thay đổi và quyết định cập nhật code hay khôi phục hạ tầng. |
| Thay đổi do provider/API | Provider chuẩn hóa hoặc đọc giá trị theo cách khác sau refresh. | Kiểm tra schema, phiên bản provider và hành vi API. |
| Giá trị unknown | Terraform chưa thể xác định giá trị trước apply. | Lần theo dependency và đánh giá tác động đến resource downstream. |

Không phải mọi diff đều là drift. Hãy xem thuộc tính nào thay đổi, nguồn dữ liệu và lịch sử triển khai nếu có.

### Dùng refresh-only plan

Nếu mục tiêu là cập nhật state để phản ánh hạ tầng thực tế mà không thay đổi hạ tầng, có thể tạo refresh-only plan:

```bash
terraform plan -refresh-only
```

Refresh-only plan cho thấy các thay đổi state cần ghi nhận từ dữ liệu provider. Sau khi review, có thể lưu và áp dụng kế hoạch đó:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
terraform apply refresh.tfplan
```

Apply refresh-only cập nhật state theo trạng thái thực tế được đọc; nó không thực hiện các thay đổi cấu hình thông thường để đưa hạ tầng về code. Sau đó, chạy một plan bình thường để xem hạ tầng thực tế hiện khác cấu hình ở điểm nào.

`-refresh=false` có tác dụng khác: nó bỏ qua bước refresh state trong plan. Kết quả có thể dựa trên thông tin cũ và không phản ánh drift hiện tại. Chỉ dùng tùy chọn này trong tình huống có chủ đích và hiểu rõ giới hạn; không dùng làm mặc định cho review triển khai.

## 7. Các tùy chọn `terraform plan` thường dùng

| Tùy chọn | Công dụng | Khi sử dụng |
| --- | --- | --- |
| `-var-file=FILE` | Nạp biến từ tệp. | Tạo plan cho môi trường cụ thể. |
| `-var='name=value'` | Truyền một biến trực tiếp. | Thử nghiệm hoặc tham số đơn giản không nhạy cảm. |
| `-out=FILE` | Lưu kế hoạch thành saved plan. | Cần review một plan rồi apply đúng kế hoạch đó. |
| `-input=false` | Không yêu cầu nhập tương tác. | CI/CD hoặc môi trường tự động. |
| `-lock-timeout=5m` | Chờ state lock tối đa khoảng thời gian chỉ định. | Tránh thất bại ngay khi một quy trình khác đang giữ lock. |
| `-detailed-exitcode` | Trả mã thoát phân biệt không thay đổi, có thay đổi và lỗi. | Pipeline cần biết plan có diff hay không. |
| `-refresh-only` | Chỉ lập kế hoạch cập nhật state từ trạng thái thực tế. | Điều tra hoặc ghi nhận drift. |
| `-replace=ADDRESS` | Yêu cầu thay thế resource cụ thể trong plan. | Diễn tập hoặc xử lý tình huống cần replacement có chủ đích. |
| `-destroy` | Lập kế hoạch hủy các resource được quản lý. | Review quy trình teardown. |
| `-target=ADDRESS` | Giới hạn plan vào một resource hoặc module và các dependency cần thiết. | Tình huống khắc phục đặc biệt, không dùng như quy trình triển khai thường ngày. |
| `-parallelism=n` | Giới hạn số thao tác song song khi Terraform thực hiện các hoạt động liên quan. | Khi cần điều chỉnh tải hoặc API rate limit có chủ đích. |

### Lưu ý về `-target`

Targeting tạo một góc nhìn có chủ đích nhưng không đại diện đầy đủ cho toàn bộ cấu hình. Một plan dùng `-target` có thể bỏ qua thay đổi không nằm trong phạm vi mục tiêu, dù Terraform vẫn xét các dependency cần thiết. Chỉ dùng khi cần khôi phục hoặc xử lý tình huống đặc biệt; sau đó chạy plan đầy đủ để xác nhận toàn bộ cấu hình.

### Lưu ý về `-replace`

Ví dụ:

```bash
terraform plan -replace=aws_instance.application
```

Tùy chọn này yêu cầu Terraform lập kế hoạch thay thế địa chỉ resource được chỉ định. Nó không tự apply. Review kỹ thứ tự tạo/hủy, tên, capacity và dependency trước khi cho phép thực hiện.

### Lưu ý về `-destroy`

```bash
terraform plan -destroy
```

Lệnh này lập kế hoạch hủy các resource do cấu hình và state quản lý. Đây là thao tác có tác động lớn; hãy xác nhận workspace, backend, tài khoản và phạm vi state trước khi review hoặc apply kế hoạch hủy.

## 8. Lưu saved plan và apply đúng kế hoạch đã review

Thông thường, người vận hành chạy plan, xem kết quả rồi mới chạy apply. Trong quy trình cần phê duyệt hoặc CI/CD, nên lưu plan thành file để người review và bước apply dùng cùng một kế hoạch.

Tạo saved plan:

```bash
terraform plan -var-file="production.tfvars" -out=production.tfplan
```

Xem nội dung saved plan:

```bash
terraform show production.tfplan
terraform show -no-color production.tfplan
```

Nếu cần xử lý tự động, có thể dùng JSON:

```bash
terraform show -json production.tfplan
```

Sau khi kế hoạch được review và phê duyệt, apply chính file đó:

```bash
terraform apply production.tfplan
```

Khi truyền saved plan vào `terraform apply`, Terraform thực hiện kế hoạch đã lưu thay vì tạo một plan tương tác mới và hỏi xác nhận như lệnh apply không có file plan. Vì vậy, bước phê duyệt phải diễn ra trước lệnh này.

Saved plan có thể chứa giá trị cấu hình, thông tin nhạy cảm hoặc dữ liệu mà terminal đã che bớt. File plan không được xem là bản xuất vô hại. Hãy lưu trong artifact store có kiểm soát truy cập, mã hóa khi lưu và truyền, giới hạn thời gian lưu giữ, đồng thời không commit vào repository.

### Kế hoạch có thể trở nên lỗi thời

Saved plan gắn với state và ngữ cảnh tại thời điểm tạo. Nếu state thay đổi hoặc điều kiện cần thiết không còn phù hợp, Terraform có thể từ chối apply saved plan. Khi đó cần tạo plan mới và review lại; không cố áp dụng một kế hoạch cũ bằng cách bỏ qua kiểm tra bảo vệ.

## 9. State lock và thao tác đồng thời

Với backend hỗ trợ locking, Terraform tự khóa state trong các thao tác cần bảo vệ để tránh nhiều tiến trình cùng sửa state. `terraform plan` có thể cần lock trong quá trình đọc và lập kế hoạch tùy backend và thao tác. Nếu một pipeline khác đang chạy, lệnh có thể chờ hoặc báo state đang bị khóa.

Có thể chỉ định thời gian chờ:

```bash
terraform plan -lock-timeout=5m
```

Không nên dùng `-lock=false` như cách xử lý thông thường cho lỗi lock. Tắt khóa trong môi trường dùng chung có thể cho phép các tiến trình thao tác đồng thời trên cùng state, gây xung đột hoặc mất nhất quán. Hãy xác định tiến trình đang giữ lock và xử lý theo quy trình backend của tổ chức.

Trước khi lập kế hoạch, xác nhận:

- Backend trỏ đúng state của môi trường.
- Workspace được chọn đúng.
- Credential có quyền đọc state và truy vấn provider.
- Không có một quy trình triển khai khác đang thay đổi cùng state.
- Lock file provider và module được giữ nhất quán giữa các môi trường.

## 10. Dùng `-detailed-exitcode` trong CI/CD

Mặc định, mã thoát bằng 0 thường biểu thị lệnh thành công; mã khác 0 biểu thị lỗi. Khi thêm `-detailed-exitcode`, Terraform phân biệt ba trường hợp:

| Mã thoát | Ý nghĩa |
| ---: | --- |
| `0` | Plan thành công và không có thay đổi. |
| `1` | Có lỗi khi lập kế hoạch. |
| `2` | Plan thành công và có thay đổi được đề xuất. |

Ví dụ:

```bash
terraform plan -detailed-exitcode -input=false -var-file="production.tfvars"
```

Trong pipeline, mã `2` không nên bị hiểu là lỗi kỹ thuật; nó báo có thay đổi cần review. Mã `1` mới là lỗi. Cần cấu hình bước CI để xử lý ba trường hợp riêng biệt và bảo đảm plan có thay đổi sẽ đi qua bước phê duyệt phù hợp.

Một luồng CI/CD tham khảo:

```mermaid
flowchart TD
    A[Pull request hoặc commit] --> B[terraform init]
    B --> C[fmt -check và validate]
    C --> D[terraform plan -out]
    D --> E{Plan thành công?}
    E -- Không --> F[Trả lỗi và yêu cầu sửa]
    E -- Có --> G[Đăng kết quả plan an toàn]
    G --> H{Có thay đổi?}
    H -- Không --> I[Đánh dấu không có thay đổi]
    H -- Có --> J[Review và phê duyệt]
    J --> K[Apply saved plan]
    K --> L[Kiểm tra sau triển khai]
```

Trong thực tế, pipeline còn cần quản lý credential, state lock, workspace, artifact plan, quyền phê duyệt và chính sách bảo vệ log. Không đưa plan hoặc JSON chứa dữ liệu nhạy cảm vào pull request công khai.

## 11. Ví dụ thực hành: lập kế hoạch thay đổi ứng dụng

Giả sử module có resource EC2 và security group. Ta muốn tăng instance type, cập nhật tag và tạo security group mới.

**main.tf**

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "environment" {
  type = string
}

resource "aws_security_group" "application" {
  name        = "application-${var.environment}"
  description = "Security group for application"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.application.id]

  tags = {
    Name        = "application-${var.environment}"
    Environment = var.environment
  }
}
```

Để ví dụ hoàn chỉnh, khai báo thêm biến `vpc_id`:

```hcl
variable "vpc_id" {
  type = string
}
```

**production.tfvars**

```hcl
ami_id        = "ami-0123456789abcdef0"
instance_type = "t3.medium"
subnet_id     = "subnet-0123456789abcdef0"
vpc_id        = "vpc-0123456789abcdef0"
environment   = "production"
```

Lập kế hoạch:

```bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -var-file="production.tfvars" -out=production.tfplan
```

Review saved plan:

```bash
terraform show -no-color production.tfplan
```

Người review cần kiểm tra security group mới có đúng VPC và rule ingress mong muốn không; instance có được cập nhật tại chỗ hay cần thay thế; ID subnet và AMI có đúng môi trường không; có resource nào bị thay thế ngoài dự kiến không. Nếu plan đúng và đã được phê duyệt, bước triển khai mới chạy:

```bash
terraform apply production.tfplan
```

Ví dụ dùng ID giả lập để minh họa cú pháp. Khi áp dụng trong môi trường thật, các ID phải đến từ state, input hoặc data source phù hợp và credential phải trỏ đúng tài khoản.

## 12. Lỗi thường gặp khi chạy plan

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Terraform báo cần chạy init | Backend, provider hoặc module chưa được khởi tạo. | Chạy `terraform init` trong đúng root module. |
| Thiếu giá trị biến | Biến bắt buộc chưa được truyền từ nguồn đầu vào. | Kiểm tra `-var-file`, `-var`, biến môi trường và default. |
| Không truy cập được provider API | Credential, quyền, region hoặc endpoint sai. | Xác minh identity, provider alias và quyền đọc/refresh. |
| State đang bị khóa | Một tiến trình khác đang sử dụng cùng state. | Chờ tiến trình hoàn tất hoặc xử lý lock theo quy trình backend; không tắt lock tùy tiện. |
| Data source sẽ đọc trong apply | Đối số unknown hoặc dependency đang thay đổi. | Lần theo giá trị unknown và xác định việc trì hoãn có đúng thiết kế không. |
| Plan đề xuất replacement ngoài dự kiến | Thuộc tính buộc thay thế, provider thay đổi schema hoặc cấu hình khác state. | Đọc diff, kiểm tra provider version và lifecycle rule. |
| Plan phát hiện nhiều drift | Hạ tầng bị thay đổi ngoài Terraform hoặc state cũ. | Xác định nguồn thay đổi; quyết định cập nhật code hay dùng refresh-only để ghi nhận. |
| Saved plan không thể apply | State hoặc điều kiện môi trường đã thay đổi kể từ lúc tạo plan. | Tạo plan mới, review lại và phê duyệt lại. |
| Plan không thấy thay đổi thực tế | Có thể đã dùng `-refresh=false`, sai workspace hoặc sai backend. | Kiểm tra ngữ cảnh chạy và tạo plan đầy đủ với refresh mặc định. |

## 13. Những giới hạn cần nhớ khi review plan

Plan là ảnh chụp của cấu hình, state và thông tin provider tại thời điểm lập kế hoạch. Hạ tầng bên ngoài vẫn có thể thay đổi sau đó. Một data source có thể trả kết quả khác ở lần chạy sau; quota có thể bị một hệ thống khác sử dụng; credential hoặc quyền có thể thay đổi; API có thể từ chối thao tác dù plan đã thành công.

Vì vậy:

- Không xem plan thành công là bảo đảm apply chắc chắn thành công.
- Không xem plan là bằng chứng ứng dụng sẽ healthy sau khi resource được tạo.
- Không áp dụng saved plan cũ sau khi state hoặc cấu hình đã thay đổi.
- Không bỏ qua unknown values nếu chúng ảnh hưởng đến định danh hoặc số lượng resource.
- Không đưa plan, state hoặc JSON plan vào kênh không được phép chia sẻ.
- Không dùng `-target`, `-refresh=false` hoặc `-lock=false` như cách mặc định để làm plan dễ qua hơn.

## 14. Quy trình review plan có kiểm soát

Khi nhận một plan để phê duyệt, thực hiện theo trình tự:

1. **Xác nhận ngữ cảnh.** Kiểm tra repository, root module, backend, workspace, tài khoản, vùng và provider alias.
2. **Xác nhận đầu vào.** Kiểm tra tệp biến, biến môi trường, giá trị default và nguồn credential.
3. **Kiểm tra chất lượng cấu hình.** Xác nhận fmt, validate và provider lock file theo quy trình dự án.
4. **Đọc tổng quan.** Xem số resource tạo, cập nhật, thay thế và hủy.
5. **Đọc từng thay đổi quan trọng.** Ưu tiên database, network, IAM, storage, resource dùng chung và tài nguyên production.
6. **Kiểm tra replacement.** Xác định thuộc tính buộc thay thế, thứ tự tạo/hủy, tên và capacity tạm thời.
7. **Kiểm tra drift.** Phân biệt thay đổi do code với thay đổi ngoài Terraform và xác định chủ sở hữu thay đổi.
8. **Kiểm tra unknown và dependency.** Lần theo data source, module output, `count`, `for_each` và `depends_on`.
9. **Kiểm tra dữ liệu nhạy cảm.** Bảo vệ plan, state, output và log.
10. **Đánh giá rủi ro vận hành.** Xem quota, thời gian gián đoạn, backup, readiness, rollback và tác động chi phí.
11. **Phê duyệt đúng artifact.** Nếu dùng saved plan, apply đúng file đã review và bảo đảm artifact chưa bị thay thế.
12. **Kiểm tra sau apply.** Đối chiếu output, state, health check và trạng thái thực tế của dịch vụ.

## 15. Checklist

Trước khi chạy `terraform plan`:

- Đang ở đúng root module và đúng repository không?
- Backend và workspace có trỏ đúng môi trường không?
- Provider configuration có đúng tài khoản, vùng và role không?
- Đã chạy `terraform init`, `fmt -check` và `validate` chưa?
- Đã nạp đúng tệp biến và credential chưa?
- State lock có hoạt động và không bị một tiến trình khác giữ không?

Trước khi phê duyệt plan:

- Đã hiểu mọi resource được tạo, cập nhật, thay thế và hủy chưa?
- Replacement có đúng nguyên nhân và đúng thứ tự không?
- Có đủ tên, quota và capacity cho giai đoạn chuyển tiếp không?
- Drift đã được giải thích và có quyết định xử lý rõ ràng chưa?
- Unknown values có ảnh hưởng đến `count`, `for_each` hoặc resource quan trọng không?
- Data source, module và provider có đúng mục tiêu không?
- Saved plan, state và log đã được bảo vệ chưa?
- Artifact được apply có đúng là artifact đã review và phê duyệt không?

## Kết luận

`terraform plan` biến cấu hình Terraform thành một kế hoạch thay đổi có thể review trước khi hạ tầng được cập nhật. Để kết quả đáng tin cậy, cần dùng đúng backend, workspace, provider và biến đầu vào; hiểu các thao tác tạo, cập nhật, thay thế, hủy và đọc data source; đồng thời kiểm tra drift, unknown values, state lock và dữ liệu nhạy cảm. Saved plan giúp bước phê duyệt và apply dùng cùng một kế hoạch, nhưng chỉ nên triển khai sau khi artifact được review đúng môi trường và còn hợp lệ.
