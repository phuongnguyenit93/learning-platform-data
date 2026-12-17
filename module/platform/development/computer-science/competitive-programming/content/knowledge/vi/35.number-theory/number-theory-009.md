# Lựa chọn thuật toán theo số truy vấn và giới hạn giá trị

## 1. Cùng một phép toán số học, giới hạn khác nhau dẫn tới lời giải khác nhau

Ba đề đều yêu cầu phân tích số thành thừa số nguyên tố:

- Một số không vượt \(10^{12}\).
- Hai trăm nghìn số không vượt \(10^6\).
- Hai trăm nghìn số không vượt \(10^{12}\).

Một hàm thử chia tới căn có thể phù hợp với đề đầu. Chạy hàm đó độc lập cho mọi truy vấn của đề thứ hai bỏ lỡ cơ hội tiền xử lý chung. Còn việc sàng toàn miền tới giá trị lớn nhất của đề thứ ba là không khả thi về bộ nhớ.

Điểm quyết định không chỉ là “n có lớn không”, mà là:

> Cần trả lời câu hỏi gì, bao nhiêu lần, trên những giá trị và miền nào, với dữ liệu nào được dùng lại?

Trong lập trình thi đấu, lựa chọn thuật toán số học nên tạo thành một chuỗi lập luận:

1. Xác định đúng đầu ra.
2. Đọc toàn bộ ràng buộc liên quan.
3. Ước lượng chi phí của cả tập truy vấn.
4. Chọn lượng tiền xử lý và dữ liệu lưu.
5. Kiểm tra số học trung gian.
6. Xác minh kết quả và cận thực hiện.

Bài này xây dựng cách lựa chọn đó cho các nhiệm vụ về nguyên tố, phân tích thừa số, gcd, hàm số học, modulo và truy vấn đoạn. Một chương trình minh họa phân tích thừa số theo lô sẽ cho thấy cách sử dụng cả giá trị lớn nhất lẫn số truy vấn khác nhau mà không cần một ngưỡng phỏng đoán cho mọi bài.

## 2. Trước hết, gọi đúng tên câu hỏi

Những câu hỏi sau không đồng nhất:

| Yêu cầu | Thông tin tối thiểu cần trả |
|---|---|
| n có nguyên tố không? | Một giá trị có/không |
| Tìm một ước không tầm thường của n | Một d thỏa \(1<d<n\), \(d\mid n\) |
| Phân tích n hoàn toàn | Mọi thừa số nguyên tố và số mũ |
| Liệt kê nguyên tố trong [L,R] | Từng số nguyên tố thuộc đoạn |
| Đếm nguyên tố trong [L,R] | Một số đếm |
| Tính phi(n) hoặc số ước của n | Một hàm của phân tích nguyên tố |
| Tính gcd(a,b) | Một ước chung lớn nhất |
| Tính \(a^e\bmod m\) | Một số dư |
| Đếm cặp có gcd=1 | Một tổng theo một miền cặp |

Một kiểm tra nguyên tố nhanh chỉ chứng minh n là nguyên tố hoặc hợp số; nó không tự cung cấp phân tích thừa số hoàn toàn khi n là hợp số.

Ngược lại, nếu chỉ cần gcd, phân tích cả hai số thường là công việc thừa. Euclid tính gcd trực tiếp bằng những phép chia lấy dư.

### 2.1. Đừng giải một bài rộng hơn đầu ra

Nếu đề chỉ hỏi số ước, không cần in danh sách mọi ước. Nếu đề chỉ hỏi có tồn tại một cặp, không cần liệt kê toàn bộ cặp.

Nhưng cũng không được trả một phần khi đề cần đầy đủ. Tìm được một ước của n chưa đủ để tính phi(n) bằng công thức nguyên tố phân biệt nếu các phần còn lại chưa được phân tích hoặc xác nhận nguyên tố.

Lựa chọn dữ liệu lưu phải đi sau định nghĩa đầu ra. Một mảng cờ nguyên tố không chứa sẵn ước nguyên tố nhỏ nhất; một danh sách nguyên tố không chứa sẵn tổng tiền tố số lượng.

### 2.2. Đếm theo giá trị và đếm theo vị trí

Nếu các truy vấn đầu vào là:

~~~text
12 12 12 35
~~~

có bốn bản ghi nhưng chỉ hai giá trị khác nhau.

Có thể phân tích 12 một lần rồi tái dùng kết quả cho ba bản ghi. Đó là tránh tính lặp, không phải xóa hai bản ghi khỏi đầu ra.

Tương tự, một bài đếm cặp phần tử theo chỉ số phải giữ số lần mỗi giá trị xuất hiện. Chuyển đa tập thành tập không trùng có thể làm đổi đáp án.

## 3. Tạo một bảng ràng buộc có ý nghĩa

Trước khi chọn thuật toán, ghi các đại lượng thích hợp:

| Ký hiệu | Ý nghĩa |
|---|---|
| Q | Tổng số truy vấn hoặc số bản ghi |
| D | Số giá trị truy vấn khác nhau, nếu có thể tái dùng kết quả |
| V | Giá trị lớn nhất cần xử lý |
| B | Cận nguyên tố cơ sở, thường là \(\lfloor\sqrt V\rfloor\) |
| W | Độ dài một đoạn cần sàng, \(R-L+1\) |
| A | Tổng kích thước đầu vào, chẳng hạn tổng độ dài số dạng chuỗi |
| Z | Số đối tượng hoặc ký tự phải xuất |
| M | Giới hạn bộ nhớ của đề |

Một bài không nhất thiết dùng đủ mọi ký hiệu. Chọn những đại lượng thật sự quyết định chi phí.

### 3.1. Q lớn nhưng D nhỏ

Nếu Q rất lớn còn chỉ vài giá trị lặp lại, có thể lưu kết quả theo giá trị.

Chi phí dạng:

\[
Q\cdot T_{\text{giải một số}}
\]

có thể giảm thành:

\[
D\cdot T_{\text{giải một số}}
+
T_{\text{tra cứu và xuất Q kết quả}}.
\]

Tra cứu có thể dùng:

- Sắp xếp rồi tìm kiếm nhị phân.
- Một bảng băm với cận trung bình phù hợp.
- Một mảng đánh dấu theo giá trị khi V nhỏ.

Không coi tra cứu là miễn phí; vẫn cần đọc Q bản ghi và trả đúng số kết quả.

### 3.2. Giá trị lớn khác độ dài đoạn lớn

Đoạn:

\[
[10^{12}-999\,999,\ 10^{12}]
\]

có một triệu phần tử. Không thể dùng mảng cờ tới \(10^{12}\), nhưng có thể giữ cờ cho một triệu số của đoạn.

Sàng phân đoạn còn cần cơ sở tới \(10^6\). Cả W và \(\sqrt R\) đều quan trọng.

Đoạn [49,49] chỉ có một số nhưng vẫn cần phát hiện ước 7. Căn của W không thay thế căn của R.

### 3.3. Giới hạn tổng mạnh hơn giới hạn từng truy vấn

Nếu đề cho Q đoạn, mỗi đoạn dài không quá \(10^6\), tổng độ dài có thể tới \(Q\cdot10^6\).

Nếu đề còn bảo đảm:

\[
\sum_{i=1}^{Q}W_i\le10^6,
\]

đó là một ràng buộc mạnh hơn nhiều và có thể làm một phương pháp tuyến tính theo tổng độ dài trở nên phù hợp.

Cần đọc các dòng “tổng trên mọi ca kiểm thử”, không chỉ cận của một ca. Một sàng được dựng lại cho nhiều ca có tổng chi phí theo tổng các cận sàng, trừ khi có thể dùng chung tiền xử lý.

### 3.4. Số bit quyết định số vòng ở các thuật toán chia đôi

Với e≤\(10^{18}\), lũy thừa nhị phân có nhiều nhất 60 vòng ngoài.

Nhưng chi phí một vòng còn phụ thuộc phép nhân modulo:

- Phép nhân 64 bit có cận chứng minh vừa kiểu: chi phí hằng số theo miền máy.
- Nhân modulo bằng cộng đôi: thêm số vòng theo bit của modulus.
- Nhân ma trận: thêm chi phí theo kích thước ma trận.

Ghi “e rất lớn nhưng log nhỏ” chưa đủ nếu một phép ghép bên trong cũng lớn.

## 4. Những trường hợp biên cần tách trước khi ước lượng

### 4.1. Nguyên tố và phân tích thừa số

Theo định nghĩa trong bài:

- 0 và 1 không nguyên tố.
- Phân tích nguyên tố của 1 là tích rỗng.
- 0 không có một phân tích hữu hạn thành tích các nguyên tố.
- Với n âm, có thể tách dấu -1 rồi phân tích |n| nếu đề yêu cầu như vậy.

Không đưa 0 vào một vòng “chia cho ước nguyên tố nhỏ nhất” vì giá trị ước ở ô 0 thường là 0.

Nếu dùng trị tuyệt đối của số signed nhỏ nhất, kết quả dương có thể không vừa cùng kiểu. Ràng buộc của chương trình minh họa chỉ nhận số dương không vượt \(10^{12}\).

### 4.2. Gcd, lcm và miền 0

Euclid thường hỗ trợ gcd(a,0)=|a|. Một giao diện cần quy ước gcd(0,0) theo yêu cầu cụ thể; nhiều thư viện số học trả 0.

Lcm của một cặp có số 0 thường được định nghĩa bằng 0. Với hai số dương:

\[
\operatorname{lcm}(a,b)=\frac a{\gcd(a,b)}b.
\]

Chia trước giảm số trung gian, nhưng tích cuối vẫn cần vừa kiểu. Một công thức giảm nguy cơ tràn không phải một bảo đảm không tràn với mọi đầu vào.

### 4.3. Modulus và số mũ

- Modulus phải dương.
- Modulus 1 cho đại diện dư duy nhất là 0.
- Số mũ 0 cần phần tử đơn vị.
- Nghịch đảo modulo chỉ tồn tại khi cơ số nguyên tố cùng nhau với modulus.
- Modulus nguyên tố là một giả thiết cần được cho hoặc xác minh, không suy ra từ việc số đó lớn.

Các nhánh này thường rẻ về thời gian nhưng quyết định tính đúng. Không bỏ chúng vì phần còn lại của bài tập trung vào giới hạn lớn.

## 5. Thử chia: rẻ khi ít số, đắt khi nhân với cả lô

Để phân tích một số n dương:

1. Thử các ước d tăng dần.
2. Khi d chia n, chia hết mọi bản sao của d và ghi số mũ.
3. Dừng khi d lớn hơn căn của phần n còn lại.
4. Nếu phần còn lại lớn hơn 1, nó là nguyên tố.

Điều kiện tránh tính d² có thể tràn:

~~~cpp
d <= remaining / d
~~~

với d>0.

### 5.1. Phải giảm phần còn lại sau mỗi thừa số

Ví dụ:

\[
n=2^{20}\cdot3.
\]

Sau khi lấy hết 2, phần còn lại chỉ là 3. Không cần tiếp tục thử mọi d tới căn của n ban đầu.

Cận xấu nhất vẫn xuất hiện khi không tìm được thừa số nhỏ, như:

- Một số nguyên tố lớn.
- Một tích hai nguyên tố gần căn n.

Dữ liệu ngẫu nhiên có nhiều thừa số nhỏ có thể chạy nhanh hơn rất nhiều so với ca xấu nhất. Không dùng một nhóm số “dễ phân tích” làm bằng chứng rằng Q lần thử chia chắc chắn đủ thời gian.

### 5.2. Cận cho một số và cho nhiều số

Thử mọi d có cận:

\[
O(\sqrt n)
\]

phép thử chia cho một n.

Với D giá trị khác nhau không vượt V:

\[
O\left(\sum_{i=1}^{D}\sqrt{n_i}\right)
\]

là một cận theo dữ liệu; cận đồng đều là:

\[
O(D\sqrt V).
\]

Nếu không tái dùng các giá trị trùng, phải thay D bằng Q.

Lấy ví dụ V=\(10^{12}\), căn là \(10^6\):

- Một số: khoảng cỡ một triệu ứng viên theo cách thử mọi d.
- Hai trăm nghìn số: cận ứng viên tới \(2\cdot10^{11}\).

Một thao tác O(√V) không còn nhỏ khi lặp Q lần.

### 5.3. Chỉ thử 2 rồi các số lẻ

Sau khi loại hết 2, có thể thử 3,5,7,... Thay đổi này giảm một hệ số nhưng không đổi cận O(√n).

Không lấy một tối ưu hệ số để cứu một khối lượng công việc lớn hơn khả năng thực hiện nhiều bậc. Trước hết chọn đúng hướng tiền xử lý hoặc thuật toán; sau đó mới tối ưu các phép thử trong cùng hướng.


## 6. Sàng nguyên tố cơ sở rồi phân tích từng giá trị

Thay vì thử mọi d, tạo danh sách nguyên tố tới:

\[
B=\lfloor\sqrt V\rfloor.
\]

Khi phân tích n, chỉ thử các p trong danh sách, dừng khi:

\[
p>\frac{\text{remaining}}p.
\]

Nếu remaining>1 sau vòng lặp, nó là một thừa số nguyên tố.

### 6.1. Vì sao danh sách tới căn V là đủ?

Mọi hợp số không vượt V có một ước nguyên tố không vượt căn của nó, nên không vượt B.

Phần còn lại giảm dần trong lúc phân tích. Nếu còn hợp số khi mọi nguyên tố p≤√remaining đã được thử, sẽ tồn tại một ước nguyên tố đáng lẽ phải được phát hiện, mâu thuẫn.

Một danh sách nguyên tố cơ sở có thể tái dùng cho toàn bộ truy vấn n≤V. Không sàng lại cho từng n.

### 6.2. Cận tổng có cả tiền xử lý

Gọi \(\pi(B)\) là số nguyên tố không vượt B.

Dùng Eratosthenes để tạo danh sách, cận thường viết:

\[
O(B\log\log B)
\]

cho B đủ lớn, cùng khởi tạo và xử lý miền nhỏ.

Phân tích D giá trị có cận:

\[
O\left(
D\pi(B)+\sum_i\log(n_i+1)
\right).
\]

Phần \(\log n_i\) chặn số lần chia lấy hết các thừa số với số mũ. Các giá trị thực tế có thể dừng sớm hơn cận \(\pi(B)\).

Bộ nhớ chủ yếu:

- Cờ tới B khi tạo cơ sở.
- Danh sách nguyên tố.
- Những kết quả muốn ghi nhớ.

Với V=\(10^{12}\), B=\(10^6\). Mảng cơ sở vừa phải, nhưng Q hoặc D vẫn có thể làm số phép thử lớn.

### 6.3. Tiền xử lý nhỏ không bảo đảm phần truy vấn nhỏ

Có khoảng 78 nghìn nguyên tố không vượt một triệu. Nếu phải thử gần hết chúng cho mỗi giá trị:

- Một trăm giá trị khác nhau cần cỡ vài triệu phép thử.
- Hai trăm nghìn giá trị khác nhau có thể lên cỡ hàng chục tỷ phép thử.

Các con số này là ước lượng khối lượng công việc, không là dự đoán thời gian bằng giây. Hiệu năng phụ thuộc môi trường và việc phần còn lại giảm nhanh hay chậm.

Một sàng nhỏ tới căn V chỉ giải quyết việc chọn ứng viên chia; nó không làm Q phép phân tích biến thành một phép phân tích.

## 7. Bảng ước nguyên tố nhỏ nhất khi V vừa bộ nhớ

Đặt:

\[
spf[x]=\text{ước nguyên tố nhỏ nhất của }x
\qquad(x\ge2).
\]

Có thể xây bằng sàng tuyến tính trong O(V), bộ nhớ O(V).

Sau đó phân tích một x bằng cách liên tục đọc spf[x] rồi chia. Số lần chia có cận O(log x), vì mỗi thừa số ít nhất 2.

Chi phí toàn lô:

\[
\boxed{
O\left(V+\sum_{i=1}^{D}\log(n_i+1)\right)
}
\]

ngoài khâu đọc, khử trùng và xuất kết quả.

### 7.1. Khi nào khoản O(V) đáng trả?

Ví dụ:

\[
Q=200\,000,\qquad V=10^6.
\]

Một mảng spf một triệu ô thường khả thi. Sau một lần tiền xử lý, các truy vấn không còn phải thử chia qua danh sách nguyên tố.

Nếu chỉ có một truy vấn x=97 còn V được đề cho là \(10^6\), sàng toàn cận đề có thể làm rất nhiều việc không cần thiết. Dùng giá trị thật lớn nhất của lô có thể giảm miền tiền xử lý, nếu được đọc trước toàn bộ truy vấn.

Không phải mọi đề đều cho phép biết tương lai. Khi các truy vấn phải trả ngay hoặc phụ thuộc đầu ra trước, cần chọn một chiến lược online phù hợp.

### 7.2. Bộ nhớ phải được tính bằng byte

Nếu int chiếm 4 byte, chỉ riêng spf có:

\[
4(V+1)
\]

byte.

Với V=\(5\cdot10^6\), khoảng 20 triệu byte, chưa tính danh sách nguyên tố, đầu vào và các kết quả đã lưu.

Với V=\(10^{12}\), con số tương ứng khoảng \(4\cdot10^{12}\) byte. Một cận O(V) không trở nên khả thi chỉ vì thuật toán có chữ “tuyến tính”.

Mảng cờ một byte hoặc một bit nhỏ hơn spf, nhưng không tự lưu thông tin ước nhỏ nhất. Không đổi loại dữ liệu mà giữ nguyên kỳ vọng về truy vấn phân tích.

### 7.3. Sàng nguyên tố và sàng spf phục vụ đầu ra khác nhau

Nếu chỉ cần kiểm nguyên tố cho mọi x≤V:

- Eratosthenes với cờ thường đơn giản và gọn.
- Không bắt buộc xây spf.

Nếu cần factorize hàng loạt:

- Spf có giá trị vì trả được thừa số để chia ngay.
- Cờ chỉ trả có/không; với hợp số vẫn cần tìm ước.

Nếu cần phi,mu cho mọi số:

- Có thể tính trực tiếp các bảng đó bằng sàng thích hợp.
- Không nhất thiết giữ toàn bộ factorization của từng số, vì tổng dữ liệu có thể lớn hơn những đại lượng đầu ra cần dùng.

## 8. Sàng phân đoạn khi miền xa nhưng hẹp

Cần nguyên tố trong [L,R], độ dài W=R-L+1.

Tạo nguyên tố cơ sở tới:

\[
B=\lfloor\sqrt R\rfloor,
\]

giữ cờ cho W số, rồi với từng p cơ sở đánh dấu các bội bắt đầu ở:

\[
\max\left(
p^2,\left\lceil\frac Lp\right\rceil p
\right).
\]

Không đánh dấu chính p là hợp số nếu nó nằm trong đoạn. Xử lý 0 và 1 riêng theo giá trị thật.

### 8.1. Cận của một đoạn sau khi đã có cơ sở

Mỗi p có nhiều nhất W/p+1 bội trong đoạn. Do đó phần đánh dấu và quét cờ có cận:

\[
O\left(
W+\pi(B)+W\sum_{p\le B}\frac1p
\right).
\]

Với B đủ lớn, có thể viết:

\[
O(W(1+\log\log B)+\pi(B)).
\]

Phần \(\pi(B)\) thể hiện việc vẫn duyệt các nguyên tố cơ sở dù một số không có bội trong đoạn.

Cộng thêm thời gian tạo cơ sở nếu chưa có. Bộ nhớ theo cờ đoạn và cơ sở là O(W+B), ngoài danh sách kết quả.

### 8.2. Nhiều đoạn rời nhau

Nếu có nhiều đoạn với cùng cận R tối đa, tạo basePrimes một lần.

Nhưng phần duyệt cơ sở vẫn xảy ra cho mỗi đoạn hoặc mỗi khối. Với hàng trăm nghìn đoạn chỉ dài một hoặc hai số, khoản:

\[
Q\pi(B)
\]

có thể lớn dù tổng W nhỏ.

Khi đó cần đánh giá một kiểm tra nguyên tố cho từng số, gộp những đoạn chồng nhau hoặc một cách tổ chức khác nếu bài cho phép.

Không giả định sàng phân đoạn luôn thắng kiểm tra từng số chỉ vì cả hai đều làm việc với đầu mút lớn.

### 8.3. Tái dùng miền chồng nhau

Nếu chỉ cần trả cờ hoặc đếm trên các đoạn có nhiều phần chồng, có thể:

1. Thu thập các vùng cần xử lý.
2. Gộp những vùng thích hợp.
3. Sàng mỗi vùng gộp một lần.
4. Trả kết quả cho các truy vấn ban đầu.

Việc gộp làm tăng độ dài vùng nếu nối các đoạn cách xa nhau. Cần cân bằng chi phí sàng các khoảng trống với chi phí duyệt cơ sở nhiều lần.

Không nhất thiết gộp mọi đoạn thành [min L,max R]; một khoảng trống rất lớn có thể phá toàn bộ lợi ích của miền hẹp.

## 9. Khi giá trị vượt khả năng sàng tới căn

Nếu V gần \(10^{18}\), căn V gần \(10^9\). Tạo mọi nguyên tố cơ sở tới đó có thể không phù hợp giới hạn thời gian và bộ nhớ.

Cần xét lại yêu cầu:

### 9.1. Chỉ kiểm tra nguyên tố

Có các kiểm tra như Miller–Rabin, dùng lũy thừa modulo thay cho thử mọi ước tới căn.

Khi dùng trên một miền hữu hạn như số nguyên 64 bit:

- Chọn phiên bản và bộ cơ sở được chứng minh đủ cho miền đó nếu cần kết quả xác định.
- Một bộ cơ sở đủ cho miền nhỏ hơn không tự đủ cho miền lớn hơn.
- Nếu chọn cơ sở ngẫu nhiên, lời giải có tính xác suất và cần hiểu bảo đảm tương ứng.
- Nhân modulo phải an toàn khi modulus lớn.

Không dùng một phép thử Fermat với một cơ sở rồi kết luận chắc chắn nguyên tố. Có hợp số vượt qua phép kiểm kiểu đó.

### 9.2. Cần phân tích hoàn toàn

Một kiểm tra nguyên tố nhanh có thể kết thúc ngay với n nguyên tố. Nếu n hợp số, còn phải tìm thừa số và phân tích các phần.

Các phương pháp như Pollard rho thường được kết hợp với kiểm tra nguyên tố cho những bài phân tích số lớn. Thời gian phụ thuộc cấu trúc thừa số và quá trình tìm kiếm; không coi mỗi truy vấn là O(1) hoặc có một số vòng cố định nhỏ cho mọi đầu vào.

Cần xử lý:

- Các ước nhỏ.
- Số nguyên tố và lũy thừa nguyên tố.
- Hai thừa số lớn gần nhau.
- Tách tiếp các phần còn hợp số.
- Số học modulo không tràn.
- Cơ chế thử lại khi một lần tìm không tạo được ước hữu ích.

Bài này không đưa một cài đặt phân tích 64 bit tổng quát. Chương trình minh họa dùng miền được giới hạn đủ để hai phương pháp sàng và thử nguyên tố cơ sở có cận rõ ràng.

### 9.3. Nhận ra một hướng không đủ cũng là một kết luận cần thiết

Nếu đề có:

\[
Q=200\,000,\qquad V=10^{18},
\]

không thể chỉ viết “thử chia tới căn cho mỗi số” và dựa vào việc số mũ 18 có vẻ nhỏ.

Phải tìm thêm cấu trúc của đề, chẳng hạn:

- Chỉ hỏi nguyên tố, không cần phân tích.
- Tổng số giá trị thực sự khác nhau rất nhỏ.
- Có bảo đảm về thừa số nhỏ.
- Các số được tạo từ một miền cơ sở nhỏ.
- Cần một thuật toán phân tích lớn chuyên biệt.
- Đầu ra có thể được suy từ gcd hoặc một điều kiện khác mà không cần phân tích hoàn toàn.

Không tự bịa một bảo đảm đầu vào để làm phương pháp đã chọn đủ nhanh.

## 10. Bảng lựa chọn ban đầu

| Dạng dữ liệu | Hướng xét trước | Chi phí phải kiểm tiếp |
|---|---|---|
| Ít số vừa phải, không cần nhiều tiền xử lý | Thử chia với phần còn lại giảm dần | Tổng căn trên mọi số |
| Nhiều số, V vừa bộ nhớ, cần factorize | Spf | O(V), số byte mỗi ô |
| Nhiều số, V lớn hơn nhưng căn V còn nhỏ | Sàng nguyên tố tới căn V | D·pi(căn V) |
| Cần cờ nguyên tố cho mọi số tới V | Eratosthenes | V cờ, số truy vấn dùng lại |
| Cần nguyên tố trong đoạn xa ngắn | Sàng phân đoạn | W và căn R, số lần duyệt cơ sở |
| V rất lớn, chỉ hỏi nguyên tố | Kiểm tra nguyên tố theo miền | Số cơ sở, nhân modulo |
| V rất lớn, cần phân tích | Phương pháp tìm ước phù hợp miền lớn | Cấu trúc thừa số, thời gian biến thiên |
| Chỉ hỏi gcd | Euclid | Số truy vấn và miền kiểu |
| Nhiều truy vấn phi/mu trên miền nhỏ | Sàng hàm số học | Bảng và tổng tiền tố cần lưu |

Đây là điểm xuất phát, không phải một bảng thay thế việc đọc đề. Cùng hàng có thể dẫn tới những cách cài khác nhau theo giới hạn bộ nhớ và loại đầu ra.


## 11. Một ví dụ chọn phương pháp có hợp đồng kiểm chứng được

Thay vì viết một hàm “tự chọn thuật toán nhanh nhất” bằng các ngưỡng không có căn cứ, hãy xét một đề minh họa có hai bảo đảm đầu vào.

Cho Q số dương, mọi số không vượt \(10^{12}\). Đề bảo đảm **ít nhất một** trong hai điều kiện:

1. Giá trị thật lớn nhất V không vượt 5 000 000.
2. Số giá trị khác nhau D không vượt 200.

Ngoài ra:

\[
0\le Q\le200\,000.
\]

Cần in phân tích nguyên tố cho từng bản ghi, giữ thứ tự đầu vào.

Một chiến lược rõ ràng:

- Đọc toàn bộ lô để biết V và D.
- Nếu V≤5 000 000, xây spf tới V.
- Nếu V lớn hơn, bảo đảm còn lại cho D≤200; xây danh sách nguyên tố tới √V rồi phân tích D giá trị.
- Lưu một phân tích cho mỗi giá trị khác nhau.
- Dùng lại kết quả khi in Q bản ghi.

### 11.1. Ngưỡng 5 000 000 đến từ đâu?

Đó là một phần **hợp đồng đề minh họa**, cùng với một miền mà mảng spf có cỡ bộ nhớ kiểm soát được. Nó không được tuyên bố là điểm giao tốc độ tốt nhất trên mọi máy.

Trong một đề khác, có thể:

- Bộ nhớ chỉ đủ cho một bảng nhỏ hơn.
- Q rất nhỏ, khiến spf tới V chưa đáng xây dù V còn vừa bộ nhớ.
- Có nhiều giá trị trùng, làm thử chia D số đủ nhanh.
- Cần trả truy vấn ngay, không đọc trước được toàn bộ lô.

Vì vậy, chương trình minh họa thực hiện một lựa chọn **đủ cho các bảo đảm đã nêu**, không chứng minh nó là nhanh nhất cho mọi lô.

### 11.2. Vì sao đọc trước là hợp lệ ở đây?

Mọi truy vấn độc lập, không có yêu cầu tương tác hay hạn chót riêng cho từng dòng. Được phép giữ các giá trị rồi trả đúng thứ tự.

Nếu đề là tương tác, hoặc truy vấn tiếp theo được giải mã từ đáp án trước, không thể tự chuyển thành xử lý offline như vậy.

Ngay cả khi offline được phép, cần tính bộ nhớ lưu Q giá trị và các phân tích đã lưu. Tiền xử lý thông minh nhưng lưu quá nhiều thông tin vẫn có thể vượt giới hạn.

## 12. Chương trình C++17 phân tích thừa số theo lô

### 12.1. Định dạng đầu vào và đầu ra

Đầu vào:

- Số nguyên Q.
- Q số nguyên dương \(n_i\).

Giới hạn đúng theo mục 11:

\[
n_i\le10^{12},
\]

và V≤5 000 000 hoặc D≤200.

Với mỗi số, in:

~~~text
k p1 e1 p2 e2 ... pk ek
~~~

trong đó:

\[
n=\prod_{j=1}^{k}p_j^{e_j},
\]

các p tăng nghiêm ngặt và mọi e dương.

Với n=1, in 0 vì phân tích là tích rỗng.

Chương trình không nhận n=0 hoặc số âm. Dữ liệu hợp lệ theo đề; không dùng một biểu diễn phân tích giả cho các giá trị ngoài miền.

### 12.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <utility>
#include <vector>

using namespace std;

using int64 = long long;
using Factorization = vector<pair<int64, int>>;

constexpr int DENSE_LIMIT = 5'000'000;

long long integerSquareRoot(long long value) {
    long long low = 0;
    long long high = value;
    long long answer = 0;

    while (low <= high) {
        long long middle = low + (high - low) / 2;

        if (middle == 0 || middle <= value / middle) {
            answer = middle;
            low = middle + 1;
        } else {
            high = middle - 1;
        }
    }

    return answer;
}

vector<int> buildSmallestPrimeFactor(int limit) {
    vector<int> smallestPrime(limit + 1, 0);
    vector<int> primes;

    for (int value = 2; value <= limit; ++value) {
        if (smallestPrime[value] == 0) {
            smallestPrime[value] = value;
            primes.push_back(value);
        }

        for (int prime : primes) {
            if (
                prime > smallestPrime[value]
                || prime > limit / value
            ) {
                break;
            }

            smallestPrime[value * prime] = prime;
        }
    }

    return smallestPrime;
}

vector<int> buildPrimes(int limit) {
    vector<unsigned char> isPrime(limit + 1, 1);
    isPrime[0] = 0;

    if (limit >= 1) {
        isPrime[1] = 0;
    }

    for (int prime = 2; prime <= limit / prime; ++prime) {
        if (!isPrime[prime]) {
            continue;
        }

        for (
            long long multiple = 1LL * prime * prime;
            multiple <= limit;
            multiple += prime
        ) {
            isPrime[static_cast<int>(multiple)] = 0;
        }
    }

    vector<int> primes;

    for (int value = 2; value <= limit; ++value) {
        if (isPrime[value]) {
            primes.push_back(value);
        }
    }

    return primes;
}

Factorization factorWithSmallestPrime(
    int value,
    const vector<int>& smallestPrime
) {
    Factorization factors;

    while (value > 1) {
        int prime = smallestPrime[value];
        int exponent = 0;

        do {
            value /= prime;
            ++exponent;
        } while (value > 1 && value % prime == 0);

        factors.push_back({prime, exponent});
    }

    return factors;
}

Factorization factorWithPrimes(
    long long value,
    const vector<int>& primes
) {
    Factorization factors;

    for (int prime : primes) {
        if (prime > value / prime) {
            break;
        }

        if (value % prime != 0) {
            continue;
        }

        int exponent = 0;

        do {
            value /= prime;
            ++exponent;
        } while (value % prime == 0);

        factors.push_back({prime, exponent});
    }

    if (value > 1) {
        factors.push_back({value, 1});
    }

    return factors;
}

void printFactorization(const Factorization& factors) {
    cout << factors.size();

    for (const auto& factor : factors) {
        cout << ' ' << factor.first << ' ' << factor.second;
    }

    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;

    if (!(cin >> queryCount)) {
        return 0;
    }

    vector<long long> values(queryCount);

    for (long long& value : values) {
        cin >> value;
    }

    if (values.empty()) {
        return 0;
    }

    vector<long long> uniqueValues = values;
    sort(uniqueValues.begin(), uniqueValues.end());
    uniqueValues.erase(
        unique(uniqueValues.begin(), uniqueValues.end()),
        uniqueValues.end()
    );

    long long maximumValue = uniqueValues.back();
    vector<Factorization> answers(uniqueValues.size());

    if (maximumValue <= DENSE_LIMIT) {
        vector<int> smallestPrime =
            buildSmallestPrimeFactor(
                static_cast<int>(maximumValue)
            );

        for (size_t id = 0; id < uniqueValues.size(); ++id) {
            answers[id] = factorWithSmallestPrime(
                static_cast<int>(uniqueValues[id]),
                smallestPrime
            );
        }
    } else {
        // Bảo đảm của đề khi miền giá trị không còn nhỏ.
        assert(uniqueValues.size() <= 200);

        int root = static_cast<int>(
            integerSquareRoot(maximumValue)
        );

        vector<int> primes = buildPrimes(root);

        for (size_t id = 0; id < uniqueValues.size(); ++id) {
            answers[id] = factorWithPrimes(
                uniqueValues[id],
                primes
            );
        }
    }

    for (long long value : values) {
        size_t id = static_cast<size_t>(
            lower_bound(
                uniqueValues.begin(),
                uniqueValues.end(),
                value
            ) - uniqueValues.begin()
        );

        printFactorization(answers[id]);
    }

    return 0;
}
~~~

### 12.3. Ví dụ có giá trị trùng

Đầu vào:

~~~text
6
1 12 35 12 97 360
~~~

Đầu ra:

~~~text
0
2 2 2 3 1
2 5 1 7 1
2 2 2 3 1
1 97 1
3 2 3 3 2 5 1
~~~

Có sáu bản ghi nhưng năm giá trị khác nhau. 12 được phân tích một lần, còn kết quả vẫn được in cho cả hai bản ghi đúng vị trí.

Giá trị lớn nhất là 360, nên chương trình chỉ xây spf tới 360, không tới cận 5 000 000 trong đề.

### 12.4. Ví dụ dùng nguyên tố cơ sở

Đầu vào:

~~~text
3
1000000000000 1000000000000 1
~~~

Đầu ra:

~~~text
2 2 12 5 12
2 2 12 5 12
0
~~~

Vì:

\[
10^{12}=2^{12}5^{12}.
\]

V lớn hơn ngưỡng dense nhưng D=2, thỏa bảo đảm. Cơ sở được sàng tới \(10^6\), còn số lớn được phân tích một lần.

Đây là một giá trị có nhiều thừa số nhỏ nên dừng nhanh sau khi chia hết. Nó không đại diện cho ca xấu nhất của nhánh thử nguyên tố cơ sở; phần kiểm thử cần cả số nguyên tố lớn và tích hai nguyên tố gần căn.

### 12.5. Giới hạn kiểu số của mã

Mọi giá trị đầu vào không vượt \(10^{12}\), vừa long long.

Nhánh spf chỉ ép về int sau khi biết giá trị không vượt 5 000 000.

Nhánh cơ sở có:

\[
\lfloor\sqrt V\rfloor\le10^6,
\]

nên root và các nguyên tố cơ sở vừa int. Phần dư cuối của số cần phân tích có thể lớn hơn int, nên Factorization giữ p bằng long long.

Trong sàng:

- Kiểm prime>limit/value trước value*prime.
- Nâng kiểu trước prime².
- Khởi tạo cờ 0,1 theo kích thước có thật.

Trong factorWithPrimes, kiểm prime>value/prime dùng phần value đã giảm và không cần bình phương trong kiểu int.

### 12.6. Vai trò của assert ở nhánh miền lớn

assert ghi lại bảo đảm D≤200 khi V>DENSE_LIMIT. Đầu vào của đề được giả sử hợp lệ.

Nếu đưa một lô ngoài hợp đồng, không thể lấy việc assert bị tắt trên môi trường chấm làm bằng chứng phương pháp vẫn đủ nhanh. Bỏ assert không bỏ chi phí D·pi(√V).

Khi áp dụng khung này cho đề thật, thay các bảo đảm bằng đúng ràng buộc đã đọc. Không tự đặt D≤200 nếu đề chỉ cho Q≤200 000 và không có giới hạn số giá trị khác nhau.

## 13. Phân tích chi phí toàn lô minh họa

Gọi:

- Q là số bản ghi.
- D là số giá trị khác nhau.
- V là giá trị thật lớn nhất.
- Z là tổng số cặp (nguyên tố,số mũ) được in trên Q dòng.

### 13.1. Phần chung

Sắp xếp để khử trùng:

\[
O(Q\log(Q+1)).
\]

Tra lại ID cho từng bản ghi bằng lower_bound:

\[
O(Q\log(D+1)).
\]

Xuất dữ liệu có chi phí theo lượng đầu ra. Đếm theo số cặp:

\[
O(Q+Z),
\]

còn nếu tính từng ký tự, cần cộng số chữ số của các giá trị được in.

Các khoản này vẫn tồn tại ngay cả khi D rất nhỏ.

### 13.2. Nhánh spf

\[
O(V)
\]

tiền xử lý, rồi:

\[
O\left(\sum_{n\text{ khác nhau}}\log(n+1)\right)
\]

lần chia theo cận.

Bộ nhớ gồm:

- Hai vector Q giá trị trong giai đoạn khử trùng.
- Bảng spf.
- Danh sách nguyên tố tạm khi xây spf.
- Một kết quả cho mỗi giá trị khác nhau.
- Phần quản lý vector của từng kết quả.

Không chỉ có O(V). Nếu Q lớn, việc lưu bản ghi và kết quả cũng cần được tính.

### 13.3. Nhánh nguyên tố cơ sở

Đặt B=floor(√V). Cận phần số học là:

\[
O\left(
B\log\log B
+
D\pi(B)
+
\sum_{n\text{ khác nhau}}\log(n+1)
\right)
\]

theo cách ghi thông thường cho B đủ lớn, cộng các trường hợp biên hằng số.

Trong hợp đồng:

\[
B\le10^6,\qquad D\le200.
\]

Cận thử nguyên tố vì vậy ở cỡ khoảng vài chục triệu phép thử trở xuống, thay vì nhân với Q tới 200 000.

Không có khẳng định về một số giây cố định. Nếu giới hạn thời gian thật rất chặt, cần đo cách cài trong môi trường phù hợp hoặc chọn một thiết kế mạnh hơn.

### 13.4. Vì sao không lưu phân tích cho mọi số tới V?

Bảng spf chỉ giữ một ước ở mỗi ô, còn phân tích đầy đủ của mọi số là dữ liệu nhiều cặp và nhiều đối tượng quản lý hơn.

Chương trình chỉ lưu phân tích những giá trị được hỏi. Nó tái dùng tiền xử lý chung nhưng không tạo một đầu ra khổng lồ chưa cần đến.

Phân biệt:

- Tiền xử lý để **tìm nhanh thông tin**.
- Lưu sẵn **mọi kết quả hoàn chỉnh**.

Hai cách có chi phí bộ nhớ khác nhau dù cùng dựa trên miền V nhỏ.


## 14. Gcd và lcm: thường không cần phân tích nguyên tố

Với một cặp a,b không âm, Euclid cập nhật:

\[
(a,b)\leftarrow(b,a\bmod b)
\]

tới khi b=0.

Số bước có cận logarit theo độ lớn toán hạng trong mô hình phép chia máy.

Với Q cặp không vượt V, một cận thông thường là:

\[
O(Q(1+\log(V+1))).
\]

Một bảng spf tới V thường không cần nếu đầu ra chỉ là gcd hoặc lcm của từng cặp.

### 14.1. Khi nào phân tích có giá trị thêm?

Nếu bài hỏi:

- Số ước của gcd.
- Các nguyên tố chia chung.
- Phân bố số mũ của lcm.
- Một điều kiện theo từng nguyên tố trên nhiều số.

thì phân tích có thể là dữ liệu phù hợp.

Nhưng ngay cả khi đó, có thể tính gcd trước rồi chỉ phân tích kết quả nhỏ hơn, thay vì phân tích cả hai đầu vào. Cần xét phép toán nào thật sự làm giảm miền khó.

Ví dụ, hai số đầu vào rất lớn nhưng gcd của chúng nhỏ có thể làm phần phân tích còn lại rẻ. Tuy nhiên, không có bảo đảm gcd luôn nhỏ nếu đề không nêu.

### 14.2. Nhiều truy vấn gcd của đoạn mảng

Nếu mảng không đổi và hỏi gcd của nhiều đoạn, có thể dùng cấu trúc truy vấn đoạn, thay vì gọi Euclid trên mọi phần tử của đoạn cho từng truy vấn.

Gcd có tính kết hợp và:

\[
\gcd(x,x)=x.
\]

Do đó sparse table cho gcd có thể tiền xử lý O(N log N), bộ nhớ O(N log N), trả mỗi truy vấn bằng hai khối trong O(1) phép gcd.

Nếu mảng có cập nhật, cây phân đoạn có thể phù hợp hơn:

- Xây O(N) phép gộp.
- Cập nhật/truy vấn O(log N) phép gộp.
- Bộ nhớ O(N).

Các cận này đếm số lần gọi phép gcd; nếu phân tích chi tiết theo số bit, còn chi phí của từng lần Euclid.

Vấn đề chính đã chuyển từ “thuật toán tính gcd của một cặp” sang “tổ chức dữ liệu cho nhiều đoạn”. Đừng chỉ tối ưu hàm Euclid rồi bỏ số phần tử đang bị quét lại.

### 14.3. Lcm có thể tăng vượt giá trị đầu vào

Với a,b dương:

\[
\operatorname{lcm}(a,b)=\frac a{\gcd(a,b)}b.
\]

Chia trước, rồi kiểm:

\[
a/g\le \frac{MAX}{b}
\]

trong miền không âm nếu cần kết quả chính xác trong một kiểu có giới hạn MAX.

Lcm của nhiều số có thể vượt kiểu dù từng số nhỏ. Nếu chỉ cần biết lcm có vượt K không, có thể kiểm ngưỡng và dừng/cắt theo một quy tắc đúng mục tiêu; không cần dựng một giá trị khổng lồ rồi để tràn.

Nếu đề hỏi lcm modulo M, cũng không được lấy gcd của các phần dư thay cho gcd của các số gốc. Phép gcd không được bảo toàn bởi việc lấy modulo tùy ý.

## 15. Hàm số học: một số, mọi số và nhiều tổng

### 15.1. Phi hoặc số ước của một n

Nếu đã phân tích:

\[
n=\prod_j p_j^{e_j},
\]

có:

\[
\varphi(n)=n\prod_{p\mid n}(1-1/p),
\]

\[
\tau(n)=\prod_j(e_j+1).
\]

Với một n vừa phải, có thể phân tích một lần rồi tính. Không bắt buộc sàng phi cho mọi số tới n.

Tính phi bằng số nguyên:

~~~text
answer = n
với mỗi p phân biệt:
    answer = answer / p * (p - 1)
~~~

Phép chia trong cấu trúc này là chia hết, không phải phép chia modulo.

Nếu cần tổng các ước, công thức còn có lũy thừa và một thương hình học. Khi trả theo modulo hợp số, không tự dùng nghịch đảo của p-1 nếu nó không tồn tại.

### 15.2. Phi hoặc mu của nhiều x trong miền nhỏ

Nếu x≤V và có nhiều truy vấn, sàng phi,mu trực tiếp tới V thường phù hợp.

Mu cần kiểu có dấu vì có các giá trị -1,0,1. Phi(1)=mu(1)=1 là giá trị cơ sở cần thiết.

Không lưu toàn bộ danh sách thừa số của từng số chỉ để tính hai đại lượng có thể cập nhật trong sàng. Chọn lượng dữ liệu đủ cho đầu ra.

Nếu V lớn nhưng D nhỏ, tính từ phân tích từng giá trị rồi ghi nhớ có thể tốt hơn một bảng dày không thể cấp phát.

### 15.3. Nhiều truy vấn tổng trên miền

Nếu cần:

\[
\sum_{i=1}^{n}\varphi(i)
\]

cho nhiều n≤V, tạo bảng phi rồi thêm tổng tiền tố. Trả mỗi truy vấn O(1).

Một mảng phi chưa đủ để trả tổng O(1); thiếu prefix thì phải quét lại.

Nếu n lớn hơn nhiều khả năng giữ bảng, việc trả O(1) sau prefix không phải một lời giải khả thi. Cần một phương pháp tính tổng tiền tố theo miền lớn, hoặc khai thác tổng giới hạn của các truy vấn.

### 15.4. Gcd của mọi cặp khác gcd của từng cặp

Với hai miền [1,A],[1,B], có thể:

\[
\#\{(a,b):\gcd(a,b)=1\}
=
\sum_{d=1}^{\min(A,B)}
\mu(d)
\left\lfloor\frac Ad\right\rfloor
\left\lfloor\frac Bd\right\rfloor.
\]

Nếu cần nhiều truy vấn, dùng prefix mu và gom các đoạn d mà **cả hai thương** giữ nguyên.

Sàng tới N là O(N), nhưng số cặp ước–bội trong một phép biến đổi toàn miền có thể là O(N log N). Không gán cận của bước sàng cho cả bài.

Một bài liệt kê Q cặp đầu vào độc lập thường dùng Euclid trực tiếp; một bài đếm tất cả cặp trong miền lớn thường cần đổi thứ tự tổng. Cùng có chữ gcd nhưng cấu trúc câu hỏi khác nhau.

### 15.5. Miền giá trị nhỏ có thể thay miền số phần tử lớn

Cho M phần tử, giá trị không vượt V. Muốn đếm cặp chỉ số coprime.

Duyệt mọi cặp tốn O(M²) lần gcd. Có thể thay bằng tần suất:

\[
freq[x]=\text{số phần tử bằng }x,
\]

\[
B[d]=\sum_{d\mid x}freq[x].
\]

Nếu đếm i<j:

\[
\text{answer}
=
\sum_{d=1}^{V}\mu(d)\binom{B[d]}2.
\]

Xây các B[d] bằng các bội có chi phí O(V log V), ngoài đọc M phần tử và sàng mu.

Phương pháp phù hợp khi V nhỏ hơn nhiều so với M². Nếu V cực lớn còn M nhỏ, một bảng tới V có thể tệ hơn duyệt cặp hoặc khai thác các ước xuất hiện.

Đây là một mẫu lựa chọn quan trọng:

> Khi miền giá trị nhỏ, nén dữ liệu thành tần suất có thể đổi số chiều quyết định chi phí.

Nhưng vẫn giữ số lần của từng giá trị nếu đầu ra đếm theo chỉ số.

## 16. Modulo: số truy vấn và modulus dùng chung

### 16.1. Lũy thừa một lần

Với e không âm, bình phương nhị phân dùng O(log(e+1)) phép nhân modulo, cộng xử lý cơ sở hằng số.

Chọn hàm nhân theo modulus:

- m cỡ \(10^9\), các phần dư nhân bằng 64 bit có thể vừa theo cận.
- m cỡ 64 bit, có thể cần kiểu trung gian rộng hoặc nhân cộng đôi.
- Nhân cộng đôi có thêm chi phí theo số bit của m.

Không dùng hàm pow số thực để trả một lũy thừa modulo chính xác.

### 16.2. Nhiều số mũ cùng cơ số và modulus

Nếu cùng a,m, có thể giữ các khối:

\[
P[k]=a^{2^k}\bmod m.
\]

Tiền xử lý B khối, với B là số bit cần có. Mỗi truy vấn e chỉ ghép những P[k] có bit tương ứng bằng 1.

Cách này bỏ việc bình phương lại a ở mọi truy vấn, nhưng vẫn cần các phép nhân tích lũy. Bộ nhớ O(B), với cùng một cặp a,m.

Nếu cơ số hoặc modulus đổi, không dùng lại bảng đó như thể nó không phụ thuộc tham số.

### 16.3. Nghịch đảo từng số hay cả bảng

Để tìm nghịch đảo a modulo m:

\[
\gcd(a,m)=1
\]

là điều kiện cần và đủ.

- Một vài truy vấn: Euclid mở rộng là một hướng trực tiếp.
- Modulus nguyên tố p, nhiều giá trị trong một miền phù hợp: có thể có công thức tiền xử lý chung.
- Nếu dùng \(a^{p-2}\), phải có p nguyên tố và a không chia hết cho p.

Một modulus cố định không tự là nguyên tố. Một bảng nghịch đảo ngắn có thể có các điều kiện phạm vi, chẳng hạn chỉ số nhỏ hơn p; không mang công thức sang các phần tử không khả nghịch.

### 16.4. Tổ hợp nhiều truy vấn

Nếu cần \(\binom nr\bmod p\) cho rất nhiều n≤N, với p nguyên tố và N<p, có thể tiền xử lý:

- factorial.
- inverseFactorial.

Sau đó trả mỗi truy vấn bằng số phép nhân hằng số.

Điều kiện N<p giúp mọi factorial được lấy nghịch đảo khác 0 modulo p. Nếu N≥p, factorial có thể bằng 0 và phép lấy nghịch đảo theo cách này không hợp lệ.

Nếu modulus hợp số, cần xử lý các thừa số không khả nghịch hoặc một thuật toán khác. Không chỉ thay p trong một công thức dành cho trường nguyên tố rồi giữ nguyên phép chia.

Ví dụ này cho thấy Q lớn tạo động lực tiền xử lý, nhưng **tính tồn tại của dữ liệu tiền xử lý** vẫn phụ thuộc giả thiết số học.

### 16.5. Nhiều phép toán cùng modulus không đổi

Khi modulus được dùng rất nhiều lần, các hằng số tiền xử lý hoặc một biểu diễn số dư chuyên biệt có thể giảm chi phí nhân.

Đây là một hướng tối ưu sau khi:

1. Thuật toán tổng đã có cận phù hợp.
2. Đã xác định phép nhân modulo là nút thắt.
3. Đã kiểm điều kiện của kỹ thuật rút gọn và môi trường kiểu số.

Không dùng một phương pháp phức tạp để cứu một thuật toán vẫn đang duyệt QV đối tượng không cần thiết. Giảm số phép toán thường tạo lợi ích lớn hơn tối ưu một phép đơn lẻ.

## 17. Online, offline và dữ liệu có cập nhật

### 17.1. Offline cho phép chọn cận thật

Nếu truy vấn độc lập và có thể đọc trước:

- Lấy giá trị lớn nhất thực tế thay vì cận tối đa của đề.
- Khử trùng những truy vấn tốn kém.
- Sắp xếp các đầu mút để quét tăng.
- Gom đoạn hoặc tái dùng cơ sở.
- Chọn cận sàng cần thiết cho mọi truy vấn một lần.

Cần tính bộ nhớ lưu truy vấn và thời gian sắp xếp. Một thiết kế offline O(Q log Q) không tự tốt hơn một cách online O(Q) khi bảng đã rất nhỏ và đủ dùng.

### 17.2. Online có thể cần một tiền xử lý cố định

Nếu phải trả ngay hoặc truy vấn sau phụ thuộc đáp án trước, có thể:

- Sàng tới cận đề nếu nó vừa.
- Dùng thuật toán giải từng số theo miền giá trị.
- Giữ cache của những giá trị đã gặp.
- Mở rộng dữ liệu theo một thiết kế được chứng minh đúng.

Không thể dùng các truy vấn chưa được biết để quyết định tiền xử lý nếu giao diện không cho phép.

### 17.3. Mở rộng một sàng cần quy tắc riêng

Giả sử đã sàng tới 100, rồi cần tới 200. Chỉ thêm các ô true rồi tiếp tục vòng p từ 101 là sai: các hợp số mới như 121 cần bị nguyên tố 11 đã nằm trong miền cũ đánh dấu.

Phải xử lý bội trong phần mới bằng các nguyên tố cần thiết, hoặc xây lại theo một chiến lược có tổng chi phí kiểm soát.

Một sàng tĩnh không tự trở thành động bằng cách resize vector.

### 17.4. Giá trị mảng thay đổi khác truy vấn trên bảng số học tĩnh

Bảng phi[x],mu[x],spf[x] chỉ phụ thuộc x, không đổi khi một phần tử của một mảng dữ liệu được cập nhật.

Nhưng những cấu trúc dựa trên freq hoặc số phần tử chia hết cho d có thể cần cập nhật. Có thể dùng các ước của giá trị cũ và mới để sửa những đại lượng liên quan, nếu công thức bài cho phép.

Cần phân biệt:

- Thông tin số học của một **giá trị**.
- Thống kê của **dữ liệu đang sống**.

Giữ một bảng phi cố định không làm một truy vấn đếm cặp động tự được trả đúng sau khi freq thay đổi.


## 18. Ước lượng công việc thay vì đoán từ độ lớn của một số

### 18.1. Viết biểu thức tổng trước khi thế số

Với mỗi hướng, viết:

\[
T_{\text{tổng}}
=
T_{\text{tiền xử lý}}
+
\sum T_{\text{truy vấn}}
+
T_{\text{tổ chức dữ liệu}}
+
T_{\text{đầu ra}}.
\]

Ví dụ phân tích theo cơ sở:

\[
T
\lesssim
T_{\text{sàng}}(\sqrt V)
+
D\pi(\sqrt V)
+
Q\log(D+1)
+
Z.
\]

Ví dụ theo spf:

\[
T
\lesssim
V
+
\sum_{n\text{ khác nhau}}\log(n+1)
+
Q\log(D+1)
+
Z.
\]

Đây là cận theo số thao tác trừu tượng. Hệ số của phép chia nguyên khác phép ghi cờ, và mỗi cấu trúc có các chi phí bộ nhớ khác nhau.

Viết biểu thức trước giúp nhìn ra biến nào đang làm hướng giải không phù hợp. Nếu D·pi(√V) quá lớn, chỉ làm sàng cơ sở nhanh hơn một chút không loại được tích đó.

### 18.2. Điểm giao phụ thuộc chi phí và dữ liệu

Nếu so hai cách trên, điểm giao phụ thuộc:

- V và √V.
- D chứ không chỉ Q, nếu có cache.
- Bao nhiêu nguyên tố thật sự phải thử trước khi phần còn lại nhỏ đi.
- Chi phí khởi tạo/duyệt bảng.
- Bộ nhớ và cách bố trí dữ liệu.
- Các thao tác phụ để tìm lại kết quả.

Không có một ngưỡng Q duy nhất áp dụng cho mọi V. Với V=1000, sàng toàn miền rất rẻ. Với V=\(10^{12}\), sàng toàn miền không phải một lựa chọn dù Q lớn.

Ngưỡng chia nhánh nên xuất phát từ giới hạn đề, cận chi phí và môi trường có thật. Nếu đo hiệu năng để chọn một hằng số, giữ rõ miền nào đã được đo và không dùng nó thay cho chứng minh đúng.

### 18.3. Dữ liệu dễ và dữ liệu xấu

Phân tích n có thừa số 2 với số mũ lớn có thể giảm n nhanh. Một số nguyên tố lớn có thể buộc thử toàn bộ danh sách tới căn.

Tương tự:

- Các truy vấn trùng làm cache có lợi.
- Các truy vấn đều khác nhau làm D gần Q.
- Các đoạn sát nhau có thể được gộp.
- Các đoạn rời xa có thể không gộp được.
- Giá trị lớn nhất thực tế nhỏ làm tiền xử lý giảm.
- Một phần tử lớn lẻ loi có thể đẩy V của cả lô lên cao.

Một bài chọn theo V cần chú ý trường hợp cuối. Nếu lô có rất nhiều số nhỏ và vài số lớn, có thể xử lý hai nhóm khác nhau khi điều kiện đề và cách tổ chức cho phép.

Chương trình minh họa chọn một nhánh cho toàn lô theo hợp đồng đơn giản. Nó không khai thác mọi khả năng tối ưu của dữ liệu hỗn hợp.

### 18.4. Cân nhắc một thiết kế lai

Ví dụ, có nhiều số không vượt một cận nhỏ B0 và chỉ vài số lớn hơn:

1. Sàng spf tới B0 cho nhóm nhỏ.
2. Tách và khử trùng nhóm lớn.
3. Dùng nguyên tố cơ sở hoặc phương pháp lớn phù hợp cho nhóm đó.
4. Ghép lại đầu ra theo ID.

Thiết kế lai có thể hữu ích, nhưng cần tính đồng thời cả hai tiền xử lý và bộ nhớ. Không mặc định dùng hai thuật toán luôn tốt hơn một thuật toán chung.

Nếu chỉ vài số vượt cận, một thiết kế lai tránh để giá trị lớn nhất duy nhất quyết định bảng của toàn bộ lô. Nếu các số phân bố đều ở miền lớn, lợi ích có thể không còn.

## 19. Bộ nhớ và đầu ra là các ràng buộc của thuật toán

### 19.1. Tính theo số byte của các trường

Một thiết kế có:

- Spf int[V+1].
- Phi int[V+1].
- Mu int[V+1].
- Hai prefix long long[V+1].

nếu int 4 byte, long long 8 byte, riêng các mảng cần khoảng:

\[
(3\cdot4+2\cdot8)(V+1)=28(V+1)
\]

byte.

“Đều là O(V)” chưa cho thấy hệ số 28 byte mỗi giá trị, chưa gồm primes, đầu vào và kết quả.

Nếu chỉ cần kiểm nguyên tố, một bảng cờ có thể gọn hơn rất nhiều. Nếu cần tất cả các trường trên, phải có bộ nhớ tương ứng hoặc một cách tổ chức khác.

### 19.2. Tính theo đỉnh dùng bộ nhớ, không chỉ dữ liệu cuối

Trong lúc tiền xử lý, có thể cùng giữ:

- Bảng cờ.
- Bảng spf.
- Danh sách nguyên tố.
- Dữ liệu truy vấn.
- Các bản sao để sắp xếp.
- Mảng tạm.

Một hàm trả danh sách nguyên tố có thể hủy cờ trước bước sau, giúp giảm bộ nhớ đồng thời. Nhưng trong chính hàm, cờ và danh sách kết quả vẫn có lúc cùng tồn tại.

Khi sắp xếp/khử trùng, một vector được erase bớt phần tử không nhất thiết trả lại toàn bộ dung lượng đã cấp phát. Đánh giá theo capacity và vòng đời thật khi giới hạn sát.

### 19.3. Lưu kết quả cache không chỉ là số thừa số

Một vector nhỏ cho mỗi giá trị khác nhau có chi phí quản lý đối tượng, ngoài dữ liệu cặp nguyên tố–số mũ.

Với D rất lớn và mỗi phân tích rất ngắn, phần quản lý có thể đáng kể. Có thể cân nhắc:

- Một mảng phẳng chứa các cặp và hai biên cho mỗi ID.
- Chỉ lưu các đại lượng đầu ra cần như tau,phi.
- Xử lý theo nhóm giá trị rồi giữ đầu ra gọn.
- Không cache nếu lời giải trực tiếp đã rẻ và việc cache làm tăng bộ nhớ không cần thiết.

Mọi thay đổi phải giữ đúng việc trả kết quả cho từng bản ghi.

### 19.4. Không thể xuất nhiều dữ liệu trong thời gian nhỏ hơn chính nó

Nếu đề yêu cầu liệt kê nguyên tố hoặc mọi ước, thời gian ít nhất tỷ lệ với lượng đầu ra.

Một truy vấn đếm có thể trả một số sau prefix. Truy vấn liệt kê cùng miền vẫn phải đi qua các phần tử được in.

Nếu số ước là:

\[
\tau(n)=\prod_j(e_j+1),
\]

dựng mọi ước cần công việc theo tau(n), không chỉ theo số cặp thừa số khác nhau. Muốn sắp danh sách ước có thể còn thêm chi phí sắp xếp.

Đọc đề để biết thật sự cần danh sách hay chỉ một thống kê. Tránh tạo mọi đối tượng chỉ để cuối cùng in số lượng có công thức ngắn.

## 20. Những lựa chọn dễ dẫn tới sai hoặc quá giới hạn

### 20.1. Chỉ nhìn giá trị lớn nhất

V nhỏ chưa đủ để quyết định xây mọi bảng; Q nhỏ có thể không cần.

V lớn chưa đủ để kết luận bài khó; D rất nhỏ, miền hẹp hoặc gcd trước đó có thể làm công việc còn lại ít hơn.

Giữ cả số truy vấn, số giá trị khác nhau và cấu trúc miền trong lập luận.

### 20.2. Chỉ nhìn số truy vấn

Q=\(10^5\) không tự buộc dùng sàng tới V nếu V=\(10^{18}\).

Cần một hướng phù hợp giá trị lớn hoặc thêm cấu trúc thật sự được đề cho. Không cấp mảng bất khả thi chỉ để đạt chi phí truy vấn nhỏ trên giấy.

### 20.3. Cache mà không tính D

Nếu mọi số đều khác nhau, cache không giảm số lần giải. Nó có thể chỉ thêm tra cứu và lưu trữ.

Chương trình minh họa vẫn có lợi về tính rõ ràng của hai bảo đảm, nhưng một bài khác cần đánh giá số lượng giá trị khác nhau thực tế hoặc cận của nó.

### 20.4. Bảng cờ thay cho bảng ước

Cờ composite cho biết một số không nguyên tố. Nó không cho biết phải chia cho số nào.

Nếu cần phân tích nhanh, xây đúng spf hoặc một cấu trúc cung cấp ước. Không gọi một vòng thử chia sau mỗi lần gặp composite rồi tiếp tục công bố truy vấn O(log n) như thể đã có spf.

### 20.5. Kiểm tra nguyên tố thay cho phân tích

Miller–Rabin hoặc một phép kiểm nguyên tố khác không trả đầy đủ các thừa số khi kết luận hợp số.

Một công thức phi,mu hoặc số ước cần thông tin phân tích phù hợp. Không xem phần còn lại là nguyên tố chỉ vì không tìm thấy ước trong một danh sách cơ sở bị cắt ngắn.

### 20.6. Dùng căn của độ dài đoạn

Sàng đoạn [L,R] cần cơ sở theo √R, không theo √(R-L+1).

W quyết định số cờ, còn R quyết định cận ước nhỏ có thể cần. Hai đại lượng đảm nhận hai vai trò khác nhau.

### 20.7. Giữ cận một truy vấn khi phân tích cả lô

Một factorize O(√V) được gọi D lần có cận D√V, không còn chỉ O(√V).

Một tiền xử lý O(V) trong vòng Q truy vấn có thể thành O(QV).

Một truy vấn min trên một bảng không được xây lại có thể rất rẻ; dựng lại toàn bộ bảng mỗi lần là một thuật toán khác.

### 20.8. Giảm số mũ sai để làm thời gian có vẻ nhỏ

Lũy thừa nhị phân đã theo số bit của e. Không lấy e modulo phi(m) nếu cơ số không thỏa điều kiện.

Tối ưu chỉ hợp lệ khi giữ đúng bài toán. Một thuật toán nhanh hơn nhờ bỏ mất các nghiệm hoặc thay sai số mũ không phải một lời giải được chấp nhận.

### 20.9. Đổi kiểu chỉ ở biến nhận

Nếu các toán hạng int nhân nhau trước, gán kết quả sang long long sau đó không sửa được tràn.

Cần nâng kiểu ở toán hạng và kiểm cả phép cộng, lcm, bình phương, tổng cặp hoặc số ước được dựng.

Một phương pháp có cận thời gian đúng vẫn thất bại nếu mỗi phép toán không biểu diễn đúng giá trị toán học.

### 20.10. Dùng dữ liệu ngẫu nhiên để khẳng định cận xấu nhất

Những số ngẫu nhiên thường có nhiều cơ hội gặp ước nhỏ. Chúng không thay được các ca số nguyên tố lớn hoặc tích hai nguyên tố gần căn khi đánh giá factorize.

Các truy vấn ngẫu nhiên cũng có thể không tạo giá trị trùng, không chạm biên và không kiểm hết số bit.

Dữ liệu đo hiệu năng phải phản ánh cấu trúc gây công việc nhiều nhất cho hướng đang dùng.

## 21. Kiểm thử chương trình phân tích theo lô

### 21.1. Đúng một và không có truy vấn

- Q=0: không in dòng kết quả nào.
- Một giá trị 1: in 0.
- Nhiều giá trị 1: in đúng Q dòng 0.
- Một số nguyên tố nhỏ: một cặp có số mũ 1.
- Một lũy thừa nguyên tố: một cặp có số mũ lớn hơn 1.

Những ca này kiểm tích rỗng, vector kết quả rỗng và việc không truy cập giá trị lớn nhất khi lô rỗng.

### 21.2. Giá trị trùng và thứ tự đầu ra

Thử một lô như:

~~~text
360 7 360 1 12 7
~~~

Các kết quả của 360 phải giống nhau, của 7 phải giống nhau, nhưng vẫn xuất theo thứ tự ban đầu.

Nếu in theo thứ tự uniqueValues đã sắp xếp, phân tích từng số có thể đúng mà toàn bộ đầu ra sai.

### 21.3. Hai phía của ngưỡng nhánh

Dùng những lô có:

- Giá trị lớn nhất ngay dưới 5 000 000.
- Giá trị lớn nhất đúng 5 000 000.
- Giá trị lớn nhất ngay trên 5 000 000, với D nhỏ theo hợp đồng.
- Một giá trị lớn và rất nhiều bản ghi trùng của nó.

Không cần hai nhánh trả danh sách nội dung khác nhau; chúng phải tuân cùng một định dạng phân tích.

Trong miền mà cả hai phương pháp đều đủ dữ liệu, có thể tính cùng một số bằng cả spf và nguyên tố cơ sở rồi đối chiếu toàn bộ danh sách cặp.

### 21.4. Các cấu trúc phân tích khác nhau

Cần có:

- Số nguyên tố.
- Bình phương nguyên tố.
- Lũy thừa 2.
- Tích nhiều nguyên tố khác nhau.
- Tích hai nguyên tố gần nhau.
- Một số có ước nhỏ nhưng phần dư cuối là một nguyên tố lớn.
- Giá trị 1.
- Nhiều lần lặp của cùng một số.

Dùng các nguyên tố đã được xác nhận từ sàng nhỏ để tạo tích kiểm thử. Khi nhân p·q hoặc dựng p^e, dùng kiểu đủ lớn và chặn để còn trong miền đầu vào.

Không tạo dữ liệu kiểm đã tràn rồi dùng kết quả đó làm một số “có phân tích biết trước”.

### 21.5. Ca hiệu năng cho nhánh cơ sở

Một giá trị \(10^{12}=2^{12}5^{12}\) giảm nhanh và không gây nhiều phép thử cơ sở.

Để kiểm khối lượng xấu hơn, dùng:

- Các số nguyên tố lớn đã được xác nhận bằng một phương pháp độc lập.
- Các tích hai nguyên tố p,q gần căn V, đều không có ước nhỏ.
- D giá trị khác nhau đạt cận của nhánh.

Cũng đo một lô Q lớn nhưng D nhỏ để biết phần đọc/tra lại/xuất có trở thành chi phí chính không.

Nếu chỉ so thời gian trên Q bản sao của cùng một số, kết quả có thể chỉ chứng minh cache hoạt động, chưa kiểm phần phân tích D số khó.

### 21.6. Xác minh phân tích trả về

Với mỗi bản ghi n:

1. Các p phải tăng nghiêm ngặt.
2. Mỗi p phải nguyên tố.
3. Mọi e phải dương.
4. Tích các p^e phải bằng n.
5. Với n=1, danh sách phải rỗng.

Nhân lại trong kiểu đủ rộng hoặc kiểm giới hạn trước mỗi phép nhân. Với n≤\(10^{12}\), một chuỗi nhân đúng có tích không vượt n; nhưng dữ liệu trả sai có thể tạo tích vượt kiểu nếu bộ kiểm không phòng ngừa.

Chỉ kiểm tích bằng n chưa đủ: cặp (4,1),(3,1) nhân được 12 nhưng 4 không nguyên tố; hai cặp (2,1),(2,1) nhân được 4 nhưng chưa gộp số mũ theo định dạng.

### 21.7. Đối chứng bằng thử chia trên miền nhỏ

Với các n nhỏ, dùng một hàm thử mọi ước từ 2 trên phần dư để tạo factorization tham chiếu.

So toàn bộ danh sách cặp với:

- Factorize dùng spf.
- Factorize dùng danh sách nguyên tố cơ sở.

Cách tham chiếu không dùng lại bảng spf, nên giúp phát hiện lỗi sàng hoặc đọc bảng.

Không dùng phép thử chia trực tiếp đó để kiểm hàng nghìn số khó gần \(10^{12}\) rồi quy thời gian của bộ kiểm cho chương trình chính.

### 21.8. Đối chứng lựa chọn nhánh

Nếu phần số học từng nhánh đều đúng nhưng lô tổng sai, kiểm:

- V có thật sự là giá trị lớn nhất?
- uniqueValues đã khử trùng đúng?
- ID từ lower_bound có trỏ đúng phần tử bằng value?
- Danh sách nguyên tố có đủ tới floor(√V)?
- Nhánh spf có ép kiểu trước khi xác nhận miền không?
- Các kết quả cache có còn thời gian sống khi in không?

Phần lựa chọn và ánh xạ dữ liệu cũng cần được kiểm, không chỉ hàm factorize.


## 22. Đọc phản hồi từ hệ thống chấm

### 22.1. Wrong Answer dù từng số nhỏ có vẻ đúng

Kiểm các giả thiết đã dùng để chọn phương pháp:

- Danh sách nguyên tố cơ sở có đủ tới căn của giá trị lớn nhất không?
- Một phần dư chưa phân tích có bị nhận nhầm là nguyên tố không?
- Truy vấn trùng có bị bỏ khỏi đầu ra thay vì chỉ tái dùng kết quả không?
- Các bản ghi có bị in theo thứ tự đã sắp xếp không?
- Giá trị 1 có bị in như một thừa số nguyên tố không?
- Miền số thật có vượt kiểu đầu vào hoặc kiểu lưu thừa số không?

Một cách chọn nhánh sai có thể gọi một hàm đúng ở ngoài hợp đồng của nó. Ví dụ, factorWithSmallestPrime không hỗ trợ một giá trị vượt kích thước bảng.

### 22.2. Wrong Answer chỉ khi giá trị lớn

Kiểm p*p, phần dư, lcm, tích các thừa số và phép nhân modulo.

Trong factorWithPrimes, điều kiện p>remaining/p không tràn và dùng phần dư hiện tại. Nếu đổi thành p*p>remaining với p là int, phép bình phương có thể tràn trước khi so.

Nếu một thừa số cuối lớn hơn int, kết quả phải giữ nó trong long long theo miền \(10^{12}\). Không ép mọi p về int chỉ vì các nguyên tố cơ sở đều vừa int.

### 22.3. Time Limit Exceeded

Viết lại cận theo dữ liệu đã thất bại:

\[
Q\sqrt V,\quad
D\pi(\sqrt V),\quad
QV,\quad
\sum W_i,\quad
Q\pi(\sqrt{R_{\max}}).
\]

Xác định tích hoặc tổng nào đang quá lớn.

Các hướng sửa phụ thuộc nguyên nhân:

- Nhiều giá trị trùng: ghi nhớ theo giá trị nếu được phép.
- Nhiều số trong miền nhỏ: tiền xử lý spf hoặc bảng hàm số học.
- Nhiều truy vấn cùng miền: dựng cấu trúc một lần.
- Đoạn ngắn ở cao: xét phân đoạn nhưng tính cả cơ sở.
- Giá trị rất lớn: chọn phương pháp cho miền lớn, không chỉ giảm hệ số của thử chia.
- Đầu ra lớn: kiểm có đang tạo dữ liệu thừa ngoài yêu cầu không.

Không áp cùng một “tối ưu” cho mọi TLE. Nếu giới hạn không cho D nhỏ, một cache không giảm cận xấu nhất D gần Q.

### 22.4. Memory Limit Exceeded

Tính mức dùng đồng thời theo byte:

- Bảng dày theo V.
- Các bản sao truy vấn.
- Danh sách nguyên tố.
- Các vector kết quả.
- Những bảng phụ chưa cần cho đầu ra.

Nếu V quá lớn, thay int bằng byte chỉ giảm một hệ số, chưa làm một bảng hàng nghìn tỷ ô trở nên khả thi.

Nếu V vừa nhưng Q,D lớn, tối ưu cách lưu truy vấn/kết quả có thể có ý nghĩa. Không chỉ nhìn bảng tiền xử lý mà bỏ phần dữ liệu theo số bản ghi.

### 22.5. Runtime Error

Kiểm:

- Q=0 nhưng vẫn dùng uniqueValues.back().
- Số 0 ngoài hợp đồng bị đưa vào phân tích spf.
- N+1 bị cấp nhầm thành N.
- Root hoặc giá trị truy vấn bị ép xuống một kiểu không đủ.
- Chia cho 0 trong một công thức căn, modulo hoặc nghịch đảo.
- Bộ nhớ cấp phát vượt khả năng trước khi thuật toán bắt đầu.

Một assert được bật có thể báo rõ vi phạm. Khi assert bị tắt, điều kiện toán học và ràng buộc đầu vào vẫn phải được thỏa; bỏ dòng kiểm không tạo thêm khả năng cho thuật toán.

## 23. Bài tập tự thực hành

### 23.1. Đề bài

**Bài 1 — Cùng giá trị lớn nhất, khác số giá trị cần giải.**

Cả ba lô đều có Q=200 000 và V không vượt \(10^{12}\):

1. Mọi giá trị đều không vượt \(10^6\).
2. Có đúng 10 giá trị khác nhau, lặp lại nhiều lần.
3. Có 200 000 giá trị khác nhau, nhiều giá trị là số nguyên tố lớn hoặc tích hai nguyên tố gần căn.

Với mỗi lô:

- Nêu một hướng cần xét.
- Viết cận tiền xử lý và phần truy vấn.
- Cho biết chương trình minh họa có cam kết hỗ trợ lô đó không.
- Chỉ ra dữ liệu nào được dùng lại.

**Bài 2 — Nhìn tổng số phép thử.**

Giả sử đã có một danh sách gồm đúng 78 498 nguyên tố không vượt \(10^6\).

Một phương pháp thử tối đa toàn bộ danh sách cho mỗi giá trị khác nhau.

1. Cận số ứng viên thử với D=200 là bao nhiêu?
2. Với D=200 000 là bao nhiêu?
3. Nếu Q=200 000 nhưng D=5, số lần phân tích có thể giảm xuống bao nhiêu?
4. Có thể kết luận chính xác thời gian bằng giây chỉ từ các phép nhân trên không?
5. Vì sao số \(10^{12}\) không phải một ca khó tiêu biểu cho phép thử cơ sở?

**Bài 3 — Bộ nhớ bảng dày.**

Giả sử mỗi int chiếm 4 byte.

1. Bảng spf[0..5 000 000] cần bao nhiêu byte cho dữ liệu ô?
2. Bảng spf[0..\(10^{12}\)] cần bao nhiêu byte?
3. Con số ở câu 1 có phải bộ nhớ tối đa của chương trình theo lô không?
4. Nếu thay spf bằng một cờ một byte, có giữ được phép phân tích O(log n) bằng cách đọc một ước ở mỗi bước không?
5. Nếu chỉ cần isPrime cho miền nhỏ, dữ liệu nào có thể bỏ?

**Bài 4 — Đầu mút và độ dài đoạn.**

Cần liệt kê nguyên tố trong:

\[
[10^{12}-999\,999,\ 10^{12}].
\]

1. Độ dài đoạn là bao nhiêu?
2. Cận nguyên tố cơ sở cần tới đâu?
3. Vì sao không sàng cơ sở chỉ tới căn của độ dài đoạn?
4. Nếu có 100 000 truy vấn một điểm gần cùng độ lớn, chi phí nào của sàng phân đoạn có thể trở thành lớn?
5. Nếu nhiều đoạn chồng nhau, có thể xem xét cách tổ chức nào?

**Bài 5 — Không cần phân tích mọi thứ.**

Chọn hướng cần xét và nêu lý do:

1. Q cặp số lớn, chỉ hỏi gcd của từng cặp.
2. Một n đã có phân tích nguyên tố, hỏi phi(n).
3. Nhiều truy vấn phi(x), mọi x≤\(10^6\).
4. Nhiều truy vấn tổng phi từ 1 tới x, mọi x≤\(10^6\).
5. M phần tử rất nhiều nhưng mọi giá trị≤\(10^5\), hỏi số cặp chỉ số i<j có gcd=1.
6. Chỉ kiểm một số 64 bit có nguyên tố hay không.

**Bài 6 — Thông tin dùng chung và điều kiện số học.**

Đánh giá các phát biểu:

1. Một bảng \(a^{2^k}\bmod m\) có thể dùng lại khi m đổi.
2. Có thể dùng factorial và inverseFactorial modulo một số bất kỳ mà không kiểm nghịch đảo.
3. Khi p nguyên tố, công thức factorial/inverseFactorial đơn giản cần kiểm cận N<p.
4. Một bảng cờ nguyên tố tới V tự chứa spf cho mọi hợp số.
5. Một phép kiểm nguyên tố có thể thay mọi thuật toán phân tích hoàn toàn.
6. Cache kết quả theo giá trị có thể giảm tính lặp mà vẫn phải in Q dòng.
7. Đọc trước truy vấn luôn hợp lệ, kể cả bài tương tác.
8. Thay mọi int bằng long long giải quyết được một bảng tới V quá lớn.

### 23.2. Gợi ý

- Bài 1: điều kiện của chương trình là V≤5 000 000 hoặc D≤200.
- Bài 2: phân biệt Q với D và phép ước lượng công việc với số giây.
- Bài 3: có cả đầu 0 nên số ô là V+1.
- Bài 4: W quyết định mảng đoạn, R quyết định căn cơ sở.
- Bài 5: chọn thông tin đủ để trả đúng đầu ra.
- Bài 6: dữ liệu tiền xử lý gắn với tham số và giả thiết của nó.

### 23.3. Lời giải đối chiếu

**Bài 1.**

Lô 1 phù hợp với spf tới giá trị lớn nhất thực tế, không quá \(10^6\). Tiền xử lý O(V), phân tích D giá trị bằng tổng số lần chia O(\(\sum\log(n_i+1)\)), rồi trả Q bản ghi. Chương trình minh họa hỗ trợ qua nhánh nhỏ. Bảng spf được dùng chung.

Lô 2 có thể sàng nguyên tố tới căn V, phân tích 10 giá trị rồi tái dùng. Cận phần số học gồm \(T_{\text{sàng}}(\sqrt V)+10\pi(\sqrt V)\) và các lần chia thừa số. Chương trình hỗ trợ qua nhánh D≤200 khi V lớn. Danh sách cơ sở và 10 kết quả đều được dùng lại.

Lô 3 không thỏa bảo đảm của chương trình nếu V>5 000 000. Cận D·pi(√V) có thể rất lớn. Cần đánh giá một phương pháp miền lớn mạnh hơn, hoặc khai thác thêm cấu trúc thật sự có trong đề. Không tự suy ra D nhỏ chỉ từ Q.

Cả ba lô đều còn chi phí đọc, tổ chức dữ liệu và xuất Q kết quả; chỉ phần phân tích được giảm theo D.

**Bài 2.**

Với D=200:

\[
200\cdot78\,498=15\,699\,600.
\]

Với D=200 000:

\[
200\,000\cdot78\,498=15\,699\,600\,000.
\]

Nếu D=5, chỉ cần phân tích 5 giá trị, tương ứng cận 392 490 ứng viên theo giả thiết bài tập, ngoài các phần khác.

Không thể suy chính xác số giây: chi phí phép chia, môi trường, dừng sớm, đọc/xuất và tổ chức bộ nhớ đều có vai trò.

\(10^{12}=2^{12}5^{12}\) có các thừa số nhỏ. Phần dư giảm nhanh, nên nó không buộc thử gần hết danh sách như một số nguyên tố lớn hoặc tích hai nguyên tố gần căn.

**Bài 3.**

Số byte của bảng nhỏ:

\[
4\cdot5\,000\,001=20\,000\,004.
\]

Bảng tới \(10^{12}\):

\[
4(10^{12}+1)=4\,000\,000\,000\,004
\]

byte, vượt xa cách dùng mảng thông thường trong bài thi.

Câu 1 chỉ tính một bảng, chưa có truy vấn, danh sách nguyên tố, các bản sao sắp xếp, kết quả cache và phần quản lý đối tượng.

Cờ một byte không lưu một ước để chia, nên không tự giữ được cùng giao diện factorize theo spf. Nếu chỉ hỏi isPrime, có thể giữ cờ/danh sách cần thiết và bỏ bảng spf cùng các phân tích đầy đủ không được dùng.

**Bài 4.**

Độ dài:

\[
10^{12}-(10^{12}-999\,999)+1=1\,000\,000.
\]

Cơ sở cần tới:

\[
\lfloor\sqrt{10^{12}}\rfloor=1\,000\,000.
\]

Căn của W chỉ nói về số ô trong đoạn, không chặn ước nhỏ nhất của các giá trị cỡ \(10^{12}\).

Với nhiều truy vấn một điểm, chi phí duyệt các nguyên tố cơ sở cho mỗi đoạn có thể tạo khoản Q·pi(√R), dù tổng số cờ rất ít.

Có thể xem xét gộp các vùng chồng nhau hoặc giữ kết quả chung theo miền, nhưng không gộp qua các khoảng trống quá lớn một cách vô điều kiện.

**Bài 5.**

1. Euclid trực tiếp cho từng cặp; không cần phân tích hai số chỉ để biết gcd.
2. Dùng công thức phi từ các nguyên tố phân biệt đã có, không cần sàng toàn miền.
3. Sàng phi một lần tới cận thật cần thiết.
4. Sàng phi rồi thêm prefix, trả từng tổng O(1).
5. Dùng freq theo miền giá trị, số phần tử chia hết cho d và tổng mu với \(\binom{B[d]}2\), sau khi xác định đúng quy ước cặp và xử lý các giá trị ngoài miền dương nếu có.
6. Xét một kiểm tra nguyên tố phù hợp miền 64 bit và bảo đảm cần thiết; không mặc định xây danh sách tới căn. Phép nhân modulo phải an toàn và bộ cơ sở phải đúng miền nếu dùng một phiên bản xác định.

Mỗi hướng trả đúng thông tin được hỏi. Một nhiệm vụ khác về cùng số có thể cần thêm dữ liệu.

**Bài 6.**

1. **Sai.** Mọi khối phụ thuộc modulus.
2. **Sai.** Các mẫu số phải khả nghịch theo phương pháp đang dùng.
3. **Đúng.** Khi N≥p, factorial có thể bằng 0 modulo p và không thể lấy nghịch đảo theo công thức đó.
4. **Sai.** Cờ chỉ cung cấp có/không.
5. **Sai.** Với hợp số, còn phải tìm và phân tích các thừa số.
6. **Đúng.** Tái dùng công việc khác với bỏ bản ghi.
7. **Sai.** Cần hợp đồng cho phép offline.
8. **Sai.** Kiểu rộng tăng miền giá trị mỗi ô, thường còn làm mảng tốn hơn; nó không giảm số ô cần cấp.

## 24. Quy trình ra quyết định trong bài thi

1. Viết đúng đầu ra và quy ước của dữ liệu.
2. Ghi Q, D nếu có tái dùng, V, độ dài miền và các giới hạn tổng.
3. Tách các giá trị biên như 0,1, modulus 1 và số mũ 0.
4. Viết cận tổng của hướng trực tiếp trước khi thêm tiền xử lý.
5. Xác định những dữ liệu nào có thể dùng chung giữa các truy vấn.
6. Chọn bảng dày, cơ sở tới căn, phân đoạn hoặc phương pháp miền lớn theo cả thời gian lẫn bộ nhớ.
7. Kiểm các giả thiết số học của nghịch đảo, tính nhân và phép giảm số mũ.
8. Chứng minh mọi phép trung gian vừa kiểu hoặc dùng số học an toàn.
9. Thử ca xấu theo cấu trúc thuật toán và đối chiếu giá trị trên miền nhỏ.
10. Khi cận không phù hợp, thay cách tổ chức hoặc thuật toán trước khi chỉ tối ưu vài phép toán bên trong.

Một lựa chọn thuật toán có thể được trình bày bằng ba dòng lập luận cụ thể:

\[
\boxed{\text{cần trả thông tin gì?}}
\]

\[
\boxed{\text{công việc nào được làm một lần và dùng lại?}}
\]

\[
\boxed{\text{tổng thời gian, bộ nhớ và số trung gian có vừa giới hạn?}}
\]

Giới hạn giá trị quyết định miền số học và kích thước bảng. Số truy vấn cùng cấu trúc lặp quyết định khoản tiền xử lý có đáng trả hay không. Giữ hai phần đó trong cùng một phân tích giúp chọn lời giải có thể cài, kiểm thử và chạy trong giới hạn thực tế.
