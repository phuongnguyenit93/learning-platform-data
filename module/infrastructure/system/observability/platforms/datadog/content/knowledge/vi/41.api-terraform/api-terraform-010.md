# Review, plan, apply và kiểm chứng sau thay đổi

Một thay đổi cấu hình Datadog chỉ hoàn tất khi nhóm hiểu nó đã làm gì và hệ thống quan sát vẫn hoạt động theo mục tiêu. HCL đúng cú pháp hoặc thông báo “Apply complete” là bằng chứng cần thiết ở một bước, nhưng chưa chứng minh monitor phát hiện đúng lỗi, dashboard hiển thị đúng scope hay logs còn phục vụ điều tra.

Bài học xây một workflow từ review đến kiểm chứng, dùng tình huống giả lập đổi ngưỡng monitor của `checkout-api` trong `lab`. Các lệnh và ID là ví dụ cho môi trường thực hành đã được cấu hình; không được thực thi tự động trong bài. Quy trình tương tự cũng áp dụng cho thay đổi dashboard, SLO và log configuration, với phép kiểm tra phù hợp từng loại tài nguyên.

## 1. Mỗi bước phải có đầu ra và bằng chứng riêng

| Bước | Câu hỏi chính | Bằng chứng cần có |
| --- | --- | --- |
| Review ý định và code | Vì sao thay đổi và phạm vi nào được phép thay? | Mục tiêu, HCL/payload, resource IDs và consumer liên quan |
| Plan | Với môi trường hiện tại, công cụ định thực hiện thao tác nào? | Kế hoạch gắn với commit, variables, provider và workspace |
| Apply | Tập thao tác được kiểm tra đã thực hiện tới đâu? | Kết quả theo tài nguyên, IDs và thời điểm |
| Đọc lại cấu hình | Đối tượng thực tế có những giá trị nào? | Response/UI/state được đối chiếu đúng ID |
| Kiểm chứng hành vi | Tín hiệu và đường sử dụng có đáp ứng mục tiêu không? | Dữ liệu thử, trạng thái, thông báo hoặc kết quả truy vấn |
| Bàn giao | Ai chịu trách nhiệm và còn giới hạn nào? | Hồ sơ kết quả, owner và phần chưa được xác minh |

```mermaid
flowchart LR
    A["Mục tiêu thay đổi"] --> B["Review code và phạm vi"]
    B --> C["Plan cụ thể"]
    C --> D["Áp dụng kế hoạch đã kiểm tra"]
    D --> E["Đọc cấu hình hiệu lực"]
    E --> F["Thử hành vi và đối chiếu tín hiệu"]
    F --> G["Bàn giao hoặc xử lý phần chưa đạt"]
```

Nếu một bước thất bại, giữ rõ trạng thái của bước đó. Không đổi nhãn “chưa kiểm chứng notification” thành “đã xong” chỉ vì mọi lệnh Terraform trả thành công.

## 2. Định nghĩa thay đổi sao cho có thể kiểm chứng

Tình huống giả lập: metric gauge `checkout.error_rate` có giá trị 0–1. Monitor lab đang cảnh báo khi giá trị trung bình theo query vượt 0.05. Nhóm muốn thử ngưỡng 0.03 để đánh giá khả năng phát hiện sớm hơn trong môi trường lab.

Hồ sơ ý định có thể là:

```text
Tài nguyên: monitor lab của checkout-api, ID đã xác nhận
Mục tiêu: đổi critical từ 5% xuống 3% trong lab
Giữ nguyên: service/env scope, metric, aggregation và window đã chọn
Phạm vi khác cần xem: SLO/composite monitor hoặc liên kết phụ thuộc nếu có
Dữ liệu kiểm tra: các cửa sổ bình thường, vượt ngưỡng và phục hồi giả lập
Thông báo: kênh thử được xác định riêng, không dùng recipient production
Khôi phục: kế hoạch đưa về giá trị trước nếu kết quả không đáp ứng yêu cầu
Owner: nhóm chịu trách nhiệm monitor và đường nhận cảnh báo
```

Tách mục tiêu chức năng khỏi cách triển khai. “Sửa file Terraform” là thao tác, còn “monitor lab đánh giá ngưỡng 3% trên đúng tín hiệu” mới là kết quả cần kiểm tra.

### 2.1. Giảm nguy cơ ngưỡng trong query và options lệch nhau

Một trích đoạn HCL minh họa dùng chung một giá trị:

```hcl
locals {
  checkout_error_critical = 0.03
}

resource "datadog_monitor" "checkout_errors" {
  name    = "[lab] checkout error rate"
  type    = "query alert"
  message = "Lab: kiểm tra checkout-api bằng logs và traces tương ứng."

  query = "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:lab} > ${local.checkout_error_critical}"

  monitor_thresholds {
    critical = local.checkout_error_critical
  }

  tags = ["service:checkout-api", "env:lab", "team:checkout"]
}
```

Đây là ví dụ định nghĩa để thảo luận review, không phải cấu hình tiếp nhận nguyên trạng của một monitor có sẵn. Nếu tài nguyên thật có options/routing khác, giữ và đối chiếu chúng; đừng dùng đoạn rút gọn để vô tình bỏ phần còn lại.

Tài liệu provider mô tả `datadog_monitor` và các lựa chọn query/options; query có thể được validate trong plan theo cấu hình resource. Đọc schema của phiên bản provider đang dùng. [datadog_monitor resource](https://github.com/DataDog/terraform-provider-datadog/blob/master/docs/resources/monitor.md).

### 2.2. Đặt điều kiện đạt trước lúc apply

Với tình huống trên, điều kiện đạt có thể gồm:

- Đúng monitor ID có query và critical tương ứng 0.03.
- Query còn đúng `service:checkout-api` và `env:lab`.
- Cửa sổ dữ liệu thử đủ điều kiện đánh giá tạo trạng thái đúng kỳ vọng.
- Kênh thử nhận đúng thông báo, không gửi nhầm môi trường khác.
- Những tài nguyên ngoài phạm vi không có thay đổi chưa được giải thích.

Thời gian quan sát phải phù hợp với window, evaluation delay, cách dữ liệu được gửi và quy tắc phục hồi thực tế. Không chọn một mốc chờ cố định cho mọi monitor.

## 3. Review code cùng bối cảnh triển khai

Review không chỉ tìm lỗi HCL. Người xem cần hiểu môi trường đích và những thay đổi có thể ảnh hưởng khả năng quan sát.

### 3.1. Những thông tin cần gắn với một lần review

| Ngữ cảnh | Vì sao cần xác nhận |
| --- | --- |
| Commit và root module | Biết chính xác định nghĩa nào được lập kế hoạch |
| Variables và workspace | Cùng code có thể chọn service/env khác nhau |
| Backend/state | Biết resource address đang ánh xạ tới đối tượng nào |
| Organization/site và API host | Tránh triển khai vào organization khác |
| Terraform/provider version | Schema/default có thể khác theo phiên bản |
| Credential owner và cơ chế | Consumer có danh tính/quyền phù hợp không? |
| Resource IDs và dependencies | Đánh giá thay thế, xóa hoặc consumer bị tác động |
| Bộ kiểm chứng sau thay đổi | Biết lấy bằng chứng nào để kết thúc công việc |

Chỉ ghi metadata cần thiết, không đưa token/API key vào nội dung review hoặc log job.

### 3.2. Đọc ý nghĩa observability của diff

Với monitor, kiểm tra đơn vị, phạm vi query, aggregation, grouping, missing-data behavior và notification. Với dashboard, kiểm tra query/formulas, variables, time range và quyền người xem. Với SLO, kiểm tra loại SLI, nguồn, target/window. Với logs, kiểm tra filter, processors, thứ tự và tập dữ liệu còn được index.

Một thay đổi từ `env:prod` sang `*` có thể làm biểu đồ hoặc monitor nhìn có vẻ tốt hơn vì trộn thêm dữ liệu. Một ngưỡng số nhỏ hơn cũng không tự có nghĩa nhạy hơn nếu metric vừa đổi đơn vị.

Nếu review đồng thời nâng provider, đổi query và refactor module lớn, việc giải thích diff khó hơn. Cân nhắc tách các thay đổi theo tác động có thể kiểm chứng, đặc biệt khi có default/schema thay đổi.

### 3.3. Bảo toàn ID và nguồn cấu hình

Khi mục tiêu là sửa monitor hiện có, xác nhận đối tượng đã có mapping trong state đúng. Nếu plan muốn tạo monitor mới, kiểm tra import/địa chỉ trước khi gọi đó là cập nhật.

Nếu muốn đổi địa chỉ Terraform, xử lý refactor mapping phù hợp. Nếu muốn thay đối tượng từ xa, kiểm tra SLO/dashboard/composite monitor đang dùng ID cũ và kế hoạch chuyển consumer.

## 4. Kiểm tra cục bộ trước khi lập plan đích

`terraform validate` kiểm tra cấu hình có hợp lệ về cú pháp và nhất quán nội bộ; nó không validate remote services như provider API hoặc remote state. Working directory cần được khởi tạo với plugins/modules cần thiết. [terraform validate](https://developer.hashicorp.com/terraform/cli/commands/validate).

Một trình tự PowerShell minh họa, dành cho dự án thực hành đã được chuẩn bị:

```powershell
terraform init -input=false
if ($LASTEXITCODE -ne 0) { throw 'Khởi tạo chưa thành công.' }

terraform fmt -check
if ($LASTEXITCODE -ne 0) { throw 'Định dạng cấu hình chưa đạt.' }

terraform validate
if ($LASTEXITCODE -ne 0) { throw 'Cấu hình chưa hợp lệ.' }
```

Các lệnh chỉ là ví dụ, không phải thao tác được thực hiện trong bài. `init` cần đúng backend/provider/module đã chọn; không đổi backend tùy ý để vượt một lỗi môi trường.

PowerShell không nên chỉ dựa vào việc không có exception để kết luận native CLI thành công. Ví dụ kiểm tra `$LASTEXITCODE` ngay sau từng lệnh để không làm mất kết quả bởi một lệnh khác.

### Không nâng kết quả của một lớp thành bảo đảm toàn hệ thống

`fmt -check` đạt không kiểm tra query đúng nghiệp vụ. `validate` đạt không chứng minh credential được phép cập nhật monitor. Query được API chấp nhận cũng không chứng minh metric có dữ liệu hay tỷ lệ được tính đúng.

Nếu thiếu credential, provider hoặc quyền đọc, báo đúng bước bị chặn. Không bỏ các kiểm tra đó rồi tiếp tục mô tả phần chưa chạy như đã được xác minh.

## 5. Lập plan gắn với môi trường đích

Theo mặc định, `terraform plan` đọc hiện trạng các remote objects đã quản lý, so sánh với cấu hình và đề xuất hành động. Plan không thực hiện những thay đổi được đề xuất. `-out` lưu kế hoạch để có thể kiểm tra và áp dụng sau. [terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

Ví dụ tách bước lập kế hoạch khỏi bước apply:

```powershell
terraform plan -input=false -detailed-exitcode -out=reviewed.tfplan
$planExit = $LASTEXITCODE

switch ($planExit) {
    0 { 'PLAN=NO_CHANGES' }
    2 { 'PLAN=CHANGES_PRESENT; cần kiểm tra nội dung' }
    default { throw 'Plan không hoàn tất thành công.' }
}
```

Với `-detailed-exitcode`, 0 là thành công không có thay đổi, 1 là lỗi, 2 là thành công có thay đổi. Không xem 2 như lỗi tạo plan, cũng không xem nó là điều kiện tự động apply. [Detailed exit codes](https://developer.hashicorp.com/terraform/cli/commands/plan/#other-options).

Nếu một job được giao thực hiện thay đổi nhưng plan trả không có thay đổi, kiểm tra commit, variables, workspace và trạng thái hiện tại. Có thể đối tượng đã đúng, nhưng cũng có thể runner không nhận phần cấu hình mới.

### 5.1. Đọc thao tác, không chỉ số lượng

| Thao tác dự kiến | Câu hỏi kiểm tra |
| --- | --- |
| Create | Có thật cần đối tượng mới, hay tài nguyên đã có nhưng chưa được import? |
| Update in place | Fields nào đổi và tác động tới hành vi là gì? |
| Destroy | Consumer nào mất đối tượng, dữ liệu/liên kết nào bị ảnh hưởng? |
| Replace | Vì sao cần thay ID và kế hoạch chuyển dependency là gì? |
| Read hoặc giá trị chưa biết | Bước nào sẽ resolve dữ liệu và còn điều gì chưa thể kết luận? |

Không suy từ “1 to change” rằng chỉ một chi tiết nhỏ bị đổi. Một resource có thể chứa toàn bộ widget list, processors hoặc order dùng chung.

Với tình huống ngưỡng monitor, plan minh họa nên cho thấy query/ngưỡng đổi từ 0.05 sang 0.03, còn ID và scope không đổi. Nếu thấy một monitor mới được tạo hoặc nhiều resources ngoài mục tiêu bị sửa, cần giải thích trước khi tiếp tục.

### 5.2. Phân biệt thay đổi mong muốn và drift

Normal plan có thể bao gồm cả thay đổi từ code mới và hành động phản ứng với sửa ngoài Terraform. Ghi riêng những khác biệt đã có trước khi triển khai.

Ví dụ, code chỉ hạ ngưỡng lab nhưng plan còn đổi một log exclusion production về giá trị cũ. Đó là tác động khác cần owner đánh giá; không gộp vào một nhận xét “đã review monitor”.

Nếu plan không đọc được một tài nguyên vì API/quyền, kết quả không phải bằng chứng môi trường không có drift. Không dùng bỏ refresh hoặc thu hẹp target như cách làm kế hoạch trông sạch hơn cho một lần triển khai thông thường.

## 6. Review chính kế hoạch sẽ được áp dụng

Review code cho biết ý định. Review plan cho biết công cụ định thực hiện gì với môi trường và input của lần chạy. Cần nối hai bằng chứng đó với nhau.

### 6.1. Xem saved plan

```text
terraform show reviewed.tfplan
```

`terraform show` cho phép xem nội dung state hoặc plan dưới dạng đọc được. Với plan, có thể dùng `-json` để xử lý máy đọc; JSON chứa kế hoạch, cấu hình và trạng thái liên quan. Giá trị nhạy cảm có thể xuất hiện dưới dạng plaintext trong JSON, nên phải kiểm soát nơi lưu và ai được đọc. [terraform show](https://developer.hashicorp.com/terraform/cli/commands/show).

Không đưa toàn bộ JSON plan vào bình luận công khai hoặc log mà mọi người đều truy cập được. Một báo cáo review thường chỉ cần những fields thay đổi, resource IDs, phạm vi và liên kết tới artifact được quản lý.

### 6.2. Gắn plan với ngữ cảnh tạo ra nó

Một manifest nội bộ có thể ghi:

```text
Change ID: checkout-lab-threshold-demo
Commit: commit đã được xác nhận
Root module / workspace / backend: đích được quản lý
Organization/site và API host: đã xác nhận
Terraform/provider version và lock file: phiên bản được chọn
Variables: phiên bản hoặc bộ input đã được kiểm tra, không sao chép secret
Plan artifact: reviewed.tfplan của đúng lượt chạy
Artifact digest: digest của file được lưu trong nơi quản lý
Expected actions: một monitor lab được update, không replace/destroy
Reviewer/owner: người chịu trách nhiệm theo quy trình của môi trường
Verification: ID, query/critical, tín hiệu và kênh thử cần kiểm tra
```

Manifest này là thiết kế hồ sơ, không phải schema Terraform. Nó giúp tránh dùng plan của một commit/môi trường khác chỉ vì cùng tên file.

Có thể dùng hash để đối chiếu bytes của artifact, chẳng hạn:

```powershell
(Get-FileHash -LiteralPath 'reviewed.tfplan' -Algorithm SHA256).Hash
```

Digest phải được so với giá trị từ nguồn quản lý đáng tin cậy. Hash trùng chỉ chứng minh hai bản artifact có cùng bytes trong phép kiểm tra, không chứng minh nội dung đúng organization, đúng quyền hay đã được review đầy đủ.

### 6.3. Khi cần plan lại

Plan lại khi code, variables, provider hoặc đích triển khai thay đổi, hoặc có thay đổi ngoài Terraform liên quan khiến giả định lúc lập kế hoạch không còn phù hợp. Kế hoạch mới cần được đọc theo tác động mới; nhận xét về kế hoạch cũ không tự chuyển sang kế hoạch mới.

Khoảng cách plan–apply cần được quản lý theo môi trường, không phải một bảo đảm rằng snapshot bất biến. State lock không ngăn người dùng sửa trực tiếp qua UI/API hoặc một nguồn quản lý khác.

## 7. Apply đúng phạm vi đã được kiểm tra

Khi không truyền saved plan, `terraform apply` tạo một plan mới theo chế độ của lệnh. Khi truyền saved plan, Terraform thực hiện các thao tác trong file đó và không hỏi xác nhận lại. Vì vậy, bước review/kiểm soát thực thi phải được đặt trước lúc gọi lệnh. [terraform apply](https://developer.hashicorp.com/terraform/cli/commands/apply).

Trong môi trường thử đã cho phép triển khai, sau khi kiểm tra đúng artifact và đích:

```powershell
terraform apply reviewed.tfplan
if ($LASTEXITCODE -ne 0) {
    throw 'Apply chưa hoàn tất; cần xác định trạng thái từng tài nguyên.'
}
```

Đoạn này minh họa bước thực hiện kế hoạch, không phải một pipeline hoàn chỉnh. Đừng đặt trực tiếp sau đoạn plan script rồi tự động chạy chỉ vì có diff; phải bảo toàn điều kiện triển khai của môi trường và phạm vi được review.

### 7.1. Kiểm tra consumer apply

Xác nhận runner apply lấy đúng artifact, dùng đúng backend/workspace, provider và credential owner. Runner plan/apply có thể khác nhau; không suy từ một biến môi trường cùng tên rằng cả hai cùng gọi đúng organization.

Quyền đọc đủ cho plan không tự chứng minh quyền tạo/sửa/xóa cho apply. Chọn quyền theo các endpoint mà resources thực tế sử dụng, không cấp Admin mặc định cho mọi runner.

### 7.2. Điều phối các lượt ghi

Backend có hỗ trợ locking giúp Terraform ngăn nhiều lượt ghi cùng state. Không phải mọi backend đều có cùng hỗ trợ; khi khóa không lấy được, cần kiểm tra lượt chạy đang giữ nó thay vì tắt locking để tiếp tục. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

Với tài nguyên dùng chung như log pipeline order, còn cần ownership ở cấp organization. Hai state khác nhau hoặc UI vẫn có thể sửa cùng đối tượng, ngoài phạm vi khóa của một state.

### 7.3. Theo dõi kết quả theo tài nguyên

Ghi resource address, remote ID, thao tác và thời điểm. Một output tổng số resources không đủ để biết monitor ID cũ còn được giữ hay pipeline order dùng chung đã đổi thế nào.

`-parallelism` điều chỉnh số thao tác đồng thời khi Terraform đi qua graph; nó không biến một gói cập nhật thành giao dịch atomic. Cũng không coi nó là giới hạn chính xác số HTTP requests mỗi giây của mọi provider. [Apply options](https://developer.hashicorp.com/terraform/cli/commands/apply/).

## 8. Khi apply lỗi một phần

Terraform không tự động rollback một apply mới hoàn thành một phần. Những thay đổi đã thực hiện có thể được ghi vào state, còn hạ tầng/cấu hình đang ở trạng thái cần tiếp tục xử lý. [Errors during apply](https://developer.hashicorp.com/terraform/tutorials/cli/apply/#errors-during-apply).

Nếu gói thay đổi có thêm dashboard, một tình huống giả lập có thể là:

| Resource | Kết quả đã biết | Hành động tiếp |
| --- | --- | --- |
| Monitor | Cập nhật thành công | Đọc lại ID/query/ngưỡng, giữ bằng chứng |
| Dashboard | API trả lỗi | Đọc nguyên nhân và trạng thái hiện tại trước khi retry |
| SLO phụ thuộc nếu có | Chưa chạy hoặc chưa rõ | Xác nhận trong log/state và đối tượng từ xa |

Không gọi toàn bộ gói là “chưa có gì xảy ra”. Cũng không gọi toàn bộ gói là thành công vì monitor quan trọng nhất đã đổi.

### 8.1. Trình tự xử lý đề xuất

1. Giữ log lỗi đã làm sạch và trạng thái của từng resource.
2. Xác nhận các lượt chạy khác không đang sửa cùng mục tiêu.
3. Đọc lại state và cấu hình từ xa để biết phần đã áp dụng.
4. Phân loại lỗi: quyền, schema, dependency, limit, mạng hoặc thay đổi đồng thời.
5. Sửa nguyên nhân và lập kế hoạch phù hợp với trạng thái hiện tại.
6. Kiểm tra lại kế hoạch trước khi tiếp tục hoặc khôi phục.
7. Chạy bộ kiểm chứng cho cả phần vừa tiếp tục và phần đã thành công trước đó.

Với timeout hoặc runner bị ngắt, kết quả một request có thể chưa rõ. Xác minh đối tượng trước khi tạo lại hoặc retry thao tác ghi; tránh sinh đối tượng trùng hoặc đè cập nhật của nguồn khác.

### 8.2. Không khôi phục bằng thao tác mù lên state

Không sửa text state hoặc xóa bindings để làm lần chạy tiếp theo bớt lỗi khi chưa biết đối tượng thực còn gì. State là bản ghi quản lý, không phải nút hoàn nguyên cấu hình Datadog.

Nếu cần khôi phục ngưỡng cũ, tạo thay đổi cấu hình/plan có thể kiểm tra và xác minh lại. Nếu cần xử lý một tài nguyên đã bị thay ID hoặc mất dữ liệu, kế hoạch phải phản ánh giới hạn đó; revert commit không tự phục hồi mọi lịch sử hoặc liên kết.

## 9. Kiểm chứng cấu hình hiệu lực bằng phép đọc độc lập

Sau apply, đọc lại đúng resource ID tại Datadog bằng UI/API phù hợp, ngoài việc xem kết quả CLI. Kiểm tra những fields liên quan mục tiêu và những fields cần được bảo toàn.

Với monitor, `GET /api/v1/monitor/{monitor_id}` trả chi tiết đối tượng và yêu cầu `monitors_read`. Chọn host theo site đúng của organization. [Get a monitor's details](https://docs.datadoghq.com/api/latest/monitors/get-a-monitors-details/).

Ví dụ PowerShell chỉ đọc, dùng bearer token đã được cấp trong môi trường. Host EU và monitor ID đều là minh họa cần được xác nhận trước khi dùng:

```powershell
$apiBase = 'https://api.datadoghq.eu'
$monitorId = '123456789'
$expectedCritical = 0.03

if ([string]::IsNullOrWhiteSpace($env:DD_BEARER_TOKEN)) {
    throw 'Thiếu credential được cấp cho phép đọc kiểm chứng.'
}

$monitor = Invoke-RestMethod `
    -Method Get `
    -Uri ($apiBase + '/api/v1/monitor/' + $monitorId) `
    -Headers @{
        Authorization = 'Bearer ' + $env:DD_BEARER_TOKEN
        Accept = 'application/json'
    } `
    -ErrorAction Stop

if ([string]$monitor.id -ne $monitorId) {
    throw 'Monitor ID không khớp.'
}
if ($null -eq $monitor.options.thresholds.critical -or
    [double]$monitor.options.thresholds.critical -ne $expectedCritical) {
    throw 'Critical threshold chưa khớp mục tiêu.'
}

'MONITOR_ID_AND_CRITICAL=PASS'
```

Đoạn này chỉ kiểm tra ID và critical. Nó chưa xác minh toàn bộ query, scope, recipient hoặc hành vi alert. Không đổi nhãn output thành “monitor hoàn toàn đúng” khi chỉ có hai phép so sánh.

### 9.1. Đọc query và options theo schema

Đối chiếu metric, filter, aggregation/window, grouping, thresholds và những options cần giữ. Khi API chuẩn hóa cách biểu diễn, phân biệt thay đổi định dạng với thay đổi ý nghĩa; đừng chỉ so sánh một chuỗi JSON có thứ tự fields khác.

Với lists mà thứ tự có ý nghĩa như processors, widgets hoặc order, không tự sort để loại diff trước khi hiểu semantics. Cùng tập phần tử nhưng khác vị trí có thể cho kết quả khác.

### 9.2. Kiểm tra đúng danh tính sử dụng

Một người Admin đọc được dashboard không chứng minh người trực tiếp vận hành đọc được widget dữ liệu. Nếu thay quyền, routing hoặc cơ chế truy cập, kiểm tra từ danh tính/consumer dự kiến trong phạm vi được phép.

Nếu phép đọc kiểm chứng bị 403 hoặc API lỗi, báo phần cấu hình chưa xác minh được. Không coi apply thành công là đủ để điền PASS cho phép đọc chưa chạy.

## 10. Kiểm chứng hành vi bằng tín hiệu có kỳ vọng

### 10.1. Bộ case cho monitor lab

Với metric giả lập thang 0–1 và ngưỡng mới 0.03, có thể thiết kế các cửa sổ kiểm tra:

| Case | Tín hiệu giả lập và điều kiện | Bằng chứng cần quan sát |
| --- | --- | --- |
| Bình thường | Giá trị theo đúng query/window ở khoảng 0.01 | Không phát alert sai do thay ngưỡng |
| Vượt ngưỡng | Giá trị theo query/window ở khoảng 0.04, đủ điều kiện đánh giá | Trạng thái alert và thông báo thử theo thiết kế |
| Phục hồi | Tín hiệu về vùng bình thường, đáp ứng điều kiện recovery đã cấu hình | Trạng thái/phản hồi phục hồi đúng yêu cầu |
| Ngoài scope | Tín hiệu khác service/env trong bài thử | Không làm monitor của checkout lab thay đổi ngoài dự kiến |
| Thiếu dữ liệu nếu nằm trong yêu cầu | Dừng nguồn thử theo một case đã chuẩn bị | Hành vi tương ứng cấu hình missing-data, không suy từ case có dữ liệu |

Các giá trị là mục tiêu dữ liệu thử, không phải lời khuyên tạo lỗi trên production. Cần dùng cơ chế tạo tín hiệu trong lab hoặc bộ dữ liệu thử phù hợp.

Không kết luận ngay sau một điểm tăng. Monitor có cửa sổ, delay, grouping và điều kiện đánh giá; kiểm tra bằng cùng phép tính được cấu hình. Chọn thời gian quan sát dựa trên những điều kiện đó và độ trễ dữ liệu thực tế.

### 10.2. Xác minh đường notification

Xem trạng thái monitor và kênh nhận như hai phần cần kiểm tra. Ghi thời điểm trạng thái đổi, thời điểm thông báo tới, người/kênh nhận và tài nguyên được liên kết.

Nếu notification chưa được cấu hình trong đoạn HCL mẫu, đó là đầu vào còn phải chuẩn bị cho case này. Không tạo một thông báo giả rồi coi đường routing đã hoạt động.

Khi không nhận được thông báo, kiểm tra điều kiện thực sự đã thỏa chưa, downtime/muting, routing, thời gian đánh giá và quyền/kết nối của integration. Không hạ tiếp ngưỡng chỉ để thấy một thông báo mà chưa biết lớp nào đang thiếu.

### 10.3. Áp dụng cho dashboard, SLO và logs

| Thay đổi | Case kiểm chứng nên có | Dấu hiệu chưa đủ |
| --- | --- | --- |
| Query/widget dashboard | Dữ liệu đã biết, đúng time range, một hoặc nhiều giá trị variable | Widget tồn tại và không báo lỗi schema |
| SLO source/target | Định nghĩa SLI, numerator/denominator hoặc monitor nguồn và window | Chỉ thấy một phần trăm trên giao diện |
| Log pipeline/processor | Event đúng scope, ngoài scope, thiếu field và field xung đột | Pipeline có ID và enabled |
| Pipeline/index order | Nguồn thử đi qua đúng tuyến, field và index sau xử lý | Danh sách mới được API chấp nhận |
| Exclusion/retention/quota | Tập logs cần giữ, khả năng tìm kiếm và usage trong phạm vi | Số indexed logs giảm mà chưa biết logs nào bị loại |

Với log indexes, exclusion khỏi indexing không đồng nghĩa ngừng mọi đường xử lý/ingest. Cần kiểm tra đúng lớp bị thay đổi, đồng thời xem những đường như archives hoặc metrics từ logs theo cấu hình thực tế. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

### 10.4. Theo dõi tác động ngoài ý định

Sau thay đổi, xem các tín hiệu phù hợp: số alert, dữ liệu trễ/thiếu, lỗi collector/pipeline, lượng logs được index và các consumer phụ thuộc. So sánh theo cùng nguồn/scope và khoảng thời gian có ý nghĩa.

Một ngưỡng thấp hơn có thể tăng alert volume; một filter rộng hơn có thể tăng lượng dữ liệu xử lý. Đây là những tác động cần đánh giá bằng usage và vận hành, không suy ra mức chi phí từ số dòng HCL hoặc số resource được update.

## 11. Nối kết quả với Audit Trail và lần triển khai

Với monitor, có thể tìm sự kiện thay đổi bằng query:

```text
@evt.name:Monitor @asset.type:monitor @action:modified
```

Chọn đúng time range, lọc Asset ID và xem Inspect Changes (Diff) khi có. Hướng dẫn của Datadog dùng Audit Trail để xem hoạt động và thay đổi cấu hình monitor. [Track Monitor Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/).

Nối event với job/commit đã triển khai, resource ID và thời điểm phép kiểm chứng. Event modified giúp chứng minh có hoạt động thay đổi; nó không tự chứng minh notification đã tới hoặc thay đổi đó đã cải thiện độ tin cậy ứng dụng.

Một timeline bàn giao có thể gồm:

```text
T0: review mục tiêu và code của commit xác định
T1: plan tạo với workspace/variables/provider đã ghi
T2: plan artifact được kiểm tra, gắn digest và phạm vi hành động
T3: apply bắt đầu/kết thúc, kết quả từng resource
T4: đọc lại ID/query/options của monitor
T5: case lab bình thường/vượt ngưỡng/phục hồi được quan sát
T6: notification và ảnh hưởng phụ được đánh giá
T7: ghi kết luận, owner và những phần chưa kiểm chứng
```

Đây là mẫu hồ sơ, không phải thời gian thực thi cố định. Dùng timestamp thực và múi giờ nhất quán khi diễn tập.

## 12. Khi thay đổi trực tiếp bằng API

Workflow vẫn cần review định nghĩa, kiểm tra phạm vi, thực hiện và đọc lại. Thay saved plan bằng payload/version đã được quản lý cùng method, endpoint và resource ID cụ thể.

Trước request ghi, đọc schema của endpoint, điều kiện quyền và semantics cập nhật. Không mặc định payload chỉ chứa một field luôn là partial update; không sao chép nguyên GET response gồm fields chỉ đọc sang request ghi.

Sau request thành công, dùng phép đọc độc lập và bộ case hành vi tương ứng. Với timeout, xác định request đã tạo/sửa đối tượng chưa trước khi retry. Với nhiều tài nguyên, ghi kết quả từng đối tượng và xử lý phần thành công/thất bại như một gói có thể hoàn thành một phần.

Nếu tài nguyên cũng do Terraform quản lý, cập nhật nguồn cấu hình hoặc quy trình xử lý drift sau thao tác trực tiếp. Một sửa API khẩn cấp có thể bị lần apply kế tiếp ghi đè nếu HCL còn giá trị cũ.

## 13. Khôi phục khi kết quả không đạt

Khôi phục là một thay đổi cần có mục tiêu và bằng chứng. Chọn cách xử lý theo trạng thái hiện tại, không chỉ chạy lại một commit cũ.

Với ngưỡng monitor lab, có thể lập plan trả về giá trị trước, kiểm tra query/options và chạy lại những case cần thiết. Nếu lỗi nằm ở recipient hoặc thiếu dữ liệu, trả ngưỡng không giải quyết đúng nguyên nhân; phải sửa lớp thực sự có vấn đề.

Với tài nguyên đã replace/delete, kiểm tra ID mới, consumers và giới hạn khôi phục dữ liệu/lịch sử. Không hứa mọi liên kết hoặc dữ liệu sẽ tự trở lại chỉ vì code đã revert.

Hồ sơ cần nêu phần đã phục hồi, phần chưa đạt và ai tiếp tục xử lý. Nếu thay đổi khẩn cấp qua UI/API, cập nhật nguồn quản lý cuối cùng để automation không đưa hệ thống về trạng thái vừa được loại bỏ.

## 14. Bài thực hành và tiêu chí hoàn tất

Trong môi trường riêng, chọn một monitor thử đã được quản lý bằng Terraform và có đường dữ liệu/notification thử. Nếu chưa có đủ tín hiệu cho một case, ghi thiếu đầu vào thay vì đánh dấu case đó thành công.

1. Ghi mục tiêu thay đổi, ID, org/site, workspace, commit và owner.
2. Soạn một thay đổi nhỏ; xác định các thuộc tính cần giữ và consumer liên quan.
3. Chạy các kiểm tra cục bộ, tạo saved plan và xử lý exit code đúng.
4. Review toàn bộ actions/fields, gắn artifact với đúng ngữ cảnh và điều kiện triển khai.
5. Trong phạm vi lab được phép, apply kế hoạch đã kiểm tra và ghi kết quả từng tài nguyên.
6. Đọc lại cấu hình bằng UI/API, chạy bộ case tín hiệu và kiểm tra notification.
7. Chạy plan phù hợp sau đó để đối chiếu cấu hình, phân biệt no diff với hành vi đã đạt.
8. Ghi kết luận hoặc thực hiện thay đổi khôi phục có kiểm chứng nếu cần.

Mẫu trạng thái cuối bài:

```text
Change/commit và plan artifact:
Resource IDs và thao tác thực hiện:
Cấu hình hiệu lực: PASS / chưa đạt / chưa kiểm chứng, kèm bằng chứng
Tín hiệu và điều kiện đánh giá: kết quả từng case
Notification/consumer: kết quả và thời điểm
Ảnh hưởng ngoài ý định: quan sát được gì
Khôi phục nếu có: trạng thái hiện tại
Owner và giới hạn còn lại:
```

Tiêu chí hoàn tất là các kết quả được yêu cầu đã có bằng chứng từ đúng môi trường, không có phần chưa chạy bị ghi thành PASS và nguồn cấu hình cuối cùng rõ ràng. Review, plan và apply tạo nên một luồng triển khai có thể kiểm tra; phần kiểm chứng sau thay đổi xác nhận luồng đó đã đem lại hành vi observability mà nhóm cần.