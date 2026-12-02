# Suy diễn thông tin từ output

## 1. Mục tiêu học tập và bối cảnh

Sau bài học, người học có thể:

- Giải thích vì sao đầu ra của mô hình Machine Learning (ML), hệ thống AI và API có thể tiết lộ thông tin về dữ liệu đầu vào, dữ liệu huấn luyện hoặc cá nhân, kể cả khi response không trả trực tiếp bản ghi gốc.
- Phân biệt các dạng tấn công suy diễn thường gặp: **membership inference**, **attribute/property inference**, **model inversion**, **model extraction**, **training data extraction** và suy luận qua side channel.
- Xây dựng threat model dựa trên khả năng truy vấn, quyền quan sát, kiến thức nền của kẻ tấn công, mức độ nhạy cảm của dữ liệu và hậu quả đối với chủ thể dữ liệu.
- Đánh giá rủi ro từ confidence score, xác suất từng lớp, embedding, logits, API response, kết quả tìm kiếm, báo cáo tổng hợp và nội dung sinh bởi LLM.
- Lựa chọn kiểm soát phù hợp ở dữ liệu, mô hình, giao diện, API, giới hạn truy vấn, đầu ra, vận hành và quản trị vòng đời.
- Thiết kế kiểm thử red-team và privacy evaluation có dữ liệu đại diện, ngưỡng rõ ràng, phân tích false positive/false negative và bằng chứng tái lập.
- Hiểu rằng giảm khả năng suy diễn cần kết hợp nhiều biện pháp và không có một kỹ thuật đơn lẻ bảo đảm đầu ra không tiết lộ thông tin.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, quyền riêng tư cần được bảo vệ xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể dữ liệu và đánh giá tác động. Trong ML/AI, dữ liệu có thể được biến thành trọng số, embedding, vector, điểm số, dự đoán hoặc văn bản sinh ra. Vì vậy, chỉ kiểm soát quyền truy cập vào dataset gốc là chưa đủ.

**Tình huống mở đầu:** một dịch vụ dự đoán nguy cơ bệnh lý chỉ trả về xác suất “nguy cơ cao” hoặc “nguy cơ thấp”, không trả hồ sơ y tế. Kẻ tấn công có thể gửi nhiều đầu vào được kiểm soát, so sánh phản hồi với các mẫu giả định và kết hợp với thông tin công khai để suy ra một người có thể nằm trong tập dữ liệu huấn luyện hay có một đặc điểm sức khỏe nhất định. Rủi ro phát sinh từ **mẫu phản hồi qua nhiều lần truy vấn**, không nhất thiết từ một response riêng lẻ.

> **Nguyên tắc:** đầu ra đã biến đổi, tổng hợp, giả danh hoặc chỉ gồm một điểm số vẫn có thể tiết lộ thông tin về cá nhân khi kết hợp với các truy vấn và dữ liệu nền khác.

## 2. Suy diễn thông tin từ output là gì?

**Inference from output** là việc một người hoặc hệ thống suy ra thông tin không được công bố trực tiếp bằng cách quan sát đầu ra, cấu trúc phản hồi, sự thay đổi giữa nhiều phản hồi hoặc hành vi của mô hình.

Ví dụ:

- Một điểm dự đoán có thể tiết lộ thông tin nhạy cảm về đầu vào.
- Chênh lệch response có thể giúp đoán một người có nằm trong tập huấn luyện.
- Embedding có thể giữ lại dấu hiệu danh tính hoặc thuộc tính trong dữ liệu gốc.
- Nội dung LLM sinh ra có thể tái hiện một phần dữ liệu mà mô hình từng ghi nhớ.
- Chênh lệch thời gian, lỗi hoặc kích thước response có thể để lộ trạng thái nội bộ.
- Một báo cáo tổng hợp có thể bị kết hợp nhiều lần để cô lập thông tin của một cá nhân.

Cần phân biệt:

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Disclosure trực tiếp** | Output chứa nguyên dữ liệu hoặc trường định danh. | API trả email hoặc nội dung hồ sơ. |
| **Suy diễn (inference)** | Output cung cấp bằng chứng để đoán một thuộc tính ẩn. | Dự đoán điểm số gợi ý tình trạng sức khỏe. |
| **Liên kết (linkage)** | Kết nối output với nguồn ngoài để xác định người hoặc bối cảnh. | Ghép thời gian/sự kiện hiếm với thông tin công khai. |
| **Tái tạo (reconstruction)** | Dùng nhiều output để khôi phục xấp xỉ dữ liệu hoặc đặc trưng. | Model inversion tạo mẫu đại diện gần với đầu vào. |
| **Trích xuất (extraction)** | Khôi phục thông tin đã ghi nhớ hoặc nội dung huấn luyện từ mô hình. | Prompt làm mô hình nhắc lại một chuỗi hiếm đã học. |

Các khái niệm có thể giao nhau. Một cuộc tấn công trích xuất dữ liệu huấn luyện cũng có thể dẫn đến disclosure trực tiếp; model inversion có thể tạo đầu ra mang dấu hiệu nhận dạng.

### 2.1. Vì sao output cần được coi là một phần của bề mặt dữ liệu?

Output không chỉ có một response. Bề mặt quan sát bao gồm:

- Giá trị trả về: nhãn, xác suất, score, logits, embedding, văn bản.
- Cấu trúc: thứ tự trường, số lượng kết quả, độ dài, định dạng, mã lỗi.
- Hành vi: tốc độ phản hồi, khác biệt giữa request hợp lệ và không hợp lệ.
- Lịch sử: nhiều response theo thời gian, response trước/sau khi cập nhật mô hình.
- Thông tin điều khiển: prompt, system message, tool trace, citation, explanation, debug metadata.
- Giao diện: nội dung bị ẩn/hiện, autocomplete, pagination, kết quả tìm kiếm.
- Kênh phụ: cache, log, telemetry, file export, stream, notification và API của bên thứ ba.

Một nhóm chỉ kiểm tra JSON body có thể bỏ qua việc API trả về embedding trong header hoặc ghi prompt chứa dữ liệu nhạy cảm vào trace.

## 3. Threat model: ai suy diễn điều gì, từ output nào?

Không thể đánh giá rủi ro nếu không xác định đối thủ quan sát được gì và có quyền gì.

### 3.1. Các kiểu đối thủ

| Đối thủ | Khả năng có thể có | Mục tiêu |
| --- | --- | --- |
| **Người dùng thông thường** | Truy vấn tính năng hợp lệ, quan sát kết quả của chính họ | Suy ra dữ liệu của người khác qua gợi ý, kết quả hoặc thống kê. |
| **Người dùng nội bộ** | Quyền truy cập sản phẩm hoặc báo cáo rộng hơn nhu cầu công việc | Suy ra thuộc tính cá nhân hoặc tái sử dụng output ngoài mục đích. |
| **Đối tác/API customer** | Gọi API nhiều lần, có dữ liệu đầu vào do mình kiểm soát | Membership inference, extraction, model extraction hoặc lập hồ sơ. |
| **Kẻ tấn công bên ngoài** | Truy cập endpoint công khai, tài khoản bị chiếm hoặc dữ liệu rò rỉ | Thu thập output và kết hợp nguồn nền. |
| **Nhà cung cấp/hệ thống tích hợp** | Quan sát input/output, log, embedding hoặc telemetry | Sử dụng dữ liệu ngoài phạm vi thỏa thuận hoặc vô tình làm lộ qua log. |
| **Người có dữ liệu nền (auxiliary knowledge)** | Có một phần dữ liệu công khai hoặc thông tin đã biết | Kết hợp với output để suy ra thuộc tính chưa biết. |

Đối thủ có thể chỉ cần tài khoản hợp lệ. Vì vậy, xác thực người gọi không tự giải quyết rủi ro; cần xem cả quyền truy vấn, quota, phạm vi đối tượng và giá trị thông tin của output.

### 3.2. Sáu câu hỏi khi lập threat model

1. **Đối tượng cần bảo vệ là ai?** Người bệnh, học sinh, khách hàng, nhân viên, người đại diện hay nhóm nhỏ?
2. **Thông tin cần giữ kín là gì?** Danh tính, tình trạng sức khỏe, quan hệ, hành vi, membership trong dataset, dữ liệu huấn luyện hoặc đặc điểm nhạy cảm?
3. **Kẻ tấn công quan sát được output nào?** Một response, nhiều lần truy vấn, logits, confidence, embedding, stream hay báo cáo?
4. **Có thể kiểm soát input không?** Kẻ tấn công chọn nội dung, thời điểm, đối tượng, nhóm truy vấn hoặc prompt như thế nào?
5. **Thông tin nền nào có thể được kết hợp?** Dữ liệu công khai, hồ sơ khác, output trước đó, dữ liệu bị lộ hoặc thông tin người dùng tự chia sẻ?
6. **Hậu quả nếu suy ra đúng là gì?** Theo dõi, phân biệt đối xử, lừa đảo, tiết lộ bệnh lý, mất quyền lựa chọn hoặc tổn hại danh dự?

### 3.3. Mức quyền truy cập và giả định

Nên phân tích riêng:

- **Black-box:** đối thủ chỉ thấy input/output của API, không biết trọng số hay kiến trúc.
- **Gray-box:** biết một phần kiến trúc, loại mô hình, schema, feature hoặc cách triển khai.
- **White-box:** có trọng số, gradient, checkpoint hoặc thông tin nội bộ rộng hơn.
- **Insider:** có quyền hợp lệ nhưng sử dụng vượt nhiệm vụ.
- **Repeated-query:** có thể gửi số lượng lớn request hoặc phối hợp nhiều tài khoản.
- **Auxiliary data:** có dữ liệu nền để so sánh, đối chiếu hoặc xác nhận giả thuyết.

Đừng mặc định một attacker phải có quyền vào kho huấn luyện mới gây được rủi ro. Nhiều nghiên cứu và hệ thống thực tế chỉ cần truy cập output.

## 4. Membership inference: suy đoán một người có nằm trong dữ liệu huấn luyện

**Membership inference attack (MIA)** nhằm xác định một bản ghi hoặc cá nhân có thuộc tập dữ liệu huấn luyện của mô hình hay không.

Một ví dụ khái niệm:

- Mô hình phân loại email có thể trả score hoặc xác suất cho một mẫu.
- Đối thủ biết một người từng tham gia một chương trình chăm sóc sức khỏe và thử nhiều biến thể đầu vào.
- Nếu phản hồi với mẫu bị nghi có đặc điểm khác biệt so với mẫu không thuộc tập huấn luyện, đối thủ có thể tăng niềm tin rằng dữ liệu của người đó đã được dùng để huấn luyện.

### 4.1. Vì sao overfitting có thể tăng rủi ro?

Mô hình có thể phản hồi khác biệt hơn với ví dụ đã nhìn thấy trong huấn luyện so với ví dụ chưa từng thấy. Sự khác biệt có thể thể hiện qua loss, confidence hoặc cấu trúc response.

Tuy nhiên:
- Không phải mô hình overfit nào cũng dễ bị tấn công theo cùng mức.
- Không phải output confidence cao luôn chứng minh một mẫu đã được huấn luyện.
- Chất lượng, phân phối dữ liệu, quy trình đánh giá, kiến trúc và loại output đều ảnh hưởng.
- Membership inference có thể xảy ra cả khi mô hình không overfit rõ rệt nếu đối thủ có auxiliary knowledge hoặc quan sát nhiều output.

### 4.2. Ví dụ phân biệt khái niệm

| Bản ghi | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| Bản ghi A | Có trong tập train | Đối tượng mà MIA muốn kiểm tra membership. |
| Bản ghi B | Không có trong tập train nhưng cùng phân phối | Mẫu so sánh để đánh giá khả năng phân biệt. |
| Bản ghi C | Có trong tập validation/test | Không được tự gộp vào train; cần biết quy trình dữ liệu. |

Mục tiêu của attacker thường là dự đoán “member/non-member”. Nhưng kết quả có xác suất và sai số; **không nên coi một dự đoán của cuộc tấn công là bằng chứng chắc chắn một cá nhân đã tham gia**.

### 4.3. Cách giảm rủi ro

- Thu thập dữ liệu huấn luyện cần thiết và có điều kiện xử lý phù hợp.
- Giảm overfitting bằng regularization, early stopping, data augmentation phù hợp và đánh giá trên tập độc lập.
- Giới hạn output không cần cho người dùng, đặc biệt logits và confidence quá chi tiết.
- Giảm khả năng truy vấn hàng loạt, phát hiện hành vi probing và abuse.
- Cân nhắc differential privacy trong quá trình huấn luyện với accountant và tham số được xác định.
- Kiểm thử membership inference trên từng nhóm dữ liệu nhạy cảm và từng phiên bản mô hình.
- Giảm thời gian tồn tại của output/cache có thể liên kết; phân quyền báo cáo và endpoint.

Regularization và giảm confidence có thể giúp trong một số trường hợp nhưng **không phải bằng chứng bảo đảm chống membership inference**. Cần đo trên threat model thực tế.

## 5. Attribute/property inference: suy luận thuộc tính hoặc đặc điểm của nhóm

**Attribute inference** là suy ra một thuộc tính chưa biết của một cá nhân bằng thông tin liên quan đã quan sát. **Property inference** thường nhắm tới một đặc điểm thống kê hoặc thuộc tính của tập huấn luyện, chẳng hạn mô hình có được huấn luyện trên nhóm dữ liệu có một đặc điểm cụ thể hay không.

Ví dụ:

- Dữ liệu được công bố không chứa tình trạng bệnh, nhưng output dự đoán kết hợp với lịch sử mua sản phẩm có thể gợi ý tình trạng đó.
- Đối thủ thử nhiều đầu vào để suy đoán mô hình được huấn luyện trên nhóm người thuộc một tổ chức hoặc khu vực.
- Một báo cáo theo cohort có thể làm lộ tỷ lệ đặc điểm nhạy cảm trong nhóm rất nhỏ.

### 5.1. Phân biệt ba câu hỏi

| Dạng suy luận | Câu hỏi attacker tìm cách trả lời | Ví dụ |
| --- | --- | --- |
| **Membership** | Người này có trong tập huấn luyện không? | Dữ liệu của bệnh nhân có được dùng train không? |
| **Attribute** | Người này có thuộc tính ẩn nào? | Người này có một tình trạng sức khỏe nhất định không? |
| **Property** | Tập huấn luyện có đặc tính nào? | Dataset có chứa tỷ lệ lớn một nhóm nhạy cảm không? |

Một cuộc tấn công có thể kết hợp các dạng này: trước tiên đoán membership, sau đó suy luận thuộc tính, hoặc dùng property inference để biết dữ liệu một tổ chức có trong tập train.

### 5.2. Giảm rủi ro attribute/property inference

- Không phát hành thuộc tính/score chi tiết nếu use case chỉ cần kết quả thô.
- Tránh công bố báo cáo cohort rất nhỏ hoặc tổ hợp thuộc tính hiếm.
- Kiểm thử khả năng liên kết output với dữ liệu bên ngoài.
- Áp dụng suppression, aggregation, generalization hoặc differential privacy cho thống kê phù hợp.
- Tách mục đích và quyền truy cập theo đối tượng; tránh API cho phép truy vấn hàng loạt các thuộc tính nhạy cảm.
- Rà soát feature engineering để tránh proxy cho dữ liệu nhạy cảm không cần.
- Đánh giá output theo nhóm khác nhau, vì một biện pháp có thể giảm rủi ro trung bình nhưng vẫn làm lộ một nhóm nhỏ.

Không phải mọi suy luận thuộc tính đều có thể ngăn chỉ bằng việc xóa một cột nhạy cảm. Feature khác có thể đóng vai trò **proxy** hoặc kết hợp với nguồn ngoài để tái suy ra thông tin.

## 6. Model inversion và reconstruction

**Model inversion** là nhóm kỹ thuật tìm cách khôi phục một phần đặc trưng hoặc mẫu đầu vào từ output của mô hình, thường dựa trên việc tối ưu đầu vào để tạo phản hồi phù hợp với một nhãn/điểm mục tiêu.

Ví dụ khái niệm:
- Một mô hình nhận dạng khuôn mặt trả điểm khớp.
- Attacker thay đổi đầu vào và quan sát điểm.
- Qua nhiều lần tối ưu, họ tìm một mẫu có đặc trưng gần với mẫu đại diện của một lớp hoặc một cá nhân, tùy khả năng truy cập và kiến trúc.

Đối với hệ thống y tế, output có thể làm lộ đặc trưng của ảnh hoặc hồ sơ ngay cả khi API không trả ảnh gốc. Kết quả tái tạo không nhất thiết giống hệt bản ghi gốc, nhưng vẫn có thể tiết lộ thuộc tính nhạy cảm hoặc hỗ trợ nhận dạng.

### 6.1. Vì sao output chi tiết có thể nguy hiểm?

- Xác suất từng lớp và logits cung cấp nhiều tín hiệu tối ưu hơn một nhãn đơn giản.
- Endpoint cho phép truy vấn số lượng lớn giúp attacker tìm kiếm đầu vào có output mục tiêu.
- Embedding hoặc vector đặc trưng có thể giữ thông tin về dữ liệu đầu vào.
- Explanation hoặc saliency map có thể làm lộ vùng/thuộc tính mà mô hình dựa vào.
- API trả similarity score cho phép so sánh các đầu vào và có thể làm lộ mối quan hệ.

### 6.2. Biện pháp giảm thiểu

1. Chỉ cung cấp độ chi tiết output cần cho chức năng; không công khai logits/embedding nội bộ khi không cần.
2. Giới hạn truy cập vào endpoint nhạy cảm theo actor, mục đích, tenant và đối tượng.
3. Áp dụng quota/rate limit phù hợp, đồng thời phát hiện pattern truy vấn probing.
4. Kiểm tra khả năng truy vấn lặp lại và kết hợp nhiều response trong đánh giá red-team.
5. Giảm lượng dữ liệu gốc đưa vào huấn luyện khi không cần; dùng kỹ thuật học phù hợp.
6. Cân nhắc xử lý cục bộ, secure computation hoặc differential privacy khi phù hợp với use case.
7. Kiểm soát lưu trữ và truy cập embedding; không xem embedding là dữ liệu vô danh mặc định.

Output ít chi tiết hơn thường làm giảm một số tín hiệu nhưng có thể ảnh hưởng trải nghiệm và khả năng kiểm chứng. Phải thử cả **tính hữu ích** và **mức rủi ro còn lại**.

## 7. Model extraction và model stealing

**Model extraction** nhằm xây dựng một mô hình thay thế hoặc sao chép hành vi mô hình mục tiêu bằng cách truy vấn output. Bản thân model stealing chủ yếu là rủi ro tài sản trí tuệ và an ninh, nhưng cũng có thể làm tăng rủi ro quyền riêng tư nếu mô hình thay thế được dùng để phân tích, mô phỏng hoặc suy diễn về dữ liệu.

Các dấu hiệu:
- Nhiều truy vấn có cấu trúc, trải rộng input space.
- Tài khoản mới xuất hiện với pattern giống nhau.
- Tần suất, loại input hoặc mức độ bao phủ bất thường.
- Thu thập logits, confidence, ranking hoặc vector.
- Mô phỏng hành vi API với nhiều phiên bản input.

Biện pháp:
- Xác thực và ủy quyền theo đối tượng, giới hạn quota theo client/use case.
- Theo dõi truy vấn lặp và dấu hiệu probing, có kiểm soát false positive.
- Giảm output nội bộ và giới hạn endpoint chẩn đoán.
- Quản lý API key, tenant, billing/usage, credential rotation và incident response.
- Thử khả năng trích xuất với đội red-team và kiểm tra mức mô hình thay thế tái hiện được hành vi nhạy cảm.

**Rate limit đơn thuần không đủ:** attacker có thể dùng nhiều tài khoản, IP hoặc khoảng thời gian khác nhau. Cần kiểm soát ở cấp danh tính, tenant, mục đích, quota tổng hợp và phát hiện hành vi.

## 8. Training data extraction và memorization

Mô hình có thể ghi nhớ một số chuỗi hoặc mẫu hiếm trong dữ liệu huấn luyện, đặc biệt khi dữ liệu lặp lại, độc nhất hoặc có cấu trúc dễ tái tạo. **Training data extraction** là việc khai thác output để khôi phục các ví dụ đã ghi nhớ.

Với LLM, rủi ro có thể xuất hiện khi prompt hoặc chuỗi hội thoại dẫn tới mô hình tiếp tục một đoạn văn bản nhạy cảm đã học. Với mô hình khác, output có thể làm lộ bản ghi hiếm hoặc đặc trưng rất cụ thể.

### 8.1. Yếu tố làm tăng khả năng ghi nhớ

- Dữ liệu cá nhân hiếm, duy nhất hoặc có cấu trúc dễ nhớ.
- Một mẫu lặp nhiều lần trong tập huấn luyện.
- Mô hình có dung lượng lớn so với lượng dữ liệu đa dạng.
- Huấn luyện nhiều epoch hoặc có quy trình tối ưu làm tăng memorization.
- Thiếu làm sạch, lọc, deduplication và phân loại dữ liệu.
- Mô hình được fine-tune bằng dữ liệu cá nhân hoặc hội thoại riêng.
- Prompting, decoding và API cho phép nhiều lần lấy mẫu hoặc tìm chuỗi tiếp diễn.

Không thể suy ra rằng mọi mô hình lớn đều rò rỉ dữ liệu hoặc mọi đoạn văn bản giống dữ liệu huấn luyện đều là extraction. Cần kiểm chứng nguồn gốc, độ hiếm, tính chính xác và khả năng liên kết tới cá nhân.

### 8.2. Biện pháp bảo vệ dữ liệu huấn luyện

- Lập data provenance và inventory: nguồn dữ liệu, mục đích, quyền, loại cá nhân, thời hạn và người nhận.
- Loại dữ liệu không cần thiết, secret, token, credential và dữ liệu cá nhân ngoài phạm vi trước huấn luyện.
- Deduplicate và làm sạch dữ liệu, nhưng không xem đó là bảo đảm không ghi nhớ.
- Giảm hoặc giới hạn việc đưa dữ liệu nhận dạng trực tiếp/nhạy cảm vào prompt, fine-tuning và evaluation set khi không cần.
- Tách tập dữ liệu theo mục đích, phân quyền truy cập và kiểm soát bản sao/cache/checkpoint.
- Dùng quy trình huấn luyện privacy-aware, regularization và differential privacy khi phù hợp.
- Kiểm thử extraction bằng dữ liệu canary được phép sử dụng và dữ liệu tổng hợp.
- Có quy trình xử lý khi phát hiện output tái tạo dữ liệu: hạn chế endpoint, điều tra, khắc phục mô hình và đánh giá tác động.

### 8.3. Canary records và giới hạn

Một số tổ chức sử dụng chuỗi canary tổng hợp được tạo riêng cho mục đích kiểm thử. Nếu chuỗi canary xuất hiện trong output ngoài điều kiện dự kiến, nó có thể giúp phát hiện việc ghi nhớ/trích xuất.

Tuy nhiên:
- Canary không đại diện toàn bộ dữ liệu cá nhân hoặc mọi kiểu extraction.
- Canary cần được quản lý để không vô tình trở thành dữ liệu thật.
- Việc canary không xuất hiện không chứng minh mô hình không ghi nhớ thông tin khác.
- Không dùng dữ liệu cá nhân thực làm canary chỉ để dễ nhận diện nếu không có mục đích và điều kiện xử lý phù hợp.

## 9. Suy diễn từ embedding và vector đặc trưng

**Embedding** biểu diễn dữ liệu bằng vector số, thường dùng cho tìm kiếm ngữ nghĩa, phân cụm, xếp hạng hoặc truy xuất tăng cường. Embedding không phải một dạng ẩn danh tự động.

Rủi ro:
- Vector có thể giữ dấu hiệu về danh tính, chủ đề nhạy cảm hoặc đặc trưng nguồn.
- So khớp với embedding khác có thể tiết lộ quan hệ hoặc sự trùng lặp.
- Embedding có thể bị truy vấn hàng loạt để lập hồ sơ.
- Vector lưu trong kho tìm kiếm có thể bị lộ qua API, backup hoặc log.
- Nếu có dữ liệu nền, attacker có thể liên kết embedding với người hoặc tài liệu cụ thể.

### 9.1. Bảng kiểm bảo vệ embedding

| Câu hỏi | Kiểm soát |
| --- | --- |
| Ai tạo và đọc embedding? | IAM, service identity, quyền theo tenant và mục đích. |
| Có cần lưu vector cá nhân không? | Xem xét truy xuất tại nguồn, TTL, hoặc xử lý không lưu nếu phù hợp. |
| Vector có thể liên kết danh tính? | Kiểm thử linkage và membership; không gắn nhãn anonymous chỉ vì không có tên. |
| API trả top-k kết quả có thể tiết lộ gì? | Giới hạn đối tượng, ranking, metadata và số lần truy vấn. |
| Vector được dùng ở mục đích nào? | Purpose mapping cho search, recommendation, analytics hoặc model training. |
| Xóa dữ liệu nguồn có xóa vector không? | Data lineage, deletion workflow, index rebuild và backup. |

Nếu một người yêu cầu xóa dữ liệu nguồn, cần biết embedding, index, cache và nội dung dẫn xuất có còn liên kết được hay không. Việc xóa bản ghi nguồn không tự động làm vector biến mất.

## 10. Suy diễn qua output của LLM và RAG

LLM tạo văn bản xác suất và có thể dùng dữ liệu từ prompt, fine-tuning, retrieval hoặc công cụ. **RAG (Retrieval-Augmented Generation)** có thể đưa tài liệu từ một kho dữ liệu vào ngữ cảnh sinh câu trả lời; do đó quyền truy cập phải được áp dụng ở cả bước truy xuất và bước tạo output.

### 10.1. Các đường rò rỉ thường gặp

- Prompt chứa PII nhưng bị lưu nguyên văn trong log, trace hoặc lịch sử hội thoại.
- RAG truy xuất tài liệu của người dùng/tenant khác do thiếu ACL hoặc filter.
- LLM tổng hợp nhiều mẩu thông tin, làm lộ dữ liệu mà từng tài liệu riêng lẻ khó nhận thấy.
- Model có thể tái tạo đoạn dữ liệu hiếm từng học hoặc fine-tune.
- Tool output chứa secret hoặc hồ sơ nhưng model đưa vào câu trả lời.
- Citation hoặc metadata hiển thị tên file, đường dẫn, tenant hay thông tin nguồn nhạy cảm.
- Hệ thống dùng output của model làm quyết định tự động mà không đánh giá tác động và quyền của cá nhân.

### 10.2. Kiểm soát cho RAG

1. Kiểm quyền truy xuất **trước khi tài liệu được đưa vào prompt**.
2. Gắn tenant, owner, purpose, retention và access policy cho nguồn tài liệu.
3. Không chỉ dựa vào prompt bảo model “không tiết lộ” để bảo vệ dữ liệu.
4. Giảm nội dung tài liệu theo đúng câu hỏi và quyền người dùng; không đưa toàn bộ hồ sơ vào context.
5. Kiểm soát tool, connector và quyền của service account; least privilege.
6. Giới hạn output/citation để không tiết lộ metadata hoặc nội dung ngoài phạm vi.
7. Kiểm tra prompt injection và tài liệu độc hại có thể làm lộ nguồn dữ liệu khác.
8. Bảo vệ log, session replay, conversation history và cache theo vòng đời.
9. Test bằng tài khoản/tenant độc lập và dữ liệu mồi tổng hợp.
10. Theo dõi output thực tế qua kiểm soát có giới hạn, tránh lưu thêm PII chỉ để giám sát.

### 10.3. Prompt instruction không phải access control

Câu lệnh “không tiết lộ hồ sơ người khác” có thể hỗ trợ hành vi mô hình, nhưng không thay được:
- Authorization tại retrieval layer.
- Quyền tài nguyên ở connector/API.
- Phân vùng tenant.
- Schema filtering và output controls.
- Quản lý lịch sử và cache.

Nếu LLM đã nhận dữ liệu không được phép, việc yêu cầu nó không nhắc lại không loại bỏ nguy cơ từ log, tool call hoặc output sai.

## 11. Suy diễn từ thống kê, dashboard và báo cáo

Một báo cáo tổng hợp có thể làm lộ thông tin cá nhân khi nhóm nhỏ hoặc khi nhiều truy vấn chồng lấp.

### 11.1. Ví dụ difference attack

Giả định một dashboard công bố số người thuộc một nhóm bệnh lý:

- Truy vấn A: số người trong toàn bộ nhóm là 20.
- Truy vấn B: số người trong nhóm, trừ một cá nhân cụ thể, là 19.
- Hiệu hai kết quả là 1, có thể tiết lộ thông tin về người bị loại ra nếu các giả định khác đều đúng.

Đây là minh họa **suy diễn từ các thống kê liên quan**. Kích thước nhóm tối thiểu có thể giúp giảm nguy cơ nhưng không luôn đủ khi có nhiều truy vấn hoặc dữ liệu nền.

### 11.2. Biện pháp

- Suppression nhóm nhỏ, gộp các nhóm hoặc làm thô thuộc tính.
- Kiểm soát truy vấn chồng lấp và số lần truy vấn có liên quan.
- Áp dụng differential privacy khi có mô hình công bố phù hợp; quản lý ngân sách riêng tư và composition.
- Kiểm quyền dashboard/export theo vai trò và mục đích.
- Kiểm thử khả năng kết hợp nhiều kỳ báo cáo và nguồn ngoài.
- Hạn chế hiển thị breakdown hiếm khi có trẻ em hoặc nhóm dễ bị tổn thương.

Không nên dựa vào một ngưỡng k-anonymity hoặc min group size như bảo đảm toàn diện. Các công bố lặp lại, thuộc tính nhạy cảm đồng nhất hoặc liên kết với dữ liệu ngoài vẫn có thể làm lộ thông tin.

## 12. Side channels: thông tin rò rỉ ngoài response chính

**Side channel** là tín hiệu phụ có thể tiết lộ thông tin về hoạt động hoặc trạng thái nội bộ của hệ thống. Ví dụ:

- Thời gian phản hồi khác nhau theo việc một record có tồn tại.
- Kích thước response hoặc số kết quả khác nhau theo đặc điểm nhạy cảm.
- Mã lỗi phân biệt “không tồn tại” và “tồn tại nhưng không được phép”.
- Cache hit/miss cho phép suy ra một nội dung đã được truy vấn.
- Pagination hoặc thứ tự xếp hạng tiết lộ đặc điểm của tập dữ liệu.
- Streaming token hoặc tốc độ sinh có thể phản ánh đường đi nội bộ.
- Hành vi rate limit khác nhau giữa các nhóm hoặc tài khoản.

### 12.1. Ví dụ đơn giản

Một endpoint trả về:
- 404 nếu người bệnh không có trong hệ thống.
- 403 nếu người bệnh có tồn tại nhưng người gọi không có quyền.

Người gọi có thể dùng response để xác định một người có phải bệnh nhân hay không. Trong một số bối cảnh, thiết kế response đồng nhất có thể giảm rủi ro tồn tại tài nguyên bị tiết lộ.

**Lưu ý:** trả chung 404 không thay thế authorization và không phải lúc nào cũng phù hợp. Cần cân nhắc khả năng debug, hỗ trợ người dùng, audit nội bộ và yêu cầu nghiệp vụ.

### 12.2. Biện pháp side-channel

- Chuẩn hóa phản hồi và lỗi ở mức cần thiết để tránh tiết lộ sự tồn tại.
- Xem xét timing và kích thước output khi thông tin nền nhạy cảm.
- Kiểm soát cache, key partition, TTL và quyền xem cache.
- Giới hạn truy vấn, pagination, ranking và khả năng probing.
- Tránh để debug endpoint hoặc error message công khai.
- Kiểm thử timing/behavior với nhiều lần chạy và môi trường phù hợp.
- Không thêm độ trễ ngẫu nhiên một cách mù quáng; có thể ảnh hưởng hiệu năng mà không loại hết tín hiệu.

## 13. Các biện pháp giảm suy diễn theo từng lớp

Không có kiểm soát duy nhất đủ cho mọi dạng inference. Nên thiết kế theo lớp.

| Lớp | Biện pháp | Rủi ro mục tiêu |
| --- | --- | --- |
| **Dữ liệu** | Data minimization, loại dữ liệu không cần, deduplication, provenance, lọc secret/PII | Memorization, extraction, rủi ro dữ liệu huấn luyện. |
| **Huấn luyện** | Regularization, early stopping, đánh giá overfitting, DP training khi phù hợp | Membership inference, một số dạng memorization. |
| **Mô hình** | Giới hạn mô hình/checkpoint, phân vùng mục đích, bảo vệ embedding | Trích xuất và lạm dụng mô hình/đặc trưng. |
| **Output** | Ẩn logits/confidence không cần, rút gọn precision, giảm metadata | Model inversion và suy diễn qua output chi tiết. |
| **API** | Authentication, authorization, scope, quota, rate limit, abuse detection | Truy vấn hàng loạt và probing. |
| **Thống kê** | Aggregation, suppression, generalization, differential privacy | Suy diễn từ báo cáo/cohort. |
| **RAG/retrieval** | ACL ở nguồn, filter trước prompt, least privilege, citation filtering | Rò rỉ qua tài liệu và công cụ. |
| **Vận hành** | Monitoring, audit metadata, incident response, model/version review | Phát hiện và giới hạn lạm dụng. |
| **Quản trị** | Purpose review, DPIA/PIA, vendor controls, retention và quyền chủ thể | Sử dụng sai mục đích và rủi ro vòng đời. |

### 13.1. Quy tắc lựa chọn

- Nếu rủi ro xuất phát từ **thu dữ liệu dư**, giải pháp ưu tiên là giảm dữ liệu trước huấn luyện.
- Nếu rủi ro đến từ **truy vấn lặp**, cần kiểm soát API, quyền, quota và phát hiện hành vi.
- Nếu rủi ro từ **báo cáo tổng hợp**, cần đánh giá cấu trúc truy vấn, nhóm nhỏ và composition.
- Nếu rủi ro từ **RAG**, kiểm quyền ở retrieval và nguồn, không chỉ ở câu trả lời.
- Nếu rủi ro từ **memorization**, đánh giá dữ liệu, quá trình huấn luyện và khả năng extraction.
- Nếu rủi ro từ **mục đích mới**, kiểm soát quản trị và điều kiện xử lý; thêm rate limit không giải quyết vấn đề mục đích.

## 14. Differential privacy và giới hạn

**Differential privacy (DP)** là một khung toán học để giới hạn ảnh hưởng của việc một cá nhân có mặt hoặc không có mặt trong dataset đến phân phối kết quả của một cơ chế công bố/thuật toán, dưới các giả định cụ thể.

Một cách diễn đạt trực quan: kết quả đầu ra trong hai dataset chỉ khác nhau bởi một cá nhân được thiết kế để không khác biệt quá mức theo bảo đảm định lượng đã chọn.

### 14.1. Epsilon và delta ở mức khái niệm

Trong một định nghĩa phổ biến, cơ chế DP có tham số epsilon và delta. Epsilon nhỏ hơn thường tương ứng bảo đảm riêng tư mạnh hơn trong cùng thiết kế, nhưng có thể làm giảm utility; delta là phần xác suất vi phạm bổ sung trong định nghĩa approximate DP.

Không có giá trị epsilon/delta phù hợp mọi bài toán. Cần:
- Xác định **unit of privacy**: một event, một record, một người hay một hộ gia đình.
- Định nghĩa adjacency và mức đóng góp tối đa của mỗi chủ thể.
- Tính composition qua nhiều lần truy vấn/huấn luyện.
- Quản lý privacy accountant và ngân sách theo thời gian.
- Đánh giá utility và rủi ro ở từng nhóm.
- Công bố thông tin cần thiết cho người có thẩm quyền đánh giá.

### 14.2. DP không giải quyết mọi rủi ro

DP không tự:
- Xác nhận dataset được thu thập với mục đích/điều kiện xử lý phù hợp.
- Bảo vệ dữ liệu trong prompt, log, backup hoặc API không áp dụng DP.
- Ngăn mọi suy luận thuộc tính về nhóm khi thuộc tính đó vốn đúng với phần lớn nhóm.
- Bảo vệ output không thuộc cơ chế được phân tích.
- Xóa dữ liệu ở hệ thống nguồn hoặc nhà cung cấp.
- Loại bỏ sai lệch mô hình hoặc quyết định bất lợi.

DP là công cụ mạnh khi bài toán và giả định phù hợp, nhưng phải được triển khai, đo lường và quản trị đúng.

## 15. Kiểm thử privacy inference

Kiểm thử phải mô phỏng **quyền và kiến thức của attacker**, không chỉ chạy unit test cho model.

### 15.1. Các nhóm kiểm thử

| Test group | Mục tiêu | Bằng chứng |
| --- | --- | --- |
| Membership inference | Đánh giá khả năng phân biệt member/non-member | ROC/AUC, attack advantage, TPR ở các FPR phù hợp |
| Attribute/property inference | Đánh giá khả năng suy ra thuộc tính ẩn/tính chất tập | Độ chính xác so với baseline và prior knowledge |
| Model inversion | Xem output có hỗ trợ tái tạo đặc trưng nhạy cảm | Chất lượng reconstruction và khả năng nhận dạng/liên kết |
| Training data extraction | Tìm chuỗi hiếm hoặc canary tổng hợp có thể tái tạo | Ví dụ output, mức độ trùng khớp, provenance |
| Embedding leakage | Kiểm membership/linkability/attribute trên vector | Kết quả thử với dữ liệu đối chứng |
| RAG access isolation | Ngăn truy xuất và trả lời cross-tenant | Test tài liệu mồi, ACL và citation |
| Side channel | Đo timing, status, size, cache behavior | Phân tích phân phối, chênh lệch và độ tin cậy |
| Query abuse/model extraction | Kiểm soát probing và truy vấn hàng loạt | Usage pattern, quota enforcement và cảnh báo |

### 15.2. Vì sao cần baseline?

Một attack model có thể đạt độ chính xác cao chỉ vì thuộc tính vốn phổ biến hoặc dễ đoán từ auxiliary data. Cần so sánh:

- **Prior-only baseline:** đoán theo tỷ lệ phổ biến trước khi xem output.
- **Output-based attack:** dùng output mô hình để cải thiện dự đoán.
- **Attack advantage:** mức cải thiện so với baseline ở điều kiện xác định.
- **Các threshold khác nhau:** cân nhắc false positive rate (FPR) và true positive rate (TPR).
- **Subgroup evaluation:** đánh giá trên nhóm dữ liệu nhạy cảm và nhóm có mức đại diện khác nhau.

Không chỉ báo một AUC duy nhất mà không nói dataset, sampling, attacker knowledge, threshold, số lần truy vấn và mức độ bất định.

### 15.3. Mẫu kế hoạch kiểm thử

~~~yaml
test_id: PRIV-AI-017
target: customer-risk-model-v4
risk: membership_inference
attacker_access:
  - public_prediction_api
  - repeated_queries_within_test_quota
protected_data:
  category: sensitive_health_indicator
  test_data: synthetic_or_approved_fixture
method:
  - construct_member_non_member_pairs
  - measure_prior_baseline
  - train_attack_classifier
  - evaluate_on_held_out_subjects
metrics:
  - auc
  - true_positive_rate_at_fixed_false_positive_rate
  - attack_advantage
scope:
  - aggregate
  - subgroup
  - model_version
limitations:
  - synthetic test data does not represent all real-world auxiliary information
owner: ai-privacy-review
~~~

Đây là mẫu khung, không phải ngưỡng chấp nhận. Việc dùng dữ liệu thực cho đánh giá phải có mục đích, quyền truy cập, bảo vệ, retention và điều kiện phù hợp.

## 16. Thiết kế thí nghiệm membership inference an toàn

Một kiểm thử có kiểm soát có thể gồm:

1. Xây dựng tập member và non-member từ dữ liệu giả/tổng hợp hoặc dữ liệu được phép dùng cho đánh giá.
2. Đảm bảo hai tập có phân phối và cách tiền xử lý được hiểu rõ.
3. Truy cập mô hình với đúng quyền mà attacker được giả định có.
4. Thu output trong giới hạn truy vấn được phê duyệt.
5. Xây baseline chỉ dùng prior hoặc feature đầu vào để biết mức dự đoán nền.
6. Đánh giá attack trên tập holdout tách theo **chủ thể**, tránh cùng một cá nhân xuất hiện ở train và test theo cách gây rò rỉ đánh giá.
7. Tính AUC, TPR ở FPR xác định và sai số/tin cậy nếu phù hợp.
8. Phân tích subgroup, dữ liệu hiếm và mẫu có độ nhạy cao.
9. So sánh trước/sau biện pháp giảm thiểu.
10. Ghi rõ giới hạn, không diễn giải kết quả attack như bằng chứng một người thực sự có trong train.

Các phép thử nên dùng môi trường cô lập và dữ liệu được phép. Không thực hiện truy vấn suy diễn lên hồ sơ thật của người dùng hoặc dịch vụ bên ngoài khi không có thẩm quyền.

## 17. Đánh giá output design trước khi phát hành

Một mô hình có thể giữ nguyên nhưng API output thay đổi đáng kể. Vì vậy, privacy review cần tham gia cả thiết kế API và UX.

### 17.1. Bảng lựa chọn output

| Output | Lợi ích | Rủi ro cần xem |
| --- | --- | --- |
| Nhãn duy nhất | Đơn giản, dễ sử dụng | Vẫn tiết lộ phân loại nhạy cảm. |
| Score đã làm tròn | Hữu ích cho thứ tự hoặc ngưỡng | Có thể cho phép suy luận qua nhiều truy vấn. |
| Full probability vector | Hữu ích cho debug/decision analysis | Nhiều tín hiệu cho inversion và membership. |
| Logits | Hỗ trợ phân tích mô hình | Mức chi tiết cao, thường không cần cho client phổ thông. |
| Embedding | Search/retrieval và matching | Liên kết, membership, attribute inference. |
| Explanation/saliency | Tăng khả năng hiểu kết quả | Có thể tiết lộ feature, nguồn dữ liệu hoặc thuộc tính nhạy cảm. |
| Top-k kết quả | Tăng trải nghiệm tìm kiếm | Suy ra nội dung nằm trong index, kể cả nhóm nhỏ. |
| Văn bản LLM | Dễ sử dụng, linh hoạt | Có thể tái tạo dữ liệu, kết hợp hồ sơ và tiết lộ nguồn. |

### 17.2. Câu hỏi khi thiết kế API

- Client thật sự cần nhãn, score hay cả vector xác suất?
- Có cần trả score chính xác đến nhiều chữ số thập phân?
- Có cần cung cấp endpoint so sánh arbitrary input với đối tượng cá nhân?
- Client có thể truy vấn lặp hoặc thay đổi input để cô lập một cá nhân không?
- Có cần trả metadata về nguồn tài liệu hoặc embedding?
- Response có được cache, lưu lịch sử hoặc gửi tới analytics?
- Người dùng có quyền xem output này và có thể xem output của người khác không?
- Output có được dùng để ra quyết định có ảnh hưởng đáng kể tới cá nhân không?
- Có phương án người dùng yêu cầu xem xét lại hoặc sửa dữ liệu đầu vào không?

## 18. Theo dõi và giám sát trong production

Giám sát giúp phát hiện pattern bất thường, nhưng chính telemetry cũng là hoạt động xử lý dữ liệu.

### 18.1. Dấu hiệu cần theo dõi

- Nhiều query có cấu trúc tương tự, input biến đổi nhỏ hoặc quét không gian đầu vào.
- Một client yêu cầu logits/embedding hoặc output chi tiết bất thường.
- Tần suất truy vấn khác biệt rõ so với baseline sản phẩm.
- Tài khoản/tenant phối hợp truy vấn cùng một đối tượng hoặc cohort.
- Truy vấn báo cáo có overlap lớn giữa các nhóm nhỏ.
- RAG tìm cách truy cập tài liệu ngoài tenant hoặc citation không được phép.
- Output lặp lại chuỗi canary tổng hợp hoặc nội dung đáng ngờ.
- Tỷ lệ lỗi, response size và latency khác nhau theo trạng thái tài nguyên nhạy cảm.

### 18.2. Metric giám sát an toàn hơn

| Metric | Cách đo đề xuất |
| --- | --- |
| Query anomaly count | Đếm pattern theo client/endpoint, không lưu toàn bộ prompt nếu không cần. |
| High-detail output requests | Số request truy cập logits/embedding/diagnostic, gắn với role. |
| Cross-tenant retrieval denies | Số lần từ chối, mã nguồn và hệ thống; tránh ghi nội dung tài liệu. |
| Canary exposure events | Đếm/phân loại sự kiện và tham chiếu bằng chứng ở kho riêng. |
| Rate-limit triggers | Số lần vượt quota và nhóm hành vi. |
| Privacy test drift | Thay đổi kết quả attack evaluation giữa model version. |
| Output leakage findings | Findings được xác minh theo loại dữ liệu, không đưa PII thô vào dashboard. |

Không nên tự động khóa người dùng chỉ từ một anomaly score mà không có kiểm tra thích hợp. Một hệ thống sử dụng hợp pháp với tần suất cao có thể bị false positive; cần chính sách escalation và cách khôi phục quyền nếu chặn nhầm.

## 19. Quản lý vòng đời dữ liệu và output dẫn xuất

Output của mô hình cũng cần có **mục đích, retention, quyền truy cập và cách xử lý yêu cầu quyền**.

### 19.1. Phân loại tài sản AI/ML

| Tài sản | Ví dụ | Câu hỏi vòng đời |
| --- | --- | --- |
| Input/request | Prompt, features, hồ sơ truy vấn | Có lưu không? mục đích, retention và quyền là gì? |
| Output | Prediction, confidence, generated response | Có lưu, chia sẻ, dùng ra quyết định hay gắn vào hồ sơ không? |
| Embedding | Vector từ hồ sơ/tài liệu | Xóa hoặc tái tạo index thế nào? |
| Training data | Tập dữ liệu huấn luyện | Nguồn, quyền, mục đích, bản sao và retention? |
| Checkpoint/weights | Trọng số, bản fine-tune | Có khả năng memorization/extraction? |
| Evaluation data | Prompt, canary, test fixtures | Có dữ liệu thật không, ai được truy cập? |
| Logs/traces | Request metadata, token trace | Có prompt/output nhạy cảm không? |
| Derived features | Risk score, cohort, profile | Còn liên kết với cá nhân không? |
| Reports | Dashboard, export, thống kê | Có nhóm nhỏ hoặc truy vấn lặp làm lộ thông tin? |

### 19.2. Khi chủ thể dữ liệu thực hiện quyền

Tùy quy định và bối cảnh, cần đánh giá:
- Dữ liệu nguồn có thể được truy cập, sửa, xóa hoặc hạn chế theo quy trình nào?
- Output và hồ sơ dẫn xuất có thể tìm thấy và xử lý không?
- Embedding/index, cache và bản sao có cần được xóa hoặc tái tạo?
- Dữ liệu huấn luyện đã đưa vào checkpoint/model cần biện pháp nào và khả thi đến đâu?
- Có thể sử dụng machine unlearning, retraining hoặc phương án khác không?
- Làm sao kiểm chứng hiệu lực và giữ bằng chứng tối thiểu?

**Machine unlearning không phải nút xóa phổ quát.** Khả năng loại ảnh hưởng dữ liệu khỏi mô hình phụ thuộc kiến trúc, quy trình huấn luyện và phương pháp xác minh; việc xóa mẫu trong dataset không chứng minh weights không còn chứa thông tin liên quan.

## 20. Đánh giá tác động quyền riêng tư cho hệ thống AI

Một DPIA/PIA liên quan AI nên mô tả rõ các rủi ro inference và quyết định giảm thiểu.

Nội dung cần xem xét:

1. **Mục đích và đối tượng:** hệ thống dùng để làm gì, ai chịu tác động, có nhóm dễ bị tổn thương không?
2. **Nguồn và dữ liệu:** input, training, fine-tuning, RAG, embedding, log và dữ liệu tổng hợp.
3. **Output:** loại response, độ chi tiết, số lần truy vấn, khả năng liên kết, khả năng gây hậu quả.
4. **Threat model:** attacker, quyền, auxiliary knowledge, black/gray/white-box và collusion.
5. **Rủi ro:** membership, attribute/property inference, inversion, extraction, side channel và linkage.
6. **Tính cần thiết:** có thể giảm dữ liệu, đổi output, tính toán cục bộ hoặc bỏ mô hình không?
7. **Biện pháp:** minimization, access control, output control, DP, query limit, RAG ACL, retention, deletion.
8. **Đánh giá hiệu quả:** attack evaluation, subgroup, false positive, utility và giới hạn test.
9. **Rủi ro còn lại:** thông tin chưa thể bảo vệ, nguồn quan sát thiếu, phụ thuộc vendor.
10. **Quyết định:** chủ sở hữu, người phê duyệt, điều kiện phát hành, trigger đánh giá lại và quy trình ứng phó.

Việc có cần DPIA/PIA theo hình thức hoặc ngưỡng pháp lý cụ thể phải được xác định theo quy định áp dụng và đặc điểm xử lý. Không thể kết luận chỉ vì hệ thống sử dụng AI hoặc có output score.

## 21. Ví dụ xuyên suốt: API dự đoán nguy cơ sức khỏe

### 21.1. Thiết kế ban đầu

Một dịch vụ nhận một số chỉ số sức khỏe và trả:

~~~json
{
  "risk_label": "high",
  "probabilities": {
    "low": 0.02,
    "medium": 0.18,
    "high": 0.80
  },
  "embedding": [0.12, -0.08, 0.33, 0.41],
  "explanation": "Kết quả liên quan đến một số đặc điểm bệnh sử..."
}
~~~

Client chỉ cần hiển thị nhóm khuyến nghị. Nhưng API trả cả xác suất, embedding và explanation. Các output chi tiết có thể hỗ trợ suy diễn, đối chiếu, membership testing hoặc tái tạo đặc trưng.

### 21.2. Cách giảm output theo nhu cầu

Nếu chức năng chỉ cần hiển thị hướng dẫn tiếp theo, có thể cân nhắc:

~~~json
{
  "result_category": "review_recommended",
  "next_step_code": "contact_health_professional"
}
~~~

Đây là ví dụ giản lược, không phải khuyến nghị y khoa hoặc bảo đảm riêng tư. Nhóm chuyên môn phải đảm bảo output không làm sai lệch ý nghĩa, không che thông tin cần thiết cho quyết định an toàn và có cơ chế giải thích phù hợp.

### 21.3. Các kiểm soát bổ sung

- Chỉ actor có quyền và mục đích phù hợp mới gọi API theo từng hồ sơ.
- Không trả embedding hoặc full probability vector cho client phổ thông.
- Giới hạn truy vấn thử và phát hiện thay đổi input có pattern probing.
- Kiểm thử MIA/attribute inference trước và sau khi giảm output.
- Không log raw input, bệnh sử hoặc output nhạy cảm vào APM/analytics.
- Đặt retention cho request/response và bản sao dẫn xuất.
- Xác minh nhà cung cấp không dùng dữ liệu cho mục đích khác ngoài phạm vi đã đánh giá.
- Có quy trình tiếp nhận khi output tiết lộ hoặc phân loại sai một cá nhân.

### 21.4. Điều không được đánh đổi

Giảm output không được khiến người dùng mất thông tin cần thiết để hiểu quyết định hoặc thực hiện quyền phù hợp. Cần đánh giá **utility, safety, transparency và privacy** cùng lúc, nhất là với dự đoán có ảnh hưởng đến chăm sóc sức khỏe.

## 22. Các lỗi thường gặp khi đánh giá suy diễn từ output

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra response có chứa PII trực tiếp không | Bỏ qua membership, inference, linkage và side channels. | Threat model các cuộc tấn công qua nhiều output. |
| Cho rằng label đã đủ an toàn | Một nhãn nhạy cảm vẫn tiết lộ thông tin. | Đánh giá giá trị của nhãn trong bối cảnh và nguồn nền. |
| Công khai confidence/logits để debug | Tăng tín hiệu cho inversion và membership inference. | Chỉ cung cấp khi cần, phân quyền và giới hạn truy vấn. |
| Coi embedding là anonymous | Vẫn có thể liên kết, membership hoặc suy ra thuộc tính. | Kiểm thử vector và quản lý như dữ liệu có khả năng liên kết. |
| Dùng rate limit làm biện pháp duy nhất | Attacker phân tán request qua tài khoản/tenant. | Kết hợp danh tính, quota tổng hợp, detection và output controls. |
| Chỉ test mô hình trung bình | Bỏ sót subgroup có rủi ro cao hoặc dữ liệu hiếm. | Đánh giá subgroup và ngữ cảnh nhạy cảm. |
| Dùng một AUC làm kết luận | Không thể hiện FPR/TPR, baseline, attacker knowledge hoặc bất định. | Báo cáo nhiều metric và phương pháp đánh giá. |
| Tin prompt instruction thay access control | LLM đã nhận dữ liệu không đúng quyền. | ACL ở retrieval, connector, tool và backend. |
| Xóa source nhưng quên embedding/weights/log | Dữ liệu dẫn xuất vẫn còn hoặc được tái tạo. | Data lineage và deletion workflow toàn vòng đời. |
| Không kiểm thử query chồng lấp của dashboard | Có thể suy ra cá nhân qua nhiều thống kê. | Query auditing, suppression và privacy budget phù hợp. |
| Coi DP bảo đảm mọi lớp dữ liệu | Prompt/log/API không dùng DP vẫn có thể lộ. | Xác định đúng cơ chế và biên bảo vệ. |
| Không kiểm tra side channel | Timing/status/size/cache có thể để lộ sự tồn tại. | Behavioral tests trong threat model. |
| Không ghi giới hạn kết luận | Người quản lý hiểu nhầm “không tìm thấy attack” thành “không có rủi ro”. | Ghi scope, coverage, giả định và vùng chưa thử. |

## 23. Checklist trước khi cung cấp output AI/ML

- [ ] Mục đích của output và nhóm người nhận đã được xác định.
- [ ] Loại dữ liệu/thuộc tính có thể suy ra và hậu quả với cá nhân đã được mô tả.
- [ ] Threat model bao gồm attacker, mức truy cập, auxiliary data và số lần truy vấn.
- [ ] Đã xem xét membership, attribute/property inference, inversion, extraction và side channels khi phù hợp.
- [ ] Output chỉ có nhãn/score/embedding/logits/explanation cần thiết cho use case.
- [ ] API kiểm quyền theo actor, resource, tenant và mục đích; quota và lạm dụng được xử lý.
- [ ] RAG/retrieval/connector kiểm ACL trước khi dữ liệu vào prompt.
- [ ] Dữ liệu huấn luyện được quản lý provenance, minimization, retention và quyền truy cập.
- [ ] Embedding, weights, checkpoint, output, logs và cache được phân loại và quản lý vòng đời.
- [ ] Đã kiểm tra khả năng liên kết với dữ liệu nền và rủi ro nhóm nhỏ.
- [ ] Privacy evaluation có baseline, holdout theo chủ thể, subgroup và giới hạn diễn giải.
- [ ] Có đánh giá utility, an toàn, khả năng hiểu và false positive của các biện pháp.
- [ ] Differential privacy (nếu dùng) có unit of privacy, adjacency, accountant và ngân sách được ghi nhận.
- [ ] Dashboard/telemetry đo an toàn, không tạo thêm kho PII dư thừa.
- [ ] Quy trình quyền chủ thể và xử lý xóa bao gồm output dẫn xuất, vector, cache, checkpoint khi áp dụng.
- [ ] Có giám sát, incident response và trigger đánh giá lại theo model/SDK/purpose version.
- [ ] Rủi ro còn lại và người có thẩm quyền quyết định được ghi nhận trước khi phát hành.

## 24. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Một mô hình chỉ trả về xác suất 0.95 cho một thuộc tính nhạy cảm, không trả hồ sơ gốc. Vì sao output này vẫn có thể là thông tin nhạy cảm?

*Gợi ý:* giá trị của dự đoán, người nhận, khả năng liên kết và hậu quả khi kết hợp dữ liệu nền.

**Câu hỏi 2.** Membership inference khác attribute inference như thế nào?

*Gợi ý:* “có trong tập train không?” khác với “có thuộc tính ẩn nào?”.

**Câu hỏi 3.** Vì sao việc ẩn logits nhưng vẫn cho phép truy vấn hàng nghìn lần có thể chưa đủ?

*Gợi ý:* output đơn giản lặp lại và auxiliary knowledge có thể kết hợp tạo tín hiệu.

**Câu hỏi 4.** RAG có ACL trong giao diện nhưng không kiểm ACL tại retrieval layer thì có rủi ro gì?

*Gợi ý:* dữ liệu trái quyền đã đi vào model context, log hoặc tool output trước khi câu trả lời được lọc.

**Câu hỏi 5.** Differential privacy có thể bảo vệ prompt và log của ứng dụng không?

*Gợi ý:* xác định đúng biên cơ chế DP và các đường xử lý không nằm trong cơ chế.

**Câu hỏi 6.** Nếu privacy attack evaluation không phát hiện extraction, có thể kết luận mô hình không ghi nhớ dữ liệu huấn luyện không?

*Gợi ý:* giới hạn tập test, phương pháp tấn công, attacker knowledge, dữ liệu hiếm và vùng chưa quan sát.

## 25. Bài tập thực hành: đánh giá suy diễn từ output của AI

Một nền tảng chăm sóc sức khỏe có mô hình dự đoán rủi ro từ chỉ số người dùng và lịch sử tương tác. API hiện trả nhãn, confidence score, top features và embedding; đội sản phẩm muốn cung cấp API cho đối tác bảo hiểm để hỗ trợ phân tích. Mô hình được fine-tune bằng hồ sơ lịch sử, trong đó có thể có dữ liệu nhạy cảm.

Hãy thực hiện:

1. Lập threat model cho ít nhất ba đối thủ: người dùng API hợp lệ, người nội bộ và đối thủ có auxiliary data.
2. Xác định thông tin cần bảo vệ: membership, thuộc tính sức khỏe, danh tính, đặc trưng mô hình và nội dung huấn luyện có thể ghi nhớ.
3. Phân loại từng trường output thành cần thiết/không cần/đang chờ đánh giá đối với mục đích sử dụng đã đề xuất.
4. Mô tả ít nhất bốn dạng attack phù hợp và bằng chứng có thể thu thập trong môi trường thử nghiệm được phép.
5. Đề xuất phương án giảm output, kiểm API, quota, kiểm RAG/connector nếu có và kiểm soát người nhận.
6. Thiết kế kế hoạch MIA với baseline, member/non-member, holdout theo người, AUC, TPR tại FPR xác định và phân tích subgroup.
7. Đề xuất kiểm tra memorization/extraction bằng fixture tổng hợp/canary; nêu giới hạn của việc không thấy canary.
8. Đánh giá việc dùng output cho bảo hiểm có làm thay đổi mục đích và hậu quả đối với cá nhân không; xác định nội dung cần privacy/legal review và DPIA/PIA nếu áp dụng.
9. Lập kế hoạch vòng đời cho input, output, embedding, checkpoint, log, export và bản sao bên nhận.
10. Viết tiêu chí phát hành, rủi ro còn lại, giám sát production và điều kiện dừng/thu hồi API.

**Tiêu chí hoàn thành:** giải pháp phải phân biệt được các dạng suy diễn, chỉ ra dữ liệu nào output có thể làm lộ, chọn kiểm soát theo threat model và chứng minh hiệu quả mà không thu thêm dữ liệu cá nhân không cần thiết.

## 26. Kết luận

**Suy diễn thông tin từ output** là rủi ro quyền riêng tư quan trọng của Machine Learning và AI. Một mô hình không cần trả nguyên dữ liệu cá nhân mới làm lộ thông tin; nhãn, confidence score, embedding, lời giải thích, báo cáo tổng hợp hoặc chuỗi phản hồi qua nhiều lần truy vấn đều có thể hỗ trợ attacker suy đoán membership, thuộc tính, đặc trưng hoặc dữ liệu đã ghi nhớ.

Quản lý rủi ro cần kết hợp **data minimization, kiểm soát mục đích, thiết kế output tối thiểu, authorization tại API và retrieval, giới hạn truy vấn, đánh giá privacy attack, bảo vệ dữ liệu dẫn xuất, retention/xóa và giám sát**. Mỗi kiểm soát cần gắn với threat model, bằng chứng và giới hạn cụ thể. Cách tiếp cận đó giúp tổ chức phát triển AI hữu ích mà vẫn bảo vệ con người và thông tin cá nhân trong toàn bộ vòng đời xử lý.

