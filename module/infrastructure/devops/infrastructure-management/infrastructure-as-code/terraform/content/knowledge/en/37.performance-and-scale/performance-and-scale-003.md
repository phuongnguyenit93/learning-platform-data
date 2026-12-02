# Điều chỉnh -parallelism theo giới hạn API và đặc điểm provider

Terraform thực hiện các thao tác resource theo dependency graph. Những thao tác độc lập có thể chạy đồng thời; thao tác phụ thuộc phải chờ resource upstream hoàn tất. Cờ `-parallelism` giới hạn số graph operations Terraform xử lý đồng thời trong một lần chạy. Giá trị mặc định là `10`.

Tăng parallelism có thể rút ngắn thời gian khi có nhiều resource độc lập và provider/API còn dư năng lực. Nhưng nếu cloud API áp dụng rate limit thấp, provider có thời gian phản hồi dài hoặc nhiều pipeline cùng gọi một account, concurrency cao có thể gây throttling, retry và lỗi. Mức phù hợp cần dựa trên đặc điểm provider, giới hạn dịch vụ và số liệu của các lần chạy thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích Terraform thực thi resource operations theo dependency graph.
- Mô tả ý nghĩa và giá trị mặc định của `-parallelism`.
- Phân biệt số graph operations đồng thời với số API requests thực tế.
- Nhận diện rate limit, throttling, retry và các dấu hiệu provider quá tải.
- Chọn parallelism dựa trên API quota, latency, dependency depth và workload.
- Điều chỉnh riêng plan, apply và destroy theo đặc điểm của từng giai đoạn.
- Phân biệt `-parallelism` với state locking và CI concurrency control.
- Đánh giá ảnh hưởng của nhiều workspace/pipeline cùng dùng một provider account.
- Đo hiệu năng có kiểm soát và thay đổi concurrency theo từng bước.
- Thiết kế runbook xử lý throttling và partial failure.

## 2. Terraform thực thi song song như thế nào?

### 2.1. Dependency graph

Terraform xây graph từ resource references, data dependencies, provider configuration và các quan hệ được khai báo bằng `depends_on`. Graph quyết định thao tác nào phải chạy trước và thao tác nào có thể chạy đồng thời.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "app_a" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}

resource "aws_subnet" "app_b" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.2.0/24"
}

resource "aws_route_table" "app" {
  vpc_id = aws_vpc.main.id
}
```

`aws_vpc.main` phải được tạo trước subnet và route table. Sau khi VPC sẵn sàng, hai subnet và route table độc lập có thể được xử lý đồng thời nếu không có dependency khác.

```text
                    VPC
                 /   |   \
                /    |    \
          Subnet A Subnet B Route table
```

### 2.2. Parallelism giới hạn graph operations

`-parallelism=n` giới hạn số graph operations Terraform xử lý đồng thời trong một graph walk. Nó không yêu cầu mọi resource phải chạy cùng lúc và không phá vỡ thứ tự dependency.

Nếu graph có một chuỗi phụ thuộc dài, phần lớn thao tác vẫn phải chạy tuần tự dù đặt concurrency cao. Nếu graph có hàng trăm resource độc lập, concurrency có thể ảnh hưởng rõ đến thời gian chạy.

### 2.3. Giá trị mặc định

Terraform CLI mặc định dùng parallelism bằng `10`. Có thể điều chỉnh bằng cờ `-parallelism` cho các lệnh hỗ trợ như `plan`, `apply` và `destroy`.

```bash
terraform plan -parallelism=5
terraform apply -parallelism=5
terraform destroy -parallelism=2
```

Giá trị phải là số nguyên dương. `1` buộc các graph operations của lần chạy được xử lý lần lượt, hữu ích khi điều tra provider/API throttling hoặc cần giảm tải có chủ đích.

### 2.4. Parallelism không phải số API requests chính xác

Một graph operation của provider có thể thực hiện nhiều API calls, polling hoặc retry trước khi hoàn tất. Vì vậy:

- `-parallelism=5` không có nghĩa cloud API chỉ nhận tối đa đúng 5 request.
- Một thao tác dài có thể giữ slot trong khi provider chờ resource đạt trạng thái sẵn sàng.
- Retry có thể làm số API calls lớn hơn số graph operations.
- Provider hoặc SDK có thể có cơ chế retry/concurrency riêng.

Dùng `-parallelism` như một nút điều tiết concurrency ở tầng Terraform, không xem nó là cấu hình quota chính xác cho API.

## 3. Giới hạn API và đặc điểm provider

### 3.1. Rate limits

Cloud API thường giới hạn request theo một hoặc nhiều chiều:

- Account, subscription hoặc project.
- Region hoặc endpoint.
- API service và loại operation.
- Identity, tenant hoặc client.
- Số request trong một khoảng thời gian hoặc số request đang chạy.

Giới hạn có thể khác nhau giữa read, create, update, delete và polling. Một dịch vụ có thể chịu được nhiều read requests nhưng giới hạn chặt các thao tác tạo hoặc thay đổi.

### 3.2. Provider latency

Provider gọi API và chờ kết quả. Một resource operation có thể bao gồm create request, polling trạng thái, đọc metadata và kiểm tra readiness.

Đặc điểm latency ảnh hưởng hiệu quả của parallelism:

- API phản hồi nhanh và ổn định có thể tận dụng concurrency cao hơn.
- API có thời gian tạo resource dài có thể giữ operation slot lâu.
- Eventual consistency có thể khiến provider phải retry hoặc chờ.
- Network latency hoặc private endpoint congestion có thể làm concurrency cao không cải thiện throughput.

### 3.3. Provider retry và backoff

Provider/SDK có thể retry khi nhận throttling, lỗi tạm thời hoặc timeout. Chính sách retry phụ thuộc provider và phiên bản.

Backoff giúp giảm áp lực khi API đang quá tải. Tuy nhiên, nếu concurrency vẫn quá cao, nhiều operation có thể đồng loạt retry và làm thời gian apply kéo dài.

Kiểm tra tài liệu provider cho các thiết lập retry, timeout hoặc request behavior có sẵn. Không giả định mọi provider dùng cùng thuật toán hoặc cùng biến cấu hình.

### 3.4. Các operation có chi phí khác nhau

| Operation | Đặc điểm có thể gặp | Cách xem xét concurrency |
|---|---|---|
| Data source/read | Nhiều truy vấn độc lập, có thể chịu quota read riêng | Theo dõi read throttling và refresh duration |
| Create | Có thể tạo tài nguyên và chờ provisioning | Theo dõi quota create và thời gian chờ |
| Update | Có thể gây rollout hoặc thay đổi control plane | Giới hạn khi API hoặc workload nhạy cảm |
| Delete | Có thể có dependency và cleanup bất đồng bộ | Dùng concurrency thận trọng nếu có quota delete |
| Poll/wait | Nhiều request trạng thái trong thời gian dài | Xem retry, polling interval và provider behavior |

Không phải mọi resource cùng provider đều có cùng chi phí API. Một số resource types có thể tiêu thụ nhiều request hơn những resource khác.

## 4. Dấu hiệu parallelism quá cao

### 4.1. API throttling

Các dấu hiệu thường gặp:

- HTTP `429 Too Many Requests`.
- Provider errors như `Throttling`, `Rate exceeded`, `TooManyRequests` hoặc quota-specific messages.
- HTTP `503` hoặc lỗi dịch vụ tạm thời trong lúc có nhiều operations.
- Retry liên tục, thời gian chờ tăng hoặc resource operation timeout.
- Plan/apply không ổn định dù cấu hình HCL không đổi.

Tên lỗi cụ thể tùy provider/API. Ghi nhận operation, region, resource type và thời điểm để xác định quota đang bị chạm.

### 4.2. Throughput không tăng

Nếu tăng parallelism nhưng tổng thời gian không giảm, có thể:

- Graph chủ yếu là một chuỗi phụ thuộc.
- Provider/API đang throttling và retry.
- Resource creation chờ control plane hoặc external process.
- Runner/network là bottleneck.
- Nhiều pipeline khác đang dùng cùng quota.

Concurrency cao hơn không đồng nghĩa throughput cao hơn.

### 4.3. Lỗi không chỉ xuất hiện trong Terraform

Quá nhiều requests từ Terraform có thể ảnh hưởng những client khác dùng chung account, subscription, project hoặc API quota. Theo dõi cả hệ thống xung quanh, không chỉ log của một run.

### 4.4. Phân biệt throttling với lỗi cấu hình

Access denied, invalid parameter, quota exhaustion, resource conflict và throttling có nguyên nhân khác nhau. Giảm parallelism có thể giúp khi lỗi do rate limit, nhưng không sửa được IAM policy sai hoặc cấu hình resource không hợp lệ.

Đọc error code và response details trước khi chọn cách xử lý.

## 5. Chọn parallelism theo workload

### 5.1. Bắt đầu từ baseline

Giữ giá trị mặc định `10` làm baseline nếu chưa có bằng chứng cần điều chỉnh. Ghi lại:

- Tổng thời gian plan/apply/destroy.
- Số resource operations và resource types.
- Số lần throttling, retry và timeout.
- API latency/error metrics nếu dịch vụ cung cấp.
- Số pipeline/run khác hoạt động cùng lúc.
- Thời gian chờ do dependency hoặc resource provisioning.

Không chọn một con số cố định cho mọi module hoặc mọi provider.

### 5.2. Khi cần giảm concurrency

Thử giảm dần khi xuất hiện throttling hoặc lỗi tạm thời:

```bash
terraform apply -parallelism=5
terraform apply -parallelism=3
terraform apply -parallelism=1
```

Đây là các mức minh họa để điều tra, không phải quota hay khuyến nghị chung. Chỉ thay đổi một yếu tố mỗi lần và so sánh kết quả.

### 5.3. Khi có thể tăng concurrency

Có thể thử tăng từng bước nếu:

- API metrics cho thấy còn headroom.
- Không có throttling hoặc retry bất thường.
- Graph có nhiều operations độc lập.
- Runner có đủ CPU, memory và network capacity.
- Các pipeline khác không làm tổng tải vượt quota.

Ví dụ thử nghiệm `12` hoặc `15` chỉ nên thực hiện trong môi trường và khung thời gian có thể quan sát. Nếu latency/error rate tăng hoặc throughput không cải thiện, quay về mức ổn định.

### 5.4. Mức khác nhau cho plan, apply và destroy

Plan thường đọc nhiều resource/data sources để refresh và tạo proposed changes. Apply có create/update/delete operations và polling. Destroy có thể tạo nhiều delete requests hoặc cleanup operations.

Do đó, có thể chọn mức riêng:

| Giai đoạn | Yếu tố cần xem |
|---|---|
| Plan | Read API quota, số data sources, refresh latency |
| Apply | Create/update quota, provisioning latency, retry |
| Destroy | Delete quota, finalizers/cleanup và dependency order |

Không nhất thiết dùng cùng một giá trị cho mọi lệnh. Hãy dựa trên metrics và risk của từng giai đoạn.

## 6. Ví dụ lựa chọn concurrency

Giả sử một root module tạo nhiều resources độc lập qua provider có API quota tương đối chặt. Baseline `10` gây throttling trong create operations.

| Lần chạy | Parallelism | Kết quả giả định để minh họa | Diễn giải |
|---|---:|---|---|
| A | 10 | Nhiều throttling, apply kéo dài do retry | Concurrency vượt năng lực API tại thời điểm đó |
| B | 5 | Ít throttling, thời gian ổn định hơn | Giảm tải giúp provider hoàn tất operation đều hơn |
| C | 3 | Không throttling nhưng thời gian tăng nhẹ | Mức an toàn hơn, có thể dùng khi API bận |
| D | 8 | Throttling quay lại | Mức cao chưa phù hợp với quota hiện tại |

Các số liệu trong bảng là giả định để minh họa phương pháp. Trong thực tế, thu thập thời gian và API metrics từ môi trường của mình trước khi chọn cấu hình.

### 6.1. Không chỉ so sánh tổng thời gian

Đánh giá ít nhất:

- Thời gian tới khi operation cuối cùng hoàn tất.
- Tỷ lệ request thành công và throttling.
- Số lần retry và timeout.
- Số lần phải chạy lại do partial failure.
- Ảnh hưởng đến các ứng dụng khác dùng chung API quota.

Một lần chạy nhanh hơn vài phút nhưng gây lỗi hoặc ảnh hưởng workload khác có thể là lựa chọn kém hơn.

### 6.2. Tìm critical path

Nếu một resource phải chờ resource khác, giảm hoặc tăng parallelism có thể không thay đổi thời gian critical path. Xem dependency graph và identify những chuỗi provisioning dài.

Khi bottleneck là dependency hoặc dịch vụ provisioning, tối ưu cấu trúc module, quy trình rollout hoặc service behavior có thể có tác động lớn hơn tăng concurrency.

## 7. Điều chỉnh parallelism trong lệnh Terraform

### 7.1. Plan

```bash
terraform plan -parallelism=5 -out=network.tfplan
```

Giới hạn graph operations trong quá trình plan. Điều này có thể giảm số thao tác refresh/read đồng thời, nhưng không làm giảm mọi loại xử lý cục bộ của Terraform.

### 7.2. Apply

```bash
terraform apply -parallelism=5 network.tfplan
```

Khi apply saved plan, kiểm tra CLI version và syntax đang dùng. Giữ artifact plan được bảo vệ vì nó có thể chứa dữ liệu nhạy cảm.

### 7.3. Destroy

```bash
terraform destroy -parallelism=2
```

Destroy concurrency thấp có thể phù hợp khi provider có delete quota chặt hoặc cleanup phụ thuộc controller. Parallelism không thay thế dependency graph; Terraform vẫn phải tuân thủ thứ tự hủy.

### 7.4. Chọn giá trị nhất quán trong CI

CI có thể truyền flag rõ ràng trong command của job. Ghi lại giá trị được dùng để reviewer có thể so sánh run-to-run.

```yaml
steps:
  - name: Plan infrastructure
    run: terraform plan -parallelism=5 -out=tfplan
  - name: Apply approved plan
    run: terraform apply -parallelism=5 tfplan
```

Đây là ví dụ YAML tổng quát; cú pháp thực tế phụ thuộc CI platform và cách quản lý approval/artifacts của tổ chức.

### 7.5. Tránh cấu hình ẩn khó truy vết

Không để nhiều lớp wrapper tự thêm `-parallelism` mà người vận hành không biết. Nếu dùng `TF_CLI_ARGS` hoặc `TF_CLI_ARGS_<subcommand>`, ghi rõ trong CI configuration và kiểm tra thứ tự arguments.

Giá trị concurrency nên hiển thị trong log job hoặc run metadata mà không làm lộ credentials.

## 8. Phân biệt parallelism, state locking và CI concurrency

Ba cơ chế này kiểm soát các phạm vi khác nhau:

| Cơ chế | Phạm vi | Mục đích |
|---|---|---|
| `-parallelism` | Một graph walk trong một Terraform command | Giới hạn operations đồng thời trong run |
| State locking | Một state/backend lock | Ngăn nhiều thao tác ghi cùng state đồng thời |
| CI concurrency control | Các jobs/runs theo nhóm do pipeline định nghĩa | Hạn chế nhiều run cùng lúc dùng chung account/API hoặc workspace |

### 8.1. State lock không điều tiết API quota toàn account

State lock giúp tránh concurrent writes vào cùng state. Hai Terraform runs dùng hai state khác nhau vẫn có thể gọi cùng cloud API đồng thời.

Do đó, state locking không bảo đảm tổng request rate của organization hoặc account nằm trong quota.

### 8.2. Parallelism không khóa các Terraform runs khác

`-parallelism=3` trong một run không ngăn một pipeline khác chạy song song với concurrency `10`. Nếu cả hai dùng chung provider account, tổng tải vẫn có thể cao.

### 8.3. Dùng CI concurrency groups khi cần

Pipeline có thể serialize các jobs theo account, region, service hoặc workspace khi các runs cùng cạnh tranh một API quota hoặc shared resource.

Không serialize toàn bộ hệ thống nếu chỉ một service có quota chặt. Chọn group theo phạm vi quota thực tế và vẫn giữ state locking.

## 9. Tác động của provider và resource design

### 9.1. Chọn provider version ổn định

Provider version có thể thay đổi cách gọi API, retry behavior, waiters hoặc resource implementation. Pin version trong `required_providers` và commit `.terraform.lock.hcl` để giảm biến động giữa môi trường.

Khi nâng provider, xem release notes và theo dõi lại latency/throttling. Không mặc định phiên bản mới luôn tạo ít API calls hơn.

### 9.2. Hạn chế refresh không cần thiết một cách có kiểm soát

Plan có thể cần đọc nhiều resource để refresh state. Với root module rất lớn, thời gian refresh có thể đáng kể.

Không dùng `-refresh=false` chỉ để làm plan nhanh hơn nếu mục tiêu là đánh giá chính xác trạng thái hiện tại. Tùy chọn này bỏ qua refresh và có thể khiến plan dựa trên dữ liệu state cũ.

Thay vào đó, xem xét số data sources, module boundaries, provider behavior và cách chia root modules theo ownership/lifecycle.

### 9.3. Tránh tạo graph quá lớn không cần thiết

Một root module quản lý nhiều hệ thống không liên quan có thể tạo plan lớn, state rộng và nhiều API operations cùng lúc.

Cân nhắc tách root modules khi các nhóm resource có lifecycle, owner, permissions hoặc nhịp thay đổi độc lập. Tách state làm rõ blast radius nhưng cũng tạo contract và orchestration giữa states; không chia chỉ để tăng parallelism.

### 9.4. Giảm các thao tác không cần thiết

Review plan để nhận diện:

- Resource bị replace do argument không ổn định.
- Data source đọc lặp cùng dữ liệu.
- Resource bị tạo/xóa lại vì key `for_each` thay đổi.
- Provider refresh trên phạm vi lớn không cần thiết.
- Module hoặc resource không có thay đổi nhưng bị tác động bởi cấu trúc dependency.

Giảm churn thường có ích hơn tăng số operations đồng thời.

## 10. Quản lý throttling và retry

### 10.1. Khi gặp throttling

Quy trình xử lý:

1. Lưu run ID, command, provider version và parallelism đang dùng.
2. Ghi nhận resource type, API operation, region và error code.
3. Kiểm tra API metrics/quota và các pipeline khác cùng thời điểm.
4. Giảm parallelism ở lần chạy kế tiếp nếu evidence cho thấy rate limit.
5. Kiểm tra provider retry/backoff settings theo tài liệu phiên bản.
6. Chạy plan để xác định trạng thái sau partial apply.
7. Chỉ tiếp tục apply sau khi hiểu rõ resource nào đã được tạo/thay đổi.

Không chạy lại apply liên tục với cùng concurrency khi API đang throttling.

### 10.2. Partial failure

Terraform apply có thể đã hoàn tất một số resource operations trước khi một operation khác thất bại. State có thể đã được cập nhật từng phần theo kết quả provider.

Sau failure:

- Đọc error và state hiện tại.
- Chạy plan mới để xác định drift hoặc operations còn lại.
- Kiểm tra remote resources trực tiếp nếu cần.
- Không xóa state entries để che lỗi.
- Không dùng targeted apply/destroy như giải pháp mặc định.

### 10.3. Retry không thay thế giảm tải

Retry giúp vượt qua lỗi tạm thời, nhưng không tạo thêm API quota. Nếu request rate liên tục vượt giới hạn, tăng retry count có thể kéo dài run và làm dịch vụ chịu thêm tải.

Điều chỉnh concurrency, retry và pipeline schedule như các biện pháp phối hợp.

### 10.4. Phân biệt rate limit với quota exhaustion

Rate limit thường là giới hạn tốc độ request trong một khoảng thời gian. Quota exhaustion có thể là giới hạn tổng tài nguyên hoặc số lượng object, ví dụ đạt giới hạn số load balancers hoặc IP addresses.

Giảm parallelism có thể giúp rate limit nhưng không giải quyết quota tổng đã cạn. Với quota exhaustion, cần giải phóng tài nguyên hoặc yêu cầu tăng quota theo quy trình cloud provider.

## 11. Tối ưu theo từng giai đoạn

### 11.1. Plan

Plan có thể đọc nhiều resource và data sources. Theo dõi read API quotas, refresh latency và số lượng data sources. Nếu chỉ đọc bị throttling, kiểm tra provider read behavior và các jobs khác dùng cùng API.

### 11.2. Apply

Apply thường tạo/update resource và chờ provisioning. Xem API quotas cho write operations, resource dependencies, rollout behavior và thời gian waiter.

Không tăng concurrency nếu API write đang bị giới hạn hoặc nhiều resource cần một shared control plane.

### 11.3. Destroy

Destroy có thể kích hoạt cleanup bất đồng bộ, detach, deletion protection hoặc controller operations. Giá trị thấp hơn có thể giúp ổn định nhưng vẫn phải bảo toàn dependency order.

Với resource quan trọng, review destroy plan và xác minh external cleanup; parallelism không bảo đảm teardown an toàn.

### 11.4. Một profile cho từng workflow

Có thể quản lý profile vận hành như sau:

| Workflow | Profile ví dụ | Khi áp dụng |
|---|---|---|
| Plan thông thường | 10 | Baseline, API read ổn định |
| Apply provider quota chặt | 3-5 | Có throttling ở write operations |
| Destroy dịch vụ nhiều dependency | 1-3 | Cleanup cần thận trọng và API quota thấp |

Đây là ví dụ về cách phân loại, không phải giá trị chuẩn cho mọi hệ thống. Profile phải được xác minh bằng số liệu của provider/account cụ thể.

## 12. Đo lường và thử nghiệm có kiểm soát

### 12.1. Xác định baseline

Chọn một workload đại diện và ghi nhận:

- Số resource tạo/update/delete.
- Dependency depth và số nhánh độc lập.
- Thời gian plan và apply.
- API request count, latency, error rate nếu có metrics.
- Throttling/retry/timeouts.
- Số Terraform runs khác hoạt động đồng thời.

### 12.2. Thay đổi một biến mỗi lần

Giữ nguyên code, provider version, workspace và thời điểm tương đối nếu có thể. Thử một mức parallelism, quan sát kết quả rồi mới đổi tiếp.

Không đồng thời nâng provider, đổi module structure và tăng concurrency vì sẽ khó xác định yếu tố tạo ra khác biệt.

### 12.3. Đánh giá ổn định qua nhiều lần chạy

Một run không đủ để kết luận nếu API load thay đổi theo giờ hoặc tenant. So sánh nhiều lần chạy tương đương và xem cả median/duration range cùng error rate.

### 12.4. Đặt ngưỡng dừng

Trước thử nghiệm, định nghĩa điều kiện dừng như:

- Throttling vượt ngưỡng nội bộ.
- Provider timeout tăng rõ.
- API error rate ảnh hưởng hệ thống khác.
- Run thất bại lặp lại hoặc partial apply.
- Thời gian không cải thiện dù concurrency tăng.

Nếu chạm điều kiện dừng, quay về profile ổn định và điều tra quota/provider behavior.

## 13. Ví dụ runbook chọn parallelism

```text
1. Xác nhận workspace, provider account và provider version.
2. Đọc plan để xác định số resource operations và dependency graph.
3. Chạy baseline với parallelism mặc định 10.
4. Thu thập duration, throttling, retry và API metrics.
5. Nếu throttling: giảm xuống 5, sau đó 3 hoặc 1 nếu cần.
6. Nếu không throttling và graph có nhiều nhánh độc lập: thử tăng từng bước.
7. So sánh throughput, stability và ảnh hưởng tới client khác.
8. Lưu profile đã chọn trong CI configuration/runbook.
9. Đánh giá lại khi provider version, resource mix hoặc quota thay đổi.
```

Runbook này là quy trình ra quyết định. Không chạy thử nghiệm concurrency trên production nếu chưa có cửa sổ thay đổi, quan sát và rollback phù hợp.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Tăng parallelism để chữa mọi run chậm | Có thể tăng throttling và retry | Xác định bottleneck trước |
| Nghĩ `-parallelism=10` là 10 API calls | Ước lượng sai tải provider | Hiểu đây là graph operations đồng thời |
| Dùng một giá trị cho mọi provider | Không phù hợp quota/latency khác nhau | Đo theo provider, account và workload |
| Bỏ qua các pipeline khác | Tổng API load vượt quota | Dùng CI concurrency control theo quota scope |
| Nhầm state lock với API rate limit | State lock không điều tiết các state khác | Kết hợp state locking và run scheduling |
| Tăng retry mà không giảm concurrency | Kéo dài run và tạo thêm request | Điều chỉnh concurrency/backoff cùng nhau |
| Dùng `-refresh=false` để che read throttling | Plan có thể dựa trên state cũ | Tối ưu refresh/data sources có kiểm soát |
| Bỏ qua partial apply | Lần chạy sau có thể tạo thay đổi bất ngờ | Đọc state và tạo plan mới sau failure |
| Chia root module chỉ để tăng tốc | Tăng cross-state dependency và vận hành | Tách theo ownership/lifecycle thực |
| Không ghi lại parallelism trong CI | Khó tái hiện và so sánh runs | Hiển thị flag trong job configuration |

## 15. Checklist review

- [ ] Đã xác định provider, account/project, region và API quota liên quan.
- [ ] Đã hiểu parallelism giới hạn graph operations, không phải API request count.
- [ ] Đã xem dependency graph và critical path.
- [ ] Đã ghi baseline duration, throttling, retry và timeout.
- [ ] Plan, apply và destroy được đánh giá riêng khi workload khác nhau.
- [ ] Parallelism chỉ thay đổi theo từng bước có quan sát.
- [ ] Provider retry/timeout settings được kiểm tra theo tài liệu phiên bản.
- [ ] Các Terraform runs khác dùng chung quota được xem xét.
- [ ] State locking vẫn được bật cho backend hỗ trợ.
- [ ] CI concurrency control có scope phù hợp với API quota.
- [ ] Không dùng `-refresh=false` để che lỗi hoặc làm sai plan.
- [ ] Partial apply được kiểm tra bằng state và plan mới.
- [ ] Giá trị parallelism được ghi lại trong CI/runbook.
- [ ] Có ngưỡng dừng và cách quay về profile ổn định.
- [ ] Provider upgrades và resource mix changes kích hoạt đánh giá lại.

## 16. Câu hỏi tự đánh giá

1. Terraform `-parallelism` giới hạn điều gì?
2. Giá trị parallelism mặc định là bao nhiêu?
3. Vì sao số graph operations không bằng số API requests?
4. Dependency graph ảnh hưởng concurrency ra sao?
5. Những dấu hiệu nào cho thấy provider/API đang throttling?
6. Vì sao tăng parallelism có thể làm apply chậm hơn?
7. Plan, apply và destroy có thể cần mức concurrency khác nhau vì sao?
8. State locking khác `-parallelism` và CI concurrency control như thế nào?
9. Vì sao nhiều Terraform runs trên các state khác nhau vẫn có thể vượt API quota?
10. Khi apply thất bại một phần, cần kiểm tra gì trước khi chạy lại?
11. Vì sao `-refresh=false` không phải giải pháp chung cho read throttling?
12. Cần đo những chỉ số nào trước khi chọn profile parallelism?

Người học sẵn sàng điều chỉnh Terraform parallelism khi có thể đọc dependency graph, hiểu quota và retry behavior của provider, đo throughput cùng lỗi API và chọn concurrency cho từng workflow mà vẫn giữ state locking, CI orchestration và plan review.
