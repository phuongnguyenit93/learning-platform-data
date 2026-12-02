# Thống nhất quy tắc xem xét thay đổi hạ tầng

Infrastructure as Code (IaC) đưa cấu hình hạ tầng vào quy trình phát triển phần mềm. Một thay đổi trong repository có thể tạo máy chủ, mở cổng mạng, cấp quyền truy cập, thay đổi database hoặc xóa tài nguyên đang phục vụ người dùng. Vì vậy, review IaC cần kiểm tra cả ý định trong mã, kế hoạch thay đổi mà công cụ dự kiến thực hiện và tác động vận hành sau khi triển khai.

Quy tắc xem xét thay đổi hạ tầng giúp nhiều nhóm đánh giá theo cùng một tiêu chuẩn. Quy tắc cần xác định ai chịu trách nhiệm, thay đổi nào cần chuyên gia phê duyệt, bằng chứng nào phải có, cách đánh giá plan và cách xử lý ngoại lệ. Khi tiêu chuẩn được thống nhất, nhóm giảm được thay đổi thiếu kiểm soát và có thể truy vết lý do một thay đổi đã được chấp thuận.

## 1. Mục tiêu của review IaC

Review IaC không chỉ tìm lỗi cú pháp hoặc kiểm tra cách viết mã. Người review cần xác nhận thay đổi:

- Giải quyết đúng nhu cầu và nằm trong phạm vi được yêu cầu.
- Tạo ra đúng tài nguyên và hành vi dự kiến.
- Không làm lộ dữ liệu, secret hoặc quyền truy cập ngoài ý muốn.
- Không gây gián đoạn không được chấp thuận cho workload đang chạy.
- Có quota, capacity và ngân sách phù hợp.
- Tuân thủ kiến trúc, chuẩn bảo mật và chính sách tổ chức.
- Có thể kiểm thử, triển khai, quan sát và phục hồi.
- Có chủ sở hữu rõ ràng sau khi triển khai.

Một thay đổi có thể hợp lệ về mặt Terraform nhưng không phù hợp với kiến trúc hoặc chính sách. Ví dụ, security group mở cổng SSH ra Internet có thể vượt qua validate nhưng vẫn là thay đổi rủi ro cao. Review cần đánh giá ý nghĩa vận hành và bảo mật của thay đổi.

## 2. Xác định phạm vi và phân loại thay đổi

Trước khi review, cần hiểu thay đổi ảnh hưởng đến thành phần nào và mức độ rủi ro ra sao. Có thể phân loại theo tác động:

| Nhóm thay đổi | Ví dụ | Mức xem xét phù hợp |
|---|---|---|
| Thay đổi nhỏ, ít rủi ro | Tag, mô tả, output không nhạy cảm | Review thông thường và kiểm tra tự động |
| Thay đổi cấu hình workload | Loại máy, số replica, tham số dịch vụ | Review bởi owner của workload và kiểm tra plan |
| Thay đổi mạng | CIDR, route, firewall, DNS, endpoint | Review bởi owner mạng/bảo mật và đánh giá ảnh hưởng kết nối |
| Thay đổi danh tính/quyền | IAM role, policy, trust relationship, service account | Review chuyên môn về bảo mật và quyền tối thiểu |
| Thay đổi dữ liệu bền vững | Database, bucket, volume, backup, retention | Review bởi owner dữ liệu và kế hoạch bảo vệ/khôi phục |
| Thay đổi state hoặc cấu trúc module | Tách state, move resource, backend, module interface | Review bởi owner nền tảng và kế hoạch migration |
| Thay thế hoặc xóa tài nguyên quan trọng | Database production, network hub, key | Review rủi ro cao, phê duyệt rõ và phương án rollback/restore |

Phân loại này là gợi ý để xây dựng chính sách. Tổ chức cần xác định ngưỡng cụ thể dựa trên mức độ quan trọng của hệ thống, yêu cầu tuân thủ và khả năng chịu gián đoạn.

## 3. Ai chịu trách nhiệm xem xét?

Một thay đổi hạ tầng thường liên quan nhiều vai trò. Không nhất thiết mọi người đều phải review mọi pull request; cần chỉ định người phù hợp với loại thay đổi.

| Vai trò | Trách nhiệm trong review |
|---|---|
| Author | Mô tả nhu cầu, phạm vi, rủi ro, cách kiểm thử và phương án triển khai |
| Code owner/module owner | Đánh giá thiết kế, giao diện module và tác động đến thành phần mình sở hữu |
| Platform/infrastructure reviewer | Kiểm tra kiến trúc, state, dependency, khả năng vận hành và tính nhất quán |
| Security reviewer | Đánh giá IAM, network exposure, encryption, secret và trust policy |
| Data/service owner | Đánh giá backup, retention, migration, downtime và tác động đến dữ liệu/workload |
| Approver/release owner | Xác nhận điều kiện phát hành, cửa sổ triển khai và quyền apply |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm phải được nêu rõ. Với thay đổi rủi ro cao, nên yêu cầu người review có năng lực chuyên môn phù hợp và không phải chính tác giả thay đổi.

## 4. Xác định ownership bằng CODEOWNERS và quy tắc repository

Repository có thể chứa nhiều module hoặc môi trường do các nhóm khác nhau sở hữu. File CODEOWNERS giúp chỉ định nhóm chịu trách nhiệm review theo đường dẫn.

Ví dụ:

~~~text
# Infrastructure modules
/modules/network/             @platform-network
/modules/identity/            @platform-security
/modules/database/            @data-platform

# Environment roots
/environments/production/     @platform-operations

# Pipeline and policy
/.github/workflows/           @platform-security @platform-operations
/policies/                    @platform-security
~~~

Đây là ví dụ về cấu trúc; tên nhóm cần thay bằng team hoặc handle thực tế trong repository. CODEOWNERS cần được kết hợp với branch protection để yêu cầu review từ owner. Chỉ tạo file CODEOWNERS mà không bật quy tắc yêu cầu review thì chưa bảo đảm owner đã phê duyệt.

Những file cần owner rõ ràng thường gồm:

- Module mạng, danh tính, mã hóa và dữ liệu dùng chung.
- Root module production và backend/state configuration.
- Workflow CI/CD, reusable workflow và trust policy.
- Policy as code, quy tắc bảo mật và danh sách dependency được phép.
- Module interface được nhiều nhóm sử dụng.

Khi ownership thay đổi, cần cập nhật CODEOWNERS và tài liệu trách nhiệm cùng lúc để yêu cầu review không bị gửi đến nhóm đã ngừng quản lý.

## 5. Quy trình pull request chuẩn cho IaC

Một pull request nên cung cấp đủ thông tin để reviewer hiểu thay đổi mà không phải tự đoán:

1. Tác giả mô tả vấn đề và mục tiêu.
2. Xác định môi trường, module và tài nguyên bị ảnh hưởng.
3. Đưa ra thay đổi mã và cập nhật tài liệu liên quan.
4. Chạy format, validate, test và policy checks.
5. Tạo plan trong môi trường phù hợp và lưu kết quả an toàn.
6. Reviewer đọc diff mã nguồn, dependency và plan.
7. Owner chuyên môn phê duyệt nếu thay đổi thuộc phạm vi của họ.
8. Sau khi đạt điều kiện review, merge vào branch được bảo vệ.
9. Pipeline triển khai theo quy trình phê duyệt môi trường.
10. Xác minh sau triển khai và liên kết kết quả với pull request.

~~~mermaid
flowchart TD
    A["Tạo pull request"] --> B["Mô tả phạm vi và rủi ro"]
    B --> C["Format, validate, test và policy checks"]
    C --> D["Tạo plan trong môi trường phù hợp"]
    D --> E["Review mã nguồn và dependency"]
    E --> F["Review plan và tác động"]
    F --> G{"Đạt yêu cầu?"}
    G -->|"Chưa"| H["Yêu cầu chỉnh sửa"]
    H --> C
    G -->|"Đạt"| I["Owner/approver phê duyệt"]
    I --> J["Merge protected branch"]
    J --> K["Pipeline triển khai"]
    K --> L["Xác minh và lưu bằng chứng"]
~~~

Nếu mã thay đổi sau khi reviewer đã phê duyệt, cần xác định thay đổi mới có làm mất hiệu lực review hoặc plan trước đó không. Thay đổi về resource, quyền, dependency, workflow hoặc plan phải được review lại theo chính sách.

## 6. Nội dung tối thiểu của pull request

Mô tả pull request cần nêu:

- **Mục đích:** vấn đề cần giải quyết hoặc năng lực hạ tầng cần bổ sung.
- **Phạm vi:** module, môi trường, account/project, region và tài nguyên liên quan.
- **Tác động:** create, update, replace, delete; thay đổi quyền, mạng, dữ liệu hoặc chi phí.
- **Dependency:** provider, module, API hoặc dịch vụ nào bị ảnh hưởng.
- **Kiểm thử:** lệnh đã chạy, kết quả validate/test và kiểm tra thực tế nếu có.
- **Triển khai:** thứ tự, cửa sổ, điều kiện dừng và người chịu trách nhiệm.
- **Phục hồi:** backup, rollback, restore hoặc cách xử lý nếu apply thất bại.
- **Bằng chứng:** liên kết plan, policy report, test result và ticket liên quan.

Ví dụ mẫu:

~~~markdown
## Mục tiêu
Mô tả lý do và kết quả mong muốn.

## Phạm vi
- Môi trường:
- Module:
- Tài nguyên:
- Account/project và region:

## Tác động dự kiến
- Tạo:
- Cập nhật:
- Thay thế:
- Xóa:
- Bảo mật/quyền truy cập:
- Dữ liệu/khả năng sẵn sàng:
- Chi phí/quota:

## Kiểm thử
- Format/validate:
- Unit/integration/policy:
- Plan:
- Kiểm tra sau triển khai:

## Triển khai và phục hồi
- Thứ tự/cửa sổ:
- Owner:
- Điều kiện dừng:
- Rollback/restore:

## Bằng chứng
- Plan artifact:
- Test report:
- Ticket/approval:
~~~

Mẫu này cần được điều chỉnh theo quy trình của tổ chức. Với thay đổi nhỏ, có thể rút gọn nội dung nhưng vẫn phải giữ thông tin đủ để đánh giá.

## 7. Review diff mã nguồn

Reviewer nên đọc diff theo thứ tự từ ý định đến chi tiết:

1. Xác nhận mục tiêu có phù hợp với ticket hoặc yêu cầu đã thống nhất.
2. Kiểm tra phạm vi file thay đổi có đúng module và môi trường không.
3. Xem resource, module, data source, variable, output và lifecycle rule mới hoặc bị sửa.
4. Kiểm tra dependency, provider version, module source và lock file.
5. Tìm thay đổi có thể mở quyền, tạo endpoint công khai hoặc tắt bảo vệ.
6. Kiểm tra state address, backend và tác động của refactor.
7. Xác nhận tag, owner, cost center và metadata vận hành.
8. Đọc test và policy để hiểu những gì đã được xác minh.

Không nên chỉ review các dòng được thêm. Một dòng bị xóa có thể loại bỏ encryption, backup, logging hoặc deletion protection. Thay đổi tên biến hay output có thể ảnh hưởng nhiều consumer dù không tạo resource mới.

## 8. Review Terraform plan

Plan cho biết công cụ dự kiến thay đổi hệ thống như thế nào sau khi đối chiếu cấu hình, state và trạng thái thực tế. Reviewer cần đọc cả tổng quan và chi tiết:

- Số lượng resource được tạo, cập nhật, thay thế và xóa.
- Resource address và thuộc tính cũ/mới.
- Nguyên nhân provider yêu cầu replacement.
- Thứ tự create-before-destroy hoặc destroy-before-create.
- Thay đổi phụ thuộc lan sang resource khác.
- Thay đổi output mà module hoặc root module khác đang sử dụng.
- Giá trị unknown hoặc computed có ảnh hưởng đến quyết định không.
- Plan có đúng backend, workspace, account/project, region và commit không.

Các ký hiệu thường gặp trong plan Terraform:

| Ký hiệu | Ý nghĩa |
|---|---|
| + | Tạo mới |
| ~ | Cập nhật tại chỗ |
| - | Xóa |
| -/+ | Hủy cũ rồi tạo mới |
| +/- | Tạo mới rồi hủy cũ |

Không nên đánh giá plan chỉ bằng số lượng thay đổi. Một thay đổi duy nhất ở IAM trust policy hoặc route table có thể có tác động lớn hơn hàng chục tag update.

Plan artifact có thể chứa thông tin nhạy cảm. Chỉ lưu trong kho có phân quyền, liên kết với commit SHA và run ID; không dán toàn bộ plan vào comment công khai hoặc log mà người ngoài có thể đọc.

## 9. Đánh giá rủi ro theo tác động

Có thể dùng ma trận đơn giản để xác định mức review:

| Mức rủi ro | Dấu hiệu | Điều kiện review |
|---|---|---|
| Thấp | Metadata, tag, mô tả hoặc thay đổi không ảnh hưởng hành vi | Một reviewer phù hợp và kiểm tra tự động |
| Trung bình | Cấu hình workload, scaling, endpoint hoặc storage không chứa dữ liệu quan trọng | Owner module/workload và plan review |
| Cao | IAM, network exposure, encryption, database, state hoặc thay đổi có downtime | Reviewer chuyên môn, kiểm tra policy và kế hoạch triển khai/phục hồi |
| Rất cao | Xóa/thay thế dữ liệu production, thay đổi quyền quản trị, backend/state migration hoặc thay đổi diện rộng | Nhiều bên liên quan, phê duyệt riêng, backup/restore hoặc rollback đã xác minh |

Mức rủi ro nên dựa trên tác động và khả năng phục hồi, không chỉ số dòng diff hoặc số resource. Thay đổi có thể nhỏ về mã nhưng lớn về hậu quả.

## 10. Những nội dung bảo mật cần kiểm tra

Với mọi thay đổi liên quan hạ tầng, reviewer cần xem:

- IAM role, policy, trust relationship và quyền impersonation.
- Public IP, ingress/egress, firewall, route và endpoint.
- Encryption at rest, encryption in transit và key policy.
- Secret được lấy từ secret manager hay bị ghi trực tiếp vào mã.
- Logging, audit, backup, retention và deletion protection.
- Service account và workload identity có quyền tối thiểu không.
- Provider/module/action có nguồn và phiên bản đáng tin cậy không.
- Pipeline có cấp token hoặc credential cho nguồn không tin cậy không.

Các thay đổi mở rộng quyền hoặc tắt cơ chế bảo vệ cần giải thích lý do, phạm vi, thời hạn nếu là ngoại lệ và người chịu trách nhiệm. Reviewer không nên chấp nhận một thay đổi chỉ vì pipeline không báo lỗi.

## 11. Kiểm tra state, module và dependency

Thay đổi cấu trúc IaC có thể ảnh hưởng state và các module tiêu thụ:

- Đổi địa chỉ resource có thể khiến Terraform đề xuất destroy/create nếu không có migration phù hợp.
- Tách state có thể làm thay đổi backend, quyền đọc và thứ tự triển khai.
- Đổi output hoặc kiểu dữ liệu có thể phá vỡ consumer.
- Nâng version module/provider có thể thay đổi schema hoặc hành vi resource.
- Thay nguồn module hoặc dependency không cố định có thể làm kết quả triển khai không tái lập.

Reviewer cần xác nhận:

1. Có cần moved block, import hoặc state migration không?
2. State có backup và lock theo cơ chế backend không?
3. Những root module nào đang dùng output hoặc module interface này?
4. Dependency đã được pin theo version/tag/commit phù hợp chưa?
5. Có kế hoạch chuyển đổi consumer nếu interface thay đổi không tương thích không?
6. Plan sau refactor có tránh xóa hoặc tạo lại tài nguyên ngoài ý muốn không?

Không chấp nhận thay đổi state chỉ dựa trên giả định rằng tài nguyên thực tế sẽ được giữ nguyên. Cần có plan và bằng chứng ánh xạ trước/sau.

## 12. Đánh giá chi phí và quota

Review IaC cần xem xét tác động tài chính và năng lực:

- Tài nguyên mới có làm tăng chi phí thường xuyên không?
- Thay đổi loại máy, dung lượng hoặc số replica ảnh hưởng chi phí bao nhiêu?
- Có tài nguyên tạm thời khi replacement hoặc triển khai song song không?
- Quota và headroom ở account/project/region có đủ không?
- Có tăng phí data transfer, request, logging, backup hoặc license không?
- Tag owner, service, environment và cost center có đầy đủ không?
- Budget hoặc forecast có cần cập nhật không?

Ước tính chi phí cần ghi rõ giả định về thời gian chạy, tải, vùng và discount. Nếu chưa thể ước tính chính xác, cần nêu rõ phần chưa xác định thay vì bỏ qua tác động tài chính.

## 13. Bằng chứng kiểm thử và policy

Một pull request nên liên kết kết quả kiểm tra phù hợp với rủi ro:

| Kiểm tra | Bằng chứng cần có |
|---|---|
| Format/lint | Kết quả lệnh và phiên bản công cụ |
| Validate | Kết quả validate và provider/module đã khởi tạo |
| Unit test | Test case, assertion và kết quả |
| Policy as code | Báo cáo policy, vi phạm và ngoại lệ |
| Integration test | Môi trường test, resource scope, kết quả kết nối và cleanup |
| Plan review | Plan summary, commit SHA, backend/workspace và digest |
| Security check | Kết quả kiểm tra secret, IAM, network và dependency |
| Post-deploy verification | Health check, API check và trạng thái dịch vụ |

Một status check màu xanh chỉ có ý nghĩa nếu nó chạy trên đúng commit và từ workflow đáng tin cậy. Không dùng kết quả test cũ cho một commit đã thay đổi.

## 14. Quy tắc phê duyệt và bảo vệ branch

Branch dùng để triển khai production nên được bảo vệ:

- Bắt buộc pull request và review trước khi merge.
- Yêu cầu owner review cho các đường dẫn nhạy cảm.
- Bắt buộc status checks từ pipeline đáng tin cậy.
- Hủy approval cũ khi có commit mới làm thay đổi nội dung được duyệt.
- Giới hạn force push, xóa branch và quyền bypass.
- Gắn production deployment với protected environment.
- Yêu cầu người có thẩm quyền phê duyệt plan và cửa sổ triển khai.
- Ghi nhận actor, reviewer, approver, commit và plan digest.

Approval phải gắn với nội dung cụ thể. Nếu plan thay đổi sau khi được phê duyệt, phải review lại. Nếu commit thay đổi, các kiểm tra và phê duyệt cần được đánh giá lại theo chính sách.

Không nên để một người tự viết, tự phê duyệt và tự triển khai thay đổi rủi ro cao mà không có kiểm soát bổ sung. Với nhóm nhỏ, có thể áp dụng review chéo hoặc phê duyệt từ owner hệ thống liên quan.

## 15. Xử lý thay đổi khẩn cấp

Sự cố có thể yêu cầu thay đổi hạ tầng nhanh hơn quy trình review thông thường. Quy trình khẩn cấp cần có ngoại lệ nhưng vẫn phải truy vết:

1. Xác định sự cố, mức độ ảnh hưởng và lý do cần thay đổi ngay.
2. Chỉ định người chịu trách nhiệm và người phê duyệt khẩn cấp.
3. Giới hạn phạm vi và thời hạn của thay đổi.
4. Lưu lệnh, plan, API event và bằng chứng thao tác.
5. Kiểm tra trạng thái sau thay đổi và xác nhận dịch vụ phục hồi.
6. Tạo pull request cập nhật IaC để mã nguồn phản ánh trạng thái được chấp nhận.
7. Thực hiện post-incident review và bổ sung kiểm soát nếu cần.

Không nên để thay đổi khẩn cấp tồn tại ngoài mã nguồn vô thời hạn. Nếu không cập nhật IaC, lần apply sau có thể ghi đè thay đổi hoặc tạo drift khó giải thích.

## 16. Phân biệt review, approval và apply

Ba bước này có vai trò khác nhau:

- **Review:** đánh giá nội dung mã, plan, rủi ro và bằng chứng.
- **Approval:** xác nhận người có thẩm quyền chấp thuận thay đổi theo chính sách.
- **Apply:** thực thi thay đổi bằng danh tính có quyền trên môi trường đích.

Một reviewer có thể xác nhận kỹ thuật nhưng không phải người có quyền phê duyệt ngân sách hoặc cửa sổ production. Một approver không nên thay thế review chuyên môn nếu không có đủ thông tin kỹ thuật. Job apply cần kiểm tra commit, plan artifact và environment gate trước khi nhận quyền.

~~~mermaid
flowchart LR
    A["Author"] --> B["Technical review"]
    B --> C["Risk / policy review"]
    C --> D["Authorized approval"]
    D --> E["Apply identity"]
    E --> F["Deployment"]
    F --> G["Verification and audit"]
~~~

## 17. Mẫu tiêu chí quyết định

Reviewer có thể dùng các câu hỏi sau để đưa ra quyết định:

| Câu hỏi | Nếu câu trả lời là chưa/không rõ |
|---|---|
| Mục tiêu và phạm vi thay đổi đã rõ chưa? | Yêu cầu tác giả bổ sung mô tả |
| Người sở hữu module và tài nguyên đã review chưa? | Chuyển đến owner phù hợp |
| Plan có khớp với ý định và commit hiện tại không? | Tạo lại plan và review |
| Có thao tác replace/delete hoặc thay đổi quyền nhạy cảm không? | Yêu cầu đánh giá rủi ro chuyên sâu |
| State, dependency và output contract có bị ảnh hưởng không? | Bổ sung migration và consumer impact |
| Test và policy checks có đủ cho mức rủi ro không? | Bổ sung kiểm thử hoặc bằng chứng |
| Quota, budget và cửa sổ triển khai có phù hợp không? | Dừng để điều chỉnh hoặc xin phê duyệt |
| Có phương án phục hồi và owner sau triển khai không? | Bổ sung kế hoạch vận hành |

Kết quả review nên thuộc một trong các trạng thái rõ ràng: approved, changes requested hoặc rejected. Bình luận chung như “looks good” không đủ nếu thay đổi có tác động lớn mà không nêu điều kiện đã được kiểm tra.

## 18. Lưu dấu vết quyết định

Để hỗ trợ kiểm toán và điều tra, repository hoặc hệ thống quản lý thay đổi nên lưu:

- Pull request ID và commit SHA.
- Người tạo, reviewer và approver.
- CODEOWNER đã tham gia review.
- Plan digest và môi trường đích.
- Test, policy và security report.
- Ticket hoặc yêu cầu thay đổi liên quan.
- Thời điểm apply, danh tính cloud và kết quả.
- Ngoại lệ được chấp thuận, người chấp thuận và thời hạn.

Không lưu secret, token hoặc state nhạy cảm trong phần mô tả pull request. Các artifact như plan và report cần phân quyền, retention và audit phù hợp.

## 19. Nguyên tắc thống nhất quy tắc review

- Phân loại thay đổi theo tác động và khả năng phục hồi.
- Chỉ định owner cho module, môi trường, workflow, policy và tài nguyên dùng chung.
- Yêu cầu pull request có mục tiêu, phạm vi, rủi ro, kiểm thử và kế hoạch phục hồi.
- Review cả diff mã nguồn lẫn plan; không dựa riêng vào validate.
- Tăng mức review với IAM, mạng, dữ liệu, state và thao tác replace/delete.
- Kiểm tra dependency, module interface, quota, budget và tác động vận hành.
- Gắn approval với commit và plan cụ thể.
- Bảo vệ branch, CODEOWNERS, pipeline và production environment.
- Có quy trình ngoại lệ khẩn cấp và cập nhật IaC sau thay đổi.
- Lưu bằng chứng review, approval, apply và xác minh sau triển khai.

Quy tắc review thống nhất giúp quyết định thay đổi hạ tầng dựa trên trách nhiệm và bằng chứng rõ ràng. Khi tác giả, owner, reviewer và approver hiểu vai trò của mình, nhóm có thể phát triển IaC nhanh hơn mà vẫn kiểm soát được rủi ro đối với bảo mật, dữ liệu, chi phí và độ sẵn sàng.
