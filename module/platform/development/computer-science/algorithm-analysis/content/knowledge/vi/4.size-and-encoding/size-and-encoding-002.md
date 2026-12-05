# Quy mô và mã hóa

## Độ lớn giá trị khác với số bit dùng để mã hóa giá trị

Khi phân tích thuật toán, ta thường nói một số nguyên n rất lớn, một mảng có n phần tử hoặc một thuật toán chạy O(n). Những cách nói này có thể gây nhầm lẫn nếu không phân biệt **độ lớn của giá trị** với **độ dài biểu diễn của giá trị**.

Độ lớn cho biết giá trị số học lớn đến đâu. Độ dài biểu diễn cho biết cần bao nhiêu bit, chữ số hoặc đơn vị mã hóa để ghi lại giá trị đó. Hai đại lượng có quan hệ chặt chẽ nhưng không bằng nhau: một số nguyên có giá trị N dương cần khoảng log₂ N bit trong biểu diễn nhị phân chuẩn. Vì vậy, giá trị có thể tăng theo cấp số nhân trong khi số bit chỉ tăng tuyến tính.

Sự phân biệt này ảnh hưởng trực tiếp đến cách đo kích thước đầu vào và kết luận độ phức tạp. Một vòng lặp chạy N lần có thời gian O(N) theo giá trị N, nhưng nếu N được nhập dưới dạng nhị phân thì độ dài đầu vào chỉ khoảng log₂ N bit. Khi biểu diễn N bằng L bit, thuật toán chạy N lần có thể cần thời gian theo cấp số nhân của L.

Bài học thuộc chương **Quy mô và mã hóa** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Phân biệt độ lớn số học và độ dài biểu diễn của một giá trị.
- Tính số bit tối thiểu để biểu diễn số nguyên không âm và số chữ số trong một cơ số.
- Giải thích mối quan hệ logarit giữa giá trị số và độ dài mã hóa.
- Phân biệt biểu diễn nhị phân, thập phân, một ngôi và biểu diễn độ rộng cố định.
- Đo kích thước đầu vào bằng số bit thay vì chỉ nhìn vào giá trị số.
- Phân tích ảnh hưởng của độ dài toán hạng đến chi phí phép toán và bộ nhớ.
- Nhận diện thuật toán giả đa thức và tránh nhầm đa thức theo giá trị với đa thức theo kích thước đầu vào.

## 1. Hai đại lượng cần phân biệt

Xét số nguyên dương:

\[
N = 1\,000\,000
\]

Giá trị số học của N là một triệu. Nhưng để biểu diễn N, ta chỉ cần:

- 20 bit trong hệ nhị phân, vì \(2^{19} \le N < 2^{20}\).
- 7 chữ số trong hệ thập phân, vì \(10^6 \le N < 10^7\).

Độ lớn N và số ký hiệu dùng để viết N là hai đại lượng khác nhau.

**Độ lớn giá trị** thường được biểu diễn bằng chính N, hoặc bằng \(|N|\) nếu xét cả số âm. **Độ dài biểu diễn** là số ký hiệu cần để mã hóa giá trị theo một quy ước cụ thể, chẳng hạn số bit nhị phân hoặc số chữ số thập phân.

| Đại lượng | Câu hỏi trả lời | Ví dụ với N = 1.000.000 |
|---|---|---:|
| Độ lớn giá trị | Giá trị số học là bao nhiêu? | 1.000.000 |
| Số bit nhị phân | Cần bao nhiêu bit để mã hóa tối thiểu? | 20 bit |
| Số chữ số thập phân | Cần bao nhiêu chữ số để viết số? | 7 chữ số |
| Độ rộng kiểu cố định | Kiểu dữ liệu dành bao nhiêu bit? | Có thể là 32 hoặc 64 bit |

Độ rộng kiểu cố định không nhất thiết bằng số bit tối thiểu cần cho giá trị hiện tại. Một biến 64 bit vẫn chiếm 64 bit theo định dạng lưu trữ ngay cả khi nó chỉ chứa số 3.

## 2. Số bit cần để biểu diễn số nguyên

### 2.1. Số nguyên không âm

Trong biểu diễn nhị phân chuẩn, số nguyên dương N có dạng:

\[
N = (b_{L-1}b_{L-2}\ldots b_1b_0)_2
\]

trong đó bit cao nhất \(b_{L-1}=1\). Độ dài L của biểu diễn nhị phân là số bit tối thiểu cần thiết.

Với N > 0:

\[
\boxed{L = \lfloor \log_2 N \rfloor + 1}
\]

Công thức xuất phát từ bất đẳng thức:

\[
2^{L-1} \le N < 2^L
\]

Lấy logarit cơ số 2 ở hai vế cho ta:

\[
L-1 \le \log_2 N < L
\]

Do L là số nguyên, suy ra \(L=\lfloor\log_2 N\rfloor+1\).

Với N = 0, biểu diễn chuẩn thường là một bit 0, nên L = 1 theo quy ước này. Một số định dạng có thể mã hóa số 0 bằng cách khác; cần nêu rõ quy ước khi đếm.

Ví dụ:

| Giá trị N | Biểu diễn nhị phân chuẩn | Số bit L |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 3 | 11 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |

Khi N tăng từ 7 lên 8, số bit tăng từ 3 lên 4. Nhưng khi N tăng từ 8 lên 9, số bit vẫn là 4. Độ dài biểu diễn tăng theo từng ngưỡng lũy thừa của 2, không tăng một bit sau mỗi đơn vị giá trị.

### 2.2. Số nguyên âm

Với số nguyên âm, độ lớn thường được xét thông qua trị tuyệt đối:

\[
L_{\text{mag}} = \lfloor \log_2 |N| \rfloor + 1
\]

khi N khác 0. Tuy nhiên, độ dài mã hóa thực tế còn phụ thuộc cách biểu diễn dấu.

Có thể dùng một bit dấu cộng với biểu diễn độ lớn, hoặc dùng biểu diễn bù hai với độ rộng cố định. Hai cách này có quy tắc đếm khác nhau.

Với biểu diễn bù hai có độ rộng w, miền giá trị là:

\[
-2^{w-1} \le N \le 2^{w-1}-1
\]

Ví dụ, số nguyên có dấu 8 bit biểu diễn được từ -128 đến 127. Cùng một số 5 có thể được lưu trong 8 bit, 16 bit hoặc 64 bit tùy kiểu dữ liệu, dù biểu diễn độ lớn nhị phân tối thiểu của nó chỉ cần 3 bit.

Vì vậy, khi nói “số N cần L bit”, cần phân biệt:

- L là độ dài nhị phân tối thiểu của trị tuyệt đối.
- L là độ dài mã hóa có thêm dấu.
- L là độ rộng cố định của kiểu số.
- L là độ dài thực tế của định dạng lưu trữ, có thể gồm metadata hoặc phần đệm.

### 2.3. Một số ví dụ tính nhanh

Với N = 255:

\[
2^7 \le 255 < 2^8
\]

nên cần 8 bit không dấu.

Với N = 256:

\[
2^8 \le 256 < 2^9
\]

nên cần 9 bit không dấu.

Với N = 1023:

\[
2^9 \le 1023 < 2^{10}
\]

nên cần 10 bit.

Với N = 1024:

\[
2^{10} \le 1024 < 2^{11}
\]

nên cần 11 bit.

Các ví dụ này cho thấy một giá trị chỉ cần tăng thêm 1 nhưng có thể làm độ dài mã hóa tăng một bit khi vượt qua một lũy thừa của 2.

## 3. Độ dài biểu diễn trong các cơ số khác nhau

Không phải mọi đầu vào đều được viết ở hệ nhị phân. Một số được nhập dưới dạng thập phân, hệ thập lục phân hoặc một cơ số khác.

Với số nguyên dương N được biểu diễn bằng cơ số b, trong đó b >= 2, số chữ số tối thiểu là:

\[
\boxed{D_b(N) = \lfloor \log_b N \rfloor + 1}
\]

Công thức này cũng xuất phát từ:

\[
b^{D_b(N)-1} \le N < b^{D_b(N)}
\]

Với số 1.000.000:

- Hệ thập phân cần 7 chữ số.
- Hệ nhị phân cần 20 chữ số bit.
- Hệ thập lục phân cần 5 chữ số, vì mỗi chữ số thập lục phân mã hóa 4 bit và \(16^4 \le 1.000.000 < 16^5\).

Với hai cơ số cố định b và c, số chữ số của cùng một giá trị chỉ khác nhau bởi một hệ số hằng số tiệm cận:

\[
D_b(N) = \Theta(\log N)
\]

Do đó, số chữ số thập phân và số bit nhị phân đều có bậc \(\Theta(\log N)\) khi cơ số không đổi. Tuy nhiên, hệ số và cách xử lý dấu, dấu phân cách, phần đầu định dạng có thể khác.

### 3.1. Quan hệ giữa chữ số thập phân và bit

Vì:

\[
\log_2 N = \log_{10}N \cdot \log_2 10
\]

và:

\[
\log_2 10 \approx 3.322
\]

nên một số có d chữ số thập phân thường cần xấp xỉ 3,322d bit nhị phân, ngoại trừ sai khác do làm tròn và các trường hợp biên.

Ví dụ, một số có 100 chữ số thập phân cần khoảng 333 bit. Khi phân tích số nguyên lớn nhập dưới dạng văn bản thập phân, có thể dùng số chữ số d hoặc số bit L làm tham số; hai đại lượng có quan hệ tuyến tính tiệm cận.

### 3.2. Số 0 và các số có dấu

Công thức số chữ số ở trên dành cho N dương. Số 0 thường được viết bằng một chữ số 0. Số âm thường có thêm dấu trừ khi viết ở dạng văn bản, nhưng dấu trừ không phải một chữ số của phần trị tuyệt đối.

Ví dụ, -12345 có 5 chữ số thập phân của trị tuyệt đối và thêm một ký tự dấu nếu ghi bằng văn bản. Khi ước lượng độ dài đầu vào, có thể tính cả dấu và ký tự phân cách; chúng thường chỉ tạo thêm chi phí tuyến tính theo số phần tử, nhưng cần được tính khi cần kích thước chính xác.

## 4. Biểu diễn chuẩn, số 0 ở đầu và độ rộng cố định

Một giá trị có thể có nhiều chuỗi biểu diễn khác nhau. Chẳng hạn, số 7 trong hệ nhị phân có biểu diễn chuẩn là 111, nhưng chuỗi 00000111 cũng biểu diễn cùng giá trị nếu chấp nhận các số 0 ở đầu.

Các số 0 ở đầu không làm thay đổi độ lớn số học, nhưng làm tăng độ dài chuỗi biểu diễn.

Cần phân biệt ba tình huống:

1. **Biểu diễn chuẩn tối thiểu:** bỏ các số 0 ở đầu, trừ trường hợp số 0 có quy ước riêng. Độ dài phản ánh số bit thực sự cần cho giá trị.
2. **Biểu diễn độ rộng cố định:** mọi giá trị được lưu trong cùng số bit, chẳng hạn số nguyên 32 bit. Giá trị nhỏ vẫn chiếm toàn bộ 32 bit.
3. **Chuỗi đầu vào có định dạng:** số 0 ở đầu có thể có ý nghĩa về mã định danh, số tài khoản, mã bưu chính hoặc trường dữ liệu cố định. Khi đó không được tự ý bỏ chúng.

Ví dụ, chuỗi "00042" có thể là số 42 trong một trường số, nhưng cũng có thể là mã gồm đúng 5 ký tự. Nếu xử lý như số nguyên, các số 0 đầu không ảnh hưởng giá trị. Nếu xử lý như mã định danh, chúng là một phần của dữ liệu.

### 4.1. Độ dài mã hóa không phải dung lượng cấp phát thực tế

Một số nguyên lớn có độ dài chuẩn L bit cần tối thiểu khoảng L bit để biểu diễn nội dung. Nhưng thư viện số nguyên lớn có thể cấp phát thêm dung lượng dự phòng để hỗ trợ phép toán tiếp theo. Một đối tượng trong ngôn ngữ lập trình còn có thể chứa thông tin về dấu, độ dài, con trỏ vùng nhớ và metadata.

Vì vậy, có ít nhất ba mức cần phân biệt:

- Độ dài mã hóa lý thuyết của giá trị.
- Số bit hoặc số từ được định dạng lưu trữ sử dụng.
- Dung lượng bộ nhớ thực tế mà đối tượng chiếm trong chương trình.

Khi phân tích thuật toán, cần nêu rõ đang đo mức nào. Trong mô hình bit, thường đếm số bit của biểu diễn. Khi đo bộ nhớ thực tế, cần xem cả overhead của kiểu dữ liệu và bộ cấp phát.

## 5. Cùng một giá trị, các cách mã hóa khác nhau

Một số nguyên N có thể được mã hóa theo nhiều cách. Độ dài đầu vào vì vậy phụ thuộc vào định dạng, không chỉ phụ thuộc giá trị.

### 5.1. Nhị phân

Trong biểu diễn nhị phân chuẩn, N dương cần:

\[
L_2(N)=\lfloor\log_2 N\rfloor+1
\]

bit. Đây là cách biểu diễn tự nhiên cho phân tích theo bit.

### 5.2. Thập phân

Trong biểu diễn thập phân chuẩn, N dương cần:

\[
D_{10}(N)=\lfloor\log_{10}N\rfloor+1
\]

chữ số, chưa tính dấu và dấu phân cách. Độ dài này có cùng bậc với số bit nhị phân.

### 5.3. Một ngôi

Trong biểu diễn một ngôi (unary), số nguyên N không âm có thể được mã hóa bằng N ký hiệu 1, có thể thêm ký hiệu phân cách để kết thúc. Bỏ qua ký hiệu phân cách, độ dài tỷ lệ với N.

Ví dụ:

| Giá trị | Nhị phân | Một ngôi |
|---:|---|---|
| 3 | 11 | 111 |
| 5 | 101 | 11111 |
| 8 | 1000 | 11111111 |
| 16 | 10000 | 16 ký hiệu 1 |

Với biểu diễn một ngôi, độ dài tăng tuyến tính theo giá trị. Với biểu diễn nhị phân, độ dài tăng theo logarit của giá trị.

### 5.4. Độ rộng cố định

Nếu định dạng dành sẵn w bit cho mọi số, độ dài lưu trữ của mỗi số luôn là w bit trong phạm vi biểu diễn hợp lệ. Ví dụ, số 3 và số 200 đều chiếm 8 bit nếu lưu bằng kiểu không dấu 8 bit.

Độ rộng cố định thuận tiện cho việc truy cập và tính toán trên máy, nhưng có giới hạn giá trị. Nếu giá trị vượt miền biểu diễn, chương trình phải báo lỗi, dùng kiểu rộng hơn hoặc dùng biểu diễn nhiều từ.

## 6. Kích thước đầu vào trong phân tích thuật toán

Trong phân tích độ phức tạp, ký hiệu n thường được dùng cho kích thước đầu vào. Nhưng n phải được định nghĩa rõ: số phần tử, số ký tự, số bit hay giá trị số học của một tham số?

Một đầu vào gồm một số nguyên N được biểu diễn nhị phân có kích thước xấp xỉ:

\[
L = \lfloor\log_2 N\rfloor+1
\]

bit khi N > 0.

Nếu thuật toán chạy N bước, thời gian theo giá trị là:

\[
T(N)=\Theta(N)
\]

Nhưng theo độ dài đầu vào L, vì:

\[
2^{L-1}\le N < 2^L
\]

ta có:

\[
T(L)=\Theta(2^L)
\]

trong trường hợp N có độ lớn tương đương \(2^L\). Do đó, một thuật toán tuyến tính theo giá trị N có thể là thuật toán mũ theo số bit L.

### 6.1. Ví dụ vòng lặp chạy theo giá trị đầu vào

Xét chương trình:

    count = 0
    while N > 0:
        N = N - 1
        count = count + 1

Vòng lặp chạy đúng N lần nếu N ban đầu là số nguyên không âm. Nếu N được mã hóa bằng L bit nhị phân, số lượt chạy trong trường hợp xấu nhất là cỡ \(2^L\).

Vì vậy:

- Theo giá trị số N: thời gian \(\Theta(N)\).
- Theo số bit L của đầu vào: thời gian xấu nhất \(\Theta(2^L)\).

Không có mâu thuẫn giữa hai kết luận. Chúng dùng hai tham số đo khác nhau.

### 6.2. Ví dụ duyệt các chữ số của số nguyên

Nếu cần xử lý từng chữ số thập phân của N, số lượt thường tỷ lệ với số chữ số:

\[
D_{10}(N)=\Theta(\log N)
\]

Ví dụ, thao tác chia N cho 10 liên tiếp để tách chữ số sẽ thực hiện số lần tỷ lệ với số chữ số thập phân, giả sử mỗi phép chia có chi phí hằng số theo mô hình số nguyên máy.

Nếu N là số nguyên nhiều từ, phép chia cho 10 có thể không còn O(1) theo mô hình bit; cần tính chi phí theo độ dài biểu diễn. Vì thế, cả số vòng lặp lẫn chi phí từng phép toán đều phải được xét.

## 7. Kích thước của cấu trúc dữ liệu

Khi đầu vào chứa nhiều giá trị, kích thước tổng thể phụ thuộc cả số phần tử lẫn độ dài biểu diễn của từng phần tử.

Giả sử có n số nguyên không âm, mỗi số không vượt quá M. Độ dài nhị phân tối đa của một số là:

\[
B = \lfloor\log_2 M\rfloor+1
\]

với M > 0. Nếu mỗi số được lưu bằng biểu diễn chuẩn, tổng số bit dữ liệu xấp xỉ tối đa nB, chưa tính dấu phân cách, metadata và cấu trúc chứa.

Nếu mỗi số có độ rộng cố định w, tổng dung lượng dữ liệu số là nw bit, bất kể giá trị thực tế nhỏ đến đâu.

| Dữ liệu | Tham số kích thước thích hợp |
|---|---|
| Mảng có n phần tử nhỏ vừa một từ | n từ hoặc nw bit |
| n số nguyên tối đa M, mã hóa tối thiểu | n và B = Theta(log M) |
| Một số nguyên lớn N | L = Theta(log N) bit |
| Chuỗi có m ký tự | m ký tự hoặc số bit mã hóa ký tự |
| n số nguyên lớn, mỗi số b bit | n và b; tổng khoảng nb bit |

Nếu số phần tử và độ dài mỗi phần tử đều thay đổi, không nên gộp tất cả thành một biến n nếu điều đó che khuất chi phí. Có thể giữ hai tham số, chẳng hạn n và B, rồi nêu giả định liên hệ giữa chúng nếu có.

### 7.1. Sắp xếp các số nguyên lớn

Giả sử cần sắp xếp n số nguyên, mỗi số có tối đa B bit.

Một thuật toán sắp xếp so sánh cần O(n log n) phép so sánh trong trường hợp điển hình của các thuật toán so sánh hiệu quả. Nhưng nếu mỗi phép so sánh hai số B bit cần O(B) thao tác bit trong trường hợp xấu nhất, tổng thời gian theo bit có thể là:

\[
O(nB\log n)
\]

Nếu mỗi khóa vừa trong một từ của word-RAM và phép so sánh từ có chi phí O(1), ta thường ghi O(n log n) thao tác từ.

Hai kết quả sử dụng hai mô hình chi phí khác nhau. Không nên kết luận O(n log n) thao tác từ đồng nghĩa với O(n log n) thao tác bit khi khóa có độ dài không bị chặn bởi một từ.

### 7.2. Tìm kiếm trong chuỗi số

Giả sử đầu vào là một chuỗi gồm n số, mỗi số được viết bằng tối đa B chữ số. Chỉ riêng việc đọc toàn bộ đầu vào đã cần thời gian tỷ lệ với nB ký tự. Nếu phân tích thuật toán chỉ theo n mà bỏ qua B, ta có thể đánh giá thấp chi phí đọc, phân tích cú pháp và so sánh số lớn.

Trong nhiều ứng dụng, B bị giới hạn bởi một hằng số của định dạng hoặc kiểu dữ liệu. Khi đó có thể gộp chi phí B vào hằng số. Nếu B là tham số tăng theo kích thước bài toán, cần giữ nó trong biểu thức độ phức tạp.

## 8. Giá trị lớn và thuật toán giả đa thức

Một thuật toán được gọi là **giả đa thức** (pseudo-polynomial) khi thời gian chạy là đa thức theo giá trị số của các tham số đầu vào, nhưng không nhất thiết là đa thức theo độ dài mã hóa của chúng.

Ví dụ điển hình là quy hoạch động cho bài toán tổng tập con với các số nguyên dương và mục tiêu W. Một cách giải có bảng trạng thái theo tổng từ 0 đến W, với thời gian O(nW) cho n phần tử.

Nếu W được mã hóa nhị phân, số bit dùng để ghi W chỉ là:

\[
L_W=\Theta(\log W)
\]

Khi W có thể lớn cỡ \(2^{L_W}\), thời gian O(nW) có thể tăng theo cấp số nhân của L_W. Vì vậy, O(nW) là đa thức theo giá trị W nhưng không phải đa thức theo số bit của W.

Điều này không có nghĩa thuật toán vô dụng. Nếu W nhỏ hoặc bị giới hạn bởi ứng dụng, cách giải có thể rất hiệu quả. Nhưng khi phân loại độ phức tạp theo kích thước đầu vào chuẩn, phải xét độ dài biểu diễn của W.

### 8.1. Minh họa

Giả sử n = 50 và W = 1.000.000. Bảng quy hoạch động có khoảng 50 triệu cập nhật theo ước lượng O(nW). Nếu W tăng lên \(2^{40}\), số bit biểu diễn W chỉ tăng đến khoảng 41 bit, nhưng số trạng thái theo W trở nên quá lớn.

Số bit của tham số tăng rất chậm so với giá trị số học:

\[
W \approx 2^{L_W}
\]

Đó là lý do cần phân biệt đa thức theo giá trị với đa thức theo kích thước mã hóa.

### 8.2. Khi nào thuật toán giả đa thức vẫn phù hợp?

Thuật toán giả đa thức có thể là lựa chọn thực tế khi:

- Tham số số học như W có giới hạn nhỏ từ yêu cầu nghiệp vụ.
- Đầu vào được mã hóa một ngôi hoặc theo định dạng có độ dài tỷ lệ với giá trị.
- Bài toán cần lời giải chính xác và các thuật toán đa thức theo số bit chưa biết hoặc không phù hợp.
- Các kỹ thuật tối ưu, cắt tỉa hoặc xấp xỉ làm giảm phạm vi trạng thái cần xét.

Khi trình bày kết quả, hãy ghi rõ tham số nào là giá trị số học và tham số nào là độ dài mã hóa. Điều này tránh gọi nhầm một thuật toán là đa thức theo kích thước đầu vào.

## 9. Chi phí của các phép toán theo độ dài biểu diễn

Trong mô hình số nguyên máy, nhiều phép toán trên một từ được xem là O(1). Với số nguyên có độ dài tùy ý, chi phí phụ thuộc vào số bit.

Gọi B là số bit của các toán hạng. Với những thuật toán số học cơ bản:

| Phép toán trên số B bit | Chi phí bit thường gặp |
|---|---|
| Đọc hoặc ghi toàn bộ biểu diễn | \(\Theta(B)\) |
| So sánh hai số | O(B) trong trường hợp xấu nhất |
| Cộng hoặc trừ | O(B) với thuật toán thông thường |
| Nhân kiểu phổ thông | O(B²) |
| Chia kiểu phổ thông | Thường O(B²) với thuật toán cơ bản |

Các cận cụ thể phụ thuộc thuật toán số học và mô hình bit. Có thuật toán nhân nhanh hơn O(B²) khi B rất lớn. Bảng chỉ mô tả những phương pháp cơ bản và nhấn mạnh rằng phép toán trên số lớn không mặc nhiên là hằng số.

### 9.1. Cộng hai số

Cộng hai số nhị phân phải xử lý các bit từ thấp lên cao và truyền bit nhớ. Trong trường hợp xấu nhất, bit nhớ có thể lan qua toàn bộ B vị trí, nên chi phí là O(B).

Ví dụ:

    01111111
  + 00000001
  ----------
    10000000

Bit nhớ lan qua nhiều vị trí. Một bộ xử lý có thể thực hiện phép cộng trên một từ bằng một lệnh, nhưng với số lớn hơn một từ, việc xử lý nhiều từ phải được tính đến.

### 9.2. Nhân hai số

Thuật toán nhân phổ thông tạo các tích từng phần rồi cộng chúng. Với hai số B bit, số cặp bit hoặc số tích từng phần tỷ lệ với B², dẫn đến chi phí O(B²) theo mô hình bit cơ bản.

Nếu B vừa trong một từ và phép nhân từ được giả định là O(1), chi phí theo word-RAM có thể là O(1). Sự khác nhau xuất phát từ giả định kích thước toán hạng.

### 9.3. Chuyển đổi cơ số

Chuyển một số từ nhị phân sang thập phân hoặc ngược lại cũng cần xử lý biểu diễn. Không thể xem việc chuyển đổi số nguyên lớn là thao tác hằng số chỉ vì giá trị số được đặt trong một biến.

Với số B bit, thuật toán chuyển đổi phải đọc hoặc tạo ra số lượng ký tự tỷ lệ với độ dài kết quả. Chỉ riêng việc xuất D chữ số đã cần \(\Omega(D)\) thao tác ghi ký tự. Các thuật toán chuyển đổi thực tế có chi phí phụ thuộc vào thuật toán nhân, chia và cơ số.

## 10. Độ lớn, độ chính xác và số thực dấu phẩy động

Số thực dấu phẩy động có cách mã hóa khác số nguyên. Một định dạng dấu phẩy động thường chia bit thành:

- Bit dấu.
- Trường số mũ.
- Trường phần định trị hoặc phần phân số.

Với định dạng độ rộng cố định, mọi giá trị hợp lệ dùng cùng số bit lưu trữ, dù độ lớn số học khác nhau. Số mũ quyết định phạm vi độ lớn có thể biểu diễn; phần định trị ảnh hưởng độ chính xác.

Do đó, cần phân biệt:

- **Độ lớn:** số thực lớn hay nhỏ đến đâu.
- **Độ chính xác:** có bao nhiêu bit thông tin đáng tin cậy trong phần định trị.
- **Độ rộng mã hóa:** định dạng dành bao nhiêu bit cho giá trị.

Ví dụ, một số thực rất nhỏ có thể được biểu diễn bằng định dạng 64 bit, giống như một số thực rất lớn. Tuy nhiên, không phải mọi số thực đều biểu diễn chính xác được; làm tròn và sai số biểu diễn có thể ảnh hưởng tính đúng đắn của thuật toán.

Trong phân tích thuật toán số học, nếu kết quả phụ thuộc độ chính xác, cần xét cả độ dài biểu diễn, sai số làm tròn và mô hình phép toán dấu phẩy động.

## 11. Phân số và dữ liệu có nhiều thành phần

Một phân số hữu tỉ có dạng p/q, trong đó p là số nguyên và q là số nguyên dương. Độ lớn của phân số là giá trị số học p/q, nhưng kích thước mã hóa phụ thuộc số bit của cả tử số và mẫu số.

Có thể ước lượng:

\[
L_{\text{fraction}}
=
L(p)+L(q)+O(1)
\]

trong đó L(p) và L(q) là độ dài biểu diễn của tử và mẫu, còn O(1) bao gồm dấu và thông tin định dạng trong một cách mã hóa đơn giản.

Ví dụ, phân số:

\[
\frac{1}{2^{1000}}
\]

có giá trị rất nhỏ, nhưng mẫu số cần khoảng 1001 bit ở dạng nhị phân chuẩn. Một giá trị số học nhỏ không đồng nghĩa với biểu diễn ngắn.

Ngược lại, một phân số có tử và mẫu rất lớn có thể có giá trị gần 1. Giá trị của phân số và kích thước biểu diễn của nó có thể thay đổi độc lập ở mức đáng kể.

Khi thuật toán thao tác với phân số chính xác, cần phân tích độ dài tử và mẫu qua các phép cộng, nhân, rút gọn và so sánh. Các phép toán này có thể làm số bit tăng theo quá trình chạy, vì vậy kích thước toán hạng trung gian cũng là một phần của phân tích.

## 12. Quy trình xác định kích thước đầu vào đúng

Khi bắt đầu phân tích một thuật toán, hãy thực hiện lần lượt:

1. Xác định đầu vào là số lượng đối tượng, giá trị số học, chuỗi ký tự hay cấu trúc dữ liệu.
2. Ghi rõ cách mã hóa: nhị phân, thập phân, một ngôi, độ rộng cố định hay định dạng riêng.
3. Tính số bit hoặc số ký hiệu cần để biểu diễn từng thành phần.
4. Nếu có nhiều phần tử, kết hợp số lượng phần tử với độ dài biểu diễn của mỗi phần tử.
5. Xác định thuật toán chạy theo số lượng phần tử, độ lớn giá trị hay độ dài mã hóa.
6. Tính chi phí của các phép toán theo độ dài toán hạng nếu số không vừa một từ máy.
7. Kiểm tra thuật toán có thời gian giả đa thức hay không.
8. Viết kết luận độ phức tạp với đúng tham số và giả định mã hóa.

Một cách tự kiểm tra hữu ích là hỏi: nếu giá trị đầu vào tăng gấp đôi, số bit biểu diễn tăng bao nhiêu? Với số nguyên dương mã hóa nhị phân chuẩn, độ dài chỉ tăng tối đa một bit khi vượt ngưỡng lũy thừa của 2. Nếu thuật toán thực hiện số lượt tỷ lệ với giá trị, công việc có thể tăng gấp đôi dù đầu vào chỉ dài thêm khoảng một bit.

## 13. Những lỗi thường gặp

1. **Dùng giá trị số làm kích thước đầu vào.** Kích thước của số nguyên nhị phân là số bit, thường tỷ lệ với logarit giá trị.
2. **Cho rằng số có nhiều chữ số luôn cần nhiều bit theo cùng một tỷ lệ chính xác.** Các cơ số khác nhau có hệ số chuyển đổi và quy ước định dạng riêng.
3. **Bỏ qua số 0 ở đầu trong định dạng cố định.** Chúng không đổi giá trị nhưng có thể là một phần của kích thước chuỗi hoặc bản ghi.
4. **Nhầm độ dài tối thiểu với độ rộng kiểu dữ liệu.** Một giá trị nhỏ vẫn có thể chiếm 32 hoặc 64 bit nếu dùng kiểu cố định.
5. **Xem mọi phép toán số nguyên là O(1).** Số nguyên lớn có thể cần nhiều từ và nhiều thao tác bit.
6. **Đánh giá thấp kích thước của cấu trúc dữ liệu.** n phần tử, mỗi phần tử B bit, có kích thước dữ liệu tỷ lệ với nB.
7. **Gọi thuật toán giả đa thức là đa thức theo đầu vào.** Phải xét độ dài nhị phân của tham số số học, không chỉ giá trị của nó.
8. **Bỏ qua độ dài kết quả trung gian.** Phép cộng hoặc nhân có thể tạo số lớn hơn toán hạng và làm chi phí tăng.
9. **Không phân biệt định dạng số với mã định danh.** Chuỗi có số 0 đầu có thể cần được giữ nguyên nếu chúng có ý nghĩa.
10. **Không nêu đơn vị đo.** Kết luận O(n) cần nói rõ n là số phần tử, số bit hay giá trị số học.

## 14. Bài tập tự kiểm tra

### Bài 1: Số bit của một giá trị

Số nguyên không dấu N = 1000 cần tối thiểu bao nhiêu bit để biểu diễn?

**Đáp án:**

Vì:

\[
2^9=512 \le 1000 < 1024=2^{10}
\]

nên:

\[
L=\lfloor\log_2 1000\rfloor+1=10
\]

Cần 10 bit.

### Bài 2: Số chữ số thập phân

Số nguyên dương N = 999.999 có bao nhiêu chữ số thập phân và cần bao nhiêu bit nhị phân?

**Đáp án:**

N có 6 chữ số thập phân. Vì:

\[
2^{19}=524.288 \le 999.999 < 1.048.576=2^{20}
\]

nên cần 20 bit nhị phân.

### Bài 3: Thời gian theo độ dài mã hóa

Một thuật toán thực hiện N lượt, trong đó N là số nguyên dương được nhập bằng biểu diễn nhị phân chuẩn có L bit. Trong trường hợp xấu nhất, thời gian O(N) có thể được viết theo L như thế nào?

**Đáp án:**

Vì \(N < 2^L\), thời gian bị chặn trên bởi O(2^L). Với các giá trị N có độ lớn cỡ \(2^L\), thời gian là \(\Theta(2^L)\). Đây là tăng trưởng mũ theo số bit L.

### Bài 4: Biểu diễn một ngôi và nhị phân

Giá trị N = 32 cần bao nhiêu ký hiệu trong biểu diễn một ngôi và bao nhiêu bit trong biểu diễn nhị phân chuẩn?

**Đáp án:**

- Một ngôi: 32 ký hiệu 1.
- Nhị phân: 100000, gồm 6 bit.

Hai biểu diễn có độ dài rất khác nhau dù cùng biểu diễn một giá trị.

### Bài 5: Kích thước mảng số nguyên lớn

Một mảng có 200 số nguyên, mỗi số tối đa 65.535. Mỗi số cần tối đa bao nhiêu bit trong biểu diễn không dấu tối thiểu? Tổng số bit dữ liệu tối đa là bao nhiêu?

**Đáp án:**

Vì:

\[
2^{15}=32.768 \le 65.535 < 65.536=2^{16}
\]

mỗi số cần 16 bit. Tổng dữ liệu cần tối đa:

\[
200 \times 16 = 3.200
\]

bit, chưa tính metadata và cấu trúc lưu trữ.

### Bài 6: Nhận diện thuật toán giả đa thức

Một thuật toán giải bài toán với thời gian O(nW), trong đó W là số nguyên dương được mã hóa nhị phân. Vì sao chưa thể kết luận thuật toán chạy trong thời gian đa thức theo kích thước đầu vào?

**Đáp án:**

Kích thước biểu diễn của W chỉ là \(\Theta(\log W)\) bit. Giá trị W có thể lớn cỡ \(2^L\) khi dùng L bit. Vì vậy, O(nW) có thể tăng theo cấp số nhân của số bit dùng để mã hóa W. Đây là thời gian giả đa thức.

## 15. Kết luận về cách đo quy mô

Độ lớn số học và độ dài biểu diễn là hai khía cạnh khác nhau của cùng một dữ liệu. Với số nguyên dương N, biểu diễn nhị phân tối thiểu cần \(\lfloor\log_2 N\rfloor+1\) bit. Giá trị N có thể tăng theo cấp số nhân trong khi số bit chỉ tăng thêm từng đơn vị.

Khi phân tích thuật toán, hãy đo đầu vào theo lượng thông tin thực sự được mã hóa. Nếu đầu vào gồm nhiều số lớn, cần xét cả số lượng phần tử và độ dài của từng số. Nếu thuật toán lặp theo giá trị số học hoặc dùng bảng trạng thái có kích thước tỷ lệ với một tham số lớn, cần kiểm tra khả năng đó là thuật toán giả đa thức.

Việc nêu rõ cơ số, định dạng, độ rộng từ máy và đơn vị đo giúp kết luận về thời gian và bộ nhớ có ý nghĩa chính xác. Đây là bước nền tảng để so sánh thuật toán công bằng theo quy mô đầu vào.

