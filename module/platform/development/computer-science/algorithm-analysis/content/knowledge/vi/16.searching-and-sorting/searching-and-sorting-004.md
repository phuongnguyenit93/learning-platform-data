# Sắp xếp chèn và số nghịch thế của đầu vào

*Chương: Tìm kiếm và sắp xếp*

Sắp xếp chèn (insertion sort) xây dựng một tiền tố đã có thứ tự bằng cách lấy từng phần tử tiếp theo và chèn nó vào đúng vị trí trong tiền tố đó. Điểm đáng chú ý của thuật toán là chi phí không chỉ phụ thuộc số phần tử \(n\), mà còn phụ thuộc mức độ lộn xộn của đầu vào.

Độ lộn xộn này có thể đo bằng **số nghịch thế** (inversion count). Một nghịch thế là một cặp vị trí \(i<j\) nhưng phần tử đứng trước lại lớn hơn phần tử đứng sau. Với cách cài đặt sắp xếp chèn chuẩn dùng điều kiện so sánh nghiêm ngặt, tổng số lần dịch chuyển phần tử sang phải đúng bằng số nghịch thế ban đầu.

Nếu ký hiệu số nghịch thế là \(I\), thời gian chạy của sắp xếp chèn trên mảng là:

\[
\boxed{T(n)=\Theta(n+I).}
\]

Kết quả này giải thích vì sao sắp xếp chèn chạy tuyến tính trên đầu vào đã có thứ tự hoặc gần có thứ tự, nhưng có thời gian bậc hai trên đầu vào đảo ngược hoặc một hoán vị ngẫu nhiên điển hình.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## 1. Sắp xếp chèn hoạt động như thế nào?

Giả sử cần sắp xếp mảng \(A[0\ldots n-1]\) theo thứ tự tăng dần. Sắp xếp chèn xem phần đầu mảng là một đoạn đã sắp xếp. Ở lượt \(i\), thuật toán lấy phần tử \(A[i]\), lưu tạm nó thành **key**, rồi dịch các phần tử lớn hơn **key** sang phải để tạo chỗ trống.

Mã giả:

~~~text
insertion_sort(A):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

Sau lượt \(i\), đoạn \(A[0\ldots i]\) đã được sắp xếp. Khi vòng lặp kết thúc, toàn bộ mảng có thứ tự.

Ví dụ với:

\[
A=[5,2,4,6,1,3],
\]

thuật toán lần lượt chèn 2 vào trước 5, chèn 4 giữa 2 và 5, giữ nguyên 6, rồi chèn 1 và 3 vào các vị trí thích hợp.

## 2. Bất biến vòng lặp và tính đúng đắn

Bất biến quan trọng của sắp xếp chèn là:

**Trước khi bắt đầu lượt \(i\), đoạn \(A[0\ldots i-1]\) đã được sắp xếp tăng dần và chứa đúng các phần tử ban đầu ở những vị trí từ 0 đến \(i-1\).**

Ta chứng minh theo ba bước.

### 2.1. Khởi tạo

Trước lượt đầu tiên, \(i=1\). Đoạn \(A[0\ldots0]\) chỉ có một phần tử, nên hiển nhiên đã được sắp xếp. Bất biến đúng.

### 2.2. Duy trì

Giả sử đoạn \(A[0\ldots i-1]\) đã được sắp xếp. Thuật toán lưu \(A[i]\) vào **key**, sau đó dịch sang phải mọi phần tử trong tiền tố có giá trị lớn hơn **key**.

Vì tiền tố đang có thứ tự:

- Các phần tử lớn hơn **key** nằm liên tiếp ở cuối tiền tố.
- Khi dịch chúng sang phải, thứ tự tương đối giữa chúng được giữ nguyên.
- Vị trí \(j+1\) sau vòng while là vị trí đầu tiên sau mọi phần tử không lớn hơn **key**.

Đặt **key** vào \(A[j+1]\) sẽ tạo ra một đoạn \(A[0\ldots i]\) có thứ tự. Mỗi phần tử cũ vẫn được giữ đúng một lần, nên mảng vẫn chứa đúng các phần tử ban đầu.

Do đó bất biến được duy trì cho lượt tiếp theo.

### 2.3. Kết thúc

Vòng for kết thúc sau khi xử lý \(i=n-1\). Theo bất biến, đoạn \(A[0\ldots n-1]\) đã được sắp xếp. Thuật toán đúng.

Vòng while cũng luôn kết thúc vì mỗi lần lặp làm \(j\) giảm một đơn vị; cuối cùng \(j<0\) hoặc gặp phần tử không lớn hơn **key**.

## 3. Định nghĩa số nghịch thế

Với mảng \(A\) có \(n\) phần tử, một cặp chỉ số \((i,j)\) là nghịch thế nếu:

\[
0\le i<j<n
\quad\text{và}\quad
A[i]>A[j].
\]

Số nghịch thế của mảng là:

\[
\boxed{
I(A)=
\left|\{(i,j):i<j,\ A[i]>A[j]\}\right|.
}
\]

Nghịch thế đo số cặp phần tử đang đứng sai thứ tự tương đối so với thứ tự tăng dần.

### 3.1. Ví dụ

Xét:

\[
A=[3,1,2,5,4].
\]

Các nghịch thế là:

- \(3>1\), cặp vị trí \((0,1)\).
- \(3>2\), cặp vị trí \((0,2)\).
- \(5>4\), cặp vị trí \((3,4)\).

Không có cặp nào khác thỏa điều kiện. Vì vậy:

\[
I(A)=3.
\]

### 3.2. Cận lớn nhất và nhỏ nhất

Số nghịch thế nhỏ nhất là 0, đạt được khi mảng đã không giảm:

\[
I_{\min}=0.
\]

Với các phần tử phân biệt, số nghịch thế lớn nhất đạt được khi mảng giảm nghiêm ngặt:

\[
I_{\max}=\binom n2=\frac{n(n-1)}2.
\]

Mỗi cặp vị trí khi đó đều là nghịch thế.

Nếu có phần tử trùng nhau và dùng định nghĩa nghiêm ngặt \(A[i]>A[j]\), hai phần tử bằng nhau không tạo thành nghịch thế. Do đó số nghịch thế không vượt \(\binom n2\), và cận này đạt được khi các giá trị giảm nghiêm ngặt.

## 4. Vì sao mỗi lần dịch chuyển tương ứng với một nghịch thế?

Ở lượt xử lý phần tử ban đầu \(A[i]\), thuật toán lấy phần tử đó làm **key**. Tiền tố trước nó đã được sắp xếp.

Vòng while dịch sang phải mọi phần tử đứng trước **key** nhưng lớn hơn **key**. Mỗi phần tử được dịch qua **key** tạo thành một cặp:

\[
(j,i)\quad\text{với}\quad j<i,\ A[j]>A[i].
\]

Đó chính là một nghịch thế của đầu vào ban đầu.

Vì tiền tố được sắp xếp, mọi phần tử lớn hơn **key** nằm liên tiếp ở cuối tiền tố. Mỗi phần tử như vậy bị dịch đúng một lần trong lượt này. Các phần tử không lớn hơn **key** không bị dịch qua nó.

Khi xử lý tất cả \(i=1,\ldots,n-1\), mỗi nghịch thế được tính đúng một lần, tại lượt xử lý phần tử ở vị trí phải hơn của cặp đó.

Vì thế:

\[
\boxed{\text{Tổng số lần dịch chuyển}=I(A).}
\]

Đây là đẳng thức chính của bài học.

## 5. Theo dõi một ví dụ từ đầu đến cuối

Xét mảng:

\[
A=[3,1,2,5,4].
\]

| Lượt \(i\) | Key | Phần tử bị dịch | Mảng sau lượt | Số lần dịch ở lượt |
|---:|---:|---|---|---:|
| 1 | 1 | 3 | [1, 3, 2, 5, 4] | 1 |
| 2 | 2 | 3 | [1, 2, 3, 5, 4] | 1 |
| 3 | 5 | Không có | [1, 2, 3, 5, 4] | 0 |
| 4 | 4 | 5 | [1, 2, 3, 4, 5] | 1 |

Tổng số lần dịch chuyển:

\[
1+1+0+1=3.
\]

Số nghịch thế ban đầu cũng bằng 3. Kết quả khớp với đẳng thức vừa chứng minh.

Lưu ý: trong bảng, một lần dịch chuyển là phép gán phần tử ở ô trước sang ô kế tiếp. Phép đặt **key** vào vị trí trống được tính riêng, không phải là một lần dịch một phần tử cũ.

## 6. Độ phức tạp theo số nghịch thế

Ở lượt \(i\), gọi \(c_i\) là số phần tử trong tiền tố đang lớn hơn **key**. Thuật toán dịch đúng \(c_i\) phần tử.

Theo định nghĩa nghịch thế:

\[
I(A)=\sum_{i=1}^{n-1}c_i.
\]

Mỗi lượt còn có một lượng công việc hằng số: đọc **key**, khởi tạo chỉ số, kết thúc vòng while và đặt **key** vào vị trí cuối.

Do đó tổng thời gian có cận trên:

\[
T(n)=O\left(n+\sum_{i=1}^{n-1}c_i\right)
=O(n+I).
\]

Mặt khác, thuật toán luôn thực hiện \(n-1\) lượt ngoài, nên có cận dưới \(\Omega(n)\). Nó cũng thực hiện đúng \(I\) phép dịch chuyển, nên có cận dưới \(\Omega(I)\). Kết hợp hai cận:

\[
T(n)=\Omega(n+I).
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n+I).}
\]

Công thức này giả sử mỗi phép so sánh, dịch chuyển và gán một phần tử có chi phí hằng số trong mô hình đang xét.

## 7. Số lần so sánh có bằng số nghịch thế không?

Không hoàn toàn. Với cài đặt chuẩn, mỗi lần điều kiện \(A[j]>key\) đúng sẽ dẫn đến một lần dịch chuyển. Vì vậy số lần so sánh thành công đúng bằng \(I\).

Sau các lần so sánh thành công, vòng while có thể thực hiện thêm tối đa một so sánh giá trị thất bại ở mỗi lượt, nếu nó dừng vì gặp phần tử không lớn hơn **key**. Nếu vòng while dừng vì \(j<0\), phép so sánh giá trị không được thực hiện do điều kiện ngắn mạch.

Gọi \(b\) là số lượt mà **key** được chèn vào đầu tiền tố, tức vòng while kết thúc vì \(j<0\). Có \(n-1\) lượt, nên số so sánh giữa hai giá trị phần tử là:

\[
C_{\mathrm{key}}=I+(n-1-b).
\]

Do \(0\le b\le n-1\):

\[
I\le C_{\mathrm{key}}\le I+n-1.
\]

Vì vậy số so sánh và số lần dịch chuyển có cùng bậc trong trường hợp nghịch thế chi phối, nhưng không phải lúc nào cũng bằng nhau. Ví dụ mảng đã tăng dần có \(I=0\), nhưng vẫn cần \(n-1\) so sánh để xác nhận mỗi phần tử đã ở đúng vị trí.

Nếu tính cả kiểm tra biên \(j\ge0\), số lần đánh giá điều kiện while cũng có bậc \(O(n+I)\).

## 8. Trường hợp tốt nhất

Trường hợp tốt nhất là mảng đã được sắp xếp không giảm:

\[
A[0]\le A[1]\le\cdots\le A[n-1].
\]

Khi đó:

\[
I=0.
\]

Ở mỗi lượt, điều kiện \(A[j]>key\) sai ngay ở lần kiểm tra đầu tiên. Không có phần tử cũ nào phải dịch chuyển.

Tổng thời gian:

\[
T(n)=\Theta(n+0)=\boxed{\Theta(n)}.
\]

Nếu các phần tử bằng nhau và dùng điều kiện nghiêm ngặt \(>\), thuật toán cũng không dịch các phần tử bằng nhau qua nhau; mảng không giảm vẫn có \(I=0\).

## 9. Trường hợp xấu nhất

Trường hợp xấu nhất là mảng giảm nghiêm ngặt:

\[
A[0]>A[1]>\cdots>A[n-1].
\]

Mỗi cặp vị trí \(i<j\) là một nghịch thế, nên:

\[
I=\binom n2=\frac{n(n-1)}2.
\]

Ở lượt \(i\), **key** nhỏ hơn tất cả \(i\) phần tử trước đó, nên thuật toán phải dịch \(i\) phần tử.

Tổng số lần dịch:

\[
\sum_{i=1}^{n-1}i
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Vì vậy:

\[
T(n)=\boxed{\Theta(n^2)}.
\]

## 10. Trường hợp trung bình với hoán vị ngẫu nhiên

Giả sử các phần tử phân biệt và thứ tự đầu vào là một hoán vị ngẫu nhiên đồng đều. Với mỗi cặp chỉ số \(i<j\), hai phần tử có xác suất bằng nhau để xuất hiện theo một trong hai thứ tự. Do đó:

\[
\Pr(A[i]>A[j])=\frac12.
\]

Đặt biến chỉ báo:

\[
X_{ij}=
\begin{cases}
1,&A[i]>A[j],\\
0,&A[i]<A[j].
\end{cases}
\]

Số nghịch thế là:

\[
I=\sum_{0\le i<j<n}X_{ij}.
\]

Dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb E[I]
&=\sum_{i<j}\mathbb E[X_{ij}]\\
&=\binom n2\cdot\frac12\\
&=\boxed{\frac{n(n-1)}4}.
\end{aligned}
\]

Vì số lần dịch chuyển đúng bằng \(I\), số lần dịch chuyển kỳ vọng cũng là \(n(n-1)/4\). Thành phần này có bậc \(\Theta(n^2)\), nên thời gian trung bình của insertion sort trên hoán vị ngẫu nhiên là:

\[
\mathbb E[T(n)]=\Theta(n^2).
\]

Đây là kết quả cho hoán vị ngẫu nhiên của các phần tử phân biệt. Nếu phân phối đầu vào có nhiều phần tử trùng hoặc đã gần có thứ tự, kỳ vọng số nghịch thế có thể nhỏ hơn đáng kể.

## 11. Đầu vào gần có thứ tự

Số nghịch thế là một thước đo mức độ gần với thứ tự tăng dần. Nếu một mảng có \(n\) phần tử nhưng chỉ có \(I=O(n)\) nghịch thế, insertion sort chạy trong:

\[
T(n)=\Theta(n+I)=O(n).
\]

Ví dụ:

\[
A=[1,2,4,3,5,7,6,8]
\]

chỉ có hai nghịch thế: \((4,3)\) và \((7,6)\). Sắp xếp chèn cần hai lần dịch chuyển phần tử cũ, cùng công việc tuyến tính qua các phần tử.

Nếu một hệ thống thường nhận dữ liệu gần được sắp xếp, insertion sort có thể rất hiệu quả dù cận xấu nhất là bậc hai. Đây là một ví dụ của thuật toán thích nghi (adaptive algorithm): thời gian chạy phản ánh một đặc điểm có cấu trúc của đầu vào, không chỉ kích thước đầu vào.

## 12. Số nghịch thế và số phép đổi chỗ kề nhau tối thiểu

Với thứ tự tăng dần, mỗi phép đổi chỗ hai phần tử kề nhau có thể làm số nghịch thế thay đổi đúng 1:

- Đổi một cặp kề nhau đang sai thứ tự làm giảm số nghịch thế đi 1.
- Đổi một cặp kề nhau đang đúng thứ tự làm tăng số nghịch thế đi 1.

Các cặp phần tử khác không đổi thứ tự tương đối vì hai vị trí được đổi là kề nhau.

Do đó, để biến một hoán vị thành thứ tự tăng dần bằng các phép đổi chỗ kề nhau, cần ít nhất \(I\) phép đổi. Có thể luôn chọn một nghịch thế kề nhau và đổi nó để giảm số nghịch thế 1; lặp lại cho đến khi \(I=0\). Vì vậy số phép đổi chỗ kề nhau tối thiểu chính xác là \(I\).

Sắp xếp chèn không nhất thiết cài đặt bằng cách đổi từng cặp kề nhau, nhưng số lần dịch chuyển một phần tử qua các phần tử lớn hơn cũng bằng \(I\). Đây là một cách nhìn khác để hiểu vì sao số nghịch thế phản ánh lượng công việc cần thiết để khôi phục thứ tự.

## 13. Phần tử trùng nhau và tính ổn định

Trong cài đặt chuẩn, điều kiện dịch chuyển là:

\[
A[j]>key.
\]

Nếu \(A[j]=key\), vòng while dừng và phần tử mới được đặt sau các phần tử bằng nó trong tiền tố. Vì vậy thứ tự tương đối ban đầu của các phần tử bằng nhau được giữ nguyên.

Sắp xếp chèn với điều kiện nghiêm ngặt \(>\) là **ổn định** (stable).

Điều này cũng phù hợp với định nghĩa nghịch thế nghiêm ngặt:

\[
i<j,\quad A[i]>A[j].
\]

Hai phần tử bằng nhau không tạo nghịch thế và không bị dịch qua nhau.

Nếu thay điều kiện thành \(A[j]\ge key\), thuật toán có thể dịch phần tử bằng nhau sang phải, làm thay đổi thứ tự tương đối của chúng. Phiên bản đó không còn ổn định và số lần dịch chuyển sẽ đếm cả những cặp bằng nhau bị đảo thứ tự.

## 14. Cài đặt Python đếm số lần dịch chuyển

Hàm dưới đây sắp xếp trực tiếp danh sách được truyền vào và trả về số lần dịch chuyển phần tử cũ:

~~~python
def insertion_sort_and_count_shifts(a):
    shifts = 0

    for i in range(1, len(a)):
        key = a[i]
        j = i - 1

        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            shifts += 1
            j -= 1

        a[j + 1] = key

    return shifts
~~~

Ví dụ:

~~~python
values = [3, 1, 2, 5, 4]
count = insertion_sort_and_count_shifts(values)

print(values)  # [1, 2, 3, 4, 5]
print(count)   # 3
~~~

Biến **shifts** tăng đúng một đơn vị cho mỗi phép dịch. Vì vậy giá trị trả về bằng số nghịch thế của mảng trước khi sắp xếp.

Hàm sửa trực tiếp danh sách đầu vào. Nếu cần giữ nguyên dữ liệu gốc, người gọi có thể tạo một bản sao trước khi gọi; chi phí sao chép đầu vào đó là \(O(n)\) thời gian và \(O(n)\) bộ nhớ bổ sung.

## 15. Bộ nhớ và các thuộc tính triển khai

Insertion sort trên mảng thường có các thuộc tính:

- **Tại chỗ (in-place):** chỉ cần biến tạm **key**, chỉ số \(j\) và bộ đếm, nên bộ nhớ phụ trợ là \(O(1)\).
- **Ổn định:** nếu dùng điều kiện dịch chuyển nghiêm ngặt \(>\).
- **Thích nghi:** thời gian là \(\Theta(n+I)\), nên nhanh khi \(I\) nhỏ.
- **Trực tuyến theo tiền tố:** sau mỗi lượt, tiền tố đã xử lý được sắp xếp; phần tử tiếp theo có thể được chèn khi nó đến.
- **Dễ triển khai:** vòng lặp ngắn và không cần cấu trúc phụ phức tạp.

Trong mảng liên tục, các phần tử bị dịch chuyển qua các ô liền kề nên thao tác có tính cục bộ bộ nhớ tốt. Tuy nhiên, khi đầu vào đảo ngược, số lần ghi có thể là bậc hai.

## 16. Số nghịch thế và số lần ghi

Trong mỗi lượt:

1. Đọc phần tử cần chèn vào biến tạm.
2. Với mỗi phần tử lớn hơn nó, ghi phần tử đó sang ô bên phải.
3. Ghi **key** vào vị trí cuối cùng.

Số lần ghi do dịch chuyển phần tử cũ đúng bằng \(I\). Ngoài ra, có tối đa \(n-1\) lần đặt **key** vào mảng. Vì vậy số lần ghi phần tử có cận:

\[
I\le W\le I+n-1
\]

nếu tính mỗi phép gán dịch chuyển và mỗi lần đặt **key** là một lần ghi.

Một cài đặt có thể tránh phép gán cuối khi **key** chưa hề dịch chuyển, bằng cách kiểm tra vị trí ban đầu. Điều đó có thể giảm số lần ghi trên dữ liệu đã có thứ tự, nhưng không đổi cận thời gian \(\Theta(n+I)\).

Số lần ghi logic cũng không hoàn toàn giống số byte ghi xuống RAM: bộ xử lý, cache và trình biên dịch có thể gộp hoặc sắp xếp lại truy cập. Phân tích thuật toán thường đếm phép gán ở mức trừu tượng; đo phần cứng cần dùng bộ đếm phù hợp.

## 17. Đếm nghịch thế mà không sắp xếp chèn

Nếu mục tiêu chỉ là tính \(I\) trên đầu vào lớn, chạy insertion sort có thể tốn \(\Theta(n+I)\), và trong trường hợp xấu nhất là \(\Theta(n^2)\). Có các cách đếm nhanh hơn:

- **Merge sort:** khi trộn hai nửa đã sắp xếp, nếu lấy phần tử bên phải trước phần tử bên trái, nó tạo nghịch thế với mọi phần tử còn lại trong nửa trái. Có thể cộng số lượng đó trong \(O(n\log n)\).
- **Fenwick tree hoặc cây đoạn:** nén tọa độ, rồi đếm số phần tử đã xuất hiện lớn hơn phần tử hiện tại trong \(O(\log n)\) cho mỗi phần tử; tổng \(O(n\log n)\).

Các phương pháp này hữu ích khi cần số nghịch thế của mảng lớn mà không cần sắp xếp bằng insertion sort. Chúng có cấu trúc bộ nhớ và chi phí khác; việc chọn phương pháp phụ thuộc mục tiêu là sắp xếp thích nghi hay chỉ đo độ lộn xộn.

## 18. Đọc cận thời gian từ I

Vì:

\[
0\le I\le\frac{n(n-1)}2,
\]

ta có thể suy ra:

| Cấu trúc đầu vào | Số nghịch thế | Thời gian insertion sort |
|---|---:|---:|
| Đã không giảm | \(0\) | \(\Theta(n)\) |
| Gần có thứ tự với \(I=O(n)\) | \(O(n)\) | \(O(n)\) |
| \(I=\Theta(n\log n)\) | \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| Hoán vị ngẫu nhiên điển hình | Kỳ vọng \(\Theta(n^2)\) | Kỳ vọng \(\Theta(n^2)\) |
| Giảm nghiêm ngặt | \(n(n-1)/2\) | \(\Theta(n^2)\) |

Mốc \(I=\Theta(n\log n)\) cho thấy không phải mọi đầu vào chưa sắp xếp đều buộc insertion sort chạy bậc hai. Cần xem số nghịch thế thực tế hoặc một cận của nó.

## 19. Giới hạn của mô hình số nghịch thế

Số nghịch thế là thước đo hữu ích nhưng không mô tả mọi chi phí của mọi thuật toán sắp xếp.

- Với insertion sort trên mảng và điều kiện dịch chuyển \(>\), số dịch chuyển đúng bằng \(I\).
- Số phép so sánh còn có thêm tối đa một so sánh kết thúc ở mỗi lượt.
- Với thuật toán sắp xếp khác, số nghịch thế không nhất thiết bằng số phép đổi chỗ hoặc phép ghi.
- Nếu chi phí so sánh hai khóa không phải hằng số, chẳng hạn khóa là chuỗi dài, cần nhân số lần so sánh với chi phí so sánh khóa.
- Nếu thao tác dịch chuyển phần tử có chi phí khác nhau theo kích thước phần tử, mô hình \(O(1)\) mỗi lần dịch chuyển cần được điều chỉnh.

Vì vậy, công thức \(\Theta(n+I)\) áp dụng cho mô hình chuẩn trong đó thao tác phần tử có chi phí hằng số. Khi thay đổi mô hình chi phí, hãy giữ số lượng thao tác và chi phí mỗi thao tác thành hai thành phần riêng.

## 20. Quy trình phân tích insertion sort trên đầu vào cụ thể

Khi cần đánh giá insertion sort, hãy làm theo các bước:

1. **Xác định thứ tự đích.** Tăng dần hay giảm dần?
2. **Xác định quy tắc xử lý phần tử bằng nhau.** Dùng \(>\) hay \(\ge\), và thuật toán có ổn định không?
3. **Đếm nghịch thế ban đầu.** Dùng định nghĩa phù hợp với thứ tự đích.
4. **Liên hệ nghịch thế với dịch chuyển.** Với cài đặt chuẩn, mỗi nghịch thế tạo đúng một lần dịch.
5. **Cộng công việc tuyến tính.** Có \(n-1\) lượt ngoài, kể cả khi không có nghịch thế.
6. **Suy ra thời gian.** Dùng \(T(n)=\Theta(n+I)\) trong mô hình thao tác hằng số.
7. **Xét bộ nhớ.** Mảng được sửa tại chỗ, bộ nhớ phụ trợ \(O(1)\).
8. **Xét phân phối đầu vào.** Đã có thứ tự, gần có thứ tự, ngẫu nhiên hay đảo ngược?
9. **Kiểm tra phép đo.** Phân biệt số lần so sánh, dịch chuyển, ghi và thời gian thực tế.
10. **Chọn thuật toán phù hợp.** Với \(I\) nhỏ insertion sort có lợi; với dữ liệu lớn và \(I\) có thể lớn, cân nhắc thuật toán \(O(n\log n)\).

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Kết luận insertion sort luôn là \(O(n^2)\) | Bỏ qua việc số dịch chuyển phụ thuộc \(I\) | Dùng \(T(n)=\Theta(n+I)\) |
| Cho rằng số so sánh luôn bằng số nghịch thế | Mỗi lượt có thể thêm một so sánh kết thúc | Phân biệt so sánh thành công và so sánh kết thúc |
| Đếm một nghịch thế nhiều lần | Một cặp được xử lý khi chèn phần tử ở vị trí phải hơn | Gắn mỗi cặp với đúng lượt xử lý phần tử bên phải |
| Tính cả cặp bằng nhau là nghịch thế | Định nghĩa chuẩn dùng \(>\) | Dùng nghịch thế nghiêm ngặt và điều kiện dịch chuyển \(>\) |
| Cho rằng đổi điều kiện thành \(\ge\) không ảnh hưởng | Các phần tử bằng nhau có thể vượt qua nhau | Kiểm tra tính ổn định và định nghĩa lại số cặp bị dịch |
| Chỉ đếm dịch chuyển, quên các lượt ngoài | Khi \(I=0\), thuật toán vẫn cần \(\Theta(n)\) công việc | Cộng thành phần \(n\) |
| Từ \(I\) suy ra chi phí của mọi thuật toán sắp xếp | Quan hệ một-một là đặc tính của insertion sort chuẩn | Xác định phép toán được đếm của thuật toán đang xét |
| Bỏ qua chi phí so sánh khóa | Khóa có thể là chuỗi hoặc đối tượng phức tạp | Dùng mô hình chi phí so sánh phù hợp |

## 22. Bài tập tự kiểm tra

### Bài 1

Tính số nghịch thế của:

\[
A=[4,1,3,2].
\]

**Đáp án:** Các nghịch thế là \((4,1)\), \((4,3)\), \((4,2)\), \((3,2)\). Do đó \(I=4\).

### Bài 2

Với \(A=[3,1,2,5,4]\), insertion sort dịch chuyển bao nhiêu phần tử cũ?

**Đáp án:** Có 3 nghịch thế nên có đúng 3 lần dịch chuyển.

### Bài 3

Một mảng có \(n=100\) phần tử và \(I=80\). Cận thời gian của insertion sort là gì?

**Đáp án:** \(T(n)=\Theta(100+80)=\Theta(n+I)\). Với \(I=80=O(n)\), thời gian theo \(n\) là tuyến tính.

### Bài 4

Với một hoán vị ngẫu nhiên đồng đều của \(n\) phần tử phân biệt, kỳ vọng số nghịch thế là bao nhiêu?

**Đáp án:** \(\mathbb E[I]=\binom n2/2=n(n-1)/4\).

### Bài 5

Vì sao mảng đã tăng dần có số nghịch thế bằng 0 nhưng insertion sort vẫn không chạy trong \(O(1)\)?

**Đáp án:** Thuật toán vẫn phải duyệt \(n-1\) phần tử và kiểm tra vị trí của từng phần tử. Thành phần tuyến tính \(n\) vẫn tồn tại.

### Bài 6

Điều kiện dịch chuyển là \(A[j]\ge key\). Hai phần tử bằng nhau có thể bị đổi thứ tự tương đối không?

**Đáp án:** Có. Phần tử bằng nhau ở trước có thể bị dịch sang phải qua phần tử mới, nên phiên bản này không ổn định.

### Bài 7

Nếu một đầu vào có \(I=\Theta(n\log n)\), thời gian insertion sort là gì?

**Đáp án:** \(T(n)=\Theta(n+I)=\Theta(n\log n)\).

## 23. Kết luận

Sắp xếp chèn duy trì một tiền tố đã sắp xếp và chèn từng phần tử mới vào đúng vị trí bằng cách dịch các phần tử lớn hơn sang phải. Với điều kiện dịch chuyển nghiêm ngặt \(>\), thuật toán ổn định và mỗi lần dịch chuyển tương ứng chính xác với một nghịch thế của đầu vào ban đầu.

Nếu \(I\) là số nghịch thế, tổng số lần dịch chuyển là \(I\), còn các lượt ngoài đóng góp \(\Theta(n)\) công việc. Vì vậy:

\[
T(n)=\Theta(n+I).
\]

Đầu vào đã có thứ tự cho \(I=0\) và thời gian tuyến tính; đầu vào giảm nghiêm ngặt có \(I=n(n-1)/2\) và thời gian bậc hai; hoán vị ngẫu nhiên có kỳ vọng \(I=n(n-1)/4\), nên thời gian trung bình cũng bậc hai. Số nghịch thế vì thế là thước đo trực tiếp để đánh giá mức độ thích nghi của insertion sort với cấu trúc đầu vào.
