# Sử dụng ignore_changes trong mô hình có thành phần quản lý bên ngoài

Trong một hệ thống thực tế, Terraform có thể cùng tồn tại với các công cụ hoặc controller khác đang điều chỉnh một phần cấu hình của cùng tài nguyên. Ví dụ, Terraform tạo Auto Scaling Group nhưng bộ autoscaler thay đổi số instance đang chạy; Terraform tạo máy chủ nhưng công cụ vá lỗi cập nhật một tag vận hành; hoặc Terraform khai báo workload Kubernetes trong khi Horizontal Pod Autoscaler điều chỉnh số replica. Nếu Terraform cố khôi phục mọi thuộc tính về đúng giá trị trong file HCL ở mỗi lần plan, hai hệ thống có thể liên tục ghi đè thay đổi của nhau.

`lifecycle.ignore_changes` cho phép chỉ định những thuộc tính Terraform không nên cố đồng bộ lại trong các lần cập nhật. Cơ chế này hữu ích khi quyền quản lý một số thuộc tính được giao rõ ràng cho thành phần bên ngoài. Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học cần biết cách phân chia quyền sở hữu, chọn đúng thuộc tính cần bỏ qua và đánh giá rủi ro khi Terraform không còn chủ động sửa sai lệch ở những thuộc tính đó.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích xung đột có thể xảy ra khi Terraform và một controller bên ngoài cùng thay đổi tài nguyên.
- Sử dụng `ignore_changes` cho một thuộc tính hoặc một phần tử lồng cụ thể.
- Phân biệt bỏ qua thay đổi của một thuộc tính với bỏ qua toàn bộ cập nhật bằng `all`.
- Hiểu cách `ignore_changes` tương tác với create, refresh, update và destroy.
- Đánh giá ảnh hưởng tới drift, bảo mật, khả năng quan sát và trách nhiệm vận hành.
- Thiết kế quy trình phối hợp giữa Terraform và hệ thống quản lý bên ngoài.

## 1. Vấn đề khi nhiều hệ thống cùng quản lý một tài nguyên

Terraform hoạt động dựa trên cấu hình mong muốn. Trong một lần plan thông thường, Terraform đọc cấu hình, làm mới thông tin tài nguyên từ provider và so sánh trạng thái thực tế với cấu hình. Nếu một thuộc tính đã bị thay đổi bên ngoài, Terraform có thể đề xuất đưa thuộc tính đó trở lại giá trị trong HCL.

Điều này gây xung đột nếu thay đổi bên ngoài là có chủ đích. Ví dụ:

- Terraform khai báo `desired_capacity = 3`, nhưng autoscaler tăng số instance lên `5` khi lưu lượng tăng.
- Terraform khai báo một bộ tags ban đầu, nhưng hệ thống quản lý bản vá thêm tag `LastPatchedBy` sau mỗi lần vá.
- Terraform tạo workload Kubernetes với `replicas = 2`, nhưng Horizontal Pod Autoscaler thay đổi replica theo tải.
- Terraform tạo tài nguyên mạng, còn hệ thống quản trị mạng cập nhật một trường metadata hoặc trạng thái được phép thay đổi độc lập.

Nếu Terraform tiếp tục áp đặt giá trị cũ, hai hệ thống có thể tạo ra vòng lặp ghi đè. Autoscaler tăng capacity rồi Terraform giảm lại; lần sau autoscaler lại tăng. Hệ thống bản vá thêm tag rồi Terraform xóa; lần tiếp theo công cụ bản vá lại thêm. Kết quả là plan liên tục xuất hiện thay đổi và hành vi vận hành khó dự đoán.

## 2. Xác định quyền sở hữu trước khi dùng ignore_changes

`ignore_changes` chỉ nên được dùng sau khi xác định rõ ai là nguồn có thẩm quyền đối với từng thuộc tính. Với một tài nguyên có nhiều thành phần tham gia quản lý, hãy chia trách nhiệm theo thuộc tính thay vì để nhiều hệ thống cùng ghi một giá trị.

Ví dụ phân chia quyền sở hữu cho một Auto Scaling Group:

| Thuộc tính | Thành phần quản lý | Lý do |
| --- | --- | --- |
| `min_size` | Terraform | Giới hạn dưới là quyết định kiến trúc và chi phí do cấu hình hạ tầng quản lý. |
| `max_size` | Terraform | Giới hạn trên phải tuân theo quota và chính sách capacity đã duyệt. |
| `desired_capacity` | Autoscaler | Bộ autoscaler điều chỉnh số instance theo tải thực tế. |
| Launch template và IAM role | Terraform | Đây là cấu hình nền tảng cần review và quản lý phiên bản. |

Trước khi bỏ qua một thuộc tính, cần trả lời:

1. Thành phần bên ngoài nào sẽ thay đổi thuộc tính đó?
2. Thay đổi có được phép thực hiện tự động hay phải qua phê duyệt?
3. Ai chịu trách nhiệm phát hiện giá trị vượt giới hạn hoặc thay đổi sai?
4. Terraform còn cần quản lý những thuộc tính nào của cùng tài nguyên?
5. Khi thành phần bên ngoài ngừng hoạt động, ai sẽ tiếp quản thuộc tính?

Một thuộc tính chỉ nên có một nguồn có thẩm quyền tại một thời điểm. Nếu hai hệ thống cùng có quyền ghi mà không có quy tắc ưu tiên, `ignore_changes` chỉ che bớt xung đột trong plan chứ không giải quyết được xung đột quyền sở hữu.

## 3. ignore_changes hoạt động như thế nào?

`ignore_changes` là một lifecycle meta-argument đặt bên trong khối `lifecycle` của resource. Nó chỉ định những thuộc tính mà Terraform không dùng giá trị cấu hình để đề xuất cập nhật trong các lần update tiếp theo.

Điểm quan trọng là hành vi khác nhau giữa lúc tạo và lúc cập nhật:

- **Create:** Terraform vẫn dùng cấu hình HCL để tạo resource. Giá trị khai báo ban đầu của thuộc tính bị ignore vẫn được dùng khi tạo, trừ khi thuộc tính đó có hành vi riêng theo schema provider.
- **Refresh:** Terraform vẫn gọi provider để đọc trạng thái thực tế. Giá trị hiện tại từ hệ thống đích vẫn có thể được ghi nhận trong state.
- **Update:** Terraform bỏ qua khác biệt ở những thuộc tính được chỉ định và không cố đưa chúng trở lại giá trị cấu hình chỉ vì chúng đã thay đổi bên ngoài.
- **Destroy:** `ignore_changes` không ngăn Terraform xóa resource khi cấu hình hoặc state yêu cầu destroy.

```mermaid
flowchart TD
    A[Terraform đọc HCL và state] --> B[Provider refresh trạng thái thực tế]
    B --> C[So sánh với cấu hình]
    C --> D{Thuộc tính có nằm trong ignore_changes?}
    D -->|Không| E[Plan update nếu có khác biệt cần sửa]
    D -->|Có| F[Không đề xuất đồng bộ thuộc tính đó]
    E --> G[Review plan và apply]
    F --> G
```

Vì vậy, `ignore_changes` không tắt provider, không ngăn refresh và cũng không làm thuộc tính biến mất khỏi state. Nó điều chỉnh cách Terraform xử lý khác biệt khi lập kế hoạch cập nhật.

## 4. Cú pháp ignore_changes cho một thuộc tính

Ví dụ sau minh họa một máy chủ AWS có tag `LastPatchedBy` được công cụ quản lý bản vá cập nhật sau khi tạo:

```hcl
variable "ami_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "common_tags" {
  type = map(string)
  default = {
    Environment = "test"
    ManagedBy   = "Terraform"
  }
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = merge(var.common_tags, {
    Name = "orders-api"
  })

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
```

Terraform vẫn quản lý `Name`, `Environment`, `ManagedBy`, `ami`, `instance_type` và `subnet_id`. Công cụ bản vá được phép cập nhật riêng tag `LastPatchedBy`. Nếu công cụ bên ngoài thay đổi `Name`, Terraform vẫn có thể phát hiện và đề xuất khôi phục tên theo cấu hình.

Đường dẫn thuộc tính trong `ignore_changes` được viết như tham chiếu thuộc tính HCL, không đặt trong chuỗi. Có thể bỏ qua toàn bộ một thuộc tính cấp cao như `tags`, hoặc chỉ một phần tử map như `tags["LastPatchedBy"]`. Cách chọn phạm vi càng hẹp thì Terraform càng giữ được quyền quản lý các thuộc tính còn lại.

## 5. Bỏ qua thuộc tính lồng nhau

Resource có thể chứa nested block hoặc cấu trúc map/list. Khi chỉ một trường con do controller bên ngoài quản lý, hãy chỉ rõ đường dẫn tới trường đó nếu schema provider cho phép truy cập theo đường dẫn.

Ví dụ minh họa cho một workload Kubernetes dùng Horizontal Pod Autoscaler điều chỉnh số replica:

```hcl
resource "kubernetes_deployment_v1" "application" {
  metadata {
    name = "orders-api"
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "orders-api"
      }
    }

    template {
      metadata {
        labels = {
          app = "orders-api"
        }
      }

      spec {
        container {
          name  = "api"
          image = "example/orders-api:1.0.0"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      spec[0].replicas
    ]
  }
}
```

Trong ví dụ, Terraform vẫn khai báo workload và các thuộc tính khác. Horizontal Pod Autoscaler có thể điều chỉnh `spec.replicas`; Terraform không cố đưa replica về số ban đầu trong các lần update. Cú pháp đường dẫn phải khớp schema của đúng resource và phiên bản provider đang sử dụng. Hãy kiểm tra tài liệu provider trước khi áp dụng cho nested block thực tế.

Không dùng một đường dẫn rộng nếu chỉ một trường con cần được giao cho controller. Ví dụ bỏ qua toàn bộ `spec` sẽ khiến Terraform mất khả năng quản lý nhiều thuộc tính khác trong workload.

## 6. Bỏ qua toàn bộ thuộc tính với all

Terraform hỗ trợ giá trị đặc biệt `all`:

```hcl
resource "example_external_object" "managed_elsewhere" {
  name = var.object_name

  lifecycle {
    ignore_changes = all
  }
}
```

Với `ignore_changes = all`, Terraform có thể tạo và xóa resource nhưng không đề xuất cập nhật resource đó. Cách này có nghĩa quyền quản lý các thay đổi sau khi tạo gần như được giao hoàn toàn cho hệ thống bên ngoài.

Chỉ dùng `all` khi có chủ đích rõ ràng rằng Terraform chịu trách nhiệm tạo/xóa, còn mọi thay đổi trong suốt vòng đời do một hệ thống khác quản lý. Đây là phạm vi rất rộng và có thể che giấu thay đổi quan trọng như cấu hình bảo mật, network hoặc encryption. Trong hầu hết trường hợp chia sẻ quyền sở hữu, danh sách thuộc tính cụ thể an toàn và dễ review hơn.

## 7. Điều gì xảy ra khi giá trị bên ngoài thay đổi?

Giả sử Terraform tạo một máy chủ với tags:

```hcl
tags = {
  Environment = "test"
  ManagedBy   = "Terraform"
}
```

Sau đó công cụ bản vá thêm tag `LastPatchedBy = "patch-agent"`. Ở lần plan tiếp theo:

- Provider đọc tags hiện tại từ API.
- Terraform nhận biết tag mới trong trạng thái thực tế.
- Vì đường dẫn `tags["LastPatchedBy"]` nằm trong `ignore_changes`, Terraform không đề xuất xóa tag đó chỉ vì nó không có trong cấu hình HCL.
- Nếu `Environment` bị đổi ngoài dự kiến, Terraform vẫn có thể đề xuất đưa nó về giá trị đã khai báo.

Nếu công cụ bên ngoài thay đổi một thuộc tính bị ignore, state sau refresh có thể phản ánh giá trị mới. Cấu hình HCL vẫn thể hiện giá trị khởi tạo hoặc ý định ban đầu, còn Terraform không dùng khác biệt của thuộc tính đó để đề xuất update. Điều này cần được hiểu rõ khi đọc state và plan: giá trị trong state có thể không giống literal trong file cấu hình đối với thuộc tính được bỏ qua.

`ignore_changes` không tự xác minh thay đổi bên ngoài có hợp lệ hay không. Nếu controller ghi một giá trị sai, Terraform sẽ không tự sửa thuộc tính đó qua plan thông thường. Hệ thống bên ngoài và quy trình giám sát phải chịu trách nhiệm kiểm tra giới hạn, chính sách và tính đúng đắn của giá trị.

## 8. Phân biệt ignore_changes với các cơ chế lifecycle khác

Các lifecycle meta-arguments giải quyết những vấn đề khác nhau:

| Cơ chế | Tác dụng | Không có tác dụng |
| --- | --- | --- |
| `ignore_changes` | Bỏ qua khác biệt update ở thuộc tính được chỉ định. | Không ngăn create/destroy và không xác thực giá trị do hệ thống ngoài ghi. |
| `prevent_destroy` | Làm plan lỗi nếu Terraform định destroy resource trong khi rule còn áp dụng. | Không ngăn người dùng xóa trực tiếp qua API hoặc xóa resource block khỏi cấu hình. |
| `create_before_destroy` | Tạo resource mới trước khi xóa resource cũ trong replacement khi có thể. | Không biến thuộc tính bất biến thành thuộc tính update in-place. |
| `replace_triggered_by` | Kích hoạt replacement khi resource hoặc thuộc tính được tham chiếu thay đổi. | Không phải cơ chế bỏ qua drift. |

Không dùng `ignore_changes` để thay thế `prevent_destroy` khi cần bảo vệ resource khỏi xóa. Cũng không dùng `ignore_changes` để giải quyết một thuộc tính buộc replacement nếu thay đổi đó vẫn có thể xảy ra do thuộc tính khác.

## 9. Chọn phạm vi ignore_changes phù hợp

Phạm vi bỏ qua cần phản ánh chính xác ranh giới quản lý:

| Phạm vi | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Một thuộc tính | `desired_capacity` | Autoscaler quản lý capacity, Terraform quản lý min/max. |
| Một phần tử map | `tags["LastPatchedBy"]` | Công cụ khác chỉ cập nhật một tag. |
| Một trường nested | `spec[0].replicas` | HPA quản lý replica trong khi Terraform quản lý các trường khác. |
| Toàn bộ thuộc tính map/block | `tags` hoặc một block được hỗ trợ | Hệ thống ngoài sở hữu toàn bộ nhóm thuộc tính đó. |
| Tất cả cập nhật | `all` | Terraform chỉ chịu trách nhiệm tạo và xóa; hệ thống khác quản lý mọi thay đổi sau tạo. |

Nguyên tắc là bắt đầu từ phạm vi nhỏ nhất đáp ứng nhu cầu. Nếu chỉ một key trong map do controller khác quản lý, không bỏ qua toàn bộ map. Nếu controller chỉ điều chỉnh replica, không bỏ qua cả cấu hình workload.

## 10. Drift và khả năng quan sát khi dùng ignore_changes

Drift là khác biệt giữa trạng thái thực tế của tài nguyên và cấu hình mong muốn hoặc trạng thái Terraform đang quản lý. Khi dùng `ignore_changes`, Terraform vẫn refresh dữ liệu, nhưng plan thông thường không đề xuất sửa những khác biệt ở thuộc tính đã bỏ qua. Do đó, một phần drift được chấp nhận có chủ đích và không xuất hiện như một hành động update cần thực hiện.

Điều này tạo ra một yêu cầu vận hành: phải có cách quan sát thuộc tính mà Terraform không còn chủ động đồng bộ.

Một số cách thực hiện:

- Dùng API hoặc CLI của hệ thống đích để đọc giá trị thực tế.
- Dùng monitoring hoặc audit log để biết controller nào thay đổi thuộc tính và vào thời điểm nào.
- Dùng policy của controller để giới hạn miền giá trị hợp lệ.
- Review state sau refresh và sử dụng refresh-only plan khi cần đánh giá cập nhật state mà không thay đổi hạ tầng.
- Ghi rõ thuộc tính nào được ignore, hệ thống nào sở hữu và cách kiểm tra giá trị.

Ví dụ lệnh xem thay đổi refresh-only:

```bash
terraform plan -refresh-only
```

Refresh-only plan tập trung vào việc cập nhật state theo trạng thái thực tế được provider đọc về, không lập kế hoạch sửa hạ tầng. Hãy đọc kết quả theo đúng mục đích: nó hỗ trợ xem trạng thái được refresh, không thay thế dashboard hoặc audit log của hệ thống ngoài.

## 11. Rủi ro khi bỏ qua quá nhiều thuộc tính

`ignore_changes` làm giảm khả năng Terraform phát hiện và sửa sai lệch ở các thuộc tính được chỉ định. Nếu phạm vi quá rộng, những thay đổi nguy hiểm có thể tồn tại lâu mà không được thể hiện thành hành động trong plan.

Các rủi ro thường gặp:

- **Drift không được xử lý:** cấu hình thực tế có thể lệch khỏi chính sách mà nhóm nghĩ Terraform đang bảo đảm.
- **Mất dấu nguồn thay đổi:** reviewer không biết controller, người vận hành hay một thao tác thủ công đã sửa thuộc tính.
- **Khó chuyển giao quyền sở hữu:** khi controller bị gỡ, Terraform vẫn không khôi phục giá trị cho tới khi bỏ ignore và xử lý state/plan phù hợp.
- **Ảnh hưởng bảo mật:** các trường như ingress rule, IAM policy, encryption hoặc public access có thể bị thay đổi mà Terraform không sửa lại.
- **Khó debug:** state phản ánh giá trị đã refresh nhưng cấu hình có giá trị khác; người đọc có thể nhầm rằng Terraform đang kiểm soát giá trị đó.

Không ignore thuộc tính chỉ vì plan thường xuyên báo thay đổi hoặc vì muốn plan trông sạch hơn. Hãy xác định nguyên nhân drift, chủ sở hữu hợp lệ và biện pháp kiểm soát trước khi bỏ qua.

## 12. Khi nào không nên dùng ignore_changes?

Tránh dùng `ignore_changes` trong các tình huống sau:

- Không xác định được hệ thống nào chịu trách nhiệm thay đổi thuộc tính.
- Thành phần bên ngoài không có policy hoặc giới hạn để bảo đảm giá trị an toàn.
- Thuộc tính liên quan trực tiếp đến quyền truy cập, firewall, encryption hoặc public exposure mà không có kiểm soát thay thế.
- Nhóm vẫn kỳ vọng Terraform phát hiện và sửa drift ở thuộc tính đó.
- Thay đổi bên ngoài chỉ là thao tác thủ công tạm thời, không phải một mô hình quản lý được phê duyệt.
- Phạm vi `all` được dùng chỉ để che mọi khác biệt do cấu hình đang không ổn định.

Nếu hai hệ thống thật sự cần điều chỉnh cùng một giá trị, hãy thiết kế một nguồn điều phối duy nhất hoặc một cơ chế đồng bộ có quy tắc ưu tiên rõ ràng. `ignore_changes` không phải công cụ giải quyết xung đột ghi đồng thời.

## 13. Quy trình đưa ignore_changes vào module

Trước khi thêm lifecycle rule, thực hiện quy trình sau:

1. **Xác định controller:** ghi tên hệ thống bên ngoài, chức năng và phạm vi resource nó quản lý.
2. **Lập bảng ownership:** liệt kê thuộc tính do Terraform quản lý và thuộc tính do controller quản lý.
3. **Xác minh schema:** kiểm tra thuộc tính và đường dẫn nested theo đúng phiên bản provider.
4. **Chọn phạm vi hẹp:** ignore đúng thuộc tính hoặc key cần thiết, tránh dùng `all` nếu không có lý do rõ ràng.
5. **Kiểm tra lần tạo:** xác nhận giá trị ban đầu trong HCL vẫn được dùng khi resource được tạo.
6. **Thử thay đổi bên ngoài:** cập nhật thuộc tính trong môi trường lab, chạy plan và xác nhận Terraform không cố ghi đè thuộc tính đó.
7. **Thử thay đổi thuộc tính khác:** xác nhận Terraform vẫn quản lý các thuộc tính ngoài danh sách ignore.
8. **Thiết lập quan sát:** xác định cách theo dõi giá trị thực tế, nguồn thay đổi và giới hạn cho controller.
9. **Ghi tài liệu:** mô tả lý do ignore, chủ sở hữu, người chịu trách nhiệm và điều kiện gỡ bỏ.

Trong review, plan cần được kiểm tra cả những thay đổi bị bỏ qua về mặt ownership. Không chỉ xác nhận rằng plan không còn update; phải xác nhận controller thực sự đang quản lý giá trị đó và có cơ chế giám sát phù hợp.

## 14. Thay đổi hoặc gỡ bỏ ignore_changes

Quyền sở hữu thuộc tính có thể thay đổi theo thời gian. Ví dụ, nhóm ngừng dùng autoscaler và muốn Terraform quản lý lại `desired_capacity`. Khi đó, không nên chỉ xóa lifecycle rule mà không kiểm tra giá trị hiện tại.

Quy trình chuyển quyền sở hữu:

1. Xác nhận controller bên ngoài đã ngừng ghi thuộc tính.
2. Đọc giá trị hiện tại từ hệ thống đích và state sau refresh.
3. Quyết định giá trị mục tiêu mà Terraform sẽ quản lý.
4. Cập nhật HCL và xóa đúng đường dẫn khỏi `ignore_changes`.
5. Chạy plan để xem Terraform có đề xuất thay đổi giá trị hay replacement không.
6. Review và apply theo quy trình môi trường.
7. Xác minh controller không tiếp tục ghi đè sau khi Terraform tiếp quản.

Nếu không muốn thay đổi giá trị ngay khi tiếp quản, hãy điều chỉnh cấu hình Terraform cho khớp trạng thái đã được phê duyệt trước khi bỏ ignore. Như vậy lần plan đầu tiên sau chuyển giao không tạo ra thay đổi ngoài ý muốn.

## 15. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Terraform vẫn đề xuất sửa thuộc tính | Đường dẫn ignore sai, không đúng schema hoặc đang bỏ qua thuộc tính khác | Kiểm tra tên thuộc tính, key map và nested block theo tài liệu provider. |
| Plan không còn hiện thay đổi quan trọng | Phạm vi ignore quá rộng | Thu hẹp danh sách và kiểm tra ownership của từng thuộc tính. |
| Giá trị HCL không xuất hiện trên resource sau lần tạo | Nhầm rằng ignore_changes chỉ bỏ qua từ lần update đầu tiên | Kiểm tra cấu hình create và schema provider; ignore không thay thế giá trị khởi tạo. |
| Controller và Terraform tiếp tục ghi đè nhau | Cả hai vẫn cùng có quyền quản lý một thuộc tính | Chọn một nguồn có thẩm quyền và phân chia thuộc tính rõ ràng. |
| State có giá trị khác file HCL | Thuộc tính được refresh từ bên ngoài và bị ignore trong update | Kiểm tra ownership, state và giá trị thực tế qua API. |
| Xóa resource nhưng nghĩ ignore sẽ giữ lại | ignore_changes không chặn destroy | Dùng cơ chế bảo vệ phù hợp như `prevent_destroy` nếu cần ngăn Terraform destroy. |
| Gỡ ignore làm plan xuất hiện nhiều thay đổi | Giá trị thực tế đã khác cấu hình trong thời gian dài | Đồng bộ HCL với giá trị mục tiêu đã duyệt trước khi tiếp quản lại. |

## 16. Bài thực hành

Mục tiêu là mô phỏng tình huống Terraform tạo một tài nguyên và công cụ bên ngoài cập nhật một tag vận hành. Có thể dùng tài khoản AWS lab nếu đã được cấp; không thực hiện trên máy chủ production.

Khai báo resource minh họa:

```hcl
variable "ami_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "tags" {
  type = map(string)
  default = {
    Environment = "lab"
    ManagedBy   = "Terraform"
    Name        = "ignore-changes-lab"
  }
}

resource "aws_instance" "lab" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = var.subnet_id
  tags          = var.tags

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
```

Thực hiện các yêu cầu:

1. Cấp `ami_id` và `subnet_id` từ môi trường lab, chạy `terraform init`, `terraform validate` và `terraform plan`.
2. Review plan và tạo resource theo quy trình lab.
3. Dùng AWS Console hoặc API có quyền phù hợp để thêm tag `LastPatchedBy = "patch-agent"` vào instance.
4. Chạy lại `terraform plan`; xác nhận Terraform không đề xuất xóa tag được ignore.
5. Thay đổi tag `Environment` ngoài AWS Console; chạy plan và xác nhận Terraform vẫn đề xuất khôi phục tag do Terraform quản lý.
6. Thử đổi `ignore_changes` từ một key sang toàn bộ `tags`, so sánh phạm vi thay đổi bị bỏ qua.
7. Xóa rule ignore trong môi trường lab, chạy plan và giải thích tác động khi Terraform tiếp quản tag `LastPatchedBy`.
8. Dọn tài nguyên sau khi hoàn thành và xác minh không còn instance thử nghiệm.

Nếu không có tài khoản AWS, hãy mô tả quy trình trên bằng một provider/resource lab tương đương và giải thích rõ thuộc tính nào do hệ thống ngoài quản lý. Trọng tâm là hiểu ownership và kết quả plan, không phải tạo hạ tầng thật.

## Tự kiểm tra

- Vì sao Terraform và một controller bên ngoài có thể ghi đè thay đổi của nhau?
- `ignore_changes` tác động thế nào ở giai đoạn create, refresh, update và destroy?
- Vì sao nên ignore một key trong map thay vì toàn bộ map?
- `ignore_changes = all` cho phép Terraform thực hiện những hành động nào?
- Thuộc tính bị ignore có còn được refresh và lưu trong state không?
- Vì sao ignore_changes không phải công cụ phát hiện hoặc sửa drift?
- Những loại thuộc tính nào cần đặc biệt thận trọng trước khi bỏ qua?
- Cần thực hiện những bước nào khi chuyển quyền sở hữu thuộc tính từ controller về Terraform?
