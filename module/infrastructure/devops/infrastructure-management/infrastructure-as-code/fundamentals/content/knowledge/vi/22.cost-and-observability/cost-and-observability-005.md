# Theo dõi nhật ký thực thi, sự kiện API và thay đổi cấu hình

Khi hạ tầng được quản lý bằng Infrastructure as Code (IaC), một lần `terraform apply` chỉ là một phần của câu chuyện vận hành. Nhóm còn cần biết ai đã khởi chạy thay đổi, pipeline nào đã thực thi, provider đã gọi API nào, nền tảng trả kết quả gì và cấu hình tài nguyên thực tế đã thay đổi ra sao. Nếu chỉ lưu dòng cuối “Apply complete”, rất khó điều tra khi tài nguyên bị thay đổi ngoài dự kiến, API thất bại giữa chừng hoặc state không còn khớp với hạ tầng.

Theo dõi nhật ký thực thi, sự kiện API và lịch sử thay đổi cấu hình giúp tạo dấu vết xuyên suốt từ commit đến tài nguyên đang chạy. Các nguồn dữ liệu này phục vụ điều tra sự cố, kiểm toán, phát hiện drift và xác định trách nhiệm. Trong module **DEVOPS_IAC_FUNDAMENTALS**, chúng bổ sung cho mô hình desired state, dependency graph và Terraform state bằng bằng chứng về những gì thực sự đã diễn ra.

## Ba loại bằng chứng cần phân biệt

Ba loại dữ liệu thường được dùng cùng nhau nhưng trả lời các câu hỏi khác nhau:

| Loại dữ liệu | Cho biết điều gì? | Ví dụ |
| --- | --- | --- |
| Nhật ký thực thi IaC | Công cụ và pipeline đã chạy lệnh nào, ở phiên bản và ngữ cảnh nào, kết quả ra sao? | CI job log, Terraform output, provider debug log |
| Sự kiện API/audit | Danh tính nào đã gọi API nào, vào thời điểm nào, trên tài nguyên nào và kết quả gì? | AWS CloudTrail, Azure Activity Log, Google Cloud Audit Logs |
| Lịch sử thay đổi cấu hình | Thuộc tính tài nguyên đã chuyển từ giá trị nào sang giá trị nào, khi nào và theo dõi được qua các phiên bản nào? | AWS Config history, Azure Change Analysis, inventory/configuration history |

Ví dụ, pipeline log có thể cho biết commit `a1b2c3` đã chạy Terraform trên production. Audit event cho biết role của pipeline đã gọi API cập nhật security group. Lịch sử cấu hình cho biết ingress rule đã thay đổi từ CIDR nội bộ sang một phạm vi rộng hơn. Khi ghép các bằng chứng này, nhóm có thể xác định thay đổi bắt nguồn từ pipeline nào và tác động thực tế là gì.

Không nguồn nào tự nó trả lời mọi câu hỏi. Terraform plan mô tả thay đổi dự kiến; audit log ghi nhận hoạt động API; configuration history phản ánh trạng thái hoặc khác biệt cấu hình mà dịch vụ theo dõi được. Cần liên kết chúng bằng định danh, thời gian và ngữ cảnh triển khai.

## Nhật ký thực thi IaC

### Nhật ký CI/CD

CI/CD là nguồn quan trọng để biết thay đổi bắt đầu từ đâu. Mỗi lần chạy nên lưu tối thiểu:

- Repository, branch, commit SHA và pull request liên quan.
- Run ID, job ID, workflow và working directory.
- Người khởi chạy hoặc danh tính sự kiện kích hoạt.
- Môi trường, account/project, region, workspace và backend/state key.
- Phiên bản Terraform, provider và module.
- Lệnh đã chạy, thời điểm bắt đầu/kết thúc và mã thoát.
- Plan artifact, policy report, approval và kết quả apply.
- Kết quả test sau triển khai và liên kết đến dashboard/incident nếu có.

Thông tin này giúp trả lời: lần chạy nào đã tạo plan, ai phê duyệt, artifact nào được apply và bước nào thất bại? Nếu log chỉ có output lệnh mà thiếu commit hoặc môi trường, việc truy ngược thay đổi về mã nguồn sẽ khó tin cậy.

### Terraform output và mức log chi tiết

Terraform hiển thị các hành động và kết quả trong terminal. Khi cần điều tra sâu, có thể bật log chẩn đoán bằng biến môi trường `TF_LOG` và ghi ra file qua `TF_LOG_PATH`:

```bash
export TF_LOG=INFO
export TF_LOG_PATH=terraform-debug.log

terraform plan
```

Terraform hỗ trợ các mức log như `TRACE`, `DEBUG`, `INFO`, `WARN` và `ERROR` theo phiên bản/công cụ. Log chi tiết hơn có thể giúp tìm nguyên nhân provider, plugin hoặc giao tiếp với API gặp lỗi. Tuy nhiên, log debug/trace có thể chứa giá trị cấu hình, request metadata hoặc dữ liệu nhạy cảm. Chỉ bật khi cần, giới hạn quyền đọc, bảo vệ artifact và tắt sau khi điều tra.

Không đưa `terraform-debug.log`, state hoặc plan vào repository công khai. Nếu cần chia sẻ log cho nhóm hỗ trợ, hãy kiểm tra và loại bỏ credential, token, secret, địa chỉ nội bộ hoặc thông tin nhạy cảm theo chính sách trước khi chuyển.

### Ghi nhận kết quả từng bước

Một log vận hành hữu ích không chỉ chứa dòng “success” hoặc “failed”. Với mỗi bước quan trọng, nên ghi:

| Trường | Ví dụ |
| --- | --- |
| `run_id` | `iac-prod-20261202-0042` |
| `commit_sha` | `a1b2c3...` |
| `environment` | `production` |
| `workspace` | `production-network` |
| `operation` | `terraform-apply` |
| `resource_address` | `aws_security_group.api` |
| `started_at` / `finished_at` | Timestamp có múi giờ hoặc UTC |
| `result` | `success`, `failed`, `cancelled` |
| `exit_code` | `0`, `1` hoặc quy ước cụ thể của lệnh |
| `artifact_id` | Định danh saved plan/report |

Đây là các trường metadata đề xuất, không phải schema bắt buộc của Terraform. Có thể lưu chúng trong CI job summary, structured log hoặc hệ thống quản lý release. Không đưa giá trị secret vào các trường này.

## Sự kiện API và audit log

### Vì sao cần ghi nhận hoạt động API?

Provider IaC thường gọi API của nền tảng để đọc, tạo, cập nhật hoặc xóa tài nguyên. Audit log giúp xác định:

- Principal hoặc service identity nào thực hiện thao tác.
- API action/method nào đã được gọi.
- Tài nguyên hoặc phạm vi nào bị tác động.
- Thời điểm, source IP hoặc user agent nếu nền tảng cung cấp.
- Request ID, operation ID hoặc correlation ID.
- Kết quả thành công, bị từ chối, timeout hoặc lỗi.
- Một số tham số request/response được nền tảng lưu theo chính sách.

Audit log đặc biệt hữu ích khi cần phân biệt thay đổi do Terraform pipeline, thao tác console, script thủ công hay một dịch vụ tự động khác. Tuy nhiên, không phải mọi API call đều được ghi lại với cùng mức chi tiết; cần bật đúng loại event và phạm vi logging của nền tảng.

### AWS CloudTrail

AWS CloudTrail ghi nhận hoạt động API trong tài khoản AWS. Một số loại sự kiện quan trọng:

- **Management events:** thao tác trên control plane như tạo, sửa hoặc xóa nhiều loại tài nguyên quản trị.
- **Data events:** thao tác trên data plane đối với các tài nguyên được hỗ trợ, ví dụ truy cập object trong S3 hoặc invoke một số dịch vụ. Data events cần cấu hình phạm vi phù hợp và có thể phát sinh chi phí.
- **Insights events:** phát hiện một số mẫu hoạt động API bất thường theo cấu hình và điều kiện dịch vụ.

Ví dụ, sự kiện `AuthorizeSecurityGroupIngress` có thể giúp điều tra thay đổi ingress rule. Sự kiện này cần được đối chiếu với principal, request parameters, event time và kết quả API. CloudTrail Event History hỗ trợ tra cứu management events trong khoảng thời gian dịch vụ cung cấp; với nhu cầu lưu trữ và truy vấn dài hạn, tổ chức thường cấu hình trail hoặc event data store phù hợp.

Không giả định CloudTrail tự ghi mọi thao tác dữ liệu của mọi dịch vụ. Xác định resource type cần theo dõi, bật data events nếu cần và kiểm tra chi phí/khối lượng log trước khi triển khai rộng.

### Azure Activity Log và resource logs

Azure Activity Log ghi lại các sự kiện ở lớp quản lý subscription, chẳng hạn thao tác tạo, cập nhật hoặc xóa resource, thay đổi role assignment và một số sự kiện dịch vụ. Có thể dùng Activity Log để xác định caller, operation, resource ID, thời gian và trạng thái.

Activity Log khác với resource logs/diagnostic logs. Resource logs ghi chi tiết hoạt động bên trong một dịch vụ hoặc data plane khi loại dịch vụ đó hỗ trợ và diagnostic settings đã được cấu hình để chuyển log đến đích phù hợp. Ví dụ, để điều tra truy cập dữ liệu hoặc hoạt động bên trong một dịch vụ, Activity Log có thể chưa đủ.

### Google Cloud Audit Logs

Google Cloud Audit Logs có các nhóm log chính:

- **Admin Activity:** hoạt động thay đổi cấu hình hoặc metadata quản trị; nhiều loại được ghi tự động.
- **Data Access:** hoạt động đọc/ghi dữ liệu; cần xem xét cấu hình bật, quyền truy cập và chi phí lưu trữ.
- **System Event:** thao tác do hệ thống Google Cloud thực hiện trên tài nguyên.
- **Policy Denied:** yêu cầu bị từ chối do vi phạm policy hoặc quyền.

Khi điều tra, hãy kiểm tra service, method, principal, resource name, timestamp, status và metadata liên quan. Quyền xem Data Access logs có thể bị giới hạn; nhóm vận hành cần được cấp quyền theo nguyên tắc tối thiểu.

### So sánh nhanh các nền tảng

| Nền tảng | Audit/control-plane | Dữ liệu dịch vụ hoặc cấu hình |
| --- | --- | --- |
| AWS | CloudTrail management events | CloudTrail data events, AWS Config history, CloudWatch/service logs |
| Azure | Azure Activity Log | Diagnostic/resource logs, Change Analysis, Azure Monitor |
| Google Cloud | Cloud Audit Logs Admin Activity/System Event/Policy Denied | Data Access logs, Cloud Logging, Cloud Asset Inventory |

Tên dịch vụ và loại log có thể thay đổi theo nền tảng và loại tài nguyên. Trước khi dựa vào một nguồn cho yêu cầu kiểm toán, cần xác nhận loại sự kiện được ghi mặc định, loại nào cần bật thêm, thời gian lưu và phạm vi tài nguyên được hỗ trợ.

## Lịch sử thay đổi cấu hình và phát hiện drift

Audit log cho biết hành động đã xảy ra; configuration history giúp nhìn thấy thuộc tính hoặc trạng thái đã thay đổi. Hai loại dữ liệu này bổ sung cho nhau.

Ví dụ, audit event có thể ghi nhận một principal gọi API cập nhật security group, nhưng configuration history cho thấy chính xác rule nào đã thêm hoặc xóa. Một công cụ inventory có thể so sánh snapshot cấu hình theo thời gian để phát hiện khác biệt.

Các ví dụ dịch vụ:

- **AWS Config:** ghi nhận cấu hình tài nguyên được hỗ trợ, lưu configuration items và có thể đánh giá compliance bằng Config Rules. Phạm vi resource type và độ chi tiết phụ thuộc recorder, region và cấu hình tài khoản.
- **Azure Change Analysis:** cung cấp thông tin về thay đổi thuộc tính resource được hỗ trợ, giúp truy vết thay đổi trong Azure Resource Manager và một số dịch vụ tích hợp.
- **Google Cloud Asset Inventory:** cung cấp inventory và lịch sử thay đổi tài sản theo khả năng, phạm vi và thời gian lưu của dịch vụ; có thể kết hợp audit logs để điều tra actor và API method.

### So sánh desired state, state và thực tế

Trong Terraform có ba góc nhìn cần phân biệt:

1. **Configuration:** trạng thái mong muốn được khai báo trong mã.
2. **Terraform state:** binding và các thuộc tính mà Terraform lưu để quản lý resource.
3. **Remote reality:** trạng thái tài nguyên mà provider/API đọc được từ nền tảng.

Một plan có thể phát hiện drift trong phạm vi provider đọc được bằng cách so sánh state với remote reality, rồi so sánh kết quả với configuration. Audit log và configuration history bổ sung bối cảnh: ai đã làm thay đổi, thay đổi diễn ra lúc nào và giá trị nào bị tác động.

Không phải mọi thay đổi đều là drift ngoài ý muốn. Một thay đổi có thể đã được phê duyệt nhưng chưa được cập nhật vào mã; hoặc một controller chuyên dụng được chỉ định là owner của một số thuộc tính. Cần xác định nguồn sở hữu cấu hình trước khi remediation.

## Liên kết các nguồn bằng correlation

Để nối CI run với API event và configuration change, nên sử dụng các định danh chung khi nền tảng cho phép:

- Commit SHA và pull request ID.
- CI run ID, workflow/job ID.
- Environment, account/project, region và workspace/state key.
- Principal/role/session name của pipeline.
- Resource address trong Terraform và remote resource ID.
- API request ID hoặc operation ID.
- Timestamp theo UTC hoặc timestamp có offset rõ ràng.
- Plan artifact digest và policy report ID.

Ví dụ, pipeline có thể sử dụng role session name chứa run ID, hoặc gắn tag deployment/run ID vào tài nguyên nếu nền tảng và quy ước cho phép. Khi audit event ghi lại principal/session name và resource ID, người điều tra có thể tìm ngược về CI run tương ứng.

Không phải mọi provider đều cho phép truyền custom correlation ID vào API request. Nếu không có một ID chung, dùng tổ hợp thời gian, principal, resource ID, request ID và CI metadata. Đảm bảo đồng hồ runner và hệ thống log được đồng bộ; sai lệch thời gian có thể khiến việc nối sự kiện trở nên khó khăn.

## Ví dụ điều tra thay đổi security group ngoài kế hoạch

Giả sử một ứng dụng production bất ngờ không truy cập được API nội bộ. Terraform repository không có commit thay đổi gần thời điểm sự cố và lần apply gần nhất thành công.

Một quy trình điều tra có thể thực hiện:

1. **Xác định tài nguyên bị ảnh hưởng:** lấy security group ID, VPC, region và workload sử dụng nó.
2. **Kiểm tra lịch sử cấu hình:** xem ingress/egress rule nào thay đổi, giá trị trước và sau, thời điểm thay đổi.
3. **Tra audit event:** tìm API action cập nhật security group, principal, source IP, request ID và kết quả.
4. **Đối chiếu CI/CD:** tìm run ID tương ứng, commit SHA, workflow và danh tính role của pipeline.
5. **Kiểm tra Terraform state/plan:** xác định mã và state có biết thay đổi đó không; tạo plan mới trong điều kiện an toàn.
6. **Xác định owner và ý định:** liên hệ nhóm sở hữu nếu thay đổi do thao tác khẩn cấp hoặc công cụ khác thực hiện.
7. **Khôi phục có kiểm soát:** nếu thay đổi không được phép, review plan và áp dụng cấu hình chuẩn hoặc thực hiện remediation theo incident runbook.
8. **Xác minh sau khắc phục:** kiểm tra kết nối, log, metric và trạng thái policy.

Kết hợp ba nguồn có thể cho kết quả như sau:

| Nguồn | Phát hiện |
| --- | --- |
| CI/CD log | Không có pipeline apply tại thời điểm sự cố; lần chạy gần nhất thuộc commit cũ |
| Audit log | Một principal người dùng gọi API cập nhật security group lúc 10:42 UTC |
| Configuration history | Rule cho phép nguồn kết nối nội bộ đã bị xóa trong cùng thời điểm |
| Terraform plan mới | Terraform đề xuất khôi phục rule theo cấu hình trong Git |
| Integration test | Kết nối từ workload thất bại trước remediation và thành công sau remediation |

Các bằng chứng này giúp xác định thay đổi ngoài pipeline và xác minh việc khắc phục. Nếu audit event không đủ chi tiết hoặc configuration history chưa được bật trước sự cố, có thể không khôi phục được toàn bộ thông tin quá khứ. Logging cần được thiết kế trước khi sự cố xảy ra.

## Tổ chức log có cấu trúc và dễ truy vấn

Log có cấu trúc giúp hệ thống tìm kiếm, lọc và tổng hợp thay vì phải phân tích văn bản tự do. Một bản ghi minh họa:

```json
{
  "timestamp": "2026-12-02T10:42:15Z",
  "event_type": "iac_apply",
  "run_id": "iac-prod-0042",
  "commit_sha": "a1b2c3d4",
  "environment": "production",
  "principal": "role/iac-deployer",
  "resource_address": "aws_security_group.api",
  "resource_id": "sg-0123456789abcdef0",
  "operation": "update",
  "result": "success",
  "api_request_id": "example-request-id"
}
```

Đây là schema minh họa do tổ chức có thể tự định nghĩa; không phải output mặc định của Terraform hay CloudTrail. Trong thực tế, `principal`, `resource_id` và request ID phải lấy từ nguồn thực tế; không tự tạo giá trị để làm đầy log. Tránh ghi request body hoặc response chứa secret.

Một số nguyên tắc thiết kế:

- Dùng timestamp có múi giờ, ưu tiên chuẩn hóa UTC.
- Đặt tên field nhất quán giữa các pipeline và môi trường.
- Phân biệt event time, ingestion time và operation completion time nếu nguồn cung cấp.
- Ghi rõ actor là user, workload identity hay service principal.
- Chuẩn hóa resource ID nhưng giữ nguyên ID gốc để tra cứu API.
- Gắn severity và result theo quy ước thống nhất.
- Dùng correlation ID để nối các sự kiện thuộc cùng một lần triển khai.
- Tách log kỹ thuật, audit log và metric; không dùng một loại thay thế cho loại khác.

## Lưu trữ, truy cập và bảo vệ nhật ký

Log thực thi và audit log có thể chứa thông tin về kiến trúc, tài khoản, endpoint, danh tính, hoạt động bảo mật hoặc dữ liệu nhạy cảm. Cần bảo vệ chúng như một phần của hệ thống quản trị hạ tầng.

Các kiểm soát nên cân nhắc:

- Gửi log quan trọng đến kho tập trung nằm ngoài vòng đời của runner.
- Giới hạn quyền xóa, sửa hoặc thay đổi cấu hình logging.
- Tách quyền tạo log, đọc log và quản trị retention.
- Bật mã hóa khi truyền và khi lưu theo yêu cầu tổ chức.
- Dùng retention phù hợp với mục đích vận hành, kiểm toán và quy định dữ liệu.
- Theo dõi việc tắt trail, recorder, diagnostic setting hoặc thay đổi retention.
- Bảo vệ plan, state, provider debug log và artifact vì có thể chứa secret.
- Kiểm tra quyền truy vấn log để người điều tra có đủ dữ liệu nhưng không mở rộng quyền không cần thiết.
- Lưu bản sao audit quan trọng ở account/project hoặc hệ thống logging có ranh giới quản trị độc lập nếu kiến trúc yêu cầu.

Không nên lưu mọi log vô thời hạn. Khối lượng audit/data events có thể lớn và phát sinh chi phí lưu trữ, truy vấn hoặc truyền dữ liệu. Xác định nguồn nào cần lưu dài hạn, nguồn nào chỉ cần thời gian ngắn và cách xóa an toàn khi hết retention.

## Cảnh báo dựa trên sự kiện và thay đổi cấu hình

Không nhất thiết phải chờ người vận hành mở dashboard để phát hiện thay đổi nhạy cảm. Có thể tạo cảnh báo khi xuất hiện sự kiện đáng chú ý:

- Có thao tác xóa hoặc sửa state backend, trail, audit sink hoặc logging configuration.
- Security group mở thêm ingress từ Internet.
- IAM role hoặc trust policy được thay đổi.
- Database hoặc storage bật public access.
- Resource production bị xóa hoặc thay thế ngoài cửa sổ thay đổi.
- Có thao tác API bị từ chối bất thường hoặc tần suất lỗi tăng.
- Một principal không quen thuộc thực hiện thao tác quản trị.
- Một tài nguyên quan trọng thay đổi nhiều lần trong khoảng thời gian ngắn.

Event-driven alert giúp giảm độ trễ phát hiện, còn scheduled scan/plan giúp tìm sai lệch mà sự kiện có thể bỏ sót. Kết hợp hai cách thường hiệu quả hơn chỉ dựa vào một nguồn.

### Phân biệt alert với remediation

Một cảnh báo chỉ thông báo rằng điều kiện đã xảy ra. Tự động khôi phục cấu hình là hành động khác và cần được thiết kế cẩn thận. Ví dụ, tự động đóng mọi ingress mới có thể làm gián đoạn một thay đổi khẩn cấp đã được phê duyệt. Trước khi bật remediation, cần xác định mức độ tin cậy của finding, phạm vi tài nguyên, owner, ngoại lệ và cách rollback.

Với thay đổi có thể ảnh hưởng production, nên bắt đầu bằng alert và ticket, sau đó owner xác nhận và dùng IaC để khôi phục trạng thái chuẩn qua quy trình review/approval. Chỉ tự động sửa những trường hợp có phạm vi rõ, hành vi đã kiểm thử và phương án phục hồi.

## Tích hợp log và audit với CI/CD

Một pipeline có thể tạo chuỗi sự kiện có thể truy vết:

```mermaid
flowchart TD
    A[Git commit và pull request] --> B[CI run metadata]
    B --> C[Validate, test và plan]
    C --> D[Policy report và approval]
    D --> E[Terraform apply]
    E --> F[Provider gọi API nền tảng]
    F --> G[Cloud audit event]
    E --> H[CI execution log]
    F --> I[Configuration history]
    G --> J[Central log platform]
    H --> J
    I --> J
    J --> K[Correlation và alert]
    K --> L[Điều tra, compliance và drift response]
```

Để chuỗi này hoạt động:

1. CI tạo run ID và ghi commit/environment metadata.
2. Pipeline dùng danh tính triển khai có thể nhận diện trong audit log.
3. Terraform output và plan artifact được lưu ở nơi có phân quyền.
4. Cloud audit trail được bật cho loại event cần theo dõi.
5. Configuration recorder/history được cấu hình cho resource quan trọng.
6. Log được chuyển đến kho tập trung và chuẩn hóa field.
7. Dashboard, query và alert liên kết run ID, principal, resource ID và timestamp.
8. Incident/runbook chỉ rõ cách tra cứu bằng chứng và người chịu trách nhiệm.

Pipeline không nên có quyền xóa hoặc sửa audit log của chính nó. Nếu cùng một danh tính vừa triển khai vừa có thể tắt trail hoặc xóa log, dấu vết có thể bị thay đổi bởi đối tượng đang được giám sát. Tách quyền và ranh giới quản trị giúp tăng độ tin cậy của bằng chứng.

## Dashboard và truy vấn phục vụ vận hành

Một dashboard IaC/operations có thể tập trung các câu hỏi:

- Có bao nhiêu lần apply theo môi trường và kết quả?
- Resource nào thay đổi nhiều lần hoặc bị thay đổi ngoài pipeline?
- API action nào thường thất bại hoặc bị từ chối?
- Principal nào thực hiện thay đổi production?
- Có thay đổi nào xảy ra ngoài maintenance window?
- Có khoảng thời gian nào audit/config recorder ngừng ghi dữ liệu?
- Drift finding nào chưa có owner hoặc chưa được xử lý?
- Chi phí logging, lưu trữ và truy vấn đang tăng như thế nào?

Nên xây dựng dashboard từ dữ liệu có nguồn gốc rõ ràng. Ví dụ, số lần apply thành công lấy từ CI/CD run metadata; số API mutation lấy từ audit logs; số resource drift lấy từ configuration compliance. Đừng cộng các event retry hoặc read-only API calls vào số lần thay đổi tài nguyên nếu mục tiêu dashboard là đếm mutation.

## Giới hạn của logging và observability

Logging tốt không có nghĩa là nhìn thấy mọi thứ:

- Một số API hoặc resource type không có đầy đủ audit/configuration history.
- Data access events có thể cần bật riêng và có thể phát sinh chi phí.
- Log có thể bị trễ, mất hoặc không đầy đủ khi sink gặp sự cố.
- API request thành công không nhất thiết có nghĩa operation bất đồng bộ đã hoàn tất.
- Audit log cho biết hành động, nhưng có thể không chứa toàn bộ giá trị cấu hình trước/sau.
- Configuration history có thể không xác định chính xác actor nếu không ghép với audit log.
- Terraform debug log có thể chứa thông tin nhạy cảm và không nên bật liên tục ở mức TRACE.
- Không có event không chứng minh không có thay đổi nếu logging chưa được bật hoặc phạm vi chưa bao phủ.
- Đồng hồ không đồng bộ làm khó việc đối chiếu thời gian giữa CI, cloud và hệ thống log.

Vì vậy, cần kiểm tra chính hệ thống logging: heartbeat/health của log delivery, trạng thái trail/recorder, ingestion delay, retention và cảnh báo khi nguồn dữ liệu ngừng hoạt động. Hệ thống giám sát audit cần được giám sát chính nó.

## Checklist triển khai theo dõi cho một module IaC

| Hạng mục | Câu hỏi cần xác nhận |
| --- | --- |
| CI metadata | Có commit, run ID, actor, environment và workspace không? |
| Terraform log | Có lưu output cần thiết và chỉ bật debug khi có lý do không? |
| Plan artifact | Có bảo vệ saved plan/JSON và gắn với approval không? |
| Cloud audit | Đã bật đúng management/data events cần thiết chưa? |
| Configuration history | Resource quan trọng có được recorder/history theo dõi không? |
| Identity | Có nhận diện được role/session của pipeline và người thao tác không? |
| Correlation | Có nối được CI run với API request và resource ID không? |
| Central storage | Log có được gửi đến nơi lưu tập trung, có retention và access control không? |
| Alerting | Có cảnh báo khi logging bị tắt hoặc có mutation nhạy cảm không? |
| Cost | Đã ước lượng chi phí event volume, storage và query chưa? |
| Incident response | Runbook có hướng dẫn tra cứu và lưu bằng chứng không? |
| Privacy/secrets | Log có tránh lộ token, secret và dữ liệu nhạy cảm không? |

## Ví dụ: theo dõi thay đổi một IAM role

Một pipeline Terraform thay đổi trust policy của IAM role dùng bởi workload production. Nhóm muốn xác minh thay đổi được thực hiện đúng và có thể truy vết.

Trước khi apply, PR lưu commit SHA, plan artifact và policy result. Reviewer xác nhận principal được phép assume role và scope của trust relationship. Khi apply, CI sử dụng role triển khai có session name chứa run ID nếu cơ chế identity cho phép. CloudTrail ghi nhận API mutation liên quan đến IAM role. Configuration history hoặc truy vấn IAM API xác nhận trust policy hiện tại. Hệ thống log tập trung nối event với principal, request ID, resource ARN và CI run.

Sau triển khai, nhóm chạy positive test để workload hợp lệ assume role và negative test để danh tính ngoài phạm vi bị từ chối. Nếu audit log cho thấy một principal khác sửa trust policy ngoài run tương ứng, alert tạo incident để owner điều tra. Khi cần khôi phục, nhóm cập nhật IaC và dùng plan/approval để đưa cấu hình về trạng thái mong muốn.

Chuỗi bằng chứng gồm:

1. PR/commit cho biết ý định thay đổi.
2. Saved plan cho biết Terraform dự kiến cập nhật trust policy.
3. Approval record xác nhận người có trách nhiệm đã review.
4. CI log xác nhận run và danh tính thực thi.
5. Audit event xác nhận API mutation và actor.
6. API/configuration inspection xác nhận trust policy sau thay đổi.
7. Positive/negative access test xác nhận hành vi quyền.

Không một mục đơn lẻ nào thay thế toàn bộ chuỗi. Ghép chúng lại mới tạo được bằng chứng đủ mạnh để điều tra và kiểm toán.

## Những sai lầm thường gặp

- **Chỉ lưu output cuối của Terraform.** Thiếu run ID, commit, actor và từng bước thực thi khiến khó truy vết.
- **Coi plan là audit log.** Plan mô tả thay đổi dự kiến, không chứng minh API thực tế đã được gọi.
- **Coi API success là cấu hình đã sẵn sàng.** Một số thao tác bất đồng bộ cần chờ operation hoàn tất và xác minh trạng thái.
- **Không bật data events cần thiết.** Management events không bao phủ mọi hoạt động truy cập dữ liệu.
- **Chỉ có audit log mà không có configuration history.** Có thể biết ai gọi API nhưng khó xác định đầy đủ thuộc tính trước/sau.
- **Không nối CI run với principal.** Khó phân biệt thay đổi từ pipeline và thao tác thủ công.
- **Bật TRACE liên tục.** Tăng khối lượng log và nguy cơ lộ thông tin nhạy cảm.
- **Cho pipeline quyền xóa audit trail.** Làm giảm độ tin cậy của bằng chứng cần giám sát.
- **Không theo dõi tình trạng log delivery.** Kho log có thể thiếu dữ liệu mà không ai nhận ra.
- **Lưu log vô thời hạn mà không tính chi phí.** Event volume, storage và query có thể tăng nhanh.
- **Tự động remediation mọi finding.** Có thể ghi đè thay đổi khẩn cấp hoặc gây gián đoạn production.

## Bài tập tự kiểm tra

Một security group production bị mở thêm ingress từ Internet. Terraform repository không có commit thay đổi tương ứng và pipeline gần nhất báo thành công từ ngày hôm trước.

Hãy xác định:

1. Cần tra nguồn log nào để biết principal đã gọi API cập nhật security group?
2. Cần dữ liệu nào để biết rule trước và sau thay đổi?
3. Làm thế nào nối audit event với CI run hoặc xác định đây là thao tác ngoài pipeline?
4. Nếu audit log không có data event cần thiết, điều đó có chứng minh không có thao tác không?
5. Cần kiểm tra Terraform state và plan mới như thế nào trước khi remediation?
6. Những artifact nào cần bảo vệ vì có thể chứa thông tin nhạy cảm?
7. Cảnh báo nào nên được tạo nếu audit trail hoặc configuration recorder ngừng hoạt động?

Gợi ý: tra CloudTrail management event tương ứng, xác định principal, event time, request ID và resource ID; dùng AWS Config history hoặc API để xác định rule trước/sau. Đối chiếu principal/session với CI run metadata. Nếu phạm vi logging chưa bật, không có event không đồng nghĩa không có thay đổi. Xác minh state và plan trước khi đưa cấu hình về trạng thái mong muốn, đồng thời bảo vệ plan, state và log. Hệ thống cần cảnh báo khi trail/recorder hoặc log delivery ngừng hoạt động.

Theo dõi nhật ký thực thi, sự kiện API và lịch sử cấu hình giúp nối ý định trong Git với hành động trên nền tảng và trạng thái hạ tầng thực tế. Khi log có cấu trúc, danh tính rõ, correlation ID, retention phù hợp và được bảo vệ, nhóm có thể điều tra thay đổi ngoài dự kiến, phát hiện drift và chứng minh quá trình thay đổi IaC một cách đáng tin cậy.
