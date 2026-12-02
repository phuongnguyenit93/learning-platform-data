# Tách dữ liệu nhận diện khỏi dữ liệu nghiệp vụ

Một nền tảng học tập lưu bảng `student_records` chứa `full_name`, `email`, `phone`, `date_of_birth`, `school`, `course_id`, `quiz_score`, `attendance`, `support_note` và `learning_risk_score`. Nhóm phân tích muốn tính tỷ lệ hoàn thành khóa học, nhưng truy vấn thường xuất toàn bộ bảng, kể cả thông tin liên hệ. Hệ thống gợi ý khóa học lại sao chép email vào feature store; nhân viên hỗ trợ tra cứu kết quả bằng tên; một CSV trao đổi với đối tác dùng `email_hash` làm khóa định danh. Nếu một bản sao bị lộ, kẻ xấu có thể liên kết trực tiếp danh tính với quá trình học, điểm và hành vi.

Một hướng thiết kế là **tách dữ liệu nhận diện** (*identity data*) khỏi **dữ liệu nghiệp vụ** (*business/domain data*), chỉ giữ khóa tham chiếu đủ dùng, đặt quyền truy cập và luồng nối danh tính phía sau một điểm kiểm soát. Đây là biện pháp **giảm liên kết không cần thiết**, thường là một thành phần của *pseudonymization*, giúp thực hiện giảm dữ liệu theo mục đích, kiểm soát chia sẻ, quản lý thời hạn và hạn chế hậu quả khi lộ một kho. **Nó không mặc nhiên tạo ra dữ liệu ẩn danh**: nếu còn bảng ánh xạ, khóa nối hoặc các thuộc tính đủ đặc trưng để nhận diện, dữ liệu vẫn có thể là dữ liệu cá nhân.

Bài học thuộc chương **Pseudonymization và anonymization** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung đặt kỹ thuật tách dữ liệu trong bức tranh quyền riêng tư từ thiết kế, thu thập tối thiểu, mục đích xử lý, thông báo, consent và lựa chọn, quyền chủ thể, quản lý bên thứ ba, lưu giữ, xóa/hủy, đánh giá tác động và trách nhiệm giải trình. **Thiết kế đúng không chỉ là chia bảng**, mà phải bảo vệ cả **khóa nối, quyền nối, cách xử lý dữ liệu dẫn xuất, bản sao, log, backup và những truy vấn có thể suy ra danh tính**.

> **Thông điệp xuyên suốt:** *Tách thuộc tính nhận diện khỏi nghiệp vụ → thu nhỏ nơi có thể thấy cả hai → kiểm soát phép nối theo mục đích và thẩm quyền → kiểm thử khả năng liên kết/tái định danh → duy trì quyền của chủ thể và vòng đời dữ liệu*. Nếu kỹ sư chỉ tạo hai bảng nhưng mọi dịch vụ cùng có quyền `JOIN` không giới hạn, mục tiêu giảm khả năng liên kết có thể thất bại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **identifier trực tiếp, identifier gián tiếp, thuộc tính nhạy cảm, dữ liệu nghiệp vụ, metadata, token, pseudonym và dữ liệu ẩn danh thực sự**.
2. Giải thích tại sao tách bảng hoặc băm email **không tự** làm dữ liệu ẩn danh; hiểu khả năng tái nhận diện khi có dữ liệu bổ trợ hoặc khóa nối.
3. Thiết kế mô hình **Identity Vault / Subject Registry / Domain Data Store / Linking Service** theo mục đích, tenant và vai trò.
4. Quyết định những dịch vụ nào cần danh tính trực tiếp và những dịch vụ nào chỉ cần **opaque, scoped subject reference** hoặc thống kê tổng hợp.
5. Chọn khóa tham chiếu tránh email/số điện thoại làm PK, tránh ID toàn cục dễ liên kết và hạn chế phân biệt sai khi một người dùng nhiều tài khoản/tenant.
6. Hiểu **tokenization, keyed HMAC, random mapping, encryption, hashing**: phạm vi, tính khả nghịch, rủi ro và yêu cầu quản trị khóa/lookup.
7. Thiết kế authorization tại điểm giải tham chiếu, kiểm soát JOIN, query, export, BI, log và quyền của processor.
8. Dựng luồng đăng ký, học vụ, chăm sóc học viên, gửi thông báo, phân tích thống kê, chứng chỉ và AI mà **chỉ dịch vụ thực sự cần** mới có tên/email.
9. Xử lý DSAR, yêu cầu sửa/xóa/hạn chế, rút đồng ý, thay đổi email, account merge/split, dữ liệu nhiều người và legal hold mà không làm mất mapping cần thiết.
10. Lập **dataflow, threat model, bằng chứng/giám sát, retention và bộ kiểm thử** để nhận diện tái liên kết không được phép.

## 2. Dữ liệu nhận diện, nghiệp vụ và khả năng liên kết

| Nhóm | Ví dụ | Vì sao đáng chú ý |
| --- | --- | --- |
| Định danh trực tiếp | Tên, email, số điện thoại, mã định danh cá nhân, ảnh khuôn mặt khi nhận diện được | Có thể xác định hoặc liên hệ chủ thể trực tiếp trong ngữ cảnh |
| Định danh hệ thống | Account ID, SSO subject, cookie ID, device ID, IP, student ID | Có thể liên kết với một người qua hệ thống hoặc dữ liệu bổ trợ |
| Định danh gián tiếp | Tổ hợp trường, lớp hiếm, mã bưu chính, ngày sinh, thời gian học | Có thể xác định người khi ghép với nguồn khác |
| Dữ liệu nghiệp vụ | Enrollment, bài nộp, điểm, tiến độ, chứng chỉ, yêu cầu hỗ trợ | Có thể là dữ liệu cá nhân nếu gắn hoặc suy ra chủ thể |
| Dữ liệu nhạy cảm | Dữ liệu sức khỏe, một số chi tiết học tập/hồ sơ thuộc nhóm theo luật | Cần kiểm tra pháp luật và rủi ro theo ngữ cảnh |
| Dữ liệu quan hệ | Người học–lớp, người học–phụ huynh, bài nhóm–thành viên | Khi join có thể bộc lộ nhiều người |
| Metadata | Log, timestamp, lịch sử sửa, thiết bị, vị trí truy cập | Có thể đủ đặc trưng để suy ra danh tính |
| Dữ liệu suy luận | Rủi ro bỏ học, năng lực dự đoán, phân loại hành vi | Không thành vô danh chỉ vì được mô hình tạo ra |
| Token/pseudonym | UUID ngẫu nhiên, mã HMAC, ID ánh xạ | Có thể tái liên kết qua bảng khóa, key hoặc join |
| Tổng hợp/ẩn danh đủ điều kiện | Thống kê không thể quy về cá nhân theo đánh giá ngữ cảnh | Phải kiểm tra kích thước nhóm, dữ liệu bổ trợ, khả năng suy luận |

### 2.1. “Nghiệp vụ” không có nghĩa “phi cá nhân”

Một bản ghi `score=96, course=AdvancedCryptography, date=2026-11-01` không chứa email nhưng có thể quy về một học viên nếu chỉ một người học lớp đó trong kỳ. **Sự phân loại phụ thuộc cách liên kết và khả năng nhận diện hợp lý**, không chỉ tên cột hoặc việc người đọc trực tiếp có biết tên hay không.

### 2.2. Tách nhằm giảm khả năng truy cập đồng thời

Mục tiêu thực dụng là **người làm việc với điểm không được mặc nhiên thấy số điện thoại**, và **dịch vụ gửi email không cần toàn bộ lịch sử bài làm**. Thực hiện đúng sẽ giảm bề mặt lộ thông tin và giảm rủi ro dùng sai mục đích; tuy nhiên dữ liệu vẫn cần chính sách, kiểm soát quyền và đánh giá quyền riêng tư.

## 3. Phân biệt pseudonymization và anonymization

**Pseudonymization** là xử lý khiến dữ liệu cá nhân không thể quy trực tiếp cho một chủ thể cụ thể **nếu không dùng thêm thông tin**, với điều kiện thông tin bổ sung đó được giữ riêng và có biện pháp kỹ thuật/tổ chức để ngăn việc quy về người khi không được phép. Trong ngữ cảnh GDPR, định nghĩa nằm ở **Điều 4(5)**.

**Anonymization** nhằm tạo thông tin không còn liên quan tới một cá nhân đã xác định hoặc có thể xác định theo tiêu chí pháp lý liên quan. Theo **Recital 26 GDPR**, cần xét phương tiện mà controller hoặc người khác **có khả năng hợp lý sử dụng** để nhận diện, bao gồm khả năng phân biệt/cá thể hóa; đánh giá có tính ngữ cảnh, công nghệ, chi phí, thời gian và khả năng dữ liệu bổ trợ. Không có mẹo đổi tên cột nào bảo đảm ẩn danh trong mọi tình huống.

| Tiêu chí | Dữ liệu pseudonymized | Dữ liệu được đánh giá ẩn danh |
| --- | --- | --- |
| Tham chiếu chủ thể | Còn token/đường nối có kiểm soát | Không còn khả năng quy về người theo tiêu chí áp dụng và đánh giá thực |
| Có thể nhận diện khi bổ sung khóa? | Thường có, nếu truy cập mapping/key | Không thể suy luận như vậy trong mô hình đánh giá |
| Khả năng thực hiện DSAR theo ID | Có thể qua dịch vụ nối đáng tin | Thường không thể tìm riêng người nếu thật sự ẩn danh |
| GDPR có thể áp dụng? | **Vẫn là dữ liệu cá nhân** khi còn xác định được | Thông tin thực sự ẩn danh theo Recital 26 nằm ngoài phạm vi GDPR |
| Rủi ro kết hợp dữ liệu | Cao nếu token chung hoặc thuộc tính hiếm | Vẫn phải đánh giá disclosure/linkability, không giả định bằng khẩu hiệu |
| Ví dụ | Bảng điểm dùng `subject_ref`, vault lưu mapping | Báo cáo tổng hợp đạt tiêu chí đánh giá cụ thể, không thể suy ra học viên |

**Chia thành hai cơ sở dữ liệu và đặt một khóa nối `learner_ref` chỉ là một phần của pseudonymization khi có kiểm soát thật.** Nếu analyst có cả hai quyền, hoặc dataset chứa những tổ hợp thuộc tính hiếm xác định được người, không nên gọi là ẩn danh.

## 4. Những điều tách dữ liệu không tự giải quyết

1. Người có quyền ở cả hai kho vẫn có thể ghép tên với điểm.
2. ID toàn cục có thể liên kết hoạt động một người trên nhiều tenant/sản phẩm.
3. Khóa HMAC dùng chung cho mọi đối tác tạo khả năng ghép dữ liệu giữa các bên.
4. Nhóm dữ liệu có một người khiến ngay cả bảng không có ID cũng có thể tiết lộ.
5. Tên nằm trong free text hoặc file bài nộp không biến mất khi chuyển cột `full_name`.
6. Logs, event payload, cache, search index hoặc backup có thể lưu cả profile và kết quả.
7. Bên nhận có thêm nguồn công khai để suy ra token đang thuộc ai.
8. Hệ thống IAM có lỗi cấp quyền rộng, dẫn đến một dịch vụ được cả vault và domain DB.
9. Cơ chế quên/xóa bị hỏng do mất mapping, khiến không tìm được dữ liệu cần xử lý quyền.
10. Tách dữ liệu không hợp thức hóa một mục đích mới hoặc thời hạn giữ dài hơn.
11. Ciphertext mã hóa có thể vẫn là dữ liệu cá nhân dưới quyền truy cập khóa.
12. Truy vấn thống kê lặp lại có thể làm lộ dữ liệu từng người qua **differencing attacks**.
13. Export tạm có thể chứa dataset đã join, vô hiệu hóa sự phân tách ở nguồn.
14. Một token ngẫu nhiên không loại mọi rủi ro inference hoặc linkability.

**Tách dữ liệu là kiểm soát giảm thiểu rủi ro**, cần kết hợp phân quyền, đánh giá ngữ cảnh, logging tối thiểu, data minimization, kiểm thử và khả năng xử lý quyền/lưu giữ.

## 5. Căn cứ pháp lý và giới hạn của phương pháp

### 5.1. Việt Nam

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** (có hiệu lực từ **01/01/2026**) và **Nghị định 356/2025/NĐ-CP** (có hiệu lực từ **01/01/2026**) là những văn bản cần đối chiếu khi phân loại dữ liệu cá nhân, quyền chủ thể, xử lý và các biện pháp bảo vệ. **Điều 14 của Luật** đề cập **xóa, hủy, khử nhận dạng dữ liệu cá nhân** theo các trường hợp/điều kiện; phải đọc toàn bộ khoản liên quan, văn bản hướng dẫn và quy định chuyên ngành nếu phát sinh.

**Không suy rằng** “đã đổi tên/ID nên không còn là dữ liệu cá nhân và không cần căn cứ xử lý”. Nếu còn cách gắn lại với chủ thể hoặc suy ra cá nhân theo bối cảnh, vẫn phải quản trị phù hợp. Thuật ngữ và điều kiện **khử nhận dạng** trong luật Việt Nam cần đối chiếu văn bản thật; không tự đồng nhất với mọi kỹ thuật pseudonymization hoặc anonymization trong tài liệu GDPR.

Các nghĩa vụ theo ngành **giáo dục, chứng chỉ, hồ sơ kế toán, an toàn thông tin, dữ liệu trẻ em** có thể thay đổi việc được giữ, cung cấp hoặc xóa từng loại. Cần legal review theo hoạt động cụ thể, không bịa một thời hạn hay một ngoại lệ chung.

### 5.2. GDPR khi áp dụng

- **Điều 4(1)** định nghĩa dữ liệu cá nhân, **Điều 4(5)** định nghĩa pseudonymization.
- **Recital 26** hướng dẫn việc xem một người có thể xác định được hay không, phân biệt thông tin ẩn danh và dữ liệu cá nhân.
- **Điều 5(1)(b)(c)(e)(f)**: giới hạn mục đích, tối thiểu hóa, giới hạn thời gian lưu, bảo mật và toàn vẹn; **Điều 5(2)** về trách nhiệm giải trình.
- **Điều 6 và 9**: điều kiện xử lý cơ bản, bao gồm dữ liệu thuộc nhóm đặc biệt nếu áp dụng; tách dữ liệu không tự bỏ nghĩa vụ này.
- **Điều 13/14**: thông tin minh bạch cho chủ thể theo điều kiện.
- **Điều 15–22**: quyền chủ thể và các điều kiện/ngoại lệ liên quan.
- **Điều 25**: bảo vệ dữ liệu từ thiết kế và theo mặc định.
- **Điều 28/32**: quản trị processor và an toàn xử lý phù hợp rủi ro, trong đó pseudonymization được nêu như một biện pháp có thể dùng.
- **Điều 35**: đánh giá tác động khi hoạt động xử lý có khả năng gây rủi ro cao theo tiêu chí luật.

**Pseudonymization không phải cơ sở pháp lý độc lập và không làm dữ liệu thoát khỏi GDPR.** Anonymization cần được đánh giá ở đầu ra và bối cảnh sử dụng, không tuyên bố chỉ vì đã mã hóa hoặc tách vault.

### 5.3. Hướng dẫn và tài liệu kỹ thuật

ENISA có các tài liệu về kỹ thuật và thực hành pseudonymisation; NIST Privacy Framework cung cấp khung rủi ro; OWASP có hướng dẫn authorization và cryptographic storage. Các tài liệu này giúp thiết kế kiểm soát **nhưng không thay thế quyết định pháp lý** hay xác minh khả năng tái nhận diện trong ngữ cảnh cụ thể.

## 6. Trước khi chia bảng: lập data inventory theo mục đích

Tách dữ liệu nên bắt đầu bằng câu hỏi **dịch vụ nào thực sự cần trường nào**.

| Luồng nghiệp vụ | Thông tin cần đi qua | Thông tin thường **không** cần |
| --- | --- | --- |
| Đăng nhập | Credential/SSO identifier, trạng thái tài khoản, tenant | Điểm kiểm tra, ghi chú hỗ trợ |
| Xem khóa học của mình | Scoped subject ID, enrollment, course/permission | Số điện thoại, email ở tầng truy vấn tiến độ |
| Chấm điểm | Submission ref, rubric, bài nộp, identity nếu người chấm được phép cần | Danh sách gửi marketing, payment token |
| Gửi email thay đổi lịch | Contact route được phép, template/notification state | Toàn bộ bài nộp và lịch sử duyệt bài |
| Thống kê tỷ lệ hoàn thành | Aggregate/count, cohort đủ điều kiện | Tên/email/CCCD hoặc ID trực tiếp |
| Đối soát chứng chỉ | Chứng chỉ ref, sự kiện cấp/thu hồi, dữ liệu xác thực theo quyền | Hồ sơ marketing và event debug |
| Helpdesk | Thông tin liên hệ cần thiết cho case, quyền đại diện | Full warehouse và model features |
| Fraud/security | Signal phù hợp mục đích, scoped ref | Mọi free text nếu không cần |
| AI hỗ trợ học tập | Input/feature tối thiểu được duyệt | Default full contact + raw private notes |
| Gửi đối tác | Dataset và schema trong hợp đồng/pháp luật | Identity vault trọn bộ |
| Xóa theo quyền | Subject mapping/ref, scope, lệnh và bằng chứng | Export mọi nội dung cho người vận hành |
| Retention | Data class, trigger, policy, owner, resource refs | Lưu bản sao hồ sơ để chứng minh hạn |

### 6.1. Chọn một quy tắc “need-to-know”

Không cấp quyền hiển thị tên/địa chỉ cho người chỉ cần tính `AVG(quiz_score)`. Nếu nghiệp vụ thật sự cần liên hệ một học viên, gọi **Contact Service có kiểm tra quyền tại thời điểm gọi** thay vì cung cấp toàn bộ bảng mapping cho caller.

### 6.2. Tách ngay khi thu thập

Nếu API enrollment nhận tên/email và điểm trong cùng payload, một gateway hoặc identity service có thể **chuyển thông tin nhận diện vào vault** và gửi cho domain service chỉ một reference đã kiểm soát. Cần thiết kế transaction/outbox, xử lý rollback và chống bản tạm rơi vào log; không mặc định việc tách diễn ra an toàn chỉ vì sau đó có batch ETL.

## 7. Phân tích dataflow và trust boundaries

```mermaid
flowchart TD
    U["Chủ thể / Client"] --> GW["API Gateway / Policy Enforcement"]
    GW --> I["Identity Service: tài khoản, xác thực"]
    GW --> D["Domain Service: ghi danh, điểm, tiến độ"]
    I --> V[("Identity Vault: contact, direct identifiers")]
    I --> M[("Scoped Mapping Registry: protected references")]
    D --> B[("Business DB: learner_ref, enrollment, grades")]
    D --> EV["Purpose-scoped event stream"]
    EV --> AN["Analytics pipeline: minimized projections"]
    AN --> AG[("Aggregates / validated anonymous outputs when justified")]
    D --> N["Notification Orchestrator"]
    N --> CR["Contact Resolution Gate"]
    CR --> M
    CR --> V
    CR --> P["Approved email processor: minimal destination"]
    R["Privacy/Rights Service"] --> M
    R --> V
    R --> B
    R --> AN
    R --> P
```

**Đường mũi tên có ý nghĩa quyền và dữ liệu** chứ không là mặc định mọi nơi được kết nối trực tiếp. Ví dụ, `Domain Service` có thể cần biết `learner_ref` nhưng không thể tự query `Identity Vault`. Chỉ `Contact Resolution Gate` với mục đích đã xác minh mới được phép trả một route liên hệ tối thiểu.

### 7.1. Các ranh giới tin cậy

1. **Browser ↔ Gateway:** client không tự chứng minh mình có quyền với `subject_ref`.
2. **Gateway ↔ Identity Service:** token được xác minh; tenant và resource-level authorization phải chính xác.
3. **Identity Vault ↔ Domain DB:** hai store có IAM/network/DB credentials riêng, không dùng chung superuser.
4. **Domain ↔ analytics:** chỉ projection và purpose hợp lệ, không copy vault.
5. **Notification ↔ processor:** scope người nhận, loại thông báo, consent/rights và contract.
6. **Internal logs ↔ observability vendor:** log cũng có thể chứa dữ liệu nhận diện.
7. **Backup/restore ↔ production:** bản khôi phục không tự mở lại quyền đã ngừng hoặc mapping cũ.
8. **DSAR service ↔ mọi đích:** quyền nối phục vụ quyền chủ thể không là quyền xuất dữ liệu đại trà.

## 8. Mô hình kiến trúc: Identity Vault + Business Store

Tách vật lý hay logic phụ thuộc quy mô và threat model, nhưng một thiết kế cơ sở có thể có bốn thành phần:

| Thành phần | Lưu gì? | Ai được truy cập? |
| --- | --- | --- |
| **Identity Vault** | Tên, contact, verified identifier, lịch sử liên hệ cần thiết | Identity/Support được quyền theo purpose, không cấp đại trà |
| **Subject Mapping Registry** | Internal person ref ↔ tenant/purpose-scoped pseudonym, version | Dịch vụ nối đã cấp quyền và DSAR |
| **Business Store** | Enrollment, course, grades, progress, certificate refs gắn `subject_ref` | Domain services theo tenant/resource |
| **Resolution Gateway** | Không lưu full profile mặc định; kiểm purpose và trả kết quả tối thiểu | Caller có danh tính, mục đích, quyền, audit |

**Nên phân tách bí mật, quyền và network**, không chỉ đổi tên bảng. Dù vault và business DB ở cùng server, vẫn có thể triển khai least privilege bằng schema, tài khoản DB, views và API. Tuy nhiên mức cô lập đạt được phải đánh giá: một DBA có quyền đọc cả hai schema, hoặc snapshot toàn cluster có thể vượt ranh giới.

### 8.1. Khi nào tách vật lý?

- Có nhiều nhóm người xử lý độc lập và nguy cơ truy cập chéo.
- Data warehouse/AI nhận nhiều bản business data nhưng không cần danh tính.
- Cần khóa/mã hóa và retention khác nhau cho direct identifiers.
- Cần hạn chế vận hành export và backup chứa cả vault lẫn domain.
- Môi trường multi-tenant hoặc processor độc lập làm rủi ro lộ mapping tăng.

**Tách vật lý không tự tốt hơn trong mọi trường hợp**: một hệ phân tán có quá nhiều sync/job mới có thể tăng bản sao và sai lệch. Chọn dựa trên rủi ro, quyền, năng lực vận hành và khả năng hỗ trợ quyền chủ thể.

## 9. Ví dụ tái cấu trúc từ “một bảng tất cả”

### 9.1. Thiết kế ban đầu

```sql
-- Ví dụ KHÔNG khuyến nghị cho hầu hết dịch vụ analytics/domain.
CREATE TABLE app.student_records (
    tenant_id       TEXT,
    email           TEXT,
    full_name       TEXT,
    phone           TEXT,
    course_id       TEXT,
    quiz_score      NUMERIC,
    learning_stage  TEXT,
    risk_score      NUMERIC,
    updated_at      TIMESTAMPTZ
);
```

Lỗi: `email` bị dùng làm khóa liên kết, dữ liệu contact xuất hiện trong query điểm, hệ phân tích sao chép full row, IAM rất khó giới hạn. Nếu nhiều người dùng chung email gia đình hoặc đổi địa chỉ, identity mapping còn dễ sai.

### 9.2. Thiết kế tách các nhóm

```sql
-- Chỉ là mô hình minh họa, chưa phải migration production.
CREATE SCHEMA IF NOT EXISTS identity_private;
CREATE SCHEMA IF NOT EXISTS business;

CREATE TABLE identity_private.subjects (
    person_ref      UUID PRIMARY KEY,
    full_name       TEXT,
    contact_email   TEXT,
    contact_phone   TEXT,
    contact_version BIGINT NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL
);

CREATE TABLE identity_private.subject_scopes (
    tenant_ref          TEXT NOT NULL,
    person_ref          UUID NOT NULL
        REFERENCES identity_private.subjects(person_ref),
    purpose_ref         TEXT NOT NULL,
    scoped_subject_ref  UUID NOT NULL,
    mapping_version     BIGINT NOT NULL,
    PRIMARY KEY (tenant_ref, purpose_ref, scoped_subject_ref),
    UNIQUE (tenant_ref, person_ref, purpose_ref)
);

CREATE TABLE business.enrollments (
    enrollment_ref    UUID PRIMARY KEY,
    tenant_ref        TEXT NOT NULL,
    scoped_subject_ref UUID NOT NULL,
    course_ref        TEXT NOT NULL,
    enrolled_at       TIMESTAMPTZ NOT NULL,
    completed_at      TIMESTAMPTZ
);

CREATE TABLE business.assessments (
    assessment_ref    UUID PRIMARY KEY,
    tenant_ref        TEXT NOT NULL,
    scoped_subject_ref UUID NOT NULL,
    enrollment_ref    UUID NOT NULL,
    quiz_score        NUMERIC,
    evaluated_at      TIMESTAMPTZ
);
```

**Chú ý quan trọng:** ví dụ trên tạo **hai schema trên cùng DB**, vì vậy **chưa đạt phân tách vật lý** và một người có DB-wide access vẫn có thể đọc cả hai. Trong production phải dùng roles, permissions, row-level isolation, authorized APIs, kiểm soát backup/export, và có thể tách database/cluster khi rủi ro yêu cầu.

### 9.3. Foreign key cần có tenant/purpose scope

Bảng ví dụ để đơn giản đã không đặt foreign key xuyên service cho `scoped_subject_ref`. Trong hệ thực, hãy kiểm tra **tính toàn vẹn và tenant-binding tại điểm ghi** bằng contract/registry. Dùng compound keys hoặc constraint theo tenant nếu cùng DB; không tin UUID ngẫu nhiên tự ngăn cross-tenant leaks. Một `assessment_ref` phải thuộc enrollment có **cùng tenant và chủ thể**, tránh ghép điểm của người khác.

## 10. ID ngẫu nhiên không bằng vô danh

Một UUIDv4/opaque token có thể giảm khả năng đoán danh tính so với email, nhưng:

- Nếu các bảng dùng **cùng ID** cho học vụ, y tế, marketing và đối tác, ID tạo liên kết rộng.
- Nếu ID nằm trong URL công khai, log hoặc analytics và mapping nằm ở nơi dễ đọc, kẻ khác vẫn tìm được người.
- Nếu có thuộc tính hiếm (thời gian, địa điểm, khóa học), có thể suy luận người dù không có mapping.
- Nếu token tồn tại ổn định nhiều năm, có thể dùng theo dõi hành vi xuyên thời gian.
- Nếu dùng UUID tuần tự hay khóa chứa timestamp, có thể lộ metadata.
- Nếu service được quyền giải reference không kiểm purpose, “opaque” không tạo cô lập.
- Nếu ID có thể tái tính từ email không có secret, kẻ tấn công thử từ điển.

**ID ngẫu nhiên là một kỹ thuật giảm lộ, không phải chứng nhận anonymization.** Phải quản trị người có thể đọc mapping, ghép dữ liệu, suy ra từ quasi-identifiers và sao chép ID.

## 11. Tenant-scoped, purpose-scoped và rotating pseudonyms

| Cách tạo | Ưu điểm | Đánh đổi/rủi ro |
| --- | --- | --- |
| ID toàn cục cho một người | Dễ join qua hệ | Khả năng liên kết xuyên tenant/mục đích |
| ID riêng từng tenant | Cô lập liên kết giữa trường A và B | Khó hợp nhất được phép; cần mapping an toàn |
| ID riêng từng purpose | Ít khả năng join marketing với học vụ | Domain workflows phức tạp, phải có resolution gate |
| ID riêng theo đợt/phiên | Giảm theo dõi dài hạn | Khó đo retention và lifecycle nếu thiếu lineage |
| ID sinh ngẫu nhiên + vault | Không đoán từ contact | Quản lý lookup, backup, độ nhất quán |
| Deterministic HMAC theo context | Tái tạo có kiểm soát khi cần | Cùng key/context cho phép liên kết; quản trị key chặt |
| Hash trần email/phone | Dễ tính lại | Dễ dictionary attack, không khuyến nghị coi là đủ |

### 11.1. Không quay vòng token phá tính đúng của dữ liệu

Một học viên đổi email hoặc chuyển lớp không nên mất bài nộp vì đổi `scoped_subject_ref` không có migration. Token rotation cần **mapping version**, liên kết quyền được kiểm, đồng bộ downstream và kiểm thử không ghép nhầm người. Khi không cần link lịch sử, có thể chấm dứt khả năng link theo điều kiện, nhưng **không xóa nhầm bằng chứng học vụ còn nghĩa vụ giữ**.

### 11.2. Không tái dùng token qua đối tác

Nếu gửi cùng token tới hai nhà quảng cáo hoặc phân tích, họ có thể nối hoạt động mặc dù không biết tên. Ưu tiên **recipient-specific tokens** hoặc gửi aggregate khi đủ mục đích; đối với processor cần dữ liệu liên hệ thật để gửi email, chỉ cung cấp trường tối thiểu theo chỉ dẫn, không cho toàn bộ vault.

## 12. Khóa nối dữ liệu: thiết kế theo quan hệ và trường hợp

Dữ liệu nghiệp vụ có thể cần liên kết học viên với bài nộp nhưng **không cần biết tên**. Vì vậy khóa nên được sử dụng theo tầng:

```text
Private person_ref          : chỉ Identity/Mapping Service biết.
Scoped subject_ref          : tenant + purpose + version context.
Business resource_ref       : enrollment, submission, assessment.
Export pseudonym            : riêng recipient + release purpose.
Anonymous aggregate output  : không có subject_ref nếu đạt đánh giá.
```

**Không để analyst tự lấy `person_ref` rồi join toàn bộ domain** chỉ vì thuận tiện. Với những nhiệm vụ bắt buộc liên kết nhiều mục đích hợp lệ (ví dụ phản hồi quyền chủ thể), đường nối phải có **mục đích cụ thể, phê duyệt, chính sách và audit**.

### 12.1. Data contract tối thiểu

- `tenantRef` và `purposeRef` xác định scope, không đến từ client tự khai.
- `scopedSubjectRef` không chứa PII trực tiếp, được cấp từ registry.
- `resourceRef`, `sourceVersion` giúp bảo đảm tính đúng.
- `dataClass` và `sensitivity` ảnh hưởng quyền và retention.
- `controllerRef`/role giúp biết ai quyết định xử lý.
- `retentionRuleRef`, `rightsStateRef` cho phép lifecycle và DSAR.
- `sourceEventId`/watermark giúp replay không tạo mapping cũ.
- `recipientRef` tách dữ liệu chia sẻ với đối tác khỏi token nội bộ.

## 13. Tách logic, tách vật lý và phân quyền là ba lớp khác nhau

**Tách logic**: schema, bảng, model hoặc API boundary. **Tách vật lý**: DB/cluster/account/region, keys và backup riêng. **Tách tổ chức**: đội, người phê duyệt, kiểm toán, quyền nhân sự và hợp đồng. Không nên coi một lớp thay tất cả.

| Kiểm soát | Lợi ích | Giới hạn |
| --- | --- | --- |
| Schema riêng | Tách bảng, dễ áp role | DBA/quyền rộng vẫn truy cập cả hai |
| DB user chuyên dụng | Ngăn query trái quyền | App compromise có thể lộ quyền của service |
| API resolution gate | Kiểm purpose, minimization, audit | Nếu endpoint trả full profile thì vẫn rủi ro |
| Network segmentation | Giảm direct access | Không thay kiểm row-level và tenant |
| Key separation | Giảm blast radius khi lộ một khóa | Plaintext vẫn có thể ở export/log |
| HSM/KMS | Quản lý key và truy cập | Không tự kiểm lawful purpose |
| Independent vault/cluster | Ranh giới hạ tầng rõ hơn | Tăng vận hành, sync, backup |
| DLP/egress policy | Giảm export không phù hợp | Không phát hiện mọi join/inference |
| Query/result minimization | Ít trường hiển thị hơn | Không thay bảo vệ kho gốc |
| Approvals & audit | Có thể giải trình các phép nối | Audit có PII cũng phải kiểm soát |

### 13.1. Một kiến trúc “tách” nhưng thất bại

Nếu analyst có tài khoản `reader_all` và quyền:
```sql
SELECT * FROM identity_private.subjects s
JOIN identity_private.subject_scopes m ON m.person_ref = s.person_ref
JOIN business.assessments a ON a.scoped_subject_ref = m.scoped_subject_ref;
```

thì việc tách bảng chỉ tạo thêm cú pháp. **Rào chắn thật** là quyền, policy, approval, cơ chế hạn chế kết quả và không cấp join path cho người không có nhu cầu hợp lệ. Trong production còn phải join đúng `tenant_ref` và `purpose_ref`; truy vấn minh họa trên **không có tenant predicate** nên không phải mẫu an toàn cho người dùng thông thường.

## 14. Nguyên tắc thiết kế tối thiểu: danh tính đi qua cổng có kiểm tra

Khi một dịch vụ cần hiển thị tên người học trong một thao tác có thẩm quyền, thay vì tự JOIN từ mọi nguồn, nó yêu cầu một endpoint **ResolveSubjectContact** hoặc **GetDisplayName** có scope:

```mermaid
sequenceDiagram
    participant O as Authorized operator
    participant A as Domain Application
    participant G as Contact/Identity Resolution Gate
    participant P as Trusted Policy + IAM
    participant M as Scoped Mapping Registry
    participant V as Identity Vault
    O->>A: Xem hồ sơ trong tenant hợp lệ
    A->>G: scopedRef + requested fields + purpose
    G->>P: AuthN/AuthZ tenant, purpose, resource, consent/rights
    alt Không đủ điều kiện
        P-->>G: Deny
        G-->>A: No identity disclosure
    else Đủ điều kiện
        P-->>G: Scoped allowance
        G->>M: Lookup mapping đúng tenant/purpose/version
        G->>V: Fetch only permitted fields
        V-->>G: Minimal identity attributes
        G-->>A: Field-minimized response
    end
    G->>G: Minimal audit decision (no raw PII)
```

### 14.1. Những điều kiện phải kiểm ngay khi gọi

1. Caller **đã xác thực**; có purpose ID đáng tin, không tin giá trị do client tùy ghi.
2. **Object/resource authorization:** caller có quyền với học viên/khóa/tenant này.
3. **Allowed data fields:** tên hiển thị có thể được phép nhưng số điện thoại/giấy tờ thì không.
4. **Rights/consent state:** có giới hạn hoặc quyết định mới vừa có hiệu lực không?
5. **Recipient/destination:** kết quả dùng trong ứng dụng nội bộ hay chuyển vendor?
6. **Rate/quota:** chặn liệt kê hàng loạt hoặc truy vấn suy luận.
7. **Evidence:** không copy tên/email vào audit không cần.
8. **Cache:** chỉ cache kết quả theo scope, thời gian, quyền và version; có invalidation.
9. **Break glass:** nếu có truy cập khẩn cấp, phải có điều kiện, hạn và kiểm tra hậu kỳ.
10. **Failure behavior:** nếu service quyền không truy cập được, không “fail open” cho full vault.

## 15. Luồng đăng ký và chấm điểm không cần lặp lại danh tính

### 15.1. Đăng ký học viên mới

Giả sử một người đăng ký khóa học ở trường A:

1. Client gửi email/tên đến **Identity Intake** qua kênh bảo vệ, có thông báo và điều kiện xử lý.
2. Identity Service xác minh tính hợp lệ/định danh theo nhu cầu thực, tránh thu giấy tờ không cần.
3. Vault lưu contact và tạo `person_ref` riêng tư.
4. Mapping Registry cấp `scoped_subject_ref` cho `tenant=A` và purpose học vụ hợp lệ.
5. Domain Service nhận **chỉ scoped ref**, lưu `enrollment_ref` và `course_ref`.
6. Event cho hệ phân tích chỉ mang các field trong allowlist, không đính kèm email.
7. Hệ gửi thông báo muốn gửi email phải gọi Resolution Gate cho phép purpose và người nhận.
8. Khi account merge/split hoặc xóa dữ liệu, các bên dùng version và lineage để cập nhật đúng scope.

### 15.2. Chấm điểm và xử lý bài nộp

Một giảng viên có quyền chấm một bài có thể cần xem tên hiển thị **khi đã xác minh quyền**; AI chấm bài hoặc pipeline thống kê thường không cần tên/email. Hệ thống nên lưu bài theo `submission_ref` và `scoped_subject_ref`, với `course_ref` có tenant scope. Nếu bài làm có tự ghi “Tôi tên Nguyễn...” hoặc ảnh chứa thông tin nhận diện, **tách metadata không xóa được PII trong nội dung**; cần xem rủi ro từng use case, áp redaction/nội dung tối thiểu theo điều kiện.

### 15.3. Không làm mất quan hệ nghiệp vụ

Thiết kế tách không được làm mất **referential integrity**: bài nộp phải thuộc enrollment có cùng tenant và đúng người; lịch sử sửa điểm/chứng chỉ phải truy được theo thẩm quyền. Tách dữ liệu không nghĩa doanh nghiệp mất khả năng vận hành có căn cứ, mà nghĩa **khả năng gắn tên vào điểm trở thành quyền được kiểm soát**.

## 16. Gửi email/SMS: giải danh tính theo từng tác vụ

Dịch vụ gửi thông báo học vụ cần **địa chỉ liên hệ cuối cùng**, nhưng không cần toàn bộ hồ sơ nghiệp vụ hoặc mapping vĩnh viễn.

```mermaid
sequenceDiagram
    participant L as Learning Service
    participant N as Notification Orchestrator
    participant R as Rights & Purpose Policy
    participant I as Identity Resolution Gate
    participant V as Vault
    participant E as Approved Email Processor
    L->>N: Send schedule change: tenant, enrollmentRef, template
    N->>R: Verify purpose, role, recipient, consent as applicable
    alt Denied / withdrawn / restricted
        R-->>N: No send
    else Authorized
        R-->>N: Allow scoped notification
        N->>I: Resolve permitted route for scoped subject
        I->>V: Read only current email needed
        V-->>I: Address (no score/support details)
        I-->>N: Destination + short-lived routing context
        N->>E: Minimal address and template variables
        E-->>N: Dispatch outcome
    end
```

### 16.1. Bảo vệ chống rò rỉ qua template

Nếu template “Điểm bài kiểm tra của em là 5” thì dù vendor chỉ thấy email + biến `score`, người nhận vẫn được liên kết danh tính với điểm. Đó là **xử lý và tiết lộ thông tin được xác định**, cần có điều kiện đúng đối tượng và mục đích; không thể gọi hành động này pseudonymized vì upstream dùng một token.

### 16.2. Không phát bảng contact cho mọi consumer

Một cách thường thấy là stream `UserRegistered {email, name, phone, grades...}` tới mọi topic. Thay bằng **events tách purpose và field**, trong đó notification service gọi route khi cần. Cân bằng latency và reliability bằng outbox/queue, nhưng không giữ email dư trong event dài hạn chỉ để tránh một API call.

### 16.3. Gửi thay người và người đại diện

Thông báo cho phụ huynh/người đại diện cần **quan hệ và thẩm quyền xác minh**, không suy từ số điện thoại từng xuất hiện trong ticket. Có thể có thông báo học viên được phép xem nhưng không được gửi đến người đại diện khác trong mọi hoàn cảnh; phải kiểm chính sách theo trường hợp.

## 17. Support và quy trình tiết lộ tối thiểu

Nhân viên hỗ trợ cần nhận diện đúng người để giải quyết yêu cầu, nhưng không cần tiếp cận mọi hồ sơ và dữ liệu nhạy cảm của học viên.

### 17.1. Luồng phân quyền

- **Bước xác minh:** chứng minh người yêu cầu có quyền đối với tenant và tài nguyên; không dựa duy nhất vào email tự khai.
- **Bước truy vấn:** Support xem ticket metadata qua `ticket_ref`/`scoped_subject_ref`.
- **Bước resolution:** nếu thật cần email/tên, gọi service được phê duyệt để nhận các trường tối thiểu.
- **Bước xử lý:** nội dung cần thiết được chia sẻ đúng nhóm giải quyết, không đưa full vault vào ticket.
- **Bước kết thúc:** giảm dữ liệu ảnh giấy tờ/file nhạy cảm khi hết nhu cầu theo retention/rights.
- **Bước audit:** lưu case ID, purpose, field set và kết quả truy cập; không ghi lại full PII.

### 17.2. Trường hợp free text và attachment

Một ghi chú “Học viên A bị bệnh…” là dữ liệu có thể nhạy cảm dù thuộc bảng business. Nếu đội nghiệp vụ muốn phân tích ticket quality, cần **phân loại, minimization/redaction, hạn chế dùng mô hình**, không chỉ thay `learner_ref` thành UUID. Tách dữ liệu nhận diện trong schema chưa hoàn thành xử lý PII trong tài liệu văn bản tự do.

## 18. Quyền chủ thể: vẫn phải có đường tìm dữ liệu hợp lệ

Nếu hệ thống tách hoàn toàn bảng nhận diện khỏi điểm, làm sao người học yêu cầu truy cập, sửa hoặc xóa thông tin của mình? Một thiết kế tốt vẫn cho phép **DSAR/rights service được ủy quyền** dùng mapping trong phạm vi cần thiết, nhưng không mở công cụ join cho mọi analyst.

### 18.1. Các bước điều phối

1. Xác minh chủ thể/đại diện, quyền và điều kiện; không tiết lộ mapping trong quá trình xác minh sai.
2. Dùng Identity Vault để xác định **person_ref và các alias hợp lệ**.
3. Mapping Registry trả danh sách scoped refs theo tenant/purpose đã cho phép tìm.
4. Data map/lineage xác định các bản ở domain DB, search, analytics, AI, vendor và backup.
5. Privacy Service xác định **loại quyền và phạm vi**: truy cập/sửa/hạn chế/xóa hoặc rút đồng ý theo điều kiện.
6. Thực thi theo purpose; nếu giữ phần có nghĩa vụ hợp lệ, cần lý do/expiry và hạn chế quyền sử dụng.
7. Đối soát các đích có quyền, tránh đem toàn bộ dữ liệu của người khác vào bản xuất.
8. Phản hồi trung thực, có người chịu trách nhiệm và bằng chứng tối thiểu.

```mermaid
flowchart TD
    A["Verified DSAR identity + authority"] --> B["Vault: person_ref & current aliases"]
    B --> C["Protected mapping: tenant / purpose scoped refs"]
    C --> D["Data discovery in business systems and downstream"]
    D --> E{"Right, conditions and exceptions"}
    E -->|"Access/correction"| F["Prepare scoped response or correction"]
    E -->|"Erase/restrict"| G["Stop purpose / scoped deletion graph"]
    E -->|"Retain separate lawful subset"| H["Restrict minimum lawful record"]
    F --> I["Reconcile evidence and rights response"]
    G --> I
    H --> I
```

### 18.2. Mất mapping có thể làm mất quyền chủ thể

Nếu vội xóa bảng `person_ref ↔ scoped_ref` nhưng raw domain data còn tồn tại, tổ chức có thể **không tìm được dữ liệu thuộc người nào** để đáp ứng quyền. Không dùng điều này làm lý do giữ mapping vô hạn: cần **retention, quyền, quy trình xóa/giảm mapping và bằng chứng có thiết kế** theo nghĩa vụ còn lại. Với dữ liệu đã thật sự được ẩn danh đủ điều kiện, khả năng tìm riêng một cá nhân có thể không còn; không hứa thực hiện DSAR bằng cách tạo lại mapping không tồn tại.

### 18.3. Pseudonymization không làm quyền biến mất

Dữ liệu pseudonymized vẫn có thể là dữ liệu cá nhân, vì vậy quyền chủ thể, security, data protection và trách nhiệm processor **vẫn phải được xem xét** theo luật áp dụng. **Không nói “chúng tôi không biết tên trong bảng này nên không cần thực hiện quyền”** khi tổ chức còn cách liên kết hợp lý.

## 19. Đổi email, thay danh tính, account merge/split và lịch sử

Một người có thể thay email, đổi tên hợp pháp, chuyển trường, có nhiều tài khoản hoặc bị merge nhầm. Dùng email như khóa chính sẽ dẫn tới **đứt liên kết hoặc nhầm bản ghi** khi thay đổi.

### 19.1. Đổi email không đổi chủ thể

Khi email thay đổi:

- Cập nhật contact record trong vault theo quyền và nguồn có thẩm quyền.
- Giữ `person_ref` ổn định nếu thực sự cùng chủ thể; không sinh người mới chỉ vì email mới.
- Không tạo thêm business record khi không cần.
- Rà những hệ downstream trước đó đã nhận email cũ: vendor notification, support, search và log.
- Xử lý lịch sử liên hệ **nếu còn cần và được phép**; không mặc định giữ danh sách email trước đây vô hạn.
- Không để `email_hash(old)` tiếp tục xuất hiện ở analytics khi mục đích đã kết thúc.

### 19.2. Merge nhầm nguy hiểm hơn duplicated account

Nếu hai học viên có cùng email gia đình, một quy tắc merge “same email = same person” có thể làm lộ điểm và hồ sơ nhạy cảm cho người khác. Cần **verified identifiers và identity-resolution confidence**, không dựa duy nhất trên một thuộc tính dễ thay đổi. Nếu merge cần reversal, lưu event/version audit tối thiểu và bài test phát hiện cross-tenant.

### 19.3. Split và consent/rights

Khi phát hiện một tài khoản bị ghép nhầm, phải tách permissions, course enrollment, tickets và consent/rights history đúng người. Một decision xóa marketing cho A **không được tự kéo theo xóa kết quả của B**. Mapping Registry cần khả năng **tái gán có kiểm tra và version**, không chỉ một bảng CSV thủ công.

## 20. Tokenization: thay giá trị nhận diện bằng token có kiểm soát

Tokenization thay một trường nhạy cảm bằng **token khác không trực tiếp mang nội dung gốc**, trong khi quan hệ mapping hoặc cơ chế giải token được bảo vệ riêng. Token có thể là **random opaque identifier** hoặc dùng phương pháp deterministic dưới kiểm soát. Mục đích không phải “làm đẹp dữ liệu” mà là **giảm số nơi cầm trực tiếp giá trị nhận diện**.

### 20.1. Flow minh họa

```text
Input: user contact details
    -> Privacy intake: allowed purpose, minimal validation
    -> Identity Vault: encrypted/protected contact record
    -> Token issuance: per-tenant / per-purpose scoped ref
    -> Domain services: only scoped ref + business fields
    -> Controlled resolution: purpose + authorization + rate + audit
```

### 20.2. Không đặt bí mật trong token

Một token dạng `base64(email:phone)` **không phải bảo vệ** vì giải mã được trực tiếp. JWT chứa nguyên thông tin cá nhân trong payload cũng không được bảo vệ chỉ vì đã ký; chữ ký không giấu nội dung. Token phải tránh phơi bày direct identifiers/secret, có scope và nguyên tắc chống đoán/liên kết phù hợp.

### 20.3. Random token và mapping registry

- Sinh bằng nguồn ngẫu nhiên mật mã phù hợp, tránh đụng độ.
- Mapping có uniqueness theo tenant/purpose và version.
- Giới hạn người/services được đọc/reverse mapping.
- Có cơ chế thu hồi/chấm dứt token theo policy và retention.
- Không expose batch detokenization qua API công khai.
- Backup và restore mapping cần bảo vệ như dữ liệu nhận diện.
- Tokenization service cần chặn mass enumeration, rate-limit và audit.
- Một token có thể nhận diện một người qua liên kết với domain data, nên vẫn có retention và xử lý quyền.

## 21. HMAC định danh có ngữ cảnh: ưu và rủi ro

Trong một số tình huống (ví dụ dedup được phép trong **một mục đích rõ**), có thể tạo pseudonym deterministic bằng **HMAC với secret key** và **domain separation**. Đây là kỹ thuật có điều kiện, không là lựa chọn mặc định cho mọi use case.

```text
pseudonym = HMAC-SHA256(
    context_key,
    normalized_input + context_fields
)
context_fields = tenant + purpose + recipient + version
```

**Điều kiện quan trọng:**

1. HMAC key phải bí mật, đủ entropy, quản lý bởi KMS/HSM/secret manager thích hợp.
2. Ngữ cảnh phải được **mã hóa không nhập nhằng**, ví dụ dùng length-prefixed/canonical encoding; không nối chuỗi dễ va chạm.
3. Chuẩn hóa email/phone phải có luật cụ thể, không tự xóa dấu/biến đổi gây ghép nhầm.
4. Một key dùng chung giữa các bên tạo **khả năng liên kết**; dùng derivation/domain separation thực.
5. HMAC outputs vẫn có thể là dữ liệu cá nhân khi tổ chức còn mapping/khả năng tính lại.
6. Lộ key có thể cho phép thử dictionary trên dữ liệu đầu vào thấp entropy như email.
7. Rotation cần hiểu tác động tới joins, DSAR, retention và downstream copies.
8. Nếu không cần deterministic join, **random opaque ref** thường dễ hạn chế khả năng liên kết hơn.
9. HMAC không chứng minh anonymization và không thay authorization/lawful purpose.
10. Không tự đưa secret/key vào YAML, source code, log hoặc trả cho vendor.

### 21.1. Domain separation đúng nghĩa

Không chỉ ghép `tenant+"|"+purpose+"|"+email` và hy vọng không có ký tự phân cách trùng; cần canonical encoding với type/length, key derivation hoặc scheme có kiểm chứng. Khi thay scope/version, phải có migration/lookup dưới thẩm quyền để không tạo “người mới” không kiểm soát.

### 21.2. HMAC cũng có thể tạo tracking ID

Nếu cùng một recipient nhận cùng mã hàng ngày, họ có thể xây hồ sơ hoạt động dài hạn. **Khả năng không biết email không ngăn liên kết các sự kiện theo token ổn định**. Đánh giá mục đích, hạn lưu và việc cần ổn định token trước khi chọn deterministic mode.

## 22. Hash, salt, pepper, encryption và anonymization: đừng đánh đồng

| Phương pháp | Đặc điểm chính | Rủi ro/khi nào không đủ |
| --- | --- | --- |
| `SHA-256(email)` không khóa | Cùng input → cùng hash | Email có thể đoán/tra từ điển; liên kết giữa dataset |
| Salt ngẫu nhiên mỗi bản | Giảm so khớp cùng input trực tiếp | Salt thường không bí mật; không tự ẩn danh hoặc cho phép join ổn định |
| HMAC với secret | Token deterministic nếu cùng key/context | Lộ key và token linkability; còn là pseudonym |
| Random opaque ID + vault | Mapping giữ ở kho riêng; khó đoán | Lộ vault/mapping hoặc rò join vẫn nhận diện |
| Mã hóa đối xứng | Có thể giải plaintext bằng key | Ciphertext thường vẫn là dữ liệu cá nhân trong phạm vi có thể giải |
| Field-level encryption | Giảm lộ field trong DB/log khi thiết kế đúng | App/role có quyền decrypt vẫn đọc được |
| Format-preserving encryption | Có thể giữ dạng trường cho compatibility | Pattern/leakage và key management cần thẩm định |
| Generalization/suppression | Giảm độ chi tiết thuộc tính | Có thể vẫn suy ra từ dữ liệu bổ trợ/quasi-identifiers |
| Aggregation | Số liệu nhóm thay vì record | Nhóm nhỏ/queries lặp có thể làm lộ |
| Differential privacy | Cơ chế thống kê được định lượng dưới giả định riêng | Không làm toàn bộ raw database vô danh; cần quản trị privacy budget |

**Mã hóa at rest/transit** bảo vệ khỏi một số kiểu truy cập trái phép nhưng **không thay quyền theo purpose**, và không làm cho dữ liệu trở thành vô danh khi key còn sử dụng. **Password hashing** lại giải quyết một bài toán khác: lưu thông tin xác thực; không áp dụng một thuật toán hash password để tuyên bố mọi PII được ẩn danh.

## 23. Một mapping vault an toàn cần những điều kiện nào?

### 23.1. Quyền truy cập

- Dịch vụ nghiệp vụ **không có read credential** của vault.
- Resolution Service chỉ trả **field allowlist** theo purpose và resource.
- Dịch vụ analytics không có quyền detokenization hàng loạt.
- Ngăn truy cập ngoài tenant kể cả khi caller đoán đúng `scoped_subject_ref`.
- Phân quyền write/create/rotate/revoke đối với mapping; việc tạo token khác việc đọc email.
- Có policy cho operator khẩn cấp/break-glass, người giám sát và hậu kiểm.
- Log truy cập phải có lý do và kết quả, **không ghi full token mapping** ra SIEM.
- Có cảnh báo mass lookups, quét ID, bất thường theo thời gian/role.
- IAM/network/database grants được rà định kỳ; không cấp quyền `SELECT *` theo group chung.

### 23.2. Tính toàn vẹn và nhất quán

- Atomicity hoặc saga/outbox cho thao tác tạo tài khoản và enrollment.
- Unique constraints đối với token/scope, không dựa vào xác suất ngẫu nhiên đơn lẻ.
- Các bản ghi mapping có version và trạng thái `active/revoked/merged/split`.
- Validate cùng `tenantRef`/`purposeRef` trong mọi thao tác dereference.
- Không cho cross-tenant mapping từ client truyền vào.
- Xử lý bản ghi orphan và tham chiếu chưa nhận được mapping bằng queue an toàn.
- Thử lỗi rollback: vault tạo thành công nhưng business DB thất bại, và ngược lại.
- Backups, replicas, support exports và diagnostic logs không làm lộ full mapping.
- Chỉ sao lưu đầy đủ để phục hồi nghĩa vụ hợp lệ; có restore-runbook bảo vệ quyền mới nhất.

### 23.3. Chiều ngược cũng cần hạn chế

Không chỉ hạn chế **token → danh tính**; việc truy vấn **email → mọi token** có thể tiết lộ một người có ở trường nào, đang học lớp nào hoặc thuộc chiến dịch nào. Endpoint tìm ngược phải xác thực thẩm quyền và trả **chỉ phạm vi phù hợp**; không đưa kết quả presence-check để người ngoài đoán học viên có tồn tại hay không.

## 24. Biện pháp chống suy luận qua API và truy vấn lặp

Ngay cả khi không trả direct identifier, một API có thể lộ dữ liệu qua **membership inference** hoặc **attribute inference**:

- Gọi `GET /students/{token}/grades` với token đã biết.
- API xác nhận “email tồn tại” và lộ danh sách học viên của trường.
- Hai truy vấn `COUNT(students)` với bộ lọc khác nhau suy ra điểm của một người.
- Cohort chỉ có một học viên; `AVG(score)` chính là điểm người đó.
- Search autocomplete gợi ý tên từ một bài có `scoped_ref`.
- Một dashboard cho phép drill-down từng học viên dù “anonymized”.
- Một endpoint resolve trả lỗi khác nhau cho token tồn tại/không tồn tại, tạo oracle.

### 24.1. Biện pháp theo rủi ro

1. Object/tenant/purpose authorization trên mọi đường đọc/ghi, cả cache hit.
2. Rate limit/throttle và monitoring cho truy vấn giải token.
3. Kết quả aggregate theo nhóm được đánh giá và có **suppression** khi nguy cơ.
4. Giới hạn số query/cross-filter tùy use case, ngăn differencing.
5. Row/column-level security cho SQL/BI, không chỉ ẩn cột ở UI.
6. Kiểm tra dữ liệu bổ trợ mà bên nhận có thể sở hữu.
7. Response có lỗi nhất quán khi việc xác nhận sự tồn tại cũng nhạy cảm.
8. Không dùng `hashed_user_id` công khai làm authorization bearer secret.
9. Tách token theo recipient hoặc batch khi cần giảm linkability.
10. Privacy review cho feature tìm kiếm/gợi ý có khả năng lộ người.

## 25. Analytics: pseudonymization không đủ nếu vẫn có thể suy ra người

Nhóm học vụ muốn biết “độ khó bài kiểm tra theo khóa”, không cần họ tên. Dòng dữ liệu nên được thiết kế:

```text
Operational learning DB: course + scoped user + assessment
    ↓ authorized projection/minimization
Analytics staging: event + course + bounded scoped pseudonym (if needed)
    ↓ aggregate with privacy checks
Dashboard: sufficiently safe grouped result (no direct identity)
    ↓ analyst
No routine access to Identity Vault or cross-purpose mapping
```

### 25.1. Xác định nhu cầu identity ở từng bước

| Mục đích phân tích | Có cần subject token? | Giải pháp gợi ý |
| --- | --- | --- |
| Đếm số lượt truy cập theo khóa | Không nhất thiết | Aggregate tại nguồn |
| Tỷ lệ hoàn thành khóa | Có thể cần distinct count | Count theo scoped ref rồi chỉ xuất aggregate |
| Theo dõi tiến độ từng người hỗ trợ học | Có, nếu thật sự cần và hợp lệ | Purpose-scoped IDs, quyền hỗ trợ theo tài nguyên |
| Phân tích hiệu quả bài học | Thường không cần tên | Aggregate và kiểm nhóm nhỏ |
| So sánh cohort giữa hai trường | Thường không cần nối danh tính | Thống kê tổng hợp theo scope |
| Train model dự đoán cá nhân | Có thể cần feature liên kết | Privacy/legal review, hạn chế dataflow và retention |
| Gửi báo cáo cho đối tác | Tùy quyền và thỏa thuận | Recipient-specific export hoặc aggregate |

### 25.2. Không bỏ qua quasi-identifiers

Nếu một cohort có đúng một người học môn hiếm tại một thời điểm cụ thể, loại bỏ tên vẫn không loại khả năng liên kết. Cần đánh giá **singling out, linkability, inference**, dữ liệu bên nhận đã biết và khả năng truy vấn chồng chéo. Các kỹ thuật k-anonymity, l-diversity, t-closeness hoặc differential privacy có thể hỗ trợ từng bài toán khi đáp ứng giả định, nhưng không có kỹ thuật nào tự chứng minh **mọi bản dữ liệu** ẩn danh tuyệt đối.

### 25.3. Không chuyển raw “cho tiện”

Một pipeline từ `business.enrollments` sang BI không được mặc định `SELECT *`. Dùng **allowlist + purpose tag + schema version**, từ chối cột contact mới nếu nguồn vô tình thêm. Cần test để bảo đảm dữ liệu nhận diện không đi qua notebook, vendor observability hoặc các file CSV dashboard.

## 26. AI, embeddings, vector index và mô hình suy luận

Dữ liệu AI thường có thêm nhiều bản sao: prompt, completions, embeddings, feature store, training set, checkpoints, eval logs và vendor traces. Tách email khỏi business DB **không tự ngăn suy ra người** nếu nội dung bài làm, thời điểm, khóa học hoặc prompt chứa dữ liệu nhận diện.

### 26.1. Câu hỏi cần trả lời

- Mô hình thật sự cần **subject-level linking** hay có thể train trên aggregate?
- Có thể giữ feature nhưng bỏ email/tên/địa chỉ trong tập training?
- Prompt có cần gửi full nội dung support ticket không?
- Vector embeddings có lưu `document_ref` gắn lại nguồn không?
- Vendor AI có được phép giữ logs/train theo hợp đồng và luật?
- Khi một chủ thể thực hiện quyền, hệ thống tìm được **embedding/feature/model artifact** liên quan qua lineage không?
- Có kiểm tra memorization hoặc leakage theo mức rủi ro không?
- Có bản sao từ notebook, experiments và checkpoints không?
- Cách xử lý xóa/hạn chế/training exclusion có khả thi và minh bạch không?
- Một model mới có được phép dùng lại dữ liệu của purpose cũ không?

### 26.2. Mã giả không loại bỏ model risk

Một tập training dùng `learner_ref=randomUUID` nhưng lưu văn bản bài luận tự kể tên, lớp, địa chỉ có thể vẫn nhận diện. Một model có thể ghi nhớ thông tin, một vector index có thể tìm lại đoạn gốc, và một token ổn định có thể theo dõi xuyên đợt. **Không khẳng định “AI đã hoàn toàn quên” sau một lệnh delete dataset** khi chưa có bằng chứng/giới hạn kỹ thuật được thẩm định.

### 26.3. Separate resolution và model-serving

Trong use case dự đoán cần hỗ trợ cá nhân: model-serving tính kết quả theo scoped ref; service được phép hành động (ví dụ người cố vấn phụ trách lớp) mới resolve tên của **đúng đối tượng** sau khi kiểm mục đích/quyền. Không gửi full Identity Vault cho model để “tiện hiển thị” nếu domain service có thể quyết định trước, rồi chỉ lấy tên tối thiểu ở bước được phép.

## 27. Chia sẻ và đối tác: cắt liên kết theo recipient

Khi chia sẻ với processor hoặc đối tác độc lập, cần phân rõ **vai trò, mục đích, điều kiện, phạm vi, thời hạn và khả năng kết hợp dữ liệu**. Một token không có email vẫn có thể trở thành công cụ theo dõi nếu đối tác được dùng ổn định hoặc nhận thêm mapping ở lần khác.

| Bối cảnh | Cách giảm liên kết | Điều cần kiểm |
| --- | --- | --- |
| Email processor | Chỉ route email và biến thông báo cần thiết | Vai trò, chỉ dẫn, không copy điểm toàn bộ |
| LMS subprocessor | Tenant-scoped ref và data class cần dùng | Hợp đồng, quyền, subprocessor chain |
| Đối tác cấp chứng chỉ | Dataset/identifiers theo điều kiện xác thực | Controller độc lập hay processor, quyền chủ thể |
| Analytics vendor | Aggregate hoặc recipient-scoped token | Linkability, consent/notice/điều kiện |
| AI API | Prompt được giảm/ẩn thông tin phù hợp | Logs/training/use rights và xóa |
| Marketing partner | Purpose-specific identifiers và preference guard | Không tái dùng token học vụ |
| Public report | Tổng hợp được đánh giá riêng | Quasi-identifiers và nhóm nhỏ |
| Cloud backup | Khóa/mapping phân quyền, lifecycle | Restore đúng rights và deletion |

### 27.1. Không gộp quyền của đối tác vào quyền nội bộ

Vendor xử lý email theo chỉ dẫn có thể được nhận **email của người được phép gửi**, nhưng không đồng nghĩa được dùng để phát triển dataset tiếp thị riêng. Với bên kiểm soát độc lập, các nghĩa vụ và quyền khác; không áp lệnh processor máy móc. Pseudonymization không thay hợp đồng, transparency hoặc đánh giá chuyển dữ liệu xuyên biên giới khi áp dụng.

### 27.2. Chống correlation khi có hai đối tác

Nếu A và B cùng nhận `hashed_email` không khóa, họ có thể đối chiếu dataset. Dùng salt khác nhưng public không tự loại khả năng dictionary. Có thể dùng **token riêng theo recipient/purpose**, giữ mapping ở phía tin cậy, hoặc chỉ gửi aggregate nếu mục tiêu không cần record-level. Cần kiểm thử họ có thể tái ghép qua timestamps, lớp học hiếm và field còn lại không.

## 28. Retention, deletion và khôi phục khi đã tách

**Tách dữ liệu không xóa nghĩa vụ vòng đời**; cần retention theo purpose/data class cho vault, mapping và domain stores.

### 28.1. Ma trận ví dụ

| Kho | Dữ liệu | Retention/end action cần thiết kế |
| --- | --- | --- |
| Identity Vault | Contact, direct identifiers và alias | Theo mục đích/điều kiện, không giữ vì mọi purpose khác |
| Mapping Registry | Person ref ↔ scoped tokens, version | Giữ tối thiểu khi còn nghĩa vụ/quyền cần nối; xử lý sau |
| Business DB | Enrollment, grades, certificates | Theo hợp đồng/điều kiện học vụ và luật chuyên ngành |
| Notification routing cache | Contact route ngắn hạn | TTL/invalidate và ngăn serving khi quyền đổi |
| BI staging | Pseudonymous events | Purpose, source timestamp, raw-data expiry |
| AI/feature/vector store | Derived features và references | Phân loại còn liên kết và ngừng mục đích |
| DSAR ledger | Resource refs, decision evidence | Hạn/owner riêng, không copy đầy đủ hồ sơ |
| Processor/subprocessor | Bản sao để cung cấp dịch vụ | DPA/role, return/delete và chứng cứ |
| Backups | Vault/domain snapshots/keys | Rotation, quyền hạn chế và restore rights |
| Export temp | Joined file cho nhiệm vụ được phép | TTL ngắn theo policy, purge cả bản tạm |

### 28.2. Xóa mapping trước domain data có thể gây mất khả năng xử lý

Nếu bỏ khóa nối quá sớm, các hàng `scoped_ref` có thể vẫn là dữ liệu cá nhân trong ngữ cảnh **ai đó còn khả năng suy ra** hoặc trong những nguồn khác, nhưng hệ thống quản trị sẽ khó xác định chúng để xử lý DSAR/correction. Phải **lập kế hoạch thực hiện quyền và xóa bản sao theo thứ tự**, không dùng “mất mapping” như bằng chứng ẩn danh.

### 28.3. Không lưu mapping mãi chỉ vì có DSAR

Có thể thiết kế retention theo **mục đích còn tồn tại**, điều kiện xóa và bằng chứng tối thiểu. Nếu domain data đã được xử lý đúng, mapping không còn cần cũng nên xem xóa/hủy theo luật. Nhưng nếu một chứng từ hợp lệ còn cần gắn danh tính cho quyền hoặc xác thực, chỉ giữ mapping và trường cần thiết cho nhiệm vụ đó dưới quyền hạn chế, không giữ toàn bộ lịch sử marketing.

### 28.4. Backup và restore

Bản backup cũ có thể chứa vault/mapping trước một quyết định quyền. Khi restore vào môi trường được phép, cần:

1. Khôi phục cách ly, hạn chế serving.
2. Áp các quyết định consent, correction, erasure/restriction mới hơn snapshot.
3. Xác minh mapping version, không tái cấp token đã thu hồi.
4. Đồng bộ đúng scoped refs giữa vault và domain.
5. Rebuild caches/indexes sau khi có current-state policy.
6. Kiểm tra không truy vấn được dữ liệu trái quyết định.
7. Ghi evidence và chỉ sau đó mới mở đường dùng hợp lệ.

**Restore thành công về kỹ thuật nhưng tái nối danh tính trái quyền hiện hành là thất bại về privacy.**

## 29. Threat model: tách danh tính để chống rủi ro nào?

Một kiến trúc không thể tự đánh giá tốt chỉ bằng số bảng. Cần mô hình hóa **tác nhân, mục tiêu, dữ liệu bổ trợ, các đường truy cập và hậu quả**.

### 29.1. Tác nhân và khả năng

| Tác nhân | Quyền/khả năng có thể có | Rủi ro cần phòng |
| --- | --- | --- |
| Analyst nội bộ | Query warehouse, tải CSV | Join ngoài mục đích, reidentification |
| Support agent | Tra cứu case, tên, email | Duyệt hàng loạt/vượt tài nguyên được giao |
| Kỹ sư vận hành/DBA | Truy cập DB, snapshot, log | Bỏ qua API gate, lấy toàn mapping |
| Ứng dụng bị chiếm | Có credentials của service | Đọc vault hoặc token hàng loạt |
| Vendor processor | Nhận dữ liệu theo contract | Giữ/ghép dữ liệu và chia sẻ ngoài chỉ dẫn |
| Controller độc lập | Có bộ dữ liệu bổ trợ riêng | Ghép token hoặc quasi-identifiers |
| Người ngoài | Có dữ liệu công khai hoặc dump domain | Thử từ điển/dò presence/linkability |
| Người có token | Có ID/URL/bearer trong log | IDOR và phân quyền sai |
| API client độc hại | Gọi nhiều truy vấn aggregate/filter | Differencing và enumeration |
| Developer vô ý | Thêm trường/email vào event/log | Bản sao nhận diện mới ngoài inventory |
| Job replay/restore | Dùng data version cũ | Hồi sinh mapping, consent hoặc profile |
| Nhóm kiểm thử | Xuất data thật sang dev | Tạo rò rỉ trong quá trình kiểm chứng |

### 29.2. Bốn kiểu tấn công quan trọng

**(a) Direct reversal:** lấy bảng `person_ref ↔ scoped_ref` hoặc secret HMAC để đảo token.

**(b) Linkability:** hai dataset không có tên nhưng cùng token ổn định; attacker biết chúng thuộc một người và ghép kết quả học với hành vi marketing.

**(c) Singling out/inference:** một tổ hợp khóa học hiếm, thời gian đăng nhập và trường có thể cho phép xác định người qua lịch công khai.

**(d) Function creep:** dữ liệu ban đầu được tách vì hỗ trợ học tập nhưng sau này được xuất/ghép để quảng cáo hoặc train model không đủ điều kiện.

Các kiểu này đòi hỏi **biện pháp khác nhau**. Tách mapping giảm direct reversal nhưng không tự giải linkability/inference. Token riêng từng purpose giảm linkability nhưng không ngăn analyst có quyền giải tất cả token trái mục đích.

### 29.3. Attack tree đơn giản

```mermaid
flowchart TD
    A["Mục tiêu: gắn điểm/hành vi với cá nhân"] --> B["Lấy trực tiếp mapping"]
    A --> C["Lấy key/tính lại token"]
    A --> D["Ghép dữ liệu bổ trợ"]
    A --> E["Tận dụng API lookup/query oracle"]
    A --> F["Lấy join sẵn trong export/log/backup"]
    B --> B1["Quá quyền DB hoặc vault API"]
    C --> C1["HMAC key lộ / context dùng chung"]
    D --> D1["Cohort nhỏ, timestamp, thuộc tính hiếm"]
    E --> E1["IDOR, enumeration, differencing"]
    F --> F1["ETL SELECT *, debug, vendor snapshot"]
```

### 29.4. Threat model phải cập nhật

Mỗi khi thêm consumer, đối tác, dashboard, AI feature, region, thay key, đổi cách giải token hoặc thay data contract, cần xem **có tạo đường nối mới không**. Một lúc release có thể tách đúng, nhưng ba tháng sau notebook được cấp quyền cả vault và scores làm triệt tiêu kiểm soát.

## 30. Đánh giá tác động, rủi ro tái định danh và chỉ số

### 30.1. Kế hoạch đánh giá trước triển khai

1. Ghi **processing purpose**, controller/processor role, dữ liệu và nhóm chủ thể.
2. Xác định những direct/quasi-identifiers và nguồn dữ liệu bổ trợ có thể truy cập.
3. Mô hình hóa attacker thực tế: năng lực, tài nguyên, bối cảnh, nguồn công khai.
4. Liệt kê các **join paths**: API, SQL, logs, CSV, index, key, recipient và backup.
5. Đo mức giảm rủi ro nhờ split/tokenization, không dựa một assertion.
6. Kiểm thử khả năng **singling out, linkability và inference** trên tập mẫu phù hợp mà không lộ dữ liệu.
7. Thẩm định cross-tenant và cross-purpose authorization.
8. Xem trẻ em/dữ liệu nhạy cảm, dữ liệu người thứ ba và nhóm nhỏ.
9. Quyết định retention cho vault/mapping/domain/derived/backup.
10. Rà rights, consent, notice và khả năng DSAR.
11. Có cơ chế giám sát, review, incident handling và change control.
12. Thực hiện DPIA khi điều kiện pháp lý tương ứng yêu cầu; không coi việc dùng pseudonym là lý do miễn đánh giá.

### 30.2. Ma trận rủi ro minh họa

| Tình huống | Mức đe dọa tương đối | Cần kiểm soát |
| --- | --- | --- |
| Tên/email và điểm nằm cùng dataset công khai | Rất cao | Không xuất, đóng quyền, tách nguồn |
| Domain DB token ngẫu nhiên, mapping vault riêng và IAM chặt | Giảm rủi ro trực tiếp | Kiểm tra attribute inference, backups, logs |
| Token HMAC cùng key dùng cho mọi đối tác | Có linkability | Domain separation, per-recipient token |
| Tổng hợp cohort một học viên | Rủi ro suy ra dù không có token | Suppression/statistical safeguards |
| Raw embeddings có document ID | Có đường liên kết tới người | Feature/vector lineage và rights |
| Analyst chỉ có aggregate đã đánh giá | Thấp hơn trong bối cảnh đánh giá | Định kỳ rà dữ liệu bổ trợ và query controls |
| Lộ một backup chứa cả vault và business DB | Phá ranh giới ở tầng backup | Key/IAM/backup separation, lifecycle |
| DSAR mapping bị xóa sớm | Mất khả năng thực hiện quyền trên bản còn lại | Retention/lifecycle đúng thứ tự |

Không đưa một con số “giảm 90% rủi ro” khi chưa có đánh giá. Chỉ số trên **không phải chứng minh anonymization**; phải mô tả giả định, dataflow và khả năng attacker.

### 30.3. KPI vận hành

| KPI | Giá trị quan sát | Nguy cơ diễn giải sai |
| --- | --- | --- |
| % domain datasets không chứa direct identifiers | Giảm sao chép contact | Còn PII ở free text, metadata |
| % resolution requests có purpose/resource approval | Mức kiểm quyền | Quyền được phê duyệt quá rộng vẫn nguy hiểm |
| Tỷ lệ field allowlist violations | Phát hiện contract drift | Không phát hiện mọi inference |
| Số role có read cả vault và domain | Độ rộng trust boundary | DBAs/backups có đường vòng |
| Số recipient nhận token chung | Linkability ngoài hệ | Không chỉ đếm email |
| Số query resolution bất thường | Enumeration/mass lookup | Không kết luận chắc chắn gian lận |
| Số DSAR không tìm đủ scoped refs | Chất lượng identity lineage | False merge cũng nguy hiểm |
| Số datasets ghi “anonymous” thiếu đánh giá | Lỗ hổng phân loại | Không sửa bằng đổi tag |
| Số vendor/BI exports có direct PII ngoài allowlist | Rủi ro egress | Có thể vẫn lộ qua quasi-ID |
| % backup restores áp current-rights state | Đúng quyền sau phục hồi | Không chứng minh ẩn danh |
| Số policy/keys quá hạn review | Rủi ro stale controls | Đổi key không tự giảm dữ liệu đã xuất |
| Số access grants break-glass được hậu kiểm | Quản trị ngoại lệ | Không cho break-glass trở thành mặc định |

**Không tối ưu KPI bằng việc dán nhãn “anonymous” lên mọi tập tokenized.** Thực chất của kiểm soát là giảm đường liên kết, giảm quyền/khả năng misuse và duy trì khả năng thực hiện nghĩa vụ.

## 31. YAML minh họa: chính sách tách identity và business data

```yaml
policyId: split-identity-business-data-v1
status: example_not_approved
module: SECURITY_DATA_PROTECTION_PRIVACY
owner:
  privacyLegal: privacy-governance
  data: learning-data-owner
  identity: identity-team
  security: security-team
scope:
  controllerRef: training-platform-demo
  tenantMode: strict_tenant_scoping
  dataClasses:
    identityVault: [name, email, phone, verified_contact]
    business: [enrollment, submission, score, progress]
    indirect: [ip, access_time, cohort, location]
  sensitiveFreeTextReviewRequired: true
purposeRules:
  - purposeId: course_delivery
    domainData: [enrollment, submission, score, progress]
    identityResolution:
      allowedTo: [authorized_course_facilitator]
      fields: [display_name]
      requiresResourceAuthorization: true
  - purposeId: course_notifications
    domainData: [enrollment_ref, notification_type]
    identityResolution:
      allowedTo: [notification_orchestrator]
      fields: [verified_email]
      requiresCurrentRightsCheck: true
  - purposeId: course_analytics
    domainData: [course_ref, completion_state]
    identityResolution:
      allowedTo: []
      fields: []
      aggregateRiskReviewRequired: true
  - purposeId: subject_rights
    domainData: [resource_refs, decision_states]
    identityResolution:
      allowedTo: [verified_privacy_case_service]
      fields: [scoped_subject_links]
      requiresVerifiedCase: true
pseudonymization:
  mode: random_opaque_scoped_references
  scopeDimensions: [tenant_ref, purpose_ref]
  internalMappingRegistry: protected_subject_mapping
  exposePersonRefToDomainServices: false
  exposeMappingToAnalytics: false
  recipientSpecificRefs: true
  tokenRotationRequiresLineageReconciliation: true
identityVault:
  systemRef: protected_identity_vault
  networkBoundary: dedicated_private_access
  readPolicy: explicit_field_and_resource_authorization
  denyMassDetokenization: true
  plaintextInApplicationLogs: forbidden
  secretInSourceOrEventPayload: forbidden
businessStore:
  systemRef: purpose_scoped_business_db
  domainServicesCannotReadVaultDirectly: true
  useTenantAndPurposePolicyAtRead: true
  freeTextAndAttachmentsMayContainPII: true
apiResolution:
  currentPolicyCheck: mandatory
  defaultDecision: deny
  responseFieldAllowlistRequired: true
  rateLimitsAndAnomalyDetection: true
  audit: minimal_case_purpose_fieldset_and_outcome
analytics:
  rawIdentityExport: forbidden_by_default
  allowlistedProjectionOnly: true
  smallGroupSuppressionPolicyRef: PENDING_REVIEW
  anonymizationClaimRequiresAssessment: true
lifecycle:
  retentionScheduleRef: PENDING_REVIEW
  rightsAndConsentLedgerRef: trusted_privacy_decisions
  propagationDestinations: [business, search, cache, analytics, processors, backups]
  restoreRequiresRightsReplay: true
governance:
  legalAssessmentRef: PENDING
  threatModelRef: PENDING
  dpaAndRecipientsReviewRef: PENDING
  nextReviewAt: "2027-03-01"
  approvals:
    privacy: pending
    identity: pending
    security: pending
```

**Mẫu đào tạo, chưa được phê duyệt.** Trường `status: example_not_approved` và các ref `PENDING` không được chuyển thành cấu hình chạy thật bằng tay. Chính sách cần dữ liệu và quyết định có thẩm quyền từ registry server; không cho client tự gán `purposeId` hoặc `role=privacy_case_service` để nhận thêm thông tin. Thời gian review chỉ là ví dụ, không phải hạn pháp luật.

## 32. SQL: phân quyền schema và dữ liệu theo tenant

Ví dụ minh họa theo phong cách PostgreSQL để thấy **cách giới hạn bề mặt JOIN**. Không chạy trực tiếp trong production; tên role, privileges, RLS, user mapping và hành vi privilege inheritance phải được thiết kế/kiểm thử riêng.

### 32.1. Giới hạn direct reads vào vault

```sql
-- Đây chỉ là ví dụ; việc thực thi phụ thuộc role setup thực tế.
REVOKE ALL ON SCHEMA identity_private FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA identity_private FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA identity_private FROM domain_app;
REVOKE ALL ON ALL TABLES IN SCHEMA identity_private FROM analyst_role;

-- Chỉ role đáng tin phục vụ resolution được phép trên đúng bảng.
GRANT USAGE ON SCHEMA identity_private TO identity_resolution_service;
GRANT SELECT ON identity_private.subjects
  TO identity_resolution_service;
GRANT SELECT ON identity_private.subject_scopes
  TO identity_resolution_service;

-- Domain application đọc nghiệp vụ theo quyền đã giới hạn.
GRANT USAGE ON SCHEMA business TO domain_app;
GRANT SELECT ON business.enrollments TO domain_app;
GRANT SELECT ON business.assessments TO domain_app;
```

**Giới hạn quan trọng:** quyền `GRANT SELECT` ở trên **chưa là object-level/field-level authorization** và không tự ngăn `identity_resolution_service` truy vấn hàng loạt. Trong thực tế nên có **controlled stored procedures/views/API, column-level grants, row-level security và current-purpose checks**, với quyền read raw vault chỉ ở backend tin cậy. Owner/superuser và background jobs cũng phải được đánh giá.

### 32.2. Tenant isolation cho business data

```sql
-- Ví dụ PostgreSQL RLS; đã có tenant_ref ở bảng.
ALTER TABLE business.enrollments ENABLE ROW LEVEL SECURITY;
ALTER TABLE business.enrollments FORCE ROW LEVEL SECURITY;

CREATE POLICY enrollments_tenant_read
ON business.enrollments
FOR SELECT TO domain_app
USING (
    tenant_ref = current_setting('app.current_tenant_ref', true)
);

ALTER TABLE business.assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE business.assessments FORCE ROW LEVEL SECURITY;

CREATE POLICY assessments_tenant_read
ON business.assessments
FOR SELECT TO domain_app
USING (
    tenant_ref = current_setting('app.current_tenant_ref', true)
);
```

**Lưu ý bảo mật:** session setting `app.current_tenant_ref` trong ví dụ **không phải nguồn tin cậy tự thân**; nếu role có thể tùy đặt setting, nó có thể vượt tenant filter. Production cần session context từ middleware tin cậy/role-bound security model, connection pool isolation, policy audit, và tránh role có `BYPASSRLS`. RLS chỉ là **một lớp**, vẫn phải kiểm quyền tài nguyên/purpose từ backend.

### 32.3. Query analytics tối thiểu

```sql
-- Chỉ dùng trên nguồn đã được phép cho purpose analytics.
-- Không cần join vault, không trả individual-level records.
SELECT
    tenant_ref,
    course_ref,
    COUNT(*) AS enrollment_count,
    SUM(CASE WHEN completed_at IS NOT NULL THEN 1 ELSE 0 END)
        AS completed_count
FROM business.enrollments
WHERE tenant_ref = :authorized_tenant_ref
GROUP BY tenant_ref, course_ref;
```

Câu query **chưa chứng minh an toàn để công bố**: nếu một khóa có 1 người hoặc có dữ liệu bổ trợ, kết quả tổng hợp vẫn có thể suy luận. Cần **bước kiểm tra disclosure/size/rules trước khi hiển thị hoặc chia sẻ**, và không xem RLS là kiểm tra ẩn danh.

## 33. TypeScript: kiểm tra quyền giải dữ liệu nhận diện

Đoạn code dưới đây minh họa **cổng quyết định** dùng các input đáng tin do backend cung cấp, trước khi gọi vault. Nó không tự truy vấn DB, không thực hiện cryptographic tokenization, không định nghĩa căn cứ pháp lý và không đủ để đưa trực tiếp vào production.

```ts
type IdentityField = "display_name" | "verified_email" | "phone";
type ResolutionPurpose =
  | "course_delivery"
  | "course_notifications"
  | "subject_rights";

type VerifiedPrincipal = {
  authenticated: boolean;
  principalRef: string;
  tenantRef: string;
  allowedPurposeIds: readonly ResolutionPurpose[];
  allowedResourceRefs: readonly string[];
  allowedIdentityFields: readonly IdentityField[];
};

type TrustedPrivacyState = {
  scopedSubjectRef: string;
  tenantRef: string;
  purposeId: ResolutionPurpose;
  mappingVersion: number;
  processingAllowed: boolean;
  resourceRef: string;
  policyVersion: number;
};

type IdentityResolveRequest = {
  tenantRef: string;
  resourceRef: string;
  scopedSubjectRef: string;
  purposeId: ResolutionPurpose;
  requestedFields: readonly IdentityField[];
};

type ResolutionDecision =
  | { allow: false; reason: string }
  | {
      allow: true;
      scopedSubjectRef: string;
      fields: readonly IdentityField[];
      policyVersion: number;
      mappingVersion: number;
    };

function authorizeIdentityResolution(
  principal: VerifiedPrincipal,
  state: TrustedPrivacyState,
  request: IdentityResolveRequest,
): ResolutionDecision {
  if (
    !principal.authenticated ||
    !principal.principalRef ||
    !state.processingAllowed ||
    !Number.isSafeInteger(state.policyVersion) ||
    state.policyVersion <= 0 ||
    !Number.isSafeInteger(state.mappingVersion) ||
    state.mappingVersion <= 0
  ) {
    return { allow: false, reason: "principal_or_policy_inactive" };
  }

  if (
    !request.tenantRef ||
    !request.resourceRef ||
    !request.scopedSubjectRef ||
    request.tenantRef !== principal.tenantRef ||
    request.tenantRef !== state.tenantRef ||
    request.resourceRef !== state.resourceRef ||
    request.scopedSubjectRef !== state.scopedSubjectRef
  ) {
    return { allow: false, reason: "scope_mismatch" };
  }

  if (
    request.purposeId !== state.purposeId ||
    !principal.allowedPurposeIds.includes(request.purposeId)
  ) {
    return { allow: false, reason: "purpose_not_authorized" };
  }

  if (!principal.allowedResourceRefs.includes(request.resourceRef)) {
    return { allow: false, reason: "resource_not_authorized" };
  }

  if (
    request.requestedFields.length === 0 ||
    new Set(request.requestedFields).size !== request.requestedFields.length ||
    request.requestedFields.some(
      (field) => !principal.allowedIdentityFields.includes(field),
    )
  ) {
    return { allow: false, reason: "fields_not_authorized" };
  }

  // Additional policy prevents callers from asking for surplus fields
  // even if a principal has multiple roles elsewhere.
  const fieldPolicy: Readonly<Record<ResolutionPurpose, readonly IdentityField[]>> = {
    course_delivery: ["display_name"],
    course_notifications: ["verified_email"],
    subject_rights: ["display_name", "verified_email", "phone"],
  };

  if (request.requestedFields.some(
    (field) => !fieldPolicy[request.purposeId].includes(field),
  )) {
    return { allow: false, reason: "purpose_field_violation" };
  }

  return {
    allow: true,
    scopedSubjectRef: request.scopedSubjectRef,
    fields: [...request.requestedFields],
    policyVersion: state.policyVersion,
    mappingVersion: state.mappingVersion,
  };
}
```

### 33.1. Nguồn thông tin phải đáng tin

- `VerifiedPrincipal` phải được dựng từ **server-side authenticated session/IAM** với tenant và permission thật, không từ JSON client.
- `TrustedPrivacyState` phải đọc từ **registry hiện hành** có version, gồm rights/consent/retention restrictions, không để client tự đặt `processingAllowed=true`.
- `allowedResourceRefs` trong mẫu là danh sách đã xác minh; production nên dùng **resource-level authorization** thực (không cần load hàng triệu refs vào array).
- `subject_rights` là purpose nhạy cảm: **cần case/identity authority** được chứng minh ngoài việc có string role; mẫu chưa có contract case authorization đầy đủ.
- `fieldPolicy` cần cấu hình được duyệt, có version, không để caller sửa.
- Khi đã cho phép, lookup ở vault vẫn phải re-check mapping version, tenant, purpose và IAM; tránh time-of-check/time-of-use.
- Kết quả trả về không được cache/truyền/log tự do; cần ttl, purpose/recipient binding, minimization và auditing.
- Service có quyền giải token không tự được phép xuất CSV toàn bộ identity data.
- Không nhận một token đoán được làm thay cho authentication của người gọi.
- Đối với pháp lý/khẩn cấp, thiết kế luồng riêng có approval và hậu kiểm, không ẩn trong một boolean `isAdmin`.

### 33.2. Thứ tự kiểm tra và mất kết nối

Nếu Rights Service không phản hồi, không mặc định allow; có thể trả unavailable hoặc dùng cơ chế đã được đánh giá riêng, theo rủi ro và nghiệp vụ. Không “fall back” sang query trực tiếp vault từ business service. Nếu mapping không tìm được, không thử đoán người bằng email gần giống. **Fail-closed cho tiết lộ danh tính** là hướng an toàn thường thích hợp.

## 34. Vitest minh họa: từ chối ghép danh tính vượt phạm vi

Các trường hợp sau là **unit test minh họa** dùng data giả; chưa được chạy trong repository.

```ts
import { describe, expect, it } from "vitest";

const principal: VerifiedPrincipal = {
  authenticated: true,
  principalRef: "instructor-demo",
  tenantRef: "school-A",
  allowedPurposeIds: ["course_delivery"],
  allowedResourceRefs: ["enrollment-A1"],
  allowedIdentityFields: ["display_name"],
};

const state: TrustedPrivacyState = {
  scopedSubjectRef: "opaque-A1",
  tenantRef: "school-A",
  purposeId: "course_delivery",
  mappingVersion: 8,
  processingAllowed: true,
  resourceRef: "enrollment-A1",
  policyVersion: 3,
};

const request: IdentityResolveRequest = {
  tenantRef: "school-A",
  resourceRef: "enrollment-A1",
  scopedSubjectRef: "opaque-A1",
  purposeId: "course_delivery",
  requestedFields: ["display_name"],
};

describe("purpose-scoped identity resolution gate", () => {
  it("allows only needed fields for an authorized course", () => {
    expect(authorizeIdentityResolution(principal, state, request))
      .toEqual({
        allow: true,
        scopedSubjectRef: "opaque-A1",
        fields: ["display_name"],
        policyVersion: 3,
        mappingVersion: 8,
      });
  });

  it("rejects another tenant even with the same token", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, tenantRef: "school-B" },
    )).toEqual({ allow: false, reason: "scope_mismatch" });
  });

  it("rejects another subject or resource", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, scopedSubjectRef: "opaque-other" },
    )).toMatchObject({ allow: false });
    expect(authorizeIdentityResolution(
      principal, state, { ...request, resourceRef: "enrollment-A2" },
    )).toMatchObject({ allow: false });
  });

  it("rejects a purpose not authorized by the principal", () => {
    expect(authorizeIdentityResolution(
      principal,
      { ...state, purposeId: "course_notifications" },
      { ...request, purposeId: "course_notifications" },
    )).toEqual({ allow: false, reason: "purpose_not_authorized" });
  });

  it("rejects extra phone/email fields even for valid course access", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, requestedFields: ["display_name", "phone"] },
    )).toMatchObject({ allow: false });
  });

  it("rejects duplicate or empty field lists", () => {
    expect(authorizeIdentityResolution(
      principal, state, { ...request, requestedFields: [] },
    )).toEqual({ allow: false, reason: "fields_not_authorized" });
    expect(authorizeIdentityResolution(
      principal, state,
      { ...request, requestedFields: ["display_name", "display_name"] },
    )).toMatchObject({ allow: false });
  });

  it("does not allow resolution after rights restriction", () => {
    expect(authorizeIdentityResolution(
      principal, { ...state, processingAllowed: false }, request,
    )).toMatchObject({ allow: false });
  });

  it("does not trust an unauthenticated principal", () => {
    expect(authorizeIdentityResolution(
      { ...principal, authenticated: false }, state, request,
    )).toMatchObject({ allow: false });
  });

  it("rejects stale/inactive policy metadata", () => {
    expect(authorizeIdentityResolution(
      principal, { ...state, mappingVersion: 0 }, request,
    )).toMatchObject({ allow: false });
    expect(authorizeIdentityResolution(
      principal, { ...state, policyVersion: 0 }, request,
    )).toMatchObject({ allow: false });
  });

  it("denies calling outside object-level authorization", () => {
    expect(authorizeIdentityResolution(
      { ...principal, allowedResourceRefs: [] }, state, request,
    )).toEqual({ allow: false, reason: "resource_not_authorized" });
  });
});
```

**Giới hạn:** unit tests không chứng minh DB grants, HMAC key isolation, tenant RLS, privacy condition, reidentification risk, query inference hoặc export/backup an toàn. Cần integration/E2E, security tests, privacy review và xác minh thực tế trên từng dataflow. Không diễn tập bằng dữ liệu thật ngoài phạm vi được phê duyệt.

## 35. Migration an toàn từ bảng hợp nhất sang kiến trúc tách

Một thay đổi schema có thể gây downtime, nhân đôi dữ liệu hoặc xóa sai khi user IDs không nhất quán. Vì thế cần **strangler migration có mốc và evidence**, không chỉ `ALTER TABLE DROP COLUMN email`.

### 35.1. Các pha thực hiện

**Pha A — inventory và nguồn có thẩm quyền:** tìm bản sao PII trong DB, API, events, cache, log, dashboard, backups và vendor. Gắn loại dữ liệu, mục đích, retention, tenant và owner.

**Pha B — chuẩn bị vault/mapping:** thiết kế key strategy, IAM, network, encryption, RLS, audit, recovery, schema và data contract. Test identity merge/split, contact change và alias.

**Pha C — backfill an toàn:** tạo `person_ref` và scoped refs theo record đã xác minh. Dữ liệu cần chuyển qua kênh bảo vệ, không dump full bảng qua shared folder. Đối soát row/foreign-key/tenant, version và các bản lỗi.

**Pha D — dual read/write có guard:** domain services chuyển sang scoped refs; identity resolution qua gateway có kiểm quyền. Nếu dual write, dùng outbox/version/idempotency để tránh drift và có mốc kết thúc, không giữ pipeline song song vô hạn.

**Pha E — giảm quyền/đường cũ:** thu hồi direct vault grants khỏi analyst/domain; chặn payload email/phone mới vào business logs/events; cập nhật schemas và tests.

**Pha F — cleanup bản sao:** xử lý direct identifiers còn trong old DB columns, search, cache, warehouse, exports và processor theo scope và điều kiện đã duyệt. Backup/restore cần kế hoạch vòng đời và quyền.

**Pha G — ổn định và đo hiệu quả:** kiểm route hợp lệ vẫn vận hành, DSAR tìm được dữ liệu, không cross-tenant, login/notification không lộ thừa, token rotation/restore đúng, review theo thời gian.

### 35.2. Không xóa cột trước khi kiểm tra downstream

Một số job cũ có thể dùng email để join; nếu drop đột ngột, chúng có thể thất bại hoặc **tự tái xuất CSV cũ** để tiếp tục hoạt động. Trước khi cắt cột, phải có dependency map và phương án thay thế phù hợp quyền, không tái tạo rủi ro ở vị trí khác.

### 35.3. Không giữ dual-write mãi

Dual-write tạo thêm bản sao direct identity ở domain DB, khiến mục tiêu giảm dữ liệu thất bại. Phải xác định cửa sổ, kiểm tra drift, rollback khi cần, xử lý lỗi orphan/duplicate và dọn các bản cũ khi đủ điều kiện. “Tạm thời” mà không có mốc và owner dễ thành permanent.

### 35.4. Checklist nghiệm thu migration

- Có mapping hợp lệ cho mọi bản business có yêu cầu liên kết, không dựa email bằng nhau.
- Không có hồ sơ bị gán sai tenant hoặc người khi merge/split.
- Các dịch vụ domain không còn quyền query raw identity vault.
- API resolution trả đúng tập trường cho từng purpose.
- Analytics không có join path tới direct identifiers trừ khi có điều kiện riêng được duyệt.
- Logs, events và file export không còn chứa direct identifiers ngoài scope.
- Không làm mất lịch sử đính chính/consent, DSAR và retention references.
- Backup restore không đưa trở lại đường xử lý trái quyết định.
- Có negative tests và real-path probes, không chỉ pass unit.
- Có bằng chứng và kế hoạch xử lý những bản sao còn lại ngoài scope.

## 36. Ma trận 80 tình huống kiểm thử tách danh tính và dữ liệu nghiệp vụ

Các ca **SEP-01 đến SEP-80** dùng dữ liệu giả để kiểm không chỉ sơ đồ DB mà cả **quyền nối, khả năng suy luận, dữ liệu dẫn xuất, quyền chủ thể và vòng đời**. Kịch bản phải có **tenant, principal, purpose, subject/resource, policy version, nguồn dữ liệu, lệnh, kết quả, evidence và owner**. Một test PASS chỉ có nghĩa kiểm soát dưới điều kiện được thử; nó **không chứng minh toàn bộ dataset ẩn danh**.

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| SEP-01 | API học vụ nhận email trong payload sau khi kiến trúc tách | Schema reject hoặc chuyển qua identity intake có quyền |
| SEP-02 | Bảng nghiệp vụ mới chứa `full_name` ngoài data contract | Schema/privacy review fail |
| SEP-03 | Dịch vụ analytics cố đọc Identity Vault | IAM/network/DB deny |
| SEP-04 | Domain service dùng tài khoản superuser để JOIN vault | Least privilege audit fail |
| SEP-05 | Analyst có quyền SELECT cả mapping và điểm | Role review fail, không coi tách bảng là đủ |
| SEP-06 | Token là Base64 của email | Không công nhận là pseudonym an toàn |
| SEP-07 | Token là SHA-256(email) không khóa | Dictionary attack test đánh giá là không đủ |
| SEP-08 | Một HMAC key dùng cho cả hai đối tác | Phát hiện cross-recipient linkability |
| SEP-09 | HMAC token dùng key bí mật nhưng log in full raw email | Log minimization fail |
| SEP-10 | HMAC domain separation dùng chuỗi nối nhập nhằng | Canonical encoding/derivation test fail |
| SEP-11 | Secret key được đưa vào Git/YAML | Secret scanning/review fail |
| SEP-12 | Key bị rotate, mapping lịch sử chưa chuyển | Không mất DSAR hoặc tạo nhầm người |
| SEP-13 | UUID ngẫu nhiên nhưng dùng toàn cục qua marketing/học vụ | Linkability review fail theo mục đích |
| SEP-14 | Token tenant A được đưa vào yêu cầu giải danh tính ở B | Cross-tenant deny |
| SEP-15 | Hai học viên dùng chung email gia đình | Không merge khi chưa có bằng chứng đủ |
| SEP-16 | Email đổi nhưng `person_ref` thuộc cùng chủ thể | Domain records vẫn gắn đúng người |
| SEP-17 | Account merge nhầm phát hiện sau một tháng | Split/reconciliation và rights fix theo đúng scope |
| SEP-18 | Một tài khoản học ở hai trường | Không lộ presence/activity trường kia |
| SEP-19 | `subject_ref` đoán được nhưng không có credential | Không được query dữ liệu người khác |
| SEP-20 | Người có valid token nhưng không được quyền xem enrollment | Resource authorization deny |
| SEP-21 | Client tự đặt `purposeId=subject_rights` | Không thể cấp quyền DSAR chỉ từ tham số |
| SEP-22 | Client tự gửi `isAdmin=true` | Từ chối quyền từ payload không tin cậy |
| SEP-23 | Permission service timeout | Fail closed cho tiết lộ danh tính |
| SEP-24 | Mapping lookup service trả error khác nhau cho ID tồn tại/không | Kiểm enumeration oracle |
| SEP-25 | Request xác thực nhưng không có tenant | Resolution gate từ chối |
| SEP-26 | Request đòi thêm phone khi chỉ cần display_name | Field allowlist deny |
| SEP-27 | Request đòi 500 email trong một lần phục vụ lớp | Mass lookup controls và quota |
| SEP-28 | Instructor đổi lớp nhưng role cache chưa cập nhật | Point-of-use permission check chặn |
| SEP-29 | Contact route cache còn email sau yêu cầu hạn chế | Invalidation/current-state gate |
| SEP-30 | Log chứa response identity resolution | Audit redaction fail |
| SEP-31 | Một exception xảy ra và ghi full JWT payload | Log/secret minimization fail |
| SEP-32 | Truy vấn SQL không có tenant predicate nhưng đã có RLS role | Kiểm thực thi RLS/session context, không tin mặc định |
| SEP-33 | Caller sửa `app.current_tenant_ref` trong SQL session | Ngăn session-setting spoof và test role binding |
| SEP-34 | Owner/BYPASSRLS query được tenant khác | Admin/runbook/audit và quyền đặc thù được kiểm |
| SEP-35 | Direct DB connection không qua resolution API | Network/IAM deny |
| SEP-36 | Developer thêm trường email vào CDC event | Event schema allowlist fail |
| SEP-37 | BI pipeline dùng `SELECT *` sau thêm PII | Field contract/schema diff block |
| SEP-38 | ETL job có credential vault “để debug” | Quyền cấp dư bị phát hiện |
| SEP-39 | Ticket support chứa bản ảnh giấy tờ trong free text/attachment | Data classification/redaction review |
| SEP-40 | Bài luận có tên học viên trong nội dung | Không coi record đã vô danh chỉ nhờ token |
| SEP-41 | Cohort một người trả `AVG(score)` | Inference/small-group check deny hoặc xử lý phù hợp |
| SEP-42 | Hai query COUNT có thể trừ ra một người | Differencing/aggregate query review |
| SEP-43 | Dataset không tên nhưng có lớp học hiếm và thời gian cụ thể | Quasi-identifier risk test |
| SEP-44 | Pseudonymized dataset được đặt tag `anonymous=true` | Bắt buộc assessment, không tự chấp nhận |
| SEP-45 | Aggregate có thể liên kết với lịch công khai | Evaluator xem dữ liệu bổ trợ |
| SEP-46 | Token ổn định trên 5 năm giúp theo dõi một người | Linkability/retention review |
| SEP-47 | Token theo recipient nhưng timestamp và course hiếm vẫn ghép được | Multi-attribute inference test |
| SEP-48 | Cùng contact được gửi cho hai vendor với mã chung | Chặn correlation qua shared token |
| SEP-49 | Email processor nhận toàn bộ điểm thay vì biến template tối thiểu | Data minimization/export reject |
| SEP-50 | Notification không kiểm consent/rights cho marketing | Current-purpose gate deny |
| SEP-51 | Course notification hợp lệ nhưng thiếu quyền với resource | Tenant/resource authorization deny |
| SEP-52 | Người đại diện chưa xác minh yêu cầu xem điểm | Không tiết lộ contact/grade |
| SEP-53 | User rút consent marketing nhưng dataset analytics vẫn dùng token | Stop/propagate theo purpose |
| SEP-54 | DSAR chỉ tìm được token khóa hiện tại, bỏ qua alias cũ | Identity lineage và search scope review |
| SEP-55 | Mapping bị xóa trước khi domain data liên quan xử lý quyền | Chặn lifecycle sai thứ tự và mở review |
| SEP-56 | Vault giữ mapping vô hạn “vì có thể DSAR” | Retention necessity review fail |
| SEP-57 | Một mục đích kết thúc, mục đích khác có hồ sơ cần giữ | Ngừng mục đích cũ, giữ tối thiểu phần hợp lệ |
| SEP-58 | Legal hold cho một ticket bị áp toàn tenant | Scope narrowing, deny misuse |
| SEP-59 | Legal hold được dùng để phục vụ marketing | Purpose authorization deny |
| SEP-60 | Trạng thái quyền được reset sau restore backup cũ | Rights replay trước serving |
| SEP-61 | Version token cũ đến sau mapping rotation | Monotonic/version guard chặn sai liên kết |
| SEP-62 | Event `LearnerCreated v3` replay sau xóa v4 | Không tạo lại bản identity/domain không được phép |
| SEP-63 | Vault transaction OK nhưng enrollment insert thất bại | Saga/outbox, orphan cleanup và evidence |
| SEP-64 | Enrollment được ghi nhưng mapping lookup thất bại | Không ghép nhầm người, partial remediation |
| SEP-65 | Dùng email normalization thiếu đặc tả và merge hai người | Reject/identity review |
| SEP-66 | Một token xuất hiện ở URL rồi được ghi vào analytics log | Linkage/privacy review và minimization |
| SEP-67 | API trả tên/email hàng loạt trong error debug mode | Production debug flag policy fail |
| SEP-68 | Analyst tạo CSV joined vault+scores rồi share rộng | DLP/approval/egress test fail |
| SEP-69 | Export tạm không có retention/TTL | Lifecycle/cleanup fail |
| SEP-70 | Cloud backup chứa vault và domain chung dưới một key | Blast-radius/key/IAM/backup review |
| SEP-71 | Xóa HMAC key dùng chung làm mất mapping chứng chỉ phải giữ | Key lifecycle/continuity guard |
| SEP-72 | Nhân viên vẫn có quyền vault sau chuyển vai trò | IAM deprovision review |
| SEP-73 | Một vendor độc lập dùng token cho mục đích riêng ngoài hợp đồng | Role/purpose/legal review |
| SEP-74 | AI prompt chứa email trong nội dung dù metadata đã tách | Prompt classification/redaction fail |
| SEP-75 | Embedding có thể truy ngược bài luận gốc | Không coi vector là anonymous |
| SEP-76 | Model output tiết lộ chi tiết người trong training | Memorization/leakage test và remediation |
| SEP-77 | Một pipeline tự đổi token HMAC khi rotate nhưng không sync DSAR | Versioned lookup/reconciliation fail |
| SEP-78 | Phần báo cáo ghi “dữ liệu đã ẩn danh hoàn toàn” nhưng có mapping | Sửa phân loại, ghi pseudonymized |
| SEP-79 | Thêm BI table mới và không có data map/owner/purpose | Release gate chặn hoặc yêu cầu bổ sung |
| SEP-80 | System tests PASS nhưng mapping vault trong unprotected support export | Egress/backup/inventory test phát hiện |

### 36.1. Những trục cần test bổ sung

**Không chỉ unit tests của endpoint:** cần kiểm DB grants, real RLS, IAM inheritance, API object-level checks, cache, event schema, data lineage, backup restore, vendor callbacks, support attachments, analytics queries, AI prompts và behavior khi policy không khả dụng.

**Không chỉ test khi “happy path”:** thử đổi tenant, purpose, role, mapping version, email, account merge, partial failure, source lag, task retry, key rotation và restore. Sự cố identity thường xảy ra ở **đường vòng** chứ không phải flow chuẩn.

**Không tự tạo vi phạm khi test:** dùng synthetic persons/records trong môi trường được phép, không gửi email/phone thật sang vendor sandbox hoặc làm lộ dữ liệu học viên khi kiểm khả năng reidentification.

## 37. Case study: tách dữ liệu học viên cho nền tảng nhiều trường

### 37.1. Bối cảnh

Nền tảng A hỗ trợ **Trường X và Trường Y**. Một học viên P đang học ở cả hai trường nhưng mục đích và quyền mỗi trường khác nhau. Hệ thống ban đầu có bảng `students_all` dùng email làm khóa nối trong CRM, học vụ, analytics và gửi email. Nhân viên phân tích muốn so sánh tỷ lệ hoàn thành khóa; nhân viên hỗ trợ cần xác minh học viên; nhóm AI muốn dự báo rủi ro bỏ học.

Dữ liệu gồm tên, email, số điện thoại, năm sinh, trường, lớp, tiến độ, điểm, chứng chỉ, ticket, attachment, dữ liệu hành vi, lựa chọn tiếp thị và AI risk score. Bảng cũ bị sao chép qua warehouse và cloud backup; một vendor email giữ danh bạ; một SaaS hỗ trợ chứa phần ảnh giấy tờ khi học viên nhờ xác minh.

### 37.2. Thiết kế đề xuất

| Thành phần | Dữ liệu được giữ | Điều cần chứng minh |
| --- | --- | --- |
| Identity Vault | Contact, person_ref, alias có căn cứ | Quyền đọc hẹp, lưu/mã hóa phù hợp |
| Mapping X | `person_ref ↔ scoped_X_ref` theo purpose | Không tra ngược từ Y |
| Mapping Y | `person_ref ↔ scoped_Y_ref` theo purpose | Không expose toàn bộ sự hiện diện X |
| Domain X | Enrollment, grade, progress của X theo token X | Không có direct email |
| Domain Y | Enrollment, grade, progress của Y theo token Y | Cross-tenant isolation |
| Notification | Route email tối thiểu theo từng tác vụ | Rights/consent và recipient gate |
| Support | Case metadata + identity resolution có quyền | Không đọc mọi điểm và file giấy tờ |
| Warehouse | Projection/các tổng hợp phù hợp mục đích | Không có raw vault; kiểm small groups |
| AI feature store | Feature có scope, không full profile | Review inference, logging, retention |
| Search/cache | Bản được phép, version và invalidation | Không leakage từ alias/index cũ |
| Vendor | Dataset tối thiểu theo contract | Không ghép nhiều mục đích |
| Backup | Mapping/vault/domain snapshots có quyền riêng | Restore apply current rights |

### 37.3. Luồng “người học vừa đăng ký khóa”

**Trước thay đổi:** API ghi một row có email và điểm; job analytics sao chép row; vendor email nhận full record; dashboard có thể JOIN bảng identity. **Sau thay đổi:** identity service lưu contact và cấp scoped refs riêng X/Y. Domain services chỉ lưu enrollment/grades theo scoped refs. Notification Service gọi một đường resolution được duyệt cho từng thông báo; analytics chỉ nhận projection cần thiết. Tất cả downstream có rule xử lý quyền và retention.

### 37.4. Luồng “học viên P rút đồng ý tiếp thị X”

1. Privacy Service xác minh chủ thể và purpose marketing X.
2. Mapping Service tìm đúng **scoped_ref X** và các bản ở vendor/campaign/BI theo data map.
3. Contact Resolution Gate dừng phục vụ thông tin liên hệ cho marketing X theo decision.
4. Worker xử lý profile, cache, search, campaign export, email processor và tập dẫn xuất trong phạm vi.
5. Việc gửi thông báo học vụ Y và hồ sơ chứng chỉ hợp lệ không bị xóa mù.
6. Backup/restore guard bảo đảm consent cũ không hồi sinh khi phục hồi.
7. Evidence ghi trường hợp còn giữ hợp lệ hoặc đích chưa có xác minh.

### 37.5. Luồng “học viên P yêu cầu truy cập/sửa điểm”

- Identity/DSAR xác minh quyền theo tenant X/Y và quan hệ học viên.
- Mapping trả scoped ref đúng tenant và các enrollment thuộc phạm vi được phép.
- Học vụ trả điểm có source/version; nếu cần sửa, đính chính ở source rồi propagate.
- Khi xây bản sao cho chủ thể, **không chứa điểm của học viên khác hoặc nội dung người thứ ba ngoài phạm vi**.
- Quyền lookup được audit tối thiểu và không trở thành endpoint mass detokenization cho Support.

### 37.6. Kịch bản thất bại giả lập

Một kỹ sư cũ tạo `studentHash = SHA256(lowercase(email))`, dùng đồng nhất cho warehouse, AI và vendor email. Khi trường X yêu cầu giảm liên kết, hệ thống chỉ bỏ cột email nhưng giữ hash. Vendor Y có thể băm email từ danh sách liên hệ của mình và liên kết bản X/Y, trong khi cohort lớp hiếm còn tiết lộ điểm. **Đây không phải ẩn danh**, và thiết kế mới nên tránh hash không khóa làm khóa chia sẻ, phân vùng token theo purpose/recipient, giảm thuộc tính hiếm và đánh giá khả năng inference.

### 37.7. Điều kiện nghiệm thu

1. Analyst không truy được contact từ quyền warehouse.
2. Instructor X chỉ resolve tên đúng học viên thuộc lớp X được giao.
3. Support không thể dò học viên có đăng ký tại Y thông qua lookup ở X.
4. Notification Y không nhận điểm/chứng chỉ của X.
5. Cross-tenant tokens không tự cho phép join, kể cả từ exports.
6. Account đổi email vẫn giữ đúng history; merge/split không nhầm người.
7. DSAR có thể tìm đúng bản sao khi mapping còn cần thiết.
8. Consent withdrawal của X không phá hoạt động hợp lệ của Y.
9. Kết quả analytics được kiểm small groups và dữ liệu bổ trợ trước công bố.
10. Mapping key, token, secret và profile không rơi vào log/queue ngoài scope.
11. Mọi processor, backup và search/cache có data lineage/retention/rights.
12. Tuyên bố “pseudonymized” có bằng chứng; tuyên bố “anonymous” cần đánh giá riêng.

## 38. Diễn tập kiểm thử triển khai và vận hành

### 38.1. Chuẩn bị fixture

Tạo **hai học viên giả** có cùng email mô phỏng trong tenant test X/Y và một học viên khác có khóa học hiếm; mỗi người có scoped refs độc lập. Thêm dữ liệu giả về tiến độ, điểm, ticket, consent và lịch sử đổi email. Dùng vault giả có kiểm soát và doanh nghiệp test service, tuyệt đối không đưa tên/điện thoại thật vào hồ sơ kiểm thử.

### 38.2. Kịch bản diễn tập

1. Xác minh dữ liệu học vụ không chứa trực tiếp email/tên trong các bảng/events ngoài scope.
2. Kết nối bằng role domain service, thử `SELECT` vào identity schema → phải từ chối.
3. Tạo request giảng viên X xem tên đúng resource → chỉ trả `display_name`.
4. Yêu cầu thêm phone/email ngoài purpose → reject.
5. Cố dùng token X tại Y, token của người khác cùng X và resource không có quyền → deny.
6. Dùng sai `app.current_tenant_ref` trong session SQL test → không được vượt tenant.
7. Tạo analytics cohort 1 người → suppression/assessment path hoạt động.
8. So sánh hash email không khóa qua hai recipients → có thể liên kết, test chứng minh rủi ro.
9. Sinh token riêng recipient/purpose và test không có link trực tiếp nếu không có mapping.
10. Thay email của một học viên → domain record vẫn đúng người.
11. Cố merge hai học viên chung email → identity review phải ngăn.
12. Tạo một yêu cầu DSAR có xác minh → tìm đúng scoped refs có điều kiện.
13. Đổi consent marketing X trong lúc gửi event cũ → caller không nhận route sau quyền đổi.
14. Chạy một pipeline analytics khi schema mới thêm email → contract fail.
15. Thêm AI prompt có tên/địa chỉ trong free text → privacy guard/assessment.
16. Lộ một token trong log → phát hiện/mở incident review và xem retention.
17. Cắt điện giữa tạo mapping và enrollment → idempotent remediation.
18. Khôi phục backup cũ vào vùng cách ly; áp rights/correction trước serving.
19. Kiểm tra bản export tạm đã được xóa/hạn chế đúng thời hạn giả lập.
20. Tổng hợp evidence với mỗi test: principal, scope, output, reason, node và owner.

### 38.3. Tiêu chí pass/fail

| Trục | Pass | Fail |
| --- | --- | --- |
| Domain isolation | Không có direct identifiers mặc định | Copy full profile trong events |
| Mapping security | Resolution qua quyền và purpose | Bất kỳ token nào cũng trả email |
| Multi-tenant | Token/row không vượt X/Y | Email dùng chung gây join xuyên tenant |
| Quasi-identifiers | Có risk/disclosure controls | Gắn nhãn ẩn danh vì bỏ cột tên |
| Contact changes | Version và lineage đúng | Tạo hồ sơ mới hoặc merge nhầm |
| Consent/DSAR | Chuyển trạng thái đúng scope | Không tìm dữ liệu hoặc tiếp tục tiếp thị |
| Vendor/AI | Chỉ trường và mục đích được phép | Raw PII trong exports/prompts |
| Key management | Secret tách, rotation/recovery đúng | Lộ key hoặc phá liên kết hợp lệ |
| Restore | Policy hiện hành áp trước phục vụ | Hồi sinh mapping hoặc quyền cũ |
| Evidence | Mô tả giảm rủi ro và tồn dư thực | “Anonymous 100%” không có chứng minh |

**Không dùng chính việc thử tái nhận diện trên dữ liệu thật làm nguồn rò rỉ mới.** Chỉ tiến hành trong phạm vi được phê duyệt với dữ liệu giả/được xử lý phù hợp, quyền, bảo mật kết quả và chính sách retention của bằng chứng.

## 39. Phản mẫu phổ biến và cách thay thế

| Phản mẫu | Hệ quả | Cách thay |
| --- | --- | --- |
| “Đã chuyển tên sang bảng khác là anonymized” | Vẫn có mapping và inference | Phân loại pseudonymized, đánh giá tái nhận diện |
| “Hash email bằng SHA-256 là đủ” | Dễ dictionary/linkability | Random refs hoặc HMAC scoped có secret/guard |
| “Dùng một user ID ở mọi mục đích cho tiện” | Correlation và function creep | Scoped subject refs và controlled joins |
| “UUID không đoán được nên khỏi authorization” | IDOR khi ID bị lộ | Object/tenant/purpose checks |
| “Chỉ cần tách schema, DBA thấy cả hai vẫn ổn” | Trust boundary giả | Least privilege, role/network/backup separation |
| “RLS là đủ, client set tenant tùy ý” | Cross-tenant leakage | Trusted tenant context, verify role/session |
| “Cấp analyst quyền vault để debug” | Mass linking/overcollection | Resolution service hoặc aggregate |
| “Token HMAC công khai key cho vendor” | Dictionary/linkage, key compromise | Recipient-specific keys, key stewardship |
| “Chuyển full contact vào event stream rồi consumer tự bỏ” | Bản sao PII vô hạn | Event field allowlist tại nguồn |
| “Notification cần email nên cho cả bảng điểm” | Tiết lộ quá phạm vi | Task-level contact resolution |
| “Đổi email thì phải tạo học viên mới” | Trùng/mất lịch sử | Stable private person ref + versions |
| “Cùng email thì chắc cùng một người” | Merge nhầm học viên | Verified identity resolution, no approximate overwrite |
| “Tách dữ liệu rồi không cần DSAR” | Vi phạm quyền do còn liên kết | Protected mapping và rights workflow |
| “Vì DSAR nên giữ mapping vĩnh viễn” | Kéo dài PII không căn cứ | Retention theo purpose/nghĩa vụ thật |
| “Bỏ direct ID là AI data vô danh” | Free text/vector/model vẫn tiết lộ | Classification, risk evaluation, governance |
| “Nhóm một học viên vẫn là thống kê aggregate” | Có thể suy ra điểm cá nhân | Suppression/other disclosure controls |
| “Ẩn danh là trạng thái vĩnh viễn cho mọi đối tác” | Dữ liệu bổ trợ/công nghệ thay đổi | Contextual review và threat model |
| “Gỡ email khỏi DB là gỡ ở mọi nơi” | Logs/warehouse/exports còn | Dataflow copy inventory + cleanup |
| “Quay key HMAC là xóa được tất cả” | Old copies/mapping và key backup còn | Key lifecycle, copy management, evidence |
| “Support chỉ cần role admin là xem mọi tên” | Truy cập thừa và enumeration | Object-level scoped resolution |
| “Xuất dữ liệu để chứng minh đã pseudonymized” | Tạo bản sao kết hợp identity+grades | Metadata/evidence tối thiểu |
| “Backup không cần xem vì đã tách ở production” | Restore làm lộ mapping và quyền cũ | Vault/domain backup separation và rights replay |
| “Cùng mục đích thì giữ mãi token ổn định” | Theo dõi không cần thiết | Retention và rotation theo nhu cầu |
| “Cứ tăng pseudonym complexity để bảo mật” | Phức tạp gây mapping drift/lỗi quyền | Thiết kế dựa threat model, test và owner |
| “DPA không cần khi dữ liệu chỉ có token” | Vẫn là PII và nghĩa vụ bên xử lý | Phân vai và thỏa thuận đúng pháp luật |

## 40. Checklist thiết kế tách dữ liệu nhận diện

- [ ] Đã xác định controller/processor, mục đích, phạm vi và yêu cầu minh bạch.
- [ ] Đã lập inventory direct identifiers, quasi-identifiers, free text và derived data.
- [ ] Có data map từ intake tới source, cache, search, warehouse, AI, vendor, backup.
- [ ] Những dịch vụ không cần danh tính **không có quyền/đường trực tiếp** tới vault.
- [ ] Identity Vault và Mapping Registry có IAM, network, key/backup controls riêng theo rủi ro.
- [ ] Person ref, scoped subject ref và business resource ref được phân biệt.
- [ ] Token scope theo tenant/purpose/recipient khi cần giảm khả năng liên kết.
- [ ] Không dùng email/phone/CCCD, Base64 hay hash không khóa làm định danh “ẩn danh”.
- [ ] Nếu dùng HMAC, key bí mật, context canonical, domain separation và rotation/recovery có thiết kế.
- [ ] Không tái sử dụng HMAC key/token chung cho nhiều đối tác khi không cần.
- [ ] Mapping có version, uniqueness, audit, merge/split/correction và lifecycle.
- [ ] API resolution kiểm authn, resource, tenant, purpose, field allowlist, rights/consent.
- [ ] Không tin `role`, `purposeId`, `approved` hoặc tenant từ client tự khai.
- [ ] Break-glass nếu có phải giới hạn/giám sát/phê duyệt/hậu kiểm.
- [ ] Object-level authorization được áp cả khi caller biết token hợp lệ.
- [ ] RLS/session-context được kiểm thực tế, không coi biến session do caller đặt là nguồn tin cậy.
- [ ] Không ghi full identity mapping hoặc raw PII trong log/telemetry.
- [ ] Events/ETL/BI chỉ chuyển field được phép, không `SELECT *` theo mặc định.
- [ ] Aggregate/small-group được đánh giá inference và dữ liệu bổ trợ trước khi phát hành.
- [ ] Không tự gọi pseudonymized dataset là anonymous.
- [ ] Với dữ liệu trẻ em/nhạy cảm, đã đánh giá rủi ro và điều kiện riêng.
- [ ] Notification/Support/DSAR workflows chỉ giải danh tính khi cần và hợp lệ.
- [ ] Account merge/split, đổi email, alias và cross-tenant không làm nhầm người.
- [ ] Quyền chủ thể vẫn tìm được những data copies có thể liên kết khi cần.
- [ ] Consent withdrawal, erasure, correction, restriction propagate theo purpose.
- [ ] Retention mapping/vault/business/exports/derived/backup được xác định riêng.
- [ ] Không xóa mapping quá sớm làm mất khả năng thực hiện nghĩa vụ trên data còn lại.
- [ ] Không giữ mapping quá lâu chỉ vì “có thể cần sau”.
- [ ] AI prompts, embeddings, training/eval logs và vendor data được xem là các nguồn có thể lộ nhận diện.
- [ ] Vendor có hợp đồng, mục đích, recipient-specific data scopes và kiểm soát subprocessor.
- [ ] Backup restore áp rights/correction và mapping version trước khi serving.
- [ ] Key rotation/crypto erasure không phá dữ liệu ngoài scope hoặc còn cần giữ hợp lệ.
- [ ] Có negative tests cross-tenant, purpose escalation, token attack, inference và merge/split.
- [ ] New feature/schema/index phải qua privacy/release gate trước khi tạo bản sao PII mới.
- [ ] Có owner, SLA, incident response, evidence tối thiểu và review định kỳ.
- [ ] Chỉ tuyên bố mức bảo vệ/ẩn danh tương ứng với đánh giá thực, không cam kết tuyệt đối.

## 41. Câu hỏi ôn tập và bài tập thực hành

### 41.1. Câu hỏi tự kiểm tra

1. Dữ liệu nhận diện trực tiếp khác định danh gián tiếp như thế nào?
2. Điểm học viên chỉ có UUID còn có thể là dữ liệu cá nhân không?
3. Vì sao chuyển email sang bảng khác chưa đủ gọi là anonymization?
4. GDPR Điều 4(5) nhấn mạnh vai trò của “thông tin bổ sung” ra sao?
5. Những yếu tố nào cần cân nhắc theo Recital 26 khi xác định khả năng nhận diện?
6. Domain service có thực sự cần biết tên để lưu bài nộp không?
7. Mapping registry có thể chứa dữ liệu cá nhân không?
8. Vì sao không nên dùng email làm khóa chính cho enrollment?
9. Token ngẫu nhiên khác HMAC deterministic trong khả năng nối dữ liệu?
10. HMAC key bị lộ có thể dẫn tới kiểu tấn công nào với email?
11. Vì sao token theo recipient/purpose giúp giảm khả năng liên kết?
12. Hạn chế của tokenization khi free text đã chứa tên là gì?
13. Hash email không khóa có thể bị dictionary attack như thế nào?
14. Mã hóa email at rest có đồng nghĩa email được ẩn danh không?
15. API resolution phải kiểm những điều kiện nào trước khi trả tên?
16. Vì sao biết một UUID hợp lệ không đủ quyền xem hồ sơ?
17. Nguy cơ khi đặt `tenantId` trong query chỉ bằng client-supplied setting?
18. Vì sao tài khoản DBA có thể làm suy yếu phân tách hai schema?
19. DSAR được thực hiện ra sao nếu tên và điểm nằm hai store?
20. Khi nào việc xóa mapping quá sớm gây khó thực hiện quyền?
21. Vì sao không giữ mapping vô hạn chỉ để dự phòng?
22. Đổi email có nhất thiết tạo một person_ref mới không?
23. Khi hai anh chị em dùng chung email, nguy cơ merge là gì?
24. Một báo cáo aggregate một người có an toàn để phát hành không?
25. Khả năng infer từ timestamp và môn hiếm ảnh hưởng kết luận ẩn danh thế nào?
26. Embedding và AI feature còn có thể nhận diện một người không?
27. Việc tách có thay consent/retention/lawful basis không?
28. Làm thế nào test rằng vendor không nối dữ liệu giữa hai mục đích?
29. Vì sao backup cũ có thể phục hồi mapping đã bị hạn chế?
30. Điều kiện nào khiến nên chọn aggregate thay vì tokenized individual data?

### 41.2. Bài tập thiết kế

Một nền tảng học tập cho trường A/B hiện có bảng:

```text
student_id, full_name, email, phone, birth_year,
school_id, course_id, enrollment_id, grade,
attendance, support_text, consent_marketing,
event_time, device_id, risk_score
```

Dữ liệu được dùng để: cấp khóa học, gửi thông báo, chấm điểm, tư vấn học viên, phân tích hoàn thành khóa, chạy AI dự báo, đối soát chứng chỉ và gửi email marketing. Một học viên có thể đăng ký ở cả hai trường. Người học có thể rút consent marketing, yêu cầu xóa/sửa trong những điều kiện luật áp dụng.

**Yêu cầu:**

1. Phân loại các trường thành direct identifiers, indirect identifiers, domain, sensitive/context và derived data.
2. Vẽ dataflow hiện tại có ít nhất 8 bản sao/consumer.
3. Phân tích rủi ro một nhân viên BI được `SELECT *` và quyền join email với điểm.
4. Đề xuất tối thiểu bốn thành phần **Identity Vault, Scoped Mapping, Business Store, Resolution Gate**.
5. Thiết kế `person_ref` và token riêng tenant/purpose; nêu chỗ cần và không cần stable join.
6. Thiết kế schema/domain contract giữ quan hệ đúng người và đúng tenant.
7. Đề xuất luồng đăng ký học viên và phản hồi khi vault tạo thành công nhưng domain insert thất bại.
8. Viết API resolution trả tên cho giảng viên đúng lớp; không trả email/phone dư.
9. Thiết kế notification email dùng contact route tối thiểu và rights state hiện hành.
10. Thiết kế DSAR lookup tìm mọi scoped refs được phép mà không mở mass detokenization.
11. Giải thích xử lý đổi email và merge hai học viên có cùng email gia đình.
12. Phân tích nguy cơ `SHA256(lowercase(email))` khi cùng mã gửi tới hai đối tác.
13. Đề xuất HMAC hoặc random token **theo threat model**, không khẳng định vô danh.
14. Viết policy ngăn analyst tra mapping khi chỉ cần aggregate.
15. Mô tả một query aggregate và cách phát hiện small-group inference.
16. Thiết kế kiểm thử cho dataset điểm của một lớp có đúng một học viên.
17. Nêu cách giảm PII trong AI prompts/training/feature store và giới hạn khả năng xóa model.
18. Thiết kế retention của vault, mapping, domain data, vendor, logs và backups theo mục đích.
19. Lập kế hoạch migration có dual-write period giới hạn và cách cleanup direct identifiers cũ.
20. Tạo ít nhất **20 negative test cases** (cross-tenant, client purpose spoof, HMAC dictionary, right withdrawal, stale rights, restore, support free text).
21. Đề xuất KPI chứng minh giảm quyền liên kết thay vì chỉ đếm cột đã loại bỏ.
22. Viết báo cáo kết luận phân biệt **pseudonymized** với **anonymized** có phạm vi và evidence.

**Tiêu chí:** Lời giải phải thể hiện **giảm dữ liệu trực tiếp, khả năng liên kết theo ngữ cảnh, quản trị thông tin bổ sung và key, tenant/purpose/object authorization, quyền chủ thể, luồng sao chép và bằng chứng đánh giá rủi ro tái định danh**. Không chấp nhận “hash email rồi xóa cột tên” như phương án ẩn danh hoàn chỉnh.

## 42. Ghi nhớ và nguồn tham khảo

- **Tách dữ liệu nhận diện khỏi dữ liệu nghiệp vụ giảm quyền tiếp cận đồng thời**, không tự làm dữ liệu trở thành vô danh.
- **Pseudonymized data thường vẫn là dữ liệu cá nhân** khi có khả năng quy về chủ thể thông qua thông tin bổ sung/khả năng nhận diện.
- **Ẩn danh cần đánh giá thực chất**: nhìn cả dữ liệu bổ trợ, đặc điểm nhóm, nguy cơ singling out, linkability và inference.
- **Opaque/scoped token và vault** hỗ trợ giảm liên kết nhưng cần IAM, bảo vệ khóa, purpose và tenant.
- **ID không phải secret authorization**; người biết token vẫn phải được xác minh quyền đến đúng tài nguyên.
- **Contact resolution chỉ xảy ra khi thật sự cần**, trả field allowlist và audit tối thiểu.
- **Hash email trần, HMAC key chung, token toàn cục** thường tạo liên kết/dò đoán dễ hơn mong muốn.
- **Free text, logs, exports, warehouse, embeddings và backups** có thể chứa PII dù schema nghiệp vụ đã tách.
- **DSAR, retention, consent và deletion không biến mất**: phải có mapping và lineage được bảo vệ để thực hiện đúng quyền.
- **Privacy by Design là quản trị toàn vòng đời**: intake, xử lý nghiệp vụ, chia sẻ, analytics, AI, thay đổi tài khoản, backup và ngừng dùng.

**Nguồn chính thức và tài liệu kỹ thuật:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — văn bản chính thức, có hiệu lực 01/01/2026, đối chiếu quy định về dữ liệu cá nhân, xóa/hủy/khử nhận dạng và quyền.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — hướng dẫn thực hiện Luật, có hiệu lực 01/01/2026.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Điều 4(1), 4(5), 5, 6, 9, 12–22, 25, 28, 32, 35 và Recital 26.
4. [EDPB — Guidelines 01/2025 on Pseudonymisation](https://www.edpb.europa.eu/documents/guideline/guidelines-012025-on-pseudonymisation_en) — **bản v1 phát hành cho tham vấn công khai (17/01/2025)**; tham khảo về khái niệm và thực hành, không phải văn bản luật, cần kiểm phiên bản mới khi áp dụng.
5. [ENISA — Pseudonymisation techniques and best practices](https://www.enisa.europa.eu/publications/pseudonymisation-techniques-and-best-practices) — báo cáo kỹ thuật 2019 về actor, threat models, dictionary/brute force và phương pháp mã hóa/token.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro quyền riêng tư.
7. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — quyền theo người dùng/tài nguyên/hành động và deny by default.
8. [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — quản trị khóa và bảo vệ dữ liệu mã hóa.
9. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — tránh ghi PII và bí mật không cần vào log.
10. [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) — tránh cho client tự đặt role/owner/purpose/approval nhạy cảm.
11. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — xử lý môi trường lưu trữ phù hợp rủi ro khi kết thúc vòng đời.

Bài này là **tài liệu học thuật và thiết kế hệ thống**, không phải lời khẳng định tuân thủ pháp luật cho một tổ chức cụ thể. Khi áp dụng với dữ liệu thật, phải đối chiếu **luật và nghĩa vụ theo hoạt động, vai trò các bên, mô hình tái định danh, quyền xử lý, dữ liệu trẻ em/nhạy cảm, dataflow và bằng chứng test thực tế**.

**Câu hỏi cuối cùng để đánh giá kiến trúc:** “Nếu một người chỉ có quyền truy vấn **điểm và tiến độ**, họ có thể biết học viên là ai qua **mapping, token, các trường hiếm, log, BI, vendor hoặc API** không? Nếu câu trả lời là ‘có’, đường nối đó **cần thiết, hợp lệ, được kiểm soát và được giám sát**, hay chỉ tồn tại vì từ đầu chúng ta giữ mọi thông tin trong một bảng?”



