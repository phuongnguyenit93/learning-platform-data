# Mean, median, mode và lựa chọn thước đo trung tâm

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **mean (trung bình cộng)**, **median (trung vị)** và **mode (yếu vị/giá trị phổ biến nhất)** bằng định nghĩa, công thức và ví dụ.
2. Tự tính ba thước đo trên tập dữ liệu có số quan sát chẵn/lẻ, giá trị trùng, ngoại lệ và nhiều yếu vị.
3. Lựa chọn thước đo phù hợp với **câu hỏi kinh doanh, đơn vị quan sát (grain), thang đo của biến và hình dạng phân phối**.
4. Phân biệt trung bình của toàn bộ quan sát với **trung bình của các trung bình nhóm**, tính đúng **trung bình có trọng số** và tránh sai mẫu số.
5. Thực hành tính bằng **Python/pandas và R**, kiểm tra null, số 0, trạng thái đơn, trùng khóa và các quyết định xử lý ngoại lệ.
6. Diễn giải kết quả cùng kích thước mẫu và mức độ phân tán, không dùng riêng một giá trị trung tâm để kết luận về mọi khách hàng.

Trong module **DATA_ANALYTICS**, chúng ta chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Ở phần **Thống kê mô tả cơ bản**, việc chọn thước đo trung tâm là nền tảng: một con số có thể đúng về phép tính nhưng vẫn gây hiểu lầm nếu nó không trả lời đúng câu hỏi hoặc bị chi phối bởi dữ liệu bất thường.

## 1. “Giá trị điển hình” không phải lúc nào cũng có một đáp án

Giả sử một người quản lý hỏi: **“Đơn hàng của chúng ta thường có giá trị bao nhiêu?”**

Có ít nhất ba cách hiểu khác nhau:

- **Giá trị đơn trung bình:** nếu chia tổng giá trị các đơn cho số đơn, mỗi đơn đóng góp bao nhiêu tiền **trung bình**? Đây là mean và thường xuất hiện trong KPI **AOV**.
- **Giá trị của đơn đứng giữa:** nếu xếp các đơn từ nhỏ đến lớn, đơn ở vị trí giữa có giá trị bao nhiêu? Đây là median, thường gần với cảm nhận về **đơn điển hình** hơn khi dữ liệu lệch mạnh.
- **Giá trị xuất hiện thường xuyên nhất:** trong các giá trị hoặc nhóm giá trị, mức nào phổ biến nhất? Đây là mode, đặc biệt hữu ích cho **dữ liệu phân loại**.

Một câu hỏi kinh doanh có thể cần **cả ba**, nhưng mỗi thước đo trả lời một ý khác nhau. Không được chọn mean chỉ vì thư viện có hàm mean sẵn hoặc chọn median chỉ vì dữ liệu có một giá trị lớn.

### 1.1. Xác định đúng đối tượng được đo trước

**Grain** cho biết mỗi dòng là một đối tượng gì. Mean giá trị **mỗi đơn** khác mean doanh thu **mỗi khách**, mean doanh thu **mỗi ngày** hay mean số sản phẩm **mỗi dòng hàng**.

| Bảng/đối tượng | Mỗi dòng đại diện cho | Ví dụ về giá trị trung tâm |
| --- | --- | --- |
| Đơn hàng đã thanh toán | Một order_id hợp lệ | Mean hoặc median **giá trị một đơn**. |
| Khách hàng | Một customer_id trong quần thể xác định | Mean **doanh thu mỗi khách**, bao gồm cả khách không mua nếu KPI yêu cầu. |
| Ngày | Một ngày đủ dữ liệu | Mean **doanh thu mỗi ngày**, có thể bao gồm những ngày bằng 0. |
| Dòng sản phẩm | Một order_id × line_no | Mean **giá trị một dòng hàng**, không phải mean giá trị đơn. |
| Nhóm phân loại | Một sự kiện hoặc một khách có một hạng mục | Mode của **kênh truy cập**, loại sản phẩm, trạng thái. |

Nếu một đơn có ba dòng sản phẩm rồi chúng ta JOIN tổng tiền đơn lên cả ba dòng, mean và SUM đều có thể bị sai trọng số. **Thống kê mô tả không thay thế kiểm tra grain và khóa.**

## 2. Dữ liệu ví dụ: chín đơn với một giá trị rất lớn

Tình huống dưới đây hoàn toàn **giả định để học tập**. Mỗi dòng là **một đơn đã thanh toán**, order_id duy nhất, không có hoàn tiền hoặc ngoại tệ. Giá trị dùng đơn vị **nghìn VND** cho dễ tính; khi tính báo cáo thật cần giữ quy tắc ghi nhận giá trị đơn nhất quán.

| order_id | channel | amount_kvnd (nghìn VND) |
| --- | --- | ---: |
| O01 | web | 80 |
| O02 | app | 90 |
| O03 | web | 90 |
| O04 | app | 100 |
| O05 | web | 110 |
| O06 | app | 120 |
| O07 | web | 130 |
| O08 | app | 140 |
| O09 | app | 900 |

Danh sách đã sắp xếp:

\[
80,\ 90,\ 90,\ 100,\ 110,\ 120,\ 130,\ 140,\ 900.
\]

Tổng:

\[
\sum_{i=1}^{9}x_i
=80+90+90+100+110+120+130+140+900
=1.760\ \text{nghìn VND}.
\]

Đơn O09 trị giá **900 nghìn VND** là một giá trị lớn khác thường so với tám đơn còn lại. Nó **chưa chắc là dữ liệu sai**: đây có thể là đơn mua số lượng lớn hoàn toàn hợp lệ. Trước khi bỏ ngoại lệ, cần xác minh nguồn, đơn vị tiền, chính sách xử lý và mục đích phân tích.

### Ba kết quả cần phân biệt

| Thước đo | Kết quả trên 9 đơn | Thông tin truyền đạt |
| --- | ---: | --- |
| **Mean** | **195,56 nghìn VND/đơn** | Tổng giá trị chia cho chín đơn; chịu tác động mạnh của O09. |
| **Median** | **110 nghìn VND/đơn** | Giá trị đứng giữa danh sách đã sắp xếp. |
| **Mode** | **90 nghìn VND/đơn** | Giá trị xuất hiện hai lần, thường xuyên nhất trong mẫu. |

Ba kết quả đều đúng trên **cùng dữ liệu**, nhưng không thể thay thế cho nhau. Hãy xem cách tính và điều kiện sử dụng từng thước đo.

## 3. Mean: trung bình cộng

### 3.1. Định nghĩa và công thức

Với \(n\) giá trị số quan sát \(x_1,\ldots,x_n\), trung bình cộng là:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i.
\]

Nếu dùng toàn bộ một quần thể, một số tài liệu ký hiệu trung bình quần thể là \(\mu\); nếu dùng mẫu để mô tả hoặc suy luận về một quần thể lớn hơn, thường ký hiệu trung bình mẫu là \(\bar{x}\). **Cách tính số học trên tập quan sát vẫn là cộng rồi chia số quan sát**, nhưng ý nghĩa suy luận khác nhau.

Với chín đơn trong bài:

\[
\bar{x}=\frac{1.760}{9}
\approx195{,}56\ \text{nghìn VND/đơn}.
\]

Đổi đơn vị: **195,56 nghìn VND ≈ 195.556 VND/đơn**. Số 195,56 không nói rằng có một đơn thực tế đúng giá trị này: mean **không nhất thiết phải trùng với quan sát có thật**.

### 3.2. Khi nào mean hữu ích?

Mean phù hợp khi muốn tính:

- **Giá trị đơn trung bình (AOV):** tổng giá trị đơn hợp lệ chia cho số đơn hợp lệ.
- **Chi phí trung bình trên một giao dịch:** tổng chi phí hợp lệ chia số giao dịch theo cùng quy tắc.
- **Số lượng trung bình mỗi người:** số lượt hành động chia số người trong quần thể đã xác định.
- **Một mục tiêu cộng gộp:** số tiền trung bình mỗi đơn gắn trực tiếp với phép tính **tổng = số đơn × mean**, với điều kiện tất cả đơn được tính đúng một lần.

Mean có tính chất quan trọng: **tổng độ lệch có dấu so với mean bằng 0** trên tập dữ liệu đầy đủ (khi tính số học không có lỗi làm tròn):

\[
\sum_{i=1}^{n}(x_i-\bar{x})=0.
\]

Mean cũng là giá trị làm nhỏ nhất **tổng bình phương sai lệch** của dữ liệu so với một hằng số. Điều này liên quan đến nhiều phương pháp thống kê, nhưng **không có nghĩa mean luôn là giá trị “điển hình nhất” cho người dùng**.

### 3.3. Tác động của giá trị lớn bất thường

Trong bộ mẫu, chỉ riêng O09 đã đóng góp:

\[
\frac{900}{1.760}\approx51{,}14\%
\]

tổng giá trị của cả chín đơn, dù nó chỉ chiếm **1/9 = 11,11%** số đơn.

Nếu tạm **loại O09 chỉ để so sánh độ nhạy** (không khẳng định đó là cách xử lý hợp lệ), tám đơn còn lại có tổng:

\[
1.760-900=860\ \text{nghìn VND},
\]

và mean:

\[
\bar{x}_{8}=\frac{860}{8}=107{,}5\ \text{nghìn VND}.
\]

Mean từ **107,5** lên **195,56 nghìn VND** khi có một đơn 900 nghìn. Đây là minh họa rằng mean **nhạy với giá trị rất lớn hoặc rất nhỏ**.

**Không tự động loại outlier để làm mean “đẹp” hơn.** Nếu O09 là đơn hợp lệ thì bỏ nó sẽ làm sai KPI tổng giá trị đơn và AOV theo định nghĩa. Cách tốt hơn thường là **báo cả mean, median, số đơn và phần đóng góp của các đơn lớn**, đồng thời kiểm tra nguồn trước khi sửa.

## 4. Median: trung vị

### 4.1. Định nghĩa

Median là **giá trị ở vị trí giữa** sau khi sắp xếp các quan sát theo thứ tự tăng dần:

- Nếu \(n\) **lẻ**, median là giá trị ở vị trí \((n+1)/2\) (đánh số từ 1).
- Nếu \(n\) **chẵn**, với dữ liệu số và định nghĩa trung vị thông dụng, median là **trung bình cộng của hai giá trị đứng giữa**.

Với chín đơn, vị trí giữa là \((9+1)/2=5\). Giá trị thứ năm trong dãy là **110**:

\[
\operatorname{Median}(x)=110\ \text{nghìn VND}.
\]

Median **không bị kéo lên thành 195,56** bởi đơn O09 900 nghìn. Đối với câu hỏi **“mức giá trị của đơn ở giữa”**, 110 nghìn thường giúp hiểu trải nghiệm đơn hàng điển hình hơn mean trong phân phối lệch phải của ví dụ.

### 4.2. Ví dụ với số lượng chẵn

Nếu bỏ O09 chỉ để xét **tám đơn**:

\[
80,\ 90,\ 90,\ 100,\ 110,\ 120,\ 130,\ 140.
\]

Hai giá trị đứng giữa là giá trị thứ **4** và **5**:

\[
\operatorname{Median}_{8}=\frac{100+110}{2}
=105\ \text{nghìn VND}.
\]

Số **105** không có trong tám giá trị ban đầu. Điều này hoàn toàn bình thường với trung vị của mẫu có số phần tử chẵn.

### 4.3. Đặc tính và giới hạn

Median có tính **bền vững (robust)** trước một số giá trị cực trị: thay O09 từ 900 lên 9.000 nghìn VND trong bộ chín đơn (giữ thứ tự) sẽ làm mean tăng rất nhiều nhưng median vẫn là 110.

Median cũng là một giá trị làm nhỏ nhất **tổng khoảng cách tuyệt đối** đến các quan sát. Với số phần tử chẵn, có thể có cả một khoảng giá trị cùng đạt tổng khoảng cách tuyệt đối nhỏ nhất; công thức lấy trung bình hai điểm giữa cho một trung vị đại diện phổ biến.

Nhưng median **không phản ánh tổng tiền**. Không thể tính tổng doanh thu bằng **median × số đơn** (trừ khi dữ liệu có một cấu trúc đặc biệt khiến phép tính tình cờ bằng). Vì vậy:

- Dùng **mean** khi câu hỏi gắn với **tổng tiền chia số đơn**.
- Dùng **median** khi câu hỏi gắn với **mức ở giữa phân phối** hoặc cần giảm ảnh hưởng của giá trị cực trị.
- Dùng **cả hai** khi mức độ lệch của phân phối là một phần quan trọng của câu chuyện.

Median cũng có thể thiếu ổn định nếu mẫu cực nhỏ hoặc nhiều giá trị bị làm tròn. Đừng coi median là “không bao giờ sai” chỉ vì nó ít nhạy với outlier.

## 5. Mode: yếu vị, giá trị xuất hiện thường xuyên nhất

### 5.1. Định nghĩa trên dữ liệu số

Mode là giá trị có **tần số xuất hiện lớn nhất** trong tập dữ liệu. Với chín đơn:

| Giá trị (nghìn VND) | Số đơn |
| --- | ---: |
| 80 | 1 |
| **90** | **2** |
| 100 | 1 |
| 110 | 1 |
| 120 | 1 |
| 130 | 1 |
| 140 | 1 |
| 900 | 1 |

Vì **90** xuất hiện hai lần, nhiều hơn mọi giá trị khác, nên:

\[
\operatorname{Mode}(x)=90\ \text{nghìn VND}.
\]

Mode trả lời **“giá trị nào xảy ra nhiều nhất?”**, không phải **“mức nằm giữa”** và cũng không phải **“giá trị tiền trung bình”**.

### 5.2. Một, nhiều hoặc không có yếu vị nổi bật

Các tình huống:

- **Một yếu vị:** dãy 80, 90, 90, 100 có mode = 90.
- **Hai yếu vị (bimodal):** dãy 90, 90, 110, 110, 130 có hai mode 90 và 110.
- **Nhiều yếu vị:** ba giá trị trở lên có cùng tần suất lớn nhất.
- **Tất cả giá trị xuất hiện đúng một lần:** theo quy ước dùng trong bài này, **không có mode nổi bật**. Về mặt định nghĩa hình thức, mọi giá trị cùng đạt tần suất tối đa 1; nhiều phần mềm có thể trả ra **tất cả các giá trị**, vì vậy cần diễn giải chứ không chọn đại một giá trị.

**Không giả định mode luôn là một số duy nhất.** Khi lập báo cáo tự động, phải quyết định cách thể hiện nhiều mode và trường hợp không có giá trị lặp.

### 5.3. Mode đặc biệt hữu ích cho biến phân loại

Mean và median không có ý nghĩa trực tiếp với tên kênh **web/app/store**. Mode thì có:

| Kênh trong một bộ 9 sự kiện giả định riêng | Số sự kiện |
| --- | ---: |
| app | 5 |
| web | 3 |
| store | 1 |

**Mode = app**, nghĩa là app là kênh thường gặp nhất trong **chín sự kiện này**. Nó không chứng minh app tạo doanh thu cao nhất, tỷ lệ chuyển đổi cao nhất hay lợi nhuận tốt nhất; những KPI đó cần thông tin và mẫu số khác.

Với biến **danh nghĩa (nominal)** như kênh, trạng thái hoặc loại sản phẩm, mode có nghĩa; median và mean thường **không**. Với biến **thứ bậc (ordinal)** có trật tự rõ như thấp/vừa/cao, median hoặc mode có thể hữu ích tùy câu hỏi, nhưng mean đòi hỏi giả định khoảng cách giữa các mức là có ý nghĩa.

### 5.4. Cẩn thận với mode trên dữ liệu liên tục

Giá trị tiền chi tiết đến từng đồng hoặc thời gian phản hồi đo đến mili giây có thể hầu như **không trùng nhau**; mode của giá trị thô khi ấy ít thông tin. Có thể phân nhóm vào các **khoảng có ngưỡng được công bố** rồi tìm **khoảng phổ biến nhất**.

Tuy nhiên, **mode của các khoảng** phụ thuộc cách đặt cận, độ rộng và quy tắc biên. Nếu đổi bins từ 50 nghìn sang 100 nghìn VND, nhóm phổ biến nhất có thể đổi. **Mode của nhóm** không phải mode chính xác của từng giá trị đơn lẻ.

## 6. So sánh tác động ngoại lệ: cùng dữ liệu, kết luận khác nhau

| Thước đo | 9 đơn, gồm O09 = 900 nghìn | 8 đơn khi tạm bỏ O09 | Điểm cần nhớ |
| --- | ---: | ---: | --- |
| Số đơn | 9 | 8 | Mẫu số đã thay đổi. |
| Tổng tiền (nghìn VND) | 1.760 | 860 | Nếu O09 hợp lệ, đây là tiền **thực sự bị loại**. |
| **Mean** (nghìn VND) | 195,56 | 107,50 | Rất nhạy với O09. |
| **Median** (nghìn VND) | 110 | 105 | Thay đổi tương đối ít. |
| **Mode** (nghìn VND) | 90 | 90 | Không đổi trong bộ mẫu này. |

**Diễn giải đúng:** Một đơn lớn làm mean cao hơn nhiều median, gợi ý phân phối **lệch phải**. Tuy nhiên, chỉ so sánh ba thước đo chưa đủ để khẳng định nguyên nhân, phân phối xác suất của cả thị trường hay một lỗi dữ liệu cụ thể.

### 6.1. Trung bình cắt ngọn (trimmed mean) là gì?

Một thước đo bổ sung có thể hữu ích là **trimmed mean**: sắp xếp dữ liệu, bỏ một phần nhỏ giá trị ở **cả hai đầu** rồi lấy mean phần còn lại. Với chín đơn, giả sử minh họa bỏ **một giá trị thấp nhất (80)** và **một giá trị cao nhất (900)**:

\[
90,\ 90,\ 100,\ 110,\ 120,\ 130,\ 140
\]

\[
\text{Trimmed mean}
=\frac{90+90+100+110+120+130+140}{7}
=\frac{780}{7}\approx111{,}43
\ \text{nghìn VND}.
\]

Đây là cắt **1/9 ≈ 11,11% mỗi phía**, không phải “cắt chính xác 10%” nếu phần mềm có quy tắc làm tròn số lượng quan sát khác. Trimmed mean có thể giúp mô tả mức trung tâm ít nhạy với giá trị cực trị, nhưng **không thay thế AOV nghiệp vụ nếu KPI phải tính mọi đơn hợp lệ**.

### 6.2. Đo độ phân tán cùng với giá trị trung tâm

Hai tập có cùng mean hoặc median vẫn có thể có độ phân tán rất khác nhau. Ngoài trung tâm, nên xem **min, max, các phân vị và khoảng tứ phân vị**.

Trên chín đơn theo phương pháp phân vị tuyến tính thông dụng của pandas:

- **Min = 80 nghìn**, **max = 900 nghìn**.
- **Q1 (25%) = 90 nghìn**, **median (50%) = 110 nghìn**, **Q3 (75%) = 130 nghìn**.
- **IQR = Q3 − Q1 = 40 nghìn VND**.
- Ngưỡng kiểm tra ngoại lệ theo quy tắc minh họa **Q3 + 1,5 × IQR = 190 nghìn VND**; vì 900 lớn hơn 190, O09 được **gắn cờ cần xem xét**, không tự động là bản ghi sai.

Phân vị phụ thuộc **quy tắc nội suy** ở cỡ mẫu nhỏ. Khi so sánh giữa Python, R, SQL hay dashboard, cần thống nhất phương pháp tính quantile; nếu khác nhau ở mẫu nhỏ, kết quả có thể khác dù dữ liệu nguồn giống nhau.

## 7. Trung bình có trọng số và bẫy “trung bình của các trung bình”

Khi nhóm dữ liệu theo khu vực, kênh hoặc tháng, **mỗi nhóm có thể có số quan sát khác nhau**. Lấy mean của mean nhóm **không mặc định bằng mean toàn bộ**.

### 7.1. Ví dụ độc lập với dữ liệu 9 đơn

Giả sử:

| Nhóm | Số đơn | Mean giá trị đơn (nghìn VND) | Tổng tiền (nghìn VND) |
| --- | ---: | ---: | ---: |
| A | 2 | 300 | 600 |
| B | 8 | 100 | 800 |
| **Toàn bộ** | **10** | **140** | **1.400** |

Nếu lấy trung bình đơn giản của hai mean nhóm:

\[
\frac{300+100}{2}=200\ \text{nghìn VND},
\]

ta đang cho **mỗi nhóm trọng số bằng nhau**, không phải mỗi **đơn** trọng số bằng nhau. Mean của mười đơn phải là:

\[
\bar{x}
=\frac{2\times300+8\times100}{2+8}
=\frac{1.400}{10}
=140\ \text{nghìn VND}.
\]

Đây là **trung bình có trọng số theo số đơn**. Nếu KPI là giá trị mỗi đơn, trọng số tự nhiên là **số đơn của nhóm**.

### 7.2. Công thức tổng quát

Nếu nhóm \(g\) có \(n_g\) quan sát và mean \(\bar{x}_g\):

\[
\bar{x}_{\text{toàn bộ}}
=\frac{\sum_g n_g\bar{x}_g}{\sum_g n_g}
=\frac{\sum_g \text{tổng giá trị nhóm }g}
       {\sum_g n_g}.
\]

**Không nhân thêm trọng số khi bảng dữ liệu đã có mỗi dòng một đơn** nếu mục đích là mean đơn: các dòng đã mang trọng số bằng nhau. Trọng số bổ sung chỉ có ý nghĩa khi phản ánh **quy tắc lấy mẫu, quy mô nhóm, tỷ lệ phân bổ hoặc chi phí** được định nghĩa rõ.

Nếu KPI là **doanh thu trung bình trên mỗi khách**, cần một dòng hoặc một giá trị doanh thu **trên mỗi khách** rồi mới lấy mean, kể cả khách có giá trị 0 nếu họ nằm trong quần thể cần đo. Lấy mean của **giá trị đơn** sẽ cho trọng số lớn hơn cho những khách có nhiều đơn.

### 7.3. Ví dụ nhóm kênh của bộ chín đơn

Trong dữ liệu chính:

- **web:** 4 đơn, tổng **410 nghìn VND**, mean **102,5 nghìn**, median **100 nghìn**.
- **app:** 5 đơn, tổng **1.350 nghìn VND**, mean **270 nghìn**, median **120 nghìn**.

Mean app cao hơn web một phần đáng kể vì **O09 = 900 nghìn** thuộc app. Median app 120 so với web 100 cho một góc nhìn khác về phân phối. Không nên kết luận app “tạo ra” giá trị đơn cao hơn từ sự khác biệt mô tả này: mẫu rất nhỏ, kênh có thể khác cơ cấu khách và không phải phân nhóm được phân bổ ngẫu nhiên.

Mean chung đúng là:

\[
\frac{4\times102{,}5+5\times270}{4+5}
=\frac{410+1.350}{9}
\approx195{,}56\ \text{nghìn VND}.
\]

Trung bình đơn giản của hai mean kênh **(102,5 + 270)/2 = 186,25 nghìn VND** là một đại lượng khác: trung bình giữa **hai kênh cùng trọng số**, không phải giữa **chín đơn**.

## 8. Thực hành Python/pandas: tính, kiểm tra và diễn giải

Đoạn mã này **tự chứa** và tái lập bộ dữ liệu chín đơn. Tất cả giá trị tiền trong DataFrame có đơn vị **nghìn VND**. Chỉ cần Python và pandas, không cần dữ liệu hoặc tệp ngoài.

~~~python
import pandas as pd
import numpy as np

orders = pd.DataFrame({
    "order_id": [
        "O01", "O02", "O03", "O04", "O05",
        "O06", "O07", "O08", "O09"
    ],
    "channel": [
        "web", "app", "web", "app", "web",
        "app", "web", "app", "app"
    ],
    "amount_kvnd": [80, 90, 90, 100, 110, 120, 130, 140, 900]
})

# Kiểm tra: một dòng trên mỗi đơn, tiền không thiếu và không âm.
assert len(orders) == 9
assert orders["order_id"].notna().all()
assert orders["order_id"].is_unique
assert orders["channel"].notna().all()
assert orders["amount_kvnd"].notna().all()
assert pd.api.types.is_numeric_dtype(orders["amount_kvnd"])
assert orders["amount_kvnd"].ge(0).all()

amount = orders["amount_kvnd"]
mean_value = amount.mean()
median_value = amount.median()
modes = amount.mode(dropna=True).tolist()

print("Số đơn:", len(amount))          # 9
print("Tổng tiền (nghìn VND):", amount.sum())  # 1760
print("Mean:", round(mean_value, 4))  # 195.5556
print("Median:", median_value)        # 110.0
print("Modes:", modes)                 # [90]

assert amount.sum() == 1760
assert np.isclose(mean_value, 1760 / 9)
assert median_value == 110
assert modes == [90]
~~~

### 8.1. Tại sao mode trả về một danh sách?

**pandas.Series.mode()** có thể trả **nhiều giá trị** cùng tần suất cao nhất. Trong bộ mẫu chỉ có 90 xuất hiện hai lần nên danh sách là [90]. Nếu mọi giá trị đều khác nhau, pandas có thể trả **tất cả** các giá trị, bởi chúng đồng hạng tần suất 1.

Nếu nghiệp vụ cần “giá trị phổ biến nổi bật”, ta có thể công bố quy tắc chỉ báo mode khi tần suất tối đa **ít nhất 2**, và giữ **tất cả giá trị đồng hạng**:

~~~python
def repeated_modes(series):
    counts = series.value_counts(dropna=True)
    if counts.empty or counts.max() < 2:
        return []
    return counts.index[counts == counts.max()].tolist()

assert repeated_modes(amount) == [90]
assert repeated_modes(pd.Series([10, 20, 30])) == []
assert set(repeated_modes(pd.Series([90, 90, 110, 110]))) == {90, 110}
~~~

Đây là **quy ước trình bày cho bài học**, không phải cách định nghĩa duy nhất của mode trong mọi phần mềm. Nếu không có mode nổi bật, nên nói rõ thay vì ngầm chọn một giá trị.

### 8.2. Thống kê các nhóm kênh

~~~python
by_channel = (
    orders.groupby("channel", as_index=False, dropna=False)
          .agg(
              order_count=("order_id", "nunique"),
              total_kvnd=("amount_kvnd", "sum"),
              mean_kvnd=("amount_kvnd", "mean"),
              median_kvnd=("amount_kvnd", "median")
          )
          .sort_values("channel")
)
print(by_channel)

assert by_channel["order_count"].sum() == 9
assert by_channel["total_kvnd"].sum() == 1760

weighted_mean = (
    by_channel["total_kvnd"].sum()
    / by_channel["order_count"].sum()
)
wrong_equal_group_mean = by_channel["mean_kvnd"].mean()

assert np.isclose(weighted_mean, 1760 / 9)
assert np.isclose(wrong_equal_group_mean, 186.25)
print("Mean đúng:", round(weighted_mean, 2))
print("Mean khi cho hai kênh cùng trọng số:", wrong_equal_group_mean)
~~~

Kết quả:

| channel | order_count | total_kvnd | mean_kvnd | median_kvnd |
| --- | ---: | ---: | ---: | ---: |
| app | 5 | 1.350 | 270,0 | 120 |
| web | 4 | 410 | 102,5 | 100 |

Nhớ rằng **nunique(order_id)** chỉ giải quyết phép đếm mã đơn phân biệt. Nếu bảng bị nhân bản giá trị đơn do JOIN, **mean_kvnd và total_kvnd vẫn sai** dù phép đếm nunique có thể không đổi.

### 8.3. Phân vị, IQR và trimmed mean

~~~python
q1 = amount.quantile(0.25)
q3 = amount.quantile(0.75)
iqr = q3 - q1
upper_fence = q3 + 1.5 * iqr
flagged = orders.loc[orders["amount_kvnd"] > upper_fence]

print(q1, q3, iqr, upper_fence)  # 90.0 130.0 40.0 190.0
print(flagged[["order_id", "amount_kvnd"]])  # O09, 900

# Minh họa cắt đúng một quan sát ở mỗi đầu (1/9 mỗi phía).
ordered = amount.sort_values().reset_index(drop=True)
trimmed_mean = ordered.iloc[1:-1].mean()
assert np.isclose(trimmed_mean, 780 / 7)

print("Trimmed mean:", round(trimmed_mean, 2))  # 111.43
~~~

Lệnh tìm ngoại lệ ở đây **chỉ gắn cờ xem xét**. Không sửa source hay xóa O09 chỉ vì nó vượt ngưỡng IQR. Tỷ lệ cắt ngọn được mô tả rõ là **một đơn mỗi phía**, thay vì mượn nhãn “10%” không khớp chính xác với chín quan sát.

### 8.4. Mode của dữ liệu phân loại

Ví dụ **độc lập** gồm chín sự kiện có nhãn kênh:

~~~python
touch_channels = pd.Series([
    "web", "app", "app", "app", "store",
    "web", "app", "web", "app"
])

frequency = touch_channels.value_counts()
print(frequency)
assert frequency.to_dict() == {"app": 5, "web": 3, "store": 1}
assert touch_channels.mode().tolist() == ["app"]
~~~

Mode là **app** trong bộ chín sự kiện này. Không gọi mean(touch_channels), vì các nhãn kênh không phải số đo định lượng có thể cộng rồi chia.

## 9. Thực hành R: mean, median và mode

**R** hỗ trợ mean() và median() cho dữ liệu số. Một điểm dễ nhầm: hàm **mode() trong base R** trả về **chế độ lưu trữ kiểu dữ liệu** (*storage mode*), **không phải mode thống kê** thường gặp nhất. Vì thế, muốn lấy yếu vị thống kê, cần lập bảng tần số.

### 9.1. Dữ liệu chín đơn trong R

~~~r
orders <- data.frame(
  order_id = sprintf("O%02d", 1:9),
  channel = c(
    "web", "app", "web", "app", "web",
    "app", "web", "app", "app"
  ),
  amount_kvnd = c(80, 90, 90, 100, 110, 120, 130, 140, 900),
  stringsAsFactors = FALSE
)

stopifnot(nrow(orders) == 9L)
stopifnot(!anyNA(orders$amount_kvnd))
stopifnot(!anyDuplicated(orders$order_id))

x <- orders$amount_kvnd
print(sum(x))      # 1760
print(mean(x))     # 195.5556...
print(median(x))   # 110
print(mode(x))     # Kiểu lưu trữ, KHÔNG phải yếu vị thống kê.
~~~

### 9.2. Tính mode thống kê với bảng tần số

~~~r
freq <- table(x)
print(freq)

statistical_modes <- function(values) {
  values <- values[!is.na(values)]
  if (length(values) == 0L) return(numeric(0))

  counts <- table(values)
  highest <- max(counts)
  if (highest < 2L) return(numeric(0))

  # Tập này là dữ liệu numeric, nên đổi nhãn table về số.
  as.numeric(names(counts)[counts == highest])
}

stopifnot(identical(statistical_modes(x), 90))
stopifnot(length(statistical_modes(c(10, 20, 30))) == 0L)
stopifnot(
  setequal(statistical_modes(c(90, 90, 110, 110)), c(90, 110))
)
~~~

Hàm minh họa trên dành cho **vector số**. Với mode của biến phân loại, nên giữ nhãn ký tự thay vì ép as.numeric. Ngoài ra, như ở phần pandas, quy ước “không có mode nổi bật nếu mọi giá trị chỉ xuất hiện một lần” được nêu rõ.

### 9.3. Trung bình từng nhóm và đối soát trọng số

~~~r
by_channel <- aggregate(
  amount_kvnd ~ channel,
  data = orders,
  FUN = function(z) c(
    n = length(z),
    total = sum(z),
    mean = mean(z),
    median = median(z)
  )
)
print(by_channel)

# Cách tính mean trực tiếp của 9 đơn vẫn đơn giản và rõ ràng nhất.
stopifnot(isTRUE(all.equal(mean(orders$amount_kvnd), 1760 / 9)))
~~~

Ở R, **mean(x, na.rm=TRUE)** và **median(x, na.rm=TRUE)** loại quan sát thiếu trước khi tính. Không dùng na.rm một cách máy móc: phải kiểm tra tại sao thiếu, tỷ lệ thiếu và việc loại chúng có gây sai lệch đại diện hay không.

## 10. Chọn thước đo trung tâm dựa trên dữ liệu và quyết định

### 10.1. Bảng quyết định

| Câu hỏi hoặc loại dữ liệu | Thước đo ưu tiên | Vì sao? | Nên đi kèm |
| --- | --- | --- | --- |
| **AOV, chi phí/đơn, số lượt trung bình/người** | **Mean** | Gắn trực tiếp với tổng chia số đơn vị; hữu ích khi lập ngân sách và dự báo tổng. | n, tổng, median, phân tán, ngoại lệ. |
| **Đơn điển hình khi phân phối lệch mạnh** | **Median** | Ít bị kéo bởi một số giá trị cực lớn/nhỏ. | Q1, Q3, IQR, mean, n. |
| **Giá trị số lặp nhiều nhất** | **Mode** | Cho biết giá trị thường gặp; có thể nhiều mode. | Bảng tần số, tỷ trọng; cách xử lý trường hợp hòa. |
| **Kênh, trạng thái, loại sản phẩm** | **Mode** hoặc tỷ lệ từng hạng mục | Mean/median không có ý nghĩa trên biến danh nghĩa. | Tần số và mẫu số. |
| **Mức đánh giá có thứ tự** | **Median hoặc mode** | Phản ánh thứ hạng/độ phổ biến mà không áp đặt khoảng cách bằng nhau. | Phân bố từng mức; cách định nghĩa thang đo. |
| **KPI tổng hợp từ các nhóm có n khác nhau** | **Mean có trọng số theo n** | Tránh cho nhóm nhỏ và lớn trọng số bằng nhau một cách vô ý. | n_g, tổng nhóm, phạm vi các nhóm. |
| **Phân phối có nhiều cụm khác biệt** | **Không dùng một số duy nhất** | Mean hoặc median có thể nằm giữa các cụm và không đại diện cho cụm nào. | Phân phối, mode theo nhóm, phân khúc nghiệp vụ. |
| **Dữ liệu có ngoại lệ cần rà soát** | Báo **mean và median**, có thể trimmed mean bổ sung | Cho thấy độ nhạy và giới hạn mô tả. | Quy tắc phát hiện, xác minh nguồn, ảnh hưởng tới KPI. |

### 10.2. Ba câu hỏi cần trả lời trước khi chọn

1. **Biến đo theo thang nào?** Biến định lượng (tiền, thời gian), thứ bậc (mức đánh giá) hay danh nghĩa (loại kênh)?
2. **Quần thể và grain là gì?** Tất cả đơn, khách đã mua, tất cả khách đủ điều kiện, hay ngày đủ dữ liệu? Mẫu số có bao gồm 0 không?
3. **Con số dùng để ra quyết định gì?** Lập kế hoạch tổng tiền, mô tả một trường hợp điển hình, xác định hạng mục phổ biến, hay kiểm tra tác động của ngoại lệ?

Nếu muốn **đo đóng góp doanh thu**, mean theo đơn có ý nghĩa. Nếu muốn **đặt mức chi tiêu điển hình cho phần lớn khách**, median và phân vị có thể phù hợp hơn. Nếu muốn **chọn nhãn kênh xuất hiện nhiều nhất**, mode hoặc bảng phân bố hạng mục mới trả lời đúng.

## 11. Các bẫy dữ liệu và diễn giải phổ biến

### 11.1. Giá trị thiếu khác số 0

Ví dụ một bảng có **chín giá trị hợp lệ** như trên và **một đơn thứ mười thiếu amount** vì lỗi nguồn. Pandas mean() thường **bỏ qua NaN**, nên vẫn chia tổng **1.760 cho 9**, không chia cho 10. Nếu bạn tự điền 0 cho dòng thiếu, mean trở thành:

\[
\frac{1.760}{10}=176\ \text{nghìn VND},
\]

nhưng mức này chỉ có ý nghĩa nếu **thực sự xác nhận đơn thứ mười có giá trị bằng 0**. Nếu chưa biết tiền, không được giả định 0 chỉ để dữ liệu không còn null.

Ngược lại, nếu phân tích **doanh thu trên mỗi người dùng đủ điều kiện** mà một người thực sự không mua trong kỳ, giá trị 0 cho người đó **có thể là hợp lệ và phải được tính** trong mẫu số người dùng. Đây là lý do **định nghĩa KPI quan trọng hơn công thức mean()**.

~~~python
with_missing = pd.concat([
    amount,
    pd.Series([np.nan])
], ignore_index=True)
assert len(with_missing) == 10
assert with_missing.notna().sum() == 9
assert np.isclose(with_missing.mean(), 1760 / 9)
assert np.isclose(with_missing.fillna(0).mean(), 1760 / 10)
~~~

### 11.2. Khóa trùng và nhân bản do JOIN

Nếu đơn O09 900 nghìn bị nhân thành hai dòng sau JOIN với các sự kiện liên quan, tổng tiền sai sẽ thành **2.660 nghìn VND** thay vì **1.760 nghìn VND**; số dòng thành 10. Mean trên 10 dòng khi đó là **266 nghìn VND**, không phải mean của chín đơn.

**COUNT DISTINCT order_id** có thể vẫn là 9, nhưng **SUM(amount)** và mean ở grain dòng JOIN đã sai. Không dùng **SUM DISTINCT(amount)** để khử trùng tiền, vì có nhiều đơn khác nhau cùng mức 90 nghìn trong dữ liệu mẫu. Cần giữ bảng **một dòng trên mỗi order_id** hoặc tổng hợp theo đúng grain và quy tắc nghiệp vụ.

### 11.3. Mean trên biến lệch mạnh và phân phối đa đỉnh

Khi mean lớn hơn median rất nhiều, có thể có **đuôi phải** hoặc một số giá trị lớn, nhưng cần xem bảng tần số và phân bố để xác nhận. Với hai nhóm khách mua giá rẻ và mua giá rất cao, mean chung có thể rơi vào khoảng rất ít đơn thực sự đạt tới. Khi ấy:

- Báo theo **phân khúc có định nghĩa ổn định**.
- Giữ **n, mean, median và phân vị** của từng nhóm.
- Không chỉ nhìn mode của dữ liệu số chính xác từng đồng; cân nhắc bảng tần suất theo các mức giá nghiệp vụ.

### 11.4. Tỷ lệ và trung bình các tỷ lệ

Ví dụ có nhóm A **2/10 chuyển đổi = 20%**, nhóm B **40/100 chuyển đổi = 40%**. Trung bình hai tỷ lệ là **30%**, nhưng tỷ lệ chuyển đổi toàn bộ là:

\[
\frac{2+40}{10+100}
=\frac{42}{110}\approx38{,}18\%.
\]

Lỗi ở đây cùng bản chất với trung bình mean nhóm: **mẫu số khác nhau**. Để gộp KPI tỷ lệ, cộng **tử số và mẫu số có cùng định nghĩa** trước, rồi chia. Không lấy mean của các phần trăm chỉ vì chúng cùng nằm trong một cột.

### 11.5. Thời điểm, kỳ báo cáo và dữ liệu chưa hoàn tất

Mean doanh thu/ngày sẽ sai nếu chỉ giữ **những ngày có đơn**, trong khi câu hỏi muốn doanh thu trung bình trên **mọi ngày của kỳ**, kể cả ngày không có đơn. Tương tự, một ngày chưa nạp đủ giao dịch có thể làm mean và median thấp giả.

Khi chia nhóm theo ngày hoặc tháng, cần thống nhất **múi giờ nghiệp vụ**, quy tắc đặt đơn/thanh toán và thời điểm chốt dữ liệu. Đừng để cùng một đơn xuất hiện ở hai kỳ chỉ vì nguồn cập nhật trạng thái và ngày khác nhau.

### 11.6. Cỡ mẫu, tính đại diện và suy luận thống kê

Chín đơn là một ví dụ minh họa, không đại diện cho mọi đơn trong một thị trường. Mean/median/mode của **mẫu được quan sát** không tự là các tham số chính xác của **quần thể**. Nếu muốn suy luận về quần thể hoặc so sánh chính sách, cần xem cách lấy mẫu, yếu tố gây nhiễu, độ bất định, mùa vụ và thiết kế kiểm định thích hợp.

**Mean khác nhau giữa hai kênh không chứng minh kênh gây ra sự khác biệt**. Trung bình là **mô tả**, không phải kết luận nhân quả.

## 12. Bài tập thực hành

Sử dụng bộ **chín đơn giả định** ở mục 2 cho các bài A–C. Những tình huống khác được nêu rõ là **độc lập**, không cộng thêm vào bộ chín đơn.

### Bài A — Tính ba thước đo

1. Tính tổng tiền và mean của chín đơn, trình bày cả nghìn VND và VND/đơn.
2. Xác định median, mode và giải thích vì sao chúng khác mean.
3. Nếu chỉ xét tám đơn không có O09, mean, median và mode bằng bao nhiêu? Việc loại O09 có phải quyết định phù hợp cho một KPI **AOV mọi đơn hợp lệ** không?
4. Tính phần trăm đóng góp của O09 vào tổng tiền. Con số đó nói lên điều gì và **không** nói lên điều gì?

### Bài B — Mode, đa yếu vị và thước đo phù hợp

1. Xác định mode của dãy **90, 90, 110, 110, 130**. Có nên chỉ trả một giá trị không?
2. Với **10, 20, 30** mỗi giá trị chỉ xuất hiện một lần, bạn sẽ mô tả mode ra sao theo quy ước bài học?
3. Một bộ sự kiện riêng có **app 5, web 3, store 1**. Thước đo nào diễn đạt kênh phổ biến nhất?
4. Muốn mô tả **giá trị đơn điển hình** của phân phối bị kéo mạnh bởi đơn rất lớn, bạn ưu tiên mean hay median? Vì sao nên báo cả hai?

### Bài C — Trung bình theo nhóm và dữ liệu thiếu

1. Tính số đơn, tổng giá trị, mean và median riêng cho web và app ở bộ chín đơn.
2. Tính mean toàn bộ bằng cách kết hợp **hai mean kênh có trọng số số đơn**. So sánh với trung bình đơn giản của hai mean.
3. Nếu có thêm một đơn **thiếu giá trị tiền** chưa xác minh, pandas mean mặc định chia cho 9 hay 10 quan sát? Khi điền 0 thì kết quả nào thay đổi?
4. Một dòng JOIN lặp lại O09 một lần: tổng và mean trên dòng JOIN sai thành bao nhiêu? Vì sao nunique(order_id) chưa đủ sửa lỗi?

### Bài D — Trung bình có trọng số (tình huống độc lập)

Nhóm A có **2 đơn**, mean **300 nghìn VND**; nhóm B có **8 đơn**, mean **100 nghìn VND**.

1. Tính tổng giá trị của từng nhóm và mean của cả 10 đơn.
2. Vì sao (300 + 100)/2 không phải mean theo đơn?
3. Khi nào trung bình hai mean theo **trọng số nhóm bằng nhau** lại là chỉ số được chủ động lựa chọn?

### Bài E — Tỷ lệ và lựa chọn mô tả

Tình huống độc lập: nhóm A có **2 chuyển đổi trên 10 cơ hội**, nhóm B có **40 chuyển đổi trên 100 cơ hội**.

1. Tính tỷ lệ từng nhóm và tỷ lệ gộp.
2. So sánh tỷ lệ gộp với trung bình đơn giản của hai tỷ lệ.
3. Nếu cần trình bày sự phân tán của chín giá trị đơn ban đầu, bạn sẽ bổ sung những con số nào ngoài mean và median?

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** Tổng **1.760 nghìn VND = 1.760.000 VND**. Mean **1.760/9 ≈ 195,56 nghìn VND/đơn ≈ 195.556 VND/đơn**; median **110 nghìn**, mode **90 nghìn** (xuất hiện hai lần). Nếu tạm bỏ O09, tám đơn còn tổng **860 nghìn**, mean **107,5 nghìn**, median **(100+110)/2 = 105 nghìn**, mode **90 nghìn**. Không bỏ một đơn hợp lệ khỏi AOV chỉ vì giá trị rất cao. O09 đóng góp **900/1760 ≈ 51,14% giá trị** nhưng chỉ **1/9 ≈ 11,11% số đơn**; điều này không chứng minh đơn bị sai hay khách khác có hành vi tương tự.

**Bài B:** Dãy 90, 90, 110, 110, 130 có **hai mode: 90 và 110**. Dãy 10, 20, 30 không có **mode nổi bật** theo quy ước bài học; một số hàm vẫn trả tất cả vì cùng tần số một lần. Với biến danh nghĩa kênh, mode là **app**. Với phân phối giá trị đơn lệch phải mạnh, median thường giúp mô tả đơn giữa phân phối; mean vẫn cần để mô tả tổng tiền chia số đơn và thấy ảnh hưởng của đơn lớn.

**Bài C:** web: **4 đơn, tổng 410 nghìn, mean 102,5 nghìn, median 100 nghìn**. app: **5 đơn, tổng 1.350 nghìn, mean 270 nghìn, median 120 nghìn**. Mean toàn bộ **(4 × 102,5 + 5 × 270)/9 = 1760/9 ≈ 195,56 nghìn**; trung bình hai mean nhóm **186,25 nghìn** không phải mean của chín đơn. Mean pandas mặc định bỏ tiền null và chia **9**; nếu tự điền 0 cho đơn thứ mười thì mean thành **176 nghìn**, chỉ đúng nếu tiền thực sự bằng 0. Nếu O09 bị JOIN lặp, tổng sai **2.660 nghìn**, mean trên mười dòng **266 nghìn**, trong khi số order_id duy nhất vẫn **9**.

**Bài D:** Nhóm A có tổng **600 nghìn**, nhóm B **800 nghìn**, toàn bộ **1.400 nghìn** trên **10 đơn**, mean **140 nghìn VND/đơn**. Trung bình hai mean đơn giản **200 nghìn** cho hai nhóm trọng số ngang nhau, không cho mười đơn trọng số ngang nhau. Nó chỉ đúng mục tiêu khi câu hỏi thật sự yêu cầu **một nhóm được tính một lá phiếu**, chẳng hạn trung bình các mức KPI riêng của nhóm, và cần công bố rõ.

**Bài E:** A = **2/10 = 20%**, B = **40/100 = 40%**. Tỷ lệ gộp **42/110 ≈ 38,18%**, không phải (20% + 40%)/2 = **30%**. Với chín đơn, nên bổ sung **n = 9, min = 80, Q1 = 90, Q3 = 130, max = 900 nghìn VND, IQR = 40 nghìn**, hoặc biểu đồ phân bố/bảng tần số. Có thể gắn cờ O09 để xác minh chứ không tự xóa.

</details>

## Ghi nhớ

- **Mean = tổng giá trị / số quan sát**, hữu ích cho KPI cộng gộp như AOV nhưng nhạy với giá trị cực trị.
- **Median = giá trị đứng giữa sau khi sắp xếp**, phù hợp mô tả mức ở giữa khi dữ liệu lệch mạnh; nó không thay thế tổng tiền.
- **Mode = giá trị/hạng mục phổ biến nhất**, đặc biệt hữu ích cho dữ liệu phân loại; có thể có nhiều mode hoặc không có mode nổi bật.
- **Trung bình của các mean nhóm thường phải có trọng số theo số quan sát** nếu muốn mean của toàn bộ đơn vị. Với tỷ lệ, cộng tử số/mẫu số rồi chia.
- **Kiểm tra grain, khóa trùng, null, số 0, ngoại lệ, mẫu số và mức độ hoàn tất dữ liệu** trước khi đưa thước đo trung tâm lên dashboard.
- **Không có thước đo tốt nhất cho mọi câu hỏi**: hãy công bố định nghĩa, đơn vị, số quan sát và phân bố đi kèm.

Trước khi báo một “giá trị trung bình”, hãy hỏi: **“Trung bình của đơn vị nào, trên tập nào, có đang bị một vài giá trị lớn hoặc nhóm ít quan sát chi phối không, và median/mode có kể một câu chuyện khác không?”**
