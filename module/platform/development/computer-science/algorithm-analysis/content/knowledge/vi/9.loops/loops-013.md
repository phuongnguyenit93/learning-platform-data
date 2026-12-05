# Chi phí trong thân vòng lặp không phải lúc nào cũng hằng số

Khi nhìn thấy một vòng lặp chạy \(n\) lần, ta thường kết luận thời gian là \(O(n)\). Kết luận này chỉ đúng khi chi phí của mỗi lần thực hiện thân vòng lặp được chặn bởi một hằng số. Trong chương trình thực tế, một dòng lệnh bên trong vòng lặp có thể tìm kiếm trong danh sách, sao chép chuỗi, dịch chuyển phần tử mảng, cấp phát bộ nhớ hoặc gọi một hàm có chi phí phụ thuộc vào dữ liệu. Khi đó, phải tính chi phí riêng của từng lượt rồi cộng lại.

Nguyên tắc cốt lõi là:

\[
T(n)=T_{\mathrm{khởi\ tạo}}(n)+\sum_{i=1}^{k(n)} C_i(n)+T_{\mathrm{kết\ thúc}}(n)
\]

Trong đó \(k(n)\) là số lượt lặp và \(C_i(n)\) là chi phí thực sự của thân vòng lặp ở lượt thứ \(i\). Nếu mọi \(C_i(n)=O(1)\), tổng chi phí của thân vòng lặp là \(O(k(n))\). Nếu chi phí mỗi lượt thay đổi, cần giữ tổng và rút gọn sau khi tính.

Bài học thuộc chương **Vòng lặp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta tập trung xác định chi phí bên trong vòng lặp, tính tổng qua các lượt và phân biệt chi phí tệ nhất, kỳ vọng với chi phí khấu hao.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao số lượt lặp không tự quyết định độ phức tạp của toàn vòng lặp.
- Xác định chi phí của câu lệnh, lời gọi hàm và thao tác cấu trúc dữ liệu trong thân vòng lặp.
- Viết tổng chi phí theo từng lượt và dùng tổng để tìm cận tiệm cận.
- Phân tích vòng lặp lồng nhau khi chi phí thân trong phụ thuộc vào chỉ số.
- Nhận biết tác động của tìm kiếm, sao chép, chèn, xóa, cấp phát và I/O.
- Phân biệt chi phí trường hợp xấu nhất, kỳ vọng và khấu hao khi thao tác có chi phí biến thiên.

## 1. Số lượt lặp và chi phí mỗi lượt là hai yếu tố riêng

Xét một vòng lặp có \(n\) lượt:

~~~text
for i = 1 to n:
    do_work(i)
~~~

Nếu do_work luôn tốn một số thao tác bị chặn bởi hằng số, ta có:

\[
T(n)=\sum_{i=1}^{n}O(1)=O(n)
\]

Nhưng nếu chi phí ở lượt \(i\) là \(C_i\), biểu thức đúng phải là:

\[
T(n)=\sum_{i=1}^{n}C_i
\]

Ví dụ, nếu lượt thứ \(i\) xử lý một đoạn dữ liệu có độ dài \(i\), thì \(C_i=\Theta(i)\). Khi đó:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)=\Theta(n^2)
\]

Vòng lặp vẫn chạy đúng \(n\) lần, nhưng tổng thời gian là bậc hai vì chi phí mỗi lượt tăng dần.

### Mô hình chi phí của một thân vòng lặp

Khi phân tích, có thể tách thân vòng lặp thành các thành phần:

- Phần kiểm tra điều kiện và cập nhật biến điều khiển.
- Các phép toán nguyên thủy có chi phí hằng số.
- Lời gọi hàm, cần phân tích theo độ phức tạp của hàm đó.
- Thao tác trên cấu trúc dữ liệu, phụ thuộc vào kích thước và trạng thái cấu trúc.
- Sao chép hoặc chuyển đổi dữ liệu, phụ thuộc vào lượng dữ liệu được xử lý.
- Thao tác I/O, có thể phụ thuộc vào số byte hoặc số khối truyền.

Không nên đánh giá một lời gọi hàm bằng số dòng mã của nó. Hãy xem hàm thực hiện bao nhiêu thao tác và các thao tác đó phụ thuộc vào tham số nào.

## 2. Cách lập tổng chi phí

Một quy trình hữu ích là:

1. Xác định số lượt lặp \(k(n)\).
2. Với một lượt lặp bất kỳ \(i\), xác định trạng thái dữ liệu tại thời điểm đó.
3. Tính hoặc chặn chi phí \(C_i(n)\) của thân vòng lặp.
4. Viết tổng \(\sum_{i=1}^{k(n)}C_i(n)\).
5. Cộng chi phí khởi tạo, điều kiện, cập nhật và kết thúc nếu chúng không bị chi phí thân vòng lặp chi phối.
6. Rút gọn tổng bằng công thức đã biết hoặc bằng cận trên và cận dưới.

Nếu \(C_i\) thay đổi theo dữ liệu đầu vào chứ không chỉ theo \(i\), cần xác định đang xét trường hợp tốt nhất, xấu nhất hay kỳ vọng. Có thể viết \(C_i(x)\) để nhấn mạnh chi phí phụ thuộc đầu vào \(x\).

### Ví dụ: chi phí tuyến tính tăng theo lượt

~~~text
for i = 1 to n:
    scan_first_i_items(A)
~~~

Giả sử scan_first_i_items duyệt đúng \(i\) phần tử, mỗi phần tử tốn thời gian hằng số. Chi phí lượt \(i\) là \(\Theta(i)\). Tổng:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)
=\Theta\left(\frac{n(n+1)}2\right)
=\Theta(n^2)
\]

### Ví dụ: chi phí giảm theo lượt

~~~text
remaining = n
while remaining > 0:
    process_one_batch(remaining)
    remaining = floor(remaining / 2)
~~~

Nếu process_one_batch xử lý toàn bộ phần tử còn lại, chi phí mỗi lượt lần lượt là:

\[
n,\frac n2,\frac n4,\ldots
\]

Tổng chi phí bị chặn bởi tổng cấp số nhân:

\[
n+\frac n2+\frac n4+\cdots < 2n
\]

Vì lượt đầu đã tốn \(\Theta(n)\), tổng là \(\Theta(n)\), dù số lượt lặp chỉ là \(\Theta(\log n)\). Đây là trường hợp cần tính cả số lượt lẫn chi phí của mỗi lượt.

## 3. Lời gọi hàm bên trong vòng lặp

Một lời gọi hàm có thể có chi phí khác nhau tùy tham số. Nếu vòng lặp gọi hàm \(F\) trên đầu vào có kích thước \(m_i\) ở lượt \(i\), và hàm có chi phí \(T_F(m_i)\), thì:

\[
T(n)=\sum_{i=1}^{k(n)}T_F(m_i)
\]

Nếu mỗi lần gọi đều xử lý dữ liệu kích thước \(n\), tổng có thể là \(k(n)T_F(n)\). Nếu kích thước đối số thay đổi, phải cộng theo đúng dãy \(m_i\).

### Gọi một hàm tìm kiếm tuyến tính

~~~text
for i = 1 to n:
    position = linear_search(A, key[i])
~~~

Nếu \(A\) có \(n\) phần tử và mỗi lần tìm kiếm có chi phí xấu nhất \(\Theta(n)\), thì \(n\) lần gọi có tổng chi phí:

\[
T(n)=n\cdot\Theta(n)=\Theta(n^2)
\]

Số dòng trong thân vòng lặp rất ít, nhưng lời gọi hàm làm chi phí mỗi lượt tuyến tính.

Nếu dữ liệu có chỉ mục hoặc dùng bảng băm, chi phí mỗi truy vấn có thể khác. Khi đó cần tính cả chi phí xây dựng và cập nhật cấu trúc dữ liệu, thay vì chỉ nhìn vào truy vấn.

### Gọi hàm với kích thước giảm dần

~~~text
for i = 1 to n:
    process_prefix(A, i)
~~~

Nếu process_prefix duyệt \(i\) phần tử, tổng chi phí là:

\[
T(n)=1+2+\cdots+n=\Theta(n^2)
\]

Nếu hàm chỉ đọc một phần tử theo chỉ số, chi phí mỗi lượt là \(O(1)\), tổng sẽ là \(O(n)\). Tên hàm hoặc số dòng lời gọi không đủ để kết luận; phải biết hợp đồng và chi phí của hàm.

## 4. Thao tác trên mảng có thể tốn nhiều hơn hằng số

Một số thao tác trên mảng có chi phí phụ thuộc vào vị trí và số phần tử hiện có.

### Truy cập theo chỉ số

Trong mô hình RAM, truy cập A[i] trên mảng có kích thước cố định thường được xem là \(O(1)\). Vì vậy:

~~~text
for i = 0 to n - 1:
    x = A[i]
~~~

có thời gian \(\Theta(n)\), nếu mỗi lượt chỉ truy cập một phần tử và thực hiện công việc hằng số.

### Chèn vào đầu mảng

Với mảng lưu liên tiếp, chèn một phần tử vào đầu thường phải dịch chuyển các phần tử hiện có sang phải. Nếu trước lần chèn thứ \(i\) đã có \(i-1\) phần tử, chi phí dịch chuyển là \(\Theta(i)\).

~~~text
for i = 1 to n:
    insert_at_front(A, value[i])
~~~

Tổng số phần tử phải dịch chuyển:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}2
\]

Do đó tổng thời gian là \(\Theta(n^2)\).

### Thêm vào cuối mảng động

Thêm phần tử vào cuối mảng động thường có chi phí \(O(1)\) nếu còn dung lượng. Khi mảng đầy, hệ thống có thể cấp phát vùng lớn hơn và sao chép các phần tử cũ, khiến riêng lần thêm đó tốn \(O(n)\).

Nếu dung lượng tăng theo hệ số cố định, chẳng hạn nhân đôi, tổng số phần tử được sao chép qua \(n\) lần thêm là một cấp số nhân bị chặn bởi \(O(n)\). Vì vậy, tổng chi phí \(n\) lần thêm là \(O(n)\), và chi phí khấu hao mỗi lần thêm là \(O(1)\).

Đây là khác biệt giữa:

- Cận xấu nhất của một lần thêm riêng lẻ: có thể là \(O(n)\).
- Cận khấu hao trên một chuỗi thao tác: \(O(1)\) mỗi lần thêm.

Khi thao tác này nằm trong vòng lặp, phải chọn loại bảo đảm phù hợp với câu hỏi. Không được coi mọi lần thêm đều chắc chắn tốn \(O(1)\) theo trường hợp xấu nhất của từng thao tác, nhưng cũng không nên cộng \(O(n)\) cho mọi lần nếu đang phân tích chính sách tăng dung lượng theo khấu hao.

## 5. Sao chép chuỗi và xử lý văn bản

Trong nhiều ngôn ngữ, chuỗi là bất biến (immutable). Phép nối chuỗi có thể tạo chuỗi mới và sao chép nội dung cũ.

### Nối từng ký tự vào chuỗi bất biến

~~~text
s = ""
for ch in characters:
    s = s + ch
~~~

Giả sử có \(n\) ký tự và mỗi phép nối sao chép toàn bộ chuỗi hiện tại. Ở lượt thứ \(i\), chi phí là \(\Theta(i)\). Tổng:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)=\Theta(n^2)
\]

Mặc dù vòng lặp chạy \(n\) lần và mỗi lần chỉ có một biểu thức nối, tổng chi phí là bậc hai do sao chép tăng dần.

### Dùng bộ dựng chuỗi có khả năng mở rộng

~~~text
builder = new StringBuilder()
for ch in characters:
    builder.append(ch)
s = builder.toString()
~~~

Một bộ dựng chuỗi thường dùng vùng đệm có thể mở rộng. Phần lớn lần thêm ký tự có chi phí hằng số; khi vùng đệm đầy, nó cấp phát vùng lớn hơn và sao chép dữ liệu. Với chính sách tăng dung lượng theo hệ số cố định, các lần mở rộng có tổng chi phí tuyến tính. Vì thế, \(n\) lần thêm có chi phí khấu hao \(O(n)\), chưa tính một số chi phí chuyển kết quả cuối cùng cũng thường tuyến tính theo độ dài chuỗi.

Kết luận phụ thuộc vào ngôn ngữ, thư viện và cách cài đặt. Cần biết phép nối chuỗi có sao chép hay có cơ chế tối ưu riêng trước khi áp dụng mô hình này.

## 6. Vòng lặp lồng nhau với chi phí thân trong biến thiên

Với hai vòng lặp lồng nhau, không chỉ số lần lặp của vòng trong thay đổi theo vòng ngoài; chi phí của công việc trong vòng trong cũng có thể thay đổi.

Xét:

~~~text
for i = 1 to n:
    for j = 1 to i:
        scan_first_j_items(A)
~~~

Ở mỗi cặp \((i,j)\), hàm quét \(j\) phần tử nên tốn \(\Theta(j)\). Tổng chi phí là:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}\Theta(j)
\]

Tách phần tổng:

\[
T(n)=\Theta\left(
\sum_{i=1}^{n}\frac{i(i+1)}2
\right)
\]

Vì \(\sum_{i=1}^{n}i^2=\Theta(n^3)\), ta có:

\[
T(n)\in\Theta(n^3)
\]

Nếu chỉ đếm số cặp \((i,j)\), ta sẽ nhận được \(\Theta(n^2)\), nhưng kết quả đó bỏ qua chi phí quét \(j\) phần tử ở mỗi cặp.

### Công thức tổng quát cho vòng lặp lồng nhau

Nếu vòng ngoài có \(n\) lượt, vòng trong ở lượt \(i\) có \(m_i\) lượt, và chi phí mỗi lần thực hiện thân trong là \(C_{i,j}\), thì:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{m_i}C_{i,j}
\]

Chỉ khi mọi \(C_{i,j}=O(1)\), ta mới có thể bỏ chi phí bên trong tổng và chỉ đếm số cặp chỉ số.

## 7. Chi phí phụ thuộc dữ liệu ở từng lượt

Không phải chi phí biến thiên nào cũng chỉ phụ thuộc vào chỉ số vòng lặp. Nó có thể phụ thuộc vào nội dung dữ liệu, kết quả tìm kiếm hoặc trạng thái cấu trúc tại thời điểm đó.

Ví dụ:

~~~text
for i = 1 to n:
    process(A[i])
~~~

Giả sử chi phí xử lý phần tử A[i] là \(c(A[i])\). Tổng chi phí là:

\[
T(A)=\sum_{i=1}^{n}c(A[i])
\]

Nếu mỗi phần tử có độ dài \(m_i\) và thao tác xử lý tuyến tính theo độ dài, ta có:

\[
T(A)=\Theta\left(\sum_{i=1}^{n}m_i\right)
\]

Nếu mọi phần tử có độ dài không quá \(L\), cận trên là \(O(nL)\). Nếu tổng độ dài tất cả phần tử là \(M\), cách viết \(\Theta(M)\) có thể mô tả chính xác hơn.

### Trường hợp xấu nhất và trung bình

Nếu chi phí process phụ thuộc dữ liệu:

- Trường hợp xấu nhất dùng giá trị lớn nhất có thể của \(c(A[i])\) hoặc tổng lớn nhất trên mọi đầu vào hợp lệ.
- Trường hợp trung bình cần phân bố dữ liệu để tính kỳ vọng của tổng.
- Có thể dùng tính tuyến tính của kỳ vọng:

\[
\mathbb E\left[\sum_{i=1}^{n}C_i\right]
=\sum_{i=1}^{n}\mathbb E[C_i]
\]

Tính tuyến tính của kỳ vọng không đòi hỏi các \(C_i\) độc lập. Tuy nhiên, để thay mỗi kỳ vọng bằng cùng một giá trị, ta cần giả định phân bố của các lượt tương ứng giống nhau.

## 8. Thao tác tìm kiếm và xóa trong danh sách

Xét vòng lặp xóa lần lượt các phần tử thỏa điều kiện khỏi một danh sách mảng:

~~~text
i = 0
while i < length(A):
    if should_remove(A[i]):
        remove_at(A, i)
    else:
        i = i + 1
~~~

Nếu remove_at phải dịch chuyển các phần tử phía sau để lấp chỗ trống, một lần xóa có thể tốn \(O(n)\). Nếu vòng lặp xóa \(O(n)\) phần tử, cận xấu nhất có thể là \(O(n^2)\).

Một cách khác là tạo danh sách mới và chỉ thêm những phần tử cần giữ:

~~~text
kept = []
for item in A:
    if not should_remove(item):
        kept.append(item)
~~~

Nếu kiểm tra điều kiện có chi phí \(O(1)\) và thao tác thêm có chi phí khấu hao \(O(1)\), tổng thời gian là \(O(n)\), cùng với \(O(n)\) bộ nhớ cho danh sách mới.

Hai đoạn mã có thể tạo ra cùng kết quả nhưng có chi phí rất khác nhau vì thao tác xóa ở giữa mảng phải dịch chuyển dữ liệu. Khi phân tích vòng lặp, cần xem cả tác động của thao tác lên trạng thái và kích thước cấu trúc dữ liệu ở các lượt sau.

## 9. Chi phí I/O bên trong vòng lặp

Một lượt lặp có thể đọc hoặc ghi dữ liệu bên ngoài bộ nhớ chính. Nếu mỗi lượt đọc một khối dữ liệu kích thước \(B\), cần phân biệt:

- Số lần gọi thao tác đọc.
- Tổng số byte hoặc phần tử được đọc.
- Số khối I/O thực sự truyền giữa các tầng lưu trữ.

Ví dụ:

~~~text
for each record in file:
    read_record()
    process(record)
~~~

Nếu tệp có \(N\) bản ghi và mỗi bản ghi được đọc đúng một lần, tổng dữ liệu đọc tỷ lệ với kích thước tệp. Trong mô hình I/O theo khối, nếu có \(n\) phần tử và mỗi khối chứa \(B\) phần tử, quét tuần tự cần \(\Theta(n/B)\) lần truyền khối.

Nếu thân vòng lặp thực hiện truy cập ngẫu nhiên đến một vị trí trên đĩa hoặc gửi một yêu cầu mạng tuần tự, chi phí mỗi lượt có thể lớn hơn nhiều so với phép toán RAM. Khi đó, cần mô hình hóa độ trễ hoặc số lần truyền dữ liệu, không chỉ đếm số lượt lặp.

## 10. Phân biệt chi phí tệ nhất, kỳ vọng và khấu hao trong vòng lặp

Một thao tác trong thân vòng lặp có thể có nhiều loại bảo đảm.

### Chi phí tệ nhất của từng lượt

Nếu mỗi lượt có cận xấu nhất \(O(g(i))\), thì tổng cận xấu nhất có thể viết:

\[
T(n)=O\left(\sum_{i=1}^{n}g(i)\right)
\]

Đây là cách an toàn khi cần bảo đảm cho mọi đầu vào, nhưng có thể khá lỏng nếu các trường hợp xấu nhất của từng lượt không thể đồng thời xảy ra.

### Chi phí kỳ vọng

Nếu thao tác có chi phí ngẫu nhiên hoặc dữ liệu được lấy theo một phân bố cụ thể, ta có thể tính:

\[
\mathbb E[T(n)]
=\sum_{i=1}^{n}\mathbb E[C_i]
\]

Phải nêu rõ nguồn ngẫu nhiên và phân bố. Không được biến một cận kỳ vọng thành bảo đảm cho từng lần chạy.

### Chi phí khấu hao

Với thao tác thêm vào mảng động, một lần mở rộng có thể tốn \(O(n)\), nhưng tổng chi phí của \(n\) lần thêm là \(O(n)\) dưới chính sách tăng dung lượng theo hệ số cố định. Khi đặt thao tác thêm trong vòng lặp \(n\) lần, ta có thể kết luận tổng chi phí khấu hao \(O(n)\).

Khấu hao là bảo đảm cho chuỗi thao tác trong trường hợp xấu nhất, không phải kỳ vọng xác suất. Cần nêu rõ chuỗi thao tác và trạng thái ban đầu của cấu trúc dữ liệu.

## 11. Ví dụ tổng hợp: xây dựng danh sách kết quả

Giả sử cần lọc \(n\) bản ghi, mỗi bản ghi có kích thước cố định, rồi tạo danh sách các bản ghi đạt điều kiện.

~~~text
result = []
for record in records:
    if valid(record):
        result.append(record)
~~~

Giả sử:

- valid(record) tốn \(O(1)\).
- Có \(n\) bản ghi.
- append vào mảng động có chi phí khấu hao \(O(1)\).

Chi phí kiểm tra là \(O(n)\). Có tối đa \(n\) lần thêm, tổng chi phí khấu hao là \(O(n)\). Do đó tổng thời gian là \(O(n)\), và danh sách kết quả dùng tối đa \(O(n)\) bộ nhớ.

Nếu thay append bằng chèn vào đầu:

~~~text
result = []
for record in records:
    if valid(record):
        result.insert(0, record)
~~~

Mỗi lần chèn có thể dịch chuyển toàn bộ phần tử đã có. Trong trường hợp mọi bản ghi đều hợp lệ, tổng số lần dịch chuyển là:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2)
\]

Chỉ thay đổi vị trí chèn đã làm tổng chi phí tăng từ tuyến tính lên bậc hai. Đây là lý do phải phân tích thao tác cụ thể được gọi trong thân vòng lặp.

## 12. Những lỗi thường gặp

- **Đếm số lượt lặp rồi kết luận ngay:** chỉ đúng khi chi phí mỗi lượt bị chặn bởi hằng số.
- **Bỏ qua lời gọi hàm:** phải phân tích hàm được gọi theo kích thước đối số.
- **Coi mọi thao tác trên mảng đều \(O(1)\):** truy cập theo chỉ số thường hằng số, nhưng chèn hoặc xóa ở đầu có thể cần dịch chuyển \(O(n)\) phần tử.
- **Coi nối chuỗi luôn hằng số:** chuỗi bất biến có thể cần sao chép toàn bộ nội dung hiện tại.
- **Bỏ qua thay đổi kích thước cấu trúc:** chi phí thao tác ở lượt sau có thể phụ thuộc số phần tử đã thêm hoặc xóa ở các lượt trước.
- **Cộng cận tệ nhất từng lượt quá máy móc:** kết quả có thể đúng nhưng lỏng nếu các trường hợp xấu nhất không thể cùng xảy ra.
- **Nhầm khấu hao với kỳ vọng:** khấu hao là bảo đảm trên chuỗi thao tác, còn kỳ vọng cần phân bố xác suất.
- **Đếm số cặp vòng lặp nhưng quên chi phí thân trong:** tổng số cặp không phải tổng số thao tác nếu thân trong có chi phí phụ thuộc \(i,j\).
- **Bỏ qua I/O:** một lần đọc mạng hoặc đĩa không tương đương một phép gán trong mô hình RAM.
- **Không nêu giả định:** kết luận phụ thuộc vào ngôn ngữ, thư viện, cấu trúc dữ liệu và mô hình chi phí.

## 13. Quy trình phân tích chi phí thân vòng lặp

Khi gặp một vòng lặp, hãy thực hiện:

1. Xác định chính xác số lượt lặp theo kích thước đầu vào.
2. Liệt kê các câu lệnh và lời gọi hàm trong thân.
3. Tra cứu hoặc suy ra chi phí của từng thao tác theo cấu trúc dữ liệu và kích thước đối số.
4. Xác định chi phí mỗi lượt phụ thuộc vào chỉ số, dữ liệu hay trạng thái hiện tại.
5. Viết tổng chi phí theo từng lượt; với vòng lặp lồng nhau, dùng tổng lồng nhau.
6. Chọn trường hợp xấu nhất, tốt nhất, kỳ vọng hoặc khấu hao phù hợp.
7. Tính hoặc chặn tổng bằng các công thức tổng quen thuộc.
8. Cộng chi phí khởi tạo, cấp phát, chuyển đổi và I/O nếu thuộc phạm vi bài toán.
9. Rút gọn thành \(O\), \(\Omega\) hoặc \(\Theta\), nêu rõ tài nguyên và giả định.
10. Nếu kết quả dùng cho triển khai, đo thực nghiệm để kiểm tra các hằng số và nút thắt thực tế.

## Kết luận

Số lượt lặp chỉ là một phần của chi phí. Tổng thời gian còn phụ thuộc vào công việc được thực hiện ở mỗi lượt, và công việc đó có thể thay đổi theo chỉ số, nội dung đầu vào hoặc trạng thái cấu trúc dữ liệu. Cách phân tích đúng là viết tổng \(\sum_i C_i\), hoặc tổng lồng nhau cho các vòng lặp nhiều tầng, rồi mới rút gọn bằng công thức tổng và cận tiệm cận.

Các thao tác như tìm kiếm tuyến tính, chèn hoặc xóa trong mảng, nối chuỗi bất biến và I/O có thể khiến thân vòng lặp đắt hơn hằng số. Ngược lại, cấu trúc dữ liệu phù hợp, bộ dựng chuỗi hoặc phân tích khấu hao có thể giảm tổng chi phí của cả chuỗi thao tác. Luôn phân tích đúng thao tác, trạng thái và loại bảo đảm trước khi kết luận độ phức tạp của vòng lặp.
