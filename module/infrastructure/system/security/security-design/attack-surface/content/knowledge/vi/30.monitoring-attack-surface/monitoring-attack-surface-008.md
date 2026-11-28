# Configuration drift monitoring

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Monitoring attack surface**. Bài học hướng dẫn cách phát hiện khi cấu hình thực tế của hệ thống lệch khỏi trạng thái mong muốn hoặc baseline bảo mật. Sai lệch có thể xuất hiện do thay đổi thủ công, pipeline, tự động mở rộng, cập nhật của nhà cung cấp hoặc hành động trái phép. Theo dõi drift giúp phát hiện sớm điểm phơi bày mới, quyền vượt mức, logging bị tắt và các thay đổi làm suy yếu ranh giới bảo mật.

## 1. Configuration drift là gì?

**Configuration drift** là sự khác biệt giữa cấu hình đang có hiệu lực và cấu hình mong muốn đã được phê duyệt. Trạng thái mong muốn có thể được mô tả trong Infrastructure as Code (IaC), configuration management, policy, baseline hoặc một nguồn cấu hình chuẩn khác.

Drift có thể xuất hiện ở nhiều lớp:

- Cloud resource: public access, security group, route, IAM policy, encryption hoặc logging.
- Hệ điều hành: service, package, firewall, user, permission và runtime setting.
- Container và orchestration: image, manifest, privileged mode, network policy, service account và admission rule.
- Ứng dụng: debug mode, feature flag, endpoint, CORS, session và authentication setting.
- Database và storage: network binding, account privilege, backup, retention và access policy.
- Monitoring và security control: audit, alert, agent, log forwarding và endpoint protection.

Không phải mọi khác biệt đều là rủi ro. Một thay đổi có thể được phê duyệt nhưng chưa cập nhật nguồn khai báo; một thay đổi khẩn cấp có thể cần thiết để khôi phục dịch vụ. Ngược lại, một thay đổi nhỏ như mở thêm cổng, cấp wildcard permission hoặc tắt audit có thể tạo đường tấn công mới. Vì vậy, drift cần được phát hiện, đối chiếu với change record và đánh giá theo tác động.

## 2. Vì sao cần giám sát liên tục?

Môi trường cloud và ứng dụng thay đổi thường xuyên. Nếu chỉ review cấu hình khi phát hành, một thay đổi sau đó có thể tồn tại lâu mà không được phát hiện.

| Nguồn drift | Ví dụ | Rủi ro |
|---|---|---|
| Thay đổi thủ công | Operator mở port hoặc public access qua console | Tạo điểm vào ngoài quy trình review |
| Pipeline sai | Module IaC hoặc tham số deploy thay đổi ngoài dự kiến | Nhiều tài nguyên nhận cấu hình yếu |
| Quyền bị sửa | Role được thêm quyền quản trị rộng | Tăng phạm vi tác động của credential |
| Tự động mở rộng | Instance mới dùng template cũ hoặc khác baseline | Một phần hệ thống không được bảo vệ đồng nhất |
| Cập nhật nhà cung cấp | Default hoặc behavior của dịch vụ thay đổi | Cấu hình hiệu lực khác với kỳ vọng |
| Agent bị tắt | Audit hoặc security agent ngừng gửi dữ liệu | Mất khả năng phát hiện và điều tra |
| Tài nguyên mồ côi | Public IP, DNS record hoặc bucket không còn owner | Điểm phơi bày không được quản lý |
| Hành động trái phép | Kẻ tấn công sửa firewall, logging hoặc IAM | Che giấu hoạt động và mở rộng quyền |

Giám sát drift giúp thu hẹp thời gian từ khi cấu hình thay đổi đến khi tổ chức biết và xử lý. Đây là một phần của việc theo dõi thay đổi bề mặt tấn công.

## 3. Xác định desired state và nguồn sự thật

Muốn phát hiện drift, cần xác định trạng thái nào là chuẩn. Có thể có nhiều nguồn mô tả cấu hình: IaC, policy-as-code, baseline, manifest, hệ thống configuration management và thông số được phê duyệt. Hãy chỉ định nguồn có thẩm quyền cho từng loại tài sản và quy tắc xử lý khi các nguồn mâu thuẫn.

Một định nghĩa desired state nên có:

- Tài sản, môi trường và phạm vi áp dụng.
- Thuộc tính cần giám sát và giá trị hoặc điều kiện mong muốn.
- Phiên bản của module, policy hoặc baseline.
- Owner chịu trách nhiệm và người phê duyệt thay đổi.
- Mức độ quan trọng và hậu quả nếu thuộc tính bị thay đổi.
- Ngoại lệ hợp lệ, phạm vi và thời hạn.
- Cách thu thập observed state và xác minh kết quả.

Ví dụ, một security group có thể được khai báo trong IaC với ingress chỉ cho phép từ load balancer. Desired state cần xác định cả port, protocol, source và tài nguyên đích. Chỉ kiểm tra xem security group có tồn tại hay không sẽ không phát hiện việc một rule `0.0.0.0/0` được thêm vào.

Không coi Terraform state hoặc file khai báo là bằng chứng đầy đủ về cấu hình đang chạy. Cần lấy observed state từ API, agent hoặc control plane thực tế rồi so sánh với desired state. Nếu một thuộc tính không thể quan sát, ghi rõ khoảng trống thay vì mặc định không có drift.

## 4. Các cách phát hiện drift

### So sánh định kỳ

Theo lịch, thu thập cấu hình thực tế và so sánh với desired state. Chu kỳ có thể khác nhau theo mức rủi ro: tài sản công khai, IAM, network và logging cần theo dõi thường xuyên hơn tài sản ít quan trọng. Cần cân bằng độ trễ phát hiện, chi phí API và tải của hệ thống.

### Event-driven monitoring

Nhận sự kiện từ cloud audit log, control plane, hệ thống quản lý cấu hình hoặc nền tảng triển khai khi có thay đổi. Cách này giúp phát hiện nhanh hành động như mở public access, thêm IAM permission hoặc tắt logging. Event cần được đối chiếu với trạng thái hiện tại để tránh cảnh báo dựa trên sự kiện cũ hoặc bị đảo ngược ngay sau đó.

### Agent và runtime observation

Agent trên host, container hoặc workload có thể thu thập service, package, file permission, process và setting đang chạy. Cần bảo vệ agent, xác thực nguồn dữ liệu, giám sát heartbeat và phát hiện khi agent bị tắt hoặc mất kết nối. Dữ liệu agent không thay thế quan sát ở cloud control plane hoặc network.

### Policy-as-code và admission control

Policy có thể kiểm tra cấu hình trong pull request, pipeline hoặc lúc tạo tài nguyên. Cách này ngăn một số drift trước khi triển khai. Tuy nhiên, thay đổi thủ công ngoài pipeline vẫn có thể xảy ra, vì vậy cần kiểm tra trạng thái runtime.

## 5. Kiến trúc giám sát drift

Một luồng giám sát tham khảo gồm nguồn desired state, bộ thu thập observed state, bộ so sánh, hệ thống phân tích rủi ro và quy trình phản hồi.

```mermaid
flowchart LR
    D[Desired state / IaC / Baseline]
    E[Change events / Audit logs]
    O[Observed state / Cloud API / Agents]
    C[Drift evaluator]
    R[Risk and exception context]
    A[Alert / Ticket / Response]
    D --> C
    E --> C
    O --> C
    C --> R --> A
    A -->|Approved remediation| D
```

Bộ so sánh cần chuẩn hóa dữ liệu trước khi so sánh. Ví dụ, thứ tự phần tử trong danh sách không nhất thiết làm thay đổi ý nghĩa policy; giá trị mặc định có thể được biểu diễn khác nhau giữa API và IaC. Nếu không chuẩn hóa, hệ thống có thể tạo nhiều false positive. Ngược lại, chuẩn hóa quá mức có thể bỏ qua khác biệt bảo mật như nguồn CIDR, quyền action hoặc trạng thái public access.

Mỗi drift finding nên chứa tài sản, thuộc tính thay đổi, desired value, observed value, thời điểm, actor hoặc nguồn thay đổi nếu biết, mức rủi ro, bằng chứng, owner và trạng thái xử lý.

## 6. Phân loại và ưu tiên drift

Không xử lý mọi drift theo cùng một thứ tự. Ưu tiên dựa trên tài sản, mức phơi bày, quyền được cấp, dữ liệu, khả năng bị khai thác và dấu hiệu thay đổi trái phép.

| Mức ưu tiên tham khảo | Ví dụ | Hành động ban đầu |
|---|---|---|
| Khẩn cấp | Public database, wildcard admin permission, audit bị tắt trên control plane quan trọng | Xác minh ngay, hạn chế exposure hoặc thu hồi quyền theo quy trình ứng phó |
| Cao | Port quản trị mở rộng, encryption bị tắt, service account có quyền ngoài phạm vi | Giao owner xử lý sớm và theo dõi sát |
| Trung bình | Agent hoặc log forwarding lệch cấu hình trên một nhóm workload | Điều tra nguyên nhân và khắc phục theo hạn |
| Thấp / thông tin | Metadata không ảnh hưởng policy hoặc thay đổi đã được phê duyệt nhưng chưa đồng bộ nguồn khai báo | Cập nhật nguồn chuẩn và đóng finding có bằng chứng |

Các mức trên là ví dụ; tổ chức cần định nghĩa tiêu chí, SLA và quy trình escalation riêng. Nếu drift có dấu hiệu do kẻ tấn công tạo ra, xử lý như một sự kiện bảo mật: bảo toàn bằng chứng, xác định actor, kiểm tra các thay đổi liên quan và đánh giá khả năng credential đã bị chiếm.

## 7. Phân biệt drift hợp lệ và drift không được phép

Một thay đổi có thể hợp lệ khi có change request, owner, phê duyệt và thời hạn. Để phân biệt, kết hợp:

- Audit event: principal nào thay đổi, từ nguồn nào và thời điểm nào.
- Change record: ticket, pull request, deployment hoặc emergency change tương ứng.
- Desired state: commit hoặc phiên bản baseline có hiệu lực tại thời điểm thay đổi.
- Exception register: ngoại lệ, người phê duyệt và ngày hết hạn.
- Observed state: cấu hình hiện tại sau khi thay đổi.

Không tự động đóng drift chỉ vì actor là tài khoản quản trị. Tài khoản hợp lệ có thể bị chiếm hoặc bị dùng sai. Cần đối chiếu với thay đổi đã được phê duyệt và phạm vi hành động.

Nếu thay đổi khẩn cấp được chấp nhận, ghi nhận lý do, người thực hiện, tác động, biện pháp bù và thời hạn đưa trạng thái về chuẩn. Khi hoàn tất, cập nhật nguồn khai báo nếu thay đổi là vĩnh viễn hoặc khôi phục cấu hình theo desired state.

## 8. Phản hồi và khắc phục drift

Quy trình phản hồi nên có các bước:

1. Xác minh finding và thu thập cấu hình hiệu lực cùng audit evidence.
2. Xác định thay đổi có được phê duyệt không và có dấu hiệu xâm nhập không.
3. Đánh giá tài sản, dữ liệu, quyền và attack path bị ảnh hưởng.
4. Chọn hành động: khôi phục desired state, tạo ngoại lệ có thời hạn, cô lập tài sản hoặc chuyển sang incident response.
5. Thực hiện thay đổi qua nguồn cấu hình có kiểm soát và ghi nhận người phê duyệt.
6. Thu thập observed state mới, chạy lại evaluator và xác minh finding đã được xử lý.
7. Cập nhật ticket, owner, exception và bài học để ngăn tái diễn.

Không nên tự động sửa mọi drift mà không xét ngữ cảnh. Một rule firewall mới có thể phục vụ thay đổi production đã được phê duyệt; tự động xóa rule có thể gây gián đoạn. Ngược lại, một public access trái phép có thể cần hành động khẩn cấp. Auto-remediation chỉ phù hợp khi tài sản, desired state, quyền thực thi, rollback và tác động đã được kiểm thử rõ ràng.

## 9. Ví dụ: phát hiện bucket bị mở public

Một bucket lưu báo cáo nội bộ được khai báo private trong IaC. Một người vận hành thay đổi policy qua console để cho phép public read nhằm chia sẻ tệp tạm thời. Hệ thống drift nhận event thay đổi policy, đọc lại effective policy và so sánh với desired state.

**Finding:** thuộc tính public access chuyển từ `disabled` sang `enabled`; tài sản chứa dữ liệu nội bộ; không có change request hoặc exception tương ứng. Mức ưu tiên tăng vì dữ liệu có thể truy cập từ bên ngoài.

**Phản hồi:** xác minh phạm vi dữ liệu và lịch sử truy cập, liên hệ owner, tắt public access theo quy trình khẩn cấp đã được phê duyệt, thu hồi URL hoặc credential chia sẻ nếu có, kiểm tra log truy cập và đánh giá liệu dữ liệu đã bị tải xuống. Sau đó kiểm tra lại effective policy, cập nhật ticket và rà soát quyền cho phép thay đổi bucket.

Ví dụ bản ghi drift:

```text
asset: internal-report-bucket
property: public_access
desired: disabled
observed: enabled
source: cloud-control-plane-event
change_actor: operator-account
change_record: not_found
data_classification: internal
risk: high
action: verify_access_logs_and_restore_private_policy
owner: storage-platform-team
```

Đây là bản ghi minh họa. Trong thực tế, cần xác minh policy kế thừa, public access block ở cấp cao hơn, signed URL, ACL và các đường truy cập khác trước khi kết luận bucket đã được bảo vệ.

## 10. Giảm false positive và bảo vệ dữ liệu giám sát

Drift monitor có thể báo sai khi API trả về thứ tự khác, trường mặc định bị ẩn, tài nguyên được tái tạo hoặc provider thay đổi cách biểu diễn. Để cải thiện chất lượng:

- Chuẩn hóa cấu trúc và giá trị trước khi so sánh nhưng giữ nguyên khác biệt có ý nghĩa bảo mật.
- Gắn finding với asset ID ổn định, account/project, region và môi trường.
- Xử lý tài nguyên ephemeral theo vòng đời và owner.
- Đối chiếu event với trạng thái hiện tại thay vì chỉ dựa vào event stream.
- Ghi rõ thuộc tính không quan sát được và giới hạn của nguồn dữ liệu.
- Dùng exception có phạm vi và thời hạn; không tạo allowlist vô thời hạn để làm giảm số cảnh báo.

Desired state, observed state và audit log có thể chứa thông tin nhạy cảm về topology, account, role và tên tài nguyên. Hạn chế quyền truy cập, mã hóa dữ liệu lưu trữ và truyền, bảo vệ log khỏi sửa đổi và tránh đưa secret vào alert hoặc ticket.

## 11. Kiểm thử hệ thống drift monitoring

Kiểm thử cả khả năng phát hiện, phân loại và phản hồi:

1. Thay một security group để mở cổng ngoài desired state; xác nhận event và drift finding được tạo.
2. Thêm quyền IAM ngoài policy; xác nhận evaluator phát hiện đúng principal, action và resource.
3. Tắt audit hoặc agent trên một workload; hệ thống phải cảnh báo mất telemetry, không coi việc thiếu dữ liệu là không có drift.
4. Thay cấu hình hợp lệ qua pipeline và cập nhật desired state; không tạo finding kéo dài sau khi trạng thái hội tụ.
5. Tạo thay đổi khẩn cấp có exception và thời hạn; xác nhận finding được gắn exception và xuất hiện lại khi hết hạn.
6. Tạo drift qua console ngoài pipeline; xác nhận event-driven hoặc periodic scan phát hiện.
7. Tạo tài nguyên ephemeral rồi xóa; xác nhận inventory và finding được đóng theo vòng đời, không để tài sản mồ côi.
8. Mô phỏng provider biểu diễn cùng giá trị theo hai dạng tương đương; kiểm tra chuẩn hóa không tạo cảnh báo sai.
9. Thử auto-remediation trong môi trường kiểm thử; xác nhận quyền, điều kiện, rollback và audit.
10. Kiểm tra quyền đọc dashboard và log; chỉ người được phép mới xem được chi tiết hạ tầng.

Theo dõi thời gian từ thay đổi đến phát hiện, thời gian từ phát hiện đến khắc phục, tỷ lệ drift có owner, số ngoại lệ quá hạn, false positive, số tài sản không có telemetry và số lần auto-remediation thất bại. Chỉ số cần phân tách theo mức rủi ro và loại tài sản.

## 12. Checklist configuration drift monitoring

- [ ] Desired state có nguồn chuẩn, phiên bản, owner và phạm vi rõ ràng.
- [ ] Observed state được thu thập từ API, control plane hoặc runtime phù hợp.
- [ ] Có cả phát hiện định kỳ và event-driven cho tài sản quan trọng.
- [ ] Bộ so sánh chuẩn hóa dữ liệu nhưng không bỏ qua khác biệt bảo mật.
- [ ] Finding ghi desired value, observed value, actor/source, thời điểm và bằng chứng.
- [ ] Drift được phân loại theo exposure, quyền, dữ liệu và attack path.
- [ ] Thay đổi hợp lệ được liên kết với change record hoặc exception có thời hạn.
- [ ] Mất telemetry hoặc agent bị tắt được phát hiện riêng.
- [ ] Auto-remediation có điều kiện, quyền, rollback và audit được kiểm thử.
- [ ] Finding được retest sau khắc phục và cập nhật nguồn desired state.
- [ ] Log và dashboard được bảo vệ khỏi truy cập hoặc sửa đổi trái phép.
- [ ] Có metric về detection latency, remediation time, false positive và exception quá hạn.

## Kết luận

Configuration drift monitoring so sánh trạng thái thực tế với trạng thái bảo mật mong muốn để phát hiện thay đổi ngoài dự kiến. Cần có nguồn chuẩn rõ ràng, dữ liệu runtime đáng tin cậy, so sánh có ngữ nghĩa, phân loại theo rủi ro và quy trình phản hồi gắn với change record. Giám sát liên tục cùng retest sau khắc phục giúp phát hiện sớm cấu hình làm mở rộng bề mặt tấn công.
