# Chính sách dưới dạng mã (Policy as Code) bổ sung gì cho IaC

Infrastructure as Code (IaC) mô tả tài nguyên hạ tầng cần có và cách quản lý vòng đời của chúng. Tuy nhiên, một cấu hình hợp lệ về cú pháp vẫn có thể tạo máy chủ ở vùng không được phép, mở cổng quản trị ra Internet, cấp quyền quá rộng hoặc tạo storage không đáp ứng yêu cầu mã hóa. IaC giúp tự động hóa việc tạo và thay đổi hạ tầng; **Policy as Code (PaC)** bổ sung các quy tắc để đánh giá và kiểm soát những thay đổi đó theo tiêu chuẩn của tổ chức.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, mục tiêu là mô tả trạng thái hạ tầng mong muốn, quản lý phụ thuộc, state và sai lệch cấu hình để tái tạo môi trường nhất quán. PaC giúp bảo đảm trạng thái được mô tả và kế hoạch triển khai phù hợp với yêu cầu bảo mật, vận hành, chi phí và quản trị trước khi thay đổi được áp dụng, đồng thời hỗ trợ kiểm tra trạng thái sau triển khai.

## IaC và Policy as Code giải quyết hai câu hỏi khác nhau

IaC tập trung vào câu hỏi: **“Hạ tầng cần có những tài nguyên nào và cấu hình ra sao?”** Ví dụ, mã Terraform khai báo VPC, subnet, database, role và các thuộc tính tương ứng. Provider đọc state và trạng thái thực tế, sau đó tạo plan để xác định các thao tác cần thực hiện.

PaC tập trung vào câu hỏi: **“Cấu hình hoặc thay đổi này có được phép theo quy tắc của tổ chức không?”** Ví dụ, policy có thể yêu cầu:

- Tài nguyên production chỉ được triển khai ở những region đã phê duyệt.
- Storage phải bật mã hóa và không được public ngoài ngoại lệ.
- Security group không mở cổng quản trị cho toàn Internet.
- Workload chỉ nhận quyền tối thiểu cần thiết.
- Tài nguyên quan trọng phải có tag owner, environment và cost center.
- Thay đổi xóa database production phải có phê duyệt bổ sung.

Hai cách tiếp cận bổ sung cho nhau. IaC tạo ra cấu hình và plan có thể kiểm tra; PaC đánh giá chúng theo các ràng buộc đã thống nhất. Policy không tự thay thế provider để cấp phát mọi tài nguyên, còn việc dùng IaC không tự bảo đảm mọi cấu hình đều đáp ứng chính sách.

| Khía cạnh | Infrastructure as Code | Policy as Code |
| --- | --- | --- |
| Mục tiêu | Mô tả và quản lý trạng thái hạ tầng | Định nghĩa và thực thi quy tắc đối với cấu hình, thay đổi hoặc trạng thái |
| Đầu vào | Resource declarations, variables, modules, state và provider | Mã IaC, plan, metadata tài nguyên, sự kiện hoặc trạng thái được truy vấn |
| Kết quả | Plan và thao tác tạo/cập nhật/xóa tài nguyên | Allow, deny, warn, approval hoặc báo cáo vi phạm |
| Câu hỏi | Cần tạo hoặc thay đổi những gì? | Thay đổi đó có đáp ứng quy tắc không? |
| Ví dụ | Tạo VPC và database | Chặn database public hoặc thiếu mã hóa |
| Vai trò trong CI/CD | Validate, plan và apply | Kiểm tra guardrail trước approval/apply |

## PaC bổ sung các lớp kiểm soát nào?

### 1. Chuẩn hóa yêu cầu thành quy tắc có thể kiểm tra

Yêu cầu như “hạ tầng phải an toàn” quá rộng để kiểm thử trực tiếp. PaC giúp chuyển yêu cầu thành điều kiện cụ thể, ví dụ:

- Mọi bucket lưu dữ liệu production phải bật mã hóa.
- Không được tạo ingress từ `0.0.0.0/0` đến cổng SSH hoặc RDP.
- Tài nguyên phải có nhãn xác định owner và môi trường.
- Database production không được bật public access.
- Resource có dữ liệu phải có chính sách backup và retention phù hợp.

Quy tắc nên có phạm vi, điều kiện, mức độ nghiêm trọng, ngoại lệ và owner rõ ràng. Một policy tốt cho biết đối tượng nào được kiểm tra, giá trị nào được chấp nhận và hành động nào xảy ra khi vi phạm.

### 2. Ngăn cấu hình không phù hợp trước khi cấp phát

PaC có thể chạy trên mã nguồn hoặc Terraform plan trong pull request. Nếu policy phát hiện region không được phép hoặc quyền truy cập quá rộng, pipeline có thể chặn thay đổi trước khi gọi API tạo tài nguyên.

Điều này giúp phát hiện vi phạm sớm, khi chi phí sửa đổi còn thấp. Reviewer cũng có thể xem policy report cùng plan để hiểu vì sao một thay đổi bị từ chối.

### 3. Tạo guardrail nhất quán giữa các nhóm

Khi nhiều nhóm cùng viết IaC, mỗi nhóm có thể áp dụng quy ước khác nhau nếu chỉ dựa vào review thủ công. Policy dùng chung giúp kiểm tra các tiêu chuẩn tối thiểu trên nhiều repository, module và pipeline.

Ví dụ, một policy bundle có thể yêu cầu tag `owner`, `environment` và `cost_center` cho các tài nguyên có hỗ trợ tag. Nhóm ứng dụng vẫn tự chọn cách tổ chức module, nhưng phải đáp ứng điều kiện chung đã được công bố.

### 4. Phân loại thay đổi theo rủi ro

Không phải vi phạm nào cũng cần cùng cách xử lý. PaC có thể phân loại:

- **Deny:** vi phạm nghiêm trọng hoặc không được phép, chẳng hạn public database trái chính sách.
- **Warn:** rủi ro cần reviewer chú ý nhưng có thể được chấp nhận theo bối cảnh.
- **Require approval:** thay đổi nhạy cảm cần owner hoặc người có thẩm quyền phê duyệt.
- **Audit:** ghi nhận vi phạm để theo dõi, khi chưa thể chặn ngay hoặc đang trong giai đoạn chuyển đổi.

Chính sách cần quy định rõ hành vi của pipeline đối với từng mức. Một cảnh báo chỉ có tác dụng nếu có người chịu trách nhiệm xem xét; một quy tắc deny chỉ hiệu quả nếu pipeline thực sự dừng trước apply.

### 5. Kiểm tra trạng thái sau triển khai

PaC không chỉ dùng trước apply. Một số chính sách có thể được đánh giá định kỳ trên tài nguyên đang tồn tại để phát hiện drift hoặc thay đổi ngoài băng.

Ví dụ, sau khi một bucket được tạo đúng cấu hình, người vận hành có thể thay đổi public access qua console. Một policy kiểm tra trạng thái thực tế hoặc dịch vụ configuration compliance có thể phát hiện vi phạm và tạo cảnh báo hoặc kích hoạt quy trình khắc phục.

Kiểm tra plan trước apply và kiểm tra trạng thái sau triển khai trả lời hai câu hỏi khác nhau: thay đổi sắp thực hiện có được phép không, và hạ tầng đang chạy có tiếp tục tuân thủ không.

## Những thời điểm có thể thực thi policy

PaC có thể được áp dụng ở nhiều điểm trong vòng đời hạ tầng:

| Thời điểm | Đối tượng kiểm tra | Mục đích |
| --- | --- | --- |
| Khi viết mã hoặc mở pull request | HCL, YAML, module và cấu hình nguồn | Phát hiện quy ước hoặc cấu hình sai sớm |
| Sau khi tạo plan | Hành động và thuộc tính trước/sau trong plan | Chặn thay đổi không được phép trước apply |
| Trước khi apply | Plan artifact, approval và ngữ cảnh triển khai | Xác nhận đúng người, đúng môi trường và đúng kế hoạch |
| Khi nền tảng nhận tài nguyên | API request hoặc admission object | Ngăn đối tượng không đáp ứng policy được tạo |
| Sau khi triển khai | Cấu hình và trạng thái tài nguyên thực tế | Phát hiện drift và vi phạm đang tồn tại |
| Theo lịch hoặc khi có sự kiện | Inventory, configuration change hoặc audit event | Duy trì tuân thủ liên tục và truy vết |

Không có một điểm kiểm soát nào bao phủ tất cả rủi ro. Policy trên plan có thể ngăn một thay đổi được đề xuất, nhưng không phát hiện thay đổi thủ công về sau nếu không có kiểm tra trạng thái liên tục. Admission control có thể chặn object Kubernetes không đạt chuẩn, nhưng không tự xác minh mọi hành vi bên trong ứng dụng.

## Ví dụ: kiểm tra Terraform plan bằng OPA và Conftest

Terraform có thể xuất saved plan thành JSON để một policy engine phân tích:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
```

Trong ví dụ này, Terraform tạo plan; `terraform show -json` chuyển plan sang cấu trúc JSON; Conftest chạy các policy Rego trên dữ liệu đó. Nếu policy trả về vi phạm theo cấu hình gate, pipeline có thể dừng trước apply.

Ví dụ policy Rego đơn giản kiểm tra thuộc tính `block_public_acls` của resource `aws_s3_bucket_public_access_block`:

```rego
package terraform.guardrails

import rego.v1

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_s3_bucket_public_access_block"
    rc.change.after.block_public_acls == false
    msg := sprintf(
        "%s must block public ACLs",
        [rc.address],
    )
}
```

Policy minh họa này chỉ kiểm tra một thuộc tính trên các resource block có mặt trong plan. Một bộ policy production cần kiểm tra đủ các cờ public access, xác định bucket nào bắt buộc phải có resource bảo vệ, xử lý thao tác delete, giá trị `after_unknown`, resource import và các ngoại lệ đã được duyệt. Nếu chỉ kiểm tra resource block hiện diện, policy có thể bỏ sót bucket không có block nào được khai báo.

Plan JSON có thể chứa giá trị nhạy cảm. Cần bảo vệ `tfplan`, `tfplan.json` và report policy bằng quyền truy cập, mã hóa và thời hạn lưu phù hợp. Không đưa các artifact này lên nơi công khai hoặc in giá trị bí mật vào log.

## Ví dụ: chặn ingress quản trị mở ra Internet

Giả sử tổ chức không cho phép SSH (22) hoặc RDP (3389) truy cập từ toàn bộ Internet. IaC có thể khai báo security group, còn policy kiểm tra plan để tìm rule vi phạm.

Một quy tắc khái niệm:

```text
Với mỗi security group rule trong plan:
    Nếu protocol/port bao gồm cổng quản trị
    Và source CIDR là 0.0.0.0/0 hoặc ::/0
        Từ chối plan
        Báo resource address và rule vi phạm
```

Policy cần xem xét cả hai dạng IPv4 và IPv6, cả ingress rule inline lẫn resource rule tách riêng, phạm vi port và cách provider biểu diễn protocol. Nếu chỉ kiểm tra một schema hoặc một resource type, rule khác có thể lọt qua. Vì vậy, cần kiểm thử policy bằng các plan mẫu đại diện cho những cách khai báo mà repository cho phép.

## Các nhóm công cụ Policy as Code

PaC không phải một sản phẩm duy nhất. Có nhiều nhóm công cụ với phạm vi và thời điểm kiểm soát khác nhau:

| Nhóm/công cụ | Vai trò thường gặp | Điểm cần lưu ý |
| --- | --- | --- |
| OPA (Open Policy Agent) | Engine policy tổng quát dùng ngôn ngữ Rego để đánh giá dữ liệu có cấu trúc | Cần thiết kế input, policy bundle, test và cách tích hợp enforcement |
| Conftest | Chạy policy Rego trên cấu hình và artifact như Terraform plan JSON, Kubernetes YAML | Là lớp kiểm tra trong pipeline; cần tự thiết lập gate và quản lý report |
| HashiCorp Sentinel | Policy as Code tích hợp trong một số workflow/nền tảng HashiCorp | Phạm vi tính năng phụ thuộc sản phẩm và gói sử dụng |
| Cloud-native policy | Chính sách ở lớp nền tảng như Azure Policy, AWS Organizations SCP hoặc AWS Config rules | Phạm vi và hành vi khác nhau: prevent, restrict, audit hoặc detect tùy dịch vụ |
| Kubernetes admission policy | Kiểm tra object khi gửi vào Kubernetes API, ví dụ OPA Gatekeeper hoặc Kyverno | Bảo vệ admission của cluster; không thay thế policy cho cloud infrastructure bên ngoài cluster |
| Scanner cấu hình | Phát hiện mẫu cấu hình không an toàn trong mã hoặc artifact | Thường tạo finding; cần cấu hình mức độ và quy trình xử lý phù hợp |

Khi chọn công cụ, cần xem dữ liệu đầu vào, ngôn ngữ policy, cách tích hợp CI/CD, khả năng kiểm thử, audit, ngoại lệ, hiệu năng và chi phí. Một tổ chức có thể dùng nhiều lớp: Conftest cho pull request, policy của nền tảng cloud để kiểm soát phạm vi tài khoản và admission policy cho Kubernetes workload.

## Preventive, detective và corrective controls

Policy có thể đóng vai trò khác nhau trong mô hình kiểm soát:

- **Preventive control:** ngăn hành động vi phạm trước khi nó xảy ra, ví dụ chặn plan tạo database public.
- **Detective control:** phát hiện trạng thái vi phạm sau khi tài nguyên đã tồn tại, ví dụ cảnh báo bucket bị bật public access.
- **Corrective control:** kích hoạt hoặc hướng dẫn khắc phục, ví dụ tạo ticket, chạy quy trình remediation hoặc đưa cấu hình về trạng thái chuẩn.

Một số dịch vụ cloud hỗ trợ tự động remediation, nhưng cần đánh giá kỹ tác động trước khi bật. Tự động sửa firewall, IAM hoặc database có thể gây gián đoạn nếu policy không hiểu đầy đủ ngữ cảnh ứng dụng. Với thay đổi rủi ro cao, nên bắt đầu bằng audit/detect, xác minh finding rồi mới chuyển sang deny hoặc remediation tự động.

## Thiết kế policy có chất lượng

Một policy tốt không chỉ đúng cú pháp. Nó cần diễn đạt chính xác yêu cầu và có hành vi dễ dự đoán.

### Xác định phạm vi và đối tượng

Nêu rõ policy áp dụng cho:

- Tất cả môi trường hay chỉ production.
- Tất cả account/project hay một tập phạm vi cụ thể.
- Loại resource nào và provider/schema version nào.
- Tài nguyên mới, tài nguyên cập nhật hay cả tài nguyên import.
- Thuộc tính trước thay đổi, sau thay đổi hay trạng thái thực tế.

Nếu phạm vi không rõ, policy có thể chặn nhầm workload hợp lệ hoặc bỏ sót tài nguyên quan trọng.

### Có thông báo vi phạm hữu ích

Thông báo nên chứa resource address hoặc định danh, quy tắc bị vi phạm, lý do và hướng xử lý. Ví dụ “`module.database.aws_db_instance.primary` không được public trong production; hãy tắt public access và dùng private subnet” hữu ích hơn thông báo chung “policy failed”.

### Kiểm thử policy

Policy cũng là mã và cần có test:

- Trường hợp hợp lệ phải được chấp nhận.
- Trường hợp vi phạm phải bị từ chối hoặc cảnh báo đúng mức.
- Giá trị thiếu hoặc unknown phải được xử lý theo hướng an toàn.
- Resource delete, replace, import và các dạng khai báo khác nhau phải được xem xét.
- Ngoại lệ hợp lệ phải có điều kiện rõ và không mở rộng quá mức.
- Thay đổi policy không được âm thầm làm vô hiệu các quy tắc quan trọng.

Ví dụ bộ test policy cho quy tắc ingress có thể gồm: SSH từ CIDR nội bộ được phê duyệt; SSH từ `0.0.0.0/0`; RDP từ `::/0`; rule cho port không nhạy cảm; protocol all; và giá trị port chưa xác định. Test cần xác nhận cả quyết định lẫn thông báo được tạo.

### Quản lý phiên bản và phát hành policy

Policy bundle cần được version control và phát hành có kiểm soát giống mã ứng dụng:

1. Thay đổi policy qua pull request.
2. Chạy unit test với dữ liệu hợp lệ, vi phạm và biên.
3. Review bởi owner của bảo mật, nền tảng hoặc nhóm chịu trách nhiệm.
4. Phát hành phiên bản policy có thể truy vết.
5. Thử ở chế độ audit hoặc trên một phạm vi nhỏ nếu quy tắc mới có ảnh hưởng rộng.
6. Chuyển sang enforcement sau khi đã xử lý false positive và ngoại lệ cần thiết.
7. Theo dõi finding, tỷ lệ từ chối và ảnh hưởng đến pipeline.

Không sửa trực tiếp policy trên môi trường chạy mà không cập nhật repository chuẩn. Nếu policy engine hỗ trợ bundle hoặc version pinning, hãy ghi rõ phiên bản đã được dùng để đánh giá mỗi plan.

## Ngoại lệ chính sách cần được quản lý

Có trường hợp một tài nguyên cần ngoại lệ có lý do, ví dụ endpoint công khai phục vụ dịch vụ Internet hoặc một workload cũ chưa thể chuyển ngay sang cơ chế mã hóa mới. Ngoại lệ không nên là một điều kiện bỏ qua không thời hạn.

Một hồ sơ ngoại lệ nên nêu:

- Policy nào được miễn và resource/phạm vi nào được áp dụng.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Rủi ro còn lại và biện pháp bù trừ.
- Người/nhóm có thẩm quyền phê duyệt.
- Ngày bắt đầu và thời hạn hết hiệu lực.
- Điều kiện hoặc kế hoạch để loại bỏ ngoại lệ.

Ưu tiên ngoại lệ có phạm vi hẹp, định danh rõ và thời hạn cụ thể. Tránh wildcard như “bỏ qua toàn bộ kiểm tra cho project này” nếu chỉ một resource cần được miễn.

## Tích hợp PaC vào quy trình CI/CD

Một pipeline IaC có thể đặt policy gate sau khi tạo plan và trước approval/apply:

```mermaid
flowchart TD
    A[Pull request] --> B[Format, validate và lint]
    B --> C[Unit/module tests]
    C --> D[Terraform plan]
    D --> E[Policy evaluation]
    E --> F{Policy result}
    F -- Deny --> G[Chặn pipeline và trả finding]
    F -- Warn/Audit --> H[Reviewer xem cảnh báo và ngoại lệ]
    F -- Allow --> I[Review plan và approval]
    H --> I
    I --> J[Apply đúng saved plan]
    J --> K[Post-deployment verification]
    K --> L[Continuous compliance và drift checks]
```

Một số nguyên tắc khi tích hợp:

- Chạy policy trên đúng plan artifact sẽ được review và apply.
- Gắn policy version, source commit, workspace và môi trường vào report.
- Nếu plan được tạo lại do state hoặc input thay đổi, chạy policy lại.
- Phân biệt deny, warning, audit và waiver; không coi warning là approval tự động.
- Bảo vệ plan JSON và report vì có thể chứa thông tin nhạy cảm.
- Dùng danh tính CI/CD có quyền tối thiểu và tách quyền đánh giá khỏi quyền apply khi cần.
- Lưu finding và approval để có thể truy vết quyết định.

Nếu pipeline chỉ chạy policy trên mã nguồn nhưng apply một plan được tạo từ đầu vào khác, kết quả policy có thể không đại diện cho thay đổi thực tế. Bằng chứng cần gắn với đúng hiện vật được thực thi.

## PaC và các lớp kiểm soát của cloud/Kubernetes

PaC trong pipeline là một lớp kiểm soát trước triển khai. Nền tảng cloud và Kubernetes có thể cung cấp thêm cơ chế enforcement ở nơi API tiếp nhận thay đổi.

- **AWS Organizations SCP** đặt giới hạn quyền tối đa có thể được cấp trong các account thuộc organization; SCP không tự cấp quyền cho principal.
- **Azure Policy** có thể audit, deny hoặc deploy/modify theo loại policy effect và phạm vi được cấu hình.
- **AWS Config rules** đánh giá cấu hình tài nguyên để phát hiện trạng thái không tuân thủ; đây chủ yếu là lớp detective, không phải mọi rule đều ngăn được thao tác tạo.
- **Kubernetes admission control** có thể từ chối object không đạt policy trước khi lưu vào API server.

Các cơ chế này có phạm vi và thời điểm khác nhau. Ví dụ, policy trong Terraform pipeline có thể kiểm tra một plan trước apply; SCP có thể giới hạn API action ở cấp account; AWS Config có thể phát hiện cấu hình sai sau khi tài nguyên tồn tại. Kết hợp nhiều lớp giúp giảm phụ thuộc vào một điểm kiểm soát duy nhất.

## Giới hạn và rủi ro của Policy as Code

PaC không tự động làm cho hạ tầng an toàn. Một policy có thể sai, thiếu phạm vi hoặc dùng dữ liệu không đầy đủ. Các rủi ro cần lưu ý:

- **False positive:** chặn thay đổi hợp lệ vì policy không hiểu ngoại lệ hoặc ngữ cảnh.
- **False negative:** cho phép cấu hình nguy hiểm vì policy chỉ kiểm tra một resource type hoặc bỏ sót giá trị unknown.
- **Policy drift:** phiên bản policy giữa các pipeline khác nhau dẫn đến kết quả không nhất quán.
- **Bypass:** có đường apply khác không chạy qua policy gate.
- **Quá nhiều quy tắc:** policy phức tạp, chồng lấn hoặc thông báo khó hiểu làm giảm khả năng vận hành.
- **Tự động remediation sai:** thay đổi tài nguyên đang phục vụ có thể gây gián đoạn.
- **Dữ liệu đầu vào nhạy cảm:** plan và inventory có thể chứa thông tin cần bảo vệ.

Hãy kiểm thử policy với dữ liệu đại diện, pin phiên bản, theo dõi ngoại lệ và bảo đảm mọi đường triển khai quan trọng đều qua lớp kiểm soát thích hợp. Policy nên là một phần của governance có owner, quy trình thay đổi và cơ chế đánh giá định kỳ.

## Ví dụ quy trình quản trị cho môi trường production

Giả sử tổ chức yêu cầu production chỉ dùng region được phê duyệt, storage phải mã hóa, database không public và mọi thay đổi có thao tác destroy cần được review tăng cường.

Quy trình có thể gồm:

1. Nhóm ứng dụng tạo pull request chứa mã Terraform.
2. CI chạy format, validate, lint và unit test.
3. Terraform tạo saved plan từ đúng production workspace.
4. Policy kiểm tra region, encryption, public access và các hành động destroy/replace.
5. Nếu vi phạm cứng, pipeline deny và trả resource address cùng lý do.
6. Nếu có cảnh báo rủi ro, pipeline yêu cầu owner liên quan review; ngoại lệ phải có approval và thời hạn.
7. Reviewer phê duyệt đúng plan artifact; pipeline apply chính artifact đó.
8. Sau apply, kiểm tra API và trạng thái thực tế; hệ thống compliance tiếp tục phát hiện drift.

Trong mô hình này, IaC quản lý tài nguyên và state; PaC đánh giá quy tắc; CI/CD điều phối thứ tự, approval và bằng chứng; cloud-native controls cung cấp guardrail ở cấp nền tảng. Mỗi lớp có trách nhiệm rõ ràng và bổ sung cho lớp còn lại.

## Bài tập tự kiểm tra

Một nhóm chuẩn bị triển khai một module Terraform tạo database, bucket lưu backup và security group. Tổ chức có ba yêu cầu: database không được public, bucket phải bật mã hóa, và cổng SSH không được mở từ `0.0.0.0/0` hoặc `::/0`.

Hãy đề xuất cách dùng PaC để kiểm soát thay đổi:

1. Những thuộc tính hoặc resource type nào cần được kiểm tra trong plan?
2. Policy nên trả về deny, warn hay audit cho từng trường hợp?
3. Cần test những trường hợp hợp lệ, vi phạm và unknown nào?
4. Bằng chứng nào phải được lưu trước approval và sau apply?
5. Làm thế nào phát hiện một người thay đổi public access qua console sau khi pipeline hoàn tất?
6. Nếu một workload cần ngoại lệ tạm thời, thông tin nào phải có trong hồ sơ waiver?

Gợi ý: kiểm tra public accessibility của database, cấu hình encryption của bucket và tất cả dạng ingress rule cho IPv4/IPv6. Dùng plan policy để chặn vi phạm trước apply; test policy bằng cả cấu hình hợp lệ và không hợp lệ. Sau triển khai, truy vấn API hoặc dịch vụ compliance để xác minh trạng thái thực tế và phát hiện drift. Ngoại lệ cần resource scope, lý do, owner phê duyệt, biện pháp bù trừ và ngày hết hạn.

Policy as Code bổ sung cho IaC một lớp quy tắc có thể kiểm tra và thực thi nhất quán. Khi policy được định nghĩa rõ, kiểm thử, version control và tích hợp với plan, approval cùng kiểm tra sau triển khai, tổ chức có thể tự động hóa hạ tầng trong những ranh giới bảo mật và quản trị đã thống nhất.
