# So sánh tỷ lệ gia hạn theo nhóm hợp đồng đến hạn

Một nhóm kinh doanh thuê bao hỏi: “Các hợp đồng đến hạn trong tháng 10 có được gia hạn tốt hơn tháng 9 không?” Nhà phân tích mở bảng giao dịch, đếm số lượt gia hạn trong tháng 10 rồi chia cho tổng số hợp đồng đang hoạt động. Con số thu được trông thuyết phục, nhưng có thể trả lời **một câu hỏi hoàn toàn khác**: lượt gia hạn trong tháng 10 không nhất thiết đến từ **những hợp đồng đến hạn trong tháng 10**; nhiều khách ký trước hoặc gia hạn muộn, còn hợp đồng chưa tới hạn có thể xuất hiện ở mẫu số.

Trong chương **Doanh thu thuê bao** của **DATA_ANALYTICS**, bài này hướng dẫn thiết kế một phép đo đáng tin cậy: **lấy hợp đồng có cùng tháng đến hạn làm cohort, xác định cửa sổ gia hạn đủ điều kiện, chốt thời điểm quan sát, rồi so sánh tỷ lệ đã gia hạn trên đúng tập hợp đồng đến hạn**. Từ phép đo đó, chúng ta tính tỷ lệ gia hạn theo số hợp đồng, giữ lại giá trị ARR, khoảng bất định và kiểm tra yếu tố khiến các cohort có thể khác nhau.

Tất cả hợp đồng, giá trị tiền, lịch sử gia hạn và sản phẩm trong bài là **dữ liệu học tập giả định** của một dịch vụ thuê bao hỗ trợ quản lý vận hành; không phải dữ liệu hay chính sách của một doanh nghiệp thực. Mã Python, R và SQL phục vụ **tái lập và kiểm tra cách tính**, không thay thế kiểm toán dữ liệu tài chính hoặc việc xác nhận quy tắc hợp đồng tại doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nói rõ “**một dòng hợp đồng đến hạn**” là gì và phân biệt contract, customer, subscription, invoice và renewal event.
2. Xác định **eligible contracts** trong mẫu số trước khi đếm bất kỳ lượt gia hạn nào.
3. Tạo cohort theo **tháng ngày hết hạn hợp đồng gốc**, không theo tháng ghi nhận giao dịch gia hạn.
4. Chốt cửa sổ gia hạn: trước ngày đến hạn, đúng hạn, trong **30 ngày gia hạn thêm**, hoặc muộn hơn.
5. Xác định trạng thái **RENEWED**, **NOT_RENEWED**, **PENDING** và **UNKNOWN_DATA** ở cùng `data_as_of`.
6. Phân biệt tỷ lệ **on-time**, tỷ lệ **within-grace**, tỷ lệ gia hạn tích lũy và late-recovery.
7. So các cohort chỉ khi đã **mature** theo cùng quy tắc quan sát.
8. Tính renewal rate theo **số hợp đồng** và theo **ARR gốc của nhóm đến hạn**.
9. Phân biệt renewal count, gross retained ARR và net retained ARR sau contraction/expansion.
10. Xử lý gia hạn sớm, đổi mã hợp đồng, thay đổi gói, hủy/hoàn tiền, dunning và hợp đồng auto-renew.
11. Tránh JOIN fanout khi một hợp đồng có nhiều invoices, thanh toán hoặc renewal attempts.
12. Dùng Python/pandas, base R và PostgreSQL để tái tạo cohort và kiểm tra phép tính.
13. Tính khoảng tin cậy/tương phản hai tỷ lệ, nhưng không biến so sánh lịch sử thành kết luận nhân quả.
14. Lập báo cáo, cảnh báo thiếu trưởng thành/thiếu nguồn dữ liệu và đề xuất kiểm chứng.

## 2. Câu hỏi kinh doanh phải xác định cohort trước tiên

Xét câu hỏi:

> “Trong tất cả hợp đồng **đáng lẽ phải quyết định gia hạn** trong tháng c, bao nhiêu hợp đồng đã gia hạn hợp lệ **chậm nhất 30 ngày sau ngày hết hạn gốc**?”

Thành phần tối thiểu của một **metric contract**:

| Thành phần | Quy tắc dùng trong bài | Vì sao phải chốt |
| --- | --- | --- |
| **Đơn vị thống kê** | **Một chu kỳ hợp đồng đến hạn** (*renewal opportunity*) | Một khách có thể có nhiều hợp đồng; một hợp đồng qua nhiều kỳ |
| **Điểm neo cohort** | `original_due_date` của chu kỳ, theo UTC | Không chuyển cohort chỉ vì ký sớm/muộn |
| **Mẫu số** | Các chu kỳ **eligible** có ngày đến hạn trong cohort | Không lấy toàn bộ khách active |
| **Gia hạn hợp lệ** | Một renewal event đã được xác nhận, gắn đúng chu kỳ nguồn, không bị đảo trạng thái theo chính sách snapshot | Không nhầm draft/invoice/attempt với renewal |
| **Cửa sổ** | `renewal_confirmed_at ≤ original_due_date + 30 ngày`, cho phép ký sớm | Cùng cơ hội quan sát sau due date |
| **Thời điểm chốt** | **15/12/2026 23:59:59 UTC** | Không dùng tương lai sau snapshot |
| **Điều kiện trưởng thành** | Snapshot đạt ít nhất `due_date + 30 ngày` và dữ liệu đủ | Chưa đủ cửa sổ không phải thất bại |
| **Kỳ tổng hợp** | Tháng của `original_due_date`, định dạng YYYY-MM | Cùng nhóm tháng đến hạn |
| **Đơn vị tiền** | VND, chỉ khi tính ARR cohort | Không trộn currency và revenue |

**Không đồng nhất:** “số hợp đồng gia hạn trong tháng c / số hợp đồng đến hạn tháng c” nếu tử số được chọn theo **ngày gia hạn** mà không gắn lại đúng hợp đồng nguồn. Tử và mẫu có thể thuộc những tập hợp khác nhau.

### 2.1. Hợp đồng, khách hàng và subscription không phải một

Một khách hàng có hai hợp đồng độc lập, mỗi hợp đồng đến hạn tháng khác nhau. Đếm **contract renewal rate** sẽ có hai đơn vị cơ hội gia hạn; đếm **customer renewal rate** phải định nghĩa khách gia hạn “ít nhất một”, “tất cả” hay “hợp đồng chính”. Hai metric không thể thay thế tự động.

Một khách hàng có **một subscription tự động gia hạn hằng tháng** thì một năm có thể tạo **12 kỳ renewal due**, không phải 12 khách mới. Nếu dùng grain “một chu kỳ đến hạn”, khóa ổn định phải chỉ rõ **contract ID + renewal cycle ID** hoặc một `renewal_obligation_id` được sinh từ hệ nguồn.

### 2.2. Hợp đồng có mã mới sau gia hạn

Một doanh nghiệp có thể tạo `contract_id=KNEW` khi ký tiếp cho hợp đồng `KOLD`. Điều đó **không** có nghĩa xuất hiện một khách mới hoặc hai cơ hội đến hạn; phải nối qua `prior_contract_id`/`renewal_of_cycle_id` hoặc bảng lineage đã phê duyệt. Không bắt buộc ID của hợp đồng được gia hạn phải giống ID cũ.

## 3. Một chu kỳ đến hạn là đơn vị đo chính

Đặt `\mathcal E_c` là tập chu kỳ đủ điều kiện, có ngày đến hạn gốc trong tháng c. Mỗi chu kỳ i có:

- `renewal_cycle_id`: khóa duy nhất **một cơ hội gia hạn**.
- `customer_id`, `subscription_id`, `source_contract_id`: các khóa liên kết, **không phải** grain của metric.
- `original_due_date_i`: ngày hết hạn gốc, **bất biến cho phép so cohort**.
- `due_arr_i`: ARR hợp lệ tại ngay trước điểm quyết định gia hạn, theo metric contract.
- `eligible_i`: cờ chính sách eligibility tại anchor.
- `qualified_renewal_confirmed_at_i`: thời điểm **lần xác nhận gia hạn đủ điều kiện sớm nhất** có lineage đúng.
- `renewed_new_arr_i`: ARR sau gia hạn của chính phạm vi hợp đồng đó, nếu có, phân tách contraction/expansion.
- `data_as_of`, `coverage_status`, `is_reversed`: mức hiểu biết và kiểm soát dữ liệu.

**Một hàng/cohort cycle** có thể được mở rộng để phân tích nhiều trạng thái; nhưng nếu một cycle có **ba lần thử thanh toán**, chúng vẫn thuộc **một** đơn vị đến hạn, không phải ba cơ hội gia hạn.

### 3.1. Khi nào không đủ điều kiện ở mẫu số?

Ví dụ có thể **loại trừ theo chính sách công bố trước**: hợp đồng không có thời điểm gia hạn (open-ended), chu kỳ đã bị vô hiệu về mặt pháp lý trước khi bắt đầu nghĩa vụ, hợp đồng thử nghiệm không có nghĩa vụ trả phí, hợp đồng do dữ liệu lỗi gắn hai lần cùng cycle.

Ngược lại, một khách **đã báo không tiếp tục trước ngày đến hạn** nhưng hợp đồng vẫn có nghĩa vụ/điểm quyết định gia hạn vào ngày đó thường vẫn **thuộc mẫu số**, và outcome có thể là **NOT_RENEWED**. Nếu loại mọi hợp đồng có ý định hủy khỏi denominator, chỉ số sẽ bị **selection bias** và bị thổi phồng. Eligibility phải dựa vào quy tắc **được chốt trước khi biết outcome**, không lọc để tỷ lệ đẹp hơn.

### 3.2. Gói miễn phí và hợp đồng có ARR = 0

Nếu sản phẩm free tier có **ARR 0**, có thể có renewal/usage continuation về mặt khách hàng nhưng không thuộc phạm vi **paid contract renewal** của bài. Một báo cáo count rate và một báo cáo ARR retention cần có **population và denominator nhất quán**; không cộng paid + free về một “tỷ lệ giữ doanh thu” mà không ghi. Nếu denominator ARR = 0, không chia để ra tỷ lệ tài chính.

## 4. Định nghĩa renewal rate theo số hợp đồng

Với tập `\mathcal E_c`:

\[
N_c=|\mathcal E_c|
\]

là số **chu kỳ hợp đồng đủ điều kiện** đến hạn tháng c.

Cho `G_i=1` nếu chu kỳ i có renewal hợp lệ được xác nhận **không muộn hơn 30 ngày sau original due date**, đã biết tại snapshot đủ trưởng thành; ngược lại `G_i=0` khi cửa sổ đã hết và hệ thống đầy đủ nhưng không có renewal hợp lệ.

\[
\boxed{
\mathrm{RenewalRate}_{c,30d}
=\frac{\sum_{i\in\mathcal E_c}G_i}{N_c}
}
\]

**Đơn vị:** số hợp đồng được gia hạn / số chu kỳ hợp đồng đến hạn, báo theo %.

**Điều kiện quan trọng:** chỉ công bố tỷ lệ cuối cửa sổ nếu các chu kỳ được so đã **đủ 30 ngày hậu hạn** và có coverage dữ liệu. Nếu chưa đủ, phần **PENDING** không được âm thầm gán 0; việc chỉ giữ những người đã gia hạn cũng không hợp lệ vì sẽ làm tỷ lệ bằng 100% giả.

### 4.1. On-time và grace-window renewal

Trong bộ học tập, một renewal hợp lệ có thể được xác nhận:

1. **ON_TIME:** trước hoặc đúng `original_due_date`.
2. **IN_GRACE:** sau `original_due_date` nhưng không muộn hơn `due_date + 30 ngày`.
3. **LATE_AFTER_WINDOW:** sau grace window; không vào renewal rate 30d, nhưng có thể được báo riêng như **late recovery/reactivation**.

Tỷ lệ on-time trên denominator due cohort:

\[
\mathrm{OnTimeRate}_c
=\frac{\#\text{eligible cycles gia hạn on-time}}{N_c}.
\]

Tỷ lệ mới gia hạn **trong grace**:

\[
\mathrm{GraceIncrementRate}_c
=\frac{\#\text{eligible cycles gia hạn lần đầu trong grace}}{N_c}.
\]

Với cohort hoàn chỉnh, `\mathrm{RenewalRate}_{30d}=\mathrm{OnTimeRate}+\mathrm{GraceIncrementRate}` nếu hai loại không chồng nhau và đều đủ điều kiện.

## 5. Phân loại trạng thái as-of và right censoring

Giả sử `as_of = 2026-12-15 23:59:59 UTC`. Với một cycle có due date `d_i`, ngày kết thúc cửa sổ 30d là `d_i+30\text{ ngày}`.

| Trạng thái | Điều kiện | Có thể đưa vào tỷ lệ 30d đã chốt? |
| --- | --- | --- |
| **RENEWED_ON_TIME** | Renewal hợp lệ trước hoặc đúng d và biết tại as-of | Có khi cohort đã trưởng thành |
| **RENEWED_IN_GRACE** | Renewal hợp lệ sau d, trong 30d và biết tại as-of | Có khi cohort đã trưởng thành |
| **NOT_RENEWED** | Cửa sổ đã hết, dữ liệu đủ, không có renewal hợp lệ trong window | Có với numerator 0 |
| **PENDING_WINDOW** | Chưa quan sát hết `d+30d`, không hoặc đã có renewal sớm | Chưa dùng để chốt cả cohort |
| **UNKNOWN_COVERAGE** | Ledger/event/source incomplete, lineage mơ hồ hoặc as-of không bảo đảm | Chưa công bố kết luận |
| **LATE_AFTER_WINDOW** | Có gia hạn hợp lệ sau `d+30d` | Không trong numerator 30d, có thể báo riêng |
| **REVERSED_OR_VOIDED** | Renewal ban đầu bị đảo theo chính sách restatement | Phải xét status hợp lệ tại snapshot |

### 5.1. Không nhầm “gia hạn đã thấy” với “cửa sổ đủ trưởng thành”

Một hợp đồng đến hạn **25/11**, khách ký gia hạn **20/11**. Đến 15/12, đã thấy kết quả **renewed**. Nhưng hợp đồng đến hạn cùng ngày có thể còn gia hạn tới **25/12** theo chính sách 30d. Vì thế **toàn cohort November chưa trưởng thành** tại snapshot, dù một số outcome dương đã xác nhận.

Nếu báo tỷ lệ “đã gia hạn tính tới hôm nay” `N_{\mathrm{renewed\ observed}}/N_{\mathrm{due}}`, phải ghi **observed-to-date** và không so như tỷ lệ 30d cuối kỳ với các cohort trưởng thành. Đó chỉ là **lower bound** trên numerator cuối window nếu renewal không bị reversal và denominator giữ cố định.

### 5.2. Cohort đủ tháng nhưng một số hợp đồng vẫn chưa đủ tuổi?

Tháng Nov có ngày 1–30. Vào 15/12, chu kỳ đến hạn 01/11 có thể đã đủ 30 ngày, còn chu kỳ 30/11 thì chưa. Nếu lấy **tất cả hợp đồng November** và gắn zero cho hợp đồng chưa trưởng thành, tỷ lệ thấp giả. Có hai cách hợp lý:

- **Strict full-cohort maturity:** chờ tất cả chu kỳ eligible trong cohort đủ window, rồi mới so full-month renewal rate.
- **Age-aligned interim metric:** so tất cả cohort ở **cùng số ngày sau due date**, chẳng hạn day 15, và báo chưa phải final 30d.

Nếu chỉ phân tích các hợp đồng **đã đủ tuổi** bên trong November, phải gọi đúng “matured-subset estimate” và cảnh báo **ngày đến hạn trong tháng có thể liên quan đến đặc điểm khách**, không tự coi là 30d rate của toàn November.

## 6. Bộ dữ liệu minh họa: bốn cohort due month

Giả định mỗi renewal cycle đại diện cho **một hợp đồng trả phí hàng năm**, tháng hết hạn là tháng cohort. Để đơn giản kiểm soát độ trưởng thành, mọi cycle của tháng 8, 9, 10 lần lượt có ngày đến hạn **15/08, 15/09, 15/10/2026**; toàn bộ cycle November đến hạn **25/11/2026**.

Mọi ngày dùng **UTC**. Ngày `due+30` tương ứng:

| Cohort | Ngày đến hạn minh họa | Hết cửa sổ 30 ngày | Trưởng thành tại 15/12/2026? |
| --- | --- | --- | --- |
| **2026-08** | 15/08 | 14/09 | **Có** |
| **2026-09** | 15/09 | 15/10 | **Có** |
| **2026-10** | 15/10 | 14/11 | **Có** |
| **2026-11** | 25/11 | 25/12 | **Chưa** |

**Lưu ý:** 30 ngày là **30 ngày lịch**, không đồng nhất “đến hết tháng sau”. Nếu policy quy định 30×24 giờ theo timestamp hoặc “cuối ngày 30”, cần chốt quy tắc inclusive boundary và timezone thống nhất.

### 6.1. Dữ liệu count theo tình trạng tại snapshot

| Due cohort | Eligible `N_c` | Renewed on-time | Renewed trong grace | Chưa gia hạn khi window đã hết | Đã thấy gia hạn, nhưng cohort chưa mature | Còn chờ (pending) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Aug 2026** | **100** | **75** | **7** | **18** | — | — |
| **Sep 2026** | **120** | **80** | **10** | **30** | — | — |
| **Oct 2026** | **80** | **60** | **8** | **12** | — | — |
| **Nov 2026** | **110** | **46** | **7** | **Chưa thể chốt** | **53** (gồm 46+7) | **57** |

Ở dòng November, “53 đã thấy gia hạn” là **cùng 46 on-time + 7 in-grace**, không phải thêm 53 lượt ngoài hai cột trước; chúng được hiển thị để nhắc rằng **outcome dương đã biết không làm cohort đủ trưởng thành**.

Đối soát cohort mature:

\[
100=75+7+18,
\]
\[
120=80+10+30,
\]
\[
80=60+8+12.
\]

Đối soát November:

\[
110=46+7+57.
\]

Không cộng cột “đã thấy gia hạn” một lần nữa vào phép đối soát November vì đó là **cột diễn giải trùng với hai cột trước**.

### 6.2. Tính renewal rate 30d của ba cohort đã trưởng thành

| Cohort | Số được gia hạn trong 30d | Eligible | On-time rate | Grace increment rate | Renewal rate 30d |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Aug** | **82** | 100 | 75/100 = **75,00%** | 7/100 = **7,00%** | **82,00%** |
| **Sep** | **90** | 120 | 80/120 = **66,67%** | 10/120 = **8,33%** | **75,00%** |
| **Oct** | **68** | 80 | 60/80 = **75,00%** | 8/80 = **10,00%** | **85,00%** |

Số gộp của **chỉ ba cohort mature**:

\[
N=100+120+80=\boxed{300\text{ chu kỳ}},
\]
\[
\mathrm{Renewed}=82+90+68=\boxed{240},
\]
\[
\mathrm{OnTime}=75+80+60=\boxed{215},
\]
\[
\mathrm{InGrace}=7+10+8=\boxed{25}.
\]

\[
\boxed{
\mathrm{PooledRenewalRate}_{30d}
=240/300=80{,}00\%.
}
\]

Tỷ lệ on-time gộp là `215/300\approx71{,}67\%`, phần bổ sung trong grace `25/300\approx8{,}33\%`. Tỷ lệ chưa gia hạn khi hết window `60/300=20\%`. **Không** lấy trung bình đơn giản `(82+75+85)/3=80{,}67\%` để thay pooled rate, dù ở đây khá gần; số cohort có kích thước khác nhau.

### 6.3. November: dữ liệu đã thấy nhưng chưa đủ kết luận

Tới snapshot, đã có **53/110≈48,18%** chu kỳ November xác nhận gia hạn; **57 chu kỳ** chưa thấy renewal trong dữ liệu đến 15/12. Vì hạn 30d của November là **25/12**, không được gán 57 đó thành `NOT_RENEWED` của 30d metric.

**Cách trình bày đúng:** “November due cohort: 110 eligible; 53 confirmed as of 15/12; 57 pending 30-day observation; final 30d renewal rate chưa xác định.” Không đặt giá trị November **48,18%** cạnh ba tỷ lệ mature **82/75/85%** rồi xếp November thấp nhất.

## 7. Renewal date và due date: đừng đổi vai trò

Ví dụ một hợp đồng:

- Gốc đến hạn **15/10/2026**.
- Renewal được xác nhận **10/10/2026**.
- Hóa đơn được phát hành **01/11/2026**.
- Tiền về **05/11/2026**.

Trong metric của bài, nó thuộc **October due cohort**, được tính **on-time**, dù hóa đơn và thanh toán nằm tháng 11. Nếu cohort được dựng theo `invoice_date`, hợp đồng này sẽ bị **chuyển nhầm sang November**.

Một hợp đồng khác:

- Gốc đến hạn **15/09/2026**.
- Được xác nhận gia hạn **05/10/2026** (20 ngày sau due).

Nó thuộc **September due cohort**, được tính **within-grace**, dù renewal transaction xảy ra trong October. Vì thế một báo cáo “số renewal events được ghi nhận trong October” **không bằng** “số hợp đồng October due đã gia hạn”.

### 7.1. Gia hạn sớm nhiều tháng

Nếu nguồn cho phép gia hạn trước 60 ngày, sự kiện ký sớm vẫn gắn tới **cycle gốc**. Cần chốt `early_renewal_lookback` hoặc xác minh lineage để tránh sự kiện “đổi gói giữa kỳ” bị nhận nhầm thành renewal. Không lấy mọi hợp đồng mới có cùng customer ID làm bằng chứng gia hạn.

### 7.2. Gia hạn muộn sau 30 ngày

Nếu renewal hợp lệ xuất hiện **40 ngày sau due**, nó **không** nằm trong numerator `RenewalRate_{30d}`. Có thể đếm trong `RenewalRate_{60d}` hoặc **late recovery** với policy rõ, nhưng không thay đổi ngầm cửa sổ 30d của các cohort lịch sử chỉ vì khách cuối cùng quay lại.

## 8. So sánh cùng thời gian quan sát: day 0, day 15, day 30

Thay vì chỉ xem kết quả cuối window, có thể dựng **cumulative renewal curve theo tuổi kể từ due date**:

\[
R_c(t)
=\frac{\#\{i\in\mathcal E_c:
\text{renewal đã xác nhận không muộn hơn }d_i+t\}}{N_c}.
\]

Với `t=0` là ngày đến hạn, các renewal trước/same-day đã nằm trong numerator. `t=15` và `t=30` lần lượt cho biết tỷ lệ tích lũy đến ngày 15/30 sau hạn. Để tính công bằng ở t, các cycle phải được quan sát **đến ít nhất `d_i+t`** hoặc dùng phương pháp censoring rõ ràng.

**Không nội suy đường renewal chỉ từ số 30d** mà giả định mọi renewal diễn ra đều; cần timestamp renewal thật. Bộ dữ liệu bên dưới minh họa tất cả gia hạn grace xảy ra ở **ngày +10**, nên `R(15)=R(30)` trong tập học tập. Ngoài đời renewal có thể dồn ở ngày +1, +28 hay sau nhắc nợ.

| Cohort đã mature | `R(0)` on-time | `R(15)` | `R(30)` |
| --- | ---: | ---: | ---: |
| Aug | **75%** | **82%** | **82%** |
| Sep | **66,67%** | **75%** | **75%** |
| Oct | **75%** | **85%** | **85%** |

November tới 15/12 đã quan sát **20 ngày sau due 25/11**, nên **`R(15)` có thể tính được** nếu dữ liệu đầy đủ, nhưng **`R(30)` chưa final**. Nếu muốn so November ở day 15 với August/September/October, phải tính **day-15 metric cho cả bốn nhóm**, không so November day 15 với October day 30 dù trong dữ liệu học tập hai con số October tình cờ bằng nhau.

## 9. Nhóm đến hạn theo tháng, nhưng hợp đồng có thể khác quy mô giá trị

Tỷ lệ count hỏi **bao nhiêu chu kỳ được tiếp tục**. Khi quản lý quan tâm **giữ lại doanh thu hợp đồng**, một hợp đồng trị giá 50 triệu ARR và một hợp đồng trị giá 5 triệu ARR không nên luôn có trọng số giống nhau.

Với `a_i=\mathrm{due\_ARR}_i>0` là ARR chuẩn hóa ngay trước quyết định của chu kỳ i, đặt:

\[
A_c=\sum_{i\in\mathcal E_c}a_i.
\]

**Giá trị ARR gốc của các hợp đồng đã gia hạn**:

\[
A^{\mathrm{renewed\ base}}_c
=\sum_{i\in\mathcal E_c}G_i a_i.
\]

Tỷ lệ gia hạn **có trọng số theo ARR gốc**:

\[
\boxed{
\mathrm{ARRWeightedRenewalRate}_c
=\frac{A^{\mathrm{renewed\ base}}_c}{A_c}.
}
\]

Chỉ số này **khác** count renewal rate nếu ARR phân bố khác nhau giữa hợp đồng gia hạn và hợp đồng rời bỏ. Nó cũng **chưa xét** co hẹp/nâng cấp số lượng ghế hoặc giá khi gia hạn; hai bước đó sẽ nằm trong gross/net retained ARR ở phần sau.

### 9.1. ARR và MRR phải chuẩn hóa, không cộng bừa

- **ARR**: doanh thu định kỳ quy đổi 12 tháng theo một policy xác định, ví dụ `MRR×12` nếu hợp đồng có MRR ổn định và đúng điều kiện.
- **MRR**: mức doanh thu định kỳ quy đổi về một tháng, không phải toàn bộ invoice được thu trong tháng đó.
- **Billed cash/recognized revenue**: các chỉ số riêng, không tự bằng ARR.

Trong bộ học tập, mỗi contract có **ARR gốc cố định** trước gia hạn; không có dịch vụ one-off, thuế, discount tạm thời hay chênh kỳ nghĩa vụ. Đối với hợp đồng thực có ramp, thời hạn bất thường, usage-based fee hoặc currency khác, cần một **ARR normalization policy** trước khi cộng.

## 10. Dữ liệu ARR cùng các cohort: không chỉ đếm hợp đồng

Để đối chiếu **count renewal** với **revenue retention**, giả định mọi hợp đồng trong cùng cohort có `due_ARR` bằng nhau:

| Cohort | Eligible contracts | ARR gốc / hợp đồng | Tổng due ARR | Renewed | ARR gốc của hợp đồng renewed | ARR của hợp đồng không renewed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Aug** | **100** | **12m** | **1.200m** | **82** | **984m** | **216m** |
| **Sep** | **120** | **10m** | **1.200m** | **90** | **900m** | **300m** |
| **Oct** | **80** | **12m** | **960m** | **68** | **816m** | **144m** |
| **Nov** | **110** | **8m** | **880m** | **53 đã xác nhận, còn pending** | *Chưa kết luận final 30d* | *Chưa kết luận* |

Đơn vị **m = triệu VND ARR**; mọi ARR đều là **mức định kỳ hàng năm**, không phải invoice cash hoặc doanh thu ghi nhận trong kỳ.

Từ bảng này, ở ba cohort **mature**, ARR-weighted renewal rate là:

\[
\begin{aligned}
\mathrm{Aug}&:984/1.200=\boxed{82\%},\\
\mathrm{Sep}&:900/1.200=\boxed{75\%},\\
\mathrm{Oct}&:816/960=\boxed{85\%}.
\end{aligned}
\]

Tình cờ **bằng count renewal rates** trong cả ba cohort, vì **ARR trên mỗi hợp đồng trong từng cohort giống nhau**. Trong thế giới thật, hợp đồng có nhiều mức ARR; một cohort có thể giữ **85% hợp đồng nhưng chỉ giữ 60% ARR gốc** nếu các hợp đồng lớn mất nhiều hơn.

### 10.1. Ví dụ độc lập: giữ nhiều hợp đồng nhưng mất hợp đồng lớn

Giả sử một cohort độc lập gồm **10 hợp đồng**, 9 hợp đồng ARR 1 triệu và một hợp đồng ARR 91 triệu:

\[
\mathrm{DueARR}=9(1)+91=\boxed{100\text{ triệu}}.
\]

Nếu gia hạn cả 9 hợp đồng nhỏ và mất hợp đồng lớn:

\[
\mathrm{CountRenewalRate}=9/10=\boxed{90\%},
\]
\[
\mathrm{ARRWeightedRenewalRate}=9/100=\boxed{9\%}.
\]

**Không được** kết luận “giữ được 90% doanh thu” từ số hợp đồng gia hạn. Ví dụ độc lập này không cộng vào bảng cohort chính.

## 11. Gross và net ARR retention trong cohort đến hạn

Một hợp đồng gia hạn có thể **co hẹp** hoặc **nâng cấp** so với ARR trước hạn:

- **Lost ARR:** due ARR của những hợp đồng **không gia hạn trong 30 ngày**.
- **Contraction ARR:** phần giảm ARR trên hợp đồng có gia hạn.
- **Expansion ARR:** phần tăng ARR trên hợp đồng có gia hạn.
- **Retained base ARR:** due ARR gốc chỉ của những hợp đồng renewed.

Theo phạm vi một renewal cycle có ARR trước hạn `a_i`, ARR sau gia hạn `a_i^{new}`, đặt các thành phần không âm `C_i` (contraction) và `E_i` (expansion) sao cho:

\[
a_i^{new}=a_i-C_i+E_i
\]

cho chu kỳ được gia hạn, và `a_i^{new}=0` với chu kỳ không gia hạn theo metric cohort đã chốt. Trong bài này, mỗi renewal event có **contraction hoặc expansion hoặc không đổi**, không đồng thời cả hai ở cùng cycle.

Từ đó:

\[
\boxed{
\mathrm{DueCohortGrossARRRetention}
=\frac{\mathrm{RenewedBaseARR}-\mathrm{ContractionARR}}
{\mathrm{DueARR}}.
}
\]

\[
\boxed{
\mathrm{DueCohortNetARRRetention}
=\frac{\mathrm{RenewedBaseARR}-\mathrm{ContractionARR}
+\mathrm{ExpansionARR}}
{\mathrm{DueARR}}.
}
\]

**Điểm phân biệt:** gross **không được cộng expansion**; net **có expansion** trong cùng phạm vi hợp đồng/cycle. Cả hai đều bao gồm ARR mất từ nonrenewal qua việc không đưa hợp đồng mất vào `RenewedBaseARR`.

### 11.1. Không tự gọi đây là GRR/NRR chính thức cho toàn doanh nghiệp

Các công thức trên tạo **gross/net ARR retention của riêng nhóm hợp đồng đến hạn**. Chỉ số **company-wide GRR/NRR** thông dụng có thể dựa trên **toàn bộ khách hàng/ARR ở đầu kỳ** và một horizon khác, bao gồm cả những subscription **không đến hạn trong tháng**. Vì vậy nên dùng tên **`due_cohort_gross_arr_retention`** và **`due_cohort_net_arr_retention`** trong data mart, không gọi chúng là GRR/NRR toàn công ty nếu denominator khác nhau.

### 11.2. Không tính new-logo ARR vào net retention

ARR từ khách hàng **mới hoàn toàn** trong tháng không thuộc tập hợp đồng đến hạn ở denominator; nó là **new acquisition**, không là expansion của một cycle renewed. Nếu cộng new-logo ARR vào net retention numerator, tỷ lệ có thể đẹp nhưng không còn đo khả năng giữ/nâng giá trị cohort cũ.

## 12. Bảng contraction và expansion cho ba cohort mature

Để dữ liệu tự tái lập được, giả định:

- **Aug:** sáu hợp đồng renewed giảm **6m ARR/hợp đồng** (contraction tổng **36m**); bảy hợp đồng renewed khác tăng **12m ARR/hợp đồng** (expansion **84m**).
- **Sep:** mười hai hợp đồng renewed giảm **5m/hợp đồng** (contraction **60m**); chín hợp đồng renewed khác tăng **10m/hợp đồng** (expansion **90m**).
- **Oct:** bốn hợp đồng renewed giảm **6m/hợp đồng** (contraction **24m**); bốn hợp đồng renewed khác tăng **12m/hợp đồng** (expansion **48m**).

Những hợp đồng có contraction vẫn **còn ARR sau gia hạn dương**; contraction không biến chúng thành nonrenewal. Các nhóm giảm và tăng ARR trong cùng cohort là **khác nhau**, không nhân trùng sự kiện.

| Cohort mature | Due ARR | Renewed base ARR | Contraction | Expansion | Gross retained ARR | Net retained ARR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Aug** | **1.200m** | **984m** | **36m** | **84m** | **948m** | **1.032m** |
| **Sep** | **1.200m** | **900m** | **60m** | **90m** | **840m** | **930m** |
| **Oct** | **960m** | **816m** | **24m** | **48m** | **792m** | **840m** |

Tính các tỷ lệ:

| Cohort | Renewal count rate | Gross retained ARR / due ARR | Net retained ARR / due ARR |
| --- | ---: | ---: | ---: |
| **Aug** | **82%** | 948/1.200 = **79%** | 1.032/1.200 = **86%** |
| **Sep** | **75%** | 840/1.200 = **70%** | 930/1.200 = **77,5%** |
| **Oct** | **85%** | 792/960 = **82,5%** | 840/960 = **87,5%** |

### 12.1. Đối soát ARR theo các khoản mất và tăng

August:

\[
1.200-216-36+84=\boxed{1.032\text{m}}.
\]

September:

\[
1.200-300-60+90=\boxed{930\text{m}}.
\]

October:

\[
960-144-24+48=\boxed{840\text{m}}.
\]

Nếu ledger không thể phân biệt ARR lost vs contraction vs expansion, không tự suy đoán bằng cách chia phần chênh `new_arr - due_arr` theo customer nếu một khách có nhiều hợp đồng độc lập. Trước hết cần chốt **lineage scope** và phân bổ đúng ở renewal-cycle level.

### 12.2. Gross ARR retention ≤ net ARR retention

Trong mô hình `E_i\ge0`, vì net bổ sung expansion nên:

\[
\mathrm{GrossARRRetention}\le
\mathrm{NetARRRetention}.
\]

Gross retention ≤100% khi contraction và lost ARR được định nghĩa đúng, còn **net retention có thể vượt 100%** nếu expansion của khách ở lại lớn hơn ARR bị mất/co hẹp. Trường hợp này **không** có nghĩa hơn 100% hợp đồng đã gia hạn; count renewal rate luôn từ 0% tới 100%.

## 13. Pooled cohort metrics phải cộng tử và mẫu, không trung bình tỷ lệ

Chỉ tính cho **Aug, Sep, Oct** đã trưởng thành:

\[
\mathrm{TotalDueARR}
=1.200+1.200+960
=\boxed{3.360\text{m}}.
\]

\[
\mathrm{TotalRenewedBaseARR}
=984+900+816=\boxed{2.700\text{m}},
\]

\[
\mathrm{TotalContraction}
=36+60+24=\boxed{120\text{m}},
\]

\[
\mathrm{TotalExpansion}
=84+90+48=\boxed{222\text{m}}.
\]

ARR-weighted renewal count analogue:

\[
\frac{2.700}{3.360}
\approx\boxed{80{,}36\%}.
\]

Gross cohort ARR retention:

\[
\mathrm{Gross}_{pooled}
=\frac{2.700-120}{3.360}
=\frac{2.580}{3.360}
\approx\boxed{76{,}79\%}.
\]

Net cohort ARR retention:

\[
\mathrm{Net}_{pooled}
=\frac{2.700-120+222}{3.360}
=\frac{2.802}{3.360}
\approx\boxed{83{,}39\%}.
\]

Đặt cạnh tỷ lệ theo số hợp đồng:

| Scope | Metric | Kết quả |
| --- | --- | ---: |
| 300 eligible cycles mature | Count renewal rate 30d | **80,00%** |
| 3.360m due ARR mature | ARR-weighted renewed-base rate | **80,36%** |
| 3.360m due ARR mature | Gross due-cohort ARR retention | **76,79%** |
| 3.360m due ARR mature | Net due-cohort ARR retention | **83,39%** |

Những con số **đều có thể đúng**, vì mỗi con số đo một điều khác. Chúng **không thể thay nhau** trong một biểu đồ “Renewal rate” chỉ có một nhãn.

## 14. November chưa mature: không đưa vào pooled denominator

November có **110 eligible** và due ARR `110\times8=880` triệu, nhưng ngày `25/11+30` là **25/12**, sau snapshot 15/12. Vì vậy:

- Không cộng 110 vào denominator **final 30d rate** của Aug–Oct.
- Không cộng 53 confirmed của November vào numerator final 30d của Aug–Oct.
- Không gán 57 pending thành lost ARR.
- Không tính gross/net ARR retention final cho November khi outcome chưa hoàn chỉnh.

Nếu viết:

\[
\frac{240+53}{300+110}
=293/410
\approx71{,}46\%,
\]

thì đó là **tỷ lệ đã thấy gia hạn tới snapshot trên cả cohort mature và immature**, **không phải pooled 30d renewal rate**. Dùng nó thay **80%** sẽ đánh tụt kết quả do **right censoring**.

Ngay cả nếu November đã renew 100/110 sớm, vẫn cần ghi đúng trạng thái **maturity** khi so sánh final window; renewal sớm có thể được xác nhận/reversed theo policy. Trong trường hợp snapshot chưa mature, có thể báo một chỉ số **as-of interim** với nhãn chính xác, không gọi là final.

## 15. Thay đổi cấu trúc hợp đồng: count và ARR trả lời câu hỏi khác

Hình dung một khách đến hạn hợp đồng A:

- Trước hạn: 12m ARR/năm.
- Gia hạn sau khi giảm ghế: 8m ARR/năm.
- Gia hạn **đúng cửa sổ 30d**.

Theo count metric, nó là **một renewal thành công**. Theo tài chính, giữ lại **8/12=66,67%** ARR của hợp đồng đó, co hẹp **4m ARR**. Nếu chỉ đo renewal count, đội có thể bỏ sót sức ép **downgrade**.

Một khách khác:

- Trước hạn: 12m ARR.
- Gia hạn tăng ghế: 18m ARR.

Count metric vẫn chỉ là **một renewal**; net retained ARR tăng 6m so với due ARR, còn gross retained ARR không ghi phần tăng 6m như khoản giúp bù churn.

### 15.1. Partial renewal và hợp đồng nhiều dòng

Nếu hợp đồng có 5 sản phẩm/seats nhưng chỉ gia hạn 3, cần quyết định **“contract renewed”** nghĩa là:

- Có **ít nhất một phần dịch vụ tiếp tục** ⇒ contract count renewed, nhưng contraction có thể lớn.
- **Toàn bộ scope cũ tiếp tục** ⇒ full-renewal indicator khác.
- Từng **contract line/seat entitlement** tiếp tục ⇒ line-level retention metric riêng.

Trong bài, nếu **một scope hợp đồng còn ARR dương sau gia hạn hợp lệ**, count renewed = 1, phần không giữ lại được thể hiện qua contraction. Không tự đổi sang “chỉ full renewal mới được tính” giữa các tháng.

### 15.2. Gộp và tách hợp đồng

Một hợp đồng nguồn tách thành hai hợp đồng mới, hoặc hai hợp đồng gộp vào một renewal agreement. Nếu chỉ JOIN `old_contract_id=new_contract_id`, có thể tính sai renewal count, ARR được giữ và số lượng subscription. Cần **lineage/bridge có phân bổ ARR**, ràng buộc sum-to-source và trách nhiệm sở hữu metric. Không tạo hai numerator renewed chỉ vì có hai hợp đồng mới cho cùng một due cycle.

## 16. Auto-renew, manual-renew và dunning: phải định nghĩa qualified renewal

Cơ chế gia hạn thường có:

- **Auto-renew:** hệ thống tự kéo dài entitlement/hợp đồng theo điều khoản.
- **Manual renew:** khách hoặc đội kinh doanh ký chấp nhận điều khoản mới.
- **Payment retries/dunning:** nhiều lần thử thu tiền cho cùng một nghĩa vụ.
- **Pending authorization:** có ý định/chấp thuận nhưng điều kiện thanh toán hoặc hiệu lực chưa hoàn tất.

Một lần **thử thanh toán thất bại** không tự là một nonrenewal cuối window nếu hợp đồng vẫn có khả năng gia hạn trong grace. Một **invoice được phát hành** không tự chứng minh hợp đồng đã gia hạn hợp lệ nếu chưa đáp ứng quy tắc xác nhận. Ngược lại, một auto-renew contract có thể được **gia hạn có hiệu lực** trước khi cash settlement về; tùy chính sách, metric renewal theo hợp đồng có thể là true trong khi collection lag đang chờ.

**Phải chốt một source of truth**: signed amendment, entitlement extension, recurring billing renewal confirmation, hay một sự kiện pháp lý/vận hành khác; rồi xử lý payment recovery như một metric song song, không lẫn chúng.

### 16.1. Một chu kỳ nhiều renewal attempts

Ví dụ chu kỳ `RC123`:

| Attempt/event | Ngày | Kết quả |
| --- | --- | --- |
| Attempt 1 | 15/10 | Thử thu thất bại |
| Attempt 2 | 18/10 | Thử thu thất bại |
| Confirmation | 21/10 | Gia hạn hợp lệ |
| Invoice | 22/10 | Chứng từ |
| Settlement | 24/10 | Thu tiền thành công |

Với due date 15/10, đây là **một** eligible cycle và **một renewal trong grace** (`+6 ngày`), **không phải ba attempts trong denominator hoặc numerator**. Một bảng event thô có năm dòng chỉ làm rõ lịch sử, không nâng renewal count lên năm.

### 16.2. Reversal và chargeback

Nếu renewal đã xác nhận rồi bị hủy hiệu lực trong cùng cửa sổ, metric phải nêu policy: **“đã từng có xác nhận”**, hay **“còn hiệu lực tại data_as_of sau reversal”**. Bộ học tập chọn **renewal hợp lệ và không bị đảo theo snapshot đã chốt**. Không giữ first-success event mà bỏ qua reversal; cũng không xóa hết lịch sử khiến không thể kiểm toán lại.

## 17. Khác biệt cohort có thể đến từ lịch chứ không từ chính sách

Tháng 8, 9, 10 khác nhau bởi nhiều yếu tố:

- Cơ cấu khách mới/cũ, quy mô ARR và thời hạn hợp đồng trước đó.
- Gói dịch vụ, tháng sử dụng, chu kỳ mùa vụ.
- Tỷ lệ auto-renew và manual-renew, các chính sách notice period.
- Kênh bán, account manager, vùng và ngành khách hàng.
- Kỳ khuyến mại khi ký lần đầu, discount sắp hết, thay đổi giá.
- Tình trạng sản phẩm, chất lượng hỗ trợ, downtime, đối thủ.
- Khác biệt về completeness của renewal events, thanh toán và contract lineage.

Do đó “Oct 85% cao hơn Sep 75%” là một **so sánh mô tả** trên cohort giả định, không chứng minh một thay đổi CS campaign hoặc pricing chính là nguyên nhân tạo ra chênh lệch.

### 17.1. Không kiểm soát biến được xác định sau renewal

Nếu muốn đánh giá tác động của chiến dịch nhắc gia hạn, không chọn mẫu chỉ những khách **đã mở email** hoặc **đã liên hệ nhân viên** sau khi nhận campaign rồi so thành công; đó là các biến hậu can thiệp có thể gây selection bias. Khi có randomization, ưu tiên **intention-to-treat trên eligible renewal opportunities được phân bổ trước can thiệp**.

### 17.2. Phân tầng để so cùng loại hợp đồng

Những chiều hữu ích để phân tầng: `contract_term` (12 tháng/24 tháng), `auto_renew`, quy mô `due_arr_band`, `plan`, `acquisition_channel`, `region`, `tenure` và `days_to_expiry_at_first_contact`. Tránh cắt quá nhiều tầng đến mức mỗi nhóm có vài hợp đồng, độ bất định cao; cần báo denominator từng tầng.

## 18. Chênh lệch 10 điểm phần trăm chưa đủ khẳng định vượt trội

Trong dữ liệu giả định:

\[
\widehat p_{\mathrm{Sep}}=90/120=0{,}75,
\quad
\widehat p_{\mathrm{Oct}}=68/80=0{,}85.
\]

Hiệu tuyệt đối:

\[
\boxed{
\widehat\Delta
=\widehat p_{\mathrm{Oct}}-\widehat p_{\mathrm{Sep}}
=0{,}10=10\text{ điểm phần trăm}.
}
\]

Tỷ lệ tương đối:

\[
\widehat p_{\mathrm{Oct}}/\widehat p_{\mathrm{Sep}}-1
=0{,}85/0{,}75-1
\approx\boxed{13{,}33\%}.
\]

**Không** gọi +10 điểm phần trăm là “tăng 10% tương đối”. Hai cách diễn đạt là hai thước đo khác nhau.

### 18.1. Sai số chuẩn và khoảng 95% xấp xỉ

Nếu **giả sử độc lập giữa chu kỳ**, xác suất renewal nhị phân trong từng cohort và không có clustering, sai số chuẩn của hiệu tỷ lệ:

\[
\mathrm{SE}(\widehat\Delta)
=\sqrt{
\frac{\widehat p_{Oct}(1-\widehat p_{Oct})}{n_{Oct}}
+
\frac{\widehat p_{Sep}(1-\widehat p_{Sep})}{n_{Sep}}
}.
\]

Thay số:

\[
\sqrt{
\frac{0{,}85(0{,}15)}{80}
+
\frac{0{,}75(0{,}25)}{120}
}
=\sqrt{0{,}00315625}
\approx\boxed{0{,}05618}.
\]

Khoảng Wald 95% cho **hiệu Oct − Sep**:

\[
0{,}10\pm1{,}96(0{,}05618)
\approx\boxed{[-0{,}0101,\ 0{,}2101]}.
\]

Tức khoảng **−1,01 tới +21,01 điểm phần trăm** theo giả định xấp xỉ. Khoảng chứa 0, nên bằng phép tính này **chưa có bằng chứng thống kê đủ mạnh ở mốc 5%** để khẳng định Oct khác Sep. Đồng thời nó **không chứng minh hai tháng bằng nhau**, và **không** phải khoảng dự báo chắc chắn cho tương lai.

### 18.2. Kiểm định tỷ lệ hai nhóm, không mặc định causal effect

Kiểm định pooled two-proportion z-test (hai phía) dùng:

\[
\widehat p_{pool}
=\frac{90+68}{120+80}
=\frac{158}{200}
=0{,}79,
\]

\[
\mathrm{SE}_{H_0}
=\sqrt{0{,}79(1-0{,}79)
\left(\frac1{120}+\frac1{80}\right)}
\approx0{,}05879.
\]

\[
z\approx0{,}10/0{,}05879
\approx1{,}70,
\qquad p_{\text{hai phía}}\approx0{,}089.
\]

Đó là **xấp xỉ mô tả trên dữ liệu giả định** với giả định độc lập, không là kết luận rằng **tháng October gây renewal tốt hơn**. Hai cohort không được ngẫu nhiên hóa theo tháng và có thể khác seasonality, plan/tenure mix hoặc sales process.

### 18.3. Khi không nên dùng đơn giản phép z độc lập

- Một customer có nhiều cycle hoặc nhiều contracts ⇒ các outcome có thể **tương quan theo khách**.
- Cohort rất nhỏ/renewal gần 0% hoặc 100% ⇒ Wald CI có thể kém; dùng **Wilson/Newcombe**, exact test phù hợp hoặc bootstrap đúng đơn vị.
- So nhiều tháng, nhiều phân khúc ⇒ xem xét multiple comparisons và phân tích tiền định.
- Có late-arriving events, missing hoặc outcome chưa mature ⇒ phải sửa dữ liệu trước; không có phương pháp kiểm định nào cứu được denominator sai.

Nếu dữ liệu có account clusters, có thể dùng cluster-robust SE/cluster bootstrap hoặc mô hình phân tầng theo thiết kế. **Đừng bootstrap từng dòng invoice như thể mỗi dòng là một contract độc lập.**

## 19. Tính khoảng tin cậy cho một tỷ lệ gia hạn

Nếu outcome là Bernoulli trên các renewal cycles độc lập, khoảng tin cậy **Wilson** thường đáng dùng hơn khoảng Wald riêng từng tỷ lệ, đặc biệt ở mẫu nhỏ hoặc tỷ lệ gần 0/1:

\[
\widehat p=x/n,\qquad z=1{,}96,\qquad D=1+z^2/n,
\]

\[
\boxed{
\mathrm{Wilson}_{95\%}
=\frac{
\widehat p+z^2/(2n)
\ \pm\
z\sqrt{
\widehat p(1-\widehat p)/n+z^2/(4n^2)
}
}{D}.
}
\]

Trong đó `x` là số renewed trong window, `n` là số eligible **đã trưởng thành và đầy đủ dữ liệu**. Khoảng tin cậy diễn giải **bất định lấy mẫu/biến động** dưới giả định của phương pháp, không khắc phục coverage thiếu hoặc thiên lệch do chọn mẫu.

### 19.1. Khoảng tin cậy không phải “độ chính xác 95% tuyệt đối”

Một CI 95% không có nghĩa “xác suất 95% renewal rate thực nằm trong khoảng này” theo diễn giải frequentist thông thường. Nếu thực hiện rất nhiều mẫu độc lập và lặp lại quy trình, khoảng được dựng theo công thức sẽ chứa tham số cố định trong khoảng 95% số lần dưới giả định mô hình.

Nếu dataset là **toàn bộ hợp đồng** của ba tháng chứ không phải một mẫu ngẫu nhiên, count rate là **tỷ lệ đúng trên population lịch sử đó** khi nguồn đầy đủ. CI khi ấy chỉ có ý nghĩa nếu muốn suy rộng sang một **quá trình sinh cohort trong tương lai** và chấp nhận giả định stochastic; không tự làm chênh lệch lịch sử thành causal claim.

### 19.2. Khoảng cho hiệu tỷ lệ và công việc lặp lại

Với hai nhóm, có thể dùng **Newcombe/Wilson** cho hiệu tỷ lệ hoặc mô hình logistic/hierarchical nếu cần điều chỉnh mix. Không chọn phương pháp **sau khi nhìn thấy p-value** chỉ để có “significant” result. Trước khi phân tích nhiều cohort, nên công bố sẵn primary comparison, window 30d, population, account clustering và cách xử lý missingness.

## 20. Điều chỉnh cơ cấu trước khi so cohort

Giả sử October có nhiều hợp đồng auto-renew hơn September. Tỷ lệ aggregate 85% vs 75% có thể đến từ **composition**, không từ cải thiện vận hành trong mỗi nhóm.

Một ví dụ **độc lập** để thấy composition:

| Cohort | Auto-renew eligible | Auto-renew thành công | Manual eligible | Manual thành công |
| --- | ---: | ---: | ---: | ---: |
| **Tháng A** | 20 | 18 (90%) | 80 | 48 (60%) |
| **Tháng B** | 80 | 72 (90%) | 20 | 12 (60%) |

Trong cả hai nhóm con, tỷ lệ **auto 90%**, **manual 60%** **không hề đổi**, nhưng tổng:

\[
\mathrm{A}=66/100=66\%,
\quad
\mathrm{B}=84/100=84\%.
\]

Sự khác biệt 18 điểm phần trăm hoàn toàn do cơ cấu auto/manual.

Nếu muốn so trên **reference mix 50% auto/50% manual**, tỷ lệ chuẩn hóa cả hai:

\[
0{,}5(90\%)+0{,}5(60\%)
=\boxed{75\%}.
\]

Điều này minh họa **direct standardization**, không áp đặt rằng tỷ lệ sau chuẩn hóa nhất thiết “đúng hơn” mọi trường hợp. Phải chọn mục tiêu: đánh giá performance thực của tổng danh mục, hay đánh giá performance **giữ mix cố định**.

### 20.1. Không đánh đồng chuẩn hóa với ước lượng nhân quả

Chuẩn hóa các biến như auto-renew, plan, tenure, ARR bands có thể giúp so **cohort có cơ cấu tương đồng**, nhưng vẫn có những khác biệt **không quan sát** như trải nghiệm dịch vụ, thay đổi giá và chiến dịch. Các biến được dùng để điều chỉnh phải là **pre-renewal characteristics** phù hợp; tránh điều chỉnh biến sau can thiệp nếu cần causal effect.

### 20.2. Khi Simpson’s paradox có thể xuất hiện

Tỷ lệ tổng có thể đi lên dù không có cải thiện (hoặc kém đi) trong từng phân khúc, nếu trọng số nhóm thay đổi. Để phát hiện:

- Xuất **denominator và numerator** theo auto/manual, plan và ARR size.
- Vẽ rate **trong từng phân khúc** và rate tổng.
- Tính standardized rate trên một **reference mix công bố**.
- Kiểm tra nhóm quá nhỏ và biến động theo mùa.

Không lấy một biểu đồ tổng 3 tháng làm căn cứ duy nhất để kết luận đội Customer Success đã cải thiện.

## 21. Data contract và sơ đồ luồng dữ liệu renewal

Một kiến trúc phân tích có thể có những bảng:

| Bảng logic | Grain | Trường cốt lõi | Vai trò |
| --- | --- | --- | --- |
| `renewal_obligations` | Một **renewal cycle đến hạn** | `renewal_cycle_id`, `due_at`, `due_arr`, `eligible` | Source of truth cho denominator |
| `contract_lineage` | Một quan hệ nguồn→hợp đồng mới có phân bổ | `old_cycle_id`, `new_contract_id`, `allocated_arr` | Giữ một cycle khi hợp đồng đổi ID/gộp/tách |
| `renewal_confirmations` | Một xác nhận đủ điều kiện/phiên bản | `confirmation_id`, `source_cycle_id`, `confirmed_at`, `valid_as_of` | Nguồn numerator, cần dedup |
| `renewal_attempts` | Một thử gia hạn/thu tiền | `attempt_id`, `status`, `attempted_at` | Dunning, không trực tiếp là renewal |
| `renewal_arr_adjustments` | Một event contraction/expansion có ID | `adjustment_id`, `source_cycle_id`, `amount` | Giải thích khác ARR sau gia hạn |
| `data_coverage` | Một cycle hoặc ngày × nguồn | `covered_through`, `is_complete` | Phân biệt 0 và UNKNOWN |
| `invoice_lines` | Một dòng invoice | `invoice_line_id`, `cycle_id` | Billings riêng, không là renewal confirmation |
| `payment_allocations` | Một khoản tiền phân bổ | `allocation_id`, `cycle_id` | Collected cash riêng |

Sơ đồ minh họa:

~~~mermaid
flowchart TD
    A["Renewal obligations: 1 cycle/due date"] --> E["Cohort fact: 1 cycle"]
    B["Renewal confirmation events: 0..N"] --> C["Dedup + validate lineage/reversals"]
    C --> E
    D["Event coverage / as-of watermark"] --> E
    F["ARR changes: contraction/expansion"] --> G["Aggregate to 1 cycle"]
    G --> E
    E --> H["Group by original due month + maturity"]
    H --> I["Count renewal rate 30d"]
    H --> J["Gross/net due-cohort ARR retention"]
    H --> K["On-time/grace curves + quality flags"]
~~~

**Nguyên tắc:** mọi nhánh nguồn có thể nhiều dòng phải được tổng hợp về **một dòng/renewal_cycle_id** trước khi JOIN tới denominator. Nếu một cycle có ba payment attempts và hai invoices, JOIN trực tiếp cả hai tạo sáu hàng cho cycle đó, khiến `COUNT(*)`, ARR hoặc count renewed bị nhân.

### 21.1. Snapshot có thể cần hai loại thời gian

Nếu `due_at` được cập nhật sau khi khách gia hạn, lưu hoặc dựng **original due date** theo trạng thái **trước renewal decision**; không dùng `next_renewal_date` đã dịch sang năm sau để tái lập cohort cũ. Với data versioning, có thể cần:

- `valid_time`: khi điều khoản có hiệu lực trong hợp đồng.
- `recorded_at`: khi dữ liệu được nhập vào hệ thống.
- `data_as_of`: dữ liệu biết tới snapshot nào.
- `contract_policy_version`: quy tắc eligibility/renewal/ARR normalization.

Đây là lý do **event sourcing hoặc snapshot history** thường cần thiết để tái lập chính xác renewal rate các tháng trước.

## 22. Đếm gia hạn theo hợp đồng đến hạn, không theo renewal event tháng giao dịch

Một query sai phổ biến:

~~~sql
-- SAI: numerator và denominator không gắn cùng due-cycle cohort.
SELECT
  DATE_TRUNC('month', renewal_confirmed_at) AS month,
  COUNT(*) AS renewal_events
FROM renewal_confirmations
GROUP BY 1;
~~~

Kết quả trên chỉ cho biết **bao nhiêu sự kiện xác nhận gia hạn được ghi nhận trong tháng**, với rủi ro nhiều sự kiện/phiên bản cho cùng cycle. Nó không thể đứng một mình làm numerator cho `renewal_rate_by_due_month`. Một gia hạn trước hạn có thể khiến numerator tháng September tăng nhưng denominator thuộc October.

Query denominator cũng thường sai nếu:

~~~sql
-- SAI: tổng subscription hiện đang active không phải số due.
SELECT COUNT(*) FROM subscriptions
WHERE status = 'active';
~~~

Một hợp đồng active có thể tới tận năm sau mới due. Muốn so renewal tháng October, cần **đúng tập eligible October due cycles**, kể cả những cycle đến hạn đã không gia hạn và không còn active ở snapshot.

## 23. Thuật toán xử lý một renewal cycle

Cho một cycle đủ điều kiện:

1. **Khóa mẫu số:** định danh `renewal_cycle_id` tại `original_due_date`, giữ `due_arr` và mọi thuộc tính pre-renewal.
2. **Nối xác nhận hợp lệ:** dùng `source_cycle_id` hoặc lineage có phân bổ, loại draft/attempts và các event bị reversal theo snapshot.
3. **Chọn thời điểm sớm nhất hợp lệ:** `first_valid_confirmation_at`, nếu có nhiều confirmation cho một cycle.
4. **Xác nhận có trong window:** `first_valid_confirmation_at ≤ due+30d` và không trước giới hạn early-renewal nếu chính sách đặt ra.
5. **Gắn maturity flag:** `data_as_of ≥ due+30d`.
6. **Gắn completeness:** renewal event source đã covered đến ít nhất due+30d, lineage và ARR ledger đủ để báo các metric tương ứng.
7. **Gắn trạng thái cuối:** renewed on-time/grace, not-renewed, pending hoặc unknown.
8. **Đo ARR:** renewed base ARR, contraction/expansion từ sổ/bridge có tổng không nhân đôi; không lấy tất cả new contract ARR của khách làm expansion.
9. **Group by original due month:** tính count, gross/net ARR, rates, khoảng tin cậy và QA.

### 23.1. Không có ngày gia hạn không có nghĩa không gia hạn

`NULL first_valid_confirmation_at` có thể do:

- Chưa có renewal thật.
- Sự kiện chưa ingest xong.
- Mã hợp đồng mới chưa được nối lineage.
- Chu kỳ chưa đủ cửa sổ.
- Renewal bị đảo trạng thái nên không còn hợp lệ.

Vì vậy chỉ gán **NOT_RENEWED** nếu **mature + đủ coverage + có logic lineage đáng tin**. Nếu không, `NULL` phải đi kèm trạng thái **PENDING** hoặc **UNKNOWN**, không là 0 tài chính.

## 24. Python/pandas: dựng bộ dữ liệu synthetic ở grain renewal cycle

Đoạn Python dưới đây **tự chứa**, tạo **410 renewal cycles** thuộc bốn tháng Aug–Nov/2026. Nó chỉ dùng dữ liệu giả định; các ngày ký/đến hạn và ARR được thiết kế để kiểm tra lại những phép tính trong mục 6, 10 và 12.

~~~python
import pandas as pd
import numpy as np

DATA_AS_OF = pd.Timestamp("2026-12-15 23:59:59", tz="UTC")
GRACE_DAYS = 30

COHORT_SPEC = [
    dict(
        month="2026-08", due_date="2026-08-15",
        eligible_n=100, on_time=75, in_grace=7,
        base_arr_vnd=12_000_000,
        contraction_n=6, contraction_each_vnd=6_000_000,
        expansion_n=7, expansion_each_vnd=12_000_000,
    ),
    dict(
        month="2026-09", due_date="2026-09-15",
        eligible_n=120, on_time=80, in_grace=10,
        base_arr_vnd=10_000_000,
        contraction_n=12, contraction_each_vnd=5_000_000,
        expansion_n=9, expansion_each_vnd=10_000_000,
    ),
    dict(
        month="2026-10", due_date="2026-10-15",
        eligible_n=80, on_time=60, in_grace=8,
        base_arr_vnd=12_000_000,
        contraction_n=4, contraction_each_vnd=6_000_000,
        expansion_n=4, expansion_each_vnd=12_000_000,
    ),
    dict(
        month="2026-11", due_date="2026-11-25",
        eligible_n=110, on_time=46, in_grace=7,
        base_arr_vnd=8_000_000,
        contraction_n=0, contraction_each_vnd=0,
        expansion_n=0, expansion_each_vnd=0,
    ),
]

rows = []
for sp in COHORT_SPEC:
    due_at = pd.Timestamp(sp["due_date"], tz="UTC")
    renewed_n = sp["on_time"] + sp["in_grace"]
    assert 0 <= renewed_n <= sp["eligible_n"]
    assert sp["contraction_n"] + sp["expansion_n"] <= renewed_n
    for k in range(sp["eligible_n"]):
        # Các hợp đồng là độc lập trong ví dụ;
        # mỗi cycle có customer và subscription ID riêng.
        if k < sp["on_time"]:
            confirmation_at = due_at - pd.Timedelta(days=5)
        elif k < renewed_n:
            confirmation_at = due_at + pd.Timedelta(days=10)
        else:
            confirmation_at = pd.NaT

        contraction = (
            sp["contraction_each_vnd"]
            if k < sp["contraction_n"] else 0
        )
        expansion = (
            sp["expansion_each_vnd"]
            if (
                sp["contraction_n"] <= k
                < sp["contraction_n"] + sp["expansion_n"]
            ) else 0
        )
        renewed = k < renewed_n
        rows.append(dict(
            renewal_cycle_id=f"RC-{sp['month']}-{k+1:04d}",
            customer_id=f"CUST-{sp['month']}-{k+1:04d}",
            source_contract_id=f"K-{sp['month']}-{k+1:04d}",
            original_due_at=due_at,
            due_month=sp["month"],
            due_arr_vnd=sp["base_arr_vnd"],
            eligible=True,
            event_coverage_complete=True,
            first_confirmation_at=confirmation_at,
            contraction_vnd=contraction,
            expansion_vnd=expansion,
            renewed_arr_vnd=(
                sp["base_arr_vnd"] - contraction + expansion
                if renewed else np.nan
            ),
        ))

cycles = pd.DataFrame(rows).sort_values(
    ["original_due_at", "renewal_cycle_id"]
).reset_index(drop=True)

assert len(cycles) == 410
assert cycles["renewal_cycle_id"].is_unique
assert cycles["customer_id"].is_unique
assert cycles["source_contract_id"].is_unique
assert cycles["eligible"].all()
assert cycles["event_coverage_complete"].all()
assert (cycles["due_arr_vnd"] > 0).all()
assert cycles.groupby("due_month").size().to_dict() == {
    "2026-08": 100,
    "2026-09": 120,
    "2026-10": 80,
    "2026-11": 110,
}
assert cycles["due_arr_vnd"].sum() == (
    1_200_000_000+1_200_000_000
    +960_000_000+880_000_000
)
print("One row per synthetic renewal cycle:", cycles.shape)
~~~

### 24.1. Giới hạn đã chủ động của bộ dữ liệu

Mỗi cycle được gắn **một customer khác nhau** để phép tính count-level độc lập đơn giản; đây là giả định để dạy, **không phải đặc tính bắt buộc của hệ thống thật**. Trong thực tế, nhiều contracts/cycles có thể cùng customer; khi đó standard errors cần xem xét clustering. Cũng không giả định mọi cohort trong đời thật có cùng ARR trên mỗi contract, hay chỉ xảy ra grace renewal ở ngày thứ 10.

### 24.2. ARR sau gia hạn dương, nhưng không phải dữ liệu invoice

`renewed_arr_vnd` được định nghĩa là ARR **được hợp đồng tiếp tục trong phạm vi cycle**, không phải cash received. Một giá trị âm hoặc bằng 0 sau “renewal” cần được kiểm tra lại định nghĩa *renewal vs churn*; trong bộ này mọi hợp đồng marked renewed đều có ARR sau gia hạn dương.

## 25. Python: phân loại gia hạn, trưởng thành và trạng thái

Chạy tiếp từ `cycles` ở mục 24. Một renewal **được thấy trong window** có thể có kết quả dương đã xác nhận khi cohort còn chưa trưởng thành; vì vậy tách riêng `renewal_seen_within_30d` và `window_mature`.

~~~python
window_end = (
    cycles["original_due_at"] + pd.Timedelta(days=GRACE_DAYS)
)
confirmed = cycles["first_confirmation_at"].notna()
known_as_of = (
    confirmed
    & (cycles["first_confirmation_at"] <= DATA_AS_OF)
)

cycles["on_time"] = (
    known_as_of
    & (
        cycles["first_confirmation_at"]
        <= cycles["original_due_at"]
    )
)
cycles["in_grace"] = (
    known_as_of
    & (
        cycles["first_confirmation_at"]
        > cycles["original_due_at"]
    )
    & (cycles["first_confirmation_at"] <= window_end)
)
cycles["renewal_seen_within_30d"] = (
    cycles["on_time"] | cycles["in_grace"]
)
cycles["window_mature"] = (
    window_end <= DATA_AS_OF
)
cycles["outcome_final"] = (
    cycles["window_mature"]
    & cycles["event_coverage_complete"]
)

cycles["renewal_status"] = np.select(
    [
        cycles["outcome_final"] & cycles["on_time"],
        cycles["outcome_final"] & cycles["in_grace"],
        cycles["outcome_final"] & ~cycles["renewal_seen_within_30d"],
        ~cycles["outcome_final"] & cycles["renewal_seen_within_30d"],
    ],
    [
        "RENEWED_ON_TIME",
        "RENEWED_IN_GRACE",
        "NOT_RENEWED",
        "CONFIRMED_PENDING_WINDOW",
    ],
    default="PENDING_WINDOW_OR_UNKNOWN",
)

# Mỗi row ở đây có một due cycle; chưa JOIN raw events.
assert not cycles.duplicated(["renewal_cycle_id"]).any()
assert cycles["on_time"].sum() == 75+80+60+46
assert cycles["in_grace"].sum() == 7+10+8+7
assert cycles["renewal_seen_within_30d"].sum() == 293
assert cycles["outcome_final"].sum() == 300

nov = cycles.loc[cycles["due_month"] == "2026-11"]
assert len(nov) == 110
assert nov["renewal_seen_within_30d"].sum() == 53
assert not nov["outcome_final"].any()
assert (nov["renewal_status"] == "CONFIRMED_PENDING_WINDOW").sum() == 53
assert (nov["renewal_status"] == "PENDING_WINDOW_OR_UNKNOWN").sum() == 57

for month in ["2026-08", "2026-09", "2026-10"]:
    assert cycles.loc[
        cycles["due_month"] == month, "outcome_final"
    ].all()

print(cycles[[
    "renewal_cycle_id", "due_month",
    "first_confirmation_at", "on_time", "in_grace",
    "window_mature", "outcome_final", "renewal_status",
]].head(12).to_string(index=False))
~~~

### 25.1. Trong production phải tách PENDING và UNKNOWN

`PENDING_WINDOW_OR_UNKNOWN` trong code giáo trình là trạng thái dự phòng cho row chưa final. Với dữ liệu thật, nên phân tách rõ:

~~~text
window_mature == false
    → PENDING_WINDOW (có thể đã confirmed sớm).

window_mature == true AND coverage_complete == false
    → UNKNOWN_COVERAGE (không khẳng định NOT_RENEWED).

window_mature == true AND coverage_complete == true
    → RENEWED_ON_TIME / RENEWED_IN_GRACE / NOT_RENEWED.
~~~

Không dùng `np.select` làm thay cho kiểm tra event lineage/reversal ở nguồn. Trong bộ này `event_coverage_complete=True` cho cả 410 cycle, nhưng **maturity Nov vẫn False** nên không bị coi là fail renewal.

## 26. Python: tính rate bằng denominator các cohort đã mature

Hàm tổng hợp trước hết kiểm tra **cohort có đủ window toàn bộ** hay chưa. Mục tiêu chính của dashboard ở đây là **full-month 30d renewal**, không phân tích riêng matured subset của November.

~~~python
cohort_status = (
    cycles.groupby("due_month")
    .agg(
        eligible_n=("renewal_cycle_id", "count"),
        full_cohort_final=("outcome_final", "all"),
        renewed_seen=("renewal_seen_within_30d", "sum"),
        on_time_seen=("on_time", "sum"),
        in_grace_seen=("in_grace", "sum"),
    )
    .reset_index()
)

cohort_status["renewal_rate_30d"] = np.where(
    cohort_status["full_cohort_final"],
    cohort_status["renewed_seen"] / cohort_status["eligible_n"],
    np.nan,
)
cohort_status["on_time_rate_30d_cohort"] = np.where(
    cohort_status["full_cohort_final"],
    cohort_status["on_time_seen"] / cohort_status["eligible_n"],
    np.nan,
)
cohort_status["observed_to_date_fraction"] = (
    cohort_status["renewed_seen"] / cohort_status["eligible_n"]
)

actual = cohort_status.set_index("due_month")
assert actual.loc["2026-08", "eligible_n"] == 100
assert actual.loc["2026-09", "eligible_n"] == 120
assert actual.loc["2026-10", "eligible_n"] == 80
assert actual.loc["2026-11", "eligible_n"] == 110
assert actual.loc["2026-08", "renewed_seen"] == 82
assert actual.loc["2026-09", "renewed_seen"] == 90
assert actual.loc["2026-10", "renewed_seen"] == 68
assert actual.loc["2026-11", "renewed_seen"] == 53
assert np.isclose(
    actual.loc["2026-08", "renewal_rate_30d"], 0.82
)
assert np.isclose(
    actual.loc["2026-09", "renewal_rate_30d"], 0.75
)
assert np.isclose(
    actual.loc["2026-10", "renewal_rate_30d"], 0.85
)
assert pd.isna(
    actual.loc["2026-11", "renewal_rate_30d"]
)
assert np.isclose(
    actual.loc["2026-11", "observed_to_date_fraction"],
    53/110
)

print(cohort_status.round(4).to_string(index=False))
~~~

### 26.1. Đừng lấy “observed-to-date” làm final bằng cách `fillna(0)`

Trong bảng:

- `renewal_rate_30d` của November là **NaN** có ý nghĩa **chưa đủ thời gian quan sát**.
- `observed_to_date_fraction` của November ≈**0,4818**, nhưng có mốc snapshot và chưa final.
- Ba cohort mature có số observed-to-date bằng final chỉ vì mọi cửa sổ đã kết thúc và coverage đầy đủ.

Một biểu đồ final 30d phải để **November trống hoặc ghi PENDING**, không tự hiển thị 0% hay 48,18% như kết quả tương đương ba tháng trước.

## 27. Python: tính due ARR, contraction, expansion và retained ARR

Ở bộ synthetic, những chu kỳ đã gia hạn sớm/trong grace mới có `contraction_vnd` hoặc `expansion_vnd` khác 0. Định nghĩa `renewed_base_arr_vnd` là due ARR **chỉ trên chu kỳ renewed 30d**. Tính ARR final chỉ cho **300 cycle mature**, không tính financial retention final November.

~~~python
cycles["renewed_base_arr_vnd"] = np.where(
    cycles["renewal_seen_within_30d"],
    cycles["due_arr_vnd"],
    0,
)

mature = cycles.loc[cycles["outcome_final"]].copy()
assert len(mature) == 300
arr_by_due_month = (
    mature.groupby("due_month", as_index=False)
    .agg(
        eligible_n=("renewal_cycle_id", "count"),
        renewed_n=("renewal_seen_within_30d", "sum"),
        due_arr_vnd=("due_arr_vnd", "sum"),
        renewed_base_arr_vnd=("renewed_base_arr_vnd", "sum"),
        contraction_arr_vnd=("contraction_vnd", "sum"),
        expansion_arr_vnd=("expansion_vnd", "sum"),
    )
)
arr_by_due_month["gross_retained_arr_vnd"] = (
    arr_by_due_month["renewed_base_arr_vnd"]
    - arr_by_due_month["contraction_arr_vnd"]
)
arr_by_due_month["net_retained_arr_vnd"] = (
    arr_by_due_month["gross_retained_arr_vnd"]
    + arr_by_due_month["expansion_arr_vnd"]
)
arr_by_due_month["count_renewal_rate"] = (
    arr_by_due_month["renewed_n"]
    / arr_by_due_month["eligible_n"]
)
arr_by_due_month["arr_weighted_renewal_rate"] = (
    arr_by_due_month["renewed_base_arr_vnd"]
    / arr_by_due_month["due_arr_vnd"]
)
arr_by_due_month["gross_arr_retention"] = (
    arr_by_due_month["gross_retained_arr_vnd"]
    / arr_by_due_month["due_arr_vnd"]
)
arr_by_due_month["net_arr_retention"] = (
    arr_by_due_month["net_retained_arr_vnd"]
    / arr_by_due_month["due_arr_vnd"]
)

expected = {
    "2026-08": {
        "eligible_n": 100, "renewed_n": 82,
        "due_arr_vnd": 1_200_000_000,
        "renewed_base_arr_vnd": 984_000_000,
        "contraction_arr_vnd": 36_000_000,
        "expansion_arr_vnd": 84_000_000,
        "gross_retained_arr_vnd": 948_000_000,
        "net_retained_arr_vnd": 1_032_000_000,
    },
    "2026-09": {
        "eligible_n": 120, "renewed_n": 90,
        "due_arr_vnd": 1_200_000_000,
        "renewed_base_arr_vnd": 900_000_000,
        "contraction_arr_vnd": 60_000_000,
        "expansion_arr_vnd": 90_000_000,
        "gross_retained_arr_vnd": 840_000_000,
        "net_retained_arr_vnd": 930_000_000,
    },
    "2026-10": {
        "eligible_n": 80, "renewed_n": 68,
        "due_arr_vnd": 960_000_000,
        "renewed_base_arr_vnd": 816_000_000,
        "contraction_arr_vnd": 24_000_000,
        "expansion_arr_vnd": 48_000_000,
        "gross_retained_arr_vnd": 792_000_000,
        "net_retained_arr_vnd": 840_000_000,
    },
}

by_month = arr_by_due_month.set_index("due_month")
for month, fields in expected.items():
    for field, value in fields.items():
        assert int(by_month.loc[month, field]) == value

assert mature["renewal_seen_within_30d"].sum() == 240
assert mature["due_arr_vnd"].sum() == 3_360_000_000
assert mature["renewed_base_arr_vnd"].sum() == 2_700_000_000
assert mature["contraction_vnd"].sum() == 120_000_000
assert mature["expansion_vnd"].sum() == 222_000_000
assert np.isclose(
    mature["renewed_base_arr_vnd"].sum()
    / mature["due_arr_vnd"].sum(),
    2_700/3_360
)
assert np.isclose(
    arr_by_due_month["gross_retained_arr_vnd"].sum()
    / arr_by_due_month["due_arr_vnd"].sum(),
    2_580/3_360
)
assert np.isclose(
    arr_by_due_month["net_retained_arr_vnd"].sum()
    / arr_by_due_month["due_arr_vnd"].sum(),
    2_802/3_360
)

print(arr_by_due_month.round(4).to_string(index=False))
~~~

### 27.1. Vì sao không `SUM(new_contract_arr)` qua bảng hợp đồng mới?

Nếu khách có **nhiều hợp đồng mới**, một số hợp đồng là mua mới khác sản phẩm, một số là tiếp tục scope cũ, bảng contract mới không tự biết **bao nhiêu ARR gốc được giữ lại**. `renewed_new_arr_vnd` phải được gắn hoặc phân bổ về **source due cycle**, và khi nhiều dòng hợp đồng mới cùng nguồn cần reconcile tổng. Đừng ghi toàn bộ cross-sell không liên quan thành expansion của cohort gia hạn.

### 27.2. ARR retained không bằng cash collected

Một hợp đồng được gia hạn với ARR 12 triệu/năm nhưng thanh toán theo tháng sẽ có **ARR 12m**, **MRR 1m**, và cash collected tùy kỳ/đợt. Không cộng 12m ARR vào “doanh thu tháng ký” như một khoản recognized revenue. Nếu muốn phân tích collection, dùng payment/receivables ledger với grain riêng và policy ghi nhận khác.

## 28. Python: Wilson CI và phép so tỷ lệ Sep–Oct

Dùng hoàn toàn thư viện chuẩn Python/NumPy cho z-test xấp xỉ; không bắt buộc `scipy`. Giả định các cycle độc lập chỉ để minh họa phép tính.

~~~python
import math

def wilson_interval(successes, trials, z=1.96):
    if trials <= 0:
        return (np.nan, np.nan)
    p_hat = successes / trials
    z2 = z*z
    denom = 1 + z2/trials
    center = (p_hat + z2/(2*trials))/denom
    half = (
        z*math.sqrt(
            p_hat*(1-p_hat)/trials
            + z2/(4*trials*trials)
        )/denom
    )
    return center-half, center+half

for month in ["2026-08", "2026-09", "2026-10"]:
    row = actual.loc[month]
    low, high = wilson_interval(
        int(row["renewed_seen"]), int(row["eligible_n"])
    )
    print(month, "rate:", row["renewal_rate_30d"],
          "Wilson 95%:", (low, high))
    assert 0 <= low <= high <= 1

p_sep, n_sep = 90/120, 120
p_oct, n_oct = 68/80, 80
diff = p_oct - p_sep
se_unpooled = math.sqrt(
    p_oct*(1-p_oct)/n_oct
    + p_sep*(1-p_sep)/n_sep
)
ci_diff = (
    diff - 1.96*se_unpooled,
    diff + 1.96*se_unpooled,
)

p_pool = (90+68)/(120+80)
se_pool = math.sqrt(
    p_pool*(1-p_pool)*(1/n_sep+1/n_oct)
)
z_stat = diff/se_pool
p_two_sided = math.erfc(abs(z_stat)/math.sqrt(2))

assert np.isclose(diff, 0.10)
assert np.isclose(se_unpooled, math.sqrt(0.00315625))
assert ci_diff[0] < 0 < ci_diff[1]
assert 0.08 < p_two_sided < 0.10
print({
    "oct_minus_sep_pp": diff*100,
    "approx_95pct_CI_difference_pp": tuple(
        round(v*100, 2) for v in ci_diff
    ),
    "pooled_two_sided_z": z_stat,
    "two_sided_p_approx": p_two_sided,
})
~~~

**Giới hạn:** các số `p-value` và CI ở đây chỉ là **tính toán dưới giả định độc lập**. Nếu một khách có nhiều contracts/cycles, clustering cần xử lý; nếu đang cố đo tác động chăm sóc khách hàng, so hai tháng không randomize không xác định được causal effect.

## 29. Python: dựng day-0/day-15/day-30 renewal curves

Mỗi cycle có `first_confirmation_at` hoặc `NaT`. Với mỗi tuổi `t` ngày, chỉ công bố rate của **toàn cohort** khi tất cả cycle trong cohort đã được quan sát tới `due_at+t`. Nhờ vậy November được so ở `day15`, không được đưa vào `day30`.

~~~python
curve_rows = []
for month, g in cycles.groupby("due_month", sort=True):
    n = len(g)
    for day in [0, 15, 30]:
        horizon = (
            g["original_due_at"] + pd.Timedelta(days=day)
        )
        complete_to_horizon = bool(
            (horizon <= DATA_AS_OF).all()
            and g["event_coverage_complete"].all()
        )
        renew_by_day = (
            g["first_confirmation_at"].notna()
            & (g["first_confirmation_at"] <= horizon)
            & (g["first_confirmation_at"] <= DATA_AS_OF)
        )
        curve_rows.append(dict(
            due_month=month,
            age_after_due_days=day,
            eligible_n=n,
            complete_to_horizon=complete_to_horizon,
            renewed_by_horizon=(
                int(renew_by_day.sum())
                if complete_to_horizon else pd.NA
            ),
            renewal_rate=(
                float(renew_by_day.mean())
                if complete_to_horizon else np.nan
            ),
        ))

curve = pd.DataFrame(curve_rows)
curve_pivot = curve.pivot(
    index="due_month",
    columns="age_after_due_days",
    values="renewal_rate",
)

assert np.isclose(curve_pivot.loc["2026-08", 0], 0.75)
assert np.isclose(curve_pivot.loc["2026-08", 30], 0.82)
assert np.isclose(curve_pivot.loc["2026-09", 0], 80/120)
assert np.isclose(curve_pivot.loc["2026-09", 15], 0.75)
assert np.isclose(curve_pivot.loc["2026-10", 30], 0.85)
assert np.isclose(curve_pivot.loc["2026-11", 0], 46/110)
assert np.isclose(curve_pivot.loc["2026-11", 15], 53/110)
assert pd.isna(curve_pivot.loc["2026-11", 30])

print("Renewal rate by same age after due date:")
print((curve_pivot*100).round(2))
~~~

### 29.1. Bảng day-15 không tự là số final của tháng

November day15 `53/110≈48,18\%` trong ví dụ, và August day15 82%, September day15 75%, October day15 85%. Đây là so sánh **cùng tuổi 15 ngày sau hạn**, nhưng November vẫn khác lịch và mùa vụ; không tự nói “November chắc chắn kém” hoặc “sẽ không thêm ai renew sau day15” chỉ vì ví dụ synthetic của ba tháng trước không có sự kiện ở ngày 16–30.

### 29.2. Đường thời gian theo due date có thể lệch với dòng tiền

Gia hạn được xác nhận trước hạn, doanh thu có thể bắt đầu từ kỳ tiếp theo, còn cash có thể về sau. `R_c(t)` là **cumulative confirmations by event time relative to due**, không phải cumulative cash collection.

## 30. Base R: tạo contract cycles tự chứa

Đoạn **base R** dưới đây tái tạo đúng 410 renewal cycles, trạng thái 30d và ARR của bộ dữ liệu, không cần package ngoài. Tất cả ngày được mô hình theo **UTC calendar date** đã thống nhất trong tình huống; với timestamp thực có timezone cần chuẩn hóa đúng nghiệp vụ.

~~~r
as_of <- as.Date("2026-12-15")
grace_days <- 30L

spec <- data.frame(
  due_month = c("2026-08","2026-09","2026-10","2026-11"),
  due_date = as.Date(c(
    "2026-08-15","2026-09-15",
    "2026-10-15","2026-11-25"
  )),
  n = c(100L,120L,80L,110L),
  on_time = c(75L,80L,60L,46L),
  grace = c(7L,10L,8L,7L),
  due_arr_each = c(12000000,10000000,12000000,8000000),
  contraction_n = c(6L,12L,4L,0L),
  contraction_each = c(6000000,5000000,6000000,0),
  expansion_n = c(7L,9L,4L,0L),
  expansion_each = c(12000000,10000000,12000000,0),
  stringsAsFactors = FALSE
)

make_cohort <- function(s) {
  k <- seq_len(s$n)
  is_on_time <- k <= s$on_time
  is_grace <- k > s$on_time &
    k <= (s$on_time+s$grace)
  is_renewed <- is_on_time | is_grace
  confirmation <- as.Date(
    rep(NA_real_, length(k)), origin="1970-01-01"
  )
  confirmation[is_on_time] <- s$due_date-5L
  confirmation[is_grace] <- s$due_date+10L

  contraction <- ifelse(
    k <= s$contraction_n, s$contraction_each, 0
  )
  expansion <- ifelse(
    k > s$contraction_n &
      k <= (s$contraction_n+s$expansion_n),
    s$expansion_each, 0
  )
  data.frame(
    renewal_cycle_id = sprintf(
      "RC-%s-%04d", s$due_month, k
    ),
    due_month = s$due_month,
    due_date = s$due_date,
    confirmation_date = confirmation,
    due_arr_vnd = s$due_arr_each,
    contraction_arr_vnd = contraction,
    expansion_arr_vnd = expansion,
    stringsAsFactors = FALSE
  )
}

cycles <- do.call(rbind, lapply(
  seq_len(nrow(spec)),
  function(i) make_cohort(spec[i, ])
))
rownames(cycles) <- NULL

stopifnot(
  nrow(cycles) == 410L,
  !anyDuplicated(cycles$renewal_cycle_id),
  all(cycles$due_arr_vnd > 0),
  sum(cycles$due_month == "2026-08") == 100L,
  sum(cycles$due_month == "2026-09") == 120L,
  sum(cycles$due_month == "2026-10") == 80L,
  sum(cycles$due_month == "2026-11") == 110L
)

cycles$window_end <- cycles$due_date + grace_days
cycles$window_mature <- cycles$window_end <= as_of
cycles$on_time <- (
  !is.na(cycles$confirmation_date) &
    cycles$confirmation_date <= cycles$due_date
)
cycles$in_grace <- (
  !is.na(cycles$confirmation_date) &
    cycles$confirmation_date > cycles$due_date &
    cycles$confirmation_date <= cycles$window_end
)
cycles$renewed_30d_seen <- cycles$on_time | cycles$in_grace
cycles$renewed_base_arr_vnd <- ifelse(
  cycles$renewed_30d_seen, cycles$due_arr_vnd, 0
)

stopifnot(
  sum(cycles$window_mature) == 300L,
  sum(cycles$on_time) == 261L,
  sum(cycles$in_grace) == 32L,
  sum(cycles$renewed_30d_seen) == 293L
)
print(head(cycles, 12))
~~~

### 30.1. R lưu thời gian khác Python thế nào?

Ví dụ R dùng `Date` và cộng **30 ngày lịch**; Python dùng `Timestamp UTC` và `Timedelta(days=30)`. Ở các ngày mẫu không vướng timezone/daylight saving nên kết quả tương ứng. Nếu hợp đồng đến hạn lúc 23:59 giờ địa phương, việc đổi sang UTC và quy tắc “đến cuối ngày” có thể làm thay đổi boundary; nên dùng một **metric time policy** chung, không sao chép ví dụ lịch đơn giản vào production.

## 31. Base R: tính rate theo cohort đã trưởng thành và ARR retention

~~~r
by_cohort <- do.call(rbind, lapply(
  split(cycles, cycles$due_month),
  function(g) {
    full_final <- all(g$window_mature)
    eligible_n <- nrow(g)
    renewed_n <- sum(g$renewed_30d_seen)
    due_arr <- sum(g$due_arr_vnd)
    renewed_base <- sum(g$renewed_base_arr_vnd)
    contraction <- sum(g$contraction_arr_vnd)
    expansion <- sum(g$expansion_arr_vnd)
    data.frame(
      due_month = g$due_month[1],
      eligible_n = eligible_n,
      renewed_seen = renewed_n,
      on_time_seen = sum(g$on_time),
      grace_seen = sum(g$in_grace),
      full_final = full_final,
      renewal_rate_30d = if (full_final) {
        renewed_n/eligible_n
      } else NA_real_,
      due_arr_vnd = due_arr,
      renewed_base_arr_vnd = if (full_final) {
        renewed_base
      } else NA_real_,
      contraction_arr_vnd = if (full_final) {
        contraction
      } else NA_real_,
      expansion_arr_vnd = if (full_final) {
        expansion
      } else NA_real_,
      stringsAsFactors = FALSE
    )
  }
))
rownames(by_cohort) <- NULL
by_cohort <- by_cohort[order(by_cohort$due_month), ]
by_cohort$gross_arr_retention <- with(
  by_cohort,
  (renewed_base_arr_vnd-contraction_arr_vnd)/due_arr_vnd
)
by_cohort$net_arr_retention <- with(
  by_cohort,
  (renewed_base_arr_vnd-contraction_arr_vnd+
   expansion_arr_vnd)/due_arr_vnd
)

stopifnot(
  isTRUE(all.equal(
    by_cohort$renewal_rate_30d[1:3],
    c(0.82,0.75,0.85)
  )),
  is.na(by_cohort$renewal_rate_30d[4]),
  all(by_cohort$renewed_seen == c(82,90,68,53)),
  all(by_cohort$eligible_n == c(100,120,80,110)),
  all(by_cohort$due_arr_vnd ==
      c(1200000000,1200000000,960000000,880000000)),
  isTRUE(all.equal(
    by_cohort$gross_arr_retention[1:3],
    c(0.79,0.70,0.825)
  )),
  isTRUE(all.equal(
    by_cohort$net_arr_retention[1:3],
    c(0.86,0.775,0.875)
  ))
)

mature <- subset(by_cohort, full_final)
pooled_count <- (
  sum(mature$renewed_seen) / sum(mature$eligible_n)
)
pooled_gross <- (
  sum(mature$renewed_base_arr_vnd-
      mature$contraction_arr_vnd) /
  sum(mature$due_arr_vnd)
)
pooled_net <- (
  sum(mature$renewed_base_arr_vnd-
      mature$contraction_arr_vnd+
      mature$expansion_arr_vnd) /
  sum(mature$due_arr_vnd)
)
stopifnot(
  isTRUE(all.equal(pooled_count, 240/300)),
  isTRUE(all.equal(pooled_gross, 2580/3360)),
  isTRUE(all.equal(pooled_net, 2802/3360))
)
print(by_cohort)
cat("Pooled 30d count renewal rate:", pooled_count, "\n")
cat("Pooled due-cohort gross ARR retention:", pooled_gross, "\n")
cat("Pooled due-cohort net ARR retention:", pooled_net, "\n")
~~~

### 31.1. Kiểm định Sep–Oct bằng base R

`prop.test` thuộc gói `stats` đi kèm R. Để tái tạo xấp xỉ pooled z-test không hiệu chỉnh liên tục:

~~~r
test <- stats::prop.test(
  x = c(90,68),
  n = c(120,80),
  correct = FALSE
)
stopifnot(
  test$p.value > 0.08,
  test$p.value < 0.10
)
print(test)

# Khoảng Wald xấp xỉ cho Oct - Sep,
# không nhầm với khoảng mặc định prop.test.
p_sep <- 90/120
p_oct <- 68/80
se_diff <- sqrt(
  p_oct*(1-p_oct)/80 + p_sep*(1-p_sep)/120
)
ci_oct_minus_sep <- (
  (p_oct-p_sep) + c(-1,1)*1.96*se_diff
)
stopifnot(
  ci_oct_minus_sep[1] < 0,
  ci_oct_minus_sep[2] > 0
)
print(ci_oct_minus_sep)
~~~

**Lưu ý:** kết quả kiểm định không điều chỉnh composition, seasonality hoặc account clustering. R `prop.test` cũng có khoảng tin cậy theo phương pháp riêng, **không nhất thiết bằng** Wald interval được tính minh họa ở dưới; không coi sai khác là lỗi công thức khi phương pháp khác.

## 32. PostgreSQL: lấy denominator từ renewal obligations

Các bảng PostgreSQL sau là **schema giả định**, không mặc định chúng tồn tại ở workspace:

- `renewal_obligations(renewal_cycle_id, customer_id, source_contract_id, original_due_at, due_arr_vnd, eligible_flag)`: **một dòng/cycle**, đã chốt original due date và ARR theo policy.
- `renewal_confirmations(confirmation_id, source_cycle_id, confirmed_at, recorded_at, valid_as_of_snapshot)`: **nhiều dòng/cycle**, sau khi giải quyết reversal/lineage.
- `renewal_event_coverage(renewal_cycle_id, covered_through_at, is_complete)`: **một dòng/cycle**, cờ nguồn renewal đã xử lý đầy đủ đến watermark.

Truy vấn **tự chứa** này cho ra final renewal count rate 30d theo due-month, giữ `NULL` cho cohort chưa fully mature:

~~~sql
-- PostgreSQL. Giả định due-at/event-at là timestamp UTC.
-- "valid_as_of_snapshot" là trạng thái đã giải quyết reversal
-- và lineage tính tới cùng snapshot 2026-12-15.
WITH params AS (
  SELECT
    TIMESTAMPTZ '2026-12-15 23:59:59+00' AS data_as_of,
    INTERVAL '30 days' AS grace_period
),
eligible_cycles AS (
  SELECT
    o.renewal_cycle_id,
    o.customer_id,
    o.original_due_at,
    DATE_TRUNC(
      'month', o.original_due_at AT TIME ZONE 'UTC'
    )::date AS due_month,
    o.due_arr_vnd::numeric AS due_arr_vnd
  FROM renewal_obligations AS o
  CROSS JOIN params AS p
  WHERE o.eligible_flag = TRUE
    AND o.original_due_at >= TIMESTAMPTZ
        '2026-08-01 00:00:00+00'
    AND o.original_due_at < TIMESTAMPTZ
        '2026-12-01 00:00:00+00'
    AND o.original_due_at <= p.data_as_of
),
confirmed_by_cycle AS (
  SELECT
    r.source_cycle_id AS renewal_cycle_id,
    MIN(r.confirmed_at) AS first_confirmed_at
  FROM renewal_confirmations AS r
  JOIN eligible_cycles AS c
    ON c.renewal_cycle_id = r.source_cycle_id
  CROSS JOIN params AS p
  WHERE r.valid_as_of_snapshot = TRUE
    AND r.confirmed_at <= p.data_as_of
    AND r.recorded_at <= p.data_as_of
  GROUP BY r.source_cycle_id
),
cycle_status AS (
  SELECT
    c.renewal_cycle_id,
    c.due_month,
    c.due_arr_vnd,
    x.first_confirmed_at,
    CASE
      WHEN p.data_as_of >=
          c.original_due_at + p.grace_period
       AND cov.is_complete = TRUE
       AND cov.covered_through_at >=
          c.original_due_at + p.grace_period
      THEN TRUE ELSE FALSE
    END AS outcome_final,
    CASE
      WHEN x.first_confirmed_at <= c.original_due_at
      THEN 1 ELSE 0
    END AS on_time_seen,
    CASE
      WHEN x.first_confirmed_at > c.original_due_at
       AND x.first_confirmed_at <=
           c.original_due_at + p.grace_period
      THEN 1 ELSE 0
    END AS in_grace_seen
  FROM eligible_cycles AS c
  CROSS JOIN params AS p
  LEFT JOIN confirmed_by_cycle AS x
    ON x.renewal_cycle_id = c.renewal_cycle_id
  LEFT JOIN renewal_event_coverage AS cov
    ON cov.renewal_cycle_id = c.renewal_cycle_id
),
cohort_counts AS (
  SELECT
    due_month,
    COUNT(*) AS eligible_n,
    COUNT(*) FILTER (WHERE outcome_final = FALSE)
      AS cycles_not_final,
    SUM(on_time_seen) AS on_time_seen,
    SUM(in_grace_seen) AS in_grace_seen,
    SUM(on_time_seen + in_grace_seen) AS renewed_seen
  FROM cycle_status
  GROUP BY due_month
)
SELECT
  due_month,
  eligible_n,
  cycles_not_final,
  on_time_seen,
  in_grace_seen,
  renewed_seen,
  CASE
    WHEN cycles_not_final = 0
    THEN renewed_seen::numeric / NULLIF(eligible_n, 0)
    ELSE NULL
  END AS renewal_rate_30d,
  CASE
    WHEN cycles_not_final = 0 THEN 'FINAL'
    ELSE 'PENDING_OR_UNKNOWN'
  END AS cohort_status
FROM cohort_counts
ORDER BY due_month;
~~~

### 32.1. Tại sao `MIN(confirmed_at)` ở mức cycle?

Nếu có ba confirmation revisions cho cùng `renewal_cycle_id`, lấy một sự kiện **hợp lệ sớm nhất** sau khi loại reversal/invalid event giúp một cycle chỉ có **một** outcome. Nhưng việc dùng `valid_as_of_snapshot` đòi nguồn đã tính đúng hiệu lực tại snapshot. Nếu mỗi attempt có nhiều versions và chỉ biết `valid_now`, query phải dựng lại **version hợp lệ tới as-of**, không lấy trạng thái hôm nay để giả làm báo cáo quá khứ.

### 32.2. Sai khi xác nhận trễ làm thay đổi denominator

`eligible_cycles` được chọn bằng **original due month**, không dựa vào có hay không có renewal confirmation. Vì thế các chu kỳ **không renewed** vẫn thuộc denominator. Nếu dùng `INNER JOIN renewal_confirmations`, nhóm không gia hạn sẽ **biến mất**, khiến báo cáo renewal rate gần 100% giả.

### 32.3. Ràng buộc unique/coverage bắt buộc

`renewal_obligations.renewal_cycle_id` phải unique và `renewal_event_coverage.renewal_cycle_id` cũng phải unique theo snapshot. Một bảng coverage có hai dòng/cycle sau JOIN có thể nhân denominator. Nếu coverage được lưu theo các ngày liên tục, trước hết chọn **một coverage record có hiệu lực as-of** cho cycle rồi mới JOIN.

### 32.4. Quan hệ due-date và đầu tháng

Query nhóm bằng `DATE_TRUNC('month', original_due_at AT TIME ZONE 'UTC')` vì bài quy ước UTC. Nếu doanh nghiệp công bố theo múi giờ hợp đồng Việt Nam, phải convert sang zone đó **trước khi bucket tháng**, nhất là hợp đồng hết hạn gần 00:00 đầu tháng; không dùng UTC một cách vô thức.

## 33. PostgreSQL: gross/net due-cohort ARR retention không nhân dòng

Giả sử ngoài ba bảng ở mục 32 còn có:

- `renewal_arr_adjustments(adjustment_id, source_cycle_id, change_type, amount_vnd, valid_as_of_snapshot, recorded_at)`: nhiều adjustment/cycle, `change_type` là `CONTRACTION` hoặc `EXPANSION`, amount **không âm**.
- `renewal_finance_coverage(renewal_cycle_id, is_complete, covered_through_at)`: một row/cycle tại cùng snapshot, xác nhận đủ due ARR và adjustments.

Để không JOIN raw confirmation rows với raw adjustments rows (tạo tích N×M), trước hết **aggregate mỗi nhánh về một cycle**:

~~~sql
-- PostgreSQL: mẫu hướng dẫn, dùng tables/schema giả định.
WITH params AS (
  SELECT
    TIMESTAMPTZ '2026-12-15 23:59:59+00' AS data_as_of,
    INTERVAL '30 days' AS grace_period
),
eligible AS (
  SELECT
    o.renewal_cycle_id,
    DATE_TRUNC(
      'month', o.original_due_at AT TIME ZONE 'UTC'
    )::date AS due_month,
    o.original_due_at,
    o.due_arr_vnd::numeric AS due_arr_vnd
  FROM renewal_obligations AS o
  CROSS JOIN params AS p
  WHERE o.eligible_flag = TRUE
    AND o.original_due_at >= TIMESTAMPTZ
        '2026-08-01 00:00:00+00'
    AND o.original_due_at < TIMESTAMPTZ
        '2026-12-01 00:00:00+00'
    AND o.original_due_at <= p.data_as_of
),
confirmed AS (
  SELECT
    r.source_cycle_id AS renewal_cycle_id,
    MIN(r.confirmed_at) AS first_confirmed_at
  FROM renewal_confirmations AS r
  JOIN eligible AS e ON e.renewal_cycle_id = r.source_cycle_id
  CROSS JOIN params AS p
  WHERE r.valid_as_of_snapshot = TRUE
    AND r.confirmed_at <= p.data_as_of
    AND r.recorded_at <= p.data_as_of
  GROUP BY r.source_cycle_id
),
arr_changes AS (
  SELECT
    a.source_cycle_id AS renewal_cycle_id,
    SUM(
      CASE WHEN a.change_type = 'CONTRACTION'
           THEN a.amount_vnd ELSE 0 END
    )::numeric AS contraction_arr_vnd,
    SUM(
      CASE WHEN a.change_type = 'EXPANSION'
           THEN a.amount_vnd ELSE 0 END
    )::numeric AS expansion_arr_vnd
  FROM renewal_arr_adjustments AS a
  JOIN eligible AS e ON e.renewal_cycle_id = a.source_cycle_id
  CROSS JOIN params AS p
  WHERE a.valid_as_of_snapshot = TRUE
    AND a.recorded_at <= p.data_as_of
  GROUP BY a.source_cycle_id
),
cycle_scored AS (
  SELECT
    e.renewal_cycle_id,
    e.due_month,
    e.due_arr_vnd,
    CASE
      WHEN c.first_confirmed_at IS NOT NULL
       AND c.first_confirmed_at <=
           e.original_due_at + p.grace_period
      THEN TRUE ELSE FALSE
    END AS renewed_30d_seen,
    COALESCE(a.contraction_arr_vnd, 0::numeric)
      AS contraction_arr_vnd,
    COALESCE(a.expansion_arr_vnd, 0::numeric)
      AS expansion_arr_vnd,
    CASE
      WHEN p.data_as_of >=
           e.original_due_at + p.grace_period
       AND ev.is_complete = TRUE
       AND ev.covered_through_at >=
           e.original_due_at + p.grace_period
       AND fin.is_complete = TRUE
       AND fin.covered_through_at >=
           e.original_due_at + p.grace_period
       AND e.due_arr_vnd > 0
      THEN TRUE ELSE FALSE
    END AS final_with_finance
  FROM eligible AS e
  CROSS JOIN params AS p
  LEFT JOIN confirmed AS c
    ON c.renewal_cycle_id = e.renewal_cycle_id
  LEFT JOIN arr_changes AS a
    ON a.renewal_cycle_id = e.renewal_cycle_id
  LEFT JOIN renewal_event_coverage AS ev
    ON ev.renewal_cycle_id = e.renewal_cycle_id
  LEFT JOIN renewal_finance_coverage AS fin
    ON fin.renewal_cycle_id = e.renewal_cycle_id
),
cohort_arr AS (
  SELECT
    due_month,
    COUNT(*) AS eligible_n,
    COUNT(*) FILTER (
      WHERE final_with_finance = FALSE
    ) AS unresolved_n,
    SUM(due_arr_vnd) AS due_arr_vnd,
    SUM(
      CASE WHEN renewed_30d_seen THEN due_arr_vnd ELSE 0 END
    ) AS renewed_base_arr_vnd,
    SUM(
      CASE WHEN renewed_30d_seen
           THEN contraction_arr_vnd ELSE 0 END
    ) AS contraction_arr_vnd,
    SUM(
      CASE WHEN renewed_30d_seen
           THEN expansion_arr_vnd ELSE 0 END
    ) AS expansion_arr_vnd
  FROM cycle_scored
  GROUP BY due_month
)
SELECT
  due_month,
  eligible_n,
  unresolved_n,
  CASE WHEN unresolved_n = 0 THEN due_arr_vnd
       ELSE NULL END AS due_arr_final_vnd,
  CASE
    WHEN unresolved_n = 0
    THEN (renewed_base_arr_vnd - contraction_arr_vnd)
        / NULLIF(due_arr_vnd, 0)
    ELSE NULL
  END AS gross_due_cohort_arr_retention,
  CASE
    WHEN unresolved_n = 0
    THEN (
      renewed_base_arr_vnd - contraction_arr_vnd
      + expansion_arr_vnd
    ) / NULLIF(due_arr_vnd, 0)
    ELSE NULL
  END AS net_due_cohort_arr_retention
FROM cohort_arr
ORDER BY due_month;
~~~

### 33.1. Những ràng buộc không thể bỏ qua

- `is_complete`/`covered_through_at` của nguồn Finance phải phản ánh đầy đủ **điều chỉnh đến hạn** theo policy, không chỉ vì bảng có một record.
- `valid_as_of_snapshot` phải xử lý reversal và duplicate adjustment idempotently, không chỉ lấy latest load.
- `contraction_arr_vnd` và `expansion_arr_vnd` là **các phần không âm trên renewed scope**, không phải mọi upsell/downsell của customer ở doanh nghiệp.
- Nếu `source_cycle_id` thiếu trong lineage, không được ép mapping theo email rồi coi chắc chắn.
- `due_arr_vnd` phải thuộc **currency/plan-term chuẩn hóa**, không thể SUM USD + VND trực tiếp.
- `renewal_event_coverage` và `renewal_finance_coverage` phải **unique một row/cycle tại snapshot**, nếu không JOIN vẫn có thể fanout.
- Không gán `0` cho cycle Finance thiếu coverage; cohort chứa cycle không đủ phải **UNKNOWN** hoặc xử lý theo chính sách missingness công bố.

### 33.2. Kiểm toán gross và net qua source ARR

Sau khi tổng hợp, đối soát mỗi cohort:

\[
\mathrm{DueARR}=
\mathrm{LostARR}+
\mathrm{RenewedBaseARR},
\]

\[
\mathrm{NetRetainedARR}=
\mathrm{RenewedBaseARR}
-\mathrm{ContractionARR}
+\mathrm{ExpansionARR}.
\]

Một cohort có gross > net trong dữ liệu đã chuẩn hóa có thể là **sai dấu/nhầm scope**. Một cohort có due ARR thấp bất thường có thể do **đổi currency, thiếu renewals do contract lineage, gói miễn phí** hoặc mất hợp đồng khỏi denominator.

## 34. Python: trực quan hóa tỷ lệ 30d và mẫu số

Biểu đồ cột chỉ hiển thị **Aug–Oct mature**. November được ghi **PENDING** riêng, không vẽ cột final 48,18% để tránh đánh lừa người xem.

~~~python
import matplotlib.pyplot as plt

final_cohorts = cohort_status.loc[
    cohort_status["full_cohort_final"]
].copy()
assert final_cohorts["due_month"].tolist() == [
    "2026-08", "2026-09", "2026-10"
]

fig, ax = plt.subplots(figsize=(9, 5))
bars = ax.bar(
    final_cohorts["due_month"],
    final_cohorts["renewal_rate_30d"] * 100,
)
for bar, (_, row) in zip(
    bars, final_cohorts.iterrows()
):
    ax.annotate(
        f"{int(row['renewed_seen'])}/{int(row['eligible_n'])}",
        xy=(bar.get_x()+bar.get_width()/2, bar.get_height()),
        xytext=(0, 4),
        textcoords="offset points",
        ha="center",
    )
ax.set_ylim(0, 105)
ax.set_ylabel("Renewal rate trong 30 ngày (%)")
ax.set_xlabel("Tháng đến hạn gốc")
ax.set_title(
    "Chỉ cohort đã trưởng thành tại 2026-12-15 UTC"
)
ax.text(
    0.01, 0.01,
    "Nov 2026: PENDING, 53/110 đã xác nhận nhưng chưa hết window",
    transform=ax.transAxes, fontsize=9, va="bottom"
)
fig.tight_layout()
plt.show()
~~~

### 34.1. Biểu đồ nên có thông tin tối thiểu nào?

1. Nhãn **cửa sổ 30d** và snapshot.
2. **Tử số/mẫu số** trên mỗi cột; không chỉ số %.
3. Cohort **PENDING/UNKNOWN** được đánh dấu, không vẽ như tỷ lệ final.
4. Tách **count renewal rate** khỏi **gross/net ARR retention**; hai đồ thị khác tên.
5. Nếu có CI, chú thích giả định độc lập/clustering, không gọi biến động quan sát là tác động của một chính sách.

### 34.2. Khi chart dùng ARR retention

Nếu biểu đồ cột gross/net ARR, trục Y có thể lớn hơn 100% ở **net retention** nếu expansion lớn. Không cắt net values trên 100% hoặc dán nhãn “% hợp đồng gia hạn”. Giữ cùng currency và due ARR denominator qua các cohort, đồng thời hiển thị n hợp đồng và due ARR để đánh giá quy mô.

## 35. Bảng điều hành mẫu: vừa rate vừa data maturity

| Cohort | Eligible | Final-window outcome? | Renewed/eligible | Renewal 30d | Due ARR | Gross due-cohort ARR | Net due-cohort ARR |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| **Aug 2026** | **100** | **FINAL** | 82/100 | **82%** | 1.200m | **79%** | **86%** |
| **Sep 2026** | **120** | **FINAL** | 90/120 | **75%** | 1.200m | **70%** | **77,5%** |
| **Oct 2026** | **80** | **FINAL** | 68/80 | **85%** | 960m | **82,5%** | **87,5%** |
| **Nov 2026** | **110** | **PENDING** | 53/110 as-of | **NA** | 880m | **NA** | **NA** |
| **Gộp Aug–Oct** | **300** | **FINAL** | 240/300 | **80%** | 3.360m | **76,79%** | **83,39%** |

**Không thêm November vào dòng gộp final.** Trong dashboard thực, cột “due ARR” của cohort pending có thể hiển thị như **known pipeline at risk** nhưng không phải gross/net retention final. Các cột NA phải có mô tả **PENDING/UNKNOWN**, không đơn giản dùng 0.

### 35.1. Một đoạn báo cáo quản lý đúng phạm vi

> “Theo các hợp đồng trả phí đến hạn gốc trong tháng và cửa sổ gia hạn 30 ngày, tỷ lệ cuối kỳ của ba cohort đã đủ trưởng thành là **82% (82/100) tháng 8**, **75% (90/120) tháng 9** và **85% (68/80) tháng 10**. Tỷ lệ gộp là **80% trên 300 chu kỳ hợp đồng**, không gồm tháng 11 vì cửa sổ của 110 hợp đồng tháng đó chưa kết thúc tại snapshot 15/12. Mức giữ ARR gộp của ba cohort là **76,79% gross** và **83,39% net**; hai tỷ lệ thấp/khác count rate vì có contraction và expansion khi khách gia hạn. October cao hơn September **10 điểm phần trăm**, nhưng khoảng 95% xấp xỉ của hiệu chứa 0 và hai cohort lịch sử chưa được chuẩn hóa theo plan/auto-renew/tenure, nên đây là **mô tả**, không phải chứng cứ một can thiệp giúp tăng gia hạn. Bước tiếp theo là kiểm tra completeness, phân tầng cơ cấu hợp đồng và nghiên cứu những yếu tố đã có trước ngày đến hạn.”

### 35.2. Đừng nhầm giảm churn count với tăng ARR

Chính sách ưu đãi có thể giúp nhiều khách tiếp tục nhưng **giảm giá sâu** khiến gross ARR retention chưa chắc tăng. Ngược lại vài khách nâng hạng giá trị lớn có thể kéo net ARR retention lên trong khi số hợp đồng không renewed vẫn cao. Một báo cáo tốt hiển thị **count renewal + gross retained ARR + net retained ARR** thay vì một con số “retention”.

## 36. Bài toán doanh thu thuê bao còn có yếu tố chuẩn hóa điều khoản

Hai hợp đồng có ARR **12 triệu VND/năm** nhưng thời hạn gia hạn:

- Hợp đồng A gia hạn 12 tháng với phí 12 triệu.
- Hợp đồng B gia hạn 24 tháng với tổng giá trị 24 triệu.

Nếu giá trị định kỳ giữ nguyên, **ARR của cả hai đều là 12 triệu/năm**, còn **TCV** (total contract value) của B là 24 triệu trong 24 tháng. Không cộng 24 triệu TCV của B như 24 triệu ARR; làm vậy khiến cohort có hợp đồng dài hạn trông “giữ doanh thu” tốt giả.

### 36.1. MRR, ARR, TCV, invoice và cash

| Metric | Đơn vị | Ví dụ cho giá 1 triệu/tháng | Không nhầm |
| --- | --- | --- | --- |
| **MRR** | Triệu VND/tháng | 1m | Tiền đã thu trong tháng |
| **ARR** | Triệu VND/năm quy đổi | 12m | Tổng tiền của hợp đồng nhiều năm |
| **TCV** | Triệu VND trên thời hạn hợp đồng | 24m cho 24 tháng | Revenue recognized của một năm |
| **Invoiced amount** | Theo chứng từ cụ thể | Có thể 1m/tháng hoặc 12m/năm | ARR nếu billing upfront |
| **Recognized revenue** | Theo kỳ hạch toán | Theo điều kiện thực hiện dịch vụ | Cash settlement |
| **Cash collected** | Theo thời điểm tiền thực về | Có thể một lần/trả góp | Gia hạn hợp đồng hợp lệ |

Nếu mở rộng phân tích sang hợp đồng trả theo usage, installment hoặc credit note, không thể lấy `invoice_total/duration` mà không kiểm tra **dịch vụ recurring**, hoàn tiền, tax và revenue recognition policy.

## 37. Các lỗi thường gặp khi so tỷ lệ gia hạn theo nhóm đến hạn

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đếm renewal events theo **renewal month** | Tử số khác due cohort | Nối renewal về `original_due_date` của cycle |
| Denominator là mọi subscription đang active | Hợp đồng chưa đến hạn làm rate sai | Chỉ `eligible due cycles` cùng tháng |
| Denominator chỉ là hợp đồng có renewal event | Hợp đồng không gia hạn biến mất | Dựng mẫu số từ obligations trước |
| Đếm thanh toán retries thành ba renewal | Numerator phình vì attempts | Chỉ một qualified confirmation/cycle |
| Lấy invoice issued làm chứng cứ gia hạn | Hóa đơn có thể draft/void/trễ | Chốt authoritative renewal event |
| Mỗi renewal tạo contract ID mới, không nối lineage | Renewal bị coi acquisition mới | Source-cycle lineage/approved bridge |
| Hai hợp đồng mới từ một cycle bị tính hai | Count rate vượt 100% | Một outcome/cycle, allocation ARR riêng |
| Cohort theo `next_due_date` hiện tại | Gia hạn đẩy due date sang năm sau | Lưu `original_due_date` bất biến tại anchor |
| Chỉ tính người còn active ở snapshot | Survivorship bias | Giữ cả eligible cycles đã lapsed |
| Loại người “đã báo hủy” khỏi mẫu số | Rate cao giả | Eligibility được chốt pre-outcome |
| November chưa đủ 30d bị gán 0 | Cohort trẻ nhìn kém giả | PENDING/maturity gate |
| November 53/110 được gọi final 30d | Trộn maturity khác nhau | Ghi observed-to-date; không xếp hạng final |
| Gia hạn sớm đưa vào cohort tháng ký | Tháng khác bị đội numerator | Neo original due month |
| Gia hạn +40d đưa vào window +30d | Metric âm thầm thay nghĩa | Báo late recovery/60d riêng |
| `COALESCE(NULL,0)` cho missing events | Unknown bị gọi nonrenewal | Coverage flag và watermark |
| Kết hợp khách trả phí và free tier | Count/ARR scope không rõ | Paid eligibility policy |
| Đếm nhiều contract của một khách là nhiều logo | Customer retention sai | Contract vs customer metrics riêng |
| So renewal count = ARR retention | Hợp đồng lớn/nhỏ bị đánh đồng | Due ARR denominator và adjustments |
| Cộng expansion vào gross retained ARR | Gross retention tăng giả | Gross loại expansion; net giữ expansion |
| Tính new-logo ARR là expansion của due cohort | Net retention phồng | Chỉ retained scope của eligible cycles |
| Cộng ARR và TCV trong cùng tổng | Trộn đơn vị thời hạn | Normalize recurring ARR |
| Cộng VND + USD không đổi tiền | Total ARR vô nghĩa | Same currency/FX date policy |
| Cộng toàn bộ new contract ARR của khách | Upsell khác scope được nhận nhầm | Source-cycle allocation/lineage |
| JOIN raw confirmations + raw invoices | Fanout m×n | Aggregate mỗi nhánh về cycle |
| Lấy snapshot current state để dựng quá khứ | Look-ahead/restatement không minh bạch | Bitemporal/as-of records |
| So tháng khác seasonality/auto-renew mix | Có thể là confounding/composition | Phân tầng, standardized mix, robust study |
| Trung bình ba tỷ lệ không theo n | Pooled rate sai | Tổng numerator/tổng denominator |
| Trung bình gross/net retention không theo due ARR | Pooled ARR retention sai | Tổng retained ARR/tổng due ARR |
| Gọi +10pp là +10% tương đối | Sai ngôn ngữ và ý nghĩa | Phân biệt pp và % thay đổi tương đối |
| Coi CI không chứa 0 là bằng chứng causal | Giả định khác biệt cohort không random | Thiết kế nhân quả riêng |
| Coi p-value lớn chứng minh tỷ lệ bằng nhau | Không đủ bằng chứng không phải tương đương | Equivalence design/CI theo margin có nghĩa |
| Không tính customer clustering | Sai số chuẩn có thể thấp giả | Cluster SE/bootstrap/mô hình phân cấp |
| Thay đổi grace window mà không version metric | Chuỗi thời gian không so được | `metric_policy_version` và restatement |
| Sử dụng dữ liệu đăng ký mới thiếu từ nguồn cũ | Hợp đồng cũ bị mất | Reconcile eligibility/số due với Finance |
| Ghi paid renewal khi tiền chưa thu trong metric cash | Collected rate cao giả | Contract renewal vs cash collection riêng |
| Chỉ đưa một % không có tử số/mẫu số | Không biết quy mô và uncertainty | Hiển thị n/N, as-of, maturity |

## 38. Kiểm toán toàn bộ bộ số liệu học tập

Bảng QA tối thiểu có thể dùng khi dạy hoặc đối soát kết quả Python/R/SQL:

| Kiểm tra | Kết quả kỳ vọng | Nếu không khớp, điều tra |
| --- | --- | --- |
| **Số cohort** | Aug, Sep, Oct, Nov 2026 | Due date/timezone/cycle missing |
| **Tổng eligible cycles** | **410** | Mất chu kỳ, duplicate ID |
| **Số cycles mature 30d** | **300** | As-of/grace/window boundary |
| **Số cycles Nov chưa mature** | **110** | Nhầm Nov25+30 với Dec15 |
| **Aug** | **100 = 75+7+18** | On-time/grace/not-renew statuses |
| **Sep** | **120 = 80+10+30** | Grace window/duplicate |
| **Oct** | **80 = 60+8+12** | Missing confirmations |
| **Nov** | **110 = 46+7+57 pending** | Outcome chưa final |
| **Mature renewed** | **82+90+68=240** | Đếm attempts/invoices |
| **Mature on-time** | **215** | Signed/confirmed due boundary |
| **Mature grace** | **25** | Dùng due+30 đúng |
| **Mature nonrenewal** | **60** | Chỉ chốt khi coverage đầy đủ |
| **Mature count renewal rate** | **240/300 = 80%** | Không thêm Nov |
| **Aug/Sep/Oct 30d rate** | **82%/75%/85%** | Denominator sai |
| **Nov observed-to-date** | **53/110 ≈48,18%**, final **NA** | Censoring bị thành 0 |
| **Due ARR Aug/Sep/Oct** | **1.200m/1.200m/960m** | MRR/ARR, units/currency |
| **Renewed base ARR** | **984m/900m/816m** | Nối source contracts sai |
| **ARR contraction** | **36m/60m/24m** | Dấu âm/đếm trùng |
| **ARR expansion** | **84m/90m/48m** | Trộn new-logo |
| **Gross retained ARR** | **948m/840m/792m** | Không loại expansion |
| **Net retained ARR** | **1.032m/930m/840m** | Không tính expansion/đếm trùng |
| **Pooled due ARR** | **3.360m** | Không cộng pending Nov |
| **Pooled renewed base ARR** | **2.700m** | Lost count/ARR mapping |
| **Pooled contraction/expansion** | **120m/222m** | Cost/sales mix events |
| **Pooled gross/net ARR** | **2.580m/2.802m** | Nhầm metric gross/net |
| **Pooled gross/net retention** | **76,79%/83,39%** | Weighted denominator |
| **Sep→Oct difference** | **+10 pp**, two-sided z p≈0,089 | Sampling assumptions/rounding |
| **Day-0 Aug/Sep/Oct** | **75%/66,67%/75%** | Renewal timing |
| **Day-15 Nov** | **53/110** | Cùng tuổi, event coverage |
| **Day-30 Nov** | **NA** | Đừng điền 0 hoặc 48,18% |

### 38.1. Những loại QA phải được thử trên dữ liệu thật

**Duy nhất/lineage:** `COUNT(*)=COUNT(DISTINCT renewal_cycle_id)` sau dựng cycle fact; mọi confirmation qualified trỏ tới một cycle hoặc được phân bổ có audit trail; mã hợp đồng mới/gộp/tách không làm mất source.

**Eligibility:** kiểm tra hợp đồng lapsed có vẫn trong due cohort, paid/free scope, notice of cancel không loại sai denominator; cycle kỳ trước không bị đếm lại như một cohort khác khi không có renewal obligation mới.

**Temporal QA:** cùng timezone, due date gốc, event occurrence vs ingestion, grace inclusive/exclusive, as-of theo lịch sử, late events. Không sử dụng confirmation phát sinh **sau snapshot** chỉ vì hệ thống hiện tại nhìn thấy nó.

**Finance QA:** số due ARR khớp source contracts có hiệu lực ngay trước hạn; renewed ARR không trộn phí một lần, VAT, cash collection, TCV; contraction/expansion và lost ARR reconcile theo từng source cycle.

**Data completeness:** nguồn renewal events và finance coverage tới tối thiểu due+30d; missing coverage thành UNKNOWN, không thành NOT_RENEWED.

**Subgroup stability:** auto/manual, ARR bands, vùng, plan và tenure cần có đủ n và không thay metric definition giữa các tháng.

### 38.2. Thử một phản ví dụ để xem truy vấn có “lách” được không

Tạo một cycle **đến hạn tháng October, gia hạn 05/September**, nhưng event nhập kho trong November. Nếu query vẫn:

- Đếm **một** eligible October cycle.
- Đếm **một** renewal early của October chỉ khi event đã được ingest trong as-of cần báo.
- **Không** tăng numerator September vì confirmed_at thuộc tháng September.
- Reconcile đúng ARR cũ và mới qua source cycle.

thì logic đã vượt qua một bài test quan trọng về **không đổi cohort theo thời điểm event**. Nếu query phụ thuộc vào current due date đã nhảy tới năm sau, bài test sẽ phát hiện sai lệch.

## 39. Bài tập thực hành

Các bài tập dùng bộ **bốn cohort Aug–Nov/2026**, grace **30 ngày**, snapshot **15/12/2026 UTC** và quy ước trong mục 2–12, trừ khi ghi rõ là **tình huống độc lập**. Không cộng dữ liệu các tình huống độc lập vào bảng chính. Tính và diễn giải trước khi mở đáp án.

### Bài 1 — Định nghĩa grain

Một khách có hai hợp đồng trả phí, mỗi hợp đồng đến hạn một tháng khác nhau. Trong bài, có bao nhiêu **renewal cycles**? Nếu muốn đo **customer retention**, cần thêm quyết định định nghĩa nào?

### Bài 2 — Denominator August

August có 100 hợp đồng eligible, 75 gia hạn trước/đúng hạn, 7 gia hạn trong grace và 18 không gia hạn. Viết công thức renewal rate 30d và tính kết quả.

### Bài 3 — On-time vs grace

Tính on-time rate, grace increment rate và final 30d renewal rate của September. Tại sao hai rate đầu **không** được tính trên mẫu số “những người chưa gia hạn đúng hạn” nếu mục tiêu là cộng thành final rate?

### Bài 4 — October renewal rate

October có 80 eligible, 60 on-time, 8 within grace. Tính count renewal rate 30d, on-time rate và số không gia hạn sau window đã mature.

### Bài 5 — Pooled rate

Tính pooled renewal rate của **ba cohort đã trưởng thành** từ `82/100`, `90/120` và `68/80`. Tại sao không lấy trung bình số học của 82%, 75%, 85%?

### Bài 6 — November chưa trưởng thành

Ngày due gốc của November là 25/11. Window 30d kết thúc ngày nào? Tại as-of 15/12, 53/110 đã confirmed có được báo **final renewal rate 30d** là 48,18% không? Vì sao?

### Bài 7 — Những gì có thể so ở day15

Trong dữ liệu synthetic, November có 46 on-time, 7 grace diễn ra ngày +10. Tính `R_{Nov}(0)` và `R_{Nov}(15)`. Nếu muốn so November với August, cần dùng `R_{Aug}(15)` hay `R_{Aug}(30)`?

### Bài 8 — Gia hạn sớm không chuyển cohort

Hợp đồng gốc đến hạn 15/10, xác nhận renewal 10/10, lập invoice 01/11, thu tiền 05/11. Cohort nào chứa renewal cycle? Nó là on-time hay in-grace?

### Bài 9 — Gia hạn trong grace nhưng tháng giao dịch khác

Hợp đồng đến hạn 15/09, xác nhận 05/10 (20 ngày sau due). Nó thuộc due cohort tháng nào? Khi đếm renewal events theo tháng giao dịch, event nằm tháng nào?

### Bài 10 — Gia hạn muộn +40 ngày

Một cycle khác đến hạn 15/09, gia hạn hợp lệ sau 40 ngày. Có tính là renewed trong **rate 30d** không? Có thể báo nó trong metric nào?

### Bài 11 — ARR-weighted renewal August

August có 100 hợp đồng, mỗi due ARR 12 triệu. Có 82 renewed. Tính tổng due ARR, renewed base ARR, ARR-weighted renewal rate. Vì sao nó bằng count rate trong bộ học tập?

### Bài 12 — Gross retained ARR August

August renewed base ARR 984 triệu, contraction 36 triệu, expansion 84 triệu, due ARR 1.200 triệu. Tính gross retained ARR và gross retention. Có được cộng expansion vào gross không?

### Bài 13 — Net retained ARR August

Tính net retained ARR và net retention August với số liệu bài 12. Chỉ rõ khoản lost ARR của 18 nonrenewals.

### Bài 14 — Sep ARR retention

September có due ARR 1.200 triệu, renewed base ARR 900 triệu, contraction 60 triệu và expansion 90 triệu. Tính gross/net retained ARR và hai retention rates.

### Bài 15 — Oct ARR retention

October có due ARR 960 triệu, renewed base ARR 816 triệu, contraction 24 triệu, expansion 48 triệu. Tính gross/net retained ARR và hai retention rates.

### Bài 16 — Gộp ARR đúng mẫu số

Tính pooled gross/net due-cohort ARR retention từ ba tháng mature. Giải thích vì sao không lấy trung bình đơn giản các percentages.

### Bài 17 — Count và ARR có thể lệch mạnh

**Tình huống độc lập:** cohort 10 hợp đồng, chín hợp đồng mỗi cái 1 triệu due ARR và một hợp đồng 91 triệu. Chỉ chín hợp đồng nhỏ gia hạn. Tính count renewal rate và ARR-weighted renewal rate.

### Bài 18 — Downgrade vẫn là renewal

Một hợp đồng ARR trước hạn 12 triệu được gia hạn đúng hạn với ARR mới 8 triệu. Nếu chính sách đếm mọi scope còn tiếp tục có ARR dương, contract count renewal là bao nhiêu? Contraction và gross ARR retained của hợp đồng này là bao nhiêu?

### Bài 19 — Upgrade không làm count rate vượt 100%

Một hợp đồng ARR 12 triệu gia hạn lên 18 triệu. Tính count renewal, expansion và net retention của riêng hợp đồng này; vì sao không gọi count renewal 150%?

### Bài 20 — Hai lần thử thanh toán thất bại

Một cycle đến hạn 15/10 có hai attempts thất bại ngày 15, 18/10 rồi xác nhận ngày 21/10. Đếm bao nhiêu renewal cycles, bao nhiêu **qualified renewals** và thuộc thời điểm gia hạn nào?

### Bài 21 — INNER JOIN numerator làm biến mất nonrenewals

Query `INNER JOIN renewal_obligations o JOIN renewal_confirmations r` chỉ giữ các cycle có event. Tại sao dùng bảng JOIN này làm denominator khiến rate cao giả? Cách sửa?

### Bài 22 — Phân biệt ARR và TCV

Một hợp đồng giá 1 triệu/tháng gia hạn 24 tháng. Tính MRR, ARR và TCV theo giả định không thay giá/chiết khấu. Có thể ghi toàn bộ 24 triệu vào recognized revenue tháng ký không?

### Bài 23 — Hiệu tuyệt đối và tương đối

Sep rate 75%, Oct rate 85%. Tính chênh lệch điểm phần trăm, tỷ lệ thay đổi tương đối và giải thích từ ngữ đúng khi báo.

### Bài 24 — Khoảng bất định

Với Sep 90/120 và Oct 68/80, tính sai số chuẩn Wald của hiệu tỷ lệ Oct−Sep và khoảng 95% xấp xỉ; vì sao CI chứa 0 không chứng minh hai cohort bằng nhau?

### Bài 25 — Cơ cấu auto/manual

**Tình huống độc lập:** Tháng A có 20 auto (18 renew) và 80 manual (48 renew); tháng B có 80 auto (72 renew) và 20 manual (12 renew). Tính rate tổng, rate theo loại và standardized rate với reference mix auto/manual=50/50.

### Bài 26 — Nguồn thiếu dữ liệu

Một cycle đến hạn September nhưng hệ thống nguồn renewal events chỉ ghi nhận đầy đủ đến ngày 25/09. Tại snapshot 15/12 vẫn không thấy confirmed. Có được gọi **NOT_RENEWED trong 30d** không? Phải kiểm tra gì?

### Bài 27 — Late-arriving và as-of

Một hợp đồng đến hạn 15/10, renewal được xác nhận 20/10 nhưng event chỉ **ingest 20/12**. Báo cáo as-of 15/12 có được dùng event này để tính numerator không? Nếu restate sau 20/12, cần ghi gì?

### Bài 28 — Nhiều contracts của cùng khách

Một doanh nghiệp có một customer sở hữu ba hợp đồng đến hạn trong cùng tháng; hai renew, một lapsed. Count contract renewal rate của riêng khách đó là bao nhiêu? Có thể gọi đây là customer renewal rate 66,67% không?

### Bài 29 — Quyết định cải thiện gia hạn

Lãnh đạo cho rằng October cao hơn September 10pp vì đội CS gửi email nhắc gia hạn tốt hơn. Nêu ít nhất **bốn yếu tố cần kiểm chứng** và một thiết kế để đánh giá causal effect của email nhắc gia hạn.

### Bài 30 — Viết báo cáo quản lý

Viết **5–8 câu** với định nghĩa due cohort và window, kết quả Aug/Sep/Oct, trạng thái November, count vs gross/net ARR retention, bất định Sep−Oct và bước phân tích tiếp theo.

## 40. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở đáp án 30 bài tập</summary>

**Bài 1:** Có **hai renewal cycles** theo hai hợp đồng độc lập, dù đều thuộc một khách hàng. Để tính **customer retention**, phải quyết định “khách giữ ít nhất một subscription”, “giữ tất cả”, “giữ subscription chính” hay “không mất tổng ARR” và phải có **khóa customer** đáng tin. Không dùng công thức count contract làm customer metric mà không đổi định nghĩa.

**Bài 2:** August `(75+7)/100=82/100=\boxed{82\%}`. Denominator là **100 chu kỳ hợp đồng đủ điều kiện đến hạn tháng 8**, không phải chỉ những chu kỳ có event, và đã đủ cửa sổ 30 ngày tại as-of.

**Bài 3:** September on-time `80/120=\boxed{66{,}67\%}`; grace increment `10/120=\boxed{8{,}33\%}`; final `(80+10)/120=90/120=\boxed{75\%}`. Nếu lấy grace `10/(120-80)=25\%`, số đó là **tỷ lệ gia hạn trong số chưa on-time**, một metric có denominator khác, **không thể cộng** 25% với 66,67% để ra final rate.

**Bài 4:** October count renewal `(60+8)/80=68/80=\boxed{85\%}`; on-time `60/80=\boxed{75\%}`; grace increment `8/80=\boxed{10\%}`; không gia hạn sau window `80-68=\boxed{12\text{ chu kỳ}}`. Tất cả chỉ được coi final khi dữ liệu và cửa sổ đầy đủ.

**Bài 5:** Pooled rate `(82+90+68)/(100+120+80)=240/300=\boxed{80\%}`. Trung bình không trọng số `(82+75+85)/3≈80{,}67\%` không phản ánh denominator September **120** và October **80**; pooled count rate tính bằng **tổng successes / tổng eligible**.

**Bài 6:** November due **25/11** +30 ngày = **25/12/2026**. Snapshot **15/12** còn trước ngày đó, nên 57 cycle chưa thấy renewal vẫn **PENDING**, không gọi final nonrenewal. Số `53/110≈48{,}18\%` chỉ là **confirmed observed-to-date**, không là final 30d renewal rate. Giữ `renewal_rate_30d=NA`.

**Bài 7:** November `R(0)=46/110\approx\boxed{41{,}82\%}` và `R(15)=(46+7)/110=53/110\approx\boxed{48{,}18\%}`, vì 7 grace renew ở ngày +10. So đúng tuổi thì dùng **`R_{Aug}(15)=82\%`**, không `R_{Aug}(30)`, dù hai con số của August **tình cờ bằng nhau** trong dữ liệu synthetic. Các cohort lịch sử có thể khác ở day 16–30 ngoài đời.

**Bài 8:** Thuộc **October due cohort** do `original_due_date=15/10`, renewal **10/10** trước hạn nên **ON_TIME**. Invoice November và cash November không làm đổi due cohort hoặc kiểu renewal.

**Bài 9:** Thuộc **September due cohort**, renewal +20 ngày nên **IN_GRACE** theo window 30d. Renewal event về lịch nằm **October**. Một truy vấn nhóm theo renewal event month sẽ ghi October, nhưng metric due-cohort ghi September.

**Bài 10:** Gia hạn +40 ngày **không nằm trong renewal rate 30d**. Có thể ghi **late recovery**, `RenewalRate_{60d}` hoặc winback/reactivation tùy hợp đồng/chính sách, nhưng cần denominator, window và status rõ, không sửa ngầm metric 30d.

**Bài 11:** Due ARR August `100\times12=\boxed{1.200}` triệu VND; renewed base ARR `82\times12=\boxed{984}` triệu. ARR-weighted renewal rate `984/1.200=\boxed{82\%}`, đúng bằng count rate vì mọi hợp đồng August có **due ARR bằng nhau 12 triệu**. Với ARR phân tán, hai tỷ lệ có thể khác mạnh.

**Bài 12:** Gross retained ARR August `984-36=\boxed{948}` triệu, gross due-cohort ARR retention `948/1.200=\boxed{79\%}`. **Không** cộng 84 triệu expansion vào gross; expansion chỉ nằm trong **net** retention.

**Bài 13:** Net retained ARR August `984-36+84=\boxed{1.032}` triệu, net retention `1.032/1.200=\boxed{86\%}`. Lost ARR từ 18 nonrenewals `18\times12=\boxed{216}` triệu. Đối soát `1.200-216-36+84=1.032` triệu.

**Bài 14:** September gross retained `900-60=\boxed{840}` triệu, gross retention `840/1.200=\boxed{70\%}`. Net retained `900-60+90=\boxed{930}` triệu, net retention `930/1.200=\boxed{77{,}5\%}`. Lost ARR từ 30 contracts nonrenewed `30\times10=300` triệu.

**Bài 15:** October gross retained `816-24=\boxed{792}` triệu, gross retention `792/960=\boxed{82{,}5\%}`. Net retained `816-24+48=\boxed{840}` triệu, net retention `840/960=\boxed{87{,}5\%}`. Lost ARR `12\times12=144` triệu.

**Bài 16:** Pooled due ARR `1.200+1.200+960=\boxed{3.360}` triệu. Renewed base ARR `984+900+816=\boxed{2.700}` triệu. Contraction `36+60+24=120`, expansion `84+90+48=222` triệu. Gross `(2.700-120)/3.360=2.580/3.360≈\boxed{76{,}79\%}`. Net `(2.700-120+222)/3.360=2.802/3.360≈\boxed{83{,}39\%}`. Trung bình riêng ba rates cho **trọng số bằng nhau theo tháng**, không theo **due ARR**.

**Bài 17:** Count renewal `9/10=\boxed{90\%}`, due ARR `9\times1+91=100` triệu, renewed due-base ARR `9` triệu, weighted rate `9/100=\boxed{9\%}`. Một khách lớn không gia hạn có thể làm retained value thấp dù count renewal cao.

**Bài 18:** Với chính sách chỉ cần scope tiếp tục và ARR sau gia hạn dương, count renewed là **1/1 =100%** cho riêng cycle. Contraction `12-8=\boxed{4}` triệu, gross retained ARR `12-4=\boxed{8}` triệu; gross retention cycle `8/12≈66{,}67\%`. Không coi phần co hẹp là một “contract không gia hạn” thứ hai.

**Bài 19:** Count renewed **1/1 =100%**, expansion `18-12=\boxed{6}` triệu, net retention `18/12=\boxed{150\%}`. **150% là tỷ lệ ARR giữ lại sau nâng cấp**, không phải “1,5 hợp đồng được gia hạn”; count rate không vượt 100%.

**Bài 20:** Có **một** eligible cycle, **một** qualified renewal xác nhận vào **21/10** (6 ngày sau due) nên **IN_GRACE**. Hai thất bại thanh toán là **attempts**, không là hai nonrenewal outcomes hoặc hai renewal events hợp lệ.

**Bài 21:** INNER JOIN chỉ giữ chu kỳ có confirmation, loại các cycle **không gia hạn** khỏi denominator, khiến `renewed/eligible` cao giả, thậm chí gần 100%. Dùng `renewal_obligations` làm **bảng gốc**, tổng hợp confirmations về một dòng/cycle, **LEFT JOIN**, rồi đánh giá maturity và coverage trước khi phân loại nonrenewal.

**Bài 22:** `MRR=\boxed{1\text{ triệu/tháng}}`, `ARR=\boxed{12\text{ triệu/năm}}`, `TCV=24\times1=\boxed{24\text{ triệu trên 24 tháng}}`. Không tự ghi toàn bộ 24 triệu thành recognized revenue tháng ký; ghi nhận phụ thuộc nghĩa vụ thực hiện và policy kế toán. Cash có thể thu theo lịch khác.

**Bài 23:** Hiệu tuyệt đối Oct−Sep `85\%-75\%=\boxed{10\text{ điểm phần trăm}}`. Mức tăng tương đối `(85-75)/75≈\boxed{13{,}33\%}`. Báo “cao hơn 10 điểm phần trăm” hoặc “cao hơn khoảng 13,33% tương đối so với September”, không đánh đồng hai câu.

**Bài 24:** `SE=\sqrt{0{,}85(0{,}15)/80+0{,}75(0{,}25)/120}=\sqrt{0{,}00315625}\approx\boxed{0{,}05618}`. 95% Wald CI của hiệu `0{,}10\pm1{,}96(0{,}05618)\approx\boxed{[-0{,}0101;0{,}2101]}` hay **−1,01 đến +21,01 điểm phần trăm**. Nó chứa 0 nên phép tính này **chưa đủ bằng chứng khác biệt ở 5%**, không chứng minh hai tỷ lệ bằng nhau; đồng thời cohort lịch sử chưa randomize.

**Bài 25:** Tháng A: Auto `18/20=90\%`, manual `48/80=60\%`, tổng `(18+48)/100=\boxed{66\%}`. Tháng B: Auto `72/80=90\%`, manual `12/20=60\%`, tổng `84/100=\boxed{84\%}`. Standardized trên mix auto/manual 50/50: cả hai `0{,}5(90\%)+0{,}5(60\%)=\boxed{75\%}`. Chênh aggregate chỉ do **thành phần nhóm**, không phải cải thiện riêng của auto/manual.

**Bài 26:** **Không.** Coverage chỉ đến **25/09** trong khi cycle đến hạn 15/09 cần theo dõi tới **15/10** cho window 30d. Không có event được thấy có thể là **thiếu ingestion**, nên status **UNKNOWN_COVERAGE**. Cần watermark tới ít nhất due+30, source/lineage completeness, reversals và đúng as-of trước khi gán NOT_RENEWED.

**Bài 27:** Với **as-of 15/12**, event recorded **20/12** **chưa được hệ thống biết vào snapshot**, nên không dùng trong báo cáo *as originally reported* ngày 15/12. Nếu sau 20/12 muốn tính **restated historical due-cohort rate**, có thể bổ sung theo policy, ghi **data_as_of mới, phiên bản restatement, nguyên nhân late arrival**. Không âm thầm viết đè số cũ như thể nó đã biết hôm 15/12.

**Bài 28:** Theo metric contract grain, customer này có **3 eligible renewal cycles** và 2 renewed ⇒ count contract renewal rate `2/3≈\boxed{66{,}67\%}`. Đó **không** tự là customer renewal rate; customer-level có thể là 100% nếu định nghĩa **ít nhất một contract tiếp tục**, hoặc 0% nếu định nghĩa **toàn bộ contract tiếp tục**. Phải chỉ rõ unit và tiêu chí.

**Bài 29:** Cần xem **(1)** cơ cấu auto-renew/manual khác, **(2)** plan/tenure/due ARR khác, **(3)** mùa vụ/thời điểm hết hạn và discount, **(4)** coverage/late events/contract lineage, **(5)** chất lượng dịch vụ/churn trước hạn, **(6)** thay đổi giá hoặc nhân sự cùng lúc. Để đo email nhắc gia hạn, có thể **randomize eligible due cycles trước khi gửi** vào email vs control theo chính sách, phân bổ theo customer/cluster nếu khách có nhiều hợp đồng, đo **renewal 30d ITT trên mọi cycle được assigned** và retained ARR/complaints guardrails. Không chỉ so người mở email (biến sau treatment).

**Bài 30:** Ví dụ: “Chúng tôi nhóm hợp đồng theo **tháng ngày đến hạn gốc**, dùng cửa sổ gia hạn **30 ngày sau hạn** và mẫu số là tất cả chu kỳ trả phí đủ điều kiện. Tại snapshot **15/12/2026**, ba cohort đã trưởng thành có tỷ lệ gia hạn **82% trên 100 hợp đồng tháng 8**, **75% trên 120 hợp đồng tháng 9** và **85% trên 80 hợp đồng tháng 10**. Tỷ lệ gộp là **240/300 = 80%**, trong khi November mới có **53/110 đã xác nhận**, còn cửa sổ 30 ngày chưa hết nên chưa có rate final. Trên due ARR của ba cohort trưởng thành **3.360 triệu VND**, gross retention là **76,79%** và net retention là **83,39%**, khác count rate vì điều chỉnh giảm/tăng ARR của hợp đồng gia hạn. October hơn September **10 điểm phần trăm** nhưng CI 95% xấp xỉ của hiệu chứa 0 dưới giả định độc lập, nên chưa đủ bằng chứng chắc chắn khác biệt và không chứng minh chiến dịch CS gây cải thiện. Bước tiếp theo là kiểm tra finance/event coverage, chuẩn hóa mix auto/manual, plan và tenure, rồi thiết kế đánh giá tác động email nếu cần ra quyết định.”

</details>

## 41. Checklist trước khi chốt so sánh renewal cohort

- [ ] Câu hỏi là **contract renewal count**, customer logo retention, ARR retention hay cash collection?
- [ ] Đơn vị thống kê có `renewal_cycle_id` ổn định; không đếm nhiều payment attempts như nhiều contract.
- [ ] Cohort được neo theo **`original_due_date`** (không dùng ngày ký/ghi hóa đơn/nhận tiền).
- [ ] Cửa sổ gia hạn được chốt, ví dụ **30 ngày lịch** sau due, inclusive boundary và timezone cụ thể.
- [ ] Có quy tắc với **early renewals** và `late_after_window`.
- [ ] Renewal confirmation source of truth được xác định, không suy từ draft invoice.
- [ ] `renewal_obligations` có đầy đủ cả người đã lapsed và người báo trước sẽ không renew.
- [ ] Eligibility được chốt **trước outcome**, paid/free, trial/nonrenewable/void có policy.
- [ ] Có lineage khi hợp đồng đổi ID, gộp/tách, customer có nhiều hợp đồng.
- [ ] Một cycle nhiều confirmed revisions vẫn chỉ cho **một outcome** có hiệu lực as-of.
- [ ] Reversal/void/chargeback được xử lý theo chính sách snapshot và restatement.
- [ ] Có `data_as_of`, thời điểm ingest, source watermark và thông tin history.
- [ ] Mỗi cycle được xác minh **mature** nếu due+window ≤ as-of.
- [ ] Event/lineage coverage đủ qua ngày cuối window trước khi gọi **NOT_RENEWED**.
- [ ] Cohort chưa fully mature để **PENDING**, không gán 0 hoặc trộn với final cohort.
- [ ] Có hai metric nếu cần: **observed-to-date** với snapshot và **final-window**.
- [ ] Nếu so interim, dùng **cùng day-age** sau due trên mọi cohort.
- [ ] Tử và mẫu có **cùng population/cycle IDs**, không join numerator từ tháng transaction.
- [ ] `COUNT(*)=COUNT(DISTINCT cycle_id)` tại bảng final one-row-per-cycle.
- [ ] Đã đối soát `eligible=on_time+grace+not_renewed` ở cohort mature.
- [ ] Có n/N trên mọi chart, không chỉ percentages.
- [ ] Pooled count rate tính bằng `sum(renewed)/sum(eligible)`.
- [ ] Có phân biệt **percentage points** với % thay đổi tương đối.
- [ ] `due_ARR` chuẩn hóa theo currency, term và scope recurring.
- [ ] Due ARR của nonrenewals còn trong denominator ARR retention.
- [ ] `renewed_base_arr` chỉ gồm ARR gốc của scope có renewal trong window.
- [ ] Contraction và expansion được phân bổ **đúng source cycle**, có dấu/ID và không double count.
- [ ] Gross retained ARR **không** cộng expansion; net retained ARR **có** expansion.
- [ ] Không cộng ARR từ new-logo deals vào retained cohort.
- [ ] Không lấy TCV/invoice amount/cash collected làm ARR khi chưa normalize.
- [ ] Pooled ARR retention dùng `sum(retained ARR)/sum(due ARR)`, không trung bình các rates tháng.
- [ ] Source tables nhiều dòng đã được **aggregate trước JOIN**; coverage cũng unique theo cycle.
- [ ] Có phân tầng auto/manual, plan, term, tenure, due ARR bands và seasonality phù hợp.
- [ ] Không khẳng định causality từ so lịch tháng không randomize.
- [ ] Nếu tính CI/test, ghi assumption độc lập/clustering và giới hạn sample/multiple comparisons.
- [ ] Không kết luận “hai tỷ lệ bằng nhau” chỉ vì p-value lớn hoặc CI chứa 0.
- [ ] Nếu đề xuất campaign, cần study/experiment phù hợp với eligible population và guardrails.
- [ ] Tên cột/dashboard thể hiện **30d due-cohort renewal count** vs **gross/net ARR retention**.
- [ ] Có data owner, metric definition version, source lineage và phê duyệt policy của Finance/CS.
- [ ] Dữ liệu khách hàng có quyền truy cập và chỉ dùng ID tối thiểu theo mục đích.

## 42. Ghi nhớ

**Tỷ lệ gia hạn theo nhóm hợp đồng đến hạn** chỉ trả lời đúng câu hỏi khi **mẫu số là những chu kỳ thực sự đến hạn trong cùng tháng**, còn numerator là **những chu kỳ đó** có gia hạn hợp lệ trong **cùng cửa sổ thời gian đã chốt**.

Hai phép tính cơ bản:

\[
\boxed{
\mathrm{RenewalRate}_{c,30d}
=\frac{\mathrm{RenewedCycles}_{c,30d}}
{\mathrm{EligibleDueCycles}_c},
\qquad
\mathrm{CohortStatus}=
\begin{cases}
\mathrm{FINAL},&\text{toàn bộ cửa sổ + dữ liệu đầy đủ},\\
\mathrm{PENDING/UNKNOWN},&\text{chưa đủ điều kiện}.
\end{cases}
}
\]

Và khi phân tích doanh thu thuê bao:

\[
\boxed{
\mathrm{GrossARRRetention}_c=
\frac{\mathrm{RenewedBaseARR}_c-\mathrm{ContractionARR}_c}
{\mathrm{DueARR}_c},
}
\]

\[
\boxed{
\mathrm{NetARRRetention}_c=
\frac{\mathrm{RenewedBaseARR}_c-\mathrm{ContractionARR}_c+
\mathrm{ExpansionARR}_c}
{\mathrm{DueARR}_c}.
}
\]

Trong **dữ liệu giả định** với grace 30 ngày, snapshot 15/12/2026:

- **August:** gia hạn **82/100 = 82%**, gross/net due-cohort ARR retention **79%/86%**.
- **September:** gia hạn **90/120 = 75%**, gross/net **70%/77,5%**.
- **October:** gia hạn **68/80 = 85%**, gross/net **82,5%/87,5%**.
- **November:** **53/110** đã thấy gia hạn nhưng **chưa kết thúc window**, do đó **không có final rate** tại snapshot.
- **Pooled mature cohorts:** **240/300 = 80%** contract renewal; **gross ARR 2.580/3.360 ≈76,79%**, **net ARR 2.802/3.360 ≈83,39%**.

**October cao hơn September 10 điểm phần trăm là mô tả**, không tự chứng minh tháng này hay một chiến dịch gây cải thiện. Doanh nghiệp cần kiểm tra **độ trưởng thành của cohort, tính đầy đủ event source, account/contract lineage, cơ cấu plan/auto-renew và sự khác biệt ARR**, rồi mới cân nhắc kiểm định có điều chỉnh hoặc thí nghiệm nhân quả.

Quy trình **DATA_ANALYTICS** là **đặt câu hỏi → chọn grain renewal cycle → khóa original due cohort/eligibility → xác thực renewal events → gắn grace/maturity/coverage → tính count rate và ARR retention → kiểm tra QA/uncertainty/seasonality → so sánh đúng phạm vi → khuyến nghị với giới hạn rõ**. Trong phân tích doanh thu thuê bao, việc **không biến một hợp đồng chưa đủ ngày quan sát thành một lần thất bại** quan trọng ngang việc tính đúng tử số và mẫu số.
