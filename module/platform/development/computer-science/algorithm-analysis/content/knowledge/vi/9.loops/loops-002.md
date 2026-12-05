# Vòng lặp nối tiếp và quy tắc cộng chi phí

Khi đọc một chương trình có nhiều vòng lặp, lỗi phân tích thường gặp là thấy nhiều câu lệnh lặp rồi nhân số lần lặp của chúng với nhau. Phép nhân chỉ phù hợp khi một vòng lặp được thực hiện bên trong một vòng lặp khác. Nếu các vòng lặp chạy lần lượt, vòng sau chỉ bắt đầu sau khi vòng trước kết thúc, tổng công việc được tính bằng cách cộng chi phí của từng phần.

Quy tắc này là nền tảng để phân tích chương trình gồm nhiều giai đoạn: đọc dữ liệu, tiền xử lý, duyệt, sắp xếp, tìm kiếm và xuất kết quả. Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta dùng nó để xây dựng hàm thời gian từ cấu trúc điều khiển, rồi biểu diễn kết quả bằng ký pháp tiệm cận. Bài học này giải thích cách đếm vòng lặp nối tiếp, phân biệt cộng với nhân, xử lý giới hạn lặp khác nhau và chi phí phụ thuộc dữ liệu, đồng thời chỉ ra vì sao thời gian, bộ nhớ và I/O cần được phân tích riêng.

## 1. Mô hình chi phí của một đoạn chương trình

Gọi \(n\) là kích thước đầu vào. Ta ký hiệu \(T(n)\) là số bước hoặc thời gian tính toán theo một mô hình đã chọn. Để phân tích vòng lặp, trước hết cần xác định:

- Vòng lặp chạy bao nhiêu lượt.
- Thân vòng lặp thực hiện bao nhiêu công việc trong mỗi lượt.
- Chi phí kiểm tra điều kiện, cập nhật biến đếm và điều khiển vòng lặp.
- Các lời gọi hàm hoặc thao tác dữ liệu nằm trong thân vòng lặp có chi phí phụ thuộc đầu vào hay không.

Trong mô hình phép toán cơ bản, một phép gán, so sánh hoặc phép toán số học trên từ máy có thể được tính là \(O(1)\). Đây là một giả định mô hình, không phải quy luật cho mọi kiểu dữ liệu. So sánh hai chuỗi dài \(L\) có thể tốn \(O(L)\); đọc một khối từ đĩa có chi phí khác hẳn phép cộng trong RAM.

Khi chỉ cần bậc tiệm cận, ta thường bỏ qua các chi phí hằng số cố định, nhưng vẫn phải đếm đúng số lần thực hiện những thao tác phụ thuộc \(n\).

## 2. Quy tắc cộng cho các đoạn nối tiếp

Giả sử chương trình thực hiện đoạn A rồi đến đoạn B. Nếu chi phí của chúng lần lượt là \(T_A(n)\) và \(T_B(n)\), tổng chi phí là:

\[
T(n)=T_A(n)+T_B(n)+O(1),
\]

trong đó \(O(1)\) có thể đại diện cho chi phí chuyển điều khiển hoặc khởi tạo cố định.

Nếu có một số cố định \(k\) đoạn nối tiếp:

\[
T(n)=\sum_{i=1}^{k}T_i(n)+O(1).
\]

Đây là quy tắc cộng chi phí. Các đoạn đều phải chạy, nên tổng số bước là tổng số bước của từng đoạn.

### 2.1. Ví dụ hai vòng lặp nối tiếp

~~~text
for i = 0 to n - 1:
    processA(i)

for j = 0 to n - 1:
    processB(j)
~~~

Giả sử mỗi lần gọi processA và processB có chi phí hằng số. Vòng thứ nhất chạy \(n\) lần, nên có chi phí \(\Theta(n)\). Vòng thứ hai cũng chạy \(n\) lần, nên có chi phí \(\Theta(n)\).

Tổng thời gian:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(2n)=\Theta(n).
\]

Hai vòng lặp không tạo ra \(n^2\) lượt. Chương trình thực hiện một lượt quét thứ nhất, sau đó một lượt quét thứ hai; tổng số lượt của hai vòng là \(2n\).

### 2.2. Ví dụ các vòng lặp có giới hạn khác nhau

~~~text
for i = 0 to n - 1:
    readItem(i)

for j = 0 to m - 1:
    validateItem(j)
~~~

Nếu mỗi thân vòng lặp có chi phí hằng số:

\[
T(n,m)=\Theta(n)+\Theta(m)=\Theta(n+m).
\]

Giữ hai tham số \(n,m\) riêng biệt giúp mô tả chính xác khi số phần tử cần đọc khác số phần tử cần kiểm tra. Nếu đặt \(n=m\), ta có \(\Theta(2n)=\Theta(n)\). Nếu chỉ biết \(n,m\ge0\), cũng có thể dùng \(O(\max(n,m))\) vì:

\[
\max(n,m)\le n+m\le2\max(n,m),
\]

trừ trường hợp cả hai bằng 0, vốn không ảnh hưởng đến hành vi tiệm cận khi kích thước tăng. Tuy nhiên, \(n+m\) thường giữ được thông tin về hai quy mô đầu vào rõ hơn.

## 3. Vì sao cộng các cận cùng bậc vẫn giữ nguyên bậc

Với một số cố định \(k\) và các hàm không âm:

\[
T_i(n)=O(f(n))\quad\text{cho mọi }i=1,\ldots,k,
\]

thì:

\[
\sum_{i=1}^{k}T_i(n)=O(kf(n))=O(f(n)).
\]

Vì \(k\) là hằng số, hệ số \(k\) bị hấp thụ trong ký pháp Big O. Nếu ít nhất một thành phần có cận dưới \(\Omega(f(n))\) và tổng các thành phần không âm, tổng cũng có cận dưới đó; trong trường hợp này tổng có thể là \(\Theta(f(n))\).

Ví dụ:

\[
T(n)=4n+7n+12=11n+12=\Theta(n).
\]

Tương tự:

\[
T(n)=n^2+3n\log n+5n=\Theta(n^2),
\]

vì thành phần bậc hai chi phối các thành phần còn lại.

Không nên dùng quy tắc “bỏ tất cả trừ số hạng lớn nhất” khi các số hạng có thể âm và triệt tiêu nhau. Chi phí thực thi không âm, nhưng các biểu thức đại số trung gian có thể chứa phép trừ; hãy rút gọn trước khi kết luận.

## 4. Phân biệt vòng lặp nối tiếp và vòng lặp lồng nhau

Hai vòng lặp nối tiếp:

~~~text
for i = 0 to n - 1:
    workA(i)

for j = 0 to n - 1:
    workB(j)
~~~

có tổng số lượt thân vòng lặp là \(n+n=2n\), nên thời gian là \(\Theta(n)\) nếu mỗi lượt có chi phí hằng số.

Hai vòng lặp lồng nhau:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        work(i, j)
~~~

có \(n\) lượt ở vòng ngoài và \(n\) lượt vòng trong cho mỗi lượt ngoài. Tổng số lượt thân trong là:

\[
\sum_{i=0}^{n-1}n=n\cdot n=n^2.
\]

Thời gian là \(\Theta(n^2)\) nếu work có chi phí hằng số.

Điểm phân biệt không nằm ở việc có bao nhiêu từ khóa lặp, mà ở quan hệ điều khiển: vòng trong có được thực hiện lại cho từng lượt của vòng ngoài hay chỉ chạy một lần sau khi vòng trước hoàn tất?

## 5. Cộng chi phí của các vòng lặp có bậc khác nhau

Xét chương trình:

~~~text
for i = 0 to n - 1:
    scan(i)

for j = 0 to n - 1:
    for k = 0 to n - 1:
        compare(j, k)
~~~

Vòng thứ nhất có chi phí \(\Theta(n)\). Cụm vòng lặp lồng nhau có chi phí \(\Theta(n^2)\). Hai cụm chạy nối tiếp, nên:

\[
T(n)=\Theta(n)+\Theta(n^2)=\Theta(n^2).
\]

Với một số hữu hạn các thành phần chi phí không âm, thành phần có bậc tăng trưởng lớn nhất chi phối tổng. Nhưng cần phân tích từng đoạn trước khi áp dụng kết luận này.

Ví dụ khác:

~~~text
for i = 0 to n - 1:
    update(i)

for j = 1 to n:
    x = j
    while x > 1:
        x = floor(x / 2)
~~~

Đoạn đầu có \(\Theta(n)\) lượt. Trong đoạn sau, với mỗi giá trị \(j\), vòng while giảm \(x\) một nửa cho đến khi không lớn hơn 1. Tổng số bước của đoạn sau là:

\[
\sum_{j=1}^{n}\Theta(\log j)=\Theta(n\log n).
\]

Hai đoạn nối tiếp cho:

\[
T(n)=\Theta(n)+\Theta(n\log n)=\Theta(n\log n).
\]

Ở ví dụ này, vòng while nằm trong vòng for thứ hai, nên nó được chạy lại cho mỗi giá trị \(j\). Việc cộng \(\log j\) qua mọi lượt tạo ra tổng \(n\log n\) theo bậc tiệm cận.

## 6. Khi chi phí mỗi lượt không giống nhau

Không phải thân vòng lặp nào cũng có chi phí hằng số. Nếu lượt thứ \(i\) có chi phí \(c_i\), tổng chi phí là:

\[
T(n)=\sum_{i=1}^{n}c_i.
\]

Đây là dạng tổng quát nhất để phân tích một vòng lặp. Số lượt chạy chỉ cho biết có bao nhiêu lần lặp; muốn biết thời gian còn phải tính công việc trong mỗi lượt.

### 6.1. Chi phí tăng theo chỉ số

~~~text
for i = 1 to n:
    process i items
~~~

Nếu lượt \(i\) xử lý \(i\) phần tử và mỗi phần tử tốn thời gian hằng số:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)
=\Theta\left(\frac{n(n+1)}2\right)
=\Theta(n^2).
\]

Vòng lặp ngoài chỉ có \(n\) lượt, nhưng tổng công việc là bậc hai vì mỗi lượt ngày càng đắt.

### 6.2. Chi phí giảm theo chỉ số

~~~text
for i = 1 to n:
    process approximately n / i items
~~~

Nếu số phần tử xử lý là một đại lượng nguyên xấp xỉ \(n/i\), tổng công việc liên hệ với tổng điều hòa:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}\frac ni\right)
=\Theta(nH_n)
=\Theta(n\log n).
\]

Ở đây \(H_n=\sum_{i=1}^{n}1/i=\Theta(\log n)\). Ví dụ cho thấy cần cộng chi phí từng lượt, không chỉ nhân số lượt với chi phí của lượt đầu hoặc lượt cuối.

### 6.3. Chi phí của lời gọi hàm trong thân

~~~text
for i = 0 to n - 1:
    binarySearch(sortedArray, query[i])
~~~

Nếu mỗi lần tìm kiếm nhị phân trên mảng \(n\) phần tử tốn \(O(\log n)\), và có \(n\) truy vấn, tổng thời gian là:

\[
T(n)=n\cdot O(\log n)=O(n\log n).
\]

Ở đây phép nhân xuất hiện vì một thao tác có chi phí \(O(\log n)\) được gọi \(n\) lần. Nếu các truy vấn có độ dài hoặc chi phí khác nhau, cần cộng chi phí thực tế của từng lần gọi.

## 7. Giới hạn vòng lặp phụ thuộc trạng thái

Một vòng lặp sau có thể sử dụng kết quả do vòng trước tạo ra. Khi đó, chi phí vẫn được cộng theo thứ tự thực thi, nhưng hàm chi phí của đoạn sau có thể phụ thuộc vào trạng thái mới.

Ví dụ:

~~~text
for i = 0 to n - 1:
    insertItem(i)

for j = 0 to currentSize - 1:
    inspectItem(j)
~~~

Nếu mỗi lần chèn làm tăng currentSize thêm một phần tử và kích thước ban đầu là \(s\), vòng thứ hai chạy \(s+n\) lượt. Tổng thời gian là:

\[
T(n,s)=T_{\mathrm{insert}}(n)+\Theta(s+n).
\]

Nếu mỗi lần chèn có chi phí hằng số, ta được:

\[
T(n,s)=\Theta(n)+\Theta(s+n)=\Theta(s+n).
\]

Nếu mỗi lần chèn có thể kích hoạt một lần mở rộng mảng và sao chép nhiều phần tử, cần phân tích riêng tổng chi phí chèn, có thể dùng phân tích khấu hao. Không thể giả định mọi lời gọi đều có chi phí hằng số chỉ vì thân vòng lặp trông ngắn.

Một trường hợp khác là vòng lặp thứ hai chạy trên danh sách được tạo ra ở vòng thứ nhất. Khi đó, cần xác định số phần tử sau bước tạo dữ liệu. Nếu vòng đầu tạo \(n^2\) bản ghi và vòng sau duyệt tất cả bản ghi, tổng chi phí có thể là \(\Theta(n^2)\), dù giới hạn vòng sau không viết trực tiếp bằng \(n^2\).

## 8. Vòng lặp có điều kiện dừng sớm

Vòng lặp có break, return hoặc điều kiện phụ thuộc dữ liệu có thể không chạy hết số lượt tối đa. Cần xác định đang xét tốt nhất, xấu nhất, trung bình hay kỳ vọng.

Ví dụ tìm phần tử đầu tiên thỏa mãn điều kiện:

~~~text
for i = 0 to n - 1:
    if matches(A[i]):
        return i
return NOT_FOUND
~~~

Nếu phần tử đầu tiên thỏa mãn, số lượt là 1. Nếu chỉ phần tử cuối cùng thỏa mãn hoặc không có phần tử nào thỏa mãn, số lượt có thể là \(n\). Do đó:

\[
T_{\mathrm{best}}(n)=\Theta(1),\qquad
T_{\mathrm{worst}}(n)=\Theta(n),
\]

giả sử matches có chi phí hằng số.

Nếu xác suất mỗi phần tử độc lập thỏa mãn điều kiện là \(p>0\), số lần kiểm tra kỳ vọng trước khi tìm thấy một phần tử phù hợp có thể được mô hình hóa bằng phân phối hình học, với kỳ vọng không bị chặn bởi \(n\) và được cắt tại \(n\). Khi \(n\) tăng lớn, kỳ vọng số lần kiểm tra tiến gần \(1/p\), nhưng kết luận này phụ thuộc giả định độc lập và xác suất \(p\) cố định. Không được dùng nó cho dữ liệu tùy ý mà chưa có mô hình xác suất.

## 9. Số vòng lặp thay đổi theo dữ liệu

Đối với vòng lặp có điều kiện dừng phụ thuộc giá trị, hãy tìm một thước đo hoặc biểu thức mô tả số lần lặp.

### 9.1. Tăng theo cấp số nhân

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

Sau \(t\) lượt, \(i=2^t\). Vòng lặp dừng khi \(2^t\ge n\), do đó số lượt là \(\lceil\log_2 n\rceil\), và thời gian là \(\Theta(\log n)\) nếu thân có chi phí hằng số.

### 9.2. Giảm theo cấp số nhân

~~~text
while n > 1:
    n = floor(n / 2)
~~~

Mỗi lượt giảm kích thước còn xấp xỉ một nửa. Số lượt là \(\Theta(\log n)\). Nếu mỗi lượt có chi phí không hằng số, phải nhân hoặc cộng thêm theo đúng chi phí đó.

### 9.3. Hai vòng while nối tiếp

~~~text
i = 1
while i < n:
    i = 2 * i

j = n
while j > 1:
    j = floor(j / 2)
~~~

Vòng đầu có \(\Theta(\log n)\) lượt; vòng sau cũng có \(\Theta(\log n)\) lượt. Vì chúng nối tiếp:

\[
T(n)=\Theta(\log n)+\Theta(\log n)=\Theta(\log n).
\]

Không phải \(\Theta((\log n)^2)\), vì vòng thứ hai không chạy bên trong vòng thứ nhất.

## 10. Nhiều đoạn nối tiếp với số đoạn phụ thuộc \(n\)

Quy tắc “tổng hữu hạn các hàm cùng bậc vẫn giữ nguyên bậc” áp dụng trực tiếp khi số đoạn là một hằng số. Nếu số đoạn tăng theo \(n\), phải giữ số hạng tổng hoặc đưa số đoạn vào phép tính.

Ví dụ, nếu có \(n\) giai đoạn, mỗi giai đoạn tốn \(O(n)\), tổng chi phí là:

\[
T(n)=\sum_{i=1}^{n}O(n)=O(n^2).
\]

Nếu có \(k(n)\) giai đoạn, mỗi giai đoạn có chi phí \(f(n)\), thì:

\[
T(n)=O(k(n)f(n)).
\]

Ví dụ, \(n\) lần quét dữ liệu, mỗi lần quét \(n\) phần tử, có tổng chi phí \(O(n^2)\). Dù các lượt quét diễn ra nối tiếp, số lượt quét cũng là một đại lượng tăng theo \(n\), nên không thể hấp thụ nó như một hằng số.

## 11. Quy tắc cộng cho thời gian, bộ nhớ và I/O

Không nên áp dụng cùng một phép cộng cho mọi loại tài nguyên mà không xét cách sử dụng tài nguyên đó.

### 11.1. Thời gian

Với các đoạn nối tiếp, thời gian thực hiện cộng lại:

\[
T_{\mathrm{total}}(n)=T_1(n)+T_2(n)+\cdots+T_k(n).
\]

Đây là quy tắc cộng trực tiếp cho thời gian tính toán, giả sử mọi đoạn đều được thực hiện.

### 11.2. Bộ nhớ cực đại

Bộ nhớ cực đại phụ thuộc vào vùng nhớ nào còn tồn tại đồng thời. Nếu đoạn A cấp phát một vùng nhớ rồi giải phóng trước khi đoạn B cấp phát vùng khác, bộ nhớ phụ cực đại có thể là:

\[
S_{\mathrm{peak}}(n)=\max(S_A(n),S_B(n)).
\]

Nếu vùng nhớ của A vẫn được giữ khi B chạy, tổng bộ nhớ đồng thời có thể là:

\[
S_{\mathrm{peak}}(n)=S_A(n)+S_B(n).
\]

Do đó, thời gian của các đoạn nối tiếp thường cộng, còn bộ nhớ cực đại cần xét vòng đời cấp phát và giải phóng.

### 11.3. I/O và truyền dữ liệu

Nếu cả hai giai đoạn đều đọc hoặc ghi dữ liệu, tổng lượng byte truyền và tổng số lần truy cập thường được cộng:

\[
Q_{\mathrm{total}}(n)=Q_A(n)+Q_B(n).
\]

Tổng thời gian I/O còn phụ thuộc việc truy cập tuần tự hay ngẫu nhiên, cache, băng thông và khả năng chồng lấp I/O với tính toán. Nếu hai giai đoạn chạy tuần tự, thời gian chờ của chúng cộng lại; nếu hệ thống có thể thực hiện bất đồng bộ hoặc song song, mô hình cần thể hiện phần chồng lấp.

## 12. Kết hợp vòng lặp với nhánh điều kiện

Nếu chương trình chỉ thực hiện một trong hai nhánh:

~~~text
if condition:
    loopA()
else:
    loopB()
~~~

thời gian của một lần chạy là chi phí của nhánh được chọn cộng chi phí kiểm tra điều kiện. Với phân tích xấu nhất:

\[
T_{\mathrm{worst}}(n)
=O(\max(T_A(n),T_B(n))).
\]

Ta không cộng \(T_A+T_B\) vì hai nhánh không cùng chạy trong một lần thực thi. Với phân tích trung bình, cần xác suất chọn mỗi nhánh:

\[
T_{\mathrm{avg}}(n)
=p(n)T_A(n)+(1-p(n))T_B(n)+O(1).
\]

Nếu một nhánh chứa hai vòng lặp nối tiếp, chi phí trong nhánh đó vẫn là tổng chi phí của hai vòng. Cần phân biệt cấu trúc lựa chọn nhánh với cấu trúc thực hiện nối tiếp.

## 13. Quy trình phân tích một chương trình có nhiều vòng lặp

Khi đọc mã nguồn hoặc mã giả, hãy thực hiện lần lượt:

1. Chia chương trình thành các đoạn thực thi nối tiếp, nhánh lựa chọn và khối lồng nhau.
2. Với mỗi vòng lặp, xác định giới hạn, số lượt tối đa và điều kiện dừng sớm.
3. Xác định chi phí thân vòng lặp; nếu có lời gọi hàm, dùng chi phí của hàm đó.
4. Nếu chi phí mỗi lượt thay đổi, viết tổng \(\sum_i c_i\) thay vì giả định một chi phí cố định.
5. Với vòng lặp lồng nhau, tính số lượt của vòng trong cho từng lượt ngoài.
6. Với các đoạn nối tiếp, cộng hàm chi phí.
7. Nếu số đoạn phụ thuộc \(n\), giữ tham số số đoạn trong tổng.
8. Rút gọn tổng bằng các công thức tổng hoặc quan hệ tiệm cận phù hợp.
9. Ghi rõ đang xét trường hợp tốt nhất, xấu nhất, trung bình hay kỳ vọng nếu số lượt phụ thuộc dữ liệu hoặc ngẫu nhiên.
10. Phân tích riêng bộ nhớ cực đại và I/O nếu chúng là tài nguyên quan trọng.

## 14. Ví dụ tổng hợp

Xét chương trình:

~~~text
for i = 0 to n - 1:
    read(A[i])

for i = 0 to n - 1:
    for j = 0 to i:
        compare(A[i], A[j])

for i = 0 to n - 1:
    write(A[i])
~~~

Giả sử mỗi lần đọc, so sánh hoặc ghi có chi phí hằng số trong mô hình đang dùng.

**Giai đoạn 1:** đọc mảng có \(n\) phần tử, nên chi phí \(\Theta(n)\).

**Giai đoạn 2:** vòng lặp ngoài chạy \(n\) lượt; với chỉ số \(i\), vòng trong chạy \(i+1\) lượt. Tổng số lần so sánh là:

\[
\sum_{i=0}^{n-1}(i+1)
=1+2+\cdots+n
=\frac{n(n+1)}2
=\Theta(n^2).
\]

**Giai đoạn 3:** ghi \(n\) phần tử, nên chi phí \(\Theta(n)\).

Ba giai đoạn nối tiếp, vì vậy:

\[
T(n)=\Theta(n)+\Theta(n^2)+\Theta(n)
=\Theta(n^2).
\]

Kết quả không phải \(\Theta(n^3)\). Chỉ giai đoạn giữa có hai vòng lặp lồng nhau; hai giai đoạn đọc và ghi chạy một lần bên ngoài khối đó.

Nếu dữ liệu nằm trên đĩa, cần tính thêm số khối đọc và ghi. Nếu compare là so sánh chuỗi dài tối đa \(L\), chi phí giai đoạn giữa có thể lên đến \(O(n^2L)\) trong trường hợp xấu nhất. Mô hình phép toán hằng số chỉ phù hợp khi mỗi khóa có chi phí so sánh hằng số.

## 15. Những lỗi thường gặp

- **Nhân số lượt của hai vòng lặp nối tiếp.** Chỉ nhân khi một vòng lặp chạy bên trong vòng khác; các đoạn nối tiếp có chi phí cộng.
- **Coi mọi thân vòng lặp có chi phí hằng số.** Lời gọi hàm, so sánh chuỗi hoặc thao tác cấu trúc dữ liệu có thể phụ thuộc kích thước.
- **Chỉ đếm vòng ngoài.** Vòng trong có thể chạy số lượt khác nhau theo chỉ số ngoài; cần tính tổng.
- **Bỏ qua chi phí kiểm tra và cập nhật.** Những chi phí này thường không đổi bậc nhưng cần được tính khi lập công thức chính xác.
- **Áp dụng quy tắc số hạng lớn nhất cho số đoạn tăng theo \(n\).** Số lượng đoạn không còn là hằng số; phải tính tổng.
- **Cộng chi phí của cả hai nhánh if-else.** Một lần chạy chỉ thực hiện một nhánh; phân tích xấu nhất lấy nhánh đắt hơn.
- **Nhầm thời gian với bộ nhớ cực đại.** Thời gian nối tiếp cộng, nhưng bộ nhớ phụ thuộc vùng nhớ có tồn tại đồng thời hay không.
- **Bỏ qua I/O.** Hai lượt quét tệp có thể tốn thời gian đáng kể dù số phép toán CPU chỉ tuyến tính.
- **Không nêu loại trường hợp.** Vòng lặp có dừng sớm hoặc phụ thuộc dữ liệu có thể có chi phí tốt nhất, xấu nhất và trung bình khác nhau.

## 16. Tự kiểm tra

**Câu 1.** Hai vòng lặp nối tiếp, mỗi vòng chạy \(n\) lần và thân có chi phí hằng số. Tổng thời gian có bậc nào?

**Đáp án:** \(\Theta(n)+\Theta(n)=\Theta(n)\), không phải \(\Theta(n^2)\).

**Câu 2.** Hai vòng lặp lồng nhau, mỗi vòng chạy \(n\) lần và thân trong có chi phí hằng số. Tổng thời gian có bậc nào?

**Đáp án:** \(\Theta(n^2)\), vì thân trong chạy \(n\) lần cho mỗi một trong \(n\) lượt ngoài.

**Câu 3.** Một vòng lặp có \(n\) lượt, lượt thứ \(i\) tốn \(\Theta(i)\). Tổng chi phí là bao nhiêu?

**Đáp án:** \(\Theta(\sum_{i=1}^{n}i)=\Theta(n^2)\).

**Câu 4.** Một đoạn có chi phí \(\Theta(n)\), đoạn tiếp theo có chi phí \(\Theta(n^2)\). Tổng thời gian nối tiếp là bao nhiêu?

**Đáp án:** \(\Theta(n+n^2)=\Theta(n^2)\).

**Câu 5.** Nếu hai nhánh if-else lần lượt có chi phí \(T_A(n)\) và \(T_B(n)\), thời gian xấu nhất được tính thế nào?

**Đáp án:** \(O(\max(T_A(n),T_B(n)))\), cộng thêm chi phí kiểm tra điều kiện. Hai nhánh không cùng chạy trong một lần thực thi.

**Câu 6.** Vì sao bộ nhớ cực đại của hai đoạn nối tiếp không nhất thiết bằng tổng bộ nhớ của cả hai?

**Đáp án:** Nếu vùng nhớ của đoạn trước được giải phóng trước khi đoạn sau cấp phát, chúng không tồn tại đồng thời; bộ nhớ cực đại có thể là giá trị lớn hơn trong hai mức sử dụng.

---

Khi phân tích nhiều vòng lặp, hãy đọc đúng quan hệ điều khiển trước khi tính toán. Các đoạn nối tiếp tạo thành tổng chi phí; các vòng lặp lồng nhau tạo ra tổng lặp theo từng lượt ngoài; nhánh điều kiện chỉ thực hiện một đường đi trong mỗi lần chạy. Sau khi xác định chi phí của từng phần, mới rút gọn bằng ký pháp tiệm cận. Cách làm này giúp tránh nhầm lẫn giữa cộng và nhân, đồng thời tạo nền tảng để phân tích bộ nhớ, I/O và các chương trình có nhiều giai đoạn.
