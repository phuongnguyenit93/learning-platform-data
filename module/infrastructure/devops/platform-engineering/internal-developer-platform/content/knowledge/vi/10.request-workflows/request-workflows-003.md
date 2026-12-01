# Kiểm tra quyền và chính sách trước khi tạo công việc

Internal Developer Platform (IDP) cho phép lập trình viên yêu cầu tạo dịch vụ, cấp tài nguyên, khởi chạy pipeline hoặc triển khai phần mềm qua các hành trình tự phục vụ. Mỗi yêu cầu có thể tạo ra thay đổi thật trong repository, cloud account, cluster, network hoặc môi trường production. Vì vậy, trước khi tạo một công việc (job hoặc workflow) để thực hiện yêu cầu, nền tảng phải xác định người gọi là ai, họ có quyền thực hiện hành động đó trên tài nguyên được chọn hay không và yêu cầu có đáp ứng chính sách của tổ chức hay không.

Kiểm tra quyền và chính sách là một phần của luồng xử lý ở phía máy chủ. Giao diện có thể ẩn lựa chọn mà người dùng không được phép dùng để giảm nhầm lẫn, nhưng quyết định cuối cùng phải được thực hiện tại API hoặc điểm thực thi có thẩm quyền. Portal, API, CLI và các tích hợp tự động cần đi qua cùng một quy tắc kiểm soát. Nếu chỉ kiểm tra trên giao diện, người dùng có thể gọi trực tiếp API hoặc gửi một payload đã chỉnh sửa để vượt qua giới hạn.

## 1. Phân biệt xác thực, quyền truy cập và chính sách

Ba khái niệm thường xuất hiện cùng nhau nhưng trả lời các câu hỏi khác nhau:

- **Xác thực (authentication):** xác minh danh tính của người hoặc workload đang gửi yêu cầu. Ví dụ: kiểm tra token, issuer, audience, chữ ký và thời hạn.
- **Ủy quyền (authorization):** quyết định danh tính đó có được phép thực hiện một hành động trên một tài nguyên cụ thể hay không. Ví dụ: thành viên `team-commerce` có quyền tạo dịch vụ trong namespace phát triển.
- **Đánh giá chính sách (policy evaluation):** áp dụng các quy tắc của tổ chức dựa trên danh tính, hành động, tài nguyên và ngữ cảnh. Ví dụ: chỉ cho phép tạo database production nếu có owner hợp lệ, phân loại dữ liệu phù hợp, cấu hình mã hóa và phê duyệt cần thiết.

Một người dùng đăng nhập thành công không có nghĩa họ được phép tạo mọi loại tài nguyên. Tương tự, thành viên của một nhóm có thể được tạo dịch vụ trong môi trường `dev` nhưng không được tự triển khai lên `production`. Quyền thường trả lời “ai được làm gì ở đâu”; policy có thể bổ sung điều kiện về cấu hình, thời điểm, mức rủi ro, quota, trạng thái phê duyệt và các yêu cầu tuân thủ.

| Lớp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Danh tính có hợp lệ không? | Token còn hạn và được phát hành bởi identity provider tin cậy |
| Authorization | Danh tính có quyền với hành động và tài nguyên không? | Người dùng thuộc nhóm sở hữu được phép tạo dịch vụ trong môi trường `dev` |
| Policy | Yêu cầu có đáp ứng tất cả điều kiện bắt buộc không? | Resource profile nằm trong quota, image được phép và secret được tham chiếu từ secret manager |
| Approval | Có cần người có thẩm quyền phê duyệt không? | Triển khai production cần approval từ owner hoặc người trực |

Không nên gộp tất cả thành một cờ `allowed` mà không giữ lý do và loại quyết định. Phân loại rõ giúp giao diện giải thích đúng, nhóm vận hành điều tra được và tổ chức kiểm toán được cách quyết định được đưa ra.

## 2. Xác định đối tượng, hành động, tài nguyên và ngữ cảnh

Một quyết định authorization cần có đủ thông tin để đánh giá. Có thể mô hình hóa yêu cầu bằng bốn nhóm thuộc tính:

1. **Subject (chủ thể):** người dùng hoặc workload đã được xác thực, nhóm, vai trò và các thuộc tính danh tính có nguồn đáng tin cậy.
2. **Action (hành động):** thao tác cụ thể như `service.create`, `database.provision`, `deployment.start` hoặc `secret.read`.
3. **Resource (tài nguyên):** đối tượng bị tác động, chẳng hạn service, project, namespace, database, environment hoặc cloud account.
4. **Context (ngữ cảnh):** môi trường, thời điểm, mức độ quan trọng, phân loại dữ liệu, trạng thái phê duyệt, quota và thông tin liên quan khác.

Ví dụ, hai yêu cầu đều có hành động `database.provision` nhưng có thể nhận quyết định khác nhau vì một yêu cầu tạo database phát triển trong sandbox còn yêu cầu kia tạo database production chứa dữ liệu nhạy cảm.

Một đối tượng quyết định minh họa:

```json
{
  "subject": {
    "id": "user-1842",
    "groups": ["team-commerce", "developers"],
    "role": "developer"
  },
  "action": "database.provision",
  "resource": {
    "serviceId": "orders-api",
    "environment": "production",
    "dataClassification": "confidential"
  },
  "context": {
    "region": "ap-southeast-1",
    "resourceProfile": "large",
    "approvalId": null
  }
}
```

Đây là cấu trúc minh họa. API thực tế cần xác định schema, trường bắt buộc và nguồn dữ liệu cho từng thuộc tính. Không được tin các thuộc tính nhạy cảm chỉ vì chúng xuất hiện trong payload do trình duyệt gửi lên. Nhóm của người dùng, vai trò hiệu lực, phân loại dữ liệu hoặc trạng thái phê duyệt nên được lấy từ identity provider, service catalog hoặc hệ thống có thẩm quyền tương ứng.

## 3. Chọn mô hình quyền phù hợp

IDP thường cần kết hợp nhiều cách kiểm soát thay vì chỉ dựa vào một role chung.

| Mô hình | Cách quyết định | Khi hữu ích |
|---|---|---|
| RBAC (Role-Based Access Control) | Gán quyền theo vai trò như developer, service-owner, platform-admin | Các quyền phổ biến và tương đối ổn định |
| ABAC (Attribute-Based Access Control) | Đánh giá thuộc tính subject, resource và context | Quyền phụ thuộc nhóm, môi trường, phân loại dữ liệu, region hoặc mức rủi ro |
| ReBAC (Relationship-Based Access Control) | Đánh giá quan hệ giữa chủ thể và tài nguyên | Quyền phụ thuộc ownership, membership hoặc quan hệ quản lý |

Ví dụ, role `developer` cho phép tạo dịch vụ từ template được hỗ trợ. Quan hệ `memberOf(team-commerce)` xác định người dùng có thể tạo dịch vụ cho nhóm nào. ABAC giới hạn hành động theo môi trường và phân loại dữ liệu. Nếu yêu cầu liên quan đến production hoặc dữ liệu nhạy cảm, policy có thể yêu cầu approval bổ sung.

Nên cấp quyền theo nguyên tắc least privilege: chỉ cấp hành động và phạm vi cần thiết cho công việc. Tránh role `admin` được dùng cho các thao tác thường ngày hoặc cấp quyền rộng ở cấp toàn tổ chức chỉ để một workflow chạy được. Quyền quản trị, quyền phê duyệt và quyền thực thi nên được phân tách khi rủi ro yêu cầu.

## 4. Đặt điểm thực thi và điểm ra quyết định rõ ràng

Trong kiến trúc kiểm soát truy cập, có thể dùng các vai trò sau:

- **PEP (Policy Enforcement Point):** điểm thực thi chính sách. PEP chặn yêu cầu, thu thập ngữ cảnh cần thiết, gọi đánh giá và chỉ cho phép hành động tiếp tục khi quyết định hợp lệ.
- **PDP (Policy Decision Point):** điểm ra quyết định. PDP đánh giá policy và trả về permit, deny hoặc quyết định cần xử lý bổ sung.
- **PIP (Policy Information Point):** nguồn cung cấp thuộc tính và dữ liệu ngữ cảnh, ví dụ nhóm người dùng, ownership, phân loại dữ liệu hoặc quota.
- **PAP (Policy Administration Point):** nơi quản lý, phiên bản hóa và phát hành policy.

Một IDP có thể triển khai các vai trò này trong nhiều dịch vụ hoặc gộp một số thành phần, nhưng ranh giới trách nhiệm cần rõ. API nhận yêu cầu thường đóng vai trò PEP; policy engine là PDP; identity provider, service catalog và quota service là nguồn thuộc tính; repository hoặc pipeline policy là nơi quản lý policy.

```mermaid
flowchart TD
    U[Portal / API / CLI] --> A[API xác thực token]
    A --> PEP[PEP: kiểm tra request]
    PEP --> PIP[Đọc nhóm, ownership, resource và quota]
    PIP --> PDP[PDP: đánh giá policy]
    PDP --> D{Quyết định}
    D -- Deny --> R[Trả lý do từ chối an toàn]
    D -- Permit --> V[Kiểm tra approval và điều kiện cuối]
    V --> J[Tạo request / workflow]
    J --> L[Ghi audit và trả request ID]
```

PEP phải nằm trên mọi đường đi có thể tạo thay đổi. Nếu portal gọi API A nhưng CLI có thể gọi thẳng API B để tạo job, cả hai API đều phải thực thi kiểm tra tương đương hoặc dùng chung một điểm thực thi tin cậy. Không nên để một endpoint nội bộ có thể bỏ qua policy chỉ vì nó không được hiển thị trên giao diện.

## 5. Thực hiện kiểm tra trước khi tạo job hoặc workflow

Thứ tự xử lý cần bảo đảm rằng chưa có công việc thực thi nào được tạo trước khi quyết định cho phép được xác lập. Một luồng tham khảo:

1. Nhận request và xác minh token, issuer, audience, thời hạn cùng phạm vi truy cập.
2. Chuẩn hóa hành động và tài nguyên; xác định `serviceId`, environment và loại công việc từ schema đã được máy chủ kiểm soát.
3. Lấy thuộc tính subject từ nguồn danh tính tin cậy và thuộc tính resource từ catalog hoặc registry có thẩm quyền.
4. Kiểm tra authorization cơ bản: chủ thể có quyền yêu cầu hành động trên tài nguyên này không?
5. Đánh giá policy: cấu hình, môi trường, quota, phân loại dữ liệu, vùng triển khai và các điều kiện bắt buộc có hợp lệ không?
6. Kiểm tra yêu cầu approval hoặc điều kiện bổ sung nếu policy quy định.
7. Ghi quyết định và phiên bản policy vào audit log.
8. Chỉ khi quyết định cho phép và các điều kiện bắt buộc đã đạt, mới tạo request hoặc workflow ở trạng thái phù hợp.
9. Trả request ID và trạng thái ban đầu để người dùng theo dõi.

Luồng này giúp ngăn yêu cầu không hợp lệ tiêu thụ worker, tạo tài nguyên một phần hoặc để lại job không có chủ sở hữu. Với công việc bất đồng bộ, cần lưu lại quyết định, ngữ cảnh cần thiết và phiên bản policy để có thể giải thích sau này vì sao công việc được phép bắt đầu.

## 6. Kết hợp quyền với điều kiện policy

Một quyết định có thể dựa trên nhiều quy tắc. Ví dụ, tạo một dịch vụ trong môi trường phát triển có thể được phép khi người dùng thuộc nhóm sở hữu, template đang được hỗ trợ và quota còn đủ. Tạo database production có thể cần thêm yêu cầu mã hóa, backup, phân loại dữ liệu và approval.

Ví dụ bảng quy tắc:

| Hành động | Điều kiện quyền | Điều kiện policy bổ sung |
|---|---|---|
| Tạo dịch vụ `dev` | Thành viên nhóm sở hữu hoặc được ủy quyền | Template được hỗ trợ, tên hợp lệ, quota còn đủ |
| Cấp database `staging` | Có quyền yêu cầu tài nguyên trong project | Profile được phép, backup và network policy hợp lệ |
| Cấp database `production` | Owner hoặc vai trò được ủy quyền | Phân loại dữ liệu, mã hóa, backup, approval và cost center hợp lệ |
| Triển khai `production` | Có quyền triển khai dịch vụ | Artifact đã qua kiểm tra, policy đạt và approval còn hiệu lực |
| Đọc secret | Có quyền với đúng secret và workload | Secret được phép dùng trong environment, truy cập có audit |

Policy cần mô tả cả điều kiện bắt buộc lẫn điều kiện khuyến nghị. Không nên coi một khuyến nghị về nhãn hoặc tài liệu như điều kiện chặn nếu tổ chức chưa quyết định đó là yêu cầu bắt buộc. Ngược lại, các điều kiện về quyền, secret, phân vùng mạng hoặc dữ liệu nhạy cảm không nên bị hạ xuống thành cảnh báo không chặn nếu rủi ro yêu cầu phải từ chối.

## 7. Ví dụ policy dưới dạng mã

Policy as Code giúp lưu quy tắc trong hệ thống quản lý phiên bản, review thay đổi, chạy kiểm thử và phát hành có kiểm soát. Ví dụ dưới đây minh họa một policy đơn giản theo cú pháp gần với Rego của Open Policy Agent (OPA):

```rego
package idp.service

default allow := false

allow if {
  input.action == "service.create"
  input.subject.authenticated == true
  "developer" in input.subject.roles
  input.subject.team == input.resource.ownerTeam
  input.resource.environment == "dev"
  input.resource.templateSupported == true
  input.context.quotaAvailable == true
}
```

Đoạn mã chỉ là ví dụ khái niệm; schema thực tế, cách biểu diễn nhóm và cách gọi policy engine cần được kiểm thử trong môi trường của tổ chức. Quy tắc mặc định từ chối (`default deny`) giúp yêu cầu thiếu thuộc tính hoặc không khớp quy tắc không tự động được cho phép.

Một policy production có thể cần nhiều kết quả hơn `allow` hoặc `deny`, chẳng hạn `require_approval`, `needs_more_information` hoặc `deny_with_reason_code`. Nếu dùng nhiều trạng thái, API phải định nghĩa rõ trạng thái nào cho phép tạo request chờ phê duyệt. Không được coi yêu cầu chờ approval là đã được phép thực thi công việc rủi ro cao.

## 8. Kiểm tra quota, ngân sách và giới hạn tài nguyên

Quyền tạo tài nguyên không có nghĩa người dùng được tiêu thụ tài nguyên không giới hạn. Policy cần xét quota theo nhóm, project, environment, loại tài nguyên hoặc cost center. Một yêu cầu có thể hợp lệ về role nhưng bị từ chối vì vượt hạn mức hoặc không có ngân sách.

Ví dụ, một nhóm có thể được tạo tối đa một số lượng database nhỏ trong `dev`, nhưng cần phê duyệt để tạo profile lớn hoặc tài nguyên production. Khi đánh giá quota, cần xem cả tài nguyên đã cấp, yêu cầu đang chờ và reservation để tránh nhiều yêu cầu đồng thời cùng vượt hạn mức.

Nếu kiểm tra quota và tạo công việc là hai thao tác tách biệt, có thể xảy ra race condition: hai request cùng đọc thấy quota còn đủ rồi đồng thời tạo tài nguyên. Với tài nguyên giới hạn, nên dùng reservation hoặc thao tác cập nhật có điều kiện để kiểm tra và giữ quota một cách nhất quán. Reservation cần có thời hạn và được giải phóng khi yêu cầu bị từ chối, hủy hoặc thất bại theo quy trình.

## 9. Xử lý approval và phân tách nhiệm vụ

Một số hành động có rủi ro cao cần người có thẩm quyền phê duyệt. Ví dụ: triển khai production, cấp quyền quản trị, tạo tài nguyên có chi phí lớn hoặc truy cập dữ liệu nhạy cảm. Approval nên là một trạng thái được quản lý riêng, có người phê duyệt, thời điểm, phạm vi và thời hạn hiệu lực.

Các nguyên tắc cần xác định:

- Ai có thể yêu cầu và ai có thể phê duyệt?
- Người yêu cầu có được tự phê duyệt yêu cầu của chính mình không?
- Approval áp dụng cho đúng service, environment, phiên bản và cấu hình nào?
- Thay đổi payload sau khi phê duyệt có làm mất hiệu lực approval không?
- Approval hết hạn hoặc policy thay đổi thì cần đánh giá lại điều gì?
- Ai được phép hủy hoặc thu hồi phê duyệt?

Để bảo đảm separation of duties, một số hành động có thể yêu cầu người phê duyệt khác người yêu cầu. Approval phải gắn với nội dung yêu cầu cụ thể; nếu cấu hình tài nguyên hoặc artifact thay đổi sau khi được duyệt, hệ thống cần xác định có phải phê duyệt lại hay không.

## 10. Ngăn lỗi TOCTOU và thay đổi ngữ cảnh giữa lúc kiểm tra và thực thi

TOCTOU (time-of-check to time-of-use) xảy ra khi điều kiện được kiểm tra tại một thời điểm nhưng thay đổi trước khi hành động thực sự diễn ra. Ví dụ: người dùng có quyền khi gửi yêu cầu, nhưng bị loại khỏi nhóm trước lúc workflow chạy; quota còn đủ lúc kiểm tra nhưng bị request khác sử dụng; approval bị thu hồi sau khi job đã được xếp hàng.

Để giảm rủi ro:

- Gắn quyết định với request ID, subject, action, resource và phiên bản policy.
- Lưu dấu thời gian và các thuộc tính quan trọng đã dùng để đánh giá.
- Kiểm tra lại các điều kiện có thể thay đổi ngay trước bước thực thi nhạy cảm.
- Dùng reservation, transaction hoặc conditional update cho quota và tài nguyên cạnh tranh.
- Kiểm tra lại approval còn hiệu lực và đúng với payload hiện tại.
- Giới hạn thời gian sống của quyết định cho phép; không dùng quyết định cũ vô thời hạn.

Không phải mọi thuộc tính đều cần kiểm tra lại ở mọi bước. Hãy xác định rủi ro và điểm thay đổi có thể xảy ra. Với triển khai production hoặc thao tác đặc quyền, kiểm tra lại ngay trước hành động thường phù hợp hơn việc chỉ tin quyết định ở thời điểm gửi request.

## 11. Quyết định khi policy engine hoặc nguồn thuộc tính không sẵn sàng

Policy engine, identity provider, catalog hoặc quota service có thể gặp lỗi. Hành vi khi đó phải được xác định theo rủi ro của hành động.

| Tình huống | Hành vi nên cân nhắc |
|---|---|
| Token không hợp lệ hoặc hết hạn | Từ chối xác thực và yêu cầu đăng nhập lại |
| Không lấy được nhóm hoặc ownership | Không tự suy diễn quyền; từ chối hoặc chuyển sang trạng thái chờ xác minh theo quy trình an toàn |
| Policy engine không phản hồi | Với hành động nhạy cảm, từ chối an toàn; chỉ dùng cache quyết định nếu có quy tắc freshness và phạm vi rõ ràng |
| Quota service không sẵn sàng | Không cấp tài nguyên vượt giới hạn khi không thể xác minh quota |
| Approval service không truy cập được | Không thực thi hành động yêu cầu approval |
| Log audit tạm thời lỗi | Hành động đặc quyền cần dừng nếu không thể bảo đảm ghi nhận bắt buộc; quy định riêng cho hành động ít rủi ro |

Fail closed là lựa chọn thường phù hợp với hành động nhạy cảm: nếu không thể chứng minh yêu cầu được phép thì không thực thi. Với chức năng ít rủi ro, tổ chức có thể thiết kế chế độ suy giảm có giới hạn, nhưng phải nêu rõ dữ liệu nào được dùng, thời hạn cache, hành động nào bị khóa và cách đối soát sau khi hệ thống phục hồi.

Không nên mặc định “policy engine lỗi thì cho phép để không gián đoạn”. Cách đó biến sự cố phụ thuộc thành đường vòng vượt kiểm soát. Nếu có cache quyết định, cần ràng buộc với subject, action, resource, policy version và thời hạn; không tái sử dụng một quyết định cho tài nguyên hoặc ngữ cảnh khác.

## 12. Trả kết quả và lỗi có thể xử lý

API cần phân biệt lỗi xác thực, lỗi quyền, vi phạm policy, yêu cầu cần approval và lỗi kỹ thuật. Điều này giúp portal hiển thị hướng xử lý phù hợp và người dùng không phải đoán lý do.

| Kết quả | Ý nghĩa | Phản hồi API thường gặp |
|---|---|---|
| Chưa xác thực | Không có danh tính hợp lệ | `401 Unauthorized` |
| Không có quyền | Danh tính hợp lệ nhưng không được phép thực hiện hành động | `403 Forbidden` |
| Dữ liệu không hợp lệ | Payload không đúng schema hoặc thiếu trường | `400 Bad Request` hoặc `422 Unprocessable Content` |
| Xung đột trạng thái | Tên đã tồn tại, quota reservation xung đột hoặc trạng thái đã đổi | `409 Conflict` |
| Cần phê duyệt | Yêu cầu đã qua kiểm tra ban đầu nhưng cần approval trước khi thực thi | Có thể trả `202 Accepted` với trạng thái `pending_approval` nếu request đã được lưu an toàn |
| Phụ thuộc tạm thời lỗi | Không thể đánh giá policy hoặc nguồn thuộc tính | `503 Service Unavailable` hoặc trạng thái retry phù hợp |

Ví dụ phản hồi khi policy từ chối:

```json
{
  "code": "POLICY_DENIED",
  "message": "Yêu cầu chưa đáp ứng điều kiện triển khai production.",
  "requestId": "req-01J9ABCD42",
  "details": [
    {
      "field": "approvalId",
      "reason": "APPROVAL_REQUIRED",
      "action": "Gửi yêu cầu phê duyệt theo quy trình của nhóm sở hữu."
    }
  ]
}
```

Phản hồi cho người dùng chỉ nên chứa thông tin cần để khắc phục. Không tiết lộ policy nội bộ, tên nhóm đặc quyền, biểu thức điều kiện nhạy cảm hoặc dữ liệu của người dùng khác. Chi tiết đầy đủ có thể được lưu trong audit log có phân quyền. Nếu bị từ chối, không tạo workflow thực thi; nếu có tạo một request record để theo dõi approval, phải biểu thị rõ nó đang chờ và chưa được phép thực hiện hành động rủi ro.

## 13. Ghi audit để giải thích quyết định

Mỗi quyết định quan trọng nên có dấu vết để trả lời: ai yêu cầu, yêu cầu hành động gì, trên tài nguyên nào, policy nào được áp dụng, kết quả ra sao và ai phê duyệt nếu có. Audit log cần đủ thông tin để tái dựng quyết định mà không lưu bí mật hoặc dữ liệu nhạy cảm không cần thiết.

Các trường thường hữu ích:

- `requestId` và `correlationId` để nối các bước xử lý.
- Subject ID hoặc workload identity đã xác thực.
- Action, resource ID và environment.
- Quyết định `permit`, `deny` hoặc `pending_approval`.
- Reason code hoặc nhóm lý do.
- Policy ID, policy version và thời điểm đánh giá.
- Các nguồn thuộc tính đã sử dụng và phiên bản hoặc thời điểm của chúng.
- Approval ID, người phê duyệt và thời điểm nếu có.
- Kết quả tạo workflow hoặc lý do không tạo.

Audit log nên có kiểm soát truy cập, bảo vệ tính toàn vẹn và thời gian lưu giữ phù hợp. Không ghi access token, secret hoặc payload chứa dữ liệu nhạy cảm nguyên vẹn nếu không cần. Khi điều tra, người có thẩm quyền có thể dùng request ID để xem quyết định và bước xử lý liên quan.

## 14. Kiểm thử policy trước khi phát hành

Policy thay đổi có thể ảnh hưởng hàng loạt hành trình tự phục vụ. Vì vậy, policy cần được quản lý như mã nguồn: review, version control, kiểm thử và triển khai có kiểm soát.

Các lớp kiểm thử hữu ích:

1. **Unit test:** kiểm tra từng quy tắc với đầu vào cho phép, từ chối và thiếu thuộc tính.
2. **Negative test:** xác nhận người dùng không thể tự nâng quyền, đổi owner trong payload hoặc gọi trực tiếp endpoint khác để bỏ qua PEP.
3. **Boundary test:** kiểm tra quota đúng ngưỡng, approval hết hạn, environment khác nhau và resource profile đặc biệt.
4. **Integration test:** xác minh API lấy đúng nhóm, ownership, quota và policy version từ các nguồn.
5. **Regression test:** bảo đảm thay đổi policy không vô tình mở quyền hoặc chặn hành trình hợp lệ trước đó.
6. **Canary hoặc staged rollout:** triển khai policy mới cho môi trường hoặc nhóm nhỏ, theo dõi kết quả rồi mới mở rộng.

Ví dụ bảng test policy:

| Subject | Action | Resource / Context | Kết quả mong đợi |
|---|---|---|---|
| Developer thuộc owner team | `service.create` | Môi trường `dev`, template được hỗ trợ, quota đủ | Permit |
| Developer không thuộc owner team | `service.create` | Cùng dịch vụ và môi trường | Deny |
| Developer thuộc owner team | `deployment.start` | Môi trường `production`, chưa có approval | Deny hoặc pending approval theo hợp đồng API |
| Service owner | `deployment.start` | Production, artifact đạt kiểm tra, approval hợp lệ | Permit |
| Người dùng bất kỳ | `database.provision` | Quota đã hết | Deny |
| Request thiếu environment | `service.create` | Resource không đầy đủ | Deny hoặc validation error trước policy |

Nên theo dõi tỷ lệ permit/deny theo action và reason code sau khi phát hành. Một thay đổi làm tỷ lệ từ chối tăng đột ngột có thể là dấu hiệu policy sai, nguồn thuộc tính lỗi hoặc một thay đổi tổ chức chưa được đồng bộ. Cần có khả năng rollback policy về phiên bản đã biết tốt.

## 15. Ví dụ luồng tạo dịch vụ từ template

Một lập trình viên thuộc `team-commerce` muốn tạo `orders-api` từ template `http-service` trong môi trường `dev`. IDP thực hiện các bước:

1. Xác thực token và xác định danh tính người yêu cầu.
2. Lấy nhóm hiệu lực từ identity provider; xác định `team-commerce` là nhóm sở hữu hợp lệ.
3. Kiểm tra template `http-service` đang được hỗ trợ và người dùng có quyền sử dụng.
4. Kiểm tra tên dịch vụ chưa tồn tại, quota của nhóm còn đủ và môi trường `dev` được phép.
5. Đánh giá policy với subject, action `service.create`, resource và context đã chuẩn hóa.
6. Ghi quyết định permit cùng policy version và request ID.
7. Tạo workflow khởi tạo repository, pipeline, metadata catalog và tài nguyên phát triển.
8. Ghi audit kết quả, trả request ID và hiển thị trạng thái để người dùng theo dõi.

Nếu người dùng đổi environment thành `production`, policy có thể yêu cầu approval và điều kiện bảo vệ bổ sung. Nếu họ tự sửa payload để khai báo mình thuộc một nhóm khác, API bỏ qua giá trị không đáng tin và lấy nhóm từ nguồn danh tính. Nếu policy engine không sẵn sàng, yêu cầu không được tự động chuyển sang trạng thái cho phép.

## 16. Mẫu rà soát kiểm soát trước khi tạo công việc

Trước khi đưa một hành động self-service vào sử dụng, nhóm nền tảng, bảo mật và chủ sở hữu dịch vụ có thể rà soát các nội dung sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Danh tính | Người hoặc workload được xác thực bằng cơ chế nào? |
| Subject | Nhóm, role và thuộc tính được lấy từ nguồn tin cậy nào? |
| Action | Hành động có tên và phạm vi cụ thể chưa? |
| Resource | Tài nguyên và môi trường được định danh thế nào? |
| Authorization | Ai được phép thực hiện hành động trên tài nguyên này? |
| Policy | Điều kiện bắt buộc, quota và giới hạn rủi ro là gì? |
| Enforcement | Mọi đường vào đều đi qua PEP ở phía máy chủ chưa? |
| Approval | Khi nào cần phê duyệt, ai phê duyệt và approval gắn với payload nào? |
| Thời điểm kiểm tra | Điều kiện nào cần đánh giá lại trước lúc thực thi? |
| Lỗi phụ thuộc | Policy engine hoặc nguồn thuộc tính lỗi thì hệ thống xử lý ra sao? |
| Audit | Có thể giải thích ai được phép hoặc bị từ chối theo policy version nào không? |
| Kiểm thử | Có negative test, boundary test và regression test chưa? |

Kiểm tra quyền và chính sách trước khi tạo công việc giúp IDP chỉ khởi chạy những hành động có danh tính, phạm vi và điều kiện hợp lệ. Khi dùng chung một hợp đồng kiểm soát ở mọi điểm vào, áp dụng least privilege, xử lý rõ approval và lỗi phụ thuộc, nền tảng có thể tự động hóa quy trình mà vẫn giữ được khả năng kiểm soát, truy vết và giải thích quyết định.
