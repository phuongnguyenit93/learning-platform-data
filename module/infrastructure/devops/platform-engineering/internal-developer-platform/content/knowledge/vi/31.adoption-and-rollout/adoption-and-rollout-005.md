# Chuẩn bị tài liệu, ví dụ và hỗ trợ tiếp nhận người dùng mới

## Người dùng chỉ áp dụng được nền tảng khi họ biết bắt đầu và tự hoàn thành công việc

Internal Developer Platform (IDP) cung cấp service catalog, project template, golden path, self-service API, môi trường phát triển, quy trình cấp tài nguyên, policy và công cụ quan sát. Tuy nhiên, có capability không đồng nghĩa developer biết cách dùng hoặc hiểu khi nào nên dùng. Nếu tài liệu khó tìm, ví dụ không chạy được, hướng dẫn bỏ qua bước quan trọng hoặc không có nơi nhận hỗ trợ, người dùng sẽ quay lại cách làm cũ, tự tạo workaround hoặc phụ thuộc vào một vài chuyên gia Platform.

Chuẩn bị tài liệu, ví dụ và hỗ trợ tiếp nhận người dùng mới là một phần của rollout sản phẩm IDP. Mục tiêu là giúp từng nhóm người dùng hiểu giá trị của nền tảng, chọn đúng lộ trình, hoàn thành tác vụ đầu tiên, xử lý lỗi thường gặp và biết nơi cần liên hệ khi gặp trường hợp ngoài tài liệu.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, onboarding không chỉ là một buổi giới thiệu Portal. Developer cần có thể đi từ nhu cầu cụ thể tới kết quả: tìm service phù hợp, tạo repository, khởi tạo service từ template, cấp tài nguyên, triển khai qua pipeline chuẩn, quan sát ứng dụng và biết cách yêu cầu hỗ trợ. Tech lead và service owner cần hiểu ownership, policy, versioning và trách nhiệm vận hành. Platform operator cần có runbook, quy trình hỗ trợ và cách xử lý exception.

Một kế hoạch tiếp nhận tốt cần trả lời:

- Ai là người dùng mới và họ đang cố hoàn thành công việc nào?
- Tài liệu nào giúp họ chọn đúng capability và bắt đầu nhanh?
- Ví dụ có thể chạy được trong môi trường an toàn hay chỉ là đoạn code minh họa?
- Người dùng cần chuẩn bị quyền, công cụ và kiến thức gì trước khi làm?
- Họ sẽ nhận được phản hồi ở đâu nếu gặp lỗi?
- Tài liệu và ví dụ được cập nhật thế nào khi template, API hoặc policy thay đổi?
- Làm thế nào biết onboarding đã thành công ngoài việc người dùng đã tham dự buổi hướng dẫn?

Tài liệu và hỗ trợ cần được thiết kế quanh công việc của developer. Người mới không nên phải biết cấu trúc nội bộ của Platform trước khi tìm được cách tạo service đầu tiên.

## Xác định người dùng và hành trình onboarding

### Phân loại persona theo công việc

Một IDP có nhiều nhóm người dùng với nhu cầu khác nhau:

| Persona | Công việc thường làm | Điều họ cần khi tiếp nhận |
|---|---|---|
| Application developer | Tạo service, chạy local, triển khai và debug | Quickstart, template, ví dụ API, hướng dẫn môi trường |
| Tech lead/service owner | Chọn kiến trúc, quản lý ownership và release | Golden path, policy, SLO, dependency và vận hành |
| Platform engineer | Xây và hỗ trợ capability | API reference, architecture, runbook, troubleshooting |
| SRE/operations | Theo dõi reliability và xử lý incident | Alert guide, dashboard, escalation và recovery procedure |
| Security/approver | Đánh giá quyền và policy | Access model, policy explanation, approval workflow |
| Engineering manager/product owner | Quản lý adoption, delivery và chi phí | Onboarding progress, capability overview, impact metrics |

Không nên viết một tài liệu duy nhất cho tất cả persona. Developer cần hoàn thành tác vụ; operator cần biết cách khôi phục; manager cần hiểu trách nhiệm và kết quả. Có thể dùng chung một nguồn thông tin nhưng tạo các lối đọc khác nhau.

### Bắt đầu từ task, không bắt đầu từ sơ đồ tổ chức

Người dùng thường tìm câu trả lời qua một nhu cầu:

- Tôi cần tạo service mới bằng cách nào?
- Tôi cần database hoặc queue cho service hiện có ở đâu?
- Làm sao chạy ứng dụng local?
- Làm sao triển khai lên staging?
- Tôi xem log, metric và trace ở đâu?
- Request của tôi đang chờ ai hoặc bị policy nào chặn?
- Tôi cần làm gì để service được đưa vào production?

Thông tin cần được tổ chức theo các task này. Sơ đồ component và kiến trúc tổng thể vẫn cần thiết, nhưng nên xuất hiện khi giúp người đọc hiểu quan hệ giữa các bước hoặc điều tra vấn đề.

### Xây dựng hành trình từ lần đầu tới vận hành độc lập

Một onboarding journey có thể chia thành các mốc:

1. **Discover:** tìm thấy Portal, catalog và capability phù hợp.
2. **Access:** đăng nhập, tham gia tenant/team và có quyền cần thiết.
3. **First success:** tạo project hoặc workspace đầu tiên và chạy được ứng dụng.
4. **Delivery:** build, test và triển khai qua pipeline.
5. **Operate:** xem telemetry, quản lý config và xử lý lỗi cơ bản.
6. **Own:** hiểu trách nhiệm service owner, policy, SLO và support path.
7. **Improve:** biết cách phản hồi, đề xuất cải tiến hoặc đóng góp template.

Mỗi mốc nên có điều kiện hoàn tất rõ. Ví dụ, first success không chỉ là tạo repository; người dùng phải chạy được ứng dụng mẫu hoặc hoàn tất deployment thử nghiệm.

### Phân biệt onboarding cá nhân và onboarding service

Onboarding developer là giúp một người có quyền, công cụ và kiến thức để sử dụng nền tảng. Onboarding service là đưa một workload vào catalog, chuẩn hóa metadata, kết nối pipeline, policy, runtime và observability.

Hai quy trình liên quan nhưng không giống nhau:

- Một developer mới có thể tham gia một service đã được onboard.
- Một service mới có thể do team hiện tại tạo mà không có developer mới.
- Một service legacy có thể cần migration vào IDP dù team đã quen Portal.

Tài liệu cần chỉ rõ người đọc đang làm quy trình nào và các bước phụ thuộc ra sao.

## Thiết kế hệ thống tài liệu dễ tìm và dễ sử dụng

### Information architecture theo nhiệm vụ

Một cấu trúc tài liệu tham khảo:

| Khu vực | Nội dung | Câu hỏi được giải quyết |
|---|---|---|
| Start here | Tổng quan, quyền truy cập, quickstart | Tôi bắt đầu từ đâu? |
| Build a service | Template, repository, local development | Tạo service mới thế nào? |
| Provision resources | Database, storage, queue, identity | Yêu cầu tài nguyên ở đâu? |
| Deliver software | CI/CD, environment, release, rollback | Đưa thay đổi lên môi trường thế nào? |
| Operate a service | Logs, metrics, traces, SLO, incident | Theo dõi và vận hành ra sao? |
| Platform concepts | Catalog, tenant, policy, resource model | Các khái niệm nền tảng có nghĩa gì? |
| Reference | API, CLI, schema, configuration | Tham số và contract chính xác là gì? |
| Troubleshooting | Lỗi thường gặp, status, escalation | Khi gặp lỗi tôi xử lý thế nào? |
| Support and contribution | Kênh hỗ trợ, feedback, template contribution | Tôi cần trợ giúp hoặc đóng góp ở đâu? |

Tổ chức theo task giúp người mới tìm được hướng dẫn mà không cần hiểu tên team nội bộ. Navigation có thể hỗ trợ cả persona, nhưng tránh tạo quá nhiều bản sao của cùng một hướng dẫn.

### Dùng trang bắt đầu làm điểm điều hướng

Trang Start here nên trả lời ngắn gọn:

- IDP giải quyết công việc nào.
- Ai nên sử dụng.
- Điều kiện truy cập.
- Ba đến năm tác vụ phổ biến và liên kết trực tiếp.
- Quickstart được khuyến nghị.
- Kênh hỗ trợ và trạng thái dịch vụ.
- Cách báo lỗi tài liệu.

Không nên biến trang này thành tài liệu kiến trúc dài. Vai trò của nó là giúp người đọc chọn đường đi tiếp theo.

### Phân biệt tutorial, how-to, explanation và reference

Bốn dạng nội dung phục vụ mục đích khác nhau:

- **Tutorial:** hướng dẫn người học hoàn thành một bài tập từ đầu tới cuối.
- **How-to guide:** chỉ cách thực hiện một tác vụ cụ thể khi người dùng đã có bối cảnh.
- **Explanation:** giải thích khái niệm, lý do và trade-off.
- **Reference:** mô tả chính xác API, CLI, schema, config và giá trị hợp lệ.

Ví dụ, “Tạo service đầu tiên bằng Node.js template” là tutorial. “Thêm database vào service hiện có” là how-to. “Vì sao Platform yêu cầu owner và environment metadata” là explanation. “Các trường trong provisioning API” là reference.

Nếu một trang cố gắng vừa dạy người mới, vừa liệt kê toàn bộ tham số, vừa giải thích kiến trúc và hướng dẫn xử lý mọi lỗi, người đọc khó tìm được phần họ cần. Nên liên kết các dạng tài liệu thay vì nhồi tất cả vào một trang.

### Viết tiêu đề theo kết quả

Tiêu đề nên nói rõ người đọc sẽ làm được gì:

- “Tạo service Node.js đầu tiên”.
- “Cấp PostgreSQL cho service hiện có”.
- “Triển khai lên staging bằng golden path”.
- “Tìm log và trace của một deployment”.
- “Xử lý provisioning request bị policy từ chối”.

Tiêu đề chung như “Platform Guide”, “Advanced Concepts” hoặc “Operations” ít giúp người dùng tìm kiếm. Có thể dùng nhóm chủ đề làm navigation nhưng tên bài cần phản ánh task.

### Mỗi trang cần có metadata vận hành

Tài liệu nên có:

- Owner chịu trách nhiệm nội dung.
- Persona và task mục tiêu.
- Capability hoặc template version liên quan.
- Last reviewed hoặc generated date.
- Prerequisites.
- Expected result.
- Link tới reference và support.
- Trạng thái: current, deprecated hoặc archived.

Owner và version giúp xác định ai cần cập nhật khi API hoặc template thay đổi. Ngày cập nhật không tự chứng minh nội dung còn đúng; cần quy trình review và kiểm tra.

## Viết quickstart giúp người dùng đạt kết quả đầu tiên

### Quickstart cần ngắn và có kết quả kiểm chứng

Quickstart nên đưa người dùng tới một kết quả nhỏ trong thời gian hợp lý. Với IDP, kết quả có thể là tạo repository từ template, chạy local và deploy vào development environment.

Một quickstart nên có:

1. Mục tiêu và thời gian dự kiến.
2. Điều kiện tiên quyết và quyền cần có.
3. Công cụ và phiên bản được hỗ trợ.
4. Lệnh hoặc thao tác theo thứ tự.
5. Kết quả mong đợi sau mỗi bước quan trọng.
6. Cách kiểm tra thành công.
7. Cách dọn tài nguyên thử nghiệm.
8. Liên kết tới bước tiếp theo và troubleshooting.

Thời gian dự kiến cần phản ánh điều kiện thực tế, gồm cả access approval và provisioning wait. Nếu người dùng phải chờ quyền vài giờ, không nên quảng cáo quickstart hoàn thành trong năm phút mà không nói rõ prerequisite.

### Ví dụ quickstart: tạo service đầu tiên

Một luồng minh họa:

~~~text
1. Sign in to Developer Portal.
2. Select Create Service.
3. Choose the Node.js Golden Path.
4. Enter service name, owner team and environment.
5. Generate the repository.
6. Clone the repository and install dependencies.
7. Run the application locally.
8. Push a change and open a pull request.
9. Verify CI checks and preview deployment.
10. Confirm logs and health status in the Portal.
~~~

Tên capability và lệnh thực tế phải khớp với phiên bản IDP đang triển khai. Ví dụ này chỉ mô tả cấu trúc quickstart; trước khi công bố cần chạy thử bằng tài khoản developer mới với quyền mặc định.

### Nêu rõ prerequisites

Prerequisites thường gồm:

- Membership trong tenant hoặc team.
- Quyền tạo repository hoặc sử dụng source control.
- CLI/runtime version.
- Network/VPN hoặc certificate nếu tổ chức yêu cầu.
- Quyền truy cập artifact registry.
- Secret hoặc credential được cấp qua cơ chế chính thức.
- Budget/quota đủ cho resource thử nghiệm.

Không yêu cầu người dùng dán token vào terminal history, chat hoặc file cấu hình không an toàn. Nếu cần credential, hướng dẫn dùng SSO, workload identity hoặc secret manager.

### Kiểm tra từng bước

Mỗi bước quan trọng nên có expected output. Ví dụ:

~~~text
$ platform service status orders-api
Service: orders-api
Catalog: registered
Owner: team-orders
Environment: development
Pipeline: ready
~~~

Output trên chỉ minh họa. Trong tài liệu thực tế, cần lấy từ CLI/API hiện hành và giải thích trường nào là nguồn authoritative. Nếu kết quả không khớp, liên kết tới troubleshooting tương ứng.

### Dọn tài nguyên sau tutorial

Tutorial có thể tạo repository, namespace, database hoặc preview resource. Cần nêu rõ:

- Resource nào tồn tại sau khi hoàn thành.
- Resource nào được tạo tạm.
- Cách cleanup an toàn.
- Có dữ liệu nào cần giữ lại không.
- Có chi phí phát sinh trong thời gian sử dụng không.

Không nên đưa lệnh xóa tổng quát như xóa toàn bộ namespace hoặc cloud project nếu tutorial chỉ tạo một resource cụ thể. Cleanup cần dùng resource ID hoặc operation ID đã được tạo trong tutorial.

## Xây dựng ví dụ và sample project có thể chạy

### Ví dụ phải kiểm chứng được

Một ví dụ có giá trị khi người dùng có thể chạy, quan sát kết quả và hiểu cách áp dụng vào service thật. Đoạn YAML hoặc code không chạy được chỉ là minh họa, không nên được đặt tên là runnable sample.

Mỗi sample nên có:

- Mục tiêu và use case.
- Runtime/framework version.
- Cấu trúc thư mục.
- Dependency và license.
- Cách chạy local.
- Cách test.
- Cách tạo resource qua IDP.
- Cách deploy và rollback.
- Expected output.
- Known limitations.
- Owner và version tương thích.

### Chọn ví dụ nhỏ nhưng đại diện

Sample project đầu tiên nên ít dependency và không cần quyền production. Ví dụ một HTTP service có health endpoint, unit test, container build, deployment development và telemetry cơ bản.

Sau đó có thể có ví dụ nâng cao:

- Service dùng PostgreSQL.
- Worker tiêu thụ message queue.
- Service có secret reference.
- Service phát metrics và trace.
- Preview environment theo pull request.
- Multi-service application với dependency trong catalog.

Không nên đưa quá nhiều công nghệ vào sample đầu tiên. Người mới cần hiểu đường đi chuẩn trước khi khám phá mọi tùy chọn.

### Ví dụ cần thể hiện policy và failure path

Một sample tốt không chỉ minh họa happy path. Có thể bổ sung:

- Request bị từ chối vì thiếu owner.
- Resource request vượt quota.
- Pipeline fail do test.
- Secret reference không hợp lệ.
- Deployment không đạt health check.
- Rollback về artifact digest trước.

Giải thích cách đọc error và bước khắc phục. Không đưa ví dụ bypass policy hoặc hard-code credential để làm tutorial dễ chạy hơn.

### Sample repository và version compatibility

Sample repository cần có version/tag tương ứng với template, CLI và API. README phải ghi:

- IDP/API version được hỗ trợ.
- Template version.
- Runtime version.
- Ngày kiểm tra gần nhất.
- Cách chạy test và validation.
- Cách báo lỗi.

Khi template mới thay đổi contract, sample cũ có thể vẫn hữu ích cho người đang dùng phiên bản trước. Cần đánh dấu deprecated và cung cấp đường nâng cấp thay vì âm thầm thay đổi nội dung cũ.

### Kiểm tra ví dụ tự động

Có thể kiểm tra sample trong CI:

- Build project.
- Chạy unit/integration test.
- Validate YAML/JSON/schema.
- Chạy lint và security scan.
- Kiểm tra link tài liệu.
- Thực hiện dry-run provisioning nếu môi trường cho phép.
- Kiểm tra sample tương thích với template/API version.

Test không thể chứng minh toàn bộ hướng dẫn rõ ràng với người mới. Vẫn cần người dùng thử từ trạng thái máy sạch hoặc account mới để tìm bước bị bỏ sót.

## Tài liệu cho các giai đoạn sử dụng IDP

### Khám phá và chọn golden path

Người dùng cần biết:

- Loại service nào phù hợp với từng template.
- Template hỗ trợ runtime, framework và deployment model nào.
- Những policy mặc định được áp dụng.
- Những tùy chọn nào có thể cấu hình.
- Khi nào cần request exception.
- Owner của golden path và cách gửi feedback.

Một bảng so sánh ngắn giữa các lựa chọn có thể giúp developer chọn đúng template. Cần tránh liệt kê mọi biến cấu hình trước khi người dùng hiểu loại workload.

### Phát triển local

Hướng dẫn local development nên mô tả:

- Cài đặt runtime và dependency.
- Dùng local config hoặc development profile.
- Khởi động dependency giả lập hoặc container.
- Chạy test và lint.
- Debug và đọc log.
- Cách xử lý secret trong môi trường local.
- Khác biệt giữa local và runtime production.

Nếu có Dev Container, local development environment hoặc remote workspace, cần nêu yêu cầu máy, network và cách cleanup.

### Provisioning tài nguyên

How-to cho database, queue, storage hoặc cache nên chỉ rõ:

- Chọn service và environment.
- Resource profile và giới hạn.
- Ownership và cost metadata.
- Quota và approval nếu có.
- Thời gian dự kiến.
- Cách theo dõi operation.
- Cách lấy endpoint/secret reference an toàn.
- Cách backup, rotate credential và decommission.

Không đưa secret thực hoặc endpoint nội bộ nhạy cảm vào sample. Dùng placeholder rõ nghĩa và hướng dẫn lấy giá trị qua cơ chế được phê duyệt.

### Build, deploy và release

Tài liệu delivery cần giải thích:

- Pipeline stage và điều kiện pass.
- Artifact identity/digest.
- Environment promotion.
- Approval và policy gate.
- Progressive delivery nếu có.
- Health verification.
- Rollback và recovery.
- Cách tìm deployment history.

Người dùng cần hiểu trạng thái “request accepted”, “deployment started” và “deployment verified” khác nhau. Không nên hướng dẫn coi pipeline trigger thành công là ứng dụng đã sẵn sàng.

### Operate và troubleshoot

Tài liệu vận hành cần bao gồm:

- Dashboard và SLI/SLO.
- Log, metric, trace và correlation ID.
- Alert severity và người nhận.
- Runbook cho lỗi phổ biến.
- Quy trình incident và escalation.
- Backup/restore và data retention.
- Access review và ownership.
- Cách liên hệ Platform khi lỗi thuộc shared service.

Runbook dành cho operator cần đủ chi tiết để xử lý sự cố. Tài liệu developer nên tập trung vào bước tự chẩn đoán an toàn và dấu hiệu cần escalation.

## Thiết kế support model cho người dùng mới

### Nhiều lớp hỗ trợ

Một mô hình hỗ trợ có thể gồm:

| Lớp | Kênh | Phạm vi |
|---|---|---|
| Self-service | Docs, FAQ, CLI help, status page | Câu hỏi phổ biến và thao tác chuẩn |
| Community support | Chat/forum nội bộ, Q&A | Chia sẻ kinh nghiệm và câu hỏi không khẩn cấp |
| Office hours | Buổi hỏi đáp định kỳ | Onboarding, kiến trúc và hướng dẫn task |
| Platform support | Ticket hoặc service desk | Lỗi capability, quyền và provisioning |
| Incident response | On-call/escalation | Sự cố ảnh hưởng dịch vụ hoặc production |
| Specialist escalation | Security, Network, Identity, Database | Vấn đề cần chuyên môn hoặc quyền đặc biệt |

Mỗi kênh cần có phạm vi, thời gian phản hồi kỳ vọng, owner và cách chuyển cấp. Không nên để mọi câu hỏi đổ vào một chat room mà không có triage.

### Support intake cần đủ thông tin để tái hiện

Khi tạo support request, nên thu thập:

- Người yêu cầu và team/tenant.
- Service và environment.
- Task đang thực hiện.
- Operation/request ID.
- Thời điểm và timezone.
- Lỗi hiển thị và bước tái hiện.
- Kết quả mong đợi.
- Những bước đã thử.
- Mức độ ảnh hưởng.

Không yêu cầu gửi password, access token, private key hoặc raw secret. Nếu cần log, hướng dẫn mask dữ liệu nhạy cảm trước khi đính kèm.

### Phân loại support request

Có thể phân loại:

- How-to/documentation gap.
- Access/identity.
- Provisioning failure.
- Template/golden path issue.
- CI/CD/deployment issue.
- Runtime/observability issue.
- Policy/approval.
- Feature request.
- Incident.

Phân loại giúp xác định owner và phát hiện nhóm câu hỏi lặp lại. Nếu nhiều người hỏi cùng một thao tác, có thể tài liệu khó tìm hoặc UX chưa rõ; không nên chỉ tăng số người trả lời support.

### Office hours có mục tiêu

Office hours phù hợp với câu hỏi cần trao đổi trực tiếp, onboarding service mới, chọn golden path hoặc giải thích policy. Nên:

- Công bố chủ đề và người hỗ trợ trước.
- Cho phép gửi câu hỏi hoặc ví dụ trước buổi.
- Dành thời gian cho demo task thực tế.
- Ghi lại câu trả lời có thể tái sử dụng.
- Chuyển vấn đề cần điều tra thành ticket có owner.
- Theo dõi các câu hỏi lặp lại để cập nhật docs.

Không nên biến office hours thành nơi duy nhất để nhận hỗ trợ. Người không tham dự cần có tài liệu và kênh asynchronous.

### Hỗ trợ theo mức độ khẩn cấp

Support thông thường có thể xử lý theo giờ làm việc. Sự cố production cần dùng incident/on-call process. Tài liệu phải chỉ rõ:

- Điều kiện nào được xem là incident.
- Kênh báo động khẩn cấp.
- Thông tin cần cung cấp.
- Ai có quyền yêu cầu thao tác production.
- Thời gian phản hồi theo severity.

Không nên dùng kênh incident cho câu hỏi how-to hoặc yêu cầu feature thông thường; điều này làm giảm khả năng phản ứng với sự cố thật.

## Tạo chương trình onboarding có hướng dẫn

### Checklist cho developer mới

Một checklist có thể gồm:

- [ ] Có tài khoản và membership trong team/tenant.
- [ ] Truy cập được Developer Portal và service catalog.
- [ ] Cài CLI/runtime hoặc mở development environment được hỗ trợ.
- [ ] Hoàn thành quickstart và chạy service mẫu.
- [ ] Tạo hoặc truy cập repository đúng quyền.
- [ ] Chạy test và build thành công.
- [ ] Tạo preview hoặc development deployment.
- [ ] Xem được log, metric và deployment status.
- [ ] Biết cách yêu cầu tài nguyên và theo dõi operation.
- [ ] Biết support channel, incident path và owner của service.

Checklist cần phản ánh điều kiện của tổ chức. Không đánh dấu hoàn tất chỉ vì người dùng đã đọc trang hoặc tham dự buổi đào tạo; cần có kết quả task.

### Onboarding cho service owner

Service owner cần thêm:

- Đăng ký service và ownership metadata.
- Khai báo dependency và environment.
- Chọn template/golden path phù hợp.
- Xác nhận policy và resource profile.
- Thiết lập pipeline và artifact provenance.
- Cấu hình observability và SLO.
- Kiểm tra access, secret và approval.
- Hoàn thiện runbook và support contact.
- Xác nhận decommission/lifecycle process.

Service onboarding có thể cần review trước khi production. Tài liệu cần nêu rõ tiêu chí và cách xử lý exception.

### Learning path theo vai trò

Không phải mọi developer cần học toàn bộ IDP. Có thể xây learning path:

- Application developer: quickstart, local dev, template, provisioning, deploy, observability.
- Tech lead: architecture, ownership, golden path, policy, SLO và release.
- Service owner: catalog, lifecycle, cost, access review và incident.
- Platform contributor: API, schema, template authoring, testing và release process.
- Operator: runbook, alert, recovery, quota và escalation.

Learning path nên kết thúc bằng một tác vụ hoặc artifact có thể kiểm tra, ví dụ một service mẫu đã triển khai lên development và có owner/telemetry hợp lệ.

### Buddy và champion network

Một số tổ chức có thể chọn platform champion ở từng team để hỗ trợ onboarding và thu thập feedback. Champion không thay thế owner của Platform hoặc support team.

Vai trò phù hợp:

- Hướng dẫn đồng nghiệp dùng golden path.
- Chia sẻ feedback về tài liệu và UX.
- Thử nghiệm capability mới trong cohort nhỏ.
- Phát hiện trường hợp template không phù hợp.
- Giúp Platform hiểu nhu cầu domain.

Không nên để champion trở thành điểm phụ thuộc duy nhất. Tài liệu, support channel và ownership chính thức vẫn phải tồn tại.

## Dùng docs-as-code và kiểm soát vòng đời tài liệu

### Tài liệu cần đi cùng sản phẩm

Khi API, template hoặc policy thay đổi, tài liệu liên quan cần được cập nhật trong cùng quy trình thay đổi. Có thể dùng docs-as-code:

- Lưu Markdown/MDX trong repository có version control.
- Review nội dung qua pull request.
- Kiểm tra link, code block và schema trong CI.
- Gắn tài liệu với version template/API.
- Publish theo release.
- Lưu lịch sử và người phê duyệt.

Docs-as-code tạo traceability giữa thay đổi sản phẩm và thay đổi hướng dẫn. Tuy nhiên, nó không tự bảo đảm tài liệu dễ hiểu; cần người dùng thử và review nội dung.

### Documentation ownership

Mỗi khu vực tài liệu cần có owner. Ví dụ:

- Platform product owner: navigation, overview và capability lifecycle.
- Template owner: quickstart, sample repository và compatibility.
- API owner: reference và contract.
- SRE/operations owner: runbook và incident procedure.
- Security owner: access, secret và policy guidance.
- Support lead: FAQ, triage và support channel.

Owner cần review khi có thay đổi contract, không chỉ theo lịch cố định. Có thể đặt review định kỳ cho tài liệu ít thay đổi và kiểm tra tự động cho phần sinh từ schema/API.

### Version hóa tài liệu

Nếu template v2 và v3 có quy trình khác nhau, người dùng cần xem đúng hướng dẫn cho version họ đang dùng. Có thể:

- Hiển thị version selector.
- Đưa version vào URL hoặc metadata.
- Gắn quickstart với template/API version.
- Đánh dấu phiên bản deprecated và ngày ngừng hỗ trợ.
- Cung cấp migration guide.
- Giữ tài liệu archive cho hệ thống chưa nâng cấp.

Không nên xóa tài liệu cũ ngay khi release mới nếu vẫn còn service chạy phiên bản trước. Ngược lại, cần làm rõ tài liệu nào được khuyến nghị cho người dùng mới.

### Phát hiện tài liệu lỗi thời

Các tín hiệu:

- API/CLI command trong docs không còn tồn tại.
- Link hỏng hoặc trang redirect sai.
- Sample không build được.
- Template version trong hướng dẫn đã hết hỗ trợ.
- Support ticket lặp lại quanh cùng bước.
- Developer bỏ cuộc ở một stage.
- Owner chưa review trong thời gian quy định.

Có thể tự động tạo issue khi CI phát hiện link/code/schema lỗi. Nội dung về policy hoặc security cần review bởi owner có thẩm quyền trước khi thay đổi.

## Thu thập feedback và cải thiện nội dung

### Feedback tại đúng thời điểm

Đặt feedback link gần task hoặc bước dễ gặp lỗi:

- Trang có giải quyết được công việc không?
- Bước nào không rõ hoặc không còn đúng?
- Bạn dùng template/CLI/API version nào?
- Kết quả thực tế khác expected output ở đâu?
- Bạn phải nhờ ai hỗ trợ?

Một nút “Helpful?” có thể phát hiện trang có vấn đề nhưng không đủ để biết nguyên nhân. Cần có trường mô tả và liên kết tới support request khi người dùng đồng ý.

### Phân tích search và navigation

Search query không có kết quả, truy vấn lặp lại hoặc trang bị mở rồi thoát nhanh có thể cho thấy information architecture chưa phù hợp. Cần xem xét privacy và tránh suy diễn ý định từ một lần truy cập.

Các tín hiệu:

- Search terms không có result.
- Người dùng tìm nhiều cách viết cho cùng một task.
- Trang được mở từ search nhưng người dùng tiếp tục tạo support ticket.
- Navigation path dài trước khi tới quickstart.
- Link tới tài liệu khác bị truy cập nhiều nhưng không có liên kết ngược.

Kết hợp telemetry với phỏng vấn để xác định vấn đề thật.

### Chuyển support thành cải tiến tài liệu

Sau mỗi support request, có thể hỏi:

- Có thiếu tài liệu không?
- Tài liệu có tồn tại nhưng khó tìm không?
- Hướng dẫn có thiếu prerequisite hoặc expected result không?
- API/Portal error có đủ thông tin tự xử lý không?
- Capability có cần thay đổi UX thay vì chỉ bổ sung docs không?

Không phải mọi ticket đều nên tạo thêm một trang. Đôi khi cần sửa một quickstart, thêm link đúng chỗ, cải thiện error message hoặc tự động hóa task.

## Đo hiệu quả onboarding và support

### Chỉ số tiếp nhận

Có thể đo:

- Time to first successful deployment.
- Tỷ lệ hoàn thành onboarding checklist.
- Tỷ lệ quickstart completion.
- Tỷ lệ service mới dùng template/golden path.
- Tỷ lệ request tự hoàn tất.
- Thời gian từ access request tới access granted.
- Tỷ lệ người dùng cần hỗ trợ trong lần đầu.
- Tỷ lệ onboarding bị bỏ dở theo stage.

Định nghĩa “first successful deployment” phải rõ: môi trường nào, health check nào và deployment do người dùng khởi tạo hay pipeline tự động.

### Chỉ số chất lượng tài liệu

Có thể theo dõi:

- Sample build/test pass rate.
- Broken link rate.
- Stale documentation count.
- Search no-result rate.
- Support ticket do documentation gap.
- Tỷ lệ trang có owner và review date.
- Feedback helpfulness theo task.

Page view không chứng minh tài liệu hữu ích. Một trang có nhiều lượt xem có thể là trang bắt buộc nhưng rất khó hiểu. Nên kết hợp task completion, support demand và feedback.

### Chỉ số support

Nên theo dõi:

- First response time.
- Resolution time theo loại request.
- Ticket volume theo capability.
- Repeat contact hoặc reopen rate.
- Escalation rate.
- Office hour attendance và vấn đề được giải quyết.
- Tỷ lệ support request chuyển thành docs/UX improvement.

Không nên tối ưu response time bằng cách đóng ticket trước khi người dùng giải quyết được vấn đề. Cần đo resolution và reopen cùng nhau.

### Phân tầng theo persona và cohort

Người dùng mới, developer đã quen IDP và service owner có nhu cầu khác nhau. Báo cáo aggregate có thể che giấu nhóm mới gặp nhiều khó khăn.

Nên phân tầng:

- Persona/role.
- Team hoặc tenant.
- Capability/template version.
- Service type.
- Onboarding cohort.
- Stage trong journey.

Nếu một cohort hoàn thành quickstart tốt nhưng thất bại ở provisioning, cần cải thiện bước provisioning hoặc access, không phải viết lại toàn bộ tài liệu.

### Đo outcome, không chỉ activity

Số trang được viết, số buổi training và số người tham dự là activity/output. Kết quả có ý nghĩa hơn gồm:

- Developer tự hoàn thành task.
- Thời gian chờ giảm.
- Support request lặp lại giảm.
- First deployment thành công tăng.
- Service có ownership và observability tốt hơn.
- Team có thể vận hành mà ít phụ thuộc Platform hơn.

Không nên dùng số ticket giảm làm bằng chứng duy nhất. Ticket có thể giảm vì người dùng bỏ cuộc hoặc chuyển sang kênh không được ghi nhận.

## Ví dụ xuyên suốt: onboarding một team mới vào IDP

Team inventory-service có năm developer cần tạo một service Node.js mới. Họ chưa từng dùng IDP và cần đưa service lên development trước khi tích hợp với hệ thống inventory hiện tại.

**1. Discover:** Tech lead mở trang Start here, xem sơ đồ onboarding và chọn Node.js Golden Path. Tài liệu giải thích template phù hợp với HTTP API và những trường hợp cần worker template khác.

**2. Access:** Developer hoàn tất SSO, tham gia tenant và team. Access guide chỉ rõ quyền repository, catalog và development environment. Nếu membership chưa được đồng bộ, trang troubleshooting hướng dẫn kiểm tra group và tạo request hỗ trợ có thông tin cần thiết.

**3. First success:** Quickstart tạo repository với service ID, owner, environment và pipeline. Developer clone project, chạy local test và mở pull request. Expected output giúp họ biết bước nào đã thành công.

**4. Provision:** Team yêu cầu PostgreSQL qua self-service workflow. How-to giải thích profile, quota, approval và cách theo dõi operation. Khi database sẵn sàng, Portal cung cấp connection reference qua secret manager.

**5. Delivery:** Sample pipeline build artifact, chạy test và deploy preview. Tài liệu giải thích artifact digest, health check và cách đọc pipeline failure. Team triển khai lên development sau khi merge.

**6. Operate:** Service owner mở dashboard, xác nhận log/metric/trace và xem SLO template. Runbook hướng dẫn xử lý health check fail và cách escalation.

**7. Support và feedback:** Team tham gia office hours để hỏi về network policy. Câu hỏi được ghi thành tài liệu how-to; Platform cải thiện error message cho trường hợp thiếu egress rule.

**8. Hoàn tất onboarding:** Team có service catalog record hợp lệ, pipeline thành công, resource có ownership metadata, dashboard hoạt động và owner biết support path. Platform ghi nhận first successful deployment và các điểm cần cải thiện.

~~~mermaid
flowchart TD
    A[Start here and choose a golden path] --> B[Identity and team access]
    B --> C[Quickstart and sample repository]
    C --> D[Run locally and pass tests]
    D --> E[Provision required resources]
    E --> F[Build and deploy to development]
    F --> G[Verify health and observability]
    G --> H[Learn ownership and support path]
    H --> I[Capture feedback and onboarding outcome]
    B -->|Access issue| S[Support intake and troubleshooting]
    E -->|Provisioning issue| S
    F -->|Pipeline issue| S
    S --> C
~~~

Trong ví dụ này, onboarding được xem là hoàn tất khi team có thể tự thực hiện tác vụ và vận hành service ở phạm vi đã định. Việc tham gia training hoặc đăng nhập Portal chỉ là các bước trung gian.

## Những sai lầm thường gặp

- **Viết tài liệu theo cấu trúc team nội bộ**: developer không biết phải bắt đầu ở đâu. Hãy tổ chức theo task và journey.
- **Dùng một trang cho mọi persona**: nội dung quá rộng và khó tìm. Hãy tạo lối đọc phù hợp cho developer, owner và operator.
- **Chỉ có architecture overview**: người mới không biết thao tác cụ thể. Hãy cung cấp quickstart và how-to.
- **Quickstart thiếu prerequisite**: người dùng mắc kẹt ở quyền hoặc công cụ. Hãy liệt kê điều kiện và cách kiểm tra.
- **Ví dụ không được chạy thử**: sample tạo lỗi mới. Hãy kiểm tra build/test và thử từ account sạch.
- **Hard-code credential trong sample**: tạo thói quen không an toàn. Hãy dùng identity và secret manager.
- **Không có expected output**: người học không biết bước đã thành công chưa. Hãy thêm dấu hiệu kiểm chứng.
- **Không có cleanup instruction**: tutorial để lại resource và chi phí. Hãy hướng dẫn dọn đúng phạm vi.
- **Chỉ có một kênh chat hỗ trợ**: câu hỏi thất lạc và không có owner. Hãy định nghĩa intake, triage và escalation.
- **Dùng office hours làm support duy nhất**: người không tham dự bị bỏ lại. Hãy có kênh asynchronous và tài liệu.
- **Đo attendance thay cho task completion**: người tham dự chưa chắc tự làm được. Hãy đo first successful task.
- **Không version hóa docs và sample**: hướng dẫn có thể không khớp template/API. Hãy gắn nội dung với version.
- **Không giao owner cho tài liệu**: nội dung lỗi thời không được sửa. Hãy có owner và review trigger.
- **Thêm trang mới cho mọi ticket**: tài liệu trùng lặp và navigation rối. Hãy sửa nguồn nội dung hoặc UX gốc.
- **Chỉ đo page views**: không biết người dùng có giải quyết được công việc. Hãy kết hợp task completion, feedback và support data.

## Checklist chuẩn bị tài liệu, ví dụ và hỗ trợ tiếp nhận người dùng mới

- [ ] Xác định persona và task chính của developer, tech lead, service owner và operator.
- [ ] Có onboarding journey từ discover tới first success và operate.
- [ ] Phân biệt onboarding cá nhân với onboarding service.
- [ ] Information architecture được tổ chức theo nhiệm vụ.
- [ ] Có trang Start here với prerequisite, quickstart và support path.
- [ ] Tutorial, how-to, explanation và reference được phân biệt.
- [ ] Mỗi trang có owner, version, review date và capability liên quan.
- [ ] Quickstart có expected result và cách kiểm tra từng bước.
- [ ] Prerequisite về access, toolchain, network và quota được nêu rõ.
- [ ] Sample project có version, test, license, owner và known limitations.
- [ ] Code/config example được validate tự động khi phù hợp.
- [ ] Ví dụ thể hiện cả happy path và lỗi phổ biến mà không bypass policy.
- [ ] Hướng dẫn có cleanup và cảnh báo resource/chi phí thử nghiệm.
- [ ] Tài liệu bao phủ local development, provisioning, delivery và operation.
- [ ] Có troubleshooting cho lỗi access, policy, workflow và deployment.
- [ ] Support model có self-service, community, office hours, ticket và incident escalation.
- [ ] Support intake thu thập operation ID và context nhưng không thu secret.
- [ ] Có learning path và checklist riêng theo vai trò.
- [ ] Docs-as-code hoặc quy trình review/versioning được áp dụng.
- [ ] Template/API change có trigger cập nhật tài liệu.
- [ ] Feedback và support ticket được dùng để cải thiện docs/UX.
- [ ] Đo onboarding completion, first successful deployment và time-to-first-value.
- [ ] Đo sample health, stale docs, support resolution và repeat contact.
- [ ] Kết quả được phân tầng theo persona, team, capability và cohort.

Chuẩn bị tài liệu, ví dụ và hỗ trợ tiếp nhận người dùng mới giúp IDP trở thành một sản phẩm có thể học, sử dụng và vận hành trong công việc hằng ngày. Khi hướng dẫn bám theo task, sample được kiểm chứng, support có owner và onboarding được đo bằng kết quả thực tế, developer có thể tự hoàn thành nhiều công việc hơn và đội Platform giảm phụ thuộc vào hỗ trợ thủ công.
