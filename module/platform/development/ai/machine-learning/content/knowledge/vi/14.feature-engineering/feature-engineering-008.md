# Kiểm tra tính ổn định, ý nghĩa và chi phí tạo đặc trưng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chất lượng dự đoán, độ ổn định, ý nghĩa nghiệp vụ và chi phí vận hành của một đặc trưng.
2. Đánh giá mức độ ổn định của đặc trưng qua nhiều lần chia mẫu, seed, nhóm đối tượng và giai đoạn thời gian.
3. Sử dụng hệ số mô hình, permutation importance, drop-column/ablation và phương pháp giải thích để khảo sát đóng góp của đặc trưng.
4. Nhận diện giới hạn của feature importance, đặc biệt khi các đặc trưng tương quan, có leakage hoặc chỉ là proxy.
5. Kiểm tra độ bền của đặc trưng trước dữ liệu thiếu, danh mục mới, nhiễu, thay đổi schema và drift.
6. Đo chi phí tạo, lưu trữ, truyền tải và phục vụ đặc trưng; cân nhắc độ trễ, độ tươi, độ tin cậy và công sức bảo trì.
7. Thiết kế quy trình lựa chọn đặc trưng có thể tái lập, có bằng chứng và phù hợp với mục tiêu triển khai.

Bài thuộc chương **Xây dựng đặc trưng** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Một đặc trưng hữu ích không chỉ giúp giảm loss trong một lần huấn luyện. Nó cần mang thông tin đúng, ổn định trong bối cảnh sử dụng, sẵn có tại thời điểm dự đoán và có chi phí đủ hợp lý để duy trì.

## 1. Vì sao cần kiểm tra đặc trưng sau khi tạo?

Giả sử nền tảng học trực tuyến xây dựng mô hình dự đoán học viên có nguy cơ ngừng hoạt động trong 7 ngày tới. Nhóm phát triển thêm các đặc trưng:

- **study_minutes_7d:** tổng số phút học trong 7 ngày trước thời điểm dự đoán.
- **completed_lessons_7d:** số bài học đã hoàn thành.
- **days_since_last_activity:** số ngày kể từ hoạt động gần nhất.
- **device_type:** loại thiết bị truy cập.
- **course_completion_rate:** tỷ lệ hoàn thành khóa học.
- **support_ticket_count_30d:** số yêu cầu hỗ trợ trong 30 ngày.

Một đặc trưng có thể làm ROC-AUC tăng trong lần thử đầu nhưng vẫn không nên đưa vào production nếu:

- Giá trị chỉ được cập nhật sau thời điểm dự đoán.
- Tác dụng biến mất khi đổi seed hoặc sang tháng khác.
- Chỉ hữu ích vì nó gần như mã hóa trực tiếp nhãn.
- Phải gọi một dịch vụ chậm hoặc không đáng tin để tính cho từng request.
- Không có cách tái tạo giá trị giữa huấn luyện và dự đoán.
- Là proxy không phù hợp cho một thuộc tính nhạy cảm hoặc tạo tác động bất lợi cho một nhóm.

Vì vậy, quyết định giữ một đặc trưng cần xem xét ít nhất bốn câu hỏi:

1. **Có ích không?** Nó cải thiện dự đoán hoặc hỗ trợ mục tiêu phân tích đến mức nào?
2. **Có ổn định không?** Kết quả có lặp lại qua các mẫu, thời gian và nhóm liên quan không?
3. **Có ý nghĩa và hợp lệ không?** Nó đại diện cho điều gì, có sẵn đúng thời điểm và có thể giải thích được không?
4. **Có đáng chi phí không?** Có thể tạo, kiểm tra và phục vụ nó với độ trễ, độ tin cậy và công sức chấp nhận được không?

## 2. Bốn khía cạnh cần đánh giá

| Khía cạnh | Câu hỏi chính | Bằng chứng có thể thu thập |
|---|---|---|
| **Hiệu quả** | Đặc trưng có cải thiện mục tiêu không? | Metric trên validation/test, ablation, permutation importance |
| **Ổn định** | Tác dụng có lặp lại không? | Phân bố importance qua fold/seed/thời gian, độ ổn định lựa chọn |
| **Ý nghĩa** | Giá trị có đúng ngữ nghĩa và đúng thời điểm không? | Định nghĩa nghiệp vụ, lineage, kiểm tra leakage, phân tích nhóm |
| **Chi phí** | Tạo và duy trì có khả thi không? | Thời gian tính, p95 latency, bộ nhớ, độ tươi, lỗi nguồn, công bảo trì |

Không nên cộng bốn khía cạnh thành một điểm duy nhất nếu trọng số không có cơ sở. Có thể dùng chúng như các cổng quyết định: một đặc trưng có hiệu quả cao nhưng sai thời điểm hoặc không thể tái tạo vẫn không hợp lệ.

## 3. Độ ổn định của đặc trưng có những nghĩa nào?

Từ “ổn định” thường được dùng cho nhiều hiện tượng khác nhau. Hãy nói rõ đang kiểm tra loại nào.

### 3.1. Ổn định về lựa chọn

Nếu chạy lại quy trình chọn đặc trưng trên các mẫu huấn luyện khác nhau, một đặc trưng có thường xuyên được chọn hay không?

Ví dụ, **study_minutes_7d** được chọn trong 9/10 lần resampling, còn **campaign_code** chỉ được chọn 2/10 lần. Tần suất lựa chọn cao cho thấy kết quả ít phụ thuộc vào một mẫu cụ thể hơn, nhưng không tự chứng minh đặc trưng có ý nghĩa nhân quả.

### 3.2. Ổn định về mức độ quan trọng

Một đặc trưng có thể luôn được chọn nhưng độ quan trọng thay đổi rất lớn. Cần xem phân bố importance qua các fold hoặc lần lặp:

- Trung vị và khoảng tứ phân vị.
- Độ lệch chuẩn hoặc khoảng tin cậy bootstrap.
- Tỷ lệ lần có importance dương.
- Thứ hạng trung vị và độ dao động thứ hạng.

### 3.3. Ổn định về dấu và quan hệ

Với mô hình tuyến tính, hệ số của một đặc trưng có giữ cùng dấu qua các mẫu huấn luyện không? Nếu hệ số đổi dấu thường xuyên, có thể đặc trưng phụ thuộc mạnh vào các biến tương quan hoặc cấu trúc mẫu.

Không nên chỉ so dấu hệ số nếu chưa chuẩn hóa thang đo hoặc nếu mô hình có regularization khác nhau.

### 3.4. Ổn định theo thời gian và nhóm

Một đặc trưng có thể hữu ích trong một tháng nhưng giảm tác dụng sau khi sản phẩm thay đổi; hoặc chỉ hữu ích với một loại thiết bị, khóa học hay nhóm người học.

Cần xem các cửa sổ thời gian liên tiếp, các nhóm có đủ số mẫu, tập dữ liệu có nguồn/phiên bản ứng dụng khác nhau và tác động của thay đổi hành vi lẫn quy trình ghi nhận.

### 3.5. Ổn định ngữ nghĩa và vận hành

Một cột có thể giữ nguyên tên và kiểu dữ liệu nhưng ý nghĩa đã đổi. Ví dụ, **activity_count** trước đây đếm sự kiện mở bài, sau cập nhật SDK lại đếm cả sự kiện tải nền. Độ ổn định thống kê không thể thay thế kiểm tra hợp đồng dữ liệu và định nghĩa nghiệp vụ.

## 4. Phân biệt feature importance, ý nghĩa và quan hệ nhân quả

**Feature importance** mô tả cách một đặc trưng đóng góp vào dự đoán của một mô hình, theo một định nghĩa đo lường cụ thể. Nó không phải thuộc tính cố định của cột dữ liệu.

Một đặc trưng có importance cao có thể là tín hiệu dự đoán hữu ích, proxy cho một biến khác, biến tương quan với đặc trưng quan trọng hơn, chứa thông tin rò rỉ từ tương lai hoặc chỉ phản ánh quy trình thu thập trong một giai đoạn.

Importance thấp cũng không có nghĩa đặc trưng vô dụng trong mọi mô hình. Nó có thể bổ sung thông tin cho nhóm con, cho tương tác hoặc cho một mục tiêu khác.

**Importance không chứng minh quan hệ nhân quả.** Nếu số yêu cầu hỗ trợ trong 30 ngày liên quan mạnh đến nguy cơ ngừng hoạt động, không thể kết luận việc tạo thêm yêu cầu hỗ trợ khiến học viên ngừng học. Có thể người học gặp khó khăn nên vừa tạo yêu cầu hỗ trợ vừa có nguy cơ bỏ học. Muốn kết luận nhân quả cần thiết kế nghiên cứu và giả định phù hợp, không chỉ xếp hạng đặc trưng.

## 5. Các cách đo đóng góp của đặc trưng

Không có một thước đo duy nhất phù hợp cho mọi mô hình. Nên dùng một vài cách bổ sung cho nhau.

### 5.1. Hệ số của mô hình tuyến tính

Với mô hình:

\[
\hat y=\beta_0+\sum_{j=1}^{p}\beta_jx_j,
\]

\(\beta_j\) biểu thị thay đổi dự đoán khi \(x_j\) tăng một đơn vị và các biến khác giữ nguyên, theo đặc tả mô hình.

Ưu điểm:

- Dễ truy nguyên và giải thích.
- Có thể xem dấu dương/âm.
- Nếu biến số được chuẩn hóa, hệ số giúp so sánh thang đo trong cùng mô hình hợp lý hơn.

Giới hạn:

- Hệ số phụ thuộc đơn vị đo và cách mã hóa.
- Đa cộng tuyến có thể làm hệ số lớn, nhỏ hoặc đổi dấu.
- Hệ số không đo đầy đủ quan hệ phi tuyến và tương tác.
- Với one-hot, hệ số phụ thuộc danh mục tham chiếu và cách mã hóa.

Không dùng độ lớn hệ số thô để xếp hạng các đặc trưng có đơn vị khác nhau. Chuẩn hóa cũng không giải quyết được mọi vấn đề đa cộng tuyến hoặc sai đặc tả.

### 5.2. Permutation importance

Ý tưởng: đo hiệu năng của mô hình trên tập đánh giá, sau đó xáo trộn giá trị của một đặc trưng và đo lại. Nếu hiệu năng giảm nhiều, mô hình đang phụ thuộc vào thông tin của đặc trưng đó.

Với metric dạng điểm số \(S\), một định nghĩa phổ biến:

\[
I_j=S_{\text{baseline}}-S_{\text{permuted }j}.
\]

Nếu dùng negative RMSE trong scikit-learn, giá trị importance dương nghĩa là xáo trộn làm score xấu đi, tức RMSE tăng.

Quy trình:

1. Fit mô hình trên train.
2. Đánh giá baseline trên validation hoặc test đã dành riêng.
3. Xáo trộn một cột trên tập đánh giá, giữ nguyên các cột khác.
4. Tính lại score.
5. Lặp nhiều lần để xem độ dao động do phép xáo trộn.

Ưu điểm:

- Có thể dùng với nhiều loại mô hình.
- Đánh giá trên dữ liệu chưa dùng để fit.
- Có thể đo theo metric phù hợp mục tiêu nghiệp vụ.

Hạn chế:

- Nếu hai đặc trưng tương quan mạnh, mô hình có thể dùng đặc trưng còn lại khi một cột bị xáo trộn; importance riêng lẻ của cả hai có thể thấp.
- Xáo trộn độc lập có thể tạo tổ hợp giá trị không thực tế.
- Kết quả phụ thuộc tập đánh giá, metric và số lần lặp.
- Với dữ liệu chuỗi thời gian, xáo trộn ngẫu nhiên có thể phá vỡ cấu trúc thời gian; cần thiết kế phép hoán vị theo block hoặc theo nhóm phù hợp.

### 5.3. Drop-column importance và ablation

Huấn luyện lại mô hình sau khi bỏ một đặc trưng hoặc một nhóm đặc trưng, rồi so sánh hiệu năng:

\[
\Delta_j=S_{\text{full}}-S_{\text{without }j}.
\]

Nếu score càng cao càng tốt, \(\Delta_j>0\) cho thấy mô hình đầy đủ tốt hơn mô hình đã bỏ đặc trưng \(j\).

Khác permutation importance, drop-column cho phép mô hình học lại mà không có cột đó. Cách này đo giá trị bổ sung của đặc trưng trong một quy trình huấn luyện cụ thể, nhưng tốn chi phí vì phải fit lại nhiều lần.

Nên dùng cùng split và cùng ngân sách tinh chỉnh. Nếu bỏ một cột làm thay đổi đáng kể cách tuning hoặc số chiều, cần ghi lại thiết kế so sánh.

### 5.4. Importance nội tại của mô hình cây

Một số mô hình cây cung cấp importance dựa trên mức giảm impurity/loss tại các split hoặc mức sử dụng đặc trưng trong cây. Các chỉ số này tính nhanh nhưng có thiên lệch tùy thuật toán, số giá trị khác nhau, phân bố và cấu trúc cây. Không nên xem chúng như bằng chứng độc lập; hãy đối chiếu bằng permutation importance hoặc ablation trên dữ liệu đánh giá.

### 5.5. SHAP và các phương pháp giải thích khác

SHAP phân bổ đóng góp dự đoán cho các đặc trưng theo một quy ước giá trị Shapley. Có thể dùng để giải thích một dự đoán cụ thể, quan sát xu hướng đóng góp toàn cục hoặc khám phá tương tác và nhóm mẫu có hành vi khác nhau.

Tuy nhiên, SHAP phụ thuộc mô hình, nền dữ liệu và cách xử lý tương quan giữa đặc trưng. Giá trị SHAP không chứng minh quan hệ nhân quả và không tự xác nhận đặc trưng hợp lệ về thời điểm.

## 6. Đặc trưng tương quan và cách diễn giải importance

Giả sử **study_minutes_7d** và **active_days_7d** cùng đo mức độ tham gia. Nếu hai cột tương quan mạnh:

- Mô hình có thể dùng một cột thay cho cột còn lại.
- Permutation một cột có thể không làm score giảm nhiều vì cột kia còn giữ tín hiệu.
- Hệ số tuyến tính có thể dao động hoặc đổi dấu khi thay đổi mẫu.
- Drop-column từng cột có thể cho thấy mỗi cột riêng lẻ ít giá trị, nhưng bỏ cả nhóm lại làm hiệu năng giảm mạnh.

### 6.1. Kiểm tra theo nhóm đặc trưng

Khi các cột cùng đại diện một khái niệm, hãy:

1. Định nghĩa nhóm theo ngữ nghĩa (ví dụ “mức độ hoạt động 7 ngày”).
2. Xáo trộn đồng thời cả nhóm hoặc bỏ cả nhóm.
3. So sánh với importance từng cột.
4. Kiểm tra tương quan và sự thay đổi giữa các fold.

Permutation theo nhóm giữ được phần nào quan hệ nội bộ giữa các cột trong nhóm khi xáo trộn cùng hàng, nhưng vẫn cần thiết kế sao cho không tạo bản ghi phi thực tế.

### 6.2. Không chọn đặc trưng chỉ theo thứ hạng

Hai đặc trưng có thể có importance gần nhau trong sai số đo. Nếu hạng 4 và hạng 5 đổi chỗ qua các fold, không nên kết luận một cột chắc chắn quan trọng hơn cột kia. Hãy báo khoảng biến động, nhóm tương quan và mức cải thiện thực tế.

## 7. Đo độ ổn định qua resampling

Một cách thực tế là chạy cùng quy trình trên nhiều mẫu hoặc fold:

1. Chia train thành các fold hoặc bootstrap samples.
2. Fit lại toàn bộ pipeline trên từng phần train.
3. Đo importance trên fold validation tương ứng.
4. Lưu importance, dấu, thứ hạng và metric.
5. Tổng hợp phân bố qua các lần lặp.

### 7.1. Tần suất được chọn

Nếu thuật toán chọn một tập đặc trưng \(A_b\) ở lần lặp \(b\), tần suất chọn của đặc trưng \(j\):

\[
f_j=\frac{1}{B}\sum_{b=1}^{B}
\mathbb{1}(j\in A_b).
\]

Ví dụ:

| Đặc trưng | Số lần được chọn | Tần suất |
|---|---:|---:|
| study_minutes_7d | 18/20 | 90% |
| active_days_7d | 15/20 | 75% |
| campaign_code | 6/20 | 30% |

Tần suất cao cho thấy lựa chọn lặp lại trong thiết kế resampling này. Nó không phải xác suất một đặc trưng “đúng” và phụ thuộc vào thuật toán chọn, ngưỡng, số lần lặp và cách chia mẫu.

### 7.2. Jaccard similarity giữa các tập được chọn

Với hai tập đặc trưng \(A\) và \(B\):

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

Giá trị 1 nghĩa là hai tập giống hệt; 0 nghĩa là không có phần tử chung. Có thể tính trung bình Jaccard giữa các cặp fold để xem danh sách đặc trưng có ổn định không.

### 7.3. Độ ổn định thứ hạng

Với mỗi fold, xếp hạng đặc trưng theo importance rồi so sánh thứ hạng bằng Spearman hoặc Kendall. Chỉ số gần 1 thể hiện thứ tự tương tự hơn.

Thứ hạng vẫn có thể biến động khi importance của nhiều đặc trưng gần nhau. Vì vậy cần xem cả độ lớn và khoảng bất định, không chỉ một hệ số tương quan hạng.

### 7.4. Bootstrap và khoảng bất định

Bootstrap lấy mẫu lại có hoàn lại từ tập train hoặc tập đánh giá theo thiết kế phù hợp, sau đó tính lại importance. Phân vị của các lần lặp có thể tạo khoảng bất định thực nghiệm.

Nếu dữ liệu có nhóm hoặc chuỗi thời gian, bootstrap ngẫu nhiên từng dòng có thể phá cấu trúc phụ thuộc. Hãy bootstrap theo thực thể hoặc block thời gian khi cần.

## 8. Ổn định theo thời gian và theo nhóm

Một mô hình được triển khai trong môi trường thay đổi cần được kiểm tra ngoài một lần chia ngẫu nhiên.

### 8.1. Temporal validation

Ví dụ dự đoán nguy cơ ngừng hoạt động:

- Train trên các tháng 1–4.
- Validation trên tháng 5.
- Test trên tháng 6.

Lặp lại với các cửa sổ thời gian trượt nếu có đủ dữ liệu. Tính importance và metric theo từng giai đoạn để phát hiện đặc trưng chỉ hữu ích trong một chiến dịch hoặc một phiên bản sản phẩm.

Khi nhãn có độ trễ, chỉ dùng nhãn đã đủ trưởng thành tại cutoff huấn luyện. Không để các kết quả tương lai tham gia vào target encoding hoặc feature aggregation.

### 8.2. Kiểm tra theo nhóm

Đánh giá metric và importance theo các nhóm liên quan, ví dụ loại thiết bị, trình độ khóa học, nhóm khóa học, nguồn dữ liệu, người học mới và người học hiện hữu.

Chỉ diễn giải kết quả nhóm khi có đủ mẫu và khoảng bất định hợp lý. Không nên xếp hạng nhóm dựa trên vài quan sát.

### 8.3. Tác dụng có thể thay đổi mà đặc trưng vẫn hợp lệ

Một chiến dịch quảng bá có thể khiến **referral_source** quan trọng trong một quý và ít quan trọng ở quý sau. Điều đó không nhất thiết là lỗi của đặc trưng; có thể sản phẩm hoặc quần thể đã thay đổi. Cần phân biệt lỗi dữ liệu, drift thật, thay đổi mục tiêu và nhiễu lấy mẫu.

## 9. Ý nghĩa nghiệp vụ và tính hợp lệ của đặc trưng

Trước khi giữ một cột, hãy viết một câu định nghĩa đủ rõ để người khác có thể tái tạo:

**Tên:** study_minutes_7d

- **Định nghĩa:** tổng thời lượng học hợp lệ của học viên trong 7 ngày ngay trước cutoff.
- **Đơn vị:** phút.
- **Khóa:** student_id.
- **Cửa sổ:** \([t-7\text{ ngày},t)\).
- **Nguồn:** sự kiện học đã được chuẩn hóa.
- **Điều kiện:** chỉ tính sự kiện có event_time và available_at trước cutoff theo quy tắc nghiệp vụ.
- **Giá trị thiếu:** phân biệt chưa có sự kiện với lỗi nguồn; không tự động gán 0.
- **Cập nhật:** theo lịch chạy feature pipeline.

### 9.1. Kiểm tra thời điểm khả dụng và leakage

Một đặc trưng hợp lệ phải có thể biết tại thời điểm dự đoán. Kiểm tra:

- Thời điểm sự kiện xảy ra (event_time).
- Thời điểm dữ liệu thực sự có thể truy cập (available_at hoặc ingestion time).
- Cutoff tạo prediction.
- Cửa sổ tính đặc trưng và cửa sổ xác định nhãn.

Một bản ghi có event_time trước cutoff nhưng chỉ được đồng bộ sau cutoff vẫn chưa chắc đã sẵn có tại thời điểm dự đoán. Nếu dùng nó trong train mà production không thể truy cập, kết quả đánh giá sẽ lạc quan.

### 9.2. Đặc trưng proxy

Một đặc trưng có thể dự đoán tốt vì phản ánh một thuộc tính khác. Ví dụ, số yêu cầu hỗ trợ trong 30 ngày có thể liên quan tới khó khăn truy cập hoặc chất lượng hỗ trợ. Hãy hỏi:

- Nó đại diện cho cơ chế nào?
- Có nhóm nào bị ghi nhận ticket nhiều hơn do quy trình hỗ trợ khác nhau?
- Mô hình dùng nó để hỗ trợ học viên hay để từ chối dịch vụ?
- Có biến nhạy cảm hoặc proxy nhạy cảm nào liên quan không?
- Nếu bỏ hoặc thay bằng đặc trưng khác, tác động theo nhóm ra sao?

Không tự động loại mọi proxy, nhưng phải hiểu ý nghĩa và mục đích sử dụng, đánh giá tác động và tuân theo yêu cầu nghiệp vụ/quy định liên quan.

### 9.3. Kiểm tra tính nhất quán và khả năng tái tạo

- Cùng đầu vào và cùng phiên bản phải tạo cùng giá trị trong giới hạn đã định.
- Quy tắc timezone, biên cửa sổ và xử lý sự kiện trùng phải rõ.
- Giá trị offline dùng để train phải khớp logic online.
- Có thể truy nguyên nguồn và phiên bản code đã tạo đặc trưng.

## 10. Kiểm tra độ bền trước thay đổi dữ liệu

Một đặc trưng có thể quan trọng trên dữ liệu sạch nhưng rất dễ hỏng khi dữ liệu thực tế thay đổi.

Các phép thử nên cân nhắc:

1. **Missingness:** tăng tỷ lệ thiếu theo kịch bản hợp lý, kiểm tra fallback.
2. **Unseen categories:** đưa danh mục mới vào, kiểm tra encoder và cờ OOV.
3. **Outlier:** thêm giá trị cực đoan hợp lệ hoặc lỗi để kiểm tra clipping/validation.
4. **Noise:** thay đổi nhẹ giá trị đầu vào trong giới hạn đo lường.
5. **Schema change:** thiếu cột, đổi kiểu, đổi tên hoặc thêm cột ngoài hợp đồng.
6. **Source failure:** mô phỏng nguồn chậm, không khả dụng hoặc đến muộn.
7. **Temporal drift:** kiểm tra trên cửa sổ thời gian mới.

Không phải lúc nào cũng nên yêu cầu dự đoán bất biến khi đầu vào thay đổi. Mục tiêu là xác định thay đổi nào phải làm kết quả thay đổi, thay đổi nào phải được cảnh báo và thay đổi nào cần fallback an toàn.

## 11. Theo dõi drift của đặc trưng

Sau triển khai, phân phối đặc trưng có thể khác train. Một số tín hiệu:

- Tỷ lệ missing tăng.
- Giá trị ngoài miền hợp lý xuất hiện.
- Tần suất danh mục mới tăng.
- Mean, median, quantile hoặc độ lệch chuẩn thay đổi.
- Tỷ lệ giá trị 0 hoặc giá trị mặc định thay đổi bất thường.
- Độ trễ và độ tươi của nguồn tăng.

### 11.1. Population Stability Index (PSI)

PSI thường được dùng để so sánh tỷ trọng giữa phân phối tham chiếu và phân phối hiện tại:

\[
PSI=\sum_{k=1}^{K}(p_k-q_k)
\ln\left(\frac{p_k}{q_k}\right),
\]

trong đó \(p_k\) là tỷ lệ ở bin \(k\) của phân phối tham chiếu và \(q_k\) là tỷ lệ ở bin tương ứng của phân phối hiện tại.

Với biến số, cần định nghĩa bin nhất quán; với biến phân loại, có thể so sánh tỷ lệ danh mục và nhóm unknown. Khi tỷ lệ bằng 0, cần quy tắc smoothing để tránh log không xác định.

PSI là chỉ số cảnh báo thực hành, không phải kiểm định thống kê phổ quát và không chỉ ra nguyên nhân drift. Ngưỡng cảnh báo phải được hiệu chỉnh theo cỡ mẫu, đặc trưng và hậu quả nghiệp vụ; không nên áp dụng một ngưỡng cứng cho mọi cột.

### 11.2. Theo dõi khi nhãn đến muộn

Nếu nhãn chỉ có sau 7 hoặc 30 ngày, không thể lập tức tính metric chất lượng dự đoán cho mọi request mới. Trong thời gian chờ, theo dõi drift đầu vào, missingness và OOV, tỷ lệ lỗi tạo đặc trưng, độ trễ/độ tươi và phân phối score dự đoán.

Khi nhãn trưởng thành, bổ sung metric, calibration và phân tích sai số theo nhóm. Drift đầu vào không đồng nghĩa hiệu năng chắc chắn giảm; đó là tín hiệu cần điều tra.

## 12. Đo chi phí tạo và phục vụ đặc trưng

Chi phí không chỉ là thời gian chạy một hàm Python. Cần xem toàn bộ vòng đời:

| Thành phần | Câu hỏi cần đo |
|---|---|
| Thu thập | Nguồn có ổn định, có giới hạn truy cập hoặc chi phí theo request không? |
| Tính toán offline | Thời gian batch, CPU/GPU, bộ nhớ, chi phí lưu kết quả |
| Tính toán online | Latency p50/p95/p99, throughput, timeout và lỗi |
| Lưu trữ | Dung lượng theo thực thể và thời gian lưu |
| Truy xuất | Số lần đọc, join, cache hit, độ trễ phụ thuộc |
| Độ tươi | Giá trị chậm bao lâu so với sự kiện thực |
| Bảo trì | Số nguồn phụ thuộc, schema, kiểm thử và người sở hữu |
| Khả năng phục hồi | Fallback khi nguồn lỗi, backfill và tái tạo lịch sử |

### 12.1. Chi phí offline và online khác nhau

Một đặc trưng tổng hợp từ lịch sử 30 ngày có thể tính trước theo batch và lưu trong feature store. Nhưng nếu request cần gọi nhiều dịch vụ để tính lại tại chỗ, latency có thể cao và dễ lỗi.

Ngược lại, một phép tính số học đơn giản từ dữ liệu đã có trong request có thể rẻ hơn khi tính online.

Đừng chuyển toàn bộ đặc trưng sang tính trước hoặc tính trực tuyến theo một quy tắc chung. Hãy dựa trên yêu cầu độ tươi, độ trễ, dung lượng và khả năng tái tạo.

### 12.2. Đo latency đúng cách

Khi benchmark:

- Chạy warm-up trước khi đo.
- Đo nhiều lần trên batch có kích thước giống production.
- Ghi p50, p95, p99 thay vì chỉ ghi trung bình.
- Đo cả thời gian truy xuất nguồn và biến đổi dữ liệu.
- Thử tải đồng thời phù hợp với throughput dự kiến.
- Ghi phiên bản phần cứng, runtime, cache và kích thước dữ liệu.

Latency trung bình thấp không bảo đảm p99 đáp ứng SLA. Một đặc trưng phụ thuộc dịch vụ bên ngoài có thể làm tăng tail latency đáng kể.

### 12.3. Chi phí bảo trì

Đặc trưng càng có nhiều nguồn phụ thuộc, logic join và quy tắc ngoại lệ thì càng tốn công:

- Theo dõi schema và thay đổi API.
- Xử lý sự kiện đến muộn/trùng.
- Backfill lịch sử.
- Đồng bộ logic offline/online.
- Điều tra khi giá trị sai.
- Quản lý quyền truy cập và dữ liệu nhạy cảm.

Một đặc trưng cải thiện metric rất nhỏ nhưng thêm nhiều phụ thuộc vận hành có thể không đáng giữ.

## 13. Đánh giá lợi ích so với chi phí

Không nên quyết định bằng một ngưỡng importance hoặc một con số latency đơn lẻ. Hãy ghi rõ lợi ích, chi phí và rủi ro:

| Tiêu chí | Đặc trưng A: study_minutes_7d | Đặc trưng B: external_engagement_score |
|---|---|---|
| Cải thiện validation | Ổn định qua nhiều fold | Cao ở một giai đoạn |
| Ý nghĩa | Rõ, dựa trên log học | Phụ thuộc công thức bên thứ ba |
| Độ tươi | Cập nhật theo batch mỗi giờ | Có thể trễ vài giờ |
| Latency online | Đọc từ feature store | Gọi dịch vụ ngoài |
| Độ tin cậy | Có fallback và lineage | Có timeout và thay đổi schema |
| Bảo trì | Một nguồn nội bộ | Nhiều phụ thuộc và hợp đồng API |

Đây là ví dụ định tính, không phải kết quả benchmark. Nếu B chỉ cải thiện rất ít và không ổn định, chi phí/rủi ro có thể vượt lợi ích. Nếu B mang lại cải thiện lớn, ổn định và có SLA rõ, vẫn có thể đáng đầu tư.

Một cách biểu diễn quyết định:

- **Giữ:** có lợi ích đo được, ý nghĩa hợp lệ, ổn định đủ cho mục tiêu và chi phí đáp ứng SLA.
- **Thử nghiệm thêm:** tín hiệu có vẻ hữu ích nhưng khoảng bất định lớn, nhóm dữ liệu nhỏ hoặc chi phí chưa đo đủ.
- **Thiết kế lại:** ý nghĩa đúng nhưng tính toán quá đắt; có thể cache, tổng hợp trước hoặc giảm độ chi tiết.
- **Loại:** leakage, sai thời điểm, không tái tạo được hoặc không có lợi ích đủ bù chi phí/rủi ro.

## 14. Thiết kế quy trình đánh giá có thể tái lập

Một quy trình thực tế:

1. **Định nghĩa mục tiêu:** xác định target, prediction cutoff, đơn vị mẫu và metric chính.
2. **Viết hợp đồng đặc trưng:** công thức, nguồn, đơn vị, cửa sổ, thời điểm khả dụng, xử lý missing và owner.
3. **Tạo baseline:** huấn luyện với nhóm đặc trưng nền tảng đã được xác minh.
4. **Thêm theo nhóm:** mỗi lần thêm một đặc trưng hoặc một nhóm có lý do rõ.
5. **Đánh giá đúng split:** random split chỉ khi mẫu độc lập phù hợp; nếu không dùng time/group split.
6. **Đo importance:** permutation, ablation hoặc phương pháp giải thích phù hợp trên dữ liệu đánh giá.
7. **Lặp lại:** nhiều fold, seed, bootstrap hoặc cửa sổ thời gian.
8. **Kiểm tra ý nghĩa:** leakage, proxy, nguồn, khả dụng, chất lượng và hành vi theo nhóm.
9. **Benchmark chi phí:** tính toán, truy xuất, latency, memory, freshness và bảo trì.
10. **Ghi quyết định:** giữ/thử thêm/thiết kế lại/loại, kèm bằng chứng và điều kiện xem xét lại.

Không dùng test cuối để lặp đi lặp lại việc chọn đặc trưng. Có thể dùng validation/cross-validation để lựa chọn; test giữ lại cho đánh giá cuối theo kế hoạch.

## 15. Thực hành Python với scikit-learn

Ví dụ minh họa cách đo hiệu năng và importance cho bài toán dự đoán điểm học tập. Dữ liệu đầu vào được giả định đã có các cột:

- Số: study_minutes_7d, completed_lessons_7d, late_submissions_30d.
- Phân loại: device_type, course_level, referral_source.
- Mục tiêu: final_score.

### 15.1. Xây dựng pipeline

~~~python
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "study_minutes_7d",
    "completed_lessons_7d",
    "late_submissions_30d",
]

categorical_features = [
    "device_type",
    "course_level",
    "referral_source",
]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="constant",
        fill_value="__MISSING__",
    )),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])

model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("regressor", Ridge(alpha=1.0)),
])
~~~

Pipeline giúp imputer, scaler và encoder chỉ học tham số từ phần train trong mỗi lần fit. Trong dự án thật, phải xác định split phù hợp với thời gian và thực thể; không mặc định chia ngẫu nhiên.

### 15.2. Đánh giá permutation importance trên validation

~~~python
import pandas as pd

from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error

# X_train, X_valid là DataFrame; y_train, y_valid là Series.
model.fit(X_train, y_train)

pred = model.predict(X_valid)
rmse = mean_squared_error(y_valid, pred) ** 0.5
print("MAE:", mean_absolute_error(y_valid, pred))
print("RMSE:", rmse)

result = permutation_importance(
    model,
    X_valid,
    y_valid,
    scoring="neg_root_mean_squared_error",
    n_repeats=30,
    random_state=42,
)

importance = pd.DataFrame({
    "feature": X_valid.columns,
    "importance_mean": result.importances_mean,
    "importance_std": result.importances_std,
}).sort_values("importance_mean", ascending=False)

print(importance)
~~~

permutation_importance nhận dữ liệu thô đầu vào của pipeline, nên kết quả ở đây ứng với các cột ban đầu, không phải từng cột one-hot sau biến đổi.

Kết quả importance dương cho negative RMSE nghĩa là xáo trộn cột làm RMSE tăng. Giá trị gần 0 hoặc âm cần được xem trong bối cảnh nhiễu, tương quan và kích thước validation; không tự động xóa cột.

### 15.3. Đo độ ổn định importance qua các fold

Đoạn mã sau fit lại pipeline ở từng fold và tính permutation importance trên fold validation. Dùng KFold chỉ khi các dòng đủ độc lập và kịch bản triển khai cho phép split ngẫu nhiên; dữ liệu nhóm hoặc thời gian cần splitter phù hợp.

~~~python
import pandas as pd

from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.model_selection import KFold

splitter = KFold(n_splits=5, shuffle=True, random_state=42)
fold_importances = []

for fold_id, (train_idx, valid_idx) in enumerate(
    splitter.split(X_train, y_train),
    start=1,
):
    fold_model = clone(model)
    X_fold_train = X_train.iloc[train_idx]
    X_fold_valid = X_train.iloc[valid_idx]
    y_fold_train = y_train.iloc[train_idx]
    y_fold_valid = y_train.iloc[valid_idx]

    fold_model.fit(X_fold_train, y_fold_train)
    fold_result = permutation_importance(
        fold_model,
        X_fold_valid,
        y_fold_valid,
        scoring="neg_root_mean_squared_error",
        n_repeats=15,
        random_state=fold_id,
    )

    fold_importances.append(pd.Series(
        fold_result.importances_mean,
        index=X_train.columns,
        name=fold_id,
    ))

importance_by_fold = pd.DataFrame(fold_importances)
ranks_by_fold = importance_by_fold.rank(
    axis=1,
    ascending=False,
    method="average",
)

stability_summary = pd.DataFrame({
    "mean_importance": importance_by_fold.mean(),
    "std_importance": importance_by_fold.std(),
    "positive_fold_rate": (importance_by_fold > 0).mean(),
    "median_rank": ranks_by_fold.median(),
    "rank_iqr": (
        ranks_by_fold.quantile(0.75)
        - ranks_by_fold.quantile(0.25)
    ),
}).sort_values("mean_importance", ascending=False)

print(stability_summary)
~~~

positive_fold_rate là tỷ lệ fold có importance dương; rank_iqr mô tả độ dao động thứ hạng. Đây là tóm tắt thực nghiệm của thiết kế fold đang dùng, không phải xác suất đặc trưng có ích trong mọi quần thể.

### 15.4. Ablation: so sánh khi bỏ một nhóm đặc trưng

~~~python
from sklearn.base import clone
from sklearn.model_selection import cross_val_score, KFold

cv = KFold(n_splits=5, shuffle=True, random_state=42)

full_scores = cross_val_score(
    clone(model),
    X_train,
    y_train,
    cv=cv,
    scoring="neg_root_mean_squared_error",
)

features_without_device = [
    col for col in X_train.columns if col != "device_type"
]

reduced_scores = cross_val_score(
    clone(model),
    X_train[features_without_device],
    y_train,
    cv=cv,
    scoring="neg_root_mean_squared_error",
)

# Score cao hơn (ít âm hơn) nghĩa là RMSE thấp hơn.
score_gain = full_scores.mean() - reduced_scores.mean()
print("Full mean score:", full_scores.mean())
print("Without device_type:", reduced_scores.mean())
print("Difference:", score_gain)
~~~

Trong ví dụ này, cùng một splitter và seed tạo cùng các fold cho hai mô hình. Nếu dùng time split hoặc group split, phải dùng cùng chính sách chia cho cả hai. Nên báo cả trung bình và độ phân tán qua fold, không chỉ một hiệu số.

### 15.5. Đo thời gian tạo đặc trưng

Nếu có hàm build_features tạo đặc trưng từ batch dữ liệu thô, có thể đo thời gian nhiều lần:

~~~python
from time import perf_counter
import numpy as np

durations_ms = []

# raw_batch có kích thước gần với batch production.
for _ in range(5):  # warm-up
    _ = build_features(raw_batch)

for _ in range(30):
    start = perf_counter()
    engineered_batch = build_features(raw_batch)
    elapsed_ms = (perf_counter() - start) * 1000
    durations_ms.append(elapsed_ms)

print("p50 ms:", np.percentile(durations_ms, 50))
print("p95 ms:", np.percentile(durations_ms, 95))
print("p99 ms:", np.percentile(durations_ms, 99))
~~~

Đây chỉ đo thời gian của hàm trong tiến trình hiện tại. Nếu build_features gọi database hoặc dịch vụ ngoài, cần benchmark cả đường đi thực tế dưới tải, bao gồm timeout, retry, cache và truy xuất nguồn.

## 16. Theo dõi đặc trưng sau triển khai

Mỗi đặc trưng quan trọng nên có tên, định nghĩa, đơn vị, owner, nguồn dữ liệu, lineage, cửa sổ thời gian, thời điểm khả dụng, tỷ lệ missing/unknown/lỗi, lịch cập nhật, độ tươi kỳ vọng, phiên bản logic tính toán và cảnh báo khi schema/phân phối/latency thay đổi.

Ví dụ dashboard vận hành:

| Chỉ số | Ý nghĩa |
|---|---|
| Missing rate | Tỷ lệ bản ghi không có giá trị |
| OOV rate | Tỷ lệ danh mục chưa từng thấy |
| Freshness lag | Độ trễ từ sự kiện đến lúc feature sẵn sàng |
| p95 computation latency | Thời gian tạo/truy xuất ở phân vị 95 |
| Null/invalid rate theo nguồn | Phát hiện lỗi ingestion hoặc join |
| PSI/quantile shift | Tín hiệu phân phối thay đổi |
| Delayed model metric | Hiệu năng sau khi nhãn đã trưởng thành |

Không nên cảnh báo chỉ dựa vào một lần dao động nhỏ. Dùng baseline theo mùa vụ, cỡ mẫu và mức độ quan trọng của đặc trưng; đặt owner và quy trình điều tra rõ ràng.

## 17. Bảng quyết định giữ, sửa hoặc loại đặc trưng

| Quan sát | Hướng xử lý có thể cân nhắc |
|---|---|
Importance cao, ổn định, đúng thời điểm, chi phí thấp | Giữ và đưa vào pipeline có giám sát |
Importance cao nhưng chỉ xuất hiện ở một giai đoạn | Điều tra drift, chiến dịch hoặc thay đổi nguồn |
Importance thấp riêng lẻ nhưng nhóm tương quan quan trọng | Đánh giá theo nhóm, tránh loại từng cột máy móc |
Importance cao nhưng có dấu hiệu leakage | Loại hoặc định nghĩa lại cửa sổ/thời điểm |
Ý nghĩa tốt nhưng latency cao | Cache, tính trước, giảm độ chi tiết hoặc tối ưu nguồn |
Nhiều missing/OOV sau triển khai | Sửa hợp đồng dữ liệu, fallback và cảnh báo |
Chỉ hữu ích trên nhóm nhỏ | Đánh giá mục tiêu, cỡ mẫu và tác động theo nhóm |
Không rõ owner hoặc không tái tạo được | Hoàn thiện lineage/hợp đồng trước khi phát hành |

Quyết định cần ghi cả điều kiện xem xét lại. Một đặc trưng có thể hợp lệ hôm nay nhưng trở nên không cần thiết khi sản phẩm, nguồn hoặc mục tiêu thay đổi.

## 18. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
Chọn theo một lần chia train/test | Dễ bị ảnh hưởng bởi mẫu ngẫu nhiên | Resampling hoặc validation theo thời gian/nhóm |
Đồng nhất importance với ý nghĩa | Mô hình có thể khai thác proxy hoặc leakage | Kiểm tra định nghĩa, nguồn và cutoff |
Đồng nhất importance với nhân quả | Dẫn tới kết luận sai về tác động | Dùng thiết kế nghiên cứu nhân quả khi cần |
Chỉ xem hệ số thô | Khác đơn vị và đa cộng tuyến làm sai thứ hạng | Chuẩn hóa phù hợp và kiểm tra độ ổn định |
Permutation từng cột tương quan | Đánh giá thấp tín hiệu chia sẻ | Permutation/drop-column theo nhóm |
Chỉ xem importance toàn cục | Che giấu khác biệt theo nhóm | Báo cáo nhóm và khoảng bất định |
Benchmark một lần, không warm-up | Latency không đại diện | Lặp nhiều lần, báo p50/p95/p99 |
Chỉ đo hàm tính toán | Bỏ qua truy xuất và dịch vụ ngoài | Đo end-to-end dưới tải |
Không kiểm tra offline/online parity | Train và production dùng hai giá trị khác nhau | Point-in-time join, kiểm thử parity |
Không giám sát drift | Đặc trưng có thể âm thầm mất ý nghĩa | Theo dõi phân phối, freshness và metric |
Giữ đặc trưng chỉ vì đã đầu tư xây dựng | Chi phí chìm chi phối quyết định | Đánh giá lại bằng lợi ích hiện tại |

## 19. Bài tập thực hành

### Bài tập 1 — Đánh giá độ ổn định

Một mô hình được chạy qua 10 lần resampling. Kết quả chọn đặc trưng:

| Đặc trưng | Số lần được chọn | Importance trung vị |
|---|---:|---:|
| study_minutes_7d | 9 | 0,035 |
| active_days_7d | 8 | 0,030 |
| campaign_code | 3 | 0,004 |
| support_ticket_count_30d | 7 | 0,012 |

1. Đặc trưng nào có dấu hiệu ổn định hơn về lựa chọn?
2. Có thể kết luận study_minutes_7d chắc chắn tốt hơn active_days_7d không? Vì sao?
3. Bạn cần thêm những bằng chứng nào trước khi giữ campaign_code?

### Bài tập 2 — Permutation importance và tương quan

Hai đặc trưng study_minutes_7d và active_days_7d tương quan mạnh. Khi permutation riêng lẻ, cả hai đều có importance thấp. Khi permutation cùng nhóm, score giảm rõ.

1. Giải thích hiện tượng.
2. Đề xuất cách báo cáo importance.
3. Vì sao không nên xóa cả hai chỉ dựa vào kết quả permutation riêng lẻ?

### Bài tập 3 — Kiểm tra ý nghĩa và leakage

Một đặc trưng lessons_completed_until_end_of_course có importance rất cao trong mô hình dự đoán nguy cơ ngừng hoạt động tại đầu tuần. Giá trị này được tổng hợp sau khi khóa học kết thúc.

1. Đặc trưng có hợp lệ tại cutoff không?
2. Vì sao importance cao không làm nó hợp lệ?
3. Đề xuất một định nghĩa lại phù hợp hơn cho thời điểm dự đoán.

### Bài tập 4 — Lợi ích và chi phí

Đặc trưng A cải thiện RMSE validation 0,8% qua nhiều fold, được tính từ dữ liệu nội bộ trong batch. Đặc trưng B cải thiện 1,0% trong một giai đoạn nhưng cần gọi dịch vụ ngoài, p95 latency tăng 180 ms và thỉnh thoảng timeout.

1. Những dữ kiện nào còn thiếu để so sánh công bằng?
2. Đề xuất các hướng tối ưu cho đặc trưng B.
3. Khi nào nên giữ A làm baseline và tạm hoãn B?

### Bài tập 5 — Thiết kế giám sát

Một feature device_type có ba danh mục trong train. Sau triển khai, một danh mục mới smart_tv tăng dần; đồng thời tỷ lệ missing tăng từ 1% lên 12%.

1. Nêu các chỉ số cần theo dõi.
2. Phân biệt unknown với missing.
3. Đề xuất quy trình điều tra và fallback.
4. Vì sao drift đầu vào chưa đủ để kết luận mô hình đã giảm chất lượng?

## 20. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

study_minutes_7d được chọn 9/10 lần và có importance trung vị cao nhất; nó có dấu hiệu ổn định hơn trong thiết kế resampling này. Tuy vậy, chưa thể kết luận chắc chắn tốt hơn active_days_7d: hai giá trị gần nhau, có thể tương quan và cần xem phân bố importance, khoảng bất định, thứ hạng qua fold và ablation theo nhóm. Với campaign_code, cần kiểm tra nguồn, thời điểm, khả năng leakage, độ ổn định theo thời gian và tác động theo nhóm.

### Đáp án Bài tập 2

Hai đặc trưng chia sẻ thông tin nên mô hình có thể dùng cột còn lại khi một cột bị xáo trộn. Permutation riêng lẻ làm giảm score ít, trong khi xáo trộn cả nhóm phá hủy phần thông tin chung. Báo cáo cả importance riêng và importance nhóm, đồng thời mô tả tương quan. Không nên xóa cả hai khi nhóm đặc trưng có đóng góp đáng kể và mục tiêu vẫn cần thông tin đó.

### Đáp án Bài tập 3

Đặc trưng không hợp lệ vì chỉ được tổng hợp sau thời điểm dự đoán ở đầu tuần. Importance cao có thể do nó chứa thông tin tương lai gần như trực tiếp về kết quả. Có thể thay bằng lessons_completed_before_cutoff chỉ đếm bài hoàn thành trước cutoff, với điều kiện sự kiện đã sẵn có tại thời điểm đó.

### Đáp án Bài tập 4

Cần biết độ phân tán cải thiện qua fold/thời gian, cỡ mẫu, metric và ngưỡng nghiệp vụ, SLA của dịch vụ ngoài, tỷ lệ lỗi, chi phí và tính khả dụng. Có thể cache, tính trước theo batch, giảm số lần gọi, thêm timeout/fallback hoặc thay bằng tín hiệu nội bộ. Nếu A ổn định, đúng thời điểm, rẻ và tái tạo được, có thể giữ A làm baseline trong khi B được tối ưu và đánh giá thêm.

### Đáp án Bài tập 5

Theo dõi tỷ lệ missing, OOV, tần suất từng danh mục, schema, freshness, lỗi nguồn, latency và metric sau khi nhãn trưởng thành. smart_tv là unknown vì chưa có trong vocabulary train; missing là không có giá trị. Điều tra phiên bản ứng dụng, nguồn mới và quy trình ghi nhận; dùng chính sách unknown riêng, giữ cờ missing và fallback an toàn đã kiểm thử. Drift đầu vào chỉ cho thấy phân phối thay đổi; hiệu năng có thể vẫn ổn hoặc thay đổi theo hướng khác, cần nhãn thực tế và đánh giá phù hợp để xác nhận.

## 21. Checklist trước khi phát hành đặc trưng

- [ ] Có định nghĩa, đơn vị, nguồn, owner và phiên bản.
- [ ] Có cutoff, cửa sổ và thời điểm khả dụng rõ ràng.
- [ ] Đã kiểm tra leakage, proxy và các giả định nghiệp vụ.
- [ ] Đã đo đóng góp bằng metric phù hợp trên dữ liệu đánh giá.
- [ ] Đã kiểm tra importance qua fold, seed, nhóm hoặc thời gian.
- [ ] Đã kiểm tra tương quan và importance theo nhóm khi cần.
- [ ] Đã thử missing, unknown, outlier, drift và lỗi nguồn.
- [ ] Đã đo chi phí offline, online, latency phân vị, memory và freshness.
- [ ] Đã kiểm tra parity giữa giá trị train và production.
- [ ] Có giám sát, fallback, cảnh báo và người chịu trách nhiệm.
- [ ] Có ghi quyết định giữ, sửa, thử thêm hoặc loại cùng bằng chứng.

**Một đặc trưng đáng giữ khi nó cung cấp thông tin hợp lệ và có ích trong kịch bản thật, kết quả đủ ổn định, đồng thời có thể tạo và duy trì với chi phí chấp nhận được.** Importance giúp hiểu mô hình đang dùng tín hiệu nào; resampling và kiểm tra theo thời gian cho biết tín hiệu có lặp lại không; hợp đồng dữ liệu và kiểm tra cutoff xác nhận ý nghĩa; benchmark và monitoring cho biết đặc trưng có vận hành được lâu dài không. Kết hợp các bằng chứng này giúp lựa chọn đặc trưng có cơ sở hơn và giảm rủi ro khi đưa mô hình vào sử dụng.
