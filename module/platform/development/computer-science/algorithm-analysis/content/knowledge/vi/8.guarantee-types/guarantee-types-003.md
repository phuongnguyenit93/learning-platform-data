# Trường hợp trung bình cần một phân bố đầu vào cụ thể

Khi đánh giá một thuật toán, ta thường quan tâm đến thời gian chạy trong trường hợp xấu nhất. Tuy nhiên, trong nhiều ứng dụng, đầu vào không xuất hiện tùy ý: dữ liệu có quy luật, truy vấn có tần suất khác nhau và một số cấu trúc thường gặp hơn cấu trúc khác. Khi đó, **phân tích trường hợp trung bình** giúp ước lượng chi phí mà thuật toán thường phải trả theo một mô hình đầu vào đã xác định.

Điểm cốt yếu là phải nêu rõ phân bố đầu vào. “Trung bình” không có nghĩa là lấy vài lần chạy rồi tính trung bình, cũng không tự động có nghĩa là mọi đầu vào cùng kích thước có khả năng xuất hiện như nhau. Kết quả trung bình phụ thuộc vào xác suất gán cho từng đầu vào. Nếu thay đổi phân bố, kết luận có thể thay đổi đáng kể.

## 1. Ba cách nhìn về chi phí thuật toán

Với một kích thước đầu vào \(n\), gọi \(\mathcal I_n\) là tập các đầu vào hợp lệ có kích thước đó. Với thuật toán xác định, ký hiệu \(T(x)\) là chi phí khi xử lý đầu vào \(x\).

Ba đại lượng thường gặp là:

- **Trường hợp tốt nhất:** chi phí nhỏ nhất trên các đầu vào hợp lệ có kích thước \(n\).
- **Trường hợp xấu nhất:** chi phí lớn nhất trên các đầu vào hợp lệ có kích thước \(n\).
- **Trường hợp trung bình:** chi phí kỳ vọng khi đầu vào được chọn theo một phân bố xác suất đã chỉ rõ.

Có thể viết:

\[
T_{\mathrm{best}}(n)=\min_{x\in\mathcal I_n}T(x)
\]

\[
T_{\mathrm{worst}}(n)=\max_{x\in\mathcal I_n}T(x)
\]

Nếu \(D_n(x)\) là xác suất đầu vào \(x\) được chọn, chi phí trung bình là:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{X\sim D_n}[T(X)]
=\sum_{x\in\mathcal I_n}D_n(x)T(x)
\]

Các xác suất phải thỏa:

\[
D_n(x)\geq0,\qquad
\sum_{x\in\mathcal I_n}D_n(x)=1
\]

Công thức cho thấy trường hợp trung bình không chỉ phụ thuộc vào thuật toán và kích thước \(n\), mà còn phụ thuộc vào phân bố \(D_n\).

### 1.1. Phân bố đều chỉ là một lựa chọn

Nếu mọi đầu vào trong \(\mathcal I_n\) có xác suất như nhau, phân bố là đều và:

\[
D_n(x)=\frac{1}{|\mathcal I_n|}
\]

Khi đó:

\[
T_{\mathrm{avg}}(n)
=\frac{1}{|\mathcal I_n|}
\sum_{x\in\mathcal I_n}T(x)
\]

Đây là công thức trung bình cộng quen thuộc. Tuy nhiên, nó chỉ đúng khi ta thực sự giả định mọi đầu vào trong tập đang xét có xác suất bằng nhau.

Ví dụ, nếu đầu vào là một hoán vị của \(n\) phần tử phân biệt, ta có thể giả định mọi hoán vị trong \(n!\) hoán vị xuất hiện như nhau. Nhưng với truy vấn tìm kiếm trong một danh sách người dùng, các khóa được hỏi có thể tập trung vào một nhóm nhỏ. Giả định phân bố đều khi đó có thể không phản ánh tải thực tế.

### 1.2. Phân bố có thể thay đổi theo kích thước

Trong phân tích tiệm cận, ta thường xét một họ phân bố \(D_n\), mỗi phân bố ứng với kích thước \(n\). Không nhất thiết phân bố ở kích thước lớn là bản phóng to của phân bố ở kích thước nhỏ.

Chẳng hạn, hệ thống có thể lưu dữ liệu ngày càng nhiều nhưng tỷ lệ truy vấn vào các bản ghi gần đây cũng tăng. Khi đó, xác suất một truy vấn trỏ đến từng vị trí có thể thay đổi theo \(n\). Muốn khẳng định \(T_{\mathrm{avg}}(n)=O(f(n))\), cần phân tích kỳ vọng dưới đúng họ phân bố đã chọn khi \(n\) tăng.

## 2. Vì sao phải nêu phân bố đầu vào?

Một thuật toán có thể xử lý hai đầu vào cùng kích thước với chi phí rất khác nhau. Nếu các đầu vào có chi phí khác nhau, việc tính trung bình cần biết mỗi loại xuất hiện thường xuyên đến mức nào.

Xét một thuật toán có hai kiểu đầu vào:

- Kiểu A có chi phí \(n\).
- Kiểu B có chi phí \(n^2\).

Nếu kiểu B xuất hiện với xác suất \(1/n\), còn kiểu A xuất hiện với xác suất \(1-1/n\), chi phí kỳ vọng là:

\[
\mathbb E[T]
=\left(1-\frac1n\right)n+\frac1n n^2
=2n-1
=\Theta(n)
\]

Nếu kiểu B luôn xuất hiện, chi phí trung bình lại là \(\Theta(n^2)\). Cùng một thuật toán và cùng kích thước đầu vào, chỉ thay phân bố đã làm thay đổi bậc tăng của chi phí trung bình.

Vì vậy, phát biểu “thuật toán chạy trung bình \(O(n)\)” chưa đủ thông tin nếu không nói trung bình trên tập đầu vào nào và theo xác suất nào.

Một phân bố đầu vào cụ thể cần xác định ít nhất:

1. **Miền đầu vào:** những cấu trúc nào được xem là hợp lệ?
2. **Kích thước:** đang xét các đầu vào có cùng \(n\), hay kích thước cũng là một biến ngẫu nhiên?
3. **Xác suất:** mỗi đầu vào hoặc mỗi lớp đầu vào có xác suất bao nhiêu?
4. **Nguồn giả định:** phân bố đến từ mô hình toán học, yêu cầu bài toán, dữ liệu quan sát hay mô hình tải của ứng dụng?
5. **Phạm vi kết luận:** kết quả chỉ đúng dưới phân bố này hay còn đúng với một nhóm phân bố rộng hơn?

## 3. Ví dụ: tìm kiếm tuần tự

Giả sử một mảng có \(n\) phần tử và thuật toán tìm kiếm tuần tự kiểm tra từ trái sang phải. Nếu khóa cần tìm ở vị trí \(j\), với vị trí được đánh số từ 1, thuật toán thực hiện \(j\) phép so sánh. Nếu khóa không xuất hiện, thuật toán kiểm tra cả \(n\) phần tử.

### 3.1. Khóa luôn xuất hiện và vị trí phân bố đều

Giả sử khóa chắc chắn có trong mảng và vị trí của nó có xác suất như nhau ở cả \(n\) vị trí:

\[
P(X=j)=\frac1n,\qquad 1\leq j\leq n
\]

Số phép so sánh kỳ vọng là:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{j=1}^{n}P(X=j)\cdot j\\
&=\frac1n\sum_{j=1}^{n}j\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Do đó:

\[
\mathbb E[C]=\Theta(n)
\]

Trong mô hình này, chi phí trung bình vẫn tuyến tính theo \(n\), dù trung bình chỉ bằng khoảng một nửa số phép so sánh của trường hợp xấu nhất.

### 3.2. Khóa có thể không xuất hiện

Gọi \(p_0\) là xác suất khóa không xuất hiện. Với \(1\leq j\leq n\), gọi \(p_j\) là xác suất khóa xuất hiện ở vị trí \(j\). Ta có:

\[
p_0+\sum_{j=1}^{n}p_j=1
\]

Số phép so sánh kỳ vọng là:

\[
\mathbb E[C]
=p_0n+\sum_{j=1}^{n}p_jj
\]

Nếu xác suất không xuất hiện lớn, thành phần \(p_0n\) có thể chiếm phần lớn chi phí. Nếu truy vấn thường trúng các vị trí đầu, số phép so sánh kỳ vọng có thể thấp hơn nhiều.

### 3.3. Hai phân bố, hai kết quả

Xét hai mô hình đều bảo đảm khóa có trong mảng:

- **Mô hình đều:** mỗi vị trí có xác suất \(1/n\). Khi đó \(\mathbb E[C]=(n+1)/2=\Theta(n)\).
- **Mô hình tập trung:** khóa ở vị trí 1 với xác suất \(1-1/n\), ở vị trí \(n\) với xác suất \(1/n\). Khi đó:

\[
\mathbb E[C]
=\left(1-\frac1n\right)\cdot1+\frac1n\cdot n
=2-\frac1n
=\Theta(1)
\]

Thuật toán không thay đổi và trường hợp xấu nhất vẫn cần \(n\) phép so sánh. Tuy nhiên, chi phí trung bình chuyển từ tuyến tính sang hằng số vì phân bố truy vấn đã thay đổi.

Ví dụ này cho thấy kết quả trung bình là kết luận có điều kiện. Nó không phải một thuộc tính chỉ do mã nguồn quyết định.

## 4. Cách xây dựng phân bố đầu vào

Phân bố nên xuất phát từ bản chất bài toán hoặc cách hệ thống được sử dụng. Có một số cách xây dựng thường gặp.

### 4.1. Mô hình ngẫu nhiên tự nhiên

Một số bài toán có mô hình ngẫu nhiên rõ ràng:

- Hoán vị ngẫu nhiên: mọi thứ tự của \(n\) phần tử phân biệt có xác suất như nhau.
- Chuỗi bit ngẫu nhiên: mỗi bit độc lập nhận 0 hoặc 1 với xác suất \(1/2\).
- Đồ thị ngẫu nhiên: mỗi cạnh có thể được chọn theo một xác suất hoặc theo một mô hình sinh đồ thị cụ thể.
- Tập con ngẫu nhiên: mỗi phần tử được chọn độc lập với một xác suất đã cho.

Các mô hình này hữu ích khi giả định phù hợp với cách dữ liệu được sinh ra hoặc khi cần một mô hình chuẩn để so sánh thuật toán. Cần nêu rõ các giả định độc lập, xác suất và miền giá trị.

### 4.2. Mô hình dựa trên tải thực tế

Trong hệ thống đang vận hành, có thể xây dựng phân bố từ dữ liệu quan sát:

- Tần suất các loại truy vấn.
- Tỷ lệ khóa được tìm thấy và không tìm thấy.
- Tỷ lệ dữ liệu rỗng, nhỏ, lớn hoặc có cấu trúc đặc biệt.
- Tần suất truy cập theo bản ghi, vùng dữ liệu hoặc thời điểm.
- Tỷ lệ lỗi, thử lại và yêu cầu hủy.

Ví dụ, nếu 70% truy vấn tìm kiếm nhắm đến 10% bản ghi phổ biến nhất, mô hình đều trên tất cả bản ghi sẽ đánh giá sai tải truy vấn. Có thể dùng tần suất quan sát làm ước lượng xác suất, sau đó tính chi phí có trọng số theo tần suất.

Dữ liệu quan sát cần được lấy mẫu phù hợp. Log chỉ ghi lại yêu cầu thành công có thể bỏ qua truy vấn lỗi; dữ liệu thu trong một khoảng thời gian ngắn có thể không đại diện cho mùa cao điểm. Phân bố cần gắn với thời gian, nhóm người dùng và điều kiện vận hành mà kết luận muốn mô tả.

### 4.3. Phân bố hỗn hợp

Nhiều ứng dụng có nhiều nhóm đầu vào. Ta có thể mô tả bằng các lớp \(E_1,\ldots,E_m\), với xác suất \(p_i\) cho mỗi lớp và chi phí trung bình có điều kiện \(\mathbb E[T\mid E_i]\).

Khi đó:

\[
\mathbb E[T]
=\sum_{i=1}^{m}p_i\,\mathbb E[T\mid E_i]
\]

Ví dụ, một dịch vụ có thể nhận truy vấn ngắn, truy vấn dài và truy vấn không tìm thấy. Thay vì giả định một loại truy vấn đại diện cho tất cả, ta tính chi phí của từng nhóm rồi kết hợp theo tỷ lệ xuất hiện.

## 5. Phân tích kỳ vọng bằng biến chỉ thị

Một kỹ thuật hữu ích để tính chi phí trung bình là biểu diễn tổng chi phí thành tổng các biến chỉ thị.

Biến chỉ thị \(I_i\) nhận giá trị:

\[
I_i=
\begin{cases}
1,&\text{khi sự kiện }i\text{ xảy ra}\\
0,&\text{khi sự kiện }i\text{ không xảy ra}
\end{cases}
\]

Nếu chi phí tổng \(C\) bằng số sự kiện xảy ra:

\[
C=\sum_{i=1}^{m}I_i
\]

thì tính tuyến tính của kỳ vọng cho ta:

\[
\mathbb E[C]
=\sum_{i=1}^{m}\mathbb E[I_i]
=\sum_{i=1}^{m}P(I_i=1)
\]

Điểm thuận lợi là công thức này không yêu cầu các sự kiện độc lập. Chỉ cần xác định xác suất từng sự kiện xảy ra.

Ví dụ, giả sử thuật toán thực hiện một thao tác kiểm tra cho mỗi vị trí \(i\) nếu quá trình chạy còn đi đến vị trí đó. Đặt \(I_i=1\) khi vị trí \(i\) được kiểm tra. Tổng số phép kiểm tra là \(C=\sum_i I_i\). Khi đó:

\[
\mathbb E[C]=\sum_i P(\text{thuật toán kiểm tra vị trí }i)
\]

Cách tính này đôi khi dễ hơn việc liệt kê toàn bộ đầu vào và cộng chi phí của từng đầu vào.

## 6. Trường hợp trung bình và thuật toán ngẫu nhiên

Hai nguồn ngẫu nhiên khác nhau thường bị nhầm lẫn:

1. **Đầu vào ngẫu nhiên:** thuật toán xác định nhận đầu vào được lấy theo phân bố \(D_n\).
2. **Thuật toán ngẫu nhiên:** với một đầu vào cố định, thuật toán tự đưa ra lựa chọn ngẫu nhiên trong quá trình chạy.

Với thuật toán ngẫu nhiên, ký hiệu \(R\) là các lựa chọn ngẫu nhiên nội bộ và \(T(x,R)\) là chi phí trên đầu vào \(x\). Kỳ vọng theo lựa chọn ngẫu nhiên là:

\[
\mathbb E_R[T(x,R)]
\]

Đây là chi phí kỳ vọng của thuật toán trên một đầu vào cố định. Nó chưa phải trung bình theo phân bố đầu vào.

Nếu cả đầu vào và lựa chọn nội bộ đều ngẫu nhiên, ta có:

\[
\mathbb E_{X\sim D_n,R}[T(X,R)]
=
\sum_{x\in\mathcal I_n}
D_n(x)\,\mathbb E_R[T(x,R)]
\]

### 6.1. Ví dụ: quicksort chọn chốt ngẫu nhiên

Quicksort có thể chọn phần tử chốt một cách ngẫu nhiên. Với một đầu vào cố định gồm các khóa phân biệt, nếu mỗi lần chọn chốt đều ngẫu nhiên đều trên đoạn đang xét, số phép so sánh kỳ vọng là \(O(n\log n)\).

Kết quả này lấy kỳ vọng theo các lựa chọn chốt của thuật toán. Nó không đòi hỏi đầu vào phải là một hoán vị ngẫu nhiên. Đây là bảo đảm kỳ vọng theo ngẫu nhiên nội bộ.

Một cách phân tích khác là xét quicksort xác định luôn chọn phần tử đầu làm chốt, nhưng giả định đầu vào là một hoán vị ngẫu nhiên. Khi đó, chi phí trung bình được tính theo phân bố hoán vị. Hai lập luận có nguồn ngẫu nhiên khác nhau dù có thể dẫn đến cùng bậc tăng kỳ vọng.

Vì vậy, khi đọc phát biểu “quicksort chạy trung bình \(O(n\log n)\)”, cần hỏi rõ: trung bình theo thứ tự đầu vào, theo lựa chọn chốt, hay theo cả hai?

## 7. Kỳ vọng không phải bảo đảm cho từng lần chạy

Kỳ vọng là một đại lượng trung bình có trọng số. Nó không nói rằng mọi lần chạy đều có chi phí gần giá trị kỳ vọng.

Ví dụ, giả sử một thuật toán có chi phí:

- \(n^2\) với xác suất \(1/n\);
- \(n\) với xác suất \(1-1/n\).

Kỳ vọng là:

\[
\begin{aligned}
\mathbb E[T]
&=\frac1n n^2+\left(1-\frac1n\right)n\\
&=2n-1\\
&=O(n)
\end{aligned}
\]

Dù chi phí kỳ vọng tuyến tính, vẫn có xác suất \(1/n\) để một lần chạy tốn \(\Theta(n^2)\). Nếu hệ thống có yêu cầu độ trễ nghiêm ngặt, sự kiện hiếm nhưng chậm có thể quan trọng.

Vì vậy, trong một số bối cảnh cần xem thêm:

- **Phân vị:** chẳng hạn thời gian ở phân vị 95 hoặc 99.
- **Phương sai và độ lệch chuẩn:** mức độ biến động quanh kỳ vọng.
- **Cận xác suất cao:** một phát biểu như \(P(T>f(n))\leq\delta(n)\).
- **Trường hợp xấu nhất:** mức chi phí tối đa có thể xảy ra.

Một thuật toán có kỳ vọng tốt không tự động có độ trễ đuôi tốt hoặc trường hợp xấu nhất tốt.

## 8. Phân biệt trung bình, kỳ vọng và phân tích khấu hao

Các thuật ngữ này đều có thể liên quan đến việc lấy trung bình, nhưng ý nghĩa khác nhau.

| Khái niệm | Trung bình trên đối tượng nào? | Có cần phân bố xác suất? |
|---|---|---|
| Trường hợp trung bình | Các đầu vào có cùng kích thước | Có |
| Kỳ vọng của thuật toán ngẫu nhiên | Các lựa chọn ngẫu nhiên nội bộ, với đầu vào cố định | Có phân bố cho lựa chọn ngẫu nhiên |
| Phân tích khấu hao | Một dãy thao tác trên cấu trúc dữ liệu | Không nhất thiết |

Trong phân tích khấu hao, ta chứng minh tổng chi phí của mọi dãy thao tác hợp lệ có độ dài \(m\) được chặn bởi một hàm nào đó. Chi phí trung bình khấu hao trên mỗi thao tác là tổng chi phí chia cho số thao tác, nhưng đây là bảo đảm cho dãy thao tác theo mô hình đã chọn, không phải kỳ vọng theo phân bố đầu vào.

Ví dụ, thao tác trên một cấu trúc dữ liệu có thể thỉnh thoảng tốn \(O(n)\), nhưng một dãy \(m\) thao tác có tổng chi phí \(O(m)\). Khi đó, chi phí khấu hao là \(O(1)\) mỗi thao tác. Ta không cần giả định thao tác đắt xuất hiện với xác suất thấp; lập luận phải đúng với mọi dãy hợp lệ.

## 9. Cách trình bày một kết quả trường hợp trung bình

Một kết quả có thể kiểm chứng cần nêu rõ:

1. **Đầu vào:** cấu trúc và miền hợp lệ.
2. **Tham số kích thước:** \(n\) đo số phần tử, số bit, số đỉnh hay đại lượng nào.
3. **Phân bố:** xác suất của từng đầu vào hoặc quy tắc sinh đầu vào.
4. **Chi phí:** số phép so sánh, phép toán, thời gian, bộ nhớ hay đại lượng nào được tính.
5. **Phép tính kỳ vọng:** cách kết hợp chi phí với xác suất.
6. **Kết luận tiệm cận:** bậc tăng khi \(n\) tăng dưới họ phân bố đã nêu.
7. **Giới hạn:** những loại đầu vào hoặc tải nào không được mô hình bao phủ.

Ví dụ, một kết luận rõ ràng có dạng:

> Xét tìm kiếm tuần tự trên mảng gồm \(n\) phần tử. Giả sử khóa luôn xuất hiện và vị trí của khóa phân bố đều trên \(n\) vị trí. Số phép so sánh kỳ vọng là \((n+1)/2\), do đó chi phí trung bình là \(\Theta(n)\). Trường hợp xấu nhất vẫn là \(n\) phép so sánh.

Cách trình bày này cho người đọc biết chính xác điều kiện làm nên kết quả.

## 10. Quy trình phân tích trường hợp trung bình

Có thể thực hiện theo các bước sau:

1. **Cố định kích thước.** Xác định tập \(\mathcal I_n\) gồm các đầu vào hợp lệ có kích thước \(n\).
2. **Chọn phân bố.** Xác định \(D_n\), nêu rõ xác suất hoặc quy tắc sinh mỗi lớp đầu vào.
3. **Xác định chi phí trên từng đầu vào.** Đếm số phép toán hoặc mô tả \(T(x)\).
4. **Tính kỳ vọng.** Dùng tổng có trọng số hoặc biến chỉ thị để đơn giản hóa phép tính.
5. **Phân tích theo \(n\).** Rút gọn biểu thức và xác định bậc tăng tiệm cận.
6. **So sánh với các bảo đảm khác.** Đặt kết quả cạnh trường hợp tốt nhất và xấu nhất để thấy phạm vi biến động.
7. **Kiểm tra độ nhạy.** Thay đổi phân bố hợp lý và xem kết luận có còn giữ nguyên không.
8. **Nêu giới hạn sử dụng.** Không áp dụng kết quả ra ngoài miền đầu vào và phân bố đã giả định nếu chưa có chứng minh bổ sung.

Nếu dùng dữ liệu thực nghiệm để ước lượng phân bố, nên ghi rõ nguồn dữ liệu, khoảng thời gian, cách lấy mẫu và các nhóm đầu vào có thể bị thiếu. Một phân bố đo được là mô hình của tải đã quan sát; nó có thể thay đổi khi hành vi người dùng hoặc môi trường thay đổi.

## 11. Bài tập tự luyện

1. Một thuật toán xử lý đầu vào có chi phí \(n\) ở loại A và \(n^2\) ở loại B. Loại B xuất hiện với xác suất \(1/n\). Hãy tính chi phí kỳ vọng và so sánh với trường hợp B luôn xuất hiện.
2. Một phép tìm kiếm tuần tự luôn tìm thấy khóa trong mảng \(n\) phần tử. Nếu vị trí khóa phân bố đều, hãy tính số phép so sánh kỳ vọng.
3. Với tìm kiếm tuần tự, giả sử khóa ở vị trí 1 với xác suất \(1-1/n\), ở vị trí \(n\) với xác suất \(1/n\). Hãy tính kỳ vọng và giải thích vì sao trường hợp xấu nhất không đổi.
4. Hãy nêu một ví dụ về phân bố đầu vào đều không phù hợp với tải thực tế của một ứng dụng.
5. Giải thích sự khác nhau giữa kỳ vọng theo lựa chọn ngẫu nhiên của quicksort và trường hợp trung bình của quicksort xác định trên hoán vị ngẫu nhiên.
6. Một thuật toán có chi phí \(n^2\) với xác suất \(1/n\) và \(n\) với xác suất còn lại. Vì sao kết luận kỳ vọng \(O(n)\) không bảo đảm mọi lần chạy đều tuyến tính?
7. Một cấu trúc dữ liệu có thao tác đắt thỉnh thoảng và được phân tích khấu hao \(O(1)\) mỗi thao tác. Vì sao không cần giả định một phân bố xác suất để đưa ra bảo đảm này?

Phân tích trường hợp trung bình có ý nghĩa khi mô hình xác suất phản ánh đúng loại đầu vào mà ta muốn đánh giá. Phân bố là một phần của giả định toán học và phải được công bố cùng kết quả. Khi tính kỳ vọng có trọng số, phân biệt nguồn ngẫu nhiên và kiểm tra thêm các trường hợp hiếm, ta có thể sử dụng kết quả trung bình một cách chính xác và có giới hạn rõ ràng.
