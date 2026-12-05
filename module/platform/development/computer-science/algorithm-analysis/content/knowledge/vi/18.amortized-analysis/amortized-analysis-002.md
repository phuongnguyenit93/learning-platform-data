# Phân tích khấu hao

## Phân biệt khấu hao với trung bình theo phân bố đầu vào

Khi phân tích một thuật toán có nhiều thao tác, chi phí của từng thao tác có thể rất khác nhau. Có thao tác chỉ tốn một vài bước, nhưng thỉnh thoảng một thao tác phải thực hiện nhiều công việc do trạng thái dữ liệu đã tích lũy từ trước. Nếu chỉ nhìn vào chi phí lớn nhất của một thao tác riêng lẻ, ta có thể đánh giá quá bi quan hiệu năng của cả chuỗi. Ngược lại, nếu lấy trung bình bằng một phân bố đầu vào không được nêu rõ, ta có thể đưa ra một bảo đảm không đúng với dữ liệu thực tế.

Phân tích khấu hao (amortized analysis) và phân tích trung bình theo phân bố đầu vào (average-case analysis) đều có thể cho ra một chi phí trung bình trên mỗi thao tác, nhưng chúng trả lời hai câu hỏi khác nhau. Phân tích trung bình lấy kỳ vọng theo một mô hình xác suất của đầu vào hoặc của quá trình ngẫu nhiên. Phân tích khấu hao chứng minh tổng chi phí của mọi chuỗi thao tác hợp lệ bị chặn, thường không cần giả định chuỗi thao tác được lấy mẫu theo phân bố nào.

Bài học thuộc chương **Phân tích khấu hao** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi đánh giá một cấu trúc dữ liệu hoặc thuật toán cập nhật, cần chỉ rõ chi phí đang được lấy trung bình theo xác suất hay được phân bổ trên một chuỗi thao tác.

Sau bài học, người học có thể:

- Phân biệt chi phí trung bình theo phân bố đầu vào với chi phí khấu hao trên chuỗi thao tác.
- Xác định biến ngẫu nhiên và phân bố xác suất được dùng trong phân tích trung bình.
- Mô tả chuỗi thao tác hợp lệ, trạng thái dữ liệu và chi phí thực tế của từng thao tác.
- Phát biểu bảo đảm khấu hao dưới dạng cận tổng cho mọi chuỗi thao tác.
- Giải thích vì sao một thao tác có thể tốn O(n) nhưng chi phí khấu hao vẫn là O(1).
- Chứng minh cận khấu hao bằng phương pháp tổng hợp, phương pháp kế toán và phương pháp thế năng.
- Phân tích thao tác append của mảng động và thao tác trên ngăn xếp có multipop.
- Phân biệt kỳ vọng theo đầu vào, kỳ vọng theo ngẫu nhiên của thuật toán và bảo đảm khấu hao.
- Kết hợp phân tích xác suất với phân tích khấu hao khi thuật toán có yếu tố ngẫu nhiên.
- Chọn đúng mô hình phân tích và diễn giải giới hạn của kết quả.

## 1. Chi phí của một thao tác và chi phí của cả chuỗi

Một thao tác có thể được thực hiện trên cấu trúc dữ liệu đã ở một trạng thái nhất định. Chi phí của thao tác không chỉ phụ thuộc vào tên thao tác mà còn phụ thuộc trạng thái đó.

Ví dụ, thêm một phần tử vào cuối mảng động thường chỉ ghi một ô mới. Nhưng khi mảng đã đầy, thao tác thêm phải cấp phát vùng nhớ lớn hơn và sao chép toàn bộ phần tử cũ. Nếu dung lượng hiện tại là n, một lần thêm có thể tốn Θ(n).

Nếu chỉ xét trường hợp xấu nhất của một lần append, ta kết luận O(n). Kết luận đó đúng cho một thao tác riêng lẻ, nhưng chưa mô tả tốt chi phí của một chuỗi dài gồm nhiều lần append. Việc sao chép lớn không xảy ra sau mỗi lần thêm; nó chỉ xảy ra khi dung lượng đầy.

Ta cần phân biệt ba đại lượng:

- Chi phí thực tế \(c_i\): số đơn vị công việc của thao tác thứ i trong trạng thái hiện tại.
- Chi phí lớn nhất của một thao tác: cận trên cho một lần thực hiện riêng lẻ.
- Chi phí khấu hao \(\hat c_i\): chi phí được gán cho thao tác i trong một phân tích chuỗi, sao cho tổng các chi phí được gán kiểm soát tổng chi phí thực tế.

Chi phí khấu hao là công cụ phân tích. Nó không nhất thiết bằng số phép toán mà thao tác thực hiện tại thời điểm chạy.

### 1.1. Chuỗi thao tác

Giả sử một cấu trúc dữ liệu bắt đầu ở trạng thái \(D_0\), sau đó thực hiện m thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m)
\]

Sau thao tác thứ i, cấu trúc chuyển sang trạng thái \(D_i\). Chi phí thực tế của thao tác đó là:

\[
c_i=c(op_i,D_{i-1})
\]

Tổng chi phí của chuỗi:

\[
C(\sigma)=\sum_{i=1}^{m}c_i
\]

Phân tích khấu hao tìm một cận A sao cho với mọi chuỗi hợp lệ có độ dài m:

\[
C(\sigma)\le mA
\]

hoặc dạng tổng quát hơn:

\[
C(\sigma)\le mA+B
\]

trong đó B là hằng số độc lập với chuỗi thao tác. Khi đó, chi phí khấu hao trên mỗi thao tác được chặn bởi O(A).

Điểm cốt lõi là lượng từ “mọi chuỗi hợp lệ”. Bảo đảm này không yêu cầu chuỗi được chọn ngẫu nhiên, đồng đều hoặc theo một phân bố thuận lợi.

### 1.2. Trạng thái làm chi phí thay đổi

Ví dụ với ngăn xếp:

- PUSH thêm một phần tử.
- POP lấy một phần tử ra.
- MULTIPOP(k) lấy tối đa k phần tử ra.

PUSH thường có chi phí hằng số. POP cũng có chi phí hằng số. Nhưng MULTIPOP(k) có thể lấy ra rất nhiều phần tử trong một lần, nên chi phí thực tế là O(k).

Nếu có một ngăn xếp chứa n phần tử, MULTIPOP(n) có thể tốn Θ(n). Tuy nhiên, mỗi phần tử chỉ được đưa vào bằng PUSH một lần và bị lấy ra tối đa một lần. Một chuỗi dài không thể thực hiện tùy ý nhiều lần MULTIPOP lớn mà không có các lần PUSH bổ sung.

Đây là loại phụ thuộc trạng thái mà phân tích khấu hao khai thác.

## 2. Phân tích trung bình theo phân bố đầu vào

Phân tích trung bình (average-case analysis) gán một phân bố xác suất cho các đầu vào có cùng kích thước, sau đó tính kỳ vọng chi phí theo phân bố đó.

Gọi X là không gian đầu vào và \(P(x)\) là xác suất đầu vào x xuất hiện. Nếu chi phí của thuật toán trên x là T(x), chi phí trung bình là:

\[
\mathbb{E}[T]=\sum_{x\in X}P(x)T(x)
\]

với điều kiện tổng xác suất bằng 1.

Kết quả phụ thuộc vào P. Nếu phân bố thay đổi, chi phí kỳ vọng cũng có thể thay đổi.

### 2.1. Ví dụ: tìm kiếm tuyến tính

Một mảng có n phần tử khác nhau. Ta tìm khóa x bằng cách quét từ trái sang phải và dừng khi tìm thấy.

Nếu x có xác suất như nhau ở mọi vị trí từ 1 đến n, số phép so sánh kỳ vọng khi chắc chắn x tồn tại là:

\[
\mathbb{E}[C]
=\frac{1}{n}\sum_{i=1}^{n}i
=\frac{n+1}{2}
\]

Do đó, chi phí trung bình là Θ(n).

Nếu khóa thường xuất hiện gần đầu mảng, kỳ vọng có thể nhỏ hơn. Nếu khóa thường xuất hiện gần cuối hoặc thường không tồn tại, chi phí có thể tiến gần n phép so sánh.

Cùng một thuật toán và cùng kích thước n nhưng phân bố vị trí khóa khác nhau tạo ra các kết quả trung bình khác nhau.

### 2.2. Phân bố phải được nêu rõ

Một tuyên bố như “tìm kiếm tuyến tính trung bình cần n/2 phép so sánh” chỉ có ý nghĩa khi nêu giả định phù hợp, chẳng hạn khóa chắc chắn tồn tại và vị trí của nó phân bố đều.

Nếu xác suất khóa nằm ở vị trí i là \(p_i\), với tổng các \(p_i\) bằng 1, thì:

\[
\mathbb{E}[C]=\sum_{i=1}^{n}i p_i
\]

Không có lý do để kết quả này bằng (n+1)/2 nếu các \(p_i\) không đồng đều.

Nếu khóa có thể không tồn tại, phải bổ sung trường hợp thất bại và xác suất tương ứng. Trường hợp thất bại thường quét hết n phần tử.

### 2.3. Trung bình không phải cận cho mọi đầu vào

Nếu kỳ vọng là O(n), vẫn có thể tồn tại đầu vào cụ thể khiến thuật toán tốn Θ(n), hoặc một nhóm đầu vào hiếm nhưng rất đắt. Kỳ vọng không loại bỏ các trường hợp xấu; nó cân nhắc chúng theo xác suất.

Một phân tích trung bình tốt cần trả lời:

- Không gian đầu vào gồm những trường hợp nào?
- Đầu vào nào được xem là có cùng kích thước?
- Phân bố xác suất là gì?
- Ngẫu nhiên đến từ dữ liệu, từ thuật toán hay từ cả hai?
- Kết quả kỳ vọng được dùng để dự đoán trường hợp sử dụng nào?

## 3. Phân tích khấu hao trên chuỗi thao tác

Phân tích khấu hao không bắt đầu bằng việc gán xác suất cho đầu vào. Thay vào đó, ta xem một chuỗi thao tác hợp lệ và chứng minh tổng chi phí của chuỗi có cận.

Với chuỗi \(\sigma\) gồm m thao tác, ta muốn chứng minh:

\[
\forall \sigma\text{ hợp lệ},\quad
\sum_{i=1}^{m}c_i\le mA+B
\]

Nếu B là hằng số, chi phí trung bình trên mỗi thao tác trong chuỗi không vượt quá A cộng một lượng giảm theo 1/m.

### 3.1. Một thao tác đắt không làm mất bảo đảm khấu hao

Giả sử một chuỗi có 100 thao tác. Có thể một thao tác tốn 100 đơn vị, còn 99 thao tác khác chỉ tốn một đơn vị. Tổng chi phí là 199, tức chi phí trung bình thực tế là 1,99 đơn vị mỗi thao tác.

Cận khấu hao có thể gán cho từng thao tác một mức cố định, chẳng hạn 3 đơn vị, miễn tổng chi phí được gán đủ để trả tổng chi phí thực tế.

Điều đó không có nghĩa thao tác thứ 50 thực sự chỉ chạy trong 3 đơn vị. Nó có thể tiêu dùng phần công việc đã được “tích lũy” hoặc thanh toán trước bởi các thao tác trước đó.

### 3.2. Không cần giả định phân bố

Một chứng minh khấu hao đúng cho mọi chuỗi hợp lệ bao gồm cả chuỗi được chọn có chủ đích để gây bất lợi.

Ví dụ, nếu mảng động có dung lượng tăng gấp đôi mỗi lần đầy, cận khấu hao O(1) cho append vẫn đúng dù người dùng biết chính xác thời điểm mảng sẽ đầy và cố tình thực hiện thao tác ở những thời điểm đó.

Tuy nhiên, bảo đảm này áp dụng cho chuỗi thao tác thuộc mô hình đã phân tích. Nếu thao tác khác, quy tắc cấp phát khác hoặc chi phí thực tế khác, cần chứng minh lại.

### 3.3. Chi phí khấu hao không phải thời gian chạy từng thao tác

Cần tránh cách hiểu sai rằng mỗi thao tác thực tế đều có chi phí không quá \(\hat c_i\). Một lần resize của mảng động có thể sao chép hàng triệu phần tử, dù chi phí khấu hao được gán cho append là hằng số.

Ý nghĩa của bảo đảm là tổng chi phí thực tế của cả chuỗi không vượt quá tổng ngân sách khấu hao, sau khi tính các điều kiện ban đầu của chứng minh.

## 4. So sánh trực tiếp hai cách phân tích

| Tiêu chí | Trung bình theo phân bố đầu vào | Phân tích khấu hao |
|---|---|---|
| Đối tượng lấy trung bình | Các đầu vào hoặc biến ngẫu nhiên | Các thao tác trong một chuỗi |
| Cơ sở | Phân bố xác suất được nêu rõ | Cấu trúc trạng thái và giới hạn chuỗi |
| Câu hỏi | Chi phí kỳ vọng trên dữ liệu theo mô hình là bao nhiêu? | Tổng chi phí của mọi chuỗi hợp lệ bị chặn thế nào? |
| Có cần phân bố đầu vào? | Có | Không nhất thiết |
| Có thể có thao tác riêng rất đắt? | Có | Có |
| Bảo đảm cho mọi đầu vào? | Không, trừ khi có thêm cận riêng | Bảo đảm tổng cho mọi chuỗi hợp lệ nếu chứng minh theo cận xấu nhất |
| Ví dụ | Tìm kiếm tuyến tính với vị trí đích phân bố đều | Append mảng động, MULTIPOP trên ngăn xếp |
| Kết quả thường dùng | Kỳ vọng \(\mathbb{E}[T]\) | Cận tổng \(C(\sigma)\le mA+B\) |

### 4.1. Hai kết quả có thể cùng đúng

Một cấu trúc dữ liệu có thể có cả phân tích trung bình và phân tích khấu hao.

Ví dụ, bảng băm có thể có thời gian tra cứu kỳ vọng O(1) theo giả định về hàm băm và phân bố khóa. Nếu bảng tự mở rộng khi hệ số tải vượt ngưỡng, thao tác chèn còn có thể có chi phí tái băm lớn theo từng lần, nhưng chi phí mở rộng có thể là O(1) khấu hao trên chuỗi chèn.

Hai chứng minh xử lý hai nguồn chi phí khác nhau:

- Kỳ vọng O(1) cho việc tìm bucket hoặc xử lý va chạm theo giả định xác suất.
- O(1) khấu hao cho chi phí tái băm phân bổ trên nhiều lần chèn.

Không được gộp chúng thành một bảo đảm O(1) xấu nhất nếu chưa chứng minh điều đó.

## 5. Phân tích khấu hao bằng phương pháp tổng hợp

Phương pháp tổng hợp (aggregate method) chứng minh trực tiếp tổng chi phí của một chuỗi m thao tác. Nếu:

\[
C(\sigma)\le f(m)
\]

thì chi phí khấu hao trung bình trên mỗi thao tác được chặn bởi:

\[
\frac{f(m)}{m}
\]

Phương pháp này thường đơn giản khi có thể đếm tổng số lần một đơn vị công việc xảy ra trong cả chuỗi.

### 5.1. Các bước thực hiện

1. Xác định tập thao tác được phép và trạng thái ban đầu.
2. Gọi m là số thao tác trong chuỗi.
3. Xác định chi phí thực tế của từng loại thao tác.
4. Đếm số lần các sự kiện đắt có thể xảy ra.
5. Dùng ràng buộc của chuỗi để chặn tổng số sự kiện.
6. Cộng chi phí và rút ra cận theo m.
7. Chia cho m để diễn giải chi phí khấu hao trên mỗi thao tác.

Không cần phân bổ ngân sách cho từng thao tác riêng lẻ trong phương pháp này. Điều quan trọng là chứng minh tổng.

### 5.2. Ví dụ: ngăn xếp có MULTIPOP

Xét ngăn xếp hỗ trợ ba thao tác:

- PUSH(x): thêm x vào đỉnh.
- POP(): lấy một phần tử khỏi đỉnh nếu ngăn xếp không rỗng.
- MULTIPOP(k): lấy tối đa k phần tử khỏi đỉnh, dừng khi ngăn xếp rỗng.

Giả sử chi phí của mỗi lần đẩy hoặc lấy một phần tử là hằng số. Khi MULTIPOP lấy r phần tử, chi phí là O(r+1), kể cả chi phí kiểm tra kết thúc.

Một thao tác MULTIPOP riêng lẻ có thể tốn O(n) nếu ngăn xếp có n phần tử.

### 5.3. Đếm tổng số lần lấy phần tử

Xét chuỗi gồm m thao tác bất kỳ. Gọi P là số thao tác PUSH và R là tổng số phần tử được lấy ra bởi POP và MULTIPOP.

Mỗi phần tử được lấy ra phải được đưa vào ngăn xếp trước đó bằng một thao tác PUSH. Một phần tử không thể bị lấy ra hai lần nếu không được đẩy vào lại.

Vì vậy:

\[
R\le P\le m
\]

Tổng chi phí của chuỗi gồm:

- O(m) cho chi phí cố định của mỗi lời gọi thao tác.
- O(P) cho các lần PUSH.
- O(R) cho các phần tử bị lấy ra.

Do P và R đều không vượt quá m:

\[
C(\sigma)=O(m)
\]

Do đó, chi phí khấu hao trên mỗi thao tác là O(1), kể cả khi một lần MULTIPOP riêng lẻ có thể tốn O(n).

### 5.4. Vì sao chuỗi không thể có quá nhiều MULTIPOP đắt?

Sau khi một MULTIPOP lấy hết các phần tử hiện có, một MULTIPOP tiếp theo không thể lấy thêm phần tử nào nếu không có PUSH xen giữa.

Muốn lấy ra r phần tử, chuỗi phải có ít nhất r lần PUSH trước đó để tạo ra chúng. Công việc lấy phần tử vì vậy được giới hạn bởi số lần đưa phần tử vào.

Đây là quan hệ giữa các thao tác trong chuỗi, không phải xác suất một MULTIPOP lấy ít phần tử.

### 5.5. Một cận cụ thể

Nếu tính mỗi lời gọi thao tác có một chi phí cố định không quá a và mỗi lần xử lý một phần tử có chi phí không quá b, thì:

\[
C(\sigma)\le am+bP+bR
\]

Vì P ≤ m và R ≤ m:

\[
C(\sigma)\le(a+2b)m
\]

Vậy chi phí trung bình trên mỗi thao tác không vượt quá a+2b trong mô hình chi phí này.

Cận cụ thể phụ thuộc cách đếm phép kiểm tra rỗng và cập nhật con trỏ. Cận tiệm cận O(m) không phụ thuộc các hệ số đó.

## 6. Ví dụ quan trọng: append vào mảng động

Mảng động giữ một vùng nhớ liên tục có dung lượng capacity. Khi số phần tử đạt capacity, thao tác append tiếp theo phải cấp phát vùng nhớ mới lớn hơn và sao chép các phần tử hiện có.

Giả sử:

- Ban đầu mảng có dung lượng 1.
- Khi đầy, dung lượng được nhân đôi.
- Mỗi lần ghi một phần tử hoặc sao chép một phần tử tốn O(1).
- Chỉ xét chuỗi append, chưa xét xóa hoặc thu nhỏ mảng.

Một lần append thông thường tốn O(1). Một lần append làm mảng tăng dung lượng từ k lên 2k có thể sao chép k phần tử và ghi phần tử mới, nên tốn Θ(k).

### 6.1. Các lần mở rộng

Dung lượng lần lượt là:

\[
1,2,4,8,16,\ldots
\]

Nếu thực hiện m lần append, số lần mở rộng là O(log m). Số phần tử được sao chép qua tất cả lần mở rộng bị chặn bởi:

\[
1+2+4+\cdots+2^j
\]

với \(2^j<m\). Tổng cấp số nhân:

\[
1+2+\cdots+2^j=2^{j+1}-1<2m
\]

Vì vậy, tổng số phần tử được sao chép nhỏ hơn 2m. Ngoài ra, m lần append ghi m phần tử mới.

Tổng chi phí:

\[
C(m)=O(m)+O(m)=O(m)
\]

Suy ra chi phí khấu hao của một lần append là:

\[
\frac{C(m)}{m}=O(1)
\]

### 6.2. Một lần append vẫn có thể là O(n)

Khi mảng có n phần tử và đã đầy, lần append tiếp theo có thể sao chép n phần tử. Cận xấu nhất của một thao tác riêng lẻ vẫn là O(n).

Kết quả khấu hao O(1) chỉ nói rằng tổng chi phí của m lần append là O(m), không nói mọi lần append đều có thời gian hằng số.

### 6.3. Ví dụ dung lượng cụ thể

Bắt đầu với capacity = 1 và append 9 phần tử:

| Lần append | Capacity trước thao tác | Hành động | Số phần tử cũ phải sao chép |
|---:|---:|---|---:|
| 1 | 1 | Ghi trực tiếp | 0 |
| 2 | 1 | Mở rộng lên 2, rồi ghi | 1 |
| 3 | 2 | Mở rộng lên 4, rồi ghi | 2 |
| 4 | 4 | Ghi trực tiếp | 0 |
| 5 | 4 | Mở rộng lên 8, rồi ghi | 4 |
| 6 | 8 | Ghi trực tiếp | 0 |
| 7 | 8 | Ghi trực tiếp | 0 |
| 8 | 8 | Ghi trực tiếp | 0 |
| 9 | 8 | Mở rộng lên 16, rồi ghi | 8 |

Tổng số phần tử cũ được sao chép là 1+2+4+8 = 15. Tổng số lần ghi phần tử mới là 9. Tổng công việc là tuyến tính theo 9, dù lần append thứ 9 có chi phí lớn hơn hẳn một lần append thông thường.

### 6.4. Hệ số tăng trưởng ảnh hưởng cận

Nếu dung lượng tăng theo hệ số g > 1 cố định thay vì nhân đôi, các lần sao chép có kích thước:

\[
1,g,g^2,\ldots,g^j
\]

Tổng cấp số nhân bị chặn bởi một hằng số nhân dung lượng cuối, nên tổng chi phí của m lần append vẫn O(m) với g cố định.

Hệ số g ảnh hưởng hằng số thời gian và lượng bộ nhớ dư:

- g gần 1: ít bộ nhớ trống hơn nhưng mở rộng thường xuyên hơn.
- g lớn: ít lần mở rộng hơn nhưng có thể giữ nhiều dung lượng chưa dùng hơn.

Nếu g tiến sát 1 theo kích thước đầu vào, không thể mặc nhiên dùng cùng chứng minh với hệ số cố định.

## 7. Ba phương pháp chứng minh khấu hao

Ba phương pháp phổ biến là:

1. Phương pháp tổng hợp (aggregate method).
2. Phương pháp kế toán (accounting method).
3. Phương pháp thế năng (potential method).

Cả ba có thể chứng minh cùng một cận tổng, nhưng cách tổ chức lập luận khác nhau.

| Phương pháp | Ý tưởng | Câu hỏi chính |
|---|---|---|
| Tổng hợp | Cộng trực tiếp chi phí của cả chuỗi | Tổng số công việc đắt bị giới hạn bởi điều gì? |
| Kế toán | Thu trước hoặc phân bổ tín dụng cho thao tác | Thao tác rẻ nào tích lũy đủ tín dụng để trả thao tác đắt? |
| Thế năng | Gán một giá trị cho trạng thái cấu trúc | Thao tác làm thay đổi lượng công việc tiềm ẩn như thế nào? |

### 7.1. Khi nào dùng phương pháp nào?

- Dùng tổng hợp khi dễ đếm tổng số lần một phần tử được xử lý.
- Dùng kế toán khi có thể mô tả trực quan việc một số thao tác trả trước cho thao tác tương lai.
- Dùng thế năng khi trạng thái có một đại lượng định lượng thể hiện công việc đã tích lũy hoặc khả năng chi trả cho công việc sau.

Một chứng minh tốt phải chỉ rõ vì sao tín dụng không âm hoặc vì sao thế năng cuối không thể làm cận tổng bị phá vỡ.

## 8. Phương pháp kế toán

Phương pháp kế toán (accounting method) gán cho mỗi thao tác một chi phí khấu hao \(\hat c_i\). Nếu chi phí khấu hao lớn hơn chi phí thực tế, phần chênh lệch được giữ lại dưới dạng tín dụng. Nếu thao tác thực tế đắt hơn, nó sử dụng tín dụng đã tích lũy trước đó.

Gọi:

- \(c_i\): chi phí thực tế của thao tác i.
- \(\hat c_i\): chi phí khấu hao được gán cho thao tác i.
- \(credit_i\): tổng tín dụng còn lại sau thao tác i.

Một mô hình kế toán đơn giản là:

\[
credit_i=credit_{i-1}+\hat c_i-c_i
\]

Để chứng minh cận tổng, ta cần bảo đảm:

\[
credit_i\ge0
\]

với mọi i trong mọi chuỗi hợp lệ.

Khi đó, cộng các phương trình:

\[
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\hat c_i-credit_m+credit_0
\]

Nếu tín dụng ban đầu bằng 0 và tín dụng cuối không âm:

\[
\sum_{i=1}^{m}c_i\le\sum_{i=1}^{m}\hat c_i
\]

Nếu mỗi chi phí khấu hao không vượt quá A, tổng chi phí thực tế không vượt quá mA.

### 8.1. Ví dụ kế toán cho ngăn xếp

Xét PUSH và POP, với chi phí một đơn vị cho mỗi phần tử được thêm hoặc lấy ra.

Ta gán:

- PUSH có chi phí khấu hao 2.
- POP có chi phí khấu hao 0, ngoài một hằng số kiểm tra nếu mô hình có tính.
- Mỗi lần PUSH trả 1 đơn vị cho thao tác đẩy hiện tại và giữ 1 tín dụng trên phần tử vừa thêm.

Khi một phần tử bị POP hoặc bị MULTIPOP lấy ra, tín dụng trên phần tử đó được dùng để trả chi phí lấy ra.

Mỗi phần tử:

1. Được PUSH một lần và tạo một tín dụng.
2. Có thể được lấy ra tối đa một lần.
3. Không thể bị lấy ra lần nữa nếu chưa được PUSH lại.

Vì vậy, tín dụng không âm. Tổng chi phí được gán là không quá 2 cho mỗi PUSH và một hằng số cho mỗi lời gọi thao tác.

Nếu tính chi phí khởi tạo, kiểm tra và điều khiển vòng lặp, có thể gán thêm một hằng số cho mỗi thao tác. Cận vẫn là O(1) khấu hao.

### 8.2. Ví dụ tín dụng theo phần tử

Giả sử thực hiện:

    PUSH(A)
    PUSH(B)
    PUSH(C)
    MULTIPOP(2)
    POP()

Sau ba lần PUSH, mỗi phần tử có một tín dụng dự trữ:

| Phần tử | Tín dụng còn lại |
|---|---:|
| A | 1 |
| B | 1 |
| C | 1 |

MULTIPOP(2) lấy C và B, dùng tín dụng của từng phần tử để trả chi phí lấy ra. POP tiếp theo lấy A và dùng tín dụng còn lại của A.

Không thao tác lấy ra nào cần vay tín dụng từ tương lai. Điều này chứng minh tổng ngân sách được gán đủ cho toàn bộ chuỗi.

### 8.3. Ví dụ kế toán cho mảng động

Với mảng tăng gấp đôi, ta có thể gán một khoản tín dụng cố định cho mỗi append thông thường. Một phần tín dụng trả chi phí ghi phần tử mới; phần còn lại được giữ để trả công sao chép khi mảng đầy.

Có nhiều cách phân bổ chính xác tùy mô hình đếm phép toán. Một chứng minh kế toán cần nêu:

- Tín dụng được gắn vào phần tử nào hoặc vào trạng thái nào.
- Khi resize, tín dụng nào được dùng để trả mỗi bản sao.
- Sau resize, tín dụng còn lại có đủ để duy trì bất biến không.

Nếu không thể chỉ ra nơi lưu tín dụng và cách dùng nó, lời giải mới chỉ là trực giác, chưa phải chứng minh kế toán hoàn chỉnh.

## 9. Phương pháp thế năng

Phương pháp thế năng (potential method) gán một số không âm \(\Phi(D)\) cho trạng thái D của cấu trúc dữ liệu. Thế năng biểu diễn lượng công việc đã tích lũy hoặc nguồn lực có thể dùng cho thao tác tương lai.

Với thao tác thứ i chuyển từ \(D_{i-1}\) sang \(D_i\), chi phí khấu hao được định nghĩa:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

Nói cách khác:

- Nếu thao tác làm thế năng tăng, chi phí khấu hao lớn hơn chi phí thực tế; phần tăng được xem như tích lũy.
- Nếu thao tác làm thế năng giảm, chi phí khấu hao nhỏ hơn chi phí thực tế; thao tác dùng phần đã tích lũy.

### 9.1. Tổng dạng rút gọn

Cộng chi phí khấu hao qua m thao tác:

\[
\sum_{i=1}^{m}\hat c_i
=
\sum_{i=1}^{m}c_i+
\sum_{i=1}^{m}(\Phi(D_i)-\Phi(D_{i-1}))
\]

Các số hạng thế năng triệt tiêu theo kiểu telescoping:

\[
\sum_{i=1}^{m}\hat c_i
=
C(\sigma)+\Phi(D_m)-\Phi(D_0)
\]

Suy ra:

\[
C(\sigma)=
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m)
\]

Nếu \(\Phi(D_m)\ge0\) và thế năng ban đầu \(\Phi(D_0)=0\), ta có:

\[
C(\sigma)\le\sum_{i=1}^{m}\hat c_i
\]

Vì vậy, nếu mỗi chi phí khấu hao được chặn bởi A, tổng chi phí thực tế không vượt quá mA.

### 9.2. Điều kiện chọn hàm thế năng

Một hàm thế năng hữu ích cần:

- Xác định rõ trên mọi trạng thái có thể đạt được.
- Thường không âm.
- Có giá trị ban đầu đã biết, thường chọn bằng 0.
- Thay đổi theo cách phản ánh công việc có thể phát sinh trong tương lai.
- Làm cho chi phí khấu hao của từng loại thao tác dễ bị chặn.

Không phải cứ chọn một hàm có vẻ liên quan đến kích thước cấu trúc là đủ. Cần tính chính xác hiệu \(\Phi(D_i)-\Phi(D_{i-1})\) cho từng thao tác.

## 10. Thế năng của ngăn xếp

Với ngăn xếp, chọn thế năng bằng số phần tử hiện có:

\[
\Phi(D)=size(D)
\]

Thế năng không âm và ban đầu bằng 0 nếu ngăn xếp rỗng.

Giả sử:

- PUSH có chi phí thực tế 1.
- POP có chi phí thực tế 1 khi lấy được phần tử.
- MULTIPOP(k) có chi phí thực tế r nếu lấy ra r phần tử; có thể cộng thêm một hằng số cho lời gọi.

### 10.1. PUSH

PUSH làm kích thước tăng một:

\[
\Delta\Phi=+1
\]

Chi phí khấu hao:

\[
\hat c=1+1=2
\]

Một đơn vị trả thao tác hiện tại, một đơn vị được tích lũy trong thế năng.

### 10.2. POP

Nếu POP lấy một phần tử, kích thước giảm một:

\[
\Delta\Phi=-1
\]

Chi phí khấu hao:

\[
\hat c=1-1=0
\]

Nếu tính thêm một đơn vị chi phí điều khiển, chi phí khấu hao là một hằng số.

### 10.3. MULTIPOP

Nếu MULTIPOP lấy r phần tử:

\[
\Delta\Phi=-r
\]

Chi phí thực tế phần xử lý phần tử là r. Do đó:

\[
\hat c=r-r=0
\]

Nếu cộng chi phí cố định cho lời gọi, chi phí khấu hao vẫn O(1).

Kết quả này cho thấy MULTIPOP có thể tốn O(r) trong một lần chạy, nhưng chi phí khấu hao vẫn O(1) trên mỗi lời gọi vì thế năng của ngăn xếp giảm tương ứng.

## 11. Thế năng của mảng động tăng gấp đôi

Ta có thể chứng minh append có chi phí O(1) khấu hao bằng phương pháp thế năng.

Gọi:

- n: số phần tử hiện có.
- C: capacity của mảng.
- Mảng bắt đầu với capacity = 1 và n = 0.
- Khi đầy, capacity tăng gấp đôi.
- Chi phí một lần ghi hoặc sao chép một phần tử là 1.

Chọn hàm thế năng:

\[
\Phi(D)=2n-C+1
\]

Với các trạng thái có thể đạt được theo quy tắc tăng gấp đôi đã nêu, thế năng không âm và trạng thái ban đầu có thế năng 0.

### 11.1. Append không cần mở rộng

Nếu n < C, append ghi phần tử mới:

- Chi phí thực tế \(c=1\).
- Kích thước tăng một.
- Capacity giữ nguyên.

Do đó:

\[
\Delta\Phi=2
\]

Chi phí khấu hao:

\[
\hat c=1+2=3
\]

### 11.2. Append làm đầy mảng và phải mở rộng

Nếu n = C, append phải:

1. Cấp phát mảng mới có capacity 2C.
2. Sao chép C phần tử cũ.
3. Ghi phần tử mới.

Theo mô hình chi phí, chi phí thực tế:

\[
c=C+1
\]

Trước thao tác:

\[
\Phi_{\mathrm{before}}=2C-C+1=C+1
\]

Sau thao tác, kích thước là C+1 và capacity là 2C:

\[
\Phi_{\mathrm{after}}=2(C+1)-2C+1=3
\]

Vì vậy:

\[
\Delta\Phi=3-(C+1)=2-C
\]

Chi phí khấu hao:

\[
\hat c=(C+1)+(2-C)=3
\]

Cả append thông thường và append gây resize đều có chi phí khấu hao không quá 3 theo mô hình này.

### 11.3. Kết luận

Với m lần append:

\[
\sum_{i=1}^{m}\hat c_i\le3m
\]

Thế năng cuối không âm và ban đầu bằng 0, nên:

\[
C(\sigma)\le3m
\]

Do đó, append có chi phí O(1) khấu hao.

Hệ số 3 phụ thuộc cách đếm chi phí và hàm thế năng được chọn. Điều quan trọng là tồn tại một hằng số độc lập với m để chặn tổng chi phí.

## 12. Đối chiếu ba phương pháp trên cùng một ví dụ

Xét ngăn xếp có PUSH, POP và MULTIPOP.

| Cách chứng minh | Lập luận |
|---|---|
| Tổng hợp | Tổng số phần tử được lấy ra không vượt tổng số lần PUSH |
| Kế toán | Mỗi PUSH tích lũy tín dụng để trả lần lấy phần tử tương ứng |
| Thế năng | Chọn \(\Phi=size\); PUSH làm tăng thế năng, POP và MULTIPOP làm giảm thế năng |

Cả ba cho cận tổng O(m) cho m thao tác, do đó O(1) khấu hao mỗi thao tác.

### 12.1. Điểm mạnh khác nhau

- Tổng hợp ngắn gọn khi dễ đếm tổng công việc.
- Kế toán giải thích trực quan nguồn tín dụng trả cho thao tác đắt.
- Thế năng có dạng đại số tổng quát và dễ mở rộng sang cấu trúc có nhiều thành phần trạng thái.

### 12.2. Không nhất thiết phải dùng cả ba

Một bài toán chỉ cần một chứng minh đúng và rõ ràng. Việc trình bày cả ba có thể hữu ích để hiểu sâu hoặc so sánh, nhưng không làm cận tiệm cận mạnh hơn nếu các giả định giống nhau.

## 13. Vai trò của trường hợp xấu nhất trong phân tích khấu hao

Phân tích khấu hao thường dùng chi phí thực tế xấu nhất của mỗi thao tác trong trạng thái tương ứng, rồi chứng minh tổng của chuỗi bị chặn. Vì vậy, nó có thể cung cấp bảo đảm mạnh mà không cần xác suất.

Ví dụ, với append của mảng động:

- Một thao tác resize có thể sao chép nhiều phần tử.
- Ta không giả định thao tác resize hiếm theo một phân bố xác suất.
- Ta chứng minh số phần tử được sao chép trong toàn bộ chuỗi append là O(m).

Ngay cả khi người dùng biết thời điểm resize và cố tình thực hiện đúng lúc đó, tổng công việc vẫn bị chặn.

### 13.1. Chuỗi đối kháng

Một chuỗi đối kháng là chuỗi được chọn để gây chi phí cao cho thuật toán. Nếu chứng minh khấu hao đúng cho mọi chuỗi hợp lệ, chuỗi đối kháng cũng nằm trong phạm vi bảo đảm.

Điều này khác với phân tích trung bình, nơi một chuỗi rất đắt có thể có xác suất nhỏ và không làm kỳ vọng tăng quá nhiều.

### 13.2. Cận khấu hao không xóa bỏ cận xấu nhất từng thao tác

Cần báo cáo cả hai khi chúng quan trọng:

| Đại lượng | Append mảng động tăng gấp đôi |
|---|---|
| Chi phí xấu nhất của một lần append | O(n) |
| Chi phí khấu hao của append | O(1) |
| Tổng chi phí m lần append | O(m) |
| Bộ nhớ capacity sau m lần append | O(m) |

Một hệ thống có yêu cầu độ trễ nghiêm ngặt cho từng thao tác vẫn cần quan tâm đến lần resize đắt. Cận khấu hao tốt không bảo đảm mọi thao tác có độ trễ thấp.

## 14. Phân tích trung bình và khấu hao trong bảng băm

Bảng băm là ví dụ hữu ích vì có thể cần cả hai kiểu phân tích.

Giả sử bảng băm dùng chaining hoặc open addressing và tự tăng dung lượng khi hệ số tải vượt ngưỡng.

Có ít nhất hai nguồn chi phí:

1. Tìm bucket hoặc dò các vị trí do va chạm.
2. Mở rộng bảng và phân phối lại các phần tử.

### 14.1. Kỳ vọng do phân bố băm

Nếu hàm băm phân phối khóa phù hợp, hệ số tải được kiểm soát, số phần tử kỳ vọng phải kiểm tra trong một bucket hoặc số lần dò kỳ vọng có thể là O(1).

Đây là phân tích kỳ vọng theo giả định xác suất của hàm băm hoặc khóa.

Nếu hàm băm xấu hoặc dữ liệu được chọn để tạo va chạm, thời gian tra cứu có thể tăng lên O(n) trong trường hợp xấu nhất của một số cách cài đặt.

### 14.2. Khấu hao do tái băm

Khi bảng đạt ngưỡng tải, nó tạo bảng mới và chèn lại các phần tử cũ. Một thao tác chèn gây tái băm có thể tốn O(n).

Nếu dung lượng tăng theo hệ số cố định lớn hơn 1, tổng số phần tử được di chuyển qua nhiều lần tái băm có thể bị chặn tuyến tính theo số lần chèn. Vì vậy, chi phí tái băm được phân bổ thành O(1) khấu hao trên mỗi lần chèn.

### 14.3. Kết hợp hai kết quả

Một cách diễn đạt có điều kiện là:

- Chi phí xử lý va chạm: O(1) kỳ vọng theo giả định băm.
- Chi phí mở rộng: O(1) khấu hao trên chuỗi chèn.
- Nếu cần kết luận về chi phí kỳ vọng khấu hao tổng thể, phải kết hợp hai mô hình và nêu rõ các giả định xác suất cùng chính sách tăng dung lượng.

Không được kết luận thao tác bảng băm luôn O(1) trong mọi trường hợp chỉ vì cả hai phân tích riêng đều có một kết quả hằng số.

## 15. Ngẫu nhiên của thuật toán và ngẫu nhiên của đầu vào

Một thuật toán có thể sử dụng ngẫu nhiên nội bộ ngay cả khi đầu vào cố định. Điều này tạo thêm một nguồn xác suất khác với phân bố dữ liệu.

Ví dụ, randomized quicksort chọn pivot ngẫu nhiên. Với một mảng đầu vào cố định, thời gian chạy là biến ngẫu nhiên theo các lựa chọn pivot.

Có ba mô hình cần phân biệt:

1. **Trung bình theo đầu vào:** đầu vào x được lấy theo phân bố P; thuật toán có thể hoàn toàn xác định.
2. **Kỳ vọng theo thuật toán ngẫu nhiên:** đầu vào được cố định; các lựa chọn ngẫu nhiên nội bộ tạo biến ngẫu nhiên về chi phí.
3. **Kỳ vọng kết hợp:** cả đầu vào và lựa chọn ngẫu nhiên đều thay đổi theo mô hình xác suất.

Nếu thuật toán có chi phí T(x,r), trong đó x là đầu vào và r là ngẫu nhiên nội bộ, kỳ vọng kết hợp có thể viết:

\[
\mathbb{E}_{x,r}[T(x,r)]
\]

Cần nêu biến nào được lấy kỳ vọng và biến nào được cố định.

### 15.1. Phân tích khấu hao có thể áp dụng cho thuật toán ngẫu nhiên không?

Có. Nếu mỗi thao tác có chi phí ngẫu nhiên, ta có thể phân tích tổng chi phí theo kỳ vọng, hoặc tìm một cận khấu hao cho mọi kết quả ngẫu nhiên có thể xảy ra.

Hai mục tiêu khác nhau:

- Cận khấu hao xác định cho mọi chuỗi và mọi kết quả ngẫu nhiên là bảo đảm mạnh.
- Cận khấu hao kỳ vọng chỉ giới hạn kỳ vọng của tổng chi phí dưới mô hình xác suất.

Khi trình bày, phải ghi rõ loại bảo đảm.

## 16. Phân biệt các loại “trung bình”

Trong thực hành, từ “trung bình” thường được dùng cho nhiều đại lượng khác nhau.

### 16.1. Trung bình thực nghiệm

Chạy chương trình trên một bộ dữ liệu đo được thời gian trung bình. Kết quả phụ thuộc bộ dữ liệu, số lần chạy, môi trường và cách lấy mẫu.

Đây là bằng chứng thực nghiệm, không tự nó chứng minh cận tiệm cận hoặc bảo đảm cho mọi chuỗi.

### 16.2. Trung bình theo phân bố lý thuyết

Ta xác định P(x), tính \(\mathbb{E}[T]\) và chứng minh một cận. Đây là phân tích xác suất có mô hình rõ ràng.

### 16.3. Trung bình khấu hao

Ta lấy tổng chi phí thực tế của một chuỗi chia cho số thao tác, rồi chứng minh cận đó cho mọi chuỗi hợp lệ. Không có phép lấy kỳ vọng theo phân bố đầu vào.

### 16.4. Thời gian kỳ vọng của thuật toán ngẫu nhiên

Ta cố định đầu vào và lấy kỳ vọng theo các lựa chọn ngẫu nhiên bên trong thuật toán.

| Cụm từ | Nguồn trung bình | Cần mô hình xác suất? |
|---|---|---|
| Trung bình thực nghiệm | Mẫu chạy đo được | Có quy trình lấy mẫu, nhưng không nhất thiết có mô hình lý thuyết |
| Average-case | Phân bố đầu vào | Có |
| Expected running time | Biến ngẫu nhiên của thuật toán hoặc dữ liệu | Có |
| Amortized cost | Chuỗi thao tác và trạng thái | Không nhất thiết |

## 17. Cách phát biểu một kết quả khấu hao chính xác

Một kết quả nên nêu đủ:

- Cấu trúc dữ liệu và trạng thái ban đầu.
- Các thao tác được phép.
- Mô hình chi phí cho từng thao tác.
- Cận tổng theo độ dài chuỗi.
- Có hay không giả định ngẫu nhiên.
- Chi phí khấu hao trên mỗi thao tác.
- Cận xấu nhất riêng lẻ nếu có thao tác đắt.

Ví dụ phát biểu tốt:

“Với mảng động bắt đầu có capacity bằng 1 và tăng gấp đôi khi đầy, bất kỳ chuỗi m lần append nào cũng thực hiện tổng cộng O(m) lần ghi và sao chép phần tử. Vì vậy append có chi phí O(1) khấu hao, dù một lần append gây mở rộng có thể tốn O(n). Kết quả không phụ thuộc phân bố đầu vào.”

Phát biểu này nêu cấu trúc, chuỗi, cận tổng và giới hạn của cận từng thao tác.

### 17.1. Phát biểu chưa đủ

“Append trung bình O(1)” là chưa đủ rõ. Người đọc không biết:

- Trung bình theo phân bố nào?
- Có phải chi phí kỳ vọng của một lần append không?
- Có phải chi phí khấu hao trên chuỗi append không?
- Mảng tăng capacity theo quy tắc nào?
- Có tính chi phí sao chép không?

Dùng thuật ngữ chính xác tránh làm người đọc hiểu nhầm một bảo đảm khấu hao thành một giả định xác suất.

## 18. Giới hạn của phân tích khấu hao

Phân tích khấu hao mạnh nhưng không trả lời mọi câu hỏi về hiệu năng.

### 18.1. Không bảo đảm độ trễ từng thao tác

Nếu một thao tác cần O(n), cận khấu hao O(1) không khiến thao tác đó chạy trong O(1) thời gian thực. Ứng dụng có deadline cho từng yêu cầu cần xem xét cận xấu nhất từng thao tác hoặc dùng cấu trúc có giới hạn độ trễ phù hợp.

### 18.2. Phụ thuộc mô hình chuỗi hợp lệ

Một chứng minh cho chuỗi chỉ gồm append không tự động áp dụng cho chuỗi có append, xóa, thu nhỏ và cấp phát lại nếu chính sách thay đổi capacity khác đi.

Phải phân tích mọi loại thao tác và mọi chuyển trạng thái có thể xảy ra.

### 18.3. Hệ số hằng số vẫn quan trọng

Hai cấu trúc đều O(1) khấu hao nhưng một cấu trúc có thể sao chép nhiều byte, cấp phát thường xuyên hoặc dùng nhiều bộ nhớ hơn. Ký hiệu tiệm cận bỏ qua hệ số và chi phí hệ thống.

### 18.4. Không thay thế benchmark

Phân tích khấu hao chứng minh xu hướng tổng chi phí theo kích thước chuỗi. Đo thực nghiệm cho biết hệ số, cache miss, thời gian cấp phát và tác động của môi trường.

## 19. Kết hợp phân tích khấu hao với phân tích xác suất

Một thuật toán có thể có cả chi phí phụ thuộc trạng thái và lựa chọn ngẫu nhiên.

Khi đó, có thể cần chứng minh:

\[
\mathbb{E}[C(\sigma)]\le mA+B
\]

với kỳ vọng theo các lựa chọn ngẫu nhiên được xác định. Đây là cận kỳ vọng cho tổng chi phí chuỗi.

Nếu có thể chứng minh mạnh hơn rằng:

\[
C(\sigma,r)\le mA+B
\]

cho mọi chuỗi hợp lệ và mọi kết quả ngẫu nhiên r, thì ta có cận xác định, không cần lấy kỳ vọng.

### 19.1. Cận kỳ vọng không phải cận xác suất cao

Từ một kỳ vọng nhỏ không thể tự động kết luận mọi lần chạy đều nhanh hoặc xác suất vượt ngưỡng rất thấp. Muốn có bảo đảm xác suất cao, cần thêm công cụ như bất đẳng thức Markov, Chernoff hoặc các lập luận tập trung phù hợp với giả định.

Phân tích khấu hao và phân tích xác suất có thể bổ sung cho nhau, nhưng mỗi kết luận phải giữ đúng loại bảo đảm.

## 20. Quy trình chọn phương pháp phân tích

Khi gặp thuật toán có một số thao tác đắt bất thường, hãy hỏi theo thứ tự:

1. Chi phí của thao tác có phụ thuộc trạng thái trước đó không?
2. Có một chuỗi thao tác hợp lệ mà tổng công việc có thể được đếm trực tiếp không?
3. Có phần tử hoặc đơn vị công việc nào chỉ được tạo một lần và tiêu thụ tối đa một lần không?
4. Có thể gán tín dụng để trả thao tác đắt trong tương lai không?
5. Có thể định nghĩa thế năng không âm trên trạng thái không?
6. Nếu muốn tính trung bình theo dữ liệu, phân bố đầu vào cụ thể là gì?
7. Nếu thuật toán có ngẫu nhiên nội bộ, biến ngẫu nhiên nào được lấy kỳ vọng?
8. Cần cận tổng cho mọi chuỗi, cận kỳ vọng hay cận xác suất cao?
9. Người dùng quan tâm độ trễ từng thao tác hay tổng thông lượng của chuỗi?
10. Có cần đo thực nghiệm để xác định hệ số và chi phí bộ nhớ không?

### 20.1. Sơ đồ quyết định

    Bắt đầu
       |
       v
    Chi phí phụ thuộc trạng thái và chuỗi thao tác?
       |
       +-- Có --> Có thể chặn tổng công việc trên mọi chuỗi?
       |              |
       |              +-- Có --> Phân tích khấu hao
       |              |
       |              +-- Chưa rõ --> Xác định bất biến và ràng buộc trạng thái
       |
       +-- Không --> Có phân bố đầu vào hoặc nguồn ngẫu nhiên?
                      |
                      +-- Có --> Phân tích trung bình / kỳ vọng
                      |
                      +-- Không --> Phân tích trường hợp xấu nhất

Trong nhiều bài toán, có thể cần nhiều nhánh cùng lúc. Ví dụ, bảng băm cần phân tích kỳ vọng do va chạm và khấu hao do tái băm.

## 21. Những lỗi thường gặp

1. **Gọi O(1) khấu hao là O(1) cho từng thao tác.** Một lần resize vẫn có thể tốn O(n).
2. **Dùng average-case mà không nêu phân bố.** Kết quả trung bình không có ý nghĩa đầy đủ nếu thiếu mô hình xác suất.
3. **Cho rằng khấu hao cần đầu vào ngẫu nhiên.** Cận khấu hao có thể đúng cho mọi chuỗi hợp lệ.
4. **Chia một chi phí lớn cho số thao tác mà không chứng minh.** Phải chỉ ra vì sao tổng chi phí của mọi chuỗi được chặn.
5. **Quên trạng thái ban đầu.** Phương pháp thế năng phải tính \(\Phi(D_0)\).
6. **Dùng thế năng âm mà không xử lý hằng số ban đầu.** Cần bảo đảm điều kiện để suy ra cận tổng.
7. **Tích lũy tín dụng nhưng không chứng minh tín dụng không âm.** Khi đó có thể đã tiêu trước ngân sách chưa kiếm được.
8. **Đếm một phần tử bị lấy ra nhiều lần.** Với ngăn xếp, mỗi lần lấy cần có một lần PUSH trước đó.
9. **Nhầm chi phí khấu hao với thời gian đo thực nghiệm.** Chi phí khấu hao là công cụ chứng minh, không phải thời gian chạy từng lần.
10. **Gộp kỳ vọng và khấu hao thành một kết luận không điều kiện.** Phải ghi rõ phần nào dựa trên xác suất, phần nào dựa trên chuỗi.
11. **Bỏ qua thao tác khác trong chuỗi.** Chứng minh cho append không tự động bao gồm xóa hoặc shrink.
12. **Không tính chi phí điều khiển.** Các phép kiểm tra và lời gọi có thể thêm hằng số, dù không đổi bậc tiệm cận.
13. **Suy ra độ trễ xấu nhất từ cận khấu hao.** Cận tổng không giới hạn riêng từng thao tác.
14. **Không nêu mô hình chi phí.** Cần nói rõ sao chép một phần tử, cấp phát hoặc cập nhật được tính thế nào.

## 22. Bài tập tự kiểm tra

### Bài 1: Tìm kiếm tuyến tính

Một khóa chắc chắn có trong mảng n phần tử và vị trí của nó phân bố đều. Số phép so sánh kỳ vọng là bao nhiêu?

**Đáp án:**

\[
\mathbb{E}[C]=\frac{1+2+\cdots+n}{n}=\frac{n+1}{2}
\]

Kết quả dựa trên giả định vị trí phân bố đều.

### Bài 2: Thay đổi phân bố

Nếu khóa trong tìm kiếm tuyến tính luôn nằm ở cuối mảng, số phép so sánh là bao nhiêu?

**Đáp án:**

Thuật toán phải kiểm tra cả n phần tử, nên chi phí là n. Kết quả khác trường hợp phân bố đều vì phân bố đầu vào đã thay đổi.

### Bài 3: Ngăn xếp MULTIPOP

Một chuỗi có m thao tác PUSH, POP và MULTIPOP. Vì sao tổng số phần tử bị lấy ra không vượt số lần PUSH?

**Đáp án:**

Mỗi phần tử được lấy ra phải được đưa vào ngăn xếp trước đó, và một lần PUSH chỉ tạo một phần tử có thể bị lấy ra một lần. Do đó tổng số phần tử bị lấy ra không vượt số PUSH.

### Bài 4: Cận tổng của ngăn xếp

Nếu tổng số lần PUSH là P và tổng số phần tử bị lấy ra là R, với P,R ≤ m, tổng chi phí chuỗi có bậc nào?

**Đáp án:**

Chi phí gồm O(m) chi phí lời gọi, O(P) chi phí đẩy và O(R) chi phí lấy phần tử. Vì P,R ≤ m, tổng là O(m), nên O(1) khấu hao mỗi thao tác.

### Bài 5: Append mảng động

Mảng tăng capacity gấp đôi. Vì sao tổng số phần tử sao chép sau m lần append là O(m)?

**Đáp án:**

Các lần sao chép có kích thước 1, 2, 4, ..., 2^j với 2^j < m. Tổng cấp số nhân nhỏ hơn 2m, nên tổng sao chép tuyến tính theo m.

### Bài 6: Chi phí một lần append

Một mảng đang có n phần tử và đã đầy. Lần append tiếp theo có thể tốn bao nhiêu?

**Đáp án:**

Nếu phải cấp phát mảng mới và sao chép toàn bộ n phần tử cũ, chi phí là Θ(n), cộng một chi phí hằng số để ghi phần tử mới.

### Bài 7: Phương pháp tổng hợp

Phương pháp tổng hợp yêu cầu chứng minh điều gì?

**Đáp án:**

Chứng minh trực tiếp tổng chi phí thực tế của mọi chuỗi m thao tác hợp lệ bị chặn bởi một hàm f(m), rồi chia cho m để thu được chi phí khấu hao trung bình.

### Bài 8: Tín dụng kế toán

Trong phương pháp kế toán, vì sao phải chứng minh tín dụng luôn không âm?

**Đáp án:**

Tín dụng không âm bảo đảm các thao tác đắt đã được thanh toán bằng phần ngân sách tích lũy từ các thao tác trước hoặc hiện tại. Nếu tín dụng âm, chứng minh đã sử dụng ngân sách chưa được tạo ra.

### Bài 9: Công thức thế năng

Với thế năng \(\Phi(D_i)\), công thức chi phí khấu hao của thao tác i là gì?

**Đáp án:**

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

Thế năng tăng làm tăng chi phí được gán; thế năng giảm cho phép dùng phần đã tích lũy.

### Bài 10: Thế năng ngăn xếp

Chọn \(\Phi(D)=size(D)\). PUSH có chi phí thực tế 1. Chi phí khấu hao của PUSH là bao nhiêu?

**Đáp án:**

PUSH làm kích thước tăng một, nên \(\Delta\Phi=1\). Chi phí khấu hao là 1+1=2.

### Bài 11: Phân biệt bảo đảm

Một chứng minh cho thấy append có O(1) khấu hao. Có thể kết luận mọi lần append đều O(1) trong trường hợp xấu nhất không?

**Đáp án:**

Không. Một lần append gây resize vẫn có thể sao chép n phần tử và tốn O(n). Chứng minh chỉ chặn tổng chi phí trên chuỗi append.

### Bài 12: Bảng băm

Trong bảng băm tự mở rộng, tra cứu kỳ vọng O(1) và chèn khấu hao O(1) nói về hai nguồn chi phí nào?

**Đáp án:**

Tra cứu kỳ vọng O(1) xử lý chi phí va chạm theo giả định băm. Chèn khấu hao O(1) phân bổ chi phí tái băm trên chuỗi chèn. Cần giữ riêng hai giả định và không tự suy ra cận xấu nhất O(1).

### Bài 13: Kỳ vọng theo thuật toán

Một thuật toán chọn pivot ngẫu nhiên nhưng đầu vào được cố định. Kỳ vọng thời gian lấy theo nguồn nào?

**Đáp án:**

Lấy kỳ vọng theo các lựa chọn pivot ngẫu nhiên của thuật toán. Đây là kỳ vọng theo ngẫu nhiên nội bộ, không phải trung bình theo phân bố đầu vào.

### Bài 14: Chọn phương pháp

Một cấu trúc có thao tác xóa một phần tử có thể xóa nhiều mục, nhưng mỗi mục chỉ được tạo bởi một thao tác thêm và bị xóa tối đa một lần. Phương pháp nào có thể chứng minh tổng chi phí tuyến tính?

**Đáp án:**

Phương pháp tổng hợp có thể đếm mỗi mục được thêm và xóa tối đa một lần. Phương pháp kế toán có thể gán tín dụng khi thêm; phương pháp thế năng có thể dùng số mục hiện có làm thế năng.

## 23. Quy trình viết kết luận phân tích

Khi trình bày hiệu năng của một thao tác hoặc cấu trúc dữ liệu, hãy viết theo trình tự:

1. Xác định kích thước đầu vào và trạng thái ban đầu.
2. Nêu chi phí xấu nhất của một thao tác riêng lẻ.
3. Nếu dùng average-case, nêu phân bố xác suất và biến ngẫu nhiên.
4. Nếu dùng amortized analysis, nêu chuỗi thao tác hợp lệ và số thao tác m.
5. Chứng minh cận tổng bằng tổng hợp, kế toán hoặc thế năng.
6. Nêu chi phí khấu hao trên mỗi thao tác.
7. Giữ riêng cận xấu nhất từng thao tác và cận tổng chuỗi.
8. Nếu có ngẫu nhiên nội bộ, xác định kỳ vọng đang lấy theo nguồn nào.
9. Nêu rõ giả định về cấp phát, sao chép, va chạm hoặc chi phí bộ nhớ.
10. Đối chiếu kết quả với yêu cầu độ trễ và thông lượng của ứng dụng.

### 23.1. Mẫu phát biểu

Một kết luận rõ ràng có thể theo mẫu:

- “Trong mô hình đầu vào ... với phân bố ..., chi phí kỳ vọng là ...”
- “Với mọi chuỗi m thao tác hợp lệ bắt đầu từ trạng thái ..., tổng chi phí không vượt ...; do đó chi phí khấu hao là ...”
- “Một thao tác riêng lẻ vẫn có thể tốn ..., nên cận khấu hao không phải cận độ trễ từng thao tác.”
- “Kết quả kỳ vọng phụ thuộc giả định ..., còn kết quả khấu hao không cần phân bố xác suất ...”

## 24. Kết luận về khấu hao và trung bình theo phân bố đầu vào

Phân tích trung bình theo phân bố đầu vào tính kỳ vọng chi phí dựa trên một mô hình xác suất. Kết quả phụ thuộc vào cách đầu vào được lấy mẫu; cùng một thuật toán có thể có chi phí trung bình khác nhau dưới các phân bố khác nhau. Nếu thuật toán dùng ngẫu nhiên nội bộ, cần phân biệt kỳ vọng theo dữ liệu với kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán.

Phân tích khấu hao xét tổng chi phí trên một chuỗi thao tác hợp lệ. Nó chứng minh rằng dù một số thao tác riêng lẻ rất đắt, các thao tác đó không thể xảy ra quá thường xuyên hoặc phải được chuẩn bị bởi các thao tác trước. Kết quả thường có dạng tổng chi phí O(m), suy ra O(1) khấu hao mỗi thao tác, và không cần giả định chuỗi được lấy từ một phân bố thuận lợi.

Ba phương pháp tổng hợp, kế toán và thế năng cung cấp những cách chứng minh khác nhau cho cùng một loại bảo đảm. Khi báo cáo kết quả, hãy giữ riêng cận xấu nhất của một thao tác, cận khấu hao của chuỗi và kỳ vọng theo xác suất. Sự phân biệt này giúp đánh giá đúng cả độ trễ của một thao tác, thông lượng của chuỗi và mức độ phụ thuộc vào dữ liệu thực tế.

