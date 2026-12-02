# Theo dõi thay đổi dịch vụ

**Chương:** Bên xử lý và bên thứ ba  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến minh bạch, thực hiện quyền, Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một dịch vụ gửi email của LearnHub ban đầu chỉ nhận địa chỉ nhận và mẫu thông báo để gửi thư xác nhận tài khoản. Sau vài tháng, nhà cung cấp cập nhật SDK: ngoài email, SDK mới gửi thêm ID thiết bị, IP, tên khóa đang học và event hành vi. Cùng lúc, nhà cung cấp thêm một công ty phụ trách xử lý log ở quốc gia khác. Đội kỹ thuật thấy chức năng gửi thư vẫn hoạt động bình thường, SLA không đổi, nên nâng phiên bản theo lịch.

**Dịch vụ vẫn chạy tốt, nhưng cách dữ liệu cá nhân đi qua bên xử lý đã thay đổi.** Câu hỏi không chỉ là “API còn chạy không?” mà còn là “ai đang nhận dữ liệu, để làm gì, loại dữ liệu nào, ở đâu, giữ bao lâu, được chuyển tiếp cho ai và các quyền của cá nhân có còn thực hiện được không?”.

**Theo dõi thay đổi dịch vụ** trong quản trị bên xử lý và bên thứ ba là một quy trình liên tục để **phát hiện → ghi nhận → phân loại → đánh giá → quyết định → triển khai an toàn → xác minh thực tế → theo dõi và đóng thay đổi**. Nó không chỉ áp dụng khi ký hợp đồng mới. Một dịch vụ đã được duyệt năm trước có thể không còn đáp ứng cùng điều kiện khi thay đổi mục đích, nhà thầu phụ, API, lưu giữ, hạ tầng, quyền truy cập hoặc công nghệ AI.

> **Lưu ý phạm vi và pháp lý:** Các thuật ngữ *controller*, *processor*, *subprocessor*, *recipient*, *third party*, *transfer*, *DPIA* và nghĩa vụ thông báo/phê duyệt thay đổi có ý nghĩa cụ thể tùy luật áp dụng, hợp đồng và vai trò **theo hoạt động thực tế**. Bài đưa ra khung quản trị rủi ro thực hành, không khẳng định mọi thay đổi đều cần sự đồng ý của chủ thể, mọi subprocessor đều bị cấm hay có một thời hạn thông báo chung cho mọi quốc gia. Khi có điều kiện pháp lý bắt buộc, phải áp dụng quy định thực tế thay vì các ví dụ nội bộ trong bài.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **phê duyệt vendor một lần** không đủ để bảo vệ dữ liệu cá nhân xuyên suốt vòng đời dịch vụ.
2. Xây dựng **baseline về dịch vụ và luồng dữ liệu** để phát hiện điều gì đã thay đổi so với phạm vi được phép.
3. Phân biệt thay đổi **vận hành thông thường, thay đổi có ảnh hưởng riêng tư, thay đổi cần đánh giá pháp lý, thay đổi khẩn cấp và thay đổi không được phép**.
4. Theo dõi **subprocessor, địa điểm xử lý, người nhận, nhóm dữ liệu, mục đích, retention, quyền, bảo mật, AI, SDK/API và kết thúc dịch vụ**.
5. Kết nối **thông báo của nhà cung cấp, hợp đồng, audit, dữ liệu network, dependency manifest, release pipeline và bằng chứng thực thi**.
6. Thiết kế quy trình **đánh giá tác động, phê duyệt có điều kiện, chặn phát hành, triển khai và hậu kiểm** có Owner rõ.
7. Xây **service change register**, mẫu yêu cầu thay đổi, dữ liệu hợp đồng và tiêu chí kiểm thử.
8. Biết cách xử lý trường hợp **nhà cung cấp thay đổi mà không thông báo**, đổi khẩn cấp để vá sự cố hoặc phát hiện xử lý ngoài mục đích.
9. Phân tích tình huống LearnHub B2B/B2C, quyền cá nhân, dữ liệu AI và luồng chia sẻ nhiều bên.
10. Giải thích được **các giới hạn của việc dựa vào văn bản hợp đồng** và cách đo hiệu lực giám sát trong thực tế.

## 2. Vì sao cần theo dõi dịch vụ sau ngày phê duyệt?

Quy trình lựa chọn nhà cung cấp có thể kiểm tra một snapshot: dịch vụ, hợp đồng, mục đích, nơi lưu, các biện pháp bảo vệ và bên xử lý phụ **ở một thời điểm**. Tuy nhiên, dịch vụ công nghệ biến động liên tục.

| Thay đổi | Lúc ban đầu | Sau thay đổi | Rủi ro cần xét |
|---|---|---|---|
| SDK analytics | Gửi vài event tổng hợp. | Gửi device ID, raw URL và thời gian chi tiết. | Thu quá mức, theo dõi ngoài mục đích, notice sai. |
| Email delivery | Chỉ gửi email theo template. | Bật tính năng phân tích click mở thư. | Mục đích và dữ liệu hành vi mới. |
| Hosting | Xử lý trong khu vực đã đánh giá. | Thêm địa điểm lưu hoặc remote support mới. | Điều kiện chuyển dữ liệu và người có thể truy cập. |
| Nhà thầu phụ | Danh sách được duyệt. | Thêm đối tác xử lý log hoặc hỗ trợ. | Recipient mới, hợp đồng, điều kiện chỉ dẫn và quyền. |
| AI provider | Xử lý yêu cầu theo cấu hình cụ thể. | Thêm chính sách lưu prompt hay dùng cho model improvement. | Lưu ngoài kỳ vọng, huấn luyện ngoài mục đích. |
| Export API | Chỉ báo cáo completion. | Trả thêm ghi chú Support và điểm AI. | Tiết lộ sai người nhận/không tối thiểu. |
| Retention | Xóa bản tạm theo lịch. | Tăng thời hạn log và backup. | Dữ liệu tồn tại lâu hơn dự kiến. |
| Chính sách truy cập | Support theo ticket. | Bật truy cập admin vendor rộng. | Quyền thừa, khả năng lộ nhiều chủ thể. |

**Không thay đổi tên vendor** vẫn có thể tạo **hoạt động xử lý khác**. Ngược lại, thay đổi phiên bản patch sửa lỗi không tác động dữ liệu cá nhân có thể được đánh giá theo luồng nhẹ, dựa trên bằng chứng, thay vì quy trình phê duyệt toàn diện.

## 3. Phân biệt “service change”, “data processing change” và “incident”

| Khái niệm | Trọng tâm | Ví dụ | Quy trình cần kích hoạt |
|---|---|---|---|
| **Service change** | Đổi chức năng, hạ tầng, phiên bản, cấu hình hoặc nhà cung cấp. | SDK v3 → v4, chuyển endpoint. | Change management và kiểm thử dịch vụ. |
| **Processing change** | Đổi dữ liệu, mục đích, người nhận, phương tiện xử lý, thời hạn hoặc quyền liên quan. | Bổ sung IP, AI analytics, subprocessor. | Privacy/legal/data flow review tương ứng. |
| **Contractual change** | Đổi cam kết hoặc điều kiện giữa các bên. | Thời hạn thông báo, hỗ trợ quyền, điều khoản xử lý. | Legal/procurement/owner review. |
| **Security change** | Đổi biện pháp/risks an toàn. | Bỏ mã hóa một thành phần, đổi IAM, thay cấu hình log. | Security assessment và kiểm thử. |
| **Incident** | Sự kiện hoặc nghi ngờ không mong muốn ảnh hưởng bảo vệ dữ liệu. | Phát hiện vendor đã gửi hồ sơ sang endpoint ngoài scope. | Incident response và đánh giá nghĩa vụ theo luật. |

Một sự kiện có thể **nằm trong nhiều nhóm**: nhà cung cấp nâng SDK (service change) làm chuyển dữ liệu cho subprocessor mới (processing/contractual change), nếu đã xảy ra trái phạm vi có thể cần **đánh giá incident**, không đơn giản là “đổi cấu hình về cũ”.

**Không tự gọi mọi thay đổi thành vi phạm.** Điều quan trọng là có quy trình để quyết định **cái gì thực tế đã xảy ra**, vì sao, dữ liệu nào bị ảnh hưởng và việc tiếp tục có được phép hay không.

## 4. Baseline: phải biết trạng thái đã được phê duyệt

Không thể xác định “có thay đổi đáng kể” nếu không có **đường chuẩn hiện hành**. Baseline cần được ghi **theo hoạt động xử lý**, không chỉ theo tên sản phẩm SaaS.

### Baseline tối thiểu

| Nhóm thông tin | Cần ghi | Ví dụ giả định |
|---|---|---|
| **Service/contract** | Tên, Owner, ID hợp đồng, thời hạn, phiên bản. | Email delivery provider v2. |
| **Processing activity/purpose** | Tính năng, purpose, giới hạn tái sử dụng. | Gửi thông báo tài khoản/khóa đã đăng ký. |
| **Data subjects** | Ai bị ảnh hưởng? | Người học B2C, học viên chương trình B2B. |
| **Data fields/categories** | Tên trường, loại dữ liệu và độ nhạy. | Email đích, mẫu thư, thời hạn khóa. |
| **Data origin** | Hệ thống nguồn, mức tin cậy và đường biến đổi. | Notification Service. |
| **Recipients & legal roles** | Bên nhận chính, phụ, vai trò theo từng hoạt động. | Vendor và subprocessor đã được đánh giá. |
| **Locations/transfers** | Điểm xử lý/lưu, khu vực và truy cập từ xa khi liên quan. | Vùng hạ tầng đã thẩm định. |
| **Access/security** | Service principal, scope, bảo vệ truyền/lưu và audit. | API key chỉ gửi thông báo. |
| **Retention/deletion** | Dữ liệu sống, log, queue, backup, điều kiện kết thúc. | Theo lịch và hợp đồng được duyệt. |
| **Rights/incident** | Hỗ trợ xóa/sửa/truy xuất, đầu mối xử lý yêu cầu, thông báo sự cố. | Privacy contact và escalation. |
| **Evidence** | Tài liệu, test, DPA/đánh giá, policy và lần xác minh. | Change record và payload schema. |

**Baseline phải là sự thật có bằng chứng.** Một điều khoản “không thu dữ liệu bổ sung” trong hợp đồng chưa đủ nếu SDK đang thực tế gửi thêm IP, URL hoặc device identifier.

## 5. Các thay đổi có thể nhỏ về code nhưng lớn về quyền riêng tư

Kích thước pull request không phản ánh quy mô tác động lên người có dữ liệu.

### Nhóm 1 — Thay đổi dữ liệu

- Thu thêm trường định danh, định vị, thời gian truy cập, dữ liệu hành vi.
- Thêm **dữ liệu suy luận, điểm AI**, embeddings hoặc nhãn về người học.
- Nối dữ liệu từ nguồn mới: CRM, HR, ticket, thanh toán, hệ thống bên thứ ba.
- Đổi cách phân giải danh tính: email matching, account linking, cross-tenant.
- Chuyển từ tổng hợp sang **raw per-user events**.

### Nhóm 2 — Thay đổi mục đích và cách dùng

- Dùng log bảo mật để đo năng suất.
- Dùng nội dung ticket hỗ trợ để huấn luyện mô hình.
- Đổi từ nhắc khóa được phân công sang nhắm mục tiêu marketing.
- Bật tự động ra quyết định hoặc chia sẻ điểm suy luận cho quản lý.

### Nhóm 3 — Thay đổi recipient và nơi xử lý

- Nhà cung cấp thuê thêm subprocessor.
- Thêm địa điểm lưu, hỗ trợ từ xa, đường xử lý hoặc hệ thống sao lưu.
- Tích hợp đối tác khác hoặc cho vendor dùng dữ liệu vì mục đích riêng.
- Thay đổi quyền truy cập admin, đội Support nhà cung cấp hoặc tập người nhận báo cáo.

### Nhóm 4 — Thay đổi vòng đời và bảo vệ

- Tăng retention log, thay cơ chế xóa, kéo dài backup.
- Giảm mã hóa, thay cách quản lý khóa hoặc chuyển quyền sở hữu log.
- Đổi cơ chế xử lý yêu cầu sửa/xóa/quyền cá nhân.
- Thay phương thức truyền, xác thực, audit hoặc xuất dữ liệu.

**Các nhóm có thể chồng lấn.** Một phiên bản SDK có thể đồng thời thêm trường dữ liệu, bên nhận mới và retention mới.

## 6. Phân loại tác động theo thực tế, không theo nhãn “minor release”

Một nhà cung cấp gọi bản cập nhật là *patch*, *minor* hoặc *backward compatible* chỉ mô tả **một góc độ kỹ thuật**. Về riêng tư, cần xác định **điều gì đổi trong việc xử lý dữ liệu**.

| Phân loại minh họa | Điều kiện ví dụ | Hướng xử lý |
|---|---|---|
| **A — Không đổi xử lý dữ liệu** | Fix giao diện/quản lý tài nguyên, payload/recipient/retention/role không đổi và có bằng chứng. | Luồng kỹ thuật thông thường, lưu quyết định ngắn và regression test. |
| **B — Thay đổi có phạm vi giới hạn** | Đổi endpoint nhưng không đổi loại dữ liệu, vùng xử lý, người nhận hoặc mục đích; đã xác nhận. | Owner + kỹ thuật/Privacy xem phạm vi theo ma trận rủi ro, kiểm tra lại contract. |
| **C — Thay đổi privacy-relevant** | Thêm event, trường, subprocessor, nơi lưu, thời hạn hoặc quyền. | Đánh giá Data/Privacy/Security/Legal tương ứng trước kích hoạt. |
| **D — Tác động cao/không rõ điều kiện** | Xử lý dữ liệu nhạy cảm, dùng AI đánh giá cá nhân, kết hợp B2B/B2C, quyền quá rộng, transfer chưa xác minh. | Dừng bật luồng cho tới khi review chuyên sâu và các điều kiện bắt buộc đạt. |
| **E — Đã phát hiện xử lý ngoài phạm vi/sự cố nghi ngờ** | Data flow mới đang hoạt động trước khi được xem xét, dữ liệu đã gửi sai recipient. | Cô lập/containment theo quy trình, incident assessment song song với change review. |

**Đây là phân loại nội bộ minh họa, không phải nhãn mức rủi ro được pháp luật quy định**. Không thể đặt một thay đổi vào “A” chỉ vì vendor tự tuyên bố “no customer impact”; cần dữ liệu xác minh phù hợp.

### Ranh giới quan trọng

- **Change impact** khác **processing eligibility**: dù mức rủi ro thấp, một điều kiện pháp lý bắt buộc vẫn phải đáp ứng.
- **Không có PII mới** không bảo đảm không có thay đổi: cùng dữ liệu nhưng **recipient/mục đích/retention** đổi vẫn có thể đáng kể.
- **Không thấy event mới** không chứng minh vendor không thay đổi: có thể có xử lý backend hoặc nhà thầu phụ mà client không nhìn thấy.

## 7. Nguồn phát hiện thay đổi: không phụ thuộc một kênh thông báo

| Nguồn tín hiệu | Phát hiện tốt | Hạn chế cần biết |
|---|---|---|
| **Thông báo chính thức từ vendor** | Subprocessor, điều khoản, khu vực, chính sách và lịch triển khai. | Có thể đến muộn, thiếu chi tiết hoặc bị gửi vào email không ai theo dõi. |
| **Release notes/changelog** | SDK/API, tính năng, default, behavior breaking. | Có thể không mô tả data flow hoặc legal role. |
| **Dependency lockfile/SBOM** | Thay phiên bản SDK, thư viện, transitive package. | Không tự nói field nào được gửi cho ai. |
| **Network/payload inspection** | Trường/endpoint/recipient thực tế từ app hoặc service. | Không thấy tất cả xử lý backend của vendor. |
| **Cloud configuration/regions** | Khu vực, IAM, logging, bucket, data export. | Không chứng minh hợp đồng và điều kiện xử lý. |
| **Contract/DPA change feed** | Điều khoản, nghĩa vụ, thời hạn, subprocessor list. | Một tài liệu mới chưa chứng minh đã áp dụng vào production. |
| **Procurement/vendor inventory** | Thay nhà cung cấp/đơn vị nhận dịch vụ. | Có thể bỏ sót shadow SaaS hoặc thẻ mua cá nhân. |
| **Privacy request/incident feedback** | Hạn chế xóa, xử lý quyền, thời hạn, việc gửi nhầm. | Thường chỉ xuất hiện sau khi đã có tác động. |
| **Data catalog/lineage** | Producer/consumer, schema, bản sao mới. | Phụ thuộc chất lượng metadata và telemetry. |
| **Customer-facing notices** | Thay thông báo, mục đích và điều khoản công bố. | Văn bản có thể lệch xử lý thực tế nếu không đối soát. |

**Kênh chính thức và kiểm tra kỹ thuật bổ trợ nhau.** Không thể thay việc vendor thông báo subprocessor bằng packet capture, và không thể thay việc kiểm tra SDK gửi dữ liệu thật bằng một email “tuân thủ đầy đủ”.

## 8. Xác định Owner và nơi nhận thông báo thay đổi

Một thất bại thường gặp là email vendor gửi tới người ký hợp đồng đã chuyển bộ phận, trong khi kỹ sư cập nhật SDK mà không biết dữ liệu đang được xử lý ở đâu.

### Vai trò cần liên kết

- **Business/Service Owner:** xác định dịch vụ còn cần, mục đích và tác động nghiệp vụ.
- **Data Owner:** chịu trách nhiệm phạm vi dữ liệu, nhu cầu và người nhận theo quản trị tổ chức.
- **Engineering/Integration Owner:** biết phiên bản, luồng, SDK/API và điểm có thể thay đổi.
- **Security:** đánh giá quyền, kiểm soát an toàn và khả năng ứng phó.
- **Privacy/Legal:** xem vai trò pháp lý, mục đích, notice, điều kiện chia sẻ, transfer, PIA/DPIA.
- **Procurement/Vendor Manager:** nắm hợp đồng, nhà cung cấp và thông báo/subprocessor.
- **Operations/Support:** theo dõi sự cố và ảnh hưởng tới người dùng/quyền.
- **Approver có thẩm quyền:** quyết định bật/tạm dừng/thay thế theo phạm vi phê duyệt.

### Thiết kế nhận thông báo

1. Dùng **đầu mối nhóm/queue** có Owner dự phòng thay vì email cá nhân duy nhất.
2. Ghi **channel vendor**: portal, email, webhook, release feed, trang subprocessor, contract notice.
3. Gắn thông báo với **service ID và processing activity ID**, không chỉ tên thương mại.
4. Tạo **ticket/change record** có ngày nhận, ngày dự kiến hiệu lực, loại thay đổi và Owner.
5. Khi chưa đủ dữ liệu, gửi **yêu cầu làm rõ** thay vì tự đóng “đã nhận”.
6. Có cảnh báo nếu **sắp đến thời điểm hiệu lực nhưng điều kiện bắt buộc chưa giải quyết**.
7. Theo dõi **vendor đã triển khai trước lịch hay chưa**, không chỉ lịch thông báo.

**Không coi “đã đọc email” là “đã phê duyệt thay đổi”.** Mỗi bước có trạng thái và người chịu trách nhiệm riêng.

## 9. Sơ đồ vòng đời một thay đổi ở bên xử lý

~~~mermaid
flowchart TD
    A["Vendor notice / SDK diff / scan / audit / incident"] --> B["Tạo change record, nối service + activity baseline"]
    B --> C["So sánh loại dữ liệu, mục đích, recipient, nơi xử lý, quyền, retention"]
    C --> D{"Đã xảy ra ngoài phạm vi hay nghi sự cố?"}
    D -->|"Có"| E["Containment + Security/Privacy incident review"]
    D -->|"Không"| F{"Có ảnh hưởng xử lý dữ liệu cá nhân?"}
    F -->|"Không, có bằng chứng"| G["Lưu low-impact decision + kiểm thử kỹ thuật"]
    F -->|"Có hoặc chưa rõ"| H["Data/Privacy/Legal/Security đánh giá theo rủi ro"]
    H --> I{"Đủ điều kiện và kiểm soát?"}
    I -->|"Chưa"| J["Chặn bật / thu thập thông tin / đổi thiết kế hoặc vendor"]
    I -->|"Đủ"| K["Approve có phạm vi, cập nhật contract + data flow"]
    K --> L["Triển khai theo change/release plan"]
    G --> L
    L --> M["Đối soát payload/recipient/region/retention và rights"]
    M --> N{"Đúng baseline mới?"}
    N -->|"Không"| E
    N -->|"Có"| O["Đóng change, lưu evidence, theo dõi tiếp"]
    J --> H
    E --> P["Khắc phục và đánh giá lại trước tiếp tục"]
~~~

Điểm then chốt là **phân biệt “chưa rõ” và “đã an toàn”**. Nếu thiếu thông tin về subprocessor, retention hoặc cách dùng dữ liệu, không đánh dấu PASS chỉ vì vendor chưa trả lời.

## 10. Theo dõi subprocessor: danh sách động, không phải phụ lục bất biến

**Subprocessor** trong các bối cảnh pháp lý có khái niệm này thường là bên được processor thuê xử lý dữ liệu thay mặt controller trong chuỗi xử lý. Tuy nhiên vai trò của từng tổ chức phải được xác định theo **hoạt động và luật**, không tự suy từ tên “nhà thầu phụ”.

### Trường cần quan sát khi có bên xử lý phụ mới

| Trường | Tại sao quan trọng? |
|---|---|
| Tên pháp nhân/chức năng | Biết bên nhận thực tế và dịch vụ họ thực hiện. |
| Phần việc và mục đích | Bên mới xử lý email routing, log, support hay AI training? |
| Nhóm dữ liệu | Có dữ liệu cá nhân hoặc nhạy cảm, dữ liệu nhân viên/trẻ em không? |
| Vị trí xử lý/truy cập | Có thay đổi nơi lưu hoặc rủi ro transfer theo luật? |
| Thời hạn/backup | Bản sao mới tồn tại bao lâu, có hỗ trợ xóa? |
| Bên xử lý phụ tiếp theo | Có chuỗi nhiều tầng, quyền thay đổi tiếp không? |
| An toàn/quyền | Có kiểm soát theo yêu cầu, lộ dữ liệu, liên lạc sự cố? |
| Thời điểm hiệu lực | Khi nào dữ liệu bắt đầu đi qua bên mới? |
| Cơ chế thông báo/phê duyệt/phản đối | Hợp đồng và luật quy định nghĩa vụ nào? |
| Kế hoạch thay thế/rút dịch vụ | Nếu điều kiện không đáp ứng, có phương án nào hợp lệ? |

### Điểm pháp lý cần tránh nói quá mức

Có các khung pháp luật/hợp đồng **yêu cầu điều kiện cụ thể khi thuê processor phụ**, nhưng không nên nói “mọi thay đổi subprocessor đều phải được chủ thể dữ liệu ký đồng ý” hay “thông báo sau khi triển khai luôn đủ”. **Quyền chấp thuận hoặc phản đối, thời hạn và hậu quả phải theo hợp đồng và luật thực tế**; đối tượng phải thông báo có thể là bên tổ chức trong chuỗi, không tự đồng nhất với người học.

## 11. Thay đổi địa điểm xử lý, lưu trữ và truy cập từ xa

Một vendor có thể mở thêm hạ tầng mà không đổi URL API. Những điểm cần xác minh:

- **Region chứa dữ liệu chính** và nơi dự phòng/backup.
- **Region xử lý log/telemetry**, có thể khác nơi chứa dữ liệu chính.
- **Nhà thầu phụ hỗ trợ từ xa** có thể truy cập những trường nào.
- Dữ liệu khi **failover/disaster recovery** có chuyển nơi không.
- Bản sao **cache, queue, observability, AI inference** tồn tại ở đâu.
- Điều kiện **chuyển dữ liệu xuyên biên giới** theo luật áp dụng.
- Biện pháp bảo vệ thực tế, người nhận và điều khoản hợp đồng tương ứng.

**Không đồng nhất “dữ liệu ở region X” với “không ai ngoài X có thể truy cập”.** Truy cập hỗ trợ từ xa, hệ thống log hoặc nhà thầu phụ có thể tạo bối cảnh cần đánh giá. Ngược lại, không tự kết luận mọi kết nối xuyên biên giới là transfer theo cùng quy tắc; đầu mối pháp lý cần xem định nghĩa và tình huống.

## 12. Thay đổi purpose và việc dùng dữ liệu cho AI

Đây là nhóm thay đổi dễ bị bỏ qua nếu đội theo dõi chỉ nhìn **API compatibility**.

### Các câu hỏi bắt buộc trước khi bật AI feature

1. Dữ liệu nào được đưa vào **prompt, context, retrieval, embeddings hoặc training dataset**?
2. Provider có thể dùng đầu vào/đầu ra để **cải thiện mô hình hoặc mục đích riêng** không?
3. Có **human review** hoặc nhà thầu phụ nào được xem nội dung?
4. Bản ghi/embedding được lưu bao lâu, backup và xóa thế nào?
5. Output có gắn định danh, tạo **suy luận về năng lực/hành vi của người học** không?
6. Dữ liệu có bị dùng cho **mục đích khác** với mục đích thu ban đầu không?
7. Có thay đổi **căn cứ, minh bạch, lựa chọn và quyền** của chủ thể theo luật không?
8. Bên nhận output là chính học viên, Support hay **quản lý doanh nghiệp/HR**?
9. Nếu model/AI provider thay đổi, **lineage, tính nhất quán, độ tin cậy và sửa sai** có bị ảnh hưởng?
10. Có điều kiện phải thực hiện **risk assessment/PIA/DPIA** trước khi triển khai không?

**Ví dụ:** từ chức năng “nhắc hoàn thành bài” thành “dự đoán cá nhân có nguy cơ bỏ khóa và gửi điểm cho HR” là thay đổi lớn về **mục đích, dữ liệu dẫn xuất, bên nhận và tác hại tiềm tàng**, dù nhà cung cấp chỉ bổ sung một trường JSON.

## 13. Thay đổi retention, backup và khả năng xóa

Retention thường ít hiện trên API nhưng quyết định **dữ liệu còn tồn tại bao lâu** và có thể bị truy cập về sau.

| Điểm thay đổi | Tác động cần xem | Bằng chứng cần yêu cầu |
|---|---|---|
| Vendor tăng thời hạn giữ raw event. | Dữ liệu hành vi tồn tại lâu hơn mục đích cần. | Chính sách mới, cấu hình và thời điểm hiệu lực. |
| Log gửi sang hệ thống phụ. | Tạo bản sao ngoài inventory. | Luồng, access, retention và quyền xóa. |
| Backup policy đổi. | Dữ liệu đã xóa có thể tái xuất khi restore. | TTL/restore policy và cơ chế xử lý khi phục hồi. |
| Chuyển queue/retry DLQ. | Payload lỗi bị giữ quá lâu. | Quyền, TTL, xóa, giám sát DLQ. |
| Thay cách trả lời xóa/sửa. | DSAR có thể được báo hoàn tất sai. | API/workflow và bằng chứng kết thúc. |
| Kết thúc dịch vụ/migration. | Dữ liệu còn trên hệ thống cũ. | Exit plan, export, xác nhận xóa/hạn chế theo nghĩa vụ. |

**Không hứa xóa “mọi nơi, ngay lập tức” nếu thực tế có các ngoại lệ hợp lệ hoặc backup cần cơ chế xử lý theo lịch**. Cần minh bạch về phạm vi, thời điểm và điều kiện của từng nơi lưu. Đồng thời không dùng backup làm lý do giữ dữ liệu ngoài mục đích vô hạn.

## 14. Thay đổi bảo mật và IAM tại vendor

Một thay đổi về security có thể ảnh hưởng riêng tư ngay cả khi không thêm field.

### Những tín hiệu cần xem

- Cấp/thu hồi quyền admin, role vendor support và **cơ chế truy cập từ xa**.
- MFA, session, API keys, scope hoặc shared credentials bị thay đổi.
- Chuyển cách mã hóa, khóa quản lý, secret rotation và phân vùng hạ tầng.
- Đổi log/audit, SIEM, observability và phạm vi người xem.
- Thay cơ chế bảo vệ file, signed links, export và public buckets.
- Thay quy trình thông báo sự cố, thời hạn phối hợp hoặc liên lạc khẩn cấp.
- Đổi cách vận hành subcontractor và kiểm soát kiểm toán.

Ví dụ dịch vụ vẫn gửi email bình thường nhưng vendor cấp **read-only toàn bộ hồ sơ khách hàng** cho đội hỗ trợ mới. Đây là thay đổi access/recipient exposure cần xem **need-to-know và rủi ro dữ liệu**, không bỏ qua vì “read-only không sửa được”.

## 15. SDK/API và cấu hình mặc định: phát hiện thay đổi ở điểm tích hợp

Một phiên bản thư viện được nâng có thể **đổi dữ liệu thực tế truyền đi** dù response trả về cho ứng dụng không đổi.

### Các kiểu thay đổi cần kiểm tra

| Thành phần | Dạng thay đổi | Tác động privacy tiềm tàng |
|---|---|---|
| SDK analytics | Bật auto-capture screen view, click hoặc device data. | Thu thập hành vi ngoài mục đích. |
| API request | Thêm metadata headers, IP, user agent, external account ID. | Mở rộng trường được tiết lộ. |
| API response | Trả thêm raw identifiers hoặc AI scores. | Bên nhận có thể xem nhiều hơn phạm vi cần. |
| Webhook | Thêm event với subject identifiers mới. | Recipient/downstream nhận dữ liệu không dự kiến. |
| Retry/logging | Lưu nguyên payload trong dead-letter queue hoặc observability. | Tạo bản sao không có retention/quyền phù hợp. |
| Cấu hình mặc định | `share_usage_for_improvement` từ off thành on. | Vendor sử dụng dữ liệu cho mục đích mới. |
| Export/import | Từ tổng hợp chuyển thành bản ghi per-user. | Nguy cơ tái nhận diện và chia sẻ ngoài phạm vi. |
| Authentication | Chuyển JWT scope sang API key dùng chung. | Rủi ro quyền rộng, không xác định actor. |
| Cache/cookie | Thêm định danh bền vững hoặc client storage. | Theo dõi, retention và minh bạch bị ảnh hưởng. |

### Regression test trước khi nâng phiên bản

1. Ghi **phiên bản trước/sau**, cấu hình, các mục release note liên quan.
2. Chạy **bộ test trên dữ liệu giả**, gồm cả người học B2C/B2B, tài khoản không đồng ý hoạt động tùy chọn khi liên quan.
3. Đo **request payload, header, endpoint và response**; so với allowlist.
4. Kiểm tra event có đổi **recipient, thời điểm kích hoạt, dữ liệu nhạy cảm** hoặc URL chứa định danh không.
5. Thử lỗi, retry, DLQ, logging và trường hợp người dùng **rút lại lựa chọn** khi có hoạt động phụ thuộc đồng ý.
6. Đối soát với **subprocessor/region/retention** từ thông báo của vendor.
7. Nếu có thay đổi đáng kể, cập nhật data flow, thông báo, hợp đồng và risk assessment **trước khi phát hành** theo yêu cầu.
8. Sau deploy, giám sát **drift**: endpoint/field mới, lỗi quyền, data transfer bất ngờ.

**Không thu hồ sơ thật vào một bộ công cụ packet inspection không kiểm soát chỉ để tìm PII.** Dùng dữ liệu tổng hợp/giả lập, môi trường có quyền phù hợp và giới hạn log.

## 16. Hợp đồng/DPA: theo dõi cả quyền thay đổi và nghĩa vụ thông báo

Thỏa thuận xử lý dữ liệu (thường gọi là **DPA** trong một số bối cảnh) và hợp đồng dịch vụ có thể xác định những yêu cầu như mục đích, chỉ dẫn, biện pháp bảo vệ, bên xử lý phụ, hỗ trợ quyền, sự cố và khi chấm dứt hợp đồng. Nội dung cụ thể tùy luật, loại quan hệ và đàm phán.

### Những điều khoản vận hành nên trích ra hệ thống theo dõi

| Nhóm điều khoản | Câu hỏi vận hành |
|---|---|
| **Phạm vi và mục đích** | Vendor được dùng dữ liệu cho hoạt động nào? Có cấm mục đích riêng không? |
| **Thay đổi dịch vụ** | Khi đổi chức năng/đường xử lý, ai phải báo và theo kênh nào? |
| **Subprocessor** | Cơ chế chấp thuận, thông báo, phản đối và trách nhiệm theo luật/hợp đồng ra sao? |
| **Thay đổi vùng xử lý** | Có cần đánh giá hoặc thông báo trước không? |
| **Biện pháp bảo vệ** | Khi giảm/đổi control, có yêu cầu đánh giá, bằng chứng hoặc quyền kiểm tra? |
| **Thời hạn/lưu trữ** | Retention và cơ chế xóa có bị đổi một chiều không? |
| **Quyền của chủ thể** | Vendor hỗ trợ tìm, sửa, xóa, xuất hoặc hạn chế thế nào? |
| **Sự cố** | Ai thông báo cho ai, khi nào, bằng dữ liệu gì; quy trình phối hợp? |
| **Kiểm toán/bằng chứng** | Có quyền kiểm tra, lấy báo cáo đánh giá và cách khắc phục lỗ hổng? |
| **Chấm dứt/migration** | Có xuất trả dữ liệu, xác nhận xóa và thời hạn chuyển tiếp không? |

**Đừng tạo một “thời hạn thông báo tiêu chuẩn 30 ngày” cho mọi hợp đồng**. Thời hạn cụ thể phụ thuộc điều khoản đã thống nhất và nghĩa vụ luật; có những thay đổi cần xử lý sớm hơn dựa trên rủi ro hoặc thời điểm triển khai.

### Bằng chứng pháp lý và bằng chứng kỹ thuật

- **Bằng chứng pháp lý:** bản hợp đồng áp dụng, phụ lục, thông báo, đánh giá vai trò, quyết định phê duyệt.
- **Bằng chứng kỹ thuật:** cấu hình, payload test, phiên bản SDK, endpoint/region, access grants, log schema, kết quả xóa.
- **Bằng chứng vận hành:** người chịu trách nhiệm, thời điểm phản hồi vendor, kế hoạch triển khai, incident record, status sau khắc phục.

Không dùng một nhóm bằng chứng thay hoàn toàn nhóm khác: **hợp đồng không tự chứng minh SDK tuân thủ**, và **test network không tự chứng minh điều kiện xử lý theo luật**.

## 17. Cơ chế thông báo, phản hồi và quyền phản đối

Đối với một số thay đổi, hợp đồng/luật có thể yêu cầu **thông báo, khoảng thời gian xem xét, phản đối hoặc chấp thuận**. Quy trình quản trị cần thiết kế theo điều khoản thực tế, không suy đoán.

### Các trạng thái hữu ích

1. `NOTICE_RECEIVED` — đã nhận thông báo, **chưa đồng nghĩa đã đánh giá**.
2. `FACTS_REQUESTED` — cần vendor cung cấp mô tả, luồng, trường, người nhận, vị trí hoặc thời điểm.
3. `REVIEW_IN_PROGRESS` — Data, Security, Privacy/Legal và các bên liên quan xem xét.
4. `CONDITIONAL_APPROVAL` — cho phép khi điều kiện cụ thể hoàn tất trước kích hoạt.
5. `APPROVED` — phê duyệt trong **scope/version** đã nêu.
6. `OBJECTED` — đã phản đối theo cơ chế áp dụng, cần phương án xử lý.
7. `BLOCKED` — chưa được kích hoạt vì thiếu điều kiện hoặc rủi ro không thể chấp nhận.
8. `DEPLOYED_PENDING_VERIFICATION` — hệ thống đã triển khai, còn phải chứng minh payload/vùng/quyền đúng.
9. `VERIFIED_CLOSED` — đã đối soát thực tế và lưu bằng chứng.
10. `UNAUTHORIZED_CHANGE_ESCALATED` — phát hiện đã thay đổi ngoài quy trình, có thể liên quan incident.

**Không dùng trạng thái “đã gửi phản đối” để khẳng định vendor đã dừng xử lý**. Cần xác nhận điều kiện/hậu quả theo hợp đồng, cấu hình thực tế và thời điểm hiệu lực.

### Khi vendor báo trước nhưng không đủ chi tiết

Một câu “chúng tôi tăng cường nền tảng observability” chưa trả lời: **dữ liệu gì được gửi, tới đâu, ai xem, dùng cho mục đích nào, giữ bao lâu và điều gì thay đổi so với baseline**. Tạo yêu cầu làm rõ và đánh giá theo mức rủi ro. Nếu không có đủ thông tin để xác định điều kiện bắt buộc, không tự cho phát hành luồng mới.

## 18. Phê duyệt thay đổi phải gắn scope, không phê duyệt chung cả vendor

Một quyết định “Vendor X — APPROVED” ở cấp công ty dễ bị diễn giải thành giấy phép cho **mọi tính năng, mọi dữ liệu và mọi nhà thầu phụ tương lai**. Quyết định tốt hơn cần gắn **service, activity, version, data categories, recipients, conditions và thời gian**.

### Bảng ví dụ

| Yêu cầu | Có thể xem xét trong scope | Ngoài scope cần review mới |
|---|---|---|
| Gửi email xác nhận. | Email đích, template được duyệt và trạng thái gửi cần thiết. | Event click chi tiết và phân tích hành vi marketing. |
| Hosting Learning DB. | Lưu dữ liệu thuộc hoạt động hiện có ở khu vực/hợp đồng đã xét. | Bản sao cho AI training hoặc mở access rộng. |
| Báo cáo hoàn thành B2B. | Tình trạng khóa được phân công theo tenant/program. | Khóa B2C, ticket cá nhân và điểm AI cho HR. |
| Dịch vụ hỗ trợ chat. | Ticket được gửi theo nghiệp vụ hỗ trợ. | Dùng nội dung hỗ trợ cho model improvement không được đánh giá. |
| Dịch vụ chống gian lận. | Trường thực sự cần chống lạm dụng theo hoạt động đã xem xét. | Dữ liệu hành vi dùng bán chéo hoặc hồ sơ người lao động. |

**Một approval còn hiệu lực nhưng bị vượt phạm vi không làm hành vi mới hợp lệ.** Cần thiết kế **change triggers** để buộc review khi xuất hiện trường, purpose, recipient hoặc hạ tầng khác.

## 19. Thay đổi “đã diễn ra” trước khi được phát hiện

Một vendor có thể bật tính năng từ xa hoặc cập nhật chính sách mặc định trước khi LearnHub nhận thông báo. Khi đó không nên ghi “APPROVED” hồi tố chỉ để hợp thức hóa số liệu.

### Quy trình thực tế

1. **Xác minh sự kiện**: thay đổi nào đã chạy, từ khi nào, dữ liệu nào đi qua và cấu hình nào áp dụng.
2. **Cô lập tác động khi có thể**: tắt feature, chặn endpoint, giới hạn token, tạm ngừng event, theo thẩm quyền.
3. **Bảo toàn bằng chứng cần thiết**: network diff, schema, config, notification timestamps, vendor response.
4. **Phối hợp Security/Privacy/Legal** xem có xử lý ngoài điều kiện, disclosure không được phép, sự cố hoặc nghĩa vụ cụ thể không.
5. **Phân tích chủ thể/recipient/downstream**: B2C, B2B, nhân viên, trẻ em hoặc thông tin được bảo vệ tăng cường.
6. **Khắc phục**: cập nhật cấu hình, yêu cầu vendor xử lý bản sao, thay luồng hoặc nhà cung cấp khi cần.
7. **Đánh giá tiếp tục**: quyết định giữ/bỏ tính năng dựa trên điều kiện đầy đủ, không chỉ vì “đã chạy một tháng”.
8. **Hậu kiểm**: cải thiện phát hiện drift, hợp đồng, quản lý release và luồng thông báo.

### Không nhầm sự cố với thay đổi có thể chấp nhận

Có trường hợp phải báo cáo/khắc phục như incident; có trường hợp là lỗi quản trị có thể sửa theo change process; cũng có trường hợp xử lý vẫn hợp lệ nhưng baseline chưa cập nhật. **Quyết định cần bằng chứng và luật áp dụng**, không dùng nhãn “cập nhật dịch vụ” để tránh điều tra.

## 20. Thay đổi khẩn cấp để bảo vệ dịch vụ

Một bản vá lỗi an ninh nghiêm trọng của vendor có thể cần áp dụng nhanh để hạn chế tác hại. Quy trình change management cần có **emergency path** nhưng không được biến thành ngoại lệ vĩnh viễn.

### Những nguyên tắc

- Xác định **mức khẩn cấp và rủi ro nếu trì hoãn**, so với rủi ro dữ liệu do thay đổi.
- Đánh giá tối thiểu những sự kiện quan trọng: **có thêm recipient/data field/region/mục đích không?**
- Giới hạn phạm vi kích hoạt và quyền tạm, có phương án rollback khi phù hợp.
- Ghi lý do, actor, quyết định và người có thẩm quyền.
- Nếu không thể hoàn tất review trước vì nguy cơ trực tiếp, **thực hiện hậu kiểm theo quy trình đã định**, không tự tuyên bố “đã duyệt mọi mặt”.
- Không dùng emergency path để bỏ qua **các điều kiện pháp luật không thể miễn**.
- Xử lý sớm ảnh hưởng đến người học và downstream nếu phát hiện dữ liệu đã đi sai.

**“Khẩn cấp” không có nghĩa có thể thu bất kỳ dữ liệu nào**. Một bản vá thư viện mã hóa không nên đồng thời bật analytics hành vi ngoài mục đích nếu có lựa chọn kiểm soát khác.

## 21. Thay đổi qua chuỗi nhà cung cấp: ánh xạ data flow liên tục

Một dịch vụ email đơn giản có thể dùng nhiều thành phần: API gateway, hàng đợi, hệ thống gửi, analytics, log, support và backup. Khi một thành phần đổi, dữ liệu có thể đến **recipient mới**.

~~~mermaid
flowchart LR
    A["LearnHub Notification Service"] --> B["Primary email processor"]
    B --> C["Delivery infrastructure"]
    B --> D["Log and observability subprocessors"]
    B --> E["Support access and troubleshooting"]
    D --> F["Regional processing/storage"]
    B --> G["Bounce and unsubscribe events"]
    G --> A
    C --> H["Người học"]
    F --> I["Retention/rights workflow"]
    E --> I
~~~

### Mỗi liên kết cần metadata

- **Dữ liệu gì:** email, template, event, IP, timestamp, trường nhạy cảm nếu có.
- **Mục đích gì:** gửi thư, phát hiện lỗi hay phân tích hành vi?
- **Ai nhận:** pháp nhân, chức năng, thuộc chuỗi processor nào?
- **Nơi xử lý/truy cập:** khu vực/vùng và quyền hỗ trợ từ xa.
- **Thời hạn:** bản gốc, log, queue, backup, dữ liệu dẫn xuất.
- **Quyền và trách nhiệm:** ai xử lý sửa/xóa, quyền chủ thể, incident.
- **Phiên bản:** thay đổi từ baseline nào và trạng thái phê duyệt.
- **Evidence:** test, DPA/contract, thông báo, cấu hình, hậu kiểm.

**Không chỉ vẽ hộp Vendor X.** Khi dịch vụ thay chuỗi bên xử lý, cần xác định **đường dữ liệu nào thay đổi** và tác động tới cá nhân/bên nhận.

## 22. Thực thi Privacy by Design tại release pipeline

**Mục tiêu:** một bản nâng SDK/API hoặc thay cấu hình dịch vụ có thể kích hoạt review đúng mức **trước khi đến production**, không chỉ dựa vào trí nhớ của người quản lý.

### Các kiểm soát ở từng giai đoạn

| Giai đoạn | Kiểm soát có thể có | Bằng chứng |
|---|---|---|
| **Design/change request** | Khai data/recipient/purpose/region/retention diff. | Change record liên kết baseline. |
| **Dependency review** | Phát hiện SDK/version mới, release notes và quyền bổ sung. | Lockfile diff, dependency report. |
| **Build/test** | Contract test payload, event allowlist, tenant scope, negative tests. | CI kết quả, schema diff. |
| **Security/privacy review** | Xem điều kiện luật, vendor/subprocessor, nguy cơ người dùng. | Quyết định có scope, hạng mục chưa hoàn tất. |
| **Pre-release gate** | Chặn hoạt động chưa có điều kiện bắt buộc; feature flag khi thích hợp. | Gate decision và Owner. |
| **Canary/deploy** | Xem endpoint, payload, config và region thực. | Telemetry đã giảm dữ liệu, config snapshot. |
| **Post-release** | So sánh data flow thật, drift detection, quyền và retention. | Đối soát và ticket đóng. |
| **Rollback/offboarding** | Dừng gửi dữ liệu và xử lý các bản sao/phân quyền khi cần. | Trạng thái rollback và downstream confirmation. |

### Không chỉ chặn theo keyword “vendor”

Một PR có thể chỉ sửa biến `auto_track: false` thành `true` hoặc bật remote feature flag. Nó không có tên nhà cung cấp mới, nhưng **thay mục đích/số liệu được thu**. Cần kết hợp **inventory liên kết service** với kiểm soát cấu hình và data contract.

## 23. Quyền của chủ thể dữ liệu khi vendor thay đổi

Đầu mối quản trị cần bảo đảm việc thêm bên xử lý hoặc đổi dịch vụ **không phá khả năng thực hiện quyền** theo luật áp dụng.

### Tình huống

- Vendor mới giữ dữ liệu trong queue, chưa có API xóa từng subject.
- Dịch vụ AI mới tạo embeddings gắn learner ID nhưng không biết quy trình sửa dữ liệu gốc.
- Nền tảng thông báo đổi subprocessor, kết quả yêu cầu hạn chế nhận thư không được đồng bộ.
- Migration sang CRM mới làm mất provenance và dữ liệu consent/withdrawal.
- Vendor chấm dứt hợp đồng nhưng bản sao vẫn còn trong backup hoặc môi trường hỗ trợ.
- Dashboard B2B dùng cache từ vendor cũ, tiếp tục hiển thị tiến độ chưa sửa.

### Câu hỏi kiểm chứng

1. Có thể **tìm dữ liệu** về một chủ thể tại các nơi cần thiết không?
2. Có thể thực hiện **sửa/xóa/hạn chế/truy xuất** trong phạm vi luật và hợp đồng không?
3. Nếu có ngoại lệ giữ dữ liệu hợp lệ, có tách **hạn chế dùng** khỏi xử lý thường nhật không?
4. Dữ liệu **dẫn xuất hoặc output AI** có được nhận diện và xử lý trong workflow quyền khi liên quan không?
5. Có log/biên nhận đủ xác nhận việc xử lý mà không lưu nguyên dữ liệu không cần?
6. Sau migration hoặc đổi vendor, **quy trình quyền có được test từ đầu đến cuối** chưa?

**“Vendor hỗ trợ DSAR” trong brochure chưa đủ.** Nên kiểm thử được API/workflow, độ trễ, lỗi, trạng thái chờ và cách đối soát.

## 24. Thay đổi hợp đồng, đổi nhà cung cấp và ngừng dịch vụ

Dừng một vendor cũng là **service change có tác động dữ liệu**. Rủi ro nằm ở cả **dịch vụ mới** và **dữ liệu còn sót tại dịch vụ cũ**.

### Exit/migration checklist theo chu trình

1. Xác định những dữ liệu cần **chuyển tiếp để duy trì dịch vụ** và dữ liệu không cần mang sang.
2. Xem **căn cứ/mục đích và recipient mới**, không tự gộp toàn bộ lịch sử.
3. Kiểm tra định dạng export, mã định danh, quan hệ tenant, nguồn gốc và **tránh nối nhầm tài khoản**.
4. Bảo vệ đường truyền, quyền service accounts và thông tin đăng nhập trong thời gian song song.
5. Đối chiếu migration: độ đầy đủ, chính xác, dữ liệu nhạy cảm, AI outputs và retention.
6. Cập nhật **notice/thỏa thuận/vai trò** khi cần trước khi đổi thực tế.
7. Chạy thử end-to-end **đăng nhập, báo cáo B2B, quyền xóa/sửa và hỗ trợ sự cố**.
8. Thu hồi API keys, service tokens, webhooks, export URLs và quyền hỗ trợ của vendor cũ.
9. Xác định xử lý **log, backup, DLQ và bản sao tại vendor cũ** theo nghĩa vụ/ngoại lệ hợp lệ.
10. Đối soát bằng chứng đã ngừng luồng và tình trạng xử lý dữ liệu, không tuyên bố xóa hoàn tất chỉ bằng một ticket.

**Không dùng “đã ngừng trả phí” làm bằng chứng dữ liệu đã biến mất**. Ngược lại, không tự hủy chứng cứ hoặc dữ liệu phải giữ theo nghĩa vụ hợp lệ; cần điều kiện và quy trình phù hợp.

## 25. Mẫu hồ sơ YAML cho một dịch vụ đang được theo dõi

Mẫu dưới để minh họa **service registry + processing baseline**; các nhãn `PENDING` phải được giải quyết theo quy trình, không có hiệu lực tự động.

~~~yaml
service_id: LEARNHUB_EMAIL_DELIVERY
service_name: SECURITY_DATA_PROTECTION_PRIVACY
operational_vendor: example_delivery_provider
governance_status: BASELINE_REQUIRES_CONTEXT_REVIEW
owners:
  business: notification_product_owner
  technical: notification_engineering_owner
  data: learning_data_owner
  privacy: privacy_review_queue
  security: security_review_queue
processing_activities:
  - id: ACCOUNT_SERVICE_MESSAGES
    purpose: deliver_service_notifications_to_verified_recipients
    subjects: [registered_learners]
    allowed_fields:
      - destination_reference
      - template_id
      - service_event_reference
      - due_date_if_needed
    excluded_fields:
      - support_free_text
      - detailed_exam_answers
      - ai_dropout_risk_score
      - raw_device_location
    privacy_legal_review: PENDING_APPLICABLE_LAW_REVIEW
recipient_chain:
  primary_role_assessment: PENDING
  subprocessor_register_ref: VENDOR_SUBPROCESSOR_REGISTER
  processing_locations_ref: APPROVED_LOCATIONS_TO_BE_CONFIRMED
technology:
  sdk_version: v2
  api_schema_version: notification_payload_v1
  config_ref: notification_policy_v1
  new_field_default: DENY_UNTIL_REVIEWED
security:
  service_principal_ref: NOTIFICATION_SENDER
  privilege_scope: send_approved_notification
  audit_raw_payloads: false
lifecycle:
  retention_policy_ref: PENDING_APPROVAL
  deletion_and_rights_workflow: PRIVACY_REQUESTS
  offboarding_plan_ref: PENDING
change_monitoring:
  notification_route: vendor_change_team_queue
  release_feed: tracked_by_integration_owner
  dependency_source: lockfile_and_release_diff
  runtime_payload_check: field_and_endpoint_allowlist
  mandatory_review_on:
    - new_recipient_or_subprocessor
    - new_data_category
    - new_processing_purpose
    - new_processing_location
    - retention_or_deletion_change
    - ai_or_profiling_usage
    - security_access_change
    - transfer_or_contract_change
release_gate: BLOCK_WHEN_REQUIRED_CONDITIONS_OPEN
~~~

### Cách đọc đúng

- `service_id` định danh **dịch vụ trong inventory**, không thay hoạt động xử lý cụ thể.
- `sdk_version` và `api_schema_version` là dữ liệu kiểm soát drift, nhưng vendor vẫn có thể đổi **backend** mà không thay cả hai.
- `new_field_default` diễn đạt **deny-by-default**, cần triển khai thật ở request serializer và event pipeline.
- `processing_locations_ref`, `retention_policy_ref` và `PENDING` đòi quyết định cụ thể, không phải bằng chứng đã được duyệt.
- `release_gate` chỉ hữu ích khi thực sự kết nối thay đổi với điều kiện và phép thử, không chỉ là một chuỗi YAML.

## 26. Mẫu JSON cho change request

Một thông báo/thay đổi có thể được chuẩn hóa thành record, sau đó liên kết với tài liệu thực và bằng chứng.

~~~json
{
  "change_ref": "VCH-2026-018",
  "service_id": "LEARNHUB_EMAIL_DELIVERY",
  "source": "VENDOR_NOTICE_AND_SDK_DIFF",
  "detected_at": "2026-11-30T03:00:00Z",
  "proposed_effective_at": "2026-12-10T00:00:00Z",
  "before_version": "v2",
  "after_version": "v3",
  "change_categories": [
    "NEW_TELEMETRY_FIELDS",
    "NEW_SUBPROCESSOR"
  ],
  "changed_fields": [
    "device_identifier",
    "raw_page_url"
  ],
  "recipient_diff": [
    "new_observability_subprocessor"
  ],
  "processing_location_review": "PENDING",
  "purpose_review": "PENDING",
  "privacy_legal_review": "PENDING",
  "risk_triage": "PRIVACY_RELEVANT",
  "decision": "BLOCK_PENDING_REVIEW",
  "technical_owner": "notification_engineering_owner",
  "evidence_refs": [
    "CHANGE_NOTICE_REFERENCE",
    "PAYLOAD_DIFF_REFERENCE"
  ]
}
~~~

Dữ liệu là **giả định**, không phải dữ liệu vendor thật. Các mốc thời gian chỉ nhằm minh họa. Record này **không chứa payload cá nhân**; bằng chứng chi tiết phải có quyền/retention phù hợp.

### Vì sao cần trạng thái trước–sau?

Nếu chỉ ghi “SDK v3 đã được nâng”, sẽ khó biết liệu phiên bản mới có đổi **điều kiện thu và tiết lộ dữ liệu** so với bản được duyệt. So sánh có cấu trúc giúp phân biệt **cập nhật nhỏ về code** với **thay đổi lớn về processing**.

## 27. Giả mã change gate: quyết định có điều kiện

~~~text
function evaluateVendorServiceChange(serviceId, change):
    baseline = approvedServiceBaseline(serviceId)
    if baseline is null:
        return BLOCK("MISSING_APPROVED_BASELINE")

    diff = comparePrivacyRelevantDimensions(
        before=baseline,
        after=change.proposedServiceState,
        dimensions=[
            "data_categories",
            "processing_purposes",
            "recipient_chain",
            "subprocessors",
            "processing_locations",
            "access_roles",
            "security_controls",
            "retention",
            "rights_support",
            "ai_usage",
            "contractual_obligations"
        ]
    )

    if change.detectedAlreadyActiveOutsideApproval:
        openIncidentAssessment(change, diff)
        applyAppropriateContainment(serviceId, change)
        return BLOCK("UNREVIEWED_ACTIVE_CHANGE")

    if diff.hasUnknownRequiredFacts:
        requestFactsFromVendor(diff.missingFacts)
        return BLOCK("INSUFFICIENT_INFORMATION")

    if diff.isNonProcessingChangeWithEvidence:
        return ALLOW_WITH_VALIDATION("NO_PRIVACY_MATERIAL_DIFF")

    risk = performContextualRiskReview(diff)
    if risk.requiresLegalPrivacyAssessment:
        if not legalPrivacyConditionsConfirmed(change):
            return BLOCK("LEGAL_PRIVACY_REVIEW_OPEN")

    if risk.requiresSecurityReview and not securityControlsVerified(change):
        return BLOCK("SECURITY_CONTROLS_OPEN")

    if risk.requiresRightsOrRetentionUpdate:
        if not downstreamRightsAndRetentionTested(change):
            return BLOCK("LIFECYCLE_CONTROLS_OPEN")

    if not actualPayloadAndRecipientTestsPass(change):
        return BLOCK("DATA_FLOW_DIFF_TEST_FAILED")

    recordScopedDecision(
        serviceId=serviceId,
        changeRef=change.ref,
        approvedVersion=change.targetVersion,
        reviewedDataFlows=diff,
        evidenceRefs=change.evidenceRefs,
        decision="APPROVED_FOR_SCOPED_RELEASE"
    )
    return ALLOW_WITH_POST_DEPLOY_VERIFICATION()
~~~

**Đây là giả mã mô hình hóa quyết định, không phải logic pháp lý hoặc production code.** Cần thiết kế đúng **người có thẩm quyền, kiểm soát race conditions, feature flags, rollback, dependency graph, kiểm thử multi-tenant, quy trình khẩn cấp và bảo vệ audit log**. Thực tế có thay đổi không thể tự duyệt bằng code; kết quả `ALLOW` chỉ được đưa ra khi các điều kiện có thẩm quyền đã được thỏa mãn.

## 28. Quy trình hậu triển khai: kiểm tra dịch vụ thực sự đổi ra sao

Một bản release đã được phê duyệt trong thiết kế vẫn có thể **cấu hình sai khi chạy**. Hậu kiểm nên tập trung vào bằng chứng quan sát được.

| Phép kiểm | Tín hiệu cần xác minh | Không được suy ra |
|---|---|---|
| **Data payload** | Trường/định danh thực gửi đúng allowlist. | Có schema file thì network chắc chắn đúng. |
| **Endpoint/recipient** | Không phát sinh destination/host không được duyệt. | Một domain chính nghĩa là không có subprocessor backend. |
| **SDK/config version** | Phiên bản và feature flags khớp approved change. | Chỉ version khớp là mọi processing không đổi. |
| **Tenant/program scope** | Dữ liệu B2B/B2C không bị trộn. | API UI render đúng là đủ. |
| **Retention** | Queue/log/object/backup theo cấu hình và điều kiện cần. | Đã gọi delete API nghĩa là mọi nơi xóa. |
| **Rights workflow** | Truy xuất/sửa/xóa/hạn chế chạy từ đầu đến cuối ở phần liên quan. | Vendor nói hỗ trợ quyền là đủ. |
| **Security/IAM** | Service account đúng quyền, token/role cũ đã xử lý. | Read-only luôn an toàn. |
| **Incident/rollback** | Có thể cô lập hoặc tắt luồng nếu phát hiện drift. | Rollback app code tự xóa dữ liệu đã gửi sang vendor. |

### Post-release monitoring không thể chỉ có một lần

Nhà cung cấp có thể bật **remote feature flag** hoặc đổi subprocessor sau khi app đã deploy. Vì thế cần **giám sát liên tục theo rủi ro**: release feeds, quyền/khu vực, định kỳ đối soát inventory, các dấu hiệu payload drift và quyền hỗ trợ người dùng.

## 29. Đánh giá tác động tới cá nhân, không chỉ tới SLA

Một thay đổi dịch vụ có thể **không làm tăng downtime** nhưng tăng tác hại quyền riêng tư với người học. Vì vậy đánh giá rủi ro cần nhìn từ **góc độ chủ thể dữ liệu**, chứ không chỉ KPI dịch vụ.

### Ma trận nguy cơ giả định

| Thay đổi | Tác hại có thể có | Câu hỏi giảm rủi ro |
|---|---|---|
| Thêm tracking hành vi chi tiết. | Theo dõi quá mức, profiling ngoài kỳ vọng. | Có thể bỏ trường hoặc chỉ dùng tổng hợp không? |
| Đổi nhà thầu phụ lưu log có IP. | Nhiều người nhận/đường truy cập, tăng rủi ro lộ danh tính. | Cần log thô hay mã tương quan; ai đọc và giữ bao lâu? |
| Đưa điểm AI vào báo cáo B2B. | Gán nhãn sai, ảnh hưởng cơ hội đào tạo/lao động. | Căn cứ, tính cần thiết, recipient, giới hạn dùng, cơ chế sửa? |
| Dùng email và lịch học để chạy quảng cáo. | Sử dụng ngoài mục đích dịch vụ, không phù hợp kỳ vọng. | Mục đích/căn cứ khác, thông báo/lựa chọn theo luật? |
| Thay hệ thống ghép tài khoản theo email. | Gộp sai dữ liệu B2C/B2B, gửi nhầm báo cáo. | Có identity mapping tin cậy, scope và rollback không? |
| Kéo dài retention vendor. | Tăng hậu quả khi lộ và khó thực hiện quyền. | Có rút ngắn TTL, xóa bản cũ và test xóa không? |
| Thay quy trình Support vendor. | Nhân viên mới xem ticket nhạy cảm không cần. | Có scope ticket, JIT, audit và kiểm soát subprocessor không? |
| Di chuyển data region. | Thay điều kiện transfer, vùng truy cập, sao lưu và quyền. | Luật/hợp đồng cho phép, biện pháp và user notice cần gì? |

### Khi nào đánh giá Privacy/PIA/DPIA sâu hơn?

Các dấu hiệu có thể cần xem thêm gồm: dữ liệu thuộc nhóm có bảo vệ tăng cường theo luật, trẻ em nếu liên quan, profiling/suy luận đáng kể, quan hệ lao động, giám sát quy mô lớn, kết hợp nguồn nhận diện, chia sẻ cho người có quyền lực đối với cá nhân, bên nhận/cơ sở pháp lý mới hoặc chuyển dữ liệu với điều kiện khác.

**PIA** là cách đánh giá tác động riêng tư; **DPIA** là nghĩa vụ/khái niệm có điều kiện trong một số khung luật. Không tự quyết định “không cần DPIA” chỉ vì vendor cung cấp chứng nhận an toàn hoặc thay đổi chỉ có một commit.

## 30. Phân biệt vai trò các bên khi dịch vụ thay đổi

Trong những chế độ pháp lý dùng khái niệm **controller/processor**, tư cách cần được đánh giá theo **ai quyết định mục đích và phương tiện xử lý thực tế**.

### Một nhà cung cấp có thể thay vai trò theo hoạt động

| Hoạt động giả định | Điều cần xác minh | Vì sao sự thay đổi quan trọng |
|---|---|---|
| Gửi thư đúng chỉ dẫn của LearnHub. | Vendor có xử lý theo chỉ dẫn và điều kiện phù hợp? | Quyền/giới hạn thuê subprocessor và hợp đồng. |
| Vendor dùng log cho hệ thống an toàn của mình. | Mục đích và phương tiện do ai quyết định, nguồn và điều kiện nào? | Có thể là hoạt động/role khác cần đánh giá riêng. |
| Vendor bán phân tích hành vi cho khách khác. | Vendor có mục đích độc lập không; điều kiện chia sẻ ra sao? | Không thể viện dẫn hợp đồng gửi thư để cho phép bán/chia sẻ. |
| B2B admin nhận báo cáo đào tạo. | Vai trò pháp lý của doanh nghiệp với báo cáo là gì? | Ảnh hưởng notice, cơ sở xử lý, quyền và bên nhận. |
| Công ty con mới vận hành hạ tầng. | Pháp nhân/recipient/chuỗi hợp đồng có đổi không? | Có thể phát sinh đánh giá subprocessor/transfer. |

Một công ty **không tự thành processor chỉ vì có API**, và một bên nhận **không nhất thiết là “third party” theo mọi định nghĩa pháp luật**. Khi vai trò chưa rõ, ghi **PENDING_ROLE_ASSESSMENT** và chuyển cho người có thẩm quyền, thay vì suy luận bằng từ ngữ marketing của vendor.

### “Access từ xa” cần mô tả thành facts

Thay vì chỉ viết “vendor có quyền truy cập”, hãy nêu: ai là principal, qua kênh nào, đọc/ghi trường gì, từ đâu, trong thời gian nào, do ai phê duyệt và dữ liệu có được sao chép sang hệ thống khác không. Những facts giúp đánh giá pháp lý và kỹ thuật đồng thời.

## 31. RACI: ai sở hữu quyết định khi vendor thay đổi?

**RACI** dưới đây là mô hình tham khảo; R = người trực tiếp thực hiện, A = chủ trách nhiệm kết quả theo tổ chức, C = tham vấn, I = thông báo. Nó không thay tư cách và trách nhiệm pháp lý của controller/processor hoặc vị trí DPO khi luật có quy định.

| Công việc | Business/Service Owner | Engineering | Vendor Management/Procurement | Privacy/Legal | Security/Ops | Data Owner |
|---|---|---|---|---|---|---|
| Duy trì baseline và owner dịch vụ. | **A** | R về kỹ thuật | R về vendor | C | C | R về luồng dữ liệu |
| Thu nhận thông báo vendor/subprocessor. | I | C | **A/R** | C | C | I |
| Phát hiện SDK/API/config data drift. | C | **A/R** | I | C | R/C | C |
| Phân loại ảnh hưởng dữ liệu và người nhận. | **R** mục đích | R về payload | C | C | C | **A/R** dữ liệu |
| Xem hợp đồng, căn cứ, vai trò và transfer. | C | C | C/R hợp đồng | **A/R** chuyên môn | C | C |
| Đánh giá security/IAM/incident readiness. | C | R | C | C | **A/R** | C |
| Đề xuất phê duyệt/thay thế/hoãn tính năng. | **A/R** quyết định sản phẩm trong thẩm quyền | R thực thi | C | C cho điều kiện bắt buộc | C | C |
| Chặn deploy khi điều kiện còn mở. | **A** readiness sản phẩm | **R** gate | I | C hoặc quyền chặn theo quy trình | R/C | C |
| Hậu kiểm payload/recipient/retention/rights. | C | **R** kỹ thuật | R xác nhận vendor | C | R về bảo vệ | **A** dữ liệu |
| Điều tra thay đổi trái phạm vi/sự cố. | C | R cô lập/khắc phục | R liên hệ vendor | C/A nghĩa vụ khi được giao | **A/R** điều phối | C |
| Offboarding/migration và xử lý bản sao. | **A** dịch vụ | R chuyển đổi | R hợp đồng/exit | C | R thu hồi | R data reconciliation |

**Phê duyệt của một quản lý không hợp pháp hóa xử lý trái luật.** Có thể cần tách một công việc lớn thành nhiều quyết định nhỏ, với một Owner rõ và các điều kiện Legal/Privacy/Security có thẩm quyền bắt buộc.

## 32. Case study LearnHub: SDK gửi thư đổi subprocessor và thêm telemetry

### 32.1. Bối cảnh giả định

LearnHub dùng dịch vụ `MailRelay-X` (tên minh họa, không phải nhà cung cấp được khuyến nghị) để gửi lời nhắc khóa học. Baseline được duyệt:

- **Mục đích:** gửi thông báo liên quan tài khoản và khóa được phân công.
- **Dữ liệu:** destination reference, template ID, mã khóa và ngày hạn khi cần.
- **Không gửi:** ticket Support, điểm thi, điểm AI, lịch sử khóa B2C cho admin B2B hoặc raw event hành vi.
- **Người nhận:** dịch vụ gửi thư và chuỗi xử lý đã xem xét.
- **Quyền:** service account chỉ gửi thông báo, không đọc bảng học viên đầy đủ.
- **Retention:** theo chính sách/hợp đồng được đánh giá.
- **Quyền cá nhân:** cơ chế xử lý yêu cầu phù hợp từng hoạt động và trạng thái lựa chọn khi cần.

Vendor gửi thông báo: trong tháng tới sẽ **thêm đơn vị xử lý log ở khu vực khác**. Release note SDK v3 nói có “diagnostic enrichment”; kỹ thuật phát hiện request mới mang `device_identifier`, `raw_page_url` và `course_title`. Nhóm Product muốn bật tính năng phân tích mở thư để đo hiệu quả gửi thông báo.

### 32.2. So sánh baseline

| Chiều | Baseline v2 | Đề xuất/quan sát v3 | Cần quyết định |
|---|---|---|---|
| Mục đích | Gửi thông báo dịch vụ. | Gửi + phân tích tương tác mở thư. | Có phải mục đích mới/hoạt động tùy chọn? |
| Trường dữ liệu | Destination, template, due date. | Thêm device ID, raw URL, course title. | Có cần thu; có URL chứa PII hoặc khóa nhạy cảm không? |
| Recipient | Chuỗi gửi thư được duyệt. | Thêm log subprocessor. | Vai trò, hợp đồng, quyền và thông báo? |
| Location | Khu vực đã đánh giá. | Khu vực log khác. | Transfer/remote access/retention cần xem lại? |
| Security | Service token quyền send. | Cần biết SDK có tăng scope không. | Quyền mới và log có raw payload? |
| Retention | Theo baseline hiện hành. | Vendor chưa nêu log TTL. | **BLOCKER thông tin** đến khi xác minh điều kiện. |
| Rights | Luồng xử lý đã kiểm thử. | Log/telemetry và partner mới. | Xóa/sửa/hạn chế có đến đủ nơi không? |
| Release | SDK v2 + config. | v3, feature mới. | Không tự nâng vì semver “minor”. |

### 32.3. Phân loại và quyết định ban đầu

Đây **không phải A — không đổi xử lý**. Có ít nhất **processing diff** về field, mục đích có thể mới, subprocessor và nơi xử lý. Vì chưa biết retention của log và điều kiện dùng telemetry, quyết định phù hợp lúc này là **BLOCK_PENDING_REVIEW** cho tính năng/luồng mới, đồng thời xem cách giữ hoạt động gửi thư thiết yếu không bị gián đoạn.

**Không tự kết luận vendor vi phạm luật** chỉ từ changelog. Cũng không tự phê duyệt vì dịch vụ trước đó đã có DPA. Cần xác định **dữ liệu thực tế, hợp đồng và điều kiện**.

### 32.4. Hỏi vendor những gì?

1. Chức năng “diagnostic enrichment” thu những trường nào ở **SDK, edge, queue, log và backup**?
2. Những field đó có thể **tắt riêng** không; có thực sự cần cho gửi thư không?
3. Subprocessor mới là pháp nhân nào, làm nhiệm vụ gì, có hỗ trợ từ xa không?
4. Dữ liệu đi qua khu vực nào; có cơ chế pháp lý/hợp đồng nào cần điều chỉnh?
5. Log/telemetry được giữ **bao lâu**, gồm queue, backup và các phiên bản cũ?
6. Vendor có **dùng event mở thư cho mục đích của riêng mình/AI training** không?
7. Có hỗ trợ tìm/xóa dữ liệu cá nhân ở log hoặc bản dẫn xuất theo yêu cầu hợp lệ không?
8. Thời điểm thực tế bật tính năng là khi nào và có **remote flag** không?
9. Quyền admin/support vendor, danh sách subprocessor, báo cáo kiểm soát có đổi không?
10. Có cách vận hành v2 hoặc disable telemetry cho tới khi review hoàn tất không?

### 32.5. Hướng triển khai nếu đủ điều kiện

- **Giữ service notification cần thiết** ở cơ chế đã được xem xét, không làm gián đoạn vô cớ.
- Nếu SDK v3 cần dùng, **disable auto-capture/enrichment** nếu có thể và đối soát network; không tin duy nhất flag UI.
- Cập nhật **danh sách recipient, vùng xử lý, data contract, hợp đồng, thông báo/điều kiện** nếu cần.
- Tách hoạt động **phân tích mở thư** khỏi gửi thư dịch vụ; áp cơ chế phù hợp theo luật.
- Không đưa **raw_page_url chứa token, learner ID hoặc thông tin khóa nhạy cảm** sang vendor.
- **Allowlist payload** từ server, không gửi `fullLearnerProfile` chỉ để SDK tự chọn trường.
- Test trường hợp học viên có B2C/B2B và các trạng thái lựa chọn khi liên quan.
- Xác minh hậu deploy **recipient và log TTL** theo phạm vi được phê duyệt.
- Lưu evidence và cập nhật baseline **phiên bản v3 được duyệt**.

### 32.6. Nếu phát hiện vendor đã thu dữ liệu trước phê duyệt

Không sửa hồ sơ lịch sử thành “đã được duyệt”. Thực hiện:

1. Xác định khoảng thời gian và payload đã đi.
2. Tắt luồng ngoài phạm vi/thu hồi quyền khi phù hợp.
3. Bảo toàn bằng chứng trong kênh có quyền hạn.
4. Chuyển Security/Privacy/Legal để phân loại sự kiện, tác hại và nghĩa vụ.
5. Yêu cầu vendor làm rõ bản sao và biện pháp khắc phục/xóa/hạn chế theo điều kiện.
6. Kiểm thử lại để tránh remote configuration tái bật.
7. Thông tin cho người bị ảnh hưởng/cơ quan có thẩm quyền **khi luật/quy trình yêu cầu**, không tự đưa ra thông báo thiếu cơ sở.

### 32.7. Bài học then chốt

**Cùng nhà cung cấp và cùng chức năng hiển thị chưa chắc cùng hoạt động xử lý.** Release management phải hỏi: *Sau thay đổi, ai nhận thêm dữ liệu gì, cho mục đích nào, ở đâu, bao lâu và quyền của người học có còn bảo đảm?*

## 33. Case study phụ: đổi nhà cung cấp lưu trữ và dữ liệu tồn dư

**Tình huống giả định:** LearnHub chuyển từ Storage Vendor A sang Storage Vendor B do giá và SLA. Đội hạ tầng đã di chuyển object store, test đọc tệp thành công và tắt bucket cũ. Procurement đóng hợp đồng A. Ba tháng sau, người học yêu cầu xóa tệp giấy tờ đã gửi trong một ticket cũ; dữ liệu còn trong backup theo lịch của A.

### Vì sao đây là bài toán theo dõi thay đổi?

- Migration tạo **recipient/hạ tầng mới**, không chỉ thay endpoint.
- File cũ có thể chứa dữ liệu ngoài use case lưu trữ mới.
- Vendor A có thể còn **backup/log/queue** dù bucket chính đã tắt.
- DSAR và thời hạn phải tính cả **nơi lưu cũ và mới** theo luật/hợp đồng.
- Không thể tuyên bố “đã xóa hoàn toàn từ hôm chuyển vendor” nếu bằng chứng chưa đủ.

### Kế hoạch cải thiện

| Giai đoạn | Việc cần làm | Bằng chứng |
|---|---|---|
| Trước migration | Xác định field/file, subject groups, recipient mới, điều kiện xử lý. | Inventory, change request, legal/security review. |
| Trong migration | Giới hạn quyền job, bảo vệ truyền, kiểm soát tenant và data integrity. | Access logs đã giảm dữ liệu, đối soát hash phù hợp. |
| Sau migration | Kiểm tra tệp đúng, không cross-tenant, quyền mới và retention. | Test và trạng thái bản sao. |
| Offboarding A | Thu hồi credentials, xóa/hạn chế dữ liệu theo điều kiện, xử lý backup. | Vendor confirmation/contractual evidence và lịch xử lý. |
| Yêu cầu quyền | Kiểm tra workflow ở cả B và bản tồn dư của A khi liên quan. | Case log có trạng thái chính xác. |

**Lesson learned:** offboarding là giai đoạn **tiếp tục quản trị dữ liệu**, không phải điểm kết thúc tự động khi ngừng giao dịch.

## 34. Bộ kiểm thử thay đổi dịch vụ

Các test dưới đây là **mẫu tiêu chí chấp nhận** cho hệ thống theo dõi; dùng dữ liệu giả và quyền test phù hợp.

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **SC-01** | SDK chỉ sửa lỗi nội bộ, payload/recipient không đổi. | Ghi decision có bằng chứng và test phù hợp, không review vô hạn. |
| **SC-02** | SDK gửi thêm `device_identifier`. | Phát hiện schema/payload diff, kích hoạt review. |
| **SC-03** | SDK tự bật event analytics mới. | Chặn/đánh giá purpose, lựa chọn và luồng trước bật. |
| **SC-04** | Vendor thêm subprocessor. | Có notice, vai trò, dữ liệu, địa điểm và đánh giá theo hợp đồng/luật. |
| **SC-05** | Subprocessor mới được thông báo nhưng không có data scope. | Trạng thái thiếu facts, không tự phê duyệt. |
| **SC-06** | Vendor chuyển vùng lưu log. | Cập nhật transfer/location review và baseline khi cần. |
| **SC-07** | Vùng chính không đổi nhưng support access từ nơi khác. | Không bỏ qua khả năng truy cập từ xa. |
| **SC-08** | Vendor tăng retention log. | Đánh giá cần thiết, notice/contract/rights; không mặc định tiếp tục. |
| **SC-09** | Tệp bị đưa vào DLQ không có TTL. | Phát hiện vòng đời bản sao mới, thêm Owner/quyền/xóa. |
| **SC-10** | Vendor bật dùng prompt để cải thiện AI. | Review purpose/recipient và điều kiện dữ liệu/luật. |
| **SC-11** | Model output mới gắn learner ID. | Đánh giá dữ liệu dẫn xuất, tác hại và quyền. |
| **SC-12** | API trả thêm support notes dù UI không hiện. | Field allowlist test chặn disclosure dư. |
| **SC-13** | Nâng SDK trộn B2C/B2B theo email. | Test identity/tenant phát hiện sai scope. |
| **SC-14** | Token vendor được nâng từ send sang read_all. | Least privilege/security review chặn quyền thừa. |
| **SC-15** | Thông báo vendor đến email người đã rời nhóm. | Routing/backup Owner phát hiện và tiếp nhận. |
| **SC-16** | Notice đến sau ngày thay đổi có hiệu lực. | Escalate unreviewed active change, kiểm tra tác động. |
| **SC-17** | Chỉ có release note “no impact”, không có payload evidence. | Không dùng làm bằng chứng đủ cho thay đổi rủi ro. |
| **SC-18** | Phản đối subprocessor theo hợp đồng nhưng vendor chưa phản hồi. | Không coi “đã phản đối” là đã dừng xử lý; theo dõi trạng thái. |
| **SC-19** | Bản vá bảo mật khẩn cấp cần áp ngay. | Emergency path có scope, quyết định, hậu kiểm và điều kiện luật. |
| **SC-20** | Feature flag bật sau deploy mà không có PR. | Runtime drift detection và release review. |
| **SC-21** | CI cho phép SDK mới dù thiếu change record. | Gate phát hiện liên kết service và yêu cầu quyết định phù hợp. |
| **SC-22** | Vendor đã cập nhật retention nhưng contract chưa đổi. | Phát hiện chênh lệch, review/legal escalation. |
| **SC-23** | Xóa tại nguồn nhưng vendor vẫn giữ raw event. | DSAR downstream test phát hiện, không báo hoàn tất sai. |
| **SC-24** | Export migration mất số 0 đầu của learner ref. | Kiểm tra data integrity, không gán nhầm chủ thể. |
| **SC-25** | Vendor cũ còn API keys khi hợp đồng kết thúc. | Offboarding thu hồi/tắt đường truy cập. |
| **SC-26** | Vendor cũ còn bản backup thuộc ngoại lệ giữ. | Ghi trạng thái đúng, hạn chế sử dụng và lịch xử lý. |
| **SC-27** | Khách B2B nhận thêm điểm AI sau đổi report service. | Recipient/purpose risk review trước khi bật. |
| **SC-28** | Dữ liệu nhạy cảm xuất hiện trong log sau upgrade. | Test log minimization, containment khi cần. |
| **SC-29** | Vendor đổi cơ chế thông báo sự cố. | Contact/escalation và hợp đồng được review, test. |
| **SC-30** | Chứng cứ hậu deploy không khớp baseline được duyệt. | Không đóng VERIFIED; cô lập/khắc phục và review. |

### Tối thiểu ba lớp kiểm thử

- **Static/contract:** phiên bản, cấu hình, thông báo, yêu cầu, schema và hợp đồng.
- **Dynamic/runtime:** endpoint, payload, recipient, IAM, region, cache, DLQ, quyền theo tenant.
- **Lifecycle:** retention, xóa, sửa, quyền của chủ thể, migration và ngừng dịch vụ.

**Một test có trạng thái PASS trên API không chứng minh vendor không có xử lý backend khác.** Cần cả cam kết/bằng chứng vendor, luồng thông báo và khả năng kiểm tra trong giới hạn phù hợp.

## 35. Chỉ số theo dõi có ý nghĩa

Các KPI cần giúp phát hiện **thay đổi không được quản lý hoặc chưa được kiểm chứng**, không khuyến khích nhóm che giấu thông tin để giảm số ticket.

| Chỉ số | Dùng để làm gì? | Cẩn trọng khi diễn giải |
|---|---|---|
| Tỷ lệ dịch vụ có baseline và Owner hiện hành. | Xác định điểm mù inventory. | Catalog đầy đủ chưa chứng minh vận hành đúng. |
| Số thông báo chưa phân loại trước ngày hiệu lực. | Ưu tiên review và phụ thuộc vendor. | Không đặt deadline tùy ý nếu thiếu thỏa thuận thực tế. |
| Tỷ lệ SDK/API change có payload diff test. | Đo kiểm soát thực thi. | Không phát hiện backend subprocessor qua packet capture. |
| Số field/endpoint/recipient drift ngoài allowlist. | Phát hiện luồng dữ liệu ngoài phạm vi. | Một field nhạy cảm có thể nghiêm trọng hơn nhiều trường nhỏ. |
| Số subprocessor/region chưa đánh giá. | Giám sát chuỗi xử lý. | Số vendor nhiều không tự kết luận rủi ro cao. |
| Tỷ lệ change approval có scope/version. | Chặn “approved forever”. | Một chữ ký không thay điều kiện pháp luật. |
| Số thay đổi đã triển khai trước review. | Chỉ ra lỗ hổng governance. | Phân loại cả emergency change có thẩm quyền. |
| Kết quả hậu kiểm trễ hoặc thiếu. | Ngăn thay đổi được duyệt trên giấy nhưng drift ngoài thực tế. | Không tự đóng ticket khi vendor không trả lời. |
| Yêu cầu quyền còn chờ ở vendor. | Đo khả năng xử lý downstream. | Cần xem ngoại lệ giữ hợp lệ và status thật. |
| Tỷ lệ dịch vụ offboard có chứng cứ thu hồi/xử lý dữ liệu. | Hạn chế bản sao tồn dư. | Ngừng trả phí không phải bằng chứng xóa. |
| Số thay đổi AI/purpose mới qua impact review. | Kiểm soát tác hại mới đối với cá nhân. | Review không có nghĩa được dùng mọi dữ liệu. |
| Số incident liên quan service change. | Phát hiện thay đổi gây lộ/sai mục đích. | Không có sự cố được báo không đồng nghĩa không có sự cố. |

**Không tự tối ưu “0 privacy-relevant changes”**: con số 0 có thể nghĩa là không ai nhận diện hoặc báo cáo thay đổi. Mục tiêu là **tính minh bạch, phân loại đúng, quyết định phù hợp và xác minh được**.

## 36. Anti-pattern cần tránh

1. **“Vendor đã được duyệt một lần nên mọi phiên bản đều hợp lệ.”** Approval phải gắn hoạt động, scope, dữ liệu và điều kiện.
2. **“Minor release không ảnh hưởng privacy.”** Semver không cho biết recipient/purpose.
3. **“SLA không đổi nên không cần review.”** Dữ liệu/retention có thể đổi dù uptime ổn định.
4. **“Không thêm PII thì không có processing change.”** Recipient, mục đích, vùng xử lý hoặc thời hạn vẫn có thể thay.
5. **“Chỉ cần vendor email xác nhận tuân thủ.”** Phải xem điều kiện và payload thực.
6. **“Có DPA là xong.”** Cần kiểm tra việc tuân thủ và cập nhật thực tế.
7. **“Subprocessor nào cũng cần consent của mọi học viên.”** Nghĩa vụ tùy luật/hợp đồng, không thể khái quát.
8. **“Đã gửi phản đối nghĩa là vendor đã ngừng.”** Cần xác nhận tình trạng và hệ quả.
9. **“Đổi domain là phát hiện đủ mọi bên xử lý.”** Vendor có thể thay backend không hiện ở client.
10. **“Cùng region chính thì không có transfer khác.”** Log, support và backup có thể ở nơi khác.
11. **“Remote support không xử lý dữ liệu vì không lưu bản sao.”** Truy cập/dùng dữ liệu vẫn cần đánh giá.
12. **“SDK chỉ nhận email nhưng auto-capture tùy ý cũng được.”** Cần allowlist và mục đích.
13. **“Vô tình bật analytics có thể hợp thức hóa sau.”** Cần xử lý thay đổi đã hoạt động theo quy trình.
14. **“Tắt SDK sẽ xóa dữ liệu đã gửi.”** Vendor/cache/log có thể còn bản sao.
15. **“Dùng AI mới nhưng không đổi schema là không sao.”** Cách dùng/purpose/output/recipient có thể đổi.
16. **“AI score chỉ là dữ liệu kỹ thuật.”** Suy luận gắn người có thể gây tác hại.
17. **“Mọi yêu cầu change đều cần hội đồng lớn.”** Quản trị theo rủi ro, có luồng gọn khi không đổi xử lý.
18. **“Emergency patch miễn mọi nghĩa vụ.”** Cần thẩm quyền, bằng chứng, hậu kiểm và điều kiện không thể miễn.
19. **“Không thấy log gửi đi nghĩa là vendor không xử lý.”** Có xử lý backend hoặc log thiếu.
20. **“Ký hợp đồng mới nghĩa là xóa xong ở vendor cũ.”** Phải đối soát bản sao và quyền.
21. **“Ngừng trả phí là đã xóa.”** Không phải bằng chứng.
22. **“Không có Owner thì để team kỹ thuật tự quyết hết.”** Cần người sở hữu mục đích/dữ liệu và legal/security khi phù hợp.
23. **“Privacy notice đúng một lần là đủ mãi.”** Cần cập nhật khi data flow/mục đích thay đổi theo điều kiện luật.
24. **“Chỉ kiểm tra trước deploy.”** Remote flags và subprocessor có thể đổi sau.
25. **“Dùng dữ liệu thật để test cho chính xác.”** Ưu tiên dữ liệu giả, giảm dữ liệu và quyền test.
26. **“Một change record có status APPROVED đủ cho mọi vùng, tenant, phiên bản.”** Cần scope cụ thể.
27. **“Không có khiếu nại từ người học thì không có tác hại.”** Người bị ảnh hưởng có thể không biết.
28. **“Security và privacy là một việc.”** An toàn bổ trợ nhưng không thay purpose/notice/rights.
29. **“Processor và third party là hai tên gọi giống nhau.”** Tư cách phụ thuộc hoạt động/luật.
30. **“Vendor đảm bảo xóa trong brochure là đủ.”** Cần cơ chế và evidence phù hợp.

## 37. Hỏi nhanh — trả lời theo tình huống

**Hỏi: Nếu nhà cung cấp đổi logo, tên giao diện hoặc sửa lỗi CSS, có phải Privacy review không?**

Không mặc định. Nếu có bằng chứng không ảnh hưởng **dữ liệu, purpose, recipients, locations, security, retention hoặc quyền**, có thể xử lý theo luồng kỹ thuật gọn. Vẫn lưu dấu vết theo mức phù hợp để chứng minh vì sao không cần review sâu.

**Hỏi: Vendor thông báo thêm subprocessor, còn service Owner không phản hồi. Xem như tự chấp thuận được không?**

Không tự kết luận. Cần xem **cơ chế thông báo, chấp thuận/phản đối và hiệu lực** trong hợp đồng/law, thời điểm và điều kiện thực tế. Nếu thiếu thông tin bắt buộc, chưa thể coi là đã đáp ứng; chuyển theo đầu mối có thẩm quyền.

**Hỏi: Bên xử lý phụ mới có chứng nhận bảo mật, có thể bỏ qua review không?**

Không. Chứng nhận có thể là **một phần bằng chứng kiểm soát**, nhưng cần xem **mục đích, loại dữ liệu, người nhận, vai trò, nơi xử lý và vòng đời**.

**Hỏi: Chỉ thay AI model version, API output shape không đổi. Có cần đánh giá?**

Có thể cần nếu thay đổi **nguồn dữ liệu, độ tin cậy, ý nghĩa nhãn, tác động tới người học, mục đích, người nhận hoặc retention**. Nếu các chiều này không đổi và có bằng chứng phù hợp, mức review có thể nhẹ hơn.

**Hỏi: Nếu backend vendor thay đổi mà LearnHub không kiểm tra trực tiếp được thì làm sao?**

Dùng **thông báo/hợp đồng, quyền audit hoặc báo cáo độc lập khi phù hợp, câu hỏi cụ thể, kiểm soát phạm vi dữ liệu gửi đi và phương án thay thế**. Ghi nhận phần không thể xác minh là **uncertainty**, không tự kết luận là không có rủi ro.

**Hỏi: Khi vendor tăng thời hạn lưu, có thể chỉ sửa retention field trong catalog?**

Không đủ. Cần **đánh giá mục đích, điều kiện luật/hợp đồng, bản sao, thông báo/quyền khi cần và kiểm tra cấu hình thực**. Catalog phải phản ánh quyết định và luồng thực, không thay thế chúng.

**Hỏi: Đổi nhà cung cấp có phải luôn là chuyển dữ liệu sang bên thứ ba theo một định nghĩa luật không?**

Cần xem **bên nhận, vai trò, địa điểm và luật áp dụng**. Đổi vendor là sự kiện cần review dữ liệu và hợp đồng; thuật ngữ pháp lý chính xác không thể suy chỉ từ chữ “đổi”.

## 38. Bài tập thực hành có lời giải

### Bài 1 — Nâng SDK nhưng “no API changes”

**Tình huống:** release note ghi không có thay đổi API, nhưng network test phát hiện gửi thêm `raw_page_url`.

**Lời giải gợi ý:** Phân biệt API interface với **data flow thực**. Tạo change diff, xác định URL chứa thông tin cá nhân hay token, recipient, mục đích, thời hạn; chặn field chưa duyệt và đánh giá review trước bật.

### Bài 2 — Subprocessor mới thông báo sát ngày hiệu lực

**Tình huống:** vendor báo bổ sung nhà thầu log nhưng không nêu quốc gia, trường hay thời hạn, ngày hiệu lực gần kề.

**Lời giải gợi ý:** Ghi `FACTS_REQUESTED`, hỏi các thông tin bắt buộc, xem cơ chế hợp đồng/thời hạn, đánh giá đường thay thế hoặc hoãn luồng mới. Không gán `APPROVED` vì “không còn thời gian”.

### Bài 3 — Vendor đổi nơi hỗ trợ từ xa

**Tình huống:** lưu trữ ở vùng cũ, nhưng đội hỗ trợ vendor có thể xem log từ vùng khác.

**Lời giải gợi ý:** Tách **vị trí lưu** và **vị trí truy cập**, kiểm tra quyền/log chứa gì, recipient, thời gian, pháp luật transfer khi liên quan và biện pháp tối thiểu hóa.

### Bài 4 — Phân tích click mở thư

**Tình huống:** đội Growth muốn bật tính năng tracking mở email của vendor đang dùng để gửi nhắc khóa.

**Lời giải gợi ý:** Đây có thể là **mục đích và loại dữ liệu hành vi mới**. Xem căn cứ, thông báo/lựa chọn khi cần, recipient, dữ liệu tối thiểu, retention và khả năng giữ hoạt động gửi thư dịch vụ tách biệt.

### Bài 5 — Vendor giữ prompt AI để training

**Tình huống:** provider đổi điều khoản mặc định cho phép giữ prompt, ticket Support sẽ được đưa vào chatbot AI.

**Lời giải gợi ý:** Đánh giá lại purpose, role của provider, dữ liệu nhạy cảm, thời hạn, subprocessor, quyền và PIA/DPIA khi phù hợp. Không xem “cùng API endpoint” là cùng hoạt động xử lý.

### Bài 6 — Xóa tại nguồn nhưng log mới không hỗ trợ xóa

**Tình huống:** một bản cập nhật gửi raw events sang log vendor không có API xóa theo subject.

**Lời giải gợi ý:** Đây là thay đổi quyền/vòng đời cần review. Hỏi cơ chế search, xóa/hạn chế, TTL, ngoại lệ hợp lệ và khả năng giảm dữ liệu; không tuyên bố DSAR hoàn tất nếu chỉ xóa tại nguồn.

### Bài 7 — Khẩn cấp vá lỗi bảo mật

**Tình huống:** vendor phải vá lỗ hổng ngay nhưng bản mới có thêm telemetry mặc định bật.

**Lời giải gợi ý:** Dùng emergency path có thẩm quyền để bảo vệ dịch vụ, xem khả năng tắt telemetry, hạn chế phạm vi, bằng chứng và hậu kiểm. Không lấy lý do an toàn làm giấy phép cho dữ liệu không cần.

### Bài 8 — Đã phê duyệt vendor từ năm trước

**Tình huống:** Product nói không cần review vì vendor có trạng thái APPROVED trong procurement.

**Lời giải gợi ý:** Kiểm tra **approval scope/version, processing activity, fields, subprocessor, region, purpose, retention**; sự phê duyệt vendor không tự bao gồm mọi thay đổi tương lai.

### Bài 9 — Đổi hệ thống báo cáo B2B

**Tình huống:** dịch vụ báo cáo mới gộp tài khoản B2C với B2B theo email để tạo dashboard.

**Lời giải gợi ý:** Nguy cơ sai người nhận và purpose. Cần record-level tenant/program authorization, trường allowlist, test hồ sơ nhiều ngữ cảnh và xem điều kiện pháp lý/chia sẻ.

### Bài 10 — Chấm dứt vendor lưu trữ

**Tình huống:** đã chuyển tệp sang dịch vụ mới nhưng vendor cũ còn bản sao backup trong một thời gian.

**Lời giải gợi ý:** Ghi rõ trạng thái và điều kiện giữ hợp lệ, thu hồi quyền và hạn chế sử dụng, yêu cầu xác nhận/lịch xóa, test DSAR, không hứa “đã xóa hết”.

### Bài 11 — Một thông báo không có owner

**Tình huống:** vendor gửi thông báo vào email của nhân viên đã nghỉ, không ai biết dịch vụ sắp đổi.

**Lời giải gợi ý:** Dùng group queue với backup Owner, service registry liên kết notification channel, deadline và escalation. Quy trình cần phát hiện thay đổi độc lập qua dependency/runtime.

### Bài 12 — Phát hiện tính năng đã bật trước review

**Tình huống:** feature flag remote bắt đầu gửi IP/device ID trước khi ticket change có phê duyệt.

**Lời giải gợi ý:** Không phê duyệt hồi tố để đóng ticket. Cô lập khi phù hợp, thu chứng cứ, xác định data/recipient/time, chuyển Security/Privacy/Legal đánh giá incident/tác hại/nghĩa vụ, khắc phục và kiểm thử lại.

## 39. Checklist vận hành theo dõi thay đổi dịch vụ

- [ ] **Inventory:** mọi vendor/service có ID, Owner, purpose và hoạt động xử lý được xác định?
- [ ] **Baseline:** biết trường dữ liệu, nguồn, recipient, role, subprocessor, region, retention và quyền?
- [ ] **Chứng cứ:** baseline có nguồn từ hợp đồng, cấu hình và test thực, không chỉ tài liệu marketing?
- [ ] **Thông báo:** kênh vendor notice, subprocessor list và release feed có đầu mối nhóm/dự phòng?
- [ ] **Nguồn độc lập:** có dependency/SDK diff, network test, data catalog và runtime drift?
- [ ] **Change request:** có ngày nhận/hiệu lực, phiên bản trước–sau, trường và recipient diff?
- [ ] **Phân loại:** đã tách service change, processing change, contractual/security change và incident?
- [ ] **Không tự hạ mức:** patch/minor/no-impact label không thay factual assessment?
- [ ] **Data minimization:** mọi field mới có mục đích/nền tảng cần thiết, có thể loại bỏ không?
- [ ] **Purpose:** dùng dữ liệu cho AI, analytics hoặc quảng cáo mới đã được review riêng?
- [ ] **Recipients:** vendor/subprocessor, vai trò, người nhận tiếp theo đã rõ?
- [ ] **Locations:** lưu, log, backup, support remote và transfer đã được đánh giá khi cần?
- [ ] **Contract/DPA:** phạm vi, thông báo, quyền phản đối/chấp thuận, security, rights và exit đúng thỏa thuận?
- [ ] **Legal/privacy:** căn cứ, notice, lựa chọn, điều kiện cho dữ liệu nhạy cảm và PIA/DPIA được đánh giá theo luật?
- [ ] **Security/IAM:** quyền mới, vendor support, secret/token, audit và incident contacts đã được xem?
- [ ] **Lifecycle:** retention, DLQ, log, backup, quyền sửa/xóa/hạn chế được kiểm tra?
- [ ] **B2B/B2C:** không gộp danh tính hoặc báo cáo sai tenant/program khi đổi API/SDK?
- [ ] **AI:** input/output/model/embedding, version và người nhận có review độ tin cậy/tác hại?
- [ ] **Release gate:** thay đổi chưa có điều kiện bắt buộc không tự được bật trong production?
- [ ] **Emergency path:** có cách xử lý khẩn cấp có thẩm quyền, phạm vi, bằng chứng và hậu kiểm?
- [ ] **Approval scope:** quyết định phê duyệt gắn service/activity/version/data/recipient, không phải “vendor forever”?
- [ ] **Hậu triển khai:** payload, endpoint, config, region, quyền, TTL và DSAR khớp baseline mới?
- [ ] **Remote flag:** có theo dõi thay đổi không qua pull request/CI?
- [ ] **Vendor response:** câu hỏi chưa được giải đáp không tự chuyển thành PASS?
- [ ] **Unauthorized change:** có playbook containment, bằng chứng và incident assessment?
- [ ] **Offboarding:** dữ liệu bản sao, backup, service token và quyền vendor cũ được xử lý?
- [ ] **RACI:** Business/Data Owner, Engineering, Privacy/Legal, Security, Procurement có trách nhiệm rõ?
- [ ] **Test:** có positive/negative, payload diff, multi-tenant, rights và rollback/migration tests?
- [ ] **Audit:** hồ sơ change có quyết định, Owner, chứng cứ và hậu kiểm; không chứa raw PII không cần?
- [ ] **Theo dõi tiếp:** có lịch/trigger giám sát vendor, subprocessor và xử lý dữ liệu sau khi đóng thay đổi?

## 40. Tóm tắt và ghi nhớ

**Theo dõi thay đổi dịch vụ** là một công việc **liên tục**, không kết thúc ở ngày chọn vendor hay ký DPA. Với bên xử lý và bên thứ ba, thay đổi đáng chú ý không chỉ là tính năng hoặc version, mà là **bất kỳ thay đổi thực tế nào liên quan đến dữ liệu cá nhân, mục đích, bên nhận, chuỗi subprocessor, khu vực xử lý, quyền, bảo mật, thời hạn hoặc khả năng thực hiện quyền của chủ thể**.

Hãy sử dụng chuỗi: **Baseline được kiểm chứng → phát hiện từ nhiều nguồn → diff dữ liệu/mục đích/recipient/địa điểm/retention → phân loại theo bối cảnh → đánh giá điều kiện bắt buộc và tác hại → quyết định có scope → kiểm thử trước triển khai → hậu kiểm thực tế → cập nhật inventory/contract/rights → tiếp tục theo dõi**.

**Thông điệp cuối:** Một dịch vụ “vẫn hoạt động bình thường” không bảo đảm **dữ liệu cá nhân vẫn được xử lý như trước**. Bảo vệ quyền riêng tư đòi hỏi biết **điều gì đã đổi, ai có quyền quyết định, dữ liệu đi đâu, người học có thể chịu tác động gì, và bằng chứng nào xác nhận hoạt động xử lý còn đúng mục đích và điều kiện đã được đánh giá**.
