# Cây đệ quy: chi phí tại nút, tại mức và toàn cây

Cây đệ quy là một cách trực quan để giải hệ thức truy hồi. Mỗi nút biểu diễn một lời gọi thuật toán; các nút con biểu diễn những bài toán nhỏ hơn mà lời gọi đó tạo ra. Để tính thời gian chạy, ta gán chi phí cho từng nút rồi cộng chi phí của toàn bộ cây.

Phương pháp này giúp trả lời ba câu hỏi khác nhau:

- **Chi phí tại nút:** một lời gọi làm bao nhiêu công việc ngoài các lời gọi con?
- **Chi phí tại mức:** tất cả lời gọi có cùng độ sâu đóng góp tổng cộng bao nhiêu công việc?
- **Chi phí toàn cây:** cộng chi phí của mọi nút, kể cả các lời gọi cơ sở, ta được thời gian chạy bao nhiêu?

Một cây có thể rất sâu nhưng ít nút ở mỗi mức; cũng có thể nông nhưng có rất nhiều nút. Tương tự, số nút không đủ để xác định thời gian nếu chi phí tại các nút khác nhau. Vì vậy, cần kết hợp hình dạng cây với hàm chi phí của từng lời gọi.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ xây dựng cách tính chi phí theo nút, theo mức và toàn cây; phân tích các dạng tổng hình học; áp dụng vào tìm kiếm nhị phân, merge sort, quicksort và Fibonacci; đồng thời phân biệt tổng công việc tuần tự với thời gian đường găng trong mô hình song song.

Sau bài học, bạn có thể:

- Vẽ cây đệ quy từ một hệ thức truy hồi.
- Xác định chi phí ngoài đệ quy tại một nút có kích thước \(m\).
- Tính tổng chi phí ở mức \(k\) bằng cách cộng chi phí của mọi nút thuộc mức đó.
- Xác định chiều cao, số lá và tổng số nút của cây trong các trường hợp phù hợp.
- Cộng chi phí của toàn cây để suy ra thời gian chạy.
- Nhận biết khi gốc, các mức giữa hoặc lá chi phối tổng.
- Phân tích cây không cân bằng hoặc có kích thước bài toán con phụ thuộc dữ liệu.
- Phân biệt tổng công việc, độ sâu ngăn xếp và thời gian thực thi song song.

## 1. Cây đệ quy biểu diễn điều gì?

Xét thuật toán có hệ thức truy hồi:

\[
T(n)=2T(n/2)+\Theta(n),
\]

với trường hợp cơ sở có chi phí hằng số.

Một lời gọi kích thước \(n\):

1. Thực hiện công việc ngoài đệ quy có chi phí \(\Theta(n)\).
2. Tạo hai lời gọi con, mỗi lời gọi có kích thước \(n/2\).
3. Chờ hai lời gọi con hoàn tất rồi trả kết quả.

Ta biểu diễn cấu trúc này bằng cây:

~~~text
                         n
                    /         \
                  n/2         n/2
                 /   \       /   \
               n/4   n/4   n/4   n/4
               ...   ...   ...   ...
~~~

- Gốc là lời gọi ban đầu.
- Mỗi nút là một lời gọi xử lý một bài toán con.
- Cạnh nối một lời gọi với lời gọi con do nó tạo ra.
- Lá là lời gọi đạt trường hợp cơ sở.
- Độ sâu của nút là số cạnh từ gốc đến nút đó.

Nếu các lời gọi con được thực hiện tuần tự, thời gian tổng là tổng chi phí tại mọi nút. Cây mô tả tất cả lời gọi được thực hiện, kể cả các lời gọi đã hoàn tất trước khi nhánh tiếp theo bắt đầu.

Cây đệ quy vì thế là một cách viết lại truy hồi dưới dạng tổng:

\[
T(n)=\sum_{v\in\mathcal{T}(n)}c(v),
\]

trong đó \(\mathcal{T}(n)\) là tập tất cả nút của cây và \(c(v)\) là chi phí tại nút \(v\), bao gồm cả chi phí ở lá theo quy ước đã chọn.

## 2. Chi phí tại một nút

Gọi \(m\) là kích thước bài toán được xử lý tại một nút. Chi phí tại nút thường là phần việc thực hiện trực tiếp ở lời gọi đó, không tính thời gian bên trong các lời gọi con.

Ký hiệu:

\[
c(v)=g(m_v),
\]

trong đó \(m_v\) là kích thước bài toán tại nút \(v\), còn \(g\) là hàm chi phí ngoài đệ quy.

Các công việc có thể nằm trong \(g(m)\):

- Kiểm tra trường hợp cơ sở.
- Tính vị trí chia hoặc chọn chốt.
- Phân hoạch dữ liệu.
- Sao chép hoặc cấp phát mảng con.
- Trộn hoặc kết hợp kết quả.
- Duyệt các phần tử không thuộc lời gọi con.
- Đọc, ghi dữ liệu nếu mô hình chi phí có tính I/O.
- Tạo và điều phối tác vụ nếu mô hình thực thi yêu cầu tính khoản này.

### Ví dụ: ba kiểu chi phí nút

| Công việc tại một lời gọi kích thước \(m\) | Chi phí nút điển hình |
|---|---:|
| So sánh một số hằng số phần tử | \(\Theta(1)\) |
| Duyệt toàn bộ đoạn dữ liệu | \(\Theta(m)\) |
| So sánh mọi cặp phần tử trong đoạn | \(\Theta(m^2)\) |

Không nên gán chi phí \(\Theta(1)\) cho mọi nút chỉ vì mỗi lời gọi có số dòng mã gần như giống nhau. Một dòng quét mảng vẫn có chi phí phụ thuộc kích thước mảng.

### Chi phí của lá

Lá là lời gọi không tạo thêm lời gọi con. Nếu trường hợp cơ sở xử lý tối đa một số hằng số phần tử, chi phí mỗi lá thường là \(\Theta(1)\).

Tuy nhiên, không phải trường hợp cơ sở nào cũng có chi phí hằng số. Một lời gọi cơ sở có thể xử lý một mảng nhỏ nhưng kích thước ngưỡng được xem là hằng số; khi đó chi phí vẫn là hằng số theo \(n\). Nếu ngưỡng phụ thuộc \(n\), hoặc một lá cần xử lý dữ liệu lớn, phải mô hình hóa riêng.

Để tránh đếm hai lần, có thể chọn một trong hai cách:

- Gán \(g(m)\) cho các nút trong và gán chi phí cơ sở cho các lá.
- Gán chi phí tổng của từng lời gọi, kể cả lá, vào \(c(v)\).

Sau đó chỉ cộng đúng một lần cho mỗi thao tác.

## 3. Chi phí tại một mức

Mức \(k\) gồm tất cả nút có độ sâu \(k\), với gốc ở mức \(0\).

Gọi \(\mathcal{L}_k\) là tập các nút ở mức \(k\). Tổng chi phí ngoài đệ quy tại mức đó là:

\[
\boxed{
W_k=\sum_{v\in\mathcal{L}_k}g(m_v)
}
\]

Công thức này dùng được cả khi các nút có kích thước khác nhau.

Với cây đều có \(a\) lời gọi con ở mỗi nút và kích thước mỗi bài toán con bằng \(1/b\) kích thước cha, ta có:

- Số nút ở mức \(k\): \(a^k\).
- Kích thước mỗi nút ở mức \(k\): \(n/b^k\).
- Chi phí mỗi nút ở mức \(k\): \(g(n/b^k)\).

Do đó:

\[
\boxed{
W_k=a^k g(n/b^k).
}
\]

Đây là công thức quan trọng nhất khi phân tích cây đệ quy cân bằng.

### Ví dụ: hai nhánh chia đôi

Với:

\[
T(n)=2T(n/2)+g(n),
\]

mức \(k\) có \(2^k\) nút, mỗi nút có kích thước \(n/2^k\). Vì vậy:

\[
W_k=2^k g(n/2^k).
\]

Nếu \(g(m)=m\), ta có:

\[
W_k=2^k\cdot\frac{n}{2^k}=n.
\]

Tổng chi phí tại mỗi mức là tuyến tính, dù số nút tăng gấp đôi sau mỗi mức.

Nếu \(g(m)=m^2\), ta có:

\[
W_k=2^k\left(\frac{n}{2^k}\right)^2
=\frac{n^2}{2^k}.
\]

Tổng chi phí mỗi mức giảm một nửa khi đi xuống sâu hơn.

## 4. Chiều cao cây và số lá

Chiều cao là số mức trên đường từ gốc đến lá sâu nhất. Với cây chia đều, kích thước ở mức \(h\) là:

\[
\frac{n}{b^h}.
\]

Giả sử lời gọi dừng khi kích thước không vượt quá hằng số \(n_0\). Ta giải:

\[
\frac{n}{b^h}\leq n_0.
\]

Suy ra:

\[
h\geq\log_b\frac{n}{n_0}.
\]

Vì \(n_0\) là hằng số:

\[
\boxed{h=\Theta(\log n).}
\]

Nếu mỗi nút tạo \(a\) con và cây gần đầy đủ, số lá là:

\[
L(n)=a^h.
\]

Thay \(h=\log_b n+O(1)\):

\[
\boxed{
L(n)=\Theta(n^{\log_b a}).
}
\]

Kết quả này cho biết số lời gọi cơ sở, không trực tiếp cho biết tổng thời gian. Nếu chi phí ở các nút trong lớn, chúng có thể chi phối tổng; nếu chi phí mỗi nút hằng số, số nút hoặc số lá có thể là yếu tố chính.

### Tổng số nút

Với cây đầy đủ có \(a\) con mỗi nút và \(h\) mức trong:

\[
N_{\mathrm{internal}}
=
1+a+a^2+\cdots+a^{h-1}.
\]

Nếu \(a>1\), đây là tổng hình học:

\[
N_{\mathrm{internal}}=\Theta(a^h).
\]

Cộng thêm lá, tổng số nút vẫn có bậc \(\Theta(a^h)\). Nếu \(a=1\), cây là một đường và tổng số nút là \(\Theta(h)\).

Cần phân biệt:

- Chiều cao: số lời gọi lồng nhau sâu nhất.
- Số lá: số lời gọi cơ sở.
- Tổng số nút: số lời gọi được thực hiện.
- Tổng chi phí: tổng chi phí tại mọi nút.

Các đại lượng này chỉ cùng bậc trong một số cấu trúc đặc biệt.

## 5. Chi phí toàn cây

Nếu các lời gọi con chạy tuần tự, tổng thời gian được tính bằng tổng chi phí của tất cả nút trong cây:

\[
\boxed{
T(n)=
\sum_{k=0}^{h-1}W_k
+
W_{\mathrm{leaves}}
}
\]

Trong đó:

- \(W_k\) là tổng chi phí nút trong ở mức \(k\).
- \(W_{\mathrm{leaves}}\) là tổng chi phí của các lời gọi cơ sở.

Với cây chia đều và chi phí lá \(\Theta(1)\):

\[
T(n)
=
\sum_{k=0}^{h-1}
a^k g(n/b^k)
+
\Theta(a^h).
\]

Cách tính thực tế:

1. Xác định số nút ở từng mức.
2. Xác định kích thước mỗi nút.
3. Tính chi phí một nút.
4. Nhân hoặc cộng để có chi phí cả mức.
5. Cộng các mức và chi phí lá.
6. Rút gọn tổng bằng công thức số học, hình học hoặc so sánh số hạng chi phối.

### Ba nơi có thể chi phối tổng

- **Gốc hoặc các mức trên:** chi phí tại một nút lớn và giảm nhanh khi chia nhỏ.
- **Các mức giữa:** nhiều mức có tổng chi phí gần bằng nhau.
- **Các mức dưới và lá:** số lượng nút tăng nhanh, khiến tổng chi phí ở gần đáy lớn nhất.

Không thể chọn nơi chi phối chỉ bằng cách nhìn số nút. Phải tính \(W_k\).

## 6. Ba mẫu tổng chi phí thường gặp

Xét truy hồi chia đều:

\[
T(n)=aT(n/b)+\Theta(n^d),
\]

với \(a\geq1\), \(b>1\), \(d\geq0\) là các hằng số.

Ở mức \(k\), số nút là \(a^k\), kích thước mỗi nút là \(n/b^k\), và chi phí một nút là \(\Theta((n/b^k)^d)\). Do đó:

\[
\begin{aligned}
W_k
&=a^k\Theta((n/b^k)^d)\\
&=\Theta\left(n^d\left(\frac{a}{b^d}\right)^k\right).
\end{aligned}
\]

Đặt:

\[
r=\frac{a}{b^d}.
\]

Tổng thời gian phụ thuộc vào việc \(r\) nhỏ hơn, bằng hay lớn hơn \(1\).

### 6.1. Tổng giảm dần: gốc chi phối

Nếu \(r<1\), chi phí mức giảm theo cấp số nhân:

\[
W_k=\Theta(n^d r^k).
\]

Tổng các mức:

\[
\sum_{k=0}^{h-1}W_k
=
\Theta(n^d)\sum_{k=0}^{h-1}r^k
=
\Theta(n^d),
\]

vì tổng hình học với \(0<r<1\) bị chặn bởi hằng số.

Trong trường hợp này, chi phí ở gốc và một số mức đầu chi phối tổng. Chi phí lá có bậc \(n^{\log_b a}\), nhỏ hơn \(n^d\) do \(a<b^d\).

Ví dụ:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

Ở mức \(k\):

\[
W_k
=
2^k\Theta((n/2^k)^2)
=
\Theta(n^2/2^k).
\]

Vì thế:

\[
T(n)
=
\Theta\left(
n^2+\frac{n^2}{2}+\frac{n^2}{4}+\cdots
\right)
=
\boxed{\Theta(n^2)}.
\]

### 6.2. Tổng không đổi theo mức: mọi mức cùng đóng góp

Nếu \(r=1\), ta có:

\[
W_k=\Theta(n^d)
\]

ở mọi mức. Cây có \(\Theta(\log n)\) mức, nên:

\[
\boxed{T(n)=\Theta(n^d\log n).}
\]

Ví dụ:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở mức \(k\):

\[
W_k
=
2^k\Theta(n/2^k)
=
\Theta(n).
\]

Có \(\Theta(\log n)\) mức trong, và tổng chi phí lá là \(\Theta(n)\). Vì vậy:

\[
T(n)=\Theta(n\log n).
\]

### 6.3. Tổng tăng dần: các mức dưới chi phối

Nếu \(r>1\), chi phí mức tăng theo cấp số nhân:

\[
W_k=\Theta(n^d r^k).
\]

Các mức gần lá chi phối tổng. Với \(h=\log_b n+O(1)\), chi phí mức cuối có bậc:

\[
n^d r^h
=
\Theta(n^{\log_b a}).
\]

Do đó:

\[
\boxed{T(n)=\Theta(n^{\log_b a}).}
\]

Ví dụ:

\[
T(n)=4T(n/2)+\Theta(n).
\]

Ở mức \(k\):

\[
W_k
=
4^k\Theta(n/2^k)
=
\Theta(n2^k).
\]

Chi phí tăng gấp đôi qua mỗi mức. Vì có khoảng \(\log_2 n\) mức, mức cuối có chi phí bậc:

\[
n\cdot 2^{\log_2 n}=n^2.
\]

Tổng là một cấp số nhân tăng, nên:

\[
T(n)=\Theta(n^2).
\]

### Bảng tóm tắt

| Tỷ lệ \(r=a/b^d\) | Chi phí mỗi mức | Phần chi phối | Tổng thời gian |
|---|---|---|---|
| \(r<1\) | Giảm dần | Gốc và các mức trên | \(\Theta(n^d)\) |
| \(r=1\) | Cùng bậc | Tất cả các mức | \(\Theta(n^d\log n)\) |
| \(r>1\) | Tăng dần | Các mức dưới và lá | \(\Theta(n^{\log_b a})\) |

Bảng này áp dụng cho truy hồi chia đều với chi phí ngoài đệ quy dạng \(\Theta(n^d)\) và trường hợp cơ sở hằng số. Với chi phí dạng \(n^d\log^q n\), kích thước con không đều hoặc số nhánh thay đổi, cần tính tổng mức cụ thể thay vì áp dụng bảng trực tiếp.

## 7. Ví dụ: tìm kiếm nhị phân

Tìm kiếm nhị phân trên mảng đã sắp xếp chỉ tiếp tục trên một nửa đoạn còn khả năng chứa giá trị cần tìm.

~~~text
function binary_search(A, left, right, target):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == target:
        return mid
    if target < A[mid]:
        return binary_search(A, left, mid - 1, target)
    return binary_search(A, mid + 1, right, target)
~~~

Một lời gọi tạo tối đa một lời gọi con có kích thước bằng một nửa. Chi phí tại mỗi nút gồm tính mid và một số phép so sánh:

\[
g(m)=\Theta(1).
\]

Cây là một đường, không phải cây nhị phân đầy đủ, vì mỗi lần thực thi chỉ chọn một nhánh. Ở mức \(k\), có tối đa một nút và chi phí là \(\Theta(1)\).

Chiều cao là:

\[
h=\Theta(\log n).
\]

Tổng chi phí:

\[
T(n)=
\underbrace{\Theta(1)+\Theta(1)+\cdots+\Theta(1)}_{\Theta(\log n)\text{ mức}}
=
\boxed{\Theta(\log n)}.
\]

Trường hợp tìm thấy ngay có thể chỉ đi qua một nút, nhưng trường hợp xấu nhất có \(\Theta(\log n)\) mức. Cây đệ quy mô tả đường thực thi; nó không tạo cả hai nhánh cùng lúc.

## 8. Ví dụ: merge sort

Merge sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai kết quả.

~~~text
function merge_sort(A):
    if size(A) <= 1:
        return A

    split A into left and right
    sorted_left = merge_sort(left)
    sorted_right = merge_sort(right)

    return merge(sorted_left, sorted_right)
~~~

Mỗi nút trong tạo hai nút con kích thước gần \(m/2\). Chi phí ngoài đệ quy gồm chia đoạn và trộn. Trộn phải xét toàn bộ \(m\) phần tử:

\[
g(m)=\Theta(m).
\]

Ở mức \(k\):

- Có \(2^k\) nút.
- Mỗi nút có kích thước gần \(n/2^k\).
- Chi phí mỗi nút là \(\Theta(n/2^k)\).

Tổng chi phí mức:

\[
W_k
=
2^k\Theta(n/2^k)
=
\Theta(n).
\]

Chiều cao cây là \(\Theta(\log n)\). Chi phí lá là \(\Theta(n)\), vì có khoảng \(n\) lá với chi phí hằng số.

Vì vậy:

\[
T(n)
=
\Theta(n)\cdot\Theta(\log n)+\Theta(n)
=
\boxed{\Theta(n\log n)}.
\]

### Cây minh họa với \(n=8\)

~~~text
                         8
                  /             \
                 4               4
               /   \           /   \
              2     2         2     2
             / \   / \       / \   / \
            1   1 1   1     1   1 1   1
~~~

Nếu chi phí trộn tại một nút kích thước \(m\) tỷ lệ với \(m\), thì:

| Mức | Số nút | Kích thước mỗi nút | Tổng chi phí mức |
|---:|---:|---:|---:|
| 0 | 1 | 8 | \(\Theta(8)\) |
| 1 | 2 | 4 | \(\Theta(8)\) |
| 2 | 4 | 2 | \(\Theta(8)\) |
| 3 | 8 | 1 | \(\Theta(8)\) nếu tính lá hằng số |

Ví dụ nhỏ cho thấy số nút tăng nhưng kích thước mỗi nút giảm tương ứng. Tổng chi phí mỗi mức vẫn cùng bậc.

## 9. Ví dụ: chi phí nút hằng số nhưng tổng cây tuyến tính

Xét:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Mỗi nút trong làm một lượng công việc hằng số. Ở mức \(k\), có \(2^k\) nút, nên:

\[
W_k=\Theta(2^k).
\]

Cây dừng sau \(h=\Theta(\log n)\) mức. Số lá là:

\[
2^h=\Theta(n).
\]

Tổng số nút là:

\[
1+2+4+\cdots+\Theta(n)=\Theta(n).
\]

Vì mỗi nút có chi phí hằng số:

\[
\boxed{T(n)=\Theta(n)}.
\]

Đây là ví dụ cho thấy một lời gọi có chi phí nhỏ vẫn có thể tạo ra tổng công việc lớn vì số lượng lời gọi tăng theo từng mức.

## 10. Ví dụ: chi phí mỗi mức tăng và lá chi phối

Xét:

\[
T(n)=3T(n/2)+\Theta(n).
\]

Ở mức \(k\):

- Số nút: \(3^k\).
- Kích thước mỗi nút: \(n/2^k\).
- Chi phí mỗi nút: \(\Theta(n/2^k)\).

Do đó:

\[
W_k
=
3^k\Theta(n/2^k)
=
\Theta(n(3/2)^k).
\]

Tổng chi phí mức tăng theo tỷ lệ \(3/2\). Các mức cuối chi phối tổng.

Chiều cao:

\[
h=\Theta(\log_2 n).
\]

Ở mức cuối, tổng chi phí có bậc:

\[
n(3/2)^{\log_2 n}
=
n\cdot n^{\log_2(3/2)}
=
n^{\log_2 3}.
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n^{\log_2 3}).}
\]

Ta cũng có thể thấy số lá là \(3^h=\Theta(n^{\log_2 3})\), cùng bậc với tổng chi phí vì chi phí lá hằng số và các mức trong tạo thành tổng hình học tăng.

## 11. Ví dụ: chi phí nút dạng \(m\log m\)

Không phải chi phí ngoài đệ quy lúc nào cũng là một lũy thừa đơn giản.

Xét:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

Ở mức \(k\), có \(2^k\) nút kích thước \(n/2^k\). Chi phí một nút là:

\[
\Theta\left(
\frac{n}{2^k}\log\frac{n}{2^k}
\right).
\]

Tổng chi phí mức:

\[
\begin{aligned}
W_k
&=
2^k\Theta\left(
\frac{n}{2^k}\log\frac{n}{2^k}
\right)\\
&=
\Theta\left(n(\log n-k)\right)
\end{aligned}
\]

với \(k\) từ \(0\) đến khoảng \(\log_2 n\).

Cộng các mức:

\[
\begin{aligned}
\sum_{k=0}^{h-1}W_k
&=
\Theta\left(
n\sum_{k=0}^{h-1}(\log n-k)
\right)\\
&=
\Theta(n(\log n)^2).
\end{aligned}
\]

Chi phí lá chỉ \(\Theta(n)\), nhỏ hơn tổng chi phí các mức trong. Vì vậy:

\[
\boxed{T(n)=\Theta(n(\log n)^2).}
\]

Ví dụ này cho thấy phải thay đúng kích thước của nút vào hàm \(g\). Không thể lấy \(g(n)\) ở gốc rồi nhân với số mức.

## 12. Cây không cân bằng và kích thước bài toán con khác nhau

Khi các nút con không có cùng kích thước, công thức \(a^k g(n/b^k)\) không còn áp dụng trực tiếp.

Ta vẫn dùng định nghĩa tổng quát:

\[
\boxed{
W_k=\sum_{v\in\mathcal{L}_k}g(m_v)
}
\]

với \(m_v\) là kích thước riêng của từng nút ở mức \(k\).

### Ví dụ: chia thành \(n/3\) và \(2n/3\)

Xét truy hồi:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

Ở một mức, các đoạn con tạo thành một phân hoạch của dữ liệu ban đầu. Tổng kích thước các đoạn còn hoạt động xấp xỉ \(n\), nên nếu chi phí tại mỗi nút tỷ lệ với kích thước đoạn, tổng chi phí mức là \(\Theta(n)\).

Vì cả hai tỷ lệ \(1/3\) và \(2/3\) đều là hằng số nhỏ hơn \(1\), đường sâu nhất và đường ngắn nhất đều có bậc \(\Theta(\log n)\). Do đó có \(\Theta(\log n)\) mức với tổng chi phí tuyến tính mỗi mức:

\[
T(n)=\Theta(n\log n).
\]

Điểm quan trọng là các nút ở cùng mức không có cùng kích thước. Ta cộng kích thước thực của chúng, thay vì giả định mỗi nút có kích thước \(n/2^k\).

### Ví dụ: phân hoạch lệch

Trong quicksort, một lần phân hoạch có thể tạo hai đoạn kích thước \(k\) và \(n-k-1\), với chi phí \(\Theta(n)\).

- Nếu \(k\) gần \(n/2\), cây tương đối cân bằng.
- Nếu \(k=0\) hoặc \(k=n-1\), một nhánh gần như giữ nguyên kích thước.

Cây lệch có thể có chiều cao \(\Theta(n)\), trong khi cây cân bằng có chiều cao \(\Theta(\log n)\). Tổng chi phí cần được tính theo kích thước từng nút ở mỗi mức.

## 13. Ví dụ: quicksort nhìn từ chi phí mức

Với quicksort, chi phí phân hoạch tại một nút kích thước \(m\) là \(\Theta(m)\). Ở mỗi mức, các đoạn đang được xử lý là những đoạn rời nhau của mảng; tổng kích thước của chúng không vượt quá \(n\).

Nếu phân hoạch cân bằng, số mức là \(\Theta(\log n)\). Tổng kích thước các đoạn ở mỗi mức vẫn xấp xỉ \(n\), nên:

\[
W_k=\Theta(n).
\]

Cộng qua các mức:

\[
T(n)=\Theta(n\log n).
\]

Nếu phân hoạch luôn lệch tối đa, ở mức \(k\) chỉ còn một đoạn lớn kích thước gần \(n-k\). Chi phí mức là:

\[
W_k=\Theta(n-k).
\]

Tổng:

\[
T(n)=
\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
=
\Theta(n^2).
\]

Như vậy, cùng một chi phí tại nút, hình dạng cây quyết định tổng chi phí toàn cây.

## 14. Ví dụ: Fibonacci và số nút tăng theo mức

Thuật toán Fibonacci đệ quy ngây thơ:

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Mỗi nút trong có chi phí ngoài đệ quy \(\Theta(1)\) và tạo hai lời gọi con với kích thước \(n-1\) và \(n-2\).

Cây không cân bằng hoàn toàn: hai nhánh có độ sâu khác nhau. Số nút ở các mức tăng theo một quy luật liên quan đến số Fibonacci. Tổng số nút của cây có bậc hàm mũ:

\[
N(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Vì chi phí mỗi nút là hằng số:

\[
T(n)=\Theta(N(n))
=\boxed{\Theta(\varphi^n)}.
\]

Ví dụ này cho thấy với chi phí nút hằng số, tổng thời gian có thể được xác định chủ yếu bằng tổng số nút. Nhưng nếu chi phí nút phụ thuộc kích thước, cần cộng chi phí chứ không chỉ đếm nút.

Khi dùng memoization, nhiều nút biểu diễn cùng một trạng thái được hợp nhất thành một lần tính. Khi đó, cấu trúc tính toán là đồ thị trạng thái có ghi nhớ, không còn là cây lời gọi đầy đủ của phiên bản ngây thơ. Số trạng thái khác nhau chỉ là \(n+1\), nên thời gian giảm xuống \(\Theta(n)\).

## 15. Phân biệt tổng công việc và thời gian song song

Trong mô hình tuần tự, các lời gọi con được thực hiện lần lượt, nên tổng thời gian là tổng chi phí toàn cây.

Trong mô hình song song lý tưởng, các lời gọi con có thể chạy đồng thời. Khi đó, cần phân biệt:

- **Work:** tổng số công việc phải thực hiện trên toàn bộ cây.
- **Span:** chi phí trên đường phụ thuộc dài nhất, còn gọi là đường găng.

Với một nút có các bài toán con chạy song song:

\[
W(n)=g_W(n)+\sum_jW(n_j),
\]

trong khi:

\[
S(n)=g_S(n)+\max_jS(n_j).
\]

Ví dụ, merge sort có work:

\[
W(n)=2W(n/2)+\Theta(n)
=\Theta(n\log n).
\]

Nếu hai nửa được sắp xếp song song nhưng bước trộn vẫn tuần tự, span có dạng:

\[
S(n)=S(n/2)+\Theta(n)
=\Theta(n).
\]

Thời gian thực tế trên \(p\) bộ xử lý còn phụ thuộc số bộ xử lý, chi phí tạo tác vụ, đồng bộ, truyền dữ liệu và cân bằng tải. Không được lấy số nút hoặc span riêng lẻ để đại diện cho toàn bộ thời gian trên hệ thống song song.

## 16. Cây đệ quy và bộ nhớ

Tổng chi phí toàn cây mô tả công việc, không phải lượng bộ nhớ phải giữ đồng thời.

Trong thực thi đệ quy tuần tự, khi một lời gọi con trả về, khung của nó thường được giải phóng trước khi lời gọi con tiếp theo bắt đầu. Do đó, bộ nhớ ngăn xếp thường phụ thuộc vào đường gọi sâu nhất:

\[
S_{\mathrm{stack}}
=
\sum_{v\in P_{\max}}s(v),
\]

trong đó \(P_{\max}\) là đường gọi sâu nhất và \(s(v)\) là kích thước khung của nút \(v\).

Ví dụ, merge sort có tổng số nút \(\Theta(n)\) trong cây nhưng độ sâu \(\Theta(\log n)\). Nếu mỗi khung có kích thước hằng số, stack là \(\Theta(\log n)\), không phải \(\Theta(n)\). Mảng phụ để trộn là một khoản bộ nhớ khác, thường \(\Theta(n)\).

Nếu các nhánh chạy song song, nhiều lời gọi có thể cùng hoạt động và cần lưu trạng thái đồng thời. Khi đó, bộ nhớ tác vụ có thể gần với một phần lớn của cây, tùy lịch thực thi và cách runtime quản lý tác vụ.

## 17. Chi phí I/O và mô hình tính toán

Trong mô hình RAM cơ bản, ta thường xem một thao tác trên một từ máy có chi phí hằng số. Nhưng với dữ liệu lớn, việc đọc và ghi bộ nhớ ngoài có thể chi phối thời gian.

Khi lập cây đệ quy, chi phí nút có thể được tách thành:

\[
g(m)=g_{\mathrm{CPU}}(m)+g_{\mathrm{I/O}}(m).
\]

Ví dụ, một nút chia dữ liệu có thể thực hiện \(\Theta(m)\) phép so sánh nhưng chỉ cần đọc mỗi khối một lần; nếu dữ liệu không nằm trong bộ nhớ chính, số lần truyền khối có thể là đại lượng quan trọng hơn số phép toán.

Trong mô hình I/O, ta có thể gán cho mỗi nút chi phí số lần đọc/ghi khối. Tổng I/O toàn thuật toán vẫn được tính bằng cách cộng chi phí I/O của tất cả nút:

\[
Q(n)=\sum_{v\in\mathcal{T}(n)}q(v).
\]

Không nên trộn số phép toán CPU và số lần I/O thành một con số duy nhất nếu chưa nêu mô hình hoặc trọng số chi phí. Cần báo cáo riêng khi hai loại tài nguyên có ý nghĩa khác nhau.

## 18. Quy trình giải một truy hồi bằng cây đệ quy

Khi dùng cây đệ quy để giải một hệ thức truy hồi, hãy thực hiện:

1. **Viết truy hồi và trường hợp cơ sở.** Xác định số lời gọi con, kích thước và chi phí ngoài đệ quy.
2. **Vẽ vài mức đầu.** Kiểm tra số nút và kích thước mỗi nút.
3. **Tìm quy luật mức \(k\).** Với cây đều, thường có \(a^k\) nút kích thước \(n/b^k\).
4. **Tính chi phí một nút.** Thay kích thước nút vào hàm \(g\).
5. **Tính chi phí mức.** Cộng chi phí của tất cả nút cùng mức.
6. **Tìm chiều cao.** Giải điều kiện kích thước bài toán con chạm trường hợp cơ sở.
7. **Tính chi phí lá.** Đếm số lá và nhân với chi phí mỗi lá.
8. **Cộng tất cả mức.** Nhận diện tổng hình học, tổng số học hoặc tổng khác.
9. **Xác định phần chi phối.** So sánh chi phí gốc, mức giữa và lá.
10. **Kiểm tra giả thiết.** Xem cây có đều không, nhánh có chạy tuần tự không, chi phí có phụ thuộc dữ liệu không.

### Mẫu trình bày

~~~text
T(n) = a T(n/b) + g(n)

Ở mức k:
- Số nút: a^k
- Kích thước mỗi nút: n/b^k
- Chi phí một nút: g(n/b^k)
- Tổng chi phí mức: W_k = a^k g(n/b^k)

Chiều cao:
    n/b^h <= n0
    h = Theta(log n)

Chi phí lá:
    Theta(a^h)

Toàn cây:
    T(n) = sum(W_k) + chi phí lá

Rút gọn tổng và nêu rõ mức chi phối.
~~~

## 19. Những lỗi thường gặp

**Đếm nút mà quên chi phí nút.** Hai cây có cùng số nút có thể có tổng thời gian khác nhau nếu một cây có chi phí nút tăng theo kích thước bài toán.

**Lấy chi phí gốc nhân với số mức.** Chỉ đúng khi tổng chi phí mỗi mức cùng bậc với chi phí gốc. Với chi phí nút \(m^2\), chi phí giảm nhanh qua các mức trong cây chia đôi.

**Nhầm số nút với số lá.** Số lá chỉ là số lời gọi cơ sở; cây còn có các nút trong đóng góp công việc.

**Bỏ qua chi phí lá.** Nếu số lá rất lớn, tổng chi phí cơ sở có thể chi phối thời gian.

**Giả định mọi mức có cùng số nút và kích thước.** Điều này chỉ đúng với cây cân bằng theo tỷ lệ cố định. Với kích thước con không đều, phải cộng chi phí thực tế của từng nút.

**Cộng chi phí của các nhánh loại trừ lẫn nhau.** Nếu một lần chạy chỉ chọn một nhánh, cây thực thi của lần chạy đó chỉ chứa nhánh được chọn. Khi phân tích xấu nhất, phải xét nhánh có chi phí lớn nhất có thể xảy ra.

**Dùng phép lấy cực đại trong truy hồi tuần tự.** Với các lời gọi chạy tuần tự, thời gian của chúng được cộng. Phép lấy cực đại mô tả đường găng trong mô hình song song.

**Đồng nhất cây đệ quy với bộ nhớ ngăn xếp.** Cây biểu diễn mọi lời gọi theo thời gian; stack tuần tự chỉ giữ đường gọi đang hoạt động. Bộ nhớ phụ như mảng trộn cần được tính riêng.

**Bỏ qua sao chép và I/O.** Chia mảng bằng tham chiếu có thể rẻ, nhưng sao chép dữ liệu hoặc đọc/ghi khối có thể làm chi phí nút tăng đáng kể.

**Áp dụng tổng hình học sai chiều.** Khi tỷ lệ lớn hơn \(1\), các số hạng cuối chi phối; khi nhỏ hơn \(1\), các số hạng đầu chi phối. Hãy xác định tỷ lệ trước khi kết luận.

## 20. Bài tập tự kiểm tra

### Bài 1 — Tính chi phí theo mức

Cho:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Hãy xác định số nút, kích thước mỗi nút và tổng chi phí ở mức \(k\).

**Đáp án:** Có \(2^k\) nút, mỗi nút kích thước \(n/2^k\). Chi phí mỗi nút là \(\Theta(n/2^k)\), nên tổng chi phí mức là \(\Theta(n)\).

### Bài 2 — Gốc chi phối

Giải bằng cây đệ quy:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

**Đáp án:** Chi phí mức \(k\) là \(\Theta(n^2/2^k)\). Tổng hình học giảm dần, nên \(T(n)=\Theta(n^2)\).

### Bài 3 — Lá chi phối

Giải:

\[
T(n)=4T(n/2)+\Theta(n).
\]

**Đáp án:** Chi phí mức \(k\) là \(\Theta(n2^k)\), tăng theo cấp số nhân. Mức cuối và lá có tổng chi phí \(\Theta(n^2)\), nên \(T(n)=\Theta(n^2)\).

### Bài 4 — Số nút và thời gian

Cho:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Cây có bao nhiêu lá và tổng thời gian là bao nhiêu?

**Đáp án:** Có \(\Theta(n)\) lá và tổng số nút \(\Theta(n)\). Mỗi nút có chi phí hằng số nên thời gian là \(\Theta(n)\).

### Bài 5 — Chi phí \(n\log n\) tại nút

Giải:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

**Gợi ý:** Chi phí mức \(k\) là \(\Theta(n(\log n-k))\). Cộng các mức.

**Đáp án:** \(T(n)=\Theta(n(\log n)^2)\).

### Bài 6 — Chia không đều

Cho:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

Giải thích vì sao tổng chi phí ở mỗi mức là \(\Theta(n)\) khi các bài toán con là hai phần của cùng dữ liệu, và vì sao chiều cao là \(\Theta(\log n)\).

**Đáp án:** Tổng kích thước các đoạn ở một mức xấp xỉ \(n\), nên tổng chi phí tuyến tính. Mỗi nhánh giảm theo một tỷ lệ cố định nhỏ hơn \(1\), nên số mức là \(\Theta(\log n)\). Tổng thời gian là \(\Theta(n\log n)\).

### Bài 7 — Merge sort và bộ nhớ

Merge sort có cây đệ quy với \(\Theta(n)\) nút, chiều cao \(\Theta(\log n)\) và chi phí trộn tuyến tính theo kích thước nút. Hãy xác định thời gian và bộ nhớ ngăn xếp nếu mỗi khung có kích thước hằng số.

**Đáp án:** Thời gian \(\Theta(n\log n)\), bộ nhớ ngăn xếp \(\Theta(\log n)\). Mảng phụ trộn thường cần thêm \(\Theta(n)\).

### Bài 8 — Fibonacci

Vì sao tổng thời gian Fibonacci đệ quy ngây thơ có thể được tính bằng số nút của cây nhân chi phí hằng số tại mỗi nút, nhưng cách đó không còn đúng nguyên trạng khi có memoization?

**Đáp án:** Phiên bản ngây thơ tính lại các trạng thái chồng lặp, nên cây chứa số nút hàm mũ. Memoization chỉ tính mỗi trạng thái một lần, biến cấu trúc thành đồ thị trạng thái có ghi nhớ với \(\Theta(n)\) trạng thái.

### Bài 9 — Tuần tự và song song

Với hai lời gọi con có thời gian \(T_1,T_2\), thời gian tuần tự và đường găng song song lý tưởng khác nhau thế nào?

**Đáp án:** Tuần tự cộng \(T_1+T_2\); nếu chạy đồng thời lý tưởng, thời gian phần con là \(\max(T_1,T_2)\), chưa kể chi phí điều phối và đồng bộ.

### Bài 10 — Tự lập bảng mức

Cho:

\[
T(n)=3T(n/2)+\Theta(n^2).
\]

Hãy viết công thức \(W_k\), xác định tỷ lệ giữa hai mức liên tiếp và kết luận tổng thời gian.

**Đáp án:**

\[
W_k
=
3^k\Theta((n/2^k)^2)
=
\Theta(n^2(3/4)^k).
\]

Tỷ lệ \(3/4<1\), nên chi phí giảm theo cấp số nhân và gốc chi phối. Do đó \(T(n)=\Theta(n^2)\).

## 21. Tiêu chí hoàn thành bài học

Bạn đã nắm được phương pháp cây đệ quy khi có thể:

- Gán chi phí ngoài đệ quy cho từng nút.
- Tính tổng chi phí của các nút cùng mức.
- Xác định chiều cao, số lá và tổng số nút.
- Viết \(W_k=a^k g(n/b^k)\) cho cây chia đều.
- Cộng chi phí mức và chi phí lá để có tổng thời gian.
- Nhận biết tổng giảm dần, không đổi hoặc tăng dần.
- Giải thích khi nào gốc, các mức giữa hoặc lá chi phối.
- Phân tích cây không cân bằng bằng tổng chi phí thực tế của các nút.
- Áp dụng phương pháp vào binary search, merge sort, quicksort và Fibonacci.
- Phân biệt tổng công việc với đường găng trong mô hình song song.
- Phân biệt thời gian toàn cây với bộ nhớ ngăn xếp và bộ nhớ phụ.
- Đưa chi phí sao chép và I/O vào mô hình khi chúng có ảnh hưởng.

Phương pháp cây đệ quy biến một hệ thức truy hồi thành tổng các khoản công việc có thể quan sát và kiểm tra. Chi phí tại nút mô tả một lời gọi; chi phí tại mức cộng các lời gọi cùng độ sâu; chi phí toàn cây cộng tất cả mức và các lá. Khi xác định đúng kích thước bài toán ở từng nút và không bỏ sót chi phí ngoài đệ quy, ta có thể giải thích rõ phần nào chi phối thời gian chạy và vì sao kết quả tiệm cận có dạng đó.
