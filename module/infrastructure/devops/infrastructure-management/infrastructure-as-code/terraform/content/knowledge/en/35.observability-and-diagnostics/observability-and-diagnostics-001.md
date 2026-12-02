# Đọc diagnostic của Terraform và tách lỗi cú pháp, kiểu, provider, API

Terraform phát hiện lỗi ở nhiều giai đoạn: đọc HCL, cài provider, validate, plan, refresh, gọi API và cập nhật state. Chẩn đoán đúng cần xác định cả giai đoạn thất bại lẫn thành phần phát sinh lỗi.

Lỗi cú pháp thường được phát hiện khi parser đọc HCL. Lỗi kiểu liên quan tới type constraint, expression, null, unknown hoặc input. Lỗi provider có thể đến từ source/version, plugin, configuration hoặc schema. Lỗi API xảy ra khi provider gửi request tới dịch vụ và nhận phản hồi như AccessDenied, NotFound, quota, conflict, throttling hoặc timeout.

## 1. Phân loại theo giai đoạn

~~~mermaid
flowchart TD
    A["Read HCL"] --> B["Parse"]
    B --> C["Init providers"]
    C --> D["Validate schema and types"]
    D --> E["Plan and refresh"]
    E --> F["Provider API calls"]
    F --> G["Apply and update state"]
~~~

| Giai đoạn | Hoạt động | Diagnostic thường gặp |
|---|---|---|
| Parse | Đọc block và expression | Syntax |
| Init | Tải module/provider, khởi tạo backend | Source, version, registry, backend |
| Validate | Kiểm tra cấu trúc, reference, schema | Type, reference, unsupported argument |
| Plan/refresh | Đánh giá expression, đọc data source/resource | Type runtime, provider, API |
| Apply | Tạo/cập nhật/xóa resource | Provider, API, permission, quota |
| State | Đọc/ghi state và lock | Backend, lock, state consistency |

Giai đoạn cho biết khi nào lỗi xuất hiện; nguồn phát sinh cho biết lỗi đến từ Terraform Core, HCL/type system, provider plugin, backend hay dịch vụ API. Ví dụ “plan / provider gọi API / HTTP 403” hữu ích hơn thông báo chung “Terraform lỗi”.

## 2. Đọc cấu trúc diagnostic

Một diagnostic thường có severity, summary, detail và vị trí cấu hình. Ví dụ:

~~~text
Error: Unsupported argument

  on main.tf line 18, in resource "aws_instance" "app":
  18:   instance_class = "t3.small"

An argument named "instance_class" is not expected here.
~~~

Hãy ghi nhận:

- Severity: Error hoặc Warning.
- Summary: nhãn ngắn của vấn đề.
- Detail: giải thích nguyên nhân.
- Source range: file, dòng, cột hoặc block.
- Context: module path, resource address và input.
- Phase: lệnh đang chạy khi lỗi xuất hiện.

Vị trí diagnostic thường là nơi Terraform phát hiện vấn đề, không nhất thiết là nơi tạo nguyên nhân đầu tiên. Một local có thể phụ thuộc vào variable sai từ root module; lần ngược input và module call khi vị trí được chỉ ra chưa giải thích được nguyên nhân.

## 3. Lỗi cú pháp HCL

Lỗi cú pháp xảy ra khi parser không thể biến HCL thành cấu trúc hợp lệ. Dấu hiệu thường gặp gồm thiếu/thừa ngoặc, chuỗi không đóng dấu nháy, expression sai cấu trúc, block không hợp lệ hoặc ký tự không được hỗ trợ.

Ví dụ thiếu ngoặc đóng:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
}
~~~

Parser có thể chỉ lỗi ở cuối file vì nó chưa tìm thấy block đóng. Khi dòng được báo không hợp lý, kiểm tra các dòng trước đó và block bao quanh.

Quy trình xử lý:

1. Kiểm tra dấu ngoặc và dấu nháy.
2. Kiểm tra expression hoặc collection ngay trước vị trí lỗi.
3. Sửa cấu trúc HCL.
4. Chạy terraform fmt -check -recursive.
5. Chạy terraform validate.

Formatter không thay thế parser và không sửa mọi lỗi cú pháp. Sai tên argument hoặc sai type là lỗi khác, dù cấu hình vẫn có thể parse được.

## 4. Lỗi kiểu dữ liệu và expression

Lỗi type xuất hiện khi giá trị không phù hợp type constraint hoặc kiểu mà argument/function yêu cầu. Một số lỗi được phát hiện trong validate; lỗi phụ thuộc input hoặc giá trị runtime có thể chỉ xuất hiện trong plan.

Ví dụ:

~~~hcl
variable "instance_count" {
  type = number
}
~~~

Nếu truyền chuỗi không thể chuyển thành số, Terraform báo input không hợp lệ. Kiểm tra nguồn giá trị: -var, -var-file, TF_VAR_*, default, module input hoặc expression.

Các lỗi thường gặp:

- Map/object thiếu attribute bắt buộc hoặc field sai kiểu.
- List/set/tuple không đúng shape.
- Function nhận argument sai kiểu hoặc định dạng.
- Truy cập attribute không tồn tại hoặc index không hợp lệ.
- Giá trị null được dùng ở nơi cần giá trị cụ thể.
- Unknown value được dùng ở nơi Terraform cần biết trước.

Ví dụ object constraint:

~~~hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    public     = bool
  }))
}
~~~

Mỗi value phải có cidr_block kiểu string và public kiểu bool. Không dựa vào chuyển đổi ngầm giữa chuỗi "true" và boolean true.

### 4.1. null và unknown

null biểu thị không có giá trị hoặc bỏ qua argument tùy ngữ cảnh. Unknown là giá trị chưa biết cho tới khi resource được tạo hoặc đọc. Hai trạng thái này khác nhau.

Khi gặp lỗi expression, kiểm tra type, giá trị thực tế, null, unknown, giới hạn toán học và dependency graph. Dùng try, coalesce hoặc conditional expression khi chúng phản ánh đúng logic mong muốn; không dùng để che input sai.

### 4.2. Reference và module boundary

Các diagnostic như undeclared variable/resource, unsupported attribute, invalid index hoặc invalid reference thường chỉ ra tên hoặc namespace sai.

Resource trong child module không tự xuất hiện trong root module. Nếu root module cần ID, child module phải export output rồi root module tham chiếu module.<name>.<output>. Kiểm tra module source, inputs, outputs và provider mapping.

## 5. Lỗi provider

Provider là plugin kết nối Terraform với dịch vụ. Lỗi provider có thể xảy ra khi cài plugin, nạp schema, cấu hình provider hoặc thực hiện resource operation.

### 5.1. Source, version và lock file

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Vấn đề thường gặp: sai source address, version constraint không thỏa mãn, lock file/platform không phù hợp, registry hoặc mirror không truy cập được, plugin tải lỗi hoặc version không tương thích.

~~~bash
terraform init -lockfile=readonly
terraform providers
terraform providers schema -json
~~~

Không dùng terraform init -upgrade như bước đầu tiên; lệnh này có thể cập nhật provider selection và làm thay đổi bối cảnh tái hiện lỗi. Providers cho biết module nào yêu cầu provider; schema JSON giúp kiểm tra resource type, attribute và block theo version đang cài.

### 5.2. Schema error và provider configuration error

Unsupported argument/attribute, thiếu required argument hoặc block sai cấu trúc thường là schema/config validation trước khi gọi API. Ví dụ dùng instance_class trong aws_instance thay vì instance_type là schema mismatch.

Invalid provider configuration có thể liên quan region, endpoint, credential chain, provider alias hoặc providers map khi gọi child module. Xác minh alias được ánh xạ tường minh cho module cần dùng.

### 5.3. Plugin crash

Plugin không phản hồi, process kết thúc bất thường hoặc provider trả kết quả không nhất quán có thể liên quan provider bug, version, platform, process bị dừng, API response bất thường hoặc concurrency. Thu thập Terraform/provider version, OS/architecture, resource address và log; tái hiện với version đã pin và cấu hình tối thiểu.

## 6. Lỗi API của dịch vụ

Lỗi API xuất hiện khi provider gửi request tới dịch vụ và nhận phản hồi thất bại. Ví dụ:

~~~text
Error: creating instance: operation error Compute: CreateInstance,
https response error StatusCode: 403,
RequestID: req-example,
api error AccessDenied: not authorized to perform this action
~~~

HCL có thể hợp lệ và schema đúng, nhưng principal thực thi không có quyền.

| Dấu hiệu | Hướng điều tra |
|---|---|
| Unauthorized / AccessDenied / 401 / 403 | Identity, role, policy, permission boundary |
| NotFound / 404 | ID, account, region, dependency, eventual consistency |
| InvalidParameter / 400 | Giá trị API, service constraint, provider config |
| Conflict / 409 | Resource đã tồn tại, thao tác đồng thời, trạng thái không hợp lệ |
| Throttling / 429 | Rate limit, retry, concurrency |
| Timeout / 5xx | Network, endpoint, service health, request ID |
| QuotaExceeded / LimitExceeded | Quota theo account, region, service và capacity |

HTTP status không thống nhất giữa mọi dịch vụ; ưu tiên error code và detail từ provider/API.

### 6.1. Permission denied

1. Ghi operation và resource address.
2. Xác định principal, account/project và region.
3. Kiểm tra action/resource scope trong policy.
4. Kiểm tra explicit deny, permission boundary, SCP hoặc condition.
5. Chỉ bổ sung quyền tối thiểu cần thiết.
6. Tái hiện trong cùng identity.

Không cấp administrator toàn account chỉ để làm pipeline chạy qua. Identity truy cập backend/state có thể khác identity của provider dùng để plan hoặc apply.

### 6.2. Not found, quota và throttling

NotFound có thể do ID sai, account/region sai, resource bị xóa ngoài Terraform, dependency chưa sẵn sàng hoặc eventual consistency. Kiểm tra ID, principal, endpoint và thời điểm trước khi thêm delay tùy tiện.

Quota thường phụ thuộc account, region, zone hoặc loại dịch vụ. Kiểm tra quota hiện tại, usage và headroom. Với throttling, xem số request đồng thời, retry behavior, request ID và job khác đang thay đổi cùng account. Giảm concurrency hoặc điều chỉnh retry theo tài liệu provider; không lặp apply khi điều kiện chưa thay đổi.

## 7. Phân biệt lỗi theo lệnh Terraform

| Lệnh | Phạm vi | Giới hạn |
|---|---|---|
| terraform fmt | Format HCL | Không xác nhận type, provider hoặc API |
| terraform init | Backend, module, provider installation | Cài được provider không chứng minh API credential hợp lệ |
| terraform validate | Cú pháp, reference, schema | Không chứng minh API sẽ chấp nhận resource |
| terraform plan | Expression, refresh, data source, proposed changes | Có thể chưa phát hiện lỗi chỉ xuất hiện khi apply |
| terraform apply | Thực thi thay đổi | Có thể thành công một phần trước khi thất bại |
| terraform providers schema -json | Schema provider đã cài | Không kiểm tra API permission hay service health |

Nếu init thất bại, phân biệt backend, module, provider source/version, registry/network và lock file. Nếu validate thất bại, tập trung HCL/type/reference/schema. Plan có thể gọi API khi refresh hoặc đọc data source. Apply có thể tạo một phần resource rồi thất bại; không giả định rollback tự động.

Sau apply failure, kiểm tra state và remote resources trước khi thử lại. Khi nguyên nhân được xử lý, tạo plan mới; không sửa state bằng tay nếu chưa hiểu trạng thái thực tế.

## 8. Quy trình triage có thể lặp lại

### Bước 1 — Ghi bối cảnh

Ghi commit SHA, working directory/root module, Terraform CLI version, provider versions/lock file, backend identity/workspace/state key, environment/account/region, lệnh thất bại/exit code, resource address, file/dòng và request ID nếu có. Không ghi secret, token, private key hoặc nội dung state vào ticket.

### Bước 2 — Đọc diagnostic đầy đủ

Lưu summary, detail, source range và operation. Nếu output bị cắt, lấy lại phần thiếu trong môi trường kiểm soát.

### Bước 3 — Phân loại

Chọn syntax/HCL, type/expression/reference, provider installation/config/schema/plugin, backend/state/lock, API/service hoặc environment/toolchain. Nếu chưa chắc, ghi chưa phân loại và thu hẹp theo giai đoạn.

### Bước 4 — Tạo giả thuyết có thể kiểm tra

Ví dụ: argument không có trong schema version đang khóa; CI dùng role khác local; input subnet_ids rỗng ở production; API rate limit do nhiều resource chạy song song. Mỗi giả thuyết cần một phép kiểm tra cụ thể.

### Bước 5 — Kiểm tra ít rủi ro trước

Ưu tiên đọc cấu hình, version, schema, identity và plan. Không bắt đầu bằng apply, destroy, state rm, force unlock hoặc nâng cấp dependency.

### Bước 6 — Thay đổi một yếu tố

Giữ diff nhỏ. Không đồng thời nâng Terraform, nâng provider, đổi backend và sửa HCL vì sẽ khó xác định nguyên nhân.

### Bước 7 — Chạy lại đúng bước

Syntax/type: validate. Provider installation: init. API read: plan với đúng identity. Apply failure: xác minh state và cloud trước khi tạo plan mới.

### Bước 8 — Ghi kết quả

Ghi nguyên nhân gốc, bằng chứng, thay đổi, version, môi trường và cách xác minh. Nếu chưa tìm ra, ghi điều đã loại trừ và thông tin còn thiếu.

## 9. Các lệnh chẩn đoán hữu ích

~~~bash
terraform version
terraform providers
terraform providers schema -json
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
terraform plan -input=false -out=tfplan
terraform show tfplan
terraform state show 'aws_instance.application'
terraform console
~~~

Chọn lệnh theo giả thuyết. Init với backend=false hữu ích khi cần cài provider/module để validate mà không khởi tạo backend remote; runner vẫn có thể cần truy cập registry/module source. Plan có thể refresh resource hoặc gọi data source nên cần đúng backend, workspace, input và identity. Saved plan là artifact nhạy cảm.

Terraform console giúp đánh giá expression trong context đã init. Không nhập secret hoặc expression có thể in dữ liệu nhạy cảm ra terminal/log.

## 10. JSON diagnostics và log

Lệnh terraform validate -json có thể xuất format_version, valid, error_count, warning_count và diagnostics. Mỗi diagnostic thường có severity, summary, detail và source range/snippet. Kiểm tra schema output của Terraform version đang dùng trước khi viết parser.

terraform show -json tfplan chuyển saved plan thành JSON data structure để scanner/policy engine phân tích; nó khác UI stream khi chạy plan ở chế độ JSON. Cả hai dạng có thể chứa giá trị nhạy cảm. Không in toàn bộ JSON ra log; giới hạn ACL và retention.

### 10.1. Bật log có kiểm soát

~~~bash
TF_LOG=TRACE
TF_LOG_PATH=terraform-trace.log
terraform plan
~~~

TRACE có nhiều chi tiết nhất và chỉ nên bật trong thời gian điều tra ngắn. Một số phiên bản hỗ trợ TF_LOG_CORE và TF_LOG_PROVIDER; kiểm tra tài liệu CLI đang dùng trước khi dựa vào chúng.

Log có thể chứa URL, endpoint, resource attributes, account identifiers, request metadata hoặc dữ liệu nhạy cảm tùy provider. Giữ bản gốc ở nơi hạn chế quyền, tạo bản đã redact trước khi chia sẻ, che token/password/private key/cookie/authorization header, giữ request ID và error code nếu được phép, rồi xóa artifact debug theo retention.

## 11. Tách lỗi provider, backend và API

| Thành phần | Ví dụ lỗi | Hướng kiểm tra |
|---|---|---|
| Backend | Không đọc được state object | Bucket/container, key, identity, network |
| State lock | Không lấy được lock | Lock record, process đang chạy, backend permission |
| Provider installation | Không tải được plugin | Registry, source, version, mirror |
| Provider schema | Unsupported argument | Resource type và schema version |
| Provider configuration | Thiếu region/alias/credential | Provider block và identity |
| Resource API | AccessDenied hoặc quota | Principal, policy, request ID, quota |

Backend quản lý state; provider quản lý tài nguyên dịch vụ. Cả hai có thể dùng cloud credentials nhưng quyền và endpoint khác nhau. Nếu init thất bại ở backend, chưa nên sửa resource block. Nếu init thành công nhưng plan không đọc được cloud resource, điều tra provider identity và API.

Không force unlock chỉ để vượt lỗi lock. Xác minh process đang giữ lock và state có đang được cập nhật hay không.

## 12. Ví dụ triage API AccessDenied

Giả sử terraform plan không thể đọc subnet và diagnostic có operation DescribeSubnet, status 403, request ID và AccessDenied.

1. Phân loại đây là API read failure, không phải syntax/type.
2. Ghi data source/resource address, operation, request ID và timestamp.
3. Xác định role, account và region mà CI thực sự sử dụng.
4. Kiểm tra action đọc subnet, resource scope, explicit deny và permission boundary.
5. Bổ sung đúng quyền tối thiểu nếu policy xác nhận thiếu quyền.
6. Tái hiện với cùng commit, backend, workspace, input và identity.

Tên operation và error code thực tế phụ thuộc provider. Không đưa token hoặc policy chứa thông tin nhạy cảm vào báo cáo công khai.

## 13. Tái hiện lỗi mà không đổi bối cảnh

Khi so sánh local và CI, đối chiếu commit SHA, Terraform CLI, provider versions/lock file, module source/revision, root module, variable files, environment variables, backend/state key/workspace, account/region/principal, OS/architecture và thời điểm dịch vụ.

Không dùng plan cũ sau khi state thay đổi. Không thay provider version giữa hai lần thử nếu mục tiêu là xác định nguyên nhân ban đầu.

Nếu cần cấu hình tối thiểu, giữ lại đúng resource type, input và provider configuration liên quan trong nhánh/thư mục thử nghiệm được phép. Không sao chép secret hoặc state production; dùng giá trị giả và resource an toàn.

## 14. Các thao tác cần thận trọng

- terraform init -upgrade có thể cập nhật provider/module selection.
- terraform apply có thể thay đổi hạ tầng.
- terraform destroy xóa resource được state quản lý.
- terraform state rm bỏ resource khỏi state nhưng không xóa remote object.
- terraform import thay đổi state ownership.
- terraform force-unlock giải phóng lock và có thể gây ghi state đồng thời nếu lock vẫn hợp lệ.

Khi mục tiêu chỉ là đọc diagnostic, ưu tiên lệnh read-only và validate. Nếu cần apply để xác minh, review plan, identity, backend và approval theo quy trình môi trường.

## 15. Báo cáo lỗi cho nhóm vận hành

Một ticket hữu ích nên có:

| Trường | Nội dung |
|---|---|
| Summary | Diagnostic summary |
| Phase | init / validate / plan / apply |
| Category | syntax / type / provider / API / backend |
| Source | File, line, module hoặc resource address |
| Context | Commit, root module, environment |
| Toolchain | Terraform CLI, provider version |
| API detail | Operation, error code, request ID |
| Identity | Principal/account đã redact |
| Evidence | Log excerpt đã loại secret |
| Hypothesis | Nguyên nhân đang kiểm tra |
| Action | Thay đổi hoặc phép kiểm tra |
| Result | Kết quả tái hiện |

Không đưa raw state, plan JSON hoặc trace log vào ticket công khai. Dùng artifact có quyền truy cập hạn chế nếu cần điều tra sâu.

## 16. Checklist chẩn đoán Terraform

- [ ] Đã ghi lệnh và giai đoạn thất bại.
- [ ] Đã đọc toàn bộ summary, detail và source range.
- [ ] Đã ghi commit SHA và working directory.
- [ ] Đã xác định Terraform CLI và provider versions.
- [ ] Đã phân biệt syntax với type/reference.
- [ ] Đã kiểm tra provider source, lock file và schema nếu liên quan.
- [ ] Đã xác định provider alias và module mapping.
- [ ] Đã phân biệt backend credentials với provider credentials.
- [ ] Đã xác định account/project, region và principal.
- [ ] Đã ghi operation, error code và request ID nếu là API error.
- [ ] Đã kiểm tra quota, rate limit và eventual consistency khi phù hợp.
- [ ] Đã thu thập log có kiểm soát và redact dữ liệu nhạy cảm.
- [ ] Đã tái hiện với cùng commit, input, state và identity.
- [ ] Đã thay đổi từng yếu tố và ghi lại kết quả.
- [ ] Đã tạo plan mới sau khi state thay đổi.
- [ ] Đã xác minh nguyên nhân gốc trước khi apply hoặc sửa state.

## 17. Ghi nhớ

Diagnostic của Terraform cần được đọc theo giai đoạn và nguồn phát sinh. Lỗi syntax là vấn đề parse HCL; lỗi type/expression liên quan giá trị và cấu trúc dữ liệu; lỗi provider có thể nằm ở source, version, plugin, configuration hoặc schema; lỗi API xuất hiện khi provider gọi dịch vụ và nhận phản hồi thất bại.

Dùng fmt, init, validate, providers, providers schema, plan và state inspection đúng mục đích. Validate không chứng minh API sẽ chấp nhận resource; provider schema error khác API error; backend/state error khác provider operation error. Khi cần trace, bật log trong thời gian ngắn, bảo vệ và redact dữ liệu nhạy cảm.

Quy trình triage tốt ghi lại commit, input, provider, backend, workspace, environment, identity và request ID; kiểm tra giả thuyết với thay đổi nhỏ; tạo plan mới nếu state đã thay đổi. Chỉ thực hiện apply, import, state modification hoặc force unlock khi đã xác định tác động và có phê duyệt phù hợp.
