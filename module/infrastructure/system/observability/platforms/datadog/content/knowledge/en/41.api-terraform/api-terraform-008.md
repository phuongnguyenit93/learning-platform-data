# Import tài nguyên có sẵn và xử lý configuration drift

Một monitor đã được tạo trên UI, dashboard đang có người dùng và SLO đang tham chiếu monitor đó. Đưa chúng vào Terraform không nên bắt đầu bằng việc tạo các đối tượng mới cùng tên. Cần tiếp nhận đúng đối tượng, giữ định danh và xác định cấu hình nào sẽ được quản lý từ đây.

Sau khi import, công việc chưa kết thúc. Nếu HCL khác cấu hình đang chạy, lần apply tiếp theo có thể sửa query, đổi ngưỡng hoặc thay một danh sách processors. Xử lý configuration drift vì vậy bao gồm hiểu sự khác biệt, tìm nguồn thay đổi và quyết định cách đồng bộ có chủ đích.

Bài dùng monitor giả lập của `checkout-api` trong `lab`. Các ID, query và lệnh đều là minh họa cho môi trường thử; không được chạy trên tài nguyên thật chỉ vì chúng xuất hiện trong bài.

## 1. Nhìn rõ ba đối tượng đang được so sánh

| Đối tượng | Nội dung | Vai trò trong quản lý |
| --- | --- | --- |
| Cấu hình Terraform | HCL mô tả trạng thái mong muốn | Quyết định những thuộc tính cần được quản lý |
| Terraform state | Ánh xạ resource address với đối tượng từ xa và trạng thái được lưu | Giúp Terraform biết đang làm việc với đối tượng nào |
| Đối tượng tại Datadog | Monitor/dashboard/SLO/log configuration thực tế | Cấu hình có hiệu lực ở nền tảng |

Import thiết lập liên hệ giữa tài nguyên đã tồn tại và resource address được quản lý. Nó không tự giải thích lý do của mọi thuộc tính hay quyết định những thay đổi sau đó nên được chấp nhận.

Terraform hỗ trợ tiếp nhận tài nguyên có sẵn vào workspace; quy trình import cần định danh phù hợp và địa chỉ đích trong state. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

```mermaid
flowchart LR
    A["Đối tượng Datadog đã có ID"] -->|"Import"| B["Resource address trong state"]
    C["Cấu hình HCL mong muốn"] --> D["Plan: đọc hiện trạng và so sánh"]
    B --> D
    A --> D
    D --> E["Quyết định xử lý khác biệt"]
    E --> F["Cấu hình và hành vi được xác minh"]
```

### Import thành công chưa có nghĩa cấu hình đã khớp

Giả sử monitor đang có ngưỡng 10%, nhưng resource HCL viết ngưỡng 5%. Import có thể gắn đúng ID vào state, còn normal plan tiếp theo sẽ cho thấy thay đổi theo cấu hình mong muốn. Nếu apply mà chưa đọc plan, thao tác tiếp nhận đã bị trộn với một thay đổi chức năng.

Mục tiêu của lần tiếp nhận đầu nên được ghi rõ: chỉ đưa tài nguyên hiện có vào quản lý, hay đồng thời sửa một phần cấu hình. Với tài nguyên quan trọng, tách hai mục tiêu giúp người kiểm tra hiểu từng tác động.

## 2. Kiểm kê trước khi đụng vào state

### 2.1. Xác nhận nơi quản lý

Cần xác nhận đúng repository/root module, backend, workspace, organization/site và provider configuration. Resource address giống nhau trong hai state khác nhau không có nghĩa chúng quản lý cùng một organization.

Ghi một hồ sơ tiếp nhận không chứa secret:

```text
Tài nguyên: monitor tỷ lệ lỗi checkout trong lab
Datadog organization/site: đã xác nhận
Định danh từ xa: monitor ID lấy từ đối tượng thực
Địa chỉ Terraform dự kiến: datadog_monitor.checkout_errors
Backend/workspace: nơi sẽ chịu trách nhiệm quản lý
Provider/Terraform version: phiên bản đã chọn và kiểm nghiệm
Owner hiện tại và owner sau chuyển giao:
Các consumer phụ thuộc: SLO, dashboard, composite monitor hoặc runbook
Nguồn ghi khác: UI, API script, job hoặc workspace khác
Mục tiêu lần tiếp nhận: giữ hành vi hiện tại hay có thay đổi được mô tả riêng
```

Không import một đối tượng đang được state khác quản lý mà chưa chuyển giao ownership. Hai nguồn quản lý có thể liên tục ghi đè cùng một đối tượng dù mỗi nguồn đều báo thao tác thành công.

### 2.2. Đọc cấu hình và các consumer

Đọc query, ngưỡng, grouping, missing-data behavior và thông báo của monitor. Với dashboard, đọc widget/variables; với SLO, xác nhận loại SLI và nguồn; với log configuration, đọc filters, processors và các danh sách thứ tự liên quan.

Giữ ID trong hồ sơ. Cùng tên không đủ để phân biệt monitor được clone hoặc dashboard đã tạo lại. Kiểm tra các consumer đang tham chiếu ID trước khi xem một thao tác replace là thay đổi vô hại.

### 2.3. Bảo vệ state và artifacts

State và plan có thể chứa thông tin tài nguyên, metadata hoặc giá trị nhạy cảm. Đánh dấu một giá trị `sensitive` không đồng nghĩa mọi bản lưu state/plan không còn chứa nó. Áp dụng quyền truy cập và cơ chế lưu phù hợp thay vì đưa artifacts vào nơi chia sẻ rộng. [Manage sensitive data in Terraform](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Các lệnh đọc state hoặc JSON plan cũng có thể xuất nhiều nội dung. Chỉ chia sẻ phần diff cần điều tra, đã kiểm tra dữ liệu, cùng resource ID và phiên bản định nghĩa.

## 3. Chọn đúng import ID và resource address

Import ID do provider/resource quy định. Không dùng chung một quy tắc cho mọi tài nguyên Datadog.

| Resource | Loại định danh cần đối chiếu | Điều dễ nhầm |
| --- | --- | --- |
| `datadog_monitor` | Monitor ID | Tên monitor không phải ID |
| `datadog_dashboard` | Dashboard ID dạng chuỗi | Copy tiêu đề hoặc toàn bộ URL vào chỗ ID |
| `datadog_service_level_objective` | SLO string ID | Lấy ID của monitor nguồn thay cho ID SLO |
| `datadog_logs_index` | Index name theo import format của resource | Suy từ format của monitor sang index |

Kiểm tra mục Import của tài liệu đúng phiên bản: [Monitor](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/monitor.md), [Dashboard](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/dashboard.md), [Service Level Objective](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/service_level_objective.md), [Logs Index](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_index.md).

### 3.1. Địa chỉ đích phải khớp cấu trúc cấu hình

Ví dụ root resource:

```text
datadog_monitor.checkout_errors
```

Nếu resource nằm trong module hoặc dùng `for_each`, địa chỉ phải có module path/instance key tương ứng. Ví dụ về hình thức địa chỉ:

```text
module.checkout.datadog_monitor.errors["lab"]
```

Địa chỉ chỉ hợp lệ khi cấu trúc module/resource/key đó thực sự tồn tại. Với lệnh CLI, dấu ngoặc và dấu nháy còn phải được truyền nguyên vẹn theo shell đang dùng. Import block giúp biểu diễn địa chỉ trong HCL rõ hơn; nó không thay việc xác nhận đúng instance.

### 3.2. Xác minh đã được quản lý hay chưa

Trong workspace đúng, các lệnh kiểm tra state có thể gồm:

```text
terraform state list
terraform state show datadog_monitor.checkout_errors
```

Không suy từ việc địa chỉ chưa có trong state này rằng đối tượng chưa được ai quản lý. Đối chiếu inventory và owner của các pipeline/repository liên quan trước khi tạo liên hệ mới.

## 4. Quy trình import bằng cấu hình có thể xem trước

### 4.1. Chuẩn bị resource dựa trên hiện trạng

Resource dưới đây chỉ minh họa một monitor lab có cấu hình đã được giả định biết rõ. Khi tiếp nhận tài nguyên khác, phải giữ đầy đủ các thuộc tính cần quản lý từ cấu hình hiện tại, không lấy giá trị mẫu ghi đè tài nguyên.

```hcl
resource "datadog_monitor" "checkout_errors" {
  name    = "[lab] checkout error rate"
  type    = "query alert"
  message = "Lab: kiểm tra tỷ lệ lỗi checkout-api."

  query = "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:lab} > 0.05"

  monitor_thresholds {
    critical = 0.05
  }

  tags = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

Metric trong ví dụ có giá trị 0–1, nên `0.05` tương ứng 5%. Một monitor thật có thể dùng đơn vị và query hoàn toàn khác. Các field khác như routing, evaluation hoặc missing-data cần được đối chiếu riêng khi viết cấu hình tiếp nhận.

### 4.2. Khai báo ánh xạ import

```hcl
import {
  to = datadog_monitor.checkout_errors
  id = "123456789"
}
```

ID trên là ví dụ. Thay bằng ID đã xác nhận thuộc đúng organization và monitor lab cần tiếp nhận. Destination resource cần khớp địa chỉ `to`. [Import resources overview](https://developer.hashicorp.com/terraform/language/import).

### 4.3. Đọc plan trước khi áp dụng import

Trong dự án đã có provider, backend và credential đúng:

```text
terraform init
terraform validate
terraform plan -out=import.tfplan
```

Kiểm tra plan có import đúng một đối tượng dự kiến không và có kèm update, create, destroy hoặc replace nào không. Mục tiêu giữ hiện trạng phải được đánh giá theo toàn bộ plan, không chỉ dòng “to import”.

Nếu plan đề xuất đổi message, query hoặc xóa tags ngoài ý muốn, sửa HCL cho khớp hiện trạng hoặc mô tả thay đổi đó thành công việc riêng. Đừng apply rồi hứa sẽ sửa lại sau khi đã biết nó làm khác hành vi đang vận hành.

Khi quy trình cho phép áp dụng plan đã kiểm tra trong môi trường thử:

```text
terraform apply import.tfplan
```

Lệnh này áp dụng nội dung plan, vì vậy có thể bao gồm các thay đổi tài nguyên khác nếu chúng nằm trong plan. Không coi mọi apply có import block là thao tác chỉ ghi state.

### 4.4. Đọc lại sau import

Xác nhận resource address ánh xạ đúng ID. Chạy normal plan và kiểm tra các khác biệt còn lại; đối chiếu cấu hình monitor tại Datadog cùng hành vi quan sát cần giữ.

Import xong mà plan muốn tạo một monitor mới, xóa tài nguyên hoặc thay nhiều field chưa hiểu thì chưa đạt mục tiêu tiếp nhận. Ghi rõ phần đã import và phần cấu hình còn cần xử lý, thay vì đánh dấu hoàn tất toàn bộ.

## 5. Khi chưa có HCL: sinh cấu hình để làm điểm bắt đầu

Terraform có khả năng sinh HCL cho các resource được khai báo trong import blocks nhưng chưa có cấu hình resource tương ứng. Cấu hình sinh ra là template cần được kiểm tra, điều chỉnh và tổ chức lại; không phải đặc tả nghiệp vụ đã được xác nhận. [Generating configuration](https://developer.hashicorp.com/terraform/language/import/generating-configuration).

Đây là nhánh thay thế cho cách tự viết resource ở phần trước. Không đồng thời giữ hai resource definitions cùng địa chỉ.

### 5.1. Chuẩn bị import block và provider

Khai báo import tới địa chỉ muốn quản lý, dùng ID thật của tài nguyên thử. Cấu hình provider phải chọn đúng site/organization và credential có khả năng đọc tài nguyên. Chọn phiên bản Terraform/provider hỗ trợ workflow đang dùng.

Sau đó chạy lệnh minh họa trong dự án thử:

```text
terraform plan -generate-config-out=generated.checkout.tf
```

Đường output phải là file mới, chưa tồn tại. Nếu resource đã có cấu hình, không trông chờ flag này ghi đè nó. Tài liệu cũng nêu khả năng gặp các arguments xung đột do schema phức tạp; cần sửa cấu hình sinh ra rồi plan lại. [Generating configuration workflow](https://developer.hashicorp.com/terraform/language/import/generating-configuration).

### 5.2. Đọc cấu hình sinh ra theo nhóm thuộc tính

Với monitor, rà soát query, thresholds, grouping, message/routing và các giá trị evaluation. Với dashboard, rà soát widgets, variables và links. Với logs, chú ý lists và order chứ không chỉ filter.

Không xóa mọi field có vẻ là default để HCL ngắn hơn. Bỏ một field có thể khiến provider áp dụng default khác ở lần cập nhật sau. Ngược lại, không giữ một giá trị không có ý nghĩa chỉ vì công cụ đã xuất nó. Quyết định dựa trên schema và cấu hình thực tế cần được quản lý.

Thay literal IDs bằng references khi các resource liên quan thực sự được quản lý trong cùng cấu hình hoặc có cách lấy ID phù hợp. Giữ các phụ thuộc tới đối tượng nằm ngoài phạm vi trong inventory, không tạo bản sao của chúng chỉ để mọi thứ có resource trong HCL.

### 5.3. Kiểm tra plan sau khi chỉnh HCL

Plan phải thể hiện đúng mục tiêu tiếp nhận. Nếu muốn giữ nguyên hành vi, giải thích những khác biệt còn lại trước khi apply. Nếu có thay đổi chức năng cần làm cùng lúc, ghi rõ tác động và phép xác minh; đừng gọi toàn bộ kế hoạch đó là “chỉ import”.

Sau khi hoàn tất import, tổ chức code và hồ sơ theo quy ước của dự án. Có thể giữ bằng chứng import trong lịch sử quản lý; không để những import blocks cũ mâu thuẫn với địa chỉ resource sau khi refactor.

## 6. CLI import: hiểu tác động lên state

CLI cung cấp hình thức `terraform import ADDRESS ID`: tìm đối tượng bằng ID và gắn vào state tại address chỉ định. Format ID phụ thuộc resource. [terraform import command](https://developer.hashicorp.com/terraform/cli/commands/import).

Ví dụ cho monitor lab có resource block đã chuẩn bị:

```text
terraform import datadog_monitor.checkout_errors 123456789
```

Lệnh không thay cho việc soạn HCL mong muốn. Sau khi import, normal plan vẫn có thể đề xuất cập nhật đối tượng theo resource block đang viết.

### 6.1. Chọn một workflow và đọc trạng thái sau thao tác

Import block cho phép đưa ánh xạ tiếp nhận vào cấu hình và xem plan cùng những thay đổi khác. CLI import hữu ích trong workflow cần thao tác ánh xạ trực tiếp. Đừng chạy cả hai đường nối tiếp chỉ vì một đường đã báo lỗi mà chưa hiểu state hiện tại.

Nếu CLI import lỗi hoặc bị gián đoạn, kiểm tra resource address đã có trong state chưa, ID nào đang được gắn và cấu hình hiện tại của đối tượng. Không tự xóa state rồi nhập lại hàng loạt để làm lại từ đầu.

### 6.2. Tránh sửa trực tiếp file state

Dùng các khả năng quản lý state được hỗ trợ và quy trình backup/versioning của backend. State có metadata và liên hệ nội bộ; sửa text bằng tay không phải cách thường quy để làm một plan trở nên trống.

Khi lỗi khóa state, xác định lượt chạy nào đang giữ khóa và backend có hỗ trợ locking ra sao. Locking giúp ngăn nhiều lượt ghi cùng state; không nên tắt nó để vượt một lượt chạy còn hoạt động. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

Khóa của workspace này cũng không điều phối được người đang sửa tài nguyên bằng UI hoặc state khác. Ownership từ phần kiểm kê vẫn cần thiết.

## 7. Phát hiện drift và đọc đúng chiều thay đổi

Drift xuất hiện khi đối tượng được sửa ngoài luồng cấu hình đã quản lý, làm hiện trạng không còn khớp các thông tin Terraform dùng để lập kế hoạch. Khi có khác biệt, phải quyết định chấp nhận thay đổi thực tế hay đưa đối tượng về cấu hình mong muốn. [Manage resource drift](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift).

### 7.1. Ví dụ ngưỡng monitor thay đổi trên UI

Giả sử sau lần triển khai:

| Nơi | Giá trị ngưỡng |
| --- | --- |
| HCL được quản lý | 0.05 |
| State từ lần thành công trước | 0.05 |
| Monitor tại Datadog sau sửa UI | 0.10 |

Một normal plan sau khi đọc hiện trạng có thể đề xuất cập nhật từ giá trị hiện tại `0.10` về giá trị HCL `0.05`. Đoạn dưới chỉ minh họa chiều của diff, không phải output đầy đủ:

```text
~ query = "... > 0.10" -> "... > 0.05"
~ monitor_thresholds {
    ~ critical = "0.10" -> "0.05"
  }
```

Không đọc nhầm bên trái thành cấu hình muốn áp và bên phải thành giá trị vừa bị ai sửa. Cần phân biệt thông báo về thay đổi ngoài Terraform với phần hành động Terraform dự kiến thực hiện.

Trong ví dụ, nếu ngưỡng 10% là quyết định khẩn cấp hợp lệ, apply normal plan có thể hoàn nguyên quyết định đó. Nếu 10% là sai, kế hoạch đưa về 5% có thể phù hợp nhưng vẫn cần kiểm tra query, đơn vị, routing và nguồn sửa để thay đổi sai không lặp lại.

### 7.2. Plan có diff chưa đủ để gọi mọi khác biệt là drift

Diff còn có thể đến từ HCL vừa sửa, biến đầu vào khác, workspace/provider khác, default hoặc schema của provider thay đổi. Trước khi kết luận, so sánh commit, variables, provider version và credential/organization của lần chạy.

Nếu một plan đột ngột muốn thay nhiều monitors ở service khác nhau, hãy kiểm tra cấu hình chung và môi trường chạy. Không khắc phục bằng cách mở một PR lớn áp mọi khác biệt về trạng thái code mà chưa biết vì sao chúng xuất hiện.

### 7.3. Tìm nguồn thay đổi

Dùng Audit Trail, lịch sử CI/CD và trao đổi với owner tài nguyên để tìm actor, thời điểm, fields trước/sau và mục đích. Một service account trong audit cần nối tiếp với job/commit; chỉ tên actor chưa cho biết vì sao cấu hình đổi.

Với monitor, phân biệt thay query/ngưỡng với thay notification. Với SLO, phân biệt target với nguồn SLI. Với logs, kiểm tra cả phạm vi event và order dùng chung. Bằng chứng giúp chọn hành động, không chỉ giúp đếm số field bị drift.

## 8. Refresh-only đồng bộ state, không sửa HCL thay bạn

`terraform plan -refresh-only` cho phép xem những thay đổi sẽ được ghi nhận vào state từ hiện trạng. Áp dụng refresh-only cập nhật state/outputs theo đối tượng từ xa, không sửa các remote objects cho khớp HCL. [Manage resource drift — refresh-only](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift).

Workflow minh họa có bước xem trước:

```text
terraform plan -refresh-only -out=refresh.tfplan
```

Sau khi kiểm tra đúng những thay đổi state dự kiến, nếu quy trình của môi trường thử cho phép ghi state:

```text
terraform apply refresh.tfplan
```

Đừng chạy bước apply như một thói quen để “hết cảnh báo drift”. Đây là thay đổi bản ghi được quản lý, nên cần biết nó ghi nhận điều gì.

### 8.1. Điều gì xảy ra với ngưỡng 0.10?

Sau refresh-only, state có thể ghi hiện trạng 0.10, nhưng HCL vẫn là 0.05. Một normal plan sau đó vẫn có thể đề xuất đưa monitor về 0.05. Chỉ refresh state chưa chấp nhận thay đổi ở tầng cấu hình mong muốn.

Nếu quyết định giữ 0.10, cập nhật HCL/biến nguồn tương ứng rồi normal plan để kiểm tra trạng thái cuối. Nếu quyết định về 0.05, dùng kế hoạch cập nhật đã được đọc và kiểm chứng hành vi sau thao tác.

### 8.2. Tránh nhầm với lệnh refresh cũ

`terraform refresh` đã bị deprecate; tài liệu mô tả nó tương đương apply refresh-only với auto-approve, tức không có bước đọc kế hoạch trước theo cách người dùng có thể tưởng. Dùng workflow plan/apply refresh-only khi cần kiểm tra thay đổi state. [terraform refresh command](https://developer.hashicorp.com/terraform/cli/commands/refresh).

Không dùng `-refresh=false` để làm khác biệt biến mất rồi coi môi trường đã đồng bộ. Nó thay cách đọc hiện trạng, không sửa nguồn thay đổi hay định nghĩa cần quản lý.

## 9. Chọn một cách giải quyết có owner rõ ràng

| Quyết định | Thao tác ở nguồn quản lý | Bằng chứng kết thúc |
| --- | --- | --- |
| Giữ thay đổi ngoài Terraform | Cập nhật HCL/variables đúng giá trị được chấp nhận | Normal plan phù hợp và hành vi được xác minh |
| Hoàn nguyên thay đổi ngoài ý muốn | Giữ/sửa HCL mong muốn, áp kế hoạch cập nhật đã đọc | Đối tượng trở về đúng cấu hình và nguồn ghi sai được xử lý |
| Chuyển ownership một phần thuộc tính | Ghi quy ước owner và cấu hình cơ chế bỏ qua có giới hạn nếu phù hợp | Biết field nào không được Terraform đồng bộ, có kiểm tra riêng |
| Chuyển đối tượng sang nguồn quản lý khác | Thực hiện quy trình chuyển giao state/config có kiểm chứng | Chỉ một nguồn còn chịu trách nhiệm ghi |

Khi vừa có thay đổi code có chủ đích vừa có drift, tách chúng trong báo cáo và plan review. Người xem cần biết hành động nào triển khai yêu cầu mới, hành động nào xử lý khác biệt đã phát sinh.

Không kết thúc ở một lần plan trống nếu monitoring đang sai. Query hợp lệ nhưng không có dữ liệu, recipient sai hoặc exclusion quá rộng vẫn có thể tồn tại ổn định trong cả code và hiện trạng.

## 10. Dùng lifecycle theo trách nhiệm quản lý thực sự

### 10.1. ignore_changes không phải cách sửa mọi drift

`ignore_changes` cho phép bỏ qua các thuộc tính được chỉ định khi lập kế hoạch update; các thuộc tính đó vẫn được xét khi tạo resource. Nó phù hợp khi có chủ ý chia sẻ ownership với một hệ thống khác, không phải để che khác biệt chưa hiểu. [Lifecycle — ignore_changes](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle/#ignore_changes).

Trích đoạn ví dụ bên trong một resource có field `tags`:

```hcl
lifecycle {
  ignore_changes = [tags]
}
```

Với monitor, bỏ qua cả `tags` có thể bỏ luôn những thay đổi `service`, `env` hoặc owner mà bạn vẫn muốn kiểm soát. Trước khi dùng, ghi rõ nhóm nào quản lý tags, phạm vi được phép đổi và cách kiểm tra ngoài Terraform.

Không bỏ qua query/ngưỡng hoặc toàn bộ widgets chỉ để plan ngắn hơn sau import. Nếu những field đó là mục tiêu quản lý, ignore làm giảm khả năng phát hiện thay đổi quan trọng.

Tùy chọn `ignore_changes = all` không phải chế độ chỉ đọc: Terraform vẫn có thể tạo và xóa resource, dù không đề xuất update các thuộc tính theo cơ chế đó. [Lifecycle reference](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle/).

### 10.2. prevent_destroy có phạm vi rõ ràng

`prevent_destroy = true` làm Terraform từ chối kế hoạch destroy khi quy tắc còn trong cấu hình. Nó không bảo vệ khỏi xóa resource block và cũng không chặn một người có quyền xóa trực tiếp ở Datadog. [Lifecycle — prevent_destroy](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle/#prevent_destroy).

Đây là một hỗ trợ trong quy trình, không thay ownership, quyền nền tảng và kiểm tra dependency. Một monitor có SLO tham chiếu vẫn cần kế hoạch chuyển đổi đúng nếu muốn thay đối tượng.

## 11. Refactor địa chỉ khác với import lại đối tượng

Khi muốn đổi tên resource address hoặc chuyển resource vào module trong cùng quá trình quản lý, cần giữ ánh xạ với đối tượng đang có. Không import thêm bản thứ hai cùng ID để giải quyết một lần đổi tên code.

Terraform hỗ trợ `moved` blocks để thể hiện chuyển địa chỉ mà không coi đó mặc định là xóa đối tượng cũ và tạo mới. [Refactor modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring).

Ví dụ đổi tên địa chỉ:

```hcl
moved {
  from = datadog_monitor.checkout_errors
  to   = datadog_monitor.checkout_error_rate
}
```

Resource block đích cần được đổi sang `checkout_error_rate`; những references liên quan và import block còn lưu cũng cần được đối chiếu. Sau đó plan để xác nhận ID được giữ và không có thay đổi chức năng ngoài mục tiêu refactor.

Ví dụ này không phải thủ tục tự động chuyển giữa hai backend/state độc lập. Chuyển ownership giữa workspaces cần một kế hoạch phối hợp riêng để không có hai nguồn cùng quản lý hoặc một khoảng trống không rõ owner.

### 11.1. state rm không làm tài nguyên biến mất

`terraform state rm` gỡ liên hệ trong state mà không xóa đối tượng từ xa. Nếu resource vẫn còn trong HCL, plan sau có thể muốn tạo đối tượng mới cho địa chỉ vừa bị quên, dẫn tới trùng hoặc xung đột. Tài liệu cũng mô tả `removed` blocks như cách biểu diễn việc gỡ quản lý trong workflow có plan. [terraform state rm](https://developer.hashicorp.com/terraform/cli/commands/state/rm).

Không dùng việc xóa liên hệ làm cách thông thường để hết drift. Khi chuyển giao, cần quyết định rõ ai giữ đối tượng, cập nhật code/state theo workflow được hỗ trợ và xác minh chỉ một nguồn còn có ý định quản lý nó.

Nếu chỉ muốn đổi tên code trong cùng state, xem xét refactor địa chỉ thay vì quên resource rồi import lại. Nếu nghi nhập nhầm ID, dừng các lượt apply liên quan, kiểm tra mapping và dùng quy trình sửa state có backup, không áp một plan có khả năng đụng nhầm đối tượng.

## 12. Phát hiện khác biệt trong CI mà không tự động hoàn nguyên

Một job kiểm tra có thể chạy normal plan từ commit và variables đã xác định, rồi báo thay đổi để owner đánh giá. Không nên coi mọi diff là lệnh phải auto-apply về code.

Với `terraform plan -detailed-exitcode`, mã 0 là thành công không có thay đổi, 1 là lỗi và 2 là thành công có thay đổi. Mã 2 không phải lỗi kỹ thuật của plan. [terraform plan — detailed exit code](https://developer.hashicorp.com/terraform/cli/commands/plan/#other-options).

Ví dụ xử lý kết quả trong PowerShell, dành cho dự án/runner đã được cấu hình:

```powershell
terraform plan -detailed-exitcode -out=drift.tfplan
$planExit = $LASTEXITCODE

switch ($planExit) {
    0 { 'PLAN=NO_CHANGES' }
    2 { 'PLAN=CHANGES_PRESENT; cần phân loại và kiểm tra' }
    default { throw 'Plan không hoàn tất thành công; kiểm tra lỗi đã làm sạch.' }
}
```

Đoạn script không apply. Nó phân loại kết quả, không chứng minh mọi thay đổi là drift. Có thể đang chạy với một commit vừa thay HCL hoặc variables mới; báo cáo phải mang ngữ cảnh đó.

### 12.1. Bằng chứng cần đưa vào kết quả job

- Commit, Terraform/provider version và workspace/backend mục tiêu.
- Organization/site, danh tính consumer và thời điểm kiểm tra.
- Resource address/ID, action dự kiến và những fields có ý nghĩa.
- Phân loại: thay đổi code đã dự định, drift đã xác nhận hay chưa rõ nguyên nhân.
- Owner cần xử lý và liên kết bằng chứng như Audit Trail/lần chạy liên quan.
- Giới hạn: resources chưa được đọc, lỗi permission, API lỗi hoặc phần kiểm tra bị thiếu.

Không báo “không có drift” khi plan lỗi vì mất credential. Cũng không báo toàn organization sạch khi job chỉ quản lý một tập nhỏ resources trong state.

### 12.2. Giữ plan và output phù hợp

Saved plan và JSON output có thể mang nội dung nhạy cảm của cấu hình. Giới hạn quyền đọc artifacts và thời gian giữ theo quy trình; phần thông báo chỉ nên có diff cần thiết, ID và liên kết tới nơi được kiểm soát.

Nếu có thay đổi ngoài Terraform sau lúc plan đã xem, lần triển khai cần kiểm tra trạng thái/kế hoạch phù hợp trước khi apply. Không để một file plan cũ trở thành cơ sở cho một lần khắc phục khác mục tiêu.

## 13. Những điểm riêng cần chú ý với tài nguyên Datadog

### 13.1. Monitor và SLO phụ thuộc nhau

Giữ monitor ID giúp các consumer tiếp tục trỏ đúng đối tượng khi tiếp nhận. Nếu plan đề xuất replace monitor, kiểm tra SLO/composite monitor, runbook và liên kết liên quan trước khi chấp nhận.

Đồng bộ cấu hình không đồng nghĩa SLI vẫn giữ ý nghĩa cũ. Một thay query/ngưỡng của monitor có thể là drift cấu hình đồng thời là thay đổi cách đánh giá SLO dựa trên monitor. Owner SLO cần biết quyết định giữ hoặc hoàn nguyên.

### 13.2. Dashboard có danh sách widgets lớn

Sau khi sinh hoặc viết HCL cho dashboard, đọc toàn bộ thay đổi widget/variables có liên quan. Một phần thiếu trong cấu hình mong muốn có thể trở thành kế hoạch rút gọn dashboard, thay vì được hiểu là “không quản lý phần còn lại”.

Kiểm tra cùng time range và biến lọc trước/sau. Dashboard không có diff nhưng đang trỏ sai metric hoặc dữ liệu không còn được gửi vẫn cần điều tra ở đường telemetry.

### 13.3. Logs configuration có phạm vi dùng chung

Một pipeline riêng và thứ tự pipelines toàn organization là hai loại đối tượng quản lý khác nhau. Tài liệu `datadog_logs_pipeline_order` yêu cầu tối đa một resource cho mỗi organization, đồng thời lưu ý update có thể ghi đè thứ tự do nguồn khác thay cùng lúc. [datadog_logs_pipeline_order](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_pipeline_order.md).

Import thêm một resource order trong mỗi service workspace không làm ownership tốt hơn. Chọn owner cho cấu hình dùng chung và kiểm tra những pipeline/index không nằm trong service đang tiếp nhận.

Với `datadog_logs_index`, import theo index name và tên index không thể đổi tại chỗ theo schema. Đừng diễn giải một plan tạo index mới do đổi tên như một thay đổi nhãn đơn giản. [datadog_logs_index](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/logs_index.md).

Drift ở filter, exclusion hoặc retention còn ảnh hưởng khả năng điều tra và usage. Trước khi hoàn nguyên hay giữ thay đổi, xác định tập logs bị tác động và dữ liệu nào có thể không còn truy vấn được. Plan trống sau đó không khôi phục những dữ liệu đã không được lưu theo cấu hình trước.

## 14. Bài thực hành và hồ sơ hoàn tất

### Tình huống A — Tiếp nhận monitor có sẵn

Chuẩn bị một monitor lab với ID và cấu hình đã biết. Ghi owner, consumers và nơi quản lý state; xác nhận không có workspace khác đang quản lý cùng đối tượng.

Chọn import block với HCL tự viết hoặc workflow sinh cấu hình. Đọc plan cho mục tiêu giữ nguyên hành vi, hoàn tất tiếp nhận trong môi trường thử rồi xác nhận mapping address–ID và normal plan.

Bằng chứng đạt gồm đúng ID, cấu hình cần giữ không bị đổi ngoài ý muốn và monitor vẫn thể hiện hành vi quan sát đã xác định. Một dòng “Import complete” là chưa đủ.

### Tình huống B — Drift hợp lệ cần giữ

Sau khi đã đồng bộ, sửa một thuộc tính có kiểm soát trên UI của tài nguyên thử. Ghi thời gian, lý do và giá trị trước/sau. Chạy plan để đọc chiều thay đổi.

Quyết định giữ thay đổi ngoài Terraform: cập nhật HCL/variables nguồn, kiểm tra normal plan và đối chiếu cấu hình. Nếu diễn tập refresh-only, giải thích riêng điều gì được ghi vào state và vì sao HCL vẫn cần cập nhật.

### Tình huống C — Drift sai cần hoàn nguyên

Tạo một thay đổi thử khác không đáp ứng thiết kế. Tìm bằng chứng về nguồn thay đổi, đọc plan đưa resource về cấu hình mong muốn rồi thực hiện theo quyền của môi trường thử.

Xác minh cả cấu hình và hành vi, đồng thời xử lý nguồn có thể đưa giá trị sai trở lại. Không chỉ sửa UI rồi bỏ HCL/automation cũ như trước.

### Tình huống D — Refactor mà giữ đối tượng

Đổi resource address của monitor thử, dùng `moved` block phù hợp và cập nhật references. Plan phải thể hiện đúng việc chuyển mapping, không tạo một monitor mới chỉ vì tên block đổi.

Sau thao tác, kiểm tra ID, consumer và bình thường hóa cấu hình theo quy ước repository. Không dùng cùng ví dụ để tự suy ra thủ tục chuyển state giữa các backends.

### Hồ sơ bàn giao

| Nội dung | Câu hỏi cần trả lời |
| --- | --- |
| Mapping | Resource address nào gắn với ID/organization nào? |
| Ownership | Ai quản lý đối tượng và những fields nào nằm ngoài phạm vi? |
| Cấu hình | Định nghĩa hiện tại ở commit/variables nào? |
| Import | Workflow, thời điểm và những thay đổi đi kèm đã được xác nhận? |
| Drift | Giá trị nào đổi, nguồn nào và quyết định giữ/hoàn nguyên ra sao? |
| Bằng chứng | Plan, trạng thái tài nguyên và hành vi nào đã được kiểm chứng? |
| Giới hạn | Consumer, field hoặc khoảng thời gian nào còn chưa xác minh? |

Một lần import tốt giữ đúng đối tượng và tạo nền quản lý rõ ràng. Một lần xử lý drift tốt làm cấu hình, state và hiện trạng thống nhất theo quyết định có owner, đồng thời giữ được khả năng cảnh báo, điều tra và quản lý dữ liệu mà hệ thống observability cần cung cấp.