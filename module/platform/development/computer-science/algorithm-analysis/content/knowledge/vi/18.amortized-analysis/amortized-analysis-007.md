# Mảng động tăng theo cấp số nhân và chi phí sao chép tích lũy

Mảng động (*dynamic array*) cung cấp một dãy phần tử có thể tăng kích thước khi chương trình thêm dữ liệu. Khác với mảng có dung lượng cố định, mảng động quản lý hai đại lượng riêng: **kích thước logic** là số phần tử đang có và **dung lượng** là số ô đã cấp phát. Khi kích thước đạt dung lượng, cấu trúc phải cấp phát vùng nhớ lớn hơn và chuyển các phần tử cũ sang vùng mới.

Nếu mỗi lần thêm một phần tử chỉ cần ghi phần tử đó vào ô trống tiếp theo thì thao tác có chi phí hằng số. Nhưng tại thời điểm hết dung lượng, một lần thêm có thể phải sao chép toàn bộ phần tử hiện có. Vì vậy, có những lần thêm tốn \(\Theta(n)\), dù chi phí trung bình trên cả một chuỗi thao tác chỉ là hằng số.

Chiến lược phổ biến là tăng dung lượng theo cấp số nhân, chẳng hạn nhân đôi: 1, 2, 4, 8, 16, ... Nhờ khoảng cách giữa các lần mở rộng tăng dần, tổng số phần tử phải sao chép sau n lần thêm chỉ là O(n), không phải O(n²). Phân tích này là một ví dụ quan trọng của **phân tích khấu hao**: ta đánh giá tổng chi phí của một chuỗi thao tác và phân bổ chi phí mở rộng đắt đỏ cho nhiều thao tác thêm rẻ hơn.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Phân tích khấu hao** và tập trung vào mảng động tăng theo cấp số nhân, tổng chi phí sao chép, chi phí khấu hao trên mỗi lần thêm và đánh đổi giữa thời gian với bộ nhớ.

Sau bài học, bạn có thể:

- Phân biệt kích thước logic và dung lượng đã cấp phát của mảng động.
- Mô tả thao tác thêm phần tử và thời điểm cần mở rộng vùng nhớ.
- Tính tổng số phần tử được sao chép khi dung lượng tăng theo hệ số cố định lớn hơn 1.
- Chứng minh tổng chi phí của n lần thêm là O(n) và chi phí khấu hao mỗi lần thêm là O(1).
- Phân biệt chi phí khấu hao với chi phí trung bình xác suất và chi phí xấu nhất của một thao tác riêng lẻ.
- Dùng phương pháp tổng hợp, phương pháp kế toán và phương pháp thế năng để phân tích.
- So sánh các hệ số tăng dung lượng và đánh giá lượng bộ nhớ dư.
- Nhận biết tác động của sao chép phần tử đắt, thao tác thêm theo lô và chính sách thu nhỏ dung lượng.
- Thiết kế phép đo thực nghiệm để quan sát chi phí sao chép tích lũy.

## 1. Hai đại lượng của mảng động

Mảng động thường lưu dữ liệu trong một vùng nhớ liên tục. Cấu trúc cần theo dõi ít nhất hai giá trị:

- **size**: số phần tử logic hiện có.
- **capacity**: số phần tử tối đa có thể chứa trước khi phải cấp phát vùng nhớ lớn hơn.

Luôn có:

\[
0\leq size\leq capacity
\]

Ví dụ, một mảng có size = 5 và capacity = 8 đang chứa năm phần tử nhưng có chỗ cho ba phần tử tiếp theo mà chưa cần mở rộng.

    data = [A, B, C, D, E, _, _, _]
    size = 5
    capacity = 8

Các ô chưa dùng không thuộc dãy phần tử logic. Khi duyệt mảng, chương trình chỉ xử lý các vị trí từ 0 đến size-1.

### 1.1. Mảng tĩnh và mảng động

Mảng tĩnh có dung lượng được xác định trước. Truy cập theo chỉ số thường là O(1), nhưng nếu cần nhiều phần tử hơn dung lượng ban đầu thì phải tạo cấu trúc khác hoặc báo lỗi.

Mảng động giữ giao diện gần giống mảng thông thường nhưng tự mở rộng khi đầy. Nó thường duy trì vùng nhớ liên tục để hỗ trợ truy cập chỉ số O(1), vì vậy mở rộng có thể cần cấp phát một vùng mới và sao chép dữ liệu.

### 1.2. Vì sao không cấp phát đúng một ô mỗi lần?

Một phương án đơn giản là mỗi khi thêm phần tử, cấp phát một vùng mới lớn hơn đúng một ô, sao chép toàn bộ dữ liệu cũ rồi thêm phần tử mới.

Sau n lần thêm, số phần tử sao chép là:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}2
\]

Tổng chi phí là \(\Theta(n^2)\). Mỗi lần thêm đều có thể phải sao chép gần như toàn bộ dữ liệu hiện có, nên cách này không hiệu quả.

Tăng dung lượng theo cấp số nhân giải quyết vấn đề bằng cách để các lần mở rộng cách xa nhau hơn khi mảng lớn dần.

## 2. Thao tác append và mở rộng dung lượng

Giả sử mảng động có size = n và capacity = C. Thao tác append(x) thêm x vào cuối dãy.

Nếu \(n<C\), còn ít nhất một ô trống. Ta ghi x vào vị trí n và tăng size lên một:

    function append(x):
        if size < capacity:
            data[size] = x
            size = size + 1
            return

Nếu \(n=C\), mảng đã đầy. Ta cần:

1. Chọn dung lượng mới lớn hơn C.
2. Cấp phát vùng nhớ mới.
3. Sao chép C phần tử hiện có.
4. Ghi x vào vị trí C.
5. Cập nhật con trỏ vùng nhớ, size và capacity.
6. Giải phóng vùng cũ khi cơ chế quản lý bộ nhớ yêu cầu.

Mã giả:

    function append(x):
        if size == capacity:
            new_capacity = choose_larger_capacity(capacity)
            new_data = allocate(new_capacity)

            for i = 0 to size - 1:
                new_data[i] = data[i]

            data = new_data
            capacity = new_capacity

        data[size] = x
        size = size + 1

Trong mô hình phân tích cơ bản, sao chép một phần tử và ghi một phần tử mới có chi phí hằng số. Nếu mảng đầy với C phần tử, một lần append gây ra C lần sao chép và một lần ghi mới, nên chi phí của lần đó là \(\Theta(C)\).

### 2.1. Chi phí thực tế của một lần append

Có hai loại thao tác:

| Trạng thái trước append | Công việc chính | Chi phí |
|---|---|---:|
| Còn ô trống | Ghi phần tử mới, tăng size | \(\Theta(1)\) |
| Đã đầy | Cấp phát, sao chép C phần tử, ghi phần tử mới | \(\Theta(C)\) |

Vì vậy, phát biểu “append luôn là O(1)” là không chính xác nếu nói về chi phí xấu nhất của từng thao tác riêng lẻ. Phát biểu đúng là append có **chi phí khấu hao O(1)** khi dung lượng tăng theo cấp số nhân và xét một chuỗi thao tác phù hợp.

### 2.2. Bất biến của cấu trúc

Sau mỗi thao tác append thành công:

- size tăng đúng một.
- Mọi phần tử cũ vẫn giữ nguyên thứ tự.
- Phần tử mới nằm tại chỉ số size cũ.
- \(size\leq capacity\).
- Dữ liệu logic không bị mất khi vùng nhớ được mở rộng.

Các điều kiện này vừa mô tả tính đúng đắn của thao tác vừa giúp xác định chính xác số phần tử cần sao chép: chỉ có size phần tử logic, không phải toàn bộ dung lượng chưa dùng.

## 3. Tăng dung lượng theo cấp số nhân

Chọn một hệ số tăng trưởng \(g>1\). Khi mảng đầy với dung lượng C, dung lượng mới xấp xỉ:

\[
C_{\text{new}}=gC
\]

Vì dung lượng phải là số nguyên, cài đặt có thể dùng làm tròn lên hoặc một quy tắc tương đương, đồng thời bảo đảm dung lượng mới lớn hơn dung lượng cũ.

Ví dụ với g = 2 và dung lượng ban đầu 1:

\[
1,2,4,8,16,32,\ldots
\]

Đây là cấp số nhân. Sau mỗi lần mở rộng, số ô trống tăng đáng kể nên phải trải qua nhiều lần append hơn trước lần mở rộng kế tiếp.

### 3.1. Ví dụ với 13 phần tử

Giả sử bắt đầu với capacity = 1 và nhân đôi khi đầy. Khi thêm 13 phần tử, các lần mở rộng có dung lượng:

| Dung lượng trước khi mở rộng | Dung lượng sau khi mở rộng | Số phần tử phải sao chép |
|---:|---:|---:|
| 1 | 2 | 1 |
| 2 | 4 | 2 |
| 4 | 8 | 4 |
| 8 | 16 | 8 |
| Tổng | | 15 |

Ngoài 15 phần tử sao chép, thuật toán ghi 13 phần tử mới. Tổng số đơn vị công việc trong mô hình này là 28.

Nếu cấp phát đúng một ô mỗi lần, cùng 13 lần thêm sẽ sao chép:

\[
0+1+\cdots+12=78
\]

Mảng động tăng gấp đôi chỉ cần 15 lần sao chép trong ví dụ này.

### 3.2. Số lần mở rộng

Sau k lần mở rộng với hệ số g, dung lượng xấp xỉ:

\[
C_k=C_0g^k
\]

Để chứa n phần tử, cần:

\[
C_0g^k\geq n
\]

Suy ra:

\[
k\geq\log_g\left(\frac{n}{C_0}\right)
\]

Do đó, số lần mở rộng là:

\[
O(\log_g n)=O(\log n)
\]

với g là hằng số lớn hơn 1 và dung lượng ban đầu cố định.

Số lần mở rộng tăng rất chậm theo n. Khi kích thước tăng gấp đôi, số lần mở rộng chỉ tăng thêm một lần nếu g = 2.

## 4. Tổng chi phí sao chép bằng cấp số nhân

Giả sử dung lượng bắt đầu ở C0 và tăng theo hệ số g. Các dung lượng cũ phải sao chép tạo thành dãy:

\[
C_0,\ C_0g,\ C_0g^2,\ldots,C_0g^k
\]

Tổng số phần tử được sao chép là tổng các dung lượng cũ tại từng lần mở rộng.

Với cấp số nhân, tổng hữu hạn có công thức:

\[
1+g+g^2+\cdots+g^k
=\frac{g^{k+1}-1}{g-1}
\]

Nhân với C0:

\[
S=C_0\frac{g^{k+1}-1}{g-1}
\]

Vì g là hằng số lớn hơn 1, tổng này tỷ lệ với số hạng lớn nhất:

\[
S=O(C_0g^k)
\]

Mà dung lượng trước lần mở rộng cuối nhỏ hơn n và dung lượng mới chỉ lớn hơn theo một hệ số cố định, nên tổng số phần tử sao chép là O(n).

### 4.1. Chứng minh bằng tổng ngược

Một cách nhìn trực tiếp hơn là gọi \(C_k\) là dung lượng cũ lớn nhất đã phải sao chép. Các dung lượng trước đó nhỏ hơn theo cấp số nhân:

\[
C_k,\frac{C_k}{g},\frac{C_k}{g^2},\ldots
\]

Do đó:

\[
\begin{aligned}
S
&\leq C_k\left(1+\frac1g+\frac1{g^2}+\cdots\right)\\
&=C_k\frac{1}{1-\frac1g}\\
&=C_k\frac{g}{g-1}
\end{aligned}
\]

Vì dung lượng cũ lớn nhất \(C_k\) nhỏ hơn n tại thời điểm phải mở rộng, ta có:

\[
\boxed{S<\frac{g}{g-1}n}
\]

Bất đẳng thức này cho thấy tổng số phần tử sao chép chỉ là O(n) với mọi hệ số g cố định lớn hơn 1.

### 4.2. Trường hợp nhân đôi

Với g = 2:

\[
S<\frac{2}{2-1}n=2n
\]

Vậy sau n lần append, tổng số phần tử cũ phải sao chép nhỏ hơn 2n theo mô hình bắt đầu từ dung lượng hằng số.

Ngoài ra, mỗi lần append ghi một phần tử mới, tổng cộng n lần ghi. Vì vậy:

\[
T(n)\leq n+2n=3n
\]

Bỏ qua các hạng chi phí hằng số khác:

\[
\boxed{T(n)=O(n)}
\]

### 4.3. Cận dưới và kết luận chặt

Mỗi phần tử trong n lần append phải được ghi ít nhất một lần vào mảng. Vì vậy tổng chi phí có cận dưới \(\Omega(n)\).

Kết hợp với cận trên O(n):

\[
\boxed{T(n)=\Theta(n)}
\]

Đây là tổng chi phí của n lần append, không phải chi phí xấu nhất của một lần append.

## 5. Chi phí khấu hao trên mỗi lần append

Chi phí khấu hao (*amortized cost*) phân tích một chuỗi thao tác và tính một mức chi phí trung bình bảo đảm cho mỗi thao tác trong chuỗi. Nó không yêu cầu mọi thao tác riêng lẻ đều có chi phí như nhau.

Với n lần append và tổng chi phí \(\Theta(n)\):

\[
\frac{T(n)}{n}=\Theta(1)
\]

Do đó, chi phí khấu hao của append là:

\[
\boxed{O(1)}
\]

Điều này có nghĩa một chuỗi n lần append có tổng chi phí tuyến tính. Một lần append cụ thể vẫn có thể tốn \(\Theta(n)\) khi phải mở rộng và sao chép mảng.

### 5.1. Không phải mọi lần thêm đều rẻ

Với dung lượng nhân đôi:

- Hầu hết lần thêm chỉ ghi vào ô trống.
- Một số ít lần thêm phải sao chép toàn bộ mảng.
- Số lần đắt đỏ là O(log n).
- Tổng số phần tử sao chép là O(n).

Nếu chỉ quan sát một lần append đúng lúc mảng đầy, ta có thể thấy thời gian tăng theo kích thước hiện tại. Nếu quan sát toàn bộ chuỗi thao tác, chi phí trên mỗi lần thêm được giới hạn bởi một hằng số khấu hao.

### 5.2. Khấu hao không phải kỳ vọng xác suất

Chi phí trung bình xác suất phụ thuộc vào một phân phối xác suất của đầu vào hoặc trạng thái. Ví dụ, ta có thể giả định các giá trị được thêm là ngẫu nhiên và tính thời gian kỳ vọng.

Phân tích khấu hao không cần giả định ngẫu nhiên. Nó chứng minh một cận cho tổng chi phí của mọi chuỗi thao tác hợp lệ theo mô hình đã nêu.

Vì vậy:

- **Worst-case của một append:** có thể là \(\Theta(n)\).
- **Amortized của append:** O(1) trên chuỗi append với tăng trưởng hình học.
- **Expected của append:** là khái niệm khác, cần mô hình xác suất cụ thể.

## 6. Phương pháp tổng hợp (aggregate analysis)

Phương pháp tổng hợp tính trực tiếp tổng chi phí của một chuỗi n thao tác rồi chia cho n để thu được cận khấu hao.

Với mảng động nhân đôi:

1. Có n lần ghi phần tử mới.
2. Các lần mở rộng sao chép dung lượng cũ 1, 2, 4, 8, ...
3. Tổng dung lượng cũ được sao chép nhỏ hơn 2n.
4. Tổng chi phí nhỏ hơn một hằng số nhân n.

Vì vậy:

\[
T(n)<3n
\]

trong mô hình đếm một lần ghi hoặc sao chép một phần tử là một đơn vị.

Chi phí khấu hao trung bình trên mỗi append nhỏ hơn 3 đơn vị theo mô hình này:

\[
\hat c\leq 3
\]

Ký hiệu \(\hat c\) biểu diễn chi phí khấu hao, còn \(c_i\) là chi phí thực tế của thao tác thứ i.

### 6.1. Tại sao không chia chi phí của một lần mở rộng cho số lần mở rộng?

Nếu chỉ lấy tổng chi phí sao chép rồi chia cho số lần mở rộng, ta không thu được chi phí trên mỗi append. Số lần mở rộng chỉ là O(log n), trong khi chuỗi có n thao tác thêm.

Mẫu số phải là số thao tác mà ta đang phân tích, tức n lần append. Khi đó tổng chi phí O(n) cho ra cận khấu hao O(1) mỗi thao tác.

### 6.2. Tổng hợp cho một chuỗi có kích thước bất kỳ

Với g > 1, tổng số phần tử sao chép nhỏ hơn:

\[
\frac{g}{g-1}n
\]

Cộng n lần ghi phần tử mới:

\[
T(n)<\left(1+\frac{g}{g-1}\right)n
\]

Vì g là hằng số, hệ số phía trước n cũng là hằng số. Do đó tổng chi phí vẫn là O(n) và chi phí khấu hao mỗi lần append vẫn O(1).

## 7. Phương pháp kế toán (accounting method)

Phương pháp kế toán gán một khoản phí khấu hao cho mỗi thao tác. Khi một thao tác rẻ hơn khoản phí được gán, phần dư được giữ thành tín dụng để thanh toán cho thao tác đắt trong tương lai.

Với mảng nhân đôi, ta có thể thu 3 đơn vị cho mỗi append:

- 1 đơn vị trả chi phí ghi phần tử mới.
- 2 đơn vị đưa vào quỹ tín dụng để thanh toán các lần sao chép sau này.

Sau n lần append, tổng phí đã thu là 3n. Một đơn vị cho mỗi lần ghi đã dùng n đơn vị; quỹ còn lại có 2n đơn vị để trả cho sao chép.

Theo chứng minh tổng hợp, tổng số phần tử sao chép nhỏ hơn 2n. Vì vậy, quỹ tín dụng luôn đủ để trả chi phí sao chép trong toàn chuỗi.

### 7.1. Ý nghĩa của tín dụng

Tín dụng không phải tiền thật hay bộ nhớ bổ sung. Đây là cách ghi sổ để chứng minh chi phí của những lần mở rộng đã được phân bổ cho các lần append trước đó.

Một thao tác append bình thường không dùng hết khoản phí 3 đơn vị. Phần chưa dùng được tích lũy, rồi thanh toán cho một lần append phải sao chép nhiều phần tử.

### 7.2. Khi hệ số tăng khác 2

Với hệ số g, cận tổng số sao chép nhỏ hơn \(g n/(g-1)\). Có thể chọn một khoản phí hằng số đủ lớn để trang trải cả ghi mới lẫn sao chép. Một cận thuận tiện theo mô hình cơ bản là:

\[
\hat c\leq 1+\frac{g}{g-1}
\]

Hệ số này phụ thuộc g nhưng không phụ thuộc n nếu g cố định lớn hơn 1.

## 8. Phương pháp thế năng (potential method)

Phương pháp thế năng theo dõi một đại lượng \(\Phi\) đại diện cho phần công việc đã được tích lũy hoặc tín dụng còn lại trong cấu trúc dữ liệu.

Chi phí khấu hao của thao tác i được định nghĩa:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

Trong đó:

- \(c_i\) là chi phí thực tế của thao tác i.
- \(\Phi_{i-1}\) là thế năng trước thao tác.
- \(\Phi_i\) là thế năng sau thao tác.

Cộng qua n thao tác:

\[
\begin{aligned}
\sum_{i=1}^{n}\hat c_i
&=\sum_{i=1}^{n}c_i+
\sum_{i=1}^{n}(\Phi_i-\Phi_{i-1})\\
&=\sum_{i=1}^{n}c_i+\Phi_n-\Phi_0
\end{aligned}
\]

Các hạng thế năng ở giữa triệt tiêu. Nếu \(\Phi_0=0\) và thế năng luôn không âm, tổng chi phí thực tế không vượt tổng chi phí khấu hao:

\[
\sum c_i\leq\sum\hat c_i
\]

### 8.1. Chọn thế năng cho mảng nhân đôi

Gọi:

- n là size.
- C là capacity.
- \(0\leq n\leq C\).

Với chiến lược nhân đôi, chọn:

\[
\boxed{\Phi=2n-C}
\]

Trên các trạng thái có thể đạt được trong chuỗi append bắt đầu từ mảng rỗng và mở rộng khi đầy, thế năng này không âm:

- Ngay sau khi mở rộng, n gần bằng một nửa C nên \(\Phi\) nhỏ.
- Mỗi lần append không mở rộng làm n tăng một, C giữ nguyên và thế năng tăng 2.
- Khi mảng đầy, \(\Phi=C\), đủ lớn để thanh toán lần sao chép tiếp theo.

### 8.2. Append không cần mở rộng

Chi phí thực tế chỉ là một lần ghi:

\[
c_i=1
\]

Size tăng một, capacity không đổi. Vì \(\Phi=2n-C\), thế năng tăng 2:

\[
\Delta\Phi=2
\]

Chi phí khấu hao:

\[
\hat c_i=1+2=3
\]

### 8.3. Append làm mảng nhân đôi

Giả sử trước thao tác, mảng đầy:

\[
n=C
\]

Thao tác phải sao chép C phần tử cũ, ghi phần tử mới và đặt dung lượng mới thành 2C.

Chi phí thực tế:

\[
c_i=C+1
\]

Thế năng trước thao tác:

\[
\Phi_{\text{old}}=2C-C=C
\]

Sau thao tác, size mới là C+1 và capacity mới là 2C:

\[
\Phi_{\text{new}}=2(C+1)-2C=2
\]

Do đó:

\[
\Delta\Phi=2-C
\]

Chi phí khấu hao:

\[
\begin{aligned}
\hat c_i
&=(C+1)+(2-C)\\
&=3
\end{aligned}
\]

Dù chi phí thực tế là C+1, chi phí khấu hao vẫn bằng 3 theo mô hình.

### 8.4. Lần thêm đầu tiên

Nếu mảng rỗng có capacity = 0, lần thêm đầu tiên phải cấp phát một ô. Ta có thể xử lý riêng: chi phí thực tế là hằng số và thế năng sau thao tác là hằng số. Vì vậy, chi phí khấu hao của lần đầu cũng là O(1).

Nếu cài đặt khởi tạo capacity = 1 với size = 0, công thức ban đầu cho \(\Phi=-1\). Có thể cộng hằng số 1 vào hàm thế năng để thế năng ban đầu bằng 0; phép cộng hằng số không làm thay đổi \(\Delta\Phi\) hay chi phí khấu hao của các thao tác.

### 8.5. Kết luận từ thế năng

Mỗi append có chi phí khấu hao không vượt quá 3 đơn vị trong mô hình nhân đôi cơ bản. Do đó, với n lần append:

\[
\sum_{i=1}^{n}\hat c_i\leq 3n+O(1)
\]

Vì thế năng cuối không âm, tổng chi phí thực tế cũng là O(n). Phương pháp thế năng cho cùng kết luận như phương pháp tổng hợp nhưng giải thích được cách chi phí được tích lũy và giải phóng qua trạng thái cấu trúc.

## 9. So sánh các hệ số tăng trưởng

Hệ số g ảnh hưởng cả số lần sao chép lẫn lượng bộ nhớ chưa dùng.

Cận tổng số phần tử sao chép:

\[
S<\frac{g}{g-1}n
\]

Cận tổng công việc gồm n lần ghi mới và số lần sao chép:

\[
T(n)<\left(1+\frac{g}{g-1}\right)n
\]

Một số hệ số thường gặp:

| Hệ số g | Cận sao chép theo n | Cận ghi và sao chép theo n | Dung lượng dư ngay sau mở rộng, xấp xỉ |
|---:|---:|---:|---:|
| 1.25 | 5n | 6n | 20% |
| 1.5 | 3n | 4n | 33% |
| 2 | 2n | 3n | 50% |
| 3 | 1.5n | 2.5n | 67% |

Các hệ số trong bảng là cận theo mô hình lý tưởng và tỷ lệ dư xấp xỉ khi dung lượng vừa tăng. Cài đặt thực tế còn phụ thuộc làm tròn, dung lượng tối thiểu và bộ cấp phát.

### 9.1. Hệ số gần 1

Khi g gần 1, dung lượng mới chỉ lớn hơn dung lượng cũ một chút. Mảng ít chỗ trống sau mở rộng nhưng các lần mở rộng xảy ra thường xuyên hơn.

Hệ số g/(g-1) tăng mạnh khi g tiến gần 1. Vì vậy, tổng số phần tử sao chép có hằng số lớn hơn, dù vẫn là O(n) nếu g cố định lớn hơn 1.

### 9.2. Hệ số lớn

Khi g lớn, mỗi lần mở rộng tạo ra nhiều chỗ trống và giảm số lần phải sao chép. Tuy nhiên, dung lượng có thể lớn hơn đáng kể so với size, làm tăng bộ nhớ dư.

Hệ số lớn có thể phù hợp khi chi phí sao chép cao và bộ nhớ còn dư dả. Nó kém phù hợp khi giới hạn RAM nghiêm ngặt hoặc nhiều mảng động lớn tồn tại đồng thời.

### 9.3. Không có hệ số tối ưu cho mọi môi trường

Việc chọn g là một đánh đổi giữa:

- Tổng số phần tử sao chép.
- Lượng bộ nhớ chưa sử dụng.
- Chi phí cấp phát.
- Chi phí di chuyển phần tử.
- Hành vi của bộ cấp phát và hệ điều hành.
- Tần suất thêm, xóa và truy cập.

Dù hệ số nào được chọn, điều kiện g phải lớn hơn 1 và không phụ thuộc n để bảo đảm cận khấu hao O(1) cho append trong mô hình chuẩn.

## 10. Bộ nhớ của mảng động

Sau lần mở rộng gần nhất, capacity có thể lớn hơn size. Với hệ số tăng g cố định, dung lượng vẫn tỷ lệ tuyến tính với số phần tử:

\[
capacity=O(n)
\]

Do đó, tổng bộ nhớ dành cho mảng động là O(n), bao gồm cả các ô chưa dùng.

Với g = 2, ngay sau khi mở rộng, size gần bằng một nửa capacity. Khi tiếp tục thêm, tỷ lệ sử dụng tăng dần cho đến khi mảng đầy.

### 10.1. Bộ nhớ dư không phải chi phí sao chép

Hai đại lượng cần được phân tích riêng:

- **Chi phí sao chép tích lũy:** số lần phần tử được chuyển qua các lần mở rộng.
- **Bộ nhớ dư:** số ô đã cấp phát nhưng chưa chứa phần tử logic, bằng capacity-size.

Một hệ số tăng lớn có thể giảm số lần sao chép nhưng làm bộ nhớ dư lớn hơn. Không thể đánh giá chiến lược chỉ bằng thời gian append.

### 10.2. Cấp phát và giải phóng vùng cũ

Mô hình phân tích thường tính một đơn vị cho việc sao chép một phần tử. Việc cấp phát vùng mới và giải phóng vùng cũ cũng có chi phí.

Nếu cấp phát hoặc khởi tạo vùng nhớ mới có chi phí tỷ lệ với dung lượng mới, tổng dung lượng được cấp phát qua các lần tăng hình học vẫn là O(n), vì:

\[
C_0+C_1+\cdots+C_k=O(C_k)=O(n)
\]

Nếu bộ cấp phát có chi phí khác, chẳng hạn khóa hệ thống hoặc thu gom rác, thời gian thực tế có thể khác mô hình đơn vị. Cận khấu hao của thao tác di chuyển phần tử vẫn là một phân tích hữu ích, nhưng không thay thế đo thực nghiệm.

## 11. Chi phí sao chép phần tử không nhất thiết là hằng số

Các chứng minh trên giả sử sao chép một phần tử có chi phí O(1). Điều này hợp lý khi mỗi ô chứa số nguyên cố định hoặc một tham chiếu có kích thước cố định.

Nếu mỗi phần tử có kích thước hoặc chi phí sao chép thay đổi, cần mở rộng mô hình.

Gọi \(w_i\) là chi phí sao chép phần tử thứ i. Tổng chi phí chuyển dữ liệu qua các lần mở rộng là tổng các \(w_i\) của những phần tử được sao chép tại từng lần.

Nếu mọi phần tử có chi phí sao chép không vượt quá W, ta có cận:

\[
T_{\text{copy}}=O(Wn)
\]

Chi phí khấu hao trên mỗi lần append là O(W), cộng chi phí ghi phần tử mới.

### 11.1. Mảng chứa tham chiếu và mảng chứa đối tượng

Một mảng chứa tham chiếu thường chỉ cần sao chép con trỏ hoặc mã tham chiếu khi mở rộng. Chi phí di chuyển mỗi ô có thể xem là hằng số.

Một cấu trúc lưu đối tượng trực tiếp có thể phải gọi hàm sao chép hoặc di chuyển của đối tượng. Nếu đối tượng chứa dữ liệu lớn và việc sao chép là sâu (*deep copy*), chi phí có thể phụ thuộc kích thước nội dung.

Một số ngôn ngữ hoặc thư viện dùng thao tác move, chuyển quyền sở hữu hoặc quản lý đối tượng gián tiếp để giảm chi phí. Phân tích cần phản ánh đúng thao tác mà cài đặt thực hiện.

### 11.2. Ngoại lệ và tính an toàn khi mở rộng

Nếu việc sao chép một phần tử có thể thất bại hoặc ném ngoại lệ, thao tác mở rộng phải bảo đảm cấu trúc không rơi vào trạng thái nửa cập nhật.

Một quy trình thường gặp là cấp phát và xây dựng vùng mới trước, chỉ thay con trỏ dữ liệu sau khi mọi phần tử đã được chuyển thành công. Đây là vấn đề tính đúng và an toàn bộ nhớ; nó có thể làm tăng chi phí tạm thời vì cả vùng cũ và mới cùng tồn tại trong lúc mở rộng.

### 11.3. Bộ nhớ đỉnh khi mở rộng

Nếu vùng mới có dung lượng gC và vùng cũ có dung lượng C, trong thời gian sao chép có thể cần đồng thời giữ cả hai vùng. Bộ nhớ đỉnh xấp xỉ:

\[
C+gC=(1+g)C
\]

Sau khi chuyển xong và giải phóng vùng cũ, chỉ còn vùng mới. Vì vậy, bộ nhớ đỉnh khi resize có thể lớn hơn bộ nhớ sau thao tác; hệ thống có giới hạn RAM chặt cần tính cả giai đoạn tạm này.

## 12. Thao tác reserve và thêm theo lô

Nhiều thư viện cung cấp thao tác reserve(k) để yêu cầu capacity ít nhất k trước khi thêm dữ liệu. Nếu chương trình biết trước số phần tử sẽ thêm, reserve có thể tránh nhiều lần mở rộng.

Ví dụ:

    data.reserve(expected_count)

    for each item in input:
        data.append(item)

Nếu expected_count gần chính xác, chương trình có thể chỉ cấp phát một lần. Tuy nhiên, reserve không nhất thiết thay đổi size; nó chỉ bảo đảm dung lượng.

### 12.1. Reserve chính xác mỗi lần có thể làm mất lợi ích hình học

Nếu chương trình liên tục yêu cầu reserve(size+1) và thư viện cấp phát đúng dung lượng yêu cầu mỗi lần, có thể xảy ra việc cấp phát và sao chép ở mỗi bước. Tổng chi phí có thể trở thành \(\Theta(n^2)\).

Cần phân biệt API reserve với chính sách tự tăng dung lượng của append. Không nên gọi reserve chính xác từng phần tử nếu không có lý do rõ ràng.

### 12.2. Thêm theo lô

Nếu cần thêm k phần tử một lần, có thể mở rộng một lần để đủ chỗ cho size+k. Chi phí khi đó gồm:

- Sao chép size phần tử cũ nếu phải mở rộng.
- Ghi k phần tử mới.

Chi phí là O(size+k) trong mô hình đơn vị. Nếu k lớn, chi phí ghi đầu vào vốn đã là \(\Omega(k)\); việc mở rộng một lần thường tốt hơn nhiều lần mở rộng nhỏ.

Một chính sách dung lượng có thể chọn max(gC, size+k) để vừa duy trì tăng trưởng hình học vừa đáp ứng ngay yêu cầu của lô dữ liệu.

### 12.3. Biết trước kích thước đầu vào

Nếu số phần tử đầu vào được biết trước, cấp phát dung lượng phù hợp ngay từ đầu có thể loại bỏ chi phí sao chép trong quá trình thêm. Đây là tối ưu theo thông tin đầu vào, nhưng cần cân nhắc nếu ước lượng quá lớn làm lãng phí bộ nhớ.

## 13. Xóa phần tử và thu nhỏ dung lượng

Phân tích append thường giả sử chỉ thêm phần tử. Nếu cấu trúc còn hỗ trợ pop hoặc xóa, cần xác định chính sách thu nhỏ.

Nếu mảng nhân đôi khi đầy và giảm capacity ngay khi size giảm xuống dưới một nửa capacity, chuỗi thêm/xóa có thể gây **thrashing**: liên tục mở rộng rồi thu nhỏ khi size dao động quanh ngưỡng.

Một chính sách phổ biến là:

- Mở rộng khi mảng đầy.
- Thu nhỏ còn một nửa khi size giảm xuống một phần tư capacity.
- Giữ capacity tối thiểu để tránh thu nhỏ về 0 quá sớm.

Khoảng cách giữa ngưỡng mở rộng và ngưỡng thu nhỏ tạo vùng đệm (*hysteresis*), giúp tránh việc hai lần thay đổi dung lượng lớn xảy ra liên tiếp chỉ vì một vài thao tác.

### 13.1. Ví dụ ngưỡng một phần tư

Giả sử capacity = C và size giảm xuống \(C/4\). Khi thu nhỏ capacity còn C/2, mảng vẫn có chỗ trống tương đối. Cần nhiều lần append tiếp theo mới đầy và phải mở rộng lại.

Nếu thu nhỏ ngay khi size < C/2, một chuỗi pop và append quanh ranh giới có thể kích hoạt resize thường xuyên hơn.

### 13.2. Phân tích hỗn hợp append và pop

Để chứng minh chi phí khấu hao O(1) cho chuỗi có cả append và pop, phải chọn thế năng phản ánh cả khoảng trống lẫn mức sử dụng và chứng minh cận cho từng loại thao tác.

Chứng minh chỉ dành cho append không tự động bao phủ pop, xóa ở giữa hoặc reserve. Mỗi loại thao tác có thể thay đổi size, capacity và thế năng theo cách khác nhau.

Nếu chỉ yêu cầu thêm phần tử, không cần đưa chính sách thu nhỏ vào mô hình. Nếu cần hỗ trợ cả thêm và xóa, hãy mô tả ngưỡng rõ ràng rồi phân tích chuỗi thao tác tương ứng.

## 14. Worst-case, amortized và expected

Ba cách phân tích này trả lời các câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Mảng động |
|---|---|---|
| Worst-case của một append | Một lần thêm đắt nhất có thể tốn bao nhiêu? | \(\Theta(n)\) khi phải sao chép n phần tử |
| Amortized của append | Tổng chi phí của mọi chuỗi n lần thêm được giới hạn thế nào? | O(1) mỗi lần |
| Expected cost | Chi phí kỳ vọng theo một phân phối xác suất là bao nhiêu? | Cần mô hình xác suất cụ thể; không cần để chứng minh khấu hao |

Không được dùng từ “trung bình” mà không nói rõ đang chỉ trung bình trên chuỗi thao tác hay kỳ vọng theo xác suất.

### 14.1. Vì sao khấu hao vẫn là một cận bảo đảm?

Phân tích tổng hợp dùng chính chuỗi thao tác bất lợi có thể xảy ra. Với mọi n lần append, số phần tử sao chép vẫn bị chặn bởi một hằng số nhân n.

Do đó, cận O(1) khấu hao không phụ thuộc vào việc dữ liệu được chọn ngẫu nhiên hay có thứ tự đặc biệt. Các giá trị phần tử không ảnh hưởng đến số lần sao chép trong mô hình mảng động thông thường.

### 14.2. Độ trễ từng thao tác

Nếu ứng dụng có yêu cầu thời gian phản hồi nghiêm ngặt cho từng thao tác, chi phí khấu hao O(1) có thể chưa đủ. Một lần resize vẫn có thể gây độ trễ lớn vì phải cấp phát và sao chép nhiều phần tử cùng lúc.

Các hệ thống nhạy với độ trễ có thể cần:

- Reserve dung lượng trước.
- Chia công việc chuyển dữ liệu thành nhiều bước nếu cấu trúc cho phép.
- Dùng cấu trúc dữ liệu khác không yêu cầu di chuyển toàn bộ phần tử.
- Chấp nhận đánh đổi về tính liên tục bộ nhớ hoặc tốc độ truy cập.

Khấu hao mô tả tổng công việc; nó không bảo đảm giới hạn độ trễ cho từng lần append.

## 15. Cài đặt thực tế và các yếu tố ảnh hưởng

Các thư viện mảng động có thể dùng hệ số tăng khác nhau hoặc chính sách cấp phát phụ thuộc kích thước hiện tại. Không nên giả định mọi ngôn ngữ đều nhân đôi chính xác.

Một số yếu tố cần kiểm tra trong tài liệu hoặc cài đặt thư viện:

- Hệ số hoặc quy tắc tăng dung lượng.
- Dung lượng tối thiểu ban đầu.
- Làm tròn dung lượng mới.
- Có giữ vùng nhớ cũ trong lúc chuyển hay không.
- Sao chép giá trị hay di chuyển tham chiếu/đối tượng.
- Reserve và shrink có hành vi thế nào.
- Con trỏ hoặc tham chiếu đến phần tử có bị mất hiệu lực sau resize không.

### 15.1. Con trỏ và tham chiếu

Nếu mảng động cấp phát vùng mới, địa chỉ vùng cũ có thể thay đổi. Con trỏ, iterator hoặc tham chiếu trỏ vào phần tử cũ có thể mất hiệu lực sau khi mở rộng.

Đây là hệ quả của cách lưu liên tục trong bộ nhớ. Mã sử dụng mảng động cần tuân theo quy tắc hiệu lực tham chiếu của thư viện.

### 15.2. Khả năng mở rộng tại chỗ

Một bộ cấp phát có thể đôi khi mở rộng vùng nhớ ngay tại chỗ mà không cần sao chép dữ liệu. Điều này có thể làm một lần resize cụ thể nhanh hơn.

Tuy nhiên, phân tích chuẩn không dựa vào khả năng đó. Ta giả sử vùng mới phải được cấp phát và mọi phần tử cũ phải được di chuyển, từ đó có một cận an toàn cho chuỗi thao tác.

### 15.3. Giới hạn kích thước và tràn số

Khi tính capacity mới bằng gC, phép nhân có thể tràn kiểu số nguyên hoặc vượt giới hạn địa chỉ. Cài đặt phải kiểm tra giới hạn trước khi cấp phát và trả lỗi phù hợp nếu không thể mở rộng.

Nếu capacity tối đa đã đạt tới, không thể tiếp tục bảo đảm append thành công chỉ bằng cách tăng dung lượng. Đây là giới hạn tài nguyên của hệ thống, không phải trường hợp được giải quyết bởi phân tích khấu hao.

## 16. Đo thực nghiệm chi phí sao chép

Để kiểm tra mô hình, hãy đo cả thời gian và số phần tử được sao chép. Chỉ đo thời gian tổng có thể che khuất những lần resize đắt do nhiễu hệ thống.

Một phép đo hữu ích ghi nhận:

- Số lần append.
- Dãy capacity sau mỗi lần mở rộng.
- Số phần tử được sao chép ở từng lần.
- Tổng số phần tử sao chép.
- Số lần cấp phát.
- Thời gian từng append.
- Thời gian tổng.
- Bộ nhớ đỉnh nếu công cụ đo cho phép.

### 16.1. Thí nghiệm tăng gấp đôi

Chạy n lần append với n tăng dần, chẳng hạn 1.000, 2.000, 4.000, 8.000 và 16.000. Đếm tổng số phần tử sao chép.

Với chiến lược nhân đôi, tổng số bản sao phải tăng tỷ lệ tuyến tính theo n. Tỷ số số bản sao trên n sẽ bị chặn bởi một hằng số; giá trị cụ thể phụ thuộc dung lượng ban đầu và vị trí n trong chu kỳ capacity.

### 16.2. Đồ thị thời gian có dạng răng cưa

Thời gian của từng append thường có dạng:

- Nhiều thao tác ngắn khi còn dung lượng.
- Một đỉnh cao khi mảng đầy và phải sao chép.
- Một đoạn dài hơn gồm các thao tác append rẻ.
- Một đỉnh cao tiếp theo ở lần mở rộng kế tiếp.

Đỉnh độ trễ tăng theo kích thước mảng tại thời điểm resize, nhưng khoảng cách giữa các đỉnh cũng tăng theo cấp số nhân.

Đây là hình ảnh thực nghiệm của sự khác biệt giữa worst-case từng thao tác và chi phí khấu hao trên cả chuỗi.

### 16.3. So sánh hệ số tăng

Có thể mô phỏng các hệ số 1.5, 2 và 3 trên cùng dãy dữ liệu. So sánh:

- Tổng số phần tử sao chép.
- Dung lượng cuối.
- Bộ nhớ dư.
- Số lần resize.
- Thời gian tổng.

Đảm bảo dùng cùng cách đo và cùng kiểu phần tử. Nếu bộ cấp phát hoặc runtime có chính sách riêng, kết quả đo phản ánh cả chính sách đó; cần ghi rõ môi trường để người khác diễn giải đúng.

## 17. Quy trình phân tích một mảng động

Khi đánh giá một cấu trúc mảng động, hãy làm theo trình tự:

1. **Xác định size và capacity.** Không nhầm số phần tử logic với số ô đã cấp phát.
2. **Mô tả append.** Ghi rõ trường hợp còn chỗ và trường hợp phải resize.
3. **Xác định hệ số tăng g.** Nếu dung lượng tăng không theo hệ số cố định, cần phân tích chính sách thực tế.
4. **Liệt kê dung lượng cũ bị sao chép.** Ví dụ 1, 2, 4, 8, ...
5. **Tính tổng cấp số nhân.** Chứng minh tổng bản sao là O(n).
6. **Cộng chi phí ghi mới.** Có n lần ghi cho n phần tử.
7. **Tách chi phí từng thao tác.** Resize có thể \(\Theta(n)\), append thông thường O(1).
8. **Tính chi phí khấu hao.** Tổng O(n) chia cho n thao tác cho O(1).
9. **Xem xét bộ nhớ dư.** Capacity vẫn O(n), nhưng hệ số tăng ảnh hưởng phần chưa dùng.
10. **Xét chi phí phần tử.** Nếu copy hoặc move không phải O(1), đưa chi phí đó vào mô hình.
11. **Xét thao tác khác.** Pop, xóa, reserve và shrink cần phân tích riêng.
12. **Đo thực nghiệm.** Ghi số bản sao và thời gian từng thao tác để thấy cả tổng chi phí lẫn đỉnh độ trễ.

## 18. Bài tập tự kiểm tra

### Bài 1: Phân biệt size và capacity

Một mảng có size = 9 và capacity = 16. Nó còn có thể thêm bao nhiêu phần tử mà không cần resize?

**Đáp án tham khảo:** Có thể thêm 7 phần tử. Sau mỗi lần thêm, size tăng một; khi size đạt 16 thì mảng đầy.

### Bài 2: Đếm bản sao khi nhân đôi

Một mảng bắt đầu với capacity = 1 và được thêm 13 phần tử. Các lần mở rộng có dung lượng cũ nào và tổng số phần tử sao chép là bao nhiêu?

**Đáp án tham khảo:** Dung lượng cũ là 1, 2, 4 và 8. Tổng số bản sao là \(1+2+4+8=15\).

### Bài 3: Tổng chi phí cấp phát từng ô

Nếu mỗi lần thêm đều cấp phát đúng một ô mới và sao chép toàn bộ phần tử cũ, n lần thêm gây bao nhiêu lần sao chép?

**Đáp án tham khảo:**

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}2=\Theta(n^2)
\]

### Bài 4: Cận tổng bản sao

Với hệ số tăng g > 1, tổng số phần tử sao chép bị chặn bởi biểu thức nào theo n?

**Đáp án tham khảo:**

\[
S<\frac{g}{g-1}n
\]

trong mô hình tăng dung lượng theo cấp số nhân với hệ số cố định và dung lượng ban đầu hằng số.

### Bài 5: Chi phí khấu hao

Vì sao append có thể có chi phí khấu hao O(1) dù một lần append riêng lẻ có thể tốn \(\Theta(n)\)?

**Đáp án tham khảo:** Vì tổng chi phí của n lần append là O(n). Các lần append rẻ tích lũy phần chi phí chưa dùng để thanh toán cho số ít lần resize đắt.

### Bài 6: Khấu hao và xác suất

Có cần giả định các phần tử được thêm là ngẫu nhiên để chứng minh append có chi phí khấu hao O(1) không?

**Đáp án tham khảo:** Không. Phân tích khấu hao dựa trên cận tổng chi phí của chuỗi thao tác, không cần phân phối xác suất của dữ liệu.

### Bài 7: Thế năng

Với chiến lược nhân đôi, chọn \(\Phi=2n-C\). Nếu append không resize, thế năng thay đổi bao nhiêu?

**Đáp án tham khảo:** Size tăng một và capacity giữ nguyên, nên thế năng tăng 2. Chi phí thực tế là 1, chi phí khấu hao là \(1+2=3\).

### Bài 8: Append gây resize

Mảng đầy với size = capacity = C. Sau append, capacity thành 2C và size thành C+1. Chi phí thực tế theo mô hình sao chép và ghi là bao nhiêu?

**Đáp án tham khảo:** Sao chép C phần tử cũ và ghi một phần tử mới, nên chi phí là C+1.

### Bài 9: Đánh đổi hệ số tăng

Hệ số tăng g lớn hơn thường làm thay đổi số bản sao và bộ nhớ dư như thế nào?

**Đáp án tham khảo:** g lớn làm tổng số bản sao có hằng số nhỏ hơn nhưng để lại nhiều ô trống hơn ngay sau resize. g gần 1 tiết kiệm dung lượng dư nhưng sao chép thường xuyên hơn.

### Bài 10: Xuất hiện tượng răng cưa

Vì sao thời gian của từng append có thể xuất hiện những đỉnh cao cách nhau ngày càng xa?

**Đáp án tham khảo:** Đỉnh xuất hiện khi mảng đầy và phải sao chép toàn bộ phần tử. Với nhân đôi, dung lượng tăng gấp đôi nên số lần append rẻ giữa hai lần resize cũng tăng theo cấp số nhân.

## 19. Ghi nhớ

Mảng động tách kích thước logic khỏi dung lượng đã cấp phát. Khi còn chỗ, append chỉ ghi phần tử mới với chi phí O(1). Khi đầy, một lần append có thể phải cấp phát vùng mới và sao chép \(\Theta(n)\) phần tử.

Nếu dung lượng tăng theo hệ số cố định \(g>1\), các dung lượng cũ tạo thành cấp số nhân. Tổng số phần tử sao chép bị chặn bởi:

\[
S<\frac{g}{g-1}n
\]

Với nhân đôi, tổng số bản sao nhỏ hơn 2n. Cộng n lần ghi phần tử mới, tổng chi phí của n lần append là O(n), nên chi phí khấu hao mỗi lần là O(1). Một thao tác riêng lẻ vẫn có thể tốn \(\Theta(n)\); khấu hao là cận cho chuỗi thao tác, không phải lời hứa về độ trễ của từng lần thêm và cũng không phải kỳ vọng xác suất.

Hệ số tăng lớn giảm số lần sao chép nhưng làm tăng bộ nhớ dư. Khi phân tích một cài đặt thực tế, cần xét cả size, capacity, chi phí copy/move của phần tử, reserve, thao tác xóa, chính sách shrink và chi phí cấp phát. Đo riêng số phần tử sao chép, thời gian tổng và độ trễ từng append sẽ giúp đối chiếu mô hình khấu hao với hành vi thực tế.
