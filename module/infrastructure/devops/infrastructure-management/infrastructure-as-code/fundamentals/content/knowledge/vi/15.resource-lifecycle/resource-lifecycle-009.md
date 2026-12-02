# Xóa tài nguyên có chủ sở hữu, xác nhận phụ thuộc và phương án phục hồi

Xóa một tài nguyên hạ tầng là một thay đổi có thể ảnh hưởng đến dịch vụ, dữ liệu, quyền truy cập và các nhóm đang sử dụng tài nguyên đó. Một máy ảo có thể đã ngừng nhận lưu lượng nhưng vẫn giữ ổ đĩa chứa dữ liệu; một subnet có thể trông không còn workload nhưng vẫn là nơi đặt endpoint của một hệ thống khác; một bucket có thể được chia sẻ bởi nhiều ứng dụng. Vì vậy, trước khi xóa cần xác định ai sở hữu tài nguyên, ai còn phụ thuộc vào nó, dữ liệu nào cần giữ và cách khôi phục nếu kết quả không như dự kiến.

Trong Infrastructure as Code (IaC), công cụ có thể tính toán thứ tự xóa dựa trên đồ thị phụ thuộc, nhưng đồ thị chỉ phản ánh những quan hệ mà cấu hình và provider thể hiện. Nó không tự biết mọi consumer bên ngoài, yêu cầu lưu giữ dữ liệu hay cam kết vận hành của tổ chức. Quy trình decommission cần kết hợp thông tin ownership, inventory, review kế hoạch, sao lưu, phê duyệt và xác minh sau khi thực hiện.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, nội dung này giúp quản lý vòng đời tài nguyên nhất quán, bảo vệ state và dữ liệu, đồng thời kiểm soát thay đổi hạ tầng qua CI/CD. Các ví dụ dùng Terraform/HCL; lệnh và lifecycle feature cụ thể cần đối chiếu với phiên bản công cụ và provider đang sử dụng.

## 1. Xóa tài nguyên là một quy trình decommission

Decommission là quá trình đưa một tài nguyên hoặc một nhóm tài nguyên ra khỏi vận hành một cách có kiểm soát. Quá trình này thường gồm nhiều bước hơn thao tác xóa ở cloud console hoặc chạy lệnh IaC.

Một quy trình decommission cần trả lời:

- Tài nguyên nào sẽ bị xóa và định danh thực tế của nó là gì?
- Ai là owner chịu trách nhiệm xác nhận việc ngừng sử dụng?
- Dịch vụ, nhóm hoặc tài nguyên nào còn phụ thuộc vào nó?
- Có dữ liệu, log, snapshot hoặc bằng chứng nào cần lưu giữ không?
- Việc xóa có ảnh hưởng đến tính sẵn sàng, bảo mật, chi phí hoặc tuân thủ không?
- Ai phê duyệt và danh tính nào được phép thực hiện?
- Nếu xóa nhầm hoặc phát sinh sự cố, có thể khôi phục bằng cách nào và trong thời gian bao lâu?

Không nên xem một tài nguyên là an toàn để xóa chỉ vì nó không có lưu lượng trong một khoảng thời gian ngắn hoặc không xuất hiện trong dashboard chính. Một tài nguyên có thể phục vụ tác vụ định kỳ, disaster recovery, tích hợp ít dùng hoặc một nhóm khác.

## 2. Xác định chủ sở hữu và phạm vi tài nguyên

Trước khi lập kế hoạch xóa, cần xác định chính xác tài nguyên và người chịu trách nhiệm. Tên hiển thị không phải lúc nào cũng đủ để nhận diện duy nhất một đối tượng, đặc biệt khi có nhiều account, project, region hoặc môi trường.

### Thông tin cần đối chiếu

- **Định danh tài nguyên:** resource address trong IaC, ID do provider cấp, tên vật lý, account/project/subscription và region.
- **Chủ sở hữu:** nhóm dịch vụ, owner kỹ thuật, người chịu trách nhiệm nghiệp vụ và đầu mối vận hành.
- **Ngữ cảnh:** development, test, staging hay production; workspace, backend và state đang quản lý tài nguyên.
- **Mục đích:** workload, chức năng, môi trường hoặc quy trình mà tài nguyên phục vụ.
- **Mức độ quan trọng:** criticality, yêu cầu sẵn sàng, phân loại dữ liệu và thời hạn lưu giữ.
- **Quan hệ sử dụng:** consumer, tài nguyên liên quan, lịch chạy định kỳ và kết nối bên ngoài.

Thông tin này có thể được đối chiếu từ tag/label, CMDB, inventory, cloud resource graph, repository IaC, state và hồ sơ vận hành. Không nên chỉ dựa vào một nguồn vì tag có thể thiếu, state có thể cũ và CMDB có thể chưa được cập nhật.

### Dùng tag để hỗ trợ ownership

Một quy ước tag có thể bao gồm:

| Tag | Ví dụ | Mục đích |
|---|---|---|
| `owner_team` | `payments-platform` | Nhóm chịu trách nhiệm |
| `service` | `payments-api` | Dịch vụ sử dụng tài nguyên |
| `environment` | `production` | Môi trường |
| `managed_by` | `terraform` | Cơ chế quản lý chính |
| `cost_center` | `CC-204` | Phân bổ chi phí |
| `data_classification` | `confidential` | Mức phân loại dữ liệu |
| `lifecycle` | `temporary` hoặc `long-lived` | Gợi ý vòng đời |

Tag hỗ trợ tìm kiếm và liên hệ owner nhưng không thay thế xác nhận trực tiếp. Trước khi xóa tài nguyên production hoặc tài nguyên dùng chung, cần owner xác nhận phạm vi và thời điểm thực hiện theo quy trình của tổ chức.

### Khi không tìm thấy owner

Nếu không xác định được owner, không nên tự suy luận rằng tài nguyên đã bỏ quên. Hãy tra cứu inventory, lịch sử thay đổi, tag, cost allocation và các nhóm có khả năng sử dụng; sau đó chuyển cho đầu mối quản lý tài sản hoặc vận hành để xác minh. Với tài nguyên không rõ chủ sở hữu, cần có quy trình xử lý ngoại lệ và phê duyệt rõ ràng trước khi xóa.

## 3. Xác nhận phụ thuộc trước khi xóa

Một tài nguyên có thể được nhiều thành phần sử dụng. Khi xóa một thành phần nền, các consumer có thể mất kết nối hoặc không còn khả năng khởi động.

### Kiểm tra phụ thuộc trong IaC

Trong Terraform, tham chiếu thuộc tính giữa các resource thường tạo phụ thuộc ngầm. Ví dụ, máy chủ tham chiếu subnet ID nên công cụ biết subnet cần tồn tại trước máy chủ.

```hcl
resource "example_network" "main" {
  cidr_block = "10.100.0.0/16"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  cidr_block = "10.100.1.0/24"
}

resource "example_server" "api" {
  subnet_id = example_subnet.app.id
}
```

Trong quá trình tạo, thứ tự là mạng → subnet → máy chủ. Khi xóa, công cụ thường đảo thứ tự phụ thuộc: máy chủ trước, subnet sau, rồi mới đến mạng. Điều này ngăn việc xóa một thành phần nền khi tài nguyên phụ thuộc trực tiếp vẫn còn trong cùng đồ thị.

Một số phụ thuộc không thể hiện qua tham chiếu thuộc tính. Khi có quan hệ thứ tự thực sự trong cấu hình, Terraform có thể dùng `depends_on`. Tuy nhiên, `depends_on` chỉ bổ sung thứ tự cho đồ thị mà công cụ biết; nó không tự phát hiện mọi consumer ở hệ thống khác.

### Kiểm tra phụ thuộc ngoài cấu hình

Ngoài đồ thị IaC, cần tìm các quan hệ có thể không nằm trong cùng repository hoặc state:

- ứng dụng hoặc nhóm khác gọi endpoint, DNS name hay IP của tài nguyên;
- workload kết nối đến database, queue, bucket hoặc file share;
- firewall rule, route, peering, VPN hoặc private endpoint được hệ thống khác dùng;
- backup, snapshot, replication hoặc quy trình khôi phục dựa trên tài nguyên;
- cron job, scheduler, monitoring, alerting hoặc automation tham chiếu tài nguyên;
- hệ thống danh tính, policy hoặc chứng thư được chia sẻ;
- dữ liệu được lưu trong volume, object storage hoặc dịch vụ quản lý.

Nếu phụ thuộc nằm ở state hoặc repository khác, cần phối hợp với owner của phần đó và điều phối các thay đổi theo thứ tự. Không giả định rằng plan của một root module cho thấy toàn bộ tác động trên tổ chức.

## 4. Đánh giá tác động và xác định điều kiện xóa

Trước khi xóa, cần xác định tài nguyên có thể được loại bỏ hoàn toàn hay cần một giai đoạn chuyển tiếp.

### Câu hỏi đánh giá tác động

1. Tài nguyên còn nhận traffic, request, kết nối hoặc tác vụ định kỳ không?
2. Có consumer nào đang dùng ID, hostname, IP, ARN hoặc endpoint của nó không?
3. Có dữ liệu cần export, snapshot, archive hoặc lưu theo yêu cầu không?
4. Tài nguyên có liên quan đến encryption key, certificate, identity hoặc audit log không?
5. Việc xóa có gây mất dữ liệu không thể khôi phục, gián đoạn hoặc thay đổi địa chỉ không?
6. Có quota, retention policy, legal hold hoặc yêu cầu tuân thủ ngăn việc xóa không?
7. Có thể khôi phục tài nguyên với cùng định danh hay phải tạo một định danh mới?

### Phân biệt xóa tài nguyên và xóa dữ liệu

Một số tài nguyên có vòng đời dữ liệu riêng. Xóa máy ảo có thể giữ hoặc xóa boot volume tùy cấu hình; xóa database có thể xóa dữ liệu; xóa bucket có thể yêu cầu làm rỗng hoặc xóa toàn bộ object; xóa encryption key có thể khiến dữ liệu đã mã hóa không thể giải mã.

Vì vậy, phải đọc rõ hành vi của provider và thuộc tính như `delete_on_termination`, `deletion_protection`, `force_destroy`, retention hoặc snapshot policy nếu loại tài nguyên hỗ trợ. Không dựa vào tên thuộc tính chung giữa các provider vì ý nghĩa có thể khác nhau.

## 5. Kiểm tra kế hoạch xóa trong Terraform

Plan giúp xác định những thao tác mà Terraform dự kiến thực hiện. Với một cấu hình cần hủy toàn bộ tài nguyên đang quản lý, có thể tạo bản xem trước bằng:

```shell
terraform plan -destroy
```

Lệnh này lập kế hoạch hủy các tài nguyên được quản lý trong cấu hình/state hiện tại của root module và workspace đang chọn. Nó không có nghĩa là chỉ xóa một tài nguyên. Phải xác nhận đúng backend, workspace, account và phạm vi cấu hình trước khi sử dụng.

Lệnh `terraform destroy` thực hiện quy trình hủy tài nguyên của cấu hình hiện tại sau khi xác nhận theo cơ chế CLI. Đây là thao tác phá hủy; không chạy như một bước kiểm tra thông thường và không dùng trên production nếu chưa có phê duyệt đúng phạm vi.

### Xóa một tài nguyên cụ thể

Nếu mục tiêu là bỏ một resource khỏi hạ tầng đang quản lý, quy trình thông thường là:

1. Xác định resource block và các tham chiếu/consumer liên quan.
2. Cập nhật cấu hình để loại bỏ resource hoặc thay đổi các thành phần phụ thuộc theo thiết kế.
3. Chạy `terraform plan` để xem rõ thao tác destroy, replace hoặc thay đổi liên quan.
4. Review plan và phê duyệt theo mức độ ảnh hưởng.
5. Áp dụng plan đã được chấp thuận.

Không nên dùng `-target` làm quy trình xóa thông thường. Targeting có thể tạo một góc nhìn không đầy đủ về cấu hình và để lại thay đổi chưa được áp dụng ở các tài nguyên liên quan. Chỉ dùng trong tình huống đặc biệt theo hướng dẫn của công cụ và có review tác động.

### Đọc kỹ dấu hiệu destroy và replace

Trong plan, phân biệt:

- **Destroy:** tài nguyên sẽ bị xóa.
- **Replace:** tài nguyên cũ bị hủy và một tài nguyên mới được tạo, thường do thuộc tính không thể cập nhật tại chỗ hoặc do lifecycle rule.
- **Update in-place:** tài nguyên được cập nhật mà không bị thay thế; dù vậy, vẫn có thể gây gián đoạn dịch vụ tùy thuộc tính.

Review cần chú ý cả thay đổi gián tiếp do phụ thuộc, không chỉ resource mà người đề xuất muốn xóa. Nếu plan đề xuất xóa thêm database, network, key hoặc tài nguyên dùng chung ngoài phạm vi dự kiến, phải dừng và tìm nguyên nhân.

## 6. `prevent_destroy` và các lớp bảo vệ xóa

Terraform có lifecycle meta-argument `prevent_destroy` để yêu cầu Terraform báo lỗi nếu plan cần hủy resource trong khi cấu hình đó vẫn khai báo `prevent_destroy = true`.

```hcl
resource "example_database" "production" {
  name = "payments-production"

  lifecycle {
    prevent_destroy = true
  }
}
```

Đây là một guardrail hữu ích cho tài nguyên quan trọng. Tuy nhiên, cần hiểu giới hạn:

- `prevent_destroy` chỉ có tác dụng khi cấu hình resource chứa lifecycle rule đó vẫn còn.
- Nếu xóa hẳn resource block khỏi cấu hình, rule cũng bị loại bỏ và không còn bảo vệ việc hủy do block đã biến mất.
- Nó không ngăn người dùng xóa trực tiếp tài nguyên ngoài Terraform nếu quyền cloud vẫn cho phép.
- Nó không thay thế backup, approval, deletion protection hoặc retention policy ở nền tảng.

Với tài nguyên quan trọng, nên kết hợp nhiều lớp:

- `prevent_destroy` trong mã cho resource được quản lý;
- deletion protection hoặc resource lock của provider/nền tảng;
- quyền IAM/RBAC hạn chế thao tác xóa;
- policy as code kiểm tra thay đổi destroy/replace;
- phê duyệt độc lập trước khi xóa;
- backup, snapshot và quy trình phục hồi đã thử nghiệm.

Guardrail cần có quy trình ngoại lệ được kiểm soát. Nếu cần xóa tài nguyên được bảo vệ, owner phải xác nhận, người có thẩm quyền phê duyệt và thay đổi mã/chính sách cần được review trước khi bỏ lớp bảo vệ.

## 7. Phương án sao lưu và phục hồi

Trước khi xóa, cần xác định rõ thứ gì cần phục hồi và phương án đó đã được kiểm chứng đến đâu. “Có backup” không đồng nghĩa “có thể khôi phục trong thời gian yêu cầu”.

### Những gì có thể cần sao lưu

- dữ liệu database, object storage hoặc file system;
- snapshot volume hoặc image máy;
- cấu hình, schema, policy, certificate và metadata cần để dựng lại dịch vụ;
- state IaC và phiên bản state gần nhất;
- log/audit evidence cần lưu theo chính sách;
- mapping giữa ID cũ, ID mới và các consumer cần cập nhật.

### Xác định yêu cầu phục hồi

Trước khi xóa, cần xác định:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ.
- **Retention:** thời gian cần giữ backup hoặc dữ liệu lưu trữ.
- **Restore procedure:** ai thực hiện, dùng tài khoản nào và các bước kiểm tra sau phục hồi.
- **Recovery dependency:** những mạng, key, role, DNS hoặc dịch vụ nào phải tồn tại để khôi phục.

Backup nên được mã hóa, kiểm soát quyền, đặt thời hạn lưu và kiểm tra khả năng phục hồi định kỳ. Nếu dữ liệu được mã hóa bằng customer-managed key, cần bảo đảm key và policy liên quan còn tồn tại trong suốt thời gian cần lưu giữ dữ liệu.

### Phục hồi không phải lúc nào cũng khôi phục nguyên trạng

Một tài nguyên được tạo lại có thể nhận ID, IP, hostname hoặc endpoint mới. Một snapshot có thể khôi phục dữ liệu nhưng không tự khôi phục DNS, quyền, route, secret hay kết nối đến consumer. Vì vậy, phương án phục hồi phải bao gồm cả dữ liệu và các phụ thuộc cần thiết để dịch vụ hoạt động trở lại.

Không xóa backup hoặc encryption key cùng lúc với tài nguyên chính nếu vẫn còn nghĩa vụ lưu giữ hoặc khả năng cần khôi phục.

## 8. Phân biệt xóa tài nguyên với bỏ quản lý khỏi state

Trong Terraform, xóa một resource khỏi state và xóa đối tượng thật trên nền tảng là hai hành động khác nhau.

### Xóa liên kết khỏi state

Lệnh:

```shell
terraform state rm example_server.legacy
```

`terraform state rm` loại bỏ địa chỉ khỏi state nhưng không xóa tài nguyên thật. Sau thao tác này, Terraform không còn quản lý đối tượng qua địa chỉ đó. Nếu resource block vẫn còn trong cấu hình, lần plan tiếp theo có thể đề xuất tạo một tài nguyên mới vì state không còn ghi nhận đối tượng cũ.

Chỉ dùng thao tác này khi có chủ đích chuyển quyền quản lý sang hệ thống khác hoặc xử lý state theo quy trình đặc biệt. Cần xác định owner mới và cách tiếp tục quản lý tài nguyên đã bị bỏ khỏi state.

### Dùng `removed` block khi muốn ngừng quản lý mà giữ tài nguyên

Ở các phiên bản Terraform hỗ trợ `removed` block (Terraform 1.7 trở lên), có thể khai báo việc bỏ resource khỏi state mà không hủy đối tượng thật:

```hcl
removed {
  from = example_server.legacy

  lifecycle {
    destroy = false
  }
}
```

`destroy = false` thể hiện ý định giữ tài nguyên trên nền tảng và chỉ bỏ nó khỏi state của cấu hình này. Trước khi làm vậy, cần xác định ai sẽ quản lý tiếp, tránh để tài nguyên trở thành orphan không có owner hoặc không còn được vá lỗi.

### Không nhầm bỏ quản lý với decommission

Nếu mục tiêu là ngừng sử dụng và xóa hạ tầng, chỉ bỏ state sẽ không hoàn thành công việc. Nếu mục tiêu là chuyển tài nguyên sang một công cụ hoặc nhóm khác, xóa tài nguyên thật lại có thể gây gián đoạn. Hãy xác định rõ kết quả mong muốn trước khi chọn thao tác.

## 9. Quy trình decommission có kiểm soát

Một quy trình tham khảo gồm các giai đoạn sau:

```mermaid
flowchart TD
    A[Yêu cầu decommission] --> B[Định danh tài nguyên và owner]
    B --> C[Kiểm tra consumer và phụ thuộc]
    C --> D[Đánh giá dữ liệu, retention và tác động]
    D --> E[Backup và xác minh khả năng restore]
    E --> F[Tạo plan và review destroy/replace]
    F --> G{Owner và người có thẩm quyền phê duyệt?}
    G -- Không --> H[Dừng hoặc bổ sung thông tin]
    G -- Có --> I[Thực hiện trong change window]
    I --> J[Xác minh tài nguyên, dữ liệu và state]
    J --> K[Cập nhật inventory, owner và hồ sơ vận hành]
    K --> L[Đóng yêu cầu decommission]
```

### Các bước cụ thể

1. **Tiếp nhận yêu cầu:** ghi mục đích, lý do, tài nguyên dự kiến và thời điểm mong muốn.
2. **Xác minh owner:** đối chiếu tag, inventory, repository và người chịu trách nhiệm.
3. **Lập bản đồ phụ thuộc:** xem đồ thị IaC, các root module/state khác, consumer, DNS, network và lịch chạy.
4. **Đánh giá dữ liệu:** xác định dữ liệu cần export, backup, retention hoặc xóa an toàn.
5. **Xây dựng recovery plan:** ghi rõ RPO/RTO, người thực hiện, điều kiện kích hoạt và cách xác minh phục hồi.
6. **Tạo plan:** dùng đúng backend, workspace, account và commit; kiểm tra toàn bộ destroy/replace ngoài dự kiến.
7. **Review và phê duyệt:** owner và người có thẩm quyền xác nhận phạm vi, thời điểm và tác động.
8. **Thực hiện:** chạy qua pipeline hoặc danh tính có quyền tối thiểu trong change window phù hợp.
9. **Xác minh:** kiểm tra tài nguyên đã xóa hoặc được giữ theo ý định, consumer hoạt động, state đúng và không còn dependency bị hỏng.
10. **Đóng hồ sơ:** cập nhật inventory/CMDB, tag, tài liệu, chi phí, cảnh báo và quyền truy cập liên quan.

## 10. Tích hợp vào CI/CD

Pipeline decommission cần có nhiều kiểm soát hơn một pipeline triển khai thông thường vì thao tác xóa có thể không thể đảo ngược.

Các kiểm soát có thể gồm:

- chỉ chạy từ nhánh, commit và môi trường được phép;
- xác minh owner và metadata của tài nguyên;
- yêu cầu input xác nhận rõ environment, workspace và phạm vi;
- tạo plan artifact và hiển thị toàn bộ thao tác destroy/replace;
- chặn nếu plan vượt phạm vi yêu cầu hoặc chứa tài nguyên được bảo vệ;
- yêu cầu phê duyệt độc lập cho production, dữ liệu hoặc tài nguyên dùng chung;
- giới hạn concurrency trên state và sử dụng danh tính triển khai riêng;
- kiểm tra backup và điều kiện phục hồi trước bước apply;
- lưu log, người phê duyệt, plan, commit và kết quả.

Một bước xác nhận thủ công như nhập tên môi trường có thể giúp tránh nhầm lẫn, nhưng không thay thế kiểm tra backend, account, workspace và resource ID. Pipeline cần xác minh ngữ cảnh từ cấu hình thực thi thay vì chỉ tin vào chuỗi do người dùng nhập.

### Kiểm tra plan trước khi apply

Người review cần xác nhận:

- plan đang nhắm đúng môi trường và state;
- tài nguyên bị xóa đúng với danh sách đã phê duyệt;
- thứ tự hủy phù hợp với phụ thuộc;
- không xóa tài nguyên chia sẻ hoặc tài nguyên nền còn consumer;
- dữ liệu và backup đáp ứng yêu cầu lưu giữ;
- các lớp deletion protection được xử lý theo phê duyệt;
- phương án phục hồi có thể thực hiện trong RTO/RPO yêu cầu.

Nếu plan thay đổi sau khi review, cần review lại. Không áp dụng một plan khác với nội dung owner và người phê duyệt đã xác nhận.

## 11. Xác minh sau khi xóa

Sau khi apply hoàn tất, cần kiểm tra cả trạng thái trên nền tảng và trạng thái quản lý trong IaC.

### Xác minh tài nguyên

- Tài nguyên đã được xóa đúng account/project/region chưa?
- Tài nguyên được giữ lại có đúng theo yêu cầu không, ví dụ snapshot hoặc backup?
- Có tài nguyên phụ thuộc nào còn sót hoặc bị lỗi không?
- DNS, route, firewall rule, identity binding và endpoint liên quan đã được cập nhật chưa?
- Dịch vụ còn lại có hoạt động và có cảnh báo bất thường không?

### Xác minh state và inventory

- Resource address đã được loại bỏ khỏi state nếu mục tiêu là xóa hoàn toàn chưa?
- Có tài nguyên thật nào vẫn tồn tại nhưng không còn owner hoặc không được quản lý không?
- State có được ghi thành công và không có lock bất thường không?
- Inventory/CMDB, tag, tài liệu và cost allocation đã được cập nhật chưa?
- Backup, snapshot và log còn thời hạn lưu giữ được bảo vệ đúng không?

Không nên coi lệnh apply trả về thành công là bằng chứng duy nhất rằng decommission hoàn tất. Cần kiểm tra trạng thái thực tế và các consumer liên quan.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Xóa theo tên mà không xác minh ID và môi trường | Có thể xóa nhầm tài nguyên cùng tên ở account khác | Đối chiếu resource ID, account, region, workspace và state |
| Không hỏi owner hoặc consumer | Dịch vụ khác có thể mất kết nối | Xác nhận ownership và dependency cả trong lẫn ngoài IaC |
| Chỉ xem đồ thị trong một root module | Bỏ sót phụ thuộc ở repository, state hoặc hệ thống khác | Kiểm tra inventory, network, DNS, consumer và workflow liên quan |
| Dùng `terraform destroy` cho một resource riêng lẻ | Có thể lập kế hoạch hủy toàn bộ tài nguyên trong cấu hình hiện tại | Loại bỏ resource có chủ đích và review plan phù hợp |
| Dùng `terraform state rm` để xóa hạ tầng | Tài nguyên thật vẫn tồn tại nhưng Terraform ngừng quản lý | Phân biệt xóa đối tượng với bỏ liên kết state |
| Dựa duy nhất vào `prevent_destroy` | Bỏ rule khỏi cấu hình có thể làm mất guardrail | Kết hợp deletion protection nền tảng, IAM, policy và approval |
| Xóa database trước khi backup/kiểm tra restore | Mất dữ liệu hoặc không đáp ứng RTO/RPO | Xác minh backup, retention và restore trước khi xóa |
| Xóa encryption key cùng dữ liệu lưu trữ | Có thể khiến backup không thể giải mã | Giữ key theo thời hạn lưu dữ liệu và kiểm soát vòng đời riêng |
| Không xác minh sau apply | Tài nguyên mồ côi, consumer lỗi hoặc state không đồng bộ | Kiểm tra cloud, state, dịch vụ và inventory trước khi đóng yêu cầu |

## 13. Quy trình thực hành đề xuất

Khi cần xóa một tài nguyên do IaC quản lý, hãy thực hiện theo trình tự:

1. Xác minh resource ID, owner, môi trường, account, region và state.
2. Tìm consumer và phụ thuộc trong cấu hình, repository, inventory và hệ thống vận hành.
3. Đánh giá tác động, dữ liệu, retention, deletion protection và yêu cầu tuân thủ.
4. Sao lưu dữ liệu/state cần thiết và xác minh khả năng restore.
5. Cập nhật mã theo mục tiêu xóa hoặc chuyển giao quản lý.
6. Tạo plan, rà soát toàn bộ destroy/replace và thứ tự phụ thuộc.
7. Yêu cầu owner và người có thẩm quyền phê duyệt đúng plan.
8. Apply qua pipeline có danh tính tối thiểu và concurrency control.
9. Xác minh tài nguyên, consumer, state, backup và inventory sau thay đổi.
10. Đóng hồ sơ decommission khi các điều kiện hoàn tất.

## 14. Tự kiểm tra

Giả sử nhóm muốn xóa một database production cũ và subnet chỉ phục vụ database đó. Hãy trả lời:

- Ai là owner của database, subnet và các ứng dụng có thể kết nối đến chúng?
- Có consumer, backup job, replica, DNS record hoặc dashboard nào còn tham chiếu không?
- Dữ liệu cần export hoặc lưu giữ trong bao lâu? Backup đã được thử restore chưa?
- Encryption key, snapshot và log có cần giữ lại sau khi database bị xóa không?
- Plan có đề xuất xóa thêm tài nguyên nào ngoài phạm vi đã phê duyệt không?
- Thứ tự xóa database, subnet và các tài nguyên phụ thuộc nên diễn ra thế nào?
- Nếu phát hiện mất dữ liệu hoặc consumer bị gián đoạn, ai kích hoạt phương án phục hồi và mục tiêu RTO/RPO là gì?
- Sau khi xóa, làm thế nào xác minh state, inventory và chi phí đã phản ánh đúng?

Chỉ khi ownership, phụ thuộc, dữ liệu, phê duyệt và phương án phục hồi đều rõ ràng, việc xóa tài nguyên mới có thể được thực hiện có trách nhiệm. IaC cung cấp kế hoạch và thứ tự thao tác; nhóm vận hành chịu trách nhiệm xác nhận phạm vi và bảo đảm dịch vụ còn lại hoạt động đúng sau decommission.
