# Đơn vị đo, thứ nguyên và kiểm tra tính nhất quán của đại lượng

Trong chương **Ngôn ngữ toán học**, bài học này trình bày cách mô tả một đại lượng bằng giá trị, đơn vị và thứ nguyên; cách đổi đơn vị; và cách kiểm tra một công thức có nhất quán về mặt thứ nguyên hay không. Đây là công cụ quan trọng khi mô hình hóa dữ liệu, phân tích thuật toán và đọc các con số đo được trong hệ thống máy tính.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Việc ghi rõ đơn vị và thứ nguyên giúp các mô hình định lượng có ý nghĩa, tránh những phép tính hợp cú pháp nhưng sai về mặt đại lượng.

Sau bài học, người học có thể:

- Phân biệt đại lượng, giá trị đo, đơn vị và thứ nguyên.
- Nhận diện các đại lượng cơ bản và thứ nguyên của một số đại lượng dẫn xuất.
- Đổi đơn vị bằng hệ số chuyển đổi phù hợp, kể cả các tiền tố thập phân và nhị phân thường gặp trong máy tính.
- Dùng quy tắc thứ nguyên để kiểm tra phép cộng, phép nhân, phép chia và tính đồng nhất của hai vế một công thức.
- Phát hiện lỗi đơn vị trong các ví dụ về tốc độ, thời gian chạy, dung lượng lưu trữ và thông lượng dữ liệu.
- Hiểu giới hạn của kiểm tra thứ nguyên: công thức nhất quán về thứ nguyên chưa chắc đã đúng về mặt toán học hoặc mô hình thực tế.

## 1. Đại lượng, giá trị đo, đơn vị và thứ nguyên

Một **đại lượng** là thuộc tính có thể được đo hoặc xác định bằng một quy ước định lượng. Ví dụ: thời gian thực thi, độ dài, khối lượng, nhiệt độ, dung lượng dữ liệu và tốc độ truyền dữ liệu.

Khi biểu diễn một phép đo, cần phân biệt bốn khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Đại lượng | Thuộc tính đang xét | Thời gian chạy của một chương trình |
| Giá trị đo | Con số biểu diễn mức độ của đại lượng theo một đơn vị | `250` |
| Đơn vị | Chuẩn dùng để biểu diễn và so sánh giá trị | mili giây (`ms`) |
| Thứ nguyên | Bản chất định lượng của đại lượng, độc lập với cách chọn đơn vị | Thời gian, ký hiệu `T` |

Vì vậy, `250 ms` và `0,25 s` là hai cách biểu diễn cùng một khoảng thời gian. Giá trị số khác nhau nhưng đại lượng và thứ nguyên không đổi.

Ta có thể viết một phép đo theo dạng:

\[
Q = q\,u,
\]

trong đó `Q` là đại lượng, `q` là giá trị số và `u` là đơn vị. Ví dụ `t = 3 s` nghĩa là đại lượng thời gian `t` có giá trị số 3 khi được biểu diễn bằng giây.

**Đơn vị và thứ nguyên không giống nhau.** Mét (`m`), kilômét (`km`) và dặm (`mi`) là các đơn vị độ dài khác nhau, nhưng đều có thứ nguyên độ dài, ký hiệu `L`. Giây (`s`), phút (`min`) và giờ (`h`) là các đơn vị thời gian khác nhau, nhưng đều có thứ nguyên thời gian `T`.

Thứ nguyên trả lời câu hỏi “đây là loại đại lượng nào?”, còn đơn vị trả lời câu hỏi “đại lượng ấy đang được biểu diễn theo chuẩn đo nào?”. Hai đại lượng có cùng thứ nguyên vẫn có thể mang ý nghĩa vật lý hoặc ngữ nghĩa khác nhau; điều này sẽ được làm rõ ở phần giới hạn của phân tích thứ nguyên.

## 2. Hệ đơn vị SI và các thứ nguyên cơ bản

Hệ đơn vị quốc tế SI xác định bảy đơn vị cơ bản. Mỗi đơn vị cơ bản tương ứng với một thứ nguyên cơ bản thường dùng trong phân tích thứ nguyên.

| Đại lượng cơ bản | Thứ nguyên ký hiệu | Đơn vị SI | Ký hiệu đơn vị |
|---|---|---|---|
| Độ dài | `L` | mét | `m` |
| Khối lượng | `M` | kilôgam | `kg` |
| Thời gian | `T` | giây | `s` |
| Cường độ dòng điện | `I` | ampe | `A` |
| Nhiệt độ nhiệt động lực học | `Θ` | kelvin | `K` |
| Lượng chất | `N` | mol | `mol` |
| Cường độ sáng | `J_v` | candela | `cd` |

Trong nhiều bài toán khoa học máy tính và cơ học cơ bản, ba thứ nguyên `L`, `M`, `T` đã đủ để mô tả các đại lượng như vận tốc, gia tốc, lực và năng lượng. Các lĩnh vực khác có thể cần thêm thứ nguyên dòng điện, nhiệt độ, lượng chất hoặc cường độ sáng.

Một thứ nguyên dẫn xuất có thể được biểu diễn bằng tích lũy thừa của các thứ nguyên cơ bản:

\[
[Q] = L^a M^b T^c I^d \Theta^e N^f J_v^g.
\]

Ký hiệu `[Q]` chỉ thứ nguyên của đại lượng `Q`; các số mũ cho biết đại lượng phụ thuộc vào từng thứ nguyên cơ bản như thế nào. Số mũ âm biểu thị thứ nguyên nằm ở mẫu trong biểu thức tích, chẳng hạn `T⁻¹` là nghịch đảo thời gian.

Các ký hiệu thứ nguyên là nhãn hình thức trong biểu thức có dấu ngoặc vuông. Vì vậy, `N` trong công thức thứ nguyên ở đây chỉ lượng chất, còn `N` viết sau giá trị lực là ký hiệu đơn vị newton; `J_v` chỉ cường độ sáng và được phân biệt với ký hiệu đơn vị joule (`J`).

### 2.1. Một số đại lượng dẫn xuất thường gặp

| Đại lượng | Quan hệ định nghĩa hoặc công thức | Thứ nguyên | Đơn vị SI |
|---|---|---|---|
| Diện tích | chiều dài × chiều dài | `L²` | `m²` |
| Thể tích | chiều dài × chiều dài × chiều dài | `L³` | `m³` |
| Vận tốc | độ dài / thời gian | `LT⁻¹` | `m/s` |
| Gia tốc | vận tốc / thời gian | `LT⁻²` | `m/s²` |
| Khối lượng riêng | khối lượng / thể tích | `ML⁻³` | `kg/m³` |
| Lực | khối lượng × gia tốc | `MLT⁻²` | newton (`N`) |
| Áp suất | lực / diện tích | `ML⁻¹T⁻²` | pascal (`Pa`) |
| Công hoặc năng lượng | lực × độ dài | `ML²T⁻²` | joule (`J`) |
| Công suất | năng lượng / thời gian | `ML²T⁻³` | watt (`W`) |
| Tần số | số chu kỳ / thời gian | `T⁻¹` | hertz (`Hz`) |

Ví dụ, từ công thức vận tốc trung bình `v = s/t`, với `s` là độ dài và `t` là thời gian, ta có:

\[
[v] = \frac{L}{T} = LT^{-1}.
\]

Gia tốc là độ biến thiên vận tốc trong một đơn vị thời gian, nên:

\[
[a] = \frac{LT^{-1}}{T} = LT^{-2}.
\]

Từ định luật `F = ma`, thứ nguyên của lực là:

\[
[F] = M \cdot LT^{-2} = MLT^{-2}.
\]

Các đơn vị dẫn xuất SI như newton, joule và watt có tên riêng, nhưng vẫn có thể phân tích thành đơn vị cơ bản: `1 N = 1 kg·m/s²`, `1 J = 1 kg·m²/s²` và `1 W = 1 kg·m²/s³`.

## 3. Đơn vị dẫn xuất và quy tắc đổi đơn vị

### 3.1. Đổi đơn vị bằng hệ số chuyển đổi

Hai đơn vị đo cùng một thứ nguyên có thể đổi qua lại bằng một hệ số chuyển đổi. Hệ số đó biểu diễn một tỉ số bằng 1, vì tử và mẫu là hai cách biểu diễn cùng một lượng.

Ví dụ:

\[
1\,\text{km} = 1000\,\text{m},
\qquad
1\,\text{h} = 3600\,\text{s}.
\]

Đổi `72 km/h` sang `m/s`:

\[
72\,\frac{\text{km}}{\text{h}}
\times \frac{1000\,\text{m}}{1\,\text{km}}
\times \frac{1\,\text{h}}{3600\,\text{s}}
= 20\,\frac{\text{m}}{\text{s}}.
\]

Đơn vị `km` và `h` triệt tiêu ở tử và mẫu, để lại `m/s`. Cách viết này giúp kiểm tra cả phép tính số lẫn đơn vị.

Một quy trình đổi đơn vị an toàn:

1. Ghi rõ giá trị ban đầu cùng đơn vị.
2. Chọn hệ số chuyển đổi sao cho đơn vị cần loại bỏ xuất hiện ở vị trí đối nghịch (tử/mẫu).
3. Nhân các hệ số và rút gọn đơn vị.
4. Kiểm tra đơn vị cuối cùng đúng với yêu cầu và giá trị số có hợp lý hay không.

Không nên chỉ thay ký hiệu đơn vị mà bỏ qua hệ số. Ví dụ, `1 km` không bằng `1 m`; khi đổi từ kilômét sang mét, giá trị số phải nhân 1000.

### 3.2. Tiền tố SI

Tiền tố SI biểu thị lũy thừa của 10. Một số tiền tố thường gặp:

| Tiền tố | Ký hiệu | Hệ số |
|---|---|---:|
| kilo | `k` | `10³` |
| mega | `M` | `10⁶` |
| giga | `G` | `10⁹` |
| tera | `T` | `10¹²` |
| milli | `m` | `10⁻³` |
| micro | `µ` | `10⁻⁶` |
| nano | `n` | `10⁻⁹` |

Chữ hoa và chữ thường có ý nghĩa khác nhau: `m` là milli, còn `M` là mega. Vì thế `MB` và `mB` không phải cùng một cách viết.

### 3.3. Byte, bit và tiền tố nhị phân

Trong hệ thống máy tính, cần phân biệt bit, byte và các bội số của byte:

- `1 byte (B) = 8 bit (b)`.
- Theo tiền tố SI thập phân, `1 kB = 1000 B`, `1 MB = 1 000 000 B`, `1 GB = 10⁹ B`.
- Theo tiền tố nhị phân, `1 KiB = 1024 B`, `1 MiB = 1 048 576 B`, `1 GiB = 2³⁰ B`.

Do đó, `1 MB` và `1 MiB` khác nhau. Khi đọc thông số ổ đĩa, bộ nhớ, kích thước tệp hoặc băng thông, cần xem nhà cung cấp đang dùng tiền tố thập phân hay nhị phân và đang đo bit hay byte.

Ví dụ, một đường truyền có tốc độ `100 Mbit/s` tương đương tối đa `12,5 MB/s` theo phép đổi đơn vị lý tưởng:

\[
100\,\frac{\text{Mbit}}{\text{s}}
\times \frac{1\,\text{byte}}{8\,\text{bit}}
= 12{,}5\,\frac{\text{MB}}{\text{s}}.
\]

Đây là giới hạn quy đổi theo đơn vị. Tốc độ tải tệp thực tế có thể thấp hơn do giao thức, độ trễ, tắc nghẽn, mã hóa và các chi phí truyền dẫn khác.

### 3.4. Nhiệt độ và phép đổi có độ lệch

Không phải mọi phép đổi đơn vị đều chỉ là nhân với một tỉ lệ. Nhiệt độ Celsius và kelvin có cùng thứ nguyên nhiệt độ, nhưng mốc gốc khác nhau:

\[
T_{K} = t_{^\circ C} + 273{,}15.
\]

Đối với **khoảng chênh lệch nhiệt độ**, độ tăng `1 °C` bằng độ tăng `1 K`. Nhưng khi đổi một giá trị nhiệt độ tuyệt đối, phải cộng độ lệch `273,15`; không thể chỉ nhân một hệ số. Đây là lý do cần phân biệt đại lượng điểm (nhiệt độ tại một trạng thái) với độ chênh lệch nhiệt độ.

## 4. Quy tắc thứ nguyên cho các phép toán

Ký hiệu `[A]` là thứ nguyên của đại lượng `A`. Các quy tắc dưới đây giúp xác định phép toán nào có ý nghĩa về mặt thứ nguyên.

### 4.1. Cộng và trừ

Chỉ có thể cộng hoặc trừ các đại lượng cùng thứ nguyên. Trước khi cộng, cần đổi chúng về cùng đơn vị hoặc một biểu diễn đơn vị thống nhất.

Ví dụ hợp lệ:

\[
2\,\text{m} + 30\,\text{cm}
= 2\,\text{m} + 0{,}3\,\text{m}
= 2{,}3\,\text{m}.
\]

Ví dụ không hợp lệ:

\[
3\,\text{m} + 4\,\text{s}.
\]

Độ dài và thời gian là hai loại đại lượng khác nhau nên không thể cộng trực tiếp. Tương tự, không thể lấy `5 MB + 2 s` để tạo ra một đại lượng có ý nghĩa.

Về thứ nguyên:

\[
[A+B] = [A] = [B]
\]

khi phép cộng được xác định. Quy tắc tương tự áp dụng cho phép trừ.

### 4.2. Nhân và chia

Khi nhân hai đại lượng, thứ nguyên được nhân với nhau; khi chia, thứ nguyên ở mẫu được trừ số mũ:

\[
[AB] = [A][B],
\qquad
\left[\frac{A}{B}\right] = \frac{[A]}{[B]}.
\]

Ví dụ, độ dài nhân với độ dài tạo thành diện tích có thứ nguyên `L²`. Dung lượng dữ liệu chia cho thời gian tạo thành tốc độ truyền dữ liệu, có thứ nguyên ngữ nghĩa là thông tin trên thời gian.

### 4.3. Lũy thừa và căn

Với số mũ không thứ nguyên `r`:

\[
[A^r] = [A]^r.
\]

Chẳng hạn, bình phương độ dài có thứ nguyên `L²`; căn bậc hai của diện tích có thứ nguyên `L` nếu đại lượng nằm trong miền cho phép.

### 4.4. Hàm mũ, logarit và lượng giác

Trong các biểu thức toán học chuẩn như `exp(x)`, `ln(x)`, `sin(x)` và `cos(x)`, đối số phải là số không thứ nguyên. Vì vậy, biểu thức `e^t` với `t` là thời gian có thứ nguyên `T` là chưa hợp lệ nếu chưa chuẩn hóa. Một dạng hợp lệ là:

\[
e^{-t/\tau},
\]

trong đó `t` và `τ` đều là thời gian, nên tỉ số `t/τ` không thứ nguyên.

Góc trong hệ SI được xem là đại lượng không thứ nguyên và đơn vị radian (`rad`) có thứ nguyên 1. Tuy nhiên, khi biểu diễn góc, vẫn nên ghi rõ `rad` hoặc độ (`°`) để người đọc biết cách diễn giải. Các hàm lượng giác trong công thức giải tích thường nhận góc theo radian.

## 5. Tính đồng nhất thứ nguyên của một phương trình

Một phương trình vật lý hoặc định lượng hợp lệ phải có hai vế cùng thứ nguyên. Quy tắc này gọi là **tính đồng nhất thứ nguyên** (dimensional homogeneity).

Nếu:

\[
A = B,
\]

thì điều kiện cần là:

\[
[A] = [B].
\]

Ví dụ, công thức quãng đường chuyển động đều:

\[
s = vt
\]

có thứ nguyên vế phải:

\[
[vt] = (LT^{-1})T = L = [s].
\]

Hai vế cùng thứ nguyên độ dài, nên công thức nhất quán về thứ nguyên.

Với công thức động năng:

\[
E_k = \frac{1}{2}mv^2,
\]

hệ số `1/2` không có thứ nguyên và:

\[
[mv^2] = M(LT^{-1})^2 = ML^2T^{-2},
\]

đúng bằng thứ nguyên năng lượng.

Ngược lại, công thức giả định `s = v + t` không nhất quán vì vế trái có thứ nguyên `L`, trong khi vế phải đang cộng một vận tốc `LT⁻¹` với một thời gian `T`. Kiểm tra thứ nguyên phát hiện được lỗi ngay cả khi các ký hiệu và phép cộng đều hợp lệ về cú pháp trong một ngôn ngữ lập trình.

## 6. Quy trình kiểm tra tính nhất quán của một công thức

Khi đọc hoặc xây dựng công thức định lượng, có thể áp dụng quy trình sau:

1. **Xác định đại lượng:** ghi ý nghĩa của từng biến, kể cả đại lượng đầu vào, đầu ra và hằng số.
2. **Ghi đơn vị:** chỉ rõ đơn vị đang dùng cho mỗi biến; không suy đoán từ tên biến.
3. **Đổi về hệ đơn vị thống nhất:** đặc biệt khi cộng, trừ hoặc so sánh các giá trị.
4. **Viết thứ nguyên:** thay mỗi biến bằng biểu thức thứ nguyên tương ứng.
5. **Kiểm tra từng phép toán:** phép cộng/trừ phải cùng thứ nguyên; phép nhân/chia và lũy thừa phải tuân theo quy tắc thứ nguyên.
6. **So sánh hai vế:** mọi hạng tử trong tổng và hai vế của đẳng thức phải nhất quán.
7. **Kiểm tra ý nghĩa và miền áp dụng:** xem xét đơn vị, loại đại lượng, dấu, điều kiện xác định và tính hợp lý của kết quả.

Một bảng kiểm nhỏ thường hữu ích:

| Câu hỏi | Dấu hiệu cần kiểm tra |
|---|---|
| Mỗi biến đại diện cho đại lượng nào? | Tên và mô tả biến rõ ràng |
| Các giá trị có cùng hệ đơn vị khi cần cộng/trừ không? | Không trộn `ms` với `s` hoặc `MB` với `MiB` mà chưa đổi |
| Các hạng tử trong một tổng có cùng thứ nguyên không? | Không cộng thời gian với độ dài hoặc dữ liệu |
| Hai vế phương trình có cùng thứ nguyên không? | Thứ nguyên rút gọn giống nhau |
| Đối số của hàm mũ/logarit/lượng giác có không thứ nguyên không? | Có phép chuẩn hóa phù hợp |
| Kết quả có ý nghĩa trong miền thực tế không? | Giá trị, dấu và độ lớn hợp lý |

## 7. Ví dụ trong khoa học máy tính

### 7.1. Tính thời gian chạy từ tốc độ xử lý

Giả sử một tác vụ cần xử lý `2 400 000` phần tử và hệ thống xử lý được `120 000` phần tử mỗi giây. Thời gian lý tưởng là:

\[
t = \frac{2\,400\,000\;\text{phần tử}}
         {120\,000\;\text{phần tử}/\text{s}}
  = 20\,\text{s}.
\]

Đơn vị “phần tử” triệt tiêu, kết quả còn lại là giây. Nếu tốc độ được ghi là `120 000 phần tử/phút`, kết quả sẽ khác; vì vậy không thể bỏ qua đơn vị ở mẫu số.

Trong thực tế, tốc độ xử lý có thể thay đổi theo kích thước đầu vào, bộ nhớ đệm, I/O, mức tải và cấu hình phần cứng. Phép tính trên chỉ là ước lượng theo giả định tốc độ không đổi.

### 7.2. Tính thông lượng đọc dữ liệu

Một chương trình đọc `240 MB` dữ liệu trong `6 s`. Thông lượng trung bình là:

\[
R = \frac{240\,\text{MB}}{6\,\text{s}}
  = 40\,\text{MB/s}.
\]

Nếu chương trình khác báo `40 Mbit/s`, con số đó không tương đương `40 MB/s`: do `1 byte = 8 bit`, `40 Mbit/s` chỉ tương đương `5 MB/s` theo phép đổi đơn vị thập phân. Phân biệt chữ `b` và `B` giúp tránh sai số gấp tám lần.

### 7.3. Kiểm tra công thức dung lượng lưu trữ

Một mảng có `n` phần tử, mỗi phần tử chiếm `w` byte. Dung lượng phần dữ liệu thô là:

\[
S = n\,w.
\]

Ở đây `n` là số lượng phần tử (đếm được), `w` có đơn vị byte/phần tử nếu mô tả theo ngữ nghĩa, nên `S` có đơn vị byte. Nếu `n = 1000` phần tử và `w = 4 byte/phần tử`, dung lượng thô là `4000 byte`.

Trong chương trình thực tế, tổng bộ nhớ còn có thể bao gồm phần tiêu đề đối tượng, căn chỉnh bộ nhớ, tham chiếu, dung lượng dự phòng và cấu trúc quản lý. Công thức chỉ mô tả phần dữ liệu được giả định, nên cần nêu rõ mô hình bộ nhớ đang dùng.

### 7.4. Phân tích tăng trưởng thuật toán và đơn vị

Khi phân tích độ phức tạp, cần xác định đại lượng được đo:

- **Số phép toán:** thường được đếm bằng số bước hoặc số phép toán cơ bản. Đây là số đếm, không phải thời gian thực thi theo giây.
- **Thời gian thực thi:** đo bằng `s`, `ms` hoặc đơn vị thời gian khác và phụ thuộc vào môi trường chạy.
- **Bộ nhớ:** đo bằng byte, KiB, MiB hoặc đơn vị dung lượng khác.
- **Thông lượng:** đo lượng công việc hoặc dữ liệu xử lý trên một đơn vị thời gian, ví dụ `request/s` hoặc `MB/s`.

Ký hiệu `O(n)` mô tả tốc độ tăng trưởng theo kích thước đầu vào trong một mô hình đã chọn; nó không tự động có nghĩa là `n` giây. Nếu `n` là số phần tử và `T(n)` là thời gian đo bằng giây, hằng số ẩn trong một cận tuyến tính phải mang đơn vị phù hợp để vế phải có thứ nguyên thời gian. Nếu `T(n)` là số phép toán, đại lượng đầu ra lại là số đếm. Cần giữ rõ mô hình đo khi diễn giải kết quả.

## 8. Đại lượng không thứ nguyên và các trường hợp cần chú ý

Một đại lượng không thứ nguyên có thứ nguyên bằng 1. Ví dụ:

- Tỉ số giữa hai độ dài, chẳng hạn `a/b`, khi `a` và `b` cùng thứ nguyên.
- Tỉ lệ phần trăm, xác suất và hệ số khuếch đại thuần túy.
- Số đếm như số phần tử, số lần lặp hoặc số yêu cầu.
- Góc phẳng trong hệ SI, được biểu diễn bằng radian.

Không thứ nguyên không có nghĩa là không cần ngữ nghĩa hoặc không cần ghi cách biểu diễn. Một tỉ lệ `0,5` có thể là xác suất, phần trăm, tỉ lệ nén hoặc hệ số chuyển đổi; phải dựa vào ngữ cảnh để hiểu đúng.

Trong khoa học máy tính, số lượng phần tử thường được xem là số đếm không thứ nguyên khi phân tích thứ nguyên. Tuy nhiên, “số byte”, “số yêu cầu” và “số giây” vẫn là những loại đại lượng khác nhau về ngữ nghĩa. Không thể cộng số yêu cầu với số byte chỉ vì cả hai đều là số đếm trong cách diễn đạt thông thường.

Thông tin (bit/byte) không phải một trong bảy thứ nguyên cơ bản của SI. Khi mô hình hóa hệ thống máy tính, có thể xem thông tin là một loại đại lượng có nhãn thứ nguyên riêng, chẳng hạn `[D]`, để kiểm tra các công thức như:

\[
[\text{thông lượng dữ liệu}] = [D]T^{-1}.
\]

Quy ước này hữu ích về mặt ngữ nghĩa, dù `[D]` không phải thứ nguyên cơ bản SI.

## 9. Giới hạn của kiểm tra thứ nguyên

Kiểm tra thứ nguyên là điều kiện cần trong nhiều công thức định lượng, nhưng không phải điều kiện đủ để chứng minh công thức đúng.

**Thứ nhất, nhiều công thức sai vẫn có thể đồng nhất thứ nguyên.** Chẳng hạn, cả `s = vt` và `s = 2vt` đều có thứ nguyên độ dài. Chỉ kiểm tra thứ nguyên không thể xác định hệ số `2` có đúng hay không; cần mô hình chuyển động và các giả thiết vật lý.

**Thứ hai, các đại lượng cùng thứ nguyên chưa chắc có thể thay thế cho nhau về ý nghĩa.** Công và mômen lực có cùng thứ nguyên `ML²T⁻²`, nhưng mô tả hai khái niệm khác nhau. Tương tự, hai giá trị cùng là số không thứ nguyên vẫn có thể thuộc hai miền ngữ nghĩa khác nhau.

**Thứ ba, thứ nguyên không kiểm tra được mọi thuộc tính toán học.** Một công thức có thể đúng thứ nguyên nhưng sai dấu, sai điều kiện biên, sai miền xác định hoặc sai giả thiết. Nó cũng không tự kiểm tra tính đúng đắn của thuật toán hay chất lượng của phép đo.

Vì vậy, nên kết hợp kiểm tra thứ nguyên với chứng minh toán học, đặc tả ngữ nghĩa, kiểm tra miền giá trị, phân tích trường hợp biên và đối chiếu dữ liệu thực nghiệm khi phù hợp.

## 10. Cách ghi đơn vị rõ ràng trong tài liệu và phần mềm

Để giảm lỗi khi trao đổi dữ liệu và triển khai chương trình:

- Ghi đơn vị ngay cạnh giá trị hoặc trong tên trường có quy ước rõ, chẳng hạn `timeoutMs`, `durationSeconds`, `payloadBytes`.
- Không dùng một tên chung như `time`, `size` hoặc `rate` nếu đơn vị và ý nghĩa không được tài liệu hóa.
- Quy định đơn vị chuẩn tại ranh giới hệ thống; chuyển đổi ở nơi nhận dữ liệu và tránh đổi đi đổi lại nhiều lần.
- Phân biệt bit với byte, MB với MiB, mili giây với giây và giá trị tuyệt đối với độ chênh lệch.
- Khi thiết kế API, ghi rõ đơn vị trong mô tả trường, ví dụ `timeout_ms` là thời gian tính bằng mili giây.
- Khi kiểm thử, thêm trường hợp đổi đơn vị và giá trị biên để phát hiện lỗi nhân/chia nhầm hệ số.

Ví dụ, hai API cùng nhận một trường `timeout` nhưng một API hiểu là mili giây và API kia hiểu là giây có thể tạo ra sai lệch 1000 lần dù kiểu dữ liệu đều là số nguyên. Việc thống nhất đơn vị trong hợp đồng API làm cho dữ liệu có thể diễn giải nhất quán.

## 11. Ghi nhớ

- Một phép đo cần được hiểu qua đại lượng, giá trị số, đơn vị và thứ nguyên.
- Đơn vị có thể thay đổi khi đổi cách biểu diễn; thứ nguyên mô tả bản chất định lượng của đại lượng.
- Thứ nguyên của đại lượng dẫn xuất được suy ra từ thứ nguyên cơ bản bằng phép nhân, chia và lũy thừa.
- Phép cộng/trừ đòi hỏi các đại lượng cùng thứ nguyên và cần thống nhất đơn vị; phép nhân/chia tạo thứ nguyên theo quy tắc đại số.
- Hai vế của một phương trình định lượng phải đồng nhất thứ nguyên; đối số của hàm mũ, logarit và lượng giác chuẩn phải không thứ nguyên.
- Phân biệt `bit` với `byte`, tiền tố SI thập phân với tiền tố nhị phân, và các đơn vị thời gian là thiết yếu khi đo hệ thống máy tính.
- Một công thức đồng nhất thứ nguyên chưa chắc đúng; cần kết hợp kiểm tra ngữ nghĩa, giả thiết, miền áp dụng và chứng minh phù hợp.
