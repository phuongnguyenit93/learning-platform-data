# Tổ chức thứ bậc thông tin từ kết quả tổng đến nguyên nhân

Giám đốc sản phẩm mở dashboard và thấy **tỷ lệ chuyển đổi đặt phòng giảm từ 7,10% xuống 6,63%** trong tháng 11/2026. Kết luận vội vàng có thể là “các kênh marketing đều kém đi”. Nhưng khi mở cấp chi tiết theo kênh, **Organic và Paid đều có tỷ lệ chuyển đổi tăng**. Tổng thể vẫn giảm vì **tỷ trọng phiên truy cập chuyển mạnh sang kênh có tỷ lệ chuyển đổi thấp hơn**. Nếu dashboard chỉ hiển thị một KPI đỏ hoặc một bảng hàng trăm dòng, người ra quyết định dễ chọn sai hành động.

Đây là bài toán **thứ bậc thông tin**: dashboard phải giúp người xem đi từ **kết quả tổng** → **đóng góp của các thành phần** → **tín hiệu bất thường ở phân khúc** → **dữ liệu chứng cứ** → **giả thuyết và hành động kiểm chứng**, thay vì đặt mọi biểu đồ ngang hàng hoặc trình bày một phát hiện tương quan như “nguyên nhân đã được chứng minh”.

Bài **“Tổ chức thứ bậc thông tin từ kết quả tổng đến nguyên nhân”** thuộc chương **Dashboard phân tích** của module **DATA_ANALYTICS**. Trọng tâm không phải tô màu dashboard, mà là thiết kế **kiến trúc thông tin ra quyết định** dựa trên dữ liệu, công thức và các quy tắc đối soát. Ta dùng Python/pandas để phân rã một tỷ lệ tổng hợp, mô phỏng hành vi drill-down, chọn biểu đồ phù hợp, gắn chú giải về sample/maturity và xây một bản đặc tả có thể triển khai lên công cụ BI.

> **Toàn bộ dữ liệu, người dùng, kênh, sản phẩm, mục tiêu, mốc thời gian và câu chuyện vận hành trong bài là giả định để học, không phải dữ liệu công ty được truy cập.** Bộ ví dụ dùng 16 hàng tổng hợp cho hai tháng 10–11/2026, hai thị trường, hai loại chỗ ở và hai kênh. Các tỷ lệ/lượt đặt phòng đã được đối soát số học theo thiết kế ví dụ. Mọi khối Python/SQL là mã thực hành minh họa, **chưa được thực thi** ở lượt viết bài; vòng QA học thuật/chạy mã thuộc bước sau. Không suy quan hệ nhân quả chỉ từ phép phân rã quan sát.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Mô tả **information hierarchy** và **progressive disclosure** trong dashboard phân tích.
2. Phân biệt **executive overview**, **diagnostic layer**, **evidence detail** và **decision/action panel**.
3. Chuyển câu hỏi kinh doanh “vì sao KPI thay đổi?” thành chuỗi câu hỏi phân tích theo tầng.
4. Thiết lập **metric contract**: định nghĩa tử số/mẫu số, đơn vị, grain, cohort, thời gian và cutoff dữ liệu.
5. Nhận diện **Simpson's paradox** khi KPI tổng giảm dù từng phân khúc tăng.
6. Tổ chức **metric tree / driver tree** từ conversion, sessions và bookings tới kênh, thị trường, sản phẩm.
7. Thiết kế **drill-down paths** có giới hạn, breadcrumbs và khả năng quay lại bối cảnh tổng thể.
8. Không tính trung bình tỷ lệ con một cách tùy tiện; dùng **tổng tử số/tổng mẫu số**.
9. Tách **thay đổi cơ cấu (mix)** khỏi **thay đổi tỷ lệ trong phân khúc (within)** bằng shift–share.
10. Giữ nguyên **grain** khi đối soát; không cộng decomposition channel-level với leaf-level.
11. Hiểu giới hạn **decomposition mô tả**, khác với causal effect của việc đổi marketing mix.
12. Chọn biểu đồ phù hợp cho KPI, mức đóng góp, xu hướng, phân bổ và ngoại lệ.
13. Trình bày **mức độ thay đổi bằng điểm phần trăm và % tương đối** chính xác.
14. Dùng Python/pandas tạo bảng summary, group breakdowns và drill-down evidence có kiểm tra dữ liệu.
15. Dùng SQL minh họa tránh **fanout joins** và kiểm tra uniqueness trước tổng hợp.
16. Thiết kế trạng thái filter, sorting, small samples, zero denominators, freshness và privacy.
17. Viết một **dashboard annotation** giúp người đọc hiểu kết quả, giả thuyết và việc cần làm.
18. Định nghĩa governance, data tests và vòng theo dõi sau khi dashboard được sử dụng.

## 2. Dashboard phục vụ ai, câu hỏi gì, quyết định nào?

### 2.1. Một dashboard hữu ích có người đọc và hành động cụ thể

Trong tình huống giả định:

| Vai trò | Câu hỏi chính | Hành động có thể cân nhắc |
| --- | --- | --- |
| **Giám đốc sản phẩm** | Conversion tổng biến động thế nào? Có vượt ngưỡng cảnh báo? | Quyết định ưu tiên điều tra |
| **Growth lead** | Biến động đến từ traffic mix hay tỷ lệ chuyển đổi trong từng kênh? | Rà phân bổ kênh, chất lượng traffic |
| **Product analyst** | Khi drill-down, thị trường/sản phẩm nào đóng góp lớn? | Kiểm tra tracking, funnel, cohort |
| **Operations lead** | Có tăng giảm booking thực, ảnh hưởng nguồn cung không? | Điều chỉnh kế hoạch năng lực |
| **Finance** | Booking và giá trị giao dịch thay đổi ra sao? | Đối chiếu revenue/proxy với ledger |
| **Data owner** | KPI có đủ maturity, freshness, quality không? | Chặn/ghi chú dashboard nếu dữ liệu sai |

**Không đặt các nhu cầu ngang hàng vào một trang tổng duy nhất.** Cấp lãnh đạo cần ít KPI và giải thích ngắn; người phân tích có thể dùng một trang drilldown và bảng chứng cứ riêng. Cùng một metric contract, nhưng **độ sâu trình bày** phải tăng theo nhu cầu.

### 2.2. Đường đi nhận thức từ tổng đến chi tiết

~~~text
                 MỘT QUYẾT ĐỊNH / CÂU HỎI
                            │
                            ▼
 TẦNG 1 — KẾT QUẢ TỔNG (What changed?)
    Conversion 7,10% → 6,63%; −0,47 điểm %
    Sessions không đổi; converted sessions giảm 28
    Có thời kỳ, mẫu số, freshness và cảnh báo quality
                            │
                            ▼
 TẦNG 2 — CHẨN ĐOÁN (Where / through what mechanism?)
    Cơ cấu Organic/Paid thay đổi như thế nào?
    Shift–share mix effect vs within-segment effect
    Channel → market → product (đúng grain)
                            │
                            ▼
 TẦNG 3 — BẰNG CHỨNG (Which segments / records?)
    8 leaf cells × 2 months; numerator, denominator
    Tỷ lệ, n, mix share, delta và data-quality flags
    Tài liệu tracking, reconciliation, cohort maturity
                            │
                            ▼
 TẦNG 4 — GIẢ THUYẾT & HÀNH ĐỘNG (What next?)
    Xác minh nguyên nhân traffic-mix thay đổi
    So chiến dịch/ngân sách/đối tượng, kiểm tra A/B
    Owner, tín hiệu phải kiểm chứng, hạn chót
~~~

Một dấu hiệu dashboard có thứ bậc tốt: người chỉ cần nắm tình hình có thể đọc **tầng 1**, còn người cần giải thích có thể đi xuống các tầng sau **mà không mất tiêu chí so sánh ban đầu**.

### 2.3. Một tiêu đề phân tích tốt hơn tiêu đề chỉ nêu biểu đồ

Không chỉ: “Conversion theo kênh”. Có thể dùng:

> “Conversion tổng giảm 0,47 điểm phần trăm dù Organic và Paid cùng tăng; tỷ trọng Paid tăng mạnh.”

Bên dưới phải có đủ **con số chứng minh**, phân rã đúng grain và giới hạn: “Đây là dấu hiệu **composition effect**, chưa chứng minh việc tăng tỷ trọng Paid là một can thiệp gây giảm conversion. Kiểm tra nguồn traffic, đối tượng, lịch chạy campaign và instrumentation trước khi khuyến nghị đổi ngân sách.”

Tiêu đề dạng kết luận chỉ nên xuất hiện **khi đã kiểm chứng các con số và scope**; không tự động gán nhãn “nguyên nhân chính” từ một phép tương quan.

## 3. Metric contract cho bộ dữ liệu giả định

### 3.1. Đơn vị phân tích và thời gian

Bộ ví dụ tổng hợp từ bảng sự kiện giả định đã canonical và deduplicated:

- **Tháng:** 10/2026 và 11/2026, tính theo **UTC month**.
- **Thị trường:** Hà Nội và TP.HCM.
- **Sản phẩm:** Căn hộ và Phòng riêng.
- **Kênh thuộc tính:** Organic và Paid.
- **Grain của bảng dashboard:** `month_utc × market × product × channel`; mỗi tổ hợp có **đúng một hàng**.
- **Qualified sessions:** số phiên đủ điều kiện, đã loại bot và event retries theo cùng tracking version.
- **Converted sessions:** số phiên có ít nhất một booking hợp lệ, hoàn tất trong **7 ngày** sau phiên, mỗi phiên được đếm **tối đa một lần**.
- **Kỳ booking:** conversion gắn về **tháng của session**, không chuyển sang tháng thanh toán/booking để tránh tử số và mẫu số khác cohort.
- **Actual maturity:** phản hồi conversion 7 ngày của session cuối 30/11 đã đủ đến 07/12; bản dashboard tính tại **15/12/2026 00:00 UTC**.
- **ABV:** giả định **triệu VND trên một converted session tương ứng một booking hoàn tất duy nhất**; đây là simplification của case. Trong dữ liệu thật, một session có thể dẫn đến nhiều bookings, cần tách converted-session rate khỏi bookings-per-session và booking value.
- **GBV:** giá trị booking hoàn tất, không phải doanh thu nền tảng.
- **Take rate 12%** cố định trong case để minh họa revenue proxy.

**Tỷ lệ chuyển đổi phiên:**

\[
\boxed{
CVR_{t,g}
=
\frac{\text{ConvertedSessions}_{t,g}}
{\text{QualifiedSessions}_{t,g}},
\quad \text{khi QualifiedSessions}>0.
}
\]

\(g\) là một tổ hợp các chiều đã chọn, \(t\) là cohort month. **KPI tổng không phải trung bình không trọng số của các tỷ lệ dòng**:

\[
\boxed{
CVR_t
=\frac{\sum_g ConvertedSessions_{t,g}}
{\sum_g QualifiedSessions_{t,g}}.
}
\]

### 3.2. Cần hiển thị rõ cả tỷ lệ và độ lớn tuyệt đối

Ví dụ **7,10% → 6,6333%**:

- Chênh **điểm phần trăm (pp)**: \(6,6333\%-7,10\%=\boxed{-0,4667\text{ pp}}\).
- Chênh **tương đối**: \(6,6333/7,10-1\approx\boxed{-6,57\%}\).
- Nếu sessions không đổi, giảm converted sessions từ **426 xuống 398**, tức **28 phiên chuyển đổi** ít hơn.

**Đừng viết “giảm 0,47%”** khi ý là **0,47 điểm phần trăm**. Ngữ cảnh quyết định thường cần đồng thời **pp** (thay đổi KPI tỷ lệ) và **count** (quy mô booking chịu ảnh hưởng).

### 3.3. Hợp đồng truy xuất dữ liệu, không chỉ công thức

| Trường | Hợp đồng | Nếu vi phạm |
| --- | --- | --- |
| `month_utc` | Đầu tháng UTC | Sai cohort/cửa sổ đo |
| `market` | Một mapping market có version | Dồn nhầm phiên qua địa lý |
| `product` | Một product taxonomy có hiệu lực lịch sử | Split/merge sai sản phẩm |
| `channel` | Một attribution rule nhất quán | Tỷ trọng kênh sai giả |
| `sessions` | Nonnegative integer, dedupe | Mẫu số bị fanout |
| `converted_sessions` | Integer từ 0 tới sessions | Tử số lệch grain/cohort |
| `abv_m` | Triệu VND/converted session, case đơn giản | Lẫn booking và session value |
| `source_version` | Tracking/ETL contract bất biến theo so sánh | Break do pipeline |
| `snapshot_as_of` | 15/12/2026; tất cả cohorts trưởng thành | So tháng non-mature |
| `quality_flag` | Có cảnh báo thiếu data, delay, schema break | Dashboard báo sai mà không cảnh báo |

**Filter trong dashboard phải bảo toàn metric contract:** nếu chọn Paid, tử số và mẫu số **cùng lọc Paid**; nếu chọn TP.HCM, cả hai cùng lọc market; không lọc sessions theo market nhưng bookings theo campaign-owner hoặc booking month.

## 4. Bộ ví dụ 16 hàng: không thay đổi ẩn các phép tính

### 4.1. Tám leaf segments qua hai tháng

Đơn vị ABV: **triệu VND/converted session**. Ký hiệu `S10, C10` là sessions/converted sessions tháng 10, `S11, C11` tháng 11.

| Market | Product | Channel | S10 | C10 | S11 | C11 | ABV |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Hà Nội | Căn hộ | Organic | **1.000** | **100** | **400** | **42** | **2,4** |
| Hà Nội | Căn hộ | Paid | **500** | **40** | **600** | **51** | **2,4** |
| Hà Nội | Phòng riêng | Organic | **800** | **64** | **400** | **34** | **0,9** |
| Hà Nội | Phòng riêng | Paid | **700** | **42** | **1.200** | **78** | **0,9** |
| TP.HCM | Căn hộ | Organic | **900** | **72** | **400** | **34** | **2,2** |
| TP.HCM | Căn hộ | Paid | **600** | **36** | **1.000** | **65** | **2,2** |
| TP.HCM | Phòng riêng | Organic | **600** | **36** | **200** | **13** | **0,8** |
| TP.HCM | Phòng riêng | Paid | **900** | **36** | **1.800** | **81** | **0,8** |
| **Tổng** | | | **6.000** | **426** | **6.000** | **398** | — |

Mỗi segment có **CVR tăng đúng 0,5 pp** từ tháng 10 sang tháng 11. Ví dụ:

- Hà Nội / Căn hộ / Organic: \(100/1000=10\%\) → \(42/400=10,5\%\).
- TP.HCM / Phòng riêng / Paid: \(36/900=4\%\) → \(81/1800=4,5\%\).

Tuy nhiên tỷ trọng sessions nghiêng nhiều hơn về các leaf segments có CVR tháng 10 thấp. Toàn bộ ví dụ được thiết kế để minh họa nghịch lý tổng hợp; **không suy ra thay đổi mix thật trong công ty**.

### 4.2. Tầng đầu: bảng tổng hợp kết quả

| KPI | **Tháng 10** | **Tháng 11** | **Thay đổi** |
| --- | ---: | ---: | ---: |
| Qualified sessions | **6.000** | **6.000** | **0** |
| Converted sessions | **426** | **398** | **−28** |
| **CVR** | **7,1000%** | **6,6333%** | **−0,4667 pp** |
| Completed GBV | **726,6 triệu VND** | **617,0 triệu VND** | **−109,6 triệu** |
| Revenue proxy (12% GBV) | **87,192 triệu** | **74,040 triệu** | **−13,152 triệu** |

Lưu ý: Revenue proxy là **12% GBV theo giả định**, **không phải doanh thu đã được đối soát với kế toán**; có thể cần khác nhau theo hợp đồng, thuế, hoàn tiền, ngày ghi nhận. Vì vậy dashboard executive nên **ghi “proxy”** nếu không có ledger được xác nhận.

### 4.3. Tầng chẩn đoán: nhìn theo kênh trước

| Channel | Sessions 10 →11 | Converted 10→11 | CVR tháng 10 | CVR tháng 11 | Δ CVR |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Organic** | **3.300 →1.400** | **272→123** | **8,2424%** | **8,7857%** | **+0,5433 pp** |
| **Paid** | **2.700→4.600** | **154→275** | **5,7037%** | **5,9783%** | **+0,2746 pp** |
| **Tổng** | **6.000→6.000** | **426→398** | **7,1000%** | **6,6333%** | **−0,4667 pp** |

**Organic và Paid đều tăng CVR**, nhưng KPI tổng **giảm**. Đây là ví dụ về **Simpson's paradox**: tỷ trọng nhóm đổi khiến xu hướng tổng ngược với xu hướng từng nhóm.

Tỷ trọng Paid:

\[
\boxed{
SharePaid_{10}=2700/6000=\boxed{45\%},
\qquad
SharePaid_{11}=4600/6000
=\boxed{76,6667\%}.
}
\]

Tăng **31,6667 pp tỷ trọng Paid** — kênh có CVR thấp hơn Organic ở cả hai tháng — làm giảm CVR tổng. **Không** kết luận “Paid kém chất lượng nên cần cắt ngân sách”: chưa có spend, CPA, incremental lift hoặc đối chứng; chỉ có descriptive mix shift trong dữ liệu dựng.

### 4.4. Drill-down theo thị trường và sản phẩm có thể cho bức tranh khác

| Dimension | Segment | CVR tháng 10 | CVR tháng 11 | Δ pp |
| --- | --- | ---: | ---: | ---: |
| **Market** | Hà Nội | **8,2000%** | **7,8846%** | **−0,3154** |
| **Market** | TP.HCM | **6,0000%** | **5,6765%** | **−0,3235** |
| **Product** | Căn hộ | **8,2667%** | **8,0000%** | **−0,2667** |
| **Product** | Phòng riêng | **5,9333%** | **5,7222%** | **−0,2111** |

Hai **kênh đều tăng**, trong khi cả **hai thị trường và hai loại sản phẩm đều giảm ở cấp nhóm**. Không mâu thuẫn: mỗi nhóm là một **cách tổng hợp khác nhau**, trọng số các kênh/sản phẩm thay đổi bên trong. Khi drill sâu tới **8 leaf combinations**, cả 8 tỷ lệ **đều tăng 0,5 pp**.

Vì vậy dashboard phải cho phép người xem:

- quay lại **tỷ trọng và số phiên** khi tỷ lệ nhóm đổi;
- biết mình đang ở **level nào** trong hierarchy;
- không cộng chênh CVR của thị trường với chênh của kênh như hai nguyên nhân độc lập;
- giữ cùng period, source coverage và metric definition qua mọi cấp.

### 4.5. Một bảng chi tiết không nên là hình đầu tiên

Nếu đặt ngay bảng 8×2 dòng với 6 metrics, người đọc phải tự tính ra câu chuyện. Dashboard tốt hơn tổ chức:

1. **KPI summary**: 7,10→6,63%, −0,47 pp, 426→398, sessions không đổi.
2. **Channel mix**: Organic share 55→23,33%; Paid 45→76,67%.
3. **Decomposition**: mix effect âm lớn, within effect dương.
4. **Exploration**: market/product/channel leaf details, n/cvr và kiểm tra data quality.
5. **Next steps**: xác minh nguồn mix thay đổi và đo incremental impact trước điều chỉnh ngân sách.

Chi tiết **không biến mất**; nó xuất hiện khi người dùng có câu hỏi đủ cụ thể.

## 5. Metric tree và ba cấp dashboard

### 5.1. KPI tree phải là phép tính, không chỉ quan hệ gần nhau

Cây tỷ lệ chuyển đổi:

~~~text
Converted Sessions (numerator) = 398
Qualified Sessions (denominator) = 6,000
                 │
                 ▼
              CVR = 6.6333%
                 │
    ┌────────────┼────────────┐
    ▼            ▼            ▼
  Channel       Market       Product
Organic/Paid  HN / HCM   Căn hộ / Phòng riêng
    │            │            │
    └────────────┴────────────┘
                 │
                 ▼
          8 leaf combinations
         (market × product × channel)
                 │
                 ▼
         Source & data-quality evidence
~~~

**Channel, market và product không phải ba phần có thể cộng trực tiếp như số booking**; chúng là **ba chiều cắt cùng tập sessions và converted sessions**. Mỗi chiều dùng để **phân nhóm**; mọi tổng hợp phải quay về tử số/mẫu số. Khi cần driver tree cho GBV, dùng \(GBV=\sum_i converted_i\times ABV_i\), không tự lấy mean ABV không trọng số.

### 5.2. Cấu trúc trang đề xuất

| Cấp | Tên trang/khu vực | Câu hỏi | Nội dung |
| --- | --- | --- | --- |
| **L0** | Executive outcome | KPI tổng có vấn đề không? | CVR, sessions, conversions, GBV/revenue proxy, timestamp |
| **L1** | Contribution/diagnosis | Thay đổi nằm ở cơ cấu hay tỷ lệ trong nhóm? | Mix–within bridge, channel shares, comparison bars |
| **L2** | Segmentation | Cụ thể thị trường/sản phẩm/kênh nào? | Drill tree, pivot n/d/rates, rank by *impact* và sample |
| **L3** | Evidence & hypotheses | Số liệu nào chứng minh? Có thể do điều gì? | Source lineage, tracking/maturity, detailed cohorts, tests |
| **L4** | Decision follow-up | Ai làm gì, bằng chứng bổ sung nào? | Investigation owner, action candidates, experiment brief, date |

Cấp L3 không nhất thiết phải cho phép mở **dữ liệu cá nhân thô**. Nếu quy trình cần triage theo sự kiện, phải tuân thủ quyền truy cập và privacy. Một dashboard summary dành cho lãnh đạo **không nên lộ user identifiers** khi người xem chỉ cần KPI tổng.

### 5.3. “What changed?” khác “Why?” và “What to do?”

| Câu hỏi | Có thể trả lời từ dashboard này? | Bằng chứng cần thêm |
| --- | --- | --- |
| CVR tổng giảm bao nhiêu? | **Có**, từ aggregate | Dedupe, maturity, date comparison |
| Channel mix đổi ra sao? | **Có**, từ sessions composition | Source/UTM completeness |
| Bao nhiêu pp do *phân rã toán học* mix? | **Có**, sau chọn công thức | Same metric/grain across months |
| Vì sao mix sang Paid tăng? | **Chưa**, chỉ thấy trùng thời gian | Spend, bidding, campaign launches, channel rules |
| Đổi ngân sách sang Organic sẽ tăng booking? | **Chưa** | Incremental lift, auction, cost, supply constraint, experiment |
| Chất lượng Paid users kém do chiến dịch? | **Chưa** | Acquisition composition, cohort, experiments |
| Có cần sửa tracking? | **Chưa kết luận** | Event validation, pipeline/release timeline |
| Có nên cập nhật forecast? | **Có thể đề xuất kiểm tra** | Forecast bias, up-to-date factors, business goals |

**Một decomposition chính xác là lời giải thích số học của thay đổi KPI, không phải bằng chứng nhân quả.** Thứ bậc thông tin tốt đưa người đọc từ số học tới **danh sách giả thuyết cần xác nhận**, không tự động đổi nhãn “mô tả” thành “root cause đã chứng minh”.

## 6. Phân rã tổng: mix effect và within effect

### 6.1. Định nghĩa rates và weights tại cấp leaf

Với mỗi leaf \(i=(market,product,channel)\), kỳ \(t\in\{10,11\}\):

\[
\boxed{
w_{i,t}
=\frac{Sessions_{i,t}}{\sum_j Sessions_{j,t}},
\qquad
r_{i,t}
=\frac{ConvertedSessions_{i,t}}{Sessions_{i,t}}.
}
\]

Khi mọi leaf có sessions dương:

\[
\boxed{
R_t=\sum_i w_{i,t}r_{i,t}.
}
\]

Ta chọn **đối soát thứ tự: đổi mix trước với rate tháng 10, rồi đổi rate với mix tháng 11**:

\[
\boxed{
\Delta R=
\underbrace{\sum_i
(w_{i,11}-w_{i,10})r_{i,10}}_{\text{Mix effect}}
+
\underbrace{\sum_i
w_{i,11}(r_{i,11}-r_{i,10})}_{\text{Within effect}}.
}
\]

Đây là **đẳng thức đúng** theo lựa chọn tham chiếu, **không phải ước lượng causal effect**. Nếu đổi thứ tự hoặc dùng trung bình của các trọng số đầu/cuối (symmetric decomposition), phần gán mix/within có thể khác; tổng luôn phải ra \(\Delta R\).

### 6.2. Tám leaf được thiết kế tăng đúng +0,5 pp

Vì mọi leaf tăng \(0,005\) theo đơn vị tỷ lệ, nên:

\[
\boxed{
WithinEffect=
\sum_i w_{i,11}(0{,}005)
=0{,}005
=\boxed{+0{,}5000\text{ pp}}.
}
\]

Phần mix:

\[
\boxed{
MixEffect
=\boxed{-0{,}0096667}
=\boxed{-0{,}9667\text{ pp}}.
}
\]

Tổng:

\[
\boxed{
-0{,}9667+0{,}5000
=\boxed{-0{,}4667\text{ pp}}.
}
\]

Câu kết luận mô tả hợp lệ: “Với grain 8 leaf và cách chọn rate tháng 10 làm tham chiếu, phần thay đổi trọng số sessions đóng góp **−0,9667 pp**, còn thay đổi tỷ lệ bên trong các leaf đóng góp **+0,5000 pp**; tổng **−0,4667 pp**.”

**Đừng viết:** “Marketing trả tiền làm giảm CVR đúng 0,9667 pp.” Con số đó là một hiệu ứng **thay đổi cơ cấu quan sát được dưới chuẩn hóa toán học**, không là kết quả randomized experiment về marketing.

### 6.3. Counterfactual số học: giữ nguyên rate tháng 10, dùng mix tháng 11

Nếu giữ \(r_{i,10}\) nhưng thay \(w_{i,11}\):

\[
\boxed{
R_{\mathrm{counterfactual}}
=\sum_i w_{i,11}r_{i,10}
=\frac{368}{6000}
=\boxed{6{,}1333\%}.
}
\]

Tổng 6.000 sessions tháng 11 nếu chuyển đổi ở **rates tháng 10 theo từng leaf** sẽ tạo **368 converted sessions kỳ vọng**. Thực tế dữ liệu dựng có **398**, nên:

- Mix effect về counts: **426 →368 = −58**.
- Within effect về counts: **368 →398 = +30**.
- Thay đổi chung: **398−426=−28**.

Tất cả cùng một mẫu số 6.000 nên đổi sang pp chính xác. Với tập dữ liệu khác có tổng sessions thay đổi, **không** dùng công thức count bridge trên trực tiếp mà thiếu thêm phần **volume effect**. Khi đó phân tách số booking thay đổi cần giữ cả session volume, mix và rates.

### 6.4. Nếu chỉ phân rã ở cấp channel, kết quả gán thành phần sẽ khác

Với hai channel (mỗi channel đã tổng hợp market/product):

\[
\boxed{
Mix_{\mathrm{channel}}\approx
\boxed{-0{,}8039\text{ pp}},
\qquad
Within_{\mathrm{channel}}\approx
\boxed{+0{,}3373\text{ pp}}.
}
\]

Tổng vẫn **−0,4667 pp**. **Tại sao channel-within +0,3373 pp không bằng leaf-within +0,5000 pp?** Vì khi gộp theo channel, **cơ cấu market/product bên trong channel đã đổi**, nên việc “within channel” gồm cả biến đổi trọng số các leaf trong channel. Hai cách decomposition chọn **grain khác nhau**; đều đúng trong cùng công thức nhưng **không cộng mix của hai cấp** như hai nguồn độc lập.

**Biểu đồ diagnosis phải ghi rõ grain và reference convention**, ví dụ: “8 leaf market×product×channel, rates October reference; November weights.” Nếu không, người đọc có thể hiểu nhầm chênh các con số là lỗi dữ liệu.

### 6.5. Những trường hợp cần kiểm soát

- **Zero sessions trong một leaf:** rate không xác định, cần policy: chỉ tính nhóm xuất hiện cả hai kỳ, hoặc dùng decomposition cho entry/exit groups có giải thích, không tự đặt rate 0.
- **Mismatched taxonomy:** kênh mới/market bị đổi tên giữa hai tháng có thể tạo mix effect giả.
- **Late conversions:** cohort tháng 11 chưa đủ 7 ngày theo as-of sẽ làm rate tháng 11 thấp giả.
- **One session nhiều bookings:** nếu numerator là booking count thì CVR có thể hơn 100%; case dùng converted sessions nhị phân theo session.
- **Attribution leakage:** Paid vs Organic phải cùng quy tắc channel assignment, không gán một session vào cả hai.
- **Small n:** leaf sessions 200 có độ bất định khác 1800; dashboard phải hiển thị denominator và không kết luận mạnh trên nhóm nhỏ.
- **Mix vs causal:** tăng share Paid có thể do campaign targeting hay người dùng, không có bằng chứng rằng có thể chuyển share và giữ nguyên rates như trong counterfactual số học.
## 7. Thiết kế trực quan: ưu tiên kết luận, không ưu tiên số lượng biểu đồ

### 7.1. Tổ chức không gian đọc theo mức độ quan trọng

Một bố cục cho màn hình desktop:

~~~text
┌─────────────────────────────────────────────────────────────────┐
│ Dashboard: Chuyển đổi phiên đặt chỗ | Oct → Nov 2026 | UTC       │
│ Data as-of 15/12 | Quality: PASS | Filter scope: ALL            │
├─────────────────────────────────────────────────────────────────┤
│ KẾT QUẢ    CVR 6,63%   Δ −0,47 pp | Converted 398  Δ −28        │
│ TỔNG       Sessions 6.000 =     | Revenue proxy 74,04m VND      │
├─────────────────────────────────────────────────────────────────┤
│ TẠI SAO?   Mix effect −0,97 pp | Within +0,50 pp | Net −0,47 pp  │
│            [mix vs within bridge, reference Oct, 8 leaf cells]   │
├─────────────────────────────────────────────────────────────────┤
│ Ở ĐÂU?     Organic: 8,24→8,79%; Paid: 5,70→5,98%                │
│            Paid share: 45%→76,67%                               │
│            [side-by-side rates + traffic shares, n in labels]    │
├─────────────────────────────────────────────────────────────────┤
│ DRILL      Channel ▸ Market ▸ Product                            │
│            [sorted evidence table: sessions, converted, CVR]     │
├─────────────────────────────────────────────────────────────────┤
│ NEXT       Verify channel mapping + campaign/mix shift           │
│ ACTION     Owner, next data check, experiment brief, due date    │
└─────────────────────────────────────────────────────────────────┘
~~~

Đây là **bố cục khái niệm**, không phải một dashboard đã được render hoặc kết nối thật. Người dùng không phải cuộn tới cuối mới thấy điều gì thay đổi; nhưng nguyên nhân mô tả không được phóng to thành “đã xác nhận” nếu dữ liệu chưa đủ.

### 7.2. Mỗi loại biểu đồ trả lời một câu hỏi

| Câu hỏi | Hình phù hợp | Tránh |
| --- | --- | --- |
| KPI hiện tại và delta | Scorecard có thời kỳ/đơn vị/denominator | Con số đỏ không rõ so với gì |
| Xu hướng theo thời gian | Line chart với nhiều kỳ comparable | Line nối 2 điểm rồi suy trend dài hạn |
| So các kênh ở 2 kỳ | Dot/bar chart cùng trục, có n | Hai trục y đánh lừa thị giác |
| Cơ cấu sessions | 100% stacked bars, 2 kỳ | Pie chart có quá nhiều nhóm |
| Mix vs within | Bridge/waterfall có tổng đối soát | Vẽ phần trăm không cùng đơn vị |
| Drilldown đóng góp | Sorted table / horizontal bars | Treemap thiếu denominator/cỡ mẫu |
| Leaf evidence | Pivot có counts, rates, deltas và n | Heatmap tỷ lệ không có volumes |
| Độ tin cậy dữ liệu | Metadata / coverage flags | Dùng dấu tick xanh vô căn cứ |
| Trạng thái ngoại lệ | Banner cảnh báo rõ lý do | Chỉ đổi màu mà không có chữ |

**Một biểu đồ mỗi mục đích**. Không cần bốn KPI cards chỉ khác màu nhưng cùng đo conversion; mỗi biểu đồ phải giúp loại trừ hoặc xác nhận một giả thuyết.

### 7.3. Màu sắc phải có nghĩa và không mang tải thông tin duy nhất

- Dùng cùng bảng màu cho Organic/Paid ở mọi trang, **không đổi màu theo thứ tự sắp xếp**.
- Dùng neutral color cho nhóm mặc định; nhấn mạnh KPI giảm khi có **policy/threshold** được định nghĩa.
- Với màu đỏ/xanh, luôn hiển thị **dấu ±, giá trị và chữ** (“giảm”, “tăng”), hỗ trợ người mù màu.
- Các biểu đồ so sánh tỷ lệ nên có **cùng trục, mốc 0 hợp lý** (đặc biệt bar chart), trừ khi giải thích zoomed scale.
- Font dễ đọc; số không bị cắt; đơn vị **pp**, **%**, **triệu VND** cạnh giá trị.
- Hỗ trợ bàn phím, screen reader, focus order, filter labels; hover tooltip không là nơi duy nhất chứa tử số/mẫu số.

Không lấy **đỏ = xấu** với mọi metric: cancellation giảm có thể tốt; backlog giảm thường tốt; revenue tăng có thể chưa tốt nếu cost tăng mạnh. Cần semantic direction per metric.

### 7.4. Con số nào phải nằm trên biểu đồ, con số nào ở tooltip?

**Luôn thấy:** KPI đang xét, time window, delta, baseline, numerator/denominator (hoặc lối mở rất rõ), data freshness và cảnh báo chất lượng nghiêm trọng.

**Khi hover/drill:** source table, raw counts, weight, period metadata, rank, formula, sample size, quality details, links tới documentation.

**Trong trang evidence:** data test results, method version, attribution rule, release notes, missingness, cohort maturity, slice membership và owner.

Tránh việc “đơn vị triệu VND”, “conversion trong 7 ngày” hoặc “chưa khóa số” chỉ xuất hiện khi rê chuột, vì nhiều người xem qua PDF/screenshot hoặc điện thoại **không có hover**.

## 8. Tương tác: drill-down mà không đánh mất bối cảnh tổng

### 8.1. Filter scope và breadcrumb

Một thiết kế interactions:

~~~text
Top: Dashboard conversion Oct vs Nov | ALL markets/products/channels
  └─ Click Paid
      Breadcrumb: All traffic > Paid
      KPI recalculates using only Paid sessions and Paid conversions
      Diagnostic: breakdown by market inside Paid
         └─ Click TP.HCM
             Breadcrumb: All traffic > Paid > TP.HCM
             Table: Căn hộ and Phòng riêng leaves
                └─ Click Phòng riêng
                    Breadcrumb: All > Paid > TP.HCM > Phòng riêng
                    Evidence and source validation
~~~

**Quan trọng:** khi filter Paid, **CVR card phải thay đổi thành Paid CVR**, không giữ KPI 6,6333% của toàn nền tảng mà đặt bên cạnh Paid-only sessions. Nếu muốn giữ global comparator, tách nhãn rõ ràng: “Global benchmark” và “Selected segment”.

Đường drill có thể đổi thứ tự (market trước channel) nếu câu hỏi cần. Nhưng dashboard phải duy trì:

- **Mỗi filter được hiển thị** và có cách reset rõ.
- **Breadcrumb** ghi thứ tự/mức depth; tránh sự nhầm lẫn “đang xem toàn công ty”.
- **Scope summary** ở đầu trang (all/selected, time period, data as-of).
- Khi chọn nhóm có sessions=0 ở một kỳ, CVR là **N/A**, không gán 0%.
- Khi filter nhỏ khiến **sample không đủ**, có annotation cảnh báo, không mặc định tô màu “xấu”.
- Export/screenshot mang cùng filter metadata, phiên bản metric và timestamp.
- URL/share có thể mã hóa filter state (không chứa PII) nếu BI hỗ trợ, để người khác tái tạo.

### 8.2. Một click phải giữ hoặc định nghĩa lại “tổng”

Giả sử người dùng mở Paid / TP.HCM:

- Mẫu số tháng 10 = **600+900=1.500** sessions.
- Tử số tháng 10 = **36+36=72**.
- CVR tháng 10 = **4,8%**.
- Mẫu số tháng 11 = **1.000+1.800=2.800**.
- Tử số tháng 11 = **65+81=146**.
- CVR tháng 11 = **5,2143%**.

Cùng câu chuyện tổng giảm, nhưng **nhóm Paid / TP.HCM tăng CVR ≈0,4143 pp**. Đây là một **segment view** chứ không làm mất đi KPI toàn nền tảng; dashboard nên cho phép đối chiếu cả hai.

Không lấy trung bình 6,5% và 4,5% của hai leaf trong tháng 11 để ra 5,5%; đúng là:

\[
\boxed{
CVR_{\mathrm{Paid,HCM,Nov}}
=\frac{65+81}{1000+1800}
=\frac{146}{2800}
\approx\boxed{5{,}2143\%}.
}
\]

### 8.3. Sorting theo đóng góp thay vì chỉ theo tỷ lệ tăng/giảm

Khi user mở “Top segments”, nên có lựa chọn:

- **Sort by absolute Δ converted sessions**, phù hợp xem volume impact.
- **Sort by mix contribution (pp)**, phù hợp giải thích giảm KPI tổng.
- **Sort by within contribution (pp)**, phù hợp giải thích cải thiện tỷ lệ bên trong leaf.
- **Sort by CVR change (pp)**, nhưng phải hiển thị sessions/sample.
- **Sort by revenue proxy delta**, nếu có giá trị booking và scope thống nhất.

Ví dụ leaf TP.HCM / Phòng riêng / Paid có sessions **900→1.800**, CVR **4→4,5%**, converted **36→81**: Δconverted **+45**. Tuy nhiên tăng số conversions ở leaf này không chứng minh hiệu quả campaign tăng, vì **số sessions gấp đôi**; phần biến động tổng còn liên quan sụt Organic và thay đổi cơ cấu.

Tương tự, Hà Nội / Căn hộ / Organic có sessions **1.000→400**, CVR **10→10,5%** nhưng converted **100→42**, giảm **58**. Nếu chỉ sort **rate delta**, leaf này trông rất tốt; nếu chỉ sort **count delta**, trông xấu. Dashboard phải đưa được **cả tỷ lệ và quy mô** trong cùng context.

### 8.4. Không tạo “drill-down giả” trên các chiều không độc lập

Channel, market và product đều mô tả **cùng converted sessions**; nhấn vào market rồi product không tạo một nhóm mới nếu data facts đã được lặp qua join nhiều bảng. Muốn drill theo campaign, device, new/returning, cần **thực sự có grain hoặc mapping hợp lệ** tới session; không tự động nối một dimension 1:n rồi SUM sessions.

**Drill-through** có thể mở dữ liệu chứng cứ hoặc data catalog, nhưng không được lộ session IDs/user IDs nếu dashboard summary không cần quyền đó.

## 9. SQL minh họa: dựng đúng fact grain trước khi lên dashboard

SQL dưới đây **chỉ minh họa trên schema giả định kiểu PostgreSQL**, không phải query đã chạy trên kho dữ liệu. Các tên bảng là ví dụ học tập; trong hệ thống thật phải dùng nguồn và khóa canonical đã được data owner phê duyệt.

### 9.1. Từ raw sessions/bookings tới numerator và denominator không fanout

Giả định `qualified_sessions` đã **mỗi session đúng một row**, có `session_id`, `session_start_utc`, `market`, `product`, `channel`, `is_qualified`. `eligible_bookings` đã canonical mỗi booking một row, có `session_id`, `completed_at_utc`, `is_completed_within_policy`. Khi một session có nhiều booking hợp lệ, **converted session vẫn chỉ một**.

~~~sql
-- PostgreSQL minh họa. As-of +7 day maturity chốt ở 15/12.
WITH cohort_sessions AS (
    SELECT
        session_id,
        session_start_utc,
        DATE_TRUNC('month', session_start_utc)::date
            AS month_utc,
        market,
        product,
        channel
    FROM qualified_sessions
    WHERE is_qualified = TRUE
      AND session_start_utc >=
          TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND session_start_utc <
          TIMESTAMPTZ '2026-12-01 00:00:00+00'
),
session_outcomes AS (
    SELECT
        s.session_id,
        MAX(
            CASE
                WHEN b.is_completed_within_policy = TRUE
                 AND b.completed_at_utc >= s.session_start_utc
                 AND b.completed_at_utc <
                     s.session_start_utc + INTERVAL '7 days'
                THEN 1 ELSE 0
            END
        ) AS converted_session
    FROM cohort_sessions AS s
    LEFT JOIN eligible_bookings AS b
      ON s.session_id = b.session_id
    GROUP BY s.session_id
),
leaf_facts AS (
    SELECT
        s.month_utc,
        s.market,
        s.product,
        s.channel,
        COUNT(*) AS sessions,
        SUM(o.converted_session) AS converted_sessions
    FROM cohort_sessions AS s
    JOIN session_outcomes AS o
      ON s.session_id = o.session_id
    GROUP BY 1,2,3,4
)
SELECT
    month_utc, market, product, channel,
    sessions, converted_sessions,
    converted_sessions::numeric
      / NULLIF(sessions, 0) AS cvr
FROM leaf_facts
ORDER BY month_utc, market, product, channel;
~~~

**Trước khi tin query:** xác nhận `session_id` unique trên `qualified_sessions`, dữ liệu booking hợp lệ đã final theo as-of, mỗi session có **một** mapping channel/market/product và quy tắc *is_completed_within_policy* không vô tình lấy status mới nhất sau snapshot lịch sử. Query không thực hiện dedupe nguồn nếu đầu vào đã sai.

**Fanout nguy hiểm:** join session với nhiều booking rows rồi `COUNT(*)` sẽ phóng đại sessions; ở đây ta gom conversion **một row/session** trước khi tổng hợp.

### 9.2. Tính tỷ lệ nhóm bằng SUM numerator / SUM denominator

Nếu đã có bảng `dashboard_leaf_facts` đúng grain `month_utc×market×product×channel`, hãy tổng hợp counts rồi mới chia:

~~~sql
WITH monthly_by_channel AS (
    SELECT
        month_utc,
        channel,
        SUM(sessions) AS sessions,
        SUM(converted_sessions) AS converted_sessions
    FROM dashboard_leaf_facts
    WHERE month_utc IN (
        DATE '2026-10-01',
        DATE '2026-11-01'
    )
    GROUP BY month_utc, channel
)
SELECT
    month_utc,
    channel,
    sessions,
    converted_sessions,
    converted_sessions::numeric
        / NULLIF(sessions, 0) AS cvr
FROM monthly_by_channel
ORDER BY channel, month_utc;
~~~

**Đừng viết `AVG(cvr)` để tính tỷ lệ toàn kênh** khi mỗi leaf có sessions khác nhau. Nếu cần threshold chặn low-sample, phải báo bị loại bao nhiêu sessions/converted và tổng sau lọc có cùng scope hay không.

### 9.3. Các kiểm soát SQL phải có trước khi publish

- Unique key trên `month_utc×market×product×channel` ở bảng leaf.
- `0 ≤ converted_sessions ≤ sessions`, sessions >0 hoặc có zero-denominator policy.
- Tổng converted sessions theo market/product/channel cùng kỳ **khớp tổng global**.
- Maturity check: cohort tháng 11 đã qua 7 ngày observation window.
- Cùng một channel attribution version cả hai kỳ; không có “Unknown” biến mất khỏi tổng nếu nguồn thực có Unknown.
- Đối soát total sessions với tracking source, conversions với booking ledger (có giải thích chênh do attribution window/cancel).
- Cảnh báo nếu số sessions hoặc paid share nhảy mạnh do schema/release, không coi tự động là thay đổi hành vi.
- Data as-of và refresh timestamp ở vị trí dễ thấy; không publish tỷ lệ chưa đủ kỳ mà không ghi chú.

## 10. Thực hành Python: tái tạo dashboard từ leaf facts

Các ô Python dùng **Python 3, pandas, NumPy và matplotlib**, chạy nối tiếp trong một notebook. Code dùng **một tập data tự dựng**, không cần tải file, không kết nối hệ thống thật. Mỗi ô có assertions để người học kiểm tra sau khi chạy; **việc có assert trong bài không có nghĩa mã đã được thực thi**.

### Ô 1 — Khai báo mốc thời gian, dimensions và metric version

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

OCT = pd.Timestamp("2026-10-01", tz="UTC")
NOV = pd.Timestamp("2026-11-01", tz="UTC")
AS_OF = pd.Timestamp("2026-12-15T00:00:00Z")

MARKETS = ["Hà Nội", "TP.HCM"]
PRODUCTS = ["Căn hộ", "Phòng riêng"]
CHANNELS = ["Organic", "Paid"]
MONTHS = [OCT, NOV]

TAKE_RATE = 0.12
METRIC_VERSION = "session_cvr_7day_v1"
SOURCE_VERSION = "synthetic_tracking_v1"

assert AS_OF > NOV
assert MONTHS == [OCT, NOV]
assert len(MARKETS) * len(PRODUCTS) * len(CHANNELS) == 8
assert 0 < TAKE_RATE < 1

print(METRIC_VERSION, SOURCE_VERSION, AS_OF)
~~~

Định nghĩa tháng **UTC** và conversion 7 ngày cần hiện trong dashboard data dictionary; không so trực tiếp với một dashboard khác dùng tháng địa phương hoặc booking-date attribution.

### Ô 2 — Tạo tám leaf segments qua hai tháng

~~~python
# Market, product, channel,
# Oct sessions, Oct converted,
# Nov sessions, Nov converted, ABV (million VND).
leaf_specs = [
    ("Hà Nội","Căn hộ","Organic",
     1000,100,400,42,2.4),
    ("Hà Nội","Căn hộ","Paid",
     500,40,600,51,2.4),
    ("Hà Nội","Phòng riêng","Organic",
     800,64,400,34,0.9),
    ("Hà Nội","Phòng riêng","Paid",
     700,42,1200,78,0.9),
    ("TP.HCM","Căn hộ","Organic",
     900,72,400,34,2.2),
    ("TP.HCM","Căn hộ","Paid",
     600,36,1000,65,2.2),
    ("TP.HCM","Phòng riêng","Organic",
     600,36,200,13,0.8),
    ("TP.HCM","Phòng riêng","Paid",
     900,36,1800,81,0.8),
]

records = []
for (
    market,product,channel,
    sessions_oct,converted_oct,
    sessions_nov,converted_nov,abv_m
) in leaf_specs:
    records.append({
        "month_utc":OCT,
        "market":market,"product":product,
        "channel":channel,
        "sessions":sessions_oct,
        "converted_sessions":converted_oct,
        "abv_m":abv_m,
    })
    records.append({
        "month_utc":NOV,
        "market":market,"product":product,
        "channel":channel,
        "sessions":sessions_nov,
        "converted_sessions":converted_nov,
        "abv_m":abv_m,
    })

facts = pd.DataFrame(records)
facts["source_version"] = SOURCE_VERSION
facts["snapshot_as_of_utc"] = AS_OF
facts["gbv_m"] = (
    facts["converted_sessions"]*facts["abv_m"]
)
facts["revenue_proxy_m"] = (
    facts["gbv_m"]*TAKE_RATE
)

assert len(facts) == 16
assert facts.groupby("month_utc").size().tolist() == [8,8]
assert facts["abv_m"].gt(0).all()
print(facts.head(10).to_string(index=False))
~~~

**ABV giả định** cố định cho mỗi market×product ở hai tháng, cùng ở Organic và Paid trong market×product; điều này giúp minh họa GBV. Trong dữ liệu thật phải tính ABV từ ledger và phân biệt **net booking value** với **session-conversion count**.

### Ô 3 — QA grain, maturity và điều kiện numerator

~~~python
LEAF_KEY = [
    "month_utc","market","product","channel"
]

assert not facts.duplicated(LEAF_KEY).any()
assert facts["sessions"].gt(0).all()
assert facts["converted_sessions"].ge(0).all()
assert facts["converted_sessions"].le(
    facts["sessions"]
).all()
assert facts["sessions"].apply(
    lambda x: float(x).is_integer()
).all()
assert facts["converted_sessions"].apply(
    lambda x: float(x).is_integer()
).all()
assert set(facts["market"]) == set(MARKETS)
assert set(facts["product"]) == set(PRODUCTS)
assert set(facts["channel"]) == set(CHANNELS)
assert facts["source_version"].nunique() == 1
assert facts[
    "snapshot_as_of_utc"
].eq(AS_OF).all()

# Conservative cohort maturity cutoff:
# start of the next month + 7 full days <= as-of.
matured_at = (
    facts["month_utc"]
    + pd.offsets.MonthBegin(1)
    + pd.Timedelta(days=7)
)
assert matured_at.le(AS_OF).all()
assert facts["month_utc"].nunique() == 2

print("Grain, numerator and maturity checks: PASS")
~~~

Ở source thực, một session ngày 30/11 có thể ghi booking vào 07/12; đối soát cuối 15/12 là đủ theo cửa sổ 7 ngày. Nhưng cancellation/fraud/settlement có thể có **longer latency**; nếu target thực cần chốt sau 30 ngày thì maturity ở đây **không đủ**. Data contract quyết định, không phải ô test mặc định.

### Ô 4 — Hàm tổng hợp: SUM counts trước khi chia tỷ lệ

~~~python
def aggregate_metrics(frame, dimensions):
    if not dimensions:
        raise ValueError(
            "Pass at least month_utc as dimension"
        )
    group = (
        frame.groupby(
            dimensions,
            dropna=False,
            observed=True,
        )
        .agg(
            sessions=("sessions","sum"),
            converted_sessions=(
                "converted_sessions","sum"
            ),
            gbv_m=("gbv_m","sum"),
            revenue_proxy_m=(
                "revenue_proxy_m","sum"
            ),
        )
        .reset_index()
    )
    denominator = group[
        "sessions"
    ].replace(0,np.nan)
    group["cvr"] = (
        group["converted_sessions"]
        / denominator
    )
    return group

summary = aggregate_metrics(
    facts,["month_utc"]
).sort_values("month_utc")

assert len(summary) == 2
np.testing.assert_array_equal(
    summary["sessions"],[6000,6000]
)
np.testing.assert_array_equal(
    summary["converted_sessions"],[426,398]
)
np.testing.assert_allclose(
    summary["cvr"],[0.071,398/6000]
)
np.testing.assert_allclose(
    summary["gbv_m"],[726.6,617.0]
)
np.testing.assert_allclose(
    summary["revenue_proxy_m"],
    [87.192,74.04]
)

delta_pp = (
    summary["cvr"].iloc[1]
    -summary["cvr"].iloc[0]
)*100
relative_change = (
    summary["cvr"].iloc[1]
    /summary["cvr"].iloc[0]
)-1
assert np.isclose(
    delta_pp,-0.4666666666666667
)
assert np.isclose(
    relative_change,-0.0657276995305164
)
print(summary.round(6).to_string(index=False))
print({"delta_pp":delta_pp,
       "relative_change":relative_change})
~~~

Đây là **source of truth ở tầng tổng**. Các dashboard cards, breakdowns, charts và annotations phải lấy dữ liệu từ cùng cơ chế tổng hợp, không tự viết 4 công thức khác nhau dễ lệch denominator.

### Ô 5 — Breakdown theo kênh, gồm tỷ trọng sessions

~~~python
by_channel = aggregate_metrics(
    facts,["month_utc","channel"]
)
by_channel = by_channel.merge(
    summary[["month_utc","sessions"]].rename(
        columns={"sessions":"all_sessions"}
    ),
    on="month_utc",
    how="left",
    validate="many_to_one",
)
by_channel["session_share"] = (
    by_channel["sessions"]
    /by_channel["all_sessions"]
)

channel_wide = (
    by_channel.pivot(
        index="channel",
        columns="month_utc",
        values=["sessions","converted_sessions",
                "cvr","session_share"],
    )
    .reindex(index=CHANNELS)
)
assert len(by_channel) == 4
assert by_channel.groupby("month_utc")[
    "session_share"
].sum().round(12).eq(1.0).all()
assert np.isclose(
    channel_wide.loc["Organic",("cvr",OCT)],
    272/3300
)
assert np.isclose(
    channel_wide.loc["Organic",("cvr",NOV)],
    123/1400
)
assert np.isclose(
    channel_wide.loc["Paid",("cvr",OCT)],
    154/2700
)
assert np.isclose(
    channel_wide.loc["Paid",("cvr",NOV)],
    275/4600
)
assert np.isclose(
    channel_wide.loc["Paid",("session_share",OCT)],
    0.45
)
assert np.isclose(
    channel_wide.loc["Paid",("session_share",NOV)],
    4600/6000
)
assert all(
    channel_wide.loc[ch,("cvr",NOV)]
    > channel_wide.loc[ch,("cvr",OCT)]
    for ch in CHANNELS
)

print(channel_wide.round(5).to_string())
~~~

Đây là **cấp diagnosis quan trọng đầu tiên**: hai kênh đều tăng CVR trong khi tổng giảm; dashboard không được kết luận nguyên nhân từ màu đỏ duy nhất trên KPI card.

### Ô 6 — Market breakdown: một cách cắt khác của cùng sessions

~~~python
by_market = aggregate_metrics(
    facts,["month_utc","market"]
)
market_wide = by_market.pivot(
    index="market",columns="month_utc",
    values=["sessions","converted_sessions","cvr"]
).reindex(index=MARKETS)

np.testing.assert_array_equal(
    market_wide[("sessions",OCT)].to_numpy(),
    [3000,3000],
)
np.testing.assert_array_equal(
    market_wide[("sessions",NOV)].to_numpy(),
    [2600,3400],
)
np.testing.assert_array_equal(
    market_wide[("converted_sessions",OCT)].to_numpy(),
    [246,180],
)
np.testing.assert_array_equal(
    market_wide[("converted_sessions",NOV)].to_numpy(),
    [205,193],
)
np.testing.assert_allclose(
    market_wide[("cvr",NOV)].to_numpy(),
    [205/2600,193/3400],
)
print(market_wide.round(5).to_string())
~~~

Hai market CVR tổng của từng market đều giảm dù **từng leaf tăng 0,5 pp**. Khi mở market view, hỏi ngay **mix của channel và product bên trong market có thay đổi không?**; đừng ghi mỗi market “conversion kém” nếu chưa đọc mức chi tiết.

### Ô 7 — Product breakdown và doanh thu proxy

~~~python
by_product = aggregate_metrics(
    facts,["month_utc","product"]
)
product_wide = by_product.pivot(
    index="product",columns="month_utc",
    values=[
        "sessions","converted_sessions",
        "cvr","gbv_m","revenue_proxy_m",
    ]
).reindex(index=PRODUCTS)

np.testing.assert_array_equal(
    product_wide[("sessions",OCT)].to_numpy(),
    [3000,3000],
)
np.testing.assert_array_equal(
    product_wide[("sessions",NOV)].to_numpy(),
    [2400,3600],
)
np.testing.assert_array_equal(
    product_wide[
        ("converted_sessions",OCT)
    ].to_numpy(),[248,178]
)
np.testing.assert_array_equal(
    product_wide[
        ("converted_sessions",NOV)
    ].to_numpy(),[192,206]
)
np.testing.assert_allclose(
    product_wide[("cvr",NOV)].to_numpy(),
    [192/2400,206/3600],
)
assert np.isclose(
    product_wide[
        ("revenue_proxy_m",NOV)
    ].sum(),74.04
)

print(product_wide.round(5).to_string())
~~~

Khi chọn trục **Product**, tỷ lệ cần được tính trên sessions của **đúng product trong cùng tháng**. Revenue proxy dùng **SUM GBV×take rate** chứ không nhân tổng converted sessions với một ABV trung bình không trọng số.

### Ô 8 — Leaf evidence: tất cả tám nhóm đều cải thiện CVR

~~~python
leaf_dimensions = [
    "market","product","channel"
]
leaf_metrics = aggregate_metrics(
    facts,["month_utc"]+leaf_dimensions
)

leaf_wide = leaf_metrics.pivot(
    index=leaf_dimensions,
    columns="month_utc",
    values=[
        "sessions","converted_sessions","cvr",
    ],
)
leaf_wide[("delta_cvr_pp","")] = (
    leaf_wide[("cvr",NOV)]
    -leaf_wide[("cvr",OCT)]
)*100
leaf_wide[("delta_converted_sessions","")] = (
    leaf_wide[("converted_sessions",NOV)]
    -leaf_wide[("converted_sessions",OCT)]
)
leaf_wide = leaf_wide.sort_index()

assert len(leaf_wide) == 8
np.testing.assert_allclose(
    leaf_wide[("delta_cvr_pp","")].to_numpy(),
    np.repeat(0.5,8),
    atol=1e-10,
)
assert np.isclose(
    leaf_wide[("delta_converted_sessions","")].sum(),
    -28
)
assert np.isclose(
    leaf_wide[("sessions",OCT)].sum(),6000
)
assert np.isclose(
    leaf_wide[("sessions",NOV)].sum(),6000
)

print(leaf_wide.round(5).to_string())
~~~

Ở cấp **leaf market×product×channel**, mọi nhóm tăng đúng **+0,5 pp**. Một dashboard chỉ dừng ở market hoặc product có thể cho ấn tượng “mọi nơi đều giảm”; nhưng dưới cùng là các phân đoạn **cải thiện riêng** trong khi weights dịch chuyển.
### Ô 9 — Phân rã mix–within tại tám leaf, dùng tỷ lệ tháng 10 làm tham chiếu

~~~python
def paired_rates(aggregated, dimensions):
    """Pair October/November at the SAME grouping level."""
    cols = dimensions + [
        "month_utc","sessions",
        "converted_sessions","cvr",
    ]
    oct_rows = (
        aggregated.loc[
            aggregated["month_utc"].eq(OCT),cols
        ]
        .drop(columns="month_utc")
        .rename(columns={
            "sessions":"s0",
            "converted_sessions":"c0",
            "cvr":"r0",
        })
    )
    nov_rows = (
        aggregated.loc[
            aggregated["month_utc"].eq(NOV),cols
        ]
        .drop(columns="month_utc")
        .rename(columns={
            "sessions":"s1",
            "converted_sessions":"c1",
            "cvr":"r1",
        })
    )
    paired = oct_rows.merge(
        nov_rows,
        on=dimensions,
        how="outer",
        validate="one_to_one",
        indicator=True,
    )
    if not paired["_merge"].eq("both").all():
        raise ValueError(
            "New/retired segments need a separate policy"
        )
    if paired[["s0","s1"]].le(0).any().any():
        raise ValueError(
            "Zero denominator: define entry/exit treatment"
        )
    s0_total = paired["s0"].sum()
    s1_total = paired["s1"].sum()
    paired["w0"] = paired["s0"]/s0_total
    paired["w1"] = paired["s1"]/s1_total
    paired["mix_effect_rate"] = (
        (paired["w1"]-paired["w0"])*paired["r0"]
    )
    paired["within_effect_rate"] = (
        paired["w1"]*(paired["r1"]-paired["r0"])
    )
    paired["total_effect_rate"] = (
        paired["mix_effect_rate"]
        +paired["within_effect_rate"]
    )
    return paired.drop(columns="_merge")

leaf_bridge = paired_rates(
    leaf_metrics,leaf_dimensions
)

leaf_mix_rate = leaf_bridge[
    "mix_effect_rate"
].sum()
leaf_within_rate = leaf_bridge[
    "within_effect_rate"
].sum()
observed_delta_rate = (
    summary["cvr"].iloc[1]
    -summary["cvr"].iloc[0]
)

assert len(leaf_bridge) == 8
assert np.isclose(
    leaf_bridge["w0"].sum(),1.0
)
assert np.isclose(
    leaf_bridge["w1"].sum(),1.0
)
assert np.isclose(leaf_mix_rate,-58/6000)
assert np.isclose(leaf_within_rate,30/6000)
assert np.isclose(
    leaf_mix_rate+leaf_within_rate,
    observed_delta_rate,
)
np.testing.assert_allclose(
    leaf_bridge["r1"]-leaf_bridge["r0"],
    np.repeat(0.005,8),
)

print({
    "mix_pp":100*leaf_mix_rate,
    "within_pp":100*leaf_within_rate,
    "total_pp":100*observed_delta_rate,
})
~~~

**Đây là một đẳng thức toán học theo quy ước “mix trước, rate sau”**, không phải causal effect. Nếu người đọc chọn thứ tự thay đổi rates trước rồi mix sau, từng phần có thể đổi nhưng tổng phải vẫn bằng delta tổng.

### Ô 10 — Phân rã ở cấp channel, không cộng chéo với leaf

~~~python
channel_bridge = paired_rates(
    by_channel,["channel"]
)
channel_mix_rate = channel_bridge[
    "mix_effect_rate"
].sum()
channel_within_rate = channel_bridge[
    "within_effect_rate"
].sum()

assert len(channel_bridge) == 2
assert np.isclose(
    channel_mix_rate,
    -0.008039281705948371,
    atol=1e-12,
)
assert np.isclose(
    channel_within_rate,
    0.0033726150392817053,
    atol=1e-12,
)
assert np.isclose(
    channel_mix_rate+channel_within_rate,
    observed_delta_rate,
)
assert not np.isclose(
    channel_within_rate,leaf_within_rate
)

print({
    "channel_mix_pp":100*channel_mix_rate,
    "channel_within_pp":100*channel_within_rate,
    "leaf_mix_pp":100*leaf_mix_rate,
    "leaf_within_pp":100*leaf_within_rate,
})
~~~

Không cộng channel mix **−0,8039 pp** vào leaf mix **−0,9667 pp**: chúng là **hai phép phân rã của cùng thay đổi −0,4667 pp** ở hai levels khác nhau. Channel-within **+0,3373 pp** cũng gồm biến động cơ cấu thị trường/sản phẩm **bên trong** từng channel.

### Ô 11 — Counterfactual bridge tính theo converted sessions

~~~python
oct_converted = float(
    summary.loc[
        summary["month_utc"].eq(OCT),
        "converted_sessions",
    ].iloc[0]
)
nov_converted = float(
    summary.loc[
        summary["month_utc"].eq(NOV),
        "converted_sessions",
    ].iloc[0]
)
nov_sessions = float(
    summary.loc[
        summary["month_utc"].eq(NOV),
        "sessions",
    ].iloc[0]
)
oct_sessions = float(
    summary.loc[
        summary["month_utc"].eq(OCT),
        "sessions",
    ].iloc[0]
)

counterfactual_nov_with_oct_leaf_rates = (
    leaf_bridge["s1"]*leaf_bridge["r0"]
).sum()
mix_impact_sessions = (
    counterfactual_nov_with_oct_leaf_rates
    -oct_converted
)
within_impact_sessions = (
    nov_converted
    -counterfactual_nov_with_oct_leaf_rates
)

assert oct_sessions == nov_sessions == 6000
assert np.isclose(
    counterfactual_nov_with_oct_leaf_rates,
    368.0,
)
assert np.isclose(mix_impact_sessions,-58.0)
assert np.isclose(within_impact_sessions,30.0)
assert np.isclose(
    mix_impact_sessions+within_impact_sessions,
    nov_converted-oct_converted
)
assert np.isclose(
    mix_impact_sessions/nov_sessions,
    leaf_mix_rate
)
assert np.isclose(
    within_impact_sessions/nov_sessions,
    leaf_within_rate
)

count_bridge = pd.DataFrame([
    {"stage":"Oct observed",
     "converted_sessions":oct_converted},
    {"stage":"Nov mix with Oct leaf rates",
     "converted_sessions":
         counterfactual_nov_with_oct_leaf_rates},
    {"stage":"Nov observed",
     "converted_sessions":nov_converted},
])
print(count_bridge.to_string(index=False))
~~~

Khi **tổng sessions bằng nhau** ở hai tháng, count bridge **426→368→398** tương đương rate bridge **7,10%→6,1333%→6,6333%**. Nếu sessions khác nhau, thay đổi số converted sessions còn có **volume effect**; đừng áp count bridge này rồi gọi toàn bộ chênh là mix/within.

### Ô 12 — Sai lầm nguy hiểm: trung bình không trọng số của CVR leaf

~~~python
unweighted_leaf_mean = (
    leaf_metrics.groupby("month_utc")[
        "cvr"
    ].mean().reindex(MONTHS)
)
correct_weighted = (
    summary.set_index("month_utc")[
        "cvr"
    ].reindex(MONTHS)
)

np.testing.assert_allclose(
    unweighted_leaf_mean.to_numpy(),
    [0.07,0.075],
)
np.testing.assert_allclose(
    correct_weighted.to_numpy(),
    [0.071,398/6000],
)

wrong_delta_pp = (
    unweighted_leaf_mean.loc[NOV]
    -unweighted_leaf_mean.loc[OCT]
)*100
right_delta_pp = (
    correct_weighted.loc[NOV]
    -correct_weighted.loc[OCT]
)*100

assert np.isclose(wrong_delta_pp,+0.5)
assert np.isclose(right_delta_pp,-28/60)
assert wrong_delta_pp > 0
assert right_delta_pp < 0

print(pd.DataFrame({
    "unweighted_leaf_mean_WRONG":
        unweighted_leaf_mean,
    "correct_sum_numerator_over_denominator":
        correct_weighted,
}).round(6).to_string())
~~~

Nếu lấy **AVG(CVR của tám leaf)**, kết luận **tăng 7,0%→7,5% (+0,5 pp)**; đúng **SUM converted / SUM sessions** lại cho **giảm 7,1%→6,6333% (−0,4667 pp)**. Đây là lý do dashboard phải sở hữu **semantic metric layer** và không cho các biểu đồ tùy tiện lấy trung bình một tỷ lệ đã aggregate.

### Ô 13 — Rank leaf evidence theo mix contribution và size

~~~python
leaf_evidence = leaf_bridge.copy()
leaf_evidence["mix_pp"] = (
    100*leaf_evidence["mix_effect_rate"]
)
leaf_evidence["within_pp"] = (
    100*leaf_evidence["within_effect_rate"]
)
leaf_evidence["delta_converted"] = (
    leaf_evidence["c1"]-leaf_evidence["c0"]
)
leaf_evidence["delta_cvr_pp"] = (
    100*(leaf_evidence["r1"]-leaf_evidence["r0"])
)
leaf_evidence["session_share_oct"] = (
    100*leaf_evidence["w0"]
)
leaf_evidence["session_share_nov"] = (
    100*leaf_evidence["w1"]
)
ranked_by_mix = leaf_evidence.sort_values(
    ["mix_pp","market","product","channel"],
    ascending=[True,True,True,True],
)

assert len(ranked_by_mix) == 8
assert np.isclose(
    leaf_evidence["mix_pp"].sum(),
    -0.9666666666666667
)
assert np.isclose(
    leaf_evidence["within_pp"].sum(),+0.5
)
assert np.isclose(
    leaf_evidence["delta_converted"].sum(),-28
)

hn_apt_org = leaf_evidence.loc[
    leaf_evidence["market"].eq("Hà Nội")
    &leaf_evidence["product"].eq("Căn hộ")
    &leaf_evidence["channel"].eq("Organic")
].iloc[0]
assert np.isclose(hn_apt_org["mix_pp"],-1.0)
assert np.isclose(
    hn_apt_org["delta_converted"],-58
)
print(ranked_by_mix[[
    "market","product","channel",
    "s0","s1","c0","c1",
    "delta_cvr_pp","delta_converted",
    "mix_pp","within_pp",
]].round(4).to_string(index=False))
~~~

Rank theo **mix contribution** giúp giải thích điểm phần trăm KPI tổng, rank theo **delta converted** cho biết ảnh hưởng count, rank theo **CVR delta** cho biết rate của phân khúc. **Không thay một loại ranking bằng loại khác** mà không ghi lý do.

### Ô 14 — Hàm mô phỏng filter/drill-down giữ đúng numerator và denominator

~~~python
def dashboard_scope(
    source,market=None,product=None,channel=None
):
    selected = source.copy()
    active_filters = {}
    for dimension,value in [
        ("market",market),
        ("product",product),
        ("channel",channel),
    ]:
        if value is not None:
            selected = selected.loc[
                selected[dimension].eq(value)
            ]
            active_filters[dimension] = value
    if selected.empty:
        raise ValueError(
            "No rows under selected dashboard scope"
        )
    scoped_summary = aggregate_metrics(
        selected,["month_utc"]
    ).sort_values("month_utc")
    if len(scoped_summary) != 2:
        raise ValueError(
            "Comparison requires both months in scope"
        )
    return scoped_summary,active_filters

global_view,global_filters = dashboard_scope(facts)
paid_hcm_view,paid_hcm_filters = dashboard_scope(
    facts,market="TP.HCM",channel="Paid",
)

assert global_filters == {}
assert paid_hcm_filters == {
    "market":"TP.HCM","channel":"Paid"
}
np.testing.assert_array_equal(
    paid_hcm_view["sessions"],[1500,2800]
)
np.testing.assert_array_equal(
    paid_hcm_view[
        "converted_sessions"
    ],[72,146]
)
np.testing.assert_allclose(
    paid_hcm_view["cvr"],
    [72/1500,146/2800],
)
assert np.isclose(
    global_view["cvr"].iloc[1],
    398/6000
)
assert not np.isclose(
    paid_hcm_view["cvr"].iloc[1],
    global_view["cvr"].iloc[1]
)

print("GLOBAL:",global_view.round(5).to_string(index=False))
print("SELECTED FILTERS:",paid_hcm_filters)
print("PAID HCM:",paid_hcm_view.round(5).to_string(index=False))
~~~

Sau khi drill, card KPI **cũng phải áp filter**. Nếu dashboard muốn hiển thị cả global benchmark, phải **đặt nhãn riêng**, không âm thầm dùng numerator của scope này với denominator scope khác.

### Ô 15 — QA reconciliation cho mọi cấp trước khi hiển thị

~~~python
def validate_rollup(frame, dimensions):
    roll = aggregate_metrics(
        frame,dimensions
    )
    total = aggregate_metrics(
        frame,["month_utc"]
    ).set_index("month_utc")
    test = (
        roll.groupby("month_utc")
        .agg(
            sessions=("sessions","sum"),
            converted_sessions=(
                "converted_sessions","sum"
            ),
            gbv_m=("gbv_m","sum"),
            revenue_proxy_m=(
                "revenue_proxy_m","sum"
            ),
        )
        .reindex(MONTHS)
    )
    np.testing.assert_allclose(
        test.to_numpy(),
        total.loc[MONTHS,[
            "sessions","converted_sessions",
            "gbv_m","revenue_proxy_m"
        ]].to_numpy(),
        atol=1e-9,
    )
    return test

rollup_checks = {
    "channel":validate_rollup(
        facts,["month_utc","channel"]
    ),
    "market":validate_rollup(
        facts,["month_utc","market"]
    ),
    "product":validate_rollup(
        facts,["month_utc","product"]
    ),
    "all_leaf":validate_rollup(
        facts,["month_utc"]+leaf_dimensions
    ),
}
assert len(rollup_checks) == 4
for name,audit in rollup_checks.items():
    assert len(audit) == 2
    assert audit["sessions"].tolist() == [
        6000,6000
    ]
    assert audit[
        "converted_sessions"
    ].tolist() == [426,398]

print("Four independent rollup views reconcile to global.")
~~~

Nếu một hierarchy rollup không khớp global, **đừng publish “chẩn đoán” của hierarchy đó** dù card KPI có vẻ đúng. Kiểm tra missing/Unknown category, dimension mapping 1:n, duplicate sessions, filter mismatch và backfill.

### Ô 16 — Biểu đồ nhỏ cho channel rates có cỡ mẫu đi kèm

~~~python
channel_chart = (
    by_channel.sort_values(
        ["month_utc","channel"]
    )
)
plot_x = np.arange(len(CHANNELS))
bar_width = 0.38

fig,ax = plt.subplots(figsize=(8,4))
for j,month in enumerate(MONTHS):
    subset = (
        channel_chart.loc[
            channel_chart["month_utc"].eq(month)
        ]
        .set_index("channel")
        .reindex(CHANNELS)
    )
    xpos = (
        plot_x + (j-0.5)*bar_width
    )
    bars = ax.bar(
        xpos,
        100*subset["cvr"].to_numpy(),
        width=bar_width,
        label=month.strftime("%Y-%m"),
    )
    for bar,n in zip(
        bars,subset["sessions"].to_numpy()
    ):
        ax.annotate(
            f"n={int(n):,}",
            (bar.get_x()+bar.get_width()/2,
             bar.get_height()),
            xytext=(0,4),
            textcoords="offset points",
            ha="center",fontsize=8,
        )

ax.set_xticks(plot_x)
ax.set_xticklabels(CHANNELS)
ax.set_ylim(0,11)
ax.set(
    title="CVR theo kênh, Oct–Nov 2026 (7-day session cohort)",
    ylabel="CVR (%)",
    xlabel="Attribution channel",
)
ax.legend()
plt.tight_layout()
plt.show()

assert len(CHANNELS) == 2
assert channel_wide.loc[
    "Paid",("session_share",NOV)
] > channel_wide.loc[
    "Paid",("session_share",OCT)
]
~~~

Biểu đồ không cần tô màu “đỏ/đổ lỗi” cho Paid. **Cả hai CVR tăng**, còn channel share đổi; cần hình **traffic mix** ở tầng chẩn đoán kế tiếp. Với chỉ **hai tháng**, không suy “xu hướng dài hạn” từ một đoạn nối hai điểm.

### Ô 17 — Bridge chart biểu diễn phần đóng góp vào thay đổi CVR tổng

~~~python
rate_oct_pp = float(
    summary.loc[
        summary["month_utc"].eq(OCT),"cvr"
    ].iloc[0]*100
)
mix_pp = float(leaf_mix_rate*100)
within_pp = float(leaf_within_rate*100)
rate_nov_pp = float(
    summary.loc[
        summary["month_utc"].eq(NOV),"cvr"
    ].iloc[0]*100
)

stages = [
    "Oct observed",
    "Mix (8 leaves)",
    "Within (8 leaves)",
    "Nov observed",
]
heights = [
    rate_oct_pp,
    mix_pp,
    within_pp,
    rate_nov_pp,
]
bottoms = [
    0,
    rate_oct_pp,
    rate_oct_pp+mix_pp,
    0,
]

fig,ax = plt.subplots(figsize=(9,4))
rects = ax.bar(
    stages,heights,bottom=bottoms,
)
for label,bottom,height in zip(
    stages,bottoms,heights
):
    position = (
        bottom+height/2
        if height >= 0
        else bottom+height/2
    )
    ax.text(
        label,position,
        f"{height:+.3f} pp" if label in stages[1:3]
        else f"{height:.3f}%",
        ha="center",va="center",fontsize=9,
    )
ax.set(
    title="Shift–share: October rates reference, November weights",
    ylabel="Conversion rate (%) / component (pp)",
)
ax.set_ylim(0,9)
plt.tight_layout()
plt.show()

assert np.isclose(
    rate_oct_pp+mix_pp+within_pp,
    rate_nov_pp,
)
assert np.isclose(
    rate_nov_pp-rate_oct_pp,
    -0.4666666666666667,
)
~~~

Bridge ghi rõ **đơn vị**: điểm đầu/cuối là **CVR %**, hai bước giữa là **điểm phần trăm**. Khi làm dashboard BI thật, cần tooltip nêu **reference convention**, data as-of và cấp leaf; nếu không, biểu đồ waterfall dễ trông có vẻ nhân quả mạnh hơn những gì dữ liệu cho phép.

### Ô 18 — Dashboard handoff với kết quả, scope và caveats

~~~python
handoff = pd.DataFrame([{
    "dashboard_name":
        "Conversion overview to evidence",
    "module":"DATA_ANALYTICS",
    "metric_version":METRIC_VERSION,
    "source_version":SOURCE_VERSION,
    "snapshot_as_of_utc":str(AS_OF),
    "oct_cohort_month":str(OCT),
    "nov_cohort_month":str(NOV),
    "attribution_window_days":7,
    "conversion_unit":"converted session",
    "n_leaf_cells_per_month":8,
    "n_fact_rows":len(facts),
    "n_canonical_sessions_oct":int(
        summary.loc[
            summary["month_utc"].eq(OCT),
            "sessions",
        ].iloc[0]
    ),
    "n_canonical_sessions_nov":int(
        summary.loc[
            summary["month_utc"].eq(NOV),
            "sessions",
        ].iloc[0]
    ),
    "n_converted_oct":int(oct_converted),
    "n_converted_nov":int(nov_converted),
    "cvr_oct":float(correct_weighted.loc[OCT]),
    "cvr_nov":float(correct_weighted.loc[NOV]),
    "cvr_delta_pp":float(delta_pp),
    "cvr_relative_delta":float(relative_change),
    "gbv_oct_m":float(summary["gbv_m"].iloc[0]),
    "gbv_nov_m":float(summary["gbv_m"].iloc[1]),
    "revenue_proxy_oct_m":float(
        summary["revenue_proxy_m"].iloc[0]
    ),
    "revenue_proxy_nov_m":float(
        summary["revenue_proxy_m"].iloc[1]
    ),
    "organic_cvr_oct":float(
        channel_wide.loc["Organic",("cvr",OCT)]
    ),
    "organic_cvr_nov":float(
        channel_wide.loc["Organic",("cvr",NOV)]
    ),
    "paid_cvr_oct":float(
        channel_wide.loc["Paid",("cvr",OCT)]
    ),
    "paid_cvr_nov":float(
        channel_wide.loc["Paid",("cvr",NOV)]
    ),
    "paid_session_share_oct":float(
        channel_wide.loc[
            "Paid",("session_share",OCT)
        ]
    ),
    "paid_session_share_nov":float(
        channel_wide.loc[
            "Paid",("session_share",NOV)
        ]
    ),
    "leaf_mix_effect_pp":float(100*leaf_mix_rate),
    "leaf_within_effect_pp":float(
        100*leaf_within_rate
    ),
    "channel_mix_effect_pp":float(
        100*channel_mix_rate
    ),
    "channel_within_effect_pp":float(
        100*channel_within_rate
    ),
    "counterfactual_nov_conversions":float(
        counterfactual_nov_with_oct_leaf_rates
    ),
    "unweighted_mean_is_invalid":True,
    "data_quality_status":"PASS for synthetic facts",
    "revenue_type":"12pct GBV proxy, not booked revenue",
    "causal_claim":"NONE: descriptive decomposition",
    "requires_further_validation":
        "channel mapping, source freshness, campaigns",
}])

assert len(handoff) == 1
assert handoff.shape[1] >= 35
assert handoff.loc[0,"n_fact_rows"] == 16
assert handoff.loc[0,"n_leaf_cells_per_month"] == 8
assert handoff.loc[0,"n_converted_nov"] == 398
assert np.isclose(
    handoff.loc[0,"counterfactual_nov_conversions"],
    368.0,
)
assert np.isclose(
    handoff.loc[0,"cvr_delta_pp"],
    -0.4666666666666667
)
assert np.isclose(
    handoff.loc[0,"leaf_mix_effect_pp"]
    +handoff.loc[0,"leaf_within_effect_pp"],
    handoff.loc[0,"cvr_delta_pp"],
)
assert handoff.loc[
    0,"causal_claim"
].startswith("NONE")

print(handoff.round(6).to_string(index=False))
~~~

**Handoff giả định không đồng nghĩa dashboard đã được triển khai.** Trong production còn cần dashboard owner, data pipeline SLA, testing timestamps, channel and taxonomy version history, anomaly detection, access policy, stakeholder approval, release/rollback plan, experiment link và đánh giá thực tế xem dashboard có giúp ra quyết định đúng hơn không.
## 11. Từ bảng phân rã đến giả thuyết nguyên nhân có thể kiểm chứng

### 11.1. “Nguyên nhân” có ít nhất ba cấp nghĩa

Một dashboard phân tích thường dùng từ “nguyên nhân” cho những việc **khác nhau về bằng chứng**:

| Mức | Ví dụ | Kết luận được phép |
| --- | --- | --- |
| **Cơ chế số học** | Tỷ trọng Paid tăng, thay đổi trọng số trong tổng CVR | “Mix contribution tại grain X là −0,9667 pp” |
| **Mô tả hành vi/quy trình** | Paid sessions tăng từ 2.700 lên 4.600 cùng kỳ | “Có thay đổi phân bổ traffic” |
| **Nguyên nhân can thiệp** | Tăng chi cho Paid gây giảm conversion/booking | **Chưa có** nếu không có evidence causal |

**Tầng chẩn đoán không được làm nhiệm vụ của tầng nhân quả.** Người thiết kế nên đặt nhãn “Đóng góp theo phép phân rã” thay cho “Root causes” nếu chỉ có dữ liệu quan sát. Khi đã có experiment hoặc natural experiment tốt, có thể mở một mục “Causal evidence”, kèm thiết kế, assumptions, effect size, uncertainty và external validity.

### 11.2. Cùng một dữ liệu có nhiều đường drill hợp lý

Người xem đặt những câu hỏi khác nhau:

- **Growth:** Total → Channel → Campaign → Audience. Nhưng campaign grain chưa có trong case; không tạo số liệu campaign từ 8 leaf.
- **Product:** Total → Market → Product → Device → Funnel step. Nhưng device/funnel event chi tiết chưa có; chỉ giới thiệu như hướng mở rộng có nguồn.
- **Finance:** Total conversions → Market×Product → GBV → Commission revenue. Phải dùng đúng ABV và take rate theo dòng.
- **Data quality:** Total → Channel share → Unassigned/Unknown → Event taxonomy → Source release. Đây là **đường kiểm tra lỗi**, không chỉ đường phân tích hành vi.

Một BI workspace nên cho phép **nhiều đường phân tích** dựa trên cùng semantic layer; không buộc ai cũng click theo đúng thứ tự Channel→Market→Product khi câu hỏi thuộc sở hữu thị trường.

### 11.3. Bốn nguyên tắc tránh giải thích sai

**Nguyên tắc A — Giữ tử số, mẫu số và scope cùng nhau.** Tại bất kỳ filter nào, KPI phải dùng counts đúng filter, không cộng thêm benchmark không gắn nhãn.

**Nguyên tắc B — Giữ mẫu so sánh tương đương.** Một delta theo tháng phải có cùng định nghĩa conversion, channel attribution, taxonomy, thời gian trưởng thành và nguồn sessions. Nếu thay release tracking ở giữa tháng, cần annotation và có thể backfill/restate.

**Nguyên tắc C — Phân biệt mô tả và đối chứng.** Việc Organic CVR cao hơn Paid không có nghĩa chuyển traffic từ Paid sang Organic sẽ giữ nguyên rates; quality/marginal traffic và chi phí acquisition có thể thay đổi.

**Nguyên tắc D — Giữ chi tiết đủ để kiểm toán.** Một headline tốt nên có đường dẫn tới bảng leaf với **n, converted, rate, weight, change**, source lineage, as-of, nhóm bị loại và data-quality notes.

### 11.4. Một cây “phân tích tới nguyên nhân” có nhánh kiểm tra dữ liệu

~~~text
CVR tổng ↓
    ├── Kiểm tra metric contract
    │     ├── Denominator sessions có nhảy bất thường do tracking?
    │     ├── Conversion maturity 7 ngày có đủ?
    │     ├── Channel taxonomy/UTM có đổi?
    │     └── Booking lifecycle/cancel policy có cùng version?
    │
    ├── Phân rã số học
    │     ├── Session volume (không đổi trong ví dụ)
    │     ├── Channel share: Paid tăng từ 45% → 76,67%
    │     ├── Leaf mix effect: −0,9667 pp
    │     └── Leaf within effect: +0,5000 pp
    │
    ├── Điều tra nguyên nhân khả dĩ của thay đổi mix
    │     ├── Ngân sách/bidding/campaign mix?
    │     ├── Organic search visibility/event tagging?
    │     ├── Product/market exposure?
    │     └── Marketing attribution rule thay đổi?
    │
    └── Chọn hành động khi có thêm bằng chứng
          ├── Validate event pipeline và nguồn campaign
          ├── Đo incremental value của channel (không chỉ CVR)
          ├── Tạo experiment/geo test có kiểm định nếu phù hợp
          └── Cập nhật dashboard, owner và quyết định
~~~

Một **data-quality branch** đặt bên cạnh **business driver branch** là yêu cầu quan trọng: bảng đẹp nhưng sai tracking có thể dẫn tới hành động tốn kém.

### 11.5. Nếu cần hiển thị xác suất hoặc uncertainty

Bộ synthetic có đúng hai tháng và các counts cố định; có thể tính các **ước lượng tỷ lệ** và khoảng bất định cho cohort nếu giả định sampling phù hợp, nhưng:

- Hai tháng có thể khác nhau về seasonality, audience và campaign context.
- Sessions của cùng user có thể tương quan, không phải các Bernoulli IID hoàn toàn độc lập.
- Các phân khúc nhỏ có cỡ mẫu và uncertainty khác nhau.
- Khi lọc nhiều chiều, hiện tượng multiple comparisons tăng nguy cơ chọn “điểm xấu nhất” do nhiễu.
- Nếu dữ liệu là census của sessions đã quan sát thì khoảng tin cậy sampling không giải quyết **data quality, attribution, causal identification**.
- Không kết luận “có ý nghĩa thống kê” chỉ vì dấu delta màu đỏ.

Dashboard nên báo **sample size + uncertainty khi thật sự phù hợp với sampling model**, hoặc ít nhất cảnh báo khi sample dưới ngưỡng do owner định nghĩa. Nếu drill không đủ dữ liệu, hiển thị “không đủ dữ liệu” thay vì một chênh 30% thiếu ý nghĩa.

## 12. Data governance, hiệu năng và quyền truy cập theo tầng

### 12.1. Từ metric layer tới dashboard rendering

Một kiến trúc tổng quát:

~~~text
Session events + booking lifecycle + channel mapping
                         │
                         ▼
Canonical event tables (dedupe, identity, as-of)
                         │
                         ▼
Metric facts (month × market × product × channel)
  ├── sessions
  ├── converted_sessions
  ├── GBV proxy under case contract
  └── quality, maturity and source_version
                         │
                         ▼
Semantic measures / tested aggregations
  ├── CVR = SUM(converted)/SUM(sessions)
  ├── Channel share = segment sessions / all sessions
  ├── GBV = SUM(row-level value)
  ├── Shift–share = paired rates + weights at chosen grain
  └── as-of / cohort validity / denominator guards
                         │
                         ▼
Dashboard UX
  L0 executive  → L1 diagnostic → L2 evidence
           → Data catalog and owner → Investigation log
~~~

**Không copy công thức CVR riêng vào từng widget** nếu BI có semantic metric layer. Định nghĩa một lần với automated tests giúp tránh lệch dashboard overview và drillthrough khi source thêm dimension.

### 12.2. Những kiểm thử không thể bỏ qua

| Kiểm thử | Đầu vào/logic | Kỳ vọng |
| --- | --- | --- |
| **Uniqueness** | month×market×product×channel | Không trùng rows |
| **Nonnegative** | sessions, converted | Không âm |
| **Numerator bound** | 0≤converted≤sessions | Đúng với converted-session definition |
| **Maturity** | Last session+7d≤snapshot as-of | Hai tháng đủ 7-day window |
| **Channel completeness** | Known+Unknown = all sessions | Không drop Unknown âm thầm |
| **Rollup** | SUM across channel/market/product | Khớp global từng tháng |
| **Conversion** | SUM(converted)/SUM(sessions) | Khớp 426/6000 và 398/6000 |
| **Paid share** | 2700/6000 và 4600/6000 | 45% và 76,6667% |
| **Bridge** | mix+within=observed delta | −0,4667 pp |
| **ABV proxy** | SUM(converted×ABV) | GBV 726,6 và 617 triệu |
| **Revenue proxy** | GBV×12% | 87,192 và 74,04 triệu |
| **Filter consistency** | Paid+TP.HCM | 72/1500 và146/2800 |
| **Source version** | Same attribution/tracking | Không đổi trái phép |
| **Privacy** | Không truy xuất raw identifiers khi không cần | Chỉ aggregate ở L0 |
| **Zero denominator** | sessions=0 | N/A và cảnh báo, không chia 0 |
| **Release check** | snapshot vs source refresh | Có trạng thái/owner |

Các expected numbers nêu ở đây **thuộc bộ giả định**. Khi triển khai thật phải lấy các kỳ/chiều phù hợp và tái tạo expected values từ source canonical đã được đối soát.

### 12.3. Freshness không chỉ là ngày dữ liệu chạy gần nhất

Có ít nhất ba mốc khác nhau:

- **Event time:** ngày phiên truy cập/booking xảy ra.
- **Availability time:** ngày conversion đủ 7 ngày và status đủ điều kiện.
- **Refresh time:** thời điểm ETL/dashboard cập nhật.

Một dashboard refresh lúc 09:00 nhưng sử dụng conversion cohort hôm qua **chưa đủ cửa sổ 7 ngày** không phải “đủ dữ liệu”, dù có biểu tượng refresh xanh. Cần hiển thị **cohort maturity** riêng.

Có thể dùng trạng thái rõ chữ:

- **MATURE:** mọi sessions trong kỳ đã đủ observation window.
- **PARTIAL:** một phần mới đủ, phải hiển thị progress/coverage.
- **STALE:** source không cập nhật đúng SLA.
- **QUALITY HOLD:** có duplicate, taxonomy mismatch hoặc reconciliation fail.
- **NOT COMPARABLE:** thay đổi rule/taxonomy chưa restate.

Không dùng badge màu chỉ để trang trí; trạng thái chỉ nên xuất hiện khi thực sự cần người dùng thay đổi cách đọc hoặc hành động.

### 12.4. Hiệu năng drill-down

Khi data facts có hàng trăm triệu events, query mỗi lần người dùng click có thể chậm. Biện pháp:

- Canonical event tables được khóa grain và partition theo event/cohort time.
- Materialize aggregates ở grain đủ chi tiết cho filters cần thiết.
- Precompute or cache **SUM numerator và SUM denominator**, không precompute riêng average CVR rồi cộng sai.
- Index/cluster các chiều filter thường dùng.
- Paginate evidence table; chỉ load cột cần thiết, không SELECT * raw events.
- Dùng limit/histogram đối với high-cardinality dimensions, tránh hàng nghìn màu/cột.
- Nếu có Unknown/new category, giữ nó trong totals thay vì âm thầm loại để tối ưu performance.
- Cache key phải gồm **metric version, date range, filters, data as-of**, tránh trả bảng cũ cho filter mới.

Độ nhanh không được đánh đổi tính đúng: materialized view thay đổi taxonomy cần refresh/backfill và kiểm thử reconciling cùng semantic contract.

### 12.5. Quyền truy cập và dashboard export

**Cấp tổng** nên mặc định là aggregate; **drill-through** có thể tới booking/session-level nếu role được phép và mục đích hợp lệ. Không để URL có raw personal identifier hoặc email; không ghi thông tin người dùng vào chart tooltip analytics theo thói quen.

Nếu snapshot được gửi qua email/slides, nên có:

- Dashboard name, ngày xuất và **as-of**.
- Applied filters, selected segment, reference month.
- Metric version và nguồn chính.
- Data quality status và caveat cần thiết.
- Đơn vị pp/%/VND, ghi “proxy” khi chưa đối soát ledger.

**Một ảnh chụp dashboard có thể bị đọc sai khi mất trạng thái filter**; export phải đủ metadata để người khác tái hiện.

## 13. Checklist nghiệm thu một dashboard có thứ bậc

### Kiến trúc câu hỏi

- [ ] Nêu người xem, câu hỏi ưu tiên và quyết định có thể hành động.
- [ ] L0 trả lời được kết quả tổng bằng một ánh nhìn, không chỉ có trang bảng.
- [ ] L1 có một phân rã giải thích **phần nào** của KPI thay đổi.
- [ ] L2 có drilldown theo đúng dimension và grain, với breadcrumb.
- [ ] L3 có bằng chứng nguồn, quality checks, method/source version và owner.
- [ ] L4 tách **giả thuyết** và **hành động kiểm chứng**, không nêu causal claim sai.
- [ ] Người xem có thể quay lại L0 hoặc reset filters dễ dàng.
- [ ] Khi đổi scope, cards, charts và tables nhất quán.

### Metric và chất lượng

- [ ] Định nghĩa numerator/denominator, timezone, cohort và conversion window.
- [ ] Phân biệt pp và % thay đổi tương đối.
- [ ] Dùng SUM numerator / SUM denominator, không AVG rates nhóm khác size.
- [ ] Tổng sessions/converted ở các groupings khớp global.
- [ ] Không join facts sang dimensions 1:n khiến fanout.
- [ ] Có kiểm tra converted≤sessions theo định nghĩa conversion-session.
- [ ] Có zero-denominator policy; không hiển thị 0% cho mẫu số 0.
- [ ] Thời điểm as-of đủ maturity và cùng tracking/attribution version.
- [ ] Unknown/missing category được báo chứ không drop âm thầm.
- [ ] ABV/GBV/revenue có cùng đơn vị, proxy được gắn nhãn.
- [ ] Decomposition mix+within khớp delta tổng theo cùng grain và reference.
- [ ] Không cộng phần phân rã của hai grain khác nhau.
- [ ] Biến động ngoài sample size thấp có cảnh báo.

### Trực quan, hành vi và quản trị

- [ ] Scorecards có thời kỳ, mức so sánh, direction và unit.
- [ ] Cùng category có màu nhất quán, không phụ thuộc màu duy nhất.
- [ ] Hình phù hợp câu hỏi: trend, share, bridge, rank, detail.
- [ ] Tooltips không là nơi duy nhất có thông tin trọng yếu.
- [ ] Có keyboard navigation, labels, contrast và screen-reader fallback.
- [ ] Có thứ tự drill/sort dựa trên impact, không chỉ change% nổi bật.
- [ ] Có source freshness, maturity và dữ liệu bị loại.
- [ ] Export/screenshot lưu filters, version, as-of.
- [ ] Có data owner, escalation và lịch kiểm tra/review.
- [ ] Có privacy/access control, không lộ session ID nếu không cần.
- [ ] Mọi câu “nguyên nhân” nêu rõ causal evidence hoặc là mô tả giả thuyết.
- [ ] Sau khi dùng dashboard, có theo dõi quyết định và kết quả, không dừng ở lượt xem.

## 14. Bài tập thực hành

**Bài 1 — Mục tiêu dashboard.** Xác định người xem, câu hỏi “what changed?”, “where?”, “why?” và “what next?” cho KPI conversion tháng 10→11/2026. Vì sao không đặt bảng 16 hàng lên đầu trang?

**Bài 2 — Metric contract.** Nêu grain của bảng synthetic, converted session là gì, cohort gắn theo tháng nào, conversion window bao lâu và as-of nào đủ maturity. Vì sao converted sessions có thể khác booking count trong dữ liệu thật?

**Bài 3 — KPI tổng.** Tính CVR tháng 10 và 11 từ (6000,426) và (6000,398). Tính chênh điểm phần trăm, % tương đối và delta converted sessions.

**Bài 4 — Phân tích hai kênh.** Tính CVR Organic và Paid ở hai tháng; từng kênh tăng hay giảm? Vì sao KPI tổng có thể giảm?

**Bài 5 — Thay đổi tỷ trọng.** Tính Paid share trong tháng 10, tháng 11 và delta pp. Nếu chỉ nhìn số Paid conversions tăng 154→275, có được kết luận Paid campaign hiệu quả nhân quả hơn không?

**Bài 6 — Thị trường.** Tính sessions, converted sessions, CVR của Hà Nội và TP.HCM qua hai tháng. Vì sao market-level rates giảm không chứng minh mọi leaf market đều giảm?

**Bài 7 — Sản phẩm.** Tính CVR Căn hộ và Phòng riêng ở hai tháng. Khi aggregate hai sản phẩm, phép tính nào đúng: AVG hai rates hay SUM converted / SUM sessions? Vì sao?

**Bài 8 — Drill filter.** Chọn Paid/TP.HCM. Tính CVR tháng 10 và 11, delta pp. Dashboard nên ghi filter/breadcrumb và benchmark global thế nào?

**Bài 9 — Hai leaf đối lập.** Với Hà Nội/Căn hộ/Organic và TP.HCM/Phòng riêng/Paid, tính delta converted sessions và delta CVR. Vì sao tăng rate không đồng nghĩa tăng số converted sessions?

**Bài 10 — Trường hợp Simpson.** Hãy chứng minh tất cả tám leaf tăng đúng 0,5 pp nhưng tổng giảm, từ các counts đã cho. Nêu lý do có thể nhưng chưa phải causal conclusion.

**Bài 11 — Phân rã tám leaf.** Với công thức reference October rates và November weights, tính mix effect, within effect và tổng delta ở pp. Tính counterfactual converted sessions tháng 11 nếu giữ leaf rates tháng 10.

**Bài 12 — Phân rã theo channel.** Tại cấp channel, mix và within đóng góp bao nhiêu pp? Vì sao khác phân rã tám leaf, và có được cộng mix hai level không?

**Bài 13 — Sai lầm AVG rates.** Tính trung bình không trọng số của tám leaf CVR ở hai tháng. So với aggregate đúng; vì sao dashboard có thể báo ngược xu hướng nếu tính sai?

**Bài 14 — GBV và doanh thu proxy.** Với ABV giả định của tám leaf, tính completed GBV và 12% revenue proxy hai tháng, chênh tháng. Vì sao không được gọi proxy là booked revenue được kế toán xác nhận?

**Bài 15 — Thiết kế thông tin và kiểm thử.** Viết phác thảo L0→L4 với loại biểu đồ ở mỗi tầng; nêu sáu kiểm thử bắt buộc về grain, maturity, filter, rollup, zero denominator và data version.

**Bài 16 — Memo chẩn đoán.** Viết 8–10 câu cho Product/Growth: hiện tượng tổng, kênh, mix, within, một drill evidence cụ thể, caveat không suy causal, điều cần xác minh về channel assignment/campaign và đề xuất bước đánh giá tiếp theo. Không yêu cầu quyết định cắt ngân sách Paid chỉ từ CVR tổng.

## 15. Đáp án tự đối chiếu

1. **Bài 1:** L0 cho Product/Growth thấy **CVR tháng 11 6,6333%, Δ−0,4667 pp**, cùng sessions6000 và conversions398. L1 chỉ ra **tỷ trọng Paid tăng**, L2 có channel/market/product breakdowns, L3 đối soát data, L4 ghi giả thuyết/owner/next validation. Đưa bảng 16 hàng trước KPI khiến người xem phải tự tìm kết luận, có nguy cơ bỏ sót mẫu số và Simpson's paradox.

2. **Bài 2:** Grain **month_utc × market × product × channel**, tổng **16 rows** cho 2 tháng ×2 markets×2 products×2 channels. Converted session là phiên có tối đa một booking hợp lệ trong **7 ngày từ phiên**, quy về **tháng của session**. As-of **15/12/2026 00 UTC** đủ cho cửa sổ 7 ngày của session 30/11. Trong thực tế một phiên có thể tạo nhiều bookings, nên session conversion rate và bookings-per-session là hai metrics khác nhau.

3. **Bài 3:** Tháng 10 \(426/6000=\boxed{7,1000\%}\); tháng 11 \(398/6000=\boxed{6,6333\%}\). Chênh \(\boxed{-0,4667\text{ pp}}\), tương đối \((398/426)-1≈\boxed{-6,57\%}\); số converted sessions giảm **28**, sessions bằng nhau.

4. **Bài 4:** Organic: \(272/3300=\boxed{8,2424\%}\) → \(123/1400=\boxed{8,7857\%}\), **+0,5433 pp**. Paid: \(154/2700=\boxed{5,7037\%}\) → \(275/4600=\boxed{5,9783\%}\), **+0,2746 pp**. Cả hai cải thiện, tổng giảm vì **weight of Paid tăng**, Paid có rate thấp hơn Organic.

5. **Bài 5:** Paid share tháng 10 \(2700/6000=\boxed{45\%}\), tháng 11 \(4600/6000=\boxed{76,6667\%}\); tăng **31,6667 pp**. Paid converted count tăng121 nhưng sessions cũng tăng1900 và rate vẫn thấp hơn Organic; không suy can thiệp Paid gây tác động dương/âm nếu chưa có spend, assignment/exposure và causal test.

6. **Bài 6:** Hà Nội: sessions **3000→2600**, converted **246→205**, CVR **8,2%→7,8846%** (−0,3154 pp). TP.HCM: sessions **3000→3400**, converted **180→193**, CVR **6,0%→5,6765%** (−0,3235 pp). Mỗi market chứa các channel/product có trọng số đổi nên market rate có thể giảm dù rates từng leaf tăng.

7. **Bài 7:** Căn hộ: sessions **3000→2400**, converted **248→192**, CVR **8,2667%→8,0000%**. Phòng riêng: sessions **3000→3600**, converted **178→206**, CVR **5,9333%→5,7222%**. Dùng **SUM converted / SUM sessions** để tổng hợp; AVG hai rates chỉ hợp lệ với trọng số sessions bằng nhau hoặc quy ước riêng có ghi rõ.

8. **Bài 8:** Paid/TP.HCM tháng 10 sessions \(600+900=1500\), converted \(36+36=72\), CVR **4,8000%**. Tháng 11 sessions \(1000+1800=2800\), converted \(65+81=146\), CVR **5,2143%**. Delta **+0,4143 pp**. Breadcrumb ghi “All → Paid → TP.HCM”; card segment là 5,2143%, còn global benchmark (nếu hiện) ghi riêng **6,6333%**; không trộn tử/mẫu của hai scope.

9. **Bài 9:** Hà Nội/Căn hộ/Organic converted **100→42**, Δ**−58**, CVR **10→10,5%**, Δ**+0,5 pp**. TP.HCM/Phòng riêng/Paid converted **36→81**, Δ**+45**, CVR **4→4,5%**, Δ**+0,5 pp**. Vì sessions thay đổi lần lượt **1000→400** và **900→1800**, counts có thể ngược chiều với rates.

10. **Bài 10:** Tám leaf rates tháng 10 lần lượt **10,8,8,6,8,6,6,4%**, tháng 11 **10,5;8,5;8,5;6,5;8,5;6,5;6,5;4,5%**. Tất cả leaf đều tăng **+0,5 pp**, nhưng tổng giảm **7,10→6,6333%** do thay đổi tỷ trọng sessions (Simpson's paradox). Cơ chế số học là **composition effect**, không chứng minh nguyên nhân của việc người dùng/campaign chuyển kênh hoặc causal impact của channel.

11. **Bài 11:** Theo grain **8 leaf** và giữ October rate làm reference, mix effect **−0,9667 pp**, within effect **+0,5000 pp**, tổng **−0,4667 pp**. Với 6000 sessions tháng 11 và leaf rates tháng 10, counterfactual converted = **368**, so actual **398** và Oct **426**. Count bridge **426→368 (−58)→398 (+30)**, kết quả **−28**.

12. **Bài 12:** Cấp **channel**, mix effect **≈−0,8039 pp**, within effect **≈+0,3373 pp**, tổng **−0,4667 pp**. Cấp channel gộp market/product nên “within channel” còn chứa cơ cấu bên trong channel; cấp leaf tách được rõ hơn và within +0,5 pp. **Không cộng** phần của hai levels vì đó là **hai phép phân rã của cùng delta**.

13. **Bài 13:** AVG không trọng số tám rates: tháng 10 **7,0%**, tháng 11 **7,5%**, ngụ ý **+0,5 pp**. Đúng là totals \(426/6000=7,1\%\) và \(398/6000=6,6333\%\), ngụ ý **−0,4667 pp**. Sai lầm xảy ra vì số sessions mỗi leaf khác nhau và weights đổi; dashboard phải định nghĩa ratio of sums, không average of ratios.

14. **Bài 14:** GBV tháng 10 \(\sum converted_i\times ABV_i=\boxed{726,6\text{ triệu VND}}\), tháng 11 **617,0 triệu**, Δ**−109,6 triệu**. Revenue proxy bằng12% GBV lần lượt **87,192** và **74,040 triệu**, Δ**−13,152 triệu**. Đây chỉ là proxy từ synthetic ABV/take-rate, không có sổ ghi nhận doanh thu, thuế, refunds hoặc hợp đồng thật.

15. **Bài 15:** Ví dụ L0 **KPI cards** (CVR+counts+as-of), L1 **mix–within bridge** và tỷ trọng channel, L2 **pivot/drill tables** theo channel/market/product có numerator/denominator, L3 **source evidence/quality**, L4 **hypothesis/experiment/action owner**. Kiểm tra tối thiểu: unique leaf key; converted≤sessions; maturity 7 ngày; filter numerator và denominator nhất quán; sum rollups khớp global; zero sessions hiển thị N/A; bổ sung source/taxonomy version và privacy.

16. **Bài 16:** Ví dụ memo: “Trên dữ liệu tổng hợp **tháng 10–11/2026**, sessions giữ **6.000** nhưng converted sessions giảm từ **426 xuống398**, làm CVR **7,10%→6,63% (−0,47 pp)**. Hai channel đều có CVR tăng: Organic **8,24→8,79%** và Paid **5,70→5,98%**. Tuy vậy tỷ trọng Paid tăng từ **45% lên76,67%**, nên tổng bị tác động bởi composition effect. Phân rã ở **8 leaf market×product×channel** với October rates làm tham chiếu cho mix **−0,9667 pp**, còn within **+0,5000 pp**. Counterfactual giữ rates October với mix November là **368 converted sessions**, thấp hơn398 actual mô phỏng. Một minh họa leaf Hà Nội/Căn hộ/Organic có rate tăng **10→10,5%** nhưng conversions giảm **100→42** do sessions giảm mạnh. Phân rã mô tả **không chứng minh** Paid traffic gây giảm conversion; có thể có khác biệt về audience, campaign, supply hoặc tracking. Cần xác minh channel attribution, UTM coverage, release logs và nguồn campaign spend, đồng thời đối soát cohort 7 ngày đủ maturity. Chỉ cân nhắc thay ngân sách sau khi ước lượng incremental conversions và cost trên thiết kế phù hợp, không hành động theo aggregate CVR đơn lẻ. Dashboard nên gắn data owner, quality status, ngưỡng cảnh báo và liên kết investigation report.”

## 16. Ghi nhớ

- **Dashboard tốt có thứ bậc**: **Kết quả tổng → Cơ cấu/đóng góp → Phân khúc → Chứng cứ → Giả thuyết/hành động**; không đơn giản là nhiều biểu đồ đẹp.
- Một KPI tỷ lệ phải có **numerator, denominator, grain, cohort, time window, data as-of, source version** và filter contract.
- Bộ ví dụ có **16 leaf rows** cho Oct–Nov/2026; sessions **6000→6000**, converted sessions **426→398**, CVR **7,10%→6,6333%**, Δ**−0,4667 pp**.
- **Organic CVR 8,2424→8,7857%** và **Paid CVR 5,7037→5,9783%** đều tăng, nhưng Paid share **45→76,6667%** làm aggregate CVR giảm — **Simpson's paradox**.
- Tám leaf rates tăng đúng **+0,5 pp** từng nhóm; **mix effect −0,9667 pp** cộng **within +0,5000 pp** = **−0,4667 pp**.
- Count bridge khi sessions bằng nhau: **426→368→398** (mix **−58**, within **+30**, tổng **−28**).
- Nếu phân rã ở **channel grain**, mix≈**−0,8039 pp**, within≈**+0,3373 pp**; **không cộng** hai phép phân rã ở hai grain.
- **AVG CVR của tám leaf** cho sai **7,0→7,5%** và dấu cải thiện giả; đúng là **SUM converted / SUM sessions**.
- GBV proxy **726,6→617,0 triệu VND**, revenue proxy12% **87,192→74,040 triệu**; phải ghi proxy nếu chưa có ledger.
- Mọi drill-down phải mang theo **filter scope, breadcrumb, n, numerator/denominator, comparator và data quality**; không lẫn global benchmark với segment rate.
- **Decomposition là số học, không phải causal inference.** Phải kiểm tra campaign, audience, tracking, nguồn dữ liệu và thiết kế phù hợp trước khi khuyến nghị đổi ngân sách.
- Dashboard cần **semantic metric layer, source lineage, cohort maturity, automated reconciliation, privacy, usability và owner**.
- Một phát hiện có ích phải dẫn tới **câu hỏi cần xác minh và hành động có người chịu trách nhiệm**, không dừng ở một tỷ lệ đỏ.

Tư duy **“xác định quyết định và người xem → khóa metric/grain/cohort → đưa tổng KPI lên trước → phân rã mix/within đúng grain → drill xuống nhóm đóng góp với số lượng mẫu → đối soát sự nhất quán và source quality → phân biệt cơ chế số học với giả thuyết nhân quả → trình bày chứng cứ, giới hạn và bước kiểm chứng tiếp theo”** giúp người làm DATA_ANALYTICS tổ chức thứ bậc thông tin từ kết quả tổng đến nguyên nhân một cách minh bạch, có thể tái lập và hữu ích cho quyết định kinh doanh.
