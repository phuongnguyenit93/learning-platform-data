# Partial dependence plot và giả định khi các đặc trưng tương quan

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Khi một mô hình đã được huấn luyện, ta cần hiểu nó phản ứng thế nào khi một đặc trưng thay đổi. Partial dependence plot (PDP) là công cụ giúp mô tả xu hướng trung bình mà mô hình đã học, kể cả với những mô hình phi tuyến như random forest hay gradient boosting.

Tuy nhiên, PDP có một giả định ngầm quan trọng: khi thay một feature để tính dự đoán, các feature còn lại được giữ theo những hàng dữ liệu tham chiếu ban đầu. Nếu các feature có tương quan mạnh, phép thay thế này có thể tạo ra những tổ hợp không tồn tại hoặc rất hiếm trong dữ liệu thật. Khi đó đường PDP vẫn là kết quả tính toán hợp lệ của mô hình, nhưng có thể mô tả phản ứng trên những vùng dữ liệu thiếu hỗ trợ và dẫn đến diễn giải sai.

Bài học này trình bày định nghĩa PDP, cách chọn tập tham chiếu và lưới giá trị, mối liên hệ với ICE, giới hạn của PDP một chiều và hai chiều, cùng các lựa chọn như accumulated local effects (ALE). Ta cũng thực hành bằng scikit-learn và xây dựng quy trình kiểm tra tương quan trước khi đưa ra kết luận.

Sau bài học, bạn có thể:

1. Giải thích PDP đang trung bình hóa dự đoán theo cách nào.
2. Phân biệt PDP với kỳ vọng có điều kiện và hiệu ứng nhân quả.
3. Nhận biết tổ hợp feature phi thực tế do tương quan.
4. Đọc PDP cùng ICE để phát hiện khác biệt giữa các mẫu.
5. Dùng PDP hai chiều để khảo sát tương tác và nhận ra giới hạn của nó.
6. Giải thích vì sao ALE thường phù hợp hơn khi feature tương quan.
7. Tạo PDP bằng scikit-learn và lựa chọn grid/background phù hợp.
8. Báo cáo kết quả giải thích cùng vùng dữ liệu có hỗ trợ và các giới hạn.

## 1. PDP trả lời câu hỏi gì?

### 1.1. Từ dự đoán của mô hình đến xu hướng trung bình

Giả sử mô hình đã học hàm dự đoán:

\[
\hat f(x_1,x_2,\ldots,x_p).
\]

Ta muốn tìm hiểu mô hình phản ứng thế nào với một đặc trưng \(X_j\), chẳng hạn tuổi, số năm kinh nghiệm hoặc diện tích nhà. PDP thay giá trị của \(X_j\) bằng một giá trị cố định \(z\) cho từng hàng trong tập tham chiếu, giữ các feature còn lại của hàng đó, tính dự đoán rồi lấy trung bình.

PDP trả lời câu hỏi:

**Nếu đặt feature đang xét lần lượt ở các giá trị khác nhau trong dữ liệu tham chiếu, dự đoán trung bình của mô hình thay đổi ra sao?**

Đây là mô tả hành vi của mô hình, không phải bằng chứng rằng can thiệp vào feature ngoài đời sẽ tạo ra thay đổi tương ứng.

### 1.2. Ví dụ trực quan

Giả sử mô hình dự đoán giá nhà từ diện tích, vị trí, số phòng ngủ và tuổi căn nhà. PDP của diện tích cho thấy dự đoán trung bình tăng khi diện tích tăng. Điều đó cho biết mô hình đã học một xu hướng trung bình như vậy trên tập tham chiếu.

Nhưng nếu nhà có diện tích lớn thường cũng nằm ở khu vực khác, hoặc có số phòng nhiều hơn, việc tăng diện tích trong phép tính PDP trong khi giữ nguyên vị trí và số phòng có thể tạo ra những căn nhà hiếm gặp. Khi đó phần đường cong ở diện tích rất lớn có thể phản ánh phản ứng của mô hình trên các tổ hợp thiếu thực tế.

### 1.3. PDP là global explanation

PDP thường được xem là một giải thích toàn cục vì nó tổng hợp dự đoán trên nhiều mẫu. Nó hữu ích để:

- Xem chiều hướng chung mô hình đã học.
- Phát hiện quan hệ phi tuyến hoặc vùng bão hòa.
- So sánh xu hướng dự đoán giữa các feature.
- Khảo sát tương tác khi dùng PDP hai chiều.

PDP có thể che giấu các nhóm mẫu phản ứng khác nhau. Vì vậy, nên kết hợp với ICE, phân tích theo nhóm và hiểu biết về phân phối dữ liệu.

## 2. Định nghĩa toán học của PDP

### 2.1. Chia feature thành hai nhóm

Gọi \(S\) là tập feature đang quan tâm và \(C\) là tập feature còn lại. Với PDP một feature, \(S=\{j\}\). Ta ký hiệu:

- \(x_S\): giá trị của feature đang khảo sát.
- \(x_C\): các feature còn lại.
- \(\hat f(x_S,x_C)\): đầu ra mô hình khi ghép hai phần này.

PDP của feature \(S\) tại giá trị \(z_S\):

\[
PD_S(z_S)=
\mathbb{E}_{X_C}\left[\hat f(z_S,X_C)\right].
\]

Kỳ vọng được lấy theo phân phối biên của các feature còn lại trong quần thể tham chiếu.

### 2.2. Ước lượng bằng dữ liệu hữu hạn

Với tập tham chiếu có \(n\) hàng, PDP thường được ước lượng bằng:

\[
\widehat{PD}_S(z_S)=
\frac{1}{n}\sum_{i=1}^{n}
\hat f(z_S,x_C^{(i)}).
\]

Mỗi hàng đóng góp một dự đoán. Feature đang xét được thay bằng \(z_S\); các feature khác lấy từ hàng thứ i. Sau đó ta lấy trung bình.

Với PDP một chiều, đồ thị vẽ \(\widehat{PD}_S(z)\) theo các giá trị z trên một grid. Với PDP hai chiều, z là một cặp giá trị.

### 2.3. Tập tham chiếu ảnh hưởng đến kết quả

Kỳ vọng trong PDP không tồn tại độc lập với quần thể được chọn. Nếu dùng dữ liệu train, đồ thị mô tả trung bình theo phân phối feature của train. Nếu dùng một nhóm khách hàng mục tiêu khác, đồ thị có thể đổi.

Do đó, khi báo cáo PDP cần ghi:

- Tập tham chiếu được dùng.
- Khoảng thời gian và nhóm mẫu.
- Số hàng tham chiếu.
- Cách lấy mẫu nếu không dùng toàn bộ dữ liệu.
- Cách xử lý missing và category.

Hai PDP của cùng một model nhưng dùng hai tập tham chiếu khác nhau có thể khác nhau mà không có lỗi tính toán.

## 3. Cách xây dựng PDP

### 3.1. Chọn feature cần khảo sát

Ưu tiên feature:

- Có ý nghĩa nghiệp vụ rõ.
- Được dùng trong mô hình và có dữ liệu đủ tốt.
- Có phạm vi giá trị được quan sát đủ rộng.
- Có giả thuyết cụ thể về quan hệ với dự đoán.

Không chọn feature chỉ vì nó có tương quan cao với target hoặc vì đồ thị trông thú vị. PDP giải thích hành vi của mô hình, nên cần hiểu mô hình đã nhận feature đó như thế nào.

### 3.2. Chọn grid giá trị

Grid là các giá trị z mà ta lần lượt gán cho feature đang khảo sát. Có thể dùng:

- Một dãy đều trong khoảng phân vị, chẳng hạn percentile 5 đến 95.
- Các quantile của dữ liệu.
- Các mức hợp lệ theo nghiệp vụ.
- Các category hợp lệ nếu feature là phân loại.

Không nên kéo grid quá xa vùng dữ liệu đã quan sát. Một đường PDP ở vùng feature gần như không có mẫu có thể chủ yếu phản ánh ngoại suy của mô hình.

### 3.3. Chọn số điểm grid

Grid quá thưa có thể bỏ lỡ biến động; grid quá dày tạo đồ thị mượt giả tạo và tốn thời gian tính toán. Chọn số điểm đủ để thể hiện dạng quan hệ, sau đó kiểm tra độ nhạy khi thay đổi grid.

Với feature liên tục, khoảng 20–50 điểm thường đủ cho đồ thị khám phá ban đầu, nhưng số điểm phù hợp phụ thuộc kích thước dữ liệu, độ phức tạp mô hình và độ mịn cần thiết.

### 3.4. PDP cho feature phân loại

Với feature phân loại, PDP tính trung bình dự đoán khi thay feature bằng từng category. Cần:

- Dùng đúng category đã biết khi fit.
- Quy định rõ cách xử lý category chưa từng thấy.
- Không coi mã số category như biến liên tục nếu thứ tự số không có ý nghĩa.
- Kiểm tra support của từng category trong tập tham chiếu.

Một category có rất ít mẫu có thể tạo trung bình không ổn định.

### 3.5. Đầu ra được vẽ là gì?

Với hồi quy, PDP thường hiển thị giá trị dự đoán theo đơn vị target.

Với phân loại, cần xác định đang vẽ:

- Xác suất của lớp nào.
- Decision function hoặc logit.
- Một lớp cụ thể trong bài toán đa lớp.

Đường PDP của xác suất không giống đường PDP của logit. Khi giải thích, hãy ghi rõ đầu ra và lớp được chọn. PDP không trực tiếp biểu diễn xác suất một mẫu cụ thể.

## 4. Giả định và vấn đề khi feature tương quan

### 4.1. Phép thay thế có thể tạo tổ hợp không thực tế

Trong công thức thực nghiệm, khi đặt \(X_j=z\), ta ghép z với các giá trị \(x_C^{(i)}\) từ các hàng gốc. Nếu \(X_j\) tương quan với feature khác, cặp giá trị mới có thể hiếm hoặc không thể xảy ra.

Ví dụ:

- Tuổi và số năm kinh nghiệm thường có quan hệ.
- Diện tích nhà và số phòng ngủ có quan hệ.
- Công suất động cơ và mức tiêu thụ nhiên liệu có thể liên hệ.
- Giá sản phẩm và phân khúc sản phẩm thường không độc lập.

PDP có thể tạo ra một người 22 tuổi với 35 năm kinh nghiệm, hoặc căn hộ diện tích rất nhỏ nhưng có số phòng ngủ cực lớn, dù những tổ hợp đó không có trong dữ liệu thực tế.

### 4.2. Mô hình phải dự đoán ngoài vùng hỗ trợ dữ liệu

Khi tổ hợp feature thiếu thực tế, mô hình vẫn trả về một con số. Nhưng con số đó có thể là ngoại suy hoặc kết quả của cách chia không gian mà mô hình chưa được học đủ.

PDP lấy trung bình cả các dự đoán như vậy. Một đường cong trơn không bảo đảm rằng các tổ hợp dùng để tính trung bình có ý nghĩa thực tế.

### 4.3. Tương quan không làm PDP sai về mặt phép tính

PDP vẫn tính đúng đại lượng đã định nghĩa: trung bình dự đoán khi thay feature đang xét và giữ các feature còn lại theo phân phối biên của tập tham chiếu.

Vấn đề nằm ở cách diễn giải. Khi feature tương quan, đại lượng này có thể đặt mô hình vào vùng dữ liệu thưa hoặc không có hỗ trợ. Vì vậy, không nên diễn giải PDP như phản ứng trung bình của các cá thể thực tế có feature đó ở giá trị z.

### 4.4. PDP khác kỳ vọng có điều kiện

Một đại lượng khác là:

\[
\mathbb{E}[\hat f(X)\mid X_S=z_S].
\]

Đại lượng này lấy trung bình dự đoán trong các mẫu thực tế có feature \(X_S\) gần z, do đó phân phối của các feature còn lại vẫn phụ thuộc vào \(X_S\).

Trong khi đó, PDP thay \(X_S\) bằng z rồi lấy các feature còn lại theo phân phối biên. Khi các feature tương quan, hai đại lượng có thể khác nhau đáng kể.

Kỳ vọng có điều kiện mô tả dự đoán trung bình của nhóm quan sát tại z; PDP mô tả phản ứng của hàm mô hình dưới phép thay thế feature. Đây là hai câu hỏi khác nhau.

### 4.5. PDP không phải hiệu ứng nhân quả

PDP không tự kiểm soát confounding, selection bias hoặc cơ chế sinh dữ liệu. Việc thay feature trong đầu vào mô hình không tương đương với một can thiệp thực tế.

Không kết luận “tăng feature X sẽ làm outcome tăng” chỉ từ PDP. Cách diễn đạt phù hợp là “trong mô hình đã fit và trên tập tham chiếu này, dự đoán trung bình thay đổi theo X như đường PDP”.

Muốn đưa ra kết luận nhân quả cần thiết kế và giả định nhân quả riêng, không thể suy ra từ PDP đơn thuần.

## 5. Đọc PDP cùng phân phối dữ liệu

### 5.1. Hiển thị histogram hoặc rug plot

Một PDP nên được đọc cùng phân phối feature:

- Histogram cho biết vùng nào có nhiều mẫu.
- Rug plot cho thấy vị trí quan sát.
- Quantile hoặc support count cho biết độ dày dữ liệu.
- Scatterplot hai feature cho thấy vùng kết hợp có dữ liệu.

Đường PDP ở vùng dày dữ liệu thường có hỗ trợ tốt hơn vùng thưa. Nhưng support của riêng feature chưa đủ khi có tương quan; cần xem phân phối kết hợp.

### 5.2. Kiểm tra tương quan

Có thể dùng:

- Pearson correlation cho quan hệ tuyến tính.
- Spearman correlation cho quan hệ đơn điệu dựa trên thứ hạng.
- Scatterplot và density plot để thấy quan hệ phi tuyến.
- Bảng chéo cho hai feature phân loại.
- Kiến thức miền để nhận ra ràng buộc không thể hiện rõ bằng hệ số tương quan.

Hệ số tương quan gần 0 không chứng minh hai feature độc lập. Quan hệ phi tuyến hoặc nhiều nhánh có thể không được phản ánh bằng Pearson.

### 5.3. Kiểm tra vùng hỗ trợ của cặp feature

Với PDP hai feature, vẽ scatterplot hoặc density của cặp đó. So sánh grid mà PDP sử dụng với vùng có dữ liệu.

Nếu nhiều ô grid nằm xa vùng quan sát, cần:

- Thu hẹp grid.
- Đánh dấu vùng thiếu support.
- Tránh diễn giải các ô đó.
- Xem ALE hoặc phân tích theo vùng dữ liệu có hỗ trợ.

Thu hẹp grid chỉ giảm một phần vấn đề; không bảo đảm mọi tổ hợp còn lại đều thực tế.

### 5.4. Giới hạn grid theo phân vị

Chọn percentile 5–95 có thể tránh các cực trị đơn biến. Tuy nhiên, với hai feature tương quan, một cặp nằm trong khoảng phân vị của từng feature vẫn có thể là tổ hợp hiếm. Vì vậy, cần xem joint support chứ không chỉ biên từng cột.

## 6. ICE: Individual Conditional Expectation

### 6.1. Định nghĩa

ICE giữ các feature còn lại của từng mẫu cố định và vẽ dự đoán của chính mẫu đó khi feature đang xét thay đổi:

\[
ICE_i(z)=\hat f(z,x_C^{(i)}).
\]

Mỗi mẫu tạo một đường ICE. PDP là trung bình các đường ICE trên cùng tập tham chiếu:

\[
\widehat{PD}(z)=\frac{1}{n}\sum_{i=1}^{n}ICE_i(z).
\]

Do đó, ICE cho thấy phân phối phản ứng cá thể mà PDP đã gộp thành một đường trung bình.

### 6.2. Khi nào ICE hữu ích?

ICE giúp phát hiện:

- Các nhóm có xu hướng khác nhau.
- Tương tác giữa feature đang xét và feature khác.
- Một số mẫu có phản ứng ngược chiều với trung bình.
- Đường PDP phẳng do các xu hướng cá thể triệt tiêu nhau.

Nếu tất cả đường ICE gần song song, quan hệ có thể tương đối đồng nhất trên các mẫu được chọn. Nếu đường tách nhánh hoặc giao nhau, có thể có tương tác hoặc khác biệt nhóm.

### 6.3. Centered ICE

Centered ICE (c-ICE) trừ giá trị dự đoán tại một điểm tham chiếu của từng mẫu:

\[
cICE_i(z)=ICE_i(z)-ICE_i(z_0).
\]

Nhờ đó, ta tập trung vào thay đổi dự đoán thay vì khác biệt mức nền giữa các mẫu. Cần ghi rõ z0 được chọn như thế nào.

### 6.4. ICE cũng chịu ảnh hưởng của tương quan

ICE vẫn thay feature đang xét trong khi giữ các feature khác cố định. Vì thế, ICE cũng có thể tạo ra tổ hợp không thực tế nếu các feature tương quan.

ICE giúp nhìn thấy độ dị biệt giữa mẫu, nhưng không tự khắc phục vấn đề thiếu support. Hãy đọc ICE cùng phân phối dữ liệu và giới hạn vùng diễn giải.

## 7. PDP hai chiều và tương tác

### 7.1. Công thức

Với hai feature \(X_j\) và \(X_k\):

\[
PD_{j,k}(z_j,z_k)=
\mathbb{E}_{X_C}
[\hat f(z_j,z_k,X_C)].
\]

Đồ thị thường dùng heatmap hoặc contour để biểu diễn dự đoán trung bình trên lưới hai chiều.

### 7.2. Tìm tương tác

Nếu ảnh hưởng của feature j thay đổi theo giá trị feature k, PDP hai chiều có thể thể hiện vùng tương tác. Ví dụ, mô hình có thể dự đoán lợi ích của kinh nghiệm tăng nhanh ở nhóm có trình độ học vấn nhất định.

Tuy nhiên, cần phân biệt tương tác trong hàm dự đoán với tương tác nhân quả ngoài đời.

### 7.3. Tương quan làm PDP hai chiều khó diễn giải hơn

Với hai feature tương quan, lưới hình chữ nhật có thể chứa nhiều cặp giá trị không xuất hiện trong dữ liệu. Ví dụ tuổi thấp đi cùng kinh nghiệm rất cao.

Một heatmap đầy màu sắc không có nghĩa mọi ô đều có bằng chứng dữ liệu. Hãy phủ scatterplot hoặc contour mật độ lên vùng PDP, hoặc đánh dấu vùng ngoài support.

### 7.4. Không nên đọc chi tiết các ô trống dữ liệu

Khi không có mẫu gần một ô grid, màu của ô đó phản ánh dự đoán của mô hình trên một tổ hợp ít được quan sát. Không nên dùng nó để kết luận về hành vi nhóm thực tế.

## 8. ALE: Accumulated Local Effects

### 8.1. Ý tưởng

Accumulated Local Effects (ALE) khảo sát thay đổi dự đoán cục bộ trong các khoảng feature nơi có dữ liệu, rồi tích lũy các thay đổi đó. Thay vì thay feature trên toàn bộ mẫu cho mọi giá trị grid, ALE ước lượng hiệu ứng trong các vùng lân cận có quan sát.

Với feature liên tục, quy trình khái quát:

1. Chia feature thành các bin theo quantile hoặc cách phù hợp.
2. Với mẫu nằm trong mỗi bin, tính chênh lệch dự đoán khi thay feature từ biên dưới lên biên trên của bin, giữ feature khác như quan sát.
3. Lấy trung bình chênh lệch trong bin.
4. Cộng dồn các hiệu ứng cục bộ qua các bin.
5. Center kết quả để có mức trung bình bằng 0 theo quy ước.

### 8.2. Vì sao ALE thường hữu ích khi feature tương quan?

ALE dùng những thay đổi nhỏ quanh vùng có dữ liệu, nên thường giảm việc đánh giá mô hình trên các tổ hợp feature xa vùng quan sát. Đây là lý do ALE thường được ưu tiên khi PDP có nguy cơ ngoại suy do tương quan.

ALE không loại bỏ mọi vấn đề. Kết quả vẫn phụ thuộc số bin, số mẫu trong mỗi bin, cách xử lý missing và độ ổn định của mô hình.

### 8.3. PDP và ALE trả lời câu hỏi khác nhau

| Phương pháp | Cách tính khái quát | Điểm mạnh | Hạn chế |
|---|---|---|---|
| PDP | Thay feature tại mọi mẫu rồi lấy trung bình | Dễ hiểu, trực tiếp mô tả phản ứng trung bình của model | Có thể tạo tổ hợp ngoài support |
| ICE | Một đường dự đoán cho mỗi mẫu khi thay feature | Thấy khác biệt cá thể và tương tác | Nhiều đường khó đọc; vẫn có vấn đề support |
| ALE | Tích lũy thay đổi cục bộ trong vùng có dữ liệu | Thường ít ngoại suy hơn khi feature tương quan | Nhạy với bin và support cục bộ |

Không có phương pháp nào thay thế hoàn toàn phương pháp khác. Có thể dùng PDP để có cái nhìn tổng quát, ICE để kiểm tra dị biệt và ALE để đối chiếu khi tương quan mạnh.

## 9. Cách diễn giải PDP theo loại mô hình và đầu ra

### 9.1. Mô hình tuyến tính

Với mô hình tuyến tính không có biến đổi hoặc tương tác:

\[
\hat f(x)=\beta_0+\sum_j\beta_jx_j,
\]

PDP theo feature j có dạng đường thẳng với hệ số góc \(\beta_j\), nếu đầu ra được xem trên thang dự đoán tuyến tính.

Với logistic regression, PDP của xác suất có thể cong dù logit là tuyến tính theo feature, vì hàm sigmoid biến đổi logit thành xác suất.

### 9.2. Mô hình cây và ensemble

Random forest và gradient boosting có thể tạo PDP dạng bậc thang hoặc phi tuyến. Đường PDP phản ánh trung bình dự đoán của các cây, không phải hệ số tác động của feature.

Với mô hình cây, một số thư viện có thể tính PDP hiệu quả bằng recursion. Phương pháp brute force tổng quát hơn nhưng cần nhiều lần dự đoán. Kết quả và hỗ trợ tùy thuộc estimator và API.

### 9.3. Phân loại

Khi vẽ PDP cho phân loại, hãy chỉ rõ lớp cần giải thích. Nếu dùng xác suất lớp positive, các giá trị PDP nằm trong khoảng 0–1; nhưng trung bình xác suất không phải xác suất một cá thể đại diện.

Với bài toán đa lớp, xác suất các lớp có tổng bằng 1 tại mỗi tổ hợp đầu vào. Khi vẽ một lớp, thay đổi của lớp đó có liên hệ với các lớp còn lại.

### 9.4. Thang đầu ra và calibration

Nếu mô hình xuất xác suất chưa calibrated, PDP trên xác suất vẫn mô tả đầu ra mô hình nhưng không bảo đảm xác suất khớp tần suất thực tế. Nếu cần giải thích rủi ro, cần kiểm tra calibration riêng.

Không trộn đồ thị trên thang logit với đồ thị trên thang xác suất khi so sánh mô hình.

## 10. Thực hành Python với scikit-learn

### 10.1. Tạo dữ liệu có tương quan

Ví dụ tạo dữ liệu giả lập trong đó tuổi và số năm kinh nghiệm tương quan. Mục tiêu là minh họa vấn đề support, không phải mô hình hóa một quan hệ xã hội thực tế:

```python
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n_samples = 2500

age = rng.uniform(20, 60, size=n_samples)
experience = np.clip(
    age - 22 + rng.normal(0, 4, size=n_samples),
    0,
    None,
)
education_years = rng.choice(
    [12, 16, 18, 20],
    size=n_samples,
    p=[0.25, 0.45, 0.20, 0.10],
)

income = (
    18000
    + 1700 * experience
    + 900 * education_years
    + rng.normal(0, 9000, size=n_samples)
)

X = pd.DataFrame({
    "age": age,
    "experience": experience,
    "education_years": education_years,
    "income": income,
})

y = (
    20000
    + 1200 * experience
    + 500 * education_years
    + 0.015 * income
    + rng.normal(0, 5000, size=n_samples)
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=7,
)

model = RandomForestRegressor(
    n_estimators=250,
    min_samples_leaf=5,
    random_state=11,
    n_jobs=-1,
)
model.fit(X_train, y_train)
```

Ở dữ liệu này, age và experience có quan hệ rõ rệt. Khi PDP đặt age ở mức thấp nhưng giữ experience của các mẫu lớn tuổi, nó có thể tạo tổ hợp thiếu thực tế.

### 10.2. Kiểm tra tương quan và vùng quan sát

```python
correlation = X_train[
    ["age", "experience"]
].corr(method="spearman")

print(correlation)

print(
    X_train[["age", "experience"]]
    .quantile([0.01, 0.05, 0.50, 0.95, 0.99])
)
```

Hệ số Spearman cho biết xu hướng đơn điệu. Tiếp tục xem scatterplot để biết các tổ hợp thực tế và độ dày dữ liệu; một con số tương quan không thể thay thế kiểm tra joint support.

### 10.3. Vẽ PDP và ICE một chiều

```python
import matplotlib.pyplot as plt
from sklearn.inspection import PartialDependenceDisplay

fig, ax = plt.subplots(figsize=(10, 5))

PartialDependenceDisplay.from_estimator(
    model,
    X_train,
    features=["age", "experience"],
    kind="both",
    method="brute",
    grid_resolution=30,
    percentiles=(0.05, 0.95),
    subsample=250,
    random_state=42,
    ax=ax,
)

plt.tight_layout()
plt.show()
```

PDP là đường trung bình; ICE là các đường cá thể mảnh. Đồ thị cho phép xem mức độ khác nhau giữa các mẫu. Tuy vậy, ICE vẫn thay một feature trong khi giữ feature còn lại cố định, nên không loại bỏ vấn đề tổ hợp phi thực tế.

### 10.4. Vẽ PDP hai chiều

```python
fig, ax = plt.subplots(figsize=(8, 6))

PartialDependenceDisplay.from_estimator(
    model,
    X_train,
    features=[("age", "experience")],
    kind="average",
    method="brute",
    grid_resolution=25,
    percentiles=(0.05, 0.95),
    ax=ax,
)

plt.tight_layout()
plt.show()
```

Đây là PDP hai chiều của dự đoán trung bình. Cần đặt cạnh scatterplot của age và experience để nhận ra vùng grid có ít hoặc không có dữ liệu.

### 10.5. Hiển thị joint support

```python
fig, ax = plt.subplots(figsize=(7, 5))

ax.scatter(
    X_train["age"],
    X_train["experience"],
    alpha=0.25,
    s=12,
)
ax.set_xlabel("Age")
ax.set_ylabel("Experience")
ax.set_title("Observed feature combinations")

plt.tight_layout()
plt.show()
```

Đối chiếu biểu đồ scatter với grid PDP hai chiều. Những vùng xa đám mây điểm là vùng cần thận trọng khi diễn giải.

### 10.6. Kiểm tra độ nhạy với tập tham chiếu

Có thể tính PDP trên hai tập tham chiếu đại diện khác nhau để xem kết quả phụ thuộc phân phối nền đến mức nào. Ví dụ, so sánh toàn bộ train với một nhóm con đã được xác định trước theo nghiệp vụ. Hai đồ thị khác nhau không nhất thiết là lỗi; chúng mô tả hai quần thể tham chiếu khác nhau.

Không chọn nhóm tham chiếu sau khi xem đồ thị chỉ để tạo ra kết luận mong muốn. Ghi rõ cách chọn nhóm và số mẫu.

## 11. Quy trình đọc và báo cáo PDP

### 11.1. Trước khi vẽ

1. Xác định câu hỏi cần giải thích.
2. Chọn feature và đầu ra mô hình cần vẽ.
3. Chọn tập tham chiếu đại diện cho quần thể mục tiêu.
4. Kiểm tra chất lượng, đơn vị, missing và phạm vi feature.
5. Kiểm tra tương quan và joint support với các feature liên quan.
6. Chọn grid nằm trong vùng có dữ liệu và hợp lệ theo nghiệp vụ.

### 11.2. Khi đọc đồ thị

Hãy hỏi:

- Xu hướng tăng, giảm, bão hòa hay phi tuyến?
- Có vùng nào đường cong thay đổi đột ngột?
- Có ít dữ liệu ở vùng đó không?
- ICE có đồng nhất với PDP hay có nhiều nhóm?
- Feature tương quan có tạo tổ hợp không thực tế không?
- PDP một chiều có che giấu tương tác không?
- Kết quả có ổn định khi đổi tập tham chiếu hoặc grid không?

### 11.3. Khi báo cáo

Một báo cáo tốt nên ghi:

- Tên model và phiên bản.
- Feature và đơn vị.
- Đầu ra được giải thích (target, probability của lớp nào hoặc logit).
- Tập tham chiếu, thời gian và số mẫu.
- Grid và percentile.
- Mức tương quan hoặc biểu đồ joint support liên quan.
- PDP, ICE hoặc ALE được dùng.
- Vùng ngoài support không được diễn giải.
- Giới hạn: đây là giải thích hành vi mô hình, không phải hiệu ứng nhân quả.

### 11.4. Cách diễn đạt kết luận

Nên viết:

“Trên tập tham chiếu gồm các mẫu thuộc giai đoạn X, PDP cho thấy dự đoán trung bình của mô hình tăng khi feature A tăng trong vùng quan sát. A có tương quan với B, vì vậy các giá trị ở phần biên được diễn giải thận trọng; ICE cho thấy phản ứng khác nhau giữa các mẫu.”

Tránh viết:

“Tăng A sẽ làm kết quả thực tế tăng.”

Câu thứ hai đưa ra kết luận nhân quả mà PDP không chứng minh được.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Coi PDP là hiệu ứng nhân quả | Diễn giải quá mức quan hệ của mô hình | Ghi rõ đây là model response |
| Bỏ qua tương quan feature | Tạo tổ hợp phi thực tế | Kiểm tra joint support |
| Chỉ xem histogram từng feature | Bỏ lỡ vùng kết hợp không có dữ liệu | Xem scatter/density hai chiều |
| Dùng grid quá rộng | Diễn giải ngoại suy | Giới hạn theo support và nghiệp vụ |
| Chỉ xem PDP trung bình | Che giấu nhóm có phản ứng khác nhau | Xem ICE và slice |
| Cho rằng ICE sửa được correlation | Vẫn tạo tổ hợp không thực tế | Dùng ICE cùng support, cân nhắc ALE |
| Dùng PDP hai chiều mà không kiểm tra mật độ | Đọc màu ở vùng không có mẫu | Overlay joint distribution |
| So sánh hai PDP dùng background khác nhau | Nhầm khác biệt quần thể với khác biệt mô hình | Ghi và chuẩn hóa reference set |
| Không ghi thang đầu ra | Nhầm xác suất với logit hoặc target | Nêu rõ output và class |
| Xem ALE là giải pháp hoàn hảo | Bỏ qua bin và support cục bộ | Kiểm tra số mẫu từng bin |
| Dùng Pearson để kết luận độc lập | Bỏ sót quan hệ phi tuyến | Kết hợp scatter, rank và kiến thức miền |
| Đọc quá chi tiết vùng feature hiếm | Kết luận thiếu bằng chứng | Báo support và giới hạn diễn giải |

## 13. Bài tập tự luyện

**Bài 1 — Công thức PDP.** Viết công thức ước lượng PDP thực nghiệm cho một feature và giải thích ý nghĩa từng thành phần.

**Bài 2 — Tương quan.** Một mô hình dự đoán thu nhập từ tuổi và số năm kinh nghiệm. Hai feature tương quan dương mạnh. Vì sao PDP của tuổi có thể tạo tổ hợp không thực tế?

**Bài 3 — PDP và kỳ vọng có điều kiện.** Phân biệt \(\mathbb{E}[\hat f(z,X_C)]\) với \(\mathbb{E}[\hat f(X)\mid X_j=z]\).

**Bài 4 — Nhân quả.** Một PDP tăng đều theo feature chi tiêu. Có thể kết luận tăng chi tiêu sẽ làm outcome tăng không? Giải thích.

**Bài 5 — ICE.** Nếu các đường ICE có độ dốc rất khác nhau, điều đó gợi ý điều gì? PDP trung bình có thể che giấu điều gì?

**Bài 6 — PDP hai chiều.** Vì sao heatmap PDP của tuổi và kinh nghiệm có thể có các ô không đáng tin dù cả hai giá trị đều nằm trong percentile 5–95?

**Bài 7 — ALE.** Nêu cơ chế giúp ALE thường giảm ngoại suy khi feature tương quan và một giới hạn của ALE.

**Bài 8 — Tập tham chiếu.** Hai nhóm khách hàng có phân phối feature khác nhau. Vì sao PDP tính trên hai nhóm có thể khác nhau dù dùng cùng một model?

**Bài 9 — Grid.** Một feature có 99% mẫu nằm trong khoảng 0–10 nhưng grid PDP kéo đến 100. Cần kiểm tra và điều chỉnh gì?

**Bài 10 — Báo cáo.** Liệt kê thông tin tối thiểu cần có để một PDP có thể được diễn giải và tái kiểm tra.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. \(\widehat{PD}_j(z)=\frac{1}{n}\sum_i\hat f(z,x_{-j}^{(i)})\). z là giá trị gán cho feature j; các feature còn lại lấy từ hàng i; sau đó lấy trung bình dự đoán.
2. Khi đặt tuổi thấp nhưng giữ số năm kinh nghiệm của người lớn tuổi, phép thay thế tạo tổ hợp hiếm hoặc bất khả thi. Mô hình vẫn dự đoán nhưng vùng đó thiếu support.
3. PDP thay feature bằng z và lấy feature còn lại theo phân phối biên; kỳ vọng có điều kiện lấy các mẫu thực tế có feature gần z, nên phân phối feature còn lại vẫn phụ thuộc z.
4. Không. PDP chỉ mô tả dự đoán của mô hình; không kiểm soát confounding và không mô phỏng can thiệp nhân quả.
5. Các mẫu phản ứng khác nhau hoặc có tương tác. Trung bình PDP có thể làm các xu hướng đối nghịch triệt tiêu nhau.
6. Percentile chỉ giới hạn từng feature riêng. Một cặp tuổi–kinh nghiệm trong percentile của cả hai vẫn có thể nằm ngoài phân phối kết hợp.
7. ALE tích lũy thay đổi dự đoán cục bộ trong các bin có dữ liệu, giảm việc ghép feature ở khoảng cách xa; kết quả vẫn nhạy với bin và support cục bộ.
8. PDP lấy kỳ vọng theo phân phối feature còn lại của tập tham chiếu. Hai nhóm có phân phối khác nhau nên trung bình dự đoán có thể khác.
9. Kiểm tra đơn vị, outlier và support; giới hạn grid vào vùng có dữ liệu và hợp lệ theo nghiệp vụ; đánh dấu vùng không đủ support.
10. Model/version, feature/đơn vị, output/class, reference population, số mẫu, thời gian, grid/percentile, tương quan/joint support, phương pháp giải thích và giới hạn nhân quả.

</details>

## 14. Tổng kết

PDP mô tả dự đoán trung bình của mô hình khi lần lượt thay feature đang xét và giữ các feature còn lại theo các hàng của tập tham chiếu. Nó hữu ích để hiểu xu hướng toàn cục, nhưng kết quả phụ thuộc quần thể tham chiếu, grid và thang đầu ra.

Khi feature tương quan, phép thay thế có thể tạo tổ hợp không có trong dữ liệu. PDP vẫn tính đúng đại lượng đã định nghĩa, nhưng mô hình có thể đang dự đoán ngoài vùng được hỗ trợ. PDP khác kỳ vọng có điều kiện và không phải hiệu ứng nhân quả. ICE giúp thấy khác biệt giữa các mẫu; PDP hai chiều giúp khảo sát tương tác nhưng cần kiểm tra joint support; ALE thường giảm ngoại suy bằng cách tích lũy thay đổi cục bộ trong vùng có dữ liệu.

Trước khi kết luận, hãy kiểm tra phân phối và tương quan, đọc PDP cùng ICE hoặc ALE, giới hạn vùng diễn giải, ghi rõ tập tham chiếu và đầu ra được vẽ. Một giải thích tốt không chỉ mô tả đường cong mà còn nêu rõ vùng dữ liệu hỗ trợ, giả định và giới hạn của kết luận.
