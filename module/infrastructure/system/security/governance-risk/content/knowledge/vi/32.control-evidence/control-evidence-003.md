# Evidence source

Evidence source (nguồn bằng chứng) là hệ thống, quy trình, con người, thiết bị hoặc bên thứ ba tạo ra, lưu giữ hay cung cấp thông tin dùng để chứng minh một hoạt động kiểm soát đã được thiết kế, triển khai và vận hành như thế nào. Nguồn bằng chứng có thể là nền tảng IAM, hệ thống quản lý thay đổi, nhật ký cloud, ticket xử lý, biên bản phê duyệt, camera kiểm soát ra vào, báo cáo nhà cung cấp hoặc xác nhận của người có trách nhiệm.

Trong quản trị rủi ro an toàn thông tin, bằng chứng giúp tổ chức kiểm tra liệu control có thực sự hoạt động, bao phủ đúng phạm vi và tạo ra kết quả mong muốn hay không. Một hồ sơ chỉ ghi “đã bật MFA” hoặc “đã rà soát quyền” chưa đủ để chứng minh hiệu lực. Người đánh giá cần biết thông tin được lấy từ đâu, nguồn có đáng tin cậy không, dữ liệu bao phủ khoảng thời gian và đối tượng nào, ai thu thập, có bị thay đổi hay thiếu sót không và kết luận được hỗ trợ bởi bằng chứng nào.

Đối với SECURITY_GOVERNANCE_RISK, nguồn bằng chứng cần được liên kết với control objective, risk scenario, control owner, tài sản, kỳ thực hiện và quyết định quản trị. Việc quản lý nguồn có hệ thống giúp giảm phụ thuộc vào ảnh chụp hoặc xác nhận thủ công, hỗ trợ đánh giá rủi ro còn lại, giải trình với lãnh đạo và cung cấp hồ sơ có thể truy xuất khi kiểm toán hoặc điều tra.

## 1. Evidence source là gì?

Evidence source là nơi phát sinh hoặc lưu giữ thông tin có thể được dùng để xác minh một nhận định về kiểm soát. Nguồn có thể trực tiếp tạo ra bằng chứng, cung cấp dữ liệu đầu vào hoặc xác nhận một hoạt động đã diễn ra.

Ví dụ, với kiểm soát yêu cầu phê duyệt trước khi thay đổi cấu hình production:

- Hệ thống quản lý thay đổi là nguồn ghi nhận yêu cầu, người đề xuất, người phê duyệt và thời điểm.
- Pipeline triển khai là nguồn ghi nhận artifact, lần chạy, kết quả và thời điểm phát hành.
- Hệ thống quản lý danh tính có thể xác minh người phê duyệt có đúng quyền hay không.
- Nhật ký cloud hoặc hệ thống đích có thể xác nhận cấu hình thực tế đã thay đổi.
- Quy trình và tiêu chuẩn thay đổi cung cấp tiêu chí để đánh giá sự tuân thủ.

Không nguồn đơn lẻ nào nhất thiết chứng minh toàn bộ control. Người đánh giá có thể cần kết hợp nhiều nguồn để xác nhận yêu cầu đã được phê duyệt, người thực hiện đúng thẩm quyền, thay đổi đã được triển khai và không có đường triển khai ngoài quy trình.

### 1.1. Phân biệt source, evidence artifact và evidence repository

Ba khái niệm thường bị dùng lẫn nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Evidence source – Nguồn bằng chứng | Hệ thống, quy trình, người hoặc bên tạo/cung cấp thông tin | IAM, HRIS, ticketing, SIEM, nhà cung cấp, nhân viên kiểm soát |
| Evidence artifact – Vật chứng/tệp bằng chứng | Bản ghi, tài liệu, log, báo cáo hoặc dữ liệu cụ thể được thu thập | Báo cáo tài khoản đặc quyền tại ngày chốt, ticket đã phê duyệt, log đăng nhập |
| Evidence repository – Kho bằng chứng | Nơi lưu trữ có kiểm soát các artifact và metadata | GRC platform, kho tài liệu có phân quyền, hệ thống lưu trữ log |

Ví dụ, hệ thống IAM là source; báo cáo danh sách tài khoản và lịch sử cấp quyền là artifact; kho bằng chứng của GRC là repository. Việc lưu một tệp vào repository không làm cho tệp đó tự động đáng tin cậy. Cần biết nguồn gốc và cách thu thập của nó.

### 1.2. Bằng chứng không đồng nghĩa với tài liệu

Bằng chứng có thể là dữ liệu có cấu trúc, sự kiện hệ thống, kết quả truy vấn, cấu hình, bản ghi giao dịch, quan sát trực tiếp hoặc lời xác nhận. Một tài liệu mô tả quy trình chứng minh tổ chức đã định nghĩa cách làm, nhưng không nhất thiết chứng minh quy trình đã được thực hiện. Ngược lại, log cho thấy một sự kiện xảy ra nhưng có thể không giải thích mục tiêu, thẩm quyền hoặc lý do của sự kiện đó.

## 2. Tại sao cần xác định nguồn bằng chứng?

Nếu không biết nguồn nào là nguồn chuẩn cho từng loại thông tin, các đơn vị có thể sử dụng dữ liệu khác nhau để chứng minh cùng một control. Điều này tạo ra báo cáo thiếu nhất quán, khó kiểm tra và khó tái lập.

Quản lý evidence source giúp:

- Xác định nguồn nào có thẩm quyền đối với từng trường dữ liệu hoặc sự kiện.
- Chứng minh control được thực hiện đúng thời điểm, đúng phạm vi và đúng người.
- Kiểm tra tính đầy đủ của population trước khi lấy mẫu.
- Phát hiện nguồn bị lỗi, cấu hình sai, thiếu log hoặc có nguy cơ bị chỉnh sửa.
- Giảm việc thu thập thủ công và lặp lại cùng một dữ liệu.
- Tạo liên kết giữa risk register, control register, incident, audit finding và quyết định.
- Hỗ trợ truy xuất nhanh khi cần kiểm toán, điều tra hoặc đánh giá lại rủi ro.
- Bảo đảm bằng chứng nhạy cảm được bảo vệ và chỉ chia sẻ cho người có nhu cầu.

### 2.1. Nguồn sai có thể dẫn đến kết luận sai

Giả sử control yêu cầu thu hồi tài khoản khi nhân viên nghỉ việc. Nhóm đánh giá chỉ lấy danh sách tài khoản đang hoạt động từ IAM mà không đối chiếu với nguồn nhân sự. Danh sách IAM có thể đầy đủ theo góc nhìn hệ thống, nhưng không cho biết những tài khoản nào thuộc người đã nghỉ. Nếu nguồn HR không được cập nhật hoặc tích hợp bị lỗi, kiểm tra chỉ dựa vào IAM có thể bỏ sót chính vấn đề cần phát hiện.

Do đó, cần xác định nguồn chuẩn cho sự kiện nhân sự và nguồn ghi nhận trạng thái tài khoản, sau đó đối chiếu hai nguồn với nhau.

## 3. Các nhóm nguồn bằng chứng

Nguồn bằng chứng có thể được phân loại theo cách tạo thông tin, chủ sở hữu và mức độ độc lập. Việc phân loại giúp lựa chọn phương pháp thu thập và đánh giá độ tin cậy phù hợp.

### 3.1. Nguồn hệ thống và công nghệ

Đây là các nền tảng tự động tạo hoặc lưu dữ liệu trong quá trình vận hành.

| Nhóm nguồn | Dữ liệu có thể cung cấp | Control thường liên quan |
|---|---|---|
| IAM / Directory / SSO | Tài khoản, nhóm quyền, xác thực, thay đổi quyền, phiên đăng nhập | Quản lý danh tính, MFA, least privilege, offboarding |
| HRIS / hệ thống nhân sự | Tuyển dụng, chuyển vị trí, nghỉ việc, trạng thái nhân sự | Joiner-mover-leaver, thu hồi quyền |
| ITSM / ticketing | Yêu cầu, phê duyệt, phân công, thời hạn, kết quả xử lý | Quản lý thay đổi, incident, access request |
| CI/CD và source control | Commit, pull request, phê duyệt, build, triển khai, artifact | Secure SDLC, code review, release management |
| Cloud control plane | Cấu hình tài nguyên, policy, quyền, hoạt động quản trị | Cloud security, configuration management, privileged access |
| SIEM / logging platform | Sự kiện, cảnh báo, truy vấn, trạng thái xử lý | Giám sát, phát hiện, ứng phó |
| Endpoint / EDR / MDM | Trạng thái thiết bị, mã hóa, agent, policy và sự kiện endpoint | Endpoint protection, device compliance |
| Backup / recovery platform | Kết quả job, bản sao, lịch sử restore, lỗi và cảnh báo | Backup, recovery, resilience |
| Database / application audit | Truy cập dữ liệu, thay đổi bản ghi, giao dịch và hành động ứng dụng | Data access, segregation, transaction control |
| DLP / email security | Quy tắc, sự kiện chia sẻ, cảnh báo và hành động chặn | Data protection, email security |

### 3.2. Nguồn quy trình và tài liệu

- Chính sách, tiêu chuẩn và quy trình được phê duyệt.
- Biên bản họp, quyết định và hồ sơ phê duyệt.
- Checklist kiểm tra, biểu mẫu rà soát và kết quả tự đánh giá.
- Hồ sơ đào tạo, xác nhận tham gia và đánh giá sau đào tạo.
- Hồ sơ quản lý thay đổi, mua sắm, hợp đồng và nghiệm thu.
- Kế hoạch ứng phó, kết quả diễn tập và biên bản khắc phục.

Nhóm này thường cung cấp bằng chứng về ý định, thẩm quyền, tiêu chí và hoạt động có yếu tố con người. Cần xác minh phiên bản, người phê duyệt, ngày hiệu lực và phạm vi áp dụng.

### 3.3. Nguồn con người

Con người có thể cung cấp xác nhận, giải thích hoặc quan sát trực tiếp. Ví dụ gồm phỏng vấn control owner, xác nhận của data owner, quan sát nhân viên thực hiện quy trình hoặc walkthrough một giao dịch.

Thông tin từ con người có giá trị để hiểu bối cảnh và cách hoạt động thực tế, nhưng cần xem xét khả năng nhớ sai, hiểu khác nhau hoặc xác nhận mà không có căn cứ. Khi kết luận quan trọng, nên đối chiếu với hồ sơ hệ thống, tài liệu hoặc quan sát độc lập.

### 3.4. Nguồn vật lý và môi trường

- Hệ thống kiểm soát ra vào và nhật ký thẻ.
- Camera, cảm biến hoặc hệ thống cảnh báo vật lý.
- Sổ giao nhận thiết bị và hồ sơ kiểm kê.
- Biên bản kiểm tra phòng máy, tủ rack hoặc khu vực hạn chế.
- Hồ sơ bảo trì nguồn điện, điều hòa và phòng cháy.

Nguồn vật lý có thể chứa dữ liệu nhạy cảm như hình ảnh cá nhân, lịch trình và vị trí. Cần giới hạn phạm vi thu thập, quyền truy cập và thời hạn lưu giữ.

### 3.5. Nguồn bên thứ ba

Nguồn bên thứ ba có thể gồm báo cáo assurance, chứng nhận, kết quả kiểm thử, SLA report, hồ sơ sự cố, xác nhận kiểm soát hoặc dữ liệu do nhà cung cấp xuất ra.

Khi sử dụng, cần xác định:

- Đơn vị phát hành và phạm vi trách nhiệm của đơn vị đó.
- Kỳ báo cáo và hệ thống/dịch vụ được bao phủ.
- Tiêu chí, phương pháp và giới hạn của đánh giá.
- Các ngoại lệ, phát hiện, carve-out hoặc dịch vụ phụ thuộc.
- Mức độ phù hợp với control của tổ chức.
- Bằng chứng bổ sung mà khách hàng vẫn phải tự thu thập.

Không nên coi một chứng nhận hoặc báo cáo của nhà cung cấp là bằng chứng tự động cho mọi cấu hình, mọi khu vực hoặc mọi trách nhiệm thuộc khách hàng. Cần đọc phạm vi và xác định phần tổ chức tự vận hành.

## 4. Phân biệt nguồn sơ cấp, nguồn thứ cấp và nguồn độc lập

Một nguồn sơ cấp thường ghi nhận trực tiếp sự kiện hoặc hoạt động. Nguồn thứ cấp có thể tổng hợp, diễn giải hoặc sao chép thông tin từ nguồn khác. Tính độc lập là một chiều đánh giá khác: người tạo bằng chứng có độc lập với hoạt động được kiểm tra hay không.

| Loại | Đặc điểm | Ví dụ | Lưu ý |
|---|---|---|---|
| Primary source – Nguồn sơ cấp | Ghi nhận trực tiếp sự kiện hoặc trạng thái | Log gốc từ IAM, ticket gốc, nhật ký cloud | Cần kiểm tra cấu hình, quyền quản trị và tính toàn vẹn của nguồn |
| Secondary source – Nguồn thứ cấp | Tổng hợp hoặc diễn giải từ một hay nhiều nguồn | Dashboard, báo cáo tổng hợp, bảng tính do nhóm vận hành lập | Cần truy ngược nguồn đầu vào và quy tắc biến đổi |
| Independent source – Nguồn độc lập | Được tạo bởi bên hoặc chức năng không trực tiếp thực hiện control | Báo cáo kiểm tra độc lập, xác nhận assurance phù hợp | Cần kiểm tra phạm vi, tính độc lập và kỳ đánh giá |
| Self-reported source – Tự xác nhận | Người thực hiện hoặc owner tự báo cáo kết quả | Checklist tự đánh giá, email xác nhận | Nên đối chiếu với bằng chứng hỗ trợ khi rủi ro trọng yếu |

Một báo cáo có thể là nguồn thứ cấp nhưng vẫn hữu ích nếu phương pháp tổng hợp rõ, dữ liệu đầu vào đáng tin cậy và có thể truy ngược. Một log gốc cũng không tự động đáng tin cậy nếu người có quyền cao có thể sửa hoặc xóa log mà không để lại dấu vết.

## 5. Tiêu chí đánh giá độ tin cậy của evidence source

Nguồn bằng chứng cần được đánh giá theo mục đích sử dụng. Không có một thứ hạng cố định áp dụng cho mọi trường hợp. Các tiêu chí sau giúp xác định liệu nguồn có đủ đáng tin cậy để hỗ trợ kết luận hay không.

| Tiêu chí | Câu hỏi kiểm tra | Dấu hiệu cần lưu ý |
|---|---|---|
| Authority – Thẩm quyền | Nguồn có được tổ chức xác định là nguồn chuẩn cho dữ liệu này không? | Dữ liệu lấy từ bản sao cá nhân hoặc hệ thống không chính thức |
| Authenticity – Tính xác thực | Có xác định được nguồn phát sinh và người/hệ thống tạo dữ liệu không? | Không rõ ai tạo tệp hoặc tệp không có metadata nguồn |
| Integrity – Tính toàn vẹn | Dữ liệu có được bảo vệ khỏi sửa đổi hoặc xóa trái phép không? | Người vận hành control có thể sửa log mà không có audit trail |
| Completeness – Tính đầy đủ | Nguồn có bao phủ toàn bộ đối tượng và khoảng thời gian cần kiểm tra không? | Thiếu tài khoản dịch vụ, vùng cloud hoặc ngày nghỉ |
| Accuracy – Tính chính xác | Trường dữ liệu có phản ánh đúng thực tế không? | Sai múi giờ, trạng thái lỗi thời hoặc mapping sai ID |
| Relevance – Tính liên quan | Dữ liệu có chứng minh đúng control objective không? | Tài liệu mô tả chính sách nhưng không chứng minh việc thực hiện |
| Timeliness – Tính kịp thời | Dữ liệu có thuộc đúng kỳ và được cập nhật đủ nhanh không? | Báo cáo cũ hoặc snapshot trước khi thay đổi |
| Traceability – Khả năng truy vết | Có thể truy về nguồn gốc, truy vấn, người thu thập và biến đổi không? | Chỉ có ảnh chụp hoặc bảng tổng hợp không rõ cách tạo |
| Reproducibility – Khả năng tái lập | Người khác có thể chạy lại truy vấn hoặc tái tạo kết quả không? | Không lưu filter, query, tham số hoặc phiên bản |
| Independence – Tính độc lập | Người tạo bằng chứng có độc lập với hoạt động được đánh giá không? | Owner tự xác nhận mà không có kiểm tra chéo |

### 5.1. Độ tin cậy phụ thuộc vào cách sử dụng

Một nguồn có thể phù hợp để theo dõi vận hành nhưng chưa đủ cho kết luận assurance. Ví dụ, dashboard cập nhật liên tục có thể giúp nhóm SOC ưu tiên cảnh báo, nhưng nếu dashboard đã lọc bỏ một số loại sự kiện và không lưu dữ liệu gốc, nó có thể không đủ để xác minh toàn bộ population trong kỳ kiểm toán.

### 5.2. Đánh giá nguồn trước khi thu thập

Trước khi dựa vào nguồn, cần hỏi ai sở hữu, ai quản trị, ai có thể sửa dữ liệu, cách cấu hình logging, cách đồng bộ thời gian, thời hạn lưu giữ và cách xuất dữ liệu. Nếu nguồn có điểm yếu, cần bổ sung nguồn độc lập hoặc mô tả giới hạn trong kết luận.

## 6. Liên kết nguồn bằng chứng với control objective

Nguồn bằng chứng nên được lựa chọn từ control objective và hoạt động thực tế, không bắt đầu bằng việc thu thập mọi báo cáo sẵn có.

### 6.1. Xây dựng evidence mapping

Một bảng mapping có thể gồm:

| Trường | Nội dung |
|---|---|
| Control ID | Mã định danh control |
| Control objective | Kết quả kiểm soát cần đạt |
| Control activity | Hoạt động được thực hiện |
| Evidence requirement | Nhận định cần chứng minh |
| Evidence source | Hệ thống, quy trình, người hoặc bên thứ ba |
| Evidence artifact | Bản ghi hoặc tệp cần thu thập |
| Scope / population | Đối tượng và khoảng thời gian |
| Frequency | Tần suất tạo hoặc thu thập bằng chứng |
| Owner / operator | Người chịu trách nhiệm và người thu thập |
| Validation method | Cách xác minh nguồn và dữ liệu |
| Repository / retention | Nơi lưu và thời hạn lưu |
| Linked risk / asset | Risk ID, asset ID hoặc dịch vụ liên quan |

### 6.2. Ví dụ mapping cho kiểm soát MFA

**Control objective:** Tài khoản truy cập từ xa vào môi trường production phải sử dụng xác thực đa yếu tố.

| Nhận định cần chứng minh | Nguồn | Artifact | Cách xác minh |
|---|---|---|---|
| Population tài khoản thuộc phạm vi đầy đủ | IAM và inventory ứng dụng | Danh sách tài khoản, ứng dụng và loại tài khoản | Đối chiếu với danh mục hệ thống, tài khoản dịch vụ và tài khoản nhà cung cấp |
| Chính sách MFA được cấu hình | IAM / IdP | Export policy, scope và điều kiện áp dụng | Kiểm tra cấu hình và các nhóm bị loại trừ |
| MFA được thực thi | Log xác thực | Sự kiện đăng nhập, phương thức xác thực, kết quả | Lấy mẫu theo tài khoản, ứng dụng và thời gian |
| Ngoại lệ được phê duyệt | GRC / exception register | Hồ sơ ngoại lệ, thời hạn và control bù trừ | Đối chiếu người phê duyệt và ngày hết hạn |
| Sai lệch được xử lý | ITSM / IAM | Ticket khắc phục, thu hồi hoặc điều chỉnh policy | Kiểm tra thời gian phát hiện, người xử lý và kết quả |

Một ảnh chụp cấu hình MFA chỉ chứng minh một trạng thái tại thời điểm chụp. Để chứng minh control hoạt động trong cả kỳ, cần kết hợp cấu hình, population, log xác thực, ngoại lệ và bằng chứng xử lý sai lệch.

## 7. Quy trình xác định và thu thập nguồn bằng chứng

Quy trình thống nhất giúp giảm việc thu thập thiếu phạm vi, sử dụng sai phiên bản hoặc không thể truy xuất nguồn gốc.

```mermaid
flowchart TD
    A[Xác định control objective và assertion] --> B[Xác định dữ liệu cần chứng minh]
    B --> C[Chọn evidence source phù hợp]
    C --> D[Đánh giá thẩm quyền và độ tin cậy nguồn]
    D --> E[Định nghĩa population, kỳ và phương pháp thu thập]
    E --> F[Thu thập artifact và metadata]
    F --> G[Kiểm tra tính đầy đủ, xác thực và toàn vẹn]
    G --> H{Bằng chứng đủ tin cậy?}
    H -->|Có| I[Lưu repository và liên kết control/risk]
    H -->|Không| J[Bổ sung nguồn hoặc ghi nhận giới hạn]
    J --> C
    I --> K[Đánh giá, kết luận và lưu lịch sử]
```

### 7.1. Bước 1 – Xác định nhận định cần chứng minh

Viết rõ điều cần xác minh, chẳng hạn “mọi thay đổi production đều có phê duyệt trước triển khai” hoặc “mọi tài khoản đặc quyền được rà soát trong kỳ”. Nhận định phải có phạm vi và khoảng thời gian cụ thể.

### 7.2. Bước 2 – Xác định dữ liệu cần có

Liệt kê các trường hoặc sự kiện cần kiểm tra: ID, người thực hiện, người phê duyệt, thời điểm, trạng thái, tài sản, kết quả và ngoại lệ. Nếu cần kiểm tra toàn bộ population, phải xác định nguồn có cung cấp danh sách đầy đủ hay không.

### 7.3. Bước 3 – Chọn nguồn có thẩm quyền

Ưu tiên nguồn hệ thống hoặc quy trình được tổ chức xác định là nguồn chuẩn cho dữ liệu cần chứng minh. Khi có nhiều nguồn, ghi rõ nguồn nào là nguồn gốc và nguồn nào là đối chiếu. Không mặc định hệ thống mới hơn hoặc dashboard tiện lợi hơn là nguồn chuẩn.

### 7.4. Bước 4 – Đánh giá độ tin cậy và giới hạn

Kiểm tra quyền quản trị, cấu hình, logging, đồng bộ thời gian, retention, khả năng chỉnh sửa, phạm vi và phương pháp xuất. Ghi nhận điểm yếu hoặc dữ liệu không thể xác minh.

### 7.5. Bước 5 – Xác định population và kỳ

Population là toàn bộ đối tượng có thể thuộc phạm vi kiểm tra, ví dụ mọi tài khoản đặc quyền, mọi thay đổi production hoặc mọi lần chạy backup trong kỳ. Cần xác định tiêu chí lọc, ngày chốt và các trường hợp loại trừ.

### 7.6. Bước 6 – Thu thập artifact và metadata

Thu thập dữ liệu qua phương thức được phê duyệt. Lưu truy vấn, filter, tham số, thời gian xuất, người thực hiện, phiên bản nguồn và số lượng bản ghi. Với dữ liệu tự động, cần giữ metadata cho phép tái tạo kết quả.

### 7.7. Bước 7 – Xác minh và đối chiếu

Kiểm tra tính đầy đủ, xác thực, toàn vẹn và liên quan. Có thể đối chiếu với nguồn độc lập, lấy mẫu giao dịch, chạy lại truy vấn hoặc xác minh trực tiếp trên hệ thống gốc.

### 7.8. Bước 8 – Lưu trữ và liên kết

Lưu artifact trong repository có phân quyền, retention và audit trail. Liên kết với Control ID, Risk ID, Asset ID, kỳ kiểm tra và kết quả đánh giá.

### 7.9. Bước 9 – Đánh giá giới hạn và kết luận

Nếu nguồn không đầy đủ hoặc không đáng tin cậy, không nên diễn giải kết quả như thể đã kiểm tra toàn bộ. Nêu rõ giới hạn, tác động đến kết luận, bằng chứng bổ sung cần thiết và người chịu trách nhiệm khắc phục.

## 8. Quản lý metadata và truy xuất nguồn gốc

Metadata giúp người khác hiểu bằng chứng được tạo ra như thế nào và có thể tái lập hay không. Một evidence artifact nên đi kèm các thông tin sau:

| Metadata | Nội dung |
|---|---|
| Evidence ID | Mã định danh duy nhất |
| Source ID / source name | Mã và tên nguồn bằng chứng |
| Source owner | Đơn vị hoặc người sở hữu nguồn |
| System / environment | Hệ thống, tenant, region hoặc môi trường liên quan |
| Control ID / Risk ID | Control và risk được hỗ trợ |
| Collection purpose | Nhận định hoặc mục tiêu kiểm tra |
| Population / scope | Đối tượng, tiêu chí lọc và kỳ |
| Query / export method | Truy vấn, API, report hoặc phương pháp thu thập |
| Collected by / at | Người thu thập và thời điểm |
| Source timestamp | Thời điểm sự kiện trong nguồn |
| Time zone / clock context | Múi giờ và thông tin đồng bộ thời gian |
| Record count / size | Số bản ghi hoặc kích thước artifact |
| Format / version | Định dạng và phiên bản dữ liệu |
| Integrity reference | Hash hoặc cơ chế kiểm tra toàn vẹn nếu phù hợp |
| Validation result | Kết quả xác minh và đối chiếu |
| Repository location | Vị trí lưu có kiểm soát |
| Retention / disposal date | Thời hạn lưu và thời điểm xử lý theo chính sách |

### 8.1. Lưu truy vấn và tiêu chí lọc

Nếu báo cáo được tạo từ truy vấn, cần lưu câu truy vấn hoặc mô tả filter, khoảng thời gian, nguồn dữ liệu, điều kiện loại trừ và phiên bản. Nếu chỉ lưu file kết quả mà không lưu cách tạo, người khác khó xác minh có bản ghi nào bị bỏ sót.

### 8.2. Đồng bộ thời gian

Khi đối chiếu nhiều nguồn, timestamp có thể khác nhau do múi giờ, độ trễ hoặc đồng hồ hệ thống không đồng bộ. Cần xác định timestamp nào biểu thị thời điểm sự kiện, thời điểm hệ thống nhận sự kiện hay thời điểm log được ghi. Với sự cố hoặc giao dịch quan trọng, khác biệt thời gian có thể ảnh hưởng đến kết luận về thứ tự sự kiện.

### 8.3. Hash và kiểm tra toàn vẹn

Hash có thể giúp phát hiện tệp thay đổi sau khi thu thập nếu giá trị hash ban đầu được lưu trong một nơi đáng tin cậy. Tuy nhiên, hash không chứng minh nội dung ban đầu là chính xác, đầy đủ hoặc được tạo từ nguồn hợp lệ. Nó chỉ hỗ trợ kiểm tra tính nhất quán của nội dung so với thời điểm tạo hash.

## 9. Bảo toàn bằng chứng và chain of custody

Với bằng chứng có khả năng phục vụ điều tra sự cố, tranh chấp hoặc quyết định quan trọng, cần quản lý quá trình tiếp nhận, chuyển giao, truy cập và lưu giữ. Chain of custody (chuỗi quản lý chứng cứ) ghi nhận ai đã kiểm soát bằng chứng, vào thời điểm nào, thực hiện thao tác gì và bằng chứng được bảo vệ ra sao.

Các thông tin nên ghi nhận:

- Mã bằng chứng và mô tả nội dung.
- Nguồn, thiết bị hoặc hệ thống phát sinh.
- Người thu thập, thời điểm, phương pháp và công cụ sử dụng.
- Giá trị hash hoặc dấu kiểm tra toàn vẹn nếu phù hợp.
- Người tiếp nhận và mỗi lần chuyển giao.
- Các lần truy cập, sao chép, phân tích hoặc biến đổi.
- Vị trí lưu trữ, quyền truy cập và điều kiện bảo quản.
- Lý do, thẩm quyền và thời điểm tiêu hủy khi hết thời hạn.

### 9.1. Bản gốc và bản làm việc

Khi cần giữ nguyên dữ liệu gốc, nên bảo quản bản thu thập ban đầu ở chế độ chỉ đọc hoặc cơ chế phù hợp; thực hiện phân tích trên bản sao làm việc. Ghi nhận mọi thao tác biến đổi như giải nén, chuyển định dạng, lọc hoặc ẩn dữ liệu. Không chỉnh sửa bản gốc để làm thuận tiện cho báo cáo.

### 9.2. Không phải mọi bằng chứng đều cần quy trình pháp chứng

Mức độ bảo toàn cần tương xứng với mục đích và rủi ro. Báo cáo rà soát quyền hằng tháng có thể cần metadata, quyền truy cập và lịch sử thay đổi. Dữ liệu liên quan đến sự cố nghiêm trọng hoặc tranh chấp có thể cần quy trình bảo toàn chặt hơn, người xử lý chuyên trách và hướng dẫn pháp lý. Tổ chức nên xác định tiêu chí kích hoạt quy trình chain of custody.

## 10. Bảo vệ nguồn và kho bằng chứng

Nguồn bằng chứng và repository có thể chứa thông tin rất nhạy cảm: tài khoản, cấu hình, điểm yếu, dữ liệu khách hàng, nhật ký truy cập hoặc hồ sơ nhân sự. Nếu bị truy cập trái phép hoặc sửa đổi, chúng có thể gây thiệt hại và làm mất khả năng chứng minh control.

Các biện pháp nên xem xét:

- Phân loại nguồn và artifact theo mức nhạy cảm.
- Cấp quyền theo vai trò và nguyên tắc need-to-know.
- Tách quyền quản trị nguồn khỏi quyền thu thập hoặc đánh giá bằng chứng khi phù hợp.
- Ghi log truy cập, xuất, sửa, xóa và chia sẻ.
- Bảo vệ dữ liệu khi truyền, lưu trữ và sao lưu.
- Hạn chế tải xuống và tạo bản sao không kiểm soát.
- Sử dụng kho có audit trail và cơ chế bảo vệ tính toàn vẹn.
- Đặt retention và disposal theo mục đích, nghĩa vụ và chính sách.
- Kiểm tra quyền truy cập của nhà cung cấp hoặc bên xử lý dữ liệu.
- Có phương án khi nguồn hoặc repository bị gián đoạn, mất dữ liệu hoặc bị xâm phạm.

Không nên thu thập nhiều dữ liệu hơn mức cần thiết. Nếu bằng chứng chứa dữ liệu cá nhân hoặc bí mật kinh doanh, cần cân nhắc che/mask trường không cần thiết và giới hạn người nhận báo cáo.

## 11. Giới hạn và rủi ro của từng loại nguồn

Mỗi loại nguồn có điểm mạnh và giới hạn riêng. Việc hiểu giới hạn giúp tránh kết luận quá mức.

| Nguồn | Điểm mạnh | Giới hạn/rủi ro | Kiểm tra bổ sung |
|---|---|---|---|
| System log | Ghi nhận sự kiện theo thời gian và có thể tự động | Có thể thiếu log, sai thời gian, bị lọc hoặc sửa | Kiểm tra cấu hình, quyền quản trị, retention và nguồn đồng bộ |
| Dashboard | Tổng hợp nhanh, hỗ trợ theo dõi xu hướng | Có thể ẩn bản ghi, dùng cache hoặc sai logic tổng hợp | Truy ngược query, filter và dữ liệu gốc |
| Screenshot | Dễ quan sát trạng thái tại một thời điểm | Khó chứng minh nguồn, population và tính liên tục; có thể chỉnh sửa | Đối chiếu hệ thống gốc, metadata và báo cáo xuất |
| Email approval | Thể hiện trao đổi hoặc quyết định | Khó kiểm tra quyền, ngữ cảnh, phiên bản và thay đổi sau phê duyệt | Liên kết ticket, danh tính người duyệt và bản nội dung được duyệt |
| Spreadsheet | Linh hoạt, dễ tổng hợp và phân tích | Dễ sửa, trùng, sai công thức hoặc mất lịch sử | Bảo vệ file, kiểm tra công thức, nguồn đầu vào và audit trail |
| Interview / attestation | Giải thích quy trình và bối cảnh | Phụ thuộc trí nhớ, nhận thức và tính độc lập | Đối chiếu với hồ sơ thực tế và quan sát |
| Vendor report | Có thể cung cấp assurance độc lập về dịch vụ | Có giới hạn phạm vi, kỳ, ngoại lệ và trách nhiệm khách hàng | Đọc phạm vi, carve-out, complementary user controls và gap |
| Physical access record | Ghi nhận sự kiện ra vào | Có thể thiếu người đi cùng, thẻ dùng chung hoặc vùng không được ghi nhận | Đối chiếu danh sách nhân sự, camera và quy trình khách |

### 11.1. Ảnh chụp màn hình không phải bằng chứng mặc định đủ mạnh

Ảnh chụp có thể hữu ích để minh họa cấu hình hoặc kết quả tại một thời điểm. Tuy nhiên, ảnh thường không cho biết dữ liệu được lấy từ môi trường nào, ai chụp, có bộ lọc nào, có bao nhiêu đối tượng bị bỏ qua và trạng thái đó có duy trì trong cả kỳ hay không. Khi có thể, nên dùng export có metadata, log gốc hoặc truy vấn có thể tái lập và dùng ảnh như bằng chứng bổ trợ.

### 11.2. Tự xác nhận cần được kiểm chứng theo mức rủi ro

Owner có thể xác nhận control đã thực hiện, nhưng xác nhận đơn lẻ có thể không đủ với control trọng yếu. Cần bổ sung hồ sơ hệ thống, kiểm tra mẫu, xác nhận độc lập hoặc walkthrough tùy mức rủi ro và mục đích đánh giá.

## 12. Ví dụ nguồn bằng chứng theo từng control

| Control | Nguồn chính | Artifact điển hình | Nguồn đối chiếu |
|---|---|---|---|
| Joiner-mover-leaver | HRIS và IAM | Sự kiện nhân sự, danh sách tài khoản, log thu hồi quyền | Ticket ITSM, xác nhận quản lý, danh sách ứng dụng |
| Privileged access review | PAM / IAM | Danh sách tài khoản, quyền, phê duyệt và kết quả rà soát | CMDB, HRIS, ticket thu hồi |
| Change management | ITSM và CI/CD | Change request, phê duyệt, build/deploy log | Cloud audit log, source control, kiểm thử |
| Vulnerability remediation | Scanner và ITSM | Kết quả scan, ticket, bằng chứng vá và rescan | Asset inventory, threat advisory, change record |
| Backup and restore | Backup platform | Job status, bản sao, restore test và lỗi | Inventory, monitoring, DR exercise report |
| Data loss prevention | DLP / email security | Policy, alert, hành động chặn và exception | Email gateway, case management, data classification |
| Security awareness | LMS / HRIS | Danh sách học, kết quả đánh giá và ngày hoàn thành | Danh sách nhân viên, onboarding record |
| Physical access | Access control system | Nhật ký thẻ, quyền khu vực và danh sách khách | HRIS, visitor log, camera theo chính sách |
| Third-party assurance | Nhà cung cấp / procurement | Báo cáo assurance, chứng nhận, SLA report | Hợp đồng, due diligence, service inventory |

Nguồn chính và nguồn đối chiếu cần được xác định theo kiến trúc và trách nhiệm thực tế của tổ chức. Không nên mặc định mọi tổ chức sử dụng cùng một hệ thống hoặc cùng một nguồn chuẩn.

## 13. Vai trò và trách nhiệm quản lý nguồn bằng chứng

| Vai trò | Trách nhiệm |
|---|---|
| Control owner | Xác định bằng chứng cần có để chứng minh control và duy trì hoạt động tạo bằng chứng |
| Source owner | Bảo đảm nguồn dữ liệu hoạt động, được cấu hình và bảo vệ phù hợp |
| Evidence collector | Thu thập đúng phạm vi, lưu metadata và tuân thủ quy trình |
| Evidence custodian | Quản lý lưu trữ, quyền truy cập, retention và tính toàn vẹn của artifact |
| Risk owner | Sử dụng kết quả để đánh giá risk và xác nhận giới hạn có ảnh hưởng đến quyết định |
| GRC / Risk management | Duy trì evidence mapping, tiêu chuẩn, lịch thu thập và báo cáo khoảng trống |
| Information Security / IT | Bảo vệ nguồn kỹ thuật, logging, quyền quản trị và tích hợp dữ liệu |
| Legal / Privacy / Compliance | Tư vấn nghĩa vụ, giới hạn thu thập, lưu giữ, chia sẻ và sử dụng dữ liệu |
| Internal Audit / Assurance | Đánh giá độc lập tính phù hợp và độ tin cậy của bằng chứng theo phạm vi được giao |

### 13.1. Ma trận RACI tham khảo

| Hoạt động | Control owner | Source owner | Collector / custodian | GRC | Legal / Privacy | Assurance |
|---|---|---|---|---|---|---|
| Xác định evidence requirement | A/R | C | C | R/C | C | I |
| Đăng ký nguồn chuẩn | C | A/R | C | R | I | I |
| Cấu hình và bảo vệ nguồn | C | A/R | I | C | C | I |
| Thu thập artifact | A | C | R | C | I | I |
| Kiểm tra metadata và tính toàn vẹn | C | C | A/R | C | I | I |
| Lưu trữ và retention | I | C | A/R | C | C | I |
| Đánh giá độ tin cậy | C | C | R | A/R theo phương pháp | C | C |
| Rà soát độc lập | I | I | C | C | I | A/R |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Ma trận cần điều chỉnh theo mô hình tổ chức; mỗi hoạt động phải có một vai trò chịu trách nhiệm cuối cùng rõ ràng.

## 14. Quản lý danh mục evidence source

Tổ chức có thể duy trì một source register để biết nguồn nào đang được sử dụng, owner là ai và nguồn hỗ trợ những control nào.

Các trường tham khảo:

| Trường | Nội dung |
|---|---|
| Source ID | Mã định danh duy nhất |
| Source name / type | Tên nguồn và nhóm nguồn |
| Source owner | Đơn vị hoặc vai trò sở hữu |
| System / location | Hệ thống, tenant, khu vực hoặc vị trí |
| Data domain | Miền dữ liệu được cung cấp |
| Linked controls | Control ID được hỗ trợ |
| Linked risks / assets | Risk ID và Asset ID liên quan |
| Authoritative fields | Trường dữ liệu mà nguồn được xác định là nguồn chuẩn |
| Collection method | API, report, query, export, observation hoặc attestation |
| Update / generation frequency | Tần suất tạo hoặc cập nhật dữ liệu |
| Retention | Thời gian lưu tại nguồn |
| Access model | Vai trò có thể xem, xuất hoặc quản trị |
| Integrity safeguards | Audit trail, immutable storage, hash hoặc cơ chế khác |
| Known limitations | Điểm mù, dữ liệu thiếu, giới hạn kỳ hoặc phụ thuộc |
| Review date | Ngày đánh giá nguồn gần nhất |
| Status | Active, degraded, retired hoặc trạng thái được định nghĩa |

### 14.1. Rà soát danh mục nguồn

Rà soát khi hệ thống thay đổi, chuyển nhà cung cấp, thay đổi cấu hình logging, thay đổi quyền quản trị, retention hoặc phương thức xuất. Nếu nguồn bị ngừng, cần xác định nguồn thay thế, thời gian chuyển đổi và cách bảo đảm bằng chứng lịch sử vẫn truy xuất được.

### 14.2. Nguồn bị suy giảm hoặc gián đoạn

Nếu nguồn không ghi log, thiếu dữ liệu hoặc không thể xuất trong kỳ, cần ghi nhận khoảng trống và đánh giá ảnh hưởng đến kết luận control. Có thể dùng nguồn thay thế hoặc thủ tục bù trừ, nhưng phải chứng minh nguồn thay thế có thể hỗ trợ cùng nhận định. Không nên âm thầm thay nguồn mà không cập nhật mapping và đánh giá lại.

## 15. Tự động hóa thu thập bằng chứng

Tự động hóa có thể giảm thao tác thủ công, tăng tính nhất quán và hỗ trợ thu thập thường xuyên. Tuy nhiên, tích hợp tự động cũng có thể tạo ra điểm lỗi hoặc tạo ra dữ liệu sai ở quy mô lớn.

### 15.1. Các bước tự động hóa

1. Xác định control và evidence requirement có cấu trúc rõ.
2. Xác định API hoặc cơ chế export được phép từ source.
3. Xác thực danh tính và quyền truy cập của collector.
4. Thiết lập lịch hoặc trigger thu thập.
5. Lưu query, filter, timestamp và metadata.
6. Kiểm tra số lượng, schema, tính toàn vẹn và lỗi kết nối.
7. Liên kết artifact với Control ID, kỳ và population.
8. Gửi cảnh báo khi dữ liệu thiếu, sai định dạng hoặc không đến đúng hạn.
9. Theo dõi phiên bản tích hợp và kiểm thử sau thay đổi.

### 15.2. Kiểm soát đối với pipeline evidence

Pipeline thu thập cũng là một hệ thống cần quản trị. Cần phân quyền service account, bảo vệ secret, ghi log, kiểm soát thay đổi, giới hạn dữ liệu, kiểm thử lỗi và có người chịu trách nhiệm. Nếu pipeline lấy sai tenant hoặc sai khoảng thời gian, kết quả có thể trông đầy đủ nhưng không chứng minh đúng control.

### 15.3. Xác minh dữ liệu sau tự động hóa

Không nên coi API response thành công là bằng chứng dữ liệu đầy đủ. Cần kiểm tra pagination, rate limit, lỗi từng phần, bộ lọc mặc định, schema thay đổi, dữ liệu trễ và bản ghi bị xóa. Có thể đối chiếu số lượng với báo cáo nguồn hoặc chạy kiểm tra mẫu trực tiếp trên hệ thống gốc.

## 16. Ví dụ thực tế: thu thập bằng chứng rà soát quyền truy cập CRM

Một doanh nghiệp dùng CRM để lưu dữ liệu khách hàng. Kiểm soát yêu cầu owner rà soát quyền truy cập theo lịch, xác nhận quyền còn phù hợp và tạo ticket thu hồi quyền không cần thiết.

### 16.1. Xác định nhận định cần chứng minh

“Trong kỳ đánh giá, toàn bộ tài khoản người dùng và tài khoản đặc quyền thuộc phạm vi CRM production đã được rà soát bởi owner có thẩm quyền; các quyền không còn phù hợp được xử lý theo thời hạn quy định.”

### 16.2. Xác định nguồn

| Nguồn | Vai trò | Artifact |
|---|---|---|
| IAM / CRM | Nguồn danh sách tài khoản và quyền | Export account, role, permission và trạng thái |
| HRIS | Nguồn trạng thái nhân sự | Danh sách nhân viên, bộ phận, vai trò và trạng thái làm việc |
| Vendor management | Nguồn trạng thái nhà cung cấp | Danh sách hợp đồng và tài khoản bên thứ ba |
| GRC / workflow | Nguồn phê duyệt rà soát | Hồ sơ review, xác nhận của owner và thời điểm |
| ITSM | Nguồn xử lý sai lệch | Ticket thu hồi hoặc điều chỉnh quyền |

### 16.3. Thu thập và đối chiếu

Collector lấy population từ CRM/IAM tại ngày chốt, đối chiếu với HRIS và danh sách nhà cung cấp để phát hiện tài khoản không có quan hệ còn hiệu lực. Hồ sơ review cho biết owner đã xem danh sách và quyết định giữ, sửa hoặc thu hồi quyền. Ticket chứng minh các sai lệch được xử lý.

Nhóm đánh giá kiểm tra số lượng tài khoản trước và sau rà soát, tài khoản đặc quyền, tài khoản dịch vụ, các trường hợp ngoại lệ và thời gian xử lý. Nếu một nhóm tài khoản không xuất hiện trong báo cáo IAM, cần xác định nguồn khác hoặc ghi nhận population chưa đầy đủ.

### 16.4. Kết luận có giới hạn

Nếu báo cáo IAM bao phủ nhân viên nhưng không bao phủ tài khoản nhà cung cấp, kết luận chỉ có thể áp dụng cho phạm vi đã xác minh. Không nên khẳng định toàn bộ CRM đã được rà soát. Cần bổ sung nguồn vendor management, xác minh tài khoản bên thứ ba và cập nhật evidence mapping.

## 17. Sai lầm thường gặp

- **Nhầm repository với source:** tệp đã được lưu không chứng minh nguồn gốc đáng tin cậy.
- **Dùng ảnh chụp làm bằng chứng duy nhất:** không chứng minh population, kỳ hoặc tính liên tục.
- **Dùng dashboard mà không truy ngược:** bỏ qua filter, logic tổng hợp và dữ liệu bị loại.
- **Tin log tuyệt đối:** không kiểm tra cấu hình, quyền sửa, retention và đồng bộ thời gian.
- **Không xác định nguồn chuẩn:** các đơn vị dùng dữ liệu khác nhau cho cùng một control.
- **Không lưu query và metadata:** không thể tái lập cách tạo artifact.
- **Không đối chiếu population:** báo cáo có vẻ đầy đủ nhưng thiếu tài khoản, vùng hoặc nhà cung cấp.
- **Dùng xác nhận thay cho bằng chứng:** owner xác nhận hoàn thành nhưng không có hồ sơ hỗ trợ.
- **Coi báo cáo nhà cung cấp bao phủ mọi trách nhiệm:** bỏ qua phạm vi, ngoại lệ và phần khách hàng phải kiểm soát.
- **Không bảo vệ bằng chứng:** dữ liệu nhạy cảm bị chia sẻ hoặc sửa đổi trái phép.
- **Không ghi giới hạn:** kết luận vượt quá phạm vi mà nguồn có thể chứng minh.
- **Không rà soát nguồn sau thay đổi:** tích hợp hỏng hoặc cấu hình logging thay đổi mà mapping vẫn giữ nguyên.

## 18. Tự kiểm tra chất lượng evidence source

Khi lựa chọn hoặc sử dụng một nguồn bằng chứng, hãy tự hỏi:

- Nguồn có liên quan trực tiếp đến control objective và nhận định cần chứng minh không?
- Nguồn có được xác định là nguồn chuẩn cho dữ liệu cần dùng không?
- Ai sở hữu, ai quản trị và ai có thể thay đổi dữ liệu?
- Nguồn có bao phủ đầy đủ population, hệ thống, tenant, region và kỳ không?
- Timestamp, múi giờ và độ trễ dữ liệu đã được hiểu rõ chưa?
- Có lưu query, filter, phương thức export và metadata không?
- Có thể xác minh tính xác thực, toàn vẹn và khả năng tái lập không?
- Có nguồn đối chiếu hoặc kiểm tra độc lập khi cần không?
- Artifact có được liên kết với Control ID, Risk ID, Asset ID và kỳ đánh giá không?
- Quyền truy cập, retention và disposal có phù hợp không?
- Có chain of custody khi mục đích hoặc mức rủi ro yêu cầu không?
- Giới hạn của nguồn có được ghi nhận và phản ánh trong kết luận không?

## 19. Bài tập áp dụng

Một tổ chức cần chứng minh kiểm soát thay đổi cấu hình production được thực hiện đúng. Nhóm vận hành cung cấp một bảng tính liệt kê 25 thay đổi trong tháng và một số ảnh chụp màn hình ticket. Hệ thống CI/CD có log triển khai, ITSM có change request và phê duyệt, còn cloud platform lưu audit log. Bảng tính do chính nhóm vận hành lập và không có liên kết trực tiếp đến nguồn dữ liệu.

Hãy thực hiện:

1. Xác định nhận định cần chứng minh và population cần kiểm tra.
2. Phân loại source, artifact và repository trong tình huống.
3. Đánh giá giới hạn của bảng tính và ảnh chụp màn hình.
4. Chọn nguồn chính và nguồn đối chiếu cho yêu cầu, phê duyệt, triển khai và trạng thái cấu hình.
5. Xác định metadata cần lưu để có thể tái lập danh sách 25 thay đổi.
6. Đề xuất cách đối chiếu ITSM, CI/CD và cloud audit log để phát hiện thay đổi không có ticket.
7. Nêu cách bảo vệ bằng chứng và phân quyền người thu thập.
8. Viết kết luận phù hợp nếu một số thay đổi không có log hoặc không thể truy ngược nguồn.

Một phương án tốt cần kiểm tra nguồn gốc của population, đối chiếu độc lập các bước trong quy trình và nêu rõ giới hạn của dữ liệu. Không nên kết luận toàn bộ control hiệu quả chỉ dựa trên bảng tính do chính nhóm vận hành tạo.

Evidence source là nền tảng để chứng minh hoạt động kiểm soát có thực sự diễn ra và đạt mục tiêu hay không. Khi tổ chức xác định nguồn chuẩn, đánh giá độ tin cậy, thu thập đúng phạm vi, lưu metadata, bảo toàn tính toàn vẹn và liên kết artifact với control cùng risk, kết luận quản trị sẽ có căn cứ và có thể truy xuất. Nguồn bằng chứng cần được quản lý như một phần của control framework, bởi một nguồn thiếu tin cậy hoặc không đầy đủ có thể làm sai lệch đánh giá rủi ro dù quy trình thu thập đã được thực hiện đầy đủ về hình thức.
