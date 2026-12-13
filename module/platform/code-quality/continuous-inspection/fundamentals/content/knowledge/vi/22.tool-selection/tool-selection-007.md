# Cân nhắc tự quản lý, đám mây, quyền truy cập và chi phí vận hành

Khi chọn công cụ continuous inspection, nhóm không chỉ chọn một analyzer có thể tìm bug, đo coverage hoặc đánh giá complexity. Nhóm còn chọn cách triển khai, nơi mã nguồn và report được xử lý, ai quản trị hệ thống, cách cấp quyền, cách tích hợp vào commit/pull request (PR)/CI và chi phí phải duy trì qua nhiều năm.

Một công cụ có nhiều rule nhưng khó tích hợp, thiếu kiểm soát truy cập hoặc tốn nhiều công vận hành có thể không phù hợp với tổ chức. Ngược lại, dịch vụ cloud có thể giảm gánh nặng quản trị nhưng cần được đánh giá về luồng dữ liệu, vị trí lưu trữ, mô hình tenant, quyền truy cập và chi phí theo mức sử dụng.

Ba mô hình thường được cân nhắc là:

- **Self-hosted/on-premises:** tổ chức tự triển khai và vận hành phần lớn thành phần của nền tảng trong hạ tầng mình kiểm soát.
- **Cloud/SaaS:** nhà cung cấp vận hành nền tảng; tổ chức sử dụng qua dịch vụ được quản lý.
- **Hybrid:** chia trách nhiệm hoặc luồng xử lý giữa hạ tầng tổ chức và dịch vụ cloud, chẳng hạn control plane ở cloud nhưng runner hoặc dữ liệu nhạy cảm ở mạng riêng.

Không có mô hình nào tốt nhất cho mọi tổ chức. Lựa chọn phù hợp phụ thuộc vào mức nhạy cảm của mã nguồn, yêu cầu pháp lý, khả năng vận hành, quy mô, hệ sinh thái công cụ, mức độ tích hợp và tổng chi phí sở hữu (Total Cost of Ownership - TCO).

## 1. Bắt đầu từ nhu cầu và ràng buộc

Trước khi so sánh sản phẩm hoặc mô hình triển khai, cần mô tả công việc mà hệ thống inspection phải thực hiện.

Một nền tảng continuous inspection có thể cần:

- Phân tích nhiều ngôn ngữ, framework và loại repository.
- Chạy trên commit, branch, PR và merge result.
- Tích hợp với Git hosting, CI/CD, IDE và hệ thống quản lý công việc.
- Thu thập test report, coverage, duplication và complexity.
- Chạy static analysis, security analysis và dependency analysis.
- Quản lý rule, quality profile, quality gate và exception.
- Theo dõi mã mới, baseline và lịch sử finding.
- Xuất report, API hoặc dữ liệu phục vụ dashboard.
- Hỗ trợ audit, phân quyền và lưu vết quyết định.
- Mở rộng theo số repository, developer, dòng mã hoặc lượt phân tích.

Không phải tổ chức nào cũng cần toàn bộ khả năng này ngay từ đầu. Cần tách yêu cầu bắt buộc, yêu cầu nên có và nhu cầu có thể triển khai ở giai đoạn sau.

### 1.1. Phân loại yêu cầu

| Nhóm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Kỹ thuật | Công cụ có hỗ trợ stack và build thực tế không? | Java, TypeScript, monorepo, Gradle |
| Quy trình | Có tích hợp đúng điểm feedback không? | PR status, branch analysis, merge queue |
| Bảo mật | Mã và report được xử lý ở đâu? | Private network, encryption, retention |
| Truy cập | Ai được xem, sửa rule và quản trị? | SSO, RBAC, audit log |
| Vận hành | Ai chịu trách nhiệm nâng cấp và khôi phục? | Platform team, vendor support |
| Quy mô | Có đáp ứng concurrency và growth không? | Số repo, số PR/ngày, số worker |
| Tài chính | Chi phí phát sinh theo yếu tố nào? | Seat, LOC, scan volume, compute |
| Quản trị | Có đáp ứng audit và chính sách nội bộ không? | Evidence retention, approval, data residency |
| Khả năng rời bỏ | Có thể export dữ liệu và cấu hình không? | API, report formats, rule mapping |

### 1.2. Xác định điều kiện loại trừ

Một số điều kiện có thể là hard constraint. Ví dụ, nếu chính sách yêu cầu mã nguồn không được gửi ra ngoài mạng tổ chức, phương án cloud xử lý source trực tiếp có thể không phù hợp trừ khi nhà cung cấp hỗ trợ kiến trúc triển khai đáp ứng yêu cầu đó.

Các điều kiện khác có thể được đánh đổi bằng kiểm soát bổ sung. Chẳng hạn, cloud có thể được chấp nhận nếu có region phù hợp, hợp đồng xử lý dữ liệu, mã hóa, SSO, audit và cơ chế runner riêng đã được phê duyệt.

Hãy xác định hard constraint trước khi chấm điểm. Không nên để một điểm số trung bình cao che lấp vi phạm một yêu cầu bảo mật bắt buộc.

## 2. Mô hình self-hosted/on-premises

Với self-hosted, tổ chức triển khai và vận hành nền tảng trong môi trường do mình kiểm soát. Thành phần có thể chạy trên máy chủ vật lý, máy ảo, Kubernetes hoặc hạ tầng private cloud.

### 2.1. Lợi ích

- **Kiểm soát vị trí dữ liệu:** mã nguồn, report và metadata có thể ở trong mạng tổ chức.
- **Tùy chỉnh hạ tầng:** có thể chọn network, storage, database và cách kết nối runner.
- **Kiểm soát lịch nâng cấp:** tổ chức chủ động chọn thời điểm cập nhật sau khi kiểm thử.
- **Tích hợp hệ thống nội bộ:** phù hợp khi repository, artifact registry hoặc CI nằm trong mạng riêng.
- **Kiểm soát truy cập sâu:** có thể tích hợp với identity provider, network segmentation và hệ thống audit hiện có.
- **Khả năng vận hành độc lập:** giảm phụ thuộc vào việc dịch vụ SaaS bên ngoài có sẵn sàng hay không, nếu toàn bộ dependency cần thiết được vận hành nội bộ.

### 2.2. Chi phí và trách nhiệm

Self-hosted không đồng nghĩa miễn phí. Tổ chức phải chịu trách nhiệm cho:
- Cấp phát compute, memory, storage và network.
- Cài đặt, cấu hình, nâng cấp và vá lỗi.
- Bảo mật hệ điều hành, container, database và service.
- Quản lý certificate, secret, backup và key.
- Theo dõi capacity, queue và hiệu năng.
- Khôi phục sau sự cố và kiểm tra disaster recovery.
- Quản lý license, support và compatibility.
- Hỗ trợ người dùng và điều tra lỗi tích hợp.
- Nâng cấp analyzer, plugin, rule set và schema dữ liệu.

Nếu thiếu đội ngũ vận hành, chi phí nhân lực và rủi ro downtime có thể lớn hơn phần license tiết kiệm được.

### 2.3. Rủi ro thường gặp

- Nền tảng trở thành dịch vụ quan trọng nhưng không có owner trực.
- Database hoặc storage tăng trưởng mà không có kế hoạch.
- Nâng cấp bị trì hoãn khiến hệ thống có lỗ hổng hoặc không tương thích.
- Backup có nhưng chưa từng thử restore.
- Runner thiếu capacity khi nhiều PR chạy cùng lúc.
- Profile và plugin được thay đổi thủ công, không có audit.
- Hệ thống nội bộ mất kết nối đến dependency repository.
- Disaster recovery phụ thuộc vào một người biết cách khôi phục.

Self-hosted chỉ thực sự phù hợp khi tổ chức có khả năng vận hành và duy trì kỷ luật quản trị tương ứng.

## 3. Mô hình cloud/SaaS

Với cloud/SaaS, nhà cung cấp vận hành phần lớn control plane và dịch vụ phân tích. Tổ chức kết nối repository, CI hoặc runner theo cách nền tảng hỗ trợ.

### 3.1. Lợi ích

- **Khởi động nhanh:** giảm công sức cài đặt và quản trị hạ tầng nền tảng.
- **Nâng cấp do nhà cung cấp quản lý:** thường giảm việc tự vá và vận hành service core.
- **Mở rộng theo nhu cầu:** nhà cung cấp chịu trách nhiệm phần lớn capacity của control plane theo gói dịch vụ.
- **Khả năng truy cập phân tán:** nhóm ở nhiều địa điểm có thể sử dụng cùng nền tảng.
- **Tích hợp có sẵn:** nhiều dịch vụ cung cấp kết nối với Git hosting, CI, identity provider và dashboard.
- **Hỗ trợ nhà cung cấp:** có thể có SLA, tài liệu vận hành và kênh hỗ trợ theo hợp đồng.

### 3.2. Trách nhiệm vẫn thuộc về khách hàng

Dùng SaaS không có nghĩa nhà cung cấp chịu toàn bộ trách nhiệm bảo mật và quản trị. Tổ chức vẫn cần:
- Cấu hình SSO, MFA và quyền tối thiểu.
- Kiểm soát repository nào được kết nối.
- Quản lý token, app installation và service account.
- Phê duyệt dữ liệu được gửi lên dịch vụ.
- Cấu hình retention và quyền truy cập report.
- Review user access và offboarding.
- Theo dõi usage, license và chi phí.
- Đánh giá thay đổi điều khoản hoặc tính năng.
- Lưu evidence cần thiết theo chính sách nội bộ.
- Có kế hoạch khi dịch vụ hoặc nhà cung cấp ngừng hoạt động.

Nhà cung cấp quản lý hạ tầng dịch vụ; tổ chức vẫn chịu trách nhiệm với cấu hình tài khoản, quyền truy cập, dữ liệu được chia sẻ và cách sử dụng kết quả.

### 3.3. Rủi ro thường gặp

- Mã nguồn hoặc metadata đi qua vùng mạng không được phê duyệt.
- Dịch vụ không hỗ trợ region hoặc retention theo yêu cầu.
- Gói giá tăng khi số developer, LOC hoặc scan volume tăng.
- API, integration hoặc tính năng quan trọng phụ thuộc vào gói cao hơn.
- Thay đổi sản phẩm do vendor kiểm soát.
- Giới hạn rate, concurrency hoặc dung lượng.
- Khó export lịch sử finding, baseline và exception khi rời dịch vụ.
- Sự cố nhà cung cấp ảnh hưởng đến PR feedback và release gate.

Cần xem xét hợp đồng, kiến trúc dữ liệu và khả năng exit trước khi đưa cloud thành thành phần bắt buộc trong pipeline.

## 4. Mô hình hybrid

Hybrid kết hợp thành phần nội bộ và cloud để cân bằng kiểm soát dữ liệu với khả năng quản trị dịch vụ.

Ví dụ:
- Control plane và dashboard ở cloud, runner chạy trong private network.
- Source code được phân tích trên runner nội bộ, chỉ gửi kết quả đã chọn lên cloud.
- Repository nội bộ dùng analyzer self-hosted, còn dashboard portfolio được quản lý tập trung.
- Một số repository nhạy cảm dùng self-hosted, repository thông thường dùng SaaS.
- Artifact và report chi tiết được giữ nội bộ, metadata tổng hợp được đồng bộ ra dịch vụ quản trị.

### 4.1. Lợi ích

- Có thể giữ source code nhạy cảm trong mạng riêng.
- Tận dụng control plane và khả năng cập nhật do nhà cung cấp vận hành.
- Phân loại repository theo mức độ nhạy cảm.
- Mở rộng dần từ self-hosted sang cloud hoặc ngược lại.
- Giảm một phần gánh nặng vận hành nhưng vẫn giữ kiểm soát một số luồng dữ liệu.

### 4.2. Chi phí và độ phức tạp

Hybrid có thể tạo thêm chi phí và điểm lỗi:
- Kết nối giữa runner và control plane.
- Quản lý certificate, token và network policy ở nhiều môi trường.
- Đồng bộ report và trạng thái.
- Khác biệt phiên bản analyzer giữa các runner.
- Xử lý lỗi khi control plane hoặc private runner không truy cập được.
- Phân định trách nhiệm giữa platform team và vendor.
- Bảo đảm dữ liệu không bị gửi vượt phạm vi đã phê duyệt.

Hybrid không tự động an toàn hơn. Nó chỉ có lợi khi ranh giới dữ liệu, trách nhiệm và luồng kết nối được thiết kế rõ.

## 5. So sánh ba mô hình

| Tiêu chí | Self-hosted | Cloud/SaaS | Hybrid |
|---|---|---|---|
| Kiểm soát hạ tầng | Cao | Thấp hơn, theo phạm vi dịch vụ | Chia sẻ |
| Kiểm soát vị trí source/report | Có thể cao | Phụ thuộc region và kiến trúc dịch vụ | Có thể giữ một phần nội bộ |
| Tốc độ triển khai ban đầu | Thường chậm hơn | Thường nhanh hơn | Trung bình đến cao |
| Gánh nặng vận hành | Cao hơn cho đội nội bộ | Thấp hơn ở control plane | Chia sẻ nhưng phức tạp |
| Mở rộng capacity | Tổ chức lập kế hoạch | Nhà cung cấp quản lý theo dịch vụ | Cần phối hợp hai phía |
| Quyền tùy chỉnh | Thường rộng hơn | Phụ thuộc tính năng/gói | Tùy ranh giới |
| Nâng cấp | Tổ chức kiểm soát | Nhà cung cấp kiểm soát phần lớn | Phối hợp |
| Chi phí | Hạ tầng, nhân lực, license, support | Subscription/usage, integration, governance | Cộng chi phí hai môi trường |
| Phụ thuộc vendor | Tùy sản phẩm | Có thể cao | Có thể cao ở control plane |
| Phù hợp | Ràng buộc dữ liệu/hạ tầng chặt và có đội vận hành | Muốn giảm vận hành nền tảng và chấp nhận mô hình dịch vụ | Cần tách dữ liệu, workload hoặc mức nhạy cảm |

Bảng này chỉ mô tả xu hướng. Một sản phẩm SaaS có thể hỗ trợ private runner; một sản phẩm self-hosted có thể yêu cầu license theo LOC; một giải pháp hybrid có thể vẫn gửi source hoặc metadata ra cloud. Phải xác minh kiến trúc cụ thể trước khi kết luận.

## 6. Luồng dữ liệu và ranh giới tin cậy

Khi đánh giá công cụ, cần vẽ luồng dữ liệu thực tế từ repository đến nơi phân tích và lưu report.

Một luồng điển hình:

~~~mermaid
flowchart LR
    A[Git repository] --> B[CI pipeline]
    B --> C[Build and test]
    C --> D[Inspection runner]
    D --> E[Analyzer]
    E --> F[Findings and metrics]
    F --> G[Report storage]
    G --> H[Dashboard and PR status]
~~~

Với SaaS, analyzer hoặc một phần report flow có thể nằm ngoài mạng tổ chức. Với self-hosted, các thành phần có thể nằm trong private network. Với hybrid, runner và control plane có thể ở hai vùng khác nhau.

### 6.1. Dữ liệu cần phân loại

Không chỉ source code mới nhạy cảm. Những dữ liệu sau cũng cần xem xét:

- Source code và patch/diff.
- Tên repository, branch, commit và tác giả.
- Finding có chứa code snippet hoặc đường dẫn nội bộ.
- Stack trace và test output.
- Coverage, dependency tree và package metadata.
- Build log có thể chứa URL, username hoặc secret vô tình in ra.
- Artifact và binary.
- Quality profile, rule tùy chỉnh và cấu hình nội bộ.
- Dashboard portfolio và thông tin cấu trúc hệ thống.

Một finding có thể chứa đoạn code nhạy cảm ngay cả khi nền tảng chỉ gửi “report”. Cần kiểm tra payload thật, không chỉ tên loại dữ liệu trong tài liệu marketing.

### 6.2. Phân loại theo độ nhạy

Có thể chia thành:
- Public/open source.
- Internal.
- Confidential.
- Restricted/highly sensitive.

Mỗi mức cần chính sách về nơi xử lý, ai được truy cập, thời gian lưu, export và chia sẻ. Phân loại phải theo chính sách dữ liệu của tổ chức, không tự đặt một nhãn chung cho mọi repository.

### 6.3. Data flow inventory

Với mỗi loại dữ liệu, ghi:
- Nguồn tạo.
- Thành phần nhận.
- Vị trí xử lý.
- Vị trí lưu.
- Thời gian lưu.
- Người hoặc service account có quyền.
- Có được gửi đến bên thứ ba hay không.
- Cách xóa hoặc export.
- Bằng chứng audit.

Bảng này giúp security, legal và platform team đánh giá cùng một luồng dữ liệu.

## 7. Bảo mật, quyền riêng tư và tuân thủ

Công cụ inspection có thể đọc phần lớn repository và tạo report có nhiều thông tin nội bộ. Vì vậy, quyền truy cập và xử lý dữ liệu cần được xem như yêu cầu kiến trúc.

### 7.1. Mã hóa và bảo vệ dữ liệu

Cần xác minh:
- Mã hóa khi truyền giữa CI, runner, analyzer và report store.
- Mã hóa dữ liệu lưu trữ.
- Cơ chế quản lý key và quyền truy cập key.
- Cách backup và bảo vệ bản backup.
- Cách xóa dữ liệu khi hết retention.
- Có mã nguồn hoặc snippet được dùng cho mục đích khác không.
- Có cơ chế cô lập tenant hoặc project không.

Không nên suy luận rằng dữ liệu an toàn chỉ vì dịch vụ dùng HTTPS. Cần xem cả lưu trữ, backup, log, support access và export.

### 7.2. Data residency và jurisdiction

Nếu tổ chức có yêu cầu dữ liệu ở một khu vực cụ thể, cần xác minh:
- Region của control plane.
- Region của report storage.
- Nơi backup được lưu.
- Nơi xử lý support và telemetry.
- Dữ liệu có thể được chuyển qua vùng khác không.
- Subprocessor nào tham gia xử lý.
- Hợp đồng quy định gì về chuyển dữ liệu.

Chỉ chọn region trong giao diện không đủ nếu một phần backup hoặc support flow đi qua khu vực khác.

### 7.3. Retention và deletion

Cần xác định thời gian lưu của:
- Source snapshots.
- Analysis report.
- Finding history.
- Build logs.
- Test artifacts.
- Audit logs.
- Backup và disaster recovery copies.

Cũng cần biết khi xóa repository hoặc tài khoản:
- Dữ liệu nào được xóa ngay.
- Dữ liệu nào chờ hết retention.
- Backup được xóa theo chu kỳ nào.
- Có thể yêu cầu xóa theo hợp đồng không.
- Export có còn được giữ trong hệ thống nội bộ không.

### 7.4. Hợp đồng và đánh giá nhà cung cấp

Tùy yêu cầu tổ chức, cần review:
- Data processing agreement.
- Confidentiality và ownership của source/report.
- Subprocessor.
- Security assurance và báo cáo audit phù hợp.
- Incident notification.
- SLA và support commitments.
- Data retention và deletion.
- Business continuity/disaster recovery.
- Điều kiện chấm dứt dịch vụ và export dữ liệu.

Chứng nhận của nhà cung cấp là một phần bằng chứng, không thay thế đánh giá cấu hình và cách sử dụng thực tế.

## 8. Quản lý quyền truy cập

Công cụ inspection cần quyền đủ để phân tích repository và cập nhật status, nhưng không nên có quyền rộng hơn mục đích đó.

### 8.1. SSO và MFA

Ưu tiên tích hợp identity provider của tổ chức để:
- Quản lý danh tính tập trung.
- Áp dụng MFA.
- Tự động thu hồi quyền khi nhân sự rời tổ chức.
- Áp dụng chính sách truy cập theo nhóm.
- Giảm tài khoản local không được quản lý.

Cần có quy trình cho tài khoản khẩn cấp và tài khoản service riêng.

### 8.2. RBAC và least privilege

Phân vai có thể gồm:
- **Viewer:** xem report và dashboard.
- **Developer:** xem finding, tạo hoặc cập nhật trạng thái được phép.
- **Project maintainer:** cấu hình project và phạm vi.
- **Quality profile administrator:** quản lý rule/profile.
- **Platform administrator:** quản trị nền tảng.
- **Auditor:** đọc audit log và evidence.
- **Service account:** chạy scan hoặc cập nhật status qua API.

Tên role phụ thuộc sản phẩm. Cần kiểm tra permission thực tế của từng role, nhất là quyền export source, thay đổi gate hoặc suppress finding.

### 8.3. Quyền của service account và token

Token CI nên:
- Có scope tối thiểu.
- Chỉ truy cập project/repository cần thiết.
- Có thời hạn hoặc quy trình rotation.
- Được lưu trong secret manager.
- Không xuất hiện trong log hoặc build artifact.
- Có owner và audit trail.
- Bị thu hồi khi không còn dùng.

Không dùng một token quản trị toàn cục cho mọi repository nếu có thể cấp quyền theo project hoặc workload identity.

### 8.4. Review quyền định kỳ

Theo dõi:
- Người dùng không còn thuộc nhóm.
- Tài khoản dormant.
- Token quá hạn hoặc không rõ owner.
- Service account có quyền rộng.
- Role quản trị được cấp ngoài quy trình.
- Repository kết nối từ app integration nhưng không còn nhu cầu.

Quyền truy cập cần được xem xét cả khi tổ chức thay đổi team, repository ownership hoặc vendor integration.

## 9. Tích hợp với Git, CI và developer workflow

Một công cụ chỉ hữu ích khi phản hồi xuất hiện đúng nơi developer làm việc và không tạo rào cản không cần thiết.

### 9.1. Git hosting và PR

Kiểm tra khả năng:
- Nhận webhook khi push hoặc mở PR.
- Phân tích branch head và merge result.
- Gắn status với đúng commit SHA.
- Tạo inline comment hoặc summary.
- Phân biệt finding mới và finding cũ.
- Xử lý fork và repository private.
- Hỗ trợ merge queue nếu quy trình cần.

Cần kiểm tra quyền của Git App hoặc OAuth integration. Một ứng dụng yêu cầu quyền write rộng có thể không phù hợp nếu chỉ cần đọc source và ghi status check.

### 9.2. CI/CD

Xác minh:
- Có CLI, plugin hoặc API tích hợp phù hợp không.
- Runner có chạy trong private network không.
- Build có thể gửi report theo định dạng chuẩn không.
- Có hỗ trợ parallel scan và caching không.
- Pipeline có thể phân biệt scan failure với quality gate failure không.
- Artifact và report có gắn commit metadata không.
- Có thể chạy trên merge result và branch pipeline không.

Không nên đánh giá chỉ dựa vào demo trên một repository nhỏ. Hãy thử pipeline thực tế với workload và permission thật.

### 9.3. IDE và local feedback

IDE integration giúp developer sửa lỗi trước khi push. Cần xem:
- Plugin có hỗ trợ IDE và phiên bản đang dùng không.
- Rule local có đồng bộ với server profile không.
- Có chạy offline được không.
- Feedback có nhanh và ít gây nhiễu không.
- Có xử lý monorepo và nhiều build module không.
- Có yêu cầu gửi source ra dịch vụ bên ngoài không.

IDE feedback nên thống nhất với CI. Nếu rule khác nhau giữa local và server, developer có thể nhận cảnh báo không nhất quán.

### 9.4. API và export

API hữu ích cho:
- Dashboard portfolio.
- Đồng bộ issue với ticket system.
- Báo cáo theo module hoặc team.
- Quản lý exception.
- Export finding và history.
- Tích hợp với workflow nội bộ.

Cần kiểm tra rate limit, pagination, versioning, data schema, authentication, export completeness và khả năng truy xuất lịch sử.

## 10. Năng lực phân tích và chất lượng kết quả

Một công cụ có giao diện đẹp hoặc nhiều rule chưa chắc phù hợp với codebase cụ thể. Cần thử trên mã thật và đánh giá kết quả.

### 10.1. Language và framework coverage

Kiểm tra:
- Ngôn ngữ và phiên bản.
- Framework và thư viện chính.
- Build system.
- Monorepo và multi-module.
- Generated code.
- Custom framework hoặc wrapper nội bộ.
- Mã legacy.
- Dynamic language features.

Một công cụ hỗ trợ Java không đồng nghĩa hiểu đầy đủ framework và annotation của dự án. Cần thử những construct thực tế.

### 10.2. Chất lượng finding

Đánh giá:
- Finding có đúng vị trí không?
- Mô tả có giải thích được nguyên nhân không?
- Có false positive thường gặp không?
- Có bỏ sót lỗi đã biết không?
- Có phân biệt bug, vulnerability, hotspot và smell không?
- Có hỗ trợ baseline và new-code analysis không?
- Có giữ finding identity qua lần phân tích không?
- Có mapping hoặc export để migration không?

Nên chọn một tập finding đã biết trong codebase để làm reference trong PoC.

### 10.3. Metric consistency

Nếu công cụ cung cấp coverage, duplication và complexity, cần kiểm tra:
- Định nghĩa metric.
- Phạm vi source.
- Cách xử lý generated code.
- Công thức hoặc counter.
- Cách tính new code.
- Sự khác nhau giữa report toàn nhánh và PR.
- Thay đổi metric giữa phiên bản tool.

Không nên so sánh số coverage giữa hai công cụ nếu cách đếm và scope khác nhau mà chưa chuẩn hóa.

## 11. Khả năng mở rộng và hiệu năng

Nền tảng phải đáp ứng workload hiện tại và mức tăng trưởng dự kiến.

### 11.1. Workload cần đo

Thu thập:
- Số repository.
- Số developer và contributor.
- Số PR hoặc commit mỗi ngày.
- Số scan đồng thời.
- Kích thước repository.
- Số module và ngôn ngữ.
- Tỷ lệ full scan so với incremental/PR scan.
- Thời gian build và test.
- Lịch scan định kỳ.

Một repository lớn chạy full scan mỗi lần push có thể tạo workload khác hẳn nhiều repository nhỏ chạy diff analysis.

### 11.2. Hiệu năng cần đánh giá

- Queue time.
- Analysis duration.
- CPU và memory.
- Storage growth.
- Report upload/download time.
- API latency và rate limit.
- Số job đồng thời.
- Tỷ lệ timeout và retry.
- Thời gian developer nhận status cuối.

Nên xem P50, P95 và workload peak thay vì chỉ xem thời gian trung bình.

### 11.3. Capacity planning

Với self-hosted, cần lập kế hoạch worker, database, storage và network. Với SaaS, cần hiểu giới hạn concurrency, quota, rate limit và mức giá khi vượt quota. Với hybrid, cần kiểm tra cả capacity runner nội bộ lẫn giới hạn control plane.

Đừng chỉ thử ở tải trung bình. PR thường tăng theo đợt, chẳng hạn trước release hoặc sau khi nhiều team cùng cập nhật dependency.

## 12. Tính sẵn sàng, backup và phục hồi

Inspection có thể trở thành required check trong merge policy. Khi dịch vụ ngừng hoạt động, PR có thể bị chặn hoặc phải dùng quy trình khẩn cấp.

### 12.1. Availability và SLA

Cần xác minh:
- SLA có áp dụng cho tính năng thực sự cần không.
- Thời gian bảo trì và thông báo thay đổi.
- Cách thông báo incident.
- Support response time.
- Cơ chế retry hoặc queue khi service unavailable.
- Có thể dùng local scan trong lúc dịch vụ chính gặp sự cố không.

SLA không đồng nghĩa không có downtime. Nhóm vẫn cần quyết định cách pipeline phản ứng khi analyzer không thể trả kết quả.

### 12.2. Backup và restore

Với self-hosted hoặc thành phần stateful nội bộ, cần:
- Backup database và report store.
- Bảo vệ backup bằng quyền và encryption.
- Xác định retention.
- Thử restore định kỳ.
- Ghi lại RPO và RTO phù hợp.
- Kiểm tra tính nhất quán giữa database và object storage.

Với SaaS, cần hỏi nhà cung cấp về backup, recovery, retention, export và khả năng khôi phục dữ liệu khách hàng. Không nên giả định khách hàng có thể tự restore toàn bộ lịch sử.

### 12.3. Quy trình khi inspection unavailable

Có thể định nghĩa:
1. Phân biệt lỗi analyzer với lỗi code quality.
2. Retry có giới hạn khi lỗi tạm thời.
3. Thông báo trạng thái Error/Unavailable rõ ràng.
4. Chỉ định owner xử lý.
5. Có quy trình emergency waiver nếu tổ chức cho phép.
6. Ghi phạm vi, người phê duyệt, lý do và thời hạn waiver.
7. Chạy lại scan và cập nhật trạng thái sau khi phục hồi.

Không nên tự động bỏ qua security hoặc required checks mỗi khi service unavailable. Emergency path cần được quản trị và audit.

## 13. Tổng chi phí sở hữu (TCO)

Giá license chỉ là một phần chi phí. TCO cần tính toàn bộ chi phí để mua, triển khai, tích hợp, vận hành, bảo mật, hỗ trợ và rời bỏ giải pháp trong một khoảng thời gian.

Một mô hình tham khảo:

\[
TCO = L + I + P + S + G + M + E
\]

Trong đó:

- \(L\): license hoặc subscription.
- \(I\): infrastructure, compute, storage và network.
- \(P\): nhân lực triển khai và vận hành.
- \(S\): security, compliance và audit.
- \(G\): integration, migration và custom development.
- \(M\): maintenance, support và downtime cost.
- \(E\): exit, export và chuyển đổi nhà cung cấp.

Cần thống nhất thời hạn tính, ví dụ 3 năm hoặc 5 năm, và phân biệt chi phí một lần với chi phí định kỳ.

### 13.1. License và subscription

Giá có thể phụ thuộc vào:
- Số developer hoặc user.
- Số dòng mã (LOC).
- Số repository/project.
- Số lần scan hoặc analysis volume.
- Concurrency.
- Tính năng bảo mật nâng cao.
- Retention hoặc report history.
- Support tier.
- Môi trường hoặc tenant bổ sung.

Cần đọc cách đo billable usage. Ví dụ, license theo LOC có thể tính theo tổng codebase, mã mới hoặc cách khác; không nên tự giả định.

### 13.2. Infrastructure

Self-hosted có thể cần:
- Compute cho analyzer và runner.
- Database.
- Object storage.
- Backup storage.
- Network và load balancer.
- Logging/monitoring.
- Disaster recovery environment.
- Capacity dự phòng.

Hybrid có thể phải duy trì runner nội bộ trong khi vẫn trả subscription cloud.

### 13.3. Nhân lực vận hành

Chi phí nhân lực thường bị bỏ sót. Ước tính cần bao gồm:
- Setup ban đầu.
- Quản lý user và permission.
- Nâng cấp tool và plugin.
- Điều tra scan failure.
- Tuning rule và false positive.
- Quản lý baseline và exception.
- Hỗ trợ developer.
- Quản lý backup và restore.
- Security review và audit.
- Tích hợp CI và dashboard.

Có thể quy đổi effort theo giờ làm việc thực tế và chi phí đầy đủ của vai trò liên quan. Không chỉ tính thời gian administrator; platform engineer, security, developer và support cũng có thể tham gia.

### 13.4. Chi phí tích hợp và migration

Các khoản thường phát sinh:
- Viết pipeline template.
- Kết nối Git hosting và identity provider.
- Di chuyển project, profile và baseline.
- Mapping rule và finding ID.
- Export/import exception.
- Xây dashboard nội bộ.
- Đào tạo và cập nhật tài liệu.
- Chạy song song trong thời gian chuyển đổi.
- Xử lý chênh lệch kết quả giữa công cụ cũ và mới.

### 13.5. Chi phí downtime và gián đoạn workflow

Nếu inspection là required check, downtime có thể làm:
- PR bị chờ.
- Release bị trễ.
- Developer phải chạy lại pipeline.
- Platform team phải xử lý khẩn cấp.
- Nhóm phải dùng waiver và audit thủ công.

Không nhất thiết phải quy đổi mọi phút downtime thành tiền chính xác. Nhưng cần ghi nhận tác động vận hành để so sánh các phương án công bằng hơn.

## 14. So sánh chi phí theo kịch bản

Một ví dụ minh họa để phân biệt các nhóm chi phí:

| Nhóm chi phí trong 3 năm | Self-hosted | Cloud/SaaS | Hybrid |
|---|---|---|---|
| License/subscription | License và support | Subscription/usage | Subscription cộng license thành phần nội bộ nếu có |
| Hạ tầng | Cao hơn | Thấp hơn ở control plane | Trung bình |
| Nhân lực vận hành | Cao hơn | Thấp hơn nhưng vẫn cần admin/governance | Trung bình đến cao |
| Tích hợp | Tùy mức tùy chỉnh | Tùy connector và API | Thường cần thêm tích hợp luồng dữ liệu |
| Bảo mật/compliance | Tổ chức tự vận hành nhiều thành phần | Review nhà cung cấp và cấu hình tenant | Review cả hai vùng và kết nối |
| Downtime/DR | Tổ chức chịu trách nhiệm nhiều hơn | Phụ thuộc SLA và phương án vendor | Chia sẻ trách nhiệm |
| Exit/migration | Phụ thuộc định dạng và kiến trúc | Cần đánh giá export và lock-in | Có thể phức tạp hơn do hai môi trường |

Bảng không gán số tiền vì chi phí phụ thuộc sản phẩm, quy mô, nhân sự và hạ tầng. Khi lập business case, cần điền dữ liệu thực tế từ báo giá, workload và effort PoC.

### 14.1. Tính theo workload thực tế

Một ước tính có thể chia theo:
- Số repository.
- Số dòng mã thuộc phạm vi tính phí.
- Số PR/commit mỗi ngày.
- Số scan đồng thời.
- Số ngôn ngữ.
- Thời gian lưu report.
- Số user cần license.
- Số môi trường và tenant.
- Số runner và dung lượng cần thiết.

Dùng ba kịch bản:
- **Low:** tăng trưởng thấp và workload ổn định.
- **Expected:** mức tăng trưởng dự kiến.
- **High:** peak workload hoặc tăng trưởng nhanh.

So sánh chi phí và hiệu năng trong cả ba kịch bản. Phương án rẻ nhất ở hiện tại có thể đắt hơn khi vượt ngưỡng usage hoặc phải tăng nhân lực.

### 14.2. Chi phí trên một đơn vị công việc

Có thể theo dõi:
- Chi phí trên một repository được quản lý.
- Chi phí trên một developer.
- Chi phí trên một nghìn lượt analysis.
- Chi phí trên một PR được kiểm tra.
- Chi phí trên một giờ feedback được tiết kiệm.

Chỉ số này hữu ích khi hai phương án có quy mô khác nhau. Cần đảm bảo mẫu số tương đương: một scan full repository không tương đương một scan PR diff.

## 15. Vendor lock-in và khả năng chuyển đổi

Vendor lock-in xảy ra khi dữ liệu, workflow hoặc cấu hình phụ thuộc sâu vào một nền tảng khiến việc chuyển đổi trở nên tốn kém.

Các điểm dễ bị khóa:
- Finding ID và fingerprint riêng.
- Rule key và quality profile độc quyền.
- Baseline và exception chỉ lưu trong nền tảng.
- Dashboard và API schema riêng.
- CI workflow phụ thuộc plugin hoặc proprietary action.
- Lịch sử report không export đầy đủ.
- License và dữ liệu bị ràng buộc khi chấm dứt hợp đồng.

### 15.1. Cách giảm lock-in

- Giữ cấu hình build và pipeline trong version control.
- Lưu mapping giữa internal finding ID và external issue ID.
- Export finding, report và exception định kỳ.
- Dùng định dạng trao đổi hoặc API có tài liệu khi khả thi.
- Lưu metadata commit, tool version và profile revision.
- Tách business logic của CI khỏi một plugin độc quyền khi có thể.
- Version hóa rule mapping và quality policy nội bộ.
- Kiểm tra khả năng export trước khi ký hợp đồng.

Định dạng chuẩn như SARIF có thể giúp trao đổi một phần kết quả phân tích, nhưng không bảo đảm chuyển được toàn bộ lịch sử, workflow, baseline, cấu hình và semantics của nhà cung cấp. Cần thử export/import thực tế.

### 15.2. Exit plan

Một kế hoạch exit nên trả lời:
- Có thể export dữ liệu gì?
- Dữ liệu được export ở định dạng nào?
- Có thể giữ finding identity không?
- Baseline và exception có chuyển được không?
- API có giới hạn hoặc phí export không?
- Thời gian truy cập sau khi chấm dứt là bao lâu?
- Ai chịu trách nhiệm migration?
- Cần chạy song song bao lâu?
- Khi nào có thể ngừng hệ thống cũ?

Exit plan không chỉ dùng khi đổi vendor. Nó giúp tổ chức hiểu dữ liệu và workflow của mình có thể mang đi hay không.

## 16. Quy trình PoC để chọn công cụ

Proof of Concept (PoC) nên kiểm tra công cụ trên workload đại diện thay vì chỉ xem demo hoặc chạy một repository nhỏ.

### 16.1. Chọn mẫu đại diện

Chọn repository có:
- Ngôn ngữ và framework chính.
- Kích thước nhỏ, trung bình và lớn.
- Monorepo hoặc multi-module nếu có.
- Mã legacy.
- PR có nhiều thay đổi.
- Test và coverage report thực tế.
- Một số finding đã biết.
- Repository có yêu cầu bảo mật cao nếu thuộc phạm vi.

Không cần đưa toàn bộ tổ chức vào PoC. Một tập nhỏ nhưng đại diện tốt sẽ giúp phát hiện sớm giới hạn quan trọng.

### 16.2. Chuẩn bị dữ liệu tham chiếu

Tạo một tập reference:
- Bug đã biết.
- Security case đã được xác nhận.
- False positive thường gặp.
- Vùng có coverage/duplication/complexity đặc trưng.
- Module cần được scan.
- PR có thay đổi API hoặc dependency.
- Finding có trạng thái và lịch sử đã biết.

Tập tham chiếu giúp so sánh công cụ trên cùng điều kiện.

### 16.3. Tiêu chí thành công

Ví dụ tiêu chí:
- Phân tích được toàn bộ ngôn ngữ/module bắt buộc.
- Phát hiện các vấn đề tham chiếu quan trọng.
- False positive ở mức nhóm có thể xử lý.
- Tích hợp được PR status và CI.
- Report gắn đúng commit SHA.
- Scope và exclusion minh bạch.
- Thời gian feedback đáp ứng nhu cầu nhóm.
- Có API/export cần thiết.
- Permission model đáp ứng least privilege.
- Security/data flow được phê duyệt.
- TCO trong ngân sách ở kịch bản expected và high.

Tiêu chí cần được định lượng khi có thể và thống nhất trước khi chạy PoC để tránh thay đổi tiêu chuẩn sau khi biết kết quả.

### 16.4. Chạy cùng workload

Để so sánh công bằng:
1. Dùng cùng commit và source scope.
2. Dùng cùng test report nếu công cụ nhận coverage từ bên ngoài.
3. Ghi rõ tool/profile version.
4. Chạy cả branch head và PR/merge result nếu cần.
5. Đo queue time và analysis duration.
6. Kiểm tra finding đúng/sai bằng reference set.
7. Kiểm tra export và mapping.
8. Kiểm tra permission và audit.
9. Ước tính chi phí theo usage thực tế.
10. Ghi giới hạn và phần chưa kiểm chứng.

### 16.5. Không chỉ dựa vào demo của vendor

Demo thường dùng repository nhỏ, cấu hình thuận lợi và luồng tích hợp đã chuẩn bị. PoC cần kiểm tra:
- Repository thật.
- Network và proxy thật.
- Identity provider thật hoặc môi trường thử tương đương.
- Runner và CI thật.
- Policy và quyền thực tế.
- Workload peak mô phỏng.
- Trường hợp analyzer lỗi hoặc report upload thất bại.

## 17. Ma trận chấm điểm lựa chọn

Sau khi loại phương án vi phạm hard constraint, có thể dùng weighted scoring để so sánh phần còn lại.

Ví dụ trọng số:

| Tiêu chí | Trọng số minh họa |
|---|---:|
| Chất lượng phát hiện và language coverage | 20% |
| Security, data residency và access control | 20% |
| Tích hợp Git/CI/IDE | 15% |
| Reliability, performance và scale | 15% |
| TCO 3 năm | 15% |
| Reporting, API và khả năng export | 10% |
| Hỗ trợ và trải nghiệm vận hành | 5% |
| **Tổng** | **100%** |

Chấm từng tiêu chí theo thang thống nhất, ví dụ 1–5, với bằng chứng PoC. Điểm tổng:

\[
Score = \sum_{i=1}^{n} Weight_i \times Rating_i
\]

Nếu weight được ghi theo phần trăm, cần chuẩn hóa cách tính để điểm tổng dễ so sánh. Điểm số chỉ hỗ trợ quyết định; hard constraint và rủi ro không thể chấp nhận vẫn phải được xử lý riêng.

### 17.1. Ghi bằng chứng cho mỗi điểm

Không nên cho điểm 5 chỉ vì một tính năng xuất hiện trong brochure. Ghi:
- Tính năng đã thử.
- Repository/commit được dùng.
- Kết quả đo.
- Hạn chế.
- Tài liệu hoặc cam kết vendor.
- Người review.
- Mức độ tin cậy của kết luận.

Nếu chưa kiểm chứng, ghi “unknown” hoặc “pending” thay vì tự cho điểm trung bình.

## 18. Ví dụ quyết định theo bối cảnh

### 18.1. Tổ chức có mã nguồn nhạy cảm và đội platform mạnh

Self-hosted có thể phù hợp nếu tổ chức cần giữ source và report trong private network, có khả năng vận hành database, runner, backup và nâng cấp. TCO cần tính cả nhân lực platform và DR.

### 18.2. Nhóm nhỏ muốn có feedback nhanh

Cloud/SaaS có thể phù hợp nếu chính sách cho phép xử lý source/report ở region được hỗ trợ, chi phí license phù hợp và tích hợp Git/CI đáp ứng workflow. Cần vẫn cấu hình SSO, least privilege, retention và exit plan.

### 18.3. Tổ chức có repository ở nhiều mức nhạy cảm

Hybrid hoặc phân tầng theo repository có thể hợp lý. Repository restricted dùng runner/hạ tầng riêng; repository thông thường dùng dịch vụ cloud đã được phê duyệt. Cần quản lý profile và policy để kết quả vẫn nhất quán.

### 18.4. Nền tảng đã có CI và scanner nội bộ

Có thể tiếp tục dùng analyzer hiện tại nếu chất lượng finding, rule coverage và vận hành đáp ứng nhu cầu. Không nên thay công cụ chỉ vì một giải pháp mới có nhiều tính năng hơn. So sánh lợi ích tăng thêm với migration, training, integration và lock-in.

## 19. Kế hoạch triển khai sau khi chọn

Sau quyết định, nên triển khai theo giai đoạn để kiểm soát rủi ro.

1. **Thiết kế:** xác định kiến trúc, data flow, identity, role, runner và retention.
2. **Pilot:** áp dụng cho một số repository đại diện.
3. **Baseline:** tạo baseline, mapping rule và exception có kiểm soát.
4. **Integration:** chuẩn hóa CI template, PR status, IDE và report.
5. **Rollout:** mở rộng theo nhóm hoặc mức nhạy cảm.
6. **Operations:** thiết lập monitoring, support, backup và incident process.
7. **Review:** đánh giá TCO, feedback latency, false positive, scope và adoption sau một khoảng thời gian.

Không nên chuyển toàn bộ repository cùng lúc nếu chưa xác minh khả năng scale và mapping. Chạy song song một giai đoạn có thể giúp đối chiếu kết quả, nhưng cần có ngày kết thúc và tiêu chí ngừng công cụ cũ.

## 20. Checklist trước khi chọn công cụ

- [ ] Yêu cầu kỹ thuật, quy trình và hard constraints đã được ghi rõ.
- [ ] Đã xác định repository, ngôn ngữ, framework và workload đại diện.
- [ ] Đã so sánh self-hosted, cloud và hybrid theo trách nhiệm thực tế.
- [ ] Đã vẽ luồng source, diff, report, log và metadata.
- [ ] Đã phân loại dữ liệu và xác minh data residency.
- [ ] Đã review encryption, retention, deletion và backup.
- [ ] SSO, MFA, RBAC và least privilege đáp ứng yêu cầu.
- [ ] Token và service account có owner, scope và rotation.
- [ ] Git, PR, merge result, CI và IDE integration đã được thử.
- [ ] Analyzer hỗ trợ đúng ngôn ngữ, framework và build system.
- [ ] Chất lượng finding được đánh giá bằng reference set.
- [ ] Coverage, duplication và complexity có định nghĩa rõ.
- [ ] Scope, exclusion và report freshness có thể kiểm chứng.
- [ ] Performance được thử ở workload bình thường và peak.
- [ ] SLA, support, backup và disaster recovery đã được xem xét.
- [ ] TCO gồm license, infrastructure, people, security, integration và exit.
- [ ] Có dự báo low, expected và high cho chi phí.
- [ ] API, export, baseline, finding history và exception có thể chuyển đổi.
- [ ] Vendor lock-in và exit plan đã được đánh giá.
- [ ] PoC dùng cùng workload và tiêu chí đã thống nhất.
- [ ] Hard constraint được kiểm tra trước weighted score.
- [ ] Có owner và kế hoạch rollout, vận hành, review sau triển khai.

Chọn công cụ continuous inspection là quyết định về kỹ thuật, dữ liệu, vận hành và tài chính. Self-hosted tăng quyền kiểm soát nhưng đòi hỏi đội ngũ vận hành; cloud giảm gánh nặng quản trị nền tảng nhưng cần đánh giá dữ liệu, quyền truy cập, giới hạn dịch vụ và phụ thuộc nhà cung cấp; hybrid có thể cân bằng hai phía nhưng làm tăng độ phức tạp tích hợp. Khi bắt đầu từ hard constraints, hiểu rõ data flow, áp dụng least privilege, tính TCO đầy đủ và chạy PoC trên workload đại diện, tổ chức có thể chọn giải pháp đáp ứng nhu cầu hiện tại mà vẫn kiểm soát được chi phí, rủi ro và khả năng chuyển đổi trong tương lai.

