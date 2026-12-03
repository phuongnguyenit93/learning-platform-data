# Chi phí tiền xử lý, một truy vấn và cả chuỗi truy vấn

Khi một thuật toán xử lý cùng một tập dữ liệu nhiều lần, chi phí không chỉ nằm ở thao tác trả lời từng truy vấn. Hệ thống có thể phải đọc dữ liệu, sắp xếp, lập chỉ mục, xây bảng tổng hợp hoặc nạp dữ liệu vào bộ nhớ trước khi truy vấn đầu tiên được thực hiện. Những công việc ban đầu đó là **chi phí tiền xử lý**. Đổi lại, mỗi truy vấn sau đó có thể được trả lời nhanh hơn.

Để đánh giá đúng một giải pháp, cần xem xét toàn bộ vòng đời sử dụng dữ liệu: chi phí chuẩn bị, chi phí của một truy vấn, số lượng và loại truy vấn, chi phí cập nhật dữ liệu, cùng bộ nhớ cần giữ cho cấu trúc đã chuẩn bị. Một phương pháp có tiền xử lý đắt có thể không phù hợp với một truy vấn duy nhất nhưng lại rất hiệu quả khi phục vụ hàng nghìn truy vấn trên cùng dữ liệu.

## 1. Mô hình chi phí cho một khối lượng công việc

Giả sử dữ liệu đầu vào có kích thước \(n\), hệ thống thực hiện \(k\) truy vấn trên dữ liệu đó. Ta ký hiệu:

- \(P(n)\): chi phí tiền xử lý dữ liệu kích thước \(n\).
- \(Q_i(n)\): chi phí trả lời truy vấn thứ \(i\), có thể phụ thuộc loại truy vấn và trạng thái dữ liệu.
- \(U_j(n)\): chi phí cập nhật dữ liệu hoặc cấu trúc tiền xử lý ở lần cập nhật thứ \(j\).
- \(R(n,k)\): chi phí bổ sung của việc quản lý, lưu trữ, truyền dữ liệu hoặc tạo kết quả nếu chưa được tính trong các thành phần trên.

Nếu dữ liệu không thay đổi trong suốt chuỗi truy vấn, tổng chi phí có thể được mô tả bằng:

\[
T(n,k) = P(n) + \sum_{i=1}^{k} Q_i(n) + R(n,k)
\]

Nếu dữ liệu có cập nhật, cần tính thêm chi phí cập nhật và ảnh hưởng của chúng đến chỉ mục hoặc cấu trúc đã xây dựng:

\[
T(n,k,u) =
P(n) +
\sum_{i=1}^{k} Q_i(n) +
\sum_{j=1}^{u} U_j(n) +
R(n,k,u)
\]

Trong đó \(u\) là số lần cập nhật. Công thức là một mô hình kế toán chi phí: mỗi công việc cần được tính đúng một lần, và cần nêu rõ thành phần nào đã bao gồm đọc đầu vào, ghi kết quả hoặc I/O.

Khi không có cập nhật và các truy vấn có chi phí gần như nhau \(Q(n)\), ta thường viết:

\[
T(n,k) = P(n) + kQ(n)
\]

Chi phí trung bình trên mỗi truy vấn trong cả chuỗi là:

\[
\overline{C}(n,k) = \frac{T(n,k)}{k}
= \frac{P(n)}{k} + Q(n)
\]

Công thức cho thấy chi phí tiền xử lý được phân bổ trên số truy vấn. Khi \(k\) tăng, phần \(P(n)/k\) giảm. Nếu chỉ có một truy vấn, toàn bộ \(P(n)\) được gánh bởi truy vấn đó. Nếu có rất nhiều truy vấn trên dữ liệu ổn định, chi phí chuẩn bị có thể trở nên nhỏ so với tổng chi phí phục vụ.

Không nên hiểu công thức này là mọi truy vấn đều thực sự có cùng thời gian. Nếu một truy vấn trả về một kết quả còn truy vấn khác trả về hàng triệu phần tử, chi phí của chúng có thể khác nhau đáng kể. Khi đó phải giữ tổng \(\sum_i Q_i(n)\), hoặc nhóm các truy vấn theo loại và tần suất.

## 2. Chi phí của một truy vấn và chi phí của cả chuỗi

Có ba góc nhìn thường gặp:

**Một truy vấn độc lập.** Nếu dữ liệu chỉ được dùng một lần, giải pháp đơn giản không cần tiền xử lý có thể tốt hơn. Ta so sánh chi phí đọc dữ liệu và trả lời trực tiếp với tổng chi phí xây dựng cấu trúc cộng với truy vấn.

**Nhiều truy vấn trên dữ liệu cố định.** Nếu dữ liệu được tái sử dụng, tiền xử lý có thể giảm chi phí lặp lại. Chỉ mục, bảng băm, mảng tổng tiền tố hoặc cấu trúc cây là các ví dụ thường gặp.

**Một chuỗi truy vấn xen kẽ cập nhật.** Nếu dữ liệu thay đổi, cấu trúc tiền xử lý phải được cập nhật, xây lại hoặc chấp nhận kết quả cũ. Chi phí cập nhật có thể làm mất lợi ích của việc truy vấn nhanh.

Một sai lầm phổ biến là chỉ so sánh độ phức tạp của một truy vấn, chẳng hạn \(O(1)\) với \(O(n)\), mà bỏ qua chi phí tạo ra cấu trúc giúp đạt \(O(1)\). Một truy vấn \(O(1)\) sau khi xây chỉ mục \(O(n)\) không có nghĩa toàn bộ công việc là \(O(1)\). Với \(k\) truy vấn, tổng chi phí phải tính cả hai giai đoạn.

## 3. Ví dụ: tìm kiếm lặp lại trong một mảng chưa sắp xếp

Giả sử có một mảng gồm \(n\) phần tử và cần kiểm tra xem một giá trị có xuất hiện hay không. Mảng không thay đổi trong quá trình truy vấn.

**Cách 1: quét tuyến tính cho từng truy vấn.**

Mỗi truy vấn có thể phải xem tối đa \(n\) phần tử, nên chi phí xấu nhất là \(O(n)\). Với \(k\) truy vấn:

\[
T_{\text{quét}}(n,k) = O(kn)
\]

Cách này gần như không có chi phí tiền xử lý và cần rất ít bộ nhớ phụ. Nó phù hợp khi số truy vấn nhỏ hoặc dữ liệu chỉ được dùng một lần.

**Cách 2: xây tập hợp tra cứu một lần.**

Ta đưa các phần tử vào một tập hợp hỗ trợ tra cứu bằng bảng băm:

~~~python
def prepare(values):
    return set(values)

def contains(index, target):
    return target in index
~~~

Với bảng băm được triển khai phù hợp, việc xây tập hợp có chi phí kỳ vọng \(O(n)\), còn mỗi truy vấn thành viên có chi phí kỳ vọng \(O(1)\). Tổng chi phí kỳ vọng cho \(k\) truy vấn là:

\[
\mathbb{E}[T_{\text{băm}}(n,k)] = O(n+k)
\]

Bộ nhớ phụ cần thiết cho tập hợp là \(O(n)\). Chi phí truy vấn \(O(1)\) là kỳ vọng theo giả định về phân bố và hành vi của hàm băm; không nên trình bày nó như một bảo đảm thời gian xấu nhất cho mọi cách triển khai và mọi đầu vào.

**Khi nào tiền xử lý có lợi?**

Nếu dùng các cận đơn giản, quét tuyến tính tốn tỷ lệ với \(kn\), còn xây tập hợp rồi tra cứu tốn tỷ lệ với \(n+k\). Khi \(k\) lớn, cách thứ hai có lợi vì công việc quét toàn bộ mảng không bị lặp lại cho mỗi truy vấn. Khi \(k=1\), việc xây cấu trúc phụ có thể không đáng giá, đặc biệt nếu bộ nhớ là giới hạn quan trọng.

Cần lưu ý rằng chi phí thực tế còn phụ thuộc hằng số, thời gian cấp phát, phân bố khóa, kích thước bộ nhớ đệm và cách dữ liệu được lưu. Với mảng nhỏ, quét tuần tự có thể nhanh hơn bảng băm dù có bậc tăng trưởng kém hơn, bởi truy cập tuần tự rẻ và ít chi phí khởi tạo. Phân tích tiệm cận mô tả xu hướng khi quy mô tăng; đo thực nghiệm giúp xác định điểm chuyển đổi trên môi trường cụ thể.

## 4. Ví dụ: sắp xếp trước để trả lời tìm kiếm nhị phân

Một lựa chọn khác là sắp xếp mảng trước, sau đó dùng tìm kiếm nhị phân:

~~~python
def prepare(values):
    return sorted(values)

def contains(sorted_values, target):
    lo = 0
    hi = len(sorted_values) - 1

    while lo <= hi:
        mid = lo + (hi - lo) // 2
        if sorted_values[mid] == target:
            return True
        if sorted_values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1

    return False
~~~

Với một thuật toán sắp xếp so sánh hiệu quả, chi phí tiền xử lý thường là \(O(n\log n)\). Mỗi truy vấn tìm kiếm nhị phân cần \(O(\log n)\) phép so sánh. Tổng chi phí cho \(k\) truy vấn là:

\[
T_{\text{sắp xếp}}(n,k)
= O(n\log n + k\log n)
\]

So với quét tuyến tính \(O(kn)\), phương pháp này có thể phù hợp khi cần nhiều truy vấn trên cùng dữ liệu. Nó còn có lợi thế là dữ liệu đã được sắp xếp có thể phục vụ những thao tác khác như tìm cận dưới, cận trên hoặc lấy một khoảng giá trị.

Tuy nhiên, nếu chỉ có một truy vấn, sắp xếp toàn bộ mảng có thể tốn nhiều công việc hơn một lần quét. Nếu mảng cần giữ nguyên thứ tự ban đầu, việc sắp xếp còn cần bản sao hoặc phải lưu thêm thông tin vị trí. Nếu có cập nhật thường xuyên, việc duy trì thứ tự có thể phát sinh chi phí chèn, xóa hoặc sắp xếp lại.

## 5. Ví dụ: mảng tổng tiền tố cho truy vấn tổng đoạn

Giả sử cần trả lời nhiều truy vấn dạng: tính tổng các phần tử từ vị trí \(l\) đến \(r\) trong một mảng số. Nếu mỗi lần truy vấn đều cộng từng phần tử, chi phí là \(O(n)\) trong trường hợp đoạn dài \(n\).

Ta có thể tiền xử lý mảng tổng tiền tố:

\[
prefix[0] = 0
\]

\[
prefix[i+1] = prefix[i] + values[i]
\]

Khi đó tổng đoạn nửa mở \([l,r)\) được tính bằng:

\[
sum(l,r) = prefix[r] - prefix[l]
\]

Cài đặt:

~~~python
def build_prefix(values):
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    return prefix

def range_sum(prefix, left, right):
    return prefix[right] - prefix[left]
~~~

Với \(n\) phần tử:

- Tiền xử lý: \(O(n)\) phép cộng.
- Bộ nhớ phụ: \(O(n)\) phần tử cho mảng tiền tố.
- Mỗi truy vấn tổng đoạn: \(O(1)\) phép trừ.
- \(k\) truy vấn: \(O(k)\) sau khi đã tiền xử lý.

Tổng chi phí là:

\[
T(n,k) = O(n+k)
\]

Nếu không tiền xử lý, \(k\) truy vấn có thể tốn \(O(kn)\) trong trường hợp mỗi truy vấn yêu cầu cộng một đoạn dài tuyến tính theo \(n\). Mảng tổng tiền tố đổi thêm bộ nhớ và một lượt chuẩn bị để giảm chi phí của mỗi truy vấn.

Đây là ví dụ điển hình của việc biến một phép tính lặp lại thành dữ liệu có thể tái sử dụng. Lợi ích chỉ còn nguyên khi mảng không thay đổi. Nếu một phần tử thay đổi, nhiều giá trị tiền tố phía sau có thể phải cập nhật; với cập nhật thường xuyên, cấu trúc như Fenwick tree hoặc segment tree có thể phù hợp hơn vì cân bằng chi phí truy vấn và cập nhật.

## 6. Điểm hòa vốn của tiền xử lý

Một cấu trúc tiền xử lý có lợi khi tổng chi phí của nó thấp hơn phương án không tiền xử lý. Giả sử:

- Phương án trực tiếp có chi phí \(D(n)\) cho mỗi truy vấn.
- Phương án có tiền xử lý có chi phí \(P(n)\), sau đó mỗi truy vấn tốn \(Q(n)\).

Ta so sánh:

\[
kD(n) \quad \text{và} \quad P(n)+kQ(n)
\]

Nếu \(D(n)>Q(n)\), tiền xử lý bắt đầu có lợi khi:

\[
k > \frac{P(n)}{D(n)-Q(n)}
\]

Đây là điểm hòa vốn theo mô hình chi phí đã chọn. Trong thực tế, các hàm có hằng số và chi phí phụ, nên điểm hòa vốn đo được có thể khác điểm ước lượng từ ký pháp tiệm cận.

Ví dụ, nếu một lần quét trực tiếp cần khoảng \(n\) thao tác, tiền xử lý cần \(3n\) thao tác và mỗi truy vấn sau đó cần 5 thao tác, ta có:

\[
kn > 3n + 5k
\]

Với \(n>5\), điều kiện này tương đương:

\[
k > \frac{3n}{n-5}
\]

Khi \(n\) lớn, ngưỡng tiến gần 3 từ phía trên; vì \(k\) là số nguyên, mô hình này cần ít nhất 4 truy vấn. Nhưng nếu việc cấp phát bảng băm, cấp phát bộ nhớ hoặc đọc dữ liệu có chi phí lớn, số truy vấn thực tế cần để bù chi phí chuẩn bị có thể cao hơn.

Điểm hòa vốn không chỉ phụ thuộc \(n\) và \(k\). Nó còn phụ thuộc tỷ lệ truy vấn thành công, vị trí phần tử được tìm thấy, kích thước kết quả, tần suất cập nhật và phần cứng. Vì thế, hãy xem công thức là công cụ lập mô hình, sau đó đo trên workload đại diện.

## 7. Truy vấn không đồng nhất: dùng tần suất và chi phí theo loại

Không phải mọi truy vấn đều có cùng chi phí hoặc cùng tần suất. Giả sử hệ thống có \(m\) loại truy vấn. Loại \(j\) xuất hiện \(k_j\) lần và có chi phí \(Q_j(n)\). Khi đó:

\[
T(n) = P(n) + \sum_{j=1}^{m} k_j Q_j(n)
\]

Nếu tổng số truy vấn là \(k=\sum_j k_j\), chi phí truy vấn trung bình theo workload là:

\[
\overline{Q}(n) =
\frac{1}{k}\sum_{j=1}^{m} k_jQ_j(n)
\]

Cách tính này hữu ích khi một hệ thống có truy vấn phổ biến và truy vấn hiếm. Ví dụ, một chỉ mục có thể làm truy vấn tra cứu theo khóa rất nhanh nhưng truy vấn thống kê toàn bộ dữ liệu vẫn cần quét nhiều bản ghi. Không nên lấy chi phí của loại truy vấn nhanh nhất để đại diện cho toàn bộ workload.

Nếu biết xác suất mỗi loại truy vấn xuất hiện là \(p_j\), với \(\sum_j p_j=1\), chi phí kỳ vọng của một truy vấn là:

\[
\mathbb{E}[Q(n)] = \sum_{j=1}^{m} p_j Q_j(n)
\]

Đây là kỳ vọng theo phân bố truy vấn đã giả định. Nếu phân bố thay đổi theo thời gian, chỉ mục hoặc bộ nhớ đệm tối ưu cho workload cũ có thể không còn phù hợp.

### Phân biệt chi phí bình quân, chi phí khấu hao và chi phí kỳ vọng

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Chi phí bình quân của workload** là tổng chi phí quan sát hoặc mô hình hóa của một chuỗi cụ thể chia cho số truy vấn. Công thức \(P(n)/k+Q(n)\) phân bổ chi phí chuẩn bị của chính chuỗi đó lên từng truy vấn.
- **Chi phí khấu hao** (*amortized cost*) là cận bình quân được chứng minh cho một chuỗi thao tác, thường áp dụng cho mọi chuỗi hợp lệ có độ dài \(k\). Phân tích khấu hao không cần giả định thao tác được chọn ngẫu nhiên. Có thể dùng phương pháp tổng hợp, kế toán hoặc thế năng để chứng minh tổng chi phí của chuỗi bị chặn.
- **Chi phí kỳ vọng** (*expected cost*) là trung bình theo một phân bố xác suất của đầu vào hoặc lựa chọn ngẫu nhiên của thuật toán. Kết luận phụ thuộc vào phân bố và giả định xác suất đã nêu.

Việc chia chi phí tiền xử lý cho số truy vấn giúp hiểu chi phí của một workload cố định. Để tuyên bố một cận khấu hao tổng quát, vẫn cần chứng minh cận đó đúng cho mọi chuỗi thao tác thuộc mô hình đã xác định.

Một truy vấn cũng có thể trả về nhiều kết quả. Nếu phải xuất hoặc truyền \(z\) phần tử, riêng công việc tạo và chuyển kết quả đã cần ít nhất \(\Omega(z)\) thời gian theo mô hình tính từng phần tử. Vì vậy, chỉ mục có thể giảm chi phí tìm kiếm nhưng không thể làm cho việc xuất một kết quả rất lớn trở thành \(O(1)\).

## 8. Dữ liệu thay đổi: chi phí duy trì cấu trúc đã tiền xử lý

Tiền xử lý thường dựa trên giả định dữ liệu ổn định. Khi dữ liệu thay đổi, ta cần xác định cấu trúc có thể cập nhật cục bộ hay phải xây lại.

Có ba chiến lược thường gặp:

- **Xây lại toàn bộ:** đơn giản về logic nhưng có thể tốn \(O(n)\), \(O(n\log n)\) hoặc nhiều hơn tùy cấu trúc. Phù hợp khi cập nhật hiếm và việc xây lại không nằm trên đường xử lý nhạy thời gian.
- **Cập nhật gia tăng:** chỉ thay đổi phần cấu trúc bị ảnh hưởng. Cách này giảm chi phí cập nhật trung bình nhưng thường phức tạp hơn và cần chứng minh cấu trúc vẫn nhất quán.
- **Tiền xử lý lười:** chỉ xây phần dữ liệu cần thiết khi truy vấn đầu tiên hoặc khi một vùng dữ liệu được truy cập. Cách này tránh chuẩn bị phần không dùng đến, nhưng có thể làm truy vấn đầu tiên chậm hơn.

Ví dụ, với mảng tổng tiền tố, thay đổi giá trị tại vị trí \(i\) ảnh hưởng đến mọi tổng tiền tố từ \(i+1\) trở đi nếu cập nhật trực tiếp mảng. Nếu có nhiều cập nhật và truy vấn xen kẽ, Fenwick tree hỗ trợ cập nhật và truy vấn tổng tiền tố trong \(O(\log n)\); segment tree cũng hỗ trợ các thao tác tương tự với một số dạng truy vấn đoạn. Cấu trúc phù hợp phụ thuộc loại thao tác và chi phí cần tối ưu.

Một bộ nhớ đệm (*cache*) cũng là dạng tiền xử lý theo nhu cầu. Lần đầu tính một kết quả có thể tốn nhiều thời gian; các lần sau đọc kết quả đã lưu nhanh hơn. Nhưng khi dữ liệu nguồn thay đổi, kết quả lưu có thể lỗi thời. Vì vậy, cần mô hình hóa chi phí vô hiệu hóa, cập nhật hoặc tính lại cache, cũng như dung lượng bộ nhớ cần thiết.

## 9. Chi phí bộ nhớ và I/O của giai đoạn tiền xử lý

Một cấu trúc tiền xử lý có thể giảm thời gian truy vấn nhưng làm tăng bộ nhớ. Chẳng hạn, bảng băm, chỉ mục đảo, mảng tổng tiền tố hoặc bảng quy hoạch động đều lưu thêm thông tin để tránh tính lại.

Khi đánh giá, cần tính ít nhất:

- Bộ nhớ của dữ liệu gốc.
- Bộ nhớ bổ sung để lưu chỉ mục hoặc bảng tổng hợp.
- Bộ nhớ tạm thời trong lúc xây cấu trúc.
- Chi phí ghi cấu trúc ra đĩa và đọc lại nếu nó được lưu bền vững.
- Chi phí cập nhật hoặc tái tạo khi dữ liệu nguồn thay đổi.

Nếu cấu trúc tiền xử lý lớn hơn RAM, truy vấn có thể phải truy cập nhiều khối từ thiết bị lưu trữ. Khi đó một chỉ mục nhỏ hơn, bố trí dữ liệu theo khối hoặc xử lý truy vấn theo lô có thể cho kết quả tốt hơn.

Với dữ liệu được phục vụ qua mạng, tiền xử lý cũng có thể giảm số byte truyền. Ví dụ, máy chủ có thể tạo một bản tóm tắt hoặc chỉ mục để gửi cho máy khách thay vì gửi toàn bộ dữ liệu cho mỗi truy vấn. Tuy nhiên, chi phí xây dựng, đồng bộ và cập nhật bản tóm tắt cũng phải được tính vào toàn bộ workload.

## 10. Đo riêng tiền xử lý, truy vấn và cả chuỗi

Khi đo hiệu năng, không nên chỉ ghi một con số tổng mà không nói rõ nó bao gồm giai đoạn nào. Một benchmark có thể báo cáo riêng:

1. Thời gian đọc và chuẩn bị dữ liệu.
2. Thời gian xây chỉ mục hoặc cấu trúc tiền xử lý.
3. Thời gian của một truy vấn sau khi cấu trúc đã sẵn sàng.
4. Thời gian của một chuỗi \(k\) truy vấn.
5. Thời gian và chi phí cập nhật nếu dữ liệu thay đổi.
6. Bộ nhớ đỉnh và lượng dữ liệu đọc ghi trong từng giai đoạn.

Cần quyết định đo truy vấn đầu tiên hay truy vấn sau khi đã làm nóng cache. Nếu lần truy vấn đầu tiên kích hoạt nạp dữ liệu, biên dịch JIT hoặc tạo cache, chi phí đó có thể đáng kể. Đo riêng trạng thái lạnh (*cold start*) và trạng thái nóng (*warm state*) giúp giải thích sự khác biệt.

Một quy trình đo thực nghiệm hợp lý:

- Chuẩn bị dữ liệu có kích thước và phân bố gần với dữ liệu thực tế.
- Đo riêng thời gian tiền xử lý, ghi nhận bộ nhớ cấu trúc được tạo.
- Chạy các truy vấn đại diện theo đúng tỷ lệ xuất hiện trong workload.
- Đo tổng thời gian cho nhiều giá trị \(k\), chẳng hạn 1, 10, 100 và 1.000 truy vấn.
- Thử thêm chuỗi có cập nhật nếu hệ thống thực tế có cập nhật.
- Lặp lại trong điều kiện tương tự, báo cáo trung vị hoặc phân vị phù hợp.
- Ghi rõ phần cứng, phiên bản phần mềm, kích thước dữ liệu, cách tạo dữ liệu và trạng thái cache.

Đồ thị tổng thời gian theo số truy vấn thường cho thấy điểm hòa vốn. Phương án trực tiếp có thể bắt đầu với chi phí thấp rồi tăng nhanh theo \(k\); phương án tiền xử lý bắt đầu cao hơn nhưng có độ dốc nhỏ hơn. Giao điểm giữa hai đường là vùng mà lựa chọn có thể đổi từ phương án này sang phương án khác.

## 11. Chọn chiến lược theo cách dữ liệu được sử dụng

Khi quyết định có nên tiền xử lý hay không, hãy trả lời các câu hỏi:

- Dữ liệu có được sử dụng một lần hay tái sử dụng qua nhiều truy vấn?
- Số truy vấn dự kiến là bao nhiêu, và phân bố truy vấn có ổn định không?
- Dữ liệu có thay đổi trong khi phục vụ truy vấn không?
- Chi phí xây dựng và duy trì chỉ mục là bao nhiêu?
- Bộ nhớ bổ sung có nằm trong giới hạn không?
- Cấu trúc có làm giảm I/O hoặc truyền dữ liệu hay chỉ chuyển chi phí sang một nơi khác?
- Truy vấn có cần kết quả chính xác tức thời hay có thể chấp nhận cập nhật trễ?
- Có thể đo workload thực tế để xác định điểm hòa vốn không?

Một truy vấn đơn lẻ thường ưu tiên cách trực tiếp, đơn giản và ít bộ nhớ. Một tập truy vấn lớn trên dữ liệu ổn định thường có lợi từ tiền xử lý. Một workload nhiều cập nhật cần cân bằng cả chi phí truy vấn lẫn chi phí duy trì cấu trúc. Không có lựa chọn tối ưu cho mọi phân bố workload.

## 12. Tự kiểm tra

**Câu 1.** Một thuật toán cần \(O(n)\) thời gian để xây chỉ mục và mỗi truy vấn sau đó tốn \(O(1)\). Tổng chi phí cho \(k\) truy vấn là bao nhiêu?

**Gợi ý:** \(O(n+k)\), chưa tính chi phí đọc/ghi bổ sung nếu mô hình yêu cầu tính riêng.

**Câu 2.** Vì sao không thể nói một truy vấn tìm kiếm bằng bảng băm luôn có tổng chi phí \(O(1)\)?

**Gợi ý:** Cần tính chi phí xây bảng băm. \(O(1)\) là chi phí kỳ vọng của một lần tra cứu theo giả định phù hợp, còn tổng workload gồm cả tiền xử lý và mọi truy vấn.

**Câu 3.** Một mảng có \(n\) phần tử được dùng để trả lời nhiều truy vấn tổng đoạn. Mảng tổng tiền tố giúp giảm chi phí nào và phải trả thêm chi phí gì?

**Gợi ý:** Xây mảng tiền tố trong \(O(n)\), dùng thêm \(O(n)\) bộ nhớ, đổi lại mỗi truy vấn tổng đoạn chỉ cần \(O(1)\).

**Câu 4.** Một chỉ mục được xây trong \(O(n\log n)\) và truy vấn mỗi lần \(O(\log n)\). So với quét tuyến tính \(O(n)\) mỗi truy vấn, khi nào chỉ mục có khả năng có lợi?

**Gợi ý:** Khi số truy vấn đủ lớn để chi phí chuẩn bị được bù bởi phần tiết kiệm ở từng truy vấn; điểm hòa vốn phụ thuộc hằng số, dữ liệu và môi trường.

**Câu 5.** Nếu dữ liệu thay đổi thường xuyên, vì sao cấu trúc tiền xử lý có thể không còn hiệu quả?

**Gợi ý:** Cần cập nhật hoặc xây lại cấu trúc. Tổng chi phí phải tính cả truy vấn lẫn cập nhật; lợi ích của truy vấn nhanh có thể bị chi phí duy trì triệt tiêu.

**Câu 6.** Khi benchmark một hệ thống truy vấn có chỉ mục, vì sao nên đo riêng tiền xử lý và chuỗi truy vấn?

**Gợi ý:** Tách giai đoạn cho thấy chi phí khởi tạo, chi phí biên của truy vấn và điểm hòa vốn theo số lượng truy vấn; một con số tổng duy nhất không giải thích được workload nào phù hợp.

