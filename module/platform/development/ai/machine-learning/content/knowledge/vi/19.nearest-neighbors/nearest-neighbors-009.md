# Xử lý hòa phiếu, láng giềng trùng và dữ liệu không đồng nhất

K-Nearest Neighbors (KNN) dự đoán nhãn hoặc giá trị của một mẫu mới bằng cách tìm những mẫu gần nó nhất trong tập huấn luyện. Cách làm này đơn giản, nhưng kết quả có thể mơ hồ khi các láng giềng bỏ phiếu ngang nhau, nhiều mẫu nằm cùng một khoảng cách, một bản ghi xuất hiện nhiều lần hoặc các đặc trưng có kiểu và thang đo khác nhau.

Bài học này giải quyết ba nhóm tình huống: **hòa phiếu và hòa khoảng cách**, **láng giềng trùng hoặc có nhãn xung đột**, và **dữ liệu không đồng nhất** gồm số, phân loại, thứ bậc, nhị phân và giá trị thiếu. Trong mô-đun **AI_MACHINE_LEARNING**, đây là phần thiết kế khoảng cách và xử lý trường hợp biên khi xây dựng, đánh giá mô hình học máy cổ điển.

Ta dùng ví dụ phân loại đơn hàng thành nhóm giao đúng giờ hoặc giao trễ. Dữ liệu số trong bài là dữ liệu giả định dành cho học tập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hòa phiếu giữa các lớp với hòa khoảng cách tại láng giềng thứ \(k\).
2. Giải thích vì sao chọn \(k\) lẻ không loại bỏ mọi trường hợp hòa.
3. Thiết kế quy tắc phá hòa có thể tái lập và có phương án từ chối dự đoán.
4. Phân biệt bản ghi trùng hợp lệ với bản ghi bị nhân đôi do lỗi dữ liệu.
5. Xử lý các điểm có vector đặc trưng giống nhau nhưng nhãn khác nhau.
6. Chọn metric và chuẩn hóa phù hợp cho dữ liệu có nhiều kiểu đặc trưng.
7. Áp dụng khoảng cách Gower hoặc pipeline biến đổi dữ liệu pha trộn.
8. Đánh giá KNN mà không để bản ghi liên quan hoặc bước tiền xử lý gây rò rỉ dữ liệu.

## 1. Ôn lại quy tắc dự đoán của KNN

### 1.1. Tìm k láng giềng gần nhất

Cho tập huấn luyện gồm \(n\) mẫu:

\[
\mathcal{D}=\{(x_i,y_i)\}_{i=1}^{n}.
\]

Với mẫu cần dự đoán \(x\), KNN tính khoảng cách \(d(x,x_i)\) tới từng mẫu train, sau đó chọn tập chỉ số \(N_k(x)\) gồm \(k\) láng giềng gần nhất.

Với phân loại, quy tắc bỏ phiếu đều (*uniform voting*) là:

\[
\hat y(x)=\arg\max_{c\in\mathcal{C}}
\sum_{i\in N_k(x)}\mathbf{1}(y_i=c).
\]

Nhãn có số phiếu nhiều nhất được chọn. Với hồi quy, KNN thường lấy trung bình hoặc trung bình có trọng số của các giá trị mục tiêu trong lân cận.

### 1.2. Bỏ phiếu có trọng số theo khoảng cách

Các láng giềng gần hơn có thể được cho trọng số lớn hơn:

\[
w_i=\frac{1}{(d(x,x_i)+\epsilon)^q},
\qquad q>0,
\]

và điểm của lớp \(c\):

\[
S(c\mid x)=
\sum_{i\in N_k(x)}w_i\mathbf{1}(y_i=c).
\]

\(\epsilon\) là hằng số nhỏ để tránh chia cho 0; \(q\) điều khiển mức nhấn mạnh khoảng cách. Khi \(q=1\), trọng số tỷ lệ nghịch với khoảng cách.

Nếu có một hoặc nhiều láng giềng ở khoảng cách 0, không nên để trọng số trở thành vô hạn. Một chính sách hợp lý là chỉ bỏ phiếu giữa các láng giềng có khoảng cách 0 và cho họ trọng số bằng nhau. Nếu các mẫu trùng đặc trưng này có nhãn mâu thuẫn, cần xử lý xung đột nhãn thay vì để một phép chia cho số rất nhỏ quyết định kết quả.

Với **KNN hồi quy**, không có hòa phiếu theo lớp. Tuy vậy, các mẫu có cùng đặc trưng nhưng mục tiêu số khác nhau vẫn tạo ra dự đoán mơ hồ: trung bình sẽ gộp các kết quả, còn trung vị ít nhạy hơn với một giá trị cực đoan. Cần quyết định cách tổng hợp theo ý nghĩa của mục tiêu và đánh giá sai số trên validation.

## 2. Hai kiểu hòa khác nhau

### 2.1. Hòa phiếu giữa các lớp

Hòa phiếu xảy ra khi hai hoặc nhiều lớp có cùng điểm bỏ phiếu lớn nhất. Ví dụ \(k=4\):

| Láng giềng | Khoảng cách | Nhãn |
| ---: | ---: | --- |
| 1 | 0,20 | Đúng giờ |
| 2 | 0,25 | Giao trễ |
| 3 | 0,30 | Đúng giờ |
| 4 | 0,35 | Giao trễ |

Mỗi lớp có hai phiếu. Quy tắc đa số không chọn được một lớp duy nhất.

Chọn \(k\) lẻ có thể tránh hòa 2–2 trong bài toán **hai lớp**, nếu đúng \(k\) láng giềng được lấy và mỗi láng giềng chỉ bỏ một phiếu. Tuy nhiên:

- Với ba lớp, \(k=3\) vẫn có thể cho mỗi lớp một phiếu.
- Nếu nhiều điểm có cùng khoảng cách tại ranh giới \(k\), số láng giềng thực tế có thể lớn hơn \(k\) khi giữ tất cả điểm đồng khoảng cách.
- Bỏ phiếu có trọng số có thể hòa dù \(k\) lẻ.
- Nhãn bị thiếu, trọng số bằng nhau hoặc bản ghi trùng cũng có thể tạo hòa.

Vì vậy, \(k\) lẻ chỉ là mẹo giảm một dạng hòa trong trường hợp nhị phân đơn giản, không phải cách giải quyết tổng quát.

### 2.2. Hòa khoảng cách tại ranh giới k

Đây là tình huống khác: nhiều mẫu có cùng khoảng cách với mẫu truy vấn tại vị trí thứ \(k\). Ví dụ khoảng cách đã sắp xếp là:

\[
0{,}10,\;0{,}20,\;0{,}30,\;0{,}30,\;0{,}30,\;0{,}50.
\]

Nếu \(k=3\), có ba mẫu cùng khoảng cách 0,30 nhưng chỉ cần chọn một hoặc một phần trong số chúng để đủ ba láng giềng. Nếu thư viện lấy mẫu theo thứ tự lưu trữ, kết quả có thể phụ thuộc thứ tự bản ghi.

Hai chính sách thường dùng:

1. **Chọn đúng k mẫu:** sắp xếp ổn định và dùng quy tắc phụ cố định, chẳng hạn ID mẫu. Số láng giềng luôn đúng bằng \(k\), nhưng các mẫu đồng khoảng cách có thể bị phân biệt bởi quy tắc phụ.
2. **Giữ tất cả mẫu ở ngưỡng khoảng cách:** lấy mọi mẫu có khoảng cách nhỏ hơn hoặc bằng khoảng cách thứ \(k\), kể cả khi tổng số láng giềng lớn hơn \(k\). Cách này không tùy tiện bỏ một mẫu đồng khoảng cách, nhưng số láng giềng có thể thay đổi theo truy vấn.

Không có chính sách nào đúng cho mọi bài toán. Cần chọn theo mục tiêu, ghi rõ trong cấu hình và dùng cùng quy tắc khi đánh giá lẫn triển khai.

### 2.3. Phá hòa phiếu như thế nào?

Một thứ tự ưu tiên có thể giải thích được:

1. So sánh tổng trọng số phiếu; lớp có điểm cao nhất thắng.
2. Nếu vẫn hòa, chọn lớp có khoảng cách trung bình tới các láng giềng thuộc lớp đó nhỏ hơn.
3. Nếu vẫn hòa, dùng prior của lớp được tính từ **tập train** (ví dụ lớp phổ biến hơn trong train).
4. Nếu vẫn hòa, trả về trạng thái **chưa quyết định** (*abstain*) để hệ thống chuyển sang bước xử lý khác.

Một hệ thống khác có thể ưu tiên chi phí sai lầm, độ tin cậy hoặc quy tắc nghiệp vụ. Điều quan trọng là quy tắc phải được xác định trước khi xem kết quả test, có thể tái lập và được đánh giá như một phần của mô hình.

Không nên âm thầm chọn lớp đầu tiên trong danh sách khi hòa. Thứ tự mã hóa nhãn có thể không mang ý nghĩa nghiệp vụ và thay đổi thứ tự có thể làm dự đoán đổi theo.

Một số estimator có quy tắc xử lý hòa nội bộ gắn với thứ tự lớp hoặc chi tiết triển khai. Nếu kết quả cần tuân theo chính sách nghiệp vụ, hãy kiểm tra hành vi của phiên bản thư viện đang dùng hoặc triển khai bước bỏ phiếu rõ ràng như ví dụ ở mục 8.

## 3. Ví dụ phá hòa bằng khoảng cách và prior

### 3.1. Tính điểm bỏ phiếu

Xét bốn láng giềng ở mục 2.1. Với bỏ phiếu đều, mỗi lớp có hai phiếu. Nếu dùng trọng số \(w_i=1/d_i\):

\[
S(\text{Đúng giờ})=\frac{1}{0{,}20}+\frac{1}{0{,}30}
=8{,}333\ldots
\]

\[
S(\text{Giao trễ})=\frac{1}{0{,}25}+\frac{1}{0{,}35}
=6{,}857\ldots
\]

Với trọng số nghịch đảo khoảng cách, lớp Đúng giờ thắng. Đây không còn là hòa, nhưng kết quả phụ thuộc vào lựa chọn trọng số. Nếu khoảng cách giữa các mẫu gần như bằng nhau, trọng số khoảng cách có thể không thay đổi nhiều so với bỏ phiếu đều.

### 3.2. Khi điểm có trọng số vẫn hòa

Giả sử có hai lớp A và B, mỗi lớp có một láng giềng ở khoảng cách 0,2 và một láng giềng ở khoảng cách 0,4. Với mọi trọng số chỉ phụ thuộc khoảng cách, hai lớp có tổng điểm bằng nhau. Có thể so sánh prior trên train nếu nghiệp vụ cho phép ưu tiên lớp phổ biến; nếu không, trả về abstain là lựa chọn trung thực hơn.

### 3.3. Vì sao cần lưu cả lý do phá hòa?

Kết quả dự đoán nên đi kèm thông tin kiểm tra được:

- Số láng giềng thực tế được dùng.
- Khoảng cách của láng giềng xa nhất được lấy.
- Điểm bỏ phiếu của từng lớp.
- Có hòa phiếu hay hòa khoảng cách không.
- Quy tắc nào đã quyết định nhãn cuối.
- Có mẫu nào cách truy vấn đúng 0 hay không.

Thông tin này hữu ích khi phân tích lỗi, điều tra dữ liệu trùng và giải thích các quyết định khó.

## 4. Láng giềng trùng và nhãn mâu thuẫn

### 4.1. Phân biệt ba tình huống

| Tình huống | Ví dụ | Cách hiểu ban đầu |
| --- | --- | --- |
| Bản ghi bị nhân đôi | Cùng mã đơn bị nạp hai lần do lỗi đồng bộ | Có thể là lỗi dữ liệu; cần kiểm tra khóa nguồn |
| Nhiều quan sát hợp lệ có cùng đặc trưng | Nhiều đơn khác nhau có cùng khoảng cách và giá trị giỏ hàng | Có thể phản ánh tần suất thực trong quần thể |
| Cùng đặc trưng nhưng nhãn khác nhau | Hai đơn có cùng vector đặc trưng nhưng một đơn trễ, một đơn đúng giờ | Đặc trưng hiện tại không phân biệt được kết quả hoặc nhãn có nhiễu |

Không nên xóa mọi hàng trùng bằng `drop_duplicates` mà chưa hiểu ý nghĩa nghiệp vụ. Hai đơn hàng khác ID có cùng các đặc trưng được ghi nhận có thể là hai quan sát thực, và tần suất đó có thể phản ánh mật độ của dữ liệu.

Ngược lại, cùng một đơn hàng bị lặp do nạp dữ liệu hai lần sẽ làm quan sát đó có thêm phiếu trong KNN, khiến vùng lân cận bị đếm quá mức. Cần dùng ID sự kiện hoặc khóa nghiệp vụ để phân biệt.

### 4.2. Bản ghi trùng cùng nhãn

Nếu các hàng bị nhân đôi do lỗi kỹ thuật:

1. Xác định khóa duy nhất của thực thể/sự kiện.
2. Kiểm tra thời điểm cập nhật và nguồn phát sinh bản ghi.
3. Chọn bản ghi chuẩn theo quy tắc nguồn dữ liệu.
4. Ghi nhận số lượng bản ghi bị loại và lý do.

Nếu các hàng giống đặc trưng nhưng là quan sát độc lập hợp lệ, có thể giữ lại. Khi đó chúng thể hiện tần suất của mẫu trong tập huấn luyện. Cần cân nhắc xem mật độ đó có phản ánh đúng phân phối triển khai hay chỉ do cách thu thập dữ liệu.

### 4.3. Bản ghi trùng nhưng nhãn khác nhau

Giả sử hai đơn có cùng vector đặc trưng:

\[
x_a=x_b=(8,\;350,\;\text{standard},\;\text{north}),
\]

nhưng \(y_a=0\) (đúng giờ) và \(y_b=1\) (giao trễ).

Khoảng cách từ truy vấn tới hai mẫu đều bằng 0. Một metric khác không thể tự phân biệt chúng vì các đặc trưng được cung cấp giống hệt nhau.

Các hướng xử lý:

- **Kiểm tra nhãn:** xem lại định nghĩa “giao trễ”, cửa sổ thời gian, nguồn nhãn và lỗi gán nhãn.
- **Bổ sung đặc trưng có sẵn tại thời điểm dự đoán:** ví dụ giờ nhận đơn, ngày trong tuần, tải hệ thống hoặc khu vực chi tiết hơn, nếu hợp lệ và không gây target leakage.
- **Tổng hợp ở cấp thực thể:** nếu nhiều người gán nhãn cho cùng một đối tượng, có thể dùng quy tắc đồng thuận đã xác định hoặc giữ phân phối nhãn.
- **Giữ xác suất/nhãn mềm:** nếu cùng vector thật sự có nhiều kết quả ngẫu nhiên, mô hình có thể dự đoán xác suất thay vì ép thành một nhãn chắc chắn.
- **Abstain:** nếu xung đột có ý nghĩa lớn và hệ thống không đủ thông tin, chuyển sang quy trình kiểm tra thủ công hoặc mô hình khác.

Không nên tự chọn nhãn theo thứ tự alphabet hoặc thứ tự xuất hiện trong file.

### 4.4. Ảnh hưởng tới bỏ phiếu có trọng số

Với khoảng cách bằng 0, công thức nghịch đảo khoảng cách có thể chia cho 0. Một quy tắc thực tế:

- Nếu có ít nhất một láng giềng cách 0, chỉ dùng nhóm láng giềng cách 0 để bỏ phiếu.
- Cho các mẫu cách 0 trọng số bằng nhau.
- Nếu nhóm cách 0 có nhãn xung đột và điểm phiếu hòa, dùng chính sách hòa đã công bố hoặc abstain.
- Không để các mẫu cách xa hơn lấn át một khớp chính xác chỉ vì cách xử lý epsilon tùy tiện.

Nếu dữ liệu có số đo liên tục và sai số làm tròn, hai mẫu rất gần nhau có thể bị xem là “trùng” theo tolerance. Tolerance phải theo đơn vị và độ chính xác đo; không dùng một ngưỡng chung cho mọi đặc trưng.

## 5. Dữ liệu không đồng nhất: vì sao khoảng cách thô dễ sai?

### 5.1. Khác thang đo

Giả sử một mẫu có quãng đường 12 km, giá trị đơn 450.000 đồng và 3 mặt hàng. Nếu dùng Euclidean trực tiếp trên số liệu thô, chênh lệch vài chục nghìn đồng có thể lấn át chênh lệch vài km hoặc vài mặt hàng. KNN dựa vào khoảng cách, nên thang đo có thể quyết định láng giềng nào được chọn.

Với đặc trưng số, thường cần chuẩn hóa:

\[
z_j=\frac{x_j-\mu_j}{\sigma_j}
\]

hoặc min-max scaling:

\[
x'_j=\frac{x_j-\min(x_j)}{\max(x_j)-\min(x_j)}.
\]

Tham số \(\mu,\sigma,\min,\max\) phải được học từ train rồi áp dụng nguyên trạng cho validation/test/inference. Nếu fit scaler trên toàn bộ dữ liệu trước khi chia, thông tin phân phối của test đã ảnh hưởng tới khoảng cách.

### 5.2. Khác kiểu dữ liệu

Không phải mọi cột đều là số liên tục:

| Kiểu | Ví dụ | Cách so sánh gợi ý |
| --- | --- | --- |
| Số liên tục | Quãng đường, thu nhập | Chuẩn hóa rồi dùng khoảng cách số |
| Phân loại danh nghĩa | Khu vực, loại dịch vụ | 0 nếu giống, 1 nếu khác; hoặc one-hot |
| Thứ bậc | Mức ưu tiên thấp/vừa/cao | Mã hóa theo thứ tự và chuẩn hóa khoảng hạng |
| Nhị phân đối xứng | Có/không dùng ví điện tử | Hamming hoặc mismatch |
| Nhị phân bất đối xứng | Có/không có một triệu chứng hiếm | Có thể bỏ qua cặp cùng bằng 0 khi so độ hiện diện |
| Thời gian chu kỳ | Giờ trong ngày, hướng góc | Khoảng cách vòng tròn, không dùng trừ số thô |

Mã hóa danh nghĩa thành 0, 1, 2 rồi dùng Euclidean tạo ra thứ tự giả. Ví dụ khu vực “north=0”, “south=1”, “central=2” khiến khoảng cách north–south nhỏ hơn north–central dù các nhãn chỉ là tên.

### 5.3. One-hot encoding cho biến danh nghĩa

One-hot tạo một cột cho mỗi danh mục:

| Khu vực | north | south | central |
| --- | ---: | ---: | ---: |
| north | 1 | 0 | 0 |
| south | 0 | 1 | 0 |
| central | 0 | 0 | 1 |

Khoảng cách Euclidean giữa hai vector thuộc hai danh mục khác nhau là \(\sqrt{2}\), bất kể tên danh mục. Đây thường là cách biểu diễn hợp lý hơn mã số tùy tiện, nhưng vẫn cần xem mức đóng góp của khối categorical so với khối numeric.

Nếu một biến có hàng trăm danh mục, one-hot có thể tạo nhiều chiều thưa. Có thể cân nhắc gom nhóm danh mục hiếm theo quy tắc học từ train, hashing hoặc metric phù hợp với dữ liệu; cần kiểm tra tác động tới khoảng cách và khả năng giải thích.

## 6. Khoảng cách cho dữ liệu pha trộn

### 6.1. Khoảng cách Gower

Gower là một cách xây dựng độ bất tương đồng cho dữ liệu có kiểu hỗn hợp. Với hai mẫu \(i,j\):

\[
D(i,j)=
\frac{\sum_{r=1}^{p}w_r\delta_{ijr}d_{ijr}}
{\sum_{r=1}^{p}w_r\delta_{ijr}},
\]

trong đó \(w_r\) là trọng số của đặc trưng \(r\), \(\delta_{ijr}=1\) nếu cả hai mẫu có giá trị hợp lệ ở đặc trưng đó (ngược lại bằng 0), và \(d_{ijr}\in[0,1]\) là độ bất tương đồng theo loại đặc trưng.

Các thành phần thường dùng:

- **Số liên tục:** \(d_{ijr}=|x_{ir}-x_{jr}|/R_r\), với \(R_r\) là miền giá trị của đặc trưng.
- **Danh nghĩa:** \(d_{ijr}=0\) nếu giống, 1 nếu khác.
- **Thứ bậc:** ánh xạ thứ hạng về miền [0,1], rồi tính chênh lệch chuẩn hóa.
- **Nhị phân:** dùng mismatch; với biến bất đối xứng có thể bỏ qua cặp cả hai cùng 0.
- **Thiếu dữ liệu:** bỏ thành phần đó khỏi cả tử số và mẫu số cho cặp đang xét.

Gower không tự quyết định trọng số nghiệp vụ. Nếu một đặc trưng quan trọng hơn, cần có lý do và chọn trọng số bằng hiểu biết miền hoặc validation.

### 6.2. Ví dụ tính tay

Xét hai đơn hàng:

| Đặc trưng | Đơn A | Đơn B | Độ bất tương đồng |
| --- | ---: | ---: | ---: |
| Quãng đường (km), miền train 0–20 | 5 | 15 | \(|5-15|/20=0,5\) |
| Khu vực | north | south | 1 |
| Dịch vụ | standard | standard | 0 |

Với trọng số bằng nhau:

\[
D(A,B)=\frac{0{,}5+1+0}{3}=0{,}5.
\]

Khoảng cách này không có đơn vị và nằm trong [0,1] trong ví dụ. Nếu một cột bị thiếu ở một trong hai đơn, cột đó không đóng góp vào tử số hoặc mẫu số theo quy tắc Gower đã chọn.

### 6.3. Cẩn trọng với miền giá trị

Với dữ liệu train/test, miền \(R_r\) để chuẩn hóa đặc trưng số nên được xác định từ train, sau đó cố định cho dữ liệu mới. Nếu giá trị test nằm ngoài miền train, tỷ lệ chênh lệch có thể vượt 1; có thể giữ giá trị đó để phản ánh mức vượt miền hoặc cắt về 1 theo định nghĩa đã chọn. Dù chọn cách nào, phải ghi rõ và theo dõi giá trị ngoài miền.

Nếu miền train bằng 0 (mọi mẫu train có cùng giá trị), đặc trưng không cung cấp khả năng phân biệt trong train. Có thể bỏ qua đặc trưng đó hoặc định nghĩa khoảng cách bằng 0 khi hai giá trị bằng nhau; khi gặp giá trị mới khác, nên đánh dấu drift thay vì chia cho 0.

### 6.4. Mã Python minh họa cho khoảng cách Gower

Đoạn code dưới đây hỗ trợ cột số và cột danh nghĩa, bỏ qua cặp giá trị thiếu. Các miền số được truyền vào hàm để bảo đảm chúng có thể được tính từ train và tái sử dụng:

~~~python
import numpy as np
import pandas as pd

def gower_distance_one(
    row_a,
    row_b,
    numeric_columns,
    categorical_columns,
    numeric_ranges,
    feature_weights=None,
):
    weights = feature_weights or {}
    weighted_distance = 0.0
    total_weight = 0.0

    for column in numeric_columns:
        a, b = row_a[column], row_b[column]
        if pd.isna(a) or pd.isna(b):
            continue

        span = numeric_ranges[column]
        weight = float(weights.get(column, 1.0))
        if weight <= 0 or not np.isfinite(span) or span <= 0:
            continue

        difference = abs(float(a) - float(b)) / span
        component = min(difference, 1.0)
        weighted_distance += weight * component
        total_weight += weight

    for column in categorical_columns:
        a, b = row_a[column], row_b[column]
        if pd.isna(a) or pd.isna(b):
            continue

        weight = float(weights.get(column, 1.0))
        if weight <= 0:
            continue

        component = 0.0 if a == b else 1.0
        weighted_distance += weight * component
        total_weight += weight

    if total_weight == 0:
        return np.nan
    return weighted_distance / total_weight
~~~

Ví dụ dùng:

~~~python
numeric_columns = ["distance_km"]
categorical_columns = ["region", "service_type"]

# Chỉ tính range trên tập train.
numeric_ranges = {
    column: float(train_df[column].max() - train_df[column].min())
    for column in numeric_columns
}

distance = gower_distance_one(
    row_a=test_df.iloc[0],
    row_b=train_df.iloc[0],
    numeric_columns=numeric_columns,
    categorical_columns=categorical_columns,
    numeric_ranges=numeric_ranges,
)
print(distance)
~~~

Đây là ví dụ rút gọn, chưa xử lý biến thứ bậc, biến nhị phân bất đối xứng hoặc quy tắc trọng số nâng cao. Nếu mọi đặc trưng so sánh giữa hai hàng đều thiếu hoặc bị bỏ qua, hàm trả về `NaN`; không được coi `NaN` là khoảng cách 0. Cần bỏ cặp không đủ thông tin, impute theo chính sách hoặc đặt ngưỡng tối thiểu về số đặc trưng cùng quan sát.

## 7. Pipeline cho dữ liệu số và phân loại trong scikit-learn

### 7.1. Tách nhóm cột và biến đổi riêng

Với dữ liệu có cột số và danh nghĩa, có thể dùng `ColumnTransformer`:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = ["distance_km", "basket_value", "item_count"]
categorical_features = ["region", "service_type"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encode", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ],
    transformer_weights={
        "numeric": 1.0,
        "categorical": 0.7,
    },
)

knn_pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("knn", KNeighborsClassifier(
        n_neighbors=5,
        weights="distance",
        metric="minkowski",
        p=2,
    )),
])
~~~

Các điểm cần chú ý:

- Imputer và scaler chỉ học thống kê từ train vì chúng nằm trong pipeline.
- One-hot tránh tạo thứ tự giả cho nhãn danh nghĩa.
- `handle_unknown="ignore"` cho phép danh mục mới được mã hóa mà không làm pipeline lỗi; phần one-hot của danh mục mới thường là vector 0 cho cột đó. Đây là cơ chế chịu lỗi, không có nghĩa mô hình đã học ý nghĩa danh mục mới.
- `transformer_weights` điều chỉnh mức đóng góp của từng nhóm vào khoảng cách sau biến đổi. Trọng số 0,7 chỉ là minh họa, phải chọn bằng validation.

Khi dùng one-hot, hai danh mục khác nhau đóng góp khoảng cách \(\sqrt{2}\) trong khối đó. Nếu có nhiều cột phân loại hoặc số mức rất lớn, khối categorical có thể chi phối tổng khoảng cách; hãy kiểm tra đóng góp thực tế thay vì mặc định các nhóm cân bằng.

### 7.2. Fit và đánh giá

~~~python
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
)

feature_columns = numeric_features + categorical_features
X = df[feature_columns]
y = df["late"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

knn_pipeline.fit(X_train, y_train)
prediction = knn_pipeline.predict(X_test)

print(confusion_matrix(y_test, prediction))
print(classification_report(y_test, prediction, zero_division=0))
print("Balanced accuracy:",
      balanced_accuracy_score(y_test, prediction))
~~~

Ví dụ giả định `df` có đầy đủ các cột đã khai báo và nhãn `late`. Nếu nhiều dòng thuộc cùng đơn hàng/khách hàng/phiên vận hành, cần chia theo nhóm hoặc thời gian thay vì chia ngẫu nhiên từng dòng. Chọn \(k\), metric và trọng số bằng validation/cross-validation; chỉ dùng test cuối một lần để báo cáo.

### 7.3. Hạn chế của pipeline Euclidean với dữ liệu hỗn hợp

Pipeline one-hot + chuẩn hóa số là một baseline thực dụng, nhưng không giống hệt Gower:

- Đóng góp của categorical phụ thuộc số chiều one-hot và trọng số nhóm.
- Ordinal cần mã hóa đúng thứ tự và khoảng cách thứ bậc.
- Missing được impute trước khi đo khoảng cách, nên hai giá trị thiếu có thể trở thành cùng giá trị điền.
- Biến thời gian chu kỳ cần mã hóa vòng tròn; không dùng số giờ thô nếu 23:00 gần 00:00 trong nghiệp vụ.

Hãy dùng metric phản ánh ý nghĩa dữ liệu và so sánh bằng validation. Đừng chọn metric chỉ vì thư viện cung cấp sẵn.

## 8. Quy tắc xử lý hòa trong thực tế

### 8.1. Quy tắc có thể công bố

Một chính sách mẫu cho bài toán phân loại:

1. Tìm \(k\) láng giềng theo metric đã định nghĩa.
2. Nếu có đồng khoảng cách tại ranh giới \(k\), giữ tất cả điểm đồng khoảng cách với ngưỡng đã định nghĩa.
3. Nếu có láng giềng cách 0 và dùng distance weighting, chỉ các điểm cách 0 tham gia bỏ phiếu.
4. Tính tổng trọng số cho từng lớp.
5. Nếu hòa, so khoảng cách trung bình của các lớp đang hòa.
6. Nếu vẫn hòa, dùng prior train nếu chính sách nghiệp vụ cho phép.
7. Nếu vẫn không phân biệt được, trả về `abstain` và ghi log.

Đây là một chính sách minh họa. Với hệ thống có chi phí bỏ sót và cảnh báo nhầm khác nhau, có thể cần chọn lớp theo expected cost hoặc ngưỡng xác suất thay vì đa số.

### 8.2. Code minh họa cho dữ liệu số đã được biến đổi

Hàm dưới đây minh họa quy tắc trên cho ma trận đặc trưng số/dense đã được tiền xử lý. Nó giữ tất cả điểm đồng khoảng cách tại ranh giới \(k\), xử lý nhóm khoảng cách 0 và trả về `None` khi không thể phá hòa một cách có căn cứ.

~~~python
from collections import Counter, defaultdict
import numpy as np

def knn_predict_with_tie_policy(
    X_train,
    y_train,
    query,
    k=5,
    weighting="uniform",
    include_boundary_ties=True,
):
    X_train = np.asarray(X_train, dtype=float)
    y_train = np.asarray(y_train)
    query = np.asarray(query, dtype=float).reshape(1, -1)

    if X_train.ndim != 2 or len(X_train) != len(y_train):
        raise ValueError("X_train và y_train không hợp lệ")
    if not np.isfinite(X_train).all() or not np.isfinite(query).all():
        raise ValueError("Đặc trưng phải hữu hạn; hãy xử lý NaN/inf trước")
    if not 1 <= k <= len(X_train):
        raise ValueError("k phải nằm trong [1, số mẫu train]")
    if query.shape[1] != X_train.shape[1]:
        raise ValueError("Số đặc trưng query không khớp train")
    if weighting not in {"uniform", "distance"}:
        raise ValueError("weighting phải là uniform hoặc distance")

    distances = np.linalg.norm(X_train - query, axis=1)
    order = np.argsort(distances, kind="stable")
    cutoff = distances[order[k - 1]]

    if include_boundary_ties:
        at_cutoff = np.isclose(
            distances,
            cutoff,
            rtol=1e-9,
            atol=1e-12,
        )
        selected = np.flatnonzero((distances < cutoff) | at_cutoff)
    else:
        selected = order[:k]

    local_distances = distances[selected]
    local_labels = y_train[selected]
    zero_mask = np.isclose(
        local_distances,
        0.0,
        rtol=0.0,
        atol=1e-12,
    )

    if weighting == "uniform":
        vote_weights = np.ones(len(selected), dtype=float)
    elif zero_mask.any():
        # Không chia cho 0: chỉ các hàng khớp chính xác bỏ phiếu.
        vote_weights = zero_mask.astype(float)
    else:
        vote_weights = 1.0 / local_distances

    scores = defaultdict(float)
    class_distances = defaultdict(list)
    for label, distance, weight in zip(
        local_labels,
        local_distances,
        vote_weights,
    ):
        scores[label] += float(weight)
        class_distances[label].append(float(distance))

    best_score = max(scores.values())
    tied = [
        label for label, score in scores.items()
        if np.isclose(score, best_score, rtol=1e-9, atol=1e-12)
    ]
    reason = "highest_vote_score"

    if len(tied) > 1:
        # Nếu chỉ dùng các khớp chính xác mà vẫn hòa, khoảng cách không thể
        # phân biệt các lớp; không để prior che lấp xung đột này.
        if weighting == "distance" and zero_mask.any():
            return None, {
                "reason": "abstain_conflicting_zero_distance_labels",
                "neighbor_indices": selected.tolist(),
                "neighbor_distances": local_distances.tolist(),
                "vote_scores": dict(scores),
            }

        mean_distances = {
            label: np.mean(class_distances[label])
            for label in tied
        }
        best_mean = min(mean_distances.values())
        tied = [
            label for label, value in mean_distances.items()
            if np.isclose(value, best_mean, rtol=1e-9, atol=1e-12)
        ]
        reason = "smaller_mean_neighbor_distance"

    if len(tied) > 1:
        prior = Counter(y_train.tolist())
        best_prior = max(prior[label] for label in tied)
        tied = [label for label in tied if prior[label] == best_prior]
        reason = "training_class_prior"

    prediction = tied[0] if len(tied) == 1 else None
    if prediction is None:
        reason = "abstain_unresolved_tie"

    return prediction, {
        "reason": reason,
        "neighbor_indices": selected.tolist(),
        "neighbor_distances": local_distances.tolist(),
        "vote_scores": dict(scores),
    }
~~~

Hàm này dùng Euclidean trên ma trận đã biến đổi; không áp dụng trực tiếp cho cột danh nghĩa chưa mã hóa. Nếu ma trận sau one-hot là sparse, cần phiên bản tương thích sparse hoặc dùng `NearestNeighbors`/`KNeighborsClassifier` cùng một lớp xử lý kết quả phù hợp. Đây là ví dụ để minh họa quy tắc, không thay thế việc kiểm thử hiệu năng và độ ổn định trên dữ liệu thật.

### 8.3. Kiểm tra kết quả

~~~python
X_small = np.array([
    [0.0, 0.0],
    [0.2, 0.0],
    [0.0, 0.2],
    [0.2, 0.2],
])
y_small = np.array(["A", "B", "A", "B"])
query = np.array([0.1, 0.1])

prediction, details = knn_predict_with_tie_policy(
    X_small,
    y_small,
    query,
    k=4,
    weighting="uniform",
)

print("Prediction:", prediction)
print("Details:", details)
~~~

Truy vấn nằm giữa bốn điểm và mỗi điểm có cùng khoảng cách \(\sqrt{0{,}02}\). Hai lớp có hai phiếu và khoảng cách trung bình bằng nhau. Nếu prior trong train cũng bằng nhau, kết quả là `None` với lý do abstain. Ví dụ cho thấy quy tắc cuối cùng có thể chủ động báo “chưa đủ thông tin” thay vì tạo ra một nhãn tùy tiện.

## 9. Chọn k, metric và cách phá hòa

### 9.1. Không chọn k chỉ bằng quy tắc lẻ

- \(k\) nhỏ: nhạy với nhiễu, nhãn sai và bản ghi trùng.
- \(k\) lớn: vùng lân cận rộng hơn, có thể làm mờ ranh giới giữa các lớp.
- \(k\) lẻ: đôi khi giảm hòa nhị phân, nhưng không bảo đảm hết hòa đa lớp hoặc hòa trọng số.

Chọn \(k\) bằng validation hoặc cross-validation. Có thể thử một dải giá trị, so sánh metric chính, tỷ lệ abstain và hiệu năng theo từng nhóm.

### 9.2. Khoảng cách phải phù hợp với dữ liệu

Euclidean phù hợp với vector số đã được chuẩn hóa và khi hình học L2 có ý nghĩa. Manhattan có thể phù hợp trong một số dữ liệu thưa hoặc khi muốn tổng chênh lệch theo từng chiều. Cosine đo hướng vector và thường dùng với vector đặc trưng có ý nghĩa theo hướng. Gower hỗ trợ dữ liệu pha trộn nếu các thành phần được định nghĩa đúng.

Không có metric nào sửa được đặc trưng sai, nhãn mâu thuẫn hoặc leakage. Hãy kiểm tra phân phối khoảng cách, láng giềng gần nhất và ví dụ sai trước khi tinh chỉnh \(k\).

### 9.3. Mất cân bằng lớp

Nếu lớp giao trễ chỉ chiếm tỷ lệ nhỏ, prior toàn cục có thể luôn ưu tiên lớp đúng giờ khi hòa. Có thể dùng class weighting hoặc đánh giá theo balanced accuracy, macro-F1, precision/recall và chi phí nghiệp vụ. Tuy nhiên, tăng trọng số lớp thiểu số cũng thay đổi chính sách dự đoán; phải chọn trên validation và kiểm tra hiệu năng theo nhóm.

## 10. Quy trình kiểm tra và triển khai

~~~mermaid
flowchart TD
    A["Xác định đơn vị quan sát và nhãn"] --> B["Kiểm tra ID, bản ghi trùng và nhãn xung đột"]
    B --> C["Chia train / validation / test theo nhóm hoặc thời gian"]
    C --> D["Fit imputer, scaler, encoder hoặc metric trên train"]
    D --> E["Chọn k và quy tắc đồng khoảng cách"]
    E --> F["Đánh giá hòa phiếu, zero-distance và tỷ lệ abstain"]
    F --> G["Kiểm tra lỗi theo lớp và nhóm"]
    G --> H["Lưu cấu hình và triển khai nhất quán"]
~~~

Checklist trước khi phát hành:

1. Khóa nghiệp vụ có phân biệt được bản ghi bị nạp trùng không?
2. Các hàng giống đặc trưng nhưng khác nhãn có được điều tra?
3. Cột số đã chuẩn hóa từ train và giữ đúng đơn vị?
4. Cột danh nghĩa, thứ bậc, nhị phân và chu kỳ có metric phù hợp?
5. Chính sách giá trị thiếu và danh mục mới đã được xác định?
6. Hòa phiếu, hòa khoảng cách tại ranh giới \(k\) và khoảng cách 0 đã có quy tắc?
7. Tỷ lệ abstain và các trường hợp xung đột được ghi nhận?
8. Train/test được chia để các bản ghi cùng thực thể không rò rỉ qua hai tập?
9. \(k\), metric, trọng số và tie-break được chọn trên validation?
10. Cùng pipeline và quy tắc dự đoán được dùng khi inference?

## 11. Bài tập tự luyện

Hãy giải các bài sau trước khi xem phần tự đối chiếu.

### Bài 1 — Hòa phiếu và giá trị k

Một bài toán có ba lớp A, B, C. Năm láng giềng gần nhất có nhãn lần lượt A, B, C, A, B.

a. Lớp nào được chọn theo đa số?

b. Vì sao \(k=5\) lẻ vẫn không cho một nhãn duy nhất?

c. Nêu hai quy tắc có thể áp dụng khi hòa.

### Bài 2 — Hòa khoảng cách ở ranh giới k

Khoảng cách tới sáu mẫu gần nhất là:

\[
0{,}10,\;0{,}20,\;0{,}30,\;0{,}30,\;0{,}30,\;0{,}50.
\]

Với \(k=3\):

a. Có bao nhiêu mẫu chắc chắn gần hơn khoảng cách ngưỡng?

b. Nếu giữ tất cả mẫu đồng khoảng cách tại ngưỡng, số láng giềng được dùng là bao nhiêu?

c. Nếu chỉ lấy đúng ba mẫu, vì sao cần quy tắc sắp xếp phụ ổn định?

### Bài 3 — Bản ghi trùng có nhãn khác

Hai bản ghi có cùng vector đặc trưng nhưng nhãn lần lượt là 0 và 1. Cả hai đều có khoảng cách 0 tới truy vấn.

a. Vì sao metric khoảng cách không thể phân biệt hai bản ghi?

b. Nêu ba hướng xử lý dựa trên nguyên nhân xung đột.

c. Vì sao không nên cộng epsilon tùy tiện rồi để một mẫu thắng?

### Bài 4 — Dữ liệu không đồng nhất

Một bảng gồm `distance_km`, `basket_value`, `region` và `service_type`.

a. Vì sao không nên dùng Euclidean trực tiếp trên các giá trị thô?

b. Mã hóa `north=0`, `south=1`, `central=2` tạo ra vấn đề gì?

c. Hãy đề xuất một cách tiền xử lý bằng `ColumnTransformer` hoặc một metric phù hợp dữ liệu hỗn hợp.

### Bài 5 — Khoảng cách Gower

Hai mẫu có:

- Quãng đường 5 km và 15 km; miền train của cột là 0–20 km.
- Khu vực lần lượt north và south.
- Loại dịch vụ cùng là standard.

a. Tính bất tương đồng số.

b. Tính bất tương đồng danh nghĩa cho hai cột phân loại.

c. Với trọng số bằng nhau, khoảng cách Gower là bao nhiêu?

### Bài 6 — Thiết kế đánh giá

Một tập dữ liệu có nhiều bản ghi của cùng khách hàng. Mục tiêu là dự đoán cho khách hàng mới.

a. Vì sao random split theo từng dòng có thể gây leakage?

b. Nên chia dữ liệu theo đơn vị nào?

c. Nêu các chỉ số hoặc hiện tượng cần báo cáo ngoài accuracy.

### Gợi ý tự đối chiếu

**Bài 1.** a. A có hai phiếu, B có hai phiếu, C có một phiếu; A và B hòa. b. Vì đây là bài toán ba lớp. c. Có thể dùng khoảng cách trung bình của láng giềng theo lớp, prior train, quy tắc nghiệp vụ đã định nghĩa hoặc abstain nếu vẫn hòa.

**Bài 2.** a. Hai mẫu đầu có khoảng cách nhỏ hơn 0,30. b. Dùng hai mẫu đầu và cả ba mẫu ở ngưỡng, tổng cộng năm láng giềng. c. Nếu chọn tùy theo thứ tự file, kết quả phụ thuộc thứ tự lưu trữ chứ không phải khoảng cách; cần ID ổn định hoặc chính sách giữ tất cả mẫu đồng khoảng cách.

**Bài 3.** a. Hai vector giống nhau nên khoảng cách bằng nhau theo mọi metric chỉ dựa trên các đặc trưng đó. b. Kiểm tra lỗi nhãn/khóa sự kiện; bổ sung đặc trưng hợp lệ tại thời điểm dự đoán; tổng hợp nhãn hoặc giữ xác suất; abstain khi chưa đủ thông tin. c. Epsilon chỉ tránh chia cho 0 về số học, không bổ sung thông tin để phân biệt hai nhãn.

**Bài 4.** a. Giá trị tiền có thang đo lớn hơn và lấn át khoảng cách; cột phân loại không phải số liên tục. b. Mã số tạo thứ tự và khoảng cách giả giữa các tên vùng. c. Impute + StandardScaler cho số, impute + OneHotEncoder cho danh nghĩa trong ColumnTransformer; hoặc dùng Gower với thành phần số chuẩn hóa và mismatch cho danh nghĩa.

**Bài 5.** a. \(|5-15|/20=0,5\). b. Khu vực khác nhau có bất tương đồng 1; dịch vụ giống nhau có bất tương đồng 0. c. \((0,5+1+0)/3=0,5\).

**Bài 6.** a. Các dòng của cùng khách hàng có thể xuất hiện ở cả train và test, khiến mô hình được đánh giá trên khách hàng đã thấy. b. Chia theo customer ID; nếu dự đoán tương lai cho khách hàng hiện hữu, cần chia theo thời gian và bảo đảm không dùng dữ liệu tương lai. c. Báo balanced accuracy, macro-F1, precision/recall từng lớp, confusion matrix, tỷ lệ hòa/abstain, hiệu năng theo nhóm và tỷ lệ láng giềng cách 0.

## Tổng kết

KNN có thể gặp hòa phiếu giữa các lớp, hòa khoảng cách ở ranh giới \(k\), và các mẫu trùng đặc trưng với nhãn xung đột. Chọn \(k\) lẻ chỉ giảm một trường hợp hòa nhị phân đơn giản. Cần quy định cách xử lý đồng khoảng cách, bỏ phiếu có trọng số, prior và abstain; đồng thời điều tra bản ghi bị nhân đôi và nhãn mâu thuẫn. Với dữ liệu hỗn hợp, phải chọn cách đo khoảng cách phù hợp kiểu biến, chuẩn hóa số từ train và cân nhắc Gower hoặc pipeline mã hóa riêng từng nhóm. Cuối cùng, chia dữ liệu theo đúng đơn vị triển khai, đánh giá các trường hợp biên và giữ cùng một chính sách từ huấn luyện đến suy luận.
