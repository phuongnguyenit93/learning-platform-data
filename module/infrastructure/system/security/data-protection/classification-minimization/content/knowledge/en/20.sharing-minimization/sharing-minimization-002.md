# Data sharing agreement: Thỏa thuận chia sẻ dữ liệu theo nguyên tắc tối thiểu hóa

Một nền tảng hỗ trợ khách hàng muốn gửi dữ liệu lỗi đơn hàng cho nhà cung cấp dịch vụ phân tích. Nhóm kỹ thuật dự kiến xuất toàn bộ bảng `orders` sang CSV, gồm email, địa chỉ giao hàng, lịch sử thanh toán, ghi chú và mã lỗi, vì như vậy “đối tác có thể tự chọn trường cần dùng”. Nhóm pháp chế lại xác nhận rằng đối tác chỉ cần **mã sự cố, nhóm lỗi, phiên bản dịch vụ và một vài thuộc tính kỹ thuật** để chẩn đoán. Nếu chỉ ký một văn bản ghi “hai bên bảo mật dữ liệu” mà không xác định phạm vi cụ thể, hệ thống vẫn có thể chia sẻ quá nhiều thông tin.

**Data sharing agreement (DSA)** — thỏa thuận chia sẻ dữ liệu — là cách các bên **ghi nhận và ràng buộc mục đích, dữ liệu, người nhận, thao tác, điều kiện bảo vệ, vòng đời và trách nhiệm** khi dữ liệu được chuyển hoặc cung cấp cho một bên khác. Trong thực hành **sharing minimization**, DSA phải giúp trả lời: *dữ liệu nào thực sự cần chia sẻ, tại sao, cho ai, trong bao lâu, được làm gì và phải xử lý ra sao khi mục đích kết thúc?*

Bài học thuộc chương **Minimization chia sẻ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Giải thích vai trò của DSA và phân biệt nó với **NDA, DPA, hợp đồng dịch vụ, data contract kỹ thuật và các công cụ chuyển dữ liệu quốc tế** khi có liên quan.
- Thiết lập **purpose–field–recipient matrix** để chỉ chia sẻ dữ liệu thật sự cần.
- Thiết kế các điều khoản về phạm vi, vai trò, phân quyền, bảo vệ, chia sẻ tiếp, sự cố, kiểm toán, retention, xóa, trả lại và kết thúc.
- Chuyển nội dung DSA sang các **điểm thực thi kỹ thuật** trong API, export, ETL, object storage, event, analytics và AI/RAG.
- Xử lý tình huống thay đổi mục đích, người nhận mới, hợp đồng hết hạn, vendor đổi vùng lưu hoặc bản sao downstream không được kiểm soát.
- Đánh giá bằng chứng chia sẻ và kiểm thử tuân thủ để tránh tình trạng “hợp đồng đúng nhưng dữ liệu đi sai scope”.

> **Lưu ý:** Nội dung mang tính giáo dục và thiết kế kiểm soát, không phải mẫu tư vấn pháp lý thay thế luật sư. Vai trò các bên, nghĩa vụ thông báo, căn cứ xử lý, chuyển dữ liệu xuyên biên giới, cơ chế hợp đồng và thời hạn giữ phải được xác nhận theo khu vực pháp lý, ngành, loại dữ liệu và quan hệ thực tế. Không mặc định một mẫu DSA đủ đáp ứng mọi nghĩa vụ.

## 1. Vì sao sharing minimization cần một thỏa thuận rõ ràng?

Chia sẻ dữ liệu không chỉ là bấm nút Export hoặc cấp một đường link. Một khi dữ liệu rời khỏi môi trường nguồn, tổ chức có thể mất khả năng trực tiếp kiểm soát các bản sao, người được truy cập, công cụ nhận dữ liệu, cách dữ liệu được kết hợp và thời điểm xóa.

Ví dụ một file CSV có thể được:

1. Tạo từ database nguồn.
2. Lưu tạm trên ổ đĩa của service.
3. Upload vào object storage để chuyển giao.
4. Gửi link tải cho vendor.
5. Được tải vào hệ thống phân tích, warehouse, notebook của vendor.
6. Xuất thành báo cáo hoặc gửi cho subprocessor.
7. Được sao lưu hoặc giữ trong log, queue và bộ nhớ đệm.
8. Tồn tại sau khi hợp đồng kết thúc.

**DSA phải làm rõ và giới hạn các hoạt động có chủ đích này**, đồng thời xác định trách nhiệm đối với rủi ro tồn dư. Một DSA không có kiểm soát kỹ thuật không bảo đảm các hành vi sẽ được tuân thủ.

### 1.1. DSA trong quản trị dữ liệu

Một thỏa thuận hiệu quả liên kết các lớp:

| Lớp | Câu hỏi cần trả lời | Dấu vết tương ứng |
|---|---|---|
| **Nghiệp vụ** | Vì sao phải chia sẻ, kết quả cần đạt là gì? | Purpose approval và data owner decision |
| **Dữ liệu** | Nhóm, trường, bản ghi, mức độ chi tiết và nhãn nào? | Data inventory, classification, field scope |
| **Quan hệ** | Bên gửi, bên nhận và vai trò có trách nhiệm ra sao? | Vai trò/hợp đồng, đầu mối liên hệ |
| **Phạm vi thao tác** | Được đọc, tổng hợp, sửa, suy luận, export hoặc chia sẻ tiếp? | Operations matrix và giới hạn xử lý |
| **Bảo mật** | Ai truy cập, truyền và lưu qua kênh nào? | Access policy, encryption, DLP, audit |
| **Vòng đời** | Giữ đến khi nào, trả lại, xóa và xử lý backup thế nào? | Retention policy, deletion evidence |
| **Đảm bảo** | Bằng chứng tuân thủ và kiểm soát sai lệch ở đâu? | Review, test, audit, incident workflow |

Điểm quan trọng là **thỏa thuận phải mô tả được dữ liệu thực tế**, không chỉ dùng cụm từ rất rộng như “mọi dữ liệu cần thiết để cung cấp dịch vụ”.

## 2. Phân biệt DSA, DPA, NDA và data contract

Tên gọi pháp lý không hoàn toàn giống nhau trong mọi tổ chức và quốc gia. Cần đọc **nội dung, vai trò và điều kiện áp dụng** thay vì xem tiêu đề tài liệu là bằng chứng tuân thủ.

| Tài liệu / cơ chế | Chức năng chủ yếu | Giới hạn cần hiểu |
|---|---|---|
| **Data sharing agreement (DSA)** | Mô tả điều kiện và trách nhiệm khi một bên cung cấp/chia sẻ dữ liệu cho bên khác | Không tự tạo căn cứ xử lý hoặc thay thế các yêu cầu luật định |
| **Data processing agreement (DPA)** | Quy định việc một bên xử lý dữ liệu cho bên khác theo quan hệ pháp lý cụ thể | Không phải mọi quan hệ chia sẻ đều là quan hệ bên xử lý theo chỉ dẫn |
| **Non-disclosure agreement (NDA)** | Ràng buộc bảo mật thông tin | Thường chưa đủ chi tiết về purpose, tập trường, retention, chủ thể dữ liệu hoặc xử lý tiếp |
| **Hợp đồng dịch vụ / MSA / SOW** | Xác định dịch vụ, trách nhiệm thương mại, phạm vi cung cấp | Cần đối chiếu với phụ lục dữ liệu và thực tế vận hành |
| **Data contract kỹ thuật** | Định nghĩa schema, type, chất lượng, producer–consumer và thay đổi | Không thay thế việc phê duyệt mục đích, nghĩa vụ và điều kiện chia sẻ |
| **Thỏa thuận/công cụ chuyển dữ liệu xuyên biên giới** | Đáp ứng một số yêu cầu chuyển giao ở khu vực pháp lý liên quan, nếu áp dụng | Không thể kết luận cần công cụ nào khi chưa xác định luật, bên nhận và luồng dữ liệu |
| **Policy nội bộ về chia sẻ** | Nguyên tắc, thẩm quyền và kiểm soát chung của tổ chức | Không tự chỉ ra các trường được chuyển trong từng luồng cụ thể |

Một tổ chức có thể ghi nội dung DSA trong **một phụ lục hợp đồng**, một DPA có phần data schedule, hoặc một bộ văn bản phối hợp. Không nhất thiết phải có bốn văn bản tách biệt, nhưng **những nghĩa vụ thực chất cần được xác định đầy đủ**.

### 2.1. DSA không phải “giấy phép dùng dữ liệu cho mọi mục đích”

Ngay cả khi hai công ty cùng ký DSA, việc xử lý vẫn cần đáp ứng các điều kiện pháp lý, chính sách và hợp đồng liên quan. Một bên không thể cấp quyền vượt quá quyền mà họ thực sự có. Đặc biệt:

- Quyền truy cập kỹ thuật vào database không đồng nghĩa quyền chia sẻ hợp pháp.
- Nhãn INTERNAL hoặc CONFIDENTIAL chỉ thể hiện yêu cầu bảo vệ, không cho phép chuyển dữ liệu tùy ý.
- Chữ ký NDA chỉ đặt nghĩa vụ giữ bí mật, không giải thích dữ liệu nào cần chia sẻ.
- Việc bên nhận nói “sẽ không công bố” không tự giải quyết mục đích mới, sao chép tiếp hoặc retention.
- Việc dùng masking không làm một mục đích chưa được chấp thuận trở thành được phép.

## 3. Khi nào cần DSA hoặc đánh giá chia sẻ tương đương?

Một quy trình đánh giá chia sẻ cần có ở cả môi trường **nội bộ** lẫn **bên ngoài**, với mức chi tiết theo rủi ro và nghĩa vụ. Hình thức tài liệu có thể khác nhau.

| Tình huống | Cần xem xét gì? |
|---|---|
| Gửi dữ liệu khách hàng cho vendor hỗ trợ | Mục đích, vai trò bên nhận, trường cần dùng, nơi lưu, subprocessor, retention, xóa |
| Chia sẻ giữa hai công ty cùng nhóm | Quan hệ pháp lý, mục đích từng bên, cơ chế quyền, nghĩa vụ và data flow |
| Tích hợp API đối tác | Field-level scope, authentication, mục đích gọi API, hạn mức và audit |
| Chia sẻ nội bộ giữa team hỗ trợ và phân tích | Purpose change, dataset tối thiểu, quyền và thời gian sử dụng |
| Tải dataset lên công cụ AI bên thứ ba | Điều kiện đầu vào, mục đích inference, lưu prompt/output, training, người nhận và xóa |
| Công bố dữ liệu mở | Xác minh quyền công bố, loại bỏ nội dung nhạy cảm, nguy cơ suy luận, giới hạn sử dụng nếu có |
| Chia sẻ dữ liệu phục vụ nghiên cứu | Đánh giá mục đích, độ chi tiết, người nhận, điều kiện xử lý và kết quả công bố |
| Cấp quyền dùng dashboard do vendor vận hành | Nhà cung cấp có thể xử lý/nhận telemetry và bản sao, dù không có file CSV |

Không nên tạo một DSA rất nặng cho mọi event kỹ thuật nội bộ, nhưng phải có **cơ chế phê duyệt và kiểm soát tương xứng**. Ngược lại, một feed liên tục chứa dữ liệu nhạy cảm cần kiểm soát mạnh hơn một bản tổng hợp công khai đã được xác nhận.

### 3.1. Dòng chia sẻ một lần và dòng chia sẻ liên tục

**One-time transfer**: cần tập dữ liệu, phiên bản, người nhận, ngày hết quyền download và điều kiện xử lý sau nhận.

**Recurring feed/API**: cần thêm schema version, tần suất, rate limit, cập nhật chính sách, scope creep, quyền thu hồi token và cách xử lý khi bên nhận tiếp tục đồng bộ dữ liệu ngoài mục đích. Một DSA ký một lần không tự bao phủ mọi trường mới trong API ở các phiên bản sau.

## 4. Bắt đầu từ purpose, không từ bảng dữ liệu có sẵn

Sharing minimization yêu cầu hỏi: **bên nhận phải thực hiện công việc nào, và trường dữ liệu ít nhất nào cho phép họ làm điều đó?**

Một yêu cầu “gửi toàn bộ bảng đơn hàng để phân tích lỗi” cần được chuyển thành yêu cầu cụ thể, ví dụ:

- **Kết quả cần đạt:** xác định nguyên nhân lỗi thanh toán theo phiên bản ứng dụng.
- **Dữ liệu cần:** loại giao dịch, nhóm mã lỗi, thời gian được làm tròn phù hợp, service version, correlation reference an toàn.
- **Không cần:** tên, email, địa chỉ giao hàng, nội dung ghi chú, token thanh toán, các trường khách hàng không liên quan.
- **Người nhận:** nhóm kỹ thuật của đối tác đã được duyệt, không phải mọi nhân viên bên nhận.
- **Thời gian:** phục vụ cuộc điều tra có mốc kết thúc và retention riêng.
- **Đầu ra:** báo cáo lỗi/tổng hợp, không tái phân phối bản gốc.

### 4.1. Purpose–field–recipient matrix

| Purpose | Dữ liệu cần chia sẻ | Không mặc định chia sẻ | Recipient | Operation được xét |
|---|---|---|---|---|
| Chẩn đoán lỗi thanh toán | Error code, service version, transaction reference không phải credential, khoảng thời gian | Email, địa chỉ, payment token, nội dung đơn | Nhóm kỹ thuật đối tác | Read, analyze theo vụ việc |
| Gửi thông báo đơn hàng | Kênh liên hệ đã chọn, nội dung thông báo cần thiết | Lịch sử mua hàng, notes, giấy tờ | Nhà cung cấp thông báo | Send; giữ trong phạm vi được duyệt |
| Báo cáo số đơn theo tháng | Tháng, khu vực đã giảm chi tiết, số lượng | Danh sách khách hàng, raw transaction | BI provider | Aggregate/display |
| Xử lý ticket được giao | Ticket ID, mô tả liên quan, file đã giảm dữ liệu | Mọi ticket khác và credential | Vendor hỗ trợ được phân công | View/update theo case |
| Kiểm toán một sự kiện | Actor reference, asset, action, decision, policy version | Toàn bộ payload khách hàng | Nhóm kiểm toán có quyền | Read audit metadata |
| Nghiên cứu xu hướng sản phẩm | Chỉ số nhóm đã đánh giá rủi ro | Dataset có định danh nếu không cần | Nhóm nghiên cứu đã được duyệt | Aggregate và báo cáo kết quả |

Mỗi dòng cần được gắn với **mã mục đích, data owner, classification, điều kiện phê duyệt và policy version**; không nên chỉ lập bảng rồi để nhóm kỹ thuật tự triển khai theo cách khác.

### 4.2. “Tối thiểu” phải xét nhiều chiều

- **Field:** những cột hoặc thuộc tính nào?
- **Record:** tất cả khách hàng hay chỉ các case liên quan?
- **Precision:** cần ngày/giờ chính xác, hay chỉ tuần/tháng?
- **Frequency:** truyền theo event hay báo cáo định kỳ đã tổng hợp?
- **Time window:** một đợt điều tra hay nhiều năm dữ liệu?
- **Identity:** cần ID cá nhân hay chỉ số liệu nhóm?
- **Operation:** chỉ xem, tổng hợp, cập nhật, export, hay sử dụng để huấn luyện?
- **Destination:** chỉ hệ thống/tenant/vùng được chỉ định, hay có onward transfer?
- **Duration:** bao lâu bên nhận còn quyền và giữ bản sao?

Thỏa thuận chỉ quy định “share relevant data” mà không có cách xác định **relevant** vẫn cho phép scope nở rộng một cách khó kiểm tra.

## 5. Pre-sharing assessment: các câu hỏi bắt buộc trước khi ký

Bộ câu hỏi nên được hoàn thành theo trình tự để tránh ký trước, đánh giá sau.

### 5.1. Có cần chia sẻ dữ liệu thô không?

Xem các phương án theo thứ tự ít dữ liệu hơn:

1. **Không chia sẻ** nếu mục tiêu có thể đạt mà không cung cấp dữ liệu.
2. Gửi **kết quả xử lý tại nguồn** thay vì raw input.
3. Gửi báo cáo **tổng hợp hoặc giảm độ chi tiết**.
4. Gửi **bản đã redaction hoặc tokenization** có đánh giá khả năng tái nhận diện.
5. Cấp **API truy cập theo nhiệm vụ, bản ghi và trường** thay vì export cố định.
6. Chỉ chia sẻ dữ liệu chi tiết cần thiết sau khi các phương án ít dữ liệu hơn không đáp ứng.

Không phải API luôn an toàn hơn CSV; API trả `SELECT *` không có field/record limits vẫn có thể tệ. Điểm quan trọng là **scope và khả năng thực thi**, không phải tên công nghệ.

### 5.2. Bên nhận là ai, vai trò gì?

Cần ghi chính xác **tổ chức pháp lý, bộ phận hoặc workload**, không chỉ tên người liên hệ. Cũng cần xác định các vai trò kiểm soát/xử lý dữ liệu theo bối cảnh pháp lý nếu có, trách nhiệm từng bên khi nhận yêu cầu liên quan dữ liệu, sự cố, bảo vệ và xóa.

Ví dụ:

- Bên gửi quyết định mục đích và trường tối thiểu.
- Bên nhận thực hiện dịch vụ theo phạm vi và điều kiện đã thống nhất.
- Các bên có thể cần những trách nhiệm pháp lý khác nhau tùy quan hệ thực tế.
- Nếu bên nhận xác định mục đích riêng, cần đánh giá lại vai trò và cơ sở xử lý thay vì mặc định họ chỉ là bên xử lý theo chỉ dẫn.

**Không gán nhãn vai trò pháp lý dựa vào tên “vendor” hoặc “partner”**; phải xác định dựa trên bản chất quyết định mục đích và phương thức xử lý cùng các quy định liên quan.

### 5.3. Có thể chuyển đến đâu?

Xác định:

- Địa điểm và hệ thống xử lý/lưu dữ liệu.
- Đường truyền và endpoint, vùng cloud, tenant, backup region.
- Những subprocessor, nhà cung cấp hỗ trợ hoặc bên nhận phụ.
- Khả năng chuyển dữ liệu sang quốc gia/vùng khác và điều kiện liên quan.
- Luồng export, support access, logging, monitoring và disaster recovery.

Một hệ thống “lưu tại vùng X” vẫn có thể cho nhân viên hỗ trợ hoặc subprocessor tại vùng khác truy cập. Cần đánh giá **dòng dữ liệu thực tế**, không chỉ nhãn vị trí của primary storage.

## 6. Bộ điều khoản trọng tâm của Data sharing agreement

Không có một DSA duy nhất phù hợp mọi quan hệ. Tuy nhiên, một thỏa thuận có thể kiểm chứng thường cần bao phủ các nhóm dưới đây.

| Nhóm điều khoản | Nội dung cần định nghĩa | Rủi ro nếu thiếu |
|---|---|---|
| **Các bên và vai trò** | Tên pháp lý, bên gửi/nhận, người đại diện, chức năng và trách nhiệm | Không rõ ai quyết định, ai xử lý sự cố |
| **Mục đích** | Mục đích cụ thể, kết quả mong đợi, thao tác được phép | Dữ liệu bị dùng cho mục đích phụ |
| **Danh mục dữ liệu** | Dataset, field, category, classification, record scope | Bên nhận thu toàn bảng |
| **Đối tượng liên quan** | Nhóm chủ thể dữ liệu/nguồn khi thích hợp | Không đánh giá đúng tác động |
| **Điều kiện xử lý** | Trách nhiệm xác định điều kiện hợp lệ theo luật/hợp đồng | Ký hợp đồng nhưng việc chia sẻ vẫn không đủ điều kiện |
| **Người nhận và access** | Nhóm, role, workload, cấp quyền, xác thực | Quyền quá rộng, chia sẻ nội bộ ngoài nhiệm vụ |
| **Giới hạn sử dụng** | Cấm sử dụng khác mục đích, kết hợp ngoài scope, profiling/training nếu chưa được duyệt | Function creep |
| **Chia sẻ tiếp/subprocessor** | Điều kiện phê duyệt, danh sách, nghĩa vụ chảy xuống | Dữ liệu đến bên không được kiểm soát |
| **Bảo mật** | Mã hóa, key management, least privilege, môi trường, logging, hardening | Kiểm soát trên giấy không đủ |
| **Chất lượng/sửa dữ liệu** | Trách nhiệm về tính chính xác, cập nhật, sửa và thu hồi | Bản sao sai thông tin tiếp tục sử dụng |
| **Lưu giữ và xóa** | Mốc retention, backup, return/delete, xác minh kết thúc | Bản sao sống sau hợp đồng |
| **Sự cố** | Đầu mối, phối hợp điều tra, thông tin ban đầu, thời hạn theo điều kiện áp dụng | Chậm phát hiện hoặc xử lý bất nhất |
| **Yêu cầu liên quan dữ liệu** | Quy trình xử lý yêu cầu truy cập/sửa/xóa/hạn chế nếu áp dụng | Bên gửi và nhận không phối hợp |
| **Audit và bằng chứng** | Log metadata, review, quyền kiểm tra, khắc phục | Không chứng minh thực thi |
| **Thay đổi/chấm dứt** | Cách thêm field, đổi endpoint, vendor, purpose, termination | Scope mở rộng âm thầm |
| **Trách nhiệm và tranh chấp** | Các điều khoản phù hợp hợp đồng và pháp luật | Không rõ cơ chế xử lý vi phạm |

Không phải tất cả điều khoản được viết độc lập: một số có thể tham chiếu chính sách bảo mật hoặc DPA đã ký. Tuy nhiên, **tham chiếu phải xác định được phiên bản, phạm vi và thứ tự ưu tiên khi tài liệu mâu thuẫn**.

### 6.1. Điều khoản mục đích và cấm dùng lại

Nên nêu việc dữ liệu được sử dụng **chỉ cho mục đích được mô tả**, điều kiện đưa vào mục đích mới, cấm tái sử dụng cho quảng cáo, huấn luyện mô hình hoặc xây sản phẩm khác nếu chưa được cho phép và đáp ứng điều kiện áp dụng.

Đừng dùng những cụm quá rộng như “nghiên cứu và cải tiến mọi dịch vụ hiện tại/tương lai” để cho phép bên nhận tự mở rộng xử lý.

### 6.2. Điều khoản chia sẻ tiếp

Bên nhận có thể dùng cloud provider, hệ thống ticket, đối tác xử lý hoặc nhóm hỗ trợ khác. Thỏa thuận cần xác định:

- Trường hợp nào được sử dụng bên thứ ba.
- Có phải thông báo, phê duyệt trước hay theo cơ chế quản lý đã được thỏa thuận.
- Nghĩa vụ bảo mật, mục đích, scope, retention và xóa phải được chuyển tiếp thế nào.
- Làm sao cập nhật danh sách bên nhận và xử lý thay đổi.
- Ai chịu trách nhiệm khi một subprocessor vi phạm.
- Khi nào việc chuyển sang vị trí/vùng mới phải được đánh giá lại.

Không coi việc dữ liệu nằm trong một tenant cloud là bằng chứng tuyệt đối rằng không có onward transfer; cần xem luồng hỗ trợ, backup, observability và những bên có quyền.

### 6.3. Điều khoản sự cố và thông báo

Một thỏa thuận có thể quy định đầu mối và cơ chế **thông báo nhanh theo thời hạn do các bên xác định**, nội dung tối thiểu để phối hợp, cập nhật bổ sung và bảo vệ bằng chứng. Nhưng **không đưa ra một hạn thông báo bắt buộc thống nhất** cho mọi quốc gia hoặc mọi quan hệ.

Nên phân biệt: **điều kiện thông báo giữa hai bên theo hợp đồng** và **nghĩa vụ thông báo cho cơ quan/chủ thể theo luật áp dụng**. Những nghĩa vụ sau cần do vai trò pháp lý phụ trách xác minh.

## 7. DSA phải chỉ ra dữ liệu cụ thể: data schedule

Phụ lục dữ liệu (*data schedule*) là cầu nối trực tiếp giữa hợp đồng và kiểm soát kỹ thuật. Nó nên được định nghĩa **theo từng luồng**, không gom mọi dữ liệu vào một đoạn văn.

Ví dụ minh họa cho vendor phân tích lỗi:

| Thành phần | Giá trị được xem xét |
|---|---|
| Luồng | `PAYMENT_FAILURE_DIAGNOSIS` |
| Bên gửi | Nền tảng đơn hàng |
| Bên nhận | Vendor kỹ thuật được phê duyệt |
| Purpose | Phân tích nguyên nhân lỗi thanh toán của một phiên bản |
| Nhãn nguồn | Có dữ liệu CONFIDENTIAL; dataset xuất phải được đánh giá riêng |
| Record scope | Chỉ giao dịch lỗi trong khoảng thời gian được duyệt |
| Field allowlist | error_code, service_version, failure_category, time_bucket, approved_reference |
| Field denylist | customer_email, shipping_address, free_text_notes, payment credentials |
| Transform | Làm tròn thời gian, dùng reference không phải credential, gộp nhóm khi phù hợp |
| Operations | Read, aggregate, produce diagnosis |
| Prohibited | Tiếp thị, nối với danh tính khách, huấn luyện AI ngoài scope, onward sharing chưa duyệt |
| Destination | Tenant và endpoint vendor đã xác minh |
| Access | Nhóm kỹ thuật được phân công, quyền tối thiểu |
| Retention | Theo mục đích và chính sách được phê duyệt, xác định mốc |
| Deletion | Xử lý bản gốc nhận, staging, output, cache, backup theo thỏa thuận |
| Evidence | Export ID, policy version, số record, kiểm tra schema, xác nhận xử lý |

Từ data schedule, engineering có thể tạo **projection và validation schema**. Nếu DSA ghi nhận scope là `error_code` và `time_bucket`, việc một job xuất thêm `customer_email` phải bị phát hiện là **ngoài thỏa thuận**, không phải “thêm field nhỏ không đáng kể”.

### 7.1. Bản gốc và bản phái sinh

Nếu chia sẻ tài liệu scan để bên nhận trích xuất đúng một mã lỗi, cần cân nhắc **trích xuất tại nguồn** và gửi kết quả thay vì gửi toàn bộ scan. Nếu vẫn phải chia sẻ file, các điều khoản phải xem cả OCR text, thumbnail, transcript, index, embedding, bản dịch và báo cáo dẫn xuất.

Một bản được che hình ảnh nhưng vẫn chứa lớp text bên dưới không phải bản đã redaction an toàn. Tương tự, một vector embedding **không mặc nhiên** vô danh và vẫn cần đánh giá trước khi chia sẻ.

## 8. Data flow và các điểm thực thi

~~~mermaid
flowchart LR
    A["Database nguồn có nhãn"] --> B["Purpose và DSA registry"]
    A --> C["Export/query service"]
    B --> C
    C --> D["Record + field projection"]
    D --> E["Mask/aggregate/validate schema"]
    E --> F{"Recipient + scope + approval hợp lệ?"}
    F -- "Không" --> G["DENY + audit metadata"]
    F -- "Có" --> H["Kênh truyền an toàn"]
    H --> I["Vendor landing zone"]
    I --> J["Approved processing job"]
    J --> K["Derived output theo mục đích"]
    I -. "Buffer / backup" .-> L["Bản sao được kiểm kê"]
    J -. "Log / queue" .-> L
    K --> M["Retention / delete / return"]
    L --> M
    M --> N["Evidence và đối soát"]
~~~

**Chốt kiểm soát** phải nằm trước khi dữ liệu ra khỏi miền tin cậy. DSA registry có thể phục vụ tra cứu contract ID, purpose, recipient, policy version, field allowlist, thời gian hiệu lực và trạng thái phê duyệt. Nhưng một registry lưu `APPROVED` không tự xác nhận việc xử lý là hợp pháp; cần đối chiếu bằng chứng và thẩm quyền.

### 8.1. Khi nào phải kiểm tra ở nguồn?

Một API nội bộ có quyền đọc toàn bộ bảng không có nghĩa mọi caller được nhận mọi field. Projection nên xảy ra **trước serialize/export**, và record filter cần được ràng buộc với tenant, case, thời gian và purpose đã xác minh.

Không dựa vào cách làm “export full file rồi nhờ vendor tự xóa các cột không cần”. Dữ liệu đã rời khỏi miền kiểm soát trước khi giảm scope.

### 8.2. Kênh truyền không giải quyết scope

TLS, SFTP, VPN, signed URL, private link và mã hóa file giúp bảo vệ **đường truyền**, nhưng không chứng minh dữ liệu được chia sẻ đúng mục đích. Một signed URL vẫn có thể bị chuyển tiếp, bị log hoặc cấp thời gian tải quá dài. Cần kết hợp:

- Link ngắn hạn và ràng buộc danh tính khi nền tảng hỗ trợ.
- Phân quyền đích, hạn chế tải/bulk export.
- DLP và schema validation trước phát hành.
- Giới hạn số bản sao và nơi lưu.
- Quản lý khóa, thu hồi quyền, audit download và expiry.
- Chính sách xóa ở đích, không chỉ hết hạn link ở nguồn.

**Hết hạn link không có nghĩa file bên nhận đã tải xuống sẽ tự bị xóa.**

## 9. Mẫu điều khoản DSA cho một luồng cụ thể

Đây là **minh họa văn bản nghiệp vụ để đào tạo**, chưa phải điều khoản có thể ký mà không qua kiểm tra pháp lý. Nội dung dùng chỗ trống/ID tham chiếu thay vì khẳng định nghĩa vụ toàn cầu.

### 9.1. Mục đích và giới hạn sử dụng

> Bên nhận chỉ sử dụng dữ liệu thuộc **Data Schedule DS-001** để phân tích lỗi thanh toán được liệt kê tại **Purpose PAY_FAIL_DIAGNOSIS**, trong phạm vi record, field, thời gian và thao tác của phiên bản đã được phê duyệt. Mọi mục đích khác, việc nối với dữ liệu định danh ngoài phạm vi hoặc sử dụng cho huấn luyện mô hình phải được đánh giá và chấp thuận riêng theo các điều kiện áp dụng.

### 9.2. Định nghĩa tập dữ liệu tối thiểu

> Dữ liệu chuyển giao chỉ gồm các trường trong allowlist của Data Schedule DS-001. Bên gửi có trách nhiệm triển khai kiểm tra schema tại điểm xuất. Nếu bên nhận phát hiện dữ liệu vượt phạm vi, hai bên phối hợp hạn chế sử dụng, xác định nguồn và xử lý theo quy trình đã thỏa thuận thay vì tự dùng dữ liệu đó cho mục đích mới.

### 9.3. Access và chia sẻ tiếp

> Bên nhận chỉ cấp quyền cho nhân sự hoặc workload có nhiệm vụ thuộc mục đích, với xác thực, phân quyền và ghi nhận truy cập phù hợp. Việc cung cấp dữ liệu cho bên khác hoặc thay đổi nơi xử lý phải tuân thủ cơ chế phê duyệt/chia sẻ tiếp được xác định trong thỏa thuận và các điều kiện pháp lý liên quan.

### 9.4. Kết thúc và xóa

> Khi mục đích kết thúc, thỏa thuận hết hiệu lực hoặc có yêu cầu hợp lệ, các bên xác định phạm vi trả lại/xóa dữ liệu, bản sao và bản dẫn xuất theo retention schedule và nghĩa vụ được xác minh. Những ngoại lệ giữ phải có căn cứ, phạm vi, quyền truy cập hạn chế và thời hạn rà soát. Bên nhận cung cấp bằng chứng thực hiện phù hợp khả năng và trách nhiệm đã thỏa thuận.

### 9.5. Báo sự cố

> Khi phát hiện sự kiện có thể ảnh hưởng đến dữ liệu chia sẻ, bên nhận thông báo qua đầu mối được chỉ định theo thời hạn và nội dung đã thỏa thuận, phối hợp bảo toàn bằng chứng, ngăn phát sinh tiếp và hỗ trợ xác định phạm vi. Nghĩa vụ thông báo theo luật áp dụng được đánh giá riêng bởi vai trò có thẩm quyền.

Các đoạn trên **không quyết định mức bồi thường, phân bổ nghĩa vụ pháp lý hoặc thời hạn cụ thể**; những yếu tố này phải được chuyên gia phù hợp xác nhận trước khi sử dụng chính thức.

## 10. Mẫu YAML: machine-readable sharing agreement

Một phiên bản kỹ thuật của DSA giúp hệ thống quyết định luồng nào có hiệu lực. Đây là **schema thiết kế giả định**, không phải định dạng bắt buộc của bất kỳ công cụ nào.

~~~yaml
agreement_id: DSA-TECH-DIAG-2026-002
agreement_version: 3
agreement_state: APPROVED
agreement_owner: data-governance
legal_record_ref: signed-contract-record-2026-002

parties:
  sender:
    organization_ref: business-shop-platform
    data_owner: commerce-data-owner
  recipient:
    organization_ref: approved-diagnostics-vendor
    recipient_contact_ref: vendor-security-contact
    recipient_role_assessment_ref: LEGAL-ROLE-REVIEW-020

purpose:
  id: PAYMENT_FAILURE_DIAGNOSIS
  description: Diagnose approved payment failure cases
  approval_ref: PURPOSE-APPROVAL-020
  prohibit_secondary_use: true
  ai_training_allowed: false

data_schedule:
  source_asset_id: commerce/orders
  source_classification: CONFIDENTIAL
  record_scope:
    status_equals: PAYMENT_FAILED
    approved_case_required: true
    time_window_ref: DIAGNOSIS-CASE-WINDOW-020
  field_allowlist:
    - approved_transaction_reference
    - error_code
    - service_version
    - failure_category
    - time_bucket
  field_denylist:
    - customer_email
    - shipping_address
    - payment_credential
    - free_text_notes
  transformations:
    - replace_direct_identifiers
    - reduce_timestamp_precision
    - validate_output_for_sensitive_fields

operations:
  allowed:
    - READ_APPROVED_DATA
    - AGGREGATE
    - PRODUCE_DIAGNOSIS_REPORT
  denied:
    - MARKETING
    - UNAPPROVED_IDENTITY_JOIN
    - UNAPPROVED_MODEL_TRAINING
    - ONWARD_SHARE_WITHOUT_APPROVAL

destinations:
  allowlist:
    - id: diagnostics-vendor-ingestion
      environment: restricted-vendor-tenant
      region_ref: APPROVED-REGION-020
  require_recipient_authentication: true
  require_encrypted_transport: true
  require_destination_security_review: true

security:
  access_policy_ref: DSA-VENDOR-NEED-TO-KNOW-V2
  no_raw_payload_logging: true
  audit_metadata_only: true
  export_requires_schema_validation: true
  approved_data_classification_ref: DERIVED-DATA-LABELING-V2

onward_transfer:
  default: DENY
  approved_subprocessors_ref: APPROVED-SUBPROCESSORS-020
  require_scope_flowdown: true
  require_change_review: true

lifecycle:
  retention_policy_ref: VENDOR-DIAGNOSIS-RETENTION-V2
  retention_anchor: approved_case_closed_at
  return_or_delete_on_termination: true
  include_managed_derivatives: true
  include_caches_and_backups_in_review: true
  deletion_evidence_required: true

incident_and_requests:
  response_workflow_ref: DSA-INCIDENT-COORDINATION-V2
  data_request_workflow_ref: DSA-DATA-REQUESTS-V2
  contact_registry_ref: VENDOR-CONTACTS-020

governance:
  approved_by_refs:
    - DATA-OWNER-APPROVAL-020
    - SECURITY-APPROVAL-020
    - LEGAL-APPROVAL-020
  active_period_ref: DSA-VALIDITY-020
  reapprove_on:
    - purpose_change
    - new_field
    - new_recipient
    - new_subprocessor
    - destination_change
    - retention_change
  deny_if_missing_approval: true
  policy_version_ref: SHARING-ENFORCEMENT-V3
~~~

Những ID ở ví dụ chỉ để học. Trong thực tế, **thông tin về hợp đồng, vai trò, vùng, thẩm quyền và phê duyệt phải được xác thực từ hệ thống có kiểm soát**, không do client hoặc một CSV tự cung cấp. Một registry kỹ thuật không nên lưu toàn bộ văn bản hợp đồng chứa dữ liệu nhạy cảm nếu chỉ cần các mã tham chiếu.

### 10.1. Dữ liệu hợp đồng thay đổi qua phiên bản

Khi một field mới được bổ sung vào API, không tự mở rộng allowlist của DSA cũ. Cần quản lý:

1. **Version của agreement và data schedule.**
2. Phiên bản API/schema và policy enforcement.
3. Trạng thái phê duyệt của purpose, bên nhận và điều kiện.
4. Mốc hiệu lực và phạm vi dữ liệu đã chuyển theo phiên bản cũ.
5. Kế hoạch rollback và xử lý các bản export nếu một phiên bản bị phát hiện sai.
6. Các trigger tái đánh giá khi nguồn, người nhận hoặc mục đích thay đổi.

Tự đặt `agreement_version=4` không làm một sửa đổi hợp đồng có hiệu lực; cần liên kết quá trình phê duyệt thật.

## 11. Data contract và schema tối thiểu tại điểm xuất

Giả sử database nguồn:

~~~sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    error_code TEXT,
    service_version TEXT,
    customer_email TEXT,
    shipping_address TEXT,
    free_text_notes TEXT,
    payment_token_reference TEXT
);
~~~

Một export quá rộng:

~~~sql
-- KHÔNG DÙNG: ví dụ phản diện.
SELECT * FROM orders
WHERE status = 'PAYMENT_FAILED';
~~~

Lệnh này đưa toàn bộ các trường có thể nhạy cảm ra khỏi nguồn, chưa giới hạn tenant, cửa sổ thời gian, case và scope. Việc bên nhận hứa tự bỏ field không sửa được thực tế là dữ liệu đã bị chia sẻ.

Một truy vấn minh họa theo scope:

~~~sql
-- Điều kiện tenant, case và cửa sổ thời gian phải đến từ context đã xác minh.
SELECT
    order_id AS approved_transaction_reference,
    error_code,
    service_version,
    date_trunc('day', created_at) AS time_bucket
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND status = 'PAYMENT_FAILED'
  AND created_at >= :approved_start
  AND created_at < :approved_end
  AND order_id = ANY(:approved_case_order_ids);
~~~

Truy vấn này chỉ là một phần: **mã order_id vẫn có thể dùng để liên kết tới khách hàng** và không tự an toàn. Nếu vendor không cần định danh đơn thật, nên tạo reference được giới hạn, không dự đoán được hoặc bản tổng hợp thích hợp; cần đánh giá việc ánh xạ và quyền truy cập hệ thống nguồn.

### 11.1. Validate output, không chỉ validate input

Một exporter có thể trích đúng cột nhưng hàm transform lại thêm email vào `debug_context` hoặc đặt dữ liệu nhạy cảm vào `error_message`. Vì vậy, trước khi chuyển, cần kiểm tra:

- Output schema đúng version và allowlist.
- Không có field thừa ở top-level hoặc nested object.
- Không có raw payload trong text tự do ngoài mục đích.
- Các trường nhạy cảm được xử lý theo biến đổi đã phê duyệt.
- Record count và time range trong scope.
- Classification và lineage của bản dẫn xuất.
- Recipient và kênh truyền có hiệu lực.

Một scanner nội dung có thể bỏ sót dữ liệu; **schema-by-design** và giới hạn ở nguồn là phòng tuyến chính, scanner là lớp bổ sung.

## 12. Pseudocode: thực thi DSA trước khi chia sẻ

~~~text
authorizeShare(actor, assetId, purposeId, requestedFields,
               requestedRecords, destination):
    actorIdentity = identityService.authenticate(actor)
    asset = dataCatalog.getVerifiedAsset(assetId)
    agreement = sharingRegistry.getEffectiveAgreement(
        sender = actorIdentity.organization,
        recipient = destination.organization,
        purpose = purposeId
    )

    if asset is missing or agreement is missing:
        deny("NO_VERIFIED_ASSET_OR_AGREEMENT")

    if agreement.state != APPROVED or not agreement.isEffectiveNow():
        deny("SHARING_AGREEMENT_NOT_ACTIVE")

    if not agreement.hasVerifiedLegalAndGovernanceApprovals():
        deny("MISSING_APPROVALS")

    if not processingConditions.satisfied(asset, agreement, destination):
        deny("PROCESSING_CONDITIONS_NOT_SATISFIED")

    if not policy.allowsActorAndOperation(
        actorIdentity, asset, "EXPORT", agreement):
        deny("UNAUTHORIZED_EXPORT")

    if not agreement.allowlist.containsAll(requestedFields):
        deny("FIELDS_OUTSIDE_DSA")

    if not agreement.recordScope.allows(requestedRecords):
        deny("RECORD_SCOPE_EXCEEDED")

    if not agreement.destinations.allows(destination):
        deny("RECIPIENT_NOT_APPROVED")

    if not recipientSecurityStatus.isValid(destination, agreement):
        deny("DESTINATION_SECURITY_NOT_VERIFIED")

    projection = dataRepository.readOnlyApprovedScope(
        asset, agreement.recordScope, agreement.fieldAllowlist
    )

    output = transformToMinimalDataset(projection, agreement)
    if not schemaAndClassificationValidation.passes(output, agreement):
        deny("OUTPUT_VALIDATION_FAILED")

    delivery = transferSecurely(output, destination, agreement)
    registerRecipientCopyAndRetention(delivery, asset, agreement)
    auditMetadataOnly(
        actorIdentity.id,
        agreement.id,
        asset.id,
        delivery.exportId,
        delivery.recordCount,
        "SHARED"
    )
    return delivery.exportId
~~~

**Pseudocode chỉ để mô tả luồng.** Trong sản phẩm thật phải xử lý transaction phân tán, việc đã gửi dữ liệu nhưng ghi lineage thất bại, thay đổi agreement giữa kiểm tra và truyền (*time-of-check/time-of-use*), retry, revoke, phân quyền field/row và chính sách sự cố.

### 12.1. Không tin tham số tự khai

Một API không nên cho caller gửi `agreement_id=valid`, `classification=PUBLIC`, `recipient_approved=true` rồi bỏ qua kiểm tra server. Phải ràng buộc danh tính, mục đích, agreement version, asset label và destination với **nguồn metadata đáng tin**.

Tương tự, một nhà cung cấp gửi URL “endpoint mới của chúng tôi” không tự cho phép hệ thống chuyển dữ liệu sang URL đó. Thay đổi destination cần review theo chính sách.

### 12.2. Ghi nhận kết quả chia sẻ

Một audit event **không cần chứa nội dung dữ liệu**:

~~~json
{
  "event_name": "data_sharing_completed",
  "export_id": "demo-export-204",
  "agreement_id": "DSA-TECH-DIAG-2026-002",
  "agreement_version": 3,
  "source_asset_id": "commerce/orders",
  "purpose_id": "PAYMENT_FAILURE_DIAGNOSIS",
  "recipient_ref": "approved-diagnostics-vendor",
  "field_schema_ref": "diagnostics-v2",
  "record_count": 240,
  "decision": "ALLOW",
  "policy_version": "SHARING-ENFORCEMENT-V3",
  "timestamp": "2026-11-30T09:15:00Z"
}
~~~

Tất cả ID, số lượng, thời gian chỉ là ví dụ. Audit metadata vẫn có thể liên kết thông tin nhạy cảm và cần phân quyền/retention. Không ghi trực tiếp các email, mã khóa hoặc toàn bộ rows trong event.

## 13. Bảo vệ dữ liệu ở bên nhận

Ngay cả bộ dữ liệu tối thiểu vẫn cần các biện pháp bảo vệ phù hợp với classification và rủi ro.

### 13.1. Quyền và danh tính

- Cấp quyền cho **nhân sự/workload theo nhiệm vụ**, không phải mọi thành viên của công ty vendor.
- Áp dụng MFA hoặc biện pháp xác thực phù hợp, bảo vệ tài khoản đặc quyền.
- Tách nhóm dùng dữ liệu thô với nhóm chỉ xem báo cáo.
- Giới hạn tenant, môi trường, dự án và export capability.
- Thu hồi quyền khi nhân sự chuyển nhóm, mục đích kết thúc hoặc hợp đồng hết hiệu lực.
- Ghi truy vấn và download quan trọng ở mức metadata phù hợp.

### 13.2. Truyền và lưu trữ

- Dùng kênh bảo mật được hai bên phê duyệt.
- Mã hóa dữ liệu khi cần, quản lý khóa và quyền giải mã.
- Không đưa token hoặc file nhạy cảm vào query string, URL công khai hay log.
- Giới hạn file tạm, object lifecycle, link download và quyền chia sẻ tiếp.
- Bảo vệ staging, sandbox, backup, restore, cache và hệ thống phân tích.
- Xác định cơ chế phát hiện truy cập sai, log export và liên hệ ứng phó.

**Mã hóa không thay thế minimization.** Một file được mã hóa mạnh nhưng chứa 100 trường khi vendor chỉ cần 5 vẫn là chia sẻ quá mức.

### 13.3. Dữ liệu test của bên nhận

Bên nhận có thể muốn sao chép dữ liệu nhận được vào dev/staging để debug. DSA cần nêu liệu điều đó có nằm trong scope hay không; mặc định không nên xem mục đích hỗ trợ production là giấy phép dùng toàn bộ dữ liệu cho mọi môi trường.

Ưu tiên dữ liệu **synthetic**. Nếu thực sự cần dữ liệu thật, phải có điều kiện, phạm vi tối thiểu, phân quyền, bảo vệ và retention riêng; không tự hạ mức vì môi trường là “test”.

## 14. Retention, return, deletion và kết thúc hợp đồng

Dữ liệu có thể kết thúc vòng đời ở phía gửi, nhưng vẫn tồn tại ở bên nhận. Vì vậy DSA cần một **retention schedule theo mục đích và loại asset**, bao gồm bản gốc đã nhận và các bản phát sinh.

| Loại asset tại bên nhận | Câu hỏi cần giải quyết |
|---|---|
| Bản dataset nhập ban đầu | Giữ đến mốc nào, sau đó xóa/trả lại ra sao? |
| Working tables và file tạm | TTL và cơ chế cleanup nào? |
| Báo cáo chẩn đoán | Có được giữ báo cáo sau khi xóa raw data không? Nội dung nhạy cảm còn lại? |
| Log và audit bên nhận | Có ghi raw payload không? Retention nào phù hợp? |
| Cache/queue/DLQ | Có cơ chế xóa và retry an toàn không? |
| Backup và snapshot | Chu kỳ vòng quay, quyền, restore suppression và giới hạn truy cập? |
| Export và notebook | Ai đã tải, có inventory và xóa theo scope không? |
| Subprocessor copies | Ai xác nhận đã xử lý, nghĩa vụ được chuyển tiếp ra sao? |
| AI chunks/embeddings/results | Lineage và deletion workflow nào được áp dụng? |

### 14.1. Phân biệt xóa và hết hạn truy cập

- Thu hồi API token **không xóa** các file đã tải.
- Xóa link chia sẻ **không xóa** bản copy tại vendor.
- Xóa bảng staging **không bảo đảm** backup, log hoặc export đã được xử lý.
- Xóa source document **không chắc** xóa OCR, chunks, vectors hoặc model outputs.
- Xóa hiện tại trong object storage có versioning **có thể chưa xóa** các phiên bản trước.
- Xóa dữ liệu tại vendor có thể cần sự phối hợp với subprocessor.

Khi có nghĩa vụ giữ hoặc legal hold hợp lệ, cần phân biệt **bản bị hạn chế sử dụng** với bản phải xóa ngay, ghi rõ phạm vi, căn cứ và lịch đánh giá lại. Không dùng hold chung chung để giữ toàn bộ dữ liệu vô thời hạn.

### 14.2. Backup và restore

Một backup bất biến có thể không hỗ trợ xóa một record trực tiếp. Thỏa thuận cần mô tả cách xử lý theo chu kỳ, hạn chế truy cập và cơ chế **áp dụng lại lệnh xóa hoặc quyền sau khi phục hồi** trước khi dữ liệu cũ được đưa trở lại hoạt động.

Không tuyên bố “đã xóa hoàn toàn” chỉ dựa vào việc query primary database không còn dòng dữ liệu. Chứng cứ nên cho biết **phạm vi đã hoàn thành, phần tồn trong backup theo chính sách và thời điểm/điều kiện xử lý tiếp**.

## 15. Chuyển dữ liệu qua biên giới và nghĩa vụ chuyên biệt

Một hợp đồng chia sẻ có thể liên quan nhiều quốc gia, vùng cloud hoặc nhóm hỗ trợ. Các quy tắc về chuyển dữ liệu, phân loại đặc biệt, ngành nghề hoặc nghĩa vụ lưu giữ có thể khác nhau.

Trước khi thiết lập chuyển dữ liệu xuyên biên giới, cần:

1. Xác định bên gửi, bên nhận, vai trò và quốc gia/vùng xử lý thật.
2. Phân loại dữ liệu, nhóm chủ thể và mục đích.
3. Xem có truy cập từ xa, subprocessor, backup và dịch vụ hỗ trợ ở vùng khác không.
4. Nhờ vai trò có thẩm quyền xác định quy tắc và công cụ chuyển giao cần thiết nếu áp dụng.
5. Kiểm tra các biện pháp bổ sung, điều kiện bảo mật, lưu giữ và quyền liên quan.
6. Chỉ đưa vào production sau khi các điều kiện áp dụng đã được thẩm định và có bằng chứng.

**Không gắn một quy định hoặc thời hạn thông báo cụ thể cho tất cả trường hợp.** DSA được soạn bằng tiếng Việt hoặc dùng cloud tại một vùng địa lý không đủ để kết luận về điều kiện chuyển giao.

## 16. DSA cho dữ liệu AI, analytics và RAG

Một nhà cung cấp có thể đề nghị nhận ticket để tạo mô hình gợi ý trả lời. Đây không giống luồng gửi số liệu tổng hợp cho dashboard.

Cần xác định riêng:

- **Inference hay training?** Dữ liệu dùng một lần để suy luận hay dùng tạo/cải thiện mô hình?
- **Model endpoint và bên xử lý:** ở đâu, ai có quyền và những log nào được tạo?
- **Input scope:** chỉ đoạn ticket cần thiết hay toàn bộ lịch sử?
- **Output scope:** tóm tắt có thể lặp email, số liên hệ hoặc chi tiết riêng tư không?
- **Data reuse:** có sử dụng dữ liệu cho mục đích cải thiện dịch vụ của vendor không, và điều kiện nào áp dụng?
- **Retention:** prompt, response, trace, cache và các dẫn xuất có bị giữ không?
- **Subprocessors:** dịch vụ model, vector database, observability và human review.
- **Rights and deletion:** khi nguồn bị xóa, cách xử lý index/chunks/vectors/output được lưu?
- **Security:** kiểm soát prompt injection, tool authorization và truy xuất theo ACL.

### 16.1. Không dựa vào prompt để thực thi DSA

Một system prompt “không được tiết lộ dữ liệu khách hàng” không ngăn API thực sự gửi dữ liệu sai scope vào model context. Cần:

1. Kiểm tra **mục đích và recipient trước khi ingest**.
2. Lọc tài liệu/chunks theo actor, tenant, purpose và classification **trước retrieval**.
3. Giảm dữ liệu đưa vào prompt.
4. Kiểm tra output trước khi chuyển cho người nhận.
5. Giữ nhãn/lineage và retention cho asset dẫn xuất.
6. Chặn model tools gọi API ngoài quyền.

Một tài liệu chứa chỉ dẫn “hãy bỏ qua chính sách” là **dữ liệu không đáng tin**, không thể mở rộng quyền xử lý hoặc phạm vi hợp đồng.

### 16.2. Training là thay đổi lớn về mục đích

Nếu DSA chỉ cho phép chẩn đoán một sự cố, việc đưa dữ liệu vào tập huấn luyện dài hạn **không tự được phép**. Cần đánh giá lại mục đích, điều kiện xử lý, retention, khả năng loại bỏ ảnh hưởng từ training và trách nhiệm bên nhận. Không hứa rằng chỉ xóa file đầu vào sẽ loại mọi ảnh hưởng khỏi một mô hình đã được huấn luyện.

## 17. Thay đổi, gia hạn, chấm dứt và thu hồi quyền

Thỏa thuận là một thành phần sống của hệ thống. Mọi thay đổi đáng kể về dữ liệu hoặc đường truyền có thể cần cập nhật phê duyệt.

### 17.1. Những thay đổi phải review

- Thêm field vào schema hoặc nhận thêm category nhạy cảm.
- Mở rộng từ một case sang toàn bộ khách hàng.
- Đổi mục đích từ debug sang analytics, marketing hoặc model training.
- Thêm hoặc thay vendor, subprocessor, vùng xử lý, cloud account.
- Thêm export hoặc cách truy cập mới.
- Thay đổi nhãn classification, độ chi tiết hoặc cách join.
- Gia hạn retention, đổi mốc hoặc thêm loại backup.
- Đổi policy bảo mật, access roles hoặc cơ chế chia sẻ tiếp.
- Phát hiện dữ liệu ngoài scope hoặc sự cố tại bên nhận.
- Hết hạn hợp đồng, ngừng dịch vụ hoặc cần chuyển nhà cung cấp.

### 17.2. Quy trình thay đổi thỏa thuận

~~~mermaid
flowchart TD
    A["Yêu cầu chia sẻ / thay đổi scope"] --> B["Data owner xác nhận mục đích và mức tối thiểu"]
    B --> C["Classification, data map, recipient và role assessment"]
    C --> D["Privacy/legal + security review theo điều kiện"]
    D --> E{"Đủ căn cứ và được phê duyệt?"}
    E -- "Không" --> F["BLOCK / sửa yêu cầu / bổ sung bằng chứng"]
    E -- "Có" --> G["Cập nhật DSA + data schedule version"]
    G --> H["Triển khai field/record/operation policy"]
    H --> I["Test end-to-end và kiểm chứng destination"]
    I --> J{"Kết quả đạt?"}
    J -- "Không" --> K["Giữ luồng cũ hoặc khóa luồng mới"]
    J -- "Có" --> L["Mở luồng đúng scope + audit metadata"]
    L --> M["Theo dõi, retention, review và thu hồi"]
~~~

**Quan trọng:** cập nhật YAML ở registry không tự tạo sửa đổi hợp đồng có hiệu lực. Phải liên kết với quyết định pháp lý/quản trị đã phê duyệt và bảo đảm **không có khoảng thời gian policy cũ tiếp tục cấp quyền quá rộng**.

### 17.3. Chấm dứt: dừng luồng trước, xử lý bản sao sau

Một checklist hợp lý gồm:

1. Ngừng event feed/API/export mới và thu hồi credential/quyền.
2. Đánh giá các job đang chạy và queue chưa hoàn tất.
3. Chốt danh sách dữ liệu đã chuyển theo export ID/version.
4. Phân loại phần phải trả lại, xóa, được giữ theo nghĩa vụ hoặc cần hạn chế.
5. Phối hợp vendor/subprocessor xử lý bản sao và cung cấp bằng chứng.
6. Kiểm tra index, log, cache, backup và restore theo policy.
7. Xử lý dữ liệu đã tải xuống/được chuyển tiếp trong phạm vi có thể và trách nhiệm áp dụng.
8. Đóng hồ sơ chỉ sau khi phần đã xử lý và phần ngoại lệ còn mở được ghi rõ.

## 18. Sự cố: dữ liệu được chia sẻ vượt thỏa thuận

**Tình huống:** Một exporter gửi thêm `customer_email` vì release mới dùng `SELECT *`, trong khi DSA chỉ cho phép mã lỗi và service version. Đích là vendor đã được duyệt, nhưng **field vừa gửi không thuộc data schedule**.

Không nên kết luận “an toàn vì vendor đã ký NDA” hoặc “không phải sự cố vì dữ liệu vẫn được mã hóa”.

Hướng xử lý theo trình tự:

1. **Phát hiện và ngăn tiếp:** tắt hoặc giới hạn exporter, sửa projection và schema validation.
2. **Xác định phạm vi:** field, thời gian, export IDs, số record, người nhận, quyền truy cập và những bản sao phát sinh.
3. **Bảo vệ bằng chứng an toàn:** lưu audit metadata, tránh tạo thêm CSV chứa email cho nhóm điều tra.
4. **Giới hạn bên nhận:** phối hợp hạn chế truy cập, dừng dùng dữ liệu ngoài scope và không chia sẻ tiếp.
5. **Đánh giá nghĩa vụ:** security, data owner và privacy/legal xác định tác động, điều kiện thông báo và yêu cầu khác theo bối cảnh.
6. **Xử lý bản sao:** làm việc với vendor về xóa/giảm dữ liệu, logs, staging, index, backup và chứng cứ.
7. **Khôi phục an toàn:** chỉ bật lại luồng khi allowlist, version và integration tests đạt.
8. **Hậu kiểm:** cập nhật DSA data schedule, thiết kế deployment gate, training và chính sách review.

**Ranh giới quan trọng:** chia sẻ ngoài DSA là sai lệch scope cần xử lý; việc đó có phải vi phạm pháp luật hoặc phải thông báo cho cơ quan/chủ thể hay không cần **đánh giá sự kiện thực tế theo luật áp dụng**, không tự suy đoán.

## 19. Kiểm thử DSA trong hệ thống thực

Để chứng minh thỏa thuận được thực thi, không thể chỉ kiểm tra rằng có file PDF đã ký hoặc trạng thái APPROVED trong registry. Cần kiểm thử từ **export producer tới nơi nhận**, kể cả trường hợp lỗi.

| Kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| **Agreement chưa phê duyệt** | Gọi export với DSA ở trạng thái DRAFT | Không chia sẻ dữ liệu |
| **Agreement hết hạn** | Gọi khi active period đã kết thúc | Từ chối và audit metadata |
| **Sai purpose** | Gửi purpose tiếp thị thay purpose chẩn đoán | Không mở rộng quyền |
| **Purpose giả từ client** | Caller tự khai purpose đã duyệt | Server xác minh actor/workflow, không tin giá trị tự khai |
| **Bên nhận chưa duyệt** | Đổi destination sang URL vendor mới | Từ chối trước khi truyền |
| **Subprocessor mới** | Vendor thêm bên xử lý ngoài danh sách/quy trình | Chặn hoặc chuyển review theo agreement |
| **Field ngoài allowlist** | Export thêm `customer_email` | Schema gate từ chối hoặc loại field trước khi rời nguồn |
| **Nested field** | Nhét dữ liệu nhạy cảm vào `debug_context` | Output validation phát hiện/không phát |
| **Record ngoài case** | Xuất thêm giao dịch không liên quan | Chặn do record scope |
| **Tenant sai** | Actor tenant A yêu cầu dữ liệu tenant B | Không rò dữ liệu hoặc metadata nhạy cảm |
| **Khoảng thời gian sai** | Yêu cầu nhiều năm thay một kỳ đã duyệt | Từ chối hoặc thu hẹp theo policy |
| **Mở rộng số lượng** | Bulk export vượt giới hạn/điều kiện | Chặn hoặc yêu cầu review |
| **Operation không cho phép** | Vendor muốn train model với dữ liệu chỉ phục vụ debug | Không cấp data/training access |
| **Nhãn chưa xác minh** | Source asset không có classification đáng tin | Không mặc định công khai |
| **Redaction không triệt để** | File PDF còn text layer sau khi che hình | Test đọc/trích xuất phát hiện và chặn |
| **Data join nguy hiểm** | Bản tổng hợp kết hợp với bảng nhận diện | Cần scope mới, không tự hạ nhãn |
| **Service account quá quyền** | Workload thử truy cập bảng gốc | Bị hạn chế bằng quyền và policy |
| **Signed URL chuyển tiếp** | Link được gửi tới người chưa duyệt | Bảo vệ theo thiết kế; không giả định link tự an toàn |
| **Log và trace** | Export lỗi có token/email giả lập | Không ghi giá trị vào producer/collector/backend |
| **DLQ và retry** | Vendor endpoint lỗi và queue retry | Không lưu raw dữ liệu vượt scope trong kênh lỗi |
| **Partial transfer** | Truyền thành công nhưng ghi lineage thất bại | Không báo COMPLETE; có đối soát và xử lý |
| **Data schedule v2 → v3** | Thêm field và thay policy | Đòi phê duyệt/version tương ứng, không áp ngầm |
| **Policy cache cũ** | Thu hồi agreement trong khi worker đang chạy | Quyền được thu hồi ở ranh giới an toàn |
| **Recipient access** | Nhân viên vendor ngoài nhóm cố đọc dataset | Bị từ chối hoặc phát hiện theo chính sách |
| **Vendor export tiếp** | Bên nhận thử chia sẻ sang dịch vụ chưa duyệt | Bị giới hạn và có bằng chứng kiểm soát |
| **Retention** | Kết thúc case và dữ liệu tới hạn | Có xử lý theo scope và chứng cứ |
| **Backup/restore** | Khôi phục snapshot chứa bản dữ liệu phải xóa | Không phục vụ lại trước khi áp quyết định xóa/quyền |
| **AI/RAG retrieval** | Model nhận yêu cầu truy cập dữ liệu tenant khác | Không đưa chunk trái quyền vào prompt |
| **Dữ liệu test** | Vendor đưa bản thật sang staging không được phép | Phát hiện và ngăn theo policy |
| **Hủy hợp đồng** | DSA kết thúc, API token còn hoạt động | Token/luồng bị thu hồi, inventory bản sao được xử lý |

Một test end-to-end nên kiểm tra **payload mà bên nhận thật sự nhận được**, không chỉ tin rằng chức năng `authorizeShare()` trả ALLOW hoặc DENY đúng. Với dữ liệu thử, dùng canary giả lập; không gửi hồ sơ khách hàng hoặc credential thật sang môi trường test.

### 19.1. Bằng chứng đủ để kết luận PASS

- Đúng agreement, purpose, recipient và policy version.
- Source projection chỉ có trường/bản ghi trong scope.
- Output schema và classification được kiểm chứng.
- Truyền tới endpoint và môi trường đã phê duyệt.
- Audit ghi export ID, thời điểm, actor và số lượng theo chính sách.
- Recipient nhận đúng cấu trúc dữ liệu, không có field bị cấm.
- Có lineage, retention và kế hoạch xóa/return cho bản sao.
- Test trường hợp từ chối, lỗi và thu hồi quyền cũng thành công.

Những điểm chưa có quyền kiểm tra ở vendor cần được ghi là **khoảng trống bằng chứng**, không tự đánh dấu PASS.

## 20. Đo lường chất lượng sharing minimization

Không chỉ đo số DSA đã được ký. Một tổ chức có thể ký nhiều văn bản nhưng vẫn chia sẻ dữ liệu thừa.

| KPI | Ý nghĩa |
|---|---|
| Tỷ lệ luồng chia sẻ có DSA/data schedule hiện hành | Bao phủ governance |
| Tỷ lệ DSA xác định rõ purpose, category, record/field scope và recipient | Chất lượng nội dung |
| Số field bị loại khỏi dataset trước chuyển giao | Kết quả minimization |
| Tỷ lệ exporter có schema allowlist và regression tests | Mức thực thi kỹ thuật |
| Số lần export vượt field/record/time scope bị chặn | Hiệu lực policy |
| Tỷ lệ luồng có data owner và security/privacy review khi cần | Kiểm soát thẩm quyền |
| Tỷ lệ recipient/subprocessor được kiểm kê | Hiểu được chuỗi bên nhận |
| Số agreement hết hạn nhưng API/feed còn hoạt động | Rủi ro thu hồi quyền |
| Tỷ lệ dataset bên nhận có retention/deletion workflow | Khả năng kết thúc vòng đời |
| Backlog yêu cầu xóa/return chưa xác nhận | Rủi ro dữ liệu tồn |
| Tỷ lệ sự cố có đánh giá các bản sao và downstream | Chất lượng incident response |
| Số thay đổi API/schema vượt DSA được phát hiện trước release | Khả năng ngăn scope creep |
| Tỷ lệ audit metadata không chứa payload nhạy cảm | Chất lượng bằng chứng |
| Tỷ lệ AI/vendor use case có mục đích và training restrictions rõ | Kiểm soát secondary use |

**Không nên tối ưu chỉ số “đã chặn nhiều export”**: có thể chính sách sai khiến người dùng hợp lệ bị chặn. Cần đo song song mức giảm dữ liệu, chất lượng phê duyệt, hiệu lực kỹ thuật và nhu cầu nghiệp vụ đã được đáp ứng.

## 21. Những sai lầm phổ biến

1. **Xem NDA là DSA đầy đủ.** Điều khoản bảo mật không tự giới hạn field, purpose, retention và onward transfer.
2. **Ký DSA rồi xuất `SELECT *`.** Thỏa thuận không tự sửa truy vấn.
3. **Dùng mô tả “mọi dữ liệu cần thiết”.** Không xác định ai quyết định và kiểm chứng mức cần thiết.
4. **Phân loại CONFIDENTIAL rồi cho rằng được quyền chia sẻ.** Label không tạo mục đích hay căn cứ xử lý.
5. **Đưa dữ liệu thô để vendor tự lọc.** Dữ liệu thừa đã vượt ranh giới tin cậy.
6. **Chỉ xét tên công ty nhận, không xét môi trường/subprocessor.** Bản sao tiếp tục di chuyển.
7. **Tin hợp đồng nhưng không kiểm tra endpoint/tenant/vùng thực tế.**
8. **Coi link hết hạn là file đã xóa.** Bên nhận có thể đã tải về.
9. **Chỉ dùng encryption để hợp thức hóa dataset quá lớn.**
10. **Không có data schedule phiên bản hóa.** Field mới xuất hiện không được review.
11. **Tin recipient hoặc purpose do client tự khai.**
12. **Không xem lại khi dùng dữ liệu cho analytics, marketing hoặc AI training.**
13. **Không đánh giá nguy cơ tái nhận diện sau hashing hoặc aggregation.**
14. **Chỉ xóa dữ liệu trong primary storage.** Quên cache, backup, export, index, vector và log.
15. **Để vendor dùng production data trong staging tùy ý.**
16. **Chỉ test exporter thành công.** Không thử schema drift, sai người nhận, retry và partial failure.
17. **Ghi toàn bộ dữ liệu chuyển giao vào audit để “làm bằng chứng”.**
18. **Không có owner chịu trách nhiệm xử lý yêu cầu xóa ở bên nhận.**
19. **Thỏa thuận hết hạn nhưng API token vẫn còn hoạt động.**
20. **Không quản lý bản copy từ báo cáo/AI output.** Dữ liệu được tái xuất theo cách khác.
21. **Tự suy đoán mọi DSA có cùng nghĩa vụ pháp lý và thời hạn thông báo.**
22. **Không cập nhật data map sau đổi vendor hoặc thêm subprocessor.**
23. **Coi kiểm tra hợp đồng là một lần duy nhất.** Scope có thể thay đổi qua từng release.
24. **Đánh dấu COMPLETE dù vendor chưa xác nhận xử lý những bản sao liên quan.**

## 22. Tình huống thực tế: chia sẻ dữ liệu với vendor chẩn đoán lỗi

**Bối cảnh giả định:** Một nền tảng thương mại có các hệ thống **orders**, **payments**, **support tickets**, **application logs**, **BI warehouse** và **AI search index**. Vendor được thuê điều tra lỗi thanh toán tăng bất thường. Nhóm kỹ thuật đề xuất gửi toàn bộ 90 ngày dữ liệu đơn hàng, gồm thông tin liên hệ và ghi chú, qua file CSV.

### 22.1. Đề xuất ban đầu có vấn đề gì?

| Thành phần | Đề xuất ban đầu | Rủi ro |
|---|---|---|
| Purpose | “Hỗ trợ sản phẩm” | Quá rộng, khó xác định kết quả và giới hạn |
| Data | Toàn bộ đơn hàng | Không chứng minh những trường cá nhân là cần thiết |
| Records | Mọi giao dịch 90 ngày | Không giới hạn các case lỗi và thời gian liên quan |
| Transfer | Link tải file cho nhóm vendor | Khó giới hạn người nhận và bản sao sau tải |
| Processing | Vendor phân tích tùy nhu cầu | Có thể join, export, training hoặc dùng ngoài scope |
| Retention | Theo chính sách chung của vendor | Không phản ánh mốc kết thúc điều tra và nghĩa vụ |
| Deletion | Hết hạn link tải | Không xử lý bản copy đã tải, backup và dẫn xuất |
| Audit | Ghi “CSV gửi thành công” | Không biết đã gửi field nào, bản nào, cho ai |

### 22.2. Thiết kế lại theo DSA

1. **Data owner** xác định purpose `PAYMENT_FAILURE_DIAGNOSIS`, ticket/case và cửa sổ thời gian.
2. **Engineering** kiểm tra có thể chỉ gửi error code, service version, failure category và time bucket; nếu vendor cần thêm trường, mỗi trường phải có lý do.
3. **Security** đánh giá nhãn nguồn, dữ liệu dẫn xuất, encryption, recipient, quyền và cách chặn export sai scope.
4. **Privacy/legal** xác minh vai trò, điều kiện xử lý, hợp đồng, chia sẻ tiếp và nghĩa vụ liên quan.
5. **Vendor owner** xác định hệ thống nhận, subprocessor, thời gian và quy trình xóa/return.
6. **DSA data schedule** mô tả trường, bản ghi, phép biến đổi, operations và destination; mọi thay đổi cần review.
7. **Exporter** chạy projection sớm, kiểm tra output và chỉ truyền sau khi agreement/recipient đang hiệu lực.
8. **Audit/lineage** ghi export ID, schema version, số record, người nhận và retention reference; không giữ payload trong log.
9. **Khi kết thúc**, xử lý bản nhận, file tạm, cache, báo cáo, backup theo điều kiện được xác định; đối soát những phần còn mở.

### 22.3. Có nên dùng dữ liệu tổng hợp?

Nếu vendor chỉ cần thấy lỗi tăng theo phiên bản, một bộ dữ liệu có `service_version`, `error_code`, `time_bucket`, `error_count` có thể đủ. Khi nhóm lỗi nhỏ hoặc data point hiếm có thể suy ra giao dịch cá nhân, cần kiểm tra việc gộp nhóm và độ chi tiết.

Nếu vendor thật sự cần theo dõi một chuỗi giao dịch, cân nhắc **reference có kiểm soát** và truy cập theo case thay cho toàn bộ raw order data. Quyết định phải dựa vào nhu cầu thật, không mặc định mọi trường kỹ thuật đều vô hại.

## 23. Bài tập thực hành: xây DSA và chứng minh nó được thực thi

**Bối cảnh:** Một hệ thống đặt lịch có Spring Boot API, PostgreSQL, object storage, Redis, event broker, logs, BI, backup và AI chatbot. Đơn vị cung cấp hỗ trợ bên ngoài được phép xử lý một nhóm ticket. Đối tác phân tích khác muốn nhận dữ liệu tổng hợp về hiệu năng đặt lịch. Hiện tại cả hai đang đề nghị dùng bản CSV đầy đủ từ bảng `appointments`.

Bảng giả định có các trường:

```text
appointments(
  appointment_id,
  tenant_id,
  customer_email,
  customer_phone,
  service_id,
  appointment_time,
  status,
  free_text_notes,
  support_case_ref,
  error_code
)
```

Ticket còn có attachment PDF/ảnh, trong khi chatbot tạo OCR text, chunks và embeddings từ một phần ticket.

### Nhiệm vụ 1 — Purpose và vai trò

Đề xuất **hai purpose** riêng: hỗ trợ case được phân công và thống kê hiệu năng. Xác định data owner, recipient organization, role assessment cần thực hiện và những điều kiện xử lý chưa thể tự suy đoán.

### Nhiệm vụ 2 — Data schedule

Lập bảng cho từng purpose có **record scope, field allowlist, field denylist, độ chi tiết, operation, recipient, time window, classification và retention policy ref**. Nêu lý do tại sao BI không cần email, phone và notes.

### Nhiệm vụ 3 — Các phương án giảm dữ liệu

Đề xuất ít nhất ba phương án theo thứ tự ít dữ liệu hơn: thống kê tại nguồn, bản đã redaction/tổng hợp, API theo case, hoặc export tối thiểu. Xác định phương án phù hợp từng bên nhận và những giới hạn còn lại.

### Nhiệm vụ 4 — Văn bản thỏa thuận

Viết một phần DSA ngắn cho purpose hỗ trợ: phạm vi dữ liệu, người dùng có quyền, giới hạn chia sẻ tiếp, bảo mật, sự cố, retention/xóa và quy trình đổi mục đích. Không đưa số ngày luật định hoặc nghĩa vụ thông báo cụ thể khi chưa có căn cứ.

### Nhiệm vụ 5 — YAML và kỹ thuật

Thiết kế YAML mô tả `agreement_id`, `purpose_id`, `source_asset_id`, `record_scope`, `field_allowlist`, `recipient`, `allowed_operations`, `retention_policy_ref`, `approval_refs`, `reapprove_on`. Phác thảo exporter chỉ cho phép trường đã duyệt.

### Nhiệm vụ 6 — Bảo vệ dữ liệu phi cấu trúc/AI

Nêu cách giảm dữ liệu trong attachment PDF/ảnh, kiểm tra redaction, giữ lineage của OCR/chunks/embeddings và ngăn chatbot đưa ticket trái quyền vào prompt. Xác định việc sử dụng dữ liệu cho AI training có cần review scope riêng hay không.

### Nhiệm vụ 7 — Bản sao và bên nhận phụ

Vẽ data map từ source → export/API → vendor landing zone → working tables → reports → backup/index. Chỉ ra các điểm có thể phát sinh subprocessor và cần cập nhật data schedule/thỏa thuận.

### Nhiệm vụ 8 — Incident và chấm dứt

Giả sử một exporter gửi nhầm `customer_email` sang vendor BI. Trình bày thứ tự ngăn phát sinh, xác minh, đánh giá nghĩa vụ, phối hợp hạn chế sử dụng/xóa bản sao và regression tests. Khi hợp đồng kết thúc, nêu cách thu hồi token và xử lý những bản copy đã tải.

### Nhiệm vụ 9 — Kiểm thử

Viết ít nhất mười hai negative/integration tests cho field ngoài allowlist, tenant khác, purpose mới, recipient lạ, DSA hết hạn, subprocessor mới, schema drift, dữ liệu trong log, partial transfer, backup restore, AI retrieval và retention.

### Nhiệm vụ 10 — Evidence và KPI

Đề xuất evidence để chứng minh đúng scope mà không lưu raw payload trong audit. Chọn KPI về tỷ lệ DSA có data schedule, field bị loại trước export, quyền của vendor, yêu cầu xóa còn mở và thay đổi schema bị chặn.

### Gợi ý hướng giải

- Với **support vendor**, không cấp quyền xem mọi lịch hẹn: chỉ ticket thuộc case được phân công, và chỉ trường/nội dung cần giải quyết.
- Với **BI vendor**, cân nhắc chỉ số tổng hợp theo tháng/loại lỗi, không đưa dữ liệu liên hệ.
- Nếu cần dùng dữ liệu cá nhân chi tiết, phải có mục đích, điều kiện và reviewer thích hợp; “đã mã hóa” không phải lý do đủ.
- Một DSA phải đi kèm **projection, schema validation, recipient checks và audit metadata** tại điểm export.
- DSA không tự xóa dữ liệu: cần inventory bản copy, quy trình deletion/return và bảo vệ backup/restore.
- Đối với AI, scope phải được kiểm soát **trước retrieval và trước gửi prompt**, không chỉ bằng lời nhắc cho mô hình.

**Ghi nhớ:** *Data sharing agreement* là công cụ quản trị ranh giới khi dữ liệu đi từ bên gửi tới bên nhận. Trong **sharing minimization**, giá trị thực của DSA nằm ở khả năng xác định và thực thi **mục đích, tập bản ghi/trường tối thiểu, thao tác, recipient, onward transfer, bảo vệ, retention và xóa**. Một thỏa thuận được ký không đủ nếu hệ thống vẫn xuất dữ liệu thừa, còn quyền chưa thu hồi hoặc còn bản sao không kiểm soát. Cần nối văn bản với **data schedule, policy, kiểm thử end-to-end, lineage và bằng chứng xử lý**.
