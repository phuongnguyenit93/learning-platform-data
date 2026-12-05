# Trường hợp trung bình cần một phân bố đầu vào cụ thể

Khi phân tích một thuật toán, ta thường muốn biết nó chạy nhanh đến đâu trên những đầu vào mà chương trình sẽ gặp trong thực tế. Cận xấu nhất cho biết mức chi phí lớn nhất có thể xảy ra; cận tốt nhất cho biết trường hợp thuận lợi nhất. Nhưng hai cận này chưa mô tả được mức chi phí thường gặp nếu một số đầu vào xuất hiện thường xuyên hơn những đầu vào khác.

**Phân tích trường hợp trung bình (average-case analysis)** tính chi phí kỳ vọng của thuật toán theo một phân bố xác suất trên các đầu vào có cùng kích thước. Vì vậy, nói “thời gian trung bình là \(O(n)\)” vẫn chưa đủ nếu chưa nêu đầu vào được lấy theo phân bố nào. Phân bố đều trên mọi đầu vào hợp lệ, phân bố theo vị trí phần tử được tìm và phân bố thu thập từ một hệ thống thực tế có thể dẫn đến các kết quả khác nhau.

Bài học thuộc chương **Các loại bảo đảm** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, trọng tâm là xác định phân bố đầu vào, xây dựng biến ngẫu nhiên biểu diễn chi phí và tính kỳ vọng một cách có căn cứ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trường hợp tốt nhất, xấu nhất và trung bình.
- Giải thích vì sao phân tích trung bình phải nêu rõ phân bố đầu vào.
- Viết chi phí trung bình dưới dạng kỳ vọng theo phân bố \(D_n\).
- Tính chi phí trung bình của tìm kiếm tuyến tính dưới các giả định khác nhau.
- Phân biệt kỳ vọng theo đầu vào với kỳ vọng do thuật toán ngẫu nhiên.
- Đánh giá giới hạn của kỳ vọng và cách kiểm chứng mô hình bằng dữ liệu thực nghiệm.

## 1. Ba cách nhìn về chi phí của một thuật toán

Gọi \(A\) là một thuật toán và \(x\) là một đầu vào hợp lệ. Ký hiệu \(T_A(x)\) là chi phí thời gian của thuật toán trên chính đầu vào đó, theo một mô hình tính toán đã chọn.

Với các đầu vào có kích thước \(n\), ta thường xét:

- **Trường hợp tốt nhất:** chi phí nhỏ nhất trong các đầu vào kích thước \(n\).
- **Trường hợp xấu nhất:** chi phí lớn nhất trong các đầu vào kích thước \(n\).
- **Trường hợp trung bình:** chi phí kỳ vọng khi đầu vào được chọn theo một phân bố xác suất đã xác định.

Nếu \(\mathcal I_n\) là tập các đầu vào hợp lệ có kích thước \(n\), thì:

\[
T_{\mathrm{best}}(n)=\min_{x\in\mathcal I_n}T_A(x)
\]

\[
T_{\mathrm{worst}}(n)=\max_{x\in\mathcal I_n}T_A(x)
\]

Hai biểu thức trên chỉ phụ thuộc vào tập đầu vào và chi phí của thuật toán. Để định nghĩa trường hợp trung bình, ta cần thêm một phân bố xác suất trên \(\mathcal I_n\).

## 2. Phân bố đầu vào là gì?

Một phân bố đầu vào mô tả xác suất xuất hiện của từng đầu vào hoặc từng nhóm đầu vào. Ký hiệu \(D_n\) là phân bố trên các đầu vào hợp lệ có kích thước \(n\).

Với tập đầu vào rời rạc, đặt:

\[
P_{D_n}(x)=\Pr[X=x]
\]

trong đó \(X\) là biến ngẫu nhiên biểu diễn đầu vào được lấy theo phân bố \(D_n\). Các xác suất phải không âm và tổng trên mọi đầu vào hợp lệ bằng 1:

\[
\sum_{x\in\mathcal I_n}P_{D_n}(x)=1
\]

Chi phí trung bình của thuật toán \(A\) theo phân bố \(D_n\) là:

\[
\boxed{
T_{\mathrm{avg}}(n;D_n)
=\mathbb E_{X\sim D_n}[T_A(X)]
=\sum_{x\in\mathcal I_n}P_{D_n}(x)T_A(x)
}
\]

Mỗi đầu vào đóng góp chi phí của nó nhân với xác suất xuất hiện. Đầu vào thường gặp có trọng số lớn hơn; đầu vào hiếm gặp có trọng số nhỏ hơn.

Khi phân tích tiệm cận, ta thường xét một họ phân bố \(\{D_n\}\), nghĩa là mỗi kích thước \(n\) có một phân bố tương ứng. Kết luận như \(T_{\mathrm{avg}}(n;D_n)\in O(f(n))\) phải được hiểu là cận theo họ phân bố đã nêu.

### Phân bố đều chỉ là một lựa chọn

Nếu mọi đầu vào trong \(\mathcal I_n\) có xác suất như nhau, ta có phân bố đều:

\[
P_{D_n}(x)=\frac{1}{|\mathcal I_n|}
\]

Khi đó:

\[
T_{\mathrm{avg}}(n;D_n)
=\frac{1}{|\mathcal I_n|}
\sum_{x\in\mathcal I_n}T_A(x)
\]

Nhưng “mọi đầu vào có xác suất như nhau” không phải một giả định tự nhiên cho mọi ứng dụng. Chẳng hạn, các chuỗi ký tự có thể không xuất hiện đồng đều; các đồ thị thực tế có thể thiên về đồ thị thưa; một số vị trí trong mảng có thể được truy vấn thường xuyên hơn vị trí khác.

Phải nói rõ phân bố đều trên tập nào. Phân bố đều trên mọi chuỗi độ dài \(n\), mọi hoán vị của \(n\) phần tử, mọi mảng có giá trị trong một miền hữu hạn hay mọi đồ thị có \(n\) đỉnh là các mô hình khác nhau.

## 3. Ví dụ đầy đủ: tìm kiếm tuyến tính

Cho mảng \(A\) gồm \(n\) phần tử phân biệt và một giá trị cần tìm \(x\). Thuật toán kiểm tra lần lượt từ đầu mảng:

~~~text
LINEAR-SEARCH(A, x):
    for i = 1 to n:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Gọi \(C\) là số phép so sánh giữa phần tử mảng và \(x\).

- Nếu \(x\) ở vị trí \(i\), thuật toán thực hiện \(i\) phép so sánh.
- Nếu \(x\) không có trong mảng, thuật toán thực hiện \(n\) phép so sánh.

Vì vậy, trường hợp tốt nhất là 1 phép so sánh và trường hợp xấu nhất là \(n\) phép so sánh.

### Trường hợp A: chắc chắn tìm thấy và vị trí đều nhau

Giả sử \(x\) chắc chắn xuất hiện đúng một lần và mỗi vị trí từ 1 đến \(n\) có xác suất như nhau:

\[
\Pr[X\text{ ở vị trí }i]=\frac1n
\]

Kỳ vọng số phép so sánh là:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{i=1}^{n}i\cdot\frac1n\\
&=\frac1n\sum_{i=1}^{n}i\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Do đó:

\[
\mathbb E[C]\in\Theta(n)
\]

Trong mô hình này, tìm kiếm tuyến tính có số phép so sánh trung bình khoảng một nửa số phần tử. Tuy nhiên, kết quả vẫn tuyến tính theo \(n\), cùng bậc với trường hợp xấu nhất.

### Trường hợp B: xác suất không tìm thấy là đáng kể

Giả sử xác suất tìm thấy \(x\) là \(p\). Nếu tìm thấy, vị trí xuất hiện được phân bố đều trong \(n\) vị trí. Nếu không tìm thấy, thuật toán phải kiểm tra cả \(n\) phần tử.

Khi đó:

\[
\mathbb E[C]
=p\frac{n+1}{2}+(1-p)n
\]

Nếu \(p\) là một hằng số độc lập với \(n\), kỳ vọng vẫn thuộc \(\Theta(n)\). Nếu \(p\) thay đổi theo \(n\), cần giữ biểu thức đầy đủ để phân tích.

Ví dụ, nếu \(p=0.8\), phần lớn truy vấn tìm thấy giá trị, nhưng 20% truy vấn không tìm thấy vẫn cần quét toàn bộ mảng. Không thể bỏ qua nhóm đầu vào này khi tính kỳ vọng.

### Trường hợp C: vị trí có xác suất khác nhau

Gọi \(p_i\) là xác suất giá trị xuất hiện ở vị trí \(i\), và \(p_0\) là xác suất giá trị không xuất hiện. Khi đó:

\[
p_0+\sum_{i=1}^{n}p_i=1
\]

Số phép so sánh kỳ vọng là:

\[
\boxed{
\mathbb E[C]=np_0+\sum_{i=1}^{n}i\,p_i
}
\]

Nếu các vị trí đầu mảng có xác suất lớn, kỳ vọng có thể nhỏ hơn đáng kể so với trường hợp vị trí đều nhau. Nếu xác suất tập trung ở cuối mảng hoặc ở trường hợp không tìm thấy, chi phí trung bình có thể gần \(n\).

Ba kết quả trên không mâu thuẫn. Chúng dùng ba phân bố đầu vào khác nhau.

## 4. Tính kỳ vọng theo các nhóm đầu vào

Trong thực tế, tập đầu vào có thể rất lớn nên khó liệt kê từng trường hợp. Ta có thể chia đầu vào thành các nhóm \(G_1,G_2,\ldots,G_m\).

Gọi \(p_j=\Pr[X\in G_j]\) và:

\[
\mu_j=\mathbb E[T_A(X)\mid X\in G_j]
\]

Theo quy tắc kỳ vọng toàn phần:

\[
\boxed{
\mathbb E[T_A(X)]
=\sum_{j=1}^{m}p_j\mu_j
}
\]

Điều này cho phép tính kỳ vọng bằng cách:

1. Xác định các nhóm đầu vào có hành vi chi phí tương tự.
2. Tính xác suất của mỗi nhóm.
3. Tính chi phí trung bình có điều kiện trong từng nhóm.
4. Nhân xác suất với chi phí có điều kiện rồi cộng lại.

Ví dụ, một dịch vụ xử lý yêu cầu có ba loại đầu vào:

| Nhóm yêu cầu | Xác suất | Chi phí trung bình có điều kiện |
| --- | ---: | ---: |
| Truy vấn cache hit | \(0.7\) | \(2\) đơn vị |
| Truy vấn cache miss, dữ liệu trong RAM | \(0.25\) | \(12\) đơn vị |
| Truy vấn cần đọc dữ liệu ngoài | \(0.05\) | \(100\) đơn vị |

Chi phí trung bình theo mô hình đơn vị trên là:

\[
0.7\cdot2+0.25\cdot12+0.05\cdot100=10.4
\]

Nhóm hiếm nhất chỉ chiếm 5% nhưng đóng góp \(5\) đơn vị vào kỳ vọng, gần một nửa tổng chi phí trung bình. Đây là lý do cần xét cả xác suất lẫn chi phí của từng nhóm, không chỉ nhìn nhóm xuất hiện thường xuyên nhất.

## 5. Phân biệt kỳ vọng theo đầu vào và kỳ vọng của thuật toán ngẫu nhiên

Hai loại ngẫu nhiên khác nhau có thể xuất hiện trong phân tích thuật toán.

### Thuật toán tất định trên đầu vào ngẫu nhiên

Với thuật toán tất định, một đầu vào cố định luôn tạo ra cùng một quá trình chạy. Chi phí là hàm \(T_A(x)\). Trường hợp trung bình lấy kỳ vọng theo đầu vào:

\[
\mathbb E_{X\sim D_n}[T_A(X)]
\]

Nguồn ngẫu nhiên nằm trong mô hình đầu vào.

### Thuật toán ngẫu nhiên trên đầu vào cố định

Với thuật toán ngẫu nhiên, cùng một đầu vào có thể tạo ra các quá trình chạy khác nhau do thuật toán sử dụng bit ngẫu nhiên. Ký hiệu \(R\) là các lựa chọn ngẫu nhiên:

\[
T_A(x,R)
\]

Kỳ vọng theo ngẫu nhiên nội tại của thuật toán trên đầu vào cố định \(x\) là:

\[
\mathbb E_R[T_A(x,R)]
\]

Nguồn ngẫu nhiên nằm trong thuật toán.

### Khi cả đầu vào và thuật toán đều ngẫu nhiên

Nếu đầu vào \(X\) được lấy theo phân bố \(D_n\), đồng thời thuật toán sử dụng ngẫu nhiên \(R\), ta có:

\[
\mathbb E_{X\sim D_n,R}[T_A(X,R)]
\]

Phải nói rõ kỳ vọng đang lấy theo yếu tố nào. Không nên gọi mọi kết quả kỳ vọng là “trung bình đầu vào”, vì có thể thuật toán mới là nguồn ngẫu nhiên.

## 6. Ví dụ: quicksort và giả định về phân bố

Quicksort chọn một phần tử làm chốt, phân hoạch các phần tử nhỏ hơn và lớn hơn chốt, rồi sắp xếp đệ quy hai phần.

Nếu chốt luôn rơi vào phần tử nhỏ nhất hoặc lớn nhất, kích thước các bài toán con rất mất cân bằng. Hệ thức thời gian có dạng:

\[
T(n)=T(n-1)+\Theta(n)
\]

Suy ra thời gian xấu nhất:

\[
T_{\mathrm{worst}}(n)\in\Theta(n^2)
\]

Nhưng nếu chốt được chọn ngẫu nhiên đều trong mỗi lời gọi, với các khóa phân biệt, thời gian kỳ vọng trên một đầu vào cố định là:

\[
\mathbb E_R[T(n)]\in\Theta(n\log n)
\]

Kết quả này là kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán. Nó không yêu cầu đầu vào ban đầu phải được lấy ngẫu nhiên.

Một cách phân tích khác là xét quicksort tất định chọn phần tử đầu làm chốt, nhưng giả sử thứ tự đầu vào là một hoán vị đều ngẫu nhiên. Khi đó kỳ vọng lấy theo phân bố hoán vị của đầu vào và cũng cho kết quả \(O(n\log n)\) trong mô hình chuẩn.

Hai phát biểu có cùng dạng tăng trưởng nhưng dựa trên nguồn ngẫu nhiên khác nhau. Khi triển khai hoặc chứng minh, cần nêu đúng giả định để người đọc hiểu bảo đảm đang có.

## 7. Ví dụ: tìm kiếm trong bảng băm

Bảng băm ánh xạ khóa vào vị trí lưu trữ bằng một hàm băm. Nếu nhiều khóa rơi vào cùng vị trí, hệ thống phải xử lý va chạm.

Với phương pháp chaining, mỗi ô chứa một danh sách các khóa có cùng giá trị băm. Gọi:

- \(m\) là số khóa được lưu.
- \(B\) là số ngăn băm.
- \(\alpha=m/B\) là hệ số tải.

Trong mô hình băm đều đơn giản, mỗi khóa được giả định có khả năng rơi vào mỗi ngăn như nhau và độc lập theo giả định của mô hình. Độ dài danh sách va chạm kỳ vọng có bậc theo \(\alpha\). Khi \(\alpha\) được giữ dưới một hằng số, chi phí kỳ vọng của thao tác tìm kiếm là \(O(1)\).

Kết luận này phụ thuộc vào giả định về hàm băm và hệ số tải. Nếu hàm băm phân bố khóa rất lệch, nhiều khóa có thể tập trung vào cùng một ngăn và thời gian tìm kiếm xấu nhất có thể là \(O(m)\).

Do đó, phát biểu “tìm kiếm bảng băm là \(O(1)\)” cần được hiểu là một bảo đảm kỳ vọng hoặc trung bình dưới những giả định cụ thể, không phải lời hứa rằng mọi lần tìm kiếm đều mất thời gian hằng số.

## 8. Phân bố đầu vào phải phù hợp với bài toán

Chọn phân bố là bước quyết định kết quả phân tích. Một mô hình phân bố có thể được xây dựng theo nhiều cách:

- **Phân bố đều toán học:** mọi phần tử của một tập đầu vào xác định có cùng xác suất.
- **Phân bố theo miền ứng dụng:** mô hình hóa cách người dùng, thiết bị hoặc hệ thống tạo dữ liệu.
- **Phân bố thực nghiệm:** ước lượng xác suất từ log hoặc tập dữ liệu đã thu thập.
- **Phân bố có điều kiện:** xét riêng một nhóm như truy vấn thành công, đồ thị liên thông hoặc mảng có nhiều phần tử trùng nhau.

Khi mô tả phân bố, cần nêu:

1. Tập đầu vào hoặc không gian mẫu.
2. Kích thước đầu vào được cố định như thế nào.
3. Xác suất của từng đầu vào hoặc quy tắc sinh dữ liệu.
4. Các giả định về tính độc lập, đồng đều hoặc tương quan.
5. Phân bố có thay đổi theo \(n\) hay theo thời gian không.

Một bộ dữ liệu ngẫu nhiên sinh từ bộ tạo số giả ngẫu nhiên không tự động đại diện cho dữ liệu thực tế. Nếu ứng dụng thường gặp dữ liệu có cấu trúc, dữ liệu lệch hoặc các trường hợp lặp lại, phân bố đều có thể dự đoán sai chi phí.

### Phân bố thực nghiệm và nguy cơ lệch mẫu

Log hệ thống có thể giúp ước lượng tỷ lệ cache hit, vị trí truy vấn, kích thước yêu cầu hoặc tần suất thao tác. Tuy nhiên, log chỉ phản ánh khoảng thời gian và nhóm người dùng đã được quan sát. Nếu tải thay đổi theo mùa, sản phẩm thay đổi hoặc dữ liệu có drift, phân bố cũ có thể không còn phù hợp.

Khi dùng dữ liệu thực nghiệm, nên:

- Thu thập mẫu đủ rộng theo thời gian và nhóm sử dụng.
- Giữ lại các trường hợp hiếm nhưng có chi phí cao.
- Kiểm tra dữ liệu thiếu, lỗi ghi nhận và thiên lệch lấy mẫu.
- Cập nhật mô hình khi workload thay đổi.
- Báo cáo rõ tập dữ liệu và khoảng thời gian dùng để ước lượng.

## 9. Kỳ vọng không phải bảo đảm cho từng lần chạy

Kỳ vọng là một đại lượng tổng hợp. Nếu:

\[
\mathbb E[T]=100
\]

thì không có nghĩa mọi lần chạy đều mất 100 đơn vị thời gian. Có thể phần lớn lần chạy rất nhanh nhưng một số ít lần chạy rất chậm, hoặc thời gian tập trung quanh giá trị 100.

Để hiểu rõ hơn phân bố chi phí, có thể xét:

- **Phương sai:** đo mức phân tán quanh kỳ vọng.
- **Độ lệch chuẩn:** căn bậc hai của phương sai.
- **Phân vị p95 hoặc p99:** ngưỡng mà 95% hoặc 99% lần chạy không vượt qua.
- **Xác suất vượt ngưỡng:** \(\Pr[T>t]\) với một giới hạn \(t\) quan tâm.

Ví dụ, một dịch vụ có latency trung bình thấp nhưng p99 rất cao có thể vẫn gây trải nghiệm xấu cho một nhóm yêu cầu. Với hệ thống tương tác, độ trễ đuôi thường quan trọng bên cạnh kỳ vọng.

Một cận kỳ vọng cũng không thay thế cận xấu nhất. Nếu ứng dụng có yêu cầu an toàn hoặc thời hạn cứng, cần phân tích thêm trường hợp xấu nhất hoặc một bảo đảm xác suất phù hợp.

## 10. Quy trình thực hiện phân tích trường hợp trung bình

Khi cần tính chi phí trung bình, có thể làm theo quy trình:

1. **Xác định bài toán và kích thước:** nêu đầu vào hợp lệ, biến kích thước và tài nguyên đang đo.
2. **Viết chi phí trên từng đầu vào:** xác định \(T_A(x)\) hoặc một biến ngẫu nhiên chi phí.
3. **Chọn phân bố:** mô tả \(D_n\) và giải thích vì sao nó phù hợp với ứng dụng hoặc giả định lý thuyết.
4. **Xác định không gian mẫu:** liệt kê đầu vào hoặc chia thành các nhóm hành vi.
5. **Tính xác suất:** tìm xác suất của từng đầu vào hoặc từng nhóm.
6. **Tính chi phí có điều kiện:** xác định chi phí trung bình trong mỗi nhóm.
7. **Lấy kỳ vọng:** dùng tổng có trọng số \(\sum p_j\mu_j\) hoặc tổng trên từng đầu vào.
8. **Rút gọn tiệm cận:** xác định tốc độ tăng theo \(n\), giữ các tham số khác nếu chúng ảnh hưởng.
9. **So sánh với cận khác:** đặt kết quả cạnh cận tốt nhất, xấu nhất hoặc cận xác suất khi cần.
10. **Kiểm chứng giả định:** dùng benchmark hoặc dữ liệu workload để đánh giá phân bố có đại diện hay không.

## 11. Những lỗi thường gặp

- **Nói “trung bình” mà không nêu phân bố:** thiếu \(D_n\) thì kết quả chưa được xác định đầy đủ.
- **Mặc định đầu vào đều nhau:** tính đồng đều phải là giả định được phát biểu, không phải điều tự nhiên.
- **Nhầm kỳ vọng theo đầu vào với kỳ vọng theo thuật toán:** cần xác định nguồn ngẫu nhiên.
- **Chỉ tính nhóm phổ biến:** một nhóm hiếm có chi phí rất lớn vẫn có thể đóng góp đáng kể vào kỳ vọng.
- **Đồng nhất kỳ vọng với từng lần chạy:** giá trị kỳ vọng không bảo đảm mọi lần chạy gần giá trị đó.
- **Bỏ qua trường hợp không tìm thấy:** trong tìm kiếm, truy vấn thất bại thường phải quét toàn bộ mảng.
- **So sánh hai thuật toán dưới hai phân bố khác nhau:** muốn so sánh công bằng, cần dùng cùng mô hình đầu vào và cùng định nghĩa kích thước.
- **Coi log thực nghiệm là phân bố bất biến:** workload có thể thay đổi theo thời gian và nhóm người dùng.
- **Dùng average-case thay cho worst-case khi có giới hạn cứng:** kỳ vọng thấp không loại trừ một lần chạy rất chậm.

## Kết luận

Phân tích trường hợp trung bình không chỉ lấy một vài thời gian chạy rồi chia cho số lần đo. Nó xác định một phân bố xác suất trên các đầu vào có kích thước \(n\), gán chi phí cho từng đầu vào và tính kỳ vọng theo trọng số của phân bố đó:

\[
T_{\mathrm{avg}}(n;D_n)
=\mathbb E_{X\sim D_n}[T_A(X)]
\]

Ví dụ tìm kiếm tuyến tính cho thấy cùng một thuật toán có thể có các công thức kỳ vọng khác nhau khi vị trí tìm thấy, xác suất không tìm thấy hoặc tần suất từng vị trí thay đổi. Với thuật toán ngẫu nhiên, cần phân biệt ngẫu nhiên từ đầu vào với ngẫu nhiên nội tại của thuật toán. Một phân tích đáng tin cậy luôn nêu rõ phân bố, giả định và tài nguyên; đồng thời xem xét cả độ phân tán, trường hợp xấu nhất và dữ liệu thực nghiệm khi quyết định triển khai.
