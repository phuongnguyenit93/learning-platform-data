# Gắn chủ sở hữu cho từng loại dữ liệu

> **Chương:** Khám phá và lập bản đồ dữ liệu  
> **Phạm vi:** Xác định người chịu trách nhiệm đối với từng loại dữ liệu cá nhân và hoạt động xử lý dữ liệu; gắn trách nhiệm với mục đích thu thập, thông báo minh bạch, Privacy by Design, kiểm soát chia sẻ, thời hạn lưu giữ, xóa dữ liệu, quyền của chủ thể và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **data owner (chủ sở hữu dữ liệu theo nghĩa quản trị nội bộ)** là gì, phân biệt với **chủ thể dữ liệu**, **bên kiểm soát dữ liệu**, **bên xử lý**, **data steward** và **data custodian**.
2. Thiết kế quy trình gắn một **đầu mối chịu trách nhiệm rõ ràng** cho từng nhóm dữ liệu và từng mục đích xử lý trong bản đồ dữ liệu.
3. Lập **data inventory** có thông tin chủ sở hữu, hệ thống, bên nhận, thời hạn lưu và đường xử lý yêu cầu quyền riêng tư.
4. Dùng ma trận **RACI** để làm rõ ai quyết định, ai triển khai, ai cần tham vấn và ai cần được thông báo.
5. Xử lý tình huống dữ liệu tồn tại ở nhiều hệ thống, nhiều phòng ban, nhiều đối tác, hoặc khi tổ chức thay đổi nhân sự và cơ cấu.
6. Xây dựng tiêu chí kiểm tra quyền sở hữu dữ liệu trong quá trình phát triển sản phẩm, tích hợp bên ngoài, PIA/DPIA, lưu giữ và xóa.

## 1. Vì sao mỗi loại dữ liệu cần có người chịu trách nhiệm?

Hãy hình dung ứng dụng thương mại điện tử thu thập email để gửi biên nhận. Email sau đó xuất hiện trong cơ sở dữ liệu đơn hàng, công cụ hỗ trợ khách hàng, dịch vụ gửi thư, log lỗi và kho phân tích. Khi một khách hàng hỏi: “Ai dùng email của tôi, dùng để làm gì và làm sao xóa?”, các nhóm đưa ra câu trả lời khác nhau:

- Nhóm sản phẩm nói dữ liệu thuộc đội Backend vì họ tạo API.
- Đội Backend nói dữ liệu thuộc Marketing vì Marketing sử dụng danh sách khách.
- Marketing nói họ chỉ nhận dữ liệu từ Data Platform.
- Data Platform nói họ chỉ lưu theo yêu cầu của các nhóm khác.
- Đối tác gửi thư nói họ xử lý theo hợp đồng và chờ chỉ dẫn từ khách hàng doanh nghiệp.

Vấn đề không chỉ là dữ liệu được lưu ở đâu, mà là **không ai được giao trách nhiệm ra quyết định và điều phối vòng đời dữ liệu**. Hệ quả có thể là thu thập ngoài mục đích, chia sẻ không được rà soát, không biết hạn lưu hoặc không hoàn tất yêu cầu xóa.

**Gắn chủ sở hữu dữ liệu** giúp kết nối ba yếu tố:

1. **Dữ liệu:** tập trường, nguồn, loại dữ liệu cá nhân, hệ thống và các bản sao.
2. **Mục đích:** tại sao xử lý, căn cứ xử lý phù hợp, ai được dùng và đến khi nào.
3. **Trách nhiệm:** ai có thẩm quyền quyết định trong phạm vi nội bộ, ai thực hiện kiểm soát, ai giám sát và ai phải chứng minh kết quả.

Không thể có Privacy by Design hữu hiệu nếu các nhóm phát triển không biết ai phê duyệt việc thêm trường dữ liệu hoặc thay đổi mục đích sử dụng.

## 2. Hiểu đúng về “chủ sở hữu dữ liệu”

### 2.1. Data owner không có nghĩa là sở hữu con người hay quyền cá nhân

Trong quản trị dữ liệu, **data owner** thường là **vai trò nội bộ** được tổ chức giao trách nhiệm về một lĩnh vực, tập dữ liệu hoặc hoạt động xử lý: quyết định yêu cầu nghiệp vụ, mục đích sử dụng trong thẩm quyền được ủy quyền, chất lượng, quyền truy cập cần thiết, lưu giữ và xử lý ngoại lệ.

Cụm từ “data owner” **không đồng nghĩa với quyền sở hữu tuyệt đối đối với thông tin cá nhân**, không cho phép tự do bán, chia sẻ hoặc dùng dữ liệu vào bất cứ mục đích nào.

Người mà thông tin nói về họ vẫn là **chủ thể dữ liệu (data subject)** với các quyền liên quan theo pháp luật áp dụng. Việc tổ chức chỉ định một người chịu trách nhiệm nội bộ không làm mất các quyền đó.

### 2.2. Phân biệt các vai trò

| Vai trò | Trách nhiệm điển hình | Ví dụ trong hệ thống bán hàng |
| --- | --- | --- |
| **Chủ thể dữ liệu (data subject)** | Người mà dữ liệu cá nhân liên quan; có các quyền tương ứng theo quy định | Khách hàng có email và lịch sử giao dịch |
| **Bên kiểm soát dữ liệu (controller hoặc vai trò tương đương tùy luật)** | Tổ chức/cá nhân quyết định mục đích và phương tiện xử lý theo định nghĩa pháp lý áp dụng | Doanh nghiệp quyết định thu email để giao dịch |
| **Bên xử lý dữ liệu (processor hoặc vai trò tương đương)** | Xử lý dữ liệu theo vai trò và chỉ dẫn/hợp đồng phù hợp | Nhà cung cấp gửi email thay mặt doanh nghiệp |
| **Data owner nội bộ** | Chịu trách nhiệm giải trình về nhóm dữ liệu/mục đích trong phạm vi được giao | Trưởng bộ phận Thương mại điện tử phụ trách hồ sơ đơn hàng |
| **Data steward** | Duy trì định nghĩa, metadata, chất lượng, danh mục, trạng thái và điều phối tác vụ thường ngày | Chuyên viên quản trị danh mục dữ liệu khách hàng |
| **Data custodian / system operator** | Vận hành hạ tầng, triển khai kiểm soát, lưu trữ, sao lưu, xóa và giám sát theo quyết định | Đội Database hoặc Cloud Platform |
| **System owner** | Chịu trách nhiệm vận hành một ứng dụng hoặc dịch vụ | Người phụ trách CRM |
| **Privacy/DPO hoặc đầu mối tương ứng** | Tư vấn, giám sát yêu cầu quyền riêng tư, đánh giá rủi ro, phối hợp xử lý quyền | Bộ phận Privacy |
| **Security** | Đánh giá an ninh, kiểm soát truy cập, mã hóa, giám sát và ứng phó sự cố | Đội Information Security |
| **Legal/Compliance** | Xác minh nghĩa vụ, cơ sở/điều kiện xử lý, các yêu cầu lưu giữ hoặc chuyển dữ liệu theo quy định | Bộ phận Pháp lý |

Tên vai trò có thể khác giữa các tổ chức. Đặc biệt, vai trò pháp lý của controller/processor phải xác định theo **thực tế quyết định mục đích và cách xử lý**, không chỉ dựa vào nhãn “owner” trên bảng metadata. Một tổ chức có thể vừa kiểm soát dữ liệu ở một luồng vừa xử lý dữ liệu theo chỉ dẫn ở luồng khác.

**Ví dụ quan trọng:** Nhân viên CRM được gắn là owner của “danh sách email tiếp thị” không tự động có quyền dùng email giao dịch để quảng cáo. Việc thay đổi mục đích vẫn phải được đánh giá theo căn cứ xử lý, tính cần thiết, thông báo và các quyền của chủ thể.

## 3. Nên gắn owner ở cấp độ nào?

Một ứng dụng có thể chứa hàng trăm cột, một khách hàng có thể xuất hiện ở nhiều hệ thống, và một trường có thể phục vụ nhiều mục đích. Gắn duy nhất “Database Team” làm chủ sở hữu toàn bộ dữ liệu thường quá thô.

Các mức quản lý thường thấy:

| Mức | Ví dụ | Khi nào hữu ích? | Giới hạn |
| --- | --- | --- | --- |
| **Data domain** | Khách hàng, đơn hàng, nhân sự, thanh toán | Gắn trách nhiệm quản trị cấp cao | Chưa đủ để quyết định hạn lưu của từng tập trường |
| **Data product/dataset** | Bảng đăng ký hội thảo, tập hồ sơ hỗ trợ | Gắn owner cho dữ liệu được công bố hoặc chia sẻ cụ thể | Một dataset có thể chứa nhiều mục đích |
| **Data category** | Thông tin liên hệ, vị trí, lịch sử mua hàng | Xác định mức nhạy cảm và biện pháp bảo vệ | Cùng loại dữ liệu có thể phục vụ các mục đích khác nhau |
| **Processing activity/purpose** | Gửi vé, chống gian lận, bản tin tiếp thị | Xác định căn cứ, thông báo, lưu giữ và quyền | Cần liên kết tới hệ thống và dữ liệu thực tế |
| **System / storage** | PostgreSQL, CRM, Kafka, S3 | Gắn custodian vận hành và kiểm soát kỹ thuật | Không thay thế owner chịu trách nhiệm nghiệp vụ |

**Cách thực hành:** thiết kế bản ghi quản trị theo tổ hợp **nhóm dữ liệu + mục đích xử lý + luồng/hệ thống chính**, có một **accountable owner** được chỉ định và các bên phối hợp. Một owner có thể quản lý nhiều bản ghi; một nhóm dữ liệu cũng có thể cần **nhiều bản ghi theo các mục đích khác nhau**.

Ví dụ cùng là email:

- **Email gửi biên nhận:** owner nghiệp vụ thuộc nhóm Đơn hàng; phục vụ giao dịch.
- **Email nhận bản tin:** owner thuộc nhóm Marketing; mục đích và lựa chọn/căn cứ khác.
- **Email trong hồ sơ hỗ trợ:** owner thuộc nhóm Chăm sóc khách hàng; thời hạn riêng.
- **Email trong log ứng dụng:** owner của luồng logging phối hợp với Security và hệ thống nguồn để loại bỏ hoặc giảm thông tin cá nhân không cần thiết.

Nếu bắt buộc có **một owner cấp domain**, vẫn cần xác định rõ ai chịu trách nhiệm từng mục đích và các bản sao; việc có một owner cấp cao không làm mất trách nhiệm chi tiết.

## 4. Những thông tin phải ghi trong bản đồ dữ liệu

Mỗi record kiểm kê dữ liệu (data inventory) nên trả lời câu hỏi: **dữ liệu gì, của ai, vì sao tồn tại, nằm ở đâu, ai dùng, đến khi nào, ai chịu trách nhiệm và cơ chế nào bảo vệ?**

### 4.1. Trường metadata đề xuất

| Nhóm metadata | Trường ví dụ | Ý nghĩa |
| --- | --- | --- |
| Danh tính | `dataset_id`, `data_category`, `description` | Mã ổn định, định nghĩa nghiệp vụ và nhóm dữ liệu |
| Chủ thể | `data_subject_group`, `sensitivity` | Khách hàng/nhân viên/đối tác; mức rủi ro theo ngữ cảnh |
| Mục đích | `processing_purpose`, `lawful_basis` | Vì sao xử lý và căn cứ phù hợp đã được xem xét |
| Nguồn | `source_system`, `collection_point` | Form/API, hệ thống phát sinh, đối tác |
| Luồng | `downstream_systems`, `recipients` | Kho nhận dữ liệu, dịch vụ ngoài, phạm vi chia sẻ |
| Trách nhiệm | `accountable_owner`, `data_steward`, `technical_custodian` | Ai chịu trách nhiệm, ai quản metadata, ai thực hiện kỹ thuật |
| Hành động được phép | `permitted_uses`, `access_policy` | Phạm vi nghiệp vụ, người/vai trò được truy cập |
| Vòng đời | `retention_trigger`, `retention_rule`, `deletion_workflow` | Thời điểm tính hạn, tiêu chí lưu và cách xóa |
| Quyền chủ thể | `rights_contact`, `rights_procedure` | Nơi chuyển yêu cầu truy cập, sửa, xóa và các quyền liên quan |
| Quản trị | `status`, `last_reviewed_at`, `policy_version` | Đã phê duyệt, cần rà soát hay đã ngừng sử dụng |
| Rủi ro | `pia_reference`, `third_party_review` | Dấu vết đánh giá tác động và bên nhận |

Không nhất thiết cần tất cả trường cho mọi hệ thống ngay ngày đầu. Nhưng tối thiểu phải có **chủ sở hữu có trách nhiệm, mục đích, nhóm dữ liệu, hệ thống chính và liên hệ xử lý yêu cầu**; sau đó hoàn thiện bằng chứng cho vòng đời và rủi ro. Metadata nhạy cảm, ví dụ vị trí hệ thống chứa hồ sơ đặc biệt, cũng cần phân quyền truy cập.

### 4.2. Mẫu metadata dưới dạng YAML

Ví dụ minh họa dành cho một hệ thống đăng ký hội thảo; không phải một tệp cấu hình bắt buộc của ứng dụng:

```yaml
dataset_id: event-registration-email
data_category: contact_email
description: Email để gửi vé hội thảo
data_subject_group: event_attendees
source_system: event-registration-api
collection_point: POST /api/event-registrations
processing_purpose: deliver_event_ticket
lawful_basis: reviewed_for_this_processing_activity
accountable_owner:
  role: Event Operations Lead
  team: Event Operations
  contact: owner-directory:event-operations
data_steward:
  team: Data Governance
technical_custodian:
  team: Backend Platform
downstream_systems:
  - ticket-database
  - email-delivery-queue
recipients:
  - service: email-provider
    purpose: deliver_event_ticket
retention_trigger: event_completed_at
retention_rule: governed-by-approved-retention-policy
deletion_workflow: event-registration-erasure
rights_contact: privacy-request-workflow
status: approved
last_reviewed_at: 2026-11-30
policy_version: privacy-inventory-v1
```

Các tên nhóm và đường dẫn quy trình chỉ là **dữ liệu ví dụ**. Trong triển khai thực, `lawful_basis` phải mô tả căn cứ thực tế đã được đánh giá, thay vì dùng giá trị placeholder như ví dụ. `last_reviewed_at` phản ánh thời điểm rà soát thực tế của bản ghi, không phải ngày tạo file tự động.

### 4.3. Owner phải có thể liên hệ và thay thế

Chỉ lưu email cá nhân của một nhân viên làm đầu mối có thể gây “mất owner” khi nhân sự nghỉ việc. Danh mục nên lưu **vai trò hoặc nhóm chính thức** cùng thông tin về người đang được phân công và người thay thế.

Ví dụ:

- `accountable_role = Head of Customer Operations`
- `responsible_team = Customer Operations`
- `owner_directory_id = ...` (tham chiếu hệ thống phân công)
- `delegate_role = Customer Operations Deputy`

Cần kiểm soát quyền cập nhật owner; không cho mọi người tự sửa trường `owner` để chuyển trách nhiệm khi có sự cố.

## 5. Quy trình gắn chủ sở hữu dữ liệu theo sáu bước

### Bước 1 — Khám phá các dữ liệu đang tồn tại

Nguồn khám phá có thể gồm API contract, schema database, tài liệu kiến trúc, cấu hình event bus, SDK, kho file xuất, log, cache, báo cáo BI và danh sách nhà cung cấp. Quét schema tự động là hữu ích, nhưng không thể tự hiểu đầy đủ mục đích và người chịu trách nhiệm.

Cần hỏi cả bên nghiệp vụ lẫn đội kỹ thuật, vì:

- Một trường `user_id` không nói rõ đã được dùng để lập hồ sơ hành vi hay chưa.
- Bảng chỉ chứa `session_id` vẫn có thể liên hệ đến người dùng.
- Dữ liệu đã băm hoặc bí danh hóa vẫn có thể được gắn lại với cá nhân.
- Dữ liệu đã gửi sang email provider hay analytics không còn chỉ nằm trong database nội bộ.

**Đầu ra:** danh sách sơ bộ các dataset, loại dữ liệu, nơi chứa và luồng chuyển.

### Bước 2 — Xác định mục đích và bộ phận ra quyết định

Đối với mỗi tập dữ liệu, hỏi:

1. Ai quyết định **vì sao** thu hoặc dùng dữ liệu?
2. Tính năng hoặc quy trình nào cần dữ liệu để vận hành?
3. Ai có quyền đề xuất thêm trường, chia sẻ đối tác hoặc đổi thời hạn?
4. Ai hiểu được ảnh hưởng nếu dữ liệu bị sai, mất hoặc không còn sử dụng?
5. Đây là xử lý theo mục đích riêng của doanh nghiệp hay xử lý theo chỉ dẫn của tổ chức khác?

Bộ phận sở hữu **nhu cầu nghiệp vụ và mục đích xử lý** thường là ứng viên phù hợp cho vị trí accountable owner. Việc phê duyệt vẫn phải tuân thủ chính sách và nghĩa vụ của tổ chức; owner không thể tự bỏ qua rà soát của Legal/Privacy khi cần.

### Bước 3 — Gán trách nhiệm theo bản ghi dữ liệu–mục đích

Mỗi bản ghi phải có **một đầu mối accountable rõ ràng** để tránh hai nhóm đẩy trách nhiệm cho nhau. Có thể có nhiều người thực hiện và tham vấn.

Một bản ghi đủ rõ nên mô tả được:

> “Đội Event Operations chịu trách nhiệm đối với email trong hoạt động gửi vé hội thảo; Backend Platform vận hành kho dữ liệu; Privacy tư vấn về thông báo, hạn lưu và quyền chủ thể; bên gửi thư xử lý dữ liệu theo phạm vi hợp đồng.”

Khi cùng email phục vụ bản tin, tạo hoặc liên kết bản ghi mục đích **bản tin** với owner tương ứng. Không tự coi việc Event Operations có email gửi vé là quyền chia sẻ email đó sang mục đích tiếp thị.

### Bước 4 — Owner xác nhận và chấp nhận trách nhiệm

Không chỉ điền tên phòng ban vào spreadsheet rồi xem là hoàn thành. Owner cần:

- Xác nhận loại dữ liệu và mục đích mô tả đúng.
- Đồng ý chịu trách nhiệm phối hợp kiểm soát, phân quyền, giới hạn sử dụng, hạn lưu và xử lý yêu cầu quyền riêng tư.
- Chỉ định steward và custodian phù hợp.
- Xác nhận các hệ thống/bên nhận đã biết hoặc bổ sung phần thiếu.
- Hiểu quy trình thay đổi, báo cáo rủi ro và cơ chế chuyển giao khi thay nhân sự.

**Trạng thái `owner_assigned` nên khác `owner_accepted`.** Chỉ số “100% đã nhập tên owner” không phản ánh chất lượng nếu người được ghi tên không biết mình có trách nhiệm.

### Bước 5 — Liên kết owner đến từng luồng và bản sao

Một dataset trong kho chính có thể được sao chép sang cache, queue, CRM, kho phân tích, backup và bên gửi thư. Cần xác định:

- **Accountable owner của mục đích** vẫn chịu trách nhiệm phối hợp quyết định về dữ liệu khi chia sẻ hoặc sao chép theo mục đích đó.
- **Owner của mục đích mới** phải được xác định và phê duyệt khi dữ liệu được dùng vào mục đích độc lập.
- **Custodian của mỗi hệ thống** thực hiện kiểm soát kỹ thuật và cung cấp bằng chứng.
- **Nhà cung cấp bên ngoài** có trách nhiệm được xác định theo vai trò pháp lý, hợp đồng và luồng xử lý thực tế; không coi họ là “owner nội bộ” thay cho bên chịu trách nhiệm của tổ chức.

Nếu một tập dữ liệu được sao chép vào hệ thống phân tích, phải chỉ rõ ai duy trì mapping tới dữ liệu nguồn và ai nhận yêu cầu xóa hoặc thay đổi phạm vi từ owner.

### Bước 6 — Công bố danh mục và rà soát khi thay đổi

Sau khi được xác nhận, metadata cần có cách tra cứu phù hợp cho nhà phát triển, người phê duyệt API, người xử lý yêu cầu quyền và người vận hành. Không nhất thiết công bố dữ liệu gốc; **công bố metadata theo quyền** để các nhóm biết ai chịu trách nhiệm.

Các sự kiện kích hoạt rà soát gồm:

- Thêm trường hoặc loại dữ liệu cá nhân mới.
- Đổi mục đích hoặc phân tích/suy luận dữ liệu theo cách mới.
- Thêm SDK, đối tác, quốc gia lưu trữ hoặc chia sẻ dữ liệu.
- Thay đổi hạn lưu, legal hold, kiến trúc xóa hoặc quy trình quyền chủ thể.
- Thay chủ sản phẩm, chia tách/sáp nhập nhóm hoặc chuyển hệ thống.
- Phát hiện dataset “mồ côi” không có owner, rủi ro hoặc sự cố.

## 6. Sơ đồ liên hệ giữa owner, dữ liệu và hệ thống

```mermaid
flowchart LR
    DS[Chủ thể dữ liệu] --> FORM[Form đăng ký hội thảo]
    FORM --> API[API đăng ký]
    API --> DB[(Kho vé)]
    API --> Q[Hàng đợi gửi vé]
    Q --> EXT[Đối tác gửi email]
    DB --> REPORT[Báo cáo số vé]
    FORM -.->|Lựa chọn riêng nếu áp dụng| MKT[Hệ thống bản tin]

    OWNER[Owner mục đích gửi vé: Event Operations] -.-> API
    OWNER -.-> DB
    OWNER -.-> Q
    CUSTODIAN[Custodian: Backend / Cloud] -.-> DB
    CUSTODIAN -.-> Q
    STEWARD[Steward: Data Governance] -.-> OWNER
    PRIVACY[Privacy / Legal] -.-> OWNER
    MKTOWNER[Owner mục đích bản tin: Marketing] -.-> MKT
```

Các đường nét liền mô tả luồng dữ liệu giả định; nét đứt liên kết tới vai trò quản trị, không biểu diễn dữ liệu chuyển sang owner. Hai owner khác nhau có thể liên quan cùng một email vì **mục đích xử lý khác nhau**; mỗi luồng vẫn phải có kiểm soát và căn cứ tương ứng.

## 7. Phân chia công việc bằng ma trận RACI

RACI giúp tránh việc “mọi người cùng chịu trách nhiệm” nhưng không ai thực hiện. Ý nghĩa các ký hiệu:

- **R — Responsible:** người/đội thực hiện công việc.
- **A — Accountable:** đầu mối cuối cùng chịu trách nhiệm về kết quả trong phạm vi ủy quyền.
- **C — Consulted:** người cần được tham vấn trước quyết định/hành động.
- **I — Informed:** người cần được thông báo kết quả.

Bảng mẫu dành cho hệ thống hội thảo. Đây là **cấu trúc tổ chức minh họa**, cần điều chỉnh theo phân quyền thực tế. Nếu một công việc có A ở phòng ban khác theo quy trình bắt buộc thì phải sửa bảng thay vì máy móc áp dụng mẫu.

| Hoạt động | Owner nghiệp vụ | Data Steward | Backend/Custodian | Privacy | Legal | Security |
| --- | --- | --- | --- | --- | --- | --- |
| Định nghĩa mục đích và dữ liệu cần thu | **A/R** | C | C | C | C | I |
| Cập nhật danh mục/metadata dữ liệu | **A** | **R** | C | C | I | I |
| Thiết kế API chỉ xuất trường cần thiết | **A** | C | **R** | C | I | C |
| Cấp quyền truy cập theo chính sách | **A** | C | **R** | C | I | C |
| Xác định hạn lưu theo nhu cầu nghiệp vụ | **A** | R | C | C | C | I |
| Thực thi job xóa đúng chính sách | **A** | C | **R** | C | C | C |
| Đánh giá chia sẻ tới nhà cung cấp mới | **A** | C | R | C | C | C |
| Điều phối yêu cầu quyền chủ thể | **A** | R | R | C | C | I |
| Triển khai kiểm soát mã hóa/giám sát | I | I | **R** | C | I | **A** |
| Xác định nghĩa vụ lưu giữ pháp lý | C | I | I | C | **A/R** | I |

Trong ma trận trên, một số dòng có nhiều **R** vì phối hợp thực hiện; mỗi dòng có **một A**. Một quy trình tổ chức thực tế có thể trao A việc xử lý yêu cầu chủ thể cho Privacy thay vì owner nghiệp vụ. Điều quan trọng là **ghi rõ quyết định cuối cùng thuộc ai và người đó có thẩm quyền thật**.

### 7.1. Phê duyệt không được vượt thẩm quyền

Owner nghiệp vụ có thể đề xuất mục đích hoặc hạn lưu, nhưng không tự quyết rằng một nghĩa vụ pháp lý không còn áp dụng. Data custodian không tự cấp quyền truy cập hồ sơ cá nhân chỉ vì có quyền admin. Đầu mối Privacy không thay thế đội kỹ thuật thực hiện xóa trên hệ thống. RACI phải được **neo vào chính sách và quy định**, không trở thành cơ chế miễn trừ trách nhiệm.

## 8. Ví dụ thực hành: dữ liệu khách hàng của ứng dụng bán hàng

Giả sử nền tảng có bốn nhóm: Commerce, Marketing, Customer Support và Data Platform.

### 8.1. Bảng gán trách nhiệm theo mục đích

| Loại dữ liệu | Mục đích | Accountable owner | Hệ thống chính/custodian | Điểm cần kiểm tra |
| --- | --- | --- | --- | --- |
| Email giao dịch | Gửi biên nhận, cập nhật đơn | Commerce Lead | Order DB / Backend | Không tự động gửi quảng cáo |
| Địa chỉ giao hàng | Giao đơn và xử lý sự cố | Fulfillment Lead | Fulfillment DB / Platform | Giảm chi tiết, hạn lưu sau hoàn thành |
| Email bản tin | Gửi bản tin theo cơ sở phù hợp | Marketing Lead | Preference Service / Marketing Ops | Trạng thái lựa chọn, thay đổi/rút lại |
| Nội dung ticket hỗ trợ | Xử lý yêu cầu khách hàng | Support Lead | Helpdesk / Customer Support Ops | Quyền xem, dữ liệu thừa, hạn lưu |
| Event phân tích hành vi | Đánh giá quy trình mua hàng | Product Analytics Lead | Analytics / Data Platform | Ngăn identifier hoặc suy luận thừa |
| Log truy cập và an ninh | Bảo vệ, phát hiện lạm dụng | Security Operations Lead | Central Logging / Security Engineering | Tối thiểu hóa, giới hạn quyền và thời hạn |
| Chứng từ có nghĩa vụ lưu giữ | Đáp ứng nghĩa vụ giao dịch/kế toán phù hợp | Finance Records Lead | Archive / Platform | Legal xác minh yêu cầu giữ và phạm vi |
| Bảng ánh xạ `customer_id` | Liên kết tài khoản theo từng mục đích | Customer Identity Lead | Identity Service / IAM | Kiểm soát liên kết, tra cứu và xóa |

Tên đội ở đây chỉ để minh họa cách chia trách nhiệm; không phải một cách tổ chức duy nhất. Cũng không mặc định mọi tổ chức đều cần lưu các loại dữ liệu nêu trên.

### 8.2. Một loại dữ liệu, nhiều bản sao

Ví dụ email giao dịch có thể đi theo luồng:

```mermaid
flowchart TD
    ORDER[Order Service] --> MAIN[(Order DB)]
    ORDER --> EVENT[Ticket/Email Event]
    EVENT --> MAIL[Email Provider]
    MAIN --> CRM[Customer Support View]
    MAIN --> BAK[(Backup)]
    MAIN -.-> ANALYTICS[Analytics Pipeline]

    INV[Data Inventory] -.-> MAIN
    INV -.-> EVENT
    INV -.-> MAIL
    INV -.-> CRM
    INV -.-> BAK
    INV -.-> ANALYTICS
```

Khi kiểm kê, cần ghi **owner của mục đích**, custodian cho từng nơi lưu và cơ chế yêu cầu xóa/chỉnh sửa. Ví dụ:

- Nhóm Commerce chịu trách nhiệm xác định lúc nào email giao dịch còn cần.
- Backend vận hành DB và hàng đợi; điều phối TTL và tác vụ xử lý cuối vòng đời.
- Support vận hành giao diện hỗ trợ, phải xem xét các bản sao hồ sơ và quyền đọc.
- Đối tác gửi thư phải có phạm vi dữ liệu và nghĩa vụ tương ứng trong thỏa thuận.
- Với nhánh Analytics, phải chứng minh thực sự cần chuyển email hay có thể chỉ truyền số đếm hoặc mã sự kiện đã giảm khả năng liên kết.
- Backup cần có chính sách vòng đời và xử lý khi restore để tránh tái xuất hiện dữ liệu đã xóa.

**Nguyên tắc:** Bản sao không làm “trôi trách nhiệm” khỏi owner của mục đích ban đầu. Ngược lại, khi dữ liệu được dùng cho mục đích mới độc lập, phải đăng ký mục đích đó cùng owner mới và đánh giá lại các điều kiện xử lý.

## 9. Owner chịu trách nhiệm điều gì trong từng giai đoạn vòng đời?

| Giai đoạn | Quyết định cần owner điều phối | Bằng chứng/kiểm soát |
| --- | --- | --- |
| **Xác định mục đích** | Có cần thu và dùng nhóm dữ liệu này không? | Mô tả mục đích, căn cứ xử lý phù hợp, đánh giá cần thiết |
| **Thu thập** | Trường bắt buộc/tùy chọn, thông báo, lựa chọn khi áp dụng | API schema, UX, kiểm thử không thu thừa |
| **Sử dụng** | Nhóm nào được dùng, dùng cho mục đích nào | Access matrix, catalog, phê duyệt mục đích mới |
| **Chia sẻ** | Đối tác nào cần trường nào, điều kiện xử lý gì | Data flow map, hợp đồng, rà soát bên nhận |
| **Lưu giữ** | Mốc bắt đầu, thời hạn và ngoại lệ hợp lệ | Chính sách retention, chủ sở hữu, metadata hạn lưu |
| **Chỉnh sửa/truy cập** | Phạm vi và hệ thống cần phối hợp theo yêu cầu quyền | Workflow nhận/xác minh/thực hiện yêu cầu |
| **Xóa** | Khi nào không còn mục đích, chỗ nào phải xóa hoặc hạn chế | Disposition plan, tác vụ và bằng chứng readback |
| **Đánh giá rủi ro** | Tác động lên người dùng có chấp nhận được không? | PIA/DPIA, quyết định, người duyệt và hành động giảm thiểu |
| **Kết thúc hoặc thay chủ** | Ai nhận trách nhiệm với hồ sơ còn lưu? | Biên bản bàn giao, owner mới xác nhận, cập nhật catalog |

Đặc biệt, **owner không nhất thiết là người trực tiếp bấm nút xóa**. Họ chịu trách nhiệm bảo đảm yêu cầu được đánh giá đúng và kết quả được phối hợp; kỹ thuật thực hiện và xác minh thao tác trong từng hệ thống.

## 10. Gắn owner vào hoạt động Privacy by Design

### 10.1. Trước khi thêm trường dữ liệu cá nhân

Ví dụ kỹ sư đề nghị bổ sung `birthDate` vào API đăng ký tài khoản để “sau này phân nhóm khách hàng”. Trước khi merge, nhóm cần biết:

1. Owner của mục đích xử lý này là ai?
2. Trường `birthDate` có thật sự cần hay chỉ cần nhóm tuổi?
3. Mục đích và căn cứ xử lý đã được mô tả rõ chưa?
4. Thông báo có phù hợp? Có lựa chọn hoặc quyền nào cần hỗ trợ?
5. Dữ liệu sẽ vào DB, logs, cache, analytics và các đối tác nào?
6. Thời hạn giữ và cơ chế xóa là gì?
7. Ai kiểm tra tác động lên chủ thể dữ liệu, nhất là nếu nhóm người dùng gồm người dễ bị tổn thương?

Nếu chưa có owner **chấp nhận trách nhiệm**, yêu cầu bổ sung trường nên được đưa về bước xác định mục đích và chủ sở hữu, thay vì cho phép dữ liệu phát tán rồi mới kiểm kê.

### 10.2. Sử dụng data contract/metadata trong phát triển

Một data contract mô tả schema cùng trách nhiệm quản trị có thể mang các thông tin như sau:

```yaml
contract_name: order-created-v2
producer: order-service
consumer_scope:
  - fulfillment-service
purpose: fulfill_order
contains_personal_data: true
categories:
  - contact_email
  - delivery_address
accountable_owner: commerce-operations
steward: data-governance
custodian: backend-platform
allowed_fields:
  - orderId
  - deliveryAddress
  - notificationEmail
retention_reference: approved-order-fulfillment-policy
privacy_review: required-for-new-consumers-or-purpose
```

Đây là mô tả minh họa, không phải một schema công cụ chuẩn. Khi có consumer mới, thay đổi mục đích hoặc thêm trường, đội phát triển cần đánh giá lại hợp đồng, danh mục và chính sách. **Khả năng tự động kiểm tra metadata trống** có thể giúp phát hiện thiếu owner, nhưng vẫn cần xác nhận bằng con người về mục đích và trách nhiệm.

### 10.3. Kiểm tra sơ bộ bằng SQL

Giả sử hệ thống catalog có bảng `data_inventory` lưu các bản ghi đã gắn mục đích. Có thể tìm bản ghi thiếu owner hoặc chưa được xác nhận:

```sql
-- Truy vấn minh họa, cần chỉnh theo schema metadata thực tế.
SELECT
    dataset_id,
    data_category,
    processing_purpose,
    accountable_owner,
    owner_status
FROM data_inventory
WHERE accountable_owner IS NULL
   OR TRIM(accountable_owner) = ''
   OR owner_status <> 'ACCEPTED';
```

Truy vấn trên phát hiện **thiếu thông tin trong catalog**, không chứng minh một dataset đã xử lý quyền riêng tư đúng. Muốn kiểm tra đầy đủ cần so sánh catalog với schema và luồng dữ liệu thực tế, kiểm tra quyền truy cập, hạn lưu, phạm vi bên nhận và xác nhận của owner.

## 11. Owner đối với dữ liệu chia sẻ, thuê ngoài và dữ liệu suy luận

### 11.1. Khi có nhà cung cấp bên ngoài

Nếu một ứng dụng gửi email cho nhà cung cấp giao thư, **owner của mục đích gửi vé** vẫn phải biết dữ liệu nào được gửi, tại sao, giới hạn giữ và quy trình thực hiện quyền. Nhóm quản trị nhà cung cấp và Legal/Privacy phối hợp xác định vai trò các bên, thỏa thuận và kiểm soát.

Nhà cung cấp có thể có các nghĩa vụ độc lập tùy vai trò và luật áp dụng. Không mặc định nhà cung cấp luôn là processor; cũng không tự động đổi vai trò pháp lý chỉ vì họ có chức danh “data owner” trên hệ thống riêng.

### 11.2. Khi dữ liệu được ghép hoặc suy luận

Một mô hình phân tích tổng hợp email giao dịch, lịch sử mua và định danh thiết bị để tạo `customer_segment`. Owner của mô hình không thể chỉ nói “đầu vào thuộc các hệ thống nguồn”. Cần:

- Ghi nhận nhóm dữ liệu **đầu ra suy luận** và tác động tiềm năng đến cá nhân.
- Xác định owner của mục đích phân nhóm, bên chịu trách nhiệm giải thích cách dùng kết quả.
- Kiểm tra điều kiện sử dụng dữ liệu đầu vào, giới hạn ghép nối và độ chính xác.
- Đánh giá quyền truy cập, thời hạn lưu kết quả, khả năng sửa/xóa/sửa lại suy luận khi cần.
- Đánh giá tác động tới nhóm dễ bị tổn thương hoặc nguy cơ phân biệt đối xử khi quyết định dựa trên hồ sơ.

Dữ liệu suy luận cũng có thể là dữ liệu cá nhân, ngay cả khi không có họ tên. **Owner của bảng nguồn không tự động là owner duy nhất của toàn bộ sản phẩm suy luận mới**.

### 11.3. Khi nhiều bộ phận cùng muốn dùng một dataset

Không nên giải quyết tranh chấp bằng cách đặt `owner: everyone`. Có thể:

1. Chỉ định **domain owner** và steward để điều phối nguồn chung.
2. Đăng ký các hoạt động xử lý theo mục đích với **accountable owner** riêng.
3. Xác định ranh giới quyết định: schema nguồn, quyền truy cập, dữ liệu chuyển tiếp, hạn lưu, quyền của chủ thể.
4. Thống nhất thủ tục giải quyết xung đột và người có thẩm quyền cuối cùng.
5. Xác minh các căn cứ và nghĩa vụ tương ứng trước khi mở rộng sử dụng.

## 12. Xử lý yêu cầu quyền của chủ thể dữ liệu theo owner

Tùy quy định áp dụng, chủ thể dữ liệu có thể có quyền truy cập, chỉnh sửa, xóa, phản đối, hạn chế xử lý, rút đồng ý hoặc các quyền liên quan khác. Một quy trình khả thi cần có **đầu mối tiếp nhận chung** và **owner ở từng mục đích/tập dữ liệu** để xử lý theo phạm vi.

```mermaid
flowchart TD
    A[Yêu cầu của chủ thể] --> B[Đầu mối tiếp nhận và xác minh]
    B --> C[Tra cứu bản đồ dữ liệu và mục đích]
    C --> O1[Owner đơn hàng]
    C --> O2[Owner bản tin]
    C --> O3[Owner hồ sơ hỗ trợ]
    O1 --> T1[Custodian xử lý DB / backup / đối tác]
    O2 --> T2[Custodian xử lý preference / mailing]
    O3 --> T3[Custodian xử lý helpdesk / log]
    T1 --> D[Đối soát kết quả và ngoại lệ]
    T2 --> D
    T3 --> D
    D --> E[Phản hồi trạng thái và bằng chứng phù hợp]
```

Vai trò owner cần giúp xác định **dữ liệu nào đủ điều kiện để xử lý theo yêu cầu, dữ liệu nào còn nghĩa vụ giữ lại và vì sao**. Quyết định cụ thể cần phối hợp Legal/Privacy theo quy định áp dụng. Không trả lời “đã xóa hết” chỉ vì một API đã xóa ở database chính.

### 12.1. Một tình huống xóa email

Khách hàng yêu cầu ngừng tiếp thị và xóa tài khoản sau khi hoàn thành đơn hàng. Hệ thống có thể cần chia trách nhiệm:

| Hệ thống/mục đích | Owner phối hợp | Điều cần đánh giá và xác minh |
| --- | --- | --- |
| Bản tin tiếp thị | Marketing | Ngừng xử lý cho mục đích đã bị rút đồng ý nếu đó là căn cứ; cập nhật đối tác và job đang chờ |
| Tài khoản đăng nhập | Identity/Customer Account | Xử lý tài khoản, phiên và dữ liệu không còn cần thiết |
| Hồ sơ đơn hàng | Commerce | Phần có thể xóa; phần còn nghĩa vụ giữ cần giới hạn sử dụng |
| Chứng từ theo nghĩa vụ | Finance/Legal | Trường bắt buộc, thời hạn và phạm vi sử dụng được phép |
| Cache, queue và log | Custodian tương ứng và owner mục đích | Đối soát dữ liệu bị ảnh hưởng, hạn lưu và xử lý xóa |
| Dịch vụ ngoài | Owner mục đích và Vendor Management | Quy trình thông báo, xác nhận và trách nhiệm theo hợp đồng |

Một “owner email” chung không đủ để tự ra quyết định cho tất cả mục đích. **Bản đồ mục đích và trách nhiệm** mới giúp xử lý nhất quán.

## 13. Thay owner, ngừng sản phẩm và dữ liệu “mồ côi”

Dữ liệu mồ côi là tập dữ liệu **không còn owner hoạt động hoặc không ai chấp nhận trách nhiệm**, dù nó vẫn tồn tại trong hệ thống. Đây là dấu hiệu quản trị yếu, có thể khiến dữ liệu bị giữ vượt hạn, truy cập quá rộng hoặc không ai nhận yêu cầu quyền riêng tư.

### 13.1. Chuyển giao owner phải được ghi nhận

Khi một nhóm giải thể, người quản lý rời công ty hoặc dịch vụ chuyển sang nhóm khác, cần chuyển giao:

1. Danh sách dataset và processing activity thuộc phạm vi.
2. Chủ thể dữ liệu, loại dữ liệu, mục đích, căn cứ xử lý đã ghi nhận.
3. Data flow, nơi lưu, bên nhận và vị trí bản sao.
4. Chính sách quyền truy cập, hạn lưu, legal hold hoặc ngoại lệ đang mở.
5. Yêu cầu quyền chủ thể đang xử lý, rủi ro, hành động PIA/DPIA chưa hoàn tất.
6. Người nhận trách nhiệm, ngày hiệu lực, xác nhận bàn giao và đường liên hệ thay thế.

Nếu chưa có owner mới, dữ liệu không được xem là “không ai quản”: cần cơ chế phân công tạm thời hoặc escalation tới đầu mối quản trị dữ liệu có thẩm quyền. Không tự xóa các hồ sơ có thể đang thuộc nghĩa vụ giữ; cũng không tiếp tục mở rộng sử dụng khi mục đích chưa rõ.

### 13.2. Tài sản dữ liệu của sản phẩm đã ngừng hoạt động

Khi ứng dụng kết thúc, nhiều nhóm vẫn giữ database “để phòng khi cần”. Owner cần phê duyệt kế hoạch đóng dữ liệu: bản ghi nào có nghĩa vụ lưu giữ, trường nào có thể xóa, hệ thống nào có bản sao, bên nào phải nhận yêu cầu xóa, ai làm custodian của kho lưu trữ còn lại và khi nào xóa hoàn toàn.

Một sản phẩm đã tắt API **không đồng nghĩa dữ liệu đã kết thúc vòng đời**.

## 14. Đo chất lượng gắn chủ sở hữu

Có thể theo dõi các chỉ số vận hành, nhưng tránh tối ưu “đã điền đủ cột” mà bỏ qua tính đúng đắn.

| Chỉ số | Cách hiểu | Điểm dễ nhầm |
| --- | --- | --- |
| Tỷ lệ dataset có owner được chấp nhận | Dataset có người/vai trò A thực sự xác nhận | Có tên owner chưa chắc đã được chấp nhận |
| Tỷ lệ hoạt động xử lý có mục đích rõ | Bản ghi có mục đích được owner xác minh | Mục đích quá mơ hồ vẫn cần sửa |
| Tỷ lệ dataset có data flow đầy đủ | Có nơi lưu, bản sao và bên nhận được kiểm kê | Sơ đồ cũ có thể bỏ sót SDK hoặc queue mới |
| Tỷ lệ bản ghi có hạn lưu và quy trình disposition | Có lịch lưu và cơ chế kiểm chứng | Chính sách trên giấy chưa chứng minh job hoạt động |
| Số dataset mồ côi/owner quá hạn rà soát | Những nơi chưa có trách nhiệm rõ | Cần ưu tiên theo mức rủi ro, không chỉ số lượng |
| Thời gian xử lý yêu cầu quyền | Tốc độ phối hợp giữa owner và custodian | Chỉ đo tốc độ sẽ che khuất yêu cầu bị xử lý sai |
| Số thay đổi mục đích chưa rà soát | Mức độ vượt quy trình quản trị | Không nên coi mọi thay đổi là sai; cần phân loại |

**Mẫu chu kỳ:** owner và steward rà soát khi có thay đổi quan trọng, đồng thời rà soát định kỳ theo mức rủi ro và quy định nội bộ. Không có tần suất cố định phù hợp cho mọi doanh nghiệp; dữ liệu nhạy cảm và luồng thay đổi nhanh có thể cần được rà soát thường xuyên hơn.

### 14.1. Kiểm tra bổ sung với bằng chứng kỹ thuật

Một số biện pháp có thể tự động hóa:

- Báo khi một bảng chứa dữ liệu cá nhân chưa đăng ký trong catalog.
- Cảnh báo khi schema thêm trường cá nhân hoặc event mới mà thiếu owner/purpose.
- Liên kết kết quả quét nguồn dữ liệu với metadata đang được phê duyệt.
- So sánh luồng outbound tới đối tác với danh sách bên nhận đã đăng ký.
- Báo dataset quá hạn rà soát hoặc owner không còn trong thư mục nhân sự.
- Kiểm tra sự hiện diện của hạn lưu và tác vụ xử lý hết hạn.

Tự động hóa giúp **phát hiện chênh lệch**, nhưng không quyết định thay con người về căn cứ pháp lý, mức cần thiết hoặc tác hại với chủ thể.

## 15. Gắn owner với PIA/DPIA và xử lý rủi ro

Khi triển khai tính năng mới liên quan dữ liệu nhạy cảm, theo dõi quy mô lớn, lập hồ sơ suy luận hoặc chia sẻ dữ liệu mới có rủi ro cao, tổ chức có thể cần đánh giá tác động quyền riêng tư (**PIA/DPIA**) theo chính sách và khung pháp luật phù hợp.

Owner có vai trò trọng yếu:

- Mô tả **mục đích thực tế**, tính cần thiết, phương án ít xâm lấn hơn.
- Chịu trách nhiệm phối hợp kiểm kê dòng dữ liệu, đối tác và thời hạn lưu giữ.
- Xác định người dùng bị ảnh hưởng và các hệ quả của việc xử lý sai.
- Phối hợp Privacy, Legal, Security và custodian xây kiểm soát, xác nhận bằng chứng.
- Chấp nhận hoặc đưa lên cấp có thẩm quyền quyết định về rủi ro còn lại theo cơ chế tổ chức.
- Xác định điều kiện và thời điểm đánh giá lại khi mục đích, quy mô, quốc gia lưu hoặc loại dữ liệu thay đổi.

**Một bản PIA ghi “Data Platform chịu trách nhiệm hết” có thể không đủ**, vì Data Platform thường chỉ vận hành lưu trữ và chuyển dữ liệu; phần mục đích, tính tương xứng và tác động đến con người phải được chủ sở hữu nghiệp vụ giải thích.

### 15.1. Sổ rủi ro minh họa

| Rủi ro | Nguyên nhân | Accountable owner cần làm gì? | Custodian/steward hỗ trợ gì? |
| --- | --- | --- | --- |
| Email giao dịch được dùng tiếp thị ngoài mục đích | Luồng chia sẻ không được quản lý | Xác nhận phạm vi mục đích, ngừng hoặc đánh giá luồng mới | Dò luồng dữ liệu, chặn export/event không phù hợp |
| Dữ liệu cá nhân nằm trong log quá lâu | Không có owner cho luồng logging | Xác định nhu cầu và thời hạn, phối hợp Security | Redact dữ liệu, cấu hình log retention và kiểm thử |
| Không xóa hết dữ liệu theo yêu cầu | Không biết các bản sao và đối tác | Điều phối quyết định theo từng mục đích, theo dõi hoàn thành | Lập bản đồ, chạy job, xác minh trạng thái |
| Báo cáo phân tích tiết lộ nhóm rất nhỏ | Không đánh giá tái nhận diện | Xem lại mục đích và mức tổng hợp | Thiết kế ngưỡng công bố, kiểm tra dữ liệu |
| Đổi nhóm phụ trách nhưng không bàn giao | Quy trình chuyển giao thiếu | Chỉ định người nhận và xác nhận bàn giao | Cập nhật catalog, quyền và nhắc việc |
| Hồ sơ chứng từ bị dùng lại sai mục đích | Không phân tách dữ liệu lưu pháp lý | Xác định phạm vi mục đích hợp lệ; phối hợp Legal | Hạn chế quyền archive, query và export |

## 16. Các lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gán owner = người tạo bảng database | Không ai chịu trách nhiệm về mục đích sử dụng và quyền chủ thể | Owner theo mục đích/dữ liệu; kỹ thuật là custodian |
| Gắn “IT” hoặc “mọi người” cho mọi tập dữ liệu | Trách nhiệm mơ hồ, không biết ai phê duyệt | Có một accountable owner thật, người thay thế và vai trò phối hợp |
| Một email chỉ được phép có một owner toàn công ty | Không thể quản lý nhiều mục đích và hạn lưu khác nhau | Bản ghi theo tổ hợp dữ liệu–mục đích, liên kết domain owner khi cần |
| Chỉ gắn owner cho DB chính | Bỏ sót cache, queue, log, analytics, backup và đối tác | Gắn mục đích/owner với luồng dữ liệu và custodian tại mỗi nơi |
| Owner có thể tự cấp quyền dùng dữ liệu vào mục đích mới | Rủi ro vượt căn cứ và thiếu minh bạch | Phê duyệt theo chính sách, tham vấn Privacy/Legal khi cần |
| Chỉ cập nhật spreadsheet lúc audit | Metadata nhanh chóng lỗi thời | Cập nhật khi thay đổi schema, tích hợp, tổ chức và mục đích |
| Có tên owner nhưng họ không biết | Không có người thực sự nhận trách nhiệm | Trạng thái nhận và xác nhận, quy trình bàn giao |
| Bỏ qua dữ liệu suy luận vì không có tên thật | Dữ liệu hành vi vẫn có thể liên kết đến cá nhân | Kiểm kê định danh kỹ thuật và dữ liệu suy luận |
| Đợi có yêu cầu xóa mới tìm owner | Chậm hoặc sai phạm vi quyền chủ thể | Xác định owner, hạn lưu và xóa ngay từ thiết kế |
| Owner giữ toàn bộ chứng từ “vì pháp lý” | Giữ quá mức, cản trở xóa | Legal xác minh phạm vi nghĩa vụ; tách trường và kho phù hợp |

## 17. Checklist giao việc và kiểm tra

- [ ] Từng nhóm dữ liệu cá nhân có định nghĩa và được kiểm kê từ nguồn đến các hệ thống nhận.
- [ ] Mỗi hoạt động xử lý có mục đích và **accountable owner** có quyền quyết định trong phạm vi được giao.
- [ ] Owner đã **xác nhận nhận trách nhiệm**, có liên hệ theo vai trò/nhóm và người thay thế.
- [ ] Data steward, technical custodian và system owner được phân biệt rõ với owner nghiệp vụ.
- [ ] Các vai trò pháp lý controller/processor được xác định theo luồng xử lý thực tế.
- [ ] Bản đồ dữ liệu bao gồm DB, API, log, cache, queue, file xuất, analytics, backup và đối tác liên quan.
- [ ] Mục đích mới dùng lại cùng dữ liệu được ghi nhận và có owner/căn cứ riêng được đánh giá.
- [ ] Metadata ghi rõ nguồn, bên nhận, quyền truy cập, thời hạn, cơ chế xóa và đầu mối xử lý quyền.
- [ ] Có RACI hoặc cơ chế tương đương để xác định ai quyết định/ai thực hiện/ai tham vấn.
- [ ] Có quy trình thay owner, xử lý dataset mồ côi và đóng dữ liệu khi sản phẩm ngừng hoạt động.
- [ ] Có cơ chế rà soát các thay đổi schema, đối tác, mục đích, mức nhạy cảm và vòng đời.
- [ ] Các luồng rủi ro cao được xem xét PIA/DPIA và hành động giảm thiểu có người chịu trách nhiệm.
- [ ] Danh mục được đối soát với hệ thống thực tế, không chỉ là danh sách được khai báo.
- [ ] Tác vụ xóa và xử lý quyền chủ thể có thể theo dõi đến các custodian và đối tác cần thiết.

## 18. Bài tập tình huống

### Bài tập 1 — Ai là owner?

**Bối cảnh:** Sản phẩm đặt lịch khám có bảng `appointment` lưu tên, email, mã cơ sở y tế, ghi chú do người dùng nhập. Data Engineering tạo bảng, đội Appointment Product quyết định sử dụng và đội Support đọc một phần để giải đáp câu hỏi. Nhóm Marketing đề xuất xuất toàn bộ email để gửi khuyến mại.

**Yêu cầu:** Gắn accountable owner, steward, custodian và cho biết ai phải đánh giá đề xuất xuất dữ liệu.

**Gợi ý:**

- Owner nghiệp vụ của hoạt động đặt lịch thường là nhóm chịu trách nhiệm mục đích xử lý đặt lịch, ví dụ Appointment Product Lead.
- Data Engineering hoặc đội vận hành database là custodian; steward duy trì định nghĩa và metadata.
- Support có thể là người dùng dữ liệu trong phạm vi đã được phê duyệt, không tự động là owner của mọi trường.
- Marketing không thể tự suy ra quyền tiếp thị từ việc có thể xuất email. Cần xác định mục đích mới, căn cứ, thông báo/lựa chọn phù hợp, owner riêng và kiểm soát chia sẻ.
- Ghi chú có thể chứa dữ liệu nhạy cảm theo ngữ cảnh; cần xem xét hạn chế trường và mức truy cập trước khi lưu hoặc xuất.

### Bài tập 2 — Thiết kế bản đồ owner theo vòng đời

**Bối cảnh:** Một hệ thống sự kiện có `registration_email` ở DB, queue gửi vé, log lỗi, email provider và bản backup. Người dùng yêu cầu xóa dữ liệu đăng ký; dữ liệu phục vụ bản tin cũng dùng cùng email.

**Yêu cầu:** Lập bảng gồm **dataset/mục đích, owner, custodian, vị trí, hạn lưu, thao tác khi xóa, trạng thái xác minh**.

**Gợi ý:** Phân biệt mục đích gửi vé và bản tin; owner của hai mục đích có thể khác nhau. Backend và nhà cung cấp thực hiện tác vụ theo trách nhiệm tương ứng; cần kiểm tra hệ thống log/queue/backup, xác định nghĩa vụ lưu giữ hợp lệ và không trả “đã xóa” khi chưa có xác nhận.

### Bài tập 3 — Owner rời tổ chức

**Bối cảnh:** Một manager phụ trách dữ liệu phân tích hành vi nghỉ việc, quyền truy cập còn tồn tại ở kho phân tích và đối tác phân tích vẫn tiếp tục nhận event.

**Yêu cầu:** Liệt kê hành động cần làm trong quá trình bàn giao.

**Gợi ý:** Chuyển owner và người thay thế, cập nhật catalog, thu hồi/chuyển quyền tài khoản theo chính sách, rà soát mục đích và bên nhận, xác minh thời hạn, đánh giá các tác vụ PIA/DPIA đang mở và đồng bộ đầu mối xử lý quyền chủ thể; chỉ tiếp tục hoạt động có mục đích và căn cứ phù hợp.

### Bài tập 4 — Tranh luận giữa hai đội

**Bối cảnh:** Commerce và Marketing đều muốn là owner của `customer_email`. Commerce cần email để giao dịch; Marketing muốn dùng cho phân nhóm khuyến mại.

**Yêu cầu:** Đề xuất cách tránh tranh chấp và mô tả việc gì xảy ra nếu Marketing đổi mục đích sử dụng.

**Gợi ý:** Có thể duy trì domain owner hoặc steward cho trường email chung, nhưng **đăng ký riêng hoạt động xử lý giao dịch và tiếp thị**, mỗi hoạt động có accountable owner, căn cứ, quyền truy cập và hạn lưu theo mục đích. Đề xuất dùng email cho phân nhóm mới cần được đánh giá lại trước khi dữ liệu chuyển sang hệ thống Marketing.

## 19. Tổng kết

- **Gắn owner không phải điền tên người sở hữu dữ liệu**, mà là thiết lập trách nhiệm quản trị có thể xác minh đối với từng nhóm dữ liệu và hoạt động xử lý.
- **Một bản ghi dữ liệu có thể phục vụ nhiều mục đích**, vì vậy trách nhiệm cần được mô tả theo mục đích và luồng, không chỉ theo cột database.
- **Owner nghiệp vụ, steward, custodian, system owner, Privacy, Legal và Security** có nhiệm vụ khác nhau; RACI làm rõ cách phối hợp và thẩm quyền.
- **Quyền riêng tư cần người chịu trách nhiệm xuyên toàn bộ vòng đời**: thu thập, sử dụng, chia sẻ, lưu giữ, xóa và thực thi quyền của chủ thể.
- **Bản đồ dữ liệu phải được cập nhật theo thực tế**, đặc biệt khi thêm trường, đổi mục đích, tích hợp nhà cung cấp, thay nhân sự hoặc dừng sản phẩm.

> **Câu hỏi thực hành:** “Nếu ngày mai có yêu cầu xóa hoặc phát hiện một luồng chia sẻ dữ liệu không phù hợp, ai có quyền quyết định, ai phải triển khai trên từng hệ thống và ai xác nhận kết quả?” Nếu chưa trả lời được, việc gắn chủ sở hữu dữ liệu chưa thực sự hoàn tất.
