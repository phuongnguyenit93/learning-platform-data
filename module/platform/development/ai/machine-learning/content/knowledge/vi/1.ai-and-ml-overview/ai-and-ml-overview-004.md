# Phân biệt dự đoán, giải thích, tối ưu quyết định và suy luận nhân quả

Trong AI và học máy (Machine Learning – ML), một bộ dữ liệu có thể được sử dụng để trả lời nhiều loại câu hỏi. Tuy nhiên, **dự đoán điều gì sẽ xảy ra**, **giải thích vì sao mô hình đưa ra kết quả**, **chọn hành động tốt nhất** và **xác định tác động của một hành động** là bốn bài toán khác nhau. Mỗi bài toán đòi hỏi mục tiêu, giả định, phương pháp và cách đánh giá riêng.

Bài học thuộc chương **Tổng quan AI và ML** của module **AI_MACHINE_LEARNING**. Nó đặt nền tảng cho việc chuyển một vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện mục tiêu thực sự của một yêu cầu nghiệp vụ trước khi chọn thuật toán.
2. Phân biệt đầu ra và tiêu chí đánh giá của bốn nhóm bài toán: dự đoán, giải thích, tối ưu quyết định, suy luận nhân quả.
3. Giải thích tại sao tương quan, tầm quan trọng của đặc trưng hoặc độ chính xác dự đoán không tự chứng minh quan hệ nhân quả.
4. Mô tả cách kết hợp mô hình dự đoán, ước lượng hiệu quả can thiệp và tối ưu hóa để hỗ trợ ra quyết định.
5. Nhận ra những rủi ro như rò rỉ dữ liệu, sai lệch lựa chọn, nhiễu và đánh giá sai mục tiêu.

## 2. Một tình huống, bốn câu hỏi

Giả sử một nền tảng học trực tuyến muốn giảm tình trạng học viên bỏ dở khóa học. Nền tảng có dữ liệu trước thời điểm ra quyết định: số buổi đăng nhập, số bài đã hoàn thành, kết quả kiểm tra ban đầu, thời gian học và lịch sử liên hệ hỗ trợ.

Đội vận hành đề xuất gửi lời mời tư vấn học tập cho những học viên cần giúp đỡ. Cùng một bối cảnh có thể dẫn tới bốn câu hỏi:

| Loại bài toán | Câu hỏi điển hình | Đầu ra mong muốn |
| --- | --- | --- |
| **Dự đoán (prediction)** | Học viên nào có nguy cơ bỏ học trong 30 ngày tới? | Xác suất hoặc nhãn dự đoán cho từng học viên. |
| **Giải thích (explanation)** | Những thông tin nào khiến mô hình đánh giá một học viên là có rủi ro cao? | Mối liên hệ, mức đóng góp của đặc trưng, quy tắc hoặc lập luận có thể kiểm tra. |
| **Tối ưu quyết định (decision optimization)** | Với kinh phí hỗ trợ có hạn, nên liên hệ ai để đạt kết quả tốt nhất? | Một phương án hành động thỏa ràng buộc và tối ưu theo mục tiêu đã chọn. |
| **Suy luận nhân quả (causal inference)** | Việc tư vấn có thực sự làm giảm xác suất bỏ học không, và giảm bao nhiêu? | Ước lượng tác động của can thiệp cùng giả định và mức bất định. |

Các câu hỏi liên quan nhưng không tương đương. Mô hình dự báo nguy cơ có thể rất chính xác mà vẫn không biết học viên nào **sẽ được lợi nhiều nhất** từ tư vấn. Một biến có thể giúp mô hình dự đoán tốt mà việc chủ động thay đổi biến đó không tạo ra kết quả mong muốn.

## 3. Dự đoán: Điều gì có khả năng xảy ra?

### 3.1. Phát biểu bài toán

Dự đoán sử dụng những thông tin đã biết để ước lượng một kết quả chưa biết hoặc chưa xảy ra. Với bài toán bỏ học, quy ước:

- \(X\): các đặc trưng có sẵn ở thời điểm dự đoán, chẳng hạn tần suất truy cập và tiến độ học.
- \(Y=1\): học viên bỏ học trong 30 ngày tiếp theo; \(Y=0\): không bỏ học trong khoảng đó.
- \(\hat p(x)\): xác suất bỏ học do mô hình ước lượng cho học viên có đặc trưng \(x\).

\[
\hat p(x) \approx P(Y=1\mid X=x)
\]

Ví dụ, \(\hat p(x)=0{,}70\) có nghĩa mô hình ước lượng **nguy cơ là 70%** đối với học viên có dữ liệu tương ứng, dưới điều kiện dữ liệu và quy trình hiện tại. Nó không khẳng định chắc chắn người đó sẽ bỏ học, cũng không cho biết tư vấn sẽ giúp được bao nhiêu.

Dự đoán có thể là:

- **Phân loại:** có/không bỏ học, giao dịch gian lận/không gian lận.
- **Hồi quy:** doanh thu tháng tới, thời gian hoàn tất một tác vụ.
- **Dự báo chuỗi thời gian:** lượng truy cập trong tuần tiếp theo.
- **Xếp hạng:** sắp thứ tự các trường hợp theo nguy cơ hoặc mức độ liên quan.

Một số phương pháp ML cổ điển phù hợp gồm hồi quy logistic, hồi quy tuyến tính, cây quyết định, random forest và gradient boosting. Chọn mô hình phụ thuộc dữ liệu, tiêu chí đánh giá, nhu cầu giải thích và chi phí triển khai; không có thuật toán tốt nhất cho mọi trường hợp.

### 3.2. Dữ liệu phải phản ánh thời điểm sử dụng thực tế

Nếu hệ thống đưa ra dự đoán vào ngày thứ 7 của khóa học, chỉ được đưa vào mô hình thông tin thực sự có trước hoặc tại ngày thứ 7. Điểm tổng kết cuối khóa, trạng thái bỏ học của tháng sau hoặc ghi chú hỗ trợ phát sinh sau ngày dự đoán là **thông tin từ tương lai**.

Dùng thông tin tương lai khi huấn luyện hoặc đánh giá gây **rò rỉ dữ liệu (data leakage)**: điểm số thử nghiệm có thể rất cao nhưng mô hình không sử dụng được trong vận hành.

Quy trình cơ bản:

1. Xác định thời điểm dự đoán, đơn vị quan sát và định nghĩa nhãn \(Y\).
2. Chỉ tạo đặc trưng từ thông tin tồn tại trước thời điểm đó.
3. Chia dữ liệu huấn luyện, kiểm tra và đánh giá theo cách phản ánh tình huống triển khai; với dữ liệu có trật tự thời gian, ưu tiên đánh giá trên giai đoạn đến sau.
4. Huấn luyện và so sánh với một mô hình nền đơn giản.
5. Kiểm tra hiệu năng trên dữ liệu chưa thấy, độ hiệu chuẩn xác suất và sai số ở các nhóm đáng quan tâm.
6. Theo dõi sự thay đổi dữ liệu và hiệu năng sau triển khai.

### 3.3. Đánh giá dự đoán

Không nên chỉ hỏi “mô hình đúng bao nhiêu phần trăm?”. Với bài toán bỏ học hiếm gặp, dự đoán “không ai bỏ học” có thể đạt accuracy cao nhưng không giúp đội hỗ trợ tìm đúng người.

| Tiêu chí | Khi nào hữu ích? | Điều chưa được bảo đảm |
| --- | --- | --- |
| Precision, recall, F1 | Cần lựa chọn trường hợp để kiểm tra hoặc can thiệp. | Không cho biết can thiệp có hiệu quả không. |
| ROC-AUC, PR-AUC | Cần đánh giá khả năng xếp hạng giữa các mức rủi ro; PR-AUC hữu ích khi lớp dương hiếm. | Không chứng minh xác suất dự đoán đã được hiệu chuẩn. |
| Log loss, Brier score, hiệu chuẩn | Cần sử dụng xác suất dự đoán trong tính toán chi phí/lợi ích. | Không tự biến xác suất thành tác động nhân quả. |
| Đánh giá trên tập thời gian hoặc nhóm mới | Cần kiểm tra khả năng khái quát hóa. | Không bảo đảm mô hình giữ nguyên chất lượng mãi về sau. |

**Kết luận của bài toán dự đoán:** “Học viên A được ước lượng có nguy cơ bỏ học cao.” Chưa được suy ra: “Gửi tư vấn cho A chắc chắn giảm nguy cơ” hoặc “A là người đáng ưu tiên nhất”.

## 4. Giải thích: Mô hình dựa vào điều gì, và hiện tượng có quan hệ ra sao?

Từ “giải thích” trong AI/ML thường chỉ ít nhất ba mức độ:

1. **Mô tả dữ liệu:** Nhóm học viên bỏ học thường có những đặc điểm nào? Ví dụ, họ có trung vị số buổi đăng nhập thấp hơn.
2. **Giải thích mô hình:** Vì sao mô hình gán xác suất 0,70 cho học viên A? Các đặc trưng nào đóng góp lớn vào đầu ra dự đoán?
3. **Giải thích cơ chế:** Điều gì thực sự làm thay đổi hành vi học tập? Đây là câu hỏi có sắc thái nhân quả và cần bằng chứng mạnh hơn.

Trong hai mức đầu, ta chủ yếu tìm hiểu **mối liên hệ** và hành vi của mô hình. Mức thứ ba cần thiết kế và giả định nhân quả; sẽ được phân tích ở phần 6.

### 4.1. Các cách giải thích mô hình

- **Hệ số của mô hình tuyến tính/logistic:** cho biết hướng và cường độ liên hệ trong cấu trúc mô hình khi các biến khác được giữ cố định, trên thang đo của mô hình. Diễn giải phụ thuộc cách mã hóa, đơn vị, tính tương quan giữa các đặc trưng và giả định mô hình.
- **Luật của cây quyết định:** cho biết chuỗi điều kiện dẫn đến một dự đoán, dễ lần theo cho một trường hợp cụ thể.
- **Permutation importance:** đo mức giảm hiệu năng khi xáo trộn một đặc trưng trên tập đánh giá; đặc trưng có tương quan mạnh có thể khiến cách đo khó diễn giải.
- **SHAP hoặc phương pháp giải thích cục bộ:** phân bổ mức đóng góp của đặc trưng đối với một đầu ra dự đoán theo quy tắc của phương pháp và cấu hình nền tham chiếu.

Giả sử mô hình cho biết học viên A có nguy cơ bỏ học cao một phần vì **số lần đăng nhập thấp**. Diễn giải hợp lệ là: “Mô hình sử dụng số lần đăng nhập thấp như một tín hiệu liên quan đến nguy cơ.” Diễn giải vượt quá bằng chứng là: “Ép A đăng nhập thêm năm lần sẽ làm nguy cơ bỏ học giảm.”

Lý do: ít đăng nhập có thể chỉ là **biểu hiện** của nguyên nhân khác, chẳng hạn thiếu thời gian, khó tiếp cận thiết bị hoặc giảm động lực. Tăng số lần mở ứng dụng một cách máy móc không nhất thiết giải quyết được các nguyên nhân đó.

### 4.2. Cần kiểm tra chất lượng lời giải thích

Một lời giải thích hữu ích phải trả lời đúng đối tượng: **một dự đoán cụ thể**, **toàn bộ mô hình** hay **một hiện tượng trong dữ liệu**. Nó cũng cần:

- Phản ánh trung thực hành vi của mô hình, không chỉ tạo câu chuyện nghe hợp lý.
- Ổn định ở mức hợp lý khi dữ liệu nhiễu nhẹ hoặc khi mô hình được huấn luyện lại.
- Minh bạch về dữ liệu, điểm tham chiếu, tập biến và giới hạn của phương pháp.
- Tránh đánh đồng mức đóng góp cho dự đoán với mức tác động của một can thiệp.

**Kết luận của bài toán giải thích mô hình:** “Những tín hiệu này có ảnh hưởng đến đầu ra mô hình theo cách đo đã chọn.” Nó chưa trả lời “thay đổi tín hiệu đó có làm kết quả ngoài đời thay đổi không?”.

## 5. Tối ưu quyết định: Nên hành động thế nào với nguồn lực hữu hạn?

Một quyết định cần **phương án hành động, mục tiêu, ràng buộc và ước lượng hậu quả**. Ví dụ, đội tư vấn có ngân sách giới hạn nên phải chọn học viên để mời hỗ trợ.

### 5.1. Từ dự đoán sang quyết định

Giả sử mỗi lượt tư vấn tốn \(C_i\), mỗi ca bỏ học tránh được có giá trị \(V\), và \(\tau_i\) là mức giảm xác suất bỏ học **do tư vấn gây ra** đối với học viên \(i\).

Khi đó lợi ích ròng kỳ vọng của việc tư vấn cho học viên \(i\) có thể được mô hình hóa thành:

\[
G_i = V\tau_i-C_i
\]

Đặt \(a_i=1\) nếu chọn tư vấn cho học viên \(i\), ngược lại \(a_i=0\). Với ngân sách \(B\), một bài toán tối ưu đơn giản là:

\[
\begin{aligned}
\max_{\{a_i\}} \quad & \sum_i a_i G_i\\
\text{với}\quad & \sum_i a_i C_i\leq B,\qquad a_i\in\{0,1\}.
\end{aligned}
\]

Mô hình này giả định lợi ích của các lượt hỗ trợ cộng gộp được, không có ảnh hưởng lan truyền giữa học viên, và các ước lượng \(\tau_i\) đủ đáng tin cậy. Thực tế có thể cần bổ sung giới hạn nhân sự, mức hỗ trợ tối thiểu, công bằng tiếp cận và độ bất định của ước lượng.

**Điểm mấu chốt:** \(\hat p_i\) — xác suất bỏ học dự đoán — **không phải** \(\tau_i\) — mức giảm nguy cơ bỏ học do tư vấn. Dùng rủi ro cao làm quy tắc ưu tiên là một chính sách có thể thử nghiệm, nhưng không được mặc nhiên coi là phương án tối ưu tác động.

### 5.2. Ví dụ định lượng minh họa

Giả định một chương trình có 1.000 học viên, gồm 200 người thuộc nhóm rủi ro cao và 800 người thuộc nhóm rủi ro thấp. Các xác suất **đều là số liệu giả định để minh họa**, chưa phải kết quả đo lường thực tế. Giả sử chúng đã được xác định bằng một thiết kế nhân quả đáng tin cậy:

| Đại lượng | Nhóm nguy cơ cao | Nhóm nguy cơ thấp |
| --- | ---: | ---: |
| Số học viên | 200 | 800 |
| Xác suất bỏ học **nếu không** tư vấn | 40% | 10% |
| Xác suất bỏ học **nếu có** tư vấn | 25% | 8% |
| Mức giảm do tư vấn, \(\tau\) | 15 điểm phần trăm | 2 điểm phần trăm |
| Giá trị kỳ vọng của số ca bỏ học tránh được mỗi lượt (\(V=300.000\) đồng) | 45.000 đồng | 6.000 đồng |
| Chi phí mỗi lượt tư vấn | 30.000 đồng | 30.000 đồng |
| Lợi ích ròng kỳ vọng mỗi lượt | **+15.000 đồng** | **−24.000 đồng** |

Với ngân sách \(B=3.000.000\) đồng, đội hỗ trợ có thể thực hiện tối đa \(100\) lượt nếu mỗi lượt tốn 30.000 đồng. Theo các giả định trên, chọn 100 học viên thuộc nhóm nguy cơ cao tạo ra:

- Số ca bỏ học tránh được **theo kỳ vọng**: \(100\times0{,}15=15\) ca.
- Giá trị kỳ vọng: \(15\times300.000=4.500.000\) đồng.
- Tổng chi phí: \(100\times30.000=3.000.000\) đồng.
- Lợi ích ròng kỳ vọng: **1.500.000 đồng**.

Đây là kết quả **của giả định và mô hình quyết định**, không bảo đảm đúng 15 học viên cụ thể sẽ được giữ lại. Nếu hiệu quả can thiệp hoặc giá trị mỗi ca được ước lượng sai, quyết định tối ưu cũng thay đổi.

Trong tình huống khác, học viên A có nguy cơ bỏ học 80% nhưng tư vấn chỉ giảm 1 điểm phần trăm, còn học viên B có nguy cơ 40% nhưng tư vấn giảm 20 điểm phần trăm. Với chi phí bằng nhau, **B có lợi ích can thiệp kỳ vọng lớn hơn** dù có rủi ro ban đầu thấp hơn.

### 5.3. Tối ưu hóa mô hình và tối ưu hóa hành động khác nhau

Khi huấn luyện logistic regression hay mạng nơ-ron, thuật toán cũng “tối ưu” một hàm mất mát, chẳng hạn log loss. Nhưng **tối ưu tham số mô hình dự đoán** nhằm khớp dữ liệu và khái quát hóa, còn **tối ưu quyết định** nhằm lựa chọn hành động để đạt một mục tiêu thực tế dưới các ràng buộc.

Giảm log loss có thể giúp đầu vào của bài toán quyết định tốt hơn, nhưng không tự chứng minh chính sách tạo ra lợi ích lớn hơn. Đánh giá chính sách phải dựa trên kết quả và chi phí của quyết định.

## 6. Suy luận nhân quả: Điều gì xảy ra nếu ta chủ động can thiệp?

Dự đoán mô tả mối liên hệ trong dữ liệu quan sát; suy luận nhân quả hỏi điều gì **thay đổi khi một nguyên nhân hoặc hành động được thay đổi**.

Trong ví dụ:

- \(T=1\): học viên được tư vấn; \(T=0\): không được tư vấn.
- \(Y=1\): học viên bỏ học; \(Y=0\): không bỏ học.
- \(Y(1)\): kết quả bỏ học của học viên **nếu được tư vấn**.
- \(Y(0)\): kết quả bỏ học của cùng học viên **nếu không được tư vấn**.

Hiệu quả can thiệp đối với một học viên là \(Y(1)-Y(0)\). Tuy nhiên, mỗi học viên chỉ trải qua một điều kiện trong một lần ra quyết định; ta không đồng thời quan sát được cả hai kết quả tiềm năng. Đây là **vấn đề phản thực tế (counterfactual)**.

Ta thường ước lượng tác động trung bình của việc tư vấn:

\[
\operatorname{ATE}=E[Y(1)-Y(0)].
\]

Vì \(Y=1\) biểu thị bỏ học, **ATE âm** nghĩa là tư vấn làm giảm tỷ lệ bỏ học. Đối với tối ưu hành động, có thể định nghĩa mức giảm nguy cơ dương cho từng nhóm:

\[
\tau(x)=P(Y(0)=1\mid X=x)-P(Y(1)=1\mid X=x).
\]

Ký hiệu \(\tau(x)\) mô tả **hiệu quả can thiệp có điều kiện theo đặc trưng**, thường gọi là CATE hoặc uplift theo cách định nghĩa. Khả năng dự đoán tốt \(P(Y=1\mid X=x)\) không bảo đảm ước lượng tốt \(\tau(x)\).

### 6.1. Tương quan không tự chứng minh nhân quả

Giả sử nền tảng thường mời tư vấn những học viên đang có nguy cơ cao. Quan sát cho thấy:

- 30% nhóm được tư vấn bỏ học.
- 10% nhóm không được tư vấn bỏ học.

Không thể kết luận tư vấn **làm tăng** tỷ lệ bỏ học 20 điểm phần trăm. Có thể học viên gặp khó khăn vốn đã được ưu tiên tư vấn; hai nhóm khác nhau ngay từ trước. Hiện tượng này là **nhiễu do yếu tố liên quan đến cả việc nhận tư vấn và kết quả**, cùng với sai lệch lựa chọn.

Sơ đồ giả định dưới đây minh họa một đường gây nhiễu:

~~~mermaid
flowchart LR
    M["Động lực học tập"] --> L["Số lần đăng nhập"]
    M --> Y["Bỏ học"]
    L --> T["Được mời tư vấn"]
    T --> Y
~~~

Động lực ảnh hưởng đến tần suất đăng nhập và nguy cơ bỏ học; tần suất đăng nhập lại ảnh hưởng đến việc có được mời tư vấn. Vì thế, so sánh trực tiếp \(P(Y=1\mid T=1)\) với \(P(Y=1\mid T=0)\) có thể phản ánh cả khác biệt trước can thiệp lẫn tác động của tư vấn. Mũi tên \(T\rightarrow Y\) ở đây biểu thị **giả thuyết tác động cần được kiểm chứng**.

Khác biệt cần ghi nhớ:

\[
P(Y=1\mid T=1,X=x)
\quad\text{và}\quad
P(Y=1\mid \operatorname{do}(T=1),X=x)
\]

Vế trái là xác suất **quan sát được ở người đã nhận tư vấn**, còn vế phải biểu diễn xác suất trong kịch bản **chủ động áp dụng tư vấn**. Hai đại lượng chỉ trùng nhau khi những điều kiện nhận dạng nhân quả phù hợp được đáp ứng; không thể tự xem chúng là một.

### 6.2. Những cách tiếp cận để ước lượng tác động

**Thử nghiệm ngẫu nhiên có đối chứng (RCT/A/B test):** Phân ngẫu nhiên những học viên đủ điều kiện vào nhóm được mời tư vấn và nhóm đối chứng, với quy trình minh bạch và phù hợp đạo đức. Khi phân nhóm được thực hiện đúng, các yếu tố gây nhiễu có xu hướng cân bằng theo kỳ vọng, giúp so sánh kết quả giữa hai nhóm. Cần lưu ý sai số mẫu, việc không tuân thủ can thiệp, mất theo dõi và liệu ta đang ước lượng tác động của **lời mời** hay của **tư vấn thực sự được nhận**.

**Nghiên cứu quan sát:** Khi không thể ngẫu nhiên hóa, có thể cân nhắc điều chỉnh biến gây nhiễu, matching, propensity score, inverse probability weighting, hồi quy nhân quả hoặc các thiết kế bán thực nghiệm như difference-in-differences, regression discontinuity, instrumental variables. Mỗi phương pháp có giả định riêng; tên phương pháp không đủ để bảo đảm ước lượng không chệch.

Ba giả định nền tảng thường phải xem xét đối với dữ liệu quan sát:

1. **Tính nhất quán và định nghĩa can thiệp rõ ràng:** “Được tư vấn” phải có ý nghĩa cụ thể (nội dung, thời điểm, thời lượng); kết quả quan sát phù hợp kết quả tiềm năng của can thiệp đã nhận.
2. **Không còn nhiễu chưa kiểm soát sau khi điều chỉnh:** Từ những biến nền được chọn, việc nhận can thiệp đủ độc lập với các kết quả tiềm năng. Đây là giả định mạnh, không thể xác minh chỉ bằng điểm số dự đoán.
3. **Khả năng chồng lấp (positivity/overlap):** Với mỗi nhóm đặc trưng mà ta muốn đánh giá, phải có cơ hội thực tế nhận và không nhận can thiệp. Nếu mọi học viên rủi ro cao đều được tư vấn, dữ liệu quan sát không cung cấp nhóm so sánh trực tiếp cùng điều kiện.

Ngoài ra cần xét **ảnh hưởng lan truyền giữa đối tượng** (ví dụ tư vấn một học viên có thể giúp cả nhóm học), thay đổi hành vi theo thời gian, mất dữ liệu và sai số đo lường. Những yếu tố này có thể làm thiết kế nhân quả sai lệch.

### 6.3. Đánh giá suy luận nhân quả

Không thể kiểm tra trực tiếp “độ chính xác phản thực tế” ở từng học viên vì không quan sát đồng thời \(Y(1)\) và \(Y(0)\). Thay vào đó, cần đánh giá chất lượng thiết kế, cách lấy mẫu, mức cân bằng biến trước can thiệp, giả định nhận dạng, ước lượng hiệu ứng, khoảng tin cậy và phân tích độ nhạy.

Nếu có thử nghiệm ngẫu nhiên hoặc một tập kiểm chứng phù hợp, ta có thể đánh giá thêm giá trị của chính sách nhắm mục tiêu can thiệp trên kết quả thực tế. Hiệu năng dự đoán như accuracy hoặc ROC-AUC **không phải thước đo đủ** cho độ tin cậy của kết luận nhân quả.

## 7. Chọn đúng bài toán trước khi chọn mô hình

Một cách làm có hệ thống là bắt đầu từ quyết định hoặc câu hỏi nghiệp vụ:

| Nếu người đặt hàng hỏi… | Bài toán chính | Dữ liệu/kiểm chứng cần ưu tiên |
| --- | --- | --- |
| “Tháng sau ai có thể bỏ học?” | Dự đoán | Dữ liệu trước thời điểm dự đoán; nhãn tương lai; đánh giá ngoài mẫu và theo thời gian. |
| “Mô hình dựa vào đâu để đánh giá A rủi ro cao?” | Giải thích mô hình | Mô hình, đặc trưng, dữ liệu nền tham chiếu; kiểm tra mức trung thực và độ ổn định. |
| “Có 100 suất tư vấn, nên phân bổ thế nào?” | Tối ưu quyết định | Chi phí, giá trị, công suất, ràng buộc, tác động của từng lựa chọn và bất định. |
| “Tư vấn có làm giảm bỏ học không?” | Suy luận nhân quả | Xác định rõ can thiệp; thử nghiệm hoặc thiết kế quan sát có giả định nhận dạng. |

Trong một sản phẩm AI/ML thực tế, có thể nối bốn bài toán theo trình tự:

~~~mermaid
flowchart TD
    A["Xác định câu hỏi, đối tượng và thời điểm"] --> B["Dự đoán: ước lượng nguy cơ"]
    A --> C["Giải thích: kiểm tra mô hình và dữ liệu"]
    A --> D["Nhân quả: ước lượng tác động tư vấn"]
    B --> E["Tối ưu: chọn người được hỗ trợ"]
    D --> E
    C --> F["Kiểm tra tính hợp lý và rủi ro"]
    E --> G["Triển khai và đo kết quả"]
    F --> G
    G --> A
~~~

Sơ đồ mô tả mối quan hệ, không bắt buộc mọi sản phẩm phải huấn luyện đủ bốn mô hình. Chẳng hạn, một hệ thống dự báo nhu cầu kho có thể chỉ cần dự đoán tốt và thuật toán đặt hàng theo chi phí; một dự án đánh giá chính sách có thể chủ yếu cần thiết kế nhân quả.

### 7.1. Một quy trình thực hành đáng tin cậy

**Bước 1 — Định nghĩa quyết định và thước đo thành công.** Cần giảm bao nhiêu trường hợp bỏ học? Chi phí, quyền lợi học viên và mức độ công bằng nào phải được tôn trọng? “Mô hình có AUC cao” chỉ là chỉ số kỹ thuật, chưa thay cho mục tiêu kinh doanh hoặc xã hội.

**Bước 2 — Chốt thời điểm, nhãn và biến đầu vào.** Viết rõ “dự đoán vào ngày thứ 7, bỏ học trong 30 ngày kế tiếp”, quy tắc đo kết quả và các đặc trưng được phép sử dụng ở ngày thứ 7.

**Bước 3 — Xây dựng đường chuẩn dự đoán.** So sánh mô hình đơn giản với mô hình phức tạp hơn; kiểm tra sai số, độ hiệu chuẩn và hiệu quả trên dữ liệu phát sinh sau thời gian huấn luyện.

**Bước 4 — Giải thích và rà soát tín hiệu.** Xem các tín hiệu chính có ổn định không, có mang thông tin từ tương lai không, có đại diện cho điều kiện bất lợi ngoài ý muốn không. Không coi biểu đồ feature importance là bằng chứng tác động.

**Bước 5 — Đo hiệu quả can thiệp nếu quyết định cần nó.** Xác định nhóm đối chứng phù hợp, chọn thiết kế thí nghiệm hoặc nghiên cứu quan sát, ước lượng tác động trung bình và mức dị biệt giữa nhóm, kèm bất định.

**Bước 6 — Tối ưu và kiểm chứng chính sách.** Kết hợp giá trị, chi phí, ràng buộc, dự đoán và tác động; thử nghiệm chính sách trên phạm vi phù hợp, theo dõi hiệu quả thực tế rồi cập nhật khi bối cảnh thay đổi.

Để tránh nhầm lẫn trong mã ứng dụng, nên giữ tên đại lượng rõ ràng:

~~~python
# Pseudocode: các ước lượng dưới đây đến từ các bước khác nhau.
risk = predict_dropout_probability(student_features)
effect = estimate_reduction_from_counseling(student_features)

# Giá trị/chi phí giả định, đơn vị đồng.
benefit_if_counseled = 300_000 * effect - 30_000

# Chọn trong những trường hợp có lợi ích dương, sau đó áp dụng
# ràng buộc ngân sách, công suất và nguyên tắc công bằng.
# risk không được thay trực tiếp cho effect.
~~~

Đoạn mã là **minh họa ý tưởng**, không phải hàm chạy độc lập: hai hàm dự đoán và ước lượng tác động cần được xây dựng, kiểm chứng bằng những phương pháp phù hợp.

## 8. Những nhầm lẫn thường gặp

| Nhận định dễ mắc | Vì sao sai hoặc chưa đủ? | Cách diễn đạt hoặc hành động đúng |
| --- | --- | --- |
| “Biến đăng nhập có SHAP cao nên tăng lượt đăng nhập sẽ ngăn bỏ học.” | Đóng góp vào dự đoán không đồng nghĩa tác động khi can thiệp. | Xác định cơ chế, thiết kế can thiệp cụ thể và đo tác động. |
| “Mô hình dự báo rất chính xác, vậy danh sách nguy cơ cao là danh sách tư vấn tối ưu.” | Nguy cơ ban đầu khác với mức đáp ứng tư vấn; còn có chi phí và giới hạn nguồn lực. | Kết hợp dự đoán, tác động can thiệp, giá trị và ràng buộc để lựa chọn. |
| “Nhóm được tư vấn bỏ học nhiều hơn, tư vấn gây hại.” | Nhóm được tư vấn có thể vốn gặp khó khăn hơn. | So sánh các nhóm tương đương qua thử nghiệm hoặc thiết kế nhân quả hợp lệ. |
| “Hệ số logistic có dấu dương, biến này là nguyên nhân.” | Hệ số có thể bị nhiễu, sai đặc tả mô hình hoặc ảnh hưởng tương quan giữa biến. | Diễn giải trước hết là liên hệ trong mô hình; kết luận nhân quả cần giả định và chứng cứ riêng. |
| “Accuracy 95% nghĩa là triển khai sẽ hiệu quả 95%.” | Accuracy có thể che mất mất cân bằng lớp, sai hiệu chuẩn và khác biệt dữ liệu sau triển khai. | Đánh giá theo đúng mục tiêu, dữ liệu tương lai và kết quả của chính sách. |
| “Một thử nghiệm cho hiệu quả trung bình tốt thì ai cũng hưởng lợi.” | Hiệu quả từng nhóm có thể khác nhau, thậm chí trái dấu. | Kiểm tra độ dị biệt hiệu ứng và bất định trước khi nhắm mục tiêu cá nhân. |

## 9. Bài tập tự kiểm tra

**Tình huống A.** Một mô hình phát hiện nhóm có ít hơn hai buổi đăng nhập trong tuần đầu thường có nguy cơ bỏ học cao. Đội vận hành đề nghị gửi thông báo bắt buộc mở ứng dụng hằng ngày. Đây là kết luận dự đoán, giải thích hay nhân quả? Có đủ căn cứ để triển khai không?

**Tình huống B.** Một đội có thể tư vấn 100 học viên. A có nguy cơ bỏ học 80%, lợi ích tư vấn dự kiến là giảm 1 điểm phần trăm; B có nguy cơ 40%, lợi ích tư vấn dự kiến là giảm 20 điểm phần trăm. Chi phí và giá trị của một ca bỏ học tránh được bằng nhau. Nên ưu tiên ai nếu mục tiêu là giảm số ca bỏ học?

**Tình huống C.** Trong dữ liệu cũ, 30% học viên được tư vấn bỏ học và chỉ 10% học viên không được tư vấn bỏ học. Có thể kết luận tư vấn làm tăng nguy cơ bỏ học thêm 20 điểm phần trăm không? Cần thu thập thêm thông tin gì?

**Tình huống D.** Nhóm phát triển đưa điểm thi cuối khóa vào dữ liệu huấn luyện mô hình dự đoán bỏ học ở tuần đầu, khiến AUC tăng mạnh. Cải thiện này có đáng tin để triển khai không?

### Gợi ý tự đối chiếu

- **A:** Phát hiện ban đầu là liên hệ hữu ích cho dự đoán hoặc giải thích dữ liệu. Hiệu quả của thông báo bắt buộc chưa được xác định; cần đo lường tác động và cân nhắc trải nghiệm học viên.
- **B:** Ưu tiên **B** nếu ước lượng tác động đáng tin cậy, các điều kiện khác giống nhau và mục tiêu là tối đa hóa số ca bỏ học tránh được. Mức giảm 20 điểm phần trăm lớn hơn 1 điểm phần trăm.
- **C:** **Không.** Sự khác biệt có thể do cách chọn học viên vào nhóm tư vấn. Cần biết đặc trưng trước can thiệp, thời điểm quyết định, tiêu chí phân nhóm và có nhóm đối chứng tương đương hoặc thử nghiệm ngẫu nhiên hay không.
- **D:** **Không.** Điểm thi cuối khóa là thông tin từ tương lai so với thời điểm dự đoán ở tuần đầu. Đây là rò rỉ dữ liệu; cần xây dựng lại đặc trưng và đánh giá trên dữ liệu hợp lệ theo thời gian.

## 10. Ghi nhớ

- **Dự đoán:** “Điều gì có khả năng xảy ra?” — trọng tâm là dự báo chính xác và khái quát hóa.
- **Giải thích:** “Dữ liệu hoặc mô hình dựa trên những tín hiệu nào?” — trọng tâm là diễn giải mối liên hệ và hành vi mô hình; nếu hỏi **vì sao theo nghĩa nguyên nhân**, phải chuyển sang khuôn khổ nhân quả.
- **Tối ưu quyết định:** “Ta nên làm gì trong điều kiện có mục tiêu và ràng buộc?” — trọng tâm là giá trị kỳ vọng, chi phí, khả năng thực thi và hậu quả của hành động.
- **Suy luận nhân quả:** “Nếu ta can thiệp, kết quả sẽ thay đổi như thế nào?” — trọng tâm là kết quả phản thực tế, thiết kế nhận dạng và giả định nhân quả.

Trong một dự án học máy tốt, việc chọn thuật toán diễn ra **sau** khi xác định đúng câu hỏi. Khi đi từ dự đoán sang hành động, cần phân biệt rõ **nguy cơ xảy ra kết quả** với **khả năng làm thay đổi kết quả bằng can thiệp**. Chính sự phân biệt này giúp kết nối mô hình AI/ML với những quyết định thực tế có thể kiểm chứng.
