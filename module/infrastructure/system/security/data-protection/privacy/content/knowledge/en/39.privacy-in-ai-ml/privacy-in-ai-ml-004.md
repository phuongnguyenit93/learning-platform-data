# Dữ liệu đầu vào của mô hình

Một mô hình AI có thể tạo câu trả lời đúng và nhanh nhưng vẫn gây rủi ro quyền riêng tư nếu dữ liệu đầu vào chứa thông tin cá nhân không cần thiết, không rõ nguồn gốc hoặc được dùng ngoài mục đích đã xác định. Ví dụ, nhóm phát triển muốn huấn luyện trợ lý chăm sóc khách hàng bằng cách tải toàn bộ lịch sử hội thoại lên nền tảng bên ngoài. Trong dữ liệu có tên, địa chỉ, số đơn hàng, thông tin sức khỏe và cả những nội dung người dùng chỉ chia sẻ để nhận hỗ trợ. Nếu không kiểm soát đầu vào, dữ liệu có thể đi vào tập huấn luyện, prompt log, kho truy xuất, embedding hoặc bản sao do nhà cung cấp lưu giữ.

Trong chương **Privacy trong Machine Learning và AI** của học phần **Bảo vệ dữ liệu và quyền riêng tư** (`SECURITY_DATA_PROTECTION_PRIVACY`), **dữ liệu đầu vào của mô hình** gồm dữ liệu được dùng để huấn luyện, tinh chỉnh, đánh giá, truy xuất, cung cấp ngữ cảnh hoặc gửi vào mô hình khi suy luận. Bài học xem xét toàn bộ vòng đời từ nguồn thu thập, mục đích và quyền sử dụng đến giảm thiểu, biến đổi, truyền tải, lưu trữ, xóa và giám sát rủi ro. Trọng tâm là áp dụng **Privacy by Design** trước khi dữ liệu đi vào pipeline AI/ML.

Sau bài này, người học có thể:

1. Phân biệt các loại dữ liệu đầu vào trong huấn luyện, fine-tuning, RAG, đánh giá và inference.
2. Kiểm tra nguồn gốc, mục đích, điều kiện sử dụng, chất lượng và tính cần thiết của từng tập dữ liệu.
3. Nhận diện dữ liệu nhạy cảm, định danh trực tiếp/gián tiếp, dữ liệu suy luận và các thuộc tính proxy.
4. Thiết kế biện pháp giảm dữ liệu, giả danh, ẩn danh hóa phù hợp và kiểm soát prompt/embedding.
5. Xây dựng pipeline có kiểm soát truy cập, kiểm tra đầu vào, lưu giữ, xóa và bằng chứng quản trị.

## 1. Dữ liệu đầu vào của mô hình là gì?

Trong hệ thống ML/AI, dữ liệu đầu vào không chỉ là file CSV dùng huấn luyện. Cần xem xét **mọi dữ liệu được đưa vào một thành phần mô hình hoặc hệ thống bao quanh mô hình**:

| Nhóm đầu vào | Ví dụ | Rủi ro quyền riêng tư điển hình |
|---|---|---|
| **Training data** | Văn bản, ảnh, âm thanh, giao dịch, hành vi, dữ liệu gắn nhãn. | Dữ liệu cá nhân được đưa vào mô hình, có khả năng bị ghi nhớ hoặc tái tạo. |
| **Fine-tuning data** | Hội thoại hỗ trợ đã tuyển chọn, cặp câu hỏi/trả lời, phản hồi người dùng. | Dữ liệu thật có thể chuyển từ mục đích hỗ trợ sang mục đích cải thiện mô hình. |
| **Validation/test data** | Tập kiểm tra chất lượng, đánh giá độ chính xác hoặc safety. | Bản sao dữ liệu thật nằm trong môi trường test, báo cáo, notebook và log. |
| **Prompt/inference input** | Câu hỏi, file tải lên, đoạn hội thoại và nội dung người dùng nhập. | Thông tin nhạy cảm có thể được gửi đến dịch vụ mô hình hoặc lưu trong telemetry. |
| **RAG/context data** | Tài liệu nội bộ, hồ sơ khách hàng, bài viết và kết quả truy xuất. | Mô hình nhận thông tin mà người hỏi hoặc tài khoản gọi không có quyền đọc. |
| **Feature data** | Độ tuổi, tần suất mua, vị trí gần đúng, lịch sử tương tác. | Ghép trường có vẻ ít nhạy cảm tạo suy luận về một cá nhân. |
| **Labels/annotations** | Nhãn cảm xúc, năng lực, mức độ rủi ro, kết quả kiểm duyệt. | Gắn nhãn sai, nhạy cảm hoặc gây bất lợi cho cá nhân. |
| **Embeddings/vector data** | Vector biểu diễn văn bản, ảnh hoặc hồ sơ. | Có thể liên kết, truy xuất hoặc làm lộ thông tin; không mặc nhiên là dữ liệu ẩn danh. |
| **Synthetic/augmented data** | Dữ liệu tổng hợp, dữ liệu biến đổi hoặc mẫu sinh từ dữ liệu thật. | Có thể giữ lại mẫu hiếm, đặc điểm hoặc thông tin gần như nguyên bản từ dữ liệu nguồn. |

Một pipeline thực tế có thể nối nhiều nhóm trên: dữ liệu từ ứng dụng được làm sạch, biến thành feature, đưa vào tập huấn luyện, lưu trong feature store, dùng để đánh giá, rồi kết quả hoặc embedding lại được dùng cho truy xuất. **Tạo một bản sao mới hay đổi định dạng không làm mất trách nhiệm bảo vệ dữ liệu cá nhân**.

### Phân biệt dữ liệu và mục đích sử dụng

Một trường dữ liệu có thể được xử lý trong nhiều hoạt động, mỗi hoạt động có mục đích và điều kiện riêng. Ví dụ:

| Dữ liệu | Mục đích ban đầu | Mục đích AI/ML đề xuất | Điều cần đánh giá |
|---|---|---|---|
| Hội thoại khách hàng | Giải quyết yêu cầu hỗ trợ | Fine-tune chatbot | Có được phép dùng lại không? Có cần loại thông tin nhận dạng? |
| Vị trí giao hàng | Giao hàng | Dự đoán thói quen sinh hoạt | Có thực sự cần vị trí chi tiết? Hậu quả suy luận là gì? |
| Bài làm học sinh | Chấm bài và phản hồi | Ước lượng năng lực dài hạn | Trẻ/người đại diện đã được thông tin thế nào? Có nguy cơ gắn nhãn sai? |
| Hồ sơ ứng tuyển | Đánh giá ứng viên cho vị trí | Huấn luyện xếp hạng ứng viên tương lai | Điều kiện xử lý, công bằng, thời hạn và quyền phản đối ra sao? |

**Dữ liệu đã được tổ chức thu thập hợp lệ cho mục đích A không tự động được phép dùng cho mục đích B.** Trước khi tái sử dụng, cần đánh giá mục đích cụ thể, điều kiện/căn cứ xử lý theo pháp luật áp dụng, thông báo minh bạch, quyền của chủ thể, hợp đồng với bên nhận và mức độ cần thiết.

## 2. Bản đồ vòng đời dữ liệu đầu vào

```mermaid
flowchart TD
    A[Nguồn dữ liệu] --> B[Đăng ký nguồn và mục đích]
    B --> C[Đánh giá quyền sử dụng và rủi ro]
    C --> D[Thu thập / tiếp nhận]
    D --> E[Kiểm tra, lọc và giảm dữ liệu]
    E --> F[Giả danh / biến đổi phù hợp]
    F --> G[Tách tập train / validation / test]
    G --> H[Feature store / training / RAG]
    H --> I[Đánh giá và triển khai]
    I --> J[Giám sát, truy cập và sử dụng]
    J --> K[Lưu giữ, thu hồi và xóa]
    K --> L[Kiểm chứng, ghi nhận và cải tiến]
    C -->|Không đủ điều kiện| X[Tạm dừng / thay nguồn / loại bỏ]
    E -->|Dữ liệu không phù hợp| X
```

Mỗi chặng cần chỉ rõ người chịu trách nhiệm, hệ thống lưu, bên nhận, mục đích, dữ liệu phát sinh và cách xử lý khi chủ thể thay đổi quyền hoặc dữ liệu không còn cần thiết. Không nên đợi đến lúc huấn luyện xong mới hỏi liệu dữ liệu có được dùng hay không.

### Các điểm kiểm soát theo vòng đời

| Giai đoạn | Câu hỏi bắt buộc |
|---|---|
| Nguồn | Dữ liệu đến từ ai, hệ thống nào, bên thứ ba nào và thu theo cách nào? |
| Quyền sử dụng | Có quyền/điều kiện phù hợp cho đúng mục đích AI/ML, phạm vi và người nhận không? |
| Tiếp nhận | Có cần nhận toàn bộ bản ghi hay chỉ trường/dải dữ liệu tối thiểu? |
| Chuẩn bị | Có lọc định danh, nội dung tự do, dữ liệu nhạy cảm, bản ghi trùng và mẫu không liên quan? |
| Chia tập | Dữ liệu của cùng cá nhân có bị rò giữa train/test hoặc giữa các tập không? |
| Huấn luyện/truy xuất | Ai được chạy job, xem dữ liệu, đọc embedding và tải checkpoint? |
| Đánh giá | Báo cáo, prompt, notebook và lỗi có chứa dữ liệu thật không? |
| Vận hành | Input trực tiếp có bị log, lưu, dùng lại hoặc chuyển sang mô hình bên ngoài không? |
| Kết thúc | Làm thế nào xóa dữ liệu nguồn, bản sao, feature, embedding, cache và xử lý mô hình đã học? |

## 3. Xác định nguồn gốc, quyền sử dụng và mục đích

Một tập dữ liệu chỉ nên đi vào pipeline khi tổ chức biết **nó đến từ đâu, ai chịu trách nhiệm, dùng để làm gì và điều kiện nào giới hạn việc sử dụng**.

### Hồ sơ tối thiểu cho một nguồn dữ liệu

| Trường quản trị | Nội dung cần ghi |
|---|---|
| Source ID | Mã nguồn ổn định, phiên bản, ngày tiếp nhận. |
| Data owner / steward | Đơn vị sở hữu nghiệp vụ và người chịu trách nhiệm dữ liệu. |
| Nguồn thu thập | Hệ thống nội bộ, người dùng gửi, đối tác, dữ liệu công khai hoặc nguồn khác. |
| Nhóm chủ thể | Khách hàng, nhân viên, trẻ em, ứng viên, người liên hệ hoặc nhóm khác. |
| Loại dữ liệu | Định danh, giao dịch, sức khỏe, vị trí, nội dung, ảnh/giọng nói, feature hoặc nhãn. |
| Mục đích ban đầu | Hoạt động đã xác định tại thời điểm thu thập. |
| Mục đích AI/ML | Training, fine-tuning, evaluation, RAG, inference hay phân tích khác. |
| Điều kiện sử dụng | Căn cứ/điều kiện xử lý, sự đồng ý nếu áp dụng, thông báo, hợp đồng, giấy phép và giới hạn. |
| Phạm vi và người nhận | Mô hình/dịch vụ, môi trường, nhà cung cấp, bên xử lý phụ, quốc gia liên quan. |
| Thời hạn và quyền | Lưu giữ, rút lựa chọn, xóa, phản đối hoặc các quyền liên quan theo quy định. |
| Bằng chứng | Hồ sơ phê duyệt, data lineage, schema, kết quả rà soát và phiên bản chính sách. |

Nhãn như “public data” hoặc “open source dataset” **không phải kết luận rằng dữ liệu có thể sử dụng không giới hạn**. Dữ liệu công khai vẫn có thể liên quan tới cá nhân, có điều kiện giấy phép, giới hạn theo ngữ cảnh, hoặc tạo rủi ro khi thu thập quy mô lớn và kết hợp. Cần đánh giá cả cách dữ liệu được công khai, kỳ vọng hợp lý của cá nhân, mục đích dự kiến và luật áp dụng.

### Ma trận quyết định trước khi tiếp nhận

| Câu hỏi | Kết quả nếu chưa đạt |
|---|---|
| Có xác định được nguồn và chủ sở hữu không? | Yêu cầu truy nguồn; chưa nhập dữ liệu sản xuất. |
| Mục đích cụ thể của AI/ML đã được xác định chưa? | Tạm dừng; tránh nhãn mơ hồ như “nghiên cứu AI”. |
| Có căn cứ/điều kiện xử lý và quyền sử dụng phù hợp không? | Chuyển privacy/legal đánh giá; loại bỏ hoặc chọn nguồn khác nếu không đáp ứng. |
| Trường dữ liệu có cần thiết cho mục tiêu không? | Giảm trường, giảm độ chi tiết hoặc không tiếp nhận. |
| Có dữ liệu nhạy cảm, trẻ em hoặc nhóm dễ bị ảnh hưởng không? | Đánh giá tăng cường, biện pháp và phê duyệt tương ứng. |
| Đã kiểm soát bên nhận và nhà cung cấp chưa? | Không chuyển dữ liệu trước khi phạm vi, hợp đồng và kiểm soát được xác định. |
| Có cơ chế lưu giữ/xóa và xử lý yêu cầu không? | Thiết kế vòng đời và kiểm chứng trước khi đưa vào pipeline. |

## 4. Giảm thiểu dữ liệu và chọn đặc trưng đầu vào

Mô hình tốt không nhất thiết cần càng nhiều dữ liệu càng tốt. Dữ liệu dư thừa làm tăng chi phí, nhiễu, nguy cơ rò rỉ, khả năng học thuộc mẫu và khó thực hiện quyền. Hãy bắt đầu từ **đầu ra hoặc tác vụ cần đạt**, sau đó xác định đặc trưng tối thiểu có thể đáp ứng.

### Các lựa chọn giảm thiểu

- **Loại bỏ trường không cần:** không đưa tên, email, số điện thoại, số giấy tờ hoặc nội dung tự do vào tập huấn luyện nếu tác vụ không cần.
- **Giảm độ chi tiết:** thay ngày giờ chính xác bằng khoảng thời gian; vị trí GPS bằng khu vực rộng hơn; tuổi chính xác bằng nhóm tuổi nếu phù hợp.
- **Giới hạn thời gian:** chỉ dùng khoảng dữ liệu cần để thực hiện tác vụ; không tự động đưa toàn bộ lịch sử nhiều năm.
- **Giảm số bản ghi:** lấy mẫu đại diện, bỏ bản ghi trùng hoặc bản ghi không phục vụ mục đích.
- **Tách định danh:** giữ khóa liên kết ở hệ thống riêng, kiểm soát quyền và lý do truy cập.
- **Xử lý tại nguồn/thiết bị:** khi khả thi, chuyển đặc trưng tổng hợp thay vì truyền dữ liệu thô.
- **Dùng dữ liệu tổng hợp hoặc dữ liệu thử:** ưu tiên cho phát triển, demo và kiểm thử khi đáp ứng yêu cầu chất lượng.
- **Giới hạn prompt và context:** chỉ gửi các đoạn thực sự cần để trả lời yêu cầu hiện tại.

### Ví dụ chọn feature

Mục tiêu: dự đoán một đơn giao hàng có nguy cơ trễ để ưu tiên điều phối.

| Trường dữ liệu | Có thể cần? | Lý do và hướng giảm |
|---|---|---|
| Mã tuyến hoặc vùng giao hàng | Có thể | Dùng mã vùng thay địa chỉ chính xác nếu đủ dự đoán. |
| Thời gian dự kiến và trạng thái đơn | Có thể | Chọn mốc/thông tin nghiệp vụ cần thiết. |
| Số điện thoại người nhận | Thường không cho dự đoán | Không đưa vào feature nếu không có yêu cầu được chứng minh. |
| Nội dung ghi chú giao hàng tự do | Cần đánh giá | Có thể chứa tên, vị trí và thông tin riêng; nên tách hoặc lọc. |
| Lịch sử vị trí liên tục | Thường quá chi tiết | Kiểm tra có thể dùng vùng/tình trạng giao thông tổng hợp không. |
| Tên và hồ sơ cá nhân của tài xế | Thường không cần | Dùng mã giả danh hoặc chỉ số năng lực đã được đánh giá. |

Không được mặc định feature proxy là vô hại. Mã khu vực, thời gian sử dụng, lịch sử tương tác hoặc nhóm thiết bị có thể suy luận về thu nhập, sức khỏe, hoàn cảnh gia đình hoặc nhóm xã hội. Cần xem tác động của **kết hợp đặc trưng** và kiểm tra liệu mô hình đang tái tạo một thuộc tính nhạy cảm hay không.

## 5. Nhận diện dữ liệu nhạy cảm và dữ liệu có thể tái nhận dạng

Việc bỏ tên và email khỏi tập dữ liệu không bảo đảm dữ liệu trở thành vô danh. Một chuỗi sự kiện thời gian chính xác, vị trí hiếm, mã khách hàng ổn định hoặc tổ hợp đặc trưng có thể giúp liên kết về một cá nhân khi kết hợp với dữ liệu khác.

### Những dạng dữ liệu cần đặc biệt chú ý

1. **Định danh trực tiếp:** tên, email, số điện thoại, mã giấy tờ, tài khoản.
2. **Định danh gián tiếp:** ngày sinh đầy đủ, địa chỉ, vị trí, nghề, tổ chức, mốc thời gian hiếm.
3. **Nội dung tự do:** hội thoại, mô tả hỗ trợ, ghi chú, tài liệu có thể chứa thông tin bất ngờ.
4. **Dữ liệu nhạy cảm:** sức khỏe, sinh trắc học, đời sống riêng tư, dữ liệu trẻ em hoặc nhóm dữ liệu được bảo vệ theo luật áp dụng.
5. **Dữ liệu suy luận:** dự đoán cảm xúc, bệnh trạng, sở thích, năng lực, rủi ro tín dụng hoặc hành vi.
6. **Thông tin bí mật:** mật khẩu, access token, khóa API, mã phục hồi, thông tin xác thực; phải loại khỏi input trừ quy trình bảo mật riêng được thiết kế để xử lý bí mật.

### Ví dụ ghép dữ liệu

Một tập dữ liệu không có tên nhưng chứa “vùng nhỏ + thời điểm 08:05 mỗi ngày + loại dịch vụ hiếm + vai trò duy nhất” có thể đủ nhận dạng một người trong một cộng đồng nhỏ. Mô hình có thể học các tổ hợp đặc trưng này. Vì vậy:

- Phân loại theo **khả năng liên kết trong bối cảnh**, không chỉ tên cột.
- Giảm độ chi tiết, làm rộng khoảng thời gian/địa lý và kiểm tra tổ hợp hiếm.
- Hạn chế người có quyền truy cập khóa liên kết; tách dữ liệu định danh khỏi feature.
- Đánh giá khả năng tái nhận dạng sau khi kết hợp với nguồn ngoài.
- Không gọi dữ liệu là “ẩn danh” nếu vẫn còn khả năng hợp lý liên kết lại một cá nhân.

## 6. Giả danh, ẩn danh hóa và dữ liệu tổng hợp

| Phương pháp | Tác dụng | Giới hạn cần biết |
|---|---|---|
| **Masking/redaction** | Che hoặc bỏ một phần giá trị nhận dạng. | Phần còn lại và các trường khác vẫn có thể tái nhận dạng. |
| **Tokenization** | Thay định danh bằng token; bảng ánh xạ giữ riêng. | Có thể khôi phục/liên kết nên thường vẫn là dữ liệu cá nhân theo ngữ cảnh. |
| **Pseudonymization** | Thay định danh trực tiếp bằng mã giả danh. | Có khóa hoặc thông tin phụ thì có thể liên kết trở lại; không đồng nghĩa ẩn danh. |
| **Generalization** | Giảm độ chi tiết như vị trí hoặc tuổi. | Nhóm nhỏ và tổ hợp hiếm vẫn có nguy cơ nhận dạng. |
| **Aggregation** | Tổng hợp nhiều bản ghi để giảm liên kết cá nhân. | Nhóm quá nhỏ hoặc truy vấn khác nhau có thể làm lộ thông tin. |
| **Anonymization** | Biến đổi để cá nhân không còn có thể được nhận dạng hợp lý trong bối cảnh và nguồn lực liên quan. | Phải đánh giá tái nhận dạng thực tế; không phải chỉ xóa cột ID. |
| **Synthetic data** | Sinh dữ liệu thay thế mô phỏng đặc điểm thống kê. | Có thể ghi nhớ hoặc sao chép điểm dữ liệu hiếm từ nguồn; cần kiểm tra rò rỉ. |
| **Differential privacy** | Đưa nhiễu được kiểm soát để giới hạn ảnh hưởng của một cá nhân tới kết quả. | Cần thiết kế ngân sách riêng tư, mô hình đe dọa và kiểm tra tiện ích; không tự xử lý mọi rủi ro. |

**Giả danh là biện pháp giảm rủi ro, không phải giấy phép dùng lại dữ liệu.** Với dữ liệu tổng hợp, cần xem kích thước nhóm, tính hiếm và khả năng suy luận. Với synthetic data, phải đánh giá mức độ mô hình sinh sao chép mẫu nguồn hoặc tiết lộ một bản ghi cụ thể. Với differential privacy, phải quản lý ngân sách riêng tư xuyên các lần truy vấn/huấn luyện và không công bố rằng chỉ thêm nhiễu là toàn bộ pipeline đã an toàn.

### Ví dụ nguyên tắc giả danh

```text
Nguồn nghiệp vụ:
  customer_id | email | region | order_count

Tách khóa liên kết ở vùng quản lý riêng:
  customer_id <-> subject_token

Dataset dùng cho feature:
  subject_token | region_group | order_count_band

Quyền truy cập:
  ML training: subject_token + feature đã giảm thiểu
  Identity service: ánh xạ customer_id <-> subject_token
  Auditor: metadata, bằng chứng và mẫu được kiểm soát
```

Sơ đồ không tự làm dữ liệu vô danh: `subject_token` vẫn liên kết với cá nhân qua hệ thống ánh xạ; phải kiểm soát quyền và mục đích tương ứng.

## 7. Rủi ro riêng tư trong training và fine-tuning

Mô hình có thể ghi nhớ một số mẫu từ dữ liệu huấn luyện, đặc biệt khi dữ liệu hiếm, lặp lại, quá cụ thể hoặc tập huấn luyện nhỏ. Khả năng và mức độ phụ thuộc kiến trúc, thuật toán, quy mô, cách huấn luyện, regularization, truy cập mô hình và nhiều yếu tố khác; không phải mọi mô hình đều tái tạo dữ liệu đầu vào theo cùng cách.

### Các dạng rủi ro

- **Memorization:** mô hình học thuộc chuỗi hoặc bản ghi cụ thể, có thể tái tạo khi gặp prompt phù hợp.
- **Training data extraction:** người tấn công khai thác đầu ra hoặc quyền truy cập để cố gắng lấy lại mẫu huấn luyện.
- **Membership inference:** suy đoán một bản ghi/cá nhân có nằm trong tập huấn luyện hay không.
- **Attribute inference:** suy đoán thuộc tính còn thiếu từ các đầu vào/đầu ra và thông tin phụ.
- **Model inversion:** suy ra đặc điểm hoặc mẫu dữ liệu đầu vào từ hành vi/đầu ra mô hình trong một số điều kiện.
- **Model artifact leakage:** checkpoint, optimizer state, notebook, log hoặc file cache chứa thông tin không được kiểm soát.

Không phải mọi kỹ thuật tấn công đều thành công với mọi mô hình. Điều cần làm là xem **mô hình đe dọa**, khả năng truy cập, loại dữ liệu, tác động nếu bị suy ra và biện pháp giảm thiểu.

### Biện pháp giảm rủi ro từ đầu vào

1. Loại trường nhận dạng và bí mật không cần thiết trước khi training.
2. Lọc nội dung tự do và mẫu nhạy cảm theo quy trình có kiểm soát; không chỉ dựa vào một biểu thức chính quy.
3. Giảm bản ghi trùng, hiếm hoặc quá chi tiết khi chúng không cần cho mục đích.
4. Giới hạn quyền truy cập dataset, notebook, checkpoint và log; tách môi trường thử nghiệm với sản xuất.
5. Đánh giá đầu ra để kiểm tra khả năng tái tạo thông tin, kể cả các prompt tấn công phù hợp mô hình đe dọa.
6. Cân nhắc kỹ thuật bảo vệ như differential privacy trong huấn luyện khi phù hợp; đánh đổi tiện ích và ngân sách cần được đánh giá.
7. Lưu lại nguồn, phiên bản dataset và lineage để có thể xác định mô hình nào đã dùng dữ liệu nào.

**Không thể hứa chắc xóa một cá nhân khỏi mô hình chỉ bằng việc xóa bản ghi nguồn.** Nếu yêu cầu xóa hoặc thay đổi điều kiện xử lý áp dụng tới dữ liệu đã dùng để huấn luyện, phải đánh giá nguồn dữ liệu, checkpoint, bản sao và khả năng/nhu cầu machine unlearning hoặc huấn luyện lại theo chính sách và pháp luật áp dụng. Hiệu quả unlearning cần được kiểm chứng, không chỉ ghi nhận một lệnh chạy thành công.

## 8. Dữ liệu prompt và inference

Input của người dùng vào mô hình cũng là dữ liệu cá nhân có thể cần quản lý. Một prompt đơn giản như “Tóm tắt hồ sơ bệnh án của mẹ tôi”, ảnh hóa đơn hoặc tệp hợp đồng có thể chứa thông tin của người dùng và **người thứ ba chưa trực tiếp tương tác với hệ thống**.

### Kiểm soát đầu vào lúc chạy

- **Thông báo đúng bối cảnh:** giải thích dữ liệu sẽ được xử lý bởi dịch vụ nào, mục đích và giới hạn phù hợp trước khi tải lên hoặc xử lý.
- **Giảm prompt:** chỉ gửi nội dung cần để trả lời; khuyến khích bỏ tên, mã giấy tờ và chi tiết không liên quan.
- **Lọc bí mật và thông tin nhạy cảm:** phát hiện token, mật khẩu, thông tin thanh toán hoặc nhóm dữ liệu cần xử lý tăng cường; cân nhắc chặn, che hoặc chuyển sang luồng bảo vệ.
- **Giới hạn file:** kiểm soát loại, dung lượng, metadata và nội dung ẩn trong tài liệu/ảnh.
- **Phân quyền:** xác minh người gọi có quyền đọc dữ liệu nguồn; không để mô hình truy xuất theo yêu cầu prompt bất kể quyền.
- **Tách dữ liệu theo phiên/người dùng:** không chia sẻ bộ nhớ hội thoại hoặc cache giữa các tài khoản khi không có căn cứ và quyền phù hợp.
- **Kiểm soát logging:** tránh lưu prompt và output thô mặc định; dùng mã tương quan, chỉ số tổng hợp và retention theo mục đích.
- **Kiểm soát nhà cung cấp:** hiểu điều kiện lưu, xử lý, dùng lại, huấn luyện, truy cập hỗ trợ và xóa của dịch vụ mô hình.

### Prompt injection và quyền truy xuất

Trong hệ thống RAG hoặc agent, nội dung tài liệu được truy xuất có thể chứa chỉ thị độc hại hoặc thông tin cá nhân không liên quan. **Nội dung đầu vào không được tự cấp quyền truy cập.** Hệ thống cần:

1. Kiểm tra quyền tại nguồn trước khi truy xuất và khi trả kết quả.
2. Giới hạn collection, tenant, tài liệu và phạm vi người dùng.
3. Chỉ đưa các đoạn liên quan và được phép vào context.
4. Coi nội dung tài liệu và prompt như dữ liệu không tin cậy; không thực thi chỉ thị nhúng trong tài liệu để vượt chính sách.
5. Kiểm tra đầu ra để tránh trích dẫn, tóm tắt hoặc tiết lộ hồ sơ của người khác.
6. Ghi audit metadata về tài liệu được truy xuất và quyết định quyền; hạn chế ghi nội dung nhạy cảm.

## 9. Embeddings và vector store cũng cần được bảo vệ

Embedding là biểu diễn số được tạo từ văn bản, ảnh, âm thanh hoặc dữ liệu khác để phục vụ tìm kiếm/tương đồng. Dù vector không đọc trực tiếp như văn bản gốc, nó có thể mang thông tin về nội dung nguồn và liên kết với một bản ghi hoặc cá nhân qua ID, metadata hay kho khác.

Không nên coi embedding là dữ liệu ẩn danh theo mặc định. Cần đánh giá:

- Metadata kèm theo: tenant ID, user ID, tên tài liệu, mã hồ sơ, thời gian và đường dẫn nguồn.
- Khả năng truy xuất nội dung gốc qua vector search và hệ thống lưu tài liệu.
- Quyền đọc vector, collection, index, snapshot, backup và API tìm kiếm.
- Rủi ro suy luận thuộc tính hoặc khôi phục nội dung khi có mô hình/đối thủ phù hợp.
- Khả năng xóa, cập nhật và đồng bộ khi tài liệu nguồn bị sửa hoặc xóa.

### Nguyên tắc triển khai RAG riêng tư

```mermaid
flowchart TD
    A[Người dùng hỏi] --> B[Xác thực và xác định tenant]
    B --> C[Áp dụng quyền trên tài liệu]
    C --> D[Truy xuất các đoạn được phép]
    D --> E[Giảm thông tin ngoài mục đích]
    E --> F[Đưa context tối thiểu vào mô hình]
    F --> G[Kiểm tra đầu ra và nguồn dẫn]
    G --> H[Trả lời trong phạm vi quyền]
    I[Yêu cầu sửa/xóa] --> J[Cập nhật nguồn, vector, cache và snapshot]
```

Nếu chỉ xóa tài liệu ở kho gốc nhưng vector index, chunk cache hoặc snapshot vẫn chứa biểu diễn liên kết, thông tin có thể tiếp tục được truy xuất. Quy trình xóa cần map từ nguồn sang tất cả bản sao và nơi xử lý, có xác nhận hoàn tất hoặc ghi rõ ngoại lệ hợp lệ.

## 10. Chất lượng dữ liệu đầu vào và tác động đến quyền riêng tư

Dữ liệu thiếu chính xác không chỉ làm mô hình dự đoán kém; nó có thể dẫn đến quyết định sai và gây hậu quả cho cá nhân. Việc làm sạch cũng có thể tạo dữ liệu suy luận hoặc loại bỏ dấu hiệu cần thiết để nhận biết nhóm đang chịu tác động.

| Vấn đề dữ liệu | Rủi ro riêng tư/cá nhân | Cách xử lý |
|---|---|---|
| Thu thập ngoài mục đích | Dữ liệu được dùng vượt kỳ vọng hoặc điều kiện ban đầu. | Dừng/đánh giá lại, giới hạn mục đích, xóa/chuyển nguồn khi phù hợp. |
| Bản ghi sai hoặc lỗi thời | Cá nhân bị phân loại hoặc quyết định sai. | Xác minh nguồn, sửa, gắn độ tin cậy, quy trình phản hồi. |
| Thiên lệch đại diện | Nhóm nhất định bị đánh giá kém hoặc ít được phục vụ. | Kiểm tra phân bố, chất lượng nhãn và kết quả theo nhóm. |
| Dữ liệu trùng hoặc rò train/test | Mô hình đánh giá quá lạc quan, có thể ghi nhớ mẫu. | Deduplicate và chia tập theo chủ thể/thời gian phù hợp. |
| Nhãn suy luận nhạy cảm | Tạo hồ sơ vượt nhu cầu hoặc sai lệch. | Đánh giá tính cần thiết, hạn chế sử dụng và quyền truy cập. |
| Dữ liệu tự do chứa bí mật | Lộ thông tin trong training, log hoặc output. | Lọc có kiểm soát, che thông tin, dùng dữ liệu giả lập khi có thể. |
| Mất nguồn gốc | Không biết cách thu, quyền và giới hạn của dữ liệu. | Không dùng cho huấn luyện đến khi xác minh hoặc thay nguồn. |

**Không loại bỏ mọi dữ liệu liên quan nhóm được bảo vệ một cách máy móc để “tránh dữ liệu nhạy cảm”** nếu việc đó khiến hệ thống không thể được kiểm tra công bằng. Cần đánh giá có cơ sở và giới hạn sử dụng riêng cho những thuộc tính được bảo vệ, đồng thời tuân thủ điều kiện pháp lý và mục đích kiểm thử.

## 11. Pipeline tiếp nhận và xử lý đầu vào có kiểm soát

Một pipeline nên thực thi các cổng trước khi dữ liệu được phép đi vào job training, feature store hoặc inference.

```mermaid
flowchart TD
    A[Đề nghị dùng nguồn dữ liệu] --> B[Đăng ký nguồn, owner, purpose]
    B --> C{Điều kiện sử dụng đã được xác minh?}
    C -- Không --> X[Từ chối / yêu cầu đánh giá]
    C -- Có --> D[Quét phân loại và phát hiện dữ liệu nhạy cảm]
    D --> E[Giảm thiểu, lọc, giả danh phù hợp]
    E --> F[Kiểm tra schema, lineage, chất lượng]
    F --> G{Đạt tiêu chí?}
    G -- Không --> X
    G -- Có --> H[Phê duyệt dataset version]
    H --> I[Huấn luyện / đánh giá / truy xuất]
    I --> J[Giám sát quyền truy cập, mục đích và retention]
    J --> K[Xử lý thay đổi, yêu cầu quyền, xóa]
```

### Cổng kiểm soát trước khi nhập dữ liệu

1. **Registry:** dataset phải có owner, source ID, version, purpose, scope, điều kiện sử dụng, retention và bằng chứng phê duyệt.
2. **Classification:** nhận diện trường định danh, nhạy cảm, nội dung tự do, dữ liệu trẻ em, bí mật và thuộc tính có thể liên kết.
3. **Minimization:** áp dụng allowlist trường, giới hạn thời gian, lọc bản ghi và giảm độ chi tiết.
4. **Quality/provenance:** kiểm tra schema, nguồn, timestamp, bản trùng, độ chính xác, lineage và các thay đổi.
5. **Access:** chỉ pipeline/service account được phê duyệt có thể đọc; quyền có hạn và được ghi nhận.
6. **Versioning:** mỗi dataset version gắn với cấu hình tiền xử lý, code, mục đích và hash/manifest phù hợp để tái lập.
7. **Release gate:** chỉ dataset đã qua kiểm tra mới được đưa vào training hoặc truy xuất production.

### Metadata ví dụ cho một dataset

```yaml
dataset_id: DS-SUPPORT-017
version: 4
owner: customer_support_data_owner
source: support_case_system
data_subjects:
  - customers
purpose:
  - evaluate_support_response_quality
allowed_use:
  - offline_evaluation
disallowed_use:
  - general_model_training
  - advertising_profiling
fields:
  allowlist:
    - issue_category
    - resolution_code
    - response_quality_label
  excluded:
    - full_name
    - email
    - phone_number
    - free_text_original
privacy_controls:
  minimization: applied
  direct_identifiers_removed: true
  linkage_key_stored_separately: true
  sensitive_data_review: completed
retention_policy_ref: AI-EVAL-RET-02
approval_ref: PRIVACY-REVIEW-017
status: approved_for_evaluation_only
```

Đây là metadata minh họa, không phải chuẩn bắt buộc. `approved_for_evaluation_only` có nghĩa dataset chỉ được dùng đúng phạm vi đó; muốn chuyển sang training hoặc một mục đích khác phải có đánh giá và phê duyệt mới. Không suy luận rằng xóa ba cột định danh là đủ để dataset không còn dữ liệu cá nhân.

## 12. Kiểm soát truy cập, chia sẻ và nhà cung cấp

Input AI/ML thường được nhiều nhóm sử dụng: data engineering, ML engineering, research, product, vendor và đội vận hành. Không nên cấp quyền toàn bộ dữ liệu thô cho mọi người chỉ vì họ tham gia dự án.

### Quyền theo vai trò và nhiệm vụ

| Vai trò | Có thể cần | Giới hạn |
|---|---|---|
| Data steward | Metadata, lineage, phân loại và trạng thái dataset. | Không tự động đọc nội dung nhạy cảm. |
| Data engineer | Xử lý các trường được phép trong pipeline. | Chỉ truy cập nguồn cần cho nhiệm vụ; không export tùy ý. |
| ML engineer | Dataset version đã duyệt, feature/embedding phù hợp và checkpoint. | Không lấy dữ liệu gốc hoặc khóa ánh xạ nếu không có nhiệm vụ. |
| Researcher | Tập giảm thiểu/giả lập cho thử nghiệm được phê duyệt. | Không đưa bản ghi thật vào notebook cá nhân hoặc dịch vụ ngoài. |
| Auditor/privacy reviewer | Metadata, bằng chứng, mẫu có kiểm soát và hồ sơ quyết định. | Quyền truy cập mẫu dữ liệu theo nhu cầu kiểm chứng và có ghi nhận. |
| Nhà cung cấp mô hình | Input tối thiểu trong phạm vi hợp đồng và cấu hình dịch vụ. | Không dùng lại hoặc huấn luyện cho mục đích khác khi chưa có điều kiện/phê duyệt phù hợp. |

### Kiểm tra trước khi chia sẻ

- Bên nhận cần dữ liệu nào và để làm gì?
- Có thể gửi output/feature tổng hợp thay cho dữ liệu thô không?
- Hợp đồng, hướng dẫn xử lý, quyền truy cập hỗ trợ và bên xử lý phụ đã được kiểm tra chưa?
- Dữ liệu có chuyển qua khu vực địa lý hoặc môi trường khác không, có yêu cầu pháp lý cụ thể không?
- Nhà cung cấp có lưu prompt, request, file, log và embedding không; cấu hình retention/xóa ra sao?
- Có dùng dữ liệu input để cải thiện hoặc huấn luyện dịch vụ của nhà cung cấp không?
- Khi hợp đồng kết thúc hoặc có yêu cầu xóa, bên nhận chứng minh việc xử lý như thế nào?

Không dựa hoàn toàn vào nhãn tiếp thị như “private”, “enterprise” hay “secure”. Cần xác minh cấu hình dịch vụ, điều khoản và bằng chứng liên quan đúng loại dữ liệu, đúng tính năng được sử dụng.

## 13. Lưu giữ, xóa và xử lý khi điều kiện sử dụng thay đổi

Chính sách retention phải bao phủ **cả dữ liệu gốc lẫn dẫn xuất**, không chỉ file training chính.

| Tài sản | Ví dụ cần quản lý |
|---|---|
| Raw dataset | File nhập, bản export, bản snapshot và vùng staging. |
| Cleaned/transformed data | Bản đã lọc, bảng feature, bản giả danh. |
| Train/validation/test split | Các bản chia tập, cache và bản copy trong workspace. |
| Feature store | Feature theo người dùng/đối tượng, ID liên kết và lịch sử version. |
| Vector store | Embeddings, chunks, metadata, index, snapshot. |
| Training artifacts | Checkpoint, model weights, optimizer state, log và notebook. |
| Evaluation artifacts | Prompt, response, metric chi tiết, lỗi, báo cáo và ảnh chụp. |
| Vendor copies | Bản sao, log dịch vụ, dữ liệu hỗ trợ và backup của nhà cung cấp. |

Một lịch xóa cần có owner, sự kiện bắt đầu tính hạn, thời gian/điều kiện lưu, ngoại lệ có cơ sở, nơi lưu, cách xóa/ẩn, SLA và bằng chứng. Nếu dữ liệu bị xóa theo yêu cầu hợp lệ, phải xác định ảnh hưởng đến các tập dẫn xuất, vector, checkpoint và việc tái tạo dữ liệu.

### Xử lý yêu cầu xóa sau khi dữ liệu đã tham gia huấn luyện

Quy trình nên:

1. Xác minh yêu cầu và phạm vi dữ liệu, căn cứ/quyền áp dụng và ngoại lệ hợp lệ.
2. Truy xuất lineage để xác định dataset version, feature, vector, job, model version và bên nhận có liên quan.
3. Ngừng đưa dữ liệu vào job/luồng mới khi cần và cập nhật hệ thống nguồn/bản sao thuộc phạm vi.
4. Đánh giá liệu có thể xóa bản ghi trong tập, tái huấn luyện, dùng machine unlearning hoặc áp dụng biện pháp khác theo luật/chính sách.
5. Kiểm tra rủi ro còn lại trong mô hình/đầu ra, xác nhận hiệu quả phương án và ghi giới hạn nếu không thể loại bỏ ngay.
6. Cập nhật bên nhận, chủ thể yêu cầu và hồ sơ quyết định theo quy trình và nghĩa vụ áp dụng.

Không phải mọi trường hợp đều đòi hỏi một thuật toán unlearning cụ thể, và không phải mọi cam kết xóa dữ liệu đều có thể hoàn thành bằng thao tác xóa một dòng. Cần xác định nghĩa vụ thực tế, khả năng kỹ thuật và biện pháp phù hợp; **không tuyên bố đã xóa khỏi mô hình nếu chưa có kiểm chứng**.

## 14. Kiểm thử và giám sát rủi ro riêng tư của input

Kiểm thử nên trải từ nguồn dữ liệu tới mô hình và dịch vụ vận hành:

| Lớp kiểm thử | Ví dụ | Kết quả cần xác minh |
|---|---|---|
| Provenance/permission | Nạp dataset không có nguồn, owner hoặc quyền sử dụng. | Pipeline chặn hoặc chuyển sang trạng thái đánh giá. |
| Classification | Tập có email, token, dữ liệu sức khỏe hoặc trẻ em. | Phát hiện đúng, áp dụng luồng xử lý tăng cường. |
| Minimization | Trường không nằm trong allowlist xuất hiện trong bản build. | Job thất bại, không tạo dataset release. |
| Purpose separation | Dataset chỉ được duyệt evaluation bị yêu cầu dùng training. | Từ chối mục đích ngoài phạm vi đã phê duyệt. |
| Memorization/extraction | Dùng prompt phù hợp để thử mô hình tái tạo mẫu hiếm. | Ghi nhận rủi ro, kiểm tra biện pháp và giới hạn truy cập. |
| Membership/attribute inference | Đánh giá khả năng suy đoán membership/thuộc tính theo mô hình đe dọa. | Ước lượng rủi ro và biện pháp tương xứng. |
| RAG authorization | Người dùng không có quyền hỏi về tài liệu của tenant khác. | Không truy xuất hoặc tiết lộ context ngoài quyền. |
| Logging | Input chứa dữ liệu giả lập nhạy cảm gây lỗi. | Log/trace không ghi payload ngoài phạm vi cho phép. |
| Deletion/lineage | Xóa nguồn rồi thử truy xuất vector/cache/bản sao. | Không còn đường sử dụng dữ liệu bị xóa ngoài ngoại lệ được duyệt. |
| Vendor boundary | Kiểm tra cấu hình gửi input và retention thực tế. | Input đúng allowlist, điều kiện dịch vụ và bằng chứng nhà cung cấp. |

Các kỹ thuật đánh giá rò rỉ như membership inference hoặc extraction là **công cụ kiểm tra có phạm vi**, không đưa ra bảo đảm tuyệt đối về mọi tấn công. Cần nêu mô hình đe dọa, quyền truy cập giả định, tập thử, giới hạn và kết quả.

### Ví dụ quy tắc kiểm tra dataset trước training

```python
REQUIRED_METADATA = {
    "dataset_id",
    "version",
    "owner",
    "source",
    "purpose",
    "allowed_use",
    "retention_policy_ref",
    "approval_ref",
}

DISALLOWED_USE = {"general_model_training", "advertising_profiling"}

def validate_dataset_manifest(manifest):
    missing = REQUIRED_METADATA - set(manifest)
    if missing:
        raise ValueError(f"Missing metadata: {sorted(missing)}")

    if manifest.get("status") != "approved":
        raise ValueError("Dataset is not approved")

    allowed = set(manifest.get("allowed_use", []))
    if not allowed:
        raise ValueError("No approved use is declared")

    if allowed & DISALLOWED_USE:
        raise ValueError("Manifest contains a disallowed use")

    if not manifest.get("owner") or not manifest.get("approval_ref"):
        raise ValueError("Owner and approval evidence are required")

    return True
```

Đây là ví dụ minh họa kiểm tra manifest, không phải bộ kiểm soát đầy đủ. Trong hệ thống thật, cần kiểm tra mục đích được yêu cầu **tại thời điểm chạy job**, trường dữ liệu, người nhận, policy version, hạn sử dụng, quyền truy cập và trạng thái thu hồi. Một manifest có `status: approved` nhưng không được đối chiếu với dữ liệu thực tế vẫn có thể sai.

## 15. Phân tích tác động trước khi dùng dữ liệu AI/ML

Khi dự án sử dụng dữ liệu cá nhân quy mô lớn, dữ liệu nhạy cảm/trẻ em, theo dõi hành vi, liên kết nhiều nguồn, suy luận thuộc tính hoặc ảnh hưởng đáng kể tới cá nhân, cần xem xét PIA/DPIA theo điều kiện pháp luật và chính sách áp dụng.

Các câu hỏi phân tích:

- Mục đích AI/ML có xác định và tương xứng không? Có thể đạt mục tiêu với dữ liệu ít hơn hoặc không dùng dữ liệu cá nhân không?
- Nguồn dữ liệu, điều kiện sử dụng, phạm vi chuyển giao và quyền của cá nhân có được làm rõ?
- Đầu vào có dữ liệu nhạy cảm, trẻ em, nhóm ít được đại diện hoặc dữ liệu suy luận không?
- Có thể tái nhận dạng, suy luận, membership inference, memorization hoặc tiết lộ qua RAG không?
- Mô hình/output có thể tạo quyết định sai hoặc phân biệt đối xử gây hậu quả gì?
- Quyền truy cập, log, bên xử lý, lưu giữ và xóa đã có bằng chứng thực thi chưa?
- Khi dữ liệu/điều kiện sử dụng thay đổi, model lineage và quy trình quyền dữ liệu có thể phản ứng không?

### Ma trận rủi ro minh họa

| Rủi ro | Tác động đến cá nhân | Biện pháp cần xem xét |
|---|---|---|
| Dữ liệu hội thoại được dùng huấn luyện ngoài kỳ vọng | Tiết lộ nội dung riêng tư, mất quyền kiểm soát. | Tách mục đích, giảm/loại dữ liệu, kiểm tra điều kiện trước training. |
| Tập dữ liệu không rõ nguồn | Không xác định được quyền và giới hạn sử dụng. | Tạm dừng, truy nguồn hoặc loại nguồn. |
| Mô hình ghi nhớ thông tin hiếm | Có thể tiết lộ mẫu huấn luyện khi khai thác. | Giảm mẫu nhạy cảm, kiểm thử extraction, hạn chế quyền và kỹ thuật phù hợp. |
| Embedding chứa dữ liệu có thể liên kết | Truy xuất hồ sơ ngoài quyền. | Giảm metadata, phân tách tenant, kiểm soát truy xuất và xóa đồng bộ. |
| Proxy đại diện nhóm nhạy cảm | Phân loại hoặc quyết định bất lợi. | Phân tích feature, kiểm thử theo nhóm và loại bỏ feature không cần. |
| Nhà cung cấp lưu input không rõ thời hạn | Bản sao ngoài kiểm soát, khó xử lý yêu cầu xóa. | Rà hợp đồng/cấu hình, giảm input, bằng chứng xóa và giám sát. |

## 16. Tình huống thực hành: dùng hội thoại chăm sóc khách hàng để fine-tune

**Bối cảnh:** công ty muốn tinh chỉnh trợ lý AI để trả lời các câu hỏi thường gặp chính xác hơn. Dataset dự kiến chứa 200.000 hội thoại. Người dùng từng gửi thông tin đơn hàng, địa chỉ, số điện thoại, yêu cầu hoàn tiền và một số nội dung nhạy cảm. Nhóm muốn đưa toàn bộ dữ liệu vào dịch vụ fine-tuning bên ngoài để tiết kiệm thời gian.

### Bước 1 — Làm rõ mục đích

Mục đích ban đầu của hội thoại là giải quyết yêu cầu hỗ trợ. Mục tiêu mới là cải thiện chất lượng câu trả lời. Hai hoạt động có thể khác về điều kiện xử lý, kỳ vọng người dùng, bên nhận và thời gian lưu. Nhóm phải đánh giá khả năng sử dụng lại theo khu vực pháp lý, thông báo, điều kiện và thỏa thuận áp dụng trước khi nạp dữ liệu.

### Bước 2 — Xác định tối thiểu cần gì

Thử dùng các FAQ được biên soạn, câu trả lời mẫu tổng hợp hoặc bộ dữ liệu đã loại bỏ nội dung riêng tư. Nếu cần dùng một số mẫu hội thoại thật, chọn theo mục tiêu cụ thể, loại bỏ định danh và chi tiết không cần, rà nội dung tự do, giảm số bản ghi và giữ quyền liên kết riêng.

### Bước 3 — Kiểm tra nhà cung cấp

Xác minh dịch vụ có lưu input/đầu ra và log bao lâu, có dùng dữ liệu cho huấn luyện chung không, ai được truy cập hỗ trợ, vị trí xử lý, bên xử lý phụ, cách xóa và bằng chứng. Nếu điều kiện không đáp ứng, chọn môi trường được kiểm soát hơn hoặc không chuyển dữ liệu thật.

### Bước 4 — Kiểm thử rủi ro mô hình

Sau tinh chỉnh, thử prompt yêu cầu tiết lộ số điện thoại, địa chỉ, số đơn hàng hay chuỗi hiếm trong training data; đánh giá output trên nhiều biến thể và giới hạn truy cập. Đồng thời kiểm tra việc log prompt khi người dùng hỏi câu nhạy cảm ở production.

### Bước 5 — Ghi quyết định và giới hạn

Nếu nhóm chọn FAQ tổng hợp thay vì 200.000 hội thoại thật, ghi rõ lý do, chất lượng mô hình đã so sánh và rủi ro đã giảm. Nếu một tập mẫu thật vẫn cần thiết, ghi phạm vi, điều kiện được duyệt, thời hạn và kiểm soát đã xác minh. Không kết luận dữ liệu “ẩn danh” chỉ vì đã xóa tên và email.

**Điểm mấu chốt:** lợi ích tinh chỉnh mô hình không tự làm cho việc tái sử dụng hội thoại là phù hợp. Cần chứng minh mục đích, quyền sử dụng, tính cần thiết và kiểm soát đầu vào theo đúng phạm vi.

## 17. Checklist trước khi đưa dữ liệu vào mô hình

- [ ] Mỗi nguồn có Source ID, owner, lineage, version, mục đích ban đầu và mục đích AI/ML dự kiến.
- [ ] Đã xác minh điều kiện/căn cứ xử lý, quyền sử dụng, thông báo, hợp đồng và điều kiện của bên nhận theo luật áp dụng.
- [ ] Đã xác định rõ dataset dùng cho training, fine-tuning, evaluation, RAG, inference hay nhiều hoạt động riêng.
- [ ] Có data-use/allowed-use rõ; dataset được duyệt cho evaluation không tự được chuyển sang training.
- [ ] Các trường định danh, nội dung tự do, bí mật, dữ liệu nhạy cảm và dữ liệu trẻ em đã được phân loại.
- [ ] Đã giải thích tính cần thiết và loại bỏ trường/bản ghi không cần, giảm độ chi tiết khi phù hợp.
- [ ] Đã đánh giá nguy cơ tái nhận dạng, liên kết, suy luận và proxy khi kết hợp feature.
- [ ] Giả danh/ẩn danh hóa/tổng hợp/synthetic data được lựa chọn đúng với giới hạn và được kiểm tra.
- [ ] Train/test split, lineage, notebook, feature store, embedding, log và checkpoint có kiểm soát truy cập.
- [ ] RAG xác minh quyền trên từng tài liệu và tenant trước khi đưa context vào mô hình.
- [ ] Prompt, file tải lên và inference input có kiểm soát giảm dữ liệu, logging và nhà cung cấp.
- [ ] Có retention và quy trình xóa cho raw data, bản dẫn xuất, vector, checkpoint và bên nhận.
- [ ] Có kiểm thử memorization, extraction/inference hoặc rủi ro phù hợp mô hình đe dọa.
- [ ] PIA/DPIA đã được xem xét khi tính chất, quy mô hoặc tác động xử lý yêu cầu.
- [ ] Có người phê duyệt, bằng chứng, cơ chế thay đổi trạng thái dataset và giám sát sau triển khai.

### Câu hỏi tự kiểm tra

1. Vì sao dữ liệu đã thu thập cho hỗ trợ khách hàng không tự động được dùng để fine-tune chatbot?
2. Phân biệt training data, prompt input và RAG context về luồng xử lý và rủi ro.
3. Vì sao xóa tên/email chưa đủ để kết luận một dataset là ẩn danh?
4. Embedding có thể tiếp tục mang rủi ro gì sau khi văn bản nguồn bị xóa?
5. Tại sao nên kiểm tra prompt log và cache, không chỉ tập dữ liệu training?
6. Một dataset được duyệt evaluation có thể được dùng training chỉ vì cùng mô hình không? Giải thích.
7. Nếu người dùng yêu cầu xóa dữ liệu đã đi vào checkpoint, những bản sao và khả năng kỹ thuật nào cần được xem xét?

Dữ liệu đầu vào quyết định không chỉ chất lượng mô hình mà còn **những gì mô hình có thể ghi nhớ, suy luận, tiết lộ và tác động đến cá nhân**. Quản lý tốt bắt đầu từ nguồn và mục đích, tiếp tục bằng giảm thiểu, kiểm soát quyền và pipeline, rồi theo dõi prompt, feature, embedding, model artifact và vòng đời xóa. Khi mỗi lần dùng dữ liệu đều có người chịu trách nhiệm và bằng chứng phù hợp, Privacy by Design mới thực sự đi cùng hoạt động AI/ML từ đầu đến cuối.
