# Vai trò của xác suất, đại số tuyến tính, giải tích và tối ưu hóa

Khoa học máy tính thường phải trả lời bốn nhóm câu hỏi: điều gì có thể xảy ra khi hệ thống chứa yếu tố ngẫu nhiên, dữ liệu và trạng thái được biểu diễn ra sao, đại lượng thay đổi như thế nào, và nên chọn phương án nào trong nhiều phương án khả thi. Xác suất, đại số tuyến tính, giải tích và tối ưu hóa cung cấp những công cụ toán học quan trọng để trả lời các câu hỏi đó.

Bốn lĩnh vực này bổ sung cho nền tảng logic, tập hợp, quan hệ, hàm, chứng minh và toán rời rạc. Logic giúp xác định mệnh đề và điều kiện đúng sai; tập hợp và quan hệ giúp mô hình hóa miền dữ liệu cùng kết nối giữa các đối tượng; hàm mô tả ánh xạ đầu vào sang đầu ra; chứng minh và quy nạp giúp lập luận về tính đúng đắn. Các công cụ liên tục và xác suất mở rộng cách mô hình hóa khi bài toán có dữ liệu số, biến thiên, nhiễu hoặc quyết định dưới bất định.

Sau bài học, người học có thể:
- Nhận diện loại câu hỏi mà mỗi lĩnh vực toán học giải quyết.
- Giải thích các khái niệm nền tảng như biến ngẫu nhiên, vector, ma trận, đạo hàm, gradient, hàm mục tiêu và ràng buộc.
- Liên hệ các khái niệm với thuật toán, học máy, đồ họa, mạng máy tính và phân bổ tài nguyên.
- Chọn mô hình phù hợp, nêu giả định và đánh giá giới hạn của kết quả.

## 1. Bản đồ vai trò của bốn lĩnh vực

| Lĩnh vực | Đối tượng chính | Câu hỏi trung tâm | Ví dụ trong khoa học máy tính |
|---|---|---|---|
| Xác suất | Biến cố, biến ngẫu nhiên, phân phối | Điều gì có thể xảy ra và khả năng xảy ra là bao nhiêu? | Thuật toán ngẫu nhiên, dự đoán, độ tin cậy hệ thống |
| Đại số tuyến tính | Vector, ma trận, phép biến đổi tuyến tính | Làm thế nào biểu diễn và biến đổi dữ liệu nhiều chiều? | Học máy, đồ họa 3D, xử lý ảnh, đồ thị |
| Giải tích | Giới hạn, đạo hàm, tích phân, hàm nhiều biến | Một đại lượng thay đổi ra sao khi đầu vào thay đổi? | Huấn luyện mạng nơ-ron, mô phỏng, xử lý tín hiệu |
| Tối ưu hóa | Hàm mục tiêu, biến quyết định, ràng buộc | Phương án khả thi nào tốt nhất theo tiêu chí đã chọn? | Lập lịch, định tuyến, tối ưu truy vấn, huấn luyện mô hình |

Có thể ghi nhớ sự khác biệt bằng cách nhìn vào đầu ra mà mỗi lĩnh vực cung cấp: xác suất mô tả mức độ bất định; đại số tuyến tính cung cấp ngôn ngữ biểu diễn và biến đổi; giải tích đo lường sự thay đổi; tối ưu hóa tìm lựa chọn tốt theo một mục tiêu.

## 2. Xác suất: mô hình hóa sự bất định

Trong phần mềm, không phải mọi kết quả đều được xác định hoàn toàn bởi đầu vào. Một yêu cầu có thể đến vào thời điểm bất kỳ, mạng có thể mất gói, dữ liệu có thể chứa nhiễu, và thuật toán có thể chủ động dùng lựa chọn ngẫu nhiên. Xác suất giúp mô tả những khả năng đó một cách định lượng.

### 2.1. Không gian mẫu, biến cố và xác suất

Một phép thử ngẫu nhiên có tập hợp tất cả kết quả có thể xảy ra gọi là **không gian mẫu** \(\Omega\). Một **biến cố** \(A\) là một tập con của \(\Omega\). Xác suất \(P(A)\) biểu thị mức độ có khả năng biến cố xảy ra, với:

\[
0 \leq P(A) \leq 1,\qquad P(\Omega)=1,\qquad P(\varnothing)=0.
\]

Ví dụ, khi kiểm tra một yêu cầu mạng, có thể mô hình hóa kết quả thành hai trạng thái: thành công và thất bại. Nếu xác suất thành công là \(0.99\), mô hình cho biết tỷ lệ thành công kỳ vọng trong nhiều lần thử theo giả định đã chọn; nó không bảo đảm mọi yêu cầu riêng lẻ đều thành công.

### 2.2. Xác suất có điều kiện và định lý Bayes

Xác suất có điều kiện đo khả năng của \(A\) khi đã biết \(B\) xảy ra:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)},\quad P(B)>0.
\]

Hai biến cố độc lập khi việc biết biến cố này xảy ra không làm thay đổi xác suất của biến cố kia; khi đó \(P(A\cap B)=P(A)P(B)\).

Định lý Bayes đảo chiều điều kiện:

\[
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)},\quad P(B)>0.
\]

Điều này đặc biệt hữu ích khi hệ thống quan sát một dấu hiệu rồi cần suy luận về nguyên nhân có thể tạo ra dấu hiệu đó.

**Ví dụ bộ lọc thư rác.** Giả sử 10% thư trong tập dữ liệu là thư rác. Một từ khóa xuất hiện trong 80% thư rác và 20% thư bình thường. Khi một thư có từ khóa này, xác suất thư là thư rác theo mô hình là:

\[
P(\text{rác}\mid\text{từ khóa})
=\frac{0.8\times0.1}{0.8\times0.1+0.2\times0.9}
\approx 0.308.
\]

Dù từ khóa thường xuất hiện trong thư rác, xác suất hậu nghiệm ở ví dụ này chỉ khoảng 30.8%, vì thư bình thường chiếm phần lớn dữ liệu ban đầu. Đây là lý do không thể đồng nhất \(P(A\mid B)\) với \(P(B\mid A)\).

### 2.3. Biến ngẫu nhiên, kỳ vọng và phương sai

**Biến ngẫu nhiên** gán một giá trị số cho mỗi kết quả của phép thử. Phân phối xác suất mô tả các giá trị mà biến có thể nhận và xác suất tương ứng.

Kỳ vọng là giá trị trung bình theo trọng số xác suất:

\[
E[X]=\sum_x xP(X=x)
\]

đối với biến ngẫu nhiên rời rạc. Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

Ví dụ, nếu một tác vụ hoàn thành trong 1 hoặc 3 giây với xác suất bằng nhau, thời gian kỳ vọng là 2 giây. Tuy nhiên, một tác vụ riêng lẻ vẫn có thể mất 1 hoặc 3 giây. Vì vậy, khi đánh giá hệ thống, chỉ báo cáo giá trị trung bình đôi khi chưa đủ; cần xem thêm phương sai, phân vị hoặc xác suất vượt ngưỡng trễ.

### 2.4. Ứng dụng trong khoa học máy tính

- **Thuật toán ngẫu nhiên:** phân tích xác suất thuật toán cho kết quả đúng hoặc thời gian chạy kỳ vọng. Ví dụ, một thuật toán có thể chọn pivot ngẫu nhiên để giảm khả năng thường xuyên gặp trường hợp phân hoạch xấu.
- **Học máy và suy luận:** mô hình xác suất biểu diễn mức độ tin cậy của dự đoán, phân loại hoặc giả thuyết.
- **Mạng và hệ thống phân tán:** xác suất mất gói, lỗi nút, thời gian chờ hoặc nhiều lỗi đồng thời hỗ trợ thiết kế cơ chế dự phòng.
- **Kiểm thử và vận hành:** lấy mẫu ngẫu nhiên, mô phỏng tải và phân tích rủi ro giúp đánh giá hệ thống khi không thể thử mọi tình huống.

Kết quả xác suất luôn phụ thuộc vào mô hình và giả định. Nếu dữ liệu đầu vào không đại diện, các biến cố bị xem nhầm là độc lập, hoặc phân phối thay đổi theo thời gian, kết luận có thể không còn phù hợp.

## 3. Đại số tuyến tính: biểu diễn và biến đổi dữ liệu

Máy tính thường xử lý dữ liệu có nhiều thuộc tính: một ảnh gồm nhiều điểm ảnh, một người dùng có nhiều đặc trưng, và một trạng thái mô phỏng có thể gồm hàng nghìn đại lượng. Đại số tuyến tính cung cấp cách biểu diễn những dữ liệu này bằng vector và ma trận, cùng các phép toán để kết hợp hoặc biến đổi chúng.

### 3.1. Vector và các phép toán cơ bản

**Vector** là một dãy có thứ tự các giá trị. Một vector đặc trưng của người dùng có thể được viết:

\[
\mathbf{x}=
\begin{bmatrix}
\text{tuổi}\\
\text{số lần truy cập}\\
\text{thời gian sử dụng}
\end{bmatrix}.
\]

Vector có thể cộng với vector cùng số chiều và nhân với một số vô hướng. Tích vô hướng của hai vector:

\[
\mathbf{a}\cdot\mathbf{b}=\sum_{i=1}^{n}a_ib_i
\]

tạo ra một số, thường được dùng để đo mức độ kết hợp giữa các đặc trưng hoặc tính điểm cho một đối tượng.

Độ dài Euclid của vector là:

\[
\|\mathbf{x}\|_2=\sqrt{\sum_{i=1}^{n}x_i^2}.
\]

Khoảng cách giữa hai vector có thể được tính bằng \(\|\mathbf{x}-\mathbf{y}\|_2\). Các phép đo này thường xuất hiện trong tìm kiếm láng giềng gần nhất, gom cụm và so sánh embedding.

### 3.2. Ma trận và phép biến đổi tuyến tính

**Ma trận** là bảng số có hàng và cột. Ma trận có thể biểu diễn tập dữ liệu, hệ phương trình hoặc phép biến đổi một vector. Nếu \(A\) là ma trận kích thước \(m\times n\) và \(\mathbf{x}\) là vector có \(n\) phần tử, phép nhân:

\[
\mathbf{y}=A\mathbf{x}
\]

tạo ra vector \(\mathbf{y}\) có \(m\) phần tử.

Ví dụ, một hệ thống chấm điểm có ba đặc trưng và hai tiêu chí đầu ra có thể dùng ma trận trọng số:

\[
A=
\begin{bmatrix}
0.5&0.2&0.3\\
0.1&0.7&0.2
\end{bmatrix},\qquad
\mathbf{x}=
\begin{bmatrix}
2\\
4\\
5
\end{bmatrix}.
\]

Khi đó:

\[
A\mathbf{x}=
\begin{bmatrix}
3.3\\
4.0
\end{bmatrix}.
\]

Phép nhân ma trận kết hợp các đặc trưng theo trọng số để tạo ra hai điểm số. Trong ứng dụng thực tế, cần xác định rõ ý nghĩa, đơn vị và thứ tự của từng chiều; phép tính đúng cú pháp vẫn có thể sai về mô hình nếu các cột bị tráo hoặc thang đo không phù hợp.

### 3.3. Hạng, cơ sở và giá trị riêng

- **Tổ hợp tuyến tính** tạo vector mới bằng cách nhân các vector với hệ số rồi cộng lại.
- **Cơ sở** là một tập vector độc lập tuyến tính có thể biểu diễn mọi vector trong không gian đang xét.
- **Hạng ma trận** cho biết số chiều độc lập mà các hàng hoặc cột của ma trận sinh ra.
- **Giá trị riêng và vector riêng** mô tả những hướng mà phép biến đổi tuyến tính chỉ co giãn hoặc đổi chiều, không làm đổi hướng.

Các khái niệm này giúp nhận biết dữ liệu có thông tin trùng lặp, hệ phương trình có nghiệm hay không, và phép biến đổi tác động lên những hướng nào. Phân rã giá trị kỳ dị (SVD) còn được dùng để xấp xỉ ma trận, giảm chiều dữ liệu và nén.

### 3.4. Ứng dụng trong khoa học máy tính

- **Học máy:** mẫu dữ liệu thường được biểu diễn thành vector; trọng số của mô hình tuyến tính và nhiều lớp mạng nơ-ron được tổ chức thành vector hoặc ma trận.
- **Đồ họa máy tính:** ma trận biểu diễn phép tịnh tiến, quay, co giãn và chiếu trong các hệ tọa độ phù hợp.
- **Xử lý ảnh và tín hiệu:** ảnh có thể được xem như ma trận giá trị điểm ảnh; các bộ lọc và phép biến đổi tuyến tính xử lý dữ liệu theo cấu trúc.
- **Đồ thị và hệ gợi ý:** ma trận kề biểu diễn kết nối giữa đỉnh; các phép phân tích ma trận hỗ trợ tìm cấu trúc và quan hệ tiềm ẩn.

Khi làm việc với đại số tuyến tính, hãy kiểm tra kích thước trước khi nhân ma trận, xác định rõ vector là hàng hay cột, và kiểm tra dữ liệu có cần chuẩn hóa hay không. Chuẩn hóa đặc trưng có thể giúp các phép đo khoảng cách và thuật toán học ổn định hơn khi các thuộc tính có thang đo rất khác nhau.

## 4. Giải tích: hiểu sự thay đổi và tích lũy

Giải tích nghiên cứu giới hạn, sự biến thiên và sự tích lũy của các đại lượng. Trong khoa học máy tính, nhiều mô hình có tham số số cần được điều chỉnh, hoặc mô phỏng một quá trình biến đổi theo thời gian. Đạo hàm và tích phân là hai công cụ cốt lõi.

### 4.1. Giới hạn và đạo hàm

Giới hạn mô tả giá trị mà một hàm tiến gần đến khi đầu vào tiến gần một điểm. Đạo hàm của hàm một biến tại \(x\), nếu tồn tại, đo tốc độ thay đổi tức thời của hàm theo đầu vào:

\[
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}{h}.
\]

Ví dụ, với \(f(x)=x^2\), ta có \(f'(x)=2x\). Tại \(x=3\), độ dốc tức thời bằng 6. Điều này cho biết khi \(x\) thay đổi một lượng nhỏ quanh 3, giá trị hàm thay đổi xấp xỉ 6 lần lượng thay đổi của \(x\).

Đạo hàm được dùng để phân tích độ nhạy, tìm điểm cực trị và xây dựng thuật toán cập nhật tham số. Đạo hàm có thể không tồn tại tại một số điểm, chẳng hạn tại góc gấp của một hàm; do đó không phải mọi hàm đều có thể áp dụng trực tiếp mọi phương pháp dựa trên đạo hàm.

### 4.2. Đạo hàm riêng và gradient

Với hàm nhiều biến \(L(\theta_1,\theta_2,\ldots,\theta_n)\), đạo hàm riêng theo một biến đo mức thay đổi của hàm khi biến đó thay đổi còn các biến khác được giữ cố định. **Gradient** tập hợp các đạo hàm riêng:

\[
\nabla L(\boldsymbol{\theta})=
\begin{bmatrix}
\frac{\partial L}{\partial\theta_1}\\
\frac{\partial L}{\partial\theta_2}\\
\vdots\\
\frac{\partial L}{\partial\theta_n}
\end{bmatrix}.
\]

Gradient chỉ hướng tăng nhanh nhất của hàm tại điểm đang xét. Vì vậy, để giảm một hàm mất mát, một phương pháp phổ biến là cập nhật tham số theo hướng ngược gradient:

\[
\boldsymbol{\theta}_{t+1}
=\boldsymbol{\theta}_t-\eta\nabla L(\boldsymbol{\theta}_t),
\]

trong đó \(\eta\) là tốc độ học. Nếu tốc độ học quá lớn, quá trình có thể dao động hoặc vượt qua vùng tốt; nếu quá nhỏ, việc học có thể diễn ra rất chậm.

Quy tắc dây chuyền cho phép tính đạo hàm của hàm hợp. Đây là cơ sở của lan truyền ngược (backpropagation) trong mạng nơ-ron: đạo hàm của hàm mất mát được truyền qua các phép tính theo thứ tự ngược để xác định ảnh hưởng của từng tham số.

### 4.3. Tích phân và đại lượng tích lũy

Tích phân xác định có thể diễn giải là tổng tích lũy liên tục, chẳng hạn diện tích có dấu dưới đồ thị:

\[
\int_a^b f(x)\,dx.
\]

Nếu \(f(t)\) là tốc độ xử lý dữ liệu theo thời gian, tích phân từ \(a\) đến \(b\) biểu diễn tổng lượng dữ liệu được xử lý trong khoảng đó, theo mô hình liên tục. Trong xác suất, tích phân của hàm mật độ trên một khoảng cho xác suất biến ngẫu nhiên liên tục nhận giá trị trong khoảng ấy.

### 4.4. Ứng dụng trong khoa học máy tính

- **Huấn luyện mô hình:** đạo hàm và gradient chỉ cách điều chỉnh trọng số để giảm hàm mất mát.
- **Phân tích độ nhạy:** đạo hàm cho biết đầu ra thay đổi thế nào khi một tham số hoặc đầu vào thay đổi.
- **Mô phỏng:** phương trình vi phân mô tả chuyển động, tăng trưởng, hàng đợi hoặc hệ động lực.
- **Tín hiệu và xác suất liên tục:** tích phân giúp tính năng lượng tín hiệu, tổng lượng tích lũy hoặc xác suất trên một miền.

Cần phân biệt mô hình liên tục với dữ liệu rời rạc. Một chương trình xử lý từng sự kiện hoặc từng bước thời gian có thể cần sai phân và tổng hữu hạn; giải tích vẫn hữu ích để xây dựng xấp xỉ, nhưng phải xem xét sai số khi chuyển từ mô hình liên tục sang tính toán số.

## 5. Tối ưu hóa: chọn phương án tốt nhất theo mục tiêu

Nhiều bài toán phần mềm có nhiều phương án hợp lệ nhưng chất lượng khác nhau. Một truy vấn có thể chạy theo nhiều kế hoạch, công việc có thể được phân lên nhiều máy chủ, và mô hình học máy có thể có nhiều bộ tham số. Tối ưu hóa diễn đạt bài toán lựa chọn bằng biến quyết định, hàm mục tiêu và ràng buộc.

### 5.1. Thành phần của một bài toán tối ưu

Một bài toán tối ưu thường có ba thành phần:

1. **Biến quyết định:** những giá trị mà hệ thống được phép chọn, ví dụ số tác vụ giao cho từng máy chủ.
2. **Hàm mục tiêu:** thước đo cần tối thiểu hóa hoặc tối đa hóa, ví dụ tổng độ trễ, chi phí hoặc mức sử dụng tài nguyên.
3. **Ràng buộc:** điều kiện mà phương án phải thỏa mãn, ví dụ giới hạn CPU, bộ nhớ, ngân sách hoặc thời hạn.

Dạng tối thiểu hóa tổng quát:

\[
\min_{\mathbf{x}} f(\mathbf{x})
\quad\text{với điều kiện}\quad
g_i(\mathbf{x})\leq 0,\; h_j(\mathbf{x})=0.
\]

Tập các giá trị thỏa tất cả ràng buộc gọi là **miền khả thi**. Một nghiệm tối ưu là nghiệm khả thi có giá trị hàm mục tiêu tốt nhất trong miền đó.

### 5.2. Tối ưu cục bộ, tối ưu toàn cục và tính lồi

Một nghiệm **tối ưu cục bộ** tốt hơn hoặc bằng các nghiệm ở vùng lân cận. Nghiệm **tối ưu toàn cục** tốt hơn hoặc bằng mọi nghiệm khả thi. Với bài toán không lồi, một thuật toán có thể tìm được nghiệm cục bộ mà không bảo đảm đó là nghiệm toàn cục.

Bài toán lồi có cấu trúc thuận lợi: nếu hàm mục tiêu và miền khả thi đáp ứng các điều kiện lồi thích hợp, mọi cực tiểu cục bộ của bài toán lồi cũng là cực tiểu toàn cục. Tuy nhiên, nhiều bài toán thực tế có biến rời rạc, hàm không lồi hoặc không gian tìm kiếm rất lớn, khiến việc tìm nghiệm tối ưu trở nên khó khăn.

### 5.3. Một số phương pháp thường gặp

- **Quy hoạch tuyến tính:** tối ưu hàm mục tiêu tuyến tính với các ràng buộc tuyến tính.
- **Quy hoạch nguyên:** một phần hoặc toàn bộ biến quyết định phải nhận giá trị nguyên, phù hợp với quyết định bật/tắt hoặc số lượng tác vụ.
- **Phương pháp gradient:** cập nhật nghiệm dựa trên đạo hàm, thường dùng khi hàm mục tiêu khả vi.
- **Tìm kiếm heuristic và metaheuristic:** tìm nghiệm tốt trong không gian lớn khi việc tìm tối ưu chính xác quá tốn kém. Các phương pháp này thường không bảo đảm tối ưu toàn cục.
- **Tối ưu nhiều mục tiêu:** cân bằng các tiêu chí cạnh tranh như tốc độ, chi phí, độ chính xác và mức tiêu thụ năng lượng.

### 5.4. Ví dụ phân bổ công việc

Giả sử một hệ thống cần phân bổ công việc cho hai máy chủ. Gọi \(x_1\) và \(x_2\) là số đơn vị công việc giao cho mỗi máy. Mỗi máy có giới hạn năng lực \(x_1\leq 8\), \(x_2\leq 6\), và hệ thống cần xử lý ít nhất 10 đơn vị công việc:

\[
x_1+x_2\geq10,\qquad x_1,x_2\geq0.
\]

Nếu chi phí cho mỗi đơn vị trên hai máy lần lượt là 3 và 2, mục tiêu là:

\[
\min 3x_1+2x_2.
\]

Vì máy thứ hai có chi phí thấp hơn và có thể xử lý tối đa 6 đơn vị, phương án chi phí thấp nhất trong mô hình đơn giản này là \(x_2=6\), \(x_1=4\), với tổng chi phí 24. Kết quả chỉ có ý nghĩa khi các giả định của ví dụ đúng: chi phí tuyến tính theo số đơn vị, hai máy xử lý độc lập và không có chi phí khởi tạo hay độ trễ truyền dữ liệu. Khi bổ sung các yếu tố đó, hàm mục tiêu hoặc ràng buộc cần được điều chỉnh.

### 5.5. Ứng dụng trong khoa học máy tính

- **Lập lịch và phân bổ tài nguyên:** chọn máy chủ, thời điểm và thứ tự thực thi để giảm thời gian chờ hoặc chi phí.
- **Tối ưu truy vấn và trình biên dịch:** chọn kế hoạch thực thi hoặc cách biến đổi chương trình để giảm tài nguyên sử dụng.
- **Định tuyến và mạng:** chọn đường đi theo độ trễ, dung lượng hoặc chi phí.
- **Học máy:** chọn tham số làm giảm hàm mất mát, đôi khi kèm regularization để hạn chế mô hình quá khớp.
- **Thiết kế hệ thống:** cân bằng các mục tiêu như thông lượng, độ tin cậy, năng lượng và chi phí vận hành.

Tối ưu hóa không tự quyết định mục tiêu nào là đúng. Người xây dựng hệ thống phải chọn hàm mục tiêu, xác định ràng buộc và hiểu hệ quả của việc ưu tiên một tiêu chí. Tối ưu sai thước đo có thể tạo ra kết quả rất tốt theo con số nhưng không tốt cho người dùng hoặc toàn hệ thống.

## 6. Bốn lĩnh vực kết hợp trong một bài toán

Trong thực tế, một bài toán thường cần nhiều công cụ toán học cùng lúc. Ví dụ, khi xây dựng hệ thống dự đoán nhu cầu:

1. **Đại số tuyến tính** biểu diễn mỗi quan sát thành vector đặc trưng, tập dữ liệu thành ma trận và mô hình thành các phép biến đổi.
2. **Xác suất** mô tả phân phối dữ liệu, độ bất định của dự đoán và khả năng một kịch bản xảy ra.
3. **Giải tích** tính gradient của hàm mất mát theo các tham số để biết cần thay đổi chúng theo hướng nào.
4. **Tối ưu hóa** sử dụng gradient hoặc phương pháp khác để tìm bộ tham số có hàm mất mát thấp, đồng thời có thể áp dụng ràng buộc hoặc regularization.

Một ví dụ khác là phân bổ tải cho cụm máy chủ. Xác suất giúp mô hình hóa lưu lượng đến và lỗi máy; đại số tuyến tính có thể biểu diễn kết nối và tải theo máy; giải tích hỗ trợ mô hình hóa sự thay đổi của tải theo thời gian; tối ưu hóa lựa chọn cách phân phối yêu cầu nhằm giảm độ trễ và tuân thủ giới hạn tài nguyên.

Sự kết hợp này cũng cho thấy các lĩnh vực có quan hệ với nền tảng toán rời rạc. Tập hợp xác định miền giá trị, hàm mô tả ánh xạ, quan hệ biểu diễn kết nối, logic diễn đạt điều kiện, còn chứng minh giúp kiểm tra tính đúng đắn của thuật toán. Khi mô hình chứa cả quyết định rời rạc và đại lượng liên tục, cần kết hợp nhiều cách biểu diễn thay vì ép toàn bộ bài toán vào một công cụ duy nhất.

## 7. Cách chọn công cụ toán học cho một vấn đề

Khi tiếp cận một bài toán mới, hãy bắt đầu từ câu hỏi cần trả lời:

| Dấu hiệu của bài toán | Công cụ nên xem xét | Câu hỏi cần làm rõ |
|---|---|---|
| Có nhiều kết quả có thể xảy ra hoặc dữ liệu nhiễu | Xác suất | Không gian mẫu và giả định về phân phối là gì? |
| Dữ liệu có nhiều thuộc tính hoặc phép biến đổi nhiều chiều | Đại số tuyến tính | Vector, ma trận và kích thước của chúng biểu diễn điều gì? |
| Đầu ra thay đổi theo tham số liên tục | Giải tích | Hàm có khả vi không, và đạo hàm cho biết điều gì? |
| Có nhiều phương án và tiêu chí đánh giá | Tối ưu hóa | Biến quyết định, hàm mục tiêu và ràng buộc là gì? |

Một quy trình thực hành có thể gồm:

1. **Phát biểu vấn đề:** mô tả đầu vào, đầu ra và quyết định cần đưa ra bằng ngôn ngữ rõ ràng.
2. **Xác định đại lượng:** phân biệt biến rời rạc, biến liên tục, dữ liệu quan sát và đại lượng chưa biết.
3. **Nêu giả định:** ghi rõ điều kiện độc lập, phân phối, thang đo, giới hạn tài nguyên hoặc quan hệ giữa các biến.
4. **Chọn mô hình:** dùng xác suất, vector và ma trận, đạo hàm hoặc bài toán tối ưu theo cấu trúc thực tế.
5. **Giải và kiểm tra:** kiểm tra đơn vị, kích thước, điều kiện biên, miền xác định và tính khả thi của nghiệm.
6. **Đánh giá trong thực tế:** so sánh dự đoán với dữ liệu, đo sai số, xem xét trường hợp ngoại lệ và cập nhật mô hình khi giả định không còn đúng.

## 8. Những nhầm lẫn cần tránh

- **Nhầm xác suất có điều kiện:** \(P(A\mid B)\) và \(P(B\mid A)\) thường khác nhau. Luôn xác định rõ điều kiện đã biết.
- **Xem kỳ vọng là kết quả chắc chắn:** kỳ vọng là trung bình theo mô hình; một lần chạy có thể khác xa giá trị đó.
- **Bỏ qua ý nghĩa của chiều vector:** hai vector có cùng số phần tử nhưng thứ tự đặc trưng khác nhau không thể tùy tiện thay thế nhau.
- **Nhầm đạo hàm bằng không với tối ưu toàn cục:** điểm có gradient bằng không có thể là cực tiểu cục bộ, cực đại cục bộ hoặc điểm yên ngựa.
- **Bỏ quên ràng buộc:** nghiệm tối ưu của hàm mục tiêu nhưng vi phạm giới hạn tài nguyên không phải phương án sử dụng được.
- **Tối ưu một chỉ số đơn lẻ:** giảm độ trễ trung bình có thể làm tăng chi phí hoặc khiến một nhóm yêu cầu bị chậm hơn; cần chọn thước đo phản ánh mục tiêu thực.
- **Không kiểm tra giả định:** mô hình toán học chỉ đáng tin trong phạm vi các giả định và dữ liệu hỗ trợ nó.

## 9. Bài tập tự kiểm tra

**Bài 1 — Xác suất.** Một dịch vụ có xác suất một yêu cầu bị lỗi là 0.02. Giả sử các yêu cầu độc lập và có cùng xác suất lỗi, xác suất cả hai yêu cầu liên tiếp đều thành công là bao nhiêu?

*Gợi ý:* xác suất một yêu cầu thành công là \(0.98\); dùng quy tắc nhân cho hai biến cố độc lập. Kết quả là \(0.98^2=0.9604\).

**Bài 2 — Đại số tuyến tính.** Vector đặc trưng là \(\mathbf{x}=[2,3]^T\), vector trọng số là \(\mathbf{w}=[4,1]^T\). Điểm số \(\mathbf{w}^T\mathbf{x}\) bằng bao nhiêu?

*Gợi ý:* tính tích vô hướng \(4\times2+1\times3=11\).

**Bài 3 — Giải tích.** Với hàm mất mát một biến \(L(\theta)=(\theta-5)^2\), đạo hàm là gì và tại \(\theta=2\), gradient chỉ hướng tăng hay giảm?

*Gợi ý:* \(L'(\theta)=2(\theta-5)\), nên tại 2 đạo hàm bằng \(-6\). Muốn giảm hàm tại điểm này, cập nhật theo hướng ngược dấu gradient, tức tăng \(\theta\) với bước đủ nhỏ.

**Bài 4 — Tối ưu hóa.** Một công việc cần ít nhất 12 đơn vị năng lực. Máy A cung cấp tối đa 7 đơn vị với chi phí 4 mỗi đơn vị; máy B cung cấp tối đa 8 đơn vị với chi phí 3 mỗi đơn vị. Nếu chi phí tuyến tính và không có chi phí khác, hãy xác định số đơn vị nên giao cho mỗi máy để chi phí nhỏ nhất.

*Gợi ý:* đặt \(x_A+x_B\geq12\), \(0\leq x_A\leq7\), \(0\leq x_B\leq8\), tối thiểu hóa \(4x_A+3x_B\). Ưu tiên dùng hết năng lực máy B rẻ hơn: \(x_B=8\), \(x_A=4\), tổng chi phí bằng 40.

**Bài 5 — Kết hợp.** Khi huấn luyện một mô hình phân loại từ dữ liệu có nhiều đặc trưng, hãy giải thích vai trò của vector/ma trận, xác suất, gradient và tối ưu hóa.

*Gợi ý:* vector/ma trận biểu diễn mẫu và tham số; xác suất mô tả đầu ra hoặc độ bất định; gradient đo hướng thay đổi của hàm mất mát; tối ưu hóa dùng thông tin đó để điều chỉnh tham số.

## 10. Kết luận học tập

Xác suất giúp suy luận khi có bất định; đại số tuyến tính giúp biểu diễn và biến đổi dữ liệu nhiều chiều; giải tích giúp hiểu sự thay đổi và tính tích lũy; tối ưu hóa giúp lựa chọn phương án theo mục tiêu và ràng buộc. Giá trị của chúng trong khoa học máy tính đến từ việc biến một tình huống thực tế thành mô hình có thể phân tích, tính toán và kiểm chứng.

Khi áp dụng, luôn giải thích được mỗi biến đại diện cho điều gì, giả định nào đang được sử dụng, kết quả có ý nghĩa gì và giới hạn của mô hình nằm ở đâu. Đó là cách kết nối ký hiệu toán học với tư duy thuật toán và thiết kế hệ thống đáng tin cậy.
