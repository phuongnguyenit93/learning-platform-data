# Trình bày thống kê mô tả cùng cỡ mẫu và phạm vi dữ liệu

## 1. Một con số mô tả chỉ có nghĩa khi biết nó mô tả ai

Trong **Data Analytics**, thống kê mô tả giúp tóm tắt dữ liệu trước khi khám phá sâu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hoặc dự báo. Những đại lượng quen thuộc như trung bình, trung vị, độ lệch chuẩn, phân vị, tỷ lệ và tổng có thể tính dễ dàng bằng Python hoặc R. Khó khăn thường nằm ở **cách trình bày và diễn giải**, không phải ở phép tính.

Hãy so sánh hai câu:

> “Giá trị trung bình của đơn đặt thuê là 240 nghìn đồng.”

> “Trong 12 booking confirmed hợp lệ của hai tuần 02–15/11/2026, có 10 booking ghi nhận được số tiền thực trả; trung bình của **10 giá trị quan sát được** là **240 nghìn VND/booking**, còn 2/12 booking (16,67%) thiếu trường tiền. Số liệu chưa cho phép kết luận giá trị trung bình của đủ 12 booking.”

Câu thứ hai dài hơn nhưng hữu ích và trung thực hơn vì nói rõ **đối tượng, kỳ, đơn vị, số quan sát, dữ liệu thiếu và giới hạn kết luận**. Nếu người quản lý chỉ nhìn 240 nghìn mà không biết có hai giá trị thiếu hoặc một đơn rất lớn, họ có thể dùng sai con số trong mô hình doanh thu hay kế hoạch tăng trưởng.

Mục tiêu bài học là **trình bày thống kê mô tả cùng cỡ mẫu và phạm vi dữ liệu**, biết kiểm tra tính đầy đủ của từng trường, lựa chọn đúng mẫu số, so sánh phân khúc có trọng số và diễn giải trung bình, trung vị, phân vị hoặc độ phân tán tương xứng với bằng chứng.

Sau bài học, bạn có thể:

1. Viết một **hợp đồng báo cáo mô tả** gồm đối tượng, grain, phạm vi, thời điểm chốt, metric và đơn vị.
2. Phân biệt **số dòng đủ điều kiện (N), số giá trị không thiếu (n), số thiếu, số đối tượng duy nhất** và cỡ mẫu theo phân khúc.
3. Trình bày mean, median, min/max, phân vị và standard deviation cùng **n hợp lệ**.
4. Nhận diện trường hợp số 0 hợp lệ khác dữ liệu thiếu, và tổng quan sát được khác tổng cuối cùng.
5. Tạo bảng và biểu đồ từ cùng nguồn dữ liệu bằng pandas, kèm kiểm tra tự động.
6. Viết nhận định EDA không nhầm thống kê mô tả với ước lượng quần thể hay tác động nhân quả.

## 2. Năm câu hỏi bắt buộc trước khi công bố một bảng thống kê

| Câu hỏi | Phải ghi lại | Nếu thiếu có thể dẫn đến |
| --- | --- | --- |
| **Ai hoặc cái gì được đếm?** | Một dòng là booking, checkout, khách, phiên hay event? Khóa duy nhất là gì? | Đếm nhiều event của một đơn thành nhiều đơn |
| **Phạm vi nào?** | Kênh, thị trường, loại giao dịch, điều kiện đủ, trạng thái đơn, bộ lọc test/bot | So sánh hai nhóm không cùng điều kiện |
| **Kỳ và thời điểm chốt nào?** | Ngày sự kiện, timezone, khoảng kỳ, as_of, dữ liệu đã hoàn tất tới đâu | Coi kỳ chưa nhận đủ là kỳ doanh số thấp |
| **Thống kê của trường nào?** | Tên biến, ý nghĩa, tiền tệ, đơn vị, quy tắc làm tròn | Nhầm giá trị đơn trước/ sau giảm giá; VND với nghìn VND |
| **Có bao nhiêu quan sát thật?** | N đủ điều kiện, n có giá trị, n thiếu, tỷ lệ thiếu, số khóa phân biệt | Công bố trung bình như thể không có dữ liệu thiếu |

**Quy tắc nền:** N và n không luôn bằng nhau. N có thể là số booking thuộc phạm vi báo cáo, còn n là số booking có giá trị thực trả quan sát được. Việc pandas hay R bỏ qua NA khi tính mean không khiến NA tự biến thành thông tin đã biết.

### Phân biệt các loại “mẫu”

- **Quần thể mục tiêu:** toàn bộ đối tượng mà câu hỏi kinh doanh muốn hiểu, ví dụ mọi booking khách thật tại thị trường A trong tháng 11.
- **Tập dữ liệu nguồn:** các dòng đã được hệ thống ghi nhận và đưa tới kho dữ liệu.
- **Tập đủ điều kiện (eligible):** các đối tượng đáp ứng hợp đồng KPI sau lọc, ví dụ confirmed, không phải giao dịch test và đã đủ thời gian quan sát.
- **Tập có giá trị cho một biến:** các đối tượng eligible nhưng trường đang tính thống kê **không bị thiếu**.
- **Mẫu theo nhóm:** một phần của các tập trên sau khi chia App/Web, vùng, ngày hoặc phân khúc khác.

Một con số tóm tắt từ **toàn bộ bản ghi hệ thống trong kỳ** vẫn có thể không đại diện cho tất cả khách hàng thực tế nếu nguồn thiếu, khách vãng lai không được theo dõi, có bot hoặc định danh bị gộp sai. Cỡ mẫu lớn **không tự khắc phục sai lệch chọn mẫu**.

## 3. Bộ dữ liệu xuyên suốt: 12 booking hợp lệ trong hai tuần

Tình huống **hoàn toàn giả định**: một nền tảng đặt thuê theo dõi **giá trị thực trả sau khuyến mãi của booking confirmed**, đơn vị **nghìn VND/booking**. Một booking hợp lệ có thể có giá trị thực trả **0** do ưu đãi 100% đã được xác minh. Không coi giá trị này là dữ liệu thiếu.

Các quy ước:

- Một dòng ứng với **một booking_id duy nhất**; không có đơn test, đơn hủy hoặc dòng payment attempt lặp trong tập này.
- Hai tuần bắt đầu vào **02/11/2026** và **09/11/2026**, tính theo **Asia/Ho_Chi_Minh (UTC+07:00)**.
- Mốc báo cáo là **23/11/2026 09:00 UTC+07:00**. Giả định nguồn booking của cả hai tuần đã nạp và đối soát **COMPLETE**; mọi booking thuộc phạm vi đã xuất hiện.
- Tuy nhiên, trường **paid_kvnd** thiếu ở hai booking; nguồn đầy đủ về **số booking** không có nghĩa cột tiền đầy đủ.
- Giá trị **1.000 nghìn VND** là booking có giá trị cao cần kiểm tra khi diễn giải, chưa có bằng chứng đây là lỗi.

| Booking | Tuần bắt đầu | Kênh | Khách | Thực trả (nghìn VND) |
| --- | --- | --- | --- | ---: |
| O01 | 02/11 | App | U01 | 100 |
| O02 | 02/11 | App | U02 | 200 |
| O03 | 02/11 | App | U03 | *NULL* |
| O04 | 02/11 | Web | U04 | **0** |
| O05 | 02/11 | Web | U05 | 100 |
| O06 | 02/11 | Web | U06 | 300 |
| O07 | 09/11 | App | U07 | 150 |
| O08 | 09/11 | App | U08 | 200 |
| O09 | 09/11 | App | U09 | 250 |
| O10 | 09/11 | Web | U01 | 100 |
| O11 | 09/11 | Web | U04 | *NULL* |
| O12 | 09/11 | Web | U05 | **1.000** |

U01 từng xuất hiện ở App rồi có booking ở Web; U04 và U05 xuất hiện ở cả hai tuần. Vì vậy **12 booking không phải 12 khách hàng duy nhất**. Tổng số khách nhận diện được trong toàn bộ tập là **9**, không phải tổng số khách duy nhất theo từng tuần hay từng kênh.

Tập dữ liệu này có thể trả lời câu hỏi về **booking confirmed và giá trị thực trả được quan sát**. Nhưng nó **không** cho biết tỷ lệ chuyển đổi của mọi checkout, vì không chứa các checkout chưa confirmed; cũng không đủ để gọi số tiền này là doanh thu thuần kế toán khi chưa đối soát hoàn tiền, phí và điều chỉnh.

## 4. Cỡ mẫu đúng: N, n, số thiếu và số đối tượng duy nhất

Với một nhóm \(g\) và biến \(x\):

\[
N_g = \#\{\text{đối tượng eligible trong nhóm }g\};
\]

\[
n_g = \#\{\text{đối tượng trong nhóm }g\text{ có }x\text{ không thiếu}\};
\]

\[
m_g = N_g-n_g,\qquad
\text{coverage}_g=\frac{n_g}{N_g}\times100\%\quad(N_g>0).
\]

Trong bộ dữ liệu:

| Phạm vi | N booking đủ điều kiện | n booking có tiền | m thiếu tiền | Coverage trường tiền |
| --- | ---: | ---: | ---: | ---: |
| Tuần 02/11 | 6 | 5 | 1 | **83,33%** |
| Tuần 09/11 | 6 | 5 | 1 | **83,33%** |
| **Toàn bộ hai tuần** | **12** | **10** | **2** | **83,33%** |

**Không được viết “n = 12” ngay cạnh trung bình của tiền** nếu trung bình thực chất chỉ lấy 10 số đã có. Có thể ghi “N booking = 12; n có tiền = 10; thiếu = 2 (16,67%)”.

### Kích thước mẫu theo thực thể khác số dòng

| Thước đo | Kết quả | Ý nghĩa |
| --- | ---: | --- |
| **size / số dòng** | 12 | Số booking, vì bảng một dòng/booking |
| **count(paid_kvnd)** | 10 | Số booking có giá trị tiền không thiếu |
| **nunique(booking_id)** | 12 | Số booking duy nhất, dùng kiểm tra grain |
| **nunique(customer_id)** | **9** | Số khách hàng nhận diện được |
| **nunique(customer_id) theo từng tuần** | 6 và 6 | **Không cộng thành 12 khách** vì có người mua ở cả hai tuần |

Hàm **size**, **count** và **nunique** không thay thế nhau. Đối với tỷ lệ thiếu tiền, mẫu số là **12 booking đủ điều kiện**; nếu dùng count(paid_kvnd) làm mẫu số sẽ loại hai dòng thiếu khỏi cơ sở tính, dẫn tới kết quả sai.

Nếu biến phân khúc như region hoặc channel bị NULL, pandas **groupby** mặc định có thể bỏ nhóm có khóa NULL; cần quyết định rõ có giữ nhóm UNKNOWN bằng **dropna=False** hay lọc bỏ có giải thích. Không được âm thầm làm tỷ lệ missing hoặc tổng mẫu số thấp đi.

## 5. Trung bình: trình bày n và ý nghĩa của dữ liệu thiếu

Trung bình cộng của các giá trị được quan sát:

\[
\bar{x}_{\mathrm{observed}}
=\frac{\sum_{i:x_i\ \mathrm{quan\ sát\ được}}x_i}{n}.
\]

Danh sách **10 giá trị không thiếu** theo thứ tự tăng dần là:

\[
0,\ 100,\ 100,\ 100,\ 150,\ 200,\ 200,\ 250,\ 300,\ 1000.
\]

Tổng quan sát được là:

\[
\sum x_i=2.400\ \text{nghìn VND},\qquad
\bar{x}_{\mathrm{observed}}=\frac{2.400}{10}
=\mathbf{240\ \text{nghìn VND/booking có số tiền}}.
\]

**Không lấy 2.400/12 = 200 nghìn VND/booking** rồi gọi đó là trung bình thực trả của 12 booking: phép chia ấy tương đương gán tiền **0** cho hai booking thiếu mà không có bằng chứng.

Tương tự, mặc dù nguồn booking đã COMPLETE, không nên công bố **2.400 nghìn VND** là tổng tiền cuối cùng của 12 booking. Đây là **tổng tiền đã quan sát được của 10 booking có tiền**. Với giả định tất cả giá trị thật không âm, đó là cận dưới của tổng tiền đầy đủ; nếu metric có giá trị âm do điều chỉnh/hoàn tiền, ngay cả diễn giải “cận dưới” cũng cần xem lại.

### Thiếu dữ liệu có làm trung bình lệch không?

Có thể. Hai booking thiếu tiền có thể là giao dịch lỗi ghi nhận, khách thuộc nhóm ưu đãi đặc biệt hoặc trường hợp giá cao bất thường. Khi ấy các giá trị được quan sát **không đại diện ngẫu nhiên** cho toàn bộ 12 booking. Tỷ lệ thiếu như nhau giữa hai tuần cũng không đủ để đảm bảo không thiên lệch, bởi **nhóm phát sinh thiếu có thể khác nhau**.

Không tự điền mean/median cho giá trị thiếu để “đủ n” rồi báo như số thực. Nếu cần ước lượng toàn bộ booking, hãy ghi rõ phương pháp, giả định missingness, phép kiểm tra độ nhạy và sự không chắc chắn. **Thống kê quan sát được** và **ước lượng sau imputation** phải được đặt tên riêng.

## 6. Trung vị, phân vị và khoảng phân tán: không thể chỉ báo một con số

Trung vị của 10 giá trị trên là trung bình của giá trị thứ 5 và thứ 6:

\[
\mathrm{median}=\frac{150+200}{2}
=\mathbf{175\ \text{nghìn VND}}.
\]

Trung bình **240** lớn hơn trung vị **175** vì phân phối có đuôi phải, đặc biệt là booking **1.000**. Hai con số trả lời hai câu khác nhau:

- **Mean = 240:** số tiền trung bình trên booking có tiền, nhạy với giá trị rất lớn/nhỏ.
- **Median = 175:** mốc chia đôi tập 10 giá trị quan sát, ít chịu ảnh hưởng của trị cực đoan hơn mean trong nhiều tình huống.

Một bảng mô tả nên có thêm:

| Đại lượng | Giá trị cho 10 booking có tiền | Diễn giải |
| --- | ---: | --- |
| Min | **0** | Booking miễn phí theo ưu đãi hợp lệ |
| Q1 / P25 | **100** | Phân vị 25%, theo cách nội suy tuyến tính của pandas |
| Median / P50 | **175** | Nửa giá trị quan sát không vượt quá trung vị |
| Q3 / P75 | **237,5** | Phân vị 75%, theo cùng quy tắc nội suy |
| Max | **1.000** | Giá trị lớn cần kiểm tra bối cảnh |
| IQR = Q3 − Q1 | **137,5** | Độ rộng giữa hai phân vị |
| Mean | **240** | Nhạy với đuôi giá trị lớn |
| n hợp lệ | **10** | Không được nhầm với N = 12 |

**Quy tắc tính phân vị có thể khác giữa phần mềm hoặc phương pháp.** Với dữ liệu trên, Q1 = 100 và Q3 = 237,5 theo **pandas.quantile mặc định (linear interpolation)**. Khi so kết quả SQL, R, Excel hoặc hệ thống BI, hãy ghi rõ cách định nghĩa/nội suy trước khi coi chênh lệch là lỗi.

### Khoảng ngoại lệ không đồng nghĩa quy tắc xóa lỗi

Quy tắc tham khảo theo IQR có ngưỡng trên:

\[
Q3+1{,}5\times IQR
=237{,}5+1{,}5\times137{,}5
=443{,}75\ \text{nghìn VND}.
\]

Booking 1.000 vượt ngưỡng này và có thể được đánh dấu **cần kiểm tra**. Nhưng nếu đã đối soát đó là đơn giá trị cao có thật, việc xóa đơn chỉ để histogram đẹp sẽ làm sai cả mean lẫn tổng tiền.

Thống kê mô tả nên cho phép một bước **phân tích độ nhạy**: nếu tạm không tính booking 1.000 để xem mức ảnh hưởng, tập còn 9 giá trị quan sát, tổng **1.400**, mean khoảng **155,56** và median **150**. Đây **không phải bộ dữ liệu chính thức**, mà là cách lượng hóa việc một giá trị ảnh hưởng mạnh đến kết quả.

## 7. Độ lệch chuẩn và độ biến thiên phải đi kèm n

Với \(n\) giá trị quan sát, độ lệch chuẩn mẫu thường dùng mẫu số \(n-1\):

\[
s=\sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar{x})^2}{n-1}},
\qquad n\ge 2.
\]

Đối với mười giá trị đã biết trong ví dụ:

- \(n=10\), mean = 240 nghìn VND.
- Tổng bình phương độ lệch so với mean là **709.000 (nghìn VND)\(^2\)**.
- Phương sai mẫu \(s^2=709.000/9\approx78.777{,}78\).
- Độ lệch chuẩn mẫu \(s\approx\mathbf{280{,}67}\) **nghìn VND**.

**Standard deviation mô tả độ phân tán, không phải độ chắc chắn của ước lượng mean**. Nếu cần suy luận thống kê trên mẫu được lấy theo một thiết kế phù hợp, **standard error của mean** là một đại lượng khác và còn phụ thuộc cách lấy mẫu, sự phụ thuộc giữa các đối tượng và giả định mô hình.

Trong pandas, **Series.std() mặc định ddof=1** (độ lệch chuẩn mẫu). NumPy **np.std() mặc định ddof=0** (dùng n). Trong R, **sd()** dùng n−1. Khi số liệu không khớp giữa công cụ, cần kiểm tra ddof và cách bỏ NA.

**Nhóm chỉ có một giá trị hợp lệ:** mean và median vẫn xác định trên giá trị ấy, nhưng độ lệch chuẩn **mẫu** không xác định vì n−1 bằng 0. Nên hiển thị **NA**, không ép về 0 rồi kết luận nhóm “không biến động”.

Tương tự, hệ số biến thiên \(CV=s/\bar{x}\) có thể khó diễn giải hoặc không phù hợp khi mean bằng 0, gần 0 hoặc metric có thể âm. Không cần tính mọi thống kê cho mọi loại biến.

## 8. Trình bày thống kê theo tuần và kênh: n khác nhau dù N bằng nhau

Từ bảng 12 booking, ta tính theo **tuần × kênh**:

| Tuần | Kênh | N booking | n có tiền | Thiếu | Tổng quan sát (nghìn VND) | Mean trên n | Median trên n |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 02/11 | App | 3 | **2** | 1 | 300 | **150** | 150 |
| 02/11 | Web | 3 | **3** | 0 | 400 | **133,33** | 100 |
| 09/11 | App | 3 | **3** | 0 | 600 | **200** | 200 |
| 09/11 | Web | 3 | **2** | 1 | 1.100 | **550** | 550 |

Các nhóm đều có **3 booking**, nhưng số giá trị tiền có mặt là 2 hoặc 3. Nếu chỉ báo N = 3 bên cạnh mean, người đọc sẽ không biết 550 của Web tuần 09/11 được tính từ **hai** giá trị **100 và 1.000**, không phải ba booking.

**So sánh thiếu tiền:**

- Tuần 02/11: App thiếu **1/3 = 33,33%**, Web thiếu **0/3**.
- Tuần 09/11: App thiếu **0/3**, Web thiếu **1/3 = 33,33%**.
- Cả hai tuần đều thiếu **1/6**, nhưng **cấu trúc thiếu theo kênh thay đổi**.

Nếu vùng/kênh có số tiền thiếu chính là các nhóm chi tiêu đặc biệt, việc so sánh mean của các giá trị quan sát có thể bị thiên lệch. Vì vậy bảng mô tả không chỉ gồm giá trị mean/median mà cần **cỡ mẫu theo từng biến và nhóm**.

### Từ bảng phân khúc trở lại bảng theo tuần

| Tuần | N booking | n có tiền | Tổng quan sát | Mean trên n | Median trên n |
| --- | ---: | ---: | ---: | ---: | ---: |
| 02/11 | 6 | 5 | **700** | **140** | **100** |
| 09/11 | 6 | 5 | **1.700** | **340** | **200** |
| **Cả hai tuần** | **12** | **10** | **2.400** | **240** | **175** |

Mean quan sát tăng từ **140 lên 340 nghìn VND**, nhưng việc tăng đó không chứng minh “booking điển hình” tăng cùng mức hoặc doanh thu cả kỳ tăng tương ứng: còn dữ liệu thiếu và có giá trị 1.000 lớn.

**Đừng cộng hoặc lấy trung bình các mean nhóm một cách vô điều kiện.** Tuần 09/11 có App mean 200 trên n=3 và Web mean 550 trên n=2. Trung bình cộng hai mean là **375**, nhưng mean chung đúng trên 5 giá trị quan sát là:

\[
\frac{3\times200+2\times550}{3+2}
=\frac{1.700}{5}
=\mathbf{340}.
\]

Đối với **median**, không thể khôi phục median tổng bằng trung bình hoặc trung vị của các median nhóm; cần dữ liệu gốc hoặc một phương pháp tổng hợp phân phối được xác định.

## 9. Mẫu số của tỷ lệ phải phù hợp với câu hỏi kinh doanh

Các thống kê mô tả thường được trình bày cùng tỷ lệ, nhưng mẫu số của mỗi tỷ lệ có thể khác.

| Metric | Tử số | Mẫu số đúng trong ví dụ | Kết quả |
| --- | --- | --- | --- |
| **Coverage của trường tiền** | 10 booking có paid_kvnd | 12 booking eligible | **83,33%** |
| **Tỷ lệ thiếu tiền** | 2 booking thiếu paid_kvnd | 12 booking eligible | **16,67%** |
| **Tỷ lệ booking có tiền bằng 0 trong số có tiền** | 1 booking có paid_kvnd = 0 | 10 booking có tiền | **10%** |
| **Tỷ lệ booking có tiền bằng 0 trong toàn tập eligible** | 1 booking đã xác minh bằng 0 | 12 booking eligible | **8,33%** |
| **Tỷ lệ booking có paid_kvnd > 300 trong nhóm có tiền** | 1 booking | 10 booking có tiền | **10%** |
| **Số khách nhận diện được** | 9 customer_id phân biệt | Không phải tỷ lệ | **9 khách** |

Hai tỷ lệ về booking bằng 0 (**1/10** và **1/12**) đều tính được nhưng trả lời **hai câu hỏi khác nhau**. Với 1/12, việc trình bày cần nói rõ hai booking thiếu là **chưa biết có bằng 0 hay không**, nên 8,33% chỉ là **tỷ trọng đã xác minh 0 trên toàn tập**, không phải tỷ lệ 0 thực sự chắc chắn của cả 12 booking.

Một analyst cần ghi tên chỉ số đúng với **tập mẫu số** chứ không dùng nhãn chung mơ hồ như “zero rate”.

### Phân biệt thống kê của booking và của khách hàng

Với 12 booking và 9 khách, trung bình số booking trên **9 khách đã xuất hiện trong dữ liệu** là:

\[
\frac{12\ \text{booking}}{9\ \text{khách nhận diện được}}
=1{,}33\ \text{booking/khách có booking trong kỳ}.
\]

Đây **không phải** số booking trung bình của tất cả khách đăng ký tài khoản, bởi tập 9 khách được chọn **vì họ đã có booking**. Muốn đo số booking trên toàn bộ người dùng, cần nguồn người dùng gồm cả người không booking và một mẫu số đủ điều kiện nhất quán.

## 10. Python pandas tự chứa: tạo bảng mô tả có mẫu số

Đoạn mã dưới đây tự tạo bộ dữ liệu giả định ở mục 3. Nó đặt tên rõ cho số booking, số giá trị quan sát, số thiếu, số khách duy nhất và các phép đo mô tả. **Mã là ví dụ thực hành; chưa được thực thi trong quá trình soạn bài.**

~~~python
import numpy as np
import pandas as pd

records = [
    ("O01", "2026-11-02", "App", "U01", 100),
    ("O02", "2026-11-02", "App", "U02", 200),
    ("O03", "2026-11-02", "App", "U03", np.nan),
    ("O04", "2026-11-02", "Web", "U04",   0),
    ("O05", "2026-11-02", "Web", "U05", 100),
    ("O06", "2026-11-02", "Web", "U06", 300),
    ("O07", "2026-11-09", "App", "U07", 150),
    ("O08", "2026-11-09", "App", "U08", 200),
    ("O09", "2026-11-09", "App", "U09", 250),
    ("O10", "2026-11-09", "Web", "U01", 100),
    ("O11", "2026-11-09", "Web", "U04", np.nan),
    ("O12", "2026-11-09", "Web", "U05", 1000),
]

bookings = pd.DataFrame(
    records,
    columns=[
        "booking_id", "week_start", "channel",
        "customer_id", "paid_kvnd",
    ],
)
bookings["week_start"] = pd.to_datetime(bookings["week_start"])
bookings["paid_kvnd"] = pd.to_numeric(
    bookings["paid_kvnd"], errors="raise"
)

# Hợp đồng: 1 dòng/booking; nguồn booking của 2 tuần đã COMPLETE.
assert len(bookings) == 12
assert bookings["booking_id"].notna().all()
assert bookings["booking_id"].is_unique
assert bookings["customer_id"].notna().all()
assert bookings["week_start"].nunique() == 2
assert bookings["paid_kvnd"].dropna().ge(0).all()
assert bookings["paid_kvnd"].notna().sum() == 10
assert bookings["paid_kvnd"].isna().sum() == 2
assert bookings["customer_id"].nunique() == 9
assert bookings.loc[
    bookings["booking_id"].eq("O04"), "paid_kvnd"
].iloc[0] == 0

# Một bảng tóm tắt cấp toàn bộ: N và n khác nhau.
x = bookings["paid_kvnd"]
summary_all = pd.DataFrame([{
    "scope": "all eligible confirmed bookings; 02–15/11/2026",
    "n_bookings": len(bookings),
    "n_amount_observed": x.count(),
    "n_amount_missing": x.isna().sum(),
    "n_customers": bookings["customer_id"].nunique(),
    "coverage_pct": 100 * x.count() / len(bookings),
    "sum_amount_observed_kvnd": x.sum(min_count=1),
    "mean_amount_observed_kvnd": x.mean(),
    "median_amount_observed_kvnd": x.median(),
    "p25_kvnd": x.quantile(0.25),
    "p75_kvnd": x.quantile(0.75),
    "std_sample_kvnd": x.std(ddof=1),
    "min_kvnd": x.min(),
    "max_kvnd": x.max(),
}])

assert summary_all.loc[0, "n_bookings"] == 12
assert summary_all.loc[0, "n_amount_observed"] == 10
assert summary_all.loc[0, "sum_amount_observed_kvnd"] == 2400
assert summary_all.loc[0, "mean_amount_observed_kvnd"] == 240
assert summary_all.loc[0, "median_amount_observed_kvnd"] == 175
assert summary_all.loc[0, "p25_kvnd"] == 100
assert summary_all.loc[0, "p75_kvnd"] == 237.5

print(summary_all.T)
~~~

### Kết quả cần đọc đúng cách

**N booking = 12** không bị ảnh hưởng bởi NA ở paid_kvnd; nhưng **n_amount_observed = 10**. Trung bình, trung vị, độ lệch chuẩn và các phân vị đều được tính từ **10 giá trị không NA**. Tổng tiền quan sát 2.400 nghìn VND không thể tự coi là tổng cuối cùng cho 12 booking.

Trong mã thực tế, nên lưu **source_snapshot, nguồn, ngày trích xuất, timezone, trạng thái xác nhận, phiên bản định nghĩa metric và bộ lọc** cùng đầu ra. Cột scope trong ví dụ chỉ là một nhãn diễn giải, không thay thế metadata pipeline.

### Tổng hợp theo tuần × kênh, kèm coverage

~~~python
by_week_channel = (
    bookings.groupby(["week_start", "channel"], dropna=False)
    .agg(
        n_bookings=("booking_id", "size"),
        n_amount_observed=("paid_kvnd", "count"),
        n_customers=("customer_id", "nunique"),
        n_zero_observed=(
            "paid_kvnd", lambda s: s.eq(0).sum()
        ),
        sum_amount_observed_kvnd=(
            "paid_kvnd", lambda s: s.sum(min_count=1)
        ),
        mean_amount_observed_kvnd=("paid_kvnd", "mean"),
        median_amount_observed_kvnd=("paid_kvnd", "median"),
        std_sample_kvnd=("paid_kvnd", "std"),
        p25_kvnd=("paid_kvnd", lambda s: s.quantile(0.25)),
        p75_kvnd=("paid_kvnd", lambda s: s.quantile(0.75)),
    )
    .reset_index()
)

by_week_channel["n_amount_missing"] = (
    by_week_channel["n_bookings"]
    - by_week_channel["n_amount_observed"]
)
by_week_channel["coverage_pct"] = (
    100 * by_week_channel["n_amount_observed"]
    / by_week_channel["n_bookings"]
)
by_week_channel["amount_field_complete"] = (
    by_week_channel["n_amount_missing"].eq(0)
)

# Chỉ công bố TỔNG TIỀN CUỐI CÙNG cho nhóm đủ giá trị tiền
# và nguồn của nhóm đã được xác nhận COMPLETE.
by_week_channel["published_total_kvnd"] = (
    by_week_channel["sum_amount_observed_kvnd"].where(
        by_week_channel["amount_field_complete"]
    )
)

assert by_week_channel["n_bookings"].sum() == 12
assert by_week_channel["n_amount_observed"].sum() == 10
assert by_week_channel["n_amount_missing"].sum() == 2
assert by_week_channel["sum_amount_observed_kvnd"].sum() == 2400

print(by_week_channel.round(2))
~~~

**Không cộng n_customers theo các nhóm để lấy tổng global.** Ví dụ U01 có mặt ở cả App và Web, nên tổng người dùng phân khúc có thể **đếm U01 hai lần**. Phải tính lại nunique(customer_id) trên toàn bộ bảng khi câu hỏi là số khách duy nhất toàn nền tảng.

### Nhóm không có giá trị hợp lệ: tránh biến “không biết” thành 0

Trong pandas, Series.sum() mặc định có thể trả về **0 khi toàn bộ giá trị là NA**, do mặc định bỏ NA và min_count=0. Điều này nguy hiểm nếu dashboard coi 0 là “không phát sinh tiền”.

~~~python
all_missing = pd.Series([np.nan, np.nan])
assert all_missing.size == 2
assert all_missing.count() == 0
assert all_missing.sum() == 0                 # Mặc định, dễ gây hiểu nhầm.
assert pd.isna(all_missing.sum(min_count=1)) # Giữ kết quả không biết.
~~~

**Min_count=1 chỉ giải quyết trường hợp toàn NA.** Nếu nhóm có 1 giá trị và 9 NA, nó vẫn cho tổng **một giá trị quan sát**, chứ chưa phải tổng cuối cùng của nhóm. Muốn phát hành số toàn bộ, phải **kiểm tra n_observed = N** và **nguồn đã hoàn tất** hoặc có chính sách ước lượng được công bố.

## 11. Cùng dữ liệu, biểu đồ phải cho thấy cả n và phân phối

Bảng là nơi đọc giá trị chính xác, nhưng biểu đồ giúp nhìn điều mà một con số che khuất: trong tuần 09/11 có booking **1.000 nghìn VND** khiến mean tăng mạnh.

Với bộ dữ liệu nhỏ, có thể dùng **boxplot kết hợp điểm thực đo**. Mỗi hình cần ghi **n giá trị quan sát/N booking**, tránh để người xem nhầm cỡ mẫu:

~~~python
import matplotlib.pyplot as plt

weeks = sorted(bookings["week_start"].unique())
values_by_week = [
    bookings.loc[
        bookings["week_start"].eq(week), "paid_kvnd"
    ].dropna().to_numpy()
    for week in weeks
]

fig, ax = plt.subplots(figsize=(9, 5))
ax.boxplot(
    values_by_week,
    positions=[1, 2],
    showmeans=True,
    widths=0.45,
)

for index, (week, values) in enumerate(
    zip(weeks, values_by_week), start=1
):
    ax.scatter(
        [index] * len(values), values,
        alpha=0.65, zorder=3
    )
    ax.text(
        index, -0.12, f"n={len(values)}/N=6",
        transform=ax.get_xaxis_transform(),
        ha="center", va="top"
    )

ax.set_xticks([1, 2])
ax.set_xticklabels(["02–08/11", "09–15/11"])
ax.set_title(
    "Giá trị thực trả đã quan sát theo tuần"
    " (n=5/6 mỗi tuần)"
)
ax.set_ylabel("Nghìn VND/booking có số tiền")
ax.set_xlabel("Tuần bắt đầu theo giờ Việt Nam")
ax.grid(axis="y", alpha=0.25)
fig.tight_layout()
plt.show()
~~~

**Cách đọc hình đúng:**

- Tuần 02/11 có 5 số tiền, median **100**, mean **140**.
- Tuần 09/11 có 5 số tiền, median **200**, mean **340**; giá trị 1.000 đóng góp lớn vào mean.
- Mỗi tuần còn **1 booking không có tiền** và điểm ấy **không thể vẽ như bằng 0**.
- Biểu đồ cho biết phân phối **của những giá trị được quan sát**, không chứng minh phân phối của đủ 6 booking mỗi tuần giống như thế.

Nếu nhóm nhỏ, từng điểm hữu ích hơn một histogram nhiều ô. Với dữ liệu lớn, có thể dùng histogram, violin/boxplot hoặc biểu đồ phân vị. Loại hình không thay thế yêu cầu có **N, n, phạm vi, định nghĩa và đơn vị**.

## 12. Cỡ mẫu theo nhóm không phải số quan sát độc lập

Một bảng có **1.000 dòng** không nhất thiết là **1.000 quan sát độc lập**:

- Một khách có thể đặt nhiều booking; hành vi và giá trị đơn của cùng người có thể tương quan.
- Một giao dịch có nhiều event, payment attempt hoặc lần cập nhật trạng thái.
- Một cửa hàng có hàng trăm đơn trong một ngày; so sánh cửa hàng có thể chịu tác động điều kiện kinh doanh chung theo ngày.
- Một đối tượng thuộc nhiều phân khúc (chẳng hạn khách dùng cả App/Web), khiến nunique của các phân khúc không cộng được.

**Thống kê mô tả** vẫn có thể tính ở grain booking nếu câu hỏi là “giá trị trên mỗi booking”. Nhưng khi chuyển sang **kiểm định giả thuyết hoặc khoảng tin cậy**, phương pháp suy luận phải xét **đơn vị lấy mẫu, đơn vị ngẫu nhiên hóa và sự phụ thuộc**. Không được dùng n booking như số quan sát độc lập một cách máy móc nếu nhiều booking thuộc cùng khách.

Trong bộ ví dụ, toàn tập có **12 booking nhưng 9 khách**. Nếu quyết định được thực hiện ở cấp khách hàng, cần cân nhắc tổng hợp hoặc mô hình hóa sự phụ thuộc ở cấp khách, thay vì lấy 12 làm cỡ mẫu độc lập cho mọi bài toán.

## 13. Khi nào có thể nói về toàn bộ quần thể?

Thống kê mô tả trả lời câu hỏi **“đã quan sát thấy gì trong tập được định nghĩa?”**. Muốn suy rộng ra một quần thể khác, phải có thêm thông tin về cách lấy mẫu và nguồn sai lệch.

| Phát biểu | Có thể nói không? | Điều kiện |
| --- | --- | --- |
| “Trong 10 booking có tiền, mean là 240 nghìn VND” | **Có** | Đúng tập dữ liệu và phép tính đã đối soát |
| “Mean của 12 booking confirmed là 240 nghìn VND” | **Chưa** | Hai booking còn thiếu tiền |
| “Mọi booking khách thật trong tháng 11 đều có mean 240” | **Chưa** | Ví dụ chỉ gồm 2 tuần và trường tiền chưa đủ |
| “Khách sử dụng App chi nhiều hơn nhờ ứng dụng” | **Không suy ra được** | Cần phân tích nhiễu, cơ cấu và thiết kế nhân quả |
| “Tuần 09/11 có mean quan sát cao hơn tuần 02/11” | **Có, với ghi chú** | 340 > 140 trên n=5 mỗi tuần, còn 2 trường tiền thiếu |
| “Đã có tăng trưởng thực trả bền vững” | **Chưa** | Hai tuần, giá trị ngoại lệ, thiếu dữ liệu và mùa vụ |

**Dùng từ ngữ đúng mức:** “trong dữ liệu đã quan sát”, “trên n=...”, “mô tả cho phạm vi...”, “cần đối soát...”. Tránh dùng “chắc chắn”, “đại diện cho mọi khách” hay “do tính năng X” khi bài toán chưa có bằng chứng tương ứng.

## 14. Trình bày số liệu theo thời gian: cỡ mẫu và thời điểm phải so sánh được

Hai kỳ có cùng N = 6 booking không có nghĩa hai kỳ có cùng số quan sát cho mọi trường. Trong ví dụ n có tiền đều bằng 5, nhưng **thiếu ở những kênh khác nhau**. Nếu một kỳ có n=100 còn kỳ tiếp theo n=20 do dữ liệu chưa nhận đủ, biểu đồ trung bình có thể dao động mạnh chỉ vì **thành phần mẫu thay đổi**.

Một bảng xu hướng tối thiểu nên có:

| Kỳ | N đối tượng đủ điều kiện | n có metric | % có metric | Mean/median trên n | Trạng thái nguồn |
| --- | ---: | ---: | ---: | --- | --- |
| Tuần đã chốt | Đã xác minh | Đã xác minh | Theo n/N | Ghi rõ theo n | COMPLETE |
| Tuần đang nhận một phần | Chưa chắc đủ | Chưa chắc đủ | Sơ bộ | Không gọi là số cuối | PARTIAL |
| Ngày không có hoạt động | Theo lịch kinh doanh | Theo định nghĩa KPI | Không tự điền | Không áp dụng hoặc 0 đã xác minh | Cần xác nhận lịch/nguồn |

**Cần phân biệt hai loại thiếu:**

1. **Thiếu nguồn/partition:** chưa chắc tất cả booking đã được nạp, nên ngay cả N cũng chưa biết đủ.
2. **Thiếu giá trị trường:** nguồn booking đầy đủ, N đã biết, nhưng một số booking thiếu paid_kvnd nên n của biến nhỏ hơn N.

Trong ví dụ, ta chỉ gặp loại thứ hai. Nếu nguồn là PARTIAL, **cả N booking và n tiền** đều có thể còn thay đổi. Không công bố thống kê “của toàn kỳ” dựa trên phần dữ liệu chưa hoàn tất nếu không ghi rõ sơ bộ và phương pháp.

## 15. Báo cáo số liệu với metadata tối thiểu

Một bảng hoặc slide chứa thống kê mô tả nên có chú thích đủ để người khác tái lập. Mẫu metadata:

| Trường | Nội dung cần ghi |
| --- | --- |
| Metric | Giá trị thực trả sau ưu đãi trên booking confirmed |
| Grain | Một dòng/booking_id hợp lệ |
| Phạm vi | App + Web; thị trường đang xét; không gồm test/cancelled |
| Thời gian | 02–15/11/2026, theo ngày nghiệp vụ Asia/Ho_Chi_Minh |
| As-of | 23/11/2026 09:00 UTC+07:00 |
| Trạng thái nguồn | COMPLETE cho số booking; trường tiền thiếu 2/12 |
| Đơn vị | Nghìn VND/booking có số tiền |
| Mẫu số | N=12 booking eligible, n=10 booking có paid_kvnd |
| Quy tắc thống kê | Mean trên giá trị không NA; Q1/Q3 nội suy tuyến tính; SD mẫu ddof=1 |
| Xử lý ngoại lệ | Giữ booking giá trị 0 và 1.000; chưa tự loại dữ liệu thật |
| Phiên bản | Truy vấn/logic xử lý, snapshot và chủ sở hữu metric của lần phát hành |

Khi bảng được sao chép sang báo cáo khác, phần ghi chú **N, n và đơn vị** cần đi theo; nếu không, người đọc ở bối cảnh mới rất dễ hiểu sai. Không cần nhồi tất cả metadata vào mỗi ô, nhưng phải có trong chú thích, tài liệu định nghĩa hoặc đường dẫn kiểm tra kèm theo.

### Một mẫu câu dễ dùng

“Trong **[phạm vi, kỳ, timezone]**, có **N=... đối tượng đủ điều kiện**, trong đó **n=... có giá trị hợp lệ** của **[metric, đơn vị]** (**coverage=...%**). Trung bình trên n quan sát là ..., trung vị ..., khoảng P25–P75 là .... **[Giới hạn: số thiếu, độ đầy đủ, ngoại lệ, phụ thuộc dữ liệu]**.”

Với KPI dạng tỷ lệ, thay phần mean bằng **tử số/mẫu số**, đồng thời báo số trường hợp chưa đủ thời gian quan sát hoặc thiếu dữ liệu nguồn. Luôn giữ được đường truy vết từ kết luận đến cỡ mẫu.

## 16. Những lỗi trình bày và cách kiểm tra

| Lỗi thường gặp | Vì sao sai hoặc dễ gây hiểu lầm | Cách phòng tránh |
| --- | --- | --- |
| Chỉ ghi mean = 240 | Không rõ n, đối tượng và đơn vị | Thêm N=12, n=10, kỳ và nghìn VND |
| Dùng N=12 cho thống kê tính trên 10 số | Làm người đọc tưởng dữ liệu đủ | Tách N eligible và n quan sát theo từng biến |
| Thay NULL bằng 0 tùy tiện | Làm lệch mean, median, tổng và tỷ lệ 0 | Chỉ giữ 0 khi đã được xác minh |
| Công bố sum(skipna) là tổng toàn kỳ | Bỏ qua phần tiền của booking thiếu | Đặt tên **sum_observed**, gắn cờ chưa đủ |
| Cộng số khách duy nhất các nhóm | Khách có thể xuất hiện nhiều nhóm | Tính lại nunique ở phạm vi toàn bộ |
| Lấy trung bình không trọng số các mean nhóm | Các nhóm có n khác nhau | Dùng tổng tiền đã quan sát / tổng n quan sát |
| Lấy trung bình các tỷ lệ ngày để ra tỷ lệ tháng | Mẫu số ngày khác nhau | Cộng tử và mẫu đúng phạm vi rồi chia |
| Bỏ giá trị 1.000 vì bị đánh dấu outlier | Có thể xóa giá trị kinh doanh thật | Kiểm tra nguồn, báo phân tích độ nhạy |
| Không ghi quy tắc phân vị và SD | Công cụ cho kết quả khác nhau | Ghi interpolation, ddof và cách xử lý NA |
| So kỳ PARTIAL với COMPLETE | N và mức thiếu không tương đồng | Xác nhận độ đầy đủ hoặc gắn nhãn sơ bộ |
| Gọi descriptive SD là độ chính xác của mean | Nhầm dispersion với uncertainty | Phân biệt SD, SE và khoảng tin cậy |
| Dùng n event để kiểm định trên khách | Vi phạm độc lập quan sát | Xác định unit of analysis và cluster |
| Gọi chênh lệch nhóm là nguyên nhân | Chưa kiểm soát yếu tố gây nhiễu | Viết giả thuyết, cần thiết kế kiểm định/nhân quả |

## 17. Tự kiểm bằng R: một nguồn, nhiều thống kê

Nếu nhóm phân tích dùng **R**, tư duy báo cáo vẫn giữ nguyên. Ví dụ độc lập về môi trường thực thi nhưng dùng cùng mười hai giá trị của bài:

~~~r
paid_kvnd <- c(
  100, 200, NA, 0, 100, 300,
  150, 200, 250, 100, NA, 1000
)

N <- length(paid_kvnd)
n_observed <- sum(!is.na(paid_kvnd))
n_missing <- sum(is.na(paid_kvnd))

descriptive <- data.frame(
  N = N,
  n_observed = n_observed,
  n_missing = n_missing,
  coverage_pct = 100 * n_observed / N,
  sum_observed = sum(paid_kvnd, na.rm = TRUE),
  mean_observed = mean(paid_kvnd, na.rm = TRUE),
  median_observed = median(paid_kvnd, na.rm = TRUE),
  p25 = as.numeric(quantile(paid_kvnd, 0.25, na.rm = TRUE)),
  p75 = as.numeric(quantile(paid_kvnd, 0.75, na.rm = TRUE)),
  std_sample = sd(paid_kvnd, na.rm = TRUE)
)

stopifnot(
  N == 12L,
  n_observed == 10L,
  n_missing == 2L,
  descriptive$sum_observed == 2400,
  descriptive$mean_observed == 240,
  descriptive$median_observed == 175,
  descriptive$p25 == 100,
  descriptive$p75 == 237.5
)
print(descriptive)
~~~

Hàm quantile của R có nhiều phương pháp tính; mặc định **type=7** dùng nội suy cho kết quả như bài này. Cũng như pandas, **na.rm=TRUE** chỉ loại NA khỏi phép tính chứ không chứng minh giá trị thiếu không gây thiên lệch.

## 18. Bài tập thực hành độc lập

### Đề bài

Một cửa hàng số có dữ liệu **giả định, độc lập với tập O01–O12**. Cần mô tả **giá trị thực trả (nghìn VND)** trên các booking confirmed, loại giao dịch test:

| Booking | Channel | Customer | paid_kvnd | is_test |
| --- | --- | --- | ---: | --- |
| P01 | App | A | 100 | false |
| P02 | App | B | **0** | false |
| P03 | App | C | *NULL* | false |
| P04 | Web | A | 200 | false |
| P05 | Web | D | 400 | false |
| P06 | Web | E | 900 | **true** |

Giả định nguồn booking đã COMPLETE; giá trị 0 ở P02 là ưu đãi 100% hợp lệ, P03 thiếu tiền và P06 là giao dịch thử phải loại.

**Yêu cầu:**

1. Sau khi loại test, tính **N booking eligible**, **n có tiền**, số thiếu và coverage của paid_kvnd.
2. Tính **tổng quan sát, mean, median, min, max** của paid_kvnd không thiếu. Viết một câu trình bày có **n, N, đơn vị và phạm vi**.
3. Lập bảng theo App/Web: mỗi nhóm có bao nhiêu booking, bao nhiêu giá trị tiền và mean quan sát?
4. Có bao nhiêu customer_id phân biệt trên toàn bộ? Vì sao không cộng số khách duy nhất từng kênh?
5. Nếu bỏ luôn P03 vì thiếu tiền rồi báo N=4, sai lệch diễn giải nằm ở đâu?
6. Có thể coi tổng quan sát là tổng tiền cuối cùng của toàn bộ 5 booking không? Nếu muốn ước lượng, cần làm gì?

### Tự đối chiếu

- Loại **P06**. Còn **N=5 booking**, **n=4 có tiền**, **1 thiếu**, coverage = **4/5 = 80%**, tỷ lệ thiếu = **20%**.
- Các giá trị đã biết: **0, 100, 200, 400** nghìn VND. Tổng quan sát = **700**, mean = **700/4 = 175**, median = **(100+200)/2 = 150**, min = **0**, max = **400** nghìn VND.
- **App:** N=3, n=2, mean = **(100+0)/2 = 50**; **Web:** N=2, n=2, mean = **(200+400)/2 = 300** nghìn VND.
- Có **4 khách duy nhất A, B, C, D**. App có 3 khách và Web có 2 khách, nhưng A xuất hiện cả hai kênh, nên cộng 3+2 sẽ đếm A hai lần.
- Nếu xóa P03 rồi công bố N=4 thì báo cáo che mất **1 booking eligible thiếu tiền**; trung bình 175 vẫn là mean của 4 giá trị đã biết, nhưng không chứng minh toàn bộ 5 booking có mean 175.
- **700 nghìn VND** chỉ là tổng quan sát của 4 booking có tiền, **chưa phải tổng cuối** cho 5 booking. Cần sửa/đối soát trường tiền của P03 hoặc, khi bắt buộc ước lượng, báo phương pháp, giả định missingness, độ nhạy và mức bất định; không tự gán P03 bằng 0.

## 19. Checklist trước khi phát hành bảng thống kê mô tả

- [ ] Đã xác định **câu hỏi kinh doanh** và thông tin nào người đọc cần để ra quyết định.
- [ ] Đã nêu **đơn vị quan sát (grain)**, khóa nghiệp vụ và đối tượng đủ điều kiện.
- [ ] Có **phạm vi lọc**: kênh, thị trường, trạng thái, test/bot, cohort và các điều kiện khác.
- [ ] Có **kỳ, timezone, thời điểm as_of** và trạng thái dữ liệu COMPLETE/PARTIAL.
- [ ] Mỗi metric ghi rõ **đơn vị đo** và ý nghĩa, ví dụ nghìn VND sau ưu đãi.
- [ ] Có **N đủ điều kiện**, **n có giá trị**, **số thiếu** và **coverage** của từng biến.
- [ ] Không nhầm số dòng, số giá trị không thiếu và số ID phân biệt.
- [ ] Số 0 hợp lệ được giữ; NULL/UNKNOWN/chưa đủ thời gian không bị biến thành 0 tùy tiện.
- [ ] Mean, median, quantile, min/max và SD được chọn theo **loại biến và câu hỏi**.
- [ ] Với phân vị và SD, đã ghi phương pháp nội suy, ddof và quy tắc bỏ thiếu khi cần.
- [ ] Tổng trên dữ liệu có NA được gắn nhãn **tổng quan sát**, chưa mặc định là tổng cuối.
- [ ] Với phân khúc, n từng nhóm được công bố và tính lại tổng đúng theo tử/mẫu.
- [ ] Không cộng số đối tượng duy nhất qua những nhóm có thành viên chồng lấn.
- [ ] Giá trị ngoại lệ được kiểm tra với nguồn và có phân tích độ nhạy nếu ảnh hưởng mạnh.
- [ ] Biểu đồ và bảng lấy từ cùng dữ liệu đã đối soát, cùng bộ lọc và phiên bản.
- [ ] Phân biệt mô tả tập dữ liệu với suy rộng quần thể, uncertainty và kết luận nhân quả.
- [ ] Đã lưu snapshot, logic xử lý, thời điểm làm mới và quyết định làm sạch để tái lập.

**Ghi nhớ:** Một thống kê mô tả đáng tin không chỉ là **mean, median hay phần trăm**. Nó còn là câu trả lời chính xác cho **“được tính trên bao nhiêu đối tượng, những ai thuộc phạm vi đó, bao nhiêu giá trị thực sự quan sát được, dữ liệu đã chốt tới đâu và giới hạn kết luận là gì?”**. Trình bày đủ **N, n, thiếu dữ liệu, đơn vị, thời gian và bộ lọc** giúp kết quả mô tả trở thành nền tảng vững chắc cho khám phá, kiểm định, phân tích thử nghiệm và khuyến nghị kinh doanh.
