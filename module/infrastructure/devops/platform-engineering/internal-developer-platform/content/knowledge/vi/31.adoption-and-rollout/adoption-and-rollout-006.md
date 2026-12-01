# Giới thiệu khả năng qua trường hợp sử dụng thực tế và phản hồi trực tiếp

## 1. Vì sao cần giới thiệu IDP bằng công việc thực tế?

Internal Developer Platform (IDP) cung cấp nhiều capability: service catalog, project template, golden path, self-service API, provisioning, deployment, environment management, observability và workflow quản trị. Developer chỉ hiểu giá trị của các capability này khi thấy chúng giải quyết một công việc cụ thể trong vòng đời phát triển phần mềm.

Một buổi giới thiệu chỉ liệt kê portal có bao nhiêu menu, API hỗ trợ những endpoint nào hoặc nền tảng dùng công nghệ gì thường khó giúp người nghe hình dung cách áp dụng vào công việc. Developer cần biết họ có thể tạo service mới nhanh hơn ra sao, tài nguyên được cấp theo policy nào, khi deployment lỗi họ tìm thông tin ở đâu và ai hỗ trợ khi workflow không hoàn tất.

Giới thiệu qua trường hợp sử dụng thực tế (use-case-led introduction) bắt đầu từ nhu cầu của một nhóm, trình bày hành trình từ đầu tới kết quả và cho người tham gia thử trực tiếp. Phản hồi được thu thập ngay trong lúc trải nghiệm và sau đó được chuyển thành thay đổi có owner. Cách làm này giúp đội platform kiểm tra đồng thời tính hữu ích, khả năng hiểu, mức sẵn sàng vận hành và những trở ngại khi áp dụng.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, adoption là quá trình đưa capability vào công việc hằng ngày của các nhóm. Một demo thành công chỉ là điểm bắt đầu; cần có đường dẫn để người dùng tự thử, onboarding, hỗ trợ, đo outcome và cải tiến theo phản hồi.

## 2. Mục tiêu của một buổi giới thiệu capability

Một buổi giới thiệu tốt cần đạt những mục tiêu rõ ràng:

- Người tham gia nhận ra vấn đề công việc mà capability giải quyết.
- Họ hiểu điều kiện sử dụng, giới hạn và trách nhiệm của mình.
- Họ quan sát được một hành trình hoàn chỉnh với kết quả thực tế.
- Họ biết cách tự thực hiện hoặc bắt đầu một pilot.
- Họ hiểu trạng thái, policy, hỗ trợ và cách xử lý khi có lỗi.
- Đội platform thu thập được phản hồi cụ thể để cải thiện.
- Có bước tiếp theo, owner và cách đo sau buổi giới thiệu.

Không nên lấy số người tham dự hoặc số câu hỏi trong buổi demo làm bằng chứng duy nhất cho adoption. Người tham gia có thể thấy demo hấp dẫn nhưng không có quyền, thời gian hoặc use case để thử. Cần theo dõi từ mức nhận biết tới lần sử dụng đầu tiên và kết quả thực tế.

## 3. Chọn use case phù hợp với người nghe

Use case nên đại diện cho công việc có thật, có kết quả nhìn thấy được và nằm trong phạm vi capability mà IDP hỗ trợ.

Các use case thường phù hợp:

| Use case | Công việc người dùng cần hoàn thành | Capability được giới thiệu |
|---|---|---|
| Tạo service mới | Khởi tạo API với repository, metadata, pipeline và môi trường development | Service catalog, template, golden path, provisioning |
| Cấp database | Yêu cầu database đúng project, environment, profile và policy | Self-service request, resource model, approval workflow |
| Triển khai thay đổi | Đưa artifact đã build lên staging và xác minh rollout | CI/CD integration, deployment workflow, release status |
| Onboard developer | Tìm service, owner, repository, dashboard và runbook | Catalog search, ownership metadata, documentation links |
| Tạo môi trường thử nghiệm | Cấp namespace hoặc environment có thời hạn | Environment provisioning, quota, TTL và cleanup |
| Xử lý request bị từ chối | Hiểu policy denial, sửa request hoặc xin exception đúng quy trình | Policy feedback, remediation guidance, approval |
| Điều tra deployment lỗi | Tìm operation, log, trace và người phụ trách | Observability, operation timeline, service ownership |

### 3.1. Ưu tiên use case có kết quả đầu-cuối

Một use case tốt cho buổi giới thiệu nên thể hiện được ít nhất một outcome hoàn chỉnh. Ví dụ, tạo service không nên dừng ở việc sinh repository; nên cho thấy pipeline chạy, deployment development thành công và developer tìm được endpoint hoặc runbook.

Nếu demo một capability phụ thuộc vào nhiều hệ thống ngoài IDP, cần chọn phạm vi vừa đủ để câu chuyện không bị lạc vào chi tiết kỹ thuật. Có thể chuẩn bị sẵn một phần hạ tầng nền, nhưng phải nói rõ phần nào được chuẩn bị trước và phần nào đang được thực hiện trực tiếp.

### 3.2. Chọn use case có tính đại diện

Không nên chỉ chọn một service đơn giản nhất hoặc một workload được tối ưu đặc biệt cho demo. Hãy chọn tình huống gần với công việc của nhóm mục tiêu và công bố các điều kiện giả định. Nếu có workload đặc thù không được golden path hỗ trợ, nên giải thích phạm vi hỗ trợ và cách yêu cầu đánh giá.

## 4. Hiểu persona và nhu cầu trước khi xây dựng demo

Một capability có thể mang lại lợi ích khác nhau theo vai trò.

- **Developer mới:** muốn biết bắt đầu ở đâu, cần quyền gì và mất bao lâu để có service chạy được.
- **Developer đã có kinh nghiệm:** quan tâm API, CLI, cấu hình, khả năng tùy chỉnh và tích hợp pipeline.
- **Service owner:** cần owner metadata, dependency, SLO, cost và lifecycle rõ ràng.
- **Platform operator:** muốn workflow có thể quan sát, retry và xử lý theo runbook.
- **Security/approver:** cần biết policy, scope quyền, bằng chứng và audit.
- **Engineering manager:** quan tâm thời gian onboarding, adoption, reliability và mức giảm công việc thủ công.

Trước buổi giới thiệu, nên hỏi một số câu ngắn về quy trình hiện tại: tác vụ nào tốn thời gian, điểm chờ nằm ở đâu, lỗi nào thường gặp, hệ thống nào phải phối hợp và điều gì khiến nhóm ngại chuyển sang cách làm mới. Câu trả lời giúp chọn demo đúng vấn đề.

## 5. Xây dựng câu chuyện từ vấn đề tới outcome

Một câu chuyện use case nên có cấu trúc dễ theo dõi:

1. **Bối cảnh:** nhóm, service và mục tiêu công việc.
2. **Vấn đề hiện tại:** các bước thủ công, điểm chờ, lỗi hoặc rủi ro.
3. **Điều kiện:** quyền, project, policy và dependency cần có.
4. **Hành trình trên IDP:** người dùng thực hiện các bước nào.
5. **Kết quả:** resource, deployment hoặc thông tin được tạo ra.
6. **Kiểm chứng:** bằng chứng cho thấy outcome đúng và an toàn.
7. **Bước tiếp theo:** cách người nghe tự thử và nhận hỗ trợ.

Khi mô tả lợi ích, cần dùng số liệu đã đo hoặc ghi rõ đó là mục tiêu/ước tính. Không nên nói “giảm 80% thời gian” nếu chưa có baseline và cách tính. Có thể trình bày trước đây cần nhiều lần chuyển giao giữa các nhóm, còn golden path gom những bước được hỗ trợ vào một workflow; sau pilot sẽ đo lead time thực tế.

## 6. Chuẩn bị demo có thể lặp lại và kiểm chứng

Live demo cần được chuẩn bị như một lần chạy workflow có kiểm soát. Mục tiêu là cho thấy trải nghiệm thật, đồng thời tránh để lỗi môi trường làm mất cơ hội quan sát.

Checklist chuẩn bị:

- Chọn portal/API version và environment ổn định.
- Tạo account và project demo với quyền tương đương đối tượng tham gia.
- Dùng repository, service name và dữ liệu giả lập phù hợp.
- Kiểm tra quota, secret reference, network và dependency.
- Chạy thử toàn bộ hành trình trước buổi giới thiệu.
- Chuẩn bị operation đã hoàn tất để minh họa kết quả nếu live workflow gặp outage.
- Chuẩn bị ảnh/video dự phòng cho bước phụ thuộc provider chậm.
- Tắt hoặc che thông tin nhạy cảm, token, email và dữ liệu production.
- Xác định phần nào là live action, phần nào là trạng thái chuẩn bị sẵn.
- Có người hỗ trợ kỹ thuật theo dõi backend và operation trong lúc demo.

Demo dự phòng không nên giả vờ là live. Nếu chuyển sang recording hoặc trạng thái đã chuẩn bị, người trình bày cần nói rõ để người nghe hiểu bằng chứng đang xem.

## 7. Kịch bản trình diễn một golden path

Một demo tạo service có thể đi theo trình tự sau:

1. Mở service catalog và tìm template REST API.
2. Xem template owner, runtime, maturity, tài liệu và capability được hỗ trợ.
3. Chọn template, nhập service name, team owner và project.
4. Review resource profile, environment, network exposure và policy defaults.
5. Gửi request và nhận operation ID.
6. Theo dõi workflow tạo repository, cấu hình pipeline và cấp tài nguyên.
7. Mở repository được tạo và xem cấu hình build.
8. Xác nhận pipeline chạy và artifact được publish.
9. Triển khai lên development.
10. Xác minh deployment healthy, endpoint và dashboard.
11. Mở catalog để xem owner, repository, dependency và runbook.

```mermaid
flowchart TD
    A[Developer identifies need] --> B[Find supported template]
    B --> C[Configure service and owner]
    C --> D[Review defaults and policy]
    D --> E[Submit self-service request]
    E --> F[Track operation]
    F --> G[Repository and resources provisioned]
    G --> H[Build and publish artifact]
    H --> I[Deploy to development]
    I --> J[Verify health and discover endpoint]
    J --> K[Service catalog, dashboard and runbook]
```

Khi trình bày, cần giải thích tại sao từng bước tồn tại. Ví dụ owner metadata giúp định tuyến hỗ trợ và audit; resource profile xác định quota/default; operation ID giúp theo dõi tác vụ bất đồng bộ; policy review giúp tránh public exposure ngoài ý muốn.

## 8. Cho người tham gia tự thực hành

Hands-on session giúp phân biệt người nghe hiểu demo với người có thể tự thực hiện. Bài thực hành nên ngắn, có mục tiêu rõ và không yêu cầu quyền production.

Một lab cơ bản có thể yêu cầu người tham gia:

- Tìm một template phù hợp.
- Tạo service trong sandbox/project thử nghiệm.
- Chọn owner và profile đúng.
- Theo dõi operation tới khi hoàn tất.
- Tìm repository, endpoint và tài liệu hỗ trợ.
- Thay đổi một tham số an toàn và quan sát kết quả.

Chuẩn bị môi trường lab với quota, TTL, cleanup và dữ liệu giả lập. Mỗi người hoặc nhóm cần identity riêng để không ghi đè tài nguyên của nhau. Nếu lab dùng chung một service, cần xác định rõ phần nào được phép chỉnh sửa.

### 8.1. Hỗ trợ mà không làm thay

Người hướng dẫn nên để người tham gia tự tìm đường đi. Khi họ gặp khó, ghi nhận điểm dừng trước khi đưa gợi ý. Nếu phải thao tác thay, đánh dấu đó là completion có can thiệp để không nhầm với self-service độc lập.

## 9. Giới thiệu policy và guardrails trong ngữ cảnh công việc

Policy thường khó hiểu nếu chỉ trình bày bằng danh sách rule. Hãy cho thấy policy xuất hiện ở đâu trong hành trình và nó bảo vệ điều gì.

Ví dụ khi tạo service:

- Template chọn private ingress làm mặc định.
- Public ingress yêu cầu purpose, domain ownership và approval.
- Secret được tham chiếu từ secret manager thay vì lưu trong repository.
- Workload identity có scope giới hạn theo service/environment.
- Resource profile áp dụng quota và cost label.
- Deployment production yêu cầu approval hoặc evidence phù hợp.

Khi trình diễn policy denial, cần dùng một tình huống an toàn trong sandbox. Cho thấy reason code, cách sửa request và đường xin exception nếu use case hợp lệ. Không hướng dẫn bypass hoặc tắt kiểm soát để demo chạy nhanh.

## 10. Trình bày trạng thái và xử lý khi workflow gặp lỗi

Developer cần thấy operation đã được tiếp nhận, đang chạy, chờ approval, thất bại hay hoàn tất. Demo nên thể hiện operation timeline và cách người dùng xác định bước tiếp theo.

Nếu có thể, hãy minh họa một tình huống lỗi có kiểm soát:

- Request bị từ chối do thiếu metadata.
- Provisioning chờ quota hoặc approval.
- Provider trả lỗi tạm thời và workflow retry.
- Một bước hoàn tất nhưng bước tiếp theo cần phục hồi.
- Người dùng cần mở runbook hoặc liên hệ owner.

Giải thích rằng `submitted` không đồng nghĩa resource đã sẵn sàng; operation `outcome_unknown` không nên được gửi lại bằng một request tạo mới; và trạng thái `succeeded` cần được xác minh từ hệ thống đích. Điều này xây dựng kỳ vọng thực tế về self-service.

## 11. Thu thập phản hồi trực tiếp trong buổi giới thiệu

Phản hồi có giá trị nhất thường gắn với một bước hoặc kết quả cụ thể. Thay vì hỏi “Bạn thấy nền tảng thế nào?”, hãy hỏi:

- Bạn mong đợi điều gì sẽ xảy ra sau thao tác vừa rồi?
- Có thuật ngữ hoặc lựa chọn nào chưa rõ không?
- Bước nào không giống cách nhóm đang làm việc?
- Bạn có đủ thông tin để biết request đã hoàn tất chưa?
- Nếu gặp lỗi này trong công việc thật, bạn sẽ làm gì tiếp theo?
- Điều gì khiến bạn chưa sẵn sàng dùng capability này cho service của mình?
- Có use case quan trọng nào chưa được hỗ trợ?

Người điều phối nên ghi nhận hành vi quan sát được, câu nói nguyên văn khi cần và bối cảnh. Tránh diễn giải “người dùng không thích” khi bằng chứng thực tế là họ không hiểu tên resource profile hoặc không tìm được operation sau khi rời trang.

### 11.1. Phân biệt ý kiến, quan sát và yêu cầu

- **Ý kiến:** người tham gia cảm thấy luồng quá dài.
- **Quan sát:** họ quay lại sửa ba trường và hỏi ý nghĩa của environment profile.
- **Yêu cầu:** cho phép chọn profile theo workload type.
- **Nguyên nhân giả định:** label chưa mô tả đủ tác động hoặc default chưa phù hợp.

Giữ các loại thông tin riêng giúp đội platform kiểm tra nguyên nhân trước khi quyết định giải pháp.

## 12. Dùng feedback form ngắn và có cấu trúc

Một form ngắn giúp tổng hợp phản hồi từ nhiều người. Có thể hỏi sau mỗi tác vụ hoặc cuối buổi:

1. Bạn đã hoàn thành tác vụ nào?
2. Tác vụ có hoàn thành đúng mục tiêu không?
3. Bước nào dễ hiểu nhất và bước nào gây khó khăn?
4. Bạn có cần trợ giúp không; nếu có, ở bước nào?
5. Bạn tự tin đến mức nào rằng kết quả đã đúng?
6. Bạn có thể áp dụng capability này cho công việc sắp tới không?
7. Điều gì cần thay đổi trước khi nhóm của bạn áp dụng?

Không nên hỏi quá nhiều câu hoặc yêu cầu thông tin không cần thiết. Cho phép người tham gia bỏ qua câu hỏi không phù hợp và tránh thu thập secret, source code hoặc thông tin production nhạy cảm trong feedback.

## 13. Phân loại và ưu tiên phản hồi

Không phải mọi đề xuất đều cần xử lý ngay. Phân loại feedback theo loại vấn đề và mức ảnh hưởng.

| Nhóm | Dấu hiệu | Ví dụ |
|---|---|---|
| Usability/discoverability | Khó tìm hoặc khó hiểu | Developer không tìm thấy template |
| Functional gap | Thiếu capability cần thiết | Template chưa hỗ trợ runtime của workload |
| Policy friction | Không hiểu hoặc khó đáp ứng rule | Request bị deny nhưng thiếu remediation |
| Reliability | Workflow chậm, lỗi hoặc trạng thái không rõ | Operation đứng ở provisioning quá lâu |
| Documentation | Thiếu hướng dẫn hoặc ví dụ | Không biết tìm endpoint sau deployment |
| Integration | Phụ thuộc hệ thống khác | Git provider permission chưa được cấp |
| Training/onboarding | Thiếu kiến thức hoặc quyền ban đầu | Developer chưa được thêm vào project |
| Feature request | Đề xuất mở rộng khả năng | Muốn hỗ trợ một loại database mới |

Ưu tiên dựa trên tác động tới công việc, số nhóm bị ảnh hưởng, mức rủi ro, tần suất, workaround và chi phí sửa. Một lỗi ít người gặp nhưng có thể khiến deploy nhầm production cần được xử lý ưu tiên cao.

## 14. Chuyển feedback thành backlog và quyết định có thể theo dõi

Mỗi finding cần được chuyển thành một record có:

- Mô tả vấn đề và tác vụ liên quan.
- Persona/team bị ảnh hưởng.
- Bằng chứng: quan sát, event, ticket hoặc feedback.
- Mức độ nghiêm trọng và tần suất đã quan sát.
- Nguyên nhân đã xác minh hoặc giả thuyết cần kiểm tra.
- Owner, trạng thái và thời hạn xem xét.
- Hướng xử lý: fix, documentation, training, policy review, defer hoặc decline.
- Cách xác minh sau khi thay đổi.

Không nên biến mọi ý kiến thành feature request. Một số vấn đề được giải quyết bằng sửa label, cải thiện thông báo, cập nhật runbook hoặc cấp quyền onboarding đúng cách. Nếu từ chối đề xuất, cần ghi lý do và giải pháp thay thế nếu có.

## 15. Thiết lập pilot sau buổi giới thiệu

Pilot giúp nhóm thử capability trong công việc thật với phạm vi kiểm soát. Nó cần có mục tiêu, nhóm tham gia, giới hạn, hỗ trợ và tiêu chí kết thúc.

Pilot plan nên xác định:

- Team/service tham gia và lý do chọn.
- Capability và use case được thử.
- Environment, quota và data classification.
- Điều kiện tiên quyết về account, role và dependency.
- Thời gian pilot và số lần sử dụng dự kiến.
- Người hỗ trợ và escalation path.
- Metric baseline và success criteria.
- Rủi ro, stop criteria và rollback/exit plan.
- Cách thu thập feedback và thời điểm review.

Nhóm pilot nên có sự đa dạng phù hợp: developer mới, developer có kinh nghiệm, service owner và workload khác nhau. Nếu chỉ chọn một team thân thuộc với platform, kết quả có thể không phản ánh các nhóm còn lại.

### 15.1. Phạm vi pilot an toàn

Ưu tiên sandbox hoặc development environment trước. Nếu use case cần staging/production, xác định rõ resource, approval, data handling và người chịu trách nhiệm. Pilot không phải lý do để bỏ policy hoặc dùng credential chung.

## 16. Onboarding và hỗ trợ người dùng mới

Sau buổi giới thiệu, người dùng cần một đường đi để bắt đầu mà không phụ thuộc vào người trình bày.

Onboarding có thể gồm:

1. Đăng nhập và xác nhận identity.
2. Chọn team/project và xác nhận quyền.
3. Tìm service catalog, template và golden path.
4. Thực hiện tác vụ đầu tiên trong sandbox.
5. Theo dõi operation và hiểu trạng thái.
6. Tìm repository, dashboard, endpoint và runbook.
7. Biết cách yêu cầu hỗ trợ, policy exception và feedback.

Tài liệu onboarding nên gắn trực tiếp với portal và use case. Một trang tài liệu dài nhưng không liên kết từ bước người dùng đang thực hiện sẽ khó được tìm thấy.

## 17. Xây dựng developer champions và cộng đồng thực hành

Developer champions là những người dùng có kinh nghiệm giúp đồng nghiệp thử capability, chia sẻ cách sử dụng và chuyển phản hồi về đội platform. Họ không thay thế support chính thức hoặc chịu trách nhiệm cho policy/security decision.

Chương trình champions có thể gồm:

- Đại diện từ nhiều domain/team và mức độ trưởng thành.
- Buổi enablement về golden path, policy, troubleshooting và feedback.
- Sandbox hoặc demo environment để thực hành.
- Kênh trao đổi và office hour với platform team.
- Release note và preview capability mới.
- Cơ chế ghi nhận issue, use case và đề xuất.
- Nhiệm kỳ/luân phiên để tránh phụ thuộc vào một vài cá nhân.

Champions cần được cung cấp tài liệu và giới hạn rõ: họ có thể hướng dẫn quy trình đã công bố, nhưng không nên tự cấp quyền production, hứa hẹn tính năng chưa có hoặc tự tạo ngoại lệ policy.

## 18. Kế hoạch truyền thông và adoption campaign

Truyền thông nên được xây dựng theo hành trình người dùng, không chỉ theo lịch phát hành của đội platform.

Một kế hoạch có thể gồm:

- **Awareness:** giới thiệu vấn đề và capability bằng use case ngắn.
- **Understanding:** demo, tài liệu và giải thích policy/giới hạn.
- **Trial:** hands-on lab hoặc sandbox có hướng dẫn.
- **Activation:** hỗ trợ hoàn thành tác vụ đầu tiên.
- **Repeated use:** chia sẻ use case tiếp theo, office hour và cập nhật capability.
- **Advocacy:** thu thập case study và để team đã áp dụng chia sẻ kinh nghiệm.

Thông điệp nên nêu rõ đối tượng, giá trị, điều kiện sử dụng, thời gian bắt đầu và đường hỗ trợ. Tránh thông báo chung kiểu “IDP đã sẵn sàng cho tất cả” nếu một số capability vẫn đang pilot hoặc chỉ hỗ trợ một nhóm runtime.

### 18.1. Kênh truyền thông

Có thể dùng engineering newsletter, developer portal banner, repository README, team meeting, demo day, internal workshop và release note. Nội dung cần liên kết về một nguồn tài liệu chính thức có version và owner, tránh nhiều bản hướng dẫn khác nhau.

## 19. Đo hiệu quả của buổi giới thiệu và pilot

Đo lường cần phân biệt hoạt động truyền thông với adoption thực tế.

| Giai đoạn | Metric | Cách hiểu |
|---|---|---|
| Awareness | Reach, số team tham dự, lượt xem tài liệu | Bao nhiêu người đã tiếp cận thông tin? |
| Understanding | Câu hỏi đúng, quiz/feedback, khả năng giải thích luồng | Người tham gia có hiểu capability và giới hạn không? |
| Trial | Tỷ lệ bắt đầu lab, số task được thử | Bao nhiêu người chuyển từ xem sang thực hành? |
| Activation | First successful service/deployment, time to first value | Bao nhiêu người đạt outcome đầu tiên? |
| Adoption | Eligible users/teams có meaningful action | Capability có đi vào công việc không? |
| Retention | Người dùng quay lại khi có nhu cầu | Nền tảng có tiếp tục hữu ích không? |
| Journey quality | Completion, first-pass success, error, help rate | Người dùng có hoàn thành đúng và độc lập không? |
| Operational outcome | Manual intervention, support ticket, lead time | Quy trình có cải thiện không? |

Không dùng số người tham dự làm mẫu số cho adoption. Denominator cần là số developer/team đủ điều kiện sử dụng capability. Cũng không tính login, page refresh hoặc automation polling là meaningful use.

### 19.1. Đặt success criteria trước pilot

Success criteria nên kết hợp adoption, task completion, reliability, policy compliance và phản hồi người dùng. Ví dụ, pilot thành công khi các nhóm đại diện có thể tạo service đúng owner, deployment development healthy, không phát sinh lỗi policy nghiêm trọng và người dùng biết cách tìm endpoint/runbook.

Mục tiêu số cần dựa trên baseline và quy mô pilot. Không nên đặt ngưỡng tùy ý rồi diễn giải kết quả như bằng chứng chắc chắn.

## 20. Xử lý feedback trái chiều

Các team có thể có nhu cầu khác nhau. Một nhóm muốn ít lựa chọn và default mạnh; nhóm khác cần tùy chỉnh runtime hoặc network. Feedback trái chiều không nhất thiết cho thấy một bên sai.

Quy trình xử lý:

1. Tách nhu cầu chung khỏi trường hợp đặc thù.
2. Xác định policy, reliability hoặc cost constraint liên quan.
3. Kiểm tra số nhóm và workload bị ảnh hưởng.
4. Thử phương án qua prototype hoặc pilot.
5. Cân nhắc capability mở rộng có kiểm soát thay vì thêm nhiều đường đi mặc định.
6. Ghi quyết định, trade-off và điều kiện xem xét lại.

Không nên giải quyết mọi yêu cầu bằng cách thêm option vào form. Quá nhiều lựa chọn làm golden path khó hiểu và tăng chi phí hỗ trợ. Một số nhu cầu phù hợp với extension point hoặc RFC riêng.

## 21. Cải thiện demo và nội dung theo feedback

Sau mỗi vòng giới thiệu, nên xem lại:

- Người tham gia có hiểu vấn đề và outcome không?
- Phần nào mất quá nhiều thời gian hoặc quá thiên về implementation detail?
- Bước nào tạo câu hỏi lặp lại?
- Có phần chuẩn bị sẵn nào làm người xem hiểu nhầm là tự động?
- Demo có bao gồm trạng thái lỗi và policy không?
- Người tham gia có thể tự thử sau buổi không?
- Tài liệu và đường hỗ trợ có được tìm thấy không?

Demo cũng là một artifact cần được version hóa. Khi UI, API hoặc policy thay đổi, recording và slide cũ có thể gây hiểu nhầm. Mỗi tài liệu giới thiệu nên có owner, ngày cập nhật, version platform và link tới hướng dẫn hiện hành.

## 22. Quản lý rủi ro và quyền riêng tư trong showcase

Buổi demo và lab có thể truy cập repository, account, token, project hoặc dữ liệu nội bộ. Cần chuẩn bị môi trường an toàn:

- Dùng dữ liệu giả lập hoặc đã được phép sử dụng.
- Không hiển thị secret, token, private key hoặc thông tin người dùng không cần thiết.
- Dùng identity demo có quyền tối thiểu và thời hạn.
- Không chạy thao tác phá hủy trên production.
- Có quota và TTL cho tài nguyên lab.
- Có cleanup sau buổi thực hành.
- Ghi nhận consent nếu session được ghi hình.
- Che thông tin nhạy cảm trong recording và feedback.
- Không dùng feedback để xếp hạng hiệu suất cá nhân.

Nếu live demo chạm vào dữ liệu hoặc tài nguyên thật, cần nêu rõ phạm vi và có approval phù hợp. Một buổi giới thiệu không được tạo ra đường tắt vượt qua policy của IDP.

## 23. Ví dụ xuyên suốt: giới thiệu golden path tạo service cho team Commerce

Đội Platform muốn đưa golden path REST API tới các team sản phẩm. Team Commerce đang chuẩn bị service `order-status-api` và hiện phải phối hợp thủ công để tạo repository, cấu hình pipeline, yêu cầu database và tìm thông tin môi trường.

**Chuẩn bị:** chọn developer mới và service owner của Commerce làm người tham gia; tạo project sandbox, quota development, template REST API và Git integration; kiểm tra toàn bộ workflow trước buổi demo.

**Giới thiệu vấn đề:** người trình bày mô tả các bước hiện tại và những điểm chờ giữa developer, platform và cloud team. Không đưa ra con số tiết kiệm nếu chưa có baseline.

**Live demo:** developer tìm template, nhập service metadata, review owner và resource profile, gửi request, theo dõi operation, mở repository và xác minh deployment development. Người trình bày chỉ ra policy defaults, secret reference và cách tìm endpoint/runbook.

**Hands-on:** mỗi người tham gia tạo một service thử nghiệm hoặc hoàn thành một tác vụ nhỏ như tìm template và kiểm tra metadata. Moderator quan sát mà không hướng dẫn đường dẫn menu.

**Feedback:** người tham gia cho biết tên profile chưa rõ môi trường áp dụng và trang operation chưa giải thích khi đang chờ provisioner. Đội Platform ghi nhận hai finding với tác vụ, bằng chứng và mức độ ảnh hưởng.

**Pilot:** Commerce dùng golden path cho một service development thật trong phạm vi đã phê duyệt. Đội platform hỗ trợ qua office hour và theo dõi completion, provisioning time, policy denial và manual intervention.

**Review:** sau pilot, đội platform sửa label/profile help text và thêm operation timeline. Các thay đổi được kiểm thử lại với developer khác trước khi mở rộng sang team tiếp theo.

| Giai đoạn | Deliverable | Bằng chứng cần thu |
|---|---|---|
| Chuẩn bị | Demo script, sandbox, test account và runbook | Kết quả rehearsal và permission check |
| Giới thiệu | Use-case story và live demo | Câu hỏi, điểm chưa rõ, mức hiểu |
| Thực hành | Lab guide và task | Completion, time, help và error |
| Feedback | Finding log có owner | Quan sát, quote, severity và đề xuất |
| Pilot | Pilot charter và support path | Operation outcome, adoption và reliability |
| Cải tiến | Backlog và release note | Retest result và thay đổi metric |

Ví dụ này biến buổi demo thành điểm khởi đầu của một chu trình adoption: giới thiệu, thử, nhận phản hồi, cải thiện và mở rộng có kiểm soát.

## 24. Những sai lầm thường gặp

- **Demo theo danh sách tính năng:** người nghe không thấy công việc được giải quyết. Hãy bắt đầu từ use case và outcome.
- **Chọn kịch bản quá lý tưởng:** không phản ánh giới hạn thật. Hãy công bố giả định và chọn tình huống đại diện.
- **Chỉ trình bày slide:** người dùng không có cơ hội tự thử. Hãy thêm hands-on hoặc pilot.
- **Giả vờ bước chuẩn bị sẵn là live:** làm giảm niềm tin. Hãy nói rõ phần live và phần prepared.
- **Không giải thích policy:** người dùng chỉ thấy form và nút bấm. Hãy chỉ ra lý do, scope và remediation.
- **Chỉ demo happy path:** người dùng không biết điều gì xảy ra khi lỗi. Hãy trình bày trạng thái chờ, denial và recovery.
- **Để moderator làm thay:** che giấu usability friction. Hãy ghi mức trợ giúp và quan sát độc lập.
- **Thu thập feedback chung chung:** khó chuyển thành hành động. Hãy gắn phản hồi với task, bước và evidence.
- **Biến mọi ý kiến thành feature request:** backlog phình to và mất trọng tâm. Hãy phân loại nguyên nhân và ưu tiên theo impact.
- **Không có bước tiếp theo:** người tham gia không biết cách bắt đầu. Hãy cung cấp onboarding, owner và pilot path.
- **Đo attendance thay cho adoption:** không chứng minh người dùng áp dụng. Hãy theo dõi meaningful action và outcome.
- **Không cập nhật demo sau release:** tài liệu cũ gây nhầm lẫn. Hãy version hóa và đặt owner.
- **Dùng production credential trong lab:** tạo rủi ro không cần thiết. Hãy dùng identity giới hạn và sandbox.

## 25. Kết luận

Giới thiệu capability IDP hiệu quả cần bắt đầu từ công việc thật của developer, chọn use case có kết quả đầu-cuối, trình diễn bằng môi trường có thể kiểm chứng và cho người tham gia tự thực hành. Phản hồi cần được thu thập theo tác vụ, phân biệt quan sát với ý kiến, phân loại theo nguyên nhân và chuyển thành backlog có owner cùng cách xác minh.

Buổi giới thiệu chỉ tạo nhận biết; pilot, onboarding, developer champions, tài liệu, support path và đo lường mới giúp capability đi vào công việc thường ngày. Khi đội platform theo dõi từ trial tới activation, adoption, journey completion và operational outcome, đồng thời điều chỉnh dựa trên phản hồi trực tiếp, IDP có thể mở rộng theo nhu cầu thực tế mà vẫn giữ policy, reliability và trách nhiệm rõ ràng.
