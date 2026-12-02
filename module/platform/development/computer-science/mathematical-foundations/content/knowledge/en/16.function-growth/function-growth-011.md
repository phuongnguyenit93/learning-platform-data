# Chứng minh cận từ định nghĩa thay vì chỉ so vài giá trị

Một bảng giá trị có thể gợi ý rằng một hàm tăng tuyến tính hay bậc hai. Tuy nhiên, cận tiệm cận là phát biểu về **mọi kích thước đầu vào đủ lớn**, nên việc tính thử một số hữu hạn điểm không thể thay thế chứng minh.

Ví dụ, thấy \(f(n)\le10n^2\) tại \(n=10,100,1000\) chưa đủ để kết luận \(f(n)=O(n^2)\). Cần tìm một hệ số cố định và một ngưỡng sao cho bất đẳng thức tiếp tục đúng với tất cả các đầu vào sau ngưỡng đó.

Trong nền tảng toán học cho khoa học máy tính, kỹ năng này kết nối ký hiệu tăng trưởng với logic, lượng từ, bất đẳng thức và chứng minh. Nó giúp ta chuyển từ phỏng đoán về hiệu năng sang lập luận có thể kiểm tra được.

Sau bài học này, bạn có thể:

- Viết đúng mục tiêu cần chứng minh cho \(O\), \(\Omega\), \(\Theta\).
- Tìm và kiểm tra các hằng số cùng ngưỡng hợp lệ.
- Chứng minh cận cho đa thức, logarit, phân thức và biểu thức làm tròn.
- Phủ định một cận bằng cách làm thất bại mọi lựa chọn hằng số.
- Phân biệt vai trò của bảng số liệu, đồ thị và chứng minh toán học.

## 1. Một cận tiệm cận chứa những lượng từ nào?

Trong bài này, \(n\) là số nguyên dương. Các hàm chi phí không âm khi \(n\) đủ lớn; hàm so sánh \(g(n)\) được giả sử dương từ một ngưỡng trở đi.

### 1.1. Cận trên O

Để chứng minh:

$$
f(n)=O(g(n)),
$$

ta phải chỉ ra tồn tại \(C>0\), \(n_0\in\mathbb N^+\), sao cho:

$$
\forall n\ge n_0,\qquad 0\le f(n)\le Cg(n).
$$

Cấu trúc lượng từ là:

$$
\exists C>0\;\exists n_0\;\forall n\ge n_0.
$$

### 1.2. Cận dưới Ω

Để chứng minh:

$$
f(n)=\Omega(g(n)),
$$

ta cần tồn tại \(c>0\), \(n_0\) sao cho:

$$
\forall n\ge n_0,\qquad 0\le cg(n)\le f(n).
$$

### 1.3. Cận chặt Θ

Để chứng minh:

$$
f(n)=\Theta(g(n)),
$$

ta cần tồn tại \(c_1,c_2>0\), \(n_0\) sao cho:

$$
\forall n\ge n_0,\qquad c_1g(n)\le f(n)\le c_2g(n).
$$

Có thể chứng minh riêng cận \(O\) và cận \(\Omega\). Nếu hai phần dùng hai ngưỡng khác nhau, lấy ngưỡng chung bằng giá trị lớn hơn.

### 1.4. Hằng số phải được chọn trước n tùy ý

Sau khi đã chọn \(C\) và \(n_0\), ta phải chứng minh cho một \(n\) bất kỳ thỏa \(n\ge n_0\). Không được chọn lại \(C\) theo từng \(n\).

Ví dụ, để chứng minh \(n^2=O(n)\), việc viết \(n^2\le Cn\) rồi chọn \(C=n\) là sai. Giá trị \(C\) phụ thuộc đầu vào, nên không phải hằng số của định nghĩa.

## 2. Vì sao một bảng giá trị không phải chứng minh?

Giả sử ta đã tính một hàm tại mọi số nguyên từ 1 đến một ngưỡng rất lớn \(N\), và đều thấy kết quả bằng \(n\).

Hai hàm sau hoàn toàn giống nhau trên vùng đã kiểm tra:

$$
f_1(n)=n,
$$

$$
f_2(n)=
\begin{cases}
n, & 1\le n\le N,\\
n^3, & n>N.
\end{cases}
$$

Nhưng:

$$
f_1(n)=\Theta(n),\qquad f_2(n)=\Theta(n^3).
$$

Dù \(N\) lớn đến đâu, dữ liệu trước \(N\) vẫn không xác định được hành vi sau \(N\) của một hàm chưa có thêm giả thiết.

### 2.1. Đúng tại vô hạn điểm cũng có thể chưa đủ

Xét:

$$
h(n)=
\begin{cases}
n^2, & n\text{ là một lũy thừa của }2,\\
n, & \text{các trường hợp còn lại}.
\end{cases}
$$

Hàm này bằng \(n\) tại vô hạn điểm. Tuy nhiên, tại \(n=2^k\):

$$
\frac{h(n)}n=n=2^k\to+\infty.
$$

Không có một hệ số cố định \(C\) nào chặn được \(h(n)\le Cn\) trên mọi \(n\) đủ lớn. Vì thế \(h\notin O(n)\).

Một đồ thị có thể bỏ lỡ các điểm tăng vọt nếu việc lấy mẫu không gặp chúng. Một chứng minh từ định nghĩa phải bao phủ cả những điểm đó.

### 2.2. Giá trị thực nghiệm vẫn có vai trò

Bảng số liệu và đồ thị có thể giúp:

- Gợi ý hàm so sánh cần thử.
- Phát hiện một bất đẳng thức dự đoán sai.
- Ước lượng vùng đầu vào mà một số hạng bắt đầu chi phối.
- Kiểm tra cách triển khai có phù hợp với mô hình lý thuyết trên các trường hợp đã chạy hay không.

Chúng hỗ trợ việc hình thành và kiểm tra phỏng đoán. Phần chứng minh vẫn cần một lập luận áp dụng cho toàn bộ miền được phát biểu.

## 3. Quy trình viết một chứng minh từ định nghĩa

Một bản chứng minh rõ ràng thường có năm thành phần:

1. **Miền xét:** \(n\) chạy trên những giá trị nào? Các biểu thức có xác định và không âm hay không?
2. **Mục tiêu:** cần cận \(O\), \(\Omega\) hay \(\Theta\) theo hàm nào?
3. **Hằng số:** chọn các hệ số dương và ngưỡng không phụ thuộc \(n\).
4. **Bất đẳng thức:** chứng minh cho mọi \(n\) sau ngưỡng bằng các bước đúng chiều.
5. **Kết luận:** nêu rõ cặp hoặc bộ hằng số đáp ứng định nghĩa.

Không cần tìm hệ số nhỏ nhất hoặc ngưỡng sớm nhất. Một bộ hằng số hợp lệ là đủ.

### Mẫu cận trên

> Chọn \(C=\ldots\), \(n_0=\ldots\). Với mọi \(n\ge n_0\), ta có \(\ldots\), suy ra \(0\le f(n)\le Cg(n)\). Do đó \(f(n)=O(g(n))\).

### Mẫu cận dưới

> Chọn \(c=\ldots\), \(n_0=\ldots\). Với mọi \(n\ge n_0\), ta có \(\ldots\), suy ra \(f(n)\ge cg(n)\ge0\). Do đó \(f(n)=\Omega(g(n))\).

Khi tìm lời giải, ta có thể biến đổi ngược từ điều muốn có để đoán hằng số. Nhưng phần trình bày cuối cùng cần xác minh rằng những hằng số đã chọn thực sự làm bất đẳng thức đúng.

## 4. Ví dụ đa thức: chặn từng số hạng

Cho:

$$
f(n)=3n^2+5n+7.
$$

Ta chứng minh \(f(n)=\Theta(n^2)\).

### 4.1. Chứng minh cận trên

Với mọi \(n\ge1\):

$$
n\le n^2,\qquad1\le n^2.
$$

Vì vậy:

$$
f(n)=3n^2+5n+7
\le3n^2+5n^2+7n^2
=15n^2.
$$

Chọn \(C=15\), \(n_0=1\), ta có \(f(n)=O(n^2)\).

### 4.2. Chứng minh cận dưới

Do \(5n+7\ge0\) với \(n\ge1\):

$$
f(n)\ge3n^2.
$$

Chọn \(c=3\), \(n_0=1\), ta có \(f(n)=\Omega(n^2)\).

Kết hợp:

$$
3n^2\le f(n)\le15n^2\qquad(n\ge1),
$$

nên \(f(n)=\Theta(n^2)\).

### 4.3. Vì sao chỉ nói “số mũ cao nhất là 2” chưa hoàn chỉnh?

Nhận xét đó gợi ý đúng hàm so sánh. Bất đẳng thức ở trên giải thích vì sao toàn bộ các số hạng còn lại có thể được hấp thụ vào hai hằng số cố định. Nó cũng chỉ ra ngưỡng mà lập luận bắt đầu áp dụng.

## 5. Ví dụ có số hạng âm: dành một phần số hạng trội để hấp thụ

Xét:

$$
f(n)=2n^2-7n+4.
$$

Để có cận dưới, không được bỏ \(-7n\) rồi nói \(f(n)\ge2n^2\). Ta cần đánh giá ảnh hưởng của số hạng âm.

Với \(n\ge7\):

$$
7n\le n^2.
$$

Do đó:

$$
f(n)\ge2n^2-n^2+4\ge n^2.
$$

Đối với cận trên, vẫn trên miền \(n\ge7\):

$$
f(n)\le2n^2+4\le3n^2,
$$

vì \(4\le n^2\).

Ta đã có:

$$
n^2\le f(n)\le3n^2\qquad(n\ge7).
$$

Chọn \(c_1=1\), \(c_2=3\), \(n_0=7\). Suy ra:

$$
f(n)=\Theta(n^2).
$$

Công thức có thể âm tại một vài kích thước nhỏ; cận ở đây được phát biểu trên phần đuôi không âm. Nếu công thức đại diện cho chi phí thực tế, cần nêu miền mà mô hình đó được sử dụng.

## 6. Ví dụ logarit: chọn ngưỡng giúp đơn giản hóa

Cho:

$$
T(n)=6n\log_2 n+12n.
$$

Ta muốn chứng minh \(T(n)=\Theta(n\log n)\).

Chọn \(n_0=2\), để \(\log_2 n\ge1\). Khi đó:

$$
12n\le12n\log_2 n.
$$

Vì thế:

$$
6n\log_2 n
\le T(n)
\le18n\log_2 n.
$$

Chọn \(c_1=6\), \(c_2=18\), \(n_0=2\), ta có cận \(\Theta(n\log n)\).

Ngưỡng 2 làm hai việc: bảo đảm hàm so sánh dương và cho phép hấp thụ số hạng tuyến tính. Ta không cần kiểm tra riêng hàng nghìn giá trị của \(n\).

### Phân biệt cận đúng và cận chặt

Hàm trên cũng có cận \(O(n^2)\), bởi \(\log_2 n\le n\) với \(n\ge1\), nên:

$$
T(n)\le6n^2+12n\le18n^2.
$$

Cận \(O(n^2)\) đúng nhưng lỏng hơn cận \(O(n\log n)\). Một chứng minh cận trên không tự khẳng định rằng cận đó mô tả chính xác bậc tăng trưởng.

Bất đẳng thức \(\log_2 n\le n\) có thể được chứng minh bằng \(2^n\ge n\): cơ sở \(n=1\) đúng; nếu \(2^n\ge n\), thì \(2^{n+1}\ge2n\ge n+1\) với \(n\ge1\). Sau đó lấy logarit cơ số 2 hai vế.

## 7. Ví dụ phân thức và phép làm tròn

### 7.1. Chặn phân thức bằng cách so sánh tử số

Cho:

$$
f(n)=\frac{2n^2+3n}{n+1},\qquad n\ge1.
$$

Mẫu số dương. Ta có:

$$
2n^2+3n\ge2n^2+2n=2n(n+1),
$$

nên:

$$
f(n)\ge2n.
$$

Mặt khác:

$$
2n^2+3n\le3n^2+3n=3n(n+1),
$$

nên:

$$
f(n)\le3n.
$$

Vậy \(2n\le f(n)\le3n\) với mọi \(n\ge1\), và \(f(n)=\Theta(n)\).

Ở đây ta không chỉ chia một cách hình thức các “bậc của tử và mẫu”; ta đã xác minh mẫu dương và chứng minh cả hai phía.

### 7.2. Chặn phần nguyên mà không cần bỏ qua nó

Xét:

$$
f(n)=\lfloor\sqrt n\rfloor.
$$

Từ tính chất phần nguyên:

$$
\sqrt n-1\le\lfloor\sqrt n\rfloor\le\sqrt n.
$$

Với \(n\ge4\), \(\sqrt n\ge2\), nên:

$$
\sqrt n-1\ge\frac12\sqrt n.
$$

Suy ra:

$$
\frac12\sqrt n\le f(n)\le\sqrt n
\qquad(n\ge4).
$$

Do đó \(f(n)=\Theta(\sqrt n)\), với \(c_1=1/2\), \(c_2=1\), \(n_0=4\).

### 7.3. Làm tròn lên của logarit

Với \(n\ge2\), đặt \(L=\log_2 n\ge1\). Ta có:

$$
L\le\lceil L\rceil\le L+1\le2L.
$$

Vì thế:

$$
\lceil\log_2 n\rceil=\Theta(\log n).
$$

Phép làm tròn vẫn ảnh hưởng đến số bước chính xác; chứng minh ở đây chỉ nói nó không thay đổi bậc tăng trưởng trên miền đã chọn.

## 8. Chứng minh một cận không tồn tại

Để bác bỏ một cận, không đủ cho thấy một lựa chọn hằng số cụ thể thất bại. Phải chỉ ra **mọi lựa chọn hợp lệ đều thất bại**.

### 8.1. Phủ định cận trên

Phát biểu \(f\notin O(g)\) có dạng:

$$
\forall C>0\;\forall n_0\;\exists n\ge n_0:
\quad f(n)>Cg(n).
$$

Ví dụ, chứng minh \(n^2\notin O(n)\).

Cho \(C>0\), \(n_0\) tùy ý. Chọn một số nguyên:

$$
n>\max(C,n_0).
$$

Khi đó \(n\ge n_0\) và:

$$
n^2>Cn.
$$

Vậy không có cặp \((C,n_0)\) nào đáp ứng định nghĩa cận trên.

### 8.2. Phủ định cận dưới

Phát biểu \(f\notin\Omega(g)\) có dạng:

$$
\forall c>0\;\forall n_0\;\exists n\ge n_0:
\quad f(n)<cg(n).
$$

Ví dụ, chứng minh \(n\notin\Omega(n^2)\).

Cho \(c>0\), \(n_0\) tùy ý. Chọn số nguyên:

$$
n>\max(1/c,n_0).
$$

Khi đó \(cn>1\), nên:

$$
cn^2>n.
$$

Mọi cặp hằng số đều bị phá vỡ tại một đầu vào đủ lớn. Vì vậy cận dưới không tồn tại.

### 8.3. Vì sao một phản ví dụ nhỏ chưa đủ bác bỏ ký hiệu O?

Hàm \(f(n)=100n\) không thỏa \(f(n)\le n\), nhưng điều đó chỉ bác bỏ hệ số \(C=1\). Nó vẫn thuộc \(O(n)\), với \(C=100\), \(n_0=1\).

Tương tự, một bất đẳng thức sai ở \(n=1\) có thể đúng với mọi \(n\ge100\). Vì định nghĩa cho phép chọn ngưỡng, cần phân biệt “cặp hằng số này sai” với “không có cặp hằng số nào đúng”.

## 9. Dùng giới hạn để hỗ trợ chứng minh

Với \(g(n)>0\), xét tỷ số:

$$
r(n)=\frac{f(n)}{g(n)}.
$$

Nếu:

$$
r(n)\to L,\qquad 0<L<+\infty,
$$

thì theo định nghĩa giới hạn, từ một ngưỡng trở đi:

$$
\frac L2\le r(n)\le\frac{3L}{2}.
$$

Nhân với \(g(n)>0\):

$$
\frac L2g(n)\le f(n)\le\frac{3L}{2}g(n).
$$

Ta vừa thu được chính các bất đẳng thức của \(\Theta(g)\). Giới hạn là một công cụ chứng minh, không phải phép thử bằng một số giá trị gần đúng.

| Hành vi của \(f(n)/g(n)\) | Kết luận với các hàm không âm |
| --- | --- |
| Tiến tới \(L\in(0,+\infty)\) | \(f=\Theta(g)\) |
| Tiến tới 0 | \(f=O(g)\), nhưng \(f\notin\Omega(g)\) |
| Tiến tới \(+\infty\) | \(f=\Omega(g)\), nhưng \(f\notin O(g)\) |
| Không có giới hạn | Chưa thể kết luận chỉ bằng bảng này |

### Không có giới hạn vẫn có thể có cận Θ

Xét:

$$
f(n)=n^2\bigl(2+(-1)^n\bigr).
$$

Tỷ số \(f(n)/n^2\) luân phiên bằng 1 và 3, nên không có giới hạn. Nhưng với mọi \(n\ge1\):

$$
n^2\le f(n)\le3n^2.
$$

Do đó \(f(n)=\Theta(n^2)\).

Sự tồn tại của giới hạn dương là một điều kiện đủ thuận tiện, không phải điều kiện bắt buộc để hai hàm cùng bậc.

## 10. Dùng quy nạp để chứng minh một bất đẳng thức cho mọi n

Quy nạp đặc biệt hữu ích khi muốn chứng minh một cận trên miền số nguyên và các biểu thức thay đổi có quy luật theo \(n\).

Ta chứng minh:

$$
n^3\le2^n\qquad\text{với mọi số nguyên }n\ge10.
$$

### Bước cơ sở

Với \(n=10\):

$$
10^3=1000\le1024=2^{10}.
$$

### Bước quy nạp

Giả sử \(n^3\le2^n\) với một \(n\ge10\). Vì \(1+1/n\le11/10\):

$$
(n+1)^3
=n^3\left(1+\frac1n\right)^3
\le n^3\left(\frac{11}{10}\right)^3
\le2n^3
\le2^{n+1}.
$$

Bất đẳng thức thứ ba đúng vì \((11/10)^3=1331/1000<2\).

Theo quy nạp, bất đẳng thức đúng với mọi \(n\ge10\). Do đó:

$$
2^n=\Omega(n^3),
$$

với \(c=1\), \(n_0=10\). Tương đương, \(n^3=O(2^n)\).

Chỉ so sánh tại \(n=10\) sẽ không đủ. Phần quy nạp chính là lập luận bảo đảm kết quả tiếp tục đúng tại mọi kích thước sau đó.

## 11. Khi hàm chi phí đến từ một thuật toán

Trước khi chứng minh cận, cần xác định ta đang đặt cận lên hàm nào.

Với thuật toán \(A\), gọi \(T_A(x)\) là chi phí trên đầu vào \(x\), \(|x|=n\). Thời gian trường hợp xấu nhất là:

$$
W_A(n)=\max_{|x|=n}T_A(x).
$$

### 11.1. Chứng minh cận trên trường hợp xấu nhất

Để chứng minh \(W_A(n)=O(g(n))\), ta cần chặn chi phí trên **mọi đầu vào** kích thước \(n\), với một hệ số chung:

$$
\forall n\ge n_0\;\forall x\text{ có }|x|=n:
\quad T_A(x)\le Cg(n).
$$

Chạy thử một đầu vào nhanh ở mỗi kích thước không đáp ứng yêu cầu này.

### 11.2. Chứng minh cận dưới trường hợp xấu nhất

Để chứng minh \(W_A(n)=\Omega(g(n))\), đủ chỉ ra với mỗi \(n\) đủ lớn có **ít nhất một đầu vào** \(x_n\) sao cho:

$$
T_A(x_n)\ge cg(n).
$$

Đầu vào làm chứng có thể thay đổi theo \(n\), nhưng hệ số \(c\) phải cố định.

### Ví dụ: tìm kiếm tuyến tính

Đếm số lần so sánh phần tử với giá trị cần tìm trong một mảng dài \(n\ge1\):

- Trên mọi đầu vào, thuật toán so sánh không quá \(n\) lần. Do đó \(W(n)\le n\).
- Với mỗi \(n\), chọn mảng không chứa giá trị cần tìm. Thuật toán phải so sánh đúng \(n\) lần. Do đó \(W(n)\ge n\).

Suy ra \(W(n)=n=\Theta(n)\), với hai hệ số đều bằng 1 và ngưỡng 1.

Đây là chứng minh theo đầu vào và theo kích thước. Việc đo vài lần chạy chỉ cung cấp quan sát về những đầu vào đã chạy, không thay thế hai lập luận bao quát trên.

## 12. Những lỗi thường làm một chứng minh thiếu chặt chẽ

| Cách lập luận | Điểm thiếu | Cách hoàn thiện |
| --- | --- | --- |
| “Thử các giá trị đến một triệu đều đúng” | Chưa bao phủ các đầu vào lớn hơn | Tìm bất đẳng thức áp dụng cho mọi \(n\ge n_0\) |
| “Chọn \(C=n\)” | Hệ số phụ thuộc biến đang xét | Chọn một số dương cố định |
| “\(C=1\) không đúng, nên không thuộc \(O\)” | Chỉ bác bỏ một lựa chọn | Cho \(C,n_0\) tùy ý rồi tạo điểm vi phạm |
| “Số hạng trội là \(n^2\)” | Mới nêu phỏng đoán về bậc | Chặn toàn bộ biểu thức giữa hai bội của \(n^2\) |
| “Đã có \(O(n^2)\), vậy là \(\Theta(n^2)\)” | Thiếu cận dưới | Chứng minh thêm \(\Omega(n^2)\) |
| “Tỷ số không có giới hạn nên không cùng bậc” | Nhầm điều kiện đủ với điều kiện cần | Thử chặn tỷ số giữa hai hằng số dương |
| “Một đầu vào chạy nhanh nên xấu nhất cũng nhanh” | Sai lượng từ trên đầu vào | Chặn mọi đầu vào để có cận trên xấu nhất |

Một chứng minh ngắn nhưng đủ lượng từ và hằng số có giá trị hơn một bảng số dài mà không có lập luận bao quát.

## 13. Bài tập tự kiểm tra

### Bài 1 — Chứng minh cận hai phía

Tìm \(c_1,c_2,n_0\) để chứng minh:

$$
4n^2+6n+2=\Theta(n^2).
$$

### Bài 2 — Số hạng âm

Chứng minh từ định nghĩa:

$$
3n^2-8n+5=\Theta(n^2).
$$

Không cần tìm ngưỡng nhỏ nhất.

### Bài 3 — Làm tròn

Chứng minh:

$$
\lceil n/3\rceil=\Theta(n).
$$

### Bài 4 — Phân thức

Với \(n\ge1\), chứng minh:

$$
\frac{n^2+n}{2n+1}=\Theta(n).
$$

### Bài 5 — Cận không tồn tại

Chứng minh \(n^3\notin O(n^2)\) bằng phủ định định nghĩa. Hãy bắt đầu bằng việc cho \(C>0\), \(n_0\) tùy ý.

### Bài 6 — Kiểm tra một lời giải

Một người viết: “\(n^2\le Cn\) nếu chọn \(C=n\), nên \(n^2=O(n)\)”. Hãy xác định chính xác chỗ vi phạm định nghĩa.

### Bài 7 — Không cần giới hạn tồn tại

Cho:

$$
f(n)=n\bigl(4+(-1)^n\bigr).
$$

Chứng minh \(f(n)=\Theta(n)\) mà không tính một giới hạn tỷ số.

### Bài 8 — Dữ liệu hữu hạn

Bạn đã quan sát một hàm bằng \(n^2\) tại mọi \(n\le N\). Hãy xây dựng một hàm phù hợp với toàn bộ dữ liệu đó nhưng không thuộc \(O(n^2)\).

### Gợi ý và đáp án

**Bài 1.** Với \(n\ge1\), \(n\le n^2\), \(1\le n^2\). Do đó:

$$
4n^2\le4n^2+6n+2\le12n^2.
$$

Chọn \(c_1=4\), \(c_2=12\), \(n_0=1\).

**Bài 2.** Với \(n\ge8\), \(8n\le n^2\), nên:

$$
3n^2-8n+5\ge2n^2.
$$

Đồng thời \(5\le n^2\), nên:

$$
3n^2-8n+5\le3n^2+5\le4n^2.
$$

Chọn \(c_1=2\), \(c_2=4\), \(n_0=8\).

**Bài 3.** Với \(n\ge1\):

$$
\frac n3\le\left\lceil\frac n3\right\rceil
\le\frac n3+1\le\frac43n.
$$

Chọn \(c_1=1/3\), \(c_2=4/3\), \(n_0=1\).

**Bài 4.** Với \(n\ge1\), \(2n\le2n+1\le3n\) và \(n^2\le n^2+n\le2n^2\). Vì các mẫu dương:

$$
\frac n3=\frac{n^2}{3n}
\le\frac{n^2+n}{2n+1}
\le\frac{2n^2}{2n}=n.
$$

Chọn \(c_1=1/3\), \(c_2=1\), \(n_0=1\).

**Bài 5.** Cho \(C>0\), \(n_0\) tùy ý. Chọn số nguyên \(n>\max(C,n_0)\). Khi đó:

$$
n^3>Cn^2.
$$

Vì mọi cặp \((C,n_0)\) đều có một điểm vi phạm sau ngưỡng, không tồn tại cận \(O(n^2)\).

**Bài 6.** \(C\) phải là hằng số độc lập với \(n\). Việc đặt \(C=n\) thực hiện lựa chọn mới tại mỗi đầu vào, tương ứng với thứ tự lượng từ khác định nghĩa. Với bất kỳ \(C\) cố định nào, chọn \(n>C\) sẽ làm \(n^2>Cn\).

**Bài 7.** Vì \(-1\le(-1)^n\le1\):

$$
3n\le f(n)\le5n\qquad(n\ge1).
$$

Chọn \(c_1=3\), \(c_2=5\), \(n_0=1\). Tỷ số luân phiên 3 và 5, nhưng luôn nằm giữa hai hằng số dương.

**Bài 8.** Có thể chọn:

$$
f(n)=
\begin{cases}
n^2, & n\le N,\\
n^4, & n>N.
\end{cases}
$$

Trên mọi điểm đã quan sát, hàm khớp dữ liệu. Nhưng với \(n>N\), \(f(n)/n^2=n^2\) tăng không giới hạn, nên \(f\notin O(n^2)\).

## 14. Những ý chính cần nhớ

- Cận tiệm cận là phát biểu về mọi đầu vào sau một ngưỡng, không phải một số mẫu đã tính.
- Một chứng minh cần chỉ ra các hằng số độc lập với biến đầu vào và một chuỗi bất đẳng thức đúng trên toàn bộ miền sau ngưỡng.
- Chứng minh \(\Theta\) cần cả cận trên và cận dưới; có thể dùng hai ngưỡng rồi lấy ngưỡng chung.
- Bác bỏ một cận đòi hỏi xử lý mọi lựa chọn hằng số, thay vì chỉ tìm lỗi ở một cặp cụ thể.
- Giới hạn và quy nạp là các công cụ để bảo đảm tính bao quát; không có giới hạn tỷ số vẫn có thể có cận chặt.
- Khi phân tích thuật toán, cần kiểm soát thêm lượng từ trên các đầu vào cùng kích thước để phát biểu đúng về trường hợp tốt nhất hoặc xấu nhất.