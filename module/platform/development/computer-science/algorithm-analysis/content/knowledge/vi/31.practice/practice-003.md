# Đếm vòng lặp phụ thuộc và kiểm tra bằng ví dụ nhỏ

Để phân tích thời gian của một thuật toán có vòng lặp, trước hết phải xác định chính xác mỗi vòng thực hiện bao nhiêu lần. Với các vòng lặp lồng nhau, số lần chạy của vòng trong có thể phụ thuộc vào giá trị biến của vòng ngoài. Khi đó, không thể luôn lấy số lần lặp của từng vòng rồi nhân với nhau. Cách đúng là mô tả điều kiện thực thi, viết tổng số lần lặp và rút gọn tổng theo kích thước đầu vào.

Ví dụ nhỏ giúp kiểm tra phép đếm: ta có thể liệt kê các giá trị chỉ số, đếm số lần thân vòng chạy và so sánh với công thức. Nhưng một vài ví dụ không chứng minh công thức đúng với mọi đầu vào. Phân tích đầy đủ cần kết hợp mô hình vòng lặp, tổng hữu hạn, cận tiệm cận và lập luận về điều kiện dừng.

Bài học thuộc chương **Thực hành tổng hợp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Đếm vòng lặp là một bước nền tảng để chuyển cấu trúc mã thành mô hình chi phí có thể kiểm tra.

## 1. Đếm số lần thực hiện thân vòng

Khi phân tích vòng lặp, hãy phân biệt:

- Số lần kiểm tra điều kiện.
- Số lần thực hiện thân vòng.
- Số lần cập nhật biến điều khiển.
- Số lần gọi hàm hoặc thực hiện thao tác bên trong thân.

Ví dụ:

~~~text
for i = 0 to n - 1:
    work()
~~~

Nếu 'i' nhận lần lượt các giá trị từ 0 đến 'n - 1', thân vòng chạy đúng 'n' lần. Điều kiện kết thúc có thể được kiểm tra thêm một lần nữa tùy ngữ nghĩa vòng lặp của ngôn ngữ.

Trong phân tích Big-O, chênh lệch một lần kiểm tra thường không làm thay đổi bậc tăng trưởng. Nhưng khi cần đếm chính xác số thao tác, cần nêu rõ có tính lần kiểm tra cuối cùng hay không.

Một cách tránh nhầm lẫn là lập bảng:

| Thành phần | Số lần |
|---|---:|
| Giá trị chỉ số hợp lệ | \(n\) |
| Thực hiện thân vòng | \(n\) |
| Cập nhật chỉ số sau mỗi lần chạy | Thường là \(n\) |
| Kiểm tra điều kiện | Thường là \(n+1\) |

Các con số cụ thể phụ thuộc cú pháp và ngữ nghĩa của vòng lặp, nhưng cách phân tích phải nhất quán.

## 2. Vòng lặp có cận trên cố định

Xét:

~~~text
for i = 1 to n:
    work()
~~~

Nếu \(n\ge1\), thân vòng chạy:

\[
1,2,\ldots,n
\]

nên có đúng \(n\) lần thực hiện.

Nếu thân vòng có chi phí hằng số \(c\), tổng chi phí là:

\[
T(n)=cn+d,
\]

trong đó \(d\) là chi phí khởi tạo và phần cố định.

Vì vậy:

\[
T(n)\in\Theta(n).
\]

Nếu \(n=0\), thân vòng không chạy. Khi viết công thức cho mọi \(n\), cần nêu miền \(n\ge0\) hoặc xử lý riêng trường hợp rỗng.

## 3. Vòng lặp lồng nhau với giới hạn độc lập

Xét hai vòng:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        work()
~~~

Vòng trong chạy \(m\) lần cho mỗi giá trị của 'i'. Vòng ngoài có \(n\) giá trị. Tổng số lần thực hiện 'work()' là:

\[
T(n,m)=\sum_{i=0}^{n-1}m=nm.
\]

Nếu \(m=n\), ta có:

\[
T(n)=n^2\in\Theta(n^2).
\]

Nếu \(m\) là hằng số không phụ thuộc đầu vào, tổng là \(\Theta(n)\). Nếu \(m\) và \(n\) là hai tham số độc lập, nên giữ kết quả \(\Theta(nm)\) thay vì tự giả sử chúng bằng nhau.

Đây là trường hợp có thể nhân số lần lặp của hai vòng vì số lần chạy của vòng trong không phụ thuộc vào giá trị cụ thể của 'i'.

## 4. Vòng trong phụ thuộc vào biến vòng ngoài

Xét:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

Vòng trong không chạy \(n\) lần ở mọi lượt. Khi \(i=1\), nó chạy một lần; khi \(i=2\), chạy hai lần; và cứ thế.

Tổng số lần thực hiện thân vòng là:

\[
T(n)=\sum_{i=1}^{n}i.
\]

Dùng công thức tổng cấp số cộng:

\[
T(n)=\frac{n(n+1)}{2}
=\frac12n^2+\frac12n.
\]

Do đó:

\[
\boxed{T(n)\in\Theta(n^2).}
\]

Không được kết luận \(\Theta(n^2)\) chỉ vì có hai vòng lặp. Kết luận đúng xuất phát từ tổng số lần thực hiện thân vòng.

## 5. Minh họa bằng các cặp chỉ số

Với \(n=4\), đoạn mã ở phần trước tạo ra các cặp:

| \(i\) | Các giá trị \(j\) | Số lần |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 1, 2 | 2 |
| 3 | 1, 2, 3 | 3 |
| 4 | 1, 2, 3, 4 | 4 |

Tổng số cặp là:

\[
1+2+3+4=10.
\]

Mỗi cặp tương ứng một lần chạy thân vòng. Ví dụ nhỏ này kiểm tra được công thức \(n(n+1)/2\) tại \(n=4\), nhưng cần công thức tổng để chứng minh cho mọi \(n\).

## 6. Vòng trong chạy từ \(i+1\) đến \(n\)

Xét:

~~~text
for i = 0 to n - 1:
    for j = i + 1 to n - 1:
        work()
~~~

Với mỗi \(i\), số giá trị \(j\) là \(n-i-1\). Tổng số lần chạy:

\[
T(n)=\sum_{i=0}^{n-1}(n-i-1).
\]

Đặt \(r=n-i-1\), ta nhận:

\[
T(n)=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Vì vậy:

\[
T(n)\in\Theta(n^2).
\]

Đây cũng là số cặp chỉ số \(0\le i<j<n\), thường xuất hiện khi duyệt mọi cặp phần tử khác nhau trong một mảng.

## 7. Vòng trong giảm dần

Xét:

~~~text
for i = 1 to n:
    for j = i downto 1:
        work()
~~~

Với mỗi \(i\), biến \(j\) nhận \(i,i-1,\ldots,1\), có \(i\) giá trị. Tổng số lần thực hiện:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2).
\]

Hướng tăng hay giảm của biến không quyết định độ phức tạp. Điều quan trọng là số giá trị mà biến đi qua.

## 8. Vòng lặp có giới hạn phụ thuộc tuyến tính khác

Xét:

~~~text
for i = 1 to n:
    for j = 1 to 2 * i:
        work()
~~~

Với mỗi \(i\), vòng trong chạy \(2i\) lần. Tổng:

\[
T(n)=\sum_{i=1}^{n}2i
=2\cdot\frac{n(n+1)}2
=n(n+1).
\]

Do đó:

\[
T(n)\in\Theta(n^2).
\]

Hệ số 2 thay đổi tổng chính xác nhưng không thay đổi bậc tiệm cận.

Tổng quát, nếu vòng trong chạy \(ai+b\) lần với các hệ số phù hợp để số lần không âm, ta có:

\[
T(n)=\sum_{i=1}^{n}(ai+b)
=a\frac{n(n+1)}2+bn
=\Theta(n^2)
\]

khi \(a>0\). Nếu \(a=0\) và \(b>0\), tổng chỉ là \(\Theta(n)\).

## 9. Vòng trong có cận là bình phương biến ngoài

Xét:

~~~text
for i = 1 to n:
    for j = 1 to i * i:
        work()
~~~

Vòng trong chạy \(i^2\) lần ở lượt \(i\). Tổng:

\[
T(n)=\sum_{i=1}^{n}i^2.
\]

Dùng công thức:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6.
\]

Khai triển cho thấy số hạng bậc cao nhất là \(n^3/3\). Vì vậy:

\[
\boxed{T(n)\in\Theta(n^3).}
\]

Số vòng lặp lồng nhau vẫn là hai, nhưng cận vòng trong tăng theo \(i^2\), khiến tổng có bậc ba.

## 10. Vòng lặp phụ thuộc theo cấp số nhân

Xét:

~~~text
i = 1
while i <= n:
    work()
    i = 2 * i
~~~

Giá trị của \(i\) là:

\[
1,2,4,8,\ldots,2^k.
\]

Vòng kết thúc khi:

\[
2^k>n.
\]

Suy ra số lần lặp \(k+1\) xấp xỉ \(\log_2 n+1\). Do đó:

\[
T(n)\in\Theta(\log n).
\]

Nếu biến được nhân với một hằng số \(c>1\), số lần lặp vẫn là \(\Theta(\log n)\), vì:

\[
c^k>n
\iff
k>\log_c n.
\]

## 11. Vòng lặp chia biến cho hai

Xét:

~~~text
i = n
while i > 1:
    work()
    i = floor(i / 2)
~~~

Mỗi lần lặp, giá trị biến giảm xấp xỉ một nửa. Sau \(k\) lần:

\[
i_k\approx\frac{n}{2^k}.
\]

Vòng dừng khi:

\[
\frac{n}{2^k}\le1,
\]

tức là \(k\ge\log_2 n\). Số lần lặp là:

\[
T(n)\in\Theta(\log n).
\]

Phép lấy phần nguyên có thể làm thay đổi số bước chính xác ở một vài giá trị nhỏ, nhưng không làm thay đổi bậc tăng trưởng.

## 12. Hai vòng lặp lồng nhau nhưng tổng là \(n\log n\)

Xét:

~~~text
for i = 1 to n:
    j = 1
    while j <= n:
        work()
        j = 2 * j
~~~

Vòng trong chạy \(\Theta(\log n)\) lần cho mỗi \(i\). Vòng ngoài chạy \(n\) lần. Tổng:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log n)
=\Theta(n\log n).
\]

Đây là ví dụ cho thấy không thể suy ra bậc \(n^2\) chỉ từ số lượng vòng lặp lồng nhau.

## 13. Vòng trong phụ thuộc vào biến ngoài theo logarit

Xét:

~~~text
for i = 1 to n:
    j = 1
    while j <= i:
        work()
        j = 2 * j
~~~

Với mỗi \(i\), vòng trong chạy \(\lfloor\log_2 i\rfloor+1\) lần. Tổng:

\[
T(n)=\sum_{i=1}^{n}
(\lfloor\log_2 i\rfloor+1).
\]

Mỗi số hạng không vượt quá \(\log_2 n+1\), nên:

\[
T(n)=O(n\log n).
\]

Mặt khác, với ít nhất một nửa số giá trị \(i\) trong đoạn từ 1 đến \(n\), ta có \(\log_2 i=\Theta(\log n)\). Do đó:

\[
T(n)=\Omega(n\log n).
\]

Kết hợp:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

## 14. Vòng lặp phụ thuộc vào tổng của hai biến

Xét:

~~~text
for i = 1 to n:
    for j = 1 to n - i:
        work()
~~~

Với mỗi \(i\), vòng trong chạy \(n-i\) lần. Tổng:

\[
T(n)=\sum_{i=1}^{n}(n-i)
=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Do đó \(T(n)\in\Theta(n^2)\).

Một lỗi phổ biến là viết \(n\cdot n\) mà không kiểm tra cận thực tế của vòng trong. Trong ví dụ này, phép nhân \(n^2\) cho đúng bậc tiệm cận nhưng sai số lần thực hiện chính xác. Khi cần chứng minh hoặc so sánh hệ số, phải dùng tổng.

## 15. Vòng lặp có bước tăng thay đổi

Xét:

~~~text
for i = 1 to n:
    for j = 1 to n step i:
        work()
~~~

Với một giá trị \(i\) cố định, \(j\) nhận các giá trị:

\[
1,\ 1+i,\ 1+2i,\ldots
\]

Số lần lặp xấp xỉ \(n/i\), chính xác là:

\[
\left\lfloor\frac{n-1}{i}\right\rfloor+1.
\]

Tổng:

\[
T(n)=\sum_{i=1}^{n}
\left(\left\lfloor\frac{n-1}{i}\right\rfloor+1\right).
\]

Bỏ qua phần làm tròn để xét bậc:

\[
T(n)=\Theta\left(
n\sum_{i=1}^{n}\frac1i+n
\right).
\]

Tổng điều hòa:

\[
H_n=\sum_{i=1}^{n}\frac1i
=\Theta(\log n).
\]

Vì vậy:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

Đây là ví dụ quan trọng: cận vòng trong phụ thuộc nghịch đảo vào \(i\), nên tổng tạo ra số điều hòa thay vì tổng cấp số cộng.

## 16. Dùng tổng điều hòa

Tổng điều hòa:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
\]

thỏa:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Do đó:

\[
H_n\in\Theta(\log n).
\]

Tổng này xuất hiện trong:

- Vòng lặp có bước tăng tỷ lệ với biến ngoài.
- Phân tích một số thuật toán chọn phần tử.
- Phân tích kỳ vọng của một số quá trình ngẫu nhiên.
- Các thuật toán phân rã dữ liệu không cân bằng đều.

Khi gặp tổng có dạng \(\sum 1/i\), hãy nghĩ đến \(\Theta(\log n)\), nhưng vẫn cần xác định giới hạn tổng và hệ số.

## 17. Vòng lặp có điều kiện phụ thuộc dữ liệu

Xét:

~~~text
i = 0
while i < n and A[i] != target:
    i = i + 1
~~~

Số lần lặp phụ thuộc vị trí của 'target':

- Nếu 'target' ở đầu mảng, vòng lặp dừng rất sớm.
- Nếu ở cuối mảng, vòng lặp gần chạy hết.
- Nếu không có 'target', vòng lặp có thể chạy qua toàn bộ mảng.

Với mảng có \(n\) phần tử:

- Trường hợp tốt nhất: \(\Theta(1)\).
- Trường hợp xấu nhất: \(\Theta(n)\).

Để phân tích trung bình, cần mô hình xác suất cho vị trí hoặc sự tồn tại của 'target'. Không thể tự gọi một trường hợp là average-case nếu chưa nêu phân phối.

## 18. Vòng lặp có break

Xét:

~~~text
for i = 0 to n - 1:
    if condition(i):
        break
    work()
~~~

Số lần chạy phụ thuộc vị trí đầu tiên mà 'condition(i)' đúng. Nếu điều kiện đúng ngay tại \(i=0\), thân 'work()' có thể không chạy lần nào. Nếu điều kiện chỉ đúng ở cuối hoặc không bao giờ đúng, vòng có thể chạy \(\Theta(n)\) lần.

Khi phân tích, hãy tách:

1. Chi phí kiểm tra điều kiện.
2. Chi phí thân vòng trước khi thoát.
3. Phân phối vị trí dừng nếu cần average-case.

Một vòng lặp có cận trên \(n\) vẫn có worst-case \(O(n)\), nhưng số lần thực tế có thể thấp hơn nhiều.

## 19. Vòng lặp có nhiều điều kiện dừng

Xét:

~~~text
while i < n and j > 0:
    ...
~~~

Vòng dừng khi ít nhất một trong hai điều kiện không còn đúng. Số lần lặp phụ thuộc vào biến nào đạt ngưỡng trước.

Nếu mỗi vòng:

- \(i\) tăng ít nhất 1.
- \(j\) giảm ít nhất 1.
- Ban đầu \(0\le i<n\) và \(0<j\le n\).

thì số lần lặp không vượt quá \(\min(n-i_0,j_0)\) nếu cả hai cập nhật diễn ra mỗi lượt. Nhưng nếu một biến không được cập nhật trong mọi nhánh, cần phân tích riêng các đường điều khiển.

Để chứng minh vòng dừng, phải chỉ ra một đại lượng tiến triển và bị chặn, hoặc một điều kiện khác bảo đảm không thể lặp vô hạn.

## 20. Vòng lặp phụ thuộc vào đầu ra của vòng trước

Xét:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        work()
    i = 2 * i
~~~

Các giá trị \(i\) là \(1,2,4,\ldots,2^k\), nên tổng số lần thực hiện thân vòng trong là:

\[
T(n)=1+2+4+\cdots+2^k,
\]

với \(2^k\le n<2^{k+1}\).

Tổng cấp số nhân:

\[
T(n)=2^{k+1}-1.
\]

Vì \(2^k\le n<2^{k+1}\), ta có:

\[
n\le T(n)+1\le2n.
\]

Suy ra:

\[
\boxed{T(n)\in\Theta(n).}
\]

Vòng ngoài chạy \(\Theta(\log n)\) lần, nhưng tổng công việc bên trong là \(\Theta(n)\), không phải \(\Theta(\log n)\) và cũng không phải \(\Theta(n\log n)\).

## 21. Vòng lặp có biến tăng theo cấp số cộng nhưng thân có chi phí phụ thuộc

Xét:

~~~text
for i = 1 to n:
    process(i)
~~~

Nếu 'process(i)' có chi phí \(c(i)\), tổng chi phí là:

\[
T(n)=\sum_{i=1}^{n}c(i).
\]

Ví dụ:

- Nếu \(c(i)=\Theta(1)\), tổng là \(\Theta(n)\).
- Nếu \(c(i)=\Theta(i)\), tổng là \(\Theta(n^2)\).
- Nếu \(c(i)=\Theta(\log i)\), tổng là \(\Theta(n\log n)\).
- Nếu \(c(i)=\Theta(i^2)\), tổng là \(\Theta(n^3)\).

Không được xem một lời gọi hàm là chi phí hằng số nếu chưa phân tích phần thân hàm hoặc biết rõ hợp đồng chi phí của nó.

## 22. Phân tích vòng lặp gọi thuật toán khác

Xét:

~~~text
for i = 1 to n:
    binary_search(A, key[i])
~~~

Nếu 'binary_search' chạy trên mảng đã sắp xếp có \(n\) phần tử và mỗi lần có chi phí \(\Theta(\log n)\), tổng:

\[
T(n)=n\cdot\Theta(\log n)
=\Theta(n\log n).
\]

Nếu mỗi lần tìm kiếm có kích thước khác nhau \(m_i\), cần viết:

\[
T=\sum_i\Theta(\log m_i).
\]

Phân tích lồng nhau cần bao gồm chi phí của lời gọi hàm, không chỉ các vòng lặp xuất hiện trực tiếp trong đoạn mã.

## 23. Ba vòng lặp phụ thuộc

Xét:

~~~text
for i = 1 to n:
    for j = 1 to i:
        for k = 1 to j:
            work()
~~~

Tổng số lần thực hiện:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j.
\]

Tổng trong:

\[
\sum_{j=1}^{i}j=\frac{i(i+1)}2.
\]

Do đó:

\[
T(n)=\frac12\sum_{i=1}^{n}(i^2+i).
\]

Dùng:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6,
\]

và:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2,
\]

ta có:

\[
T(n)=\Theta(n^3).
\]

Ba vòng lặp không tạo ra bậc ba chỉ vì có ba tầng; kết quả đến từ hai lần cộng dồn các giới hạn phụ thuộc.

## 24. Vòng lặp lồng nhau có miền tam giác hoặc hình học

Nhiều vòng lặp duyệt một miền chỉ số thay vì toàn bộ hình chữ nhật.

Ví dụ miền tam giác:

\[
1\le j\le i\le n.
\]

Số cặp là:

\[
\binom{n+1}{2}=\frac{n(n+1)}2.
\]

Miền ba chiều:

\[
1\le k\le j\le i\le n
\]

có số bộ ba:

\[
\binom{n+2}{3}
=\frac{n(n+1)(n+2)}6.
\]

Các công thức tổ hợp giúp đếm số bộ chỉ số trực tiếp. Chúng thường xuất hiện trong thuật toán xử lý mọi cặp, bộ ba hoặc các tiền tố của một dãy.

## 25. Từ mã giả sang tổng

Một quy trình đáng tin cậy để đếm vòng lặp:

1. Xác định biến điều khiển của từng vòng.
2. Viết miền giá trị của biến theo điều kiện bắt đầu, điều kiện tiếp tục và bước cập nhật.
3. Với mỗi lượt vòng ngoài, tính số lần vòng trong chạy.
4. Viết tổng lồng nhau cho số lần thân sâu nhất chạy.
5. Nếu thân có chi phí không hằng, thay số 1 bằng chi phí tương ứng.
6. Rút gọn tổng bằng công thức tổng hoặc so sánh cận.
7. Kiểm tra các trường hợp biên như \(n=0\), \(n=1\), chỉ số cuối và bước cập nhật.
8. Phân biệt số lần chính xác với cận tiệm cận.

Nếu có break, continue, return hoặc ngoại lệ, hãy tách các đường thực thi hoặc nêu rõ worst-case, best-case và phân phối trung bình.

## 26. Đếm chính xác và phân tích tiệm cận

Đếm chính xác hữu ích để kiểm tra thuật toán, nhưng phân tích tiệm cận thường chỉ cần bậc tăng trưởng.

Ví dụ:

\[
T(n)=\frac{n(n-1)}2
=\frac12n^2-\frac12n.
\]

Khi \(n\) lớn, số hạng bậc hai chi phối:

\[
T(n)\in\Theta(n^2).
\]

Hệ số \(1/2\) và số hạng tuyến tính không làm thay đổi lớp \(\Theta(n^2)\).

Tuy nhiên, với đầu vào nhỏ hoặc so sánh triển khai, các hệ số và số hạng thấp có thể ảnh hưởng đáng kể đến thời gian thực tế. Vì vậy không nên bỏ chúng trong báo cáo đo hiệu năng chỉ vì ký pháp Big-O bỏ qua hằng số.

## 27. Cận trên bằng cách chặn mỗi lượt

Nếu khó tính tổng chính xác, có thể chặn số lần chạy của vòng trong.

Ví dụ:

~~~text
for i = 1 to n:
    for j = 1 to 3 * i + 2:
        work()
~~~

Ở mỗi lượt \(i\le n\), vòng trong chạy không quá \(3n+2\) lần. Vòng ngoài chạy \(n\) lần. Do đó:

\[
T(n)\le n(3n+2)=O(n^2).
\]

Để chứng minh cận dưới \(\Omega(n^2)\), có thể dùng \(i\ge n/2\) cho ít nhất một nửa số lượt. Trong các lượt đó, vòng trong chạy ít nhất \(3n/2\) lần (bỏ qua sai khác làm tròn), nên có \(\Omega(n^2)\) lần chạy.

Kết hợp:

\[
T(n)\in\Theta(n^2).
\]

Lập luận này hữu ích khi tổng chính xác phức tạp nhưng có thể tìm cận trên và dưới cùng bậc.

## 28. Dùng bất biến hoặc đại lượng tiến triển để kiểm tra vòng while

Đếm số lần lặp chỉ có ý nghĩa nếu vòng lặp kết thúc. Với vòng while, cần chứng minh điều kiện dừng có thể đạt được.

Một cách là tìm **hàm biến thiên** (loop variant): đại lượng nguyên không âm \(V\) sao cho:

- \(V\ge0\) khi bắt đầu mỗi vòng.
- Mỗi lượt làm \(V\) giảm ít nhất một đơn vị hoặc giảm theo quy luật đã biết.
- Khi \(V\) đạt ngưỡng, vòng kết thúc.

Ví dụ:

~~~text
while i > 0:
    i = i - 1
~~~

Chọn \(V=i\). Mỗi lượt giảm 1, nên vòng chạy đúng \(i_0\) lần nếu ban đầu \(i_0\) là số nguyên không âm.

Nếu biến có thể tăng, dao động hoặc không được cập nhật ở một nhánh, cần phân tích riêng. Không thể suy ra vòng kết thúc chỉ vì nhìn thấy biến xuất hiện trong điều kiện.

## 29. Bất biến vòng lặp và tính đúng đắn

Hàm biến thiên chứng minh kết thúc; bất biến vòng lặp (loop invariant) giúp chứng minh điều kiện đúng của kết quả.

Một bất biến thường được chứng minh qua ba bước:

1. **Khởi tạo:** bất biến đúng trước lần lặp đầu.
2. **Duy trì:** nếu đúng trước một lượt và vòng tiếp tục, nó vẫn đúng sau lượt đó.
3. **Kết thúc:** bất biến cùng điều kiện dừng suy ra kết quả cần chứng minh.

Ví dụ tìm kiếm tuyến tính:

~~~text
i = 0
while i < n and A[i] != x:
    i = i + 1
~~~

Một bất biến phù hợp là: mọi vị trí nhỏ hơn \(i\) đã được kiểm tra và không chứa \(x\). Khi vòng dừng:

- Nếu tìm thấy \(x\), vị trí \(i\) là một vị trí khớp.
- Nếu \(i=n\), không có phần tử nào bằng \(x\).

Việc chứng minh tính đúng đắn và đếm thời gian là hai công việc liên quan nhưng khác nhau. Bất biến cho biết thuật toán làm đúng; phép đếm cho biết nó cần bao nhiêu bước.

## 30. Kiểm tra bằng ví dụ nhỏ: mục đích và giới hạn

Ví dụ nhỏ giúp:

- Phát hiện cận vòng lặp bị lệch một đơn vị.
- Kiểm tra thứ tự cập nhật biến.
- Nhìn thấy các giá trị chỉ số được duyệt.
- Kiểm tra công thức tổng với vài giá trị.
- Phát hiện vòng lặp không chạy hoặc chạy thừa.
- Kiểm tra nhánh break và continue.

Nhưng ví dụ nhỏ không chứng minh công thức đúng với mọi \(n\). Một công thức có thể khớp tại \(n=1,2,3\) nhưng sai từ \(n=4\).

Hãy dùng ví dụ như một phép kiểm tra chéo cho lập luận, không thay thế lập luận.

## 31. Ví dụ nhỏ cho vòng lặp tam giác

Xét:

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

Với \(n=1\), kết quả là 1.

Với \(n=2\), kết quả là \(1+2=3\).

Với \(n=3\), kết quả là \(1+2+3=6\).

Với \(n=4\), kết quả là \(1+2+3+4=10\).

Các kết quả khớp:

\[
count=\frac{n(n+1)}2.
\]

Ta có thể thêm kiểm tra tự động cho các giá trị nhỏ, nhưng công thức vẫn cần được suy ra từ tổng:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

## 32. Kiểm tra trường hợp biên

Khi kiểm tra vòng lặp, nên thử ít nhất:

- \(n=0\): không có phần tử hoặc miền rỗng.
- \(n=1\): chỉ có một giá trị hợp lệ.
- \(n=2\): kiểm tra bước tăng và cận cuối.
- Một \(n\) nhỏ lẻ và một \(n\) nhỏ chẵn.
- Kích thước ngay trước và sau một ngưỡng chia hoặc nhân.

Ví dụ vòng:

~~~text
for i = 0 to n - 1:
    ...
~~~

với \(n=0\) không chạy. Nhưng vòng:

~~~text
i = 1
while i <= n:
    ...
    i = 2 * i
~~~

có số lần lặp khác nhau quanh các lũy thừa của 2. Thử \(n=7,8,9\) giúp kiểm tra điều kiện <= và ngưỡng dừng.

## 33. Đếm bằng bộ đếm thao tác

Trong thực hành, có thể thêm bộ đếm để kiểm tra số lần một thao tác được thực hiện:

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

Kết quả count nên khớp với \(n(n+1)/2\).

Bộ đếm hữu ích vì nó đo số lần thực hiện một thao tác logic mà không phụ thuộc quá nhiều vào tốc độ phần cứng. Tuy nhiên:

- Bản thân bộ đếm có thể thêm chi phí.
- Không phải mọi thao tác đều có cùng chi phí máy.
- Trình biên dịch có thể tối ưu mã khác đi khi thêm instrumentation.
- Đếm một loại thao tác không mô tả toàn bộ chi phí nếu có cache miss, I/O hoặc cấp phát.

Vì vậy nên dùng bộ đếm để kiểm tra mô hình thao tác, và dùng benchmark riêng để đo thời gian thực tế.

## 34. Kiểm tra tự động cho nhiều kích thước nhỏ

Một cách thực hành là viết hai phiên bản:

- Phiên bản trực tiếp mô phỏng vòng lặp và đếm số lần thực hiện.
- Phiên bản tính công thức đóng hoặc công thức tổng.

Sau đó so sánh trên nhiều giá trị nhỏ:

~~~text
for n = 0 to N:
    measured = count_by_simulation(n)
    predicted = n * (n + 1) / 2
    assert measured == predicted
~~~

Đây là kiểm tra đối chiếu giữa mô phỏng và công thức. Nó có thể phát hiện lỗi cài đặt hoặc suy luận, nhưng chỉ kiểm tra hữu hạn các giá trị \(0,\ldots,N\).

Nếu công thức dùng số nguyên, cần chú ý tràn số khi \(n\) lớn. Trong ngôn ngữ có số nguyên độ rộng cố định, biểu thức \(n(n+1)\) có thể tràn trước khi chia cho 2. Có thể chia một thừa số chẵn trước khi nhân hoặc dùng kiểu số đủ rộng.

## 35. Kiểm tra bước tăng và làm tròn

Với vòng:

~~~text
i = 1
while i <= n:
    work()
    i = floor(3 * i / 2)
~~~

Không thể chỉ nói “mỗi lần nhân 1.5 nên là logarit” mà bỏ qua phép làm tròn. Cần kiểm tra:

- Giá trị nhỏ có thể không tăng hay không?
- Có giá trị nào khiến \(i\) lặp lại?
- Từ ngưỡng nào \(i\) tăng ít nhất theo một tỷ lệ lớn hơn 1?
- Điều kiện dừng có chắc chắn đạt được?

Nếu floor(3*i/2) bằng \(i\) ở một giá trị nhỏ, vòng có thể mắc kẹt. Ví dụ \(i=1\) cho floor(1.5)=1, nên vòng không tiến triển nếu bắt đầu từ 1.

Sửa điều kiện khởi tạo hoặc bước cập nhật có thể làm thuật toán kết thúc, nhưng phải phân tích đúng mã thực tế. Đây là lý do ví dụ nhỏ rất hữu ích: nó có thể phát hiện một vòng lặp không kết thúc mà phân tích “nhân 1.5” sơ sài bỏ sót.

## 36. Cẩn thận với phép chia nguyên

Xét:

~~~text
i = n
while i > 0:
    work()
    i = floor(i / 2)
~~~

Với \(n>0\), phép chia nguyên vẫn làm \(i\) giảm và cuối cùng đạt 0. Số lần lặp là:

\[
\lfloor\log_2 n\rfloor+1.
\]

Nhưng nếu thay cập nhật bằng:

~~~text
i = floor(i / 3)
~~~

thì số lần lặp là \(\lfloor\log_3 n\rfloor+1\).

Nếu dùng phép chia thực hoặc làm tròn lên, số bước có thể khác ở các trường hợp biên. Luôn phân tích theo đúng ngữ nghĩa kiểu số của ngôn ngữ đang dùng.

## 37. Trường hợp tốt nhất, xấu nhất và trung bình

Với vòng lặp phụ thuộc dữ liệu, số lần lặp có thể khác giữa các đầu vào cùng kích thước.

Ví dụ tìm kiếm tuyến tính trong mảng:

- Best-case: phần tử ở vị trí đầu.
- Worst-case: phần tử ở cuối hoặc không có.
- Average-case: phụ thuộc phân phối vị trí và xác suất phần tử tồn tại.

Nếu phần tử chắc chắn tồn tại và vị trí đều có xác suất \(1/n\), số lần so sánh kỳ vọng là:

\[
\mathbb E[C]
=\frac1n\sum_{i=1}^{n}i
=\frac{n+1}{2}
=\Theta(n).
\]

Nếu phần tử không tồn tại với xác suất đáng kể, phải thêm trường hợp quét hết mảng theo đúng phân phối.

Average-case không phải trung bình tùy ý của best và worst. Nó được định nghĩa theo một phân phối đầu vào hoặc một mô hình ngẫu nhiên cụ thể.

## 38. Đếm số lần lặp trong thuật toán có nhánh

Xét:

~~~text
for i = 1 to n:
    if A[i] < pivot:
        left_work()
    else:
        right_work()
~~~

Vòng ngoài chạy \(n\) lần. Nếu cả hai nhánh có chi phí hằng số, tổng thời gian là \(\Theta(n)\) bất kể phân phối nhánh.

Nếu một nhánh gọi thuật toán có chi phí phụ thuộc dữ liệu, cần viết tổng theo các lần đi vào nhánh đó.

Ví dụ:

~~~text
for i = 1 to n:
    if condition(i):
        expensive_work(i)
~~~

Gọi \(S\) là tập chỉ số thỏa điều kiện. Tổng:

\[
T(n)=\Theta(n)+\sum_{i\in S}c(i).
\]

Nếu không biết phân bố của \(S\), có thể phân tích worst-case bằng cách cho mọi chỉ số đều thỏa điều kiện, hoặc cần một mô hình để tính kỳ vọng.

## 39. Tối ưu vòng lặp và giữ nguyên mô hình chi phí

Sau khi đếm, có thể tối ưu:

- Loại bỏ phép tính lặp lại không cần thiết.
- Tính trước giá trị bất biến theo vòng ngoài.
- Dùng cấu trúc dữ liệu giúp giảm chi phí mỗi lần lặp.
- Thay tìm kiếm tuyến tính bằng tìm kiếm nhị phân khi điều kiện cho phép.
- Giảm số lần truy cập bộ nhớ hoặc I/O.

Ví dụ:

~~~text
for i = 1 to n:
    for j = 1 to n:
        x = expensive_constant()
        work(i, j, x)
~~~

Nếu expensive_constant() không phụ thuộc \(i,j\) và không có tác dụng phụ, có thể đưa ra ngoài:

~~~text
x = expensive_constant()
for i = 1 to n:
    for j = 1 to n:
        work(i, j, x)
~~~

Số lần gọi hàm giảm từ \(n^2\) xuống 1. Nhưng phải chứng minh phép di chuyển không làm thay đổi ngữ nghĩa, chẳng hạn hàm không đọc trạng thái thay đổi và không có tác dụng phụ.

Độ phức tạp của phần còn lại có thể vẫn là \(\Theta(n^2)\), nhưng hằng số thực tế giảm. Phân tích tiệm cận và đo hiệu năng bổ sung cho nhau.

## 40. Chi phí thân vòng không đồng nhất

Một vòng lặp có thể thực hiện các thao tác khác nhau ở mỗi lượt:

~~~text
for i = 1 to n:
    if i is even:
        cheap_work()
    else:
        expensive_work(i)
~~~

Tổng chi phí:

\[
T(n)=\sum_{i=1}^{n}c_i,
\]

trong đó \(c_i\) là chi phí thực tế ở lượt \(i\).

Nếu \(c_i\le C\) với một hằng số \(C\), tổng là \(O(n)\). Nếu một số lượt có chi phí tăng theo \(i\), cần tính tổng tương ứng.

Khi không thể tính chính xác, có thể chặn:

\[
nc_{\min}\le T(n)\le nc_{\max}
\]

nếu các cận \(c_{\min},c_{\max}\) áp dụng cho mọi lượt. Để suy ra \(\Theta(n)\), cần cận dưới và trên đều là hằng số dương.

## 41. Kiểm tra một công thức tổng bằng quy nạp

Ví dụ cần chứng minh:

\[
1+2+\cdots+n=\frac{n(n+1)}2.
\]

**Cơ sở:** với \(n=1\), hai vế đều bằng 1.

**Giả thiết quy nạp:** giả sử:

\[
1+\cdots+n=\frac{n(n+1)}2.
\]

**Bước quy nạp:**

\[
\begin{aligned}
1+\cdots+n+(n+1)
&=\frac{n(n+1)}2+(n+1)\\
&=\frac{(n+1)(n+2)}2.
\end{aligned}
\]

Đây chính là công thức cho \(n+1\). Vậy công thức đúng với mọi \(n\ge1\).

Quy nạp phù hợp để chứng minh công thức đếm đã suy ra từ vòng lặp. Ví dụ nhỏ có thể kiểm tra cơ sở, nhưng bước quy nạp mới tạo ra chứng minh tổng quát.

## 42. Dùng tích phân để chặn tổng

Với một hàm không âm, đơn điệu tăng \(f(i)\), tổng có thể được chặn bằng tích phân:

\[
\int_0^n f(x)\,dx
\le
\sum_{i=1}^{n}f(i)
\le
\int_1^{n+1}f(x)\,dx.
\]

Ví dụ:

\[
\sum_{i=1}^{n}i^p
\]

với \(p\ge0\) có bậc:

\[
\Theta(n^{p+1}).
\]

Với \(f(x)=1/x\), tích phân cho:

\[
\sum_{i=1}^{n}\frac1i=\Theta(\log n).
\]

Phương pháp này hữu ích khi không có công thức tổng chính xác hoặc khi cần cận tiệm cận.

## 43. Bảng tổng thường gặp khi đếm vòng lặp

| Dạng tổng | Kết quả tiệm cận |
|---|---|
| \(\sum_{i=1}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}i^p\), \(p\ge0\) cố định | \(\Theta(n^{p+1})\) |
| \(\sum_{i=1}^{n}\log i\) | \(\Theta(n\log n)\) |
| \(\sum_{i=1}^{n}1/i\) | \(\Theta(\log n)\) |
| \(1+2+4+\cdots+2^k\) | \(\Theta(2^k)\) |
| \(\sum_{i=1}^{n}n\) | \(\Theta(n^2)\) |

Khi áp dụng bảng, cần kiểm tra chỉ số bắt đầu, giới hạn cuối và hệ số. Bảng cho bậc tiệm cận, không thay thế phép đếm chính xác khi cần số thao tác cụ thể.

## 44. Phân tích vòng lặp theo kích thước nhiều tham số

Một thuật toán có thể nhận hai kích thước \(n,m\). Ví dụ:

~~~text
for i = 1 to n:
    for j = 1 to m - i:
        work()
~~~

Nếu \(m\ge n\), tổng:

\[
T(n,m)=\sum_{i=1}^{n}(m-i)
=nm-\frac{n(n+1)}2.
\]

Không thể luôn viết \(\Theta(nm)\) nếu \(m\) không lớn hơn \(n\) theo một tỷ lệ thích hợp. Nếu \(m=n\), kết quả là \(\Theta(n^2)\). Nếu \(m\) lớn hơn nhiều so với \(n\), số hạng \(nm\) chi phối. Nếu \(m=n+O(1)\), công thức trở thành \(n^2/2+O(n)\), nên vẫn là \(\Theta(n^2)\).

Giữ các tham số riêng giúp tránh giả định ẩn về quan hệ giữa kích thước.

## 45. Đếm vòng lặp có điều kiện phụ thuộc vào số phần tử còn lại

Xét:

~~~text
remaining = n
while remaining > 0:
    process_one_batch(remaining)
    remaining = floor(remaining / 2)
~~~

Vòng ngoài chạy \(\Theta(\log n)\) lần. Nhưng tổng chi phí còn phụ thuộc process_one_batch.

Nếu mỗi lượt xử lý toàn bộ số phần tử còn lại, tổng số phần tử xử lý là:

\[
n+\frac n2+\frac n4+\cdots<2n,
\]

nên tổng là \(O(n)\).

Nếu mỗi lượt chỉ thực hiện một thao tác hằng số, tổng là \(\Theta(\log n)\).

Vì vậy số lần lặp của vòng ngoài không đủ để kết luận tổng thời gian. Phải nhân hoặc cộng với chi phí của thân vòng theo từng lượt.

## 46. Cấu trúc vòng lặp không đủ để suy ra chi phí thực tế

Ngay cả khi số lần thực hiện thân vòng đã biết, thời gian thực tế còn phụ thuộc chi phí mỗi thao tác:

- Truy cập mảng tuần tự có thể tận dụng cache.
- Truy cập con trỏ ngẫu nhiên có thể gây cache miss.
- Một thao tác có thể đọc dữ liệu từ đĩa.
- Một lời gọi có thể cấp phát bộ nhớ hoặc chờ mạng.
- Một vòng lặp có thể vector hóa hoặc được trình biên dịch tối ưu.

Mô hình RAM thường xem một số thao tác cơ bản có chi phí hằng số. Đây là một trừu tượng hữu ích, không phải mô tả đầy đủ mọi hệ thống.

Khi hiệu năng thực tế quan trọng, kết hợp phép đếm thao tác với đo thời gian, bộ nhớ và I/O.

## 47. Checklist phân tích một vòng lặp phụ thuộc

Trước khi kết luận độ phức tạp, hãy kiểm tra:

- Biến điều khiển bắt đầu ở đâu?
- Điều kiện tiếp tục là gì?
- Biến được cập nhật trước hay sau thân vòng?
- Bước tăng/giảm là hằng số, tỷ lệ hay phụ thuộc dữ liệu?
- Có break, continue, return hoặc ngoại lệ không?
- Vòng trong phụ thuộc biến nào của vòng ngoài?
- Chi phí thân vòng có hằng số không?
- Có gọi hàm khác hoặc truy cập I/O không?
- Vòng có chắc chắn kết thúc không?
- Đang xét best-case, worst-case, average-case hay expected?
- Kích thước đầu vào có một hay nhiều tham số?
- Ví dụ nhỏ đã kiểm tra các trường hợp biên chưa?
- Công thức tổng đã được chứng minh chưa?

## 48. Những lỗi thường gặp

- **Nhân số vòng lặp một cách máy móc:** chỉ đúng khi số lần vòng trong không thay đổi theo lượt ngoài hoặc khi phép nhân vẫn tạo được cận thích hợp.
- **Đếm số tầng thay cho số lần chạy:** hai vòng có thể là \(n^2\), \(n\log n\), hoặc bậc khác.
- **Bỏ qua điều kiện dừng:** vòng while có thể không kết thúc nếu cập nhật không tiến triển.
- **Quên phép chia nguyên:** làm tròn có thể khiến biến không đổi và tạo vòng vô hạn.
- **Bỏ qua break:** số lần chạy phụ thuộc dữ liệu hoặc vị trí dừng.
- **Coi lời gọi hàm là hằng số:** thân hàm có thể có chi phí phụ thuộc kích thước.
- **Nhầm số lần kiểm tra điều kiện với số lần chạy thân:** chúng thường chênh một đơn vị.
- **Dùng ví dụ nhỏ làm chứng minh:** kiểm tra hữu hạn không chứng minh công thức cho mọi \(n\).
- **Bỏ qua trường hợp \(n=0\):** vòng có thể không chạy hoặc công thức chỉ đúng với miền dương.
- **Không phân biệt các tham số:** \(\Theta(nm)\) có thể sai nếu có quan hệ đặc biệt giữa \(n\) và \(m\).
- **Cộng các chi phí không cùng đơn vị:** số phép toán, thời gian và I/O cần mô hình riêng.
- **Chỉ dùng Big-O:** muốn kết luận \(\Theta\) cần cả cận trên và cận dưới.
- **Không xác định phân phối average-case:** trung bình phải gắn với mô hình đầu vào cụ thể.

## 49. Tự kiểm tra

**Câu 1.** Vòng lặp 'for i = 1 to n' có thân chạy bao nhiêu lần?

**Đáp án:** \(n\) lần với \(n\ge1\), nếu cận trên được tính bao gồm.

**Câu 2.** Tổng số lần chạy của hai vòng 'i = 1..n', 'j = 1..i' là bao nhiêu?

**Đáp án:** \(\sum_{i=1}^{n}i=n(n+1)/2\), thuộc \(\Theta(n^2)\).

**Câu 3.** Vì sao hai vòng lặp lồng nhau có thể chỉ tốn \(\Theta(n\log n)\)?

**Đáp án:** Nếu vòng trong chạy \(\Theta(\log n)\) lần cho mỗi lượt vòng ngoài và vòng ngoài chạy \(n\) lần, tổng là \(\Theta(n\log n)\).

**Câu 4.** Vòng 'while i <= n: i = 2*i' chạy bao nhiêu lần khi bắt đầu từ \(i=1\)?

**Đáp án:** \(\lfloor\log_2 n\rfloor+1\) lần với \(n\ge1\), thuộc \(\Theta(\log n)\).

**Câu 5.** Tổng \(\sum_{i=1}^{n}1/i\) có bậc nào?

**Đáp án:** \(\Theta(\log n)\), gọi là tổng điều hòa.

**Câu 6.** Ví dụ nhỏ có đủ chứng minh một công thức đếm vòng lặp không?

**Đáp án:** Không. Ví dụ giúp kiểm tra và phát hiện lỗi; cần công thức tổng, quy nạp hoặc cận toán học để chứng minh tổng quát.

**Câu 7.** Vì sao phải phân tích chi phí thân vòng?

**Đáp án:** Vì một lời gọi hàm hoặc thao tác bên trong có thể có chi phí phụ thuộc kích thước; số lần lặp không đại diện toàn bộ thời gian.

**Câu 8.** Làm thế nào kiểm tra một vòng while có kết thúc?

**Đáp án:** Có thể tìm hàm biến thiên không âm giảm nghiêm ngặt mỗi lượt, hoặc một lập luận khác chứng minh điều kiện dừng đạt được.

## Kết luận

Đếm vòng lặp phụ thuộc đòi hỏi mô tả đúng miền giá trị của từng biến và cộng số lần thực hiện thân vòng theo các lượt của vòng ngoài. Khi cận vòng trong thay đổi, tổng có thể là cấp số cộng, tổng bình phương, tổng điều hòa hoặc cấp số nhân; số tầng lồng nhau không đủ để suy ra độ phức tạp. Với vòng while, phải kiểm tra biến có tiến triển và vòng có kết thúc. Ví dụ nhỏ giúp phát hiện lỗi chỉ số, điều kiện dừng và phép làm tròn, nhưng chứng minh tổng quát cần công thức tổng, cận hoặc quy nạp. Cuối cùng, hãy phân biệt số lần lặp với chi phí mỗi lần, xác định worst-case hay average-case và kết hợp phép đếm với đo thời gian, bộ nhớ và I/O khi đánh giá triển khai thực tế.
