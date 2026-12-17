# Kiểm tra tác động của quy tắc phân bổ chi phí chung tới thứ hạng sản phẩm

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **doanh thu, chi phí biến đổi, chi phí trực tiếp có thể truy vết, contribution margin, lợi nhuận sau phân bổ chi phí chung** và **lợi nhuận tăng thêm có thể tránh được**.
2. Nhận ra cùng một tổng chi phí chung, các quy tắc phân bổ theo **doanh thu, số đơn hàng và activity-based costing (ABC)** có thể khiến **thứ hạng lợi nhuận sản phẩm đảo ngược** mà tổng lợi nhuận doanh nghiệp **không đổi**.
3. Xây dựng **cost-pool registry**, định nghĩa driver, đơn vị đo, kỳ báo cáo, đối tượng nhận chi phí, nguồn dữ liệu và giả định phù hợp với hành vi phát sinh chi phí.
4. Tính chính xác **allocation weight, allocated cost, fully loaded profit, profit margin, profit/order, lợi nhuận trước chi phí chung**, đồng thời kiểm tra điều kiện **tổng tiền được phân bổ bằng tổng cost pool**.
5. Phân tích **ranking reversal, độ nhạy của kết quả theo driver hoặc trọng số quy tắc**, kiểm tra ngưỡng đổi hạng và không nhầm thứ hạng tuyệt đối với thứ hạng theo mỗi đơn.
6. Viết mã **Python/pandas và R/base R** tái tạo cùng dữ liệu, có assertions kiểm tra số tiền, denominator, dấu của chi phí, trường hợp driver bằng 0, join và thứ hạng.
7. Phân biệt việc dùng **fully allocated profit để báo cáo nội bộ** với việc dùng **contribution/avoidable cost để ra quyết định đóng, mở rộng hoặc định giá sản phẩm**; tránh kết luận sai từ phân bổ chi phí cố định không thể tránh.
8. Thiết kế một báo cáo minh bạch cho Finance/Product: **ba góc nhìn phân bổ, waterfall/reconciliation, sensitivity, owner của giả định, data-quality checklist và khuyến nghị có điều kiện**.

Đây là một bài thuộc chương **Lợi nhuận và hiệu quả đơn vị** của module **DATA_ANALYTICS**. Dịch vụ này chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, nhằm đưa ra khuyến nghị có căn cứ. Vì vậy, trọng tâm không chỉ là cộng trừ kế toán: **một quyết định phân bổ chi phí là một giả định mô hình cần được kiểm tra độ nhạy trước khi xếp hạng và ra quyết định sản phẩm**.

> **Câu hỏi kinh doanh:** “Sản phẩm A đang đứng đầu bảng lợi nhuận sau phân bổ; nếu chuyển từ phân bổ theo lượt hỗ trợ và sử dụng hạ tầng sang phân bổ theo doanh thu hoặc theo số đơn, thứ hạng thay đổi như thế nào? Những biến động ấy cho biết gì và không cho biết gì về hiệu quả kinh tế thực?”

**Toàn bộ số liệu trong bài là ví dụ giả định**, không phải dữ liệu thực của doanh nghiệp, sản phẩm hoặc dự án cụ thể. Không có bộ số liệu thực hành riêng do người giao việc cung cấp. Các tình huống độc lập ở cuối bài được ghi rõ để không cộng dồn với ví dụ chính.

## 1. Vì sao thứ hạng sản phẩm phụ thuộc vào cách phân bổ chi phí chung?

Giả sử một doanh nghiệp có ba sản phẩm A, B, C, dùng chung bộ phận chăm sóc khách hàng và hệ thống hạ tầng. Chi phí dùng chung **không nằm trực tiếp trên hóa đơn từng đơn hàng**. Để có báo cáo lãi/lỗ theo sản phẩm, phòng Finance phải đặt ra quy tắc chia các cost pools đó.

Một số cách thường gặp:

- **Theo doanh thu:** sản phẩm có doanh thu lớn nhận phần chi phí chung lớn hơn.
- **Theo số đơn:** sản phẩm nhiều đơn nhận phần chi phí lớn hơn.
- **Theo hoạt động sử dụng:** chi phí hỗ trợ theo số lượt/tải trọng ticket, hạ tầng theo đơn vị compute hoặc resource usage.
- **Theo đầu người, lưu lượng, thời gian phục vụ hoặc các drivers khác:** khi được chứng minh có liên quan tới nguồn lực thực sự sử dụng.

Không có một **allocation key luôn đúng** cho mọi chi phí chung. Ví dụ, số đơn có thể phù hợp với chi phí kiểm tra mỗi giao dịch, nhưng không phù hợp với chi phí máy chủ chịu tải theo storage/compute, hoặc overhead trụ sở vốn không thay đổi nếu giảm vài đơn.

Nếu một sản phẩm nhận thêm 20 triệu VND chi phí phân bổ, **không có nghĩa doanh nghiệp đã thực chi thêm 20 triệu VND**. Số tiền có thể đơn thuần được **dịch từ sản phẩm khác sang**, tùy quy tắc. Điều này làm thay đổi thứ hạng kế toán nhưng **không tạo hay phá hủy tiền ở cấp danh mục**.

### 1.1. Những loại chi phí cần tách trước

| Loại | Ví dụ | Phân loại trong bài | Ý nghĩa khi quyết định |
| --- | --- | --- | --- |
| **Doanh thu thuần** | Giá trị dịch vụ sau refunds/credits theo chuẩn | Revenue | Cần đúng kỳ và net/gross policy |
| **Chi phí biến đổi trực tiếp** | Processing fees, fulfillment theo đơn, hoa hồng | Variable cost | Thường tăng/giảm cùng lượng đơn trong khoảng hoạt động |
| **Chi phí cố định trực tiếp có thể truy vết** | Nhóm chuyên trách sản phẩm, license riêng | Traceable direct fixed cost | Có thể tránh được hoặc không, tùy thời hạn/hợp đồng |
| **Chi phí hỗ trợ dùng chung** | Support team phục vụ nhiều sản phẩm | Shared support cost pool | Cần driver phù hợp, ví dụ ticket-weighted minutes |
| **Chi phí hạ tầng dùng chung** | Compute/cloud/data platform phục vụ nhiều sản phẩm | Shared platform cost pool | Có thể phân theo metered compute/storage |
| **Corporate overhead** | CFO office, thuê trụ sở, pháp lý tập đoàn | Untraceable common overhead | Có thể phục vụ báo cáo nhưng thường không tránh được khi đóng một sản phẩm |
| **Chi phí tránh được trong một quyết định** | Phí processor trên các đơn không còn phát sinh | Avoidable/incremental cost | Dùng để so phương án **tiếp tục hay thay đổi** |
| **Chi phí đã chìm** | Phát triển tính năng đã thanh toán, không thu hồi | Sunk cost | Không nên chi phối quyết định tương lai |

Một khoản có thể là **fixed trong tháng** nhưng **avoidable trong 12 tháng** nếu hết hạn hợp đồng; ngược lại, nhân viên support được chia ticket không có nghĩa lương thực trả sẽ giảm ngay khi một sản phẩm mất 10 tickets. **Phân bổ để đo lường và khả năng tránh chi phí là hai câu hỏi khác nhau.**

### 1.2. Định nghĩa các tầng lợi nhuận

Với sản phẩm \(i\):

\[
\mathrm{Contribution}_i
=\mathrm{NetRevenue}_i-\mathrm{VariableCost}_i.
\]

Sau khi trừ chi phí cố định trực tiếp có thể truy vết:

\[
\mathrm{PreCommonProfit}_i
=\mathrm{Contribution}_i-\mathrm{TraceableDirectFixed}_i.
\]

Theo quy tắc phân bổ \(r\):

\[
\mathrm{AllocatedProfit}_{i,r}
=\mathrm{PreCommonProfit}_i-
\sum_k\mathrm{AllocatedCost}_{i,k,r}.
\]

Từ **AllocatedProfit** không được tự suy ra:

\[
\mathrm{IncrementalProfitFromClosing}_i
=-\mathrm{AllocatedProfit}_{i,r}.
\]

Phép suy này sai nếu chi phí chung phân bổ **không thể tránh**, hoặc giảm doanh thu gây hiệu ứng lên sản phẩm khác, hoặc phải trả severance/exit fees. Để ra quyết định đóng sản phẩm cần **counterfactual cash flow**.

### 1.3. “Sản phẩm sinh lợi nhất” cần chỉ rõ đơn vị

Có ít nhất bốn bảng xếp hạng hợp lệ nhưng trả lời **những câu hỏi khác nhau**:

| Chỉ số | Công thức | Câu hỏi |
| --- | --- | --- |
| **Total pre-common profit** | Profit trước shared pools | Sản phẩm đóng góp bao nhiêu sau chi phí trực tiếp? |
| **Total fully allocated profit** | Pre-common trừ allocated pools | Theo **quy tắc kế toán đã chọn**, sản phẩm nào còn nhiều lợi nhuận nhất? |
| **Allocated profit per order** | Allocated profit / số đơn | Mỗi đơn gánh phần lợi nhuận đã phân bổ bao nhiêu? |
| **Contribution margin %** | Contribution / net revenue | Mỗi 1 VND doanh thu đóng góp tỷ lệ bao nhiêu trước fixed/common? |

Không được trộn **total VND/tháng**, **VND/đơn** và **% doanh thu** trong một ranking không có tiêu chí. Một sản phẩm quy mô nhỏ có thể có **lãi mỗi đơn cao** nhưng **tổng lãi nhỏ**, hoặc ngược lại.

## 2. Hợp đồng dữ liệu: một sản phẩm trong một kỳ báo cáo

Trong ví dụ chính:

- **Kỳ dữ liệu:** tháng 10/2026, theo lịch UTC \([2026\text{-}10\text{-}01,\ 2026\text{-}11\text{-}01)\).
- **Đối tượng phân bổ:** ba sản phẩm có mã **A, B, C**.
- **Grain của bảng kết quả:** **một dòng/product_id/month**.
- **Đơn vị doanh thu và cost:** **triệu VND (m VND)**, không phải VND.
- **Số đơn:** **đơn hàng hoàn tất hợp lệ**, mỗi order_id duy nhất; số lượng đã chốt theo cùng policy refunds/cancellations.
- **Tickets:** lượt hỗ trợ hợp lệ đã dedup, phát sinh trong kỳ; đây là số lần tương tác, **không phải số khách hàng**.
- **Compute units:** đơn vị resource usage đo được theo meter nội bộ giả định; không đồng nghĩa CPU core hoặc GB khi chưa định nghĩa.
- **Pools hỗ trợ/hạ tầng:** tổng chi phí kỳ đã được Finance xác nhận, không bao gồm các chi phí đã ghi ở direct/variable để tránh double-count.
- **Allocation version:** ba phương án được so trên **cùng bộ số chưa phân bổ**, không chạy ba sổ hạch toán cộng dồn.

Đầu vào báo cáo cần lưu **financial_period, booked_at/recognized_at, product_id, order_id, currency, FX policy, cost_pool_id, driver_name, owner, policy_version, data_cutoff**. Ví dụ sẽ ghi ngắn gọn, nhưng **production không nên mất metadata này**.

### 2.1. Bảng đầu vào chính — chưa phân bổ chi phí chung

| Sản phẩm | Đơn hợp lệ | Doanh thu thuần (m VND) | Biến phí (m VND) | Direct fixed (m VND) | Pre-common profit (m VND) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | **1.000** | **300** | **180** | **20** | **100** |
| **B** | **600** | **240** | **126** | **18** | **96** |
| **C** | **400** | **200** | **105** | **15** | **80** |
| **Tổng** | **2.000** | **740** | **411** | **53** | **276** |

Đối soát:

\[
\mathrm{PreCommon}_A=300-180-20=\boxed{100\ \text{m VND}}.
\]

\[
\mathrm{PreCommon}_B=240-126-18=\boxed{96\ \text{m VND}}.
\]

\[
\mathrm{PreCommon}_C=200-105-15=\boxed{80\ \text{m VND}}.
\]

\[
\sum_i\mathrm{PreCommonProfit}_i=100+96+80
=\boxed{276\ \text{m VND}}.
\]

**Đây là điểm xuất phát bất biến**. Nếu report nào biến pre-common total thành 275 hoặc 280 chỉ vì đổi allocation driver, pipeline đó đã trộn thêm/bớt một khoản khác ngoài quy tắc phân bổ.

### 2.2. Hai cost pools dùng chung

| Pool | Tổng chi phí trong tháng | Driver cho ABC | A | B | C | Tổng driver |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| **Shared support** | **90 m VND** | Số ticket hợp lệ | **100** | **300** | **500** | **900** |
| **Shared platform** | **30 m VND** | Compute units | **600** | **300** | **100** | **1.000** |
| **Tổng common pool** | **120 m VND** | Mỗi pool có driver riêng | | | | |

Hai pools là **120 m VND đã phát sinh trong tháng**, không phải chi phí sẽ tăng theo từng đơn nếu số đơn tăng. Chúng có thể bao gồm chi phí fixed capacity trong kỳ. ABC phân bổ theo **mức sử dụng được đo**, nhưng chưa chứng minh chi phí tăng thêm theo từng ticket hay compute unit **ở biên**.

Đơn giá phân bổ của mỗi driver:

\[
r_{\mathrm{support}}=
\frac{90\ \mathrm{m}}{900\ \mathrm{tickets}}
=\boxed{0{,}1\ \mathrm{m\ VND/ticket}}
=100.000\ \mathrm{VND/ticket}.
\]

\[
r_{\mathrm{platform}}=
\frac{30\ \mathrm{m}}{1000\ \mathrm{compute\ units}}
=\boxed{0{,}03\ \mathrm{m\ VND/unit}}
=30.000\ \mathrm{VND/unit}.
\]

**Không dùng r_support/r_platform như giá trị tiền mặt chắc chắn tiết kiệm được khi có một ticket hoặc unit ít hơn.** Hai rate là **average allocated rates**, không nhất thiết là **marginal avoidable rates**.

### 2.3. Câu hỏi bắt buộc khi nhìn driver

1. **Ticket definition:** 900 tickets gồm mọi lần nhắn hay chỉ request đã dedup? Một complaint dài 2 giờ và một câu hỏi ngắn 30 giây có nên có cùng trọng số?
2. **Compute unit:** có meter thực hay chỉ proxy theo số API calls? Cost platform có fixed reservation/capacity?
3. **Mapping:** Một ticket liên quan hai sản phẩm được gán cho ai? Có “unassigned” bucket không?
4. **Temporal alignment:** ticket xảy ra tháng 11 cho đơn tháng 10 có thuộc chi phí/reporting tháng 10?
5. **Cost pool integrity:** lương support chuyên trách đã nằm trong direct fixed chưa? Cloud credits/chargebacks đã net theo policy chưa?
6. **Completeness:** 120 m pools có trùng chi phí biến đổi 411 m không?

Một driver có vẻ hợp lý về mặt mô hình nhưng **không đầy đủ hoặc lệch dữ liệu** vẫn khiến kết quả sai.

## 3. Ba quy tắc phân bổ cùng một tổng chi phí

### 3.1. Công thức gốc và điều kiện đối soát

Với cost pool \(k\) có tổng chi phí \(C_k\), driver của sản phẩm \(i\) là \(d_{ik}\), đặt \(D_k=\sum_i d_{ik}\). Khi \(D_k>0\), tỷ trọng và chi phí phân bổ là:

\[
w_{ik}=\frac{d_{ik}}{D_k},
\quad
A_{ik}=C_k w_{ik}.
\]

Điều kiện:

\[
\sum_i w_{ik}=1,\qquad \sum_i A_{ik}=C_k.
\]

Các \(d_{ik}\) phải không âm, cùng đơn vị trong từng pool, đúng kỳ, đúng entity và không trùng lặp. **Nếu mọi driver bằng 0 hoặc missing, không được chia 0 hoặc tự loại pool**; chuyển vào bucket chưa phân bổ và yêu cầu owner phê duyệt rule thay thế. Tỷ trọng không được sử dụng để biến **chi phí âm bất thường** thành số dương mà không giải thích credits/refunds.

### 3.2. Phương án R — chia toàn bộ 120 triệu theo doanh thu

\[
w_i^{(R)}=\frac{\mathrm{Revenue}_i}{740},
\qquad
A_i^{(R)}=120w_i^{(R)}.
\]

| Sản phẩm | Revenue (m VND) | Weight | Allocated cost (m VND) | Profit (m VND) |
| --- | ---: | ---: | ---: | ---: |
| **A** | 300 | **40,5405%** | **48,649** | **51,351** |
| **B** | 240 | **32,4324%** | **38,919** | **57,081** |
| **C** | 200 | **27,0270%** | **32,432** | **47,568** |
| **Tổng** | **740** | **100%** | **120,000** | **156,000** |

Các ô tiền được **làm tròn 3 chữ số thập phân của triệu VND** để hiển thị. Đối soát sổ cái phải dùng **số chưa làm tròn** hoặc phân bổ phần dư một cách nhất quán, không cộng các số đã làm tròn rồi kết luận thiếu vài nghìn đồng.

Ví dụ:

\[
A_A^{(R)}=120\times300/740\approx48{,}64865,
\qquad
P_A^{(R)}=100-48{,}64865\approx51{,}35135.
\]

Thứ hạng **tổng lợi nhuận sau phân bổ doanh thu**:

\[
\boxed{\mathrm{B}>\mathrm{A}>\mathrm{C}}.
\]

Doanh thu cao không đảm bảo dùng nhiều dịch vụ hỗ trợ hoặc compute. Phương án doanh thu là **policy proxy**, không phải bằng chứng mỗi đồng doanh thu gây đúng tỷ lệ overhead.

### 3.3. Phương án O — chia toàn bộ 120 triệu theo đơn

\[
w_i^{(O)}=\frac{\mathrm{Orders}_i}{2000},
\qquad
A_i^{(O)}=120w_i^{(O)}.
\]

| Sản phẩm | Orders | Weight | Allocated cost (m VND) | Profit (m VND) |
| --- | ---: | ---: | ---: | ---: |
| **A** | **1.000** | **50%** | **60** | **40** |
| **B** | **600** | **30%** | **36** | **60** |
| **C** | **400** | **20%** | **24** | **56** |
| **Tổng** | **2.000** | **100%** | **120** | **156** |

Thứ hạng:

\[
\boxed{\mathrm{B}>\mathrm{C}>\mathrm{A}}.
\]

A có pre-common profit cao nhất (100 m) nhưng bị gán 60 m common cost vì số đơn lớn, nên **xuống cuối bảng**. C nhận ít common cost theo số đơn và lên **hạng hai**. Không có booking hoặc chi phí thực tế nào phát sinh thêm do đổi quy tắc.

### 3.4. Phương án ABC — mỗi pool dùng driver hoạt động

Hỗ trợ dùng chung 90 m được chia theo **900 tickets**:

| Sản phẩm | Tickets | Weight | Support allocated (m VND) |
| --- | ---: | ---: | ---: |
| **A** | 100 | 11,1111% | **10** |
| **B** | 300 | 33,3333% | **30** |
| **C** | 500 | 55,5556% | **50** |
| **Tổng** | **900** | **100%** | **90** |

Hạ tầng dùng chung 30 m được chia theo **1.000 compute units**:

| Sản phẩm | Compute units | Weight | Platform allocated (m VND) |
| --- | ---: | ---: | ---: |
| **A** | 600 | 60% | **18** |
| **B** | 300 | 30% | **9** |
| **C** | 100 | 10% | **3** |
| **Tổng** | **1.000** | **100%** | **30** |

Tổng hợp ABC:

| Sản phẩm | Pre-common | Support allocated | Platform allocated | Total allocated | ABC profit (m VND) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | **100** | **10** | **18** | **28** | **72** |
| **B** | **96** | **30** | **9** | **39** | **57** |
| **C** | **80** | **50** | **3** | **53** | **27** |
| **Tổng** | **276** | **90** | **30** | **120** | **156** |

Thứ hạng:

\[
\boxed{\mathrm{A}>\mathrm{B}>\mathrm{C}}.
\]

Ở ABC, A từ **hạng ba của phương án theo đơn** lên **hạng nhất**, mặc dù total product revenue, volume, margin và tổng shared cost không thay đổi. ABC có thể phản ánh usage tốt hơn, **nếu tickets/compute đo đúng và được phê duyệt**; nó không tự biến một khoản fixed overhead thành marginal avoidable cost.

### 3.5. Bảng đảo hạng rõ ràng

| Sản phẩm | Pre-common profit | Theo doanh thu | Theo đơn | Theo ABC |
| --- | ---: | ---: | ---: | ---: |
| **A** | 100 | **51,351** | **40** | **72** |
| **B** | 96 | **57,081** | **60** | **57** |
| **C** | 80 | **47,568** | **56** | **27** |
| **Tổng (m VND)** | **276** | **156** | **156** | **156** |
| **Hạng tổng profit** | **A>B>C** | **B>A>C** | **B>C>A** | **A>B>C** |

\[
\boxed{\sum_iP_{i,r}=276-120=156\ \mathrm{m\ VND}}
\quad\text{với mọi rule hợp lệ }r.
\]

Nếu tổng profit toàn danh mục thay đổi khi chỉ sửa driver, hãy kiểm tra **cost pool bị thiếu, trùng expense, đổi population, sai dấu chi phí, rounding, failed joins hoặc lỗi mã**. Không gọi đó là “đổi hiệu quả hoạt động”.

## 4. Thứ hạng theo tổng tiền khác thứ hạng theo đơn vị

### 4.1. Chuyển từ triệu VND/tháng thành VND/đơn

Khi dùng bảng ở mục 2:

| Sản phẩm | Revenue/order | Variable cost/order | Pre-common profit/order |
| --- | ---: | ---: | ---: |
| **A** | **300.000 VND** | **180.000 VND** | **100.000 VND** |
| **B** | **400.000 VND** | **210.000 VND** | **160.000 VND** |
| **C** | **500.000 VND** | **262.500 VND** | **200.000 VND** |

Đổi đơn vị:

\[
\mathrm{ProfitPerOrder}_{i,r}
=\frac{\mathrm{Profit}_{i,r}\times1.000.000}{\mathrm{ValidOrders}_i}.
\]

Ví dụ, lợi nhuận ABC của A bằng **72 triệu VND trên 1.000 đơn** ⇒ **72.000 VND/đơn**; B bằng **57 triệu trên 600 đơn** ⇒ **95.000 VND/đơn**.

### 4.2. Profit/order khi thay quy tắc phân bổ

| Sản phẩm | Revenue-based profit/order | Order-based profit/order | ABC profit/order |
| --- | ---: | ---: | ---: |
| **A** | **≈51.351 VND** | **40.000 VND** | **72.000 VND** |
| **B** | **≈95.135 VND** | **100.000 VND** | **95.000 VND** |
| **C** | **≈118.919 VND** | **140.000 VND** | **67.500 VND** |
| **Hạng profit/order** | **C>B>A** | **C>B>A** | **B>A>C** |

**Câu hỏi có hai cách trả lời khác nhau ngay trong ABC:**

- **Tổng allocated profit:** A **72 m** > B **57 m** > C **27 m**.
- **Allocated profit/order:** B **95.000** > A **72.000** > C **67.500 VND**.

Không được kết luận B “sinh lời tổng cộng nhiều nhất” chỉ vì B đứng đầu theo lãi/đơn. Ngược lại, A đứng đầu tổng ABC profit có thể phần lớn do volume lớn.

### 4.3. Profit margin và contribution margin khác nhau

Theo ABC:

\[
\mathrm{ABCProfitMargin}_A=72/300=\boxed{24\%},
\]

\[
\mathrm{ABCProfitMargin}_B=57/240=\boxed{23{,}75\%},
\]

\[
\mathrm{ABCProfitMargin}_C=27/200=\boxed{13{,}50\%}.
\]

Nhưng **contribution margin trước direct fixed/common**:

\[
\mathrm{CMRate}_A=(300-180)/300=\boxed{40\%},
\]

\[
\mathrm{CMRate}_B=(240-126)/240=\boxed{47{,}5\%},
\]

\[
\mathrm{CMRate}_C=(200-105)/200=\boxed{47{,}5\%}.
\]

**Phân biệt:**

- CM rate đo khả năng đóng góp trên doanh thu sau biến phí, **không phản ánh trực tiếp fixed costs**.
- ABC profit margin đo kết quả kế toán **sau một quy tắc phân bổ cụ thể**.
- **Incremental margin** khi thêm một đơn còn phụ thuộc capacity, refunds, mix và chi phí bậc thang (step-fixed).

Khi đơn hàng khác mix hoặc thời hạn, **không nhân đơn giản profit/order đã phân bổ với số đơn mới** để dự báo profit tương lai. Phải xây dựng **behavioral cost model** cho phần tăng thêm.

## 5. Kiểm tra độ nhạy: thứ hạng có ổn định không?

### 5.1. Rank instability chính là kết quả quan trọng

Một báo cáo có thể cho hạng A đầu bảng ở ABC, nhưng hạng A cuối bảng theo số đơn, dù không có sự kiện kinh tế nào thay đổi. Đây là **sensitivity theo allocation policy**, không phải fluctuation thực tế của revenue.

Nên trình bày ít nhất:

1. Thứ hạng **pre-common**.
2. Thứ hạng theo **policy báo cáo chính thức**.
3. Thứ hạng dưới **drivers hợp lý thay thế**.
4. Khoảng profit mỗi sản phẩm nhận được trong các scenarios.
5. **Khoản cost không phân bổ và ảnh hưởng total** (nếu có).
6. Các điểm **đổi hạng** làm cơ sở thảo luận với Finance/Product.

### 5.2. Phép pha trộn phân bổ doanh thu và ABC

Để minh họa **ngưỡng đổi thứ hạng**, giả sử một họ chính sách:

\[
A_i(\lambda)
=(1-\lambda)A_i^{(R)}
+\lambda A_i^{(ABC)},\qquad
0\le\lambda\le1.
\]

Trong đó \(\lambda=0\) là 100% revenue, \(\lambda=1\) là 100% ABC, và \(\lambda=0,5\) là trung bình hai policies. Đây chỉ là **stress test mô hình**, không có cơ sở nói policy pha trộn luôn chính xác hơn.

\[
P_i(\lambda)=\mathrm{PreCommonProfit}_i-A_i(\lambda).
\]

Vì cả hai allocations đều tổng 120 m:

\[
\sum_i A_i(\lambda)=120,\qquad
\sum_i P_i(\lambda)=156
\]

với mọi \(\lambda\) thuộc [0,1].

### 5.3. Giải ngưỡng A và B hòa hạng

Ở revenue allocation:

\[
P_A^{(R)}-P_B^{(R)}
=\frac{1900}{37}-\frac{2112}{37}
=-\frac{212}{37}
\approx-5{,}72973\ \mathrm{m}.
\]

Ở ABC:

\[
P_A^{(ABC)}-P_B^{(ABC)}=72-57=15\ \mathrm{m}.
\]

Nên:

\[
P_A(\lambda)-P_B(\lambda)
=-\frac{212}{37}(1-\lambda)+15\lambda.
\]

Điểm hòa hạng:

\[
\lambda^\star
=\frac{212/37}{15+212/37}
=\frac{212}{767}
\approx\boxed{0{,}2764}.
\]

| Giá trị \(\lambda\) | Ai đứng trên giữa A, B? | Giải thích |
| --- | --- | --- |
| **0** | **B > A** | 100% revenue |
| **0,25** | **B > A** | Chưa qua ngưỡng ≈0,2764 |
| **≈0,2764** | **A = B** | Hòa hạng theo total allocated profit |
| **0,30** | **A > B** | Đã qua ngưỡng |
| **0,50** | **A > B** | Half revenue, half ABC |
| **1,00** | **A > B** | 100% ABC |

Thay đổi trọng số từ 0,25 lên 0,30 là một **thay đổi chính sách phân bổ 5 điểm phần trăm**, đủ làm thứ hạng A/B đổi chiều. Doanh nghiệp **không tăng trưởng hoặc suy giảm thật chỉ vì thay tham số \(\lambda\)**.

### 5.4. Biến nào thuộc measurement uncertainty, biến nào là policy uncertainty?

| Nguồn bất định | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Measurement/data quality** | Ticket bị thiếu, duplicate order, compute meter lỗi | Reconcile nguồn, dedup, data-quality audit |
| **Accounting policy** | Revenue vs orders vs ABC, periodization | Version, approval, sensitivity scenarios |
| **Structural cost behavior** | Chi phí cloud reservation có đổi khi scale? | Capacity/marginal-cost model, Finance & Engineering review |
| **Forecasting uncertainty** | Lượng đơn năm sau, FX, phí processor | Forecast/scenarios, intervals thích hợp |
| **Causal uncertainty** | Đóng C khiến bao nhiêu khách chuyển sang B? | Experiment/quasi-experiment/structural assumptions |

**Không dùng p-value thống kê để lựa chọn quy tắc kế toán** nếu mục tiêu chỉ là phân bổ một pool đã biết. Tính toán deterministic dưới input và policy định sẵn. Nếu driver được ước lượng từ sample, có thể bổ sung uncertainty của measurement, nhưng không vì thế biến một proxy thành causal driver.

## 6. ABC có đáng tin hay chỉ thay một proxy bằng proxy khác?

### 6.1. Driver phải liên quan cách hoạt động sử dụng nguồn lực

**Support 90 m:** Nếu nhân viên support phải xử lý ticket, số ticket là một proxy cho workload. Nhưng:

- Một ticket cần 2 phút và một ticket cần 2 giờ không tương đương.
- Ticket bị tự động trả lời có thể ít resource hơn.
- Một ticket phát sinh do lỗi sản phẩm có thể phản ánh chất lượng, nhưng không đồng nghĩa cost được tiết kiệm theo tỷ lệ khi sửa.
- Shared team có lịch trực cố định, capacity slack và chi phí đào tạo.

**Platform 30 m:** Compute units có thể phản ánh tải thực, nhưng:

- Cloud committed spend/reserved instances có chi phí cố định.
- Storage/egress có cost behavior khác compute.
- Monitoring/safety/platform engineering có thể không tỷ lệ compute.
- Workload peak và SLA tạo step-fixed capacity costs.

Vì vậy ABC nên bắt đầu từ **pool decomposition** phù hợp: support labor theo weighted minutes, storage theo GB-months, compute theo normalized vCPU-hours, payment processing theo transactions, corporate overhead theo chính sách quản trị riêng.

### 6.2. Độ tin cậy của chi phí và driver khác nhau

Cần có:

- **Cost source:** hóa đơn, GL account, cost center, accrual policy.
- **Driver source:** event logs, ticket system, metering/usage.
- **Grain:** ticket_id/order_id/resource_id và product mapping.
- **Period:** event time, service period và billing period.
- **Eligibility:** sản phẩm nào thuộc pool, shared/non-shared scope.
- **Allocation rule ID:** driver chosen, valid-from, owner, revision.
- **Quality flags:** missing, unassigned, duplicate, late arriving, estimates.

Nếu một khoản cloud cost đã được tính trong **variable cost** của sản phẩm, không được tiếp tục đưa vào **shared platform pool** 30 m; đó là **double counting**. Ngược lại, nếu toàn bộ cost pool 30 m có 5 m credits đã hạch toán, cần chọn net/gross consistent.

### 6.3. Không phân bổ phần driver chưa có chủ sở hữu một cách im lặng

Giả sử **ca QA độc lập**: tổng hỗ trợ vẫn 90 m, ngoài 900 tickets đã map cho A/B/C còn **180 tickets hợp lệ nhưng chưa xác định sản phẩm**. Tổng driver lúc này là **1.080 tickets**, không còn 900.

Nếu phân bổ phần hỗ trợ cho A/B/C theo tỷ lệ **trên cả 1.080 tickets**:

| Đích chi phí | Tickets | Support allocated (m VND) |
| --- | ---: | ---: |
| A | 100 | **8,3333** |
| B | 300 | **25,0000** |
| C | 500 | **41,6667** |
| **Unassigned** | **180** | **15,0000** |
| **Tổng** | **1.080** | **90,0000** |

**Không tự lấy 900 tickets đã map làm 100% rồi che mất 180 tickets chưa map**, vì làm inflated unit allocation và mất tín hiệu data-quality. Với bảng trên, tổng support phân bổ cho sản phẩm chỉ **75 m**, nhưng còn **15 m ở unassigned bucket**. Corporate reconciliation:

\[
\mathrm{ProductPreCommonTotal}\ 276-
\mathrm{SupportToProducts}\ 75-
\mathrm{PlatformToProducts}\ 30-
\mathrm{UnassignedSupport}\ 15
=\boxed{156\ \mathrm{m}}.
\]

Trong tình huống này, **sản phẩm-only allocated profit sum = 171 m**, nhưng không được gọi đó là **lợi nhuận toàn danh mục sau common pool** vì còn 15 m chi phí chưa gán. Khi cộng bucket unassigned, tổng vẫn **156 m**. Đây là ca độc lập về chất lượng dữ liệu, **không thay đổi fixture chính** có 900 tickets đã map đầy đủ.

### 6.4. Dữ liệu hoạt động cần được kiểm tra ở đúng grain

Một ticket có ba updates không phải ba tickets; một order có năm events không phải năm đơn; một request dùng hai resource meters có thể gắn hai cost components khác nhau.

Ví dụ giả định:

| Sản phẩm | Unique tickets | Ticket update events | Nếu đếm COUNT(*) updates thay tickets |
| --- | ---: | ---: | --- |
| A | 100 | 180 | **Thổi phồng 80** |
| B | 300 | 450 | **Thổi phồng 150** |
| C | 500 | 1.000 | **Thổi phồng 500** |

Đếm updates sẽ dùng weights **180:450:1.000**, khác **100:300:500**. Nếu dùng update count có chủ đích như proxy workload, phải **nêu nó là một driver khác**, kiểm tra duration/severity và phê duyệt; không vô tình coi số event là số ticket.

## 7. Vì sao allocated profit không đủ để đóng hoặc mở rộng sản phẩm?

### 7.1. Phân bổ chỉ đổi nhãn của chi phí đã có

Giả định tổng pool 120 m trong tháng đã được Finance xác nhận. Nếu đổi ABC sang order-based:

- A tăng allocated cost từ **28 lên 60 m**: kế toán A giảm **32 m profit**.
- B giảm allocated cost từ **39 xuống 36 m**: kế toán B tăng **3 m profit**.
- C giảm allocated cost từ **53 xuống 24 m**: kế toán C tăng **29 m profit**.

Tổng thay đổi:

\[
\Delta P_A=-32,\quad
\Delta P_B=+3,\quad
\Delta P_C=+29,
\]

\[
-32+3+29=\boxed{0}.
\]

Đây là **zero-sum reallocation**. Không có booking, doanh thu, hóa đơn support hay chi phí cloud nào thay đổi trong phép so này. Nếu được trình bày như “B tạo thêm 3 triệu lợi nhuận nhờ vận hành tốt hơn”, đó là **diễn giải sai nguyên nhân**.

### 7.2. Counterfactual đóng C — phải tính chi phí tránh được

Trong fixture, sản phẩm C có:

- Revenue **200 m**.
- Variable cost **105 m**.
- Direct fixed **15 m**.
- **Pre-common profit 80 m**.
- ABC common cost allocated **53 m**, nhưng đó **không mặc định là 53 m chi phí tránh được**.

**Tình huống quyết định giả định độc lập:** Nếu đóng sản phẩm C trong tương lai, Finance xác nhận:

1. Toàn bộ revenue 200 m bị mất.
2. Variable cost 105 m không còn phát sinh.
3. Direct fixed 15 m có thể tránh hết trong horizon quyết định.
4. Chỉ **10 m** trong các common pools 120 m có thể thực sự cắt giảm; **110 m** vẫn phải trả.
5. Không có revenue chuyển sang sản phẩm A/B, không phí chấm dứt hợp đồng, không thay đổi thuế hoặc vốn lưu động trong ví dụ.

**Không cộng tình huống này vào bảng tháng 10:** đây là phép so **prospective continue-vs-stop**, không phải báo cáo đã phát sinh.

Nếu tiếp tục cả ba:

\[
\Pi_{\mathrm{continue}}
=276-120=\boxed{156\ \mathrm{m}}.
\]

Nếu đóng C và các giả định trên đúng:

\[
\Pi_{\mathrm{closeC}}
=(100+96)-(120-10)
=196-110
=\boxed{86\ \mathrm{m}}.
\]

Chênh lệch:

\[
\Delta\Pi_{\mathrm{closeC}}
=86-156=\boxed{-70\ \mathrm{m}}.
\]

**Kết luận theo giả định:** Đóng C làm **lợi nhuận toàn danh mục giảm 70 m**, dù C chỉ còn **27 m ABC profit** và bị xếp cuối ở ABC. Vì C vẫn đóng góp **80 m trước common** trong khi chỉ 10 m common cost tránh được, quyết định đóng là bất lợi.

Nếu direct fixed 15 m **không tránh được**, tác động còn bất lợi hơn: doanh nghiệp mất \(200-105=95\) m contribution nhưng chỉ tiết kiệm 10 m common ⇒ \(-85\) m, khi mọi khoản khác giữ nguyên. Vì vậy cần đánh dấu **avoidable vs unavoidable theo horizon** chứ không gộp mọi traceable fixed là avoidable.

### 7.3. Kịch bản sản phẩm âm allocated profit vẫn có thể đáng giữ

**Tình huống độc lập khác, không cộng vào fixture:** Một sản phẩm D có **pre-common contribution sau direct fixed +8 m**, bị phân bổ **15 m overhead fixed không tránh được**, nên **fully allocated profit −7 m**. Nếu đóng D:

- Mất +8 m pre-common profit.
- Chỉ tiết kiệm **2 m overhead**.
- Những common costs còn lại vẫn tồn tại và được phân bổ cho sản phẩm khác.

Tác động đóng D:

\[
\Delta\Pi_{\mathrm{closeD}}=-8+2=\boxed{-6\ \mathrm{m}}.
\]

**Allocated profit âm −7 m không đồng nghĩa đóng D sẽ tăng profit +7 m.** Quyết định phụ thuộc **cash flows tránh được** và tương tác danh mục.

### 7.4. Quyết định tăng thêm đơn cần marginal cost

Một mô hình đơn giản ở phạm vi sản phẩm \(i\):

\[
\mathrm{IncrementalContributionPerOrder}_i
=\mathrm{ExpectedNetPrice}_i
-\mathrm{IncrementalVariableCost}_i
-\mathrm{IncrementalCapacityCost}_i.
\]

Số liệu trong fixture cho **revenue/order và variable cost/order**:

| Sản phẩm | Net price/order | Variable cost/order | Contribution/order trước capacity |
| --- | ---: | ---: | ---: |
| **A** | 300.000 VND | 180.000 VND | **120.000 VND** |
| **B** | 400.000 VND | 210.000 VND | **190.000 VND** |
| **C** | 500.000 VND | 262.500 VND | **237.500 VND** |

Theo dữ liệu hiện có, C có contribution trước capacity **cao nhất trên một đơn**. Nhưng nếu đơn C cần nhiều hỗ trợ hoặc bán trong lúc full capacity, chi phí tăng thêm thực có thể khác. Không được lấy **ABC support allocated 100.000 VND/ticket** làm marginal support cash outflow mà không kiểm tra staffing thresholds.

### 7.5. Product ranking cần đi cùng câu hỏi hành động

| Quyết định | Chỉ số nên ưu tiên | Vì sao allocated profit một mình không đủ |
| --- | --- | --- |
| **Báo cáo quản trị P&L theo sản phẩm** | Fully allocated profit với policy ổn định | Mục đích là giải thích phần cost theo quy ước |
| **Cắt hẳn sản phẩm** | Lost contribution vs avoidable costs, exit cost, substitution | Phần common không tránh được vẫn phải trả |
| **Tăng số đơn với capacity rảnh** | Incremental contribution/order, risk | Fixed allocated cost không tăng tương ứng |
| **Mở rộng cần thuê thêm máy/người** | Incremental contribution trừ step-fixed capacity | Rate bình quân không thay marginal capacity threshold |
| **Tối ưu chất lượng sản phẩm** | Tickets/time, incident severity, satisfaction | Tickets nhiều có thể là defect nhưng cost/resource relation cần kiểm chứng |
| **Giảm giá hoặc ưu đãi** | Causal incremental contribution, discount cost | Doanh thu volume thay đổi, tự chọn người dùng |
| **Ưu tiên roadmap** | NPV, retention, strategic value, opportunity cost | Profit tháng đơn không đo future cash flow |

Nếu muốn biết **quy tắc phân bổ nào có giá trị hành động nhất**, hãy hỏi “rule nào phản ánh đúng cost behavior cho quyết định cụ thể?”, chứ không phải “rule nào khiến sản phẩm ưu tiên của tôi lên đầu?”.

## 8. Một báo cáo quản trị cần có hai tầng, không chỉ một bảng hạng

### 8.1. Tầng 1: reconciliation toàn doanh nghiệp

| Chỉ tiêu | m VND |
| --- | ---: |
| **Net revenue** | **740** |
| **Variable costs** | **−411** |
| **Contribution** | **329** |
| **Traceable direct fixed costs** | **−53** |
| **Profit before common allocation** | **276** |
| **Shared support pool** | **−90** |
| **Shared platform pool** | **−30** |
| **Consolidated profit after those costs** | **156** |

**Lưu ý:** Đây là P&L phần phạm vi đã định nghĩa, **không khẳng định bằng lợi nhuận sau thuế**. Nếu vẫn còn corporate overhead, thuế, lãi vay, depreciation hoặc cost center khác ngoài hai pools, phải ghi scope. **Không dùng chữ “net profit company-wide”** nếu chưa reconcile toàn bộ GL.

### 8.2. Tầng 2: policy sensitivity theo sản phẩm

| Sản phẩm | Pre-common | Revenue-allocation | Orders-allocation | ABC-allocation | Khoảng profit các policy |
| --- | ---: | ---: | ---: | ---: | --- |
| **A** | 100 | 51,351 | 40 | 72 | **40–72 m** |
| **B** | 96 | 57,081 | 60 | 57 | **57–60 m** |
| **C** | 80 | 47,568 | 56 | 27 | **27–56 m** |

Đây là **khoảng giữa ba mô hình phân bổ được chỉ định**, không phải confidence interval hay prediction interval. **B tương đối ổn định** theo cả ba quy tắc (57–60 m), trong khi A biến động lớn (40–72 m) và C biến động mạnh (27–56 m). Nên diễn giải như **độ nhạy theo assumptions**, không như tỷ lệ rủi ro thống kê.

### 8.3. Báo cáo các thay đổi hạng, không chỉ một leader

| Sản phẩm | Hạng pre-common | Hạng revenue | Hạng orders | Hạng ABC |
| --- | ---: | ---: | ---: | ---: |
| **A** | 1 | 2 | 3 | 1 |
| **B** | 2 | 1 | 1 | 2 |
| **C** | 3 | 3 | 2 | 3 |

**Đọc đúng:** Hạng B theo doanh thu hoặc orders **không chứng minh B sử dụng chi phí ít nhất**, cũng không cho phép khuyến nghị đóng A. Ngược lại, A đứng nhất ABC không tự chứng minh ưu tiên mọi ngân sách vào A.

### 8.4. Khi ranking không bền vững, làm gì tiếp?

1. Xác nhận **business decision** cần tổng profit, margin, contribution hay marginal NPV.
2. Kiểm tra **pool-specific causal/resource drivers** cùng Finance, Engineering, Support.
3. Chuẩn hóa **chất lượng tickets, compute units, mixed cases**, không so nhãn driver bị lỗi.
4. Chốt một **primary reporting policy** ổn định, versioned.
5. Công bố **sensitivity report** song song.
6. Không hồi tố lịch sử vô điều kiện; nếu restate phải có changelog và bridge trước/sau.
7. Nếu quyết định chiến lược phụ thuộc ranking, yêu cầu **prospective incremental cash-flow scenario** trước khi hành động.

## 9. Thực hành Python: dữ liệu P&L có grain rõ ràng

Các đoạn Python dùng **Python 3, pandas và NumPy**. Bộ số được khai báo trực tiếp; không cần truy cập database hoặc tài khoản công ty. **Chạy các code blocks theo thứ tự** trong một notebook/session. Các assertions kiểm tra tính toán, không tự chứng minh chất lượng dữ liệu production.

### 9.1. Một hàng/product/month với đơn vị triệu VND

~~~python
import numpy as np
import pandas as pd

# One row = one product in October 2026.
# Monetary amounts are in MILLIONS of VND (m VND).
data = pd.DataFrame({
    "product_id": ["A", "B", "C"],
    "period": ["2026-10"] * 3,
    "orders": [1000, 600, 400],
    "revenue_m": [300.0, 240.0, 200.0],
    "variable_cost_m": [180.0, 126.0, 105.0],
    "direct_fixed_m": [20.0, 18.0, 15.0],
    "support_tickets": [100, 300, 500],
    "compute_units": [600, 300, 100],
})

POOL_SUPPORT_M = 90.0
POOL_PLATFORM_M = 30.0
POOL_TOTAL_M = POOL_SUPPORT_M + POOL_PLATFORM_M
VERSION = "DEMO-ALLOCATION-v1"

assert len(data) == 3
assert not data[["period", "product_id"]].duplicated().any()
assert data["period"].eq("2026-10").all()
assert data["product_id"].tolist() == ["A", "B", "C"]
assert not data.isna().any().any()

NUMERIC_COLS = [
    "orders", "revenue_m", "variable_cost_m", "direct_fixed_m",
    "support_tickets", "compute_units"
]
assert data[NUMERIC_COLS].ge(0).all().all()
assert data["orders"].gt(0).all()
assert data["revenue_m"].gt(0).all()
assert data["support_tickets"].sum() == 900
assert data["compute_units"].sum() == 1000

df = data.set_index("product_id", verify_integrity=True).copy()
df["contribution_m"] = df["revenue_m"] - df["variable_cost_m"]
df["pre_common_m"] = (
    df["contribution_m"] - df["direct_fixed_m"]
)
df["policy_version"] = VERSION

assert df["orders"].sum() == 2000
assert np.isclose(df["revenue_m"].sum(), 740)
assert np.isclose(df["variable_cost_m"].sum(), 411)
assert np.isclose(df["direct_fixed_m"].sum(), 53)
assert np.isclose(df["contribution_m"].sum(), 329)
assert np.isclose(df["pre_common_m"].sum(), 276)
assert np.allclose(df["pre_common_m"].to_numpy(), [100, 96, 80])
print(df.to_string())
~~~

**Lưu ý:** Tiền có hậu tố **_m** là **triệu VND**, còn orders/tickets/compute units là count. Khi tính VND/order phải nhân 1.000.000; không lấy 72 (m VND) chia 1.000 rồi gọi kết quả là 0,072 VND/order.

### 9.2. Một hàm phân bổ kiểm tra driver

~~~python
def allocate_pool(cost_m, driver, *, pool_name):
    """Allocate a shared pool by nonnegative, fully observed usage.

    Reject missing/negative/zero-total drivers rather than hiding cost.
    """
    driver = pd.to_numeric(driver, errors="raise").astype(float)
    if not np.isfinite(cost_m) or cost_m < 0:
        raise ValueError(f"{pool_name}: invalid nonnegative cost pool")
    if driver.isna().any() or not np.isfinite(driver).all():
        raise ValueError(f"{pool_name}: missing/invalid driver")
    if driver.lt(0).any():
        raise ValueError(f"{pool_name}: negative driver")
    denom = float(driver.sum())
    if denom <= 0:
        raise ValueError(f"{pool_name}: zero driver denominator")

    allocation = cost_m * driver / denom
    if not np.isclose(allocation.sum(), cost_m, atol=1e-9):
        raise ArithmeticError(f"{pool_name}: not reconciled")
    return allocation

# Negative tests: do not alter the three-product fixture.
for bad in [
    pd.Series([0, 0, 0], index=df.index),
    pd.Series([10, -1, 1], index=df.index),
    pd.Series([10, np.nan, 1], index=df.index),
]:
    try:
        allocate_pool(10, bad, pool_name="negative_test")
    except ValueError:
        pass
    else:
        raise AssertionError("Bad driver unexpectedly accepted")
~~~

Trong production, **credits/rebates/reversals** có thể khiến một cost pool âm theo policy kế toán. Hàm demo yêu cầu expense pool **không âm**; với khoản credits cần có quy tắc phân bổ/reconciliation riêng được Finance phê duyệt, không im lặng bỏ chi phí âm.

## 10. Thực hành Python: ba allocations và thứ hạng

### 10.1. Tính song song ba chính sách mà không cộng dồn

~~~python
# Scenario R: entire common cost allocated by net revenue.
df["alloc_revenue_m"] = allocate_pool(
    POOL_TOTAL_M, df["revenue_m"], pool_name="revenue"
)

# Scenario O: entire common cost allocated by valid orders.
df["alloc_orders_m"] = allocate_pool(
    POOL_TOTAL_M, df["orders"], pool_name="orders"
)

# Scenario ABC: each pool allocated to its own usage driver.
df["alloc_support_abc_m"] = allocate_pool(
    POOL_SUPPORT_M, df["support_tickets"], pool_name="support"
)
df["alloc_platform_abc_m"] = allocate_pool(
    POOL_PLATFORM_M, df["compute_units"], pool_name="platform"
)
df["alloc_abc_m"] = (
    df["alloc_support_abc_m"] + df["alloc_platform_abc_m"]
)

df["profit_revenue_m"] = (
    df["pre_common_m"] - df["alloc_revenue_m"]
)
df["profit_orders_m"] = (
    df["pre_common_m"] - df["alloc_orders_m"]
)
df["profit_abc_m"] = (
    df["pre_common_m"] - df["alloc_abc_m"]
)

assert np.allclose(
    df["alloc_support_abc_m"].to_numpy(), [10, 30, 50]
)
assert np.allclose(
    df["alloc_platform_abc_m"].to_numpy(), [18, 9, 3]
)
assert np.allclose(
    df["alloc_abc_m"].to_numpy(), [28, 39, 53]
)
assert np.allclose(
    df["profit_abc_m"].to_numpy(), [72, 57, 27]
)
assert np.allclose(
    df["profit_orders_m"].to_numpy(), [40, 60, 56]
)
assert np.allclose(
    df["profit_revenue_m"].to_numpy(),
    [1900/37, 2112/37, 1760/37]
)

print(df[[
    "pre_common_m",
    "alloc_revenue_m", "profit_revenue_m",
    "alloc_orders_m", "profit_orders_m",
    "alloc_support_abc_m", "alloc_platform_abc_m",
    "alloc_abc_m", "profit_abc_m"
]].round(4).to_string())
~~~

**Mỗi sản phẩm có ba kịch bản kết quả**, không phải ba khoản chi phí cùng phát sinh. **Không tính** profit = pre-common − alloc_revenue − alloc_orders − alloc_abc: như vậy bạn đã **trừ cùng 120 m tới ba lần**, bịa ra total common cost 360 m.

### 10.2. Kiểm tra total reconciliation ở từng scenario

~~~python
ALLOCATION_COLUMNS = {
    "revenue": ("alloc_revenue_m", "profit_revenue_m"),
    "orders": ("alloc_orders_m", "profit_orders_m"),
    "abc": ("alloc_abc_m", "profit_abc_m"),
}

checks = []
for label, (alloc_col, profit_col) in ALLOCATION_COLUMNS.items():
    alloc_sum = float(df[alloc_col].sum())
    profit_sum = float(df[profit_col].sum())
    assert np.isclose(alloc_sum, POOL_TOTAL_M)
    assert np.isclose(profit_sum, 156.0)
    assert np.isclose(
        profit_sum,
        df["pre_common_m"].sum() - alloc_sum
    )
    checks.append({
        "scenario": label,
        "pre_common_total_m": 276.0,
        "allocated_cost_m": alloc_sum,
        "consolidated_profit_m": profit_sum,
    })

reconciliation = pd.DataFrame(checks)
print(reconciliation.to_string(index=False))
~~~

### 10.3. Kiểm tra thứ hạng theo tổng profit

~~~python
def total_profit_rank(column):
    # Input index order A, B, C; ties preserve that order.
    return df.sort_values(
        by=column, ascending=False, kind="stable"
    ).index.tolist()

expected_ranks = {
    "pre_common_m": ["A", "B", "C"],
    "profit_revenue_m": ["B", "A", "C"],
    "profit_orders_m": ["B", "C", "A"],
    "profit_abc_m": ["A", "B", "C"],
}
for metric, rank in expected_ranks.items():
    actual = total_profit_rank(metric)
    assert actual == rank, (metric, actual)
    print(f"{metric}: {' > '.join(actual)}")
~~~

Chúng ta đã kiểm tra **ranking reversal bằng code**: A lần lượt đứng hạng **1, 2, 3, 1** khi xét pre-common, phân bổ doanh thu, phân bổ đơn và ABC. Cả ba báo cáo sau common đều reconcile về **156 m VND**.

### 10.4. Per-unit profit và margin

~~~python
for policy in ["revenue", "orders", "abc"]:
    profit_col = f"profit_{policy}_m"
    df[f"profit_per_order_{policy}_vnd"] = (
        df[profit_col] * 1_000_000 / df["orders"]
    )
    df[f"profit_margin_{policy}"] = (
        df[profit_col] / df["revenue_m"]
    )

assert np.allclose(
    df["profit_per_order_abc_vnd"].to_numpy(),
    [72_000, 95_000, 67_500]
)
assert np.allclose(
    df["profit_per_order_orders_vnd"].to_numpy(),
    [40_000, 100_000, 140_000]
)
assert np.allclose(
    df["profit_per_order_revenue_vnd"].to_numpy(),
    [
        (1900/37)*1_000_000/1000,
        (2112/37)*1_000_000/600,
        (1760/37)*1_000_000/400,
    ]
)
assert np.allclose(
    df["profit_margin_abc"].to_numpy(),
    [0.24, 0.2375, 0.135]
)
assert df.sort_values(
    "profit_per_order_abc_vnd", ascending=False
).index.tolist() == ["B", "A", "C"]

print(df[[
    "profit_per_order_revenue_vnd",
    "profit_per_order_orders_vnd",
    "profit_per_order_abc_vnd",
    "profit_margin_abc",
]].round(4).to_string())
~~~

**Không dùng profit/order đã phân bổ như marginal profit của đơn tiếp theo.** Nếu fixed platform reservation đã trả tiền, phần chia overhead/order vẫn làm total đơn tăng thì giảm rate bình quân, nhưng **marginal cloud cash cost** có thể gần 0 cho tới ngưỡng capacity.

## 11. Thực hành Python: stress test đổi hạng và chi phí chưa gán

### 11.1. Trộn hai chính sách để tìm điểm hòa hạng

~~~python
profit_gap_rev = (
    df.loc["A", "profit_revenue_m"] -
    df.loc["B", "profit_revenue_m"]
)
profit_gap_abc = (
    df.loc["A", "profit_abc_m"] -
    df.loc["B", "profit_abc_m"]
)
lambda_star = (
    -profit_gap_rev / (profit_gap_abc - profit_gap_rev)
)

assert np.isclose(profit_gap_rev, -212/37)
assert np.isclose(profit_gap_abc, 15)
assert np.isclose(lambda_star, 212/767)
assert 0.27 < lambda_star < 0.28

def hybrid_allocation(lam):
    if not 0 <= lam <= 1:
        raise ValueError("lambda outside [0,1]")
    return (
        (1-lam)*df["alloc_revenue_m"] +
        lam*df["alloc_abc_m"]
    )

hybrid_results = []
for lam in [0.0, 0.25, lambda_star, 0.30, 0.50, 1.0]:
    alloc = hybrid_allocation(lam)
    profit = df["pre_common_m"] - alloc
    assert np.isclose(alloc.sum(), 120)
    assert np.isclose(profit.sum(), 156)
    a_minus_b = float(profit.loc["A"] - profit.loc["B"])
    hybrid_results.append({
        "lambda": lam,
        "profit_A_m": profit.loc["A"],
        "profit_B_m": profit.loc["B"],
        "profit_C_m": profit.loc["C"],
        "A_minus_B_m": a_minus_b,
    })

hybrid = pd.DataFrame(hybrid_results)
print(hybrid.round(4).to_string(index=False))

assert hybrid.loc[
    hybrid["lambda"].eq(0.25), "A_minus_B_m"
].iloc[0] < 0
assert hybrid.loc[
    hybrid["lambda"].eq(0.30), "A_minus_B_m"
].iloc[0] > 0
assert np.isclose(
    float(hybrid.loc[
        np.isclose(hybrid["lambda"], lambda_star),
        "A_minus_B_m"
    ].iloc[0]), 0, atol=1e-10
)
~~~

**Nếu định dùng blended allocation thật**, Finance cần giải thích **vì sao \(\lambda\)** phù hợp với cost behavior và có hiệu lực từ ngày nào. Đoạn code chỉ chứng minh ranking phụ thuộc policy, không tối ưu hóa \(\lambda\) theo mong muốn của một team.

### 11.2. Kiểm tra scenarios không có driver hợp lệ

Nếu một pool có driver denominator=0 (chẳng hạn tháng đó không còn event đo compute vì meter lỗi), có ít nhất hai lựa chọn chính sách:

- **Unallocated cost bucket:** vẫn ghi nhận cost thực đã phát sinh nhưng chưa đưa vào sản phẩm nào.
- **Approved fallback:** dùng cost center, capacity reservation hoặc rate proxy đã có policy, với nhãn độ tin cậy thấp và audit trail.

**Không** chọn denominator=1 khi thực tế bằng 0, vì phân bổ sẽ không còn phản ánh driver, và không **drop cost** vì ranking nhìn đẹp hơn.

~~~python
# QA case RIÊNG: 180 tickets có thật nhưng chưa map product.
unassigned_tickets = 180
support_all_tickets = (
    int(df["support_tickets"].sum()) + unassigned_tickets
)
assert support_all_tickets == 1080

support_alloc_products = (
    POOL_SUPPORT_M * df["support_tickets"] /
    support_all_tickets
)
support_alloc_unassigned = (
    POOL_SUPPORT_M * unassigned_tickets /
    support_all_tickets
)

assert np.allclose(
    support_alloc_products.to_numpy(),
    [90*100/1080, 90*300/1080, 90*500/1080]
)
assert np.isclose(support_alloc_products.sum(), 75)
assert np.isclose(support_alloc_unassigned, 15)
assert np.isclose(
    support_alloc_products.sum() + support_alloc_unassigned, 90
)

product_report_profit = (
    df["pre_common_m"].sum() -
    support_alloc_products.sum() -
    df["alloc_platform_abc_m"].sum()
)
consolidated_with_unassigned = (
    product_report_profit - support_alloc_unassigned
)

assert np.isclose(product_report_profit, 171)
assert np.isclose(consolidated_with_unassigned, 156)
print({
    "product_only_profit_m": product_report_profit,
    "unassigned_support_expense_m": support_alloc_unassigned,
    "consolidated_profit_m": consolidated_with_unassigned,
})
~~~

Đây là **ca độc lập về driver mapping**, không thay đổi fixture chính có 900 tickets và ABC profit A72/B57/C27. Phân bổ phải dùng **product bucket + unassigned bucket** nếu không muốn tạo tăng trưởng giả **15 m** ở tổng profit.

### 11.3. Kiểm tra kịch bản đóng C với avoidable costs

~~~python
# Decision scenario, not an accounting restatement of Oct-2026.
avoidable_shared_cost_if_close_c_m = 10.0

profit_continue_m = (
    df["pre_common_m"].sum() - POOL_TOTAL_M
)
pre_common_without_c_m = (
    df.loc[["A", "B"], "pre_common_m"].sum()
)
profit_close_c_m = (
    pre_common_without_c_m -
    (POOL_TOTAL_M - avoidable_shared_cost_if_close_c_m)
)
change_if_close_c_m = profit_close_c_m - profit_continue_m

assert np.isclose(profit_continue_m, 156)
assert np.isclose(pre_common_without_c_m, 196)
assert np.isclose(profit_close_c_m, 86)
assert np.isclose(change_if_close_c_m, -70)
assert np.isclose(
    change_if_close_c_m,
    -df.loc["C", "pre_common_m"] +
    avoidable_shared_cost_if_close_c_m
)
print({
    "keep_all_profit_m": profit_continue_m,
    "close_c_profit_m": profit_close_c_m,
    "incremental_change_from_closing_c_m": change_if_close_c_m
})
~~~

Đừng suy “đóng C giúp tiết kiệm 53 m shared cost vì C được phân bổ 53 m ABC”; trong kịch bản này chỉ **10 m** shared cost **có thể cắt giảm thực**. Nếu chỉ 10 m tránh được, đóng C mất **70 m** lợi nhuận danh mục theo giả định.

### 11.4. Biểu đồ thứ hạng từ chính bộ số

~~~python
import matplotlib.pyplot as plt

plot_data = df[[
    "profit_revenue_m", "profit_orders_m", "profit_abc_m"
]].rename(columns={
    "profit_revenue_m": "Theo doanh thu",
    "profit_orders_m": "Theo số đơn",
    "profit_abc_m": "Theo ABC",
})

ax = plot_data.plot(kind="bar", figsize=(9, 4.5), rot=0)
ax.set_title(
    "Cùng tổng profit 156 triệu VND, khác thứ hạng sản phẩm"
)
ax.set_xlabel("Sản phẩm")
ax.set_ylabel("Allocated profit (triệu VND)")
ax.axhline(0, linewidth=1)
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.show()
~~~

**Cách đọc biểu đồ:** 3 cột của mỗi sản phẩm là **ba cách nhìn về cùng dữ liệu**, không phải ba kỳ hay ba thị trường. Không tính tổng ba cột, không trình bày thay đổi giữa chúng như growth, và luôn ghi rõ quy tắc/đơn vị.

### 11.5. Dấu hiệu một câu chuyện nhân quả sai

Nếu báo cáo nói “A kém đi 32 triệu do overhead tăng”, hãy hỏi:

1. Chi phí hỗ trợ/hạ tầng thực tăng hay **chỉ có rule đổi**?
2. A dùng nhiều compute hơn trước hay allocation key đơn thuần chuyển từ ABC sang orders?
3. Total expense được đối soát GL cùng kỳ chưa?
4. Tỷ trọng thay do **A tăng** hay **B/C giảm** (denominator effect)?
5. Có hàng unassigned mới được đưa vào không?

Một câu giải thích đáng tin là: **“Thay đổi phương pháp phân bổ làm A nhận thêm 32 triệu chi phí chung trên cùng tổng pool 120 triệu; tổng lợi nhuận danh mục không đổi.”**

## 12. Thực hành R: tính ba phương án độc lập với Python

Đoạn R chỉ sử dụng **base R**, có thể chạy độc lập. Nó dựng lại đúng **cùng 3 sản phẩm và 2 pools** (không đọc file bên ngoài), dùng số triệu VND trong các phép tính và **không thay đổi dữ liệu của fixture chính**.

### 12.1. Tạo dữ liệu theo product/month và đối soát

~~~r
products <- data.frame(
  product_id = c("A", "B", "C"),
  period = rep("2026-10", 3),
  orders = c(1000L, 600L, 400L),
  revenue_m = c(300, 240, 200),
  variable_cost_m = c(180, 126, 105),
  direct_fixed_m = c(20, 18, 15),
  support_tickets = c(100L, 300L, 500L),
  compute_units = c(600L, 300L, 100L),
  stringsAsFactors = FALSE
)

POOL_SUPPORT_M <- 90
POOL_PLATFORM_M <- 30
POOL_TOTAL_M <- POOL_SUPPORT_M + POOL_PLATFORM_M
TAXONOMY_VERSION <- "DEMO-ALLOCATION-v1"

numeric_cols <- c(
  "orders", "revenue_m", "variable_cost_m",
  "direct_fixed_m", "support_tickets", "compute_units"
)
stopifnot(
  nrow(products) == 3L,
  !anyDuplicated(products[, c("period", "product_id")]),
  !anyNA(products),
  all(products$period == "2026-10"),
  all(as.matrix(products[, numeric_cols]) >= 0),
  all(products$orders > 0),
  all(products$revenue_m > 0)
)

products$contribution_m <- (
  products$revenue_m - products$variable_cost_m
)
products$pre_common_m <- (
  products$contribution_m - products$direct_fixed_m
)
products$policy_version <- TAXONOMY_VERSION

stopifnot(
  sum(products$orders) == 2000L,
  sum(products$revenue_m) == 740,
  sum(products$variable_cost_m) == 411,
  sum(products$direct_fixed_m) == 53,
  sum(products$contribution_m) == 329,
  sum(products$pre_common_m) == 276,
  all(products$pre_common_m == c(100, 96, 80)),
  sum(products$support_tickets) == 900L,
  sum(products$compute_units) == 1000L
)
print(products)
~~~

### 12.2. Hàm allocate pool có kiểm tra mẫu số

~~~r
allocate_pool <- function(cost_m, driver, pool_name) {
  if (
    !is.numeric(cost_m) || length(cost_m) != 1L ||
    !is.finite(cost_m) || cost_m < 0
  ) {
    stop(paste(pool_name, "invalid cost"))
  }
  if (
    !is.numeric(driver) ||
    length(driver) != nrow(products) ||
    anyNA(driver) ||
    !all(is.finite(driver)) ||
    any(driver < 0) ||
    sum(driver) <= 0
  ) {
    stop(paste(pool_name, "invalid driver"))
  }
  allocated <- cost_m * driver / sum(driver)
  stopifnot(abs(sum(allocated)-cost_m) < 1e-8)
  allocated
}

bad_drivers <- list(
  c(0, 0, 0), c(10, -1, 1), c(10, NA_real_, 1)
)
for (bad in bad_drivers) {
  observed_error <- tryCatch({
    allocate_pool(10, bad, "negative_test")
    FALSE
  }, error = function(e) TRUE)
  stopifnot(observed_error)
}
~~~

Với pool có driver 0 toàn bộ hoặc không đo được, phải giữ **unallocated** và review rule; không cố thay denominator bằng 1 hoặc tự chia đều sản phẩm mà không có policy.

## 13. Thực hành R: allocation, profit per order và ranking

### 13.1. Đúng ba policies giống Python

~~~r
products$alloc_revenue_m <- allocate_pool(
  POOL_TOTAL_M, products$revenue_m, "revenue"
)
products$alloc_orders_m <- allocate_pool(
  POOL_TOTAL_M, products$orders, "orders"
)
products$alloc_support_abc_m <- allocate_pool(
  POOL_SUPPORT_M, products$support_tickets, "support"
)
products$alloc_platform_abc_m <- allocate_pool(
  POOL_PLATFORM_M, products$compute_units, "platform"
)
products$alloc_abc_m <- (
  products$alloc_support_abc_m +
  products$alloc_platform_abc_m
)

products$profit_revenue_m <- (
  products$pre_common_m - products$alloc_revenue_m
)
products$profit_orders_m <- (
  products$pre_common_m - products$alloc_orders_m
)
products$profit_abc_m <- (
  products$pre_common_m - products$alloc_abc_m
)

stopifnot(
  all(abs(products$alloc_support_abc_m -
          c(10, 30, 50)) < 1e-8),
  all(abs(products$alloc_platform_abc_m -
          c(18, 9, 3)) < 1e-8),
  all(abs(products$alloc_abc_m -
          c(28, 39, 53)) < 1e-8),
  all(abs(products$profit_abc_m -
          c(72, 57, 27)) < 1e-8),
  all(abs(products$profit_orders_m -
          c(40, 60, 56)) < 1e-8),
  all(abs(products$profit_revenue_m -
          c(1900/37, 2112/37, 1760/37)) < 1e-8)
)

for (policy in c("revenue", "orders", "abc")) {
  allocation <- products[[paste0("alloc_", policy, "_m")]]
  profit <- products[[paste0("profit_", policy, "_m")]]
  stopifnot(
    abs(sum(allocation)-120) < 1e-8,
    abs(sum(profit)-156) < 1e-8,
    abs(sum(profit)-
      (sum(products$pre_common_m)-sum(allocation))) < 1e-8
  )
}
print(products[, c(
  "product_id", "pre_common_m",
  "profit_revenue_m", "profit_orders_m", "profit_abc_m"
)])
~~~

### 13.2. Xếp hạng tổng profit có tie policy

~~~r
rank_total_profit <- function(column) {
  order_index <- order(
    -products[[column]], products$product_id
  )
  products$product_id[order_index]
}

stopifnot(
  identical(
    rank_total_profit("pre_common_m"),
    c("A", "B", "C")
  ),
  identical(
    rank_total_profit("profit_revenue_m"),
    c("B", "A", "C")
  ),
  identical(
    rank_total_profit("profit_orders_m"),
    c("B", "C", "A")
  ),
  identical(
    rank_total_profit("profit_abc_m"),
    c("A", "B", "C")
  )
)

print(list(
  pre_common = rank_total_profit("pre_common_m"),
  revenue_based = rank_total_profit("profit_revenue_m"),
  order_based = rank_total_profit("profit_orders_m"),
  ABC = rank_total_profit("profit_abc_m")
))
~~~

R và Python phải cho **cùng ranking và total profit** nếu dùng cùng fixture, quy tắc và chính sách làm tròn. Nếu không, hãy kiểm tra thứ tự index/product_id, type conversion và nguồn missing trước khi chọn output yêu thích.

### 13.3. Profit/order, profit margin và đơn vị

~~~r
for (policy in c("revenue", "orders", "abc")) {
  profit <- products[[paste0("profit_", policy, "_m")]]
  products[[paste0("profit_per_order_", policy, "_vnd")]] <- (
    profit * 1000000 / products$orders
  )
  products[[paste0("profit_margin_", policy)]] <- (
    profit / products$revenue_m
  )
}

stopifnot(
  all(abs(products$profit_per_order_abc_vnd -
          c(72000, 95000, 67500)) < 1e-8),
  all(abs(products$profit_per_order_orders_vnd -
          c(40000, 100000, 140000)) < 1e-8),
  all(abs(products$profit_margin_abc -
          c(.24, .2375, .135)) < 1e-12),
  identical(
    products$product_id[
      order(-products$profit_per_order_abc_vnd)
    ],
    c("B", "A", "C")
  )
)
print(products[, c(
  "product_id", "profit_per_order_revenue_vnd",
  "profit_per_order_orders_vnd",
  "profit_per_order_abc_vnd", "profit_margin_abc"
)])
~~~

**Mức chênh profit/order không chỉ phụ thuộc chính sách**, còn phụ thuộc số đơn. Nếu quyết định thêm capacity, dùng incremental contribution/cost thay vì chỉ lấy allocated profit/order từ lịch sử.

## 14. Thực hành R: ngưỡng đổi hạng và kiểm tra unallocated

### 14.1. Trọng số pha trộn revenue–ABC

~~~r
gap_rev <- (
  products$profit_revenue_m[
    products$product_id == "A"
  ] -
  products$profit_revenue_m[
    products$product_id == "B"
  ]
)
gap_abc <- (
  products$profit_abc_m[products$product_id == "A"] -
  products$profit_abc_m[products$product_id == "B"]
)
lambda_star <- -gap_rev/(gap_abc-gap_rev)

stopifnot(
  abs(gap_rev - (-212/37)) < 1e-8,
  abs(gap_abc - 15) < 1e-8,
  abs(lambda_star - 212/767) < 1e-8
)

hybrid_profit <- function(lambda) {
  stopifnot(
    length(lambda) == 1L,
    is.finite(lambda),
    lambda >= 0, lambda <= 1
  )
  allocation <- (
    (1-lambda)*products$alloc_revenue_m +
    lambda*products$alloc_abc_m
  )
  profit <- products$pre_common_m - allocation
  stopifnot(
    abs(sum(allocation)-120) < 1e-8,
    abs(sum(profit)-156) < 1e-8
  )
  stats::setNames(profit, products$product_id)
}

lambda_grid <- c(0, .25, lambda_star, .30, .50, 1)
hybrid_table <- do.call(rbind, lapply(lambda_grid, function(l) {
  prof <- hybrid_profit(l)
  data.frame(
    lambda = l,
    A = unname(prof[["A"]]),
    B = unname(prof[["B"]]),
    C = unname(prof[["C"]]),
    A_minus_B = unname(prof[["A"]] - prof[["B"]])
  )
}))
rownames(hybrid_table) <- NULL
print(hybrid_table)

stopifnot(
  hybrid_table$A_minus_B[2] < 0,
  abs(hybrid_table$A_minus_B[3]) < 1e-8,
  hybrid_table$A_minus_B[4] > 0
)
~~~

**Interpretation:** Khi \(\lambda\) tăng qua **≈0,2764**, A vượt B về tổng profit đã phân bổ. Đó là một ngưỡng **model sensitivity**, không phải lý do tự chọn \(\lambda=0,30\) để đưa A lên đầu bảng.

### 14.2. Tình huống độc lập: 180 support tickets chưa map

~~~r
unassigned_tickets <- 180
all_support_tickets <- (
  sum(products$support_tickets) + unassigned_tickets
)
product_support_alloc <- (
  POOL_SUPPORT_M * products$support_tickets /
  all_support_tickets
)
unassigned_support_alloc <- (
  POOL_SUPPORT_M * unassigned_tickets /
  all_support_tickets
)

stopifnot(
  all_support_tickets == 1080,
  all(abs(product_support_alloc -
          c(90*100/1080, 90*300/1080,
            90*500/1080)) < 1e-8),
  abs(sum(product_support_alloc) - 75) < 1e-8,
  abs(unassigned_support_alloc - 15) < 1e-8,
  abs(
    sum(product_support_alloc) +
    unassigned_support_alloc - POOL_SUPPORT_M
  ) < 1e-8
)

product_only_profit <- (
  sum(products$pre_common_m) -
  sum(product_support_alloc) -
  sum(products$alloc_platform_abc_m)
)
consolidated_profit <- (
  product_only_profit - unassigned_support_alloc
)

stopifnot(
  abs(product_only_profit - 171) < 1e-8,
  abs(consolidated_profit - 156) < 1e-8
)
print(c(
  product_only_profit_m = product_only_profit,
  unassigned_support_cost_m = unassigned_support_alloc,
  consolidated_profit_m = consolidated_profit
))
~~~

**Không lấy 171 m làm profit sau toàn bộ common cost.** Nó chưa trừ 15 m chi phí gắn với bucket unassigned. Một báo cáo có thể hiển thị **product P&L + unallocated corporate bucket**; tổng hợp phải bằng 156 m.

### 14.3. Tình huống độc lập: đóng C và avoidable cost

~~~r
avoidable_shared_cost_if_close_c_m <- 10
profit_continue_m <- (
  sum(products$pre_common_m) - POOL_TOTAL_M
)
profit_close_c_m <- (
  sum(products$pre_common_m[
    products$product_id != "C"
  ]) -
  (POOL_TOTAL_M - avoidable_shared_cost_if_close_c_m)
)
incremental_change_if_close_c_m <- (
  profit_close_c_m - profit_continue_m
)

stopifnot(
  abs(profit_continue_m - 156) < 1e-8,
  abs(profit_close_c_m - 86) < 1e-8,
  abs(incremental_change_if_close_c_m - (-70)) < 1e-8
)
print(c(
  continue_profit_m = profit_continue_m,
  close_C_profit_m = profit_close_c_m,
  change_if_close_C_m = incremental_change_if_close_c_m
))
~~~

Đây là **prospective counterfactual** với assumptions về lost revenue và avoidable costs; không phải bảng báo cáo tháng 10 được ghi lại. Nếu retention, substitution, exit penalties, contract terms hoặc chi phí tránh được khác, kết luận phải thay đổi tương ứng.

### 14.4. Biểu đồ base R

~~~r
profit_mat <- rbind(
  "Doanh thu" = products$profit_revenue_m,
  "Số đơn" = products$profit_orders_m,
  "ABC" = products$profit_abc_m
)
colnames(profit_mat) <- products$product_id

barplot(
  profit_mat,
  beside = TRUE,
  names.arg = products$product_id,
  legend.text = rownames(profit_mat),
  args.legend = list(x = "topright", bty = "n"),
  main = "Cùng tổng 156 triệu VND nhưng ranking thay đổi",
  xlab = "Sản phẩm",
  ylab = "Profit đã phân bổ (triệu VND)",
  ylim = c(0, 85)
)
~~~

Các thanh là **ba báo cáo thay thế** cho cùng tháng 10, không phải so các tháng nối tiếp. Không biểu diễn thứ hạng biến động do đổi rule thành xu hướng kinh doanh thực.

## 15. Số tiền thực và rounding: cuối cùng phải khớp tới VND

### 15.1. Sự khác nhau giữa số tính và số hiển thị

Số **triệu VND** trong fixture được dùng để làm công thức ngắn gọn. Nếu hệ thống GL yêu cầu **VND nguyên**, phân bổ revenue pool 120.000.000 VND tạo ra số không nguyên:

\[
\begin{aligned}
\mathrm{RawAlloc}_A&=120.000.000\times300/740
\approx48.648.648{,}649,\\
\mathrm{RawAlloc}_B&=120.000.000\times240/740
\approx38.918.918{,}919,\\
\mathrm{RawAlloc}_C&=120.000.000\times200/740
\approx32.432.432{,}432.
\end{aligned}
\]

Không nên làm tròn từng dòng độc lập nếu chưa định nghĩa cách xử lý phần dư. Có thể áp dụng **largest remainder** để:

1. Tính allocation thực ở đơn vị VND.
2. Lấy phần nguyên của từng allocation.
3. Tính số VND còn lại để phân bổ.
4. Phát phần dư 1 VND theo thứ tự **phần thập phân lớn nhất**, với tie-break deterministic.
5. Kiểm tra tổng bằng **120.000.000 VND đúng**.

Kết quả theo dữ liệu này:

| Sản phẩm | Revenue allocation sau cân bằng VND |
| --- | ---: |
| **A** | **48.648.649 VND** |
| **B** | **38.918.919 VND** |
| **C** | **32.432.432 VND** |
| **Tổng** | **120.000.000 VND** |

### 15.2. Python: phân bổ phần dư có định nghĩa

~~~python
def largest_remainder_allocation(amount_vnd, weights):
    """Return integer VND by largest fractional remainders."""
    if not isinstance(amount_vnd, int) or amount_vnd < 0:
        raise ValueError("amount_vnd must be a nonnegative integer")
    weights = pd.to_numeric(weights, errors="raise").astype(float)
    if (
        weights.isna().any() or
        not np.isfinite(weights).all() or
        weights.lt(0).any() or
        not np.isclose(weights.sum(), 1, atol=1e-12)
    ):
        raise ValueError("weights must be nonnegative and sum to 1")

    exact = weights.to_numpy() * amount_vnd
    base = np.floor(exact).astype(np.int64)
    remainder = amount_vnd - int(base.sum())
    assert 0 <= remainder < len(base) + 1
    order = np.argsort(-(exact-base), kind="stable")
    base[order[:remainder]] += 1
    result = pd.Series(base, index=weights.index, dtype="int64")
    assert int(result.sum()) == amount_vnd
    return result

revenue_weights = df["revenue_m"] / df["revenue_m"].sum()
allocated_vnd = largest_remainder_allocation(
    120_000_000, revenue_weights
)

assert allocated_vnd.to_dict() == {
    "A": 48_648_649,
    "B": 38_918_919,
    "C": 32_432_432,
}
print(allocated_vnd.to_string())
~~~

**Lưu ý:** Hàm dùng floating point để minh họa số nhỏ. Với tập tiền lớn, đa tiền tệ, rất nhiều cost objects hoặc yêu cầu audit tuyệt đối, nên dùng **fixed-point Decimal/integer rational arithmetic** và policy rounding đã phê duyệt; không để thay đổi thứ tự dữ liệu làm phát phần dư cho sản phẩm khác ngoài ý muốn. Với các khoản cost âm/credit cần handling riêng.

### 15.3. Kế toán và mô hình phải thống nhất đơn vị

Cần có trường:

- **amount_minor_unit**: integer VND hoặc đơn vị nhỏ nhất theo currency policy.
- **currency**: VND, USD hoặc tiền tệ tương ứng.
- **fx_rate_source/as_of** nếu đổi tiền.
- **cost_period**: tháng ghi nhận, không đồng nhất invoice date với service date khi khác nhau.
- **allocation_unrounded** và **allocation_rounded** với rule version.
- **remaining_reconciliation_delta**: phải bằng 0 sau xử lý phần dư.

Nếu revenue đang là **USD** và support pool đang là **VND**, tuyệt đối không lấy chung một denominator chưa chuẩn hóa tỷ giá.

## 16. Thiết kế pipeline dữ liệu trước khi áp allocation

### 16.1. Grain của từng nguồn phải rõ

| Nguồn | Grain hợp lý | Khóa | Rủi ro nếu JOIN raw |
| --- | --- | --- | --- |
| Order fact | Một order hợp lệ | order_id | Multiple payment/adjustment rows |
| Payment/refund | Một payment/refund event | event_id | Một order nhiều events |
| Support tickets | Một ticket | ticket_id | Ticket có nhiều comment/update |
| Support time | Một handling event | handling_id | Có thể cần weighted minutes |
| Platform meter | Một resource × time × product | usage_record_id | Many-to-one khi join trực tiếp orders |
| Finance GL | Một ledger entry | entry_id | Cost center có nhiều dòng chi phí |
| Reporting products | Một product × period | product_id, period | Đây là **grain đích** |

Ví dụ **riêng**: Product A có 4 order rows và 3 ticket rows. JOIN raw bảng orders và tickets theo product_id sẽ tạo **4×3=12 rows**, không phải 7 thực thể. Nếu SUM revenue sau JOIN, mỗi order bị nhân lên 3 lần; nếu COUNT tickets sau JOIN, mỗi ticket bị nhân lên 4 lần. **Aggregate về product/period trước khi JOIN**.

### 16.2. SQL khung để tránh nhân dòng

SQL sau là **mẫu logic**, cần điều chỉnh kiểu dữ liệu/ngày tháng theo warehouse. Để ngắn, giả định orders fact là **một dòng/order**, amount đã tính đúng net revenue và variable cost, các sources có completeness được xác minh riêng.

~~~sql
WITH product_orders AS (
    SELECT
        product_id,
        COUNT(DISTINCT order_id) AS valid_orders,
        SUM(net_revenue_vnd) / 1000000.0 AS revenue_m,
        SUM(variable_cost_vnd) / 1000000.0 AS variable_cost_m
    FROM order_fact
    WHERE completed_at_utc >= TIMESTAMP '2026-10-01 00:00:00'
      AND completed_at_utc < TIMESTAMP '2026-11-01 00:00:00'
      AND eligible_for_unit_economics = 1
    GROUP BY product_id
),
product_tickets AS (
    SELECT
        product_id,
        COUNT(DISTINCT ticket_id) AS support_tickets
    FROM ticket_fact
    WHERE eligible_support_period = '2026-10'
    GROUP BY product_id
),
product_compute AS (
    SELECT
        product_id,
        SUM(approved_compute_units) AS compute_units
    FROM platform_meter
    WHERE usage_period = '2026-10'
    GROUP BY product_id
)
SELECT
    o.product_id,
    '2026-10' AS reporting_period,
    o.valid_orders,
    o.revenue_m,
    o.variable_cost_m,
    t.support_tickets,
    u.compute_units
FROM product_orders AS o
LEFT JOIN product_tickets AS t
  ON o.product_id = t.product_id
LEFT JOIN product_compute AS u
  ON o.product_id = u.product_id;
~~~

**Không COALESCE t/support hay u/compute thành 0 trong SQL trên** khi chưa chứng minh event sources đầy đủ. NULL vì **không có ticket thật** khác NULL vì **logger hỏng / không match product_id**. Các sản phẩm có zero orders vẫn có thể có shared cost; cần **product roster đầy đủ** làm base nếu eligibility không đồng nghĩa có order.

### 16.3. Cost pools lấy từ đâu?

Một bảng cost pools độc lập có thể:

| cost_pool_id | period | amount_m | owner | approved_driver | policy_version |
| --- | --- | ---: | --- | --- | --- |
| **SUPPORT_SHARED** | 2026-10 | 90 | Finance+Support | Support tickets | DEMO-ALLOCATION-v1 |
| **PLATFORM_SHARED** | 2026-10 | 30 | Finance+Engineering | Compute units | DEMO-ALLOCATION-v1 |

**Điều kiện quan trọng:** Pool phải được Finance đối soát về **GL** và đánh dấu **included/excluded GL accounts**; không tự tạo 90/30 từ những khoản đã nằm trong variable cost hoặc direct fixed. Một cách tổ chức tốt là **cost-pool registry tách khỏi số liệu usage**; không cho phép mọi báo cáo viên đặt một pool mới bằng spreadsheet riêng.

### 16.4. Nên lưu cả bảng allocation detail

Gợi ý schema phục vụ audit:

| Column | Ý nghĩa |
| --- | --- |
| **period, product_id** | Grain đối tượng nhận |
| **cost_pool_id** | Khoản pool gốc |
| **policy_version, allocation_rule_id** | Phiên bản/rule |
| **driver_type, driver_value, total_driver** | Phép chia và mẫu số |
| **allocation_weight** | Tỷ trọng |
| **allocated_cost_vnd** | Số VND được ghi nhận sau rounding |
| **unallocated_cost_vnd** | Bucket ngoại lệ theo cost pool nếu thiếu driver |
| **source_version, cutoff, published_at** | Reproducibility |
| **approved_by, reason_code** | Governance |

Mỗi pool nên có invariant:

\[
\boxed{
\sum_{\mathrm{products}}\mathrm{AllocatedCost}_{ik}
+\mathrm{UnallocatedCost}_k
=\mathrm{GLCostPool}_k
}.
\]

Không được loại bucket **Unallocated** khỏi tổng P&L. Nếu một cost pool có **negative credit** theo GL, cần rule riêng để các reconciliation vẫn đúng dấu.

## 17. Quản trị thay đổi allocation policy để không tạo “tăng trưởng giả”

### 17.1. Đổi rule không nên thay số đã xuất bản mà không chú thích

Giả sử Finance từng dùng phương án **orders** trong báo cáo tháng 10:

| Sản phẩm | Profit theo orders | Profit theo ABC | Chênh ABC − orders |
| --- | ---: | ---: | ---: |
| **A** | **40 m** | **72 m** | **+32 m** |
| **B** | **60 m** | **57 m** | **−3 m** |
| **C** | **56 m** | **27 m** | **−29 m** |
| **Tổng** | **156 m** | **156 m** | **0 m** |

Nếu dashboard ngày hôm qua hiển thị A=40 và hôm nay hiển thị A=72 sau một lần restatement, **không được báo A tăng 80% do cải thiện vận hành**:

\[
\frac{72-40}{40}=80\%
\]

là mức thay đổi **số kế toán đã phân bổ khi đổi policy**, không phải hiệu suất kinh tế thực giữa hai thời điểm.

### 17.2. As-reported history và restated history

Hai cách quản trị:

1. **As-reported:** Giữ snapshot và allocation policy đúng phiên bản đã công bố kỳ đó. Dễ kiểm tra lại báo cáo đã dùng ra quyết định.
2. **Restated:** Tính lại kỳ trước bằng version mới để so sánh nhất quán qua thời gian; ghi rõ **restated**, ngày công bố, nguồn cost/driver, hạng thay đổi và bridge giữa hai phương pháp.

Không trộn **ABC tháng 10** với **orders tháng 11** rồi diễn giải chênh profitability qua tháng như growth. Nếu chuyển policy từ kỳ giữa năm, có thể cung cấp **hai time series** hoặc backcast hợp lệ được ghi chú.

### 17.3. Phân vai review quy tắc

| Vai trò | Phần chịu trách nhiệm |
| --- | --- |
| **Finance/FP&A** | Định nghĩa P&L, cost pool scope, GL reconciliation, approvals |
| **Product** | Giải thích mục tiêu ra quyết định, product mapping, metric grain |
| **Data Analytics** | Tính sensitivity, ranking, diagnostics, uncertainty và khuyến nghị có căn cứ |
| **Data Engineering** | Driver ingestion, dedup, periods, pipeline version, backfill |
| **Support Operations** | Ticket taxonomy, effort/severity, staffing/capacity |
| **Platform Engineering** | Compute/storage/egress meters, reserved vs incremental costs |
| **Leadership** | Quyết định trade-off, mục tiêu và phạm vi sử dụng kết quả |

Không nên để Product team tự sửa allocation driver vì muốn ưu tiên roadmap, hoặc để Finance tự suy logic kỹ thuật của compute units mà không đối chiếu người vận hành.

### 17.4. Metadata tối thiểu mỗi lần phát hành

Một kết quả published nên mang:

- **period** và data cutoff.
- **cost-pool version**, GL source/version, currency và FX.
- **policy_version**, rule_id, valid_from/valid_to.
- **driver definition** (ticket count, handling minutes, compute units...).
- **driver data source và completeness ratio**.
- **eligible product universe** và unassigned bucket.
- **reconciliation check**: pool cost = assigned + unassigned.
- **metric definition**: total allocated profit hay VND/order.
- **approved_by, published_at, restatement flag**.

### 17.5. Cảnh báo và quality dashboard

Nên cảnh báo khi:

- Pool total từ GL thay đổi lớn **không có explanation**.
- Unassigned driver vượt ngưỡng đã định.
- Một product có **zero orders nhưng nhận allocated cost** mà rule/report không xử lý.
- Có negative/missing driver hoặc duplicates bất thường.
- Cost pools không reconcile sau rounding.
- Rank leader đổi khi **policy version đổi**, nhưng người xem không thấy version.
- Revenue và orders reporting scopes không đồng nhất (gross vs net, refunds, timezone).
- Product mới xuất hiện trong GL nhưng không nằm trong driver/roster hoặc ngược lại.

**Mục tiêu của cảnh báo** là phát hiện thay đổi measurement và cost behavior, không tạo ngưỡng tùy tiện làm các nhóm bị phạt do allocated P&L.

### 17.6. Privacy và quyền truy cập dữ liệu chi phí

Ticket và order-level logs có thể chứa **customer_id, nội dung hội thoại hỗ trợ hoặc dữ liệu nhạy cảm**. Để phân bổ cost pool theo sản phẩm, thường chỉ cần **aggregated approved driver theo product/month**; không đưa nội dung ticket, thông tin khách hoặc từng giao dịch vào dashboard profitability chia sẻ rộng. Tương tự, GL/cost centers có thể chứa **thông tin lương và hợp đồng nhạy cảm**: cần role-based access, data minimization, retention policy và audit lịch sử truy cập.

**Privacy không được đánh đổi để tăng tỷ lệ mapped driver.** Nếu một ticket không thể liên kết tới sản phẩm một cách hợp lệ theo chính sách dữ liệu, hãy giữ unassigned bucket và giải thích coverage thay vì truy xuất dữ liệu cá nhân vượt mục đích.

## 18. Phân tích sâu: so sánh các policy khi driver có thể bị sai

### 18.1. Câu hỏi phải kiểm chứng trước khi ưu tiên ABC

ABC được xem là hợp lý hơn khi:

1. Support tickets đại diện được **effort, thời gian, kỹ năng hoặc số lần xử lý**.
2. Platform usage đo được resource consumption **đúng product**.
3. Có kiểm tra **resource costs trong pool** được giải thích chủ yếu bởi drivers.
4. Có thể tái lập mapping từ GL sang products mà không double-count.
5. Không sử dụng post-hoc assumptions chỉ để khiến A/B/C có thứ hạng mong muốn.

Nếu A có ít support tickets nhưng ticket A mất 10 giờ và C có nhiều tickets tự động xử lý trong 30 giây, ticket count thuần có thể **đánh giá thấp cost A** và **đánh giá cao cost C**. Có thể dùng **weighted handling minutes** nếu được đo, nhưng không tự thêm hệ số severity không có chứng cứ.

### 18.2. Một thay đổi driver có thể giữ rank nhưng đổi lãi

**Tình huống độ nhạy độc lập:** Giả sử kiểm toán phát hiện 100 tickets của C chưa được tính, tổng tickets thực là **1.000**, gồm A100/B300/C600; pool support vẫn 90 m, platform 30 m giữ nguyên.

Hỗ trợ được chia:

\[
S_A=90\times100/1000=9,
\quad S_B=90\times300/1000=27,
\quad S_C=90\times600/1000=54\quad(\mathrm{m}).
\]

Kèm platform ABC A18/B9/C3:

| Sản phẩm | Support corrected | Platform | Total allocated | Corrected ABC profit |
| --- | ---: | ---: | ---: | ---: |
| **A** | **9** | **18** | **27** | **73** |
| **B** | **27** | **9** | **36** | **60** |
| **C** | **54** | **3** | **57** | **23** |
| **Tổng** | **90** | **30** | **120** | **156** |

Thứ hạng vẫn **A>B>C**, nhưng C bị giảm lãi phân bổ từ **27 xuống 23 m**, B tăng từ **57 lên 60 m**. Vì thế **ranking stability không đủ để kết luận số tiền ổn định**. Cần báo **rank, level, share và uncertainty của driver**.

**Không cộng scenario này vào fixture chính**; đây là tình huống kiểm tra tác động của lỗi ticket count.

### 18.3. Nếu cost pool có fixed capacity thì sao?

Giả định thêm 100 tickets thật của C trong tháng có thể:

- Không làm thay đổi lương team support đã chốt (đủ capacity).
- Khiến overtime tăng nếu vượt ngưỡng.
- Yêu cầu thuê thêm người mới nếu overload bền vững.
- Làm kéo dài response time và khiến khách hàng rời bỏ.

**Activity-based allocation** đo **phần chi phí lịch sử quy theo usage**, còn **incremental economics** cần mô hình **chi phí phát sinh khi demand tăng**. Có thể cả hai cùng có ích, nhưng không thay thế nhau.

### 18.4. Một phương án không hợp lý cũng có thể reconcile tuyệt đối

Nếu chia 120 m theo **thứ tự chữ cái A/B/C** với tỷ lệ 50/30/20, bạn vẫn có thể đảm bảo tổng =120. Nhưng **reconciliation đúng không chứng minh driver có quan hệ với nguồn lực**. Vì thế validation có hai tầng:

1. **Arithmetic/data integrity:** sums, sign, grain, completeness, rounding.
2. **Business/causal plausibility:** driver có phản ánh resource consumption hoặc quy ước quản trị có chủ đích không? có thể tránh chi phí khi thay đổi hoạt động không?

Không dùng thứ hạng “trông hợp lý” để thay thế tầng hai.

## 19. Những lỗi thường gặp khi xếp hạng lợi nhuận sản phẩm

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| **Chỉ có một bảng profit theo ABC rồi gọi là “sự thật”** | Ranking phụ thuộc cost pool và driver assumptions | Thêm pre-common, revenue, orders và sensitivity |
| **Thấy A tụt hạng rồi kết luận hoạt động A xấu đi** | Chỉ là reallocation khác policy | Kiểm tra actual revenue/cost và total reconciliation |
| **Dùng revenue để phân mọi cost pool** | Revenue không nhất thiết tạo proportional support/compute cost | Chọn pool-specific driver có lý do |
| **Dùng orders cho mọi overhead** | Giá trị/tải đơn và resource usage khác nhau | Kiểm tra cost behavior và phù hợp driver |
| **Tin ABC luôn nhân quả/chính xác** | Ticket count hoặc compute meter có thể là proxy kém | Validate effort, metering, fixed capacity |
| **Lấy profit/order xếp như total profit** | A tổng ABC 72m, B profit/order 95k | Ghi metric, đơn vị và denominator |
| **Gọi revenue là contribution** | Quên variable costs | Revenue−variable cost |
| **Gọi contribution là net profit** | Chưa trừ traceable fixed/common/other expenses | Dùng scope label rõ |
| **Double-count direct cloud cost và shared platform pool** | Một invoice vào hai nơi | Registry included/excluded GL accounts |
| **Đếm ticket updates thay unique tickets** | Một ticket nhiều sự kiện | COUNT DISTINCT ticket_id / approved workload measure |
| **JOIN raw tickets×orders** | Many-to-many làm doanh thu/tickets phình | Aggregate riêng rồi join |
| **Cộng allocation của ba scenarios** | Đếm chung chi phí ba lần | Mỗi policy là một view thay thế |
| **Quên pool unassigned** | Profit product-only bị gọi nhầm consolidated profit | Giữ unallocated bucket, reconcile 100% |
| **Điền missing driver=0** | Missing tracking không phải usage bằng 0 | Data-quality flag, repair/backfill |
| **Driver total=0, vẫn chia** | NaN/infinite hoặc pool bị drop | Chặn, gắn unallocated/approved fallback |
| **Negative driver không kiểm tra** | Có thể tạo allocation âm/tỷ trọng >100% | Validate sign, handle credits riêng |
| **Làm tròn từng dòng và bỏ phần dư** | Không khớp GL tới VND | Largest remainder/approved rounding |
| **Đổi currency mà không quy đổi** | USD và VND không thể cộng trực tiếp | FX policy, currency fields |
| **So kỳ có policy khác nhau không chú thích** | Growth/decline giả vì reclassification | As-reported vs restated history |
| **Thấy fully allocated profit âm rồi đóng ngay** | Fixed common có thể không tránh được | Counterfactual lost contribution/avoidable cost |
| **Lấy allocated cost/order làm marginal cost/order** | Fixed/capacity cost không luôn thay theo đơn | Incremental cost model, step-fixed thresholds |
| **Nhìn ranking nhưng không nhìn profit level** | Rank giữ nguyên dù chênh nhiều triệu | Báo cả amount, margin, rank, sensitivity |
| **Không kiểm tra product eligibility** | Product có zero orders vẫn có cost; product mới bị bỏ | Product roster và unallocated logic |
| **Hồi tố thầm lặng policy** | Số báo cáo cũ thay nhưng không có lý do | Version, approvals, diff và restatement |
| **Chọn driver theo ý muốn của team** | Conflict of interest và measurement bias | Finance/Product/Engineering governance |
| **Dùng p-value để chọn allocation key** | Đây là policy deterministic, không tự là thử nghiệm nhân quả | Rationale + cost-driver validation + sensitivity |
| **Dùng monthly allocated P&L làm forecast không kiểm tra** | Cost behavior, scale, FX và mix có thể đổi | Forward-looking unit economics/NPV model |

## 20. Checklist trước khi công bố xếp hạng sản phẩm

### 20.1. Metric contract và phạm vi

- [ ] Có định nghĩa rõ **net revenue, variable cost, traceable fixed, cost pools và tax/interest/overhead ngoài scope**.
- [ ] Có **một dòng/product/month** trong reporting table, khóa duy nhất và đúng kỳ.
- [ ] Có product roster hợp lệ, bao gồm sản phẩm ít hoặc không có đơn nhưng vẫn có chi phí.
- [ ] Có **currency, unit (VND vs m VND), FX policy và thời điểm ghi nhận** thống nhất.
- [ ] Revenue, refunds, variable costs và direct fixed được đối soát cùng ledger policy.
- [ ] Có phân biệt **total allocated profit, profit/order, margin %, pre-common profit và incremental/avoidable profit**.

### 20.2. Cost pools và driver

- [ ] Mọi pool có **GL/cost center source, amount, period, owner và included/excluded accounts**.
- [ ] Không double-count chi phí đã nằm trong variable/direct.
- [ ] Driver được chọn **theo pool** với logic resource usage hoặc quy ước có chủ đích.
- [ ] Không dùng event grain thay vì entity grain (tickets vs ticket updates, orders vs payment events).
- [ ] **Missing vs observed zero** phân biệt, không tự điền 0 khi logging lỗi.
- [ ] Có policy cho driver zero/negative, cost credits, shared entities và unassigned.
- [ ] Có policy rounding deterministic nếu ghi VND nguyên.
- [ ] Có owner/approval và version cho mỗi driver/rule.

### 20.3. Arithmetic và quality checks

- [ ] **Pre-common A/B/C = 100/96/80 m**, tổng 276 m trong fixture.
- [ ] **Support 90 m, platform 30 m**, tổng 120 m.
- [ ] Theo doanh thu: allocated khoảng **48,649/38,919/32,432 m**; ranking **B>A>C**.
- [ ] Theo số đơn: allocated **60/36/24 m**; ranking **B>C>A**.
- [ ] Theo ABC: allocated **28/39/53 m**; ranking **A>B>C**.
- [ ] **Tổng profit sau phân bổ =156 m** trong mọi rule được xét, trừ khi có bucket chưa phân bổ phải cộng lại.
- [ ] **Total profit vs profit/order** có bảng riêng và ghi đơn vị.
- [ ] Không cộng ba scenarios thành một expense.
- [ ] Có reconciliation tới pool GL sau làm tròn.
- [ ] Có tests theo product, scenario, pool, kỳ và rule ID.

### 20.4. Độ nhạy và ra quyết định

- [ ] Có sensitivity report nếu thứ hạng khác khi đổi policy.
- [ ] Đã tính **ngưỡng A/B hòa hạng ≈0,2764** trong ví dụ pha trộn.
- [ ] Có kiểm tra unassigned bucket, lỗi mapping và scenario driver khác.
- [ ] Không hiểu range các policies như CI thống kê.
- [ ] Nếu đóng sản phẩm, đã tính lost contribution và cost **thực sự tránh được**, không dùng allocated cost như savings chắc chắn.
- [ ] Nếu mở rộng, đã tính capacity constraints và marginal cost, không dùng average allocated cost như marginal.
- [ ] Có mô tả giả định và tác động nếu policy thay đổi giữa các kỳ.
- [ ] Finance, Product, Support, Engineering và Data đã review cost behavior.
- [ ] Có quyết định tiếp theo dựa trên **kinh tế thực và mục tiêu kinh doanh**, không chỉ ranking đã phân bổ.

## 21. Mẫu báo cáo cho quản lý sản phẩm và Finance

> **Mục tiêu:** Kiểm tra mức độ nhạy cảm của thứ hạng lợi nhuận sản phẩm với phương pháp phân bổ 120 triệu VND chi phí chung tháng 10/2026, trên cùng revenue và direct costs.
>
> **Quy mô:** Ba sản phẩm A/B/C có tổng 2.000 đơn hợp lệ, doanh thu thuần 740 triệu, biến phí 411 triệu, direct fixed 53 triệu. Lợi nhuận trước common pools là 276 triệu; support pool 90 triệu và platform pool 30 triệu. Lợi nhuận sau hai pools toàn danh mục bằng **156 triệu VND bất kể policy phân bổ**.
>
> **Thứ hạng:** Phân bổ theo doanh thu: **B>A>C**; theo số đơn: **B>C>A**; theo ABC support tickets/compute units: **A>B>C**. A thay đổi từ 40 triệu (orders) lên 72 triệu (ABC), trong khi B tương đối ổn định 57–60 triệu và C dao động 27–56 triệu.
>
> **Diễn giải:** Đây là **tác động của allocation model lên báo cáo sản phẩm**, không phải thay đổi hiệu quả thực hoặc thêm lợi nhuận toàn doanh nghiệp. ABC dùng drivers gần hoạt động hơn nhưng cần xác minh tickets/compute phản ánh đúng mức sử dụng và capacity costs.
>
> **Điểm hành động:** Finance xác thực GL cost pools và policy, Support kiểm tra effort/ticket, Engineering đối soát compute meter, Analytics công bố sensitivity và ranking theo total/per-order. Không đóng C chỉ vì profit sau phân bổ thấp: với giả định độc lập chỉ tránh được 10 triệu chi phí chung, đóng C làm tổng profit giảm khoảng 70 triệu.
>
> **Giới hạn:** Chưa có dữ liệu ngoài mẫu, marginal cost curves, forecast, churn hoặc spillover; bộ số trong bài chỉ để thực hành. Cần phê duyệt quy tắc báo cáo và dùng **avoidable-cost analysis** riêng cho quyết định chiến lược.

Một bản báo cáo hữu ích không chỉ có chữ **“A đứng đầu”**, mà phải nói **đứng đầu theo thước đo nào, phương pháp phân bổ nào, kết quả có ổn định không và vì sao quyết định kinh tế có thể khác ranking**.

## 22. Bài tập thực hành

**Bài A–E** dùng đúng fixture chính ba sản phẩm **A/B/C** trong tháng 10/2026: doanh thu **300/240/200 m VND**, biến phí **180/126/105 m**, direct fixed **20/18/15 m**, orders **1.000/600/400**, support tickets **100/300/500**, compute units **600/300/100**, shared pools **support 90 m** và **platform 30 m**. Các bài **F–H** có phần tình huống độc lập ghi rõ; **không cộng các số ấy vào fixture gốc**.

### Bài A — Xây P&L trước khi phân bổ

1. Tính contribution của A, B, C.
2. Tính profit trước common của từng sản phẩm.
3. Tính tổng revenue, biến phí, direct fixed, contribution và pre-common profit.
4. Sau khi trừ tổng common pools 120 m, tổng profit của danh mục là bao nhiêu?
5. Nếu một báo cáo theo doanh thu ghi tổng profit là 164 m, nó có thể chỉ do cách chọn allocation key khác không?
6. Vì sao **profit trước common** không nhất thiết là profit có thể tránh được khi đóng sản phẩm?

### Bài B — Hai rules gây đảo hạng

1. Phân bổ **120 m** theo tỷ trọng doanh thu 300:240:200. Tính phần trăm, cost và profit cho từng sản phẩm.
2. Xếp hạng **tổng profit** theo doanh thu.
3. Phân bổ cùng **120 m** theo tỷ trọng đơn 1.000:600:400. Tính cost và profit.
4. Xếp hạng tổng profit theo đơn.
5. Chỉ ra sự thay đổi thứ hạng của A và C.
6. Giải thích tại sao **total profit portfolio không đổi**, dù C tăng từ khoảng 47,568 lên 56 m dưới hai rules.

### Bài C — Activity-based costing với hai pools

1. Tính support cost/ticket và platform cost/compute unit.
2. Phân bổ **90 m support** theo tickets 100:300:500.
3. Phân bổ **30 m platform** theo compute units 600:300:100.
4. Tính total allocated ABC và ABC profit cho mỗi sản phẩm.
5. Kiểm tra tổng support, platform, allocated cost và profit.
6. Xếp hạng tổng ABC profit.
7. Cho hai lý do vì sao **ABC vẫn có thể là proxy sai** dù phép tính hoàn toàn reconcile.

### Bài D — Thứ hạng theo tổng và theo đơn

1. Tính pre-common profit/order của A/B/C, ghi rõ **VND/đơn**.
2. Tính ABC profit/order và xếp hạng per-order.
3. So sánh với thứ hạng **tổng ABC profit**.
4. Tính ABC profit margin trên revenue của ba sản phẩm.
5. Nếu muốn đánh giá lợi ích của **một đơn tăng thêm** khi platform capacity còn dư, bạn sẽ dùng profit/order sau phân bổ hay incremental contribution/cost? Vì sao?
6. B có ABC total profit **57 m** và A có **72 m**; vậy tại sao B vẫn có per-order profit lớn hơn A?

### Bài E — Ngưỡng đổi hạng

Giả sử:

\[
A_i(\lambda)=(1-\lambda)A_i^{(\mathrm{revenue})}
+\lambda A_i^{(\mathrm{ABC})}.
\]

1. Tính chênh **profit A−B** tại \(\lambda=0\) và \(\lambda=1\).
2. Giải \(\lambda\) để A và B **hòa hạng**.
3. Dự đoán ai đứng trên tại \(\lambda=0,25\) và \(\lambda=0,30\).
4. Tính tổng allocated cost và profit cả ba sản phẩm tại \(\lambda=0,50\).
5. Ngưỡng này chứng minh \(\lambda=0,30\) là “cách phân bổ tối ưu” không?
6. Đây là **CI thống kê**, **ngưỡng hòa vốn kinh tế** hay **sensitivity threshold của allocation policy**?

### Bài F — Có tickets chưa gán sản phẩm (tình huống độc lập)

Giữ support pool 90 m, nhưng phát hiện thêm **180 tickets hợp lệ chưa map product** ngoài A100/B300/C500. Compute units và platform 30 m không đổi.

1. Tổng support tickets mới là bao nhiêu?
2. Nếu chia support pool theo cả **unassigned bucket**, allocated support cho A/B/C và unassigned là bao nhiêu?
3. Tổng support cost phân bổ **chỉ vào ba sản phẩm** là bao nhiêu?
4. Profit báo ở ba sản phẩm sau support mapping và platform ABC là bao nhiêu **tổng cộng**?
5. Sau khi trừ unassigned bucket, tổng consolidated profit là bao nhiêu?
6. Vì sao gọi product-only profit 171 m là total company profit là sai?
7. Có nên tự phân 15 m unassigned cho A/B/C để dashboard không có “Unknown” không?

### Bài G — Có thể tránh chi phí bao nhiêu khi đóng C? (tình huống quyết định độc lập)

Theo fixture, C có pre-common profit **80 m**; tổng common pool là **120 m** và consolidated profit hiện tại **156 m**. Giả sử đóng C trong tương lai:

- Không còn revenue 200 m và variable cost 105 m của C.
- Direct fixed 15 m của C **tránh được hoàn toàn**.
- **Chỉ 10 m** shared cost thực sự tránh được, phần còn lại vẫn phải trả.
- Không có substitution, exit cost hay ảnh hưởng đến A/B.

1. Tính tổng profit sau khi đóng C.
2. Tính thay đổi profit so với tiếp tục đủ A/B/C.
3. Vì sao không dùng **ABC allocated cost C=53 m** làm khoản tiết kiệm chắc chắn?
4. Nếu shared cost tránh được là **0 m** thay vì 10 m, tác động đóng C là bao nhiêu?
5. Nếu direct fixed 15 m **không tránh được** nhưng shared vẫn tránh được 10 m, tác động đóng C là bao nhiêu?
6. Trong một tình huống khác, sản phẩm D pre-common +8 m, nhận 15 m allocated overhead nhưng chỉ tránh được 2 m overhead khi đóng. Đóng D làm profit tổng tăng hay giảm bao nhiêu? Không cộng D vào fixture.

### Bài H — Đối soát tới VND và phản biện một báo cáo

Tình huống báo cáo của nhóm phân tích:

> “A giảm lợi nhuận từ 72 xuống 40 triệu, tức giảm 32 triệu vì hoạt động kinh doanh yếu đi. Chúng tôi chọn phân bổ theo đơn vì A có nhiều đơn nên phải chịu nhiều overhead, và muốn đóng A để giải phóng 60 triệu chi phí. Bản báo cáo không ghi version, loại 180 tickets chưa có product khỏi denominator, rồi làm tròn tiền mỗi sản phẩm theo VND. Chúng tôi chỉ cần tổng expense gần đúng, không cần đối soát GL.”

Yêu cầu:

1. Nêu ít nhất **tám vấn đề** hoặc giả định cần làm rõ.
2. Nếu phân bổ **120.000.000 VND** theo doanh thu 300:240:200, dùng largest remainder, tiền nguyên VND cho A/B/C là bao nhiêu?
3. Viết một **invariant kiểm toán** cho mỗi cost pool có unassigned bucket.
4. Nếu muốn đổi rule, cần lưu tối thiểu sáu trường metadata hoặc approval nào?
5. Đề xuất cách kiểm tra việc đóng A **không bị quyết định sai do chi phí fixed được phân bổ**.
6. Viết một tóm tắt ba câu gửi Finance/Product, không khẳng định cost behavior hoặc tăng trưởng khi chưa có bằng chứng.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Contribution A \(300-180=120\) m, B \(240-126=114\) m, C \(200-105=95\) m. Pre-common A \(120-20=100\) m, B \(114-18=96\) m, C \(95-15=80\) m. Tổng revenue **740 m**, variable cost **411 m**, direct fixed **53 m**, contribution **329 m**, pre-common **276 m**; common pools **120 m**, nên consolidated profit trong scope **156 m**. Tổng profit 164 m khi cùng input/cost pool không thể chỉ do đổi driver; phải kiểm tra pool, grain, rounding, eligibility, GL và formula. Pre-common không tự bằng avoidable cash flow nếu traceable fixed không cắt được hoặc có substitution/exit cost.

**Bài B.** Revenue weights A \(300/740≈40,5405\%\), B \(240/740≈32,4324\%\), C \(200/740≈27,0270\%\). Cost allocations lần lượt **48,64865/38,91892/32,43243 m**, profits **51,35135/57,08108/47,56757 m**, rank **B>A>C**. Orders weights **50%/30%/20%**, allocations **60/36/24 m**, profits **40/60/56 m**, rank **B>C>A**. A từ **hạng 2 xuống 3**, C từ **hạng 3 lên 2**, B giữ **hạng 1**. Total profit \(276-120=156\) m không đổi vì cùng pool; C được gán ít overhead hơn chứ không phải tự tăng contribution.

**Bài C.** Support rate \(90/900=0,1\) m/ticket = **100.000 VND/ticket**; platform \(30/1000=0,03\) m/compute unit = **30.000 VND/unit**. Support allocations A/B/C **10/30/50 m**, platform **18/9/3 m**, tổng common ABC **28/39/53 m**, profit ABC **72/57/27 m**, rank **A>B>C**. Reconciliation support **90**, platform **30**, total allocated **120**, total pre-common **276**, total profit **156 m**. ABC có thể sai vì tickets khác nhau về handling time/severity và platform có fixed capacity/compute meter không đo storage/egress; allocation rate không chứng minh marginal cost.

**Bài D.** Pre-common profit/order A **100.000 VND**, B **160.000 VND**, C **200.000 VND**. ABC profit/order A \(72\text{ m}/1000=\) **72.000 VND**, B \(57\text{ m}/600=\) **95.000 VND**, C \(27\text{ m}/400=\) **67.500 VND** ⇒ **B>A>C**, khác tổng ABC profit **A>B>C**. ABC profit margins A **24%**, B **23,75%**, C **13,5%**. Quyết định thêm đơn dùng **incremental revenue − incremental variable/capacity costs**; fully allocated fixed/shared overhead không nhất thiết tăng theo mỗi đơn. A có 1.000 orders, B chỉ 600 nên total profit A cao hơn dù profit/order B cao hơn.

**Bài E.** \(P_A^{(R)}-P_B^{(R)}=-212/37\approx-5,72973\) m; \(P_A^{(ABC)}-P_B^{(ABC)}=+15\) m. Hòa hạng:
\[
\lambda^\star=\frac{212/37}{15+212/37}
=\frac{212}{767}\approx0{,}2764.
\]
Ở \(\lambda=0,25\): **B>A** (A khoảng 56,5135 m, B khoảng 57,0608 m). Ở \(\lambda=0,30\): **A>B** (A khoảng 57,5459 m, B khoảng 57,0568 m). Với \(\lambda=0,5\), total allocated cost vẫn **120 m**, total profit **156 m**. Ngưỡng là **sensitivity threshold của phương pháp kế toán**, không là CI thống kê, không là ngưỡng ROI, và không chứng minh 0,30 tối ưu.

**Bài F.** Tổng tickets mới **900+180=1.080**. Support allocations: A \(90×100/1080≈8,3333\) m, B \(90×300/1080=25\) m, C \(90×500/1080≈41,6667\) m, unassigned \(90×180/1080=15\) m. Tổng support phân vào products **75 m**, platform phân cho products vẫn **30 m**. Product-only profit \(276−75−30=\) **171 m**. Sau khi trừ unassigned cost 15 m: **consolidated profit 156 m**. Nếu xóa 180 tickets khỏi mẫu số, nguồn lỗi mapping bị ẩn; còn nếu giữ nhưng không trừ 15 m, báo cáo profit bị thổi phồng. Không ép phân unassigned cho sản phẩm khi chưa có evidence/policy.

**Bài G.** Nếu C mất pre-common profit 80 m, shared cost chỉ tránh 10 m: tiếp tục **156 m**, đóng C \((100+96)-(120-10)=86\) m, chênh **−70 m**. ABC allocated C53 m chỉ là chia pool, không phải savings thực. Nếu tránh **0 m** shared, đóng C cho profit \(196-120=76\) m ⇒ **−80 m**. Nếu direct fixed C15 m **không tránh được** nhưng common tránh 10 m, đóng C cho profit \(196-15-110=71\) m ⇒ **−85 m**. Ca D độc lập: pre-common +8 m, allocated 15 m làm reported profit −7 m, nhưng chỉ tránh 2 m overhead ⇒ đóng làm tổng profit **giảm 6 m** (−8+2), không tăng 7 m.

**Bài H.** Các vấn đề: (1) A giảm 32 m **do rule**, không chứng minh vận hành kém; (2) revenue/variable/direct/common totals giữ nguyên; (3) orders có thể không phải driver hợp lý cho support/cloud; (4) 60 m allocated **không chắc avoidable** khi đóng A; (5) không giữ pre-common/incremental scenario; (6) loại 180 tickets unmapped che data quality; (7) không báo unassigned cost; (8) không version và reconciliation GL; (9) rounding không xử lý remainder; (10) thiếu time grain/currency/product eligibility; (11) thiếu cost-driver evidence và approval; (12) nhầm total vs per-order ranking. Largest remainder allocation của **120.000.000 VND** theo 300:240:200 là A **48.648.649**, B **38.918.919**, C **32.432.432**, tổng đúng 120.000.000. Invariant: **sum allocated to products + unallocated bucket = cost pool GL**, ở từng pool/kỳ/version. Metadata tối thiểu: **period, cost_pool_id, driver type/definition, data source, numerator/denominator, policy_version, valid_from, approved_by, currency, rounding_rule, publication/restatement flag**. Trước khi đóng A, ước lượng lost revenue, avoidable variable/direct fixed/shared, exit costs, substitution, capacity effects và ROI theo decision horizon. Tóm tắt mẫu: “Theo cùng cost pools 120 triệu, A có profit 72 triệu ở ABC nhưng 40 triệu khi chia theo đơn; chênh 32 triệu là tác động phân bổ, không phải hiệu quả hoạt động đã đổi. Tổng profit danh mục vẫn 156 triệu và 180 tickets chưa map cần hiển thị trong unassigned bucket. Hãy xác nhận drivers với Finance/Support/Engineering và xây mô hình avoidable cash flows trước khi quyết định đóng A.”

</details>

## 23. Ghi nhớ

- **Chi phí chung được phân bổ không đồng nghĩa chi phí có thể tránh được.** Doanh nghiệp có thể thay đổi cách chia pool mà không tăng/giảm tổng hóa đơn.
- **Cùng input trong fixture:** revenue **740 m**, variable costs **411 m**, direct fixed **53 m** ⇒ pre-common profit **276 m**; support **90 m** + platform **30 m** ⇒ **consolidated profit 156 m**, bất kể ba allocation policies.
- **Ranking total profit đảo chiều:** doanh thu **B>A>C**, số đơn **B>C>A**, ABC **A>B>C**. Đây là khác biệt do rule, không chứng minh sản phẩm thực sự tăng/giảm performance.
- **ABC dùng cost drivers riêng từng pool:** tickets **100/300/500** chia support 90 m; compute **600/300/100** chia platform 30 m ⇒ allocated cost A/B/C **28/39/53 m**.
- **Total profit khác profit/order:** theo ABC, tổng **A>B>C** nhưng trên mỗi đơn **B>A>C**.
- **Sensitivity threshold revenue–ABC:** A/B đổi hạng tại \(\lambda\approx0,2764\). Đây là độ nhạy theo giả định kế toán, **không phải p-value hay confidence interval**.
- **Tổng profit phải reconcile:** nếu còn 180 tickets chưa map, giữ **unassigned support cost 15 m**; product-only report có thể là 171 m nhưng consolidated phải trừ unassigned để còn **156 m**.
- **Driver quality là điều kiện cần:** không đếm ticket updates thay tickets, không JOIN raw event tables để tạo duplicates, không fill missing driver=0 vô căn cứ.
- **Rounding tới VND cần policy:** phân bổ doanh thu 120.000.000 VND cho A/B/C theo largest remainder là **48.648.649 / 38.918.919 / 32.432.432 VND**.
- **Đóng sản phẩm phải xét phản thực:** nếu đóng C mất pre-common +80 m nhưng chỉ tránh 10 m common cost, profit danh mục **giảm 70 m**, không được cho rằng sẽ tiết kiệm cả 53 m ABC allocated.
- **Một quy tắc đúng số học chưa chắc đúng hành vi chi phí:** cần owner, GL, cost-driver evidence, data cutoff, policy version và impact report khi thay đổi.

Trước khi dùng bảng profitability để ưu tiên hoặc đóng một sản phẩm, hãy hỏi: **“Đây là lợi nhuận theo phương pháp phân bổ nào, thứ hạng có bền vững khi đổi driver không, và bao nhiêu chi phí thực sự sẽ thay đổi nếu quyết định kinh doanh được thực hiện?”**










