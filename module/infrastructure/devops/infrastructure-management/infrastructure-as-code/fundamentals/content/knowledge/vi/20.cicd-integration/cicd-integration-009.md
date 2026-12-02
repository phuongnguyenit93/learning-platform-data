# Tách lỗi hạ tầng, lỗi cấu hình và lỗi của hệ thống CI/CD

Khi một pipeline Infrastructure as Code (IaC) thất bại, thông báo lỗi thường xuất hiện ở cùng một giao diện CI/CD nhưng nguyên nhân có thể nằm ở những lớp rất khác nhau. Runner có thể không khởi động; cấu hình Terraform có thể sai; credential của workload identity có thể không được cấp; cloud API có thể từ chối yêu cầu do quota; hoặc dịch vụ vừa triển khai có thể không khỏe sau khi apply.

Nếu chỉ nhìn thấy trạng thái `failed` rồi chạy lại toàn bộ pipeline, nhóm có thể lặp lại một lỗi cấu hình cố định, che mất bằng chứng hoặc vô tình thực hiện lại thao tác đã thành công một phần. Cách xử lý tốt hơn là xác định lỗi thuộc lớp nào, pipeline đang ở giai đoạn nào, bằng chứng nào xác nhận giả thuyết và đội nào có thể xử lý nguyên nhân.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, việc phân loại lỗi giúp quy trình CI/CD dễ vận hành và phục hồi hơn. Bài viết tập trung phân biệt ba miền lỗi: lỗi của hệ thống CI/CD, lỗi cấu hình IaC và lỗi từ hạ tầng/nền tảng đích; đồng thời hướng dẫn thu thập bằng chứng, triage, retry và khôi phục an toàn.

## 1. Ba miền lỗi chính

Một cách phân loại thực tế là xác định thành phần nào không thực hiện được trách nhiệm của nó.

| Miền lỗi | Thành phần gặp vấn đề | Ví dụ điển hình | Nhóm thường phối hợp xử lý |
|---|---|---|---|
| Hệ thống CI/CD | Source checkout, runner, queue, artifact, secret injection, workflow engine | Runner không nhận job, artifact không tải được, workflow syntax sai | CI/CD platform hoặc developer platform |
| Cấu hình IaC | HCL, biến, module, provider configuration, backend declaration, policy | Thiếu biến, sai type, resource argument không hợp lệ, module source sai | IaC/module owner hoặc service team |
| Hạ tầng/nền tảng đích | Cloud API, quota, IAM/RBAC, network, service health, resource lifecycle | Hết quota, API throttling, permission denied ở cloud, subnet không còn IP | Cloud/platform owner hoặc service owner |

Ba miền có thể liên quan nhau. Ví dụ, job apply không nhận được quyền có thể do secret/identity binding trong CI/CD, trust policy ở cloud IAM hoặc sai audience trong cấu hình OIDC. Cần tìm điểm đầu tiên mà hành vi khác với kỳ vọng, không phân loại chỉ dựa vào tên lỗi.

## 2. Phân loại theo giai đoạn pipeline

Giai đoạn pipeline cung cấp manh mối đầu tiên. Một lỗi ở bước checkout thường khác với lỗi xảy ra khi Terraform gọi cloud API trong apply.

| Giai đoạn | Việc pipeline đang làm | Nhóm nguyên nhân thường gặp |
|---|---|---|
| Trigger và queue | Nhận sự kiện, kiểm tra điều kiện, xếp lịch | Workflow trigger sai, branch filter, concurrency group, quyền khởi chạy |
| Checkout | Lấy repository và submodule | Token Git, branch/ref không tồn tại, repository permission, mạng runner |
| Runner setup | Chuẩn bị máy, image, CLI và cache | Runner unavailable, image pull lỗi, disk đầy, tool version không có |
| Dependency init | Tải provider/module và khởi tạo backend | Registry/network, lock file, source/version, credential backend |
| Format/validate/lint | Kiểm tra mã và policy tĩnh | Syntax, schema, variable declaration, lint/policy violation |
| Plan | Đọc state, refresh và tính thay đổi | Backend/state, provider auth, data source, quota lookup, config/variable |
| Approval | Chờ người hoặc policy chấp thuận | Protected environment, reviewer permission, approval expired |
| Apply | Gọi API để tạo/cập nhật/xóa tài nguyên | Cloud IAM, quota, API error, dependency, conflict, timeout |
| Post-deploy | Kiểm tra dịch vụ và ghi nhận kết quả | Health check, routing, DNS, application readiness, monitoring |

Giai đoạn giúp khoanh vùng, nhưng không đủ để kết luận. Ví dụ, `terraform init` có thể thất bại vì runner không truy cập được registry (CI/network), vì module source sai (cấu hình), hoặc vì token registry hết hạn (credential/identity). Cần đọc log và kiểm tra nguồn lỗi thực tế.

## 3. Dấu hiệu của lỗi hệ thống CI/CD

Lỗi CI/CD thường xảy ra trước khi Terraform bắt đầu làm việc với cấu hình hoặc trước khi có lời gọi đến cloud API.

### Runner và môi trường thực thi

Các dấu hiệu gồm:

- job ở trạng thái queued lâu bất thường hoặc runner không nhận job;
- runner bị mất kết nối, hết disk hoặc không đủ tài nguyên;
- container image không pull được;
- shell, executable hoặc CLI không tồn tại trong PATH;
- job bị kill do timeout hoặc giới hạn tài nguyên của runner;
- cache hỏng khiến dependency hoặc binary không được khôi phục đúng.

Kiểm tra trạng thái runner, image, tài nguyên máy, log khởi tạo job và khả năng tái hiện bằng một job không chạy Terraform. Nếu nhiều repository cùng gặp lỗi ở cùng runner pool hoặc thời điểm, khả năng sự cố nằm ở nền tảng CI/CD tăng lên.

### Workflow, trigger và quyền của pipeline

Workflow có thể không chạy hoặc chạy sai job do:

- trigger filter không khớp branch/tag/event;
- cú pháp YAML hoặc expression sai;
- protected branch/environment không cho phép nguồn chạy;
- token của CI không đủ quyền checkout hoặc tải artifact;
- concurrency group giữ job ở trạng thái chờ hoặc hủy pending job theo chính sách;
- pipeline artifact hết hạn hoặc không được publish.

Lỗi workflow thường có thể xác nhận bằng log orchestration trước khi xem Terraform output. Kiểm tra event payload, ref, job dependency, permission của token và lịch sử runner.

### Artifact và secret injection

Nếu plan artifact không được publish/download hoặc job không nhận được secret, đây có thể là lỗi ở CI/CD integration. Hãy kiểm tra:

- artifact path và tên có khớp giữa job tạo và job dùng không;
- artifact đã hết hạn hoặc bị policy retention xóa chưa;
- job có quyền đọc artifact của workflow trước không;
- secret có được expose cho đúng branch/environment không;
- protected variable có bị bỏ qua vì job chạy từ fork hoặc context không tin cậy không;
- workload identity token có được phát hành cho job hay không.

Không in secret ra log để xác minh. Chỉ kiểm tra sự hiện diện, metadata, scope hoặc trạng thái xác thực; không hiển thị giá trị bí mật.

## 4. Dấu hiệu của lỗi cấu hình IaC

Lỗi cấu hình thường có thể tái hiện khi chạy cùng phiên bản toolchain và cùng đầu vào, kể cả trong môi trường sandbox.

### Lỗi cú pháp và schema

Ví dụ:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
  missing_value =
}
```

Biểu thức chưa hoàn chỉnh làm parser báo lỗi trước khi cần tạo tài nguyên. Những lỗi tương tự có thể được phát hiện bằng `terraform fmt -check`, `terraform validate` hoặc editor diagnostics.

Lỗi schema có thể xuất hiện khi dùng argument không tồn tại, thiếu thuộc tính bắt buộc hoặc truyền sai kiểu. Nguyên nhân có thể là viết sai tên thuộc tính, dùng provider version khác dự kiến hoặc tham khảo tài liệu của phiên bản provider khác.

### Biến và module input

Một cấu hình có thể hợp lệ về cú pháp nhưng plan thất bại vì:

- thiếu biến bắt buộc;
- giá trị biến sai kiểu hoặc không qua validation;
- biến môi trường bị đặt sai tên;
- module source hoặc version không tồn tại;
- truyền sai input/output giữa các module;
- giá trị mặc định không phù hợp với môi trường đích.

So sánh biến đầu vào thực tế với contract của module, kiểm tra `*.tfvars` và biến pipeline theo môi trường. Không đưa secret vào log để tìm lỗi; kiểm tra nguồn cấp và quyền đọc secret bằng metadata hoặc phép xác thực an toàn.

### Provider và backend configuration

Các lỗi như provider alias không được cấu hình, region sai, backend key trỏ nhầm state hoặc provider constraint không tương thích thường thuộc cấu hình/toolchain của IaC. Tuy nhiên, thông báo xác thực cũng có thể chỉ ra credential hoặc quyền ở nền tảng.

Kiểm tra theo thứ tự:

1. phiên bản Terraform CLI đang chạy;
2. provider source/version và `.terraform.lock.hcl`;
3. provider alias, region/account và module provider mapping;
4. backend type, bucket/container, key và workspace;
5. biến đầu vào và cấu hình môi trường;
6. danh tính thực thi được cấp cho job.

Không chạy `terraform init -upgrade` như phản xạ để sửa mọi lỗi init. Nâng provider có thể thay đổi dependency và hành vi plan; chỉ cập nhật khi đã xác định constraint/lock file là nguyên nhân và có review.

## 5. Dấu hiệu của lỗi hạ tầng hoặc nền tảng đích

Lỗi hạ tầng xuất hiện khi cấu hình và pipeline đã đến bước tương tác với cloud/API nhưng nền tảng không thể hoặc không cho phép thực hiện yêu cầu.

### Permission và identity trên cloud

Các thông báo `AccessDenied`, `Forbidden`, `AuthorizationFailed` hoặc tương đương có thể xuất phát từ:

- role của pipeline thiếu action cần thiết;
- resource scope trong policy không bao gồm tài nguyên;
- trust policy không cho phép workload identity assume role;
- permission boundary, SCP hoặc policy tổ chức chặn thao tác;
- token hết hạn hoặc credential thuộc account/project khác;
- resource policy từ chối principal.

Để phân loại chính xác, kiểm tra danh tính thực tế mà provider đang dùng, account/project/tenant, action bị từ chối, resource ARN/ID và policy evaluation log nếu nền tảng cung cấp. Không cấp quyền administrator tạm thời chỉ để xem lỗi có biến mất hay không.

### Quota, capacity và giới hạn dịch vụ

Các lỗi quota hoặc capacity thường có thông báo cụ thể như quota exceeded, insufficient capacity, limit reached hoặc service limit. Chúng có thể phụ thuộc region, instance family, account và thời điểm.

Kiểm tra quota hiện tại, capacity của vùng, tài nguyên đang dùng và yêu cầu của plan. Cách xử lý có thể là giảm phạm vi, chọn loại tài nguyên/vùng khác đã được phê duyệt hoặc yêu cầu tăng quota qua quy trình nền tảng.

### API, mạng và dịch vụ phụ thuộc

Những lỗi như timeout, DNS resolution, TLS handshake, connection reset, throttling hoặc 5xx có thể đến từ:

- runner không có route đến API endpoint;
- proxy/firewall/DNS của môi trường runner;
- cloud API đang suy giảm hoặc rate limit;
- service endpoint hoặc dependency chưa sẵn sàng;
- eventual consistency sau khi tạo tài nguyên;
- lỗi kết nối đến backend state hoặc registry.

Hãy phân biệt lỗi mạng từ runner đến registry/backend với lỗi API của cloud provider. Cả hai có thể biểu hiện thành timeout nhưng thuộc owner và cách xử lý khác nhau.

### Resource conflict và trạng thái thực tế

Cloud có thể từ chối tạo tài nguyên vì tên đã tồn tại, IP đã được sử dụng, dependency chưa xóa xong hoặc tài nguyên bị khóa bởi một thao tác khác. Một số lỗi là dấu hiệu drift hoặc ownership không rõ, không phải sự cố tạm thời.

Kiểm tra resource ID, trạng thái thực tế, state và lịch sử thay đổi trước khi retry. Không xóa tài nguyên cùng tên hoặc import vào state khi chưa xác định owner.

## 6. Ma trận phân loại lỗi và bằng chứng

Ma trận dưới đây hỗ trợ triage ban đầu. Nó không thay thế log chi tiết hoặc kiểm tra môi trường.

| Triệu chứng | Miền nghi ngờ | Bằng chứng cần thu thập | Hành động đầu tiên |
|---|---|---|---|
| Job queued, không có runner log | CI/CD | Runner pool status, queue time, event/job ID | Kiểm tra runner và concurrency group |
| Checkout repository thất bại | CI/CD/source access | Repository URL/ref, token scope, checkout log | Xác minh ref và quyền checkout |
| Terraform executable không tồn tại | CI/CD/tool setup | Runner image, PATH, setup step | Sửa image/setup và pin tool version |
| `terraform fmt` hoặc `validate` thất bại | IaC config | File, line, diagnostic, CLI/provider version | Sửa cú pháp/schema/contract |
| Module/provider không tải được | Config hoặc CI/network | Source/ref, lock file, registry response, DNS/network log | Xác minh source/version và đường truy cập |
| Backend không tìm thấy state key | Backend/config hoặc nền tảng | Backend config, workspace, object key, access log | Xác minh đúng môi trường và state location |
| Assume role/OIDC thất bại | Identity config hoặc CI/CD | Issuer, audience, subject claims, trust policy, job context | So sánh claims và trust rule; không log token |
| Cloud API trả AccessDenied | Hạ tầng/IAM | Principal, denied action, resource ID, policy evaluation | Điều chỉnh đúng quyền hoặc resource policy |
| Quota/capacity exceeded | Hạ tầng | Region, resource type, quota usage, provider error code | Đánh giá quota/capacity và phương án thay thế |
| API throttling/5xx | Hạ tầng/API | Request ID, timestamp, status code, retry-after | Kiểm tra service health và retry có backoff nếu an toàn |
| Saved plan stale | State/concurrency | State serial/version, pipeline history, plan metadata | Dừng apply và tạo plan mới để review |
| Apply timeout, kết quả không rõ | Hạ tầng hoặc runner | Job log, cloud operation ID, state, resource status | Không retry ngay; kiểm tra thao tác đã hoàn tất đến đâu |
| Apply thành công nhưng health check lỗi | Runtime/service | Deployment output, health endpoint, logs, metrics | Triage dịch vụ và dependency sau triển khai |

## 7. Quy trình triage có hệ thống

Khi pipeline thất bại, dùng một quy trình nhất quán để giảm phỏng đoán.

### Bước 1: Xác định phạm vi và thời điểm

Ghi nhận:

- pipeline/job/run ID và thời điểm bắt đầu/kết thúc;
- repository, commit SHA, branch/tag và workflow version;
- môi trường, account/project, region, workspace và backend key;
- Terraform CLI, provider version và runner image;
- bước đầu tiên thất bại và exit code;
- thay đổi gần nhất, job chạy song song hoặc thao tác thủ công liên quan.

Không bắt đầu bằng cách chỉ đọc dòng cuối cùng của log. Lỗi gốc thường xuất hiện trước khi pipeline báo tổng kết `failed`.

### Bước 2: Xác định failure boundary

Hỏi: job đã khởi chạy chưa? Terraform đã chạy chưa? Provider đã gọi API cloud chưa? Có request ID hoặc operation ID từ nền tảng không?

- Nếu runner chưa khởi chạy, điều tra CI/CD platform.
- Nếu Terraform dừng ở parse/validate, điều tra cấu hình IaC/toolchain.
- Nếu provider đã gửi request và nhận lỗi, điều tra identity/quota/API/resource.
- Nếu apply kết thúc nhưng health check lỗi, điều tra dịch vụ sau triển khai.

### Bước 3: Thu thập bằng chứng tối thiểu cần thiết

Thu thập log job, diagnostic Terraform, provider error code, request ID, backend/workspace metadata, state version/serial và trạng thái tài nguyên. Ghi lại thời điểm và múi giờ để đối chiếu với audit log của cloud và CI/CD.

Không đưa state, plan, token, private key hoặc giá trị secret vào ticket/log không được bảo vệ. Nếu cần chia sẻ log, che thông tin nhạy cảm nhưng giữ lại error code, resource ID cần thiết và correlation ID theo chính sách.

### Bước 4: Đưa ra giả thuyết có thể kiểm chứng

Ví dụ: “Job plan không truy cập được backend vì workload identity không được trust policy chấp nhận” là giả thuyết có thể kiểm tra bằng subject/audience claim và log backend. “Terraform bị lỗi” quá rộng và không chỉ ra bằng chứng cần tìm.

Chỉ thay đổi một yếu tố tại một thời điểm nếu có thể, rồi chạy lại bước kiểm tra nhỏ nhất đủ xác nhận giả thuyết. Tránh thay credential, provider version, backend và cấu hình cùng lúc vì sẽ mất khả năng xác định nguyên nhân.

### Bước 5: Chuyển đúng owner và giữ nguyên ngữ cảnh

Nếu lỗi thuộc CI/CD platform, chuyển job ID, runner pool, thời điểm và bước lỗi cho platform owner. Nếu lỗi thuộc module/config, chuyển commit, file/line, diagnostic và input contract cho IaC owner. Nếu lỗi thuộc cloud, chuyển request ID, principal, resource ID, region và provider error code cho cloud owner.

Không gửi secret hoặc toàn bộ state khi bàn giao. Người nhận cần đủ bằng chứng để truy vết nhưng không cần giá trị bí mật.

## 8. Retry, rerun và rollback khác nhau

Ba hành động này thường bị nhầm lẫn:

- **Retry:** thử lại một thao tác thất bại, thường do lỗi tạm thời.
- **Rerun:** chạy lại một phần hoặc toàn bộ workflow.
- **Rollback:** thực hiện thay đổi có chủ đích để đưa dịch vụ/tài nguyên về trạng thái trước hoặc trạng thái an toàn.

Chạy lại pipeline không phải rollback. Nếu apply đã tạo một phần tài nguyên trước khi timeout, rerun có thể tiếp tục hoặc tạo xung đột tùy state và provider. Cần kiểm tra trạng thái thật trước khi quyết định.

### Khi nào retry có thể phù hợp?

Retry có thể phù hợp khi:

- API trả throttling hoặc lỗi tạm thời và có hướng dẫn retry;
- kết nối registry/backend gián đoạn ngắn;
- runner gặp lỗi hạ tầng tạm thời trước khi Terraform thực hiện thay đổi;
- job đọc-only có thể chạy lại mà không gây tác động.

Nên dùng exponential backoff, jitter và giới hạn số lần thử. Nếu provider trả `Retry-After`, tôn trọng thời gian được chỉ định khi có thể.

### Khi nào không nên retry tự động?

- lỗi cú pháp, schema hoặc validation;
- policy deny hoặc approval chưa có;
- permission denied cần điều chỉnh IAM;
- quota/capacity cần thay đổi điều kiện;
- saved plan stale;
- resource conflict hoặc drift chưa được hiểu;
- apply timeout mà chưa xác định thao tác đã hoàn tất hay chưa.

Những trường hợp này cần điều tra hoặc plan mới, không phải lặp lại cùng lệnh.

## 9. Xử lý lỗi trong từng giai đoạn Terraform

### Init thất bại

Kiểm tra provider/module source, version constraint, lock file, registry access, backend config và credential. Phân biệt không tải được provider do network với provider source/ref không tồn tại. Chỉ chạy `init -upgrade` khi có chủ đích cập nhật dependency và review lock file.

### Validate thất bại

Đọc diagnostic file/line, kiểm tra cú pháp, schema, type và reference. Đây thường là lỗi cấu hình có thể sửa mà không cần credential cloud. Không cấp quyền apply để xử lý lỗi validate.

### Plan thất bại

Kiểm tra backend, state, workspace, provider identity, biến, data source và quyền đọc API. Nếu plan có nhiều thay đổi bất ngờ, dừng trước apply và kiểm tra drift, commit và input. Không coi một plan thành công là approval cho thay đổi.

### Apply thất bại

Xác định provider request cuối cùng, resource address, operation ID và state hiện tại. Có thể cloud đã hoàn tất thao tác dù runner không nhận được response. Kiểm tra tài nguyên thực tế trước khi retry; sau đó tạo plan mới để xác định bước tiếp theo.

### Post-deploy check thất bại

Apply có thể thành công về mặt IaC nhưng ứng dụng không khỏe vì DNS, route, firewall, secret, database migration hoặc dependency chưa sẵn sàng. Kiểm tra health endpoint, log ứng dụng, metric và các dịch vụ phụ thuộc. Quyết định rollback hoặc roll-forward dựa trên tác động dịch vụ, không chỉ exit code của Terraform.

## 10. Ví dụ: OIDC assume role thất bại

Một pipeline production chạy `terraform plan` và nhận lỗi không thể assume role. Không nên cấp access key administrator để “thử nhanh”. Hãy xác định lỗi ở ranh giới nào:

1. Kiểm tra job có được phép yêu cầu OIDC token không.
2. Xác nhận workflow chạy từ repository, branch và environment nào.
3. Kiểm tra issuer và audience được yêu cầu có khớp trust policy không.
4. Kiểm tra subject claim có khớp điều kiện repository/branch/environment không.
5. Xác nhận role ARN và account đích đúng với môi trường.
6. Kiểm tra log STS/federation và thời điểm token được phát hành.

Nếu job không được cấp token, vấn đề có thể nằm ở cấu hình CI/CD permission. Nếu token được phát hành nhưng trust policy từ chối subject, vấn đề nằm ở identity federation giữa CI và cloud. Nếu assume role thành công nhưng API sau đó trả AccessDenied, cần kiểm tra permission policy của role đối với action/resource cụ thể.

## 11. Ví dụ: apply timeout nhưng tài nguyên đã được tạo

Pipeline gửi yêu cầu tạo database. Cloud API nhận request và bắt đầu tạo, nhưng runner timeout trước khi nhận kết quả. Job báo failed trong khi database có thể đã tồn tại hoặc vẫn đang ở trạng thái provisioning.

Quy trình an toàn:

1. Không chạy lại apply ngay.
2. Lấy request/operation ID và kiểm tra trạng thái operation trên cloud.
3. Tìm database bằng resource ID/name trong đúng account và region.
4. Kiểm tra Terraform state xem resource address đã được ghi nhận chưa.
5. Nếu tài nguyên tồn tại nhưng state chưa ghi, xác định vì sao và dùng import/reconciliation theo quy trình phù hợp.
6. Chạy plan mới để biết Terraform dự kiến làm gì.
7. Chỉ tiếp tục sau khi owner xác nhận trạng thái và tác động.

Nếu tạo trùng database, nhóm có thể phát sinh chi phí và rủi ro dữ liệu. Nếu xóa một database đang provisioning mà không kiểm tra dependency, có thể làm sự cố nghiêm trọng hơn.

## 12. Ghi log và quan sát pipeline

Để phân loại lỗi nhanh, log cần có ngữ cảnh thống nhất và có thể liên kết giữa CI/CD với cloud.

Nên ghi nhận:

- pipeline, job và run ID;
- commit SHA, workflow version và environment;
- runner ID/image và phiên bản toolchain;
- Terraform command/phase và exit code;
- workspace/backend scope, không ghi credential;
- provider request ID, cloud operation ID và error code;
- thời điểm bắt đầu/kết thúc, retry count và timeout;
- trạng thái resource sau thao tác;
- người phê duyệt và danh tính workload đã thực thi.

Có thể dùng correlation ID hoặc metadata run ID để liên kết log giữa CI/CD, provider và cloud audit. Hãy đồng bộ thời gian runner và hệ thống log để đối chiếu sự kiện chính xác.

### Bảo vệ dữ liệu log

Log có thể vô tình chứa biến, command argument, state excerpt hoặc secret. Cần:

- tắt debug output có thể in credential khi không cần;
- mask secret theo cơ chế của CI/CD nhưng không dựa hoàn toàn vào masking;
- tránh `set -x` cho script xử lý secret;
- không in toàn bộ plan/state vào log công khai;
- giới hạn người đọc artifact và log production;
- đặt retention theo chính sách và lưu audit ở nơi khó bị sửa/xóa.

## 13. Thiết kế pipeline để lỗi dễ phân loại

Một pipeline tốt chia bước rõ, trả exit code đúng và ghi kết quả riêng cho từng giai đoạn.

Ví dụ cấu trúc logic:

```yaml
stages:
  - source_and_setup
  - static_checks
  - plan
  - policy_and_review
  - apply
  - verify

jobs:
  static_checks:
    commands:
      - terraform fmt -check -recursive
      - terraform init -backend=false -lockfile=readonly
      - terraform validate

  plan:
    needs: [static_checks]
    commands:
      - terraform init -lockfile=readonly
      - terraform plan -out=tfplan

  apply:
    needs: [policy_and_review]
    protected_environment: production
    commands:
      - terraform apply tfplan

  verify:
    needs: [apply]
    commands:
      - run_service_health_checks
```

Đây là pseudocode, không phải cú pháp của một nền tảng CI cụ thể. Workflow thật cần cấu hình syntax đúng cho GitHub Actions, GitLab CI, Azure DevOps hoặc Jenkins; đồng thời cần artifact protection, approval, identity, concurrency và policy.

### Giữ riêng kết quả từng lớp

Thay vì một script dài trả về lỗi chung, pipeline nên tách job/step để xác định rõ:

- setup/runner failure;
- source/dependency failure;
- format/validate failure;
- plan/backend/provider failure;
- policy/approval failure;
- apply/cloud API failure;
- post-deploy health failure.

Không bắt lỗi rồi trả exit code 0 để pipeline tiếp tục như thể thành công. Nếu một bước không thể đánh giá, cần thể hiện rõ `unknown` hoặc `not evaluated`, không chuyển thành `pass`.

## 14. Runbook và tiêu chí đóng incident

Mỗi loại lỗi thường gặp nên có runbook ngắn với các mục:

1. Triệu chứng và thông báo thường gặp.
2. Bước pipeline và hệ thống có khả năng liên quan.
3. Bằng chứng cần thu thập.
4. Kiểm tra an toàn trước khi retry hoặc sửa.
5. Owner/escalation path.
6. Hướng khắc phục và điều kiện rollback.
7. Cách xác minh sau khắc phục.
8. Cách cập nhật incident record và bài học kinh nghiệm.

Incident chỉ nên đóng khi:

- nguyên nhân đã được xác định hoặc có giả thuyết được chấp nhận cùng hành động giảm thiểu;
- trạng thái Terraform state và tài nguyên thực tế đã được đối chiếu;
- dịch vụ đạt health check cần thiết;
- pipeline có thể chạy lại theo quy trình bình thường;
- quyền/credential tạm thời đã được thu hồi hoặc điều chỉnh;
- bằng chứng và thay đổi khắc phục được ghi nhận.

Nếu chưa xác định được nguyên nhân gốc, vẫn có thể khôi phục dịch vụ và đóng sự cố vận hành theo quy trình tổ chức, nhưng cần tạo follow-up có owner và thời hạn để tiếp tục điều tra.

## 15. Những lỗi thường gặp khi xử lý pipeline

| Cách xử lý sai | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Rerun toàn bộ pipeline ngay | Có thể lặp thao tác apply đã thành công một phần | Kiểm tra state và tài nguyên trước retry |
| Cấp quyền admin để xử lý AccessDenied | Che mất thiếu quyền cụ thể và mở rộng blast radius | Xác định principal/action/resource bị từ chối |
| Nâng provider để sửa lỗi bất kỳ | Có thể tạo thay đổi schema và plan mới | Xác định dependency là nguyên nhân trước khi upgrade |
| Xóa state hoặc lock khi job lỗi | Có thể làm mất liên kết quản lý hoặc tạo concurrent writer | Xác minh tiến trình và backend trước thao tác state |
| Bỏ qua lỗi policy để pipeline chạy tiếp | Có thể đưa cấu hình rủi ro vào production | Xử lý rule hoặc ngoại lệ qua quy trình phê duyệt |
| Coi timeout là cloud không thực hiện thao tác | Tài nguyên có thể đã tạo hoặc đang provisioning | Tra cứu operation ID và trạng thái resource |
| In toàn bộ environment/state vào log | Có thể làm lộ secret | Mask, giới hạn log và chỉ ghi metadata cần thiết |
| Gộp mọi lỗi thành `deployment failed` | Khó xác định owner và nguyên nhân | Tách failure phase và error domain |

## 16. Quy trình thực hành đề xuất

Khi một pipeline IaC thất bại, hãy thực hiện:

1. Ghi nhận run ID, commit, môi trường, workspace và bước đầu tiên thất bại.
2. Xác định Terraform đã chạy chưa và provider đã gọi cloud API chưa.
3. Phân loại sơ bộ lỗi CI/CD, cấu hình IaC hoặc hạ tầng/nền tảng đích.
4. Thu thập log, diagnostic, error code, request ID, state metadata và trạng thái tài nguyên.
5. Kiểm tra secret/identity an toàn, không in giá trị bí mật.
6. Đưa ra giả thuyết có thể kiểm chứng và chuyển đúng owner.
7. Chỉ retry lỗi tạm thời sau khi xác nhận thao tác an toàn; dùng backoff và giới hạn số lần.
8. Với lỗi cấu hình hoặc policy, sửa nguyên nhân và chạy lại kiểm tra phù hợp.
9. Với apply không rõ kết quả, kiểm tra cloud operation, state và resource trước khi tiếp tục.
10. Sau khắc phục, tạo plan mới khi cần, review, apply có kiểm soát và xác minh dịch vụ.
11. Ghi nhận nguyên nhân, hành động và cập nhật runbook/monitoring.

## 17. Tự kiểm tra

Một pipeline production thất bại ở các tình huống khác nhau. Hãy xác định miền lỗi và bằng chứng cần thu thập:

- Runner không nhận job trong khi các workflow khác cũng bị queued: kiểm tra lớp nào?
- `terraform validate` báo thiếu argument: ai cần sửa và có cần cloud credential không?
- `terraform init` không tải được provider: làm sao phân biệt source sai với registry/network lỗi?
- OIDC token được phát hành nhưng cloud từ chối assume role: cần kiểm tra claim và policy nào?
- Cloud API trả quota exceeded: đây có phải lỗi cú pháp IaC không?
- Apply timeout nhưng resource có thể đã được tạo: vì sao không rerun ngay?
- Saved plan stale sau khi pipeline khác apply: cần tạo lại artifact và review ra sao?
- Apply thành công nhưng health check thất bại: cần kiểm tra những dependency runtime nào?

Phân loại đúng lỗi giúp nhóm xử lý tại đúng lớp, chuyển đúng owner và tránh các thao tác khắc phục làm tăng tác động. Khi pipeline lưu đủ ngữ cảnh, tách rõ từng giai đoạn và có quy tắc retry an toàn, sự cố IaC trở nên dễ điều tra, phục hồi và phòng ngừa hơn.
