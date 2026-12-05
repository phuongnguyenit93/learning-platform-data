# Toán rời rạc, toán liên tục và mối liên hệ giữa hai hướng

Khoa học máy tính nghiên cứu cả những đối tượng có thể đếm và những đại lượng biến thiên. Một chương trình có thể thao tác trên tập đỉnh của đồ thị, chuỗi ký tự hoặc trạng thái của máy hữu hạn; chương trình khác có thể tính quỹ đạo của robot, xử lý tín hiệu âm thanh hoặc tối ưu tham số của mô hình học máy. Hai nhóm bài toán này thường được mô tả bằng hai góc nhìn toán học: **toán rời rạc** và **toán liên tục**.

Hai hướng không tách biệt thành hai thế giới độc lập. Một đồ thị có tập đỉnh rời rạc vẫn có thể mang trọng số là số thực. Một tín hiệu vật lý biến thiên liên tục có thể được lấy mẫu thành dãy số để máy tính xử lý. Nhiều hệ thống phần mềm kết hợp quyết định rời rạc với phép tính trên đại lượng liên tục. Hiểu được đặc điểm của từng hướng và cách chúng kết hợp giúp chọn mô hình phù hợp, lập luận về tính đúng đắn và đánh giá giới hạn của thuật toán.

## 1. Phân biệt đối tượng rời rạc và đối tượng liên tục

### 1.1. Toán rời rạc

Toán rời rạc nghiên cứu các đối tượng được xem như những phần tử riêng biệt. Ta có thể liệt kê, đếm hoặc mô tả quan hệ giữa các phần tử đó. Tập giá trị có thể hữu hạn hoặc vô hạn đếm được.

Ví dụ:

- Số lượng người dùng trong một hệ thống: \(0, 1, 2, \ldots\).
- Các đỉnh và cạnh của một đồ thị biểu diễn mạng máy tính.
- Các ký tự, token và chuỗi trong một ngôn ngữ hình thức.
- Những trạng thái của một máy trạng thái hữu hạn.
- Tập các quyền truy cập, vai trò hoặc lựa chọn cấu hình.

Các số tự nhiên là một ví dụ về tập rời rạc vô hạn. Vì vậy, “rời rạc” không có nghĩa là “chỉ có một số hữu hạn giá trị”. Điểm quan trọng là các phần tử được phân biệt và mô hình không giả định có mọi giá trị trung gian giữa hai phần tử bất kỳ.

### 1.2. Toán liên tục

Toán liên tục nghiên cứu các đại lượng được mô hình hóa bằng miền giá trị liên tục, thường là một khoảng trên trục số thực hoặc một miền trong không gian nhiều chiều. Giữa hai giá trị thực khác nhau luôn có những giá trị thực khác.

Ví dụ:

- Thời gian thực hiện một tác vụ, nếu được mô hình hóa như đại lượng thực.
- Nhiệt độ, áp suất, vận tốc và vị trí trong một hệ thống vật lý.
- Cường độ tín hiệu âm thanh tại một thời điểm.
- Góc quay hoặc tọa độ của một vật thể trong đồ họa máy tính.
- Tham số thực được điều chỉnh trong quá trình tối ưu hóa.

Toán liên tục thường dùng giới hạn, đạo hàm, tích phân, đại số tuyến tính và phương trình vi phân để mô tả sự biến thiên, tích lũy và mối quan hệ giữa các đại lượng.

### 1.3. Bảng so sánh

| Khía cạnh | Toán rời rạc | Toán liên tục |
|---|---|---|
| Đối tượng thường gặp | Phần tử, tập hợp, chuỗi, đồ thị, trạng thái | Đại lượng thực, hàm số, vector, trường và tín hiệu |
| Miền giá trị | Các giá trị tách biệt; có thể hữu hạn hoặc vô hạn đếm được | Miền có các giá trị trung gian liên tục, thường là một phần của \(\mathbb{R}^n\) |
| Câu hỏi điển hình | Có bao nhiêu cách? Có đường đi không? Điều kiện nào luôn đúng? | Đại lượng thay đổi ra sao? Tốc độ biến thiên thế nào? Giá trị cực trị ở đâu? |
| Công cụ tiêu biểu | Logic, tập hợp, quan hệ, tổ hợp, đồ thị, quy nạp | Giới hạn, đạo hàm, tích phân, đại số tuyến tính, tối ưu liên tục |
| Ứng dụng thường gặp | Cấu trúc dữ liệu, thuật toán, cơ sở dữ liệu, mạng, ngôn ngữ hình thức | Đồ họa, mô phỏng, xử lý tín hiệu, robot, tối ưu hóa và học máy |

Bảng này mô tả xu hướng, không phải quy tắc phân loại tuyệt đối. Một bài toán có thể chứa cả cấu trúc rời rạc lẫn đại lượng liên tục.

### 1.4. Miền giá trị và tính liên tục của hàm là hai khái niệm khác nhau

Cần phân biệt **biến nhận giá trị liên tục** với **hàm số liên tục**. Một hàm có miền xác định là số thực vẫn có thể bị gián đoạn. Ngược lại, một hàm được tính trên các đầu vào nguyên có thể được mở rộng hoặc xấp xỉ bằng một hàm liên tục để phân tích.

Hàm \(f\) liên tục tại điểm \(a\) nếu với mọi sai số đầu ra \(\varepsilon > 0\), tồn tại một khoảng đầu vào \(\delta > 0\) sao cho:

\[
|x-a| < \delta \quad \Longrightarrow \quad |f(x)-f(a)| < \varepsilon.
\]

Ý nghĩa trực quan là khi đầu vào thay đổi đủ nhỏ quanh \(a\), đầu ra cũng thay đổi nhỏ quanh \(f(a)\). Đây là thuộc tính của hàm số, không đơn thuần là thuộc tính của kiểu dữ liệu mà chương trình dùng để lưu giá trị.

## 2. Những công cụ cốt lõi của toán rời rạc

Toán rời rạc cung cấp ngôn ngữ để mô hình hóa cấu trúc, lựa chọn, quan hệ và các bước tính toán hữu hạn.

### 2.1. Logic và chứng minh

Logic mệnh đề biểu diễn các phát biểu có giá trị đúng hoặc sai. Các phép phủ định, hội, tuyển, kéo theo và tương đương giúp diễn đạt điều kiện trong chương trình một cách chính xác.

Ví dụ, điều kiện cho phép một người dùng truy cập tài nguyên có thể được viết:

\[
\operatorname{allowed}(u,r) = \operatorname{authenticated}(u)
\land \operatorname{hasPermission}(u,r).
\]

Logic vị từ mở rộng cách diễn đạt bằng lượng từ:

- \(\forall x\): với mọi \(x\).
- \(\exists x\): tồn tại ít nhất một \(x\).

Chẳng hạn, phát biểu “mọi phần tử trong danh sách đều không âm” có dạng:

\[
\forall x \in A,\; x \geq 0.
\]

Các kỹ thuật chứng minh như chứng minh trực tiếp, phản chứng, phản đảo và quy nạp toán học giúp xác lập tính đúng đắn của thuật toán. Khi chứng minh một vòng lặp, ta thường xây dựng **bất biến vòng lặp**: một mệnh đề đúng trước vòng lặp và vẫn đúng sau mỗi lần lặp. Kết hợp bất biến với điều kiện kết thúc cho phép suy ra kết quả cuối cùng.

### 2.2. Tập hợp, quan hệ và hàm

Tập hợp mô tả một nhóm đối tượng. Các phép hợp, giao, hiệu và tập con hữu ích khi mô hình hóa nhóm người dùng, quyền truy cập, tập trạng thái hoặc dữ liệu thỏa điều kiện.

Quan hệ mô tả cách các phần tử liên kết với nhau. Quan hệ có thể biểu diễn quan hệ thứ tự, phụ thuộc, tương đương hoặc kết nối. Ví dụ, quan hệ “là phụ thuộc trực tiếp của” giữa các tác vụ tạo thành cơ sở để xây dựng đồ thị phụ thuộc.

Hàm ánh xạ mỗi phần tử của miền xác định đến đúng một phần tử trong miền giá trị. Trong phần mềm, hàm có thể mô tả phép chuyển đổi dữ liệu, phép tính điểm hoặc ánh xạ mã định danh sang thông tin tương ứng. Việc xác định rõ miền xác định và miền giá trị giúp phát hiện trường hợp đầu vào không hợp lệ và tránh diễn giải mơ hồ.

### 2.3. Tổ hợp và nguyên lý đếm

Tổ hợp trả lời câu hỏi có bao nhiêu cách chọn, sắp xếp hoặc tạo cấu hình. Hai quy tắc cơ bản là:

- **Quy tắc cộng:** nếu hai nhóm lựa chọn loại trừ nhau có lần lượt \(m\) và \(n\) cách, tổng số cách chọn thuộc một trong hai nhóm là \(m+n\).
- **Quy tắc nhân:** nếu một quy trình gồm hai bước độc lập có lần lượt \(m\) và \(n\) lựa chọn, số cặp lựa chọn là \(mn\).

Ví dụ, một mã gồm 3 chữ số, mỗi vị trí có thể nhận một trong 10 chữ số và được phép lặp, có:

\[
10 \times 10 \times 10 = 10^3 = 1000
\]

mã khác nhau. Nếu không cho phép lặp, số mã là \(10 \times 9 \times 8 = 720\). Sự khác nhau giữa hai kết quả đến từ điều kiện của mô hình.

Nguyên lý đếm cũng giúp ước lượng số trạng thái mà chương trình có thể phải xét. Khi số cấu hình tăng theo hàm mũ, việc duyệt toàn bộ thường nhanh chóng trở nên không khả thi.

### 2.4. Đồ thị và cấu trúc mạng

Đồ thị được biểu diễn bởi \(G=(V,E)\), trong đó \(V\) là tập đỉnh và \(E\) là tập cạnh nối các đỉnh. Đồ thị có hướng biểu diễn quan hệ một chiều; đồ thị vô hướng biểu diễn quan hệ hai chiều. Đồ thị có trọng số gắn thêm giá trị cho cạnh.

Đồ thị xuất hiện trong nhiều bài toán:

- Mạng máy tính: thiết bị là đỉnh, liên kết là cạnh.
- Điều hướng: địa điểm là đỉnh, tuyến đường là cạnh.
- Lập lịch: tác vụ là đỉnh, quan hệ phụ thuộc là cạnh có hướng.
- Mạng xã hội: tài khoản là đỉnh, quan hệ kết nối là cạnh.

Các thuật toán duyệt đồ thị, tìm đường đi ngắn nhất, tìm thành phần liên thông và sắp xếp tô-pô đều xử lý cấu trúc rời rạc.

### 2.5. Số học và truy hồi

Số học mô-đun làm việc với phần dư khi chia cho một số nguyên. Ký hiệu:

\[
a \equiv b \pmod m
\]

nghĩa là \(a\) và \(b\) có cùng số dư khi chia cho \(m\), hay \(m\) chia hết cho \(a-b\). Phép toán này xuất hiện trong băm, số học vòng, đồng hồ và nhiều thuật toán mật mã.

Quan hệ truy hồi định nghĩa một dãy thông qua các phần tử trước đó. Ví dụ dãy Fibonacci:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}\quad (n\geq 2).
\]

Truy hồi giúp mô tả thuật toán đệ quy và phân tích số phép tính. Kết hợp với quy nạp, ta có thể chứng minh công thức hoặc tính chất của dãy.

## 3. Những công cụ cốt lõi của toán liên tục

Toán liên tục cung cấp công cụ để mô tả đại lượng biến thiên, không gian nhiều chiều và quá trình tích lũy.

### 3.1. Hàm số, giới hạn và đạo hàm

Hàm số biểu diễn quan hệ giữa đầu vào và đầu ra. Giới hạn mô tả hành vi của hàm khi đầu vào tiến gần một giá trị. Đạo hàm mô tả tốc độ thay đổi tức thời:

\[
f'(x)=\lim_{h\to 0}\frac{f(x+h)-f(x)}{h},
\]

nếu giới hạn tồn tại.

Trong khoa học máy tính, đạo hàm được dùng để:

- Tính gradient trong quá trình huấn luyện mô hình học máy.
- Phân tích vận tốc và gia tốc trong mô phỏng chuyển động.
- Tìm điểm cực trị của hàm mục tiêu trong tối ưu hóa liên tục.
- Đánh giá độ nhạy của đầu ra khi tham số thay đổi.

Ví dụ, nếu hàm mất mát phụ thuộc vào tham số \(\theta\), gradient cho biết hướng tăng nhanh nhất của hàm. Một bước cập nhật theo hướng giảm có dạng:

\[
\theta_{t+1}=\theta_t-\eta\nabla L(\theta_t),
\]

trong đó \(\eta\) là tốc độ học. Đây là phép cập nhật trên không gian tham số liên tục; cách biểu diễn và lưu trữ tham số trong máy tính vẫn có độ chính xác hữu hạn.

### 3.2. Tích phân và tích lũy

Tích phân xác định mô tả tổng tích lũy của một đại lượng trên một khoảng. Với hàm \(f\) phù hợp:

\[
\int_a^b f(x)\,dx
\]

có thể được hiểu trực quan là diện tích có dấu dưới đồ thị của hàm trên đoạn \([a,b]\). Tích phân xuất hiện trong tính năng lượng, xác suất của biến liên tục, xử lý tín hiệu và mô phỏng vật lý.

Máy tính thường xấp xỉ tích phân bằng tổng hữu hạn. Chia đoạn thành các khoảng nhỏ có độ rộng \(\Delta x\), một dạng tổng Riemann là:

\[
\int_a^b f(x)\,dx \approx \sum_{i=1}^{n} f(x_i^*)\Delta x.
\]

Đây là ví dụ trực tiếp cho thấy phép tính liên tục có thể được thực hiện bằng một quy trình rời rạc.

### 3.3. Đại số tuyến tính

Vector biểu diễn một điểm hoặc một tập đặc trưng trong không gian nhiều chiều. Ma trận biểu diễn phép biến đổi tuyến tính hoặc dữ liệu dạng bảng. Các phép nhân ma trận, tích vô hướng, chuẩn và phân rã ma trận là nền tảng của:

- Đồ họa máy tính và biến đổi tọa độ.
- Học máy và mạng nơ-ron.
- Tìm kiếm, xếp hạng và giảm chiều dữ liệu.
- Mô phỏng và giải hệ phương trình.

Vector thường có các thành phần là số thực, nhưng số chiều của vector là một số nguyên. Một mô hình vì vậy có thể liên kết miền liên tục của giá trị với cấu trúc rời rạc của số chiều hoặc số đối tượng.

### 3.4. Phương trình vi phân và mô hình hóa biến thiên

Phương trình vi phân mô tả mối liên hệ giữa một hàm và các đạo hàm của nó. Chúng được dùng khi trạng thái của hệ thay đổi theo thời gian, chẳng hạn chuyển động, truyền nhiệt hoặc động lực học của một quá trình.

Nhiều phương trình vi phân không có nghiệm giải tích thuận tiện. Khi đó, thuật toán số chia thời gian thành các bước và tính nghiệm gần đúng tại từng bước. Cách làm này chuyển một mô hình liên tục thành chuỗi phép tính rời rạc, đồng thời tạo ra sai số xấp xỉ cần được kiểm soát.

## 4. Hai hướng kết hợp trong khoa học máy tính

### 4.1. Cấu trúc rời rạc có đại lượng liên tục

Một đồ thị có thể có tập đỉnh và cạnh rời rạc, nhưng trọng số cạnh là số thực. Xét mạng đường đi sau:

```python
graph = {
    "A": [("B", 1.5), ("C", 2.0)],
    "B": [("D", 2.1)],
    "C": [("D", 1.0)],
    "D": [],
}

route_a_b_d = 1.5 + 2.1
route_a_c_d = 2.0 + 1.0

print(route_a_b_d)  # 3.6
print(route_a_c_d)  # 3.0
```

Các địa điểm \(A,B,C,D\) và các cạnh là những phần tử rời rạc. Trọng số có thể biểu diễn khoảng cách, thời gian hoặc chi phí được mô hình hóa bằng số thực. Một thuật toán tìm đường đi xử lý cấu trúc đồ thị, đồng thời cộng và so sánh các trọng số.

Ví dụ này cho thấy việc một thuật toán làm việc với số thực không khiến toàn bộ bài toán trở thành bài toán liên tục. Cấu trúc quyết định đường đi vẫn là rời rạc.

### 4.2. Chuyển một tín hiệu liên tục thành dữ liệu rời rạc

Âm thanh trong môi trường có thể được mô hình hóa bằng hàm biên độ theo thời gian \(x(t)\). Máy tính không lưu mọi giá trị tại mọi thời điểm. Hệ thống lấy mẫu tại các thời điểm cách nhau một khoảng \(\Delta t\):

\[
s[k]=x(k\Delta t),\quad k\in\mathbb{Z}.
\]

Chỉ số \(k\) là rời rạc. Giá trị mẫu \(s[k]\) có thể được xem là số thực trước khi lượng tử hóa. Khi lượng tử hóa, mỗi mẫu được ánh xạ vào một mức biểu diễn hữu hạn:

\[
q[k]=Q(s[k]).
\]

Quá trình này tạo ra một dãy hữu hạn hoặc vô hạn đếm được các giá trị số để lưu trữ và xử lý. Độ thưa của mẫu và số mức lượng tử ảnh hưởng đến độ trung thực của tín hiệu được tái tạo. Tăng độ phân giải thường làm giảm một số loại sai số nhưng cũng làm tăng yêu cầu lưu trữ hoặc tính toán.

Các bộ lọc số, biến đổi Fourier rời rạc và thuật toán nén xử lý dãy mẫu. Tuy nhiên, thiết kế hệ thống vẫn dựa trên mô hình tín hiệu, tần số và các khái niệm toán liên tục. Một quy trình xử lý tín hiệu vì vậy kết hợp hai hướng toán học.

### 4.3. Dùng xấp xỉ rời rạc để giải bài toán liên tục

Khi cần tính đạo hàm hoặc tích phân trên máy tính, ta thường thay giới hạn bằng một bước nhỏ hữu hạn. Đạo hàm tại \(x\) có thể được xấp xỉ bằng sai phân tiến:

\[
f'(x)\approx\frac{f(x+h)-f(x)}{h},\quad h\ne 0.
\]

Với \(h\) đủ nhỏ, biểu thức có thể gần đạo hàm thật trong điều kiện thích hợp. Tuy nhiên, giảm \(h\) mãi không đảm bảo kết quả luôn tốt hơn: sai số làm tròn có thể tăng ảnh hưởng khi hai giá trị gần nhau bị trừ cho nhau. Thuật toán số phải cân bằng sai số xấp xỉ và sai số tính toán.

Các phương pháp phần tử hữu hạn, sai phân hữu hạn và phần tử biên cũng xây dựng một biểu diễn hữu hạn từ miền liên tục để giải gần đúng những bài toán lớn hơn.

### 4.4. Dùng mô hình liên tục để phân tích bài toán rời rạc

Nhiều thuật toán nhận đầu vào là kích thước nguyên \(n\), nhưng ta có thể dùng hàm liên tục để hiểu tốc độ tăng trưởng. Chẳng hạn, các hàm \(\log n\), \(n\log n\), \(n^2\) và \(2^n\) giúp so sánh xu hướng tăng của số phép toán khi \(n\) lớn.

Độ phức tạp vẫn được xét trên các kích thước đầu vào hợp lệ, thường là số nguyên không âm. Hàm liên tục đóng vai trò công cụ phân tích và xấp xỉ. Nó giúp so sánh tốc độ tăng, nhưng không thay đổi bản chất rời rạc của kích thước đầu vào.

Một ví dụ khác là dùng tích phân để ước lượng tổng:

\[
\sum_{k=1}^{n} k \approx \int_0^n x\,dx = \frac{n^2}{2}.
\]

Trong trường hợp này, tổng là đối tượng rời rạc còn tích phân cung cấp một cách nhìn liên tục để ước lượng bậc tăng trưởng. Khi cần chứng minh chính xác, ta vẫn dùng đẳng thức tổng hoặc lập luận phù hợp với miền số nguyên.

### 4.5. Xác suất có cả mô hình rời rạc và liên tục

Biến ngẫu nhiên rời rạc nhận các giá trị có thể liệt kê, chẳng hạn số yêu cầu đến trong một khoảng thời gian. Biến ngẫu nhiên liên tục nhận giá trị trong một miền liên tục, chẳng hạn thời gian chờ được mô hình hóa bằng số thực.

Phân phối nhị thức là ví dụ về phân phối rời rạc; phân phối chuẩn là ví dụ về phân phối liên tục. Trong mô phỏng, kiểm thử ngẫu nhiên và phân tích hiệu năng, việc chọn đúng loại mô hình ảnh hưởng đến cách tính xác suất và diễn giải kết quả.

## 5. Chọn góc nhìn phù hợp khi mô hình hóa

Khi bắt đầu một bài toán, hãy xác định rõ đối tượng cần mô tả trước khi chọn công cụ toán học.

1. **Liệt kê các đối tượng:** chúng là phần tử, trạng thái, lựa chọn hoặc sự kiện có thể phân biệt không? Nếu có, mô hình rời rạc thường là điểm bắt đầu phù hợp.
2. **Xác định đại lượng biến thiên:** giá trị có thể thay đổi trong một khoảng hoặc không gian liên tục không? Nếu có, mô hình liên tục có thể mô tả sự thay đổi tốt hơn.
3. **Tách cấu trúc khỏi giá trị:** một mạng có cấu trúc rời rạc nhưng trọng số thực; một tập điểm có thể hữu hạn dù tọa độ của mỗi điểm là số thực.
4. **Xác định mức chính xác cần thiết:** hệ thống cần kết quả chính xác, kết quả gần đúng hay một quyết định thỏa điều kiện? Điều này quyết định có thể dùng xấp xỉ số hay không.
5. **Nêu giả định và giới hạn:** ghi rõ miền giá trị, đơn vị, độ phân giải, điều kiện đầu vào và sai số chấp nhận được.

Ví dụ, trong hệ thống đặt lịch, danh sách cuộc hẹn và quan hệ xung đột giữa chúng là rời rạc. Thời lượng và thời điểm có thể được mô hình hóa bằng đại lượng liên tục. Nếu hệ thống chỉ cho phép đặt theo các khung 15 phút, thời điểm được lượng tử hóa thành các mốc rời rạc. Mô hình cuối cùng phụ thuộc vào quy tắc nghiệp vụ thực tế.

## 6. Những nhầm lẫn thường gặp

- **Cho rằng rời rạc luôn hữu hạn:** tập số nguyên là rời rạc nhưng vô hạn.
- **Cho rằng dữ liệu số thực làm bài toán thành liên tục:** một đồ thị hữu hạn vẫn là cấu trúc rời rạc dù trọng số cạnh là số thực.
- **Cho rằng dữ liệu lưu trong máy tính phản ánh chính xác thế giới:** máy tính có bộ nhớ hữu hạn và thường dùng biểu diễn dấu phẩy động gần đúng cho số thực.
- **Cho rằng mô hình liên tục luôn chính xác hơn:** mô hình chỉ hữu ích khi giả định của nó phù hợp với vấn đề. Một mô hình rời rạc có thể phản ánh đúng quy tắc của hệ thống hơn.
- **Dùng phép tính liên tục mà quên điều kiện rời rạc:** nghiệm tối ưu trên miền số thực có thể không phải nghiệm hợp lệ khi biến quyết định chỉ nhận giá trị nguyên.
- **Bỏ qua sai số khi rời rạc hóa:** lấy mẫu, lượng tử hóa và xấp xỉ số đều có thể làm mất thông tin hoặc tạo sai số.

Một điểm cần đặc biệt chú ý trong lập trình là số thực dấu phẩy động có độ chính xác hữu hạn. Các phép so sánh bằng tuyệt đối có thể không phù hợp khi kết quả được tạo ra từ nhiều phép tính gần đúng. Tùy bài toán, nên so sánh với dung sai, phân tích sai số hoặc dùng biểu diễn số chính xác hơn khi miền giá trị cho phép.

## 7. Tự kiểm tra

1. Tập số nguyên dương có vô hạn phần tử. Vì sao nó vẫn được xem là rời rạc?
2. Một đồ thị có các cạnh mang trọng số là số thực. Hãy chỉ ra phần nào của mô hình là rời rạc và phần nào có thể liên tục.
3. Vì sao lấy mẫu âm thanh biến một tín hiệu theo thời gian thành dãy dữ liệu mà máy tính có thể xử lý?
4. Khi dùng tích phân để ước lượng tổng số phép toán, phần nào là rời rạc và phần nào là liên tục?
5. Nếu một bài toán yêu cầu số lượng máy chủ phải là số nguyên, vì sao nghiệm tối ưu cho phép số máy chủ là số thực có thể không sử dụng được?

**Gợi ý trả lời:** Tập số nguyên có các phần tử tách biệt dù không có phần tử cuối cùng; đồ thị có đỉnh và cạnh rời rạc còn trọng số có thể là số thực; lấy mẫu chỉ ghi nhận tín hiệu tại các chỉ số thời gian rời rạc; tổng là phép cộng trên chỉ số nguyên còn tích phân là công cụ xấp xỉ liên tục; số máy chủ là biến quyết định nguyên nên cần kiểm tra lại tính khả thi trên miền nguyên.

## 8. Kết nối với việc học các chủ đề tiếp theo

Toán rời rạc tạo nền tảng để học logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp, đồ thị và phân tích thuật toán. Các chủ đề này giúp diễn đạt điều kiện, cấu trúc dữ liệu và tính đúng đắn của chương trình bằng lập luận rõ ràng.

Toán liên tục mở rộng khả năng mô hình hóa đại lượng, không gian nhiều chiều, sự biến thiên và tối ưu hóa. Khi kết hợp hai hướng, người học có thể mô tả đầy đủ hơn các hệ thống thực tế: cấu trúc và quyết định được biểu diễn rời rạc, còn giá trị, chi phí hoặc quá trình biến thiên có thể được mô hình hóa liên tục. Kỹ năng quan trọng là nhận diện đúng loại đối tượng, nêu giả định và hiểu cách chuyển đổi giữa mô hình toán học với phép tính hữu hạn trên máy tính.
