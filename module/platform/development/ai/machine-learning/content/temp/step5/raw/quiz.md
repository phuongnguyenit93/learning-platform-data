Một hệ thống dự đoán số ngày giao trễ cho từng đơn hàng dựa trên đặc trưng đơn và tuyến đường; dạng bài toán học máy phù hợp nhất là gì?
A. Phân lớp đa nhãn để dự báo các nguyên nhân giao trễ.
B. Phân cụm để gom các đơn có đặc điểm vận chuyển giống nhau.
C. Hồi quy để dự báo số ngày trễ dưới dạng giá trị số.
D. Xếp hạng để sắp các đơn theo nguy cơ giao hàng chậm.
Đáp án đúng: C

Trên đồ thị có trọng số cạnh không âm và chưa có heuristic, thuật toán nào tìm đường đi có tổng chi phí nhỏ nhất từ một đỉnh nguồn?
A. Dijkstra, mở rộng đỉnh theo chi phí tích lũy nhỏ nhất.
B. BFS, mở rộng đỉnh theo số cạnh đã đi qua ít nhất.
C. DFS, ưu tiên đi sâu theo thứ tự đỉnh được liệt kê.
D. Greedy best-first, ưu tiên đỉnh theo heuristic nhỏ nhất.
Đáp án đúng: A

Một phép thử phát hiện lỗi có độ nhạy và độ đặc hiệu đã biết; cần tính xác suất thiết bị thực sự lỗi sau kết quả dương tính. Cách tiếp cận nào phù hợp?
A. Dùng riêng tỷ lệ lỗi chung, bỏ qua kết quả kiểm tra.
B. Áp dụng định lý Bayes để cập nhật xác suất lỗi.
C. Dùng riêng độ đặc hiệu, bỏ qua xác suất lỗi nền.
D. Dùng riêng độ nhạy, bỏ qua tần suất lỗi ban đầu.
Đáp án đúng: B

Một bệnh viện cần phân công ca trực sao cho mỗi ca đủ người, nhân viên không trùng ca và giới hạn giờ làm được thỏa mãn. Mô hình hóa nào trực tiếp nhất?
A. Tìm đường ngắn nhất trên đồ thị các phòng bệnh.
B. Bài toán thỏa ràng buộc với biến, miền và điều kiện.
C. Hồi quy số giờ làm từ dữ liệu chấm công trước đây.
D. Phân cụm nhân viên theo hồ sơ kinh nghiệm tương tự.
Đáp án đúng: B

Trong thuật toán A* tìm đường có chi phí, điều kiện nào làm heuristic được xem là admissible?
A. Ước lượng luôn bằng chính chi phí tối ưu còn lại.
B. Ước lượng chỉ phụ thuộc vào số cạnh đã đi qua.
C. Ước lượng không vượt chi phí tối ưu còn lại.
D. Ước lượng luôn cao hơn chi phí tối ưu còn lại.
Đáp án đúng: C

Một trung tâm hỗ trợ muốn khám phá các nhóm câu hỏi có nội dung tương tự nhưng chưa có nhãn loại yêu cầu. Phương pháp nào phù hợp?
A. Phân cụm dựa trên biểu diễn nội dung của câu hỏi.
B. Phân lớp có giám sát dựa trên nhãn loại yêu cầu.
C. Hồi quy có giám sát dựa trên số ngày xử lý yêu cầu.
D. Xếp hạng có giám sát dựa trên điểm hài lòng khách.
Đáp án đúng: A

Trong dữ liệu có 1% giao dịch gian lận, mô hình luôn dự đoán bình thường vẫn đạt accuracy 99%. Cách đánh giá nào giúp nhìn rõ hiệu quả phát hiện gian lận hơn?
A. Chỉ kiểm tra accuracy trên toàn bộ các giao dịch.
B. Chỉ kiểm tra sai số bình phương của số tiền giao dịch.
C. Kiểm tra precision và recall của lớp giao dịch gian lận.
D. Chỉ kiểm tra tỷ lệ dự đoán lớp bình thường chính xác.
Đáp án đúng: C

Bộ dữ liệu chứa nhiều giao dịch của cùng một khách; mục tiêu là dự đoán cho khách hoàn toàn mới. Phương án chia dữ liệu nào phù hợp nhất?
A. Chia ngẫu nhiên từng giao dịch vào train và test.
B. Chia theo mã khách để mỗi khách chỉ thuộc một tập.
C. Chia xen kẽ giao dịch sau khi sắp theo số tiền.
D. Chia cân bằng nhãn mà không xét khách bị lặp lại.
Đáp án đúng: B

Khi dự báo doanh thu tháng tiếp theo dựa trên dữ liệu lịch sử, cách chọn train và test nào phản ánh tình huống triển khai?
A. Trộn mọi tháng rồi chia ngẫu nhiên thành hai tập.
B. Huấn luyện bằng tháng trước và đánh giá bằng tháng sau.
C. Dùng tháng mới nhất để huấn luyện và tháng cũ để test.
D. Chia ngẫu nhiên nhưng giữ tỷ lệ tháng của các mùa.
Đáp án đúng: B

Một nhóm điền giá trị thiếu bằng trung bình tính trên toàn bộ dữ liệu rồi mới chia train/test. Rủi ro đánh giá chính là gì?
A. Tỷ lệ các lớp tự động trở nên cân bằng sau khi điền.
B. Giá trị đầu vào luôn bị biến đổi thành kiểu danh mục.
C. Tập kiểm thử chắc chắn mất đi toàn bộ bản ghi thiếu.
D. Thống kê từ tập kiểm thử đã lọt vào bước chuẩn bị.
Đáp án đúng: D

Mã cửa hàng là biến danh mục và khi triển khai có thể gặp mã mới. Cách mã hóa nào tránh áp thứ tự giả và xử lý mã chưa thấy?
A. One-hot học trên train và bỏ qua danh mục mới khi biến đổi.
B. Mã hóa thứ tự từ toàn dữ liệu rồi coi mã như số liên tục.
C. Mã hóa theo trung bình nhãn tính trên train lẫn test.
D. Gán số nguyên theo tần suất từ cả train lẫn test.
Đáp án đúng: A

Một mô hình dự báo nhu cầu theo số lượng sản phẩm có vài ngày tăng vọt; muốn thước đo sai số tuyệt đối ít nhạy với cực trị hơn RMSE. Chọn gì?
A. MSE, lấy trung bình bình phương của từng sai số.
B. MAE, lấy trung bình trị tuyệt đối của từng sai số.
C. RMSE, lấy căn của trung bình bình phương sai số.
D. Max error, lấy trị tuyệt đối sai số lớn nhất.
Đáp án đúng: B

Cột thu nhập lệch phải và có một số giá trị rất lớn; nhiều bản ghi bị thiếu thu nhập. Cách điền thiếu nào vừa bền vững hơn vừa tránh rò rỉ?
A. Điền trung bình được tính từ cả train và test.
B. Điền trung vị được tính chỉ từ tập huấn luyện.
C. Điền trung vị được tính từ cả train và test.
D. Điền trung bình được tính chỉ từ tập kiểm thử.
Đáp án đúng: B

Muốn đưa giờ trong ngày vào mô hình tuyến tính mà giữ tính chu kỳ giữa 23 giờ và 0 giờ, biểu diễn nào phù hợp nhất?
A. Chuyển giờ thành số nguyên và giữ nguyên thang 0–23.
B. Chia giờ cho 23 để thành một số trong đoạn 0–1.
C. Cộng thêm 1 vào giờ rồi dùng trực tiếp giá trị mới.
D. Mã hóa giờ qua hai thành phần sin và cos chu kỳ.
Đáp án đúng: D

Nhóm dự đoán khách sẽ hủy dịch vụ trong bảy ngày, nhưng đưa số tiền hoàn trả được ghi sau khi khách hủy vào đặc trưng. Vấn đề chính là gì?
A. Đặc trưng sử dụng thông tin tương lai gắn với nhãn.
B. Đặc trưng khiến thuật toán tự động giảm số lớp nhãn.
C. Đặc trưng làm mọi phép đo kiểm thử bớt độ chính xác.
D. Đặc trưng khiến dữ liệu không thể dùng dạng số thực.
Đáp án đúng: A

Một đặc trưng số có nhiều ngoại lệ lớn và cần chuẩn hóa trước khi dùng phương pháp dựa trên khoảng cách. Phép biến đổi nào bền vững hơn với ngoại lệ?
A. Chuẩn hóa bằng trung bình và độ lệch chuẩn.
B. Chuẩn hóa bằng giá trị nhỏ nhất và lớn nhất.
C. Chuẩn hóa bằng trung vị và khoảng tứ phân vị.
D. Chuẩn hóa bằng tổng các giá trị của đặc trưng.
Đáp án đúng: C

Hồi quy logistic nhị phân thường chuyển tổ hợp tuyến tính của đặc trưng thành xác suất lớp dương bằng cách nào?
A. Dùng trung bình có trọng số của các nhãn gần nhất.
B. Áp hàm sigmoid lên giá trị tuyến tính của đặc trưng.
C. Phân nhánh dữ liệu bằng các điều kiện trên từng cột.
D. Tính khoảng cách từ mẫu mới đến các tâm phân cụm.
Đáp án đúng: B

Một cây quyết định rất sâu đạt gần 100% trên train nhưng chỉ 65% trên test cùng phân phối. Hiện tượng có khả năng cao nhất là gì?
A. Mô hình khớp quá mức với các chi tiết của tập train.
B. Mô hình quá đơn giản nên không học được cả tập train.
C. Mô hình đã được hiệu chuẩn xác suất một cách hoàn hảo.
D. Mô hình đã loại bỏ hoàn toàn nhiễu từ dữ liệu train.
Đáp án đúng: A

Trong k-nearest neighbors dùng khoảng cách Euclid, một biến đo bằng hàng nghìn đơn vị còn biến khác nằm trong đoạn 0–1. Hệ quả thường gặp là gì?
A. Số láng giềng k tự tăng theo thang đo của biến lớn.
B. Thuật toán tự chọn trọng số bằng nhau giữa các biến.
C. Nhãn đầu ra tự chuyển thành biến liên tục thay vì lớp.
D. Biến có thang đo lớn dễ chi phối phép đo khoảng cách.
Đáp án đúng: D

Trong SVM biên mềm, khi tăng tham số C và giữ các yếu tố khác, ý nghĩa trực tiếp của thay đổi là gì?
A. Cho phép nhiều vi phạm biên hơn với mức phạt nhỏ hơn.
B. Giảm trọng số của lỗi phân loại trong hàm mục tiêu.
C. Tăng mức phạt đối với mẫu vi phạm biên phân tách.
D. Cố định số lượng support vector được chọn trong mô hình.
Đáp án đúng: C

So với một cây quyết định đơn lẻ, random forest dùng nhiều cây học trên các mẫu khác nhau thường có lợi ích chính nào?
A. Bảo đảm dự đoán đúng cho mọi quan sát chưa gặp.
B. Loại bỏ hoàn toàn nhu cầu kiểm tra sai số kiểm thử.
C. Biến mọi quan hệ phi tuyến thành quan hệ tuyến tính.
D. Giảm phương sai dự đoán nhờ tổng hợp nhiều cây.
Đáp án đúng: D

Khi chạy k-means trên dữ liệu chưa có nhãn, chỉ số nào có thể tham khảo để so sánh mức phân tách cụm giữa các giá trị k?
A. Accuracy tính từ số nhãn dự đoán trùng nhãn thật.
B. R² tính từ sai số dự báo của biến mục tiêu liên tục.
C. Recall tính từ các mẫu dương đã được nhận dạng.
D. Silhouette đo mức gắn kết và tách biệt giữa các cụm.
Đáp án đúng: D

Khi dùng PCA trên ma trận đặc trưng đã chuẩn hóa, các thành phần chính đầu tiên được chọn theo nguyên tắc nào?
A. Giữ các đặc trưng có tương quan lớn nhất với nhãn.
B. Giữ các quan sát có sai số dự đoán nhỏ nhất trên train.
C. Chọn các hướng trực giao giải thích phương sai lớn.
D. Chọn các cụm có số phần tử và mật độ gần bằng nhau.
Đáp án đúng: C

Trước khi kết luận mô hình phức tạp có ích, nhóm cần đối chiếu kết quả với phương án nào?
A. Baseline đơn giản trên cùng dữ liệu chia và cùng thước đo.
B. Accuracy trên train của mô hình phức tạp sau tối ưu.
C. Kết quả trên test đã được dùng để chọn đặc trưng.
D. Điểm của mô hình khác dùng bộ dữ liệu kiểm thử khác.
Đáp án đúng: A

Trong bài toán phân loại nhị phân, công thức nào xác định recall của lớp dương?
A. TP chia cho tổng TP và FN của lớp dương.
B. TP chia cho tổng TP và FP của lớp dương.
C. TN chia cho tổng TN và FP của lớp âm.
D. Tổng TP và TN chia cho tổng các mẫu.
Đáp án đúng: A

Một bộ phát hiện lỗi có recall cao nhưng precision thấp trên cùng tập đánh giá. Mô tả nào phù hợp với hai chỉ số?
A. Nhiều lỗi thực tế bị bỏ sót và ít cảnh báo nhầm.
B. Ít cảnh báo nhầm xuất hiện trong các dự đoán lỗi.
C. Hầu hết mẫu bình thường đều bị dự đoán là bình thường.
D. Nhiều cảnh báo lỗi là nhầm dù ít lỗi thật bị bỏ sót.
Đáp án đúng: D

Nếu hạ ngưỡng xác suất để gắn nhãn dương cho cùng một mô hình nhị phân, xu hướng thường gặp là gì?
A. Ít mẫu được dự đoán dương hơn và recall thường giảm.
B. Nhiều mẫu được dự đoán dương hơn và recall thường tăng.
C. Precision tăng chắc chắn trong mọi phân phối dữ liệu.
D. Đường ROC bị cố định ở một điểm và không thể đổi.
Đáp án đúng: B

Một bộ dự đoán được xem là hiệu chuẩn xác suất tốt nếu trong các mẫu có xác suất dự đoán gần 0,7, điều gì thường đúng?
A. Khoảng 70% các mẫu ấy được dự đoán là lớp âm.
B. Khoảng 70% các mẫu ấy thuộc nhóm có điểm cao nhất.
C. Khoảng 70% các mẫu ấy luôn có cùng giá trị đặc trưng.
D. Khoảng 70% các mẫu ấy thực sự thuộc lớp dương.
Đáp án đúng: D

Với bài toán sự cố rất hiếm, vì sao PR-AUC thường hữu ích hơn ROC-AUC khi muốn đánh giá chất lượng cảnh báo?
A. PR-AUC chỉ phụ thuộc vào tỷ lệ mẫu âm được phân loại đúng.
B. PR-AUC đo mức sai lệch giữa giá trị thật và giá trị số.
C. PR-AUC luôn cố định dù số cảnh báo giả thay đổi.
D. PR-AUC nhấn mạnh precision và recall của lớp sự cố.
Đáp án đúng: D

Khi số mẫu phân lớp ít và tỷ lệ nhãn hiếm rất khác nhau giữa các tập, cách chia cross-validation nào giúp giữ tỷ lệ nhãn gần nhau qua các fold?
A. Group K-fold theo mã nhóm không liên quan đến nhãn.
B. Time-series split theo thứ tự thời gian của các mẫu.
C. Stratified K-fold duy trì tỷ lệ nhãn giữa các fold.
D. Leave-one-out bỏ lại một mẫu bất kể thuộc lớp nào.
Đáp án đúng: C

Nhóm thử hàng trăm bộ siêu tham số trên tập test và chọn điểm test tốt nhất để báo cáo. Vấn đề chính khi ước lượng khả năng khái quát là gì?
A. Thước đo test tự động trở thành thước đo của train.
B. Tập test tự mở rộng khi số siêu tham số tăng lên.
C. Sai số test chắc chắn bằng sai số huấn luyện trung bình.
D. Test bị dùng để chọn mô hình nên kết quả dễ lạc quan.
Đáp án đúng: D

Đường học cho thấy lỗi train và validation đều cao, đồng thời hai lỗi gần nhau dù đã thêm dữ liệu. Chẩn đoán phù hợp nhất là gì?
A. Mô hình thiếu khả năng biểu diễn nên bị underfitting.
B. Mô hình ghi nhớ mẫu huấn luyện nên bị overfitting.
C. Mô hình đã có chất lượng tốt trên mọi tập chưa gặp.
D. Mô hình chỉ mắc lỗi do chia dữ liệu không có nhãn.
Đáp án đúng: A

Sau triển khai, phân phối độ tuổi đầu vào thay đổi rõ nhưng quan hệ có điều kiện giữa nhãn và đặc trưng được giả định còn nguyên. Tên hiện tượng nào phù hợp?
A. Label shift do tỷ lệ nhãn thay đổi trong dữ liệu mới.
B. Concept drift do quan hệ giữa nhãn và đầu vào đổi.
C. Covariate shift do phân phối đặc trưng đầu vào đổi.
D. Data leakage do đặc trưng tương lai xuất hiện trong train.
Đáp án đúng: C

Mô hình phân loại đạt điểm trung bình tốt nhưng nhóm khách ở tỉnh xa có nhiều dự đoán sai hơn. Bước phân tích nào cung cấp bằng chứng hữu ích nhất?
A. Xóa ngay toàn bộ các mẫu khách ở tỉnh xa khỏi dữ liệu.
B. So sánh sai số theo vùng và kiểm tra quy mô từng nhóm.
C. Chỉ báo cáo điểm trung bình để tránh chênh lệch vùng.
D. Tăng số lượng cây cho đến khi điểm train đạt tối đa.
Đáp án đúng: B

Trên biểu đồ phần dư của mô hình hồi quy, độ phân tán của sai số tăng rõ khi giá trị dự đoán tăng. Dấu hiệu này gợi ý điều gì?
A. Phương sai của sai số không đồng nhất theo mức dự đoán.
B. Sai số có trung bình bằng không ở mọi mức giá trị dự đoán.
C. Dữ liệu chắc chắn không có một quan sát ngoại lệ nào.
D. Mô hình đã đạt sai số gần bằng không trên toàn miền.
Đáp án đúng: A

Để ước lượng độ không chắc chắn của một chỉ số từ tập mẫu độc lập, bootstrap cơ bản tạo các mẫu lặp theo cách nào?
A. Lấy mẫu mà không hoàn lại với cỡ mẫu giảm dần.
B. Lấy duy nhất các bản ghi có sai số dự đoán lớn nhất.
C. Tráo ngẫu nhiên nhãn đầu ra giữa các quan sát dữ liệu.
D. Lấy lại quan sát có hoàn lại từ tập mẫu hiện có.
Đáp án đúng: D

Hai mô hình có điểm cross-validation gần nhau trong sai số đo lường, nhưng một mô hình phức tạp và tốn chi phí hơn nhiều. Quyết định nào hợp lý?
A. Ưu tiên mô hình đơn giản nếu độ ổn định tương đương.
B. Ưu tiên mô hình phức tạp vì có nhiều tham số hơn.
C. Chọn mô hình bằng cách tối ưu tiếp trên tập test.
D. Chọn mô hình có điểm train cao nhất bất kể test.
Đáp án đúng: A

Sau vài tháng, cùng một đặc trưng hành vi bắt đầu liên hệ với nhãn khác trước dù cách thu thập đầu vào không đổi. Hiện tượng cần theo dõi là gì?
A. Covariate shift chỉ do phân phối đặc trưng đầu vào đổi.
B. Concept drift do quan hệ giữa đặc trưng và nhãn đổi.
C. Sampling noise chỉ do số mẫu huấn luyện bị thu nhỏ.
D. Label shift chỉ do tỷ lệ lớp trong nhãn mục tiêu đổi.
Đáp án đúng: B

Để có thể tái lập và kiểm tra một kết quả so sánh mô hình, bộ thông tin nào nên được lưu cùng thí nghiệm?
A. Chỉ lưu tên thuật toán và accuracy trên tập train.
B. Chỉ lưu ngưỡng dự đoán đã chọn sau khi chạy test.
C. Lưu phiên bản dữ liệu, cách chia, tham số và seed.
D. Lưu duy nhất biểu đồ kết quả và thời gian chạy.
Đáp án đúng: C

Khi so sánh hồi quy logistic và random forest, cách tổ chức thí nghiệm nào giúp kết luận công bằng và hạn chế leakage?
A. Chọn tập test riêng cho từng mô hình theo điểm tốt nhất.
B. Dùng kết quả test để điều chỉnh siêu tham số cả hai mô hình.
C. Dùng cùng phép chia, pipeline phù hợp và test chưa đụng tới.
D. So sánh accuracy train của cả hai với giá trị test của baseline.
Đáp án đúng: C
