# Từ quyền người dùng đến workflow

## 1. Mục tiêu bài học

Quyền riêng tư chỉ có ý nghĩa khi cá nhân có thể thực hiện quyền của mình và tổ chức có thể xử lý yêu cầu nhất quán. Một trang web ghi “bạn có thể yêu cầu truy cập hoặc xóa dữ liệu” chưa chứng minh tổ chức làm được điều đó. Khi yêu cầu đến, đội tiếp nhận cần biết xác minh người yêu cầu thế nào, tìm dữ liệu ở đâu, ai phê duyệt, hệ thống nào phải xử lý, nhà cung cấp nào cần phối hợp, ngoại lệ nào được áp dụng và bằng chứng nào chứng minh yêu cầu đã hoàn tất.

**Workflow quyền dữ liệu** chuyển một quyền được công bố thành quy trình vận hành có đầu vào, người chịu trách nhiệm, trạng thái, thời hạn, quyết định, hành động trên hệ thống và phản hồi cho cá nhân. Đây là cầu nối giữa chính sách quyền riêng tư, data inventory/ROPA, kiến trúc hệ thống, đội vận hành, nhà cung cấp và bộ phận hỗ trợ.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, bài học gắn việc thực hiện quyền của chủ thể dữ liệu với bảo vệ quyền riêng tư xuyên suốt vòng đời: xác định mục đích và dữ liệu, giảm thu thập, minh bạch, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Quyền phải được thiết kế vào sản phẩm và quy trình từ đầu theo **Privacy by Design**.

Sau bài học, người học có thể chuyển quyền thành workflow có owner và tiêu chí hoàn thành; phân loại yêu cầu; xác minh người yêu cầu và người đại diện phù hợp; dùng ROPA/data inventory để định tuyến; quản lý deadline và ngoại lệ; phối hợp nhà cung cấp; tạo bằng chứng có thể kiểm toán; và đo hiệu quả để cải tiến.

## 2. Từ lời hứa về quyền đến năng lực thực thi

Một quyền dữ liệu được trình bày bằng ngôn ngữ đơn giản cho cá nhân, nhưng để thực hiện tổ chức cần kết nối nhiều thành phần:

- **Giao diện và kênh tiếp nhận:** web, ứng dụng, email, tổng đài, văn bản hoặc đại diện hợp pháp.
- **Danh tính và thẩm quyền:** xác định đúng cá nhân, người đại diện, phạm vi ủy quyền và trường hợp cần bảo vệ bổ sung.
- **Phân loại yêu cầu:** cá nhân muốn biết, nhận bản sao, sửa, xóa, hạn chế, phản đối, rút lại lựa chọn hay thực hiện quyền khác?
- **Bản đồ dữ liệu:** hệ thống nào lưu, bản sao nào tồn tại và bên nhận nào đang xử lý?
- **Quy tắc quyết định:** điều kiện đáp ứng, ngoại lệ, giới hạn và người có thẩm quyền phê duyệt.
- **Hành động thực tế:** truy xuất, sửa, xóa, khóa xử lý, ngừng chia sẻ, cập nhật hoặc gửi chỉ dẫn tới bên liên quan.
- **Phản hồi và bằng chứng:** thông báo kết quả, phạm vi đã xử lý, phần chưa thể xử lý và cơ chế review/khiếu nại.

Nếu thiếu một mắt xích, cá nhân có thể nhận câu trả lời không đầy đủ. Ví dụ, hệ thống chính xác nhận đã xóa tài khoản nhưng bản sao vẫn còn trong data warehouse hoặc ở nhà cung cấp email. Workflow tốt cần nhận diện cả các bản sao đó và mô tả cách xử lý.

### 2.1. Quyền phổ biến và công việc phía sau

| Nhóm yêu cầu | Ý định của cá nhân | Công việc vận hành có thể cần |
| --- | --- | --- |
| Truy cập/thông tin | Biết dữ liệu nào được xử lý, vì sao, chia sẻ với ai | Tìm nguồn, phạm vi, mục đích, người nhận và bản ghi phù hợp |
| Nhận bản sao | Nhận dữ liệu liên quan ở định dạng phù hợp | Tập hợp nhiều nguồn, chuẩn hóa, loại dữ liệu người khác và gửi an toàn |
| Chỉnh sửa | Sửa dữ liệu không chính xác/không đầy đủ | Xác minh trường, cập nhật nguồn chính và đồng bộ bản sao/đối tác |
| Xóa | Xóa dữ liệu trong phạm vi quyền | Đánh giá điều kiện/ngoại lệ, xử lý các kho, bản sao và backup theo chính sách |
| Hạn chế xử lý | Giới hạn việc sử dụng dữ liệu khi phù hợp | Áp dụng trạng thái ở API, search, job, export và vendor |
| Phản đối | Phản đối hoạt động xử lý nhất định | Xác định mục đích, điều kiện ngoại lệ và dừng khi phải dừng |
| Rút lại lựa chọn | Ngừng xử lý dựa vào lựa chọn đã rút | Cập nhật nguồn, SDK, queue, pipeline và bên nhận |
| Di chuyển dữ liệu hoặc quyền khác | Nhận/chuyển dữ liệu hoặc thực hiện quyền khác | Xác định phạm vi, định dạng, tính khả thi và điều kiện tương ứng |

Danh mục quyền, tên gọi, điều kiện, ngoại lệ và thời hạn **không giống nhau ở mọi quốc gia hoặc với mọi tổ chức**. Workflow cần cấu hình theo quy định, vai trò, lĩnh vực và chính sách áp dụng; không dùng một bảng thời hạn hoặc phản hồi mẫu như quy tắc pháp lý phổ quát.

## 3. Thiết kế workflow tổng thể

~~~mermaid
flowchart TD
    A[Nhận yêu cầu qua kênh công bố] --> B[Tạo request ID và ghi thời điểm]
    B --> C[Phân loại quyền và phạm vi]
    C --> D[Xác minh danh tính/thẩm quyền phù hợp]
    D --> E{Đủ điều kiện xử lý?}
    E -- Chưa --> F[Yêu cầu bổ sung an toàn hoặc review]
    F --> D
    E -- Có --> G[Tra cứu ROPA, inventory và lineage]
    G --> H[Định tuyến tới owner, hệ thống và vendor]
    H --> I[Đánh giá điều kiện, ngoại lệ và deadline]
    I --> J[Phê duyệt theo thẩm quyền]
    J --> K[Thực hiện hành động trên hệ thống]
    K --> L[Đối soát kết quả và bản sao]
    L --> M[Phản hồi cá nhân qua kênh an toàn]
    M --> N[Đóng hồ sơ và lưu evidence tối thiểu]
    N --> O[Đo lường và cải tiến]
~~~

Workflow phải cho phép **tách yêu cầu thành nhiều phần**. Một yêu cầu truy cập có thể được đáp ứng hoàn toàn; một yêu cầu xóa có thể được đáp ứng ở dữ liệu không còn căn cứ lưu nhưng một số bản ghi phải được giữ theo điều kiện đã xác định. Không nên ép toàn bộ yêu cầu vào trạng thái “đã xong” nếu còn phần đang xử lý.

### 3.1. Trạng thái đề xuất

| Trạng thái | Ý nghĩa |
| --- | --- |
| RECEIVED | Đã tiếp nhận, có request ID |
| TRIAGED | Đã phân loại quyền/phạm vi, có owner và deadline rule |
| IDENTITY_PENDING | Cần xác minh danh tính hoặc thẩm quyền |
| IN_PROGRESS | Đang tìm dữ liệu hoặc thực hiện hành động |
| THIRD_PARTY_PENDING | Chờ bên xử lý/nhận phản hồi |
| EXCEPTION_REVIEW | Có ngoại lệ hoặc xung đột cần quyết định |
| PARTIALLY_COMPLETED | Một phần đã xong, phần khác còn mở hoặc bị giới hạn |
| RESPONDED | Đã gửi phản hồi phù hợp |
| CLOSED | Đã đối soát, hoàn tất và không còn task mở |
| REOPENED | Có thông tin mới hoặc khiếu nại cần xử lý lại |

Một yêu cầu có thể có task con cho nhiều kho dữ liệu và bên nhận. Trạng thái tổng không được che việc một task đang trễ hoặc chưa có bằng chứng.

## 4. Bước 1 — Tiếp nhận và ghi nhận yêu cầu

Tùy mô hình, tổ chức có thể nhận yêu cầu qua trang quyền riêng tư, ứng dụng, email công bố, tổng đài, văn bản hoặc người đại diện. Kênh cần dễ tìm, hướng dẫn rõ và không buộc cá nhân cung cấp dữ liệu nhiều hơn mức cần để thực hiện quyền.

Nếu nhận qua kênh không chính thức, nhân viên cần biết cách chuyển vào workflow mà không để nội dung nhạy cảm lan truyền qua nhiều hộp thư.

### 4.1. Metadata tối thiểu

| Trường | Mục đích |
| --- | --- |
| request_id | Mã ngẫu nhiên để tra cứu |
| received_at | Thời điểm nhận có timezone |
| channel | Kênh gửi yêu cầu |
| request_type | Nhóm quyền được yêu cầu |
| subject_reference | Tham chiếu chủ thể trong hệ thống phù hợp |
| scope_description | Phạm vi dữ liệu/dịch vụ được yêu cầu |
| requester_relationship | Chính chủ, đại diện hoặc quan hệ cần xác minh |
| jurisdiction/policy_ref | Quy tắc xác định điều kiện và thời hạn |
| assigned_owner | Đầu mối chịu trách nhiệm |
| status | Trạng thái workflow |

Không cần lưu nguyên văn mọi giấy tờ nhận dạng hoặc toàn bộ email nếu chỉ cần kết quả xác minh và evidence reference. Nội dung hồ sơ cần được phân quyền và có thời hạn lưu riêng.

### 4.2. Không biến yêu cầu thành form khó tiếp cận

Form có thể giúp thu đủ thông tin, nhưng không nên bắt cá nhân biết thuật ngữ pháp lý hoặc tên hệ thống nội bộ. Dùng ngôn ngữ dễ hiểu như “Bạn muốn biết dữ liệu nào chúng tôi đang xử lý?” hoặc “Bạn muốn sửa thông tin nào?”. Nhân viên/workflow hỗ trợ phân loại.

Không nên từ chối chỉ vì cá nhân gọi sai tên quyền nếu nội dung thể hiện rõ ý định. Workflow cần cho phép phân loại lại và ghi lý do.

## 5. Bước 2 — Xác minh danh tính và thẩm quyền

Xác minh giúp bảo đảm dữ liệu được cung cấp, chỉnh sửa hoặc xóa cho đúng người. Nhưng **xác minh quá mức cũng tạo thêm rủi ro**, vì tổ chức có thể thu bản sao giấy tờ hoặc dữ liệu nhạy cảm không cần thiết.

Nguyên tắc thực hành:

- Dùng phương thức xác thực hiện có và đáng tin cậy khi phù hợp, như phiên tài khoản đã xác thực.
- Đánh giá mức kiểm theo loại dữ liệu, hành động và hậu quả nếu xử lý nhầm.
- Chỉ yêu cầu thêm thông tin khi thực sự cần.
- Nêu rõ lý do, cách gửi và cách bảo vệ thông tin bổ sung.
- Không yêu cầu password, OTP hoặc secret; nhân viên không được hỏi các thông tin đó.
- Lưu kết quả/phương pháp xác minh ở mức cần thiết thay vì sao chép quá nhiều giấy tờ.

### 5.1. Người đại diện và người giám hộ

Với yêu cầu qua đại diện, cần xác minh **danh tính người gửi và thẩm quyền đại diện** theo luật/policy áp dụng. Với dữ liệu trẻ em, xem xét độ tuổi, quyền của trẻ, lợi ích tốt nhất, loại thông tin và quy định liên quan. Không giả định chỉ cần biết quan hệ cha/mẹ là được truy cập mọi nội dung riêng tư của trẻ.

Nếu có tranh chấp, nguy cơ gây hại hoặc thẩm quyền chưa rõ, chuyển review chuyên trách thay vì tiết lộ ngay.

### 5.2. Khi xác minh chưa đủ

IDENTITY_PENDING không đồng nghĩa từ chối. Workflow cần ghi thông tin còn thiếu, gửi hướng dẫn an toàn, theo dõi thời gian và xử lý tiếp theo quy tắc áp dụng. Nếu hết điều kiện hoặc có thể từ chối một phần, người có thẩm quyền cần quyết định và giải thích phù hợp.

## 6. Bước 3 — Phân loại quyền và xác định phạm vi

Một yêu cầu có thể bao gồm nhiều quyền. Ví dụ “cho tôi biết dữ liệu đang có, sửa ngày sinh và xóa tài khoản quảng cáo” nên được tách thành yêu cầu truy cập, chỉnh sửa và xóa/ngừng một mục đích riêng. Mỗi phần có thể có điều kiện, owner và kết quả khác nhau.

Xác định rõ:

- Tất cả dữ liệu hay chỉ một dịch vụ/tài khoản?
- Dữ liệu do cá nhân cung cấp, được quan sát, suy ra hay do bên thứ ba cung cấp?
- Báo cáo, metadata, log, file, bản sao, dữ liệu đã chia sẻ hoặc kết quả AI có trong phạm vi?
- Có dữ liệu người khác xen trong cùng tài liệu/cuộc hội thoại?
- Có trường hợp được loại trừ hoặc giới hạn theo quy định không?

Không trả lời vượt phạm vi rồi tiết lộ dữ liệu người khác. Ví dụ email hỗ trợ có thông tin của người thứ ba; bản sao cần được rà soát và biên tập phù hợp.

Một cá nhân có thể yêu cầu dừng quảng cáo nhưng vẫn muốn duy trì tài khoản dịch vụ. Rút lại một lựa chọn không tự động nghĩa là phải xóa mọi dữ liệu có căn cứ xử lý khác. Workflow nên liên kết purpose ID để dừng đúng hoạt động.

## 7. Bước 4 — Dùng ROPA và data inventory để định tuyến

Nếu không biết dữ liệu nằm ở đâu, tổ chức dễ chỉ xử lý hệ thống chính và bỏ sót bản sao.

Mỗi processing activity trong ROPA nên liên kết với:

- Nhóm chủ thể và trường dữ liệu.
- Nguồn thu thập, API, service, database và nơi lưu.
- Search index, cache, warehouse, analytics, log và backup.
- Bên nhận, processor, sub-processor và đối tác.
- Data owner, system owner, privacy owner và đầu mối liên hệ.
- Retention policy, phương pháp xóa và ngoại lệ.
- Data lineage và workflow quyền hiện có.

### 7.1. Ví dụ ma trận định tuyến

| Nơi lưu/nhận | Dữ liệu có thể có | Owner/task |
| --- | --- | --- |
| Customer database | Hồ sơ tài khoản và liên hệ | Account platform |
| Support ticket | Nội dung yêu cầu và file đính kèm | Support system owner |
| Search index | Bản sao phục vụ tìm kiếm | Search platform |
| Analytics warehouse | Sự kiện và trường phân tích | Data platform |
| Log/APM | Metadata request, có thể có payload | SRE/observability |
| Email service | Địa chỉ nhận và trạng thái gửi | Messaging owner/vendor |
| Cloud storage | File upload và export | Storage owner |
| Nhà cung cấp | Dữ liệu xử lý thay mặt hoặc nhận theo mục đích riêng | Vendor owner |

Đây chỉ là ví dụ. Lấy hệ thống thực tế từ inventory/ROPA và lineage hiện hành. Nguồn chưa xác minh phải tạo task UNKNOWN/NOT_VERIFIED, không giả định nguồn đó không tồn tại.

### 7.2. Tự động hóa định tuyến

Workflow engine có thể tạo task cho owner theo loại dữ liệu hoặc processing activity. Nhưng quyết định về quyền, căn cứ, xung đột, ngoại lệ hoặc từ chối cần người có thẩm quyền khi chính sách yêu cầu. Tự động hóa giúp không quên bước, không thay đánh giá chuyên môn.

## 8. Bước 5 — Xác định thời hạn và theo dõi SLA

Thời hạn xử lý quyền dữ liệu phụ thuộc luật, vai trò, loại yêu cầu, thông tin bổ sung và hoàn cảnh. Không lấy một con số phổ biến áp dụng cho mọi trường hợp.

Một deadline rule nên xác định:

- Quy định/chính sách và phiên bản áp dụng.
- Mốc bắt đầu tính và múi giờ.
- Cách tính ngày làm việc/ngày lịch nếu có.
- Trường hợp gia hạn, tạm dừng hoặc cần thông tin bổ sung.
- Thời điểm cần thông báo cá nhân nếu có thay đổi.
- Người được quyền phê duyệt gia hạn hoặc từ chối.

Mẫu metadata giả lập:

~~~yaml
deadline_rule_id: DSR-RULE-EXAMPLE-03
policy_reference: PRIVACY-POLICY-EXAMPLE-04
trigger_event: valid_request_received
calculation_method: governed-by-applicable-rule
business_calendar: approved-calendar-ref
extension_allowed: requires-authorized-review
notice_required_for_change: true
~~~

Đây là schema minh họa, không đưa ra thời hạn pháp lý cụ thể.

Một yêu cầu có nhiều owner có thể bị chậm ở vendor hoặc hệ thống cũ. Cần deadline tổng theo quy tắc, due date nội bộ cho task, ngưỡng escalation trước hạn và audit trail cho thay đổi due date. Không để việc chờ vendor tự động làm mất mốc tổng.

## 9. Bước 6 — Quyết định ngoại lệ, giới hạn và từ chối

Không phải mọi yêu cầu đều được đáp ứng nguyên trạng. Có thể cần bảo vệ quyền người khác, giữ dữ liệu theo nghĩa vụ hoặc áp dụng ngoại lệ được quy định. Ngoại lệ phải có căn cứ, không được dùng tùy tiện để né workflow.

### 9.1. Hồ sơ ngoại lệ

| Trường | Nội dung |
| --- | --- |
| exception_id | Mã ngoại lệ |
| request_id | Yêu cầu liên quan |
| requested_action | Hành động cá nhân yêu cầu |
| scope_limited | Phần dữ liệu/hành động bị giới hạn |
| policy_or_legal_reference | Quy tắc/điều kiện làm cơ sở |
| reasoning_summary | Lý do và căn cứ |
| approver_role | Vai trò có thẩm quyền |
| reviewed_at | Thời điểm review |
| reassessment_trigger | Ngày hoặc sự kiện đánh giá lại |
| notice_plan | Nội dung phản hồi cho cá nhân |

### 9.2. Ví dụ yêu cầu xóa một phần

Một cá nhân yêu cầu xóa toàn bộ dữ liệu:

- Dữ liệu marketing không còn mục đích và không có lý do giữ phù hợp: chuyển sang xóa.
- Một số hồ sơ giao dịch cần giữ theo điều kiện đã xác minh: hạn chế sử dụng, áp dụng thời hạn.
- Ticket chứa dữ liệu của người thứ ba: xem cách tách/biên tập thay vì cung cấp hoặc xóa mù quáng.
- Backup theo chu kỳ còn tồn tại: kiểm soát restore, access và thời điểm hết vòng đời.

Kết quả có thể là PARTIALLY_COMPLETED cho đến khi task còn lại được xử lý. Phản hồi cần giải thích phần đã xóa, phần được giữ/giới hạn và lý do ở mức phù hợp.

### 9.3. Từ chối một phần

Nếu không thể đáp ứng một phần, ghi căn cứ, evidence, người có thẩm quyền, phần bị ảnh hưởng và cách cá nhân có thể yêu cầu review/khiếu nại theo chính sách áp dụng. Tránh câu trả lời chung “không thể xử lý” cho mọi trường hợp.

## 10. Bước 7 — Thực hiện hành động trên hệ thống

Mỗi task cần xác định rõ đối tượng, thao tác, phạm vi, owner, trạng thái trước/sau và bằng chứng.

### 10.1. Truy cập và cung cấp bản sao

- Tập hợp dữ liệu từ các nguồn trong phạm vi.
- Lọc theo chủ thể và mục đích; kiểm dữ liệu người khác.
- Chuẩn hóa định dạng dễ đọc, giải thích mã/field khi cần.
- Kiểm tra file, loại metadata thừa và nội dung không liên quan.
- Chuyển qua kênh an toàn và xác minh đúng người nhận.

### 10.2. Chỉnh sửa

- Xác minh trường cần sửa và nguồn có thẩm quyền.
- Cập nhật hệ thống chính, tránh sửa một bản sao thủ công không đồng bộ.
- Xem hệ thống phụ, index, cache và bên nhận cần thông báo cập nhật.
- Giữ lịch sử thay đổi phù hợp, không làm lộ dữ liệu cũ không cần thiết.
- Xác minh sau cập nhật bằng test được cấp phép.

### 10.3. Xóa

Workflow xóa cần xem xét database, search index, cache, event store, warehouse, file storage, queue, vendor, export và backup theo lineage.

**Không dùng HTTP 200 hoặc thông báo UI “đã xóa” làm bằng chứng toàn bộ dữ liệu đã bị xóa.** Mỗi nơi cần phương pháp và kết quả phù hợp. Khi backup hoặc nghĩa vụ giữ có ngoại lệ, ghi điều kiện, giới hạn truy cập, retention và xử lý sau restore.

### 10.4. Hạn chế hoặc phản đối

Hành động hạn chế cần tác động tới pipeline đang dùng dữ liệu: API, recommendation, profiling, campaign, export, background job và vendor. Một trường trạng thái trên UI không đủ nếu job vẫn tiếp tục xử lý.

### 10.5. Rút lại lựa chọn

Khi lựa chọn được rút lại, cập nhật trạng thái tin cậy tại nguồn và kiểm mọi consumer. Queue offline, retry, SDK và vendor không được tiếp tục mục đích đã dừng ngoài phạm vi được phép. Dữ liệu đã thu trước đó được quản lý theo căn cứ và chính sách áp dụng; không tự động xóa tất cả nếu có mục đích khác hợp lệ.

## 11. Bước 8 — Phối hợp nhà cung cấp và bên nhận

Yêu cầu có thể liên quan processor, sub-processor hoặc bên nhận độc lập. Khả năng tìm và xử lý dữ liệu phụ thuộc hợp đồng, vai trò và năng lực từng bên.

Quy trình phối hợp:

1. Xác định bên nhận từ ROPA, vendor inventory và lineage.
2. Tạo task có request ID, tham chiếu tối thiểu, loại quyền và hành động cần phối hợp.
3. Gửi qua contact point và kênh bảo mật đã xác minh.
4. Theo dõi tiếp nhận, trạng thái và thời hạn nội bộ.
5. Đánh giá phản hồi/bằng chứng, không chỉ chấp nhận lời xác nhận chung khi cần kiểm sâu hơn.
6. Đối soát dữ liệu đã trả về, sửa, hạn chế hoặc xóa.
7. Đóng task và lưu evidence reference trong workflow chính.

Nếu một bên xử lý theo chỉ dẫn, trách nhiệm hỗ trợ quyền cần được quy định trong thỏa thuận. Nếu bên nhận tự quyết mục đích riêng, phải đánh giá vai trò và trách nhiệm theo hoạt động đó. Vendor không phản hồi phải có escalation, đánh giá rủi ro và phương án theo luật/hợp đồng; không đóng request chỉ vì đã gửi email.

## 12. Bước 9 — Phản hồi cá nhân và đóng yêu cầu

Một phản hồi tốt thường nêu:

- Mã yêu cầu hoặc cách tham chiếu để trao đổi.
- Loại quyền đã xử lý và phạm vi.
- Kết quả đã thực hiện.
- Phần không thể đáp ứng hoặc được giới hạn cùng lý do phù hợp.
- Trạng thái phần còn đang xử lý nếu cần phản hồi theo giai đoạn.
- Cách liên hệ, review hoặc khiếu nại theo quy định áp dụng.
- Cách nhận kết quả an toàn nếu có bản sao dữ liệu.

Không đưa vào phản hồi nội dung kỹ thuật nhạy cảm, dữ liệu người khác hoặc chi tiết có thể làm lộ biện pháp an ninh.

Trước khi đóng, kiểm tra các task con, trạng thái vendor, ngoại lệ/phê duyệt, phản hồi đúng người và kênh, evidence có retention/access phù hợp và không còn task mở bị ẩn dưới trạng thái tổng.

## 13. Ví dụ workflow: yêu cầu xóa tài khoản LearnBridge

Đây là tình huống giả lập để minh họa định tuyến, không phải kết luận pháp lý cho một quốc gia cụ thể.

| Task | Owner | Hành động | Evidence |
| --- | --- | --- | --- |
| Xác minh người yêu cầu | Identity/support | Xác minh qua tài khoản/kênh phù hợp | Verification result ref |
| Xác định phạm vi | Privacy operations | Tách tài khoản, học tập, marketing và support | ROPA/inventory refs |
| Marketing | Marketing platform | Dừng mục đích và xử lý theo quyết định | Deletion result |
| Hồ sơ học tập | Learning platform | Xóa hoặc áp dụng ngoại lệ đã duyệt | Job result/reconciliation |
| Ticket hỗ trợ | Support platform | Kiểm dữ liệu người khác và điều kiện giữ | Ticket action ref |
| Search/warehouse | Data platform | Xóa/cập nhật index và bản sao | Verification ref |
| Email provider | Vendor owner | Gửi task theo vai trò/thỏa thuận | Vendor response ref |
| Backup | Infrastructure | Áp dụng retention, kiểm soát restore | Backup policy/test ref |
| Phản hồi | Privacy operations | Gửi kết quả/giới hạn | Response record ref |

Timeline minh họa:

| Mốc giả lập | Sự kiện | Trạng thái |
| --- | --- | --- |
| 01/12 09:00 | Nhận yêu cầu qua cổng tài khoản | RECEIVED |
| 01/12 09:04 | Xác minh hoàn tất | TRIAGED |
| 01/12 09:20 | Inventory xác định hệ thống liên quan | IN_PROGRESS |
| 01/12 11:10 | Task marketing và support hoàn tất | PARTIALLY_COMPLETED |
| 02/12 10:00 | Data platform xác minh index/warehouse | IN_PROGRESS |
| 02/12 15:00 | Vendor xác nhận tiếp nhận | THIRD_PARTY_PENDING |
| Sau đó | Đối soát, quyết định ngoại lệ/backup và phản hồi | Tùy kết quả |

Các mốc chỉ minh họa cách ghi. **Thời hạn thực tế phải lấy từ deadline rule được xác định cho yêu cầu**, không suy ra từ bảng.

## 14. Dữ liệu workflow và audit trail

### 14.1. Hồ sơ mẫu

~~~yaml
request_id: DSR-EXAMPLE-00042
request_type:
  - erasure
subject_ref: subject-token-42
received_at: "2026-12-01T02:00:00Z"
channel: authenticated-portal
verification:
  status: verified
  method_ref: identity-check-policy-02
deadline_rule_ref: DSR-RULE-EXAMPLE-03
tasks:
  - system_ref: learning-platform
    owner_role: learning-data-owner
    status: completed
  - system_ref: analytics-warehouse
    owner_role: data-platform-owner
    status: in-progress
  - system_ref: email-provider
    owner_role: vendor-manager
    status: pending
decision:
  status: partial
  approval_ref: PRIV-DECISION-EXAMPLE-09
response:
  status: pending
closed_at: null
~~~

Đây là dữ liệu giả lập. Mẫu thể hiện một yêu cầu nhiều task. Không lưu password, OTP hoặc token trong hồ sơ.

### 14.2. Audit trail cần giữ gì?

Audit trail có thể ghi request ID, loại thao tác, actor/role, thời điểm, hệ thống và task, kết quả dạng trạng thái/mã outcome, evidence/decision reference, mốc deadline và lý do thay đổi trạng thái.

Chỉ ghi nội dung cần chứng minh hoạt động. Không lưu mặc định bản sao dữ liệu cá nhân, token, giấy tờ định danh hoặc toàn bộ nội dung trao đổi trong audit log. Evidence nhạy cảm nếu thật sự cần nên nằm ở kho riêng với quyền và retention riêng.

## 15. Tự động hóa nhưng vẫn giữ trách nhiệm

Workflow engine, ticketing hoặc API orchestration có thể:

- Tạo task theo hệ thống và processing activity từ inventory.
- Gửi nhắc việc, escalation và cảnh báo task bị kẹt.
- Kiểm trạng thái hoàn tất và thiếu evidence.
- Gọi API xóa/sửa đã có kiểm soát.
- Ghi sự kiện workflow và tổng hợp KPI.

Các quyết định cần review con người gồm xác minh đại diện hoặc nghi ngờ giả mạo; xung đột với quyền người khác; ngoại lệ/từ chối một phần; rủi ro cao, dữ liệu nhạy cảm hoặc trẻ em; mâu thuẫn luật/hợp đồng/retention; và kết luận nguồn không còn dữ liệu khi evidence chưa đủ.

### 15.1. Quy tắc an toàn cho API thực hiện quyền

API xóa không nên chỉ nhận subject ID do client tự gửi rồi xóa tất cả. Cần:

1. Xác thực principal và quyền thực hiện.
2. Lấy subject reference từ ngữ cảnh tin cậy.
3. Kiểm request ID, loại quyền và quyết định được phê duyệt.
4. Xác định phạm vi hệ thống/trường, policy và ngoại lệ.
5. Thực hiện thao tác có tính idempotent hoặc retry an toàn.
6. Trả trạng thái và evidence reference, không trả payload nhạy cảm không cần.
7. Đối soát downstream và bản sao.

Job chạy lại không được tạo tác dụng phụ bất ngờ hoặc bỏ qua ngoại lệ đã duyệt. API cần xử lý trạng thái trung gian và lỗi một phần.

## 16. Đo lường hiệu quả workflow

| Chỉ số | Cách hiểu | Giới hạn cần ghi |
| --- | --- | --- |
| Request volume by right | Số yêu cầu theo quyền và kênh | Khối lượng tăng có thể do khả năng tiếp cận tốt hơn. |
| Time to triage | Thời gian từ nhận đến phân loại/owner | Phụ thuộc độ phức tạp và chất lượng intake. |
| On-time response rate | Tỷ lệ phản hồi trong deadline rule | Cần thống nhất gia hạn/tạm dừng và quy tắc thị trường. |
| First-pass completion | Hoàn tất không phải mở lại do thiếu nguồn | Không khuyến khích đóng sớm để tăng tỷ lệ. |
| Partial fulfillment rate | Tỷ lệ đáp ứng một phần | Phân tích nguyên nhân, không coi mọi phần là lỗi. |
| Vendor task completion | Task bên ngoài có xác nhận đúng điều kiện/thời gian | Email đã gửi không phải bằng chứng vendor đã làm. |
| Reopen/complaint rate | Yêu cầu mở lại hoặc khiếu nại | Phản ánh phản hồi chưa rõ hoặc xử lý thiếu. |
| Evidence completeness | Task có evidence đủ theo tiêu chí | Nhiều tài liệu không đồng nghĩa evidence tốt. |
| Search coverage | Nguồn trong inventory có đường thực hiện quyền | Công khai nguồn chưa kiểm kê. |

### 16.1. Đọc KPI đúng cách

Trong một kỳ, tổ chức nhận 100 yêu cầu: 70 đã đóng, 20 chờ vendor, 10 chờ xác minh. Tỷ lệ đóng 70% không tự chứng minh hiệu quả tốt hay xấu. Cần xem vendor task đã được escalation chưa; yêu cầu xác minh có được hướng dẫn hợp lý không; 70 request đóng có evidence và phản hồi phù hợp không; có request nào mở lại vì bỏ sót backup hoặc index không.

KPI phải thúc đẩy **hoàn tất chính xác và công bằng**, không khuyến khích từ chối hoặc đóng sớm.

## 17. Lỗi vận hành thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xử lý database chính | Bỏ sót index, log, vendor và backup | Định tuyến từ inventory/lineage |
| Yêu cầu giấy tờ quá mức | Thu thêm dữ liệu nhạy cảm và cản trở quyền | Xác minh theo rủi ro, dùng phiên xác thực khi phù hợp |
| Dùng một thời hạn cho mọi yêu cầu | Sai quy tắc theo quyền/thị trường | Deadline rule có nguồn, version và owner |
| Gộp mọi yêu cầu vào một trạng thái | Che phần đã hoàn tất và task bị kẹt | Tách task theo quyền, hệ thống, bên nhận |
| Gửi email vendor nhưng không theo dõi | Không biết yêu cầu đã thực hiện chưa | Owner, due date, escalation và evidence |
| Xóa mọi dữ liệu ngay | Có thể bỏ qua nghĩa vụ giữ hoặc quyền người khác | Review ngoại lệ theo thẩm quyền |
| Giữ tất cả vô thời hạn | Tăng rủi ro và trái minimization | Retention policy và review ngoại lệ |
| Ghi PII đầy đủ vào audit log | Tạo kho dữ liệu nhạy cảm mới | Metadata tối thiểu và evidence reference |
| Chỉ tin trạng thái UI | Backend/job/vendor có thể vẫn xử lý | Verify runtime ở consumer và nơi nhận |
| Không có mở lại/khiếu nại | Không sửa được kết quả sai | Reopen state và escalation |

## 18. Bài tập tình huống

### Tình huống A — Xóa tài khoản nhưng có hồ sơ giao dịch cần giữ

Người dùng yêu cầu xóa tài khoản và toàn bộ thông tin. Bộ phận phụ trách cho biết một số hồ sơ giao dịch phải lưu theo điều kiện áp dụng.

**Gợi ý:** Tách dữ liệu theo mục đích/nguồn; xác minh điều kiện giữ với người có thẩm quyền; xóa hoặc ngừng mục đích không còn cần; hạn chế sử dụng và truy cập phần phải giữ; đặt điều kiện đánh giá lại; phản hồi phần đã xử lý và phần bị giới hạn.

### Tình huống B — Người đại diện yêu cầu hồ sơ của trẻ

Một người tự nhận là phụ huynh yêu cầu toàn bộ thông tin học tập và ghi chú riêng của trẻ.

**Gợi ý:** Không gửi ngay tới email họ cung cấp. Xác minh danh tính và thẩm quyền, cân nhắc quyền/lợi ích của trẻ, kiểm dữ liệu người khác và giới hạn nội dung. Chuyển review chuyên trách nếu có tranh chấp hoặc nguy cơ gây hại.

### Tình huống C — Tài khoản xóa nhưng analytics vẫn nhận event

Workflow đánh dấu CLOSED nhưng SDK vẫn gửi sự kiện có subject reference.

**Gợi ý:** Chưa thể coi là hoàn tất. Kiểm client, queue, backend, event bus, vendor và cache; xác minh ngừng xử lý theo mục đích liên quan và đối soát dữ liệu đã gửi.

### Tình huống D — Vendor không phản hồi

Nhà cung cấp email chưa trả lời task xóa sau nhiều lần nhắc.

**Gợi ý:** Không đóng chỉ vì đã gửi email. Escalate theo owner/hợp đồng, xem nghĩa vụ và năng lực, đánh giá rủi ro, phản ánh trạng thái chưa hoàn tất và thông báo phù hợp.

### Tình huống E — Yêu cầu truy cập chứa dữ liệu người khác

Người dùng yêu cầu bản sao email hỗ trợ có thông tin của một khách hàng khác.

**Gợi ý:** Rà phạm vi quyền và dữ liệu bên thứ ba; biên tập/loại nội dung cần bảo vệ theo quy tắc áp dụng hoặc giải thích phần giới hạn. Lưu evidence của phiên bản đã rà soát.

### Tình huống F — Hết thời hạn nhưng task con vẫn mở

Dashboard cho thấy phản hồi đúng hạn nhưng task ở search index chưa hoàn tất.

**Gợi ý:** Không dùng trạng thái phản hồi che việc thực thi chưa xong. Ghi riêng mốc phản hồi và hành động, kiểm tra nội dung phản hồi có minh bạch, escalation và theo dõi kết quả. KPI cần phản ánh cả phản hồi và hành động.

## 19. Lộ trình triển khai workflow quyền dữ liệu

| Giai đoạn | Công việc | Kết quả cần có |
| --- | --- | --- |
| 1. Baseline | Kiểm kê quyền, đầu mối, kênh; xác định luật/policy theo hoạt động | Ma trận quyền, owner, deadline rule và gap list |
| 2. Data mapping | Kết nối ROPA, catalog, lineage, vendor và retention | Danh sách nguồn, bản sao, người nhận và đường định tuyến |
| 3. Minimum viable workflow | Intake, request ID, triage, xác minh, owner, status và escalation | Quy trình thống nhất có audit |
| 4. System integration | Tích hợp API xóa/sửa, search, warehouse, vendor và backup | Hành động và đối soát |
| 5. Security/privacy controls | Quyền truy cập, evidence, đại diện, ngoại lệ | Quy tắc kiểm soát và phê duyệt |
| 6. Metrics and assurance | Dashboard, kiểm thử, diễn tập, audit mẫu | Chỉ số có định nghĩa và bằng chứng |
| 7. Continuous improvement | Review thay đổi, khiếu nại, sự cố và finding | Workflow cập nhật theo sản phẩm/quy định |

### 19.1. Bắt đầu từ phạm vi đủ nhỏ

Có thể chọn một sản phẩm và một loại yêu cầu phổ biến để thí điểm. Phạm vi vẫn cần có đường xử lý ngoại lệ, vendor và nguồn dữ liệu phụ; không chọn một case dễ rồi tuyên bố toàn tổ chức đã có năng lực.

Sau thí điểm, đo task trễ, nguồn không tìm thấy và bước cần thao tác tay; kiểm trường hợp dữ liệu người khác hoặc đại diện; xác minh kết quả ở hệ thống/bản sao; thu phản hồi; điều chỉnh schema, owner, deadline rule và escalation trước khi mở rộng.

## 20. Ma trận nghiệm thu workflow

| ID | Tiêu chí | Bằng chứng mong đợi |
| --- | --- | --- |
| DSR-AC-01 | Yêu cầu qua kênh công bố được ghi nhận và cấp ID | Intake log đã giảm dữ liệu, test đa kênh |
| DSR-AC-02 | Có phân loại quyền và deadline rule phù hợp | Triage record, rule reference |
| DSR-AC-03 | Xác minh danh tính/thẩm quyền theo rủi ro | Verification outcome, test đại diện |
| DSR-AC-04 | Định tuyến tới hệ thống/bên nhận trong data map | ROPA/inventory mapping, task coverage |
| DSR-AC-05 | Ngoại lệ được review đúng thẩm quyền | Decision record, policy/legal reference |
| DSR-AC-06 | Xóa/sửa/hạn chế được kiểm ở nguồn liên quan | Result, reconciliation, evidence ref |
| DSR-AC-07 | Vendor task có owner, due date, escalation và kết quả | Vendor request/response, verification |
| DSR-AC-08 | Phản hồi đúng người, kênh và phạm vi | Response record, channel verification |
| DSR-AC-09 | Audit trail tối thiểu và được bảo vệ | Access review, retention, log sample |
| DSR-AC-10 | Task chưa xong không bị che bởi trạng thái tổng | Workflow state test, dashboard reconciliation |
| DSR-AC-11 | Có mở lại/complaint và review | Reopen test, escalation record |
| DSR-AC-12 | Metrics có định nghĩa, phạm vi, mẫu số và nguồn | KPI specification, sample report |

## 21. Checklist vận hành

**Khi nhận yêu cầu**

- [ ] Kênh tiếp nhận và hướng dẫn dễ tìm, phù hợp cá nhân.
- [ ] Có request ID, thời điểm nhận, loại quyền và owner.
- [ ] Xác minh ở mức cần thiết và qua kênh an toàn.
- [ ] Đã xem xét đại diện, trẻ em hoặc tình huống cần review đặc biệt.
- [ ] Tách nhiều quyền/phạm vi trong cùng một yêu cầu.
- [ ] Deadline rule có nguồn, phiên bản, mốc bắt đầu và người điều chỉnh.

**Trong xử lý**

- [ ] Tra cứu ROPA, inventory, lineage, vendor và bản sao.
- [ ] Có task owner, due date, status và escalation.
- [ ] Ngoại lệ/từ chối có căn cứ và người phê duyệt.
- [ ] Xóa/sửa/hạn chế được kiểm ở hệ thống, queue, index, log và bên nhận trong phạm vi phù hợp.
- [ ] Backup và dữ liệu phải giữ có kiểm soát retention, restore và quyền.
- [ ] Evidence giảm thiểu dữ liệu và được lưu ở kho phù hợp.

**Trước khi đóng**

- [ ] Task con đã đối soát; phần chưa xong không bị ẩn.
- [ ] Phản hồi giải thích kết quả và giới hạn phù hợp.
- [ ] Đúng người nhận và kênh an toàn.
- [ ] Có đường review/khiếu nại hoặc mở lại.
- [ ] Audit trail và retention được áp dụng.
- [ ] KPI/finding phản ánh chất lượng và thời gian xử lý.

## 22. Câu hỏi tự kiểm tra

1. Vì sao công bố quyền trên trang web chưa đủ chứng minh có thể thực hiện quyền?
2. Vì sao xác minh danh tính cần theo rủi ro và nguyên tắc giảm dữ liệu?
3. Một yêu cầu có thể cần nhiều task và trạng thái con vì sao?
4. ROPA và data inventory giúp workflow ở bước nào?
5. Vì sao không dùng một thời hạn cố định cho mọi loại yêu cầu/thị trường?
6. Xóa một phần và giữ dữ liệu theo điều kiện hợp lệ nên biểu diễn thế nào?
7. Tại sao gửi email yêu cầu vendor xóa chưa đủ đóng task?
8. Vì sao audit trail không nên lưu nguyên giấy tờ hoặc nội dung nhạy cảm mặc định?
9. Cần làm gì khi SDK tiếp tục gửi event sau khi quyền đã được thực hiện?
10. KPI nào có thể khiến workflow hành xử sai nếu chỉ tối ưu số request đóng?

**Gợi ý đáp án:** (1) Cần nguồn dữ liệu, owner, quyền, hệ thống, vendor và cách thực hiện. (2) Xác minh quá mức tạo thêm dữ liệu nhạy cảm và cản trở quyền. (3) Nhiều loại quyền, hệ thống và bên nhận có điều kiện/hành động khác nhau. (4) Định tuyến tới nơi lưu, hoạt động, owner và recipient. (5) Quy định, vai trò, quyền, mốc bắt đầu và ngoại lệ khác nhau. (6) PARTIALLY_COMPLETED hoặc trạng thái tương đương, nêu phần đã xong và phần được giữ/đang xử lý. (7) Gửi yêu cầu không chứng minh bên nhận đã làm hoặc có evidence. (8) Tránh tạo kho PII/secret mới. (9) Kiểm source/queue/vendor, ngăn mục đích đã dừng và đối soát dữ liệu đã gửi. (10) Tỷ lệ đóng hoặc thời gian trung bình nếu khuyến khích đóng sớm, bỏ sót task hoặc từ chối.

## 23. Ghi nhớ

**Workflow là cách biến quyền dữ liệu thành hành động có thể thực hiện và kiểm chứng.** Bắt đầu bằng tiếp nhận và xác minh phù hợp, phân loại yêu cầu, dùng ROPA/data inventory để tìm đúng nguồn, định tuyến tới owner và vendor, quyết định ngoại lệ theo thẩm quyền, thực hiện trên các nơi lưu liên quan, đối soát rồi phản hồi cá nhân.

Theo **Privacy by Design**, quyền cần có mặt trong thiết kế dữ liệu và sản phẩm ngay từ đầu: mỗi mục đích có owner, mỗi nơi lưu có đường thực hiện quyền, mỗi bên nhận có trách nhiệm phối hợp, mỗi ngoại lệ có căn cứ và mỗi trạng thái có bằng chứng. Đo lường không chỉ xem yêu cầu đóng nhanh hay chậm mà còn xem kết quả có đầy đủ, chính xác, an toàn và dễ hiểu với cá nhân hay không.
