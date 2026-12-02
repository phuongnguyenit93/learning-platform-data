# Bản xem trước thể hiện tạo, sửa, thay thế và xóa như thế nào

Trước khi áp dụng một thay đổi Infrastructure as Code (IaC), người vận hành cần biết công cụ dự kiến tác động tới những tài nguyên nào. Một chỉnh sửa nhỏ trong mã có thể chỉ cập nhật một nhãn, nhưng cũng có thể khiến máy chủ bị thay thế, volume bị xóa hoặc quy tắc mạng bị mở rộng. Nếu chỉ đọc phần mã đã sửa mà không xem kết quả đối chiếu với hạ tầng hiện tại, nhóm có thể bỏ sót tác động quan trọng.

**Bản xem trước thay đổi (plan hoặc preview) là kết quả phân tích cho biết công cụ IaC dự kiến tạo, cập nhật, thay thế, xóa hoặc đọc những tài nguyên nào để đưa hạ tầng tới trạng thái mong muốn.** Với Terraform, lệnh `terraform plan` đọc cấu hình, state và thông tin từ provider để xây dựng kế hoạch. Người vận hành có thể xem kế hoạch trước khi dùng `terraform apply` để thực thi.

Plan giúp trả lời ba câu hỏi: tài nguyên nào bị ảnh hưởng, hành động nào sẽ được thực hiện và vì sao công cụ cho rằng hành động đó cần thiết. Nó là cơ sở quan trọng cho review và phê duyệt thay đổi. Tuy nhiên, plan phản ánh những gì công cụ biết tại thời điểm tạo kế hoạch; trạng thái thực tế hoặc đầu vào có thể thay đổi trước khi apply.

## Plan nằm ở đâu trong vòng đời thay đổi?

Một công cụ IaC thường so sánh ba nguồn thông tin:

- **Cấu hình mong muốn:** mã IaC mô tả tài nguyên và thuộc tính mà nhóm muốn có.
- **State:** dữ liệu ghi nhận các tài nguyên đã được công cụ quản lý và mối liên hệ giữa địa chỉ trong mã với tài nguyên thực tế.
- **Hạ tầng thực tế:** thuộc tính mà provider hoặc API đọc được từ nền tảng đang vận hành.

Terraform dùng những thông tin này để xác định sự khác biệt và lập kế hoạch hành động. Ở lần plan thông thường, Terraform cũng làm mới thông tin về các đối tượng từ provider trước khi tính toán, trừ khi người dùng thay đổi hành vi refresh bằng tùy chọn phù hợp.

```mermaid
flowchart TD
    A[Mã IaC và biến đầu vào] --> D[Terraform plan]
    B[State hiện tại] --> D
    C[Hạ tầng thực tế qua provider] --> D
    D --> E[Danh sách hành động dự kiến]
    E --> F[Review tác động và dependency]
    F --> G{Được phê duyệt?}
    G -- Không --> H[Sửa mã hoặc dừng]
    H --> A
    G -- Có --> I[Terraform apply]
    I --> J[Cập nhật hạ tầng và state]
    J --> K[Xác minh sau triển khai]
```

Plan không trực tiếp thay đổi tài nguyên từ xa. Nó mô tả các thao tác dự kiến và giúp người vận hành phát hiện hành động bất ngờ trước khi thực thi. Khi đã được phê duyệt, nhóm có thể áp dụng chính plan đã lưu để giữ mối liên hệ giữa nội dung review và lần triển khai.

## Những loại hành động trong Terraform plan

Terraform biểu diễn hành động theo từng resource. Các ký hiệu thường gặp trong đầu ra dạng văn bản:

| Ký hiệu | Hành động | Ý nghĩa |
|---|---|---|
| `+` | Create | Tạo một tài nguyên mới |
| `~` | Update in-place | Cập nhật thuộc tính của tài nguyên hiện có mà không thay thế tài nguyên |
| `-` | Destroy | Xóa tài nguyên hiện có |
| `-/+` | Destroy then create | Xóa tài nguyên cũ rồi tạo tài nguyên mới để thay thế |
| `+/-` | Create then destroy | Tạo tài nguyên thay thế trước, sau đó mới xóa tài nguyên cũ; thường liên quan đến `create_before_destroy` |
| `<=` | Read during apply | Đọc dữ liệu trong giai đoạn apply vì giá trị cần thiết chưa thể xác định ở bước plan |
| ` ` hoặc không có ký hiệu thay đổi | No-op | Không có hành động thay đổi đối với tài nguyên đó |

Các ký hiệu trong bảng là cách trình bày phổ biến của Terraform CLI. Cách hiển thị chi tiết có thể khác giữa phiên bản hoặc công cụ IaC, nhưng ý nghĩa review vẫn là xác định tài nguyên được tạo, cập nhật, thay thế, xóa hoặc đọc.

### Tạo tài nguyên mới (`+`)

Khi mã khai báo một resource mới và state chưa có tài nguyên tương ứng, plan thường hiển thị hành động create.

Ví dụ:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-production-logs-2026"
}
```

Plan rút gọn có thể hiển thị:

```text
# aws_s3_bucket.logs will be created
+ resource "aws_s3_bucket" "logs" {
    + bucket = "example-production-logs-2026"
    + id     = (known after apply)
  }
```

`+` cho biết Terraform dự kiến tạo bucket. `id` chưa biết trước vì nhà cung cấp cấp giá trị khi tạo tài nguyên. Người review cần xác nhận tên, account, region, mã hóa, quyền truy cập, chính sách lưu trữ và các thuộc tính bảo mật liên quan. Việc plan chỉ ra create không tự chứng minh cấu hình mới đã an toàn.

### Cập nhật tại chỗ (`~`)

Khi tài nguyên vẫn giữ nguyên định danh nhưng một hoặc nhiều thuộc tính có thể thay đổi tại chỗ, Terraform thường hiển thị `~`.

Ví dụ:

```hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Allow application traffic from approved network"

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

Nếu dải mạng được đổi thành một CIDR khác và provider hỗ trợ cập nhật thuộc tính tương ứng tại chỗ, plan có thể hiển thị:

```text
# aws_security_group.application will be updated in-place
~ resource "aws_security_group" "application" {
      ~ ingress[0].cidr_blocks = [
          - "10.20.0.0/16",
          + "10.30.0.0/16",
        ]
    }
```

Đây là ví dụ minh họa cách đọc diff. Thay đổi CIDR có thể làm một nhóm client mất quyền kết nối hoặc mở quyền cho một mạng khác. Reviewer cần hiểu ý nghĩa vận hành của giá trị cũ và mới, kể cả khi Terraform chỉ cập nhật tại chỗ.

### Thay thế tài nguyên (`-/+` hoặc `+/-`)

Một số thuộc tính không thể thay đổi sau khi tài nguyên được tạo. Khi thuộc tính đó đổi, provider yêu cầu thay thế resource. Terraform phải tạo một tài nguyên mới hoặc xóa tài nguyên cũ rồi tạo lại.

Plan có thể hiển thị:

```text
# aws_instance.application must be replaced
-/+ resource "aws_instance" "application" {
      ~ ami = "ami-old" -> "ami-new" # forces replacement
      ...
    }
```

`must be replaced` và chú thích `forces replacement` cho biết thay đổi không thể áp dụng tại chỗ theo schema/hành vi provider. `-/+` biểu thị xóa trước rồi tạo sau. Nếu tài nguyên có địa chỉ IP, ổ đĩa, dữ liệu cục bộ hoặc phụ thuộc từ dịch vụ khác, việc thay thế có thể gây gián đoạn hoặc mất dữ liệu.

Trong một số trường hợp, cấu hình có thể dùng lifecycle `create_before_destroy` để tạo tài nguyên mới trước khi xóa tài nguyên cũ. Khi đó plan có thể biểu diễn thứ tự `+/-`. Cách này giảm thời gian gián đoạn nếu nền tảng cho phép hai tài nguyên cùng tồn tại, nhưng không bảo đảm chuyển đổi không gián đoạn: có thể gặp xung đột tên, quota, địa chỉ IP, giới hạn số lượng hoặc phụ thuộc cần chuyển sang tài nguyên mới.

### Xóa tài nguyên (`-`)

Nếu một resource bị loại khỏi cấu hình và đang được quản lý trong state, Terraform thường dự kiến xóa tài nguyên từ xa.

Ví dụ:

```text
# aws_s3_bucket.legacy_logs will be destroyed
- resource "aws_s3_bucket" "legacy_logs" {
    - bucket = "example-legacy-logs" -> null
    - id     = "example-legacy-logs" -> null
  }
```

Xóa một resource khỏi mã không chỉ là xóa vài dòng cấu hình. Hành động này có thể xóa dữ liệu, endpoint, quyền truy cập hoặc thành phần mà dịch vụ khác đang sử dụng. Trước khi phê duyệt, cần kiểm tra chính sách bảo vệ, backup, retention, phụ thuộc và khả năng khôi phục.

Nếu mục tiêu chỉ là ngừng quản lý tài nguyên bằng state mà vẫn giữ tài nguyên thực tế, cần dùng quy trình tách khỏi state phù hợp, chẳng hạn `removed` block với `destroy = false` ở phiên bản Terraform hỗ trợ hoặc lệnh state tương ứng theo quy trình được kiểm soát. Không xóa resource khỏi mã một cách tùy tiện nếu không muốn công cụ phá hủy tài nguyên.

## Vì sao một thay đổi dẫn đến create, update, replace hoặc destroy?

Hành động được chọn phụ thuộc vào sự khác nhau giữa cấu hình, state và thuộc tính thực tế, cùng quy tắc của provider. Những nguyên nhân thường gặp:

- Thêm một resource mới vào cấu hình.
- Thay đổi thuộc tính có thể cập nhật tại chỗ.
- Thay đổi thuộc tính mà API/provider yêu cầu tạo lại tài nguyên.
- Xóa resource khỏi cấu hình khi resource vẫn được state quản lý.
- Đổi địa chỉ resource do đổi tên hoặc di chuyển module mà không khai báo migration phù hợp.
- Provider phát hiện thuộc tính thực tế khác với state hoặc cấu hình.
- Thay đổi đầu vào module, biến môi trường hoặc nguồn dữ liệu làm thay đổi các resource phụ thuộc.

Một số thay đổi trông như không liên quan nhưng có thể tác động dây chuyền. Ví dụ, thay CIDR của VPC có thể ảnh hưởng subnet, route, firewall và máy chủ; thay ID image có thể khiến instance bị thay thế; đổi tên resource trong mã có thể làm Terraform nghĩ resource cũ bị xóa và resource mới được tạo nếu không khai báo việc di chuyển địa chỉ state.

## Đọc diff thuộc tính cũ và mới

Trong plan, dấu `-` ở trước giá trị thường biểu thị giá trị hiện tại bị loại bỏ; dấu `+` biểu thị giá trị mới được đặt. Dấu `~` ở đầu resource thường cho biết resource được cập nhật. Reviewer cần đọc từng thuộc tính có ý nghĩa, thay vì chỉ nhìn dòng tổng kết.

Ví dụ:

```text
~ resource "aws_instance" "worker" {
      ~ instance_type = "t3.small" -> "t3.medium"
      ~ tags = {
          ~ "Environment" = "test" -> "production"
        }
    }
```

Plan cho thấy kích thước máy và nhãn môi trường thay đổi. Dù ví dụ này hiển thị một cập nhật tại chỗ, reviewer vẫn cần xác minh chi phí, tải dự kiến, chính sách môi trường và liệu tài nguyên có đúng thuộc production hay không.

Một diff có thể chứa nhiều trường computed hoặc trường không thay đổi. Hãy tập trung vào những thuộc tính có ý nghĩa đối với bảo mật, kết nối, dữ liệu, hiệu năng, chi phí và vòng đời tài nguyên.

## Giá trị chưa biết trước khi apply

Terraform có thể không biết một số giá trị cho tới khi tài nguyên phụ thuộc được tạo hoặc provider trả kết quả ở giai đoạn apply. CLI thường hiển thị:

```text
id = (known after apply)
```

Đây không nhất thiết là lỗi. Ví dụ, ID của một VPC mới chỉ có sau khi API tạo VPC. Resource subnet tham chiếu ID đó có thể được lập kế hoạch dù ID cụ thể chưa được biết.

Tuy nhiên, reviewer cần phân biệt:

- Giá trị chưa biết là kết quả tự nhiên của việc tạo tài nguyên mới.
- Giá trị chưa biết xuất hiện do dependency chưa được xác định hoặc data source phải đọc trong apply.
- Giá trị chưa biết nằm ở thuộc tính nhạy cảm hoặc ảnh hưởng quyết định bảo mật, khiến reviewer chưa thể đánh giá đầy đủ.

Nếu một giá trị quan trọng không thể xem trước, cần tìm hiểu nguồn của nó, kiểm tra ràng buộc đầu vào và xem xét có cần tách thay đổi thành nhiều giai đoạn hay không. Không nên phê duyệt một hành động có tác động lớn chỉ vì phần giá trị quan trọng được hiển thị là `known after apply`.

## No-op và read: khi plan không thay đổi tài nguyên

Nếu cấu hình và trạng thái được quản lý đã phù hợp, Terraform có thể báo không có thay đổi:

```text
No changes. Your infrastructure matches the configuration.
```

No-op có nghĩa là Terraform không đề xuất hành động thay đổi tài nguyên trong phạm vi mà provider và state có thể quan sát. Nó không chứng minh toàn bộ hệ thống không có sai lệch. Một thuộc tính không được provider hỗ trợ đọc, một tài nguyên nằm ngoài state hoặc một hệ thống bên ngoài Terraform quản lý có thể không xuất hiện trong kết quả.

Plan cũng có thể cần đọc data source trong giai đoạn apply, được biểu diễn bằng `<=`. Điều này xảy ra khi dữ liệu phụ thuộc vào một giá trị chỉ biết sau khi tạo hoặc cập nhật resource. Reviewer cần xem dữ liệu đó được dùng ở đâu và nó có thể ảnh hưởng tới tài nguyên tiếp theo như thế nào.

## Tổng kết plan và phạm vi tác động

Cuối đầu ra plan thường có phần tổng kết số lượng hành động, ví dụ:

```text
Plan: 2 to add, 1 to change, 1 to destroy.
```

Tổng kết giúp nhận biết nhanh quy mô, nhưng không thể thay thế việc đọc từng resource. Một hành động destroy đơn lẻ có thể xóa cơ sở dữ liệu quan trọng hơn nhiều so với hàng chục resource tạo mới.

Khi review tổng kết, hãy:

1. Xác định mọi hành động destroy và replace.
2. Kiểm tra tài nguyên có dữ liệu bền vững, endpoint công khai hoặc phụ thuộc quan trọng.
3. Xác định resource mới có được tạo ở đúng account, project, region và môi trường.
4. Kiểm tra cập nhật IAM, firewall, route, encryption, backup và retention.
5. Đối chiếu số lượng và hành động với mục tiêu PR hoặc yêu cầu thay đổi.
6. Điều tra mọi resource nằm ngoài phạm vi dự kiến.

Không nên đánh giá rủi ro chỉ bằng số lượng. Mức độ quan trọng của resource, khả năng đảo ngược và tác động tới dịch vụ mới là cơ sở quyết định.

## Plan phát hiện drift như thế nào?

Configuration drift là sự khác biệt giữa cấu hình được quản lý và hạ tầng thực tế. Ví dụ, mã IaC giới hạn cổng quản trị vào mạng nội bộ, nhưng một người đã mở cổng đó trực tiếp trên giao diện cloud.

Trong plan thông thường, Terraform làm mới các thuộc tính mà provider có thể đọc rồi so sánh với cấu hình và state. Nếu phát hiện khác biệt, plan có thể đề xuất cập nhật tài nguyên để đưa nó về trạng thái khai báo.

Ví dụ:

- Mã khai báo `ingress` chỉ cho phép `10.20.0.0/16`.
- Một thao tác thủ công thay đổi rule thực tế thành `0.0.0.0/0`.
- Provider đọc được rule mới và Terraform phát hiện khác biệt.
- Plan có thể đề xuất khôi phục rule về `10.20.0.0/16`.

Không nên tự động apply mọi thay đổi drift mà chưa tìm hiểu nguyên nhân. Thay đổi ngoài mã có thể là biện pháp xử lý sự cố đã được phê duyệt nhưng chưa cập nhật Git. Hãy xác định ai thay đổi, vì sao, phạm vi ảnh hưởng và quyết định cập nhật mã hay khôi phục tài nguyên.

Nếu chỉ muốn cập nhật state để phản ánh trạng thái thực tế mà không thay đổi hạ tầng, Terraform có chế độ refresh-only:

```bash
terraform plan -refresh-only
```

Chế độ này tạo kế hoạch cập nhật state và các giá trị output theo thông tin đọc từ provider. Khi được apply, nó không dùng kế hoạch đó để sửa hạ tầng về cấu hình khai báo. Đây là cách hỗ trợ đánh giá và ghi nhận drift, nhưng vẫn cần review trước khi cập nhật state.

## Các tùy chọn plan cần biết

| Lệnh hoặc tùy chọn | Mục đích | Lưu ý khi dùng |
|---|---|---|
| `terraform plan` | Tạo plan thông thường | Đọc state, cấu hình và làm mới thông tin từ provider theo mặc định |
| `terraform plan -out=tfplan` | Lưu plan thành tệp | Bảo vệ tệp vì có thể chứa dữ liệu nhạy cảm và chi tiết hạ tầng |
| `terraform show tfplan` | Xem nội dung plan đã lưu | Dùng để review artifact đã tạo |
| `terraform plan -refresh-only` | Lập kế hoạch cập nhật state theo hạ tầng thực tế | Hữu ích khi điều tra drift; apply sẽ cập nhật state, không hội tụ hạ tầng |
| `terraform plan -destroy` | Lập kế hoạch phá hủy tài nguyên được quản lý trong phạm vi hiện tại | Chỉ dùng trong quy trình teardown được phê duyệt |
| `terraform plan -target=...` | Giới hạn plan vào một địa chỉ resource/module và dependency liên quan | Chỉ dùng cho trường hợp đặc biệt; có thể bỏ sót thay đổi cần thiết ở phần còn lại |
| `terraform plan -var-file=...` | Cấp biến từ một tệp | Xác minh đúng tệp biến và môi trường; bảo vệ nếu có dữ liệu nhạy cảm |

`-refresh=false` có thể bỏ qua việc làm mới thông tin từ provider trước khi lập plan, nhưng có nguy cơ không phát hiện thay đổi ngoài mã. Chỉ dùng khi đã hiểu rõ lý do và tác động; không dùng như cách xử lý mặc định khi API hoặc provider gặp lỗi.

`-target` cũng không phải cơ chế triển khai thường xuyên. Việc giới hạn phạm vi có thể tạo ra trạng thái chỉ được cập nhật một phần và khiến dependency hoặc thay đổi khác chưa được xử lý. Sau khi dùng trong tình huống đặc biệt, cần chạy plan đầy đủ để xác nhận toàn bộ cấu hình hội tụ.

## Saved plan: giữ kế hoạch được review gắn với lần apply

Trong CI/CD, cách đáng tin cậy là tạo một plan artifact từ commit và đầu vào đã xác định, review artifact đó rồi áp dụng đúng artifact nếu nó còn hợp lệ.

Ví dụ:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

Sau khi được phê duyệt:

```bash
terraform apply tfplan
```

Khi `terraform apply` nhận một saved plan, Terraform thực thi kế hoạch đã lưu thay vì tự tạo một plan tương tác mới. Điều này giúp giảm khoảng cách giữa kế hoạch được review và hành động thực tế.

Tuy nhiên, saved plan không phải giấy phép apply vô thời hạn. Nếu state đã thay đổi hoặc plan không còn hợp lệ, Terraform có thể từ chối áp dụng. Khi đó, cần tạo plan mới và review lại. Pipeline không nên cố áp dụng plan cũ bằng cách bỏ qua lỗi.

Plan file có thể chứa giá trị nhạy cảm, bao gồm dữ liệu mà CLI đã che trong phần hiển thị. Cần:

- Lưu plan trong artifact store có quyền truy cập giới hạn.
- Gắn artifact với commit, môi trường, backend/state và metadata của lần chạy.
- Giới hạn thời gian lưu và không công khai URL tải plan.
- Không đưa plan file vào Git hoặc log chung.
- Xóa artifact theo chính sách sau khi hoàn tất triển khai và kiểm toán.

## Quy trình review plan trong pull request

Một quy trình review plan có thể thực hiện như sau:

1. CI kiểm tra định dạng, cú pháp, dependency và policy của mã IaC.
2. Pipeline xác định chính xác môi trường, backend, account/project và bộ biến đầu vào.
3. Terraform tạo plan từ commit đang được review.
4. Pipeline lưu plan artifact và tạo phần tóm tắt an toàn cho reviewer.
5. Reviewer đọc diff mã và từng hành động trong plan, đặc biệt là replace, destroy, IAM, network và dữ liệu.
6. Nếu plan có hành động ngoài dự kiến, tác giả sửa mã hoặc giải thích và bổ sung bằng chứng.
7. Sau khi PR được phê duyệt và merge, pipeline triển khai xác nhận artifact vẫn gắn với đúng commit, state và môi trường.
8. Người có thẩm quyền phê duyệt apply theo rủi ro; pipeline áp dụng saved plan.
9. Sau apply, kiểm tra tài nguyên, health check, log và metric; lưu kết quả triển khai.

Một pull request được approve không nhất thiết đồng nghĩa với quyền apply production. Review mã, review plan, merge và deployment approval là các mốc có thể được tách riêng.

## Các giới hạn của bản xem trước

Plan rất hữu ích nhưng không phải bản sao hoàn hảo của tương lai. Một số giới hạn cần hiểu:

- **Thời điểm quan sát:** hạ tầng có thể thay đổi sau khi plan được tạo và trước khi apply.
- **Giá trị chưa biết:** provider có thể chỉ trả một số ID hoặc thuộc tính sau khi tạo tài nguyên.
- **Khả năng đọc của provider:** công cụ chỉ phát hiện được những thuộc tính mà provider/API hỗ trợ đọc và biểu diễn.
- **Tác động bên ngoài:** dịch vụ khác, script hoặc người vận hành có thể thay đổi tài nguyên ngoài phạm vi state.
- **Hành vi API:** quota, eventual consistency, lỗi mạng hoặc thay đổi từ nhà cung cấp có thể làm apply thất bại dù plan thành công.
- **Tác động nghiệp vụ:** plan không thể tự quyết định việc xóa database có chấp nhận được hay một thay đổi route có ảnh hưởng tới khách hàng hay không.
- **Script và provisioner:** hành động tùy ý có thể có tác động mà Terraform không mô tả đầy đủ trong resource diff.

Vì vậy, plan phải được xem cùng tài liệu kiến trúc, yêu cầu thay đổi, chính sách bảo mật, dependency và hiểu biết của chủ sở hữu hệ thống.

## Ví dụ tổng hợp: thay đổi máy chủ ứng dụng

Giả sử một nhóm cần nâng cấp image của nhóm máy chủ web và tăng kích thước instance. Mã có thể thay đổi:

```hcl
variable "application_ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.application_ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "web-production"
    Environment = "production"
  }
}
```

Pipeline cấp `application_ami_id` và `instance_type` đã được chọn, sau đó chạy plan. Giả sử provider cho biết thay image yêu cầu thay thế instance, còn thay instance type có thể cập nhật theo quy tắc nền tảng. Plan có thể cho thấy:

```text
# aws_instance.web must be replaced
-/+ resource "aws_instance" "web" {
      ~ ami           = "ami-previous" -> "ami-approved" # forces replacement
      ~ instance_type = "t3.small" -> "t3.medium"
      ...
    }

Plan: 1 to add, 0 to change, 1 to destroy.
```

Đây là đầu ra minh họa để giải thích hành động replace; chi tiết thực tế phụ thuộc provider và các thuộc tính khác. Reviewer cần hỏi:

1. Image mới đã được kiểm thử và phê duyệt chưa?
2. Tài nguyên có dữ liệu cục bộ cần giữ không, hay dữ liệu đã nằm trên volume/dịch vụ riêng?
3. Thay thế instance có làm đổi IP hoặc đăng ký lại target group không?
4. Có đủ quota và khả năng tạo máy mới trước khi xóa máy cũ không?
5. Có thể dùng rolling replacement hoặc `create_before_destroy` không?
6. Health check nào xác nhận máy mới sẵn sàng trước khi chuyển lưu lượng?
7. Phương án phục hồi nếu image mới không khởi động được là gì?

Nếu hệ thống dùng Auto Scaling Group hoặc cơ chế rollout riêng, cách thay đổi có thể khác với một instance độc lập. Người review cần đánh giá đúng mô hình triển khai thực tế, không chỉ dựa vào ký hiệu trong plan.

## Những lỗi thường gặp khi đọc plan

- **Chỉ nhìn dòng tổng kết:** một resource destroy có thể nguy hiểm hơn nhiều resource create. Đọc từng hành động và thuộc tính quan trọng.
- **Coi replace như update:** thay thế có thể đổi ID, IP, endpoint hoặc làm gián đoạn dịch vụ. Xác định thứ tự và phương án chuyển đổi.
- **Bỏ qua `forces replacement`:** chú thích này giải thích vì sao provider yêu cầu thay tài nguyên. Cần hiểu thuộc tính gây ra thay thế.
- **Bỏ qua unknown values:** một giá trị chưa biết có thể ảnh hưởng tới quyết định bảo mật hoặc kết nối. Xác định nguồn và kiểm tra ràng buộc.
- **Cho rằng no-op chứng minh toàn hệ thống không drift:** provider chỉ quan sát được phạm vi hỗ trợ. Kết hợp với kiểm tra và giám sát khác.
- **Apply plan được tạo từ commit hoặc state cũ:** kế hoạch có thể lỗi thời hoặc không còn hợp lệ. Tạo lại và review khi điều kiện thay đổi.
- **Đưa plan file lên repository:** plan có thể chứa dữ liệu nhạy cảm. Lưu trong artifact store được bảo vệ.
- **Dùng `-target` để né một phần lỗi thường xuyên:** plan một phần có thể bỏ sót dependency. Khắc phục nguyên nhân và chạy plan đầy đủ.
- **Tự động apply mọi plan xanh:** kiểm tra tự động không thay thế đánh giá rủi ro của người có trách nhiệm.
- **Nhầm drift với thay đổi được phê duyệt:** điều tra nguồn thay đổi trước khi quyết định hội tụ hoặc cập nhật mã.

## Checklist cho người review

Trước khi chấp thuận một plan, hãy kiểm tra:

**Đúng phạm vi**

- Đúng root module, workspace, backend/state, account/project, region và môi trường.
- Đúng commit và bộ biến đầu vào của yêu cầu thay đổi.
- Plan được tạo gần thời điểm triển khai và state chưa thay đổi theo cách làm plan lỗi thời.

**Hành động dự kiến**

- Đã đọc mọi resource create, update, replace và destroy.
- Đã hiểu lý do của từng thao tác replace.
- Không có hành động xóa hoặc thay thế dữ liệu ngoài dự kiến.
- Các giá trị `known after apply` quan trọng đã được đánh giá.
- Dependency và thứ tự thay đổi phù hợp.

**Tác động vận hành và bảo mật**

- Mạng, IAM, firewall, encryption, backup và retention vẫn đáp ứng yêu cầu.
- Chi phí, quota, hiệu năng và tính sẵn sàng đã được xem xét.
- Drift đã được điều tra; thay đổi thủ công hợp lệ được phản ánh đúng vào nguồn sự thật.
- Có phương án phục hồi phù hợp với khả năng đảo ngược của thao tác.

**Áp dụng và lưu bằng chứng**

- Saved plan được bảo vệ và gắn với đúng commit/môi trường.
- Phê duyệt apply đã được cấp theo quy định.
- Pipeline dùng đúng plan đã review hoặc tạo plan mới khi điều kiện thay đổi.
- Có kiểm tra sau apply và lưu kết quả triển khai.

## Kết luận

Bản xem trước là bước quan trọng để hiểu công cụ IaC sẽ tác động tới hạ tầng như thế nào. Ký hiệu create, update, replace, destroy, read và no-op cho biết loại hành động; diff thuộc tính giải thích giá trị cũ và mới; unknown values và dependency cho biết phần nào chỉ được xác định khi apply. Người review cần đọc từng hành động trong bối cảnh dữ liệu, bảo mật, kết nối và vòng đời dịch vụ.

Khi plan được tạo từ mã và đầu vào đã kiểm soát, được review cùng diff, lưu an toàn và áp dụng đúng artifact đã phê duyệt, nhóm có thể giảm thay đổi bất ngờ và truy vết tốt hơn từ ý định trong Git đến tác động thực tế. Plan không thay thế giám sát hay đánh giá chuyên môn, nhưng cung cấp bằng chứng cụ thể để quyết định trước khi thay đổi hạ tầng.
