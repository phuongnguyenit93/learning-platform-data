# Cận dưới tiệm cận với ký hiệu Ω

Khi phân tích một thuật toán, ta thường cần biết lượng công việc của nó có thể giảm đến mức nào khi kích thước đầu vào tăng. Ví dụ, một đoạn mã có thực hiện ít nhất một lượng công việc tỷ lệ với \(n^2\) hay chỉ biết nó thực hiện ít nhất một lượng tỷ lệ với \(n\)? Ký hiệu \(\Omega\), đọc là “Omega lớn”, diễn đạt một cận dưới như vậy.

Trong nền tảng toán học cho khoa học máy tính, \(\Omega\) giúp biến nhận xét “hàm này tăng ít nhất nhanh như hàm kia” thành một mệnh đề có lượng từ, hằng số và điều kiện rõ ràng. Nó cũng giúp phân biệt cận dưới của một hàm thời gian cụ thể với giới hạn mà mọi thuật toán giải một bài toán phải đối mặt.

Sau bài học này, bạn có thể:

- Phát biểu chính xác định nghĩa \(\Omega\) và phủ định của nó.
- Tìm các hằng số chứng minh một cận dưới tiệm cận.
- Bác bỏ một cận dưới sai bằng bất đẳng thức hoặc tỷ số.
- Phân biệt \(\Omega\), trường hợp tốt nhất, trường hợp xấu nhất và cận dưới của bài toán.
- Dùng phép đếm công việc bắt buộc để lập luận về thuật toán.

## 1. Từ cận dưới cụ thể đến cận dưới tiệm cận

Giả sử số phép toán của một quá trình được mô tả bởi:

$$
f(n)=3n^2-5n+7.
$$

Ta muốn so sánh \(f(n)\) với \(n^2\), nhưng không cần biết chính xác từng giá trị của \(f\). Điều cần chứng minh là có một hằng số dương \(c\) sao cho:

$$
f(n)\ge c n^2
$$

với mọi \(n\) đủ lớn.

Khi \(n\ge5\), ta có \(5n\le n^2\). Do đó:

$$
f(n)=3n^2-5n+7
\ge3n^2-n^2+7
\ge2n^2.
$$

Hàm \(f\) luôn nằm trên \(2n^2\) từ ngưỡng 5 trở đi. Ta viết:

$$
f(n)=\Omega(n^2).
$$

Phát biểu này không nói rằng \(f(n)=n^2\), cũng không yêu cầu bất đẳng thức phải đúng cho mọi kích thước nhỏ. Nó khẳng định sự tồn tại của một đường cận dưới có dạng hằng số dương nhân với \(n^2\), áp dụng từ một ngưỡng trở đi.

## 2. Định nghĩa chính thức

Xét các hàm trên kích thước đầu vào nguyên dương. Trong bài này, ta dùng phiên bản thông dụng trong phân tích thuật toán: các hàm chi phí không âm khi \(n\) đủ lớn và hàm so sánh \(g(n)\) dương khi \(n\) đủ lớn.

Ta nói:

$$
f(n)=\Omega(g(n))
$$

nếu tồn tại hai hằng số \(c>0\) và \(n_0\in\mathbb N^+\) sao cho:

$$
\forall n\ge n_0,\qquad 0\le c g(n)\le f(n).
$$

Ở đây, \(n\) chạy trên miền kích thước đầu vào đang xét. Nếu bài toán chỉ định nghĩa trên một số kích thước, chẳng hạn các lũy thừa của 2, miền đó phải được nói rõ.

### 2.1. Vai trò của từng thành phần

| Thành phần | Vai trò |
| --- | --- |
| \(g(n)\) | Dạng tăng trưởng dùng làm cận dưới |
| \(c>0\) | Hệ số co giãn cố định của cận dưới |
| \(n_0\) | Ngưỡng từ đó bất đẳng thức luôn đúng |
| “Mọi \(n\ge n_0\)” | Yêu cầu cận đúng trên toàn bộ phần đuôi của miền xét |

Các hằng số \(c\) và \(n_0\) có thể phụ thuộc vào những hàm đang so sánh, nhưng không được phụ thuộc vào giá trị \(n\) đang thay đổi.

Ví dụ, chọn \(c=1/n\) để chứng minh \(n=\Omega(n^2)\) là không hợp lệ: \(c\) khi đó là một hàm của đầu vào, không phải một hằng số.

### 2.2. Thứ tự lượng từ là điều cốt lõi

Định nghĩa có cấu trúc:

$$
\exists c>0\;\exists n_0\;\forall n\ge n_0.
$$

Ta phải chọn được một cặp \((c,n_0)\) dùng chung cho mọi \(n\) từ ngưỡng trở đi. Không được mỗi khi \(n\) thay đổi lại chọn một \(c\) mới.

Một cận đúng tại một triệu điểm riêng lẻ vẫn chưa đủ nếu sau đó nó thất bại. Ngay cả việc đúng tại vô hạn giá trị của \(n\) cũng chưa đủ: định nghĩa yêu cầu đúng tại mọi giá trị đủ lớn trong miền đang xét.

### 2.3. Ký hiệu này biểu diễn quan hệ thuộc một lớp hàm

Ta thường viết:

$$
f(n)=\Omega(g(n)).
$$

Theo nghĩa tập hợp, cách viết chặt chẽ hơn là \(f\in\Omega(g)\): hàm \(f\) thuộc lớp các hàm có cận dưới tiệm cận theo \(g\). Dấu bằng ở cách viết quen thuộc không phải dấu bằng giữa hai hàm số.

Vì vậy, từ \(f(n)=\Omega(g(n))\), không được tự đổi vị trí và kết luận \(g(n)=\Omega(f(n))\).

## 3. Chứng minh một cận dưới bằng định nghĩa

Một chứng minh thường gồm ba việc:

1. Chọn hàm so sánh \(g(n)\).
2. Tìm \(c>0\), \(n_0\) sao cho \(f(n)\ge c g(n)\) với mọi \(n\ge n_0\).
3. Nêu rõ cặp hằng số đó và kết luận.

Không cần tìm hệ số \(c\) lớn nhất hoặc ngưỡng \(n_0\) nhỏ nhất. Một cặp hợp lệ là đủ.

### 3.1. Đa thức có các hệ số không âm

Cho:

$$
f(n)=4n^3+2n+9.
$$

Với mọi \(n\ge1\):

$$
f(n)\ge4n^3.
$$

Chọn \(c=4\), \(n_0=1\), ta được:

$$
f(n)=\Omega(n^3).
$$

Ta được phép bỏ các số hạng dương khi tìm cận dưới, vì việc bỏ chúng làm biểu thức nhỏ đi.

### 3.2. Đa thức có số hạng âm

Cho:

$$
f(n)=3n^2-5n+7.
$$

Không được viết ngay \(f(n)\ge3n^2\), vì số hạng \(-5n\) có thể kéo giá trị xuống. Thay vào đó, với \(n\ge5\):

$$
5n\le n^2,
$$

nên:

$$
f(n)\ge2n^2.
$$

Chọn \(c=2\), \(n_0=5\). Cận dưới đã được chứng minh mà không cần giải chính xác điểm giao giữa hai hàm.

### 3.3. Biểu thức có logarit

Xét:

$$
f(n)=4n\log_2 n-7n.
$$

Ta muốn chứng minh \(f(n)=\Omega(n\log_2 n)\). Với \(n\ge8\), \(\log_2 n\ge3\), do đó:

$$
3\log_2 n\ge9\ge7.
$$

Suy ra:

$$
4\log_2 n-7\ge\log_2 n.
$$

Nhân với \(n>0\):

$$
f(n)\ge n\log_2 n.
$$

Chọn \(c=1\), \(n_0=8\).

Biểu thức có thể âm tại một vài kích thước nhỏ; điều đó không cản trở việc so sánh tiệm cận ở phần đuôi, nơi nó không âm. Nếu đây là công thức mô hình hóa thời gian thực tế, miền hợp lệ của mô hình cũng phải được nêu rõ.

### 3.4. Chỉ cần đếm một phần công việc

Xét mã giả với \(n\ge1\):

```text
for i = 1 to n:
    for j = i + 1 to n:
        processPair(i, j)
```

Quy ước vòng lặp không chạy nếu cận đầu lớn hơn cận cuối. Số lần gọi `processPair` là:

$$
C(n)=(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2.
$$

Với \(n\ge2\), \(n-1\ge n/2\), nên:

$$
C(n)\ge\frac{n^2}{4}.
$$

Do đó \(C(n)=\Omega(n^2)\), với \(c=1/4\), \(n_0=2\).

Nếu mỗi lần gọi bắt buộc tốn ít nhất một đơn vị thời gian trong mô hình đang dùng, tổng thời gian cũng là \(\Omega(n^2)\). Không cần tính chính xác mọi phép tăng chỉ số và kiểm tra điều kiện để chứng minh cận dưới này.

Tuy nhiên, chỉ từ số lần gọi chưa thể kết luận thời gian là \(O(n^2)\): còn phải biết mỗi lần gọi có cận trên hằng số hay không.

## 4. Quan hệ giữa Ω, O và Θ

Trong cùng quy ước về các hàm không âm khi đầu vào đủ lớn:

| Ký hiệu | Ý nghĩa | Dạng bất đẳng thức khi \(n\) đủ lớn |
| --- | --- | --- |
| \(f(n)=O(g(n))\) | Cận trên | \(f(n)\le Cg(n)\), \(C>0\) |
| \(f(n)=\Omega(g(n))\) | Cận dưới | \(f(n)\ge cg(n)\), \(c>0\) |
| \(f(n)=\Theta(g(n))\) | Cận hai phía cùng bậc | \(c_1g(n)\le f(n)\le c_2g(n)\) |

### 4.1. Đảo chiều để chuyển cận dưới thành cận trên

Ta có:

$$
f(n)=\Omega(g(n))
\quad\Longleftrightarrow\quad
g(n)=O(f(n)).
$$

Thật vậy, \(f(n)\ge c g(n)\) tương đương:

$$
g(n)\le\frac1c f(n).
$$

Ví dụ:

$$
n^2=\Omega(n)
\quad\Longleftrightarrow\quad
n=O(n^2).
$$

Không được giữ nguyên thứ tự rồi thay ký hiệu: từ \(n=O(n^2)\) không suy ra \(n=\Omega(n^2)\).

### 4.2. Một cận dưới có thể đúng nhưng chưa chặt

Hàm \(f(n)=n^2\) thỏa cả ba phát biểu:

$$
f(n)=\Omega(1),\qquad
f(n)=\Omega(n),\qquad
f(n)=\Omega(n^2).
$$

Chẳng hạn, với \(n\ge1\), ta có \(n^2\ge n\ge1\).

Cả ba cận đều đúng, nhưng \(\Omega(n^2)\) mô tả mức tăng trưởng của hàm rõ hơn. Để kết luận \(\Theta(n^2)\), cần thêm cận trên \(O(n^2)\).

Việc một hàm có cận dưới \(\Omega(n)\) không loại trừ khả năng nó thực sự tăng như \(n^2\), \(n^3\) hoặc nhanh hơn.

### 4.3. Có cả hai phía thì được cận chặt

Nếu đã chứng minh:

$$
f(n)=\Omega(g(n))
\quad\text{và}\quad
f(n)=O(g(n)),
$$

thì:

$$
f(n)=\Theta(g(n)).
$$

Hai chứng minh có thể dùng hai ngưỡng khác nhau. Chọn ngưỡng lớn hơn trong hai ngưỡng là đủ để cả cận trên lẫn cận dưới cùng đúng.

## 5. Cách chứng minh một cận Ω là sai

Phủ định định nghĩa cho ta:

$$
f(n)\notin\Omega(g(n))
$$

khi với mọi \(c>0\) và mọi \(n_0\), đều tồn tại một \(n\ge n_0\) sao cho:

$$
f(n)<c g(n).
$$

Nói cách khác, bất kỳ hệ số dương cố định nào cũng sẽ bị phá vỡ tại một kích thước đủ xa.

### 5.1. Ví dụ: \(n\) không phải \(\Omega(n^2)\)

Giả sử ngược lại tồn tại \(c>0\), \(n_0\) sao cho:

$$
n\ge c n^2
\qquad\text{với mọi }n\ge n_0.
$$

Chia cho \(n>0\):

$$
1\ge cn
\quad\Longrightarrow\quad
n\le\frac1c.
$$

Nhưng ta luôn chọn được một số nguyên \(n\) lớn hơn cả \(n_0\) và \(1/c\). Khi đó bất đẳng thức thất bại. Vậy:

$$
n\notin\Omega(n^2).
$$

Một hệ số rất nhỏ có thể làm bất đẳng thức đúng trên một đoạn đầu rất dài; nó không thể khiến bất đẳng thức đúng mãi mãi.

### 5.2. Tỷ số là một công cụ so sánh hữu ích

Khi \(g(n)>0\), điều kiện \(f(n)\ge c g(n)\) tương đương:

$$
\frac{f(n)}{g(n)}\ge c.
$$

Nếu giới hạn tỷ số tồn tại, ta có các tiêu chuẩn sau:

| Giới hạn khi \(n\to\infty\) | Kết luận |
| --- | --- |
| \(f(n)/g(n)\to L\), với \(0<L<+\infty\) | \(f(n)=\Theta(g(n))\), nên cũng là \(\Omega(g(n))\) |
| \(f(n)/g(n)\to+\infty\) | \(f(n)=\Omega(g(n))\) |
| \(f(n)/g(n)\to0\) | \(f(n)\notin\Omega(g(n))\) |

Ví dụ:

$$
\frac{3n^2-5n+7}{n^2}
=3-\frac5n+\frac7{n^2}\longrightarrow3.
$$

Vì tỷ số tiến tới một số dương, \(f(n)=\Theta(n^2)\).

Trong khi đó:

$$
\frac{n}{n\log_2 n}=\frac1{\log_2 n}\longrightarrow0,
$$

nên \(n\notin\Omega(n\log n)\).

Những tiêu chuẩn này không đòi hỏi tính đạo hàm. Nhiều trường hợp chỉ cần chia từng số hạng cho hàm so sánh và nhận ra các phân số tiến về 0.

### 5.3. Tỷ số không có giới hạn chưa nói lên kết quả

Xét:

$$
f(n)=
\begin{cases}
n, & n\text{ chẵn},\\
n^3, & n\text{ lẻ}.
\end{cases}
\qquad g(n)=n^2.
$$

Tỷ số bằng \(1/n\) trên các số chẵn và bằng \(n\) trên các số lẻ.

- Không có cận dưới dương cố định cho tỷ số vì trên các số chẵn nó tiến về 0. Vậy \(f\notin\Omega(n^2)\).
- Không có cận trên cố định cho tỷ số vì trên các số lẻ nó tăng không giới hạn. Vậy \(f\notin O(n^2)\).

Ví dụ này cho thấy:

$$
f\notin O(g)\quad\text{không tự động suy ra}\quad f\in\Omega(g).
$$

Nếu tỷ số không có giới hạn, hãy quay về định nghĩa và kiểm tra toàn bộ phần đuôi hoặc các dãy con thích hợp. Không được kết luận chỉ từ vài giá trị lớn của hàm.

## 6. Ω không đồng nghĩa với trường hợp tốt nhất

Đây là một nhầm lẫn thường gặp. **Trường hợp tốt nhất, xấu nhất, trung bình** cho biết ta chọn hoặc tổng hợp chi phí trên các đầu vào như thế nào. **\(O\), \(\Omega\), \(\Theta\)** cho biết ta đặt loại cận nào lên hàm chi phí đã chọn.

Giả sử thuật toán \(A\) chạy trên đầu vào \(x\), có kích thước \(|x|=n\). Ký hiệu chi phí là \(T_A(x)\). Ta có thể định nghĩa:

$$
B_A(n)=\min_{|x|=n}T_A(x),
$$

$$
W_A(n)=\max_{|x|=n}T_A(x).
$$

Ở đây \(B_A\) là hàm trường hợp tốt nhất, còn \(W_A\) là hàm trường hợp xấu nhất. Cả hai đều có thể được đặt cận bằng \(O\), \(\Omega\) hoặc \(\Theta\).

### Ví dụ: tìm kiếm tuyến tính có dừng sớm

```text
function contains(array, target):
    for i = 0 to length(array) - 1:
        if array[i] == target:
            return true
    return false
```

Đếm số lần so sánh phần tử với `target`, với \(n\ge1\):

- Trường hợp tốt nhất: phần tử đầu tiên bằng `target`, nên \(B(n)=1=\Theta(1)\).
- Trường hợp xấu nhất: không có `target`, hoặc lần xuất hiện đầu tiên ở cuối, nên \(W(n)=n=\Theta(n)\).

Vì vậy:

$$
W(n)=\Omega(n)
$$

là một cận dưới của **thời gian trong trường hợp xấu nhất**. Nó hoàn toàn không nói rằng trường hợp tốt nhất cần thời gian tuyến tính.

Đối với hàm trung bình, phải nêu phân phối xác suất trên đầu vào trước khi tính kỳ vọng và đặt cận. Không thể lấy cận tốt nhất và xấu nhất rồi mặc nhiên suy ra cận trung bình.

## 7. Cận dưới của thuật toán và cận dưới của bài toán

Hai phát biểu sau khác nhau về phạm vi:

1. “Thuật toán \(A\) cần \(\Omega(n^2)\) phép toán trong trường hợp xấu nhất.”
2. “Bất kỳ thuật toán nào giải bài toán \(P\) trong mô hình đang xét đều cần \(\Omega(n^2)\) phép toán trong trường hợp xấu nhất.”

Phát biểu thứ nhất phân tích một cách giải cụ thể. Có thể tồn tại cách giải khác nhanh hơn.

Phát biểu thứ hai là cận dưới của bài toán. Để chứng minh, ta phải đưa ra lý do áp dụng cho mọi thuật toán được phép trong mô hình, chẳng hạn số thông tin cần thu thập, lượng dữ liệu đầu ra bắt buộc ghi hoặc cấu trúc cây quyết định.

### 7.1. Luôn nêu mô hình tính toán

Một kết luận cận dưới cần trả lời được:

- Đầu vào gồm những đối tượng nào và kích thước \(n\) được đo ra sao?
- Thuật toán được phép sử dụng những phép toán gì?
- Một phép toán được tính bao nhiêu đơn vị chi phí?
- Đang xét chi phí tốt nhất, xấu nhất hay kỳ vọng?
- Thuật toán phải trả lại loại kết quả nào?

Ví dụ, “sắp xếp cần \(\Omega(n\log n)\)” cần gắn với mô hình sắp xếp chỉ dựa trên so sánh. Nó không phải một kết luận vô điều kiện cho mọi dạng dữ liệu và mọi phép toán được phép.

### 7.2. Đọc một mảng chưa có cấu trúc: lập luận bằng đầu vào không phân biệt được

Xét bài toán xác định xem mảng \(n\) phần tử có chứa một giá trị `target` hay không. Giả sử mảng không có thứ tự hay thông tin phụ, và thuật toán tất định chỉ biết một phần tử thông qua việc đọc vị trí đó.

Xét một đầu vào không chứa `target`. Nếu thuật toán kết luận sau khi đọc ít hơn \(n\) vị trí, sẽ còn ít nhất một vị trí chưa đọc.

Ta tạo đầu vào thứ hai bằng cách thay phần tử tại vị trí chưa đọc bằng `target`, giữ nguyên mọi vị trí khác. Trên hai đầu vào, thuật toán đã quan sát cùng thông tin nên sẽ đưa ra cùng kết luận. Nhưng hai đáp án đúng phải khác nhau.

Do đó, để luôn đúng, thuật toán phải đọc đủ \(n\) vị trí trên đầu vào không chứa `target`. Nếu mỗi lần đọc có chi phí đơn vị, trường hợp xấu nhất là \(\Omega(n)\).

Tìm kiếm tuyến tính đạt \(O(n)\), nên nó đạt cận \(\Theta(n)\) trong trường hợp xấu nhất của mô hình này.

## 8. Hai mẫu chứng minh cận dưới phổ biến

### 8.1. Công việc bắt buộc: tìm phần tử lớn nhất

Giả sử có \(n\) phần tử phân biệt và thuật toán chỉ xác định thứ tự bằng các phép so sánh từng cặp.

Mỗi phần tử không phải lớn nhất phải có bằng chứng rằng nó nhỏ hơn một phần tử khác. Trong mô hình so sánh, bằng chứng đó có thể thu được khi phần tử ấy thua một lần so sánh.

Có \(n-1\) phần tử không phải lớn nhất. Mỗi phép so sánh chỉ tạo ra một phần tử thua, nên để loại đủ \(n-1\) ứng viên cần ít nhất \(n-1\) phép so sánh.

Với \(n\ge2\):

$$
n-1\ge\frac n2.
$$

Vì vậy bài toán tìm phần tử lớn nhất có cận dưới \(\Omega(n)\) trong mô hình so sánh. Một lượt duyệt dùng đúng \(n-1\) phép so sánh, nên cận này đạt được.

Lập luận mạnh hơn việc nói “đoạn mã của tôi có một vòng lặp”: nó giải thích vì sao mọi cách giải bằng so sánh đều phải thu thập đủ bằng chứng.

### 8.2. Đếm số kết quả cần phân biệt: sắp xếp bằng so sánh

Xét thuật toán sắp xếp tất định bằng so sánh trên \(n\) khóa phân biệt. Có \(n!\) thứ tự có thể có của các khóa đầu vào.

Một lần so sánh hai khóa phân biệt có hai kết quả. Một cây quyết định nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá. Để phân biệt đủ \(n!\) khả năng, cần:

$$
2^h\ge n!.
$$

Lấy logarit cơ số 2:

$$
h\ge\log_2(n!).
$$

Để thấy cận này là \(\Omega(n\log n)\), chú ý rằng trong tích \(n!\) có ít nhất \(n/2\) thừa số lớn hơn hoặc bằng \(n/2\). Với \(n\ge4\):

$$
n!\ge\left(\frac n2\right)^{n/2},
$$

nên:

$$
\log_2(n!)
\ge\frac n2\log_2\frac n2
=\frac n2(\log_2 n-1)
\ge\frac n4\log_2 n.
$$

Vì thế, trên ít nhất một đầu vào kích thước \(n\), thuật toán phải thực hiện \(\Omega(n\log n)\) phép so sánh.

Đây là cận dưới cho trường hợp xấu nhất trong mô hình vừa nêu. Nếu dữ liệu là các số nguyên có miền giá trị bị hạn chế và thuật toán được khai thác phép toán khác ngoài so sánh, cần phân tích lại các giả thiết trước khi áp dụng kết luận.

### 8.3. Kích thước đầu ra cũng tạo ra cận dưới

Nếu một bài toán yêu cầu xuất tường minh \(m\) mục kết quả và mỗi thao tác chỉ ghi được một số mục bị chặn bởi hằng số, riêng việc ghi đầu ra đã cần \(\Omega(m)\) thao tác.

Ví dụ, xuất tất cả các cặp chỉ số \((i,j)\) với \(1\le i<j\le n\) tạo ra:

$$
m=\frac{n(n-1)}2=\Theta(n^2)
$$

cặp. Do đó thời gian xuất tường minh là \(\Omega(n^2)\) trong mô hình ghi một cặp với chi phí hằng số.

Nếu yêu cầu chỉ trả về số lượng cặp hoặc một mô tả nén, đầu ra đã thay đổi, và lập luận phải thay đổi theo. Không thể áp cận của bài toán liệt kê cho bài toán chỉ tính số lượng.

## 9. Một số quy tắc suy luận an toàn

Các quy tắc dưới đây giả sử những hàm liên quan không âm khi \(n\) đủ lớn.

### 9.1. Tính bắc cầu

Nếu:

$$
f(n)=\Omega(g(n)),\qquad g(n)=\Omega(h(n)),
$$

thì:

$$
f(n)=\Omega(h(n)).
$$

Thật vậy, từ \(f\ge c_1g\) và \(g\ge c_2h\), ta có \(f\ge c_1c_2h\) sau ngưỡng lớn hơn trong hai ngưỡng.

### 9.2. Nhân với hằng số dương

Với \(k>0\) cố định:

$$
f(n)=\Omega(g(n))
\quad\Longleftrightarrow\quad
k f(n)=\Omega(g(n)).
$$

Hệ số chứng minh được điều chỉnh tương ứng. Điều này không áp dụng theo cách tương tự nếu \(k\) là một hàm có thể tiến về 0, chẳng hạn \(k(n)=1/n\).

### 9.3. Cộng một phần không âm

Nếu \(f(n)=\Omega(g(n))\) và \(h(n)\ge0\) khi \(n\) đủ lớn, thì:

$$
f(n)+h(n)=\Omega(g(n)).
$$

Không được tự thay phép cộng bằng phép trừ. Ví dụ:

$$
f(n)=n^2+n=\Omega(n^2),
$$

nhưng:

$$
f(n)-n^2=n\notin\Omega(n^2).
$$

Các số hạng có cùng bậc có thể triệt tiêu nhau, nên cần biến đổi biểu thức trước khi xác định cận.

## 10. Những lỗi cần tránh khi trình bày cận dưới

| Lập luận chưa đúng | Vấn đề | Cách sửa |
| --- | --- | --- |
| “Chọn \(c=1/n\)” | Hằng số chứng minh phụ thuộc đầu vào | Tìm một số dương cố định |
| “Thử nhiều giá trị đều thấy đúng” | Chưa chứng minh cho mọi \(n\) đủ lớn | Dùng bất đẳng thức hoặc giới hạn có điều kiện phù hợp |
| “\(\Omega\) là trường hợp tốt nhất” | Nhầm loại cận với cách chọn đầu vào | Đặt tên hàm tốt nhất hoặc xấu nhất rồi mới đặt cận |
| “Không thuộc \(O(g)\) nên thuộc \(\Omega(g)\)” | Bỏ qua các hàm dao động | Kiểm tra định nghĩa trên toàn bộ phần đuôi |
| “Thuật toán này chậm nên bài toán phải chậm” | Chưa xét các thuật toán khác | Tìm công việc bắt buộc trong mô hình chung |
| “Có cận \(\Omega(n)\) nên tăng trưởng tuyến tính” | Cận dưới có thể chưa chặt | Tìm thêm cận trên tương ứng |
| “Mọi cách sắp xếp đều cần \(n\log n\)” | Thiếu giả thiết mô hình so sánh | Ghi rõ dữ liệu và phép toán được phép |

Một phát biểu tốt có thể viết: “Trong mô hình mỗi lần đọc mảng có chi phí đơn vị, thời gian trường hợp xấu nhất của thuật toán tìm kiếm tuyến tính trên mảng \(n\) phần tử là \(\Theta(n)\); cận dưới \(\Omega(n)\) đạt trên đầu vào không có phần tử cần tìm.”

## 11. Bài tập tự kiểm tra

### Bài 1 — Tìm hằng số chứng minh

Chứng minh:

$$
5n^2-8n+3=\Omega(n^2).
$$

Hãy nêu cụ thể \(c\) và \(n_0\).

### Bài 2 — Cận dưới đúng nhưng có thể chưa chặt

Với \(f(n)=n^2+10\), hãy xác định các phát biểu nào đúng:

1. \(f(n)=\Omega(1)\).
2. \(f(n)=\Omega(n)\).
3. \(f(n)=\Omega(n^2)\).
4. \(f(n)=\Omega(n^3)\).

### Bài 3 — Phủ định cận dưới

Dùng định nghĩa hoặc tỷ số để chứng minh:

$$
\log_2 n\notin\Omega(n).
$$

### Bài 4 — Đếm vòng lặp

Đếm số lần gọi `work` và tìm một cận dưới theo \(n\):

```text
for i = 1 to n:
    for j = 1 to i:
        work()
```

Giả sử mỗi lần gọi `work` tốn ít nhất một đơn vị thời gian.

### Bài 5 — Tốt nhất và xấu nhất

Một hàm kiểm tra mảng dừng ngay khi gặp số âm, trả về `true`; nếu duyệt hết mà không gặp thì trả về `false`. Với \(n\ge1\), hãy nêu cận chặt cho số lần kiểm tra phần tử trong trường hợp tốt nhất và xấu nhất.

### Bài 6 — Hàm dao động

Cho:

$$
f(n)=
\begin{cases}
n^2, & n\text{ chẵn},\\
n, & n\text{ lẻ}.
\end{cases}
$$

Hàm này có thuộc \(\Omega(n^2)\) không? Có thuộc \(\Omega(n)\) không?

### Bài 7 — Phạm vi của kết luận

Một chương trình liệt kê mọi tập con của một tập \(n\) phần tử có \(2^n\) kết quả. Từ yêu cầu xuất tường minh mỗi tập con thành ít nhất một mục kết quả, có thể suy ra cận dưới nào cho số thao tác ghi mục? Có áp dụng cùng lập luận cho bài toán chỉ trả về số lượng tập con không?

### Gợi ý và đáp án

**Bài 1.** Khi \(n\ge4\), \(8n\le2n^2\). Vì vậy:

$$
5n^2-8n+3\ge3n^2.
$$

Có thể chọn \(c=3\), \(n_0=4\). Không cần tối ưu hai hằng số.

**Bài 2.** Ba phát biểu đầu đúng vì, với \(n\ge1\):

$$
n^2+10\ge n^2\ge n\ge1.
$$

Phát biểu thứ tư sai do:

$$
\frac{n^2+10}{n^3}=\frac1n+\frac{10}{n^3}\longrightarrow0.
$$

**Bài 3.** Một cách phản chứng không cần dùng giới hạn đã biết là chỉ xét dãy con \(n=2^k\). Khi đó:

$$
\frac{\log_2 n}{n}=\frac{k}{2^k}.
$$

Với \(k\ge2\), khai triển nhị thức cho \(2^k=(1+1)^k\ge\binom{k}{2}=k(k-1)/2\), nên:

$$
\frac{k}{2^k}\le\frac2{k-1}\longrightarrow0.
$$

Nếu tồn tại một cận dưới dương cố định cho tỷ số trên mọi \(n\) đủ lớn, cận ấy cũng phải đúng trên dãy \(n=2^k\), mâu thuẫn. Do đó không có cận \(\Omega(n)\).

**Bài 4.** Số lần gọi là:

$$
C(n)=1+2+\cdots+n=\frac{n(n+1)}2\ge\frac12n^2.
$$

Vậy số lần gọi là \(\Omega(n^2)\), với \(c=1/2\), \(n_0=1\). Tổng thời gian có cùng cận dưới. Để kết luận tổng thời gian là \(\Theta(n^2)\), cần thêm giả thiết mỗi lần gọi có chi phí \(O(1)\), cùng chi phí điều khiển vòng lặp hằng số mỗi bước.

**Bài 5.** Tốt nhất có số âm ngay đầu mảng: 1 lần, tức \(\Theta(1)\). Xấu nhất không có số âm hoặc số âm đầu tiên nằm cuối: \(n\) lần, tức \(\Theta(n)\). Phát biểu \(W(n)=\Omega(n)\) vẫn là cận của hàm trường hợp xấu nhất.

**Bài 6.** Không thuộc \(\Omega(n^2)\), vì ở các số lẻ, tỷ số \(f(n)/n^2=1/n\) tiến về 0. Có thuộc \(\Omega(n)\), vì \(f(n)\ge n\) với mọi \(n\ge1\); chọn \(c=1\), \(n_0=1\).

**Bài 7.** Nếu một thao tác chỉ ghi được một số mục bị chặn bởi hằng số, số thao tác ghi là \(\Omega(2^n)\). Đây chỉ là cận dưới từ số mục; biểu diễn từng tập con có thể còn đòi hỏi thêm công việc. Bài toán chỉ trả về số lượng \(2^n\) không xuất từng tập con, nên không áp dụng cận từ việc liệt kê. Chi phí tính và biểu diễn con số còn phụ thuộc mô hình số học.

## 12. Những ý chính cần nhớ

- \(f(n)=\Omega(g(n))\) nghĩa là tồn tại \(c>0\), \(n_0\) sao cho \(f(n)\ge c g(n)\) với mọi \(n\ge n_0\).
- Hệ số \(c\) phải cố định; một cận đúng ở nhiều điểm riêng lẻ chưa đủ.
- \(\Omega\) là cận dưới của một hàm, còn tốt nhất, xấu nhất và trung bình là những cách xác định hàm chi phí đó.
- Một cận dưới có thể chưa chặt. Cần cả \(O(g)\) và \(\Omega(g)\) để kết luận \(\Theta(g)\).
- Chứng minh cận dưới của bài toán cần lý do áp dụng cho mọi thuật toán trong mô hình, thay vì chỉ phân tích một đoạn mã cụ thể.
- Các phép đếm công việc bắt buộc, lập luận về thông tin chưa đọc, cây quyết định và kích thước đầu ra là những cách xây dựng cận dưới có cơ sở.