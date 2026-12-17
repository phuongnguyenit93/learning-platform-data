# Lựa chọn giữa mô hình học sâu, mô hình truyền thống và luật nghiệp vụ

> **Chương:** Tổng quan học sâu  
> **Phạm vi:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, khả năng học biểu diễn và phương pháp tối ưu dựa trên kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ba cách giải quyết một bài toán: luật nghiệp vụ, mô hình học máy truyền thống và mô hình học sâu.
2. Xác định các điều kiện khiến từng cách phù hợp, bao gồm loại dữ liệu, lượng nhãn, mức độ rủi ro, khả năng giải thích, hạ tầng và chi phí vận hành.
3. Thiết kế thí nghiệm so sánh công bằng bằng tập dữ liệu kiểm thử, thước đo gắn với mục tiêu kinh doanh và đường cơ sở (baseline).
4. Đề xuất kiến trúc kết hợp luật và mô hình khi bài toán vừa có quy định bắt buộc vừa có phần cần suy luận từ dữ liệu.

## 1. Ba cách tiếp cận giải quyết các loại vấn đề khác nhau

Không phải bài toán có dữ liệu thì đều cần học máy; cũng không phải bài toán có ảnh, tiếng nói hoặc văn bản thì bắt buộc phải huấn luyện một mạng nơ-ron mới. Điểm xuất phát là **đầu ra cần tạo ra**, **thông tin có sẵn tại lúc dự đoán** và **cái giá phải trả khi hệ thống sai**.

### 1.1. Luật nghiệp vụ: quyết định được quy định rõ

Luật nghiệp vụ (business rules) biểu diễn trực tiếp tri thức, chính sách hoặc ràng buộc thành điều kiện và hành động. Ví dụ:

~~~python
def can_apply_discount(order_total, has_valid_coupon, coupon_expired):
    return (
        order_total >= 500_000
        and has_valid_coupon
        and not coupon_expired
    )
~~~

Đầu ra phụ thuộc vào điều kiện đã biết; với cùng đầu vào và cùng phiên bản chính sách, kết quả là xác định. Luật phù hợp cho kiểm tra định dạng, tính thuế theo công thức được xác nhận, phân quyền, quy trình phê duyệt và các ngưỡng nghiệp vụ phải tuân thủ tuyệt đối.

**Ưu điểm:** dễ kiểm tra từng trường hợp, dễ giải thích quyết định và không cần tập nhãn huấn luyện. **Giới hạn:** số nhánh có thể tăng nhanh; việc viết đủ luật cho ảnh, ngôn ngữ tự nhiên hoặc các mẫu tín hiệu phức tạp thường rất khó. Một bộ luật dài không tự động trở nên chính xác chỉ vì nó minh bạch; luật vẫn có thể thiếu trường hợp ngoại lệ hoặc phản ánh giả định đã lỗi thời.

Cần phân biệt **quy định bắt buộc** với **heuristic** (quy tắc phỏng đoán). “Không được cấp quyền nếu tài khoản chưa được xác thực” là quy định bắt buộc. “Văn bản có từ *khẩn* thì chắc chắn là yêu cầu khẩn” là heuristic, có thể sai khi người dùng viết “không khẩn”.

### 1.2. Học máy truyền thống: học quan hệ từ đặc trưng

Trong bài này, “mô hình truyền thống” chủ yếu chỉ các phương pháp học máy không sử dụng mạng nơ-ron sâu: hồi quy tuyến tính/logistic, cây quyết định, random forest, gradient boosting, SVM, Naive Bayes, cùng các mô hình thống kê thích hợp với bài toán. Người thiết kế thường lựa chọn hoặc tạo **đặc trưng** từ dữ liệu đầu vào.

Ví dụ, dự báo khách hàng có thể hủy dịch vụ từ số lần đăng nhập, thời gian sử dụng, số phiếu hỗ trợ và lịch sử thanh toán. Logistic regression là baseline dễ phân tích; gradient boosting trên dữ liệu bảng là một ứng viên thường rất mạnh. Với văn bản ngắn, TF-IDF kết hợp mô hình tuyến tính cũng có thể hiệu quả.

**Ưu điểm:** tương đối tiết kiệm dữ liệu và tính toán trong nhiều tác vụ dữ liệu bảng; có nhiều công cụ phân tích lỗi và giải thích mô hình. **Giới hạn:** chất lượng có thể phụ thuộc nhiều vào đặc trưng được thiết kế trước; khó biểu diễn trực tiếp một số cấu trúc phức tạp trong ảnh, âm thanh, ngữ nghĩa dài hoặc quan hệ đồ thị.

Không nên đồng nhất “truyền thống” với “đơn giản” hoặc “luôn giải thích được”. Một tập hợp hàng trăm cây boosting cũng cần các kỹ thuật giải thích và kiểm định riêng.

### 1.3. Học sâu: học biểu diễn cùng với hàm dự đoán

Mạng nơ-ron sâu gồm nhiều tầng biến đổi, có thể học những biểu diễn trung gian từ dữ liệu thô hoặc dữ liệu đã được mã hóa. Thay vì tự xây dựng hàng trăm đặc trưng thủ công cho một bức ảnh, mô hình thị giác có thể học biểu diễn cạnh, kết cấu, bộ phận và đối tượng; mô hình ngôn ngữ có thể học biểu diễn phụ thuộc ngữ cảnh.

Các họ kiến trúc thường gặp:

| Dữ liệu | Ứng viên học sâu | Điều cần kiểm tra |
|---|---|---|
| Ảnh | CNN, Vision Transformer, backbone thị giác huấn luyện trước | Độ phân giải, biến thiên ánh sáng/góc chụp, độ tin cậy của nhãn |
| Âm thanh | CNN trên phổ thời gian–tần số, Transformer âm thanh | Nhiễu, thiết bị thu, ngôn ngữ/giọng nói, độ dài tín hiệu |
| Văn bản | Embedding, Transformer, encoder được tinh chỉnh | Ngữ cảnh, ngôn ngữ, độ dài văn bản, rò rỉ dữ liệu |
| Chuỗi thời gian | 1D CNN, RNN/LSTM, Transformer chuỗi | Cửa sổ lịch sử, mùa vụ, thời điểm dự báo, tính nhân quả |
| Đồ thị | GNN, graph attention, mô hình học biểu diễn nút/cạnh | Định nghĩa cạnh, cấu trúc đồ thị tại thời điểm dự đoán, rò rỉ từ láng giềng |

**Ưu điểm:** có khả năng học biểu diễn có tính phân cấp và chuyển giao tri thức từ mô hình đã huấn luyện trước. **Giới hạn:** cần kiểm soát chất lượng dữ liệu, chi phí huấn luyện/suy luận, kích thước mô hình, cách tối ưu, độ ổn định và nguy cơ quá khớp. Mô hình lớn hơn không bảo đảm chất lượng tốt hơn trên dữ liệu thực tế của tổ chức.

Học sâu đặc biệt có lý do để thử khi tín hiệu quyết định nằm trong cấu trúc khó mô tả bằng một tập đặc trưng nhỏ, chẳng hạn tổn thương trên ảnh, ý định trong câu nói hoặc mối quan hệ giữa các nút trên đồ thị.

## 2. Khung lựa chọn dựa trên bằng chứng

Có thể dùng bảng sau để tạo **giả thuyết ban đầu**. Các ô thể hiện xu hướng, không phải quy luật tuyệt đối.

| Tiêu chí | Luật nghiệp vụ | Học máy truyền thống | Học sâu |
|---|---|---|---|
| Nguồn tri thức | Chính sách, điều kiện do người xác nhận | Mẫu học từ dữ liệu và đặc trưng | Mẫu học từ dữ liệu, thường học cả biểu diễn |
| Dữ liệu phù hợp | Trường có nghĩa rõ, quan hệ xác định | Bảng, dữ liệu có cấu trúc, đặc trưng trích xuất | Ảnh, âm thanh, văn bản, chuỗi phức tạp, đồ thị; cũng có thể áp dụng cho bảng |
| Nhãn huấn luyện | Không cần để thực thi luật | Thường cần đối với học có giám sát | Thường cần cho tinh chỉnh; tiền huấn luyện và tự giám sát có thể giảm nhu cầu nhãn |
| Chi phí xây dựng | Thấp nếu ít luật; tăng theo ngoại lệ | Thường vừa phải, tùy dữ liệu và thuật toán | Có thể cao; mô hình tiền huấn luyện đôi khi làm giảm chi phí khởi đầu |
| Giải thích quyết định | Truy vết nhánh luật trực tiếp | Tùy thuật toán và cách biểu diễn | Thường cần công cụ giải thích và phân tích lỗi riêng |
| Thay đổi theo dữ liệu | Phải cập nhật luật thủ công | Có thể huấn luyện lại có kiểm soát | Có thể tinh chỉnh/huấn luyện lại có kiểm soát |
| Tài nguyên suy luận | Thường ít | Thường ít đến vừa | Tùy kiến trúc, kích thước, kỹ thuật nén và phần cứng |
| Rủi ro điển hình | Bỏ sót ngoại lệ; luật mâu thuẫn | Đặc trưng sai, lệch dữ liệu, quá khớp | Lệch dữ liệu, quá khớp, chi phí, độ khó kiểm soát hành vi |

### Bước 1 — Định nghĩa đúng bài toán và hậu quả của lỗi

Trước khi chọn thuật toán, cần trả lời: dự báo giá trị số, phân lớp, tìm kiếm tương tự, phát hiện bất thường hay tạo nội dung? Hệ thống chỉ gợi ý cho nhân viên hay tự động đưa ra quyết định? Có loại sai sót nào không thể chấp nhận?

Ví dụ, khi phát hiện yêu cầu cần xử lý khẩn:

- **False negative (FN):** yêu cầu thật sự khẩn bị bỏ sót; có thể gây trễ xử lý.
- **False positive (FP):** yêu cầu bình thường bị đẩy sang tuyến khẩn; làm tốn nguồn lực.

Hai sai sót có chi phí khác nhau. Độ chính xác tổng thể (accuracy) cao chưa chắc phản ánh được rủi ro nếu lớp khẩn hiếm gặp. Nên xác định trước các chỉ số như recall của lớp khẩn, precision, PR-AUC, thời gian phản hồi ở phân vị 95 (p95), chi phí trên mỗi dự đoán và tỷ lệ phải chuyển cho người kiểm duyệt.

### Bước 2 — Phân loại phần “phải đúng theo luật” và phần “cần suy luận”

Nếu hành động được định nghĩa bằng văn bản chính sách hoặc công thức, giữ nó dưới dạng luật có phiên bản và kiểm thử. Nếu hệ thống cần nhận ra một mẫu không thể liệt kê đủ bằng điều kiện cố định, xem xét học máy.

Một quy trình có thể có cả hai:

~~~mermaid
flowchart TD
    A["Yêu cầu mới"] --> B{"Vi phạm quy tắc bắt buộc?"}
    B -- "Có" --> C["Thực thi hành động do chính sách quy định"]
    B -- "Không" --> D["Trích xuất đặc trưng / biểu diễn"]
    D --> E["Mô hình dự đoán"]
    E --> F{"Độ tin cậy và rủi ro có chấp nhận được?"}
    F -- "Có" --> G["Đề xuất hoặc tự động xử lý theo phạm vi cho phép"]
    F -- "Không" --> H["Chuyển người phụ trách xem xét"]
~~~

Đường đi này không mặc định biến điểm tin cậy thành xác suất đúng. Muốn dùng ngưỡng xác suất, cần đánh giá độ hiệu chuẩn (calibration) trên dữ liệu phù hợp và kiểm tra hiệu năng tại ngưỡng đã chọn.

### Bước 3 — Kiểm tra dữ liệu thực có

Các câu hỏi quan trọng gồm:

1. Có bao nhiêu trường hợp độc lập và nhãn đáng tin? Nhãn do chuyên gia đánh giá, do khách hàng khai báo hay do một luật cũ sinh ra?
2. Dữ liệu lúc dự đoán có đúng các trường đã dùng khi huấn luyện không? Có thông tin chỉ xuất hiện **sau** sự kiện cần dự báo không?
3. Dữ liệu có thay đổi theo thời gian, địa điểm, thiết bị, nhóm khách hàng hay phiên bản sản phẩm không?
4. Có mô hình tiền huấn luyện phù hợp ngôn ngữ, miền chuyên môn và quyền sử dụng dữ liệu không?
5. Chi phí làm sạch, gán nhãn và cập nhật nhãn là bao nhiêu?

Không có một ngưỡng số mẫu cố định để kết luận “phải dùng học sâu”. Vài trăm ảnh kèm một backbone tiền huấn luyện tốt có thể đủ cho một thử nghiệm chuyển giao, trong khi hàng triệu dòng bảng có thể vẫn thích hợp hơn với gradient boosting. **Độ phù hợp giữa dữ liệu, mô hình và tiêu chí đánh giá** quan trọng hơn nhãn “hiện đại” của thuật toán.

### Bước 4 — Kiểm tra ràng buộc vận hành

Cùng độ chính xác nhưng giải pháp có thể khác nhau về:

- Độ trễ p50/p95/p99, thông lượng, bộ nhớ, điện năng, nhu cầu GPU và khả năng chạy ngoại tuyến.
- Chi phí phát triển, gán nhãn, huấn luyện lại, giám sát, xử lý lỗi và gọi dịch vụ bên ngoài.
- Bảo mật và quyền riêng tư của dữ liệu đầu vào; thời gian lưu trữ; khả năng truy vết phiên bản.
- Khả năng giải thích cho người dùng, người kiểm toán và người vận hành.
- Kế hoạch dự phòng khi mô hình lỗi, không đạt ngưỡng tin cậy hoặc đầu vào nằm ngoài phân phối huấn luyện.

**Tổng chi phí sở hữu** không chỉ là thời gian huấn luyện. Một mô hình nhỏ có thể rẻ hơn nhiều nếu mỗi ngày phải xử lý hàng triệu yêu cầu; ngược lại, một mô hình lớn nhưng ít khi chạy có thể đủ phù hợp nếu nâng chất lượng ở các trường hợp khó.

### Bước 5 — Chạy thí nghiệm theo thứ tự tăng độ phức tạp

Một trình tự hợp lý là:

1. Thiết lập đường cơ sở không học: luôn dự đoán lớp đa số, luật hiện hành hoặc phương pháp thống kê đơn giản.
2. Thử mô hình truyền thống phù hợp loại dữ liệu, chẳng hạn logistic regression, TF-IDF + mô hình tuyến tính, random forest hoặc gradient boosting.
3. Thử học sâu khi có giả thuyết cụ thể về giá trị của biểu diễn học được; ưu tiên mô hình tiền huấn luyện khi phù hợp.
4. Thử phương án kết hợp nếu luật bắt buộc và mô hình dự đoán cùng xuất hiện trong quy trình.
5. So sánh trên cùng tập kiểm thử độc lập, cùng định nghĩa nhãn, cùng yêu cầu vận hành; ghi cả chất lượng và chi phí.

Không tăng độ phức tạp nếu cải thiện chỉ xuất hiện trên tập huấn luyện hoặc không đủ lớn so với sai số đo và chi phí triển khai.

## 3. Gợi ý theo loại dữ liệu

### Dữ liệu bảng và quyết định nghiệp vụ

Các trường như tuổi tài khoản, số giao dịch, thời điểm hoạt động, danh mục sản phẩm thường là điểm mạnh của mô hình tuyến tính, cây và gradient boosting. Nên thử chúng trước khi chuyển sang mạng nơ-ron cho dữ liệu bảng. Nếu có nhiều trường danh mục cực lớn, quan hệ tương tác phức tạp hoặc cần kết hợp văn bản và hình ảnh, embedding và kiến trúc đa đầu vào có thể hữu ích.

Ví dụ: quyết định **khách hàng có đủ điều kiện hưởng ưu đãi theo chính sách** dùng luật; **dự báo xác suất khách hàng ngừng sử dụng** có thể dùng mô hình học máy. Không dùng xác suất ngừng sử dụng để tùy tiện vượt qua điều kiện pháp lý của ưu đãi.

### Ảnh

Nếu chỉ cần kiểm tra kích thước ảnh, định dạng tệp hoặc độ phân giải tối thiểu, luật là đủ. Nếu cần nhận dạng loại lỗi bề mặt sản phẩm, vị trí vật thể hoặc phân đoạn vùng tổn thương, đặc trưng thị giác học được thường hữu ích. Có thể so sánh đặc trưng thủ công + SVM với CNN hoặc Vision Transformer được tiền huấn luyện.

Tập kiểm thử cần bao gồm camera, dây chuyền, điều kiện ánh sáng và thời kỳ khác với lúc huấn luyện nếu đó là các biến thiên sẽ gặp khi triển khai. Nếu cùng một sản phẩm được chụp nhiều lần, phải tránh để ảnh gần trùng xuất hiện ở cả train và test.

### Văn bản

Với mẫu cố định như mã đơn hàng theo định dạng hoặc việc tìm từ khóa có nghĩa chính xác, regex/luật có thể là giải pháp đúng. Với phân loại chủ đề ngắn có nhãn vừa đủ, TF-IDF + logistic regression là baseline quan trọng. Với ý nghĩa phụ thuộc ngữ cảnh, đa ngôn ngữ, tìm kiếm ngữ nghĩa hoặc phân tích văn bản dài, embedding và Transformer có cơ sở để thử.

Ví dụ, câu “không cần xử lý khẩn” chứa từ “khẩn” nhưng mang nghĩa phủ định. Một luật tìm từ đơn giản dễ sai; mô hình học từ ngữ cảnh có thể phân biệt tốt hơn **nếu** dữ liệu huấn luyện phản ánh các cách diễn đạt thực tế.

### Âm thanh

Đo thời lượng tệp, kiểm tra tần số lấy mẫu hoặc cắt đoạn theo ngưỡng biên độ có thể dùng xử lý tín hiệu và luật. Phân loại tiếng máy bất thường, nhận dạng giọng nói hoặc âm thanh môi trường thường cần mô hình học. Nên so sánh các đặc trưng phổ (ví dụ MFCC) + mô hình truyền thống với CNN/Transformer trên phổ hoặc tín hiệu thô. Chia tập theo thiết bị và địa điểm để tránh mô hình chỉ nhớ tiếng nền của một máy ghi.

### Chuỗi thời gian

Với dữ liệu có mùa vụ ổn định, dự báo ngây thơ theo mùa (seasonal naive), mô hình thống kê hoặc cây trên các đặc trưng trễ là baseline bắt buộc. RNN/LSTM, CNN 1D hay Transformer chuỗi có thể hữu ích với chuỗi dài, nhiều biến và tương tác phức tạp.

Phải giữ đúng thứ tự thời gian: đặc trưng tại thời điểm dự báo chỉ dùng thông tin đã xuất hiện trước hoặc tại thời điểm đó. Tránh chuẩn hóa toàn bộ chuỗi trước khi chia tập hoặc tạo cửa sổ có dữ liệu tương lai. Đánh giá theo nhiều cửa sổ dự báo trượt (rolling backtest) nếu cần.

### Đồ thị

Nếu nhiệm vụ là tìm đường ngắn nhất, kiểm tra tính liên thông hoặc tính toán điều kiện trên quan hệ đã biết, thuật toán đồ thị chính xác thường phù hợp. Nếu cần dự đoán rủi ro của nút/cạnh, nên thử đặc trưng bậc nút, láng giềng, chỉ số cấu trúc cùng mô hình truyền thống trước khi đánh giá GNN.

GNN có ý nghĩa khi thông tin từ các nút và cạnh lân cận hỗ trợ dự đoán. Cần kiểm tra việc “nhìn thấy” cạnh tạo ra sau thời điểm dự đoán, chia tập theo thành phần đồ thị hoặc thời gian khi phù hợp, và xem mô hình có chỉ học thuộc danh tính nút hay không.

## 4. Ví dụ xuyên suốt: ưu tiên phiếu hỗ trợ khách hàng

Giả sử một nền tảng có **60.000 phiếu hỗ trợ trong 18 tháng**. Mỗi phiếu có thời điểm tạo, nội dung người dùng nhập, dịch vụ liên quan, phân khúc khách hàng, thời gian còn lại trước hạn SLA và cờ sự cố an ninh. Nhóm chuyên gia gán nhãn **cần chuyển tuyến khẩn** theo tiêu chuẩn đã thống nhất. Đây là bộ dữ kiện **giả định cho mục đích học tập**, không phải kết quả của một hệ thống thực.

Hệ thống phải bảo đảm: phiếu an ninh đã xác nhận hoặc sắp vi phạm SLA luôn được chuyển theo chính sách; các phiếu còn lại cần được đánh giá độ khẩn từ dữ liệu. Đây là lý do hợp lý để kết hợp luật và mô hình.

### 4.1. Đặt các phương án lên cùng bàn cân

- **Phương án A — luật:** chuyển tuyến khi cờ sự cố an ninh bật hoặc còn không quá một giờ trước hạn SLA; có thể bổ sung một vài điều kiện đã được xác minh.
- **Phương án B — truyền thống:** biểu diễn nội dung bằng TF-IDF, kết hợp các trường bảng và dùng logistic regression hoặc gradient boosting để dự báo độ khẩn.
- **Phương án C — học sâu:** dùng encoder văn bản tiếng Việt/đa ngôn ngữ đã tiền huấn luyện, kết hợp embedding văn bản với trường bảng rồi huấn luyện đầu phân loại.
- **Phương án D — kết hợp:** áp dụng điều kiện chuyển tuyến bắt buộc trước; các trường hợp khác được mô hình C chấm điểm, với ngưỡng chuyển người xem xét nếu không đủ tin cậy.

Đối với B và C, không dùng “thời gian giải quyết cuối cùng” hoặc “nhóm đã nhận xử lý” nếu những dữ liệu đó chưa có khi phiếu mới được tạo; đây là lỗi **rò rỉ nhãn/thông tin tương lai** thường làm kết quả đánh giá đẹp giả tạo.

### 4.2. Thiết kế tập dữ liệu và phép đo

Chẳng hạn, dùng 12 tháng đầu để huấn luyện, 3 tháng tiếp theo để chọn siêu tham số/ngưỡng quyết định và 3 tháng cuối làm kiểm thử độc lập. Chỉ báo cáo kết quả cuối sau khi khóa thiết kế thí nghiệm. Nếu một khách hàng hoặc một chuỗi sự cố xuất hiện nhiều lần, cần kiểm tra rò rỉ giữa các phân hoạch và đánh giá bổ sung theo khách hàng/nhóm sự cố.

Với lớp dương là “cần chuyển tuyến khẩn”:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

Giả sử yêu cầu nghiệm thu được xác định trước là **recall ≥ 0,90**, **precision ≥ 0,85** và **độ trễ suy luận p95 ≤ 150 ms** trên hạ tầng mục tiêu. Ngoài ra, cần đo thời gian vận hành, chi phí và số phiếu con người phải kiểm tra.

Bảng bên dưới chỉ là **số liệu minh họa giả định** để luyện cách ra quyết định; không được sử dụng như kết quả benchmark của bất kỳ thuật toán nào.

| Phương án | Precision | Recall | p95 mỗi phiếu | Nhận xét trong ví dụ |
|---|---:|---:|---:|---|
| A — Luật | 0,97 | 0,61 | 1 ms | Dễ kiểm toán nhưng bỏ sót nhiều phiếu khẩn |
| B — TF-IDF + logistic | 0,86 | 0,84 | 14 ms | Baseline mạnh, chưa đạt ngưỡng recall |
| C — Encoder học sâu | 0,89 | 0,91 | 100 ms | Đạt cả ba ngưỡng giả định |
| D — Luật + encoder | 0,87 | 0,94 | 102 ms | Đạt ngưỡng và bảo đảm các điều kiện chuyển tuyến bắt buộc |

Nếu chỉ nhìn accuracy, ta có thể bỏ qua việc A bỏ sót nhiều tình huống khẩn. Ở bộ số liệu giả định này, C và D đều đáp ứng ngưỡng; D phù hợp hơn khi phải bảo đảm điều kiện chính sách và ưu tiên giảm bỏ sót. Tuy nhiên, D có precision thấp hơn C, làm tăng khối lượng phiếu chuyển tuyến sai. Quyết định cuối còn phụ thuộc chi phí trực ca, mức độ nghiêm trọng của FN, quy mô triển khai và kiểm tra thống kê về độ ổn định của chênh lệch.

### 4.3. Minh họa một baseline có thể triển khai lại

Đoạn mã sau mô tả cách huấn luyện **phương án B** từ một tệp dữ liệu đã được gán nhãn; đồng thời đo baseline luật A. Tệp **tickets.csv** cần có các cột: **created_at**, **ticket_text**, **hours_until_sla**, **is_security_incident** (0/1), **product**, **customer_segment**, **label_urgent** (0/1). Tất cả đặc trưng phải có sẵn tại thời điểm tạo dự đoán. Mã này minh họa quy trình đánh giá; cần kiểm tra chất lượng dữ liệu và bổ sung các kiểm thử thực tế trước khi triển khai.

~~~python
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

df = pd.read_csv("tickets.csv", parse_dates=["created_at"])
df = df.sort_values("created_at").reset_index(drop=True)
df["ticket_text"] = df["ticket_text"].fillna("")
for column in ["product", "customer_segment"]:
    df[column] = df[column].fillna("unknown")

# Chia theo thứ tự thời gian: 70% train, 15% validation, 15% test.
n = len(df)
train, val, test = (
    df.iloc[:int(0.70 * n)],
    df.iloc[int(0.70 * n):int(0.85 * n)],
    df.iloc[int(0.85 * n):],
)
features = [
    "ticket_text", "hours_until_sla", "is_security_incident",
    "product", "customer_segment",
]
target = "label_urgent"

numeric = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
])
preprocess = ColumnTransformer([
    ("text", TfidfVectorizer(min_df=3, ngram_range=(1, 2)), "ticket_text"),
    ("numeric", numeric, ["hours_until_sla", "is_security_incident"]),
    ("category", OneHotEncoder(handle_unknown="ignore"),
     ["product", "customer_segment"]),
])

model = Pipeline([
    ("features", preprocess),
    ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced")),
])
model.fit(train[features], train[target])

# Chọn ngưỡng trên validation để đạt mục tiêu recall; không dùng test.
val_probability = model.predict_proba(val[features])[:, 1]
eligible = []
for threshold in np.linspace(0.05, 0.95, 91):
    prediction = (val_probability >= threshold).astype(int)
    recall = recall_score(val[target], prediction, zero_division=0)
    precision = precision_score(val[target], prediction, zero_division=0)
    if recall >= 0.90:
        eligible.append((precision, threshold))

if not eligible:
    raise ValueError("Chưa có ngưỡng đạt mục tiêu recall trên validation")

_, chosen_threshold = max(eligible)  # Tối đa precision dưới ràng buộc recall

def report(name, truth, prediction):
    print(
        name,
        "precision =", round(precision_score(truth, prediction, zero_division=0), 3),
        "recall =", round(recall_score(truth, prediction, zero_division=0), 3),
    )

def business_rules(frame):
    return (
        (frame["is_security_incident"] == 1)
        | (frame["hours_until_sla"] <= 1)
    ).astype(int)

test_probability = model.predict_proba(test[features])[:, 1]
model_prediction = (test_probability >= chosen_threshold).astype(int)
rule_prediction = business_rules(test).to_numpy()
report("Luật", test[target], rule_prediction)
report("Mô hình truyền thống", test[target], model_prediction)
print("PR-AUC mô hình =", average_precision_score(test[target], test_probability))
~~~

Ở đây cách chia 70/15/15 theo số bản ghi chỉ bảo đảm **thứ tự**; nếu cần đúng 12/3/3 tháng của thiết kế ví dụ, hãy chia theo mốc ngày cụ thể. Khi chọn mô hình, phải so sánh các phương án với cùng tập kiểm thử và định nghĩa nhãn. Không nên chuyển ngưỡng đã chọn trên test sang làm “kết quả chính thức”; việc tìm ngưỡng là một phần của huấn luyện/chọn mô hình và thuộc tập validation.

Mô hình học sâu cho phương án C có thể dùng kiến trúc khái niệm:

~~~text
ticket_text ──> encoder văn bản tiền huấn luyện ──> vector văn bản ─┐
                                                                   ├─> MLP nhỏ ─> điểm khẩn
các trường bảng ──> mã hóa danh mục + chuẩn hóa số ──> vector bảng ─┘

Nếu luật bắt buộc kích hoạt: chuyển tuyến ngay.
Nếu không: so sánh điểm mô hình với ngưỡng đã chọn trên validation.
Nếu trường hợp nằm ngoài phạm vi tin cậy: chuyển người phụ trách xem xét.
~~~

Để kết luận C tốt hơn B, cần thật sự huấn luyện và đo cả hai trên dữ liệu, cấu hình phần cứng và ràng buộc giống nhau. Sơ đồ không phải bằng chứng rằng học sâu sẽ thắng.

## 5. Chọn mô hình bằng lợi ích ròng, không chỉ bằng điểm số

Có thể biểu diễn chi phí quyết định một cách đơn giản:

\[
C_{\mathrm{decision}}
= c_{FN}\,FN+c_{FP}\,FP
+ C_{\mathrm{inference}}
+ C_{\mathrm{review}}
+ C_{\mathrm{maintenance}},
\]

trong đó \(c_{FN}\) và \(c_{FP}\) là chi phí nghiệp vụ ước lượng cho mỗi loại lỗi; các thành phần còn lại là chi phí suy luận, kiểm duyệt thủ công và bảo trì trong cùng một khoảng thời gian. Với công việc thực tế, phải ghi rõ giả định, đơn vị tiền tệ, số lượng yêu cầu và thời gian đo.

Ví dụ, nếu mô hình học sâu giảm thêm 30 trường hợp bỏ sót mỗi tháng nhưng đòi hỏi GPU và nhân lực bảo trì đắt hơn, quyết định chỉ hợp lý khi giá trị giảm thiệt hại và yêu cầu chất lượng bù được chi phí. Ngược lại, nếu luật đơn giản đáp ứng hoàn toàn một chính sách ổn định, việc thay bằng mạng nơ-ron có thể làm tăng rủi ro mà không tạo ra lợi ích có thể kiểm chứng.

Không nên rút ra quyết định từ một lần chạy duy nhất. Nếu dữ liệu hoặc quá trình huấn luyện có ngẫu nhiên, đánh giá nhiều hạt giống (seed), theo dõi dao động giữa các lần chạy, xem xét khoảng tin cậy cho chỉ số quan trọng và phân tích lỗi theo nhóm dữ liệu. Chênh lệch 0,2 điểm phần trăm có thể không đáng tin nếu tập kiểm thử nhỏ hoặc phân phối thay đổi mạnh.

## 6. Checklist thực nghiệm và vận hành

### Trước khi huấn luyện

- **Nhãn:** tiêu chí gán nhãn rõ ràng, kiểm tra bất đồng giữa người gán nhãn, không dùng nhãn sinh bởi chính luật cũ làm chân lý tuyệt đối nếu mục tiêu là cải thiện luật.
- **Phân hoạch:** tách train/validation/test theo thời gian, người dùng, thiết bị hoặc nhóm sự cố khi cần để phản ánh việc triển khai; loại bỏ trùng lặp gây rò rỉ.
- **Baseline:** có ít nhất một phương án luật hoặc ngây thơ và một mô hình truyền thống phù hợp trước khi khẳng định ưu thế của học sâu.
- **Thước đo:** xác định trước chỉ số mục tiêu, ngưỡng rủi ro, hiệu năng từng nhóm và giới hạn tài nguyên.

### Khi so sánh

- Ghi phiên bản dữ liệu, cách làm sạch, đặc trưng, kiến trúc, siêu tham số, seed, mã nguồn và phần cứng.
- Chỉ dùng tập validation để chọn kiến trúc, tham số và ngưỡng; giữ tập test độc lập đến lần đánh giá cuối.
- Đo cả chất lượng dự đoán lẫn độ trễ thực tế theo kích thước lô, mức tải, bộ nhớ và chi phí.
- Phân tích lỗi điển hình và những phân nhóm bị bỏ sót; xem xét tác động của sai số đến người dùng.

### Sau khi triển khai

- Theo dõi sai lệch phân phối dữ liệu (data drift), thay đổi quan hệ giữa dữ liệu và nhãn (concept drift), tỷ lệ lỗi và các chỉ số nghiệp vụ.
- Giám sát độ trễ, tỷ lệ fallback/chuyển người xử lý, chi phí và hiệu năng theo phân nhóm được phép đánh giá.
- Có cách quay lại mô hình/bộ luật trước, lưu phiên bản và đánh giá lại trước khi thay đổi chính sách hoặc tái huấn luyện.
- Xác định rõ trường hợp mô hình chỉ **hỗ trợ quyết định** và trường hợp đủ điều kiện **tự động quyết định**; áp dụng kiểm duyệt của con người với các tình huống có hậu quả lớn.

## 7. Ba tình huống thực hành lựa chọn

**Tình huống A — Áp dụng phí dịch vụ.** Phí phụ thuộc vào bảng giá, loại hợp đồng và một danh sách ngoại lệ đã được phê duyệt. Đầu vào đều là trường có cấu trúc, quy định cần đúng chính xác và thay đổi theo phiên bản chính sách. Phương án khởi đầu là **luật nghiệp vụ có kiểm thử**, không cần đào tạo mô hình dự đoán phí.

**Tình huống B — Dự báo nhu cầu sản phẩm.** Có ba năm dữ liệu bán hàng theo ngày, giá bán, khuyến mại, ngày lễ và danh mục hàng. Phương án khởi đầu gồm seasonal naive, mô hình thống kê và gradient boosting với đặc trưng trễ. Chỉ thử mạng chuỗi thời gian khi kiểm thử cuốn chiếu cho thấy mô hình học được tương tác mà baseline bỏ sót, và cải thiện đủ để bù chi phí.

**Tình huống C — Phát hiện lỗi từ ảnh dây chuyền.** Có nhiều ảnh đã được chuyên gia phân loại lỗi, ánh sáng và góc chụp biến thiên theo ca làm. Nên thiết lập baseline đặc trưng ảnh + bộ phân loại truyền thống, sau đó thử CNN/ViT tiền huấn luyện. Phải chia tập để kiểm tra khả năng tổng quát sang ca, lô sản xuất hoặc camera mới; quy định “ảnh quá mờ phải chụp lại” vẫn nên là luật riêng.

Một mẫu trình bày đề xuất kỹ thuật có thể gồm: **mục tiêu và tổn thất sai sót → dữ liệu sẵn có → các baseline → thước đo và cách chia tập → kết quả so sánh → chi phí và rủi ro → lựa chọn và kế hoạch giám sát**. Nếu chưa có phép đo, cần ghi rõ đó là giả thuyết cần kiểm nghiệm.

## Kết luận

Luật nghiệp vụ thích hợp khi điều kiện quyết định đã được xác định và phải được thực thi nhất quán. Mô hình học máy truyền thống thường là điểm xuất phát tốt khi dữ liệu có cấu trúc hoặc có thể mô tả bằng đặc trưng hữu ích. Học sâu đáng thử khi giá trị nằm ở việc học biểu diễn từ ảnh, âm thanh, ngôn ngữ, chuỗi hoặc quan hệ đồ thị, đặc biệt khi có thể tận dụng mô hình tiền huấn luyện.

Không có một công nghệ luôn thắng. Việc chọn giải pháp là một **quyết định kỹ thuật dựa trên mục tiêu, thí nghiệm có kiểm soát và giới hạn vận hành**. Trong nhiều hệ thống thực tế, kiến trúc đáng tin cậy nhất là sự kết hợp có chủ đích: luật bảo vệ ràng buộc bắt buộc, mô hình dự đoán phần chưa biết rõ và con người xử lý trường hợp rủi ro cao.
