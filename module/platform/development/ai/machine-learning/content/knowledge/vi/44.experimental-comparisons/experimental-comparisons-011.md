# Thực hiện ablation và kiểm tra yếu tố gây nhiễu trong kết luận

## Mục tiêu

Sau bài học này, người học có thể:

- Thiết kế thí nghiệm ablation để xác định thành phần nào thực sự đóng góp vào chất lượng của một pipeline học máy.
- Phân biệt ablation với feature importance, permutation importance và việc chỉ tắt một thành phần ở thời điểm suy luận.
- Giữ các điều kiện so sánh nhất quán để chênh lệch kết quả có thể được quy cho thay đổi đang nghiên cứu.
- Nhận diện các yếu tố gây nhiễu thường gặp như cách chia dữ liệu, rò rỉ dữ liệu, siêu tham số, ngân sách tính toán, mất cân bằng lớp và lựa chọn metric.
- Đọc chênh lệch theo cặp, độ biến thiên giữa các lần chạy và tương tác giữa các thành phần.
- Viết kết luận có giới hạn, nêu rõ bằng chứng, giả định và những điều thí nghiệm chưa chứng minh.

## 1. Vì sao cần ablation và kiểm tra yếu tố gây nhiễu?

Một pipeline học máy thường gồm nhiều thành phần: dữ liệu đầu vào, bước tiền xử lý, cách xây dựng đặc trưng, thuật toán, siêu tham số và quy tắc ra quyết định. Khi một phiên bản mới có metric tốt hơn, ta cần biết phần nào đã tạo ra cải thiện.

Ví dụ, một mô hình dự đoán khách hàng có rời bỏ dịch vụ hay không được nâng cấp cùng lúc bằng ba thay đổi:

- Bổ sung đặc trưng tổng hợp số lần sử dụng dịch vụ trong 7 ngày gần nhất.
- Thêm bước chuẩn hóa các biến số.
- Tăng số lượng cây trong mô hình tổ hợp.

Nếu ROC-AUC tăng, chưa thể kết luận đặc trưng 7 ngày là nguyên nhân. Cải thiện có thể đến từ chuẩn hóa, siêu tham số mới, một lần chia dữ liệu thuận lợi hoặc sự kết hợp của nhiều thay đổi. Nếu các phiên bản còn được đánh giá trên những giai đoạn dữ liệu khác nhau, phép so sánh càng khó diễn giải.

**Ablation study** là cách kiểm tra có hệ thống bằng cách loại bỏ hoặc thay đổi từng thành phần trong một cấu hình đã xác định, rồi đo ảnh hưởng đến kết quả. Mục tiêu là hiểu đóng góp của từng thành phần và sự phụ thuộc giữa chúng.

**Kiểm tra yếu tố gây nhiễu** là kiểm tra xem một yếu tố khác ngoài thay đổi đang nghiên cứu có thể giải thích chênh lệch kết quả hay không. Trong thực nghiệm học máy, yếu tố gây nhiễu có thể là khác biệt về dữ liệu, fold, thời gian, cách tiền xử lý, ngân sách tìm kiếm, seed hoặc quy tắc đánh giá.

Hai việc này bổ trợ nhau: ablation tạo ra các phép so sánh có mục đích; kiểm tra yếu tố gây nhiễu giúp xác định phép so sánh đó có đủ công bằng để rút ra kết luận hay không.

## 2. Ablation study là gì?

Giả sử mô hình đầy đủ có các thành phần \(A, B, C\). Ta đánh giá mô hình đầy đủ, sau đó lần lượt tạo các phiên bản bỏ một thành phần:

| Cấu hình | Thành phần được sử dụng | Câu hỏi |
|---|---|---|
| Full | A + B + C | Hiệu năng của pipeline đầy đủ là bao nhiêu? |
| -A | B + C | Nếu bỏ A, hiệu năng thay đổi thế nào? |
| -B | A + C | Nếu bỏ B, hiệu năng thay đổi thế nào? |
| -C | A + B | Nếu bỏ C, hiệu năng thay đổi thế nào? |

Nếu metric càng cao càng tốt, đóng góp quan sát được của A có thể biểu diễn bằng:

\[
\Delta_A = M(A+B+C)-M(B+C)
\]

Trong đó \(M\) là metric được đo trên cùng quy trình đánh giá. Nếu metric là lỗi và càng thấp càng tốt, cần đổi chiều diễn giải hoặc định nghĩa chênh lệch sao cho dấu dương luôn biểu thị cải thiện.

Ví dụ, nếu ROC-AUC của cấu hình đầy đủ là 0,84 và cấu hình bỏ A là 0,81, chênh lệch là 0,03. Kết quả cho thấy A có đóng góp tích cực trong cấu hình và điều kiện đánh giá đó. Nó chưa chứng minh A luôn hữu ích với mọi mô hình, tập dữ liệu hoặc quần thể triển khai.

### 2.1. Ablation theo thành phần

Có thể ablate từng phần của pipeline:

- Một bước tiền xử lý, như chuẩn hóa hoặc xử lý ngoại lệ.
- Một nhóm đặc trưng, như đặc trưng hành vi, đặc trưng thời gian hoặc đặc trưng tương tác.
- Một nhánh kiến trúc hoặc một mô hình thành viên trong ensemble.
- Một kỹ thuật regularization hoặc một thành phần của hàm mất mát.
- Một bước hậu xử lý, như hiệu chỉnh xác suất hoặc điều chỉnh ngưỡng.

Phải mô tả chính xác thành phần bị loại bỏ và cách thay thế nó. Ví dụ, bỏ bước chuẩn hóa có nghĩa là giữ nguyên các giá trị số ban đầu; không nên âm thầm thay bằng một phép biến đổi khác.

### 2.2. Ablation theo nhóm đặc trưng

Khi nhiều cột cùng mô tả một khái niệm, nên loại bỏ cả nhóm thay vì chỉ một cột. Chẳng hạn, nhóm “hoạt động 7 ngày” có thể gồm số phiên, số phút sử dụng và số ngày hoạt động. Nếu bỏ từng cột riêng lẻ, các cột còn lại có thể giữ gần như toàn bộ thông tin của nhóm và làm ta đánh giá thấp vai trò của nhóm đặc trưng.

Nhóm đặc trưng phải được xác định trước khi xem kết quả hoặc có lý do nghiệp vụ rõ ràng. Nếu liên tục thay đổi cách gom nhóm cho đến khi tìm được kết quả mong muốn, nguy cơ chọn lọc kết quả tăng lên.

### 2.3. Ablation một thành phần và ablation tích lũy

Hai cách làm thường gặp:

- **Leave-one-component-out:** từ cấu hình đầy đủ, mỗi lần bỏ đúng một thành phần. Cách này đo mức đóng góp có điều kiện của thành phần đó khi các thành phần còn lại vẫn hiện diện.
- **Cumulative ablation:** bắt đầu từ một cấu hình đơn giản rồi lần lượt thêm thành phần. Cách này cho thấy hiệu quả tăng thêm theo một thứ tự cụ thể.

Thứ tự thêm thành phần có thể ảnh hưởng kết quả cumulative ablation. Vì vậy, không nên so sánh kết quả của hai thứ tự khác nhau như thể chúng đo cùng một đại lượng.

## 3. Phân biệt ablation với các phương pháp giải thích khác

| Phương pháp | Thao tác chính | Câu hỏi trả lời | Giới hạn |
|---|---|---|---|
| Ablation study | Loại bỏ thành phần rồi huấn luyện và đánh giá lại pipeline | Thành phần có đóng góp cho hiệu năng của quy trình huấn luyện này không? | Tốn tài nguyên; kết quả phụ thuộc thiết kế thí nghiệm. |
| Permutation importance | Xáo trộn giá trị một đặc trưng trên dữ liệu đánh giá | Mô hình hiện tại phụ thuộc vào thông tin của đặc trưng đến mức nào? | Có thể tạo tổ hợp dữ liệu phi thực tế, đặc biệt với đặc trưng tương quan. |
| Feature importance nội tại | Đọc chỉ số có sẵn trong mô hình, như độ giảm impurity của cây | Mô hình biểu diễn mức quan trọng theo cơ chế nội tại ra sao? | Có thiên lệch riêng theo thuật toán và cách đo. |
| SHAP | Phân bổ đầu ra dự đoán cho các đặc trưng theo một quy ước tham chiếu | Những đặc trưng nào đóng góp vào dự đoán cụ thể hoặc tập dự đoán? | Giải thích hành vi mô hình, không chứng minh quan hệ nhân quả. |
| Tắt đặc trưng khi suy luận | Che hoặc đặt một giá trị thay thế cho đặc trưng mà không huấn luyện lại | Dự đoán hiện tại đổi thế nào khi đầu vào bị thay đổi? | Có thể tạo dữ liệu ngoài phân phối; không đo được tác động của huấn luyện lại khi thiếu đặc trưng. |

Đối với câu hỏi “nếu không có thành phần này thì pipeline được huấn luyện sẽ hoạt động thế nào?”, ablation thường phù hợp hơn việc chỉ che đặc trưng ở thời điểm dự đoán. Khi loại bỏ một nhóm đặc trưng, mô hình cần được huấn luyện lại từ đầu trên cùng các fold để học cách hoạt động trong điều kiện mới.

## 4. Thiết kế một thí nghiệm ablation có thể diễn giải

### Bước 1: Nêu giả thuyết và phạm vi

Viết giả thuyết trước khi chạy, chẳng hạn:

> Nhóm đặc trưng hoạt động trong 7 ngày gần nhất cải thiện khả năng xếp hạng khách hàng có nguy cơ rời bỏ, đo bằng PR-AUC trên các fold phân tầng giống nhau.

Giả thuyết nên xác định:

- Thành phần hoặc nhóm thành phần được kiểm tra.
- Cấu hình tham chiếu và cấu hình ablation.
- Metric chính và chiều cải thiện.
- Đối tượng hoặc giai đoạn dữ liệu mà kết luận áp dụng.
- Những yếu tố cần giữ cố định.

### Bước 2: Xác định baseline và cấu hình đầy đủ

Baseline là mốc tham chiếu đơn giản và có quy trình đánh giá đáng tin cậy. Cấu hình đầy đủ là phiên bản có tất cả thành phần đang muốn kiểm tra. Lưu cấu hình, danh sách đặc trưng, phiên bản dữ liệu và mã thí nghiệm để có thể tái lập.

### Bước 3: Xác định đơn vị ablation

Chọn một thành phần hoặc một nhóm có ý nghĩa. Nếu các đặc trưng có quan hệ chặt chẽ, xác định trước cách nhóm. Nếu loại bỏ một bước tiền xử lý, cần xác định rõ phép biến đổi thay thế và ảnh hưởng của nó đến các bước sau.

### Bước 4: Giữ điều kiện đánh giá giống nhau

Các cấu hình cần dùng:

- Cùng tập quan sát và cùng fold.
- Cùng định nghĩa nhãn, thời điểm dự đoán và quy tắc lọc dữ liệu.
- Cùng thuật toán và ngân sách siêu tham số nếu mục tiêu là đo tác động riêng của thành phần.
- Cùng metric và ngưỡng đánh giá.
- Cùng chính sách seed hoặc cùng tập seed được xác định trước.

Nếu mục tiêu là so sánh hai pipeline đã được tối ưu độc lập, có thể cho phép tìm siêu tham số riêng, nhưng khi đó kết luận phải nói rõ đang so sánh hai quy trình tối ưu hoàn chỉnh, không chỉ riêng thành phần ablation.

### Bước 5: Huấn luyện lại từng biến thể

Với mỗi fold, fit pipeline đầy đủ và từng pipeline ablation trên phần train của fold đó. Mọi bước học từ dữ liệu, như điền giá trị thiếu, chuẩn hóa, mã hóa, chọn đặc trưng và giảm chiều, phải được fit lại chỉ trên fold train.

Không được dùng một bộ tiền xử lý đã fit trên toàn bộ dữ liệu cho tất cả fold. Cách làm đó đưa thông tin từ validation vào quy trình huấn luyện và có thể làm kết quả lạc quan.

### Bước 6: Tính chênh lệch theo cặp

Với mỗi fold \(k\), tính chênh lệch giữa cấu hình đầy đủ và cấu hình ablation trên chính fold đó:

\[
\Delta_k=M_{full,k}-M_{ablated,k}
\]

Sau đó báo cáo trung bình, độ phân tán và từng chênh lệch. Việc ghép theo cùng fold giúp giảm ảnh hưởng của độ khó khác nhau giữa các fold.

### Bước 7: Phân tích ngoài metric chính

Kiểm tra metric bảo vệ, confusion matrix, kết quả theo phân khúc, độ trễ, chi phí tính đặc trưng và độ ổn định. Một thành phần có thể cải thiện PR-AUC nhưng làm recall của một nhóm quan trọng giảm hoặc tăng đáng kể thời gian dự đoán.

### Bước 8: Viết kết luận trong đúng phạm vi

Nêu rõ thành phần được kiểm tra, cách ablate, dữ liệu, metric, độ bất định và điều kiện áp dụng. Tránh khẳng định thành phần là nguyên nhân phổ quát nếu thí nghiệm chỉ được thực hiện trên một bộ dữ liệu hoặc một thuật toán.

## 5. Nhận diện các yếu tố gây nhiễu

Trong một phép so sánh, yếu tố gây nhiễu là yếu tố thay đổi đồng thời với cấu hình thí nghiệm và có thể tác động đến kết quả. Nếu không kiểm soát, ta có thể quy nhầm cải thiện cho thành phần đang nghiên cứu.

### 5.1. Cách chia dữ liệu khác nhau

Nếu cấu hình A được đánh giá trên một tập validation dễ hơn cấu hình B, chênh lệch metric không còn phản ánh riêng tác động của thay đổi. Dùng cùng fold hoặc cùng tập đánh giá cho tất cả cấu hình.

Chọn cách chia phù hợp với dữ liệu:

- `StratifiedKFold` khi cần giữ tỷ lệ lớp trong phân loại.
- `GroupKFold` khi các hàng thuộc cùng khách hàng, bệnh nhân, thiết bị hoặc đơn vị và cần tránh rò rỉ giữa nhóm.
- Chia theo thời gian hoặc `TimeSeriesSplit` khi mục tiêu là dự đoán tương lai.
- `KFold` khi quan sát độc lập và không có ràng buộc nhóm hay thời gian.

Không dùng chia ngẫu nhiên nếu cấu trúc dữ liệu yêu cầu chia theo nhóm hoặc theo thời gian.

### 5.2. Rò rỉ dữ liệu

Rò rỉ dữ liệu xảy ra khi thông tin mà mô hình không thể có tại thời điểm dự đoán đi vào huấn luyện hoặc đánh giá. Ví dụ:

- Dùng số lần liên hệ hỗ trợ phát sinh sau ngày dự đoán để dự đoán rời bỏ tại ngày đó.
- Fit bộ điền thiếu hoặc chuẩn hóa trên cả train và validation trước cross-validation.
- Chọn đặc trưng bằng toàn bộ nhãn rồi mới chia fold.
- Để các bản ghi của cùng một khách hàng xuất hiện ở cả train và validation khi mục tiêu là tổng quát hóa sang khách hàng mới.
- Dùng thông tin được tạo ra sau khi nhãn đã xảy ra.

Rò rỉ có thể làm một thành phần trông rất có giá trị. Trong ablation, nếu chỉ cấu hình đầy đủ chứa đặc trưng bị rò rỉ, hiệu năng tăng không phải bằng chứng cho giá trị dự đoán hợp lệ của đặc trưng đó.

### 5.3. Khác biệt về siêu tham số và ngân sách tìm kiếm

Nếu cấu hình đầy đủ được thử hàng trăm bộ siêu tham số còn cấu hình ablation chỉ được thử một vài bộ, so sánh bị nhiễu bởi ngân sách tối ưu. Có hai câu hỏi khác nhau:

- **Đóng góp khi giữ nguyên mô hình:** cố định siêu tham số để đo tác động của thành phần.
- **Giá trị của quy trình hoàn chỉnh:** cho từng cấu hình ngân sách tìm kiếm tương đương rồi so sánh kết quả tốt nhất theo cùng quy trình validation.

Không trộn hai câu hỏi trong một kết luận.

### 5.4. Ngẫu nhiên của thuật toán và seed

Một số thuật toán phụ thuộc khởi tạo, lấy mẫu bootstrap, thứ tự mini-batch hoặc quá trình tối ưu. Nếu mỗi cấu hình dùng một seed khác nhau, chênh lệch có thể do ngẫu nhiên. Có thể dùng cùng danh sách seed cho từng cấu hình và báo cáo phân bố chênh lệch qua các lần chạy.

Cùng seed không đảm bảo mọi phép ngẫu nhiên tương ứng hoàn toàn nếu hai pipeline có cấu trúc khác nhau, nhưng nó giúp giảm một phần biến động có thể kiểm soát. Không chọn seed tốt nhất sau khi xem kết quả.

### 5.5. Khác biệt về dữ liệu và thời điểm thu thập

Hai cấu hình có thể được chạy trên các phiên bản dữ liệu khác nhau, thời gian khác nhau hoặc sau một thay đổi trong chính sách ghi nhận. Khi đó, phân phối đầu vào và nhãn có thể đã thay đổi. Hãy đóng băng snapshot dữ liệu cho thí nghiệm offline và ghi lại khoảng thời gian, quy tắc lọc, tỷ lệ lớp và số lượng mẫu.

Với đánh giá theo thời gian, mọi cấu hình phải dùng cùng các mốc train/validation. Nếu dữ liệu mới có thay đổi phân phối, cần báo cáo riêng hiệu năng theo giai đoạn thay vì gộp thành một con số.

### 5.6. Mất cân bằng lớp và thay đổi ngưỡng

Accuracy có thể tăng chỉ vì tỷ lệ lớp đa số tăng. Precision và recall có thể thay đổi do ngưỡng quyết định khác nhau. Khi so sánh ablation:

- Báo cáo tỷ lệ lớp và số lượng mẫu của từng fold.
- Dùng metric phù hợp với mục tiêu, chẳng hạn PR-AUC khi lớp dương hiếm.
- Giữ ngưỡng cố định nếu đang đo tác động của thành phần, hoặc chọn ngưỡng bằng cùng quy trình validation cho từng cấu hình nếu đang so sánh quy trình hoàn chỉnh.
- Không chọn ngưỡng trên tập test cuối.

### 5.7. Thay đổi cách tiền xử lý

Loại bỏ một nhóm đặc trưng có thể làm thay đổi cấu trúc đầu vào của bộ tiền xử lý. Ví dụ, nếu bỏ cột cuối cùng của một nhóm, danh sách cột trong `ColumnTransformer` phải được cập nhật. Nếu pipeline vẫn giữ cột đó rồi điền giá trị giả, phép ablation không còn tương ứng với việc loại bỏ thông tin như dự định.

Ghi lại số cột trước và sau biến đổi, cách xử lý giá trị thiếu, danh mục mới và mọi bước tạo đặc trưng. Đảm bảo biến thể chỉ khác ở thành phần được chỉ định.

### 5.8. Chọn lọc kết quả và thử quá nhiều giả thuyết

Nếu thử rất nhiều nhóm đặc trưng, nhiều metric và nhiều seed rồi chỉ báo cáo cấu hình tốt nhất, kết quả có thể tốt do may mắn. Đây là vấn đề multiple comparisons và selection bias.

Để giảm rủi ro:

- Đăng ký trước câu hỏi và metric chính khi có thể.
- Lưu toàn bộ lần chạy, kể cả kết quả không cải thiện.
- Hạn chế số giả thuyết hoặc dùng một tập xác nhận độc lập.
- Dùng nested cross-validation khi cần ước lượng hiệu năng sau quá trình chọn mô hình.
- Chỉ dùng tập test cuối để xác nhận một cấu hình đã chốt.

### 5.9. Khác biệt về tài nguyên và thời gian chạy

Một cấu hình có thể được huấn luyện lâu hơn hoặc dùng phần cứng khác, dẫn đến lợi thế không công bằng. Ghi lại thời gian fit, thời gian dự đoán, số vòng lặp, bộ nhớ, phần cứng và ngân sách tìm kiếm. Nếu giới hạn tài nguyên là một phần của mục tiêu, hãy coi đó là metric hoặc ràng buộc được định nghĩa trước.

## 6. Tương tác giữa các thành phần

Đóng góp của một thành phần không nhất thiết độc lập với các thành phần khác. Ví dụ, chuẩn hóa có thể ít tác dụng khi dùng cây quyết định nhưng có tác dụng rõ với Logistic Regression hoặc SVM. Một đặc trưng tương tác có thể chỉ hữu ích khi các biến đầu vào đã được xử lý ngoại lệ.

### 6.1. Vì sao leave-one-out chưa đủ?

Giả sử hai thành phần A và B bổ trợ nhau. Khi bỏ A khỏi cấu hình đầy đủ vẫn còn B, hiệu năng có thể giảm ít. Khi bỏ B vẫn còn A, hiệu năng cũng có thể giảm ít. Nhưng khi bỏ cả A và B, hiệu năng có thể giảm mạnh. Nếu chỉ đọc từng phép ablation riêng, ta sẽ bỏ lỡ tương tác.

### 6.2. Thiết kế factorial 2 × 2

Đánh giá bốn cấu hình:

| A | B | Cấu hình |
|---|---|---|
| 0 | 0 | Không có A, không có B |
| 1 | 0 | Có A, không có B |
| 0 | 1 | Không có A, có B |
| 1 | 1 | Có A và B |

Gọi metric tương ứng là \(M_{00}, M_{10}, M_{01}, M_{11}\). Tương tác có thể được xem xét qua sai khác của sai khác:

\[
I_{AB}=(M_{11}-M_{01})-(M_{10}-M_{00})
\]

Nếu \(I_{AB}\) khác 0 đáng kể trong bối cảnh đo lường, tác động của A thay đổi tùy việc B có mặt hay không. Công thức này minh họa trên thang metric đã chọn; với metric phi tuyến hoặc metric lỗi, cần giải thích chiều và ý nghĩa cẩn thận.

Factorial design có thể mở rộng cho nhiều thành phần nhưng số cấu hình tăng nhanh. Khi nguồn lực hạn chế, ưu tiên các tương tác có cơ sở nghiệp vụ hoặc kỹ thuật rõ ràng, thay vì thử mọi tổ hợp một cách tùy tiện.

## 7. Ví dụ thực hành với scikit-learn

Ví dụ sau minh họa ablation một nhóm đặc trưng trong bài toán phân loại nhị phân. Giả sử `X_train` là DataFrame và `y_train` là nhãn 0/1. Ta có ba nhóm cột:

- `numeric_features`: đặc trưng số cơ bản.
- `categorical_features`: đặc trưng phân loại.
- `recent_activity_features`: nhóm đặc trưng hoạt động gần đây cần kiểm tra.

Mỗi cấu hình dùng cùng Logistic Regression, cùng chiến lược cross-validation và cùng fold. Khi ablate nhóm hoạt động gần đây, pipeline được huấn luyện lại mà không có các cột đó.

```python
import numpy as np

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Thay các tên cột minh họa bằng cột thực tế trong X_train.
numeric_features = ["age", "account_tenure_days"]
categorical_features = ["plan_type", "region"]
recent_activity_features = ["sessions_last_7d", "minutes_last_7d"]

def build_pipeline(include_recent_activity=True):
    numeric_columns = list(numeric_features)
    if include_recent_activity:
        numeric_columns += recent_activity_features

    numeric_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])

    categorical_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])

    preprocessing = ColumnTransformer([
        ("numeric", numeric_pipeline, numeric_columns),
        ("categorical", categorical_pipeline, categorical_features),
    ])

    return Pipeline([
        ("preprocess", preprocessing),
        ("classifier", LogisticRegression(max_iter=2000)),
    ])

configurations = {
    "full": build_pipeline(include_recent_activity=True),
    "without_recent_activity": build_pipeline(include_recent_activity=False),
}

# Cùng fold cho tất cả cấu hình.
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
folds = list(cv.split(X_train, y_train))

scoring = {
    "pr_auc": "average_precision",
    "roc_auc": "roc_auc",
    "recall": "recall",
    "precision": "precision",
}

results = {}
for name, pipeline in configurations.items():
    results[name] = cross_validate(
        pipeline,
        X_train,
        y_train,
        cv=folds,
        scoring=scoring,
        n_jobs=-1,
        return_train_score=False,
    )

full_scores = results["full"]["test_pr_auc"]
ablated_scores = results["without_recent_activity"]["test_pr_auc"]
paired_delta = full_scores - ablated_scores

print("PR-AUC từng fold, full:", full_scores)
print("PR-AUC từng fold, ablated:", ablated_scores)
print("Chênh lệch theo fold:", paired_delta)
print("Chênh lệch trung bình:", paired_delta.mean())
print("Độ lệch chuẩn của chênh lệch:", paired_delta.std(ddof=1))
```

Trong ví dụ, chênh lệch dương nghĩa là cấu hình đầy đủ có PR-AUC cao hơn cấu hình bỏ nhóm hoạt động gần đây. Cần xem từng fold, không chỉ trung bình. Nếu kết quả chỉ tốt hơn ở một fold hoặc độ biến thiên lớn, bằng chứng về đóng góp ổn định còn yếu.

Đoạn mã giả định các cột ví dụ tồn tại, nhãn dương là 1 và bài toán có đúng hai lớp. Với dữ liệu theo nhóm hoặc thời gian, thay `StratifiedKFold` bằng chiến lược chia phù hợp. Với nhiều lớp, chọn scorer tương ứng. Nếu mô hình dùng siêu tham số đã được tinh chỉnh, hãy quyết định trước liệu thí nghiệm đang giữ cố định siêu tham số hay tối ưu riêng cho từng cấu hình; không trộn hai mục tiêu.

Ví dụ này mới đo một nhóm đặc trưng. Trong thực tế, nên chạy thêm các metric bảo vệ, phân tích theo phân khúc, thời gian dự đoán và chi phí tính đặc trưng. Không dùng tập test cuối để chọn nhóm đặc trưng cần giữ.

## 8. Phân tích kết quả và độ bất định

### 8.1. Báo cáo từng fold và chênh lệch theo cặp

Giả sử PR-AUC của cấu hình đầy đủ và ablation được đo trên năm fold giống nhau. Báo cáo bảng sau:

| Fold | Full | Ablation | Full − Ablation |
|---:|---:|---:|---:|
| 1 | 0,72 | 0,70 | +0,02 |
| 2 | 0,75 | 0,74 | +0,01 |
| 3 | 0,69 | 0,68 | +0,01 |
| 4 | 0,73 | 0,70 | +0,03 |
| 5 | 0,71 | 0,70 | +0,01 |

Các con số trên chỉ là dữ liệu minh họa. Chúng cho thấy cấu hình đầy đủ tốt hơn ở cả năm fold trong ví dụ giả định. Khi làm thực tế, vẫn cần xem độ phân tán, kích thước mẫu và cấu trúc phụ thuộc giữa fold.

### 8.2. Không coi các fold là mẫu độc lập hoàn toàn

Trong K-fold cross-validation, các tập train chồng lấn. Vì vậy, năm chênh lệch không phải năm phép đo độc lập hoàn toàn. Không nên áp dụng máy móc kiểm định t độc lập hoặc diễn giải trung bình ± độ lệch chuẩn của fold như khoảng tin cậy chính xác.

Có thể tăng độ tin cậy bằng cách:

- Lặp lại cross-validation với các seed đã xác định trước.
- Báo cáo phân bố chênh lệch theo fold và lần lặp.
- Dùng một tập đánh giá độc lập khi có đủ dữ liệu.
- Bootstrap theo đơn vị lấy mẫu đúng với cấu trúc dữ liệu, ví dụ theo khách hàng thay vì theo từng giao dịch nếu nhiều giao dịch thuộc cùng khách hàng.
- Dùng nested cross-validation khi việc chọn cấu hình là một phần đáng kể của quy trình.

### 8.3. Ý nghĩa thống kê và ý nghĩa thực tế

Một mức cải thiện nhỏ có thể có ý nghĩa thống kê khi dữ liệu rất lớn nhưng không đủ giá trị để triển khai. Ngược lại, một cải thiện có ý nghĩa nghiệp vụ có thể khó đạt ngưỡng thống kê khi mẫu nhỏ. Hãy xác định trước mức cải thiện tối thiểu có giá trị, chi phí sai lầm và chi phí triển khai.

Ví dụ, tăng PR-AUC 0,005 có thể đáng giá nếu giúp phát hiện thêm nhiều trường hợp rủi ro với cùng ngân sách xử lý. Nhưng nếu đặc trưng mới cần dữ liệu đắt tiền, tạo độ trễ cao hoặc không có sẵn khi dự đoán, lợi ích đó có thể không đủ bù chi phí.

### 8.4. Phân tích theo phân khúc và loại lỗi

Kiểm tra xem cải thiện có xuất hiện đồng đều hay chỉ tập trung ở một nhóm. Với phân loại, xem false positive và false negative; với hồi quy, xem phân phối phần dư và sai số lớn. Một thành phần có thể cải thiện metric chung nhưng làm giảm chất lượng ở nhóm nhỏ quan trọng.

Nếu có khác biệt theo phân khúc, kiểm tra kích thước mẫu, tỷ lệ nhãn, chất lượng dữ liệu và khả năng đặc trưng có ý nghĩa khác nhau giữa các nhóm. Không kết luận nhóm nào tốt hoặc xấu chỉ từ một ước lượng có ít quan sát.

## 9. Ví dụ về kết luận sai do yếu tố gây nhiễu

### Tình huống A: đặc trưng mới và dữ liệu mới

Nhóm phát triển thêm đặc trưng “số lần sử dụng trong 7 ngày” và báo cáo ROC-AUC tăng từ 0,81 lên 0,86. Tuy nhiên, cấu hình cũ được đánh giá trên dữ liệu quý trước, còn cấu hình mới trên dữ liệu quý gần đây. Trong quý gần đây, quy trình ghi nhận hoạt động đã thay đổi và tỷ lệ khách hàng rời bỏ cũng giảm.

Không thể quy toàn bộ mức tăng 0,05 cho đặc trưng mới. Cần chạy lại hai cấu hình trên cùng snapshot dữ liệu và cùng các fold theo thời gian. Nếu đặc trưng chỉ có ở quý gần đây, cần xác minh cách tạo đặc trưng có thể áp dụng cho giai đoạn cũ và môi trường triển khai hay không.

### Tình huống B: pipeline đầy đủ được tinh chỉnh nhiều hơn

Phiên bản đầy đủ được tìm kiếm 200 tổ hợp siêu tham số; phiên bản ablation chỉ dùng tham số mặc định. Phiên bản đầy đủ có kết quả tốt hơn. Kết quả đó phản ánh cả thành phần được thêm lẫn lợi thế từ ngân sách tìm kiếm lớn hơn.

Nếu câu hỏi là tác động riêng của thành phần, giữ cùng siêu tham số. Nếu câu hỏi là giá trị của hai quy trình hoàn chỉnh, cấp ngân sách tìm kiếm tương đương và đánh giá bằng quy trình độc lập với quá trình lựa chọn.

### Tình huống C: đặc trưng tương lai bị rò rỉ

Một đặc trưng tổng hợp được tính từ toàn bộ lịch sử của khách hàng, bao gồm cả giao dịch sau thời điểm dự đoán. Cấu hình có đặc trưng này tăng mạnh metric. Ablation cho thấy bỏ đặc trưng làm metric giảm sâu.

Đây không phải bằng chứng đặc trưng hữu ích khi triển khai. Đặc trưng phải được tái tạo bằng dữ liệu có sẵn tại thời điểm dự đoán; nếu không thể, kết quả ablation chỉ phản ánh việc mô hình khai thác thông tin tương lai.

### Tình huống D: bỏ một đặc trưng nhưng giữ nguyên bước biến đổi

Nhóm bỏ cột `monthly_usage` khỏi dữ liệu đầu vào nhưng pipeline vẫn tạo đặc trưng `usage_per_day` từ cột này bằng một bước biến đổi đã viết sẵn. Thực tế, thông tin cần ablate vẫn còn trong pipeline.

Kiểm tra sơ đồ dữ liệu từ đầu vào đến đầu ra của tiền xử lý, xác minh danh sách cột sau biến đổi và bảo đảm không còn đường dẫn gián tiếp mang thông tin của thành phần đã bỏ.

## 10. Cách viết kết luận thận trọng và có thể kiểm chứng

Một kết luận tốt cần trả lời bốn câu hỏi:

1. **Đã thay đổi điều gì?** Nêu chính xác thành phần, nhóm đặc trưng hoặc bước tiền xử lý được thêm/bỏ.
2. **Được đo như thế nào?** Nêu dữ liệu, chiến lược chia, metric, số lần chạy và quy trình huấn luyện.
3. **Quan sát thấy gì?** Nêu chênh lệch, độ biến thiên, metric bảo vệ và nhóm bị ảnh hưởng.
4. **Có thể kết luận đến đâu?** Nêu giới hạn về dữ liệu, thuật toán, thời gian, ngân sách và khả năng triển khai.

Ví dụ kết luận có giới hạn:

> Trên snapshot dữ liệu từ tháng 1 đến tháng 6, với năm fold phân tầng được dùng chung cho hai cấu hình, nhóm đặc trưng hoạt động 7 ngày làm PR-AUC trung bình tăng 0,012 so với cấu hình ablation. Chênh lệch cùng chiều ở bốn trên năm fold; recall tại ngưỡng vận hành gần như không đổi. Kết quả ủng hộ việc giữ nhóm đặc trưng trong pipeline hiện tại. Cần xác nhận thêm trên giai đoạn thời gian mới và kiểm tra độ ổn định khi tỷ lệ dữ liệu thiếu thay đổi trước khi triển khai rộng.

Tránh viết:

> Đặc trưng hoạt động 7 ngày làm mô hình tốt hơn trong mọi trường hợp.

Câu này vượt quá bằng chứng nếu thí nghiệm chỉ dùng một bộ dữ liệu, một thuật toán và một quy trình đánh giá.

## 11. Checklist trước khi chấp nhận kết luận ablation

- [ ] Câu hỏi, giả thuyết và metric chính đã được xác định trước khi xem kết quả.
- [ ] Cấu hình đầy đủ và cấu hình ablation chỉ khác ở thành phần được chỉ định.
- [ ] Thành phần bị loại bỏ đã được định nghĩa rõ; không còn đường dẫn gián tiếp mang cùng thông tin.
- [ ] Mọi cấu hình dùng cùng snapshot dữ liệu và cùng fold hoặc tập đánh giá.
- [ ] Chiến lược chia phù hợp với nhóm, thời gian và cấu trúc dữ liệu.
- [ ] Các bước tiền xử lý và chọn đặc trưng được fit bên trong từng fold train.
- [ ] Siêu tham số, ngân sách tìm kiếm, seed và tài nguyên được kiểm soát hoặc mô tả rõ.
- [ ] Không có đặc trưng sử dụng thông tin sau thời điểm dự đoán.
- [ ] Đã báo cáo metric chính, metric bảo vệ và chênh lệch theo cặp.
- [ ] Đã kiểm tra độ biến thiên, nhóm dữ liệu và loại lỗi.
- [ ] Đã cân nhắc tương tác giữa các thành phần.
- [ ] Đã lưu cả kết quả không cải thiện và ghi nhận số lần thử.
- [ ] Tập test cuối không bị dùng để chọn cấu hình hoặc điều chỉnh ngưỡng.
- [ ] Kết luận nêu rõ phạm vi áp dụng và giới hạn của bằng chứng.

## Kết luận

Ablation giúp kiểm tra đóng góp của từng thành phần bằng cách loại bỏ hoặc thay đổi thành phần đó trong một thí nghiệm có kiểm soát. Kết quả chỉ có thể diễn giải khi các cấu hình được đánh giá trên cùng dữ liệu, cùng fold và quy trình nhất quán, đồng thời các yếu tố gây nhiễu như rò rỉ dữ liệu, siêu tham số, seed, mất cân bằng lớp và ngân sách tính toán được kiểm soát. Khi các thành phần tương tác, cần thiết kế thêm phép thử kết hợp thay vì chỉ dựa vào leave-one-out. Kết luận tốt phải gắn với metric, độ bất định, phân tích sai số và phạm vi dữ liệu đã kiểm tra; nó không được khái quát vượt quá bằng chứng của thí nghiệm.
