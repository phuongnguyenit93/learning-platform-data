# Biểu diễn rời rạc và chuyển đổi từ tín hiệu liên tục sang dữ liệu số

Một chiếc micro thu âm, camera ghi hình hay cảm biến nhiệt độ đều quan sát những hiện tượng vật lý biến đổi liên tục. Trong khi đó, chương trình máy tính chủ yếu thao tác trên các **giá trị được biểu diễn bằng một số bit hữu hạn**: các số nguyên, mảng mẫu âm thanh, ma trận điểm ảnh hoặc bản ghi cảm biến. Muốn một chương trình phân tích những hiện tượng ấy, ta cần hiểu cách chuyển từ đại lượng liên tục sang biểu diễn rời rạc.

Quá trình này không chỉ là “đổi tín hiệu thành số”. Ta phải quyết định **đo ở những thời điểm/vị trí nào**, **phân biệt được bao nhiêu mức giá trị**, **mã hóa kết quả ra sao**, và **giữ những thông tin ngữ cảnh nào** để người nhận hiểu đúng dữ liệu. Mỗi quyết định có thể làm mất thông tin hoặc tạo sai khác giữa hiện tượng thật và dữ liệu được chương trình xử lý.

Trong chương *Thông tin và biểu diễn* của nền tảng khoa học máy tính, chủ đề này là cầu nối giữa tư duy tính toán, biểu diễn thông tin, toán học rời rạc, thuật toán, cấu trúc dữ liệu và các hệ thống thực tế như hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Liên tục và rời rạc khác nhau ở đâu?

Một tín hiệu liên tục theo thời gian có thể được mô hình hóa bằng hàm:

\[
x(t),\qquad t\in\mathbb{R}.
\]

Ở đây `t` có thể là thời gian và `x(t)` là điện áp từ micro, nhiệt độ môi trường hoặc áp suất. Trong mô hình lý tưởng, ta có thể hỏi giá trị tại **bất kỳ** thời điểm nào.

Một dãy rời rạc theo thời gian có dạng:

\[
x[n],\qquad n\in\mathbb{Z}.
\]

Thay vì liên tục theo thời gian, ta chỉ có các giá trị tại những chỉ số nguyên `n`. Khi lấy mẫu đều với chu kỳ `T_s`:

\[
t_n=nT_s,\qquad x[n]=x(nT_s).
\]

Điểm cần phân biệt: **rời rạc theo thời gian** chưa chắc **rời rạc theo biên độ**. Nếu mỗi mẫu lý tưởng vẫn nhận một giá trị thực bất kỳ, ta mới chỉ rời rạc hóa một chiều của tín hiệu. Để lưu mỗi mẫu bằng số bit hữu hạn, thông thường còn cần lượng tử hóa biên độ.

| Dạng biểu diễn | Miền thời gian/vị trí | Miền giá trị | Ví dụ |
| --- | --- | --- | --- |
| Tín hiệu tương tự liên tục | Thời điểm có thể biến đổi liên tục | Giá trị được mô hình hóa liên tục | Điện áp trên dây micro trước bộ chuyển đổi |
| Tín hiệu đã lấy mẫu, chưa lượng tử hóa (mô hình lý tưởng) | Các thời điểm xác định | Giá trị thực bất kỳ | Dãy `x(nT_s)` trong phân tích toán học |
| Dữ liệu số | Chỉ số mẫu/điểm ảnh rời rạc | Các mã giá trị hữu hạn | Mảng PCM âm thanh, mã ADC của cảm biến |
| Dữ liệu ký hiệu vốn rời rạc | Các đơn vị ký hiệu | Tập ký hiệu đã quy ước | Văn bản UTF-8, mã sản phẩm, số lần nhấp |

Văn bản người dùng gõ sẵn là dữ liệu ký hiệu; không phải mọi dữ liệu số đều cần đi qua bộ chuyển đổi tương tự–số. Ngược lại, cảm biến đo đại lượng vật lý thường phải thực hiện nhiều bước để tạo ra các con số có thể lưu và truyền.

### Không nên hiểu “rời rạc” là “không chính xác”

Biểu diễn số cho phép lưu trữ, sao chép, kiểm tra lỗi và xử lý bằng thuật toán một cách nhất quán. Nhưng dữ liệu đã số hóa vẫn có **giới hạn độ phân giải**, sai số đo và sai số do cách lấy mẫu. Còn tín hiệu vật lý trong thực tế cũng chịu nhiễu và giới hạn của thiết bị; mô hình liên tục vô hạn độ chính xác chỉ là một công cụ toán học.

Vấn đề có ý nghĩa hơn là: **biểu diễn hiện tại giữ lại đủ thông tin cho bài toán nào, với mức sai số chấp nhận được là bao nhiêu?**

## 2. Những bước của quá trình số hóa

Một chuỗi xử lý thường gặp:

```mermaid
flowchart LR
    A["Hiện tượng vật lý liên tục"] --> B["Cảm biến / bộ biến đổi"]
    B --> C["Lọc tương tự, giới hạn dải tần"]
    C --> D["Lấy mẫu theo thời gian hoặc không gian"]
    D --> E["Lượng tử hóa thành các mức"]
    E --> F["Mã hóa thành các bit"]
    F --> G["Đóng gói cùng thời gian và metadata"]
    G --> H["Lưu trữ / truyền / xử lý"]
```

Trên thiết bị thật, một số công đoạn có thể nằm chung trong mạch ADC (analog-to-digital converter), bộ cảm biến số hoặc phần mềm. Sơ đồ trên nhằm làm rõ **vai trò logic** của từng bước:

| Bước | Quyết định chính | Thông tin có thể mất hoặc bị thay đổi |
| --- | --- | --- |
| Cảm biến và biến đổi thành tín hiệu điện | Đại lượng nào được đo, dải đo ra sao? | Hiện tượng nằm ngoài khả năng cảm biến, nhiễu, độ lệch chuẩn |
| Lọc trước khi lấy mẫu | Giữ dải tần nào? | Thành phần tần số bị lọc bỏ |
| **Lấy mẫu (sampling)** | Đo tại thời điểm/vị trí nào, với mật độ bao nhiêu? | Chi tiết thay đổi giữa các mẫu; hiện tượng aliasing |
| **Lượng tử hóa (quantization)** | Chia miền giá trị thành bao nhiêu mức? | Khác biệt nhỏ giữa các giá trị rơi cùng một mức |
| **Mã hóa (encoding)** | Ánh xạ mức lượng tử thành dãy bit nào? | Bản thân phép mã hóa một-một không phải mất mát mới; giới hạn có từ bước trước |
| Đóng gói và lưu/truyền | Dùng cấu trúc, đơn vị, mốc thời gian và giao thức nào? | Có thể mất metadata hoặc mẫu nếu thiết kế/đường truyền không bảo toàn |

Lấy mẫu, lượng tử hóa và mã hóa là ba việc liên quan nhưng **không đồng nghĩa**. Chẳng hạn, tăng số bit/mẫu cải thiện độ mịn của lượng tử hóa nhưng không tự động sửa lỗi lấy mẫu quá thưa.

## 3. Lấy mẫu theo thời gian: từ `x(t)` đến `x[n]`

Với **lấy mẫu đều**, ta định nghĩa:

\[
f_s=\frac{1}{T_s},
\]

trong đó:

- `f_s` là **tần số lấy mẫu** (samples per second, thường ghi Hz hoặc mẫu/giây);
- `T_s` là **chu kỳ lấy mẫu** (giây/mẫu);
- `n` là số thứ tự mẫu, thường bắt đầu từ 0.

Ví dụ `f_s = 100` mẫu/giây nghĩa là hai mốc đo liên tiếp cách nhau `T_s = 0{,}01` giây, tức 10 mili giây. Đó là **mật độ quan sát theo thời gian**, không phải số lượng mức giá trị có thể đo.

### Ví dụ: một sóng hình sin

Giả sử tín hiệu lý tưởng:

\[
x(t)=\sin(2\pi\cdot3t),
\]

nghĩa là sóng có tần số 3 Hz. Lấy mẫu tại `f_s = 8` mẫu/giây, ta có:

\[
x[n]=\sin\left(2\pi\frac{3n}{8}\right).
\]

Một số mẫu đầu, làm tròn đến ba chữ số thập phân:

| Chỉ số `n` | Thời điểm `t_n` (giây) | Giá trị `x[n]` |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 1 | 0,125 | 0,707 |
| 2 | 0,250 | −1 |
| 3 | 0,375 | 0,707 |
| 4 | 0,500 | 0 |
| 5 | 0,625 | −0,707 |
| 6 | 0,750 | 1 |
| 7 | 0,875 | −0,707 |

Sau bước này, chương trình có một dãy gồm các giá trị tại tám thời điểm trong giây đầu. Bảng **chưa nói các giá trị được làm tròn thành mã nhị phân thế nào**; đó là quyết định của bước lượng tử hóa và mã hóa.

Lấy mẫu đều thường thuận tiện cho âm thanh và nhiều cảm biến. Nhưng không phải mọi hệ thống đều đo theo chu kỳ cố định: cảm biến có thể ghi sự kiện khi vượt ngưỡng hoặc khi trạng thái thay đổi. Khi đó phải lưu **thời điểm thực tế** thay vì ngầm coi mọi mẫu cách nhau bằng một khoảng.

### Tốc độ lấy mẫu lớn hơn có luôn tốt hơn?

Tăng `f_s` làm khoảng cách giữa các mẫu nhỏ hơn và có thể giữ được biến đổi nhanh hơn. Tuy vậy, nó cũng tăng số điểm cần xử lý, băng thông truyền và dung lượng lưu trữ. Nếu tín hiệu hữu ích biến đổi rất chậm, lấy mẫu quá dày có thể tạo nhiều dữ liệu lặp mà không tăng đáng kể thông tin có ích.

Ví dụ nhiệt độ phòng thường biến đổi chậm hơn dạng sóng âm thanh. Một hệ thống theo dõi nhiệt độ có thể quan tâm dữ liệu mỗi giây hoặc mỗi phút; một hệ thống ghi âm cần hàng chục nghìn mẫu mỗi giây. **Bài toán và phổ biến thiên của tín hiệu** mới quyết định tần số phù hợp.

## 4. Aliasing: khi tín hiệu nhanh bị nhìn thành tín hiệu chậm

**Aliasing (chồng phổ, nhận dạng nhầm tần số)** xảy ra khi các tín hiệu liên tục khác nhau tạo ra cùng dãy mẫu tại tần số lấy mẫu đang dùng. Điều này làm cho chương trình không thể xác định chính xác tín hiệu ban đầu chỉ dựa trên các mẫu ấy.

Với tín hiệu hình sin được lấy mẫu đều, những tần số chênh nhau một bội nguyên của `f_s` có thể cho dãy giá trị giống nhau hoặc tương đương về pha. Ta có:

\[
\sin\left(2\pi\frac{(f+kf_s)n}{f_s}\right)
=\sin\left(2\pi\frac{fn}{f_s}\right),
\qquad k\in\mathbb{Z}.
\]

### Ví dụ: 120 Hz bị quan sát thành 20 Hz

Giả sử cảm biến quan sát tín hiệu 120 Hz nhưng chỉ lấy `f_s=100` mẫu/giây:

\[
\begin{aligned}
x[n]
&=\sin\left(2\pi\frac{120n}{100}\right)\\
&=\sin\left(2\pi\left(n+\frac{20n}{100}\right)\right)\\
&=\sin\left(2\pi\frac{20n}{100}\right).
\end{aligned}
\]

Với mọi `n` nguyên, hai tín hiệu **120 Hz** và **20 Hz** cho cùng dãy mẫu. Nếu chỉ xem dữ liệu đã lấy mẫu, ta có thể kết luận nhầm rằng tín hiệu gốc chỉ dao động ở 20 Hz.

Đây là lỗi của **quá trình lấy mẫu**, không thể giải quyết chỉ bằng cách tăng số bit lượng tử hóa hoặc “làm mịn” đồ thị sau khi dữ liệu đã mất.

### Giới hạn Nyquist và định lý lấy mẫu

Nếu một tín hiệu lý tưởng **bị giới hạn dải tần** với mọi thành phần hữu ích nằm dưới `B` Hz, định lý lấy mẫu cho biết có thể tái tạo chính xác tín hiệu từ mẫu đều khi các điều kiện lý tưởng được đáp ứng, bao gồm:

\[
f_s>2B.
\]

Giá trị `f_s/2` thường gọi là **tần số Nyquist**. Ví dụ, nếu chỉ quan tâm tới các thành phần dưới 3 kHz, tần số lấy mẫu cần lớn hơn 6 kHz trong mô hình lý tưởng. Khi triển khai thực tế, cần chừa vùng chuyển tiếp cho bộ lọc và tính đến sai số phần cứng, nên không thể chỉ chọn đúng ranh giới `2B` rồi mặc định an toàn.

Điểm then chốt: `f_s > 2B` chỉ hữu ích khi **tín hiệu đưa vào bộ lấy mẫu thực sự đã được giới hạn dải tần thích hợp**. Một tín hiệu chứa thành phần cao hơn tần số Nyquist vẫn có thể gây aliasing, kể cả khi phần tín hiệu mà ta *muốn* đo có tần số thấp.

### Bộ lọc chống alias phải đặt trước khi lấy mẫu

Để tránh thành phần tần số cao “gập xuống” thành tần số thấp, hệ thống thường dùng **bộ lọc thông thấp tương tự (anti-aliasing filter)** trước ADC. Bộ lọc giảm các thành phần vượt dải cần giữ; sau đó ADC lấy mẫu tín hiệu đã được giới hạn.

```mermaid
flowchart LR
    A["Tín hiệu chứa tần số thấp và cao"] --> B["Bộ lọc chống alias"]
    B --> C["Lấy mẫu"]
    C --> D["Mẫu số"]
    D --> E["Xử lý / hiển thị"]
```

Một bộ lọc số đặt **sau** khi lấy mẫu có thể hỗ trợ xử lý dữ liệu số, nhưng nó thường không thể phân biệt thành phần 20 Hz thật với thành phần 120 Hz đã alias thành 20 Hz trong ví dụ trên. Thông tin để phân biệt đã bị mất ở bước lấy mẫu.

Trong thực tế, có thể lấy mẫu ở tần số cao hơn nhu cầu cuối cùng rồi lọc số và giảm tần số lấy mẫu (**decimation**). Cách này vẫn cần bảo đảm tín hiệu không gây aliasing ở giai đoạn lấy mẫu đầu và ở mỗi lần giảm tốc độ sau đó.

## 5. Lượng tử hóa: biến giá trị thực thành một số mức hữu hạn

Sau khi lấy mẫu, mỗi `x[n]` vẫn có thể là một số thực trong mô hình toán học. Nhưng nếu một mã chỉ chứa `b` bit, số mã khác nhau tối đa là:

\[
L=2^b.
\]

**Lượng tử hóa** ánh xạ một khoảng giá trị liên tục vào các mức hữu hạn đó. Ví dụ, với `b=3` bit, có `2^3=8` mã từ `000` đến `111`. Đó là **tám mức phân biệt**, không phải tám mẫu theo thời gian.

### Mô hình lượng tử hóa đều

Giả sử bộ chuyển đổi có dải đo `[V_{\min},V_{\max})`, được chia thành `L=2^b` khoảng bằng nhau. Độ rộng mỗi khoảng:

\[
\Delta=\frac{V_{\max}-V_{\min}}{2^b}.
\]

Với giá trị đầu vào trong dải đo, mã lý tưởng có thể xác định bởi:

\[
c=\left\lfloor\frac{V-V_{\min}}{\Delta}\right\rfloor,
\qquad c\in\{0,\ldots,L-1\}.
\]

Để minh họa phép tái tạo, có thể quy ước giá trị đại diện ở **trung điểm khoảng**:

\[
\hat V=V_{\min}+\left(c+\frac12\right)\Delta.
\]

Đây là một **mô hình lượng tử hóa cụ thể**. ADC thực tế có thể quy ước ranh giới và điểm mã khác nhau, nên khi chuyển mã thành đơn vị vật lý phải theo tài liệu và hiệu chuẩn của thiết bị.

### Ví dụ có thể tính bằng tay: 3 bit trên dải 0–8 V

Với `b=3`, `V_{\min}=0`, `V_{\max}=8` V:

\[
L=8,\qquad\Delta=\frac{8-0}{8}=1\ \mathrm V.
\]

| Điện áp đầu vào | Mã thập phân | Mã nhị phân | Giá trị đại diện |
| ---: | ---: | --- | ---: |
| 0,2 V | 0 | `000` | 0,5 V |
| 2,3 V | 2 | `010` | 2,5 V |
| 6,9 V | 6 | `110` | 6,5 V |
| 7,9 V | 7 | `111` | 7,5 V |

Điện áp 2,3 V và 2,4 V cùng được mã thành `010` trong quy tắc này; ta không thể phân biệt chúng chỉ bằng mã đã lượng tử hóa. Mã nhị phân `010` là biểu diễn số nguyên `2`, không có nghĩa điện áp thực sự bằng 2 V.

Nếu cảm biến nhận **8,4 V**, giá trị đã vượt dải đã quy ước. Một bộ chuyển đổi có thể bão hòa ở mã cao nhất (**clipping/saturation**) hoặc báo lỗi quá dải theo thiết kế. Với trường hợp bão hòa, sai số không còn bị giới hạn bởi nửa bước lượng tử.

### Sai số lượng tử hóa

Với bộ lượng tử hóa đều chọn **trung điểm khoảng**, nếu đầu vào nằm trong dải hợp lệ và không xét các sai số phần cứng:

\[
e=\hat V-V,\qquad |e|\le\frac{\Delta}{2}.
\]

Tăng `b` thêm một bit làm `L` tăng gấp đôi và `\Delta` giảm một nửa **nếu dải đo giữ nguyên**. Tuy nhiên, số bit cao không làm cảm biến tự nhiên chính xác tuyệt đối: độ lệch chuẩn, nhiễu, độ phi tuyến và điều kiện môi trường vẫn có thể lớn hơn sai số lượng tử.

Trong phân tích âm thanh, với sóng sin toàn thang lý tưởng và lượng tử hóa đều có các giả định nhiễu lượng tử thích hợp, người ta thường sử dụng xấp xỉ:

\[
\mathrm{SQNR}\approx 6{,}02b+1{,}76\ \mathrm{dB}.
\]

Đây **không phải** công thức bảo đảm SNR của mọi cảm biến hay mọi tín hiệu; nó mô tả một mô hình lý tưởng với các điều kiện riêng. Thiết bị thật còn chịu nhiễu mạch, méo, jitter và nhiều giới hạn khác.

## 6. Mã hóa: từ các mức lượng tử đến bit, byte và ý nghĩa

Sau lượng tử hóa, mỗi mẫu được gán một **mã số**; sau mã hóa, mã đó được biểu diễn dưới dạng bit. Với `b=12` bit, ta có tối đa:

\[
2^{12}=4096
\]

mã, đánh số từ 0 tới 4095. Một cảm biến nhiệt độ số có thể gửi mã này dưới dạng một số nguyên trong khung dữ liệu của thiết bị. Để chuyển mã thành độ C, chương trình cần **quy tắc ánh xạ và thông tin hiệu chuẩn**.

Ví dụ, nếu một bộ ADC lý tưởng đo trong dải 0–3,3 V theo mô hình lượng tử hóa đều nói trên:

\[
\Delta=\frac{3{,}3}{4096}\ \mathrm V\approx0{,}806\ \mathrm{mV}.
\]

Điện áp **1,65 V** nằm tại ranh giới giữa hai khoảng và sẽ nhận mã `2048` nếu dùng công thức `floor` đã công bố. Với một cảm biến khác, việc đổi mã `2048` thành nhiệt độ cần thêm mối quan hệ giữa điện áp với nhiệt độ: ví dụ 10 mV tương ứng mỗi độ C, có hoặc không có độ lệch gốc.

### Những điều phải biết để đọc được bit

Dãy bit không mang sẵn ý nghĩa “nhiệt độ”, “âm thanh” hay “màu sắc”. Cần một **giao ước biểu diễn**:

| Thuộc tính | Câu hỏi cần đặc tả |
| --- | --- |
| Số bit / kiểu dữ liệu | Mẫu là số nguyên 8, 12, 16 bit hay số thực dấu phẩy động? |
| Có dấu hay không | Mã `11111111` là 255 theo unsigned 8-bit, hay −1 theo signed two's complement 8-bit? |
| Thứ tự byte | Với nhiều byte, byte có trọng số cao đứng trước hay sau (big-endian/little-endian)? |
| Tỷ lệ và đơn vị | Một đơn vị mã tương ứng bao nhiêu volt, °C hay Pascal? |
| Hiệu chuẩn và dải đo | Có hệ số khuếch đại, offset, ngưỡng bão hòa hay phiên bản hiệu chuẩn? |
| Thời gian và thứ tự | Mẫu được ghi lúc nào; có mẫu mất, lặp hoặc đến sai thứ tự không? |

Một ADC **12 bit** đôi khi được lưu trong một trường **16 bit** của chương trình hoặc giao thức. Khi đó dữ liệu có thể chiếm 2 byte/mẫu, mặc dù chỉ 12 bit mang mã giá trị ADC; phải phân biệt **độ phân giải lượng tử** với **kích thước vùng chứa**.

Số bit trong tệp hoặc gói tin cũng có thể bao gồm header, mã phát hiện lỗi, dấu thời gian, kênh và phần đệm. Do đó, “12 bit/mẫu” không tự suy ra tệp luôn có đúng 1,5 byte cho mỗi mẫu.

## 7. Tính dung lượng từ tần số lấy mẫu và số bit

Khi ghi tín hiệu chưa nén ở tốc độ đều, một công thức cơ bản cho lượng dữ liệu lý thuyết là:

\[
\text{bitrate}
= f_s\times b\times k,
\]

trong đó:

- `f_s`: mẫu mỗi giây **trên mỗi kênh**;
- `b`: số bit lưu trữ **mỗi mẫu trên mỗi kênh**;
- `k`: số kênh.

Trong `T` giây, số bit dữ liệu mẫu là:

\[
N_{\mathrm{bit}}=T f_s b k.
\]

**Ví dụ: âm thanh PCM 48 kHz, 16 bit, stereo.** Âm thanh hai kênh lấy 48.000 mẫu/giây trên mỗi kênh, lưu 16 bit mỗi mẫu:

\[
48\,000\times16\times2
=1\,536\,000\ \text{bit/giây}.
\]

Chia cho 8, ta được **192.000 byte/giây**. Một phút dữ liệu mẫu PCM chiếm:

\[
192\,000\times60=11\,520\,000\ \text{byte}
\]

tức **11,52 MB** theo quy ước thập phân (1 MB = 1.000.000 byte), khoảng **10,99 MiB** theo quy ước nhị phân (1 MiB = 1.048.576 byte).

Đây là dung lượng **dữ liệu mẫu chưa nén**, chưa tính header tệp, metadata và những phần phụ. Tệp âm thanh được nén có thể nhỏ hơn đáng kể; dung lượng nén phụ thuộc thuật toán, chế độ mã hóa và nội dung.

### So sánh khi thay một tham số

Giả sử các dòng đều dùng âm thanh hai kênh PCM chưa nén:

| Tần số lấy mẫu | Bit mỗi mẫu | Bitrate dữ liệu mẫu | Byte/giây |
| ---: | ---: | ---: | ---: |
| 24.000 mẫu/s | 16 | 768.000 bit/s | 96.000 |
| 48.000 mẫu/s | 16 | 1.536.000 bit/s | 192.000 |
| 48.000 mẫu/s | 24 | 2.304.000 bit/s | 288.000 |
| 96.000 mẫu/s | 24 | 4.608.000 bit/s | 576.000 |

Tăng tần số lấy mẫu chủ yếu thay đổi khả năng biểu diễn **sự biến thiên nhanh theo thời gian**. Tăng bit depth chủ yếu giảm **bước lượng tử hóa giá trị** trong cùng một dải. Hai trục này khác nhau, dù đều làm dung lượng mẫu tăng.

Nếu truyền qua mạng, cần thêm băng thông cho header, cơ chế truyền, bảo vệ lỗi và dự phòng dao động tốc độ. Nếu ghi lên đĩa, cần xét tốc độ ghi liên tục, bộ đệm và sự chậm trễ của hệ điều hành. Công thức bitrate cho dữ liệu mẫu là điểm khởi đầu, không phải toàn bộ dự toán của hệ thống.

## 8. Ảnh số: lấy mẫu theo không gian

Không chỉ thời gian, **không gian** cũng có thể được lấy mẫu. Một cảnh vật có phân bố ánh sáng thay đổi liên tục theo vị trí. Camera và hệ quang học tạo hình ảnh trên cảm biến, sau đó thu nhận thông tin tại những vị trí cảm biến hữu hạn.

Nếu mô hình độ sáng liên tục là `I(x,y)`, ảnh số có thể được mô tả đơn giản:

\[
I[m,n] = I(m\Delta_x,n\Delta_y),
\]

với `\Delta_x` và `\Delta_y` là bước lấy mẫu theo hai hướng. Trong camera thật, mỗi phần tử cảm biến thường **tích phân ánh sáng trên một vùng và khoảng thời gian phơi sáng**, nên công thức lấy giá trị tại đúng một điểm là mô hình lý tưởng hóa.

| Khái niệm ở ảnh | Tương ứng ở âm thanh/cảm biến thời gian |
| --- | --- |
| Khoảng cách giữa các vị trí ảnh (pixel pitch và hệ quang) | Chu kỳ lấy mẫu `T_s` |
| Số điểm ảnh theo chiều rộng, chiều cao | Số mẫu trong khoảng thời gian |
| Độ sâu bit của giá trị kênh màu | Số bit/mẫu |
| Hiện tượng răng cưa, vân moiré | Aliasing do lấy mẫu không đủ |
| Làm mờ/lọc quang trước khi thu | Lọc chống alias trước ADC |

**Ví dụ 8 bit mỗi kênh RGB:** mỗi kênh đỏ, xanh lá và xanh dương có thể biểu diễn 256 mức, tức `256^3` tổ hợp màu theo mô hình mã hóa ba kênh. Điều đó **không đồng nghĩa** một camera đo trực tiếp đủ ba kênh tại mỗi vị trí vật lý. Nhiều cảm biến dùng bộ lọc màu như Bayer, mỗi phần tử thu một thành phần màu rồi thuật toán tái dựng các kênh còn lại (**demosaicing**).

### Độ phân giải không gian khác độ sâu màu

- Tăng **số điểm ảnh** có thể giữ nhiều chi tiết không gian hơn nếu hệ quang và cảm biến cung cấp đủ thông tin.
- Tăng **số bit mỗi kênh** cho nhiều mức giá trị sáng/màu hơn, có thể giảm các bậc màu rõ rệt.
- Một ảnh có nhiều pixel nhưng bị nhòe bởi quang học không tự nhiên sắc nét; một ảnh 16 bit/kênh không tự nhiên có màu “đúng” nếu cảm biến hoặc hiệu chuẩn sai.

Những đường kẻ rất sát nhau hoặc họa tiết lặp với tần số không gian cao có thể tạo **moiré** sau khi lấy mẫu. Đây là biểu hiện của aliasing trong không gian. Thực tế có thể dùng bộ lọc quang, thay đổi mật độ lấy mẫu hoặc các kỹ thuật giảm alias phù hợp.

**Nén ảnh** là công đoạn khác với lấy mẫu/lượng tử hóa ở cảm biến. PNG có thể bảo toàn chính xác giá trị pixel đã mã hóa; JPEG thông dụng sử dụng các phép biến đổi và lượng tử hóa có mất mát để giảm dung lượng. “Lưu không mất mát” không có nghĩa khôi phục được mọi chi tiết của cảnh vật trước khi camera lấy mẫu.

## 9. Ví dụ cảm biến: từ điện áp đến dữ liệu cho chương trình

Giả sử thiết bị thu điện áp `V` trong dải 0–3,3 V và dùng ADC 12 bit. Mục tiêu là lưu mã ADC theo thời gian để một ứng dụng có thể hiển thị và phân tích dữ liệu.

### 9.1. Mô phỏng mã lượng tử hóa

Đoạn Python sau **mô phỏng một quy tắc lượng tử hóa lý tưởng**, không phải chương trình điều khiển ADC thật:

```python
def quantize_adc(voltage: float, vref: float = 3.3, bits: int = 12) -> int:
    """Lượng tử hóa đều trên dải [0, vref]; giá trị ngoài dải bị bão hòa."""
    if vref <= 0 or bits <= 0:
        raise ValueError("vref và bits phải dương")

    levels = 1 << bits
    clipped = min(max(voltage, 0.0), vref)
    return min(int(clipped / vref * levels), levels - 1)


def nominal_voltage(code: int, vref: float = 3.3, bits: int = 12) -> float:
    """Giá trị đại diện tại trung điểm khoảng lượng tử."""
    levels = 1 << bits
    if not 0 <= code < levels:
        raise ValueError("Mã ADC nằm ngoài phạm vi")
    return (code + 0.5) * vref / levels


code = quantize_adc(1.65)
print(code)                         # 2048
print(round(nominal_voltage(code), 6))  # 1.650403
```

Với mô hình này, 1,65 V nhận mã 2048. Hàm tái dựng trả về **trung điểm khoảng mã** khoảng 1,650403 V, không thể biết điện áp trước lượng tử hóa chính xác tới từng phần triệu volt. Sai số giữa hai giá trị ở đây chỉ phản ánh quy ước lượng tử, chưa bao gồm độ sai lệch của cảm biến và mạch ADC.

Ngoài ra, `NaN`, số vô hạn hay dữ liệu từ thiết bị bị hỏng cần chính sách xử lý riêng; ví dụ mô phỏng trên chỉ nhằm minh họa các đầu vào hữu hạn thông thường.

### 9.2. Dữ liệu có ích cần đi kèm ngữ cảnh

Một dòng dữ liệu cảm biến có thể được tổ chức như sau:

```json
{
  "sensor_id": "temp-07",
  "timestamp_utc": "2026-01-15T08:00:01.250Z",
  "adc_code": 2048,
  "adc_bits": 12,
  "reference_voltage_v": 3.3,
  "calibration_version": "v2"
}
```

Các giá trị trên là ví dụ minh họa cấu trúc, không suy ra `adc_code` là nhiệt độ hay cảm biến thật có độ chính xác nhất định. Để tính nhiệt độ từ điện áp, phải biết **đặc tuyến cảm biến và hệ số hiệu chuẩn**. Nếu bỏ đơn vị, mốc thời gian hoặc phiên bản hiệu chuẩn, cùng một số 2048 có thể bị diễn giải sai sau này.

Trong hệ thống dữ liệu chuỗi thời gian, còn nên quy định xử lý:

- **Mẫu mất:** phân biệt không có bản ghi với giá trị đo bằng 0.
- **Mẫu trùng:** dùng định danh, thời điểm hoặc số thứ tự để nhận biết yêu cầu gửi lại.
- **Đến trễ/không đúng thứ tự:** phân biệt lúc cảm biến đo với lúc máy chủ nhận dữ liệu.
- **Không đều thời gian:** lưu timestamp thực tế khi chu kỳ đo có thể lệch; thuật toán phân tích không được mặc định khoảng cách hoàn toàn đều.
- **Sai đơn vị và dải đo:** nêu rõ °C, K, V, mV, khoảng đo, độ phân giải và giới hạn chấp nhận được.

### 9.3. Độ phân giải không đồng nghĩa độ chính xác

Giả sử ADC có bước lý tưởng 0,806 mV nhưng cảm biến có nhiễu điện áp khoảng vài mV. Khi đó mã đầu ra có thể thay đổi nhiều mức ngay cả lúc hiện tượng vật lý gần như không đổi. Việc tăng ADC từ 12 lên 16 bit trong cùng điều kiện **không tự động** làm số đo đáng tin hơn theo tỷ lệ tăng bit.

Cần phân biệt:

| Thuật ngữ | Câu hỏi |
| --- | --- |
| **Độ phân giải (resolution)** | Hai mức đầu ra gần nhau nhất cách nhau bao nhiêu? |
| **Độ chính xác (accuracy)** | Kết quả gần giá trị thật đến đâu? |
| **Độ lặp lại (repeatability/precision)** | Đo lại nhiều lần trong cùng điều kiện có cho kết quả gần nhau không? |
| **Dải đo (measurement range)** | Đại lượng nào được đo mà chưa quá giới hạn? |
| **Tốc độ cập nhật** | Thiết bị cung cấp phép đo mới nhanh đến đâu? |

Một hệ thống tốt phải chọn các đại lượng này theo câu hỏi thực tế, thay vì chỉ tối đa hóa số bit trên thông số kỹ thuật.

## 10. Khôi phục và diễn giải dữ liệu sau số hóa

Máy tính thường chỉ có dãy mẫu hoặc ma trận pixel, còn người dùng lại muốn nghe âm thanh, xem ảnh hoặc hiểu nhiệt độ theo thời gian. Lúc này cần **giải mã** và, nếu muốn tạo tín hiệu liên tục, cần một phương pháp **tái tạo**.

Đối với âm thanh số, bộ chuyển đổi số–tương tự (**DAC**) cùng bộ lọc đầu ra có thể biến dãy số thành điện áp biến thiên để đưa tới loa. Các kỹ thuật như **giữ mẫu (zero-order hold)** hoặc **nội suy** là những cách tạo giá trị giữa các thời điểm mẫu. Việc vẽ một đường nối mượt không chứng minh rằng đường ấy chính là tín hiệu ban đầu.

Trong điều kiện lý tưởng của định lý lấy mẫu — tín hiệu giới hạn dải tần, lấy mẫu đủ nhanh, giá trị mẫu chính xác vô hạn và tái dựng lý tưởng — tín hiệu có thể được khôi phục từ mẫu. Nhưng lượng tử hóa, nhiễu, clipping, mất mẫu hoặc aliasing đã xảy ra có thể khiến thông tin ban đầu **không thể phục hồi hoàn toàn**.

Trong nhiều ứng dụng, ta không cần tái dựng tín hiệu vật lý gốc. Một chương trình cảnh báo chỉ cần biết “nhiệt độ vượt ngưỡng”, ứng dụng nhận dạng giọng nói cần đặc trưng âm học, hay hệ thống camera cần phát hiện vật thể. **Mức độ biểu diễn đủ dùng** phụ thuộc trực tiếp vào mục tiêu xử lý.

## 11. Sai lệch có thể xuất hiện ở những khâu nào?

Nếu dữ liệu số không giống hiện tượng đo, không nên mặc định mọi lỗi đều do “thiếu bit”. Hãy xác định lớp nào tạo ra sai khác.

| Hiện tượng | Khâu liên quan | Biểu hiện | Hướng kiểm tra |
| --- | --- | --- | --- |
| **Aliasing** | Lấy mẫu và lọc trước lấy mẫu | Tín hiệu nhanh trông như biến thiên chậm; vân moiré trên ảnh | Tần số thành phần tín hiệu, `f_s`, anti-alias filter |
| **Sai số lượng tử** | Lượng tử hóa | Nhiều giá trị gần nhau thành cùng một mã | Số bit, dải đo, bước `\Delta` |
| **Clipping / bão hòa** | Dải đo hoặc biểu diễn | Đỉnh tín hiệu bị cắt ở giá trị lớn nhất/nhỏ nhất | Biên độ đầu vào, dải cảm biến/ADC |
| **Nhiễu và sai lệch cảm biến** | Đo lường vật lý | Mẫu dao động hoặc có offset dù điều kiện gần như không đổi | Chống nhiễu, hiệu chuẩn, đặc tính thiết bị |
| **Sai thời điểm (jitter)** | Đồng hồ và lịch lấy mẫu | Thời gian đo lệch khỏi các mốc kỳ vọng | Đồng hồ, timestamp thực tế, khả năng thời gian thực |
| **Giải mã sai** | Định dạng và giao thức | Giá trị vô lý, sai dấu, đảo byte hoặc sai đơn vị | Signedness, endian, hệ số tỷ lệ, phiên bản giao thức |
| **Mất/trùng mẫu** | Bộ đệm, lưu trữ, mạng | Đứt đoạn, trùng dữ liệu, thứ tự sai | Số thứ tự, timestamp, kiểm tra toàn vẹn, retry |
| **Nén mất mát** | Bộ mã hóa tệp/luồng | Mất chi tiết hoặc tạo hiện vật | Thuật toán nén, bitrate nén, chất lượng cấu hình |

Các sai lệch có thể cộng dồn. Chẳng hạn, một cảm biến đã nhiễu vẫn bị lấy mẫu quá chậm; tăng độ sâu bit sẽ không giải quyết cả hai vấn đề. Cần dựa vào **bằng chứng đo và mô hình tín hiệu** để xác định nguyên nhân.

## 12. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

Số hóa tạo ra dữ liệu có thể lưu và truyền. Nhưng từ đây, hiệu quả và tính đúng còn phụ thuộc vào những tầng khác của hệ thống.

### Hệ điều hành và bộ đệm

Nếu thiết bị tạo 192.000 byte PCM mỗi giây mà tiến trình không xử lý kịp, bộ đệm có thể đầy. Hệ điều hành không luôn bảo đảm chương trình người dùng chạy chính xác tại từng mốc 1/48.000 giây; ứng dụng âm thanh thường dựa vào phần cứng, driver và bộ đệm có thiết kế phù hợp. Khi thời gian lấy mẫu thực tế không đều, cần xem xét **jitter, timestamp và sự rơi mẫu**.

### Mạng truyền dữ liệu

Khi phát luồng từ xa, tốc độ truyền hữu ích phải đáp ứng tốc độ dữ liệu và phần phụ của giao thức. Mạng còn có độ trễ, dao động độ trễ (**jitter mạng**), mất gói, trùng và sai thứ tự. **Jitter truyền gói** khác **jitter thời điểm lấy mẫu**: cái đầu liên quan thời gian đến nơi nhận, cái sau liên quan lúc tín hiệu được đo. Không nên dùng hai khái niệm này thay cho nhau.

### Cơ sở dữ liệu

Với cảm biến, một bản ghi thường cần khóa cảm biến, timestamp, giá trị, đơn vị/định dạng và thông tin hiệu chuẩn. Việc lưu 1 triệu dòng không giúp truy vấn đúng nếu dữ liệu không ghi rõ những mẫu thuộc cảm biến nào hay mốc thời gian nào. Hệ thống có thể dùng chỉ mục theo thiết bị và thời gian, chính sách lưu dữ liệu cũ, tổng hợp theo cửa sổ và phát hiện thiếu mẫu. Những thiết kế ấy liên quan tới **khối lượng và ý nghĩa của biểu diễn số**, không làm thay đổi hiện tượng vật lý ban đầu.

### Thuật toán và độ phức tạp

Nếu thu `N` mẫu, phép tính trung bình trực tiếp cần xét `N` giá trị, thường là `O(N)` thời gian. Một thuật toán xử lý từng mẫu khi nó tới có thể giữ tổng và số lượng với `O(1)` bộ nhớ cho trung bình cộng đơn giản. Nhưng trung bình sẽ che mất các đỉnh ngắn; để phát hiện đỉnh, phải chọn mô hình và phương pháp phân tích khác. **Dữ liệu được biểu diễn thế nào** và **câu hỏi đặt ra là gì** cùng quyết định cấu trúc dữ liệu và thuật toán phù hợp.

## 13. Các nhầm lẫn phổ biến

### Nhầm lẫn 1: “Lấy mẫu là chuyển ngay thành bit”

Lấy mẫu chỉ chọn thời điểm/vị trí. **Lượng tử hóa** mới chia miền giá trị thành mức hữu hạn, rồi **mã hóa** biến các mức ấy thành bit. Khi phân tích lỗi cần biết lỗi nằm ở khâu nào.

### Nhầm lẫn 2: “Bit depth cao sẽ bù được lấy mẫu chậm”

Sai. Độ sâu bit giải quyết sự phân biệt giá trị biên độ; tần số lấy mẫu giải quyết sự phân biệt theo thời gian/không gian. Aliasing đã xảy ra không được sửa bằng việc lưu thêm bit cho cùng mẫu.

### Nhầm lẫn 3: “Chọn `f_s = 2f_{\max}` luôn là đủ”

Định lý lấy mẫu cần các giả định về giới hạn dải tần và tái dựng. Đặt đúng ngưỡng không để dư địa cho bộ lọc thực tế và có thể gặp các trường hợp pha biên. Trong thực hành phải xét **tín hiệu đầu vào thật, bộ lọc và dải chuyển tiếp**, thường lựa chọn `f_s` cao hơn mức tối thiểu lý tưởng.

### Nhầm lẫn 4: “Độ phân giải bằng độ chính xác”

ADC 16 bit có nhiều mã hơn 12 bit, nhưng chưa chắc đo gần giá trị vật lý thật hơn nếu cảm biến sai lệch, nhiễu lớn hoặc hiệu chuẩn không phù hợp.

### Nhầm lẫn 5: “Có số đọc được là đã hiểu dữ liệu”

Mã `2048` vô nghĩa nếu không biết số bit, có dấu hay không, hệ số đổi sang đơn vị vật lý, thời điểm đo và trạng thái hiệu chuẩn.

### Nhầm lẫn 6: “Số hóa xong có thể tái tạo nguyên xi hiện tượng gốc”

Chỉ đúng trong những mô hình và điều kiện đặc biệt. Lấy mẫu dưới ngưỡng, lượng tử hóa, clipping, nén mất mát và nhiễu có thể loại bỏ thông tin không khôi phục được.

## 14. Bài tập thực hành

Trước khi xem gợi ý, hãy giải bằng công thức và nêu rõ giả định.

**Bài 1 — Chu kỳ lấy mẫu.** Cảm biến đo `f_s=250` mẫu/giây. Hai thời điểm đo đều lý tưởng cách nhau bao nhiêu mili giây? Trong 20 giây, thiết bị có bao nhiêu mẫu nếu lấy đúng 250 mẫu cho mỗi giây và không mất mẫu?

**Bài 2 — Dung lượng âm thanh.** Một luồng PCM mono dùng 16.000 mẫu/giây, 16 bit/mẫu. Tính bitrate và dung lượng dữ liệu mẫu trong 10 giây (không có header và nén).

**Bài 3 — Bước lượng tử.** Một ADC lý tưởng 10 bit có dải đo 0–5 V. Theo mô hình chia đều `2^{10}` khoảng, bước lượng tử là bao nhiêu mV? Nếu tăng lên 11 bit mà giữ nguyên dải, bước thay đổi ra sao?

**Bài 4 — Aliasing.** Tín hiệu sin 90 Hz được lấy mẫu ở 70 mẫu/giây. Hãy tìm một tần số thấp hơn 35 Hz tạo ra cùng dãy mẫu (cho phép lựa chọn pha thích hợp). Vì sao tăng từ 8 lên 16 bit/mẫu không sửa được vấn đề này?

**Bài 5 — Cảm biến ngoài trời.** Một ứng dụng muốn phát cảnh báo khi nhiệt độ bất chợt tăng nhanh trong vài giây. Thiết kế ban đầu chỉ lưu trung bình mỗi 10 phút. Hãy chỉ ra ít nhất hai thông tin đã mất và đề xuất thay đổi cách đo/lưu phù hợp.

**Bài 6 — Phân biệt đại lượng.** Một cảm biến ghi “12 bit, 20 Hz, độ chính xác ±0,5°C”. Hãy giải thích lần lượt ba thông số đó biểu thị điều gì và tại sao không thể lấy độ rộng một mức mã để suy ra ngay độ chính xác ±0,5°C.

### Gợi ý đối chiếu

- **Bài 1:** `T_s=1/250=0,004` giây = **4 ms**; có **5.000 mẫu** trong 20 giây nếu số mẫu được tính đúng theo tốc độ và khoảng quan sát đã quy định.
- **Bài 2:** `16.000×16×1=256.000` bit/giây = **32.000 byte/giây**; trong 10 giây là **320.000 byte**, tức 320 kB thập phân.
- **Bài 3:** `5/1024≈0,004883` V = **4,883 mV**. Với 11 bit: `5/2048≈2,441 mV`, bằng một nửa.
- **Bài 4:** `90-70=20` Hz; tín hiệu 90 Hz có thể alias thành **20 Hz**. Tăng số bit chỉ chia biên độ thành nhiều mức, không thay đổi các mốc thời gian đã chọn.
- **Bài 5:** Trung bình 10 phút có thể làm mất **độ cao đỉnh**, **thời điểm đỉnh** hoặc tốc độ thay đổi vài giây. Cần lấy mẫu nhanh hơn theo nhu cầu cảnh báo, lưu timestamp, và có thể dùng thuật toán phát hiện ngưỡng trên luồng dữ liệu trước khi tổng hợp lưu trữ.
- **Bài 6:** 12 bit nói số mức mã hóa tối đa là `4096`; 20 Hz nói tốc độ tạo mẫu danh nghĩa 20 mẫu/giây; ±0,5°C là thông số sai lệch đo theo điều kiện được nhà sản xuất công bố. Độ phân giải, tốc độ và độ chính xác là **ba khía cạnh khác nhau**.

## 15. Danh sách tự kiểm khi thiết kế hệ thống số hóa

1. **Đo hiện tượng nào?** Đại lượng, đơn vị, dải đo và sai số chấp nhận được là gì?
2. **Cần giữ biến thiên nhanh nhất đến đâu?** Đã phân tích phổ hoặc giới hạn thay đổi của tín hiệu và chọn tần số lấy mẫu phù hợp chưa?
3. **Lọc trước khi lấy mẫu thế nào?** Có thành phần vượt tần số Nyquist gây aliasing không?
4. **Cần phân biệt bao nhiêu mức giá trị?** Số bit và dải đo đã đủ chưa; có nguy cơ clipping không?
5. **Mã được diễn giải thế nào?** Signedness, endian, tỷ lệ, offset, đơn vị và hiệu chuẩn có được công bố không?
6. **Dữ liệu được ghi nhận lúc nào?** Có timestamp thực tế và cách phát hiện mẫu mất/trùng/đến trễ không?
7. **Tài nguyên có đáp ứng được không?** Đã tính bitrate, bộ đệm, dung lượng lưu trữ, băng thông mạng và chi phí xử lý chưa?
8. **Mục đích sử dụng là gì?** Cần khôi phục tín hiệu, hiển thị xu hướng, phát hiện đỉnh, nhận dạng sự kiện hay chỉ tính thống kê?
9. **Đã kiểm tra bằng dữ liệu biên chưa?** Thử mức 0, sát cực đại, quá dải, nhiễu, mất mẫu và tần số gần/vượt giới hạn.

Biểu diễn rời rạc là cách chuyển một hiện tượng hoặc thông tin thành các đơn vị mà máy tính có thể lưu và xử lý. **Lấy mẫu** quyết định giữ những thời điểm/vị trí nào; **lượng tử hóa** quyết định phân biệt được những mức giá trị nào; **mã hóa** quyết định các mức đó được biểu diễn thành bit ra sao. Hiểu đúng ba bước này giúp chọn cấu trúc dữ liệu và thuật toán hợp lý, dự toán tài nguyên, phát hiện sai số và tránh suy luận quá mức từ những con số mà chương trình hiển thị.
