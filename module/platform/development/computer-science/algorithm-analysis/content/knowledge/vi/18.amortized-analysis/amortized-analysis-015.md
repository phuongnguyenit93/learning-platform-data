# Bảo đảm khấu hao không giới hạn độ trễ của từng thao tác

Một cấu trúc dữ liệu có thể thực hiện rất nhiều thao tác nhanh và thỉnh thoảng có một thao tác tốn kém. Phân tích khấu hao chứng minh rằng tổng chi phí của cả chuỗi thao tác vẫn được kiểm soát. Tuy nhiên, bảo đảm này không có nghĩa mỗi thao tác riêng lẻ đều nhanh.

Ví dụ, thêm phần tử vào mảng động thường chỉ ghi một ô, nhưng khi mảng đầy, thao tác thêm phải cấp phát vùng nhớ mới và sao chép các phần tử cũ. Tổng chi phí của \(N\) lần thêm có thể là \(O(N)\), tức chi phí khấu hao \(O(1)\) mỗi lần, dù một lần thêm cụ thể vẫn có thể tốn \(O(N)\).

Sự khác biệt này quan trọng khi đánh giá hệ thống tương tác, dịch vụ trực tuyến hoặc hệ thống thời gian thực. Thời gian trung bình trên một chuỗi thao tác không tự bảo đảm giới hạn độ trễ cho từng yêu cầu.

## 1. Bảo đảm khấu hao nói về tổng chi phí

Xét một chuỗi \(N\) thao tác hợp lệ:

\[
\sigma=(op_1,op_2,\ldots,op_N).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác \(op_i\). Tổng chi phí thực tế:

\[
C_N=\sum_{i=1}^{N}c_i.
\]

Một phân tích khấu hao chứng minh tồn tại một cận \(a\) sao cho:

\[
\boxed{C_N\le aN+b}
\]

với \(a,b\) là các hằng số không phụ thuộc vào chuỗi thao tác cụ thể trong miền đã xét. Khi đó, tổng chi phí của \(N\) thao tác là \(O(N)\), và chi phí khấu hao trên mỗi thao tác bị chặn bởi \(O(1)\).

Đây là một bảo đảm cho **tổng của chuỗi**. Nó không khẳng định:

\[
c_i\le a+b
\]

cho từng thao tác. Một vài giá trị \(c_i\) có thể lớn hơn rất nhiều so với cận khấu hao, miễn là tổng chi phí của chuỗi vẫn thỏa cận.

Nói cách khác, phân tích khấu hao kiểm soát lượng công việc tích lũy qua nhiều thao tác. Nó không trực tiếp giới hạn thời gian hoàn thành của từng thao tác riêng lẻ.

## 2. Công thức thế năng cho thấy giới hạn này

Trong phương pháp thế năng, gọi \(D_i\) là trạng thái cấu trúc dữ liệu sau thao tác thứ \(i\), và \(\Phi(D_i)\) là thế năng của trạng thái đó. Chi phí khấu hao của thao tác thứ \(i\) là:

\[
\widehat c_i
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Với thế năng không âm, cộng qua \(N\) thao tác ta có:

\[
\sum_{i=1}^{N}c_i
\le
\sum_{i=1}^{N}\widehat c_i+\Phi(D_0).
\]

Nếu mọi chi phí khấu hao đều không vượt quá một hằng số \(a\), thì:

\[
C_N\le aN+\Phi(D_0).
\]

Điều này cho cận tuyến tính theo số thao tác khi thế năng ban đầu bị chặn bởi hằng số.

Nhưng xét riêng một thao tác:

\[
\boxed{
c_i=\widehat c_i+\Phi(D_{i-1})-\Phi(D_i).
}
\]

Nếu thao tác tiêu thụ một lượng thế năng lớn, tức \(\Phi(D_{i-1})-\Phi(D_i)\) lớn, chi phí thực tế \(c_i\) có thể lớn dù \(\widehat c_i\) nhỏ. Thế năng tích lũy từ các thao tác trước đang thanh toán cho công việc của thao tác hiện tại.

Vì thế, giới hạn trên của chi phí khấu hao từng thao tác không đồng nghĩa với giới hạn trên tương ứng của chi phí thực tế từng thao tác.

## 3. Ví dụ: thêm phần tử vào mảng động

Xét mảng động có \(n\) phần tử và dung lượng \(m\). Khi \(n<m\), thao tác thêm chỉ ghi phần tử vào ô kế tiếp. Khi \(n=m\), mảng phải mở rộng, thường bằng cách cấp phát vùng có dung lượng \(2m\) và sao chép \(m\) phần tử cũ.

Ta dùng mô hình chi phí đếm một lần ghi hoặc sao chép một phần tử là một đơn vị:

- Không mở rộng: chi phí thực tế bằng 1.
- Mở rộng: sao chép \(m\) phần tử và ghi phần tử mới, chi phí \(m+1\).

### Một thao tác có độ trễ tuyến tính

Giả sử mảng đang có dung lượng \(m=1024\) và đã chứa đủ 1024 phần tử. Lần thêm tiếp theo phải sao chép 1024 phần tử rồi ghi phần tử mới:

\[
c_i=1024+1=1025.
\]

Nếu mỗi lần sao chép cần thời gian đáng kể, yêu cầu thêm này có thể chậm hơn nhiều so với các lần thêm thông thường. Khi dung lượng tăng theo cấp số nhân, tổng số phần tử được sao chép qua \(N\) lần thêm là \(O(N)\), nên:

\[
C_N=O(N).
\]

Do đó, chi phí khấu hao mỗi lần thêm là \(O(1)\), nhưng độ trễ của lần thêm kích hoạt mở rộng vẫn là \(O(m)\), tức \(O(n)\) theo số phần tử đang lưu.

### So sánh chi phí thực tế và chi phí khấu hao

| Loại thao tác | Chi phí thực tế | Chi phí khấu hao điển hình |
|---|---:|---:|
| Thêm khi còn chỗ | \(1\) | Bị chặn bởi hằng số |
| Thêm khi mảng đầy | \(m+1\) | Bị chặn bởi hằng số |
| Cả chuỗi \(N\) lần thêm | \(O(N)\) | \(O(N)\) tổng cộng |

Chi phí khấu hao phân bổ trước một phần chi phí sao chép cho các lần thêm trước đó. Khi mảng đầy, thế năng giảm và bù cho chi phí sao chép lớn. Điều này chứng minh hiệu quả tổng thể, nhưng không làm cho thao tác mở rộng diễn ra tức thời.

## 4. Ví dụ: bộ đếm nhị phân

Xét bộ đếm nhị phân bắt đầu từ 0, tăng dần một đơn vị và đủ độ rộng để không tràn trong chuỗi đang xét. Một thao tác INCREMENT đổi các bit 1 liên tiếp ở cuối thành 0, rồi đổi bit 0 đầu tiên tiếp theo thành 1.

Ví dụ:

~~~text
0111 -> 1000
~~~

Thao tác này đổi 4 bit. Với bộ đếm có \(k\) bit, một lần tăng có thể đổi đến \(k\) bit, nên chi phí xấu nhất của một thao tác là \(O(k)\).

Tuy nhiên, qua \(N\) lần tăng liên tiếp, bit thấp nhất đổi ở mỗi thao tác, bit thứ hai đổi sau mỗi 2 thao tác, bit thứ ba sau mỗi 4 thao tác, v.v. Bit ở vị trí \(j\), tính từ 0 ở phía phải, đổi không quá \(\lceil N/2^j\rceil\) lần. Chỉ có \(O(\log N)\) bit có thể được chạm tới, nên tổng số lần đổi bit bị chặn bởi:

\[
\sum_{j=0}^{\lfloor\log_2 N\rfloor}\left\lceil\frac{N}{2^j}\right\rceil
=O(N).
\]

Vì vậy tổng số lần đổi bit là \(O(N)\), và chi phí khấu hao của một lần tăng là \(O(1)\).

Ta cũng có thể chứng minh bằng thế năng. Chọn:

\[
\Phi(D)=\text{số bit 1 trong bộ đếm}.
\]

Giả sử một lần tăng có \(t\) bit 1 liên tiếp ở cuối. Thao tác đổi \(t\) bit 1 thành 0 và đổi bit 0 kế tiếp thành 1:

- Chi phí thực tế: \(c_i=t+1\) lần đổi bit.
- Thay đổi thế năng: \(\Delta\Phi_i=1-t\).

Do đó:

\[
\widehat c_i=(t+1)+(1-t)=2.
\]

Chi phí khấu hao của mọi lần tăng không vượt quá 2, nhưng một lần tăng có thể đổi nhiều bit và tốn \(O(k)\) thời gian thực tế.

## 5. Một thao tác chậm không làm mất bảo đảm khấu hao

Giả sử một chuỗi có 1000 thao tác:

- 999 thao tác đầu mỗi thao tác tốn 1 đơn vị.
- Thao tác cuối tốn 1000 đơn vị.

Tổng chi phí là:

\[
C_{1000}=999+1000=1999.
\]

Chi phí trung bình thực tế trên chuỗi là gần 2 đơn vị mỗi thao tác. Chuỗi vẫn có tổng chi phí \(O(N)\), nhưng thao tác cuối có chi phí lớn hơn nhiều so với chi phí trung bình.

Đây là tình huống điển hình của cấu trúc dữ liệu khấu hao: nhiều thao tác rẻ tích lũy khả năng thanh toán cho một thao tác tốn kém. Cận tổng vẫn đúng ngay cả khi chuỗi thao tác được chọn có chủ đích, miễn là chuỗi thuộc miền mà chứng minh khấu hao bao phủ.

## 6. Phân biệt khấu hao, trung bình và xấu nhất

Ba loại kết quả trả lời ba câu hỏi khác nhau:

| Loại phân tích | Câu hỏi | Cơ sở của bảo đảm |
|---|---|---|
| Xấu nhất cho một thao tác | Một thao tác riêng lẻ có thể tốn tối đa bao nhiêu? | Cực đại trên trạng thái và đầu vào hợp lệ |
| Trung bình/kỳ vọng | Chi phí trung bình theo phân bố đầu vào hoặc nguồn ngẫu nhiên là bao nhiêu? | Một mô hình xác suất được nêu rõ |
| Khấu hao | Tổng chi phí của mọi chuỗi \(N\) thao tác hợp lệ được chặn thế nào? | Chứng minh cho chuỗi thao tác, không cần xác suất |

Không nên dùng từ “trung bình” một cách mơ hồ. Chi phí khấu hao \(O(1)\) không phải là thời gian kỳ vọng \(O(1)\) theo phân bố ngẫu nhiên; nó là một cận trên cho chi phí tổng hợp trên chuỗi.

Ví dụ, mảng động tăng gấp đôi có thể có một lần thêm tốn \(O(n)\) nhưng chuỗi \(N\) lần thêm có tổng \(O(N)\) với mọi chuỗi thêm hợp lệ. Kết quả này mạnh hơn một kết quả kỳ vọng chỉ đúng trên dữ liệu ngẫu nhiên, nhưng vẫn không giới hạn độ trễ tối đa của từng lần thêm.

## 7. Độ trễ yêu cầu và chi phí khấu hao

Trong hệ thống xử lý yêu cầu, mỗi thao tác thường có một thời hạn hoặc mục tiêu độ trễ riêng. Chẳng hạn:

- Một yêu cầu API phải phản hồi trong một khoảng thời gian nhất định.
- Một khung hình phải được xử lý trước thời điểm hiển thị tiếp theo.
- Một tác vụ điều khiển phải hoàn thành trong deadline.
- Một gói tin phải được xử lý trong giới hạn thời gian để tránh trễ dây chuyền.

Nếu một thao tác thỉnh thoảng phải sao chép hàng triệu phần tử, chi phí khấu hao \(O(1)\) không bảo đảm thao tác đó hoàn thành trong deadline. Một chuỗi dài có thể có tổng chi phí tuyến tính nhưng vẫn chứa một đỉnh độ trễ lớn.

Các chỉ số như độ trễ lớn nhất, phân vị 99 (p99), p99.9 hoặc thời gian phản hồi trong tình huống tải cao cần được đánh giá riêng. Cận khấu hao không trực tiếp cho biết các phân vị này.

## 8. Khi nào cần bảo đảm xấu nhất cho từng thao tác?

Nếu hệ thống có deadline cứng hoặc không chấp nhận một thao tác đột biến quá chậm, cần một phân tích bổ sung. Một số lựa chọn:

### Chọn cấu trúc có thao tác xấu nhất bị chặn

Thay vì cấu trúc có thao tác thỉnh thoảng phải tái cấp phát toàn bộ, có thể dùng cấu trúc dữ liệu phân đoạn hoặc cấu trúc có giới hạn công việc cho mỗi thao tác. Đổi lại, chi phí truy cập, bộ nhớ hoặc độ phức tạp cài đặt có thể tăng.

### Phân tán công việc lớn qua nhiều thao tác

Với mảng động, có thể dùng **mở rộng tăng dần** (*incremental resizing*):

1. Khi cần mở rộng, tạo vùng lưu trữ mới.
2. Mỗi lần thêm tiếp theo chỉ sao chép một số lượng phần tử cũ đã giới hạn.
3. Theo dõi phần tử nào đã được chuyển và định tuyến thao tác đọc/ghi đến vùng cũ hoặc mới.
4. Chỉ kết thúc chuyển đổi khi toàn bộ phần tử cũ đã được chuyển.

Nếu số phần tử cần chuyển là \(m\) và còn ít nhất \(m\) thao tác trước lần mở rộng tiếp theo, sao chép một số hằng phần tử trong mỗi thao tác có thể phân tán công việc. Khi đó, phần sao chép mỗi lần có thể được giới hạn bởi hằng số.

Kỹ thuật này làm tăng độ phức tạp của trạng thái và truy cập: một phần tử có thể nằm ở vùng cũ hoặc vùng mới trong thời gian chuyển đổi. Cần xử lý đúng thao tác đọc, ghi, xóa và khả năng có lần mở rộng tiếp theo. Chi phí cấp phát vùng mới cũng phải được tính theo mô hình bộ nhớ thực tế; nếu cấp phát hoặc khởi tạo toàn bộ vùng là thao tác tuyến tính, riêng bước đó vẫn có thể gây đột biến.

### Chia nhỏ hoặc đưa công việc ra khỏi đường xử lý đồng bộ

Một hệ thống có thể thực hiện tái tổ chức trong tác vụ nền, chia công việc thành các phần nhỏ hoặc chủ động chuẩn bị tài nguyên trước khi cần. Cách làm này có thể giảm độ trễ của đường xử lý chính, nhưng cần tính đến đồng bộ, bộ nhớ tạm và chi phí công việc nền.

### Đặt giới hạn tài nguyên và kích thước thao tác

Giới hạn số phần tử, kích thước bản ghi hoặc lượng dữ liệu xử lý trong một yêu cầu có thể tạo ra cận xấu nhất cụ thể. Cần chọn giới hạn dựa trên yêu cầu hệ thống và kiểm tra mọi đường thực thi có tuân thủ giới hạn đó.

## 9. Khử khấu hao không phải lúc nào cũng miễn phí

Kỹ thuật biến một chuỗi thao tác có chi phí khấu hao tốt thành các thao tác có cận xấu nhất nhỏ thường được gọi là **khử khấu hao** (*deamortization*). Mục tiêu là phân tán công việc đột biến hoặc thay đổi cách biểu diễn để mỗi bước thực hiện một lượng công việc có giới hạn.

Việc khử khấu hao có thể đòi hỏi:

- Dùng thêm bộ nhớ để giữ đồng thời trạng thái cũ và mới.
- Duy trì con trỏ tiến độ hoặc trạng thái chuyển đổi.
- Thực hiện nhiều nhánh trong thao tác đọc và ghi.
- Chứng minh quá trình chuyển đổi hoàn tất trước khi cần bắt đầu lần tiếp theo.
- Xử lý đồng thời nếu nhiều luồng cùng truy cập cấu trúc.

Vì vậy, một bảo đảm xấu nhất tốt hơn về độ trễ có thể đi kèm chi phí bộ nhớ, độ phức tạp cài đặt hoặc hằng số thời gian lớn hơn. Không thể chỉ chia công việc trên giấy mà bỏ qua việc duy trì tính đúng đắn của cấu trúc trong suốt quá trình chuyển đổi.

## 10. Cách đọc đúng một phát biểu độ phức tạp

Khi thấy phát biểu “thao tác có chi phí khấu hao \(O(1)\)”, hãy kiểm tra:

1. Cận đang áp dụng cho tổng của chuỗi thao tác nào?
2. Có bao gồm mọi chuỗi hợp lệ hay chỉ chuỗi thỏa một điều kiện?
3. Chi phí thực tế được đo bằng số phép toán, số lần truy cập bộ nhớ hay thời gian chạy?
4. Có thao tác riêng lẻ nào vẫn cần \(O(n)\) công việc không?
5. Thế năng ban đầu có bị chặn bởi hằng số không?
6. Hệ thống có yêu cầu giới hạn độ trễ tối đa hoặc deadline cho từng thao tác không?
7. Nếu cần cận từng thao tác, cấu trúc có cơ chế khử khấu hao hoặc giới hạn kích thước công việc không?

Một phát biểu rõ ràng có thể viết:

> Với mảng động tăng dung lượng gấp đôi, chuỗi \(N\) thao tác thêm bắt đầu từ mảng có dung lượng cố định có tổng chi phí \(O(N)\), nên chi phí khấu hao mỗi lần thêm là \(O(1)\). Tuy nhiên, một lần thêm kích hoạt mở rộng vẫn có thể cần sao chép \(O(n)\) phần tử và có độ trễ tuyến tính theo kích thước mảng tại thời điểm đó.

Phát biểu này nêu cả bảo đảm tổng thể lẫn giới hạn của nó đối với một thao tác cụ thể.

## 11. Những lỗi thường gặp

- **Diễn giải khấu hao \(O(1)\) thành worst-case \(O(1)\):** cận khấu hao chỉ giới hạn tổng chi phí của chuỗi.
- **Đồng nhất khấu hao với kỳ vọng:** khấu hao không cần phân bố xác suất; nó là bảo đảm cho chuỗi thao tác hợp lệ.
- **Bỏ qua đỉnh độ trễ:** một thao tác sao chép lớn vẫn có thể làm lỡ deadline dù chi phí tổng là tuyến tính.
- **Dùng số trung bình để kết luận về p99 hoặc p99.9:** các phân vị cần dữ liệu hoặc phân tích độ trễ riêng.
- **Quên mô hình chi phí cấp phát:** cấp phát vùng nhớ có thể không hằng số nếu phải khởi tạo hoặc chạm đến mọi trang.
- **Khử khấu hao nhưng không xử lý truy cập trong lúc chuyển đổi:** trạng thái cũ và mới phải được đọc/ghi nhất quán.
- **Không kiểm tra chu kỳ chuyển đổi:** công việc chuyển dở phải hoàn tất trước khi một lần mở rộng mới gây xung đột.
- **Chỉ tối ưu thời gian mà bỏ qua bộ nhớ:** giữ đồng thời hai vùng lưu trữ có thể làm tăng đỉnh sử dụng bộ nhớ.

Phân tích khấu hao là công cụ mạnh để chứng minh tổng chi phí của một chuỗi thao tác được kiểm soát, ngay cả khi có những thao tác riêng lẻ rất tốn kém. Khi mục tiêu là giới hạn độ trễ từng yêu cầu, cần thêm cận xấu nhất hoặc kỹ thuật khử khấu hao và phải phân tích riêng chi phí bộ nhớ, cấp phát, đồng bộ và quá trình chuyển đổi.
