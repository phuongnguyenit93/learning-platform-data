# So sánh trung vị, phân vị 95 và tỷ lệ trễ hạn khi thời gian xử lý lệch phải

## Mục tiêu học tập

Một nhóm vận hành báo rằng **thời gian xử lý trung vị không đổi**, nhưng khách hàng ít phải chờ quá lâu hơn. Một dashboard khác lại ghi “thời gian xử lý trung bình giảm mạnh”; nhóm quản lý SLA hỏi: **tỷ lệ yêu cầu trễ hạn có thực sự cải thiện không?** Nếu phân phối thời gian **lệch phải** — nhiều yêu cầu giải quyết nhanh, một số yêu cầu kéo dài bất thường — mỗi con số có thể kể một phần khác của câu chuyện.

Bài học thuộc chương **Vận hành và hiệu suất** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành thiết kế phân tích, dùng SQL/Python/R kiểm tra dữ liệu, mô tả phân phối và đánh giá giả thuyết trước khi khuyến nghị. Chủ đề trực tiếp là **so sánh trung vị (P50), phân vị 95 (P95) và tỷ lệ vi phạm hạn xử lý (SLA breach rate) khi dữ liệu thời gian lệch phải**.

Sau bài học, người học có thể:

1. Thiết kế **một hàng trên một yêu cầu xử lý** và xác định điểm bắt đầu, điểm kết thúc, đơn vị thời gian, eligibility và SLA deadline.
2. Nhận biết phân phối thời gian xử lý **lệch phải**; phân biệt trung bình, trung vị, P95, giá trị lớn nhất và tỷ lệ trễ hạn.
3. Tính **P50, P95** theo **hai quy ước khác nhau**: phân vị nội suy tuyến tính (`PERCENTILE_CONT`/NumPy mặc định) và phân vị quan sát theo thứ hạng gần nhất (`PERCENTILE_DISC`/nearest-rank).
4. Tính tỷ lệ trễ hạn với điều kiện rõ ràng **`duration > 24h`**, xử lý yêu cầu đúng **24h** và những yêu cầu còn mở.
5. So sánh hai bộ **20 hồ sơ xử lý giả định**: cùng median **7 giờ**, nhưng P95 nội suy **33 → 20,9 giờ**, tỷ lệ trễ **10% → 5%**, và trung bình **12,85 → 9,45 giờ**.
6. Phân biệt **phân phối thời gian của hồ sơ đã hoàn thành** với **SLA trên toàn bộ cohort đến hạn**, tránh thiên lệch do bỏ các hồ sơ chưa xử lý xong.
7. Phân tích độ nhạy với outlier, quy ước tính phân vị, cỡ mẫu nhỏ, biến động cơ cấu yêu cầu và sự khác biệt giữa giờ lịch với giờ làm việc.
8. Viết SQL PostgreSQL, Python/pandas và R để tái tạo chỉ tiêu, đối soát và báo cáo kết luận **mô tả**, không suy diễn nhân quả từ hai giai đoạn quan sát.

**Toàn bộ số liệu, mã yêu cầu, ngưỡng và kịch bản trong bài là giả định để học**, không phải dữ liệu nội bộ, SLA cam kết hoặc kết quả vận hành thực tế. Ngưỡng **24 giờ lịch** chỉ là *điều kiện của ca thực hành*, không tự áp dụng cho mọi loại sản phẩm, khu vực hoặc độ ưu tiên.

## 1. Bối cảnh và câu hỏi kinh doanh

### 1.1. Vận hành của một nền tảng cho thuê

Giả sử một nhóm hỗ trợ xử lý những yêu cầu như:

- Xác minh hồ sơ chủ nhà.
- Khắc phục sự cố đặt thuê.
- Kiểm tra và giải quyết khiếu nại.
- Trả lời vấn đề về thanh toán và hoàn phí.
- Đối soát thông tin hợp đồng.

Thời gian xử lý không giống nhau: nhiều yêu cầu chỉ mất vài giờ, nhưng những yêu cầu cần phối hợp bên thứ ba hoặc chờ bằng chứng có thể kéo dài hàng chục giờ. Khi đó phân phối thường có **đuôi bên phải**.

Một người quản lý hỏi:

> “Quy trình vận hành ở giai đoạn W2 có giúp giảm thời gian chờ, nhất là các yêu cầu xử lý lâu và trễ SLA 24 giờ, so với W1 không?”

Để trả lời đúng, cần tách:

- **Mô tả:** phân phối thời gian hoàn thành giữa hai giai đoạn đã quan sát khác nhau thế nào?
- **SLA:** bao nhiêu yêu cầu vi phạm hạn đã định nghĩa?
- **Causal impact:** thay đổi quy trình có thật sự gây ra khác biệt không?

Với chỉ hai nhóm dữ liệu quan sát, bài có thể mô tả và đánh giá độ bất định; **không mặc định chứng minh hiệu quả nhân quả của thay đổi quy trình**.

### 1.2. Các loại “thời gian” không được trộn

| Chỉ tiêu | Mốc bắt đầu–kết thúc | Dùng để trả lời |
|---|---|---|
| **End-to-end resolution time** | `created_at → resolved_at` | Khách hàng chờ bao lâu từ lúc gửi tới lúc xong? |
| **First response time** | `created_at → first_response_at` | Khách nhận phản hồi đầu tiên trong bao lâu? |
| **Agent handling time** | Tổng thời gian nhân viên thao tác | Nhân viên tốn bao nhiêu effort? |
| **Queue waiting time** | `entered_queue_at → assigned_at` | Hàng đợi có gây chậm trễ? |
| **Paused/hold duration** | Tổng các khoảng ở trạng thái hold | Bao nhiêu thời gian là chờ thông tin? |
| **Business-hours resolution time** | Chỉ đếm giờ trong lịch làm việc được định nghĩa | SLA có loại trừ buổi tối/cuối tuần không? |

**Ca chính chọn end-to-end resolution time tính bằng giờ lịch thực trôi qua.** Không dừng đồng hồ khi yêu cầu chuyển sang `WAITING_FOR_CUSTOMER` hoặc rơi vào cuối tuần. Nếu hợp đồng thật có cơ chế tạm dừng SLA, phải thiết kế một metric khác có lịch, trạng thái hold và kiểm tra đủ dữ kiện.

### 1.3. Một hàng trên một hồ sơ có kết quả cuối cùng

Đối với **phân tích thời gian của các hồ sơ đã giải quyết**, một hàng gồm:

```text
tenant_id
canonical_case_id
cohort_period
created_at
resolved_at
status
resolution_duration_hours
sla_due_at
priority_at_creation
case_category_at_creation
```

Trong thực tế, một yêu cầu có thể có nhiều message, assignment, status transition và automation event. Nếu JOIN case trực tiếp với các event đó rồi tính median/P95, cùng một case bị lặp nhiều lần, làm thay đổi **toàn bộ phân phối**.

**Phải giải quyết một dòng trên `canonical_case_id`** trước khi thống kê; chỉ khi câu hỏi là *lượt tương tác* mới thay đổi grain.

## 2. Công thức của các chỉ tiêu cần so sánh

### 2.1. Thời gian xử lý

Với yêu cầu `i` đã hoàn thành, timestamp chuẩn hóa:

\[
T_i=\frac{
\operatorname{resolved\_at}_i-
\operatorname{created\_at}_i
}{
3600\text{ giây/giờ}
}.
\]

Giả sử `resolved_at≥created_at` và cả hai mốc có timezone đáng tin. Với duration theo `\text{hour}`:

- `T_i=6` nghĩa 6 giờ lịch.
- `T_i=24` nghĩa đúng 24 giờ.
- `T_i=24+1/3600` nghĩa 24 giờ **và một giây**.
- `T_i<0` là lỗi hoặc tình huống phải điều tra; không tự dùng `ABS(T_i)` để sửa.

### 2.2. Trung bình

\[
\boxed{
\bar T=\frac1n\sum_{i=1}^{n}T_i
}.
\]

Trung bình phản ánh **tổng số giờ xử lý trên mỗi yêu cầu**, nhưng bị ảnh hưởng mạnh bởi hồ sơ cực kỳ lâu. Nếu một case từ 30 giờ thành 90 giờ, trung bình 20 case tăng thêm:

\[
\frac{90-30}{20}=3\text{ giờ},
\]

ngay cả khi **19 case còn lại không thay đổi**.

Trung bình vẫn hữu ích để xem **tổng elapsed time và sức tải end-to-end của hệ thống**, **nhưng không trực tiếp đo giờ công của agent** vì một phần duration có thể là chờ. Nó cũng **không thay thế** median hoặc P95 khi quan tâm trải nghiệm của khách gặp chờ lâu.

### 2.3. Trung vị/P50

Sắp xếp `n` thời gian từ nhỏ tới lớn:

\[
T_{(1)}\le T_{(2)}\le\cdots\le T_{(n)}.
\]

Nếu `n` lẻ, trung vị là quan sát giữa; nếu `n` chẵn và dùng quy ước thông thường:

\[
\boxed{
\operatorname{Median}=
\frac{T_{(n/2)}+T_{(n/2+1)}}2
}.
\]

**P50** chính là trung vị theo các định nghĩa thông thường dùng trong bài. Khoảng 50% số case có thời gian không vượt trung vị, nhưng **median không nói được 5% case chậm nhất mất bao lâu**.

### 2.4. P95 — phân vị nội suy liên tục

Trong SQL PostgreSQL, `PERCENTILE_CONT(0.95)`, và trong NumPy với `method="linear"`, ta dùng vị trí:

\[
h=(n-1)\times0{,}95.
\]

Nếu dùng chỉ số **bắt đầu từ 0**, đặt `j=\lfloor h\rfloor`, `\gamma=h-j`. Khi đó:

\[
\boxed{
P95_{\mathrm{linear}}
=(1-\gamma)T_{(j+1)}
+\gamma T_{(j+2)}
}.
\]

Với **n=20**, `h=19\times0,95=18,05`, tức nằm **5% quãng đường từ quan sát thứ 19 tới quan sát thứ 20**. Giá trị phân vị nội suy có thể **không trùng với bất kỳ thời gian case nào đã quan sát**.

### 2.5. P95 — phân vị quan sát theo nearest rank

Một quy tắc khác thường gặp trong SLA là **nearest-rank**:

\[
\boxed{
P95_{\mathrm{rank}}
=T_{(\lceil 0{,}95n\rceil)}
}.
\]

Với `n=20`:

\[
\lceil 0{,}95\times20\rceil
=\lceil19\rceil=19.
\]

Do đó `P95_{\mathrm{rank}}` là **quan sát thứ 19**, không phải nội suy giữa thứ 19 và 20.

**Hai cách đều hợp lệ nếu được quy định nhất quán**, nhưng cho kết quả khác trên mẫu nhỏ. `PERCENTILE_DISC(0.95)` của PostgreSQL chọn một giá trị quan sát theo ngưỡng tích lũy; với ví dụ này nó khớp nearest-rank. **Không so P95 từ hai dashboard trước khi xác nhận dùng cùng thuật toán.**

### 2.6. Tỷ lệ trễ hạn trên case đã hoàn thành

Trong ca chính, deadline mỗi yêu cầu là:

\[
\operatorname{due\_at}_i
=\operatorname{created\_at}_i+24\text{ giờ lịch}.
\]

Quy ước **strictly late**:

\[
B_i=
\begin{cases}
1,&T_i>24,\\
0,&T_i\le24.
\end{cases}
\]

Tỷ lệ trễ đối với **case đã hoàn thành trong tập phân tích**:

\[
\boxed{
\operatorname{LateRate}_{\mathrm{resolved}}
=\frac{\sum_iB_i}{n}\times100\%.
}
\]

Vì bất đẳng thức dùng **`>24`**, một case **đúng 24 giờ** không bị trễ; **24 giờ 1 giây** là trễ. Nếu hợp đồng ghi “hoàn thành trước 24 giờ” (`<24`), case đúng 24 giờ có thể bị tính trễ. **Cần chốt văn bản SLA** trước khi đặt toán tử so sánh.

### 2.7. P95 và late rate có vai trò khác nhau

- **Median:** case điển hình mất bao lâu?
- **P95:** phần đuôi cao của thời gian xử lý tại ngưỡng 95% nằm ở đâu?
- **Late rate:** bao nhiêu phần trăm case **vượt ngưỡng kinh doanh cố định** (24 giờ)?

Hai kỳ có thể **cùng median**, P95 khác. Hai kỳ cũng có thể **cùng P95** nhưng có số case vượt 24 giờ khác, tùy vị trí của các thời gian quanh deadline. Nếu thay SLA từ 24 giờ thành 12 giờ, **late rate thay đổi ngay**, còn median/P95 của cùng dữ liệu **không đổi**.

**P95 là phân vị theo dữ liệu; SLA deadline là ngưỡng do kinh doanh định nghĩa.** Không đồng nhất chúng thành một KPI.

## 3. Bộ dữ liệu giả định gồm 40 case đã giải quyết

### 3.1. Định nghĩa hai kỳ

Ta có hai giai đoạn quan sát vận hành:

- **W1 — trước cải tiến giả định:** 20 case đã hoàn thành.
- **W2 — sau cải tiến giả định:** 20 case đã hoàn thành.

Mỗi case có đúng một `canonical_case_id` trong giai đoạn tương ứng; thời gian xử lý đều đo bằng **giờ lịch end-to-end**; hạn SLA **24 giờ** như nhau. Bộ số liệu được **sắp theo thời gian tăng dần** để tự tính phân vị — **thứ tự dòng không biểu thị thứ tự thời gian khách gửi yêu cầu**.

**Đây là so sánh mô tả của 40 case giả định; W1/W2 không được phân ngẫu nhiên, nên chưa đủ căn cứ nói cải tiến gây ra chênh lệch.**

### 3.2. Bảng thời gian xử lý chính

| Thứ hạng tăng dần | W1 — trước (giờ) | W2 — sau (giờ) |
|---:|---:|---:|
| 1 | **2** | **2** |
| 2 | **3** | **3** |
| 3 | **3** | **3** |
| 4 | **4** | **4** |
| 5 | **4** | **4** |
| 6 | **5** | **5** |
| 7 | **5** | **5** |
| 8 | **6** | **6** |
| 9 | **6** | **6** |
| 10 | **7** | **7** |
| 11 | **7** | **7** |
| 12 | **8** | **8** |
| 13 | **8** | **8** |
| 14 | **9** | **9** |
| 15 | **10** | **10** |
| 16 | **12** | **12** |
| 17 | **16** | **14** |
| 18 | **22** | **18** |
| 19 | **30** | **20** |
| 20 | **90** | **38** |
| **n** | **20** | **20** |

**Các dòng W1 và W2 không phải những cặp case được ghép theo khách hàng hoặc cùng ID**; bảng chỉ đặt hai phân phối đã sắp xếp cạnh nhau cho dễ quan sát. **Không dùng paired t-test hoặc Wilcoxon signed-rank dựa trên số thứ hạng trong bảng** như thể case W1#1 và W2#1 là cùng người/cùng một vấn đề.

### 3.3. Nhận biết lệch phải

Trong cả hai nhóm, **15/20 case** kết thúc trong **10 giờ hoặc nhanh hơn**, nhưng:

- W1 còn những trường hợp **16, 22, 30, 90 giờ**.
- W2 còn **14, 18, 20, 38 giờ**.

Phần lớn case tập trung bên trái và một số giá trị lớn kéo dài **đuôi bên phải**. W1 có max **90 giờ**; W2 có max **38 giờ**. Không cần nói phân phối “chính xác là log-normal” hay “exponential” để sử dụng các thống kê phi tham số. **Không gán phân phối lý thuyết chỉ vì histogram có một đuôi dài.**

### 3.4. Median của hai kỳ bằng nhau

Với 20 case, median là trung bình của thời gian ở thứ hạng 10 và 11. Cả hai kỳ:

\[
T_{(10)}=7,\quad T_{(11)}=7.
\]

\[
\boxed{
P50_{W1}=P50_{W2}
=\frac{7+7}{2}=7\text{ giờ}
}.
\]

**Kết luận hợp lệ:** Thời gian xử lý điển hình theo median **chưa thay đổi** trong dữ liệu minh họa. **Không được kết luận** rằng mọi case hoặc chất lượng xử lý **không thay đổi**: nhóm đuôi đã thay đổi.

### 3.5. P95 nội suy của hai kỳ

Vì `n=20`, vị trí nội suy **18,05 (bắt đầu từ 0)**, nằm giữa thứ hạng 19 và 20:

W1:

\[
P95_{W1,\mathrm{linear}}
=30+0{,}05(90-30)
=\boxed{33\text{ giờ}}.
\]

W2:

\[
P95_{W2,\mathrm{linear}}
=20+0{,}05(38-20)
=\boxed{20{,}9\text{ giờ}}.
\]

Thay đổi:

\[
\Delta P95_{\mathrm{linear}}
=20{,}9-33
=\boxed{-12{,}1\text{ giờ}}.
\]

Tính theo P95 của W1:

\[
\frac{20{,}9-33}{33}\times100\%
\approx\boxed{-36{,}67\%}.
\]

**Không diễn giải “95% case W2 đều mất chính xác 20,9 giờ”.** P95 là **ngưỡng phân vị**, không phải thời gian riêng của 95% case. Ở dữ liệu hữu hạn này, thời gian 20,9 giờ là nội suy giữa **20 giờ** và **38 giờ**, không phải một giá trị case quan sát.

### 3.6. P95 nearest-rank của hai kỳ

Quan sát thứ `\lceil0{,}95×20\rceil=19`:

\[
P95_{W1,\mathrm{rank}}
=\boxed{30\text{ giờ}},
\]

\[
P95_{W2,\mathrm{rank}}
=\boxed{20\text{ giờ}}.
\]

Chênh lệch nearest-rank:

\[
\boxed{\Delta P95_{\mathrm{rank}}=-10\text{ giờ}}.
\]

**So với nội suy:** `-12,1` giờ và `-10` giờ **không phải hai ước lượng khác nhau về hai quần thể**, mà chủ yếu do **hai định nghĩa phép tính** trên đúng cùng 40 quan sát. Cần chọn một định nghĩa trước khi theo dõi KPI.

### 3.7. Tỷ lệ trễ ngưỡng 24 giờ

Ở W1, hai case trễ là **30** và **90 giờ**:

\[
\operatorname{LateRate}_{W1}
=\frac{2}{20}\times100\%
=\boxed{10\%}.
\]

Ở W2, chỉ có **38 giờ** trễ:

\[
\operatorname{LateRate}_{W2}
=\frac{1}{20}\times100\%
=\boxed{5\%}.
\]

Chênh lệch:

\[
\boxed{
5\%-10\%=-5\text{ điểm phần trăm (pp)}
}.
\]

Tỷ lệ giảm tương đối của breach rate:

\[
\frac{5\%-10\%}{10\%}
=\boxed{-50\%}.
\]

**“Giảm 5 điểm phần trăm” khác “giảm 5% tương đối”.** Ở đây mức giảm tương đối là 50%, còn chênh tuyệt đối là **−5 pp**, tương đương **một case trễ ít hơn** trên mỗi bộ 20 case.

### 3.8. Trung bình và giá trị lớn nhất

Tổng giờ W1:

\[
\sum T_{W1}=257\text{ giờ},
\quad
\bar T_{W1}=\frac{257}{20}
=\boxed{12{,}85\text{ giờ}}.
\]

Tổng giờ W2:

\[
\sum T_{W2}=189\text{ giờ},
\quad
\bar T_{W2}=\frac{189}{20}
=\boxed{9{,}45\text{ giờ}}.
\]

Thay đổi trung bình:

\[
\Delta\bar T
=9{,}45-12{,}85
=\boxed{-3{,}40\text{ giờ}},
\]

tức khoảng **−26,46%** so với W1. Max **90→38 giờ**, giảm **52 giờ**.

**Vì W1 có một case 90 giờ, mean 12,85 cao hơn median 7 đáng kể.** Nếu chỉ báo mean, người dùng có thể không nhận ra case điển hình vẫn 7 giờ; nếu chỉ báo median, lại bỏ qua thay đổi của đuôi phân phối và SLA.

### 3.9. Bảng so sánh tất cả KPI

| KPI | W1 | W2 | Thay đổi W2−W1 | Ý nghĩa |
|---|---:|---:|---:|---|
| **Case đã giải quyết** | 20 | 20 | 0 | Cỡ mẫu mỗi nhóm |
| **Mean** | 12,85 h | 9,45 h | **−3,40 h** | Nhạy với đuôi lớn |
| **Median/P50** | 7 h | 7 h | **0 h** | Case điển hình không đổi |
| **P95 linear** | 33 h | 20,9 h | **−12,1 h** | Đuôi cao cải thiện theo định nghĩa nội suy |
| **P95 nearest-rank** | 30 h | 20 h | **−10 h** | Đuôi cao cải thiện theo thứ hạng |
| **Max** | 90 h | 38 h | **−52 h** | Quan sát lâu nhất |
| **Late cases, `T>24h`** | 2 | 1 | **−1 case** | Số case trễ trong tập đã giải quyết |
| **Late rate** | 10% | 5% | **−5 pp** | Tỷ lệ trễ trên 20 case |
| **On-time rate** | 90% | 95% | **+5 pp** | Tỷ lệ ≤24 giờ |

**Từ bảng này không được khẳng định cải tiến vận hành đã gây ra mọi thay đổi**. Nó chỉ cho thấy phân phối **của bộ case đã hoàn thành** ở W2 ngắn hơn ở phần đuôi, trong khi median bằng nhau. Để kết luận thực nghiệm hoặc vận hành toàn bộ, cần xét thêm case mở, mix case, capacity, priority, data quality và độ bất định thống kê.

## 4. Giải thích đuôi phải và các bẫy khi dùng P95

### 4.1. Tại sao median không dịch chuyển?

Cả hai kỳ, **10th và 11th order statistics đều bằng 7 giờ**. Thay đổi ở thứ hạng 17–20 không làm dịch hai vị trí nằm giữa. Vì thế median không đổi, dù:

- W1 có case **22, 30, 90 giờ** trong nhóm chậm nhất.
- W2 thay bằng **18, 20, 38 giờ**.
- Tổng thời gian của 20 case giảm **68 giờ** (`257−189`).

**Median bền hơn với outlier**, điều đó hữu ích nhưng cũng có nghĩa nó ít nhạy với cải thiện chỉ diễn ra ở phần đuôi.

### 4.2. P95 nhạy tới chính sách nội suy và cỡ mẫu

Với `n=20`, P95 linear đặt trọng số **95% lên giá trị thứ 19** và **5% lên giá trị thứ 20**:

\[
P95=0{,}95\,T_{(19)}
+0{,}05\,T_{(20)}.
\]

Ví dụ W1:

\[
0{,}95(30)+0{,}05(90)
=28{,}5+4{,}5=33.
\]

Nếu case cực chậm từ **90** giờ được điều chỉnh thành **40 giờ** trong một tình huống độc lập, vẫn giữ 20 case và mọi giá trị khác:

\[
P95_{W1,\mathrm{linear,new}}
=30+0{,}05(40-30)
=\boxed{30{,}5\text{ giờ}}.
\]

Trong khi:

- Median vẫn **7 giờ**.
- Nearest-rank P95 vẫn **30 giờ**, vì quan sát thứ 19 không đổi.
- Late rate vẫn **2/20=10%**, vì cả 30 và 40 giờ đều vượt 24.
- Mean giảm `(90−40)/20=2,5` giờ, từ **12,85 xuống 10,35 giờ**.

**Điều này cho thấy các KPI đo những đặc tính khác nhau.** Sửa một case cực đoan có thể giảm mean và P95 linear, nhưng chưa chắc làm thay đổi tỷ lệ case trễ.

### 4.3. Nếu loại bỏ outlier 90 giờ thì sao?

Giả sử **xóa hẳn** case 90 giờ khỏi W1 (chỉ để minh họa độ nhạy), mẫu còn **19 case**. Khi đó:

\[
\bar T=\frac{257-90}{19}
=\frac{167}{19}
\approx8{,}79\text{ giờ}.
\]

Theo `PERCENTILE_CONT(0.95)` với `n=19`:

\[
h=(19-1)\times0{,}95=17{,}1.
\]

Giá trị thứ 18 còn **22 giờ**, thứ 19 là **30 giờ**:

\[
P95_{\mathrm{linear,without\ 90}}
=22+0{,}1(30-22)
=\boxed{22{,}8\text{ giờ}}.
\]

Late rate còn:

\[
\frac{1}{19}\times100\%
\approx5{,}26\%.
\]

**Nhưng đây KHÔNG phải phép xử lý production tự động.** Xóa case lâu chỉ vì khó giải thích sẽ **làm đẹp số SLA một cách sai lệch**. Chỉ loại case theo **tiêu chí dữ liệu/hợp đồng** được xác nhận (ví dụ duplicate, event timestamp lỗi hoặc ngoài scope); các case rất lâu nhưng hợp lệ phải được giữ trong báo cáo chính.

### 4.4. P95 nhỏ hơn 24 giờ vẫn có case quá 24 giờ

Trong W2:

\[
P95_{\mathrm{linear}}=20{,}9\text{ giờ}<24\text{ giờ},
\]

nhưng vẫn có **một case 38 giờ**, nghĩa là **5% case trễ**.

Điều này **không mâu thuẫn**. P95 là ngưỡng tóm tắt phần 95% phân phối, không phải giá trị lớn nhất. Nếu SLA ghi “**ít nhất 95% yêu cầu phải hoàn thành trong ≤24 giờ**” trên tập 20 resolved cases, W2 **đạt đúng 95%** trong mẫu giả định, còn W1 chỉ 90%. Nếu SLA yêu cầu **100% case** đúng hạn, cả hai kỳ đều **không đạt**, dù P95 W2 nằm dưới 24.

**Cần đọc văn bản SLA**: “P95≤24 giờ” và “≥95% cases≤24 giờ” thường có liên hệ nhưng **không thể mặc định tương đương trong mọi quy ước phân vị, cách làm tròn, trọng số, cơ chế censoring hoặc nhóm khách khác nhau**.

### 4.5. P95 không mô tả toàn bộ 5% cực chậm

Hai nhóm có P95 giống nhau vẫn có thể khác rất xa ở phần cực đuôi:

- 95% gần như giống nhau, nhưng 5% cuối là **30 giờ** ở một nhóm.
- 5% cuối có thể là **300 giờ** ở nhóm khác.

Vì thế, với các yêu cầu có rủi ro cao, nên theo dõi thêm:

- **P99** nếu đủ số lượng case.
- **Max** và số case cực chậm.
- **Tỷ lệ vượt 2×/3× SLA**.
- **Aging của backlog đang mở**.
- **Tổng số giờ trễ sau deadline** hoặc `excess_delay_hours`:

\[
\operatorname{ExcessDelay}_i
=\max(0,T_i-24).
\]

Ở W1, hai case trễ 30 và 90 giờ tạo:

\[
(30-24)+(90-24)=\boxed{72\text{ giờ trễ vượt ngưỡng}}.
\]

W2, case 38 giờ tạo:

\[
38-24=\boxed{14\text{ giờ trễ vượt ngưỡng}}.
\]

**72→14 giờ trễ vượt ngưỡng** là một metric severity khác với **2→1 case trễ**. Nó có thể hữu ích cho năng lực xử lý backlog, nhưng không tự bằng chi phí lao động hay tổn thất của khách hàng.

### 4.6. Không dùng P99 khi thiếu cỡ mẫu mà không giải thích

Với chỉ **20 case mỗi nhóm**, P99 nội suy linear gần sát giá trị lớn nhất; mọi kết luận về “99% trường hợp được xử lý trong X giờ” sẽ rất không ổn định. Với `n=20`, `(n−1)×0,99=18,81`, tức phần lớn trọng số đặt ở max.

Trong quy trình thật, trước khi công bố P95/P99 nên ghi:

- `n` mỗi nhóm.
- Thuật toán phân vị.
- Cửa sổ thời gian và điều kiện eligibility.
- Tỷ lệ backlog chưa hoàn tất.
- Ngưỡng dữ liệu tối thiểu và mức độ bất định.

**Không thay đổi định nghĩa P95 theo tháng chỉ để KPI đạt mục tiêu**.

## 5. Censoring: yêu cầu chưa xử lý xong có thể làm sai SLA

### 5.1. Trục thời gian của case đã giải quyết và còn mở

Với case đã giải quyết, ta quan sát đủ `T_i=resolved_at-created_at`. Với case **đang mở** ở thời điểm báo cáo `t`:

\[
\operatorname{Age}_i(t)=t-\operatorname{created\_at}_i,
\]

nhưng **chưa biết thời gian hoàn thành cuối cùng**. Ta chỉ biết:

\[
T_i>\operatorname{Age}_i(t)
\]

nếu case vẫn mở và thời gian tiếp tục trôi. Đây là một trường hợp **right censoring** (phải kiểm tra các cơ chế cạnh tranh/reopen/pause tùy dữ liệu).

**Không thay `resolved_at` bằng `as_of_at` rồi đưa trực tiếp age của case mở vào P95 của thời gian hoàn thành như thể đã hoàn tất.** Việc đó tạo ra các quan sát không cùng loại và thường khiến tail bị đánh giá thấp.

### 5.2. Một tình huống mở bổ sung — độc lập với 40 case chính

Giả sử ngoài 20 case W2 đã giải quyết, tại snapshot còn:

| Case | Trạng thái | Thời gian đã chờ lúc snapshot | Due 24h đã tới chưa? |
|---|---|---:|---|
| **W2-O21** | **OPEN** | **25 giờ** | **Đã tới, đang trễ** |
| **W2-O22** | **OPEN** | **12 giờ** | **Chưa tới** |

Giả định **toàn bộ 20 case đã hoàn thành của W2 đều có due_at đã trôi qua tại snapshot**, và các case mở thuộc cùng intake cohort cần theo dõi. Khi đó:

- **Resolved-only late rate:** `1/20=5\%`, chỉ dựa trên 20 case đóng.
- **Matured cohort SLA rate:** có 21 case đã đến hạn, gồm 20 resolved và O21 quá hạn; trong đó **2 vi phạm** (case 38 giờ đã đóng và O21 đang mở).

\[
\boxed{
\operatorname{LateRate}_{\mathrm{matured}}
=\frac{2}{21}\times100\%
\approx9{,}52\%
}.
\]

O22 chưa đến hạn, **không đưa vào mẫu số matured** theo chính sách ví dụ. Nếu lấy tùy tiện `2/22≈9,09\%` thì mẫu số chứa một case **chưa có cơ hội vi phạm**, khiến late rate thấp đi.

**Đây là ca bổ sung riêng**, không được thay các số W2 chính **P95=20,9** hoặc **1/20=5%** trong ví dụ 40 case mà không ghi thay đổi scope. Hai KPI resolved-only và matured-intake trả lời **hai câu hỏi khác nhau**; không thể so sánh xuyên kỳ nếu đổi denominator mà không thông báo.

### 5.3. Định nghĩa breach trên cohort đã đến hạn

Giả sử mỗi case có:

- `created_at`.
- `due_at=created_at+24h`.
- `resolved_at` nếu đã xong.
- `as_of_at` của báo cáo.

Với cohort **đã đủ thời gian được đánh giá**, một định nghĩa đơn giản:

\[
\operatorname{Eligible}_i(t)
=\mathbf 1\{\operatorname{due\_at}_i\le t\}.
\]

Và, nếu `i` có due date đã qua:

\[
\operatorname{Breach}_i(t)
=\mathbf 1\{
\operatorname{resolved\_at}_i>\operatorname{due\_at}_i
\ \text{hoặc}\ 
\operatorname{resolved\_at}_i\text{ còn NULL tại }t
\}.
\]

Chỉ áp dụng công thức này khi:

1. Tất cả case trong cohort có cùng eligibility policy.
2. Hợp đồng SLA **không** dừng đồng hồ hoặc có rule thời gian hold được áp dụng riêng.
3. Thời gian `resolved_at` không bị writeback mâu thuẫn.
4. Không xóa các case cancel/reopened mà không có disposition policy.

**Lưu ý:** Một case đã hoàn thành trong 6 giờ có thể được biết chắc là **đúng hạn** trước khi đến `due_at`. Nếu mục tiêu là **performance của cohort có đủ thời gian quan sát**, loại case chưa mature là quy tắc thận trọng; nếu mục tiêu là **current finalized SLA outcomes**, có thể tính case đã giải quyết sớm và open overdue, đồng thời tách pending chưa có kết quả. Không có một denominator hợp lệ cho mọi câu hỏi — phải chốt policy.

### 5.4. Đo P95 của thời gian hoàn thành cho toàn cohort khi còn case mở

Với case còn mở, không biết `T_i` cuối. Các lựa chọn phụ thuộc mục tiêu:

- Báo `P95_{\mathrm{resolved}}` cho case đóng **cùng với** backlog open count/aging; ghi rõ selection bias.
- Theo dõi **survival curve** `P(T>t)` hoặc phân tích time-to-resolution với censoring, nếu giả định phương pháp phù hợp và đủ dữ liệu.
- Báo bounds/sensitivity: nếu tất cả case còn mở đều sẽ có duration lớn hơn age hiện tại, tail cuối cùng có thể xấu hơn resolved-only.
- Xác định một cohort đã **đủ thời gian theo dõi** sau khi tất cả case kết thúc, khi phù hợp với độ trễ báo cáo.

**Censoring không phải missing data ngẫu nhiên**: case còn mở thường chính là những case khó/lâu. Vì vậy P95 resolved-only có thể lạc quan quá mức khi backlog tăng.

### 5.5. Những trường hợp đặc biệt của timestamp

| Trường hợp | Vấn đề | Quy tắc cần chốt |
|---|---|---|
| Reopen sau resolved | Dùng lần resolved đầu hay lần đóng cuối? | `first_resolution` và `final_resolution` là hai metric khác. |
| Agent chuyển case qua queue khác | Đồng hồ end-to-end có reset? | Không reset nếu SLA chạy từ lúc khách gửi, trừ hợp đồng nói khác. |
| Hold chờ khách phản hồi | Có loại thời gian hold không? | Chỉ loại khi hợp đồng SLA có pause và có event intervals đáng tin. |
| Ticket duplicate được merge | Một hay hai case trong denominator? | Dùng canonical case và lineage của merge. |
| Status CLOSED nhưng thiếu timestamp | Không thể tính duration | DQ exception; không tự cho 0 giờ. |
| Created timestamp sau resolved timestamp | Duration âm | Quarantine, kiểm tra timezone/event ordering. |
| Ticket chuyển kênh hỗ trợ | Có đổi SLA priority hoặc due_at? | Xác định policy effective-at và reason. |
| Business hours, cuối tuần, ngày lễ | 24 giờ lịch khác 24 giờ làm việc | Có holiday calendar và giờ địa phương. |
| Tỷ lệ SLA cho priority khác nhau | Không cùng deadline | Tính breach theo `resolved_at>due_at` từng case thay vì ngưỡng 24h cố định. |

## 6. Chốt data contract trước khi so sánh hai kỳ

### 6.1. Một bản ghi phân tích phải trả lời đúng một câu hỏi

Để tính P50/P95 cho case đã đóng, cần:

```text
analysis_grain = tenant_id + canonical_case_id
period_source = created/cohort date OR resolved date (choose one)
duration_definition = resolved_at - created_at
duration_unit = elapsed calendar hours
case_eligibility = final resolved, valid timestamps, agreed scope
sla_rule = late iff resolved_at > due_at
as_of_at = fixed event-time/reporting snapshot
percentile_method = PERCENTILE_CONT linear
comparison = W1 vs W2 on comparable populations
```

**Phải chọn cohort theo `created_at` hay `resolved_at`.** Chọn *resolved in week* có thể gây bias: case lâu từ tuần trước sẽ xuất hiện trong tuần này, trong khi case khó bắt đầu tuần này chưa đóng sẽ không được tính. Chọn *created in week* có thể làm thiếu duration cuối cùng nếu chưa đủ maturity. Không có cách duy nhất phù hợp cả SLA breach và distribution của resolved cases — nên báo rõ cả grain lẫn cohort.

### 6.2. Đơn vị thời gian và múi giờ

Với timestamp timezone-aware:

\[
\operatorname{hours}
=\frac{\operatorname{UTC}(resolved\_at)
-\operatorname{UTC}(created\_at)}{3600}.
\]

Múi giờ địa phương có ích để phân nhóm theo ngày vận hành, nhưng **hiệu elapsed-time phải đo cùng một trục thời gian thực**. Không lấy hiệu `HOUR(resolved)-HOUR(created)` nếu yêu cầu đi qua nửa đêm.

Ví dụ: bắt đầu **23:00**, hoàn thành **01:00 ngày hôm sau**; elapsed time = **2 giờ**, không phải `1-23=-22` giờ.

**Không chuyển 25 giờ sang đơn vị “1 ngày 1 giờ” trong một bảng rồi quên quy đổi khi so deadline 24 giờ**. Tất cả đầu vào phải cùng đơn vị.

### 6.3. Định nghĩa case đủ điều kiện

Một tập điều kiện minh họa:

- Có `canonical_case_id` đã qua dedup.
- `created_at` hợp lệ; `resolved_at` hợp lệ nếu case đã đóng.
- Case thuộc đúng phạm vi dịch vụ, tenant, priority và khu vực muốn so.
- Đã chốt xử lý rejected/spam/duplicate/merged/reopened.
- SLA 24 giờ **cùng một chính sách** trên W1 và W2.
- Không có thay đổi tự động `resolved_at` khi ticket chuyển queue.
- Snapshot của cả hai kỳ đã có **cùng mức maturity**, hoặc phân tích censoring thích hợp.

**Đừng chỉ dùng `status='DONE'` hiện tại để tái tạo W1** nếu một case từng CLOSED nhưng được mở lại; cần trạng thái có hiệu lực tại snapshot và chính sách final-resolution.

### 6.4. Kiểm soát cơ cấu trước khi so KPIs

Trong vận hành thật, mỗi case có thể thuộc nhóm:

- Priority `P1/P2/P3`.
- Danh mục vấn đề (billing, identity, booking, listing).
- Tự động hóa/nhân viên giải quyết.
- Khu vực, đối tác, ngôn ngữ.
- Kênh tiếp nhận và giờ nhận trong ngày.
- Số lần chuyển nhóm/đang chờ bên thứ ba.

Nếu W2 có **nhiều case đơn giản hơn**, median/P95 chung có thể giảm dù thời gian xử lý trong từng nhóm không đổi. Vì vậy khi so sánh cần **báo cả overall và within-segment**, cân nhắc standardization hoặc mô hình hồi quy/quantile regression nếu phù hợp, và giải thích thay đổi mix.

**Không điều chỉnh bừa các biến phát sinh sau khi áp dụng quy trình** nếu mục tiêu là đo causal impact; một số biến như số lần chuyển queue có thể là **trung gian tác động**. Với phân tích mô tả, vẫn có thể dùng để drill-down nhưng phải nêu ý nghĩa.

### 6.5. Maturity và độ tươi dữ liệu

Một báo cáo ngày 10/11 về case mở ngày 09/11 **chưa thể biết P95 thời gian hoàn thành cuối của chúng**. Hệ thống nên lưu:

- `report_as_of_at`.
- `event_ingestion_watermark_at`.
- `cohort_start_at` và `cohort_end_at`.
- `sla_policy_version` và `time_calendar_version`.
- `n_created`, `n_closed`, `n_open` và `n_due_matured`.
- `exclusion_reason` và `data_quality_flag`.

Nếu source event đến trễ/backdated, phải version báo cáo hoặc ghi rõ restatement. Không coi `ingested_at` là thời điểm resolve thực nếu có `resolved_at` đáng tin.

## 7. SQL PostgreSQL: tạo dữ liệu giả định và tính KPI

### 7.1. Tạo đúng 40 case đã giải quyết bằng TEMP VIEW

Các đoạn sau sử dụng **PostgreSQL**, không đọc bảng thật. Cần chạy **mục 7.1 trước** trong một phiên SQL rồi tiếp tục các truy vấn khác. `WITH ORDINALITY` tạo khóa giả định từ **vị trí đã sắp xếp**, không biểu thị thứ tự thời gian case được nhận.

```sql
CREATE TEMP VIEW toy_resolved_cases AS
SELECT
    'W1'::text AS period,
    ('W1-' || LPAD(u.ord::text,2,'0'))
        AS canonical_case_id,
    u.duration_h::double precision AS duration_h
FROM UNNEST(ARRAY[
    2,3,3,4,4,5,5,6,6,7,
    7,8,8,9,10,12,16,22,30,90
]::double precision[])
WITH ORDINALITY AS u(duration_h,ord)
UNION ALL
SELECT
    'W2'::text AS period,
    ('W2-' || LPAD(u.ord::text,2,'0'))
        AS canonical_case_id,
    u.duration_h::double precision AS duration_h
FROM UNNEST(ARRAY[
    2,3,3,4,4,5,5,6,6,7,
    7,8,8,9,10,12,14,18,20,38
]::double precision[])
WITH ORDINALITY AS u(duration_h,ord);

SELECT
    period,
    COUNT(*) AS n,
    COUNT(DISTINCT canonical_case_id)
        AS unique_case_ids,
    MIN(duration_h) AS min_h,
    MAX(duration_h) AS max_h,
    SUM(duration_h) AS sum_h
FROM toy_resolved_cases
GROUP BY period
ORDER BY period;
```

Kỳ vọng:

| Period | `n` | `unique_case_ids` | Min (h) | Max (h) | Sum (h) |
|---|---:|---:|---:|---:|---:|
| **W1** | **20** | **20** | **2** | **90** | **257** |
| **W2** | **20** | **20** | **2** | **38** | **189** |

**Không dùng `COUNT(DISTINCT duration_h)`** để suy số case: các case có thể có cùng thời gian xử lý hợp lệ, như 3 hoặc 7 giờ trong bảng.

### 7.2. Truy vấn mean, median, P95 và late rate

```sql
SELECT
    period,
    COUNT(*) AS n_cases,
    ROUND(AVG(duration_h)::numeric,2)
        AS mean_h,
    PERCENTILE_CONT(0.5)
        WITHIN GROUP (ORDER BY duration_h)
        AS median_h,
    ROUND(
        (PERCENTILE_CONT(0.95)
          WITHIN GROUP (ORDER BY duration_h)
        )::numeric,2
    ) AS p95_cont_h,
    PERCENTILE_DISC(0.95)
        WITHIN GROUP (ORDER BY duration_h)
        AS p95_disc_h,
    MAX(duration_h) AS max_h,
    COUNT(*) FILTER (WHERE duration_h > 24)
        AS late_cases,
    ROUND(
        100*AVG((duration_h > 24)::int),
        2
    ) AS late_rate_pct,
    ROUND(
        100*AVG((duration_h <= 24)::int),
        2
    ) AS on_time_pct,
    SUM(GREATEST(duration_h-24,0))
        AS excess_delay_hours
FROM toy_resolved_cases
GROUP BY period
ORDER BY period;
```

Kết quả dự kiến:

| Metric | W1 | W2 |
|---|---:|---:|
| `n_cases` | 20 | 20 |
| `mean_h` | **12,85** | **9,45** |
| `median_h` | **7** | **7** |
| `p95_cont_h` | **33** | **20,90** |
| `p95_disc_h` | **30** | **20** |
| `max_h` | **90** | **38** |
| `late_cases` | **2** | **1** |
| `late_rate_pct` | **10,00** | **5,00** |
| `on_time_pct` | **90,00** | **95,00** |
| `excess_delay_hours` | **72** | **14** |

**Đừng dùng `AVG(duration_h > 24)` trực tiếp trong PostgreSQL** vì AVG trên boolean không hợp lệ; ép `::int` hoặc dùng `COUNT(*) FILTER` rồi chia cho mẫu số không bằng 0.

### 7.3. Tự tính P95 nearest-rank bằng ROW_NUMBER

```sql
WITH ordered AS (
    SELECT
        period,
        duration_h,
        ROW_NUMBER() OVER (
            PARTITION BY period
            ORDER BY duration_h,canonical_case_id
        ) AS r,
        COUNT(*) OVER (
            PARTITION BY period
        ) AS n
    FROM toy_resolved_cases
)
SELECT
    period,
    MAX(n) AS n,
    CEIL(MAX(n)*0.95) AS nearest_rank,
    MAX(duration_h) FILTER (
        WHERE r=CEIL(n*0.95)
    ) AS p95_rank_h
FROM ordered
GROUP BY period
ORDER BY period;
```

Kỳ vọng: mỗi kỳ `n=20`, `nearest_rank=19`, P95 rank **W1=30**, **W2=20**.

**Tie-breaking bằng `canonical_case_id` chỉ nhằm có thứ tự xác định giữa các case cùng `duration_h`**; không thay giá trị phân vị nếu thời gian của các ties bằng nhau. Trong sản xuất, không cần dùng order ID như biến giải thích thời gian.

### 7.4. Liệt kê chính xác case trễ

```sql
SELECT
    period,canonical_case_id,duration_h,
    GREATEST(duration_h-24,0)
        AS hours_beyond_sla
FROM toy_resolved_cases
WHERE duration_h > 24
ORDER BY period,duration_h;
```

Kỳ vọng:

| Period | Case ID | Duration (h) | Vượt hạn (h) |
|---|---|---:|---:|
| W1 | `W1-19` | 30 | 6 |
| W1 | `W1-20` | 90 | 66 |
| W2 | `W2-20` | 38 | 14 |

**Không diễn giải W1-19 và W2-19 là cùng một khách hay case được ghép**: số thứ hạng xuất phát từ dữ liệu sắp xếp, không có causal pairing.

### 7.5. Độ nhạy với outlier 90 giờ

```sql
WITH changed AS (
    SELECT
        canonical_case_id,
        CASE
          WHEN canonical_case_id='W1-20'
          THEN 40::double precision
          ELSE duration_h
        END AS duration_h
    FROM toy_resolved_cases
    WHERE period='W1'
)
SELECT
    COUNT(*) AS n,
    AVG(duration_h) AS mean_h,
    PERCENTILE_CONT(0.5)
      WITHIN GROUP (ORDER BY duration_h)
      AS median_h,
    PERCENTILE_CONT(0.95)
      WITHIN GROUP (ORDER BY duration_h)
      AS p95_cont_h,
    PERCENTILE_DISC(0.95)
      WITHIN GROUP (ORDER BY duration_h)
      AS p95_rank_h,
    COUNT(*) FILTER (WHERE duration_h>24)
      AS late_cases
FROM changed;
```

Kỳ vọng: **n=20**, mean **10,35 giờ**, median **7 giờ**, P95 cont **30,5 giờ**, P95 rank **30 giờ**, late cases **2**. Đây là **một kịch bản độ nhạy**, không được ghi đè dữ liệu gốc hoặc gọi là bước “làm sạch” hợp lệ khi chưa điều tra sự kiện 90 giờ.

### 7.6. Tạo hai case mở (tình huống riêng) để kiểm tra cohort đã đến hạn

Để minh họa, giữ **20 case W2 đã giải quyết**, giả định **cả 20 đều đã có `due_at≤as_of_at`**. Thêm hai case đang mở:

- `W2-O21`: đã chờ 25 giờ, quá hạn.
- `W2-O22`: mới chờ 12 giờ, chưa đến hạn.

```sql
WITH w2_closed AS (
    SELECT
        canonical_case_id,
        'RESOLVED'::text AS case_state,
        duration_h,
        TRUE AS due_matured,
        (duration_h>24) AS is_breached
    FROM toy_resolved_cases
    WHERE period='W2'
),
open_additions AS (
    SELECT
        'W2-O21'::text AS canonical_case_id,
        'OPEN'::text AS case_state,
        NULL::double precision AS duration_h,
        TRUE AS due_matured,
        TRUE AS is_breached
    UNION ALL
    SELECT
        'W2-O22',
        'OPEN',
        NULL::double precision,
        FALSE,
        FALSE
),
all_cases AS (
    SELECT * FROM w2_closed
    UNION ALL
    SELECT * FROM open_additions
)
SELECT
    COUNT(*) AS all_cases,
    COUNT(*) FILTER (WHERE due_matured)
       AS matured_cases,
    COUNT(*) FILTER (
      WHERE due_matured AND is_breached
    ) AS matured_breaches,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE due_matured AND is_breached
      ) / NULLIF(
        COUNT(*) FILTER (WHERE due_matured),0
      ),
      2
    ) AS matured_late_rate_pct
FROM all_cases;
```

Kỳ vọng: `all_cases=22`, `matured_cases=21`, `matured_breaches=2`, `matured_late_rate_pct=9,52`.

**Trong production không được hardcode `due_matured` hoặc `is_breached` theo cảm tính.** Chúng phải suy từ `due_at`, `resolved_at` và `as_of_at`; SQL chỉ mô phỏng tình huống độc lập đã được mô tả ở mục 5.2.

### 7.7. Truy vấn khung dùng timestamp thật

Giả sử một bảng **curated** `case_snapshot` đã có **một dòng trên `tenant_id,canonical_case_id,as_of_at`**:

```sql
-- Khung logic, không chạy nếu chưa có schema curated.
WITH scoped AS (
  SELECT
    canonical_case_id,
    created_at,
    resolved_at,
    due_at,
    report_as_of_at,
    EXTRACT(
      EPOCH FROM (resolved_at-created_at)
    )/3600.0 AS duration_h,
    (
      due_at <= report_as_of_at
    ) AS due_matured,
    (
      due_at <= report_as_of_at
      AND (
        resolved_at IS NULL
        OR resolved_at > due_at
      )
    ) AS breached_at_snapshot
  FROM case_snapshot
  WHERE tenant_id = :tenant_id
    AND report_as_of_at = :as_of_at
    AND created_at >= :cohort_start
    AND created_at < :cohort_end
    AND sla_policy_version = :policy_version
)
SELECT
  COUNT(*) AS created_cases,
  COUNT(*) FILTER (
    WHERE resolved_at IS NOT NULL
  ) AS closed_cases,
  COUNT(*) FILTER (
    WHERE due_matured
  ) AS matured_cases,
  COUNT(*) FILTER (
    WHERE due_matured AND breached_at_snapshot
  ) AS matured_breaches,
  100.0*COUNT(*) FILTER (
    WHERE due_matured AND breached_at_snapshot
  )/NULLIF(
    COUNT(*) FILTER (WHERE due_matured),0
  ) AS matured_late_rate_pct
FROM scoped;
```

**Chốt kỹ cách tính SLA đối với case đóng sớm khi deadline chưa tới:** ví dụ này chỉ xét cohort **đã tới `due_at`**, để không lẫn các case đang mở chưa đủ cơ hội vi phạm. Một KPI “SLA outcome đã xác định” có thể dùng denominator khác nếu gồm case đóng sớm, nhưng **không được đổi mẫu số ngầm khi so W1 với W2**.

### 7.8. Những quality gates SQL cần có

```sql
SELECT
    period,
    COUNT(*) AS rows,
    COUNT(DISTINCT canonical_case_id)
        AS distinct_ids,
    COUNT(*) FILTER (
      WHERE duration_h IS NULL OR duration_h < 0
    ) AS invalid_duration_rows,
    COUNT(*) FILTER (WHERE duration_h > 24)
        AS late_cases,
    COUNT(*) FILTER (WHERE duration_h <= 24)
        AS on_time_cases
FROM toy_resolved_cases
GROUP BY period
ORDER BY period;
```

Kỳ vọng mỗi kỳ `rows=distinct_ids=20`, `invalid_duration_rows=0` và `late_cases+on_time_cases=20`. **Trước khi publish**, cần đối chiếu số case đầu vào, số case bị loại và denominator của late rate. Không thay missing duration thành `0` khi thống kê phân vị.

## 8. Python/pandas: tái tạo đủ ba KPI

Các đoạn mã sau dùng **Python 3, pandas và NumPy**; phần đồ thị dùng matplotlib. Toàn bộ dữ liệu được khai báo **ngay trong bài** và không phụ thuộc file ngoài. Chạy các mục theo thứ tự khi thực hành. **Worker không thực thi Python trong bước viết Markdown này**.

### 8.1. Tạo một DataFrame có đúng 40 case

```python
import math
import numpy as np
import pandas as pd

observed = {
    "W1": [
        2,3,3,4,4,5,5,6,6,7,
        7,8,8,9,10,12,16,22,30,90
    ],
    "W2": [
        2,3,3,4,4,5,5,6,6,7,
        7,8,8,9,10,12,14,18,20,38
    ],
}

rows = [
    {
        "period": period,
        "case_id": f"{period}-{rank:02d}",
        "duration_h": float(hours),
    }
    for period, values in observed.items()
    for rank, hours in enumerate(values, start=1)
]
df = pd.DataFrame(rows)
SLA_H = 24.0

assert len(df) == 40
assert df["case_id"].is_unique
assert df.groupby("period").size().to_dict() == {
    "W1":20,"W2":20
}
assert df["duration_h"].notna().all()
assert np.isfinite(df["duration_h"]).all()
assert df["duration_h"].ge(0).all()
assert df.groupby("period")["duration_h"].sum().to_dict() == {
    "W1":257.0,"W2":189.0
}

print(df)
```

**Các ID `W1-01` tới `W2-20` chỉ định danh case toy, không phải thứ tự gửi yêu cầu theo thời gian**. Không dựa vào mã case để suy hiệu quả trước/sau ở cấp khách hàng.

### 8.2. Hàm nearest-rank và bảng KPI theo kỳ

```python
def nearest_rank_quantile(values, probability):
    a = np.sort(np.asarray(values,dtype=float))
    if len(a) == 0:
        return np.nan
    if not 0 < probability <= 1:
        raise ValueError("probability must be in (0,1]")
    position = math.ceil(probability*len(a)) - 1
    return float(a[position])

def describe_case_durations(values, sla_hours=24.0):
    a = np.asarray(values,dtype=float)
    assert len(a)>0
    assert np.isfinite(a).all()
    late = a > sla_hours
    return {
        "n":len(a),
        "sum_hours":float(a.sum()),
        "mean_h":float(a.mean()),
        "median_h":float(np.median(a)),
        "p95_linear_h":float(
            np.quantile(a,.95,method="linear")
        ),
        "p95_rank_h":nearest_rank_quantile(a,.95),
        "max_h":float(a.max()),
        "late_cases":int(late.sum()),
        "late_rate":float(late.mean()),
        "on_time_rate":float((a<=sla_hours).mean()),
        "excess_delay_h":float(
            np.maximum(a-sla_hours,0).sum()
        ),
    }

stats = {
    period:describe_case_durations(values,SLA_H)
    for period,values in observed.items()
}
kpis = pd.DataFrame.from_dict(
    stats,orient="index"
)

assert np.allclose(
    kpis["mean_h"].to_numpy(),
    [12.85,9.45]
)
assert np.allclose(
    kpis["median_h"].to_numpy(),
    [7,7]
)
assert np.allclose(
    kpis["p95_linear_h"].to_numpy(),
    [33,20.9]
)
assert np.allclose(
    kpis["p95_rank_h"].to_numpy(),
    [30,20]
)
assert kpis["late_cases"].to_dict() == {
    "W1":2,"W2":1
}
assert np.allclose(
    kpis["late_rate"].to_numpy(),
    [.10,.05]
)
assert np.allclose(
    kpis["excess_delay_h"].to_numpy(),
    [72,14]
)

print(kpis.round(3))
```

**NumPy `np.quantile(method="linear")`** là cách tính linear dùng trong bài (NumPy phiên bản hỗ trợ tham số `method`). Với pandas, `Series.quantile(.95,interpolation="linear")` cho cùng kết quả ở toy. Không thay nearest-rank thành `np.quantile(...,method="nearest")` một cách tùy tiện: “nearest” theo các thư viện có thể có quy ước chỉ số khác **nearest-rank `ceil(pn)`**.

### 8.3. Đối chiếu bằng pandas groupby

```python
df["late"] = df["duration_h"].gt(SLA_H)
df["excess_delay_h"] = (
    df["duration_h"]-SLA_H
).clip(lower=0)

report = df.groupby("period").agg(
    cases=("case_id","nunique"),
    mean_h=("duration_h","mean"),
    median_h=("duration_h","median"),
    p95_h=(
        "duration_h",
        lambda x:x.quantile(.95,interpolation="linear")
    ),
    late_cases=("late","sum"),
    late_rate=("late","mean"),
    max_h=("duration_h","max"),
    excess_delay_h=("excess_delay_h","sum"),
)

assert report.loc["W1","cases"]==20
assert report.loc["W2","cases"]==20
assert np.isclose(
    report.loc["W1","p95_h"],33
)
assert np.isclose(
    report.loc["W2","p95_h"],20.9
)
assert np.isclose(
    report.loc["W1","late_rate"],.10
)
assert np.isclose(
    report.loc["W2","late_rate"],.05
)

print(report)
```

**Đừng dùng `groupby("period").count()` trên cột có missing duration mà không kiểm tra**: số case và số duration non-null có thể khác. Với số liệu thật, báo **denominator**, số missing, số case mở và số loại khỏi scope.

### 8.4. Bảng chênh lệch W2 trừ W1

```python
changes = (
    report.loc["W2",[
        "mean_h","median_h","p95_h",
        "late_cases","late_rate",
        "max_h","excess_delay_h"
    ]]
    -
    report.loc["W1",[
        "mean_h","median_h","p95_h",
        "late_cases","late_rate",
        "max_h","excess_delay_h"
    ]]
)

assert np.isclose(changes["mean_h"],-3.4)
assert np.isclose(changes["median_h"],0)
assert np.isclose(changes["p95_h"],-12.1)
assert changes["late_cases"]==-1
assert np.isclose(changes["late_rate"],-.05)
assert np.isclose(changes["excess_delay_h"],-58)

late_rate_diff_pp = 100*changes["late_rate"]
mean_relative_change = (
    report.loc["W2","mean_h"]
    /report.loc["W1","mean_h"]-1
)

assert np.isclose(late_rate_diff_pp,-5)
assert np.isclose(
    mean_relative_change,-3.4/12.85
)

print(changes)
print("Late-rate difference, percentage points:",
      late_rate_diff_pp)
print("Mean relative change:",mean_relative_change)
```

**`late_rate` đang là tỷ lệ 0–1**, nên đổi sang phần trăm bằng `×100` và sang **điểm phần trăm** bằng `100×(p_2−p_1)`. Không lấy một chênh `-0.05` rồi gọi là “−0,05%”.

### 8.5. Test đúng hạn khi bằng 24 giờ

```python
boundary = np.array([
    24.0,
    24.0+1/3600,
    23.999,
],dtype=float)

late_mask = boundary > 24
assert late_mask.tolist() == [
    False,True,False
]

start = pd.Timestamp("2026-11-10T09:00:00+07:00")
due = start+pd.Timedelta(hours=24)
on_time = due
one_second_late = due+pd.Timedelta(seconds=1)

assert on_time <= due
assert one_second_late > due

print("Boundary tests PASS")
```

**Trong hệ thống thực, đừng làm tròn duration thành số giờ nguyên trước khi so SLA**: một case **24h00m01s** có thể bị làm tròn về 24h và được phân loại nhầm là đúng hạn. So timestamp chuẩn trước, chỉ làm tròn giờ khi hiển thị.

### 8.6. Plot phân phối nhưng không che tail

```python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(9,5))
for period,values in observed.items():
    sorted_values=np.sort(values)
    empirical_cdf=np.arange(
        1,len(sorted_values)+1
    )/len(sorted_values)
    ax.step(
        sorted_values,empirical_cdf,
        where="post",label=period
    )

ax.axvline(
    SLA_H,linestyle="--",
    label="SLA 24h"
)
ax.set(
    xlabel="Thời gian xử lý (giờ lịch)",
    ylabel="Tỷ lệ tích lũy các case đã giải quyết",
    title="ECDF: W1 và W2 (n=20 mỗi kỳ)",
    ylim=(0,1.03),
)
ax.legend()
plt.tight_layout()
plt.show()
```

**ECDF** giúp xem phần trăm case có thời gian xử lý ≤ một ngưỡng, đặc biệt tại **24 giờ**. Với n=20, ECDF có các bước **5 điểm phần trăm**, nên khác biệt một case đã tạo thay đổi 5 pp ở late rate. Nếu vẽ histogram, nên công bố bins và tránh cắt trục X dưới 90 giờ mà không nói vì sao.

### 8.7. Độ nhạy thay case 90 giờ thành 40 giờ

```python
w1_adjusted=np.asarray(
    observed["W1"],dtype=float
).copy()
w1_adjusted[-1]=40
adjusted=describe_case_durations(
    w1_adjusted,SLA_H
)

assert adjusted["n"]==20
assert np.isclose(
    adjusted["mean_h"],10.35
)
assert np.isclose(
    adjusted["median_h"],7
)
assert np.isclose(
    adjusted["p95_linear_h"],30.5
)
assert np.isclose(
    adjusted["p95_rank_h"],30
)
assert adjusted["late_cases"]==2
assert np.isclose(
    adjusted["late_rate"],.10
)

print(adjusted)
```

**Đây chỉ là hypothetical sensitivity**. Không được thay raw 90h thành 40h hoặc winsorize dữ liệu thực khi không có chủ đích và chính sách được duyệt. Nếu winsorize để xây một metric robust phụ, phải **giữ KPI SLA gốc song song**.

### 8.8. Độ nhạy xóa case 90 giờ — không dùng làm báo cáo chính

```python
w1_without_max=np.asarray(
    observed["W1"][:-1],
    dtype=float
)
reduced=describe_case_durations(
    w1_without_max,SLA_H
)

assert reduced["n"]==19
assert np.isclose(
    reduced["mean_h"],167/19
)
assert np.isclose(
    reduced["median_h"],7
)
assert np.isclose(
    reduced["p95_linear_h"],22.8
)
assert np.isclose(
    reduced["p95_rank_h"],30
)
assert reduced["late_cases"]==1
assert np.isclose(
    reduced["late_rate"],1/19
)

print(reduced)
```

**Đổi cả số quan sát n và phân phối** làm P95 linear từ 33 xuống 22,8 và late rate từ 10% xuống khoảng 5,26%. Nếu người phân tích **lọc case lâu nhất** mà không báo denominator và lý do loại, họ có thể khiến KPI cải thiện giả tạo.

### 8.9. Case mở: đừng trộn age với resolution duration

```python
closed_w2=df.loc[
    df["period"].eq("W2"),
    ["case_id","duration_h","late"],
].copy()

closed_w2["state"]="RESOLVED"
closed_w2["due_matured"]=True
closed_w2["breached"]=closed_w2["late"]

open_cases=pd.DataFrame([
    {
        "case_id":"W2-O21",
        "duration_h":np.nan,
        "state":"OPEN",
        "due_matured":True,
        "breached":True,
        "age_h":25.0,
    },
    {
        "case_id":"W2-O22",
        "duration_h":np.nan,
        "state":"OPEN",
        "due_matured":False,
        "breached":False,
        "age_h":12.0,
    },
])

all_w2=pd.concat(
    [closed_w2,open_cases],
    ignore_index=True,
)
matured=all_w2.loc[
    all_w2["due_matured"]
]

assert len(all_w2)==22
assert len(matured)==21
assert int(matured["breached"].sum())==2
assert np.isclose(
    matured["breached"].mean(),2/21
)
assert np.isclose(
    closed_w2["late"].mean(),1/20
)

print({
    "resolved_only_late_rate":
        closed_w2["late"].mean(),
    "matured_late_rate":
        matured["breached"].mean(),
    "matured_denominator":len(matured),
})
```

**Không tính `np.quantile(all_w2["age_h"].fillna(...))` như time-to-resolution**: 25h và 12h là **tuổi hiện tại** của case mở, không phải duration hoàn tất. Với censored data cần phương pháp phù hợp hoặc chỉ tiêu backlog riêng.

## 9. R base: thống kê độc lập và kiểm tra giới hạn

Ví dụ dưới dùng **base R** để người học tái tạo kết quả mà không cần đọc file ngoài. Chạy các đoạn R theo thứ tự; Worker **không thực thi R hoặc QA chuyên môn trong lượt viết bài này**.

### 9.1. Tạo hai vector thời gian và kiểm tra số liệu nguồn

```r
w1 <- c(
  2,3,3,4,4,5,5,6,6,7,
  7,8,8,9,10,12,16,22,30,90
)
w2 <- c(
  2,3,3,4,4,5,5,6,6,7,
  7,8,8,9,10,12,14,18,20,38
)
sla_h <- 24

stopifnot(
  length(w1)==20L,
  length(w2)==20L,
  sum(w1)==257,
  sum(w2)==189,
  all(w1>=0),
  all(w2>=0)
)

toy_cases <- data.frame(
  period=rep(c("W1","W2"),each=20),
  case_id=c(
    sprintf("W1-%02d",1:20),
    sprintf("W2-%02d",1:20)
  ),
  duration_h=c(w1,w2),
  stringsAsFactors=FALSE
)
stopifnot(
  nrow(toy_cases)==40L,
  !anyDuplicated(toy_cases$case_id)
)

print(toy_cases)
```

**Nhắc lại:** Hai vector W1/W2 được sắp theo duration; **không phải 20 cặp yêu cầu được match**. Vì vậy không tính chênh `w2-w1` rồi hiểu mỗi giá trị là thời gian một khách hàng được rút ngắn.

### 9.2. Hàm P95 nearest-rank

```r
nearest_rank <- function(x,probability) {
  stopifnot(
    length(x)>0L,
    all(is.finite(x)),
    probability>0,
    probability<=1
  )
  sorted <- sort(x)
  r <- ceiling(length(sorted)*probability)
  sorted[[r]]
}

stopifnot(
  nearest_rank(w1,.95)==30,
  nearest_rank(w2,.95)==20
)

print(c(
  W1_p95_rank=nearest_rank(w1,.95),
  W2_p95_rank=nearest_rank(w2,.95)
))
```

**R `quantile(type=7)` là định nghĩa nội suy tuyến tính theo vị trí `(n−1)p`** dùng trong bài. Nearest-rank ở đây **không đồng nghĩa** mặc định với mọi lựa chọn `type` khác của hàm R.

### 9.3. Tạo bảng KPI có cùng định nghĩa

```r
describe_durations <- function(x,deadline=24) {
  stopifnot(
    length(x)>0L,
    all(is.finite(x))
  )
  c(
    n=length(x),
    sum_h=sum(x),
    mean_h=mean(x),
    median_h=median(x),
    p95_cont_h=as.numeric(
      quantile(x,.95,type=7,names=FALSE)
    ),
    p95_rank_h=nearest_rank(x,.95),
    max_h=max(x),
    late_cases=sum(x>deadline),
    late_rate=mean(x>deadline),
    on_time_rate=mean(x<=deadline),
    excess_delay_h=sum(pmax(x-deadline,0))
  )
}

summary_r <- rbind(
  W1=describe_durations(w1,sla_h),
  W2=describe_durations(w2,sla_h)
)

stopifnot(
  isTRUE(all.equal(
    unname(summary_r[,"mean_h"]),
    c(12.85,9.45)
  )),
  identical(
    unname(summary_r[,"median_h"]),
    c(7,7)
  ),
  isTRUE(all.equal(
    unname(summary_r[,"p95_cont_h"]),
    c(33,20.9)
  )),
  identical(
    unname(summary_r[,"p95_rank_h"]),
    c(30,20)
  ),
  identical(
    unname(summary_r[,"late_cases"]),
    c(2,1)
  ),
  isTRUE(all.equal(
    unname(summary_r[,"late_rate"]),
    c(.1,.05)
  )),
  identical(
    unname(summary_r[,"excess_delay_h"]),
    c(72,14)
  )
)

print(round(summary_r,3))
```

**R trả `late_rate` là tỷ lệ 0–1, không phải 0–100**. Trong báo cáo hiển thị `×100`, và khi lấy W2 trừ W1 phải nói đơn vị **điểm phần trăm**.

### 9.4. So sánh chênh lệch và mức thay đổi tương đối

```r
delta <- (
  summary_r["W2",] -
  summary_r["W1",]
)

stopifnot(
  isTRUE(all.equal(
    unname(delta["mean_h"]),-3.4
  )),
  isTRUE(all.equal(
    unname(delta["median_h"]),0
  )),
  isTRUE(all.equal(
    unname(delta["p95_cont_h"]),-12.1
  )),
  isTRUE(all.equal(
    unname(delta["late_rate"]),-.05
  ))
)

p95_reduction_pct <- (
  1 - summary_r["W2","p95_cont_h"] /
      summary_r["W1","p95_cont_h"]
)*100

late_difference_pp <- (
  summary_r["W2","late_rate"] -
  summary_r["W1","late_rate"]
)*100

stopifnot(
  abs(p95_reduction_pct-36.6666667)<1e-5,
  isTRUE(all.equal(
    unname(late_difference_pp),-5
  ))
)

print(delta)
print(c(
  p95_reduction_pct=p95_reduction_pct,
  late_difference_pp=late_difference_pp
))
```

**Khi lấy `1 - W2/W1`**, nhận một tỷ lệ cải thiện có dấu **dương** nếu W2 nhỏ hơn. Khi lấy `W2−W1`, nhận delta **âm**. Cần ghi rõ quy ước dấu, tránh bảng này ghi “P95 improved −36,7%” còn bảng khác ghi “+36,7% improvement” mà không chú thích.

### 9.5. Độ nhạy thay max 90 thành 40 giờ trong R

```r
w1_adjusted <- w1
w1_adjusted[20] <- 40

adjusted <- describe_durations(
  w1_adjusted,sla_h
)

stopifnot(
  adjusted[["n"]]==20,
  isTRUE(all.equal(
    adjusted[["mean_h"]],10.35
  )),
  adjusted[["median_h"]]==7,
  isTRUE(all.equal(
    adjusted[["p95_cont_h"]],30.5
  )),
  adjusted[["p95_rank_h"]]==30,
  adjusted[["late_cases"]]==2
)

print(adjusted)
```

**Thay outlier chỉ để học độ nhạy; không thay giá trị thật trong production.** Nếu 90 giờ là thời gian xử lý hợp lệ, nó phải xuất hiện trong SLA và báo cáo tail.

### 9.6. Độ nhạy xóa max 90 giờ trong R

```r
w1_without_max <- w1[-20]
removed <- describe_durations(
  w1_without_max,sla_h
)

stopifnot(
  removed[["n"]]==19,
  isTRUE(all.equal(
    removed[["mean_h"]],167/19
  )),
  removed[["median_h"]]==7,
  isTRUE(all.equal(
    removed[["p95_cont_h"]],22.8
  )),
  removed[["p95_rank_h"]]==30,
  removed[["late_cases"]]==1,
  isTRUE(all.equal(
    removed[["late_rate"]],1/19
  ))
)

print(removed)
```

**Xóa một case dài có thể làm `n`, P95 và late rate đổi mạnh.** Chỉ loại case nếu có bằng chứng và policy đủ rõ; luôn báo số dòng bị loại và lý do.

### 9.7. Tạo bảng case mở và matured denominator trong R

```r
resolved_w2 <- data.frame(
  case_id=sprintf("W2-%02d",1:20),
  state=rep("RESOLVED",20),
  duration_h=w2,
  due_matured=rep(TRUE,20),
  breached=(w2>24),
  stringsAsFactors=FALSE
)

open_w2 <- data.frame(
  case_id=c("W2-O21","W2-O22"),
  state=c("OPEN","OPEN"),
  duration_h=c(NA_real_,NA_real_),
  due_matured=c(TRUE,FALSE),
  breached=c(TRUE,FALSE),
  stringsAsFactors=FALSE
)

all_w2 <- rbind(resolved_w2,open_w2)
matured <- all_w2[
  all_w2$due_matured,
  ,drop=FALSE
]

stopifnot(
  nrow(all_w2)==22L,
  nrow(matured)==21L,
  sum(matured$breached)==2L,
  isTRUE(all.equal(
    mean(matured$breached),2/21
  )),
  isTRUE(all.equal(
    mean(resolved_w2$breached),1/20
  ))
)

print(c(
  closed_only=mean(resolved_w2$breached),
  matured_cohort=mean(matured$breached)
))
```

**Case W2-O22 chưa đến hạn không nằm trong matured denominator**. Nếu chuyển định nghĩa sang “tất cả yêu cầu được tạo” hoặc “tất cả yêu cầu có outcome đã xác định”, cần xây lại logic và gắn nhãn phù hợp, không tái sử dụng con số `2/21` như một tỉ lệ chung.

### 9.8. Trực quan hóa đuôi phải bằng R base

```r
plot(
  ecdf(w1),
  verticals=TRUE,
  do.points=TRUE,
  xlim=range(c(w1,w2)),
  ylim=c(0,1),
  main="Empirical CDF thoi gian xu ly (toy)",
  xlab="Thoi gian (gio lich)",
  ylab="Ty le case <= thoi gian"
)
lines(
  ecdf(w2),
  verticals=TRUE,
  do.points=FALSE,
  lty=2
)
abline(v=sla_h,lty=3)
legend(
  "bottomright",
  legend=c("W1","W2","SLA 24h"),
  lty=c(1,2,3)
)
```

**Trục X phải bao phủ được 90 giờ** nếu muốn người học thấy tail. Khi dùng log scale, ghi rõ log và ý nghĩa của khoảng cách; với các case duration 0, phải có quy tắc xử lý trước khi lấy log.

## 10. Độ bất định khi n chỉ bằng 20

### 10.1. Mức giảm một case trễ có ý nghĩa thế nào?

Ta quan sát:

- W1: **2/20=10%** trễ.
- W2: **1/20=5%** trễ.

Điều đó là **một case trễ ít hơn** trong mỗi tập 20 case, nhưng với số lượng nhỏ, ước lượng tỷ lệ trễ của **quần thể tương lai** còn bất định lớn. Không thể từ `10%→5%` suy chắc rằng hệ thống đã giảm **một nửa xác suất trễ hạn lâu dài**.

**Không phải mọi phép so sánh KPI mô tả đều cần p-value** nếu đây là toàn bộ case được báo cáo trong hai kỳ. Tuy nhiên khi muốn suy rộng ra những kỳ khác hoặc quyết định hiệu quả quy trình, phải xét **biến động ngẫu nhiên, case mix, censoring, thay đổi workload và sự phụ thuộc giữa case**.

### 10.2. Wilson interval cho một tỷ lệ trễ

Nếu tạm giả định các case là phép thử Bernoulli **độc lập và có cùng xác suất trễ `p` trong mỗi nhóm**, với `k` case trễ trên `n` case, Wilson interval xấp xỉ 95% dùng `z=1,96`:

\[
\hat p=\frac{k}{n},
\quad
a=1+\frac{z^2}{n},
\]

\[
\operatorname{center}
=\frac{\hat p+z^2/(2n)}{a},
\]

\[
\operatorname{halfwidth}
=\frac{z}{a}
\sqrt{
\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}
}.
\]

Interval:

\[
\boxed{
[\operatorname{center}-\operatorname{halfwidth},
\operatorname{center}+\operatorname{halfwidth}]
}.
\]

Ở hai nhóm toy, xấp xỉ:

| Giai đoạn | Trễ/20 | Point estimate | Wilson 95% CI, xấp xỉ |
|---|---:|---:|---|
| **W1** | 2/20 | **10%** | **2,8% đến 30,1%** |
| **W2** | 1/20 | **5%** | **0,9% đến 23,6%** |

**Không diễn giải khoảng Wilson này là độ bất định của một census lịch sử đã ghi nhận**: nó chỉ có ý nghĩa dưới mô hình lấy mẫu/tổng thể tương lai phù hợp. Nếu các case được xử lý theo cùng nhân viên, ca làm hoặc đợt hệ thống lỗi, giả định độc lập có thể sai.

**Hai khoảng CI chồng lấn không tự là một kiểm định chính thức của chênh hai tỷ lệ.** Muốn quyết định chênh lệch có ý nghĩa thống kê hay không cần phương pháp cho **hai nhóm** (ví dụ exact test hoặc mô hình phù hợp với thiết kế), và vẫn không giải quyết được confounding.

### 10.3. Python: hàm Wilson không cần SciPy

```python
def wilson_interval(k, n, z=1.96):
    if n<=0 or k<0 or k>n:
        raise ValueError("invalid k or n")
    p=k/n
    a=1+z*z/n
    center=(p+z*z/(2*n))/a
    half=z/a*np.sqrt(
        p*(1-p)/n +
        z*z/(4*n*n)
    )
    return center-half,center+half

ci_w1=wilson_interval(2,20)
ci_w2=wilson_interval(1,20)

assert np.isclose(ci_w1[0],.0279,atol=.0002)
assert np.isclose(ci_w1[1],.3010,atol=.0002)
assert np.isclose(ci_w2[0],.0089,atol=.0002)
assert np.isclose(ci_w2[1],.2361,atol=.0002)

print({
    "W1_Wilson95":ci_w1,
    "W2_Wilson95":ci_w2,
})
```

**Kết quả đủ để minh họa bất định**, không dùng nó làm điều kiện phê duyệt một quy trình khi dữ liệu có censoring, case mix hoặc cluster dependence chưa được xử lý.

### 10.4. R base: Wilson cho W1/W2

```r
wilson_interval <- function(k,n,z=1.96) {
  stopifnot(n>0,k>=0,k<=n)
  p <- k/n
  a <- 1+z^2/n
  center <- (p+z^2/(2*n))/a
  half <- z/a*sqrt(
    p*(1-p)/n + z^2/(4*n^2)
  )
  c(lower=center-half,upper=center+half)
}

ci_w1 <- wilson_interval(2,20)
ci_w2 <- wilson_interval(1,20)

stopifnot(
  abs(ci_w1[1]-.0279)<.0002,
  abs(ci_w1[2]-.3010)<.0002,
  abs(ci_w2[1]-.0089)<.0002,
  abs(ci_w2[2]-.2361)<.0002
)

print(rbind(W1=ci_w1,W2=ci_w2))
```

**Với n=20, một case thêm/bớt làm tỷ lệ trễ đổi 5 điểm phần trăm.** Không dùng phần trăm với nhiều chữ số thập phân để tạo cảm giác ước lượng rất chính xác.

### 10.5. Bootstrap P95: minh họa độ nhạy của đuôi

Đối với hai nhóm đã giải quyết và **giả định mỗi nhóm có case độc lập, phân phối ổn định**, có thể bootstrap từng nhóm bằng resample có hoàn lại và tính chênh P95. Mục đích là minh họa biến động của ước lượng, **không khẳng định một CI bootstrap là đáng tin chỉ với 20 case**.

```python
rng=np.random.default_rng(2026)
N_BOOT=5000

sample_w1=np.asarray(observed["W1"],dtype=float)
sample_w2=np.asarray(observed["W2"],dtype=float)

boot_w1=rng.choice(
    sample_w1,size=(N_BOOT,len(sample_w1)),
    replace=True
)
boot_w2=rng.choice(
    sample_w2,size=(N_BOOT,len(sample_w2)),
    replace=True
)

boot_p95_w1=np.quantile(
    boot_w1,.95,axis=1,method="linear"
)
boot_p95_w2=np.quantile(
    boot_w2,.95,axis=1,method="linear"
)
boot_delta=boot_p95_w2-boot_p95_w1
bootstrap_interval=np.quantile(
    boot_delta,[.025,.975]
)

assert len(boot_delta)==N_BOOT
assert np.all(np.isfinite(boot_delta))
assert bootstrap_interval[0] <= bootstrap_interval[1]

print("Observed delta P95 (h):",
      20.9-33)
print("Illustrative bootstrap percentile interval (h):",
      bootstrap_interval)
```

**Không đưa sẵn một CI bootstrap “chuẩn” bằng số cố định trong bài**, vì kết quả phụ thuộc seed, thuật toán, tập mẫu và có thể rất kém ổn định khi P95 nằm gần max. Chạy nhiều seed, kiểm tra ảnh hưởng của case 90 giờ và dùng dữ liệu nhiều tuần hơn nếu mục tiêu là suy luận bền vững.

### 10.6. Vì sao bootstrap hoặc một p-value không giải quyết được mọi vấn đề?

Ngay cả khi p-value rất nhỏ (không phải trường hợp được chứng minh ở đây), một so sánh W1→W2 còn có thể bị sai vì:

- W2 ít case phức tạp hơn.
- W1 có một đợt mất dịch vụ hoặc ngày lễ.
- W2 nhận ít yêu cầu hơn, năng lực nhân viên dư thừa.
- Case cực lâu W2 vẫn đang mở, nên chưa xuất hiện trong resolved-only P95.
- Chính sách loại thời gian hold/due_at thay đổi.
- Định nghĩa `resolved_at` đổi sau khi tích hợp hệ thống hỗ trợ.

**Bước tiếp theo là thiết kế một phân tích công bằng**, không chỉ chọn một phép kiểm định.

## 11. Khi cơ cấu yêu cầu thay đổi: tránh nhầm cải thiện do mix

### 11.1. Một tình huống phân tầng giả định bổ sung

Giả sử case được gắn nhãn độ khó **ngay khi tiếp nhận**, không suy ra từ thời gian hoàn thành:

| Giai đoạn | Loại yêu cầu | Tổng case | Case trễ | Tỷ lệ trễ trong nhóm |
|---|---|---:|---:|---:|
| **W1** | Dễ | **10** | **0** | **0%** |
| **W1** | Phức tạp | **10** | **2** | **20%** |
| **W2** | Dễ | **15** | **0** | **0%** |
| **W2** | Phức tạp | **5** | **1** | **20%** |

**Đây là minh họa phân tầng riêng**, được xây để **khớp tổng số case 20/20 và số trễ 2/1** của bảng chính; bộ 40 duration ban đầu **không chứa nhãn độ khó**, nên không được tuyên bố chúng đã được quan sát hoặc kiểm định. Nếu triển khai thật, nhãn phải được ghi **trước** khi quan sát outcome.

Tổng:

\[
\operatorname{LateRate}_{W1}
=\frac{0+2}{10+10}
=10\%.
\]

\[
\operatorname{LateRate}_{W2}
=\frac{0+1}{15+5}
=5\%.
\]

Nhưng **tỷ lệ trễ bên trong cả hai nhóm không đổi**:

- Dễ: **0% → 0%**.
- Phức tạp: **20% → 20%**.

**Mức giảm tổng từ 10% xuống 5% hoàn toàn có thể do tỷ trọng case phức tạp giảm từ 50% xuống 25%**, chứ không do xử lý nhanh hơn bên trong từng nhóm. Đây là lý do không được dùng overall late rate như chứng minh causal process improvement.

### 11.2. Standardize theo mix chung để so công bằng

Giữ cơ cấu tham chiếu **50% Dễ và 50% Phức tạp** cho cả hai kỳ:

\[
\operatorname{StdLateRate}_{W1}
=0{,}5(0\%)+0{,}5(20\%)
=\boxed{10\%}.
\]

\[
\operatorname{StdLateRate}_{W2}
=0{,}5(0\%)+0{,}5(20\%)
=\boxed{10\%}.
\]

Như vậy:

- **Raw overall:** W1=10%, W2=5%.
- **Standardized (same mix):** W1=10%, W2=10%.

Tương tự, **median/P95 của toàn bộ kỳ không bằng trung bình gia quyền của median/P95 từng nhóm**. Quantiles là thống kê **phi tuyến**: để chuẩn hóa phân vị, cần xây **phân phối hỗn hợp có trọng số** hoặc dùng phương pháp phân tích phù hợp, không cộng `0,5×P95_{\mathrm{Dễ}}+0,5×P95_{\mathrm{Phức\ tạp}}` rồi coi là overall P95 chuẩn hóa.

### 11.3. Code Python minh họa chuẩn hóa late rate

```python
case_mix=pd.DataFrame([
    ("W1","Easy",10,0),
    ("W1","Complex",10,2),
    ("W2","Easy",15,0),
    ("W2","Complex",5,1),
],columns=[
    "period","complexity","n","late"
])

case_mix["late_rate"]=(
    case_mix["late"]/case_mix["n"]
)

raw=case_mix.groupby("period").apply(
    lambda x:x["late"].sum()/x["n"].sum(),
)

reference_mix={
    "Easy":.5,
    "Complex":.5,
}
case_mix["std_weight"]=(
    case_mix["complexity"].map(reference_mix)
)
std=case_mix.groupby("period").apply(
    lambda x:(
        x["late_rate"]*x["std_weight"]
    ).sum(),
)

assert np.isclose(raw.loc["W1"],.10)
assert np.isclose(raw.loc["W2"],.05)
assert np.isclose(std.loc["W1"],.10)
assert np.isclose(std.loc["W2"],.10)

print(pd.DataFrame({
    "raw_late_rate":raw,
    "standardized_late_rate":std
}))
```

**Pandas compatibility note:** `DataFrameGroupBy.apply` chạy ở nhiều phiên bản nhưng có thể phát cảnh báo thay đổi hành vi về cột group key trong pandas mới. Mục 11.4 cho bản **vectorized/groupby sum** tương đương, không phụ thuộc `apply`. Cách tính quan trọng hơn API cụ thể.

### 11.4. Viết lại Python không phụ thuộc groupby.apply

```python
grouped_counts=case_mix.groupby("period")[
    ["n","late"]
].sum()
raw_alt=(
    grouped_counts["late"]/
    grouped_counts["n"]
)

case_mix["weighted_late_rate"]=(
    case_mix["late_rate"]
    *case_mix["std_weight"]
)
std_alt=case_mix.groupby("period")[
    "weighted_late_rate"
].sum()

assert raw_alt.to_dict()=={
    "W1":.1,"W2":.05
}
assert np.allclose(std_alt.values,[.1,.1])
print(pd.DataFrame({
    "raw":raw_alt,
    "standardized":std_alt
}))
```

**Ưu tiên bản vectorized này** nếu không chắc phiên bản pandas, nhưng nhớ rằng **nhãn độ khó là data giả định bổ sung**, không phải dữ liệu thật của 40 case ban đầu.

### 11.5. R base: tính tỷ lệ standardized

```r
mix <- data.frame(
  period=c("W1","W1","W2","W2"),
  complexity=c(
    "Easy","Complex","Easy","Complex"
  ),
  n=c(10,10,15,5),
  late=c(0,2,0,1),
  stringsAsFactors=FALSE
)
mix$rate <- mix$late/mix$n
mix$std_weight <- .5
mix$weighted_rate <- mix$rate*mix$std_weight

raw_by_period <- tapply(
  mix$late,mix$period,sum
)/tapply(
  mix$n,mix$period,sum
)
std_by_period <- tapply(
  mix$weighted_rate,mix$period,sum
)

stopifnot(
  isTRUE(all.equal(
    unname(raw_by_period),c(.1,.05)
  )),
  isTRUE(all.equal(
    unname(std_by_period),c(.1,.1)
  ))
)
print(rbind(
  raw=raw_by_period,
  standardized=std_by_period
))
```

### 11.6. Khi nên phân tầng và khi không?

Nên xem phân tầng nếu:

- Priority, category và channel có thể thay đổi giữa kỳ.
- Một số nhóm có SLA deadline khác nhau.
- Có nhiều agent/nhóm vận hành với backlog khác nhau.
- W1/W2 có seasonality hoặc mix thị trường khác nhau.

Nhưng cần chú ý:

- **Cỡ mẫu trong từng nhóm** có thể còn nhỏ hơn 20; P95 cấp phân khúc dễ rất bất ổn.
- Không định nghĩa “case phức tạp” bằng **case có thời gian >24 giờ**, bởi đó là dùng outcome để gắn nhãn giải thích.
- Causal adjustment phải dựa trên **biến trước khi can thiệp**, không kiểm soát bừa biến trung gian.
- Nếu mục tiêu KPI vận hành là **trải nghiệm toàn bộ khách hàng theo đúng mix thực**, overall rate vẫn quan trọng; standardized rate chỉ là góc nhìn bổ sung để so điều kiện tương đương.

## 12. SLA threshold thay đổi có thể làm thông điệp đổi khác

### 12.1. Phân tích ba ngưỡng trong chính 40 duration gốc

Giữ nguyên dữ liệu W1/W2, chỉ thay deadline như một phép nhạy:

| Deadline `d` | Điều kiện trễ | W1 trễ/20 | W2 trễ/20 | Chênh W2−W1 |
|---|---|---:|---:|---:|
| **12 giờ** | `T>12` | **4/20=20%** | **4/20=20%** | **0 pp** |
| **24 giờ** | `T>24` | **2/20=10%** | **1/20=5%** | **−5 pp** |
| **48 giờ** | `T>48` | **1/20=5%** | **0/20=0%** | **−5 pp** |

Ở 12 giờ, W1 trễ **16,22,30,90** và W2 trễ **14,18,20,38** — mỗi nhóm đều **4 case**. Vì vậy, **đổi SLA từ 24 giờ sang 12 giờ khiến late rate trông như không cải thiện**, dù bộ duration không đổi và P95 W2 vẫn thấp hơn.

**Không diễn giải đây là ba hợp đồng SLA thật.** Chúng là ba giả định trên cùng dữ liệu nhằm chứng minh vì sao **late rate phụ thuộc threshold**, trong khi median/P95 không phụ thuộc threshold.

### 12.2. SQL: tính đồng thời các ngưỡng trên cùng một bảng

```sql
WITH thresholds AS (
    SELECT UNNEST(ARRAY[12,24,48])::double precision
        AS deadline_h
)
SELECT
    c.period,
    d.deadline_h,
    COUNT(*) AS n,
    COUNT(*) FILTER (
      WHERE c.duration_h>d.deadline_h
    ) AS late_cases,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE c.duration_h>d.deadline_h
      )/NULLIF(COUNT(*),0),
      2
    ) AS late_rate_pct
FROM toy_resolved_cases c
CROSS JOIN thresholds d
GROUP BY c.period,d.deadline_h
ORDER BY d.deadline_h,c.period;
```

**Trong thực tế SLA có thể thay theo priority/customer tier**, khi ấy dùng `due_at` hoặc deadline theo từng case. Không dùng chung `d=24` cho nhóm P1 có SLA 2 giờ và nhóm P3 có SLA 48 giờ.

### 12.3. Python và R: kiểm tra sensitivity

```python
threshold_table=pd.DataFrame([
    {
        "deadline_h":deadline,
        "W1_late":int(
            (np.asarray(observed["W1"])>deadline).sum()
        ),
        "W2_late":int(
            (np.asarray(observed["W2"])>deadline).sum()
        ),
    }
    for deadline in (12,24,48)
])

assert threshold_table["W1_late"].tolist()==[4,2,1]
assert threshold_table["W2_late"].tolist()==[4,1,0]
print(threshold_table)
```

```r
deadline_rates <- data.frame(
  deadline_h=c(12,24,48),
  W1_late=vapply(
    c(12,24,48),
    function(d) sum(w1>d),
    numeric(1)
  ),
  W2_late=vapply(
    c(12,24,48),
    function(d) sum(w2>d),
    numeric(1)
  )
)
stopifnot(
  identical(deadline_rates$W1_late,c(4,2,1)),
  identical(deadline_rates$W2_late,c(4,1,0))
)
print(deadline_rates)
```

## 13. Đưa so sánh vào báo cáo và khuyến nghị kinh doanh

### 13.1. Một scorecard không che phân phối

| Nhóm thông tin | Nội dung cần báo | Giá trị toy |
|---|---|---|
| **Population** | Đơn vị case, 20 case đã giải quyết mỗi kỳ | W1 n=20, W2 n=20 |
| **Measurement** | Calendar end-to-end elapsed hours | `resolved_at−created_at` |
| **Typical experience** | Median/P50 | **7→7 giờ** |
| **High-tail experience** | P95 nội suy linear | **33→20,9 giờ** |
| **Alternative quantile** | P95 nearest-rank | **30→20 giờ** |
| **Policy outcome** | Deadline 24 giờ, breach nếu `>24` | **10%→5%** |
| **Frequency** | Số case breach | **2→1** |
| **Severity** | Tổng giờ vượt 24 | **72→14 giờ** |
| **Mean** | Thời gian trung bình | **12,85→9,45 giờ** |
| **Coverage** | Open cases, cohort maturity | Chưa tính trong 40 case chính |
| **Uncertainty** | Cỡ mẫu nhỏ, CI và case mix | Chưa đủ bằng chứng causal |

**Nên hiển thị P50, P95 và tỷ lệ trễ cạnh nhau**, thay vì chọn một chỉ số thuận lợi nhất. Với dữ liệu có phần đuôi dài, cả ba chỉ số mang thông tin độc lập.

### 13.2. Một biểu đồ thực hành hữu ích

Báo cáo định kỳ có thể gồm:

1. **Đường ECDF hoặc boxplot** cho phân phối duration ở W1/W2, có đường tham chiếu deadline.
2. **Trend theo tuần** của median và P95 trên cùng thuật toán và cùng scope, với số lượng case mỗi điểm.
3. **Late rate theo priority/case category** và tổng rate; nếu mix thay đổi, báo thêm standardized rate.
4. **Backlog aging** của case đang mở, nhất là số quá hạn và age P95 của **open backlog** (phải gắn nhãn là tuổi backlog, không gọi là resolution P95).
5. **DQ panel** về missing timestamps, reopen, duplicates, case loại và nguồn dữ liệu trễ.

**Không so P95 của case đã đóng với P95 tuổi backlog bằng cùng một nhãn**. Hai phân phối có đơn vị thời gian giống nhau nhưng mô tả hai hiện tượng khác nhau.

### 13.3. Một đoạn executive summary mẫu

> “Trên bộ dữ liệu **giả định** gồm **20 case đã giải quyết mỗi giai đoạn**, thời gian end-to-end tính bằng **giờ lịch**, median giữ nguyên **7 giờ** giữa W1 và W2. Tuy nhiên, **P95 nội suy tuyến tính** giảm từ **33 giờ xuống 20,9 giờ** (−12,1 giờ), trong khi **P95 nearest-rank** giảm từ 30 xuống 20 giờ; thuật toán phân vị phải được giữ nhất quán. Với SLA minh họa **24 giờ**, case trễ giảm từ **2/20 (10%) xuống 1/20 (5%)**, tức giảm **5 điểm phần trăm**. Tổng giờ xử lý quá ngưỡng giảm từ **72 xuống 14 giờ**, cho thấy phần đuôi bị kéo dài ít hơn trong mẫu đã giải quyết. Mean cũng giảm từ **12,85 xuống 9,45 giờ**, nhưng median không đổi nên không thể nói case điển hình được xử lý nhanh hơn. Kết quả này chưa tính case còn mở; một ví dụ bổ sung có một case mở quá hạn khiến matured SLA rate W2 thành **2/21≈9,52%**. Vì cỡ mẫu nhỏ và chưa kiểm tra case mix/seasonality, cần thêm dữ liệu, kiểm toán backlog và phân tích theo priority trước khi quy kết thay đổi là tác động của cải tiến quy trình.”

**Đoạn báo cáo có đầy đủ đơn vị, mẫu số, phương pháp và giới hạn**, không nói “95% hồ sơ luôn xử lý trong 20,9 giờ” như một cam kết tuyệt đối.

### 13.4. Một nhận định sai và cách sửa

**Sai:** “Median bằng nhau nghĩa là W2 không cải thiện.”

**Sửa:** “Median W2 bằng W1, nhưng phần đuôi cao và tỷ lệ vi phạm SLA trong tập case đã hoàn thành thấp hơn. Cần xét thêm case mở và mix trước khi kết luận toàn diện.”

**Sai:** “P95 W2=20,9 giờ, vì vậy không có case nào trễ hạn 24 giờ.”

**Sửa:** “W2 vẫn có một case 38 giờ, tỷ lệ trễ 5%. P95 không phải max.”

**Sai:** “W2 giảm 50% tỷ lệ trễ nên thay đổi quy trình đã làm giảm một nửa rủi ro trễ hạn.”

**Sửa:** “Observed resolved-case late rate giảm tương đối 50% trên 20 case mỗi kỳ, nhưng đây là chênh một case. Muốn suy tác động cần mẫu lớn, population tương đương, kiểm soát confounding và/hoặc thiết kế đối chứng.”

### 13.5. Kế hoạch phân tích thực tế theo DATA_ANALYTICS

Một kế hoạch có thể được phê duyệt theo thứ tự:

**Bước 1 — Khóa câu hỏi:** “Khách được giải quyết trong 24 giờ hay không?”, “Phần đuôi W2 có giảm?”, hay “Một cải tiến quy trình có tạo hiệu quả nhân quả?” Đây là các câu hỏi khác nhau.

**Bước 2 — Khóa dữ liệu:** chọn canonical case, created/resolved timestamps, cohort, severity, SLA policy, timezone và trạng thái còn mở.

**Bước 3 — Kiểm tra chất lượng:** uniqueness, negative/zero durations, missing resolve, event-time vs ingest-time, reopen, priority changes và source refresh.

**Bước 4 — Mô tả:** báo n, P50/P95 theo một thuật toán, mean, max, breach rate, excess delay và backlog.

**Bước 5 — Kiểm tra độ nhạy:** đổi deadline theo policy minh họa, xem outlier, nhóm độ khó/priority, cửa sổ thời gian, maturity và phân vị khác.

**Bước 6 — Xử lý bất định:** Wilson/CI cho tỷ lệ, bootstrap hoặc phương pháp phù hợp với P95, kiểm tra cluster dependence; không đặt mục tiêu suy luận quá mức khi n nhỏ.

**Bước 7 — Quyết định:** nếu mục tiêu là giảm waiting time, ưu tiên điều tra các nguyên nhân của case tail và xây đo lường follow-up. Nếu muốn **causal effect**, chọn thiết kế rollout có đối chứng, staggered deployment hoặc A/B ở mức phù hợp với spillover và năng lực vận hành.

### 13.5a. Sơ đồ luồng phân tích có kiểm tra mẫu số

```mermaid
flowchart TD
    A["Case intake và effective SLA policy"] --> B["Khóa canonical case ID, created_at, due_at"]
    B --> C["Snapshot as-of + DQ: timezone, duplicate, reopen"]
    C --> D{"Case đã resolved?"}
    D -->|Có| E["Resolution duration: resolved-created"]
    D -->|Không| F["Open age và overdue; không gán resolved duration"]
    E --> G["Resolved-only: n, mean, P50, P95, late >24h"]
    F --> H["Matured-cohort SLA: due_at <= as-of"]
    E --> H
    G --> I["Kiểm tra percentile method và case-mix"]
    H --> I
    I --> J["Uncertainty: n, Wilson/Bootstrap, censoring"]
    J --> K["Báo W1 vs W2, limitations và bước kiểm định kế tiếp"]
```

**Hai nhánh được giữ riêng:** nhánh resolved-only đo **phân phối thời gian hoàn tất**, nhánh matured cohort đo **SLA deadline** có tính cả case mở đã quá hạn. Ghép hai nhánh khi báo cáo tổng hợp nhưng **không trộn duration chưa quan sát vào P95**.

### 13.6. Gợi ý tìm gốc rễ của phần đuôi chậm

Với ba case trễ trong toy (W1: 30,90; W2:38), một workflow triage hợp lý:

- Rà `case_id`, danh mục, priority, nguồn, ngày nhận và case owner.
- Kiểm tra số lần chuyển queue/escalation và thời gian waiting.
- Phân tách elapsed time thành waiting và handling nếu có event intervals đủ tin cậy.
- Kiểm tra ngày cuối tuần, lỗi hệ thống, sự cố đối tác và các batch xử lý thủ công.
- Ghi nguyên nhân theo taxonomy đã thống nhất để phân biệt lỗi dữ liệu và chậm thực.

**Không kết luận “90 giờ do agent xử lý chậm” chỉ từ total elapsed time.** Có thể phần lớn là chờ khách, chờ chủ nhà hoặc tác vụ hệ thống; cần thêm dữ liệu để quy trách nhiệm.

### 13.7. Từ mô tả đến giả thuyết nhân quả

Nếu áp một quy trình ưu tiên mới ở W2, câu hỏi causal có thể là:

\[
\tau=
E[Y_i(1)-Y_i(0)],
\]

trong đó `Y_i` có thể là thời gian hoàn thành, breach indicator hoặc trải nghiệm khách, và `1/0` là **được/không được áp quy trình** với một đơn vị can thiệp hợp lệ.

Để ước lượng:

- Xác định **đơn vị phân bổ** (case, agent, team, thời gian) và nguy cơ spillover.
- Xác định eligibility/priority **trước intervention**.
- Tránh chỉ phân tích case đã đóng nếu treatment ảnh hưởng xác suất case được đóng trước snapshot.
- Dùng outcome window và censoring policy nhất quán.
- Có guardrails: customer satisfaction, reopen rate, first-contact resolution, workload agent, backlog, fairness.
- Nếu không thể ngẫu nhiên hóa, cân nhắc quasi-experiment đáng tin và kiểm tra giả định.

**Không diễn giải trực tiếp `\Delta P95=-12,1h` hoặc `\Delta LateRate=-5pp` là causal treatment effect** trên hai nhóm quan sát chưa được kiểm soát.

## 14. Những lỗi thường gặp

| Sai lầm | Vì sao sai? | Sửa như thế nào? |
|---|---|---|
| Coi mean là “thời gian điển hình” duy nhất | Outlier 90h kéo mean W1 lên 12,85 | Báo median cùng mean/P95 |
| Chỉ báo median | Bỏ qua cải thiện đuôi cao | Bổ sung P95/late rate/max |
| Coi P95 là max | W2 P95 20,9 nhưng max 38 | Báo cả P95 và max |
| Coi P95 20,9 nghĩa không có case nào >24 | Vẫn có W2-20 mất 38h | Kiểm tra `COUNT(T>24)` |
| So P95 linear với nearest-rank mà không nói method | W1 33 vs 30, W2 20,9 vs 20 | Khóa percentile algorithm |
| Dùng nearest-rank nhưng gọi nó là `np.quantile(method="nearest")` | Các thư viện không luôn dùng cùng rank rule | Tự dùng `ceil(pn)` hoặc tài liệu hóa API |
| Coi giảm 5 pp như giảm 5% tương đối | Thực tế 10%→5% là −5pp hay −50% tương đối | Báo đúng loại thay đổi |
| Coi giảm 50% rate là chứng minh hiệu quả | Chỉ khác một case trên mẫu n20 | Xem bất định, case mix, thiết kế đối chứng |
| Dùng `T>=24` khi policy trễ là `T>24` | Case đúng 24h bị đánh trễ | Test boundary 24h và 24h+1s |
| Làm tròn duration trước khi so SLA | 24h00m01s có thể thành 24h | So timestamp chính xác trước |
| Tính 24 giờ bằng difference của hai giờ trong ngày | Qua nửa đêm sẽ ra âm/sai | Dùng elapsed UTC timestamps |
| Trộn giờ lịch với giờ làm việc | Deadline và P95 không cùng đồng hồ | Có business calendar hoặc thống nhất calendar elapsed |
| Lấy `AVG(agent_handling)` so với `P95(end-to-end)` như cùng metric | Không cùng start/end semantics | Ghi rõ định nghĩa duration |
| Dùng raw events làm case rows | Case có nhiều messages, join fan-out | Dedup về canonical case |
| Lấy `COUNT(DISTINCT duration_h)` thành số case | Nhiều case cùng duration | Đếm distinct case IDs |
| Biến missing resolve thành 0 giờ | Làm median/P95 giả tạo nhanh | Coi là open/censored hoặc DQ issue |
| Cho OPEN age=25h thành resolved duration=25h | Không biết cuối cùng bao lâu | Tách backlog aging và resolved duration |
| Bỏ open overdue khỏi SLA cohort đã đến hạn | Báo late rate W2 đẹp hơn thực | Dùng policy matured cohort |
| Đưa open chưa đến hạn vào denominator matured | Hạ tỷ lệ breach giả tạo | Chỉ đưa case đủ eligibility |
| Dùng P95 từ case resolved khi tỷ lệ đóng case khác nhau | Survivorship/selection bias | Báo coverage/censoring, survival analysis nếu cần |
| Xóa case 90h vì “outlier” không có lý do | Late rate từ 10% xuống 5,26%, P95 từ33 xuống22,8 | Giữ valid case, điều tra root cause |
| So P95 tháng với n quá nhỏ mà không nói độ bất định | P95 bị chi phối bởi giá trị 19/20 | Báo n, bootstrap/sensitivity và guardrails |
| Tăng % precision rất nhiều khi n20 | Tạo cảm giác dữ liệu chắc chắn | Báo số case trễ và interval cùng % |
| Nhầm W1 sorted rank và W2 sorted rank là matched cases | Không có cặp khách/case | Không dùng paired test từ thứ hạng |
| Gán độ khó dựa trên duration outcome | Điều chỉnh biến kết quả, gây bias | Dùng priority/complexity tại intake |
| Coi overall late rate giảm đồng nghĩa từng nhóm cải thiện | Mix dễ/khó có thể đổi | Phân tầng/standardize với giải thích |
| Lấy trung bình gia quyền P95 các nhóm thành overall P95 | Quantile phi tuyến | Xây mixture distribution có trọng số |
| Coi chuẩn hóa mix là causal adjustment đầy đủ | Confounding khác còn tồn tại | Kiểm tra assumptions và design |
| Gắn late rate toàn kỳ với SLA theo priority khác nhau | Ngưỡng 24h không áp chung | Dùng due_at từng case |
| Gắn `created_at` sai timezone hoặc event ingest time | Duration sai, negative hoặc sai cohort | Audit event-time/source timestamps |
| Đổi policy SLA giữa W1 và W2 nhưng không version | Late-rate trend sai nghĩa | Ghi `sla_policy_version` |
| Chọn riêng KPI có cải thiện để báo | Selection/cherry-picking | Scorecard median, P95, late, coverage |
| Kết luận P95 giảm là khách hài lòng hơn | Không có satisfaction/reopen data | Theo dõi CSAT, reopening, quality |
| Kết luận tăng năng lực agent từ end-to-end hours | Elapsed waiting không phải effort | Đo agent handling/occupancy riêng |
| Diễn giải Wilson CI như xác suất cố định của lịch sử | CI dựa trên mô hình lấy mẫu | Nêu assumptions, mục tiêu suy rộng |
| Coi CI overlap là kiểm định chênh hai nhóm | Không thay thế hai-sample test | Dùng kiểm định/mô hình đúng thiết kế |
| Gọi thay đổi W1→W2 là causal process effect | Có thể có confounding, seasonality | Thiết kế experiment/quasi-experiment |

## 15. Bài tập tự luyện

**Bài 1–13, 18–20** dùng **bộ số liệu 20 case W1 và 20 case W2** ở mục 3; các giả định phụ được nêu rõ ở đề. **Bài 14** là ví dụ case mở bổ sung ở mục 5.2, **Bài 15** là ví dụ phân tầng độc lập ở mục 11.1, **Bài 16–17** là các câu hỏi data quality/method. **Không cộng gộp các kịch bản thay đổi mẫu hoặc SLA như thể là một tập dữ liệu thứ ba.**

### Bài 1 — Xác định đúng metric

Viết định nghĩa của **end-to-end resolution time**, **median**, **P95** và **late rate với deadline 24 giờ**. Tại sao không thể thay agent handling time cho end-to-end duration?

### Bài 2 — Mean và tổng giờ xử lý

Tính tổng thời gian và trung bình của 20 case ở W1/W2. Tính mức giảm mean bằng giờ và tỷ lệ tương đối so với W1.

### Bài 3 — Median/P50

Tại sao trung vị của W1 và W2 cùng bằng 7 giờ dù case lâu nhất rất khác nhau? Viết rõ hai thứ hạng được dùng.

### Bài 4 — P95 nội suy tuyến tính

Với n=20, tính vị trí `h=(n−1)×0,95`. Dùng thời gian ở vị trí 19 và 20 để tính P95 linear cho W1/W2, cùng chênh lệch tuyệt đối.

### Bài 5 — P95 nearest-rank

Tính `r=\lceil0,95n\rceil`; tìm P95 theo thứ hạng ở W1/W2. Giải thích tại sao các số này khác P95 linear.

### Bài 6 — Đếm vi phạm SLA

SLA trễ nếu **`T>24`**, không tính đúng `24` là trễ. Liệt kê case durations vi phạm ở mỗi kỳ, số lượng, late rate và on-time rate.

### Bài 7 — Điểm phần trăm khác % tương đối

Late rate giảm từ 10% xuống 5%. Tính thay đổi bằng **điểm phần trăm**, giảm tương đối bằng **phần trăm** và khác biệt số case trễ.

### Bài 8 — Median và P95 nói gì?

Một người nói: “W2 có median 7 giờ giống W1 nên không có thay đổi đáng kể ở phần chờ lâu.” Dùng ít nhất ba số liệu phản biện. Có được kết luận W2 cải thiện chắc chắn về lâu dài không?

### Bài 9 — Tổng giờ vượt hạn

Định nghĩa `ExcessDelay=max(0,T−24)`. Tính tổng giờ vượt SLA ở W1 và W2, rồi so với số case vi phạm.

### Bài 10 — Thay SLA threshold (ba phép nhạy riêng)

Không đổi dữ liệu nhưng thử ngưỡng **12 giờ**, **24 giờ** và **48 giờ**; vi phạm nếu `T>d`. Tính W1/W2 late rate cho từng ngưỡng. Vì sao median/P95 giữ nguyên?

### Bài 11 — Thay 90 giờ thành 40 giờ (kịch bản riêng)

Trong W1, giữ 20 case và thay đúng case 90 giờ bằng 40 giờ. Tính mean, median, P95 linear, P95 rank và late rate. Vì sao không tự gọi thao tác này là “làm sạch dữ liệu”?

### Bài 12 — Xóa case 90 giờ (kịch bản riêng)

Giả sử loại hẳn case 90 giờ, W1 còn 19 case. Tính mean, median, P95 linear, P95 rank và late rate. So sự thay đổi với bài 11 để thấy ảnh hưởng của việc đổi mẫu số.

### Bài 13 — Test điều kiện đúng 24 giờ

Một case xử lý đúng **24h00m00s** và case khác **24h00m01s**. Với policy `resolved_at>created_at+24h` mới bị trễ, case nào vi phạm? Tại sao không được làm tròn duration về giờ nguyên trước khi đánh dấu SLA?

### Bài 14 — Case mở bổ sung và matured cohort

Ngoài 20 case W2 đã giải quyết, có một case mở **25 giờ** và một case mở **12 giờ**. Giả định tất cả 20 case đã đóng đều tới hạn. Tính resolved-only late rate và matured cohort late rate. Case mở chưa tới hạn có nên nằm trong mẫu số matured không?

### Bài 15 — Cơ cấu độ khó (kịch bản độc lập)

Giả sử W1 có 10 case Dễ trễ 0 và 10 case Phức tạp trễ 2; W2 có 15 case Dễ trễ 0 và 5 case Phức tạp trễ 1. Tính late rate chung, late rate từng nhóm và late rate standardized theo tỷ trọng tham chiếu **50% Dễ/50% Phức tạp**. Có bằng chứng nhóm Phức tạp được xử lý tốt hơn không?

### Bài 16 — Nhiều event trên một case

Một case có thời gian xử lý **90 giờ** nhưng ghi **5 status events**. Nếu JOIN case với events thô và coi mỗi dòng là một case trước khi tính P95/mean, chuyện gì xảy ra? Đề xuất quy tắc dữ liệu và kiểm tra để tránh.

### Bài 17 — Đổi định nghĩa ngày/đồng hồ

Một yêu cầu bắt đầu **23:00** và hoàn thành **01:00 ngày hôm sau** cùng timezone; theo giờ lịch elapsed bao lâu? Nếu SLA chỉ tính giờ làm việc, cần thêm nguồn gì? Vì sao không thể tự trừ `01−23`?

### Bài 18 — Wilson interval và suy rộng

Wilson interval 95% xấp xỉ bao nhiêu cho W1 **2/20** và W2 **1/20**? Việc hai khoảng rộng/chồng lấn cho thấy cần cẩn trọng điều gì? Có thể suy causal effect chỉ từ khoảng này không?

### Bài 19 — Phân tích sâu theo dữ liệu vận hành

Bạn là analyst và thấy median giữ nguyên, P95/late rate giảm. Hãy đề xuất **năm bước kiểm tra** trước khi khuyến nghị rollout quy trình, có cả case mix, backlog còn mở, timestamp, SLA policy và yếu tố gây nhiễu.

### Bài 20 — Viết báo cáo 8–10 câu

Viết một executive summary gồm: đối tượng phân tích, n mỗi kỳ, median/P95 linear/P95 rank/mean, deadline và late rate, mức thay đổi tuyệt đối/tương đối, số giờ vượt SLA, cảnh báo cỡ mẫu nhỏ và một bước phân tích tiếp theo. Không tự gắn nhãn “tác động nhân quả”.

## 16. Đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự tính</summary>

**Bài 1.** End-to-end resolution time là thời gian từ `created_at` tới `resolved_at` của một case đã hoàn thành, tính bằng giờ lịch theo policy. Median/P50 là giá trị giữa sau khi sắp xếp (n chẵn lấy trung bình vị trí giữa). P95 là ngưỡng phân vị thứ 95, phải công bố **linear hay nearest-rank**. Late rate trong bộ resolved cases là `COUNT(T>24)/COUNT(resolved_cases)`. Agent handling time chỉ tính thời gian nhân viên thao tác, **không bao gồm toàn bộ thời gian khách chờ**, nên không thay thế elapsed end-to-end time.

**Bài 2.** W1 tổng **257 giờ**, mean `257/20=\boxed{12,85}` giờ. W2 tổng **189 giờ**, mean `189/20=\boxed{9,45}` giờ. Chênh mean `9,45−12,85=\boxed{-3,40}` giờ, giảm tương đối `3,4/12,85≈\boxed{26,46\%}`. Tổng giờ của cả bộ case W2 thấp hơn **68 giờ**, nhưng không coi là giờ lao động agent tiết kiệm được khi elapsed time gồm cả chờ.

**Bài 3.** Mỗi nhóm n=20. Thứ hạng **10 và 11** ở cả W1 lẫn W2 đều **7 giờ**, nên median `(7+7)/2=7` giờ. Outlier 90 giờ ở vị trí 20 không ảnh hưởng trung vị. Trung vị không đổi **không chứng minh** phần đuôi hoặc SLA không đổi.

**Bài 4.** `h=(20−1)×0,95=18,05` với chỉ số từ 0, nên nội suy giữa thứ hạng 19 và 20 với trọng số 5% cho max. W1 `30+0,05(90−30)=\boxed{33}` giờ. W2 `20+0,05(38−20)=\boxed{20,9}` giờ. Chênh `20,9−33=\boxed{-12,1}` giờ (giảm khoảng **36,67%** tương đối).

**Bài 5.** `r=\lceil0,95×20\rceil=19`. P95 nearest-rank của W1 là quan sát thứ 19 **30 giờ**, của W2 là thứ 19 **20 giờ**; chênh **−10 giờ**. P95 linear nội suy thêm 5% khoảng cách tới max nên nhận **33/20,9** giờ. Phân vị là một **quy ước toán học cần version**.

**Bài 6.** W1: case **30 giờ và 90 giờ** vi phạm `T>24`, `2/20=10\%` late và `18/20=90\%` đúng hạn. W2: chỉ **38 giờ** vi phạm, `1/20=5\%` late và `19/20=95\%` đúng hạn. Một case **đúng 24 giờ** phải là đúng hạn trong policy đang dùng.

**Bài 7.** Absolute percentage-point change `5\%-10\%=\boxed{-5pp}`. Relative change `(5\%-10\%)/10\%=\boxed{-50\%}`; nói cách khác tỷ lệ trễ giảm còn **một nửa** trong mẫu quan sát. W1 có 2 case trễ, W2 có 1, tức **một case ít hơn**, không phải “giảm 5 case”.

**Bài 8.** Median hai nhóm cùng **7 giờ**, nhưng P95 linear **33→20,9** (giảm 12,1h), P95 nearest-rank **30→20** (giảm 10h), max **90→38**, late rate **10%→5%**, excess delay hours **72→14**. Vì vậy phần đuôi của **mẫu đã giải quyết** có cải thiện mô tả. Tuy nhiên chỉ có n20/kỳ, chưa xét backlog/case mix và chưa có đối chứng, nên **không kết luận chắc chắn về cải thiện dài hạn hay causal effect**.

**Bài 9.** `ExcessDelay=\max(0,T−24)`. W1: `(30−24)+(90−24)=6+66=\boxed{72}` giờ vượt ngưỡng. W2: `38−24=\boxed{14}` giờ. Số case trễ **2→1**, trong khi tổng độ trễ vượt hạn **72→14** (giảm 58 giờ, khoảng 80,56%); hai metric có ý nghĩa khác nhau và không tự là chi phí lao động.

**Bài 10.** Với `T>12`, W1 có **16,22,30,90**, W2 có **14,18,20,38**: cả hai **4/20=20%**. Với `T>24`: W1 **2/20=10%**, W2 **1/20=5%**. Với `T>48`: W1 **1/20=5%**, W2 **0/20=0%**. Vì không đổi dữ liệu, median **7/7** và P95 linear **33/20,9** giữ nguyên; chỉ late rate đổi theo deadline.

**Bài 11.** Thay một case W1 từ 90 thành 40, tổng giờ `257−50=207` nên mean `207/20=\boxed{10,35}` giờ. Median **7 giờ**, P95 linear `30+0,05(40−30)=\boxed{30,5}` giờ, nearest-rank P95 **30 giờ**, late rate **2/20=10%**. Không được tự coi 90 giờ là dữ liệu lỗi nếu nó có thể là yêu cầu hợp lệ chờ lâu; phải có bằng chứng loại/correct và policy công bố.

**Bài 12.** Nếu loại case 90 giờ, n=19 và tổng giờ `257−90=167`. Mean `167/19≈\boxed{8,79}` giờ, median **7 giờ**. `h=(19−1)×0,95=17,1` giữa quan sát thứ 18 là 22 giờ và thứ 19 là 30 giờ: `P95_{\mathrm{linear}}=22+0,1(30−22)=\boxed{22,8}` giờ. P95 nearest-rank `r=\lceil0,95×19\rceil=19` nên **30 giờ**. Late rate `1/19≈\boxed{5,26\%}`. Khác bài 11 vì **mẫu số và vị trí phân vị cùng đổi**.

**Bài 13.** Case **24h00m00s** đúng hạn theo policy `T>24`; case **24h00m01s** vi phạm. Làm tròn về giờ nguyên có thể làm case 24h00m01s thành 24h và bị phân loại sai. Nên so **`resolved_at>due_at` trên timestamp chính xác** trước khi round con số trình bày.

**Bài 14.** W2 resolved-only late rate là `1/20=\boxed{5\%}`. Case mở O21 đã chờ 25 giờ nên quá deadline; O22 mới chờ 12 giờ chưa mature. Với giả định 20 case đã đóng đều có due_at quá snapshot, tập matured có `20+1=21` case, trong đó `1+1=2` breach, `2/21≈\boxed{9,52\%}`. Không đưa O22 vào mẫu số matured. **Không biến O21 age=25h thành final resolved duration**.

**Bài 15.** W1 overall late rate `2/20=10\%`; W2 `1/20=5\%`. Trong nhóm Dễ cả hai **0%**, nhóm Phức tạp cả hai **20%**. Standardized với mix 50/50: `0,5(0\%)+0,5(20\%)=\boxed{10\%}` cho **cả W1 và W2**. Vì thế overall cải thiện có thể do **mix Dễ/Phức tạp**, không có bằng chứng tỷ lệ trễ bên trong nhóm Phức tạp tốt hơn. Nhãn phải được đo từ intake trước khi thấy duration.

**Bài 16.** Một case 90 giờ xuất hiện **5 dòng** sau JOIN với status events. Nếu mỗi dòng được tính như một case, giá trị 90h sẽ có trọng số 5 lần, khiến mean, P95, late count và denominator sai. Cần aggregate/dedup về một `canonical_case_id` và một final-resolution duration; kiểm tra `COUNT(*)=COUNT(DISTINCT canonical_case_id)` tại grain; đối soát case counts và KPI trước/sau join, và lưu event table riêng cho root-cause analysis.

**Bài 17.** Bắt đầu 23:00, đóng 01:00 hôm sau cùng timezone → **2 giờ lịch elapsed**. Nếu SLA theo giờ làm việc, cần **working-hours calendar**, timezone, ngày lễ, nghỉ cuối tuần, pause/resume intervals và policy deadlines. `01−23=-22` chỉ trừ giờ trong ngày, bỏ mất **qua nửa đêm**, nên sai.

**Bài 18.** Wilson xấp xỉ W1 **[2,8%;30,1%]**, W2 **[0,9%;23,6%]** dưới giả định case độc lập cùng xác suất trong mỗi nhóm. Các khoảng rộng vì n=20; khác biệt point estimates chưa cho một ước lượng chắc chắn về chênh hai quần thể. CI này **không loại bỏ confounding hoặc censoring** và **không suy được causal effect**. Cần thiết kế phù hợp và kiểm tra các giả định nếu muốn suy luận.

**Bài 19.** Một đáp án hợp lý: (1) **QA** grain/case IDs, negative timestamps, reopen và timezone; (2) đo **open backlog, overdue open và cohort maturity** để tránh selection bias; (3) kiểm tra **case mix** theo priority/category/intake hour và chuẩn hóa khi thích hợp; (4) xác nhận **SLA policy/threshold/percentile algorithm** không đổi giữa kỳ; (5) đánh giá calendar, staffing, system incidents, cluster dependence và bất định, nếu muốn causal effect thì xây **đối chứng** hoặc rollout phù hợp. Có thể bổ sung kiểm tra CSAT, reopen và total waiting/handling hours.

**Bài 20.** Ví dụ: “Chúng tôi so sánh **40 yêu cầu xử lý đã hoàn tất**, gồm **20 case W1 và 20 case W2**, với thời gian end-to-end tính bằng giờ lịch và cùng SLA 24 giờ. Trung vị/P50 của hai giai đoạn đều **7 giờ**, nên thời gian của case điển hình chưa thay đổi. Mean giảm từ **12,85 xuống 9,45 giờ**, chênh **−3,40 giờ (−26,46%)**. P95 nội suy tuyến tính giảm từ **33 xuống 20,9 giờ** (−12,1 giờ), còn P95 nearest-rank từ **30 xuống 20 giờ**; các thuật toán phân vị phải được ghi rõ. Với quy tắc trễ khi **`T>24h`**, tỷ lệ trễ giảm từ **2/20=10%** xuống **1/20=5%**, tương đương **−5 điểm phần trăm** hay **−50% tương đối**. Tổng giờ vượt deadline giảm **72→14 giờ**, cho thấy severity của đuôi chậm thấp hơn trong mẫu đã đóng. Tuy vậy, chỉ có 20 case mỗi kỳ và các case đang mở chưa được đưa vào phân phối resolved-only. Ví dụ có thêm một open overdue cho W2 khiến matured SLA rate thành **2/21≈9,52%**, nên cần báo cả backlog và độ mature. Trước khi quy kết cải tiến quy trình, cần kiểm tra case mix, nguồn timestamp, percentile method, staffing và sự kiện hệ thống. Kết luận hiện tại là **so sánh mô tả**, chưa phải bằng chứng tác động nhân quả.”

</details>

## Checklist xuất bản KPI thời gian xử lý

- [ ] Đã chốt **mục tiêu kinh doanh**: trải nghiệm case điển hình, phần đuôi, SLA hay causal impact.
- [ ] Đã xác định rõ **canonical case grain**, không đếm lặp raw status/message events.
- [ ] Đã chốt period/cohort dựa trên `created_at` hay `resolved_at`, không trộn hai cách.
- [ ] Đã chốt đơn vị `elapsed calendar hours` hay business hours và calendar version.
- [ ] Đã dùng timestamp có timezone, không trừ số giờ đồng hồ qua nửa đêm.
- [ ] Đã kiểm tra negative, missing, duplicate, reopen và invalid state transitions.
- [ ] Đã nêu quy tắc deadline: trễ `T>24h`; đúng 24h là đúng hạn.
- [ ] Đã thử boundary **24h00m00s** và **24h00m01s** ở precision nguồn.
- [ ] Đã công bố phân vị **linear/PERCENTILE_CONT/type7** hoặc **nearest-rank/PERCENTILE_DISC**.
- [ ] Không so các P95 khác thuật toán/mẫu số như cùng một chỉ số.
- [ ] Đã tính `n` và bảo đảm các case cùng trọng số khi không có thiết kế weighted.
- [ ] Đã tái tạo W1/W2 20 case, tổng giờ **257/189** và mean **12,85/9,45**.
- [ ] Đã đối soát median **7/7**.
- [ ] Đã đối soát P95 linear **33/20,9** và P95 rank **30/20**.
- [ ] Đã đối soát late case **2/1**, late rate **10%/5%** và chênh **−5 pp**.
- [ ] Đã đối soát on-time **90%/95%** và excess delay hours **72/14**.
- [ ] Không biến một case cực chậm nhưng hợp lệ thành “outlier bị loại” để làm đẹp KPI.
- [ ] Đã theo dõi case **OPEN**, overdue backlog và coverage/maturity.
- [ ] Không đưa age của case mở vào duration hoàn tất như quan sát đầy đủ.
- [ ] Đã chốt denominator riêng cho resolved-only và matured SLA cohort.
- [ ] Với case đang mở, đã kiểm tra timestamp `due_at` và tính chất censoring.
- [ ] Đã phân tích độ nhạy theo SLA threshold 12h/24h/48h khi phù hợp.
- [ ] Đã phân tích case mix theo priority/category và báo overall lẫn within-segment.
- [ ] Không lấy trung bình P95 các nhóm như overall P95 đã được chuẩn hóa.
- [ ] Đã báo n=20 mỗi kỳ và giới hạn Wilson/bootstrapping cho suy rộng.
- [ ] Không dùng thứ hạng case W1/W2 như cặp matched observations.
- [ ] Đã so calendar, staffing, system incidents và thay đổi chính sách.
- [ ] Có guardrails CSAT, reopen, case backlog và mức độ quá hạn.
- [ ] Đã lưu `sla_policy_version`, `percentile_method`, `report_as_of_at` và ingestion watermark.
- [ ] Đã phân biệt **giảm KPI mô tả** với **causal effect** cần thiết kế đối chứng phù hợp.
- [ ] Đã gắn nhãn **dữ liệu giả định**, không tuyên bố KPI hay SLA của doanh nghiệp đã được xác minh.
- [ ] Chưa gọi nội dung đã hoàn thành ở STEP 4 là đã qua Content QA STEP 6.

## Ghi nhớ

**Khi thời gian xử lý lệch phải, không có một thống kê đơn lẻ nào kể hết câu chuyện vận hành.** Trong bộ số liệu giả định **20 case đã hoàn thành ở W1 và 20 case ở W2**, **median/P50 cùng 7 giờ**, nhưng **P95 nội suy tuyến tính giảm 33→20,9 giờ**, **P95 nearest-rank giảm 30→20 giờ** và **mean giảm 12,85→9,45 giờ**. Với deadline minh họa **24 giờ** và điều kiện trễ **`T>24h`**, tỷ lệ trễ từ **2/20=10% xuống 1/20=5%** (−5 điểm phần trăm, tương đối −50%); tổng giờ vượt SLA từ **72 xuống 14 giờ**. Các số P95 khác nhau do **quy ước tính phân vị**, còn late rate khác khi thay **deadline** hoặc **mẫu số**. Nếu W2 còn một case mở đã quá hạn trong matured cohort, tỷ lệ có thể là **2/21≈9,52%**, không còn bằng resolved-only 5%; vì vậy phải báo backlog và censoring riêng. **Chỉ 20 case mỗi nhóm tạo độ bất định lớn**, và overall giảm có thể do tỷ trọng case dễ tăng ngay cả khi tỷ lệ trễ trong từng nhóm không đổi. Trong **DATA_ANALYTICS**, hãy khóa grain, timestamp, cohort, SLA policy, phân vị và denominator; kiểm tra SQL/Python/R, outliers, case mix và độ bất định; rồi mới đề xuất hành động, không đánh đồng thay đổi quan sát với tác động nhân quả của quy trình.








