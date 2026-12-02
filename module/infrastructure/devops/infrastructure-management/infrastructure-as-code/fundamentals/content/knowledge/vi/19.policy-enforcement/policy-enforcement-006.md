# Ngoại lệ có người phê duyệt, thời hạn và lý do

Policy as Code (PaC) giúp tổ chức áp dụng các quy tắc bảo mật, vận hành và quản trị nhất quán lên cấu hình IaC. Tuy nhiên, trong thực tế có thể xuất hiện một nhu cầu hợp lệ chưa đáp ứng được policy hiện hành: một dịch vụ cũ cần duy trì tạm một luồng kết nối, một migration cần quyền bổ sung trong thời gian ngắn, hoặc một workload chưa thể chuyển ngay sang cấu hình chuẩn. Nếu policy chặn tuyệt đối mà không có cơ chế xử lý ngoại lệ, nhóm có thể bị buộc phải bypass pipeline hoặc sửa policy chung theo cách làm suy yếu kiểm soát cho tất cả hệ thống.

Ngoại lệ policy cho phép một trường hợp cụ thể được xử lý khác quy tắc chung trong phạm vi và thời hạn đã được chấp thuận. Một ngoại lệ có trách nhiệm phải ghi rõ **policy nào được miễn, tài nguyên nào được áp dụng, vì sao cần ngoại lệ, ai phê duyệt, rủi ro còn lại được kiểm soát ra sao và khi nào ngoại lệ hết hiệu lực**. Ngoại lệ không phải quyền bỏ qua policy vô thời hạn.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, IaC mô tả trạng thái hạ tầng mong muốn; Policy as Code kiểm tra các ràng buộc đối với cấu hình, plan và trạng thái thực tế. Cơ chế ngoại lệ giúp cân bằng nhu cầu vận hành với tiêu chuẩn chung mà vẫn giữ được khả năng truy vết, review và thu hồi.

## Vì sao cần quản lý ngoại lệ?

Một policy thường được thiết kế để bảo vệ phần lớn hệ thống. Nhưng một số trường hợp có bối cảnh riêng:

- Ứng dụng cũ chưa hỗ trợ private endpoint và cần public endpoint trong thời gian di chuyển.
- Một quy trình migration cần quyền đọc/ghi bổ sung trong cửa sổ triển khai.
- Một dịch vụ cần mở cổng cụ thể cho đối tác đã xác thực trong giai đoạn chuyển đổi.
- Một resource type mới chưa được scanner hoặc policy engine hỗ trợ đầy đủ.
- Một yêu cầu phục hồi sự cố cần tạm thời nới một ràng buộc để khôi phục dịch vụ.
- Một thuộc tính được nền tảng quản lý tự động và chưa thể đáp ứng đúng cách kiểm tra hiện tại.

Nếu không có quy trình ngoại lệ, nhóm có thể tạo những cách bypass không được kiểm soát: tắt policy, thêm wildcard allowlist, dùng credential cá nhân hoặc triển khai ngoài pipeline. Những cách này làm mất tính nhất quán và khiến reviewer không biết vì sao một vi phạm được cho phép.

Quy trình ngoại lệ có kiểm soát cung cấp một đường đi minh bạch: ghi nhận nhu cầu, đánh giá rủi ro, phê duyệt bởi đúng người, áp dụng biện pháp bù trừ, giới hạn thời gian, theo dõi và đóng ngoại lệ khi không còn cần thiết.

## Ngoại lệ là gì và không phải là gì?

**Policy exception** là một quyết định có chủ đích cho phép một tài nguyên, thay đổi hoặc phạm vi xác định không tuân theo một quy tắc cụ thể trong một khoảng thời gian hoặc điều kiện được ghi nhận.

Cần phân biệt ngoại lệ với một số tình huống khác:

| Tình huống | Bản chất | Cách xử lý |
| --- | --- | --- |
| Ngoại lệ được phê duyệt | Một trường hợp cụ thể được phép lệch khỏi policy | Lưu phạm vi, lý do, approver, biện pháp bù trừ và expiry |
| False positive | Công cụ báo vi phạm dù cấu hình thực tế đáp ứng policy | Sửa rule/scanner hoặc dữ liệu đầu vào; lưu bằng chứng xác nhận |
| Policy chưa phù hợp | Quy tắc chung không phản ánh yêu cầu kiến trúc hợp lệ của nhiều hệ thống | Review và thay đổi policy qua quy trình quản trị |
| Waiver tạm thời | Quyết định miễn một kiểm soát trong thời gian giới hạn | Quản lý như ngoại lệ có thời hạn và owner |
| Bypass không được phép | Tắt hoặc né kiểm tra mà không có quyết định hợp lệ | Điều tra, khôi phục enforcement và ghi nhận sự cố |
| Control not applicable | Quy tắc không áp dụng cho loại resource hoặc môi trường đó | Thể hiện điều kiện applicability trong policy, không tạo waiver giả |

Không nên dùng ngoại lệ để che một false positive có thể sửa trong policy. Ngược lại, không nên sửa policy chung chỉ để một resource đơn lẻ được phép vi phạm. Chọn đúng loại xử lý giúp tránh tích lũy waiver không cần thiết.

## Các nguyên tắc của một ngoại lệ có trách nhiệm

### 1. Cụ thể và có phạm vi hẹp

Ngoại lệ cần gắn với policy ID, resource address hoặc resource ID, môi trường và thuộc tính cụ thể. Tránh miễn toàn bộ policy cho một project, account hoặc repository nếu nhu cầu chỉ liên quan đến một resource.

Ví dụ, thay vì “cho phép public ingress trong production”, mô tả ngoại lệ có thể cho phép một load balancer cụ thể nhận HTTPS từ Internet trong thời gian chuyển đổi, trong khi SSH/RDP vẫn bị cấm.

### 2. Có lý do nghiệp vụ hoặc kỹ thuật

Lý do cần giải thích vì sao tuân thủ ngay lúc này không khả thi hoặc vì sao ngoại lệ là cần thiết để đạt mục tiêu có giá trị. “Cần triển khai nhanh” hoặc “pipeline đang chặn” không phải lý do đủ.

Một lý do tốt nêu rõ:
- Dịch vụ, migration hoặc incident nào cần ngoại lệ.
- Vì sao phương án tuân thủ tiêu chuẩn chưa thể dùng ngay.
- Hậu quả nếu không cấp ngoại lệ.
- Phương án thay thế đã xem xét và lý do không phù hợp.
- Công việc cần hoàn thành để loại bỏ ngoại lệ.

### 3. Có người chịu trách nhiệm và người phê duyệt

Mỗi ngoại lệ phải có owner chịu trách nhiệm giảm rủi ro và hoàn tất remediation. Approver phải có thẩm quyền đối với loại rủi ro được miễn, ví dụ security owner, data owner hoặc service owner.

Người yêu cầu không nên tự phê duyệt ngoại lệ của chính mình nếu chính sách tổ chức yêu cầu phân tách nhiệm vụ. Với ngoại lệ ảnh hưởng dữ liệu nhạy cảm, public exposure hoặc quyền quản trị, cần approver thuộc đúng chức năng kiểm soát.

### 4. Có thời hạn và điều kiện hết hiệu lực

Mỗi ngoại lệ nên có ngày giờ bắt đầu và kết thúc. Thời hạn phải tương xứng với công việc cần thực hiện và rủi ro. Không dùng ngày hết hạn quá xa chỉ để tránh phải gia hạn.

Khi hết hạn, ngoại lệ phải tự chuyển sang trạng thái không còn hiệu lực trong policy evaluation. Pipeline nên deny hoặc yêu cầu xử lý lại nếu resource vẫn vi phạm. Không dựa vào việc owner nhớ tự xóa dòng waiver.

### 5. Có kiểm soát bù trừ

Nếu chưa thể áp dụng kiểm soát chuẩn, cần biện pháp khác làm giảm rủi ro. Ví dụ:
- Giới hạn source CIDR và port thay vì mở toàn bộ.
- Dùng WAF, rate limit, authentication hoặc mTLS cho endpoint công khai.
- Tăng cường log, alert và giám sát truy cập.
- Dùng credential ngắn hạn và giới hạn principal.
- Chỉ cho phép thay đổi trong maintenance window.
- Dùng network segmentation hoặc allowlist ở lớp khác.
- Tăng tần suất review và xác minh trạng thái.

Kiểm soát bù trừ cần có bằng chứng và owner. Một dòng “đã giám sát” không đủ nếu không nói rõ metric, alert, người nhận và hành động khi phát hiện bất thường.

### 6. Có bằng chứng và khả năng kiểm toán

Ngoại lệ cần liên kết đến request, incident, risk assessment, approval, policy result và remediation ticket. Những dữ liệu này giúp trả lời ai cho phép, vì sao và trong điều kiện nào.

## Trường dữ liệu tối thiểu của một exception record

Một exception record nên được lưu dưới dạng dữ liệu có cấu trúc, có thể kiểm tra tự động. Ví dụ:

~~~yaml
id: EXC-2026-0042
policy_id: network.no_public_admin_ingress
status: approved

scope:
  environment: production
  account: prod-platform
  region: ap-southeast-1
  resource_address: aws_security_group.api_edge
  resource_id: sg-0123456789abcdef0
  attributes:
    protocol: tcp
    port: 443
    source_cidr: 0.0.0.0/0

reason:
  summary: Public HTTPS is required for the approved customer API endpoint.
  business_context: Migration ticket MIG-2048
  alternatives_considered:
    - Private endpoint is not yet supported by the external client.
  risk_assessment: Public exposure is limited to TLS HTTPS on the designated edge group.

ownership:
  requester: team-api-platform
  owner: service-api-owner
  approver: security-duty-approver
  approval_reference: SEC-APR-8821

validity:
  starts_at: "2026-12-02T09:00:00Z"
  expires_at: "2026-12-16T09:00:00Z"
  review_at: "2026-12-09T09:00:00Z"

compensating_controls:
  - TLS is required at the load balancer.
  - WAF managed rules and rate limits are enabled.
  - Access logs and high-risk request alerts are enabled.

remediation:
  ticket: MIG-2048
  target_state: Move the client to the private endpoint.
  due_date: "2026-12-14"
~~~

Đây là schema minh họa do tổ chức định nghĩa, không phải định dạng mặc định của Terraform, OPA hoặc một cloud provider. Các trường phải được điều chỉnh theo hệ thống quản lý exception thực tế.

Các trường quan trọng:

| Trường | Mục đích |
| --- | --- |
| id | Định danh duy nhất để tham chiếu và audit |
| policy_id | Xác định chính xác quy tắc được miễn |
| status | Phân biệt draft, pending, approved, expired, revoked hoặc rejected |
| scope | Giới hạn môi trường, account, region, resource và thuộc tính |
| reason | Giải thích nhu cầu, bối cảnh và phương án đã xem xét |
| requester | Người/nhóm yêu cầu |
| owner | Người chịu trách nhiệm xử lý rủi ro và remediation |
| approver | Người có thẩm quyền phê duyệt |
| approval_reference | Liên kết đến quyết định hoặc ticket phê duyệt |
| starts_at / expires_at | Giới hạn thời gian hiệu lực |
| review_at | Thời điểm phải xem xét lại trước khi hết hạn |
| compensating_controls | Các biện pháp giảm rủi ro thay thế |
| remediation | Công việc và hạn hoàn tất để loại bỏ ngoại lệ |

Không lưu secret, token, private key hoặc dữ liệu cá nhân không cần thiết trong exception record. Chỉ lưu tham chiếu đến secret manager hoặc hệ thống quản lý quyền nếu cần.

## Vòng đời của một ngoại lệ

Một ngoại lệ nên đi qua các trạng thái rõ ràng:

1. **Requested:** người dùng tạo yêu cầu, nêu policy, resource, lý do và thời hạn mong muốn.
2. **Under review:** owner và các nhóm liên quan đánh giá phạm vi, tác động và biện pháp bù trừ.
3. **Approved:** approver có thẩm quyền chấp thuận; ngoại lệ bắt đầu có hiệu lực theo thời gian đã định.
4. **Active:** policy engine nhận diện ngoại lệ và chỉ miễn đúng điều kiện được cho phép.
5. **Review due:** đến ngày review, owner xác nhận còn cần hay có thể loại bỏ sớm.
6. **Renewed hoặc remediation:** nếu vẫn cần, yêu cầu gia hạn được đánh giá lại; nếu không, thực hiện remediation.
7. **Expired/Revoked/Closed:** ngoại lệ tự hết hạn, bị thu hồi hoặc được đóng sau khi tuân thủ trở lại.

Không nên cho phép trạng thái requested hoặc pending làm policy tự động pass. Chỉ ngoại lệ approved và còn hiệu lực mới có thể được xem xét trong enforcement. Việc đổi trạng thái cần có audit trail và quyền hạn phù hợp.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> UnderReview
    UnderReview --> Rejected
    UnderReview --> Approved
    Approved --> Active
    Active --> ReviewDue
    ReviewDue --> Renewed
    Renewed --> Active
    ReviewDue --> Remediation
    Active --> Revoked
    Active --> Expired
    Remediation --> Closed
    Revoked --> Closed
    Expired --> Closed
    Rejected --> [*]
    Closed --> [*]
~~~

Sơ đồ thể hiện vòng đời khái niệm. Trong hệ thống thực tế, Approved có thể chuyển thẳng sang Active khi thời gian bắt đầu đã đến; Expired có thể được ghi nhận tự động bởi policy engine hoặc workflow định kỳ.

## Quy trình yêu cầu và phê duyệt

### Bước 1: xác định vi phạm và nhu cầu

Người yêu cầu phải xác định finding hoặc policy bị ảnh hưởng, resource address, môi trường và hành động cụ thể. Nếu finding là false positive, mở yêu cầu sửa rule hoặc scanner thay vì xin miễn policy.

### Bước 2: đánh giá phương án tuân thủ

Trước khi xin ngoại lệ, xem xét liệu có thể đáp ứng policy bằng cách:
- Sửa cấu hình IaC.
- Dùng kiến trúc thay thế an toàn hơn.
- Giới hạn nguồn/đích, quyền hoặc thời gian.
- Chuyển workload sang dịch vụ có khả năng đáp ứng chuẩn.
- Tách resource hoặc môi trường để giảm phạm vi ảnh hưởng.

Chỉ xin ngoại lệ khi phương án tuân thủ chưa khả thi trong bối cảnh đã nêu.

### Bước 3: đánh giá rủi ro và kiểm soát bù trừ

Owner và reviewer xác định xác suất, mức độ tác động, khả năng phát hiện và khả năng phục hồi. Ghi rõ kiểm soát bù trừ, cách kiểm tra và người phản ứng khi có cảnh báo.

### Bước 4: phê duyệt đúng thẩm quyền

Approver xác nhận lý do, scope, thời hạn, kiểm soát bù trừ và remediation plan. Với ngoại lệ nhiều lĩnh vực, có thể cần nhiều approval, ví dụ security owner và data owner.

### Bước 5: phát hành exception record

Sau approval, ghi record vào nguồn quản lý được kiểm soát phiên bản hoặc hệ thống governance. Policy engine chỉ nhận dữ liệu từ nguồn đáng tin cậy và có thể xác thực tính toàn vẹn.

### Bước 6: kiểm tra enforcement

Chạy test để xác nhận:
- Resource đúng scope được miễn đúng policy.
- Resource khác vẫn bị policy chặn.
- Ngoại lệ chưa đến thời điểm bắt đầu không có hiệu lực.
- Ngoại lệ hết hạn hoặc bị thu hồi không còn được áp dụng.
- Ngoại lệ thiếu approver, lý do hoặc approval reference không được chấp nhận.

### Bước 7: theo dõi và đóng

Owner theo dõi finding, kiểm soát bù trừ và remediation ticket. Khi đã đáp ứng policy, xóa hoặc đóng exception theo quy trình và chạy lại policy để xác nhận không còn cần waiver.

## Thiết kế policy engine để chỉ chấp nhận ngoại lệ hợp lệ

Policy engine không nên chỉ kiểm tra một cờ exception: true. Cờ đơn giản như vậy có thể bị thêm vào cấu hình mà không có người phê duyệt hoặc thời hạn.

Một kiểm tra exception có trách nhiệm cần xác nhận ít nhất:

- Exception record tồn tại trong nguồn dữ liệu tin cậy.
- policy_id khớp chính xác policy đang vi phạm.
- Resource address/ID và environment khớp scope được duyệt.
- Trạng thái là approved hoặc active theo mô hình dữ liệu.
- Thời điểm hiện tại nằm trong khoảng hiệu lực.
- Requester, owner và approver được xác định.
- Approval reference hợp lệ.
- Lý do và kiểm soát bù trừ không rỗng.
- Ngoại lệ chưa bị revoke hoặc supersede.
- Các điều kiện bổ sung của policy vẫn được đáp ứng.

Nếu thiếu dữ liệu hoặc không xác minh được trạng thái approval, policy nên trả về deny hoặc inconclusive theo mức độ bắt buộc; không tự coi là pass.

### Logic đánh giá ở mức khái niệm

~~~text
Khi một resource vi phạm policy:
    Tìm exception record theo policy_id và resource scope

    Nếu không có record:
        DENY

    Nếu record chưa được phê duyệt:
        DENY

    Nếu record đã bị thu hồi hoặc hết hạn:
        DENY

    Nếu environment, account hoặc resource không khớp:
        DENY

    Nếu thiếu lý do, approver, approval reference hoặc owner:
        DENY

    Nếu kiểm soát bù trừ không đáp ứng điều kiện:
        DENY hoặc yêu cầu review

    Nếu mọi điều kiện hợp lệ:
        ALLOW đúng hành động và thuộc tính trong scope ngoại lệ

Các resource khác tiếp tục chịu policy gốc.
~~~

Điểm quan trọng là exception chỉ miễn một điều kiện xác định. Nó không tắt toàn bộ policy bundle và không làm thay đổi quyết định cho các resource không liên quan.

### Ví dụ Rego ở mức minh họa

Một policy Rego có thể định nghĩa helper kiểm tra exception. Ví dụ sau mô tả cấu trúc kiểm tra; cần điều chỉnh schema input, hàm thời gian và cách xác minh approval theo môi trường thực tế:

~~~rego
package iac.exceptions

import rego.v1

valid_exception(ex, violation) if {
    ex.status == "approved"
    ex.policy_id == violation.policy_id
    ex.scope.environment == violation.environment
    ex.scope.resource_address == violation.resource_address
    ex.reason.summary != ""
    ex.ownership.owner != ""
    ex.ownership.approver != ""
    ex.ownership.approval_reference != ""
    ex.compensating_controls[_] != ""
    time.parse_rfc3339_ns(ex.validity.starts_at) <= time.now_ns()
    time.now_ns() < time.parse_rfc3339_ns(ex.validity.expires_at)
}
~~~

Đây chỉ là phần minh họa điều kiện hợp lệ. Trong hệ thống production, không nên tin một chuỗi approver do người gửi PR tự khai báo. Cần xác minh approval reference từ hệ thống workflow hoặc dữ liệu được ký/kiểm soát; kiểm tra account, region, resource ID, thuộc tính cụ thể, trạng thái revoke và quyền approver. Cần có policy test cho dữ liệu thiếu, sai định dạng và thời gian biên.

## Giới hạn phạm vi ngoại lệ

Phạm vi quá rộng là một trong những nguyên nhân làm ngoại lệ trở thành lỗ hổng lâu dài.

Ví dụ scope không phù hợp:
- Miễn tất cả policy cho account production.
- Miễn toàn bộ network policy cho một repository.
- Cho phép mọi ingress từ Internet vì một endpoint cần HTTPS.
- Cho phép mọi principal có quyền quản trị vì một migration cần quyền đọc dữ liệu.
- Miễn policy cho mọi resource cùng tag temporary mà không kiểm tra owner.

Scope tốt cần xác định resource address hoặc ID, môi trường, account/project, region và thuộc tính cụ thể. Nếu có nhiều resource, liệt kê hoặc dùng selector có giới hạn rõ ràng và kiểm thử selector đó.

Ngoại lệ cũng cần giới hạn hành động. Ví dụ, cho phép ingress HTTPS/443 từ Internet không đồng nghĩa cho phép SSH/22, RDP/3389 hoặc mọi protocol. Nếu resource được thay thế và ID thay đổi, phải quyết định ngoại lệ có được chuyển sang resource mới hay cần review lại. Không tự động áp dụng exception cho đối tượng khác chỉ vì tên resource giống nhau.

## Thời hạn, hết hạn và gia hạn

### Chọn thời hạn phù hợp

Thời hạn nên phản ánh thời gian thực tế cần để hoàn thành remediation. Ví dụ:
- Một emergency mitigation có thể chỉ cần vài giờ hoặc vài ngày.
- Một migration có kế hoạch có thể cần một đến vài tuần.
- Một ngoại lệ phụ thuộc nhà cung cấp có thể cần thời hạn dài hơn nhưng phải có review định kỳ và kế hoạch giảm phụ thuộc.

Đây là ví dụ tham khảo; chính sách tổ chức cần quy định ngưỡng tối đa theo loại rủi ro. Ngoại lệ ảnh hưởng public exposure, dữ liệu nhạy cảm hoặc quyền quản trị nên có thời hạn ngắn và review thường xuyên hơn.

### Hết hạn phải có hiệu lực trong enforcement

Ngày hết hạn chỉ có giá trị nếu policy engine hoặc workflow kiểm tra nó. Cần xác định timezone rõ ràng, ưu tiên timestamp RFC 3339/UTC. Tránh lưu ngày không có giờ/múi giờ cho một quyết định cần hiệu lực chính xác.

Khi hết hạn:
- Exception không còn được dùng để cho phép vi phạm.
- Pipeline mới phải deny hoặc yêu cầu xử lý theo policy gốc.
- Hệ thống tạo cảnh báo/ticket cho owner.
- Resource đang tồn tại được đánh dấu cần remediation.
- Không tự động sửa tài nguyên production nếu remediation có thể gây gián đoạn; việc sửa cần quy trình phù hợp.

### Gia hạn không phải thao tác tự động

Owner cần gửi yêu cầu gia hạn trước khi hết hạn, nêu lý do vì sao remediation chưa hoàn thành, trạng thái kiểm soát bù trừ, tiến độ và thời hạn mới. Approver phải đánh giá lại rủi ro. Không tự động kéo dài expiry chỉ vì ticket chưa đóng.

Nếu approver không phản hồi trước hạn, ngoại lệ hết hiệu lực theo chính sách. Việc giữ ngoại lệ cần quyết định mới có bằng chứng, không phải mặc định gia hạn.

## Kiểm soát bù trừ và theo dõi khi ngoại lệ còn hiệu lực

Biện pháp bù trừ cần tương xứng với rủi ro được miễn. Một số ví dụ:

| Policy được miễn | Rủi ro | Kiểm soát bù trừ có thể dùng |
| --- | --- | --- |
| Public HTTPS endpoint | Tăng bề mặt tấn công Internet | WAF, TLS, authentication, rate limiting, DDoS protection và access logs |
| Private endpoint chưa khả thi | Traffic đi qua mạng công cộng | TLS/mTLS, source allowlist, token ngắn hạn và giám sát truy cập |
| Quyền IAM rộng trong migration | Principal có thể truy cập quá phạm vi | Session ngắn hạn, permission boundary, CloudTrail alert và giới hạn thời gian |
| Logging chưa đáp ứng chuẩn | Khó phát hiện hành vi bất thường | Log thay thế, alert, giám sát thủ công theo lịch và owner trực |
| Backup retention tạm chưa đạt | Khả năng phục hồi thấp hơn | Snapshot bổ sung, export dữ liệu và restore test trước thay đổi |

Mỗi biện pháp cần có tiêu chí kiểm tra. Ví dụ, “WAF bật” cần xác minh policy association, rule set và log delivery; “credential ngắn hạn” cần xác nhận thời gian sống và quyền thực tế. Nếu kiểm soát bù trừ không còn hoạt động, ngoại lệ có thể phải bị đình chỉ hoặc thu hồi ngay.

## Quản lý ngoại lệ trong Git và CI/CD

Exception record có thể được lưu trong repository policy riêng hoặc hệ thống governance chuyên dụng. Nếu lưu trong Git, cần kiểm soát:
- Chỉ người có quyền mới được sửa trạng thái và approval metadata.
- Mọi thay đổi đi qua pull request và review.
- CODEOWNERS hoặc branch protection yêu cầu reviewer phù hợp.
- Approval reference phải liên kết đến hệ thống có thẩm quyền.
- CI kiểm tra schema, scope, thời hạn và trạng thái.
- Policy engine chỉ đọc exception từ nhánh/bundle đã phát hành đáng tin cậy.
- Mọi lần dùng ngoại lệ được ghi lại trong policy report.

Không nên cho PR của người yêu cầu tự thêm exception record đã được đánh dấu approved rồi khiến pipeline tin ngay. Approval phải đến từ hệ thống hoặc danh tính được ủy quyền. Nếu dùng Git làm nguồn dữ liệu, cần bảo đảm thay đổi trạng thái approved được review độc lập và không thể tự merge bằng quyền của requester.

### Một pipeline xử lý ngoại lệ

~~~mermaid
flowchart TD
    A[Policy finding] --> B[Người owner tạo exception request]
    B --> C[Kiểm tra scope, reason, risk và controls]
    C --> D{Có đủ điều kiện?}
    D -- Không --> E[Reject hoặc yêu cầu bổ sung]
    D -- Có --> F[Approver có thẩm quyền quyết định]
    F --> G{Approved?}
    G -- Không --> H[Giữ policy deny]
    G -- Có --> I[Phát hành exception record có expiry]
    I --> J[Policy engine kiểm tra từng điều kiện]
    J --> K{Exception còn hiệu lực và đúng scope?}
    K -- Không --> L[Policy deny và cảnh báo owner]
    K -- Có --> M[Cho phép đúng vi phạm trong scope]
    M --> N[Theo dõi controls và remediation]
    N --> O{Đã khắc phục?}
    O -- Có --> P[Đóng exception và xác minh policy gốc pass]
    O -- Không --> Q{Đến hạn review/expiry?}
    Q -- Không --> N
    Q -- Có --> R[Gia hạn có review hoặc hết hạn]
~~~

Pipeline cần giữ kết quả policy gắn với đúng plan artifact. Nếu plan được tạo lại, phải đánh giá lại exception theo resource address, giá trị và môi trường của plan mới.

## Ví dụ: ngoại lệ tạm thời cho HTTPS public

Một API production cần public HTTPS trong khi khách hàng chưa thể chuyển sang private endpoint. Policy chung cấm ingress từ Internet vào workload, nhưng kiến trúc có một load balancer edge được phép nhận traffic công khai.

Một ngoại lệ hợp lệ có thể:
- Chỉ áp dụng cho security group của load balancer edge cụ thể.
- Chỉ cho phép TCP/443.
- Không miễn policy cho SSH, RDP hoặc các port khác.
- Chỉ áp dụng ở production account và region được xác định.
- Có lý do liên kết với migration ticket.
- Được security owner và service owner phê duyệt.
- Có WAF, TLS, authentication, rate limit và logging.
- Hết hạn sau thời gian chuyển đổi đã định.
- Có owner và ticket chuyển client sang private endpoint.

Policy engine cần xác minh resource address/ID, port, protocol, source CIDR, environment và expiry. Nếu một rule mới mở port 22 trên cùng security group, exception HTTPS không được phép làm rule đó pass. Nếu load balancer bị thay thế và security group ID/address thay đổi, cần đánh giá lại mapping trước khi chuyển exception.

Sau khi migration hoàn tất, nhóm gỡ rule public hoặc cập nhật kiến trúc, chạy plan và policy để chứng minh policy gốc pass. Sau đó đóng exception và lưu bằng chứng.

## Ví dụ: ngoại lệ quyền IAM trong migration

Một job migration cần đọc và ghi dữ liệu trong hai bucket trong 48 giờ. Policy chuẩn yêu cầu workload chỉ có quyền đọc ở một bucket. Nhóm không nên miễn toàn bộ policy IAM hoặc cấp AdministratorAccess.

Một ngoại lệ giới hạn có thể nêu:
- Principal/workload identity cụ thể.
- Hai bucket ARN cụ thể và action cần thiết.
- Thời gian bắt đầu/kết thúc rõ ràng.
- Session credential ngắn hạn.
- Cloud audit log và alert cho action nhạy cảm.
- Data owner và security owner phê duyệt.
- Migration ticket, owner và kế hoạch thu hồi quyền.

Sau khi migration kết thúc, nhóm thu hồi policy/role assignment tạm thời, xác minh không còn session hoặc credential được phép tiếp tục truy cập, chạy negative test và đóng ngoại lệ. Nếu job thất bại hoặc cần chạy lại, phải xin gia hạn theo quy trình thay vì tự kéo dài thời gian.

## Theo dõi ngoại lệ đang hoạt động

Tổ chức cần một inventory hoặc dashboard để trả lời:
- Có bao nhiêu exception đang active?
- Exception nào sắp hết hạn hoặc đã quá hạn?
- Policy nào có nhiều ngoại lệ nhất?
- Nhóm hoặc môi trường nào đang giữ nhiều waiver?
- Exception nào thiếu owner, approver hoặc remediation ticket?
- Kiểm soát bù trừ nào đang thất bại?
- Có ngoại lệ nào được gia hạn nhiều lần mà không có tiến triển?
- Có finding nào tiếp tục được miễn dù resource đã thay đổi?

Các chỉ số có thể gồm:
- Số lượng exception active theo severity và policy.
- Tỷ lệ exception hết hạn đúng hạn.
- Số ngày trung bình từ request đến close.
- Số lần gia hạn theo exception.
- Tỷ lệ remediation hoàn thành đúng hạn.
- Số lần policy engine từ chối do expired/revoked exception.
- Số finding được miễn theo resource/environment.

Không nên chỉ tối ưu giảm số lượng exception. Một số ngoại lệ có lý do chính đáng; điều quan trọng là phạm vi, rủi ro, kiểm soát và thời gian được quản lý tốt. Xu hướng tăng nhanh hoặc một policy có quá nhiều waiver có thể cho thấy policy thiết kế chưa phù hợp hoặc kiến trúc cần được cải thiện.

## Thu hồi và đóng ngoại lệ

Ngoại lệ có thể kết thúc theo nhiều cách:
- **Remediated:** hệ thống đã đáp ứng policy gốc.
- **Expired:** thời hạn kết thúc mà chưa được gia hạn hợp lệ.
- **Revoked:** approver hoặc security owner thu hồi do rủi ro thay đổi.
- **Superseded:** một exception mới thay thế với scope hoặc điều kiện khác.
- **Rejected:** yêu cầu không được chấp thuận.

Khi đóng:
1. Xác nhận resource đã tuân thủ policy hoặc ngoại lệ đã hết hiệu lực.
2. Gỡ rule/allowlist/annotation hoặc exception record khỏi nguồn enforcement theo quy trình.
3. Chạy lại policy trên plan hoặc trạng thái hiện tại.
4. Kiểm tra các kiểm soát bù trừ có thể được loại bỏ an toàn hay cần giữ lại.
5. Đóng remediation ticket và ghi người xác nhận.
6. Lưu approval, policy result và bằng chứng cuối cùng theo retention.

Không xóa lịch sử exception đã đóng. Giữ record ở trạng thái terminal để phục vụ audit và phân tích xu hướng. Nếu exception record bị xóa hoàn toàn, hệ thống có thể mất dấu vết vì sao một thay đổi trước đây được cho phép.

## Những sai lầm thường gặp

- **Dùng cờ bypass không có metadata:** không biết ai cho phép và vì sao.
- **Miễn toàn bộ policy hoặc account:** phạm vi rộng hơn nhu cầu thực tế.
- **Không có approver độc lập:** requester tự hợp thức hóa rủi ro của mình.
- **Thiếu expiry:** ngoại lệ trở thành cấu hình vĩnh viễn.
- **Expiry chỉ nằm trong ticket:** policy engine không kiểm tra nên vẫn cho phép sau ngày hết hạn.
- **Gia hạn tự động:** rủi ro tiếp tục tồn tại mà không có đánh giá mới.
- **Lý do chung chung:** reviewer không thể đánh giá nhu cầu và phương án thay thế.
- **Không có compensating controls:** tổ chức miễn kiểm soát mà không giảm rủi ro bằng biện pháp khác.
- **Không kiểm thử policy exception:** rule có thể vô tình miễn cả resource ngoài scope.
- **Tin metadata do requester tự khai:** trường approver có thể bị giả mạo nếu không xác minh nguồn.
- **Không theo dõi remediation:** ngoại lệ active nhưng không có tiến độ loại bỏ.
- **Xóa lịch sử khi đóng:** mất bằng chứng kiểm toán và khả năng truy vết.
- **Không xử lý resource replacement:** ngoại lệ có thể vô tình áp dụng cho một tài nguyên mới ngoài quyết định ban đầu.

## Checklist review một exception request

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Policy nào đang bị vi phạm? | Policy ID, version và finding |
| Vì sao cần ngoại lệ? | Lý do, bối cảnh nghiệp vụ/incident và hậu quả nếu không cấp |
| Đã xem xét phương án tuân thủ chưa? | Các phương án thay thế và lý do không phù hợp |
| Scope có đủ hẹp không? | Environment, account, region, resource ID/address và thuộc tính |
| Ai chịu trách nhiệm? | Requester, owner và nhóm hỗ trợ |
| Ai phê duyệt? | Approver có thẩm quyền và approval reference |
| Thời hạn có hợp lý không? | Start, expiry và review date |
| Rủi ro còn lại là gì? | Risk assessment và mức độ ảnh hưởng |
| Kiểm soát bù trừ có hiệu quả không? | Cấu hình, test, metric, alert và người phản ứng |
| Có kế hoạch loại bỏ không? | Remediation ticket, milestone và due date |
| Policy engine có kiểm tra record không? | Test đúng scope, sai scope, pending, expired và revoked |
| Có lưu dấu vết không? | Request, approval, policy decision và audit event |

Nếu thiếu một yếu tố trọng yếu, yêu cầu nên ở trạng thái pending hoặc rejected cho đến khi có đủ bằng chứng. Không coi việc ticket tồn tại là approval.

## Bài tập tự kiểm tra

Một dịch vụ production cần mở public HTTPS trong 10 ngày để hoàn tất migration. Policy hiện tại cấm public ingress trên workload. Nhóm đề xuất thêm một exception record với lý do “phục vụ migration”, nhưng chưa nêu resource ID, approver hoặc kiểm soát bù trừ.

Hãy đánh giá yêu cầu:
1. Vì sao lý do “phục vụ migration” chưa đủ để phê duyệt?
2. Những thông tin nào cần bổ sung để xác định đúng resource và scope?
3. Ai cần phê duyệt và ai là owner remediation?
4. Có thể giới hạn exception vào protocol, port và nguồn nào?
5. Những kiểm soát bù trừ nào phù hợp với endpoint public?
6. Policy engine cần kiểm tra điều kiện nào trước khi cho phép?
7. Điều gì phải xảy ra khi ngày thứ 10 kết thúc mà migration chưa hoàn tất?
8. Bằng chứng nào xác nhận ngoại lệ đã được đóng an toàn?

Gợi ý: yêu cầu cần nêu migration ticket, lý do chưa thể dùng private endpoint, resource address/ID, environment, account, region, port/protocol, requester, owner, approver, approval reference, start/expiry, controls và remediation deadline. Approver cần có thẩm quyền bảo mật và dịch vụ phù hợp. Policy chỉ miễn đúng HTTPS trên resource được duyệt; khi hết hạn, exception tự mất hiệu lực và policy gốc được áp dụng lại. Gia hạn cần đánh giá và approval mới.

Một ngoại lệ có trách nhiệm phải **cụ thể, có lý do, có owner, có người phê duyệt, có kiểm soát bù trừ và có thời hạn được enforcement tự động kiểm tra**. Khi ngoại lệ được quản lý như một phần của vòng đời policy, nhóm có thể xử lý nhu cầu đặc biệt mà vẫn giữ được ranh giới bảo mật, khả năng audit và mục tiêu đưa toàn bộ hạ tầng trở lại trạng thái tuân thủ.

