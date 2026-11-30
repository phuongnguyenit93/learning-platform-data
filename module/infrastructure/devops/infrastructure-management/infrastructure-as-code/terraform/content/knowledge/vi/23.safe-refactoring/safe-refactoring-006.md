# Phân biệt bỏ quản lý bằng state rm hoặc removed block với hủy tài nguyên

## 1. Bỏ quản lý và hủy tài nguyên là hai hành động khác nhau

Terraform dùng state để ghi nhận những resource instance mà một cấu hình đang quản lý. Khi muốn Terraform ngừng quản lý một tài nguyên, có thể gỡ liên kết giữa địa chỉ resource trong state và đối tượng thực tế. Hành động này thường được gọi là *forget* hoặc bỏ quản lý.

Bỏ quản lý không đồng nghĩa với hủy tài nguyên trên cloud. Ví dụ, nếu gỡ một EC2 instance khỏi state mà không yêu cầu provider xóa nó, máy ảo vẫn tồn tại trong AWS. Terraform chỉ không còn theo dõi máy đó qua state hiện tại.

Ngược lại, hủy tài nguyên là thao tác Terraform gọi provider để xóa đối tượng thực tế. Khi một resource bị loại khỏi cấu hình nhưng vẫn còn trong state, plan thường đề xuất destroy để đưa hạ tầng về đúng cấu hình.

Hai cách phổ biến để bỏ quản lý mà giữ đối tượng thực tế là:

- `terraform state rm`: lệnh CLI gỡ địa chỉ resource khỏi state ngay khi lệnh thành công.
- `removed` block với `lifecycle { destroy = false }`: khai báo việc ngừng quản lý trong HCL, sau đó review plan và apply để gỡ địa chỉ khỏi state mà không xóa đối tượng.

Chọn đúng cách rất quan trọng. Nếu nhầm bỏ quản lý với destroy, tài nguyên có thể bị xóa ngoài ý muốn. Nếu nhầm destroy với bỏ quản lý, tài nguyên có thể tiếp tục tồn tại mà không còn được kiểm soát hoặc giám sát bởi Terraform.

## 2. Terraform quản lý mối liên hệ giữa cấu hình, state và hạ tầng

Có thể hình dung ba thành phần:

```mermaid
flowchart LR
  C[Terraform configuration] -->|resource address| S[Terraform state]
  S -->|binding| R[Remote object: cloud/API]
  C -->|plan compares desired state| P[Terraform plan]
  S --> P
  R -->|provider refresh/read| P
```

- **Configuration** mô tả trạng thái mong muốn, chẳng hạn `aws_instance.app`.
- **State** lưu địa chỉ Terraform và thông tin liên kết tới đối tượng thực tế.
- **Remote object** là tài nguyên do provider quản lý trên nền tảng cloud hoặc dịch vụ bên ngoài.

Khi Terraform còn cả khai báo resource và state binding, nó có thể so sánh cấu hình, state và dữ liệu đọc từ provider. Khi bỏ binding khỏi state, Terraform không còn biết resource đó thuộc quyền quản lý của địa chỉ cũ.

Nếu resource block vẫn còn trong cấu hình sau khi bị gỡ khỏi state, plan có thể đề xuất tạo một instance mới tại địa chỉ đó. Nếu resource block đã được loại khỏi cấu hình và state binding cũng được gỡ, Terraform không còn đề xuất destroy đối tượng đó vì state không còn ghi nhận nó.

## 3. So sánh state rm, removed block và destroy

| Cách thực hiện | Thay đổi state | Xóa remote object | Có plan để review trước không? |
| --- | --- | --- | --- |
| `terraform state rm ADDRESS` | Gỡ binding ngay khi lệnh thành công | Không | Có thể dry-run trước; lệnh thật là thao tác trực tiếp lên state |
| `removed` với `destroy = false` | Gỡ binding khi apply plan | Không | Có, qua `terraform plan` |
| `removed` mặc định hoặc `destroy = true` | Gỡ binding sau khi xử lý removal | Có, Terraform yêu cầu provider destroy | Có, qua `terraform plan` |
| Xóa resource block khỏi cấu hình nhưng vẫn giữ binding trong state | Chưa gỡ binding trước plan | Thường có, plan đề xuất destroy | Có, nhưng đây là luồng hủy tài nguyên |

Điểm quyết định của `removed` block là thuộc tính `lifecycle.destroy`. Nếu đặt `false`, Terraform quên resource nhưng giữ đối tượng thực tế. Nếu không đặt hoặc đặt `true`, hành vi mặc định là destroy tài nguyên khi áp dụng removal.

## 4. Dùng terraform state rm để bỏ quản lý

`terraform state rm` xóa một hoặc nhiều địa chỉ khỏi state đang được Terraform sử dụng. Lệnh không gọi provider để xóa tài nguyên thực tế.

Cú pháp:

```bash
terraform state rm ADDRESS
```

Ví dụ một resource đơn:

```bash
terraform state rm aws_instance.legacy
```

Sau khi lệnh hoàn tất, địa chỉ `aws_instance.legacy` không còn trong state. EC2 instance tương ứng vẫn tồn tại trong AWS, nhưng Terraform không còn quản lý nó qua địa chỉ đó.

Có thể dùng `-dry-run` để xem những địa chỉ sẽ bị gỡ mà chưa thay đổi state:

```bash
terraform state rm -dry-run aws_instance.legacy
```

Hãy kiểm tra output của dry-run và xác nhận đúng resource address trước khi chạy lệnh thật.

## 5. Chọn đúng địa chỉ resource instance

Địa chỉ cần truyền cho `state rm` phải khớp với địa chỉ trong state. Với resource dùng `count` hoặc `for_each`, cần chỉ rõ instance nếu chỉ muốn bỏ quản lý một phần.

Resource dùng `count`:

```bash
terraform state rm 'aws_instance.worker[1]'
```

Resource dùng `for_each`:

```bash
terraform state rm 'aws_instance.app["web"]'
```

Resource nằm trong module:

```bash
terraform state rm 'module.network.aws_subnet.private["app"]'
```

Địa chỉ có thể bao gồm module path, resource type, tên resource và instance key/index. Nếu bỏ toàn bộ địa chỉ resource thay vì một instance, có thể gỡ nhiều binding hơn dự kiến. Trước khi thao tác, dùng:

```bash
terraform state list
```

Đối chiếu địa chỉ thực tế trong state và chỉ chọn đúng phạm vi cần bỏ quản lý. Dấu nháy đơn trong ví dụ shell giúp giữ nguyên dấu ngoặc và dấu nháy kép của key `for_each`; cách escape có thể khác nếu dùng PowerShell hoặc shell khác.

## 6. Điều gì xảy ra nếu resource block vẫn còn sau state rm?

Giả sử cấu hình vẫn có:

```hcl
resource "aws_instance" "legacy" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Sau khi chạy:

```bash
terraform state rm aws_instance.legacy
```

state không còn binding cho `aws_instance.legacy`, nhưng cấu hình vẫn yêu cầu resource đó tồn tại. Lần `terraform plan` tiếp theo có thể đề xuất tạo một EC2 instance mới để đáp ứng cấu hình.

Điều này có thể dẫn đến hai tình huống:

- Nếu nền tảng cho phép tạo thêm đối tượng, Terraform có thể tạo máy mới trong khi máy cũ vẫn tồn tại.
- Nếu tên, địa chỉ hoặc thuộc tính phải duy nhất, thao tác tạo mới có thể thất bại vì đối tượng cũ vẫn chiếm định danh.

Vì vậy, khi mục tiêu là ngừng quản lý resource, cần loại bỏ hoặc thay thế resource block trong cấu hình cùng với thao tác gỡ binding. Không để cấu hình tiếp tục yêu cầu Terraform tạo một đối tượng mà nhóm đã quyết định giao cho hệ thống khác quản lý.

## 7. Dùng removed block để bỏ quản lý theo quy trình khai báo

`removed` block cho phép mô tả việc loại một resource khỏi state trong HCL. Để giữ tài nguyên thực tế, đặt `destroy = false` trong lifecycle:

```hcl
removed {
  from = aws_instance.legacy

  lifecycle {
    destroy = false
  }
}
```

Trong thay đổi này, resource block cũ `aws_instance.legacy` được bỏ khỏi cấu hình và thay bằng `removed` block. Khi chạy plan, Terraform thể hiện rằng resource sẽ không còn được quản lý trong state nhưng không bị hủy. Khi apply plan, binding được gỡ khỏi state và remote instance vẫn tồn tại.

`removed` block được hỗ trợ từ Terraform 1.7.0. Root module cần dùng phiên bản CLI tương thích. Đây là cách có thể review qua pull request, CI plan và approval trước khi thay đổi state.

Không giữ đồng thời resource block và `removed` block cho cùng địa chỉ như thể cả hai cùng quản lý một resource. Hãy dùng `removed` block thay cho khai báo resource cũ trong cấu hình của thay đổi migration.

## 8. Hành vi mặc định của removed block là destroy

Nếu không khai báo `lifecycle { destroy = false }`, `removed` block mặc định cho phép Terraform hủy tài nguyên:

```hcl
removed {
  from = aws_instance.legacy
}
```

Đây là một yêu cầu removal có destroy. Terraform sẽ lập kế hoạch hủy đối tượng theo hành vi provider, rồi loại binding khỏi state khi thao tác được áp dụng.

So sánh:

```hcl
# Chỉ bỏ quản lý, giữ đối tượng thực tế
removed {
  from = aws_instance.legacy

  lifecycle {
    destroy = false
  }
}
```

```hcl
# Hủy đối tượng thực tế khi apply removal
removed {
  from = aws_instance.legacy
}
```

Đọc kỹ plan để xác nhận hành vi. Không suy luận rằng mọi `removed` block đều giữ tài nguyên; thiếu `destroy = false` có thể dẫn đến hủy đối tượng.

## 9. Quy trình dùng removed block an toàn

Một quy trình có thể review được:

1. Xác nhận resource cần ngừng quản lý và lý do bàn giao.
2. Xác nhận ai sẽ chịu trách nhiệm quản lý resource sau khi Terraform quên nó.
3. Kiểm tra địa chỉ resource trong state bằng `terraform state list`.
4. Xác nhận Terraform CLI từ phiên bản 1.7.0 trở lên.
5. Xóa resource block cũ khỏi cấu hình và thêm `removed` block với `destroy = false`.
6. Chạy `terraform fmt` và `terraform validate`.
7. Chạy `terraform plan` và xác nhận plan không yêu cầu destroy đối tượng.
8. Review thay đổi, approval theo môi trường và apply plan đã duyệt.
9. Chạy `terraform state list` để xác nhận địa chỉ không còn trong state.
10. Kiểm tra đối tượng vẫn tồn tại qua cloud inventory/API và xác nhận owner mới đã tiếp nhận.
11. Lưu ticket, lý do, người phê duyệt và bằng chứng sau migration.

Ví dụ cấu hình:

```hcl
removed {
  from = aws_s3_bucket.legacy_logs

  lifecycle {
    destroy = false
  }
}
```

Sau apply, bucket vẫn tồn tại. Nhóm cần bảo đảm một quy trình khác chịu trách nhiệm về policy, encryption, lifecycle, backup, access và chi phí của bucket đó.

## 10. Quy trình dùng terraform state rm an toàn

`terraform state rm` thay đổi state ngay khi chạy, không đi qua chu trình plan/apply của một `removed` block. Vì vậy, cần có kiểm soát vận hành chặt hơn:

1. Dừng hoặc điều phối các pipeline và thao tác Terraform khác trên cùng state.
2. Xác nhận đúng thư mục root module, backend và workspace.
3. Chạy `terraform state list` để lấy đúng địa chỉ.
4. Tạo backup state theo quy trình bảo mật.
5. Chạy `terraform state rm -dry-run ADDRESS` để kiểm tra phạm vi.
6. Chuẩn bị thay đổi cấu hình để resource block không còn yêu cầu quản lý đối tượng đó.
7. Thực hiện lệnh `terraform state rm ADDRESS` trong cửa sổ thay đổi đã điều phối.
8. Hoàn tất thay đổi cấu hình và không chạy plan ở trạng thái trung gian còn resource block nhưng đã mất state binding.
9. Chạy plan sau khi cả state và cấu hình đã nhất quán.
10. Xác minh remote object vẫn tồn tại và owner mới đã tiếp nhận.

Với state remote, Terraform thường dùng backend locking cho lệnh state nếu backend hỗ trợ. Không dùng `-lock=false` để né xung đột. Nếu không thể xác minh đúng state hoặc không thể ngăn thao tác đồng thời, dừng và điều phối lại.

## 11. Backup và bảo vệ state trước khi bỏ quản lý

Thao tác state có thể làm thay đổi cách Terraform nhận diện tài nguyên. Trước khi dùng `state rm` hoặc thực hiện migration, cần có bản backup phù hợp và biết cách phục hồi.

Có thể lấy một bản sao state để kiểm tra:

```bash
terraform state pull > state-before-removal.json
```

Tệp state có thể chứa secret, dữ liệu kết nối và thông tin hạ tầng nhạy cảm. Lưu trong kho được mã hóa, giới hạn quyền truy cập và theo chính sách retention. Không commit vào repository hoặc đính kèm trong ticket công khai.

Với backend có versioning, ghi nhận object version hoặc snapshot tương ứng theo quy trình của nền tảng. Backup phải thuộc đúng backend/workspace và cần được xác minh có thể đọc lại. Không sửa trực tiếp JSON state để thay cho các lệnh Terraform.

## 12. Bàn giao quyền quản lý cho hệ thống khác

Bỏ resource khỏi state chỉ làm Terraform hiện tại ngừng quản lý nó. Điều đó không tự động đăng ký tài nguyên vào công cụ mới.

Nếu bàn giao cho một Terraform root module khác, cần phối hợp để tránh hai state cùng quản lý một remote object. Quy trình có thể gồm:

- Xác định state nguồn và state đích.
- Chọn thời điểm chuyển giao và ngăn các pipeline hai phía cùng thao tác.
- Bỏ binding khỏi state nguồn theo quy trình đã chọn.
- Import resource vào state đích bằng `import` block hoặc `terraform import` phù hợp.
- Kiểm tra plan ở state đích để bảo đảm cấu hình khớp với đối tượng hiện hữu.
- Xác nhận state nguồn không còn quản lý resource và state đích đã nhận quyền quản lý.

Nếu mục tiêu là đổi địa chỉ trong cùng một state, hãy xem xét `moved` block hoặc `terraform state mv` thay vì bỏ quản lý rồi import lại. Di chuyển địa chỉ trong cùng state thường giữ binding liên tục và tránh khoảng thời gian resource không được theo dõi.

Nếu bàn giao cho một hệ thống không phải Terraform, cần chỉ rõ nhóm sở hữu, công cụ quản lý, nguồn cấu hình chuẩn và cách phát hiện drift. Không để tài nguyên quan trọng rơi vào trạng thái không có chủ sở hữu.

## 13. Kiểm tra dependency trước khi bỏ quản lý

Một resource có thể được resource khác tham chiếu qua thuộc tính. Khi bỏ resource khỏi state và cấu hình, các tham chiếu đó có thể không còn hợp lệ.

Ví dụ, một instance dùng output của module mạng:

```hcl
resource "aws_instance" "app" {
  subnet_id = aws_subnet.private.id
  ami       = var.ami_id
}
```

Nếu `aws_subnet.private` được bỏ khỏi module, cần thay thế cách lấy subnet ID bằng một data source, input variable hoặc module output từ hệ thống sở hữu mới. Không xóa resource block rồi để tham chiếu HCL bị lỗi.

Trước khi bỏ quản lý, kiểm tra:

- Resource nào tham chiếu trực tiếp tới resource được gỡ?
- Có `depends_on`, `replace_triggered_by` hoặc module output liên quan không?
- Các resource phụ thuộc có cần tiếp tục tồn tại không?
- Thông tin ID/ARN/endpoint sẽ được cung cấp từ đâu sau bàn giao?
- Hệ thống quản lý mới có bảo đảm vòng đời và quyền truy cập tương đương không?

Plan sau thay đổi phải được review để xác nhận các resource còn lại không bị replacement hoặc destroy ngoài dự kiến.

## 14. Xác minh sau khi bỏ quản lý

Sau khi dùng `state rm` hoặc apply `removed` block với `destroy = false`, cần kiểm tra cả state và remote object:

```bash
terraform state list
terraform plan
```

Địa chỉ đã bỏ quản lý không còn xuất hiện trong state. Nếu resource block vẫn còn trong cấu hình, plan có thể đề xuất tạo mới; đó là dấu hiệu cần xem lại cấu hình.

Kiểm tra đối tượng thực tế bằng cloud console, CLI hoặc API phù hợp. Xác nhận ID, trạng thái, tag, quyền, kết nối và dữ liệu vẫn đúng. Nếu một hệ thống khác tiếp nhận, xác minh resource đã được đăng ký hoặc import vào hệ thống đó.

Không xem việc địa chỉ biến mất khỏi `terraform state list` là bằng chứng tài nguyên đã được xóa. Đây chỉ là bằng chứng Terraform state hiện tại không còn ghi nhận địa chỉ đó.

## 15. Những tình huống không nên dùng state rm hoặc removed block

Không dùng thao tác bỏ quản lý nếu mục tiêu thực sự là hủy tài nguyên và không còn nhu cầu giữ nó. Trong trường hợp đó, hãy để Terraform lập kế hoạch destroy theo cấu hình và review plan.

Không dùng state rm hoặc removed block để:

- Che giấu một thay đổi destroy/replacement không được phê duyệt.
- Tránh sửa lỗi cấu hình hoặc provider.
- Xử lý drift mà chưa hiểu nguyên nhân.
- Bỏ tài nguyên khỏi state trong khi không có nhóm nào tiếp nhận.
- Cho phép hai Terraform state cùng quản lý một remote object.
- Né state locking hoặc quy trình change management.
- Làm cho plan trông “xanh” mà không giải quyết nguồn gốc vấn đề.

Nếu resource đã bị xóa thủ công ngoài Terraform, việc gỡ state binding có thể phù hợp sau khi xác minh trạng thái thực tế. Tuy nhiên, nếu cấu hình vẫn yêu cầu resource tồn tại, Terraform sẽ có thể tạo lại nó. Hãy xác định mục tiêu mong muốn trước khi chọn thao tác.

## 16. So sánh bằng tình huống thực tế

Giả sử một bucket log cần được chuyển từ Terraform sang một nền tảng quản trị khác, nhưng dữ liệu phải được giữ lại.

| Lựa chọn | Điều xảy ra | Đánh giá |
| --- | --- | --- |
| Xóa resource block rồi apply plan bình thường | Terraform có thể destroy bucket | Không phù hợp nếu cần giữ dữ liệu |
| Chạy `terraform state rm` nhưng giữ resource block | State mất binding; plan sau đó có thể tạo bucket mới | Dễ gây xung đột tên hoặc tạo đối tượng không mong muốn |
| Xóa resource block và dùng `removed` với `destroy = false` | Plan/apply gỡ binding, giữ bucket | Phù hợp khi cần review và audit qua HCL |
| Chuẩn bị cấu hình bàn giao, backup rồi dùng `state rm` | Gỡ binding trực tiếp khỏi state, giữ bucket | Có thể dùng cho thao tác quản trị có điều phối chặt |

Trong cả hai cách bỏ quản lý, nhóm cần xác nhận hệ thống mới đã tiếp nhận bucket và tiếp tục quản lý encryption, access policy, retention, logging và chi phí.

## 17. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `state rm` xóa tài nguyên cloud | Resource vẫn tồn tại nhưng không còn trong state | Kiểm tra remote object riêng; dùng destroy nếu mục tiêu là xóa |
| Chạy state rm nhưng giữ resource block | Plan có thể đề xuất tạo resource mới | Loại bỏ khai báo cũ hoặc dùng removed block đúng cách |
| Dùng removed block mà quên `destroy = false` | Terraform mặc định có thể destroy resource | Ghi rõ `lifecycle { destroy = false }` khi cần giữ tài nguyên |
| Gỡ sai instance key/index | Bỏ quản lý nhầm nhiều hoặc sai resource | Đối chiếu `terraform state list` và dùng địa chỉ chính xác |
| Không backup state | Khó phục hồi nếu thao tác sai | Tạo backup bảo mật trước khi thay đổi |
| Không điều phối pipeline đồng thời | Có thể xảy ra xung đột state hoặc tạo lại resource | Dùng locking và cửa sổ thay đổi |
| Không cập nhật dependency | Cấu hình còn tham chiếu resource đã bỏ | Thay bằng input/data source/output phù hợp |
| Không bàn giao owner mới | Tài nguyên trở thành unmanaged | Ghi nhận chủ sở hữu và công cụ tiếp nhận |
| Nhầm state list trống với tài nguyên đã bị xóa | Có thể bỏ qua resource vẫn đang chạy và phát sinh chi phí | Kiểm tra cloud inventory/API |

## 18. Checklist trước khi bỏ quản lý hoặc destroy

- [ ] Mục tiêu là giữ remote object hay hủy nó đã được xác định rõ.
- [ ] Đã xác nhận resource address và instance key/index chính xác.
- [ ] Đã kiểm tra backend, workspace và state đang thao tác.
- [ ] Đã kiểm tra resource phụ thuộc và tham chiếu HCL.
- [ ] Đã xác định owner/công cụ tiếp nhận nếu resource sẽ được giữ lại.
- [ ] Đã tạo backup state và bảo vệ dữ liệu backup.
- [ ] Đã kiểm tra không có pipeline hoặc thao tác Terraform cạnh tranh.
- [ ] Nếu dùng `removed`, đã đặt `destroy = false` khi cần giữ tài nguyên.
- [ ] Nếu dùng `state rm`, đã chạy dry-run và điều phối cấu hình cùng state.
- [ ] Đã review plan hoặc output của lệnh trước khi xác nhận.
- [ ] Sau thao tác, đã kiểm tra state list và remote object riêng biệt.
- [ ] Đã xác nhận owner mới và lưu audit trail.

## 19. Kết luận

`terraform state rm` và `removed` block có thể gỡ một resource khỏi state mà không hủy remote object. `state rm` là lệnh CLI thay đổi state trực tiếp; `removed` block mô tả việc removal trong HCL để Terraform lập plan và apply. Với `removed`, cần khai báo `lifecycle { destroy = false }` khi muốn giữ tài nguyên; nếu không, hành vi mặc định có thể là destroy.

Hãy phân biệt rõ việc Terraform ngừng quản lý với việc provider xóa tài nguyên. Trước khi thao tác, xác nhận mục tiêu, đúng backend/workspace/address, backup, locking, dependency và owner tiếp nhận. Sau khi bỏ quản lý, kiểm tra state và remote object bằng các nguồn riêng. Khi cần đổi địa chỉ trong cùng state, cân nhắc `moved` block hoặc `terraform state mv`; khi cần bàn giao sang state khác, lập kế hoạch import và tránh để hai state cùng quản lý một đối tượng. Những bước này giúp tái cấu trúc Terraform an toàn và tránh mất tài nguyên ngoài ý muốn.
