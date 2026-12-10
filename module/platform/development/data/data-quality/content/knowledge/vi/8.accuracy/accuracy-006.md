# Đo sai số tuyệt đối, sai số tương đối và mức dung sai

**Chương:** Tính chính xác  
**Module:** `DATA_QUALITY`

Một đơn hàng được ghi nhận `1.001.200 VND` trong kho dữ liệu, trong khi hệ thống thanh toán có thẩm quyền xác nhận số tiền là `1.000.000 VND`. Chênh lệch **1.200 VND** có lớn hay không? Nếu lấy tỷ lệ so với giá trị đúng, sai số chỉ **0,12%**. Nhưng trong một luồng cần đối soát tiền chính xác đến từng đơn vị, chênh lệch đó có thể không được phép. Ở một báo cáo dự báo doanh số tổng hợp, một mức lệch tương đương lại có thể nằm trong ngưỡng dung sai đã được phê duyệt.

**Tính chính xác (accuracy)** không chỉ hỏi dữ liệu có đúng định dạng, không rỗng hoặc thuộc miền giá trị cho phép; nó hỏi **giá trị được ghi có phản ánh đúng sự thật hoặc nguồn tham chiếu đáng tin cậy cho mục đích sử dụng không**. Ba khái niệm cần sử dụng cẩn trọng là:

- **Sai số tuyệt đối:** chênh lệch có độ lớn bao nhiêu theo **đơn vị đo gốc**?
- **Sai số tương đối:** độ lệch lớn bao nhiêu **so với quy mô của giá trị tham chiếu**?
- **Mức dung sai (tolerance):** khoảng sai lệch tối đa mà nghiệp vụ **cho phép** trong một quy trình và ngữ cảnh xác định.

Bài học triển khai ba khái niệm đó thành quy tắc, chỉ số và hành động kiểm soát dữ liệu bằng **SQL/Java**, đồng thời xử lý các trường hợp giá trị tham chiếu bằng 0, dữ liệu âm, sai đơn vị, thiếu nguồn đối chiếu, lỗi làm tròn và dữ liệu đến muộn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **giá trị quan sát**, **giá trị tham chiếu**, grain và thời điểm đối soát trước khi đo accuracy.
2. Tính **sai số có dấu, sai số tuyệt đối, sai số tương đối và phần trăm sai số**, hiểu rõ mẫu số và đơn vị.
3. Giải thích trường hợp **tham chiếu bằng 0, rất gần 0 hoặc là số âm**, không đưa ra tỷ lệ phần trăm sai.
4. Thiết kế ngưỡng **dung sai cố định, dung sai tương đối hoặc dung sai kết hợp**, cùng quy tắc cho phép/chặn rõ ràng.
5. Dùng PostgreSQL và Java `BigDecimal` để đánh giá sai lệch, xử lý dòng chưa so được, tính chỉ số theo nhóm và phân tích bất thường.
6. Phân biệt **tỷ lệ bản ghi trong dung sai** với các chỉ số MAE, RMSE, WAPE/MAPE, cũng như hành động khi sai số vượt ngưỡng.

## 1. Tính chính xác khác gì với các chiều chất lượng khác?

Giả sử hệ thống ghi một giao dịch có:

~~~text
payment_id       = PAY-000172
currency         = VND
captured_amount   = 1001200
captured_at       = 2026-11-01T09:14:00+07:00
~~~

Giá trị này có thể:

| Chiều chất lượng | Câu hỏi điển hình | Điều kiểm tra `captured_amount = 1001200` có thể nói |
| --- | --- | --- |
| **Đầy đủ** | Trường bắt buộc có giá trị không? | Có giá trị, nhưng chưa biết có đúng không. |
| **Hợp lệ** | Có phải kiểu số, thuộc miền cho phép không? | Có thể hợp lệ nếu là số nguyên không âm và đúng quy tắc giao dịch. |
| **Chính xác** | Số tiền có khớp chứng từ/hệ thống có thẩm quyền không? | Phải đối chiếu với số tiền đúng cho **chính giao dịch đó**. |
| **Nhất quán** | Có mâu thuẫn với trường hoặc hệ thống khác ngoài độ trễ đồng bộ cho phép không? | Có thể phát hiện bất đồng; cần xác định bên nào đúng để kết luận accuracy. |
| **Duy nhất** | Có ghi nhận cùng thanh toán nhiều lần không? | Phải kiểm tra khóa nghiệp vụ và idempotency; độ chính xác của một dòng không loại trừ trùng dòng. |
| **Kịp thời** | Số liệu có sẵn khi nghiệp vụ cần không? | Dữ liệu đến đúng nhưng quá muộn vẫn có thể không dùng được. |

Một phép JOIN thấy hai bảng có giá trị khác nhau chỉ chứng minh **có sai khác**, chưa đủ kết luận bảng nào **sai**. Muốn gọi đó là lỗi **accuracy**, cần một **reference/golden source** được công nhận hoặc một quy trình kiểm chứng độc lập.

### 1.1. Độ chính xác phụ thuộc mục đích sử dụng

Với **sổ cái thanh toán**, chính sách có thể đòi khớp chính xác số tiền đã được chuẩn hóa về đơn vị tiền tệ. Với **ước tính nhu cầu hàng hóa**, sai lệch dự báo có thể được đo bằng sai số tương đối và đánh giá theo cửa sổ thời gian. Với **cảm biến nhiệt độ**, dung sai còn phụ thuộc độ phân giải, hiệu chuẩn và thông số thiết bị.

Không áp một tỷ lệ chênh lệch mặc định như **1%** cho mọi dữ liệu. Ngưỡng phải được phê duyệt bởi chủ sở hữu dữ liệu và bên sử dụng kết quả, có xét đến hậu quả khi giá trị nằm trong hoặc vượt ngưỡng.

## 2. Thiết lập phép so sánh có căn cứ

Trước khi tính sai số, cần trả lời: **so cái gì với cái gì, ở thời điểm nào và theo khóa nào?**

### 2.1. Giá trị quan sát và giá trị tham chiếu

Ký hiệu:

- \(o_i\): giá trị **quan sát** (*observed value*) trong dataset đang kiểm tra cho đối tượng \(i\).
- \(r_i\): giá trị **tham chiếu** (*reference value*) có đủ độ tin cậy và cùng ngữ nghĩa với đối tượng \(i\).
- \(i\): một đơn vị nghiệp vụ đã xác định, chẳng hạn **một giao dịch thanh toán logic** chứ không phải một lần API gửi lại.

Phải xác định **nguồn tham chiếu**: sổ cái có thẩm quyền, bảng đối soát đã chốt, phép đo được hiệu chuẩn, chứng từ xác nhận hoặc dữ liệu nguồn được kiểm chứng. Việc lấy **giá trị trung bình của hai hệ thống đang bất đồng** làm “sự thật” không tự động hợp lý.

### 2.2. Quy tắc đồng nhất khóa, đơn vị và thời điểm

Ví dụ so sánh `payment_amount`:

| Yếu tố | Câu hỏi phải chốt | Sai lầm có thể xảy ra |
| --- | --- | --- |
| **Grain** | Một giao dịch logic, một khoản hoàn tiền, một dòng sản phẩm hay một batch? | So tổng batch với một giao dịch. |
| **Khóa đối chiếu** | `(tenant_id, payment_id)` có là duy nhất ở cả hai phía không? | JOIN nhiều-một hoặc nhiều-nhiều làm nhân bản dòng. |
| **Đơn vị** | VND, USD, xu/cent hay đơn vị tiền gốc? | So 100.000 VND với 100.000 USD hoặc 10.000 cent. |
| **Dấu và loại giao dịch** | Tiền hoàn có thể âm không? Ký hiệu âm mang ý nghĩa gì? | Dùng số tuyệt đối khi đáng lẽ phải đối chiếu dấu. |
| **Phiên bản dữ liệu** | Tham chiếu là snapshot chốt ngày hay trạng thái hiện tại? | So giao dịch tại ngày 01 với bản ghi đã sửa ngày 03 mà không giải thích. |
| **Thời điểm** | Event time, effective time, ingested time và `as_of` là gì? | Kết luận sai vì hệ thống tham chiếu chưa đồng bộ. |
| **Chất lượng reference** | Thiếu, trùng, xung đột hoặc hết hiệu lực không? | Coi mọi JOIN trúng là có nguồn sự thật duy nhất. |

Một phép đo accuracy **không có reference đáng tin cậy** nên được đánh dấu **chưa đối soát được**, thay vì tính chênh lệch với 0 hoặc với một giá trị ngẫu nhiên.

### 2.3. Nguồn tham chiếu cũng cần kiểm soát chất lượng

Một reference hoàn hảo không phải lúc nào cũng có. Nếu một giao dịch khớp **hai bản ghi tham chiếu khác số tiền**, không nên tùy tiện chọn `MAX(amount)` rồi tuyên bố kết quả đã so đúng. Cần:

1. Kiểm tra số hàng khớp theo khóa và phiên bản.
2. Phân biệt **không có reference**, **reference bị trùng**, **reference thiếu amount** và **reference khác currency**.
3. Có thời điểm chốt `as_of`, phiên bản hoặc lịch sử tham chiếu để tái lập phép đo.
4. Đánh dấu trạng thái **không thể so sánh (non-comparable)**, đồng thời ghi lỗi nguồn tham chiếu tương ứng.
5. Chỉ kết luận sai số số học khi cả \(o_i\) và \(r_i\) **có mặt, cùng đơn vị và đúng cặp khóa**.

## 3. Ba loại sai số: có dấu, tuyệt đối và tương đối

### 3.1. Sai số có dấu

\[
e_i=o_i-r_i.
\]

- \(e_i>0\): số quan sát **cao hơn** tham chiếu theo quy ước dấu.
- \(e_i<0\): số quan sát **thấp hơn** tham chiếu.
- \(e_i=0\): khớp đúng về giá trị số sau khi đã xác minh đơn vị và cách biểu diễn.

Sai số có dấu giúp phát hiện **lệch có hệ thống (bias)**. Nếu các khoản tiền đều bị ghi cao hơn 500 VND, trung bình sai số có dấu có thể nhận diện hướng lệch này.

**Không chỉ dùng trung bình có dấu để đánh giá chất lượng**: sai số +1.000 và −1.000 có trung bình bằng 0, nhưng cả hai giao dịch đều sai.

### 3.2. Sai số tuyệt đối

\[
a_i=|o_i-r_i|=|e_i|.
\]

Sai số tuyệt đối **không âm** và có cùng đơn vị với dữ liệu (VND, °C, kg, số lượng...). Ví dụ:

- \(o=1\,001\,200\), \(r=1\,000\,000\) VND: \(a=1\,200\) VND.
- \(o=-500\,600\), \(r=-500\,000\) VND: \(a=600\) VND.

Sai số tuyệt đối nói rõ **độ lớn sai lệch**, hữu ích khi đơn vị và mức tác động nghiệp vụ có ý nghĩa trực tiếp. Nhưng cùng sai số 1.000 VND có thể nhỏ so với giao dịch 10 triệu, lớn so với giao dịch 2.000.

### 3.3. Sai số tương đối và phần trăm sai số

Khi **\(r_i\neq0\)**:

\[
\operatorname{RelativeError}_i
=\frac{|o_i-r_i|}{|r_i|},
\qquad
\operatorname{RelativeErrorPct}_i
=100\times\frac{|o_i-r_i|}{|r_i|}\%.
\]

Sử dụng **\(|r_i|\)** trong mẫu số để tỷ lệ không bị âm chỉ vì tham chiếu âm (chẳng hạn hoàn tiền). Sai số tương đối là đại lượng **không có đơn vị**; phần trăm chỉ là cách trình bày.

Ví dụ: \(o=1\,001\,200\), \(r=1\,000\,000\):

\[
a=1\,200\text{ VND},
\quad \operatorname{RelativeError}=0{,}0012,
\quad \operatorname{RelativeErrorPct}=0{,}12\%.
\]

**Lưu ý cách diễn đạt:** “sai số tương đối 0,0012” tương ứng “0,12%”, không phải “0,0012%”. Hai dạng khác nhau đúng hệ số 100.

### 3.4. Khi tham chiếu bằng 0

Với \(r=0\), phép chia \(|o-r|/|r|\) **không xác định**. Không nên:

- Gán sai số tương đối bằng **0%** khi \(o=r=0\).
- Gán sai số tương đối bằng **100%** khi \(r=0\), \(o\neq0\).
- Dùng mẫu số rất nhỏ tùy ý (*epsilon*) rồi gọi kết quả là “sai số tương đối chuẩn”, nếu chưa công bố định nghĩa mới.

Trong trường hợp này, hãy báo **sai số tuyệt đối** và dùng một **ngưỡng tuyệt đối hoặc chính sách đặc biệt cho reference = 0**. Ví dụ quy tắc đối soát giao dịch huỷ có thể yêu cầu **chính xác 0**, không chấp nhận sai khác 50 VND dù một dung sai tổng quát cho phép.

Khi \(r\) **rất gần 0**, sai số tương đối có thể tăng rất lớn với sai lệch tuyệt đối nhỏ. Ví dụ \(r=0{,}01\), \(o=0{,}02\) thì sai số tương đối là **100%**, nhưng chênh lệch tuyệt đối chỉ **0,01** theo đơn vị. Đây là lý do cần xem xét đồng thời cả hai thước đo.

### 3.5. Khi tham chiếu âm hoặc hai phía khác dấu

Với \(r=-500\,000\) và \(o=-500\,600\):

\[
e=-600,\quad a=600,\quad
\operatorname{RelativeErrorPct}=600/500\,000\times100\%=0{,}12\%.
\]

Nếu \(r=-500\,000\) nhưng \(o=+500\,000\), sai số tuyệt đối là **1.000.000 VND**, sai số tương đối **200%**. Chỉ lấy `ABS` của cả hai số **trước khi trừ** sẽ che đi lỗi dấu nghiêm trọng; phép đúng là \(|o-r|\), không phải \(||o|-|r||\).

## 4. Mức dung sai: định nghĩa, lựa chọn và kiểm soát ranh giới

**Dung sai** là khoảng sai số chấp nhận được theo hợp đồng dữ liệu hoặc nhu cầu quyết định nghiệp vụ. Dung sai khác với **độ chính xác biểu diễn/precision** của kiểu dữ liệu: một cột `NUMERIC(18,2)` biểu diễn hai chữ số thập phân, nhưng không tự quy định dữ liệu được phép lệch 0,01 hay 10.000 VND.

### 4.1. Dung sai tuyệt đối

Với ngưỡng \(T_{\text{abs}}\ge0\):

\[
\operatorname{PassAbs}(i)\iff |o_i-r_i|\le T_{\text{abs}}.
\]

Ví dụ chỉ chấp nhận sai lệch **không quá 200 VND** cho mỗi đơn. Ngưỡng này dễ hiểu nhưng có thể quá nghiêm ngặt đối với số liệu ước lượng rất lớn, hoặc quá lỏng với những khoản đáng lẽ phải bằng 0.

### 4.2. Dung sai tương đối

Với tỷ lệ \(t_{\text{rel}}\ge0\) được biểu diễn dưới dạng thập phân (ví dụ 0,1% = 0,001):

\[
\operatorname{PassRel}(i)
\iff |o_i-r_i|\le t_{\text{rel}}|r_i|.
\]

Ngưỡng tuyệt đối tương ứng **tăng theo quy mô reference**. Nếu \(r=10\,000\,000\) VND và \(t_{\text{rel}}=0{,}001\), sai số được phép là 10.000 VND theo quy tắc này.

Với \(r=0\), ngưỡng tương đối thuần túy bằng 0 nếu triển khai dưới dạng bất đẳng thức nhân. Tuy nhiên **tỷ lệ sai số tương đối vẫn không xác định**; cần nêu rõ đây là một **quy tắc tolerance** chứ không phải phép đo relative error hợp lệ ở reference bằng 0.

### 4.3. Dung sai kết hợp có ngưỡng sàn

Một chính sách **minh họa** thường dùng trong dữ liệu đo lường có thể đặt:

\[
\boxed{
T(r_i)=\max\left(T_{\text{abs}},
t_{\text{rel}}|r_i|\right)
}
\]

\[
\operatorname{WithinTolerance}(i)
\iff |o_i-r_i|\le T(r_i).
\]

Ở bài này, lấy:

- \(T_{\text{abs}}=200\) VND.
- \(t_{\text{rel}}=0{,}001\) tức **0,1%**, không phải 0,1.

**Ý nghĩa:** chấp nhận nếu chênh lệch nằm trong **ngưỡng lớn hơn** giữa 200 VND và 0,1% quy mô tham chiếu. Đây là thiết kế có **ngưỡng sàn tuyệt đối** để không phóng đại lỗi ở những giao dịch nhỏ. Nó tương đương điều kiện **đạt ít nhất một trong hai ngưỡng** khi dùng cùng dấu `≤`.

Ngược lại:

- `min(T_abs, t_rel*|r|)` yêu cầu thỏa **cả hai giới hạn**, có ý nghĩa nghiêm ngặt hơn, và khi reference 0 sẽ yêu cầu sai số 0.
- `T_abs + t_rel*|r|` là **ngưỡng cộng gộp**, khác `max`.
- Giới hạn trần tuyệt đối, ví dụ `min(T_cap, max(...))`, là một **chính sách khác** để tránh dung sai tăng quá lớn với giá trị tham chiếu cao.

Không hoán đổi các công thức này mà không có phê duyệt. Trong luồng thanh toán thực, Data Owner có thể yêu cầu **khớp tuyệt đối** sau khi chuẩn hóa số tiền; ví dụ 200 VND + 0,1% chỉ dùng để học cách đo và thiết kế ngưỡng, không phải một khuyến nghị chấp nhận sai lệch tiền mặc định.

### 4.4. Dung sai theo nhóm và đơn vị

Một chính sách có thể định nghĩa theo:

| Nhóm áp dụng | Ví dụ ngưỡng | Căn cứ cần xác minh |
| --- | --- | --- |
| Chênh lệch số tiền thanh toán chính thức | Có thể yêu cầu **0 đơn vị nhỏ nhất** sau đối soát và làm tròn theo hợp đồng. | Quy tắc hạch toán/đối soát; không dùng ngưỡng minh họa khi tiền phải khớp đúng. |
| Số liệu doanh thu **ước tính** | Dung sai cố định/tương đối theo tiền tệ và giai đoạn. | Tác động khi báo cáo bị lệch và mục tiêu sử dụng. |
| Phép đo cảm biến | Ví dụ ngưỡng ±0,2 °C trong dải được hiệu chuẩn. | Đặc tính thiết bị, điều kiện môi trường và sai số chuẩn đo. |
| Số lượng hàng tồn dự kiến | Ví dụ sai lệch tối đa theo SKU/đơn vị/kho. | Quy mô tồn, rủi ro hết hàng và cách xử lý hàng thất thoát. |

Nếu currency khác nhau, không so giá trị số trực tiếp. Phải đối chiếu theo **cùng đơn vị**, hoặc có chính sách quy đổi với **nguồn tỷ giá, thời điểm tỷ giá và quy tắc làm tròn** đã phê duyệt. Chênh lệch do quy đổi cũng cần được giải thích riêng.

## 5. Ví dụ tính toán xuyên suốt

Giả định đang kiểm tra số tiền của **một giao dịch logic duy nhất trên mỗi hàng**, cùng đồng VND. Tập số sau chỉ phục vụ học tập; tham chiếu được giả định đáng tin cậy, tất cả giao dịch thuộc cùng phạm vi và một quy tắc dung sai kết hợp `max(200 VND, 0,1% × |reference|)`.

| ID | Tham chiếu \(r\) (VND) | Quan sát \(o\) (VND) | Sai số tuyệt đối (VND) | Sai số tương đối | Dung sai \(T(r)\) (VND) | Kết quả |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| P1 | 1.000.000 | 1.001.200 | **1.200** | **0,12%** | 1.000 | **FAIL** |
| P2 | 100.000 | 100.150 | **150** | **0,15%** | 200 | **PASS** |
| P3 | 10.000.000 | 10.008.000 | **8.000** | **0,08%** | 10.000 | **PASS** |
| P4 | 0 | 50 | **50** | **Không xác định** | 200 | **PASS** theo chính sách minh họa |
| P5 | −500.000 | −500.600 | **600** | **0,12%** | 500 | **FAIL** |
| P6 | 200.000 | 200.200 | **200** | **0,10%** | 200 | **PASS** tại ranh giới |
| P7 | Không có reference | 400.000 | **Chưa tính được** | **Chưa tính được** | Chưa tính | **NO_REFERENCE** |

### Phân tích các trường hợp quan trọng

- **P1:** độ lệch 1.200 VND vượt ngưỡng 1.000 VND ⇒ FAIL.
- **P2:** sai số tương đối 0,15% **vượt 0,1%**, nhưng sai số tuyệt đối 150 VND **không vượt ngưỡng sàn 200 VND** ⇒ PASS theo đúng phép `max`, không phải sai công thức.
- **P3:** chênh lệch tuyệt đối 8.000 VND lớn hơn 200 VND nhưng nhỏ hơn ngưỡng tương đối 10.000 VND ⇒ PASS.
- **P4:** không có phần trăm sai số; kết quả PASS chỉ là do **ngưỡng tuyệt đối 200 VND** của chính sách tổng quát. Nếu nghiệp vụ yêu cầu số dư bằng 0 chính xác, P4 phải FAIL theo **quy tắc đặc thù**.
- **P5:** reference âm không làm sai số tương đối âm. Dùng \(600/500\,000=0{,}12\%\); ngưỡng 500 ⇒ FAIL.
- **P6:** độ lệch **bằng** ngưỡng; phép so `≤` cho kết quả PASS. Nếu hợp đồng dùng dấu `<`, kết quả ranh giới sẽ khác; phải nêu rõ.
- **P7:** **không có reference** không phải 0 VND và cũng không phải PASS. Cần điều tra đối soát nguồn.

### Chỉ số trên tập ví dụ

Trong **7** ID quan sát có **6** ID so sánh được, gồm **4 PASS** và **2 FAIL**:

\[
\text{Tỷ lệ trong dung sai trên tập so sánh được}
=\frac{4}{6}\times100\%\approx66{,}67\%.
\]

\[
\text{Độ bao phủ đối soát}
=\frac{6}{7}\times100\%\approx85{,}71\%.
\]

Nếu bỏ P7 khỏi mọi báo cáo và chỉ công bố 66,67%, người dùng không biết **một phần dữ liệu chưa được xác minh**. Cần ghi cả hai chỉ số, kèm số thiếu reference.

Sai số tuyệt đối cộng lại của sáu ID so được:

\[
1\,200+150+8\,000+50+600+200=10\,200\text{ VND}.
\]

MAE của tập này bằng \(10\,200/6=1\,700\) VND mỗi giao dịch. **MAE không phải dung sai**: nó chỉ tóm tắt sai số trung bình; P1 và P5 vẫn FAIL ngay cả khi MAE của cả tập có vẻ nhỏ.

## 6. Từ sai số của từng bản ghi đến chỉ số tập dữ liệu

Một dashboard nên tách **khả năng đối soát** khỏi **kết quả sai số của các bản ghi so được**.

Với \(C\) là tập bản ghi đã đối chiếu được **một-một** và đúng đơn vị, \(N=|C|>0\):

| Chỉ số | Công thức | Ý nghĩa và giới hạn |
| --- | --- | --- |
| **MAE** (*mean absolute error*) | \(\frac{1}{N}\sum_{i\in C}|o_i-r_i|\) | Sai số tuyệt đối trung bình, cùng đơn vị. |
| **ME / bias** (*mean signed error*) | \(\frac{1}{N}\sum_{i\in C}(o_i-r_i)\) | Hướng lệch; sai số trái dấu có thể triệt tiêu. |
| **RMSE** (*root mean square error*) | \(\sqrt{\frac{1}{N}\sum_{i\in C}(o_i-r_i)^2}\) | Nhạy hơn với sai lệch rất lớn; cùng đơn vị sau khi lấy căn. |
| **MAPE** (*mean absolute percentage error*) | \(\frac{100}{N_+}\sum_{i:r_i\neq0}|o_i-r_i|/|r_i|\) | Trung bình % trên tập reference **khác 0**; có thể bùng nổ khi \(r_i\) gần 0. Phải báo \(N_+\). |
| **WAPE** (*weighted absolute percentage error*) | \(100\frac{\sum_{i\in C}|o_i-r_i|}{\sum_{i\in C}|r_i|}\) | So tổng sai số với tổng quy mô reference; không xác định nếu mẫu số tổng bằng 0. |
| **Within-tolerance rate** | Số bản ghi \(|o-r|\le T(r)\) / số bản ghi so được | Trả lời tỷ lệ đạt quy tắc đã duyệt; **không được thay bằng MAE**. |
| **Comparison coverage** | Số bản ghi so được / số bản ghi phải đối soát | Phát hiện reference thiếu, trùng hoặc không đúng đơn vị. |

**Lưu ý:** cách định nghĩa MAPE có thể khác giữa tài liệu/thư viện, nhất là xử lý reference 0. Hãy ghi rõ tập đủ điều kiện và chính sách cho giá trị 0; không sử dụng một giá trị MAPE “tự động” mà không đọc định nghĩa.

Trong ví dụ P1–P6, tổng \(|r|\) là **11.800.000 VND**, nên:

\[
\operatorname{WAPE}
=100\times\frac{10\,200}{11\,800\,000}
\approx0{,}0864\%.
\]

WAPE của tập có vẻ rất nhỏ dù **2/6 giao dịch vượt dung sai**. Điều này không mâu thuẫn: giao dịch P3 có giá trị tham chiếu lớn và sai số tương đối thấp, chi phối mẫu số WAPE. Vì vậy **WAPE không thay thế kiểm tra cấp bản ghi**, nhất là giao dịch trọng yếu hoặc một nhóm nhỏ có tỷ lệ lỗi cao.

### 6.1. Chỉ số có thể đẹp giả khi cộng sai hoặc bỏ nhóm lỗi

- **Giá trị sai có dấu** có thể triệt tiêu trong tổng sai khác, nhưng sai số tuyệt đối thì không.
- **Một giao dịch gửi lặp** có thể làm tăng mẫu số và thay đổi MAE nếu tính theo lần tiếp nhận vật lý thay vì giao dịch logic.
- **Thiếu reference** không được coi là sai số bằng 0; vẫn phải báo `NO_REFERENCE`.
- **Sai currency** không được “so số trước rồi kiểm tiền sau”; trạng thái phải là `CURRENCY_MISMATCH`.
- **Trùng reference** không được JOIN ra nhiều dòng rồi tính tỷ lệ trên tập đã nhân bản.
- **Trộn nguồn và đơn vị** có thể khiến MAE theo VND và USD bị cộng thành một giá trị không có ý nghĩa.
- **Chuyển tỷ giá hoặc thay đổi thang đo** cần được ghi version; không được dùng một tolerance chung khi reference và observed chưa cùng đơn vị.

## 7. SQL minh họa: tự tính sai số và ngưỡng

Ví dụ sau chạy trên PostgreSQL và sử dụng **số `NUMERIC`**, không dùng kiểu dấu phẩy động nhị phân cho tiền. Tỷ lệ 0,1% được viết là `0.001::numeric`.

~~~sql
WITH samples(payment_id, reference_amount, observed_amount) AS (
    VALUES
        ('P1',  1000000::numeric,  1001200::numeric),
        ('P2',   100000::numeric,   100150::numeric),
        ('P3', 10000000::numeric, 10008000::numeric),
        ('P4',        0::numeric,       50::numeric),
        ('P5',  -500000::numeric,  -500600::numeric),
        ('P6',   200000::numeric,   200200::numeric),
        ('P7', NULL::numeric,       400000::numeric)
),
measured AS (
    SELECT
        payment_id,
        reference_amount,
        observed_amount,
        observed_amount - reference_amount AS signed_error,
        ABS(observed_amount - reference_amount) AS absolute_error,
        GREATEST(
            200::numeric,
            0.001::numeric * ABS(reference_amount)
        ) AS tolerance_amount
    FROM samples
)
SELECT
    payment_id,
    reference_amount,
    observed_amount,
    signed_error,
    absolute_error,
    CASE
        WHEN reference_amount IS NULL OR reference_amount = 0
            THEN NULL
        ELSE ROUND(
            100::numeric * absolute_error
            / NULLIF(ABS(reference_amount), 0), 4
        )
    END AS relative_error_pct,
    tolerance_amount,
    CASE
        WHEN reference_amount IS NULL THEN 'NO_REFERENCE'
        WHEN observed_amount IS NULL THEN 'MISSING_OBSERVED'
        WHEN absolute_error <= tolerance_amount
            THEN 'WITHIN_TOLERANCE'
        ELSE 'OUT_OF_TOLERANCE'
    END AS result
FROM measured
ORDER BY payment_id;
~~~

**Điểm cần đọc đúng:**

1. `ABS(observed_amount - reference_amount)` giữ đúng lỗi dấu; không trừ hai giá trị đã được ABS riêng.
2. `NULLIF(ABS(reference_amount),0)` tránh phép chia 0, `relative_error_pct` là **NULL khi không xác định**, không phải 0%.
3. `GREATEST(200, 0.001*ABS(reference_amount))` là **chính sách tolerance kết hợp cụ thể**; không thay nó bằng một công thức khác chỉ vì dễ viết SQL hơn.
4. `ROUND` chỉ dùng ở **giá trị tỷ lệ hiển thị**. Quyết định PASS/FAIL so **`absolute_error` chưa làm tròn** với ngưỡng chưa làm tròn.
5. P7 là `NO_REFERENCE` và bị loại khỏi **mẫu số so sánh được**, nhưng phải nằm trong chỉ số **comparison coverage** và danh sách điều tra.
6. Truy vấn này giả định cùng currency, cùng grain và reference chuẩn. Trong hệ thống thật phải kiểm tra các điều kiện đó **trước khi tính**.

## 8. PostgreSQL: đối soát với dữ liệu tham chiếu trong pipeline

### 8.1. Schema minh họa và hợp đồng đo

Giả sử hệ thống có bảng đã chuẩn hóa `payment_observations`:

~~~text
payment_observations(
    tenant_id TEXT,
    source_system TEXT,
    payment_id TEXT,
    currency TEXT,
    observed_amount NUMERIC(18,2),
    ingested_at TIMESTAMPTZ
)

payment_truth_snapshot(
    snapshot_at TIMESTAMPTZ,
    tenant_id TEXT,
    payment_id TEXT,
    currency TEXT,
    reference_amount NUMERIC(18,2)
)
~~~

**Giả định quan trọng:**

- `payment_observations` có **một dòng cho mỗi giao dịch logic** trong cửa sổ đã kiểm chứng, không chứa replay thành nhiều dòng. Nếu chưa bảo đảm, phải phát hiện sự kiện lặp và xung đột payload trước khi coi số dòng là số giao dịch.
- Khóa đúng của nguồn tham chiếu là `(tenant_id, payment_id)` trong **một snapshot**. Nếu payment ID chỉ duy nhất theo source, phải đưa source vào **cả hai bảng và điều kiện JOIN**.
- Snapshot tham chiếu lúc `2026-11-02 06:00:00+07` được coi là bản chốt có thẩm quyền; phiên bản snapshot phải được giữ **bất biến** hoặc có lịch sử để tái lập.
- Cửa sổ đánh giá là các bản ghi `ingested_at` trong ngày **01/11/2026 theo UTC+07**. Đây là **kỳ nạp**, không phải kỳ phát sinh nghiệp vụ; cần chỉnh nếu báo cáo yêu cầu theo `event_at`.
- Chỉ so khi cùng currency; ngưỡng **200 đơn vị tiền + 0,1%** ở truy vấn này được áp dụng **cho riêng nhóm VND**. Để đánh giá USD, cần policy riêng có đơn vị phù hợp, không lấy 200 USD thay cho 200 VND.
- Reference không có, trùng khóa, thiếu số tiền hoặc không khớp currency được giữ là **trạng thái riêng**, không biến thành PASS/FAIL accuracy số học.

### 8.2. Truy vấn phân loại từng giao dịch với tham chiếu an toàn

~~~sql
WITH scoped AS (
    SELECT
        tenant_id, source_system, payment_id,
        currency, observed_amount, ingested_at
    FROM payment_observations
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
truth_rows AS (
    SELECT
        tenant_id, payment_id, currency, reference_amount
    FROM payment_truth_snapshot
    WHERE snapshot_at =
          TIMESTAMPTZ '2026-11-02 06:00:00+07'
),
truth_per_key AS (
    SELECT
        tenant_id, payment_id,
        COUNT(*) AS reference_matches,
        MAX(currency) AS reference_currency,
        MAX(reference_amount) AS reference_amount
    FROM truth_rows
    GROUP BY tenant_id, payment_id
),
joined AS (
    SELECT
        o.*,
        t.reference_matches,
        t.reference_currency,
        t.reference_amount,
        CASE
            WHEN o.tenant_id IS NULL OR BTRIM(o.tenant_id) = ''
              OR o.payment_id IS NULL OR BTRIM(o.payment_id) = ''
                THEN 'MISSING_KEY'
            WHEN o.observed_amount IS NULL
                THEN 'MISSING_OBSERVED'
            WHEN o.currency IS NULL OR BTRIM(o.currency) = ''
                THEN 'MISSING_CURRENCY'
            WHEN o.currency <> 'VND'
                THEN 'OUTSIDE_VND_POLICY'
            WHEN t.reference_matches IS NULL
                THEN 'NO_REFERENCE'
            WHEN t.reference_matches <> 1
                THEN 'MULTIPLE_REFERENCE'
            WHEN t.reference_amount IS NULL
                THEN 'MISSING_REFERENCE_AMOUNT'
            WHEN t.reference_currency IS NULL
              OR BTRIM(t.reference_currency) = ''
                THEN 'MISSING_REFERENCE_CURRENCY'
            WHEN o.currency <> t.reference_currency
                THEN 'CURRENCY_MISMATCH'
            ELSE 'COMPARABLE'
        END AS comparison_state
    FROM scoped AS o
    LEFT JOIN truth_per_key AS t
      ON t.tenant_id = o.tenant_id
     AND t.payment_id = o.payment_id
),
measured AS (
    SELECT
        j.*,
        CASE WHEN comparison_state = 'COMPARABLE'
             THEN observed_amount - reference_amount
             ELSE NULL
        END AS signed_error,
        CASE WHEN comparison_state = 'COMPARABLE'
             THEN GREATEST(
                200::numeric,
                0.001::numeric * ABS(reference_amount)
             )
             ELSE NULL
        END AS tolerance_amount
    FROM joined AS j
),
results AS (
    SELECT
        m.*,
        CASE
            WHEN comparison_state <> 'COMPARABLE'
                THEN comparison_state
            WHEN ABS(signed_error) <= tolerance_amount
                THEN 'WITHIN_TOLERANCE'
            ELSE 'OUT_OF_TOLERANCE'
        END AS result
    FROM measured AS m
)
SELECT
    tenant_id,
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    payment_id, currency,
    observed_amount, reference_amount,
    result,
    signed_error,
    ABS(signed_error) AS absolute_error,
    CASE
        WHEN result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
         AND reference_amount <> 0
        THEN ROUND(
            100::numeric * ABS(signed_error)
            / NULLIF(ABS(reference_amount), 0), 4
        )
        ELSE NULL
    END AS relative_error_pct,
    tolerance_amount
FROM results
ORDER BY source_group, payment_id;
~~~

**Vì sao cần CTE `truth_per_key`?** Nó phát hiện reference bị trùng theo khóa, không để phép JOIN làm nhân số giao dịch trước khi tính tỷ lệ. `MAX(reference_amount)` ở đây **không phải cách chọn sự thật** khi trùng: kết quả chỉ được sử dụng ở trạng thái `COMPARABLE` có đúng **một** hàng tham chiếu. Nếu có nhiều hàng, trạng thái là `MULTIPLE_REFERENCE` và không tính sai số.

**Những giới hạn của ví dụ:**

- Truy vấn đang áp dụng một chính sách cho **VND**. Giá trị currency ngoài VND là `OUTSIDE_VND_POLICY`, không phải sai số. Có thể triển khai chính sách theo currency bằng bảng rule registry được phê duyệt.
- Sự kiện **chưa bao giờ tới đích** không nằm trong `scoped`; muốn đo completeness bản ghi phải đối soát thêm manifest nguồn. Bản ghi thiếu `ingested_at` cũng không có trong kỳ đo do dùng cột này làm bộ lọc; cần kiểm tra ở tầng tiếp nhận.
- Nếu một giao dịch có nhiều phiên bản theo thời gian, cần xác định phiên bản quan sát tại `as_of` và phiên bản tham chiếu tương ứng; mẫu chỉ dùng **snapshot đã chốt**.
- Khi đánh giá nguồn/chứng từ tiền, hãy kiểm tra trạng thái nghiệp vụ: một khoản **đã hoàn** không nhất thiết so với số tiền capture trước hoàn. Chốt chính xác đối tượng và ý nghĩa số tiền trước khi gọi hai giá trị khác nhau là lỗi accuracy.
- Chênh lệch bị ảnh hưởng bởi **tỷ giá, thuế, phí, làm tròn hoặc đơn vị nhỏ nhất** phải được quy chuẩn theo hợp đồng, không để tolerance rộng che một phép biến đổi sai.

### 8.3. Tổng hợp tỷ lệ theo nguồn và bảo toàn trạng thái chưa so được

Giữ nguyên các CTE `scoped`, `truth_rows`, `truth_per_key`, `joined`, `measured` và `results` ở truy vấn trước. **Thay `SELECT` cuối** bằng:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS input_payments,
    COUNT(*) FILTER (
        WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
    ) AS comparable_payments,
    COUNT(*) FILTER (
        WHERE result = 'WITHIN_TOLERANCE'
    ) AS passed_payments,
    COUNT(*) FILTER (
        WHERE result = 'OUT_OF_TOLERANCE'
    ) AS failed_payments,
    COUNT(*) FILTER (WHERE result = 'NO_REFERENCE')
        AS missing_reference_count,
    COUNT(*) FILTER (WHERE result = 'MULTIPLE_REFERENCE')
        AS duplicate_reference_count,
    COUNT(*) FILTER (
        WHERE result NOT IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
    ) AS non_comparable_payments,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS comparison_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result = 'WITHIN_TOLERANCE'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
            ), 0
        ), 2
    ) AS within_tolerance_pct,
    ROUND(
        AVG(ABS(signed_error)) FILTER (
            WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
        ), 2
    ) AS mae_vnd,
    ROUND(
        100.0 * SUM(ABS(signed_error)) FILTER (
            WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
        ) / NULLIF(
            SUM(ABS(reference_amount)) FILTER (
                WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
            ), 0
        ), 4
    ) AS wape_pct
FROM results
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY input_payments DESC;
~~~

Khi `comparable_payments = 0`, `within_tolerance_pct` là **NULL**, không phải 100%. Khi `SUM(ABS(reference_amount)) = 0`, `wape_pct` cũng **NULL**. Nếu muốn báo sai số theo tenant, nguồn, loại giao dịch, giá trị lớn/nhỏ hoặc giờ, cần thêm đúng chiều nhóm **có ý nghĩa nghiệp vụ**, kèm tử số, mẫu số và số lượng không đối soát được.

**Cẩn thận với WAPE giữa các nguồn:** báo cáo chỉ có thể tổng hợp giá trị tiền của **cùng currency, cùng đơn vị**. Hệ thống đa tiền tệ cần phân nhóm theo currency hoặc quy đổi có căn cứ trước khi cộng số tiền.

## 9. Java 17+: tính chính xác bằng BigDecimal, không dùng double cho tiền

Trong Java, `BigDecimal` giúp biểu diễn các giá trị thập phân chính xác theo dữ liệu nhận vào. Khi so giá trị tiền:

- Dùng `new BigDecimal("0.001")` hoặc `BigDecimal.valueOf(...)` với đầu vào hiểu rõ, **không dùng `new BigDecimal(0.1)`** để tránh kéo theo biểu diễn nhị phân.
- Dùng `subtract`, `abs` và `compareTo`; không so `BigDecimal` bằng toán tử `==`.
- **Không làm tròn sai số hoặc threshold trước khi quyết định PASS/FAIL**. Chỉ làm tròn tỷ lệ khi xuất báo cáo.
- Cùng currency, cùng đơn vị và có reference duy nhất là điều kiện tiên quyết.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

enum AccuracyState {
    WITHIN_TOLERANCE,
    OUT_OF_TOLERANCE,
    MISSING_KEY,
    MISSING_OBSERVED,
    MISSING_CURRENCY,
    NO_REFERENCE,
    MULTIPLE_REFERENCE,
    MISSING_REFERENCE_AMOUNT,
    MISSING_REFERENCE_CURRENCY,
    CURRENCY_MISMATCH
}

record PaymentInput(
        String tenantId,
        String paymentId,
        String currency,
        BigDecimal observed,
        boolean referenceFound,
        boolean referenceUnique,
        String referenceCurrency,
        BigDecimal reference) {}

record AccuracyAssessment(
        AccuracyState state,
        BigDecimal signedError,
        BigDecimal absoluteError,
        BigDecimal relativeErrorPct,
        BigDecimal allowedError) {}

final class AccuracyRule {
    private static final BigDecimal HUNDRED =
            new BigDecimal("100");

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static AccuracyAssessment evaluate(
            PaymentInput p,
            BigDecimal absoluteTolerance,
            BigDecimal relativeToleranceRate) {

        if (absoluteTolerance == null || relativeToleranceRate == null
                || absoluteTolerance.signum() < 0
                || relativeToleranceRate.signum() < 0) {
            throw new IllegalArgumentException(
                    "Tolerance configuration must be nonnegative");
        }
        if (p == null || blank(p.tenantId()) || blank(p.paymentId())) {
            return empty(AccuracyState.MISSING_KEY);
        }
        if (p.observed() == null) {
            return empty(AccuracyState.MISSING_OBSERVED);
        }
        if (blank(p.currency())) {
            return empty(AccuracyState.MISSING_CURRENCY);
        }
        if (!p.referenceFound()) {
            return empty(AccuracyState.NO_REFERENCE);
        }
        if (!p.referenceUnique()) {
            return empty(AccuracyState.MULTIPLE_REFERENCE);
        }
        if (p.reference() == null) {
            return empty(AccuracyState.MISSING_REFERENCE_AMOUNT);
        }
        if (blank(p.referenceCurrency())) {
            return empty(AccuracyState.MISSING_REFERENCE_CURRENCY);
        }
        if (!p.currency().equals(p.referenceCurrency())) {
            return empty(AccuracyState.CURRENCY_MISMATCH);
        }

        BigDecimal signed = p.observed().subtract(p.reference());
        BigDecimal absolute = signed.abs();
        BigDecimal allowed = absoluteTolerance.max(
                p.reference().abs().multiply(relativeToleranceRate));

        // Chỉ tính % cho tham chiếu khác 0; phép so ngưỡng không
        // sử dụng giá trị đã làm tròn này.
        BigDecimal relativePct = p.reference().signum() == 0
                ? null
                : absolute.multiply(HUNDRED).divide(
                        p.reference().abs(),
                        4,
                        RoundingMode.HALF_UP);

        AccuracyState state = absolute.compareTo(allowed) <= 0
                ? AccuracyState.WITHIN_TOLERANCE
                : AccuracyState.OUT_OF_TOLERANCE;

        return new AccuracyAssessment(
                state, signed, absolute, relativePct, allowed);
    }

    private static AccuracyAssessment empty(AccuracyState state) {
        return new AccuracyAssessment(state, null, null, null, null);
    }
}
~~~

**Cách gọi minh họa:**

~~~java
BigDecimal absTol = new BigDecimal("200");
BigDecimal relTol = new BigDecimal("0.001"); // 0,1%

PaymentInput p2 = new PaymentInput(
        "A", "P2", "VND",
        new BigDecimal("100150"),
        true, true, "VND", new BigDecimal("100000"));

AccuracyAssessment result =
        AccuracyRule.evaluate(p2, absTol, relTol);

// state = WITHIN_TOLERANCE
// absoluteError = 150; relativeErrorPct = 0.1500
// allowedError = 200
~~~

**Giới hạn chủ ý của mã:** đã giả định bản ghi chỉ được đưa đến `evaluate` sau bước kiểm tra **currency thuộc chính sách VND**, **một bản ghi quan sát cho mỗi payment_id**, và **reference lấy từ đúng snapshot**. Mã chỉ kiểm tra **currency hai phía bằng nhau**, không tự xác nhận VND/USD được phép dùng cùng ngưỡng 200. Trong ứng dụng thật, phải tra **cấu hình dung sai theo currency/nguồn/loại giao dịch đã phê duyệt**, nếu không có cấu hình thì trả trạng thái kiểm soát phù hợp, không áp dụng ngưỡng sai đơn vị.

### 9.1. Bộ ca kiểm thử Java/SQL tối thiểu

| Ca | Tham chiếu | Quan sát | Ngưỡng minh họa | Kết quả mong đợi |
| --- | ---: | ---: | ---: | --- |
| T1 | 1.000.000 | 1.001.200 | 1.000 | `OUT_OF_TOLERANCE` |
| T2 | 100.000 | 100.150 | 200 | `WITHIN_TOLERANCE` |
| T3 | 10.000.000 | 10.008.000 | 10.000 | `WITHIN_TOLERANCE` |
| T4 | 0 | 50 | 200 | `WITHIN_TOLERANCE`; `relativePct = null` |
| T5 | −500.000 | −500.600 | 500 | `OUT_OF_TOLERANCE` |
| T6 | 200.000 | 200.200 | 200 | `WITHIN_TOLERANCE` ở dấu `≤` |
| T7 | Thiếu reference | 400.000 | Không tính | `NO_REFERENCE` |
| T8 | Hai reference cùng khóa | 400.000 | Không tính | `MULTIPLE_REFERENCE` |
| T9 | 1.000 VND | 1.000 USD | Không tính | `CURRENCY_MISMATCH` |
| T10 | 0 | 0 | 200 | PASS theo quy tắc minh họa; % tương đối **không xác định** |
| T11 | Giá trị gần 0 | Lệch rất nhỏ | Theo chính sách | Tỷ lệ tương đối rất lớn; so ngưỡng với **số tuyệt đối chưa làm tròn** |
| T12 | Âm ở reference, dương ở observed | Đảo dấu | Theo chính sách | Sai số phải tính \(|o-r|\), không phải \(||o|-|r||\) |

Khi dữ liệu có phép chuyển từ `DECIMAL` sang số nguyên nhỏ nhất của tiền tệ hoặc qua API JSON, nên thử thêm **các giá trị ở ranh giới làm tròn**, số có phần lẻ bất thường và các giá trị rất lớn; việc tràn kiểu hoặc chuẩn hóa sai đơn vị cũng là lỗi dữ liệu/triển khai cần phát hiện.

## 10. Đưa ngưỡng dung sai vào giám sát và xử lý pipeline

### 10.1. Một bản ghi có thể có nhiều kết quả kiểm soát

Không nên ép tất cả tình huống thành `PASS`/`FAIL` của accuracy:

| Trạng thái | Diễn giải | Hành động gợi ý |
| --- | --- | --- |
| `WITHIN_TOLERANCE` | Có reference duy nhất, đúng đơn vị; độ lệch không vượt ngưỡng. | Ghi pass và vẫn tiếp tục các rule khác. |
| `OUT_OF_TOLERANCE` | Có thể so và độ lệch vượt ngưỡng. | Cách ly hoặc chặn sử dụng ở điểm rủi ro cao, ghi bằng chứng và mở điều tra. |
| `NO_REFERENCE` | Không tìm được giá trị có thẩm quyền. | Kiểm tra completeness/timeliness của nguồn tham chiếu và danh sách ID thiếu. |
| `MULTIPLE_REFERENCE` | Một khóa khớp nhiều hàng tham chiếu. | Điều tra uniqueness/version, không tự chọn một hàng. |
| `CURRENCY_MISMATCH` | Không cùng đơn vị. | Kiểm tra mapping, source contract hoặc quy đổi đã duyệt; không so số trực tiếp. |
| `MISSING_OBSERVED` | Giá trị quan sát không có. | Quy tắc completeness cho amount; chưa thể kết luận sai số. |
| `UNKNOWN_CONTEXT` hoặc `CHECK_ERROR` | Không xác định được chính sách hoặc bộ máy so sánh bị lỗi. | Giữ trạng thái chưa kiểm chứng, retry có giới hạn hoặc dừng công bố theo mức rủi ro. |

Không dùng `COALESCE(observed_amount,0)` hay `COALESCE(reference_amount,0)` để tính sai số trừ khi **hợp đồng nghiệp vụ thật sự quy định** giá trị 0 thay thế. Việc này dễ khiến bản ghi thiếu reference bị tính là sai lệch lớn hoặc giá trị sai lại trông có vẻ đúng.

### 10.2. Quy trình kiểm soát

~~~mermaid
flowchart TD
    A[Nhận dữ liệu và lưu bản gốc] --> B[Kiểm tra khóa, đơn vị, ngữ cảnh]
    B --> C[Đối soát với nguồn có thẩm quyền tại as-of]
    C --> D{Có đúng một reference hợp lệ?}
    D -->|Không| E[NO_REFERENCE / MULTIPLE_REFERENCE / CHECK_ERROR]
    D -->|Có| F[Tính sai số có dấu và tuyệt đối]
    F --> G[Chọn dung sai đúng rule, currency, đối tượng]
    G --> H{Sai số <= dung sai?}
    H -->|Có| I[WITHIN_TOLERANCE]
    H -->|Không| J[OUT_OF_TOLERANCE: cảnh báo/cách ly]
    E --> K[Điều tra nguồn và metadata]
    J --> K
    K --> L[Sửa nguyên nhân, nạp lại idempotent, đối soát lại]
    L --> M[Đo lại theo nhóm và tại as-of mới]
    I --> N[Giám sát tỷ lệ, MAE, WAPE và coverage]
    M --> N
~~~

Một sự kiện so sánh được nhưng **đến sau thời điểm ra quyết định** có thể đạt accuracy và không đạt **timeliness**. Sau khi nạp lại, phải giữ **kết quả lịch sử theo as-of** và đo lại trạng thái phục hồi riêng; không sửa đè làm mất bằng chứng lỗi gốc.

### 10.3. Cảnh báo theo nhóm và độ lớn sai lệch

Để tránh che khuất lỗi cục bộ, dashboard nên có:

| Nhóm chỉ số | Nội dung | Vì sao cần |
| --- | --- | --- |
| **Độ bao phủ so sánh** | Input, so được, thiếu reference, trùng reference, sai đơn vị, kiểm tra lỗi. | Tỷ lệ PASS không phản ánh bản ghi chưa được kiểm tra. |
| **Kết quả dung sai** | PASS/FAIL và tỷ lệ theo nguồn, tenant, loại giao dịch, currency, giờ. | Một nguồn nhỏ có thể sai nặng dù tỷ lệ chung cao. |
| **Độ lớn và hướng sai số** | MAE, p95 sai số tuyệt đối, RMSE, signed bias, sai số cực đại. | Nhận diện lỗi lớn và sai lệch có hệ thống. |
| **Chỉ số quy mô** | WAPE hoặc chỉ số tương đối phù hợp, kèm quy mô reference. | Phân biệt sai lệch nhỏ/lớn theo giá trị tham chiếu. |
| **Ngoại lệ chính sách** | Bản ghi dùng dung sai khác, giao dịch reference 0, bản ghi cách ly/được miễn trừ. | Phát hiện lạm dụng ngưỡng và che lỗi. |
| **Trạng thái hồi phục** | Backfill, retry, khóa idempotency, đối soát sau sửa, tồn đọng. | Đảm bảo lỗi được xử lý thay vì chỉ ẩn ở tầng đích. |

Ngưỡng minh họa có thể gồm:

- Cảnh báo ngay khi có một vi phạm **nghiêm trọng** trong luồng thanh toán trọng yếu.
- Cảnh báo khi **tỷ lệ ngoài dung sai** tăng bất thường trong một nguồn hoặc nhóm giá trị lớn.
- Cảnh báo khi **comparison coverage** giảm do thiếu hoặc trùng reference.
- Cảnh báo khi **signed bias** liên tục cùng dấu sau một bản nâng cấp ETL hoặc thay đổi quy đổi đơn vị.
- Giữ đồng thời giám sát **lỗi tuyệt đối lớn nhất** để không bị WAPE/MAE tổng hợp che một giao dịch sai nặng.

Ngưỡng và thời hạn cảnh báo cụ thể phải được chủ sở hữu dữ liệu và nghiệp vụ dùng dữ liệu **phê duyệt**, không suy ra chỉ từ số liệu một ngày.

### 10.4. Xử lý bản ghi vượt dung sai

1. **Bảo toàn bản ghi gốc:** khóa, nguồn, giá trị quan sát, giá trị tham chiếu, currency, snapshot, phiên bản rule, thời điểm chốt, sai số có dấu và tuyệt đối.
2. **Kiểm chứng đúng cặp đối chiếu:** xác nhận khóa là duy nhất, đúng giao dịch, cùng trạng thái nghiệp vụ, không bỏ qua hoàn tiền/hủy/thuế/phí.
3. **Kiểm tra biến đổi:** mapping, làm tròn, scale, tỷ giá, đơn vị nhỏ nhất và sự kiện retry có thể gây chênh lệch.
4. **Xác định severity:** khác biệt nhỏ theo % không nhất thiết là rủi ro nhỏ trong thanh toán; cũng không dừng toàn hệ thống cho một lỗi không trọng yếu nếu có thể cách ly.
5. **Sửa tại nguồn hoặc bước biến đổi gây lỗi**, không tùy tiện tăng tolerance để tất cả bản ghi thành PASS.
6. **Nạp lại có idempotency**, đo cùng quy tắc trước/sau sửa và đối soát số bản ghi/chênh lệch còn lại.
7. **Đóng sự cố bằng bằng chứng:** nguồn xác nhận, owner phê duyệt, kết quả SQL/Java tái lập, theo dõi nhóm bị ảnh hưởng.

## 11. Những lỗi thiết kế phổ biến

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng chênh lệch có dấu trung bình như chỉ số accuracy duy nhất. | Sai số dương/âm triệt tiêu. | Theo dõi MAE, RMSE, tỷ lệ vượt dung sai và signed bias riêng. |
| Chia sai số cho observed thay vì reference mà không công bố. | Phần trăm thay đổi theo cách chọn mẫu số. | Ghi rõ công thức và nguồn tham chiếu có thẩm quyền. |
| Chia cho reference bằng 0, hoặc tự gán 0%. | Kết quả vô nghĩa hoặc lỗi runtime. | Đánh dấu relative error không xác định; dùng rule tuyệt đối riêng. |
| Dùng \((|o|-|r|)\) thay vì \(|o-r|\). | Che lỗi đảo dấu. | Trừ hai giá trị **có dấu**, rồi mới lấy trị tuyệt đối. |
| Dùng tỷ lệ 0,1 thay cho 0,1%. | Dung sai rộng gấp **100 lần**. | Quy ước lưu tỷ lệ thập phân `0.001` = 0,1%. |
| Trộn VND với USD hoặc đồng với xu. | Sai đơn vị; sai số số học vô nghĩa. | Chuẩn hóa/đối chiếu đơn vị theo hợp đồng trước khi đo. |
| Lấy số tham chiếu hiện tại cho giao dịch lịch sử. | Đối soát sai do nguồn đã điều chỉnh. | Snapshot/valid-time/as-of và lịch sử tham chiếu. |
| JOIN nhiều reference cho một ID rồi đếm số dòng JOIN. | Nhân bản giao dịch, sai mẫu số và chỉ số. | Kiểm tra số hàng khớp; giữ `MULTIPLE_REFERENCE` riêng. |
| Coi thiếu reference là giá trị 0. | Sai số bịa hoặc PASS giả. | Trạng thái `NO_REFERENCE`, đối soát nguồn. |
| So sánh tiền bằng `double` và làm tròn trước khi so. | Sai lệch biểu diễn và quyết định ranh giới sai. | `NUMERIC`/`BigDecimal`, làm tròn chỉ sau quyết định. |
| Nới tolerance khi lỗi tăng mà không phê duyệt. | Che lỗi hệ thống, chất lượng nhìn tăng giả. | Điều tra nguyên nhân, version rule và kiểm thử hồi quy. |
| Báo MAE/WAPE thấp rồi kết luận mọi giao dịch đạt. | Một số giao dịch lớn/rủi ro có thể FAIL. | Bảng lỗi cấp giao dịch, ngưỡng trọng yếu và số tuyệt đối. |
| Chỉ đo dữ liệu đã đến và có reference. | Mất completeness, nguồn không gửi và thiếu đối soát. | Báo comparison coverage, số dòng kỳ vọng và quarantine. |

## 12. Bài tập thực hành

Một hệ thống theo dõi số tiền VND của các giao dịch đã chuẩn hóa. Hợp đồng minh họa cho phép sai khác:

\[
T(r)=\max(200\text{ VND},\ 0{,}001|r|).
\]

Tập dữ liệu có **7** giao dịch:

| ID | Reference (VND) | Observed (VND) |
| --- | ---: | ---: |
| A | 2.000.000 | 2.001.500 |
| B | 80.000 | 80.190 |
| C | 4.000.000 | 3.997.000 |
| D | 0 | 120 |
| E | −300.000 | −299.500 |
| F | 200.000 | 200.200 |
| G | Chưa có | 450.000 |

**Câu hỏi**

1. Tính **sai số có dấu**, **sai số tuyệt đối**, **sai số tương đối** (nếu xác định được), dung sai và trạng thái của A–F.
2. Tính **tỷ lệ trong dung sai** trên số giao dịch so sánh được và **comparison coverage** trên cả 7 giao dịch.
3. Tính **MAE** trên A–F; giải thích vì sao MAE không trả lời được câu hỏi có giao dịch nào vượt ngưỡng không.
4. G có được đánh dấu sai số 450.000 VND bằng cách thay reference thiếu bằng 0 không? Tại sao?
5. Nếu nghiệp vụ quy định “số dư 0 phải khớp chính xác 0”, trạng thái của D cần thay đổi như thế nào?
6. Nếu reference của E âm nhưng observed của E dương 299.500, phải tính sai số tuyệt đối bằng cách nào?
7. Nêu ba ca kiểm thử bổ sung cho SQL/Java và hai tín hiệu dashboard cần theo dõi để phân biệt **lỗi dữ liệu** với **lỗi nguồn đối chiếu**.

### Gợi ý đáp án

| ID | Sai số có dấu | Sai số tuyệt đối | Sai số tương đối | \(T(r)\) | Kết quả |
| --- | ---: | ---: | ---: | ---: | --- |
| A | +1.500 | 1.500 | 0,075% | 2.000 | **PASS** |
| B | +190 | 190 | 0,2375% | 200 | **PASS** theo ngưỡng sàn |
| C | −3.000 | 3.000 | 0,075% | 4.000 | **PASS** |
| D | +120 | 120 | Không xác định | 200 | **PASS** theo ví dụ, trừ khi có chính sách 0 bắt buộc |
| E | +500 | 500 | ≈0,1667% | 300 | **FAIL** |
| F | +200 | 200 | 0,1% | 200 | **PASS** ở ranh giới |
| G | Chưa tính | Chưa tính | Chưa tính | Chưa tính | **NO_REFERENCE** |

1. Các con số ở bảng cho thấy **5/6** giao dịch so được nằm trong dung sai; riêng E sai 500 VND so với ngưỡng 300 VND nên FAIL. B có sai số tương đối cao hơn 0,1% nhưng vẫn PASS vì 190 VND nằm trong ngưỡng sàn 200 VND.
2. **Within-tolerance rate** = \(5/6\approx83{,}33\%\); **comparison coverage** = \(6/7\approx85{,}71\%\). Hai mẫu số khác nhau trả lời hai câu hỏi khác nhau.
3. Tổng sai số tuyệt đối A–F = \(1.500+190+3.000+120+500+200=5.510\) VND; **MAE** = \(5.510/6\approx918{,}33\) VND/giao dịch. MAE là trung bình, không xác định quy tắc từng dòng; E vẫn FAIL.
4. **Không.** Thiếu tham chiếu nghĩa là **chưa đối soát được**. Thay NULL bằng 0 bịa ra một giá trị “sự thật” và làm sai cả chỉ số accuracy lẫn comparison coverage.
5. D phải **FAIL** theo quy tắc đặc thù `r=0 → o phải bằng 0`, dù quy tắc dung sai tổng quát cho PASS. Chính sách nào ưu tiên phải được versioned và phê duyệt.
6. Sai số tuyệt đối của trường hợp reference −300.000, observed +299.500 là \(|299.500-(-300.000)|=599.500\) VND, **không phải 500 VND**.
7. Kiểm thử: reference bằng 0; observed/reference khác dấu; chênh lệch đúng bằng ngưỡng; currency không khớp; reference trùng khóa; dữ liệu `NUMERIC` có phần lẻ. Dashboard nên có **tỷ lệ vượt dung sai theo nguồn** và **comparison coverage/số NO_REFERENCE/MULTIPLE_REFERENCE theo nguồn**, bên cạnh signed bias và MAE.

## Ghi nhớ

- **Sai số có dấu** \(o-r\) cho biết hướng lệch; **sai số tuyệt đối** \(|o-r|\) cho biết độ lớn; **sai số tương đối** \(|o-r|/|r|\) chỉ xác định khi reference khác 0.
- **Dung sai** là **quy tắc nghiệp vụ được phê duyệt**, không phải tính chất tự nhiên của dữ liệu hay độ rộng kiểu số. Ngưỡng tuyệt đối, tương đối, `max`, `min` và ngưỡng cộng cho **kết quả khác nhau**.
- Không thể đo accuracy có căn cứ nếu **không có nguồn tham chiếu đáng tin cậy, cùng đơn vị, cùng grain, khóa đúng và snapshot thời gian phù hợp**.
- Luôn báo cả **tỷ lệ trong dung sai**, **comparison coverage**, số **NO_REFERENCE/MULTIPLE_REFERENCE**, sai số tuyệt đối và các chỉ số tổng hợp; đừng để WAPE/MAE che lỗi cục bộ.
- Với tiền tệ, ưu tiên **`NUMERIC` trong SQL** và **`BigDecimal` trong Java**, không làm tròn trước phép so ngưỡng và không biến `NULL` thành 0.
- Trong `DATA_QUALITY`, đo sai số là một phần của quản trị sáu chiều chất lượng: kết hợp data profiling, quy tắc và chỉ số, phát hiện bất thường, cách ly/nạp bù bản ghi lỗi, theo dõi theo nguồn và bảo vệ mục đích sử dụng dữ liệu.
