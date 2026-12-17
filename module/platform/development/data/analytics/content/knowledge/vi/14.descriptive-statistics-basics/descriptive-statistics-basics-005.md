# Weighted average và điều kiện dùng trọng số

> **Chương:** Thống kê mô tả cơ bản  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Trung bình có trọng số giải quyết câu hỏi gì?

Trong báo cáo kinh doanh, một con số được gọi là “trung bình” có thể đại diện cho những đối tượng rất khác nhau:

- **Mỗi đơn thuê có tiếng nói ngang nhau:** một đơn dài 1 ngày và một đơn dài 5 ngày được tính như nhau.
- **Mỗi ngày thuê có tiếng nói ngang nhau:** đơn dài 5 ngày đóng góp gấp năm lần đơn dài 1 ngày.
- **Mỗi người dùng có tiếng nói ngang nhau:** khách có 10 đơn không mặc nhiên nặng gấp 10 lần khách có 1 đơn.
- **Mỗi người trong dân số mục tiêu được đại diện đúng:** mẫu khảo sát có thể cần trọng số điều chỉnh xác suất được chọn.

**Trung bình có trọng số (weighted average, weighted mean)** là cách tổng hợp mà mức đóng góp của mỗi quan sát được quyết định bởi **trọng số**. Nó không tự “tốt hơn” trung bình cộng; hai phép tính thường trả lời **hai câu hỏi khác nhau**.

Ví dụ trong một nền tảng cho thuê, hỏi “**giá thuê bình quân mỗi ngày thuê**” có thể dẫn đến trọng số bằng **số ngày thuê**. Còn hỏi “**giá/ngày trung bình của một đơn thuê**” lại có thể dùng mỗi đơn một trọng số bằng nhau. Lựa chọn không đến từ tính năng của phần mềm, mà đến từ **đơn vị và mục tiêu đo lường**.

**Kết quả học tập:**

1. Viết, đọc và tính công thức trung bình có trọng số.
2. Xác định trọng số hợp lệ từ câu hỏi nghiệp vụ, thay vì chọn tùy tiện.
3. Phân biệt trung bình theo đơn, theo ngày, theo người, tỷ lệ gộp và trung bình các tỷ lệ.
4. Nhận diện trọng số bằng 0, âm, thiếu, quá lớn, trùng do JOIN hoặc sai đơn vị.
5. Tính đúng bằng Python/pandas, NumPy, R và SQL; đối soát được với dữ liệu gốc.
6. Diễn giải giới hạn của trung bình có trọng số khi phân khúc, kiểm định, khảo sát và đánh giá tác động.

## 2. Công thức, điều kiện tồn tại và cách hiểu

Cho `n` giá trị quan sát `x_1, x_2, ..., x_n` cùng các trọng số `w_1, w_2, ..., w_n`. Trung bình có trọng số được định nghĩa:

\[
\bar{x}_w = \frac{\sum_{i=1}^{n} w_i x_i}
                  {\sum_{i=1}^{n} w_i}.
\]

Để sử dụng như một **trung bình đại diện**, cần có:

- **Giá trị `x_i` và trọng số `w_i` cùng tham chiếu đúng một đơn vị quan sát**; nếu gộp sai grain thì không còn ý nghĩa dự kiến.
- **Trọng số hữu hạn, không âm:** `w_i \ge 0`. Trọng số 0 có thể loại quan sát khỏi tổng, nhưng phải có lý do.
- **Tổng trọng số dương và hữu hạn:** \(\sum_i w_i>0\).
- **Dữ liệu `x_i` có ý nghĩa với câu hỏi:** cùng thang đo, cùng đơn vị tiền hoặc tỷ lệ, cùng cửa sổ thời gian.
- **Giá trị/trọng số thiếu được xử lý theo một chính sách công khai**, không tự gán NA bằng 0.

Trung bình cộng thông thường là trường hợp đặc biệt khi **mọi `w_i=1`**:

\[
\bar{x} = \frac{x_1+\cdots+x_n}{n}.
\]

Ta cũng có thể chuẩn hóa trọng số:

\[
p_i=\frac{w_i}{\sum_j w_j},
\qquad
\sum_i p_i=1,\quad p_i\ge0,
\qquad
\bar{x}_w=\sum_i p_i x_i.
\]

Vì vậy, khi các trọng số **không âm**, \(\bar{x}_w\) nằm giữa **giá trị nhỏ nhất và lớn nhất của các quan sát có trọng số dương**. Nếu đầu ra nằm ngoài khoảng này, cần kiểm tra dấu trọng số, phép ghép, đơn vị hoặc lỗi tính toán.

### 2.1. Một số tính chất hữu ích

- **Nhân tất cả trọng số với cùng hằng số dương không đổi kết quả.** Dùng `w` hay `100w` cho cùng một tập sẽ có cùng weighted average.
- **Thêm quan sát có trọng số 0 không đổi giá trị weighted average**, nhưng số bản ghi và thống kê chất lượng nguồn vẫn có thể thay đổi.
- **Đổi tương quan giữa các trọng số sẽ đổi kết quả**, kể cả khi giá trị `x_i` không đổi.
- **Trọng số không cần cộng thành 1** nếu công thức đã chia cho \(\sum w_i\).
- **Không thể so sánh tùy tiện hai weighted mean** khi tập quan sát, định nghĩa trọng số hoặc khung dân số đại diện khác nhau.

**Điểm then chốt:** Weighted average là một **phép tính**; loại trọng số và quần thể mà nó đại diện là một **quyết định thống kê–nghiệp vụ**.

## 3. Ví dụ xuyên suốt: phí thuê bình quân trên mỗi ngày thuê

Tất cả mã đơn và số liệu sau là **dữ liệu giả định phục vụ học tập**, không phải dữ liệu thật của doanh nghiệp.

Giả sử các dòng dữ liệu đều là đơn **tạo trong tháng 6/2026, giờ Việt Nam**, thuộc cùng một snapshot. Nhóm phân tích muốn tính **phí thuê gộp bình quân trên mỗi ngày thuê đã hoàn tất**, không bao gồm tiền đặt cọc, thuế hay hoàn tiền kế toán.

**Quy ước nghiệp vụ:**

| Thành phần | Định nghĩa trong bài |
| --- | --- |
| Đơn vị dữ liệu nguồn | Một dòng/`order_id`; không có đơn trùng |
| Phạm vi KPI | `status=COMPLETED`, `is_test=False` đã xác minh |
| `rental_days` | Số ngày thuê được tính phí theo hợp đồng; phải dương |
| `rental_fee_vnd` | Tổng **phí thuê** của đơn theo VND; không gồm khoản ký quỹ |
| `daily_rate_vnd` | `rental_fee_vnd / rental_days`, đơn vị VND/ngày |
| Trọng số cho giá/ngày gộp | `rental_days`, vì mỗi ngày thuê là một đơn vị phơi bày (exposure) |
| Giá trị thiếu hoặc không hợp lệ | Cách ly khỏi phép tính tỷ lệ này và báo rõ số lượng |
| Kênh | `organic`, `paid`, `partner` để kiểm tra gộp nhóm |

### 3.1. Bộ dữ liệu gồm 13 đơn

| order_id | channel | status | is_test | rental_days | rental_fee_vnd |
| --- | --- | --- | --- | ---: | ---: |
| R101 | organic | COMPLETED | False | 1 | 120.000 |
| R102 | organic | COMPLETED | False | 3 | 300.000 |
| R103 | organic | COMPLETED | False | 2 | 180.000 |
| R104 | paid | COMPLETED | False | 4 | 320.000 |
| R105 | paid | COMPLETED | False | 1 | 150.000 |
| R106 | paid | COMPLETED | False | 5 | 400.000 |
| R107 | partner | COMPLETED | False | 2 | 220.000 |
| R108 | partner | COMPLETED | False | 2 | 140.000 |
| R109 | organic | **CANCELLED** | False | 2 | 200.000 |
| R110 | paid | COMPLETED | **True** | 3 | 900.000 |
| R111 | paid | COMPLETED | False | **NA** | 100.000 |
| R112 | organic | COMPLETED | False | **0** | 0 |
| R113 | partner | COMPLETED | False | 3 | **NA** |

Đây là một bộ ví dụ **độc lập**, không cộng dồn với các tình huống khác của những bài học khác.

**Trước khi tính:**

- Nguồn có **13** order_id duy nhất.
- Loại R109 vì **CANCELLED** và R110 vì **test**.
- Còn **11 đơn COMPLETED không phải test**.
- Có **3 đơn chưa đủ dữ liệu cho chỉ số VND/ngày**: R111 thiếu ngày thuê, R112 có ngày thuê bằng 0 và R113 thiếu phí thuê.
- **8 đơn R101–R108** đủ điều kiện tính giá/ngày gộp.

Dòng R112 có 0 ngày **không tự chứng minh đơn kinh doanh sai**: có thể là đơn thuê theo giờ hoặc lỗi ghi nhận. Nó chỉ **không phù hợp với mẫu số “ngày thuê dương” của metric này**, cho tới khi được xác minh.

### 3.2. Tính giá/ngày trên từng đơn đủ điều kiện

| order_id | channel | days = trọng số `w_i` | fee (VND) | daily_rate `x_i` (VND/ngày) |
| --- | --- | ---: | ---: | ---: |
| R101 | organic | 1 | 120.000 | 120.000 |
| R102 | organic | 3 | 300.000 | 100.000 |
| R103 | organic | 2 | 180.000 | 90.000 |
| R104 | paid | 4 | 320.000 | 80.000 |
| R105 | paid | 1 | 150.000 | 150.000 |
| R106 | paid | 5 | 400.000 | 80.000 |
| R107 | partner | 2 | 220.000 | 110.000 |
| R108 | partner | 2 | 140.000 | 70.000 |
| **Tổng** | | **20** | **1.830.000** | — |

Tất cả giá `daily_rate` trong bảng được xác định bằng **phí thực có chia ngày thuê thực có**, không phải một nhãn định giá trừu tượng.

## 4. Tính tay: cùng 8 đơn, hai câu hỏi cho hai đáp án

### 4.1. Câu hỏi A — Trung bình giá/ngày của **một đơn**

Nếu chọn **một đơn bất kỳ** trong 8 đơn đủ điều kiện và hỏi “đơn này có mức phí/ngày trung bình là bao nhiêu?”, ta gán **mỗi đơn trọng số bằng 1**:

\[
\begin{aligned}
\bar{x}_{\text{theo đơn}}
&=\frac{120.000+100.000+90.000+80.000
+150.000+80.000+110.000+70.000}{8}\\
&=\boxed{100.000\ \text{VND/ngày/đơn}}.
\end{aligned}
\]

Đây là **trung bình cộng của các đơn giá/ngày cấp đơn**. Một đơn dài 1 ngày và một đơn dài 5 ngày ảnh hưởng như nhau.

### 4.2. Câu hỏi B — Phí gộp bình quân trên **mỗi ngày thuê**

Nếu mỗi ngày thuê là một phần đóng góp ngang nhau, dùng `rental_days` làm trọng số:

\[
\begin{aligned}
\bar{x}_{\text{theo ngày}}
&=\frac{1(120.000)+3(100.000)+2(90.000)
+4(80.000)+1(150.000)+5(80.000)
+2(110.000)+2(70.000)}{20}\\
&=\frac{1.830.000}{20}
=\boxed{91.500\ \text{VND/ngày thuê}}.
\end{aligned}
\]

Có một đẳng thức hữu ích:

\[
\frac{\sum_i \text{days}_i
\left(\frac{\text{fee}_i}{\text{days}_i}\right)}
     {\sum_i \text{days}_i}
=\frac{\sum_i \text{fee}_i}
      {\sum_i \text{days}_i}.
\]

Nói cách khác, **weighted mean của giá/ngày với trọng số ngày thuê bằng đúng tổng phí chia tổng ngày**, nếu fee và days được định nghĩa nhất quán, days dương và dùng các quan sát tương ứng.

**Chênh lệch:** 100.000 so với 91.500 VND/ngày, tức **8.500 VND/ngày**, không phải do một công thức đúng và công thức kia sai. Câu hỏi và đơn vị đại diện **khác nhau**.

### 4.3. Một metric thứ ba: phí bình quân mỗi đơn

Nếu câu hỏi là “mỗi đơn hoàn tất tạo bao nhiêu phí thuê gộp?”, ta cần:

\[
\text{phí bình quân/đơn}
=\frac{1.830.000}{8}
=\boxed{228.750\ \text{VND/đơn}}.
\]

Đây **không phải** phí/ngày. Nói `228.750 VND/ngày` sẽ sai đơn vị. Kiểm tra thứ nguyên đơn giản thường phát hiện ngay chọn sai mẫu số hoặc nhân trọng số hai lần.

## 5. Khi nào dùng trọng số nào? Bắt đầu từ đối tượng muốn đại diện

Trọng số không phải “điều chỉnh cho con số đẹp”. Nó phải gắn với **đơn vị mục tiêu của câu hỏi**.

| Câu hỏi | Đơn vị mục tiêu | Giá trị `x_i` | Trọng số có lý do |
| --- | --- | --- | --- |
| Giá/ngày **trung bình theo đơn** | Một đơn | Phí/ngày của đơn | 1 trên mỗi đơn |
| Phí gộp/ngày thuê toàn hệ thống | Một ngày thuê | Phí/ngày của đơn | Số ngày thuê của đơn |
| Điểm hài lòng trung bình của **mỗi người** | Một người | Điểm người đó | 1 trên mỗi người hợp lệ |
| Điểm trung bình trên **mọi lượt đánh giá** | Một lượt đánh giá | Điểm lượt đánh giá | 1 trên mỗi lượt; cần xử lý nhiều lượt/người |
| Tỷ lệ chuyển đổi toàn hệ thống từ tỷ lệ theo kênh | Một cơ hội hợp lệ | Tỷ lệ kênh | Số cơ hội hợp lệ của kênh |
| Giá bình quân theo khối lượng sản phẩm | Một đơn vị sản phẩm | Giá/đơn vị | Số lượng thực bán |
| Giá trị trung bình của dân số từ mẫu xác suất | Một đơn vị thuộc quần thể mục tiêu | Kết quả khảo sát | Trọng số thiết kế/hiệu chỉnh đã có cơ sở |
| Thời gian đáp ứng bình quân theo thời lượng quan sát | Một đơn vị thời gian | Mức đo ở khoảng thời gian | Độ dài khoảng quan sát, nếu định nghĩa yêu cầu |

Trong mọi dòng, **trọng số phải tương ứng đúng đơn vị mục tiêu**. Ví dụ, nếu một khách đặt 20 đơn, lấy 20 đơn và cho mỗi đơn trọng số 1 sẽ đo **theo đơn**, không đo **theo người**.

### Câu hỏi kiểm tra trước khi chọn trọng số

1. **Ai/cái gì cần có tiếng nói ngang nhau?** Đơn, ngày, người, lượt truy cập hay đồng tiền?
2. **`x_i` là giá trị đo trực tiếp hay một tỷ số đã chia mẫu số?**
3. **`w_i` đo exposure/tần suất thực hay chỉ là điểm ưu tiên chủ quan?**
4. **Mỗi đơn vị có thể xuất hiện nhiều lần không?** Nếu có, làm sao khôi phục đúng grain?
5. **Đơn vị, trạng thái, kỳ thời gian, nhóm được chốt cùng một cách không?**
6. **Thiếu `x_i` hoặc `w_i` có nghĩa gì và ảnh hưởng nhóm nào?**
7. **Có nhóm với trọng số tổng bằng 0 hoặc trọng số cực lớn không?**

Nếu chưa trả lời được, **chưa nên tính weighted mean để đưa ra quyết định**.

## 6. Phân loại các loại trọng số: không được dùng lẫn

### 6.1. Frequency weights — trọng số tần suất

Một dòng có thể đại diện cho **n đơn vị giống nhau**, ví dụ các mức điểm hài lòng đã được đếm trước:

| Điểm | Số người trả lời |
| --- | ---: |
| 3 | 2 |
| 4 | 5 |
| 5 | 3 |

Trung bình điểm là:

\[
\frac{3(2)+4(5)+5(3)}{2+5+3}
=\frac{41}{10}=\boxed{4{,}1}.
\]

Trọng số là **số lượt/người thực được gộp trong bảng**, tương đương mở rộng thành 10 giá trị nếu các bản ghi độc lập và không có điểm bị đếm trùng. Nhưng điểm trung bình của **người** chỉ được suy ra đúng nếu một người đóng góp theo chính sách đã xác nhận.

### 6.2. Exposure weights — trọng số mức phơi bày

Ngày thuê, giờ vận hành, số lượt truy cập đủ điều kiện hoặc số sản phẩm bán là những exposure có thể dùng để gộp **tỷ lệ/đơn giá**.

Ví dụ trọng số `rental_days` ở bộ dữ liệu chính giúp đo **phí trên một ngày thuê**, còn trọng số **số lượt truy cập** giúp gộp **tỷ lệ chuyển đổi** theo kênh khi các nhóm rời nhau và định nghĩa cơ hội thống nhất.

Không chọn exposure chỉ vì nó có tương quan với giá trị `x_i`: lý do phải là **đơn vị của estimand**.

### 6.3. Survey/design weights — trọng số khảo sát

Trong khảo sát xác suất, một người có xác suất được chọn \(\pi_i\) khác nhau có thể được gán **trọng số thiết kế** tỉ lệ với \(1/\pi_i\). Trọng số sau đó có thể được hiệu chỉnh nonresponse hoặc calibration theo thiết kế.

**Không tự suy rằng một khảo sát tự nguyện sẽ đại diện cho tất cả người dùng chỉ bằng cách gán vài hệ số chủ quan.** Sự tự chọn tham gia và thiếu dữ liệu có thể làm sai lệch không thể sửa nếu thiếu thông tin liên quan.

Trọng số khảo sát được dùng để ước lượng **đặc trưng quần thể**, còn phương pháp **sai số chuẩn/khoảng tin cậy** phải xét thiết kế lấy mẫu, phân tầng, cụm và trọng số; không lấy công thức iid của trung bình cộng một cách máy móc.

### 6.4. Precision/inverse-variance weights — trọng số theo độ chính xác

Khi tổng hợp các ước lượng độc lập \(x_i\) có phương sai ước lượng \(s_i^2\), trong những điều kiện phù hợp có thể dùng \(w_i=1/s_i^2\). Ước lượng chính xác hơn nhận trọng số lớn hơn.

Tuy nhiên, điều này **khác** trung bình theo tần suất, khác trọng số khảo sát và khác ngày thuê. Với các ước lượng **tương quan** hoặc có khác biệt hệ thống giữa nhóm, cách tổng hợp/ước lượng phương sai cần mô hình phù hợp; không đơn giản áp dụng \(1/s_i^2\) cho bất kỳ dữ liệu nào.

### 6.5. Importance, recency và propensity weights

- **Điểm quan trọng do chuyên gia gán:** tạo *chỉ số tổng hợp theo ưu tiên*, không nhất thiết là một trung bình đại diện cho dân số thực.
- **Trọng số giảm theo thời gian:** có thể chủ ý ưu tiên quan sát mới trong dự báo hoặc chỉ số động. Nó đổi **đối tượng thời gian được đại diện**; không còn là trung bình của mọi kỳ ngang nhau.
- **Inverse propensity weights:** trong đánh giá can thiệp, trọng số dựa trên xác suất nhận xử lý có thể hỗ trợ điều chỉnh khác biệt đã quan sát dưới các giả định như **không có nhiễu chưa đo, mô hình phù hợp và positivity/overlap**. Không thể gọi kết quả là nhân quả chỉ vì đã gán trọng số.

**Không trộn các loại trọng số** mà không có mô hình rõ ràng. Nhân `rental_days` với một “hệ số quan trọng marketing” sẽ tạo metric mới có trọng số lai; muốn dùng phải định nghĩa và biện hộ, không còn là phí gộp/ngày thuê thực.

## 7. Tỷ lệ tổng thể là weighted average của tỷ lệ theo nhóm

Một câu hỏi khác thường gặp: tỷ lệ chuyển đổi gộp của nhiều kênh có thể tính bằng trung bình tỷ lệ chuyển đổi từng kênh không?

**Ví dụ độc lập**, không cộng vào bộ đơn thuê ở mục 3:

| Kênh | Cơ hội hợp lệ | Chuyển đổi | Tỷ lệ kênh |
| --- | ---: | ---: | ---: |
| organic | 20 | 8 | 40% |
| paid | 80 | 16 | 20% |
| partner | 10 | 5 | 50% |
| **Tổng** | **110** | **29** | — |

Nếu lấy trung bình cộng ba tỷ lệ:

\[
\frac{40\%+20\%+50\%}{3}=36{,}67\%.
\]

Giá trị đó trả lời: “**Tỷ lệ của một kênh được chọn ngẫu nhiên, mỗi kênh có trọng số như nhau**”. Nó **không** phải tỷ lệ chuyển đổi của mọi cơ hội trên toàn hệ thống.

Tỷ lệ chuyển đổi gộp là:

\[
\frac{8+16+5}{20+80+10}
=\frac{29}{110}
\approx\boxed{26{,}36\%}.
\]

Có thể viết thành trung bình có trọng số của tỷ lệ từng kênh:

\[
\frac{20(40\%)+80(20\%)+10(50\%)}{110}
=\frac{29}{110}.
\]

Trọng số là **số cơ hội trong mẫu số** của mỗi kênh, không phải tổng doanh thu kênh hay số người phụ trách kênh.

**Điều kiện quan trọng:** các nhóm phải phân chia đúng quần thể, tử số và mẫu số có **định nghĩa nhất quán**, các nhóm không bị đếm lặp, tỷ lệ là \(a_g/n_g\) với \(n_g>0\). Nếu cùng một cơ hội được gán cả organic và paid, tổng 110 có thể đếm trùng; khi đó cần quy tắc phân bổ hoặc quay về dữ liệu đơn vị gốc.

## 8. Tổng hợp nhiều tầng: vì sao không lấy trung bình đơn giản của các trung bình nhóm?

Với bộ 8 đơn thuê ở mục 3, ta có:

| Kênh | Số đơn | Số ngày thuê | Phí gộp (VND) | Phí/ngày của nhóm |
| --- | ---: | ---: | ---: | ---: |
| organic | 3 | 6 | 600.000 | **100.000** |
| paid | 3 | 10 | 870.000 | **87.000** |
| partner | 2 | 4 | 360.000 | **90.000** |
| **Toàn bộ** | **8** | **20** | **1.830.000** | **91.500** |

Trung bình cộng của **ba phí/ngày theo kênh**:

\[
\frac{100.000+87.000+90.000}{3}
=92.333{,}33\ \text{VND/ngày}.
\]

Nó coi mỗi **kênh** có tiếng nói ngang nhau, bất kể kênh organic có 6 ngày và paid có 10 ngày. Nó không phải phí/ngày trên tất cả lượt thuê.

Muốn trở lại metric toàn hệ thống, dùng **số ngày thuê theo kênh** làm trọng số:

\[
\frac{6(100.000)+10(87.000)+4(90.000)}{6+10+4}
=\boxed{91.500\ \text{VND/ngày}}.
\]

Đây là một tính chất rất hữu ích trong pipeline phân tích:

\[
\text{weighted mean toàn bộ}
=\frac{\sum_g W_g\bar{x}_{w,g}}{\sum_g W_g}
\]

với \(W_g\) là **tổng trọng số nhóm**, miễn là các nhóm tách rời và không mất bản ghi. **Không cần dữ liệu vi mô** để gộp lại nếu có đủ **tổng phí và tổng ngày** đúng định nghĩa.

### 8.1. Quy tắc “giữ tử số và mẫu số”

Thay vì chỉ lưu `rate_per_day`, bảng tổng hợp nên có tối thiểu:

~~~text
channel
num_orders
sum_rental_days
sum_rental_fee_vnd
rate_per_day_vnd = sum_rental_fee_vnd / sum_rental_days
~~~

Tỷ lệ được tính **sau khi cộng tử số/mẫu số**, tránh trung bình của các trung bình mà quên trọng số.

Với một metric tỷ lệ, nên lưu `successes` và `eligible_exposures`; với đơn giá, lưu `fee_vnd` và `rental_days`. Nếu chỉ giữ phần trăm đã làm tròn, rất khó đối soát hoặc gộp đúng ở tầng báo cáo khác.

## 9. Trọng số làm thay đổi kết quả khi cơ cấu nhóm thay đổi

Trung bình toàn bộ có thể tăng dù **mỗi nhóm riêng lẻ đều giảm**, nếu cơ cấu trọng số chuyển sang nhóm vốn có mức cao hơn. Đây là một dạng hiệu ứng trộn nhóm thường được gọi là **Simpson's paradox** trong so sánh tổng hợp.

**Minh họa độc lập**, không dùng dữ liệu của mục 3:

| Kỳ | Phí/ngày organic | Ngày organic | Phí/ngày paid | Ngày paid | Phí/ngày gộp |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 100.000 | 10 | 80.000 | 10 | **90.000** |
| B | **98.000** | **90** | **78.000** | 10 | **96.000** |

Tại kỳ B, **cả organic và paid đều giảm 2.000 VND/ngày** so với A. Nhưng:

\[
\text{A}=\frac{10(100.000)+10(80.000)}{20}
=90.000,
\]

\[
\text{B}=\frac{90(98.000)+10(78.000)}{100}
=96.000.
\]

Phí/ngày gộp **tăng 6.000** vì cơ cấu dịch chuyển từ **50% ngày organic** sang **90% ngày organic**, kênh có mức phí/ngày cao hơn.

**Bài học:** trước khi nói một KPI bình quân “cải thiện” hoặc “xấu đi”, hãy kiểm tra **thay đổi bên trong từng nhóm** và **thay đổi trọng số/cơ cấu**. Một sự gia tăng của weighted mean không tự chứng minh giá từng nhóm tăng hay một chiến dịch gây tác động.

Khi cần so sánh “giữ nguyên cơ cấu”, có thể dùng **trọng số chuẩn cố định** từ một kỳ gốc. Nhưng đây là một metric **chuẩn hóa cơ cấu** mới: phải công bố trọng số gốc, lý do chọn và diễn giải khác với metric thực tế kỳ hiện tại.

## 10. Các điều kiện dữ liệu: trọng số 0, âm, thiếu và không hữu hạn

### 10.1. Trọng số bằng 0

Một quan sát có `w=0` không tác động tới tử số hoặc mẫu số weighted mean. Nó **không gây lỗi nếu tổng trọng số toàn bộ vẫn dương**.

Trong bộ dữ liệu chính, R112 có `rental_days=0`. Ta không thể tính `fee/days` cho riêng đơn ấy. Cho R112 vào bảng “ngày thuê hợp lệ” rồi chia sẽ tạo `0/0` không xác định. Cần báo riêng thay vì lặng lẽ loại trước mọi kiểm tra.

Một tập toàn trọng số 0 cho \(\sum w=0\) và weighted mean **không xác định**, không được gán bằng 0.

### 10.2. Trọng số âm

Trọng số âm **không phù hợp với ý nghĩa trung bình đại diện thông thường**: kết quả có thể nằm ngoài khoảng giá trị quan sát và không thể hiểu là tỷ trọng exposure. Giá trị tiền có thể âm do hoàn tiền, nhưng **không vì thế biến số ngày thuê hoặc số đơn thành trọng số âm**.

Nếu đang tính **biên lợi nhuận** hoặc tổng doanh thu ròng, giá trị `x` hoặc tử số có thể âm tùy định nghĩa; trọng số exposure vẫn cần điều kiện riêng. Nếu một thuật toán chuyên biệt dùng hệ số âm, phải gọi đó là **tổ hợp tuyến tính có dấu** theo định nghĩa, không dùng các tính chất của weighted mean không âm.

### 10.3. Trọng số thiếu hoặc giá trị thiếu

Nếu `x_i=NA`, chỉ loại `x_i` khỏi tử số mà **vẫn giữ `w_i` trong mẫu số** sẽ làm sai tỷ lệ. Cách thống nhất là chọn tập quan sát có **cặp `(x_i,w_i)` hợp lệ** rồi dùng **cùng tập** cho cả tử và mẫu.

Với dữ liệu chính:

| Bản ghi | Vấn đề | Tác động nếu xử lý tùy tiện |
| --- | --- | --- |
| R111 | Thiếu `rental_days` | Không biết trọng số; không tính được phí/ngày |
| R112 | `rental_days=0` | Chia 0/0; không có ngày thuê dương |
| R113 | Thiếu `rental_fee_vnd` | Giá trị `x_i` không xác định; không được coi NA là 0 |
| R109 | CANCELLED | Không thuộc quần thể đơn hoàn tất theo KPI |
| R110 | is_test=True | Không thuộc quần thể đơn thật được chọn |

**Quan trọng:** báo **3 đơn chưa đủ điều kiện tính** trong 11 đơn COMPLETED non-test, tương ứng \(3/11 \approx 27{,}27\%\). Đây là tỷ lệ thiếu thông tin cho **metric này**, không tự đồng nghĩa tỷ lệ dữ liệu hỏng trên toàn bộ hoạt động.

Nếu dữ liệu thiếu tập trung vào đơn dài ngày hoặc một kênh, weighted mean trên 8 đơn đủ dữ liệu có thể **bị thiên lệch do chọn mẫu**. Việc bỏ NA theo từng cặp chỉ giúp phép tính xác định; không bảo đảm 8 đơn đại diện cho 11 đơn.

### 10.4. Trọng số quá lớn

Một giá trị `w_i` lớn có thể làm kết quả gần với `x_i` của quan sát đó. Đó có thể là hành vi đúng của exposure (một đơn dài ngày thực sự chiếm nhiều ngày) hoặc một **lỗi đơn vị** (ghi 500 ngày thay vì 5 ngày), hoặc **lặp dòng sau JOIN**.

Cần kiểm tra phân phối trọng số, các giá trị quá lớn, khóa trùng, đơn vị và quy định trần hợp đồng. Không được tự cắt trọng số cực lớn chỉ để làm ổn định trung bình mà không đánh giá ảnh hưởng tới định nghĩa metric.

## 11. Chọn đúng độ hạt: JOIN có thể nhân trọng số nhiều lần

Giả sử bảng `orders` có một dòng cho mỗi đơn, còn bảng `order_items` có nhiều dòng trên mỗi đơn. Nếu JOIN rồi tính:

~~~sql
-- RỦI RO nếu một order_id có nhiều item:
SELECT
    SUM(o.rental_fee_vnd) / NULLIF(SUM(o.rental_days), 0)
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.status = 'COMPLETED';
~~~

Một đơn có ba item sẽ đóng góp **ba lần cả fee lẫn days**. Trong trường hợp đặc biệt nếu mọi đơn bị nhân cùng hệ số, tỷ lệ có thể tình cờ không đổi; nhưng khi số item/đơn khác nhau, kết quả sẽ bị **trọng số hóa ngầm theo số item** và sai mục tiêu.

**Cách làm đúng hơn:**

1. Chốt grain là **một order_id** trong bảng metric.
2. Nếu cần thông tin từ item, tính item-level về **một dòng/order_id** trước khi JOIN hoặc dùng `EXISTS` khi chỉ hỏi có item thỏa điều kiện.
3. Kiểm tra `COUNT(*)`, `COUNT(DISTINCT order_id)`, tổng ngày và tổng phí trước/sau JOIN.
4. Không dùng `DISTINCT` tùy tiện trên toàn bộ dòng để che lỗi, nhất là khi một đơn có các item thật khác nhau.

Trọng số **ngày thuê** phải biểu diễn số ngày theo hợp đồng, **không phải số dòng được tạo ra bởi JOIN**.

## 12. Python/pandas: phép tính đầy đủ với dữ liệu có ngoại lệ

Đoạn mã sau có thể chạy độc lập với **pandas** và **NumPy**, không cần file dữ liệu. Nó tạo đúng 13 đơn ở mục 3, giữ bản gốc, phân loại ngoại lệ và chỉ tính weighted mean trên các **cặp dữ liệu hợp lệ**.

~~~python
import numpy as np
import pandas as pd

records = [
    ("R101", "organic", "COMPLETED", False, 1, 120_000),
    ("R102", "organic", "COMPLETED", False, 3, 300_000),
    ("R103", "organic", "COMPLETED", False, 2, 180_000),
    ("R104", "paid", "COMPLETED", False, 4, 320_000),
    ("R105", "paid", "COMPLETED", False, 1, 150_000),
    ("R106", "paid", "COMPLETED", False, 5, 400_000),
    ("R107", "partner", "COMPLETED", False, 2, 220_000),
    ("R108", "partner", "COMPLETED", False, 2, 140_000),
    ("R109", "organic", "CANCELLED", False, 2, 200_000),
    ("R110", "paid", "COMPLETED", True, 3, 900_000),
    ("R111", "paid", "COMPLETED", False, None, 100_000),
    ("R112", "organic", "COMPLETED", False, 0, 0),
    ("R113", "partner", "COMPLETED", False, 3, None),
]

columns = [
    "order_id", "channel", "status",
    "is_test", "rental_days", "rental_fee_vnd"
]
raw = pd.DataFrame(records, columns=columns)

assert len(raw) == 13
assert raw["order_id"].is_unique

# Bản thô giữ nguyên. Chuyển kiểu trên bản xử lý.
work = raw.copy(deep=True)
for col in ["rental_days", "rental_fee_vnd"]:
    work[col] = pd.to_numeric(work[col], errors="coerce")

# Cờ test được biết rõ với bộ dữ liệu minh họa.
# Khi cờ NA ở dữ liệu thật, cần cách ly, không tự xem là False.
scope = work.loc[
    work["status"].eq("COMPLETED")
    & work["is_test"].eq(False)
].copy()
assert len(scope) == 11

# Mỗi cặp (fee, days) phải đầy đủ, hữu hạn và hợp lệ.
finite_pair = pd.Series(
    np.isfinite(scope["rental_days"].to_numpy(dtype=float))
    & np.isfinite(scope["rental_fee_vnd"].to_numpy(dtype=float)),
    index=scope.index,
)
quality_ok = (
    finite_pair
    & scope["rental_days"].gt(0)
    & scope["rental_fee_vnd"].ge(0)
)

excluded = scope.loc[
    ~quality_ok,
    ["order_id", "rental_days", "rental_fee_vnd"]
].copy()

eligible = scope.loc[quality_ok].copy()
eligible["daily_rate_vnd"] = (
    eligible["rental_fee_vnd"] / eligible["rental_days"]
)

assert len(eligible) == 8
assert set(excluded["order_id"]) == {"R111", "R112", "R113"}

days = eligible["rental_days"].to_numpy(dtype=float)
rates = eligible["daily_rate_vnd"].to_numpy(dtype=float)

if len(days) == 0 or days.sum() <= 0:
    raise ValueError("Không có tổng trọng số dương")

weighted_daily_rate = np.average(rates, weights=days)
ratio_of_sums = (
    eligible["rental_fee_vnd"].sum()
    / eligible["rental_days"].sum()
)
unweighted_order_rate = eligible["daily_rate_vnd"].mean()
avg_fee_per_order = eligible["rental_fee_vnd"].mean()

assert int(eligible["rental_days"].sum()) == 20
assert int(eligible["rental_fee_vnd"].sum()) == 1_830_000
assert np.isclose(weighted_daily_rate, 91_500.0)
assert np.isclose(weighted_daily_rate, ratio_of_sums)
assert np.isclose(unweighted_order_rate, 100_000.0)
assert np.isclose(avg_fee_per_order, 228_750.0)

print({
    "raw_orders": len(raw),
    "completed_non_test": len(scope),
    "eligible_orders": len(eligible),
    "excluded_quality": len(excluded),
    "rental_days": int(days.sum()),
    "weighted_vnd_per_day": weighted_daily_rate,
    "mean_order_daily_rate_vnd": unweighted_order_rate,
    "mean_fee_per_order_vnd": avg_fee_per_order,
})
~~~

**Kết quả quan trọng:** `weighted_vnd_per_day = 91500.0`, `mean_order_daily_rate_vnd = 100000.0`, `mean_fee_per_order_vnd = 228750.0`. Không ghi các con số này cùng tên “giá trung bình” mà không nêu đơn vị và trọng số.

### 12.1. Tại sao không dùng `mean(x * w)`?

Phép `np.mean(rates * days)` chia cho **số đơn 8**, không chia cho **tổng ngày 20**. Nó bằng:

\[
\frac{\sum_i \text{fee}_i}{8}
=228.750\ \text{VND/đơn},
\]

không phải phí/ngày. Để tính weighted mean phải chia cho **\(\sum w_i\)** hoặc dùng `np.average(..., weights=...)`.

### 12.2. Tại sao không dùng `fillna(0)` trước khi tính?

Nếu đơn R113 thiếu phí, thay NA bằng 0 sẽ khiến **3 ngày** của R113 đi vào mẫu số nhưng không cộng phí vào tử số. Tỷ lệ gộp sẽ bị kéo xuống sai:

\[
\frac{1.830.000}{20+3}
\approx79.565{,}22\ \text{VND/ngày},
\]

mặc dù không có bằng chứng nào cho thấy phí thuê của R113 thực sự bằng 0. Phải tách ngoại lệ và đánh giá ảnh hưởng, không tự giả định.

## 13. Tổng hợp theo kênh trong pandas, không làm mất mẫu số

Từ `eligible` ở mục 12, dùng `groupby` để lưu **cả tử số và mẫu số**, sau đó mới tính tỷ lệ:

~~~python
by_channel = (
    eligible.groupby("channel", dropna=False)
    .agg(
        n_orders=("order_id", "nunique"),
        rental_days=("rental_days", "sum"),
        rental_fee_vnd=("rental_fee_vnd", "sum"),
        mean_order_daily_rate_vnd=("daily_rate_vnd", "mean"),
    )
    .sort_index()
)

by_channel["weighted_daily_rate_vnd"] = (
    by_channel["rental_fee_vnd"]
    / by_channel["rental_days"].where(
        by_channel["rental_days"].gt(0)
    )
)

assert int(by_channel["n_orders"].sum()) == 8
assert int(by_channel["rental_days"].sum()) == 20
assert int(by_channel["rental_fee_vnd"].sum()) == 1_830_000
assert np.isclose(
    by_channel.loc["organic", "weighted_daily_rate_vnd"],
    100_000
)
assert np.isclose(
    by_channel.loc["paid", "weighted_daily_rate_vnd"],
    87_000
)
assert np.isclose(
    by_channel.loc["partner", "weighted_daily_rate_vnd"],
    90_000
)

# Gộp từ các weighted mean theo kênh, trọng số vẫn là ngày thuê.
grouped_weighted = np.average(
    by_channel["weighted_daily_rate_vnd"].to_numpy(dtype=float),
    weights=by_channel["rental_days"].to_numpy(dtype=float),
)

assert np.isclose(grouped_weighted, weighted_daily_rate)
print(by_channel)
~~~

Một vài điểm kiểm soát:

- **`groupby(...).mean()` trên `daily_rate_vnd`** cho *trung bình theo đơn trong từng kênh*. Nó không tự trở thành phí/ngày gộp.
- **`mean_order_daily_rate_vnd` và `weighted_daily_rate_vnd`** được đặt tên khác nhau để tránh lẫn.
- Nếu có channel NULL, `dropna=False` giúp giữ nhóm thiếu hoặc chuẩn hóa thành nhãn riêng như `MISSING_KEY` theo hợp đồng dữ liệu. Không xóa dòng thiếu kênh khỏi tổng gộp chỉ để bảng phân khúc đẹp hơn.
- Nếu doanh nghiệp muốn tổng hợp kênh từ các file khác nhau, cần bảo đảm mọi file dùng **cùng định nghĩa completed, ngày thuê, tiền và kỳ** trước khi cộng.

### 13.1. Không làm tròn trước khi gộp

Nếu giá/ngày cấp đơn là số thập phân, hãy tính trên **giá trị chưa làm tròn**, chỉ làm tròn ở lớp trình bày. Việc làm tròn từng đơn/từng nhóm rồi nhân trọng số có thể tạo chênh lệch so với \(\sum fee/\sum days\). Với tiền, lưu số nguyên đơn vị nhỏ nhất hoặc kiểu decimal phù hợp cho nghiệp vụ; không lấy các sai số dấu phẩy động nhỏ làm bằng chứng đơn giá nguồn đổi.

## 14. R: dùng weighted.mean có kiểm tra cặp giá trị–trọng số

Trong R, hàm `stats::weighted.mean(x, w)` thực hiện phép trung bình có trọng số. Nhưng hàm này **không thay người phân tích kiểm tra trọng số và NA**.

Đoạn mã dưới đây tạo lại đúng 13 đơn của ví dụ, không cần tệp bên ngoài:

~~~r
orders <- data.frame(
  order_id = c(
    "R101", "R102", "R103", "R104", "R105", "R106", "R107",
    "R108", "R109", "R110", "R111", "R112", "R113"
  ),
  channel = c(
    "organic", "organic", "organic", "paid", "paid", "paid",
    "partner", "partner", "organic", "paid", "paid",
    "organic", "partner"
  ),
  status = c(
    rep("COMPLETED", 8), "CANCELLED", rep("COMPLETED", 4)
  ),
  is_test = c(
    rep(FALSE, 9), TRUE, FALSE, FALSE, FALSE
  ),
  rental_days = c(
    1, 3, 2, 4, 1, 5, 2, 2, 2, 3, NA_real_, 0, 3
  ),
  rental_fee_vnd = c(
    120000, 300000, 180000, 320000, 150000, 400000,
    220000, 140000, 200000, 900000, 100000, 0, NA_real_
  ),
  stringsAsFactors = FALSE
)

stopifnot(nrow(orders) == 13L)
stopifnot(!anyDuplicated(orders$order_id))

scope <- subset(
  orders, status == "COMPLETED" & is_test == FALSE
)
stopifnot(nrow(scope) == 11L)

quality_ok <- (
  is.finite(scope$rental_days) &
  is.finite(scope$rental_fee_vnd) &
  scope$rental_days > 0 &
  scope$rental_fee_vnd >= 0
)
eligible <- scope[quality_ok, , drop = FALSE]
exceptions <- scope[!quality_ok, , drop = FALSE]

eligible$daily_rate_vnd <- (
  eligible$rental_fee_vnd / eligible$rental_days
)

stopifnot(nrow(eligible) == 8L)
stopifnot(
  identical(sort(exceptions$order_id),
            c("R111", "R112", "R113"))
)

mean_by_days <- weighted.mean(
  eligible$daily_rate_vnd,
  w = eligible$rental_days
)
ratio_of_sums <- (
  sum(eligible$rental_fee_vnd)
  / sum(eligible$rental_days)
)
mean_by_order <- mean(eligible$daily_rate_vnd)

stopifnot(isTRUE(all.equal(mean_by_days, 91500)))
stopifnot(isTRUE(all.equal(mean_by_days, ratio_of_sums)))
stopifnot(isTRUE(all.equal(mean_by_order, 100000)))
print(c(mean_by_days = mean_by_days,
        mean_by_order = mean_by_order))
~~~

Khi dùng `weighted.mean(..., na.rm=TRUE)`, cần hiểu rằng các `x` thiếu có thể được loại cùng trọng số tương ứng, **nhưng trọng số thiếu hoặc không hợp lệ vẫn cần xử lý riêng**. Với KPI quan trọng, nên lọc một tập cặp `x/w` đã kiểm chứng như trên, rồi mới tính; luôn ghi số quan sát bị loại.

### 14.1. R tổng hợp theo kênh

~~~r
channel_totals <- aggregate(
  cbind(rental_days, rental_fee_vnd) ~ channel,
  data = eligible,
  FUN = sum
)

channel_totals$weighted_daily_rate_vnd <- (
  channel_totals$rental_fee_vnd
  / channel_totals$rental_days
)

stopifnot(
  sum(channel_totals$rental_days) == 20,
  sum(channel_totals$rental_fee_vnd) == 1830000
)
print(channel_totals)
~~~

Nếu dữ liệu lớn, có thể dùng `dplyr::group_by()` và `summarise()`, nhưng cần kiểm tra chính sách nhóm NA, kiểu dữ liệu và số đơn duy nhất như với pandas. Điều quan trọng là **giữ tử số và mẫu số đúng định nghĩa**.

## 15. SQL: tỷ lệ của tổng và trung bình có trọng số

Khi dữ liệu nằm trong kho, một câu SQL đúng thường tính **tổng phí chia tổng ngày** để thể hiện weighted mean, thay vì đưa mọi hàng ra Python.

Giả sử có bảng `rental_orders` với `order_id`, `status`, `is_test`, `rental_days`, `rental_fee_vnd`. Các kiểm tra grain, kỳ thời gian và trạng thái đã được xác định:

~~~sql
-- PostgreSQL; lọc thời gian báo cáo cần bổ sung theo hợp đồng dữ liệu.
WITH scoped AS (
    SELECT
        order_id, status, is_test,
        rental_days, rental_fee_vnd
    FROM rental_orders
    WHERE status = 'COMPLETED'
      AND is_test = FALSE
),
eligible AS (
    SELECT *
    FROM scoped
    WHERE rental_days IS NOT NULL
      AND rental_days > 0
      AND rental_fee_vnd IS NOT NULL
      AND rental_fee_vnd >= 0
)
SELECT
    COUNT(*) AS n_eligible_orders,
    SUM(rental_days) AS total_rental_days,
    SUM(rental_fee_vnd) AS total_fee_vnd,
    SUM(rental_fee_vnd)::numeric
        / NULLIF(SUM(rental_days), 0) AS fee_per_day_vnd,
    AVG(
        rental_fee_vnd::numeric / rental_days
    ) AS mean_order_daily_rate_vnd
FROM eligible;
~~~

**Lưu ý:** Câu SQL là mẫu cho nguồn thực và **không bao gồm CTE VALUES của 13 dòng**, nên muốn chạy ngay với đúng số kết quả phải nhập bộ dữ liệu mẫu vào bảng hoặc thay `rental_orders` bằng CTE tương đương. Đối với bộ dữ liệu của bài, `fee_per_day_vnd = 91.500`, còn `mean_order_daily_rate_vnd = 100.000`.

Hai lưu ý khi triển khai:

- **`NULLIF(SUM(rental_days),0)`** tránh phép chia cho 0: khi không có tổng ngày hợp lệ, tỷ lệ là **NULL**, không mặc nhiên bằng 0. **`AVG`** tính theo số hàng có biểu thức không NULL, không phải theo tổng ngày.
- `::numeric` tránh phép chia số nguyên làm mất phần thập phân trong PostgreSQL. Kiểu tiền và thời gian cần được chọn theo hệ thống thực; một khoản phí nguyên VND có thể hợp lệ, còn số ngày thuê có thể cần kiểu decimal nếu có thuê theo phần ngày.

**Không thêm `COUNT(DISTINCT order_id)` như cách sửa chung cho dữ liệu bị JOIN nhân bản mà vẫn giữ `SUM(rental_fee_vnd)` và `SUM(rental_days)` bị nhân.** Trước khi tính, cần bảo đảm một dòng trên mỗi order_id hoặc tổng hợp về đúng grain.

## 16. Cỡ mẫu hiệu dụng và trọng số cực lớn: diễn giải có giới hạn

Trọng số không đều làm một số quan sát ảnh hưởng mạnh hơn. Một chỉ số chẩn đoán thường dùng là **Kish effective sample size**:

\[
n_{\mathrm{eff}} =
\frac{\left(\sum_i w_i\right)^2}
     {\sum_i w_i^2},
\]

với trọng số không âm và mẫu số dương.

Bộ tám trọng số theo ngày trong ví dụ là:

\[
(1,\ 3,\ 2,\ 4,\ 1,\ 5,\ 2,\ 2).
\]

Có \(\sum w=20\) và:

\[
\sum w_i^2=1+9+4+16+1+25+4+4=64,
\qquad
n_{\mathrm{eff}}=\frac{20^2}{64}
=\boxed{6{,}25}.
\]

Nếu tám trọng số đều bằng nhau, biểu thức này cho `n_eff=8`. Giá trị **6,25** cho thấy phân phối trọng số theo ngày **không đều** so với 8 quan sát gốc.

**Cảnh báo:** Đây là một **chỉ số mô tả độ tập trung trọng số**, không có nghĩa ta đã thu được 6,25 đơn độc lập hay có thể dùng 6,25 thay cho kích thước mẫu trong mọi kiểm định.

Trong ví dụ, **20 ngày thuê nằm trong 8 đơn**: các ngày trong một đơn không phải 20 quan sát độc lập. Nếu nhiều đơn cùng khách, dữ liệu còn có thể tương quan ở cấp khách. Sai số chuẩn và khoảng tin cậy cần xét **đơn vị lấy mẫu, cấu trúc cụm, cơ chế trọng số và thiết kế dữ liệu**.

### 16.1. Kiểm tra độ nhạy với trọng số lớn

Một phân tích có trọng số đáng tin nên thử:

- Tổng trọng số, max, các phân vị và số đơn có trọng số chiếm tỷ trọng lớn.
- Weighted mean khi loại tạm thời từng quan sát lớn **để chẩn đoán độ nhạy**, không tự phát hành kết quả đã cắt.
- Theo phân khúc và theo kỳ: một nguồn dữ liệu đã thay đơn vị từ **ngày** sang **giờ** có thể làm trọng số tăng 24 lần.
- Trùng `order_id` sau JOIN và thay đổi `rental_days` giữa các phiên bản nguồn.
- Nếu dùng trọng số khảo sát/IPW, các kiểm tra riêng về **positivity, overlap, cân bằng và độ ổn định**.

Việc **capping/trimming** trọng số làm thay đổi estimand hoặc tạo đánh đổi thiên lệch–phương sai. Chỉ áp dụng khi có phương pháp và mục tiêu được phê duyệt, đồng thời báo độ nhạy và lượng quan sát bị ảnh hưởng.

## 17. Trung bình mô tả không tự động trở thành suy luận hoặc nhân quả

Đối với **8 đơn cụ thể trong snapshot**, 91.500 VND/ngày là **thống kê mô tả** theo định nghĩa và chất lượng dữ liệu đã nêu. Nó **không phải** tự động là kỳ vọng của mọi đơn trong tương lai, và chưa có khoảng tin cậy.

### 17.1. Muốn suy luận cần xác định quần thể và cách lấy mẫu

- Bộ dữ liệu là **toàn bộ** đơn đủ điều kiện của kỳ hay chỉ một **mẫu**?
- Có **lựa chọn mẫu** theo ngày, vùng, kênh hoặc khách hàng không?
- Đơn của cùng một khách hoặc tài sản có **phụ thuộc** nhau không?
- Trọng số là **exposure thực** hay **trọng số thiết kế lấy mẫu**?
- Dữ liệu thiếu `rental_days`/`fee` có liên quan tới kết quả không?

Với dữ liệu theo cụm hoặc theo khách, có thể cần bootstrap **ở cấp cụm phù hợp** hoặc mô hình phương sai thích hợp. Không lấy công thức độ lệch chuẩn của 20 “ngày” như 20 đơn độc lập.

### 17.2. Weighted mean không tự giải quyết nhiễu (confounding)

Nếu kênh paid có phí/ngày thấp hơn organic, điều đó không chứng minh **paid làm giảm phí/ngày**. Danh mục sản phẩm, thời lượng thuê, quy mô đơn, địa bàn và thời điểm có thể khác nhau. Tự gán trọng số theo một biến rồi so trung bình không thay thế cho **thiết kế nghiên cứu nhân quả**, kiểm tra overlap và giả định nhận dạng.

Đối với thí nghiệm A/B, phải tôn trọng **đơn vị phân bổ ngẫu nhiên** và cách đo KPI. Nếu random ở cấp người nhưng weighted mean ở cấp đơn, người có nhiều đơn có thể được cho trọng số cao hơn, làm thay đổi câu hỏi từ **hiệu ứng theo người** sang **hiệu ứng theo giao dịch**.

### 17.3. Weighted mean không thay thế trung vị và phân phối

Một trung bình duy nhất có thể che giấu phân phối rất lệch. Với phí/ngày, có thể cần **median**, các phân vị, min/max và tỷ lệ thiếu.

Lưu ý `np.median` không nhận trọng số như `np.average`. **Weighted median/weighted quantile** là phép thống kê khác và có nhiều quy ước định nghĩa; muốn dùng phải chọn rõ thuật toán, quy tắc nội suy và ý nghĩa trọng số. Không gọi weighted mean là “trung vị có trọng số”.

## 18. Quy trình đối soát trước khi công bố weighted average

Từ bộ dữ liệu 13 dòng, ta có bảng kiểm tra:

| Cấp kiểm tra | Kỳ vọng | Rủi ro khi sai |
| --- | ---: | --- |
| Dòng nguồn/order_id duy nhất | **13** | Đếm trùng hoặc mất đơn |
| CANCELED/CANCELLED không thuộc scope | **1** (R109) | Chọn sai trạng thái |
| Đơn test bị loại | **1** (R110) | KPI lẫn dữ liệu thử nghiệm |
| COMPLETED, non-test | **11** | Sai quần thể trước kiểm tra chất lượng |
| Không đủ điều kiện tính `fee/days` | **3** (R111–R113) | Thiếu trọng số, giá trị, chia 0 |
| Đơn đủ cặp dữ liệu | **8** | Sai mẫu số quan sát |
| Tổng ngày thuê của 8 đơn | **20** | Nhầm đơn vị hoặc JOIN nhân bản |
| Tổng phí của 8 đơn | **1.830.000 VND** | Nhầm trường tiền/đơn vị |
| Weighted mean theo ngày | **91.500 VND/ngày** | Chọn sai trọng số |
| Mean của giá/ngày theo đơn | **100.000 VND/ngày** | Nhầm đơn vị đại diện |
| Phí bình quân mỗi đơn | **228.750 VND/đơn** | Nhầm mẫu số |
| Tổng nhóm theo kênh | 6 + 10 + 4 = **20 ngày** | Mất kênh hoặc nhân bản dòng |
| Tổng phí theo kênh | 600.000 + 870.000 + 360.000 = **1.830.000** | Nhóm thiếu, đổi mapping |
| Weighted mean gộp lại từ nhóm | **91.500 VND/ngày** | Trung bình nhóm sai |

**Mẫu kiểm tra chung** có thể áp dụng với mọi KPI weighted mean:

~~~text
1. Số đơn vị nguồn có đúng grain?
2. Có bao nhiêu dòng bị loại theo phạm vi kinh doanh?
3. Có bao nhiêu cặp x/w thiếu, không hữu hạn, không hợp lệ?
4. Tổng w > 0, w không âm và đơn vị được chuẩn hóa?
5. sum(w*x)/sum(w) khớp tỷ số của tổng tử/mẫu (nếu có)?
6. Tổng từng phân khúc có khớp tổng chung theo cùng grain?
7. Max weight, mức tập trung và độ nhạy ra sao?
8. Kỳ, snapshot, version định nghĩa KPI và mapping có được ghi lại?
9. Người đọc có biết con số đại diện cho đơn, ngày, người hay cơ hội?
10. Kết luận có vượt ra ngoài phạm vi thống kê mô tả không?
~~~

Với báo cáo chạy định kỳ, nên lưu **các cột `sum_weight`, `sum_weighted_value`, `n_records`, `n_missing_weight`, `n_missing_value`, `metric_version`, `as_of`**. Không chỉ lưu kết quả một con số làm tròn, vì khi cần giải thích thay đổi giữa các kỳ sẽ không còn dữ liệu để đối soát.

## 19. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách đúng hơn |
| --- | --- | --- |
| Chọn trọng số vì “quan trọng” mà không có định nghĩa | KPI khó diễn giải, so kỳ thiếu nhất quán | Chốt estimand và đơn vị đại diện |
| Lấy trung bình không trọng số của tỷ lệ kênh | Cho mỗi kênh trọng số ngang nhau dù mẫu số khác | Cộng tử/mẫu hoặc weight bằng mẫu số |
| Lấy `mean(x*w)` | Chia cho số dòng thay vì tổng trọng số | Dùng `sum(x*w)/sum(w)` |
| Nhân **fee** với **days** thay vì nhân **rate** với **days** | Tính nhầm VND×ngày/ngày | Kiểm tra thứ nguyên, dùng `sum(fee)/sum(days)` |
| Tính nhóm rồi `mean(group_rate)` | Bỏ mất lượng exposure từng nhóm | Gộp bằng tổng trọng số nhóm |
| Dùng trọng số tổng bằng 0 | Phép chia không xác định | Trả NA/cảnh báo, không tự gán 0 |
| Cho trọng số âm vào mean mô tả | Mất ý nghĩa trung bình và tính chất min/max | Kiểm tra w không âm; phân biệt giá trị âm |
| Điền fee NA thành 0 tùy tiện | Tỷ lệ bị kéo xuống | Quarantine và kiểm tra nguồn/thiên lệch |
| Bỏ bản ghi thiếu mà không báo | Thay đổi quần thể và độ bao phủ | Báo missingness, phân tích độ nhạy |
| Dùng ngày thuê lẫn giờ thuê | Trọng số sai đơn vị | Chuẩn hóa hệ đơn vị |
| JOIN một–nhiều trước khi cộng | Nhân trọng số theo số dòng item | Khôi phục grain một dòng/đơn |
| Không giữ nhóm channel NULL | Tổng nhóm nhỏ hơn tổng nguồn | Giữ MISSING_KEY, phân biệt mã chưa map |
| Tính giá trị theo kỳ từ nhiều snapshot | Thay đổi mẫu số không giải thích được | Chốt thời điểm và version dữ liệu |
| Gọi 20 ngày là 20 đơn độc lập | Sai sai số chuẩn và mức bất định | Xác định đơn vị độc lập/cụm |
| Cắt trọng số cực lớn âm thầm | Đổi estimand, khó so sánh | Kiểm tra nguồn, nêu phương pháp trimming |
| Gọi weighted mean là causal effect | Kết luận quá bằng chứng | Thiết kế và giả định nhận dạng phù hợp |
| Làm tròn từng đơn trước khi gộp | Sai khác do làm tròn | Giữ giá trị gốc, làm tròn ở lớp hiển thị |

## 20. Bài tập thực hành

### Đề bài

Dùng **đúng bộ 13 đơn** ở mục 3; không tự bổ sung đơn hoặc thay đổi định nghĩa phí, ngày thuê. Giả sử nguồn được chốt tại cùng một snapshot.

1. Đếm số đơn nguồn, số đơn `COMPLETED` non-test và số đơn có **cặp fee/days hợp lệ**.
2. Tính giá/ngày của từng đơn **R101–R108** và liệt kê trọng số theo ngày.
3. Tính `mean(daily_rate)` cho 8 đơn. Con số ấy đại diện cho đối tượng nào?
4. Tính `sum(fee)/sum(days)` và `weighted.mean(daily_rate, days)`. Hai kết quả có bằng nhau không?
5. Tính **tổng phí bình quân trên mỗi đơn**. Vì sao không được gọi con số đó là VND/ngày?
6. Tính weighted mean theo ngày cho từng kênh organic, paid, partner.
7. Tính trung bình cộng của ba kết quả theo kênh. Sau đó dùng **tổng ngày theo kênh** gộp lại. Vì sao hai kết quả khác nhau?
8. Giải thích vì sao R111, R112 và R113 không được âm thầm biến thành `daily_rate=0`.
9. Nếu chỉ dùng `COUNT(rental_fee_vnd)` sau lọc COMPLETED non-test, có đếm được mọi đơn không? Vì sao?
10. Tính **tỷ trọng hủy** trong bộ ví dụ conversion riêng ở mục 7 bằng đúng tử/mẫu đã cho. Tại sao trung bình không trọng số ba tỷ lệ là sai nếu gọi nó là tỷ lệ toàn bộ cơ hội? *(Lưu ý ví dụ mục 7 là tỷ lệ chuyển đổi, không phải hủy; hãy gọi đúng tên chỉ số khi trả lời.)*
11. Tính **Kish effective sample size** cho 8 trọng số theo ngày và giải thích vì sao không thể coi đó là 6,25 đơn độc lập trong mọi kiểm định.
12. Trong ví dụ so hai kỳ ở mục 9, giải thích vì sao cả organic lẫn paid đều giảm giá/ngày nhưng tổng lại tăng.
13. Nếu metric chuyển từ `fee/ngày` sang `fee/đơn`, bạn cần đổi trọng số/mẫu số thế nào?
14. Một báo cáo có `rate=NA` ở nhóm không có ngày thuê. Có nên thay NA bằng 0% hay 0 VND/ngày không?

### Tự đối chiếu

1. **13** đơn nguồn; **11** COMPLETED non-test; **8** đơn đủ cặp `days>0, fee>=0`, cùng kiểu/đơn vị; **3** đơn cần kiểm tra chất lượng.
2. `daily_rate`: **120.000; 100.000; 90.000; 80.000; 150.000; 80.000; 110.000; 70.000** VND/ngày. Trọng số: **1,3,2,4,1,5,2,2** ngày.
3. **100.000 VND/ngày** là trung bình của **đơn giá/ngày ở cấp đơn**, mỗi đơn có trọng số bằng nhau.
4. Cả hai bằng **91.500 VND/ngày thuê**, vì `days × (fee/days) = fee` và tổng ngày là **20**.
5. **228.750 VND/đơn**, vì phí tổng **1.830.000** chia **8 đơn**; đơn vị không phải VND/ngày.
6. Organic **100.000**; paid **87.000**; partner **90.000 VND/ngày**.
7. Trung bình cộng ba nhóm **92.333,33**; gộp theo ngày **91.500 VND/ngày**. Kênh có 6, 10, 4 ngày nên không được cho mỗi kênh trọng số bằng nhau nếu mục tiêu là **mỗi ngày thuê**.
8. R111 thiếu days, R112 days bằng 0 nên không định nghĩa fee/days, R113 thiếu fee; không có cơ sở gán `daily_rate=0`. Phải báo ngoại lệ.
9. **Không**. `COUNT(fee)` bỏ dòng phí NULL (R113), trong khi số đơn là số `order_id` duy nhất. Cần phân biệt đếm dòng/đơn và đếm giá trị có mặt.
10. **Đề có bẫy thuật ngữ:** mục 7 là **tỷ lệ chuyển đổi**, bằng \(29/110\approx26{,}36\%\). Trung bình không trọng số \(36{,}67\%\) coi ba kênh có trọng số ngang nhau, sai câu hỏi “tỷ lệ chuyển đổi trên mọi cơ hội”. Không nên gọi đây là tỷ lệ **hủy** vì không có dữ liệu hủy trong bảng đó.
11. \(\sum w=20,\ \sum w^2=64\), nên \(n_{\mathrm{eff}}=400/64=6{,}25\). Đây là **chỉ số mức tập trung trọng số**, không tự động là số đơn độc lập hay cỡ mẫu dùng cho mọi kiểm định.
12. Cơ cấu chuyển sang organic có mức phí/ngày cao hơn; kỳ B tỷ trọng ngày organic tăng từ **50% lên 90%**, nên trung bình gộp tăng dù cả hai mức nội nhóm giảm.
13. Nếu mục tiêu là **phí gộp mỗi đơn**, dùng \(\sum fee / \text{số đơn}\). Không dùng số ngày thuê làm trọng số; đơn vị là VND/đơn.
14. **Không**. Khi tổng trọng số 0, \(\sum w x/\sum w\) không xác định; biểu diễn NA/chưa có mẫu số và nêu trạng thái dữ liệu.

## 21. Checklist trước khi phát hành một weighted average

~~~text
CÂU HỎI VÀ ĐỊNH NGHĨA
[ ] Viết rõ một đơn vị nào cần có tiếng nói ngang nhau.
[ ] Đã định nghĩa x, w và kỳ/snapshot của từng bản ghi.
[ ] Đơn vị của x, w và kết quả cuối cùng đúng về thứ nguyên.
[ ] Loại trọng số được gọi đúng: frequency, exposure, survey, precision...
[ ] Metric version và quần thể mục tiêu được công bố.

CHẤT LƯỢNG DỮ LIỆU
[ ] Mỗi đơn vị có đúng grain; không bị nhân bởi JOIN.
[ ] Status/test flag và quy tắc loại trừ được kiểm tra.
[ ] w hữu hạn, không âm; tổng w dương.
[ ] x hữu hạn; cặp x/w thiếu dùng cùng bộ lọc.
[ ] Báo số dòng/đơn bị loại và lý do, không tự thay NA bằng 0.
[ ] Kiểm tra đơn vị ngày/giờ, tiền tệ và quy tắc hoàn tiền.
[ ] Kiểm tra phân phối trọng số, cực trị và nhóm thiếu mã.

TÍNH TOÁN VÀ ĐỐI SOÁT
[ ] Có lưu sum(w), sum(w*x), số quan sát và weighted mean.
[ ] Với tỷ lệ x=a/b và w=b, kết quả khớp sum(a)/sum(b).
[ ] Tổng tử/mẫu theo nhóm khớp tổng chung nếu nhóm rời nhau.
[ ] Không lấy mean đơn giản của các nhóm khi trọng số nhóm khác nhau.
[ ] Không làm tròn tỷ lệ trung gian trước khi gộp.
[ ] Nhóm có mẫu số 0 để NA, không tạo tỷ lệ 0 giả.
[ ] Có test biên: tập rỗng, w=0, w=NA, x=NA, đơn trùng.

DIỄN GIẢI VÀ QUYẾT ĐỊNH
[ ] Nêu weighted mean đo theo đơn/ngày/người/cơ hội.
[ ] Kiểm tra biến động cơ cấu khi so sánh các kỳ hoặc phân khúc.
[ ] Không dùng Kish n_eff như cỡ mẫu độc lập mặc định.
[ ] Nếu cần khoảng tin cậy, xét đúng thiết kế và cụm.
[ ] Không kết luận quan hệ nhân quả chỉ từ weighted mean.
[ ] Có ghi nguồn, phiên bản tính toán, thời điểm chốt và hạn chế.
~~~

**Ghi nhớ:** **Trung bình có trọng số không phải phép sửa đẹp số liệu, mà là một cách xác định đơn vị nào được đại diện trong phép tính.** Với đơn thuê, giá/ngày theo **đơn** là 100.000 VND/ngày, còn phí gộp trên **mỗi ngày thuê** là 91.500 VND/ngày; cả hai đều có ý nghĩa khi dùng đúng câu hỏi. Hãy chọn trọng số dựa trên định nghĩa nghiệp vụ, kiểm tra cặp giá trị–trọng số, lưu tử số/mẫu số, đối soát các nhóm và chỉ đưa ra khuyến nghị trong giới hạn dữ liệu cho phép.
