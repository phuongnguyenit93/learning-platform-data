# Tách quyền đề xuất thay đổi, phê duyệt và áp dụng

Một lần triển khai production thường bao gồm nhiều quyết định: chọn artifact, xác định môi trường, thay đổi tài nguyên, điều chỉnh lưu lượng và xử lý dữ liệu. Nếu một người hoặc một credential có thể tự đề xuất thay đổi, tự phê duyệt rồi tự áp dụng mà không có kiểm soát độc lập, một lỗi thao tác hoặc tài khoản bị xâm nhập có thể tác động trực tiếp đến hệ thống đang phục vụ người dùng.

**Separation of duties (SoD)** là nguyên tắc phân chia các quyền quan trọng giữa những vai trò hoặc danh tính khác nhau để không một chủ thể đơn lẻ có thể tự thực hiện toàn bộ chuỗi hành động nhạy cảm. Trong triển khai phần mềm, cần tách rõ quyền **đề xuất**, **phê duyệt** và **áp dụng** thay đổi. Việc tách quyền giúp giảm nguy cơ thay đổi trái phép, sai phạm ngoài ý muốn và khó khăn khi truy vết trách nhiệm.

## 1. Ba hành động cần được phân biệt

### Đề xuất thay đổi (propose)

Người hoặc hệ thống đề xuất tạo một yêu cầu triển khai, cập nhật manifest, chọn artifact, thay đổi cấu hình hoặc xác định phạm vi rollout. Họ cung cấp lý do, bằng chứng kiểm thử, tác động dự kiến và phương án phục hồi. Đề xuất tạo ra một thay đổi để xem xét; nó chưa cấp quyền đưa thay đổi vào production.

### Phê duyệt thay đổi (approve)

Người có thẩm quyền đánh giá nội dung đề xuất, bằng chứng và rủi ro, sau đó cho phép hoặc từ chối. Phê duyệt phải gắn với một nội dung cụ thể, chẳng hạn release ID, artifact digest, môi trường, scope và deployment plan revision. Một lời đồng ý chung chung cho “bản phát hành này” không đủ nếu artifact hoặc phạm vi có thể thay đổi sau đó.

### Áp dụng thay đổi (apply)

Một pipeline, deployment service hoặc GitOps controller thực hiện thay đổi đã được phê duyệt. Danh tính thực thi cần có quyền đúng phạm vi, kiểm tra approval và policy trước khi thao tác. Người đề xuất hoặc người phê duyệt không nên có cách âm thầm thay nội dung được áp dụng sau khi đã có quyết định.

```mermaid
flowchart LR
    A[Proposer creates change] --> B[Review evidence and plan]
    B --> C{Authorized approval?}
    C -- No --> D[Reject or revise proposal]
    D --> A
    C -- Yes --> E[Bind approval to plan revision]
    E --> F[Deployment identity verifies approval]
    F --> G[Apply approved change]
    G --> H[Record outcome and audit evidence]
```

Phân chia ba hành động không nhất thiết có nghĩa mỗi hành động luôn do một cá nhân riêng biệt thực hiện. Có thể dùng nhóm, hệ thống tự động và policy để đáp ứng mức kiểm soát phù hợp. Điều quan trọng là người hoặc danh tính có quyền tạo nội dung không thể tự cấp cho mình quyền phê duyệt và thực thi toàn bộ thay đổi production mà không có rào chắn độc lập.

## 2. Vai trò và trách nhiệm

Một mô hình triển khai có kiểm soát thường có các vai trò sau:

| Vai trò | Trách nhiệm | Quyền cần có | Quyền không nên mặc định có |
|---|---|---|---|
| Proposer / Release author | Tạo release request, chọn artifact và khai báo scope | Tạo branch, pull request hoặc deployment plan | Tự phê duyệt thay đổi production của mình |
| Reviewer | Kiểm tra diff, kiểm thử, tương thích, bảo mật và tác động | Đọc bằng chứng, yêu cầu sửa đổi, nhận xét | Sửa nội dung sau khi đã phê duyệt mà không tạo revision mới |
| Approver | Chấp nhận rủi ro và cho phép thay đổi theo policy | Phê duyệt đúng môi trường và phạm vi được giao | Tự động có quyền quản trị runtime hoặc secrets |
| Deployment identity | Áp dụng plan đã được phê duyệt | Quyền máy giới hạn theo service, namespace hoặc target | Quyền tương tác tùy ý với mọi môi trường |
| Operator / Incident responder | Theo dõi, xử lý lỗi và thực hiện quy trình khẩn cấp | Quan sát, chẩn đoán và quyền cứu hộ có kiểm soát | Dùng quyền khẩn cấp cho công việc thường ngày |
| Auditor | Kiểm tra bằng chứng và lịch sử thay đổi | Đọc audit log, approval và deployment record | Sửa hoặc xóa bằng chứng kiểm toán |

Một người có thể giữ nhiều vai trò trong môi trường ít rủi ro, nhưng production cần quy tắc độc lập rõ ràng. Ví dụ, người tạo pull request không được tự approve pull request đó; danh tính chạy deployment không được phép bỏ qua approval chỉ vì pipeline do chính người đó khởi chạy.

## 3. Luồng thay đổi có kiểm soát từ đề xuất đến áp dụng

Một luồng triển khai production có thể tổ chức thành các bước:

1. **Tạo release request:** ghi service, release ID, artifact digest, môi trường, target và lý do thay đổi.
2. **Tạo deployment plan:** render cấu hình, tính diff, xác định tài nguyên sẽ tạo/cập nhật/xóa, rollout strategy và migration liên quan.
3. **Chạy kiểm tra tự động:** xác minh artifact, chữ ký, test evidence, policy, schema, capacity, secrets reference và scope.
4. **Review độc lập:** reviewer kiểm tra thay đổi và các cảnh báo, yêu cầu điều chỉnh nếu thiếu bằng chứng.
5. **Phê duyệt:** approver có thẩm quyền xác nhận đúng plan revision và phạm vi production.
6. **Xác minh trước apply:** deployment system kiểm tra approval còn hiệu lực, plan không đổi, target đúng và policy vẫn đạt.
7. **Áp dụng:** deployment identity thực hiện các thao tác trong quyền được cấp.
8. **Xác minh sau apply:** theo dõi rollout, readiness, traffic, lỗi và chỉ số nghiệp vụ.
9. **Ghi nhận:** lưu kết quả, người đề xuất, người phê duyệt, identity thực thi và mọi hành động phục hồi.

Việc phân tách giúp người phê duyệt xem một kế hoạch có thể đánh giá được, còn hệ thống thực thi có thể kiểm tra quyết định đó trước khi thay đổi môi trường.

## 4. Phê duyệt phải gắn với nội dung bất biến

Một approval chỉ có ý nghĩa nếu biết chính xác nó cho phép áp dụng điều gì. Deployment plan nên bao gồm tối thiểu:

- Release ID và artifact URI cùng digest/checksum.
- Source commit, build run và bằng chứng test/scan/provenance.
- Environment ID, account/project, region, cluster và namespace.
- Service, resource selector, tenant hoặc phạm vi rollout.
- Diff của tài nguyên và cấu hình sẽ thay đổi.
- Secret reference và policy truy cập, không bao gồm giá trị bí mật.
- Migration dữ liệu, thay đổi API và tương thích phiên bản.
- Rollout strategy, traffic weight, batch size và timeout.
- Guardrail, tiêu chí dừng, rollback hoặc roll-forward plan.

Nên gắn approval với một plan revision hoặc hash của nội dung đã resolve. Nếu artifact digest, target, scope, cấu hình quan trọng hoặc rollout parameter thay đổi sau phê duyệt, plan cần được tạo revision mới và đánh giá lại theo policy.

Ví dụ, approver đồng ý triển khai `orders-api` digest A đến staging không có nghĩa digest A đã được duyệt cho production. Tương tự, approval cho 5% canary không tự động cho phép tăng lên 100% nếu policy yêu cầu một quyết định riêng.

## 5. Review độc lập và quy tắc không tự phê duyệt

Review cần kiểm tra cả tính đúng đắn kỹ thuật lẫn tác động vận hành. Tùy loại thay đổi, reviewer có thể xác minh:

- Artifact có đúng digest và đã qua các kiểm tra bắt buộc không?
- Diff có nằm trong scope được yêu cầu không?
- Có thay đổi quyền, network policy, secret access hoặc dữ liệu nhạy cảm không?
- Có migration hoặc API change làm ảnh hưởng phiên bản đang chạy không?
- Capacity, rollout strategy và health gate có đủ an toàn không?
- Có tiêu chí dừng và phương án phục hồi khả thi không?

Với production, nên áp dụng quy tắc **self-approval prohibited**: người tạo thay đổi không thể là người duy nhất phê duyệt thay đổi đó. Thay đổi rủi ro cao có thể cần hai approver độc lập hoặc một approver thuộc nhóm sở hữu dịch vụ cùng một approver thuộc nhóm vận hành/bảo mật.

Không nên đánh đồng số lượng approval với chất lượng review. Hai người cùng nhấn approve mà không xem diff hoặc evidence không tạo ra kiểm soát thực chất. Hệ thống nên yêu cầu review trên đúng revision, lưu danh tính, thời điểm và nội dung được duyệt.

## 6. Quyền của deployment identity

Áp dụng thay đổi nên được thực hiện bằng danh tính máy riêng, chẳng hạn service account, workload identity hoặc token ngắn hạn được cấp cho job. Danh tính này cần có quyền tối thiểu để hoàn thành đúng nhiệm vụ.

Một deployment identity tốt nên:

- Được gắn với một pipeline hoặc controller cụ thể.
- Có scope giới hạn theo environment, namespace, service hoặc loại tài nguyên.
- Chỉ được cấp quyền trong thời gian cần thiết nếu nền tảng hỗ trợ JIT access.
- Không dùng chung với tài khoản cá nhân hoặc tài khoản quản trị toàn hệ thống.
- Không được tự phê duyệt release hoặc sửa audit log.
- Có cơ chế xoay vòng/thu hồi credential và ghi nhận mọi lần sử dụng.

Pipeline phải xác minh approval trước khi sử dụng identity có quyền apply. Không nên cấp credential production cho job build/test hoặc cho phép một script tùy ý lấy credential chỉ vì nó chạy trong cùng CI system.

Nếu dùng GitOps, quyền merge cấu hình production và quyền reconcile của controller cũng cần được tách. Người tạo pull request không nên tự merge nếu policy yêu cầu reviewer độc lập; controller chỉ nên theo dõi nguồn và path được giao, với RBAC giới hạn tương ứng.

## 7. Least privilege và tách quyền theo môi trường

Mức quyền nên tăng theo độ nhạy cảm của môi trường:

| Môi trường | Kiểm soát thường áp dụng | Ví dụ quyền thực thi |
|---|---|---|
| Development | Tự động hóa rộng hơn trong sandbox, vẫn dùng identity riêng | Deploy vào namespace development |
| Test | CI tự triển khai sau test gate, dữ liệu được cách ly | Cập nhật tài nguyên test và chạy integration test |
| Staging | Có review release và kiểm tra gần production | Deploy service trong scope staging |
| Production | Approval độc lập, policy gate, audit và quyền ngắn hạn | Chỉ apply plan đã duyệt vào service/namespace cụ thể |

Không nên dùng một credential có quyền quản trị tất cả môi trường cho mọi job. Tách identity và target giúp giới hạn tác động khi runner, token hoặc repository bị xâm nhập.

Least privilege cũng cần áp dụng ở cấp thao tác. Một pipeline cập nhật image và replica count không nhất thiết cần quyền đọc secrets của mọi ứng dụng, tạo cluster role hoặc xóa namespace. Nếu một release cần thay đổi database hoặc IAM, nên có bước và quyền riêng phù hợp với phạm vi đó.

## 8. Policy gate trước khi cấp quyền apply

Policy gate tự động kiểm tra các điều kiện bắt buộc trước khi thay đổi môi trường. Nó giúp giảm phụ thuộc vào việc reviewer phải phát hiện mọi lỗi thủ công.

Các gate thường gặp:

- Artifact digest khớp release record và chữ ký/provenance hợp lệ.
- Kiểm thử, security scan và compatibility test đạt yêu cầu.
- Target và scope nằm trong allowlist của pipeline.
- Deployment plan được tạo từ revision đã review.
- Approval đúng vai trò, đúng môi trường và chưa hết hiệu lực.
- Người đề xuất không tự phê duyệt nếu policy cấm.
- Không có thay đổi sau approval làm mất hiệu lực plan.
- Capacity, rollout limit và change window đạt điều kiện.
- Migration, backup và phương án phục hồi đã khai báo nếu thay đổi dữ liệu.

Gate cần trả kết quả máy đọc được và ghi rõ lý do từ chối. Không nên có một tham số `skip_approval=true` mà bất kỳ người chạy pipeline nào cũng có thể bật. Ngoại lệ phải được kiểm soát bằng vai trò, thời hạn và audit trail riêng.

## 9. Approval có thời hạn và phải được kiểm tra lại

Một plan có thể thay đổi trạng thái sau khi được phê duyệt: artifact bị thu hồi, credential hết hạn, target drift, policy mới được áp dụng hoặc change window đã qua. Do đó, approval không nên được coi là quyền vĩnh viễn.

Trước khi apply, hệ thống cần xác minh:

- Approval vẫn còn trong thời hạn hiệu lực.
- Plan revision và hash trùng với nội dung đã được phê duyệt.
- Artifact vẫn tồn tại, được tin cậy và chưa bị thu hồi.
- Target và scope vẫn khớp deployment request.
- Các policy gate vẫn đạt ở thời điểm thực thi.
- Không có thay đổi rủi ro mới kể từ lúc review.

Nếu một điều kiện thay đổi, pipeline cần dừng, tạo plan mới hoặc yêu cầu phê duyệt lại. Điều này đặc biệt quan trọng khi approval được thực hiện trước một khoảng thời gian dài hoặc khi triển khai qua nhiều bước.

## 10. Tách quyền trong push deployment và GitOps

### Với push-based deployment

Người phát triển có thể tạo release request hoặc pull request; reviewer/approver kiểm tra và phê duyệt; pipeline runner dùng deployment identity để apply. Người khởi chạy pipeline không nhất thiết có quyền trực tiếp vào cluster. Pipeline phải xác minh approval trước khi lấy credential hoặc gọi API quản trị.

Runner nên tách theo môi trường hoặc nhận credential ngắn hạn theo target. Không để job build từ branch không tin cậy truy cập secret production. Các bước deploy production cần chỉ chạy từ nguồn, branch hoặc release đã được bảo vệ.

### Với pull-based GitOps

Proposer tạo pull request cập nhật desired state. Reviewer kiểm tra diff, artifact digest, target và policy. Approver có thẩm quyền merge hoặc phê duyệt theo quy tắc repository. GitOps controller theo dõi nhánh/path được bảo vệ và reconcile bằng identity riêng.

Quyền merge và quyền của controller là hai lớp khác nhau. Người có quyền merge có thể thay đổi desired state; controller có quyền áp dụng thay đổi đó trong cluster. Cần giới hạn cả hai, bảo vệ repository và kiểm soát phạm vi reconcile.

## 11. Emergency access và break-glass

Trong sự cố nghiêm trọng, quy trình approval thông thường có thể làm chậm việc khôi phục. Break-glass là cơ chế cấp quyền khẩn cấp có kiểm soát, chỉ dùng khi điều kiện vận hành yêu cầu.

Một quy trình break-glass nên có:

- Điều kiện kích hoạt rõ ràng, ví dụ ảnh hưởng lớn đến tính sẵn sàng hoặc an toàn dữ liệu.
- Danh tính khẩn cấp riêng, được bảo vệ mạnh và không dùng hằng ngày.
- Quyền giới hạn theo thời gian, scope và loại thao tác cần thiết.
- Ghi nhận lý do, incident ID, người yêu cầu và người xác nhận nếu tình huống cho phép.
- Audit log độc lập và cảnh báo ngay khi quyền được sử dụng.
- Thu hồi quyền sau khi sự cố được kiểm soát.
- Review sau sự cố và cập nhật desired state/deployment record để phản ánh thay đổi đã áp dụng.

Break-glass không nên trở thành cách bỏ qua approval cho release thường ngày. Nếu một nhóm thường xuyên phải dùng quyền khẩn cấp, đó là dấu hiệu quy trình hoặc quyền vận hành cần được thiết kế lại.

## 12. Audit trail và bằng chứng trách nhiệm

Để kiểm tra một lần triển khai, cần tái dựng được ai đề xuất, ai phê duyệt, identity nào áp dụng và hệ thống đã thay đổi những gì.

Deployment record nên lưu:

- Proposer, reviewer và approver cùng danh tính xác thực.
- Release ID, source commit, artifact digest và evidence reference.
- Plan revision/hash, environment ID, target ID và scope.
- Diff được review và thời điểm approval.
- Deployment identity, job/run ID và quyền được sử dụng.
- Thời điểm apply, kết quả từng bước và tài nguyên bị tác động.
- Readiness, smoke test, health gate và kết quả post-deployment.
- Các lần retry, rollback, roll-forward hoặc break-glass.

Audit log nên được bảo vệ khỏi sửa/xóa bởi chính identity triển khai. Có thể chuyển log sang kho tập trung hoặc hệ thống audit có quyền ghi bổ sung và quyền đọc độc lập. Không ghi token, password hay secret value vào log; chỉ lưu tham chiếu an toàn và metadata cần thiết.

## 13. Ví dụ: phát hành Orders API lên production

Giả sử nhóm phát triển hoàn tất `orders-api` phiên bản `4.2.0`. CI đã build image, chạy test và scan, rồi publish artifact với digest bất biến. Release author tạo yêu cầu triển khai production, nêu digest, commit, migration, rollout strategy và phạm vi service.

Pipeline render deployment plan, xác minh target production, tính diff và kiểm tra capacity. Kết quả được đính kèm vào pull request hoặc release request. Một reviewer độc lập kiểm tra API compatibility, schema migration, security scan, routing và phương án phục hồi. Approver production xem đúng plan revision và chấp nhận change theo policy.

Khi pipeline bắt đầu apply, deployment service kiểm tra approval còn hiệu lực, plan hash không đổi và target vẫn chính xác. Nó cấp token ngắn hạn cho deployment identity chỉ có quyền cập nhật `orders-api` trong namespace production. Identity áp dụng manifest, theo dõi rollout và chạy smoke test. Sau khi readiness và guardrail đạt, pipeline ghi release record với người đề xuất, người phê duyệt, identity thực thi và kết quả.

Nếu digest thay đổi sau approval, pipeline dừng và yêu cầu plan mới. Nếu rollout thất bại, operator có thể dừng mở rộng và kích hoạt quy trình rollback đã chuẩn bị. Nếu sự cố buộc phải thay đổi khẩn cấp, break-glass được ghi nhận với incident ID, quyền được thu hồi sau xử lý và thay đổi được cập nhật lại vào nguồn trạng thái mong muốn.

## 14. Các lỗi thường gặp khi tách quyền

**Một người vừa tạo vừa tự phê duyệt:** review không độc lập. Áp dụng quy tắc self-approval prohibited cho thay đổi production.

**Approval không gắn với plan:** artifact hoặc scope có thể đổi sau khi duyệt. Gắn approval với digest, target và plan revision/hash.

**Người phê duyệt có quyền apply rộng:** thao tác có thể bị thực hiện ngoài pipeline được kiểm soát. Tách quyền approve khỏi deployment identity.

**Runner dùng credential quản trị chung:** một job bị xâm nhập có thể tác động nhiều môi trường. Dùng identity riêng, scope hẹp và token ngắn hạn.

**Job build không tin cậy có secret production:** mã từ nhánh hoặc pull request không tin cậy có thể lấy credential. Chỉ cấp secret ở stage và nguồn đã bảo vệ.

**Controller GitOps có quyền cluster-wide không cần thiết:** lỗi manifest có thể ảnh hưởng toàn cluster. Giới hạn RBAC và scope reconcile.

**Approval cũ vẫn được dùng sau khi policy thay đổi:** plan không còn đáp ứng điều kiện hiện tại. Kiểm tra lại gate ngay trước apply.

**Break-glass không thu hồi:** quyền khẩn cấp trở thành đường truy cập thường trực. Đặt thời hạn, cảnh báo và kiểm tra sau sự cố.

**Audit log do deployment identity có thể xóa:** bằng chứng trách nhiệm không đáng tin cậy. Tách quyền ghi log và quyền quản trị log.

## 15. Checklist thiết kế separation of duties

Trước khi bật triển khai production, hãy xác nhận:

- Đã phân biệt quyền đề xuất, review, phê duyệt và áp dụng.
- Người tạo thay đổi không thể tự phê duyệt thay đổi production của mình khi policy yêu cầu độc lập.
- Approval gắn với artifact digest, target, scope và plan revision/hash.
- Thay đổi nội dung sau approval buộc tạo revision mới hoặc phê duyệt lại.
- Deployment identity là danh tính máy riêng, quyền tối thiểu và có thể thu hồi.
- Runner/controller không có quyền vượt scope của service hoặc môi trường được giao.
- Job build/test không tin cậy không truy cập secrets production.
- Policy gate xác minh artifact, test evidence, target, approval và rollout limits trước apply.
- Approval có thời hạn và được kiểm tra lại ngay trước thực thi.
- Push runner và GitOps controller có ranh giới quyền rõ ràng.
- Break-glass có điều kiện, thời hạn, audit và review sau sự cố.
- Audit trail ghi đầy đủ proposer, approver, deployment identity, plan và kết quả.
- Audit evidence được bảo vệ khỏi sửa/xóa bởi identity triển khai.
- Quy trình rollback và emergency change được diễn tập phù hợp với mức rủi ro.

Tách quyền đề xuất, phê duyệt và áp dụng giúp một thay đổi production phải đi qua các bước có trách nhiệm và có bằng chứng. Khi approval gắn với plan bất biến, deployment identity có quyền tối thiểu và audit trail độc lập, tổ chức có thể tự động hóa phát hành mà vẫn kiểm soát được ai cho phép thay đổi nào, ai thực thi và hệ thống đã chịu tác động ra sao.
