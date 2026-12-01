# Human-in-the-loop

## 1. Human-in-the-loop trong phân loại dữ liệu là gì?

**Human-in-the-loop (HITL)** là cơ chế đưa con người có thẩm quyền vào những điểm quyết định của quy trình phân loại tự động: xác minh kết quả chưa chắc chắn, đánh giá những trường hợp nhạy cảm hoặc có tác động lớn, xử lý bất đồng và phản hồi để nâng chất lượng hệ thống. HITL không có nghĩa **mỗi tài liệu đều phải đọc thủ công**; thay vào đó, con người tham gia ở những nơi việc tự động ra quyết định có thể dẫn đến mất an toàn, dùng sai mục đích hoặc hạ nhãn thiếu căn cứ.

Ví dụ, một công cụ quét PDF đề xuất nhãn **INTERNAL** vì tài liệu có vẻ là hướng dẫn nội bộ. Nhưng tiêu đề có tên dự án chưa công bố và phần phụ lục chứa số liên hệ khách hàng. Nếu cho phép xuất bản tự động theo kết quả đầu tiên, hệ thống có thể làm lộ thông tin. HITL cho phép **giữ trạng thái chờ kiểm tra**, đưa tài liệu tới người được phép xem, ghi nhận quyết định và chỉ mở quyền khi những điều kiện cần thiết đã được xác minh.

Bài **“Human-in-the-loop”** thuộc chương **Phân loại tự động** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại, tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm tới xác định mục đích và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. HITL là cơ chế **nối đề xuất của công cụ với trách nhiệm phê duyệt, thực thi và kiểm chứng**.

Sau bài học, người học có thể:

1. Phân biệt **dự đoán của công cụ**, **đề xuất nhãn**, **nhãn được phê duyệt** và **quyết định truy cập thực tế**.
2. Xác định trường hợp được xử lý tự động, trường hợp bắt buộc rà soát và trường hợp phải từ chối hoặc cách ly.
3. Thiết kế luồng phân công reviewer có quyền tối thiểu, xử lý bất đồng, leo thang và lưu bằng chứng.
4. Đánh giá chất lượng phân loại bằng precision, recall, false negative, kiểm toán mẫu và độ ổn định theo nhóm tài sản.
5. Giữ thông tin nhạy cảm khỏi ticket, log, tập huấn luyện, bản sao và môi trường kiểm thử ngoài phạm vi.
6. Đảm bảo quyết định gắn nhãn được lan truyền tới API, search, BI, message, cache, backup, retention và xóa.

## 2. Thuật ngữ và ranh giới trách nhiệm

| Thuật ngữ | Ý nghĩa | Có phải quyết định cuối cùng? |
| --- | --- | --- |
| **Classification taxonomy** | Danh mục nhãn và tiêu chí, ví dụ PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Chính sách nền, không phải nhãn của từng tệp |
| **Category tag** | Dấu hiệu loại dữ liệu: personal_contact, health_context, secret, financial | Chỉ hỗ trợ đánh giá; có thể cần quy tắc riêng |
| **Detector/rule/model** | Bộ dò theo biểu thức, schema, DLP, OCR, mô hình ngôn ngữ hoặc phân loại thống kê | Không; có thể nhầm và bỏ sót |
| **Prediction** | Nhãn hoặc category dự đoán kèm dấu hiệu và độ tin cậy | Không; phải xét chính sách và ngữ cảnh |
| **Proposed label** | Nhãn đề xuất sau khi tổng hợp tín hiệu | Chưa chắc được phép dùng để giảm quyền |
| **Approved label** | Nhãn có hiệu lực theo policy hoặc sau quyết định của người được ủy quyền | Có hiệu lực trong phạm vi, phiên bản và thời hạn xác định |
| **Review-required** | Trạng thái chưa đủ căn cứ hoặc có tình huống rủi ro | Không phải một nhãn có thể coi là Public |
| **Policy enforcement** | Thực thi quyền, giới hạn trường, người nhận và retention dựa trên quyết định tin cậy | Phải kiểm tra cả danh tính, purpose và record scope |
| **Human reviewer** | Người rà soát được chỉ định và có quyền xem phạm vi phù hợp | Có quyền trong thẩm quyền được giao, không phải mọi quyền |
| **Data owner** | Vai trò chịu trách nhiệm quản trị tài sản và phê duyệt phạm vi sử dụng trong quyền hạn | Không thay thế căn cứ xử lý hoặc thẩm quyền pháp lý khác |

Nên lưu **proposed label** và **approved label** riêng biệt. Nếu công cụ dự đoán INTERNAL nhưng nhãn đã được data owner phê duyệt là RESTRICTED, việc chạy lại mô hình **không được tự hạ nhãn**. Nếu phát hiện tín hiệu cho thấy cần mức cao hơn, hệ thống có thể **nâng mức bảo vệ tạm thời hoặc chặn chia sẻ** theo chính sách và chuyển xử lý chính thức.

### 2.1. Ba tầng quyết định

**Tầng 1 – Phân loại:** tài sản chứa thông tin gì và hậu quả nếu bị lộ, sai lệch hoặc mất? **Tầng 2 – Điều kiện xử lý:** mục đích đã rõ, có sự cần thiết và được phép theo chính sách, hợp đồng, quy định áp dụng không? **Tầng 3 – Quyền tại thời điểm sử dụng:** người hoặc dịch vụ hiện tại được phép xem trường, bản ghi hoặc message nào?

HITL ở tầng phân loại giúp đưa ra **nhãn đáng tin**, nhưng **không thay thế** tầng 2 và 3. Nhãn CONFIDENTIAL không tự cấp quyền truy cập; chữ ký của data owner không tự tạo căn cứ xử lý hợp lệ; sự đồng ý của một cá nhân (khi áp dụng) không tự làm dữ liệu bớt nhạy cảm.

## 3. Vì sao không thể chỉ dựa vào tự động hóa?

Mỗi phương pháp có thế mạnh và kiểu sai sót riêng:

| Phương pháp | Thế mạnh | Điểm yếu cần người giám sát |
| --- | --- | --- |
| **Quy tắc theo schema** | Dễ giải thích, nhanh, áp dụng nhất quán cho cột đã biết | Bỏ sót thông tin nhạy cảm dán vào trường ghi chú hoặc file |
| **Pattern/regex** | Nhận diện số định danh hoặc cấu trúc có mẫu | False positive với mã giả; false negative khi định dạng khác |
| **Metadata và nguồn gốc** | Biết người tạo, ứng dụng, folder, nhãn nguồn, người nhận | Tên tệp/tag có thể sai, bị giả hoặc chưa cập nhật |
| **OCR/transcript** | Đưa nội dung ảnh và âm thanh vào phạm vi phát hiện | Bỏ sót bản scan kém, sai ngôn ngữ, nội dung bị che |
| **Mô hình ML/NLP/LLM** | Phát hiện ngữ cảnh, câu diễn đạt linh hoạt và dữ liệu suy luận | Sai do mơ hồ, thay đổi dữ liệu, prompt injection hoặc tự tin không phù hợp |
| **Người rà soát** | Hiểu mục đích và tác động, xử lý ngoại lệ khó | Có thể thiếu nhất quán, mệt mỏi, thiếu ngữ cảnh hoặc cấp quyền sai |

**False negative** nguy hiểm khi một tài liệu RESTRICTED bị gắn nhãn PUBLIC và trở nên có thể tải công khai. **False positive** cũng có chi phí: tài liệu thực sự công khai bị khóa, gây chậm nghiệp vụ hoặc làm quá tải hàng đợi rà soát. HITL phải cân đối cả hai, nhưng trọng số phụ thuộc hậu quả và nơi dữ liệu sắp được đưa đến.

Ví dụ, một kết quả quét không phát hiện dữ liệu cá nhân **không chứng minh dữ liệu không có thông tin cá nhân**. Nếu parser chưa đọc phần attachment hoặc OCR thất bại, phải lưu trạng thái **không kiểm tra được**, thay vì coi là kết quả âm tính đáng tin.

### 3.1. Những điều detector thường không tự biết

- Một số điện thoại trong tài liệu là **số liên hệ khách hàng**, hotline đã công khai hay dữ liệu giả cho test?
- Một bản PDF chứa thông tin sức khỏe được gửi cho nhóm chuyên môn có quyền hay được chuẩn bị để đăng công khai?
- Một bảng thống kê đã loại tên nhưng **nhóm quá nhỏ** có thể suy ra một cá nhân không?
- Tài liệu có **phụ lục ẩn, revision, comment, ảnh chụp thông tin** hoặc liên kết ngoài không?
- Mục đích xử lý, căn cứ/điều kiện xử lý và quyền chia sẻ đã được xác minh bởi bên có thẩm quyền chưa?

Những câu hỏi này cần đối chiếu inventory, lineage, data owner, business necessity và nguồn chứng cứ; mô hình đơn thuần không có đủ bối cảnh để phê duyệt tất cả.

## 4. Các dạng Human-in-the-loop

| Mô hình | Khi nào dùng | Lưu ý |
| --- | --- | --- |
| **Review trước hành động (pre-action)** | Trước khi xuất bản, chia sẻ ngoài hoặc hạ nhãn với hậu quả lớn | Chặn luồng đến khi có quyết định đủ điều kiện |
| **Review theo ngoại lệ (exception-based)** | Mẫu trái chính sách, classifier bất đồng, không đọc được tệp | Cần điều kiện phát hiện và queue cách ly an toàn |
| **Kiểm tra mẫu (sampling/post-decision audit)** | Quy tắc ổn định, tác động thấp, lưu lượng lớn | Nếu phát hiện sai phải sửa toàn bộ phạm vi liên quan, không chỉ mẫu |
| **Hai người duyệt (four-eyes)** | Hạ nhãn dữ liệu rất nhạy cảm hoặc phát hành cho công chúng | Hai reviewer phải độc lập theo chính sách, không chỉ hai lần click |
| **Phân xử (adjudication)** | Hai reviewer hoặc model và reviewer kết luận khác nhau | Có người có thẩm quyền chốt, lý do và bằng chứng |
| **Active learning/feedback** | Muốn chọn mẫu khó để cải thiện detector | Dữ liệu dùng cho học lại phải được phép và giảm dữ liệu |

**Human-on-the-loop** thường dùng để chỉ giám sát hoạt động của hệ thống tự động thay vì xét từng quyết định. Trong thực tế có nhiều cách đặt tên; quan trọng hơn là xác định **điểm nào con người bắt buộc can thiệp, có quyền dừng hay sửa quyết định và bằng chứng nào được ghi lại**.

## 5. Kiến trúc phân loại tự động có vòng rà soát

Một pipeline nên bắt đầu từ **nguồn tin cậy và chính sách**, thực hiện phân loại tự động, phân luồng theo rủi ro rồi mới chuyển nhãn thành quyền truy cập:

~~~mermaid
flowchart TD
    A[Data inventory: owner, purpose, nhãn nguồn] --> B[Tiếp nhận đối tượng và xác thực nguồn]
    B --> C[Extractor giới hạn quyền, schema/OCR/metadata]
    C --> D[Rule, DLP, model đề xuất nhãn và category]
    D --> E[Policy engine đánh giá hậu quả, độ tin cậy, thay đổi]
    E --> F{Có trường hợp bị cấm hoặc không đủ điều kiện?}
    F -->|Có| G[Chặn chia sẻ, cách ly và chuyển đúng thẩm quyền]
    F -->|Không| H{Có thể quyết định tự động theo policy?}
    H -->|Không| I[Hàng đợi review với quyền tối thiểu]
    I --> J[Reviewer kiểm tra bằng chứng, mục đích, nguồn]
    J --> K{Quyết định có đủ thẩm quyền?}
    K -->|Không| L[Leo thang hoặc yêu cầu bổ sung]
    L --> I
    K -->|Có| M[Approved label, điều kiện và phiên bản]
    H -->|Có| N[Áp dụng policy tự động đã phê duyệt]
    N --> M
    M --> O[Thực thi quyền, masking, retention, sharing]
    O --> P[Đồng bộ nhãn tới bản sao và dữ liệu dẫn xuất]
    P --> Q[Kiểm thử, giám sát, kiểm toán mẫu và feedback]
    Q -->|Thay nguồn, purpose, policy hoặc model| D
~~~

Sơ đồ **không nói rằng mọi detector phải đọc toàn bộ dữ liệu thô**. Thiết kế nên dùng những tín hiệu tối thiểu đủ phân loại; có thể quét tại nguồn, chỉ chuyển dấu hiệu/category hoặc trích đoạn đã giảm nhạy cảm. Với dữ liệu đặc biệt, cần xác minh điều kiện xử lý trước khi chuyển sang công cụ hoặc reviewer mới.

### 5.1. Điểm fail-closed

Đối với luồng đòi nhãn đã phê duyệt, các trường hợp **thiếu nhãn, policy không tìm thấy, sai schema, extractor lỗi, quyền reviewer hết hạn hoặc nhãn mâu thuẫn** không được tự rơi về PUBLIC. Hệ thống có thể:

1. Từ chối xuất ngoài hoặc truy cập không đủ quyền.
2. Đặt trạng thái **REVIEW_REQUIRED** và bảo vệ tạm theo mức thận trọng.
3. Gửi vào quarantine có TTL, quyền hạn chế và quy trình xử lý.
4. Trả mã lỗi hoặc mã tham chiếu không chứa dữ liệu nhạy cảm.

Để không gây gián đoạn vô hạn, phải có **chủ sở hữu queue, thời hạn xử lý và phương án leo thang**. Nhưng việc trễ SLA không biến một quyết định thiếu căn cứ thành hợp lệ.

## 6. Ma trận phân luồng review theo rủi ro

Không nên dùng **một ngưỡng confidence chung** cho mọi nhãn và mọi hành động. Mức độ chắc chắn của model, tác động nếu sai, nguồn gốc nhãn và hành động sắp thực hiện là các trục khác nhau.

| Tình huống | Hậu quả nếu sai | Hành động gợi ý |
| --- | --- | --- |
| Tài liệu công khai đã có nhãn được duyệt, nội dung không đổi, không thêm metadata | Thấp trong phạm vi đã kiểm chứng | Có thể tự duy trì nhãn với kiểm toán mẫu |
| Message từ tài sản Mật, chuẩn bị chuyển cho consumer đã duyệt | Có thể lộ hoặc mở rộng bản sao | Giữ nhãn nguồn, kiểm tra policy, schema và bên nhận |
| Classifier đề xuất **nâng** từ Internal lên Confidential vì phát hiện PII | Tiết lộ nếu bỏ qua | Bảo vệ tạm ở mức cao hơn, rà soát khi cần và ghi nguyên nhân |
| Classifier đề xuất **hạ** từ Restricted xuống Public | Rất lớn nếu hạ sai | Bắt buộc kiểm tra phép biến đổi, phê duyệt của cấp phù hợp |
| File OCR thất bại hoặc attachment mã hóa | Chưa thể định lượng đầy đủ | Không mặc định sạch; giữ hạn chế, bổ sung kiểm tra |
| Tài liệu chứa secret có thể đang hoạt động | Có thể dẫn tới truy cập trái phép | Chặn phát tán, chuyển xử lý bảo mật/credential |
| Tập thống kê từ nhiều nguồn nhạy cảm, nhóm rất nhỏ | Rủi ro suy luận/tái nhận dạng | Review về nguồn, mục đích, độ chi tiết và bên nhận |
| Gửi dataset sang nhà cung cấp mới hoặc mục đích AI mới | Ranh giới xử lý thay đổi | Rà soát điều kiện, owner, hợp đồng, retention trước khi gửi |
| Mẫu thông thường có tín hiệu ổn định nhưng confidence thấp | Tùy nhãn và nơi chia sẻ | Review ưu tiên theo tác động, dùng kiểm toán/triage |

### 6.1. Confidence chỉ là một tín hiệu

Giả sử công cụ trả xác suất/điểm tin cậy 0,96 rằng một file thuộc INTERNAL. Không thể khẳng định còn 4% rủi ro và tự cho công bố. Confidence có thể **chưa được hiệu chuẩn**; dữ liệu mới, ngôn ngữ khác, scan kém hay tài liệu hỗn hợp khiến chất lượng khác tập kiểm thử.

Nếu đặt ngưỡng tự động, phải **đo trên dữ liệu đánh giá đại diện** và hiệu chỉnh theo nhóm nội dung, loại lỗi và hậu quả. Ngưỡng ví dụ như 0,90 chỉ là thông số giả định; không có ngưỡng “an toàn mặc định” cho mọi doanh nghiệp hoặc nhóm dữ liệu.

### 6.2. Tính cấp bách không tự tạo quyền

Một request khẩn cấp cần phục hồi dịch vụ có thể được phân vào quy trình **break-glass** do tổ chức quy định, với người có thẩm quyền, giới hạn trường/thời gian, audit và hậu kiểm. Không thể bỏ qua điều kiện xử lý bắt buộc chỉ vì tài liệu cần được phân loại nhanh.

## 7. Thiết kế công việc cho human reviewer

Reviewer phải có **đủ ngữ cảnh để ra quyết định** nhưng không nhất thiết được xem mọi dữ liệu gốc. Một giao diện review tốt hiển thị ít nhất:

| Thông tin | Mục đích | Cách giảm phơi lộ |
| --- | --- | --- |
| Asset ID, version, hash/nguồn tham chiếu | Định danh đúng đối tượng và phiên bản | Dùng mã opaque, không lấy tên khách hàng làm ID |
| Nhãn hiện tại và nhãn đề xuất | Biết chiều nâng/hạ và mức thay đổi | Không tự áp nhãn đề xuất khi chưa duyệt |
| Category, tín hiệu và lỗi kiểm tra | Biết tại sao bị chuyển review | Ưu tiên mã quy tắc thay cho đoạn PII trong dashboard |
| Mục đích và bên nhận | Đánh giá hậu quả của quyết định | Hiển thị chính xác use case, scope, thay đổi dự kiến |
| Trường/đoạn chứng cứ phù hợp | Kiểm tra case khó | Masking/partial reveal theo quyền, hạn chế xem toàn tài liệu |
| Nhãn nguồn và lineage | Kiểm tra kế thừa, dữ liệu dẫn xuất | Liên kết tới catalog đã phân quyền |
| Quyết định được phép | Approve, nâng, yêu cầu sửa, từ chối, chuyển cấp | Ánh xạ với thẩm quyền; không có nút tự do vượt policy |
| Lý do, điều kiện, hiệu lực | Truy vết và tái xác minh | Form ngắn có mã lý do, không bắt dán lại nội dung nhạy cảm |

### 7.1. Least privilege cho người rà soát

- Xác thực và kiểm tra **vai trò, miền dữ liệu, tenant, mức nhạy cảm và mục đích review**.
- Chỉ phân công reviewer có thẩm quyền tương ứng; không mở toàn bộ ticket cho mọi người trong đội vận hành.
- Ưu tiên hiển thị **đặc trưng và đoạn đã che**, chỉ mở nội dung gốc khi đủ điều kiện.
- Tránh tự lưu screenshot, tải file hoặc copy dữ liệu nhạy cảm vào ghi chú bên ngoài.
- Ghi audit với **ai, khi nào, asset nào, phiên bản nào, hành động gì**; không log trọn payload.
- Cấp quyền tạm thời nếu cần, thu hồi khi hoàn tất; có quy tắc xử lý khi reviewer chuyển bộ phận hoặc rời tổ chức.

**Một người reviewer nhìn thấy mẫu dữ liệu cá nhân cũng là một hoạt động xử lý**. Cần có purpose và quyền phù hợp; nếu phải gửi tài liệu tới nhà cung cấp đánh giá nhãn bên ngoài, đó là một bên nhận mới cần xem xét riêng.

### 7.2. Chống thiên lệch và reviewer fatigue

Nếu giao diện hiện nhãn do model đề xuất trước, reviewer có thể bị **neo nhận định** (automation bias), chỉ đồng ý mà không xem bằng chứng. Với các loại case quan trọng, có thể cho reviewer đánh giá độc lập trước khi xem dự đoán, yêu cầu lý do hoặc dùng hai người rà soát. Nên đo **tỷ lệ sửa nhãn**, thời gian đọc, mức bất đồng giữa reviewer và kết quả audit để phát hiện review mang tính hình thức.

Số lượng ticket lớn không chỉ là vấn đề năng suất; nó có thể làm giảm độ chính xác. Phân luồng theo mức nguy hiểm, giới hạn khối lượng phù hợp và cải thiện quy tắc phát hiện false positive là một phần của bảo vệ dữ liệu.

## 8. Quy trình quyết định từ đầu đến cuối

### Bước 1 – Tiếp nhận và xác định nguồn

Nhận diện data asset, owner, purpose, bên nhận dự kiến, định dạng, version và điểm lưu. Đối chiếu **nhãn gốc đã được duyệt** nếu có. Không tin nhãn PUBLIC do client hoặc tệp đính kèm tự khai; cũng không dùng tên folder để suy mức chắc chắn tuyệt đối.

### Bước 2 – Trích xuất an toàn và giảm dữ liệu trước khi phân loại

Với file phi cấu trúc, dùng extractor/OCR có giới hạn quyền và tài nguyên. Trích xuất **tín hiệu cần thiết**, tránh lưu bản đầy đủ trong hệ thống review nếu chỉ cần dấu hiệu category. Nếu file không đọc được, cần ghi tình trạng scan incomplete. Với prompt/tài liệu không tin cậy, nội dung chứa chỉ dẫn độc hại không được phép tự thay policy hoặc gọi công cụ.

### Bước 3 – Chạy quy tắc và mô hình

Kết hợp tín hiệu schema, metadata, danh mục nguồn, detection theo pattern, OCR/NLP và chính sách. Ghi **model/rule version, detected categories, vùng chứng cứ đã giới hạn, coverage của scan, lỗi parser**. Không xem nhãn của mô hình là quyết định có thẩm quyền.

### Bước 4 – Chọn đường xử lý

Policy engine xác định có được phép **tự động áp một nhãn không gây giảm mức bảo vệ** theo quy tắc đã duyệt, có phải chờ review hay phải chặn. Đánh giá đồng thời tác động của **hành động tiếp theo**: lưu nội bộ khác với công bố public hoặc chuyển qua SaaS bên ngoài.

### Bước 5 – Human review và xử lý bất đồng

Reviewer có quyền phù hợp mở hồ sơ tối thiểu, kiểm tra mục đích, nguồn và bằng chứng, rồi chọn quyết định. Khi cần hạ nhãn hoặc đánh giá dữ liệu có hậu quả lớn, chính sách có thể yêu cầu data owner hoặc người thứ hai phê duyệt. Nếu bằng chứng mâu thuẫn hoặc ngoài thẩm quyền, **chuyển cấp**, không tự đồng ý cho kịp thời hạn.

### Bước 6 – Ghi bản quyết định

Lưu nhãn được duyệt, category, phạm vi, asset version, policy version, người/nguồn quyết định, thời điểm, lý do, điều kiện, hạn hiệu lực và reference của bằng chứng. Tránh ghi raw PII/secret vào comment; có thể liên kết tới bản chứng cứ có quyền riêng.

### Bước 7 – Enforcement và propagation

Đồng bộ nhãn tới nơi chứa **bản gốc và bản dẫn xuất** như object store, API, index, preview, cache, dữ liệu BI, message, log và hệ thống bên nhận phù hợp. Bản mới có thể cần đánh giá riêng sau khi tổng hợp hoặc redaction. Quyền thực tế phải xét **danh tính, purpose, tenant và record scope**, không chỉ label.

### Bước 8 – Kiểm chứng và phản hồi

Test việc chặn export sai, quyền xem, cập nhật nhãn sau thay version và xóa dữ liệu. Phân tích false positive/negative và ý kiến reviewer để cập nhật **rule/model** qua quy trình được duyệt. Trước khi triển khai phiên bản classifier mới, đo lại chất lượng và tác động lên những luồng xử lý quan trọng.

## 9. Phân công trách nhiệm

| Vai trò | Trách nhiệm trong HITL |
| --- | --- |
| **Data owner** | Phê duyệt nhãn, phạm vi sử dụng/chia sẻ và các quyết định ngoại lệ đúng thẩm quyền |
| **Data steward** | Duy trì taxonomy, data inventory, chất lượng metadata, quy trình review và lineage |
| **Reviewer được ủy quyền** | Đối chiếu chứng cứ, quyết định trong phạm vi được cấp, giải thích lý do và chuyển cấp khi cần |
| **Security** | Đặt điều kiện bảo vệ, xử lý secret, rủi ro lộ dữ liệu, quyền reviewer và cơ chế quarantine |
| **Privacy/Legal/Compliance** | Xác minh điều kiện xử lý và nghĩa vụ áp dụng với các nhóm dữ liệu, mục đích và bên nhận |
| **ML/Data engineering** | Xây dựng detector, đánh giá lỗi, calibration, data drift, rule/model version và pipeline feedback |
| **Platform/Engineering** | Triển khai policy engine, access control, index, log, retry, backup, retention và xóa |
| **Business owner** | Giải thích đầu ra cần thiết, mức chấp nhận gián đoạn và tác động sai nhãn |
| **Bên nhận/consumer** | Chỉ xử lý dữ liệu trong mục đích, trường và thời hạn đã được cho phép |

Một người có thể đảm nhận nhiều vai trò, nhưng cần tách rõ **người đề xuất, người kiểm tra và người có quyền hạ nhãn hoặc chấp nhận ngoại lệ**. Việc reviewer bấm Approve không thay thế điều kiện pháp lý, cũng không trao quyền chấp nhận mọi rủi ro bảo mật nếu người đó không được ủy quyền.

### 9.1. RACI minh họa

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo:

| Công việc | Data owner | Steward | Reviewer | Security/Privacy | Engineering/ML |
| --- | --- | --- | --- | --- | --- |
| Thiết kế taxonomy và quy tắc mặc định | A | R | C | C | C |
| Phát hiện và đề xuất nhãn | A | C | I | C | R |
| Kiểm tra case bất định/thông thường | A | C | R | C khi cần | I |
| Hạ nhãn tài sản nhạy cảm | A/R | C | R hoặc C theo phân quyền | C hoặc đồng duyệt theo quy định | I |
| Kiểm tra điều kiện xử lý riêng | C | C | I | R theo thẩm quyền | I |
| Đồng bộ quyết định tới hệ thống | A | C | I | C | R |
| Đánh giá chất lượng và drift | A | R | C | C | R |
| Xử lý sự cố lộ/giả nhãn | C | C | I | R theo quy trình | R phần kỹ thuật |

RACI phải được điều chỉnh theo cơ chế ủy quyền thật. Bảng này không thay thế quy định phê duyệt của tổ chức.

## 10. Metadata của một hồ sơ review

Nên giữ bản ghi phục vụ kiểm toán nhưng **không sao chép dữ liệu gốc vào ticket**. Ví dụ YAML dưới đây thể hiện một case giả định:

~~~yaml
review_id: review-doc-204
asset_id: documents.customer-attachment
asset_version: 5
owner_ref: customer-support-data-owner
review_purpose: verify_classification_before_external_release
current_approved_label: CONFIDENTIAL
proposed_label: INTERNAL
classifier:
  engine: document-classifier
  model_version: v3.2
  ruleset_version: rules-2026-11
  predicted_categories:
    - personal_contact_possible
    - contractual_terms_possible
  prediction_confidence: 0.88
  scan_coverage:
    text_extraction: complete
    embedded_attachments: incomplete
policy:
  policy_id: content-classification-v4
  requested_action: external_release
  required_review: true
  auto_downgrade_allowed: false
review:
  status: REVIEW_REQUIRED
  assigned_role: authorized-data-reviewer
  decision: null
  reason_codes: []
  evidence_refs:
    - controlled-content-scan-report
    - asset-source-and-lineage-record
  escalation_role: data-owner
access_during_review:
  default_policy: no_external_release
  raw_sample_access: explicitly_authorized_only
  queue_retention_ref: approved-review-queue-retention
downstream:
  - private-document-store
  - restricted-search-index
recheck_on:
  - source_version_change
  - purpose_change
  - recipient_change
  - rule_or_model_change
~~~

**Mẫu chỉ mang tính minh họa:** số 0,88 là điểm tin cậy của công cụ giả định, **không có nghĩa tài liệu “an toàn 88%”**. Vì scan attachment chưa đầy đủ và đề xuất hạ nhãn phục vụ phát hành, trạng thái phải chờ xem xét theo chính sách minh họa. Các reference không tự chứng minh một phê duyệt đã hoàn tất.

### 10.1. Trạng thái quản trị nên tách

| Trạng thái | Ý nghĩa | Hành vi mặc định |
| --- | --- | --- |
| **DETECTED** | Tài sản đã được phát hiện, chưa đánh giá đủ | Giữ bảo vệ nền an toàn |
| **PROPOSED** | Công cụ hoặc rule đề xuất nhãn | Không dùng đề xuất để tự mở quyền trái policy |
| **REVIEW_REQUIRED** | Chưa đủ bằng chứng hoặc buộc duyệt | Chặn hành động vượt phạm vi đã duyệt |
| **IN_REVIEW** | Reviewer được phân công đang xác minh | Quyền tạm và audit phù hợp |
| **NEEDS_INFORMATION** | Thiếu nguồn, mục đích hoặc chứng cứ | Bổ sung và kiểm tra lại |
| **ESCALATED** | Ngoài thẩm quyền hoặc có bất đồng | Giữ giới hạn bảo vệ cho tới khi có quyết định |
| **APPROVED** | Nhãn/điều kiện được xác nhận đúng phạm vi | Cho phép policy engine áp quyền tương ứng |
| **REJECTED** | Yêu cầu hạ nhãn/chia sẻ bị từ chối | Giữ nhãn và quyền phù hợp |
| **SUPERSEDED/EXPIRED** | Asset hoặc policy đã thay phiên bản/hết hiệu lực | Không dùng quyết định cũ để tự mở quyền mới |

Một người có quyền **xác nhận nhãn** chưa chắc có quyền cho phép chia sẻ tới nhà cung cấp mới hoặc duyệt mục đích xử lý mới. Giao diện phải thể hiện rõ **đang duyệt nhãn hay đang duyệt quyền xuất/chia sẻ**.

## 11. Mã giả cho bộ phân luồng và phê duyệt

Ví dụ sau cho thấy policy **không tự hạ nhãn**, phân biệt độ tin cậy với mức ảnh hưởng và chỉ sử dụng quyết định reviewer từ nguồn đáng tin:

~~~python
ORDER = {"PUBLIC": 0, "INTERNAL": 1, "CONFIDENTIAL": 2, "RESTRICTED": 3}

def triage(asset, scan, proposal, policy):
    current = asset.approved_label or policy.safe_default_label
    target = proposal.label

    if not scan.completed or scan.has_unexamined_attachments:
        return {
            "status": "REVIEW_REQUIRED",
            "effective_label": current,
            "reason": "scan_incomplete"
        }

    if scan.detected_active_secret:
        return {
            "status": "ESCALATE_SECURITY",
            "effective_label": "RESTRICTED",
            "reason": "secret_detected"
        }

    if target not in ORDER or current not in ORDER:
        return {"status": "REVIEW_REQUIRED",
                "effective_label": policy.safe_default_label,
                "reason": "unknown_label"}

    # Không tự động hạ nhãn đã được phê duyệt.
    if ORDER[target] < ORDER[current]:
        return {"status": "REVIEW_REQUIRED",
                "effective_label": current,
                "reason": "downgrade_requires_authority"}

    if asset.requested_action in policy.high_impact_actions:
        return {"status": "REVIEW_REQUIRED",
                "effective_label": target,
                "reason": "high_impact_action"}

    if not policy.is_auto_labeling_allowed(asset.kind, scan.category_tags):
        return {"status": "REVIEW_REQUIRED",
                "effective_label": target,
                "reason": "policy_requires_review"}

    return {"status": "AUTO_APPLIED",
            "effective_label": target,
            "reason": "approved_rule_applied"}

def accept_human_decision(review, reviewer, decision, trusted_service):
    if not trusted_service.is_authenticated_reviewer(reviewer):
        raise PermissionError("Reviewer identity not verified")
    if not trusted_service.authorize_decision(reviewer, review, decision):
        raise PermissionError("Insufficient review authority")
    if review.asset_version != trusted_service.current_asset_version(review.asset_id):
        raise ValueError("Source changed; reassessment required")
    return trusted_service.record_immutable_decision_reference(
        review.review_id, reviewer.identity_ref, decision
    )
~~~

**Mã giả, không phải triển khai production**: chính sách hoàn chỉnh phải xác định hành động bị chặn trong review, phân luồng đa tenant, kiểm tra dữ liệu nguồn, phiên bản policy, quyền chuyển cấp, audit, idempotency và xử lý lỗi. Trường model confidence chưa xuất hiện trong logic vì **không có ngưỡng đã được hiệu chuẩn và phê duyệt**; không nên tự đưa một ngưỡng “magic number” vào quyền công bố.

**Lưu ý:** câu lệnh AUTO_APPLIED chỉ hợp lệ khi một **quy tắc tự động đã được owner và bên có thẩm quyền phê duyệt**, không phải khi model tự tuyên bố mình đủ chắc chắn. Đầu ra của classifier không được là nguồn tự cấp quyền truy cập hay căn cứ pháp lý.

## 12. Đánh giá chất lượng human-in-the-loop

Chỉ đo độ chính xác chung (accuracy) dễ che giấu các loại lỗi quan trọng. Giả sử 99% tài liệu không có thông tin đặc biệt, một bộ dò luôn dự đoán “không nhạy cảm” có accuracy cao nhưng **bỏ sót tất cả tài liệu nhạy cảm**. Cần đo theo category, mức nhãn, loại nguồn và loại hành động.

### 12.1. Ma trận nhầm lẫn

Khi kiểm tra một detector **phát hiện dữ liệu nhạy cảm** (nhạy cảm là lớp dương):

| Kết quả | Thực tế có dữ liệu nhạy cảm | Thực tế không có |
| --- | --- | --- |
| **Công cụ báo có** | True Positive (TP) | False Positive (FP) |
| **Công cụ báo không** | False Negative (FN) | True Negative (TN) |

- **Precision = TP / (TP + FP):** trong các trường hợp bị báo nhạy cảm, bao nhiêu trường hợp thực sự có.
- **Recall = TP / (TP + FN):** trong các trường hợp thực sự nhạy cảm, có bao nhiêu được phát hiện.
- **False negative rate = FN / (TP + FN):** tỷ lệ bỏ sót trong các trường hợp nhạy cảm.
- **False positive rate = FP / (FP + TN):** tỷ lệ báo nhầm trong các trường hợp không nhạy cảm.

Ví dụ đánh giá **giả định** 100 file được kiểm tra có nhãn tham chiếu đáng tin:

| Kết quả kiểm thử | Số file |
| --- | ---: |
| TP | 18 |
| FN | 2 |
| FP | 5 |
| TN | 75 |
| **Tổng** | **100** |

Khi đó **precision = 18/23 ≈ 78,3%**, **recall = 18/20 = 90%**, **false negative rate = 10%**. Không nên kết luận “độ chính xác đã đủ để xuất Public” từ những số giả định này: **hai file bị bỏ sót có thể chứa dữ liệu cực nhạy cảm**, và bộ mẫu có thể không phản ánh tài liệu production.

### 12.2. Đánh giá cả quá trình review

| Chỉ số | Câu hỏi | Nguy cơ nếu đo sai |
| --- | --- | --- |
| **Recall theo nhóm nhạy cảm** | Detector có bỏ sót secret, sức khỏe, định danh, dữ liệu suy luận? | Một trung bình cao che mất nhóm hiếm nhưng nguy hiểm |
| **Precision theo nguồn** | File scan, email, JSON, ảnh hay chat có tỷ lệ báo nhầm khác nhau? | Hàng đợi đầy false positive |
| **Reviewer override rate** | Người duyệt đổi bao nhiêu nhãn model đề xuất? | Thấp bất thường có thể là automation bias |
| **Inter-reviewer agreement** | Hai reviewer độc lập thống nhất tới đâu? | Bất đồng cao báo hiệu taxonomy mơ hồ |
| **Review queue age/SLA** | Case nguy hiểm nằm chờ bao lâu? | Xử lý vội hoặc dữ liệu bị dùng trước khi duyệt |
| **Escalation quality** | Case vượt thẩm quyền có được chuyển đúng vai trò? | Reviewer tự phê duyệt ngoài quyền |
| **Propagation lag** | Bao lâu nhãn mới cập nhật tới search, API, backup, consumer? | Cửa sổ phơi lộ sau khi phát hiện |
| **Post-review incident/escape** | Bao nhiêu dữ liệu bị phát hành sai dù đã review? | Nhãn đúng trên giấy nhưng enforcement sai |
| **Quality drift** | Chất lượng thay đổi khi thêm ngôn ngữ, loại file hoặc model version? | Ngưỡng cũ không còn đáng tin |

### 12.3. Kiểm toán mẫu phải độc lập

Nếu chỉ đánh giá những case đã được model chuyển review, sẽ bỏ qua **false negative trong luồng tự động cho qua**. Cần lấy mẫu có kiểm soát từ cả những tài sản **được cho là an toàn**, từ các nguồn ít được quan sát và theo độ nhạy/rủi ro; reviewer phải có quyền và mục đích hợp lệ để xem mẫu đó.

Mẫu kiểm toán không chỉ chọn ngẫu nhiên; có thể kết hợp **lấy mẫu đại diện, case rủi ro cao, tài liệu mới và dữ liệu lệch phân bố**. Tuy nhiên, lấy mẫu chủ động không thay thế đánh giá trên tập độc lập đại diện khi báo cáo precision/recall.

### 12.4. Dữ liệu dùng để cải thiện classifier cũng phải được tối thiểu hóa

Một reviewer sửa nhãn là **tín hiệu huấn luyện có giá trị**, nhưng tổ chức không được mặc định chuyển toàn bộ file gốc sang dataset train. Có thể lưu **feature/category, lý do và nhãn đã được chốt**; nếu thực sự cần mẫu nội dung, phải xem mục đích, điều kiện xử lý, quyền, thời hạn, đường truyền và khả năng xóa. Không đưa bí mật xác thực còn hiệu lực hoặc dữ liệu đặc biệt vào tập huấn luyện một cách tùy tiện.

## 13. Bảo vệ review queue, log và bằng chứng

Human review có thể vô tình tạo ra **một kho dữ liệu nhạy cảm thứ hai**: ticket, screenshot, bản trích dài, file tạm, log của model, email thông báo và kho dữ liệu phản hồi. Để tránh:

| Điểm phát sinh | Rủi ro | Thiết kế giảm dữ liệu |
| --- | --- | --- |
| **Review queue** | Mọi reviewer nhìn thấy cả nội dung chưa phân loại | Chỉ hiển thị ID, nhãn, tín hiệu; mở mẫu theo quyền |
| **Case notes** | Reviewer copy nguyên số định danh hoặc secret | Dùng mã lý do, tham chiếu tới bằng chứng có quyền |
| **Thông báo email/chat** | Subject và preview tiết lộ người/tài liệu | Chỉ gửi mã case, mức ưu tiên, deadline, đường dẫn kiểm soát |
| **Extractor/OCR logs** | Lỗi parser ghi nguyên trang hoặc filename nhạy cảm | Mã lỗi, asset ref, scan coverage, không ghi raw payload |
| **Model request/response** | Đầu vào/đầu ra tạo thêm bản sao nhạy cảm | Xét mục đích, bên nhận, chế độ lưu, hạn thời gian |
| **Screenshot/tệp tải tạm** | Rò rỉ ngoài công cụ review | Hạn chế download, watermark phù hợp, TTL và kiểm soát truy cập |
| **Audit trail** | Vô tình lưu bằng chứng thô hoặc thông tin riêng tư của reviewer | Giữ sự kiện quyết định tối thiểu, quyền và retention riêng |
| **Backup và staging** | Sao chép toàn bộ tài liệu review | Phân quyền, lịch hết hạn, dữ liệu giả cho test |

**Đóng case không đồng nghĩa có thể giữ bản sao vô hạn.** Review có mục đích cụ thể; sau khi hoàn tất, hệ thống phải áp dụng thời hạn lưu cho bằng chứng, file tạm, hàng đợi, log và các bản sao. Nếu một hồ sơ đang cần bảo toàn để điều tra hoặc theo nghĩa vụ áp dụng, phải ghi quyết định lưu giữ riêng, không tùy tiện xóa sớm.

### 13.1. Xử lý dữ liệu không mong muốn

Nếu tài liệu review chứa token còn hiệu lực, số định danh của người thứ ba hoặc thông tin sức khỏe ngoài dự kiến, reviewer không nên dán dữ liệu đó vào chat nhóm. Cần thực hiện luồng **hạn chế quyền, ghi mã sự cố và chuyển người có thẩm quyền**. Với token, xem xét thu hồi/luân chuyển; với dữ liệu cá nhân, đánh giá phạm vi xử lý và nghĩa vụ theo bối cảnh thực tế.

## 14. Khi nhãn thay đổi, downstream phải làm gì?

Một quyết định HITL chỉ có hiệu lực nếu **các bản sao và consumer nhận được chính sách cập nhật**. Ví dụ, file ban đầu gắn nhãn INTERNAL được đưa vào search. Sau review, phát hiện thông tin lương và nâng lên RESTRICTED:

1. **Kho nguồn:** cập nhật nhãn và giới hạn quyền xem/tải.
2. **Search index:** cập nhật ACL, ngừng trả snippet/thumbnail của file cho người không có quyền; kiểm tra cache kết quả.
3. **API/message:** gắn nhãn mới hoặc policy reference, chặn consumer không thuộc phạm vi.
4. **BI/analytics/AI:** xác định bản dẫn xuất còn có thông tin cần bảo vệ, đánh giá quyền và retention.
5. **File export/link:** thu hồi hoặc hạn chế link trong khả năng hệ thống, xác định người đã tải và rủi ro còn lại.
6. **Log và queue:** xác định có payload/metadata nhạy cảm, điều chỉnh thời hạn và quyền.
7. **Backup:** quản lý theo chính sách, tránh restore làm hồi sinh nhãn cũ hoặc quyền đã thu hồi.
8. **Bằng chứng:** lưu thời điểm phát hiện, thời điểm enforcement và kết quả kiểm thử các điểm nhận.

Nâng nhãn **không tự động xóa dữ liệu**. Tương tự, xóa hoặc khử nhận dạng dữ liệu khi hết mục đích phải xét database, object store, index, OCR, embedding, queue/DLQ, backup và bên thứ ba; với backup bất biến cần kiểm soát tới lúc hết hạn và xử lý khi khôi phục. Không tuyên bố “đã xóa mọi nơi” khi chưa có bằng chứng.

### 14.1. Review lại sau phép biến đổi

Khi một tài liệu RESTRICTED được biến đổi thành thống kê, bản tóm tắt, bản che dữ liệu hoặc embedding, nhãn **không tự động hạ**. Người có thẩm quyền cần xác định nội dung còn lại, khả năng liên kết hoặc suy luận về cá nhân và người nhận. Một bản tổng hợp nhóm quá nhỏ vẫn có thể tiết lộ thông tin nguồn.

## 15. Những tình huống đặc biệt và sai lầm phổ biến

| Tình huống/sai lầm | Vấn đề | Cách xử lý |
| --- | --- | --- |
| **LLM nói “99% an toàn”** | Ngôn ngữ chắc chắn không thay calibration và bằng chứng | Đánh giá hiệu suất theo tác động, không coi tự tin là phê duyệt |
| **Tài liệu chứa prompt injection** | Văn bản có thể cố yêu cầu model bỏ qua policy | Xem nội dung file là dữ liệu không tin cậy, phân quyền ngoài model |
| **File được mã hóa hoặc parse lỗi** | Không nhìn thấy nội dung không có nghĩa là không nhạy cảm | Review-required, kiểm soát tạm và phương án xác minh |
| **Chỉ review mẫu model đánh dấu nhạy cảm** | Không tìm thấy false negative được tự cho qua | Kiểm toán độc lập trên cả luồng được cho qua |
| **Một reviewer duyệt mọi ngoại lệ** | Dễ vượt thẩm quyền, thiên lệch hoặc mệt mỏi | RACI rõ, phân cấp, dual approval khi cần |
| **Hạ nhãn vì đã masking màn hình** | Dữ liệu gốc và bản khác vẫn tồn tại | Đánh giá phép biến đổi và quyền trên từng bản |
| **Xóa file nguồn nhưng giữ mẫu cho training** | Mục đích và bản sao mới chưa được xem xét | Retention, điều kiện xử lý và quy trình xóa mẫu |
| **Nhãn nguồn đổi nhưng search giữ quyền cũ** | Việc ra quyết định đúng không chuyển thành bảo vệ thực | Đồng bộ ACL và test tìm kiếm sau đổi nhãn |
| **Model phiên bản mới được triển khai không kiểm thử** | Drift, false negative mới hoặc nhầm category | Test hồi quy và phê duyệt trước khi áp dụng |
| **Review queue không có TTL** | Dữ liệu thô bị giữ lâu, quyền reviewer mở rộng | Metadata tối thiểu, retention và cleanup |
| **Độ chính xác cao nên bỏ con người hoàn toàn** | Case hiếm/tác động rất lớn vẫn có thể bị bỏ sót | HITL theo rủi ro, hậu kiểm độc lập và điều kiện dừng |
| **Nhãn cao nên mọi hành động đều bị cấm** | Có thể làm gián đoạn nghiệp vụ hợp lệ | Phân biệt nhãn, mục đích và quyền; cấp quyền đúng phạm vi |

### 15.1. Yêu cầu bảo mật đối với hệ thống review

HITL không có nghĩa cho reviewer toàn quyền tải mọi file. Hệ thống review là **một hệ thống xử lý dữ liệu nhạy cảm**, nên cần bảo vệ danh tính và phiên làm việc, quyền theo vai trò/record/tenant, cơ chế hết hạn, audit truy cập, giới hạn export, chống lộ qua thông báo, xử lý nội dung không tin cậy và quy trình sự cố riêng.

## 16. Bài tập: phân loại tệp hỗ trợ khách hàng trước khi chia sẻ

**Bối cảnh:** Một ứng dụng hỗ trợ nhận hàng nghìn yêu cầu mỗi ngày. Nội dung gồm chat, PDF, ảnh chụp màn hình và file CSV. Pipeline tự phân loại bằng regex, OCR và một mô hình ngôn ngữ. Nhóm muốn gửi một số dữ liệu sang công cụ BI/AI bên ngoài. Có ba case:

- **Case A:** PDF tên **guide.pdf**, bộ dò gợi ý INTERNAL với confidence 0,94; một phụ lục dạng ảnh không đọc được. Người dùng yêu cầu phát hành công khai.
- **Case B:** Ticket hỗ trợ có số điện thoại thật, token API còn hiệu lực và mô tả lỗi. Detector tìm được token nhưng thông tin liên hệ không có dạng chuẩn.
- **Case C:** Bảng thống kê theo tỉnh/tháng được tổng hợp từ dữ liệu sức khỏe; bộ dò không thấy tên hay số định danh nhưng có nhóm chỉ gồm một hoặc hai người.

Review queue hiện hiển thị **toàn văn mọi case cho mọi nhân viên**, reviewer chỉ có nút Approve, log lưu raw snippet, và khi một nhãn đổi thì search index không cập nhật quyền.

### 16.1. Yêu cầu

1. Mỗi case có thể đi nhánh tự động, review-required, chặn hay chuyển xử lý sự cố? Vì sao?
2. Confidence 0,94 của Case A có chứng minh an toàn để xuất bản không?
3. Cần sửa giao diện review, phân quyền và bằng chứng thế nào để giảm lộ dữ liệu?
4. Case B cần những hành động bảo vệ ngoài việc thay label?
5. Case C cần đánh giá những phép suy luận và ranh giới chia sẻ nào?
6. Đề xuất cách đo hiệu suất detector và chất lượng reviewer, bao gồm kiểm toán false negative.
7. Nêu test end-to-end chứng minh nhãn mới được thực thi trên source, search, API, BI, log, backup và test.

### 16.2. Đáp án định hướng

**Case A:** chặn phát hành và yêu cầu review. Kết quả scan chưa đầy đủ vì không kiểm tra được phụ lục ảnh, còn hành động sắp thực hiện là chia sẻ công khai. Confidence cao không loại trừ thông tin nhạy cảm trong vùng chưa đọc hoặc những loại dữ liệu model bỏ sót. Reviewer phải kiểm tra bản gốc/đường dẫn phụ lục trong phạm vi được phép và có thể tạo bản đã redaction để phát hành nếu đáp ứng điều kiện.

**Case B:** phân loại thận trọng, chặn xuất tới người nhận không được duyệt và chuyển quy trình xử lý **secret còn hiệu lực**. Không sao chép token vào ticket/log; đánh giá phạm vi lộ và thu hồi/luân chuyển khi cần. Nhân viên được phân công hỗ trợ có thể xem phần dữ liệu cần giải quyết lỗi, còn BI hoặc mô hình ngoài chỉ nhận bản dữ liệu đã giảm đến mức được phép.

**Case C:** thiếu định danh trực tiếp không chứng minh ẩn danh; nhóm một hoặc hai người dễ bị suy ra khi ghép với lịch hoặc dữ liệu ngoài. Cần kiểm tra nhóm nhỏ, bộ lọc chồng lấn, khả năng liên kết và điều kiện xử lý/chia sẻ của bên nhận. Có thể chọn mức tổng hợp rộng hơn hoặc không phát hành kết quả chi tiết.

**Review UI:** reviewer được phân theo asset owner, tenant và mức nhạy cảm; màn hình hiển thị ID, version, nhãn và dấu hiệu tối thiểu, chỉ mở nội dung khi cần. Có quyết định approve/deny/revise/escalate và mã lý do, không yêu cầu copy raw snippet. Nhãn hạ/đưa ra ngoài cần đúng thẩm quyền; queue và bằng chứng có retention.

**Đo chất lượng:** dùng tập kiểm chứng có nhãn tham chiếu đáng tin, đo precision/recall từng nhóm, false negative từ những case tự cho qua, bất đồng giữa reviewer, override rate, thời gian chờ và lỗi lan truyền quyền. Sau khi sửa pipeline, thử lại với OCR lỗi, nhãn giả, tệp đã thay phiên bản, file mã hóa, dữ liệu nhóm nhỏ và nguồn không thuộc phạm vi.

**End-to-end:** khi nhãn được nâng, kiểm thử người không có quyền không tải được nguồn và không thấy snippet; API chỉ trả trường được phép; BI/AI không nhận payload chưa duyệt; log không chứa secret/PII thô; backup và restore không làm nhãn/quyền cũ sống lại; staging dùng dữ liệu giả; có bằng chứng xử lý các bản sao và retention.

## 17. Checklist triển khai Human-in-the-loop

- [ ] Taxonomy, category và chính sách gắn nhãn có owner, version và tiêu chí rõ.
- [ ] Đã phân biệt **prediction, proposed label, approved label** và quyết định quyền thực tế.
- [ ] Có phân luồng theo tác động, mục đích, loại hành động, nguồn và mức tin cậy đã hiệu chuẩn.
- [ ] **Không tự downgrade** nhãn hoặc mở quyền chia sẻ ngoài chỉ vì model tự tin.
- [ ] Parser/OCR lỗi, thiếu nhãn hoặc policy không xác định dẫn tới trạng thái an toàn và review.
- [ ] Review queue có owner, ưu tiên theo rủi ro, thời hạn, kiểm soát backlog và chuyển cấp.
- [ ] Reviewer có quyền tối thiểu; chỉ xem nội dung cần thiết và có audit phù hợp.
- [ ] Giao diện hiển thị nguồn, phiên bản, category, lý do, mục đích và bên nhận.
- [ ] Có cơ chế xử lý bất đồng, chốt bởi người có thẩm quyền và dual approval khi chính sách yêu cầu.
- [ ] Quyết định ghi lại nhãn, asset version, policy version, reason, evidence, điều kiện và ngày.
- [ ] Kết quả được thực thi tại nguồn, API, search, index, event, cache, BI, AI và các bản sao.
- [ ] Có test truy cập phủ định và test thay nhãn/thu hồi quyền sau khi triển khai.
- [ ] Đã kiểm soát log, ticket, screenshot, queue, mẫu huấn luyện, staging, backup và retention.
- [ ] Đo precision, recall, false negative theo category và audit mẫu được tự cho qua.
- [ ] Theo dõi override, bất đồng reviewer, thời gian chờ, drift và chất lượng enforcement.
- [ ] Có quy trình xử lý secret, dữ liệu cá nhân, trường hợp ngoài thẩm quyền và sự cố.
- [ ] Hết purpose hoặc retention có quy trình xóa dữ liệu/bản dẫn xuất và kiểm soát restore/replay.
- [ ] Việc đổi model, rule, schema, mục đích, đối tác hoặc nơi lưu kích hoạt đánh giá lại.

**Ghi nhớ:** Human-in-the-loop biến phân loại tự động từ **“mô hình đoán nhãn”** thành **“quy trình ra quyết định có trách nhiệm và bằng chứng”**. Con người không cần đọc mọi tệp, nhưng phải tham gia đúng nơi có bất định, xung đột hoặc hậu quả lớn; chỉ người có thẩm quyền mới được hạ nhãn hay duyệt ngoại lệ. Nhãn được phê duyệt còn phải được thực thi và kiểm chứng trên mọi điểm dữ liệu, đồng thời bảo vệ chính review queue, log, bản sao, dữ liệu test và vòng đời xóa.
