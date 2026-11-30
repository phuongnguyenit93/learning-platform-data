# Biểu diễn hình ảnh, âm thanh và các đánh đổi khi lấy mẫu

Một tấm ảnh được chụp bằng điện thoại và một đoạn giọng nói được ghi bằng micro có điểm chung quan trọng: thế giới vật lý chứa những biến thiên gần như liên tục, trong khi máy tính lưu và xử lý **các giá trị rời rạc được mã hóa bằng bit**. Từ ánh sáng đến pixel, từ sóng âm đến các mẫu PCM, dữ liệu số được tạo ra bằng một chuỗi lựa chọn. Mỗi lựa chọn ảnh hưởng đến **độ trung thực, dung lượng, thời gian xử lý, độ trễ và khả năng truyền qua mạng**.

Chủ đề này nằm ở giao điểm của toán học, tư duy tính toán và hệ thống máy tính. Muốn thiết kế một ứng dụng học trực tuyến phát ảnh bài giảng, ghi âm bài nói hoặc truyền video, ta cần hiểu không chỉ định dạng tệp mà cả **thông tin nào được giữ lại, thông tin nào bị mất và vì sao**.

## 1. Từ hiện tượng vật lý đến biểu diễn số

Hình ảnh ghi lại sự phân bố ánh sáng theo vị trí và thường theo thời gian. Âm thanh là sự biến thiên áp suất theo thời gian, được micro biến đổi thành tín hiệu điện. Máy tính không lưu trực tiếp “ánh sáng” hay “âm thanh”; nó lưu các giá trị biểu diễn kết quả đo.

Một mô hình tổng quát:

~~~text
Hiện tượng vật lý
    |
    v
Cảm biến: ánh sáng -> tín hiệu điện / áp suất -> tín hiệu điện
    |
    v
Điều chỉnh tín hiệu và lọc trước khi lấy mẫu (nếu cần)
    |
    v
LẤY MẪU: chọn các vị trí hoặc thời điểm để đo
    |
    v
LƯỢNG TỬ HÓA: ánh xạ giá trị đo vào các mức rời rạc
    |
    v
MÃ HÓA: biểu diễn giá trị, kênh, thông tin định dạng bằng bit
    |
    v
Nén / đóng gói / lưu trữ / truyền mạng / giải mã / hiển thị
~~~

Các bước có thể được thực hiện bởi phần cứng, phần mềm hoặc phối hợp cả hai. Thiết bị số có thể đã tích hợp lọc, lấy mẫu và chuyển đổi tương tự–số (ADC) trước khi ứng dụng nhận dữ liệu.

Ba khái niệm cần phân biệt:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Lấy mẫu (sampling)** | Đo tại **đâu** và **khi nào**? | 48.000 mẫu âm thanh mỗi giây; ảnh rộng 1.920 pixel và cao 1.080 pixel. |
| **Lượng tử hóa (quantization)** | Mỗi giá trị đo được biểu diễn ở **mức nào**? | 8 bit cho một kênh màu, 16 bit cho một mẫu PCM. |
| **Mã hóa / nén (encoding/compression)** | Các giá trị được đóng gói thành **những bit nào**? | PCM/WAV, PNG, JPEG, FLAC, AAC. |

Các khái niệm liên quan nhưng không thay thế nhau. **Tăng số mẫu** không tự động làm **mỗi mẫu chính xác hơn**. **Tăng độ sâu bit** không tự động phục hồi các chi tiết đã bị bỏ qua vì lấy mẫu quá thưa. **Nén** có thể giữ nguyên dữ liệu sau giải mã hoặc làm mất thêm thông tin, tùy thuật toán.

## 2. Lấy mẫu và lượng tử hóa: hai trục độ phân giải khác nhau

### 2.1. Lấy mẫu theo thời gian

Ký hiệu tín hiệu âm thanh liên tục là \(x(t)\). Nếu đo đều theo thời gian với tần số lấy mẫu \(f_s\) (đơn vị Hz, tức mẫu/giây), ta thu được dãy:

\[
x[n] = x\!\left(\frac{n}{f_s}\right),\qquad n=0,1,2,\ldots
\]

Khoảng thời gian giữa hai mẫu là:

\[
\Delta t=\frac{1}{f_s}.
\]

Ví dụ, \(f_s=48\,000\) Hz có nghĩa là mỗi kênh được lấy 48.000 mẫu trong một giây; khoảng giữa hai mẫu là khoảng \(20{,}83\) microgiây. Đây là **tốc độ đo**, không phải số bit của mỗi mẫu hay tần số âm thanh phát ra.

### 2.2. Lấy mẫu theo không gian

Với hình ảnh, ta có thể mô tả độ sáng liên tục trên mặt phẳng bằng hàm \(I(x,y)\). Việc lấy mẫu tạo ra các giá trị trên một lưới:

\[
I[i,j]=I(i\Delta x,j\Delta y),
\]

trong đó \(\Delta x,\Delta y\) là khoảng cách giữa các vị trí lấy mẫu theo hai chiều. Trong thực tế, một pixel của cảm biến thường tích lũy ánh sáng trong **một vùng diện tích và khoảng thời gian phơi sáng**, nên mô hình “lấy giá trị tại một điểm” chỉ là lý tưởng hóa. Các bộ lọc quang học và thuật toán xử lý ảnh cũng ảnh hưởng đến kết quả.

Ảnh 1.920 × 1.080 có \(1.920\times1.080=2.073.600\) vị trí pixel. Con số này nói về **kích thước lưới mẫu của ảnh đã biểu diễn**, chưa tự nó nói về độ sắc nét của ống kính, mức nhiễu cảm biến hay chất lượng hình ảnh.

### 2.3. Lượng tử hóa biên độ

Sau khi lấy mẫu, giá trị đo cần được gán vào một tập hữu hạn các mức. Với \(b\) bit cho một mẫu/kênh, ta có tối đa:

\[
L=2^b
\]

mức biểu diễn khác nhau.

| Độ sâu bit cho một mẫu/kênh | Số mức | Ý nghĩa |
| --- | ---: | --- |
| 1 bit | 2 | Hai trạng thái phân biệt. |
| 8 bit | 256 | Thường gặp ở mỗi kênh RGB của ảnh thông dụng. |
| 10 bit | 1.024 | Nhiều mức hơn cho một kênh trong các quy trình ảnh/video phù hợp. |
| 16 bit | 65.536 | Thông dụng ở biểu diễn mẫu PCM âm thanh. |
| 24 bit | 16.777.216 | Có thể dùng trong PCM hoặc quy trình xử lý ảnh có độ sâu cao. |

Với lượng tử hóa đều trên đoạn \([a,b]\), bước lượng tử xấp xỉ bằng chiều rộng khoảng chia cho số mức hoặc số khoảng giữa các mức, tùy quy tắc ánh xạ. Sai số làm tròn của một mẫu lý tưởng khi dùng bước \(\Delta\) thường không vượt quá \(\Delta/2\), **nếu đầu vào nằm trong miền biểu diễn và không bị cắt ngưỡng**. Khi tín hiệu vượt giới hạn biểu diễn, hiện tượng **clipping** xảy ra và sai số có thể lớn hơn nhiều.

Ví dụ đơn giản: ánh xạ một giá trị độ sáng chuẩn hóa trong \([0,1]\) về 8 bit:

~~~python
def to_u8(value):
    value = min(1.0, max(0.0, value))  # Giới hạn miền
    return round(value * 255)


assert to_u8(0.0) == 0
assert to_u8(1.0) == 255
assert to_u8(0.5) == 128
~~~

Đây là mô hình giáo dục về **lượng tử hóa**, chưa phải toàn bộ quy trình xử lý sáng, gamma hay profile màu trong ảnh thực tế.

## 3. Biểu diễn hình ảnh: pixel, kênh màu và độ phân giải

### 3.1. Pixel chứa gì?

Với ảnh **grayscale** 8 bit, mỗi pixel thường có một giá trị từ 0 đến 255, biểu thị mức xám theo quy ước mã hóa. Với ảnh **RGB** 8 bit/kênh, pixel có ba giá trị đỏ, lục, lam:

~~~text
Pixel RGB (8 bit mỗi kênh)
  R = 255
  G = 128
  B =   0

=> 3 kênh × 8 bit = 24 bit dữ liệu màu cho pixel
~~~

Ảnh cũng có thể có kênh **alpha** mô tả độ phủ/độ trong suốt, hoặc dùng không gian màu và cách mã hóa khác như YCbCr. Trong video, các thành phần màu có thể được **lấy mẫu màu thưa hơn** (*chroma subsampling*) so với thành phần độ sáng để giảm dữ liệu. Không nên mặc định mọi ảnh thực tế đều lưu đúng ba byte RGB cho mỗi pixel.

**Giá trị số không đủ để xác định chính xác màu hiển thị**. Cần biết không gian màu, hàm truyền (ví dụ sRGB), dải màu, điểm trắng và cách thiết bị hiển thị biến giá trị thành ánh sáng. Cùng bộ ba số RGB nhưng các profile hoặc phép chuyển màu khác nhau có thể dẫn tới màu thực tế khác nhau.

### 3.2. Độ phân giải pixel không đồng nghĩa chất lượng

Các yếu tố ảnh hưởng đến kết quả gồm:

- **Kích thước lưới pixel:** số vị trí mẫu theo chiều ngang và dọc.
- **Chất lượng quang học và cảm biến:** độ sắc nét ống kính, nhiễu, giới hạn thu sáng.
- **Khoảng động (dynamic range):** khoảng mức sáng có thể ghi nhận hữu ích trước khi chìm trong nhiễu hoặc bão hòa.
- **Độ sâu bit và cách mã hóa màu:** số mức được lưu và quy tắc ánh xạ chúng.
- **Lọc, khử nhiễu, nội suy và nén:** cách phần mềm tạo ảnh cuối.
- **Điều kiện hiển thị:** kích thước màn hình, mật độ điểm ảnh, khoảng cách quan sát.

Ví dụ, tăng kích thước ảnh từ 640 × 480 lên 1.280 × 960 làm số pixel tăng **bốn lần**, vì mỗi chiều tăng gấp đôi. Nhưng nếu chỉ phóng lớn một ảnh 640 × 480 đã có, nội suy tạo các pixel mới **không khôi phục được chi tiết vật lý vốn chưa được ghi nhận**.

### 3.3. Ảnh raster và đồ họa vector

**Raster** là lưới pixel; phù hợp với ảnh chụp và dữ liệu cảm biến. **Vector** biểu diễn đối tượng bằng hình học như điểm, đường, đường cong và vùng tô; phù hợp với biểu tượng, sơ đồ và chữ trong nhiều ngữ cảnh.

Ví dụ, một hình tròn vector có thể lưu tâm, bán kính và màu tô. Khi hiển thị ở độ phân giải khác, hệ thống **raster hóa** hình học đó thành pixel theo lưới mới. Một ảnh raster đã có thì phải **nội suy** nếu đổi lưới; hình dạng từng chi tiết không thể được suy ra hoàn hảo chỉ bằng tăng số pixel.

Trong một nền tảng học tập, ảnh chụp trang sách thường là raster, còn sơ đồ thuật toán có thể được giữ ở định dạng vector để hiển thị rõ khi phóng to.

### 3.4. Ước lượng dung lượng ảnh thô

Với raster **RGB 8 bit/kênh, không alpha, không padding, không nén**, công thức là:

\[
S_{\text{ảnh}}=W\times H\times 3\ \text{byte}.
\]

Ảnh 1.920 × 1.080:

\[
S=1\,920\times1\,080\times3
=6\,220\,800\ \text{byte}
\approx 5{,}93\ \text{MiB}.
\]

Ở đây \(1\ \text{MiB}=1.048.576\) byte, còn \(1\ \text{MB}=1.000.000\) byte. Dung lượng của PNG/JPEG/AVIF có thể khác đáng kể do cách nén, độ phức tạp nội dung, cấu hình codec và metadata. Công thức trên **không phải dự đoán dung lượng tệp JPEG**.

## 4. Biểu diễn âm thanh: mẫu, số kênh và PCM

Âm thanh có thể được nhìn như một sóng biến thiên theo thời gian. Micro và mạch điện tạo tín hiệu tương tự; sau khi lọc và chuyển đổi, một kênh âm thanh số gồm dãy mẫu theo các thời điểm đều nhau.

### 4.1. Sample rate, bit depth và channel là ba thông số khác nhau

| Thông số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Sample rate** \(f_s\) | Số mẫu trong một giây **trên mỗi kênh** | 44,1 kHz hoặc 48 kHz. |
| **Bit depth** \(b\) | Số bit dùng lưu một mẫu PCM/kênh | 16 hoặc 24 bit. |
| **Channels** \(c\) | Số luồng tín hiệu âm thanh đồng thời | Mono: 1; stereo: 2. |
| **Duration** \(T\) | Thời lượng tín hiệu | 60 giây. |
| **Codec / format** | Cách mã hóa, đóng gói và có thể nén dữ liệu | PCM trong WAV, FLAC, AAC. |

**PCM** (*Pulse Code Modulation*) là cách lưu dãy mẫu biên độ được lượng tử hóa. Mẫu có thể dùng số nguyên có dấu hoặc biểu diễn dấu phẩy động theo định dạng; khi nói “16-bit PCM” thường muốn nói mẫu số nguyên 16 bit.

Stereo không có nghĩa là “độ sâu bit gấp đôi”; nó có **hai kênh** âm thanh, mỗi kênh có chuỗi mẫu riêng. 48 kHz không có nghĩa là âm thanh có tần số 48 kHz; đó là nhịp lấy mẫu.

### 4.2. Dung lượng PCM chưa nén

Với mẫu PCM có \(b\) bit mỗi kênh, \(c\) kênh và tần số \(f_s\), tốc độ bit âm thanh thô là:

\[
R_{\text{PCM}}=f_s\times b\times c\quad(\text{bit/s}).
\]

Nếu thời lượng \(T\) giây và \(b\) là bội số của 8, dung lượng mẫu thô là:

\[
S_{\text{PCM}}=\frac{f_s\times b\times c\times T}{8}\quad(\text{byte}).
\]

Ví dụ ghi bài giảng **60 giây, 48 kHz, stereo, PCM 16 bit**:

\[
R=48\,000\times16\times2=1\,536\,000\ \text{bit/s}
\]

\[
S=48\,000\times16\times2\times60/8
=11\,520\,000\ \text{byte}\approx10{,}99\ \text{MiB}.
\]

Đây là **dung lượng của mẫu PCM thô**, chưa bao gồm header và metadata của tệp chứa, và không áp dụng trực tiếp cho âm thanh đã nén như AAC hay Opus. Nếu đổi stereo thành mono với các thông số khác giữ nguyên, dung lượng mẫu thô giảm một nửa; điều đó có thể hợp lý với giọng nói một người nhưng không phù hợp với mọi bản ghi cần không gian stereo.

### 4.3. Độ sâu bit không quyết định mọi khía cạnh chất lượng

Bit depth lớn hơn cho phép nhiều mức lượng tử hóa hơn. Với lượng tử hóa đều, lý tưởng và tín hiệu sin toàn thang, tỷ số tín hiệu trên nhiễu lượng tử thường được xấp xỉ bởi:

\[
\mathrm{SQNR}\approx6{,}02b+1{,}76\ \mathrm{dB}.
\]

Với 16 bit, mô hình lý tưởng cho kết quả khoảng 98 dB. Đây **không phải bảo đảm** rằng một tệp 16 bit luôn có dải động thực tế 98 dB: nhiễu micro, tiền khuếch đại, tiếng ồn môi trường, clipping, lọc và xử lý tín hiệu đều có ảnh hưởng. Trong sản xuất âm thanh, 24 bit có thể hữu ích cho biên độ dự phòng và xử lý; điều đó không có nghĩa mọi người nghe sẽ nhận thấy khác biệt trong mọi điều kiện.

## 5. Định lý lấy mẫu: vì sao có giới hạn thông tin?

Nội dung cốt lõi của lý thuyết lấy mẫu là: **không thể suy ra mọi tín hiệu liên tục chỉ từ một số hữu hạn các mẫu nếu không có giả thiết về tín hiệu**.

Với tín hiệu liên tục được **giới hạn băng tần** ở các tần số có độ lớn nhỏ hơn \(B\) Hz, việc lấy mẫu đều với \(f_s>2B\) Hz có thể cho phép tái tạo lý tưởng tín hiệu từ các mẫu, dưới các điều kiện của định lý lấy mẫu và với phương pháp khôi phục thích hợp.

\[
\boxed{f_s>2B}
\]

Mốc \(f_s/2\) được gọi là **tần số Nyquist** của hệ thống lấy mẫu. Với 48 kHz, tần số Nyquist là 24 kHz. Điều này không có nghĩa cứ lấy 48.000 mẫu/giây là thiết bị sẽ ghi được mọi thành phần tới đúng 24 kHz không suy hao. Mạch lọc, đáp tuyến cảm biến, băng chuyển tiếp của bộ lọc và hệ thống phát lại đều có giới hạn thực tế.

**Quan trọng:** định lý không nói rằng cứ tăng sample rate là mọi bản ghi sẽ hay hơn. Nó nói về điều kiện có thể khôi phục **một tín hiệu giới hạn băng tần** từ các mẫu lý tưởng. Nếu nguồn đã nhiễu, bị méo hay bị cắt ngưỡng, tăng số mẫu không tự sửa được các vấn đề đó.

### 5.1. Aliasing: tín hiệu cao bị nhầm thành tín hiệu thấp

Khi lấy mẫu quá thưa so với thành phần tần số của tín hiệu, nhiều sóng liên tục khác nhau có thể cho **cùng một dãy mẫu**, khiến việc phân biệt chúng từ dữ liệu số trở nên bất khả thi.

Xét tín hiệu:

\[
x(t)=\sin(2\pi\cdot 9000t)
\]

được lấy mẫu ở \(f_s=12\,000\) Hz. Các giá trị mẫu là:

\[
x[n]=\sin\!\left(2\pi\cdot\frac{9000}{12000}n\right)
=\sin(1{,}5\pi n).
\]

Vì \(1{,}5\pi n = 2\pi n - 0{,}5\pi n\), nên với \(n\) nguyên:

\[
\sin(1{,}5\pi n)=-\sin(0{,}5\pi n).
\]

Vì vậy, các mẫu của sóng sin **9 kHz** giống các mẫu của sóng sin **3 kHz** bị đảo dấu. Nếu chỉ nhìn dãy mẫu và không có thêm giả thiết, ta không thể xác định sóng gốc là trường hợp nào. Thành phần 9 kHz đã bị **alias** xuống miền thấp hơn.

Một minh họa bằng Python thuần:

~~~python
from math import sin, pi

sample_rate = 12_000
samples_high = [
    sin(2 * pi * 9_000 * n / sample_rate)
    for n in range(12)
]
samples_low_inverted = [
    -sin(2 * pi * 3_000 * n / sample_rate)
    for n in range(12)
]

assert all(
    abs(a - b) < 1e-10
    for a, b in zip(samples_high, samples_low_inverted)
)
~~~

Hai tín hiệu liên tục khác nhau nhưng cho cùng dãy số là lý do căn bản khiến **thông tin bị mất do aliasing không thể được khôi phục một cách chắc chắn từ các mẫu đã ghi**.

### 5.2. Bộ lọc chống aliasing đặt ở đâu?

Giải pháp thông thường là **lọc thông thấp trước khi giảm tần số lấy mẫu**, loại bỏ đủ mạnh các thành phần có thể gập vào dải muốn giữ:

~~~text
Tín hiệu có nhiều thành phần tần số
       |
       v
Bộ lọc chống aliasing (anti-alias)
       |
       v
Lấy mẫu ở tần số fs
       |
       v
Dữ liệu số có băng tần hữu ích phù hợp với fs
~~~

Ở thiết bị thu âm, lọc có thể nằm ở đường tín hiệu analog trước ADC và kết hợp với bộ chuyển đổi lấy mẫu quá mức (*oversampling*). Khi **giảm sample rate của dữ liệu vốn đã ở dạng số**, cần thực hiện lọc số thích hợp **trước thao tác bỏ bớt mẫu**.

Vì bộ lọc thực tế không có ranh giới cắt sắc tuyệt đối, người thiết kế phải chừa **dải chuyển tiếp** giữa vùng cần giữ và vùng cần suy giảm. Đây là đánh đổi giữa băng tần hữu ích, độ phức tạp lọc, méo pha/biên độ và độ trễ.

### 5.3. Tăng sample rate sau khi ghi không tạo chi tiết gốc

Nếu tín hiệu 8 kHz đã được lấy mẫu ở 12 kHz mà không lọc thích hợp, thành phần alias có thể xuất hiện như 4 kHz trong các mẫu. **Nội suy lên 48 kHz** chỉ tạo thêm giá trị giữa các mẫu theo giả thiết khôi phục của thuật toán; không thể tự xác định thành phần gốc đã vượt quá ngưỡng Nyquist trước đó.

Tăng mật độ mẫu khi **thu nhận** có thể giữ được thêm băng tần nếu cảm biến và bộ lọc hỗ trợ; tăng mật độ mẫu bằng **nội suy sau khi dữ liệu đã mất thông tin** là việc khác.

## 6. Aliasing trong hình ảnh: răng cưa và họa tiết moiré

Với hình ảnh, vấn đề tương tự xảy ra theo **không gian**. Những vạch sọc quá sít, lưới cửa sổ, vải dệt hay các đường chéo có cấu trúc biến đổi nhanh hơn mức lưới pixel ghi được.

Khi lấy mẫu trực tiếp trên lưới quá thưa, các chi tiết nhỏ có thể:

- Biến mất hoặc biến thành cấu trúc có hướng/kích thước khác.
- Tạo **răng cưa** (*jaggies*) dọc cạnh chéo.
- Tạo dải vân giả **moiré** khi hai cấu trúc lặp tương tác với nhau.

### 6.1. Một ví dụ xuống mẫu ảnh nhị phân

Xét ảnh xám 4 × 4 có ô sáng và tối xen kẽ:

~~~text
  0 255   0 255
255   0 255   0
  0 255   0 255
255   0 255   0
~~~

Nếu giảm về 2 × 2 bằng cách **lấy đúng pixel ở tọa độ chẵn** mỗi chiều, kết quả:

~~~text
0 0
0 0
~~~

Ảnh biến thành toàn màu tối dù ảnh ban đầu có một nửa ô sáng. Đây là ví dụ về **aliasing theo không gian** do lấy mẫu thưa và chọn lệch pha.

Nếu trước khi giảm kích thước, ta tính trung bình mỗi khối 2 × 2, kết quả gần mức xám trung tính:

~~~text
128 128
128 128
~~~

Ví dụ Python:

~~~python
pixels = [
    [0 if (x + y) % 2 == 0 else 255 for x in range(4)]
    for y in range(4)
]

naive = [row[::2] for row in pixels[::2]]
averaged = [
    [
        round(sum(
            pixels[2 * y + dy][2 * x + dx]
            for dy in range(2)
            for dx in range(2)
        ) / 4)
        for x in range(2)
    ]
    for y in range(2)
]

assert naive == [[0, 0], [0, 0]]
assert averaged == [[128, 128], [128, 128]]
~~~

Phép trung bình khối là một mô hình bộ lọc đơn giản để **làm giảm biến thiên nhanh trước khi xuống mẫu**. Nó không phải giải pháp chất lượng cao cho mọi ảnh: bộ lọc thực tế có thể dùng các nhân khác nhau, xử lý biên, chọn thang và làm việc ở **miền ánh sáng tuyến tính** để có độ chính xác màu tốt hơn. Trong ảnh sRGB, lấy trung bình trực tiếp giá trị mã hóa thường không tương đương với trung bình lượng ánh sáng vật lý.

### 6.2. Vì sao không thể vừa giữ mọi chi tiết vừa giảm số pixel?

Giả sử ảnh được mô tả bằng các mẫu độ sáng dày đặc. Khi giảm số vị trí lấy mẫu, ta buộc phải loại bỏ hoặc tổng hợp một phần biến thiên không gian. Nếu cố giữ các thành phần quá cao so với mật độ lưới mới, chúng có thể **biến thành họa tiết giả** thay vì đơn giản biến mất.

Do đó, khi tạo ảnh xem trước (*thumbnail*), hệ thống thường:

1. Lọc nội dung để hạn chế các thành phần không gian quá mịn so với ảnh đích.
2. Lấy mẫu lại trên lưới pixel nhỏ hơn.
3. Mã hóa/lưu ảnh kích thước mới.

Đánh đổi là ảnh nhỏ mượt và ổn định hơn nhưng **ít chi tiết thực sự hơn**. Đây là lựa chọn hợp lý cho ảnh danh sách khóa học, nhưng không thể dùng thay ảnh gốc khi người học cần phóng lớn để đọc chữ rất nhỏ.

## 7. Đánh đổi chính: độ phân giải, độ sâu bit, chất lượng và dung lượng

### 7.1. Tăng số pixel hoặc sample rate

Nếu các yếu tố khác giữ nguyên:

- Gấp đôi **chiều rộng và chiều cao** ảnh làm số pixel tăng **bốn lần**.
- Gấp đôi **sample rate** của PCM làm số mẫu/giây và bitrate thô tăng **hai lần**.
- Gấp đôi **số kênh** âm thanh làm dữ liệu PCM thô tăng **hai lần**.
- Đổi 8 bit sang 16 bit **mỗi mẫu** làm dung lượng dữ liệu thô tăng **hai lần**, đồng thời tăng số mức biểu diễn từ 256 lên 65.536.

Tuy nhiên, mức độ cải thiện có ý nghĩa hay không tùy **đặc điểm nguồn, cảm biến, phương pháp xử lý và nhu cầu sử dụng**. Nguồn không chứa thành phần tần số cao hơn không nhất thiết trở nên hữu ích hơn chỉ vì được lấy mẫu nhanh hơn.

### 7.2. Bảng so sánh các quyết định

| Thay đổi | Lợi ích tiềm năng | Chi phí / hạn chế |
| --- | --- | --- |
| Tăng độ phân giải ảnh | Ghi hoặc hiển thị được thêm chi tiết không gian khi nguồn hỗ trợ | Tăng bộ nhớ, thời gian xử lý, dữ liệu truyền; phụ thuộc quang học và màn hình. |
| Tăng độ sâu bit ảnh | Giảm sai số lượng tử trong quy trình thích hợp, hữu ích khi chỉnh sửa dải sáng | Tăng dung lượng thô, yêu cầu hỗ trợ định dạng và quy trình màu. |
| Tăng sample rate âm thanh | Cho phép biểu diễn dải tần cao hơn hoặc dễ thiết kế lọc trong một số quy trình | Tăng dữ liệu, tải xử lý; không khắc phục nguồn đã nhiễu. |
| Tăng bit depth PCM | Thêm độ phân giải biên độ và biên độ dự phòng trong quy trình thích hợp | Tăng dữ liệu thô; chất lượng cuối còn tùy phần thu và phát. |
| Dùng mono thay stereo | Giảm dung lượng và thông lượng thô | Mất thông tin khác biệt giữa các kênh. |
| Nén không mất dữ liệu | Giảm dung lượng mà khôi phục chính xác dữ liệu gốc ở cấp biểu diễn được nén | Mức nén phụ thuộc nội dung, có chi phí tính toán và định dạng. |
| Nén có mất dữ liệu | Giảm bitrate đáng kể trong nhiều trường hợp | Mất thông tin không khôi phục chính xác; có thể xuất hiện artefact. |
| Giảm độ phân giải/số mẫu | Giảm dung lượng, băng thông, chi phí xử lý | Mất chi tiết; phải lọc phù hợp để tránh aliasing. |

### 7.3. Phân biệt mất mát do lấy mẫu và mất mát do nén

Ví dụ, một bản ghi giọng nói được thu 48 kHz PCM có thể được nén thành tệp **FLAC** (không mất dữ liệu) hoặc **Opus/AAC** (có mất dữ liệu theo thiết kế codec).

- **FLAC** có thể tái tạo đúng dãy mẫu PCM đầu vào đã cung cấp cho bộ mã hóa, nhưng không lấy lại chi tiết âm học bị bỏ lỡ khi micro hoặc ADC ghi nhận.
- **Opus/AAC** có thể dùng mô hình cảm nhận âm thanh để bỏ bớt thông tin, đạt bitrate thấp hơn; sau giải mã, dãy mẫu thường **không giống hoàn toàn** dãy nguồn.
- **Đổi sample rate** hoặc **lượng tử hóa lại** là các biến đổi riêng, có thể diễn ra trước hoặc sau nén và gây thêm mất mát nếu không được xử lý phù hợp.

Tương tự, PNG thường lưu chính xác dữ liệu pixel đã mã hóa trong ảnh raster không mất dữ liệu; JPEG thông thường dùng nén có mất dữ liệu. Tệp PNG có thể lớn hoặc nhỏ tùy độ phức tạp nội dung và cấu trúc tệp, nên không thể suy ra dung lượng chỉ từ phần mở rộng.

## 8. Video bổ sung một trục lấy mẫu: thời gian

Video là chuỗi khung hình theo thời gian, thường kèm âm thanh. Ngoài mật độ pixel mỗi khung, ta còn có **frame rate** (khung hình/giây, fps).

Ví dụ, video 1.920 × 1.080 ở 30 fps có:

\[
1\,920\times1\,080\times30=62\,208\,000
\]

vị trí pixel được biểu diễn mỗi giây. Nếu giả định mỗi vị trí lưu **RGB 24 bit không nén**, dữ liệu pixel thô là:

\[
62\,208\,000\times3
=186\,624\,000\ \text{byte/s}
\approx186{,}62\ \text{MB/s}.
\]

Con số này chưa tính âm thanh, thông tin đồng bộ, metadata, padding hoặc nén. Video thực tế thường dùng mã hóa màu, lấy mẫu chroma và nén theo khung/theo thời gian, nên bitrate truyền thấp hơn rất nhiều so với mô hình RGB thô này.

### 8.1. Frame rate và motion blur

Ở 30 fps, các khung được đặt cách nhau trung bình \(1/30\) giây nếu nhịp đều; ở 60 fps, khoảng đó còn \(1/60\) giây. Tăng fps có thể mô tả chuyển động mượt hơn và thay đổi yêu cầu xử lý/băng thông, nhưng không tự loại bỏ mọi hiện tượng nhòe.

**Motion blur** còn phụ thuộc thời gian phơi sáng của mỗi khung. Hình ảnh quay vật thể chuyển động nhanh với phơi sáng dài có thể nhòe dù fps cao. Ngược lại, phơi sáng rất ngắn có thể tạo hình sắc từng khung nhưng chuyển động hiển thị bị giật nếu fps thấp.

**Aliasing theo thời gian** trong video có thể khiến bánh xe quay nhanh trông như quay chậm hoặc quay ngược. Đây là họ hàng của aliasing trong âm thanh: cùng một tập mẫu có thể phù hợp với nhiều chuyển động liên tục khác nhau.

### 8.2. Đồng bộ âm thanh và hình ảnh

Một bài giảng trực tuyến có thể thu video 30 fps và audio 48 kHz. Hai luồng có **đơn vị đo và nhịp mẫu khác nhau**, nên hệ thống thường phải lưu dấu thời gian, quản lý bộ đệm và đồng bộ khi phát.

Nếu âm thanh phát sớm hoặc muộn so với hình miệng người nói, người dùng cảm thấy lệch đồng bộ dù riêng từng luồng có thể được giải mã đúng. Đây là vấn đề **biểu diễn thời gian và vận hành hệ thống**, không chỉ của định dạng tệp.

## 9. Khi chọn tham số cho một nền tảng học tập

Không có một cấu hình “cao nhất là tốt nhất” cho mọi nội dung. Xét ba sản phẩm của cùng hệ thống:

| Loại nội dung | Ưu tiên | Câu hỏi cần giải trước khi chọn cấu hình |
| --- | --- | --- |
| Ảnh thumbnail khóa học | Tải nhanh, đủ rõ ở kích thước hiển thị | Hiển thị ở bao nhiêu pixel? Có cần ảnh phiên bản mật độ cao cho màn hình sắc nét? |
| Ảnh tài liệu có chữ nhỏ hoặc công thức | Đọc được chi tiết khi phóng to | Nguồn có đủ nét? Nên dùng raster độ phân giải cao, PDF/vector hay nhiều mức phóng? |
| Ghi âm giọng nói | Dễ nghe, rõ lời, dung lượng phù hợp | Thu mono hay stereo? Tiếng ồn và micro thế nào? Codec, bitrate và mức trễ cần gì? |
| Bài giảng trực tuyến có video | Đồng bộ tiếng–hình, ổn định trên mạng biến động | Độ phân giải, fps, bitrate và cơ chế thích ứng theo băng thông? |

### 9.1. Trường hợp A — tạo ảnh xem trước

Giả sử ảnh nguồn rộng 4.000 pixel và giao diện chỉ hiển thị rộng 400 pixel. Truyền toàn bộ ảnh gốc mỗi lần tải danh sách có thể tạo chi phí không cần thiết.

Một chiến lược hợp lý là:

1. Xác định kích thước hiển thị và mật độ điểm ảnh mục tiêu.
2. Tạo một hoặc nhiều kích thước ảnh đích theo thiết kế giao diện.
3. Dùng lọc xuống mẫu để hạn chế aliasing trên chữ, cạnh chéo và họa tiết.
4. Mã hóa bằng định dạng phù hợp loại nội dung và mức hỗ trợ của thiết bị.
5. Đánh giá đồng thời độ rõ và dung lượng **trên những ảnh thật của hệ thống**.

Ảnh gốc vẫn cần được giữ nếu nghiệp vụ yêu cầu xem chi tiết hoặc dùng cho các phiên bản khác. Việc tạo thumbnail là một bước **biến đổi biểu diễn để tiết kiệm tài nguyên**, không phải khôi phục chi tiết mới.

### 9.2. Trường hợp B — ghi âm một buổi học

Giả sử cần ghi giọng một giảng viên trong phòng học. Với nguồn giọng nói và ưu tiên lưu trữ, mono có thể đủ nếu không cần phân biệt nhiều vị trí trong không gian. Có thể thu PCM với thông số phù hợp, rồi nén bằng codec âm thanh tương ứng với yêu cầu chất lượng, thiết bị và nền tảng.

Cần kiểm tra chất lượng micro, mức gain, clipping, tiếng ồn và không gian thu trước khi tăng sample rate hoặc bit depth. Việc nâng tần số lấy mẫu từ 48 kHz lên 96 kHz **làm dữ liệu PCM thô tăng gấp đôi** ở cùng số kênh và bit depth, nhưng không đảm bảo tiếng nói dễ nghe hơn nếu nguồn thu hoặc môi trường là nút thắt chính.

### 9.3. Trường hợp C — truyền bài giảng qua mạng

Ứng dụng phải cân bằng ba nhóm mục tiêu:

- **Chất lượng cảm nhận:** chữ trên slide có dễ đọc, giọng nói có rõ, chuyển động có tự nhiên?
- **Băng thông và độ trễ:** mạng người học có truyền kịp lượng dữ liệu mà không tích lũy bộ đệm quá nhiều?
- **Chi phí hệ thống:** CPU/GPU mã hóa–giải mã, bộ nhớ đệm, lưu trữ và chi phí máy chủ/CDN.

Có thể tạo nhiều mức chất lượng và chuyển đổi thích ứng theo điều kiện mạng. Tuy nhiên, lựa chọn chính xác cần dựa trên phép đo, ví dụ tỷ lệ dừng hình, thời gian chờ, độ rõ của chữ và mức sử dụng tài nguyên, thay vì chỉ nhìn thông số 1080p hay 60 fps.

## 10. Độ trễ: những đánh đổi ngoài dung lượng

Khi xử lý âm thanh theo các khối mẫu (*buffer*), thời lượng của một khối là:

\[
T_{\text{buffer}}=\frac{N}{f_s},
\]

với \(N\) là số **mẫu trên mỗi kênh** trong một khối. Ví dụ ở 48 kHz:

| Kích thước khối | Thời lượng mẫu trong khối |
| ---: | ---: |
| 128 mẫu | \(128/48.000\approx2{,}67\) ms |
| 256 mẫu | \(\approx5{,}33\) ms |
| 1.024 mẫu | \(\approx21{,}33\) ms |

Đây là **thời lượng dữ liệu chứa trong một khối**, không phải cam kết độ trễ âm thanh đầu cuối của thiết bị. Độ trễ thực tế còn gồm ADC/DAC, lịch xử lý hệ điều hành, driver, codec, số lượng buffer và truyền mạng.

Khối nhỏ có thể giảm thời gian chờ gom dữ liệu và giúp phản hồi nhanh hơn, nhưng tăng tần suất xử lý/gọi hệ thống, có thể làm hệ thống dễ giật nếu không xử lý đúng hạn. Khối lớn giảm một số chi phí điều phối nhưng thường tăng thời gian đệm. Đây là đánh đổi giữa **độ trễ, hiệu quả xử lý và độ ổn định**.

Trong truyền video, hệ thống cũng có thể tích lũy các khung để mã hóa, giải mã hoặc cân bằng dao động mạng. Do đó, tối ưu chất lượng ảnh đôi khi mâu thuẫn với mục tiêu tương tác thời gian thực.

## 11. Sai lầm thường gặp khi đọc thông số

| Nhận định dễ nhầm | Điều chính xác hơn |
| --- | --- |
| “Ảnh nhiều megapixel luôn đẹp hơn.” | Độ phân giải là một yếu tố; ống kính, cảm biến, nhiễu, xử lý, màu và cách hiển thị cũng quan trọng. |
| “48 kHz nghĩa là bản ghi chứa âm 48 kHz.” | 48 kHz là **số mẫu/giây/kênh**; ngưỡng Nyquist là 24 kHz trong mô hình lấy mẫu đều. |
| “24 bit chắc chắn nghe hay hơn 16 bit.” | Bit depth tăng mức biểu diễn; chất lượng cảm nhận phụ thuộc nguồn, xử lý, thiết bị và điều kiện nghe. |
| “Lấy mẫu thưa thì chỉ mất chi tiết, không phát sinh lỗi mới.” | Có thể xuất hiện **aliasing**: họa tiết hoặc tần số giả do thành phần vượt khả năng lưới mẫu. |
| “Phóng ảnh lên 4 lần sẽ có thêm chi tiết.” | Nội suy thêm pixel, không tự tạo lại thông tin vật lý chưa được ghi. |
| “Nén không mất dữ liệu có nghĩa không mất thông tin vật lý.” | Chỉ khôi phục chính xác **dữ liệu đầu vào codec**; mọi mất mát trước bước nén vẫn tồn tại. |
| “Kích thước ảnh quyết định kích thước tệp JPEG.” | Kích thước, nội dung, chất lượng nén, màu và metadata đều ảnh hưởng. |
| “Bitrate âm thanh là sample rate.” | Bitrate có đơn vị bit/giây; sample rate có đơn vị mẫu/giây/kênh. |
| “Chỉ cần tăng sample rate sau khi thu là sửa được aliasing.” | Một khi đã alias khi thu, không thể suy ra chắc chắn tín hiệu gốc chỉ từ các mẫu đó. |
| “Tăng fps chắc chắn làm hết nhòe chuyển động.” | Motion blur còn phụ thuộc thời gian phơi sáng và xử lý khung hình. |

## 12. Phương pháp suy luận khi thiết kế biểu diễn

Trước khi chọn thông số, nên đi theo một trình tự có thể kiểm tra:

### Bước 1 — Mô tả tín hiệu cần giữ

Đó là giọng nói, nhạc cụ, ảnh chụp, văn bản nhỏ hay video chuyển động? Người dùng cần phân biệt thông tin nào? Ví dụ, ảnh chữ trên bảng phải giữ **nét và độ tương phản ký tự**; âm thanh ghi chú cần ưu tiên **khả năng hiểu lời**.

### Bước 2 — Xác định cách lấy mẫu và giả thiết

Tín hiệu có băng tần hữu ích nào? Ảnh có họa tiết nhỏ hơn kích thước pixel đích không? Có cần lọc trước khi giảm sample rate hoặc giảm độ phân giải ảnh không? Không nên suy ra tín hiệu ban đầu có thể khôi phục hoàn toàn nếu chưa có giả thiết giới hạn băng tần.

### Bước 3 — Chọn độ sâu bit và biểu diễn giá trị

Hỏi mỗi mẫu cần những mức phân biệt nào, dữ liệu có thể bị clipping hay không, có cần giữ dải sáng khi chỉnh sửa, và định dạng màu hoặc PCM được quy định thế nào. Đừng bỏ qua việc **bit depth** và **sample rate** giải quyết hai vấn đề khác nhau.

### Bước 4 — Ước lượng chi phí thô

Dùng công thức số pixel × bit/kênh × số kênh; hoặc mẫu/giây × bit/mẫu × kênh × thời lượng. Viết rõ đơn vị bit, byte, MB và MiB. Ước lượng này là cơ sở để tính băng thông/bộ nhớ, sau đó mới đo tác dụng của codec và container.

### Bước 5 — Chọn lọc, nén và cơ chế truyền

Khi xuống mẫu, lọc chống aliasing thích hợp. Khi chọn codec, đánh giá mất mát cho nội dung cụ thể. Khi truyền mạng, cân nhắc độ trễ, bộ đệm, khả năng thay đổi bitrate và hỗ trợ của thiết bị.

### Bước 6 — Đo cả chất lượng lẫn vận hành

Đừng chỉ đo kích thước file. Kiểm tra mức rõ của chữ, chi tiết ảnh, artefact nén, khả năng hiểu lời, độ đồng bộ âm–hình, thời gian tải, CPU, RAM và lượng dữ liệu qua mạng.

## 13. Bài tập có hướng dẫn giải

### Bài tập 1 — Tính dung lượng ảnh

Một ảnh raster 1.280 × 720, RGB 8 bit/kênh, không alpha, không padding và không nén, cần bao nhiêu byte để lưu dữ liệu pixel?

**Giải:** \(1.280\times720\times3=2.764.800\) byte, tương đương khoảng \(2{,}64\) MiB. Nếu có kênh alpha 8 bit, dữ liệu thô thành \(1.280\times720\times4=3.686.400\) byte. Kích thước tệp thực tế còn phụ thuộc định dạng và cấu trúc lưu trữ.

### Bài tập 2 — Tính bitrate PCM

Âm thanh mono, 44,1 kHz, PCM 16 bit, thời lượng 10 giây có tốc độ bit và dung lượng mẫu thô là bao nhiêu?

**Giải:**

\[
R=44.100\times16\times1=705.600\ \text{bit/s}.
\]

\[
S=705.600\times10/8=882.000\ \text{byte}.
\]

Nếu chuyển sang stereo cùng thông số, dữ liệu mẫu thô tăng gấp đôi thành 1.764.000 byte cho 10 giây.

### Bài tập 3 — Phát hiện alias

Sóng sin 9 kHz được lấy mẫu ở 12 kHz. Tần số Nyquist là bao nhiêu? Có đảm bảo tái tạo sóng gốc không?

**Giải:** Nyquist bằng \(12/2=6\) kHz. Thành phần 9 kHz vượt ngưỡng, có thể tạo alias 3 kHz với đảo pha trong cách biểu diễn đã phân tích. Không thể tái tạo duy nhất sóng gốc từ các mẫu nếu thiếu giả thiết bổ sung.

### Bài tập 4 — Ảnh 4K có gấp đôi dữ liệu 1080p không?

Giả sử 4K UHD là 3.840 × 2.160 và Full HD là 1.920 × 1.080, cùng số kênh và bit depth. Tỷ lệ số pixel là bao nhiêu?

**Giải:** mỗi chiều của 4K UHD gấp đôi Full HD, nên tổng số pixel **gấp bốn lần**. Dung lượng **pixel thô** cũng gấp bốn nếu quy cách lưu như nhau. Dung lượng nén có thể không tăng đúng bốn lần.

### Bài tập 5 — Downsample một tín hiệu

Một bản ghi số ở 48 kHz chứa thành phần 15 kHz. Muốn giảm xuống 24 kHz, có thể chỉ giữ lại mỗi mẫu thứ hai không?

**Giải:** không nên làm trực tiếp nếu muốn tránh alias. Sample rate mới có ngưỡng Nyquist 12 kHz, trong khi thành phần 15 kHz vượt ngưỡng này. Cần lọc thông thấp trước khi giảm mẫu; bộ lọc thực tế phải có vùng chuyển tiếp và mức suy giảm đủ phù hợp.

### Bài tập 6 — Chọn ảnh cho tài liệu học tập

Hai ảnh cùng có độ phân giải 1.920 × 1.080. Ảnh A chụp từ camera bị rung và chữ mờ; ảnh B chụp rõ, độ tương phản tốt. Có thể kết luận chúng cung cấp lượng thông tin đọc chữ như nhau không?

**Giải:** không. Cùng lưới pixel không đồng nghĩa cùng thông tin hữu ích. Rung, nhòe, nhiễu, lấy nét, tương phản, cảm biến và nén đều ảnh hưởng khả năng nhận diện chữ.

### Bài tập 7 — Tính thời lượng một buffer

Một hệ thống âm thanh chia thành các khối 240 mẫu/kênh ở 48 kHz. Mỗi khối chứa bao nhiêu mili-giây âm thanh?

**Giải:** \(240/48.000=0{,}005\) giây, tức **5 ms**. Đây là thời lượng mẫu trong một khối; độ trễ đầu cuối còn gồm những thành phần khác.

### Bài tập 8 — Nén và chuyển đổi biểu diễn

Một ảnh gốc được giảm từ 4.000 × 3.000 xuống 800 × 600 bằng lọc thích hợp, rồi lưu thành PNG. Tệp PNG có phải chứa đủ thông tin để khôi phục lại chính xác ảnh gốc 4.000 × 3.000 không?

**Giải:** không. PNG có thể giữ chính xác **ảnh 800 × 600 đã tạo**, nhưng quá trình giảm kích thước trước đó đã loại hoặc tổng hợp một phần thông tin. Nén không mất dữ liệu không đảo ngược được phép giảm mẫu có mất mát.

## 14. Những liên hệ với các lĩnh vực khác của khoa học máy tính

| Khái niệm nền tảng | Liên hệ với lấy mẫu và biểu diễn |
| --- | --- |
| **Hàm và dãy số** | Tín hiệu liên tục \(x(t)\) được biến thành dãy \(x[n]\); ảnh được mô tả bằng mảng hai chiều. |
| **Số nhị phân và cấu trúc dữ liệu** | Mỗi mẫu lượng tử được mã hóa bằng bit; ảnh là mảng pixel; PCM là chuỗi mẫu theo thời gian. |
| **Thuật toán** | Lọc, nội suy, đổi sample rate, biến đổi màu, nén, giải nén. |
| **Độ phức tạp** | Ảnh nhiều pixel và âm thanh nhiều mẫu đòi hỏi nhiều phép tính và bộ nhớ hơn; codec có chi phí riêng. |
| **Hệ điều hành và phần cứng** | Driver, ADC/DAC, GPU, bộ đệm, luồng xử lý thời gian thực ảnh hưởng ghi và phát. |
| **Cơ sở dữ liệu và lưu trữ** | Metadata, phiên bản ảnh, thumbnail và tệp media cần được tổ chức, sao lưu và truy xuất. |
| **Mạng** | Bitrate, băng thông, độ trễ, dao động mạng, buffering và đồng bộ quyết định trải nghiệm truyền phát. |
| **Kiểm thử và đặc tả** | Chất lượng cần được mô tả bằng mục tiêu có thể đo, như khả năng đọc chữ, độ rõ lời và thời gian chờ. |

### Khung ghi nhớ

~~~text
Tín hiệu nào cần giữ?
        |
        v
Lấy mẫu đủ dày và lọc để tránh aliasing?
        |
        v
Độ sâu bit có đủ cho mức chính xác cần thiết?
        |
        v
Biểu diễn màu / kênh / codec có phù hợp?
        |
        v
Chi phí lưu, truyền, tính toán và độ trễ có chấp nhận được?
        |
        v
Đo lại trên dữ liệu và thiết bị thật
~~~

Điểm mấu chốt: **lấy mẫu quyết định mật độ thông tin theo thời gian hoặc không gian; lượng tử hóa quyết định mức phân biệt của giá trị đo; mã hóa và nén quyết định cách lưu và truyền chúng**. Các lựa chọn này cùng tạo nên những đánh đổi không tránh khỏi giữa thông tin giữ lại và tài nguyên cần dùng. Hiểu sự khác biệt giúp ta lựa chọn đúng cho ảnh, âm thanh, video và các hệ thống thực tế, thay vì dựa vào quan niệm “càng nhiều pixel, càng nhiều kHz hay càng nhiều bit thì chắc chắn càng tốt”.
