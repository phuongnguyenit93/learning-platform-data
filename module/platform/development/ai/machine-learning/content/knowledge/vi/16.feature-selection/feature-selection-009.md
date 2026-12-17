# Cân bằng số đặc trưng, chất lượng, chi phí và khả năng giải thích

Trong mô-đun **AI_MACHINE_LEARNING**, việc xây dựng đặc trưng giúp chuyển dữ liệu thực tế thành đầu vào mà mô hình có thể dùng để tìm kiếm, suy luận hoặc dự đoán. Một mô hình có hàng trăm đặc trưng có thể đạt điểm số tốt trên tập đánh giá, nhưng mỗi đặc trưng còn kéo theo chi phí thu thập, lưu trữ, tính toán, kiểm tra chất lượng và giải thích. Ngược lại, loại quá nhiều đặc trưng có thể làm mất tín hiệu cần thiết và khiến mô hình bỏ sót những trường hợp quan trọng.

Vì vậy, chọn đặc trưng là bài toán **cân bằng nhiều mục tiêu**. Ta cần xem xét chất lượng dự đoán, số lượng và độ phức tạp của đặc trưng, chi phí vận hành, khả năng giải thích, độ ổn định giữa các lần huấn luyện và mức độ phù hợp với miền triển khai. Một bộ đặc trưng tốt là bộ đáp ứng mục tiêu nghiệp vụ trong các ràng buộc thực tế, chứ không nhất thiết là bộ có số lượng nhỏ nhất hoặc điểm số cao nhất trên một lần chia dữ liệu.

Bài thuộc chương **Chọn đặc trưng**. Nội dung đi từ việc xác định ngân sách đặc trưng, đo giá trị tăng thêm của từng nhóm biến, so sánh các phương án trên cùng quy trình đánh giá, đến cách chọn một điểm cân bằng và theo dõi sau triển khai. Các ví dụ và số liệu trong bài là giả định để minh họa phương pháp.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vì sao số lượng đặc trưng, chất lượng dự đoán, chi phí và khả năng giải thích cần được đánh giá cùng nhau.
2. Phân biệt số lượng cột với độ phức tạp thực tế của một đặc trưng và pipeline tạo ra nó.
3. Xác định chi phí thu thập, tính toán, lưu trữ, bảo trì, độ trễ, quyền riêng tư và rủi ro thiếu dữ liệu.
4. Đo giá trị tăng thêm của đặc trưng bằng ablation, so sánh nhóm biến và đánh giá ngoài mẫu.
5. Hiểu trade-off và mặt Pareto, chọn phương án phù hợp với ràng buộc nghiệp vụ.
6. Kiểm tra độ ổn định của lựa chọn đặc trưng qua các fold, seed, thời kỳ và miền dữ liệu.
7. Xây dựng quy trình lựa chọn đặc trưng chống leakage, có thể tái lập và giải thích được.
8. Viết đặc tả feature budget và kế hoạch giám sát sau khi mô hình đi vào vận hành.

## 2. Vì sao không chỉ tối đa hóa điểm số?

Giả sử hai mô hình dự đoán lỗi thiết bị có kết quả validation như sau:

| Phương án | Số đặc trưng | PR-AUC | Chi phí lấy dữ liệu mỗi mẫu | Độ trễ dự đoán |
|---|---:|---:|---:|---:|
| A | 12 | 0,84 | 2 đơn vị | 8 ms |
| B | 48 | 0,86 | 9 đơn vị | 31 ms |
| C | 90 | 0,861 | 17 đơn vị | 75 ms |

Phương án C có PR-AUC cao nhất, nhưng chỉ tăng 0,001 so với B trong khi gần gấp đôi số đặc trưng và chi phí dữ liệu cao hơn. Nếu ứng dụng cần phản hồi nhanh, dữ liệu phải gọi qua nhiều dịch vụ hoặc cần giải thích cho nhân viên vận hành, C có thể không phải lựa chọn tốt.

Phương án A có điểm thấp hơn, nhưng nếu ngân sách đủ chặt và mức chất lượng đó đã đáp ứng yêu cầu nghiệp vụ, A có thể phù hợp hơn. Ngược lại, nếu mỗi trường hợp bị bỏ sót gây tổn thất lớn, mức tăng hiệu quả của B có thể đáng để trả thêm chi phí.

**Không thể kết luận phương án tốt nhất chỉ từ số đặc trưng hoặc một metric.** Cần biết ngưỡng chất lượng tối thiểu, chi phí của sai lầm, giới hạn hệ thống và ai sẽ sử dụng kết quả mô hình.

## 3. Xác định các mục tiêu và ràng buộc

Trước khi chọn đặc trưng, hãy phân loại mục tiêu thành bốn nhóm.

### 3.1. Chất lượng dự đoán

Chất lượng phải gắn với mục tiêu cụ thể:

- Phân loại: PR-AUC, ROC-AUC, precision, recall, F1, log loss, Brier score hoặc metric theo chi phí;
- Hồi quy: MAE, RMSE, quantile loss hoặc sai số trong vùng nghiệp vụ quan tâm;
- Xếp hạng: precision@k, recall@k, NDCG hoặc metric theo ngân sách xử lý;
- Ước lượng xác suất: calibration, log loss và chất lượng quyết định theo ngưỡng.

Không dùng accuracy làm thước đo duy nhất khi lớp hiếm. Với dữ liệu mất cân bằng, một mô hình luôn dự đoán lớp phổ biến có thể đạt accuracy cao nhưng không giúp phát hiện lớp mục tiêu.

Cũng cần phân biệt **chất lượng trung bình** với chất lượng ở nhóm quan trọng. Một phương án có metric tổng thể tốt có thể giảm recall mạnh ở một khu vực hoặc nhóm thiết bị. Nếu rủi ro tập trung ở nhóm đó, cần đưa tiêu chí theo nhóm vào yêu cầu.

### 3.2. Chi phí của đặc trưng

Chi phí không chỉ là số byte hoặc thời gian tính toán. Một đặc trưng có thể phát sinh:

- **Chi phí thu thập:** phí API, giấy phép dữ liệu, cảm biến, nhân công hoặc khảo sát;
- **Chi phí truy xuất:** gọi nhiều dịch vụ, truy vấn kho dữ liệu, phụ thuộc hệ thống ngoài;
- **Chi phí tính toán:** CPU/GPU, bộ nhớ, thời gian feature engineering;
- **Chi phí lưu trữ và truyền tải:** kích thước dữ liệu, băng thông và retention;
- **Chi phí bảo trì:** thay đổi schema, taxonomy, phiên bản nguồn, xử lý lỗi;
- **Chi phí độ trễ:** thời gian chờ đặc trưng có sẵn tại thời điểm dự đoán;
- **Chi phí độ tin cậy:** tỷ lệ thiếu, timeout, lỗi đồng bộ và cơ chế fallback;
- **Chi phí quản trị:** quyền truy cập, giấy phép, bảo mật và quyền riêng tư.

Một đặc trưng đắt có thể vẫn đáng dùng nếu giá trị dự đoán tăng đủ lớn và lợi ích đó vượt chi phí. Một đặc trưng rẻ nhưng thường xuyên thiếu hoặc đến muộn có thể tạo chi phí vận hành cao hơn dự kiến.

### 3.3. Khả năng giải thích

Khả năng giải thích là khả năng hiểu và truyền đạt:

- Vì sao mô hình đưa ra dự đoán cho một trường hợp;
- Đặc trưng nào đóng góp vào dự đoán;
- Quy luật tổng thể mà mô hình đã học;
- Mức độ tin cậy và giới hạn của lời giải thích;
- Những yếu tố nào có thể thay đổi quyết định.

Không đồng nhất khả năng giải thích với số lượng đặc trưng. Mô hình 10 biến có thể khó giải thích nếu các biến là điểm tổng hợp phức tạp hoặc tương tác phi tuyến. Mô hình 30 biến có thể dễ kiểm tra hơn nếu các biến có định nghĩa nghiệp vụ rõ và được tổ chức thành nhóm.

### 3.4. Độ ổn định và khả năng triển khai

Một bộ đặc trưng có giá trị cần giữ được chất lượng khi:

- Chia train/validation khác nhau;
- Thay đổi seed;
- Dữ liệu đến từ thời kỳ mới;
- Một nguồn dữ liệu bị chậm hoặc ngừng;
- Xuất hiện danh mục hoặc thiết bị mới;
- Mô hình được triển khai trên hạ tầng giới hạn.

Độ ổn định của lựa chọn đặc trưng là một tiêu chí riêng. Nếu mỗi lần huấn luyện chọn một bộ biến rất khác nhau nhưng metric gần như nhau, cần kiểm tra tính dư thừa, tương quan và mức độ tin cậy khi diễn giải các biến được chọn.

## 4. Số lượng đặc trưng không phản ánh đầy đủ độ phức tạp

Một cột số có sẵn trong bảng dữ liệu có thể rẻ và ổn định. Một cột khác chỉ được tạo bằng cách gọi ba API, tổng hợp lịch sử dài và áp dụng một mô hình phụ có thể rất tốn kém. Cả hai đều chỉ đếm là một đặc trưng.

Cần phân biệt:

| Khía cạnh | Câu hỏi |
|---|---|
| Số lượng | Có bao nhiêu cột đầu vào sau tiền xử lý? |
| Cardinality | Biến danh mục có bao nhiêu giá trị? |
| Độ phức tạp tạo biến | Cần bao nhiêu bước và nguồn để tính? |
| Độ trễ | Mất bao lâu để có giá trị ở thời điểm dự đoán? |
| Độ phủ | Bao nhiêu mẫu có giá trị hợp lệ? |
| Độ ổn định | Định nghĩa và phân phối có ổn định qua thời gian/miền? |
| Tính diễn giải | Người sử dụng có hiểu ý nghĩa và giới hạn của biến? |
| Tính phụ thuộc | Nếu nguồn hoặc dịch vụ ngừng, mô hình còn hoạt động không? |

One-hot encoding một biến có 2.000 danh mục có thể tạo ra hàng nghìn cột từ một trường gốc. Ngược lại, một đặc trưng tổng hợp từ nhiều cột có thể chỉ tạo một giá trị nhưng khó truy nguyên và bảo trì. Khi đặt ngân sách, cần tính trên **toàn bộ pipeline đầu vào**, không chỉ số cột trước mã hóa.

## 5. Đo giá trị tăng thêm của đặc trưng

Một đặc trưng có tương quan với nhãn chưa chắc cải thiện mô hình khi đã có các đặc trưng khác. Hai biến có thể chứa gần như cùng thông tin. Cần đo **giá trị tăng thêm** trong bối cảnh mô hình và tập dữ liệu cụ thể.

### 5.1. Baseline trước khi thêm đặc trưng

Bắt đầu bằng một baseline dễ hiểu:

- Một mô hình đơn giản;
- Một tập đặc trưng cốt lõi có sẵn và đáng tin;
- Một cách chia dữ liệu phù hợp với kịch bản triển khai;
- Metric và ngưỡng đánh giá đã xác định;
- Pipeline tiền xử lý được fit đúng trên train.

Baseline giúp trả lời câu hỏi: một nhóm đặc trưng mới có cải thiện điều gì so với hệ thống hiện tại? Nếu không có baseline, rất khó xác định lợi ích thực sự của việc thêm biến.

### 5.2. Ablation study – loại bỏ một đặc trưng hoặc nhóm

Với một tập đặc trưng \(F\), đo hiệu quả mô hình \(M(F)\). Khi loại nhóm \(G\):

\[
\Delta_G=M(F)-M(F\setminus G).
\]

Nếu metric càng lớn càng tốt, \(\Delta_G>0\) gợi ý nhóm \(G\) có đóng góp trong cấu hình hiện tại. Nếu metric càng nhỏ càng tốt như MAE, cần đảo chiều cách tính hoặc diễn giải nhất quán.

Ablation có thể được thực hiện ở cấp:

- Một đặc trưng;
- Một nhóm đặc trưng cùng nguồn;
- Một nhóm nghiệp vụ;
- Một nhóm có chi phí cao;
- Một nhóm dễ gây rủi ro quyền riêng tư hoặc drift.

**Giới hạn:** ablation đo ảnh hưởng của việc loại biến trong một mô hình cụ thể. Nếu các biến tương quan, mô hình có thể dùng biến khác thay thế. Vì vậy, mức giảm nhỏ không chứng minh đặc trưng không có thông tin; mức giảm lớn cũng không chứng minh quan hệ nhân quả.

### 5.3. Đo giá trị tăng thêm theo thứ tự

Có thể thêm từng nhóm vào baseline:

\[
F_0 \subset F_1 \subset F_2 \subset \cdots \subset F_k.
\]

Ví dụ:

- \(F_0\): đặc trưng giao dịch cốt lõi;
- \(F_1\): thêm lịch sử hành vi;
- \(F_2\): thêm đặc trưng thiết bị;
- \(F_3\): thêm dữ liệu bên thứ ba.

So sánh metric, chi phí, độ trễ và mức thiếu ở từng bước. Cách này giúp biết nhóm nào đem lại lợi ích đáng kể và nhóm nào chỉ tạo cải thiện rất nhỏ.

Tuy nhiên, giá trị tăng thêm phụ thuộc thứ tự thêm. Một nhóm biến có thể hữu ích khi đứng một mình nhưng ít tác dụng sau khi đã có nhóm khác. Nếu có tương tác mạnh, cần thử một số cấu hình kết hợp thay vì kết luận từ một thứ tự duy nhất.

### 5.4. Permutation importance và giới hạn

Permutation importance đo mức thay đổi metric khi xáo trộn một đặc trưng trên dữ liệu đánh giá. Nếu xáo trộn làm metric giảm, mô hình đang dựa vào thông tin của biến đó trong dữ liệu đang xét.

Phương pháp này có các giới hạn:

- Các biến tương quan có thể thay thế lẫn nhau;
- Xáo trộn độc lập có thể tạo tổ hợp giá trị không thực tế;
- Kết quả phụ thuộc tập đánh giá và metric;
- Không cho biết quan hệ nhân quả;
- Có thể đánh giá sai vai trò của một nhóm biến liên quan.

Với biến tương quan, có thể permutation theo nhóm hoặc dùng ablation theo nhóm, nhưng cần mô tả chính xác phép thử.

## 6. Xây dựng ngân sách đặc trưng

Một ngân sách đặc trưng (*feature budget*) chuyển giới hạn vận hành thành điều kiện có thể kiểm tra.

Ví dụ một hệ thống chấm điểm giao dịch cần:

- Không quá 25 đặc trưng sau tiền xử lý;
- Độ trễ dự đoán p95 dưới 40 ms;
- Không gọi dịch vụ ngoài trong đường xử lý đồng bộ;
- Tỷ lệ đặc trưng bắt buộc có mặt trên 99,5%;
- Không dùng trường chứa thông tin nhạy cảm chưa được phê duyệt;
- Recall lớp rủi ro phải đạt ngưỡng đã thống nhất.

Đây là ví dụ giả định. Các ngưỡng thật cần được xác định theo SLA, chi phí sai lầm và yêu cầu quản trị.

### 6.1. Ngân sách ở cấp đặc trưng

Lập bảng cho từng biến:

| Đặc trưng | Nhóm | Chi phí thu thập | Độ trễ p95 | Tỷ lệ có mặt | Rủi ro/bảo trì |
|---|---|---:|---:|---:|---|
| Số giao dịch 7 ngày | Hành vi | Thấp | 3 ms | 99,9% | Cần cập nhật cửa sổ |
| Loại thiết bị | Thiết bị | Thấp | 1 ms | 99,7% | Taxonomy có thể đổi |
| Điểm tín dụng ngoài | Bên thứ ba | Cao | 120 ms | 94% | Phụ thuộc nhà cung cấp |
| Số lần đăng nhập | Hành vi | Thấp | 2 ms | 99,8% | Không bao quát kênh API |
| Lịch sử khiếu nại | Dịch vụ | Trung bình | 18 ms | 97% | Nhãn/ghi nhận có độ trễ |

Không nên cộng các đơn vị chi phí khác nhau thành một tổng tùy tiện. Hãy xác định đơn vị quy đổi, ví dụ chi phí tiền tệ trên 1.000 dự đoán, ms ở p95, tỷ lệ lỗi nguồn và công sức vận hành mỗi tháng. Nếu chưa thể quy đổi, giữ chúng thành các ràng buộc riêng.

### 6.2. Chi phí cố định và chi phí biên

Một nguồn dữ liệu có thể có chi phí tích hợp ban đầu cao nhưng chi phí mỗi dự đoán thấp. Nguồn khác có thể miễn phí lúc đầu nhưng tính phí theo API call hoặc cần bảo trì thường xuyên.

Phân biệt:

- **Chi phí cố định:** tích hợp, cấp quyền, xây dựng pipeline, hiệu chuẩn ban đầu;
- **Chi phí biên:** phí mỗi lần truy xuất, tính toán, lưu trữ tăng thêm;
- **Chi phí gián đoạn:** fallback, retry, vận hành khi nguồn không sẵn sàng;
- **Chi phí thay đổi:** cập nhật schema, kiểm thử lại, retrain và tái phê duyệt.

Một đặc trưng có giá trị dự đoán nhỏ nhưng chi phí cố định lớn có thể không đáng triển khai. Ngược lại, khi hạ tầng đã có sẵn, chi phí biên có thể thấp và đặc trưng đó trở nên hấp dẫn.

### 6.3. Ngân sách theo nhóm

Có thể đặt giới hạn theo nhóm thay vì chỉ giới hạn tổng cột:

- Tối đa 10 đặc trưng hành vi;
- Tối đa 5 đặc trưng bên thứ ba;
- Tối đa 3 đặc trưng thiết bị;
- Không quá 2 nguồn API đồng bộ;
- Không sử dụng nhóm dữ liệu chưa được phê duyệt.

Cách này tránh việc bộ chọn tự động chọn nhiều biến gần giống nhau từ một nguồn, khiến hệ thống phụ thuộc quá mức vào nguồn đó.

## 7. Cân bằng chất lượng, chi phí và giải thích bằng bài toán tối ưu

Có thể biểu diễn lựa chọn một tập đặc trưng \(S\) bằng một bài toán tối ưu có ràng buộc:

\[
\max_{S\subseteq F} Q(S)
\]

với các điều kiện:

\[
C_{\mathrm{acq}}(S)\le B_{\mathrm{acq}},
\quad
C_{\mathrm{latency}}(S)\le B_{\mathrm{latency}},
\]

\[
|S|\le B_{\mathrm{count}},
\quad
R_{\mathrm{privacy}}(S)\le B_{\mathrm{privacy}}.
\]

Ở đây:

- \(F\): tập ứng viên;
- \(Q(S)\): chất lượng dự đoán của mô hình dùng \(S\);
- \(C_{\mathrm{acq}}\): chi phí thu thập;
- \(C_{\mathrm{latency}}\): chi phí độ trễ;
- \(B\): ngân sách hoặc ngưỡng cho phép.

Khả năng giải thích có thể được biểu diễn bằng một tiêu chí bổ sung hoặc một tập ràng buộc, chẳng hạn số nhóm cần giải trình, độ phức tạp của quy tắc, hoặc yêu cầu không sử dụng một số loại dữ liệu. Trong nhiều dự án, rất khó gán một con số khách quan cho “mức giải thích”; khi đó nên mô tả tiêu chí kiểm tra rõ ràng thay vì tạo một điểm tổng hợp giả chính xác.

Một cách khác là tối ưu mục tiêu kết hợp:

\[
J(S)=Q(S)-\lambda C(S)-\mu K(S),
\]

trong đó \(C(S)\) là chi phí vận hành và \(K(S)\) là một thước đo độ phức tạp/khó giải thích. Các hệ số \(\lambda,\mu\) thể hiện mức đánh đổi.

**Không chọn hệ số chỉ để làm phương án mong muốn thắng.** Cần giải thích đơn vị, cách quy đổi và thử độ nhạy khi thay đổi hệ số. Nếu chất lượng và chi phí không cùng đơn vị, phải chuẩn hóa hoặc sử dụng ràng buộc riêng.

## 8. Mặt Pareto: không có phương án tốt nhất ở mọi tiêu chí

Một phương án bị **Pareto-dominated** nếu tồn tại phương án khác tốt ít nhất bằng nó ở tất cả tiêu chí và tốt hơn ở ít nhất một tiêu chí.

Ví dụ, ta muốn:

- Tối đa hóa PR-AUC;
- Tối thiểu hóa chi phí;
- Tối thiểu hóa độ trễ.

| Phương án | PR-AUC (cao tốt) | Chi phí/1.000 mẫu (thấp tốt) | Độ trễ p95 (thấp tốt) |
|---|---:|---:|---:|
| A | 0,82 | 2 | 8 ms |
| B | 0,85 | 4 | 15 ms |
| C | 0,84 | 6 | 28 ms |
| D | 0,86 | 9 | 18 ms |
| E | 0,80 | 5 | 22 ms |

Phương án E bị A chi phối: A có PR-AUC cao hơn, chi phí thấp hơn và độ trễ thấp hơn. C cũng bị B chi phối vì B có PR-AUC cao hơn, chi phí thấp hơn và độ trễ thấp hơn.

A, B và D là các phương án không bị chi phối trong bảng này. D có chất lượng cao nhất nhưng chi phí lớn hơn; A rẻ và nhanh hơn nhưng chất lượng thấp hơn. Quyết định phụ thuộc ngân sách và hậu quả sai lầm.

<text color="secondary" size="xs">Các con số chỉ minh họa; các phương án cần được đo trên cùng split, cùng metric và cùng cách tính chi phí.</text>

### 8.1. Chọn điểm trên Pareto frontier

Một quy trình thực tế:

1. Loại các phương án vi phạm ràng buộc bắt buộc;
2. Loại các phương án bị Pareto-dominated;
3. So sánh phần cải thiện chất lượng với chi phí tăng thêm;
4. Kiểm tra kết quả theo nhóm, thời kỳ và seed;
5. Chọn phương án phù hợp với rủi ro và ngân sách;
6. Ghi rõ lý do chọn và các đánh đổi còn lại.

Nếu chất lượng tăng rất ít nhưng chi phí tăng mạnh, có thể chọn điểm “khuỷu tay” (*elbow*) của đường trade-off. Elbow là gợi ý trực quan, không phải định luật; cần kết hợp yêu cầu nghiệp vụ và bất định của metric.

## 9. Khả năng giải thích không chỉ là số lượng biến

### 9.1. Giải thích toàn cục và cục bộ

- **Giải thích toàn cục:** mô hình thường dựa vào những biến nào, quan hệ tổng thể ra sao, biến nào có ảnh hưởng ổn định?
- **Giải thích cục bộ:** vì sao một trường hợp cụ thể được chấm điểm cao hoặc thấp?

Một mô hình ít biến có thể dễ giải thích toàn cục, nhưng một dự đoán cá nhân vẫn cần giải thích về giá trị đặc trưng, tương tác và giới hạn. Ngược lại, một mô hình phức tạp có thể dùng SHAP hoặc permutation để hỗ trợ phân tích, nhưng các công cụ đó không biến mô hình thành quan hệ nhân quả.

### 9.2. Đặc trưng có tên dễ hiểu chưa chắc dễ giải thích

Tên như `risk_score` hoặc `customer_quality` không cho biết cách tính. Một đặc trưng tổng hợp cần ghi:

- Nguồn dữ liệu;
- Công thức;
- Cửa sổ thời gian;
- Trọng số hoặc ngưỡng;
- Quy tắc missing;
- Phiên bản;
- Những trường hợp không áp dụng.

Nếu không truy nguyên được, hệ số mô hình trên đặc trưng đó khó giải thích cho người dùng nghiệp vụ.

### 9.3. Tương quan giữa đặc trưng làm lời giải thích khó hơn

Nếu `monthly_spend` và `transaction_value_30d` gần như cùng đo một đại lượng, mô hình có thể chia đóng góp giữa hai biến. Feature importance hoặc SHAP của từng biến có thể thay đổi khi thêm/bớt biến tương quan, dù dự đoán gần như không đổi.

Có thể giải thích ở cấp nhóm, gộp các biến cùng khái niệm hoặc kiểm tra bằng ablation nhóm. Khi báo cáo, nói rõ cách định nghĩa nhóm và cách tính đóng góp.

### 9.4. Khả năng giải thích phải phù hợp người sử dụng

Nhân viên vận hành có thể cần một vài lý do hành động được. Nhà phân tích dữ liệu cần kiểm tra dấu, tương tác và phân phối. Người quản lý có thể cần bằng chứng rằng mô hình đáp ứng chính sách và có quy trình giám sát.

Không nhất thiết đưa mọi cột vào báo cáo người dùng. Nên xây dựng lớp giải thích theo vai trò, nhưng giữ khả năng truy nguyên kỹ thuật đầy đủ để kiểm toán.

## 10. Độ ổn định của bộ đặc trưng được chọn

Nếu thay đổi mẫu train một chút mà bộ đặc trưng thay đổi hoàn toàn, kết luận về tầm quan trọng của từng biến có thể không đáng tin.

### 10.1. Selection frequency

Với \(K\) lần chạy/fold, định nghĩa tần suất chọn đặc trưng \(j\):

\[
f_j=\frac{1}{K}\sum_{k=1}^{K}
\mathbf{1}(j\in S_k).
\]

Nếu một đặc trưng được chọn trong 9/10 lần, tần suất là 0,9. Đây là dấu hiệu lựa chọn tương đối ổn định trong các lần thử đã định nghĩa, không phải xác suất 90% rằng biến đó có quan hệ nhân quả hoặc sẽ luôn hữu ích.

Với các biến tương quan, mô hình có thể thay phiên chọn biến A hoặc B. Khi đó từng biến có tần suất thấp nhưng nhóm biến có thể được chọn rất ổn định. Nên đo stability ở cả cấp biến và cấp nhóm.

### 10.2. Jaccard similarity giữa hai bộ đặc trưng

Với hai tập \(S_a,S_b\):

\[
J(S_a,S_b)=
\frac{|S_a\cap S_b|}{|S_a\cup S_b|}.
\]

Jaccard bằng 1 khi hai tập giống nhau, bằng 0 khi không có phần tử chung (nếu hợp không rỗng). Có thể tính trung bình qua các cặp fold/seed để đánh giá độ ổn định lựa chọn.

Chỉ số này không xét mức độ quan trọng hoặc tương quan giữa biến. Hai tập có Jaccard thấp vẫn có thể tạo hiệu quả dự đoán gần như nhau nếu chúng chứa các biến thay thế lẫn nhau.

### 10.3. Stability selection

Stability selection là một họ phương pháp đánh giá lựa chọn biến qua nhiều mẫu con hoặc lần chạy, thường kết hợp bộ chọn có tính thưa như Lasso. Có thể dùng tần suất lựa chọn để lọc biến không ổn định.

Tuy nhiên, các bảo đảm lý thuyết của từng biến thể phụ thuộc giả định, quy trình lấy mẫu và tham số. Không nên gọi việc chạy nhiều seed rồi đếm tần suất đơn giản là có đầy đủ bảo đảm của một phương pháp stability selection cụ thể.

## 11. So sánh chi phí với giá trị tăng thêm

Một cách thực dụng là tính **giá trị tăng thêm trên chi phí** cho từng nhóm đặc trưng.

Ví dụ giả định:

| Nhóm | Mức tăng PR-AUC so với baseline | Chi phí tăng mỗi 1.000 dự đoán | Nhận xét |
|---|---:|---:|---|
| Hành vi 7 ngày | +0,025 | +1 đơn vị | Giá trị cao, dữ liệu sẵn có |
| Thiết bị | +0,012 | +0,5 đơn vị | Tương đối rẻ, cần theo dõi firmware |
| Bên thứ ba | +0,008 | +7 đơn vị | Tăng ít, độ trễ cao |
| Lịch sử khiếu nại | +0,014 | +2 đơn vị | Có giá trị nhưng tỷ lệ thiếu đáng kể |

Không nên chỉ chia mức tăng metric cho chi phí rồi chọn tỷ số lớn nhất. Metric có thể không tuyến tính với lợi ích nghiệp vụ; một mức tăng recall ở vùng rủi ro cao có thể đáng giá hơn cùng mức tăng PR-AUC tổng thể.

Cần đánh giá:

- Giá trị tăng thêm có lặp lại qua các fold và thời kỳ không?
- Có tăng metric ở nhóm quan trọng hay chỉ tăng trung bình?
- Chi phí có bao gồm fallback, retry và bảo trì không?
- Đặc trưng có sẵn đúng thời điểm không?
- Nếu nguồn ngừng, mô hình có còn hoạt động an toàn không?
- Có ảnh hưởng đến quyền riêng tư hoặc quy định dữ liệu không?

### 11.1. Ngưỡng cải thiện tối thiểu

Có thể định trước mức cải thiện tối thiểu đáng để thêm một nhóm biến:

\[
\Delta Q \ge \delta_{\min}.
\]

Ví dụ, nhóm chỉ thêm vào nếu recall tăng ít nhất 2 điểm phần trăm ở vùng rủi ro mục tiêu, hoặc giảm chi phí bỏ sót vượt ngưỡng nghiệp vụ. Mức \(\delta_{\min}\) cần dựa trên lợi ích, chi phí và độ bất định thống kê; không chọn sau khi đã nhìn kết quả test.

Nếu chênh lệch giữa hai phương án nhỏ hơn độ bất định của ước lượng, không nên tuyên bố một phương án vượt trội chắc chắn. Có thể chọn phương án đơn giản/rẻ hơn theo nguyên tắc tiết kiệm, hoặc thu thập thêm dữ liệu để phân biệt.

## 12. Quy trình chọn đặc trưng chống leakage

Feature selection là một bước học từ dữ liệu. Nếu chọn đặc trưng bằng toàn bộ dữ liệu trước khi chia, kết quả đánh giá sẽ bị lạc quan vì nhãn validation/test đã ảnh hưởng đến danh sách biến.

Một quy trình an toàn:

1. **Định nghĩa mục tiêu và split:** xác định đơn vị dự đoán, nhóm, thời gian, nhãn và tập đánh giá.
2. **Xây baseline:** chọn nhóm đặc trưng cốt lõi có sẵn, đáng tin và phù hợp thời điểm.
3. **Fit selector bên trong train:** mọi bước lọc theo tương quan, thống kê, importance hoặc regularization phải fit trên phần train của fold.
4. **Đánh giá theo fold:** so sánh chất lượng, số biến, chi phí và độ ổn định.
5. **Chọn trên validation:** chốt nhóm biến, siêu tham số, threshold và tiêu chí vận hành.
6. **Khóa pipeline:** không sửa danh sách biến sau khi xem test.
7. **Đánh giá test một lần:** báo cáo metric, chi phí và bất định.
8. **Tái huấn luyện theo quy trình đã chốt:** nếu dùng thêm train/validation sau khi chọn, cần xác định rõ quy trình cuối; test vẫn độc lập.

Với cross-validation, selector phải nằm trong pipeline để mỗi fold tự chọn đặc trưng từ phần train của fold. Nếu fit selector trên toàn bộ train rồi mới cross-validate mô hình, fold validation nội bộ đã ảnh hưởng tới lựa chọn.

### 12.1. Nested cross-validation khi lựa chọn phức tạp

Nếu thử nhiều thuật toán chọn biến, ngưỡng, mô hình và siêu tham số, có thể dùng nested CV:

- Inner CV: chọn cấu hình và bộ đặc trưng;
- Outer CV: đánh giá quy trình lựa chọn trên phần dữ liệu chưa tham gia inner selection.

Nested CV giảm thiên lệch do lựa chọn lặp lại trên cùng dữ liệu, nhưng vẫn cần giữ cấu trúc nhóm/thời gian trong từng vòng. Nếu đã có test holdout độc lập, có thể chọn trên train bằng CV rồi đánh giá cuối trên test.

## 13. Ví dụ Python: so sánh các ngân sách đặc trưng

Ví dụ dưới đây dùng scikit-learn để so sánh logistic regression với các nhóm đặc trưng khác nhau trên cùng một phép chia train/validation. Các nhóm được khai báo theo giả định của bài toán; cần thay bằng danh sách cột thực tế và bảo đảm mọi cột có sẵn tại thời điểm dự đoán.

```python
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Cac nhom cot duoc xac dinh tu feature dictionary.
feature_groups = {
    "core": ["age", "tenure", "account_type"],
    "behavior": ["txn_count_7d", "spend_30d"],
    "device": ["device_type", "device_age_days"],
    "external": ["external_risk_band"],
}

candidates = {
    "core": ["core"],
    "core_behavior": ["core", "behavior"],
    "core_behavior_device": ["core", "behavior", "device"],
    "all": ["core", "behavior", "device", "external"],
}

categorical = {"account_type", "device_type", "external_risk_band"}
results = []

for candidate_name, groups in candidates.items():
    columns = [
        col
        for group_name in groups
        for col in feature_groups[group_name]
    ]
    cat_cols = [col for col in columns if col in categorical]
    num_cols = [col for col in columns if col not in categorical]

    transformers = []
    if num_cols:
        numeric_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ])
        transformers.append(("num", numeric_pipe, num_cols))

    if cat_cols:
        category_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ])
        transformers.append(("cat", category_pipe, cat_cols))

    preprocess = ColumnTransformer(transformers)
    model = Pipeline([
        ("preprocess", preprocess),
        ("classifier", LogisticRegression(max_iter=1000)),
    ])

    # X_train, X_valid, y_train, y_valid da duoc tao tu split co dinh.
    model.fit(X_train[columns], y_train)
    probability = model.predict_proba(X_valid[columns])[:, 1]
    score = average_precision_score(y_valid, probability)

    results.append({
        "candidate": candidate_name,
        "raw_feature_count": len(columns),
        "validation_pr_auc": score,
    })

comparison = pd.DataFrame(results).sort_values(
    "validation_pr_auc", ascending=False
)
print(comparison)
```

Ví dụ này mới so sánh số cột gốc và PR-AUC. Để quyết định thật, cần bổ sung:

- Số cột sau one-hot;
- Chi phí nguồn dữ liệu và chi phí tính từng nhóm;
- Độ trễ p50/p95;
- Missing/unknown rate;
- Kết quả qua nhiều fold/seed;
- Metric theo nhóm rủi ro;
- Mức độ giải thích và độ ổn định của danh sách biến.

Nếu thử nhiều candidate, việc chọn candidate phải dựa trên validation hoặc inner CV. Không được chọn phương án tốt nhất theo test. Nếu có nhóm/thời gian, thay split ngẫu nhiên bằng splitter phù hợp và đặt toàn bộ preprocessing/selector trong pipeline của từng fold.

## 14. Bài tập tự luyện

### Bài 1 – Chọn phương án theo ràng buộc

Một mô hình phát hiện giao dịch rủi ro có ba phương án:

| Phương án | Recall | PR-AUC | Chi phí/1.000 dự đoán | Độ trễ p95 |
|---|---:|---:|---:|---:|
| A | 0,78 | 0,72 | 2 | 12 ms |
| B | 0,84 | 0,76 | 5 | 24 ms |
| C | 0,845 | 0,761 | 11 | 65 ms |

Ngân sách tối đa là 6 đơn vị/1.000 dự đoán, độ trễ p95 không quá 40 ms và recall tối thiểu 0,82.

1. Phương án nào vi phạm ràng buộc?
2. Trong các phương án còn lại, phương án nào đáp ứng yêu cầu?
3. Vì sao không nên chọn C chỉ vì recall cao nhất?
4. Nếu chi phí bỏ sót giao dịch rủi ro tăng mạnh, cần kiểm tra thêm những gì trước khi thay đổi ngân sách?

### Bài 2 – Giá trị tăng thêm của nhóm đặc trưng

Một baseline có PR-AUC 0,80. Thêm nhóm hành vi tăng lên 0,84; thêm nhóm thiết bị tiếp tục tăng lên 0,845; thêm dữ liệu bên thứ ba tăng lên 0,846 nhưng làm độ trễ tăng 50 ms.

1. Tính mức tăng thêm của từng nhóm theo thứ tự.
2. Nhóm nào có vẻ có lợi ích biên thấp nhất?
3. Vì sao kết quả theo thứ tự thêm biến không chứng minh nhóm bên thứ ba vô ích?
4. Đề xuất một phép thử để xác nhận lợi ích của nhóm thiết bị và bên thứ ba.

### Bài 3 – Độ ổn định của lựa chọn

Một bộ chọn chạy trên 10 fold. Đặc trưng A được chọn 9 lần, B được chọn 5 lần, C được chọn 4 lần. A và B có tương quan 0,96; C thuộc nguồn dữ liệu bên thứ ba.

1. Tính selection frequency của A, B và C.
2. Vì sao tần suất của B thấp chưa chứng minh B không hữu ích?
3. Cần kiểm tra gì để biết A và B có thể thay thế nhau?
4. Nếu C chỉ được chọn ở các fold thuộc một giai đoạn nhất định, điều đó gợi ý điều gì?

### Bài 4 – Mặt Pareto

Có bốn phương án:

| Phương án | Metric (cao tốt) | Chi phí (thấp tốt) | Số đặc trưng (thấp tốt) |
|---|---:|---:|---:|
| P | 0,82 | 3 | 12 |
| Q | 0,84 | 4 | 18 |
| R | 0,83 | 5 | 20 |
| S | 0,81 | 6 | 25 |

1. Phương án nào bị Pareto-dominated?
2. Các phương án nào nằm trên Pareto frontier?
3. Nếu ngân sách chi phí tối đa là 4, lựa chọn nào còn hợp lệ?
4. Vì sao Pareto frontier không tự đưa ra quyết định cuối cùng?

### Bài 5 – Thiết kế feature budget

Một mô hình dự báo lỗi máy móc có thể dùng dữ liệu cảm biến nội bộ, lịch bảo trì và API thời tiết bên ngoài. API thời tiết tăng recall một ít nhưng thường timeout; lịch bảo trì có độ trễ cập nhật; một số cảm biến có chi phí hiệu chuẩn cao.

1. Liệt kê các loại chi phí cần đo cho từng nhóm.
2. Đặt ít nhất ba ràng buộc vận hành có thể kiểm chứng.
3. Thiết kế phép ablation hoặc so sánh nhóm để đo giá trị tăng thêm.
4. Đề xuất cách xử lý khi API thời tiết không khả dụng tại thời điểm dự đoán.
5. Nêu các chỉ số cần theo dõi sau triển khai để biết trade-off ban đầu còn hợp lý không.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** C vi phạm ngân sách chi phí và độ trễ. A vi phạm recall tối thiểu. B đáp ứng cả ba ràng buộc nên là phương án hợp lệ duy nhất trong bảng. Không chọn C chỉ vì recall cao nhất vì C không đáp ứng giới hạn hệ thống. Nếu chi phí bỏ sót tăng, cần xem lại ngưỡng recall, PR curve, chi phí cảnh báo nhầm, độ bất định metric và khả năng mở rộng hạ tầng trước khi sửa ngân sách.

**Bài 2.** Nhóm hành vi tăng 0,04; thiết bị tăng thêm 0,005; bên thứ ba tăng thêm 0,001 theo thứ tự đã thử. Bên thứ ba có mức tăng biên nhỏ nhất trong cấu hình này. Tuy nhiên, thứ tự thêm biến ảnh hưởng kết quả và các nhóm có thể tương quan. Thử ablation theo nhóm, nhiều fold/seed, so sánh cấu hình có/không có nhóm trên cùng split và kiểm tra theo phân đoạn. Đo thêm chi phí, độ trễ, missing và độ ổn định.

**Bài 3.** A: 0,9; B: 0,5; C: 0,4. A và B tương quan cao nên có thể thay thế; cần thử bỏ từng biến, bỏ cả nhóm, kiểm tra hệ số và độ ổn định qua fold. C chỉ được chọn trong một giai đoạn có thể phản ánh drift hoặc khác biệt mẫu; cần kiểm tra theo thời gian và nguồn, không mặc định đó là tín hiệu bền vững.

**Bài 4.** R bị Q chi phối vì Q có metric cao hơn, chi phí thấp hơn và ít đặc trưng hơn. S bị P chi phối vì P tốt hơn ở cả ba tiêu chí. P và Q nằm trên Pareto frontier. Với ngân sách tối đa 4, P và Q hợp lệ; chọn giữa chúng cần cân nhắc lợi ích metric, rủi ro và yêu cầu nghiệp vụ.

**Bài 5.** Cảm biến: mua/thu thập, hiệu chuẩn, lưu trữ, độ trễ và bảo trì; lịch bảo trì: độ trễ cập nhật, chất lượng ghi nhận và missing; API thời tiết: phí truy vấn, timeout, SLA, retry, độ trễ và chính sách fallback. Ràng buộc có thể gồm p95 latency, tỷ lệ feature availability, giới hạn API call và recall tối thiểu. Ablation nhóm cảm biến/lịch/API trên cùng split và đánh giá theo thời gian/nhà máy. Khi API lỗi, dùng fallback đã đánh giá như bỏ nhóm hoặc cache có timestamp; ghi cờ thiếu và không giả lập dữ liệu tương lai. Theo dõi metric khi nhãn về, timeout, missing, độ trễ, chi phí, hiệu quả theo nhà máy và độ ổn định lựa chọn.

</details>

## 15. Mẫu đặc tả quyết định chọn đặc trưng

Trước khi chốt bộ đặc trưng, có thể ghi lại quyết định theo mẫu sau:

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu dự đoán | Nhãn, đơn vị dự đoán, thời điểm và quần thể áp dụng |
| Metric chính | Metric, hướng tối ưu, ngưỡng tối thiểu và lý do chọn |
| Metric theo nhóm | Nhóm rủi ro/miền cần báo cáo riêng |
| Baseline | Danh sách đặc trưng cốt lõi và kết quả tham chiếu |
| Feature candidates | Tên, định nghĩa, nguồn, đơn vị, cửa sổ và thời điểm khả dụng |
| Giá trị tăng thêm | Ablation, nhóm biến, mức cải thiện và độ bất định |
| Chi phí | Thu thập, tính toán, lưu trữ, độ trễ, bảo trì và fallback |
| Khả năng giải thích | Người dùng, mức giải thích cần có, rủi ro proxy và khả năng truy nguyên |
| Độ ổn định | Selection frequency, Jaccard, kết quả theo fold/seed/thời gian |
| Ràng buộc | Feature count, latency, availability, privacy, SLA và ngân sách |
| Quyết định | Bộ đặc trưng được chọn, phương án bị loại và lý do |
| Giám sát | Drift, missing, chi phí thực tế, metric khi nhãn về và điều kiện đánh giá lại |
| Phiên bản | Dataset, feature code, encoder, model, cấu hình và ngày phê duyệt |

**Nguyên tắc cốt lõi:** Chọn đặc trưng là quyết định đa mục tiêu. Hãy đo giá trị tăng thêm trên dữ liệu đánh giá phù hợp, tính cả chi phí tạo và vận hành, xem xét khả năng giải thích và độ ổn định, rồi chọn phương án nằm trong các ràng buộc đã thống nhất. Bộ đặc trưng tốt không phải bộ dài nhất hay ngắn nhất, mà là bộ mang lại chất lượng đủ tốt, chi phí chấp nhận được và có thể duy trì, kiểm tra, giải thích trong miền triển khai.
