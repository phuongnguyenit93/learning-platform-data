# Đo thời gian init, refresh, plan và apply trước khi tối ưu

## 1. Vì sao phải đo trước khi tối ưu?

Khi repository Terraform lớn dần, một lần triển khai có thể mất nhiều phút hoặc hàng chục phút. Nhóm thường nghĩ ngay đến việc tăng `-parallelism`, thêm cache hoặc tách module. Tuy nhiên, tổng thời gian chạy có thể bị chi phối bởi nhiều nguyên nhân khác nhau: tải provider, truy cập registry, đọc state từ backend, gọi API để refresh hàng trăm resource, tính toán dependency graph, giới hạn tốc độ API hoặc chờ resource hoàn tất ở cloud.

Nếu chưa đo, thay đổi cấu hình có thể làm quy trình phức tạp hơn mà không cải thiện thời gian. Một biện pháp tăng song song có thể làm API throttling nhiều hơn; tách state có thể giảm lock contention nhưng tăng số pipeline và thao tác vận hành.

Mục tiêu của bài học là xây dựng cách đo có thể lặp lại cho bốn giai đoạn `init`, `refresh`, `plan` và `apply`, tìm đúng phần chiếm thời gian, sau đó thử một thay đổi có kiểm soát và so sánh kết quả trước/sau.

## 2. Phân biệt bốn giai đoạn

| Giai đoạn | Công việc chính | Các yếu tố ảnh hưởng thời gian |
| --- | --- | --- |
| `terraform init` | Khởi tạo backend, tải module, chọn/cài provider và chuẩn bị metadata | Network, registry, Git, provider package, cache, checksum và quyền truy cập |
| Refresh | Đọc trạng thái thực tế từ provider API để cập nhật góc nhìn của Terraform | Số resource/data source, API latency, throttling, provider behavior và concurrency |
| `terraform plan` | Đọc cấu hình/state, refresh theo mặc định, tính dependency graph và tạo kế hoạch thay đổi | Refresh, độ phức tạp expression, số resource, data source, graph và backend |
| `terraform apply` | Thực hiện các thao tác tạo/cập nhật/xóa theo kế hoạch và ghi state | Thời gian provisioning, API latency, dependency graph, health checks, locking và state writes |

Refresh thường là một phần của `plan` và có thể diễn ra trong quá trình apply. Vì vậy, không cộng thời gian refresh riêng với thời gian plan nếu phép đo plan đã bao gồm refresh; làm như vậy sẽ đếm trùng.

`terraform apply` không có saved plan thường thực hiện cả bước lập kế hoạch rồi mới áp dụng. Để đo riêng execution time, tạo saved plan trước và apply chính file đó.

## 3. Xác định phạm vi phép đo

Trước khi chạy benchmark, ghi rõ điều gì đang được đo. Một lần `init` trên máy mới với cache trống khác đáng kể với lần init tiếp theo khi provider và module đã có trong cache. Một plan không có thay đổi khác với plan phải thay thế nhiều resource. Một apply tạo instance mới khác với apply chỉ cập nhật tag.

Mỗi lần đo nên ghi tối thiểu:

- Commit SHA và trạng thái working tree.
- Terraform CLI version và hệ điều hành/kiến trúc runner.
- Provider versions trong `.terraform.lock.hcl`.
- Backend, workspace và loại state đang sử dụng; không ghi secret hoặc state content vào báo cáo.
- Số resource/data source, số module và số thay đổi dự kiến.
- Cache provider/module là cold hay warm.
- Region/account, runner CPU/RAM, network path và proxy.
- `-parallelism`, lock timeout và các tùy chọn CLI liên quan.
- Thời điểm chạy, kết quả thành công/thất bại và thời gian wall-clock.

Không so sánh hai lần chạy nếu khác nhau về commit, runner, cache, state, provider version hoặc số lượng thay đổi mà không ghi rõ khác biệt. Nếu môi trường thay đổi, hãy xem đó là một biến trong phép đo.

## 4. Quy trình đo tổng thể

Một quy trình benchmark cơ bản:

1. Chọn root module và workspace đại diện.
2. Chọn runner, Terraform version, provider lock file và network path cố định.
3. Ghi baseline với cache trống và cache ấm nếu muốn hiểu ảnh hưởng cache.
4. Đo `init` riêng.
5. Đo plan có refresh và plan refresh-only để quan sát phần đọc remote state.
6. Đo plan no-op và plan có thay đổi đại diện.
7. Tạo saved plan rồi đo riêng thời gian apply trong môi trường an toàn.
8. Lặp lại nhiều lần để giảm ảnh hưởng của biến động mạng/API.
9. So sánh median, p95, số thao tác và lỗi/throttling.
10. Chỉ thay đổi một yếu tố mỗi vòng rồi đo lại.

Không benchmark bằng cách apply thay đổi phá hủy trên production. Dùng sandbox hoặc một workload đại diện có thể tạo/xóa an toàn, và tuân thủ quy trình approval của môi trường.

```mermaid
flowchart TD
  A[Chốt commit, runner, Terraform và provider versions] --> B[Đo init với cold và warm cache]
  B --> C[Đo refresh-only và no-op plan]
  C --> D[Đo plan có thay đổi]
  D --> E[Đo apply bằng saved plan trong sandbox]
  E --> F[Thu log, API, backend và runner metrics]
  F --> G{Đã xác định bottleneck?}
  G -->|Chưa| H[Bổ sung telemetry và lặp lại baseline]
  H --> F
  G -->|Rồi| I[Thử một thay đổi có kiểm soát]
  I --> J[Đo lại và so sánh median/p95]
  J --> K{Nhanh hơn và vẫn an toàn?}
  K -->|Không| L[Rollback và ghi nhận]
  K -->|Có| M[Cập nhật performance budget]
```

## 5. Đo wall-clock trên PowerShell và Bash

Trên Windows PowerShell, có thể đo thời gian một lệnh bằng `Measure-Command`:

```powershell
$initTime = Measure-Command { terraform init -input=false }
$initTime.TotalSeconds

$planTime = Measure-Command { terraform plan -input=false -no-color }
$planTime.TotalSeconds
```

Trên Linux/macOS, có thể dùng lệnh `time`:

```bash
/usr/bin/time -p terraform init -input=false
/usr/bin/time -p terraform plan -input=false -no-color
```

Đây là thời gian wall-clock của toàn bộ tiến trình, không phải thời gian riêng cho từng provider API call. Nó hữu ích để so sánh tổng trải nghiệm nhưng cần kết hợp log và metrics để tìm giai đoạn chậm.

Nếu lệnh thất bại, ghi nhận cả thời gian và exit code. Không chỉ lấy thời gian của các lần chạy thành công vì lỗi retry hoặc timeout cũng là một phần hiệu năng vận hành.

## 6. Thiết kế phép đo cold cache và warm cache

`terraform init` có thể tải provider package và module source. Kết quả cold cache thường bao gồm chi phí download; warm cache có thể chủ yếu là xác minh và chuẩn bị metadata.

Nên đo riêng hai tình huống:

| Tình huống | Điều kiện | Câu hỏi cần trả lời |
| --- | --- | --- |
| Cold cache | Runner mới hoặc cache rỗng được chuẩn bị có chủ đích | Một máy/runner mới cần bao lâu để sẵn sàng? |
| Warm cache | Cùng provider/module versions đã có trong cache | Các lần init thường xuyên mất bao lâu? |

Không xóa `.terraform` hoặc plugin cache dùng chung chỉ để tạo cold run. Hãy tạo runner/workspace benchmark riêng hoặc dùng cache directory riêng được quản lý rõ ràng. Thư mục `.terraform` có metadata backend/module; không xem nó như cache vô hại.

Ghi rõ cache có bao gồm provider plugin, module source và network proxy cache hay không. Một runner có plugin cache ấm nhưng module cache trống vẫn có thể mất nhiều thời gian tải module.

## 7. Đo riêng terraform init

`terraform init` thực hiện nhiều công việc. Để phân tích, ghi thời gian tổng và quan sát các bước được in ra trong output: backend initialization, module installation và provider installation.

Ví dụ chạy với input không tương tác:

```bash
terraform init -input=false -no-color
```

Nếu backend đã được khởi tạo và mục tiêu chỉ là khảo sát dependency installation trong một môi trường test, có thể so sánh với:

```bash
terraform init -backend=false -input=false -no-color
```

Lệnh thứ hai bỏ qua backend initialization; nó không đại diện cho toàn bộ quy trình init thực tế. Chỉ dùng để cô lập một phần phép đo trong working directory phù hợp, không thay thế init bình thường của workspace cần backend.

Ghi nhận:

- Thời gian backend initialization.
- Số provider package được cài và dung lượng tải.
- Số module/source cần tải.
- Thời gian DNS/TLS/registry/Git nếu có thể quan sát.
- Lỗi retry, timeout hoặc checksum verification.

Nếu init chậm chủ yếu do tải provider/module, tăng `-parallelism` của plan/apply thường không giải quyết nguyên nhân.

## 8. Đo thời gian refresh

Terraform thường refresh resource trong plan để so sánh state với remote infrastructure. Có thể dùng refresh-only plan để quan sát riêng các thay đổi mà Terraform phát hiện từ hệ thống thực tế:

```bash
terraform plan -refresh-only -input=false -no-color
```

Refresh-only plan vẫn là một lần plan và có thể thực hiện nhiều API read. Nó không tự ghi thay đổi vào state; muốn chấp nhận các thay đổi refresh vào state cần quyết định và apply refresh-only plan theo quy trình riêng.

Có thể so sánh với một lần plan bỏ qua refresh trong môi trường chẩn đoán:

```bash
terraform plan -refresh=false -input=false -no-color
```

`-refresh=false` sử dụng dữ liệu state hiện có mà không hỏi provider để refresh resource. Kết quả có thể stale và không phản ánh drift; không dùng plan kiểu này làm cơ sở apply production. Chênh lệch thời gian giữa plan có refresh và plan bỏ refresh chỉ là ước lượng tác động của refresh trong điều kiện phép đo đó.

Khi phân tích refresh, xem số resource cần đọc, số data source, API latency, rate limit và thời gian chờ provider. Một data source có thể thực hiện nhiều truy vấn hoặc phân trang, nên số block HCL không luôn tương đương số API request.

## 9. Đo plan no-op và plan có thay đổi

Plan no-op cho biết chi phí đánh giá một cấu hình ổn định sau khi refresh. Plan có thay đổi còn bao gồm việc tính toán action, replacement và dependency liên quan.

Đo hai loại riêng:

```bash
# Plan không kỳ vọng có thay đổi
terraform plan -input=false -no-color

# Tạo saved plan cho một thay đổi đã được chuẩn bị trong sandbox
terraform plan -input=false -no-color -out=tfplan
```

Không dùng một plan chứa nhiều destroy/replace để đại diện cho mọi lần plan. Ghi số resource `no-op`, `create`, `update`, `replace` và `delete` theo output plan, cùng với số data source và module.

Nếu plan no-op đã chậm, hãy xem refresh, backend/state, expression và graph. Nếu chỉ plan có thay đổi lớn chậm, xem các resource/data source phụ thuộc và các biểu thức cần tính toán.

## 10. Đo apply tách khỏi plan

Để đo execution time riêng, tạo saved plan rồi apply chính plan đó trong môi trường có approval:

```bash
terraform plan -input=false -no-color -out=tfplan
terraform apply -input=false -no-color tfplan
```

Thời gian của lệnh `terraform apply tfplan` phản ánh việc thực thi kế hoạch đã lưu, bao gồm provider operations, chờ resource và cập nhật state. Nó không bao gồm toàn bộ thời gian lập plan ban đầu.

Saved plan có thể chứa dữ liệu nhạy cảm. Lưu và truyền file này như artifact nhạy cảm, giới hạn quyền đọc/tải xuống và đặt retention phù hợp. Xóa file theo chính sách sau khi hoàn tất, không đưa plan vào repository.

Nếu apply chạy lâu, ghi nhận resource nào bắt đầu/chờ lâu, API operation nào retry, thời gian provisioning ở cloud và state write/lock. Một resource mất 10 phút để cloud service chuyển sang trạng thái ready không thể được giải quyết chỉ bằng tối ưu HCL.

## 11. Phân biệt thời gian Terraform với thời gian cloud provisioning

Terraform có thể gửi request tạo resource rất nhanh nhưng phải chờ API báo resource sẵn sàng. Ví dụ máy ảo, database, load balancer hoặc cluster có thể cần nhiều phút để khởi tạo.

Tổng apply time có thể gồm:

- Đọc saved plan và khởi tạo provider.
- Lấy state lock và đọc/ghi backend.
- Gọi API tạo/cập nhật/xóa.
- Polling hoặc chờ waiter cho resource sẵn sàng.
- Retry khi gặp lỗi tạm thời hoặc throttling.
- Chạy provisioner hoặc thao tác phụ thuộc.
- Ghi state sau khi hoàn thành các operation.

Khi resource mất nhiều thời gian, đối chiếu Terraform log với cloud activity/audit log và event của dịch vụ. Nếu cloud API cho biết resource đã mất 8 phút để provision, tối ưu expression Terraform có thể chỉ tiết kiệm một phần nhỏ.

## 12. Đọc log Terraform để tìm nút thắt

Khi output thông thường chưa đủ, có thể bật log tạm thời:

```bash
TF_LOG=INFO TF_LOG_PATH=terraform-info.log terraform plan -input=false -no-color
```

Trong một lần điều tra chi tiết hơn:

```bash
TF_LOG=DEBUG TF_LOG_PATH=terraform-debug.log terraform plan -input=false -no-color
```

Terraform có các mức log như `TRACE`, `DEBUG`, `INFO`, `WARN` và `ERROR`. Log chi tiết có thể chứa request metadata, URL, resource attributes hoặc dữ liệu nhạy cảm tùy provider. Giới hạn quyền truy cập, retention và rà soát log trước khi chia sẻ.

Để quan sát sâu hơn, có thể tách log core và provider nếu phiên bản Terraform hỗ trợ:

```bash
TF_LOG_CORE=DEBUG TF_LOG_PROVIDER=INFO TF_LOG_PATH=terraform.log terraform plan -input=false
```

Không để debug logging bật thường trực trên production runner. Tắt biến log sau khi đo và xử lý file log theo chính sách bảo mật.

## 13. Metrics nên thu thập

Chỉ đo tổng số giây thường chưa đủ để quyết định. Nên kết hợp nhiều nhóm chỉ số:

| Nhóm | Metrics | Ý nghĩa |
| --- | --- | --- |
| Thời gian | Wall-clock, median, p95, thời gian từng giai đoạn | Biết trải nghiệm thực tế và biến động |
| Quy mô cấu hình | Resource, data source, module, graph node, action count | Đặt thời gian trong ngữ cảnh kích thước workload |
| Provider/API | Request count, latency, retry, throttling/429, error rate | Phát hiện giới hạn dịch vụ hoặc provider |
| Backend/state | Lock wait, state read/write latency, object size | Phát hiện backend hoặc lock contention |
| Runner | CPU, RAM, disk I/O, network throughput | Phát hiện giới hạn tài nguyên thực thi |
| Cache | Provider/module cache hit, bytes downloaded | Đánh giá lợi ích cache/mirror |
| Kết quả | Exit code, diagnostic, operation success | Đảm bảo nhanh hơn không làm giảm độ tin cậy |

Nếu không có telemetry trực tiếp cho từng API request, dùng log provider/cloud audit và metrics nền tảng có sẵn. Không suy ra API latency chính xác chỉ từ tổng thời gian Terraform.

## 14. So sánh kết quả bằng median và p95

Thời gian chạy có thể dao động do network, registry, API throttling và tải của runner. Một lần đo đơn lẻ dễ gây kết luận sai.

Ví dụ kết quả giả định của năm lần chạy:

| Lần chạy | Plan no-op (giây) |
| --- | ---: |
| 1 | 48 |
| 2 | 44 |
| 3 | 52 |
| 4 | 46 |
| 5 | 90 |

Median là 48 giây, phản ánh trung tâm của nhóm mẫu. Giá trị 90 giây có thể là outlier do API retry hoặc tải runner; không nên xóa nó mà không tìm nguyên nhân. Khi có nhiều mẫu hơn, p95 giúp theo dõi tail latency và trải nghiệm ở những lần chạy chậm.

So sánh trước/sau cần cùng số lần chạy, điều kiện cache và workload. Báo cáo cả median, p95, min/max và số lần thất bại; không chỉ chọn lần nhanh nhất.

## 15. Chuẩn hóa baseline và ghi kết quả

Một baseline có thể lưu dưới dạng bảng hoặc artifact benchmark nội bộ:

| Trường | Ví dụ |
| --- | --- |
| Commit | `a1b2c3d` |
| Terraform | `1.10.x` |
| Runner | Linux x86_64, 4 vCPU, 8 GiB RAM |
| Cache | Warm provider/module cache |
| Backend | Remote backend, state đã có lock |
| Resource/data source | 420 / 38 |
| Module | 27 |
| Init | 12 s |
| Refresh-only plan | 61 s |
| No-op plan | 64 s |
| Saved-plan apply | 185 s |
| Parallelism | 10 |

Các số liệu chỉ là ví dụ minh họa, không phải benchmark chuẩn cho Terraform. Khi lưu kết quả thật, không ghi token, secret, nội dung state hoặc plan binary vào bảng báo cáo.

Baseline nên có owner, ngày đo, commit, runner image và cách tái lập. Đo lại sau khi nâng Terraform/provider, đổi backend, đổi runner hoặc thay đổi đáng kể số lượng resource.

## 16. Nhận diện refresh hoặc provider API là bottleneck

Refresh có thể chiếm phần lớn plan time khi state có nhiều resource hoặc provider cần nhiều API call để đọc trạng thái. Các dấu hiệu:

- Plan no-op vẫn chậm dù số thay đổi bằng không.
- Log cho thấy nhiều lượt đọc resource hoặc data source.
- Cloud/API metrics có latency cao, throttling hoặc retry.
- Một số data source gọi API nhiều lần hoặc phân trang.
- Plan time tăng gần tương ứng với số resource được quản lý.

Hướng điều tra:

1. Đo refresh-only plan và plan no-refresh trong sandbox để ước lượng phần refresh.
2. Xác định resource/data source có latency hoặc retry cao.
3. Kiểm tra provider version và các thay đổi hành vi API.
4. Giảm data source lặp lại nếu có thể tái sử dụng output/state phù hợp.
5. Tránh quản lý cùng một resource qua nhiều state hoặc module độc lập.
6. Làm việc với owner API/provider nếu giới hạn nằm ở dịch vụ từ xa.

Không bỏ refresh trong pipeline chỉ để giảm thời gian. Một plan không refresh có thể bỏ qua drift và tạo quyết định thay đổi dựa trên state cũ.

## 17. Nhận diện backend và state lock là bottleneck

Remote backend cần đọc state, lấy lock và ghi state. Nếu backend có latency cao, state lớn hoặc nhiều job cùng tranh lock, thời gian chờ có thể đáng kể.

Các dấu hiệu:

- Log cho thấy chờ state lock trong thời gian dài.
- Các pipeline cùng workspace thường xuyên phải đợi nhau.
- Backend storage có request latency hoặc throttling cao.
- State file lớn và thay đổi thường xuyên.
- Nhiều nhóm không liên quan dùng chung một state.

Hướng xử lý:

- Đo lock wait riêng với thời gian plan/apply thực tế.
- Giảm chạy đồng thời trên cùng state bằng queue/CI concurrency control.
- Tách state theo ranh giới ownership/lifecycle hợp lý khi có bằng chứng cần thiết.
- Giảm dữ liệu không cần thiết trong state bằng cách thiết kế resource ownership rõ, không xóa state thủ công.
- Kiểm tra backend region, network path, encryption và service limits.

Không tắt state locking để giảm thời gian. Locking bảo vệ tính nhất quán khi nhiều tiến trình ghi state; bỏ khóa có thể gây corruption hoặc ghi đè state.

## 18. Đánh giá dependency graph và cấu hình HCL

Terraform xây dependency graph từ tham chiếu resource/module và các quan hệ phụ thuộc rõ ràng. Một graph có chuỗi phụ thuộc dài có thể làm apply phải chờ tuần tự, dù runner có nhiều CPU.

Có thể xuất graph để quan sát cấu trúc:

```bash
terraform graph > terraform-graph.dot
```

Graph DOT giúp tìm dependency chain dài, resource phụ thuộc không cần thiết và `depends_on` rộng. Nó không tự cung cấp thời gian thực thi từng node; cần kết hợp log/telemetry để xác định node nào thực sự chậm.

Các yếu tố cấu hình có thể làm plan phức tạp:

- Nhiều nested `for` expression trên collection lớn.
- Data source phụ thuộc nhiều resource khác.
- Module lồng nhau quá sâu và interface không rõ.
- `depends_on` ở phạm vi rộng khiến graph bị tuần tự hóa.
- Nhiều resource được quản lý trong một state dù thuộc lifecycle/owner khác nhau.

Không tối ưu chỉ vì graph nhìn lớn. Đánh giá số operation, thời gian thực tế và lợi ích của thay đổi trước khi refactor cấu hình.

## 19. Đánh giá parallelism

Terraform mặc định cho phép tối đa 10 operation đồng thời trong graph đối với nhiều lệnh plan/apply. Có thể thay đổi bằng `-parallelism=n`:

```bash
terraform plan -parallelism=10
terraform apply -parallelism=10
```

Tăng parallelism có thể rút ngắn thời gian khi có nhiều operation độc lập và provider/API còn capacity. Nhưng nếu API có rate limit, tăng concurrency có thể làm tăng HTTP 429, retry, lỗi tạm thời và tổng thời gian.

Đo theo một ma trận nhỏ trong sandbox, ví dụ 5, 10 và 15; giữ nguyên commit, runner, state và workload. Ghi thời gian, retry, throttling và lỗi ở mỗi mức. Không chọn mức cao nhất chỉ vì một lần chạy nhanh hơn.

Giảm parallelism có thể cải thiện độ ổn định với provider/API nhạy với concurrency. Mục tiêu là throughput ổn định và an toàn, không phải số request đồng thời lớn nhất.

## 20. Phân tích init chậm do provider/module download

Nếu init chậm, kiểm tra provider/module source và cache trước:

- Provider package có được tải lại ở mỗi job không?
- Runner có plugin cache hoặc network mirror không?
- Module source có dùng Git branch thay vì tag/commit ổn định không?
- Registry/Git host có latency hoặc rate limit không?
- Runner phải đi qua proxy/TLS inspection nào?
- Có nhiều module lặp lại cùng source nhưng dùng version khác nhau không?

Biện pháp có thể thử:

- Dùng plugin cache có quản lý và phân quyền đúng.
- Dùng provider mirror nội bộ khi cần kiểm soát network hoặc giảm download lặp lại.
- Giữ `.terraform.lock.hcl` trong repository và kiểm soát provider version.
- Chốt module version/ref để tránh tải source thay đổi không kiểm soát.
- Tối ưu VCS/registry integration và runner network path.

Không dùng cache như nguồn chân lý về dependency; lock file, checksum và registry/source tin cậy vẫn cần được xác minh.

## 21. Phân tích apply chậm do provisioning và retry

Apply thường chậm vì một hoặc nhiều resource mất thời gian để cloud service hoàn tất. Cần phân biệt:

- Terraform chưa gửi request vì dependency chưa hoàn tất.
- Provider đang gọi API và chờ response.
- Cloud resource ở trạng thái provisioning/pending.
- Provider đang poll hoặc retry do lỗi tạm thời.
- Resource bị throttling hoặc quota/capacity.

Đối chiếu Terraform log với cloud activity log, event service và metrics của resource. Nếu chỉ một resource chiếm phần lớn thời gian, hãy tập trung vào resource/provider/service đó thay vì refactor toàn bộ module.

Kiểm tra quota, capacity theo AZ/region, API rate limits, waiter behavior và timeout setting. Không giảm timeout chỉ để job kết thúc sớm; điều đó có thể biến một provisioning chậm thành lỗi giả hoặc để resource ở trạng thái chưa rõ.

## 22. Quyết định tối ưu dựa trên bằng chứng

| Bằng chứng | Hướng tối ưu có thể thử | Điều cần theo dõi |
| --- | --- | --- |
| Init chậm do download provider | Plugin cache hoặc provider mirror | Cache hit, checksum, thời gian download và bảo mật package |
| Init chậm do module Git | Pin tag/commit, cải thiện Git access hoặc registry | Ref ổn định, auth và thời gian clone |
| Plan chậm do refresh/API | Giảm truy vấn dư thừa, xem lại data source và provider/API | Drift visibility, API calls, retry và tính đúng |
| Plan chậm do graph/expression | Đơn giản hóa expression và dependency không cần thiết | Kết quả plan và số operation không đổi ngoài ý muốn |
| Apply chậm do API throttling | Điều chỉnh parallelism hoặc phối hợp rate limit | 429, retry, throughput và tổng thời gian |
| Apply chậm do provisioning | Xem lại service config, capacity, rollout và readiness | Health, SLO và trạng thái resource |
| Lock wait dài | CI queue hoặc tách state theo ownership hợp lý | Tính nhất quán, số state và độ phức tạp vận hành |
| Runner CPU/RAM/disk bị bão hòa | Tăng tài nguyên runner hoặc cải thiện I/O | Cost, utilization và thời gian thực tế |

Mỗi thay đổi cần có giả thuyết, metric kỳ vọng, cách rollback và tiêu chí dừng. Không áp dụng nhiều thay đổi cùng lúc vì sẽ khó biết yếu tố nào tạo ra cải thiện hoặc regression.

## 23. Những cách tối ưu dễ gây hiểu nhầm

- Dùng `-refresh=false` trong pipeline production: nhanh hơn nhưng có thể bỏ qua drift.
- Dùng `-target` như cơ chế tăng tốc thường xuyên: có thể bỏ qua thay đổi liên quan và tạo trạng thái chưa hội tụ.
- Tăng `-parallelism` không đo API throttling: có thể làm tổng thời gian tăng.
- Xóa lock file: mất tính ổn định và kiểm soát checksum provider.
- Xóa `.terraform`/cache liên tục: khiến init phải tải lại và làm benchmark sai lệch.
- Tắt state locking: tăng rủi ro ghi đè hoặc corruption.
- Tách state quá nhỏ: giảm lock contention nhưng tăng số backend, pipeline và quan hệ liên state.
- Giảm timeout: không làm cloud provisioning nhanh hơn.
- So sánh một lần chạy trước và một lần chạy sau: dễ bị ảnh hưởng bởi network và tải dịch vụ.

Một tối ưu chỉ có ý nghĩa khi giảm thời gian trong cùng điều kiện, không làm giảm tính đúng, bảo mật hoặc khả năng quan sát.

## 24. Đặt performance budget và theo dõi regression

Sau khi có baseline, nhóm có thể đặt ngưỡng thời gian theo loại workload. Ví dụ, init warm cache dưới 30 giây, no-op plan dưới 90 giây hoặc apply sandbox cho một thay đổi nhỏ dưới 5 phút. Các ngưỡng phải dựa trên dữ liệu thực tế và không dùng chung cho mọi repository.

Trong CI, có thể lưu thời gian các stage và cảnh báo khi median/p95 vượt ngưỡng trong nhiều lần chạy liên tiếp. Tránh fail pipeline vì một lần chậm đơn lẻ nếu môi trường có biến động bình thường; kết hợp số lần vi phạm, mức regression và loại thay đổi.

Theo dõi theo thời gian:

- Init cold/warm cache.
- Refresh-only plan và no-op plan.
- Plan có thay đổi theo số action.
- Apply theo loại resource và môi trường.
- Lock wait và API throttling.
- Tỷ lệ thất bại/retry.

Khi Terraform/provider version thay đổi, chạy lại benchmark đại diện trước khi rollout rộng để phát hiện regression sớm.

## 25. Ví dụ báo cáo benchmark

Một báo cáo ngắn có thể trình bày:

| Giai đoạn | Baseline median | Sau thay đổi median | Chênh lệch | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Init warm | 18 s | 7 s | -61% | Bật plugin cache trên runner |
| Refresh-only plan | 72 s | 70 s | -3% | Gần như không đổi; API latency là phần lớn |
| No-op plan | 78 s | 75 s | -4% | Giảm nhẹ theo refresh |
| Saved-plan apply | 240 s | 238 s | -1% | Provisioning service chi phối |

Số liệu chỉ minh họa cách trình bày. Một báo cáo thực cần nêu số lần chạy, median/p95, cache condition, commit, Terraform/provider version, runner và workload. Không ghi nhận phần trăm cải thiện nếu số mẫu hoặc điều kiện không đủ để so sánh.

## 26. Checklist trước khi tối ưu Terraform performance

- [ ] Đã xác định rõ đang đo init, refresh, plan hay apply.
- [ ] Đã cố định commit, Terraform/provider version, runner và backend.
- [ ] Đã tách cold cache và warm cache.
- [ ] Đã đo nhiều lần và ghi median/p95 cùng lỗi/throttling.
- [ ] Plan có refresh được phân biệt với refresh-only và no-refresh diagnostic.
- [ ] Apply execution được đo bằng saved plan khi cần tách khỏi plan time.
- [ ] Đã ghi số resource, data source, module và action count.
- [ ] Đã quan sát runner CPU/RAM/disk/network.
- [ ] Đã kiểm tra backend lock wait và state read/write latency.
- [ ] Đã kiểm tra provider API latency, retry, rate limit và cloud provisioning.
- [ ] Đã xem dependency graph và các dependency không cần thiết.
- [ ] Thay đổi `-parallelism`, cache hoặc state được thử từng yếu tố trong sandbox.
- [ ] Không dùng `-refresh=false`, `-target` hoặc tắt locking để che vấn đề.
- [ ] Debug log và saved plan được bảo vệ như dữ liệu nhạy cảm.
- [ ] Có baseline, performance budget và tiêu chí rollback/regression.

## 27. Kết luận

Muốn tối ưu Terraform có căn cứ, trước tiên phải đo riêng thời gian `init`, refresh, `plan` và `apply`. Init chủ yếu liên quan backend, provider/module download và cache; refresh phụ thuộc provider API; plan còn tính dependency graph và biểu thức; apply chịu ảnh hưởng provisioning, concurrency, retry, state lock và backend write. Refresh thường nằm bên trong plan/apply nên cần tránh cộng trùng thời gian.

Hãy giữ điều kiện benchmark nhất quán, đo cold/warm cache, lặp lại nhiều lần và so sánh median/p95 cùng số resource/action. Kết hợp wall-clock với Terraform log, backend metrics, cloud audit/event và runner utilization để xác định bottleneck. Chỉ sau khi có bằng chứng mới thử cache, mirror, điều chỉnh parallelism, đơn giản hóa graph hoặc tách state. Không đánh đổi refresh, locking, checksum hay bảo mật artifact để có một con số thời gian đẹp hơn. Một tối ưu tốt phải cải thiện hiệu năng mà vẫn giữ tính đúng, khả năng phục hồi và độ tin cậy của quy trình triển khai.
