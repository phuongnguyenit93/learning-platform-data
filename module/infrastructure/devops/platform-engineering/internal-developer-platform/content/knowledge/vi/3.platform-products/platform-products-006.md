# Tách tiêu chuẩn bắt buộc khỏi lựa chọn mặc định được khuyến nghị

> **Chương:** Sản phẩm nền tảng  
> **Phạm vi:** Thiết kế Internal Developer Platform (IDP) như một sản phẩm nội bộ của Platform Engineering.  
> **Trọng tâm:** Phân biệt điều kiện phải tuân thủ với cách làm được khuyến nghị khi xây service catalog, software template, self-service API và golden path.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **tiêu chuẩn bắt buộc**, **tiêu chuẩn có điều kiện**, **mặc định khuyến nghị** và **phương án được hỗ trợ**.
2. Nhận diện quy tắc nào cần được thực thi vì rủi ro thực tế, quy tắc nào chỉ là lựa chọn thuận tiện của nhóm nền tảng.
3. Xác định phạm vi chính sách theo môi trường, loại workload, phân loại dữ liệu, quyền và mức độ quan trọng.
4. Thiết kế template và API cho phép thay đổi những giá trị mặc định hợp lệ nhưng vẫn ngăn vượt quyền, vượt quota hoặc vi phạm bảo mật.
5. Viết hồ sơ policy có owner, lý do, điều kiện, bằng chứng, điểm thực thi, ngoại lệ và vòng đời.
6. Tổ chức quy trình kiểm tra chính sách, xử lý lỗi và phê duyệt ngoại lệ minh bạch.
7. Đo tác động của quy định và mặc định đến độ an toàn, tỷ lệ hoàn tất self-service và trải nghiệm nhà phát triển.
8. Quản lý việc thay đổi tiêu chuẩn và nâng cấp template mà không làm đứt gãy các dịch vụ đang sử dụng nền tảng.

## 1. Vấn đề nền tảng phải giải quyết

Một IDP giúp lập trình viên tự khởi tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Tuy nhiên, các lộ trình này phải phục vụ đồng thời hai mục tiêu:

- **Bảo vệ tổ chức:** Không cấp quyền vô hạn, làm lộ secret, bỏ qua kiểm soát dữ liệu hoặc tạo tài nguyên không rõ người chịu trách nhiệm.
- **Giúp người dùng hoàn thành công việc:** Không ép mọi đội dùng cùng framework, dung lượng bộ nhớ, cách tổ chức thư mục hoặc công cụ chỉ vì đó là cấu hình nhóm nền tảng quen dùng.

Giả sử template HTTP của IDP chọn Java, pipeline chuẩn, 512 MiB RAM và tạo một workload identity có quyền tối thiểu. Một đội muốn dùng Node.js với 1 GiB RAM để chạy ứng dụng. Nếu Node.js là runtime được hỗ trợ và mức RAM nằm trong quota, hai thay đổi này có thể hoàn toàn hợp lệ. Ngược lại, đội không thể tự chọn một identity có quyền quản trị cluster nếu điều đó vi phạm chính sách.

Điểm khác biệt nằm ở **nghĩa vụ** và **lựa chọn**. Nếu không phân biệt, IDP có thể tạo ra hai thất bại trái ngược: chính sách quá chặt gây đường vòng, hoặc chính sách quá lỏng gây mất kiểm soát.

### 1.1. Bốn loại quy tắc cần nhận diện

| Loại | Định nghĩa | Ví dụ | Trải nghiệm đúng |
| --- | --- | --- | --- |
| **Bắt buộc (mandatory)** | Điều kiện phải đáp ứng trong phạm vi được quy định | Workload có owner hợp lệ; hành động không vượt quyền; secret không ghi plaintext vào Git | Kiểm tra và từ chối khi vi phạm; đưa ra cách sửa |
| **Bắt buộc có điều kiện (conditional)** | Chỉ có hiệu lực theo môi trường, dữ liệu hoặc mức độ quan trọng | Production cần kiểm soát bổ sung về rollout, khôi phục và vận hành | Chỉ kích hoạt trong ngữ cảnh áp dụng |
| **Mặc định khuyến nghị (recommended default)** | Giá trị được điền sẵn vì phù hợp với phần lớn trường hợp | Runtime Java, preset bộ nhớ nhỏ, dashboard tiêu chuẩn | Người dùng được thay đổi trong phạm vi hợp lệ |
| **Phương án được hỗ trợ (supported alternative)** | Cấu hình khác mặc định nhưng được nền tảng hỗ trợ | Node.js, preset medium, một pipeline đã kiểm thử khác | Cho chọn và giữ hợp đồng hỗ trợ rõ ràng |

Cần phân biệt thêm **ngoài phạm vi hỗ trợ (out of scope)**. Ví dụ, offering tạo HTTP service trên dev/test chưa hỗ trợ workload production với dữ liệu nhạy cảm. Một yêu cầu production có thể hoàn toàn chính đáng, chỉ là offering này chưa cung cấp nó. **Ngoài phạm vi không tự động đồng nghĩa với vi phạm chính sách.**

### 1.2. Ba câu hỏi phân định quy tắc

Trước khi đánh dấu một yêu cầu là bắt buộc, hãy hỏi:

1. Nếu không thực hiện, **rủi ro hoặc nghĩa vụ cụ thể** nào bị ảnh hưởng?
2. Yêu cầu này áp dụng **cho ai, khi nào và ở môi trường nào**?
3. Có **phương án tương đương** đạt được mục tiêu bảo vệ mà không dùng cùng một công cụ hay mẫu cấu hình không?

Nếu câu trả lời chỉ là “đội nền tảng quen dùng thế”, “dễ viết tài liệu hơn” hoặc “template hiện chỉ hỗ trợ như vậy”, nên mô tả đây là **mặc định hoặc giới hạn sản phẩm**, trừ khi có căn cứ khác để đặt quy định bắt buộc.

## 2. Golden path là hành trình được hỗ trợ tốt nhất

Golden path là con đường được IDP chuẩn hóa để người dùng đạt kết quả với ít thao tác và rủi ro nhất. Một golden path tạo dịch vụ HTTP có thể bao gồm:

1. Tìm mẫu đúng trong service catalog.
2. Chọn template có cấu hình được điền sẵn.
3. Nhập tên và owner, xác nhận quyền và quota.
4. Tự động tạo repository, pipeline và môi trường.
5. Triển khai thử, nhận log, dashboard và runbook.
6. Theo dõi trạng thái, xử lý lỗi và quản lý vòng đời dịch vụ.

**Golden path không phải là con đường hợp lệ duy nhất của mọi ứng dụng.** Nó là hành trình nhóm nền tảng kiểm thử, tài liệu hóa, đo lường và hỗ trợ tốt nhất trong một phạm vi cụ thể.

Ví dụ, dịch vụ Node.js có thể thuộc golden path với một preset khác. Một batch worker ngoài phạm vi HTTP offering có thể cần golden path riêng. Không nên bắt worker trở thành dịch vụ HTTP để làm đẹp số liệu adoption.

### 2.1. Ví dụ tiêu chuẩn và mặc định trong cùng một golden path

| Hạng mục | Tiêu chuẩn bắt buộc | Mặc định được khuyến nghị |
| --- | --- | --- |
| Owner | Có đội chịu trách nhiệm được xác minh | Điền owner từ workspace/team hiện tại |
| Runtime | Version không bị cấm theo chính sách tổ chức | Java hoặc runtime phổ biến nhất trong offering |
| CI/CD | Các kiểm tra artifact và quyền có hiệu lực phải được đáp ứng | Pipeline mẫu do nền tảng cung cấp |
| Secret | Không rò rỉ thông tin bí mật; quyền truy cập phù hợp | Dùng secret reference/workload identity theo template |
| Resource | Không vượt quota hoặc chính sách sử dụng tài nguyên | CPU/RAM preset nhỏ |
| Observability | Có tín hiệu kiểm soát và trách nhiệm vận hành theo loại workload | Log JSON, dashboard và alert preset |
| Network | Không mở truy cập trái chính sách | Network policy mặc định an toàn |
| Release | Thỏa yêu cầu triển khai theo môi trường và độ quan trọng | Chiến lược rollout tiêu chuẩn |

Một phần mặc định có thể là cách **tự động đáp ứng tiêu chuẩn**. Chẳng hạn template tạo identity ít quyền theo quy định. Người dùng không phải tự cấu hình; nhưng nếu họ thay template, kết quả vẫn phải thỏa kiểm soát bắt buộc.

## 3. Viết tiêu chuẩn theo mục tiêu kiểm soát, không theo sở thích công cụ

Một chính sách cần mô tả **kết quả bảo vệ** có thể kiểm chứng.

Cách viết chưa tốt:

> Mọi nhóm phải dùng pipeline X và cấu trúc repository Y.

Cách viết rõ hơn:

> Mọi artifact triển khai lên production phải có nguồn gốc truy vết được và vượt qua các kiểm tra bảo mật được tổ chức quy định. Pipeline X là phương án được IDP hỗ trợ mặc định để thực hiện các kiểm soát đó.

Điều này không có nghĩa các công cụ luôn có thể thay thế tự do. Một quy định có thể bắt buộc dùng công cụ cụ thể khi có căn cứ về tuân thủ, kiểm toán, vận hành hoặc bảo mật. Khi đó phải ghi rõ **lý do, phạm vi và chủ sở hữu**, thay vì để công cụ trở thành quy tắc ngầm.

### 3.1. Phân loại chính sách thường gặp

| Nhóm chính sách | Mục tiêu | Kiểm tra có thể áp dụng |
| --- | --- | --- |
| **Danh tính và quyền** | Ngăn truy cập vượt thẩm quyền | Người yêu cầu đủ quyền; workload identity có scope phù hợp |
| **Secrets và dữ liệu** | Tránh lộ secret, quản lý dữ liệu theo phân loại | Không lưu plaintext secret; vùng/đường truy cập hợp lệ |
| **Supply chain** | Kiểm soát artifact và chuỗi xây dựng | Nguồn build, kiểm tra image và dependency theo chính sách |
| **Ownership** | Có trách nhiệm xử lý sự cố và tài nguyên | Owner có thật trong team registry và còn hoạt động |
| **Quan sát/kiểm toán** | Có khả năng phát hiện, truy vết và điều tra | Tín hiệu log, event, audit được quy định theo loại dịch vụ |
| **Reliability** | Dịch vụ quan trọng có thể khôi phục | Kế hoạch rollout/rollback hoặc restore có bằng chứng |
| **Quota và chi phí** | Tránh chi tiêu không kiểm soát và tài nguyên mồ côi | Resource request trong quota, nhãn chi phí và TTL khi áp dụng |
| **Tuân thủ** | Đáp ứng nghĩa vụ riêng của dữ liệu và nghiệp vụ | Retention, phê duyệt, phân vùng theo context |

### 3.2. Sử dụng từ ngữ có mức ràng buộc rõ

Tài liệu nội bộ có thể thống nhất:

- **PHẢI / MUST:** bắt buộc trong phạm vi áp dụng; không đáp ứng thì từ chối hoặc chuyển theo quy trình ngoại lệ được phép.
- **KHÔNG ĐƯỢC / MUST NOT:** cấm hành vi được mô tả rõ.
- **NÊN / SHOULD:** khuyến nghị mạnh, có thể chọn cách khác.
- **CÓ THỂ / MAY:** lựa chọn được phép.

Ví dụ:

> Dịch vụ production **PHẢI** có owner và đường xử lý sự cố. Dịch vụ HTTP mới **NÊN** sử dụng template được hỗ trợ. Người dùng **CÓ THỂ** thay đổi runtime khi lựa chọn đó thuộc phạm vi offering và đáp ứng các kiểm soát áp dụng.

Nếu cả ba câu đều bị triển khai thành nút chặn giống nhau, thiết kế đã đánh mất sự khác biệt quan trọng.

## 4. Điều kiện áp dụng phải phụ thuộc ngữ cảnh

Một quy tắc có thể hợp lý cho production nhưng quá mức với sandbox có dữ liệu giả. Một yêu cầu về lưu trữ dữ liệu nhạy cảm không thể được suy ra chỉ từ tên framework.

Các chiều ngữ cảnh thường gồm:

- Môi trường: dev, test, staging, production.
- Loại workload: HTTP, worker, batch, stateful database, stream.
- Phân loại dữ liệu: dữ liệu thử, nội bộ, nhạy cảm hoặc có yêu cầu tuân thủ.
- Mức độ quan trọng: workload thử nghiệm, hệ thống nghiệp vụ, hệ thống quan trọng.
- Vùng triển khai và cloud account.
- Người thực hiện, đội quản lý, quyền được cấp.
- Vòng đời: tạo mới, triển khai, nâng cấp, thay đổi quyền, xóa tài nguyên.

### 4.1. Ma trận ví dụ

*Bảng này chỉ minh họa phương pháp. Tổ chức phải tự định nghĩa policy theo rủi ro và nghĩa vụ thực tế.*

| Trường hợp | Điều kiện bắt buộc minh họa | Mặc định khuyến nghị | Đường khi ngoài scope |
| --- | --- | --- | --- |
| HTTP dev với dữ liệu giả | Owner, identity, quota, secret handling | Một replica, preset small, log JSON | Yêu cầu offering mới nếu framework chưa hỗ trợ |
| HTTP test với dữ liệu nội bộ | Các rule cơ bản và điều kiện truy cập dữ liệu | Pipeline và dashboard mẫu | Quy trình đánh giá khi cần dữ liệu nhạy cảm |
| HTTP production | Policy release, owner, audit, vận hành phù hợp | Pipeline chuẩn và cấu hình rollout đã kiểm thử | Xem xét trường hợp đặc thù |
| Production có dữ liệu nhạy cảm | Điều kiện production cộng kiểm soát dữ liệu tương ứng | Preset cấu hình tăng cường | Đánh giá bảo mật/tuân thủ với owner rõ |
| Sandbox tạm thời | Quyền, quota, phân tách và thời hạn khi cần | TTL ngắn, kích thước nhỏ | Xin tăng hạn mức nếu có lý do |

Áp dụng phân tầng không có nghĩa một số quy định cốt lõi bị bỏ qua ở dev. Ví dụ, nguy cơ lộ credential vẫn cần phòng tránh trong mọi môi trường.

## 5. Mô hình hóa chính sách và mặc định như hai tài sản riêng

**Mandatory policy** và **recommended default** có người sở hữu, lý do thay đổi và cách kiểm tra khác nhau.

### 5.1. Hồ sơ của một chính sách bắt buộc

Mỗi policy nên có:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Policy ID, version | Quy tắc có định danh và lịch sử thay đổi không? |
| Rationale | Kiểm soát rủi ro hoặc nghĩa vụ gì? |
| Owner | Ai có quyền phê duyệt, sửa hoặc ngừng quy tắc? |
| Scope | Trường hợp và đối tượng nào phải tuân thủ? |
| Pass/fail | Điều kiện nào chứng minh được phép hoặc bị từ chối? |
| Enforcement | Kiểm tra ở đâu: API, CI/CD, IaC, admission, IAM? |
| Evidence | Có lưu policy version, người thao tác và kết quả kiểm tra không? |
| Remediation | Người dùng tự sửa thế nào? |
| Exception | Có cho phép ngoại lệ không; ai phê duyệt và khi nào hết hạn? |
| Lifecycle | Ngày có hiệu lực, kỳ review và kế hoạch chuyển tiếp? |

Ví dụ metadata **do bài học đề xuất**, không phải schema chuẩn của một policy engine:

~~~yaml
kind: MandatoryPolicy
apiVersion: platform.example.org/v1
metadata:
  id: workload-owner-required
  version: "1"
  ownerTeam: platform-security-governance
spec:
  rationale: "Bao dam truy vet trach nhiem workload"
  appliesTo:
    environments: [dev, test, staging, production]
    workloadKinds: [service, worker, batch]
  rule:
    field: ownerTeam
    validation: active-team-registry
  enforcement:
    points: [self-service-api, deployment-policy]
    decisionOnViolation: deny
  evidence:
    record: [actor, workload, policyVersion, decision]
  exceptions:
    allowed: false
  lifecycle:
    status: active
~~~

Một trường owner được nhập tự do chưa đủ để xác minh trách nhiệm. Giá trị owner nên được đối chiếu nguồn quản trị nhóm đáng tin cậy.

### 5.2. Hồ sơ mặc định được khuyến nghị

~~~yaml
kind: RecommendedDefault
apiVersion: platform.example.org/v1
metadata:
  id: http-dev-resource-preset
  version: "2"
  ownerTeam: platform-engineering
spec:
  offering: http-service-dev
  field: resources.preset
  default: small
  supportedAlternatives: [medium, large]
  userCanOverride: true
  overrideRequiresApproval: false
  rationale: "Phu hop voi workload dev pho bien"
  mandatoryConstraints:
    - resource-quota
  metrics:
    - default-acceptance-rate
    - override-rate
    - completion-rate
~~~

Trong ví dụ này, việc đổi small thành medium là **override hợp lệ** nếu quota cho phép. Không cần yêu cầu phê duyệt ngoại lệ chính sách.

### 5.3. Khi nào khuyến nghị có thể trở thành quy định?

Một thông số ban đầu chỉ là mặc định có thể về sau trở thành điều kiện bắt buộc nếu xuất hiện căn cứ mới. Tuy nhiên, trước khi chuyển đổi cần:

1. Định nghĩa rủi ro và mục tiêu kiểm soát.
2. Xác định phạm vi và owner.
3. Đo số dịch vụ bị ảnh hưởng và hành vi đang dùng.
4. Kiểm tra khả năng thực thi, false positive và bypass.
5. Cung cấp hướng sửa, migration và đường ngoại lệ khi được phép.
6. Thông báo ngày hiệu lực, version và trách nhiệm.

Không âm thầm nâng một sở thích của nhóm platform thành quy định chung chỉ bằng cách khóa field trong template.

## 6. Thực thi policy ở ranh giới đáng tin

IDP có thể được truy cập qua portal, CLI, API và workflow tự động. Một người dùng có thể bỏ qua portal mà gọi trực tiếp API hoặc triển khai qua CI/CD. Vì vậy **ẩn một lựa chọn trên giao diện không thể thay thế kiểm soát tại điểm thực thi**.

~~~mermaid
flowchart TD
    U["Portal / CLI / API client"] --> I["Self-service API"]
    I --> A["Authentication và authorization"]
    A --> V["Validation + mandatory policy checks"]
    V -->|Pass| W["Workflow / CI-CD / IaC"]
    V -->|Fail| E["Giải thích lỗi và cách sửa"]
    W --> P["Provider / IAM / admission enforcement"]
    P -->|Pass| R["Resource hoặc deployment"]
    P -->|Fail| E
    V --> L["Audit + policy version"]
    P --> L
~~~

### 6.1. Vai trò của mỗi tầng

| Tầng | Nhiệm vụ | Điều không nên kỳ vọng |
| --- | --- | --- |
| **Template, portal** | Điền mặc định, giúp chọn offering, báo lỗi sớm | Không có bypass chỉ vì form khóa field |
| **Self-service API** | Xác thực, kiểm tra quyền, scope, input, policy và ghi audit | Trả HTTP 202 là bằng chứng tài nguyên đã sẵn sàng |
| **CI/CD** | Kiểm tra điều kiện build/deploy, provenance hoặc policy tương ứng | Một lần kiểm tra thay thế mọi kiểm soát lúc chạy |
| **IaC/provisioning** | Kiểm tra cấu hình hạ tầng, quota, tính hợp lệ | Manifest hợp lệ đồng nghĩa provisioning đã hoàn tất |
| **Provider/IAM/admission** | Ngăn thao tác trái quyền tại nơi thực sự tạo/thay đổi tài nguyên | Portal là đường truy cập duy nhất |
| **Telemetry/audit** | Theo dõi việc tuân thủ, drift và sự cố | Không có alert nghĩa là không có vi phạm |

Cần chia sẻ một nguồn định nghĩa chính sách đáng tin hoặc có cơ chế đồng bộ được kiểm soát để tránh portal thông báo “được phép” nhưng provider luôn từ chối, hoặc ngược lại.

## 7. Tách quá trình áp mặc định khỏi kiểm tra chính sách

Hai chức năng phải có trách nhiệm riêng:

- **Default resolution:** Điền những thông số người dùng chưa chỉ định, dựa trên offering/version, nhóm và môi trường.
- **Policy evaluation:** Đánh giá cấu hình cuối cùng theo quyền, scope và những quy tắc bắt buộc có hiệu lực.

Quy trình mô tả:

~~~text
function submitCreateService(user, request):
    checkAuthentication(user)
    offering = findSupportedOffering(request.offering)
    checkEligibility(user, offering)

    effective = applyDefaultsOnlyWhenMissing(
        request, offering.defaults
    )
    validateSchema(effective)

    decision = evaluateMandatoryPolicies(
        user, effective, offering.policyVersion
    )
    audit(user, decision, offering.version)

    if decision.denied:
        return explain(decision.violations, decision.remediation)

    id = startWorkflow(effective)
    return accepted(id, statusUrl(id))
~~~

Đây là pseudocode minh họa, không phải code production. Hệ thống thực tế còn cần idempotency, bảo vệ dữ liệu nhạy cảm, trạng thái bất đồng bộ, chính sách tại điểm triển khai và xử lý thất bại một phần.

### 7.1. Bảng quyết định mẫu

| Request | Kết quả | Lý do |
| --- | --- | --- |
| Không khai báo preset | Điền small, kiểm tra quota | Mặc định hữu ích |
| Chọn medium và đủ quota | Cho phép | Override hợp lệ |
| Chọn large nhưng vượt quota | Từ chối hoặc hướng xin tăng quota | Ràng buộc bắt buộc |
| Chọn Node.js thuộc offering | Cho phép | Phương án được hỗ trợ |
| Runtime chưa thuộc offering nhưng không vi phạm policy | Ngoài phạm vi self-service; hướng dẫn đường hỗ trợ | Giới hạn sản phẩm |
| Không có owner hợp lệ | Từ chối | Vi phạm ownership policy |
| Production thiếu các điều kiện áp dụng | Từ chối triển khai đến khi đáp ứng | Policy theo môi trường |
| Người dùng đổi runtime sau khi được chấp thuận | Kiểm tra lại ở bước deploy phù hợp | Cấu hình thực thi cần thỏa policy hiện hành |

Điểm cần ghi nhớ: **giá trị mặc định cũng phải đi qua kiểm tra bắt buộc**. Nếu preset small vượt quota còn lại của nhóm, việc dùng mặc định không tạo quyền vượt quota.

## 8. Thiết kế UX để người dùng hiểu mức ràng buộc

Form tự phục vụ nên cho biết **vì sao** có một giá trị và **người dùng có được đổi không**.

Ví dụ trong luồng tạo HTTP service:

| Trường | Hiển thị | Hành vi |
| --- | --- | --- |
| Service owner | Bắt buộc, đề xuất team từ identity | Chọn team hợp lệ; kiểm tra quyền |
| Runtime | Java được khuyến nghị | Cho đổi sang runtime được hỗ trợ |
| Memory | Small được khuyến nghị | Cho chọn các preset trong quota |
| Pipeline | Standard được khuyến nghị | Có thể thay bằng phương án được hỗ trợ |
| Secrets | Sử dụng secret reference là yêu cầu | Không cho nhập secret plaintext để lưu vào repo |
| Environment | Offering hiện hỗ trợ dev/test | Production dẫn sang offering hoặc quy trình khác |
| Audit | Tự động bật, không được tắt trong phạm vi áp dụng | Giải thích mục đích và người sở hữu policy |

Các thông báo nên phân biệt rõ:

- **DEFAULT_OVERRIDDEN:** Thay đổi giá trị khuyến nghị, vẫn được hỗ trợ.
- **POLICY_DENIED:** Vi phạm quy tắc bắt buộc; có policy ID và hướng sửa.
- **OUT_OF_SCOPE:** Nhu cầu không thuộc offering hiện có.
- **REVIEW_REQUIRED:** Trường hợp cần phê duyệt theo chính sách.
- **WORKFLOW_FAILED:** Đã được phép nhưng quá trình thực thi thất bại.

Tên mã lỗi là gợi ý minh họa; khi dùng thực tế phải thống nhất với hợp đồng API.

### 8.1. Phản hồi API khi thay đổi mặc định hợp lệ

~~~json
{
  "requestId": "req-208",
  "state": "PENDING",
  "offering": "http-service-dev",
  "effectiveConfiguration": {
    "runtime": "node",
    "resourcePreset": "medium"
  },
  "defaultsOverridden": ["runtime", "resourcePreset"],
  "policy": {
    "decision": "ALLOWED",
    "bundleVersion": "2026-12"
  },
  "statusUrl": "/v1/requests/req-208"
}
~~~

Trạng thái PENDING cho thấy yêu cầu đã được nhận, **chưa chứng minh** có deployment thành công. Cần đường theo dõi kết quả và lỗi riêng.

### 8.2. Phản hồi khi vi phạm quy định

~~~json
{
  "state": "REJECTED",
  "policy": {
    "decision": "DENIED",
    "violations": [
      {
        "id": "workload-owner-required",
        "message": "Khong xac minh duoc ownerTeam",
        "remediation": "Chon mot nhom hop le trong team registry",
        "exceptionAvailable": false
      }
    ]
  }
}
~~~

Thông báo lỗi nên đủ cụ thể để người dùng sửa nhưng không để lộ token, secret hoặc chi tiết nhạy cảm của hệ thống.

## 9. Override mặc định khác với xin ngoại lệ chính sách

Đây là khác biệt quan trọng trong vận hành sản phẩm.

| Tình huống | Phân loại | Cách xử lý |
| --- | --- | --- |
| Đổi bộ nhớ từ small sang medium trong quota | Override mặc định | Tự thay đổi, không cần phê duyệt |
| Chọn Node.js thay vì Java khi IDP hỗ trợ | Phương án được hỗ trợ | Tự thay đổi |
| Dùng pipeline khác nhưng vẫn thỏa control bắt buộc | Phương án khác hoặc đánh giá tương đương | Xem hợp đồng hỗ trợ, kiểm tra bằng chứng |
| Cần quota vượt hạn mức được cấp | Đề xuất thay đổi quota/ngoại lệ theo policy | Yêu cầu được đánh giá bởi người có thẩm quyền |
| Bỏ qua kiểm tra bắt buộc về dữ liệu nhạy cảm | Vi phạm chính sách | Từ chối; chỉ xem xét ngoại lệ nếu quy định cho phép |
| Tạo worker production ngoài offering HTTP dev/test | Ngoài phạm vi offering | Xem offering khác hoặc gửi nhu cầu mở rộng |
| Không có owner cho workload phải có owner | Vi phạm bắt buộc | Bổ sung owner, không tự mở bypass |

### 9.1. Quy trình ngoại lệ có trách nhiệm

~~~mermaid
flowchart TD
    A["Chọn cấu hình"] --> B{"Khác mặc định?"}
    B -->|Không| C["Đánh giá policy"]
    B -->|Có| D{"Thay đổi trong giới hạn hỗ trợ?"}
    D -->|Có| C
    D -->|Không| E{"Ngoài scope hay vi phạm policy?"}
    E -->|Ngoài scope| F["Hướng dẫn offering hoặc yêu cầu hỗ trợ"]
    E -->|Vi phạm policy| G{"Policy cho phép ngoại lệ?"}
    G -->|Không| H["Từ chối, giải thích cách khắc phục"]
    G -->|Có| I["Ghi lý do, owner, phạm vi và thời hạn"]
    I --> J["Đánh giá rủi ro và biện pháp bù"]
    J --> K{"Có phê duyệt?"}
    K -->|Có| L["Ngoại lệ có thời hạn + audit"]
    K -->|Không| H
    L --> C
    C --> M["Workflow nếu đáp ứng điều kiện"]
~~~

Một ngoại lệ nên có ID, policy liên quan, actor, owner, phạm vi, lý do, kiểm soát bù, người phê duyệt, ngày hiệu lực và hết hạn. Không phải rule nào cũng được phép có ngoại lệ.

Cần thu hồi ngoại lệ khi hết hạn hoặc không còn cần thiết. Số lượng ngoại lệ lặp lại cũng là tín hiệu: policy có quá cứng, offering quá hẹp hay người dùng chưa hiểu hướng chuẩn?

## 10. Policy-as-code phải đi kèm kiểm thử và phiên bản

Policy-as-code giúp viết quy tắc thành mã/cấu hình được review, thử nghiệm và triển khai có dấu vết. Nó **không thay thế** hoạt động xác định rủi ro, quyền quyết định và truyền thông với người dùng.

### 10.1. Bộ kiểm tra nên gồm cả trường hợp hợp lệ

| Trường hợp | Expected result |
| --- | --- |
| Dev, owner hợp lệ, preset medium trong quota | ALLOW |
| Dev, owner không có trong registry | DENY |
| Dev, preset mặc định nhưng vượt quota hiện tại | DENY |
| Production, thiếu điều kiện release bắt buộc | DENY |
| Production, runtime không mặc định nhưng được policy cho phép | ALLOW nếu offering/đường thực thi hỗ trợ |
| Ngoại lệ đã được phê duyệt nhưng hết hạn | DENY |
| Người dùng có quyền ở portal nhưng bị thu hồi trước deploy | DENY ở điểm thực thi |
| Cấu hình hợp lệ ở portal nhưng khác manifest thực tế | Kiểm tra lại và từ chối nếu vi phạm |

Test chỉ xác nhận hàm policy đã được gọi chưa đủ; phải kiểm tra hành vi cho phép và từ chối trên các ranh giới thực tế.

### 10.2. Triển khai rule mới có kiểm soát

1. Công bố mục tiêu, owner, phạm vi và ngày có hiệu lực.
2. Xem dữ liệu các workload bị tác động và đường sửa.
3. Kiểm thử rule, bao gồm false positive và các đường có thể bypass.
4. Dùng giai đoạn cảnh báo/quan sát trước khi chặn nếu rủi ro cho phép.
5. Cập nhật template mặc định để người dùng mới dễ tuân thủ.
6. Cung cấp hướng migration, ngoại lệ và hỗ trợ cho hệ thống cũ.
7. Bật enforcement theo kế hoạch có thẩm quyền.
8. Theo dõi incident, ticket, false positive, độ trễ và tỷ lệ tuân thủ.

Khi có nguy cơ nghiêm trọng yêu cầu hành động khẩn cấp, tổ chức có thể bỏ qua giai đoạn cảnh báo dài; quyết định phụ thuộc mức rủi ro và cơ chế ứng phó đang áp dụng.

## 11. Vòng đời tiêu chuẩn, template và offering là ba chuyện khác nhau

Giả sử nhóm platform đổi default memory từ 512 MiB sang 1 GiB. Các dịch vụ đã tạo trước đó không tự động vi phạm chính sách vì tiếp tục dùng 512 MiB. Đây là thay đổi template.

Nếu Security ban hành yêu cầu mới đối với workload production chứa dữ liệu nhạy cảm, các workload nằm trong phạm vi phải được kiểm tra và cập nhật theo ngày hiệu lực. Đây là thay đổi mandatory policy.

Nếu golden path dev/test mở rộng hỗ trợ production với SLO và runbook khác, đây là thay đổi phạm vi offering.

| Loại thay đổi | Ý nghĩa với dịch vụ hiện có | Công việc cần làm |
| --- | --- | --- |
| Template default | Dịch vụ mới có preset khác; dịch vụ cũ có thể giữ hoặc nâng cấp | Version template, migration guide khi thích hợp |
| Mandatory policy | Tập workload trong phạm vi phải đáp ứng điều kiện mới | Đánh giá ảnh hưởng, truyền thông, kiểm tra và thực thi |
| Offering scope | Đối tượng/khả năng được hỗ trợ thay đổi | Cập nhật contract, tài liệu, trạng thái, trách nhiệm và SLO |
| Runtime hết hỗ trợ | Có thể kéo theo cả default và policy | Lộ trình thay thế, migration, thời hạn và hỗ trợ |

Đừng để một thay đổi template ngầm thay thế phê duyệt chính sách. Đừng ghi trong tài liệu “mọi dịch vụ đã đạt chuẩn” chỉ vì template mới đã được sửa.

## 12. Đo hiệu quả bảo vệ và trải nghiệm cùng lúc

IDP phải có chỉ số cho **bảo vệ**, **hoàn tất công việc** và **chất lượng lựa chọn mặc định**.

| Nhóm chỉ số | Định nghĩa gợi ý | Ý nghĩa |
| --- | --- | --- |
| Tuân thủ | Số workload trong scope đáp ứng rule / tổng workload thuộc scope | Có đáp ứng chuẩn theo môi trường và policy không? |
| Vi phạm và bypass | Số vi phạm thực, trường hợp cố vượt kiểm soát được xác minh | Rủi ro có được ngăn và phát hiện không? |
| Ngoại lệ | Số ngoại lệ còn hiệu lực, sắp hết hạn, quá hạn | Policy có tạo nợ hoặc nhu cầu đặc thù lặp lại không? |
| False positive | Trường hợp hợp lệ bị chặn do rule/metadata sai | Chính sách có gây ma sát không cần thiết không? |
| Default acceptance | Tỷ lệ yêu cầu giữ nguyên các giá trị khuyến nghị | Mặc định có hợp với phân khúc không? |
| Override rate | Tỷ lệ yêu cầu thay một hoặc nhiều mặc định | Nhu cầu người dùng đa dạng đến đâu? |
| Self-service completion | Yêu cầu đủ điều kiện hoàn tất không cần can thiệp / tổng yêu cầu đủ điều kiện | Golden path tạo giá trị thực không? |
| p75 thời gian hoàn tất | Từ lúc bắt đầu tác vụ đến kết quả dùng được | Đo toàn bộ trải nghiệm, gồm thời gian chờ |
| Policy friction | Thời gian sửa policy denial; ticket/100 yêu cầu | Người dùng có thể tự sửa lỗi không? |
| TCO quản trị | Công sức cập nhật rule, xử lý exception, audit và hỗ trợ | Chi phí duy trì tiêu chuẩn có hợp lý không? |

### 12.1. Ví dụ tính toán các tỷ lệ

Trong một tháng giả định, golden path nhận 100 yêu cầu hợp lệ theo phạm vi:

- 70 yêu cầu giữ runtime và resource preset mặc định.
- 30 yêu cầu thay ít nhất một mặc định trong giới hạn được hỗ trợ.
- Có 92 yêu cầu hoàn tất, trong đó 25 yêu cầu là từ nhóm override.
- Có 8 yêu cầu thất bại hoặc bỏ dở; 3 bị từ chối do thiếu điều kiện bắt buộc, 5 do workflow hoặc nguyên nhân khác.

Khi đó:

\[
\text{Tỷ lệ giữ mặc định} = 70/100 = 70\%
\]

\[
\text{Tỷ lệ hoàn tất} = 92/100 = 92\%
\]

\[
\text{Tỷ lệ hoàn tất nhóm override} = 25/30 \approx 83{,}3\%
\]

Tỷ lệ giữ mặc định **không phải tỷ lệ tuân thủ**. Người dùng override hợp lệ vẫn tuân thủ. Chênh lệch completion của hai nhóm chỉ là tín hiệu cần tìm nguyên nhân, không chứng minh việc override làm workflow thất bại.

### 12.2. Đọc sự thay đổi của chỉ số đúng cách

Khi policy mới được bật và số deploy lỗi tăng, cần phân biệt:

- Policy phát hiện sai cấu hình thực sự trước đây bị bỏ qua.
- Người dùng không biết điều kiện mới hoặc chưa có template đáp ứng.
- Metadata owner hoặc classification bị sai.
- Rule có false positive và chặn cả yêu cầu hợp lệ.
- Một đoạn workflow đang thiếu status và khiến người dùng phải hỏi trong chat.

Đánh giá cần phối hợp audit, telemetry, ticket, khảo sát theo tác vụ và dữ liệu vận hành. Không nên đo thành công chỉ bằng số lượng request bị chặn hay số policy được thêm.

## 13. Tình huống xuyên suốt: ba nhóm phát triển

**Bối cảnh giả định:** Công ty Bình Minh có 20 nhóm ứng dụng. IDP hỗ trợ khởi tạo HTTP service, cấp namespace dev/test và triển khai qua pipeline đã chuẩn hóa. Nền tảng mặc định Java, memory small, CI/CD chuẩn và dashboard log mẫu. Security yêu cầu owner, quyền tối thiểu, secret handling và quota.

Ba nhóm cần dùng IDP:

- **Nhóm A:** HTTP service Java, nhu cầu thông thường, chấp nhận mọi default.
- **Nhóm B:** HTTP service Node.js, cần memory medium nhưng vẫn trong quota.
- **Nhóm C:** Worker production xử lý dữ liệu nhạy cảm, cần mạng và khôi phục riêng.

### 13.1. Ánh xạ nhu cầu vào mức ràng buộc

| Trường hợp | Loại quyết định | Hướng xử lý |
| --- | --- | --- |
| A dùng Java và small | Chấp nhận default | Dùng golden path hiện có |
| B chọn Node.js được hỗ trợ | Override mặc định | Không cần ngoại lệ |
| B chọn medium trong quota | Override mặc định | Kiểm tra quota, cho phép |
| A/B không có owner hợp lệ | Vi phạm mandatory | Chặn và hướng xác minh owner |
| A/B xin quyền quản trị cluster không được phép | Vi phạm mandatory | Từ chối, hướng xin quyền hợp lệ |
| C cần worker production | Ngoài scope offering HTTP dev/test | Đề xuất offering/đường triển khai khác |
| C xử lý dữ liệu nhạy cảm | Conditional mandatory | Đánh giá thêm điều kiện dữ liệu, IAM, audit và vận hành |

Không thể kết luận C “không tuân thủ” chỉ vì không dùng template HTTP. Đội platform cần mô tả giới hạn hiện có và yêu cầu của đường production, tránh tạo một danh sách cấm mơ hồ.

### 13.2. Dự kiến hành trình

Đối với A và B, cùng một self-service API có thể nhận cấu hình khác nhau, áp default cho trường chưa chọn, kiểm tra policy, gọi workflow và trả trạng thái. Đối với C, IDP nên hiển thị giới hạn trước khi tạo và chỉ đường phù hợp.

Một luồng trạng thái có thể gồm:

~~~mermaid
flowchart LR
    A["Chọn offering"] --> B["Áp default và cho override hợp lệ"]
    B --> C["Kiểm tra quyền, quota và policy"]
    C -->|Đạt| D["Workflow tạo dịch vụ"]
    C -->|Không đạt| E["Lý do + cách khắc phục / ngoại lệ"]
    D --> F["READY khi deploy và kiểm tra đạt"]
    D -->|Lỗi| G["Trạng thái, bước thất bại và retry"]
~~~

### 13.3. Quyết định cải tiến sau pilot

Giả sử 40% yêu cầu thay preset small thành medium và phần lớn hoàn tất thành công. Đội platform có thể nghiên cứu:

- Có phân khúc workload nào thường cần medium?
- Default small có khiến người dùng mất nhiều lần chạy thử?
- Việc nâng default có ảnh hưởng chi phí, quota và hiệu quả tài nguyên?
- Có nên thay mặc định theo loại runtime hoặc tạo hai template rõ ràng?
- Rule quota và identity có tiếp tục bảo vệ đầy đủ không?

Phương án có thể là giữ small cho nhóm A, đặt medium làm mặc định cho một phân khúc Node.js đã xác minh. **Không cần chuyển memory medium thành chính sách bắt buộc** chỉ vì nhiều người chọn.

## 14. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Khóa toàn bộ cấu hình template | Người dùng xin ngoại lệ cho thay đổi vô hại | Tách policy khỏi default và offering scope |
| Viết “bắt buộc dùng công cụ X” nhưng mục tiêu là kiểm soát Y | Tăng phụ thuộc nhà cung cấp và chặn giải pháp tương đương | Viết outcome kiểm soát và bằng chứng |
| Chỉ kiểm tra ở frontend | API/CLI có thể đi đường vòng | Áp dụng policy tại server/provider |
| Áp policy production lên mọi sandbox | Tăng ma sát không tương xứng rủi ro | Phân tầng theo context |
| Mở ngoại lệ vô thời hạn | Tạo nợ kiểm soát không được rà soát | Có owner, lý do, expiry và audit |
| Đồng nhất out of scope với policy violation | Thông báo sai và mất niềm tin | Reason code và đường xử lý riêng |
| Chỉ đo policy pass rate | Không thấy trải nghiệm xấu đi | Đo completion, p75, false positive, ticket |
| Mặc định tăng quyền vì nhiều yêu cầu bị từ chối | Làm yếu quyền và guardrail | Phân tích nguyên nhân, sửa quy trình hợp lệ |
| Đổi template nhưng nghĩ toàn bộ dịch vụ cũ tuân thủ | Tồn tại drift và lỗ hổng nâng cấp | Version, migration và kiểm tra fleet |
| Không có owner policy | Quy tắc tồn tại mà không ai quyết định | Ràng trách nhiệm và chu kỳ review |
| Coi override rate cao là vi phạm | Ép adoption hình thức | Đo kết quả và xem lại chất lượng default |
| Không có lỗi có thể sửa | Người dùng phụ thuộc nhóm platform | Gắn policy ID, phạm vi và remediation |

## 15. Bài tập thực hành

Một nhóm nền tảng có form tạo dịch vụ HTTP với các trường: runtime, CPU, pipeline, owner, environment và secret configuration. Nhóm platform muốn khóa tất cả vì “đã chuẩn hóa”. Security yêu cầu không cấp quyền quá rộng, không đưa secret plaintext vào source code và không vượt quota.

Hãy thực hiện:

1. Chọn những trường là **bắt buộc**, **mặc định**, **lựa chọn được hỗ trợ** hoặc **giới hạn offering**. Giải thích các điều kiện khiến cùng một trường có thể thuộc mức khác trong ngữ cảnh khác.
2. Viết ba mandatory policies với ID, mục tiêu, scope, owner, kiểm tra pass/fail và cách khắc phục.
3. Đề xuất ba mặc định có thể override, nêu điều kiện cho phép.
4. Thiết kế bảng quyết định cho các trường hợp: đổi CPU trong quota, vượt quota, đổi runtime được hỗ trợ, runtime ngoài scope, thiếu owner, yêu cầu production.
5. Xác định nơi kiểm tra tại portal, API, CI/CD/IaC và provider.
6. Thiết kế đường xin tăng quota có thời hạn, phân biệt với override CPU nằm trong quota.
7. Đặt bốn chỉ số về tuân thủ, default override, completion và policy friction.
8. Viết kế hoạch xử lý khi một policy mới phải có hiệu lực sau một giai đoạn chuyển đổi.

### Gợi ý đáp án

- Java, CPU small và pipeline tiêu chuẩn có thể là **mặc định khuyến nghị**. Node.js hoặc medium trong offering là lựa chọn hợp lệ.
- Owner hợp lệ, IAM theo quyền, secret không plaintext và quota là **tiêu chuẩn bắt buộc** theo phạm vi đã quy định.
- Production nằm ngoài offering HTTP dev/test; cần xem offering hoặc quy trình riêng, không đồng nhất với hành vi vi phạm.
- Policy kiểm tra ở API và hệ thống thực thi, trong khi portal hiển thị hướng dẫn để người dùng sửa lỗi sớm.
- Đo tỷ lệ hành trình đủ điều kiện hoàn tất, tỷ lệ override, tỷ lệ tuân thủ theo policy và thời gian xử lý từ lúc bị từ chối đến khi request hợp lệ.
- Khi có policy mới, cần owner, lý do, kiểm tra tác động, migration, thông báo, thử nghiệm rule và mốc chuyển sang enforcement.

## 16. Checklist trước khi phát hành golden path

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Có phân loại mandatory / conditional / recommended / supported? | Bảng rule và ví dụ hành vi |
| Mỗi rule bắt buộc có mục tiêu, owner và scope? | Policy ID, nguồn phê duyệt và lý do |
| Default đã được kiểm thử với nhóm người dùng mục tiêu? | Pilot và tỷ lệ lựa chọn |
| Override hợp lệ có thực hiện được? | Form/API chấp nhận và cùng kiểm tra policy |
| Có phân biệt policy denial với out-of-scope? | Reason code và đường hỗ trợ khác nhau |
| Điểm thực thi có đáng tin? | Bypass portal không bỏ được kiểm soát |
| Policy có cách tự sửa lỗi? | Thông báo gắn ID, nguyên nhân, remediation |
| Ngoại lệ có quyền quyết định và thời hạn? | Approval, audit, expiry |
| Có kiểm thử trường hợp được phép và bị từ chối? | Test cases theo môi trường và scope |
| Có phiên bản, migration và truyền thông thay đổi? | Policy/template/offering version |
| Có đo trải nghiệm và an toàn? | Completion, p75, false positive, overrides, incidents |
| Có người chịu trách nhiệm vận hành? | Owner, kênh hỗ trợ, runbook, kỳ review |

## 17. Ghi nhớ

- **Tiêu chuẩn bắt buộc** tồn tại để đáp ứng mục tiêu bảo vệ và trách nhiệm xác định. **Mặc định khuyến nghị** giúp người dùng bắt đầu nhanh với cấu hình có khả năng thành công cao.
- **Golden path** là con đường được hỗ trợ tốt nhất trong phạm vi rõ ràng; một khác biệt với template không tự động là vi phạm.
- Phân biệt **override mặc định**, **ngoại lệ chính sách** và **ngoài phạm vi offering** để người dùng có đúng cách xử lý.
- Ghi rõ mục tiêu, scope, bằng chứng, owner, enforcement, ngoại lệ và vòng đời cho policy. Với default, ghi giá trị gợi ý, các phương án hợp lệ và cách đo.
- Thực thi quy tắc ở **ranh giới đáng tin**, đồng thời giải thích sớm trong portal, CLI và API để giảm công sức sửa lỗi.
- Theo dõi cả **mức tuân thủ**, **tỷ lệ self-service hoàn tất**, **ma sát do policy**, **tỷ lệ override** và **chi phí duy trì**.
- Việc thay đổi policy, template và offering có ý nghĩa khác nhau; cần version hóa và có kế hoạch cho các dịch vụ đang phụ thuộc.

**Câu hỏi tự kiểm tra:** Nếu 60% dịch vụ HTTP mới tăng preset memory từ small lên medium mà vẫn thỏa quota và IAM, đó có phải lỗi tuân thủ không? Dữ liệu nào giúp quyết định nên đổi mặc định thay vì khóa preset?
