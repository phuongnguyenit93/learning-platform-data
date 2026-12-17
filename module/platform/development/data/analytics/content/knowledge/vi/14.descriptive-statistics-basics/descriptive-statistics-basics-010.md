# Lựa chọn thống kê bền vững trước ngoại lệ

> **Ý chính:** Một giá trị bất thường có thể làm trung bình và độ lệch chuẩn thay đổi rất mạnh, trong khi trung vị và các thước đo phân tán bền vững thay đổi ít hơn. Nhưng **bền vững không có nghĩa là luôn tốt hơn**: chọn chỉ số dựa trên điều cần đo, cách dữ liệu được sinh ra và quyết định kinh doanh cần hỗ trợ. Một trường hợp xử lý lâu bất thường có thể là lỗi ghi nhận, cũng có thể là sự cố thật mà doanh nghiệp nhất thiết phải quan tâm.

Trong chương **Thống kê mô tả cơ bản** của module **DATA_ANALYTICS**, người học dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trước mọi phép so sánh hay mô hình, ta cần biết số liệu đang mô tả **một trải nghiệm điển hình**, **khối lượng công việc trung bình**, hay **phần đuôi rủi ro** của phân phối. Ba mục tiêu đó có thể cần ba thước đo khác nhau.

Sau bài học, bạn có thể:

1. Phân biệt ngoại lệ thống kê (*outlier*) với dữ liệu sai hoặc sự kiện hiếm nhưng hợp lệ.
2. Tính và giải thích **trung bình, trung vị, trung bình cắt ngọn, trung bình Winsor hóa, phân vị, IQR và MAD**.
3. Hiểu cách một quan sát cực trị ảnh hưởng đến từng thống kê, kể cả ví dụ có tính tay.
4. Dùng **pandas/NumPy** và **R** thực hiện kiểm tra tự chứa mà không âm thầm xóa bản ghi.
5. Chọn thước đo đúng với KPI, đối soát dữ liệu đầu vào, báo cáo độ bất định và trình bày tác động đối với quyết định.

## 1. “Ngoại lệ” là gì và vì sao chưa nên loại ngay?

Giả sử bộ phận vận hành của một ứng dụng cho thuê muốn mô tả **thời gian hoàn tất xử lý yêu cầu đặt chỗ**. Phần lớn yêu cầu được xử lý trong khoảng 8–14 phút, nhưng một yêu cầu mất **82 phút**.

Ta cần phân biệt ba tình huống:

| Tình huống | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| **Lỗi đo lường hoặc nhập liệu** | Hệ thống ghi 82 phút do trừ nhầm múi giờ, kết thúc chưa đóng, hoặc nhập 82 thay vì 8,2. | Xác minh log gốc; sửa theo dữ liệu có thẩm quyền hoặc cách ly nếu không thể khôi phục. |
| **Ngoại lệ hợp lệ** | Một yêu cầu thật sự mất 82 phút vì sự cố thanh toán hoặc phụ thuộc đối tác. | **Giữ trong dữ liệu**, theo dõi tác động đến trải nghiệm và KPI đuôi. |
| **Nhóm quần thể khác** | Đơn cần duyệt thủ công có thời gian xử lý dài hơn đơn tự động. | Xem xét phân khúc theo loại quy trình, không đơn giản xóa nhóm chậm. |

Một điểm nằm xa phần lớn dữ liệu là **tín hiệu điều tra**, không tự động là giá trị sai. Quy tắc ngoại lệ thống kê cũng không đủ để tuyên bố gian lận, thất bại kỹ thuật hay vi phạm SLA.

### Câu hỏi kinh doanh quyết định thước đo

- **“Khách hàng điển hình phải đợi bao lâu?”** → ưu tiên **trung vị** cùng phân phối.
- **“Đội vận hành cần bao nhiêu phút xử lý cho mỗi đơn, để dự toán nhân sự?”** → **trung bình và tổng thời gian thực tế** có thể quan trọng; không được bỏ chi phí của những ca dài nếu đó là ca thật.
- **“Đuôi trải nghiệm chậm có đáng lo không?”** → theo dõi **P90/P95/P99**, tỷ lệ quá ngưỡng, số trường hợp cực trị và nguyên nhân.
- **“Muốn so sánh thời gian điển hình giữa hai quy trình, ít bị một ca hiếm chi phối?”** → xem **trung vị** hoặc **trung bình cắt ngọn**, kèm thông tin về đuôi và số mẫu.
- **“Muốn loại dữ liệu đo sai?”** → cần kiểm tra chất lượng và bằng chứng nguồn, **không** chỉ một công thức phân vị.

## 2. Bộ dữ liệu minh họa tự chứa

Toàn bộ dữ liệu dưới đây **giả định để học**, không phải số liệu doanh nghiệp thật. Mỗi dòng là một yêu cầu đặt chỗ duy nhất đã hoàn tất, có đơn vị **phút** và cách đo thời gian thống nhất. Một đơn mất 82 phút được xem là **đã được ghi nhận hợp lệ** cho phần phân tích mô tả; việc nó có phải sự cố thật cần được xác minh trong tình huống sản xuất.

| booking_id | duration_minutes |
|---|---:|
| B01 | 8 |
| B02 | 9 |
| B03 | 10 |
| B04 | 10 |
| B05 | 11 |
| B06 | 11 |
| B07 | 12 |
| B08 | 13 |
| B09 | 14 |
| B10 | **82** |
| **Tổng** | **180** |

Dãy đã sắp tăng dần:

```text
8, 9, 10, 10, 11, 11, 12, 13, 14, 82
```

**Hợp đồng dữ liệu:**

- **Grain:** một yêu cầu đặt chỗ (`booking_id`) đã hoàn tất; mỗi ID xuất hiện đúng một lần.
- **Biến đo:** `duration_minutes` từ thời điểm bắt đầu đến khi xử lý xong, đo bằng phút; không trộn giây và phút.
- **Quần thể phân tích:** các yêu cầu hoàn tất trong cửa sổ quan sát đã chốt. Nếu yêu cầu chưa hoàn tất bị loại khỏi bảng, thống kê **chỉ mô tả ca đã hoàn tất**, có thể thiên lệch so với toàn bộ yêu cầu.
- **Giá trị âm/thiếu:** không được tự thay bằng 0. Phải kiểm tra quy tắc và lưu trường hợp bất thường.
- **Trạng thái:** trong ví dụ, mọi dòng đều là ca hoàn tất. Khi có hủy, lỗi, timeout hoặc các loại quy trình khác, phải định nghĩa riêng cách tính KPI.
- **Thời gian và múi giờ:** cần chuẩn hóa nguồn timestamp trước khi trừ thời gian; không lấy hiệu của hai chuỗi giờ địa phương thiếu múi giờ nếu có nguy cơ đổi ngày/DST.

Bộ dữ liệu 10 dòng rất nhỏ, phù hợp để minh họa phép tính, **không đủ** để khẳng định ổn định của các phân vị cao trong hoạt động thực tế.

## 3. Trung bình so với trung vị: kết quả khác nhau như thế nào?

### 3.1. Trung bình cộng (*mean*)

Với `n` quan sát có giá trị `x_1,\dots,x_n`:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i.
\]

Trong ví dụ:

\[
\bar{x}=\frac{8+9+10+10+11+11+12+13+14+82}{10}
=\frac{180}{10}=\boxed{18\ \text{phút}}.
\]

**Ưu điểm:** dùng toàn bộ tổng giá trị, có ý nghĩa khi dự toán **tổng thời gian** hoặc chi phí tương ứng với thời lượng thật. **Hạn chế:** một ca 82 phút kéo trung bình lên mạnh; 18 phút không mô tả tốt “ca điển hình” khi chín trong mười ca có thời gian từ 8–14 phút.

### 3.2. Trung vị (*median*)

Trung vị là giá trị nằm giữa dữ liệu đã sắp xếp. Với `n=10` (chẵn), lấy trung bình **quan sát thứ 5 và thứ 6**:

\[
\operatorname{Median}(x)=\frac{11+11}{2}=\boxed{11\ \text{phút}}.
\]

**Ưu điểm:** ít nhạy với việc một số ít quan sát có độ lớn cực trị; phù hợp để mô tả **trung tâm điển hình** khi phân phối lệch. **Hạn chế:** không thay thế tổng khối lượng thực tế, dễ che giấu phần đuôi, và không nói rõ mọi người trải nghiệm giống nhau.

| Chỉ số | Giá trị trên 10 ca | Ý nghĩa |
|---|---:|---|
| Tổng thời gian | **180 phút** | Tổng thời lượng xử lý của 10 ca quan sát. |
| Trung bình | **18 phút** | Trung bình tất cả ca, chịu ảnh hưởng lớn từ B10. |
| Trung vị | **11 phút** | Mốc giữa của dãy quan sát, phản ánh phần trung tâm tốt hơn trong ví dụ. |
| Số ca trên 20 phút | **1/10 = 10%** | Tần suất vượt một ngưỡng minh họa; cần xác định ngưỡng SLA từ nghiệp vụ. |

**Điều không được kết luận:** “Thời gian đúng là 11 phút, 82 phút là số sai.” Cả trung bình 18 và trung vị 11 đều **đúng về số học** cho dữ liệu này; chúng trả lời những câu hỏi khác nhau.

## 4. So sánh khi thay một giá trị cực trị

Để thấy độ nhạy của thống kê, hãy tạo **một kịch bản thay thế độc lập**, chỉ đổi B10 từ 82 phút thành **15 phút**. Đây là một giả định “nếu B10 không cực trị” để kiểm tra độ nhạy, **không phải chỉnh sửa dữ liệu gốc**.

| Chỉ số | Dữ liệu có B10 = 82 | Kịch bản B10 = 15 | Nhận xét |
|---|---:|---:|---|
| Tổng 10 ca | 180 | 113 | Tổng thay đổi 67 phút. |
| Trung bình | **18,0** | **11,3** | Giảm **6,7 phút**, rất nhạy với ca cực trị. |
| Trung vị | **11,0** | **11,0** | Không đổi trong ví dụ này. |
| Trung bình cắt ngọn 10% mỗi phía | **11,25** | **11,25** | Không đổi khi chỉ thay phần tử lớn nhất mà phần tử đó vẫn bị cắt. |
| Trung bình Winsor hóa 10% mỗi phía | **11,3** | **11,3** | Không đổi vì giá trị lớn nhất đều được thay bằng giá trị lớn thứ hai là 14. |

**Kiểm tra phép tính:** Tổng sau thay = `180 - 82 + 15 = 113`, nên trung bình = `113/10 = 11,3`. Trung vị vẫn là (`11 + 11`)/2.

Hai biến thể “cắt ngọn” và “Winsor hóa” cần được định nghĩa rõ. Không nên gọi chúng là “trung bình đã bỏ dữ liệu lỗi”: ở đây ta **không có bằng chứng B10 là lỗi**; chỉ đang tính những thống kê khác để đánh giá độ nhạy.

## 5. Trung bình cắt ngọn (*trimmed mean*)

**Trung bình cắt ngọn** loại khỏi phép tính một tỷ lệ đã định của các quan sát nhỏ nhất **và** lớn nhất, rồi lấy trung bình phần còn lại.

Với 10 quan sát và cắt **10% mỗi đầu**, ta bỏ **1 số nhỏ nhất** và **1 số lớn nhất**:

```text
[8] | 9, 10, 10, 11, 11, 12, 13, 14 | [82]
       <-- 8 giá trị được giữ -->
```

\[
\bar{x}_{\text{trim 10\%}}
=\frac{9+10+10+11+11+12+13+14}{8}
=\frac{90}{8}=\boxed{11{,}25\ \text{phút}}.
\]

### Khi nào nên dùng?

- Khi muốn mô tả **mức điển hình** nhưng vẫn giữ ảnh hưởng của nhiều giá trị trung tâm, thay vì chỉ lấy trung vị.
- Khi tỷ lệ cắt đã **được chọn trước** và giải thích, không điều chỉnh tùy ý đến khi kết quả nhìn thuận lợi.
- Khi có đủ cỡ mẫu để việc cắt thực sự có ý nghĩa, và vẫn theo dõi các quan sát bị cắt trong báo cáo rủi ro.

**Giới hạn cần nhớ:**

- “Cắt 10% mỗi đầu” nghĩa là tổng cộng **20% số quan sát** bị loại khỏi phép tính nếu số lượng chia hết phù hợp, không phải tổng cộng 10%.
- Với cỡ mẫu nhỏ, số dòng cắt là số nguyên theo quy tắc triển khai. Chẳng hạn trong `scipy.stats.trim_mean`, số dòng cắt mỗi đầu là phần nguyên của `proportiontocut × n`; với `n = 9` và `proportiontocut = 0,1`, phần nguyên bằng 0 nên **không có dòng nào bị cắt**.
- Dùng trimmed mean sẽ **làm mất ảnh hưởng của các ca cực trị lên chỉ số trung tâm được báo**, nhưng không làm biến mất chi phí hay trải nghiệm của các ca đó trong thế giới thực.
- Tỷ lệ cắt cao có thể bỏ nhiều quan sát hợp lệ. Cần nêu rõ phần trăm, số dòng và lý do.

## 6. Trung bình Winsor hóa (*winsorized mean*)

**Winsor hóa** khác cắt ngọn ở chỗ **giữ đủ số lượng dòng**, nhưng thay các giá trị nằm ngoài hai ngưỡng bằng giá trị tại ngưỡng đã định.

Với 10 quan sát và 10% mỗi đầu theo **thứ hạng quan sát**:

- Giá trị nhỏ nhất **8** được thay bằng giá trị nhỏ thứ hai **9**.
- Giá trị lớn nhất **82** được thay bằng giá trị lớn thứ hai **14**.
- Tám giá trị còn lại giữ nguyên.

Dãy sau Winsor hóa:

```text
9, 9, 10, 10, 11, 11, 12, 13, 14, 14
```

\[
\bar{x}_{\text{winsor 10\%}}
=\frac{113}{10}=\boxed{11{,}3\ \text{phút}}.
\]

| Khía cạnh | Trimmed mean | Winsorized mean |
|---|---|---|
| Cách xử lý hai đầu | **Loại** các quan sát ngoài ngưỡng khỏi phép tính. | **Thay** chúng bằng giá trị biên đã chọn. |
| Số phần tử đưa vào phép lấy trung bình | Giảm (ví dụ còn 8). | Không đổi (ví dụ vẫn 10). |
| Kết quả trên ví dụ | **11,25 phút** | **11,3 phút** |
| Cần công bố | Tỷ lệ và số dòng bị cắt. | Tỷ lệ, quy tắc ngưỡng và số giá trị bị thay. |
| Sai lầm thường gặp | Xem chỉ số này là tổng chi phí thực. | Ghi đè tiền/thời gian **gốc** bằng số đã chặn ngưỡng. |

Có nhiều **quy ước xác định ngưỡng Winsor** (theo thứ hạng hoặc theo phân vị nội suy). Kết quả có thể khác giữa công cụ nếu không ghi chính xác phương pháp. Bài này chọn **thay 1 giá trị thấp nhất bằng giá trị thấp thứ hai, và 1 giá trị cao nhất bằng giá trị cao thứ hai** — dễ tái hiện với 10 dòng.

**Không thay thế cột dữ liệu thô.** Nếu cần dùng Winsor hóa cho mô hình nhạy với cực trị, hãy tạo một cột dẫn xuất có tên và phiên bản quy tắc, giữ được cả giá trị gốc và cờ ngoại lệ.

## 7. Độ phân tán bền vững: IQR và MAD

Trung bình/trung vị cho biết **mức trung tâm**, nhưng không cho biết phân phối có trải rộng hay không. Độ lệch chuẩn (`standard deviation`) nhạy với cực trị vì bình phương sai khác so với trung bình.

Hai thước đo phân tán ít chịu ảnh hưởng bởi một số cực trị là **IQR** và **MAD**.

### 7.1. IQR: khoảng tứ phân vị

\[
\mathrm{IQR}=Q_{0.75}-Q_{0.25}.
\]

Trong ví dụ, dùng **phân vị nội suy tuyến tính** như mặc định của `pandas.Series.quantile()` hoặc `numpy.quantile()` với `method="linear"`, tương ứng quy ước `type = 7` của R:

- `Q1 = Q_{0.25} = 10` phút.
- `Q3 = Q_{0.75} = 12,75` phút.
- `IQR = 12,75 - 10 = 2,75` phút.

**Chú ý:** Các sách/biểu đồ hộp có thể dùng quy tắc tính tứ phân vị khác, như **Tukey hinges**, nên số tứ phân vị và hàng rào có thể khác. Khi so kết quả giữa công cụ, phải ghi rõ quy ước phân vị.

### 7.2. Hàng rào 1,5 × IQR chỉ là tín hiệu kiểm tra

Quy tắc thăm dò phổ biến:

\[
\mathrm{LowerFence}=Q1-1{,}5\mathrm{IQR},\qquad
\mathrm{UpperFence}=Q3+1{,}5\mathrm{IQR}.
\]

Thay số:

\[
\begin{aligned}
\mathrm{LowerFence}&=10-1{,}5\times2{,}75=5{,}875,\\
\mathrm{UpperFence}&=12{,}75+1{,}5\times2{,}75=16{,}875.
\end{aligned}
\]

B10 = **82** phút vượt hàng rào trên 16,875; các giá trị còn lại nằm trong hàng rào. Đây là **cờ ngoại lệ thống kê**, không chứng minh 82 là dữ liệu sai, không phải ngưỡng SLA và không phải xác suất lỗi.

Với phân phối vốn lệch mạnh, rất nhiều giá trị hợp lệ có thể nằm ngoài 1,5 × IQR. Hàng rào cũng không phù hợp như quy tắc mặc định cho mọi nhóm cỡ mẫu rất nhỏ hoặc dữ liệu nhiều số 0.

### 7.3. MAD: median absolute deviation

Trong bài, **MAD thô** được định nghĩa:

\[
\operatorname{MAD}(x)
=\operatorname{Median}_i\left(|x_i-\operatorname{Median}(x)|\right).
\]

Trung vị = 11. Các độ lệch tuyệt đối:

```text
|8-11|=3, |9-11|=2, |10-11|=1, |10-11|=1,
|11-11|=0, |11-11|=0, |12-11|=1, |13-11|=2,
|14-11|=3, |82-11|=71
```

Sắp các độ lệch:

```text
0, 0, 1, 1, 1, 1, 2, 2, 3, 71
```

Trung vị của chúng = **1 phút**, nên:

\[
\boxed{\operatorname{MAD}_{\mathrm{raw}}=1\ \text{phút}}.
\]

Để dùng như **ước lượng độ lệch chuẩn bền vững trong trường hợp phân phối gần chuẩn**, người ta thường nhân MAD thô với khoảng **1,4826**:

\[
\operatorname{MAD}_{\mathrm{normal}}
\approx 1{,}4826\times 1=1{,}4826\ \text{phút}.
\]

**Hai cách chuẩn hóa cần phân biệt:**

- `R::mad(x)` mặc định dùng `constant = 1.4826`, do đó trả **MAD đã chuẩn hóa**, không phải MAD thô.
- `scipy.stats.median_abs_deviation(x, scale="normal")` cũng trả giá trị đã hiệu chỉnh để tương thích với độ lệch chuẩn khi phân phối gần chuẩn. Còn `np.median(np.abs(x - np.median(x)))` trả **MAD thô**.
- Cột có rất nhiều giá trị lặp có thể làm `MAD = 0`; khi đó không được chia cho MAD để tính điểm ngoại lệ, mà cần phương án thay thế và kiểm tra dữ liệu.

### 7.4. Điểm lệch chuẩn hóa bền vững (*modified z-score*)

Một cách gắn cờ cực trị dựa trên median và MAD thô:

\[
z_i^{*}
=0{,}6745\frac{x_i-\operatorname{Median}(x)}
{\operatorname{MAD}_{\mathrm{raw}}}.
\]

Với B10:

\[
z_{\mathrm{B10}}^{*}
=0{,}6745\times\frac{82-11}{1}
\approx\boxed{47{,}89}.
\]

Ngưỡng `|z*| > 3,5` đôi khi được dùng như **heuristic để rà soát** trong bối cảnh phù hợp, không phải một luật đúng cho mọi phân phối và cỡ mẫu. Điểm có `|z*|` lớn cần được gắn cờ và điều tra theo nghiệp vụ; không tự xóa.

## 8. Phân vị cao: cần theo dõi đuôi ngay cả khi dùng thống kê bền vững

Các phân vị như `P50` (trung vị), `P90` và `P95` thường được dùng trong sản phẩm để theo dõi độ trễ, thời gian xử lý, tốc độ phản hồi hoặc thời gian giao dịch. **P95 không nhất thiết là thống kê bền vững với một giá trị cực trị** — nhất là khi mẫu ít.

Với `n = 10` và **nội suy tuyến tính** mặc định:

- `P50 = 11` phút.
- `P90 = 20,8` phút: vị trí nội suy giữa 14 và 82.
- `P95 = 51,4` phút: nội suy sâu hơn về phía 82.

Nếu thay riêng B10 bằng 15, giữ nguyên chín giá trị khác:

- `P50 = 11` phút (không đổi).
- `P90 = 14,1` phút.
- `P95 = 14,55` phút.

| Thước đo | Có ca 82 phút | Kịch bản ca đó là 15 phút |
|---|---:|---:|
| P50 | 11 | 11 |
| P90 | 20,8 | 14,1 |
| P95 | 51,4 | 14,55 |

**Diễn giải đúng:** P95 = 51,4 từ một mẫu 10 ca **không có nghĩa** một yêu cầu đã mất đúng 51,4 phút; đó là **ước lượng phân vị theo phương pháp nội suy**. Với mẫu cực nhỏ, độ bất định của phân vị cao rất lớn và kết quả phụ thuộc phương pháp định nghĩa phân vị.

Nếu KPI mục tiêu là **trải nghiệm tệ nhất của một phần nhỏ khách hàng**, đuôi phân phối có thể chính là điều cần giữ. Đừng thay P95 bằng median chỉ vì median đẹp và ổn định hơn. Nên báo thêm **số ca trên ngưỡng SLA**, số quan sát, kỳ theo dõi, phân khúc và độ bất định khi có đủ dữ liệu.

## 9. Python/pandas và NumPy: ví dụ chạy độc lập

Đoạn mã dưới đây dựng dữ liệu từ mục 2, giữ nguyên B10 và tính các thước đo theo **quy ước đã nói rõ**. Không cần file ngoài hoặc mạng.

```python
import numpy as np
import pandas as pd

df = pd.DataFrame({
    "booking_id": [f"B{i:02d}" for i in range(1, 11)],
    "duration_minutes": [8, 9, 10, 10, 11, 11, 12, 13, 14, 82],
})

# Kiểm tra grain, độ đầy đủ và đơn vị trước khi phân tích.
assert len(df) == 10
assert df["booking_id"].is_unique
assert df["booking_id"].notna().all()
assert df["duration_minutes"].notna().all()
assert (df["duration_minutes"] >= 0).all()

x = df["duration_minutes"].to_numpy(dtype=float)
sorted_x = np.sort(x)

mean_x = np.mean(x)
median_x = np.median(x)

# Với n=10, cắt một số ở mỗi đầu = 10% mỗi phía.
trimmed_10 = np.mean(sorted_x[1:-1])

# Winsor hóa theo thứ hạng: thay min bằng số nhỏ thứ 2,
# thay max bằng số lớn thứ 2; không sửa cột gốc.
winsor_x = np.clip(x, sorted_x[1], sorted_x[-2])
winsor_mean_10 = np.mean(winsor_x)

# Quy ước phân vị "linear" như pandas mặc định.
q1 = df["duration_minutes"].quantile(0.25, interpolation="linear")
q3 = df["duration_minutes"].quantile(0.75, interpolation="linear")
iqr = q3 - q1
lower_fence = q1 - 1.5 * iqr
upper_fence = q3 + 1.5 * iqr

mad_raw = np.median(np.abs(x - median_x))
mad_normal = 1.4826 * mad_raw

df["iqr_flag"] = (
    (df["duration_minutes"] < lower_fence)
    | (df["duration_minutes"] > upper_fence)
)

if mad_raw == 0:
    # Không chia cho 0: giữ cờ chưa xác định để đánh giá khác.
    df["modified_z"] = np.nan
else:
    df["modified_z"] = (
        0.6745 * (df["duration_minutes"] - median_x) / mad_raw
    )

p50 = df["duration_minutes"].quantile(0.50, interpolation="linear")
p90 = df["duration_minutes"].quantile(0.90, interpolation="linear")
p95 = df["duration_minutes"].quantile(0.95, interpolation="linear")

assert np.isclose(df["duration_minutes"].sum(), 180)
assert np.isclose(mean_x, 18.0)
assert np.isclose(median_x, 11.0)
assert np.isclose(trimmed_10, 11.25)
assert np.isclose(winsor_mean_10, 11.3)
assert np.isclose(q1, 10.0)
assert np.isclose(q3, 12.75)
assert np.isclose(iqr, 2.75)
assert np.isclose(lower_fence, 5.875)
assert np.isclose(upper_fence, 16.875)
assert np.isclose(mad_raw, 1.0)
assert np.isclose(p90, 20.8)
assert np.isclose(p95, 51.4)
assert df.loc[df["iqr_flag"], "booking_id"].tolist() == ["B10"]

print({
    "n": len(df),
    "mean": mean_x,
    "median": median_x,
    "trimmed_mean_10_each_side": trimmed_10,
    "winsorized_mean_10_each_side": winsor_mean_10,
    "q1": q1,
    "q3": q3,
    "iqr": iqr,
    "mad_raw": mad_raw,
    "mad_normal": mad_normal,
    "p90": p90,
    "p95": p95,
})
print(df[["booking_id", "duration_minutes", "iqr_flag", "modified_z"]])
```

### 9.1. Kiểm tra độ nhạy mà không thay dữ liệu gốc

```python
# MỘT KỊCH BẢN GIẢ ĐỊNH, không phải sửa giá trị của B10 ở nguồn.
scenario = df["duration_minutes"].copy()
scenario.loc[df["booking_id"].eq("B10")] = 15

a = df["duration_minutes"].to_numpy()
b = scenario.to_numpy()

assert a.sum() == 180
assert b.sum() == 113
assert np.isclose(a.mean(), 18.0)
assert np.isclose(b.mean(), 11.3)
assert np.isclose(np.median(a), 11.0)
assert np.isclose(np.median(b), 11.0)

# Nội suy tuyến tính giống nhau ở hai kịch bản.
assert np.isclose(np.quantile(a, 0.90), 20.8)
assert np.isclose(np.quantile(b, 0.90), 14.1)
assert np.isclose(np.quantile(a, 0.95), 51.4)
assert np.isclose(np.quantile(b, 0.95), 14.55)

print("Trung bình thực:", a.mean())
print("Trung bình kịch bản:", b.mean())
```

**Điểm cần nhớ:** Đây là phép kiểm tra “nếu chỉ một quan sát thay đổi thì kết luận về trung tâm biến động bao nhiêu”. Không dùng giá trị kịch bản làm dữ liệu chính thức trừ khi quá trình kiểm tra nguồn thực sự xác nhận phải chỉnh sửa B10.

### 9.2. Dùng scipy khi cần trimmed mean theo tỷ lệ

Nếu môi trường có cài `scipy`:

```python
from scipy.stats import trim_mean, median_abs_deviation

trimmed_scipy = trim_mean(x, proportiontocut=0.10)
mad_scipy_raw = median_abs_deviation(x, scale=1.0)
mad_scipy_normal = median_abs_deviation(x, scale="normal")

assert np.isclose(trimmed_scipy, 11.25)
assert np.isclose(mad_scipy_raw, 1.0)
assert np.isclose(mad_scipy_normal, mad_raw / 0.6744897501960817)
```

Ghi rõ phiên bản thư viện nếu số liệu được dùng trong pipeline có yêu cầu tái lập. Phải phân biệt `MAD thô` với `MAD chuẩn hóa` trong tài liệu kỹ thuật.

## 10. R: tính cùng bộ chỉ số

R có các hàm thống kê mô tả trong cài đặt tiêu chuẩn. Ví dụ dưới đây sử dụng **cùng mười thời lượng** trong ví dụ Python, không phải một bộ dữ liệu kinh doanh khác.

```r
x <- c(8, 9, 10, 10, 11, 11, 12, 13, 14, 82)

stopifnot(
  length(x) == 10L,
  sum(x) == 180,
  all(!is.na(x)),
  all(x >= 0)
)

mean_x <- mean(x)
median_x <- median(x)
trimmed_x <- mean(x, trim = 0.10)

# quantile(type = 7) tương thích quy tắc nội suy "linear".
q <- quantile(x, probs = c(0.25, 0.75), type = 7)
q1 <- unname(q[[1]])
q3 <- unname(q[[2]])
iqr <- q3 - q1

mad_raw <- mad(x, center = median_x, constant = 1)
mad_normal <- mad(x, center = median_x, constant = 1.4826)

xs <- sort(x)
winsor_x <- pmin(pmax(x, xs[2]), xs[9])
winsor_mean <- mean(winsor_x)

fence_lower <- q1 - 1.5 * iqr
fence_upper <- q3 + 1.5 * iqr
flagged <- which(x < fence_lower | x > fence_upper)

p90 <- unname(quantile(x, probs = 0.90, type = 7))
p95 <- unname(quantile(x, probs = 0.95, type = 7))

stopifnot(
  isTRUE(all.equal(mean_x, 18.0)),
  isTRUE(all.equal(median_x, 11.0)),
  isTRUE(all.equal(trimmed_x, 11.25)),
  isTRUE(all.equal(winsor_mean, 11.3)),
  isTRUE(all.equal(q1, 10.0)),
  isTRUE(all.equal(q3, 12.75)),
  isTRUE(all.equal(iqr, 2.75)),
  isTRUE(all.equal(mad_raw, 1.0)),
  isTRUE(all.equal(p90, 20.8)),
  isTRUE(all.equal(p95, 51.4)),
  identical(flagged, 10L)
)

print(list(
  mean = mean_x,
  median = median_x,
  trimmed = trimmed_x,
  winsorized = winsor_mean,
  q1 = q1, q3 = q3,
  iqr = iqr,
  mad_raw = mad_raw,
  mad_normal = mad_normal,
  p90 = p90,
  p95 = p95,
  flagged_row = flagged
))
```

**Đặc biệt chú ý:** `mad(x)` của R mặc định **không trả MAD thô**. Người học dễ báo “MAD khác nhau giữa R và Python” trong khi thực ra đang so hai **định nghĩa khác nhau** vì hệ số `constant`. Hãy ghi chính xác `constant = 1` hoặc `1.4826` theo mục tiêu.

### 10.1. Trực quan hóa mà vẫn giữ giá trị thực

```r
boxplot(
  x,
  main = "Thời gian xử lý của 10 yêu cầu minh họa",
  ylab = "Phút",
  horizontal = TRUE
)
stripchart(
  x,
  method = "jitter",
  add = TRUE,
  pch = 19,
  col = "steelblue"
)
```

`boxplot()` hiển thị xu hướng và điểm được gắn cờ, nhưng **quy tắc tứ phân vị/whisker** của boxplot trong R có thể khác kết quả `quantile(type=7)` đã tính, đặc biệt khi mẫu nhỏ. Không báo nhãn hàng rào từ biểu đồ là đúng tuyệt đối với mọi công cụ; hãy xác định phương pháp, kiểm tra điểm gốc và giải thích.

Có thể thêm biểu đồ histogram/ECDF để hiểu độ lệch và phần đuôi. Không nên chỉ trình bày một con số trung vị vì biểu đồ sẽ giúp nhận thấy ca 82 phút thực sự tồn tại.

## 11. Trung bình, trung vị và trimmed mean có thể xếp hạng nhóm khác nhau

Giả sử muốn so hai quy trình xử lý. Nhóm A sử dụng **chính bộ dữ liệu mười ca** ở mục 2; nhóm B là **mười ca giả định độc lập**, không phải dữ liệu bổ sung vào nhóm A:

```text
Nhóm A: 8, 9, 10, 10, 11, 11, 12, 13, 14, 82
Nhóm B: 10, 11, 12, 12, 13, 13, 14, 15, 16, 17
```

| Chỉ số | Nhóm A | Nhóm B | Kết luận mô tả dễ thấy |
|---|---:|---:|---|
| Số ca | 10 | 10 | Hai nhóm cùng số quan sát. |
| Trung bình | **18,0 phút** | **13,3 phút** | A có trung bình **cao hơn 4,7 phút**. |
| Trung vị | **11,0 phút** | **13,0 phút** | A có trung vị **thấp hơn 2,0 phút**. |
| Trimmed mean 10% mỗi phía | **11,25 phút** | **13,25 phút** | A có mức trung tâm cắt ngọn **thấp hơn 2,0 phút**. |
| Ca dài nhất | **82 phút** | **17 phút** | A có đuôi chậm nổi bật. |

**Không có mâu thuẫn toán học.** A có phần lớn ca nhanh hơn, nhưng có một ca cực chậm. Trung bình phản ánh tác động của ca đó lên tổng thời gian; trung vị và trimmed mean mô tả trung tâm ổn định hơn. Nếu mục tiêu sản phẩm là **giảm thời gian điển hình**, A có vẻ tốt hơn; nếu mục tiêu là **năng lực xử lý và rủi ro ca chậm**, B có vẻ ít rủi ro hơn trên bộ dữ liệu mẫu.

Không được từ bảng này suy ra A **gây ra** thời gian nhanh hơn: hai nhóm có thể khác loại đơn, thị trường, thời điểm, mức độ phức tạp hoặc năng lực nhân sự. Đây chỉ là **so sánh mô tả của hai bộ dữ liệu nhỏ**, chưa có kiểm định độ bất định hay thiết kế nhận diện nhân quả.

### 11.1. Vì sao không nên chỉ báo trung bình các trung vị của các nhóm?

Nếu tổng hợp theo thành phố hoặc loại đơn, các nhóm có thể có **cỡ mẫu khác nhau**. Trung bình của các trung vị nhóm thường **không bằng** trung vị trên toàn bộ quan sát; trung bình không trọng số của các trung bình nhóm cũng không bằng trung bình chung khi kích thước nhóm khác nhau.

Do đó:

- Chốt rõ KPI ở **grain nào**: đơn, khách, phiên, ngày hoặc thành phố.
- Kiểm tra **trọng số** và mẫu số khi cộng/gộp nhóm.
- Đừng lấy “trung vị của trung vị từng thành phố” rồi gọi là trung vị trên toàn nền tảng nếu không có định nghĩa khác biệt có chủ đích.
- Nếu một khách tạo 50 giao dịch, tính trung vị theo giao dịch sẽ cho khách đó trọng số nhiều hơn so với tính trung vị trên **mỗi khách**. Hai estimand khác nhau.

## 12. Ngoại lệ nhiều hơn một, dữ liệu lệch và điểm yếu của thống kê bền vững

Không có thống kê nào miễn nhiễm mọi vấn đề dữ liệu.

### 12.1. Nếu phần lớn dữ liệu bị ảnh hưởng

Trung vị chịu ít ảnh hưởng khi **một vài** giá trị bị kéo đi rất xa, nhưng nếu một phần lớn quần thể đã thay đổi, trung vị cũng thay đổi. Một phân phối gồm hai nhóm hoàn toàn khác nhau (ví dụ đơn tự động và đơn cần duyệt thủ công) không nên được “giải quyết” chỉ bằng cách lấy median chung. Cần **phân tầng có lý do nghiệp vụ** hoặc báo nhiều nhóm.

### 12.2. Khi MAD bằng 0

Dữ liệu nhiều giá trị lặp có thể có `MAD = 0` dù tồn tại ngoại lệ cao. Ví dụ `[10, 10, 10, 10, 100]` có median = 10 và MAD thô = 0. Công thức modified z-score chia cho MAD **không xác định**.

Lúc này có thể xem IQR (nhưng IQR cũng có thể bằng 0), độ phủ theo phân khúc, ngưỡng nghiệp vụ, mô hình đếm hoặc các cách tiếp cận phù hợp phân phối. Không tự thay MAD bằng một hằng số tùy ý rồi coi điểm `z*` là có ý nghĩa.

### 12.3. Nếu đuôi là mục tiêu cần đo

Trong trải nghiệm sản phẩm, độ trễ cực dài có thể làm mất khách. Median ổn định nhưng **che** một phần trải nghiệm tệ. Vì vậy một bộ KPI thường tốt hơn một chỉ số duy nhất:

| Quyết định | Nhóm chỉ số nên xem |
|---|---|
| Tối ưu trải nghiệm thường ngày | Median, IQR, phân phối theo loại đơn. |
| Dự toán nhân sự / tổng tải | Tổng thời gian, mean thật, số ca, cơ cấu loại đơn. |
| Bảo vệ chất lượng dịch vụ | P90/P95, tỷ lệ trên ngưỡng, ca cực trị, nguyên nhân sự cố. |
| Kiểm tra dữ liệu đo | Số thiếu, số trùng, kiểu dữ liệu, đơn vị, cờ IQR/MAD, đối chiếu log. |
| Đánh giá thay đổi quy trình | Hiệu ứng theo metric đã xác định, độ bất định, phân tầng và thiết kế phân tích. |

Chỉ số bền vững **không thay thế ngưỡng SLA**. SLA phải đến từ cam kết khách hàng và vận hành, không tự lấy hàng rào 1,5 × IQR hoặc ngưỡng modified z-score làm cam kết chất lượng.

## 13. Sai số lấy mẫu: thống kê bền vững vẫn cần độ bất định

Trung vị 11 phút của mười ca là **thống kê mẫu**. Nếu lặp việc thu thập các ca khác từ cùng quần thể, trung vị có thể thay đổi; với mẫu nhỏ và phân phối lệch, độ bất định có thể đáng kể.

**Bootstrap** là một cách khám phá phân phối lấy mẫu: lấy lại mẫu **có hoàn lại** từ các quan sát ban đầu, tính thống kê trên mỗi lần lấy rồi xem các phân vị kết quả. Ví dụ dùng NumPy:

```python
rng = np.random.default_rng(2026)
x = np.array([8, 9, 10, 10, 11, 11, 12, 13, 14, 82], dtype=float)

n_boot = 2_000
boot_medians = np.empty(n_boot)
boot_means = np.empty(n_boot)

for i in range(n_boot):
    resample = rng.choice(x, size=len(x), replace=True)
    boot_medians[i] = np.median(resample)
    boot_means[i] = np.mean(resample)

median_ci_exploratory = np.quantile(boot_medians, [0.025, 0.975])
mean_ci_exploratory = np.quantile(boot_means, [0.025, 0.975])

print("Khoảng bootstrap percentile cho median:", median_ci_exploratory)
print("Khoảng bootstrap percentile cho mean:", mean_ci_exploratory)
```

**Giới hạn quan trọng:**

- Ví dụ này là **minh họa phép bootstrap**, không đưa ra bảo đảm khoảng tin cậy 95% có độ phủ tốt với `n=10`. Median trên mẫu nhỏ có thể khiến phân phối bootstrap rất rời rạc; phương pháp percentile đơn giản có thể thiếu chính xác.
- Bootstrap lấy lại từ **mẫu đã quan sát**; nếu các ca vốn bị chọn lọc, ghi nhận sai hoặc không độc lập, bootstrap không tự sửa vấn đề đó.
- Khi dữ liệu là **nhiều ca của cùng khách/nhân viên** hoặc các ngày có tự tương quan, cần chọn đơn vị resample theo **cụm/khối thời gian**, không mặc định 10 ca độc lập.
- Nếu mục tiêu là **độ tin cậy của P95**, cần cỡ mẫu lớn hơn và phương pháp phù hợp với phần đuôi; bootstrap trên 10 ca không đủ để tạo một SLA đáng tin.
- Quyết định lựa chọn metric, ngưỡng và phương pháp đo độ bất định nên được xác định **trước khi xem kết quả của nhóm so sánh chính** khi dùng trong thử nghiệm.

Một test thống kê có `p < 0,05` không tự biến hiệu ứng thành quan trọng về kinh doanh; ngược lại, không đạt ngưỡng `p` không chứng minh hai phương án tương đương. Chọn **estimand** và cách tính độ bất định phù hợp trước khi kết luận.

## 14. Quy trình đánh giá một giá trị ngoại lệ trước khi báo cáo

```mermaid
flowchart TD
    A["Xác định KPI, grain, đơn vị và kỳ đo"] --> B["Kiểm tra dữ liệu nguồn, null, trùng và thời gian"]
    B --> C["Khám phá phân phối: histogram, boxplot, quantile"]
    C --> D{"Có giá trị cực trị?"}
    D -->|Không| E["Chọn metric theo mục tiêu kinh doanh"]
    D -->|Có| F["Gắn cờ IQR/MAD và tra dữ liệu nguồn"]
    F --> G{"Lỗi đo đã được chứng minh?"}
    G -->|Có| H["Sửa hoặc cách ly theo quy trình có kiểm toán"]
    G -->|Không / chưa rõ| I["Giữ giá trị gốc, phân tích độ nhạy và đuôi"]
    H --> E
    I --> E
    E --> J["Báo mean, median, tail, n và độ bất định"]
    J --> K["Đưa khuyến nghị có giới hạn và hành động tiếp theo"]
```

### Checklist thực hành

1. **Định nghĩa:** chỉ số đo **thời gian xử lý**, **thời gian đợi**, tiền, số phiên hay sự kiện? Đơn vị, mốc bắt đầu–kết thúc và trạng thái hợp lệ là gì?
2. **Grain:** mỗi dòng là một đơn hay một log sự kiện? Kiểm tra ID duy nhất trước khi tổng hợp.
3. **Phạm vi:** chỉ ca hoàn tất hay cả ca chưa hoàn tất? Nếu chỉ hoàn tất, phần ca mở có thể khiến thời gian bị thiên lệch; cần theo dõi riêng độ trễ/censoring.
4. **Độ đầy đủ:** có `NaN`, số âm, thời gian 0 bất thường, dữ liệu đến muộn, sự cố logging hoặc thay đổi định dạng không?
5. **Ngoại lệ:** gắn cờ theo thống kê và theo ngưỡng nghiệp vụ; phân loại **lỗi nguồn / ca hợp lệ / nhóm khác**.
6. **Chọn thống kê:** mean, median, trimmed/Winsorized mean, IQR/MAD, P90/P95 — mỗi thống kê trả lời câu hỏi gì?
7. **Kiểm tra nhạy cảm:** nếu một ca lớn được xác minh là ngoại lệ thật, kết luận thay đổi bao nhiêu khi báo metric bền vững? **Không xóa ca khỏi tổng chính** chỉ vì nó khó chịu.
8. **Phân khúc:** loại đơn, kênh, thành phố, thời điểm, nhóm khách, mức độ phức tạp có thay đổi phân phối không?
9. **Bất định:** cỡ mẫu, cấu trúc phụ thuộc, độ tin cậy của phân vị cao; có đủ bằng chứng để kết luận không?
10. **Báo cáo:** lưu bảng gốc, quy tắc xử lý, số ca được gắn cờ, người duyệt và giới hạn sử dụng. Không công bố chỉ số “sạch” như thể không có ca bị loại.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phù hợp hơn |
|---|---|---|
| Tự xóa B10 = 82 vì vượt 1,5 × IQR | Nếu 82 là sự cố thật, KPI chất lượng bị làm đẹp và bỏ sót rủi ro. | Gắn cờ, xác minh nguồn, báo đuôi và phân tích độ nhạy. |
| Gọi median là “trung bình” mà không nói loại | Người đọc tưởng đó là mean và dùng để dự toán tổng nguồn lực. | Ghi rõ **trung vị** hay **trung bình cộng**, kèm đơn vị. |
| Báo chỉ median khi quản lý cần năng lực vận hành | Chi phí của ca dài biến mất trong dự toán. | Dùng tổng và mean thực, bổ sung median và phân vị. |
| Báo chỉ mean khi cần trải nghiệm điển hình | Một ca dài kéo số mô tả lên 18 dù phần lớn ca 8–14. | Báo median và phân phối, giữ mean cho tổng tải. |
| Dùng ngưỡng IQR như luật đánh dấu lỗi | Phân phối lệch có nhiều điểm hợp lệ vượt hàng rào. | Coi IQR là cảnh báo thăm dò, không phải xác nhận sai. |
| Dùng `z = (x - mean)/sd` rồi nói đủ bền vững | Mean và SD đều bị cực trị ảnh hưởng, có thể che hiện tượng. | Xem median, MAD/IQR và dữ liệu gốc; kiểm tra MAD = 0. |
| Gọi `R::mad()` là MAD thô | Khác Python/R do hệ số 1,4826, dẫn tới đối soát lệch. | Nêu rõ quy ước chuẩn hóa MAD. |
| Cho rằng P95 ổn định vì là phân vị | Với 10 ca, P95 nội suy mạnh về phía ca 82 và rất không ổn định. | Báo `n`, cách nội suy, số ca vượt ngưỡng; tăng cỡ mẫu. |
| Trung bình tỷ lệ/trung vị từng nhóm để làm chỉ số chung | Sai trọng số và sai grain, nhất là nhóm có số ca khác nhau. | Tính ở đúng đơn vị, dùng tử số–mẫu số hoặc quy tắc tổng hợp đã duyệt. |
| Cắt ngọn 10% sau khi thấy kết quả A/B | Thay estimand có lợi cho một bên, dễ thiên lệch do chọn metric sau nhìn dữ liệu. | Chốt metric và tỷ lệ cắt trong kế hoạch phân tích. |
| Sửa dữ liệu thô thành số Winsor | Mất khả năng điều tra giá trị thật, che lỗi nguồn và đuôi. | Tạo cột dẫn xuất riêng và log phương pháp. |
| Dùng bootstrap độc lập trên nhiều log cùng một booking | Ước lượng độ bất định quá lạc quan vì giả định sai độc lập. | Resample theo booking/người/cụm đúng thiết kế. |

## 16. Bài tập tự kiểm tra

Hãy sử dụng dãy **10 thời lượng** ở mục 2, trừ khi đề nói rõ dùng nhóm B hoặc kịch bản thay thế. Thử tự tính trước khi mở gợi ý.

**Bài 1 — Mean và median.** Tính tổng, trung bình và trung vị của dãy `8, 9, 10, 10, 11, 11, 12, 13, 14, 82`. Nếu mục tiêu là trải nghiệm điển hình, bạn chọn chỉ số nào và cần bổ sung điều gì?

**Bài 2 — Ảnh hưởng của một ca cực trị.** Nếu B10 là 15 phút thay vì 82, trung bình và trung vị trở thành bao nhiêu? Vì sao hai chỉ số phản ứng khác nhau?

**Bài 3 — Trimmed và Winsorized mean.** Với 10% mỗi phía, hãy cho biết hai giá trị bị cắt khi tính trimmed mean, hai phép thay khi Winsor hóa và kết quả cuối cùng của hai thống kê.

**Bài 4 — IQR và hàng rào.** Dùng phân vị nội suy tuyến tính (quy ước type 7), tính Q1, Q3, IQR, hàng rào trên và nêu ca nào bị gắn cờ. Cờ ngoại lệ có đủ để xóa ca đó không?

**Bài 5 — MAD.** Tính MAD thô, MAD chuẩn hóa gần đúng và modified z-score của B10. Nếu MAD thô bằng 0, nên xử lý phép chia ra sao?

**Bài 6 — Đuôi phân phối.** Theo nội suy tuyến tính, P90 và P95 của 10 ca bằng bao nhiêu? Tại sao P95 của mẫu nhỏ có thể không đáng tin khi dùng làm SLA?

**Bài 7 — Hai quy trình.** Nhóm A chính là dãy ở mục 2; nhóm B có dãy `10, 11, 12, 12, 13, 13, 14, 15, 16, 17`. So sánh trung bình, trung vị và trimmed mean 10%. Bạn sẽ diễn giải gì nếu mục tiêu là trải nghiệm điển hình và nếu mục tiêu là tổng tải xử lý?

**Bài 8 — Dữ liệu chưa hoàn tất.** Một số yêu cầu còn đang xử lý, bị loại khỏi bảng chỉ có ca hoàn tất. Vì sao một median bền vững tính trên phần còn lại vẫn có thể không đại diện cho trải nghiệm của **toàn bộ yêu cầu**?

**Bài 9 — Lập kế hoạch phân tích.** Nếu cần đánh giá một thay đổi quy trình tại hai thành phố, hãy đề xuất: một metric trung tâm, một metric phần đuôi, một kiểm tra chất lượng nguồn và một yếu tố cần phân tầng trước khi đưa ra quyết định.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Tổng **180 phút**, mean **18 phút**, median **11 phút**. Nếu hỏi trải nghiệm điển hình, dùng median kèm `n`, phân phối, ca dài và tỷ lệ vượt ngưỡng.
- **Bài 2:** Tổng mới = `113`, mean **11,3 phút**; median vẫn **11 phút**. Mean phụ thuộc tổng nên chịu tác động của ca 82; median phụ thuộc vị trí giữa dãy.
- **Bài 3:** Trimmed mean bỏ `8` và `82`: `90/8 = 11,25 phút`. Winsor hóa thay `8→9` và `82→14`, tổng mới `113`, mean **11,3 phút**.
- **Bài 4:** `Q1=10`, `Q3=12,75`, `IQR=2,75`; hàng rào trên `12,75+1,5×2,75=16,875`. Chỉ **B10 = 82** bị gắn cờ; **không đủ cơ sở xóa** khi chưa xác minh.
- **Bài 5:** MAD thô = **1 phút**; MAD chuẩn hóa ≈ **1,4826 phút**; modified z-score của B10 ≈ **47,89**. Nếu MAD = 0, không chia; dùng quy tắc/kiểm tra khác và đối soát nguồn.
- **Bài 6:** `P90=20,8 phút`, `P95=51,4 phút` theo nội suy tuyến tính. Mười quan sát quá ít cho ước lượng ổn định của đuôi; cần thêm dữ liệu và công bố cách tính.
- **Bài 7:** A mean **18,0**, median **11,0**, trimmed **11,25**; B mean **13,3**, median **13,0**, trimmed **13,25**. A có mức điển hình nhanh hơn trong mẫu, nhưng tổng tải cao hơn vì có ca 82; **chưa chứng minh nhân quả**.
- **Bài 8:** Loại ca chưa hoàn tất có thể tạo **thiên lệch chọn mẫu/kiểm duyệt thời gian**, đặc biệt nếu ca kéo dài có xác suất chưa hoàn tất cao hơn. Median của ca đã hoàn tất không tự đại diện cho mọi yêu cầu; cần cách đo và phương pháp xử lý dữ liệu chưa kết thúc.
- **Bài 9:** Ví dụ dùng median theo ca đã hoàn tất để xem điển hình, P95 hoặc tỷ lệ vượt ngưỡng để xem đuôi; kiểm tra ID/đơn vị thời gian và đối chiếu ca 82 với log; phân tầng theo loại quy trình hoặc mức độ phức tạp, giữ định nghĩa cùng kỳ và quan sát độc lập.

</details>

## Ghi nhớ

- **Ngoại lệ thống kê không đồng nghĩa lỗi dữ liệu.** Xác minh nguồn và mục tiêu kinh doanh trước khi loại, thay ngưỡng hay chỉnh sửa.
- **Mean** nhạy với cực trị nhưng quan trọng cho tổng tải; **median** bền vững hơn cho trải nghiệm trung tâm; **trimmed/Winsorized mean** là thước đo trung tâm thay thế theo quy tắc phải công bố.
- **IQR và MAD** phản ánh độ phân tán bền vững hơn, còn cờ `1,5×IQR` hoặc modified z-score chỉ hỗ trợ **rà soát**, không tự xác định lỗi.
- **P90/P95** phản ánh đuôi nhưng vẫn nhạy với mẫu ít và phương pháp phân vị; nếu phần đuôi là mục tiêu, **không che nó** bằng median đẹp hơn.
- Một khuyến nghị phân tích có căn cứ cần **grain, phạm vi, số mẫu, độ đầy đủ, thống kê đã chọn, độ nhạy và độ bất định** — không chỉ một con số “được làm sạch”.

