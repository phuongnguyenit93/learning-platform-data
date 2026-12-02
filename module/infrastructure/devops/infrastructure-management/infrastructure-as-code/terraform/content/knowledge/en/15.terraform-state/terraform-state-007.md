# Đọc state phục vụ điều tra và tránh sửa JSON trực tiếp

## 1. State giữ vai trò gì trong Terraform?

Terraform dùng state để ghi nhận các đối tượng hạ tầng mà một cấu hình đang quản lý. State liên kết địa chỉ resource trong cấu hình với định danh và thuộc tính của đối tượng thực tế do provider quản lý. Nhờ đó, Terraform có thể so sánh cấu hình mong muốn với trạng thái đã biết và lập kế hoạch cho lần thay đổi tiếp theo.

Ví dụ, cấu hình có resource:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

State có thể lưu địa chỉ `aws_instance.app`, ID do AWS cấp, loại máy hiện tại, subnet, tags và các thuộc tính khác mà provider trả về. Khi cấu hình đổi `instance_type` thành `t3.medium`, Terraform dùng state và thông tin refresh từ provider để xác định hành động cần thiết.

State không đơn thuần là bản sao cấu hình HCL. Nó chứa dữ liệu liên kết với tài nguyên thực tế, metadata quản lý và có thể cả thông tin nhạy cảm. Một số thuộc tính trong state không được khai báo trực tiếp trong cấu hình nhưng vẫn cần để Terraform quản lý vòng đời tài nguyên.

Vì vậy, khi điều tra sự cố, người vận hành cần biết cách đọc state bằng các lệnh Terraform phù hợp, hiểu giới hạn của JSON và bảo vệ dữ liệu được xuất ra.

## 2. Phân biệt cấu hình, state và hạ tầng thực tế

Ba thành phần này trả lời những câu hỏi khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Cấu hình HCL | Trạng thái mong muốn được mô tả trong mã | `instance_type = "t3.small"` |
| Terraform state | Những gì Terraform đang ghi nhận và quản lý | Resource address, ID, thuộc tính đã biết |
| Hạ tầng thực tế | Đối tượng hiện đang tồn tại trên nền tảng | EC2 instance đang chạy trong AWS |

Khi một người thay đổi tài nguyên trực tiếp trên cloud console, hạ tầng thực tế có thể khác state. Khi cấu hình HCL được sửa nhưng chưa apply, cấu hình cũng có thể khác state. Terraform cần đối chiếu các nguồn này để xác định drift và thay đổi dự kiến.

Có thể hình dung:

```mermaid
flowchart TD
    A["Cấu hình HCL"] --> D["Terraform plan"]
    B["Terraform state"] --> D
    C["Hạ tầng thực tế / provider refresh"] --> D
    D --> E["Kế hoạch thay đổi"]
```

State là dữ liệu quan trọng trong quá trình đối chiếu, nhưng không phải nguồn chân lý duy nhất về trạng thái hiện tại của cloud. Nó có thể chưa phản ánh thay đổi vừa xảy ra ngoài Terraform cho đến khi provider được refresh trong một lần plan hoặc thao tác phù hợp.

## 3. Những lệnh đọc state thường dùng

Terraform cung cấp các lệnh chuyên biệt để xem state mà không cần mở và sửa tệp JSON thủ công.

| Lệnh | Mục đích |
|---|---|
| `terraform state list` | Liệt kê các địa chỉ resource đang được ghi nhận trong state |
| `terraform state show ADDRESS` | Hiển thị thuộc tính của một resource cụ thể |
| `terraform show` | Hiển thị state hiện tại hoặc saved plan theo dạng dễ đọc |
| `terraform show -json` | Xuất state hoặc saved plan thành JSON có cấu trúc |
| `terraform state pull` | Tải state hiện tại và xuất biểu diễn state JSON ra stdout |

Mỗi lệnh phù hợp với một câu hỏi điều tra khác nhau. Nên bắt đầu bằng lệnh có phạm vi hẹp, sau đó mới xuất dữ liệu chi tiết nếu thật sự cần.

### Liệt kê địa chỉ resource

```bash
terraform state list
```

Lệnh này hiển thị các resource address mà state đang quản lý. Ví dụ:

```text
aws_vpc.main
aws_subnet.private["app"]
aws_instance.service["api"]
module.database.aws_db_instance.primary
```

Địa chỉ có thể chứa module path, chỉ số `count` hoặc khóa `for_each`. Đây là địa chỉ dùng trong các lệnh state khác và trong các thao tác migration.

`terraform state list` giúp trả lời:

- Resource nào đang được Terraform quản lý?
- Resource nằm trong module nào?
- Resource có instance theo `count` hoặc `for_each` nào?
- Một resource address dự kiến có xuất hiện trong state không?

Lệnh này liệt kê những gì có trong state, không phải toàn bộ tài nguyên đang tồn tại trong tài khoản cloud. Một đối tượng được tạo thủ công nhưng chưa import vào state sẽ không xuất hiện.

### Hiển thị một resource cụ thể

```bash
terraform state show 'aws_instance.service["api"]'
```

Lệnh này hiển thị các thuộc tính mà state lưu cho một địa chỉ cụ thể. Nó hữu ích khi cần kiểm tra ID, subnet, tags, security group hoặc các thuộc tính khác của một resource.

Với resource nằm trong module:

```bash
terraform state show 'module.database.aws_db_instance.primary'
```

Với resource dùng `count`:

```bash
terraform state show 'aws_instance.worker[0]'
```

Với địa chỉ có dấu ngoặc kép và khóa, hãy đặt địa chỉ trong dấu nháy phù hợp với shell để Terraform nhận được nguyên chuỗi. Ví dụ trên dùng cú pháp shell kiểu Bash.

Lệnh này chỉ hiển thị một resource nên thường dễ review hơn việc xuất toàn bộ state. Tuy nhiên, kết quả vẫn có thể chứa thuộc tính nhạy cảm; hãy xử lý đầu ra như dữ liệu cần bảo vệ.

## 4. Dùng terraform show để đọc state

Lệnh:

```bash
terraform show
```

hiển thị state hiện tại theo dạng dễ đọc. Nếu truyền một saved plan, lệnh có thể hiển thị nội dung của plan đó:

```bash
terraform show tfplan
```

Dạng hiển thị thân thiện phù hợp để người vận hành xem nhanh resource và thuộc tính. Nó không phải định dạng máy đọc ổn định để công cụ tự động phân tích.

Có thể dùng `terraform show -json` để xuất cấu trúc JSON:

```bash
terraform show -json
```

Khi không truyền tên tệp, Terraform xuất biểu diễn JSON của state hiện tại. Nếu truyền saved plan, lệnh xuất JSON của plan:

```bash
terraform show -json tfplan
```

Cần phân biệt hai trường hợp:

- JSON của state hiện tại mô tả các giá trị đang được ghi nhận trong state.
- JSON của saved plan mô tả trạng thái dự kiến, các thay đổi và thông tin liên quan đến kế hoạch.

Một công cụ cần phân tích plan change nên nhận đúng JSON của saved plan. Một tác vụ điều tra state hiện tại cần hiểu cấu trúc JSON state, không giả định rằng các trường dành cho plan như `resource_changes` luôn tồn tại.

## 5. Dùng terraform state pull khi cần snapshot JSON

Lệnh:

```bash
terraform state pull
```

tải state hiện tại từ backend đang cấu hình và xuất nội dung state ra stdout. Với local backend, lệnh đọc state tại môi trường làm việc; với remote backend, nó lấy snapshot state từ backend tương ứng.

Có thể chuyển đầu ra vào một tệp để điều tra:

```bash
terraform state pull > state-snapshot.tfstate
```

Tệp này là bản sao dữ liệu state và có thể chứa thông tin nhạy cảm. Chỉ lưu ở vị trí được bảo vệ, có quyền truy cập giới hạn và chính sách lưu giữ phù hợp. Không đặt snapshot vào repository hoặc thư mục artifact công khai.

### state pull và show -json khác nhau thế nào?

| Tiêu chí | `terraform state pull` | `terraform show -json` |
|---|---|---|
| Đầu vào | State hiện tại từ backend | State hiện tại hoặc saved plan |
| Kết quả | Biểu diễn state JSON | JSON được Terraform trình bày theo định dạng show |
| Mục đích | Lấy snapshot state để điều tra hoặc sao lưu có kiểm soát | Đọc state/plan có cấu trúc để kiểm tra |
| Tính ổn định | Định dạng state nội bộ, không phải API ổn định cho chỉnh sửa | JSON format có version, cần kiểm tra tương thích |
| Bảo mật | Có thể chứa toàn bộ dữ liệu state nhạy cảm | Cũng có thể chứa giá trị nhạy cảm |

Không nên dùng `terraform state pull` như một cách lấy JSON rồi sửa trực tiếp. Lệnh này phục vụ đọc snapshot; các thao tác thay đổi state cần dùng quy trình và lệnh Terraform có kiểm soát.

## 6. Nhận diện các thành phần trong state JSON

Tệp state JSON chứa metadata và dữ liệu resource. Một số trường thường gặp trong state snapshot gồm:

| Trường | Ý nghĩa khái quát |
|---|---|
| `version` | Phiên bản định dạng state |
| `terraform_version` | Phiên bản Terraform ghi state |
| `serial` | Số thứ tự của snapshot state |
| `lineage` | Định danh của dòng state |
| `outputs` | Các output được lưu trong state |
| `resources` | Các resource được Terraform quản lý |
| `check_results` | Thông tin kết quả kiểm tra nếu có |

Ví dụ minh họa rút gọn:

```json
{
  "version": 4,
  "terraform_version": "1.x",
  "serial": 12,
  "lineage": "example-lineage-id",
  "outputs": {},
  "resources": []
}
```

Đây chỉ là ví dụ để nhận diện metadata, không phải tệp state đầy đủ hoặc mẫu để tạo state mới. Các trường và cấu trúc chi tiết có thể thay đổi theo phiên bản Terraform và nội dung state.

### version, serial và lineage

- `version` cho biết phiên bản định dạng state. Không tự ý thay đổi giá trị này.
- `serial` tăng theo các lần ghi state. Nó giúp Terraform nhận diện snapshot mới hơn và bảo vệ khỏi một số thao tác ghi state cũ.
- `lineage` định danh một dòng state. Nó giúp phân biệt các state độc lập, ngay cả khi chúng có resource tương tự.

Các trường này là metadata quan trọng cho tính nhất quán. Sửa thủ công có thể khiến Terraform từ chối state hoặc làm sai lệch kiểm tra an toàn khi ghi state.

### Resource và instance

Trong state JSON, resource có thể có thông tin module, mode, type, name, provider và danh sách instance. Mỗi instance lưu dữ liệu riêng như schema version, attributes và các metadata khác.

Một resource dùng `for_each` có thể có nhiều instance với khóa khác nhau. Một resource dùng `count` có thể có các instance theo chỉ số. Vì vậy, không nên suy luận địa chỉ chỉ từ tên resource; cần xem cả module path và instance key/index.

## 7. Đối chiếu địa chỉ trong state với cấu hình

Khi điều tra một resource, hãy bắt đầu từ địa chỉ được hiển thị bởi `terraform state list`, sau đó đối chiếu với block HCL tương ứng.

Ví dụ, state liệt kê:

```text
module.application.aws_instance.service["api"]
```

Địa chỉ cho biết:

- Resource thuộc module instance `application`.
- Loại resource là `aws_instance`.
- Local name là `service`.
- Instance key là `api`.

Sau đó có thể xem chi tiết:

```bash
terraform state show 'module.application.aws_instance.service["api"]'
```

Nếu địa chỉ không còn xuất hiện trong cấu hình, có thể resource đã bị đổi tên, chuyển module, bị xóa khỏi mã hoặc state chưa được migration. Không nên xóa địa chỉ khỏi state ngay lập tức. Trước hết cần xác định đối tượng thực tế có còn tồn tại hay không và thay đổi cấu hình có chủ đích không.

Nếu resource đã chuyển địa chỉ do refactor, có thể dùng `moved` block để Terraform hiểu rằng cùng một đối tượng đang được quản lý dưới địa chỉ mới. Nếu resource đã tồn tại bên ngoài Terraform, cần xem xét import. Nếu muốn ngừng quản lý mà vẫn giữ tài nguyên, `terraform state rm` là thao tác có chủ đích nhưng phải hiểu hậu quả.

## 8. Đọc state để điều tra drift

Drift là sự khác biệt giữa cấu hình mong muốn, state và hạ tầng thực tế. Một người có thể thay đổi tài nguyên trực tiếp trên nền tảng, hoặc một hệ thống khác có thể điều chỉnh thuộc tính mà Terraform cũng quản lý.

Một quy trình điều tra có thể bắt đầu như sau:

1. Xác nhận đúng thư mục root module, workspace và backend.
2. Dùng `terraform state list` để tìm địa chỉ resource.
3. Dùng `terraform state show ADDRESS` để xem thuộc tính Terraform đang ghi nhận.
4. Chạy `terraform plan` để Terraform refresh thông tin từ provider và so sánh với cấu hình.
5. Đọc phần plan để xem drift, update, replace hoặc delete được đề xuất.
6. Xác định thay đổi ngoài Terraform có chủ đích hay là thao tác không được phê duyệt.

Không nên kết luận hạ tầng thực tế chắc chắn giống state chỉ vì `state show` hiển thị một giá trị. State có thể cũ so với provider. Plan mới với refresh là cách kiểm tra sự khác biệt theo góc nhìn provider.

### Refresh-only plan

Khi mục tiêu là xem Terraform sẽ cập nhật state như thế nào theo trạng thái thực tế mà provider đọc được, có thể dùng:

```bash
terraform plan -refresh-only
```

Lệnh này lập kế hoạch cho các cập nhật state do refresh, không đề xuất thay đổi cấu hình từ xa theo cách plan thông thường. Cần review kết quả trước khi thực hiện:

```bash
terraform apply -refresh-only
```

Apply refresh-only cập nhật state theo thông tin provider đọc được mà không cố đưa hạ tầng về cấu hình mong muốn. Nó không thay thế điều tra nguyên nhân drift; sau đó vẫn cần chạy full plan để xem cấu hình và hạ tầng còn khác nhau ở đâu.

Không dùng refresh-only để âm thầm chấp nhận mọi thay đổi ngoài quy trình. Trước khi cập nhật state, hãy xác nhận thay đổi thực tế là hợp lệ và được chấp thuận.

## 9. Vì sao không nên sửa trực tiếp state JSON?

State là cấu trúc nội bộ mà Terraform và provider cùng duy trì. Ngoài các thuộc tính dễ đọc, nó còn có metadata, schema version, dependency reference và thông tin cần thiết để Terraform nhận diện đối tượng.

Sửa trực tiếp JSON có thể gây ra:

- Sai cú pháp hoặc cấu trúc mà Terraform mong đợi.
- Mất thuộc tính hoặc metadata mà provider cần.
- Sai resource address hoặc instance key.
- Sai lineage hoặc serial.
- Mất liên kết giữa cấu hình và đối tượng thực tế.
- Terraform đề xuất tạo mới hoặc xóa nhầm tài nguyên.
- State bị từ chối khi push lên backend.
- Các lần plan/apply tiếp theo có hành vi không thể dự đoán.

Ngay cả khi JSON vẫn parse được, điều đó không chứng minh state còn hợp lệ về mặt ngữ nghĩa. Một file JSON đúng cú pháp có thể chứa schema hoặc quan hệ không nhất quán.

Không chỉnh sửa state bằng text editor, jq, script tự viết hoặc thao tác thay thế chuỗi. Dùng các lệnh Terraform được thiết kế cho từng loại thay đổi để Terraform có thể duy trì metadata và kiểm tra an toàn.

## 10. Chọn lệnh Terraform phù hợp thay cho sửa JSON

| Nhu cầu | Cách xử lý nên xem xét |
|---|---|
| Xem resource address | `terraform state list` |
| Xem thuộc tính một resource | `terraform state show ADDRESS` |
| Xem state dạng dễ đọc | `terraform show` |
| Xuất JSON để phân tích | `terraform show -json` |
| Lấy snapshot state | `terraform state pull` |
| Đổi địa chỉ resource trong state | `moved` block hoặc `terraform state mv` |
| Ngừng quản lý resource nhưng giữ đối tượng ngoài cloud | `terraform state rm` |
| Đưa đối tượng đã tồn tại vào quản lý | Import block hoặc `terraform import` |
| Chuyển provider source trong state | `terraform state replace-provider` |
| Khôi phục state từ snapshot đã xác minh | Quy trình restore có kiểm soát và công cụ state phù hợp |

Các lệnh trong bảng có tác động khác nhau. Một số chỉ đọc; một số thay đổi state và cần review kỹ. Không chọn lệnh chỉ vì nó có thể làm biến mất lỗi đang thấy.

### Di chuyển địa chỉ bằng moved block

Khi đổi tên resource hoặc chuyển resource vào module, có thể dùng `moved` block trong cấu hình:

```hcl
moved {
  from = aws_instance.app
  to   = module.application.aws_instance.app
}
```

Terraform hiểu rằng đối tượng được quản lý dưới địa chỉ cũ nay chuyển sang địa chỉ mới. Chạy plan để xác nhận Terraform nhận diện thao tác di chuyển state thay vì đề xuất destroy/create không mong muốn.

### Di chuyển bằng terraform state mv

Với một thao tác state có kiểm soát:

```bash
terraform state mv \
  'aws_instance.app' \
  'module.application.aws_instance.app'
```

Lệnh này thay đổi địa chỉ của đối tượng trong state. Cấu hình đích cần tồn tại và phù hợp với resource được di chuyển. Trước khi thực hiện, xác minh backend, workspace, source và destination address; sau đó chạy plan để kiểm tra kết quả.

Ưu tiên `moved` block khi cần ghi nhận migration cùng mã nguồn và giúp các môi trường áp dụng thay đổi nhất quán. `state mv` hữu ích trong các tình huống vận hành đặc biệt, nhưng phải quản lý cẩn thận vì nó trực tiếp thay đổi state hiện tại.

### Ngừng quản lý bằng terraform state rm

```bash
terraform state rm 'aws_instance.legacy'
```

Lệnh này xóa địa chỉ khỏi state nhưng không xóa đối tượng thật trên nền tảng. Nếu resource vẫn còn trong cấu hình, lần plan sau có thể đề xuất tạo một đối tượng mới vì Terraform không còn liên kết với đối tượng cũ.

Chỉ dùng khi chủ đích là ngừng quản lý resource hoặc chuẩn bị một quy trình import/migration khác. Nếu muốn xóa hạ tầng, hãy dùng quy trình destroy phù hợp thay vì xóa địa chỉ khỏi state.

### Import đối tượng đã tồn tại

Nếu một tài nguyên đã tồn tại trên cloud nhưng chưa được Terraform quản lý, hãy dùng import block hoặc lệnh import phù hợp với phiên bản Terraform:

```hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
```

Import block khai báo đối tượng cần đưa vào state. Sau đó chạy plan để kiểm tra resource address và cấu hình có khớp với đối tượng thực tế không. Import chỉ tạo liên kết trong state; nó không tự động bảo đảm cấu hình HCL đã mô tả đầy đủ trạng thái mong muốn.

## 11. Backup và bảo vệ state trước thao tác vận hành

Trước một thao tác có thể thay đổi state, cần có khả năng khôi phục đã được kiểm chứng. Cách backup phụ thuộc backend:

- Với remote backend, sử dụng versioning, snapshot hoặc cơ chế backup do backend cung cấp.
- Với local backend, sao lưu state theo quy trình có kiểm soát và bảo vệ quyền truy cập.
- Nếu xuất snapshot bằng `terraform state pull`, lưu ở vị trí bảo mật, không commit vào Git.
- Ghi lại workspace, backend, thời điểm và mục đích của snapshot.
- Kiểm tra quy trình restore trong môi trường phù hợp trước khi cần dùng thật.

State có thể chứa password, token, private key, connection string, dữ liệu khởi tạo và các thuộc tính nhạy cảm khác. Việc một biến được khai báo `sensitive = true` không có nghĩa giá trị đó không được lưu trong state.

Một số nguyên tắc bảo vệ:

- Giới hạn quyền đọc state theo nguyên tắc least privilege.
- Mã hóa state khi lưu trữ và khi truyền tải.
- Bật versioning hoặc cơ chế khôi phục của backend khi hỗ trợ.
- Dùng state locking để tránh nhiều thao tác ghi đồng thời.
- Không đưa state, backup hoặc plan artifact vào repository công khai.
- Không in toàn bộ state vào log CI/CD hoặc ticket.
- Thiết lập thời hạn lưu trữ và quy trình xóa an toàn.

## 12. State locking và thao tác đồng thời

Với backend hỗ trợ locking, Terraform khóa state trong các thao tác cần bảo vệ để tránh nhiều tiến trình cùng ghi và gây mất cập nhật. State locking đặc biệt quan trọng khi nhiều người hoặc runner cùng làm việc trên một workspace.

Khi cần chờ lock trong một khoảng thời gian, một số lệnh hỗ trợ tùy chọn:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

Không nên tắt locking bằng `-lock=false` chỉ để vượt qua lỗi lock. Trước hết, xác định tiến trình nào đang giữ lock, nó còn hoạt động không và có quy trình xử lý lock bị bỏ lại hay không.

Không tự xóa lock record hoặc sửa metadata state bằng tay. Nếu lock bị kẹt, sử dụng quy trình backend và lệnh Terraform phù hợp sau khi xác minh không còn thao tác đang chạy.

Các lệnh đọc state thường ít rủi ro hơn lệnh thay đổi state, nhưng vẫn có thể truy cập dữ liệu nhạy cảm và cần đúng workspace/backend. Trước khi chạy lệnh state có tác động, luôn xác minh ngữ cảnh thực thi.

## 13. Vì sao state JSON không phải API chỉnh sửa ổn định?

Terraform có định dạng JSON để biểu diễn state và phục vụ một số giao diện đọc dữ liệu. Tuy nhiên, state format là cấu trúc nội bộ có thể thay đổi theo phiên bản Terraform và schema provider.

Một số lý do không nên coi nó là API chỉnh sửa:

- Provider có thể thay đổi schema và cách lưu thuộc tính.
- Terraform có thể bổ sung metadata hoặc trường nội bộ.
- Instance có thể chứa private data do provider quản lý.
- State có lineage, serial và thông tin kiểm soát tính nhất quán.
- Một thay đổi thủ công có thể hợp lệ về JSON nhưng không hợp lệ với logic Terraform.
- Backend có thể có cơ chế versioning, locking và kiểm tra trạng thái riêng.

Có thể dùng JSON để phân tích, báo cáo hoặc hỗ trợ điều tra, nhưng nên coi đó là dữ liệu đọc. Nếu cần thay đổi liên kết state, hãy dùng lệnh state hoặc migration block phù hợp.

Khi viết công cụ đọc JSON, nên xử lý trường tùy chọn và version một cách thận trọng. Không xây dựng công cụ phụ thuộc vào việc thứ tự trường hoặc cấu trúc nội bộ luôn cố định.

## 14. Điều tra một resource bị lệch state: ví dụ quy trình

Giả sử một máy ảo có vẻ đang chạy nhưng Terraform plan lại đề xuất tạo mới. Có thể điều tra theo thứ tự:

**Bước 1 — Xác nhận đúng ngữ cảnh**

```bash
terraform workspace show
terraform providers
```

Xác nhận workspace và provider dependency. Kiểm tra backend theo quy trình của nhóm để tránh điều tra nhầm môi trường.

**Bước 2 — Xem địa chỉ trong state**

```bash
terraform state list
```

Tìm resource address mong đợi. Nếu không có, có thể resource chưa được import, đã bị remove khỏi state hoặc đang nằm ở địa chỉ khác.

**Bước 3 — Xem chi tiết resource**

```bash
terraform state show 'aws_instance.app'
```

Đối chiếu ID và thuộc tính với đối tượng trên nền tảng qua công cụ được phép. Không chia sẻ đầu ra chứa secret.

**Bước 4 — Tạo plan để refresh và đối chiếu**

```bash
terraform plan
```

Xem Terraform phát hiện drift, resource replacement hay resource không được state quản lý.

**Bước 5 — Chọn phương án**

- Nếu resource chỉ đổi địa chỉ do refactor, xem xét `moved` block hoặc `state mv`.
- Nếu resource tồn tại nhưng chưa được quản lý, xem xét import.
- Nếu muốn ngừng quản lý nhưng giữ đối tượng, xem xét `state rm`.
- Nếu provider đọc sai hoặc thiếu thuộc tính, điều tra provider/version và API.
- Nếu state bị hỏng, dùng backup đã xác minh và quy trình restore, không tự sửa JSON.

**Bước 6 — Xác minh sau xử lý**

Chạy full plan và review toàn bộ thay đổi. Không kết luận thành công chỉ vì lệnh state đã chạy xong; cần xác nhận Terraform liên kết đúng đối tượng và kế hoạch tiếp theo phù hợp.

## 15. Các lỗi thường gặp khi đọc state

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Resource không có trong `state list` | Chưa import, bị remove khỏi state hoặc đang ở địa chỉ khác | Kiểm tra cấu hình, module path và quy trình import/migration |
| Thuộc tính trong state khác cloud console | State chưa refresh hoặc có drift | Chạy plan với refresh và điều tra provider |
| State show không tìm thấy địa chỉ | Sai module path, index hoặc for_each key | Lấy địa chỉ chính xác từ `state list` |
| JSON không có trường mong đợi | Đang đọc state thay vì plan hoặc format khác | Xác định nguồn JSON và kiểm tra schema/version |
| Không thể ghi state do lock | Có tiến trình khác đang thao tác | Xác minh lock owner và chờ hoặc xử lý theo quy trình |
| State push bị từ chối | Lineage/serial hoặc điều kiện an toàn không phù hợp | Dừng lại, kiểm tra nguồn state và quy trình phục hồi |
| Plan đề xuất tạo resource đã tồn tại | State không có liên kết hoặc địa chỉ thay đổi | Xem xét import hoặc moved/state mv |
| Snapshot chứa secret | State lưu thuộc tính nhạy cảm | Hạn chế quyền, mã hóa và xóa bản sao theo chính sách |

Khi gặp lỗi state, đừng bắt đầu bằng cách chỉnh sửa tệp JSON. Trước hết hãy xác định backend, workspace, resource address và hành động mà Terraform đề xuất.

## 16. Checklist đọc state an toàn

Trước khi điều tra:

- Xác nhận đúng root module, workspace và backend.
- Xác định câu hỏi cần trả lời để chọn lệnh đọc phù hợp.
- Kiểm tra quyền truy cập state và nơi lưu đầu ra.
- Dùng `state list` để tìm địa chỉ trước khi xem chi tiết.
- Dùng `state show` cho một resource cụ thể khi có thể.
- Chỉ xuất JSON hoặc pull toàn bộ state khi cần phân tích sâu.

Khi xem JSON:

- Phân biệt state JSON với plan JSON.
- Đọc metadata như version, serial và lineage.
- Không giả định mọi trường luôn tồn tại.
- Không nhầm null với giá trị unknown nếu đang đọc plan.
- Coi toàn bộ snapshot và đầu ra là dữ liệu nhạy cảm.
- Không sửa nội dung bằng editor hoặc script.

Khi cần thay đổi state:

- Xác định rõ mục tiêu là move, import, remove hay restore.
- Backup theo cơ chế backend trước thao tác có rủi ro.
- Dùng lệnh Terraform hoặc block migration được thiết kế cho mục đích đó.
- Giữ state locking và xác minh đúng workspace.
- Chạy plan sau thao tác và review mọi thay đổi.
- Ghi lại lý do, người thực hiện và kết quả theo quy trình vận hành.

## 17. Ghi nhớ

Dùng `terraform state list` để tìm địa chỉ, `terraform state show` để xem một resource, `terraform show` để đọc state theo dạng dễ nhìn và `terraform show -json` hoặc `terraform state pull` khi cần dữ liệu có cấu trúc. Hãy phân biệt JSON state với JSON plan, vì chúng phục vụ các mục đích và có cấu trúc khác nhau.

State JSON là dữ liệu nội bộ quan trọng, có thể chứa secret và metadata bảo vệ tính nhất quán. Không sửa trực tiếp bằng text editor hay công cụ xử lý JSON. Khi cần di chuyển, import, ngừng quản lý hoặc phục hồi resource, hãy dùng `moved` block, import block hoặc lệnh state phù hợp; backup, locking và full plan sau thao tác giúp giảm rủi ro làm sai lệch liên kết giữa cấu hình, state và hạ tầng thực tế.
