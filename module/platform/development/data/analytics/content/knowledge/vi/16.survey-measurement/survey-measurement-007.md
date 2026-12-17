# Đọc bảng chéo theo đúng mẫu số và tránh công bố nhóm quá nhỏ

Trong **Data Analytics**, bảng chéo (*cross-tabulation*, thường gọi **crosstab**) là cách nhanh để trả lời những câu hỏi như: **“Khách hàng mới có hài lòng ít hơn khách quay lại không?”**, **“Trong những người hài lòng, nhóm nào chiếm nhiều nhất?”** hay **“Tỷ lệ hài lòng chung là bao nhiêu?”** Nhưng chỉ một bảng đếm có thể cho ra nhiều loại phần trăm khác nhau. Nếu không nói rõ **mẫu số**, người đọc có thể diễn giải đúng phép chia thành **một kết luận kinh doanh sai**.

Bảng chéo còn đặt ra hai rủi ro khác: nhóm nhỏ có tỷ lệ dao động mạnh, và việc công bố số lượng chi tiết có thể **tiết lộ thông tin của những người thuộc nhóm rất ít thành viên**. Chỉ che một ô nhỏ chưa chắc đủ, vì người đọc có thể lấy **tổng trừ các ô còn lại** để suy ra ô đó. Vì vậy, kiểm tra **độ tin cậy thống kê** và **an toàn công bố** phải được thực hiện **trước** khi chuyển bảng khảo sát vào dashboard, báo cáo công khai hoặc tài liệu chia sẻ cho đối tác.

Bài thuộc chương **Đo lường trong khảo sát** này hướng dẫn chọn mẫu số theo câu hỏi, xử lý câu trả lời thiếu, phân biệt số đếm có trọng số và không trọng số, kiểm soát nhóm nhỏ, cùng ví dụ **Python/pandas** có thể tự thực hành. Mục tiêu cuối cùng là đưa ra nhận định phân khúc có căn cứ, không chỉ tạo một bảng phần trăm đẹp mắt.

> **Dữ liệu giả định để học tập:** tất cả nhóm, số lượng và kết quả khảo sát trong bài đều là dữ liệu tổng hợp tự tạo, **không phải thông tin của người thật**. Những ngưỡng công bố được nêu bên dưới chỉ là **quy tắc minh họa**, không phải tiêu chuẩn bảo mật hoặc quy định pháp luật áp dụng cho mọi tổ chức. Với dữ liệu thực, phải theo chính sách bảo vệ dữ liệu và thẩm quyền phê duyệt của tổ chức.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **đơn vị khảo sát**, **khung mẫu**, **số người được mời**, **số người tham gia** và **số câu trả lời hợp lệ**.
2. Phân biệt **phần trăm theo hàng**, **theo cột**, **theo tổng bảng** và **theo mẫu đã trả lời câu hỏi**.
3. Xử lý đúng **không trả lời câu hỏi**, **không thuộc đối tượng được hỏi**, **không tham gia khảo sát** và **giá trị 0 thực sự**.
4. Đọc bảng có **trọng số khảo sát** mà không đánh đồng **tổng trọng số** với **số người thực tế**.
5. Nhận diện một ước lượng của nhóm có **mẫu số nhỏ**, hiểu giới hạn của khoảng tin cậy và các ngưỡng gắn cờ.
6. Thiết kế bảng xuất bản chống suy ngược ô nhỏ qua **tổng hàng/cột, phần trăm, các lát cắt khác và công bố lặp lại**.
7. Viết kiểm tra bằng pandas và trình bày kết luận đúng phạm vi, không khẳng định quan hệ nhân quả từ khảo sát quan sát.

## 2. Bắt đầu bằng câu hỏi, không bắt đầu bằng phép chia

Giả sử khảo sát hỏi một câu lựa chọn đơn:

> **“Bạn có hài lòng với trải nghiệm gần đây không?”** Các phương án: **Có**, **Không**, hoặc người tham gia **không trả lời câu này**.

Người trả lời được phân thành **khách mới**, **khách quay lại**, **nhóm VIP** theo một quy tắc phân loại đã cố định. Trong dữ liệu minh họa, một người chỉ thuộc **một** nhóm và được ghi **một phản hồi** cho câu hỏi.

| Câu hỏi kinh doanh | Tử số | Mẫu số phù hợp | Tên nên ghi trong báo cáo |
| --- | --- | --- | --- |
| “Trong **khách mới trả lời câu hỏi**, bao nhiêu phần trăm hài lòng?” | Số khách mới trả lời **Có** | Khách mới trả lời **Có hoặc Không** | Tỷ lệ hài lòng **trong khách mới có câu trả lời hợp lệ** |
| “Trong **những người hài lòng**, khách mới chiếm bao nhiêu?” | Khách mới trả lời **Có** | **Tất cả người trả lời Có** | Tỷ trọng khách mới **trong nhóm hài lòng** |
| “Trong **mọi người tham gia khảo sát**, bao nhiêu người chọn Có?” | Tổng trả lời **Có** | Tất cả **người đã tham gia**, kể cả bỏ trống câu hỏi | Tỷ lệ **ghi nhận câu trả lời Có** trên người tham gia |
| “Trong **những người được mời**, bao nhiêu phần trăm tham gia?” | Số người tham gia | Tổng số người **được mời hợp lệ** | Tỷ lệ tham gia khảo sát |
| “Trong **những người có phản hồi hợp lệ**, bao nhiêu phần trăm hài lòng?” | Tổng trả lời **Có** | Tổng trả lời **Có hoặc Không** | Tỷ lệ hài lòng **trong các câu trả lời hợp lệ** |

Đây là **năm câu hỏi khác nhau**. Cùng tử số có thể cho phần trăm khác nhau chỉ vì mẫu số thay đổi, và **không thể chọn mẫu số tùy ý để kết quả trông tốt hơn**.

### 2.1. Ba khái niệm của “không có câu trả lời”

- **Unit nonresponse — không tham gia:** người được mời nhưng không thực hiện khảo sát. Không có dòng trả lời câu hỏi để tính tỷ lệ hài lòng.
- **Item nonresponse — đã tham gia nhưng bỏ trống câu hỏi:** người có mặt trong khảo sát nhưng không chọn Có/Không. Phải giữ dấu vết thiếu khi tính mẫu số.
- **Không áp dụng hoặc không được hỏi theo nhánh:** người thuộc đường đi khác của bảng hỏi, không nằm trong tập đủ điều kiện của câu này. Không được gộp một cách mù quáng với “bỏ trống” rồi nói họ từ chối trả lời.

Một trường dữ liệu bằng **0** (ví dụ điểm đánh giá 0 trên thang 0–10) có thể là **câu trả lời hợp lệ**, không phải missing. Với câu Có/Không hiện tại, cách mã hóa trả lời phải được công bố rõ; không suy ý nghĩa từ `0`, `1`, chuỗi rỗng hay `NA` nếu chưa có từ điển biến.

## 3. Dữ liệu minh họa: ba nhóm và một nhóm rất nhỏ

Giả sử trong một kỳ khảo sát:

- **320 người được mời hợp lệ**.
- **208 người tham gia**, mỗi người chỉ có một phản hồi cấp người.
- Trong số 208 người, **188 người chọn Có hoặc Không**, còn **20 người bỏ trống câu hỏi**.
- Mọi người trong bảng đều **được hỏi** câu hài lòng; không có nhánh “không áp dụng” trong ví dụ.

### 3.1. Bảng đếm nội bộ, chưa được phép công bố chi tiết

| Phân khúc | Có | Không | Bỏ trống | Tổng người tham gia | Trả lời hợp lệ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Khách mới | 36 | 72 | 12 | **120** | **108** |
| Khách quay lại | 54 | 18 | 8 | **80** | **72** |
| VIP | 7 | **1** | 0 | **8** | **8** |
| **Tổng** | **97** | **91** | **20** | **208** | **188** |

**Cảnh báo:** Dòng VIP chỉ có **8 người**, trong đó ô **Không = 1**. Bảng trên dùng để **học phép tính trong một tình huống giả định**, **không phải mẫu bảng được phép xuất bản với số liệu thật**. Phần 9 sẽ chỉ ra vì sao che riêng ô 1 mà vẫn giữ các tổng không đủ an toàn.

Những kiểm tra nền:

\[
97+91+20=208,\qquad
97+91=188,\qquad
120+80+8=208.
\]

Tỷ lệ **tham gia khảo sát** là:

\[
\frac{208}{320}=\boxed{65\%}.
\]

Tỷ lệ **trả lời hợp lệ cho câu hài lòng trong số người tham gia**:

\[
\frac{188}{208}\times100
\approx\boxed{90{,}38\%}.
\]

Phần còn thiếu của câu hỏi là \(20/208\approx9{,}62\%\) số người đã tham gia, **không phải** tỷ lệ không tham gia khảo sát. Vì bảng không cung cấp số người được mời **theo từng phân khúc**, không thể tính tỷ lệ tham gia riêng cho khách mới, khách quay lại hay VIP.

## 4. Đọc đúng mẫu số theo hàng: “Trong từng nhóm, bao nhiêu người hài lòng?”

Khi hỏi **“Trong khách mới, bao nhiêu phần trăm hài lòng?”**, ta thường cần **phần trăm theo hàng**, với mẫu số là **số người của chính nhóm đó có câu trả lời hợp lệ**.

\[
p_{\mathrm{yes}\mid g}
=\frac{n(g,\mathrm{Có})}
{n(g,\mathrm{Có})+n(g,\mathrm{Không})}.
\]

Từ bảng ở mục 3:

| Nhóm | Số Có | Mẫu số hợp lệ | Tỷ lệ Có **trong nhóm có phản hồi hợp lệ** |
| --- | ---: | ---: | ---: |
| Khách mới | 36 | 108 | **33,33%** |
| Khách quay lại | 54 | 72 | **75,00%** |
| VIP — **không dùng để công bố riêng** | 7 | 8 | **87,50%** |
| **Tổng** | 97 | 188 | **51,60%** |

Ví dụ:

\[
P(\mathrm{Có}\mid\mathrm{Khách\ mới,\ trả\ lời\ hợp\ lệ})
=\frac{36}{108}=\frac13\approx33{,}33\%.
\]

Đây **không phải** xác suất một khách mới được chọn ngẫu nhiên từ toàn bộ khách hàng của doanh nghiệp sẽ hài lòng. Mẫu khảo sát phải đại diện, cách chọn mẫu phải phù hợp, và vấn đề không phản hồi phải được đánh giá trước khi mở rộng kết luận.

### 4.1. Nếu mẫu số gồm cả người bỏ trống thì sao?

Trong **120 khách mới tham gia**, chỉ 36 người thực sự chọn Có:

\[
\frac{36}{120}=\boxed{30\%}.
\]

Kết quả **30%** trả lời một câu khác: **“Trong mọi khách mới tham gia, bao nhiêu phần trăm đã ghi nhận Có?”** Nó không đồng nghĩa với **tỷ lệ hài lòng ở những người trả lời hợp lệ** là **33,33%**.

Nếu người không trả lời có xu hướng không hài lòng hơn, tính trên 108 người hợp lệ có thể làm tỷ lệ hài lòng **cao hơn mức thực** của toàn bộ 120 người. Nếu họ có xu hướng hài lòng hơn, có thể ngược lại. **Không có dữ liệu bổ sung thì chưa biết hướng thiên lệch.**

### 4.2. Tỷ lệ “Không” và mức thiếu trong từng nhóm

Trong khách mới có phản hồi hợp lệ, tỷ lệ Không là \(72/108=66{,}67\%\); hai tỷ lệ Có/Không của cùng **mẫu hợp lệ** cộng thành 100%.

Tỷ lệ bỏ trống câu hỏi là:

- Khách mới: \(12/120=10\%\).
- Khách quay lại: \(8/80=10\%\).
- VIP: \(0/8=0\%\), nhưng **không nên dùng riêng tỷ lệ này để tuyên bố một xu hướng ổn định**.
- Toàn bộ người tham gia: \(20/208\approx9{,}62\%\).

Nếu một nhóm chỉ có 0 câu trả lời hợp lệ, tỷ lệ \(n(\mathrm{Có})/n(\mathrm{hợp\ lệ})\) là **không xác định**, không phải 0%. Khi lập trình, để giá trị thiếu và ghi rõ **base = 0**.

## 5. Đọc theo cột: “Trong những người hài lòng, nhóm nào chiếm nhiều nhất?”

Phần trăm theo cột **giữ cố định câu trả lời Có**, rồi hỏi tỷ trọng phân khúc:

\[
p_{g\mid\mathrm{Có}}
=\frac{n(g,\mathrm{Có})}
{\sum_h n(h,\mathrm{Có})}.
\]

Trong ví dụ, tổng số người chọn Có là 97:

| Nhóm | Số Có | Tỷ trọng **trong 97 người chọn Có** |
| --- | ---: | ---: |
| Khách mới | 36 | **37,11%** |
| Khách quay lại | 54 | **55,67%** |
| VIP — không công bố riêng | 7 | **7,22%** |
| **Tổng** | **97** | **100,00%** |

Hai phép tính rất dễ bị đảo nhầm:

\[
P(\mathrm{Có}\mid\mathrm{Khách\ mới,\ hợp\ lệ})
=\frac{36}{108}\approx33{,}33\%,
\]

\[
P(\mathrm{Khách\ mới}\mid\mathrm{Có})
=\frac{36}{97}\approx37{,}11\%.
\]

**33,33% không phải 37,11%.** Trong phép đầu, **điều kiện là nhóm khách mới**; trong phép sau, **điều kiện là đã trả lời Có**. Đây là khác biệt giữa hai xác suất có điều kiện, không phải vấn đề làm tròn số.

Từ bảng này cũng không thể kết luận **khách quay lại có mức hài lòng cao nhất** chỉ vì họ chiếm **55,67% số câu Có**: tỷ trọng trong nhóm Có phụ thuộc **cả quy mô nhóm**. Để so **mức hài lòng trong nhóm**, dùng **tỷ lệ theo hàng** và kiểm tra mẫu số.

## 6. Phần trăm theo tổng bảng: phải chỉ rõ tập nào là “toàn bộ”

Nếu đặt mẫu số là **mọi người tham gia khảo sát**, ô **khách mới + Có** chiếm:

\[
\frac{36}{208}\approx\boxed{17{,}31\%}.
\]

Nếu chỉ dùng **188 người có câu trả lời hợp lệ** làm mẫu số, chính ô đó lại là:

\[
\frac{36}{188}\approx\boxed{19{,}15\%}.
\]

Cả hai phép chia đúng, nhưng **khác quần thể mẫu số**. Khi hiển thị “% tổng”, phải ghi là:

- **% của toàn bộ 208 người đã tham gia**, gồm người bỏ trống câu hỏi; hoặc
- **% của 188 người có câu trả lời hợp lệ**, đã loại 20 người bỏ trống.

Với mẫu số **208 người tham gia**, tổng tỷ lệ **đã chọn Có** là:

\[
\frac{97}{208}\times100\approx\boxed{46{,}63\%},
\]

trong khi **tỷ lệ Có trên câu trả lời hợp lệ** là:

\[
\frac{97}{188}\times100\approx\boxed{51{,}60\%}.
\]

Một dashboard ghi “hài lòng = 51,60%” mà không nói mẫu số **188 câu hợp lệ** có thể bị hiểu nhầm là 51,60% của **208 người tham gia**, hoặc thậm chí của **320 người được mời**. Mỗi kết luận đó mang phạm vi khác nhau.

### 6.1. Tập đủ điều kiện của câu hỏi quan trọng hơn việc bảng có bao nhiêu dòng

Trong khảo sát thật, có thể chỉ những người đã sử dụng tính năng A mới được hỏi mức hài lòng về A. Nếu người chưa dùng A bị ghi `NA` theo **quy tắc nhảy câu**, họ không phải người “không trả lời” một câu đáng lẽ phải trả lời. Phải phân biệt:

1. **Not eligible / not asked:** không có nghĩa vụ trả lời câu này; loại khỏi base hợp lệ theo thiết kế.
2. **Eligible but missing:** đáng lẽ được hỏi, nhưng không có câu trả lời; phải theo dõi item nonresponse.
3. **Valid response:** có câu trả lời thuộc bộ mã hóa được duyệt.

Nếu gộp cả ba thành một `NA` rồi xóa trước khi kiểm tra, người phân tích sẽ không biết tỷ lệ thiếu đến từ **thiết kế bảng hỏi** hay từ **chất lượng phản hồi**.

## 7. Phân biệt số đếm không trọng số và tỷ lệ có trọng số

Khảo sát thực tế có thể lấy mẫu không cân đối giữa phân khúc, vùng hoặc độ tuổi. Khi đó một bản phân tích phục vụ suy luận tổng thể có thể dùng **trọng số khảo sát**, được xây dựng từ xác suất chọn, nonresponse adjustment hoặc calibration theo dữ liệu tham chiếu. **Tỷ lệ có trọng số** không nhất thiết bằng tỷ lệ lấy từ **số người thực tế**.

### 7.1. Một bộ trọng số giả định để thấy tác động

Chỉ nhằm minh họa tính toán, gán trọng số:

| Nhóm | Trọng số mỗi người | Số câu hợp lệ **không trọng số** | Tổng trọng số câu hợp lệ | Trọng số của câu Có |
| --- | ---: | ---: | ---: | ---: |
| Khách mới | 0,5 | 108 | 54 | 18 |
| Khách quay lại | 1,5 | 72 | 108 | 81 |
| VIP | 2,0 | 8 | 16 | 14 |
| **Tổng** | | **188 người** | **178 đơn vị trọng số** | **113 đơn vị trọng số** |

Tỷ lệ Có **không trọng số**, trong câu trả lời hợp lệ:

\[
\hat p_{\mathrm{unweighted}}
=\frac{97}{188}\approx\boxed{51{,}60\%}.
\]

Tỷ lệ Có **có trọng số**, trên cùng tập câu trả lời hợp lệ:

\[
\hat p_{\mathrm{weighted}}
=\frac{\sum_i w_i I(\mathrm{Có}_i)}
{\sum_i w_i}
=\frac{113}{178}
\approx\boxed{63{,}48\%}.
\]

**113 không phải 113 người chọn Có**: đó là **tổng trọng số của những người chọn Có**. Số người thật vẫn là **97**. Trọng số chỉ có giá trị suy luận nếu **quy trình xây dựng và kiểm định trọng số** hợp lệ; các trọng số 0,5/1,5/2 trong bài **không có cơ sở đại diện tổng thể** nên không được kết luận 63,48% là “tỷ lệ hài lòng thật” của thị trường.

### 7.2. Trọng số không làm nhóm nhỏ trở thành nhóm lớn

Nhóm VIP có **8 câu trả lời hợp lệ**, không phải “16 người” chỉ vì tổng trọng số là 16. Việc dùng trọng số cao không tạo thêm người cung cấp thông tin độc lập và **không làm giảm nguy cơ nhận diện nhóm nhỏ**.

Một thước đo sơ bộ của độ biến thiên trọng số là **cỡ mẫu hiệu dụng kiểu Kish**:

\[
n_{\mathrm{eff,Kish}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Trong 188 câu trả lời hợp lệ của ví dụ:

\[
\sum_iw_i=178,
\]

\[
\sum_iw_i^2
=108(0{,}5)^2+72(1{,}5)^2+8(2)^2
=27+162+32=\boxed{221},
\]

\[
n_{\mathrm{eff,Kish}}
=\frac{178^2}{221}\approx\boxed{143{,}37}.
\]

Đây **không phải** cỡ mẫu hiệu dụng đầy đủ cho mọi thiết kế khảo sát. Nó chỉ phản ánh một phần hiệu ứng do **trọng số không đều**, không tự xét phân tầng, cụm, tương quan, không phản hồi hay đặc tính biến khảo sát. Với nhóm VIP có trọng số mỗi người bằng nhau, **n_eff của riêng nhóm vẫn bằng 8**.

### 7.3. Cần công bố những base nào?

Nếu bảng có trọng số được phép công bố, nên ghi:

- **Tỷ lệ có trọng số (%)** và phương pháp trọng số.
- **Mẫu số không trọng số (n)** của mỗi nhóm, theo **người đủ điều kiện và trả lời hợp lệ**.
- **Tỷ lệ thiếu** của câu hỏi và số người có thể bị loại khỏi từng phép tính.
- **Sai số chuẩn/khoảng tin cậy** tính theo **thiết kế khảo sát** khi thực hiện suy luận.
- **Trạng thái đủ điều kiện công bố**, bao gồm an toàn tiết lộ và độ ổn định thống kê.

Đừng thay nhãn `n=8` bằng `n=16` hoặc ẩn đi n không trọng số vì tỷ lệ có trọng số trông mượt hơn.

## 8. Nhóm nhỏ: vấn đề độ tin cậy khác vấn đề tiết lộ thông tin

Có **hai lý do độc lập** để không công bố một phân tích quá chi tiết:

1. **Độ tin cậy thống kê:** tỷ lệ tính từ quá ít người dao động mạnh, đặc biệt khi có vài câu trả lời thay đổi.
2. **An toàn tiết lộ:** số lượng hoặc tổ hợp thuộc tính hiếm có thể cho phép suy ra phản hồi của một cá nhân hoặc một nhóm rất nhỏ.

Một ô có đủ cỡ mẫu để cho ước lượng tương đối ổn định **không đồng nghĩa** an toàn để tiết lộ; ngược lại, ước lượng nhiễu không tự làm nó an toàn.

### 8.1. Vì sao tỷ lệ 87,5% của VIP rất thiếu ổn định?

Trong ví dụ giả định, VIP có **7 câu Có trên 8 người hợp lệ**:

\[
\hat p_{\mathrm{VIP}}=\frac{7}{8}=87{,}5\%.
\]

Chỉ cần **một người** thay câu từ Có thành Không, kết quả thành **6/8 = 75%**, tức giảm **12,5 điểm phần trăm**. Không có dấu hiệu nào từ bảng cho biết con số 87,5% có ổn định ở các kỳ khác hay đại diện cho quần thể VIP ngoài khảo sát hay không.

Nếu giả định **8 quan sát Bernoulli độc lập, chọn mẫu phù hợp**, khoảng **Wilson 95%** minh họa cho tỷ lệ này xấp xỉ **53%–98%**. Khoảng rất rộng, và đó vẫn chưa xét trọng số hay phân cụm. Việc tính được một khoảng **không có nghĩa được phép công bố** tỷ lệ của nhóm nhỏ.

Không có ngưỡng n cố định nào tự đảm bảo độ chính xác: n=30 có thể vẫn không đủ cho tỷ lệ rất hiếm, nhiều cụm phụ thuộc, hoặc yêu cầu độ chính xác cao. **Quy tắc an toàn công bố** cũng không chỉ dựa trên n; cần xét **ô hiếm, mức nhạy cảm, dữ liệu bên ngoài và những lần công bố trước**.

### 8.2. Quy tắc gắn cờ minh họa, không phải chính sách phổ quát

Giả sử nhóm quản trị dữ liệu đặt **quy tắc nội bộ giả định cho bài tập**:

- Không công bố **tỷ lệ riêng của phân khúc có dưới 30 câu trả lời hợp lệ không trọng số**.
- Không công bố **số đếm ô từ 1 đến 4 người** trong bảng phân khúc.
- Không công bố một ô bị che nếu có thể suy ra từ **tổng hàng/cột hoặc bảng khác**; phải có **suppression bổ sung, gộp nhóm hoặc bỏ bảng**.
- Mọi báo cáo được duyệt theo **ngữ cảnh rủi ro và quy định của tổ chức**; ngưỡng 30 và khoảng 1–4 **chỉ để minh họa quy trình ra quyết định**.

Theo quy tắc này, VIP có **base hợp lệ 8 (<30)** và ô Không **bằng 1**, nên **không đủ điều kiện công bố riêng**. Đây là quyết định về **khả năng công bố**, không phải yêu cầu xóa VIP khỏi dữ liệu nghiên cứu có kiểm soát quyền truy cập.

## 9. Chống suy ngược: che một ô nhỏ không đủ

Giả sử bảng chi tiết ở mục 3 được đưa cho người xem, nhưng ô **VIP–Không = 1** được thay bằng dấu `*`. Nếu vẫn công bố:

| Nhóm | Có | Không | Tổng hợp lệ |
| --- | ---: | ---: | ---: |
| Khách mới | 36 | 72 | 108 |
| Khách quay lại | 54 | 18 | 72 |
| VIP | 7 | `*` | 8 |
| **Tổng** | **97** | **91** | **188** |

Người đọc có thể suy ra **ô bị che** theo ít nhất hai cách:

\[
\mathrm{VIP,Không}=8-7=\boxed{1},
\]

hoặc:

\[
\mathrm{VIP,Không}=91-72-18=\boxed{1}.
\]

Như vậy **primary suppression** (chỉ che ô nhỏ) **thất bại**. Cần thêm biện pháp như **secondary/complementary suppression** để các tổng không tiết lộ ô nhỏ; hoặc thay đổi mức chi tiết công bố.

### 9.1. Một cách làm dễ hiểu: gộp nhóm trước khi công bố

Trong tình huống giả định, có thể **gộp khách quay lại và VIP** vào một phân khúc rộng hơn là **“Khách đang hoạt động”**, nếu định nghĩa gộp đó được phê duyệt về nghiệp vụ. Chỉ công bố **bảng gộp mới**, không đồng thời công bố bảng quay lại riêng khiến VIP có thể bị suy ngược.

| Nhóm công bố minh họa | Có | Không | Bỏ trống | Tổng tham gia | Hợp lệ | Tỷ lệ Có trên hợp lệ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Khách mới | 36 | 72 | 12 | 120 | 108 | **33,33%** |
| Khách đang hoạt động (quay lại + VIP) | 61 | 19 | 8 | 88 | 80 | **76,25%** |
| **Tổng** | **97** | **91** | **20** | **208** | **188** | **51,60%** |

Kiểm tra số học:

\[
61=54+7,\quad19=18+1,\quad88=80+8,
\]

\[
\frac{61}{80}=\boxed{76{,}25\%}.
\]

Bảng gộp tránh công bố **dòng VIP riêng** trong lát cắt này, đồng thời vẫn trả lời câu hỏi rộng về nhóm khách mới và nhóm đang hoạt động. Nhưng nó **không tự là chứng nhận an toàn**: nếu người xem có thể truy cập số liệu **quay lại riêng** từ bảng trước, bản xuất khác, bộ lọc dashboard hoặc thông tin ngoài, họ vẫn có thể **lấy hiệu để suy ra VIP**.

### 9.2. Những đường suy ngược phải kiểm tra

- **Tổng hàng/cột:** che số trong ô nhưng để nguyên các tổng hoặc phần trăm làm tính ngược được.
- **Các lát cắt chồng lấn:** báo `VIP + quay lại` và `quay lại`, suy ra VIP bằng phép trừ.
- **Bộ lọc động:** cho phép bật/tắt kênh, vùng, giới tính, vai trò, khiến các truy vấn liền nhau chỉ khác đúng một người.
- **Nhiều kỳ xuất bản:** một kỳ chỉ có thêm hoặc bớt một thành viên; lấy chênh lệch giữa hai bản tiết lộ thay đổi phản hồi.
- **Làm tròn không nhất quán:** tổng hiển thị đủ chi tiết hoặc tỷ lệ quá nhiều chữ số có thể suy ra số đếm thật.
- **Tệp tải xuống/API:** giao diện có che nhưng CSV, truy vấn hoặc log vẫn chứa ô bị ẩn.

Nếu không thể bảo vệ phép suy ngược, nên **giảm số lát cắt, gộp thêm nhóm, bỏ các tổng nhạy cảm hoặc không phát hành bảng đó**. Một tổ chức có thể dùng các phương pháp xuất bản thống kê khác như làm nhiễu được kiểm soát theo cơ chế phù hợp, nhưng không được tự nghĩ rằng **làm tròn hoặc thêm nhiễu tùy ý** sẽ đảm bảo riêng tư.

### 9.3. Che số lượng không đồng nghĩa che mọi rủi ro nhận diện

Ngay cả khi một ô có nhiều hơn ngưỡng tối thiểu, tổ hợp thuộc tính có thể đủ hiếm để nhận diện người trong một khu vực/đơn vị nhỏ. Đối với khảo sát nhân viên hoặc thông tin nhạy cảm, cần xét **khả năng liên kết với dữ liệu bên ngoài, quyền truy cập người xem và bối cảnh sử dụng**. **Không công bố dữ liệu vi mô** hoặc bảng cắt quá sâu nếu không có cơ sở pháp lý, mục đích, biện pháp bảo vệ và phê duyệt thích hợp.

## 10. Viết crosstab bằng Python/pandas và kiểm tra base

Đoạn mã dưới đây tạo **208 bản ghi giả định** từ bảng tần suất ở mục 3. Mỗi dòng là một **người tham gia giả định**, không phải một đơn hàng. Cách làm này cho phép thực hành cú pháp `pd.crosstab` mà không cần dữ liệu cá nhân thật.

### 10.1. Dựng bảng tần suất và dữ liệu giả định

~~~python
import numpy as np
import pandas as pd

freq = pd.DataFrame(
    [
        ("new", "YES", 36),
        ("new", "NO", 72),
        ("new", "MISSING", 12),
        ("returning", "YES", 54),
        ("returning", "NO", 18),
        ("returning", "MISSING", 8),
        ("vip", "YES", 7),
        ("vip", "NO", 1),
        ("vip", "MISSING", 0),
    ],
    columns=["segment", "answer", "n"],
)

# Tạo dữ liệu vi mô GIẢ ĐỊNH, không chứa người thật.
respondents = (
    freq.loc[freq.index.repeat(freq["n"])]
        [["segment", "answer"]]
        .reset_index(drop=True)
)
respondents["respondent_id"] = (
    np.arange(len(respondents)) + 1
)

assert len(respondents) == 208
assert respondents["respondent_id"].is_unique
assert respondents["answer"].isin(
    ["YES", "NO", "MISSING"]
).all()
assert respondents["answer"].eq("MISSING").sum() == 20

invited_n = 320
participation_rate = len(respondents) / invited_n
assert np.isclose(participation_rate, 0.65)
~~~

Trong dữ liệu khảo sát thực, `respondent_id` cần ổn định và có quy tắc loại phản hồi trùng, bảo vệ danh tính; **không chia sẻ cột định danh** cho người chỉ cần báo cáo tổng hợp. Bảng này đã giản lược cả vấn đề phản hồi nhiều lần và đường đi câu hỏi để tập trung vào mẫu số.

### 10.2. Bảng đếm và tỷ lệ theo hàng, cột, toàn bộ

~~~python
segments = ["new", "returning", "vip"]
answers = ["YES", "NO", "MISSING"]

counts = (
    pd.crosstab(
        respondents["segment"], respondents["answer"]
    )
    .reindex(index=segments, columns=answers, fill_value=0)
)

counts["n_respondents"] = counts[answers].sum(axis=1)
counts["n_valid"] = counts[["YES", "NO"]].sum(axis=1)

assert counts["n_respondents"].tolist() == [120, 80, 8]
assert counts["n_valid"].tolist() == [108, 72, 8]
assert counts["YES"].tolist() == [36, 54, 7]
assert counts["NO"].tolist() == [72, 18, 1]
assert counts["MISSING"].tolist() == [12, 8, 0]
assert counts["n_respondents"].sum() == 208
assert counts["n_valid"].sum() == 188

# % YES trong từng nhóm, chỉ trên câu trả lời hợp lệ.
row_yes_valid = (
    counts["YES"] / counts["n_valid"].replace(0, np.nan)
)

# % YES trong mọi người đã tham gia của chính nhóm đó.
row_yes_all = (
    counts["YES"] / counts["n_respondents"]
)

# Trong tất cả người YES, nhóm này chiếm bao nhiêu?
column_share_yes = counts["YES"] / counts["YES"].sum()

# Trong mọi người tham gia, ô nhóm + YES chiếm bao nhiêu?
grand_share_yes = counts["YES"] / len(respondents)

np.testing.assert_allclose(
    row_yes_valid.to_numpy(),
    [36 / 108, 54 / 72, 7 / 8],
)
np.testing.assert_allclose(
    row_yes_all.to_numpy(), [0.30, 0.675, 0.875]
)
np.testing.assert_allclose(
    column_share_yes.to_numpy(), [36 / 97, 54 / 97, 7 / 97]
)
assert np.isclose(grand_share_yes.loc["new"], 36 / 208)
assert np.isclose(row_yes_valid.loc["new"], 1 / 3)

valid = respondents.loc[
    respondents["answer"].isin(["YES", "NO"])
].copy()
assert len(valid) == 188
assert np.isclose(
    valid["answer"].eq("YES").mean(), 97 / 188
)
assert np.isclose(
    respondents["answer"].eq("YES").mean(), 97 / 208
)
~~~

**Lưu ý:** `pd.crosstab(..., normalize="index")` tính tỷ lệ theo hàng **trên các cột còn trong bảng**. Nếu bảng còn `MISSING`, mẫu số sẽ gồm cả người bỏ trống, **khác** tỷ lệ trên câu trả lời hợp lệ. Muốn tỷ lệ hợp lệ, lọc `YES/NO` trước khi chuẩn hóa. Tương tự, `normalize="columns"` cho tỷ lệ theo cột, còn `normalize="all"` phụ thuộc tập dòng/cột đã đưa vào lệnh; không nên chỉ nhìn tên tham số mà quên đối tượng được giữ lại.

### 10.3. Trọng số khảo sát minh họa

~~~python
weight_by_segment = {
    "new": 0.5,
    "returning": 1.5,
    "vip": 2.0,
}

valid["weight"] = valid["segment"].map(weight_by_segment)
assert valid["weight"].notna().all()
assert (valid["weight"] > 0).all()

weighted_yes = valid.loc[
    valid["answer"] == "YES", "weight"
].sum()
weighted_base = valid["weight"].sum()
weighted_pct = weighted_yes / weighted_base

kish_n_eff = weighted_base**2 / (
    valid["weight"].pow(2).sum()
)

assert np.isclose(weighted_yes, 113)
assert np.isclose(weighted_base, 178)
assert np.isclose(weighted_pct, 113 / 178)
assert np.isclose(kish_n_eff, 178**2 / 221)
print("YES có trọng số (%):", round(weighted_pct * 100, 2))
print("Base không trọng số:", len(valid))
print("Kish n hiệu dụng minh họa:", round(kish_n_eff, 2))
~~~

Trong tình huống thật, **không gán trọng số chỉ theo một phân khúc vì muốn nâng tỷ lệ**. Trọng số phải được xác định dựa trên **thiết kế mẫu và nguồn chuẩn bên ngoài**, được tài liệu hóa, kiểm tra phân phối trọng số và phương pháp phương sai cho thiết kế khảo sát.

## 11. Tạo bảng công bố có gộp nhóm và kiểm tra chống suy ngược

Khi nhóm VIP không đủ điều kiện công bố riêng, ta tạo một **nhóm công bố rộng**, đồng thời giữ bảng chi tiết chỉ ở môi trường phân tích có kiểm soát quyền truy cập.

~~~python
# Gộp nhóm theo quy tắc nghiệp vụ được chấp thuận.
public_view = respondents.assign(
    publish_segment=respondents["segment"].replace({
        "new": "new",
        "returning": "existing",
        "vip": "existing",
    })
)

public_counts = (
    pd.crosstab(
        public_view["publish_segment"],
        public_view["answer"],
    )
    .reindex(
        index=["new", "existing"],
        columns=["YES", "NO", "MISSING"],
        fill_value=0,
    )
)

public_counts["respondents"] = public_counts[
    ["YES", "NO", "MISSING"]
].sum(axis=1)
public_counts["valid_n"] = public_counts[
    ["YES", "NO"]
].sum(axis=1)
public_counts["yes_pct_valid"] = (
    100 * public_counts["YES"]
    / public_counts["valid_n"].replace(0, np.nan)
)

assert public_counts.loc["new", "respondents"] == 120
assert public_counts.loc["new", "valid_n"] == 108
assert public_counts.loc["existing", "respondents"] == 88
assert public_counts.loc["existing", "valid_n"] == 80
assert public_counts.loc["existing", "YES"] == 61
assert public_counts.loc["existing", "NO"] == 19
assert np.isclose(
    public_counts.loc["existing", "yes_pct_valid"], 76.25
)
assert public_counts["YES"].sum() == 97
assert public_counts["NO"].sum() == 91
assert public_counts["MISSING"].sum() == 20

# Đây CHỈ là kiểm tra số học, KHÔNG phải bộ kiểm duyệt riêng tư.
print(public_counts.round(2))
~~~

**Điều kiện công bố bổ sung:** trước khi đưa bảng `public_counts` ra ngoài, phải rà lại **toàn bộ các bảng, bộ lọc, báo cáo và lần xuất bản có thể truy cập**. Nếu một nguồn khác cung cấp kết quả `returning` riêng, lấy `existing − returning` có thể dựng lại VIP. Khi không bảo đảm được điều đó, **không công bố bảng chi tiết hơn** hoặc áp chính sách suppression/aggregation toàn cục phù hợp.

### 11.1. Quy trình kiểm duyệt công bố

Một bước **publication gate** nên kiểm tra theo thứ tự:

1. **Đúng quyền sử dụng:** có được phép chia sẻ thống kê cho đối tượng nhận không? Dữ liệu có nhạy cảm hay bị ràng buộc mục đích sử dụng không?
2. **Base hợp lệ:** mỗi nhóm có bao nhiêu người thực tế, bao nhiêu người trả lời câu hỏi và bao nhiêu người bị loại?
3. **Độ ổn định:** ước lượng có sai số quá lớn, trọng số quá chênh hoặc cụm quá ít không?
4. **Ô nhỏ:** có giá trị hiếm hoặc nhóm rất nhỏ trong bất kỳ lát cắt nào không?
5. **Suy ngược:** tổng hàng/cột, phần trăm, thời gian, bộ lọc và các bảng khác có tiết lộ giá trị đã che không?
6. **Tái tính và audit:** có thể xác minh tổng, quy tắc trọng số, phiên bản phân khúc và quyết định ẩn/gộp không?
7. **Phê duyệt:** người chịu trách nhiệm thống kê và bảo vệ dữ liệu xác nhận mức chi tiết được phép công bố.

Việc vượt **ngưỡng n** là điều kiện **kỹ thuật cần kiểm tra**, không phải một giấy phép công bố tự động.

## 12. Phân tích kết quả khảo sát mà không suy luận quá mức

### 12.1. Chênh lệch tỷ lệ không tự chứng minh nguyên nhân

Trong dữ liệu giả định, khách quay lại có tỷ lệ Có trên câu trả lời hợp lệ **75%**, còn khách mới **33,33%**. Chênh lệch là:

\[
75\%-33{,}33\%\approx\boxed{41{,}67\text{ điểm phần trăm}}.
\]

Đó là **chênh lệch mô tả giữa hai nhóm người trả lời câu hỏi**, không phải bằng chứng rằng **việc trở thành khách quay lại khiến một người hài lòng hơn**. Hai nhóm có thể khác về trải nghiệm trước đó, tuổi tài khoản, tần suất sử dụng, kênh tiếp cận, cơ hội tự chọn tham gia khảo sát hoặc yếu tố không đo.

Nếu muốn kết luận về **toàn bộ khách hàng**, cần xem **thiết kế chọn mẫu**, tỷ lệ tham gia, nonresponse và trọng số hợp lệ. Nếu muốn kết luận **nhân quả**, cần thiết kế đánh giá tác động và giả định phù hợp, không thể chỉ dựa vào bảng chéo.

### 12.2. Bảng chéo theo nhiều biến dễ tạo nhóm cực nhỏ

Khi thêm các chiều như **khu vực × giới tính × nhóm tuổi × kênh × tuần**, số tổ hợp tăng rất nhanh, dù tổng mẫu khảo sát không đổi. Một ô vài người có thể có tỷ lệ **0% hoặc 100%** hoàn toàn do cỡ mẫu nhỏ. Bước thực hành hợp lý:

- Xác định trước các phân khúc **gắn với câu hỏi kinh doanh**.
- Kiểm tra **n không trọng số** trước khi hiển thị tỷ lệ.
- Giới hạn số chiều và mức độ chi tiết nếu không đủ mẫu hoặc không an toàn.
- Công bố rõ việc gộp nhóm, không chọn riêng các lát cắt có số “ấn tượng”.
- Khi khảo sát lặp theo nhiều kỳ, kiểm tra sự ổn định của định nghĩa và rủi ro suy ngược qua những lần xuất bản.

### 12.3. Câu hỏi chọn nhiều đáp án có mẫu số khác

Trong ví dụ xuyên suốt, câu trả lời **Có/Không** là câu **lựa chọn đơn**. Nếu bảng hỏi cho chọn nhiều lý do không hài lòng (giá, tốc độ, hỗ trợ...), một người có thể chọn **nhiều lựa chọn**. Khi đó:

- **% người có chọn lý do A**: số người chọn A / số người đủ điều kiện trả lời câu hỏi nhiều lựa chọn.
- **% trong tổng lượt lựa chọn**: số lượt chọn A / tổng số lượt chọn mọi phương án.

Đây là **hai mẫu số khác nhau**. Các tỷ lệ tính theo **người** của câu hỏi nhiều lựa chọn **có thể cộng vượt 100%**, vì một người chọn nhiều phương án. Không được ép tổng tỷ lệ bằng 100% rồi gọi đó là “phân phối người khảo sát” nếu định nghĩa không phù hợp.

### 12.4. Trọng số, bất định và kiểm định

Với khảo sát chọn mẫu phân tầng hoặc theo cụm, phép kiểm định độc lập đơn giản trên ô crosstab không nhất thiết hợp lệ. Khoảng tin cậy, kiểm định chênh lệch hoặc kiểm định liên hệ cần tính đến **trọng số, tầng, cụm, thiết kế phi ngẫu nhiên và cách xây trọng số**. Một p-value nhỏ cũng **không giải quyết được rủi ro tiết lộ của một nhóm nhỏ**.

Nếu quan tâm quan hệ giữa hai biến phân loại, có thể xem các thước đo liên hệ hoặc mô hình hồi quy với biến kiểm soát phù hợp, nhưng không coi đó là bằng chứng nhân quả tự động. Luôn ưu tiên **mẫu số, độ bao phủ và quy trình thu thập** trước khi đọc kiểm định.

## 13. Mẫu báo cáo cho người ra quyết định

Một đoạn báo cáo chỉ nên nói những gì dữ liệu và phép tính hỗ trợ:

> Trong **208 người tham gia khảo sát** (từ **320 người được mời**), có **188 câu trả lời Có/Không hợp lệ** cho câu hỏi hài lòng. Tỷ lệ chọn **Có trong những câu trả lời hợp lệ** là **97/188 = 51,60%**; tỷ lệ ghi nhận Có trên **toàn bộ người tham gia** là **97/208 = 46,63%**. Theo bảng phân khúc, tỷ lệ hợp lệ của **khách mới** là **36/108 = 33,33%**. Vì nhóm VIP chỉ có **8 người**, báo cáo chia sẻ rộng **không công bố tỷ lệ hoặc ô đếm VIP riêng** mà chỉ dùng các nhóm rộng đã qua kiểm duyệt; kết quả không tự đại diện cho toàn bộ khách hàng nếu chưa đánh giá thiết kế mẫu và không phản hồi.

Với dữ liệu thật, bản báo cáo phải nói thêm: thời điểm khảo sát, cách mời, điều kiện đủ, định nghĩa nhóm, số phản hồi bị loại, loại trọng số, cách tính SE nếu có, quy tắc ẩn/gộp và người phê duyệt phạm vi chia sẻ.

### 13.1. Bảng ghi chú nên kèm mỗi crosstab

| Trường metadata | Nội dung cần ghi |
| --- | --- |
| **Câu hỏi đo lường** | Nguyên văn câu hỏi, thang đáp án và điều kiện được hỏi. |
| **Đơn vị** | Người được mời, người tham gia hay một lượt trả lời; khóa chống trùng. |
| **Tập đủ điều kiện** | Ai được tính vào base; ai không thuộc đường đi câu hỏi. |
| **Mẫu số của %** | Hàng, cột, tổng hợp lệ hay tổng người tham gia. |
| **Thiếu dữ liệu** | Số người bỏ trống, không áp dụng, không tham gia; quy tắc loại. |
| **Trọng số** | Có dùng hay không, nguồn xây dựng, cách xử lý phương sai. |
| **n không trọng số** | Base theo nhóm, không thay bằng tổng trọng số. |
| **Quy tắc công bố** | Ngưỡng, mức gộp, ô ẩn và kiểm tra suy ngược giữa các bảng. |
| **Hạn chế suy luận** | Khả năng đại diện, cỡ mẫu, nonresponse, khác biệt nhóm, nhân quả. |

## 14. Những sai lầm thường gặp

1. **“Có 36 khách mới hài lòng, vậy tỷ lệ khách mới là 36/97.”** Sai mục tiêu: \(36/97\) là **tỷ trọng khách mới trong người chọn Có**, còn tỷ lệ Có **trong khách mới hợp lệ** là \(36/108\).
2. **“Cứ dùng số người tham gia làm mẫu số cho mọi câu hỏi.”** Sai nếu câu hỏi có phản hồi thiếu hoặc chỉ được hỏi một tập đủ điều kiện.
3. **“Tỷ lệ hài lòng chung 51,60% nghĩa là 51,60% số người được mời hài lòng.”** Không đúng: mẫu số của 51,60% là **188 người trả lời hợp lệ**, không phải 320 người được mời.
4. **“Không trả lời nghĩa là Không hài lòng.”** Đây là một **giả định** cần được thẩm định; không thể tự đổi item nonresponse thành câu trả lời Không.
5. **“Trọng số 2 cho nhóm VIP làm 8 người thành 16 người.”** Không: tổng trọng số không phải số người quan sát.
6. **“Nhóm 8 người có 87,5% nên chắc chắn tốt nhất.”** Bỏ qua bất định rất lớn và nguy cơ tiết lộ; không công bố/khuyến nghị dựa vào nhóm nhỏ như một ước lượng chắc chắn.
7. **“Che ô bằng dấu * là đủ.”** Sai nếu tổng hàng/cột hoặc bảng khác cho phép suy ra ô đã che.
8. **“Chỉ cần n ≥ 30 là an toàn.”** Không có ngưỡng chung bảo đảm riêng tư hay độ tin cậy; còn phải xét ô hiếm, tính nhận diện, thiết kế mẫu và các bảng công bố khác.
9. **“Mọi tỷ lệ trên một crosstab phải cộng thành 100%.”** Chỉ đúng **theo chiều đã chuẩn hóa và tập đủ điều kiện**; câu nhiều lựa chọn có thể cộng vượt 100%.
10. **“Chênh lệch theo nhóm chứng minh can thiệp tạo hiệu quả.”** Bảng chéo là thống kê mô tả; suy luận nhân quả đòi hỏi thiết kế nghiên cứu phù hợp.

## 15. Bài tập vận dụng

Sử dụng **đúng bộ dữ liệu giả định ở mục 3** và trọng số giả định ở mục 7. Hãy tự tính trước khi đọc phần tự đối chiếu.

1. Từ 320 người được mời và 208 người tham gia, tính **tỷ lệ tham gia**. Từ 208 người, tính **tỷ lệ có phản hồi hợp lệ** cho câu hài lòng và **tỷ lệ bỏ trống**.
2. Tính **tỷ lệ Có trong khách mới có phản hồi hợp lệ**. Nếu lấy 120 khách mới tham gia làm mẫu số, kết quả đổi thành bao nhiêu? Hai kết quả trả lời hai câu hỏi nào?
3. Tính tỷ lệ Có trong các câu hợp lệ của **khách quay lại** và **VIP**. Nhóm nào đủ điều kiện **công bố riêng** dưới quy tắc n tối thiểu 30 được nêu trong bài?
4. Trong 97 người chọn Có, khách mới chiếm bao nhiêu phần trăm? Vì sao con số này không phải tỷ lệ Có trong khách mới?
5. Tính tỷ lệ Có trên **188 câu trả lời hợp lệ** và trên **208 người tham gia**. Nếu lấy cả 320 người được mời làm mẫu số, có được gọi kết quả là “tỷ lệ hài lòng của người được mời” không?
6. Dùng trọng số 0,5 cho khách mới, 1,5 cho khách quay lại, 2,0 cho VIP, tính **tổng trọng số của câu Có**, **tổng trọng số của câu hợp lệ** và tỷ lệ Có có trọng số. Có thể gọi tổng trọng số 113 là “113 người” không?
7. Tính \(n_{\mathrm{eff,Kish}}\) của **188 người hợp lệ** từ trọng số trên. Vì sao n hiệu dụng này không được dùng để cho phép công bố dòng VIP?
8. Giả sử chỉ che ô `VIP–Không` nhưng vẫn để cột Có, tổng hàng hợp lệ và tổng cột Không. Hãy nêu **hai phép tính** giúp người đọc suy ra ô bị che.
9. Nếu gộp **quay lại + VIP** thành **khách đang hoạt động**, hãy tính Có, Không, bỏ trống, tổng tham gia, tổng hợp lệ và tỷ lệ Có trên hợp lệ. Nếu vẫn công bố một bảng quay lại riêng, còn rủi ro nào?
10. Một người được hỏi câu hài lòng nhưng bỏ trống, một người không được hỏi theo nhánh, và một người được mời nhưng không tham gia — vì sao không nên mã hóa cả ba thành “Không”?
11. Với câu chọn nhiều lý do phàn nàn, tổng tỷ lệ người chọn từng lý do có nhất thiết bằng 100% không? Mẫu số nên là gì nếu hỏi “bao nhiêu phần trăm người chọn lý do A”?
12. Viết một đoạn báo cáo ngắn có **mẫu số, tỷ lệ, tình trạng nhóm nhỏ, giới hạn đại diện và bước phê duyệt** trước khi chia sẻ.

### Tự đối chiếu

1. Tham gia **208/320 = 65%**. Phản hồi hợp lệ cho câu hỏi **188/208 ≈ 90,38%**. Bỏ trống **20/208 ≈ 9,62%**.
2. Khách mới hợp lệ **36/108 ≈ 33,33%**; trong toàn bộ khách mới tham gia **36/120 = 30%**. Phép đầu là **tỷ lệ Có trong câu hợp lệ**, phép sau là **tỷ lệ có ghi nhận Có trong mọi người tham gia của nhóm**.
3. Quay lại **54/72 = 75%**; VIP **7/8 = 87,5%**. Trong quy tắc minh họa n hợp lệ ≥30, VIP **không đạt** và cũng có ô Không bằng 1; tỷ lệ VIP không được công bố riêng.
4. **36/97 ≈ 37,11%** là **tỷ trọng khách mới trong người chọn Có**; tỷ lệ Có trong khách mới dùng mẫu số 108 và bằng 33,33%.
5. Có trong câu hợp lệ **97/188 ≈ 51,60%**; ghi nhận Có trong người tham gia **97/208 ≈ 46,63%**. Giá trị **97/320 ≈ 30,31%** chỉ là tỷ lệ số người được mời **đã tham gia và chọn Có**, không phải tỷ lệ hài lòng của tất cả người được mời vì 112 người không tham gia chưa được đo.
6. Tổng trọng số câu Có **36×0,5 + 54×1,5 + 7×2 = 113**. Tổng trọng số câu hợp lệ **108×0,5 + 72×1,5 + 8×2 = 178**. Tỷ lệ **113/178 ≈ 63,48%**. Đây là **đơn vị trọng số**, không phải 113 người.
7. Tổng bình phương trọng số của câu hợp lệ là **221**; \(n_{\mathrm{eff,Kish}}=178^2/221≈143,37\). VIP vẫn chỉ có **8 người**, và an toàn công bố không được xác định bằng n hiệu dụng toàn bảng.
8. Lấy **8 − 7 = 1** từ tổng hàng VIP và Có, hoặc **91 − 72 − 18 = 1** từ tổng cột Không trừ hai nhóm còn lại. Chỉ che một ô không bảo vệ được giá trị đó.
9. Nhóm gộp **Có 61, Không 19, bỏ trống 8, tổng tham gia 88, hợp lệ 80**, tỷ lệ **61/80 = 76,25%**. Nếu công bố riêng quay lại, vẫn có thể **lấy nhóm gộp trừ quay lại** để suy ra VIP.
10. Một người **không phản hồi câu được hỏi**, một người **không thuộc tập đủ điều kiện**, một người **không tham gia khảo sát** là ba trạng thái khác nhau; không trạng thái nào tự chứng minh người đó chọn Không.
11. **Không.** Một người có thể chọn nhiều lý do, nên tổng các tỷ lệ theo người có thể vượt 100%. Với câu hỏi “bao nhiêu phần trăm người chọn lý do A”, mẫu số là **số người đủ điều kiện và có phản hồi hợp lệ cho câu nhiều lựa chọn** theo quy tắc bảng hỏi.
12. Ví dụ: “Có **208/320 người tham gia** khảo sát; trong **188 câu Có/Không hợp lệ**, tỷ lệ Có là **97/188 = 51,60%**, khác **46,63%** khi tính trên toàn bộ người tham gia. Do **nhóm VIP chỉ có 8 phản hồi hợp lệ**, báo cáo chia sẻ rộng không công bố tỷ lệ hoặc số đếm VIP riêng và phải kiểm tra suy ngược qua các bảng khác. Chưa thể khẳng định tỷ lệ trên đại diện toàn bộ khách hàng nếu chưa xem xét chọn mẫu, không phản hồi và trọng số. Bảng cuối cùng cần được duyệt theo quy tắc chất lượng thống kê và bảo vệ dữ liệu trước khi phát hành.”

## Ghi nhớ

**Đọc crosstab đúng bắt đầu từ việc xác định ai thuộc mẫu số.** Phần trăm theo hàng trả lời **“trong nhóm này bao nhiêu?”**; theo cột trả lời **“trong những người có đáp án này, nhóm nào chiếm bao nhiêu?”**; theo tổng phải nói rõ **tổng người tham gia hay chỉ câu hợp lệ**. Dữ liệu thiếu, câu không áp dụng và không tham gia khảo sát không được âm thầm biến thành đáp án Không. Khi dùng trọng số, phải giữ **base người thật không trọng số** và kiểm tra thiết kế mẫu. Với nhóm nhỏ, **không công bố riêng chỉ vì phép chia có kết quả**, và không tin việc che một ô sẽ an toàn nếu còn tổng hàng/cột hoặc bảng khác cho phép suy ngược. Số liệu khảo sát chỉ có thể hỗ trợ phân tích kinh doanh có căn cứ khi **mẫu số, độ đại diện, độ bất định và quyền công bố** được làm rõ cùng lúc.
