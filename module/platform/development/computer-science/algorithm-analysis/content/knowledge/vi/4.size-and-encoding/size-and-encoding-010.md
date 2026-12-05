# Phân biệt tham số cố định, tham số thay đổi và dữ liệu nghiệp vụ

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Quy mô và mã hóa**. Khi phân tích một thuật toán, cần xác định đại lượng nào thực sự tăng theo kích thước bài toán, đại lượng nào được giữ cố định trong phạm vi đang xét, và dữ liệu nghiệp vụ nào có thể làm thay đổi đường chạy. Nếu nhầm lẫn ba nhóm này, ta dễ viết sai hàm thời gian, bỏ qua chi phí xử lý dữ liệu hoặc đưa ra kết luận tiệm cận không phù hợp với cách hệ thống được sử dụng.

Ta sẽ dùng ba câu hỏi để phân loại:

- **Tham số cố định:** đại lượng nào được giữ nguyên khi kích thước bài toán tăng trong mô hình đang xét?
- **Tham số thay đổi:** đại lượng nào mô tả quy mô, cấu trúc hoặc khối lượng công việc và có thể tăng giữa các đầu vào?
- **Dữ liệu nghiệp vụ:** những giá trị thực tế nào được thuật toán xử lý, và đặc điểm của chúng có ảnh hưởng đến số thao tác hoặc kích thước biểu diễn không?

Ba nhóm này có vai trò khác nhau. Một giá trị nghiệp vụ có thể tạo ra một tham số thay đổi khi ta đo một đặc điểm của nó, chẳng hạn độ dài mã khách hàng hoặc số lượng khách hàng phân biệt.

## 1. Vì sao phải phân biệt các loại đại lượng?

Một phát biểu như “thuật toán chạy tuyến tính” thường được hiểu là thời gian tăng tuyến tính theo kích thước đầu vào. Nhưng đầu vào có thể có nhiều chiều: số bản ghi, số trường trên mỗi bản ghi, số truy vấn, độ dài khóa, số đỉnh và số cạnh, hoặc số bit của một số nguyên.

Nếu chỉ ký hiệu tất cả bằng n, ta có thể làm mất thông tin quan trọng.

Ví dụ, một chương trình duyệt n bản ghi, và với mỗi bản ghi duyệt k nhãn gắn với nó. Số thao tác tỷ lệ với:

\[
T(n,k)=\Theta(nk)
\]

Nếu k luôn bằng 4 trong mọi đầu vào của hệ thống, ta có thể xem k là hằng số và viết thời gian \(\Theta(n)\). Nhưng nếu k tăng cùng n, chẳng hạn \(k=n\), thời gian trở thành \(\Theta(n^2)\).

Cùng một cấu trúc mã có thể có kết luận tiệm cận khác nhau tùy cách ta định nghĩa họ đầu vào. Vì thế, trước khi rút gọn một biểu thức, phải nói rõ tham số nào cố định và tham số nào được phép thay đổi.

### 1.1. Một hàm thời gian có thể có nhiều tham số

Thay vì luôn viết \(T(n)\), ta có thể cần viết:

- \(T(n,m)\): hai kích thước đầu vào độc lập.
- \(T(V,E)\): số đỉnh và số cạnh của đồ thị.
- \(T(n,q)\): kích thước dữ liệu và số truy vấn.
- \(T(n,L)\): số bản ghi và độ dài khóa tối đa.
- \(T(n,b)\): số phần tử và số bit của một trường số.

Đây là mô hình đa tham số. Nó giúp giữ lại những yếu tố có ảnh hưởng đến chi phí, thay vì gộp chúng vào một biến không rõ nghĩa.

Nếu có quan hệ giữa các tham số, ta có thể thay thế sau khi nêu quan hệ đó. Chẳng hạn, nếu \(m=\Theta(n)\), biểu thức \(T(n,m)=\Theta(nm)\) trở thành \(\Theta(n^2)\). Nếu m luôn bị chặn bởi một hằng số độc lập với n, cùng biểu thức có thể rút gọn thành \(\Theta(n)\).

### 1.2. Ba nhóm đại lượng không phải lúc nào cũng loại trừ nhau

Tham số cố định và tham số thay đổi mô tả cách một đại lượng biến thiên trong một họ đầu vào. Dữ liệu nghiệp vụ mô tả nội dung mà ứng dụng xử lý.

Ví dụ, một đơn hàng có trường mã khách hàng:

- Giá trị mã khách hàng cụ thể là dữ liệu nghiệp vụ.
- Độ dài mã khách hàng có thể là một tham số thay đổi nếu mã dài ngắn khác nhau.
- Nếu hệ thống chỉ cho phép mã có tối đa 12 ký tự và mô hình coi giới hạn đó là cố định, độ dài bị chặn có thể được xem là hằng số trong phân tích theo số đơn hàng.
- Nếu mã là chuỗi tùy ý không có giới hạn cố định, độ dài phải được giữ trong mô hình khi chi phí xử lý phụ thuộc vào nó.

Do đó, không nên chỉ nhìn tên biến hoặc kiểu dữ liệu để phân loại. Hãy xét cách đại lượng thay đổi trong phạm vi bài toán và cách thuật toán sử dụng nó.

## 2. Tham số cố định

Tham số cố định là đại lượng được giữ nguyên khi ta nghiên cứu sự tăng trưởng theo một hoặc nhiều kích thước chính.

Ví dụ:

- Số loại trạng thái trong một giao thức có quy định cố định.
- Số chiều của một không gian nếu ứng dụng luôn làm việc với dữ liệu ba chiều.
- Kích thước bảng chữ cái nếu thuật toán chỉ xử lý một bảng ký tự cố định.
- Số trường cố định trong mỗi bản ghi của một định dạng.
- Một ngưỡng cấu hình cố định của thuật toán.
- Số bộ xử lý P khi ta phân tích một cấu hình song song cụ thể.

Nếu k là một hằng số độc lập với n, thì:

\[
\Theta(nk)=\Theta(n)
\]

Vì k không tăng theo n, nó chỉ ảnh hưởng đến hằng số nhân trong mô hình một biến.

### 2.1. Cố định trong mô hình không có nghĩa là bất biến trong mọi hệ thống

Một tham số chỉ được xem là cố định tương đối với câu hỏi đang phân tích.

Ví dụ, một thuật toán xử lý ảnh có ba kênh màu. Nếu luôn phân tích ảnh RGB, số kênh là 3 và có thể xem là hằng số. Nhưng một hệ thống xử lý ảnh đa phổ có số kênh thay đổi theo thiết bị; khi so sánh các ảnh có số kênh khác nhau, số kênh phải được giữ thành tham số.

Tương tự, số loại truy vấn có thể cố định trong một ứng dụng nhỏ, nhưng trở thành tham số thay đổi khi thiết kế một nền tảng cho phép bổ sung loại truy vấn tùy ý.

Hãy nêu rõ phạm vi:

- “Với số chiều d cố định bằng 3” là một giả định cụ thể.
- “Với d chiều tùy ý” là một mô hình khác.
- “Với số trường tối đa 20” chỉ cho biết trường bị chặn; cần xác định giới hạn có thực sự độc lập với n và có được xem là hằng số trong mô hình hay không.

### 2.2. Tham số bị chặn và tham số cố định

Một đại lượng có thể thay đổi nhưng luôn nằm trong một khoảng cố định. Ví dụ, mỗi bản ghi có từ 1 đến 8 nhãn. Số nhãn k không phải cùng một giá trị ở mọi bản ghi, nhưng \(k\leq 8\).

Nếu thuật toán xử lý mỗi nhãn với chi phí hằng số, tổng số nhãn trên n bản ghi là không quá \(8n\), do đó có cận \(O(n)\). Trong phân tích tiệm cận theo n, giới hạn 8 là hằng số.

Tuy nhiên, nếu giới hạn đó được cấu hình và có thể tăng cùng quy mô triển khai, ta nên giữ nó thành tham số. Chẳng hạn, nếu một hệ thống mở rộng số nhãn tối đa theo số nhóm khách hàng, k có thể không còn là hằng số trong họ hệ thống đang so sánh.

Điểm cần phân biệt là “không đổi trong một lần chạy”, “bị chặn bởi một hằng số” và “không đổi trong toàn bộ họ đầu vào đang phân tích”. Ba phát biểu này không tương đương.

## 3. Tham số thay đổi

Tham số thay đổi là đại lượng có thể nhận các giá trị khác nhau khi đầu vào hoặc workload thay đổi. Nó thường mô tả quy mô hoặc cấu trúc của bài toán.

Các ví dụ phổ biến:

| Ký hiệu | Ý nghĩa thường gặp |
|---|---|
| n | Số phần tử, bản ghi hoặc nút |
| m | Số phần tử ở chiều thứ hai, số cạnh hoặc số quan hệ tùy bài toán |
| V | Số đỉnh của đồ thị |
| E | Số cạnh của đồ thị |
| q | Số truy vấn |
| u | Số lần cập nhật |
| L | Độ dài tối đa của khóa hoặc chuỗi |
| B | Tổng số byte dữ liệu đầu vào |
| b | Số bit cần để biểu diễn một giá trị |
| k | Kích thước kết quả hoặc số phần tử được trả về |

Không có một ký hiệu nào mang ý nghĩa cố định cho mọi bài toán. Điều quan trọng là định nghĩa mỗi tham số ngay khi sử dụng.

### 3.1. Giữ các chiều độc lập khi chưa biết quan hệ

Giả sử thuật toán so sánh mọi cặp phần tử của hai danh sách có kích thước n và m. Thời gian là:

\[
T(n,m)=\Theta(nm)
\]

Nếu hai danh sách luôn có cùng kích thước, \(m=n\), ta có \(\Theta(n^2)\). Nhưng nếu danh sách thứ hai luôn có 10 phần tử, thời gian theo n là \(\Theta(n)\). Nếu m lớn hơn n rất nhiều, chỉ viết \(T(n)\) có thể che mất yếu tố chi phối.

Với đồ thị, thuật toán duyệt danh sách kề thường có thời gian \(O(V+E)\). Nếu đồ thị thưa, E có thể gần tuyến tính theo V; nếu đồ thị dày, E có thể tăng theo \(V^2\). Ta không nên thay \(V+E\) bằng một hàm một biến mà không nêu giả định về mật độ đồ thị.

### 3.2. Tham số của dữ liệu và tham số của workload

Một số tham số mô tả dữ liệu được lưu:

- n: số bản ghi.
- d: số giá trị phân biệt.
- L: độ dài khóa.
- B: tổng dung lượng byte.
- s: kích thước trung bình một bản ghi.

Một số tham số mô tả cách dữ liệu được sử dụng:

- q: số truy vấn.
- u: số cập nhật.
- r: số luồng đồng thời.
- k: số kết quả trả về mỗi truy vấn.
- p: tỉ lệ truy vấn thuộc một loại nhất định.

Hai nhóm này có thể tương tác. Ví dụ, thời gian xử lý dữ liệu có thể phụ thuộc n, còn tổng thời gian phục vụ phụ thuộc cả n và q:

\[
T(n,q)=P(n)+qQ(n)
\]

Nếu mỗi truy vấn trả về trung bình k bản ghi, chi phí xuất kết quả có thể thêm thành phần phụ thuộc k:

\[
Q(n,k)=Q_{\text{lookup}}(n)+\Theta(k)
\]

Mô hình phải thể hiện những đại lượng thực sự làm thay đổi lượng công việc.

## 4. Dữ liệu nghiệp vụ là gì?

Dữ liệu nghiệp vụ là các giá trị mang ý nghĩa trong miền ứng dụng, chẳng hạn:

- Mã đơn hàng, mã khách hàng, mã sản phẩm.
- Số tiền, số lượng, mức chiết khấu.
- Ngày tạo, thời điểm thanh toán, thời hạn giao hàng.
- Trạng thái đơn hàng, loại giao dịch, khu vực.
- Nội dung mô tả, địa chỉ, chuỗi tìm kiếm.

Các giá trị này là nội dung thực tế mà chương trình xử lý. Chúng không tự động trở thành kích thước đầu vào theo cùng một cách.

Ví dụ, khi duyệt n đơn hàng và cộng trường số lượng, số đơn hàng n có thể là tham số quy mô chính. Các giá trị số lượng là dữ liệu nghiệp vụ. Nếu mỗi phép cộng trên kiểu số cố định được xem là một thao tác hằng số, tổng thời gian là \(\Theta(n)\), không phụ thuộc trực tiếp tổng giá trị số lượng.

Nhưng nếu số lượng được lưu dưới dạng số nguyên độ dài tùy ý, chi phí cộng phụ thuộc số bit. Khi đó, độ dài biểu diễn của giá trị nghiệp vụ có thể trở thành một tham số thay đổi.

### 4.1. Giá trị nghiệp vụ có thể ảnh hưởng đến đường chạy

Ngay cả khi giá trị không làm thay đổi kích thước đầu vào, chúng vẫn có thể ảnh hưởng số thao tác thực tế.

Ví dụ:

- Tìm kiếm tuyến tính có thể dừng sớm nếu khóa nằm ở đầu danh sách.
- Thuật toán phân nhánh có thể đi theo nhánh khác tùy giá trị dữ liệu.
- Bảng băm có thể có số va chạm khác nhau theo phân phối khóa.
- Thuật toán nén có thể tạo đầu ra ngắn hoặc dài tùy mức lặp lại của dữ liệu.
- Một bộ lọc có thể trả về rất ít hoặc rất nhiều bản ghi tùy điều kiện nghiệp vụ.
- Dữ liệu đã sắp xếp có thể giúp một số thuật toán kết thúc sớm.

Vì vậy, ta thường mô tả đặc điểm dữ liệu bằng các tham số bổ sung như phân phối, số giá trị phân biệt, tỉ lệ trùng lặp, độ lệch phân bố hoặc độ dài khóa. Các tham số này tóm tắt cách nội dung ảnh hưởng đến công việc.

### 4.2. Giá trị nghiệp vụ không phải lúc nào cũng quan trọng với độ phức tạp

Nếu thuật toán chỉ kiểm tra mỗi giá trị một lần bằng một phép so sánh có chi phí cố định, giá trị cụ thể có thể không ảnh hưởng cận thời gian.

Ví dụ, với một mảng gồm n số nguyên 32 bit, thuật toán đếm số phần tử lớn hơn 0 thực hiện một phép so sánh cho mỗi phần tử. Trong mô hình từ máy cố định, thời gian là \(\Theta(n)\), bất kể các giá trị là 1, 5 hay 100.

Tuy nhiên, nếu thuật toán tìm số lớn nhất bằng số học trên số nguyên tùy ý, hoặc so sánh chuỗi dài tùy ý, chi phí mỗi thao tác không còn mặc nhiên là hằng số. Cần xét độ dài biểu diễn hoặc số ký tự phải kiểm tra.

## 5. Kích thước giá trị và kích thước biểu diễn

Một lỗi phổ biến là dùng giá trị số làm đại diện cho kích thước đầu vào. Trong phân tích thuật toán, kích thước thường được đo bằng lượng thông tin cần để biểu diễn đầu vào.

Một số nguyên dương N có biểu diễn nhị phân dài:

\[
b=\lfloor\log_2 N\rfloor+1
\]

bit. Vì thế, kích thước biểu diễn tăng theo \(\log N\), không phải theo N.

### 5.1. Vòng lặp đến N và độ dài bit của N

Xét thuật toán:

~~~text
COUNT-UP(N):
    count = 0
    for i = 1 to N:
        count = count + 1
    return count
~~~

Nếu biểu diễn đầu vào là số nguyên nhị phân có b bit, thuật toán thực hiện \(\Theta(N)\) vòng lặp. Vì N có thể gần \(2^b\), thời gian theo độ dài đầu vào b có thể là:

\[
T(b)=\Theta(2^b)
\]

Đây là thời gian mũ theo số bit đầu vào, dù chương trình chỉ có một vòng lặp đơn giản. Nếu ta chỉ viết \(\Theta(N)\) mà không giải thích N là giá trị hay độ dài biểu diễn, người đọc có thể hiểu nhầm quy mô tăng trưởng.

### 5.2. Mã hóa nhị phân và mã hóa đơn phân

Cùng một số nguyên N có thể được biểu diễn theo nhiều cách.

- Nhị phân: cần khoảng \(\log_2 N\) bit.
- Đơn phân: cần N ký hiệu.

Thuật toán đếm từ 1 đến N có thời gian \(\Theta(N)\). Nếu đầu vào ở dạng đơn phân, đây là thời gian tuyến tính theo độ dài biểu diễn. Nếu đầu vào ở dạng nhị phân, thời gian là mũ theo số bit.

Do đó, khi phân tích thuật toán số học, cần xác định mô hình đầu vào và cách mã hóa. Đây là lý do phân tích theo số bit rất quan trọng với số nguyên lớn, mật mã và các bài toán số học.

### 5.3. Số nguyên kích thước cố định và số nguyên tùy ý

Trên máy tính thông thường, một số nguyên 32 bit hoặc 64 bit có độ dài biểu diễn cố định. Trong mô hình RAM, phép cộng hoặc so sánh hai từ máy thường được xem là \(O(1)\).

Với số nguyên tùy ý, số bit có thể tăng theo đầu vào. Khi đó:

- Cộng hai số b bit cần thời gian ít nhất tỉ lệ với số bit phải đọc trong mô hình thông thường.
- So sánh có thể dừng sớm khi tìm thấy bit khác nhau, nhưng trường hợp xấu nhất cần xét nhiều bit.
- Nhân số nguyên lớn có chi phí phụ thuộc thuật toán nhân và số bit.
- Bộ nhớ lưu số nguyên cũng tăng theo độ dài bit.

Không nên áp dụng giả định chi phí hằng số của từ máy cho các số nguyên có độ dài không giới hạn mà không nói rõ mô hình.

## 6. Độ dài chuỗi, ký tự và byte

Với dữ liệu văn bản, “độ dài” có thể mang nhiều nghĩa:

- Số byte trong biểu diễn.
- Số đơn vị mã (code unit).
- Số điểm mã Unicode (code point).
- Số ký tự người dùng nhìn thấy (grapheme cluster).

Các đại lượng này không luôn bằng nhau. Một ký tự tiếng Việt có thể được biểu diễn bằng nhiều byte UTF-8; một ký tự nhìn thấy có thể gồm nhiều điểm mã kết hợp.

Nếu thuật toán duyệt byte, chi phí thường phụ thuộc số byte B. Nếu thuật toán xử lý điểm mã, chi phí phụ thuộc số điểm mã và cách giải mã. Nếu phải phân đoạn ký tự hiển thị, chi phí còn phụ thuộc quy tắc Unicode được sử dụng.

Với chuỗi gồm n ký tự có độ dài thay đổi, nếu độ dài byte trung bình là s, tổng dữ liệu có thể gần \(B=ns\). Nhưng khi phân tích trường hợp xấu nhất, nên dùng độ dài tối đa L hoặc tổng độ dài thực tế thay vì chỉ dùng trung bình.

### 6.1. Ví dụ tìm kiếm chuỗi

Giả sử có n khóa dạng chuỗi và cần so sánh khóa với chuỗi truy vấn. Nếu mỗi phép so sánh chuỗi có thể phải đọc đến L ký tự, thì một phép so sánh có chi phí \(O(L)\). Quét tuyến tính n khóa có thể cần:

\[
T(n,L)=O(nL)
\]

Nếu khóa có độ dài khác nhau \(L_i\), mô hình chi tiết hơn có thể dùng tổng độ dài khóa được so sánh:

\[
T=O\left(\sum_{i=1}^{n}L_i\right)
\]

Trong một số trường hợp, thuật toán dừng so sánh sớm khi ký tự đầu khác nhau. Khi đó thời gian thực tế phụ thuộc nội dung và phân phối chuỗi. Cận xấu nhất vẫn phải xét các chuỗi có tiền tố chung dài.

### 6.2. Ví dụ mã hóa và I/O

Một tệp có n dòng không nhất thiết có dung lượng tỷ lệ với n nếu độ dài dòng thay đổi. Nếu tổng số byte là B, đọc toàn bộ tệp ít nhất cần thời gian tỉ lệ với B trong mô hình I/O tuần tự:

\[
T_{\text{read}}(B)=\Theta(B)
\]

Nếu chỉ báo “đọc n dòng” mà không nêu độ dài dòng, ta có thể bỏ sót chi phí khi một dòng chứa nội dung rất lớn.

Với dữ liệu nghiệp vụ, hãy cân nhắc cả số bản ghi lẫn tổng byte. Số bản ghi phù hợp để mô tả số lần xử lý logic; số byte phù hợp để mô tả lưu trữ, truyền tải và đọc/ghi.

## 7. Ví dụ xuyên suốt: phân tích một tập đơn hàng

Giả sử một hệ thống xử lý danh sách đơn hàng. Mỗi đơn hàng gồm mã đơn, mã khách hàng, thời điểm tạo, số tiền và trạng thái.

Ta có thể phân loại các đại lượng như sau:

| Đại lượng | Nhóm | Cách sử dụng trong mô hình |
|---|---|---|
| n: số đơn hàng | Tham số thay đổi | Quy mô tập dữ liệu |
| q: số truy vấn báo cáo | Tham số thay đổi | Khối lượng công việc |
| u: số cập nhật trạng thái | Tham số thay đổi | Chi phí duy trì dữ liệu |
| L: độ dài tối đa của mã | Tham số thay đổi nếu không bị chặn cố định | Chi phí so sánh, băm hoặc lưu khóa |
| d: số khách hàng phân biệt | Tham số thay đổi | Mức độ trùng lặp của mã khách hàng |
| Số trường của bản ghi | Có thể cố định | Hệ số nếu định dạng luôn có cùng số trường |
| Trạng thái đơn hàng cụ thể | Dữ liệu nghiệp vụ | Ảnh hưởng điều kiện lọc và phân nhánh |
| Giá trị số tiền | Dữ liệu nghiệp vụ | Có thể ảnh hưởng bit-length nếu dùng số nguyên lớn |
| Thời điểm tạo | Dữ liệu nghiệp vụ | Có thể ảnh hưởng thứ tự, phân vùng và truy vấn theo thời gian |

Giả sử hệ thống cần đếm số đơn hàng theo khách hàng.

Một cách đơn giản là với mỗi truy vấn, duyệt n đơn hàng và so sánh mã khách hàng. Nếu mỗi mã có độ dài tối đa L, cận xấu nhất của một truy vấn có thể là \(O(nL)\). Với q truy vấn:

\[
T_{\text{scan}}(n,L,q)=O(qnL)
\]

Ta có thể xây dựng bảng băm từ mã khách hàng đến số đơn hàng tương ứng. Nếu việc băm và so sánh một khóa dài L tốn \(O(L)\), xây dựng chỉ mục có thể cần \(O(nL)\) trong mô hình đơn giản. Sau đó, tra cứu một mã tốn kỳ vọng \(O(L)\) để băm và xác nhận khóa, ngoài chi phí xử lý kết quả.

Mô hình có thể viết:

\[
T_{\text{index}}(n,L,q)=O(nL+qL)
\]

Đây là mô hình đơn giản với giả định bảng băm có hành vi kỳ vọng phù hợp. Nếu mã khách hàng có độ dài cố định và bị chặn bởi một giới hạn không đổi, L có thể được xem là hằng số; khi đó hai mô hình rút gọn theo n và q.

Nếu khóa dài tùy ý, bỏ L sẽ làm mô hình thiếu thông tin. Nếu mã khách hàng có độ dài cố định nhưng số lượng khách hàng phân biệt d thay đổi, d có thể ảnh hưởng số mục trong bảng và bộ nhớ chỉ mục.

Ví dụ này cho thấy một trường nghiệp vụ như mã khách hàng vừa là nội dung dữ liệu, vừa có thể có thuộc tính kích thước cần đưa vào mô hình.

## 8. Phân biệt tham số của thuật toán với giá trị trong dữ liệu

Trong mã nguồn, tên biến không quyết định vai trò phân tích. Một biến có thể chứa giá trị nghiệp vụ, chỉ số, kích thước hoặc cấu hình. Ta cần xem cách nó được dùng.

Ví dụ:

~~~text
for each order in orders:
    if order.amount >= threshold:
        total = total + order.amount
~~~

Trong đoạn mã này:

- n = số đơn hàng là tham số thay đổi.
- threshold là tham số cấu hình; nếu giữ nguyên khi n tăng thì là tham số cố định.
- order.amount là dữ liệu nghiệp vụ.
- Tổng số tiền total là trạng thái tính toán, không tự động là tham số kích thước.
- Nếu amount là số nguyên tùy ý, số bit của amount có thể trở thành một tham số bổ sung.

Nếu phép so sánh và cộng được thực hiện trên số có độ dài cố định, mỗi vòng lặp có chi phí hằng số và tổng thời gian là \(\Theta(n)\). Nếu amount có độ dài bit thay đổi và phép cộng tốn thời gian theo số bit, mô hình cần thêm tham số b hoặc tổng số bit được xử lý.

### 8.1. Cấu hình có thể chuyển từ cố định thành thay đổi

Giả sử threshold được cấu hình một lần khi khởi động. Trong một lần chạy, nó không thay đổi. Nhưng nếu ta so sánh nhiều triển khai với các ngưỡng khác nhau, threshold trở thành tham số trong nghiên cứu.

Tương tự, số luồng P có thể cố định khi benchmark trên một máy. Khi nghiên cứu khả năng mở rộng song song, P chính là tham số thay đổi cần khảo sát.

Vì vậy, không có danh sách tuyệt đối những biến “luôn là hằng số”. Phân loại phụ thuộc vào câu hỏi và họ trường hợp mà ta muốn mô tả.

## 9. Chọn đại lượng kích thước phù hợp

Để chọn kích thước đầu vào, hãy bắt đầu từ lượng thông tin và công việc mà thuật toán xử lý.

### 9.1. Câu hỏi định hướng

- Thuật toán duyệt bao nhiêu phần tử?
- Có bao nhiêu quan hệ hoặc cạnh cần xét?
- Có bao nhiêu truy vấn và cập nhật?
- Mỗi khóa hoặc chuỗi dài tối đa bao nhiêu?
- Đầu ra có thể chứa bao nhiêu phần tử?
- Dữ liệu được biểu diễn bằng bao nhiêu byte hoặc bit?
- Các giá trị có độ dài thay đổi hay bị giới hạn bởi kiểu máy?
- Phân phối dữ liệu có làm thay đổi đường chạy hoặc số lần va chạm không?

Một tham số kích thước tốt cần gắn trực tiếp với lượng công việc hoặc dung lượng dữ liệu. Nếu hai đầu vào có cùng n nhưng khác biệt lớn về chi phí do L hoặc E, hãy giữ thêm tham số.

### 9.2. Không gộp tham số quá sớm

Giả sử một thuật toán có:

\[
T(n,m)=\Theta(n+m)
\]

Nếu ta biết \(m\leq n\), có thể suy ra \(T(n,m)=\Theta(n)\). Nhưng nếu chưa biết quan hệ giữa m và n, kết luận một biến có thể sai.

Tương tự:

\[
T(n,m)=\Theta(nm)
\]

không thể rút gọn thành \(\Theta(n^2)\) nếu chưa biết \(m=\Theta(n)\).

Nên giữ biểu thức đa tham số trước, sau đó phân tích các kịch bản:

- m cố định.
- \(m=\Theta(n)\).
- \(m=\Theta(\log n)\).
- \(m\) lớn hơn n.
- m bị giới hạn bởi một hằng số.

Cách này làm rõ giả định và giúp kết luận dễ tái sử dụng.

### 9.3. Chọn kích thước theo loại tài nguyên

Một thuật toán có thể cần nhiều cách đo khác nhau:

| Tài nguyên | Đại lượng có thể cần |
|---|---|
| Thời gian CPU | Số phần tử, số phép toán, số bit |
| Bộ nhớ | Số phần tử lưu, tổng byte, số nút cấu trúc |
| I/O | Tổng byte, số khối đọc/ghi |
| Mạng | Số thông điệp, tổng byte truyền, số vòng giao tiếp |
| Đầu ra | Số phần tử hoặc số byte được tạo |
| Song song | Công việc, độ sâu, số bộ xử lý |

Không có một n duy nhất luôn mô tả đầy đủ mọi tài nguyên. Ví dụ, một thuật toán có thể dùng \(O(n)\) phép toán nhưng truyền \(O(n^2)\) byte nếu mỗi phần tử được gửi cho nhiều nút khác.

## 10. Đưa dữ liệu nghiệp vụ vào phân tích trung bình và xác suất

Trong nhiều ứng dụng, thời gian không chỉ phụ thuộc kích thước mà còn phụ thuộc phân phối dữ liệu.

Ví dụ:

- Tìm kiếm tuyến tính phụ thuộc vị trí trung bình của phần tử cần tìm.
- Bảng băm phụ thuộc phân phối khóa và va chạm.
- Cây tìm kiếm có thể mất cân bằng theo thứ tự chèn.
- Bộ lọc phụ thuộc tỉ lệ bản ghi thỏa điều kiện.
- Thuật toán nén phụ thuộc mức lặp lại và cấu trúc nội dung.

Nếu dùng phân tích trung bình hoặc kỳ vọng, phải xác định phân phối nào được giả định. Không thể chỉ nói “dữ liệu thực tế thường như vậy” mà không mô tả đặc điểm cần thiết.

### 10.1. Ví dụ tìm kiếm tuyến tính

Giả sử giá trị cần tìm có xác suất như nhau ở mỗi vị trí trong mảng n phần tử, và luôn tồn tại. Số phép so sánh trung bình là:

\[
E[C]=\frac{1+2+\cdots+n}{n}=\frac{n+1}{2}
\]

Do đó, chi phí trung bình là \(\Theta(n)\). Nếu phần tử có thể không tồn tại, cần bổ sung xác suất của trường hợp đó; một truy vấn không tìm thấy sẽ duyệt toàn bộ n phần tử.

Nếu dữ liệu thường xuyên có phần tử ở đầu, chi phí trung bình thực tế có thể thấp hơn. Nhưng kết luận này phụ thuộc phân phối vị trí, không phải chỉ kích thước n.

### 10.2. Đặc trưng phân phối có thể trở thành tham số

Một số đại lượng tóm tắt dữ liệu:

- d: số giá trị phân biệt.
- p: tỉ lệ phần tử thỏa điều kiện.
- \(\rho\): hệ số tải của bảng băm.
- \(\sigma\): độ lệch hoặc mức độ tập trung của phân phối.
- L: độ dài khóa hoặc chuỗi.
- k: số kết quả trả về.

Các tham số này có thể ảnh hưởng thời gian trung bình, số va chạm, dung lượng chỉ mục hoặc kích thước kết quả. Khi chúng thay đổi đáng kể giữa các workload, nên ghi nhận và phân tích riêng.

## 11. Cách mô tả một mô hình rõ ràng

Một mô hình chi phí nên có phần định nghĩa tham số trước khi viết công thức.

Ví dụ:

> Xét n bản ghi, mỗi bản ghi có một khóa chuỗi dài không quá L byte. Hệ thống xây dựng chỉ mục một lần và phục vụ q truy vấn. Dữ liệu không thay đổi trong giai đoạn truy vấn. Số trường trong bản ghi là cố định; chi phí băm hoặc so sánh một khóa bị chặn bởi O(L).

Từ đó có thể lập mô hình:

\[
T(n,L,q)=P(n,L)+qQ(n,L)
\]

Nếu xây dựng chỉ mục cần xử lý mọi khóa một lần và mỗi truy vấn xử lý một khóa:

\[
T(n,L,q)=O(nL+qL)
\]

Nếu L được giữ cố định, biểu thức rút gọn thành \(O(n+q)\). Nếu L tăng theo n, không thể loại bỏ L.

Một mô hình tốt nên nêu:

1. Miền đầu vào và cấu trúc dữ liệu.
2. Các tham số thay đổi và đơn vị đo.
3. Những tham số được giả định cố định hoặc bị chặn.
4. Đặc điểm dữ liệu nghiệp vụ có thể ảnh hưởng đường chạy.
5. Cách mã hóa và độ dài biểu diễn.
6. Mô hình tính toán và tài nguyên đang phân tích.
7. Loại cận: tốt nhất, xấu nhất, trung bình hay kỳ vọng.

## 12. Những lỗi phân loại thường gặp

**Coi mọi biến trong mã là tham số thay đổi.** Một biến đếm vòng lặp có thể chỉ là trạng thái nội bộ; giá trị của nó không nhất thiết là một chiều độc lập của kích thước đầu vào.

**Coi mọi cấu hình là hằng số vĩnh viễn.** Một ngưỡng có thể cố định trong một lần chạy nhưng thay đổi giữa các hệ thống hoặc workload.

**Gộp nhiều kích thước thành n mà không nêu quan hệ.** Số bản ghi và độ dài khóa, số đỉnh và số cạnh, số truy vấn và kích thước dữ liệu có thể tăng độc lập.

**Dùng giá trị số thay cho độ dài biểu diễn.** Một số rất lớn có thể chỉ cần ít bit hơn nhiều so với giá trị của nó; thuật toán lặp N lần có thể là mũ theo số bit của N.

**Coi mọi phép toán trên dữ liệu nghiệp vụ là hằng số.** So sánh chuỗi dài tùy ý, cộng số nguyên lớn hoặc đọc một trường văn bản dài có chi phí phụ thuộc độ dài.

**Bỏ qua phân phối dữ liệu.** Dữ liệu trùng lặp, lệch, đã sắp xếp hoặc có tiền tố chung có thể làm thay đổi đường chạy và chi phí trung bình.

**Chỉ đếm số bản ghi mà bỏ qua dung lượng byte.** Hai tập dữ liệu cùng n bản ghi có thể có kích thước lưu trữ và I/O rất khác nhau.

**Loại bỏ tham số trước khi xác định workload.** Việc rút gọn chỉ hợp lệ sau khi chứng minh tham số đó cố định hoặc có quan hệ xác định với tham số khác.

## 13. Bài tập tự kiểm tra

**Bài 1.** Một thuật toán duyệt n bản ghi và kiểm tra k trường trong mỗi bản ghi. Hãy viết thời gian theo n và k. Khi nào có thể rút gọn thành \(\Theta(n)\)?

**Bài 2.** Một đồ thị có V đỉnh và E cạnh. Vì sao chỉ dùng V để mô tả quy mô có thể không đủ khi phân tích thuật toán duyệt cạnh?

**Bài 3.** Một chương trình lặp từ 1 đến N, trong đó N được nhập dưới dạng số nhị phân. Nếu đầu vào có b bit, hãy mô tả thời gian theo N và theo b.

**Bài 4.** Một hệ thống lưu n mã khách hàng dạng chuỗi. Mỗi mã dài tối đa L byte. Vì sao phân tích chỉ theo n có thể bỏ qua chi phí đáng kể?

**Bài 5.** Một cấu hình có 8 luồng xử lý. Trong benchmark hiện tại, số luồng được giữ cố định. Khi nghiên cứu khả năng mở rộng, số luồng có vai trò gì?

**Bài 6.** Một tập dữ liệu có n giao dịch nhưng chỉ d khách hàng khác nhau. Hãy nêu một tình huống mà d có thể ảnh hưởng bộ nhớ hoặc thời gian của cấu trúc chỉ mục.

**Bài 7.** Một thuật toán có thời gian \(T(n,k)=\Theta(nk)\). Hãy phân tích kết quả khi k cố định, \(k=\Theta(\log n)\) và \(k=\Theta(n)\).

### Gợi ý đáp án

1. Thời gian là \(\Theta(nk)\) nếu mỗi lần kiểm tra tốn hằng số. Có thể rút gọn thành \(\Theta(n)\) khi k bị chặn bởi một hằng số độc lập với n.
2. Vì E có thể thay đổi đáng kể khi V giữ nguyên. Một đồ thị thưa và một đồ thị dày có cùng số đỉnh nhưng số cạnh rất khác.
3. Thời gian là \(\Theta(N)\) theo giá trị N. Với biểu diễn nhị phân b bit, N có thể gần \(2^b\), nên thời gian có thể là \(\Theta(2^b)\).
4. So sánh hoặc băm mỗi mã có thể phải xử lý đến L byte. Một mô hình phù hợp hơn là \(T(n,L)\), chẳng hạn cận \(O(nL)\) cho một lượt xử lý tất cả mã.
5. Trong benchmark một cấu hình, số luồng là tham số cố định. Khi nghiên cứu khả năng mở rộng, số luồng trở thành tham số thay đổi P.
6. Nếu xây dựng chỉ mục ánh xạ khách hàng đến danh sách giao dịch, số mục chính có thể phụ thuộc d; dung lượng danh sách liên kết giao dịch vẫn phụ thuộc n. d ảnh hưởng số khóa phân biệt và chi phí lưu phần chỉ mục.
7. Nếu k cố định, thời gian là \(\Theta(n)\). Nếu \(k=\Theta(\log n)\), thời gian là \(\Theta(n\log n)\). Nếu \(k=\Theta(n)\), thời gian là \(\Theta(n^2)\).

## Kết luận

Phân tích đúng bắt đầu từ việc gọi tên và định nghĩa các đại lượng. Tham số cố định chỉ được xem là hằng số trong phạm vi mà nó thực sự không tăng cùng quy mô bài toán. Tham số thay đổi mô tả kích thước, cấu trúc và khối lượng công việc. Dữ liệu nghiệp vụ là nội dung thực tế; đặc điểm của nó có thể ảnh hưởng đường chạy, độ dài biểu diễn, phân phối và chi phí xử lý.

Hãy giữ mô hình đa tham số khi các chiều đầu vào có thể tăng độc lập, phân biệt giá trị với số bit hoặc số byte cần để biểu diễn, và chỉ rút gọn công thức sau khi nêu rõ quan hệ giữa các tham số. Cách làm này giúp kết luận về thời gian, bộ nhớ và I/O phản ánh đúng bài toán mà thuật toán thực sự giải quyết.
