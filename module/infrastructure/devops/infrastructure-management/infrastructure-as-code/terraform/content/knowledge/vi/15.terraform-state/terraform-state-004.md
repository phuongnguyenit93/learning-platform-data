# Liệt kê và xem đối tượng bằng terraform state list cùng state show

Terraform lưu thông tin về các đối tượng đang quản lý trong state. Khi cần biết cấu hình hiện tại đang theo dõi những resource nào hoặc muốn kiểm tra thuộc tính mà provider đã ghi nhận, hai lệnh thường dùng là `terraform state list` và `terraform state show`. Lệnh thứ nhất liệt kê địa chỉ các đối tượng trong state; lệnh thứ hai hiển thị chi tiết một resource instance theo địa chỉ đó.

Hai lệnh này hữu ích khi review hạ tầng, tìm resource cần kiểm tra, xác minh một module đã quản lý đối tượng nào và chuẩn bị thao tác state có kiểm soát. Chúng đọc dữ liệu state hiện có; không tự truy vấn để refresh hạ tầng và không thay thế `terraform plan` khi cần phát hiện drift.

## 1. Terraform state lưu những gì?

State là dữ liệu Terraform dùng để ánh xạ địa chỉ trong cấu hình với đối tượng thực tế trên nền tảng đích. Nó lưu thông tin nhận diện resource, các thuộc tính do provider trả về và metadata cần thiết để Terraform tiếp tục quản lý đối tượng ở những lần plan/apply sau.

Ví dụ, một cấu hình có resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Sau khi resource được tạo và ghi vào state, Terraform có thể lưu địa chỉ `aws_instance.web`, ID do AWS cấp, loại máy, địa chỉ IP và những thuộc tính provider đọc được. `terraform state list` cho biết địa chỉ nào đang có trong state; `terraform state show` cho phép xem các giá trị đã lưu của một instance.

State không phải bản sao đầy đủ của toàn bộ tài khoản cloud. Nó theo dõi những đối tượng thuộc phạm vi quản lý của cấu hình và lưu các thuộc tính provider cung cấp. Các resource, data source, module instance và workspace được phân biệt bằng địa chỉ và ngữ cảnh state tương ứng.

## 2. Kiểm tra đúng backend và workspace trước khi đọc

Các lệnh state thao tác trên state của cấu hình hiện tại: thư mục làm việc, backend đã khởi tạo và workspace đang được chọn. Trước khi kiểm tra, hãy chắc chắn đang ở đúng root module và môi trường.

```bash
terraform init
terraform workspace show
terraform workspace list
```

`terraform init` chuẩn bị backend và provider cho thư mục cấu hình. `terraform workspace show` hiển thị workspace hiện tại; `terraform workspace list` liệt kê các workspace mà backend hỗ trợ. Nếu dự án dùng remote backend, quyền truy cập và cấu hình backend quyết định state nào được đọc.

Một địa chỉ resource hợp lệ trong workspace development có thể không tồn tại trong workspace production. Vì vậy, nếu `state list` không hiển thị resource như mong đợi, hãy kiểm tra workspace, backend, thư mục làm việc và quyền truy cập trước khi kết luận resource đã bị xóa.

Workspace giúp một cấu hình dùng nhiều state riêng biệt trong cùng backend. Không nên xem việc đổi workspace là thao tác chuyển resource; mỗi workspace có state riêng và có thể trỏ tới tập tài nguyên khác nhau.

## 3. Liệt kê đối tượng bằng `terraform state list`

Lệnh cơ bản:

```bash
terraform state list
```

Lệnh trả về danh sách địa chỉ resource instance đang được ghi trong state hiện tại. Kết quả thường bao gồm managed resource và data source, với tiền tố `data.` dành cho data source.

Ví dụ đầu ra:

```text
aws_instance.web
aws_security_group.web
aws_vpc.main
data.aws_ami.ubuntu
module.database.aws_db_instance.primary
module.network.aws_subnet.private[0]
```

Đây là ví dụ minh họa. Địa chỉ thực tế phụ thuộc tên resource, module, `count`, `for_each` và cấu trúc cấu hình của dự án.

`state list` chỉ liệt kê địa chỉ. Nó không hiển thị các thuộc tính chi tiết như CIDR, ID, tags hoặc endpoint. Khi đã xác định địa chỉ cần kiểm tra, dùng `terraform state show`.

## 4. Lọc danh sách theo địa chỉ

Có thể truyền địa chỉ hoặc tiền tố địa chỉ để giới hạn kết quả:

```bash
terraform state list 'aws_instance.web'
terraform state list 'module.network'
terraform state list 'module.application["production"]'
```

Ví dụ đầu tiên tìm các instance thuộc resource `aws_instance.web`; ví dụ thứ hai giới hạn vào module `network`; ví dụ thứ ba giới hạn module instance có key `production`. Khi lọc theo module, kết quả có thể bao gồm các resource trong module con tương ứng.

Với resource dùng `count` hoặc `for_each`, kết quả có địa chỉ theo từng instance:

```text
aws_instance.worker[0]
aws_instance.worker[1]
aws_instance.service["api"]
aws_instance.service["batch"]
```

Nếu resource có nhiều instance, hãy dùng địa chỉ đầy đủ khi cần xem một instance cụ thể. Địa chỉ không có chỉ số hoặc key có thể chỉ là địa chỉ cấu hình gốc, chưa xác định instance nào.

## 5. Lọc theo ID với tùy chọn `-id`

Khi biết ID do provider cấp nhưng chưa biết địa chỉ Terraform, có thể dùng `-id` để tìm resource có ID khớp:

```bash
terraform state list -id=i-0123456789abcdef0
```

Lệnh này hữu ích khi có ID từ console hoặc log vận hành và cần tìm resource address trong state. ID phải khớp giá trị mà provider lưu cho đối tượng. Không phải mọi loại resource đều dùng trường `id` theo cùng cách, vì vậy kết quả phụ thuộc schema và cách provider biểu diễn đối tượng.

Nếu không có kết quả, có thể đối tượng không thuộc state hiện tại, đang nằm ở workspace khác, ID nhập sai hoặc resource type không có ID khớp theo cách lọc này. Không nên dùng việc không tìm thấy trong một state để kết luận tài nguyên không tồn tại trên nền tảng.

## 6. Hiểu resource address trong kết quả

Địa chỉ Terraform xác định vị trí một đối tượng trong cấu hình. Một số dạng thường gặp:

| Dạng địa chỉ | Ý nghĩa |
|---|---|
| `aws_vpc.main` | Resource không dùng `count` hoặc `for_each` |
| `aws_instance.web[0]` | Instance thứ nhất của resource dùng `count` |
| `aws_instance.web["api"]` | Instance có key `api` của resource dùng `for_each` |
| `module.network.aws_vpc.main` | Resource bên trong module `network` |
| `module.network.aws_subnet.private[0]` | Instance subnet có index 0 trong module `network` |
| `module.application["production"].aws_instance.web` | Resource bên trong module instance có key `production` |
| `data.aws_ami.ubuntu` | Data source có tên `ubuntu` |

Địa chỉ của resource nằm trong module lồng nhau có thể dài hơn, ví dụ `module.platform.module.network.aws_vpc.main`. Mỗi đoạn `module.<name>` thể hiện một cấp trong cây module; chỉ số hoặc key ngay sau tên module thể hiện instance khi module dùng `count` hoặc `for_each`.

Khi sao chép địa chỉ từ kết quả `state list` để dùng trong lệnh khác, hãy giữ nguyên dấu ngoặc, index và key. Thiếu một đoạn địa chỉ có thể khiến lệnh không tìm đúng instance.

## 7. Xem chi tiết bằng `terraform state show`

Sau khi có địa chỉ, dùng:

```bash
terraform state show aws_instance.web
```

Lệnh hiển thị các thuộc tính đã lưu trong state cho resource instance đó. Ví dụ đầu ra rút gọn:

```text
# aws_instance.web:
resource "aws_instance" "web" {
    ami                         = "ami-0123456789abcdef0"
    arn                         = "arn:aws:ec2:ap-southeast-1:123456789012:instance/i-0123456789abcdef0"
    id                          = "i-0123456789abcdef0"
    instance_type               = "t3.micro"
    private_ip                  = "10.20.1.15"
    public_ip                   = "198.51.100.20"
    subnet_id                   = "subnet-0123456789abcdef0"
    vpc_security_group_ids      = ["sg-0123456789abcdef0"]
}
```

Các giá trị chỉ là ví dụ minh họa, không phải dữ liệu của một môi trường thực. Đầu ra thực tế phụ thuộc resource type, phiên bản provider và những thuộc tính được lưu trong state.

`state show` hiển thị trạng thái đã ghi nhận, bao gồm các thuộc tính cấu hình và computed mà provider lưu. Nó không hiển thị toàn bộ schema có thể cấu hình của resource, cũng không phải bản render của file HCL.

## 8. Xem một instance dùng count hoặc for_each

Với resource có nhiều instance, hãy chỉ định index hoặc key cụ thể:

```bash
terraform state show 'aws_instance.worker[0]'
terraform state show 'aws_instance.service["api"]'
```

Với resource trong module:

```bash
terraform state show 'module.network.aws_vpc.main'
terraform state show 'module.application["production"].aws_instance.web'
```

Dùng dấu nháy đơn quanh địa chỉ giúp shell giữ nguyên dấu ngoặc vuông và dấu nháy kép của key. Cách này hữu ích trong Bash, PowerShell và nhiều shell khác khi địa chỉ có ký tự đặc biệt.

Nếu chỉ truyền địa chỉ resource gốc trong khi resource có nhiều instance, Terraform có thể yêu cầu chỉ định instance cụ thể. Hãy chạy `terraform state list` trước để sao chép đúng địa chỉ đầy đủ.

## 9. Xem data source trong state

Data source cũng có thể xuất hiện trong state và được liệt kê với tiền tố `data.`:

```bash
terraform state list 'data.aws_ami.ubuntu'
terraform state show 'data.aws_ami.ubuntu'
```

Ví dụ, một data source truy vấn AMI có thể lưu ID, tên image, owner, kiến trúc và metadata mà provider trả về. Các thuộc tính này có thể được resource khác tham chiếu, chẳng hạn `data.aws_ami.ubuntu.id` được truyền vào đối số `ami` của EC2 instance.

Data source là kết quả truy vấn, không phải resource mà Terraform tạo và quản lý vòng đời. Khi cần cập nhật dữ liệu đọc được, Terraform đánh giá lại data source trong plan/apply theo dependency và thời điểm các đối số truy vấn đã biết. `state show` chỉ cho xem kết quả đang lưu, không tự chạy lại truy vấn.

## 10. Phân biệt `terraform state show` với `terraform show`

Hai lệnh có tên gần nhau nhưng phạm vi khác nhau:

| Lệnh | Nội dung |
|---|---|
| `terraform state show ADDRESS` | Xem chi tiết một resource instance trong state |
| `terraform state list` | Liệt kê địa chỉ các đối tượng trong state |
| `terraform show` | Hiển thị toàn bộ state hiện tại hoặc nội dung plan đã lưu theo định dạng dễ đọc |
| `terraform show -json` | Xuất state hoặc saved plan theo cấu trúc JSON để công cụ khác xử lý |

`terraform state show` phù hợp khi người vận hành cần kiểm tra một instance. `terraform show` phù hợp khi cần xem tổng thể state hoặc đọc plan artifact. Nếu cần xử lý tự động, không nên parse văn bản trình bày của `state show`; hãy dùng giao diện JSON được hỗ trợ và bảo vệ dữ liệu đầu ra như dữ liệu nhạy cảm.

## 11. State show không phát hiện drift

`terraform state show` đọc dữ liệu hiện có trong state. Lệnh không gọi provider để làm mới thuộc tính từ API. Vì vậy, nếu một người thay đổi security group trên console sau lần apply gần nhất, `state show` có thể vẫn hiển thị giá trị cũ đã lưu.

Để kiểm tra khác biệt giữa state, cấu hình và hạ tầng thực tế, chạy:

```bash
terraform plan
```

Plan thông thường refresh các resource mà provider có thể đọc rồi so sánh với cấu hình. Nếu có drift, plan có thể thông báo đối tượng đã thay đổi ngoài Terraform và đề xuất hành động tương ứng. `state show` hữu ích để xem dữ liệu Terraform đang lưu; `plan` hữu ích để đánh giá trạng thái mới và hành động dự kiến.

Không nên dùng `terraform state show` như bằng chứng rằng hạ tầng thực tế đang có đúng giá trị được hiển thị. Hãy đối chiếu với plan hoặc công cụ quan sát của nền tảng khi cần xác minh trạng thái hiện thời.

## 12. Bảo vệ thông tin nhạy cảm khi xem state

State có thể chứa dữ liệu nhạy cảm như mật khẩu, token, chuỗi kết nối, địa chỉ nội bộ hoặc metadata không nên công khai. Tùy resource, provider và phiên bản Terraform, đầu ra chi tiết có thể chứa các giá trị cần được bảo vệ. Vì vậy, hãy coi kết quả `terraform state show` là dữ liệu vận hành nhạy cảm.

Thực hành an toàn:

- Chỉ chạy lệnh trong terminal và môi trường có quyền truy cập phù hợp.
- Không dán nguyên đầu ra state vào ticket, chat công khai hoặc log CI/CD.
- Không lưu output vào file chia sẻ nếu chưa giới hạn quyền đọc và thời gian lưu.
- Bảo vệ remote backend bằng phân quyền tối thiểu, mã hóa và audit log.
- Không commit state file vào Git hoặc kho mã nguồn.
- Dùng biến/output `sensitive` để hạn chế hiển thị ở các giao diện Terraform hỗ trợ, nhưng không xem đây là cơ chế mã hóa state.

Nếu cần chia sẻ kết quả để review, hãy trích đúng thuộc tính không nhạy cảm hoặc che giá trị trước khi gửi. Không cần chia sẻ toàn bộ state để giải thích một vấn đề về địa chỉ resource.

## 13. Các tùy chọn và lưu ý khi sử dụng

`terraform state list` hỗ trợ lọc theo địa chỉ và ID. `terraform state show` nhận một địa chỉ resource instance. Các lệnh có thể cần xác thực backend hoặc quyền đọc state từ hệ thống lưu trữ từ xa.

Ví dụ một số cách dùng thường gặp:

```bash
# Liệt kê toàn bộ địa chỉ
terraform state list

# Chỉ liệt kê resource trong module
terraform state list 'module.network'

# Tìm resource theo ID
terraform state list -id=i-0123456789abcdef0

# Xem một resource instance
terraform state show 'aws_instance.web'

# Xem một instance được quản lý bằng for_each
terraform state show 'aws_instance.service["api"]'
```

Các lệnh trên chỉ phục vụ đọc state. Không cần thêm `-lock=false` để xem dữ liệu; tắt locking khi không hiểu rõ tác động có thể làm tăng rủi ro khi có tiến trình khác đồng thời ghi state. Nếu backend báo lỗi khóa hoặc quyền, hãy kiểm tra tiến trình đang chạy và quyền truy cập thay vì cố vượt qua cơ chế bảo vệ.

## 14. Lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `No state file was found` hoặc không có state | Chưa apply/import, sai thư mục hoặc backend chưa khởi tạo | Kiểm tra root module, chạy `terraform init` và xác minh backend/workspace |
| Không tìm thấy địa chỉ trong state | Địa chỉ sai, instance không tồn tại hoặc đang ở workspace khác | Chạy `terraform state list`, sao chép đúng địa chỉ và kiểm tra workspace |
| Resource có nhiều instance nhưng state show không xác định được | Thiếu index của `count` hoặc key của `for_each` | Dùng địa chỉ đầy đủ như `[0]` hoặc `["api"]` |
| Không tìm thấy khi lọc `-id` | ID sai, resource nằm ở state khác hoặc provider lưu định danh theo cách khác | Kiểm tra ID và địa chỉ bằng danh sách đầy đủ; xác minh backend/workspace |
| Backend từ chối đọc state | Thiếu quyền, cấu hình backend sai hoặc không truy cập được remote storage | Kiểm tra danh tính, quyền đọc và cấu hình backend đúng môi trường |
| Output có dữ liệu nhạy cảm | State chứa thuộc tính bí mật hoặc nội bộ | Không chia sẻ output nguyên vẹn; giới hạn quyền terminal và log |
| State show không khớp console | State chưa được refresh kể từ thay đổi ngoài Terraform | Chạy `terraform plan` để refresh và phát hiện drift |

Không chỉnh sửa trực tiếp state file để sửa kết quả `state show`. Nếu phát hiện địa chỉ hoặc metadata cần điều chỉnh, hãy xác định đúng mục tiêu và dùng quy trình state operation có review, backup và xác minh trước/sau.

## 15. Quy trình kiểm tra resource an toàn

Khi cần tìm và xem một đối tượng, có thể thực hiện theo trình tự:

1. Chuyển tới đúng thư mục root module và xác minh backend đã khởi tạo.
2. Kiểm tra workspace bằng `terraform workspace show`.
3. Chạy `terraform state list` để xem các địa chỉ đang được quản lý.
4. Nếu chưa biết địa chỉ, lọc theo module, resource address hoặc ID.
5. Sao chép chính xác địa chỉ, gồm module path, index hoặc key nếu có.
6. Chạy `terraform state show ADDRESS` để xem thuộc tính đã lưu.
7. Bảo vệ đầu ra vì state có thể chứa dữ liệu nhạy cảm.
8. Nếu mục tiêu là xác minh drift hoặc trạng thái hạ tầng hiện tại, tạo `terraform plan` và review kết quả.

`terraform state list` giúp trả lời “Terraform đang theo dõi những địa chỉ nào?”, còn `terraform state show` giúp trả lời “State đang lưu những thuộc tính gì cho instance này?”. Khi kết hợp đúng với workspace, backend và `terraform plan`, người vận hành có thể điều tra state chính xác, nhận diện sai lệch và chuẩn bị các thay đổi hạ tầng có kiểm soát.
