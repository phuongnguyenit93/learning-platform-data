# Data sharing purpose

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **data sharing purpose (mục đích chia sẻ dữ liệu)**: tại sao một tập dữ liệu được chuyển cho **một bên nhận cụ thể**, để thực hiện **một hoạt động đã xác định**, trong **phạm vi và thời gian cần thiết**.
- Phân biệt mục đích chia sẻ với **mục đích thu thập ban đầu**, **căn cứ/điều kiện xử lý**, **căn cứ hợp đồng**, **lý do kỹ thuật của API**, **nhãn phân loại** và **quyền truy cập**; không thay thế khái niệm này bằng một câu “để hỗ trợ hoạt động kinh doanh”.
- Lập ma trận **purpose → recipient → data fields → row scope → action → thời điểm → retention → onward sharing**, từ đó xác định dữ liệu nào cần, dữ liệu nào phải loại và dữ liệu nào cần đánh giá bổ sung.
- Thiết kế **purpose-bound sharing** cho API, event/message, export CSV, dashboard/BI, tích hợp nhà cung cấp, support ticket và đường sao chép dữ liệu; biết khi nào dùng **projection, aggregation, masking, pseudonymization** hoặc không chia sẻ.
- Xác định yêu cầu phê duyệt, phân quyền, kiểm chứng bên nhận, điều kiện xử lý, metadata, giới hạn mục đích sử dụng tiếp theo và quản lý thay đổi.
- Quản lý vòng đời bản chia sẻ: nhật ký metadata, bản sao, cache, log, retry/DLQ, archive, backup, vendor, dữ liệu kiểm thử, retention và yêu cầu xóa/hạn chế xử lý hợp lệ.
- Thực hành kiểm tra **chỉ chuyển đúng dữ liệu cho đúng bên nhận và đúng mục đích**, có bằng chứng kỹ thuật và quản trị, thay vì chỉ dựa vào tuyên bố trong tài liệu.

## 1. Data sharing purpose là gì?

**Data sharing purpose** là **mục tiêu xử lý cụ thể và được xác định trước** mà việc cung cấp, chuyển, mở quyền truy cập hoặc cho phép sử dụng dữ liệu cho một bên nhận nhằm thực hiện. Mục đích phải đủ rõ để đánh giá **bên nhận có thật sự cần dữ liệu nào, dùng vào việc gì, trong bao lâu và có được chuyển tiếp không**.

Ví dụ, một cửa hàng trực tuyến gửi thông tin đơn hàng cho đơn vị vận chuyển để **giao kiện hàng đang xử lý**. Mục đích này có thể cần tên, địa chỉ nhận, số liên hệ phù hợp và mã vận đơn; nó **không tự động bao gồm** việc gửi ngày sinh, lịch sử tìm kiếm, điểm đánh giá gian lận, sở thích tiếp thị hoặc toàn bộ hồ sơ khách hàng.

Ví dụ về statement có phạm vi:

> “Chia sẻ thông tin người nhận và vận đơn cần thiết cho đối tác vận chuyển đã được phê duyệt, nhằm điều phối và hoàn tất việc giao những đơn đang thuộc trách nhiệm của đối tác, chỉ trong khoảng thời gian cần cho quy trình giao nhận và các nghĩa vụ áp dụng.”

Statement trên còn cần đối chiếu dữ liệu thật, điều kiện xử lý, hợp đồng và chính sách; nó không phải bằng chứng tự động cho phép chuyển bất kỳ trường nào.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chủ đề thuộc chương **Minimization chia sẻ** vì định nghĩa mục đích là điều kiện để thiết kế **giảm số trường, số bản ghi, số bên nhận, số bản sao và thời gian dữ liệu tồn tại ngoài nguồn**. Phân loại/label, masking, quyền, log, backup, dữ liệu test, retention và xóa là các kiểm soát liên kết sau khi biết **tại sao dữ liệu phải đi ra ngoài một ranh giới**.

> **Nguyên tắc:** Việc một hệ thống **có dữ liệu** không có nghĩa mọi bên nhận đều **cần dữ liệu đó**. Mỗi đường chia sẻ phải có mục đích và tập dữ liệu tối thiểu của riêng nó.

### 1.1. “Sharing” rộng hơn gửi file cho bên ngoài

Trong bài này, *chia sẻ dữ liệu* được xem ở cả:

- **Nội bộ tổ chức:** team hỗ trợ xem dữ liệu từ team đơn hàng; service analytics nhận event; bộ phận BI tải dữ liệu từ warehouse.
- **Giữa các hệ thống:** Checkout API gọi Shipping API, một topic được nhiều consumer subscribe, ETL copy dữ liệu sang search index.
- **Với bên ngoài:** đơn vị vận chuyển, cổng thanh toán, nhà cung cấp email, đơn vị quan sát hệ thống, đối tác phân tích.
- **Qua bản xuất và quyền truy cập:** tải CSV, tạo link chia sẻ, cung cấp dashboard, gửi tệp qua ticket, mở truy cập object storage hoặc cho đối tác gọi API.
- **Sao chép hỗ trợ vận hành:** tạo bản cho staging/test, điều tra sự cố, backup hoặc archive; không phải mọi luồng này là “chia sẻ cho bên thứ ba”, nhưng đều có **đích và phạm vi truy cập** cần đánh giá.

Đường truyền không phải chỉ có HTTP request: cache, queue, retry, dead-letter queue, log và bản sao cũng có thể khiến dữ liệu đến nơi khác mục đích ban đầu.

### 1.2. Một mục đích rõ phải kiểm chứng được

“Cải thiện sản phẩm”, “phân tích”, “hỗ trợ đối tác”, “vận hành” thường **quá rộng** nếu dùng làm lý do cho mọi trường và mọi người nhận.

Một mục đích có thể kiểm chứng tốt hơn:

- “Tính số lượng đơn được giao thành công theo tuần, theo đơn vị vận chuyển.”
- “Gửi trạng thái thanh toán và mã giao dịch cần thiết để đối soát một kỳ cụ thể.”
- “Liên hệ người nhận để xử lý việc giao một vận đơn được phân công.”
- “Ghi event thay đổi quyền của tài khoản quản trị để phát hiện và điều tra thao tác bất thường.”

Những câu này giúp đặt câu hỏi **trường nào là cần, trường nào có thể tổng hợp và khi nào không còn lý do giữ dữ liệu**.

## 2. Phân biệt các khái niệm không thể thay thế nhau

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Collection purpose** | Vì sao thu dữ liệu ở nguồn? | Thu địa chỉ để xử lý đơn giao hàng |
| **Data sharing purpose** | Vì sao chuyển hoặc mở dữ liệu cho bên nhận này? | Cho carrier giao đơn đã được phân công |
| **Recipient purpose / permitted use** | Bên nhận được phép dùng dữ liệu để làm gì? | Sắp tuyến, giao hàng và xử lý hoàn trả theo thỏa thuận |
| **Legal basis / processing condition** | Hoạt động xử lý/chia sẻ có điều kiện pháp lý nào? | Phải đánh giá theo luật, vai trò và bối cảnh áp dụng |
| **Classification label** | Dữ liệu cần mức bảo vệ gì? | `CONFIDENTIAL` hoặc `RESTRICTED` theo chính sách mẫu |
| **Authorization** | Ai được xem/chuyển/thay đổi dữ liệu nào? | Shipping Worker chỉ đọc đơn do mình xử lý |
| **Data category** | Thông tin thuộc nhóm nào? | Contact, location, transaction, behavioral data |
| **Retention purpose** | Giữ bản sao tới khi nào và vì sao? | Hỗ trợ giao nhận/đối soát/nghĩa vụ được xác định |
| **Onward sharing** | Bên nhận có chuyển dữ liệu tiếp cho ai? | Carrier chuyển trường tối thiểu tới đơn vị giao chặng cuối |
| **Audit/evidence** | Chứng minh gì đã được duyệt và thực hiện? | Policy version, recipient, field set, decision, outcome |

**Purpose không phải authorization.** Một dịch vụ biết mục đích `P-DELIVERY` vẫn không tự được phép đọc đơn bất kỳ; phải kiểm tra service identity, tenant, order, field và người nhận.

**Purpose không phải legal basis.** Một statement “để gửi quảng cáo” không tự tạo điều kiện xử lý hợp pháp. Ngược lại, có một điều kiện xử lý được xác định cũng không cho phép thu/chia sẻ vô hạn ngoài phạm vi cần thiết. Những nghĩa vụ cụ thể như minh bạch, thỏa thuận, chuyển dữ liệu ra nước ngoài, quyền của chủ thể dữ liệu hoặc thông báo sự cố cần được đánh giá theo bối cảnh, không suy một quy tắc pháp lý áp dụng cho mọi trường hợp.

### 2.1. Cùng một trường có thể phục vụ nhiều mục đích

Số điện thoại người nhận có thể cần cho giao hàng, hỗ trợ sau giao hoặc xác minh một giao dịch. Những mục đích này **không tự cho phép** nhà vận chuyển dùng số để marketing hoặc đội BI đọc số khi chỉ cần thống kê.

Thiết kế nên lưu mỗi **purpose** độc lập với danh sách **field được phép và recipient**, thay vì một cờ `share_phone=true` áp dụng cho mọi bên.

### 2.2. “Service provider” không phải giấy phép chuyển mọi thứ

Việc thuê bên xử lý hoặc ký hợp đồng không làm mọi trường trong hồ sơ khách hàng trở thành cần thiết. Cần đánh giá **vai trò, nghĩa vụ và ranh giới sử dụng** theo quy định/hợp đồng, đồng thời có **field minimization, access control và lifecycle** tương ứng.

Không dùng cách gọi “đối tác đã ký NDA” làm căn cứ đủ để gửi nguyên database.

## 3. Purpose statement phải có những thành phần gì?

Một statement dùng được trong thiết kế nên mô tả **ai – làm gì – trên dữ liệu nào – cho đối tượng nào – trong hoàn cảnh và thời gian nào – với giới hạn gì**.

### 3.1. Mẫu soạn mục đích chia sẻ

Có thể dùng cấu trúc:

> “Chia sẻ **[nhóm dữ liệu hoặc tập trường]** về **[đối tượng/bản ghi trong phạm vi]** cho **[bên nhận đã xác định]** để **[hành động và kết quả cụ thể]**, trong **[sự kiện/khoảng thời gian áp dụng]**; chỉ cho phép **[cách sử dụng/chuyển tiếp đã xác định]**, theo **[điều kiện xử lý/chính sách cần thẩm định]**.”

Ví dụ:

> “Cung cấp mã vận đơn, địa chỉ giao và số liên hệ của các đơn đang được phân công cho Carrier A qua API giao hàng, để điều phối và hoàn tất giao nhận, không dùng cho quảng cáo hoặc phân tích hành vi; giới hạn quyền, chuyển tiếp và lưu giữ theo thỏa thuận và chính sách được phê duyệt.”

### 3.2. Dấu hiệu statement còn quá rộng

| Statement chưa đủ | Vấn đề | Cách thu hẹp |
|---|---|---|
| “Phục vụ hoạt động” | Không biết hoạt động nào | Gắn workflow, đầu ra và sự kiện |
| “Cho tất cả đối tác liên quan” | Không có recipient cụ thể | Liệt kê từng nhóm đối tác/recipient ID |
| “Dữ liệu khách hàng cần thiết” | Không xác định field | Lập field allowlist và row scope |
| “Dùng để analytics” | Không biết câu hỏi phân tích | Chỉ rõ metric, cohort, kỳ, mức tổng hợp |
| “Giữ khi còn hữu ích” | Không có điều kiện hết hạn | Retention trigger và rule được phê duyệt |
| “Chia sẻ khi được phép” | Không nói phép do ai cấp, dựa trên gì | Xác định người có thẩm quyền, control và căn cứ review |
| “Để cải thiện dịch vụ” | Có thể mở rộng từ vận hành sang profiling | Ghi rõ chức năng, dữ liệu, người nhận và giới hạn |

Một purpose đủ cụ thể phải cho phép **từ chối một trường không liên quan**. Nếu mọi dữ liệu đều có thể được giải thích là phục vụ statement, cần viết lại.

### 3.3. Purpose ID không thay thế mô tả

Một mã như `P-SHIPMENT-FULFILLMENT` giúp hệ thống truy chiếu chính sách nhưng **không đủ để người review hiểu**. Registry nên ghi mô tả, owner, điều kiện áp dụng, liên kết field/recipient, policy version, thời điểm hiệu lực và trạng thái phê duyệt.

Không gắn một `purpose_id` chung cho toàn bộ marketing, thanh toán, vận chuyển, điều tra lỗi và hỗ trợ chỉ vì chúng đều phục vụ “khách hàng”.

## 4. Điều kiện tiên quyết: data inventory, classification và data map

Một nhóm chỉ có thể tối thiểu hóa chia sẻ nếu biết **nguồn nào giữ dữ liệu, loại dữ liệu nào hiện diện và đường đi thực tế ra sao**.

### 4.1. Tài sản cần kiểm kê

Tối thiểu cần nhận diện:

- Database/table/field chứa thông tin gốc.
- Dịch vụ/API và event producer đọc dữ liệu nguồn.
- Topic/queue/DLQ, connector và những consumer được subscribe.
- API gateway, reverse proxy, cache và search index.
- Export service, kho lưu file, link tải, email attachment.
- Data warehouse, BI, dashboard và công cụ analytics.
- Log, trace, APM, error reporting, SIEM, collector và vendor observability.
- Object archive, snapshot, backup và bản restore.
- Staging/test, synthetic fixtures và các ngoại lệ dùng dữ liệu production.
- Đối tác ngoài tổ chức, bên nhận tiếp theo nếu có và nơi họ lưu.

### 4.2. Data category và nhãn ảnh hưởng quyết định thế nào?

Một payload có thể chứa:

| Data category | Ví dụ | Câu hỏi khi chia sẻ |
|---|---|---|
| **Personal data trực tiếp** | Tên, email, điện thoại, địa chỉ | Bên nhận có cần nhìn giá trị thật không? |
| **Định danh gián tiếp** | Customer ID, order ref, session ID, IP | Có thể liên kết người qua bảng/nguồn khác không? |
| **Financial/transaction** | Mã giao dịch, giá trị đơn, phương thức thanh toán | Bên nhận cần amount, status hay full history? |
| **Behavioral/inferred** | Clickstream, preference, propensity score | Purpose có thật sự cần theo người và độ chi tiết này? |
| **Free text** | Ghi chú giao, mô tả khiếu nại | Có thể chứa thông tin nhạy cảm không dự đoán được |
| **Credential/secret** | API token, cookie, OTP, private key | Không đưa vào payload chia sẻ không cần thiết; quản trị riêng |
| **Business confidential** | Giá mua, thuật toán nội bộ, quyền quản trị | Có bị lộ thông tin kinh doanh hoặc cơ chế bảo vệ không? |

Nhãn như `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` là **ví dụ của taxonomy nội bộ**, không phải chuẩn pháp lý chung. Một tập có thể là personal data ngay cả khi chỉ chứa pseudonym hoặc mã đơn liên kết được.

**Không dùng nhãn thấp để tự cho phép chia sẻ.** Việc chuyển dữ liệu đã được phân loại còn phụ thuộc purpose, người nhận, trường, bản ghi, thẩm quyền và điều kiện xử lý.

### 4.3. Data flow phải mô tả field chứ không chỉ service

Sơ đồ “Order DB → Shipping API → Carrier” chưa trả lời:

- Trường nào được lấy từ Order DB?
- Có thêm dữ liệu từ Customer Profile không?
- API có trả toàn bộ customer object?
- Partner A có nhận đủ địa chỉ, Partner B chỉ nhận mã vùng?
- Log/gateway có lưu raw request trước khi gửi?
- Bản copy có vòng đời và nơi lưu nào?

Cần **field-level lineage** ở mức độ phù hợp rủi ro, đặc biệt khi chia sẻ dữ liệu cá nhân, dữ liệu nhạy cảm hoặc số lượng lớn.

## 5. Ma trận purpose – recipient – field – scope

Đây là công cụ quan trọng nhất để chuyển tuyên bố mục đích thành quyết định có thể kiểm tra.

### 5.1. Ví dụ cho nền tảng bán hàng

| Purpose ID | Bên nhận | Kết quả cần đạt | Tập trường cân nhắc | Dữ liệu không tự được phép gửi |
|---|---|---|---|---|
| `P-DELIVERY` | Carrier đã được duyệt | Giao đơn được phân công | Shipment ref, tên/địa chỉ/số liên hệ cần cho giao nhận | Ngày sinh, lịch sử duyệt web, điểm marketing |
| `P-PAYMENT-SETTLEMENT` | Payment provider | Xử lý/đối soát giao dịch | Mã giao dịch, amount, currency, trạng thái, trường cần theo tích hợp | Toàn bộ hồ sơ khách, ghi chú giao hàng |
| `P-TRANSACTIONAL-NOTICE` | Email provider | Gửi thông báo đơn hàng | Địa chỉ email của người nhận, nội dung thông báo tối thiểu | Lịch sử mua nhiều năm, hồ sơ profiling |
| `P-SUPPORT-CASE` | Công cụ hỗ trợ được duyệt | Xử lý một ticket cụ thể | Case ref, order ref, dữ liệu cần cho tình huống sau khi xét quyền | Full database, token, dữ liệu của đơn không liên quan |
| `P-OPERATIONS-METRICS` | BI nội bộ | Tính tỷ lệ giao thành công | Carrier code, kỳ, tổng số, trạng thái | Tên, điện thoại, địa chỉ nếu không cần |
| `P-SECURITY-AUDIT` | SIEM/Security | Phát hiện/thẩm tra thay đổi quyền | Actor ref, action, resource ref, outcome, thời gian phù hợp | Password, session token, full request body |
| `P-OPTIONAL-MARKETING` | Đối tác marketing được duyệt nếu phù hợp | Thực hiện một chiến dịch xác định | Chỉ trường, người nhận, điều kiện xử lý đã review | Tự động nhận dữ liệu chỉ vì đã có email ở checkout |

Bảng là **minh họa thiết kế**, không tự khẳng định các chuyển giao trên đã được pháp luật cho phép. Mỗi dòng phải được đánh giá theo bối cảnh và chính sách tổ chức.

### 5.2. Mỗi dòng phải có row scope

Ngay cả khi Carrier A được nhận số điện thoại để giao hàng, họ **không cần số điện thoại của mọi khách**. Row scope có thể là:

- Các đơn đang được **phân công** cho Carrier A.
- Các đơn trong trạng thái **đang điều phối/giao/hoàn trả** thuộc mục đích đã định.
- Những trường hợp được phép xử lý theo **vùng/khách hàng/tenant** phù hợp.
- Một **khoảng thời gian** hoặc cửa sổ sự kiện cụ thể.

Việc lọc field mà không lọc **record** có thể vẫn là chia sẻ quá mức.

### 5.3. Thời điểm chia sẻ cũng là một giới hạn

Không phải trường nào cần ở mọi bước:

| Giai đoạn | Có thể cần | Chưa chắc cần |
|---|---|---|
| Ước lượng phí giao | Vùng/khối lượng hoặc địa chỉ đã giảm độ chi tiết | Tên đầy đủ, số điện thoại người nhận |
| Tạo yêu cầu vận chuyển | Mã đơn, thông tin cần tạo vận đơn | Hồ sơ marketing, lịch sử tìm kiếm |
| Điều phối giao chặng cuối | Thông tin liên lạc/giao nhận cần thực tế | Toàn bộ chi tiết thanh toán |
| Đối soát phí vận chuyển | Mã vận đơn, trạng thái, chi phí liên quan | Số điện thoại và ghi chú riêng tư |
| Báo cáo vận hành hàng tuần | Chỉ số tổng hợp | Raw danh sách người nhận |

**Just-in-time sharing** có thể giúp giảm thời gian đối tác giữ thông tin định danh. Tuy nhiên, cần thiết kế độ tin cậy, retry và khả năng hỗ trợ nghiệp vụ thực tế.

## 6. Purpose không thay thế đánh giá điều kiện xử lý

Mục đích rõ là một phần cần thiết của governance, nhưng **không tự chứng minh một hoạt động xử lý hoặc chia sẻ được phép**.

### 6.1. Những nhóm vấn đề cần xem riêng

1. Hoạt động xử lý có **điều kiện/căn cứ hợp lệ** theo quy định áp dụng không?
2. Chủ thể dữ liệu có cần được **cung cấp thông tin**, có lựa chọn/quyền nào liên quan không?
3. Những dữ liệu cụ thể có thuộc **nhóm cần bảo vệ đặc biệt** trong bối cảnh đó không?
4. Tổ chức và bên nhận đảm nhận vai trò nào trong hoạt động xử lý? Vai trò theo pháp luật **không suy được chỉ từ tên hợp đồng**.
5. Có điều kiện **chia sẻ/chuyển quốc tế, bên xử lý phụ, lưu tại bên thứ ba hoặc bảo mật chuyên ngành** cần thẩm định không?
6. Có nghĩa vụ **retention, an ninh, thông báo, kiểm toán hoặc xử lý yêu cầu của cá nhân** không?
7. Mục đích mới có tương thích với mục đích ban đầu hay cần một quá trình đánh giá bổ sung?

Không có công thức chung “mọi chia sẻ dữ liệu cá nhân đều cần consent” hoặc “đã có hợp đồng thì không cần đánh giá thêm”. Quyết định cụ thể tùy hệ quy định, tổ chức và hoạt động; cần sự tham gia của bộ phận có thẩm quyền khi cần.

### 6.2. Consent và purpose phải được quản trị chính xác khi có áp dụng

Nếu một mục đích dựa trên lựa chọn của người dùng theo điều kiện áp dụng, cần biết:

- Lựa chọn liên quan **mục đích nào**, bên nhận/nhóm bên nhận nào, dữ liệu nào?
- Lựa chọn có được ghi nhận đúng nguồn/thời điểm/phiên bản?
- Trạng thái `UNSET`, `OPTED_IN`, `OPTED_OUT` có bị nhầm với default UI/DB không?
- Khi lựa chọn thay đổi hoặc bị rút, downstream và bản sao nào cần xử lý theo chính sách?
- Có cơ chế ngăn một chiến dịch cũ tiếp tục dùng danh sách không còn phù hợp không?

**Không dùng cờ `consent=true` do client tự khai để bỏ qua kiểm tra nguồn và phạm vi**, và không mặc định mỗi nghiệp vụ cần consent thay vì điều kiện xử lý khác.

### 6.3. “Nội bộ” cũng cần purpose

Một team BI trong cùng công ty có thể được phép xem **chỉ số đơn hàng**, nhưng điều đó không có nghĩa mọi analyst được xem raw số điện thoại. Purpose, least privilege và minimization vẫn áp dụng cho chia sẻ giữa đơn vị nội bộ.

## 7. Quy trình phê duyệt một đường chia sẻ

### Bước 1 — Đăng ký yêu cầu

Ghi bên đề xuất, business owner, recipient, nguồn dữ liệu, purpose statement, công việc đầu ra và thời điểm dự kiến. Nếu purpose chưa cụ thể, chuyển về trạng thái `NEEDS_CLARIFICATION` thay vì mở quyền.

### Bước 2 — Xác định nhóm dữ liệu và mức phân loại

Từ inventory/metadata, xác minh các data categories, mức nhãn, field tự do, định danh trực tiếp/gián tiếp, secret và khả năng liên kết từ nguồn bổ sung.

Nếu chưa biết liệu payload có chứa dữ liệu nhạy cảm, phải **kiểm tra contract, schema và code path**, không giả định “chỉ là metadata kỹ thuật”.

### Bước 3 — Lập phép thử tính cần thiết

Đối với **từng field**, hỏi:

- Nếu bỏ field này, bên nhận có còn hoàn thành mục đích không?
- Nếu thay bằng **trạng thái, mã tham chiếu, giá trị rút gọn hoặc aggregate**, có đủ không?
- Nếu bên nhận chỉ cần một **bản ghi/nhóm dữ liệu**, vì sao cần gửi cả bảng?
- Nếu cần dữ liệu có định danh, có thể chỉ gửi **lúc dùng** không?
- Nếu cần trong một tháng, vì sao endpoint hoặc export cung cấp toàn bộ lịch sử?

Đây là **field-to-purpose justification**: cơ sở để nói “không” với các cột dư.

### Bước 4 — Đánh giá bên nhận và điều kiện xử lý

Xác định danh tính bên nhận, quan hệ pháp lý/hợp đồng phù hợp, hoạt động được phép, bảo vệ cần thiết, vai trò, ranh giới chuyển tiếp, vùng lưu, khả năng đáp ứng quyền/yêu cầu xóa và sự cố.

Không thể chỉ kiểm tra địa chỉ email hoặc hostname để biết bên nhận được phép dùng dữ liệu cho mục đích nào.

### Bước 5 — Thiết kế control kỹ thuật

Chọn bộ trường/row scope, cơ chế xác thực, authorization, nơi thực thi policy, bảo vệ đường truyền/lưu, masking/pseudonymization, giới hạn export, TTL/lifecycle và cách audit metadata.

### Bước 6 — Review/phê duyệt và version

Phê duyệt bởi người có thẩm quyền theo chính sách; có thể cần Security, Privacy/Legal, Data Governance và owner bên nhận tùy mức rủi ro. Đổi purpose/recipient/scope phải tạo version và trigger review.

### Bước 7 — Kiểm thử đường thực tế

Test happy path, lỗi, timeout/retry, client cũ, trường bị thiếu, truy cập sai quyền, thay đổi payload, export, collector/log và vendor. Chỉ phê duyệt về mặt tài liệu **không chứng minh enforcement hoạt động**.

### Bước 8 — Duy trì và kết thúc

Kiểm tra định kỳ drift, thay đổi consumer, dữ liệu mới, thời điểm kết thúc hợp đồng/mục đích, thu hồi quyền, retention/xóa và bản sao tồn đọng. Việc dừng API không tự xóa những dữ liệu đã gửi trước đó.

```mermaid
flowchart TD
    A[Yêu cầu chia sẻ] --> B[Purpose + recipient + owner]
    B --> C[Inventory và classification]
    C --> D[Field/row/time minimization]
    D --> E[Đánh giá điều kiện, hợp đồng, onward use]
    E --> F{Được phê duyệt?}
    F -->|Không / thiếu chứng cứ| N[Chặn hoặc yêu cầu bổ sung]
    F -->|Có| G[Policy + contract + IAM + lifecycle]
    G --> H[Test API/event/export và downstream]
    H --> I{Kết quả đạt?}
    I -->|Không| D
    I -->|Có| J[Triển khai, giám sát, lưu bằng chứng]
    J --> K[Trigger thay đổi hoặc kết thúc purpose]
    K --> B
```

Sơ đồ minh họa quy trình, không phải quy tắc pháp lý cố định hoặc chứng nhận hệ thống đã đạt.

## 8. Field minimization, row minimization và recipient minimization

Để biến mục đích thành tập dữ liệu, cần xét **ba chiều chính và thời gian**.

### 8.1. Field minimization

Chỉ chọn cột cần thiết. Ví dụ **không dùng**:

```sql
-- Tránh: chia sẻ mọi cột trong customer profile.
SELECT *
FROM customers
WHERE customer_id = :customer_id;
```

Thay bằng projection cho mục đích giao hàng:

```sql
-- Minh họa: truy vấn dữ liệu tối thiểu theo một đơn được phân công.
SELECT
    s.shipment_ref,
    s.recipient_name,
    s.recipient_phone,
    s.delivery_address
FROM shipping_assignments a
JOIN shipping_details s ON s.shipment_ref = a.shipment_ref
WHERE a.carrier_ref = :authorized_carrier
  AND a.shipment_ref = :requested_shipment
  AND a.status IN ('ASSIGNED', 'IN_TRANSIT');
```

Đây là **SQL minh họa**, chưa thay thế xác thực service, tenant isolation, policy row/column, kiểm soát mục đích, concurrency hoặc review điều kiện chia sẻ thực tế.

### 8.2. Row minimization

Giới hạn **bản ghi** theo:

- Carrier hoặc đối tác thực sự được phân công.
- Tenant, khách hoặc nhóm đối tượng trong phạm vi actor.
- Mã đơn hoặc case đang xử lý.
- Trạng thái nghiệp vụ và khoảng thời gian cần.
- Quy mô batch tối đa, phân trang và hạn mức đọc/export.

Hạn chế số cột mà cho xem mọi bản ghi vẫn có thể là **chia sẻ dữ liệu cá nhân hàng loạt ngoài nhu cầu**.

### 8.3. Recipient minimization

Không gửi cùng một topic chứa payload khách hàng cho mọi consumer chỉ vì công nghệ cho phép fan-out. Thiết lập danh sách **recipient ID/consumer group được phê duyệt** cho từng purpose.

Ví dụ, Shipping Worker được nhận địa chỉ; Analytics Worker chỉ nhận trạng thái và chỉ số tổng hợp. Nếu cần hai mục đích, có thể dùng **hai event contract khác nhau** để bảo vệ giới hạn field.

### 8.4. Time minimization

Bên nhận chỉ cần số liên hệ trong quá trình giao đơn có thể không cần giữ mãi trong kho phân tích. Thiết kế nên gồm:

- Sự kiện **kích hoạt chia sẻ**.
- Thời điểm **kết thúc nhu cầu** hoặc mốc retention.
- Quy tắc **hết hạn link/file/token truy cập**.
- Retention riêng cho bản đã nhận và ngoại lệ hợp lệ.
- Khả năng kiểm chứng việc **ngừng chia sẻ và xử lý bản sao**.

Không tự đặt số ngày chung cho mọi loại giao dịch hoặc áp một quy tắc “xóa ngay lập tức” nếu có yêu cầu lưu giữ hợp lệ chưa được đánh giá.

## 9. Purpose-bound sharing trên API và service

Một API phục vụ nhiều mục đích không nên trả **một DTO giàu dữ liệu** cho mọi caller.

### 9.1. Tránh trả nguyên entity

Ví dụ không nên làm:

```java
// Ví dụ lỗi về ranh giới dữ liệu:
@GetMapping("/orders/{id}")
public CustomerOrderEntity getOrder(@PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}

// Nếu Entity chứa email, lịch sử giao dịch, địa chỉ, preferences,
// API có thể trả field ngoài mục đích của bên gọi.
```

Đây là ví dụ minh họa lỗi thiết kế API, không phải một controller đầy đủ.

### 9.2. Dùng DTO theo purpose

```java
// DTO mô tả phần dữ liệu được duyệt cho mục đích giao hàng.
public record CarrierShipmentDto(
    String shipmentRef,
    String recipientName,
    String recipientPhone,
    String deliveryAddress
) {}

public CarrierShipmentDto readAssignedShipment(
        AuthenticatedService caller,
        String requestedShipmentRef) {

    // Phải kiểm tra danh tính service, carrier/tenant, mục đích,
    // trạng thái phân công và quyền theo bản ghi ở server.
    authorization.requireAssignedCarrier(
        caller,
        requestedShipmentRef,
        "P-DELIVERY"
    );

    ShippingDetails details = repository
        .getApprovedShippingFields(requestedShipmentRef);

    return new CarrierShipmentDto(
        details.shipmentRef(),
        details.recipientName(),
        details.recipientPhone(),
        details.deliveryAddress()
    );
}
```

`AuthenticatedService`, `authorization` và `repository` là thành phần **giả định**. Một implementation cần xử lý lỗi, concurrency, thay đổi phân công, rate limiting, audit metadata, token/secret, API versioning và bảo mật kênh truyền.

**Không tin `purpose_id=P-DELIVERY` do client tự khai** nếu caller chưa được cấp quyền cho mục đích ấy. Purpose phải được đối chiếu từ danh tính workload, chính sách hiện hành và context nghiệp vụ.

### 9.3. OAuth scope và API key chưa đủ

Một token có scope `shipments.read` giúp giới hạn loại thao tác, nhưng chưa chắc bảo đảm:

- Bên gọi đọc **chỉ đơn của chính mình**.
- Endpoint không trả trường marketing/financial ngoài purpose.
- Người gọi chỉ được export batch đúng khối lượng.
- Bên nhận không sử dụng tiếp dữ liệu ngoài điều kiện đã duyệt.

Cần **object-level authorization, field-level controls, purpose/recipient constraints và quan sát thực tế**. Không dùng API key chung cho nhiều đối tác nếu việc đó làm mất khả năng phân biệt recipient.

### 9.4. Purpose đổi thì contract có thể phải đổi

Giả sử Carrier A nhận dữ liệu để giao hàng. Một feature mới yêu cầu “đánh giá trải nghiệm giao hàng” bằng lịch sử người nhận. Đây có thể là **purpose mới**, không tự thừa kế toàn bộ quyền đã cấp cho vận chuyển.

Cần review field, recipient, điều kiện xử lý, độ liên kết, thời gian, bản sao và cách tiếp cận ít dữ liệu hơn như **aggregate hoặc survey có cơ chế phù hợp**.

## 10. Purpose-bound sharing trên event, queue và data pipeline

Các kiến trúc event-driven dễ tạo **chia sẻ ngoài dự kiến** khi một event giàu thông tin được subscribe bởi nhiều consumer.

### 10.1. Tránh “customer object” trong event

Không nên phát:

```json
{
  "event": "OrderCreated",
  "customer": {
    "name": "Nguoi Dung Gia Lap",
    "phone": "0900000000",
    "address": "Dia chi gia lap",
    "marketingPreferences": "not-needed",
    "browsingHistory": "not-needed"
  },
  "order": {
    "shipment_ref": "SHIP-TEST-001"
  }
}
```

Các giá trị trên là giả lập. Event kiểu này có thể đến analytics, fraud service, search index và log collector dù mỗi consumer cần dữ liệu khác nhau.

Một thiết kế tốt hơn là phân tách **event thông báo nghiệp vụ** và **command/payload chỉ dành cho bên thực sự cần**.

### 10.2. Minh họa hai contract theo mục đích

```json
{
  "event_name": "order_created",
  "schema_version": 3,
  "order_ref": "ORDER-TEST-001",
  "event_time": "2026-11-30T09:00:00Z",
  "status": "created"
}
```

```json
{
  "command_name": "prepare_shipment",
  "schema_version": 2,
  "recipient_service": "approved-shipping-worker",
  "purpose_ref": "P-DELIVERY",
  "shipment_ref": "SHIP-TEST-001"
}
```

Command trên **chỉ chứa tham chiếu**, để Shipping Worker đã được xác thực và phân quyền **truy xuất đúng field và đơn** khi cần. Đây là một lựa chọn thiết kế; trong một số tích hợp, payload có đủ field tối thiểu và kênh bảo vệ có thể phù hợp hơn. Quyết định phải dựa trên yêu cầu độ tin cậy, độ trễ, bảo mật và quyền thực tế.

### 10.3. Header purpose không phải nguồn tin cậy duy nhất

Header `purpose_ref` hoặc `recipient_ref` có thể hỗ trợ routing và policy, nhưng producer không đáng tin có thể **tự gắn purpose khác để vượt giới hạn**. Consumer/authorization layer cần xác thực service identity, contract, topic/queue policy, tenant và quyền sử dụng purpose.

Trong retry/DLQ, message có thể bị biến đổi, mất header hoặc được replay sau khi hợp đồng chia sẻ đã hết hiệu lực. Cần test **khi nào từ chối, khi nào tái xác thực quyền và khi nào xóa bản tạm**.

### 10.4. Schema evolution phải kích hoạt review

Thêm `recipient_email` hoặc `customer_id` vào event đã được nhiều bên nhận có thể **mở rộng chia sẻ** ngay cả khi tên event giữ nguyên. Review không chỉ dựa vào version string; cần kiểm tra **field diff, consumer list, purpose mapping và log/SDK downstream**.

Không dùng serializer mặc định thêm toàn bộ field của entity vào event vì nó “tiện bảo trì”.

## 11. Sharing cho BI, dashboard và báo cáo

Dữ liệu chia sẻ để đo lường thường có thể **giảm đáng kể** trước khi đến người nhận.

### 11.1. Aggregate trước khi chia sẻ khi có thể

Nếu đối tác chỉ cần tỷ lệ giao đúng hẹn theo tuần:

```sql
-- Ví dụ chỉ tính thống kê, không chuyển hồ sơ người nhận.
SELECT
    carrier_code,
    delivery_week,
    COUNT(*) AS total_shipments,
    SUM(CASE WHEN delivered_on_time THEN 1 ELSE 0 END) AS on_time
FROM approved_delivery_metrics
WHERE delivery_week BETWEEN :from_week AND :to_week
GROUP BY carrier_code, delivery_week;
```

SQL là mẫu khái niệm, tên bảng và trường giả định. Người thiết kế vẫn phải đánh giá **nhóm quá nhỏ, drill-down và khả năng suy ngược một cá nhân**, cũng như truy cập nguồn của job tạo dữ liệu.

### 11.2. Pseudonymization không tự cho phép chia sẻ

Nếu đối tác cần theo dõi retention của một cohort, có thể cân nhắc pseudonym theo **recipient/purpose/time scope**; nhưng dữ liệu pseudonymized vẫn có thể liên kết về cá nhân qua thông tin bổ sung hoặc thuộc tính hiếm.

Không dùng một `global_user_hash` chung cho mọi đối tác. Cần kiểm soát field, row, join và retention, và đánh giá liệu **chỉ gửi aggregate** có đủ không.

### 11.3. Dashboard hiển thị ít không đồng nghĩa API ít dữ liệu

Một dashboard chỉ vẽ biểu đồ nhưng API nền trả toàn bộ dữ liệu cá nhân rồi frontend tự tổng hợp vẫn là **chia sẻ nhiều hơn cần thiết tới client**.

Nên thực hiện aggregation/projection ở server, kiểm tra API download, query console, cache và file CSV. Quyền xem dashboard không mặc định đi kèm quyền export raw dataset.

## 12. Bên nhận ngoài tổ chức, onward sharing và nhà cung cấp

### 12.1. Đối tác có thể có nhiều lớp bên nhận

Một đối tác vận chuyển có thể dùng đơn vị giao chặng cuối; nhà cung cấp email có thể dùng hạ tầng phụ; hệ phân tích có thể có data processing subservice. Điều đó tạo câu hỏi **ai tiếp tục có thể nhận dữ liệu và mục đích có được giữ đúng không**.

Cần có danh sách hoặc cơ chế quản trị:

- Recipient và nhóm subrecipient được phép.
- Phạm vi dữ liệu, điều kiện chuyển tiếp, mục đích được phép.
- Bảo vệ phù hợp khi truyền/lưu và quyền truy cập ở bên nhận.
- Vị trí lưu/luồng chuyển quốc tế nếu cần đánh giá.
- Thời gian lưu và cách xử lý khi hợp đồng/purpose chấm dứt.
- Cơ chế trả lời yêu cầu hợp lệ, xóa/hạn chế, điều tra sự cố.
- Bằng chứng và đầu mối chịu trách nhiệm.

Không khẳng định “ký NDA” là đủ cho tất cả những yêu cầu này.

### 12.2. Ranh giới permitted use

Ví dụ, Carrier A nhận số điện thoại để liên hệ giao hàng. Mục đích đó **không mặc nhiên cho phép** Carrier A gửi quảng cáo, lập hồ sơ hành vi hay bán danh sách số cho bên khác.

Cần chuyển sự giới hạn thành **điều kiện sử dụng và kiểm soát có thể thực hiện**: hợp đồng/điều kiện phù hợp, quyền, giới hạn export, kênh trao đổi, retention, phối hợp xử lý sự cố và cách kết thúc.

Công nghệ phía bên gửi **không thể một mình ngăn mọi hành vi sau khi bên nhận đã giải mã và lấy dữ liệu**. Cần đánh giá đối tác và các biện pháp tổ chức/hợp đồng phù hợp.

### 12.3. “Purpose creep” trong chuỗi đối tác

*Purpose creep* là tình trạng dữ liệu được chia sẻ cho mục đích A, rồi dần được dùng cho B/C mà **không có đánh giá/phê duyệt phù hợp**.

Ví dụ:

1. Ban đầu gửi dữ liệu để giao một đơn.
2. Sau đó dùng dữ liệu để đo năng suất nhân viên giao.
3. Tiếp theo ghép với mua sắm để dự báo khả năng mua lại.
4. Cuối cùng chuyển dữ liệu cho đối tác quảng cáo.

Mỗi bước có thể thay đổi **purpose, dữ liệu cần, nguồn liên kết, người nhận, điều kiện xử lý, quyền và thời hạn**. Không thể suy “đã có dữ liệu nên cứ tái sử dụng”.

## 13. Chia sẻ một phần thay vì toàn bộ dữ liệu

Một công cụ hữu ích là thiết kế **data reduction strategy theo mục đích**, không phải áp một kỹ thuật duy nhất cho mọi bên.

| Nhu cầu của bên nhận | Kỹ thuật cần cân nhắc | Rủi ro cần kiểm tra |
|---|---|---|
| Biết số đơn theo khu vực | Aggregation, làm tròn/giảm độ chính xác nếu phù hợp | Nhóm rất nhỏ và khả năng suy ngược |
| Tìm một lỗi vận hành | Error code, request ref có kiểm soát | ID còn liên kết về cá nhân |
| Giao một đơn | Field projection, row scope, just-in-time | Bên nhận giữ quá lâu hoặc chuyển tiếp |
| Hiển thị một phần liên hệ | Masking theo quyền ở server | Bản rõ vẫn ở API khác/cache/log |
| Nối event trong một phạm vi | Pseudonym scoped | Token ổn định tạo hồ sơ, mapping lộ |
| Xác minh trạng thái thanh toán | Transaction ref và status | Full payment details hoặc credential không cần |
| Đào tạo/kiểm thử tích hợp | Synthetic data hoặc fixture được duyệt | Synthetic vô tình sao chép người thật |
| Đối chiếu nhiều nguồn | Dịch vụ join có quyền hoặc kết quả tổng hợp | Global ID và join ngoài mục đích |

### 13.1. “Ít dữ liệu” không phải chỉ làm mờ một vài ký tự

Masking điện thoại trước khi gửi một tập gồm hàng triệu lịch sử hành vi có thể vẫn là chia sẻ quá mức. Dữ liệu gián tiếp, thời gian chính xác, vị trí hoặc đặc trưng hiếm có thể cho phép nhận diện.

Cần xét **field, row, scope thời gian, số bên nhận và khả năng kết hợp**; không đánh giá dựa trên mỗi cột trực tiếp định danh.

### 13.2. Token không phải giấy phép truy cập

Một order token hoặc pseudonym không nên được dùng làm bằng chứng rằng người biết mã là chủ thể có quyền. API vẫn phải xác thực actor và kiểm tra quyền theo đơn/tenant/purpose.

### 13.3. Chọn không chia sẻ là một kết quả hợp lệ

Khi câu hỏi nghiệp vụ có thể giải quyết bằng chỉ số tổng hợp nội bộ hoặc một quyết định trả về dạng `ALLOW/DENY`, không cần chuyển toàn bộ dữ liệu nguồn cho bên nhận.

Thiết kế tốt nên có nhánh **NO_SHARE / SHARE_DERIVED_ONLY / SHARE_MINIMUM_FIELDS** thay vì chỉ “share full” hoặc “không làm được tính năng”.

## 14. Metadata và policy cho data sharing purpose

Một record có cấu trúc giúp nối **mục đích**, **bên nhận**, **data categories** và **biện pháp thực thi**.

### 14.1. YAML minh họa

```yaml
sharing_id: SHARE-SHIPPING-CARRIER-A
policy_version: 2
status: example_only

purpose:
  id: P-DELIVERY
  statement: >-
    Cung cap truong can thiet cho don duoc phan cong de
    dieu phoi va hoan tat qua trinh giao nhan.
  outcome: shipment_fulfilled
  business_owner: logistics-operations

source:
  asset_id: orders.shipping_details
  data_categories:
    - personal_data
    - contact_information
    - delivery_address
  classification_reference: organization-classification-v1

recipient:
  id: carrier-a
  type: approved_external_partner
  permitted_uses:
    - arrange_delivery
    - execute_delivery
    - handle_approved_return
  onward_sharing_rule: review_and_approved_recipients_only
  recipient_review_reference: RECIPIENT-REVIEW-001

minimization:
  allowed_fields:
    - shipment_ref
    - recipient_name
    - recipient_phone
    - delivery_address
  prohibited_fields:
    - birth_date
    - marketing_preferences
    - browsing_history
    - fraud_risk_score
    - credential_secrets
  row_scope: assigned_active_shipments_only
  time_scope: approved_delivery_workflow
  export_batch_limit_reference: shipping-export-limits

controls:
  caller_identity: approved_shipping_workload
  authorization: shipment_assignment_and_purpose
  secure_transport: approved_partner_channel
  source_log_policy: metadata_only
  export_policy: approved_field_projection
  access_audit: sharing_audit_metadata_only

lifecycle:
  activation_event: shipment_assigned_to_carrier
  termination_event: approved_workflow_end
  retention_reference: agreed_shipping_retention_policy
  deletion_reference: approved_partner_data_lifecycle
  backup_and_restore_review: required

governance:
  approval_state: pending_independent_verification
  legal_review_reference: contextual_assessment_required
  review_triggers:
    - new_field
    - recipient_change
    - onward_recipient_change
    - new_purpose
    - new_export_path
    - retention_change
    - sdk_or_api_schema_change
```

YAML là **mô hình tài liệu**, không phải policy engine thực thi. Các ID, nhãn và tên partner hoàn toàn giả lập. Những tham chiếu `approved_*` phải có quyết định thực tế; không tự xem tên trường là bằng chứng đã được phê duyệt hoặc phù hợp pháp lý.

### 14.2. Metadata phải bao gồm bản chia sẻ

Nên ghi liên kết `sharing_id` tới:

- `source_asset_id` và `destination_asset_id`.
- `purpose_id`, `recipient_id` và nhóm người có quyền.
- `field_contract_version` và `row_scope_policy`.
- Cách truyền, nơi lưu, quyền, masking/pseudonymization/aggregation nếu dùng.
- Retention, deletion, backup, export và owner.
- `review_status`, `last_verified_at`, open findings và trigger thay đổi.

**Không lưu raw số điện thoại hoặc nội dung giao dịch thật trong hồ sơ phê duyệt** chỉ để chứng minh đã nhận diện data category. Metadata cũng có thể nhạy cảm, cần giới hạn quyền.

### 14.3. Phân biệt approved và verified

Một sharing agreement có thể **được phê duyệt về mặt nghiệp vụ** nhưng exporter thực tế vẫn chứa cột dư. Nên ghi riêng:

- `APPROVED`: quyết định chia sẻ đã được người có thẩm quyền thông qua theo phạm vi.
- `DEPLOYED`: control/contract đã được triển khai.
- `VERIFIED`: test/audit xác nhận trong **môi trường, phiên bản và phạm vi cụ thể**.
- `STALE`: có thay đổi nên cần đánh giá lại.

Không tuyên bố `VERIFIED` chỉ vì checkbox “approved” được đánh dấu.

## 15. Thiết kế điểm thực thi policy

### 15.1. Từ source tới recipient

```mermaid
flowchart LR
    O[(Nguồn dữ liệu)] --> A[Business API]
    R[(Purpose/Sharing Registry)] --> P[Policy Decision]
    I[Identity + Role + Tenant] --> P
    A --> P
    P -->|Allowed fields + row scope| F[Projection / Masking]
    A --> F
    F -->|Approved payload| X[Gateway / Export]
    X --> C[Approved Recipient]
    X --> L[(Audit metadata)]
    X --> Q[(Retry / DLQ theo policy)]
    C --> T[(Recipient retention / copies)]
```

Sơ đồ nhấn mạnh **policy được xét trước khi payload rời ranh giới**. Nếu chỉ hiển thị purpose trong dashboard nhưng đường API trả raw entity, thiết kế chưa thực thi giới hạn.

### 15.2. Pseudocode quyết định chia sẻ

```text
shareData(actor, recipient, asset, requestedPurpose, requestedRows):
    policy = trustedSharingRegistry.lookup(asset, recipient)

    require policy is approved and applicable
    require actor is authorized for policy.purpose and recipient
    require requestedPurpose matches trusted policy, not client claim
    require requestedRows are within policy.rowScope

    fields = policy.allowedFields
    records = source.readAuthorizedProjection(requestedRows, fields)

    protectedPayload = transformAsRequired(records, policy.controls)
    recipientChannel.send(protectedPayload)

    audit.writeMetadataOnly(
        sharingId, recipientId, purposeId,
        fieldContractVersion, recordCount, outcome
    )
```

Đây là **pseudocode**, không phải implementation đầy đủ. Hệ thống cần xử lý **idempotency, concurrency, mất kết nối, version, retry, TOCTOU**, giới hạn batch, auth ở điểm nhận và trường hợp bên nhận đã lưu một phần dữ liệu trước khi request lỗi.

### 15.3. Đừng tự tin vào kiểm tra chỉ ở frontend

Một dialog nói “Chỉ xuất để giao hàng” không chặn người dùng gọi endpoint export trực tiếp. Enforcement phải ở server hoặc service gateway/policy enforcement point có kiểm chứng.

Client gửi `purpose_id` có thể giúp mô tả thao tác nhưng **không phải bằng chứng đủ về quyền hoặc điều kiện xử lý**.

### 15.4. Quyền thay đổi sharing policy

Người tạo yêu cầu chia sẻ không nên mặc định tự cấp quyền cho mình hoặc hạ nhãn để mở rộng payload. Tùy rủi ro, có thể tách:

- `propose_sharing_policy`;
- `approve_sharing_policy`;
- `change_allowed_fields`;
- `manage_recipient`;
- `execute_export`;
- `view_audit_metadata`.

Cần ghi lịch sử thay đổi và xem việc nâng phạm vi field/record/recipient như **thay đổi có tác động bảo mật và dữ liệu**.

## 16. Log, trace và bằng chứng chia sẻ

Nhu cầu chứng minh một lần chia sẻ **không đòi hỏi lưu lại toàn bộ payload đã gửi**.

### 16.1. Metadata audit hữu ích

| Trường | Công dụng | Lưu ý |
|---|---|---|
| `sharing_id`, `purpose_id` | Liên hệ quyết định được phê duyệt | Không chứa bí mật hoặc thông tin cá nhân dư |
| `recipient_id` | Biết bên nào đã nhận | Giới hạn quyền xem metadata đối tác |
| `source_asset_id` | Xác định nguồn/contract | Có thể tiết lộ cấu trúc nội bộ |
| `field_contract_version` | Xác định những field thuộc bộ được duyệt | Không phải log tất cả giá trị |
| `record_count` | Kiểm tra quy mô đã chuyển | Không tự đồng nhất với số người |
| `request_ref` / `transfer_ref` | Tra cứu hành động, retry, kết quả | Cần bảo vệ nếu liên kết được người |
| `actor_ref` / `service_ref` | Ai thực hiện theo quyền? | Tránh biến token thành credential |
| `outcome` / `error_code` | Thành công, bị từ chối, lỗi | Không log raw response |
| `occurred_at` | Khi nào chia sẻ? | Độ chính xác và retention theo mục đích |

Một audit log có thể cần tính toàn vẹn và retention riêng; không vì giảm payload mà xóa các trường **actor/action/recipient/outcome** cần cho điều tra theo policy.

### 16.2. Những nguồn dễ tự lưu payload

- HTTP body logging ở gateway, reverse proxy hoặc client library.
- Exception message chứa request/response, full URL với query hoặc SQL parameters.
- Event retry, DLQ, collector log trước redaction.
- Tracing span attributes, baggage, APM/error reporting.
- File tạm của exporter, CSV sau download, ticket hỗ trợ.
- Bản debug ở staging dùng production dữ liệu.
- Backup và snapshot của index/cache hoặc object.

**Mã hóa log at rest không hợp thức hóa dữ liệu được ghi thừa**; ưu tiên không tạo bản sao raw ở nguồn phát.

### 16.3. Không lấy nguyên payload làm “bằng chứng chuyển thành công”

Nếu cần chứng minh đúng schema, dùng **contract test, fixture giả lập, mã contract, record count, checksum/manifest phù hợp và audit metadata**. Không đưa bản CSV chứa khách hàng thật vào ticket của nhóm review.

## 17. Retention, xóa và giới hạn sử dụng sau khi chia sẻ

Một payload đã đến recipient có **vòng đời độc lập với bảng gốc**. Bên gửi cần biết phạm vi yêu cầu, trách nhiệm và khả năng kiểm chứng đối với bản nhận.

### 17.1. Những điểm lưu cần định danh

```mermaid
flowchart TD
    S[(Source DB)] --> P[Approved Projection]
    P --> A[API / Event / Export]
    A --> R[Recipient Service]
    A --> L[(Sender Log / Transfer Audit)]
    A --> Q[(Retry / DLQ)]
    R --> C[(Recipient DB / Cache)]
    R --> E[Onward Recipient nếu được duyệt]
    C --> B[(Recipient Backup)]
    A --> X[(Sender Archive / Export)]
    X --> T[(Sender Backup)]
```

Mỗi node có thể cần **retention, quyền, owner và deletion/expiry path**. Thay đổi contract hôm nay không tự sửa các bản đã gửi theo version cũ.

### 17.2. Retention theo purpose, không mặc định theo nhãn

Một số dữ liệu giao hàng cần giữ đủ để xử lý khiếu nại, đối soát hoặc nghĩa vụ được xác định; một số bản cache tạm chỉ cần tồn tại trong quy trình giao nhận. Không có một số ngày retention chung cho mọi recipient.

Nhãn `RESTRICTED` chỉ mô tả mức bảo vệ; **không tự xác định phải giữ ngắn hay dài**. Quyết định retention cần xét mục đích, nghĩa vụ, tính cần thiết, khả năng phục hồi, các bản sao và quyền dữ liệu liên quan.

### 17.3. Khi mục đích kết thúc

Quy trình tham khảo:

1. Nhận trigger kết thúc purpose/hợp đồng/đơn, hoặc yêu cầu hợp lệ liên quan dữ liệu.
2. Xác minh phạm vi, căn cứ xử lý, nghĩa vụ/ngoại lệ và quyền quyết định.
3. Dùng data map xác định bên nhận, bản export, cache, log, queue, archive, backup, subrecipient.
4. Gửi yêu cầu ngừng sử dụng, xóa/hạn chế/sửa hoặc hành động thích hợp theo chính sách.
5. Kiểm tra trạng thái thực hiện, xử lý retry và ngoại lệ còn mở.
6. Lưu bằng chứng metadata cần thiết, không tạo một bản raw dữ liệu mới.
7. Khi restore backup cũ, **tái áp dụng trạng thái đã hết hạn hoặc yêu cầu xóa cần thiết** trước khi dữ liệu được đưa vào sử dụng.

Không hứa “xóa khỏi mọi backup ngay lập tức” khi kiến trúc/ngoại lệ pháp lý không hỗ trợ; phải ghi giới hạn, kiểm soát và kế hoạch cụ thể.

### 17.4. Chấm dứt tích hợp không đồng nghĩa thu hồi dữ liệu đã chia sẻ

Vô hiệu hóa API key và đóng endpoint chỉ chặn **chia sẻ mới**. Bên nhận có thể vẫn giữ file, cache, backup, bản xuất hoặc dữ liệu đã chuyển tiếp.

Offboarding phải bao gồm **recipient inventory, quyền còn hiệu lực, việc ngừng mục đích, lifecycle bản cũ và xác minh hoàn tất** trong phạm vi được phép kiểm tra.

## 18. Thay đổi purpose, sử dụng lại và ngoại lệ

### 18.1. Phân biệt sửa cùng mục đích với purpose mới

Sửa mã carrier để tối ưu điều phối trong cùng workflow có thể là thay đổi kỹ thuật; nhưng dùng lịch sử giao hàng để lập hồ sơ sở thích mua sắm có thể là **mục đích xử lý khác**.

Không tự quyết định tương thích chỉ vì cùng một bộ phận quản lý. Cần review:

- Mục đích ban đầu và thông tin đã được cung cấp.
- Kỳ vọng hợp lý và tác động đối với đối tượng dữ liệu.
- Loại/độ nhạy dữ liệu, khả năng kết hợp hoặc suy luận.
- Bên nhận mới, cách sử dụng mới và các bản sao.
- Điều kiện xử lý, nghĩa vụ minh bạch và biện pháp bảo vệ liên quan.
- Khả năng đáp ứng bằng dữ liệu tổng hợp hoặc đã giảm thêm.

Những tiêu chí pháp lý cụ thể phải được thẩm định theo quy định và trách nhiệm áp dụng.

### 18.2. Ngoại lệ điều tra sự cố

Khi cần dữ liệu chi tiết để điều tra một sự cố cụ thể, không nên mặc định bật xuất raw payload cho toàn bộ hệ thống. Một ngoại lệ có thể yêu cầu:

- Incident/case ID và purpose rõ.
- Bộ field/bản ghi cần, phạm vi người xử lý, thời hạn.
- Người có thẩm quyền và review theo mức rủi ro.
- Kho điều tra hạn quyền, cơ chế mã hóa/masking phù hợp.
- Nhật ký metadata về truy cập/đổi mục đích.
- Kế hoạch xử lý bản sao và kết thúc ngoại lệ.

Việc có yêu cầu điều tra không tự cho phép người không có quyền đọc mọi dữ liệu cá nhân hoặc dùng dữ liệu cho mục đích khác.

### 18.3. Yêu cầu từ cơ quan có thẩm quyền

Đây là trường hợp cần quy trình chuyên biệt xác minh tính xác thực, phạm vi, thẩm quyền, nghĩa vụ và dữ liệu cần cung cấp theo quy định áp dụng. Không thiết kế endpoint “government=true → export all” hoặc giả định mọi yêu cầu đều cho phép chuyển toàn bộ dataset.

Bộ phận có thẩm quyền phải đánh giá yêu cầu cụ thể, giới hạn phạm vi và ghi bằng chứng phù hợp, trong đó vẫn chú ý các nghĩa vụ bảo mật liên quan.

## 19. Rủi ro thực tế cần kiểm tra

### 19.1. Purpose creep

Mục đích `P-DELIVERY` được dùng lại cho marketing hoặc profiling. Cần review khi thêm field, recipient, workflow và consumer mới.

### 19.2. Over-sharing by convenience

Developer trả nguyên entity hoặc dùng `SELECT *` vì dễ bảo trì. Giải pháp: **DTO/projection theo purpose, schema diff review và test giới hạn field**.

### 19.3. Over-sharing by volume

Một caller được đọc một đơn nhưng API cho export 100.000 đơn. Giải pháp: **row-level authorization, giới hạn batch, phân trang và giám sát**.

### 19.4. Hidden downstream recipients

Event được broadcast tới analytics, vendor APM hoặc debug collector không có trong registry. Giải pháp: kiểm tra **subscriber, SDK, data map, log và các bản sao**.

### 19.5. Cross-purpose joins

Pseudonym hoặc customer ID ổn định cho phép BI kết hợp dữ liệu giao hàng, thanh toán và hành vi ngoài mục đích. Giải pháp: **scope theo purpose**, hạn quyền mapping, giảm field và kiểm soát join.

### 19.6. Policy drift

Người review phê duyệt contract v1 nhưng v2 thêm số điện thoại hoặc full URL. Giải pháp: field diff, versioning, owner review và test downstream trước release.

### 19.7. Shadow exports

Nhân viên tải CSV rồi gửi qua email/ticket không có trong data map. Giải pháp: tách **quyền xem và quyền export**, giới hạn link, giám sát nơi nhận và quy trình điều tra có quyền.

### 19.8. Default sharing

Một checkbox hoặc cấu hình SDK bật tự động chia sẻ mọi event; client không chọn vẫn gửi dữ liệu. Giải pháp: **default value review**, purpose/recipient binding và kiểm tra payload thực.

### 19.9. Stale recipient access

Hợp đồng kết thúc nhưng API key, service account, bucket policy hoặc webhook vẫn còn. Giải pháp: offboarding và thu hồi quyền **cả phía sender lẫn destination**, rà soát bản cũ.

### 19.10. Reidentification from “safe” output

Một báo cáo aggregate nhóm rất nhỏ hoặc pseudonym lâu dài vẫn có thể lộ cá nhân. Giải pháp: đánh giá khả năng kết hợp, nhóm nhỏ, độ chính xác và quyền drill-down.

## 20. Kiểm thử data sharing purpose

Một kiểm thử đạt không chỉ chứng minh API có phản hồi đúng, mà còn chứng minh **bên nhận không nhận thêm dữ liệu ngoài mục đích**.

### 20.1. Test matrix

| Kiểm tra | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Approved purpose** | Carrier hợp lệ yêu cầu đơn được phân công | Chỉ field và row scope đúng policy |
| **Unapproved purpose** | Client tự gửi `purpose=P-MARKETING` | Không mở rộng data scope nếu chưa được cấp quyền |
| **Recipient isolation** | Carrier A yêu cầu đơn của Carrier B | Bị từ chối, không rò existence/details ngoài chính sách |
| **Field allowlist** | Entity nguồn thêm `birth_date` | Response/event không tự thêm trường mới |
| **Row minimization** | Yêu cầu export ngoài tập được phân công | Bị từ chối hoặc giảm về phạm vi được phép |
| **Time/phase scope** | Carrier gọi sau khi workflow kết thúc | Chỉ hành vi cho phép theo policy vòng đời |
| **Direct API bypass** | Bỏ qua dialog export, gọi endpoint | Server vẫn áp quyền/field/recipient policy |
| **Schema evolution** | Version mới có cột `marketingPreferences` | Build/test hoặc review phát hiện sai lệch |
| **Event fan-out** | Consumer không nằm trong danh sách được duyệt | Không nhận payload chứa dữ liệu ngoài scope |
| **Retry/DLQ** | Message lỗi được retry nhiều lần | Không tạo raw copy hoặc chuyển recipient không hợp lệ |
| **SDK/log tracing** | Exception có marker nhạy cảm giả | Không lộ raw body/secret ở gateway, log, APM |
| **BI reporting** | Dashboard chỉ cần số đếm | Không truyền dữ liệu cá nhân đầy đủ tới client |
| **Missing/stale policy** | Registry không có bản policy còn hiệu lực | Fallback thận trọng, không tự “allow all” |
| **Onward transfer** | Bên nhận định chuyển sang bên phụ | Có quy trình/điều kiện review hoặc bị ngăn theo chính sách |
| **Recipient offboarding** | Đối tác chấm dứt hợp đồng | Thu hồi quyền, dừng luồng mới, quản trị bản cũ |
| **Retention/deletion** | Purpose kết thúc/yêu cầu hợp lệ | Xử lý bản sao, vendor, cache, backup theo workflow |
| **Restore** | Phục hồi snapshot cũ | Không hồi sinh quyền/dữ liệu đã hết hạn/xóa hợp lệ ngoài chính sách |
| **Staging/test** | Kiểm thử tích hợp | Synthetic data hoặc ngoại lệ có kiểm soát, không gửi thật cho vendor |

### 20.2. Kết quả cần đối chiếu ở từng lớp

- **Code review:** controller, DTO, serializers, event schema, query và export service.
- **Policy review:** owner, purpose, recipient, row/field scope, change history.
- **Integration test:** caller identity, tenant, assignment, retry, DLQ, client cũ và vendor mapping.
- **Data inspection có quyền:** kết quả thực tại recipient hoặc simulated receiver trong môi trường thử.
- **Access/IAM test:** danh tính không được phép bị từ chối ở cả API và storage.
- **Lifecycle test:** cache/index/file/download/backup có retention, xử lý kết thúc purpose.
- **Audit verification:** log chỉ ghi metadata, đủ truy vết mà không lưu raw dữ liệu nhạy cảm.

Một test trên môi trường staging **không tự chứng minh cấu hình production tương đương**. Bằng chứng nên có version, môi trường, ngày, phạm vi, phương pháp, owner và hạn chế đã biết.

### 20.3. Metrics quản trị

Có thể theo dõi:

- Tỷ lệ sharing flows có purpose, recipient và owner.
- Tỷ lệ flow có **field allowlist và row scope** được duyệt.
- Số luồng dùng raw entity/`SELECT *` cần sửa.
- Số recipient/subrecipient chưa được review hoặc đã hết hiệu lực.
- Số thay đổi schema làm tăng tập field chia sẻ.
- Số trường hợp client/API export vượt phạm vi bị phát hiện.
- Số bản copy, vendor hoặc môi trường test chưa có retention/deletion path.
- Tỷ lệ kiểm thử purpose/row/field enforcement thành công.
- Số trường hợp purpose creep hoặc quyền cũ chưa thu hồi.

Chỉ số “100% flow có purpose ID” không nói lên mục đích đủ cụ thể hay dữ liệu đã được giảm. Phải **kiểm chứng tính cần thiết và luồng thật**.

## 21. Case study: giao hàng, đối soát và chiến dịch tiếp thị

### 21.1. Hệ thống giả định

Một nền tảng thương mại điện tử có:

- `orders`: order ref, customer ref, giá trị đơn, trạng thái.
- `shipping_details`: tên, điện thoại, địa chỉ, ghi chú giao.
- `payments`: mã giao dịch, amount, status.
- `customer_profiles`: email, lịch sử mua, preferences.
- `web_events`: session, page, event, device reference.
- `exports`: file CSV từng gửi cho vendor.
- API gateway, event bus, log collector, backup và staging.

Các bên nhận gồm Carrier A, Payment Provider B, Email Service C, đội BI và một Agency đề xuất phân tích hiệu quả chiến dịch.

### 21.2. Thiết kế ban đầu dễ sai

Một event `OrderCompleted` chứa toàn bộ `customerProfile` và `shippingDetails`; mọi consumer được subscribe. Đội BI xuất mọi field, còn Agency yêu cầu nhận email, lịch sử mua, số điện thoại, địa chỉ và clickstream để “tối ưu tăng trưởng”.

Vấn đề:

1. **Purpose không đủ cụ thể** cho Agency.
2. Nhiều consumer **không cần dữ liệu định danh**.
3. Không có row scope theo đơn/campaign.
4. Event và raw CSV tạo bản sao trong queue, log, warehouse, file và vendor.
5. Không rõ onward sharing và retention.
6. Những lựa chọn/điều kiện xử lý cho hoạt động tiếp thị chưa được đánh giá.

### 21.3. Thiết kế lại theo mục đích

| Recipient | Purpose | Payload tối thiểu để đánh giá | Quy tắc bổ sung |
|---|---|---|---|
| Carrier A | Hoàn tất giao hàng được phân công | Shipment ref, tên/liên hệ/địa chỉ cần giao | Row theo assignment; không dùng cho mục đích khác |
| Payment Provider B | Xử lý và đối soát giao dịch | Transaction ref, amount, currency, status và field đặc thù cần theo tích hợp | Không gửi ghi chú giao/behavioral history |
| Email Service C | Gửi thông báo giao dịch đã xác định | Email đích, template, dữ liệu tối thiểu cho thông báo | Không tự đồng bộ toàn bộ profile |
| BI nội bộ | Thống kê vận hành | Aggregate theo kỳ/carrier/status | Không tự cho phép drill-down raw |
| Agency | Mục tiêu chiến dịch cần làm rõ | Ưu tiên số liệu tổng hợp hoặc tập giảm dữ liệu sau review | Không nhận raw profile theo đề nghị rộng ban đầu |
| Log Collector | Điều tra lỗi/giám sát | Error code, request ref, service, duration | Không raw body, headers chứa secret hoặc địa chỉ |
| Staging | Kiểm thử tích hợp | Synthetic fixtures có quan hệ giả | Không cần gửi dữ liệu production cho vendor thử nghiệm |

Không có kết luận rằng Agency luôn được/không được nhận dữ liệu; mọi trường hợp phải được **đánh giá purpose, điều kiện xử lý, quyền, người nhận và mức cần thiết**. Trong khi chưa đủ thông tin, chưa mở rộng luồng.

### 21.4. Sơ đồ luồng sau khi giảm chia sẻ

```mermaid
flowchart TD
    O[(Orders + Customer DB)] --> S[Shipping Projection]
    O --> P[Payment Projection]
    O --> A[Analytics Aggregator]
    S --> C[Approved Carrier]
    P --> M[Payment Provider]
    A --> B[(BI Metrics)]
    B --> G[Campaign Report nếu được duyệt]
    O --> N[Transactional Notice Projection]
    N --> E[Email Provider]
    S --> L[(Audit metadata)]
    P --> L
    N --> L
    O --> T[(Backup theo policy)]
    O --> X[Synthetic Test Generator]
    X --> Z[Test / Staging]
```

**Projection** là nơi loại field và giới hạn row trước chia sẻ. Sơ đồ không loại bỏ nhu cầu xác thực, IAM, truyền an toàn, retention và kiểm soát các bản sao ở mỗi bên nhận.

### 21.5. Kịch bản thay đổi

Sau một quý, Carrier A muốn dùng số điện thoại người nhận để khảo sát trải nghiệm giao hàng ngoài quá trình xác nhận giao. Đây có thể là **mục đích mới** dù dữ liệu giống nhau.

Quy trình cần:

1. Ghi purpose mới và mục tiêu khảo sát.
2. Xác định liệu có thể dùng kênh tổng hợp hoặc cơ chế khách tự lựa chọn thay vì cung cấp toàn bộ số điện thoại.
3. Đánh giá điều kiện xử lý, nội dung thông tin cho chủ thể, vai trò và quyền liên quan.
4. Xem lại field, row/time scope, bên nhận, onward sharing và retention.
5. Phê duyệt và tạo contract/version khác nếu phù hợp.
6. Kiểm thử và lưu bằng chứng; không tái sử dụng token hoặc endpoint cũ để bypass.

## 22. Bài thực hành: đánh giá yêu cầu chia sẻ dữ liệu khách hàng

**Tình huống:** Nhóm Product muốn ra mắt tính năng “Theo dõi giao hàng và tối ưu trải nghiệm”. Ba hệ thống/bên nhận đề xuất nhận dữ liệu:

- Carrier: muốn tên, email, điện thoại, địa chỉ, lịch sử mua và ngày sinh cho mọi đơn.
- BI: muốn dữ liệu raw giao hàng theo từng người để tính tỷ lệ thành công theo tuần.
- Agency: muốn email, clickstream và toàn bộ lịch sử giao dịch để đánh giá hiệu quả chiến dịch.

Hệ thống hiện có export CSV, event bus, log request body, object archive, backup và staging từ bản sao production.

### 22.1. Nhiệm vụ

1. Viết **mỗi bên một purpose statement** rõ ràng. Với yêu cầu chưa đủ thông tin, đánh dấu `NEEDS_REVIEW` thay vì chấp thuận mặc định.
2. Lập ma trận **recipient/purpose → allowed fields → excluded fields → row/time scope** và giải thích từng trường được giữ.
3. Chỉ ra điểm khác nhau giữa **purpose giao hàng**, **analytics vận hành** và **marketing**; vì sao không được dùng chung một data contract.
4. Đánh giá xem BI cần **raw records**, pseudonym, hay chỉ **aggregate**; kiểm tra nhóm nhỏ và khả năng drill-down.
5. Lập data map từ database nguồn tới API, event bus, CSV, log, archive, vendor, backup và staging.
6. Xác định những điều kiện/đầu mối cần thẩm định trước khi chuyển cho Agency, kể cả khả năng sử dụng lại hoặc onward sharing.
7. Thiết kế ranh giới truy cập: danh tính carrier, đơn được phân công, role, purpose, field, export limit và thời gian.
8. Đề xuất event schemas thay cho việc serialize toàn bộ customer object.
9. Đề xuất retention/deletion và cách dừng luồng khi bên nhận kết thúc hợp đồng hoặc mục đích.
10. Viết ít nhất **tám test case** để chứng minh API, event, export, log, retry, backup và vendor không nhận dữ liệu thừa.

### 22.2. Gợi ý lời giải

**Purpose statement cho carrier:** “Chia sẻ trường nhận diện và liên hệ tối thiểu cho đơn đang được phân công để tạo vận đơn, điều phối và hoàn tất giao hàng”. Không tự bao gồm lịch sử mua, ngày sinh hay marketing preferences.

**Purpose statement cho BI:** “Tổng hợp số lượng và tỷ lệ giao thành công theo tuần/carrier”. Nếu chỉ cần chỉ số này, **không chuyển email, điện thoại hoặc địa chỉ** cho dashboard; đánh giá nhóm nhỏ/đầu ra trước mở quyền.

**Agency:** “Đo hiệu quả chiến dịch” còn quá rộng; cần hỏi metric, đối tượng, giai đoạn, nguồn sự kiện, người nhận, điều kiện xử lý, khả năng thay bằng aggregate và yêu cầu onward use. Chưa có căn cứ để gửi toàn bộ lịch sử giao dịch hoặc dữ liệu định danh theo đề xuất.

**Một ma trận rút gọn:**

| Recipient | Field có thể cần | Field loại hoặc chờ review |
|---|---|---|
| Carrier | Shipment ref, name, phone, address cho đơn được phân công | Ngày sinh, lịch sử mua, clickstream; email chỉ khi có lý do rõ |
| BI | Carrier code, week, shipment count, successful count | Name, phone, address, raw customer ID |
| Agency | Chỉ số chiến dịch tổng hợp sau khi đánh giá | Raw email/clickstream/history chưa có review cụ thể |

**Kiểm thử trọng yếu:** Carrier A không đọc đơn của Carrier B; backend không trả field ngoài allowlist; client không tự chọn purpose để vượt quyền; event mới không fan-out raw data; direct export API không bypass UI; log/SDK không lưu raw request; hợp đồng/permission của vendor được thu hồi khi offboard; bản cũ được quản trị theo retention/deletion workflow.

### 22.3. Tiêu chí tự chấm

Bài đạt khi người review có thể biết rõ:

- **Dữ liệu nào, cho ai, để làm gì, với hành động và đầu ra gì?**
- **Vì sao field/row/time này là tối thiểu?**
- **Điều kiện xử lý, quyền, hợp đồng và onward sharing còn cần xác minh điều gì?**
- **Làm sao biết đường thực tế tuân thủ quyết định, không chỉ tài liệu?**
- **Điều gì xảy ra khi purpose kết thúc hoặc thay đổi?**

Không cần bịa thời hạn pháp lý, khẳng định có sẵn căn cứ hợp pháp, hoặc đưa dữ liệu người thật vào bài làm.

## 23. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Có mục đích kinh doanh là được chia sẻ toàn bộ.” | Mục đích quá rộng không giới hạn field/recipient | Viết outcome rõ, mapping field-to-purpose |
| “Hợp đồng hoặc NDA tự cho phép mọi dữ liệu.” | Thiếu đánh giá điều kiện xử lý, tính cần thiết và người nhận | Review pháp lý/hợp đồng và technical controls riêng |
| “Đã thu cho checkout thì được dùng cho marketing.” | Purpose creep, sai giới hạn xử lý | Đánh giá purpose mới, điều kiện và quyền |
| “Một DTO đầy đủ dùng cho mọi service.” | Rò field không cần tới consumer | DTO/projection theo use case |
| “Filter cột là đủ, không cần filter bản ghi.” | Bên nhận đọc quá nhiều người/đơn | Row scope/tenant/assignment/period |
| “Bên nhận chỉ xem được, không thể export.” | Có thể dùng API, CSV, screenshot hoặc SDK | Kiểm soát server-side, quyền export và bản sao |
| “Có pseudonym thì muốn chia sẻ bao nhiêu cũng được.” | Vẫn có thể profile hoặc tái nhận diện | Scope theo purpose, field minimization, retention |
| “Consent checkbox = mọi purpose được phép.” | Sai phạm vi lựa chọn, nguồn và điều kiện xử lý | Quản trị theo purpose, xác minh tình trạng và luật áp dụng |
| “Một purpose ID trong request là đáng tin.” | Client giả mạo purpose để vượt policy | Bind với danh tính, registry và quyền backend |
| “Event bus là nội bộ nên mọi consumer đều được đọc.” | Fan-out dữ liệu ngoài purpose | Subscriber review, topic ACL, event contract |
| “Log raw transfer để kiểm toán.” | Tạo bản sao nhạy cảm trong collector/vendor | Audit metadata và schema test |
| “Đổi contract là xóa được bản cũ.” | Export/cache/backup vẫn còn dữ liệu | Data map và remediation lifecycle |
| “Ngừng API key là đủ khi offboard.” | Recipient vẫn giữ dữ liệu cũ hoặc subrecipient | Theo dõi bản đã nhận, retention/xóa, xác nhận |
| “Báo cáo tổng hợp luôn PUBLIC.” | Nhóm nhỏ và drill-down có thể suy ngược | Re-identification review và quyền |
| “Mỗi mục đích phải giữ một bản raw riêng.” | Nhân đôi dữ liệu, tăng nguy cơ | Projection/tổng hợp và chia sẻ theo nhu cầu |
| “Test một response là chứng minh toàn luồng.” | SDK, DLQ, log, vendor có thể nhận thêm | End-to-end verification với môi trường/version |
| “Mọi chia sẻ cá nhân đều luôn cần consent.” | Kết luận pháp lý không dựa vào ngữ cảnh | Thẩm định điều kiện xử lý theo hoạt động và quy định |
| “Mức RESTRICTED nghĩa là không thể chia sẻ.” | Nhầm nhãn với cấm tuyệt đối | Áp policy, quyền, mục đích và kiểm soát tương ứng |
| “Cùng công ty thì không cần purpose.” | Over-access nội bộ, BI xem raw data | Purpose và least privilege cho mọi ranh giới |
| “Retention có thể áp một số ngày cho mọi recipient.” | Bỏ qua mục đích, nghĩa vụ, backup và bản copy | Policy vòng đời riêng có phê duyệt |

## 24. Checklist thiết kế Data sharing purpose

- [ ] Có purpose statement **cụ thể, kiểm chứng được**, không chỉ “vì kinh doanh/analytics”.
- [ ] Có `purpose_id`, business owner, nguồn và recipient/nhóm recipient xác định.
- [ ] Đã phân biệt purpose ban đầu, purpose bên nhận, điều kiện xử lý, nhãn và quyền.
- [ ] Đã kiểm kê data categories, trường tự do, định danh trực tiếp/gián tiếp, secret và dữ liệu suy luận.
- [ ] Đã lập **field-to-purpose** mapping và loại những field không cần.
- [ ] Đã xác định **row scope**, tenant, đối tượng/đơn được phân công, batch size và khoảng thời gian.
- [ ] Đã xem có thể dùng **aggregation, masking, pseudonymization** hoặc không chia sẻ không.
- [ ] Đã định danh người nhận, quyền, khả năng onward sharing và bên thứ ba liên quan.
- [ ] Các nghĩa vụ, điều kiện xử lý, hợp đồng và chuyển dữ liệu cần thiết đã được đầu mối có thẩm quyền thẩm định.
- [ ] API sử dụng DTO/projection theo purpose, không trả raw entity/`SELECT *` cho mọi caller.
- [ ] Server kiểm tra service identity, object, role, purpose, recipient và quyền export.
- [ ] Không tin `purpose_id`, classification hoặc recipient do client tự khai thiếu xác minh.
- [ ] Event/queue/DLQ có schema/consumer allowlist, không fan-out payload rộng.
- [ ] Export có field/row limit, thời hạn, nơi nhận và quyền download riêng.
- [ ] BI/dashboard giảm độ chi tiết ở server, kiểm tra nhóm nhỏ và quyền drill-down.
- [ ] Log, gateway, tracing, APM và audit không tạo raw copy dữ liệu chuyển giao.
- [ ] Mapping/data flow bao phủ cache, index, archive, backup, vendor và staging/test.
- [ ] Bên nhận có quy tắc retention, ngừng mục đích, xóa/hạn chế và xử lý bản sao.
- [ ] Có quy trình offboarding để thu hồi quyền và kiểm tra dữ liệu đã gửi.
- [ ] Có trigger review khi thêm field/consumer/recipient/purpose hoặc thay đổi contract/retention.
- [ ] Phê duyệt nghiệp vụ và xác minh kỹ thuật có trạng thái/bằng chứng riêng.
- [ ] Đã test happy path, wrong recipient, wrong object, schema change, retry, export, log và lifecycle.
- [ ] Dùng dữ liệu synthetic khi kiểm thử; không đưa hồ sơ khách thật vào tài liệu review.
- [ ] Có owner, policy version, lịch sử phê duyệt, trạng thái finding và lịch đánh giá lại.

**Ghi nhớ:** **Data sharing purpose là ranh giới giúp quyết định dữ liệu nào thật sự phải rời một hệ thống hoặc được mở cho một người nhận**. Một mục đích chia sẻ rõ phải dẫn tới **recipient cụ thể, bộ trường và bản ghi tối thiểu, quyền theo ngữ cảnh, kiểm soát chuyển tiếp và vòng đời bản sao**. Chỉ khi kết hợp **data classification, field/row/time minimization, enforcement ở API/event/export, quản lý log/backup/test, retention và xóa có kiểm chứng**, việc chia sẻ mới thực sự đi đúng mục đích thay vì chỉ có một câu mô tả trong hồ sơ.
