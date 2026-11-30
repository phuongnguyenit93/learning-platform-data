# Đọc ký hiệu thêm mới, sửa, hủy và thay thế trong plan

`terraform plan` cho biết Terraform dự kiến thay đổi hạ tầng như thế nào khi so sánh cấu hình HCL với state và trạng thái thực tế mà provider đọc được. Kết quả plan dùng các ký hiệu ngắn để thể hiện thao tác tạo mới, cập nhật, xóa, thay thế hoặc đọc dữ liệu. Đọc đúng những ký hiệu này là bước quan trọng để phát hiện thay đổi ngoài dự kiến trước khi apply.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, quy trình plan và review giúp triển khai hạ tầng có kiểm soát, bảo vệ state và giảm rủi ro downtime hoặc mất dữ liệu. Bài học này tập trung vào cách đọc từng loại hành động trong plan, hiểu số liệu tổng kết, nhận diện replacement và đánh giá tác động tới các resource phụ thuộc.

## Mục tiêu

Sau bài học, người học có thể:

- Nhận diện các ký hiệu `+`, `~`, `-`, `-/+`, `+/-` và `<=` trong kết quả plan.
- Phân biệt update in-place với replacement.
- Hiểu vì sao replacement có thể xuất hiện và thứ tự tạo/xóa ảnh hưởng thế nào.
- Đọc dòng tổng kết add/change/destroy và thay đổi của output.
- Nhận diện giá trị chưa biết, data source read và drift trong plan.
- Thực hiện review plan theo quy trình có thể kiểm tra và phê duyệt.
- Dùng mã thoát `-detailed-exitcode` đúng cách trong CI/CD.

## 1. Plan là dự báo thay đổi trước khi apply

Terraform không thực hiện thay đổi hạ tầng ngay khi chạy `terraform plan`. Lệnh này đọc cấu hình, state, làm mới thông tin qua provider theo quy trình refresh và tính toán những hành động cần thiết để đưa hạ tầng tới trạng thái mong muốn.

Quy trình khái quát:

```mermaid
flowchart TD
    A[HCL và input variables] --> D[Terraform plan]
    B[State hiện tại] --> D
    C[Trạng thái thực tế qua provider] --> D
    D --> E[Danh sách hành động dự kiến]
    E --> F[Review và đánh giá tác động]
    F --> G{Được phê duyệt?}
    G -->|Có| H[Apply đúng plan đã duyệt]
    G -->|Không| I[Điều chỉnh cấu hình hoặc dừng]
```

Plan giúp trả lời:

- Resource nào sẽ được tạo mới?
- Thuộc tính nào sẽ được cập nhật trên resource hiện tại?
- Resource nào sẽ bị xóa?
- Resource nào cần thay thế bằng một instance mới?
- Data source nào sẽ được đọc?
- Giá trị nào chỉ biết sau khi apply?
- Output nào sẽ thay đổi?

Plan là dự báo dựa trên dữ liệu tại thời điểm lập kế hoạch. Nó không bảo đảm thao tác apply chắc chắn thành công: quyền API có thể thay đổi, dịch vụ đích có thể gặp lỗi hoặc trạng thái bên ngoài có thể thay đổi sau khi plan được tạo.

## 2. Các ký hiệu hành động cơ bản

Terraform hiển thị một ký hiệu ở đầu block resource để cho biết hành động dự kiến. Các ký hiệu thường gặp:

| Ký hiệu | Hành động | Ý nghĩa |
| --- | --- | --- |
| `+` | Create | Tạo một resource mới. |
| `~` | Update in-place | Cập nhật thuộc tính của resource hiện tại. |
| `-` | Destroy | Xóa resource hiện tại. |
| `-/+` | Destroy then create | Xóa resource cũ trước, sau đó tạo resource mới. |
| `+/-` | Create then destroy | Tạo resource mới trước, sau đó xóa resource cũ. |
| `<=` | Read | Đọc data source từ hệ thống đích. |

Ký hiệu ở đầu resource block là dấu hiệu quan trọng nhất để phân loại hành động của instance. Bên trong block, ký hiệu ở đầu thuộc tính mô tả trường nào thay đổi. Cần đọc cả hai cấp để hiểu toàn bộ thay đổi.

## 3. Dấu cộng (+): tạo resource mới

Dấu `+` cho biết Terraform dự kiến tạo một resource chưa có trong state hoặc một instance mới của resource có `for_each`/`count`.

Ví dụ:

```text
  # terraform_data.service will be created
  + resource "terraform_data" "service" {
      + id    = (known after apply)
      + input = {
          + name = "orders-api"
          + port = 8080
        }
    }
```

Trong ví dụ, Terraform sẽ tạo instance `terraform_data.service`. ID được provider/Terraform xác định khi tạo nên chưa có giá trị tại thời điểm plan.

Khi review resource mới, hãy kiểm tra:

- Địa chỉ resource và tên instance có đúng không?
- Resource có thuộc đúng module, workspace, account, subscription và region không?
- Cấu hình mạng, quyền truy cập, encryption và tags có đáp ứng yêu cầu không?
- Resource có tạo chi phí định kỳ, quota hoặc nghĩa vụ vận hành mới không?
- Resource có phụ thuộc vào đầu ra nào chưa biết tại thời điểm plan không?

Resource mới không phải lúc nào cũng vô hại. Một bucket công khai, rule mở cổng mạng hoặc role có quyền rộng vẫn là rủi ro dù chỉ có dấu `+`.

## 4. Dấu ngã (~): cập nhật tại chỗ

Dấu `~` ở đầu resource cho biết Terraform dự kiến cập nhật resource đang tồn tại mà không thay thế identity của nó.

Ví dụ:

```text
  # terraform_data.service will be updated in-place
  ~ resource "terraform_data" "service" {
        id = "service-123"
      ~ input = {
          ~ port = 8080 -> 8081
        }
    }
```

Trong ví dụ, thuộc tính `port` thay đổi từ `8080` sang `8081`; resource vẫn giữ ID `service-123`.

Các thuộc tính có thể cập nhật tại chỗ phụ thuộc vào schema và API của provider. Tags, mô tả hoặc một số cấu hình vận hành thường có thể cập nhật, nhưng không có quy tắc chung áp dụng cho mọi resource. Ngay cả khi plan báo update in-place, thao tác API vẫn có thể restart dịch vụ hoặc gây gián đoạn ngắn.

Khi review dấu `~`, hãy kiểm tra:

- Giá trị cũ và giá trị mới có đúng không?
- Thay đổi có ảnh hưởng kết nối, bảo mật, hiệu năng hoặc dữ liệu không?
- Provider có yêu cầu restart hoặc có thời gian áp dụng cấu hình không?
- Có thay đổi ngoài dự kiến ở các thuộc tính khác trong cùng resource block không?

## 5. Dấu trừ (-): xóa resource

Dấu `-` cho biết Terraform dự kiến xóa resource hiện tại mà không tạo một resource thay thế ở cùng địa chỉ trong kế hoạch đó.

Ví dụ:

```text
  # terraform_data.legacy_service will be destroyed
  - resource "terraform_data" "legacy_service" {
      - id    = "legacy-123" -> null
      - input = {
          - name = "old-api"
        } -> null
    }
```

Resource có thể bị xóa khi block bị loại khỏi cấu hình, một khóa `for_each` không còn tồn tại, số lượng `count` giảm hoặc người vận hành chủ động yêu cầu destroy.

Trước khi chấp thuận xóa, hãy xem xét:

- Resource có lưu dữ liệu hay chứa trạng thái không thể tái tạo không?
- Dịch vụ hoặc người dùng nào đang phụ thuộc vào nó?
- Có backup, snapshot, retention policy hoặc phương án di chuyển dữ liệu không?
- Xóa resource có giải phóng địa chỉ, tên hoặc ID đang được hệ thống khác sử dụng không?
- Việc xóa có đúng với mục tiêu thay đổi và môi trường hiện tại không?

Một plan chỉ có thao tác destroy có thể là kết quả đúng khi dọn tài nguyên thử nghiệm, nhưng cũng có thể là dấu hiệu đang chọn sai workspace hoặc vô tình xóa block cấu hình.

## 6. Dấu -/+ và +/-: thay thế resource

Replacement xảy ra khi provider xác định rằng một thay đổi không thể thực hiện bằng update in-place. Terraform cần tạo một resource mới và loại bỏ resource cũ.

### `-/+`: xóa trước rồi tạo sau

```text
  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ network_id = "network-old" -> "network-new" # forces replacement
        name       = "orders-api"
    }
```

`-/+` có nghĩa Terraform xóa đối tượng cũ trước, sau đó tạo đối tượng mới. Trong khoảng thời gian giữa hai thao tác, dịch vụ có thể không tồn tại. Với resource phục vụ production, điều này có thể gây downtime hoặc làm mất kết nối.

### `+/-`: tạo trước rồi xóa sau

Khi lifecycle `create_before_destroy = true` được áp dụng và hệ thống đích cho phép, Terraform có thể tạo resource mới trước khi xóa resource cũ:

```text
  # example_service.api must be replaced
+/- resource "example_service" "api" {
      ~ network_id = "network-old" -> "network-new" # forces replacement
        name       = "orders-api"
    }
```

`+/-` có thể giảm khoảng trống dịch vụ, nhưng cần hệ thống đích cho phép hai resource cùng tồn tại. Nếu tên phải duy nhất, quota không đủ hoặc resource phụ thuộc không thể chuyển sang instance mới, chiến lược này có thể không khả thi.

### Điều gì kích hoạt replacement?

Một thuộc tính có thể buộc replacement khi:

- API không hỗ trợ sửa thuộc tính sau khi tạo.
- Thuộc tính xác định identity hoặc cấu trúc nền tảng của resource.
- Provider đánh dấu thuộc tính đó là immutable/ForceNew theo mô hình của nó.
- Một thay đổi phụ thuộc khiến resource cần được tạo lại để nhất quán.

Trong plan, chú thích `# forces replacement` thường chỉ ra thuộc tính gây ra replacement. Hãy đọc cả block resource và kiểm tra liệu có nhiều hơn một thuộc tính buộc thay thế.

## 7. Dấu <=: đọc data source

Dấu `<=` biểu thị Terraform cần đọc một data source. Data source truy vấn thông tin từ hệ thống đích để cấu hình có thể sử dụng, thay vì tạo một resource do Terraform sở hữu vòng đời.

Ví dụ:

```text
  # data.aws_caller_identity.current will be read during apply
 <= data "aws_caller_identity" "current" {
      + account_id = (known after apply)
      + arn        = (known after apply)
      + user_id    = (known after apply)
    }
```

Data source có thể được đọc ngay trong plan nếu các đối số truy vấn đã biết và không phụ thuộc vào thay đổi đang chờ. Nếu một đối số phụ thuộc vào resource sẽ được tạo hoặc thay đổi, việc đọc có thể được hoãn tới apply. Khi đó, kết quả hiển thị là `known after apply`.

Khi review data source read, hãy xác định:

- Nguồn dữ liệu có đúng account, region hoặc endpoint không?
- Điều kiện truy vấn có đủ cụ thể để chọn đúng đối tượng không?
- Giá trị trả về có được dùng để đặt tên, cấp quyền hoặc tạo resource khác không?
- Việc đọc bị hoãn tới apply có ảnh hưởng tới khả năng dự đoán kế hoạch không?

## 8. Hiểu ký hiệu ở cấp thuộc tính

Một resource block có thể chứa nhiều thuộc tính với các ký hiệu khác nhau. Ví dụ:

```text
  # example_service.api will be updated in-place
  ~ resource "example_service" "api" {
        id          = "service-123"
      ~ description = "Old description" -> "Orders API"
      ~ tags = {
          + "CostCenter" = "platform"
          - "Temporary" = "true" -> null
        }
        name = "orders-api"
    }
```

Ở đây resource được cập nhật tại chỗ (`~` ở đầu block). Bên trong, description thay đổi; một tag được thêm (`+`) và một tag bị xóa (`-`). Các dấu ở cấp thuộc tính không có nghĩa Terraform đang tạo hoặc xóa cả resource.

Một ví dụ khác có thuộc tính buộc replacement:

```text
  # example_service.api must be replaced
-/+ resource "example_service" "api" {
      ~ subnet_id = "subnet-a" -> "subnet-b" # forces replacement
        name      = "orders-api"
    }
```

Ký hiệu ở đầu block `-/+` cho biết resource bị thay thế. Dấu `~` ở dòng `subnet_id` chỉ ra giá trị thuộc tính thay đổi và chú thích cho biết thay đổi đó gây replacement. Đừng phân loại hành động chỉ dựa vào dấu của một thuộc tính.

## 9. Đọc dòng tổng kết Plan

Cuối plan thường có dòng tổng kết như:

```text
Plan: 2 to add, 1 to change, 1 to destroy.
```

Ba số liệu lần lượt cho biết số thao tác tạo, cập nhật và xóa. Một resource replacement thường được tính là một thao tác add và một thao tác destroy. Vì vậy, tổng số thao tác không nhất thiết bằng số resource khác nhau.

Ví dụ:

| Kết quả | Diễn giải |
| --- | --- |
| `Plan: 3 to add, 0 to change, 0 to destroy.` | Ba resource/instance mới được tạo. |
| `Plan: 0 to add, 2 to change, 0 to destroy.` | Hai resource được cập nhật tại chỗ. |
| `Plan: 0 to add, 0 to change, 2 to destroy.` | Hai resource bị xóa. |
| `Plan: 1 to add, 0 to change, 1 to destroy.` | Có thể là một resource replacement. Cần đọc từng block để xác nhận. |
| `Plan: 2 to add, 1 to change, 2 to destroy.` | Có thể gồm replacement và các resource độc lập; phải đối chiếu từng block. |

Nếu không có thay đổi, Terraform có thể thông báo:

```text
No changes. Your infrastructure matches the configuration.
```

Thông báo này có nghĩa plan không đề xuất hành động thay đổi resource theo cấu hình và trạng thái được đánh giá. Nó không chứng minh mọi khía cạnh vận hành, bảo mật hoặc dữ liệu đều đúng; các kiểm tra ngoài Terraform vẫn có thể cần thiết.

## 10. Đọc thay đổi của output

Output cũng có thể thay đổi khi resource được tạo, cập nhật hoặc thay thế. Plan có thể hiển thị phần `Changes to Outputs`:

```text
Changes to Outputs:
  ~ service_endpoint = "https://old.example.internal" -> (known after apply)
```

Output mới chưa biết cho tới khi provider hoàn thành thao tác. Khi review, hãy xác định hệ thống nào tiêu thụ output đó, chẳng hạn pipeline, DNS, module cha hoặc người vận hành. Nếu endpoint hoặc ID thay đổi, các cấu hình bên ngoài có thể cần cập nhật theo.

Output được đánh dấu `sensitive` có thể được che trong một số đầu ra human-readable, nhưng dữ liệu nhạy cảm vẫn có thể nằm trong state hoặc saved plan. Không đưa plan hoặc state lên nơi công khai.

## 11. Nhận diện drift trong plan

Drift là khác biệt giữa trạng thái thực tế và cấu hình/state mà Terraform đang quản lý. Plan thông thường refresh thông tin từ provider trước khi tính hành động. Nếu tài nguyên bị sửa trực tiếp ngoài Terraform, plan có thể hiển thị ghi chú về các object đã thay đổi bên ngoài và đề xuất hành động để khôi phục cấu hình.

Ví dụ thông báo rút gọn:

```text
Note: Objects have changed outside of Terraform

Terraform detected the following changes made outside of Terraform since the last "terraform apply":
  # example_service.api has changed
  ~ resource "example_service" "api" {
      ~ replicas = 2 -> 4
    }
```

Sau khi phát hiện drift, không nên lập tức apply mà chưa xác định nguyên nhân. Hãy kiểm tra:

- Thay đổi có do autoscaler hoặc controller được phép quản lý không?
- Có thao tác thủ công hoặc pipeline khác chạy đồng thời không?
- Thuộc tính có nằm trong `ignore_changes` không?
- Cấu hình HCL có cần cập nhật để phản ánh trạng thái mới đã được phê duyệt không?
- Việc khôi phục giá trị theo HCL có ảnh hưởng dịch vụ hoặc dữ liệu không?

Nếu chỉ muốn xem tác động của refresh lên state mà không thay đổi hạ tầng, có thể dùng `terraform plan -refresh-only`. Đây vẫn là một plan cần review; chỉ dùng `terraform apply -refresh-only` khi đã quyết định cập nhật state theo trạng thái thực tế.

## 12. Đọc các thay đổi bị hoãn tới apply

Một số data source hoặc thuộc tính không thể tính toán tại plan time vì phụ thuộc vào kết quả của thao tác khác. Terraform có thể hiển thị `will be read during apply` hoặc `known after apply`.

Điều này không nhất thiết là lỗi. Tuy nhiên, khi có nhiều giá trị unknown, reviewer cần hiểu:

- Giá trị nào sẽ được provider trả về sau khi resource nguồn thay đổi?
- Những resource nào phụ thuộc vào giá trị đó?
- Có thể đánh giá rủi ro bảo mật, tên, network và quyền truy cập trước apply không?
- Có cần chia thay đổi thành các giai đoạn để plan dễ dự đoán hơn không?

Không coi giá trị unknown là một giá trị rỗng hoặc mặc định. Nó biểu thị Terraform chưa biết giá trị cuối cùng tại thời điểm lập kế hoạch.

## 13. Tạo và đọc saved plan

Để lưu một plan có thể review và apply sau đó, dùng `-out`:

```bash
terraform plan -out=review.tfplan
```

Đọc plan file bằng:

```bash
terraform show review.tfplan
```

Khi cần xem không có màu:

```bash
terraform show -no-color review.tfplan
```

Sau khi plan được review và phê duyệt, có thể apply đúng file đã lưu:

```bash
terraform apply review.tfplan
```

Saved plan gắn với state và cấu hình tại thời điểm tạo. Nếu state đã thay đổi hoặc plan không còn hợp lệ, Terraform có thể từ chối apply. Khi đó phải tạo plan mới và review lại; không tìm cách ép apply một plan đã cũ.

Plan file có thể chứa thông tin nhạy cảm. Không commit file `.tfplan` vào Git hoặc chia sẻ qua kênh không được bảo vệ. Cần kiểm soát quyền truy cập và thời gian lưu giữ của file này trong CI/CD.

## 14. Các tùy chọn plan ảnh hưởng tới phạm vi review

Một số tùy chọn thường gặp:

| Tùy chọn | Mục đích | Lưu ý khi review |
| --- | --- | --- |
| `-out=FILE` | Lưu saved plan | Dùng đúng plan đã được phê duyệt khi apply. |
| `-refresh-only` | Lập kế hoạch cập nhật state theo trạng thái thực tế | Không lập kế hoạch sửa hạ tầng; vẫn cần review state changes. |
| `-destroy` | Lập kế hoạch hủy các resource đang quản lý | Kiểm tra dữ liệu, downtime và môi trường trước khi apply. |
| `-replace=ADDRESS` | Chủ động yêu cầu thay thế một resource | Đọc replacement và các dependency liên quan. |
| `-target=ADDRESS` | Giới hạn plan vào một phần graph | Chỉ dùng cho tình huống đặc biệt; có thể bỏ sót thay đổi ngoài target. |
| `-var-file=FILE` | Chọn file biến đầu vào | Xác nhận đúng file biến của môi trường. |
| `-detailed-exitcode` | Phân biệt không thay đổi, có thay đổi và lỗi bằng mã thoát | CI cần xử lý mã `0`, `1`, `2` riêng. |

Không dùng `-target` như cách mặc định để làm plan nhỏ hoặc che các thay đổi khó review. Plan toàn bộ root module thường phản ánh dependency graph và tác động đầy đủ hơn.

## 15. Mã thoát của terraform plan trong CI/CD

Với `-detailed-exitcode`, Terraform dùng mã thoát để phân biệt trạng thái:

| Exit code | Ý nghĩa |
| --- | --- |
| `0` | Plan thành công và không có thay đổi cần thực hiện. |
| `1` | Có lỗi khi lập plan. |
| `2` | Plan thành công và có thay đổi được đề xuất. |

Ví dụ lệnh:

```bash
terraform plan -detailed-exitcode -out=review.tfplan
```

Trong pipeline, exit code `2` không phải lỗi Terraform; nó có nghĩa là có thay đổi cần review. Pipeline nên lưu plan an toàn và yêu cầu bước phê duyệt phù hợp trước apply. Exit code `1` cần dừng và điều tra lỗi. Exit code `0` cho biết không có thay đổi theo plan đó.

Khi chạy qua shell hoặc CI runner, cần cấu hình bước thực thi để không coi mọi mã khác `0` là lỗi không phân biệt. Đồng thời, log không nên in secret hoặc toàn bộ state/plan JSON ra nơi không được bảo vệ.

## 16. Quy trình review plan có kiểm soát

Một quy trình review tốt nên xem xét cả tính đúng của cấu hình và tác động vận hành:

1. **Xác nhận đích:** kiểm tra root module, workspace, backend, account, subscription và region.
2. **Xác nhận đầu vào:** kiểm tra `-var-file`, biến môi trường và các giá trị nhạy cảm được cấp đúng nguồn.
3. **Tạo plan:** chạy `terraform validate` rồi `terraform plan -out=review.tfplan`.
4. **Đọc summary:** ghi nhận số thao tác add, change, destroy và trạng thái no changes.
5. **Phân loại từng block:** nhận diện `+`, `~`, `-`, `-/+`, `+/-` và `<=`.
6. **Kiểm tra thuộc tính:** đọc giá trị cũ/mới, dòng `forces replacement`, giá trị unknown và output changes.
7. **Đánh giá tác động:** xem downtime, dữ liệu, quota, chi phí, bảo mật, dependency và rollback.
8. **Điều tra drift:** xác định nguồn thay đổi bên ngoài và quyết định có chấp nhận hay khôi phục.
9. **Phê duyệt:** ghi nhận người review và lý do chấp thuận các thay đổi quan trọng.
10. **Apply đúng plan:** triển khai saved plan đã duyệt; nếu plan lỗi thời thì tạo và review lại.
11. **Xác minh:** kiểm tra state, output, health check và trạng thái dịch vụ sau apply.

Các câu hỏi reviewer nên đặt ra:

- Vì sao resource này cần được tạo, xóa hoặc thay thế?
- Có resource nào bị thay đổi ngoài phạm vi ticket hoặc mục tiêu triển khai không?
- Một thay đổi nhỏ có gây replacement cho resource quan trọng không?
- Resource mới có quyền truy cập hoặc exposure rộng hơn không?
- Giá trị output hoặc ID mới có cần cập nhật ở hệ thống khác không?
- Plan có chứa thông tin nhạy cảm cần giới hạn người xem không?

## 17. Ví dụ đọc một plan tổng hợp

Giả sử plan hiển thị:

```text
  # terraform_data.api will be created
  + resource "terraform_data" "api" {
      + input = {
          + name = "orders-api"
          + port = 8080
        }
    }

  # terraform_data.worker will be updated in-place
  ~ resource "terraform_data" "worker" {
        id = "worker-123"
      ~ input = {
          ~ replicas = 1 -> 2
        }
    }

  # example_service.legacy must be replaced
  -/+ resource "example_service" "legacy" {
      ~ network_id = "net-old" -> "net-new" # forces replacement
    }

  # data.example_image.current will be read during apply
 <= data "example_image" "current" {
      + id = (known after apply)
    }

Plan: 2 to add, 1 to change, 1 to destroy.
```

Cách đọc:

- `terraform_data.api` được tạo mới.
- `terraform_data.worker` được cập nhật tại chỗ.
- `example_service.legacy` bị thay thế; số liệu add/destroy trong summary phản ánh hai thao tác của replacement này.
- Data source `example_image.current` sẽ được đọc trong apply vì giá trị chưa sẵn sàng khi plan.
- Summary cần được đối chiếu với các block; không nên kết luận có bốn resource độc lập chỉ từ các con số.

Reviewer cần điều tra vì sao `legacy` phải thay thế, kiểm tra tác động khi `network_id` đổi, xác định service nào phụ thuộc và xem data source image có thể ảnh hưởng resource mới nào.

## 18. Lỗi thường gặp khi đọc plan

| Nhầm lẫn | Cách hiểu đúng | Cách xử lý |
| --- | --- | --- |
| Nghĩ `~` luôn không downtime | Update in-place vẫn có thể restart hoặc gián đoạn | Kiểm tra hành vi API và tài liệu provider. |
| Nghĩ `-/+` và `+/-` giống nhau | Thứ tự xóa/tạo khác nhau và ảnh hưởng availability | Kiểm tra lifecycle và khả năng tồn tại đồng thời. |
| Nghĩ `+` chỉ là thêm một cấu hình vô hại | Resource mới có thể tạo chi phí hoặc mở quyền truy cập | Review security, quota, network và ownership. |
| Nghĩ `-` chỉ xóa block HCL | Terraform dự kiến xóa đối tượng thực tế đang quản lý | Kiểm tra dữ liệu, backup và dependency. |
| Đọc dấu thuộc tính như dấu resource | Dấu bên trong block mô tả thay đổi field, không nhất thiết thay đổi toàn resource | Xem ký hiệu ở đầu block resource. |
| Bỏ qua `known after apply` | Giá trị sẽ chỉ biết sau khi thao tác hoặc data source được thực hiện | Xác định dependency và cách sử dụng giá trị. |
| Chỉ đọc summary cuối plan | Summary không giải thích resource nào bị tác động | Review từng block và output changes. |
| Xem exit code `2` là lỗi | Với detailed exit code, `2` nghĩa là có thay đổi | Phân loại `0`, `1`, `2` trong CI/CD. |
| Apply plan cũ sau khi state đổi | Saved plan có thể không còn hợp lệ | Tạo plan mới và review lại. |
| Chia sẻ plan file công khai | Plan có thể chứa dữ liệu nhạy cảm | Bảo vệ file và giới hạn quyền truy cập. |

## 19. Bài thực hành

Tạo một root module lab dùng `terraform_data` để quan sát create, update và destroy mà không cần tài khoản cloud:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "service_name" {
  type    = string
  default = "orders-api"
}

variable "service_port" {
  type    = number
  default = 8080
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = var.service_port
  }
}

output "service_summary" {
  value = terraform_data.service.output
}
```

Thực hiện:

1. Chạy `terraform init`, `terraform validate` và `terraform plan`; xác định dấu `+` ở resource mới.
2. Apply trong thư mục lab để tạo state ban đầu.
3. Đổi `service_port` từ `8080` sang `8081`, chạy plan và xác định dấu `~`.
4. Đổi `service_name` hoặc một trường trong `input`, đọc plan và ghi nhận hành động provider dự kiến.
5. Tạo saved plan bằng `terraform plan -out=review.tfplan`, sau đó đọc bằng `terraform show review.tfplan`.
6. Chạy `terraform plan -detailed-exitcode` và quan sát mã thoát khi không có thay đổi và khi có thay đổi.
7. Dùng `terraform plan -replace="terraform_data.service"` để quan sát replacement được yêu cầu chủ động.
8. Giải thích sự khác nhau giữa `-/+` và `+/-`, cùng điều kiện để `create_before_destroy` có thể áp dụng.
9. Dùng `terraform destroy` trong thư mục lab để dọn resource thử nghiệm.

Sau bài tập, viết một bản review ngắn gồm summary, các địa chỉ resource bị tác động, hành động, lý do, rủi ro và quyết định chấp thuận hoặc từ chối.

## Tự kiểm tra

- Dấu `+`, `~` và `-` biểu thị hành động nào?
- `-/+` khác `+/-` ở thứ tự thao tác ra sao?
- Khi nào provider yêu cầu replacement thay vì update in-place?
- Dấu `<=` xuất hiện trong trường hợp nào?
- Vì sao một resource replacement thường được tính vào cả add và destroy trong summary?
- `known after apply` có phải là lỗi không?
- Cần xem xét điều gì khi plan có resource bị destroy?
- Vì sao không nên chỉ đọc dòng tổng kết ở cuối plan?
- Exit code `2` của `-detailed-exitcode` biểu thị điều gì?
- Vì sao cần apply đúng saved plan đã được review?
