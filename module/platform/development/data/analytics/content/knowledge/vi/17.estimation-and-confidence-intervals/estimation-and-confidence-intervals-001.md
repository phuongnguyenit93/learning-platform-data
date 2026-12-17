# Ước lượng điểm cho trung bình, tỷ lệ và chênh lệch giữa nhóm

Trong **DATA_ANALYTICS**, một chỉ số như “chi tiêu bình quân của khách hàng” hoặc “tỷ lệ khách có đặt thuê thành công” thường được tính từ **mẫu quan sát**, trong khi câu hỏi kinh doanh lại hướng tới **một tổng thể lớn hơn**. Để biến dữ liệu mẫu thành câu trả lời có căn cứ, người phân tích cần xác định rõ đang ước lượng **đại lượng nào của tổng thể**, sử dụng công thức nào, dữ liệu được thu thập ra sao và kết quả có giới hạn gì.

Bài thuộc chương **Ước lượng và khoảng tin cậy** tập trung vào bước đầu: **ước lượng điểm (point estimation)** cho trung bình, tỷ lệ và chênh lệch giữa hai nhóm. Khoảng tin cậy, sai số chuẩn và kiểm định giả thuyết được giới thiệu ở mức định hướng để làm rõ rằng **một con số ước lượng chưa thể hiện độ bất định**; việc tính và đánh giá khoảng tin cậy đầy đủ cần xét thiết kế lấy mẫu và giả định tương ứng.

Trong lộ trình DATA_ANALYTICS, những ước lượng này là nền tảng để khám phá dữ liệu bằng Python hoặc R, mô tả phân khúc, phân tích thử nghiệm, xây giả thuyết, đánh giá dự báo và trình bày khuyến nghị. Tuy nhiên, **chênh lệch quan sát giữa hai kênh không tự chứng minh kênh nào gây ra kết quả tốt hơn**.

**Toàn bộ bộ dữ liệu, tên kênh, ID khách, tổng thể và số tiền trong bài là tình huống giả định**, không phải số liệu thực tế của một nền tảng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tổng thể đích**, **khung chọn mẫu**, **đơn vị quan sát**, **tham số tổng thể (estimand)** và **ước lượng từ mẫu (estimator/estimate)**.
2. Tính ước lượng điểm **trung bình** bằng trung bình mẫu và **tỷ lệ** bằng trung bình cờ 0/1 hoặc số thành công chia số đủ điều kiện.
3. Tính **chênh lệch trung bình**, **chênh lệch tỷ lệ theo điểm phần trăm** và **thay đổi tương đối** giữa hai nhóm theo đúng chiều so sánh.
4. Phân biệt **trung bình chi tiêu trên mọi khách** với **trung bình chỉ trên khách đã chuyển đổi**.
5. Phát hiện các lỗi từ **sai grain, sai mẫu số, dữ liệu thiếu, nhóm cỡ mẫu khác nhau hoặc nhóm không đại diện cho tổng thể**.
6. Kết hợp ước lượng từng nhóm thành ước lượng toàn bộ khi biết **quy mô các nhóm trong tổng thể**, và hiểu vì sao trung bình không trọng số các nhóm có thể sai.
7. Xây một notebook pandas tự chứa với các phép đối soát và kiểm tra độ nhạy cơ bản.
8. Trình bày ước lượng điểm như một kết quả **có điều kiện theo thiết kế lấy mẫu**, không phóng đại độ chính xác hay quan hệ nhân quả.

## 2. Ước lượng điểm thực chất là gì?

### 2.1. Tham số khác thống kê mẫu

Giả sử muốn biết **mức chi tiêu bình quân trong 30 ngày** của tất cả khách hàng đủ điều kiện trong một kỳ cố định.

- **Tham số tổng thể** \(\mu\) là mức bình quân thật của **toàn bộ khách trong tổng thể đích**, thường chưa quan sát trực tiếp được.
- **Ước lượng viên (estimator)** \(\bar X\) là **quy tắc tính** trung bình từ mẫu; nó là biến ngẫu nhiên trước khi lấy mẫu.
- **Giá trị ước lượng điểm (estimate)** \(\bar x\) là **con số nhận được** sau khi đưa mẫu đã quan sát vào công thức.

Với tỷ lệ, tham số tổng thể là \(p\); ước lượng viên thường là \(\hat p\). Khi dữ liệu được lấy từ nhiều nhóm, ta có thêm \(\mu_g\), \(p_g\) và **chênh lệch tham số** cần ước lượng giữa các nhóm.

**Ví dụ:** “400.000 VND/khách” có thể là ước lượng điểm của mức chi tiêu bình quân ở nhóm organic. Nó **không** có nghĩa đã biết chắc \(\mu_{\text{organic}}=400.000\) VND; mẫu khác có thể cho kết quả khác.

### 2.2. Phải viết estimand trước công thức

| Câu hỏi kinh doanh | Đại lượng đích | Đơn vị | Điều kiện phạm vi |
| --- | --- | --- | --- |
| Một khách organic chi tiêu bao nhiêu trong kỳ? | \(\mu_{\mathrm{organic}}\) | VND/khách | **Mọi khách đủ điều kiện**, gồm cả người chi tiêu 0 |
| Bao nhiêu phần khách organic có booking confirmed? | \(p_{\mathrm{organic}}\) | Tỷ lệ hoặc % khách | Một khách là một đơn vị, cờ 0/1 |
| Chi tiêu bình quân organic khác paid bao nhiêu? | \(\mu_{\mathrm{organic}}-\mu_{\mathrm{paid}}\) | VND/khách | Hai nhóm cùng cửa sổ, cùng định nghĩa |
| Tỷ lệ chuyển đổi organic cao hơn paid bao nhiêu? | \(p_{\mathrm{organic}}-p_{\mathrm{paid}}\) | Tỷ lệ hoặc **điểm phần trăm (pp)** | Tử số/mẫu số nhất quán |
| Khách **đã chuyển đổi** chi tiêu bình quân bao nhiêu? | \(E[Y\mid C=1,g]\) | VND/khách chuyển đổi | Chỉ khách có cờ `confirmed = 1` |
| Bình quân trên toàn bộ khách trong hai kênh? | \(\mu_{\mathrm{all}}\) | VND/khách | Cần tỷ trọng nhóm **trong tổng thể**, không chỉ tỷ trọng mẫu |

**Không có một “trung bình đúng nhất” cho mọi câu hỏi.** Trung bình chi tiêu tính trên **mọi khách** và trung bình chi tiêu **chỉ trên khách đã chuyển đổi** đều có thể đúng, nhưng chúng ước lượng **hai tham số khác nhau**.

### 2.3. Tối thiểu phải chốt những gì?

Trước khi viết Python/R, xác định:

1. **Tổng thể đích:** khách hàng nào đủ điều kiện, trong khoảng ngày nào?
2. **Grain:** một dòng đại diện cho **khách**, **booking** hay **phiên truy cập**?
3. **Biến đo:** số tiền chi tiêu, cờ chuyển đổi, thời gian xử lý, v.v.
4. **Định nghĩa 0/NA:** chi tiêu 0 thực sự khác chưa thu thập được chi tiêu.
5. **Cách lấy mẫu:** ngẫu nhiên, phân tầng, tự chọn hay dữ liệu thuận tiện?
6. **Nhóm so sánh:** organic/paid được phân loại như thế nào, có chồng lấp không?
7. **Mẫu số:** mọi khách đủ điều kiện, mọi phiên đủ điều kiện hay chỉ người chuyển đổi?
8. **Mốc so sánh:** lấy organic trừ paid, hay ngược lại? Nếu báo relative lift, nhóm nào là mốc?

Một công thức chính xác không bù được một sai lầm ở bước định nghĩa này.

## 3. Bộ dữ liệu xuyên suốt: hai nhóm khách hàng

**Tình huống giả định:** khảo sát/xác minh hành vi của **20 khách hàng** trong 30 ngày từ 01–30/11/2026. Mỗi khách được gắn duy nhất một **kênh thu hút** dựa trên quy tắc attribution đã chốt từ đầu kỳ; đây **không phải** nhóm được phân bổ ngẫu nhiên như trong thí nghiệm A/B.

Để có cơ sở suy rộng theo thiết kế trong bài, giả định **khách ở từng kênh được chọn ngẫu nhiên đơn giản không hoàn lại từ danh sách khách đủ điều kiện của chính kênh đó** (*SRSWOR theo từng kênh*), mọi khách được chọn đều đo được kết quả, không có bản ghi trùng, missing hoặc sai đơn vị. Đây là **giả định học thuật**; trong dữ liệu thực cần kiểm chứng, không mặc nhiên coi dữ liệu hành vi là mẫu ngẫu nhiên.

Mỗi dòng có hai biến outcome:

- `confirmed` = 1 nếu khách có **ít nhất một booking confirmed trong 30 ngày**, bằng 0 nếu không.
- `spend_30d_vnd` = tổng giá trị booking confirmed được quy cho khách trong kỳ, **đơn vị VND**. Với dữ liệu minh họa, khách không có booking confirmed có chi tiêu **0 VND** và không có miễn phí booking confirmed; do đó các dòng `confirmed = 1` đều có chi tiêu dương.

**Lưu ý nghiệp vụ:** trong nguồn thật, `confirmed` nên lấy từ trạng thái booking được xác minh, **không suy trực tiếp từ chi tiêu >0** vì có thể có voucher, booking miễn phí, hoàn tiền, điều chỉnh hoặc sai đồng bộ. Tổng giá trị booking confirmed cũng **không tự đồng nghĩa doanh thu kế toán hoặc tiền thực thu**.

### 3.1. Các quan sát mẫu

Bảng rút gọn dưới đây liệt kê chi tiêu theo từng khách, đơn vị **nghìn VND**:

| Kênh | ID khách | Chi tiêu 30 ngày (nghìn VND), theo đúng thứ tự ID |
| --- | --- | --- |
| Organic | O01–O08 | **0, 0, 200, 300, 400, 500, 600, 1.200** |
| Paid | P01–P12 | **0, 0, 0, 0, 100, 100, 200, 300, 400, 500, 500, 900** |

Cờ `confirmed` được ghi riêng và bằng 1 cho **O03–O08** (6 khách), **P05–P12** (8 khách), bằng 0 cho các ID còn lại. Dưới đây là bảng tổng kiểm tra bằng tay:

| Nhóm | Khách trong mẫu `n` | Có booking confirmed `c` | Tổng chi tiêu confirmed | Tổng số khách không chuyển đổi |
| --- | ---: | ---: | ---: | ---: |
| Organic | **8** | **6** | **3.200.000 VND** | 2 |
| Paid | **12** | **8** | **3.000.000 VND** | 4 |
| **Tổng mẫu** | **20** | **14** | **6.200.000 VND** | 6 |

Từ bảng này, ta sẽ tính trung bình, tỷ lệ và chênh lệch giữa nhóm. Cỡ mẫu nhỏ được chọn để người học có thể **kiểm tra bằng tay**; nó không nhằm chứng minh chênh lệch ổn định trong tổng thể.

## 4. Ước lượng điểm cho trung bình

### 4.1. Trung bình mẫu

Với \(n\) khách trong một nhóm và biến chi tiêu \(x_1,\ldots,x_n\), trung bình mẫu là:

\[
\boxed{\bar x=\frac{1}{n}\sum_{i=1}^{n}x_i}.
\]

Nếu chọn SRSWOR đúng từ tổng thể hữu hạn trong nhóm, không thiếu kết quả và dùng đúng định nghĩa, **trung bình mẫu là ước lượng không thiên lệch theo thiết kế** của trung bình tổng thể nhóm. Điều đó không có nghĩa giá trị của một mẫu nhất định phải bằng đúng trung bình tổng thể.

Đối với **mọi khách đủ điều kiện**, khách không có booking confirmed phải được giữ trong mẫu số với chi tiêu **0** theo định nghĩa ví dụ.

**Organic:**

\[
\bar x_O
=\frac{3.200.000}{8}
=\boxed{400.000\text{ VND/khách}}.
\]

**Paid:**

\[
\bar x_P
=\frac{3.000.000}{12}
=\boxed{250.000\text{ VND/khách}}.
\]

**Toàn bộ mẫu quan sát:**

\[
\bar x_{\text{sample}}
=\frac{6.200.000}{20}
=\boxed{310.000\text{ VND/khách}}.
\]

Câu “organic có trung bình 400.000 VND/khách” phải kèm **“trong mẫu, trên mọi khách đủ điều kiện của kênh, gồm người chi tiêu 0”**. Không gọi đây là mức chi tiêu bình quân của **booking** vì một khách có thể có nhiều booking.

### 4.2. Trung bình có điều kiện trên khách chuyển đổi

Nếu câu hỏi thay đổi thành **“mỗi khách đã có booking confirmed chi tiêu bao nhiêu?”**, mẫu số chuyển từ **mọi khách** sang **số khách confirmed**:

\[
\bar x_{g\mid C=1}
=\frac{\sum_{i:C_i=1}x_i}{\#\{i:C_i=1\}}.
\]

Trong ví dụ:

- Organic: \(3.200.000/6\approx\boxed{533.333\text{ VND/khách chuyển đổi}}\).
- Paid: \(3.000.000/8=\boxed{375.000\text{ VND/khách chuyển đổi}}\).

| KPI | Organic | Paid | Mẫu số mỗi nhóm |
| --- | ---: | ---: | --- |
| Trung bình chi tiêu **mọi khách** | 400.000 VND | 250.000 VND | **8 và 12** |
| Trung bình chi tiêu **chỉ khách confirmed** | ≈533.333 VND | 375.000 VND | **6 và 8** |

Hai dòng không được hoán đổi nhãn. Nếu dùng trung bình có điều kiện để dự báo chi tiêu trên **toàn bộ khách**, còn cần xác suất chuyển đổi:

\[
E[X\mid g]
=P(C=1\mid g)\,E[X\mid C=1,g]
\]

**trong điều kiện** chi tiêu bằng 0 với mọi khách `C=0` và định nghĩa của mẫu phù hợp. Trong ví dụ organic: \(0{,}75\times533.333{,}33=400.000\), paid: \((8/12)\times375.000=250.000\).

**Chú ý:** nếu booking miễn phí tạo ra `C=1` nhưng `X=0`, đẳng thức trên vẫn đúng nếu mọi `C=0` có `X=0`; không được thay `confirmed` bằng điều kiện `spend > 0`.

### 4.3. Trung bình nhạy với giá trị lớn

Khách O08 có chi tiêu **1.200.000 VND**, cao hơn nhiều khách còn lại. Giá trị này làm trung bình organic tăng. Ta có thể báo thêm **trung vị** để mô tả phân phối:

- Organic: trung vị của tám số đã sắp xếp là \((300.000+400.000)/2=\boxed{350.000}\) VND.
- Paid: trung vị của mười hai số là \((100.000+200.000)/2=\boxed{150.000}\) VND.

Trung bình và trung vị **ước lượng hai đặc trưng khác nhau**. Trung vị không tự “sửa” trung bình; nếu mục tiêu kinh doanh là tổng chi tiêu dự kiến trên mỗi khách, trung bình trên mọi khách thường trực tiếp hơn. Tuy nhiên, so trung bình với trung vị giúp phát hiện phân phối lệch và có thể dẫn tới phân tích độ nhạy.

## 5. Ước lượng điểm cho tỷ lệ

### 5.1. Tỷ lệ mẫu từ biến nhị phân

Gọi \(C_i\in\{0,1\}\) là cờ khách có booking confirmed, trong đó `1` là có, `0` là không. Với SRSWOR trong một nhóm:

\[
\boxed{\hat p=\frac{\sum_{i=1}^{n}C_i}{n}
=\bar C}.
\]

Tức là **trung bình mẫu của cờ 0/1 chính bằng tỷ lệ khách có chuyển đổi trong mẫu**.

**Organic:**

\[
\hat p_O=\frac{6}{8}=0{,}75
=\boxed{75{,}00\%}.
\]

**Paid:**

\[
\hat p_P=\frac{8}{12}=\frac23
\approx\boxed{66{,}67\%}.
\]

**Toàn bộ mẫu (chưa hiệu chỉnh quy mô nhóm tổng thể):**

\[
\hat p_{\mathrm{sample}}
=\frac{6+8}{8+12}
=\frac{14}{20}
=\boxed{70{,}00\%}.
\]

Các tỷ lệ theo nhóm là **ước lượng điểm của tỷ lệ khách trong nhóm tổng thể**, dưới giả định chọn mẫu đã nêu. Với mẫu 8 và 12 người, **độ bất định vẫn lớn**; không nên nhìn 75% và 66,67% rồi khẳng định organic có tỷ lệ chuyển đổi cao hơn một cách chắc chắn.

### 5.2. Đổi đơn vị và kiểm tra mẫu số

| Cách báo | Organic | Paid |
| --- | ---: | ---: |
| Tỷ lệ dạng thập phân | 0,75 | 0,6667 |
| Tỷ lệ dạng phần trăm | 75,00% | 66,67% |
| Số khách có chuyển đổi / đủ điều kiện | 6 / 8 | 8 / 12 |

Sự khác biệt giữa **đếm thành công** và **tỷ lệ thành công** rất quan trọng: paid có **8 khách chuyển đổi**, nhiều hơn organic **6 khách**, nhưng tỷ lệ paid **thấp hơn** vì mẫu paid lớn hơn.

**Sai lầm phổ biến:** lọc chỉ giữ những khách `confirmed=1` rồi lấy `mean(confirmed)` sẽ nhận **100%**, vì mẫu số đã bị thu nhỏ về đúng những người chuyển đổi.

### 5.3. Không lấy trung bình không trọng số hai tỷ lệ

Trung bình số học của 75% và 66,67% là:

\[
\frac{75\%+66{,}6667\%}{2}
\approx70{,}83\%.
\]

Nhưng **tỷ lệ trong toàn bộ mẫu 20 khách** bằng 70%, vì phải tính theo số khách mỗi nhóm:

\[
\hat p_{\text{sample}}
=\frac{8}{20}\times75\%
+\frac{12}{20}\times66{,}6667\%
=70\%.
\]

Trung bình không trọng số hai tỷ lệ chỉ tương ứng một mục tiêu khác: **trung bình của hai tỷ lệ nhóm khi coi hai nhóm có trọng số ngang nhau**, không phải tỷ lệ trên 20 khách mẫu. Nếu muốn suy rộng đến tổng thể có cơ cấu khác, cần biết thiết kế chọn mẫu và tỷ trọng **tổng thể đích** (phần 8).

## 6. Ước lượng chênh lệch giữa hai nhóm

Trước khi trừ, chọn **chiều so sánh và đơn vị**. Trong bài dùng:

\[
\text{Chênh lệch}=\text{Organic}-\text{Paid}.
\]

Đây là lựa chọn về **báo cáo**, không có nghĩa organic là nhóm can thiệp hay nhóm chuẩn nhân quả. Đổi chiều trừ sẽ đổi dấu chênh lệch.

### 6.1. Chênh lệch trung bình

Tham số muốn ước lượng:

\[
\Delta_\mu=\mu_O-\mu_P.
\]

Ước lượng điểm:

\[
\boxed{\widehat{\Delta}_{\mu}
=\bar x_O-\bar x_P}.
\]

Với dữ liệu mẫu:

\[
\widehat{\Delta}_{\mu}
=400.000-250.000
=\boxed{+150.000\text{ VND/khách}}.
\]

**Diễn giải đúng:** “Mức chi tiêu bình quân **trên mọi khách đủ điều kiện** trong mẫu organic cao hơn paid **150.000 VND/khách**.” Khi muốn suy rộng sang tổng thể mỗi kênh, phải thêm giả định về mẫu và độ bất định.

**Đừng nhầm tổng với trung bình:** tổng chi tiêu trong mẫu organic là 3,2 triệu, paid là 3 triệu, chênh **200.000 VND**, nhưng đó là chênh giữa **hai tổng mẫu có 8 và 12 người**, không phải ước lượng chênh trung bình 150.000 VND/khách.

### 6.2. Chênh lệch tỷ lệ theo điểm phần trăm

Tham số:

\[
\Delta_p=p_O-p_P.
\]

Ước lượng:

\[
\widehat{\Delta}_p
=\hat p_O-\hat p_P
=0{,}75-\frac23
=\frac1{12}
\approx0{,}08333.
\]

Diễn giải theo đơn vị tỷ lệ:

\[
\boxed{\widehat{\Delta}_p\approx+8{,}33
\text{ điểm phần trăm (pp)}}.
\]

**Chênh +8,33 pp không phải “tăng 8,33%”.** Nếu dùng paid làm baseline, thay đổi **tương đối của tỷ lệ** là:

\[
\frac{0{,}75-\frac23}{\frac23}
=\frac18
=\boxed{+12{,}50\%}.
\]

Do đó, câu có thể đúng về mô tả là: “Tỷ lệ khách chuyển đổi trong mẫu organic cao hơn paid **8,33 pp**, tương đương **12,50% tương đối so với tỷ lệ paid**.”

### 6.3. Chênh lệch trung bình có điều kiện

Nếu chỉ xét **khách confirmed**:

\[
\bar x_{O\mid C=1}-\bar x_{P\mid C=1}
\approx533.333{,}33-375.000
=\boxed{+158.333{,}33\text{ VND/khách confirmed}}.
\]

**Không thay thế** kết quả +150.000 VND/khách của toàn bộ khách bằng +158.333 VND/khách confirmed. Hai số có **mẫu số và estimand khác nhau**.

### 6.4. Không đánh đồng “khác nhau” với “do tác động”

Hai nhóm organic và paid có thể khác nhau về:

- loại khách hàng, khu vực, thiết bị, lịch sử đặt thuê;
- giá và loại tài sản mà họ xem;
- mùa vụ, thời gian chốt và khuyến mại;
- quy tắc attribution, độ mới dữ liệu và nguồn đo.

Vì vậy:

\[
\widehat\Delta_\mu\ne0
\quad\text{hoặc}\quad
\widehat\Delta_p\ne0
\]

**không chứng minh** kênh organic **gây ra** mức chi tiêu hay tỷ lệ cao hơn. Đây là **chênh lệch mô tả giữa hai tổng thể nhóm**, ước lượng từ mẫu. Nếu câu hỏi là tác động nhân quả của kênh, cần thiết kế thí nghiệm hoặc một chiến lược nhận diện nhân quả phù hợp.

## 7. Ước lượng điểm và độ bất định: hiểu giới hạn trước khi kết luận

### 7.1. Mẫu khác nhau có thể cho kết quả khác nhau

Giả định hai nhóm có phân phối chi tiêu và chuyển đổi ổn định trong cùng kỳ. Nếu rút một mẫu khách khác từ mỗi nhóm, trung bình và tỷ lệ mẫu nhìn chung **không giống** kết quả 400.000 VND/khách và 75% ở mẫu hiện tại.

Ước lượng điểm cho ta một **vị trí trung tâm ứng viên** cho tham số cần biết, không cung cấp tự động:

- độ chính xác của ước lượng;
- khoảng giá trị hợp lý của tham số;
- xác suất chênh lệch chỉ do dao động mẫu;
- mức độ thiên lệch do khung mẫu, không phản hồi hoặc sai đo lường;
- bằng chứng tác động nhân quả.

Những câu hỏi ấy cần thiết kế lấy mẫu, **sai số chuẩn, khoảng tin cậy và/hoặc kiểm định** thích hợp. Không thể nhận một khoảng tin cậy 95% hợp lệ chỉ bằng cách ghi “±5%” sau tỷ lệ 75%.

### 7.2. Điều kiện để trung bình mẫu/tỷ lệ mẫu đại diện theo thiết kế

Các ước lượng đơn giản trong bài phù hợp khi:

1. Mỗi khách trong **tổng thể nhóm** có xác suất được chọn bằng nhau theo SRSWOR.
2. Mỗi khách được ghi đúng **một lần**, biến outcome được đo đầy đủ.
3. Không có sai lệch nghiêm trọng do **không phản hồi** hoặc khung mẫu thiếu.
4. Cả hai kỳ/nhóm dùng **cùng định nghĩa** biến và phạm vi quan sát.
5. Nhóm so sánh có quy tắc phân loại ổn định.

**Nếu dữ liệu chỉ là những người chủ động phản hồi khảo sát**, trung bình của họ không mặc nhiên là ước lượng không thiên lệch cho mọi khách thuộc kênh. Một dữ liệu mẫu lớn nhưng bị chọn lệch có thể gây kết luận sai hơn một mẫu ngẫu nhiên nhỏ có chất lượng tốt.

### 7.3. Vì sao cỡ mẫu 8 và 12 phải được báo rõ?

Có 6/8 khách organic chuyển đổi và 8/12 khách paid chuyển đổi. Một khách đổi trạng thái 0→1 sẽ làm tỷ lệ organic nhảy **12,5 pp**, còn paid nhảy khoảng **8,33 pp**. Điều đó cho thấy tỷ lệ 75% và 66,67% **nhạy với ít quan sát**.

Điểm cần nhớ: **chênh +8,33 pp là số quan sát của mẫu**, không có nghĩa chênh lệch tổng thể chắc chắn dương. Không được quyết định tăng ngân sách hay thay đổi thuật toán chỉ từ hai tỷ lệ này.

### 7.4. Dẫn nhập đúng phạm vi về sai số chuẩn

Trong mô hình lấy mẫu độc lập đơn giản có giả định phù hợp, sai số chuẩn của trung bình mẫu thường liên hệ với \(s/\sqrt n\), trong đó \(s\) là **độ lệch chuẩn mẫu**, chứ không phải mức chi tiêu bình quân. Với SRSWOR từ tổng thể hữu hạn, phương sai còn cần xét **hệ số điều chỉnh tổng thể hữu hạn (FPC)**; với lấy mẫu phân tầng/cụm có thêm cấu trúc thiết kế.

Khi so **chênh lệch giữa hai nhóm**, độ bất định còn phụ thuộc vào phương sai trong **cả hai nhóm**, cỡ mẫu và sự độc lập/phụ thuộc giữa các quan sát. Bài này chưa tính khoảng tin cậy; các công thức ước lượng điểm không được dùng để tự gán **ý nghĩa thống kê**.

## 8. Khi hai nhóm có tỷ lệ lấy mẫu khác nhau: ước lượng chung cần trọng số

Đến đây, các ước lượng theo nhóm vẫn được tính với SRSWOR **bên trong mỗi nhóm**. Nhưng nếu muốn một con số đại diện cho **tất cả khách trong tổng thể**, phải biết **bao nhiêu khách thuộc mỗi nhóm trong tổng thể đích**.

Giả sử từ khung chọn mẫu đã được xác minh:

| Nhóm | Số khách **tổng thể** `Nₕ` | Số khách mẫu `nₕ` | Xác suất lấy mẫu `πₕ=nₕ/Nₕ` | Trọng số thiết kế `dₕ=Nₕ/nₕ` |
| --- | ---: | ---: | ---: | ---: |
| Organic | **800** | 8 | 1,00% | **100** |
| Paid | **400** | 12 | 3,00% | **33,3333…** |
| **Tổng** | **1.200** | **20** | Không có một xác suất chung | — |

Ở đây mẫu **không phản ánh đúng cơ cấu tổng thể**: organic chiếm **40% mẫu** nhưng **66,67% tổng thể**; paid chiếm **60% mẫu** nhưng **33,33% tổng thể**.

### 8.1. Ước lượng trung bình toàn tổng thể theo quy mô nhóm

Khi mỗi nhóm được lấy mẫu SRSWOR độc lập, **quy mô tổng thể nhóm đã biết chính xác**, một ước lượng điểm phù hợp là trung bình các ước lượng nhóm với trọng số **tỷ lệ tổng thể**:

\[
\widehat\mu_{\mathrm{all}}
=\sum_h\frac{N_h}{N}\bar x_h.
\]

Thay số:

\[
\widehat\mu_{\mathrm{all}}
=\frac{800}{1200}\times400.000
+\frac{400}{1200}\times250.000
=\boxed{350.000\text{ VND/khách}}.
\]

So với **310.000 VND/khách trong 20 người mẫu**, kết quả 350.000 VND/khách là ước lượng đã hiệu chỉnh theo **cơ cấu tổng thể 800/400**. Không nên nói một con số “đúng thật” và con số kia “sai toán học”: chúng trả lời **hai đích** khác nhau nếu mẫu không tự đại diện cơ cấu tổng thể.

Ước lượng tổng giá trị booking confirmed trong tổng thể từ mô hình này là:

\[
\widehat T_{\mathrm{all}}
=N\,\widehat\mu_{\mathrm{all}}
=1200\times350.000
=\boxed{420.000.000\text{ VND}}.
\]

**Đây là tổng được ước lượng**, không phải số tiền thực thu hay tổng đã kiểm đếm trong toàn bộ 1.200 khách. Kết quả còn phụ thuộc mẫu ngẫu nhiên, dữ liệu và các quy tắc đo.

### 8.2. Ước lượng tỷ lệ toàn tổng thể theo cơ cấu nhóm

\[
\widehat p_{\mathrm{all}}
=\sum_h\frac{N_h}{N}\hat p_h
=\frac{800}{1200}\times0{,}75
+\frac{400}{1200}\times\frac{8}{12}
=\frac{13}{18}
\approx\boxed{72{,}22\%}.
\]

Tỷ lệ trong **mẫu thô** là 70,00%, nhưng tỷ lệ **ước lượng cho tổng thể với cơ cấu 800/400** là 72,22%. Trọng số tăng ảnh hưởng của organic, kênh có tỷ lệ chuyển đổi trong mẫu cao hơn.

### 8.3. Tại sao phải có xác suất chọn mẫu thật?

Trọng số theo nhóm là:

\[
d_i=\frac{1}{\pi_i}=\frac{N_h}{n_h},
\quad i\in h,
\]

**chỉ dưới thiết kế chọn mẫu ngẫu nhiên đơn giản không hoàn lại bên trong mỗi nhóm như bài đã giả định**. Với lấy mẫu nhiều giai đoạn, PPS, cụm hoặc mẫu tiện lợi, công thức phù hợp có thể khác hoặc **xác suất chọn không biết**.

Không được tự tạo quy mô tổng thể 800/400 để “sửa” KPI theo hướng muốn có. Những con số benchmark phải đến từ nguồn đáng tin, cùng định nghĩa khách, cùng khoảng thời gian và có tổng nhất quán.

### 8.4. Đừng nhầm “cân bằng số khách giữa hai nhóm” với “đại diện tổng thể”

Có thể ai đó muốn cho organic và paid **mỗi nhóm 50% trọng số** để so hiệu quả tương đối của hai nhóm. Khi đó:

\[
\frac{\bar x_O+\bar x_P}{2}
=\frac{400.000+250.000}{2}
=325.000.
\]

Con số 325.000 VND/khách **không phải** trung bình mẫu 310.000, cũng **không phải** trung bình tổng thể 350.000. Nó trả lời câu hỏi giả định: “Nếu hai nhóm được cân bằng 50/50 thì trung bình của hai mức trung bình là bao nhiêu?”

Cần gắn nhãn rõ **equal-group average**, không sử dụng như KPI toàn tổng thể khi cơ cấu thực khác.

## 9. Thực hành pandas: tự tính và đối soát ước lượng điểm

Phần mã sau sử dụng **pandas** và **NumPy**, tự tạo đầy đủ dữ liệu giả định để chạy từ đầu trong notebook, không tải file hoặc truy cập API. Đây là **mã minh họa để người học thực hành**; bản thân bước soạn tài liệu không thực thi notebook hoặc chạy vòng kiểm định chuyên môn.

### Ô 1 — Tạo mẫu có một hàng trên mỗi khách

~~~python
import numpy as np
import pandas as pd

organic_spend = [
    0, 0, 200_000, 300_000,
    400_000, 500_000, 600_000, 1_200_000,
]
paid_spend = [
    0, 0, 0, 0, 100_000, 100_000,
    200_000, 300_000, 400_000, 500_000,
    500_000, 900_000,
]

organic_confirmed = [0, 0, 1, 1, 1, 1, 1, 1]
paid_confirmed = [
    0, 0, 0, 0, 1, 1,
    1, 1, 1, 1, 1, 1,
]

organic = pd.DataFrame({
    "customer_id": [f"O{i:02d}" for i in range(1, 9)],
    "channel": "organic",
    "confirmed": organic_confirmed,
    "spend_30d_vnd": organic_spend,
})

paid = pd.DataFrame({
    "customer_id": [f"P{i:02d}" for i in range(1, 13)],
    "channel": "paid",
    "confirmed": paid_confirmed,
    "spend_30d_vnd": paid_spend,
})

sample = pd.concat([organic, paid], ignore_index=True)

assert sample.shape == (20, 4)
assert sample["customer_id"].is_unique
assert not sample.isna().any().any()
assert sample["channel"].isin(["organic", "paid"]).all()
assert sample["confirmed"].isin([0, 1]).all()
assert sample["spend_30d_vnd"].ge(0).all()

# Đây là hợp đồng của dữ liệu MẪU NÀY, không phải
# quy tắc suy confirmed từ tiền trong hệ thống thực.
assert sample.loc[
    sample["confirmed"].eq(0), "spend_30d_vnd"
].eq(0).all()

assert sample["confirmed"].sum() == 14
assert sample["spend_30d_vnd"].sum() == 6_200_000
print(sample.to_string(index=False))
~~~

Với dữ liệu thực, người học cần thay `organic_confirmed`/`paid_confirmed` bằng cờ tính từ trạng thái booking có ID và timestamp đúng phạm vi. Nếu join session–booking hoặc customer–booking mà quên gộp về **một hàng/khách**, mẫu số có thể bị nhân lên.

### Ô 2 — Ước lượng trung bình và tỷ lệ theo nhóm

~~~python
by_channel = (
    sample.groupby("channel", as_index=False)
    .agg(
        n_customers=("customer_id", "nunique"),
        n_confirmed=("confirmed", "sum"),
        total_spend_vnd=("spend_30d_vnd", "sum"),
        mean_spend_vnd=("spend_30d_vnd", "mean"),
        median_spend_vnd=("spend_30d_vnd", "median"),
        conversion_rate=("confirmed", "mean"),
    )
    .set_index("channel")
    .reindex(["organic", "paid"])
)

print(by_channel)

assert by_channel["n_customers"].tolist() == [8, 12]
assert by_channel["n_confirmed"].tolist() == [6, 8]
assert by_channel["total_spend_vnd"].tolist() == [
    3_200_000, 3_000_000
]
np.testing.assert_allclose(
    by_channel["mean_spend_vnd"], [400_000, 250_000]
)
np.testing.assert_allclose(
    by_channel["median_spend_vnd"], [350_000, 150_000]
)
np.testing.assert_allclose(
    by_channel["conversion_rate"], [0.75, 8 / 12]
)
~~~

**Kết quả theo nhóm:**

| Chỉ số | Organic | Paid |
| --- | ---: | ---: |
| Số khách mẫu | 8 | 12 |
| Số khách confirmed | 6 | 8 |
| Tổng chi tiêu mẫu | 3.200.000 VND | 3.000.000 VND |
| Trung bình mọi khách | 400.000 VND | 250.000 VND |
| Trung vị mọi khách | 350.000 VND | 150.000 VND |
| Tỷ lệ khách confirmed | 75,00% | 66,67% |

### Ô 3 — Kiểm tra trung bình có điều kiện

~~~python
converted_only = (
    sample.loc[sample["confirmed"].eq(1)]
    .groupby("channel")["spend_30d_vnd"]
    .mean()
    .reindex(["organic", "paid"])
)

np.testing.assert_allclose(
    converted_only.to_numpy(),
    [3_200_000 / 6, 3_000_000 / 8],
)
assert len(converted_only) == 2

print(converted_only)
~~~

Đây là trung bình **trên nhóm khách confirmed**, không phải bình quân trên mọi khách. Nếu một nhóm không có khách confirmed, trung bình có điều kiện trên nhóm đó **không xác định**; đừng gán 0 rồi diễn giải như giá trị bình quân.

### Ô 4 — Ước lượng chênh lệch giữa hai nhóm

~~~python
org = by_channel.loc["organic"]
paid_group = by_channel.loc["paid"]

mean_difference_vnd = (
    org["mean_spend_vnd"] - paid_group["mean_spend_vnd"]
)

rate_difference = (
    org["conversion_rate"] - paid_group["conversion_rate"]
)
rate_difference_pp = 100 * rate_difference

# Relative lift của tỷ lệ, baseline = paid.
relative_rate_lift_pct = (
    100 * rate_difference / paid_group["conversion_rate"]
)

print(f"Mean difference: {mean_difference_vnd:,.0f} VND/customer")
print(f"Rate difference: {rate_difference_pp:+.2f} pp")
print(f"Relative rate lift vs paid: {relative_rate_lift_pct:+.2f}%")

assert np.isclose(mean_difference_vnd, 150_000)
assert np.isclose(rate_difference_pp, 100 / 12)
assert np.isclose(relative_rate_lift_pct, 12.5)
~~~

Kết quả kỳ vọng là **+150.000 VND/khách**, **+8,33 pp** và **+12,50% tương đối** của tỷ lệ (so với paid). Ba số có **đơn vị khác nhau**; không cộng chúng hoặc dùng thay thế cho nhau.

### Ô 5 — Đối soát ước lượng toàn bộ **mẫu** bằng đúng mẫu số

~~~python
sample_mean = sample["spend_30d_vnd"].mean()
sample_rate = sample["confirmed"].mean()

# Nhóm có 8 và 12 khách; trung bình nhóm phải dùng số mẫu làm trọng số
# nếu đích đang là 20 người trong mẫu.
weighted_by_sample_n_mean = np.average(
    by_channel["mean_spend_vnd"],
    weights=by_channel["n_customers"],
)
weighted_by_sample_n_rate = np.average(
    by_channel["conversion_rate"],
    weights=by_channel["n_customers"],
)

assert np.isclose(sample_mean, 310_000)
assert np.isclose(sample_rate, 0.70)
assert np.isclose(weighted_by_sample_n_mean, sample_mean)
assert np.isclose(weighted_by_sample_n_rate, sample_rate)

# Trung bình đơn giản của hai mức nhóm là estimand KHÁC.
assert np.isclose(
    by_channel["mean_spend_vnd"].mean(), 325_000
)
assert not np.isclose(
    by_channel["mean_spend_vnd"].mean(), sample_mean
)
assert not np.isclose(
    by_channel["conversion_rate"].mean(), sample_rate
)
~~~

### Ô 6 — Ước lượng toàn tổng thể khi biết quy mô nhóm

~~~python
population = pd.DataFrame({
    "channel": ["organic", "paid"],
    "population_N": [800, 400],
})

assert population["channel"].is_unique
assert population["population_N"].sum() == 1_200

projected = by_channel.reset_index().merge(
    population,
    on="channel",
    how="left",
    validate="one_to_one",
)

assert len(projected) == 2
assert projected["population_N"].notna().all()

N_total = int(projected["population_N"].sum())

overall_mean_estimate = np.average(
    projected["mean_spend_vnd"],
    weights=projected["population_N"],
)
overall_rate_estimate = np.average(
    projected["conversion_rate"],
    weights=projected["population_N"],
)
estimated_total_spend = N_total * overall_mean_estimate

np.testing.assert_allclose(
    [overall_mean_estimate, overall_rate_estimate],
    [350_000, 13 / 18],
)
assert np.isclose(estimated_total_spend, 420_000_000)

print(f"Overall estimated mean: {overall_mean_estimate:,.0f} VND")
print(f"Overall estimated rate: {overall_rate_estimate:.2%}")
print(f"Estimated total spend: {estimated_total_spend:,.0f} VND")
~~~

**Kết quả:** trung bình ước lượng toàn tổng thể **350.000 VND/khách**, tỷ lệ **72,22%**, tổng chi tiêu ước lượng **420.000.000 VND**. Số 800/400 là **quy mô tổng thể giả định đã biết**; trong bài toán thực tế phải xác minh nguồn benchmark trước khi sử dụng.

### Ô 7 — Cách nhìn tương đương bằng trọng số thiết kế

~~~python
# Với SRSWOR riêng trong từng nhóm:
# pi_h = n_h / N_h; d_h = 1 / pi_h = N_h / n_h.
projected["sampling_probability"] = (
    projected["n_customers"] / projected["population_N"]
)
projected["design_weight"] = (
    1.0 / projected["sampling_probability"]
)

np.testing.assert_allclose(
    projected["sampling_probability"].to_numpy(),
    [0.01, 0.03],
)
np.testing.assert_allclose(
    projected["design_weight"].to_numpy(),
    [100.0, 400 / 12],
)

sample_with_weight = sample.merge(
    projected[["channel", "design_weight"]],
    on="channel",
    how="left",
    validate="many_to_one",
)

assert len(sample_with_weight) == len(sample)
assert sample_with_weight["design_weight"].notna().all()

w = sample_with_weight["design_weight"].to_numpy(float)
y_spend = sample_with_weight["spend_30d_vnd"].to_numpy(float)
y_confirmed = sample_with_weight["confirmed"].to_numpy(float)

assert np.isclose(w.sum(), 1_200)
assert np.isclose(
    np.sum(w * y_spend), 420_000_000
)
assert np.isclose(
    np.sum(w * y_spend) / np.sum(w),
    overall_mean_estimate,
)
assert np.isclose(
    np.sum(w * y_confirmed) / np.sum(w),
    overall_rate_estimate,
)
~~~

Trọng số thiết kế ở đây phù hợp với thiết kế **SRSWOR phân tầng theo kênh** đã giả định. Nó không được suy rộng cho mẫu tự nguyện chỉ vì cách tính làm tổng trọng số bằng quy mô 1.200.

### Ô 8 — Kiểm tra độ nhạy với một quan sát chi tiêu lớn

~~~python
# KHÔNG sửa dữ liệu chính thức. Chỉ tạo kịch bản để hiểu độ nhạy.
without_o08 = sample.loc[
    sample["customer_id"].ne("O08")
].copy()

organic_without_o08 = (
    without_o08.loc[
        without_o08["channel"].eq("organic"),
        "spend_30d_vnd",
    ].mean()
)

paid_mean_unchanged = (
    sample.loc[
        sample["channel"].eq("paid"),
        "spend_30d_vnd",
    ].mean()
)

sensitivity_difference = (
    organic_without_o08 - paid_mean_unchanged
)

assert np.isclose(
    organic_without_o08, 2_000_000 / 7
)
assert np.isclose(paid_mean_unchanged, 250_000)
assert np.isclose(
    sensitivity_difference,
    2_000_000 / 7 - 250_000,
)

print(f"Full-sample mean difference: {mean_difference_vnd:,.0f}")
print(f"Without O08 difference: {sensitivity_difference:,.0f}")
~~~

Nếu loại O08, trung bình organic chỉ còn khoảng **285.714 VND/khách**; chênh organic − paid giảm còn khoảng **35.714 VND/khách**. **Đây là một kịch bản độ nhạy trên tập mẫu bị thay đổi**, không phải lý do mặc nhiên loại khách có chi tiêu lớn. Nếu O08 là quan sát hợp lệ, xóa họ sẽ đổi tổng thể mà ước lượng muốn mô tả và có nguy cơ tạo thiên lệch.

### Ô 9 — Một hàm kiểm tra để dùng lại

~~~python
def validate_customer_sample(frame):
    required = [
        "customer_id", "channel",
        "confirmed", "spend_30d_vnd",
    ]
    assert all(col in frame.columns for col in required)
    assert not frame[required].isna().any().any()
    assert frame["customer_id"].is_unique
    assert frame["channel"].isin(["organic", "paid"]).all()
    assert frame["confirmed"].isin([0, 1]).all()
    assert np.isfinite(
        frame["spend_30d_vnd"].to_numpy(dtype=float)
    ).all()
    assert frame["spend_30d_vnd"].ge(0).all()
    assert len(frame) > 0

validate_customer_sample(sample)
validate_customer_sample(sample_with_weight)

assert sample.groupby("channel").size().to_dict() == {
    "organic": 8,
    "paid": 12,
}
assert (
    sample.groupby("channel")["confirmed"].sum().to_dict()
    == {"organic": 6, "paid": 8}
)
assert (
    sample.groupby("channel")["spend_30d_vnd"].sum().to_dict()
    == {"organic": 3_200_000, "paid": 3_000_000}
)

print("PASS: grain, outcomes, counts and totals checked.")
~~~

**Giới hạn:** hàm kiểm tra cú pháp dữ liệu không biết liệu khách đã được chọn **ngẫu nhiên**, có người bị thiếu trong khung hoặc định nghĩa booking có thay đổi không. Chất lượng quy trình đo lường phải được kiểm chứng bên ngoài các `assert`.

## 10. Những sai lầm thường gặp khi ước lượng

| Sai lầm | Vì sao sai hoặc thiếu | Cách khắc phục |
| --- | --- | --- |
| Lấy tổng tiền / **số booking** rồi gọi bình quân trên **khách** | Booking và khách không cùng grain; một khách có thể nhiều booking | Gộp về khách trước, mẫu số là khách đủ điều kiện |
| Lọc chỉ khách confirmed rồi tính tỷ lệ chuyển đổi | Mẫu số chỉ còn người thành công, tỷ lệ thành 100% | Giữ mọi khách đủ điều kiện và dùng cờ 0/1 |
| Coi người chi tiêu 0 là dữ liệu thiếu | Tăng giả trung bình trên mọi khách | Phân biệt **0 thật** với `NA` chưa đo |
| Tự thay `NA` bằng 0 | Có thể làm giảm giả ước lượng | Điều tra missingness và quy tắc ghi nhận |
| Tính `mean()` trên cờ 0/1 có NA mà không kiểm tra | pandas thường bỏ NA, mẫu số thay đổi âm thầm | Báo số quan sát đầy đủ và lý do thiếu |
| Coi chênh tổng tiền mẫu là chênh trung bình | Hai nhóm có số khách khác nhau | So \(\bar x_O-\bar x_P\), có đơn vị VND/khách |
| Gọi +8,33 pp là +8,33% | Đánh đồng chênh tỷ lệ với relative lift | Báo pp và relative lift (+12,50% so với paid) riêng |
| Lấy trung bình không trọng số hai tỷ lệ | Nhóm có cỡ mẫu khác nhau | Cộng tử số/mẫu số hoặc dùng trọng số mục tiêu |
| Gọi mẫu gộp 20 khách là tổng thể 1.200 khách | Tỷ lệ lấy mẫu giữa hai kênh khác nhau | Dùng tổng thể chuẩn và thiết kế chọn mẫu khi suy rộng |
| Tự tạo trọng số từ giả định tiện tay | Trọng số không phản ánh xác suất chọn thật | Xác minh khung mẫu/thiết kế và benchmark |
| Gắn chênh quan sát thành nhân quả | Kênh là nhóm tự nhiên, không randomize | Thiết kế thử nghiệm hoặc phân tích nhân quả có giả định rõ |
| Không báo cỡ mẫu | 75% có thể chỉ là 6/8, độ bất định lớn | Báo **tử số/mẫu số** và phạm vi trước số % |
| Dùng khoảng tin cậy tùy ý “±5%” | Không dựa trên phương sai/thiết kế | Tính bất định bằng phương pháp phù hợp ở bước sau |
| Xóa outlier hợp lệ cho chênh đẹp hơn | Đổi estimand và có thể thiên lệch | Chẩn đoán và báo phân tích độ nhạy, giữ dữ liệu gốc |

## 11. Liên hệ với phân tích kinh doanh sâu hơn

### 11.1. Phân khúc

Khi phân tích organic/paid, cần biết từng nhóm có đủ đại diện hay không. Nếu chia thêm theo vùng, thiết bị, khách mới/cũ, một nhóm có thể chỉ còn 1–2 người và ước lượng tỷ lệ trở nên rất thiếu ổn định. Hãy báo **n** và tránh diễn giải các tỷ lệ cực đoan từ ô nhỏ như sự thật chắc chắn.

### 11.2. Kiểm định giả thuyết và khoảng tin cậy

Chênh lệch trung bình +150.000 VND/khách và chênh lệch tỷ lệ +8,33 pp là **ước lượng điểm**. Nếu mục tiêu là đánh giá liệu hai nhóm **có thực sự khác trong tổng thể**, còn cần phương sai, sai số chuẩn, khoảng tin cậy/kiểm định phù hợp với **lấy mẫu phân tầng, cỡ mẫu, phân phối chi tiêu và đơn vị độc lập**. Giá trị ước lượng dương chưa đủ để bác bỏ giả thuyết không có chênh lệch.

### 11.3. Phân tích thử nghiệm

Nếu một thí nghiệm thật phân nhóm ngẫu nhiên, phải phân biệt nhóm **được chỉ định treatment/control** với kênh thu hút tự nhiên. Khi phân tích, cần giữ đúng đơn vị randomization, nhóm phân bổ ban đầu và chính sách xử lý không tuân thủ/missingness; từ đó mới bàn tới **ước lượng tác động**. Không lấy trung bình organic trừ paid rồi gọi là ATE.

### 11.4. Dự báo và khuyến nghị

Nếu muốn dự báo giá trị booking từ một tập khách hàng mới, cần dự báo **quy mô khách đủ điều kiện**, **cơ cấu kênh**, tỷ lệ chuyển đổi và giá trị bình quân phù hợp. Không lấy một ước lượng 30 ngày duy nhất rồi mặc định ổn định cho mọi tháng. Chênh lệch nhóm có thể do mùa vụ, sản phẩm hoặc chất lượng lưu lượng; quyết định tăng chi phí paid cần thêm **chi phí thu hút, lợi nhuận, retention và điều kiện nhận diện tác động**.

### 11.5. Khi nào không nên gộp các nhóm?

Có tình huống mục tiêu chỉ là **so organic và paid với nhau**. Khi đó, **ước lượng nhóm và chênh lệch** là câu trả lời chính; không cần bịa một cơ cấu tổng thể để tính trung bình chung. Chỉ nên báo ước lượng toàn bộ 1.200 khách nếu tổng thể thật và trọng số thích hợp đã được xác lập.

## 12. Mẫu báo cáo ước lượng điểm cho người kinh doanh

Một báo cáo có thể trình bày:

> Trên **20 khách mẫu giả định** có dữ liệu đủ cho 01–30/11/2026, nhóm organic gồm **8 khách**, nhóm paid **12 khách**. Mức chi tiêu booking confirmed bình quân trên **mọi khách** là **400.000 VND/khách** ở organic và **250.000 VND/khách** ở paid, chênh **+150.000 VND/khách (organic − paid)**. Tỷ lệ khách có booking confirmed lần lượt là **6/8 = 75,00%** và **8/12 = 66,67%**, chênh **+8,33 pp**. Nếu áp dụng giả định **lấy mẫu ngẫu nhiên trong từng kênh** và tổng thể chuẩn có **800 khách organic, 400 khách paid**, ước lượng chung có hiệu chỉnh cơ cấu là **350.000 VND/khách** và **72,22%**. Những con số này **chỉ là ước lượng điểm**, chưa có khoảng tin cậy hoặc phân tích tác động nhân quả; cần kiểm tra thiết kế mẫu và độ bất định trước khi quyết định.

### Bảng kiểm trước khi gửi báo cáo

- [ ] Câu hỏi là **ước lượng trên toàn khách, chỉ khách chuyển đổi, theo kênh hay toàn tổng thể**?
- [ ] Biến outcome có định nghĩa, đơn vị, thời gian và điều kiện xử lý 0/NA rõ ràng?
- [ ] Một hàng có đúng **một khách**, khóa không trùng?
- [ ] Tử số/mẫu số cho tỷ lệ và trung bình đã được đối soát?
- [ ] Đã ghi **n**, số thành công và phân phối cơ bản của từng nhóm?
- [ ] Chiều chênh lệch **organic − paid** được chỉ rõ?
- [ ] Chênh tỷ lệ báo bằng **pp**, relative lift dùng **đúng baseline**?
- [ ] Nếu suy rộng từ mẫu sang tổng thể, có **thiết kế chọn mẫu và trọng số hợp lệ**?
- [ ] Không dùng tỷ trọng mẫu làm tỷ trọng tổng thể khi hai nhóm có tỷ lệ lấy mẫu khác nhau?
- [ ] Đã kiểm tra ảnh hưởng của dữ liệu thiếu, giá trị lớn và cỡ mẫu?
- [ ] Đã ghi rõ ước lượng điểm **chưa thể hiện độ bất định**?
- [ ] Không diễn giải chênh lệch giữa các kênh thành tác động nhân quả?

## 13. Bài tập tự thực hành

**Bài 1 — Nhận diện estimand.** Một bảng ghi chi tiêu của từng booking, trong khi quản lý hỏi “mức chi tiêu trên **khách đủ điều kiện**”. Cần đổi grain như thế nào? Những khách không booking trong kỳ có được loại khỏi mẫu số không?

**Bài 2 — Ước lượng trung bình.** Với tám khách organic chi tiêu (nghìn VND) là `0, 0, 200, 300, 400, 500, 600, 1200`, tính tổng, trung bình, trung vị. Với 12 khách paid có dãy giá trị ở phần 3, tính trung bình paid và chênh organic − paid.

**Bài 3 — Ước lượng tỷ lệ.** Organic có 6 khách confirmed trong 8 khách, paid có 8/12. Tính tỷ lệ mỗi nhóm, chênh **điểm phần trăm**, relative lift của organic so với paid và tỷ lệ trong toàn bộ **20 khách mẫu**.

**Bài 4 — Mẫu số có điều kiện.** Tính trung bình chi tiêu của **chỉ khách confirmed** ở hai kênh. Vì sao chênh của hai trung bình ấy khác chênh khi giữ mọi khách đủ điều kiện?

**Bài 5 — Trung bình nhóm và cơ cấu mẫu.** Tính \((400.000+250.000)/2\) và so với \(6.200.000/20\). Hai số khác nhau do đâu? Khi nào trung bình 50/50 của hai mức nhóm có ý nghĩa?

**Bài 6 — Suy rộng theo quy mô tổng thể.** Giả sử có 800 khách organic và 400 khách paid ở tổng thể, với thiết kế lấy mẫu ngẫu nhiên đúng trong mỗi kênh. Tính trọng số thiết kế từng nhóm, ước lượng trung bình chi tiêu toàn tổng thể, tỷ lệ khách confirmed toàn tổng thể và tổng giá trị chi tiêu ước lượng.

**Bài 7 — Điểm ước lượng và bất định.** Với tỷ lệ 6/8 và 8/12, có thể kết luận chắc chắn tổng thể organic có CVR cao hơn paid không? Cần bổ sung những thông tin và bước phân tích nào?

**Bài 8 — Nhạy cảm với quan sát lớn.** Nếu tạm bỏ khách O08 (chi tiêu 1,2 triệu VND) để làm kịch bản, trung bình organic và chênh organic − paid thay đổi thành bao nhiêu? Vì sao không được tự coi kết quả bỏ O08 là kết quả chính thức?

**Bài 9 — Dữ liệu thiếu.** Một khách paid không có số `spend_30d_vnd` vì mất log, khác với chi tiêu 0. Nếu `pandas.mean()` bỏ qua NA, mẫu số có thể đổi thế nào? Nếu tự `fillna(0)`, rủi ro gì xảy ra?

**Bài 10 — Chênh lệch và nhân quả.** Một quản lý kết luận “organic cao hơn paid 150.000 VND/khách; chuyển toàn bộ ngân sách sang organic”. Từ bài này có thể khẳng định điều gì và chưa thể khẳng định điều gì? Đề xuất thêm tối thiểu hai loại dữ liệu/bước kiểm chứng.

### Đáp án tự đối chiếu

1. **Bài 1:** Gộp dữ liệu booking thành **một hàng trên mỗi khách đủ điều kiện**, tính tổng chi tiêu theo khách và đối soát ID; khách không có booking confirmed vẫn có mặt với chi tiêu **0** nếu được xác minh không phát sinh, không tự biến thiếu dữ liệu thành 0.
2. **Bài 2:** Organic tổng **3.200.000 VND**, trung bình **400.000**, trung vị **350.000 VND**. Paid tổng **3.000.000 VND**, trung bình **250.000**. Chênh trung bình **+150.000 VND/khách**.
3. **Bài 3:** Organic **75%**, paid **66,67%**; chênh **+8,33 pp**; organic cao hơn tương đối **12,5%** so với paid; tỷ lệ 20 khách mẫu là **14/20=70%**.
4. **Bài 4:** Chỉ confirmed: organic **3.200.000/6≈533.333 VND**, paid **3.000.000/8=375.000 VND**, chênh khoảng **+158.333 VND/khách confirmed**. Đây là estimand khác mức trung bình trên mọi khách.
5. **Bài 5:** Trung bình hai mức nhóm **325.000 VND**; bình quân trong mẫu theo số khách là **310.000 VND**. Mẫu có 8 organic, 12 paid; chỉ dùng 50/50 nếu muốn một đại lượng **cân bằng hai nhóm** có chủ đích.
6. **Bài 6:** Trọng số organic \(800/8=100\), paid \(400/12=33{,}3333\ldots\). Trung bình toàn tổng thể ước lượng **350.000 VND/khách**, tỷ lệ **72,22%**, tổng chi tiêu **420.000.000 VND**.
7. **Bài 7:** **Chưa.** Cần xác minh SRS, không phản hồi, sai số đo, sự độc lập, phân phối chi tiêu, cỡ mẫu và tính sai số chuẩn/khoảng tin cậy hoặc kiểm định có tính đến thiết kế.
8. **Bài 8:** Organic còn 7 khách, tổng chi tiêu 2 triệu; trung bình khoảng **285.714 VND/khách**; chênh với paid 250.000 còn khoảng **+35.714 VND/khách**. Loại điểm hợp lệ sẽ đổi đối tượng suy luận và có thể gây thiên lệch.
9. **Bài 9:** `mean()` mặc định thường bỏ NA, làm số quan sát thực dùng tính trung bình giảm từ 12 còn 11 nếu một giá trị paid thiếu; `fillna(0)` có thể giảm giả mức bình quân nếu khách thực sự có chi tiêu. Phải phân biệt missing với zero, kiểm tra độ bao phủ.
10. **Bài 10:** Có thể nói **trong mẫu** trung bình organic cao hơn paid 150.000 VND/khách và dưới giả định lấy mẫu phù hợp đó là một ước lượng chênh tổng thể. Không suy ra nguyên nhân hoặc hiệu quả kinh tế. Cần chi phí thu hút, cơ cấu khách, giá trị dài hạn, độ bất định, dữ liệu chất lượng và thiết kế đánh giá tác động.

## Ghi nhớ

- **Ước lượng điểm** là con số tính từ mẫu để ước lượng **tham số tổng thể đã xác định**, không phải tham số chắc chắn.
- **Trung bình mẫu** dùng tổng giá trị chia số đơn vị đúng grain; **tỷ lệ mẫu** dùng số thành công chia số đủ điều kiện, hoặc trung bình cờ 0/1.
- **Trung bình trên mọi khách** khác **trung bình chỉ trên khách chuyển đổi** vì mẫu số và câu hỏi khác nhau.
- **Chênh trung bình** giữ đơn vị như VND/khách; **chênh tỷ lệ** nên báo bằng **điểm phần trăm**; relative lift phải nêu rõ baseline.
- **Trung bình gộp phải dùng trọng số đúng mục tiêu**: trọng số theo cỡ mẫu để mô tả mẫu; theo quy mô tổng thể/thiết kế để suy rộng tổng thể khi điều kiện cho phép.
- **Cỡ mẫu và chất lượng chọn mẫu quan trọng hơn vẻ chính xác của số thập phân**. Ước lượng điểm không tự chứa khoảng tin cậy hoặc thông tin về thiên lệch.
- **Chênh lệch giữa các nhóm tự nhiên không phải tác động nhân quả**. Muốn chuyển sang quyết định cần nghiên cứu bổ sung và đánh giá độ bất định.

Tư duy **“xác định tổng thể và grain → chọn estimand → tính ước lượng theo đúng mẫu số → đối soát nhóm và toàn bộ → xem độ nhạy và độ bất định → diễn giải giới hạn”** giúp người làm DATA_ANALYTICS dùng dữ liệu mẫu để đưa ra nhận định có thể kiểm chứng, trước khi bước sang khoảng tin cậy, kiểm định và các khuyến nghị kinh doanh.
