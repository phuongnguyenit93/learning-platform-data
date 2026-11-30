# Quản lý ngoại lệ, thời hạn và người chịu trách nhiệm phê duyệt

**Chương: Chính sách và chi phí**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Ở môi trường tổ chức, policy as code và cost controls giúp ngăn cấu hình không đạt yêu cầu bảo mật, tuân thủ hoặc ngân sách đi vào production. Tuy nhiên, có những tình huống ngoại lệ cần thiết: một dịch vụ cũ chưa hỗ trợ encryption theo chuẩn mới, một đợt di chuyển cần mở tạm một cổng mạng, hoặc một workload cần tăng capacity vượt ngưỡng thông thường trong thời gian ngắn.

Ngoại lệ không nên trở thành cách bỏ qua policy vô thời hạn. Mỗi ngoại lệ cần có phạm vi hẹp, lý do và bằng chứng, người chịu trách nhiệm, người phê duyệt phù hợp, biện pháp giảm thiểu rủi ro và thời điểm hết hạn. Khi hết hạn, tổ chức phải đánh giá lại và đưa tài nguyên về chuẩn hoặc xin một quyết định mới có căn cứ.

Bài học này trình bày cách thiết kế vòng đời ngoại lệ, phân biệt owner với approver, đặt thời hạn có thể kiểm soát, lưu bằng chứng audit, tích hợp quyết định vào CI/CD và quản lý ngoại lệ liên quan đến chi phí.

## 1. Vì sao cần quy trình ngoại lệ?

Policy thường biểu diễn chuẩn chung của tổ chức. Ví dụ:

- Resource production phải có owner và environment tags.
- Database phải bật encryption và backup.
- Security group không được mở cổng quản trị ra toàn Internet.
- Workload phải triển khai trong region được phê duyệt.
- IAM policy không được cấp quyền rộng ngoài nhu cầu.
- Chi phí dự kiến của một thay đổi không được vượt ngưỡng nếu chưa có phê duyệt.

Chuẩn chung giúp giảm rủi ro, nhưng không thể dự đoán mọi hoàn cảnh. Một ngoại lệ có kiểm soát cho phép tổ chức xử lý nhu cầu đặc biệt mà vẫn giữ được trách nhiệm và khả năng truy vết.

Ví dụ, một hệ thống legacy cần truy cập tạm thời từ dải IP của nhà cung cấp trong quá trình chuyển đổi. Từ chối mọi ngoại lệ có thể làm chậm hoạt động hợp lệ; cho phép mở rộng không thời hạn có thể tạo lỗ hổng kéo dài. Quy trình phù hợp xác định chính xác CIDR, port, resource, lý do, owner, approver, biện pháp giám sát và thời điểm đóng ngoại lệ.

Ngoại lệ là quyết định chấp nhận rủi ro có giới hạn. Nó không chứng minh cấu hình đã đạt policy và không làm rủi ro biến mất.

## 2. Phân biệt policy, waiver, exception và remediation

Các thuật ngữ có thể khác nhau giữa tổ chức, nhưng nên thống nhất ý nghĩa vận hành:

| Khái niệm | Ý nghĩa |
|---|---|
| Policy | Quy tắc hoặc chuẩn bắt buộc/khuyến nghị |
| Violation | Một cấu hình hoặc thay đổi không đáp ứng policy |
| Exception / waiver | Quyết định có thời hạn cho phép một phạm vi cụ thể không tuân thủ |
| Compensating control | Biện pháp giảm thiểu rủi ro trong thời gian ngoại lệ |
| Remediation | Công việc đưa hệ thống trở lại trạng thái tuân thủ |
| Expiry | Thời điểm quyền miễn trừ hết hiệu lực |
| Renewal | Quyết định gia hạn mới sau khi đánh giá lại |

Không nên dùng từ approved như trạng thái duy nhất. Một ngoại lệ đã được duyệt có thể chưa có hiệu lực, đã hết hạn, đang bị đình chỉ hoặc đã được đóng sau khi remediation hoàn tất.

## 3. Những nguyên tắc thiết kế ngoại lệ

Một quy trình ngoại lệ tốt nên đáp ứng các nguyên tắc sau:

1. **Có lý do cụ thể:** mô tả yêu cầu nghiệp vụ và vì sao policy hiện tại chưa thể đáp ứng.
2. **Phạm vi nhỏ nhất:** giới hạn theo policy ID, resource, account/project, environment, region và thuộc tính liên quan.
3. **Có owner:** một cá nhân hoặc vai trò chịu trách nhiệm theo dõi và hoàn tất remediation.
4. **Có approver:** người có thẩm quyền chấp nhận loại rủi ro đó.
5. **Có thời hạn:** ngày bắt đầu và ngày hết hạn rõ ràng.
6. **Có kiểm soát bù:** giảm thiểu rủi ro trong thời gian miễn trừ.
7. **Có bằng chứng:** lưu ticket, plan, đánh giá rủi ro và quyết định.
8. **Có cơ chế thu hồi:** ngoại lệ có thể bị đình chỉ hoặc đóng sớm nếu điều kiện thay đổi.
9. **Có kiểm tra sau phê duyệt:** thay đổi thực tế vẫn phải qua plan review và quy trình triển khai.

Nếu một yêu cầu không thể nêu rõ phạm vi, owner hoặc thời hạn, tổ chức chưa có đủ thông tin để phê duyệt ngoại lệ.

## 4. Phân biệt owner, requester và approver

Ba vai trò này có thể là ba người khác nhau:

- **Requester:** người đề nghị ngoại lệ và cung cấp thông tin ban đầu.
- **Owner:** người chịu trách nhiệm quản lý ngoại lệ trong toàn bộ thời hạn, theo dõi biện pháp giảm thiểu và hoàn tất remediation.
- **Approver:** người có thẩm quyền quyết định có chấp nhận rủi ro hay không.

Một người có thể đồng thời là requester và owner trong nhóm nhỏ, nhưng approver nên có thẩm quyền phù hợp và mức độc lập cần thiết với rủi ro đang được chấp nhận.

| Vai trò | Trách nhiệm | Không nên mặc định |
|---|---|---|
| Requester | Mô tả nhu cầu, phạm vi, thời gian và bằng chứng | Có quyền tự duyệt |
| Owner | Theo dõi trạng thái, kiểm soát bù, hạn chót và remediation | Chỉ chịu trách nhiệm lúc tạo ticket |
| Approver | Đánh giá rủi ro và phê duyệt/từ chối | Chỉ xác nhận vì requester yêu cầu |
| Policy owner | Định nghĩa chuẩn, giải thích policy và tiêu chí ngoại lệ | Tự động là owner của mọi ngoại lệ |
| Platform/security/finance reviewer | Đưa đánh giá chuyên môn theo loại rủi ro | Thay thế approver nếu không có thẩm quyền |

Tổ chức nên công bố ma trận phân quyền để requester biết ngoại lệ nào cần security, platform, compliance, finance, data owner hoặc người quản lý dịch vụ phê duyệt.

## 5. Phân loại ngoại lệ theo loại rủi ro

Không phải mọi policy violation có cùng mức độ. Một số ngoại lệ chỉ ảnh hưởng metadata; một số khác tác động trực tiếp đến quyền truy cập, dữ liệu hoặc chi phí.

| Nhóm | Ví dụ | Đánh giá cần có |
|---|---|---|
| Security | Mở tạm ingress, nới IAM permission | Threat model, phạm vi truy cập, logging, thời gian |
| Data protection | Tạm hoãn encryption hoặc backup | Phân loại dữ liệu, exposure, bản sao bảo vệ |
| Network | Dùng region/VPC route ngoài chuẩn | Luồng dữ liệu, trust boundary, khả năng cô lập |
| Reliability | Tạm giảm redundancy hoặc retention | RTO/RPO, ảnh hưởng gián đoạn và kế hoạch phục hồi |
| Cost | Vượt ngưỡng chi phí hoặc quota thông thường | Cost estimate, thời gian, budget owner |
| Compliance | Sai lệch yêu cầu kiểm toán hoặc lưu trữ | Điều khoản áp dụng, legal/compliance review |
| Operational | Dùng phiên bản hoặc cấu hình legacy | Hỗ trợ, lộ trình nâng cấp và ngày kết thúc |

Một ngoại lệ có thể thuộc nhiều nhóm. Ví dụ tăng retention có thể làm tăng chi phí nhưng đồng thời đáp ứng yêu cầu compliance. Hãy ghi nhận tất cả tác động để approver không đánh giá một chiều.

## 6. Hồ sơ ngoại lệ tối thiểu

Mỗi ngoại lệ nên có một hồ sơ duy nhất, có thể liên kết với ticket hoặc hệ thống quản trị thay đổi.

Các trường nên có:

| Trường | Mục đích |
|---|---|
| Exception ID | Định danh duy nhất |
| Policy ID và version | Xác định quy tắc được miễn trừ |
| Resource scope | Resource address/ID hoặc tập resource được phép |
| Environment và account | Xác định môi trường và ranh giới quyền |
| Requester | Người tạo yêu cầu |
| Owner | Người chịu trách nhiệm theo dõi |
| Approver và vai trò | Người phê duyệt và căn cứ thẩm quyền |
| Justification | Lý do nghiệp vụ |
| Risk assessment | Rủi ro và tác động |
| Compensating controls | Biện pháp giảm thiểu |
| Start time / expiry | Thời điểm hiệu lực và hết hạn |
| Remediation plan | Công việc đưa hệ thống về chuẩn |
| Evidence | Ticket, plan, review, log và tài liệu liên quan |
| Status | Trạng thái hiện tại của ngoại lệ |

Không lưu secret, token hoặc credential trong hồ sơ ngoại lệ. Chỉ lưu tham chiếu đến nơi bảo mật nếu cần.

## 7. Ví dụ một hồ sơ ngoại lệ

Ví dụ JSON dưới đây minh họa dữ liệu cần quản lý; đây không phải schema mặc định của Terraform hay một resource native.

~~~json
{
  "exception_id": "EXC-2026-0142",
  "policy_id": "NET-INGRESS-004",
  "policy_version": "3",
  "scope": {
    "workspace": "legacy-app-production",
    "resource_address": "aws_security_group.legacy",
    "attribute": "ingress",
    "port": 8443,
    "source_cidr": "198.51.100.24/32"
  },
  "requester": "application-team",
  "owner": "service-owner",
  "approver": "security-duty-manager",
  "justification": "Temporary vendor migration access",
  "compensating_controls": [
    "Source restricted to one vendor IP",
    "Access logged and reviewed daily"
  ],
  "starts_at": "2026-12-01T00:00:00Z",
  "expires_at": "2026-12-08T00:00:00Z",
  "remediation_ticket": "CHANGE-4821",
  "status": "approved"
}
~~~

Dải IP trong ví dụ thuộc vùng tài liệu dành cho minh họa. Khi tạo hồ sơ thật, phải dùng địa chỉ đã được xác minh và chỉ lưu phạm vi cần thiết.

Hồ sơ cần liên kết với plan hoặc commit cụ thể khi ngoại lệ được dùng để cho phép một thay đổi Terraform. Nếu cấu hình thay đổi đáng kể sau khi phê duyệt, phải đánh giá lại vì phạm vi rủi ro ban đầu có thể không còn đúng.

## 8. Đặt phạm vi ngoại lệ theo nguyên tắc least privilege

Ngoại lệ càng rộng, rủi ro càng khó kiểm soát. Thay vì miễn policy cho toàn bộ organization hoặc workspace, hãy giới hạn theo thứ tự:

1. Một policy ID cụ thể.
2. Một resource address hoặc danh sách resource được xác định.
3. Một thuộc tính hoặc hành động cụ thể.
4. Một environment/account/region cụ thể.
5. Một khoảng thời gian xác định.
6. Một commit, run hoặc change request nếu quy trình hỗ trợ.

Ví dụ, nếu chỉ cần mở port 8443 cho một vendor, không miễn toàn bộ quy tắc network ingress. Nếu chỉ một database cần retention dài hơn, không miễn policy backup cho mọi database trong workspace.

Tránh wildcard scope như all resources, all workspaces hoặc all policies trừ trường hợp có căn cứ đặc biệt và cấp phê duyệt cao hơn. Mọi wildcard phải được giải thích và có thời hạn ngắn phù hợp.

## 9. Thiết kế thời hạn và expiry

Thời hạn là thành phần bắt buộc để ngăn ngoại lệ tạm thời trở thành cấu hình vĩnh viễn.

Một hồ sơ nên có:

- **starts_at:** thời điểm ngoại lệ bắt đầu có hiệu lực.
- **expires_at:** thời điểm quyền miễn trừ kết thúc.
- **review_at:** thời điểm owner phải đánh giá tiến độ trước khi hết hạn.
- **renewal_requested_at:** thời điểm bắt đầu quy trình xin gia hạn nếu cần.

Thời hạn nên dựa trên công việc remediation thực tế. Không chọn ngày hết hạn quá xa chỉ để giảm công việc theo dõi. Ngoại lệ có rủi ro cao thường cần TTL ngắn hơn và tần suất review cao hơn.

| Mức rủi ro | Thời hạn tham khảo | Review |
|---|---|---|
| Thấp, metadata hoặc naming | 30–90 ngày | Trước expiry |
| Trung bình, operational setting | 14–30 ngày | Hàng tuần |
| Cao, network/security | 1–7 ngày | Hàng ngày hoặc theo ca |
| Khẩn cấp/break-glass | Vài giờ đến 24 giờ | Sau sự kiện và trước khi hết hạn |

Đây là ví dụ chính sách nội bộ, không phải thời hạn bắt buộc chung. Tổ chức cần xác định TTL dựa trên phân loại dữ liệu, exposure, compliance và khả năng remediation.

## 10. Hết hạn không tự động sửa hạ tầng

Expiry làm mất hiệu lực của waiver theo quy trình quản trị. Nó không tự động đưa resource về cấu hình an toàn và không nên tự động destroy resource.

Khi ngoại lệ hết hạn, workflow cần:

1. Đánh dấu exception là expired hoặc chuyển sang remediation required.
2. Từ chối các run mới dựa trên waiver cũ.
3. Thông báo owner và approver.
4. Tạo hoặc cập nhật remediation task.
5. Chạy policy evaluation và plan để xác định thay đổi cần thiết.
6. Review và apply remediation theo quy trình.
7. Đóng hồ sơ sau khi có bằng chứng tuân thủ.

Nếu expiry chỉ làm trạng thái ticket đổi mà CI vẫn chấp nhận policy violation, thời hạn không có tác dụng kiểm soát. Hệ thống policy enforcement cần kiểm tra trạng thái và thời điểm hết hạn tại lúc đánh giá run.

Không dùng một automation expiry để tự động xóa resource có thể chứa dữ liệu hoặc đang phục vụ production. Remediation cần là một thay đổi có plan, review và phê duyệt tương ứng.

## 11. Gia hạn ngoại lệ là một quyết định mới

Gia hạn không nên chỉ là thao tác đổi ngày hết hạn. Owner cần cung cấp:

- Tiến độ remediation so với kế hoạch ban đầu.
- Lý do chưa thể hoàn tất.
- Rủi ro còn lại và mọi thay đổi về mức độ exposure.
- Bằng chứng các compensating controls vẫn hoạt động.
- Thời hạn mới ngắn nhất có thể.
- Kế hoạch đóng ngoại lệ và mốc thực hiện.

Approver đánh giá lại theo rủi ro hiện tại. Nếu phạm vi, resource, policy version hoặc điều kiện môi trường đã thay đổi, cần tạo hồ sơ mới hoặc yêu cầu đánh giá lại toàn bộ.

Không cho phép auto-renew ngoại lệ security hoặc cost chỉ vì owner chưa hoàn tất công việc. Nếu tổ chức cho phép gia hạn tự động ở nhóm rủi ro thấp, cần quy định điều kiện rõ ràng và lưu audit record.

## 12. Biện pháp giảm thiểu rủi ro trong thời gian ngoại lệ

Compensating controls là biện pháp làm giảm rủi ro khi chuẩn policy chưa thể đáp ứng.

| Ngoại lệ | Biện pháp giảm thiểu có thể áp dụng |
|---|---|
| Mở ingress tạm thời | Giới hạn source CIDR, port, thời gian và bật flow logs |
| Tạm dùng IAM permission rộng | Giới hạn principal, session duration, CloudTrail alert và review |
| Chưa bật backup theo chuẩn | Snapshot thủ công, bản sao độc lập và xác minh restore |
| Chưa thể nâng provider/service version | Cô lập network, pin version, theo dõi CVE và đặt lịch nâng cấp |
| Vượt ngưỡng chi phí | Budget alert, quota, daily spend review và giới hạn thời gian workload |
| Tạm giảm redundancy | Giám sát health, kế hoạch failover và thời gian khôi phục rõ |

Controls phải có owner và bằng chứng hoạt động. Một dòng mô tả monitoring enabled không đủ nếu không xác định log/metric nào được theo dõi, ai nhận cảnh báo và phản ứng trong bao lâu.

## 13. Phân biệt ngoại lệ thường và break-glass

Ngoại lệ thông thường được yêu cầu và phê duyệt trước khi thực hiện thay đổi. Break-glass là quyền truy cập hoặc hành động khẩn cấp khi cần xử lý sự cố và quy trình phê duyệt bình thường không thể đáp ứng kịp.

Break-glass cần:

- Được giới hạn cho nhóm người và tình huống xác định.
- Có xác thực mạnh và ghi log.
- Có thời hạn ngắn hoặc tự thu hồi quyền.
- Ghi nhận incident/change ID.
- Có thông báo cho người chịu trách nhiệm.
- Có review sau sự kiện.
- Có remediation để đưa hệ thống về chuẩn.

Break-glass không phải cơ chế triển khai thường ngày. Không dùng lý do khẩn cấp để bỏ qua audit hoặc biến quyền tạm thời thành quyền thường trực.

## 14. Vai trò của policy as code trong quản lý ngoại lệ

Policy as code giúp đánh giá plan theo quy tắc có thể kiểm tra tự động. Các công cụ và nền tảng có thể gồm:

- Sentinel trong hệ sinh thái Terraform Cloud/HCP Terraform và Terraform Enterprise theo khả năng gói/phiên bản.
- OPA/Rego và Conftest.
- Checkov, Trivy hoặc scanner hạ tầng.
- Policy engine hoặc hệ thống governance nội bộ.

Policy có thể kiểm tra resource attributes, tags, region, network exposure, encryption, cost metadata hoặc các điều kiện khác có trong dữ liệu đầu vào.

Một policy enforcement workflow có thể phân loại kết quả:

| Kết quả | Hành vi |
|---|---|
| Pass | Run đáp ứng policy |
| Advisory / warning | Ghi nhận vi phạm nhưng cho phép tiếp tục theo cấu hình |
| Soft mandatory | Có thể override bởi người có quyền và lý do phù hợp |
| Hard mandatory | Chặn run khi vi phạm |
| Approved exception | Cho phép một phạm vi vi phạm đã được xác thực và còn hiệu lực |

Tên chế độ và khả năng override phụ thuộc policy engine. Cần xác định chính xác policy nào chặn run, ai có thể override và ngoại lệ được xác thực bằng nguồn dữ liệu nào.

Không hardcode danh sách waiver trong một policy file rồi để quên vô thời hạn. Nguồn exception cần có owner, expiry, audit và quy trình cập nhật được kiểm soát.

## 15. Liên kết exception với Terraform plan và run

Một quyết định ngoại lệ chỉ có ý nghĩa khi được gắn với thay đổi cụ thể.

Thông tin liên kết có thể gồm:

- Commit SHA hoặc pull request.
- Workspace, project và environment.
- Terraform run ID.
- Plan artifact hoặc plan JSON đã đánh giá.
- Resource address và thuộc tính bị vi phạm.
- Exception ID, approver và expiry.

Nếu plan được tạo lại sau khi HCL hoặc input variables thay đổi, kết quả cũ có thể không còn đại diện cho thay đổi mới. Policy engine cần đánh giá lại plan mới và xác minh waiver vẫn áp dụng đúng phạm vi.

Không xem một ticket đã duyệt là quyền apply vô điều kiện cho mọi plan trong workspace. Mỗi run cần được kiểm tra theo trạng thái exception và nội dung plan hiện tại.

## 16. Quy trình phê duyệt trước apply

Một workflow điển hình:

1. Developer tạo thay đổi Terraform.
2. CI chạy format, validate, test và tạo plan.
3. Policy engine phát hiện một hoặc nhiều violation.
4. Developer/requester tạo exception request, gắn policy ID và resource scope.
5. Owner đánh giá remediation, controls và thời hạn.
6. Reviewer chuyên môn đánh giá security, platform, compliance hoặc finance.
7. Approver có thẩm quyền quyết định.
8. Exception registry ghi nhận trạng thái và thời hạn.
9. CI xác minh waiver còn hiệu lực và khớp plan.
10. Reviewer xem lại plan cuối cùng và quyết định apply.
11. Hệ thống ghi run ID, commit, approver và exception ID vào audit.

~~~mermaid
flowchart TD
    A[Terraform change] --> B[Plan và policy evaluation]
    B --> C{Policy pass?}
    C -->|Có| D[Review plan bình thường]
    C -->|Không| E[Exception request]
    E --> F[Owner đánh giá scope, risk, controls, expiry]
    F --> G[Security / platform / finance review]
    G --> H{Approver chấp thuận?}
    H -->|Không| I[Từ chối hoặc yêu cầu remediation]
    H -->|Có| J[Đăng ký exception có thời hạn]
    J --> K[CI xác minh scope và expiry với plan]
    K --> D
    D --> L[Approval apply]
    L --> M[Run và audit record]
    M --> N[Theo dõi expiry và remediation]
~~~

Nếu exception không khớp resource address, policy ID, workspace hoặc commit/run scope, CI phải từ chối waiver đó và yêu cầu đánh giá lại.

## 17. Cost exception và phê duyệt chi phí

Policy chi phí có thể giới hạn:

- Chi phí tăng thêm của một plan.
- Tổng chi phí dự kiến của workload.
- Loại instance hoặc tier dịch vụ.
- Region hoặc loại storage.
- Số lượng resource.
- Thời gian chạy workload thử nghiệm.
- Tỷ lệ tăng chi phí so với baseline.

Một cost exception nên nêu:

1. Ước tính chi phí tăng thêm và tổng chi phí.
2. Khoảng thời gian phát sinh chi phí.
3. Budget hoặc cost center chịu trách nhiệm.
4. Owner của workload.
5. Lý do nghiệp vụ và tác động nếu không tăng capacity.
6. Approver có quyền ngân sách.
7. Ngày hết hạn và điều kiện scale-down.

Cost estimate từ plan là ước tính dựa trên dữ liệu pricing và giả định. Nó không phải hóa đơn tương lai hoặc giới hạn chi tiêu cứng. Cần kết hợp cloud budgets, billing alerts, quotas và giám sát chi phí thực tế.

## 18. Phân biệt cost estimate, budget, quota và spending limit

| Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|
| Cost estimate | Ước lượng chi phí của thay đổi hoặc workload | Phụ thuộc pricing, usage và giả định |
| Budget | Đặt mục tiêu/ngưỡng chi phí theo kỳ | Thường cảnh báo; không mặc định chặn provisioning |
| Billing alert | Thông báo khi chi phí đạt ngưỡng | Phát hiện sau khi chi phí phát sinh |
| Service quota | Giới hạn số lượng/capacity API hoặc resource | Không tương đương giới hạn tiền |
| Spending control | Cơ chế chặn hoặc hạn chế chi tiêu nếu nền tảng hỗ trợ | Phạm vi phụ thuộc dịch vụ và cấu hình |

Không tuyên bố rằng Terraform plan hoặc một cost estimate tự ngăn được hóa đơn vượt ngân sách. Muốn có hành động ngăn chặn, phải cấu hình control phù hợp ở cloud/platform và kiểm tra rõ hành vi khi vượt ngưỡng.

## 19. Ví dụ cost exception có thời hạn

Giả sử một workload cần tăng capacity trong bảy ngày để chạy migration. Hồ sơ có thể gồm:

| Trường | Giá trị minh họa |
|---|---|
| Exception ID | COST-2026-0031 |
| Workspace | data-migration-production |
| Owner | data-platform lead |
| Budget owner | finance business partner |
| Requested period | 7 ngày |
| Cost delta estimate | Ước tính theo plan và pricing hiện hành |
| Compensating controls | Daily spend alert và giới hạn số instance |
| Expiry action | Scale-down plan được review trước ngày hết hạn |
| Approver | Người có thẩm quyền ngân sách |

Kế hoạch phải nêu rõ ai xác nhận migration hoàn tất, ai chạy plan scale-down và bằng chứng chi phí thực tế sau công việc. Không nên coi việc exception hết hạn là tín hiệu đủ để tự động terminate mọi resource vì có thể làm gián đoạn workload chưa hoàn tất.

## 20. Tự động kiểm tra expiry trong CI/CD

CI có thể kiểm tra hồ sơ ngoại lệ tại mỗi run:

- Exception ID có tồn tại không?
- Trạng thái có phải approved/active không?
- Thời điểm hiện tại có nằm trong khoảng hiệu lực không?
- Policy ID có khớp violation không?
- Resource scope có khớp plan không?
- Workspace/account/environment có đúng không?
- Approver có thẩm quyền với nhóm rủi ro không?
- Có compensating controls và remediation ticket không?

Ví dụ logic tổng quát:

~~~text
for each policy violation in plan:
    find exception matching policy_id and resource_scope
    require exception.status == "approved"
    require exception.starts_at <= now < exception.expires_at
    require exception.workspace == current_workspace
    require exception.owner is assigned
    require exception.approver has required authority
    require compensating_controls are recorded
    if any check fails:
        block apply and request remediation or new approval
~~~

Đây là pseudocode mô tả quy tắc, không phải cú pháp Terraform hoặc policy engine cụ thể. Triển khai thực tế cần dùng nguồn thời gian đáng tin cậy, xác thực identity và log quyết định.

Không chỉ kiểm tra expiry lúc tạo ticket. Waiver phải được kiểm tra lại ngay trước khi run được phép apply vì nó có thể hết hạn giữa lúc plan và apply.

## 21. Audit trail và bằng chứng

Một ngoại lệ cần có lịch sử đủ để trả lời:

- Ai yêu cầu?
- Ai sở hữu?
- Ai phê duyệt và dựa trên thẩm quyền nào?
- Policy nào bị vi phạm?
- Resource nào nằm trong phạm vi?
- Plan/commit/run nào được cho phép?
- Ngoại lệ bắt đầu và hết hạn lúc nào?
- Biện pháp giảm thiểu nào đã được triển khai?
- Remediation đã hoàn tất chưa?
- Ai đóng hồ sơ và dựa trên bằng chứng nào?

Audit record nên bất biến hoặc có lịch sử phiên bản, phân quyền sửa rõ ràng và liên kết tới hệ thống change management. Việc sửa scope hoặc expiry cần tạo sự kiện audit mới, không ghi đè lịch sử phê duyệt ban đầu.

Giữ plan, state và log theo chính sách bảo mật. Chúng có thể chứa dữ liệu nhạy cảm; auditability không đồng nghĩa với việc mọi người được đọc toàn bộ artifact.

## 22. Theo dõi danh mục ngoại lệ

Platform/security/finance team nên có dashboard hoặc báo cáo tổng hợp để phát hiện ngoại lệ quá hạn và tập trung rủi ro.

Các chỉ số hữu ích:

- Số ngoại lệ đang active theo policy và mức rủi ro.
- Số ngoại lệ sắp hết hạn trong 7/14/30 ngày.
- Số ngoại lệ quá hạn chưa remediation.
- Tỷ lệ gia hạn trên tổng số ngoại lệ.
- Tuổi trung bình của ngoại lệ.
- Số ngoại lệ theo owner/team/workspace.
- Tỷ lệ remediation hoàn tất đúng hạn.
- Tổng cost delta đang được chấp thuận.
- Số ngoại lệ security có compensating controls chưa được xác minh.

Dashboard không thay thế hồ sơ gốc. Mỗi số liệu cần drill down được về Exception ID, owner, approver và bằng chứng.

## 23. Quy trình đóng ngoại lệ

Một ngoại lệ chỉ nên đóng khi có bằng chứng rằng điều kiện miễn trừ không còn cần thiết hoặc rủi ro đã được xử lý.

Trình tự:

1. Owner xác nhận remediation đã hoàn tất.
2. Tạo plan mới và kiểm tra policy violation đã biến mất.
3. Apply thay đổi remediation theo quy trình.
4. Chạy lại policy evaluation hoặc compliance scan.
5. Xác minh tài nguyên thực tế.
6. Gắn bằng chứng vào hồ sơ.
7. Approver hoặc policy owner xác nhận đóng theo quy định.
8. Thu hồi waiver khỏi nguồn policy evaluation.
9. Ghi audit event và đóng ticket.

Nếu ngoại lệ bị thu hồi sớm, cần thông báo owner, đánh giá tác động và lên kế hoạch remediation. Nếu ngoại lệ hết hạn mà remediation chưa xong, hồ sơ phải chuyển trạng thái quá hạn và run mới phải bị xử lý theo policy.

## 24. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không có expiry | Ngoại lệ tạm thời trở thành vĩnh viễn | Bắt buộc ngày hết hạn |
| Owner và approver không rõ | Không ai theo dõi hoặc chịu trách nhiệm | Gán vai trò cụ thể |
| Approver tự duyệt mọi loại rủi ro | Thiếu độc lập và sai thẩm quyền | Dùng approval matrix |
| Scope quá rộng | Waiver che nhiều resource không liên quan | Giới hạn policy/resource/attribute |
| Gia hạn tự động | Rủi ro tồn tại mà không được đánh giá lại | Yêu cầu renewal review |
| Không có compensating controls | Rủi ro tăng trong thời gian miễn trừ | Bắt buộc control có owner và bằng chứng |
| CI chỉ kiểm tra ticket tồn tại | Ticket cũ vẫn có thể cho phép apply | Kiểm tra status, expiry và scope ở mỗi run |
| Không gắn waiver với plan | Plan mới có thể vượt phạm vi được duyệt | Gắn commit/run/plan và đánh giá lại |
| Hết hạn tự động xóa resource | Có thể gây downtime hoặc mất dữ liệu | Tạo remediation plan riêng |
| Cost estimate bị coi là budget cap | Chi phí thực tế vẫn có thể vượt ngưỡng | Kết hợp budget, alert, quota và monitoring |
| Không lưu lịch sử thay đổi | Không truy vết được quyết định | Audit event và version history |
| Đóng ticket nhưng không kiểm tra policy | Violation vẫn còn trong hạ tầng | Chạy lại scan/plan và xác minh |

## 25. Checklist trước khi phê duyệt

- [ ] Policy ID và version được xác định.
- [ ] Resource, attribute, workspace và environment được giới hạn cụ thể.
- [ ] Lý do nghiệp vụ và tác động nếu từ chối đã rõ.
- [ ] Risk assessment có bằng chứng.
- [ ] Requester và owner đã được gán.
- [ ] Approver có đúng thẩm quyền và mức độc lập cần thiết.
- [ ] Compensating controls có owner và cách xác minh.
- [ ] Start time, expiry và review date được ghi.
- [ ] Remediation plan có mốc và người thực hiện.
- [ ] Exception ID liên kết với ticket/change record.
- [ ] Waiver khớp với commit/run/plan dự kiến.
- [ ] CI có thể kiểm tra status, scope và expiry.
- [ ] Plan vẫn được review trước apply.
- [ ] Saved plan, state và evidence được bảo vệ.

## 26. Checklist quản lý trong thời hạn ngoại lệ

- [ ] Owner nhận nhắc hạn trước expiry.
- [ ] Compensating controls được xác minh theo lịch.
- [ ] Mọi thay đổi scope đều được đánh giá và phê duyệt lại.
- [ ] Run mới kiểm tra waiver còn hiệu lực.
- [ ] Không có auto-renew ngoài policy đã công bố.
- [ ] Cost delta được đối chiếu với actual spend nếu liên quan.
- [ ] Remediation tiến triển theo mốc đã cam kết.
- [ ] Khi hết hạn, waiver bị vô hiệu hóa trong policy enforcement.
- [ ] Quá hạn được escalated tới owner và approver.
- [ ] Đóng ngoại lệ sau khi policy scan và xác minh thực tế đạt.

## 27. Kết luận

Quản lý ngoại lệ là một phần của governance, không phải cách loại bỏ policy. Mỗi waiver cần xác định policy, resource scope, lý do, risk assessment, owner, approver, compensating controls, thời hạn và kế hoạch remediation. Owner chịu trách nhiệm theo dõi; approver chịu trách nhiệm chấp nhận rủi ro theo thẩm quyền; requester cung cấp thông tin và bằng chứng.

Thời hạn phải được kiểm tra ở mỗi lần policy evaluation và trước apply. Khi hết hạn, quyền miễn trừ chấm dứt, nhưng hạ tầng cần được đưa về tuân thủ qua một remediation plan có review và phê duyệt. Gia hạn là một quyết định mới dựa trên rủi ro và tiến độ hiện tại.

Với ngoại lệ chi phí, cần phân biệt cost estimate, budget, billing alert, quota và spending control. Estimate giúp dự báo, budget giúp theo dõi mục tiêu, còn cơ chế chặn chi tiêu phụ thuộc dịch vụ và cấu hình riêng. Kết hợp hồ sơ có cấu trúc, phê duyệt đúng vai trò, CI kiểm tra scope/expiry, audit trail và dashboard giúp tổ chức xử lý nhu cầu đặc biệt mà vẫn duy trì trách nhiệm và khả năng kiểm soát.
