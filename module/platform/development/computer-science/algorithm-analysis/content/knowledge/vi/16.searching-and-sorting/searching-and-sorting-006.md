# Sắp xếp nổi bọt với hoặc không có điều kiện dừng sớm

Sắp xếp nổi bọt (*bubble sort*) là thuật toán sắp xếp dựa trên việc so sánh các phần tử kề nhau và đổi chỗ nếu chúng sai thứ tự. Sau mỗi lượt quét từ trái sang phải, phần tử lớn nhất trong đoạn chưa được cố định sẽ nổi về cuối đoạn đó. Cách cài đặt cơ bản luôn thực hiện đủ các lượt quét đã định trước; cách có **điều kiện dừng sớm** theo dõi xem lượt hiện tại có phép đổi chỗ nào hay không và kết thúc ngay khi một lượt không cần đổi chỗ.

Hai cách cài đặt có cùng kết quả sắp xếp và cùng cận thời gian xấu nhất \(\Theta(n^2)\), nhưng khác nhau rõ rệt ở đầu vào đã được sắp xếp hoặc gần sắp xếp. Muốn phân tích chính xác, cần đếm riêng số phép so sánh và số lần hoán đổi, đồng thời xác định điều kiện nào khiến thuật toán dừng.

## 1. Nguyên tắc hoạt động

Giả sử cần sắp xếp mảng \(A\) gồm \(n\) phần tử theo thứ tự tăng dần. Ở mỗi vị trí \(j\), thuật toán so sánh hai phần tử kề nhau:

\[
A[j]\quad\text{và}\quad A[j+1].
\]

Nếu \(A[j]>A[j+1]\), hai phần tử được đổi chỗ. Sau khi quét qua đoạn chưa cố định, phần tử lớn nhất của đoạn đó đã đến vị trí cuối đoạn.

Ví dụ với mảng:

\[
[5,\ 1,\ 4,\ 2,\ 8]
\]

Lượt quét đầu tiên thực hiện:

1. So sánh 5 và 1, đổi chỗ: \([1,5,4,2,8]\).
2. So sánh 5 và 4, đổi chỗ: \([1,4,5,2,8]\).
3. So sánh 5 và 2, đổi chỗ: \([1,4,2,5,8]\).
4. So sánh 5 và 8, giữ nguyên.

Sau lượt này, phần tử 8 lớn nhất đã nằm ở cuối mảng. Các lượt sau chỉ cần xử lý phần đứng trước 8.

## 2. Cài đặt cơ bản không dừng sớm

Một cách cài đặt phổ biến:

~~~python
def bubble_sort_basic(a):
    n = len(a)
    for i in range(n - 1):
        for j in range(n - 1 - i):
            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]
    return a
~~~

Vòng ngoài chạy \(n-1\) lượt. Sau lượt thứ \(i\), \(i\) phần tử lớn nhất đã nằm đúng ở cuối mảng, nên vòng trong giảm dần số phép so sánh.

Ở lượt \(i\), chỉ số \(j\) chạy từ 0 đến \(n-2-i\), do đó có:

\[
n-1-i
\]

phép so sánh. Tổng số phép so sánh là:

\[
\begin{aligned}
C_{\mathrm{basic}}(n)
&=\sum_{i=0}^{n-2}(n-1-i)\\
&=(n-1)+(n-2)+\cdots+1\\
&=\frac{n(n-1)}2.
\end{aligned}
\]

Số phép so sánh này không phụ thuộc thứ tự ban đầu của dữ liệu. Ngay cả khi mảng đã được sắp xếp, thuật toán vẫn thực hiện đủ các lượt và vẫn so sánh \(\frac{n(n-1)}2\) cặp phần tử.

Vì vậy, với \(n\ge2\):

\[
C_{\mathrm{basic}}(n)\in\Theta(n^2).
\]

Số lần hoán đổi phụ thuộc dữ liệu. Mảng đã tăng dần không cần hoán đổi lần nào, nhưng thời gian vẫn là \(\Theta(n^2)\) do số phép so sánh.

## 3. Cài đặt có điều kiện dừng sớm

Có thể thêm một biến cờ **swapped** để ghi nhận liệu lượt hiện tại có đổi chỗ hay không:

~~~python
def bubble_sort_early(a):
    n = len(a)

    for i in range(n - 1):
        swapped = False

        for j in range(n - 1 - i):
            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]
                swapped = True

        if not swapped:
            break

    return a
~~~

Sau một lượt quét, nếu **swapped** vẫn là **False**, không có cặp kề nhau nào sai thứ tự. Khi đó mảng đã được sắp xếp tăng dần và thuật toán có thể kết thúc.

Điều kiện dừng sớm chỉ bỏ các lượt quét còn lại sau khi đã xác nhận mảng được sắp xếp. Nó không làm thay đổi quy tắc so sánh hoặc đổi chỗ, nên kết quả cuối cùng giống phiên bản cơ bản.

## 4. Vì sao có thể dừng khi một lượt không đổi chỗ?

Nếu một lượt quét từ trái sang phải không thực hiện hoán đổi, điều đó có nghĩa là tại mọi vị trí \(j\):

\[
A[j]\le A[j+1].
\]

Các quan hệ này nối tiếp nhau:

\[
A[0]\le A[1]\le\cdots\le A[n-1].
\]

Vì vậy, toàn bộ mảng đã không giảm và thỏa yêu cầu sắp xếp tăng dần. Không cần thực hiện thêm lượt nào.

Ngược lại, nếu mảng chưa được sắp xếp, luôn tồn tại ít nhất một cặp kề nhau \(A[j]>A[j+1]\). Nếu không có cặp như vậy thì các phần tử đã không giảm theo thứ tự chỉ số. Do đó, một lượt quét không đổi chỗ là điều kiện đủ để kết luận mảng đã sắp xếp.

## 5. Đếm phép so sánh khi có dừng sớm

Ở lượt \(i\), số phép so sánh vẫn là \(n-1-i\). Nếu thuật toán thực hiện \(p\) lượt, tổng số phép so sánh là:

\[
\boxed{
C_{\mathrm{early}}(n,p)
=\sum_{i=0}^{p-1}(n-1-i)
=p(n-1)-\frac{p(p-1)}2.
}
\]

Ở đây \(1\le p\le n-1\) với \(n\ge2\). Nếu mảng đã được sắp xếp ngay từ đầu, thuật toán thực hiện một lượt không có hoán đổi:

\[
p=1,\qquad C_{\mathrm{early}}(n,1)=n-1.
\]

Do đó, trường hợp tốt nhất có:

\[
\boxed{T_{\mathrm{best}}(n)\in\Theta(n).}
\]

Nếu mảng cần đủ \(n-1\) lượt để sắp xếp, số phép so sánh là:

\[
C_{\mathrm{early}}(n,n-1)=\frac{n(n-1)}2.
\]

Đây là cận xấu nhất:

\[
\boxed{T_{\mathrm{worst}}(n)\in\Theta(n^2).}
\]

Điều kiện dừng sớm cải thiện trường hợp tốt nhất, nhưng không loại bỏ trường hợp xấu nhất bậc hai.

## 6. Ví dụ so sánh hai phiên bản

Xét mảng đã sắp xếp:

\[
[1,\ 2,\ 3,\ 4,\ 5].
\]

Phiên bản cơ bản vẫn thực hiện:

\[
4+3+2+1=10
\]

phép so sánh. Phiên bản dừng sớm thực hiện lượt đầu gồm 4 phép so sánh, không có hoán đổi, rồi dừng.

Xét mảng đảo ngược:

\[
[5,\ 4,\ 3,\ 2,\ 1].
\]

Mỗi lượt đều có hoán đổi cho đến khi hoàn thành \(n-1\) lượt. Với \(n=5\), số phép so sánh là:

\[
4+3+2+1=10.
\]

Phiên bản dừng sớm không có cơ hội dừng trước khi hoàn tất các lượt cần thiết, nên số phép so sánh giống phiên bản cơ bản.

| Đầu vào | Phiên bản cơ bản | Phiên bản dừng sớm |
|---|---:|---:|
| Đã tăng dần | \(\frac{n(n-1)}2\) | \(n-1\) |
| Đảo ngược | \(\frac{n(n-1)}2\) | \(\frac{n(n-1)}2\) |
| Bất kỳ thứ tự nào | \(\frac{n(n-1)}2\) | Phụ thuộc số lượt trước khi dừng |

## 7. Phân tích trường hợp trung bình

Nếu đầu vào là một hoán vị ngẫu nhiên của \(n\) phần tử phân biệt và mọi hoán vị có xác suất như nhau, phiên bản dừng sớm vẫn có thời gian trung bình \(\Theta(n^2)\).

Ta có thể thấy cận dưới bằng cách xét vị trí ban đầu của phần tử nhỏ nhất. Gọi \(R\) là số vị trí mà phần tử nhỏ nhất phải dịch sang trái để về đầu mảng. Vì hoán vị ngẫu nhiên, vị trí ban đầu của phần tử nhỏ nhất phân bố đều trên \(0,1,\ldots,n-1\), nên \(R\) cũng phân bố đều trên tập đó.

Trong một lượt quét từ trái sang phải, phần tử nhỏ nhất có thể dịch sang trái nhiều nhất một vị trí. Vì vậy thuật toán phải thực hiện ít nhất \(R\) lượt trước khi phần tử này về đầu mảng. Số phép so sánh trong \(R\) lượt đầu ít nhất là:

\[
\begin{aligned}
C_R
&=(n-1)+(n-2)+\cdots+(n-R)\\
&=R(n-1)-\frac{R(R-1)}2.
\end{aligned}
\]

Lấy kỳ vọng theo \(R\), với:

\[
\mathbb{E}[R]=\frac{n-1}{2},
\qquad
\mathbb{E}[R(R-1)]=\frac{(n-1)(n-2)}3,
\]

ta được:

\[
\begin{aligned}
\mathbb{E}[C_R]
&=(n-1)\frac{n-1}{2}
-\frac12\frac{(n-1)(n-2)}3\\
&=\frac{(n-1)(2n-1)}6\\
&\in\Theta(n^2).
\end{aligned}
\]

Đây là cận dưới cho số phép so sánh kỳ vọng. Mặt khác, tổng số phép so sánh không bao giờ vượt quá \(\frac{n(n-1)}2\), nên cận trên là \(O(n^2)\). Ghép hai phía:

\[
\boxed{\mathbb{E}[T(n)]\in\Theta(n^2)}
\]

với mô hình hoán vị ngẫu nhiên đã nêu. Như vậy, dừng sớm cải thiện trường hợp tốt nhất nhưng không làm thay đổi bậc thời gian trung bình trên hoán vị ngẫu nhiên.

## 8. Số lần hoán đổi và số nghịch thế

Một **nghịch thế** (*inversion*) của mảng \(A\) là một cặp chỉ số:

\[
(i,j)\quad\text{với }i<j\text{ và }A[i]>A[j].
\]

Ký hiệu số nghịch thế:

\[
\operatorname{Inv}(A)
=|\{(i,j):i<j,\ A[i]>A[j]\}|.
\]

Bubble sort chỉ đổi chỗ hai phần tử kề nhau khi chúng tạo thành một nghịch thế. Mỗi lần đổi chỗ như vậy làm số nghịch thế giảm đúng 1. Khi mảng được sắp xếp, số nghịch thế bằng 0. Vì vậy, tổng số lần hoán đổi chính xác bằng số nghịch thế ban đầu:

\[
\boxed{S(A)=\operatorname{Inv}(A).}
\]

Hệ quả:

- Mảng đã tăng dần: \(S(A)=0\).
- Mảng đảo ngược gồm các phần tử phân biệt: \(S(A)=n(n-1)/2\).
- Hoán vị ngẫu nhiên đều: mỗi cặp phần tử có xác suất \(1/2\) tạo nghịch thế, nên:

\[
\mathbb{E}[S(A)]
=\binom n2\frac12
=\frac{n(n-1)}4
=\Theta(n^2).
\]

Số lần hoán đổi là như nhau giữa phiên bản cơ bản và phiên bản dừng sớm, vì cờ dừng chỉ loại bỏ các lượt không còn cần thiết sau khi mảng đã có thứ tự.

## 9. Độ phức tạp thời gian và bộ nhớ

Giả sử phép so sánh và hoán đổi hai phần tử có chi phí hằng số:

| Phiên bản | Tốt nhất | Trung bình trên hoán vị đều | Xấu nhất |
|---|---:|---:|---:|
| Không dừng sớm | \(\Theta(n^2)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Có dừng sớm | \(\Theta(n)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) |

Hai phiên bản đều sắp xếp tại chỗ (*in-place*), chỉ cần một số biến phụ như chỉ số vòng lặp và cờ **swapped**. Vì vậy:

\[
S_{\mathrm{aux}}(n)\in\Theta(1).
\]

Đây là bộ nhớ phụ ngoài mảng đầu vào. Nếu tính cả vùng lưu mảng, không gian chứa dữ liệu là \(\Theta(n)\).

## 10. Tính ổn định của Bubble Sort

Một thuật toán sắp xếp ổn định (*stable sort*) giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau.

Trong cài đặt ở trên, chỉ hoán đổi khi:

~~~python
if a[j] > a[j + 1]:
~~~

Hai phần tử bằng nhau không bị đổi chỗ trực tiếp. Vì chỉ hoán đổi các phần tử kề nhau đang sai thứ tự nghiêm ngặt, thứ tự tương đối của các phần tử bằng nhau được bảo toàn. Do đó, cả phiên bản cơ bản và phiên bản dừng sớm đều ổn định.

Nếu thay điều kiện bằng lớn hơn hoặc bằng, các phần tử bằng nhau có thể bị đổi chỗ và tính ổn định không còn được bảo đảm.

## 11. Khi nào điều kiện dừng sớm hữu ích?

Điều kiện dừng sớm có ích khi dữ liệu thường đã được sắp xếp hoặc gần sắp xếp. Nếu mảng đã tăng dần, chỉ cần một lượt kiểm tra để xác nhận trạng thái. Nếu mảng gần tăng dần, thuật toán có thể kết thúc sau ít lượt hơn so với cận tối đa.

Tuy nhiên, số lượt giảm không đồng nghĩa mọi đầu vào gần sắp xếp đều có thời gian tuyến tính. Một phần tử nhỏ nằm xa bên phải có thể chỉ dịch trái một vị trí trong mỗi lượt; do đó, một đầu vào có ít nghịch thế vẫn có thể cần nhiều lượt quét. Số nghịch thế kiểm soát số lần hoán đổi, còn độ dịch trái xa nhất của phần tử nhỏ có thể kiểm soát số lượt cần thiết.

Bubble sort thường không phải lựa chọn tốt cho mảng lớn vì trường hợp trung bình và xấu nhất vẫn là \(\Theta(n^2)\). Dừng sớm làm thuật toán hợp lý hơn với dữ liệu nhỏ hoặc gần được sắp xếp, nhưng không biến nó thành thuật toán có thời gian trung bình tuyến tính.

## 12. Quy trình phân tích

Khi phân tích một cài đặt bubble sort, hãy thực hiện theo các bước:

1. Xác định vòng ngoài có luôn chạy đủ \(n-1\) lượt hay có thể kết thúc sớm.
2. Đếm số phép so sánh ở lượt \(i\), thường là \(n-1-i\).
3. Cộng số phép so sánh của các lượt thực sự được thực hiện.
4. Xác định điều kiện đặt cờ và điều kiện thoát vòng lặp.
5. Phân tích riêng tốt nhất, xấu nhất và trung bình theo mô hình đầu vào đã nêu.
6. Đếm số lần hoán đổi qua số nghịch thế nếu cần đánh giá chi phí di chuyển dữ liệu.
7. Tính bộ nhớ phụ và kiểm tra tính ổn định của điều kiện hoán đổi.

## 13. Những lỗi thường gặp

- **Cho rằng dừng sớm làm mọi trường hợp thành \(O(n)\):** chỉ trường hợp tốt nhất đạt \(\Theta(n)\); trung bình và xấu nhất vẫn là \(\Theta(n^2)\).
- **Chỉ đếm số lần hoán đổi:** mảng đã sắp xếp có thể không hoán đổi nhưng phiên bản không dừng sớm vẫn thực hiện nhiều phép so sánh.
- **Quên lượt xác nhận cuối:** phiên bản dừng sớm cần thực hiện một lượt không đổi chỗ để biết có thể kết thúc.
- **Nhầm số lượt với số phép so sánh:** số phép so sánh mỗi lượt giảm dần theo độ dài đoạn chưa cố định.
- **Cho rằng ít nghịch thế luôn có ít lượt:** một phần tử nhỏ ở xa đầu mảng có thể cần nhiều lượt để dịch sang trái.
- **Dùng điều kiện lớn hơn hoặc bằng mà vẫn khẳng định ổn định:** đổi chỗ phần tử bằng nhau có thể làm thay đổi thứ tự tương đối.
- **Bỏ qua mô hình trung bình:** kết luận trung bình \(\Theta(n^2)\) ở đây dựa trên giả thiết hoán vị ngẫu nhiên đều.

Bubble sort cơ bản luôn thực hiện đủ các lượt nên có \(\Theta(n^2)\) phép so sánh trên mọi đầu vào. Phiên bản có điều kiện dừng sớm phát hiện một lượt không hoán đổi để kết thúc, nhờ đó đạt \(\Theta(n)\) ở trường hợp tốt nhất. Cả hai vẫn có thời gian trung bình và xấu nhất bậc hai, bộ nhớ phụ hằng số và tính ổn định khi chỉ đổi chỗ các cặp có thứ tự sai nghiêm ngặt.
