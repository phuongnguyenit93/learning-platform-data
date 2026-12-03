# Kích thước trọng số và giới hạn của giả định phép cộng hằng số

Khi phân tích thuật toán trên đồ thị có trọng số, ta thường viết thời gian chạy theo số đỉnh \(V\) và số cạnh \(E\). Ví dụ, Dijkstra với hàng đợi ưu tiên dạng heap nhị phân thường được mô tả có thời gian \(O((V+E)\log V)\). Cách viết này thường đếm số phép toán trên trọng số như phép cộng và so sánh là \(O(1)\).

Giả định đó phù hợp khi mỗi trọng số nằm gọn trong một từ máy có độ rộng cố định. Nếu trọng số là số nguyên lớn tùy ý, số hữu tỉ chính xác hoặc dữ liệu có độ dài bit tăng theo đầu vào, phép cộng và so sánh có thể tốn nhiều thời gian hơn. Khi ấy, chỉ đếm số đỉnh và cạnh chưa phản ánh đầy đủ kích thước đầu vào.

Để phân tích chính xác hơn, cần tách **giá trị số** của trọng số khỏi **độ dài biểu diễn** của nó, xác định mô hình tính toán đang dùng và đưa chi phí số học vào độ phức tạp của thuật toán.

## 1. Giá trị trọng số và độ dài bit là hai đại lượng khác nhau

Một trọng số \(w\) có thể có giá trị rất lớn hoặc rất nhỏ. Trong mô hình bit, chi phí lưu trữ và xử lý phụ thuộc vào số bit cần để biểu diễn \(w\), không chỉ phụ thuộc vào số học của nó.

Với số nguyên không âm \(w\), độ dài biểu diễn nhị phân có thể xác định bằng:

\[
\ell(w)=\max(1,\lfloor\log_2(w)\rfloor+1).
\]

Với số nguyên có dấu, cần thêm thông tin dấu hoặc dùng một quy ước mã hóa số có dấu; độ dài vẫn có bậc:

\[
\ell(w)=\Theta(1+\log_2(|w|+1)).
\]

Ví dụ:

- Số 15 có biểu diễn nhị phân là 1111, cần 4 bit.
- Số 1.000.000 có độ dài biểu diễn nhị phân khoảng 20 bit.
- Số \(2^{1000}\) có 1001 bit, dù nó chỉ được viết bằng một biểu thức ngắn.

Hai đồ thị có cùng \(V\) và \(E\) có thể có kích thước mã hóa rất khác nhau nếu một đồ thị dùng trọng số 8 bit còn đồ thị kia dùng trọng số hàng nghìn bit.

Gọi \(B\) là độ dài bit lớn nhất của một trọng số cạnh:

\[
B=\max_{e\in E}\ell(w_e).
\]

Nếu độ dài trọng số thay đổi theo đầu vào, \(B\) phải được xem là một tham số của bài toán.

## 2. Kích thước mã hóa của đồ thị có trọng số

Với biểu diễn danh sách kề, mỗi cạnh cần lưu đỉnh đích và trọng số. Nếu mã hóa số hiệu đỉnh bằng \(\lceil\log_2 V\rceil\) bit và mỗi trọng số dùng tối đa \(B\) bit, kích thước dữ liệu đồ thị có bậc:

\[
S_G=O\bigl(V\log V+E(\log V+B)\bigr)
\]

bit, bỏ qua các dấu phân cách và chi phí hằng số của định dạng.

Nếu độ dài trọng số thay đổi theo cạnh, có thể mô tả chi tiết hơn bằng:

\[
S_G=O\left(
V\log V+
\sum_{e\in E}(\log V+\ell(w_e))
\right).
\]

Với biểu diễn ma trận kề, cần tối đa \(V^2\) ô. Nếu mỗi ô lưu một trọng số \(B\) bit hoặc một ký hiệu không có cạnh, dung lượng có thể lên đến \(O(V^2B)\) bit, tùy định dạng.

Vì vậy, hai tham số \(V,E\) mô tả cấu trúc đồ thị, còn độ dài trọng số mô tả phần số học của dữ liệu. Khi phân tích theo kích thước đầu vào thực, phải tính cả hai.

## 3. Mô hình RAM và mô hình bit

### Mô hình RAM với từ máy cố định

Trong mô hình RAM, các phép toán trên một từ máy thường được xem là có chi phí hằng số. Nếu từ máy có \(w\) bit và mọi trọng số cùng các giá trị trung gian đều nằm trong một từ, ta có thể xem:

- Đọc trọng số: \(O(1)\).
- Cộng hai trọng số: \(O(1)\).
- So sánh hai trọng số: \(O(1)\).

Đây là giả định thường dùng trong phân tích thuật toán đồ thị cơ bản. Nó hợp lý khi dữ liệu nằm trong miền số nguyên có giới hạn cố định của kiến trúc hoặc của kiểu dữ liệu.

### Mô hình bit

Trong mô hình bit, chi phí được tính theo số thao tác trên bit. Với hai số nguyên có tối đa \(L\) bit:

- So sánh có chi phí xấu nhất \(O(L)\).
- Cộng nhị phân có chi phí \(O(L)\).
- Trừ nhị phân có chi phí \(O(L)\).

Nếu \(L\) tăng theo kích thước đầu vào, không thể coi các phép toán này là hằng số. Một phép cộng trên hai số có một triệu bit rõ ràng cần xử lý nhiều dữ liệu hơn một phép cộng trên hai số 32 bit.

### Biểu diễn trên nhiều từ máy

Nếu máy có từ \(w\) bit và một số cần \(L>w\) bit, số đó chiếm khoảng:

\[
\left\lceil\frac{L}{w}\right\rceil
\]

từ máy. Cộng hoặc so sánh số nhiều từ có thể tốn \(O(\lceil L/w\rceil)\) thao tác từ máy. Trong mô hình bit, cận tương ứng thường được viết \(O(L)\).

## 4. Độ dài của tổng trọng số trên một đường đi

Thuật toán đường đi ngắn nhất không chỉ đọc trọng số cạnh mà còn cộng chúng để tạo độ dài đường đi.

Giả sử mọi trọng số nguyên có độ dài không quá \(B\) bit và độ lớn không vượt quá \(W_{\max}\). Một đường đi đơn trong đồ thị có tối đa \(V-1\) cạnh. Tổng độ dài đường đi có độ lớn không vượt quá:

\[
(V-1)W_{\max}
\]

với trọng số không âm. Vì:

\[
W_{\max}<2^B,
\]

độ dài bit của tổng có thể bị chặn bởi:

\[
L=O(B+\log V).
\]

Với trọng số có dấu, nếu xét đường đi đơn và độ lớn tuyệt đối của mỗi trọng số không quá \(W_{\max}\), độ lớn tuyệt đối của tổng cũng không vượt quá \((V-1)W_{\max}\), nên cùng bậc độ dài bit.

Đây là lý do cần tính thêm \(\log V\): tổng của nhiều số \(B\) bit có thể cần nhiều bit hơn từng số hạng riêng lẻ.

Trong thuật toán Dijkstra với trọng số không âm, khoảng cách ngắn nhất hữu hạn có thể được chọn trên một đường đi đơn. Với Bellman–Ford khi không có chu trình âm có thể đi tới, đường đi ngắn nhất cũng có thể chọn là đường đi đơn. Vì vậy, độ dài bit của khoảng cách cuối cùng được chặn theo \(B+\log V\).

Nếu thuật toán hoặc cách cài đặt cho phép lưu các giá trị trung gian tương ứng với đường đi dài hơn, cần kiểm tra riêng giới hạn của những giá trị đó. Không được mặc nhiên dùng cận của khoảng cách cuối cùng cho mọi biến tạm nếu thuật toán có thể tạo tổng lớn hơn.

## 5. Ảnh hưởng đến Dijkstra

Với trọng số không âm, Dijkstra dùng hàng đợi ưu tiên để chọn đỉnh chưa cố định có khoảng cách tạm thời nhỏ nhất. Trong cài đặt dùng heap nhị phân có hỗ trợ giảm khóa (*decrease-key*) và duy trì tối đa một mục cho mỗi đỉnh, số phép toán cấu trúc và số lần thư giãn cạnh có bậc:

\[
O((V+E)\log V).
\]

Đây là cận theo số phép toán trên các khóa ưu tiên. Mỗi lần thư giãn cạnh có thể cần:

1. Cộng khoảng cách hiện tại với trọng số cạnh.
2. So sánh tổng mới với khoảng cách đã biết.
3. Cập nhật khóa ưu tiên nếu tìm được khoảng cách tốt hơn.

Giả sử trọng số đầu vào có tối đa \(B\) bit và các giá trị khoảng cách có tối đa \(L=O(B+\log V)\) bit. Trong mô hình bit, phép cộng và so sánh tốn \(O(L)\). Do đó, một cận đơn giản cho thời gian là:

\[
\boxed{
O\bigl((V+E)\log V\cdot(B+\log V)\bigr)
}
\]

bit operations, ngoài chi phí đọc và lưu cấu trúc đồ thị.

Nếu \(B=O(1)\) theo mô hình từ máy và các khoảng cách cũng nằm trong một từ, thừa số số học được xem là hằng số, ta thu lại cận quen thuộc:

\[
O((V+E)\log V).
\]

Nếu \(B\) tăng theo đầu vào, cận theo \(V,E\) đơn thuần có thể đánh giá thấp chi phí thực tế.

## 6. Ảnh hưởng đến Bellman–Ford

Bellman–Ford thư giãn các cạnh lặp lại tối đa \(V-1\) vòng để tìm đường đi ngắn nhất khi không có chu trình âm có thể đi tới. Số lần thư giãn có cận:

\[
O(VE).
\]

Mỗi lần thư giãn có thể cần cộng trọng số cạnh vào khoảng cách hiện tại và so sánh kết quả. Nếu dùng biến thể đồng bộ với hai mảng khoảng cách, trong đó vòng thứ \(i\) chỉ đọc kết quả của vòng \(i-1\), mỗi giá trị ứng với một đường đi có không quá \(i\) cạnh. Khi chạy tối đa \(V-1\) vòng, độ dài bit là \(L=O(B+\log V)\), nên cận bit là:

\[
\boxed{O(VE(B+\log V)).}
\]

Với cài đặt cập nhật ngay trong cùng một lượt quét cạnh, một giá trị trung gian có thể đại diện cho một đường đi dài hơn \(V-1\) cạnh do nhiều lần cập nhật nối tiếp trong một lượt. Sau tối đa \(V-1\) lượt, số cạnh của đường đi trung gian bị chặn bởi \(O(VE)\), nên độ dài bit an toàn hơn là \(O(B+\log(VE))\). Cận bit tương ứng cho biến thể này là \(O(VE(B+\log(VE)))\). Trong cả hai cách cài đặt, cần bảo đảm không có tràn số; nếu dùng kiểu số cố định, phải xác định miền trọng số và khoảng cách có thể biểu diễn.

Bellman–Ford hỗ trợ trọng số âm, nhưng nếu tồn tại chu trình âm có thể đi tới thì không có khoảng cách ngắn nhất hữu hạn cho các đỉnh bị ảnh hưởng. Khi đó thuật toán cần phát hiện chu trình âm thay vì báo một khoảng cách hữu hạn sai.

## 7. Ví dụ: cùng đồ thị, chi phí số học khác nhau

Xét hai đồ thị có cùng:

\[
V=1000,\qquad E=5000.
\]

Ở đồ thị thứ nhất, trọng số là số nguyên không âm vừa trong 32 bit. Với máy 64 bit, phép cộng và so sánh có thể được xem là \(O(1)\) trong mô hình word-RAM.

Ở đồ thị thứ hai, mỗi trọng số có 10.000 bit. Phép cộng và so sánh cần xử lý các số nhiều từ máy. Dijkstra vẫn thực hiện cùng bậc số lần thư giãn và thao tác heap, nhưng mỗi phép tính khoảng cách tốn nhiều công hơn.

Nếu lấy \(B=10.000\) và bỏ qua các hằng số:

\[
L=O(10.000+\log_2 1000)=O(10.010)
\]

bit. Cận theo mô hình bit có thêm hệ số tỷ lệ với \(L\), trong khi cận word-RAM với trọng số 32 bit không hiển thị hệ số này.

Điều đó không có nghĩa thuật toán Dijkstra thay đổi cấu trúc hay số lượt xử lý cạnh. Khác biệt nằm ở chi phí của từng phép toán trên dữ liệu số.

## 8. Độ lớn của trọng số không giống độ dài biểu diễn

Khi nói một trọng số “lớn”, cần xác định đang nói đến:

- **Giá trị số lớn:** chẳng hạn \(10^{1000}\).
- **Độ dài biểu diễn lớn:** cần nhiều bit để lưu giá trị đó.

Trong mã hóa nhị phân thông thường, hai đại lượng liên quan theo logarit:

\[
\ell(w)=\Theta(\log(|w|+1)).
\]

Vì vậy, thuật toán có thể đa thức theo giá trị số nhưng không đa thức theo độ dài biểu diễn. Một thuật toán chạy \(O(W)\) với trọng số tối đa \(W\) có thể là giả đa thức (*pseudo-polynomial*) vì độ dài đầu vào chỉ là \(O(\log W)\) bit.

Ví dụ, một thuật toán tạo mảng có \(W+1\) ô cho mọi giá trị từ 0 đến \(W\) tốn \(O(W)\) thời gian và bộ nhớ. Nếu \(W=2^B\), đầu vào chỉ cần \(B+1\) bit để biểu diễn \(W\), nhưng thuật toán cần thời gian theo \(2^B\), không phải đa thức theo \(B\).

Đây là khác biệt quan trọng khi đánh giá thuật toán có trọng số nguyên lớn hoặc thuật toán tối ưu tổ hợp có tham số là tổng trọng số.

## 9. Trọng số hữu tỉ và số thực

Nếu trọng số là số hữu tỉ chính xác \(p/q\), cần lưu cả tử số và mẫu số. Độ dài biểu diễn phụ thuộc tổng độ dài bit của hai số:

\[
\ell(p/q)=\Theta(\ell(p)+\ell(q)).
\]

So sánh hai phân số có thể thực hiện bằng cách so sánh tích chéo \(p_1q_2\) và \(p_2q_1\). Khi đó, chi phí nhân và độ dài của các tích trung gian phải được tính; chúng không nhất thiết là hằng số.

Nếu dùng số thực dấu phẩy động có độ rộng cố định như kiểu 32 bit hoặc 64 bit, phép cộng và so sánh thường được xem là \(O(1)\) trong mô hình phần cứng. Tuy nhiên, kết quả có thể chịu sai số làm tròn, tràn hoặc mất độ chính xác. Phân tích số phép toán hằng số không đồng nghĩa với bảo đảm kết quả số học chính xác tuyệt đối.

Với thuật toán đường đi ngắn nhất, sai số dấu phẩy động có thể ảnh hưởng đến thứ tự ưu tiên hoặc phép kiểm tra hai khoảng cách có bằng nhau hay không. Vì thế, mô hình số học phải phù hợp với yêu cầu đúng đắn của bài toán.

## 10. Bộ nhớ khi trọng số có độ dài thay đổi

Nếu đồ thị có \(E\) cạnh và mỗi trọng số dùng tối đa \(B\) bit, riêng phần trọng số cần:

\[
O(EB)
\]

bit. Dữ liệu khoảng cách cho \(V\) đỉnh, nếu mỗi giá trị cần \(L=O(B+\log V)\) bit, cần:

\[
O(V(B+\log V))
\]

bit cho mảng khoảng cách.

Hàng đợi ưu tiên cũng có thể lưu các khóa khoảng cách nhiều bit. Vì vậy, bộ nhớ của thuật toán đồ thị không chỉ là \(O(V+E)\) phần tử; nếu xét bit, cần nhân với độ dài biểu diễn của mỗi giá trị.

Trong mô hình word-RAM, số từ máy cần cho một số \(L\) bit là:

\[
O\left(\left\lceil\frac Lw\right\rceil\right).
\]

Đây là cách chuyển từ số phần tử sang số từ máy khi dữ liệu vượt quá một từ.

## 11. Khi nào giả định phép cộng hằng số là hợp lý?

Có thể dùng giả định phép cộng và so sánh \(O(1)\) khi các điều kiện sau được đáp ứng:

1. Trọng số thuộc một miền có giới hạn cố định, chẳng hạn số nguyên 32 bit hoặc 64 bit.
2. Tổng trọng số trên đường đi và các giá trị trung gian cũng không vượt quá miền biểu diễn.
3. Không cần số học chính xác trên số nguyên hoặc phân số có độ dài tùy ý.
4. Mô hình phân tích là word-RAM với từ máy đủ chứa các giá trị được xử lý.

Nếu một trong các điều kiện này không đúng, cần đưa độ dài bit vào mô hình. Đặc biệt, không được chỉ nhìn vào kiểu trọng số đầu vào: tổng các trọng số trên đường đi có thể cần thêm \(\Theta(\log V)\) bit.

## 12. Quy trình phân tích thuật toán đồ thị có trọng số lớn

Khi phân tích thuật toán trên đồ thị có trọng số, có thể làm theo các bước:

1. Xác định số đỉnh \(V\), số cạnh \(E\) và cách biểu diễn đồ thị.
2. Xác định kiểu trọng số: số nguyên cố định, số nguyên lớn, số hữu tỉ hay số thực dấu phẩy động.
3. Đo độ dài bit tối đa \(B\) của trọng số đầu vào.
4. Ước lượng độ dài bit \(L\) của các giá trị trung gian, đặc biệt là tổng trọng số đường đi.
5. Đếm số phép cộng, so sánh và các thao tác số học trong thuật toán.
6. Nhân số thao tác với chi phí bit tương ứng để có cận thời gian chi tiết hơn.
7. Tính bộ nhớ theo số bit của trọng số, khoảng cách và khóa trong hàng đợi.
8. Kiểm tra tràn số, độ chính xác và điều kiện tồn tại của nghiệm hữu hạn.

Ví dụ, với Dijkstra dùng heap nhị phân, trọng số nguyên không âm có tối đa \(B\) bit và khoảng cách tối đa \(O(B+\log V)\) bit, cận số học theo mô hình bit có thể viết:

\[
O((V+E)\log V(B+\log V)).
\]

Nếu trọng số nằm trong một từ máy cố định và tổng khoảng cách cũng vừa một từ, ta có thể rút gọn về:

\[
O((V+E)\log V)
\]

phép toán từ máy.

## 13. Những lỗi thường gặp

- **Chỉ dùng \(V,E\) để mô tả mọi chi phí:** trọng số có thể có độ dài bit lớn và thay đổi theo đầu vào.
- **Nhầm giá trị số với độ dài biểu diễn:** một giá trị rất lớn chỉ cần số bit tỷ lệ với logarit của nó.
- **Cho rằng trọng số vừa một từ thì tổng đường đi cũng vừa một từ:** tổng tối đa có thể cần thêm \(\Theta(\log V)\) bit.
- **Gọi phép cộng số nguyên lớn là \(O(1)\):** trong mô hình bit, cộng và so sánh có chi phí phụ thuộc độ dài toán hạng.
- **Bỏ qua chi phí bộ nhớ:** lưu \(E\) trọng số \(B\) bit cần \(O(EB)\) bit.
- **Nhầm cận theo số phép toán với cận bit:** Dijkstra có thể có cùng số lần thư giãn nhưng chi phí mỗi phép toán khác nhau.
- **Dùng số thực cố định mà bỏ qua sai số:** \(O(1)\) về thời gian không bảo đảm kết quả chính xác tuyệt đối.
- **Bỏ qua tràn số:** khoảng cách có thể vượt miền kiểu số dù từng trọng số cạnh vẫn hợp lệ.
- **Nhầm thuật toán giả đa thức với thuật toán đa thức theo đầu vào:** thời gian phụ thuộc giá trị trọng số có thể tăng theo hàm mũ của độ dài bit.

Phân tích đồ thị có trọng số cần xem xét cả cấu trúc đồ thị và cách mã hóa các con số. Cận \(O((V+E)\log V)\) của Dijkstra mô tả số thao tác trong mô hình từ máy; khi trọng số có độ dài tùy ý, phải tính thêm chi phí cộng, so sánh và lưu các giá trị nhiều bit. Nêu rõ mô hình số học giúp kết quả phân tích phản ánh đúng kích thước đầu vào và giới hạn của cài đặt.
