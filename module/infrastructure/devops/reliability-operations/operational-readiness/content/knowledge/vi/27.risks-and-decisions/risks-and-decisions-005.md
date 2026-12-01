# Thiết lập ngoại lệ có thời hạn, người sở hữu và điều kiện thu hồi

Trong quá trình chuẩn bị đưa dịch vụ vào production, đội có thể phát hiện một yêu cầu chưa đáp ứng: một dashboard chưa có đủ phân vùng, một dependency chưa hỗ trợ cơ chế xác thực mới, một runbook cần thêm bước xác minh hoặc một bài kiểm thử chưa thể hoàn thành trong cửa sổ phát hành. Đôi khi tổ chức cần cho phép một sai lệch tạm thời để tiếp tục công việc trong khi khắc phục. Nếu quyết định chỉ được ghi bằng một câu “đã chấp nhận rủi ro”, không có người chịu trách nhiệm và không có ngày kết thúc, sai lệch tạm thời dễ trở thành cấu hình mặc định.

**Thiết lập ngoại lệ có thời hạn, người sở hữu và điều kiện thu hồi** là quy trình ghi nhận, đánh giá, phê duyệt, giám sát và kết thúc một sai lệch có kiểm soát so với yêu cầu, tiêu chuẩn hoặc baseline đã được tổ chức quy định. Một ngoại lệ hợp lệ phải nêu rõ điều gì được phép lệch, trong phạm vi nào, vì sao cần thiết, rủi ro còn lại là gì, biện pháp bù nào đang bảo vệ dịch vụ, ai chịu trách nhiệm và khi nào quyền ngoại lệ hết hiệu lực hoặc bị thu hồi.

Trong module DevOps Reliability Operations, ngoại lệ có thể liên quan đến SLI/SLO, capacity, security, network, backup/restore, incident response, vendor dependency, monitoring hoặc hồ sơ readiness. Operational Readiness Review (ORR) cần nhìn thấy cả quyết định và bằng chứng: ngoại lệ được phê duyệt đúng thẩm quyền, có owner cụ thể, kiểm soát bù đã được xác minh, thời hạn rõ ràng và điều kiện đóng có thể kiểm tra. Việc phê duyệt ngoại lệ không tự biến một tiêu chí chưa đạt thành tiêu chí đã đạt.

## 1. Ngoại lệ là gì và khi nào cần dùng?

Ngoại lệ là một quyết định có kiểm soát cho phép một đối tượng cụ thể không đáp ứng đầy đủ một yêu cầu trong phạm vi hoặc thời hạn xác định. Ngoại lệ cần thiết khi có lý do hợp lệ, rủi ro có thể hiểu và giới hạn được, có biện pháp bù khả thi và có kế hoạch đưa hệ thống trở lại trạng thái tuân thủ.

### Các tình huống thường gặp

- Một dependency cũ chưa hỗ trợ mTLS; tổ chức cần một phương án kết nối tạm thời có giới hạn và ngày loại bỏ.
- Một cảnh báo ít quan trọng chưa được chuyển sang hệ thống mới; đội duy trì kênh giám sát thay thế trong thời gian migration.
- Một resource tạm thời cần quota cao hơn baseline trong cửa sổ migration đã duyệt.
- Một runbook chưa được tự động hóa; đội vận hành thực hiện thủ công theo quy trình có kiểm soát trong thời gian ngắn.
- Một SLO target tạm thời khác với mục tiêu dài hạn do giới hạn đã biết của dependency, có traffic cap và kế hoạch khắc phục.
- Một yêu cầu tài liệu chưa hoàn tất nhưng có evidence tương đương và owner chịu trách nhiệm bổ sung trước mốc xác định.

Không phải mọi thiếu sót đều có thể được ngoại lệ. Một số yêu cầu pháp lý, an toàn, bảo vệ dữ liệu hoặc kiểm soát bắt buộc có thể không được phép miễn trừ. Authority phải xác định ngoại lệ nào được phép theo policy và những điều kiện không thể chấp nhận.

### Ngoại lệ không phải cách hợp thức hóa thiếu kiểm soát

Không dùng ngoại lệ để:
- Che giấu test thất bại hoặc thiếu bằng chứng.
- Bỏ qua một rủi ro mà chưa xác định được phạm vi.
- Kéo dài một lỗi không có kế hoạch khắc phục.
- Cho phép truy cập rộng chỉ vì khó cấu hình least privilege.
- Bỏ qua yêu cầu pháp lý hoặc hợp đồng mà tổ chức không có thẩm quyền miễn trừ.
- Đánh dấu một criterion là Pass dù evidence cho thấy chưa đạt.
- Tránh thông báo cho người có trách nhiệm.
- Biến một quyết định khẩn cấp thành quyền truy cập lâu dài.

Ngoại lệ là một quyết định quản trị rủi ro có điều kiện, không phải một nhãn trạng thái để làm đẹp checklist.

## 2. Phân biệt exception, risk acceptance, waiver và workaround

Các thuật ngữ thường được dùng thay thế nhau nhưng có ý nghĩa khác nhau. Tổ chức cần định nghĩa chính thức để tránh một quyết định không rõ phạm vi hoặc thẩm quyền.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Exception** | Cho phép sai lệch khỏi một yêu cầu cụ thể trong phạm vi và thời hạn nhất định | Cho phép một integration dùng cơ chế auth tạm thời có kiểm soát |
| **Risk acceptance** | Người có thẩm quyền chấp nhận rủi ro còn lại sau khi xem xét evidence và biện pháp xử lý | Chấp nhận một khoảng downtime nhỏ trong maintenance window |
| **Waiver** | Miễn áp dụng một yêu cầu theo cơ chế policy được cho phép, thường có điều kiện và phạm vi xác định | Miễn một control không áp dụng cho loại workload cụ thể |
| **Workaround** | Cách vận hành tạm để duy trì chức năng hoặc giảm tác động | Tạm chuyển một chức năng sang read-only mode |
| **Temporary deviation** | Sai lệch kỹ thuật tạm thời cần được quản lý như ngoại lệ | Dùng một cấu hình network rule thay thế trong lúc migration |
| **Compensating control** | Kiểm soát khác được áp dụng để giảm rủi ro do yêu cầu gốc chưa đáp ứng | Egress allowlist và monitoring tăng cường trong lúc chờ mTLS |
| **Defect/remediation** | Vấn đề cần sửa để đưa hệ thống về trạng thái mong muốn | Fix retry loop gây quá tải database |

Một workaround không tự động là exception. Một exception có thể cho phép dùng workaround, nhưng vẫn cần đánh giá rủi ro và phê duyệt. Risk acceptance không có nghĩa là tổ chức đã sửa được defect. Waiver chỉ hợp lệ nếu policy xác định rõ ai có quyền cấp và điều kiện nào được miễn.

### Giữ riêng trạng thái kỹ thuật và quyết định rủi ro

Ví dụ, một security control test thất bại:
- Technical result: Fail.
- Risk assessment: High, do credential có thể bị lộ.
- Exception request: Proposed, nếu policy cho phép một giải pháp tạm.
- Compensating control: Egress restriction và credential rotation.
- Decision: Rejected hoặc approved with conditions bởi authority.
- Remediation: Thay dependency trước expiry.

Không đổi technical result thành Pass chỉ vì exception được duyệt.

## 3. Xác định yêu cầu và phạm vi ngoại lệ

Ngoại lệ phải đủ hẹp để người vận hành biết chính xác quyền nào được cấp và giới hạn ở đâu.

### Thông tin phạm vi tối thiểu

- Requirement/control ID và phiên bản policy.
- Service, application hoặc workload.
- Environment: development, staging, production hoặc DR.
- Account, project, cluster, namespace, region hoặc resource ID.
- Component/dependency liên quan.
- Data classification và nhóm người dùng bị ảnh hưởng.
- Hoạt động được phép thực hiện.
- Hoạt động bị cấm hoặc vẫn phải tuân thủ.
- Thời gian bắt đầu và thời điểm hết hạn.
- Trigger khiến ngoại lệ phải dừng sớm.
- Owner, approver và các bên cần được thông báo.

Không dùng phạm vi như “toàn bộ platform” nếu vấn đề chỉ xảy ra ở một service. Không mô tả quyền như “được truy cập admin tạm thời” mà thiếu account, resource, action, source network, thời hạn và người cấp quyền.

### Scope phải có thể thực thi

Một ngoại lệ tốt có thể được chuyển thành cấu hình hoặc policy rõ ràng. Ví dụ:

~~~text
Weak scope:
  Allow temporary access to production for troubleshooting.

Bounded scope:
  Subject: incident-response group
  Resource: order-api production namespace in region-a
  Actions: read logs and inspect pod status
  Excluded: secret read, exec, deployment and data export
  Source: approved bastion identity
  Start: approved change window
  Expiry: explicit UTC timestamp
  Trigger for revocation: incident closed or access no longer required
~~~

Phạm vi càng rộng thì rủi ro càng khó đánh giá. Nếu không thể xác định resource hoặc actor cụ thể, cần thu hẹp thiết kế trước khi xin phê duyệt.

## 4. Đánh giá lý do và phương án thay thế

Một yêu cầu ngoại lệ cần giải thích vì sao không thể đáp ứng yêu cầu gốc ngay và tại sao phương án được đề xuất là lựa chọn có thể chấp nhận.

### Câu hỏi cần trả lời

- Yêu cầu gốc là gì và mục đích kiểm soát của nó?
- Điều gì đang ngăn việc tuân thủ?
- Vấn đề bắt đầu khi nào và ảnh hưởng đến thành phần nào?
- Có phương án sửa đúng chuẩn trước thời điểm cần thiết không?
- Có thể giảm scope hoặc trì hoãn release không?
- Có thể tắt chức năng hoặc dùng degraded mode không?
- Có thể thay dependency hoặc provider không?
- Có biện pháp kỹ thuật nào loại bỏ nhu cầu ngoại lệ không?
- Vì sao biện pháp bù được chọn phù hợp?
- Chi phí, thời gian và rủi ro của từng phương án là gì?

### So sánh phương án

| Phương án | Tác động | Rủi ro | Khi phù hợp |
|---|---|---|---|
| Sửa triệt để trước go-live | Có thể trì hoãn release | Rủi ro còn lại thấp hơn nếu test đạt | Khi yêu cầu là blocker hoặc có thể sửa kịp |
| Giảm scope/disable feature | Giảm giá trị chức năng | Có thể ảnh hưởng business outcome | Khi phần còn lại vẫn an toàn |
| Workaround có kiểm soát | Duy trì dịch vụ trong giới hạn | Tăng tải vận hành hoặc lỗi thao tác | Khi workaround đã được kiểm thử |
| Exception time-bound | Cho phép sai lệch có điều kiện | Rủi ro tồn tại trong thời hạn | Khi policy cho phép và có kiểm soát bù |
| Defer launch | Dời thời điểm triển khai | Chi phí cơ hội | Khi rủi ro không thể chấp nhận |

Không nên chọn exception chỉ vì đó là phương án nhanh nhất. Nếu một thay đổi nhỏ hoặc giảm scope có thể loại bỏ rủi ro với chi phí hợp lý, ưu tiên phương án đó.

## 5. Đánh giá rủi ro trước khi phê duyệt

Risk assessment cần mô tả hậu quả nếu ngoại lệ bị khai thác hoặc kiểm soát bù thất bại. Không chỉ ghi “risk medium” mà thiếu lý do.

### Các chiều đánh giá

- **Likelihood:** khả năng sự kiện bất lợi xảy ra trong thời gian ngoại lệ.
- **Impact:** hậu quả đối với người dùng, dữ liệu, dịch vụ, tài chính, an toàn hoặc nghĩa vụ.
- **Exposure:** phạm vi resource, actor, tenant, network hoặc transaction bị tác động.
- **Duration:** thời gian rủi ro tồn tại.
- **Detectability:** khả năng phát hiện sớm khi kiểm soát thất bại.
- **Reversibility:** khả năng thu hồi quyền hoặc rollback.
- **Dependency:** rủi ro lan sang hệ thống hoặc service khác.
- **Control effectiveness:** mức độ biện pháp bù đã được kiểm thử.
- **Residual risk:** rủi ro còn lại sau khi áp dụng biện pháp bù.

### Mô hình đánh giá định tính

Có thể dùng ma trận likelihood/impact:

| Likelihood \ Impact | Low | Medium | High | Critical |
|---|---|---|---|---|
| Rare | Low | Low | Medium | High |
| Unlikely | Low | Medium | High | High |
| Possible | Medium | Medium | High | Critical |
| Likely | Medium | High | Critical | Critical |
| Almost certain | High | Critical | Critical | Critical |

Ma trận chỉ là công cụ hỗ trợ. Tổ chức cần dùng taxonomy và ngưỡng chính thức của mình. Một số rủi ro như lộ dữ liệu nhạy cảm, ảnh hưởng an toàn hoặc vi phạm nghĩa vụ bắt buộc có thể là điều kiện cấm ngoại lệ bất kể điểm số.

### Đánh giá trước và sau biện pháp bù

Ghi rõ:
- Inherent risk trước kiểm soát.
- Compensating controls.
- Evidence chứng minh controls hoạt động.
- Residual likelihood/impact.
- Uncertainty và giả định.
- Người có thẩm quyền chấp nhận residual risk.

Không giảm điểm rủi ro chỉ vì đã viết một control vào kế hoạch. Control phải được triển khai, kiểm thử hoặc có bằng chứng thực thi phù hợp.

## 6. Thiết kế biện pháp bù

Biện pháp bù phải giảm đúng rủi ro do yêu cầu gốc chưa đáp ứng. Một control chung chung như “monitor closely” không đủ nếu không xác định metric, threshold, owner và response.

### Các loại biện pháp bù

- **Preventive:** ngăn hành động hoặc exposure không được phép.
- **Detective:** phát hiện hoạt động bất thường hoặc control failure.
- **Corrective:** giảm tác động và phục hồi sau sự kiện.
- **Administrative:** quy trình phê duyệt, phân tách nhiệm vụ và review.
- **Technical:** network restriction, policy, encryption, rate limit, access scope hoặc isolation.
- **Operational:** giám sát tăng cường, dual control, manual verification hoặc on-call coverage.

### Ví dụ

| Yêu cầu chưa đạt | Rủi ro | Biện pháp bù có thể xem xét |
|---|---|---|
| Dependency chưa hỗ trợ mTLS | Giả mạo endpoint hoặc lộ dữ liệu | Egress allowlist, TLS peer validation, signed request, payload minimization và deadline migration |
| Chưa tự động hóa một bước runbook | Sai thao tác hoặc xử lý chậm | Checklist có peer verification, restricted role, audit log và diễn tập |
| Dashboard chi tiết chưa sẵn sàng | Phát hiện chậm | Synthetic checks, alert threshold, log query đã xác minh và owner trực |
| Capacity chưa đủ cho peak | Saturation và outage | Traffic cap, admission control, disable non-critical workload và capacity alert |
| Access review chưa hoàn tất | Quyền dư thừa | Freeze access change, JIT approval, short-lived access và audit review |
| Vendor chưa có status integration | Không biết trạng thái dependency | Health probe độc lập, support contact và manual escalation |

### Tiêu chí của control bù

Mỗi control cần có:
- Control ID và mục tiêu.
- Owner thực hiện.
- Phạm vi.
- Cách kích hoạt.
- Metric hoặc evidence.
- Threshold/expected result.
- Runbook khi fail.
- Tần suất kiểm tra.
- Hạn hiệu lực.
- Dependency và failure mode.
- Cách thu hồi.

Control bù không nên tạo một rủi ro mới lớn hơn. Ví dụ, dùng một tài khoản admin dùng chung để khắc phục thiếu quyền riêng có thể làm tăng rủi ro truy vết và credential compromise.

## 7. Chỉ định người sở hữu ngoại lệ

Ngoại lệ cần một người chịu trách nhiệm xuyên suốt từ khi mở đến khi đóng. Team name hoặc mailing list một mình không đủ nếu không có accountable individual/role.

### Vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Mô tả sai lệch, lý do, scope và bằng chứng |
| Exception owner | Chịu trách nhiệm theo dõi, control bù, remediation và đóng ngoại lệ |
| Service owner | Xác nhận ảnh hưởng đến service, SLO và readiness |
| Risk owner | Chịu trách nhiệm về rủi ro nghiệp vụ trong phạm vi được giao |
| Control owner | Vận hành và cung cấp evidence của compensating control |
| Security/privacy/legal specialist | Đánh giá chuyên môn khi loại rủi ro yêu cầu |
| Approver/authority | Quyết định phê duyệt, từ chối, gia hạn hoặc thu hồi |
| Reviewer | Kiểm tra độc lập scope, evidence và điều kiện |
| Operations/on-call | Theo dõi runtime, alert và thực hiện revocation khi trigger xảy ra |

Một người có thể giữ nhiều vai trò trong ngoại lệ nhỏ nếu policy cho phép, nhưng cần tránh tự phê duyệt rủi ro của chính mình khi yêu cầu separation of duties.

### Trách nhiệm của exception owner

Owner phải:
- Xác nhận scope vẫn chính xác.
- Duy trì control bù.
- Theo dõi metric và alert.
- Quản lý remediation plan.
- Nhắc và xử lý trước expiry.
- Báo cáo khi điều kiện thay đổi.
- Yêu cầu gia hạn trước khi hết hạn nếu thật sự cần.
- Thực hiện revocation/closure.
- Lưu evidence và cập nhật risk register.

Owner không thể chuyển trách nhiệm bằng cách chỉ tạo ticket rồi để ticket không có người theo dõi.

### Thay đổi owner

Khi owner rời team hoặc đổi vai trò:
1. Chỉ định owner mới.
2. Bàn giao scope, rationale, controls và open actions.
3. Xác nhận owner mới nhận trách nhiệm.
4. Cập nhật record và audit.
5. Nếu chưa có owner mới, escalate và cân nhắc suspend exception.

Ngoại lệ không nên tiếp tục chỉ vì không ai biết nó tồn tại.

## 8. Xác định authority phê duyệt

Quyền phê duyệt phụ thuộc loại yêu cầu, mức rủi ro và policy. Không phải service owner nào cũng có quyền miễn trừ security, privacy, safety hoặc nghĩa vụ pháp lý.

### Approval matrix tham khảo

| Loại ngoại lệ | Bên cần tham gia | Authority quyết định |
|---|---|---|
| Vận hành mức thấp, phạm vi hẹp | Service owner, operations | Role được policy chỉ định |
| SLO/capacity ảnh hưởng customer journey | Service owner, SRE, business owner | Service/business authority theo risk appetite |
| Security control | Security owner và service owner | Security authority được ủy quyền |
| Privacy/data processing | Privacy/legal và data owner | Authority theo policy và nghĩa vụ áp dụng |
| Network/IAM privileged access | Platform/security | Owner của control hoặc delegated authority |
| Backup/DR/RPO | Data owner, continuity lead, service owner | Business continuity/risk authority |
| Vendor/contract deviation | Procurement, legal, security, vendor owner | Contract/risk authority |
| Safety hoặc regulatory requirement | Chuyên gia và authority có thẩm quyền | Theo policy/luật áp dụng; có thể không được miễn trừ |

Đây là ví dụ phân vai, không phải ma trận pháp lý hoặc thẩm quyền chung. Tổ chức phải dùng delegation of authority và policy hiện hành.

### Approval phải có nội dung

- Decision: approve, reject, defer hoặc revoke.
- Scope được phê duyệt.
- Residual risk được chấp nhận.
- Compensating controls bắt buộc.
- Start time và expiry.
- Conditions/trigger for revocation.
- Owner và remediation deadline.
- Review cadence.
- Approver identity/role.
- Rationale và evidence đã xem.

Một email “OK” không đủ nếu không xác định ngoại lệ nào, phiên bản nào và điều kiện gì được chấp thuận.

## 9. Thiết lập thời hạn và quy tắc hết hạn

Thời hạn là thuộc tính bắt buộc của ngoại lệ tạm thời. Không để trạng thái “until further notice”.

### Xác định expiry

Expiry nên:
- Là timestamp cụ thể, có timezone rõ ràng.
- Phù hợp với thời gian cần thiết để remediation.
- Không vượt maximum duration theo policy.
- Có đủ thời gian review trước khi hết hạn.
- Gắn với một remediation milestone.
- Được enforcement bởi hệ thống nếu có thể.

Ví dụ, ngày và giờ UTC cụ thể rõ hơn “giữa tháng 12”. Thời gian trong record và alert nên dùng UTC để tránh nhầm timezone.

### Phân biệt expiry và review date

- **Review date:** ngày cần xem lại trạng thái, evidence và tiến độ.
- **Expiry date:** thời điểm quyền ngoại lệ chấm dứt.
- **Remediation deadline:** hạn hoàn thành công việc đưa hệ thống về trạng thái tuân thủ.

Ba mốc có thể khác nhau. Review date thường đến trước expiry; remediation deadline nên đủ sớm để kiểm thử và xác nhận trước khi ngoại lệ hết hạn.

### Không tự gia hạn

Khi đến expiry:
- Quyền ngoại lệ chấm dứt theo policy.
- Control bù có thể tiếp tục chạy nhưng không thay thế quyết định mới.
- Hệ thống cần block hoặc revert cấu hình nếu khả thi.
- Nếu chưa khắc phục, owner phải xin gia hạn trước expiry.
- Nếu không có approval mới, phải suspend hoạt động phụ thuộc ngoại lệ hoặc chuyển sang trạng thái an toàn.

Không để ticket mở hoặc lịch nhắc nhở thay thế việc hết hiệu lực. Nếu hệ thống không thể tự enforcement, cần một thủ tục vận hành có owner, alert và bằng chứng xác nhận.

## 10. Định nghĩa điều kiện thu hồi ngoại lệ

Ngoài expiry theo thời gian, ngoại lệ cần các trigger thu hồi sớm khi rủi ro thay đổi hoặc điều kiện phê duyệt không còn đúng.

### Trigger thu hồi phổ biến

- Remediation hoàn tất và kiểm thử xác nhận yêu cầu gốc đã đạt.
- Scope thay đổi vượt phạm vi được phê duyệt.
- Control bù mất hiệu lực hoặc alert không hoạt động.
- Risk/impact tăng vượt ngưỡng đã chấp nhận.
- Xuất hiện incident liên quan.
- Phát hiện misuse, unauthorized access hoặc data exposure.
- Owner không còn đảm nhiệm và chưa có người thay thế.
- Vendor/dependency thay đổi điều khoản hoặc security posture.
- Evidence trở nên stale hoặc không thể xác minh.
- Có yêu cầu từ authority hoặc thay đổi policy.
- Expiry đến hạn mà chưa được gia hạn.
- Điều kiện nghiệp vụ khiến workaround không còn an toàn.

### Trigger phải có hành động

Không chỉ ghi “thu hồi nếu có vấn đề”. Với mỗi trigger, cần xác định:
- Tín hiệu phát hiện.
- Ngưỡng hoặc điều kiện.
- Người đánh giá.
- Người có quyền ra quyết định.
- Hành động tức thời.
- Thời gian tối đa để hành động.
- Kênh thông báo.
- Evidence ghi lại.

Ví dụ:

| Trigger | Hành động |
|---|---|
| Egress destination ngoài allowlist | Block flow, revoke credential nếu cần và mở security incident |
| JIT access hết thời hạn | Revoke session/token và xác minh không còn session tồn tại |
| Control bù không phát alert | Suspend ngoại lệ hoặc chuyển workload sang safe mode |
| Traffic vượt cap | Reject/queue theo policy hoặc disable chức năng đã xác định |
| Owner không phản hồi review | Escalate; không tự động gia hạn |
| Expiry đến hạn | Revert/block theo runbook nếu chưa có approval mới |

### Thu hồi phải được kiểm thử

Nếu ngoại lệ cấp một quyền hoặc cấu hình, cần biết cách gỡ:
- Revoke token/certificate/role.
- Remove temporary firewall rule.
- Disable feature flag.
- Restore policy baseline.
- Stop temporary resource.
- Re-route traffic.
- Quarantine data hoặc queue.
- Xác minh không còn credential/cache/session tồn tại.

Một ngoại lệ không có đường thu hồi đáng tin cậy có thể khó kiểm soát hơn rủi ro ban đầu.

## 11. Giám sát ngoại lệ trong thời gian hiệu lực

Ngoại lệ đã được phê duyệt vẫn cần được theo dõi. Rủi ro có thể thay đổi trong vài phút sau deployment hoặc khi dependency bị tấn công.

### Monitoring plan

Mỗi ngoại lệ cần nêu:
- Metric/log/audit signal.
- Baseline và threshold.
- Data source và freshness.
- Dashboard/query.
- Alert route và severity.
- Owner trực.
- Review cadence.
- Runbook khi control bù fail.
- Điều kiện tạm dừng hoặc thu hồi.

Ví dụ, ngoại lệ tạm thời cho phép một service gọi dependency qua một egress route giới hạn cần theo dõi destination, volume, certificate validation, request error và thời gian còn lại của ngoại lệ.

### Alert trước expiry

Nên tạo nhắc nhở theo nhiều mốc:
- Trước expiry đủ thời gian remediation.
- Trước review date.
- Khi remediation milestone trễ.
- Khi control bù fail.
- Khi owner hoặc approver thay đổi.

Khoảng nhắc phụ thuộc thời gian xử lý. Một ngoại lệ kéo dài 7 ngày có thể cần cảnh báo trước 3 ngày và 1 ngày; một quyền JIT 30 phút cần enforcement tức thời. Không dùng một cadence chung cho mọi loại.

### Dashboard exception register

Dashboard có thể hiển thị:
- Active exceptions theo service và risk.
- Expiry trong 7/14/30 ngày.
- Overdue remediation.
- Missing owner/approver.
- Control bù đang fail.
- Exception quá hạn chưa đóng.
- Renewals pending.
- Exceptions liên quan incident.
- Risk acceptance theo business unit.

Dashboard chỉ hỗ trợ quản lý; source of truth vẫn là exception record có lịch sử và authority.

## 12. Quản lý gia hạn

Gia hạn là một quyết định mới dựa trên tình trạng hiện tại, không phải thao tác cập nhật ngày hết hạn.

### Điều kiện xem xét gia hạn

- Vì sao remediation chưa hoàn tất?
- Có tiến độ và evidence cụ thể không?
- Rủi ro có tăng hay giảm?
- Control bù còn hiệu lực và đã được test gần đây không?
- Có phương án thay thế hoặc giảm scope không?
- Owner còn phù hợp không?
- Có incident hoặc thay đổi policy kể từ lần duyệt trước không?
- Thời gian gia hạn cần thiết là bao lâu?
- Có cần authority cao hơn do tổng thời gian kéo dài không?

### Renewal record

Lưu:
- Exception ID gốc.
- Kỳ gia hạn mới.
- Rationale.
- Risk reassessment.
- Evidence mới.
- Control bù và kết quả kiểm tra.
- Remediation progress.
- Approver và decision.
- Expiry mới.
- Giới hạn tổng thời gian hoặc số lần gia hạn theo policy.

Không sửa mất lịch sử expiry cũ. Giữ renewal như một decision event hoặc version mới.

### Gia hạn nhiều lần

Nếu một ngoại lệ liên tục được gia hạn:
- Xem xét đây có phải vấn đề thiết kế hoặc thiếu ngân sách.
- Chuyển thành remediation project có sponsor.
- Đánh giá lại risk appetite.
- Cân nhắc thay vendor hoặc kiến trúc.
- Escalate tới authority cao hơn.
- Có thể từ chối gia hạn và yêu cầu disable/defer.

Một ngoại lệ kéo dài không giới hạn về bản chất đã trở thành trạng thái vận hành lâu dài nhưng thiếu governance.

## 13. Tích hợp ngoại lệ với change và release management

Ngoại lệ thường cần thay đổi cấu hình, quyền, routing hoặc behavior. Vì vậy, exception record cần liên kết với change và deployment record.

### Trước khi thay đổi

- Exception đã được phê duyệt.
- Scope và environment khớp.
- Control bù sẵn sàng.
- Runbook và rollback được cập nhật.
- Monitoring/alert đã cấu hình.
- Owner/on-call đã nhận thông tin.
- Expiry enforcement được thiết lập.
- Test trong môi trường phù hợp đã đạt.

### Trong triển khai

- Gắn Exception ID vào change.
- Ghi actor, timestamp và resource.
- Xác minh cấu hình thực tế.
- Chạy test xác nhận control bù.
- Theo dõi metric sau thay đổi.
- Dừng rollout nếu điều kiện phê duyệt không còn đúng.

### Sau triển khai

- Ghi kết quả và evidence.
- Xác nhận ngoại lệ active đúng scope.
- Ghi remediation milestone.
- Gắn alert và dashboard.
- Đặt review/expiry reminders.
- Cập nhật ORR hoặc risk register.

Không triển khai trước rồi xin approval hồi tố như một cách vận hành thông thường. Emergency exception có thể có quy trình riêng nhưng phải được ghi nhận, review và phê chuẩn sau theo policy.

## 14. Quy trình emergency exception

Trong incident nghiêm trọng, có thể cần một quyết định tạm thời nhanh hơn quy trình bình thường, ví dụ mở một network route để phục hồi dịch vụ hoặc cấp JIT privilege để containment.

### Điều kiện

- Có incident ID và lý do khẩn cấp.
- Hành động cần thiết để giảm tác động hoặc bảo vệ hệ thống.
- Scope tối thiểu có thể thực hiện.
- Authority khẩn cấp được policy chỉ định.
- Thời hạn rất ngắn và rõ ràng.
- Logging/audit bắt buộc.
- Có người giám sát.
- Có rollback/revoke procedure.
- Có post-incident review và ratification theo thời hạn.

### Emergency exception record

Tối thiểu ghi:
- Incident ID.
- Exception ID.
- Requester/actor.
- Resource/action.
- Business/technical reason.
- Approver hoặc emergency authority.
- Start/end time.
- Control bù.
- Audit reference.
- Revoke trigger.
- Post-incident reviewer.

Nếu không thể có approval trước vì tính cấp bách, policy phải xác định ai được phép hành động, giới hạn quyền và thời hạn review sau. Không tự tạo quyền khẩn cấp ngoài delegation đã được tổ chức phê duyệt.

### Kết thúc emergency exception

Khi incident chuyển monitoring/resolved:
1. Thu hồi quyền hoặc cấu hình tạm.
2. Xác minh trạng thái baseline.
3. Kiểm tra credential/session/cache.
4. Đối chiếu audit.
5. Ghi kết quả và thời điểm.
6. Tạo remediation/change nếu cần.
7. Review việc sử dụng quyền khẩn cấp.
8. Đóng exception.

Không để emergency access tồn tại sau khi incident kết thúc chỉ vì chưa có ai nhắc.

## 15. Khi nào không được dùng ngoại lệ để cho phép go-live?

Có những khoảng trống readiness làm rủi ro không thể chấp nhận hoặc không thể bù đủ. Trong trường hợp đó, cần hoãn triển khai, giảm scope hoặc disable capability.

### Các dấu hiệu blocker

- Không xác định được owner hoặc authority.
- Không biết dữ liệu nào bị ảnh hưởng.
- Không có biện pháp bù khả thi.
- Control bù không thể giám sát hoặc thu hồi.
- Rủi ro vượt appetite hoặc có tác động critical.
- Không đáp ứng yêu cầu bắt buộc mà tổ chức không có quyền miễn trừ.
- Backup/restore hoặc DR không đạt mục tiêu bắt buộc cho dữ liệu trọng yếu.
- Không thể ngăn split-brain hoặc mất integrity.
- Không có khả năng phát hiện hoặc ứng phó sự cố bảo mật trọng yếu.
- Ngoại lệ sẽ tạo quyền truy cập rộng, lâu dài hoặc không thể audit.
- Expiry không thể thực thi và không có owner theo dõi.

### Cách quyết định

Có thể:
- Defer go-live.
- Disable chức năng bị ảnh hưởng.
- Giới hạn tenant/region/traffic.
- Chuyển sang read-only/degraded mode.
- Dùng một dependency thay thế đã được xác minh.
- Chia release thành nhiều giai đoạn.
- Chỉ triển khai sau khi criterion đạt và retest pass.

Không dùng “Ready with actions” để che một blocker bắt buộc. Nếu tổ chức cho phép launch có điều kiện, phải có authority, scope, control, expiry và risk acceptance hợp lệ.

## 16. Vòng đời ngoại lệ

Một lifecycle rõ ràng giúp mọi người biết ngoại lệ đang ở trạng thái nào và hành động tiếp theo là gì.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Scope and evidence complete
    Submitted --> Assessing: Risk review starts
    Assessing --> Rejected: Risk not acceptable
    Assessing --> Approved: Authority approves
    Assessing --> NeedsChanges: More controls/evidence
    NeedsChanges --> Submitted: Updated request
    Approved --> Active: Controls verified and change applied
    Active --> Monitoring: Runtime exception in effect
    Monitoring --> Remediating: Fix in progress
    Remediating --> Closed: Baseline restored and verified
    Monitoring --> RenewalReview: Renewal requested before expiry
    RenewalReview --> Monitoring: Renewal approved
    RenewalReview --> Revoked: Renewal denied or conditions fail
    Monitoring --> Revoked: Trigger or expiry
    Revoked --> Closed: Access/configuration removed and verified
    Rejected --> Closed
    Closed --> [*]
~~~

### Ý nghĩa trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang chuẩn bị request |
| Submitted | Đã gửi đủ thông tin để review |
| Assessing | Đang đánh giá risk và control |
| NeedsChanges | Thiếu scope/evidence hoặc cần sửa control |
| Approved | Được phê duyệt nhưng chưa chắc đã triển khai |
| Active | Sai lệch đã được áp dụng trong scope được duyệt |
| Monitoring | Đang giám sát ngoại lệ và remediation |
| Remediating | Đang đưa hệ thống về trạng thái tuân thủ |
| RenewalReview | Đang xét gia hạn trước expiry |
| Revoked | Quyền ngoại lệ đã bị thu hồi hoặc hết hiệu lực |
| Rejected | Không được chấp thuận |
| Closed | Đã xác minh kết thúc và lưu record |

Không chuyển trực tiếp từ Approved sang Closed nếu chưa có bằng chứng rằng ngoại lệ đã được triển khai rồi kết thúc, hoặc request được hủy trước khi áp dụng. Giữ lịch sử trạng thái để audit.

## 17. Mẫu exception record

Mẫu YAML dưới đây minh họa một ngoại lệ tạm cho egress tới dependency chưa hỗ trợ mTLS. Các giá trị và thời hạn là ví dụ; cần thay bằng policy, resource và authority thực tế.

~~~yaml
exception:
  id: EXC-ORDER-API-2026-004
  title: "Temporary outbound connection to legacy fulfilment dependency"
  status: monitoring

  requirement:
    control_id: NET-MTLS-004
    policy_version: "network-security-v3"
    description: "Production service-to-service traffic must use approved mutual authentication"

  scope:
    service: order-api
    environment: production
    region: region-a
    workload: fulfilment-adapter
    destination_id: legacy-fulfilment-api
    allowed_action: "HTTPS request to approved host and port"
    excluded_actions:
      - "Access to other destinations"
      - "Unrestricted data export"
      - "Credential sharing"

  rationale:
    reason: "The dependency does not support mTLS during the agreed migration window"
    alternatives_considered:
      - "Defer the integration release"
      - "Disable fulfilment automation"
    selected_option: "Temporary bounded connection with compensating controls"

  risk:
    inherent_level: high
    impact: "Unauthorized interception or destination impersonation"
    likelihood: possible
    residual_level: medium
    assumptions:
      - "Destination certificate validation remains enabled"
      - "Egress policy is restricted to the approved endpoint"

  controls:
    - id: CTRL-EXC-001
      description: "Egress allowlist for the exact destination"
      owner: platform-network
      evidence: "network-policy-test-reference"
      monitor: "egress-deny-and-destination-dashboard"
    - id: CTRL-EXC-002
      description: "Payload minimization and signed request"
      owner: commerce-platform
      evidence: "contract-and-signature-test-reference"
      monitor: "integration-security-alert"

  ownership:
    requester: "commerce-platform-lead"
    exception_owner: "fulfilment-service-owner"
    risk_owner: "commerce-business-owner"
    control_owners:
      - platform-network
      - commerce-platform
    approver: "delegated-security-authority"

  decision:
    result: approved_with_conditions
    rationale: "Limited scope and tested compensating controls"
    approved_at: "2026-12-01T09:00:00Z"
    approval_reference: "security-decision-reference"

  lifecycle:
    starts_at: "2026-12-01T10:00:00Z"
    review_at: "2026-12-05T10:00:00Z"
    remediation_deadline: "2026-12-12T17:00:00Z"
    expires_at: "2026-12-15T17:00:00Z"
    max_renewals: 1

  revocation:
    triggers:
      - "Destination changes"
      - "Certificate validation fails"
      - "Compensating control alert is unavailable"
      - "Unauthorized outbound traffic detected"
      - "Expiry reached without approved renewal"
    runbook: "temporary-egress-exception-revocation"
    verify_after_revoke: true

  audit:
    related_change: "change-reference"
    related_risk: "risk-register-reference"
    evidence_index: "evidence-index-reference"
    last_reviewed: "2026-12-01"
    next_review: "2026-12-05"
~~~

Mẫu chỉ là minh họa cấu trúc. Không lưu secret, private key, token hoặc thông tin truy cập trực tiếp. Các reference cần trỏ đến nguồn chuẩn có kiểm soát quyền. Nếu ngoại lệ đã hết hạn, record cần chuyển sang Revoked/Closed theo kết quả enforcement, không giữ status Monitoring vô thời hạn.

## 18. Ví dụ: ngoại lệ tạm cho dependency chưa hỗ trợ mTLS

Order API cần gửi event đến một hệ thống fulfilment cũ. Hệ thống nhận chỉ hỗ trợ TLS server authentication và chưa thể triển khai mTLS trong thời gian ngắn.

### Request

Đội tích hợp đề xuất ngoại lệ cho một destination, một workload và một environment. Request ghi:
- Requirement mTLS đang chưa đạt.
- Destination và certificate identity đã xác minh.
- Payload chỉ gồm order reference, delivery status và event ID.
- Không gửi customer profile hoặc payment data.
- Egress chỉ cho phép host/port cụ thể.
- Signed request và replay protection được bật.
- Expiry được đặt trước thời điểm vendor cam kết hỗ trợ mTLS.
- Owner là service owner; security authority quyết định.

### Đánh giá và phê duyệt

Security reviewer xem threat model, certificate validation, DNS/egress controls, payload, signing key và audit. Reviewer xác nhận control bù đã được test. Business owner xác nhận nếu integration bị dừng, đơn hàng có thể được xử lý theo quy trình thủ công trong thời gian giới hạn.

Authority phê duyệt với điều kiện:
- Chỉ destination đã xác định.
- Không mở egress rộng.
- Alert cho destination drift.
- Review giữa kỳ.
- Migration hoàn tất trước expiry.
- Nếu certificate hoặc control bù fail, flow bị dừng.

### Giám sát và thu hồi

Trong thời gian ngoại lệ, dashboard theo dõi request volume, destination, certificate status và policy deny. Khi vendor cung cấp mTLS:
1. Triển khai cấu hình mới.
2. Chạy positive/negative test.
3. Xác minh runtime dùng mTLS.
4. Gỡ temporary allowlist/exception.
5. Kiểm tra không còn connection cũ.
6. Lưu evidence và đóng exception.

Nếu vendor trễ, owner phải xin renewal trước expiry kèm risk reassessment. Nếu không được duyệt, integration phải dừng hoặc chuyển sang workaround đã phê duyệt.

## 19. Ví dụ: exception cho capacity trong một release có điều kiện

Một service đã load test nhưng chỉ đạt 80% peak demand dự kiến. Đội đề xuất release với traffic cap trong khi hoàn thiện tối ưu database.

### Phân tích

- Criterion capacity chưa đạt ở peak demand.
- Load test là evidence cho thấy bottleneck.
- Traffic cap giới hạn request rate dưới mức đã kiểm chứng.
- Non-critical batch bị tạm hoãn.
- Dashboard theo dõi saturation, queue age, p99 latency và rejected requests.
- Có runbook tự động hoặc thủ công để giảm traffic/disable feature.
- Business owner xác nhận mức chức năng tạm thời.
- Exception có expiry và remediation deadline.

### Điều kiện phê duyệt

Chỉ xem xét nếu policy cho phép và không có blocker bắt buộc khác. Traffic cap phải được enforce và test; không dựa vào lời hứa người trực sẽ theo dõi. Nếu traffic vượt cap, hệ thống phải reject/queue theo cách an toàn và thông báo phù hợp.

### Điều kiện thu hồi

- SLO vượt ngưỡng.
- Saturation tăng kéo dài.
- Queue age vượt giới hạn.
- Traffic cap không hoạt động.
- Có incident liên quan.
- Expiry đến hạn.

Nếu không thể đảm bảo traffic cap hoặc dữ liệu giao dịch an toàn, cần hoãn release thay vì dùng exception để hợp thức hóa capacity chưa đạt.

## 20. Đưa exception vào Operational Readiness Review

ORR cần xác định mọi ngoại lệ ảnh hưởng readiness và đánh giá chúng theo cùng một chuẩn.

Các câu hỏi cần trả lời:

- Có inventory ngoại lệ theo service và control không?
- Mỗi ngoại lệ có requirement ID và policy version không?
- Scope có cụ thể tới environment/resource/destination/action không?
- Lý do và phương án thay thế đã được đánh giá chưa?
- Inherent và residual risk có evidence không?
- Có compensating controls đã triển khai và kiểm thử không?
- Mỗi ngoại lệ có exception owner và risk owner không?
- Approver có đúng delegation/authority không?
- Start, review, remediation deadline và expiry có timestamp rõ không?
- Có trigger thu hồi sớm và runbook revoke không?
- Hệ thống có thực thi expiry hoặc có owner/enforcement procedure không?
- Renewal có yêu cầu reassessment và approval mới không?
- Exception có liên kết change, incident, risk register và evidence index không?
- Emergency exception có post-incident review không?
- Các yêu cầu không thể miễn trừ có được phân biệt rõ không?
- Ngoại lệ có ảnh hưởng tới go-live decision hoặc degraded mode không?
- Có ngoại lệ quá hạn, thiếu owner hoặc control bù đang fail không?

### Trạng thái readiness

| Trạng thái | Điều kiện liên quan đến ngoại lệ |
|---|---|
| **Ready** | Không có ngoại lệ mở hoặc các ngoại lệ được phép đều có scope, authority, owner, control bù, expiry và revocation đã xác minh |
| **Ready with actions** | Có ngoại lệ được chấp thuận theo policy, residual risk nằm trong appetite, điều kiện bù được enforce và remediation có thời hạn |
| **Not ready** | Có blocker không được phép miễn trừ, thiếu authority/owner, control bù không hoạt động hoặc không thể thu hồi khi cần |

Không đánh giá Ready chỉ vì tất cả exception request đã được approve. Cần xác minh ngoại lệ thực tế đang chạy đúng scope và control bù còn hiệu lực.

## 21. Chỉ số quản lý ngoại lệ

Metrics giúp phát hiện ngoại lệ đang tích tụ hoặc mất kiểm soát.

### Chỉ số gợi ý

- Active exceptions count.
- Active exceptions by risk level.
- Exceptions without accountable owner.
- Exceptions without valid approver.
- Exceptions expiring in 7/14/30 days.
- Overdue remediation actions.
- Expired exceptions still active.
- Renewals per exception.
- Average exception age.
- Compensating-control failure rate.
- Revocation time after trigger.
- Percentage of exceptions with tested revocation.
- Exceptions linked to incidents.
- Percentage reviewed before expiry.

Không tối ưu bằng cách đặt mục tiêu “zero exception” nếu điều đó khuyến khích che giấu sai lệch. Mục tiêu là ngoại lệ minh bạch, giới hạn, được theo dõi và đóng đúng hạn.

### Review định kỳ

Một cuộc review nên:
- Xem ngoại lệ rủi ro cao trước.
- Xác minh owner còn đúng.
- Kiểm tra control bù và evidence mới.
- Đối chiếu remediation progress.
- Xem xét trigger đã xuất hiện chưa.
- Quyết định tiếp tục, thu hẹp, gia hạn hoặc thu hồi.
- Ghi decision và approver.

## 22. Những sai lầm thường gặp

**Ngoại lệ không có expiry.** Sai lệch trở thành trạng thái lâu dài. Cần timestamp cụ thể và enforcement.

**Chỉ ghi tên team làm owner.** Không ai chịu trách nhiệm theo dõi. Cần accountable role/person và backup.

**Phê duyệt mà không có scope.** Quyền có thể bị dùng rộng hơn dự kiến. Cần service, environment, resource, actor và action cụ thể.

**Biện pháp bù chỉ nằm trên kế hoạch.** Rủi ro không thực sự được giảm. Cần implementation và evidence kiểm thử.

**Không có điều kiện thu hồi.** Khi control fail, đội không biết phải dừng thế nào. Cần trigger, authority và revoke runbook.

**Gia hạn tự động.** Rủi ro tồn tại mà không được đánh giá lại. Cần renewal request và approval mới.

**Không phân biệt review date với expiry.** Nhắc nhở không làm quyền tự hết hiệu lực. Cần enforcement tại expiry.

**Dùng risk acceptance để biến test fail thành pass.** Trạng thái kỹ thuật bị bóp méo. Giữ result, assessment và decision riêng.

**Không kiểm tra authority.** Người phê duyệt có thể không có quyền miễn trừ control. Cần delegation matrix.

**Dùng exception cho yêu cầu không thể miễn trừ.** Có thể tạo vi phạm hoặc rủi ro không chấp nhận. Cần xác định non-waivable requirements.

**Không thu hồi sau incident.** Emergency access hoặc network rule tồn tại sau khi không còn cần. Cần closure checklist và audit.

**Không giữ lịch sử.** Không thể biết ai thay đổi expiry hoặc điều kiện. Cần versioned decision record.

## Kết luận

Ngoại lệ chỉ có thể quản lý an toàn khi được giới hạn bằng requirement, scope, lý do, risk assessment và biện pháp bù có bằng chứng. Mỗi ngoại lệ cần exception owner, risk owner, authority phê duyệt, thời điểm bắt đầu, review date, remediation deadline, expiry và trigger thu hồi. Gia hạn phải là quyết định mới; emergency exception phải có audit và review sau; các yêu cầu không được phép miễn trừ phải tiếp tục là blocker.

Trong vận hành, đội cần theo dõi control bù, nhắc trước expiry, enforce việc hết hạn và xác minh cấu hình/quyền đã được thu hồi. ORR chỉ nên chấp nhận ngoại lệ khi residual risk nằm trong appetite, điều kiện được thực thi và người chịu trách nhiệm rõ ràng. Khi remediation hoàn tất, phải kiểm thử lại yêu cầu gốc, gỡ control tạm và lưu bằng chứng đóng ngoại lệ để hồ sơ readiness phản ánh đúng trạng thái dịch vụ.

