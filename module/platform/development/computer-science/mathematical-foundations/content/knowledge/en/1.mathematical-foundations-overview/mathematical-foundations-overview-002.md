# Toán rời rạc, toán liên tục và mối liên hệ giữa hai hướng

Khoa học máy tính thường được gắn với bit, số nguyên và thuật toán hữu hạn. Tuy nhiên, một hệ thống máy tính còn xử lý âm thanh, hình ảnh, thời gian, xác suất, tốc độ truyền và các bài toán tối ưu. Vì vậy, nền tảng toán học cho khoa học máy tính cần cả tư duy rời rạc lẫn tư duy liên tục.

Hai hướng này giúp trả lời những câu hỏi khác nhau. Có bao nhiêu cấu hình hợp lệ là một câu hỏi đếm. Đại lượng thay đổi nhanh đến mức nào là một câu hỏi về tốc độ biến thiên. Trong nhiều bài toán, ta phải nối hai câu hỏi: một thuật toán thực hiện từng bước rời rạc để tìm một giá trị gần tối ưu trên miền số thực.

Trong chương **Bản đồ nền tảng toán**, bài học này giúp bạn xác định đối tượng đang được mô hình hóa, chọn công cụ phù hợp và nhận ra điều gì thay đổi khi chuyển giữa mô hình rời rạc và mô hình liên tục.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đối tượng, biến và cấu trúc thường gặp trong toán rời rạc và toán liên tục.
- Giải thích vì sao “máy tính là số” không làm toán liên tục trở nên không cần thiết.
- Nhận diện các cầu nối: lấy mẫu, xấp xỉ bằng tổng, truy hồi, thư giãn ràng buộc và tính toán số.
- Đọc một bài toán có cả số đếm và đại lượng liên tục mà không ép toàn bộ bài toán vào một phía.
- Nêu rõ giả định và giới hạn của mô hình trước khi dùng nó để lập luận về thuật toán hoặc hệ thống.

## 2. Toán rời rạc nghiên cứu những gì?

Toán rời rạc thường nghiên cứu các phần tử, lựa chọn và cấu trúc mà ta có thể phân biệt theo từng đơn vị: một đỉnh trong đồ thị, một phần tử của tập hợp, một chuỗi ký tự hoặc một trạng thái của chương trình.

Ví dụ, số yêu cầu đang chờ xử lý có thể là:

\[
q\in\{0,1,2,3,\ldots\}.
\]

Giữa trạng thái có hai yêu cầu và trạng thái có ba yêu cầu không có trạng thái “hai phẩy năm yêu cầu đang chờ” nếu mỗi yêu cầu được đếm như một đơn vị nguyên vẹn.

Các công cụ quan trọng bao gồm:

| Công cụ | Đối tượng hoặc câu hỏi điển hình | Liên hệ với máy tính |
|---|---|---|
| Logic | Một phát biểu có đúng không? Hai điều kiện có tương đương không? | Điều kiện trong chương trình, đặc tả và chứng minh tính đúng đắn |
| Tập hợp | Phần tử nào thuộc một nhóm? Hai nhóm giao nhau ra sao? | Kiểu dữ liệu, truy vấn, tập trạng thái |
| Quan hệ và hàm | Các phần tử liên hệ hoặc ánh xạ với nhau thế nào? | Khóa dữ liệu, phụ thuộc, biến đổi đầu vào thành đầu ra |
| Tổ hợp | Có bao nhiêu cách chọn, sắp xếp hoặc cấu hình? | Không gian tìm kiếm, kiểm thử, đếm trường hợp |
| Đồ thị và cây | Những đối tượng nào được kết nối? | Mạng máy tính, phụ thuộc tác vụ, cấu trúc dữ liệu |
| Quy nạp và truy hồi | Một tính chất được duy trì qua từng bước ra sao? | Vòng lặp, đệ quy, phân tích thuật toán |

### Rời rạc không đồng nghĩa với hữu hạn

Tập các bit `0` và `1` là hữu hạn. Tập các số nguyên không âm là vô hạn nhưng vẫn là một miền rời rạc quen thuộc. Một thuật toán cũng có thể được phân tích cho mọi độ dài đầu vào nguyên dương, dù mỗi lần chạy thực tế chỉ xử lý một đầu vào hữu hạn.

Ngược lại, chỉ nhìn vào khả năng đếm các phần tử chưa đủ để hiểu cấu trúc của miền. Chẳng hạn, tập số hữu tỉ có thể liệt kê được nhưng nằm dày đặc trên trục số: giữa hai số hữu tỉ khác nhau luôn có một số hữu tỉ khác. Vì vậy, không nên dùng khẩu quyết “đếm được thì mọi vấn đề đều là toán rời rạc” thay cho việc xem xét cấu trúc và câu hỏi cụ thể.

## 3. Toán liên tục nghiên cứu những gì?

Toán liên tục thường sử dụng các miền như đường thẳng thực, khoảng thời gian hoặc không gian tọa độ, cùng những công cụ mô tả giới hạn và sự biến thiên.

Ví dụ, trong một mô hình lý tưởng, nhiệt độ theo thời gian được biểu diễn bởi:

\[
T:[0,60]\to\mathbb{R},\qquad t\mapsto T(t).
\]

Thời gian có thể nhận mọi giá trị thực trong khoảng đang xét, không chỉ các thời điểm nguyên giây. Mô hình cho phép hỏi nhiệt độ tại giây thứ `2.5`, tốc độ nóng lên quanh một thời điểm, hoặc nhiệt độ trung bình trong cả phút.

Các công cụ thường gặp gồm:

| Công cụ | Ý nghĩa cốt lõi | Ví dụ trong khoa học máy tính |
|---|---|---|
| Giới hạn | Mô tả hành vi khi một biến tiến gần một giá trị hoặc tăng không giới hạn | Sai số xấp xỉ, sự hội tụ của thuật toán số |
| Đạo hàm | Mô tả tốc độ biến thiên cục bộ | Gradient của hàm mất mát, độ nhạy của mô hình |
| Tích phân | Tích lũy một đại lượng biến thiên trên một miền | Diện tích, năng lượng, xác suất trên miền liên tục |
| Phương trình vi phân | Liên hệ một trạng thái với tốc độ thay đổi của nó | Mô phỏng chuyển động, truyền nhiệt, hệ điều khiển |
| Tối ưu liên tục | Tìm giá trị tốt nhất khi các biến chạy trên miền liên tục | Ước lượng tham số, học máy, phân bổ tài nguyên dạng xấp xỉ |

### Miền liên tục không bắt buộc mọi hàm đều liên tục

Một hàm có đầu vào thực vẫn có thể nhảy đột ngột. Ví dụ, hàm cảnh báo:

\[
A(T)=
\begin{cases}
0,&T<80,\\
1,&T\ge 80
\end{cases}
\]

có đầu vào là nhiệt độ thực và đầu ra là hai trạng thái rời rạc. Hàm này không liên tục tại ngưỡng `80`. Cần phân biệt **miền giá trị của biến**, **tính liên tục của hàm** và **nhóm công cụ toán học đang sử dụng**.

Tương tự, đại số tuyến tính xuất hiện ở cả hai hướng. Một ma trận có thể biểu diễn tọa độ thực, nhưng cũng có thể biểu diễn quan hệ kề của một đồ thị. Không nên phân loại một công cụ chỉ bằng tên môn học.

## 4. Phân loại từng thành phần của bài toán

Một hệ thống có thể có nhiều loại biến cùng lúc:

| Thành phần | Mô hình thường dùng | Điều cần chú ý |
|---|---|---|
| Số phần tử của mảng | Số nguyên không âm | Không có độ dài mảng bằng `3.7` |
| Số phép so sánh | Số nguyên không âm | Là số đếm của các thao tác đã định nghĩa |
| Thời gian vật lý | Biến thực trong mô hình lý tưởng | Thiết bị đo thường chỉ cho độ phân giải hữu hạn |
| Khối lượng hoặc nhiệt độ | Biến thực trong mô hình | Dữ liệu đo có sai số và bị lượng tử hóa |
| Trạng thái giao thức | Một tập trạng thái hữu hạn | Chuyển trạng thái xảy ra qua sự kiện |
| Trọng số của mô hình học máy | Vectơ thực trong đặc tả toán | Được biểu diễn gần đúng khi tính bằng số dấu phẩy động |
| Vị trí một robot | Tọa độ thực trong mô hình | Bộ điều khiển cập nhật ở các thời điểm rời rạc |

Với mỗi biến, hãy hỏi:

1. Nó biểu diễn một số lượng nguyên vẹn, một lựa chọn hay một đại lượng đo được?
2. Miền hợp lệ của nó là gì?
3. Thời gian hoặc chỉ số bước được mô hình hóa ra sao?
4. Mô hình dùng giá trị chính xác hay xấp xỉ?
5. Kết luận cần là một bảo đảm đúng với mọi trường hợp, hay một ước lượng đủ tốt?

Một biến viết dưới dạng số thập phân chưa chắc là liên tục. Giá tiền tính theo đơn vị đồng hoặc cent vẫn thuộc một tập giá trị rời rạc. Ngược lại, viết `t = 2` trong ví dụ không có nghĩa thời gian của mô hình chỉ nhận số nguyên.

## 5. Cầu nối thứ nhất: lấy mẫu và lượng tử hóa

Giả sử cảm biến đo nhiệt độ mỗi nửa giây. Từ hàm thời gian liên tục `T(t)`, ta tạo dãy:

\[
t_k=k\Delta t,\qquad T_k=T(k\Delta t),\qquad\Delta t=0.5\text{ giây}.
\]

Chỉ số `k` nhận các giá trị nguyên không âm. Dữ liệu lưu trong chương trình là dãy các phép đo ở những thời điểm được chọn.

Có hai thao tác khác nhau:

- **Lấy mẫu:** chọn các thời điểm đo. Trục thời gian từ liên tục chuyển thành các mốc rời rạc.
- **Lượng tử hóa:** làm tròn giá trị đo về một tập mức có thể biểu diễn, chẳng hạn từng `0.1°C`.

Lấy mẫu thời gian không tự động làm các giá trị toán học của mẫu trở thành hữu hạn mức. Trong thiết bị số, cả hai thao tác thường cùng xuất hiện.

### Tại sao không thể luôn khôi phục đường cong từ các mẫu?

Xét hai tín hiệu lý tưởng:

\[
f(t)=0,\qquad g(t)=\sin(2\pi t).
\]

Nếu chỉ lấy mẫu ở các thời điểm nguyên `t = k`, ta có:

\[
f(k)=g(k)=0\quad\text{với mọi số nguyên }k.
\]

Các mẫu giống nhau, nhưng hai tín hiệu khác nhau giữa các mẫu. Vì vậy, việc nối các điểm đo bằng một đường cong không tự nó chứng minh đường cong đó chính là tín hiệu ban đầu.

Để khôi phục hoặc kiểm soát sai số, cần thêm giả định về tín hiệu và cách lấy mẫu, chẳng hạn giới hạn về các tần số có mặt hoặc mức biến thiên. Một hệ thống chỉ kiểm tra nhiệt độ mỗi giây có thể bỏ lỡ một đỉnh nhiệt ngắn giữa hai lần đo.

**Bài học mô hình hóa:** kết luận đúng trên dữ liệu đã lấy mẫu chưa chắc đúng trên toàn bộ thời gian liên tục.

## 6. Cầu nối thứ hai: tổng rời rạc và tích phân

Tổng cộng các lượng riêng lẻ là thao tác rời rạc. Tích phân mô tả sự tích lũy trên một miền liên tục. Hai công cụ có thể hỗ trợ nhau khi phân tích độ tăng trưởng của thuật toán.

Xét đoạn mã:

```java
long count = 0;
for (int i = 1; i <= n; i++) {
    for (int j = 1; j <= i; j++) {
        count++;
    }
}
```

Giả sử `n` là số nguyên dương đủ nhỏ để các biến không tràn số. Số lần thực hiện `count++` là:

\[
S(n)=\sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

Ta cũng có thể so sánh tổng với diện tích dưới đường `y=x`. Vì `x` tăng trên miền đang xét:

\[
\int_0^n x\,dx
\le \sum_{i=1}^{n}i
\le \int_1^{n+1}x\,dx.
\]

Tính hai tích phân:

\[
\frac{n^2}{2}\le S(n)\le \frac{n^2+2n}{2}.
\]

Các cận cho thấy `S(n)` tăng theo bậc hai, tức là `Θ(n²)`. Công thức tổng cho giá trị chính xác; tích phân cho một cách nhìn hình học và một phương pháp chặn tổng.

Điều này không biến số phép toán thành một đại lượng có thể nhận mọi giá trị thực. Đối tượng cần đếm vẫn rời rạc; công cụ liên tục giúp phân tích nó.

### Xấp xỉ tích phân bằng tổng

Chiều ngược lại cũng rất phổ biến. Muốn ước lượng tổng dữ liệu truyền trong thời gian `T`, từ tốc độ truyền `r(t)`, mô hình liên tục dùng:

\[
D=\int_0^T r(t)\,dt.
\]

Máy tính có thể chia thời gian thành `m` đoạn đều với `\Delta t=T/m` và tính:

\[
D_m=\sum_{k=0}^{m-1}r(k\Delta t)\Delta t.
\]

Nếu `r` liên tục trên đoạn đang xét, các tổng này hội tụ về tích phân khi độ rộng đoạn tiến về `0`. Với một `m` hữu hạn, `D_m` vẫn là xấp xỉ; chất lượng phụ thuộc vào độ chia và đặc điểm của `r`.

Đơn vị cũng phải khớp: tốc độ tính bằng byte/giây nhân với thời gian tính bằng giây cho lượng dữ liệu tính bằng byte.

## 7. Cầu nối thứ ba: truy hồi và phương trình vi phân

Một đại lượng tăng thêm theo từng kỳ có thể được mô hình hóa bằng truy hồi. Nếu sau mỗi bước, giá trị tăng `10%` so với bước trước:

\[
x_{k+1}=1.1x_k.
\]

Với giá trị đầu `x_0`, ta có:

\[
x_k=x_0(1.1)^k.
\]

Ở đây, `k` là chỉ số bước rời rạc. Một mô hình tăng trưởng liên tục khác có dạng:

\[
\frac{dx}{dt}=rx(t),\qquad x(t)=x_0e^{rt}.
\]

Hai mô hình liên quan nhưng không thể tự ý đồng nhất “tăng `10%` mỗi bước” với “tốc độ liên tục `r=0.1`” nếu muốn các giá trị khớp chính xác sau mỗi đơn vị thời gian. Với bước dài một đơn vị, cần:

\[
e^r=1.1\quad\Rightarrow\quad r=\ln(1.1).
\]

### Từ mô hình liên tục đến thuật toán từng bước

Với bước thời gian `h`, một xấp xỉ Euler cho phương trình trên là:

\[
x_{k+1}=x_k+hrx_k.
\]

Thuật toán thực hiện cập nhật rời rạc để xấp xỉ trạng thái liên tục ở các thời điểm `t_k=kh`. Công thức này đến từ việc xấp xỉ đạo hàm bằng tỉ số thay đổi trên một khoảng thời gian.

Việc chọn bước không chỉ ảnh hưởng đến tốc độ chạy. Nó còn có thể ảnh hưởng đến sai số và tính ổn định. Chẳng hạn, với mô hình suy giảm:

\[
\frac{dx}{dt}=-ax,\qquad a>0,
\]

nghiệm chính xác giảm về `0`, còn Euler cho:

\[
x_{k+1}=(1-ah)x_k.
\]

Để hệ số cập nhật có độ lớn nhỏ hơn `1`, cần `0<ah<2`. Nếu chọn `ah>2`, độ lớn của dãy xấp xỉ tăng lên dù nghiệm liên tục đang suy giảm. Một mô hình liên tục đúng không bảo đảm mọi cách rời rạc hóa đều cho kết quả tốt.

## 8. Cầu nối thứ tư: thư giãn bài toán nguyên

Trong nhiều bài toán tài nguyên, quyết định thực tế phải là số nguyên, nhưng ta có thể tạm mở rộng miền để tìm một cận hoặc một gợi ý.

Giả sử cần bố trí số máy chủ `s`, mỗi máy có năng lực lý tưởng `40` yêu cầu/giây, để đáp ứng `95` yêu cầu/giây. Bài toán là:

\[
\min s\quad\text{với}\quad40s\ge95,\qquad s\in\mathbb{Z}_{\ge0}.
\]

Nếu tạm cho `s` nhận giá trị thực không âm, nghiệm tối ưu là:

\[
s_{\mathrm{relax}}=\frac{95}{40}=2.375.
\]

Nghiệm này chưa triển khai được vì không thể bố trí `0.375` máy chủ theo mô hình đang dùng. Với bài toán một biến đơn giản này, làm tròn lên cho nghiệm nguyên tối ưu:

\[
s^*=3.
\]

Phép mở rộng miền từ số nguyên sang số thực được gọi là **thư giãn liên tục**. Với bài toán cực tiểu, miền khả thi lớn hơn có thể cho giá trị tối ưu nhỏ hơn hoặc bằng giá trị tối ưu của bài toán nguyên, nếu các nghiệm tối ưu tương ứng tồn tại. Vì vậy, nó hữu ích để tìm cận dưới.

Tuy nhiên, quy tắc “cứ giải liên tục rồi làm tròn” không đúng cho mọi bài toán. Nếu có nhiều biến liên kết qua giới hạn ngân sách, dung lượng hoặc điều kiện loại trừ, làm tròn từng biến có thể phá vỡ tính khả thi hoặc cho lời giải kém. Cần kiểm tra lại tất cả ràng buộc trên nghiệm nguyên.

## 9. Cầu nối thứ năm: thuật toán rời rạc cho tối ưu liên tục

Giả sử cần tìm giá trị nhỏ nhất của:

\[
L(w)=(w-3)^2,\qquad w\in\mathbb{R}.
\]

Hàm có đạo hàm `L'(w)=2(w-3)` và đạt giá trị nhỏ nhất tại `w=3`.

Thuật toán hạ gradient cập nhật theo từng vòng lặp:

\[
w_{k+1}=w_k-\eta L'(w_k),
\]

trong đó `η` là kích thước bước. Với `η=0.25` và `w_0=0`:

| Bước `k` | `w_k` | `L(w_k)` |
|---|---:|---:|
| 0 | 0 | 9 |
| 1 | 1.5 | 2.25 |
| 2 | 2.25 | 0.5625 |
| 3 | 2.625 | 0.140625 |

Biến tối ưu thuộc miền liên tục; số vòng lặp là rời rạc. Hai đặc điểm này cùng tồn tại trong một thuật toán.

Trong tính toán chính xác, sai lệch với nghiệm tối ưu thỏa:

\[
w_{k+1}-3=(1-2\eta)(w_k-3).
\]

Với hàm cụ thể này, `0<η<1` khiến độ lớn sai lệch giảm qua các bước, trừ trường hợp đã bằng `0`. Điều kiện này được suy ra từ chính công thức cập nhật; không phải quy tắc áp dụng nguyên xi cho mọi hàm mất mát.

Một chương trình thực tế phải bổ sung tiêu chí dừng, chẳng hạn sai lệch đủ nhỏ hoặc đạt giới hạn số vòng lặp. Nó cũng cần tính đến sai số biểu diễn của số dấu phẩy động.

## 10. Máy tính hữu hạn xử lý mô hình liên tục như thế nào?

Một kiểu dữ liệu số dấu phẩy động có độ rộng cố định chỉ biểu diễn được hữu hạn giá trị. Nó không chứa toàn bộ tập số thực. Nhiều số quen thuộc, chẳng hạn `0.1`, không có biểu diễn nhị phân hữu hạn chính xác.

Vì vậy, cần tách ba lớp:

1. **Đối tượng cần mô hình hóa:** âm thanh, nhiệt độ, tọa độ hoặc tham số.
2. **Mô hình toán học:** hàm số thực, phương trình, miền khả thi hoặc bài toán tối ưu.
3. **Cách biểu diễn và thuật toán:** mẫu đo, số dấu phẩy động, phép lặp và quy tắc làm tròn.

Một bài toán có thể có đáp án chính xác trong mô hình toán nhưng được giải gần đúng trên máy tính. Sai số có thể đến từ các nguồn khác nhau:

- **Sai số mô hình:** giả định toán học chưa phản ánh đầy đủ hệ thống thật.
- **Sai số đo:** dữ liệu đầu vào khác giá trị thật.
- **Sai số rời rạc hóa:** thay một miền hoặc một phép toán liên tục bằng hữu hạn bước.
- **Sai số làm tròn:** số và phép tính bị giới hạn bởi biểu diễn hữu hạn.

Tăng độ chính xác số học không tự động sửa được một mô hình thiếu yếu tố quan trọng. Tăng tần suất lấy mẫu cũng không tự động loại bỏ sai số của cảm biến.

## 11. Ví dụ tổng hợp: mô hình hóa một dịch vụ xử lý yêu cầu

Xét một máy chủ xử lý lần lượt từng yêu cầu. Giả sử mỗi yêu cầu cần đúng `0.008` giây phục vụ, không có thời gian chuyển đổi và không có xử lý song song.

Ta có thể mô tả hệ thống bằng các thành phần:

- `N(t)`: số yêu cầu đã đến trước hoặc tại thời điểm `t`.
- `C(t)`: số yêu cầu đã hoàn tất trước hoặc tại thời điểm `t`.
- `Q(t)`: số yêu cầu đang có trong hệ thống, gồm cả yêu cầu đang được phục vụ.

Nếu hệ thống ban đầu rỗng, không hủy yêu cầu và mỗi yêu cầu hoàn tất đúng một lần, thì:

\[
Q(t)=N(t)-C(t).
\]

`t` là thời gian liên tục trong mô hình. Tuy nhiên, `N(t)`, `C(t)` và `Q(t)` nhận các giá trị nguyên và thay đổi qua sự kiện. Đây là ví dụ về **thời gian liên tục nhưng trạng thái rời rạc**.

Năng lực phục vụ lý tưởng khi máy luôn bận là:

\[
\mu=\frac{1}{0.008}=125\text{ yêu cầu/giây}.
\]

Nếu tốc độ đến trung bình là `λ=100` yêu cầu/giây, tỉ số tải trung bình là:

\[
\rho=\frac{\lambda}{\mu}=0.8.
\]

Con số này là một chỉ báo công suất. Nó không xác định đầy đủ thời gian chờ của từng yêu cầu. Một trăm yêu cầu đến đồng thời và một trăm yêu cầu đến đều trong một giây có cùng số lượng đến trong khoảng đó nhưng gây ra hàng đợi khác nhau.

Một xấp xỉ liên tục có thể dùng tốc độ đến và tốc độ phục vụ để ước lượng xu hướng của lượng việc tồn đọng. Trong mô hình đó, lượng việc có thể nhận giá trị thực. Khi cần tính chính xác số yêu cầu hoặc bảo đảm hạn chót cho từng yêu cầu, phải trở lại mô hình sự kiện và các giả định về thời điểm đến.

Các công cụ toán phục vụ những vai trò khác nhau:

| Nhu cầu | Công cụ phù hợp |
|---|---|
| Chứng minh `Q(t)` không âm và mọi yêu cầu hoàn tất đều từng được nhận | Logic, bất biến và lập luận trên sự kiện |
| Tính số yêu cầu đang chờ sau một chuỗi sự kiện cụ thể | Số đếm, dãy trạng thái và mô phỏng rời rạc |
| Ước lượng nhu cầu công suất từ tốc độ trung bình | Mô hình tốc độ và đại số trên số thực |
| Phân tích dữ liệu đến có tính ngẫu nhiên | Xác suất với giả định phân phối được nêu rõ |
| Tìm số máy chủ tối thiểu | Ràng buộc nguyên, có thể kết hợp thư giãn liên tục |

Không có một nhãn duy nhất đủ mô tả toàn bộ hệ thống. Việc chọn mô hình phụ thuộc vào câu hỏi cần trả lời.

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| Rời rạc nghĩa là chỉ có hữu hạn phần tử | Nhiều cấu trúc rời rạc là vô hạn, như tập số nguyên hoặc tập mọi chuỗi hữu hạn trên một bảng chữ cái hữu hạn |
| Có số thập phân thì là toán liên tục | Các mức đo hoặc giá tiền có thể chỉ thuộc một tập giá trị rời rạc |
| Dữ liệu đã được số hóa nên không cần toán liên tục | Nhiều mô hình và mục tiêu tính toán vẫn sử dụng giới hạn, đạo hàm, tích phân hoặc tối ưu liên tục |
| Đầu vào thực thì hàm luôn liên tục | Hàm ngưỡng và hàm lấy phần nguyên có thể có bước nhảy |
| Một biểu đồ mượt là bằng chứng tín hiệu thật mượt | Hình vẽ có thể chỉ là nội suy giữa các mẫu |
| Xấp xỉ đúng xu hướng thì cũng đúng từng trường hợp | Cận tổng thể, trung bình và bảo đảm cho từng sự kiện là những kết luận khác nhau |
| Giải bài toán liên tục rồi làm tròn luôn cho nghiệm nguyên tốt | Cần kiểm tra tính khả thi và chất lượng nghiệm sau làm tròn |
| Thuật toán mô phỏng đúng công thức nên kết quả chắc chắn ổn định | Bước tính, sai số và tính ổn định còn phải được xét |

## 13. Cách chọn công cụ khi gặp bài toán mới

Bắt đầu bằng một phát biểu cụ thể: “Tôi cần chứng minh điều gì, tính chính xác điều gì hoặc ước lượng điều gì?”. Sau đó liệt kê các biến, miền hợp lệ và đơn vị.

Nếu bài toán chủ yếu nói về lựa chọn, trạng thái, tính đúng sai, số cách hoặc số bước, hãy tìm đến logic, tập hợp, quan hệ, tổ hợp, đồ thị và quy nạp. Nếu bài toán chủ yếu nói về biến thiên, tích lũy, độ nhạy hoặc tối ưu trên miền thực, hãy xem xét các công cụ liên tục.

Khi phải chuyển giữa hai hướng, ghi rõ phép chuyển:

- Lấy mẫu ở những thời điểm nào?
- Làm tròn theo độ chính xác nào?
- Dùng tổng nào để xấp xỉ tích phân?
- Miền khả thi đã được mở rộng hoặc thu hẹp ra sao?
- Có cận sai số, điều kiện hội tụ hay yêu cầu ổn định nào?

Sau cùng, kiểm tra kết luận có trả lời đúng câu hỏi ban đầu không. Một ước lượng tốc độ trung bình chưa phải chứng minh hạn chót; một lời giải trên miền số thực chưa phải cấu hình máy chủ nguyên hợp lệ.

## 14. Bài tập tự kiểm tra

### Bài 1 — Phân loại các biến

Một ứng dụng đọc cảm biến mỗi `20` mili giây. Nó lưu số mẫu đã đọc, nhiệt độ đo được và trạng thái cảnh báo bật/tắt. Hãy xác định phần rời rạc, phần liên tục trong mô hình và phần bị giới hạn bởi cách biểu diễn.

**Gợi ý trả lời:** số mẫu và trạng thái cảnh báo là rời rạc. Nhiệt độ vật lý thường được mô hình hóa bằng biến thực. Thời điểm đọc tạo thành dãy rời rạc; giá trị được lưu còn chịu độ phân giải cảm biến và biểu diễn số. Ngưỡng cảnh báo nối đầu vào nhiệt độ với đầu ra trạng thái.

### Bài 2 — Đếm và xấp xỉ

Một chương trình thực hiện `1+2+...+n` thao tác. Với `n=100`, giá trị chính xác và xấp xỉ `n²/2` chênh nhau bao nhiêu?

**Gợi ý trả lời:** giá trị chính xác là `5050`; xấp xỉ là `5000`; chênh lệch là `50`. Cả hai cùng thể hiện tăng trưởng bậc hai, nhưng xấp xỉ không cho số đếm chính xác.

### Bài 3 — Phân biệt hai tốc độ tăng trưởng

Một đại lượng tăng `20%` sau mỗi đơn vị thời gian. Muốn mô hình `x(t)=x_0e^{rt}` khớp ở các thời điểm nguyên, nên chọn `r` bằng bao nhiêu?

**Gợi ý trả lời:** cần `e^r=1.2`, do đó `r=ln(1.2)`. Chọn `r=0.2` tạo ra một mô hình khác.

### Bài 4 — Kiểm tra nghiệm triển khai

Mỗi máy cung cấp `60` đơn vị công suất. Hệ thống cần ít nhất `250` đơn vị. Có thể dùng trực tiếp nghiệm liên tục `250/60` làm số máy không? Nghiệm nguyên tối thiểu là bao nhiêu theo mô hình này?

**Gợi ý trả lời:** không thể dùng số máy lẻ trong mô hình đã cho. Bốn máy cung cấp `240`, chưa đủ; năm máy cung cấp `300`, nên nghiệm nguyên tối thiểu là `5`.

### Bài 5 — Nhìn ra giới hạn của dữ liệu mẫu

Một biểu đồ có các mẫu nhiệt độ tại mỗi giây, tất cả đều dưới `80°C`. Có thể kết luận nhiệt độ chưa từng vượt ngưỡng trong toàn bộ thời gian đo không?

**Gợi ý trả lời:** chưa thể kết luận nếu không có giả định bổ sung về tín hiệu giữa các lần đo. Một đỉnh nhiệt có thể xuất hiện rồi biến mất giữa hai thời điểm lấy mẫu.

## 15. Kết nối với lộ trình nền tảng toán

Logic giúp phát biểu giả định và kết luận rõ ràng. Tập hợp xác định miền giá trị của biến. Quan hệ và hàm mô tả cấu trúc cũng như sự phụ thuộc. Chứng minh và quy nạp giúp kiểm tra các tính chất qua từng bước. Toán tổ hợp, đồ thị và truy hồi cung cấp công cụ mô hình hóa những cấu trúc thường gặp trong thuật toán.

Trên nền đó, các ý tưởng về giới hạn, tốc độ tăng trưởng và xấp xỉ giúp bạn nối thuật toán hữu hạn với mô hình liên tục. Thói quen quan trọng là luôn nói rõ: đối tượng nào đang được đếm, đại lượng nào đang được đo, phép chuyển đổi nào đã được thực hiện và kết luận được bảo đảm trong những giả định nào.
