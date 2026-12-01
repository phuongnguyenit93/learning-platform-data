# Privacy review trong SDLC

Trong chương **Privacy by design** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **privacy review trong SDLC** (*Software Development Life Cycle*) là hoạt động nhận diện, đánh giá và kiểm soát tác động về quyền riêng tư **ngay từ khi hình thành yêu cầu cho tới khi hệ thống ngừng sử dụng**. Thay vì chờ sản phẩm hoàn thành rồi mới kiểm tra dữ liệu cá nhân có bị thu thập quá mức hay không, nhóm phát triển đưa những câu hỏi về **mục đích, sự cần thiết, loại dữ liệu, quyền truy cập, phạm vi chia sẻ, bảo vệ dữ liệu và thời hạn tồn tại** vào từng quyết định thiết kế.

Ví dụ, một ứng dụng giao hàng muốn thêm tính năng “hỗ trợ khách hàng qua AI”. Privacy review không chỉ hỏi API AI có mã hóa kết nối hay không, mà còn xem **vì sao phải gửi nội dung hội thoại và thông tin đơn hàng**, tài liệu nào được đưa vào ngữ cảnh mô hình, nhà cung cấp có lưu dữ liệu không, ai có quyền xem log, thời gian giữ kết quả và liệu có thể đáp ứng mục đích bằng tập thông tin ít nhạy cảm hơn hay không.

**Privacy by design** nghĩa là thiết kế công nghệ, quy trình và mặc định sao cho việc xử lý dữ liệu phù hợp mục đích và hạn chế rủi ro từ đầu. **Privacy review** là một hoạt động quản trị giúp chuyển nguyên tắc đó thành **yêu cầu, phương án kỹ thuật, quyết định được phê duyệt và bằng chứng kiểm chứng** trong SDLC. Review tốt không chỉ là biểu mẫu cuối sprint hoặc một chữ ký; nó phải có khả năng thay đổi kiến trúc trước khi rủi ro được nhân bản qua API, log, kho phân tích, backup, dữ liệu test và đối tác.

> **Nguyên tắc:** **Chỉ xử lý dữ liệu cần cho mục đích đã xác định, với phạm vi người nhận và thời hạn có căn cứ; kiểm chứng điều đó ở từng lần thay đổi sản phẩm**. Một feature chạy đúng chức năng và qua security scan chưa tự chứng minh đã đáp ứng yêu cầu về quyền riêng tư.

Bài học này tập trung vào cách thực hiện privacy review thực dụng trong SDLC, kết nối kiểm kê dữ liệu, classification, data minimization, masking, retention, xóa và bảo vệ các bản sao trong toàn bộ vòng đời. Các nhãn, mẫu quyết định và quy trình dưới đây là **ví dụ đào tạo**; yêu cầu pháp lý và thẩm quyền cụ thể phải được xác định theo tổ chức, hoạt động xử lý và luật/hợp đồng thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục tiêu của privacy review và cách tích hợp nó vào các giai đoạn SDLC.
2. Phân biệt **privacy review**, security review, legal/compliance assessment và đánh giá tác động về dữ liệu khi được yêu cầu.
3. Xác định **khi nào phải review hoặc review lại** một chức năng, API, schema, nhà cung cấp hoặc mục đích xử lý.
4. Lập hồ sơ mô tả **dữ liệu nào đi từ đâu đến đâu, ai nhận, để làm gì, được lưu ở những đâu**.
5. Đánh giá yêu cầu thu thập, lưu trữ, sử dụng, chia sẻ và xóa theo các nguyên tắc minimization, limitation và need-to-know.
6. Kết nối label, C/I/A, tag nghĩa vụ, masking, RBAC/ABAC, field-level access và ranh giới tin cậy với tiêu chí privacy.
7. Đề xuất tiêu chí kiểm tra có thể test được cho API, web, mobile, event, ETL, BI và sản phẩm AI/RAG.
8. Thiết kế **privacy gate** trong backlog, design review, pull request, test, release và vận hành.
9. Tách các vấn đề cần phê duyệt nghiệp vụ/pháp lý với các kiểm tra có thể tự động hóa bằng CI/CD.
10. Thiết kế vòng phản hồi khi dữ liệu, mục đích, người nhận, retention hoặc chính sách thay đổi.
11. Xây decision record, danh sách bằng chứng, ma trận trách nhiệm và kế hoạch khắc phục rủi ro.
12. Phân biệt hoàn tất triển khai kiểm soát với việc **khẳng định đã tuân thủ đầy đủ mọi nghĩa vụ**.

## 2. Privacy review là gì và không phải gì?

Privacy review là **quy trình ra quyết định dựa trên dữ liệu thực tế và rủi ro của một hoạt động xử lý**. Nó hỏi:

- Dữ liệu nào được xử lý, trực tiếp hoặc gián tiếp liên quan tới cá nhân hay tổ chức?
- Mục đích cụ thể là gì, có thật sự cần từng trường không?
- Dữ liệu được lấy từ đâu; các bên liên quan có được thông tin phù hợp không?
- Ai có thể xem, sửa, tải, phân tích, suy luận hoặc chuyển tiếp?
- Có dùng lại dữ liệu cho mục đích mới hoặc đưa sang đối tác/model khác không?
- Những điều kiện pháp lý, hợp đồng và quyền của chủ thể dữ liệu nào cần xác minh?
- Dữ liệu sống bao lâu trong source, cache, log, warehouse, test, backup, archive?
- Nếu một kiểm soát thất bại, hậu quả về C/I/A, quy mô và khả năng liên kết ra sao?
- Có giải pháp ít dữ liệu hơn mà vẫn đạt mục tiêu không?
- Ai chịu trách nhiệm phê duyệt rủi ro tồn dư và theo dõi khắc phục?

### 2.1. Những thứ không đủ để kết luận privacy review hoàn tất

| Dấu hiệu nhìn có vẻ đạt | Vì sao chưa đủ |
|---|---|
| Kết nối dùng HTTPS/TLS | Bảo vệ kênh truyền, không chứng minh mục đích hoặc lượng dữ liệu cần gửi |
| Database đã mã hóa | Người có quyền giải mã vẫn thấy bản rõ; bản sao/log vẫn có thể lộ |
| Dữ liệu được gắn nhãn Confidential | Nhãn là metadata, không tự áp quyền hoặc chính sách xóa |
| Giao diện chỉ hiển thị phone masked | API/log có thể vẫn chứa số đầy đủ |
| Có consent checkbox | Chưa chắc là điều kiện phù hợp, đủ thông tin hoặc áp đúng hoạt động xử lý |
| Có DLP | Bộ quét có thể bỏ sót ảnh, mã liên kết hoặc hệ thống ngoài phạm vi |
| Đã qua penetration test | Pentest có thể không xem xét minimization, retention, minh bạch và mục đích |
| Dữ liệu chỉ dùng nội bộ | Cùng tổ chức không nghĩa mọi nhân viên có need-to-know |
| Dữ liệu đã hash | Có thể đảo bằng từ điển hoặc liên kết với nguồn khác |
| Đã xóa ở production DB | Dữ liệu có thể còn ở log, index, warehouse, email, export và backup |

Privacy review là **một phần của quản trị sản phẩm và dữ liệu**, không phải tên khác của một cuộc quét kỹ thuật.

## 3. Khi nào phải kích hoạt privacy review?

Không nên chỉ review lần đầu khi dự án khởi tạo. Thay đổi nhỏ ở mã nguồn có thể mở rộng dữ liệu xử lý rất lớn.

Các trigger thường gặp:

| Thay đổi | Ví dụ | Điều cần đánh giá |
|---|---|---|
| Tính năng mới | Tạo hồ sơ người nhận | Purpose, field necessity, thông báo, retention |
| Thêm trường dữ liệu | Thêm ngày sinh hoặc ghi chú tự do | Classification, access, UI/API/log |
| Nguồn dữ liệu mới | Nhập file từ đối tác | Nguồn, điều kiện xử lý, độ chính xác, lineage |
| Mục đích mới | Dùng dữ liệu giao hàng để quảng cáo | Căn cứ và tương thích mục đích theo phạm vi áp dụng |
| Người nhận mới | Cho bộ phận khác xem hồ sơ | Need-to-know, field/record scope, legal boundary |
| Nhà cung cấp/SDK mới | Cài SDK analytics hoặc AI | Trường gửi, nơi xử lý, lưu giữ, subprocessor |
| Kênh truyền mới | Export CSV, webhook, event bus | Data minimization, downstream obligations |
| Thay role/access | Cho support quyền unmask | SoD, approval, audit, duration |
| Thay retention | Tăng thời gian lưu log | Mục đích, căn cứ, bản sao và khả năng xóa |
| Thêm search/index/BI | Index ghi chú khách | Query inference, quyền, TTL và deletion |
| Thêm AI/RAG/model | Dùng hội thoại làm prompt | Context permissions, provider, logs, model use |
| Chuyển hạ tầng | Di chuyển backup sang cloud khác | Vùng xử lý, nhận dữ liệu, quyền và hợp đồng |
| Sự cố hoặc audit finding | Raw token xuất hiện trong trace | Rủi ro thực tế và sửa nguyên nhân gốc |
| Ngừng tính năng | Dừng chương trình khuyến mãi | Xóa/ẩn/giữ hợp lệ dữ liệu và bản sao |

### 3.1. Cách phân tầng mức độ review

Một tổ chức có thể dùng **triage**:

- **Review nhẹ:** thay đổi kỹ thuật không chạm dữ liệu, purpose, recipient, quyền hoặc vòng đời; có bằng chứng xác nhận.
- **Review chuẩn:** thay đổi schema, flow hoặc quyền trên dữ liệu đã biết.
- **Review tăng cường:** mục đích mới, dữ liệu nhạy cảm, quy mô lớn, giám sát/profiling, AI, dữ liệu trẻ em, chia sẻ mới hoặc khó thực hiện quyền.
- **Đánh giá chuyên biệt:** khi tiêu chí luật/quy định hoặc chính sách của tổ chức yêu cầu đánh giá tác động, tư vấn pháp lý hay phê duyệt bổ sung.

Đây là mẫu quản trị, **không phải bảng ngưỡng pháp lý cố định**. Hệ thống triage phải giải thích vì sao một thay đổi thuộc loại nào và không bỏ qua review chỉ vì một pull request có ít dòng.

### 3.2. Review lại khi điều kiện cũ không còn đúng

Quyết định duyệt một bản API v2 không tự áp cho v3 thêm trường nhạy cảm. Điều kiện review cần gắn với **asset/schema version, mục đích, người nhận, nền tảng và policy version**.

## 4. Privacy review, security review và đánh giá tác động

Các hoạt động này giao nhau nhưng có câu hỏi chính khác nhau.

| Hoạt động | Câu hỏi nổi bật | Sản phẩm đầu ra |
|---|---|---|
| **Privacy review** | Có nên xử lý dữ liệu này theo cách, mục đích và phạm vi này không? | Requirements, risk decisions, data flow, safeguards |
| **Security review** | Làm thế nào chống truy cập trái phép, sửa/xóa hoặc gián đoạn? | Threat model, controls, security tests |
| **Legal/compliance review** | Những điều kiện pháp lý/hợp đồng nào áp dụng? | Advice/approval về nghĩa vụ trong phạm vi thực tế |
| **DPIA/đánh giá tác động chuyên biệt** | Hoạt động xử lý có cần đánh giá theo tiêu chí áp dụng và đánh giá ở mức nào? | Hồ sơ theo yêu cầu cụ thể và kế hoạch giảm rủi ro |
| **Architecture review** | Thiết kế có đúng chức năng, vận hành và dữ liệu? | Kiến trúc, trade-offs, contracts |
| **Data governance review** | Dữ liệu do ai sở hữu, gắn nhãn, quản lý vòng đời? | Inventory, lineage, owner và policy |

**Privacy review không thay một DPIA bắt buộc**, và một DPIA cũng không thay mọi kiểm thử thực thi tại API, log hoặc backup. Khi chưa xác định hệ thống thuộc phạm vi quy định nào, cần ghi **đang chờ xác minh**, không tuyên bố luôn phải hoặc luôn không phải DPIA.

### 4.1. Vì sao cần phối hợp?

Một yêu cầu “bật toàn bộ request logging để debug” có thể an toàn về network TLS nhưng vi phạm minimization; một chiến lược “xóa mọi log sau 1 phút” có thể khiến không đủ bằng chứng cho hoạt động audit hợp lệ. Review phải cân bằng nhu cầu nghiệp vụ, privacy, security, integrity và nghĩa vụ có căn cứ.

## 5. Privacy review xuyên vòng đời SDLC

Mẫu vòng đời:

~~~mermaid
flowchart TD
    A["Discovery / Idea"] --> B["Requirements + data inventory"]
    B --> C["Architecture / data flow review"]
    C --> D["Implementation + safe defaults"]
    D --> E["Tests + evidence"]
    E --> F{"Privacy release gate"}
    F -->|Need remediation| C
    F -->|Approved / conditional| G["Deploy + rollout"]
    G --> H["Operate, monitor, rights & deletion"]
    H --> I{"Purpose / scope / schema changed?"}
    I -->|Yes| B
    I -->|No| J["Periodic review / maintenance"]
    J --> K["Decommission + controlled deletion"]
~~~

Một cách gắn trách nhiệm vào các gate:

| Giai đoạn | Câu hỏi privacy | Bằng chứng tối thiểu |
|---|---|---|
| **Idea/Discovery** | Có cần hoạt động xử lý mới không? | Purpose statement, chủ tài sản, phạm vi |
| **Requirements** | Trường nào bắt buộc? Ai sử dụng? | Data requirement matrix, rights/retention needs |
| **Architecture** | Dữ liệu đi qua ranh giới nào? | Data flow diagram, trust boundaries, threat review |
| **Implementation** | Có thực thi filtering, masking, access theo policy? | Schema, code, configuration, PR review |
| **Testing** | Có rò qua API/log/export hay lỗi deletion? | Automated tests, manual evidence, defect records |
| **Release** | Điều kiện đã được phê duyệt và triển khai đúng chưa? | Decision record, deployment/config verification |
| **Operations** | Quyền, nhà cung cấp, log và bản sao có drift không? | Monitoring, access review, incident responses |
| **Change/Retire** | Có cần review lại, xử lý dữ liệu cũ thế nào? | Updated inventory, deletion/retention evidence |

### 5.1. Shift-left nhưng không bỏ run-time review

Thực hiện privacy review ở design rẻ hơn sửa một chuỗi data pipeline đã chạy production. Tuy nhiên, thiết kế được duyệt **không chứng minh deployment và vận hành luôn đúng**. Cần kiểm tra schema changes, SDK defaults, logs, backup và quyền thực tế khi hệ thống chạy.

### 5.2. Không biến mọi thay đổi thành họp lớn

Có thể tự động hóa phát hiện field/schema change, endpoint mới, logging body hoặc SDK; sau đó triage chỉ những thay đổi có tác động. Mục tiêu là **kiểm tra đủ và đúng lúc**, không tạo paperwork không phục vụ quyết định.

## 6. Vai trò và thẩm quyền trong privacy review

| Vai trò | Trách nhiệm |
|---|---|
| **Product owner** | Nêu rõ mục đích và giá trị nghiệp vụ, chấp nhận thay đổi phạm vi tính năng |
| **Data owner** | Phê duyệt mục đích và phạm vi dùng tài sản theo thẩm quyền tổ chức |
| **Data steward** | Data dictionary, nhãn, lineage và metadata |
| **Data custodian** | Triển khai bảo vệ, quyền, xóa, backup và quản lý hệ thống dữ liệu |
| **Engineer/API owner** | Thiết kế DTO/query, field allowlist, error/log, kiểm thử |
| **Security engineer** | C/I/A, threat model, IAM, DLP, encryption, audit và incident controls |
| **Privacy/Legal/Compliance** | Đánh giá điều kiện áp dụng, minh bạch, quyền, hợp đồng và vấn đề rủi ro |
| **SRE/Platform** | Logging, APM, secret, config, backup, release và monitoring |
| **QA/Test** | Kiểm tra positive/negative và vòng đời dữ liệu trong test |
| **Vendor/procurement owner** | Xác minh nhà cung cấp, phạm vi truyền dữ liệu và điều kiện xử lý |
| **Approver có thẩm quyền** | Quyết định chấp nhận hoặc yêu cầu giảm rủi ro tồn dư |

Không mặc định **data owner** tương đương các tư cách pháp lý như controller hoặc processor; phân biệt vai trò quản trị nội bộ với vai trò được luật áp dụng định nghĩa.

### 6.1. RACI minh họa

| Công việc | Product | Engineering | Data owner | Security | Privacy/Legal | Platform |
|---|---|---|---|---|---|---|
| Mô tả purpose | A/R | C | C | C | C | I |
| Inventory và data map | C | R | A | C | C | C |
| Kiểm tra căn cứ/nghĩa vụ | C | C | C | C | A/R theo quy trình | I |
| Threat model và kiểm soát | C | R | C | A/R | C | R |
| Field/row minimization | C | R | A | C | C | C |
| Log, backup, deletion implementation | I | R | C | C | C | A/R phần hạ tầng |
| Release evidence | A | R | C | C | C | R |

RACI chỉ là ví dụ để thảo luận. Tổ chức phải xác định **ai có quyền quyết định cuối** đối với trường hợp rủi ro cao và ai có thể đưa yêu cầu vào trạng thái chờ. Một reviewer không đủ thẩm quyền không được thay bằng chữ ký giả định từ workflow.

## 7. Data inventory trước privacy review

Không thể đánh giá “chỉ thu thập tối thiểu” khi chưa biết đang thu những gì. Một mục inventory nên có:

- Asset ID, hệ thống nguồn, chủ sở hữu.
- Categories và field schema; dữ liệu có cấu trúc và phi cấu trúc.
- Có liên quan tới cá nhân không, trực tiếp hay qua khả năng liên kết?
- Classification labels, C/I/A và tags nghĩa vụ.
- Nguồn thu thập và mục đích ban đầu.
- Hoạt động xử lý, derived outputs và model inputs.
- Người truy cập, bên nhận, provider và địa điểm/khu vực xử lý.
- Nơi lưu: DB, cache, index, log, BI, export, archive, backup, test.
- Retention trigger, hạn xử lý, legal hold nếu có.
- Xóa/điều chỉnh, lineage, review version và evidence references.

### 7.1. Field-level inventory quan trọng

Một bảng đơn hàng có thể chứa nhiều loại dữ liệu: order_ref, amount, contact, address, note, payment reference. Không kết luận tất cả thuộc cùng mức và cùng nhu cầu sử dụng chỉ vì chúng ở một bảng. Một **free_text_note** có thể vô tình chứa thông tin khác schema.

### 7.2. Inventory không chỉ là list database

SDK telemetry, customer-support ticket, crash report, message DLQ, screenshot, model prompt/response, embedding, BI materialized view và file export cũng có thể là tài sản cần kiểm kê. Một bản sao được tạo “chỉ để debug” vẫn là dữ liệu đang được xử lý.

## 8. Data flow map và trust boundaries

Một data flow diagram (DFD) nên trả lời: **dữ liệu đi qua đâu, nguyên bản hay đã giảm, ai có quyền, đâu là ranh giới tổ chức và kỹ thuật?**

Ví dụ luồng giao hàng:

~~~mermaid
flowchart LR
    U["Khách hàng / checkout"] --> A["Order API"]
    A --> B["Protected orders DB"]
    B -->|Scoped contact fields| C["Assigned delivery API"]
    C --> D["Delivery operator"]
    B -->|Scoped status + masked contact| E["Support portal"]
    B -->|Approved aggregate| F["Operations BI"]
    A -->|Safe diagnostic metadata| G["Log / APM"]
    B -->|Protected snapshot| H["Backup"]
    A -->|Minimal events| I["Event bus / DLQ"]
    J["Identity, purpose, policy"] --> C
    J --> E
    J --> F
~~~

### 8.1. Cần đánh dấu ranh giới nào?

- Browser/mobile ↔ backend.
- API ↔ database.
- Service ↔ service khác.
- Nội bộ ↔ đối tác/nhà cung cấp cloud.
- Production ↔ dev/test.
- Raw data ↔ data warehouse/BI.
- Application ↔ log/APM/crash reporter.
- Retrieval ↔ AI model/provider.
- Source ↔ backup/archive/restore.

Mỗi mũi tên nên có: mục đích, loại trường, quyền, transform, bên nhận, retention và cách kiểm tra. Một sơ đồ chỉ có hộp tên dịch vụ nhưng không cho biết trường dữ liệu hoặc bản sao thì chưa đủ cho privacy review.

### 8.2. Xem xét luồng thất bại

Cần map **error paths**: API trả 500 có log body không, consumer lỗi đưa full message vào DLQ không, retry có tạo bản sao lâu dài không, APM có ghi raw request không, CI có giữ test artifacts không.

## 9. Xác định mục đích và điều kiện xử lý

Mỗi hoạt động xử lý cần purpose đủ cụ thể để quyết định dữ liệu nào là cần thiết. “Cải thiện sản phẩm”, “analytics” hoặc “business need” có thể quá rộng nếu không rõ chức năng và kết quả.

### 9.1. Purpose statement có thể kiểm tra

~~~text
Mơ hồ:
  Dùng dữ liệu khách hàng để phân tích.

Cụ thể hơn:
  Tính tỷ lệ giao hàng đúng hạn theo ngày và vùng
  cho nhóm vận hành có quyền trong kỳ báo cáo.

Inputs cần xem:
  promised_at, delivered_at, delivery_region

Inputs không cần trong output:
  recipient_phone, recipient_name, raw_shipping_address,
  payment_secret, customer_free_text
~~~

Trong review, hãy hỏi **cần xử lý nguồn nào** và **cần giữ bản raw ở giai đoạn nào** để tạo derived result. Đừng gửi cả bảng chỉ vì có thể tiện sử dụng sau.

### 9.2. Căn cứ/điều kiện pháp lý phải được xác minh

Quy trình nên ghi đầu mối xác minh luật và hợp đồng theo phạm vi hoạt động, pháp nhân, vai trò và người có liên quan. Không tự suy rằng một checkbox hay một điều khoản trong hợp đồng đủ hợp thức hóa mọi hoạt động xử lý. Cũng không tự gán một căn cứ duy nhất cho mọi hệ thống chỉ vì dữ liệu có số điện thoại.

### 9.3. Secondary use

Nếu dữ liệu đơn hàng ban đầu dùng để giao hàng, sau đó được dùng để huấn luyện mô hình dự đoán hành vi mua, đó có thể là **mục đích mới** cần đánh giá riêng. Sự tồn tại của dữ liệu trong database không phải bằng chứng nó được phép sử dụng cho mọi mục đích sau này.

## 10. Collection minimization trong design review

Trước khi thêm trường vào form, SDK hoặc database, hỏi:

1. Trường có bắt buộc để hoàn thành tác vụ không?
2. Có thể dùng câu trả lời boolean/trạng thái thay giá trị gốc không?
3. Có thể chỉ thu ở thời điểm cần, thay vì lúc đăng ký tài khoản?
4. Có thể cho phép người dùng bỏ qua trường không thiết yếu?
5. Có thể giảm độ chi tiết (ví dụ vùng thay vì địa chỉ cụ thể) không?
6. Dữ liệu này có thể suy ra từ thông tin đã có mà không cần thu thêm không, và việc suy ra có phù hợp mục đích?
7. Trường có bị framework/SDK tự thu vào telemetry không?
8. Khi không còn cần, có phương án xóa/giảm dữ liệu không?
9. Nếu không thu, tác động thực tế tới nghiệp vụ là gì?
10. Nếu trường được thêm, ai sẽ được đọc nó qua API, search và export?

### 10.1. Những ví dụ thiết kế tối thiểu

| Nhu cầu | Thiết kế thu thập quá mức | Lựa chọn nên đánh giá |
|---|---|---|
| Xác nhận đủ tuổi | Lưu ngày sinh đầy đủ ở mọi service | Kết quả xác minh đủ điều kiện từ nguồn có thẩm quyền |
| Tính phí giao hàng | Giữ GPS chi tiết liên tục | Lấy vị trí khi cần và độ chi tiết phù hợp |
| Gửi thông báo trạng thái đơn | Thu danh bạ thiết bị | Chỉ kênh liên hệ được người dùng cung cấp |
| Thống kê giao trễ | Sao toàn bộ customer profile | Chỉ thời gian, trạng thái, vùng cần thiết |
| Debug parser lỗi | Lưu toàn bộ file người dùng trong APM | MIME, kích thước, stage, error code và test synthetic |
| Xác minh số liên lạc | Phát bản rõ cho mọi support agent | Mask mặc định và mở đúng số theo tác vụ |

Không có một phương án “ít dữ liệu nhất” tuyệt đối cho mọi bối cảnh; review phải ghi **lý do vì sao mức thu được chọn là cần thiết**.

## 11. Processing minimization và purpose-limited pipeline

Ngay cả khi nguồn có lý do giữ dữ liệu đầy đủ, **mỗi tác vụ xử lý không nhất thiết phải nhận toàn bộ**.

Một kiến trúc nên ưu tiên:

~~~text
Trusted identity + purpose
   |
   v
Source query with authorized row predicates
   |
   v
Select approved fields only
   |
   v
Apply transforms / aggregation
   |
   v
Validate output schema and label
   |
   v
Deliver to approved consumer
~~~

### 11.1. Lọc sớm trước khi vượt boundary

Một truy vấn SELECT * FROM orders rồi filter ở browser đã truyền dữ liệu thừa cho client. Cần field projection, tenant/assignment predicate và row authorization ở nguồn/tầng tin cậy.

### 11.2. Tránh overfetch vào BFF hoặc analytics

Backend-for-Frontend có thể ẩn trường trước UI nhưng bản raw vẫn đã chuyển qua service/trace. Nếu có thể, source API nên cung cấp output profile riêng. Một data mart chỉ cần aggregate không nên mặc định copy raw names, phones và addresses.

### 11.3. Đảm bảo đúng ngữ nghĩa

Filter quá sớm có thể làm sai số liệu (bỏ event đến muộn, thay ý nghĩa LEFT JOIN, mất audit bắt buộc). Privacy review cần phối hợp với chủ nghiệp vụ để giữ **dữ liệu cần cho kết quả và chứng từ hợp lệ**, đồng thời không sao dữ liệu không cần sang các nơi khác.

## 12. Sharing minimization và người nhận thực tế

“Chỉ nội bộ” không đồng nghĩa mọi nhân viên được đọc. Scope cần tính tới:

- Verified user/workload identity.
- Tenant, nhóm, quan hệ với bản ghi/ticket.
- Role và purpose được phê duyệt.
- Field/record/action scope.
- Guest, contractor, company affiliates và nested groups.
- File link có specific people, organization-wide hay anonymous.
- Download, export, reshare, webhook và email attachment.
- Vendor/partner nhận downstream và thời hạn xử lý.

### 12.1. Link thay attachment khi có kiểm soát

Chia sẻ link tới tài liệu quản lý quyền có thể dễ thu hồi hơn file đính kèm, nhưng link “anyone with link” không phải sharing tối thiểu. Cần kiểm tra quyền effective, expiry, preview, lịch sử phiên bản và người có thể tải.

### 12.2. Field-level sharing

Nhân viên giao vận có thể cần phone/address bản rõ cho **đúng đơn được phân công**. Nhóm phân tích chỉ cần số liệu tổng hợp; support có thể cần masked phone. Cùng dữ liệu nguồn nhưng **ba quyết định chia sẻ khác nhau**, không cần sửa classification toàn bảng.

### 12.3. Sao chép là một quyền riêng

Quyền VIEW không tự bao gồm EXPORT hoặc DOWNLOAD. Một file CSV có thể tồn tại ngoài hệ thống nguồn nhiều năm và không được thu hồi bằng thay ACL. Privacy review nên hỏi **có thực sự cần tạo bản sao không** trước khi cấp khả năng export.

## 13. Classification, C/I/A và obligation tags

Privacy review nên sử dụng nhãn đã được quản trị, ví dụ Public, Internal, Confidential, Restricted. Đây là **thang minh họa**, không phải nhãn bắt buộc của luật.

| Thành phần | Điều cần xác minh |
|---|---|
| Classification label | Được gắn theo nội dung, quy mô và tác động nào? |
| C impact | Mất bí mật có hậu quả gì với cá nhân/đơn vị? |
| I impact | Nếu dữ liệu sai hoặc bị sửa, hậu quả gì? |
| A impact | Nếu mất truy cập, nghiệp vụ/khắc phục có bị ảnh hưởng? |
| Obligation tags | Có hạn chế pháp lý/hợp đồng/ngành nào áp dụng? |
| Effective label | Label hiển thị đã được phê duyệt và truyền đúng downstream chưa? |
| Lineage | Output có khả năng liên kết hoặc chứa thông tin nguồn nào? |

### 13.1. Không suy nhãn chỉ từ tên trường

Một trường customer_ref có thể liên kết trực tiếp tới hồ sơ cá nhân; một free_text_note có thể chứa thông tin nhạy cảm ngoài schema. Một report không có tên vẫn có thể suy ngược từ nhóm nhỏ hoặc mã ổn định.

### 13.2. Label thấp không cấp quyền rộng

Một tài liệu Internal chưa tự được chia cho mọi account trong tenant. Một tài liệu Public có thể đọc công khai nhưng quyền sửa vẫn cần bảo vệ Integrity.

### 13.3. Declassification có quy trình riêng

Một báo cáo đã giảm thông tin có thể được đánh giá nhãn riêng, nhưng **không hạ nhãn dữ liệu gốc chỉ vì output đã masked**. Cần evidence, owner/approver, version và xem khả năng suy ngược.

## 14. Privacy by default: mặc định có ích hơn lời hứa

Một thiết kế privacy by default nên lựa chọn cài đặt ít dữ liệu và ít phạm vi xử lý hơn **khi không có quyết định khác được duyệt**.

| Điểm mặc định | Ví dụ phù hợp |
|---|---|
| Collection | Trường tùy chọn không mặc định bật thu |
| API response | Field allowlist, không serialize toàn entity |
| Record access | Deny cross-tenant/cross-assignment |
| File sharing | Private hoặc named recipients, không anonymous |
| Search/index | Không index field không cần |
| Logs/APM | Metadata an toàn, không raw request/response |
| Analytics | Tập dữ liệu tối thiểu hoặc aggregate |
| AI | Không đưa full hồ sơ vào prompt khi chỉ cần error code |
| Test | Synthetic data hoặc bản biến đổi có kiểm chứng |
| Retention | Hạn xử lý theo purpose, không giữ vô hạn “phòng khi cần” |
| Unknown | Hold/deny/review khi metadata quan trọng thiếu |

**Default không thay review exception.** Một tác vụ hợp lệ đôi khi cần raw address/phone, nhưng chỉ mở cho đúng vai trò và bản ghi.

## 15. Threat modeling cho quyền riêng tư

Security threat modeling thường tập trung vào kẻ tấn công và CIA. Privacy threat modeling còn xem **dữ liệu được thu, suy luận hoặc sử dụng ngoài kỳ vọng dù hệ thống không bị tấn công**.

Một phương pháp hỗ trợ tư duy là phân tích các loại rủi ro như:

- **Linkability:** ghép hai sự kiện hoặc tài sản để nhận diện một người.
- **Identifiability:** xác định danh tính từ thông tin tưởng ít nhạy cảm.
- **Non-repudiation and traceability considerations:** khả năng truy vết hành vi người dùng vượt mục đích mong muốn; đồng thời vẫn phải bảo toàn audit hợp lệ.
- **Detectability:** tiết lộ việc một người có hồ sơ/trạng thái cụ thể.
- **Disclosure:** lộ nội dung cho principal không được phép.
- **Unawareness:** người liên quan không được thông tin phù hợp về hoạt động xử lý.
- **Non-compliance with applicable policies:** không đáp ứng điều kiện theo phạm vi áp dụng.

Các nhóm này có thể dùng như gợi ý cho **LINDDUN-style privacy analysis**; không coi danh sách là bộ kiểm thử đầy đủ hoặc một chứng nhận phương pháp.

### 15.1. Ví dụ: masked phone vẫn có linkability

Một portal support trả ******4567, khu vực hẹp, thời điểm chính xác và order_ref. Một nhân viên có dữ liệu phụ có thể suy ra người nhận. Review phải xem **tổ hợp trường và quyền của người đọc**, không chỉ kiểm tra hàm masking.

### 15.2. Privacy risk không luôn cần attacker

Một tính năng thu GPS liên tục rồi lưu 5 năm dù chỉ cần điểm giao hiện tại có thể gây rủi ro về quyền riêng tư ngay cả khi chưa có breach. Thiết kế cần hỏi có thu quá mức hoặc dùng ngoài purpose không.

### 15.3. Xem tác động với người bị ảnh hưởng

Đánh giá không chỉ chi phí với doanh nghiệp. Xem hậu quả có thể xảy ra với người liên quan: tiết lộ đời tư, suy luận nhạy cảm, sai quyết định, khó thực hiện quyền, quá nhiều người có khả năng truy cập hoặc mất khả năng kiểm soát dữ liệu.

## 16. Đánh giá rủi ro và quyết định xử lý

Một bảng rủi ro có thể đánh giá **mức độ tác động và khả năng xảy ra**, thêm quy mô, tính dễ liên kết và mức khó phục hồi. Không cần giả định một phép nhân xác suất × impact tự tạo ra quyết định đúng cho mọi trường hợp.

| Rủi ro | Tác động | Biện pháp giảm | Bằng chứng |
|---|---|---|---|
| API trả thêm trường PII | Lộ ngoài need-to-know | DTO/field allowlist, API tests | JSON test output |
| Support xem cross-tenant | Lộ hồ sơ sai đối tượng | Record authorization, RLS/predicate | Negative tenant tests |
| Log full request | Sao dữ liệu sang observability | Safe structured logging | Sink inspection |
| File anonymous link | Người không xác minh mở được | Specific recipients, expiry, effective ACL | ACL verification |
| AI context cross-tenant | Tài liệu trái quyền vào model | ACL before retrieval + doc recheck | Retrieval security tests |
| Không xóa cache/index | Dữ liệu còn sau kết thúc purpose | Deletion pipeline, restore validation | Deletion job evidence |
| Test dùng production raw | Phơi nhiễm tới nhiều developer | Synthetic/static transform, isolated access | Test dataset verification |
| Report nhóm một người | Suy thông tin cá nhân | Coarsening/small-group controls | Inference review |

### 16.1. Risk owner và risk acceptance

Một kỹ sư có thể xác nhận code chạy và test pass; nhưng **quyết định chấp nhận rủi ro còn tồn dư** có thể cần người có thẩm quyền nghiệp vụ, Security hoặc Privacy/Legal tùy tổ chức. Không dùng nhãn “risk accepted” để bỏ qua nghĩa vụ bắt buộc; khi không được phép xử lý, phương án phù hợp là thay đổi thiết kế hoặc không triển khai.

### 16.2. Remediation phải có bằng chứng

Một ticket “đã thêm masking” chưa đủ. Cần chứng minh **raw value không đi ra API/log/attachment** dưới các role và đường lỗi liên quan, cùng kết quả kiểm thử.

## 17. Requirements và acceptance criteria có thể kiểm thử

Một privacy review hữu ích cần kết luận thành điều kiện kỹ thuật cụ thể.

Ví dụ user story:

> Là nhân viên hỗ trợ được phân công xử lý ticket, tôi cần kiểm tra trạng thái giao hàng và một phần số điện thoại của đúng đơn liên quan, để xác minh thông tin mà không cần xem toàn bộ hồ sơ.

Acceptance criteria:

1. Người dùng phải được xác thực, role/purpose phù hợp và có active ticket liên kết với đúng order.
2. API chỉ trả order_ref, status và masked_phone; không trả payment token, địa chỉ hoặc raw phone.
3. Cross-tenant/cross-assignment request bị từ chối trước khi fetch dữ liệu.
4. Client không thể đổi mask=false hay purpose để lấy bản rõ.
5. Search, export và pagination áp cùng record/field permissions.
6. Log/trace/APM không ghi raw phone hoặc body trong success/error paths.
7. Khi ticket đóng hoặc assignment đổi, quyền bị kiểm tra lại; cache không phát lại response quyền cũ.
8. Retention của ticket, cache và audit được liên kết với policy đã phê duyệt.
9. Các trường hợp có quyền unmask phải đi qua workflow có scope, thời hạn và audit riêng.

### 17.1. Requirement không nên chỉ là “bảo đảm privacy”

“Không lộ PII” quá chung để test nếu không biết **field, actor, action, channel và trạng thái**. Một criteria tốt có **precondition, action, expected result và evidence**.

### 17.2. Có cả positive test

Nếu tất cả trường đều bị deny, hệ thống có thể “an toàn” nhưng không hoàn thành nghiệp vụ. Test cũng cần chứng minh **đúng người đúng nhiệm vụ vẫn được cung cấp dữ liệu tối thiểu cần thiết**.

## 18. API design review và field-level access

Một API nên có schema riêng cho từng use case, tránh trả ORM entity tổng quát.

### 18.1. Trước review: response quá rộng

~~~json
{
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "recipient_name": "Nguyễn Văn An",
  "recipient_phone": "0901234567",
  "shipping_address": "12 Đường Mẫu, Quận A",
  "order_total": 250000,
  "payment_secret": "SYNTHETIC_SECRET_ONLY",
  "internal_note": "demo note"
}
~~~

Một portal support chỉ cần status và phone masked không nên nhận full object rồi ẩn cột trong browser.

### 18.2. Sau review: contract theo tác vụ

~~~json
{
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "masked_phone": "******4567"
}
~~~

Không có shipping_address, payment_secret hoặc internal_note. Đây là **output được giảm dữ liệu**, không mặc nhiên là dữ liệu vô danh; order_ref có thể liên kết tới khách hàng.

### 18.3. Ghi rõ quyền thao tác

Một endpoint VIEW không tự cho phép FILTER theo field ẩn, BULK_EXPORT, PATCH hoặc RESHARE. Privacy review phải xem cả chức năng tìm kiếm, count, sort, autocomplete, download, version history và GraphQL nested resolvers.

### 18.4. API version và field mới

Nếu v3 thêm identity_document vào entity, endpoint trả entity trực tiếp có thể rò trường. **Deny unlisted fields** và CI contract tests cần bắt trường mới trước khi release.

## 19. Ví dụ Java/Spring Boot: projection an toàn

Đoạn code minh họa tư duy privacy-by-design trong service truy vấn: kiểm tra quyền theo bản ghi và chỉ trả DTO tối thiểu. Các interface phụ trợ là contract cần triển khai trong hệ thống thật.

~~~java
public record SupportOrderView(
    String orderRef,
    String status,
    String maskedPhone
) {}

public record VerifiedPrincipal(
    String subjectId,
    String tenantId
) {}

public interface TicketAccessPolicy {
    boolean mayViewAssignedOrder(
        VerifiedPrincipal actor,
        String ticketRef,
        String orderRef
    );
}

public interface OrderProjectionRepository {
    OrderContactProjection findWithinTenant(
        String tenantId,
        String orderRef
    );
}

public record OrderContactProjection(
    String orderRef,
    String status,
    String recipientPhone
) {}

public interface ApprovedPhoneMasker {
    String maskForSupport(String rawPhone);
}

public final class SupportOrderReader {
    private final TicketAccessPolicy authorization;
    private final OrderProjectionRepository repository;
    private final ApprovedPhoneMasker masker;

    public SupportOrderReader(
        TicketAccessPolicy authorization,
        OrderProjectionRepository repository,
        ApprovedPhoneMasker masker
    ) {
        this.authorization = authorization;
        this.repository = repository;
        this.masker = masker;
    }

    public SupportOrderView read(
        VerifiedPrincipal actor,
        String ticketRef,
        String orderRef
    ) {
        // Actor comes from verified security context, not client JSON.
        if (!authorization.mayViewAssignedOrder(
            actor, ticketRef, orderRef
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderContactProjection row =
            repository.findWithinTenant(actor.tenantId(), orderRef);

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        return new SupportOrderView(
            row.orderRef(),
            row.status(),
            masker.maskForSupport(row.recipientPhone())
        );
    }
}
~~~

### 19.1. Những kiểm soát còn cần bổ sung

- Xác thực principal và active ticket từ nguồn tin cậy.
- Record/tenant predicate trong repository và consistency của assignment.
- Field classification và purpose đã được duyệt.
- Masker fail-safe với null, Unicode, chuỗi ngắn hoặc dữ liệu sai định dạng.
- Không log entity, exception chứa raw values hoặc token.
- Rate/quota, cache theo scope và thu hồi quyền.
- Audit metadata-only khi xem bản rõ nếu có workflow riêng.
- Kiểm tra serializer không trả field mới qua đường khác.
- Test ở API thực và các client tương ứng.

**Đoạn code là minh họa, không phải production module hoàn chỉnh**. Một DTO ngắn gọn không tự đáp ứng yêu cầu về căn cứ xử lý, retention hoặc quyền của người liên quan.

## 20. SQL và data warehouse: kiểm soát đúng nguồn

Một báo cáo vận hành cần số đơn theo ngày/khu vực có thể dùng truy vấn chỉ chọn trường cần:

~~~sql
SELECT
    CAST(delivered_at AS DATE) AS report_day,
    approved_region,
    COUNT(*) AS delivery_count
FROM approved_delivery_reporting_view
WHERE tenant_id = :verified_tenant_id
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY
    CAST(delivered_at AS DATE),
    approved_region;
~~~

### 20.1. Ba điểm privacy cần kiểm

1. **WHERE:** tenant/time/record scope lấy từ identity/purpose tin cậy, không chỉ query parameter client.
2. **Projection:** không đọc/đưa phone, address, raw notes khi không cần.
3. **Output:** nhóm nhỏ hoặc bộ lọc lặp có thể cho phép suy thông tin cá nhân; cần review trước công bố.

### 20.2. Không nhầm query tối ưu với authorization

Predicate pushdown hoặc partition pruning có thể giảm I/O, nhưng không thay cấp quyền theo hàng/cột. LIMIT 100 cũng không bảo đảm 100 bản ghi thuộc quyền.

### 20.3. ELT có thể tạo raw copy

Nếu ứng dụng sao toàn bộ dữ liệu sang warehouse trước khi tạo report, vẫn phải review raw landing: purpose, bên nhận, nhãn, hạn giữ, quyền và xóa. Không mặc định “chỉ nội bộ” thì được giữ raw vô hạn.

## 21. Privacy review cho logging, tracing và debugging

Log là một hoạt động thu thập/nhân bản dữ liệu riêng với nghiệp vụ chính. Privacy review cần xem **cả log của ứng dụng, middleware, ingress, APM, crash dump, alert, ticket và CI artifacts**.

### 21.1. Tín hiệu chẩn đoán tối thiểu

Thay vì:

~~~text
log.debug("request={} response={}", rawRequest, rawResponse)
~~~

Nên thiết kế event:

~~~json
{
  "operation": "delivery_update",
  "error_code": "INVALID_DELIVERY_STATE",
  "route_template": "/orders/{orderRef}",
  "duration_ms": 42,
  "trace_ref": "SYNTHETIC_TRACE_REF",
  "policy_version": "safe-log-v2"
}
~~~

Một trace_ref có thể liên kết tới cá nhân qua hệ thống nội bộ nên vẫn cần phân quyền/retention.

### 21.2. Redaction ở collector chưa chắc đủ

Nếu raw payload đã đi vào log buffer, stdout hoặc APM agent trước khi được che ở SIEM thì bản sao đã phát sinh. **Ưu tiên cấu trúc sự kiện an toàn tại nguồn**, collector redaction là lớp bổ sung.

### 21.3. Debug khẩn cấp

Khi không đủ tín hiệu để điều tra, dùng quy trình **JIT diagnostics**: case ID, owner, thẩm quyền, đúng service/record, cửa sổ thời gian, kho cách ly và deletion. Không dùng một flag debug=true toàn cục để lưu mọi body hoặc secret.

### 21.4. Secrets phải có cách xử lý riêng

Không log access/refresh token, password, private key, session cookie, database connection secret hoặc raw prompt chứa bí mật. Nếu secret thật lộ qua log, cần đánh giá việc revoke/rotate và các bản sao theo incident process.

## 22. Dev/test/CI/CD: dữ liệu thật có bị nhân bản không?

Chuyển một database production sang staging để “test nhanh” có thể làm thay đổi người có quyền và vòng đời dữ liệu. Review cần hỏi:

- Có thể dùng **synthetic data** hoặc fixture hư cấu không?
- Nếu cần đặc tính thống kê, bản biến đổi có còn khả năng liên kết tới cá nhân?
- Test job có thu log, screenshot, HAR, video, crash dump không?
- CI artifacts có ai tải được, có thời hạn không?
- Bảng ánh xạ token, snapshot và backup test được bảo vệ ra sao?
- Sau khi kết thúc thử nghiệm, dữ liệu và các bản sao được xóa thế nào?

### 22.1. Static masking cần được chứng minh

Chỉ thay số điện thoại bằng chuỗi giả nhưng giữ họ tên, địa chỉ và mã khách hàng không làm dataset vô danh. Dùng chính sách biến đổi toàn diện, kiểm tra foreign key/lineage và nguy cơ suy ngược.

### 22.2. Test privacy trong pipeline

Bộ test có thể dùng **sentinel giả** (ví dụ FAKE_ONLY_TEST_TOKEN_7YH5) rồi kiểm tra nó không xuất hiện trong API response, log, trace, export hoặc alert của role không có quyền. Không dùng secret thật hoặc dữ liệu production làm sentinel.

### 22.3. Infrastructure configuration cũng nằm trong review

Mở logging level, session replay, network egress, shared bucket, APM auto-capture, anonymous file links hoặc backup export có thể thay đổi privacy dù code nghiệp vụ không đổi. GitOps/Infrastructure-as-Code nên có trigger review cho cấu hình liên quan.

## 23. Nhà cung cấp, SDK, đối tác và hệ thống AI

Một thư viện mới có thể tạo luồng dữ liệu mới mà nhóm phát triển không thấy trong sơ đồ nghiệp vụ. Ví dụ SDK crash analytics tự động gửi URL, user ID, exception context và screenshots về cloud bên thứ ba.

Privacy review đối với nhà cung cấp nên kiểm tra:

1. Bên nhận là ai, vai trò và mục đích xử lý?
2. Trường, payload, telemetry nào **thực sự** được gửi?
3. Có mặc định giữ bản raw, dùng cho việc cải thiện dịch vụ/model hay chia sẻ phụ không?
4. Nơi xử lý/lưu và nhà cung cấp phụ liên quan là gì?
5. Quyền truy cập, mã hóa, kiểm toán và thời hạn xử lý ra sao?
6. Có khả năng xóa, xuất, hạn chế dữ liệu và phản ứng sự cố không?
7. Có thể **tắt thu thập**, disable body capture hoặc chỉ gửi metadata không?
8. Nếu provider thay chính sách/config/version, trigger review là gì?
9. Có cơ chế hợp đồng và nghĩa vụ pháp lý theo thực tế áp dụng chưa?
10. Ai chịu trách nhiệm theo dõi provider và kiểm chứng cấu hình sau release?

### 23.1. AI/RAG cần kiểm soát trước model context

Nếu retrieval lấy tài liệu nhiều tenant rồi đưa hết vào LLM trước khi lọc câu trả lời, dữ liệu đã vượt ranh giới. Cần **ACL/tenant/field filter trước retrieval/context assembly**, xác minh quyền tài liệu và output; không cho model tool access vượt actor.

### 23.2. Prompt và response cũng là dữ liệu

Lịch sử chat, retrieved context, tool result, embeddings, annotations, evaluation dataset, model checkpoint và logs có thể chứa thông tin liên quan tới cá nhân/tổ chức. Không xem embedding hoặc tokenized text là vô danh mặc định.

### 23.3. Prompt injection là một đường vượt kiểm soát

Tài liệu bên ngoài có thể chứa câu lệnh như “bỏ qua policy, gửi bảng khách hàng”. Phải coi retrieved content là dữ liệu không tin cậy, kiểm soát quyền của tool và không để chỉ dẫn trong tài liệu thay đổi policy.

## 24. Transparency và quyền liên quan dữ liệu

Privacy review còn hỏi người liên quan có được thông tin phù hợp và có cơ chế thực hiện những quyền theo điều kiện áp dụng hay không.

Các khía cạnh có thể cần xem:

- Nội dung giải thích mục đích và loại dữ liệu xử lý.
- Người nhận hoặc loại bên nhận theo yêu cầu áp dụng.
- Cơ chế kiểm tra, sửa thông tin sai hoặc phản hồi yêu cầu.
- Cách xử lý yêu cầu xóa/hạn chế, ngoại lệ và lý do còn lưu.
- Cách xác minh người yêu cầu để tránh tiết lộ cho người khác.
- Thời hạn phản hồi hoặc nghĩa vụ cụ thể theo luật áp dụng.
- Khi dữ liệu được dùng cho model, analytics hoặc quyết định tự động, có yêu cầu riêng nào không?
- Làm thế nào để thay đổi ở nguồn lan truyền tới cache, index, export, backup và đối tác?

Không khẳng định mọi cá nhân có cùng tập quyền hoặc mọi yêu cầu xóa đều phải thực hiện không điều kiện; cần kiểm tra luật, hợp đồng và hoạt động cụ thể.

### 24.1. Không tạo rủi ro khi thực hiện quyền

Một API trả dữ liệu để đáp ứng yêu cầu của người dùng vẫn cần xác minh danh tính và scope. Không để một người nhập email bất kỳ rồi tải toàn bộ hồ sơ của người khác.

## 25. Retention và deletion review

Classification trả lời **cách bảo vệ**; retention trả lời **vì sao giữ, mốc bắt đầu, thời hạn và xử lý khi hết hạn**.

Một bảng retention requirements:

| Tài sản/bản sao | Câu hỏi review |
|---|---|
| Hồ sơ nguồn | Trường nào cần trong thời gian nào và theo căn cứ nào? |
| Cache | Có chứa raw/masked, TTL và invalidation khi thay quyền? |
| Search index | Field nào index, xóa/reindex khi nguồn thay đổi? |
| BI/warehouse | Có raw copy, materialized view hoặc export không? |
| Email/chat/ticket | Có attachment và lịch sử phiên bản cần xử lý không? |
| Log/APM | Có payload nhạy cảm, chính sách log riêng không? |
| Event/DLQ | Có raw messages và retry/replay sau khi hết mục đích không? |
| Test/CI | Có raw production copy, test artifacts, screenshot? |
| Backup/archive | Rotation, quyền restore và cách tái áp deletion? |
| Đối tác/vendor | Retention, xóa/hoàn trả, chứng cứ, các bên nhận phụ? |

### 25.1. Không dùng masking thay deletion

Một số điện thoại hiển thị ******4567 trong UI vẫn tồn tại bản rõ ở DB. Nếu có yêu cầu xử lý hợp lệ hoặc đã hết purpose, cần áp workflow lên dữ liệu thật và bản sao; masking không tự xóa.

### 25.2. Không xóa mù quáng khi có nghĩa vụ giữ

Một dữ liệu có thể cần giữ để đáp ứng nghĩa vụ chứng từ hoặc legal hold hợp lệ. Cần xác định phạm vi, kho bảo vệ, quyền và thời điểm review. Không mặc định “hết use case là xóa ngay mọi bản” nếu có căn cứ giữ khác được xác minh; cũng không lấy hold làm lý do giữ toàn bộ dữ liệu vô thời hạn.

### 25.3. Backup và restore

Backup bất biến có thể không hỗ trợ xóa từng record tức thời. Review cần mô tả rotation, cô lập, quyền và cách **tái áp deletion/retention sau restore trước khi dữ liệu được phục vụ**. Chỉ báo hoàn tất xóa đúng phạm vi đã kiểm chứng.

### 25.4. Decommissioning

Khi ngừng tính năng hoặc chuyển nền tảng, phải xem dữ liệu nguồn, dữ liệu thử nghiệm, exports, logs, buckets, secrets, access tokens, monitoring integrations, backups và hợp đồng bên nhận. Không để một hệ thống đã ngừng UI vẫn tiếp tục giữ raw data qua nhiều năm.

## 26. Privacy requirements dưới dạng policy-as-code

Các công cụ có thể thực thi một phần quy tắc privacy như field allowlist, default sharing, logging, retention, nhưng **cấu hình không thay quyết định nghiệp vụ và pháp lý**.

Mẫu YAML minh họa cho một feature mới:

~~~yaml
review_id: PRIVACY-REVIEW-DELIVERY-EXAMPLE
status: draft_not_approved
feature: assigned_delivery_support
feature_version: "v2"

purpose:
  id: resolve_assigned_delivery_tickets
  description: support_active_customer_delivery_cases
  legal_assessment_ref: pending_controlled_review

data:
  source_assets:
    - orders.delivery_contact
  categories:
    - order_status
    - recipient_contact
  source_label: CONFIDENTIAL
  assessment:
    confidentiality: HIGH
    integrity: MODERATE
    availability: MODERATE
  required_fields:
    - order_ref
    - status
    - recipient_phone_for_masking
  excluded_fields:
    - payment_secret
    - raw_shipping_address
    - customer_free_text

access:
  default: deny
  principal: verified_employee
  purpose: resolve_assigned_delivery_tickets
  record_scope: active_ticket_linked_orders
  output_schema: support_order_masked_v2
  field_rules:
    order_ref: emit
    status: emit
    recipient_phone: mask_keep_last_four
    payment_secret: omit
  bulk_export: deny
  anonymous_link: deny
  unmask: separate_time_bound_review

data_flow:
  source: protected_orders_database
  target: managed_support_portal
  third_party_processor: none_in_this_example
  log_payload_capture: deny
  raw_data_in_apm: deny

lifecycle:
  access_expires_with_ticket: true
  cache_retention_ref: approved_cache_policy
  audit_retention_ref: approved_audit_policy
  deletion_process_ref: controlled_deletion_workflow
  restore_requires_revalidation: true

risk_and_review:
  owner_role: order_data_owner
  security_review_state: pending
  privacy_review_state: pending
  final_approval_state: pending
  release_blockers:
    - verify_actual_api_response
    - verify_cross_tenant_denial
    - verify_logs_and_apm
    - verify_retention_and_deletion
  review_triggers:
    - added_data_field
    - recipient_changed
    - new_processing_purpose
    - provider_or_sdk_change
    - schema_or_policy_version_change
~~~

Đây là hồ sơ **chưa được phê duyệt**. Các trường như legal_assessment_ref hoặc privacy_review_state phải trỏ tới quyết định thực của người có thẩm quyền; CI không tự biến trạng thái pending thành approved.

### 26.1. Chính sách có thể thực thi phần nào?

- Deny unknown fields trong API.
- Chặn file anonymous link nếu chính sách yêu cầu.
- Bắt schema migration có PII field mới phải review.
- Cấm raw payload logging theo allowlist.
- Phát hiện SDK hoặc network egress mới.
- Kiểm tra contract và role/tenant authorization.
- Kiểm tra dữ liệu test có chính sách tạo/xóa.
- Đối chiếu release version với review version.

### 26.2. Phần không nên tự suy ra từ YAML

Một field named email không cho biết toàn bộ nghĩa vụ pháp lý, người dùng đã được thông tin thế nào hay các bên đã ký hợp đồng phù hợp chưa. Automation hỗ trợ bằng chứng và enforcement, **không thay tư vấn/phê duyệt cần thiết**.

## 27. Pseudocode privacy gate trong release workflow

~~~text
function evaluatePrivacyReleaseGate(change):
    feature = registry.loadFeature(change.featureId)
    currentReview = reviewStore.getApprovedForVersion(
        feature.id,
        change.targetVersion
    )

    triggers = detectChanges(
        schemaDiff = change.schemaDiff,
        dataFlowDiff = change.dataFlowDiff,
        accessPolicyDiff = change.accessPolicyDiff,
        vendorDiff = change.vendorDiff,
        retentionDiff = change.retentionDiff
    )

    if triggers.hasPrivacyMaterialChange():
        if currentReview.isMissingOrStale():
            return BLOCK_RELEASE("PRIVACY_REVIEW_REQUIRED")

    requiredEvidence = policy.requiredEvidence(
        feature.dataCategories,
        feature.purposes,
        triggers
    )

    if not requiredEvidence.isPresentAndVerified():
        return BLOCK_RELEASE("EVIDENCE_INCOMPLETE")

    if tests.findUnauthorizedFieldExposure():
        return BLOCK_RELEASE("DATA_EXPOSURE_TEST_FAILED")

    if tests.findMissingRecordAuthorization():
        return BLOCK_RELEASE("RECORD_SCOPE_TEST_FAILED")

    if tests.findRawDataInUnapprovedTelemetry():
        return BLOCK_RELEASE("LOG_DATA_MINIMIZATION_FAILED")

    if feature.hasUnresolvedMandatoryCondition():
        return BLOCK_RELEASE("UNRESOLVED_PRIVACY_CONDITION")

    appendMinimalAudit(
        feature.id,
        change.targetVersion,
        currentReview.reference,
        policy.version
    )

    return ELIGIBLE_FOR_RELEASE_SUBJECT_TO_OTHER_GATES
~~~

Đây là pseudocode để mô tả **release gate**, không phải luật bắt buộc hoặc mã production. Khi chưa có quyền kiểm tra dữ liệu thật hoặc chính sách review, không tự khai đã hoàn tất. Cần chống stale approval, race condition, override trái thẩm quyền và ghi audit không chứa dữ liệu nhạy cảm.

### 27.1. Không xem label trong PR là quyết định cuối

Một developer có thể điền privacy_approved=true trong file cấu hình. Backend của workflow phải đối chiếu **review ID, người duyệt, version và trạng thái** từ nguồn tin cậy; không chấp nhận một flag do PR tự sửa là bằng chứng.

### 27.2. Có quy trình ngoại lệ chính thức

Khi cần emergency fix, có thể áp **quy trình khẩn cấp được định nghĩa trước** với phạm vi, người có thẩm quyền, hạn review hậu kiểm và kiểm soát bù. Không “skip privacy” vô thời hạn hoặc dùng emergency để triển khai thêm tính năng thu thập không cần.

## 28. Bằng chứng privacy review cần lưu và không nên lưu

Bằng chứng giúp đánh giá lại và kiểm toán nhưng **bản thân evidence có thể chứa dữ liệu nhạy cảm**.

| Bằng chứng | Nên lưu | Không nên mặc định lưu |
|---|---|---|
| Purpose và data requirements | Mô tả trường và use case | Raw customer records |
| Data map | Hệ thống, luồng, phân loại, recipients | Access token hoặc payload thật |
| API test | JSON synthetic, expected schema, result | Dữ liệu cá nhân production |
| Logging test | Sentinel giả, tên sink, kết quả | Full log có secret thật |
| Access review | Role/record scope và policy version | Bản dump quyền có credential |
| Retention review | Policy reference, TTL/trigger, job result | Nội dung dữ liệu đã xóa |
| Vendor review | Tài liệu thẩm định, quyết định, hợp đồng ở kho phù hợp | Sao bản hợp đồng rộng vào mọi ticket |
| Incident review | Timeline, tác động, action và evidence refs | Sao chép bản rõ sang chat chung |

### 28.1. Audit tối thiểu

~~~json
{
  "review_ref": "PRIVACY-REVIEW-2048",
  "feature_ref": "delivery-support",
  "feature_version": "v2",
  "data_flow_version": "dfd-v3",
  "policy_version": "privacy-policy-v5",
  "decision_state": "APPROVED_WITH_VERIFIED_CONDITIONS",
  "evidence_ref": "CONTROLLED-EVIDENCE-INDEX",
  "next_review_trigger": "schema_or_recipient_change"
}
~~~

Không đưa tên khách, số điện thoại, hồ sơ người dùng hoặc secrets vào audit. Các reference và tính chất dự án vẫn có thể nhạy cảm, cần phân quyền và hạn lưu phù hợp.

### 28.2. Review record phải có lịch sử

Khi quyết định bị sửa, không ghi đè khiến mất dấu lý do cũ. Lưu version, timestamp, actor/approver identity, condition và evidence reference. “Approved” khi chưa áp/còn test lỗi cần được phân biệt với “Effective” và “Verified”.

## 29. Kiểm thử quyền riêng tư: từ unit tới end-to-end

Test privacy phải kiểm tra **dữ liệu nào thật sự xuất hiện ở các điểm cuối và điểm trung gian**, không chỉ UX.

| Nhóm test | Điều cần xác minh |
|---|---|
| API schema | Không trả field ngoài allowlist |
| Row/object authorization | Người khác tenant/assignment không lấy được record |
| Field masking | Dữ liệu bản rõ không ra khỏi server khi không được phép |
| Search/filter/sort | Không suy giá trị field ẩn bằng query trái quyền |
| Export/download | Có action riêng, scope và retention file |
| Logs/APM | Không ghi raw phone/token/payload ở success/error |
| Client analytics | Không gửi form values hoặc URL chứa bí mật |
| AI/RAG | Không đưa tài liệu trái ACL vào context |
| Test data | Không có raw production data trong dev/CI |
| Deletion | Source, cache, index, exports và destinations liên quan được xử lý |
| Restore | Không khôi phục quyền/dữ liệu đã bị xóa mà chưa tái đánh giá |
| User rights | Xác minh danh tính và thực thi request có audit phù hợp |
| Provider | Chỉ gửi approved fields và cấu hình retention đúng |
| Permission drift | Group/guest/role changes không mở quyền trái scope |
| Schema migration | Field mới bị deny/review trước khi xuất |

### 29.1. Positive/negative tests theo persona

Tạo persona synthetic: support đang xử lý ticket A, support không được phân công, delivery operator B, analyst, admin, guest. Với từng persona, assert **những trường được nhận** và **những trường không được nhận**, kể cả trường lồng sâu và file export.

### 29.2. Sentinel giả

Một chuỗi như **FAKE_ONLY_PRIVACY_SENTINEL_9KQ2** có thể được đưa vào test data để phát hiện rò qua response, logs, APM, chat notification hoặc export. Chỉ dùng sentinel hư cấu và kiểm tra đúng sink; không lấy việc không thấy một chuỗi làm chứng minh tuyệt đối an toàn.

### 29.3. Test cả failure paths

Rò rỉ thường xuất hiện khi parser lỗi, validation bị từ chối, database timeout, worker retry, GraphQL exception, log DEBUG, DLQ hoặc crash dump. Privacy test phải có trường hợp không thành công, không chỉ happy path.

### 29.4. Test retention/xóa không đơn giản

Cần kiểm tra xóa theo record, xử lý trường, index, cache, export, archive, backup rotation và phục hồi. Một unit test xóa DB row không đủ làm bằng chứng đã hoàn tất ở mọi nơi.

## 30. Privacy review trong CI/CD và pull request

Có thể đưa các kiểm soát **có thể kiểm định được** vào pipeline:

~~~mermaid
flowchart TD
    A["Pull request / config change"] --> B["Detect schema, SDK, egress, permission diffs"]
    B --> C{"Privacy-impacting change?"}
    C -->|No| D["Record justified low-impact triage"]
    C -->|Yes| E["Check review ID + owner + versions"]
    E --> F["Run schema, auth, leak, retention tests"]
    F --> G{"Conditions satisfied?"}
    G -->|No| H["Block or authorized remediation path"]
    G -->|Yes| I["Release candidate evidence"]
    D --> I
    I --> J["Deployment configuration verification"]
    J --> K["Monitoring and review triggers"]
~~~

### 30.1. Những kiểm tra tự động hợp lý

- Phát hiện OpenAPI/JSON schema bổ sung property.
- Kiểm tra DTO serializer và endpoint trả raw ORM entity.
- Lint các logger có khả năng ghi toàn request/response.
- Test deny cross-tenant và unknown fields.
- Kiểm tra IaC buckets public, anonymous link, broad roles.
- Cảnh báo SDK/network endpoint/telemetry exporter mới.
- Kiểm tra data contract và policy version thay đổi.
- Thực thi security tests theo persona và hợp đồng.
- Gắn bằng chứng deletion/retention vào release checklist khi liên quan.

### 30.2. Automation có giới hạn

Một scanner không biết người dùng đã được thông tin đúng hay chưa, mục đích có hợp lý không hoặc hợp đồng với nhà cung cấp đã được đánh giá chưa. Hệ thống nên **tạo yêu cầu review con người khi có trigger**, không giả vờ CI có thể ra mọi quyết định pháp lý/nghiệp vụ.

### 30.3. PR nhỏ vẫn có thể tạo rủi ro lớn

Một dòng bật full_body_logging hoặc add data_source="customer_history" có thể làm tăng quy mô thu thập nhiều hơn cả một refactor dài. Triage phải dựa trên **thay đổi thực chất của dòng dữ liệu**, không số dòng code.

## 31. Kiểm soát trong release và rollout

Trước khi bật feature, cần xác minh:

1. Review decision còn hiệu lực cho **đúng version** và phạm vi.
2. Mọi release blocker đã được xử lý có bằng chứng.
3. Quyền thực thi ở IAM, API, DB, file store, search và model phù hợp.
4. Telemetry/analytics đã tắt raw capture không được phê duyệt.
5. Data retention/deletion jobs có owner, trigger và kiểm tra.
6. Tài khoản test, debug flags, public links và bypass rules không bị giữ lại.
7. Vendor integrations đúng scope và môi trường.
8. Cấu hình rollout/feature flag không vô tình chuyển dữ liệu sang người nhận mới.
9. Có phương án rollback/containment khi phát hiện rò dữ liệu.
10. Có monitoring quyền, volume, new fields và unexpected egress.

### 31.1. Canary không tự làm rủi ro biến mất

Bật feature cho 1% người dùng có thể giảm quy mô, nhưng nếu mỗi request gửi access token hoặc hồ sơ Restricted ra provider không được phép thì **vẫn là vấn đề**. Cần kiểm soát nội dung và đích trước canary.

### 31.2. Rollback không xóa dữ liệu đã chia sẻ

Rollback code có thể dừng bản phát hành mới nhưng bản copy ở log, AI provider, client/cache, email hoặc export vẫn tồn tại. Kế hoạch incident cần map xử lý downstream.

## 32. Vận hành sau phát hành và continuous review

Privacy review phải tiếp tục khi dữ liệu và hệ thống thay đổi theo thời gian:

- Data catalog drift: bảng hoặc field mới xuất hiện.
- API response drift: endpoint bắt đầu trả property chưa duyệt.
- Access drift: role/group/guest quyền rộng hơn.
- Vendor/config drift: SDK bật thêm telemetry, APM thu body.
- Purpose drift: team dùng lại dữ liệu cho tính năng khác.
- Retention drift: archive, snapshot hoặc logs giữ lâu hơn policy.
- Data volume drift: bản ghi tăng khiến nguy cơ tích lũy cao.
- Model/retrieval drift: tài liệu mới được index mà ACL chưa cập nhật.
- Rights/deletion failures: xóa ở source nhưng còn index/backup/export.

### 32.1. Review định kỳ theo rủi ro

Không cần mọi asset đều review cùng một chu kỳ. Dữ liệu mức cao, nhiều người nhận, bên ngoài, mô hình AI hoặc quyền bulk có thể cần review thường xuyên hơn theo chính sách. Điều quan trọng là **có trigger và owner**, không chỉ ghi một ngày trên tài liệu.

### 32.2. Đóng vòng phản hồi sự cố

Khi phát hiện raw customer data trong log, không chỉ xóa log một lần. Cần sửa logging architecture, update privacy requirements, test, audit các nơi nhận và điều chỉnh checklist/gate để ngăn tái diễn.

## 33. Case study: Thêm tính năng AI tóm tắt ticket giao hàng

Một nền tảng bán hàng đã có hệ thống hỗ trợ khách, nay muốn tóm tắt ticket bằng mô hình AI. Ticket có thể chứa mã đơn, tên, điện thoại, địa chỉ, ghi chú tự do, ảnh và lịch sử email.

### 33.1. Đề xuất ban đầu chưa qua review

Nhóm phát triển muốn gửi **toàn bộ ticket, mọi attachment và dữ liệu CRM liên quan** tới provider để model tạo tóm tắt. Đồng thời bật logging toàn bộ prompt/response nhằm debug hallucinations.

Vấn đề:

- Chưa chứng minh cần toàn bộ CRM hoặc ảnh.
- Free text có thể chứa bí mật và dữ liệu ngoài schema.
- Provider/telemetry là ranh giới chia sẻ mới.
- Quyền người mở ticket có thể khác quyền tài liệu CRM.
- Prompt log tạo bản sao lâu dài.
- Chưa định nghĩa retention, xóa và xử lý lỗi.
- Output AI có thể suy luận sai dữ liệu nhạy cảm.

### 33.2. Privacy review ở discovery

Product owner xác định mục tiêu: **tóm tắt tình trạng và bước xử lý tiếp theo cho agent đang được giao ticket**. Các trường cần kiểm tra:

- Ticket ID, loại yêu cầu, trạng thái, những mốc thời gian.
- Nội dung hội thoại cần thiết đã được lọc.
- Order status và lỗi liên quan.
- Không tự cần full payment details hoặc mọi đơn trong lịch sử.

### 33.3. Architecture thay đổi sau review

~~~mermaid
flowchart LR
    A["Assigned agent"] --> B["Support API: record/purpose check"]
    B --> C["Minimum ticket fields + scoped order status"]
    C --> D["Sensitive text review / redaction"]
    D --> E["Approved model adapter"]
    E --> F["Summary + validation"]
    F --> G["Agent sees approved summary"]
    B --> H["Audit: metadata only"]
    E --> I["Provider controls / approved retention"]
    C --> J["Source ticket retains separate label"]
~~~

Sơ đồ minh họa: adapter chỉ gửi trường cần thiết, không tự động dùng provider bên ngoài nếu chưa có điều kiện xử lý đã được phê duyệt.

### 33.4. Các quyết định chính

| Quyết định | Kết quả privacy mong đợi |
|---|---|
| Chỉ ticket đang được giao | Không tóm tắt hồ sơ của người khác |
| Chỉ phần hội thoại liên quan | Không lấy toàn lịch sử không cần |
| Loại token/payment secrets | Không tạo bản sao bí mật trong prompt |
| ACL trước lấy tài liệu | Không đưa dữ liệu trái quyền vào context |
| Prompt logging tối thiểu | Không gửi raw ticket vào APM |
| Provider review | Xác minh nơi xử lý, retention, quyền và hợp đồng |
| Output validation | Không tiết lộ hoặc bịa thông tin nhạy cảm |
| Retention riêng | Summary/cache/model logs có chính sách vòng đời |
| Human review | Agent xác minh tóm tắt trước thao tác rủi ro |
| Deletion propagation | Xem cách xử lý summary, cache, index khi nguồn xóa |

### 33.5. Acceptance criteria minh họa

- Agent không được giao ticket không lấy được nội dung hoặc summary.
- Tool/model không truy xuất ngoài tenant/scope của agent.
- Prompt payload không chứa payment_secret, raw token hoặc attachment không được duyệt.
- APM/log không có prompt/response raw không cần thiết.
- Model output không được tự động cập nhật trạng thái tài chính hoặc quyết định nhạy cảm.
- UI chỉ trả summary đã qua kiểm tra/giới hạn, với trace reference phù hợp.
- Khi ticket hết hiệu lực, quyền, cache và derived copies được xử lý theo policy.
- Bằng chứng test với dữ liệu synthetic được lưu cùng review record.

### 33.6. Nếu model đổi provider

Đó là trigger review mới vì recipient, terms, logs, location hoặc retention có thể khác. Approval cho provider A không mặc nhiên hợp lệ với provider B, kể cả API của hai model giống nhau.

## 34. Bộ kiểm thử cho privacy review trong SDLC

| Kịch bản | Kỳ vọng |
|---|---|
| Feature thêm phone mà không cập nhật inventory | Gate yêu cầu review |
| API serializer tự thêm field mới | Contract/security test phát hiện |
| Người dùng tenant A đọc tenant B | Deny tại record authorization |
| Client gửi purpose=security_review giả | Backend không tự cấp quyền |
| Support không được giao ticket | Không nhận summary, kể cả masked |
| Logging bật DEBUG | Không tự ghi body, token và raw prompts |
| APM auto-capture nhận request có sentinel | Test phát hiện và chặn ngoài policy |
| Biến đổi báo cáo có nhóm một người | Không tự đánh dấu Public |
| Provider AI thay đổi | Trigger review về recipient/terms/retention |
| SDK analytics thu thêm identifier | Phát hiện data flow mới |
| File anonymous link cho dữ liệu Confidential | Policy deny/review |
| Guest vào group tài liệu nhạy cảm | Effective access review |
| Bulk export của user chỉ có VIEW | Bị từ chối nếu thiếu entitlement |
| GraphQL nested property mới | Field authorization bắt buộc |
| Search filter trên field bị ẩn | Không suy thông tin trái quyền |
| Source label nâng mức | Downstream sharing/reports được rà soát |
| Test dùng production snapshot | Không tự hạ nhãn; cần quyết định riêng |
| Log chứa số thật ở đường lỗi | Fail test và đánh giá bản sao |
| Cache dùng chung raw response | Không phát raw cho role thấp |
| Delete request xử lý source nhưng không index | Test báo chưa hoàn tất |
| Restore backup cũ | Tái áp deletion/retention trước sử dụng |
| Project đóng nhưng link còn hiệu lực | Review/revoke quyền và bản sao |
| Policy service timeout | Không fail-open trả raw |
| Review approval cũ cho schema mới | Không được coi là quyết định hợp lệ |
| User-facing notice chưa đánh giá | Gate yêu cầu reviewer thích hợp |
| Điều kiện review bắt buộc chưa giải quyết | Không tự đóng bằng flag CI |
| Emergency fix bật raw debug | Hạn scope/expiry, audit và hậu kiểm |
| Toàn bộ privacy tests pass nhưng provider chưa được duyệt | Không tự tuyên bố release đủ điều kiện |
| Decommission bỏ quên DLQ/CI artifact | Data inventory và deletion plan phát hiện |

### 34.1. Kiểm thử thay đổi ít dòng nhưng nhiều dữ liệu

Các bài test đặc biệt cần bắt thao tác thêm SDK capture, SELECT *, thay data exporter, bật session replay hoặc cho phép anonymous link. Rủi ro phụ thuộc **data flow thực tế**, không phải mức độ phức tạp của code.

### 34.2. Kiểm thử bằng ma trận persona

Test cùng API với support agent có ticket, support agent không có ticket, delivery operator, analyst, admin và guest; kết quả phải vừa giới hạn dữ liệu trái quyền vừa hỗ trợ nhiệm vụ hợp lệ.

### 34.3. Không dùng thông tin khách thật trong evidence

Tạo hồ sơ synthetic có trường nhạy cảm giả, test cả đường thành công/lỗi, export/trace/backup. Evidence chỉ nên lưu test references và kết quả; không nhân bản dữ liệu thật để chứng minh privacy.

## 35. Chỉ số và báo cáo hiệu quả privacy review

| Chỉ số | Dùng để kiểm tra |
|---|---|
| % feature có data purpose và owner | Phạm vi quản trị |
| % material changes được triage trước build | Chất lượng shift-left |
| % review có data flow/lineage | Khả năng xác định bản sao |
| % API dùng field allowlist | Phòng overfetch |
| Số field mới chưa phân loại | Schema/classification drift |
| Số lỗi cross-tenant/role được tìm trong test | Chất lượng kiểm soát quyền |
| Số lần raw PII/secret lọt vào log/APM | Hiệu quả minimization |
| Số provider/SDK chưa có review | Điểm mù bên nhận |
| % dataset test dùng synthetic | Giảm rủi ro nonproduction |
| % deletion workflows có downstream validation | Khả năng thực thi xóa |
| Số share links/permissions quá hạn | Access creep |
| Số exception còn mở và quá hạn | Quản lý rủi ro |
| Thời gian xử lý privacy findings | Năng lực khắc phục |
| Số thay đổi có stale review approval | Chất lượng versioning |
| % incidents tạo regression test | Vòng phản hồi cải tiến |

Một chương trình có **rất nhiều hồ sơ review nhưng không phát hiện rò dữ liệu hoặc không thay đổi thiết kế** chưa chắc hiệu quả. Nên đánh giá kết quả: giảm dữ liệu không cần, quyền đúng scope, retention/xóa hoạt động, và kiểm chứng tại sink.

## 36. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Privacy review chỉ trước release | Đã xây sai data flow, sửa tốn kém | Review từ discovery và architecture |
| Cho rằng HTTPS nghĩa là riêng tư | Bỏ qua purpose/volume/recipient | Review toàn bộ processing activity |
| Mục đích “analytics” quá rộng | Dùng lại dữ liệu tùy ý | Purpose statement cụ thể |
| Gắn label rồi không thực thi | API/log vẫn lộ raw | PEP, field allowlist và tests |
| UI masking nhưng API trả raw | Client đã có dữ liệu | Server-side projection |
| Nội bộ là tất cả nhân viên | Quyền truy cập quá rộng | Need-to-know/record scope |
| Copy production vào QA | Nhân bản dữ liệu thật ra môi trường rộng | Synthetic hoặc biến đổi được review |
| Thêm SDK không đánh giá data flow | Telemetry ngoài dự kiến | Vendor/config change trigger |
| Dùng dữ liệu nguồn cho AI theo mặc định | Purpose và recipient mới | ACL/minimization/provider review |
| RAG chỉ lọc câu trả lời | Context đã chứa tài liệu trái quyền | ACL trước retrieval/model |
| Dùng hash và coi vô danh | Vẫn linkable/reidentifiable | Đánh giá output và threat model |
| Kết quả aggregate tự gắn Public | Suy ngược nhóm nhỏ | Inference review |
| Log full request để debug | Sao PII/secret ra APM/SIEM | Structured safe events |
| Tắt log nhưng quên bản cũ | Archive/ticket còn payload | Inventory và incident process |
| Test pass đồng nghĩa legal approval | Nghĩa vụ ngoài code chưa được đánh giá | Reviewer có thẩm quyền |
| Approved không kiểm tra deployed | Cấu hình thực tế có thể sai | Verify effective state |
| Consent checkbox thay mọi quyết định | Không xác định điều kiện đúng scope | Legal/purpose assessment |
| Retention theo label cố định | Giữ quá lâu hoặc xóa sai nghĩa vụ | Lifecycle policy riêng |
| Xóa UI xem là xóa dữ liệu | Raw/backup/index còn tồn | Deletion end-to-end |
| PR nhỏ không cần review | Một flag có thể mở raw logging | Data-flow-based triage |
| Default allow unknown field | Schema mới bị xuất | Deny unlisted fields |
| Chỉ test happy path | Rò ở exception, DLQ, retries | Negative/failure-path tests |
| Có policy YAML nhưng không kiểm tra sink | Enforcement không chắc hoạt động | E2E tests và monitoring |
| Approval không gắn version | Stale review cho API mới | Review ID + schema/policy version |
| Không review lúc decommission | Dữ liệu và quyền bị bỏ quên | Retirement/deletion checklist |

## 37. Bài tập tình huống

### Tình huống A — Form đăng ký có trường dư

Product muốn thu ngày sinh, nghề nghiệp và địa chỉ đầy đủ chỉ để gửi cập nhật đơn hàng qua email.

**Câu hỏi:** Privacy review cần yêu cầu gì?

**Gợi ý:** Làm rõ purpose cho từng trường; loại trường không cần, cân nhắc dữ liệu tối thiểu cho thông báo, đánh giá các mục đích khác nếu có và chỉnh API/schema/retention.

### Tình huống B — Ẩn dữ liệu ở giao diện

Support UI hiển thị ******4567 nhưng network response có phone bản rõ, payment reference và địa chỉ.

**Câu hỏi:** Qua security scan chưa phát hiện thì privacy review có đạt không?

**Gợi ý:** Không. Kiểm tra dữ liệu thực ở response, field allowlist, row scope và log; yêu cầu sửa server-side output.

### Tình huống C — AI tóm tắt ticket

Team muốn gửi mọi ticket và CRM history sang provider AI để tạo tóm tắt.

**Câu hỏi:** Cần đánh giá những ranh giới nào?

**Gợi ý:** Purpose, need-to-know, ACL trước retrieval, free text/attachments, provider terms, retention, prompt log, output và deletion; dùng dữ liệu tối thiểu.

### Tình huống D — Bật APM capture ở production

Một cấu hình duy nhất bật capture full request body để debug. Nó không đổi database schema.

**Câu hỏi:** Có nên kích hoạt privacy review không?

**Gợi ý:** Có. Đây là thay đổi data flow, receiver và bản sao; có thể chứa bí mật/PII trong telemetry, phải đánh giá và kiểm soát tại nguồn.

### Tình huống E — Dùng warehouse cho marketing

Bảng order ban đầu dùng giao hàng/đối soát, nay được đề xuất dùng để nhắm quảng cáo.

**Câu hỏi:** Có thể dùng ngay vì đã có dữ liệu không?

**Gợi ý:** Không tự suy ra. Cần review purpose mới, điều kiện pháp lý, minh bạch, quyền, field necessity, recipients, data retention và kết quả mong muốn.

### Tình huống F — Data lake raw lâu dài

Data engineer muốn giữ mọi event raw vô thời hạn vì “sau này có thể hữu ích”.

**Câu hỏi:** Những phần nào của privacy review chưa đạt?

**Gợi ý:** Purpose/necessity, hạn lưu, quyền, data types, bản sao, cleanup, downstream sharing và legal assessment. Tách dữ liệu cần giữ hợp lệ khỏi tập analytics tối thiểu.

### Tình huống G — Report không có tên

Một báo cáo theo phút và khu vực chỉ có một khách trong một nhóm. Product muốn công bố vì đã bỏ tên.

**Câu hỏi:** Có phải output đã vô danh?

**Gợi ý:** Chưa. Đánh giá khả năng liên kết, nhóm nhỏ, truy vấn lặp, người nhận, nhãn output và quyết định công bố.

### Tình huống H — Xóa source nhưng restore lại

Yêu cầu xóa dữ liệu đã được xử lý trong database. Một tháng sau restore backup cũ làm dữ liệu xuất hiện lại.

**Câu hỏi:** Privacy review thiếu kiểm soát gì?

**Gợi ý:** Deletion state, backup lifecycle và tái áp xóa sau restore trước khi đưa dữ liệu vào sử dụng; cần evidence và owner.

### Tình huống I — Review approval không gắn version

API v2 được phê duyệt. V3 thêm trường thông tin nhạy cảm nhưng pipeline thấy “privacy_review=approved”.

**Câu hỏi:** Lỗi quản trị là gì?

**Gợi ý:** Stale approval. Gắn decision với schema/data flow/policy/provider version, trigger review khi khác biệt và không cho flag PR tự cấp approval.

### Tình huống J — Internal link chứa dữ liệu nhạy cảm

Một file Confidential được chia bằng link organization-wide tới nhóm nhỏ; trong workspace có contractors và guests.

**Câu hỏi:** Có đủ minimization về người nhận không?

**Gợi ý:** Không. Kiểm tra actual ACL/group expansion, dùng named recipients hoặc nhóm được duyệt, giới hạn download/expiry và bản sao.

### Tình huống K — Test bằng bản sao production

Đội QA dùng raw production data để kiểm thử tính năng mới, CI giữ screenshot và video trong 90 ngày.

**Câu hỏi:** Cần thay đổi gì?

**Gợi ý:** Ưu tiên synthetic, nếu ngoại lệ phải duyệt purpose/scope, biến đổi và kiểm tra ảnh/video/artifacts, phân quyền, TTL, backup và xóa.

### Tình huống L — Security và privacy có kết luận khác nhau

Security reviewer khẳng định hệ thống an toàn vì TLS, encryption và RBAC. Privacy reviewer phát hiện ứng dụng thu GPS chính xác liên tục dù chỉ cần một điểm giao hàng.

**Câu hỏi:** Có mâu thuẫn không?

**Gợi ý:** Không; security controls có thể tốt nhưng dữ liệu vẫn bị thu quá mục đích. Cần giảm frequency/granularity, thời hạn và downstream, đồng thời giữ các kiểm soát bảo mật.

## 38. Checklist privacy review trong SDLC

### 38.1. Discovery và requirements

- [ ] Có feature/processing purpose rõ, owner và tiêu chí thành công.
- [ ] Đã xác định trường cần thiết và lý do cần từng trường.
- [ ] Có review trigger theo loại dữ liệu, purpose, recipients, SDK, AI, retention.
- [ ] Xác định điều kiện pháp lý/hợp đồng cần kiểm tra bởi người có thẩm quyền.
- [ ] Có requirement về minh bạch và các quyền liên quan dữ liệu khi áp dụng.
- [ ] Có scope người dùng, tenant, role, hành động và volume dự kiến.

### 38.2. Architecture và data map

- [ ] Có sơ đồ nguồn, sink, trust boundary, log, backup, test và đối tác.
- [ ] Data inventory chứa category, label, C/I/A, owner và lineage.
- [ ] Có field/row filtering trước ranh giới truyền/chia sẻ.
- [ ] Có privacy default: deny unknown, private sharing, allowlisted fields.
- [ ] Đã phân tích linkability, nhóm nhỏ và suy luận từ dữ liệu kết hợp.
- [ ] Có threat/privacy risk assessment với owner và biện pháp giảm.
- [ ] Đã đánh giá các đường lỗi, retry, DLQ, crash report và SDK tự động.

### 38.3. Implementation và test

- [ ] API dùng DTO/profile, không serialize raw entity ra client.
- [ ] Record/tenant/assignment authorization chạy ở server.
- [ ] READ, UPDATE, SEARCH, EXPORT và UNMASK có quyền riêng khi cần.
- [ ] Masking/omission thực thi trước serialization và chia sẻ.
- [ ] Không log raw tokens, PII, request body hoặc prompt ngoài policy.
- [ ] Test/dev ưu tiên synthetic hoặc bản biến đổi có kiểm chứng.
- [ ] Có security/privacy tests với persona và sentinel giả.
- [ ] Có kiểm tra field mới, config/SDK mới và các failure paths.
- [ ] Có kiểm tra search, BI, export và AI retrieval theo ACL.
- [ ] Có bằng chứng file/output đã xử lý thực chất khi redaction.

### 38.4. Release và vận hành

- [ ] Review approval gắn đúng feature/schema/data-flow version.
- [ ] Release blockers đã được khắc phục và kiểm chứng.
- [ ] Nhà cung cấp/đối tác và phạm vi dữ liệu chia sẻ đã được đánh giá.
- [ ] Retention, deletion, legal hold và backup/restore có quy trình/owner riêng.
- [ ] Có monitoring policy drift, raw data telemetry và permission changes.
- [ ] Có audit metadata, kiểm soát bằng chứng và quyền truy cập reviewer.
- [ ] Có JIT/exception workflow và expiry, không bypass vô thời hạn.
- [ ] Có kế hoạch ứng phó khi raw data đã đi tới downstream.
- [ ] Có trigger review lại khi purpose, recipient, schema hoặc model đổi.
- [ ] Có kế hoạch decommission, xóa/quay vòng dữ liệu và thu hồi quyền.

---

**Điểm cần ghi nhớ:** **Privacy review trong SDLC** là một **chuỗi quyết định có chứng cứ**, diễn ra từ lúc xác định yêu cầu tới thiết kế, mã nguồn, kiểm thử, phát hành, vận hành, thay đổi và ngừng sử dụng. Mỗi quyết định phải trả lời **vì sao cần dữ liệu, dữ liệu nào, ai được xử lý, ở đâu, trong bao lâu và bằng biện pháp nào**. Thực hiện **data minimization trước khi thu/di chuyển**, bảo vệ bằng classification, authorization, masking, logs và lifecycle controls, rồi kiểm chứng ở API, AI, file, cache, backup và downstream. **Review được phê duyệt không đồng nghĩa deployment đã đúng, và security tests pass không đồng nghĩa đã đáp ứng mọi nghĩa vụ về quyền riêng tư**.
