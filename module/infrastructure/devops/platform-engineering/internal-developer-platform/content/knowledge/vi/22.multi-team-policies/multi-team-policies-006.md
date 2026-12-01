# Quản lý ngoại lệ bằng lý do, người phê duyệt và thời hạn

Trong một Internal Developer Platform (IDP), các chính sách chung giúp nhiều nhóm phát triển sử dụng tài nguyên và dịch vụ theo cùng một ranh giới. Tuy nhiên, đôi khi một nhóm có nhu cầu hợp lệ chưa được policy hiện tại hỗ trợ: cần thêm quota để xử lý đợt tải đột biến, phải dùng một phiên bản runtime cũ trong thời gian migration, cần mở tạm một network path để điều tra sự cố hoặc phải giữ một tài nguyên lâu hơn thời hạn chuẩn.

Ngoại lệ (policy exception) cho phép xử lý nhu cầu đặc biệt mà vẫn giữ được trách nhiệm và khả năng kiểm soát. Một ngoại lệ hợp lệ cần có lý do cụ thể, phạm vi chính xác, người chịu trách nhiệm, người phê duyệt phù hợp, biện pháp giảm thiểu rủi ro và thời điểm hết hiệu lực. Nếu thiếu những yếu tố này, ngoại lệ dễ trở thành một đường vòng không có kiểm soát và dần biến thành policy mặc định.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, exception workflow cần tích hợp với service catalog, quota, budget, identity, provisioning và audit. Bài học này trình bày cách phân biệt ngoại lệ với thay đổi policy thông thường, thiết kế quy trình yêu cầu/phê duyệt, đặt thời hạn, xử lý gia hạn và thu hồi, quản lý ngoại lệ khẩn cấp, cũng như đo lường chất lượng quản trị ngoại lệ.

## 1. Ngoại lệ chính sách là gì?

Policy exception là quyết định có giới hạn cho phép một chủ thể, dịch vụ hoặc workload tạm thời hoạt động khác với một hoặc nhiều quy tắc đang có hiệu lực. Ngoại lệ có thể nới lỏng một giới hạn, thay đổi một điều kiện hoặc cho phép sử dụng một lựa chọn chưa nằm trong phạm vi thông thường.

Ví dụ:

- Team Finance cần tăng quota database từ 10 lên 14 trong hai tuần để chạy migration.
- Một dịch vụ cần giữ runtime cũ thêm 30 ngày trong khi hoàn tất nâng cấp dependency.
- On-call cần mở quyền đọc dữ liệu production trong một giờ để điều tra incident.
- Một workload cần tạm dùng region khác vì region chuẩn đang thiếu capacity.
- Một pipeline cần quyền publish bổ sung trong thời gian chuyển registry.
- Một preview environment cần kéo dài TTL để phục vụ đợt kiểm thử với đối tác.

Ngoại lệ không phải là cách bỏ qua policy tùy ý. Nó là một quyết định được ghi nhận, có owner, có thời hạn và có thể được kiểm tra lại. Nếu nhu cầu trở nên thường xuyên hoặc kéo dài, cần xem xét sửa policy hoặc service catalog chính thức thay vì tiếp tục gia hạn exception.

## 2. Phân biệt exception với các cơ chế gần giống

Một số yêu cầu có vẻ giống nhau nhưng cần quy trình khác nhau.

| Cơ chế | Khi nào dùng | Ví dụ |
|---|---|---|
| Policy exception | Một trường hợp cụ thể cần khác quy tắc hiện hành | Cho một service vượt quota trong 14 ngày |
| Policy change | Quy tắc chung cần thay đổi cho nhiều đối tượng hoặc trong thời gian dài | Tăng quota mặc định cho mọi team thuộc business unit |
| Standard entitlement | Quyền hoặc hạn mức đã được cấp theo vai trò/nhóm | Team được phép tạo database staging theo quota chuẩn |
| Break-glass access | Truy cập khẩn cấp khi quy trình thường không đáp ứng thời gian phản ứng | On-call cần quyền quản trị tạm thời trong incident nghiêm trọng |
| Temporary resource lease | Một tài nguyên hoặc quyền được cấp theo thời hạn chuẩn của workflow | Preview environment có TTL 72 giờ |
| Risk acceptance | Người có thẩm quyền chấp nhận một rủi ro đã được mô tả | Chấp nhận tạm thời một finding có biện pháp giảm thiểu |

Một break-glass access có thể đồng thời là một exception, nhưng thường có quy trình khẩn cấp riêng. Risk acceptance cũng có thể là một phần của exception, nhưng cần ghi rõ ai chấp nhận rủi ro và phạm vi chấp nhận. Không nên dùng một trạng thái chung cho tất cả các cơ chế này.

## 3. Khi nào nên cho phép ngoại lệ?

Ngoại lệ phù hợp khi nhu cầu có lý do nghiệp vụ hoặc kỹ thuật xác đáng, phạm vi có thể giới hạn và rủi ro có thể quản lý được.

Các trường hợp thường phù hợp:

- Sự cố hoặc hoạt động khôi phục cần quyền/tài nguyên tạm thời.
- Migration có kế hoạch và ngày kết thúc rõ ràng.
- Thử nghiệm có kiểm soát trước khi đưa capability mới vào catalog.
- Nhu cầu tải đột biến có thời hạn.
- Yêu cầu tương thích với đối tác hoặc hệ thống legacy trong giai đoạn chuyển tiếp.
- Provider gặp hạn chế tạm thời và có phương án thay thế được đánh giá.

Ngoại lệ không phù hợp nếu:

- Không có owner chịu trách nhiệm.
- Không xác định được resource, service hoặc environment cụ thể.
- Lý do chỉ là “cần cho tiện” mà không có tác động hoặc kế hoạch.
- Yêu cầu vi phạm ranh giới không thể miễn trừ như điều kiện pháp lý bắt buộc.
- Không có biện pháp giảm thiểu rủi ro cho quyền hoặc cấu hình nhạy cảm.
- Không thể xác định thời điểm kết thúc hoặc cách thu hồi.
- Cùng một ngoại lệ được gia hạn nhiều lần mà không có kế hoạch giải quyết nguyên nhân gốc.

Một ngoại lệ bị từ chối cần có reason code và hướng xử lý thay thế, chẳng hạn chọn dịch vụ đã được phê duyệt, giảm scope hoặc gửi đề xuất thay đổi policy.

## 4. Nguyên tắc thiết kế exception governance

Một quy trình ngoại lệ tốt nên tuân theo các nguyên tắc sau:

1. **Lý do có thể kiểm chứng:** mô tả nhu cầu, tác động nếu không được duyệt và bằng chứng liên quan.
2. **Phạm vi tối thiểu:** chỉ áp dụng cho subject, service, resource, action, environment và điều kiện cần thiết.
3. **Owner rõ ràng:** có người chịu trách nhiệm triển khai, giám sát và đóng ngoại lệ.
4. **Phê duyệt đúng thẩm quyền:** approver phải có quyền với loại rủi ro hoặc ngân sách liên quan.
5. **Tách biệt trách nhiệm:** người yêu cầu không tự phê duyệt ngoại lệ rủi ro cao nếu policy yêu cầu kiểm soát độc lập.
6. **Thời hạn bắt buộc:** có `starts_at` và `expires_at`, không dùng trạng thái tạm thời vô thời hạn.
7. **Biện pháp bù trừ:** ghi rõ cách giảm rủi ro trong thời gian exception có hiệu lực.
8. **Tự động thực thi:** policy engine và workflow phải áp dụng đúng phạm vi và thời hạn đã duyệt.
9. **Gia hạn có đánh giá lại:** renew là một quyết định mới, không chỉ kéo dài timestamp.
10. **Audit đầy đủ:** lưu requester, approver, policy version, lý do, điều kiện và kết quả thu hồi.

## 5. Phân loại ngoại lệ theo rủi ro

Không phải ngoại lệ nào cũng cần cùng một cấp phê duyệt. Có thể phân loại theo mức độ ảnh hưởng và loại policy bị nới lỏng.

| Mức | Ví dụ | Kiểm soát gợi ý |
|---|---|---|
| Low | Tăng nhẹ quota preview trong thời gian ngắn | Team owner phê duyệt, TTL ngắn, cảnh báo budget |
| Moderate | Dùng runtime chưa nằm trong danh mục chuẩn cho một service | Platform owner review, security scan, kế hoạch nâng cấp |
| High | Vượt budget production, mở network path hoặc truy cập dữ liệu nhạy cảm | Owner nghiệp vụ và chuyên môn liên quan phê duyệt độc lập, kiểm soát bổ sung và audit tăng cường |
| Critical / Emergency | Break-glass quyền đặc quyền trong incident đang diễn ra | Incident commander/on-call authority, TTL rất ngắn, ghi nhận sau hành động và review bắt buộc |

Mức phân loại cần dựa trên policy catalog của tổ chức. Ví dụ, tăng quota compute có thể là Low ở môi trường development nhưng High ở production nếu ảnh hưởng ngân sách lớn hoặc capacity dùng chung.

### 5.1. Phân loại theo loại policy

Có thể dùng nhóm policy để xác định approver:

- Quota/capacity: platform capacity owner hoặc team owner.
- Budget/cost: budget owner hoặc FinOps/Finance.
- Security/identity: security owner hoặc IAM owner.
- Network/data residency: network/security/data governance.
- Service allowlist/runtime: platform owner và service owner.
- Production change: service owner/on-call/change authority.

Một exception có thể chạm nhiều nhóm policy. Khi đó, workflow cần thu thập đủ quyết định cần thiết; một approver không thể tự động thay mặt tất cả các owner khác.

## 6. Thông tin bắt buộc trong một yêu cầu ngoại lệ

Yêu cầu cần đủ dữ liệu để approver đánh giá mà không phải hỏi lại nhiều vòng.

| Trường | Mục đích |
|---|---|
| `exception_id` | Định danh duy nhất |
| `requester_id` | Người hoặc workload gửi yêu cầu |
| `owner_team` | Nhóm chịu trách nhiệm thực hiện và đóng exception |
| `service_id` | Dịch vụ bị ảnh hưởng |
| `environment` | Development, staging, production hoặc preview |
| `resource_scope` | Resource, project, namespace hoặc account cụ thể |
| `policy_id` | Quy tắc cần ngoại lệ |
| `requested_change` | Mức hoặc điều kiện muốn thay đổi |
| `business_reason` | Lý do nghiệp vụ/kỹ thuật |
| `impact_if_denied` | Tác động nếu không được duyệt |
| `risk_assessment` | Rủi ro và khả năng ảnh hưởng |
| `compensating_controls` | Biện pháp giảm thiểu |
| `starts_at` | Thời điểm bắt đầu hiệu lực |
| `expires_at` | Thời điểm hết hiệu lực |
| `rollback_or_exit_plan` | Cách trở về policy chuẩn |
| `evidence_refs` | Incident, change, test hoặc tài liệu liên quan |
| `approver_role` | Vai trò cần phê duyệt |

### 6.1. Lý do phải mô tả được nhu cầu

Một lý do như “cần thêm quyền” không đủ. Mô tả tốt cho biết công việc nào bị chặn, vì sao policy chuẩn không đáp ứng, tác động tới người dùng hoặc deadline và tại sao phương án chuẩn khác không phù hợp.

Ví dụ tốt: “`invoice-api` cần tăng thêm 4 database connection slots trong 7 ngày để chạy migration dữ liệu đã được duyệt theo CHG-2048; sau migration, connection pool trở về cấu hình chuẩn 20.”

### 6.2. Scope phải cụ thể

Tránh yêu cầu kiểu “cho team Finance quyền admin”. Hãy chỉ rõ service, resource, action và environment. Nếu có thể, dùng danh sách resource ID hoặc selector có giới hạn, không áp dụng wildcard toàn organization.

### 6.3. Thời gian phải có ý nghĩa

Thời hạn cần phù hợp với nhiệm vụ. Nếu công việc dự kiến kéo dài hai ngày, không nên xin 90 ngày chỉ để tránh gia hạn. Nếu cần thời gian dự phòng, nêu rõ lý do và mức tối đa theo policy.

## 7. Xác định người yêu cầu, owner và approver

Ba vai trò này cần được phân biệt.

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Nêu nhu cầu, phạm vi, thời gian và bằng chứng |
| Exception owner | Chịu trách nhiệm thực hiện, giám sát, đóng và xử lý khi hết hạn |
| Approver | Đánh giá rủi ro và chấp thuận trong phạm vi thẩm quyền |
| Policy owner | Duy trì quy tắc gốc và xác định điều kiện exception được phép |
| Executor | Workflow hoặc automation áp dụng exception trong hệ thống đích |
| Reviewer/Auditor | Kiểm tra việc tuân thủ, thời hạn và bằng chứng |

Một người có thể giữ nhiều vai trò ở ngoại lệ rủi ro thấp nếu policy cho phép. Với ngoại lệ đặc quyền hoặc production, nên tách requester và approver; approver cần độc lập với người thực hiện thay đổi khi mức rủi ro yêu cầu.

### 7.1. Approver theo phạm vi

Approver phải có thẩm quyền đúng với loại quyết định:

- Team lead có thể duyệt quota trong allocation đã được business unit cấp.
- Finance/FinOps có thể duyệt phần vượt ngân sách.
- Security có thể đánh giá ngoại lệ security control.
- Data owner có thể duyệt truy cập hoặc thay đổi liên quan dữ liệu.
- Platform owner có thể duyệt thay đổi cấu hình dịch vụ nền tảng.
- Incident commander có thể kích hoạt quyền khẩn cấp trong incident.

Không nên để người gửi yêu cầu tự chọn một approver bất kỳ. Hệ thống xác định approver role dựa trên policy, service catalog và phạm vi exception.

### 7.2. Approval nhiều bên

Nếu exception ảnh hưởng cả security và budget, có thể cần hai quyết định độc lập. Workflow nên hiển thị rõ đang chờ ai, quyết định nào đã có và điều kiện nào còn thiếu. Không coi một approval là chấp thuận toàn bộ khi policy yêu cầu nhiều owner.

### 7.3. Từ chối và yêu cầu bổ sung

Approver có thể từ chối, yêu cầu thêm bằng chứng hoặc đề nghị thu hẹp scope/thời hạn. Lý do từ chối nên được lưu và hiển thị cho requester theo cách có thể hành động.

## 8. Đặt thời hạn và vòng đời ngoại lệ

Mọi exception cần có thời điểm bắt đầu và kết thúc. Thời hạn là một phần của policy decision, không phải metadata tùy chọn.

Một vòng đời tham khảo:

```mermaid
flowchart TD
    A[Requester tạo exception] --> B[Validate scope, reason và thời hạn]
    B --> C[Risk assessment và policy check]
    C -->|Không hợp lệ| D[Từ chối hoặc yêu cầu bổ sung]
    C -->|Hợp lệ| E[Chuyển approver phù hợp]
    E -->|Reject| D
    E -->|Approve| F[Áp dụng exception theo starts_at]
    F --> G[Theo dõi owner, usage và expiry]
    G --> H{Công việc đã kết thúc?}
    H -->|Có| I[Revoke sớm và xác minh]
    H -->|Chưa| J{Đến hạn?}
    J -->|Chưa| G
    J -->|Đến hạn| K[Hết hiệu lực và thu hồi]
    K --> L[Verify policy chuẩn được khôi phục]
    I --> M[Đóng và lưu audit]
    L --> M
```

### 8.1. Starts at và expires at

`starts_at` xác định thời điểm exception có hiệu lực; `expires_at` là thời điểm hết hiệu lực. Nếu approval hoàn tất trước `starts_at`, workflow có thể chờ tới thời điểm đã duyệt. Nếu yêu cầu đến sau `expires_at`, không được tự động hồi sinh exception.

### 8.2. Hard expiry

Đến thời điểm hết hạn, quyền hoặc điều kiện được nới lỏng phải mất hiệu lực theo cơ chế đã định. Với quota, hệ thống có thể ngừng cấp thêm tài nguyên vượt mức. Với IAM, cần revoke role/credential. Với network, cần gỡ rule. Với runtime exception, cần chặn deploy mới và có kế hoạch nâng cấp workload hiện hữu.

Không phải mọi tài nguyên đã được tạo trong thời gian exception đều có thể bị xóa ngay khi hết hạn. Cần định nghĩa hành động expiry theo loại policy: revoke quyền, dừng tạo mới, scale về mức chuẩn, decommission tài nguyên hoặc chuyển sang remediation state.

### 8.3. Cảnh báo trước khi hết hạn

Thông báo cho owner trước expiry theo các mốc phù hợp, ví dụ 72 giờ và 24 giờ. Nội dung nên có exception ID, policy bị nới lỏng, thời điểm hết hạn và hành động cần hoàn tất. Với ngoại lệ rất ngắn, có thể dùng một mốc cảnh báo trước đó vài phút.

### 8.4. Không tự động gia hạn

Không nên gia hạn tự động chỉ vì tài nguyên vẫn đang được sử dụng. Việc còn usage không chứng minh exception vẫn hợp lệ. Owner cần gửi yêu cầu renew và đánh giá lại lý do, scope, risk và phương án kết thúc.

## 9. Biện pháp giảm thiểu rủi ro (compensating controls)

Khi một policy được nới lỏng, cần xác định biện pháp khác để giữ rủi ro trong mức chấp nhận được.

Ví dụ:

| Ngoại lệ | Rủi ro | Biện pháp bù trừ |
|---|---|---|
| Tăng quota database production | Tăng chi phí hoặc tải lên hệ thống | Budget alert, capacity monitoring, giới hạn TTL và owner review |
| Dùng runtime cũ | Lỗ hổng chưa được vá | Network isolation, image pinning, scan tăng cường và ngày nâng cấp bắt buộc |
| Mở network path tạm | Mở rộng bề mặt truy cập | Source/destination cụ thể, port tối thiểu, flow logging và expiry tự động |
| Truy cập dữ liệu production | Lộ hoặc thay đổi dữ liệu | Read-only scope, MFA, session recording phù hợp và audit |
| Bỏ qua một bước scan trong incident | Artifact có thể chứa lỗ hổng | Phạm vi deploy giới hạn, kiểm tra thay thế và review sau incident |
| Kéo dài preview environment | Tăng chi phí và dữ liệu tồn đọng | TTL mới có giới hạn, cost owner và cleanup date |

Biện pháp bù trừ cần có owner và cách xác minh. “Theo dõi cẩn thận” không đủ cụ thể; hãy ghi metric, alert, log hoặc bước kiểm tra nào sẽ chứng minh biện pháp đang hoạt động.

### 9.1. Không dùng compensating control để hợp thức hóa rủi ro không thể chấp nhận

Một số yêu cầu không thể được phê duyệt dù có biện pháp giảm thiểu, ví dụ vi phạm nghĩa vụ pháp lý hoặc cho phép truy cập dữ liệu trái phép. Policy cần chỉ rõ các ranh giới không thể miễn trừ.

### 9.2. Kiểm tra control trước khi áp dụng

Nếu exception dựa vào network isolation, cần xác minh rule thực sự được áp dụng. Nếu dựa vào read-only access, cần kiểm tra role ở hệ thống đích. Không đánh dấu exception an toàn chỉ dựa trên mô tả trong ticket.

## 10. Phê duyệt theo ma trận thẩm quyền

Một ma trận approval giúp tự động định tuyến yêu cầu tới đúng vai trò.

| Loại ngoại lệ | Approver chính | Approver bổ sung có thể cần |
|---|---|---|
| Quota non-production trong allocation | Team owner | Platform capacity owner nếu ảnh hưởng pool chung |
| Budget overage | Budget owner/FinOps | Business unit owner |
| Service allowlist | Platform service owner | Security hoặc architecture owner |
| Production IAM privilege | Resource owner hoặc security authority theo policy | Incident/change authority |
| Network/data access | Network/security/data owner | Application owner |
| Runtime/dependency exception | Service owner | Security/AppSec và platform runtime owner |
| Emergency break-glass | Incident commander/on-call authority | Post-incident reviewer độc lập |

Ma trận cần được cấu hình theo tổ chức thực tế. Approver role nên được tra cứu từ nguồn có thẩm quyền và có cơ chế thay thế khi approver vắng mặt. Không nên hard-code một cá nhân trong template hoặc workflow.

## 11. Workflow exception trong IDP

Một workflow có thể gồm các bước:

1. Requester đăng nhập và chọn service/resource/policy cần exception.
2. IDP tải policy hiện hành và phạm vi chuẩn.
3. Requester nêu lý do, tác động, thời hạn và compensating controls.
4. Hệ thống xác minh requester, service owner và resource scope.
5. Policy engine phân loại rủi ro và xác định approval path.
6. Approver xem bằng chứng, rủi ro và phương án thoát.
7. Sau khi đủ approval, workflow tạo exception record có version.
8. Executor áp dụng thay đổi đúng scope và xác minh trạng thái.
9. Dashboard theo dõi usage, expiry và control status.
10. Khi kết thúc hoặc hết hạn, workflow revoke/restore policy và xác minh.
11. Audit record được đóng với kết quả và bằng chứng.

### 11.1. Revalidate trước khi thực thi

Nếu approval mất nhiều thời gian, membership, owner, policy hoặc resource state có thể thay đổi. Trước khi áp dụng, kiểm tra lại request version, approver validity, scope và expiry. Không áp dụng quyết định cũ cho một resource đã thay đổi owner hoặc environment.

### 11.2. Idempotency

Apply, renew và revoke cần idempotent. Retry do timeout không được tạo nhiều role binding hoặc nhiều quota reservation. Mỗi thao tác nên gắn exception ID và operation ID.

### 11.3. Thực thi có xác minh

Không chuyển trạng thái sang `active` chỉ vì executor đã gửi API request. Cần xác minh hệ thống đích có đúng cấu hình, scope và expiry. Tương tự, khi revoke phải xác nhận trạng thái đã trở về policy chuẩn.

## 12. Trạng thái và dữ liệu exception

Một state machine rõ giúp người dùng và operator biết ngoại lệ đang ở bước nào.

| Trạng thái | Ý nghĩa |
|---|---|
| `draft` | Requester đang soạn yêu cầu |
| `submitted` | Đã gửi yêu cầu |
| `validating` | Đang kiểm tra danh tính, scope và policy |
| `needs_information` | Thiếu lý do, bằng chứng hoặc điều kiện |
| `pending_approval` | Chờ approver |
| `partially_approved` | Một số approval đã có, còn approval khác đang chờ |
| `rejected` | Bị từ chối |
| `scheduled` | Đã duyệt, chờ starts_at |
| `applying` | Executor đang áp dụng exception |
| `active` | Exception đã được áp dụng và xác minh |
| `renewal_pending` | Đang đánh giá gia hạn |
| `revoking` | Đang thu hồi hoặc khôi phục policy chuẩn |
| `expired` | Đã tới thời điểm hết hạn; cần xử lý theo policy |
| `verification_pending` | Chưa xác minh được trạng thái cuối |
| `closed` | Đã kết thúc và lưu bằng chứng |
| `failed` | Workflow lỗi và cần xử lý |

`expired` không đồng nghĩa `closed`. Nếu API revoke thất bại, exception có thể đã hết hạn theo thời gian nhưng quyền vẫn tồn tại ở hệ thống đích. Cần trạng thái `verification_pending` hoặc `failed` để tiếp tục retry và cảnh báo.

### 12.1. Exception record minh họa

```yaml
exception:
  id: EXC-2048
  policy_id: production-db-connection-limit
  requester_id: alice
  owner_team: team-finance
  service_id: invoice-api
  environment: production
  resource_scope:
    resource_id: db-invoice-prod
    action: connection_limit.update
  requested_change:
    from: 20
    to: 24
  business_reason: "Temporary capacity for approved data migration CHG-2048"
  risk_level: moderate
  compensating_controls:
    - "Monitor connection saturation and database latency"
    - "Restore standard limit after migration"
  starts_at: "2026-12-01T09:00:00Z"
  expires_at: "2026-12-08T09:00:00Z"
  approvers:
    - role: service-owner
      status: approved
    - role: platform-capacity-owner
      status: approved
  status: scheduled
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Hệ thống cần lưu approver identity, timestamp, policy version, request version, evidence reference và kết quả executor; không chỉ lưu tên role và status.

## 13. Gia hạn ngoại lệ

Gia hạn chỉ phù hợp khi nhu cầu ban đầu vẫn còn, rủi ro vẫn có thể chấp nhận và có lý do cho việc chưa hoàn tất đúng hạn.

Một yêu cầu renew nên trả lời:

- Vì sao công việc chưa hoàn thành?
- Điều gì đã được thực hiện trong thời gian exception?
- Có thay đổi nào về rủi ro, scope, owner hoặc environment không?
- Biện pháp bù trừ có hoạt động không?
- Cần thêm bao lâu và vì sao?
- Kế hoạch kết thúc mới là gì?
- Có phương án thay đổi policy chính thức không?

### 13.1. Gia hạn là một quyết định mới

Renew phải tạo audit event và approval theo mức rủi ro hiện tại. Nếu scope hoặc mức quyền tăng, cần đánh giá lại từ đầu. Không được dùng approval cũ cho một yêu cầu đã thay đổi đáng kể.

### 13.2. Giới hạn số lần gia hạn

Policy có thể giới hạn số lần renew hoặc tổng thời gian exception. Khi đạt giới hạn, requester cần đề xuất policy change, migration plan hoặc phương án khác. Giới hạn giúp ngoại lệ không biến thành quyền thường trực.

### 13.3. Không renew khi control không đạt

Nếu compensating control không hoạt động, telemetry không có hoặc owner không thể chứng minh việc sử dụng đúng scope, cần tạm dừng hoặc thu hồi exception cho tới khi rủi ro được xử lý.

## 14. Thu hồi sớm và xử lý khi hết hạn

Ngoại lệ có thể kết thúc trước `expires_at` nếu công việc hoàn thành, owner yêu cầu đóng, incident kết thúc hoặc rủi ro tăng lên.

Các bước kết thúc:

1. Xác định exception và thay đổi đã áp dụng.
2. Kiểm tra resource/workload có còn phụ thuộc vào exception không.
3. Revoke quyền, gỡ rule hoặc trả cấu hình về policy chuẩn.
4. Nếu có tài nguyên vượt quota, xác định giữ, giảm hoặc decommission.
5. Xác minh trạng thái ở hệ thống đích.
6. Kiểm tra compensating control không còn cần hoặc được gỡ an toàn.
7. Cập nhật catalog/inventory và thông báo owner.
8. Lưu kết quả, timestamp và evidence.

### 14.1. Revoke thất bại

Nếu hệ thống đích không khả dụng, exception không được đánh dấu `closed`. Đưa vào cleanup queue, retry có backoff, theo dõi tuổi task và cảnh báo owner/security khi vượt ngưỡng. Với quyền nhạy cảm, có thể cần biện pháp containment bổ sung.

### 14.2. Tài nguyên không thể thu hồi ngay

Một exception quota có thể đã tạo ra database hoặc workload đang phục vụ production. Hết hạn không nhất thiết có nghĩa xóa tài nguyên tức thì. Policy phải quy định rõ: ngừng cấp thêm, giảm về mức chuẩn, yêu cầu approval mới hoặc decommission theo change plan. Không để trạng thái exception hết hạn nhưng resource vượt mức tồn tại vô thời hạn mà không có owner.

### 14.3. Khôi phục policy chuẩn

Sau khi revoke, cần kiểm tra policy hiệu lực và trạng thái resource. Ví dụ, nếu exception tăng connection limit từ 20 lên 24, xác minh limit đã trở về 20; nếu exception mở firewall rule, xác minh rule không còn; nếu exception cấp IAM role, xác minh binding và session đã bị thu hồi.

## 15. Ngoại lệ khẩn cấp (break-glass)

Trong incident nghiêm trọng, quy trình phê duyệt thông thường có thể quá chậm. Break-glass cho phép một nhóm người được chỉ định thực hiện hành động đặc quyền trong phạm vi và thời hạn rất ngắn.

Một quy trình break-glass nên có:

- Điều kiện kích hoạt rõ, gắn với incident hoặc emergency ID.
- Danh sách vai trò được phép sử dụng.
- MFA hoặc xác thực tăng cường.
- Scope và action tối thiểu.
- Credential ngắn hạn hoặc session có giới hạn.
- Logging/audit tăng cường.
- Thông báo ngay cho incident owner và security.
- Tự động hết hạn hoặc revoke.
- Review độc lập sau sự cố.

### 15.1. Phê duyệt sau hành động

Một số tình huống cho phép thực hiện trước và review sau, nhưng chỉ khi policy break-glass đã định nghĩa. Người sử dụng phải ghi lý do và incident ID ngay khi có thể; reviewer độc lập kiểm tra hành động, scope và thời gian sau khi sự cố ổn định.

### 15.2. Không dùng break-glass cho công việc thường ngày

Nếu break-glass được dùng thường xuyên để tránh chờ approval, đó là dấu hiệu workflow chuẩn hoặc phân quyền đang thiết kế sai. Cần xem lại policy, on-call entitlement hoặc automation thay vì mở rộng danh sách người có quyền khẩn cấp.

## 16. Tích hợp exception với quota, budget và service catalog

Exception thường chạm nhiều thành phần của IDP. Cần giữ một nguồn trạng thái có thể được các hệ thống liên quan sử dụng.

### 16.1. Quota

Exception có thể tăng quota cho một team hoặc service. Hệ thống phải tính effective quota trong khoảng thời gian có hiệu lực và trả về quota chuẩn sau khi exception kết thúc. Reservation đang mở cần được đối soát để tránh cấp vượt mức.

### 16.2. Budget

Ngoại lệ budget cần ghi số tiền hoặc tỷ lệ vượt, chu kỳ áp dụng và nguồn ngân sách. Dashboard nên hiển thị actual, forecast và phần exception đang hiệu lực. Không nên chỉ ghi “budget override=true”.

### 16.3. Service allowlist

Nếu cho phép dùng dịch vụ chưa nằm trong allowlist, exception cần giới hạn provider, service, version, environment và use case. Cần xác định ai hỗ trợ, security control nào được áp dụng và ngày kết thúc thử nghiệm.

### 16.4. Service catalog

Catalog có thể hiển thị badge/trạng thái “đang dùng exception” cho owner được phép xem, cùng ngày hết hạn và đường dẫn tới record. Khi exception kết thúc, catalog cập nhật trạng thái và hướng dẫn chuyển về lựa chọn chuẩn.

### 16.5. Provisioning workflow

Provisioning API phải kiểm tra exception record có hiệu lực và đúng scope trước khi cho phép hành động. Không tin một trường do client gửi như `exception_approved=true`. Policy engine cần xác minh trạng thái, thời hạn, resource, action và approver evidence.

## 17. Kiểm soát xung đột và thay đổi policy

Policy có thể thay đổi trong khi exception đang hiệu lực. Cần định nghĩa cách xử lý:

- Nếu policy mới chặt hơn vì rủi ro bảo mật nghiêm trọng, exception cũ có thể bị thu hồi ngay.
- Nếu policy mới chỉ thay đổi mặc định, exception có thể giữ tới expiry theo quyết định migration.
- Nếu resource owner hoặc team thay đổi, cần revalidate owner và trách nhiệm.
- Nếu scope resource bị thay đổi hoặc mở rộng, cần approval mới.
- Nếu exception trùng với một exception khác, cần tính effective policy theo quy tắc ưu tiên và tránh cộng dồn ngoài ý muốn.

### 17.1. Version hóa quyết định

Exception record nên lưu policy version lúc được duyệt và version hiện hành khi thực thi/renew. Điều này giúp điều tra vì sao một request được cho phép ở thời điểm đó.

### 17.2. Không tự động cộng dồn ngoại lệ

Hai exception riêng lẻ có thể cộng lại tạo quyền rộng hơn dự kiến. Ví dụ, một exception mở network source A và một exception khác mở destination B; kết hợp có thể tạo đường truy cập mới. Policy engine cần đánh giá effective scope sau khi kết hợp, không chỉ kiểm tra từng record độc lập.

### 17.3. Xung đột với ranh giới bắt buộc

Một exception không thể vượt qua policy cấp cao hơn nếu quy định đó được đánh dấu non-waivable. Hệ thống cần phân biệt policy có thể exception và policy không thể exception ngay trong metadata.

## 18. Audit và bằng chứng quản trị ngoại lệ

Audit cần cho phép trả lời ai yêu cầu, vì sao, ai phê duyệt, điều gì được thay đổi, trong bao lâu và kết quả thu hồi ra sao.

Các event có thể gồm:

- `exception.requested`
- `exception.validated`
- `exception.needs_information`
- `exception.approved`
- `exception.rejected`
- `exception.scheduled`
- `exception.applied`
- `exception.renewal_requested`
- `exception.renewed`
- `exception.revoke_requested`
- `exception.revoked`
- `exception.expired`
- `exception.verified_closed`

Một event nên có:

| Trường | Mục đích |
|---|---|
| `event_id` | ID duy nhất |
| `exception_id` | Liên kết vòng đời exception |
| `occurred_at` | Thời điểm xảy ra |
| `actor_id` và `actor_type` | Người/workload thực hiện event |
| `action` | Request, approve, apply, renew, revoke hoặc verify |
| `policy_id` và `policy_version` | Policy liên quan |
| `request_version` | Phiên bản nội dung được duyệt |
| `scope` | Service/resource/environment/action |
| `starts_at` / `expires_at` | Khoảng hiệu lực |
| `decision` / `result` | Quyết định và kết quả |
| `reason_code` | Lý do hoặc loại lỗi |
| `evidence_ref` | Tham chiếu incident/change/test |
| `correlation_id` | Liên kết workflow và hệ thống đích |

Không ghi token, password, private key hoặc payload nhạy cảm vào audit. Nếu cần liên kết credential, dùng credential ID, lease ID hoặc fingerprint không thể dùng để xác thực.

### 18.1. Bảo vệ tính toàn vẹn

Audit nên được lưu ở hệ thống tập trung với quyền ghi/đọc tách biệt, retention phù hợp và giám sát pipeline ingest. Người áp dụng exception không nên có quyền sửa hoặc xóa bằng chứng của chính hành động đó.

### 18.2. Evidence cho approval

Lưu approver identity, vai trò, thời điểm, quyết định và nội dung request version được duyệt. Nếu request thay đổi sau approval, cần tạo version mới và đánh giá lại. Chỉ lưu trạng thái “approved” mà không biết ai và duyệt điều gì là không đủ.

## 19. Đo lường chất lượng quản trị ngoại lệ

Các chỉ số cần cho biết exception có được dùng đúng mục đích, kết thúc đúng hạn và giảm dần theo thời gian hay không.

| Chỉ số | Ý nghĩa |
|---|---|
| Active exception count | Số exception đang có hiệu lực |
| Exception request approval rate | Tỷ lệ yêu cầu được chấp thuận |
| Time to decision | Thời gian từ submit tới approve/reject |
| Time to apply | Thời gian từ approval tới khi hệ thống đích áp dụng |
| Expiry compliance rate | Tỷ lệ exception được thu hồi/đóng đúng hạn |
| Overdue active exception count | Số exception hết hạn nhưng quyền/cấu hình còn tồn tại |
| Renewal rate | Tỷ lệ exception được gia hạn |
| Repeated renewal count | Số exception gia hạn nhiều lần |
| Exception age | Thời gian exception tồn tại |
| Compensating control coverage | Tỷ lệ exception có control được xác minh |
| Exception-related incident count | Sự cố liên quan tới exception |
| Unowned exception count | Số exception không còn owner hợp lệ |
| Policy change conversion rate | Tỷ lệ nhu cầu lặp lại được chuyển thành policy change chính thức |

Phân tích theo policy type, team, environment và risk level. Approval rate cao không nhất thiết là tốt; có thể cho thấy tiêu chí quá dễ. Renewal rate cao có thể phản ánh nhu cầu hợp lệ chưa được policy hỗ trợ hoặc kế hoạch kết thúc yếu. Overdue active exception cần được xem là vấn đề vận hành cần xử lý.

## 20. Ví dụ: ngoại lệ tăng quota database cho migration

Giả sử `team-finance` cần tăng connection limit của `invoice-api` từ 20 lên 24 trong 7 ngày để chạy migration dữ liệu đã được phê duyệt.

**Yêu cầu.** Service owner gửi exception gắn với change ID, nêu số connection cần thêm, lý do và thời gian. Họ mô tả tác động nếu không được duyệt và kế hoạch trở về cấu hình chuẩn sau migration.

**Đánh giá.** IDP kiểm tra team ownership, database resource, environment production, quota/budget và policy `production-db-connection-limit`. Rủi ro được phân loại Moderate vì giới hạn tăng có thể ảnh hưởng saturation.

**Phê duyệt.** Service owner xác nhận nhu cầu và platform capacity owner kiểm tra headroom. Nếu policy yêu cầu, database owner phê duyệt thay đổi. Request version được đóng băng sau khi đủ approval.

**Biện pháp bù trừ.** Theo dõi connection saturation, database latency và error rate; cảnh báo khi vượt ngưỡng; chỉ áp dụng cho database ID đã nêu.

**Thực thi.** Workflow cập nhật limit tới 24, đọc lại trạng thái từ database và ghi `exception.applied`. Dashboard hiển thị expiry sau 7 ngày.

**Kết thúc.** Khi migration xong, owner yêu cầu revoke sớm. Workflow trả limit về 20 và xác minh. Nếu owner không đóng trước hạn, expiry controller thực hiện cùng hành động theo policy và cảnh báo khi verify thất bại.

Nếu migration chưa hoàn tất, team phải gửi renew với tiến độ, lý do, rủi ro và thời gian bổ sung. Hệ thống không tự kéo dài limit chỉ vì vẫn thấy connection cao.

## 21. Ví dụ: ngoại lệ runtime cũ trong giai đoạn chuyển đổi

Một service legacy cần giữ runtime cũ thêm 30 ngày vì dependency chưa tương thích với runtime mới.

1. Service owner ghi version runtime, dependency bị chặn và ngày dự kiến hoàn tất nâng cấp.
2. Security/AppSec đánh giá mức độ lỗ hổng và khả năng khai thác.
3. Platform runtime owner xác nhận image/base runtime vẫn có thể cô lập trong thời gian ngắn.
4. Approver chấp thuận scope chỉ cho một service và production workload hiện hữu; không cho tạo service mới từ runtime cũ.
5. Compensating controls gồm network restriction, image pinning, scan tăng cường và monitoring.
6. Exception có expiry 30 ngày, ticket migration và checkpoint review sau 14 ngày.
7. Pipeline chặn deploy mới nếu exception hết hạn hoặc policy risk thay đổi.
8. Khi nâng cấp xong, owner đóng exception và xác minh workload không còn dùng runtime cũ.

Nếu phát hiện lỗ hổng đang bị khai thác trong thời gian exception, security authority có thể thu hồi ngay theo điều kiện đã công bố. Exception không phải cam kết tiếp tục cho phép tới hết hạn bất kể rủi ro thay đổi.

## 22. Những sai lầm thường gặp

**Lý do quá chung chung.** Approver không thể đánh giá nhu cầu. Hãy yêu cầu business reason, impact và evidence cụ thể.

**Scope quá rộng.** Một service được cấp quyền cho cả organization. Hãy giới hạn resource, action, environment và subject.

**Không có owner.** Không ai chịu trách nhiệm đóng exception. Hãy yêu cầu owner hợp lệ và kiểm tra lại khi membership thay đổi.

**Không có expiry.** Ngoại lệ trở thành quyền vĩnh viễn. Hãy bắt buộc starts_at và expires_at ở server-side.

**Requester tự phê duyệt.** Rủi ro không được kiểm soát độc lập. Hãy áp dụng separation of duties theo mức rủi ro.

**Approval không gắn với request version.** Scope có thể bị thay đổi sau khi duyệt. Hãy version hóa request và revalidate trước khi apply.

**Không có compensating control.** Rủi ro tăng nhưng không có biện pháp giảm thiểu. Hãy ghi control, owner và cách xác minh.

**Tự động renew.** Nhu cầu cũ tiếp tục được chấp nhận dù bối cảnh thay đổi. Hãy đánh giá lại mỗi lần gia hạn.

**Coi expired là revoked.** Hệ thống đích có thể vẫn giữ quyền. Hãy xác minh trạng thái thực tế và xử lý cleanup pending.

**Dùng break-glass cho việc thường ngày.** Quy trình khẩn cấp bị lạm dụng. Hãy cải thiện entitlement hoặc workflow chuẩn.

**Không đo ngoại lệ lặp lại.** Một nhu cầu xuất hiện nhiều lần nhưng policy không được cải thiện. Hãy phân tích renewal và chuyển thành policy change khi phù hợp.

## 23. Danh sách kiểm tra thiết kế

- [ ] Phân biệt exception với policy change, entitlement, lease và break-glass.
- [ ] Xác định policy nào có thể exception và policy nào non-waivable.
- [ ] Yêu cầu có reason, impact, evidence và phương án thay thế.
- [ ] Scope xác định subject, service, resource, action và environment.
- [ ] Có requester, owner, approver, policy owner và executor rõ ràng.
- [ ] Approval được định tuyến theo risk level và loại policy.
- [ ] Áp dụng separation of duties cho ngoại lệ rủi ro cao.
- [ ] Có starts_at, expires_at và giới hạn thời gian tối đa.
- [ ] Compensating controls có owner và cách xác minh.
- [ ] Approval gắn với request version và policy version.
- [ ] Workflow revalidate trước khi apply.
- [ ] Apply, renew và revoke có idempotency.
- [ ] Có cảnh báo trước expiry và quy trình revoke sớm.
- [ ] Expired khác closed; revoke phải được xác minh ở hệ thống đích.
- [ ] Có retry, cleanup pending và escalation khi revoke lỗi.
- [ ] Renew được đánh giá lại, giới hạn số lần và tổng thời gian.
- [ ] Break-glass có điều kiện kích hoạt và post-incident review.
- [ ] Audit lưu requester, approver, scope, thời hạn, policy và kết quả.
- [ ] Dashboard hiển thị active, overdue, renewal và exception không owner.
- [ ] Exception lặp lại được xem xét chuyển thành policy change.

## 24. Bài tập áp dụng

Thiết kế exception workflow cho hai tình huống: tăng quota database production trong 7 ngày và sử dụng runtime cũ trong 30 ngày. Với mỗi trường hợp, xác định requester, owner, approver, policy bị nới lỏng, scope, lý do, impact, risk level, compensating controls, starts_at và expires_at.

Tiếp theo, mô tả state machine từ submitted tới closed. Mô phỏng ba tình huống: approver từ chối; owner xin gia hạn khi sắp hết hạn; revoke API thất bại sau khi exception đã expired. Xác định trạng thái hệ thống, thông báo, retry và bằng chứng audit cần lưu. Cuối cùng, đề xuất dashboard giúp platform team phát hiện exception không owner, gia hạn lặp lại và quyền còn hiệu lực sau expiry.

## Kết luận

Ngoại lệ chính sách là một quyết định có giới hạn để xử lý nhu cầu đặc biệt mà vẫn giữ được trách nhiệm và khả năng kiểm soát. Một exception cần lý do có thể kiểm chứng, phạm vi tối thiểu, owner, approver đúng thẩm quyền, biện pháp giảm thiểu rủi ro và thời hạn bắt buộc. IDP phải thực thi quyết định đó ở hệ thống đích, đánh giá lại khi gia hạn, thu hồi hoặc khôi phục policy chuẩn khi kết thúc và xác minh kết quả. Khi ngoại lệ được audit và đo lường đầy đủ, tổ chức có thể linh hoạt trước tình huống đặc biệt mà không biến đường vòng thành quy tắc vận hành lâu dài.
