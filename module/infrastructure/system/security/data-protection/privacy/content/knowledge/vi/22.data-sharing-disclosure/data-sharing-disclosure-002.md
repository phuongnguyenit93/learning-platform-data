# Xác định người nhận và mục đích nhận

> **Chương:** Chia sẻ và tiết lộ dữ liệu  
> **Phạm vi:** Xác định đúng những cá nhân, nhóm, hệ thống và tổ chức có thể nhận hoặc tiếp cận dữ liệu cá nhân; mô tả chính xác **họ nhận những dữ liệu nào, vì mục đích gì, trong vai trò gì, được dùng tiếp đến đâu và khi nào phải dừng**. Bài học kết nối quản trị chia sẻ với Privacy by Design/Default, giới hạn mục đích, tối thiểu hóa, minh bạch, quyền chủ thể, lưu giữ, xóa và đánh giá tác động privacy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bên gửi (disclosing party)**, **người/bên nhận (recipient)**, **nhóm bên nhận**, bên được phép truy cập nội bộ, **bên xử lý theo chỉ dẫn**, bên quyết định mục đích độc lập và bên xử lý tiếp, theo đúng bối cảnh và luật áp dụng.
2. Lập **bản đồ bên nhận thực tế**, bao gồm API, SDK, SaaS, dịch vụ đám mây, nhà thầu phụ, nhân viên được cấp quyền, đối tác phân tích và việc công khai trên Internet.
3. Trả lời đầy đủ cho mỗi luồng chia sẻ: **ai nhận, từ ai, dữ liệu nào, của ai, để làm gì, trên cơ sở/điều kiện nào, dùng tiếp thế nào, giữ bao lâu và thực hiện quyền ra sao**.
4. Phân biệt **mục đích bên gửi** với **mục đích thực tế bên nhận**, phát hiện trường hợp bên nhận dùng dữ liệu cho mục đích riêng ngoài phạm vi ban đầu.
5. Áp dụng **data minimization** theo từng recipient và use case: trường, bản ghi, thời điểm, tần suất và thời hạn.
6. Thiết kế hồ sơ **recipient register, data-flow map, sharing agreement, field-level data contract** và cơ chế phê duyệt/thay đổi.
7. Giải thích mối quan hệ giữa **privacy notice, lựa chọn/consent khi cần, vai trò pháp lý, đánh giá rủi ro, chuyển dữ liệu và quyền của chủ thể**.
8. Xây dựng kiểm soát minh họa bằng YAML, PostgreSQL, Java 17/Spring Boot, DTO, recipient allowlist và test cho các thay đổi payload.
9. Nhận biết và xử lý **onward transfer**, nhà thầu phụ, vendor drift, SDK rò dữ liệu, gửi nhầm, công khai nhầm và việc xóa dữ liệu ở bên nhận.
10. Lập kế hoạch kiểm chứng bằng bằng chứng kỹ thuật **dữ liệu đã đi đúng nơi, đúng mục đích và đúng giới hạn**, không chỉ dựa vào hợp đồng hoặc checkbox.

## 1. Tình huống mở đầu: “Dữ liệu này được gửi cho ai?”

Một nền tảng học tập có hồ sơ học viên, email, tiến độ, kết quả bài kiểm tra và log đăng nhập. Sản phẩm sử dụng:

- Nhà cung cấp email để gửi mã xác nhận và thông báo dịch vụ.
- Nền tảng analytics để đo tỷ lệ hoàn thành bài học.
- Hạ tầng cloud để lưu database, backup và vận hành.
- Đội hỗ trợ để giải quyết yêu cầu.
- SDK đo tương tác trên website.
- Một đối tác AI đề nghị nhận toàn bộ lịch sử học để “cải thiện gợi ý”.

Khi được hỏi “Ai nhận dữ liệu học viên?”, nhóm dự án trả lời: “Chỉ có nhà cung cấp email”. Nhưng trên thực tế SDK có thể đã gửi các sự kiện chứa ID người học, nền tảng analytics nhận dữ liệu chi tiết, nhà cung cấp hỗ trợ có quyền truy cập theo phiên, và dịch vụ backup cũng xử lý bản sao.

Đây là **khoảng trống bản đồ dữ liệu**. Kể cả khi từng bên có hợp đồng, câu trả lời không chính xác khiến tổ chức khó giải trình về mục đích, thông báo, giới hạn người nhận, lưu giữ và quyền của người học.

**Nguyên tắc trọng tâm:**

> Không hỏi duy nhất “có chia sẻ dữ liệu không?”. Hãy hỏi **“những bên nào có thể nhận hoặc tiếp cận dữ liệu nào, tại thời điểm nào, vì mục đích nào, trong vai trò nào, và những gì thực tế đã xảy ra?”**

### 1.1. “Nhận” không chỉ là file CSV được gửi bằng email

Một bên có thể tiếp cận dữ liệu qua:

- API backend-to-backend.
- SDK trực tiếp từ trình duyệt hoặc điện thoại.
- Tài khoản truy cập vào hệ thống SaaS hoặc database.
- Event bus, webhook, queue, ETL và connector.
- Kho file, bucket, URL chia sẻ hoặc báo cáo có liên kết công khai.
- Phiên hỗ trợ kỹ thuật từ xa hoặc màn hình chia sẻ.
- Backup, hệ thống monitoring, tracing và log.
- Công cụ AI nhận prompt, file, embedding hoặc training dataset.
- Bên xử lý tiếp do nhà cung cấp đầu tiên thuê.

Vì vậy **recipient inventory phải dựa trên data flow**, không chỉ danh sách “các công ty mà bộ phận mua hàng nhớ tới”.

## 2. Định nghĩa: disclosure, sharing, access và recipient

**Tiết lộ dữ liệu (disclosure)** trong bài học là hành động làm cho dữ liệu cá nhân được cung cấp, nhìn thấy hoặc tiếp cận bởi người/bên ngoài phạm vi sử dụng đang xét. **Chia sẻ dữ liệu (data sharing)** thường nhấn mạnh việc trao đổi hoặc cho tiếp cận trong một quan hệ hợp tác hoặc quy trình cụ thể.

Một **người/bên nhận (recipient)** trong quản trị kỹ thuật là người, hệ thống hoặc tổ chức thực tế nhận dữ liệu, được truy cập hoặc có thể sử dụng dữ liệu trong một luồng xác định.

**Cảnh báo thuật ngữ pháp lý:** Các luật có thể định nghĩa “recipient”, “third party”, “controller”, “processor”, “bên nhận” hay “chuyển giao” khác nhau. Ví dụ trong khung GDPR, `recipient` có định nghĩa riêng, không đồng nghĩa đơn giản với “third party” và không có nghĩa mọi nhân viên được ủy quyền đều là một bên thứ ba riêng về pháp lý. Bài học dùng **bản đồ recipient vận hành** để không bỏ sót luồng thực tế; khi lập hồ sơ pháp lý phải dùng **định nghĩa của pháp luật áp dụng**, không đổi nhãn kỹ thuật thành kết luận pháp lý.

### 2.1. Người nhận có thể được biết theo nhiều mức

| Mức | Ví dụ | Vì sao vẫn cần ghi? |
| --- | --- | --- |
| Tổ chức nhận trực tiếp | Công ty gửi email giao dịch | Xác định vai trò, hợp đồng và mục đích |
| Nhóm người nội bộ | Support được phân công ticket | Giới hạn quyền theo nhiệm vụ và dữ liệu |
| Hệ thống nội bộ | Reporting Worker nhận event | Kiểm soát purpose và trường khi xử lý tiếp |
| Nhà cung cấp hạ tầng | Cloud storage/backup | Xem vai trò, khả năng truy cập, vùng xử lý, subprocessor |
| Nhà thầu phụ | Provider phụ trách phân phối email cho vendor | Kiểm soát onward processing/chia sẻ tiếp |
| SDK hoặc API đích | Analytics endpoint của đối tác | Có thể nhận dữ liệu trước backend |
| Đối tượng công khai | Bất kỳ ai truy cập URL công khai | Rủi ro khác hẳn danh sách người nhận xác định |
| Bên nhận không chủ ý | Người nhận nhầm email/file | Có thể là sự cố phải xử lý, không phải luồng được phép |

**Không nên gọi mọi thứ là “bên thứ ba”** vì có thể che mất khác biệt giữa thành viên cùng tổ chức, pháp nhân khác, processor và controller độc lập.

### 2.2. Cần phân biệt quyền truy cập tiềm năng và tiếp nhận thực tế

Một nhà cung cấp cloud có thể có khả năng vận hành hạ tầng nhưng không mặc nhiên được phép tự đọc hoặc dùng nội dung khách hàng cho mục đích riêng. Việc kiểm kê cần phân biệt:

- Dữ liệu được **lưu hoặc xử lý** trên hệ thống do bên đó cung cấp.
- Bên đó có **quyền kỹ thuật tiềm năng** tới plaintext hay chỉ xử lý dữ liệu đã mã hóa?
- Quyền truy cập được **giới hạn trong hợp đồng/quy trình**, có ghi log và giám sát không?
- Dữ liệu có **thực sự được truy cập hoặc chuyển** qua một sự kiện cụ thể không?

Không dùng “chạy trên cloud” để khẳng định vendor đã đọc mọi bản ghi; cũng không dùng “đã mã hóa” để bỏ qua phân tích luồng, vai trò và nghĩa vụ.

## 3. Người nhận khác mục đích nhận

Đây là nội dung trung tâm của bài học.

**Người nhận** trả lời: “Ai được trao quyền tiếp cận hoặc nhận dữ liệu?”

**Mục đích nhận** trả lời: “Bên đó nhận dữ liệu **để thực hiện hoạt động cụ thể nào**, phục vụ ai và kết quả nào?”

Hai câu hỏi phải được liên kết cho **từng luồng**, không chỉ ghi một tên vendor và một mục đích chung “dịch vụ”.

### 3.1. Ví dụ: cùng email, nhiều người nhận

| Người nhận | Mục đích nhận được xem xét | Có thể cần | Không tự được phép |
| --- | --- | --- | --- |
| Ticket Email Provider | Gửi vé đúng đăng ký | Email đích, mã vé, thông tin sự kiện | Dùng email cho quảng cáo riêng |
| SMS Provider | Gửi nhắc lịch khi tính năng/điều kiện phù hợp | Số nhận SMS, thông điệp, lịch gửi | Nhận toàn bộ lịch sử học tập |
| Support Agent | Giải quyết ticket được giao | Trạng thái và dữ liệu liên quan lỗi | Tra cứu mọi hồ sơ vì tò mò |
| Reporting Service | Thống kê tỷ lệ hoàn thành | Mã khóa, ngày, số lượng | Lấy email nếu chỉ cần aggregate |
| AI Recommendation Vendor | Chưa xác định đủ điều kiện | Chỉ sau review; cân nhắc dữ liệu ít định danh | Tự huấn luyện bằng full profile vì “có API” |
| Bên nhận công khai | Hiển thị bảng xếp hạng được người dùng chọn trong điều kiện phù hợp | Tên hiển thị tối thiểu nếu có cơ sở | Tự công khai email/điểm của mọi học viên |

Nếu vendor email cần email để giao vé, điều đó **không trao cho vendor mục đích marketing riêng**. Nếu tổ chức muốn đối tác dùng dữ liệu cho mục đích độc lập, cần đánh giá **vai trò, căn cứ, thông báo, quyền, hợp đồng và những giới hạn** của hoạt động đó.

### 3.2. Purpose của bên gửi và bên nhận phải khớp hoặc được đánh giá riêng

Mục đích của bên gửi có thể là `deliver_registered_ticket`. Bên gửi thuê vendor để **thực hiện thay mình** một phần quy trình. Nhưng nếu vendor còn dùng email để tạo hồ sơ quảng cáo cho chính họ thì đã xuất hiện **mục đích khác**.

Bản ghi cần làm rõ:

- `sender_purpose`: vì sao tổ chức chuyển dữ liệu.
- `recipient_processing_purpose`: bên nhận được phép xử lý để thực hiện điều gì.
- `recipient_independent_purpose`: bên nhận có định dùng cho chính mình không, và điều kiện nào áp dụng.
- `onward_recipients`: bên nhận có dùng nhà thầu phụ hoặc chuyển tiếp không.

**Không tự giả định hai mục đích giống nhau vì cả hai bên nói “cải thiện chất lượng dịch vụ”.**

## 4. Phân biệt vai trò pháp lý: controller, processor và bên nhận khác

Tên gọi thương mại “vendor”, “partner”, “affiliate” hoặc “platform” **không quyết định vai trò pháp lý**.

Trong các khung như GDPR:

- **Controller** quyết định mục đích và những phương tiện xử lý theo định nghĩa áp dụng.
- **Processor** xử lý dữ liệu thay mặt controller trong phạm vi quan hệ và chỉ dẫn.
- **Joint controllers** có thể tồn tại khi các bên cùng quyết định những yếu tố liên quan theo luật.
- **Subprocessor** là bên xử lý tiếp được một processor sử dụng trong phạm vi cho phép.
- Một bên có thể giữ **vai trò khác nhau ở các hoạt động khác nhau**.

**Tại Việt Nam và các khu vực khác**, tên gọi, định nghĩa và nghĩa vụ pháp lý có thể khác và thay đổi theo thời điểm. Phải xác định luật đang áp dụng cho **hoạt động, tổ chức, loại dữ liệu, nhóm chủ thể và địa bàn**; không áp dụng cơ học mọi yêu cầu GDPR vào hệ thống Việt Nam.

### 4.1. Bảng tránh suy luận sai

| Tình huống | Điều không nên kết luận vội |
| --- | --- |
| Công ty thuê nhà cung cấp gửi email | “Vendor” không tự chứng minh là processor trong mọi mục đích |
| Hai công ty cùng phát triển sản phẩm dùng chung dữ liệu | Có hai công ty không tự kết luận joint controllership |
| Một tập đoàn có nhiều công ty con | Cùng thương hiệu không tự cho phép chuyển dữ liệu giữa các pháp nhân |
| Nhân viên Support truy cập hồ sơ | Quyền nội bộ không biến nhân viên thành controller riêng theo tên gọi |
| Cloud vendor lưu bản mã hóa | Không mặc định vendor có quyền sử dụng plaintext cho mục đích riêng |
| Đối tác tuyên bố “ẩn danh” | Không tự chứng minh dữ liệu đã hết khả năng liên kết với cá nhân |
| DPO được nhận báo cáo privacy | DPO không tự trở thành người quyết định mọi mục đích xử lý |

### 4.2. Vì sao phân loại đúng quan trọng?

Vai trò thực tế ảnh hưởng đến yêu cầu về **chỉ dẫn xử lý, hợp đồng, minh bạch, quyền, trách nhiệm, sử dụng tiếp và chuyển dữ liệu**. Nhưng không được dùng một bảng phân loại để thay thế review pháp lý và kỹ thuật.

Một processor có thể cần quyền thực hiện thao tác để cung cấp dịch vụ; quyền đó không có nghĩa được xây sản phẩm quảng cáo riêng từ dữ liệu. Một bên quyết định mục đích độc lập cần được đánh giá như hoạt động riêng, không chỉ thêm tên vào danh sách processor.

## 5. Mô hình chín câu hỏi để xác định một recipient

Trước mỗi chia sẻ, hãy đặt:

1. **Ai nhận?** Tên pháp nhân, dịch vụ/endpoint, nhóm người và subprocessor thực tế.
2. **Từ ai?** Tổ chức, hệ thống, data owner và processing activity nguồn.
3. **Dữ liệu nào?** Field, độ chi tiết, loại dữ liệu suy luận, bản ghi, tần suất, tập chủ thể.
4. **Để làm gì?** Mục đích bên gửi và **mục đích bên nhận**, các sản phẩm đầu ra.
5. **Theo điều kiện nào?** Căn cứ/điều kiện pháp lý, contract, notice, choice/consent khi cần.
6. **Trong vai trò nào?** Phân loại pháp lý và thẩm quyền theo thực tế xử lý.
7. **Ở đâu?** Quốc gia, vùng lưu, quyền truy cập từ xa, nơi nhà thầu phụ hoạt động.
8. **Bao lâu và chia sẻ tiếp ra sao?** Retention, deletion/return, onward transfer, backup.
9. **Bằng chứng nào?** Approval, data contract, phiên bản, test outbound, ACK xử lý quyền và audit.

Không nhất thiết lặp chín câu hỏi trong mọi request HTTP. Nên duy trì **recipient/processing register** và policy để các hệ thống tham chiếu. Nhưng việc phê duyệt một tên vendor chỉ có ý nghĩa trong **scope cụ thể**; vendor ấy có thể nhận các tập dữ liệu khác nhau cho nhiều mục đích độc lập.

## 6. Vẽ data flow để phát hiện recipient ẩn

```mermaid
flowchart TD
    STUDENT[Học viên] --> WEB[Web / Mobile]
    WEB --> API[Learning Backend]
    WEB -.-> SDK[Analytics SDK / Endpoint]
    API --> DB[(Profile + Progress DB)]
    API --> EMAIL[Transactional Email Vendor]
    API --> BUS[Event Bus / Queue]
    BUS --> REPORT[Internal Reporting]
    BUS --> AI{AI use case được duyệt?}
    AI -->|Chưa| STOP[Không xuất dữ liệu]
    AI -->|Đã đáp ứng điều kiện| MODEL[Approved Model Recipient]
    DB --> BACKUP[(Backup / Cloud Infrastructure)]
    EMAIL --> SUB[Email Subprocessor nếu có]
    API --> SUPPORT[Support Access theo ticket]
    DB --> RIGHTS[DSAR / Retention / Erasure]
    REG[Recipient + Purpose Register] -.-> API
    REG -.-> WEB
    REG -.-> EMAIL
    REG -.-> REPORT
    REG -.-> MODEL
    REG -.-> RIGHTS
```

Sơ đồ cho thấy dữ liệu có thể đi **thẳng từ client tới SDK**, không đi qua backend. Nếu nhóm chỉ đọc source controller có thể bỏ qua một recipient đang nhận `device_id`, URL, hashed email hoặc các event gắn với học viên.

### 6.1. Cách kiểm kê thực tế

- **Application:** endpoint gọi đi, webhook, file export, shared links, OAuth integrations.
- **Client:** SDK, cookies, pixel, mobile permissions và network requests.
- **Infrastructure:** cloud account, storage, backup, monitoring/APM, log collectors.
- **Data platform:** ETL, warehouse, notebook, BI, materialized views, data clean room.
- **Human access:** nhân viên/nhà thầu, ticket hỗ trợ, quyền quản trị và remote sessions.
- **Vendor relationship:** hợp đồng, subprocessor list, khu vực xử lý, onward transfer.
- **Identity/access:** service accounts, token scopes, ACL, links, public bucket permissions.

**Không đồng nhất inventory với việc đã được phép.** Mục đích kiểm kê đầu tiên là tìm ra **sự thật hệ thống**, kể cả luồng chưa được phê duyệt. Sau đó mới phân loại, chặn hoặc điều chỉnh.

## 7. Recipient register: mỗi bản ghi mô tả một hoạt động nhận cụ thể

Một danh sách như “Cloud A, Vendor B, Vendor C” là chưa đủ. Cần liên kết recipient với **hoạt động, mục đích, field và quyền**.

### 7.1. Metadata khuyến nghị

| Field | Câu hỏi được trả lời |
| --- | --- |
| `sharing_activity_id` | Mã ổn định của luồng chia sẻ |
| `sender_processing_activity_id` | Hoạt động xử lý nguồn |
| `sender_purpose_id` | Vì sao tổ chức cung cấp dữ liệu |
| `recipient_id` / legal entity | Bên nào trực tiếp nhận |
| `recipient_system` / endpoint | Dữ liệu đến hệ thống hoặc dịch vụ nào |
| `recipient_role_review_ref` | Phân loại vai trò pháp lý đã được rà soát |
| `recipient_purpose_id` | Bên nhận xử lý để làm gì |
| `independent_use_allowed` | Có mục đích độc lập đã được review không |
| `data_subject_groups` | Nhóm người có dữ liệu được chia sẻ |
| `field_allowlist` | Loại/trường dữ liệu chính xác |
| `record_scope` | Tenant, đơn hàng, lớp, ticket hoặc điều kiện lọc |
| `operation` | Gửi, truy cập đọc, đồng bộ, xuất, công khai |
| `lawful_condition_review_ref` | Tham chiếu điều kiện đã được xác minh |
| `notice_ref` / `choice_rule` | Minh bạch và lựa chọn nếu cần |
| `agreement_ref` | Thỏa thuận/hợp đồng/phụ lục được review |
| `onward_recipient_refs` | Bên xử lý tiếp và mục đích tương ứng |
| `processing_locations` | Vùng lưu/xử lý và quyền truy cập từ xa |
| `retention_policy_ref` | Thời gian/cách kết thúc sử dụng |
| `rights_workflow_ref` | Cơ chế sửa/xóa/hạn chế/đáp ứng quyền |
| `risk_review_ref` | Screening, PIA/DPIA khi liên quan |
| `owner`, `approver`, `status` | Trách nhiệm, hiệu lực và quyết định |
| `last_verified_at` / `review_trigger` | Đã đối soát thực tế khi nào |

**Bản ghi có `recipient_id` không chứng minh dữ liệu chưa đi sang recipient khác.** Registry cần được **đối soát** với network, data pipelines, logs, hợp đồng và cấu hình runtime.

### 7.2. Dùng recipient categories khi nào?

Với truyền thông cho người dùng, một số luật cho phép hoặc yêu cầu cung cấp **bên nhận hoặc nhóm bên nhận** tùy hoàn cảnh. Với quản trị nội bộ, nên biết **bên nhận cụ thể** đủ để tìm dữ liệu và thực hiện nghĩa vụ.

Ví dụ “nhà cung cấp hạ tầng” có thể hữu ích để giải thích nhóm dịch vụ, nhưng không đủ để xác định ai cần nhận yêu cầu xóa hay nơi dữ liệu được đặt. Phải xác minh cách thông báo và mức độ cụ thể theo luật áp dụng; **đừng dùng category mơ hồ để che giấu luồng có rủi ro cao**.

## 8. Case study: nền tảng học tập và năm người nhận

Giả sử hệ thống có `learner_id`, email, khóa học, tiến độ, điểm, log phiên và ghi chú hỗ trợ. Một bảng phân tích ban đầu:

| Recipient | Mục đích nhận cụ thể | Trường/độ chi tiết cần xem | Trạng thái mẫu |
| --- | --- | --- | --- |
| Email Sender | Gửi email kích hoạt tài khoản | Email, token ngắn hạn/đường dẫn được bảo vệ | Cần xác minh vendor scope và điều kiện |
| Assigned Support | Xử lý ticket được phân công | Trạng thái, dữ liệu hỗ trợ liên quan | Chỉ trong thời gian nhiệm vụ |
| Course Reporting | Số lượt hoàn thành theo khóa/tuần | Course ID, tuần, số lượng | Ưu tiên aggregate, không email |
| Analytics SDK | Đo tương tác theo event được duyệt | Event tối thiểu, không tự nhận diện bền vững | Review SDK/network và điều kiện khi cần |
| AI Recommendation Vendor | Gợi ý nội dung học | Phải xác định purpose và phương án ít dữ liệu | **REVIEW_REQUIRED**, chưa gửi full history |

Từ bảng này, nhóm có thể đưa ra ba quyết định thực tế:

1. **Không truyền nguyên entity** cho Email Sender; xây payload riêng.
2. **Tách dashboard báo cáo** khỏi kho định danh; dùng dữ liệu tổng hợp nếu đủ nhu cầu.
3. **Không bật AI export** khi chưa xác định vai trò bên nhận, dữ liệu cần, điều kiện pháp lý, rủi ro và retention.

### 8.1. Một vendor, nhiều mục đích

Cùng công ty cung cấp dịch vụ cloud có thể vận hành email, analytics và lưu trữ. Không nên gộp chúng thành một luồng `recipient=cloud-vendor, purpose=all`.

Mỗi dịch vụ có thể có **đầu vào, bản sao, nhà thầu phụ, thời hạn và điều kiện khác nhau**. Cần phân tách use case theo hoạt động, không chỉ theo pháp nhân.

## 9. Data minimization theo người nhận

Để quyết định một trường có thể đi đến recipient, hỏi:

- Bên nhận có **thật sự cần** trường đó để hoàn thành phần việc được giao không?
- Có thể dùng token/mã tham chiếu thay email, số giấy tờ, địa chỉ hoặc tên đầy đủ không?
- Có thể cung cấp **thông tin tổng hợp** thay hồ sơ cá nhân không?
- Có thể lấy dữ liệu theo **một đơn/lớp/ticket cụ thể** thay danh sách mọi người không?
- Bên nhận có cần quyền truy cập **liên tục** hay chỉ tại thời điểm thao tác?
- Có thể đưa phép tính **tới dữ liệu** thay gửi dữ liệu thô ra ngoài không?
- Dữ liệu có bao gồm field suy luận nhạy cảm hoặc thông tin của người thứ ba không?
- Nếu nhận dữ liệu thêm, bên đó có tạo bản sao/log/đào tạo mô hình không?

### 9.1. Ví dụ data contract theo purpose

| Purpose | Recipient | Field được xem xét | Field không tự cần |
| --- | --- | --- | --- |
| Gửi vé điện tử | Transactional Sender | `attendeeEmail`, `ticketRef`, `eventName` | `phone`, `birthDate`, `homeAddress`, `healthNote` |
| Giao vé bản cứng | Carrier đúng đơn | `recipientName`, `postalAddress`, `shipmentRef` | Toàn bộ lịch sử sự kiện của người mua |
| Nhắc SMS đã chọn | SMS Gateway | `phone`, nội dung và lịch gửi cần | Điểm học, giao dịch không liên quan |
| Báo cáo tuần | Internal Reporting | `courseId`, `week`, `completionCount` | Email, ID từng học viên nếu không cần |
| Hỗ trợ đơn hàng | Assigned Support | Trạng thái, thông tin lỗi tối thiểu | Dữ liệu nhạy cảm ngoài ticket |

**Không suy kết quả pháp lý từ bảng mẫu.** Field thật sự cần ở một lĩnh vực chuyên ngành có thể khác. Nhưng mọi field được chia sẻ cần có **lý do cụ thể**, không dựa vào câu “provider muốn thêm cho tiện”.

### 9.2. HTTPS không thay việc chọn đúng field

Một kết nối TLS có thể bảo vệ trong quá trình truyền. Nếu payload gồm dữ liệu không cần, quá mức hoặc sai recipient, việc chia sẻ vẫn có privacy risk. Cần kiểm soát **cả đích và nội dung**, không chỉ khóa đường truyền.

## 10. Privacy notice, căn cứ xử lý và lựa chọn

**Thông báo minh bạch** phải phản ánh thực tế sử dụng/chia sẻ dữ liệu theo luật áp dụng. Nhưng một câu trong notice không tự tạo quyền chia sẻ cho mọi bên.

Phân biệt:

- **Mục đích:** vì sao dữ liệu được cung cấp và xử lý.
- **Căn cứ/điều kiện pháp lý:** các điều kiện phải được đáp ứng cho hoạt động.
- **Thông báo:** nội dung và cách giải thích cho chủ thể.
- **Đồng ý/lựa chọn:** khi hoạt động yêu cầu, trạng thái phải hợp lệ, đúng phạm vi và có thể rút/điều chỉnh theo quy định.
- **Data contract:** giới hạn bên nhận, field, quyền dùng tiếp và thời hạn.
- **Technical controls:** bảo đảm luồng thực tế không vượt những giới hạn đã định.

### 10.1. Một checkbox không cho phép mọi recipient

Giả sử giao diện có `acceptPrivacyPolicy=true`. Giá trị này không nói rõ:

- Người dùng đã đồng ý mục đích quảng cáo nào, nếu phải dùng consent?
- Vendor nào hoặc nhóm nào sẽ nhận dữ liệu?
- Có cho vendor dùng dữ liệu cho mục đích riêng không?
- Người dùng đã rút lại lựa chọn trước thời điểm gửi chưa?
- Dữ liệu có dùng ở quốc gia/địa bàn khác không?

Đừng dùng một boolean chung thay cho phân tích theo purpose. **Không phải mọi hoạt động đều cần consent**; có hoạt động được đánh giá theo căn cứ khác. Nhưng nếu một mục đích cần consent, phải kiểm tra **đúng chủ thể, mục đích, phạm vi, hiệu lực và bằng chứng** khi liên quan.

### 10.2. Thông báo phải khớp network

Nếu notice chỉ mô tả gửi vé qua email provider nhưng trang tải một SDK thu sự kiện hành vi trước khi có điều kiện cần thiết, đó là **sai lệch giữa tài liệu và hành vi**. Giải pháp không chỉ là sửa văn bản; phải xem luồng đã chạy, điều kiện xử lý, tác động và cấu hình SDK.

## 11. Nhà cung cấp và bên xử lý tiếp: kiểm tra chuỗi nhận dữ liệu

Một bên nhận có thể sử dụng các bên khác để lưu, chuyển thư, phân tích hoặc hỗ trợ. **Onward transfer/onward processing** khiến dữ liệu đi xa hơn recipient trực tiếp.

Ví dụ:

```text
Learning Platform
    -> Transactional Email Provider
         -> Email Delivery Subprocessor
         -> Security/Monitoring Provider
    -> Analytics Provider
         -> Data Storage Subprocessor
```

Các nhánh trên chỉ là **mô hình ví dụ**; đừng tự suy mọi nhà cung cấp có đúng các loại subprocessor này. Tổ chức cần lấy thông tin thực từ vendor và kiểm tra quyền sử dụng tiếp, vị trí và cơ chế thay đổi.

### 11.1. Những câu hỏi khi due diligence

1. Vendor nhận dữ liệu cụ thể nào? Nhận theo cách nào?
2. Họ có xử lý **chỉ theo chỉ dẫn** hay có mục đích riêng?
3. Những nhiệm vụ, operation và output nào thuộc phạm vi dịch vụ?
4. Có sử dụng dữ liệu để phân tích sản phẩm, quảng cáo, huấn luyện mô hình riêng không?
5. Những **subprocessors** nào tham gia, địa bàn nào và cách thay đổi?
6. Những nhóm nhân viên vendor nào có quyền xem? Có JIT/break-glass không?
7. Dữ liệu có bị đưa vào log, support ticket, backup và hệ thống monitoring không?
8. Dữ liệu được lưu bao lâu, xóa/trả thế nào khi kết thúc?
9. Khi người dùng yêu cầu sửa/xóa hoặc hạn chế, vendor hỗ trợ ra sao?
10. Có báo cáo sự cố, thông báo thay đổi và bằng chứng kiểm chứng phù hợp không?
11. Có điều kiện pháp lý về chuyển dữ liệu hoặc loại dữ liệu đặc thù không?
12. Ai trong tổ chức chịu trách nhiệm theo dõi vendor và thay đổi contract?

NDA hoặc một chứng nhận bảo mật **không tự trả lời toàn bộ câu hỏi về mục đích nhận**. Security giúp giảm rủi ro truy cập trái phép, còn privacy còn quan tâm tới **sử dụng đúng mục đích, người nhận hợp lệ, minh bạch, quyền và lưu giữ**.

### 11.2. Contract phải có khả năng vận hành

Tùy luật và vai trò, thỏa thuận có thể cần làm rõ:

- Phạm vi xử lý và mục đích nhận.
- Loại dữ liệu, nhóm chủ thể và operation.
- Chỉ dẫn, giới hạn dùng tiếp và người có quyền truy cập.
- Các biện pháp an ninh/tổ chức cần thiết.
- Nhà thầu phụ, quyền thay đổi và yêu cầu liên quan.
- Hỗ trợ quyền chủ thể, xử lý sự cố và yêu cầu kiểm tra.
- Địa bàn xử lý và các điều kiện chuyển dữ liệu nếu áp dụng.
- Retention, deletion/return, bản sao lưu khi hợp đồng chấm dứt.
- Kênh liên hệ, trách nhiệm và bằng chứng.

Không sao chép một mẫu hợp đồng và coi mọi điều khoản pháp lý đã đầy đủ. **Legal/Privacy/Vendor Owner phải rà soát theo hoạt động và luật áp dụng**.

## 12. Chuyển dữ liệu qua biên giới và quyền truy cập từ xa

Bên nhận có thể đặt server tại một nước nhưng nhân sự hỗ trợ truy cập từ nơi khác; hoặc dữ liệu lưu một vùng nhưng backup/monitoring dùng vùng khác.

Bản đồ recipient nên ghi:

- Vùng/quốc gia lưu trữ và xử lý đã được xác minh.
- Các địa điểm có quyền truy cập quản trị hoặc hỗ trợ từ xa.
- Subprocessor liên quan và tuyến onward transfer.
- Loại dữ liệu và số chủ thể đi qua.
- Điều kiện pháp lý, đánh giá/biện pháp bảo vệ cần đáp ứng.
- Quyền dừng/chuyển vùng/kết thúc xử lý, nếu thực sự được cung cấp.
- Trigger rà soát khi thay đổi nơi xử lý hoặc luật.

**Không tự khẳng định** rằng lưu trong một cloud region cụ thể đáp ứng mọi nghĩa vụ chuyển dữ liệu, hay rằng mọi truy cập từ nước khác luôn có cùng phân loại pháp lý. Phải xác minh định nghĩa và điều kiện theo **luật đang áp dụng tại thời điểm thực hiện**.

### 12.1. Vùng xử lý không phải chỉ là cấu hình

Nếu một cấu hình `region=ap-southeast-X` được ghi trong YAML nhưng SDK vẫn gửi sự kiện trực tiếp đến endpoint khác, kết luận chỉ dựa trên file config là không đáng tin. Cần đối soát với network, hợp đồng, vendor documentation và hành vi runtime trong phạm vi cho phép.

## 13. Chia sẻ nội bộ và chia sẻ giữa các pháp nhân

Một nhóm Marketing và Support cùng dùng CRM có thể thuộc cùng một pháp nhân; hai công ty con cùng tập đoàn lại là các pháp nhân khác nhau. Một nền tảng multi-tenant có thể phục vụ nhiều tổ chức độc lập.

**Không nên lấy câu “nội bộ” làm quyền dùng dữ liệu cho mọi mục đích.**

- Nhân viên chỉ xem dữ liệu khi có **nhiệm vụ, vai trò, quan hệ và phạm vi tài nguyên** phù hợp.
- Phân tích nội bộ vẫn phải đáp ứng giới hạn mục đích và data minimization.
- Chuyển giữa công ty con cần xem vai trò pháp lý và hoạt động thực tế.
- Quản trị viên tenant A không tự được xem dữ liệu tenant B.
- Việc dùng chung data warehouse không hợp nhất tự động các purpose khác nhau.

### 13.1. Phân quyền recipient bên trong tổ chức

Với mỗi nhóm nhận nội bộ, xác định:

```text
team + task/purpose + resource/tenant + allowed_fields
+ operation + expiry + approval
```

Ví dụ nhân viên Support được phân công ticket chỉ cần trạng thái tài khoản và lỗi đăng nhập liên quan. Họ không cần full learning history để giải quyết mọi yêu cầu. Hạn quyền khi ticket đóng hoặc đổi người phụ trách.

## 14. Khi dữ liệu được công khai: người nhận có thể không xác định trước

“Public sharing” khác hẳn gửi cho một vendor đã biết.

Ví dụ:

- Bảng xếp hạng học viên công khai.
- File CSV đặt trong bucket có quyền đọc công cộng.
- Đường dẫn báo cáo không cần xác thực.
- Chia sẻ ảnh chụp dashboard chứa email lên kênh cộng đồng.
- Website để công cụ tìm kiếm index thông tin người dùng.

Trong trường hợp này, recipient có thể là **một tập không kiểm soát được**, và dữ liệu có thể bị sao chép hoặc lưu lại ngoài khả năng thu hồi.

### 14.1. Câu hỏi kiểm tra công khai

1. Công khai có **thật sự cần** cho mục đích đã xác định không?
2. Có thể chỉ chia sẻ trong nhóm, lớp hoặc tenant không?
3. Có cần danh tính thật, email, điểm chi tiết hay chỉ một nickname/aggregate?
4. Người dùng được thông tin và có lựa chọn/kiểm soát phù hợp chưa?
5. Có trẻ em, nhóm dễ bị tổn thương hoặc trường nhạy cảm không?
6. Có URL preview, search cache, screenshot và CDN tạo bản sao không?
7. Khi người dùng yêu cầu ngừng công khai hoặc sửa dữ liệu, hệ thống xử lý trong phạm vi nào?
8. Có cần PIA/DPIA hoặc review đặc biệt theo luật/rủi ro không?

**URL khó đoán không phải là cơ chế phân quyền đủ** cho dữ liệu cá nhân nhạy cảm. Và “đã public một lần” không tự cho phép người khác thu thập hàng loạt hoặc dùng cho mục đích mới.

## 15. Dữ liệu nhạy cảm, trẻ em và suy luận

Một bên nhận chỉ cần **một thuộc tính** vẫn có thể gây privacy harm lớn nếu thuộc tính đó nhạy cảm hoặc có khả năng tạo quyết định bất lợi.

Ví dụ:

- Gửi điểm học tập chi tiết và tên thật của học sinh cho đối tác quảng cáo.
- Chuyển thông tin sức khỏe cho công cụ phân tích không cần nội dung đó.
- Gửi ảnh giấy tờ tùy thân qua webhook chỉ để kiểm tra trạng thái đơn.
- Chia sẻ embedding có thể liên kết với một người nhưng gọi là “ẩn danh”.
- Dùng nhóm dữ liệu rất nhỏ để công khai thống kê mà người đọc suy ra được cá nhân.

### 15.1. Kiểm tra bổ sung

- Dữ liệu có thuộc nhóm đặc biệt/nhạy cảm theo luật áp dụng không?
- Bên nhận có cần chi tiết hay có thể nhận **tín hiệu đạt/không đạt**?
- Có người chưa thành niên hoặc nhóm dễ bị tổn thương không?
- Bên nhận có khả năng kết hợp với dataset khác để suy ra thuộc tính riêng tư không?
- Có nguy cơ profiling, giám sát, kỳ thị, đánh cắp danh tính hoặc mất an toàn không?
- Có thể xử lý tại nguồn hoặc dùng aggregate thay chia sẻ dữ liệu cá nhân không?
- Có cần PIA/DPIA và review chuyên sâu trước khi mở luồng không?

**Không coi hash, UUID, pseudonym hoặc vector là dữ liệu vô danh chỉ vì đã xóa cột tên.** Phải xem khả năng liên kết và tái nhận diện trong bối cảnh bên nhận.

## 16. Chia sẻ với AI và mục đích dùng dữ liệu của nhà cung cấp

Một công cụ AI có thể nhận thông tin qua prompt, upload, API hoặc pipeline training. “Dùng AI nội bộ” vẫn có thể là **chia sẻ cho bên nhận bên ngoài** nếu dữ liệu đi qua dịch vụ của tổ chức khác.

### 16.1. Tách ít nhất ba mục đích

1. **Inference theo yêu cầu:** tạo một câu trả lời hoặc tóm tắt từ input cụ thể.
2. **Giám sát/chống lạm dụng và vận hành dịch vụ:** các hoạt động có phạm vi và retention riêng.
3. **Huấn luyện/cải tiến mô hình cho nhà cung cấp hoặc bên khác:** có thể là mục đích độc lập cần đánh giá riêng.

Không suy rằng bên nhận dùng dữ liệu “chỉ inference” từ một nhãn sản phẩm hoặc từ việc họ có chức năng `no training`. Cần xem điều kiện dịch vụ, cấu hình tài khoản, vendor agreement, log và subprocessor thật.

### 16.2. Ví dụ dữ liệu ticket hỗ trợ

Một ticket gồm email, mã đơn, ghi chú về sức khỏe và đoạn trao đổi riêng. Mục đích tóm tắt lỗi hỗ trợ **không tự cần** tất cả trường.

Phương án giảm dữ liệu:

- Loại thông tin không liên quan và tách nội dung cần tóm tắt.
- Dùng ID tham chiếu hoặc dữ liệu giả lập cho thử nghiệm.
- Ưu tiên xử lý trong môi trường được quản trị khi đáp ứng yêu cầu.
- Giới hạn model/vendor theo purpose, field, retention và quyền.
- Không tự đưa output/suy luận sang hệ thống quảng cáo.
- Đánh giá chất lượng, sai lệch và hậu quả đối với cá nhân nếu output ảnh hưởng quyết định.

Một hợp đồng bảo mật thông tin **không thay** căn cứ xử lý, minh bạch hoặc yêu cầu về mục đích nhận.

## 17. YAML minh họa cho một luồng chia sẻ chưa phê duyệt

```yaml
sharing_activity_id: learning-ticket-email
sender_processing_activity_id: deliver_registered_ticket
sender_purpose_id: send_event_ticket_to_attendee
sender_data_owner: event-operations-owner
privacy_owner: privacy-program-owner
technical_custodian: event-platform
recipient:
  id: transactional-email-provider
  legal_entity_ref: PENDING_VENDOR_VERIFICATION
  service: ticket-email-api
  role_review_ref: PENDING_LEGAL_ROLE_REVIEW
  permitted_purpose: send_transactional_ticket
  independent_use_allowed: false
data_subject_groups:
  - registered_event_attendees
field_allowlist:
  - attendee_email
  - ticket_reference
  - event_title
record_scope: current_authorized_registration_only
operation: SEND
onward_recipients: PENDING_SUBPROCESSOR_VERIFICATION
processing_locations: PENDING_LOCATION_REVIEW
lawful_condition_review_ref: PENDING_LEGAL_REVIEW
privacy_notice_ref: PENDING_NOTICE_VERIFICATION
choice_rule: evaluated_under_applicable_basis
agreement_ref: PENDING_SIGNED_AGREEMENT
retention_ref: PENDING_RETENTION_REVIEW
rights_workflow_ref: event-attendee-rights
risk_screening_ref: PENDING_SCREENING
approval_state: DRAFT
effective_from: null
review_triggers:
  - recipient_changed
  - new_data_field
  - new_purpose
  - new_subprocessor
  - processing_location_changed
  - retention_changed
```

**Ý nghĩa:** Các giá trị `DRAFT` và `PENDING` chỉ ra thông tin còn thiếu. Đây là cấu trúc **giảng dạy chưa được phê duyệt**; không lấy việc file tồn tại làm bằng chứng luồng được phép chạy.

Để dùng production cần registry tin cậy, phiên bản, người có thẩm quyền phê duyệt, kiểm soát phân quyền sửa và cách xác minh điều kiện tại thời điểm thực hiện.

## 18. Data contract và policy enforcement theo từng recipient

Một data contract nên xác định **đúng những gì được gửi**, không chỉ “được truy cập dữ liệu người dùng”.

Ví dụ:

```text
Sharing Activity: deliver_registered_ticket
Recipient: approved transactional sender
Operation: SEND
Purpose: send ticket for a specific authorized registration
Allowed fields: attendeeEmail, ticketReference, eventTitle
Forbidden by default: phone, birthDate, paymentData,
                      learningProgress, internalNotes
Subject scope: current registered attendee only
Payload size: one delivery task, không bulk export
Condition: approved policy/recipient, lawful review,
           applicable choice checks, valid task
Retention: per reviewed agreement and schedule
Re-use: no independent marketing/model training under this grant
```

Đây là mô hình chính sách ví dụ, **không phải kết luận** mọi email giao vé bắt buộc dùng một loại căn cứ hoặc tất cả vendor có cùng nghĩa vụ.

### 18.1. Deny-by-default cho recipient mới

Nếu một endpoint chưa được nhận diện hoặc chưa có chính sách được duyệt, xử lý như **`REVIEW_REQUIRED`** và không gửi dữ liệu cá nhân trong luồng mới.

Nhưng cần phân biệt các hoạt động đã có căn cứ và nghĩa vụ độc lập; lỗi ở consent marketing không nên tự khiến email giao dịch đúng mục đích bị tắt, nếu hoạt động đó được phép theo điều kiện riêng.

### 18.2. Không dùng dynamic destination do client gửi

Đây là thiết kế nguy hiểm:

```json
{
  "recipientUrl": "https://unreviewed.example.test/collect",
  "purpose": "service",
  "includeAllFields": true
}
```

Không cho client quyết định tự do nơi đến của dữ liệu cá nhân hoặc dùng `purpose=service` để vượt giới hạn. Đích phải đến từ **recipient registry/policy đã được phê duyệt ở phía server**, cùng biện pháp chống SSRF, allowlist hostname, xác thực service và network egress controls khi phù hợp.

## 19. Java 17/Spring Boot: kiểm soát recipient và field trước khi gửi

Các ví dụ dưới đây là **lát cắt thiết kế**, không phải dự án hoàn chỉnh có thể build ngay. Repository, policy catalog, identity, transport, exception và tích hợp kiểm tra pháp lý phải được hệ thống thật định nghĩa.

### 19.1. Typed payload thay cho entity đầy đủ

```java
import java.util.UUID;

public record TicketDeliveryPayload(
    String attendeeEmail,
    UUID ticketReference,
    String eventTitle
) {}
```

Không truyền `CustomerEntity` hoặc `RegistrationEntity` đầy đủ cho vendor rồi trông chờ vendor tự bỏ field không cần.

### 19.2. Mô hình quyết định gửi

```java
import java.util.Set;

public enum DisclosureDecision {
    PERMIT, DENY, REVIEW_REQUIRED
}

public record DisclosureRequest(
    String sharingActivityId,
    String senderServiceId,
    String recipientId,
    String purposeId,
    String resourceReference,
    Set<String> fields
) {}

public record DisclosureResult(
    DisclosureDecision decision,
    String policyVersion,
    String reasonCode
) {}
```

Một `DisclosureRequest` chỉ nên chứa metadata cần cho quyết định, không phải cả hồ sơ cá nhân. Các reference trong request vẫn có thể là dữ liệu cá nhân và cần bảo vệ.

### 19.3. Policy chỉ permit khi scope phù hợp

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class DisclosurePolicyService {

    private final ApprovedSharingPolicyRepository policies;
    private final ScopedResourceAccess resourceAccess;

    public DisclosurePolicyService(
            ApprovedSharingPolicyRepository policies,
            ScopedResourceAccess resourceAccess) {
        this.policies = policies;
        this.resourceAccess = resourceAccess;
    }

    public DisclosureResult evaluate(DisclosureRequest req) {
        if (req == null
                || req.sharingActivityId() == null
                || req.senderServiceId() == null
                || req.recipientId() == null
                || req.purposeId() == null
                || req.fields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var policy = policies.findActiveApproved(
            req.sharingActivityId()).orElse(null);

        if (policy == null) {
            return new DisclosureResult(
                DisclosureDecision.REVIEW_REQUIRED,
                "none", "NO_APPROVED_SHARING_ACTIVITY");
        }

        if (!policy.senderAllowed(req.senderServiceId())
                || !policy.recipientAllowed(req.recipientId())
                || !policy.purposeAllowed(req.purposeId())
                || !policy.allowedFields().containsAll(req.fields())) {
            return deny("ACTOR_RECIPIENT_PURPOSE_OR_FIELD_OUT_OF_SCOPE");
        }

        if (!resourceAccess.canShare(
                req.senderServiceId(),
                req.resourceReference(),
                req.purposeId())) {
            return deny("RESOURCE_NOT_AUTHORIZED");
        }

        return new DisclosureResult(
            DisclosureDecision.PERMIT,
            policy.version(),
            "APPROVED_SCOPED_DISCLOSURE");
    }

    private static DisclosureResult deny(String code) {
        return new DisclosureResult(
            DisclosureDecision.DENY, "none", code);
    }
}
```

`ApprovedSharingPolicyRepository`, `ScopedResourceAccess` và đối tượng policy là **interface/kiểu giả định**. Service này **chưa kiểm tra toàn bộ điều kiện** của một hệ thống production.

Phải bổ sung theo bối cảnh:

- Nguồn tin cậy cho `senderServiceId`, không chấp nhận client tự khai.
- Kiểm tra tenant, chủ thể, quan hệ, thời hạn và trạng thái của resource.
- Kiểm tra lựa chọn/consent hiệu lực theo **đúng chủ thể và purpose khi cần**.
- Kiểm tra trạng thái hợp đồng, role, recipient endpoint, region, version và hạn duyệt.
- Bảo đảm không có dữ liệu quá mức ở **truy vấn và serialization**, không chỉ `PERMIT`.
- Xử lý giới hạn request size, bulk operation, retry, queue và quyền đã bị thu hồi.
- Egress allowlist, kiểm soát secrets, TLS và xác thực vendor phù hợp.
- Phân tách lỗi `DENY` với `REVIEW_REQUIRED` theo quy trình, nhưng cả hai **không được gửi** dữ liệu trong luồng mới.

### 19.4. Service gửi typed payload đến recipient cố định

```java
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class TicketNotificationService {
    private final DisclosurePolicyService disclosurePolicy;
    private final TicketReader ticketReader;
    private final ApprovedTicketSender ticketSender;

    public TicketNotificationService(
            DisclosurePolicyService disclosurePolicy,
            TicketReader ticketReader,
            ApprovedTicketSender ticketSender) {
        this.disclosurePolicy = disclosurePolicy;
        this.ticketReader = ticketReader;
        this.ticketSender = ticketSender;
    }

    public void sendTicket(
            AuthenticatedService actor,
            UUID registrationId) {

        var decision = disclosurePolicy.evaluate(
            new DisclosureRequest(
                "learning-ticket-email",
                actor.serviceId(),
                "transactional-email-provider",
                "send_event_ticket_to_attendee",
                registrationId.toString(),
                Set.of(
                    "attendeeEmail",
                    "ticketReference",
                    "eventTitle")
            ));

        if (decision.decision() != DisclosureDecision.PERMIT) {
            throw new DisclosureNotAuthorizedException();
        }

        // Query cũng phải bị giới hạn theo quyền và purpose.
        TicketDeliveryPayload payload =
            ticketReader.readAuthorizedDeliveryPayload(
                actor, registrationId);

        // Adapter dùng endpoint cấu hình server-side đã phê duyệt.
        ticketSender.send(payload);
    }
}
```

`AuthenticatedService`, `TicketReader`, `ApprovedTicketSender` và exception là thành phần ứng dụng giả định. `TicketReader` phải bảo đảm chỉ đọc **đúng đăng ký, tenant và ba field được duyệt**.

**Lưu ý TOCTOU:** Nếu policy hoặc lựa chọn thay đổi giữa lúc kiểm tra và lúc gửi, ứng dụng cần cơ chế bảo đảm tính mới/hiệu lực tương ứng. Với worker có queue, nên **kiểm tra lại tại send-time**, không chỉ lúc enqueue. Quy trình gửi và retry phải có idempotency và chống gửi trùng khi cần.

## 20. PostgreSQL: registry cho recipient, purpose và data contract

Ví dụ dưới đây tập trung vào metadata quản trị; không lưu bản sao dữ liệu học viên vào registry.

```sql
CREATE TABLE privacy_recipient (
    recipient_id TEXT PRIMARY KEY,
    legal_entity_reference TEXT,
    recipient_kind TEXT NOT NULL CHECK (
        recipient_kind IN (
            'INTERNAL_SERVICE', 'INTERNAL_TEAM',
            'EXTERNAL_ORGANIZATION', 'PUBLIC_DISCLOSURE'
        )
    ),
    role_review_reference TEXT,
    active BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE privacy_sharing_activity (
    sharing_activity_id TEXT PRIMARY KEY,
    sender_processing_activity_id TEXT NOT NULL,
    sender_purpose_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL
        REFERENCES privacy_recipient(recipient_id),
    recipient_purpose_id TEXT NOT NULL,
    sender_data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN (
            'DRAFT', 'UNDER_REVIEW', 'APPROVED',
            'SUSPENDED', 'RETIRED'
        )
    ),
    legal_review_ref TEXT,
    agreement_ref TEXT,
    notice_ref TEXT,
    retention_ref TEXT,
    approved_at TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE privacy_sharing_field (
    sharing_activity_id TEXT NOT NULL
        REFERENCES privacy_sharing_activity(sharing_activity_id),
    field_key TEXT NOT NULL,
    PRIMARY KEY (sharing_activity_id, field_key)
);
```

Trong production cần bổ sung **recipient endpoint/certificate, scope theo tenant/record, operations, allowed geography, subprocessor links, choice conditions, versions, audit, authority, source system và role-specific review**. Không coi schema minh họa là chính sách đầy đủ.

### 20.1. Truy vấn tìm sharing activity được đánh dấu duyệt nhưng thiếu metadata

```sql
SELECT a.sharing_activity_id, a.recipient_id,
       a.sender_purpose_id, a.recipient_purpose_id
FROM privacy_sharing_activity a
WHERE a.approval_state = 'APPROVED'
  AND (
      a.legal_review_ref IS NULL
      OR a.agreement_ref IS NULL
      OR a.retention_ref IS NULL
      OR a.approved_at IS NULL
  );
```

Kết quả là **cảnh báo thiếu metadata**, không tự kết luận vi phạm pháp luật: có những trường hợp thỏa thuận hoặc hình thức văn bản khác nhau theo vai trò, bối cảnh và luật áp dụng. Registry thực tế nên hỗ trợ **không áp dụng có lý do và review**, thay vì ép một loại hợp đồng cho mọi luồng.

### 20.2. Truy vấn phát hiện recipient đã bị vô hiệu hóa nhưng luồng còn APPROVED

```sql
SELECT a.sharing_activity_id, a.recipient_id
FROM privacy_sharing_activity a
JOIN privacy_recipient r
  ON r.recipient_id = a.recipient_id
WHERE a.approval_state = 'APPROVED'
  AND r.active = FALSE;
```

Truy vấn không chứng minh dữ liệu vẫn **đang thực sự gửi**; cần so sánh với runtime, event/egress, credentials và pipeline. Nếu vendor hết hợp đồng, chỉ đổi `active=false` trong bảng mà token còn hiệu lực thì **chưa hoàn tất thu hồi quyền**.

### 20.3. Kiểm tra hiệu lực chính sách

```sql
SELECT sharing_activity_id, recipient_id
FROM privacy_sharing_activity
WHERE approval_state = 'APPROVED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Runtime phải đọc **phiên bản chính sách có hiệu lực**, tránh dùng allow rule đã hết hạn. Cần thiết kế an toàn khi kết nối registry lỗi và quản lý caching theo rủi ro của hoạt động.

## 21. Kiểm thử chia sẻ đúng người nhận và đúng field

### 21.1. Unit test cho recipient ngoài danh mục

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class DisclosurePolicyServiceTest {

    @Test
    void missingApprovedSharingActivityDoesNotPermit() {
        var policies = mock(ApprovedSharingPolicyRepository.class);
        var resources = mock(ScopedResourceAccess.class);

        when(policies.findActiveApproved("unreviewed-ai-export"))
            .thenReturn(Optional.empty());

        var service = new DisclosurePolicyService(
            policies, resources);

        var result = service.evaluate(new DisclosureRequest(
            "unreviewed-ai-export",
            "learning-worker",
            "unreviewed-ai-vendor",
            "train-general-model",
            "learner-group-ref",
            Set.of("email", "lessonHistory")
        ));

        assertEquals(
            DisclosureDecision.REVIEW_REQUIRED, result.decision());
        verifyNoInteractions(resources);
    }
}
```

Đây là test giả lập **không có policy được phê duyệt**, không phải chứng minh toàn bộ hợp đồng hoặc luật. Với một policy có thật cần thêm test `recipientAllowed=false`, `purposeAllowed=false`, field thừa, resource khác tenant và policy hết hiệu lực.

### 21.2. Exact-field test với Jackson

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class TicketDeliveryPayloadTest {
    @Test
    void senderPayloadContainsOnlyContractFields()
            throws Exception {
        var dto = new TicketDeliveryPayload(
            "example@example.test",
            UUID.fromString(
                "11111111-1111-4111-8111-111111111111"),
            "Workshop A");

        var node = new ObjectMapper()
            .readTree(new ObjectMapper().writeValueAsString(dto));

        Set<String> actual = new HashSet<>();
        node.fieldNames().forEachRemaining(actual::add);

        assertEquals(
            Set.of("attendeeEmail", "ticketReference", "eventTitle"),
            actual);
    }
}
```

Test trên xác nhận **cấu trúc ba field**, không chứng minh từng field hợp pháp, người nhận đúng, object authorization, hoặc nội dung trong `eventTitle` không vô tình chứa PII. Cần integration test trên network adapter và policy thực.

### 21.3. Ma trận test toàn luồng

| Tình huống | Kỳ vọng |
| --- | --- |
| Gửi vé tới provider được duyệt | Chỉ đúng ba field và đúng đăng ký |
| Client thay `recipientId` sang endpoint khác | Không thay đổi đích server-side |
| Payload entity có thêm số điện thoại | Vendor payload không tự xuất field mới |
| Người gọi gửi ID đăng ký của người khác | Không đọc hoặc gửi dữ liệu của họ |
| Worker đang chạy nhưng vendor bị suspended | Không tiếp tục gửi theo approval cũ |
| SDK hoạt động trước điều kiện cần | Không truyền event chưa đủ điều kiện |
| Vendor thêm subprocessor | Có trigger review trước khi thay phạm vi cần review |
| Email rút lựa chọn tiếp thị | Sender tiếp thị không dùng consent cũ; giao dịch xem riêng |
| Chuyển data center hoặc remote support region | Kích hoạt kiểm tra điều kiện và inventory |
| URL public bị tạo nhầm | Không truy cập được khi chưa có scope/authorization phù hợp |
| Export nhiều bản ghi vượt nhiệm vụ | Chặn hoặc review riêng quyền bulk |
| DSAR yêu cầu xóa ở bên nhận | Có trạng thái gửi, nhận, xử lý và xác minh theo phạm vi |
| Khôi phục backup cũ | Không hồi sinh hoạt động chia sẻ đã bị hủy |
| Nhà cung cấp hết hợp đồng | Token, tài khoản, webhook và export jobs được thu hồi |
| Audit log | Không ghi toàn bộ payload PII hoặc secret |

## 22. Khi recipient thay đổi: không dùng approval cũ như giấy phép mới

Các thay đổi thường xảy ra:

- Email provider chuyển hạ tầng hoặc thêm nhà thầu phụ.
- SDK được nâng phiên bản và gửi thêm event/thuộc tính.
- Một service nội bộ chuyển từ báo cáo aggregate sang phân tích từng cá nhân.
- Đối tác AI bắt đầu lưu prompt lâu hơn hoặc dùng dữ liệu cho training.
- Nhà cung cấp mở quyền hỗ trợ từ vùng/quốc gia mới.
- Bổ sung field `birthDate` trong API contract.
- Một dashboard vốn giới hạn nhân viên được chuyển thành public link.
- Công ty thay đổi quan hệ tổ chức hoặc ký hợp đồng mới.

### 22.1. Change gate trước khi bật luồng mới

```mermaid
flowchart TD
    CHANGE[Đề xuất recipient hoặc mục đích nhận mới] --> INV[Kiểm tra recipient thực và tuyến dữ liệu]
    INV --> NEED[Data Owner xác minh mục đích và trường tối thiểu]
    NEED --> ROLE[Privacy/Legal rà soát role, căn cứ, notice, quyền]
    ROLE --> VENDOR[Vendor/Security xem hợp đồng, vùng, subprocessor]
    VENDOR --> RISK{Điều kiện và rủi ro đã được xử lý?}
    RISK -->|Chưa| HOLD[Chưa bật chia sẻ; điều chỉnh hoặc từ chối]
    HOLD --> NEED
    RISK -->|Đủ| APPROVE[Người có thẩm quyền phê duyệt đúng scope]
    APPROVE --> DEV[Engineering triển khai DTO, allowlist, egress policy]
    DEV --> QA[Kiểm thử network, authz, fields, rights và retention]
    QA --> ACTIVE[Chia sẻ theo policy hiệu lực]
    ACTIVE --> MONITOR[Đối soát recipient, payload và subprocessor]
    MONITOR --> CHANGE
```

**Không để chính bên yêu cầu chia sẻ tự cập nhật trạng thái `APPROVED` và tự mở network** ngoài cơ chế phân quyền. Review pháp lý/Privacy theo đúng chức năng, còn quyết định nghiệp vụ và trách nhiệm của tổ chức thuộc người/cấp có thẩm quyền.

## 23. Phối hợp quyền của chủ thể dữ liệu với bên nhận

Khi một cá nhân yêu cầu truy cập, sửa, xóa, hạn chế, phản đối hoặc rút đồng ý trong phạm vi áp dụng, tổ chức phải biết **dữ liệu đang ở đâu và ai nhận**.

### 23.1. Ví dụ yêu cầu xóa

Một học viên muốn xóa thông tin không còn cần. Email của họ có tại:

- Database tài khoản.
- Nhà cung cấp email.
- Hệ thống marketing với mục đích riêng.
- Warehouse phân tích.
- Log và backup.
- Bên hỗ trợ có bản sao ticket.

Không thể chỉ xóa row ở `learner_profile` rồi báo “đã xóa ở mọi nơi” nếu những hệ thống khác còn phần xử lý cần đánh giá.

### 23.2. Quy trình điều phối recipient

```mermaid
sequenceDiagram
    participant User as Chủ thể
    participant Privacy as Privacy/DSAR
    participant Owner as Data Owner
    participant Eng as Data Custodian
    participant Vendor as Recipient/Vendor
    User->>Privacy: Yêu cầu quyền theo luật áp dụng
    Privacy->>Privacy: Xác minh tương xứng, phân loại quyền
    Privacy->>Owner: Xác định purposes, datasets và recipients
    Owner-->>Privacy: Danh sách bản sao và nghĩa vụ cần review
    Privacy->>Eng: Lệnh xử lý theo từng dataset/purpose
    Eng->>Vendor: Chuyển yêu cầu phù hợp theo vai trò/nghĩa vụ
    Vendor-->>Eng: Xác nhận, giới hạn hoặc phần chưa xử lý
    Eng-->>Privacy: Bằng chứng hệ thống và recipient
    Privacy-->>User: Phản hồi đúng trạng thái, phạm vi và thời hạn
```

### 23.3. Không nhầm yêu cầu gửi với kết quả hoàn thành

- `REQUEST_RECEIVED`: đã nhận yêu cầu của chủ thể.
- `VENDOR_ACTION_QUEUED`: mới xếp hàng xử lý.
- `VENDOR_NOTIFIED`: đã gửi tới bên nhận.
- `ACKNOWLEDGED`: vendor xác nhận đã nhận, **chưa chắc đã thực hiện**.
- `ACTION_VERIFIED`: có bằng chứng hành động trong phạm vi được giao.
- `PARTIAL_OR_EXCEPTION`: còn một phần chưa xong hoặc ngoại lệ được xác minh.

Hạn/điều kiện phản hồi phụ thuộc luật; **không tự đặt một số ngày cố định** cho mọi tổ chức hoặc mọi quyền.

### 23.4. Một ngoại lệ retention không giữ được mọi bản sao

Nếu một chứng từ phải lưu theo nghĩa vụ đã được xác minh, cần giữ **đúng phần và đúng mục đích**; không tự cho email marketing được sử dụng tiếp. Data Owner, Records/Legal và Privacy phải phân loại theo dataset/purpose/recipient, không xử lý tất cả bằng `deleteAllowed=false`.

## 24. Retention và kết thúc hợp đồng với người nhận

Bên nhận có thể tiếp tục giữ dữ liệu sau lần gửi, do cache, backup, log, export hoặc các bản sao xử lý.

Cần quy định:

| Nơi | Điều phải kiểm soát |
| --- | --- |
| Storage chính của recipient | Hạn/tiêu chí lưu và hành động xóa/trả |
| Log và tracing | Payload tối thiểu, che trường, TTL |
| Queue/DLQ | TTL, retry, giảm payload, purge khi cần |
| Backup/archive | Vòng đời, quyền truy cập, phục hồi và reconciliation |
| Subprocessor | Nghĩa vụ luồng, retention và xác nhận khi phù hợp |
| Notebook/training data | Bản sao độc lập, embedding/model artifact và hạn chế dùng tiếp |
| File export/manual | Owner, quyền, hết hạn chia sẻ, thu hồi link |
| Cấu hình token/webhook | Thu hồi quyền khi hợp đồng hoặc mục đích kết thúc |

### 24.1. Kết thúc chia sẻ không chỉ là tắt API

Khi hợp đồng kết thúc:

1. Tắt luồng mới theo đúng phạm vi.
2. Thu hồi service account, API key, token, webhook, SFTP và remote access.
3. Đối chiếu dataset, bản sao và subprocessor.
4. Kích hoạt điều khoản xóa/trả/hạn chế theo nghĩa vụ.
5. Theo dõi và xác minh hành động với bằng chứng phù hợp.
6. Cập nhật recipient register, notice/rights workflow khi cần.
7. Xác định phần còn phải lưu theo nghĩa vụ, nếu có, và giới hạn dùng tiếp.
8. Kiểm thử dữ liệu không được gửi lại bởi retry/queue/restore cũ.

**Không tự hứa xóa ngay mọi backup của vendor** khi chưa xác minh kỹ thuật, luật và thỏa thuận. Nhưng cũng không dùng backup làm lý do tự cho phép xử lý tiếp vô hạn; cần cơ chế vòng đời và ngăn phục hồi trái scope.

## 25. Tiết lộ ngoài ý muốn và quy trình xử lý sự cố

Không phải mọi recipient thực tế đều là recipient đã được phê duyệt. Có thể xảy ra:

- Gửi nhầm email/file chứa dữ liệu cá nhân.
- API lộ dữ liệu sang tenant khác.
- S3/object storage có quyền công khai.
- SDK gửi ID hoặc dữ liệu nhạy cảm ngoài field contract.
- Nhân viên đăng tài liệu hỗ trợ lên kênh chat công khai.
- Bên nhận dùng dữ liệu vượt thỏa thuận hoặc bị xâm nhập.

Khi đó, phải phân biệt **vi phạm chính sách chia sẻ**, **sự cố bảo mật**, **sự cố dữ liệu cá nhân** và **nghĩa vụ pháp luật liên quan**, có thể chồng lấn.

### 25.1. Các bước xử lý có trách nhiệm

1. **Ngăn tiếp tục:** dừng job, thu hồi link, token hoặc cấu hình SDK khi có thể.
2. **Bảo toàn bằng chứng cần thiết:** không tạo thêm bản sao PII tràn lan.
3. **Xác định recipient thật:** bên nào đã nhận, họ có tải/truy cập không, khi nào?
4. **Phân loại dữ liệu và phạm vi:** field, chủ thể, số lượng, mức nhạy cảm, thời điểm.
5. **Đánh giá tác động tới cá nhân:** nguy cơ theo dõi, gian lận, tổn hại, kỳ thị, mất kiểm soát.
6. **Kiểm tra nghĩa vụ xử lý và thông báo:** theo luật, hợp đồng, vai trò và thời hạn áp dụng.
7. **Khắc phục bên nhận:** yêu cầu xóa/hạn chế, xác minh và xử lý subprocessor khi phù hợp.
8. **Sửa control:** DTO, policy, quyền, network, test và quy trình change management.
9. **Theo dõi hệ quả:** yêu cầu của chủ thể, trợ giúp và tác động còn lại.

Không tuyên bố “đã thu hồi email đã gửi” chỉ vì người gửi xóa nó trong hộp thư mình. Phải phản hồi theo những gì **thực sự kiểm chứng được**.

## 26. RACI: ai xác định recipient và mục đích nhận?

| Công việc | Processing/Product Owner | Data Owner | Privacy Owner | Legal/DPO theo vai trò | Vendor Owner | Engineering/Security |
| --- | --- | --- | --- | --- | --- | --- |
| Đề xuất chia sẻ và mục đích kinh doanh | **A/R** | C | C | C | C | C |
| Xác định field/nhóm chủ thể cần | C | **A/R** | C | C | C | R mapping |
| Rà soát vai trò pháp lý/căn cứ | C | C | R điều phối | **C/chuyên môn** theo thẩm quyền | C | I |
| Kiểm tra notice, quyền, PIA/DPIA | C | R mô tả dữ liệu | **A/R** quy trình | C | C | R evidence |
| Kiểm tra contract/subprocessors/region | C | C | C | C | **A/R** | C bảo mật |
| Thiết kế DTO/allowlist/authz | C | C | C | I | C | **A/R** triển khai |
| Kiểm thử outbound và recipient drift | I | R xác nhận field | C | I | R cập nhật vendor | **A/R** test/monitor |
| Retention và xóa ở vendor | C | **A** nhu cầu | R rights coordination | C nghĩa vụ | **R** theo hợp đồng | R kỹ thuật |
| Ứng phó chia sẻ nhầm | I | R data impact | R privacy impact | C nghĩa vụ | R vendor contact | **A/R** containment |
| Dừng chia sẻ/kết thúc hợp đồng | **A** nghiệp vụ theo thẩm quyền | R scope | C | C | **R** vendor | **R** thu hồi kỹ thuật |

RACI là **mẫu nội bộ**, cần điều chỉnh theo pháp luật và phân quyền thực tế. “A” không tự xác định ai là controller theo luật, và DPO (nếu có) có thể phải bảo đảm vai trò tư vấn/giám sát và tránh xung đột lợi ích. Không ai có quyền ký bỏ qua một điều kiện bắt buộc chỉ vì cần hoàn thành KPI.

### 26.1. Khi các vai trò bất đồng

Ví dụ Data Owner muốn gửi toàn bộ lịch sử học để AI cho kết quả tốt hơn; Privacy Owner cho rằng có thể dùng đặc trưng ít định danh, còn vendor đòi quyền huấn luyện dữ liệu cho sản phẩm riêng.

Quy trình:

- Viết **mục đích bên gửi và bên nhận** thành hai câu riêng.
- So sánh lợi ích, dữ liệu tối thiểu và phương án không chia sẻ dữ liệu thô.
- Xác minh vai trò, contract, căn cứ, notice, quyền và điều kiện khác.
- Đánh giá privacy risk đối với cá nhân và PIA/DPIA khi cần.
- Không mở luồng nếu **điều kiện bắt buộc chưa đủ**.
- Escalate tới người có thẩm quyền để quyết định trong phạm vi được phép, ghi lý do, control, hiệu lực và review trigger.

**Risk acceptance không làm một mục đích xử lý vốn không được phép trở thành hợp lệ.**

## 27. Đo lường chất lượng bản đồ recipient

Một dashboard “100% vendor có hợp đồng” chưa đủ nếu network đang gửi dữ liệu tới endpoint không nằm trong sharing register.

| Chỉ số/bằng chứng | Muốn phát hiện điều gì? | Giới hạn |
| --- | --- | --- |
| Tỷ lệ sharing activity có recipient cụ thể | Bên nhận có được xác định? | Có tên không chứng minh vai trò đúng |
| Tỷ lệ recipient có purpose/field mapping | Mỗi bên nhận có giới hạn rõ? | Mapping phải khớp payload thật |
| Số endpoint/SDK ngoài register | Vendor drift và chia sẻ ẩn | Cần kiểm tra cả client/mobile |
| Số field thừa trong network contract tests | DTO hoặc SDK tự mở rộng | Test phải bao phủ thay schema |
| Số subprocessor chưa được rà soát | Chuỗi nhận dữ liệu bị thiếu | Vendor self-report có thể chưa đủ |
| Số thay đổi vùng xử lý chưa review | Điều kiện chuyển dữ liệu có thể đổi | Cần xét quyền remote access |
| Tỷ lệ vendor rights requests có kết quả xác minh | Xóa/sửa/hạn chế có hoạt động không? | ACK message khác thực thi |
| Số recipient đã ngừng nhưng token còn dùng | Offboarding chưa hoàn thành | Check runtime/network/token |
| Số luồng xuất dữ liệu vượt mục đích | Quyền nội bộ hoặc mục đích bị mở rộng | Cần đối chiếu approval với hành vi |
| Tỷ lệ sharing policy có evidence gần đây | Control hoạt động đúng? | Giấy phê duyệt không bằng test |
| Số trường hợp public disclosure ngoài dự kiến | Link, bucket, report rò dữ liệu | Cần nhận diện sự cố thực tế |
| Rủi ro privacy cao chưa có mitigation | Tác động cá nhân chưa được xử lý | Điểm số không thay điều kiện pháp lý |

**Không tối ưu chỉ số bằng cách xóa recipient khỏi registry.** Nếu một luồng tồn tại ngoài phạm vi, phải chặn, đánh giá và sửa hệ thống; không che bằng báo cáo.

## 28. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Chỉ có một vendor nhận dữ liệu” nhưng có SDK/ETL | Bỏ sót người nhận thực | Inventory network, client, queue, cloud, support |
| Chỉ ghi tên vendor, không ghi mục đích nhận | Không kiểm soát sử dụng tiếp | Recipient-to-purpose mapping |
| Gọi mọi bên là “third party” | Che khác biệt vai trò pháp lý | Phân loại theo hoạt động và luật áp dụng |
| “Nội bộ công ty nên được chia sẻ mọi thứ” | Purpose creep/over-access | Task, object, field và tenant scopes |
| Cùng tập đoàn nên trao đổi không cần review | Bỏ qua pháp nhân/điều kiện | Xác minh vai trò, purpose và nghĩa vụ |
| Processor được dùng dữ liệu marketing riêng | Vượt chỉ dẫn và điều kiện | Contract, technical controls, review độc lập |
| NDA được coi là bảo đảm toàn diện | Thiếu quyền, retention, onward use | Agreement đúng vai trò và scope |
| Notice ghi “đối tác” quá rộng | Minh bạch không phản ánh thực | Xác minh nội dung notice theo luật và danh mục |
| Checkbox chung `consent=true` | Không có scope hoặc trạng thái mới nhất | Purpose-specific choice khi cần |
| Serialize entity đầy đủ cho vendor | Trường mới tự lộ | Typed DTO, field allowlist, exact-field tests |
| SDK gửi trước điều kiện áp dụng | Dữ liệu đã rời máy trước khi user chọn | Gating và network E2E |
| Dùng email băm và gọi là vô danh | Có thể liên kết/tái nhận diện | Đánh giá nhận diện thực tế |
| Chỉ xem cloud region, bỏ remote support | Thiếu tuyến xử lý | Data-flow và vendor location review |
| Vendor thêm subprocessor âm thầm | Chuỗi nhận dữ liệu ngoài phạm vi | Change notification và review |
| Báo “đã xóa” khi mới gửi vendor request | Không phản ánh thực tế | Theo dõi ACK và bằng chứng xử lý |
| Chỉ tắt API khi kết thúc hợp đồng | Token/export/backup/queue còn sống | Offboarding toàn tuyến |
| Dùng một `APPROVED` vĩnh viễn | Approval không theo thay đổi | Version, effective date, review triggers |
| Chia sẻ public qua URL khó đoán | Dữ liệu có thể bị sao chép rộng | Authz, private default, đánh giá công khai |
| Dữ liệu nhạy cảm được gửi vì “AI cần” | Tăng tác hại privacy | Giảm dữ liệu, review và PIA/DPIA khi cần |
| Không lưu bằng chứng network | Không biết luồng thật đã xảy ra | Egress/contract testing và audit tối thiểu |
| Audit ghi toàn bộ JSON PII | Tạo bản sao mới | Metadata tối thiểu và retention |
| Cấp quyền xuất bulk vì có quyền read | Tiết lộ diện rộng | Operation-scoped export approval |
| Risk acceptance thay điều kiện luật | Nghĩa vụ chưa đáp ứng | Dừng/thiết kế lại, tham vấn chuyên môn |

## 29. Bài tập tình huống

### Bài tập 1 — Vẽ bản đồ recipient thực tế

**Bối cảnh:** Learning Platform dùng cloud, email provider, SDK web analytics, dịch vụ logging và một dashboard BI. Tài liệu chỉ ghi “email provider”.

**Yêu cầu:** Vẽ data flow, liệt kê recipient trực tiếp/gián tiếp, thông tin cần xác minh về quyền truy cập và những phần chưa chắc chắn.

*Gợi ý:* Không mặc định mọi vendor đọc được plaintext; phân biệt nguồn, khả năng truy cập, luồng thực tế và nhà thầu phụ.

### Bài tập 2 — Email giao vé bị dùng quảng cáo

**Bối cảnh:** Vendor gửi vé đề nghị dùng email và lịch sử tham dự để quảng cáo khóa học của họ.

**Yêu cầu:** Viết mục đích bên gửi và bên nhận. Phân tích vì sao không thể dựa vào approval giao vé, điều kiện review và lựa chọn phương án không dùng tiếp.

*Gợi ý:* Vai trò pháp lý, purpose độc lập, căn cứ, notice, quyền, contract và giới hạn field.

### Bài tập 3 — SDK gửi hashed email

**Bối cảnh:** SDK tuyên bố chỉ gửi `SHA256(email)`, `deviceId` và URL bài học, cho rằng đây không còn là dữ liệu cá nhân.

**Yêu cầu:** Xác định recipient, dữ liệu thực tế, khả năng liên kết, mục đích nhận, căn cứ/điều kiện, biện pháp hạn chế và test network.

*Gợi ý:* Hash không tự chứng minh vô danh; endpoint client có thể chạy trước backend.

### Bài tập 4 — Đối tác AI muốn full profile

**Bối cảnh:** Nhóm Learning muốn gửi toàn bộ tiến độ, điểm, email và ghi chú hỗ trợ cho công cụ AI để “cải thiện học tập”.

**Yêu cầu:** Phân rã inference/training/monitoring purposes, xác định dữ liệu cần, review vendor, PIA/DPIA screening và thiết kế data contract.

*Gợi ý:* Ưu tiên feature set tối thiểu, dữ liệu tổng hợp hoặc xử lý tại nguồn; không chấp nhận mục đích mơ hồ.

### Bài tập 5 — Nhà cung cấp thay subprocessor

**Bối cảnh:** Email provider thay nhà thầu phụ phân phối thư và mở quyền support từ vùng mới.

**Yêu cầu:** Xác định những dữ kiện phải thu thập, role review, trigger thông báo/contract và điều kiện để tiếp tục hoạt động.

*Gợi ý:* Xem hợp đồng, vùng xử lý, dữ liệu, onward transfer, quyền truy cập và luật hiện hành.

### Bài tập 6 — Gửi nhầm file chứa dữ liệu

**Bối cảnh:** Nhân viên gửi CSV chứa email, ngày sinh và điểm học cho một địa chỉ ngoài tổ chức.

**Yêu cầu:** Trình bày cách xác định recipient thực, phạm vi dữ liệu, containment, đánh giá tác động cá nhân, nghĩa vụ liên quan và bằng chứng khắc phục.

*Gợi ý:* Không hứa “đã thu hồi” khi không kiểm chứng, tránh tạo thêm bản sao khi điều tra.

### Bài tập 7 — Yêu cầu xóa và vendor chậm phản hồi

**Bối cảnh:** Người dùng yêu cầu xóa dữ liệu không còn cần. CRM đã xóa nhưng analytics vendor chỉ xác nhận đã nhận yêu cầu, chưa xử lý.

**Yêu cầu:** Thiết kế workflow và trạng thái tracking, nêu các trường hợp retention ngoại lệ và cách trả lời trung thực.

*Gợi ý:* `ACKNOWLEDGED` khác `ACTION_VERIFIED`; xóa theo scope và nghĩa vụ, không suy toàn bộ hoàn tất.

### Bài tập 8 — Bảng xếp hạng bị công khai

**Bối cảnh:** Dashboard điểm học từng giới hạn giáo viên nhưng dev bật public link để phụ huynh tiện xem; link chứa tên và điểm của tất cả học viên trong lớp.

**Yêu cầu:** Xác định recipient có thể nhận, mục đích mới, rủi ro đối với trẻ em, cách giảm field và kiểm soát truy cập.

*Gợi ý:* URL khó đoán không thay object authorization; cân nhắc báo cáo riêng theo từng chủ thể.

### Bài tập 9 — Thiết kế policy gate cho sender

**Bối cảnh:** Service gửi vé nhận `recipientId`, `recipientUrl`, `payload` trực tiếp từ request và gửi nguyên entity nếu policy cho phép `SEND`.

**Yêu cầu:** Đề xuất kiến trúc server-side allowlist, typed DTO, object scope, purpose, tenant và test không gửi field thừa.

*Gợi ý:* Không tin dynamic URL, không coi `PERMIT` là quyền serialize tất cả trường, kiểm tra retry.

### Bài tập 10 — Chấm điểm trưởng thành quản trị chia sẻ

**Bối cảnh:** 100% vendor có NDA nhưng 30% endpoint outbound không nằm trong registry; chưa có quy trình subprocessor và các yêu cầu xóa không được đối soát.

**Yêu cầu:** Đề xuất tối thiểu năm KPI/evidence ưu tiên, phân công RACI và kế hoạch xử lý luồng ngoài danh sách.

*Gợi ý:* Đo network và rights fulfillment thật, không chỉ số hợp đồng đã ký.

## 30. Checklist trước khi dữ liệu cá nhân được chia sẻ

- [ ] Đã xác định **mục đích gửi và mục đích bên nhận** riêng, cụ thể, có owner.
- [ ] Đã xác định recipient thực tế: pháp nhân, dịch vụ, endpoint hoặc nhóm có quyền truy cập.
- [ ] Phân biệt vai trò pháp lý theo hoạt động và luật áp dụng, không suy từ chữ vendor.
- [ ] Có danh mục bên nhận trực tiếp, subprocessor, hệ thống nội bộ và nơi có thể công khai.
- [ ] Đã xem SDK/browser/mobile, ETL, warehouse, logs, backup và remote support.
- [ ] Có purpose-to-field mapping và field allowlist riêng cho mỗi recipient.
- [ ] Bản ghi/tenant/sự kiện được giới hạn đúng nhóm chủ thể và nhiệm vụ.
- [ ] Có nguồn tin cậy xác thực sender, recipient và resource; không tin URL client gửi.
- [ ] Hợp đồng/thỏa thuận/chỉ dẫn đã được đánh giá đúng vai trò và điều kiện cần áp dụng.
- [ ] Vai trò bên nhận có mục đích độc lập hay chỉ xử lý theo chỉ dẫn đã được làm rõ.
- [ ] Nếu có independent use, đã đánh giá riêng mục đích, căn cứ, notice, quyền và rủi ro.
- [ ] Căn cứ và các điều kiện pháp lý liên quan đến việc chia sẻ đã được review.
- [ ] Privacy notice/thông tin tại điểm thu phản ánh bên nhận hoặc nhóm bên nhận theo nghĩa vụ.
- [ ] Consent/preference khi cần có phạm vi, bằng chứng, hiệu lực và đường rút tương ứng.
- [ ] Dữ liệu nhạy cảm, trẻ em, suy luận và nguy cơ tái nhận diện được xem xét riêng.
- [ ] Quốc gia/vùng xử lý, quyền hỗ trợ từ xa, onward transfer và subprocessor đã được kiểm kê.
- [ ] Có screening PIA/DPIA hoặc đánh giá tương ứng theo luật và rủi ro khi cần.
- [ ] Dữ liệu ra ngoài qua DTO/projection, không serialize nguyên entity mặc định.
- [ ] SDK và endpoints outbound có network/egress monitoring và đúng allowed recipients.
- [ ] Policy theo recipient có version, owner, approver, trạng thái, hiệu lực và trigger review.
- [ ] `DRAFT`, `PENDING`, `REVIEW_REQUIRED` không được coi là `PERMIT`.
- [ ] Có kiểm thử field thừa, recipient sai, tenant khác, bulk export và policy hết hạn.
- [ ] Worker/queue/retry kiểm tra điều kiện còn hiệu lực tại thời điểm sử dụng khi cần.
- [ ] Quyền truy cập vendor/service account được giới hạn theo scope và thu hồi khi kết thúc.
- [ ] Có retention/disposition và điều kiện xóa/trả dữ liệu của từng recipient.
- [ ] DSAR/rights workflow biết recipient nào đang giữ bản sao và cách theo dõi kết quả.
- [ ] ACK vendor không bị coi là hoàn thành quyền khi hành động còn chưa thực hiện.
- [ ] Backup/restore và subprocessor có cơ chế không tái mở xử lý đã kết thúc.
- [ ] Có quy trình xử lý gửi nhầm, public disclosure hoặc chia sẻ sai purpose.
- [ ] Audit và evidence đủ giải trình nhưng không lưu full payload PII không cần thiết.
- [ ] Khi vendor, trường, mục đích, region hoặc quyền dùng tiếp thay đổi, có review trước khi mở rộng.
- [ ] Không dùng NDA, notice, HTTPS hoặc một ô `APPROVED` đơn lẻ thay mọi kiểm soát.

## 31. Tổng kết

1. **Xác định người nhận phải dựa vào luồng dữ liệu thực**, không chỉ danh sách vendor trên hợp đồng. Người nhận có thể là service, SDK, đối tác, nhà thầu phụ, nhân viên có quyền, hoặc người xem đường dẫn công khai.
2. **Người nhận và mục đích nhận là hai chiều độc lập**. Một tổ chức nhận email để gửi vé không tự được quyền dùng email để tiếp thị hoặc huấn luyện mô hình.
3. **Vai trò pháp lý phải xác định theo hoạt động và luật áp dụng**, không theo nhãn partner/vendor/affiliate; các nghĩa vụ có thể khác giữa controller, processor, joint arrangements và subprocessor.
4. **Chia sẻ tối thiểu theo recipient**: chỉ trường, bản ghi, thời điểm và thời hạn cần cho công việc cụ thể; authz, data contract và DTO phải bảo đảm điều đó.
5. **Minh bạch và điều kiện xử lý phải khớp hệ thống**; notice hay consent ở một mục đích không cấp quyền cho mọi bên nhận hoặc mọi mục đích mới.
6. **Chia sẻ không kết thúc khi HTTP trả 200**: cần theo dõi onward use, quyền chủ thể, retention, subprocessor, thay đổi vùng và thu hồi khi kết thúc.
7. **Control phải có bằng chứng** từ network, payload, policy registry, quyền truy cập và xác minh việc sửa/xóa; không chỉ phê duyệt trên giấy.
8. **Khi recipient hoặc mục đích thay đổi, phải review lại** trong phạm vi luật và rủi ro, đặc biệt với dữ liệu nhạy cảm, trẻ em, AI và công khai rộng.

> **Câu hỏi design review cuối bài:** “Dữ liệu này có thể tới **những người và hệ thống nào kể cả recipient gián tiếp**, họ được phép nhận **chính xác trường nào để làm gì**, có thể dùng tiếp/chuyển tiếp ra sao, giữ đến khi nào, và **bằng chứng nào** cho thấy điều đó đúng trong code, network, hợp đồng, logs và quy trình thực hiện quyền?”
