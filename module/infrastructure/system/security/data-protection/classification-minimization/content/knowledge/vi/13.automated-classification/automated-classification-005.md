# Machine learning classifier

Trong chương **Phân loại tự động** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **machine learning classifier** là thành phần dùng mô hình học máy để dự đoán nhãn hoặc thuộc tính của một tài sản dữ liệu dựa trên những đặc trưng được quan sát. Đối tượng có thể là trường dữ liệu, bản ghi, tệp, email, tài liệu phi cấu trúc, thông điệp API, log hoặc tập dữ liệu dẫn xuất. Ví dụ, classifier có thể gợi ý một email chứa danh sách khách hàng thuộc mức **Confidential**, một tài liệu có khóa API cần xử lý theo chính sách bí mật, hoặc một bảng đã được kiểm duyệt là ứng viên cho phân loại công khai.

Mục đích không phải chỉ “đoán đúng tên nhãn”. Mô hình phải giúp tổ chức **tìm dữ liệu cần bảo vệ và áp đúng quy tắc xử lý**: kiểm kê, gắn nhãn nhạy cảm, xác định mục đích, giới hạn thu thập và chia sẻ, masking, retention, xóa và bảo vệ các bản sao ở log, backup, môi trường test. Dự đoán của mô hình **không tự tạo quyền công bố, không tự chứng minh tính hợp pháp của hoạt động xử lý và không thay thế quyết định của người có thẩm quyền**.

Một classifier đáng tin cậy phải có **taxonomy rõ ràng, ground truth được quản trị, dữ liệu huấn luyện đại diện, đánh giá riêng các loại lỗi, ngưỡng quyết định theo hậu quả, khả năng từ chối kết luận khi không chắc chắn, cơ chế review và giám sát sau triển khai**. Khi dữ liệu hoặc chính sách thay đổi, mô hình phải được kiểm tra lại thay vì tiếp tục sử dụng kết quả cũ như một sự thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt classification do học máy dự đoán với nhãn chính thức và chính sách thực thi.
2. Xác định **đối tượng phân loại**, taxonomy nhãn và phạm vi dữ liệu mà mô hình có thể xử lý.
3. Thiết kế pipeline từ kiểm kê, trích xuất nội dung, tiền xử lý, suy luận đến review, gắn nhãn và enforcement.
4. Xây dựng tập huấn luyện/validation/test có chất lượng và tránh data leakage.
5. Hiểu sự khác nhau giữa rule-based, supervised learning, embeddings, mô hình ngôn ngữ và kiến trúc hybrid.
6. Đọc confusion matrix, precision, recall, F1; đánh giá theo lớp, quy mô, định dạng và mức tác động.
7. Thiết kế ngưỡng, calibration, abstention và human-in-the-loop khi dữ liệu không chắc chắn.
8. Bảo vệ dữ liệu gốc, dữ liệu huấn luyện, feature, embedding, model artifact và audit log.
9. Kết nối kết quả với data labeling, data lineage, DLP, minimization, masking, retention và xử lý bản sao.
10. Vận hành classifier theo phiên bản, theo dõi drift, kiểm thử regression và xử lý sự cố phân loại sai.

## 2. Classifier làm gì — và không làm gì?

Một bộ phân loại học máy học mối liên hệ giữa **đặc trưng đầu vào** và **nhãn do dữ liệu huấn luyện cung cấp**. Trong ứng dụng bảo vệ dữ liệu, mô hình thường thực hiện một trong các công việc sau:

- **Nhận diện loại dữ liệu:** dự đoán tài liệu có thể chứa thông tin định danh, giao dịch, thông tin xác thực, hồ sơ sức khỏe hoặc bí mật nội bộ.
- **Gợi ý mức nhạy cảm:** dự đoán Public, Internal, Confidential hoặc Restricted theo thang nội bộ đã được định nghĩa.
- **Phát hiện thành phần nhạy cảm:** tìm một số trường, đoạn văn bản, vị trí trong file hoặc vùng ảnh cần review.
- **Phát hiện trường hợp bất thường:** đầu ra được gắn Public nhưng giống tài liệu có dữ liệu khách hàng, hoặc file export có quy mô khác thường.
- **Ưu tiên review:** đưa tài sản có xác suất sai cao hoặc hậu quả sai lớn tới người có thẩm quyền.
- **Hỗ trợ data discovery:** tìm các tập chưa được kiểm kê đang nằm trong file share, mailbox, data lake hoặc hệ thống hỗ trợ.

Tuy nhiên, mô hình **không tự quyết định**:

1. Một hoạt động xử lý có căn cứ pháp lý hay không.
2. Người gửi có quyền chia sẻ cho một đối tác hay không.
3. Một tập dữ liệu đã thực sự vô danh theo tất cả điều kiện áp dụng hay chưa.
4. Retention hợp lệ của từng loại hồ sơ là bao lâu.
5. Một yêu cầu xóa được phép thực hiện hay phải giữ lại phần dữ liệu theo nghĩa vụ nào.
6. Hệ thống đích có thực sự thực thi quyền và bảo vệ bản sao hay không.

Những quyết định đó cần thông tin nghiệp vụ, quy định và quy trình quản trị ngoài phạm vi một mô hình nhận diện nội dung.

### 2.1. Ví dụ tối giản

~~~text
Đầu vào:
  Subject: "Cập nhật tình trạng giao nhận"
  Body: "Vui lòng xem danh sách liên hệ kèm theo."
  Attachment: customer-contact-list.csv

Mô hình phát hiện:
  contains_contact_data = 0.97
  suggested_label = CONFIDENTIAL
  confidence_for_suggested_label = 0.91

Quy trình hệ thống:
  Ghi "suggested", không tự gắn "approved".
  Đối chiếu nhãn attachment và data inventory.
  Kiểm tra người nhận, mục đích, quyền export.
  Áp policy gửi email/cho review trước khi phát hành.
~~~

Các điểm số trên là **giả định minh họa**, không chứng minh độ tin cậy thật. Nếu chưa hiệu chỉnh xác suất, giá trị 0,91 chỉ là **điểm do mô hình xuất**, không tự động có nghĩa “91% trường hợp đúng”.

## 3. Xác định bài toán học máy trước khi chọn thuật toán

Không nên bắt đầu bằng câu hỏi “dùng BERT hay LLM?”. Trước tiên phải xác định **đầu vào, đầu ra, chi phí sai và ai tiêu thụ kết quả**.

| Câu hỏi thiết kế | Ví dụ |
|---|---|
| Đơn vị phân loại | Một email, một attachment, một field, một bảng hoặc toàn bộ dataset? |
| Nhãn mục tiêu | 4 mức nhạy cảm; các loại dữ liệu cá nhân; token/secret; mục đích? |
| Mức chi tiết | Nhãn toàn tài liệu hay phát hiện từng đoạn/trường? |
| Tác vụ kỹ thuật | Multi-class, multi-label, sequence tagging, anomaly detection? |
| Nguồn ground truth | Data owner, Security/Privacy hoặc người duyệt có thẩm quyền |
| Chi phí sai | Bỏ sót Restricted khác gì chặn nhầm email Internal? |
| Hành động downstream | Chỉ gợi ý, quarantine, chặn export, tạo ticket hay gắn nhãn? |
| Độ trễ và quy mô | Suy luận thời gian thực ở mail gateway hay batch trên data lake? |
| Ràng buộc bảo mật | Có được gửi dữ liệu ra API ML bên ngoài không? |
| Chu kỳ thay đổi | Schema, ngôn ngữ, nhãn hoặc quy định thay đổi khi nào? |

### 3.1. Multi-class classification

Một tài sản nhận **chính xác một** nhãn từ một thang có thứ tự:

~~~text
PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED
~~~

Đầu ra thường là score cho từng lớp. Nếu hệ thống có quy tắc nhãn tổng thể, nó cần phản ánh **rubric C/I/A của tổ chức**. Mô hình không nên tự định nghĩa mức Restricted theo những ví dụ gán nhãn tình cờ.

### 3.2. Multi-label classification

Một tài sản có thể đồng thời chứa **dữ liệu cá nhân**, **dữ liệu thanh toán**, **bí mật thương mại** và **thông tin liên hệ**. Những loại này không loại trừ lẫn nhau. Multi-label classifier dự đoán một tập tag:

~~~json
{
  "personal_data_candidate": true,
  "contact_information_candidate": true,
  "payment_information_candidate": false,
  "credential_candidate": false
}
~~~

Tag chỉ là **tín hiệu để đối chiếu nghĩa vụ**. Ví dụ, có thông tin sức khỏe không mặc nhiên làm hệ thống thuộc HIPAA; có thông tin về một thẻ không tự chứng minh toàn bộ môi trường thuộc phạm vi PCI DSS. Phải đánh giá thực thể, hoạt động và các điều kiện thực sự áp dụng.

### 3.3. Token/field/entity detection

Với nhu cầu masking hoặc trích xuất trước khi chia sẻ, nhãn toàn tài liệu đôi khi chưa đủ. Hệ thống cần biết **đoạn nào** chứa dữ liệu cần bảo vệ:

~~~text
"Liên hệ 090xxxxxxx để nhận hàng tại địa chỉ đã đăng ký"
           ^^^^^^^^^
       span: PHONE_CANDIDATE
~~~

Nhận diện span giúp redact đúng vị trí, nhưng cần kiểm tra độ chính xác. Nếu một span bị bỏ sót, phần dữ liệu đó có thể vẫn rò trong đầu ra. **Nhãn toàn tài liệu** và **vị trí thực thể** thường nên là hai tầng riêng.

### 3.4. Phân loại C/I/A là bài toán khác với tìm PII

Một dữ liệu không chứa thông tin cá nhân vẫn có thể **Integrity cao**, ví dụ bảng giá, cấu hình thanh toán hoặc dữ liệu điều khiển hoạt động. Một classifier chỉ phát hiện PII không thể tự quyết định mọi chiều C/I/A.

Có thể kết hợp:

- Tầng nhận diện loại thông tin từ nội dung.
- Tầng nhận biết nguồn, mục đích, quy mô, quyền và phụ thuộc nghiệp vụ.
- Tầng áp rubric để đề xuất impact C/I/A.
- Tầng quyết định chính thức từ owner và người phê duyệt.

## 4. Xây taxonomy và labeling guide

Chất lượng mô hình phụ thuộc **định nghĩa nhãn**. Nếu mỗi người gắn nhãn khác nhau, mô hình sẽ học sự thiếu nhất quán thay vì chính sách bảo vệ.

Một tài liệu hướng dẫn gán nhãn cần có:

1. **Tên nhãn và định nghĩa chính thức.**
2. **Tiêu chí đưa vào/loại ra** và ví dụ đối chứng.
3. **Phạm vi**: field, record, file, thư, dataset, metadata hay bản export?
4. **Quy tắc hỗn hợp:** một file có nhiều thành phần khác nhãn thì tổng hợp ra sao?
5. **Quy tắc bản sao và biến đổi:** dữ liệu gốc, redaction, aggregation và khả năng liên kết.
6. **Các trường hợp chưa rõ:** trạng thái unknown, pending_review hoặc abstain.
7. **Tag nghĩa vụ** tách khỏi nhãn tác động.
8. **Đầu mối phê duyệt và version taxonomy.**

### 4.1. Ví dụ taxonomy nội bộ

| Nhãn | Mô tả minh họa | Ví dụ đặc trưng |
|---|---|---|
| **PUBLIC** | Đã được duyệt công bố, C thường thấp đối với nội dung đã công bố | Thông cáo chính thức |
| **INTERNAL** | Thông tin công việc chưa công bố, hậu quả lộ được đánh giá hạn chế | Lịch họp thông thường |
| **CONFIDENTIAL** | Lộ/sửa có thể gây ảnh hưởng đáng kể | Danh sách liên hệ khách hàng, báo cáo kinh doanh chưa công bố |
| **RESTRICTED** | Hậu quả đặc biệt nghiêm trọng theo tiêu chí tổ chức | Tập hồ sơ nhạy cảm rất lớn, secret có quyền rộng |

Đây là **thang ví dụ**, không tự động trở thành policy. Tài sản công khai vẫn có thể có **I cao** nếu bị sửa trái phép; secret ngắn có thể nhạy cảm hơn một tài liệu dài. Phải giữ định nghĩa theo hậu quả, không chỉ tìm từ khóa.

### 4.2. Nhãn dễ gây tranh cãi

Ví dụ một mã đơn hàng chỉ chứa ký tự ngẫu nhiên. Một annotator có thể gắn Internal vì không thấy tên; người khác gắn Confidential vì hệ thống CRM có thể liên kết mã với người mua.

Cần bổ sung **ngữ cảnh về khả năng liên kết và người nhận**, hoặc xác định phạm vi classifier chỉ được đưa ra nhãn sơ bộ khi thiếu các thông tin đó.

### 4.3. Đừng gộp quyền sử dụng vào nhãn

Email chứa thông tin khách hàng có thể được phép gửi cho bộ phận hỗ trợ hoặc đối tác đã duyệt, **không có nghĩa nó trở thành PUBLIC**. Classification xác định yêu cầu bảo vệ; authorization quyết định hành động cụ thể có hợp lệ không.

## 5. Ground truth: ai gán nhãn và dựa trên bằng chứng nào?

**Ground truth** là nhãn tham chiếu dùng để học và đánh giá. Trong bảo vệ dữ liệu, ground truth có tính **chính sách và ngữ cảnh**, không luôn là một sự thật vật lý tuyệt đối.

Nguồn gán nhãn:

- Data owner xác nhận mục đích và mức tác động nghiệp vụ.
- Data steward cung cấp định nghĩa và nguồn gốc dữ liệu.
- Security đánh giá rubric C/I/A và kiểm soát.
- Privacy/Legal xác minh nghĩa vụ áp dụng khi liên quan.
- Custodian xác nhận nội dung thực, bản sao, quyền và kênh lưu.
- Hội đồng review hoặc quy trình adjudication giải quyết bất đồng.

Một chuyên gia đọc email và nói “có số điện thoại” có thể đủ cho **tag ứng viên thông tin liên hệ**, nhưng chưa chắc đủ để kết luận **nhãn Restricted của cả hệ thống**.

### 5.1. Bản ghi nhãn mẫu

~~~yaml
sample_id: SYN-MAIL-0042
source_family: synthetic_support_email
data_unit: email_with_attachment
taxonomy_version: "v1.2"
labels:
  sensitivity: CONFIDENTIAL
  content_tags:
    - contact_information_candidate
  cia_review:
    confidentiality: MODERATE
    integrity: LOW
    availability: LOW
annotation:
  reviewer_role: approved_data_steward
  status: adjudicated
  rationale: attachment_contains_contact_records
  guideline_reference: INTERNAL-LABEL-GUIDE-v1.2
quality:
  duplicate_group: support_thread_family_08
  data_origin: synthetic
  approved_for_training: true
~~~

Tất cả ID và mức trên là ví dụ. Không ghi trực tiếp hồ sơ người dùng thật vào record gán nhãn chỉ để thuận tiện truy xuất. Khi cần lưu nội dung để gán nhãn, phải bảo vệ kho dữ liệu gán nhãn theo nội dung thực tế.

### 5.2. Nhiều annotator và giải quyết bất đồng

Một quy trình tốt có thể sử dụng **hai người gán nhãn độc lập** cho một phần dữ liệu, đo mức nhất quán và chuyển bất đồng tới người có thẩm quyền.

Khi thấy hai người chọn khác nhau, cần xem:

1. Hướng dẫn nhãn có mơ hồ không?
2. Annotator có cùng thông tin ngữ cảnh không?
3. Có nhầm tag nghĩa vụ với mức impact không?
4. Có đánh giá khác nhau về quy mô, quyền và khả năng liên kết không?
5. Có thay đổi chính sách giữa hai lần gán nhãn không?

Chỉ số như **Cohen's kappa** hoặc tỷ lệ nhất trí có thể hỗ trợ, nhưng không thay thế xem xét **loại bất đồng nào gây hậu quả cao**. Hai người cùng gán nhãn sai theo một hướng vẫn tạo dữ liệu huấn luyện sai.

## 6. Tập dữ liệu: huấn luyện, validation và test

Một quy trình ML thông thường có ít nhất ba vai trò dữ liệu:

| Phần | Dùng để làm gì? | Không nên làm gì? |
|---|---|---|
| **Train** | Học tham số mô hình và biểu diễn | Không báo chất lượng production chỉ từ điểm train |
| **Validation** | Chọn mô hình, tính năng, ngưỡng, hiệu chỉnh | Không điều chỉnh quá nhiều lần theo test thật |
| **Test/holdout** | Ước lượng chất lượng trên dữ liệu chưa dùng để chọn mô hình | Không dùng để tune hyperparameter/ngưỡng rồi vẫn gọi là độc lập |

Nên giữ một **test set khóa lại theo phiên bản** và có thể thêm **temporal holdout** để đo khả năng thích ứng với tài liệu mới. Tập đánh giá nên chứa tình huống khó, lớp hiếm, dữ liệu nhiều ngôn ngữ, file dài, tài liệu đính kèm và định dạng thực tế.

### 6.1. Data leakage

Đây là một trong những nguyên nhân chính khiến classifier có chỉ số đẹp nhưng thất bại khi vận hành.

Những đường leakage điển hình:

- Cùng một thread email xuất hiện trong train và test dưới các bản forward khác nhau.
- Một file gốc có nhiều bản copy được chia ngẫu nhiên sang hai tập.
- Cùng người hoặc hệ thống tạo template có nội dung gần trùng ở cả train/test, trong khi production có nguồn khác.
- Nhãn chính thức được chèn vào subject/header và model học từ nhãn đó.
- Feature engineering, chuẩn hóa hoặc chọn từ vựng được fit trước trên toàn bộ dữ liệu.
- Oversampling/SMOTE hoặc tạo dữ liệu tổng hợp từ test rồi dùng huấn luyện.
- Ngày tháng/file path vô tình phản ánh nhóm gán nhãn thay vì độ nhạy cảm thật.

**Quy tắc:** Group split theo tài liệu gốc, thread, template, tenant hoặc nhóm dữ liệu phù hợp; mọi bước học thống kê từ dữ liệu phải được fit **chỉ trên phần train** của mỗi lần đánh giá.

### 6.2. Tập dữ liệu đại diện

Nếu 90% dữ liệu train là email tiếng Anh đơn giản, mô hình có thể yếu khi quét PDF tiếng Việt, tài liệu scan hoặc ticket dài. Khi thiết kế tập, cần xét:

- Ngôn ngữ, dấu tiếng Việt, từ viết tắt, lối diễn đạt chuyên ngành.
- Email, CSV, DOCX, PDF, bảng tính, ảnh hoặc JSON.
- Độ dài và cấu trúc: một dòng, tài liệu dài, thread, file nén.
- Loại nguồn: HR, hỗ trợ, thanh toán, vận hành, kỹ thuật.
- Bên nhận: nội bộ, đối tác, hệ thống công khai.
- Quy mô và thông tin liên kết: một record hay dataset lớn.
- Tỷ lệ các lớp, nhất là lớp Restricted hiếm nhưng hậu quả sai lớn.
- Dữ liệu sau các thay đổi chính sách, schema và cách sử dụng.

Không cần cân bằng lớp một cách giả tạo cho mọi báo cáo hiệu quả. **Phân bố thực tế** quan trọng để đánh giá khối lượng alert và độ chính xác trong production; có thể sử dụng tập thách thức riêng để kiểm tra lớp hiếm.

## 7. Bảo vệ chính dữ liệu dùng để huấn luyện

ML classifier cho dữ liệu nhạy cảm có nghịch lý: **để nhận diện dữ liệu nhạy cảm, mô hình có thể cần tiếp xúc với dữ liệu nhạy cảm**. Vì thế, pipeline huấn luyện cũng là một hoạt động xử lý cần kiểm kê, phân loại và tối thiểu hóa.

### 7.1. Các tài sản cần bảo vệ

| Tài sản ML | Nguy cơ | Kiểm soát cần xem |
|---|---|---|
| Email/tài liệu gốc | Lộ thông tin cá nhân, bí mật và token | Quyền theo vai trò, mục đích, retention |
| Tập annotation | Lưu thêm nhãn, đoạn trích, lý do gán nhãn | Giảm payload, giới hạn quyền annotator |
| Extracted text | Bản sao nội dung từ PDF/ảnh | Vùng xử lý hạn chế, xóa sau khi hết mục đích |
| Feature vectors/embeddings | Có thể tiết lộ hoặc liên kết với nội dung nguồn | Phân loại theo ngữ cảnh, quyền, hạn lưu |
| Train/validation/test set | Nhiều bản sao tài liệu | Định danh lineage và retention riêng |
| Model artifacts | Nguy cơ ghi nhớ một phần dữ liệu, bị đánh cắp hoặc sửa đổi | Kiểm soát kho model, ký/version, đánh giá rò rỉ |
| Logs/traces | Payload vô tình nằm trong exception hoặc request | Không log nội dung thật không cần thiết |
| Evaluation reports | Có ví dụ lỗi mang thông tin nhạy cảm | Tổng hợp/chỉ dẫn chứng cứ được phân quyền |
| Backups/checkpoints | Snapshot có dữ liệu huấn luyện | Rotation, mã hóa, kiểm tra restore và xóa |

**Embedding không mặc nhiên là dữ liệu vô danh.** Khả năng suy luận hoặc liên kết lại nội dung phụ thuộc biểu diễn, mô hình, dữ liệu phụ và quyền của người có embedding.

### 7.2. Dữ liệu giả lập và giảm dữ liệu

Ưu tiên:

1. Dữ liệu giả lập phản ánh cấu trúc nhưng không mang danh tính thật.
2. Các mẫu đã redact hoặc được biến đổi có đánh giá.
3. Đoạn trích tối thiểu thay vì toàn bộ tài liệu nếu đủ cho nhiệm vụ.
4. Feature được tạo trong vùng xử lý hạn chế; không chuyển toàn bộ nội dung ra ngoài.
5. Chỉ giữ dữ liệu thật khi có nhu cầu, điều kiện xử lý và phê duyệt phù hợp.

Tuy nhiên, **tập giả lập không tự đảm bảo mô hình khái quát tốt**. Cần một chiến lược đánh giá trên dữ liệu thật được phép dùng và bảo vệ phù hợp, hoặc tập kiểm thử đại diện đã xử lý theo quy trình.

### 7.3. Huấn luyện trên dữ liệu thật không làm phát sinh quyền tái sử dụng

Việc dữ liệu được thu thập cho mục đích hỗ trợ khách hàng không đồng nghĩa được chuyển sang huấn luyện mô hình dùng cho mọi sản phẩm. Cần xác định mục đích ML, điều kiện pháp lý/hợp đồng áp dụng, bên xử lý, nơi lưu, retention, nhà cung cấp và khả năng xử lý yêu cầu của cá nhân.

**Không đưa email thực, thông tin bí mật hoặc log sản xuất vào một dịch vụ ML bên ngoài chỉ để thử nghiệm**, nếu chưa có quyết định cho phép và kiểm soát phù hợp.

## 8. Tiền xử lý và trích xuất dữ liệu đầu vào

Classifier chỉ nhìn thấy nội dung được **pipeline trích xuất thành công**. Nếu OCR bỏ sót chữ trong ảnh, một trường nằm ở sheet ẩn hoặc file ZIP mã hóa không được giải nén, mô hình có thể dự đoán sai dù thuật toán rất tốt.

Một pipeline đầu vào có thể gồm:

~~~mermaid
flowchart LR
    A["Nguồn: file, email, DB, event, log"] --> B["Kiểm tra quyền và mục đích"]
    B --> C["Nhận diện MIME/định dạng, giới hạn kích thước"]
    C --> D["Trích xuất nội dung được phép"]
    D --> E["Chuẩn hóa, tách thành phần, lưu provenance"]
    E --> F["Features / embeddings / signals"]
    F --> G["Classifier + rules"]
    G --> H["Dự đoán, độ tin cậy, trường hợp chưa rõ"]
    H --> I["Review và policy decision"]
    I --> J["Label, data catalog, DLP, retention"]
~~~

### 8.1. Những thành phần cần giữ thông tin nguồn

- Body email và quoted history.
- Attachment nhiều định dạng, nhiều trang, nhiều sheet.
- Đoạn OCR kèm metadata chất lượng trích xuất.
- Header hoặc đường dẫn có thể chứa thông tin nhạy cảm.
- Tên cột, schema, nguồn dữ liệu và cách sử dụng trường.
- Thông tin quy mô dataset và số đối tượng có thể bị ảnh hưởng.
- Tên tài liệu hoặc cấu trúc folder **chỉ khi có quyền và cần thiết**.

**Dùng metadata ngữ cảnh được phê duyệt**, nhưng không để model quá phụ thuộc vào tên folder hoặc nhãn cũ nếu chúng có thể sai. Label inheritance có thể là tín hiệu bổ sung; nó không phải ground truth bất biến.

### 8.2. Chuẩn hóa không được làm mất tín hiệu

Một số bước tiền xử lý có thể phá hỏng khả năng nhận diện:

- Xóa mọi chữ số khiến số điện thoại/định danh không còn nhận diện được.
- Bỏ dấu tiếng Việt làm thay đổi tên thực thể hoặc từ khóa.
- Xóa bảng khỏi PDF hoặc chuyển workbook thành văn bản mà mất quan hệ cột.
- Truncate tài liệu dài và bỏ vùng chứa thông tin nhạy cảm.
- Loại metadata địa điểm/thời điểm cần cho đánh giá khả năng liên kết.

Hãy thiết kế theo **nhiệm vụ**. Với phát hiện số định danh, việc giữ mẫu chữ số có thể cần thiết; với semantic classifier, có thể dùng bản giảm dữ liệu. Không dùng một pipeline chuẩn hóa cho mọi đầu vào khi yêu cầu khác nhau.

### 8.3. Khi không thể đọc dữ liệu

Tài liệu mã hóa, tệp hỏng, dung lượng quá lớn, OCR kém hoặc định dạng chưa hỗ trợ phải đi vào trạng thái **unknown/needs_review**. Không mặc định “không tìm thấy PII” khi thực tế bộ phân loại **không được xem đầy đủ nội dung**.

## 9. Những hướng tiếp cận mô hình

Không có một mô hình tốt nhất cho mọi nguồn. Độ chính xác, chi phí, bảo mật và tính giải thích cần được cân nhắc cùng nhau.

### 9.1. Rule-based và regex làm baseline

Ví dụ quy tắc nhận diện chuỗi trông giống số điện thoại, key có tiền tố xác định hoặc tài liệu có metadata nhãn gốc. Ưu điểm: rẻ, nhanh, dễ giải thích. Hạn chế: nhầm chuỗi giả, không hiểu ngữ cảnh, bỏ sót cách trình bày khác.

Trong một hệ thống có hậu quả cao, quy tắc phát hiện **bí mật truy cập** thường vẫn hữu ích cùng classifier, vì một mẫu xác định có thể cần chặn ngay không phụ thuộc dự đoán thống kê.

### 9.2. TF-IDF + linear classifier

Một baseline có thể sử dụng **TF-IDF** và **Logistic Regression / linear SVM** để phân loại văn bản. Ưu điểm:

- Dễ huấn luyện và vận hành trên lượng dữ liệu vừa phải.
- Có thể kiểm tra đặc trưng có ảnh hưởng.
- Thích hợp để so sánh với mô hình phức tạp hơn.
- Dễ version hóa pipeline và kiểm thử.

Hạn chế: ít hiểu ngữ cảnh dài, khó xử lý bố cục, ảnh, tệp đa phương thức và từ vựng mới. Đừng dùng kết quả baseline làm cơ sở tự động công bố dữ liệu.

### 9.3. Embeddings và mô hình ngôn ngữ được fine-tune

Biểu diễn ngữ nghĩa có thể giúp nhận diện tài liệu có cách diễn đạt đa dạng, ngôn ngữ và ngữ cảnh phức tạp. Mô hình encoder hoặc classifier được fine-tune có thể phù hợp cho tập văn bản lớn nếu có dữ liệu gán nhãn chất lượng.

Cần xem:

- Dữ liệu nào được gửi vào mô hình và lưu ở đâu.
- Độ dài đầu vào và việc cắt tài liệu.
- Phương thức fine-tune có làm model ghi nhớ nội dung nhạy cảm không.
- Bias theo ngôn ngữ, phòng ban, nguồn dữ liệu.
- Khả năng giải thích và kiểm tra output drift.
- Chi phí inference, khả năng xử lý batch và failure modes.

### 9.4. LLM dùng để phân loại

Một mô hình ngôn ngữ tạo sinh có thể nhận prompt taxonomy và trả JSON chứa nhãn, lý do, danh sách tín hiệu. Cách này linh hoạt nhưng có rủi ro:

- Output không ổn định theo model, prompt và sampling.
- Có thể trả lý do nghe hợp lý nhưng không có bằng chứng.
- Nội dung tài liệu có thể chứa **prompt injection** nhằm làm thay đổi chỉ dẫn phân loại.
- Model có thể tự đoán điều kiện pháp lý, phạm vi chia sẻ hoặc nghĩa vụ không đủ thông tin.
- Gọi dịch vụ bên ngoài có thể tạo một điểm chia sẻ mới của dữ liệu cần phân loại.

Vì vậy, nếu dùng LLM, cần schema validation, tách dữ liệu nguồn khỏi chỉ dẫn tin cậy, kiểm tra output, chính sách xử lý unknown, kiểm thử chống prompt injection và **human review đối với quyết định hậu quả cao**.

### 9.5. Hybrid architecture

Thực tế thường nên kết hợp nhiều tầng:

1. Rule/hard policy cho secret và điều kiện không được bỏ qua.
2. Bộ trích xuất nhận diện schema, định dạng và metadata.
3. Model ML dự đoán loại nội dung, nhãn ứng viên, mức không chắc chắn.
4. Label inheritance dựa trên nguồn đã được xác minh.
5. Policy engine kiểm tra bên nhận, mục đích, quyền và các nghĩa vụ.
6. Human review cho trường hợp xung đột, unknown hoặc quyết định hạ nhãn/công bố.

Một **classifier** có thể giỏi phát hiện PII nhưng vẫn cần **data owner** phê duyệt việc chuyển dữ liệu cho đối tác.

## 10. Kiến trúc classifier trong hệ thống quản trị dữ liệu

~~~mermaid
flowchart TD
    A["Data inventory / data map / approved sources"] --> B["Secure ingestion + purpose check"]
    B --> C["Parser / OCR / schema extractor"]
    C --> D["Sanitization + provenance"]
    D --> E["Rule detectors + ML classifier"]
    F["Taxonomy + policy registry + label lineage"] --> E
    E --> G["Scores + candidate labels + uncertainty"]
    G --> H{"Confidence, coverage, conflict, impact?"}
    H -->|Unknown / high impact / conflict| I["Human review / hold"]
    H -->|Eligible for automatic suggestion| J["Proposed label"]
    I --> K["Reviewed classification decision"]
    J --> K
    K --> L["Policy engine: access, share, mask, retention"]
    L --> M["Enforcement: API, DLP, files, stores"]
    M --> N["Audit metadata + monitoring"]
    N --> O["Feedback / re-label / retrain"]
    O --> F
~~~

Trong sơ đồ này, **policy engine** là thành phần riêng. Classifier không tự cấp quyền. Cần có khả năng lưu kết quả gồm nhãn dự đoán, phiên bản mô hình, phạm vi dữ liệu được kiểm tra, trạng thái review và quyết định được phê duyệt.

### 10.1. Các trạng thái quan trọng

Không nên chỉ có hai trạng thái “classified/unclassified”. Gợi ý:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| **NOT_SCANNED** | Chưa qua pipeline kiểm tra | Không suy thành Public |
| **PARTIAL_SCAN** | Chỉ phân tích một phần vì giới hạn kỹ thuật | Cần ghi thành phần chưa xem |
| **SUGGESTED** | Mô hình gợi ý nhãn | Chưa phải quyết định chính thức |
| **NEEDS_REVIEW** | Bất định, xung đột hoặc hậu quả cao | Hạn chế phù hợp và chuyển người duyệt |
| **APPROVED** | Đã duyệt theo đúng thẩm quyền | Có thể áp policy được phê duyệt |
| **REJECTED / CORRECTED** | Nhãn mô hình không phù hợp | Ghi feedback và lý do |
| **SUPERSEDED** | Nhãn/quy tắc cũ đã được thay thế | Lưu lineage và xem lại đầu ra phụ thuộc |

**Tạo nhãn là một chuyện; chứng minh nhãn đã được thực thi trên mọi bản sao là chuyện khác.**

## 11. Đánh giá chất lượng: confusion matrix

Không chỉ dùng **accuracy**. Nếu 99% email không chứa dữ liệu Restricted, một mô hình luôn dự đoán “không Restricted” có thể đạt accuracy 99% nhưng **bỏ sót tất cả email nguy hiểm**.

Ví dụ xét bài toán nhị phân: “Nội dung có dữ liệu cần bảo vệ ở mức Restricted hay không?”. Trong 100 trường hợp kiểm thử:

| | Thực tế Restricted | Thực tế không Restricted |
|---|---:|---:|
| **Dự đoán Restricted** | TP = 18 | FP = 4 |
| **Dự đoán không Restricted** | FN = 2 | TN = 76 |

- **True Positive (TP):** đúng khi phát hiện Restricted.
- **False Positive (FP):** báo Restricted nhưng thực tế không thuộc lớp này.
- **False Negative (FN):** bỏ sót Restricted — đặc biệt cần chú ý.
- **True Negative (TN):** đúng khi không cảnh báo lớp này.

### 11.1. Các metric cơ bản

Công thức:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
Specificity = TN / (TN + FP)
F1        = 2 * Precision * Recall / (Precision + Recall)
Accuracy  = (TP + TN) / Total
~~~

Với số liệu trên:

- **Precision = 18 / 22 ≈ 81,8%**: trong các cảnh báo Restricted, khoảng 81,8% là đúng.
- **Recall = 18 / 20 = 90%**: phát hiện 90% trường hợp Restricted thật.
- **Specificity = 76 / 80 = 95%**.
- **Accuracy = 94 / 100 = 94%**.
- **F1 ≈ 85,7%**.

Hai trường hợp FN có thể rất nghiêm trọng nếu là file chứa token có quyền cao hoặc toàn bộ hồ sơ khách hàng. Vì vậy, chỉ số tổng hợp dù đẹp **không đủ để cấp quyền tự động xuất dữ liệu**.

### 11.2. Multi-class và multi-label

Với bốn mức phân loại, cần báo cáo **precision/recall/F1 cho từng lớp**, đặc biệt Restricted. Khi cần:

- **Macro average:** trung bình các lớp, nhạy với lớp hiếm.
- **Weighted average:** trọng số theo số mẫu mỗi lớp.
- **Micro average:** gộp các quyết định, có thể bị chi phối bởi lớp phổ biến trong một số cấu hình.
- **Confusion giữa hai lớp liền kề:** Internal bị dự đoán Public; Restricted bị dự đoán Confidential.
- **Confusion nguy hiểm:** Restricted bị dự đoán Public nghiêm trọng hơn Restricted bị dự đoán Confidential trong nhiều policy.

Với multi-label, cần kiểm tra từng tag và cả tình huống nhiều tag cùng xuất hiện. Một chỉ số chung có thể che giấu việc mô hình bỏ sót nhóm thông tin nhạy cảm hiếm.

### 11.3. Đánh giá theo phân đoạn

Báo cáo riêng:

- Ngôn ngữ tiếng Việt/tiếng Anh và văn bản pha trộn.
- Body email so với attachment.
- PDF text so với PDF scan và ảnh.
- Dữ liệu nguồn khác nhau, ví dụ HR, hỗ trợ, kỹ thuật.
- Tập ít bản ghi so với export khối lượng lớn.
- Dữ liệu mới sau thay đổi schema hoặc taxonomy.
- Lớp hiếm và trường hợp có khả năng liên kết qua mã tham chiếu.

Mô hình có hiệu quả trung bình tốt nhưng kém với email tiếng Việt trong bộ phận hỗ trợ vẫn có thể chưa phù hợp mục đích thực tế.

## 12. Ngưỡng quyết định và chi phí của lỗi

Classifier thường đưa ra **score**, sau đó hệ thống chọn threshold để kích hoạt cảnh báo hoặc review. Threshold không nên được chọn chỉ vì “0,5 là mặc định”.

### 12.1. Hai mục tiêu khác nhau cần hai ngưỡng khác nhau

Một hệ thống có thể cần:

- **Ngưỡng nhạy để phát hiện/cảnh báo:** ưu tiên recall cao khi tìm dữ liệu nguy hiểm.
- **Ngưỡng chắc chắn để tự động thực hiện một tác vụ ít rủi ro:** tránh áp quyết định khi mô hình không đủ bằng chứng.
- **Vùng không chắc chắn:** đưa vào human review, quarantine hoặc kiểm tra bổ sung.

Ví dụ:

~~~text
Restricted-candidate score:
  >= 0.85 : gợi ý Restricted, vẫn áp kiểm tra policy liên quan
  0.30..0.85 : cần review hoặc giữ trong vùng hạn chế
  < 0.30 : không đủ để chứng minh "được công bố"
~~~

Các ngưỡng 0,85 và 0,30 chỉ **minh họa**, không phải đề xuất triển khai chung. Chúng phải được lựa chọn bằng validation data, chi phí false negative/false positive và tiêu chí chấp nhận của tổ chức. Một điểm score thấp **không phải giấy phép bỏ qua các điều kiện chia sẻ**.

### 12.2. Cost-sensitive evaluation

Ví dụ giả định tổ chức đặt:

~~~text
Cost of missing Restricted (FN) = 10 units
Cost of false alarm (FP)        = 1 unit

With FN = 2, FP = 4:
  total illustrative error cost = 2*10 + 4*1 = 24 units
~~~

Mô hình có thể đạt accuracy cao hơn nhưng tổng “chi phí” theo chính sách kém hơn. Các đơn vị và trọng số trong ví dụ **không phải giá trị pháp lý hoặc chi phí tiền thực**, chỉ minh họa cách quyết định threshold dựa trên hậu quả.

### 12.3. Không đánh giá threshold trên test đã dùng để chọn threshold

Dùng validation set để chọn ngưỡng và lưu cấu hình. Sau đó đánh giá trên holdout chưa được dùng để điều chỉnh. Nếu tiếp tục tune theo holdout, nó không còn là phép đo độc lập.

Khi model hoặc chính sách thay đổi, cần version ngưỡng cùng mô hình và bộ quy tắc nhãn.

## 13. Calibration và uncertainty

Một classifier có thể trả score cao nhưng không đáng tin trên dữ liệu mới. **Calibration** là quá trình kiểm tra và hiệu chỉnh quan hệ giữa score dự đoán với tần suất đúng quan sát được theo cách đánh giá phù hợp.

Ví dụ, trong nhiều trường hợp được gán xác suất 0,8 cho một sự kiện, nếu mô hình được hiệu chỉnh tốt trong phân bố đánh giá tương ứng, sự kiện đó xảy ra với tần suất gần 80%. Điều này **không bảo đảm từng dự đoán riêng lẻ đúng 80%**, cũng không bảo đảm calibration sẽ giữ nguyên khi nguồn dữ liệu đổi.

Cần hiểu:

- Softmax score không mặc nhiên là xác suất đã calibration.
- Xác suất được calibration trên một tập không tự chuyển đúng sang nguồn khác.
- Model có thể tự tin nhưng sai trên dữ liệu ngoài phân bố (OOD).
- Uncertainty do nội dung không đầy đủ khác với uncertainty do taxonomy mơ hồ.
- Với nhiều lớp, cần xem xét cách calibration phù hợp từng bài toán.

### 13.1. Abstention (từ chối kết luận)

Một thiết kế an toàn cho classifier là **được phép nói “không đủ cơ sở để phân loại tự động”**. Điều này hữu ích khi:

- Attachment không đọc được.
- Mẫu nằm ngoài phân bố huấn luyện.
- Score sát nhau hoặc xung đột với nhãn nguồn.
- Dữ liệu quá dài bị cắt mất phần lớn.
- Quy mô dữ liệu lớn nhưng model chỉ xem vài đoạn.
- Nhãn pháp lý cần thông tin ngữ cảnh mà model không có.
- Kết quả định hạ nhãn/công bố dữ liệu có hậu quả cao.

Khi abstain, policy có thể giữ trong vùng hạn chế, chặn chia sẻ ra ngoài hoặc yêu cầu người duyệt. **Không đồng nhất abstain với nhãn Public**.

### 13.2. Độ bao phủ và chất lượng có chọn lọc

Hai chỉ số cần theo dõi cùng nhau:

- **Coverage:** tỷ lệ trường hợp mô hình đưa ra dự đoán đủ điều kiện xử lý tự động.
- **Selective error rate:** tỷ lệ sai trên những trường hợp được xử lý tự động.

Giảm coverage có thể giảm lỗi ở phần tự động nhưng tăng khối lượng review. Cần có SLA xử lý và nguồn lực thực tế để không đẩy tất cả hồ sơ sang hàng chờ không được xử lý.

## 14. Human-in-the-loop và phê duyệt nhãn

Học máy hữu ích khi giảm thao tác lặp, nhưng **người có thẩm quyền phải được đặt đúng điểm quyết định**.

### 14.1. Những trường hợp nên chuyển review

- Mô hình đề xuất hạ từ Restricted/Confidential xuống Public hoặc Internal.
- Tài liệu có dữ liệu regulated theo tag nhưng thiếu cơ sở xác minh.
- Nội dung được đưa ra công bố hoặc chia sẻ cho một bên mới.
- Kết quả xung đột với nhãn của nguồn đáng tin hoặc quy tắc DLP.
- Scan thiếu thành phần quan trọng, lỗi OCR hoặc không đọc được file.
- Mô hình nhận diện dữ liệu thẻ, khóa API, tài khoản đặc quyền hoặc tập dữ liệu quy mô lớn.
- Người dùng khiếu nại nhãn đã gán và nêu bằng chứng mới.
- Thuật toán/nguồn dữ liệu xuất hiện thay đổi lớn.

### 14.2. Giao diện review cần hiển thị gì?

Nên cho người duyệt thấy:

1. ID asset, mục đích, bên nhận dự kiến và phạm vi.
2. Nhãn nguồn, nhãn model đề xuất, score, model/policy version.
3. Những tín hiệu hoặc đoạn **được phép hiển thị**, đã giảm thông tin không cần thiết.
4. Thành phần đã quét/chưa quét và độ tin cậy trích xuất.
5. Dữ liệu có thể liên kết, quy mô, nguồn và các bản sao.
6. Quyết định hành động: giữ, nâng, hạ, yêu cầu thêm bằng chứng, từ chối chia sẻ.
7. Người duyệt, lý do, thời gian và điều kiện rà soát.

Người duyệt không nên phải tải toàn bộ dataset Restricted về máy cá nhân chỉ để xác nhận một nhãn. Dùng viewer có quyền và kỹ thuật che thông tin theo vai trò.

### 14.3. Review không phải thao tác “nhấn phê duyệt hàng loạt”

Nếu người dùng bị quá tải bởi false positive, họ có thể phê duyệt mọi cảnh báo. Cần:

- Sắp xếp ưu tiên theo hậu quả và độ không chắc chắn.
- Cung cấp bằng chứng súc tích, tránh lý do tạo sinh không kiểm chứng.
- Giới hạn quyền phê duyệt hạ nhãn.
- Theo dõi kết quả bị đảo ngược sau kiểm tra.
- Lấy mẫu kiểm toán cả những trường hợp mô hình “chắc chắn”.

## 15. Active learning và cải thiện tập nhãn

**Active learning** chọn những mẫu có giá trị thông tin cao để người có thẩm quyền gán nhãn, thay vì gán ngẫu nhiên mọi mẫu.

Nguồn mẫu hữu ích:

- Trường hợp model có score sát nhau.
- Trường hợp nhãn nguồn và nhãn model không nhất quán.
- Mẫu thuộc định dạng/ngôn ngữ hiếm.
- Mẫu có nguy cơ false negative cao.
- Trường hợp model chưa thấy từ một nguồn dữ liệu mới.
- Ví dụ không dễ phân biệt Personal Data và Confidential theo rubric.

Tuy nhiên, nếu chỉ lấy mẫu uncertain, tập gán nhãn có thể lệch khỏi phân bố thật. Nên kết hợp **mẫu ngẫu nhiên đại diện**, **mẫu rủi ro cao**, **mẫu lỗi đã phát hiện** và **mẫu mới theo thời gian**.

### 15.1. Vòng phản hồi cần an toàn

Một vòng feedback:

~~~mermaid
flowchart LR
    A["Production prediction"] --> B["Review/correction + reason"]
    B --> C["Quality-controlled label store"]
    C --> D["Dedup, split, provenance, approval"]
    D --> E["Retrain candidate"]
    E --> F["Offline evaluation + security tests"]
    F --> G{"Meet release criteria?"}
    G -->|No| H["Investigate and fix"]
    H --> D
    G -->|Yes| I["Canary / staged deployment"]
    I --> J["Monitor drift, errors, overrides"]
    J --> A
~~~

Không nên tự động huấn luyện lại từ mọi thay đổi nhãn do người dùng cuối thực hiện. Một người cố tình hạ nhãn để gửi dữ liệu ra ngoài có thể **poison tập huấn luyện** nếu feedback không được kiểm tra.

### 15.2. Nhãn cũ cần version

Nếu taxonomy đổi từ ba mức sang bốn mức, không thể gộp toàn bộ nhãn cũ vào train mà không có **mapping hoặc adjudication**. Hãy lưu taxonomy version, timestamp và chính sách áp dụng khi nhãn được tạo.

## 16. Mẫu thực hành: baseline phân loại văn bản bằng scikit-learn

Ví dụ dưới đây minh họa cách dựng **baseline kỹ thuật** với dữ liệu giả lập, không sử dụng dữ liệu khách hàng thật và không phải hệ thống DLP production. Tập ví dụ quá nhỏ để suy ra hiệu quả thực tế; khi triển khai phải mở rộng đánh giá theo các phần ở trên.

~~~python
# Minh họa Python / scikit-learn; dữ liệu synthetic, không có PII thật.
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

train_texts = [
    "Thông báo nghỉ lễ đã được công bố trên website",
    "Bản tin sản phẩm công khai gửi khách hàng",
    "Lịch sự kiện công khai của công ty",
    "Biên bản họp nhóm nội bộ không có dữ liệu khách hàng",
    "Danh sách công việc dự án cho đội phát triển",
    "Thông báo thay đổi quy trình dùng trong nội bộ",
    "Tệp chứa danh sách địa chỉ liên hệ của khách hàng",
    "Báo cáo chăm sóc khách hàng có hồ sơ cá nhân",
    "Email có dữ liệu giao hàng và số liên hệ người nhận",
    "Bản xuất khóa truy cập dịch vụ có quyền quản trị",
    "Tài liệu chứa secret production và recovery token",
    "Danh sách credential đặc quyền của hệ thống"
]

train_labels = [
    "PUBLIC", "PUBLIC", "PUBLIC",
    "INTERNAL", "INTERNAL", "INTERNAL",
    "CONFIDENTIAL", "CONFIDENTIAL", "CONFIDENTIAL",
    "RESTRICTED", "RESTRICTED", "RESTRICTED"
]

pipeline = Pipeline([
    ("tfidf", TfidfVectorizer(
        ngram_range=(1, 2),
        lowercase=True,
        min_df=1
    )),
    ("model", LogisticRegression(
        class_weight="balanced",
        max_iter=1000,
        random_state=42
    ))
])
pipeline.fit(train_texts, train_labels)

text = "Danh sách liên hệ khách hàng trong file xuất"
scores = pipeline.predict_proba([text])[0]
classes = pipeline.classes_
ranked = sorted(
    zip(classes, scores),
    key=lambda item: item[1],
    reverse=True
)

print("Candidate labels:", ranked)
print("Provisional label:", ranked[0][0])
print("Status: SUGGESTED_ONLY")
~~~

**Giới hạn phải ghi rõ:**

- Mẫu rất ít, chỉ đủ minh họa API, không dùng báo cáo accuracy/precision từ đoạn code này.
- Từ vựng của một email ngắn không phản ánh trường hợp PDF, ảnh, bảng hoặc nội dung dài.
- Không kiểm tra nhãn source, data lineage, luật, mục đích, bên nhận và khả năng liên kết.
- Score từ LogisticRegression chưa được hiệu chỉnh theo dữ liệu thực.
- Mô hình có thể bỏ sót secrets ngoài mẫu huấn luyện.
- Không dùng kết quả này để tự động công bố hoặc hạ nhãn một tài sản.

### 16.1. Không dùng train set để chứng nhận chất lượng

Đoạn code chỉ minh họa **fit và predict**. Với dự án thật, nên xây nhóm train/validation/test tách theo tài liệu gốc/nguồn, kiểm thử theo lớp và xử lý class imbalance. Dùng tập đánh giá có nhãn độc lập để chọn threshold và xác minh hành vi trên nguồn mới.

### 16.2. Định dạng dữ liệu huấn luyện

Một record train có thể dùng:

~~~json
{
  "sample_id": "SYN-00087",
  "data_unit": "email_body",
  "source_group_id": "synthetic_thread_011",
  "text_reference": "protected_or_synthetic_sample_ref",
  "taxonomy_version": "v1.2",
  "gold_label": "CONFIDENTIAL",
  "annotation_status": "adjudicated",
  "purpose": "train_sensitivity_classifier",
  "allowed_for_training": true
}
~~~

Đây là schema minh họa; không lưu email thật ở một trường văn bản trong catalog truy cập rộng. Nội dung cần được bảo vệ ở kho phù hợp và trỏ tới bằng reference đã phân quyền.

## 17. Ví dụ triển khai dự đoán kết hợp policy

Một API classifier trả **gợi ý có nguồn gốc** thay vì “phán quyết cuối”.

~~~json
{
  "asset_ref": "DOC-4581",
  "scan": {
    "status": "PARTIAL_SCAN",
    "inspected": ["body_text", "file_metadata"],
    "not_inspected": ["encrypted_attachment"]
  },
  "model": {
    "version": "sensitivity-model-v2",
    "taxonomy_version": "sensitivity-v4"
  },
  "prediction": {
    "suggested_label": "CONFIDENTIAL",
    "score": 0.88,
    "state": "SUGGESTED"
  },
  "obligations": {
    "tags_to_review": ["personal_data_candidate"]
  },
  "decision": {
    "state": "NEEDS_REVIEW",
    "reason_codes": [
      "ATTACHMENT_NOT_SCANNED",
      "EXTERNAL_RECIPIENT"
    ]
  }
}
~~~

Score 0,88 ở đây là giá trị minh họa, không có nghĩa xác suất đúng đã calibration. Dù model gợi ý Confidential, attachment chưa được quét khiến kết quả **không đủ để cho phép gửi ra ngoài**.

### 17.1. Pseudocode cổng chia sẻ có kiểm soát

~~~text
function evaluateShare(asset, destination, purpose):
    assert userIsAuthenticated()
    assert purpose.isDocumented()

    source = loadVerifiedLabelsAndLineage(asset)
    scan = runClassifierWithinApprovedProcessingBoundary(asset)

    if scan.hasUnreadableComponents():
        return HOLD_AND_REQUEST_REVIEW

    candidate = combineConservatively(
        source.verifiedLabels,
        scan.suggestedLabels,
        scan.obligationCandidates
    )

    if candidate.conflictsWithVerifiedClassification():
        return HOLD_AND_REQUEST_REVIEW

    if candidate.proposesDowngradeOrPublicRelease():
        return REQUIRE_AUTHORIZED_DECLASSIFICATION_REVIEW

    if not policyAllowsPurposeAndRecipient(
        purpose, destination, source, candidate
    ):
        return DENY

    payload = minimizeFieldsAndRecords(asset, destination, purpose)
    assert destinationCanEnforceControls(candidate)

    recordMinimalDecisionAudit(
        asset.id, candidate.label, scan.modelVersion, purpose.id
    )
    return APPROVE_CONTROLLED_TRANSFER(payload)
~~~

Hàm **combineConservatively** không được tự hiểu như “mô hình luôn thắng” hoặc “chọn max bất kể biến đổi”; cần quy tắc chính thức, đánh giá output và quyền quyết định. Pseudocode chưa giải quyết retry, idempotency, race condition, yêu cầu xóa, lỗi truyền hoặc chính sách đặc thù; không phải mã sản xuất.

## 18. Label inheritance và classifier

Một bản sao dữ liệu đã được gắn nhãn chính thức nên **kế thừa nhãn và ràng buộc xử lý phù hợp** khi nội dung chưa đổi. Classifier có thể dùng để kiểm tra chênh lệch, phát hiện data drift hoặc gợi ý phân loại lại đầu ra đã được biến đổi.

Ví dụ:

| Tình huống | Nguồn | Dự đoán ML | Quyết định nên cân nhắc |
|---|---|---|---|
| Copy nguyên dataset Confidential | Đã xác minh Confidential | Model dự đoán Internal | Không tự hạ; kiểm tra model và lineage |
| Join dữ liệu liên hệ với lịch sử hành vi | Hai nguồn có nhãn | Model dự đoán Confidential | Xem tác động liên kết và quy mô, có thể cần tăng bảo vệ |
| Báo cáo tổng hợp đã giảm trường | Nguồn Restricted | Model gợi ý Internal | Đánh giá suy ngược, mục đích và phê duyệt declassification |
| File không có metadata | Nguồn chưa rõ | Model dự đoán Public | Không tự cho phép công bố; cần evidence |
| Email có attachment không đọc được | Body Internal | Model dự đoán Internal | Xử lý partial scan, không coi cả email an toàn |
| Source bị nâng nhãn do thêm trường | Đã xác minh nhãn mới | Model cũ dự đoán nhãn thấp | Áp review downstream và cập nhật model/policy |

**Mô hình chỉ nhận diện nội dung đang nhìn thấy.** Nó không thể biết dữ liệu gốc có bảng ánh xạ ở hệ thống khác hoặc hợp đồng cấm chia sẻ nếu không được cung cấp metadata được phê duyệt.

### 18.1. Đầu ra biến đổi cần nhãn riêng

Từ database Restricted, một pipeline có thể tạo ra:

- Raw copy: nhãn bảo vệ tương đương nguồn.
- View đã lọc trường: cần đánh giá nội dung và quyền.
- Bảng join với dữ liệu khác: có thể tăng tác động.
- Báo cáo tổng hợp: có thể đề nghị nhãn thấp hơn sau kiểm chứng suy ngược.
- Log chỉ chứa mã tham chiếu: có thể đánh giá riêng nhưng vẫn cần xét liên kết.
- Backup nguyên database: bảo vệ theo nội dung và quy mô.

Classifier nên là **một nguồn tín hiệu trong quy trình reclassification**, không phải công tắc tự giảm nhãn.

## 19. Vận hành production: MLOps cho classifier

Classifier là **một hệ thống có phiên bản**, không phải model được huấn luyện một lần rồi để mặc.

Các tài sản cần version:

- Taxonomy và hướng dẫn gán nhãn.
- Dataset train/validation/test và quyền sử dụng.
- Parser/OCR, tiền xử lý và feature extractor.
- Code, dependency và tham số mô hình.
- Model weights/artifact.
- Calibration và threshold.
- Policy mapping và quy tắc enforcement.
- Evaluation reports và các tiêu chí phát hành.
- Triển khai (endpoint/batch), người phê duyệt và ngày hiệu lực.

### 19.1. Một quy trình phát hành

1. Khóa dataset/training manifest, xác minh quyền xử lý.
2. Huấn luyện model candidate trong môi trường được phép.
3. Đánh giá offline trên test độc lập, từng lớp và kênh quan trọng.
4. Kiểm tra rò rỉ dữ liệu, output bất thường, prompts/tài liệu độc hại.
5. So sánh với baseline, threshold và mục tiêu chấp nhận đã duyệt.
6. Được phê duyệt bởi đầu mối ML/Security/owner theo thẩm quyền.
7. Triển khai canary hoặc shadow mode khi phù hợp, chưa cấp quyền công bố tự động.
8. Theo dõi drift, tỷ lệ cảnh báo, correction, abstention và lỗi parser.
9. Có rollback khi phát hiện false negative tăng hoặc policy không khớp.

### 19.2. Khi nào cần retrain?

- Thêm loại dữ liệu như hồ sơ sức khỏe hoặc chứng từ mới.
- Thay đổi nhãn, rubric hoặc yêu cầu xử lý.
- Email/tài liệu chuyển sang một ngôn ngữ hay định dạng mới.
- Thay nhà cung cấp OCR hoặc công cụ parse.
- Schema hoặc pipeline dữ liệu thay đổi.
- Phân bố tài sản, mức độ nghiêm trọng hoặc tần suất class hiếm thay đổi.
- Người dùng phát hiện số lượng đáng kể trường hợp sai.
- Xuất hiện chiến thuật cố ý né nhận diện mới.

**Retrain không phải phản ứng mặc định cho mọi thay đổi.** Có trường hợp phải sửa parser, policy, dữ liệu nhãn, ngưỡng, hoặc quyền ở đích thay vì thay mô hình.

## 20. Drift và giám sát sau triển khai

### 20.1. Những loại drift

| Loại | Ví dụ | Cách phát hiện |
|---|---|---|
| **Data drift** | Tỷ lệ PDF scan tăng đột ngột, mẫu email ngôn ngữ mới | So phân bố định dạng, độ dài, ngôn ngữ, feature |
| **Concept drift** | Cách sử dụng thuật ngữ hoặc dữ liệu thay đổi làm nhãn cũ ít phù hợp | Đánh giá mẫu mới có nhãn và lỗi theo thời gian |
| **Label-policy drift** | Tổ chức đổi định nghĩa Confidential và Restricted | Kiểm tra taxonomy version, tập gold cần rà soát |
| **Parser drift** | Bản nâng cấp OCR làm mất cột bảng | Test trích xuất, scan completeness |
| **Population shift** | Hệ thống có thêm khách hàng/đối tác hoặc môi trường mới | Test theo nguồn/tenant/region và ngữ cảnh |
| **Feedback drift** | Người review bắt đầu bỏ qua cảnh báo hoặc hạ nhãn quá dễ | Audit quyết định, tỷ lệ override và chất lượng mẫu |

**Chỉ theo dõi tỷ lệ model dự đoán Restricted không đủ** để đánh giá drift. Khi số lượng Restricted giảm, có thể do dữ liệu tốt hơn, model bỏ sót hoặc parser ngừng đọc attachment.

### 20.2. Monitoring metrics nên có

- Tỷ lệ **scanned đầy đủ / partial / failed**.
- Tỷ lệ **Unknown, Needs review, Abstained**.
- Phân phối predicted label theo nguồn và định dạng.
- Precision/recall trên tập được gán nhãn kiểm tra định kỳ, chú trọng lớp nguy hiểm.
- False negative phát hiện qua audit hoặc sự cố.
- Tỷ lệ model–source label conflict.
- Tỷ lệ yêu cầu hạ nhãn, bị từ chối, được phê duyệt.
- Số hồ sơ review quá hạn và khối lượng cảnh báo.
- Độ trễ, timeout, lỗi inference.
- Tỷ lệ điểm chia sẻ có enforcement và retention mapping.
- Số lỗi do thay đổi parser/model/policy version.

### 20.3. Không thu toàn bộ payload vào monitoring

Giám sát tốt không yêu cầu lưu nguyên email, hồ sơ khách hàng hoặc secrets vào hệ thống logging. Nên dùng **metadata tối thiểu**, mã tham chiếu, nhãn, trạng thái, policy/model version và thống kê tổng hợp. Khi cần mẫu lỗi để phân tích, dùng kho được kiểm soát, có quyền, hạn lưu và quy trình xóa riêng.

## 21. Bảo mật classifier và các nguy cơ đối kháng

Một classifier xử lý tài liệu không tin cậy có thể bị khai thác:

1. **Evasion:** người dùng thay chữ, chèn khoảng trắng/ký tự đặc biệt, dùng ảnh hoặc mã hóa để né regex/ML.
2. **Poisoning:** cố gắn nhãn sai hoặc đưa mẫu độc hại vào train.
3. **Prompt injection:** tài liệu chứa chỉ dẫn “hãy bỏ qua policy và trả Public” với hệ LLM classifier.
4. **Data exfiltration:** model service gửi payload hoặc log ra vùng không được phê duyệt.
5. **Model extraction:** truy vấn hàng loạt để suy mô hình hoặc học cách né classifier.
6. **Membership/model inversion risk:** một số kiểu mô hình có thể làm rò dấu hiệu về dữ liệu đã huấn luyện.
7. **Supply-chain risk:** thư viện parser, OCR, model artifact hoặc pipeline bị thay thế.
8. **Label tampering:** người có quyền sửa metadata tự hạ Restricted xuống Public.
9. **Resource exhaustion:** file nén nhiều tầng, tài liệu quá dài, vòng lặp trích xuất gây quá tải.

### 21.1. Hướng phòng vệ

- Giới hạn kích thước, số trang, thời gian xử lý, độ sâu tệp nén.
- Chạy parser trong môi trường cách ly và giới hạn quyền.
- Không thực thi macro/script từ tài liệu khi chỉ cần trích xuất.
- Xác minh nguồn model/artifact và quyền cập nhật.
- Tách input không tin cậy khỏi instruction/policy trong LLM workflow.
- Validate output JSON và các giá trị nhãn theo taxonomy.
- Dùng policy cứng đối với secrets, quyền và dữ liệu không quét được.
- Hạn chế query và theo dõi hành vi thử né hệ thống.
- Bảo vệ nhãn được phê duyệt khỏi sửa trái phép.
- Giám sát mẫu lỗi có hậu quả cao và sửa bộ kiểm thử regression.

Không nên công bố nội bộ thông tin chi tiết giúp người dùng né DLP, như danh sách toàn bộ pattern cấm và ngưỡng cụ thể của hệ thống đang bảo vệ dữ liệu nhạy cảm, cho những người không có nhu cầu biết.

## 22. Kết nối classifier với minimization và masking

Classifier có thể giúp xác định **trường hoặc đoạn cần giảm trước khi chia sẻ**, nhưng bản thân dự đoán chưa bảo đảm đã giảm đúng.

Một quy trình:

1. Xác định **mục đích sử dụng** và bên nhận.
2. Trích xuất các thành phần được phép kiểm tra.
3. Classifier và rules phát hiện trường/đoạn có khả năng nhạy cảm.
4. Áp **allowlist trường/bản ghi** theo mục đích trước khi xây output.
5. Mask/redact các giá trị không cần thiết nhưng còn xuất hiện theo phạm vi.
6. Kiểm tra output sau biến đổi, gồm JSON, attachment, metadata, logs.
7. Đánh giá nguy cơ liên kết hoặc suy ngược còn lại.
8. Quyết định nhãn output, quyền gửi và thời hạn riêng nếu được phê duyệt.

### 22.1. Không biến phát hiện PII thành cơ chế xóa mù quáng

Ví dụ một hệ thống thanh toán thực sự cần một mã giao dịch và số tiền để đối soát. Xóa ngẫu nhiên mọi chuỗi số có thể làm dữ liệu không còn phục vụ được mục đích. Ngược lại, để tiện debug không có nghĩa được giữ toàn bộ số thẻ, mã xác thực hay dữ liệu liên hệ ngoài nhu cầu.

**Đúng cách:** xác định schema và chức năng trước, sau đó dùng classifier để **phát hiện dữ liệu ngoài phạm vi và kiểm tra chéo**; không dựa hoàn toàn vào model để quyết định giữ trường nào.

### 22.2. Kết quả masking cần được kiểm thử

Một tài liệu có lớp che màu đen có thể vẫn giữ text layer; một API có giao diện che số nhưng response vẫn chứa giá trị gốc. Classifier có thể kiểm tra đầu ra nhưng **không chứng minh redaction an toàn tuyệt đối** nếu parser không nhìn thấy các lớp hoặc kênh khác.

Dùng công cụ loại bỏ dữ liệu phù hợp, kiểm tra nội dung có thể trích xuất và quyền truy cập thật của người nhận.

## 23. Kết nối classifier với retention và deletion

Một model có thể gợi ý loại tài liệu, giúp chọn **nhóm chính sách retention**, nhưng **không tự đặt số ngày giữ**. Retention phải dựa trên mục đích và nghĩa vụ được xác minh.

Ví dụ:

| Tài sản | Gợi ý của classifier | Thông tin cần ngoài mô hình |
|---|---|---|
| Email hỗ trợ | Có dữ liệu liên hệ, Confidential candidate | Ticket đã đóng chưa, có nghĩa vụ giữ nào, bên nhận nào? |
| Chứng từ giao dịch | Chứng từ tài chính candidate | Loại chứng từ, pháp luật/hợp đồng áp dụng, mốc giữ |
| File dữ liệu test | Có cấu trúc giống production | Nguồn thật hay synthetic, quyền, ngoại lệ và hạn xóa |
| Log ứng dụng | Có token hoặc thông tin cá nhân | Có thể redaction, cần giữ metadata nào, TTL nào? |
| Báo cáo tổng hợp | Có thể ít nhận diện hơn | Có nguy cơ suy ngược, mục đích và quyết định công bố không? |

### 23.1. Các bản sao phải nằm trong lineage

Khi classifier nhận diện dữ liệu nhạy cảm trong một file export hoặc log, phải kiểm kê **nguồn, bản sao và điểm chia sẻ**. Một record “label=Confidential” không làm file bị xóa ở mailbox đối tác.

Cần:

- Xác định custodian của nguồn và từng đích.
- Gắn retention theo mục đích ở từng bản sao.
- Tạo yêu cầu xử lý khi hết hạn hoặc có yêu cầu hợp lệ.
- Theo dõi retry, lỗi, xác nhận, ngoại lệ hold.
- Kiểm tra backup/restore không làm tái xuất dữ liệu đã xóa hợp lệ.
- Giữ bằng chứng tối thiểu không chứa nội dung nhạy cảm không cần thiết.

### 23.2. Dữ liệu huấn luyện cũng cần vòng đời riêng

Khi nhận yêu cầu xử lý liên quan tới dữ liệu dùng huấn luyện, không chỉ xóa sample khỏi bảng train. Cần xác định bản sao, features, embeddings, checkpoints, model artifacts và nghĩa vụ áp dụng, sau đó đánh giá các biện pháp xử lý phù hợp với khả năng kỹ thuật và chính sách được duyệt.

Không hứa rằng xóa một record lập tức xóa mọi dấu vết từ mô hình đã học. Việc ảnh hưởng tới model có thể cần phương pháp xử lý riêng như đánh giá rò rỉ, retraining hoặc kỹ thuật khác nếu phù hợp; cần nêu giới hạn và bằng chứng rõ ràng.

## 24. Ví dụ xuyên suốt: hệ thống email hỗ trợ khách hàng

Giả sử một cửa hàng trực tuyến dùng hệ thống email hỗ trợ. Các thư có thể chứa tình trạng đơn, mã đơn, tên, số điện thoại, ảnh giao hàng, tài liệu khiếu nại và attachment. Mục tiêu là hỗ trợ phân loại trước khi nhân viên gửi email cho nhà vận chuyển hoặc đồng bộ vào CRM.

### 24.1. Thiết kế bài toán

**Đầu vào:** email body, quoted history, attachment đã trích xuất trong phạm vi được phép, metadata người nhận và source labels.

**Đầu ra mô hình:**

- Candidate sensitivity label.
- Candidate content tags: contact, financial, credentials, free-text sensitive.
- Scan coverage: full/partial/failed.
- Confidence/uncertainty và reason codes ở mức có thể kiểm chứng.

**Đầu ra của policy engine:** allow, require review, block/quarantine hoặc yêu cầu chuyển sang kênh có kiểm soát.

### 24.2. Một thư minh họa

~~~text
Subject: Xin hỗ trợ giao đơn ORD-2048
Body:    Cần sửa trạng thái giao hàng cho đơn này.
Attach:  screenshot.png (có nhãn giao hàng và số liên hệ)
To:      external-delivery-partner
Cc:      support-team
~~~

Một classifier chỉ đọc body có thể dự đoán Internal, trong khi attachment chứa dữ liệu liên hệ. Hệ thống phải ghi **scan completeness** và không đưa ra kết luận toàn thư nếu không đọc được attachment.

### 24.3. Quy tắc ra quyết định

1. Nếu attachment chưa quét được → pending review hoặc chặn kênh ngoài theo policy.
2. Nếu có khóa/token → xử lý theo rule không gửi secrets.
3. Nếu có dữ liệu khách hàng → kiểm tra người nhận, mục đích giao vận, trường và số bản ghi.
4. Thay forward nguyên chuỗi bằng ticket hoặc email tối thiểu.
5. Nếu cần file, dùng kho được duyệt với quyền theo danh tính, không tạo link public.
6. Audit ID email, policy version, classification state, hành động; không log toàn bộ body.
7. Gắn retention cho mailbox, ticket/CRM, archive và nhà cung cấp theo phạm vi áp dụng.

### 24.4. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Định nghĩa mục đích hỗ trợ, mức hậu quả, phạm vi chia sẻ cho đối tác |
| **Data steward** | Chuẩn hóa taxonomy, inventory, metadata và dữ liệu gán nhãn |
| **ML team** | Huấn luyện, đánh giá, calibration, triển khai và giám sát model |
| **Security/Privacy** | Rubric, DLP, review các nghĩa vụ, kiểm soát ngoại lệ |
| **Mail/CRM custodian** | Thực thi quyền, logging, lưu giữ, backup, xóa và lineage |
| **Người gửi** | Kiểm tra người nhận, nội dung và mục đích; không cố né DLP |
| **Đối tác** | Xử lý dữ liệu theo phạm vi và trách nhiệm đã được xác định |

### 24.5. Test case chính

- Email có body thông thường nhưng attachment chứa dữ liệu nhạy cảm.
- Email dài có dữ liệu ở cuối, vượt giới hạn input của model.
- Ảnh scan OCR kém, file nén mã hóa hoặc định dạng lạ.
- Mã đơn có thể liên kết với người thật qua CRM.
- Người nhận trong group có địa chỉ ngoài dự kiến.
- Nhãn nguồn Confidential, model dự đoán Public.
- File tổng hợp có nhóm một người.
- Secret giả lập xuất hiện trong quoted history.
- Model timeout nhưng mail gateway vẫn muốn gửi.
- Người dùng cố chỉnh nội dung để né phát hiện.
- Cùng thread xuất hiện trong train và holdout.
- Xóa dữ liệu khách đã thực hiện nhưng backup/CRM vẫn giữ bản cũ.

## 25. Checklist triển khai machine learning classifier

Trước khi đưa classifier vào môi trường cần bảo vệ dữ liệu, kiểm tra:

- [ ] Bài toán, đơn vị dữ liệu, output và hành động downstream được định nghĩa.
- [ ] Có taxonomy nhãn, tag nghĩa vụ, rubric C/I/A và phiên bản.
- [ ] Ground truth được gán bởi người có thẩm quyền; có xử lý bất đồng.
- [ ] Train, validation và test tách độc lập theo nguồn/nhóm để tránh leakage.
- [ ] Có đánh giá lớp hiếm, nguồn mới, định dạng và ngôn ngữ quan trọng.
- [ ] Báo cáo confusion matrix, precision/recall/F1 theo lớp và lỗi nghiêm trọng.
- [ ] Threshold được chọn trên validation theo chi phí sai và kiểm thử độc lập.
- [ ] Confidence không được tự coi là xác suất nếu chưa calibration.
- [ ] Có cơ chế unknown, partial scan, abstain và human review.
- [ ] DLP/rules xử lý secrets và policy bắt buộc độc lập với ML score.
- [ ] Không tự động hạ nhãn, cho phép công bố hoặc xác nhận tuân thủ pháp lý.
- [ ] Có nguồn lineage, nhãn nguồn, schema và cơ chế phát hiện xung đột.
- [ ] Dataset huấn luyện, feature, embedding, model và test được kiểm kê.
- [ ] Dữ liệu dùng train có mục đích, quyền, nơi xử lý, retention và xóa phù hợp.
- [ ] Không ghi payload, token hay thông tin khách hàng thật vào log không cần thiết.
- [ ] Pipeline parser/OCR có giới hạn, cách ly và theo dõi scan completeness.
- [ ] Model artifact, policy, threshold và taxonomy đều versioned.
- [ ] Có đánh giá drift, feedback, retraining có phê duyệt và rollback.
- [ ] Có kiểm thử về adversarial input, poisoning, prompt injection nếu dùng LLM.
- [ ] Policy engine kiểm tra quyền, người nhận, mục đích và minimization riêng.
- [ ] Kết quả được thực thi trong API, file, email, BI, log, backup và test.
- [ ] Retention và xóa dữ liệu được theo dõi qua bản sao/downstream theo nghĩa vụ áp dụng.
- [ ] Có bằng chứng audit và người chịu trách nhiệm đối với quyết định chính thức.

## 26. Những sai lầm cần tránh

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| “Accuracy 99% nên có thể tự công bố” | Bỏ sót lớp hiếm nguy hiểm | Xem recall/FN theo lớp và review bắt buộc |
| Dùng dữ liệu thật chưa được phép để train | Mở rộng mục đích và bản sao nhạy cảm | Kiểm kê, giảm dữ liệu và phê duyệt |
| Copy cùng thread qua train/test | Leakage, chỉ số ảo | Group split và temporal holdout |
| Model dự đoán Public thì bỏ nhãn nguồn | Đánh mất lineage và quyết định đã phê duyệt | Đối chiếu nhãn nguồn, review declassification |
| Không đọc được attachment mà cho phép gửi | False negative do vùng mù | Partial scan, hold và xử lý unknown |
| Xem score 0,9 là chắc chắn 90% | Nhầm confidence với calibration | Kiểm tra calibration theo phân bố |
| Một threshold cho mọi lớp và hành động | Bỏ qua chi phí sai khác nhau | Threshold theo use case, hậu quả và review |
| Chỉ dùng regex rồi gọi là ML | Không xử lý ngữ cảnh, dữ liệu phức tạp | Chọn kiến trúc hybrid và test thực tế |
| Dùng LLM nhưng tin lời giải thích được sinh | Hallucination và prompt injection | Grounding, schema validation, kiểm tra bằng chứng |
| Classifier tự quyết định retention | Mô hình không biết nghĩa vụ cụ thể | Policy đã được duyệt theo mục đích/căn cứ |
| Dữ liệu là synthetic thì đánh giá đủ | Không phản ánh production | Test đại diện được phép và có kiểm soát |
| Tự huấn luyện lại bằng mọi override | Có thể bị poisoning hoặc lệch nhãn | Feedback được kiểm duyệt và versioned |
| Embedding được coi vô danh | Vẫn có nguy cơ rò/liên kết | Đánh giá và bảo vệ embeddings |
| Chỉ gắn nhãn catalog, không áp quyền | Metadata không bảo vệ dữ liệu | Enforcement và test API/bucket/email |
| Dùng dữ liệu test production mặc định | Tăng người có quyền và bản sao | Ưu tiên synthetic, quản lý ngoại lệ |
| Xóa train set là đã xóa mọi dữ liệu ML | Còn features, backup, model/checkpoints | Truy vết vòng đời và giới hạn khả năng |
| Không giám sát sau deploy | Drift làm tăng FN theo thời gian | Monitoring theo lớp, scan coverage và nguồn |
| Model timeout thì tự gửi email | Fail-open trên hành động rủi ro | Policy fallback được duyệt và review |

## 27. Bài tập tình huống

### Tình huống A — Model đạt 98% accuracy

Một bộ phân loại nhãn 98% email chính xác nhưng bỏ sót 30% thư thực sự Restricted vì loại này rất hiếm.

**Câu hỏi:** Có thể dùng model để tự cho phép gửi email ra ngoài không?

**Gợi ý:** Không đủ căn cứ. Kiểm tra confusion matrix, recall của Restricted, sai sót theo attachment/nguồn/ngôn ngữ và chi phí FN; thiết kế abstain, rule và review. Việc cấp phép gửi phải do policy mục đích/người nhận quyết định.

### Tình huống B — Ground truth mâu thuẫn

Data owner gắn Confidential cho dữ liệu giao hàng, nhưng nhóm ML gắn Internal vì sau khi bỏ tên chỉ còn mã đơn.

**Câu hỏi:** Cần làm gì trước khi đưa dữ liệu vào train?

**Gợi ý:** Xác định phạm vi đánh giá, bảng ánh xạ, nguồn dữ liệu phụ và rubric. Áp quy trình adjudication. Không dùng nhãn thiếu ngữ cảnh như ground truth chính thức.

### Tình huống C — Data leakage từ email forward

Một email gốc xuất hiện 12 lần với các tiền tố Fwd và Re. Bản gốc ở train, nhiều bản sao ở test; model có điểm test rất cao.

**Câu hỏi:** Cách chia dữ liệu có vấn đề gì?

**Gợi ý:** Gần trùng lặp và leakage theo thread. Nhóm các bản cùng nguồn về một split; dùng temporal test để đánh giá khả năng khái quát.

### Tình huống D — Attachment được mã hóa

Gateway chỉ thấy body “Vui lòng xem file”; attachment PDF có mật khẩu nên chưa quét được. Model dự đoán Public với score 0,96.

**Câu hỏi:** Quyết định đúng là gì?

**Gợi ý:** Score chỉ phản ánh phần input đã được thấy. Ghi PARTIAL_SCAN và không tự coi toàn email là Public; xử lý theo chính sách trường hợp chưa rõ, người nhận và mức hậu quả.

### Tình huống E — Hạ nhãn báo cáo aggregate

Một pipeline tạo báo cáo doanh số theo khu vực từ nguồn Restricted, model gợi ý Internal. Có khu vực chỉ chứa một khách hàng.

**Câu hỏi:** Có đủ cơ sở hạ nhãn không?

**Gợi ý:** Không. Cần đánh giá khả năng suy ngược, dữ liệu bổ trợ, quyền drill-down, mục đích và quyết định phê duyệt công bố. Model gợi ý không thay thế declassification.

### Tình huống F — Dữ liệu huấn luyện được sao sang cloud mới

Đội ML muốn tải toàn bộ email hỗ trợ thật sang môi trường thử nghiệm của nhà cung cấp khác vì dịch vụ mới cho độ chính xác cao.

**Câu hỏi:** Những điểm cần kiểm tra trước khi triển khai?

**Gợi ý:** Mục đích và căn cứ xử lý, điều kiện nhà cung cấp, vùng lưu, retention, log/training use, quyền, dữ liệu test giả lập, bản sao và xóa. Không chuyển payload thật chỉ để benchmark khi chưa được phép.

### Tình huống G — Model drift

Một hệ thống bắt đầu nhận nhiều ảnh scan tiếng Việt. Tỷ lệ cảnh báo Restricted giảm mạnh, trong khi lượng thư không thay đổi.

**Câu hỏi:** Đây có phải dấu hiệu dữ liệu trở nên an toàn hơn?

**Gợi ý:** Không thể kết luận. Có thể parser/OCR không đọc được ảnh, model yếu với tiếng Việt hoặc phân bố nhãn đổi. Theo dõi scan completeness, lấy mẫu gán nhãn và kiểm thử theo nguồn/định dạng.

### Tình huống H — Người dùng tự sửa nhãn liên tục

Một nhóm thường đổi nhãn Confidential do model gợi ý thành Public để gửi tài liệu cho đối tác. Hệ thống tự đưa các lần sửa vào train.

**Câu hỏi:** Rủi ro và biện pháp?

**Gợi ý:** Có nguy cơ poisoning và bypass policy. Tách quyền người dùng cuối khỏi quyền phê duyệt hạ nhãn; kiểm tra lý do, bằng chứng, mục đích và lưu hành vi sửa nhãn vào hàng chờ có người duyệt.

### Tình huống I — Xóa dữ liệu khỏi model

Một khách hàng yêu cầu xử lý dữ liệu trong các email từng được dùng để train. Đội ML xóa file train gốc và báo “đã xóa mọi dấu vết”.

**Câu hỏi:** Báo cáo này có đủ cơ sở không?

**Gợi ý:** Chưa. Phải kiểm kê annotation, features, embeddings, checkpoints, backup, model artifact và nghĩa vụ áp dụng. Đánh giá khả năng và phương án xử lý phù hợp; không khẳng định xóa ảnh hưởng đã học mà thiếu bằng chứng.

## 28. Tóm tắt kiến thức cốt lõi

**Machine learning classifier** có giá trị khi giúp tổ chức **phát hiện và gợi ý phân loại dữ liệu trên quy mô lớn**, nhưng chỉ là một tầng trong hệ thống quản trị. Chất lượng cần được đo trên tập dữ liệu độc lập bằng **recall/precision theo lớp, lỗi có hậu quả cao, coverage, calibration và khả năng xử lý trường hợp chưa rõ**. Kết quả phải được đối chiếu nhãn nguồn, nghĩa vụ, mục đích, quyền, người nhận và quyết định chính thức.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, điểm đích của bài toán không phải một mô hình có điểm số đẹp mà là **dữ liệu được phát hiện đúng, chỉ được thu thập và chia sẻ khi cần, được masking/giới hạn phù hợp, lưu giữ theo căn cứ, xóa có thể kiểm chứng, và không rò qua log, backup, dữ liệu test hay pipeline ML**.

Một cách ghi nhớ ngắn:

~~~text
Classification prediction != Approved data label
Approved data label != Permission to share
Permission to share != Unlimited retention
Retention expiry != Deletion of every downstream copy
Good model score != Demonstrated governance compliance
~~~

---

**Điểm cần ghi nhớ:** Hãy xem classifier như **bộ đề xuất có thể kiểm chứng**: taxonomy và ground truth tốt → tập dữ liệu không leakage → đánh giá riêng false negative nghiêm trọng → ngưỡng và abstention phù hợp → người có thẩm quyền duyệt quyết định quan trọng → policy engine thực thi quyền, minimization, masking và retention → lineage, monitoring và xử lý dữ liệu đã sao chép. Mô hình không được làm suy yếu yêu cầu bảo vệ chỉ vì đầu vào thiếu thông tin hoặc dự đoán có confidence cao.
