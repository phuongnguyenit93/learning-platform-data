# Các chức năng Identify-P, Govern-P

## 1. Identify-P và Govern-P giải quyết hai câu hỏi nền tảng

Một tổ chức triển khai ứng dụng chăm sóc khách hàng, nền tảng học tập và hệ thống phân tích. Mỗi hệ thống thu thập một phần dữ liệu, dùng nhiều nhà cung cấp, tạo thêm dữ liệu dẫn xuất và lưu bản sao ở nhiều nơi. Khi lãnh đạo hỏi “chúng ta đang xử lý dữ liệu cá nhân nào, vì mục đích gì, ai chịu trách nhiệm và rủi ro nào cần được ưu tiên?”, nhóm kỹ thuật thường phải ghép thông tin từ sơ đồ kiến trúc, hợp đồng, bảng dữ liệu, ticket và hiểu biết cá nhân.

Hai chức năng **Identify-P** và **Govern-P** trong NIST Privacy Framework giúp tổ chức giải quyết phần nền tảng này:

- **Identify-P (Xác định):** hiểu bối cảnh nghiệp vụ, dữ liệu cá nhân, hoạt động xử lý, luồng dữ liệu và hệ sinh thái các bên tham gia; xác định những tác động/rủi ro quyền riêng tư có thể phát sinh.
- **Govern-P (Quản trị):** thiết lập chính sách, chiến lược quản lý rủi ro, vai trò và trách nhiệm, đào tạo, giám sát và rà soát để tổ chức quản lý rủi ro quyền riêng tư một cách có trách nhiệm.

Có thể ghi nhớ hai câu hỏi thực hành: **Identify-P giúp trả lời “Chúng ta đang xử lý dữ liệu gì, ở đâu, với ai và vì sao?”; Govern-P giúp trả lời “Ai chịu trách nhiệm, tổ chức quyết định và kiểm soát rủi ro đó như thế nào?”**

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chương **Framework và tiêu chuẩn** đặt hai chức năng này làm nền tảng cho việc bảo vệ dữ liệu cá nhân xuyên suốt vòng đời: xác định mục đích, tối thiểu hóa thu thập, minh bạch, Privacy by Design, kiểm soát chia sẻ, lưu giữ và xóa, đáp ứng quyền của chủ thể dữ liệu, đánh giá tác động quyền riêng tư và cải tiến liên tục.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò và mối quan hệ giữa Identify-P và Govern-P.
- Lập danh mục dữ liệu và bản đồ hoạt động xử lý, luồng dữ liệu, mục đích, cá nhân và bên tham gia.
- Phân biệt kiểm kê dữ liệu với quản trị rủi ro; hiểu vì sao có inventory chưa đồng nghĩa đã quản lý tốt quyền riêng tư.
- Xây dựng chính sách, vai trò, chiến lược rủi ro, hoạt động đào tạo và cơ chế rà soát.
- Liên kết kết quả Identify-P/Govern-P với DPIA/PIA, quản lý nhà cung cấp, kiến trúc và kiểm thử.
- Tạo hồ sơ bằng chứng để biết ai sở hữu dữ liệu, ai quyết định, kiểm soát nào đang có và vấn đề nào còn mở.

## 2. Vị trí của Identify-P và Govern-P trong NIST Privacy Framework

NIST Privacy Framework là một khung công việc tự nguyện, dựa trên kết quả (outcome-based), giúp tổ chức quản lý rủi ro quyền riêng tư khi xây dựng, vận hành hoặc sử dụng sản phẩm và dịch vụ. Khung cung cấp cấu trúc chung để các nhóm kỹ thuật, nghiệp vụ, pháp lý, an ninh và lãnh đạo cùng trao đổi về rủi ro quyền riêng tư.

Trong Core của NIST Privacy Framework 1.0, các chức năng cấp cao gồm:

| Function | Mục đích chính | Vai trò trong quản lý privacy |
| --- | --- | --- |
| **Identify-P** | Phát triển hiểu biết về hoạt động xử lý và rủi ro liên quan | Xây dựng inventory, data map, bối cảnh và nhận diện tác động |
| **Govern-P** | Thiết lập cách tổ chức quản lý rủi ro quyền riêng tư | Chính sách, chiến lược rủi ro, trách nhiệm, đào tạo và giám sát |
| **Control-P** | Phát triển và triển khai hoạt động xử lý dữ liệu theo cách quản lý rủi ro | Hỗ trợ cá nhân thực hiện lựa chọn và quyền; quản lý dữ liệu được xử lý |
| **Communicate-P** | Cho phép tổ chức và cá nhân hiểu cách dữ liệu được xử lý và rủi ro liên quan | Thông báo, minh bạch và trao đổi thông tin phù hợp |
| **Protect-P** | Bảo vệ dữ liệu khỏi truy cập, sử dụng, tiết lộ hoặc sửa đổi trái phép | Kiểm soát truy cập, bảo vệ dữ liệu, an ninh và xử lý sự cố |

Bài này tập trung vào Identify-P và Govern-P. Hai chức năng có quan hệ chặt với những chức năng còn lại: Identify-P cung cấp hiểu biết để chọn hoạt động Control-P, Communicate-P và Protect-P phù hợp; Govern-P xác lập cách tổ chức ra quyết định, phân bổ nguồn lực và giám sát toàn bộ chương trình.

**Không nên hiểu năm chức năng là năm giai đoạn tuyến tính.** Chúng bổ trợ và lặp lại. Thay đổi mục đích, thêm nhà cung cấp, phát hiện sự cố hoặc một yêu cầu mới của chủ thể dữ liệu có thể làm tổ chức phải cập nhật inventory, đánh giá lại rủi ro và thay đổi chính sách.

### Core, Profiles và Implementation Tiers

NIST Privacy Framework còn có các thành phần giúp tổ chức dùng khung phù hợp với bối cảnh:

- **Core:** tổ chức các kết quả quyền riêng tư thành Functions, Categories và Subcategories.
- **Profiles:** diễn đạt những kết quả hiện tại hoặc mục tiêu mà tổ chức lựa chọn dựa trên nhu cầu, nghĩa vụ, chiến lược và mức chấp nhận rủi ro.
- **Implementation Tiers:** mô tả mức độ chặt chẽ, lặp lại và tích hợp của cách tổ chức quản lý rủi ro quyền riêng tư.

Tổ chức có thể so sánh Current Profile với Target Profile để xác định khoảng trống. Không nên coi một Tier cao hơn là chứng nhận pháp lý hoặc bằng chứng tự động rằng mọi hoạt động xử lý đều tuân thủ.

## 3. Identify-P: hiểu dữ liệu, bối cảnh và hệ sinh thái xử lý

Identify-P giúp tổ chức phát triển hiểu biết về dữ liệu được xử lý, môi trường nghiệp vụ, hệ sinh thái xử lý và những rủi ro quyền riêng tư liên quan. Một sơ đồ hệ thống chỉ có tên database hoặc service thường chưa đủ. Cần biết **dữ liệu nào, của ai, vì mục đích gì, đi qua đâu, ai có thể truy cập và điều gì có thể xảy ra với cá nhân**.

Trong Core của NIST Privacy Framework 1.0, Identify-P có bốn Categories:

| Category | Câu hỏi thực hành | Đầu ra thường dùng |
| --- | --- | --- |
| **ID.IM-P — Inventory and Mapping** | Có những hệ thống, dữ liệu, thành phần, luồng và tương tác nào? | Data inventory, data-flow map, system/component inventory |
| **ID.BE-P — Business Environment** | Mục tiêu, vai trò, nhu cầu và yêu cầu của tổ chức là gì? | Mô tả nghiệp vụ, mục đích, yêu cầu, bên liên quan |
| **ID.DE-P — Data Processing Ecosystem** | Ai tham gia xử lý, quan hệ và phụ thuộc với họ ra sao? | Danh sách controller/processor/recipient/vendor và luồng chuyển giao |
| **ID.DP-P — Data Processing** | Dữ liệu được xử lý như thế nào và việc xử lý có thể ảnh hưởng cá nhân ra sao? | Activity inventory, purpose mapping, rủi ro và tác động xử lý |

Các mã trên là mã Category thuộc NIST Privacy Framework Core 1.0. Khi tổ chức áp dụng một phiên bản khung hoặc hướng dẫn cập nhật, cần dùng đúng tài liệu phiên bản đã được phê duyệt trong chương trình.

### 3.1. ID.IM-P — Inventory and Mapping

**Inventory** trả lời “có những gì”; **mapping** trả lời “chúng liên kết và trao đổi với nhau thế nào”. Hai phần phải đi cùng nhau.

Một inventory hữu ích có thể bao gồm:

- Hệ thống, ứng dụng, API, database, bảng, object storage, search index và feature store;
- Nhóm dữ liệu cá nhân và dữ liệu dẫn xuất;
- Nguồn thu thập, nơi lưu, nơi truy cập, nơi xuất và điểm xóa;
- Thành phần kỹ thuật, service account, SDK, job và pipeline;
- Quyền truy cập theo vai trò, mục đích và trường dữ liệu;
- Môi trường development, test, staging, production, analytics và backup.

Một bản đồ dữ liệu tốt thể hiện **đường đi và ranh giới tin cậy**, không chỉ một danh sách máy chủ:

~~~mermaid
flowchart LR
    U[Người dùng] --> WEB[Ứng dụng web/mobile]
    WEB --> API[API Gateway]
    API --> S[Customer Service]
    S --> DB[(Customer DB)]
    S --> Q[Event Queue]
    Q --> N[Notification Service]
    N --> V[Email Provider]
    DB --> A[Analytics Pipeline]
    S --> L[Audit / monitoring]
    DB --> B[Backup]
    DS[Data subject request] --> R[Privacy Operations]
    R --> S
    R --> A
    R --> V
    R --> B
~~~

**Ví dụ:** ứng dụng chỉ hiển thị email trên trang hồ sơ, nhưng email còn xuất hiện trong event queue, analytics, crash report, file export và bản sao nhà cung cấp. Nếu inventory chỉ dựa trên giao diện, tổ chức sẽ không biết hết nơi phải hạn chế truy cập hoặc xóa dữ liệu.

### 3.2. ID.BE-P — Business Environment

Không thể đánh giá một trường dữ liệu là cần thiết hay không nếu không biết nghiệp vụ và kết quả mong muốn. Category này khuyến khích hiểu:

- Mục tiêu, sản phẩm, dịch vụ và quy trình nghiệp vụ;
- Các bên liên quan, người dùng, khách hàng, nhân viên và nhóm dễ bị tổn thương;
- Yêu cầu của cá nhân, khách hàng, đối tác và tổ chức;
- Nghĩa vụ hợp đồng, yêu cầu pháp lý và chính sách áp dụng;
- Ràng buộc vận hành, mức chấp nhận rủi ro và ưu tiên của lãnh đạo;
- Cách quyền riêng tư liên kết với mục tiêu kinh doanh và thiết kế sản phẩm.

Ví dụ, yêu cầu “phân tích hành vi người dùng để cải thiện sản phẩm” cần được làm rõ: hành vi nào, ở mức tổng hợp hay cá nhân, trong khoảng thời gian nào, phục vụ quyết định gì và có thể đạt mục tiêu mà không giữ định danh không?

**Đầu ra nên là mục đích cụ thể và có thể kiểm tra**, không phải cụm từ chung như “phân tích”, “cá nhân hóa” hoặc “nâng cao trải nghiệm” cho mọi hoạt động.

### 3.3. ID.DE-P — Data Processing Ecosystem

Dữ liệu hiếm khi nằm trong một hệ thống duy nhất. Hệ sinh thái xử lý có thể bao gồm:

- Các đơn vị nội bộ và hệ thống do tổ chức vận hành;
- Nhà cung cấp cloud, analytics, email, payment, AI/ML và support;
- Bên xử lý phụ, đối tác tích hợp và bên nhận dữ liệu;
- Nguồn dữ liệu công khai hoặc nguồn bên thứ ba;
- API, webhook, SDK, event bus và dịch vụ trao đổi dữ liệu;
- Địa điểm lưu trữ/xử lý và đường chuyển dữ liệu qua biên giới.

Đối với mỗi bên, cần hiểu **vai trò thực tế**, dữ liệu họ nhận, mục đích, quyền sử dụng, khả năng chia sẻ tiếp, retention, xóa và trách nhiệm khi có sự cố. Tên gọi “vendor” trong hợp đồng không tự quyết định vai trò pháp lý. Vai trò của các bên phải được xác định theo hoạt động và quy định áp dụng.

Một bảng bên tham gia:

| Bên tham gia | Dữ liệu nhận | Mục đích | Vai trò/quan hệ cần làm rõ | Câu hỏi kiểm soát |
| --- | --- | --- | --- | --- |
| Customer Service | Hồ sơ và yêu cầu hỗ trợ | Vận hành dịch vụ | Đơn vị quyết định mục đích hoặc xử lý nội bộ tùy cấu trúc | Ai có quyền xem trường nhạy cảm? |
| Cloud Provider | Dữ liệu lưu trữ và metadata kỹ thuật | Hạ tầng | Quan hệ xử lý theo hợp đồng và thực tế | Vùng xử lý, subprocessor, backup và xóa? |
| Analytics Vendor | Event và thuộc tính người dùng | Đo lường | Vai trò và mục đích riêng cần đánh giá | Có tracking chéo hoặc tái sử dụng dữ liệu? |
| Support Vendor | Nội dung ticket được chuyển | Hỗ trợ khách hàng | Bên xử lý/nhận theo cấu trúc thực tế | Ai được xem, có tải xuống và lưu riêng? |

### 3.4. ID.DP-P — Data Processing

Category này đưa trọng tâm về **hoạt động xử lý thực tế** và tác động của chúng. Cần xem xét toàn bộ chuỗi:

1. Thu thập hoặc nhận dữ liệu;
2. Ghi nhận, chuẩn hóa, phân loại và liên kết;
3. Truy vấn, phân tích, chấm điểm, suy luận hoặc sử dụng;
4. Chuyển giao, chia sẻ, công bố hoặc cho phép truy cập;
5. Lưu giữ, sao lưu, lưu trữ lâu dài;
6. Sửa đổi, hạn chế, ẩn danh/pseudonymize;
7. Xóa, hủy hoặc chấm dứt xử lý.

Một hoạt động xử lý có thể tạo dữ liệu mới. Ví dụ, hệ thống không thu thập trực tiếp “mức độ rủi ro tài chính” nhưng lại suy luận một điểm số từ lịch sử giao dịch. Điểm số đó vẫn có thể ảnh hưởng cá nhân và cần được kiểm kê, xác định mục đích, giới hạn truy cập và đánh giá tác động.

**Câu hỏi cốt lõi:** hoạt động này có thể tạo ra tác động nào đối với cá nhân, kể cả khi tổ chức chỉ xử lý một mã tham chiếu hoặc dữ liệu suy luận?

## 4. Govern-P: thiết lập cách tổ chức quản trị rủi ro

Khi đã biết dữ liệu và hoạt động xử lý, tổ chức cần một hệ thống quyết định: ai chịu trách nhiệm, tiêu chí nào được dùng, khi nào cần phê duyệt, nhân viên phải làm gì, rủi ro nào được chấp nhận và ai theo dõi.

Trong Core của NIST Privacy Framework 1.0, Govern-P có năm Categories:

| Category | Nội dung | Đầu ra thường dùng |
| --- | --- | --- |
| **GV.PO-P — Governance Policies, Processes, and Procedures** | Chính sách, quy trình và thủ tục quản trị quyền riêng tư | Privacy policy nội bộ, quy trình, tiêu chuẩn và cơ chế phê duyệt |
| **GV.RM-P — Risk Management Strategy** | Chiến lược quản lý rủi ro quyền riêng tư | Risk appetite/tolerance, ưu tiên, tiêu chí chấp nhận và chuyển cấp |
| **GV.RR-P — Roles and Responsibilities** | Vai trò, trách nhiệm và thẩm quyền | RACI, owner, phê duyệt, đầu mối và quyền quyết định |
| **GV.AT-P — Awareness and Training** | Nhận thức và đào tạo | Chương trình đào tạo theo vai trò, bằng chứng hoàn thành và đánh giá hiểu biết |
| **GV.MT-P — Monitoring and Review** | Giám sát và rà soát | KPI, kiểm toán, review định kỳ, xử lý ngoại lệ và cải tiến |

### 4.1. GV.PO-P — Governance Policies, Processes, and Procedures

Chính sách phải chuyển nguyên tắc thành **hành vi và quyết định cụ thể**. Ví dụ:

- Chỉ thu thập trường cần cho mục đích đã xác định;
- Không gửi dữ liệu production sang analytics hoặc AI vendor nếu chưa được đánh giá;
- Mặc định private cho file và object chứa dữ liệu cá nhân;
- Không ghi raw request/response vào log khi không có nhu cầu được phê duyệt;
- Yêu cầu xóa có workflow, SLA/policy, owner và đối soát bản sao;
- Thay đổi mục đích, nhóm dữ liệu hoặc bên nhận phải kích hoạt rà soát privacy;
- Sự cố dữ liệu có quy trình khoanh vùng, đánh giá tác động và thông báo theo yêu cầu áp dụng.

Chính sách cấp cao nên được triển khai thành tiêu chuẩn kỹ thuật, checklist thiết kế, mẫu DPIA, quy tắc CI/CD, hợp đồng và runbook. Nếu chính sách chỉ tồn tại trên cổng tài liệu nhưng không có owner, kiểm tra hoặc hậu quả khi vi phạm, nó khó tạo ra kiểm soát hiệu quả.

### 4.2. GV.RM-P — Risk Management Strategy

Chiến lược quản lý rủi ro xác định tổ chức nhìn nhận, ưu tiên và phản ứng với rủi ro quyền riêng tư thế nào:

- Mục tiêu và nguyên tắc chấp nhận rủi ro;
- Tiêu chí đánh giá tác động đến cá nhân, nhóm dễ bị tổn thương và tổ chức;
- Cách ưu tiên theo mức độ, khả năng, quy mô, độ nhạy cảm và tính không thể đảo ngược;
- Điều kiện chấp nhận, giảm thiểu, tránh hoặc chuyển giao rủi ro;
- Quyền quyết định và quy trình chuyển cấp;
- Cách kết nối privacy risk với enterprise risk, security risk và product risk.

**Không đồng nhất privacy risk với security risk.** Dữ liệu được lưu an toàn nhưng thu thập quá mức, dùng sai mục đích hoặc giữ quá lâu vẫn có thể gây rủi ro quyền riêng tư. Ngược lại, một sự cố bảo mật có thể gây tác động privacy ngay cả khi tổ chức đã có mục đích xử lý phù hợp.

Ví dụ: analytics dùng mã giả nhưng theo dõi một người xuyên nhiều ứng dụng. Security controls có thể chặn người ngoài truy cập, nhưng câu hỏi privacy về liên kết hành vi và kỳ vọng của người dùng vẫn cần được đánh giá riêng.

### 4.3. GV.RR-P — Roles and Responsibilities

Một chương trình privacy cần biết ai:

- Quyết định mục đích và phương tiện xử lý;
- Chịu trách nhiệm về dữ liệu và hệ thống;
- Thiết kế, triển khai, kiểm tra quyền và biện pháp kỹ thuật;
- Rà soát tác động, tư vấn pháp lý và kiểm toán;
- Tiếp nhận, điều phối và trả lời yêu cầu của cá nhân;
- Quản lý nhà cung cấp, hợp đồng và bên xử lý phụ;
- Có thẩm quyền chấp nhận hoặc chuyển cấp rủi ro tồn dư.

**Accountability** đòi hỏi có thể chỉ ra ai đã quyết định điều gì, dựa trên thông tin nào, khi nào và có cơ chế kiểm tra hay không. “Team chịu trách nhiệm” thường chưa đủ nếu không xác định người/vai trò owner và thẩm quyền.

### 4.4. GV.AT-P — Awareness and Training

Đào tạo cần gắn với công việc:

| Nhóm | Nội dung phù hợp |
| --- | --- |
| Product/Business | Mục đích, lựa chọn, minh bạch, rủi ro trong hành trình và thay đổi sản phẩm |
| Developer/Architect | Data minimization, field authorization, log, API, retention, SDK/vendor và privacy tests |
| Data Scientist/ML Engineer | Dataset lineage, train/test leakage, model memorization, feature store và dữ liệu thử nghiệm |
| Support/Operations | Xác minh yêu cầu, quyền truy cập, xử lý ticket, export và giao tiếp an toàn |
| Procurement/Vendor Manager | Due diligence, vai trò bên xử lý, subprocessor, chuyển dữ liệu và xóa |
| Executive/Decision Owner | Risk appetite, DPIA, trách nhiệm, sự cố và chấp nhận rủi ro |

Không chỉ đo tỷ lệ nhân viên hoàn thành khóa học. Nên kiểm tra khả năng áp dụng: developer có nhận biết PII trong log không, support có biết quy trình chuyển yêu cầu xóa không, procurement có kiểm tra subprocessor và retention không?

### 4.5. GV.MT-P — Monitoring and Review

Govern-P cần một cơ chế theo dõi xem chính sách và quy trình có hoạt động:

- Định kỳ cập nhật inventory/data map;
- Theo dõi việc thay đổi mục đích, dữ liệu, hệ thống và nhà cung cấp;
- Kiểm tra truy cập, export, chia sẻ, log và retention;
- Theo dõi DSR/DSAR, yêu cầu quá hạn, khiếu nại và xử lý lại;
- Đánh giá KPI và các ngoại lệ;
- Rà soát DPIA khi có thay đổi hoặc rủi ro mới;
- Kiểm tra hiệu quả hành động khắc phục sau sự cố;
- Báo cáo lên người có thẩm quyền và cập nhật chiến lược.

Một cuộc rà soát chỉ có giá trị khi có **phạm vi, bằng chứng, phát hiện, owner, hạn xử lý và quyết định**. Biên bản họp không có hành động hoặc quyết định chưa đủ để chứng minh rủi ro đã được quản lý.

## 5. Identify-P và Govern-P kết hợp trong một chu trình

~~~mermaid
flowchart TD
    A[ID.BE-P: Bối cảnh và mục đích] --> B[ID.IM-P: Inventory và data map]
    B --> C[ID.DE-P: Hệ sinh thái xử lý]
    C --> D[ID.DP-P: Hoạt động và tác động xử lý]
    D --> E[Govern-P: Chính sách và chiến lược rủi ro]
    E --> F[Vai trò, đào tạo và cơ chế giám sát]
    F --> G[Kiểm soát, quyết định và hành động]
    G --> H[Đo lường và rà soát]
    H -->|Phát hiện thay đổi hoặc khoảng trống| B
    H -->|Cập nhật mục tiêu/bối cảnh| A
~~~

Chu trình này minh họa sự tương tác, không bắt buộc phải thực hiện cứng nhắc theo một trình tự. Ví dụ, hợp đồng mới với cloud provider có thể ngay lập tức làm thay đổi ID.DE-P, kích hoạt chính sách đánh giá vendor của Govern-P và yêu cầu cập nhật data map.

### Ví dụ mapping đầu ra

| Kết quả Identify-P | Quyết định Govern-P |
| --- | --- |
| Phát hiện email nằm trong log APM | Chính sách logging cấm raw PII; owner platform phải triển khai redaction và test |
| Phát hiện dữ liệu trẻ em được gửi cho vendor | Chiến lược rủi ro yêu cầu review mức cao; procurement/privacy owner kiểm tra bên nhận |
| Phát hiện dữ liệu bị sao chép vào backup không có hạn rõ | Chính sách retention và trách nhiệm DBA được ban hành; có kiểm tra restore |
| Phát hiện API mới trả thêm trường nhạy cảm | Change management kích hoạt review; CI kiểm thử allowlist và field authorization |
| Phát hiện quyền xóa không lan tới vector store | Owner của ML/search bổ sung deletion workflow và bằng chứng đối soát |

## 6. Từ framework đến sản phẩm: ví dụ nền tảng học tập

Giả sử một nền tảng học tập có tài khoản học viên, phụ huynh, giáo viên và nhân viên hỗ trợ. Hệ thống ghi nhận hồ sơ, tiến độ học, nội dung trao đổi, thông tin liên hệ và một số dữ liệu phân tích.

### 6.1. Áp dụng Identify-P

**ID.BE-P:** xác định mục đích gồm tạo tài khoản, cung cấp khóa học, hỗ trợ người dùng, gửi thông báo và đo chất lượng sản phẩm. Mục đích quảng cáo hoặc profiling nếu có phải được xem xét riêng.

**ID.IM-P:** kiểm kê các service Account, Learning, Support, Notification, Analytics; database, cache, event queue, mobile SDK, log, backup, search index và báo cáo.

**ID.DE-P:** ghi nhận cloud provider, email provider, analytics provider, công cụ hỗ trợ và đối tác nội dung; xác định dữ liệu thực nhận, nơi xử lý, subprocessor và quyền truy cập.

**ID.DP-P:** mô tả từng xử lý như tạo hồ sơ, ghi tiến độ, suy luận mức độ hoàn thành, gửi notification, xuất báo cáo, xử lý yêu cầu truy cập/xóa và sao lưu.

### 6.2. Áp dụng Govern-P

- **GV.PO-P:** ban hành tiêu chuẩn chỉ gửi event analytics tối thiểu; không gửi nội dung tin nhắn, giấy tờ hoặc email đầy đủ nếu không cần cho mục đích đo lường.
- **GV.RM-P:** ưu tiên rủi ro với dữ liệu trẻ em, nội dung trao đổi riêng, dữ liệu liên kết chéo và export hàng loạt.
- **GV.RR-P:** chỉ định Product Owner, Data Owner, service owner, privacy lead và vendor owner; ghi rõ ai phê duyệt thay đổi mục đích.
- **GV.AT-P:** đào tạo developer về API field authorization, support về quyền yêu cầu dữ liệu và procurement về bên xử lý phụ.
- **GV.MT-P:** hàng quý đối chiếu inventory với cấu hình cloud, SDK và vendor; theo dõi DSR deadline, log scan và xóa sau retention.

### 6.3. Đầu ra kiểm chứng được

| Deliverable | Function/Category liên quan | Cách kiểm tra |
| --- | --- | --- |
| Data inventory và sơ đồ luồng | ID.IM-P | Đối chiếu code, schema, cloud resource và vendor |
| Danh sách mục đích và bối cảnh | ID.BE-P | Business owner xác nhận từng mục đích |
| Vendor/recipient register | ID.DE-P | Đối chiếu hợp đồng, traffic và subprocessor |
| Processing activity register | ID.DP-P | Rà từng thao tác thu thập, dùng, chia sẻ, lưu và xóa |
| Privacy policy/process | GV.PO-P | Kiểm tra có owner, phiên bản và cách thực thi |
| Risk register và risk appetite | GV.RM-P | Soát quyết định ưu tiên và rủi ro tồn dư |
| RACI/decision log | GV.RR-P | Kiểm tra thẩm quyền và owner thực tế |
| Training evidence | GV.AT-P | Kiểm tra hiểu biết qua bài tập theo vai trò |
| Review/KPI/audit record | GV.MT-P | Kiểm tra phát hiện có hành động và được đóng bằng chứng |

## 7. Thiết kế data inventory và processing register

Một inventory nên đủ chi tiết để ra quyết định, nhưng không tự trở thành một kho dữ liệu cá nhân thứ hai.

### 7.1. Mẫu data inventory

| Trường metadata | Nội dung |
| --- | --- |
| Asset ID | Mã tài sản hoặc hệ thống duy nhất |
| System / component | Tên ứng dụng, service, bảng, queue, bucket hoặc SDK |
| Data category | Nhóm dữ liệu, ví dụ liên hệ, giao dịch, sức khỏe, hành vi |
| Data subjects | Người dùng, trẻ em, phụ huynh, nhân viên hoặc nhóm khác |
| Source | Nguồn trực tiếp, nội bộ, vendor hoặc nguồn công khai |
| Purpose reference | Mã mục đích đã được phê duyệt |
| Data owner | Vai trò chịu trách nhiệm về dữ liệu |
| Processing locations | Nơi lưu, nơi xử lý, vùng/địa điểm |
| Recipients | Service, vendor hoặc bên nhận |
| Access model | Vai trò, quyền theo trường, service account |
| Retention/deletion | Trigger, thời hạn, ngoại lệ, đường xóa |
| Evidence reference | Data contract, sơ đồ, test, review và quyết định |

Không cần sao chép giá trị email, tên hoặc số định danh vào inventory. Thông thường chỉ cần **nhóm dữ liệu và vị trí tham chiếu**. Nếu phải lưu mẫu dữ liệu để chứng minh, cần bảo vệ như dữ liệu có thể nhận diện cá nhân.

### 7.2. Mẫu processing activity register

| Activity ID | Hoạt động | Mục đích | Dữ liệu | Cá nhân | Bên tham gia | Retention | Quyền/biện pháp |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PA-01 | Tạo hồ sơ học viên | Cung cấp dịch vụ học | ID, tên hiển thị, kênh liên hệ tối thiểu | Học viên | Account Service | Theo chính sách tài khoản | Phân quyền, sửa/xóa |
| PA-02 | Gửi thông báo | Thông báo hoạt động cần thiết | Contact endpoint, notification type | Học viên/phụ huynh | Notification, email provider | Theo yêu cầu vận hành | Giới hạn payload, vendor controls |
| PA-03 | Phân tích sử dụng | Đo chất lượng tính năng | Event code, timestamp, feature group | Người dùng | Analytics service/vendor | Theo mục đích đo lường | ID hạn chế, consent/choice khi áp dụng |

Các dòng trong bảng là ví dụ. Phải xác định mục đích, căn cứ, retention, vai trò và điều kiện áp dụng cho hệ thống thực tế; không copy ví dụ thành quyết định pháp lý.

## 8. Govern-P trong thiết kế chính sách và quyết định

Một chương trình Govern-P hữu hiệu nên chuyển từng nguyên tắc thành **policy statement, procedure, owner, control và evidence**.

### Mẫu liên kết

| Policy statement | Procedure/control | Owner | Evidence |
| --- | --- | --- | --- |
| Không đưa dữ liệu cá nhân vào log nếu không cần | Structured logging allowlist, marker scan | Platform owner | Log configuration, test result |
| Chỉ xử lý dữ liệu theo mục đích được phê duyệt | Purpose register, change review | Product/Data owner | Approval record, processing register |
| Bên thứ ba chỉ nhận dữ liệu trong phạm vi | Vendor review, data contract, egress controls | Vendor owner | Contract, payload test, review |
| Dữ liệu hết hạn phải được xử lý theo policy | Scheduled deletion, downstream reconciliation | Data owner/DBA | Deletion report, restore test |
| Quyền của cá nhân được tiếp nhận và thực hiện | DSR workflow, deadline engine, case owner | Privacy Operations | Case metadata, completion evidence |
| Thay đổi rủi ro đáng kể phải được đánh giá | DPIA screening and change gate | Privacy lead | DPIA, risk decision, release approval |

### Quản lý ngoại lệ

Không thể tránh mọi ngoại lệ, nhưng ngoại lệ phải được kiểm soát:

- Mô tả yêu cầu và lý do không thể tuân thủ policy chuẩn;
- Ghi dữ liệu, hệ thống, cá nhân và mục đích bị ảnh hưởng;
- Đánh giá rủi ro và biện pháp bù;
- Chỉ định owner, người phê duyệt và thời hạn;
- Theo dõi ngày hết hiệu lực và điều kiện đóng;
- Không tự gia hạn hoặc sao chép ngoại lệ sang hệ thống khác.

Một ngoại lệ “tạm thời” không có ngày kết thúc hoặc không được rà soát có thể trở thành chính sách thực tế không được phê duyệt.

## 9. Kết nối Identify-P/Govern-P với DPIA/PIA

**DPIA/PIA** cần dữ liệu đầu vào từ Identify-P:

- Mô tả bối cảnh và mục đích;
- Bản đồ luồng, dữ liệu và cá nhân liên quan;
- Hệ sinh thái bên tham gia;
- Các hoạt động xử lý, quy mô và dữ liệu nhạy cảm;
- Cách hoạt động có thể ảnh hưởng đến cá nhân.

Govern-P giúp chuyển đánh giá thành quyết định:

- Ai sở hữu từng rủi ro và biện pháp?
- Tiêu chí nào quyết định mức rủi ro chấp nhận được?
- Ai phê duyệt và khi nào phải chuyển cấp hoặc tham vấn?
- Điều kiện nào phải đạt trước khi phát hành?
- Khi nào cần rà soát lại DPIA?
- Ai theo dõi hành động tồn đọng?

~~~mermaid
flowchart TD
    A[Identify-P: context / inventory / ecosystem / processing] --> B[Privacy risk assessment]
    B --> C[DPIA / PIA]
    C --> D[Govern-P: policy and risk strategy]
    D --> E[Roles, owners and approvals]
    E --> F[Controls and action plan]
    F --> G[Tests and evidence]
    G --> H[Monitoring and review]
    H -->|Changed data/purpose/vendor| A
    H -->|New or changed risk| B
~~~

Ví dụ, nếu inventory phát hiện dữ liệu định vị chính xác được gửi sang SDK quảng cáo, DPIA phải xem mục đích, khả năng liên kết và tác động. Govern-P phải chỉ rõ ai có thẩm quyền dừng luồng, ai rà hợp đồng, ai thay SDK và ai xác nhận bằng chứng sau triển khai.

## 10. Metrics để biết Identify-P và Govern-P có hoạt động

Không chỉ đếm số hồ sơ hoặc số lần đào tạo. Chỉ số cần cho biết inventory có đáng tin, trách nhiệm có rõ và phát hiện có được giải quyết.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
| --- | --- | --- |
| Inventory | Tỷ lệ hệ thống/luồng có owner và data map được xác nhận | Đo độ bao phủ và tính cập nhật |
| Data lineage | Số luồng chưa rõ bên nhận hoặc retention | Tìm điểm mù trong hệ sinh thái |
| Purpose governance | Tỷ lệ mục đích có owner và phê duyệt | Kiểm tra tính trách nhiệm |
| Vendor | Tỷ lệ bên xử lý được review trong chu kỳ | Giảm rủi ro từ bên ngoài |
| Policy | Số ngoại lệ quá hạn hoặc không có owner | Phát hiện policy không được thực thi |
| Risk | Tỷ lệ action DPIA quá hạn và mức rủi ro tồn dư | Đo khả năng giảm rủi ro |
| Roles | Tỷ lệ hệ thống có owner và quyền quyết định rõ | Giảm khoảng trống trách nhiệm |
| Training | Tỷ lệ đạt đánh giá tình huống theo vai trò | Đo năng lực áp dụng, không chỉ tham dự |
| Monitoring | Tỷ lệ phát hiện có hành động và bằng chứng đóng | Đo hiệu quả rà soát |
| Change review | Tỷ lệ thay đổi mục đích/vendor/dữ liệu kích hoạt privacy review đúng quy trình | Kiểm tra governance gắn với phát triển |

### Định nghĩa chỉ số cần minh bạch

Ví dụ, “tỷ lệ hệ thống có data map” cần xác định:

- Mẫu số là toàn bộ hệ thống trong phạm vi nào?
- Thế nào được tính là **có data map**: có file hay đã xác nhận bởi owner, đúng phiên bản và đủ các bên nhận?
- Đo tại thời điểm nào, theo chu kỳ nào?
- Hệ thống ngừng hoạt động, đang xây dựng hoặc chưa có dữ liệu cá nhân có được xử lý riêng không?

Một KPI cao có thể che chất lượng thấp nếu data map cũ hoặc không phản ánh SDK/queue mới. Nên kết hợp tỷ lệ bao phủ với kiểm tra mẫu, độ tuổi tài liệu và số phát hiện sau rà soát.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu đúng |
| --- | --- |
| Identify-P chỉ là kiểm kê database | Phải bao gồm bối cảnh, hệ sinh thái, luồng và hoạt động xử lý cùng tác động |
| Govern-P chỉ là viết privacy policy | Bao gồm chiến lược rủi ro, vai trò, đào tạo, monitoring và review |
| Hai chức năng là hai bước làm một lần | Phải cập nhật lặp lại khi sản phẩm, dữ liệu, vendor và quy định đổi |
| Có inventory nghĩa là được phép xử lý | Inventory mô tả hoạt động; mục đích, căn cứ và tính cần thiết vẫn phải được đánh giá |
| Có policy là đã kiểm soát | Cần owner, triển khai, kiểm thử, bằng chứng và xử lý ngoại lệ |
| Security và privacy là một | Security bảo vệ tài sản; privacy còn xem việc xử lý có hợp lý, cần thiết, minh bạch và tôn trọng quyền không |
| Vendor nằm ngoài tổ chức nên không thuộc inventory | Các bên trong ecosystem và luồng chia sẻ cần được nhận diện |
| Một KPI chứng minh chương trình hiệu quả | Phải xem chất lượng dữ liệu, kết quả test, rủi ro tồn dư và tác động cá nhân |
| Tier hoặc Profile cao đồng nghĩa tuân thủ | Chúng hỗ trợ lập kế hoạch và truyền đạt mức trưởng thành; không thay thế đánh giá pháp lý |

## 12. Lộ trình triển khai thực tế

Một tổ chức chưa có inventory đầy đủ có thể triển khai theo lộ trình tăng dần:

### Giai đoạn 1 — Xây nền

- Chọn một sản phẩm hoặc luồng dữ liệu có tác động đáng kể để bắt đầu;
- Xác định owner, mục tiêu, bên liên quan và ranh giới;
- Thu thập sơ đồ hệ thống, bảng dữ liệu, API, vendor và nơi lưu;
- Lập inventory ban đầu và ghi rõ vùng chưa biết.

### Giai đoạn 2 — Đánh giá và quản trị

- Mô tả hoạt động xử lý và mục đích;
- Nhận diện rủi ro và nhóm cá nhân chịu tác động;
- Thiết lập policy, tiêu chí chấp nhận/chuyển cấp và RACI;
- Ưu tiên hoạt động khắc phục theo mức độ tác động.

### Giai đoạn 3 — Tích hợp với phát triển

- Đưa yêu cầu minimization, field authorization và retention vào design review;
- Thêm privacy review vào change management;
- Tích hợp test và bằng chứng vào CI/CD;
- Đánh giá SDK/vendor trước khi cấp quyền truy cập dữ liệu.

### Giai đoạn 4 — Giám sát và mở rộng

- Đo mức cập nhật inventory và action tồn đọng;
- Rà soát mẫu luồng dữ liệu, quyền truy cập và bên nhận;
- Đào tạo theo vai trò dựa trên lỗi thực tế;
- So sánh Current Profile và Target Profile;
- Mở rộng sang sản phẩm hoặc quy trình có rủi ro cao tiếp theo.

Không cần chờ inventory hoàn hảo mới xử lý một luồng lộ dữ liệu rõ ràng. Nếu đã biết rủi ro đáng kể, tổ chức cần khoanh vùng và khắc phục trong khi tiếp tục hoàn thiện bức tranh tổng thể.

## 13. Tình huống thực hành: thêm nhà cung cấp AI để tóm tắt ticket

**Bối cảnh:** nhóm sản phẩm muốn tích hợp API AI bên ngoài để tóm tắt nội dung yêu cầu hỗ trợ. Nội dung ticket có thể chứa email, số điện thoại, thông tin sức khỏe hoặc thông tin trẻ em do người dùng tự nhập.

### Áp dụng Identify-P

1. **ID.BE-P:** làm rõ mục đích là giảm thời gian đọc ticket; có thể đo lợi ích bằng thời gian xử lý và chất lượng tóm tắt.
2. **ID.IM-P:** xác định ticket nằm ở DB, search index, log, cache, export; nhận diện API mới, prompt, response và telemetry.
3. **ID.DE-P:** đánh giá nhà cung cấp AI, subprocessor, vùng xử lý, lưu prompt, dùng dữ liệu để cải thiện dịch vụ và khả năng xóa.
4. **ID.DP-P:** mô tả việc trích nội dung, mask trường, gửi prompt, nhận summary, lưu kết quả và nhân viên kiểm tra.

### Áp dụng Govern-P

1. **GV.PO-P:** chính sách yêu cầu review trước khi gửi nội dung ticket cho AI vendor; chỉ gửi trường được phê duyệt.
2. **GV.RM-P:** đánh giá rủi ro lộ nội dung nhạy cảm, suy luận về trẻ em, chia sẻ thứ cấp và sai tóm tắt.
3. **GV.RR-P:** xác định product owner, AI service owner, privacy reviewer, security reviewer và vendor owner.
4. **GV.AT-P:** đào tạo nhân viên rằng summary có thể sai và không được sao chép thông tin nhạy cảm vào prompt thủ công ngoài quy trình.
5. **GV.MT-P:** theo dõi payload, access, lỗi redaction, retention, vendor changes và khiếu nại.

### Quyết định thiết kế minh họa

| Phương án | Lợi ích | Rủi ro/câu hỏi | Bằng chứng cần có |
| --- | --- | --- | --- |
| Gửi nguyên ticket | Summary có đầy đủ ngữ cảnh | Lộ dữ liệu không cần, vendor giữ prompt | Không chọn nếu không có đánh giá và căn cứ phù hợp |
| Mask trường định danh rồi gửi | Giảm lộ trực tiếp | Nội dung tự do vẫn có thể nhận diện | Redaction tests, sample scan bằng dữ liệu giả |
| Chỉ gửi đoạn cần tóm tắt | Giảm lượng dữ liệu | Có thể thiếu ngữ cảnh | Prompt scope, quality test |
| Xử lý bằng mô hình nội bộ | Kiểm soát hạ tầng tốt hơn | Vẫn có rủi ro log, checkpoint, access | Inventory, threat model, access test |
| Chuyển sang nhãn/metadata không có nội dung | Giảm đáng kể dữ liệu | Có thể không đạt chất lượng sản phẩm | A/B hoặc utility evaluation |

Nhóm không nên coi việc masking vài trường đã đủ để gửi tự do toàn bộ nội dung. Cần kiểm tra dữ liệu tự do, prompt template, response, log và retention của bên nhận. Nếu chưa chứng minh được mức kiểm soát phù hợp, có thể thu hẹp tính năng hoặc hoãn tích hợp.

### Câu hỏi tự đánh giá

1. Việc AI vendor nhận prompt ticket thuộc Identify-P Category nào và cần mô tả thêm những gì?
2. Ai có trách nhiệm phê duyệt mục đích và dữ liệu gửi cho nhà cung cấp?
3. Nếu SDK telemetry tự gửi prompt dù code chỉ gửi summary, cần cập nhật inventory và governance ra sao?
4. Chính sách “không gửi PII” cần được biến thành kiểm soát và bằng chứng nào?
5. Khi vendor thay đổi subprocessor hoặc retention, hai chức năng nào cần được rà soát?

## 14. Checklist áp dụng Identify-P và Govern-P

| Nhóm | Câu hỏi kiểm tra | Bằng chứng đầu ra |
| --- | --- | --- |
| ID.BE-P | Mục đích, nhu cầu, bên liên quan và yêu cầu đã rõ chưa? | Business context, purpose register |
| ID.IM-P | Đã kiểm kê hệ thống, dữ liệu, thành phần, luồng và bản sao chưa? | Asset inventory, data-flow map |
| ID.DE-P | Đã nhận diện tất cả vendor, recipient, subprocessor và phụ thuộc chưa? | Ecosystem register, vendor review |
| ID.DP-P | Đã mô tả thu thập, dùng, suy luận, chia sẻ, lưu và xóa cùng tác động chưa? | Processing activity register, risk scenarios |
| GV.PO-P | Chính sách/quy trình có owner, phiên bản và cách thực thi không? | Policy, standard, runbook |
| GV.RM-P | Có chiến lược, ngưỡng ưu tiên và thẩm quyền chấp nhận rủi ro không? | Risk strategy, risk register, decision log |
| GV.RR-P | Ai chịu trách nhiệm và ai phê duyệt được xác định chưa? | RACI, owner register |
| GV.AT-P | Đào tạo có theo vai trò và đo được hiểu biết không? | Training plan, scenario assessment |
| GV.MT-P | Có review, KPI, audit, xử lý ngoại lệ và hành động cải tiến không? | Monitoring report, CAPA, review minutes |
| Tích hợp | Thay đổi dữ liệu/vendor/mục đích có trigger cập nhật inventory và DPIA không? | Change management evidence |

## 15. Ghi nhớ

- **Identify-P giúp tổ chức hiểu dữ liệu và hoạt động xử lý:** bối cảnh nghiệp vụ, inventory và mapping, hệ sinh thái bên tham gia, cách xử lý và tác động.
- **Govern-P giúp tổ chức chịu trách nhiệm quản lý rủi ro:** chính sách, chiến lược, vai trò, đào tạo, giám sát và rà soát.
- **Inventory phải đi cùng data flow và mục đích.** Danh sách database không cho biết dữ liệu được gửi tới ai hoặc có thể gây tác động nào.
- **Governance phải biến thành hành động.** Mỗi policy cần owner, kiểm soát, bằng chứng, cơ chế xử lý ngoại lệ và người có quyền quyết định.
- **Hai chức năng tương tác liên tục với DPIA và các chức năng privacy khác.** Khi mục đích, dữ liệu, vendor hoặc hệ thống đổi, cần nhận diện lại và quản trị lại rủi ro.
- **Framework hỗ trợ tổ chức ra quyết định và cải tiến.** Profile, Tier hoặc một bảng checklist không tự thay thế việc đánh giá nghĩa vụ pháp lý, quyền của cá nhân hay hiệu lực kiểm soát thực tế.
