# Mẫu hồ sơ DPIA cho dự án Java

## 1. DPIA trả lời những câu hỏi gì trong dự án Java?

Một nhóm phát triển ứng dụng Java/Spring Boot muốn bổ sung chức năng hỗ trợ khách hàng. Dịch vụ tiếp nhận tên, email liên hệ, nội dung yêu cầu và có thể chuyển phiếu đến một nhà cung cấp bên ngoài. Từng thành phần chạy tốt, nhưng điều đó chưa chứng minh cách xử lý dữ liệu phù hợp: trường nào thật sự cần, ai được xem, dữ liệu đi qua đâu, lưu bao lâu, nhà cung cấp có xử lý đúng mục đích và hậu quả gì xảy ra nếu nội dung phiếu bị lộ?

**DPIA (Data Protection Impact Assessment)** là quy trình đánh giá tác động của hoạt động xử lý dữ liệu cá nhân đối với quyền và lợi ích của cá nhân, xác định rủi ro, lựa chọn biện pháp giảm rủi ro và ghi nhận quyết định. **PIA (Privacy Impact Assessment)** là thuật ngữ rộng hơn được sử dụng trong nhiều khuôn khổ; cách gọi, phạm vi và nghĩa vụ lập hồ sơ có thể khác nhau theo luật hoặc tổ chức.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chương **DPIA và PIA** gắn trực tiếp với toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích → tối thiểu hóa thu thập → thông báo minh bạch → kiểm soát chia sẻ và truy cập → lưu giữ và xóa → đáp ứng quyền của chủ thể dữ liệu → rà soát khi thay đổi**. DPIA là công cụ hỗ trợ Privacy by Design, giúp nhóm dự án đưa quyết định bảo vệ dữ liệu vào kiến trúc và kế hoạch triển khai.

Bài này cung cấp một **mẫu hồ sơ thực hành cho dự án Java**, có thể sao chép và điều chỉnh, cùng một ví dụ minh họa về Spring Boot. Đây là mẫu kỹ thuật/đào tạo; nó **không tự động thay thế biểu mẫu, quy trình thẩm định hoặc yêu cầu nộp hồ sơ theo bất kỳ quy định pháp luật cụ thể nào**. Pháp chế và đầu mối bảo vệ dữ liệu phải xác định biểu mẫu, điều kiện bắt buộc, thời hạn và thẩm quyền áp dụng cho tổ chức.

### Kết quả học tập

Sau bài học, bạn có thể:

- Xác định khi nào dự án Java nên được sàng lọc để thực hiện DPIA và cách ghi căn cứ.
- Lập bản đồ luồng dữ liệu qua Controller, Service, Database, queue, log, cache, backup và nhà cung cấp.
- Điền một mẫu DPIA với thông tin mục đích, dữ liệu, vai trò, thời hạn, quyền truy cập, chuyển giao và quyền của cá nhân.
- Đánh giá rủi ro đối với con người, lập kế hoạch xử lý và ghi rủi ro tồn dư.
- Liên kết kết luận DPIA với thay đổi code, cấu hình, kiểm thử và bằng chứng nghiệm thu.
- Tổ chức rà soát, phê duyệt và cập nhật DPIA khi hệ thống thay đổi.

## 2. Khi nào cần sàng lọc hoặc thực hiện DPIA?

Việc một dự án sử dụng Java hay Spring Boot **không tự tạo ra nghĩa vụ DPIA**. Điều cần xem xét là bản chất, phạm vi, mục đích và rủi ro của hoạt động xử lý dữ liệu.

Những dấu hiệu đáng sàng lọc gồm:

| Dấu hiệu | Câu hỏi cần đặt |
| --- | --- |
| Xử lý dữ liệu có tính nhạy cảm hoặc dữ liệu trẻ em | Hậu quả nếu bị tiết lộ hoặc dùng sai mục đích là gì? |
| Thu thập/giám sát hành vi trên quy mô lớn | Có thể theo dõi hoặc suy luận thông tin riêng tư của từng cá nhân không? |
| Kết hợp nhiều nguồn dữ liệu | Việc liên kết có tạo thông tin mới hoặc khả năng tái nhận diện ngoài kỳ vọng không? |
| Profiling, chấm điểm hoặc quyết định tự động | Kết quả có thể ảnh hưởng đáng kể tới cá nhân, và họ có cơ chế giải thích/đối soát không? |
| Công nghệ mới hoặc phương pháp xử lý chưa kiểm chứng | Có loại dữ liệu hoặc rủi ro mới nào phát sinh? |
| Chia sẻ cho nhiều đơn vị, nhà cung cấp hoặc chuyển dữ liệu qua biên giới | Vai trò xử lý, mục đích riêng, giới hạn sử dụng và khả năng xóa có rõ không? |
| Dữ liệu được lưu dài hạn hoặc được dùng cho mục đích thứ cấp | Có vượt quá thời gian và mục đích ban đầu không? |
| Thay đổi lớn về API, lưu trữ hoặc quyền truy cập | Một nhóm người dùng mới có thể xem hoặc xuất dữ liệu không? |

**Quy trình sàng lọc:** mô tả hoạt động xử lý → rà soát yêu cầu pháp luật và chính sách → nhận diện dấu hiệu rủi ro → quyết định cần DPIA chính thức, đánh giá tương đương hay giải trình vì sao chưa cần → lưu quyết định cùng người phê duyệt và thời điểm xem xét lại.

Không mặc nhiên kết luận một dự án rủi ro thấp chỉ vì lượng người dùng hiện tại nhỏ. Dữ liệu cực kỳ nhạy cảm hoặc tác động nghiêm trọng tới một nhóm ít người vẫn có thể cần đánh giá sâu. Ngược lại, không phải ứng dụng nào có email liên hệ cũng luôn cần cùng một quy trình mức cao.

## 3. Xác định ranh giới đánh giá và người chịu trách nhiệm

Trước khi điền hồ sơ, cần thống nhất **đơn vị đánh giá**: một tính năng, một luồng xử lý, một sản phẩm hay một thay đổi trong hệ thống hiện tại. Đặt ranh giới quá hẹp dễ bỏ sót các hệ thống downstream; đặt quá rộng gây khó chỉ ra hành động và chủ sở hữu cụ thể.

Với một dự án Java, nên lập danh sách:

- Dịch vụ Java và API liên quan, cùng mục đích xử lý tại từng service.
- Cơ sở dữ liệu, search index, cache, object storage, event bus và hệ thống phân tích.
- Giao diện web/mobile, công cụ hỗ trợ, hệ thống quản trị và bản xuất.
- Nhà cung cấp, tích hợp ngoài, nhà thầu phụ, bên nhận dữ liệu.
- Nơi đặt hệ thống, vùng lưu trữ, điểm chuyển dữ liệu và sao lưu.
- Những dữ liệu hệ thống **nhận, tạo, suy luận, thay đổi, chia sẻ và xóa**.

Một trách nhiệm mẫu:

| Vai trò | Việc cần thực hiện |
| --- | --- |
| Product Owner / Business Owner | Mô tả mục đích, tính cần thiết, lợi ích, phạm vi dữ liệu, trường hợp sử dụng |
| Tech Lead / Java Architect | Vẽ luồng dữ liệu, mô tả kiến trúc và kiểm soát kỹ thuật |
| Data Owner | Xác nhận nguồn dữ liệu, loại trường, quyền truy cập, retention và bên nhận |
| Security Engineer | Phân tích kịch bản rủi ro, kiểm soát truy cập, mã hóa, giám sát và bằng chứng kiểm thử |
| Privacy/DPO hoặc đầu mối phụ trách | Đánh giá rủi ro đối với cá nhân, minh bạch, quyền dữ liệu và chất lượng hồ sơ |
| Legal / Compliance | Xác định nghĩa vụ áp dụng, căn cứ xử lý, yêu cầu đặc thù và điều kiện tham vấn |
| Vendor/Procurement Owner | Đánh giá hợp đồng, bên xử lý, nhà thầu phụ và cam kết xóa dữ liệu |
| Người có thẩm quyền phê duyệt | Quyết định mở triển khai, bổ sung kiểm soát, chấp nhận/chuyển cấp rủi ro tồn dư theo quy trình |

Một người có thể kiêm nhiệm tùy quy mô tổ chức, nhưng không được bỏ trống trách nhiệm kiểm tra độc lập đối với thay đổi có rủi ro cao.

## 4. Cấu trúc một hồ sơ DPIA có thể dùng được

Một hồ sơ thực hành nên gồm các phần:

1. **Thông tin quản trị và trạng thái đánh giá:** mã hồ sơ, dự án, phiên bản, người sở hữu, phạm vi, thời điểm.
2. **Mục đích, tính cần thiết, căn cứ:** mỗi mục đích gắn với nhóm dữ liệu và thao tác.
3. **Sơ đồ luồng và danh mục dữ liệu:** từ nguồn đến nơi lưu, bên nhận và các bản sao.
4. **Chủ thể dữ liệu, quy mô và yếu tố nhạy cảm:** người dùng, trẻ em, nhân viên, khách hàng, đối tượng dễ bị tổn thương nếu có.
5. **Tính tương xứng và phương án ít xâm nhập:** dữ liệu có thực sự cần? Có thể dùng trạng thái/giá trị tổng hợp không?
6. **Cơ chế minh bạch và quyền của cá nhân:** thông báo, lựa chọn, yêu cầu truy cập/sửa/xóa và ngoại lệ.
7. **Rủi ro và biện pháp:** kịch bản, tác hại, khả năng xảy ra, kiểm soát, chủ sở hữu, mức rủi ro tồn dư.
8. **Bằng chứng triển khai và kế hoạch hành động:** link yêu cầu, thay đổi code, test, hợp đồng, quy trình.
9. **Quyết định, phê duyệt và lịch rà soát:** điều kiện trước phát hành, phần còn mở, mốc đánh giá lại.

Các phần này có thể được bổ sung trường khi luật, chính sách công ty hoặc loại dịch vụ yêu cầu. Một sơ đồ kiến trúc hoặc bảng test **chưa phải một DPIA hoàn chỉnh** nếu thiếu đánh giá tác động đối với người dùng và quyết định quản trị.

## 5. Mẫu hồ sơ DPIA điền trực tiếp

Sao chép mẫu dưới đây thành hồ sơ riêng cho **từng phạm vi xử lý đã xác định**. Các mục trong dấu ngoặc vuông là chỗ cần thay bằng dữ liệu đã xác minh; không giữ nguyên chúng trong hồ sơ được phê duyệt.

### Phần A — Thông tin chung

| Trường | Thông tin cần điền |
| --- | --- |
| Mã DPIA / phiên bản | [DPIA-ID] / [v1.0] |
| Tên dự án / hệ thống | [Tên hệ thống Java / tính năng] |
| Mô tả ngắn | [Vấn đề cần giải quyết và người dùng] |
| Phạm vi | [Các xử lý / module / API / bên nhận nằm trong đánh giá] |
| Ngoài phạm vi | [Phần nào đã có hồ sơ khác; dẫn chiếu rõ] |
| Đơn vị quyết định mục đích | [Tên tổ chức và vai trò theo hoạt động thực tế] |
| Các bên xử lý / bên nhận | [Tên, vai trò, hợp đồng / phụ lục tương ứng] |
| Người sở hữu nghiệp vụ | [Vai trò hoặc tên người phụ trách nội bộ] |
| Người sở hữu kỹ thuật | [Vai trò và nhóm phụ trách] |
| Đầu mối bảo vệ dữ liệu | [Vai trò / nhóm] |
| Trạng thái | [Draft / In review / Approved with actions / Approved / Reassessment required] |
| Ngày tạo, ngày cập nhật | [YYYY-MM-DD] |
| Mốc dự kiến phát hành | [YYYY-MM-DD] |
| Hồ sơ / quyết định liên quan | [Risk register, policy, kiến trúc, hợp đồng, kết quả review] |

### Phần B — Mục đích và căn cứ xử lý

| ID mục đích | Mục đích cụ thể | Tập dữ liệu cần | Nhóm cá nhân | Căn cứ/nghĩa vụ áp dụng | Có cách ít dữ liệu hơn? |
| --- | --- | --- | --- | --- | --- |
| P-01 | [Ví dụ: tạo và xử lý phiếu hỗ trợ] | [Tên hiển thị, email, nội dung yêu cầu] | [Người dùng] | [Xác định với pháp chế] | [Dùng ID thay email trong xử lý nội bộ] |
| P-02 | [Ví dụ: phát hiện truy cập trái phép] | [ActorRef, action, outcome, timestamp] | [Người dùng/nhân viên] | [Xác định với pháp chế] | [Không ghi body của request] |

Mỗi dòng phải trả lời câu hỏi **vì sao cần trường này, trong hành động này**. Không dùng các cụm chung chung như “nâng cao trải nghiệm”, “cho tương lai” hoặc “phục vụ AI” mà không xác định cách xử lý và lợi ích thực tế.

### Phần C — Danh mục trường dữ liệu

| Dữ liệu | Nguồn | Mức nhận diện / nhạy cảm | Thu thập hay phát sinh? | Trường nào cần hiển thị? | Retention / điểm bắt đầu | Hạn chế đặc biệt |
| --- | --- | --- | --- | --- | --- | --- |
| [Ví dụ: contactEmail] | [Người dùng] | [Nhận diện trực tiếp] | [Thu thập] | [Chỉ với người hỗ trợ có quyền] | [Theo chính sách được duyệt] | [Mask trên danh sách] |
| [Ví dụ: caseId] | [Ứng dụng] | [Có thể liên kết tới cá nhân] | [Phát sinh] | [Phục vụ xử lý phiếu] | [Theo vòng đời phiếu] | [Không dùng làm ID công khai đoán được] |
| [Ví dụ: messageBody] | [Người dùng] | [Có thể chứa dữ liệu nhạy cảm không định trước] | [Thu thập] | [Chỉ người xử lý] | [Có hạn và quy tắc xóa] | [Không log hoặc gửi analytics] |

Với các ô chưa xác định, ghi **TBD + owner + hạn xác định**. Không dùng “không có rủi ro” thay cho dữ liệu chưa được kiểm kê. Cần tính đến **dữ liệu dẫn xuất** như điểm rủi ro, phân khúc, trạng thái xác minh và lịch sử thao tác, vì chúng cũng có thể liên kết tới cá nhân.

### Phần D — Luồng xử lý, lưu trữ và chia sẻ

Ghi ít nhất các luồng sau: người dùng → API → service → database; service → queue/consumer; service → bên thứ ba; application → log/APM; database → backup; database → export; người dùng → quy trình thực hiện quyền; dữ liệu → kết thúc thời hạn lưu giữ.

| Luồng | Bên gửi → bên nhận | Trường dữ liệu | Mục đích | Vị trí / quyền truy cập | Biện pháp bảo vệ | Quy tắc xóa |
| --- | --- | --- | --- | --- | --- | --- |
| F-01 | [Client → API] | [Trường tối thiểu] | [P-01] | [Vùng triển khai] | [TLS, authentication, validation] | [Không lưu ở gateway nếu không cần] |
| F-02 | [API → DB] | [Danh sách trường] | [P-01] | [Vùng/cluster] | [Encryption, RBAC] | [Retention job] |
| F-03 | [Service → Vendor] | [Trường được phép] | [Mục đích] | [Địa điểm/bên nhận] | [Hợp đồng, scope, mã hóa] | [Vendor deletion procedure] |
| F-04 | [Service → Log/APM] | [Mã sự kiện/ID hạn chế] | [P-02] | [Log platform] | [Redaction, hạn truy cập] | [TTL log] |

Không chỉ mô tả lưu trữ chính; nhiều sự cố quyền riêng tư xuất phát từ **log, bản xuất, công cụ phân tích, cache và sao lưu**, nơi chính sách thường không được áp đồng bộ.

### Phần E — Quyền riêng tư và tính tương xứng

Điền câu trả lời cùng bằng chứng:

1. Người dùng được thông báo **những loại dữ liệu nào, mục đích gì, bên nhận nào, thời hạn nào**? [URL hoặc tài liệu]
2. Trường nào có thể bỏ, che hoặc thay bằng mã tham chiếu / trạng thái? [Phân tích]
3. Có dữ liệu trẻ em, dữ liệu đặc biệt nhạy cảm hoặc nhóm dễ bị tổn thương không? [Có/Không/Chưa rõ + căn cứ]
4. Mọi mục đích mới có được đánh giá tách biệt với mục đích thu thập ban đầu không? [Cơ chế]
5. Người dùng thực hiện quyền truy cập, sửa, xóa, rút lại đồng ý hoặc quyền khác theo luật áp dụng bằng cách nào? [Đầu mối/luồng]
6. Trường hợp phải giữ dữ liệu do nghĩa vụ hợp lệ được xử lý, hạn chế truy cập và giải thích ra sao? [Quy trình]
7. Nhà cung cấp có dùng dữ liệu cho mục đích riêng hoặc chuyển cho bên khác không? [Hợp đồng/đánh giá]
8. Có phương án xử lý ít xâm nhập hơn nhưng vẫn đạt mục đích không? [Vì sao chọn/bỏ]

### Phần F — Bảng rủi ro và kế hoạch biện pháp

| Risk ID | Kịch bản và dữ liệu | Tác hại có thể đến với cá nhân | Khả năng | Mức hậu quả | Biện pháp | Chủ sở hữu | Rủi ro tồn dư | Bằng chứng |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | [Ví dụ: API lộ nội dung phiếu cho tenant khác] | [Tiết lộ thông tin riêng tư] | [1–5] | [1–5] | [Tenant isolation, field policy, test] | [Role] | [Theo đánh giá] | [Link test] |
| R-02 | [Ví dụ: request body bị log] | [Lộ nội dung nhạy cảm trong hệ thống log] | [1–5] | [1–5] | [Redaction/allowlist] | [Role] | [Theo đánh giá] | [Log audit] |

Mỗi rủi ro cần mô tả rõ **nguyên nhân → sự kiện → tác hại tới con người → biện pháp → điều kiện nghiệm thu**. Không chỉ ghi “data leak: high” vì không đủ để quyết định thay đổi kiến trúc.

### Phần G — Quyết định và theo dõi

| Mục | Điền |
| --- | --- |
| Rủi ro tồn dư đáng kể | [Danh sách Risk ID và lý do] |
| Hành động phải hoàn thành trước phát hành | [Action ID / owner / deadline] |
| Hành động theo dõi sau phát hành | [Action ID / owner / kiểm tra hiệu lực] |
| Cần tham vấn hoặc chuyển cấp? | [Căn cứ, cấp có thẩm quyền, quyết định] |
| Người rà soát độc lập | [Role / ngày / kết luận] |
| Người chấp thuận | [Role / ngày / điều kiện] |
| Kết luận trạng thái | [Không cho phát hành / Cho phát hành có điều kiện / Đạt yêu cầu] |
| Ngày rà soát tiếp | [Ngày hoặc trigger sự kiện] |

Đây là **mẫu một hồ sơ có thể điền**, không phải chữ ký phê duyệt mặc định. Nếu còn rủi ro nghiêm trọng chưa có kiểm soát, không chỉ chuyển trạng thái sang Approved để đáp ứng tiến độ.

## 6. Ví dụ điền mẫu: ứng dụng hỗ trợ học viên viết bằng Java

Xét một **hệ thống giả định** tên **EduCare Support**, sử dụng Java 21, Spring Boot, PostgreSQL, Redis và hàng đợi sự kiện. Người dùng tạo phiếu hỗ trợ; nhân viên hỗ trợ được phân công xem và trả lời; hệ thống gửi thông báo đến email. Một số nội dung do người dùng nhập có thể chứa thông tin riêng tư.

**Mục đích P-01:** tiếp nhận và xử lý yêu cầu. **Mục đích P-02:** giám sát truy cập sai quyền. Giả sử có một dịch vụ gửi email bên ngoài cần nhận địa chỉ email và nội dung thông báo tối thiểu. Các con số, vai trò và quyết định trong ví dụ chỉ phục vụ học tập, chưa đại diện cho chính sách của một tổ chức thực tế.

### 6.1. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    U[Học viên / phụ huynh] -->|TLS| API[Spring Boot REST API]
    API --> AUTH[AuthN + AuthZ theo phiếu/tenant]
    AUTH --> S[Ticket Service]
    S --> DB[(PostgreSQL: ticket)]
    S --> Q[Queue: event tối thiểu]
    Q --> N[Notification Service]
    N --> V[Email vendor]
    API -.-> LOG[Security audit: mã sự kiện]
    S -.-> CACHE[(Redis: cache ngắn hạn)]
    DB --> BACKUP[Backup có hạn lưu]
    DB --> DELETE[Job retention / xóa]
    DELETE --> BACKUP
~~~

**Đọc sơ đồ:** đường DB → backup tạo một bản sao có vòng đời riêng; đường queue → email vendor là chia sẻ sang bên nhận. Các mũi tên không tự bảo đảm tính hợp pháp; mỗi luồng cần chính sách, phân quyền, hạn lưu và trách nhiệm xác minh thực tế.

### 6.2. Danh mục dữ liệu ví dụ

| Trường | Mục đích | Lộ diện cho ai | Thiết kế giảm rủi ro |
| --- | --- | --- | --- |
| ticketId | Tra cứu và liên kết phiếu | Người gửi, người xử lý có quyền | ID khó đoán; luôn kiểm tra quyền bản ghi |
| requesterRef | Liên kết phiếu với tài khoản | Backend, người xử lý có quyền hạn chế | Không gửi sang vendor nếu không cần |
| contactEmail | Gửi phản hồi/nhận tin | Dịch vụ thông báo và người xử lý liên quan | Không đưa vào analytics; masking khi hiển thị danh sách |
| subject | Hiển thị tiêu đề phiếu | Người gửi và người xử lý | Giới hạn độ dài, hướng dẫn không nhập dữ liệu nhạy cảm |
| messageBody | Xử lý nội dung yêu cầu | Người gửi và người xử lý được phân công | Không log request/response body; tránh đưa toàn bộ nội dung vào email |
| status | Theo dõi trạng thái phiếu | Những người có quyền liên quan | Không dùng làm kết luận tự động nhạy cảm |
| action/outcome/timestamp | Giải trình thao tác | Nhóm điều tra được ủy quyền | Log trường tối thiểu, retention riêng |

Ví dụ chính sách lưu giữ cần ghi thành quyết định cụ thể, chẳng hạn: **xóa phiếu sau khoảng thời gian đã phê duyệt tính từ lúc đóng phiếu**, trừ khi còn nghĩa vụ hợp lệ hoặc yêu cầu bảo toàn có phạm vi. Không tự chọn 30, 90 hoặc 365 ngày như một mốc “đúng luật” áp dụng cho mọi dự án. Thời hạn của cache, audit log, backup và vendor cần được lập riêng.

## 7. Phân tích tính cần thiết và phương án thay thế

Một DPIA hữu ích không chỉ liệt kê các kiểm soát hiện tại mà phải đặt câu hỏi **có cách ít xâm nhập hơn không?**

| Quyết định | Phương án ban đầu | Phương án giảm dữ liệu | Lý do |
| --- | --- | --- | --- |
| Tạo phiếu | Bắt nhập họ tên, số điện thoại, giấy tờ và email | Chỉ yêu cầu kênh liên lạc cần thiết và nội dung phiếu | Tránh thu thêm các trường không phục vụ hỗ trợ |
| Thống kê sản phẩm | Lưu từng hành động gắn tài khoản | Đếm tổng số phiếu theo loại và ngày | Trả lời nhu cầu thống kê mà không tạo lịch sử hành vi cá nhân |
| Tìm kiếm | Index toàn bộ nội dung cùng metadata | Chỉ index trường cần và kiểm soát tìm kiếm theo quyền | Giảm một bản sao nhạy cảm dễ bị truy vấn ngoài phạm vi |
| Gửi email | Gửi toàn bộ messageBody | Chỉ gửi thông báo “có phản hồi mới” và link đăng nhập | Hạn chế lộ nội dung trong inbox và nhà cung cấp |
| Log lỗi | Log mọi request body | Log mã sự kiện, correlation ID, mã lỗi | Không tạo kho thứ hai chứa nội dung riêng tư |
| Xuất CSV | Xuất toàn bộ phiếu và email | Xuất báo cáo tổng hợp theo quyền | Giảm rủi ro chia sẻ và lưu thêm bản sao |

Nếu phương án ít dữ liệu không đạt mục đích, hồ sơ phải ghi **vì sao**, cùng biện pháp bù đắp. Không chỉ tick “data minimization = yes” khi API vẫn trả toàn bộ đối tượng ORM.

## 8. Đánh giá rủi ro đối với cá nhân

Rủi ro quyền riêng tư là nguy cơ một hoạt động xử lý gây tác hại tới **người có dữ liệu**, không chỉ là rủi ro ứng dụng bị tấn công hoặc phạt vi phạm. Các tác hại có thể gồm tiết lộ đời tư, mất kiểm soát dữ liệu, bị quấy rối, lừa đảo, phân biệt đối xử, quyết định sai ảnh hưởng quyền lợi hoặc không thể thực hiện quyền hợp lệ.

### 8.1. Cách chấm điểm đơn giản để thảo luận

Một tổ chức có thể chọn thang 1–5:

| Điểm | Khả năng xảy ra | Hậu quả đối với cá nhân |
| --- | --- | --- |
| 1 | Hiếm, nhiều kiểm soát hữu hiệu | Bất tiện nhỏ, tác động ngắn hạn |
| 2 | Khó xảy ra nhưng vẫn khả thi | Ảnh hưởng hạn chế, dễ phục hồi |
| 3 | Có thể xảy ra trong điều kiện thực tế | Lộ thông tin hoặc mất quyền kiểm soát đáng kể |
| 4 | Có khả năng đáng kể hoặc dấu hiệu yếu | Tổn hại nghiêm trọng, khó khắc phục |
| 5 | Rất dễ xảy ra hoặc đã có nhiều bằng chứng | Tổn hại rất nghiêm trọng / kéo dài đối với cá nhân |

Ví dụ tính **điểm thảo luận = khả năng × hậu quả**, sau đó đánh giá mức ưu tiên theo ngưỡng được tổ chức phê duyệt. Đây **không phải phương pháp pháp lý hay công thức khách quan bắt buộc**. Không dùng điểm nhân đơn thuần để hạ thấp một tác hại rất nghiêm trọng chỉ vì xác suất được ước lượng nhỏ. Cần xét nhóm dễ tổn thương, tính không thể đảo ngược và độ tin cậy của dữ liệu đầu vào.

### 8.2. Risk register minh họa

| Risk ID | Kịch bản | Tác động lên cá nhân | Trước kiểm soát (K × H) | Kiểm soát và bằng chứng cần có | Sau kiểm soát (ước lượng) |
| --- | --- | --- | --- | --- | --- |
| R-01 | IDOR: sửa ticketId xem phiếu người khác | Tiết lộ nội dung cá nhân | 4 × 4 = 16 | Tenant/owner/assignment check ở service, test âm | 2 × 4 = 8 |
| R-02 | APM/log thu toàn bộ messageBody | Lộ nội dung qua nhóm vận hành và nhà cung cấp | 4 × 4 = 16 | Chặn logging body, redaction, rà soát thực tế | 2 × 4 = 8 |
| R-03 | Email gửi toàn bộ nội dung phiếu | Tiết lộ qua inbox, màn hình khóa, vendor | 4 × 3 = 12 | Chỉ gửi thông báo tối thiểu + link đăng nhập | 2 × 3 = 6 |
| R-04 | DB xóa phiếu nhưng backup có bản hết hạn quay lại | Tiếp tục lưu dữ liệu ngoài mục đích | 3 × 3 = 9 | Backup TTL, xử lý hậu restore, đối soát | 2 × 3 = 6 |
| R-05 | Vendor dùng dữ liệu cho mục đích riêng | Theo dõi và chia sẻ ngoài mong đợi | 3 × 4 = 12 | Hợp đồng, hạn mục đích, kiểm chứng dữ liệu gửi | 2 × 4 = 8 |

**Các điểm số này hoàn toàn giả định.** Kịch bản R-01 cần kiểm thử thật với nhiều actor, tenant và phiếu; R-02 cần kiểm tra config và đầu ra log; R-05 cần đánh giá vendor và dữ liệu được chia sẻ. Không ghi “rủi ro sau = thấp” trước khi biện pháp được triển khai và hiệu lực được xác minh.

### 8.3. Từ risk register đến hành động

| Action ID | Từ rủi ro | Hành động | Owner | Bằng chứng nghiệm thu |
| --- | --- | --- | --- | --- |
| A-01 | R-01 | Thêm quyền theo tenant, chủ phiếu và người được phân công | Java Tech Lead | API authorization integration tests |
| A-02 | R-02 | Tắt request/response body logging và lọc telemetry | Platform/Security | Mẫu log thử nghiệm không chứa nội dung |
| A-03 | R-03 | Thiết kế mẫu email tối thiểu | Product/Notification owner | Test email và review nội dung |
| A-04 | R-04 | Thiết lập retention job và quy trình hậu restore | DBA/Platform | Báo cáo job, kiểm tra bản hết hạn sau restore |
| A-05 | R-05 | Rà soát hợp đồng, nhà thầu phụ và cấu hình vendor | Privacy/Vendor owner | Quyết định vendor review, data flow được xác nhận |

Một hành động có thể vừa giảm xác suất xảy ra, vừa giảm quy mô tác hại. Cần mô tả **chứng cứ** thay vì chỉ dựa trên việc một ticket được chuyển sang trạng thái Done.

## 9. Liên kết DPIA với kiến trúc Java/Spring Boot

### 9.1. Ranh giới dữ liệu trong ứng dụng

Điển hình, đường đi là:

~~~text
HTTP request -> Controller -> Input DTO -> Validation
             -> Application Service -> Authorization
             -> Repository -> Database
             -> Output DTO -> HTTP response

                      -> Domain event -> Queue -> Other service
                      -> Audit event (fields allowlist)
~~~

Mỗi ranh giới cần câu trả lời:

- **Controller:** nhận trường nào, có giới hạn kích thước và lọc dữ liệu ngoài dự kiến không?
- **Service:** người gọi có quyền trên **bản ghi và trường dữ liệu** không?
- **Repository:** query có giới hạn tenant/owner và chỉ chọn cột cần thiết không?
- **Response mapper:** có trả một DTO theo allowlist, tránh serialize cả entity không?
- **Event publisher:** phát những trường nào, consumer nào được phép nhận?
- **Logging:** có vô tình đưa body, header Authorization, số giấy tờ hoặc email vào log không?
- **Retention:** khi xóa ở DB, index/cache/backup/consumer được xử lý thế nào?

### 9.2. Ví dụ Java: DTO tối thiểu và quyền tại server

~~~java
// Ví dụ khái niệm với Java record và Spring service.
// Các interface TicketRepository, Policy và exception
// được triển khai phù hợp với hệ thống thực tế.

public record TicketSummary(
    String ticketId,
    String subject,
    String status
) {}

public record CallerContext(
    String actorId,
    String tenantId
) {}

@Service
public class TicketQueryService {
    private final TicketRepository repo;
    private final TicketAccessPolicy policy;

    public TicketQueryService(
        TicketRepository repo,
        TicketAccessPolicy policy
    ) {
        this.repo = repo;
        this.policy = policy;
    }

    public TicketSummary getSummary(CallerContext caller, String ticketId) {
        // Tenant lấy từ principal đáng tin, không lấy từ request body.
        Ticket ticket = repo.findByTenantAndId(
            caller.tenantId(), ticketId
        ).orElseThrow(NotFoundException::new);

        if (!policy.canReadTicket(caller, ticket)) {
            // Hợp đồng API có thể dùng 404 để hạn chế dò tồn tại bản ghi.
            throw new NotFoundException();
        }

        // Không trả requesterEmail, messageBody, nội dung nội bộ.
        return new TicketSummary(
            ticket.getId(),
            ticket.getSubject(),
            ticket.getStatus()
        );
    }
}
~~~

Mã trên minh họa **kiểm soát quyền theo đối tượng và giảm dữ liệu ở response**, nhưng không đủ để tuyên bố DPIA đạt yêu cầu. Hệ thống còn cần quyền theo trường nếu có mức quyền khác nhau, bảo vệ các query/export khác, bảo mật kết nối, retention, audit, kiểm thử và đánh giá bên nhận.

Nếu endpoint chỉ cần subject/status, có thể tối ưu truy vấn để repository trả đúng projection thay vì tải messageBody về memory. **Không lấy toàn bộ entity chỉ vì dễ viết code** nếu kiến trúc cho phép hạn chế ngay tại nguồn.

### 9.3. Ví dụ Java: API ghi chỉ chấp nhận trường được phép

~~~java
// Request cho hành động cụ thể, thay vì bind trực tiếp vào JPA Entity.
public record UpdateTicketStatusRequest(
    @NotBlank String status
) {}

@RestController
@RequestMapping("/api/tickets")
public class TicketController {
    private final TicketCommandService commands;

    public TicketController(TicketCommandService commands) {
        this.commands = commands;
    }

    @PatchMapping("/{id}/status")
    public ResponseEntity<Void> changeStatus(
        @PathVariable String id,
        @Valid @RequestBody UpdateTicketStatusRequest request,
        Authentication authentication
    ) {
        // Lấy actor/tenant từ security principal đã xác minh.
        CallerContext caller = trustedCallerResolver.from(authentication);
        commands.changeStatus(caller, id, request.status());
        return ResponseEntity.noContent().build();
    }
}
~~~

Đây là **khung mã**: các biến phụ thuộc như trustedCallerResolver và TicketCommandService phải được khai báo/cấu hình đúng. Ở production, nên cấu hình JSON deserialization từ chối thuộc tính không được phép (hoặc validate exact keys) để không âm thầm chấp nhận một request có thêm **tenantId, role hoặc ownerId**. Service phải kiểm tra policy, trạng thái chuyển đổi hợp lệ và tính nhất quán khi commit; Bean Validation không thay thế authorization.

**Tránh mass assignment:** không dùng entityManager.merge(requestBody) hoặc ObjectMapper chuyển request tự do thành entity có nhiều trường nhạy cảm. Quyền ghi phải đi theo **action cụ thể** và allowlist trường của action đó.

## 10. Privacy controls đưa vào hồ sơ như thế nào?

Liên kết mỗi biện pháp với **rủi ro, cấu hình/đoạn triển khai và bằng chứng**.

| Biện pháp | Áp dụng trong dự án Java | Bằng chứng phù hợp |
| --- | --- | --- |
| Tối thiểu hóa dữ liệu | DTO cho request/response, repository projection, danh sách event field | API contract, schema review, test response |
| Quyền theo mục đích/bản ghi/trường | Spring Security + policy tại service, kiểm tra tenant và assignment | Authorization matrix, integration test, audit deny |
| Mã hóa khi truyền và lưu | TLS, mã hóa volume/DB/object, quản lý khóa | Cấu hình hệ thống, báo cáo kiểm tra quyền khóa |
| Giảm rò rỉ log | Không ghi body/token; sự kiện audit allowlist; filter APM | Mẫu log đã kiểm tra, cấu hình, test |
| Quản lý secrets | Secret manager và quyền tối thiểu, xoay khóa | Quy trình xoay, policy IAM, kiểm tra không có secret trong repo |
| Phân tách môi trường | Dữ liệu giả/đã biến đổi ở dev/test, kiểm soát đường dữ liệu | Chính sách test data, cấu hình môi trường |
| Retention/xóa | Job có lịch, TTL cache, lifecycle backup và purge ở vendor | Kết quả job, biên bản đối soát, drill restore |
| Quyền chủ thể dữ liệu | Endpoint/workflow truy cập, sửa, xóa và xác nhận kết quả theo luật | Ticket quy trình, test, mẫu phản hồi |
| Quản lý bên thứ ba | DPA/điều khoản phù hợp, danh sách subprocessor, giới hạn mục đích | Vendor assessment, hợp đồng, hồ sơ chia sẻ |
| Phát hiện và ứng phó | Alert truy cập trái quyền, runbook sự cố dữ liệu | Kết quả diễn tập, audit log, biên bản xử lý |

**Tính đúng đắn của biện pháp cần kiểm chứng.** Ghi “TLS enabled” trong DPIA không cho biết cache, vendor hoặc bản xuất có bị lộ không. Ghi “encrypted” không thay thế quyền đọc trường sau khi dữ liệu được giải mã.

### 10.1. Không để log trở thành kho dữ liệu thứ hai

Ví dụ sự kiện audit nên có dạng:

~~~json
{
  "eventType": "ticket.view",
  "actorRef": "support-182",
  "ticketRef": "ticket-42",
  "purposeCode": "SUPPORT_CASE",
  "outcome": "allowed",
  "occurredAt": "2026-11-30T03:00:00Z"
}
~~~

Không ghi email, nội dung phiếu, password, access token hoặc toàn bộ request/response vào audit log để “tiện điều tra”. Các mã tham chiếu trong ví dụ vẫn có thể liên kết tới người; cần phân quyền, thời hạn lưu và kiểm soát chia sẻ tương ứng.

### 10.2. Retention là quyết định nghiệp vụ và kỹ thuật

Với một phiếu hỗ trợ, hãy định nghĩa:

1. **Retention trigger:** từ thời điểm đóng phiếu, hủy tài khoản, giải quyết vụ việc hay mốc nào khác?
2. **Retention period:** theo nghĩa vụ và mục đích được phê duyệt, không tự chọn ngẫu nhiên.
3. **Đường xóa:** database → search index → cache → export → queue/consumer → backup → vendor.
4. **Ngoại lệ:** tranh chấp hoặc bảo toàn có căn cứ, phạm vi hẹp, người phê duyệt, lịch rà soát.
5. **Chứng cứ:** job hoàn thành, số bản ghi, kho đã xử lý và rủi ro còn tồn tại; tránh lưu lại payload đã xóa.

Trong Java, job định kỳ có thể hỗ trợ thực thi nhưng không tự chứng minh mọi bản sao đã xóa. Cần có chiến lược nhất quán khi job lỗi, retry, restore từ backup và thay đổi chính sách.

~~~java
// Khung minh họa: lịch xóa phải dùng policy và cutoff tin cậy.
@Component
public class TicketRetentionJob {
    private final RetentionService retention;

    public TicketRetentionJob(RetentionService retention) {
        this.retention = retention;
    }

    @Scheduled(cron = "0 0 3 * * *", zone = "UTC")
    public void run() {
        // Service phân nhóm đối tượng, kiểm tra legal hold,
        // xử lý theo batch và đối soát các kho liên quan.
        retention.purgeExpiredTickets();
    }
}
~~~

Không coi scheduler là đủ: phải kiểm tra phân quyền của service account, tính lặp an toàn, ghi nhận lỗi, lịch backup, thời hạn nhà cung cấp và đối soát mọi nơi có dữ liệu.

## 11. Minh bạch, lựa chọn và quyền của chủ thể dữ liệu

Trong hồ sơ DPIA, không chỉ ghi “đã có privacy policy” mà cần đối chiếu nội dung chính sách với **hành vi thực** của ứng dụng.

### Kiểm tra minh bạch

- Dịch vụ nói rõ dữ liệu thu thập là gì, cho mục đích nào và những ai có thể nhận?
- Từng mục đích thứ cấp, như analytics, profiling hoặc quảng cáo, có được xác định rõ và có căn cứ/lựa chọn tương ứng không?
- Chính sách có phản ánh dữ liệu **suy luận hoặc phát sinh**, không chỉ trường người dùng chủ động nhập?
- Có nêu nguyên tắc retention và cách thực hiện quyền của cá nhân theo quy định áp dụng?
- Nếu có dữ liệu trẻ em hoặc người cần bảo vệ đặc biệt, ngôn ngữ và quy trình có phù hợp không?

### Ma trận xử lý yêu cầu

| Loại yêu cầu | Hệ thống Java cần làm gì? | Rủi ro cần đánh giá |
| --- | --- | --- |
| Truy cập | Tìm dữ liệu liên quan trong phạm vi hợp lệ, xác minh người yêu cầu phù hợp | Có thể lộ dữ liệu của người khác trong cùng phiếu |
| Chỉnh sửa | Xác nhận và cập nhật nguồn; lan truyền thay đổi tới consumer nếu cần | Tính nhất quán và lịch sử chỉnh sửa không đúng mục đích |
| Xóa | Xác định bản ghi/các bản sao; đối chiếu nghĩa vụ giữ hợp lệ; thực thi và đối soát | Xóa thiếu ở backup/vendor hoặc xóa chứng cứ có nghĩa vụ giữ |
| Rút lại đồng ý | Ngừng hoạt động dựa vào sự đồng ý trong phạm vi thích hợp | SDK/server-to-server vẫn gửi sự kiện |
| Hạn chế hoặc phản đối | Kiểm tra căn cứ và áp trạng thái xử lý phù hợp | Một service không nhận được tín hiệu hạn chế |
| Giải thích/quyết định tự động khi áp dụng | Cung cấp thông tin phù hợp và cơ chế đánh giá lại | Không thể truy nguyên đầu vào/phiên bản mô hình |

Không có một quy tắc toàn cầu rằng mọi yêu cầu xóa đều phải xóa ngay mọi dấu vết bất kể nghĩa vụ lưu giữ. Quy trình phải áp dụng đúng luật liên quan, ghi nhận căn cứ cho ngoại lệ và hạn chế tiếp tục sử dụng dữ liệu trong trường hợp cần giữ.

## 12. Đánh giá bên thứ ba, chuyển giao và sao lưu

Một dịch vụ Spring Boot có thể chỉ thấy API gửi email, nhưng dòng dữ liệu thực tế còn liên quan hạ tầng vendor, log của họ, bản sao và nhà thầu phụ. Hồ sơ phải xác định:

- Bên nào quyết định mục đích/phương tiện; bên nào xử lý theo chỉ dẫn; có mục đích riêng của bên ngoài không.
- Danh sách trường dữ liệu thực nhận, kể cả metadata từ request và nội dung email.
- Nơi xử lý/lưu trữ, chuyển qua khu vực pháp lý nào, những nghĩa vụ áp dụng khi chuyển dữ liệu.
- Hợp đồng, quyền sử dụng, kiểm soát nhà thầu phụ, thông báo sự cố, khả năng xóa và bằng chứng xóa.
- Thời hạn lưu ở vendor, backup của vendor, bảng phân tích và dữ liệu dẫn xuất.
- Quy trình hỗ trợ khi người dùng yêu cầu truy cập, sửa, xóa hoặc khi chấm dứt hợp đồng.

Tài liệu API của vendor không đủ để xác nhận mọi trường họ nhận. Nên kiểm tra request thực tế tại môi trường thử nghiệm, cấu hình SDK, proxy, log, các event nền và đồng bộ server-to-server.

**Backup** cũng là một nhánh DPIA: dữ liệu cũ có thể được khôi phục sau khi đã xóa ở production. Tài liệu cần nêu cách áp lại retention và trạng thái xóa sau restore, thời hạn bản sao, quyền truy cập và khả năng kiểm chứng.

## 13. Bằng chứng kỹ thuật và cách gắn với Git/CI

Hồ sơ DPIA có giá trị khi mỗi biện pháp quan trọng dẫn tới **bằng chứng có thể kiểm tra**, không phải chỉ lời hứa sẽ triển khai.

| Loại bằng chứng | Ví dụ | Lưu ý |
| --- | --- | --- |
| Tài liệu kiến trúc | Sơ đồ luồng, bản đồ dữ liệu và trust boundary | Dùng phiên bản trùng với bản phát hành |
| Contract | OpenAPI, JSON schema, DTO, event schema | Chứng minh trường nào được phép phát |
| Quyền truy cập | Policy matrix, integration tests với các vai trò/tenant | Có cả trường hợp từ chối |
| Cấu hình | TLS, encryption, cache, retention, secrets | Không chia sẻ giá trị secret trong hồ sơ |
| Logs/telemetry | Mẫu log đã được kiểm duyệt | Bảo đảm không chứa dữ liệu thật không cần |
| Test kết thúc vòng đời | Deletion job results, post-restore tests | Kiểm tra bản sao, không chỉ DB chính |
| Nhà cung cấp | Vendor assessment và hợp đồng theo quyền truy cập phù hợp | Ghi owner, ngày rà soát và phạm vi |
| Sự cố/diễn tập | Runbook, biên bản tabletop, kết quả drill | Tách dữ liệu test khỏi chứng cứ nhạy cảm |
| Phê duyệt | Quyết định và điều kiện chấp thuận | Rõ ai chịu trách nhiệm với phần còn mở |

Không sao chép thông tin cá nhân thật vào comment của pull request hoặc tệp DPIA công khai. Đường dẫn đến chứng cứ cần kiểm soát quyền truy cập, trạng thái phiên bản và vòng đời lưu trữ.

### 13.1. Bộ kiểm thử tối thiểu cho dự án Java

1. **Unauthorized actor:** gọi API ticket bằng người dùng khác → không nhận dữ liệu.
2. **Cross-tenant ID:** thay ticketId của tenant khác → bị chặn tại server.
3. **Field projection:** thêm trường nhạy cảm mới vào entity → response cũ không tự xuất trường đó.
4. **Mass assignment:** gửi ownerId, tenantId, role trong body không đúng contract → bị từ chối, không có thay đổi.
5. **Search/export:** thử lọc, đếm và xuất phiếu ngoài phạm vi → bị kiểm soát.
6. **Logs:** gửi nội dung giả chứa chuỗi đánh dấu nhạy cảm → không xuất hiện trong log, APM và crash report.
7. **Retention:** tạo dữ liệu test đã hết hạn → job xóa theo đúng chính sách và có bằng chứng.
8. **Restore:** khôi phục backup thử nghiệm → dữ liệu đã quá hạn hoặc đã xóa hợp lệ không được đưa lại vào phục vụ.
9. **Vendor payload:** giả lập gửi email → chỉ những trường cần cho thông báo được chuyển.
10. **Privacy requests:** yêu cầu truy cập/sửa/xóa hợp lệ → quy trình kiểm tra quyền, các bản sao và phản hồi hoạt động.

Không dùng API test chỉ kiểm tra HTTP 200 để chứng minh field-level authorization. Tối thiểu phải có **positive test** và **negative test** với dữ liệu giả và danh tính khác nhau.

### 13.2. Mã kiểm thử tích hợp minh họa

~~~java
// Khung test Java/Spring MVC minh họa ý tưởng:
// actor không có quyền không được nhận dữ liệu.

@Test
void anotherTenantCannotReadTicket() throws Exception {
    mockMvc.perform(
        get("/api/tickets/ticket-of-other-tenant")
            .with(user("member-of-tenant-A"))
    )
    .andExpect(status().isNotFound())
    .andExpect(content().string(""));
}

@Test
void authorizedSummaryDoesNotLeakSensitiveFields() throws Exception {
    mockMvc.perform(
        get("/api/tickets/allowed-ticket")
            .with(user("authorized-member"))
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject").exists())
    .andExpect(jsonPath("$.messageBody").doesNotExist())
    .andExpect(jsonPath("$.requesterEmail").doesNotExist());
}
~~~

Đây là đoạn **test minh họa**; dự án thực cần thiết lập Spring Security test, MockMvc, principal/tenant đáng tin, fixture và policy mock hoặc data integration thật. Test phải kiểm tra điều kiện phân công và tenant ở server, không chỉ tên user trong request test. Kỳ vọng 403 hoặc 404 cần nhất quán với hợp đồng API và cách tránh dò sự tồn tại của đối tượng.

## 14. Quản lý những rủi ro chưa thể loại bỏ

Không phải DPIA nào cũng kết luận mức rủi ro bằng không. Ví dụ có thể còn nguy cơ người dùng tự nhập dữ liệu nhạy cảm vào ô nội dung tự do, hoặc dữ liệu đã chuyển tới hộp thư của người nhận không thể thu hồi hoàn toàn.

Trong hồ sơ cần phân biệt:

- **Rủi ro vốn có:** giả định chưa áp biện pháp kiểm soát.
- **Biện pháp dự kiến:** đã đưa vào kế hoạch nhưng chưa triển khai.
- **Biện pháp đã triển khai:** có bằng chứng ở môi trường liên quan.
- **Rủi ro tồn dư:** mức rủi ro sau biện pháp thực sự hữu hiệu, cùng bất định còn lại.
- **Quyết định quản trị:** cho phép triển khai, triển khai có điều kiện, hoãn, thay đổi thiết kế hoặc chuyển cấp/tham vấn theo yêu cầu áp dụng.

Không được tự động xem “có Encryption + RBAC” là đã giảm mọi rủi ro xuống thấp. Ví dụ RBAC không giải quyết việc người dùng đã được cấp quyền nhưng export quá nhiều dữ liệu; mã hóa không xóa được bản sao đã gửi nhầm đến người nhận.

Khi luật áp dụng yêu cầu tham vấn cơ quan có thẩm quyền hoặc không cho phép tiếp tục xử lý trong tình huống rủi ro cao chưa được giảm phù hợp, phải thực hiện đúng quy trình trước khi triển khai. Bài học này không xác định thay các ngưỡng pháp lý cụ thể.

## 15. Quy trình phê duyệt và rà soát DPIA

~~~mermaid
flowchart TD
    A[Đề xuất tính năng Java] --> B[Sàng lọc nhu cầu DPIA]
    B --> C{Cần đánh giá sâu?}
    C -->|Không| D[Ghi quyết định + trigger rà soát]
    C -->|Có| E[Lập bản đồ dữ liệu và mục đích]
    E --> F[Đánh giá cần thiết, tương xứng và rủi ro]
    F --> G[Chọn biện pháp, owner, bằng chứng]
    G --> H[Triển khai và test trong dự án]
    H --> I{Rủi ro tồn dư phù hợp và được phê duyệt?}
    I -->|Không| J[Thiết kế lại / chuyển cấp / tham vấn]
    J --> F
    I -->|Có| K[Phê duyệt theo thẩm quyền]
    K --> L[Phát hành + giám sát]
    L --> M[Thay đổi mục đích / dữ liệu / bên nhận / công nghệ?]
    M -->|Có| E
    M -->|Không| N[Rà soát định kỳ]
    N --> M
~~~

**Các trigger cần rà soát lại** gồm:

- Thêm loại dữ liệu hoặc trường mới như ngày sinh, giấy tờ, vị trí, thông tin sức khỏe.
- Chuyển từ tổng hợp sang tracking người dùng cá nhân hoặc profiling.
- Dùng AI để phân loại, chấm điểm hoặc đưa ra quyết định có tác động lớn.
- Mở API cho vai trò, tenant, nhà cung cấp hoặc quốc gia mới.
- Thêm SDK, analytics, monitoring hoặc vendor có thể nhận dữ liệu.
- Kéo dài thời hạn lưu hoặc thay mục đích xử lý.
- Tăng mạnh số người có dữ liệu được xử lý hoặc mở rộng sang trẻ em.
- Sự cố dữ liệu, phát hiện mới từ kiểm thử hoặc kết quả kiểm toán.
- Thay đổi nghĩa vụ pháp lý áp dụng hoặc chính sách nội bộ.

Hồ sơ cần có **phiên bản, ngày thay đổi, người phụ trách và quyết định**. Một DPIA được ký từ năm trước không tự bảo đảm tính năng mới thêm tuần này đã được đánh giá.

## 16. Những lỗi thường gặp khi làm DPIA cho Java

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ mô tả database schema | Bỏ sót các mục đích, dòng dữ liệu và bản sao | Bổ sung DFD qua API, queue, logs, cache, backup, vendor |
| Sao chép một mẫu rồi điền “đã tuân thủ” cho mọi ô | Không có bằng chứng để ra quyết định | Gắn rủi ro với kiểm soát, test và owner |
| Chỉ đánh giá lỗ hổng hacker | Bỏ qua theo dõi quá mức, chia sẻ sai mục đích, quyết định bất lợi | Phân tích tác hại tới cá nhân ở từng kịch bản |
| Gắn mọi dữ liệu vào “legitimate interests” hoặc “consent” tùy tiện | Căn cứ và nghĩa vụ không được xác lập đúng | Pháp chế xác định theo từng mục đích và quy định áp dụng |
| Chỉ đánh giá production database | Bỏ qua bản sao và môi trường phụ | Kiểm kê log, APM, test, exports, caches, backups |
| Đặt retention=forever vì “phục vụ kiểm toán” | Rủi ro lưu giữ vượt mục đích | Phê duyệt thời hạn theo loại dữ liệu và cơ chế xóa |
| Coi hashing là ẩn danh hoàn toàn | Dữ liệu vẫn có thể liên kết lại | Phân tích khả năng tái nhận diện và bảo vệ mã giả |
| Ghi “vendor certified” là đủ | Không rõ dữ liệu thực nhận và mục đích riêng | Đánh giá hợp đồng, luồng và khả năng xóa thực tế |
| Ký phê duyệt trước khi test kiểm soát | Rủi ro tồn dư được đánh giá quá lạc quan | Phê duyệt có điều kiện và bằng chứng nghiệm thu |
| Không cập nhật khi code đổi | Hồ sơ mô tả kiến trúc đã lỗi thời | Đặt trigger DPIA review trong quy trình change management |

## 17. Checklist trước khi phát hành

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Phạm vi | Đã định nghĩa tính năng, hệ thống và đường dữ liệu, kể cả những phần ngoài phạm vi có dẫn chiếu |
| Sàng lọc | Quyết định DPIA hoặc không DPIA có căn cứ, người duyệt và mốc rà soát |
| Mục đích | Mỗi nhóm trường có mục đích cụ thể, căn cứ và người sở hữu |
| Tối thiểu hóa | Có phân tích phương án ít dữ liệu hơn và lý do chọn thiết kế |
| DFD | Phản ánh đúng Controller/Service/DB/cache/log/queue/backup/vendor |
| Nhóm cá nhân | Đã xác định dữ liệu trẻ em hoặc nhóm cần bảo vệ đặc biệt nếu liên quan |
| Phân quyền | Có quyền theo tenant, object, field và action; kiểm thử negative |
| Bảo mật | TLS, mã hóa, quản lý khóa/secret, log allowlist và phân tách môi trường |
| Retention | Có trigger, thời hạn, ngoại lệ, job xóa và cơ chế hậu restore |
| Chia sẻ | Đã kiểm tra vai trò vendor, điều kiện hợp đồng, nơi xử lý và xóa |
| Minh bạch | Thông báo, lựa chọn và quy trình quyền chủ thể dữ liệu phản ánh hoạt động thực tế |
| Rủi ro | Có risk register mô tả tác hại, kiểm soát, chủ sở hữu và rủi ro tồn dư |
| Bằng chứng | PR, cấu hình và kết quả kiểm thử liên kết với hành động trong DPIA |
| Phê duyệt | Người có thẩm quyền xem rủi ro còn lại và quyết định có điều kiện rõ |
| Giám sát | Có owner, chỉ số, cảnh báo và trigger đánh giá lại |

## 18. Ghi nhớ

- **Mẫu DPIA cho Java là hồ sơ ra quyết định về hoạt động xử lý dữ liệu**, không chỉ là danh sách annotation, cấu hình hoặc tiêu chuẩn bảo mật.
- **Bắt đầu từ mục đích và tác hại tới cá nhân.** Sau đó mới lựa chọn trường dữ liệu, kiến trúc, biện pháp kiểm soát và cách chứng minh.
- **Dữ liệu đi xa hơn entity và database.** REST/GraphQL, queue, logs, cache, backup, export và nhà cung cấp đều cần được mô tả.
- **Tối thiểu hóa phải có dấu vết kỹ thuật:** DTO allowlist, quyền theo tenant/bản ghi/trường, giới hạn retention và test các đường dữ liệu phụ.
- **Risk register cần rủi ro trước/sau, biện pháp, owner và bằng chứng.** Không đánh dấu rủi ro đã được giải quyết khi chưa kiểm chứng kiểm soát.
- **DPIA là tài liệu sống của Privacy by Design:** rà soát khi thay đổi dữ liệu, mục đích, công nghệ, bên nhận hoặc nghĩa vụ; phối hợp minh bạch, chia sẻ, lưu giữ/xóa và quyền của chủ thể dữ liệu.
