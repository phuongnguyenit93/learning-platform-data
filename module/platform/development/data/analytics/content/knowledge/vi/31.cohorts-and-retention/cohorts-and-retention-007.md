# Phân tích churn theo khách hàng, tài khoản hoặc doanh thu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **churn của khách hàng (customer/logo churn)**, **churn của tài khoản (account churn)**, **churn của người dùng/seat**, **gross revenue churn**, **net revenue churn** và **retention doanh thu**.
2. Chốt đúng **đơn vị phân tích, mẫu số đầu kỳ, định nghĩa active/paid, kỳ đo và quan hệ customer–account** trước khi tính tỷ lệ.
3. Tính **account churn rate, customer churn rate, customer retention rate, gross revenue retention (GRR), net revenue retention (NRR)**, cùng các thành phần **lost, contraction, expansion, new, reactivation** trong MRR bridge.
4. Giải thích tại sao một doanh nghiệp có **MRR tổng cuối kỳ bằng đầu kỳ** vẫn có thể chịu churn cao và cần thay đổi chiến lược giữ chân.
5. Phân biệt **mất toàn bộ khách hàng** với **một workspace của khách hàng đóng**, hoặc **giảm giá trị thuê bao**; tránh tự đồng nhất hai loại.
6. Tạo cohort và theo dõi churn theo **tuổi cohort, kỳ đăng ký, phân khúc và thời điểm đủ quan sát**; nhận diện **right censoring, reactivation, account merge, pricing change** và khác biệt chu kỳ thanh toán.
7. Xây bộ tính và đối soát bằng **Python/pandas** hoặc **R/base R**, có assertions cho đối chiếu MRR đầu/cuối kỳ.
8. Đưa ra khuyến nghị kinh doanh dựa trên **cơ cấu khách hàng rời đi, MRR bị ảnh hưởng, chất lượng dữ liệu và giới hạn suy luận**, không chỉ một tỷ lệ churn thấp/cao.

Trong chương **Cohort và giữ chân** của module **DATA_ANALYTICS**, việc phân tích churn phục vụ quy trình chuyển **câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu**; dùng **Python hoặc R** để khám phá, kiểm tra, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Bài này tập trung vào một câu hỏi rất thường gặp:

> **“Chúng ta đang mất bao nhiêu khách hàng, bao nhiêu tài khoản, hay bao nhiêu doanh thu — và vì sao ba câu trả lời có thể rất khác nhau?”**

**Lưu ý:** Mọi tên khách hàng, ID và số liệu trong bài là **ví dụ giả định hoàn toàn nhằm dạy phương pháp**, không phải dữ liệu thực của bất kỳ doanh nghiệp hoặc nền tảng nào.

## 1. Churn không có một định nghĩa duy nhất

**Churn** mô tả một trạng thái rời bỏ, ngừng trả tiền hoặc mất một mức sử dụng/giá trị theo **định nghĩa đã công bố**, ở một **đơn vị phân tích** và **khoảng thời gian** cụ thể. Khái niệm này chỉ hữu ích khi biết rõ **ai/cái gì được theo dõi**.

### 1.1. Những đơn vị hay bị gọi chung là “khách hàng”

| Đơn vị | Một hàng đại diện cho | Trạng thái churn có thể định nghĩa | Câu hỏi hợp lý |
| --- | --- | --- | --- |
| **Người dùng (user)** | Một user_id của một con người hoặc định danh người dùng | Không còn hoạt động meaningful trong cửa sổ/không còn quyền truy cập | Bao nhiêu người ngừng sử dụng? |
| **Tài khoản (account/workspace)** | Một account_id hoặc workspace có gói dịch vụ | Đầu kỳ có MRR dương, cuối kỳ MRR bằng 0 | Bao nhiêu tài khoản trả phí ngừng trả tiền? |
| **Khách hàng (customer/legal entity)** | Một customer_id, tổ chức/hộ/đơn vị trả tiền | Đầu kỳ có tổng MRR dương qua các account, cuối kỳ tổng bằng 0 | Bao nhiêu khách hàng trả phí rời bỏ hoàn toàn? |
| **Doanh thu (revenue)** | Giá trị MRR từ nhóm thuê bao đầu kỳ | MRR mất hẳn hoặc giảm, sau khi xét mở rộng | Mất bao nhiêu giá trị thuê bao đã có? |
| **Hợp đồng/subscription** | Một subscription_id | Gói/hợp đồng hết hiệu lực, hủy hoặc không gia hạn | Bao nhiêu hợp đồng bị chấm dứt? |
| **Chỗ/seat/license** | Một seat được phân bổ hoặc thanh toán | Số seat paid giảm | Bao nhiêu đơn vị quyền dùng giảm đi? |

**Không phải mọi “customer” đều bằng một “account”.** Một khách hàng doanh nghiệp có thể duy trì nhiều workspace hoặc chi nhánh. Một workspace có thể có nhiều người dùng. Một hợp đồng có thể bao phủ nhiều workspace. Phải xác định **khóa định danh và cơ chế ánh xạ** trước khi phân tích.

### 1.2. Paid churn khác activity churn

Một người dùng có thể không đăng nhập 30 ngày vì đã giải quyết xong nhu cầu, nhưng tài khoản doanh nghiệp vẫn gia hạn gói. Ngược lại, khách hàng có thể mất quyền trả phí hôm nay nhưng vẫn được quyền truy cập đến ngày kết thúc chu kỳ billing.

| Loại | Tín hiệu | Khi nào hữu ích? | Hạn chế |
| --- | --- | --- | --- |
| **Paid/subscription churn** | MRR về 0, subscription không còn paid | Doanh thu định kỳ, quản lý gia hạn | Có thể trễ hơn quyết định hủy |
| **Contract cancellation** | Khách đã gửi yêu cầu hủy | Dự báo pipeline rời bỏ | Có thể hủy trong tương lai, vẫn active đến paid-through date |
| **Product/activity churn** | Không có meaningful use trong n ngày | Sức khỏe sử dụng | Ngưỡng n tùy chu kỳ nhu cầu, không mặc nhiên là paid loss |
| **Seat churn** | Số licensed/active seats giảm | Adoption trong tài khoản lớn | Một customer có thể tăng MRR dù giảm seats do giá đổi |
| **Revenue churn** | Giá trị MRR của base cohort giảm | Tăng trưởng và retention kinh tế | Cần phân loại price/FX/discount và expansion |

**Không dùng ngưỡng 30 ngày không hoạt động cho mọi sản phẩm.** Với dịch vụ có nhu cầu theo mùa hoặc một lần, “không quay lại” có thể là **thành công khi người dùng đã giải quyết mục tiêu**. Cần định nghĩa meaningful use và chu kỳ tự nhiên trước khi áp nhãn.

### 1.3. “Churn kỳ này” phải có mốc thời gian

Ví dụ tài chính của bài sử dụng:

- **Đầu kỳ:** snapshot lúc **2026-10-01 00:00 UTC**.
- **Cuối kỳ:** snapshot lúc **2026-11-01 00:00 UTC**.
- **Đơn vị doanh thu:** đơn vị tiền quy ước/tháng (giả định), gọi tắt **MRR**; không phải doanh thu nhận tiền mặt trong tháng.
- **Active paid:** MRR được chuẩn hóa theo tháng **lớn hơn 0** tại snapshot và thỏa hợp đồng gói đang hiệu lực.
- **Base cohort:** những tài khoản/khách hàng có MRR đầu kỳ > 0.
- **New logo:** tài khoản/khách hàng không thuộc base cohort, mới trả phí vào cuối kỳ.
- **Không có reactivation trong bộ số chính** để giữ ví dụ tự nhất quán.

Một tỷ lệ churn không kèm **kỳ, đơn vị và mẫu số** thường không đủ để đưa vào dashboard hoặc so qua các nhóm.

## 2. Bộ dữ liệu giả định: 6 khách hàng và 8 tài khoản đầu kỳ

Giả sử một dịch vụ đăng ký B2B có **8 workspace/tài khoản trả phí** đầu tháng 10, thuộc **6 khách hàng/tổ chức**. Một khách hàng có thể có **2 account**. Mỗi tài khoản mang MRR riêng, không có trùng doanh thu.

### 2.1. Bảng account-level của cohort đầu kỳ

| Account | Customer | MRR 01/10 | MRR 01/11 | Biến động | Trạng thái account |
| --- | --- | ---: | ---: | ---: | --- |
| **A01** | **C01** | 100 | 150 | +50 | Expansion |
| **A02** | **C01** | 200 | 0 | −200 | **Churn account** |
| **A03** | **C02** | 120 | 120 | 0 | Stable |
| **A04** | **C03** | 80 | 0 | −80 | **Churn account** |
| **A05** | **C04** | 150 | 100 | −50 | Contraction |
| **A06** | **C04** | 50 | 50 | 0 | Stable |
| **A07** | **C05** | 250 | 300 | +50 | Expansion |
| **A08** | **C06** | 50 | 0 | −50 | **Churn account** |
| **Tổng base** | **6 customers** | **1.000** | **720** | **−280** | **8 → 5 paid accounts** |

**Đối soát đầu kỳ:** 100+200+120+80+150+50+250+50 = **1.000 MRR**.

**Đối soát cuối kỳ trên base:** 150+0+120+0+100+50+300+0 = **720 MRR**.

**Tài khoản churn:** A02, A04, A08 — **3 account**. Nhưng C01 vẫn trả **150 MRR** qua A01, nên **C01 chưa phải một khách hàng churn hoàn toàn**.

### 2.2. Hai khách hàng/tài khoản mới trong kỳ

Để phân biệt **retention** với **tăng trưởng từ khách hàng mới**, giả sử thêm:

| Account mới | Customer mới | MRR đầu kỳ | MRR cuối kỳ | Loại tăng trưởng |
| --- | --- | ---: | ---: | --- |
| **A09** | **C07** | 0 | **180** | New |
| **A10** | **C08** | 0 | **100** | New |
| **Tổng new** | **2 customers** | **0** | **280** | **New MRR 280** |

Hai account này **không nằm trong mẫu số 8 account đầu kỳ** khi tính churn trong tháng 10, dù hiện diện ở snapshot cuối kỳ. Tương tự, **C07, C08 không thuộc 6 customer đầu kỳ**.

### 2.3. Tổng quan trước và sau

| Chỉ số | Đầu kỳ | Cuối kỳ | Ghi chú |
| --- | ---: | ---: | --- |
| **Paid accounts đang active** | **8** | **7** | 5 retained base + 2 new |
| **Paid customers đang active** | **6** | **6** | 4 retained base + 2 new |
| **MRR của base cohort** | **1.000** | **720** | Retention của nhóm cũ |
| **MRR từ khách hàng mới** | **0** | **280** | Acquisition |
| **Tổng MRR đang active** | **1.000** | **1.000** | Không đổi, nhưng churn hiện hữu |

**Điểm dễ đánh lừa:** Số khách hàng active **6 → 6**, tổng MRR **1.000 → 1.000**, nhưng vẫn có khách hàng churn và có **280 MRR net loss từ base** được bù bằng khách mới. Vì vậy chỉ theo dõi **net change của total MRR** sẽ che sức khỏe retention.

## 3. Churn theo tài khoản (account/logo churn)

### 3.1. Định nghĩa account churn cuối kỳ

Với \(A_0\) là tập account **có MRR > 0 tại đầu kỳ**, đặt:

\[
\mathrm{AccountChurnRate}
=\frac{
\#\{a\in A_0:\ \mathrm{MRR}_{a,1}=0\}
}{
\#A_0
}.
\]

Giả định account không bị migration/merge khiến ID biến mất; nếu có cần mapping business entity phù hợp.

Trong ví dụ:

\[
\boxed{
\mathrm{AccountChurnRate}
=\frac{3}{8}=37{,}50\%.
}
\]

Account retention:

\[
\boxed{
\mathrm{AccountRetention}
=\frac{5}{8}=62{,}50\%.
}
\]

**Đúng cách diễn đạt:** “3 trong 8 tài khoản trả phí đầu kỳ không còn MRR vào cuối kỳ.” **Không** diễn giải thành “37,5% khách hàng/tổ chức đã rời bỏ” vì một customer có thể có nhiều accounts.

### 3.2. Vì sao mẫu số là 8, không phải 10 hoặc 7?

- **8:** số account trả phí tại đầu kỳ, đúng tập có **nguy cơ churn**.
- **10:** tổng số **distinct accounts từng xuất hiện** khi gộp snapshot đầu/cuối, chứa hai account mới; không phải base cohort.
- **7:** số account active cuối kỳ, là **stock tại cuối kỳ**, không phải số ở trạng thái có nguy cơ ban đầu.

Chia 3/10 = 30% hay 3/7≈42,86% là **trộn mẫu số** và không trả lời “bao nhiêu account trả phí đầu kỳ rời đi trong kỳ?”.

### 3.3. Khi nào account churn có giá trị?

Một workspace có thể có:

- Cấu hình riêng, admin riêng, nhóm người dùng riêng.
- Một subscription hoặc mức giá riêng.
- Dữ liệu/tài nguyên riêng cần được migrate khi đóng workspace.

Khi theo dõi **sức khỏe từng workspace**, 3/8 là hữu ích. Nhưng với **customer success**, tài khoản C01 A02 đóng có thể chỉ là **hợp nhất workspace** sang A01 thay vì mất khách hàng, một tình huống cần phân loại thêm.

**Không tự xác định nguyên nhân churn chỉ từ MRR_end=0**: cần subscription logs, cancellation reason, migration, billing failures, contract end.

## 4. Churn theo khách hàng (customer/logo churn)

### 4.1. Tổng hợp MRR theo customer_id trước khi xét churn

Một khách hàng có thể sở hữu nhiều accounts:

\[
\mathrm{CustomerMRR}_{c,t}
=\sum_{a:\,\mathrm{customer}(a,t)=c}
\mathrm{AccountMRR}_{a,t}.
\]

Trong bộ số liệu này, mapping account→customer cố định qua hai snapshot; ngoài thực tế cần **effective-dated customer mapping** để tránh chuyển account sang tổ chức khác ở thời điểm hiện tại làm thay đổi lịch sử.

| Customer | Account đầu kỳ | MRR 01/10 | MRR 01/11 (base) | Customer status |
| --- | --- | ---: | ---: | --- |
| **C01** | A01 + A02 | **300** | **150** | **Retained**, contraction |
| **C02** | A03 | **120** | **120** | Retained, stable |
| **C03** | A04 | **80** | **0** | **Customer churn** |
| **C04** | A05 + A06 | **200** | **150** | Retained, contraction |
| **C05** | A07 | **250** | **300** | Retained, expansion |
| **C06** | A08 | **50** | **0** | **Customer churn** |
| **Tổng base** | 8 accounts | **1.000** | **720** | 6 → 4 retained customers |

C01 có A02 churn, nhưng A01 vẫn đóng góp 150 MRR. Đây là ví dụ then chốt để phân biệt **mất tài khoản** và **mất khách hàng**.

### 4.2. Customer churn rate

Với \(C_0\) là tập customer trả tiền đầu kỳ:

\[
\boxed{
\mathrm{CustomerChurnRate}
=
\frac{
\#\{c\in C_0:\mathrm{CustomerMRR}_{c,1}=0\}
}{
\#C_0
}.
}
\]

Chỉ C03 và C06 ngừng trả tiền hoàn toàn:

\[
\boxed{
\mathrm{CustomerChurnRate}
=\frac{2}{6}\approx33{,}33\%.
}
\]

Customer retention:

\[
\boxed{
\mathrm{CustomerRetention}
=\frac{4}{6}\approx66{,}67\%.
}
\]

**Customer churn 33,33% khác account churn 37,50%.** Chênh lệch không phải lỗi tính toán: **mẫu số và khái niệm “rời bỏ hoàn toàn” đã khác nhau**.

### 4.3. Customer churn không phải “số tài khoản mất / số khách hàng”

Phép chia **3/6 = 50%** không có ý nghĩa chuẩn cho customer churn trong ví dụ, vì tử số là **accounts**, mẫu số là **customers**. Đây là lỗi đổi grain giữa tử số và mẫu số, tương tự trộn số session với số user ở conversion funnel.

### 4.4. Khách hàng đang dùng nhưng MRR thu hẹp

C01 và C04 **không churn logo**, nhưng MRR giảm:

- C01: **300 → 150**, giảm **150 MRR**.
- C04: **200 → 150**, giảm **50 MRR**.

Nếu chỉ theo dõi **customer logo retention 4/6**, ta không thấy **200 MRR contraction** nằm ở những khách hàng vẫn còn trả tiền. Đó là lý do revenue-based metrics cần đi cùng logo churn.

## 5. Revenue churn: doanh thu mất, co hẹp và mở rộng

### 5.1. MRR là gì?

**Monthly Recurring Revenue (MRR)** trong bài là giá trị thuê bao lặp lại được quy đổi theo tháng tại một snapshot, **không phải cash received hoặc recognized accounting revenue**. Ví dụ:

- Gói monthly 120 đơn vị/tháng ⇒ MRR 120.
- Gói annual 1.200 đơn vị/năm ⇒ normalized MRR 100, **nếu** hợp đồng metric quy đổi đều 12 tháng.
- Phí setup một lần, thuế, khoản bồi hoàn và transaction fees không nên tự trộn vào subscription MRR.

Trong production, quy tắc xử lý **discount, proration, taxes, currency conversion, refunds, late invoices, credit notes, grace periods, paused status** phải được định nghĩa trước. Nếu sản phẩm không có thuê bao định kỳ, thay MRR bằng một metric doanh thu/hành vi phù hợp chứ không ép mọi giao dịch thành MRR.

### 5.2. Thành phần revenue bridge

Với base cohort đầu kỳ:

- **Lost/churned MRR:** MRR đầu kỳ của entity rời bỏ hoàn toàn cuối kỳ.
- **Contraction MRR:** mức giảm MRR ở entity vẫn retained.
- **Expansion MRR:** mức tăng MRR ở entity vẫn retained.
- **New MRR:** MRR đến từ new customers không thuộc base đầu kỳ.
- **Reactivation MRR:** doanh thu từ khách từng rời rồi quay lại, cần rule riêng; trong fixture **=0**.

**Cực kỳ quan trọng:** Ba thành phần **lost/contraction/expansion** sẽ khác nhau nếu entity là **account** hoặc **customer**, ngay khi tổng **net change của base MRR** bằng nhau.

### 5.3. Account-level revenue bridge

Tổng từ 8 account base:

- Lost MRR account A02, A04, A08: \(200+80+50=\boxed{330}\).
- Contraction MRR account A05: \(\boxed{50}\).
- Expansion MRR account A01 và A07: \(50+50=\boxed{100}\).

Đối soát:

\[
\boxed{
1.000-330-50+100=720.
}
\]

Nếu business contract định nghĩa **revenue churn tại account grain**:

\[
\mathrm{GrossRevenueChurn}_{acct}
=\frac{330+50}{1.000}
=\boxed{38\%}.
\]

\[
\mathrm{NetRevenueChurn}_{acct}
=\frac{330+50-100}{1.000}
=\boxed{28\%}.
\]

**GRR tại account grain:** \(100\%-38\%=62\%\).

**NRR tại account grain:** \(100\%-28\%=72\%\).

### 5.4. Customer-level revenue bridge

Nếu aggregate lên **customer** trước khi tính các loại thay đổi:

- Lost customer MRR: C03 80 + C06 50 = \(\boxed{130}\).
- Contraction trong retained customers: C01 150 + C04 50 = \(\boxed{200}\).
- Expansion trong retained customers: C05 50 = \(\boxed{50}\).

Đối soát:

\[
\boxed{
1.000-130-200+50=720.
}
\]

Khi tính **gross revenue churn ở customer grain**:

\[
\boxed{
\mathrm{GrossRevenueChurn}_{cust}
=\frac{130+200}{1.000}
=33\%.
}
\]

\[
\boxed{
\mathrm{NetRevenueChurn}_{cust}
=\frac{130+200-50}{1.000}
=28\%.
}
\]

**GRR customer-level = 67%**, còn **NRR customer-level = 72%**.

### 5.5. Tại sao GRR khác nhau, NRR giống nhau?

Đây là một trong những điểm dễ sai nhất:

| Chỉ số | Tại account grain | Tại customer grain |
| --- | ---: | ---: |
| **Base MRR** | 1.000 | 1.000 |
| **Lost/churned MRR** | **330** | **130** |
| **Contraction MRR** | **50** | **200** |
| **Expansion MRR** | **100** | **50** |
| **Gross revenue churn** | **38%** | **33%** |
| **GRR** | **62%** | **67%** |
| **Net revenue churn** | **28%** | **28%** |
| **NRR** | **72%** | **72%** |

Ví dụ C01:

- Ở **account grain**, A02 mất **200** nhưng A01 tăng **50** ⇒ lost 200 và expansion 50.
- Ở **customer grain**, C01 từ **300 xuống 150** ⇒ **contraction 150** (không phải lost customer).

Tổng \(720-1.000=-280\) vẫn vậy, nên **NRR 72% bất biến với cách chia account/customer trong fixture**. Nhưng khi tách các phần dương/âm **trước hoặc sau tổng hợp**, **gross retention và lost/contraction/expansion sẽ đổi**. Chưa xác định grain mà so GRR của hai đội là so **hai metric contracts khác nhau**.

Không có một “GRR đúng mọi nơi” chỉ theo tên; phải công bố unit/customer mapping và cách tính. Trong nhiều tổ chức SaaS, **customer-level GRR/NRR** là cách theo dõi kinh tế khách hàng, nhưng nếu hợp đồng thương mại là ở workspace level có thể cần trình bày song song.

## 6. Công thức GRR, NRR và net revenue churn

### 6.1. Chuẩn hóa ký hiệu theo **một grain đã chọn**

Cho base cohort \(B_0\) gồm các entity có MRR đầu kỳ dương. Đặt:

\[
M_0=\sum_{i\in B_0}m_{i,0},\quad
M_1^{(base)}=\sum_{i\in B_0}m_{i,1}.
\]

Chia thành các phần **Lost** \(L\), **Contraction** \(C\), **Expansion** \(E\), với:

\[
\boxed{
M_1^{(base)}=M_0-L-C+E.
}
\]

Khi đó:

\[
\boxed{
\mathrm{GRR}=\frac{M_0-L-C}{M_0}
}
\qquad
\boxed{
\mathrm{NRR}=\frac{M_0-L-C+E}{M_0}.
}
\]

\[
\boxed{
\mathrm{GrossRevenueChurn}=\frac{L+C}{M_0}
}
\qquad
\boxed{
\mathrm{NetRevenueChurn}=\frac{L+C-E}{M_0}.
}
\]

Nếu \(M_0>0\):

\[
\mathrm{GRR}=1-\mathrm{GrossRevenueChurn},
\qquad
\mathrm{NRR}=1-\mathrm{NetRevenueChurn}.
\]

**GRR không cao hơn 100%** với quy tắc bỏ expansion; **NRR có thể vượt 100%** nếu expansion lớn hơn lost+contraction. Net revenue churn tương ứng có thể **âm**, điều đó nghĩa là base cohort tăng MRR ròng chứ không phải dữ liệu lỗi.

### 6.2. New MRR không thuộc numerator của NRR

Bridge của tổng MRR:

\[
\boxed{
\mathrm{MRR}_{end}
=M_0-L-C+E+\mathrm{NewMRR}+\mathrm{ReactivationMRR}
}
\]

trong trường hợp các thành phần được định nghĩa loại trừ nhau và không có điều chỉnh riêng khác.

Với fixture ở customer grain:

\[
1.000-130-200+50+280+0
=\boxed{1.000}.
\]

Tổng MRR **không đổi**, nhưng:

\[
\boxed{
\mathrm{NRR}=\frac{720}{1.000}=72\%.
}
\]

Một công thức **sai** là:

\[
\frac{\mathrm{MRR}_{end,\ all}}{\mathrm{MRR}_{start,\ all}}
=1.000/1.000=100\%
\quad\text{rồi gắn nhãn “NRR 100%”.}
\]

Tỷ số all-company MRR qua hai mốc **bao gồm khách hàng mới**, vì vậy không đo **net retention của base cohort**.

### 6.3. Re-activation cần chính sách riêng

Một khách hàng C09 có MRR tháng 8 =100, tháng 9 =0, tháng 10 =80:

- Nếu **đầu tháng 10 MRR=0**, C09 **không thuộc base paid đầu tháng 10**.
- Tháng 10 có thể ghi **reactivation MRR=80**, không phải expansion của một retained base customer.
- Muốn phân tích **win-back rate**, mẫu số phải là một tập khách hàng đã churn trước đó, với eligibility/at-risk/cửa sổ xác định.

Đây là **tình huống phụ độc lập**, không cộng C09 vào ví dụ 8 account/6 customers chính. Nếu sản phẩm có churn rồi reactivation **trong cùng một tháng**, snapshot chỉ nhìn đầu/cuối có thể che chuyển trạng thái; cần event-level lifecycle.

### 6.4. Logo churn không có trọng số MRR

Về mặt “số logo”, mỗi customer thường đóng góp **1 customer**, bất kể doanh thu. Điều này có ích cho đo số quan hệ khách hàng còn tồn tại, nhưng:

- Mất 1 customer 500 MRR khác mất 1 customer 20 MRR.
- Mất một account nhiều users khác mất một workspace thử nghiệm nhỏ.
- Churn logo có thể giảm nhưng MRR churn tăng nếu nhóm rời đi tập trung ở customer lớn.

Vì vậy nên báo **logo churn và revenue churn song song**, không coi chỉ số nào tự thay cho chỉ số kia.

## 7. Từ hai snapshot sang cohort retention

### 7.1. Churn rate theo kỳ khác retention kể từ lần đầu

Hai snapshot 01/10→01/11 cho ta **one-period churn** của base tại 01/10. Nếu muốn biết:

> “Khách hàng đăng ký tháng 1 có khả năng vẫn trả tiền sau 1, 2, 3 tháng ra sao?”

ta cần **cohort theo tháng bắt đầu** và một trục **tuổi cohort**. Khách hàng đăng ký tháng 1 và tháng 3 không được đánh giá retention ở mốc tuổi giống nhau nếu chưa đủ lịch quan sát.

Ví dụ **độc lập** với case 8 accounts ở trên; đừng cộng số vào MRR bridge chính. Giả sử quần thể là các customer lần đầu trả phí trong các tháng 1–3/2026, không có reactivation trong ba dòng để minh họa survival.

| Cohort mới | Số customer tại M0 | Active tại M1 | Active tại M2 | Active tại M3 |
| --- | ---: | ---: | ---: | ---: |
| **01/2026** | **100** | **80** | **60** | **50** |
| **02/2026** | **80** | **72** | **56** | **N/A — chưa đủ kỳ** |
| **03/2026** | **120** | **96** | **N/A — chưa đủ kỳ** | **N/A — chưa đủ kỳ** |

**Cutoff:** snapshot cuối cùng là **2026-04-01 00:00 UTC**. Theo định nghĩa:

- **M0:** đầu tháng customer bắt đầu paid.
- **M1:** snapshot chính xác một tháng sau cohort.
- **M2:** hai tháng sau.
- **M3:** ba tháng sau.

Vì vậy cohort 01/2026 đã đủ M3 (snapshot 01/04), 02/2026 đủ M2 (01/04), còn 03/2026 mới đủ M1 (01/04). Không điền những ô chưa mature bằng 0%.

### 7.2. Cumulative customer retention theo tuổi cohort

Với cohort \(c\) có \(N_{c,0}\) khách hàng mới tại M0:

\[
\boxed{
\mathrm{CumulativeRetention}_{c,m}
=\frac{N_{c,m}}{N_{c,0}}.
}
\]

Từ bảng:

| Cohort | M0 | M1 | M2 | M3 |
| --- | ---: | ---: | ---: | ---: |
| **01/2026** | **100%** | **80%** | **60%** | **50%** |
| **02/2026** | **100%** | **90%** | **70%** | **N/A** |
| **03/2026** | **100%** | **80%** | **N/A** | **N/A** |

Nếu retention ở đây định nghĩa là **chưa từng churn kể từ M0** (survival của lần đăng ký đầu) và không cho reactivation “xóa lịch sử churn”, đường theo cohort **không tăng**. Nếu metric lại là **“đang active tại snapshot”**, người đã churn rồi reactivated có thể trở lại numerator khiến đường **tăng**; lúc ấy không thể mặc định đó là survival curve monotone.

### 7.3. Period churn/hazard có mẫu số khác cumulative churn

Với cohort tháng 1:

- **M1 cumulative retention:** 80/100 = **80%**.
- **M2 cumulative retention:** 60/100 = **60%**.
- **M3 cumulative retention:** 50/100 = **50%**.

Nhưng chuyển tiếp:

\[
\mathrm{Retention}_{M1\to M2}
=\frac{60}{80}=\boxed{75\%},
\]

\[
\mathrm{Churn}_{M1\to M2}
=\frac{80-60}{80}=\boxed{25\%}.
\]

**Không viết “M2 churn =40%, tức tháng thứ hai mất 40%”**. \(40\%=1-60/100\) là **cumulative churn từ M0**, trong khi churn riêng giai đoạn M1→M2 là **25% trên những customer vẫn at risk tại M1**.

### 7.4. Weighted cohort aggregation

Ví dụ M1 của ba cohort đều đã mature:

\[
\mathrm{M1RetentionAllMatureCohorts}
=\frac{80+72+96}{100+80+120}
=\frac{248}{300}
\approx\boxed{82{,}67\%}.
\]

Mean không trọng số của 80%, 90%, 80% là **83,33%**, phản ánh một **trung bình cohort ngang trọng số**, không phải xác suất retention trên một customer được chọn ngẫu nhiên từ tổng 300. Hai metric trả lời hai câu hỏi khác nhau. Hãy công bố **trọng số/cohort population** thay vì chỉ ghi “retention M1”.

Không được tính M2 của March như 0 rồi chia tổng cả ba cohort: một cohort **chưa có cơ hội đạt M2**, tạo **right censoring** và làm tỷ lệ sai.

### 7.5. Revenue retention theo cohort cũng phải loại new revenue

Một **revenue cohort heatmap** có thể hiển thị:

\[
\mathrm{NRR}_{c,m}
=\frac{
\text{MRR của tập customer thuộc cohort }c
\text{ tại tuổi }m
}{
\text{MRR của chính tập đó tại M0}
}.
\]

Khác với logo retention, NRR theo cohort **có thể trên 100%** nếu những người còn lại mở rộng MRR đủ lớn. Nếu cohort gồm nhiều account/customer, phải xác định **grain ở M0** và giữ danh sách customer cố định cho toàn bộ mốc.

Ví dụ phụ: cohort có MRR M0=1.000, M1=920, M2=1.050 (chỉ từ customer thuộc cohort cũ). NRR theo tuổi lần lượt **92% và 105%** dù một số customers có thể đã churn; **không** suy rằng 105% số customer vẫn còn.

## 8. Churn timing: ngày hủy, ngày hết trả phí và ngày ngừng sử dụng

### 8.1. Ba thời điểm khác nhau trong vòng đời

Một khách hàng có thể:

1. Nhấn **cancel_requested_at** ngày 10/10.
2. Vẫn có paid access đến **paid_through_at** ngày 31/10.
3. Chấm dứt quyền truy cập trả phí vào 01/11; MRR snapshot 01/11 = 0.
4. Đã ngừng dùng sản phẩm trước đó từ 20/09.

Nếu metric là **paid churn tại 01/11**, event hủy ngày 10/10 không có nghĩa MRR phải về 0 ngay 10/10. Nếu metric là **cancellation intent pipeline**, ngược lại có thể ghi tín hiệu hủy ở 10/10. Nếu metric là **usage inactivity churn**, ngày ngừng sử dụng có thể sớm hơn rất nhiều.

**Một trường “churned_at” dùng chung cho cả ba** dễ tạo mâu thuẫn giữa Product, Finance và Customer Success.

### 8.2. Churn theo kỳ và right censoring

Giả sử một customer mới active được 10 ngày, còn hợp đồng tháng chưa tới renewal. Không thể kết luận họ “retained 30 ngày” chỉ vì status đang active ngày 10; cũng không thể gán “churn 30 ngày” nếu họ chưa có cơ hội quan sát hết kỳ.

Đối với **time to churn**:

- **Event** phải được xác định theo hợp đồng: ngừng paid, ngày hết hợp đồng hoặc inactivity threshold.
- **Time origin** là ngày bắt đầu paid, ngày signup hay contract_start.
- **Censoring time** là ngày cuối có thể xác nhận trạng thái.
- **Left truncation/left censoring** có thể xuất hiện nếu đưa vào nhóm đã là khách hàng lâu năm mà không biết thời điểm bắt đầu.
- **Competing events:** upgrade/migrate sang loại sản phẩm khác, rời cohort, hoặc chuyển account có thể cần định nghĩa transition riêng.

**Không lấy Kaplan–Meier hoặc hazard như một công thức trang trí** nếu chưa thỏa giả định censoring, time origin và event coding. Cần kiểm tra **censoring có liên quan rủi ro churn hay không**; nếu khách hàng có nguy cơ churn cao thường bị mất log, censoring có thể mang tính thông tin.

### 8.3. Snapshot có thể che churn rồi reactivation trong cùng kỳ

Giả sử một account có MRR:

| Mốc | MRR |
| --- | ---: |
| 01/10 | 100 |
| 10/10 | 0 |
| 20/10 | 100 |
| 01/11 | 100 |

Snapshot đầu/cuối đều thấy 100 ⇒ **retained tại hai snapshot**. Nhưng event history cho thấy đã **churn rồi reactivated** trong tháng. Nếu mục tiêu là **customer lifecycle transitions** hoặc đo số yêu cầu win-back, cần event-based/multi-state analysis và quy tắc loại trừ trùng lặp.

Đây là ví dụ **riêng**, không cộng thêm account vào fixture 8 account chính.

### 8.4. Không suy nguyên nhân churn từ chỉ trạng thái cuối

MRR về 0 có thể xuất phát từ:

- Khách thật sự không còn nhu cầu.
- Mức giá cao hơn giá trị cảm nhận.
- Lỗi thanh toán/dunning.
- Hủy để thay bằng gói khác hoặc migrate account.
- Hết hạn hợp đồng theo dự án.
- Chuyển sang sử dụng miễn phí.
- Merge/split pháp nhân hoặc thay đổi hệ thống billing.
- Gói seasonal/paused hợp pháp.

Chỉ nhìn snapshot **không xác định nguyên nhân**. Muốn phân tích drivers, cần **reason codes đủ tin cậy, lịch sử sự kiện, phỏng vấn, ticket hỗ trợ, baseline behavior**, và cân nhắc các phản hồi bị missing.

## 9. Phân khúc churn: tỷ lệ số lượng, tổn thất MRR và trọng số

### 9.1. Logo churn thấp có thể đi với revenue churn cao

Tình huống phụ độc lập:

- 5 customers paid đầu kỳ.
- Một customer lớn MRR **500** churn.
- Bốn customer còn lại mỗi người MRR **25**, vẫn retained.

Khi đó:

\[
\mathrm{CustomerChurn}=\frac15=\boxed{20\%},
\]

\[
\mathrm{MRRGrossLostRate}
=\frac{500}{500+4(25)}
=\frac{500}{600}
\approx\boxed{83{,}33\%}.
\]

Chỉ nói **“20% khách hàng rời đi”** sẽ che mức độ rủi ro doanh thu. Ngược lại, có thể nhiều khách nhỏ rời đi nhưng phần lớn doanh thu vẫn được giữ.

### 9.2. Tính phân khúc theo giá trị **đầu kỳ**

Để phân tích “khách hàng giá trị cao có rời đi nhiều hơn không?”, nên định nghĩa high/medium/low theo **MRR ở đầu kỳ hoặc trước kỳ quan sát**, thay vì MRR cuối kỳ (một biến bị churn quyết định).

Ví dụ:

- Segment “MRR_start ≥ 200” được chốt trước khi xem kết quả.
- Mỗi customer thuộc một segment dựa trên **customer-level MRR_start**, không dùng từng account nếu định nghĩa là customer segment.
- Báo **n customers at risk, n churned, churn rate, start MRR, lost/contraction/expansion**, mỗi segment.

**Không suy từ nhóm MRR_end=0 rằng họ “low value”**; đó là điều kiện kết quả sau churn, sẽ tạo selection bias.

### 9.3. Acquisition mix và Simpson's paradox

Tổng churn có thể tăng vì:

1. Churn **trong từng phân khúc** tăng.
2. Tỷ trọng nhóm rủi ro cao trong **base cohort** tăng.
3. Hai yếu tố cùng xảy ra.

Nếu chia khách thành hai nhóm cơ bản, tỷ lệ churn toàn cohort (trên customer grain) là:

\[
\mathrm{ChurnAll}
=\sum_s\frac{N_{s,0}}{N_0}\mathrm{Churn}_s.
\]

Đây là **trung bình theo số khách hàng đầu kỳ**, không phải mean bằng nhau của các tỷ lệ segment. Nếu muốn **revenue churn**, trọng số tự nhiên là **MRR đầu kỳ**, và biến cần tổng hợp là lost+contraction; không thay cơ học logo churn bằng revenue churn.

Một thay đổi mix khách hàng có thể làm churn overall xấu đi ngay cả khi retention trong từng nhóm tốt hơn. Dashboard cần **counts, cohort age, segment mix và rates theo nhóm**.

### 9.4. Churn concentration

Trong fixture account-level, lost MRR là 330, riêng A02 mất 200:

\[
\mathrm{ShareOfAccountLostMRRFromA02}
=\frac{200}{330}\approx\boxed{60{,}61\%}.
\]

Điều này cho thấy **tổn thất tập trung** vào một account lớn, nhưng **không** có nghĩa C01 đã rời bỏ: C01 vẫn giữ A01. Ở customer-level, lost MRR 130 lại thuộc C03 và C06. Vì vậy mọi phân tích “top churned customers” phải dựa đúng **customer aggregate**, không lấy danh sách account loss rồi gọi là customer loss.

### 9.5. Phân khúc đáng tin cần cỡ mẫu và CI phù hợp

Fixture chỉ có 6 customers. **Customer churn 2/6** là thống kê mô tả của 6 customers; không nên suy diễn thành chính xác tỷ lệ quần thể tương lai.

Nếu tính CI trong một bối cảnh lấy mẫu phù hợp, phải xác định:

- Đơn vị độc lập là customer/account hay một cụm lớn hơn?
- Khách hàng có thuộc một mẫu ngẫu nhiên từ quần thể nào không?
- Có dependency giữa các account trong cùng customer không?
- Có data censoring hoặc churn label chưa trưởng thành không?

**Churn rate là tỷ lệ trong một nhóm khách hàng đang có nguy cơ**, không mặc nhiên là kết quả từ thí nghiệm ngẫu nhiên. Với n nhỏ hoặc các segment tự chọn sau khi xem kết quả, CI/p-value thông thường có thể không hỗ trợ kết luận chắc chắn.

## 10. Chuyển đổi số liệu từ billing thành bảng churn

### 10.1. Data grain và khóa bắt buộc

| Nguồn dữ liệu | Grain đúng | Khóa | Mục đích |
| --- | --- | --- | --- |
| **customer dimension** | Một customer với hiệu lực lịch sử | customer_id + effective period | Kết nối pháp nhân, tránh customer merge sai |
| **account dimension** | Một workspace/account | account_id | Theo dõi account lifecycle |
| **account–customer membership** | Quan hệ theo hiệu lực | account_id, customer_id, valid_from/to | Xác định đúng chủ account theo thời điểm |
| **subscriptions** | Một subscription/contract state | subscription_id, effective timestamp | Active/paid status, plan, seats |
| **invoices/line items** | Một invoice line | invoice_line_id | Dunning, proration, credit, billing records |
| **MRR snapshots** | Một account × snapshot date | account_id, snapshot_at | So sánh start/end sau normalize |
| **cancellation/reinstatement** | Một lifecycle event | event_id + entity_id | Churn intent, reactivation |
| **payment attempts** | Một attempt | attempt_id | Phân biệt failed payment và cancel |
| **product usage** | Một event/session/user | user_id, account_id, event_at | Leading indicators, activity churn |

**Không JOIN invoice lines trực tiếp với usage events rồi SUM(MRR)**: một invoice có thể có nhiều line và một account nhiều events, gây **many-to-many multiplication**. Aggregate/normalize về **account × snapshot** trước khi tính MRR; sau đó join customer mapping đúng effective time.

### 10.2. Định nghĩa snapshot MRR

Một snapshot tối thiểu có thể gồm:

- **snapshot_at_utc**: mốc chốt.
- **account_id, customer_id_at_snapshot**.
- **mrr_normalized** trong đơn vị tiền chung.
- **billing_currency, fx_rate_policy** khi nhiều tiền tệ.
- **subscription_status** và **paid_access_rule**.
- **plan_id, seats**, cùng chính sách annual/monthly.
- **snapshot_version, updated_at**, watermark và quality flags.

**MRR ở thời điểm đầu tháng không nên tính bằng tiền thu được trong tháng trước**: invoice có thể thu trước 12 tháng, trả góp hoặc được credit. Đây là những đại lượng tài chính khác nhau.

### 10.3. Các kiểm tra toàn vẹn

1. **Một account × snapshot** sau normalize có **duy nhất một giá trị MRR** theo contract. Nếu nhiều subscriptions, tổng hợp có kiểm soát theo account trước.
2. MRR không âm trừ khi chính contract cho phép credit âm; âm không được âm thầm thay thành 0.
3. Account_id được ánh xạ đến **một customer tại thời điểm cần báo cáo**, hoặc nếu có cơ chế nhiều chủ sở hữu thì cần quy tắc phân bổ.
4. Snapshots có **đủ coverage**: account biến mất vì ETL lỗi khác paid churn.
5. **New account vs new customer**: account mới do customer cũ lập có thể là **expansion customer-level**, không được tự gọi là new customer MRR.
6. **Reactivation vs new acquisition**: customer cũ quay lại sau churn cần nhóm riêng nếu metric contract yêu cầu.
7. **Currency/price change**: đặt chính sách so MRR danh nghĩa hay constant-currency; đừng gán chênh FX thành “expansion nhờ sản phẩm”.
8. **MRR bridge reconciliation** từ base đến end, có đúng lost/contraction/expansion/new/reactivation không?
9. **Churn events** và paid-through times được đối soát với snapshot theo business rules.
10. **Late billing corrections** được version hóa; không silently rewrite báo cáo đã công bố mà không ghi thay đổi.

### 10.4. Snapshot missing khác account churn

Ví dụ một account A05 có MRR_start=150 và **không có row** cuối kỳ do billing pipeline lỗi. Nếu **LEFT JOIN** và tự **COALESCE(null,0)**, ta sẽ gắn nhãn churn 150 giả.

Chỉ được coi **MRR_end=0** nếu có bằng chứng subscription không còn trả phí theo contract, hoặc snapshot xây từ **population source of truth** với dữ liệu đầy đủ đã được xác nhận. Với dữ liệu thiếu, cần **missing/unknown status** riêng và điều tra trước khi công bố.

## 11. Thực hành Python: dựng dữ liệu MRR đầu và cuối kỳ

Mã dưới dùng **Python 3, pandas, NumPy**. Các bảng và số liệu được viết trực tiếp trong bài, không cần file hay dịch vụ ngoài. Chạy các khối **theo thứ tự** trong một notebook/session. Dữ liệu mô phỏng chỉ đại diện cho **hai snapshots** được xác minh là đầy đủ; code không tự xác định cancellation reason.

### 11.1. Tạo 8 account base và 2 account mới

~~~python
import numpy as np
import pandas as pd

START = pd.Timestamp("2026-10-01", tz="UTC")
END = pd.Timestamp("2026-11-01", tz="UTC")
assert START < END

# account, customer, starting MRR, ending MRR.
records = [
    ("A01", "C01", 100, 150),
    ("A02", "C01", 200,   0),
    ("A03", "C02", 120, 120),
    ("A04", "C03",  80,   0),
    ("A05", "C04", 150, 100),
    ("A06", "C04",  50,  50),
    ("A07", "C05", 250, 300),
    ("A08", "C06",  50,   0),
    ("A09", "C07",   0, 180),
    ("A10", "C08",   0, 100),
]

accounts = pd.DataFrame(
    records,
    columns=[
        "account_id", "customer_id",
        "mrr_start", "mrr_end",
    ],
)

# Đã giả định mỗi account có 1 customer trong cả hai snapshots.
assert accounts["account_id"].is_unique
assert accounts["customer_id"].notna().all()
assert accounts["mrr_start"].ge(0).all()
assert accounts["mrr_end"].ge(0).all()
assert accounts["account_id"].nunique() == 10
assert accounts["customer_id"].nunique() == 8

accounts["in_base"] = accounts["mrr_start"].gt(0)
accounts["active_end"] = accounts["mrr_end"].gt(0)
accounts["account_churned"] = (
    accounts["in_base"] & ~accounts["active_end"]
)

assert accounts["in_base"].sum() == 8
assert accounts["account_churned"].sum() == 3
assert accounts["active_end"].sum() == 7
assert accounts["mrr_start"].sum() == 1000
assert accounts["mrr_end"].sum() == 1000

print(accounts.to_string(index=False))
~~~

**Lưu ý cực kỳ quan trọng:** **mrr_start=0** ở A09/A10 là **giá trị đã xác nhận** (chưa trả tiền tại START), **không phải null do mất snapshot**. Với dữ liệu thật cần kiểm tra full entity inventory và subscription source of truth trước khi tạo 0, thay vì dùng fillna(0) vô điều kiện.

### 11.2. Account churn và new account counts

~~~python
base_accounts = accounts.loc[accounts["in_base"]].copy()
new_accounts = accounts.loc[
    ~accounts["in_base"] & accounts["active_end"]
].copy()

account_churn_n = int(base_accounts["account_churned"].sum())
account_base_n = len(base_accounts)
account_retained_n = account_base_n - account_churn_n
account_churn_rate = account_churn_n / account_base_n
account_retention_rate = account_retained_n / account_base_n

print({
    "base_accounts": account_base_n,
    "churned_accounts": account_churn_n,
    "retained_base_accounts": account_retained_n,
    "new_accounts": len(new_accounts),
    "account_churn_rate": account_churn_rate,
    "account_retention_rate": account_retention_rate,
})

assert account_base_n == 8
assert account_churn_n == 3
assert account_retained_n == 5
assert len(new_accounts) == 2
assert np.isclose(account_churn_rate, 3 / 8)
assert np.isclose(account_retention_rate, 5 / 8)
~~~

**Không chia 3 cho 10** vì 10 bao gồm account mới trong kỳ; không chia cho 7 vì 7 là số account cuối kỳ. Mẫu số churn của kỳ này là **8 account trả phí tại START**.

### 11.3. Tổng hợp account thành customer trước khi gán churn

~~~python
customers = (
    accounts.groupby("customer_id", as_index=False)
    .agg(
        mrr_start=("mrr_start", "sum"),
        mrr_end=("mrr_end", "sum"),
        account_count=("account_id", "nunique"),
    )
)

customers["in_base"] = customers["mrr_start"].gt(0)
customers["active_end"] = customers["mrr_end"].gt(0)
customers["customer_churned"] = (
    customers["in_base"] & ~customers["active_end"]
)

base_customers = customers.loc[customers["in_base"]].copy()
customer_churn_n = int(
    base_customers["customer_churned"].sum()
)
customer_retained_n = int(
    base_customers["active_end"].sum()
)

assert len(customers) == 8
assert len(base_customers) == 6
assert customer_churn_n == 2
assert customer_retained_n == 4
assert customers["active_end"].sum() == 6
assert np.isclose(customer_churn_n / 6, 2 / 6)
assert np.isclose(customer_retained_n / 6, 4 / 6)

c01 = customers.set_index("customer_id").loc["C01"]
assert c01["mrr_start"] == 300
assert c01["mrr_end"] == 150
assert not bool(c01["customer_churned"])

print(customers.to_string(index=False))
~~~

**Kiểm tra C01** là trọng tâm: A02 mất 200 MRR và được coi là account churn, nhưng C01 vẫn còn A01 MRR 150. Code không được gán C01 là **customer churn** chỉ vì một account thành viên mất MRR.

## 12. Thực hành Python: một hàm revenue bridge cho hai grain

### 12.1. Phân loại lost, contraction, expansion **sau** tổng hợp entity

~~~python
def revenue_bridge(frame, entity_col):
    """
    MRR bridge trên entity_col, với snapshots đầy đủ.
    entity_col: 'account_id' hoặc 'customer_id'.
    New entity cuối kỳ không nằm trong base NRR/GRR.
    """
    entity = (
        frame.groupby(entity_col, as_index=False)[
            ["mrr_start", "mrr_end"]
        ].sum()
    )

    base = entity.loc[entity["mrr_start"].gt(0)].copy()
    newly_paid = entity.loc[
        entity["mrr_start"].eq(0) &
        entity["mrr_end"].gt(0)
    ].copy()

    start_mrr = float(base["mrr_start"].sum())
    end_base_mrr = float(base["mrr_end"].sum())
    new_mrr = float(newly_paid["mrr_end"].sum())

    still_paid = base["mrr_end"].gt(0)
    churned = ~still_paid

    lost_mrr = float(
        base.loc[churned, "mrr_start"].sum()
    )
    contraction_mrr = float(
        (
            base.loc[still_paid, "mrr_start"] -
            base.loc[still_paid, "mrr_end"]
        ).clip(lower=0).sum()
    )
    expansion_mrr = float(
        (
            base.loc[still_paid, "mrr_end"] -
            base.loc[still_paid, "mrr_start"]
        ).clip(lower=0).sum()
    )

    if start_mrr <= 0:
        raise ValueError("Không có base MRR dương")

    # MRR bridge phải đối soát chính xác với snapshots.
    assert np.isclose(
        start_mrr - lost_mrr - contraction_mrr +
        expansion_mrr, end_base_mrr
    )
    assert np.isclose(
        end_base_mrr + new_mrr, entity["mrr_end"].sum()
    )

    return {
        "grain": entity_col,
        "base_n": len(base),
        "churn_n": int(churned.sum()),
        "retained_base_n": int(still_paid.sum()),
        "new_n": len(newly_paid),
        "base_mrr": start_mrr,
        "lost_mrr": lost_mrr,
        "contraction_mrr": contraction_mrr,
        "expansion_mrr": expansion_mrr,
        "end_base_mrr": end_base_mrr,
        "new_mrr": new_mrr,
        "end_total_mrr": float(entity["mrr_end"].sum()),
        "logo_churn_rate": float(churned.mean()),
        "gross_revenue_churn": (
            lost_mrr + contraction_mrr
        ) / start_mrr,
        "net_revenue_churn": (
            lost_mrr + contraction_mrr - expansion_mrr
        ) / start_mrr,
        "grr": (
            start_mrr - lost_mrr - contraction_mrr
        ) / start_mrr,
        "nrr": end_base_mrr / start_mrr,
    }

account_bridge = revenue_bridge(accounts, "account_id")
customer_bridge = revenue_bridge(accounts, "customer_id")

bridge_table = pd.DataFrame(
    [account_bridge, customer_bridge]
)
print(bridge_table.T.to_string())
~~~

**Nhận xét cấu trúc:** Hàm groupby theo **đúng entity_col trước**, rồi mới xét entity nào lost/contracted/expanded. Nếu gán lost/expansion từng account trước rồi cộng lên customer, kết quả **gross churn ở customer grain có thể sai**.

### 12.2. Assert các giá trị quan trọng

~~~python
assert account_bridge["base_n"] == 8
assert account_bridge["churn_n"] == 3
assert account_bridge["retained_base_n"] == 5
assert account_bridge["new_n"] == 2
assert account_bridge["base_mrr"] == 1000
assert account_bridge["lost_mrr"] == 330
assert account_bridge["contraction_mrr"] == 50
assert account_bridge["expansion_mrr"] == 100
assert account_bridge["end_base_mrr"] == 720
assert account_bridge["new_mrr"] == 280
assert account_bridge["end_total_mrr"] == 1000
assert np.isclose(account_bridge["grr"], 0.62)
assert np.isclose(account_bridge["nrr"], 0.72)
assert np.isclose(
    account_bridge["gross_revenue_churn"], 0.38
)
assert np.isclose(
    account_bridge["net_revenue_churn"], 0.28
)

assert customer_bridge["base_n"] == 6
assert customer_bridge["churn_n"] == 2
assert customer_bridge["retained_base_n"] == 4
assert customer_bridge["new_n"] == 2
assert customer_bridge["base_mrr"] == 1000
assert customer_bridge["lost_mrr"] == 130
assert customer_bridge["contraction_mrr"] == 200
assert customer_bridge["expansion_mrr"] == 50
assert customer_bridge["end_base_mrr"] == 720
assert customer_bridge["new_mrr"] == 280
assert customer_bridge["end_total_mrr"] == 1000
assert np.isclose(customer_bridge["grr"], 0.67)
assert np.isclose(customer_bridge["nrr"], 0.72)
assert np.isclose(
    customer_bridge["gross_revenue_churn"], 0.33
)
assert np.isclose(
    customer_bridge["net_revenue_churn"], 0.28
)

# Hai logo rates khác, hai GRR khác, nhưng NRR giống nhau.
assert not np.isclose(
    account_bridge["logo_churn_rate"],
    customer_bridge["logo_churn_rate"]
)
assert not np.isclose(
    account_bridge["grr"],
    customer_bridge["grr"]
)
assert np.isclose(
    account_bridge["nrr"],
    customer_bridge["nrr"]
)
~~~

### 12.3. Có thể xây dashboard scorecard từ bảng kết quả

~~~python
def fmt_money(x):
    return f"{x:,.0f}"

for result in (account_bridge, customer_bridge):
    print(
        f"{result['grain']}: "
        f"{result['churn_n']}/{result['base_n']} logos churned, "
        f"GRR={100*result['grr']:.1f}%, "
        f"NRR={100*result['nrr']:.1f}%, "
        f"base MRR={fmt_money(result['base_mrr'])}, "
        f"end base MRR={fmt_money(result['end_base_mrr'])}"
    )
~~~

**Cách đọc báo cáo:** Mỗi hàng cần có **grain, n của base và thời kỳ**, không chỉ in GRR/NRR. Các phần trăm tính từ MRR giả định có precision số học cao nhưng dữ liệu chỉ gồm vài customers, không thể suy thành tỷ lệ kỳ vọng ổn định ở thị trường thật.

## 13. Thực hành Python: cohort retention và cảnh báo churn missing

### 13.1. Bảng cohort đã trưởng thành tới cutoff

~~~python
cohorts = pd.DataFrame(
    [
        ("2026-01", 100, 80, 60, 50),
        ("2026-02",  80, 72, 56, np.nan),
        ("2026-03", 120, 96, np.nan, np.nan),
    ],
    columns=[
        "cohort_month", "M0", "M1", "M2", "M3"
    ],
)

cutoff = pd.Timestamp("2026-04-01", tz="UTC")
for age in range(4):
    # M0 của Jan = Jan 1, M1 = Feb 1, v.v.
    expected_mature = cohorts["cohort_month"].map(
        lambda x: (
            pd.Timestamp(x + "-01", tz="UTC") +
            pd.DateOffset(months=age)
        ) <= cutoff
    )
    observed = cohorts[f"M{age}"].notna()
    assert (expected_mature == observed).all()

for m in ("M0", "M1", "M2", "M3"):
    cohorts[f"{m}_rate"] = cohorts[m] / cohorts["M0"]

print(cohorts.round(5).to_string(index=False))

assert np.isclose(cohorts.loc[0, "M2_rate"], 0.60)
assert np.isclose(cohorts.loc[0, "M3_rate"], 0.50)
assert np.isclose(cohorts.loc[1, "M1_rate"], 0.90)
assert np.isclose(cohorts.loc[2, "M1_rate"], 0.80)
assert cohorts["M3"].notna().sum() == 1

m1_numerator = cohorts["M1"].sum()
m1_denominator = cohorts["M0"].sum()
assert m1_numerator == 248
assert m1_denominator == 300
assert np.isclose(m1_numerator / m1_denominator, 248 / 300)
~~~

**Đừng dùng fillna(0) cho các mốc chưa mature.** Cohort 03/2026 không có M2 tại cutoff 01/04 là **thiếu thời gian quan sát**, không phải 0 trong 120 customer đã retained.

### 13.2. Churn tích lũy và churn chuyển tiếp

~~~python
jan = cohorts.loc[cohorts["cohort_month"].eq("2026-01")].iloc[0]

cumulative_churn_m2 = 1 - jan["M2"] / jan["M0"]
conditional_churn_m1_m2 = 1 - jan["M2"] / jan["M1"]
conditional_retention_m1_m2 = jan["M2"] / jan["M1"]

assert np.isclose(cumulative_churn_m2, 0.40)
assert np.isclose(conditional_churn_m1_m2, 0.25)
assert np.isclose(conditional_retention_m1_m2, 0.75)

print({
    "Jan cohort cumulative churn by M2": cumulative_churn_m2,
    "Jan cohort churn M1 to M2": conditional_churn_m1_m2,
    "Jan cohort retention M1 to M2": conditional_retention_m1_m2,
})
~~~

**Không nói 40% rời bỏ “trong tháng thứ hai”**: 40% là **tích lũy từ M0 tới M2**; tháng thứ hai có churn **25% trên 80 customers còn at risk ở M1** trong fixture đơn giản.

### 13.3. Lỗi nguy hiểm: chuyển missing snapshot thành churn

~~~python
# A05 đầu kỳ có MRR 150. Nếu end snapshot bị thiếu:
example = pd.DataFrame({
    "account_id": ["A05"],
    "mrr_start": [150.0],
    "mrr_end": [np.nan],  # Thiếu log, chưa biết trạng thái.
})

assert example.loc[0, "mrr_start"] == 150
assert pd.isna(example.loc[0, "mrr_end"])

# Đây là trường hợp UNKNOWN; KHÔNG được biến thành 0.
example["end_status"] = np.where(
    example["mrr_end"].isna(),
    "UNKNOWN_MISSING",
    np.where(
        example["mrr_end"].eq(0),
        "CONFIRMED_NOT_PAID",
        "PAID"
    )
)

assert example.loc[0, "end_status"] == "UNKNOWN_MISSING"
print(example.to_string(index=False))
~~~

Trong pipeline thật, hãy kiểm tra **coverage, billing source và watermark**; chỉ sau khi trạng thái 0 được xác nhận mới phân loại churn. Đoạn này **không được nối** vào dữ liệu 10 account đã kiểm chứng ở phần đầu.

## 14. Trực quan hóa churn và MRR bridge bằng Python

### 14.1. Scorecard bốn KPI rõ grain

~~~python
import matplotlib.pyplot as plt

display_metrics = pd.DataFrame([
    {
        "metric": "Account churn",
        "value": account_bridge["logo_churn_rate"],
        "label": "3/8 paid accounts",
    },
    {
        "metric": "Customer churn",
        "value": customer_bridge["logo_churn_rate"],
        "label": "2/6 paid customers",
    },
    {
        "metric": "Customer GRR",
        "value": customer_bridge["grr"],
        "label": "670/1000 baseline MRR before expansion",
    },
    {
        "metric": "Customer NRR",
        "value": customer_bridge["nrr"],
        "label": "720/1000 baseline MRR",
    },
])

fig, ax = plt.subplots(figsize=(11, 4))
xs = np.arange(len(display_metrics))
ax.bar(xs, 100 * display_metrics["value"])
ax.set_ylim(0, 100)
ax.set_xticks(xs)
ax.set_xticklabels(display_metrics["metric"])
ax.set_ylabel("Tỷ lệ, %")
ax.set_title(
    "Churn và retention — dữ liệu giả định, Oct→Nov 2026"
)
for i, row in display_metrics.iterrows():
    ax.text(
        i, 100 * row["value"] + 1,
        row["label"],
        rotation=15,
        ha="center",
        fontsize=8,
    )
fig.tight_layout()
plt.show()
~~~

**Chú thích bắt buộc:** Các cột không đo cùng một loại đối tượng dù cùng thang %. Không xếp chúng như một “bảng xếp hạng”, không gọi 33% customer churn “tốt hơn” 37,5% account churn; đó là **hai định nghĩa nghiệp vụ**.

### 14.2. Waterfall MRR: giải thích vì sao total không đổi

~~~python
# Customer grain: MRR bridge của base và new logos.
steps = [
    ("Start MRR", 1000),
    ("Lost customers", -130),
    ("Contraction", -200),
    ("Expansion", 50),
    ("New customers", 280),
]

running = 0
waterfall_rows = []
for name, change in steps:
    if name == "Start MRR":
        bottom = 0
        running = change
        height = change
    else:
        before = running
        running += change
        bottom = min(before, running)
        height = abs(change)
    waterfall_rows.append((name, bottom, height, running))

assert running == 1000
assert waterfall_rows[3][3] == 720

wf = pd.DataFrame(
    waterfall_rows,
    columns=["name", "bottom", "height", "cumulative"],
)
fig, ax = plt.subplots(figsize=(10, 4))
ax.bar(
    wf["name"], wf["height"], bottom=wf["bottom"]
)
for i, row in wf.iterrows():
    ax.text(
        i, row["cumulative"] + 20,
        f"{row['cumulative']:.0f}",
        ha="center",
    )
ax.set_ylabel("MRR (đơn vị tiền quy ước/tháng)")
ax.set_title("MRR bridge — customer grain")
ax.tick_params(axis="x", labelrotation=15)
fig.tight_layout()
plt.show()
~~~

**Đọc đúng:** Bar đầu là **stock MRR =1.000**; các bar sau là **changes**. Đường chạy đến **720** sau expansion của khách cũ; **new MRR 280** chỉ được cộng vào total company, **không cộng vào NRR**. Không coi 100% all-company MRR ratio là NRR.

### 14.3. Cohort heatmap dạng bảng số

Với cohort 01–03/2026, người học có thể vẽ heatmap bằng pandas/Matplotlib, nhưng cần giữ **N/A** chứ không đặt 0:

~~~python
heat = cohorts.set_index("cohort_month")[
    ["M0_rate", "M1_rate", "M2_rate", "M3_rate"]
]
fig, ax = plt.subplots(figsize=(8, 3.5))
im = ax.imshow(heat.to_numpy(), vmin=0, vmax=1, aspect="auto")
ax.set_yticks(np.arange(len(heat.index)))
ax.set_yticklabels(heat.index)
ax.set_xticks(np.arange(4))
ax.set_xticklabels(["M0", "M1", "M2", "M3"])
ax.set_title("Customer retention by cohort age (N/A chưa mature)")
for i in range(len(heat.index)):
    for j in range(4):
        value = heat.iloc[i, j]
        text_label = "N/A" if pd.isna(value) else f"{100*value:.0f}%"
        ax.text(j, i, text_label, ha="center", va="center")
fig.colorbar(im, ax=ax, label="Cumulative retention, 0–1")
fig.tight_layout()
plt.show()
~~~

**Không gán 0% cho các ô chưa trưởng thành**, và không chỉ dùng màu để thể hiện giá trị; nhãn phần trăm và N/A giúp người xem hiểu chất lượng quan sát.

## 15. Thực hành R: tính logo churn và revenue bridge

Các ví dụ R dùng **base R**, không đòi hỏi package ngoài. Chạy tuần tự các khối R; không dùng dữ liệu từ Python. Tương tự Python, dữ liệu là **snapshots đã được xác thực hoàn chỉnh** và account–customer mapping không thay đổi trong kỳ.

### 15.1. Khởi tạo account–customer dataset

~~~r
accounts <- data.frame(
  account_id = sprintf("A%02d", 1:10),
  customer_id = c(
    "C01", "C01", "C02", "C03", "C04",
    "C04", "C05", "C06", "C07", "C08"
  ),
  mrr_start = c(
    100, 200, 120, 80, 150,
     50, 250,  50,  0,   0
  ),
  mrr_end = c(
    150,   0, 120, 0, 100,
     50, 300,   0, 180, 100
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(accounts) == 10L,
  !anyDuplicated(accounts$account_id),
  length(unique(accounts$customer_id)) == 8L,
  all(accounts$mrr_start >= 0),
  all(accounts$mrr_end >= 0),
  sum(accounts$mrr_start) == 1000,
  sum(accounts$mrr_end) == 1000
)

accounts$in_base <- accounts$mrr_start > 0
accounts$active_end <- accounts$mrr_end > 0
accounts$account_churned <- (
  accounts$in_base & !accounts$active_end
)

stopifnot(
  sum(accounts$in_base) == 8L,
  sum(accounts$account_churned) == 3L,
  sum(accounts$active_end) == 7L
)
print(accounts)
~~~

**Đừng thay MRR_end bị missing bằng 0** trong dữ liệu thật mà không xác nhận billing coverage. Ở đây mọi số 0 đều là trạng thái đã được **giả định xác nhận**.

### 15.2. Tổng hợp customer trước khi quyết định churn

~~~r
customers <- aggregate(
  cbind(mrr_start, mrr_end) ~ customer_id,
  data = accounts,
  FUN = sum
)

customers$in_base <- customers$mrr_start > 0
customers$active_end <- customers$mrr_end > 0
customers$customer_churned <- (
  customers$in_base & !customers$active_end
)

stopifnot(
  nrow(customers) == 8L,
  sum(customers$in_base) == 6L,
  sum(customers$customer_churned) == 2L,
  sum(customers$active_end) == 6L
)

c01 <- customers[customers$customer_id == "C01", ]
stopifnot(
  nrow(c01) == 1L,
  c01$mrr_start == 300,
  c01$mrr_end == 150,
  !c01$customer_churned
)

account_churn <- sum(accounts$account_churned) /
  sum(accounts$in_base)
customer_churn <- sum(customers$customer_churned) /
  sum(customers$in_base)

print(c(
  account_churn = account_churn,
  customer_churn = customer_churn
))
stopifnot(
  abs(account_churn - 3/8) < 1e-12,
  abs(customer_churn - 2/6) < 1e-12
)
~~~

### 15.3. Hàm bridge dùng được cho account và customer

~~~r
revenue_bridge <- function(dat, entity_col) {
  stopifnot(
    entity_col %in% names(dat),
    all(c("mrr_start", "mrr_end") %in% names(dat))
  )
  entity <- aggregate(
    dat[, c("mrr_start", "mrr_end")],
    by = list(entity_id = dat[[entity_col]]),
    FUN = sum
  )

  base <- entity[entity$mrr_start > 0, , drop = FALSE]
  newly_paid <- entity[
    entity$mrr_start == 0 & entity$mrr_end > 0,
    , drop = FALSE
  ]
  at_risk <- nrow(base)
  still_paid <- base$mrr_end > 0

  m0 <- sum(base$mrr_start)
  m1 <- sum(base$mrr_end)
  lost <- sum(base$mrr_start[!still_paid])
  contraction <- sum(pmax(
    base$mrr_start[still_paid] -
      base$mrr_end[still_paid], 0
  ))
  expansion <- sum(pmax(
    base$mrr_end[still_paid] -
      base$mrr_start[still_paid], 0
  ))
  new_mrr <- sum(newly_paid$mrr_end)

  stopifnot(
    at_risk > 0,
    m0 > 0,
    isTRUE(all.equal(
      m0 - lost - contraction + expansion, m1
    )),
    isTRUE(all.equal(
      m1 + new_mrr, sum(entity$mrr_end)
    ))
  )

  list(
    grain = entity_col,
    base_n = at_risk,
    churn_n = sum(!still_paid),
    retained_n = sum(still_paid),
    new_n = nrow(newly_paid),
    mrr_start = m0,
    lost = lost,
    contraction = contraction,
    expansion = expansion,
    end_base_mrr = m1,
    new_mrr = new_mrr,
    end_total_mrr = sum(entity$mrr_end),
    churn_logo_rate = mean(!still_paid),
    gross_revenue_churn = (lost + contraction) / m0,
    net_revenue_churn = (
      lost + contraction - expansion
    ) / m0,
    GRR = (m0 - lost - contraction) / m0,
    NRR = m1 / m0
  )
}

ab <- revenue_bridge(accounts, "account_id")
cb <- revenue_bridge(accounts, "customer_id")
print(ab)
print(cb)
~~~

**Không lấy lost ở account grain rồi gọi là lost customers.** Hàm aggregate từng customer trước bước phân loại, nên A02 lost 200 và A01 expansion 50 được bù thành C01 contraction 150.

### 15.4. Kiểm tra chi tiết tài khoản và khách hàng

~~~r
stopifnot(
  ab$base_n == 8L,
  ab$churn_n == 3L,
  ab$retained_n == 5L,
  ab$new_n == 2L,
  ab$mrr_start == 1000,
  ab$lost == 330,
  ab$contraction == 50,
  ab$expansion == 100,
  ab$end_base_mrr == 720,
  ab$new_mrr == 280,
  ab$end_total_mrr == 1000,
  abs(ab$GRR - 0.62) < 1e-12,
  abs(ab$NRR - 0.72) < 1e-12
)

stopifnot(
  cb$base_n == 6L,
  cb$churn_n == 2L,
  cb$retained_n == 4L,
  cb$new_n == 2L,
  cb$mrr_start == 1000,
  cb$lost == 130,
  cb$contraction == 200,
  cb$expansion == 50,
  cb$end_base_mrr == 720,
  cb$new_mrr == 280,
  cb$end_total_mrr == 1000,
  abs(cb$GRR - 0.67) < 1e-12,
  abs(cb$NRR - 0.72) < 1e-12
)

stopifnot(
  abs(ab$NRR - cb$NRR) < 1e-12,
  abs(ab$GRR - cb$GRR) > 1e-12,
  abs(ab$churn_logo_rate - cb$churn_logo_rate) > 1e-12
)
~~~

### 15.5. Tạo bảng trình bày kết quả R

~~~r
scorecard <- data.frame(
  grain = c("account", "customer"),
  base_entities = c(ab$base_n, cb$base_n),
  churn_entities = c(ab$churn_n, cb$churn_n),
  logo_churn_pct = 100 * c(
    ab$churn_logo_rate, cb$churn_logo_rate
  ),
  lost_mrr = c(ab$lost, cb$lost),
  contraction_mrr = c(ab$contraction, cb$contraction),
  expansion_mrr = c(ab$expansion, cb$expansion),
  grr_pct = 100 * c(ab$GRR, cb$GRR),
  nrr_pct = 100 * c(ab$NRR, cb$NRR)
)
print(scorecard, row.names = FALSE)
~~~

**Mỗi cột rate phải có rõ grain**. Bảng này phục vụ so sánh **định nghĩa** và mức độ nhạy của revenue components, không dùng tỷ lệ cao hơn như xếp hạng team nào giữ chân “giỏi hơn”.

## 16. Thực hành R: retention cohort và visualization

### 16.1. Cohort matrix với N/A đúng nghĩa

~~~r
cohorts <- data.frame(
  cohort_month = c("2026-01", "2026-02", "2026-03"),
  M0 = c(100L, 80L, 120L),
  M1 = c(80L, 72L, 96L),
  M2 = c(60L, 56L, NA_integer_),
  M3 = c(50L, NA_integer_, NA_integer_),
  stringsAsFactors = FALSE
)

cutoff_date <- as.Date("2026-04-01")
for (age in 0:3) {
  due_month <- as.Date(
    paste0(cohorts$cohort_month, "-01")
  )
  # Chuyển theo tháng lịch, không mặc định mỗi tháng=30 ngày.
  due_month <- as.Date(vapply(
    seq_along(due_month),
    function(i) {
      # Mỗi cohort bắt đầu vào ngày 01, nên seq.Date không
      # gặp vấn đề ngày 30/31 của tháng.
      as.character(
        seq.Date(
          from = due_month[i],
          by = "month",
          length.out = age + 1L
        )[age + 1L]
      )
    },
    character(1)
  ))
  observed <- !is.na(cohorts[[paste0("M", age)]])
  stopifnot(all(observed == (due_month <= cutoff_date)))
}

for (m in c("M0", "M1", "M2", "M3")) {
  cohorts[[paste0(m, "_rate")]] <- cohorts[[m]] / cohorts$M0
}

print(cohorts)

stopifnot(
  cohorts$M3_rate[1] == 0.50,
  cohorts$M2_rate[1] == 0.60,
  cohorts$M1_rate[2] == 0.90,
  cohorts$M1_rate[3] == 0.80,
  is.na(cohorts$M2_rate[3]),
  is.na(cohorts$M3_rate[2])
)

overall_m1 <- sum(cohorts$M1) / sum(cohorts$M0)
stopifnot(abs(overall_m1 - 248/300) < 1e-12)
~~~

**Calendar months khác 30 elapsed days.** Khi phân tích kỳ thuê bao theo tháng lịch, nên tăng tháng bằng quy tắc calendar, xác định thời điểm cuối tháng rõ ràng và kiểm tra các ngày 28/29/30/31. Ở ví dụ này mọi index day là ngày 01 nên không có mơ hồ mốc cuối tháng.

### 16.2. Biểu đồ retention cohort bằng base R

~~~r
heat <- as.matrix(cohorts[
  , c("M0_rate", "M1_rate", "M2_rate", "M3_rate")
])
rownames(heat) <- cohorts$cohort_month
colnames(heat) <- c("M0", "M1", "M2", "M3")

# image() vẽ matrix theo tọa độ x=tuổi cohort, y=cohort.
image(
  x = seq_len(ncol(heat)),
  y = seq_len(nrow(heat)),
  z = t(heat),
  xlab = "Tuổi cohort theo tháng",
  ylab = "Cohort",
  axes = FALSE,
  main = "Customer retention, N/A = chưa đủ kỳ",
  zlim = c(0, 1)
)
axis(1, at = seq_len(ncol(heat)), labels = colnames(heat))
axis(2, at = seq_len(nrow(heat)),
     labels = rownames(heat), las = 1)

for (i in seq_len(nrow(heat))) {
  for (j in seq_len(ncol(heat))) {
    val <- heat[i, j]
    lab <- if (is.na(val)) "N/A" else sprintf("%.0f%%", 100*val)
    text(j, i, labels = lab)
  }
}
~~~

**Không nội suy/mặc định các ô NA thành 0%** khi vẽ heatmap. Nếu phần mềm đồ họa không hiển thị NA đúng ý muốn, cần chú thích “chưa đủ kỳ” và dùng một lớp hiển thị riêng. Mục tiêu biểu đồ là so **tuổi cohort tương đương**, không phải biến thiếu quan sát thành churn.

### 16.3. Đối soát churn chuyển tiếp và tích lũy

~~~r
jan <- cohorts[cohorts$cohort_month == "2026-01", ]
cum_churn_m2 <- 1 - jan$M2 / jan$M0
period_churn_m1_m2 <- 1 - jan$M2 / jan$M1
period_retention_m1_m2 <- jan$M2 / jan$M1

stopifnot(
  abs(cum_churn_m2 - 0.4) < 1e-12,
  abs(period_churn_m1_m2 - 0.25) < 1e-12,
  abs(period_retention_m1_m2 - 0.75) < 1e-12
)
print(c(
  cumulative_churn_M2 = cum_churn_m2,
  churn_M1_to_M2 = period_churn_m1_m2,
  retention_M1_to_M2 = period_retention_m1_m2
))
~~~

## 17. Phân tích nguyên nhân và kế hoạch giảm churn

### 17.1. Churn là outcome; nguyên nhân cần bằng chứng bổ sung

Một bảng MRR cho biết **điều gì đã xảy ra với hợp đồng/doanh thu**, không tự cho biết **vì sao**. Không thể suy rằng A02 churn do UX kém, C03 churn do giá cao hay C01 giảm MRR do thiếu adoption chỉ từ hai snapshot.

Quy trình phân tích có thể gồm:

1. **Chọn grain ưu tiên:** customer churn cho quan hệ khách hàng, account churn cho workspace, revenue churn cho economics.
2. **Kiểm tra độ tin cậy của churn label:** billing history, contract end, failed payments, migrations, pause, manual credits.
3. **Tách voluntary vs involuntary churn** nếu có evidence đáng tin, ví dụ khách chủ động hủy hay thất bại thanh toán sau dunning.
4. **Kết hợp dữ liệu baseline:** ngành, quy mô, tenure, gói, giá, mức độ triển khai trước kỳ churn, chất lượng hỗ trợ, contact channels.
5. **Tạo cohort theo tenure:** khách tháng đầu có thể có churn khác khách đã dùng 2 năm.
6. **Phân loại by lifecycle:** mới kích hoạt, đang mở rộng, có dấu hiệu giảm sử dụng, cancel requested, grace period, reactivated.
7. **Phỏng vấn/khảo sát** người rời đi lẫn người vẫn ở lại; kiểm tra nonresponse/selection bias.
8. **Đánh giá can thiệp có kiểm soát** thay vì chỉ gửi thông báo đến mọi khách hàng rủi ro.

### 17.2. Những câu hỏi có thể điều tra từ fixture

| Tín hiệu quan sát | Câu hỏi tiếp theo | Nguồn cần xác minh |
| --- | --- | --- |
| **A02 mất 200 MRR**, C01 vẫn retained | Khách C01 thu hẹp thực hay chuyển workload A02 sang A01? | Migration logs, billing, customer interview |
| **C03 mất 80 MRR** | Chủ động hủy, thiếu nhu cầu hay billing failure? | Cancellation reason, dunning, renewal |
| **A05 giảm 150→100** | Downgrade gói/seat, discount, FX hay lỗi ghi nhận? | Subscription lifecycle, line items, pricing |
| **A07 tăng 250→300** | Upsell/seat growth hay pricing update? | Contract changes, usage, invoice normalization |
| **New MRR 280 che base loss 280** | Acquisition cost có đang bù churn tốn kém? | CAC, payback, gross margin, retention cohorts |
| **Hai customers churn, một account lớn mất** | Có concentration/enterprise risk? | Start MRR distribution, account owner, SLA |

Không nên coi mỗi dòng là một lời giải thích; nó là **giả thuyết cần kiểm chứng**.

### 17.3. Một kế hoạch giữ chân có thể thử nghiệm

Ví dụ giả định, nếu dữ liệu độc lập cho thấy khách mới ít nhận giá trị trong tháng đầu:

- **Can thiệp**: hỗ trợ onboarding theo nhu cầu và cải thiện thời gian tới first value.
- **Randomization**: ở cấp **customer** nếu nhiều account/user trong cùng customer có thể ảnh hưởng nhau; hoặc theo thiết kế thích hợp sau khi đánh giá interference.
- **Primary outcome**: **customer paid retention** sau một cửa sổ đủ dài cho billing cycle, trên tất cả customers đủ điều kiện được phân bổ.
- **Secondary**: customer GRR/NRR, activation meaningful, support requests, net revenue.
- **Guardrails**: refund, discount cost, notification burden, satisfaction, billing errors.
- **Statistics**: tôn trọng customer cluster, plan MDE/power, cửa sổ mature, SRM và multiple testing.

**Không chỉ so retention của nhóm đã tham gia webinar onboarding với nhóm không tham gia** rồi kết luận webinar gây giữ chân: người chủ động tham gia có thể khác về intent, team resources hoặc churn risk. Đó là **selection**, chưa phải randomized treatment effect.

### 17.4. Dự báo churn cũng cần định nghĩa đúng nhãn

Một model churn prediction có thể dự đoán **“paid customer churn trong 60 ngày tới”**, nhưng phải tránh:

- **Label leakage:** dùng cancellation_requested_at được ghi sau prediction cutoff làm feature.
- **Survivorship/immortal-time bias:** chỉ lấy customer có đủ tương lai nhưng không ghi selection rule.
- **Tập huấn luyện không đại diện:** loại khách ít logging, small customers, reactivations.
- **Mixed grain:** một dòng/account nhưng label customer, tạo nhiều dòng tương quan cho cùng một outcome.
- **Mất cân bằng lớp** và đánh giá bằng accuracy đơn thuần khi churn hiếm.
- **Calibration drift:** tần suất churn thay đổi theo kỳ giá, chính sách dunning, seasonality.

Nên định nghĩa:

\[
\mathrm{Label}_{c,t}
=\mathbb{1}\{
\mathrm{MRR}_{c,t}>0
\;\land\;
\mathrm{MRR}_{c,t+H}=0
\},
\]

với customer c, prediction cutoff t và horizon H, **nếu** contract yêu cầu churn endpoint tại t+H. Chỉ dùng features quan sát được **đến t**, không biết tương lai. Nếu có reactivation bên trong horizon, endpoint label **khác** “ever churn during horizon”; phải chốt một quy tắc.

**Dự báo ai churn** khác **ước lượng can thiệp nào ngăn churn**. Cần thử nghiệm hoặc causal design để đánh giá lợi ích thực của retention program, không suy từ feature importance.

## 18. Cách trình bày churn cho nhiều phòng ban

### 18.1. Dashboard quản trị tối thiểu

| Metric | Giá trị mô phỏng | Diễn giải |
| --- | ---: | --- |
| **Account churn** | **3/8 = 37,50%** | 3 paid accounts đầu kỳ về 0 |
| **Customer churn** | **2/6 = 33,33%** | 2 paid customers mất mọi paid accounts |
| **Account GRR** | **62%** | Gross retention trên account bridge |
| **Customer GRR** | **67%** | Gross retention trên customer bridge |
| **NRR base cohort** | **72%** | MRR base 1.000 → 720 |
| **New MRR** | **280** | Hai khách mới, loại khỏi NRR |
| **Total MRR** | **1.000 → 1.000** | Đã bù net base loss bằng new |
| **Churned customer IDs** | **C03, C06** | Đã aggregate theo customer |
| **Churned account IDs** | **A02, A04, A08** | Bao gồm A02 thuộc C01 retained |

Khi triển khai thực tế, dashboard còn cần **data cutoff**, mẫu số, thời điểm billing, currency, plan/role, tên nguồn, CI/uncertainty khi phù hợp và các điểm gãy do metric definition change.

### 18.2. Cách viết executive summary đúng

> “Trong bộ dữ liệu thuê bao giả định từ 01/10 đến 01/11/2026, **3 trong 8 tài khoản trả phí đầu kỳ** ngừng trả tiền (account churn **37,5%**), nhưng chỉ **2 trong 6 khách hàng trả phí đầu kỳ** rời bỏ hoàn toàn (customer churn **33,33%**) do một khách hàng vẫn giữ workspace trả phí. Base cohort giảm MRR từ **1.000 xuống 720**, tương đương **NRR 72%**. Ở cấp khách hàng, lost 130, contraction 200 và expansion 50 cho **GRR 67%**. Hai khách hàng mới thêm 280 MRR khiến **tổng MRR cuối kỳ vẫn là 1.000**, nhưng không có nghĩa retention khỏe. Cần kiểm tra account migration, hủy hợp đồng, giảm gói, nguồn cung/giá trị và billing trước khi quy nguyên nhân.”

Đây là một báo cáo tốt hơn câu **“tháng 10 doanh thu không giảm, nên churn bằng 0”** — câu sau sai vì đã lấy tổng tăng trưởng trừ tổn thất mà che churn của base.

### 18.3. Churn theo account và customer nên được đặt cạnh nhau

Không nhất thiết phải chọn **chỉ một** metric. Một doanh nghiệp nhiều account/customer nên theo dõi:

- **Customer churn** để quản trị mối quan hệ và hợp đồng.
- **Account churn** để biết workspace nào đang đóng hoặc chuyển trạng thái.
- **NRR/GRR** để đo retention kinh tế.
- **Account consolidation/migration** để phân biệt churn thật với tái cấu trúc.
- **Adoption/usage theo user/seat** làm leading indicator, không thay paid outcome.

**Chú thích đặc biệt cho GRR:** Nếu tổ chức so GRR giữa kỳ/bộ phận, phải giữ **cùng grain** và cùng quy tắc tách lost/contraction/expansion, hoặc công bố điều chỉnh.

### 18.4. Với sản phẩm không có MRR

Nếu sản phẩm chủ yếu có **giao dịch không định kỳ**, các khái niệm **MRR, GRR, NRR thuê bao** có thể không phù hợp trực tiếp. Có thể phân tích:

- **Customer repeat transaction rate** ở cửa sổ đủ kỳ.
- **Customer revenue retention theo cohort**, nhưng phải xác định baseline revenue, seasonality và số đơn có cơ hội xảy ra.
- **GMV/booking value, take rate, net revenue** với định nghĩa riêng.
- **Reactivation** của khách mua theo mùa.
- **Meaningful retention** phù hợp chu kỳ nhu cầu.

**Không gọi tỷ số revenue tháng này/tháng trước là SaaS NRR** nếu đó là doanh thu theo đơn và những customer có nhu cầu chỉ 1–2 lần/năm. Metric phải phản ánh **đặc tính hành vi và mô hình doanh thu**.

## 19. Lỗi thường gặp khi phân tích churn

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chia **3 account churn / 6 customer đầu kỳ** | Tử số và mẫu số khác grain | Account churn 3/8; customer churn 2/6 |
| Coi A02 churn = C01 churn | C01 còn A01 paid | Aggregate theo customer trước, rồi gán trạng thái |
| Dùng 10 account từng xuất hiện làm mẫu số | Bao gồm 2 account new chưa ở risk set đầu kỳ | Chốt base paid 8 account |
| Dùng 7 account cuối kỳ làm mẫu số churn | Denominator là stock cuối, không phải at-risk đầu kỳ | Chia theo base đầu kỳ |
| Lấy MRR cuối kỳ tổng 1.000 / đầu 1.000 thành NRR 100% | Chứa new MRR 280 | Chỉ xét base cohort 720/1.000 =72% |
| Tính customer GRR bằng cộng account lost/contraction trước | Netting account expansion trong cùng customer bị bỏ qua | Aggregate customer trước rồi phân loại |
| Gọi account GRR 62% là customer GRR | Hai metric contracts khác nhau | Cùng grain với báo cáo cần so |
| Đếm khách có giảm MRR thành churned logo | Khách vẫn paid dù contraction | Churn logo chỉ khi end MRR về 0 |
| Gọi cancellation request là paid churn ngay | Khách có thể còn paid đến cuối billing cycle | Tách request, effective cancel, paid-through |
| Chỉ dùng current subscription_status rồi viết lại quá khứ | Có reactivation, refund, backfill, migration | Dùng lifecycle/effective-dated history |
| COALESCE thiếu snapshot thành 0 | Lỗi ETL bị biến thành churn giả | Missing/unknown, đối soát source và watermark |
| Lấy tổng invoices thu được làm MRR | Annual invoices, proration, taxes, credits | MRR normalization có contract riêng |
| Đưa new customer vào GRR/NRR | Đánh tráo acquisition thành retention | Khóa base cohort từ đầu |
| Đổi account ID khi migrate rồi tính churn | False churn ở account cũ và false new ở account mới | Mapping migration/effective date, công bố rule |
| Dùng FX tăng/giảm để báo expansion/contraction do khách | Chênh tỷ giá không phải thay đổi usage/plan | Constant-currency hoặc FX bridge riêng |
| Lấy median TTV từ retained rồi nói mọi khách đạt value | Selection trên nhóm được giữ | Báo coverage và cohort denominator |
| Cohort M2 chưa mature =0% | Right censoring bị biến thành churn | NA hoặc survival method |
| So churn ở các cohort tuổi rất khác nhau | Tenure/observation windows khác | So cùng cohort age, maturity |
| Dùng feature được biết sau ngày dự báo | Label leakage | Point-in-time features |
| Tuyên bố reason từ account MRR giảm | Snapshot không chứa nguyên nhân | Billing/event logs, nghiên cứu định tính |
| Chỉ nhìn logo churn, bỏ khách lớn | Không thấy mức độ lost MRR | Báo logo + revenue + concentration |
| Chỉ báo NRR cao, bỏ GRR thấp | Expansion của ít khách bù loss rộng | Báo cả GRR, churn, expansion, cohorts |
| Dùng reactivation làm new acquisition mọi lúc | Đếm mới sai và lẫn hành trình cũ | Entity history và policy reactivation |
| Trộn user inactivity với customer paid churn | Khác đối tượng và chu kỳ nhu cầu | Hai metric/contract riêng |

## 20. Checklist trước khi công bố số churn

### 20.1. Định nghĩa nghiệp vụ

- [ ] Grain là **customer, account, subscription, seat hay revenue**; mỗi đơn vị có khóa ổn định?
- [ ] “Churn” nghĩa là **paid MRR=0, cancel requested, contract expired hay inactive**? Có tách các nhãn này?
- [ ] Mốc **start, end, timezone, billing cycle** được công bố?
- [ ] Chỉ lấy entity **đang at risk đầu kỳ** vào denominator?
- [ ] Có phân biệt **new, reactivation, retained, churned** và migration?
- [ ] Có phân biệt **account churn** trong customer retained và **full customer churn**?
- [ ] Logo churn và revenue churn được báo **trên cùng một entity grain** khi cần đối chiếu?

### 20.2. Chất lượng và đối soát dữ liệu

- [ ] MRR được normalize rõ, cùng currency/price policy?
- [ ] Invoice line items và payment attempts không làm nở bản ghi MRR?
- [ ] Snapshot missing không bị mặc định bằng 0?
- [ ] Account→customer mapping có hiệu lực đúng thời điểm?
- [ ] Một account × snapshot chỉ có một giá trị MRR đã tổng hợp hợp lệ?
- [ ] Refund, credits, pauses, migrations và annual billing được xử lý theo hợp đồng metric?
- [ ] **Base MRR − lost − contraction + expansion = end base MRR**?
- [ ] **End base MRR + new + reactivation + điều chỉnh khác = end total MRR**?
- [ ] Có dữ liệu lifecycle để phát hiện churn/re-activation giữa hai snapshots nếu mục tiêu cần?
- [ ] Bảng cohort có đánh dấu **N/A chưa mature**, không điền 0?

### 20.3. Diễn giải và quyết định

- [ ] Có n logo at risk cùng tỷ lệ, không chỉ phần trăm?
- [ ] Có **GRR và NRR** cùng lost/contraction/expansion?
- [ ] Có tách **customer count, account count và MRR** thay vì đặt tất cả “churn rate”?
- [ ] Có xem **cohort age, tenure, channel mix, account size, plan, region** phù hợp?
- [ ] Có nhận diện concentration risk và khách retained nhưng contraction lớn?
- [ ] Không gọi correlation/churn predictors là causal reasons?
- [ ] Nếu đề xuất can thiệp, đã định **assignment unit, ITT, guardrails, power/stopping, follow-up**?
- [ ] Có nguồn dữ liệu, version, cutoff và caveats về số liệu thiếu/thuê bao không đồng nhất?

## 21. Bài tập thực hành

Các bài **A–C** dùng đúng bộ dữ liệu chính **8 account/6 customer đầu kỳ, 2 customer mới** ở mục 2. Bài **D** sử dụng ví dụ **cohort tháng 1–3/2026** riêng ở mục 7. Bài **E–G** là tình huống độc lập; không gộp giá trị giữa các bài.

### Bài A — Account churn khác customer churn

Đọc lại bảng A01–A08 ở mục 2.

1. Có bao nhiêu **account paid đầu kỳ** và bao nhiêu account không còn paid cuối kỳ?
2. Tính account churn rate và account retention rate.
3. Có bao nhiêu **customer paid đầu kỳ**?
4. Customer C01 có A02 ngừng trả tiền nhưng A01 vẫn paid. C01 có churn hoàn toàn không?
5. Những customer nào churn hoàn toàn?
6. Tính customer churn rate và customer retention rate.
7. Vì sao không chia **3 account churn / 6 customers**?

### Bài B — Account-level và customer-level MRR bridge

Từ bảng account đầu kỳ:

| Account | Customer | MRR start | MRR end |
| --- | --- | ---: | ---: |
| A01 | C01 | 100 | 150 |
| A02 | C01 | 200 | 0 |
| A03 | C02 | 120 | 120 |
| A04 | C03 | 80 | 0 |
| A05 | C04 | 150 | 100 |
| A06 | C04 | 50 | 50 |
| A07 | C05 | 250 | 300 |
| A08 | C06 | 50 | 0 |

1. Tính **start MRR**, **end MRR từ base**.
2. Phân loại lost, contraction và expansion **ở account grain**.
3. Tính account-level gross revenue churn, net revenue churn, GRR và NRR.
4. Aggregate theo **customer**, tính lost, contraction, expansion theo customer.
5. Tính customer-level GRR và NRR.
6. Tại sao hai GRR **khác** nhau, nhưng hai NRR **bằng** nhau?

### Bài C — MRR tổng không đổi có nghĩa churn bằng 0?

Giả sử có A09/C07 mới MRR 180 và A10/C08 mới MRR 100 ở cuối kỳ, không có reactivation.

1. MRR đầu kỳ của toàn doanh nghiệp là bao nhiêu?
2. End base MRR là bao nhiêu?
3. New MRR là bao nhiêu?
4. Total end MRR là bao nhiêu?
5. Tổng MRR không đổi, có được báo NRR 100% không?
6. Số paid accounts cuối kỳ và số paid customers cuối kỳ là bao nhiêu?
7. Viết hai câu diễn giải: một câu sai dễ gặp và một câu đúng có số liệu.

### Bài D — Cohort và churn theo tuổi

Dữ liệu riêng:

| Cohort | M0 | M1 | M2 | M3 |
| --- | ---: | ---: | ---: | ---: |
| 01/2026 | 100 | 80 | 60 | 50 |
| 02/2026 | 80 | 72 | 56 | N/A |
| 03/2026 | 120 | 96 | N/A | N/A |

Cutoff ngày 01/04/2026, tất cả số đếm là customers.

1. Tính cumulative retention M1, M2, M3 của cohort tháng 1.
2. Tính **period churn** M1→M2 của cohort tháng 1.
3. Tính **cumulative churn** đến M2 của cohort tháng 1 và giải thích vì sao nó khác period churn.
4. Tính weighted M1 retention trên ba cohort đã đủ M1.
5. Vì sao cohort 03/2026 không có M2 mà không được điền 0?
6. Nếu customer đã churn tại M1 rồi reactivated ở M2, đường **active-at-snapshot retention** có nhất thiết luôn giảm không?

### Bài E — Re-activation, account migration và dữ liệu thiếu

Đây là ba tình huống phụ tách biệt:

- **E1:** C09 có MRR tháng 8 =100, tháng 9 =0, tháng 10 =80.
- **E2:** C10 có hai workspace X1 (100 MRR) và X2 (50 MRR) đầu kỳ; cuối kỳ X1=0, X2=150 do chuyển dữ liệu và quyền dùng.
- **E3:** Bảng MRR_end của X3 **không có hàng**, nhưng X3 có MRR_start=200.

Hãy trả lời:

1. Với C09, MRR tăng 0→80 có phải expansion của **paid base đầu tháng 10** không? Tên bucket nào thích hợp?
2. Với C10, account churn bao nhiêu? Customer churn bao nhiêu? Customer MRR thay đổi thế nào?
3. Tại sao nếu gán account X1 là churn “khách hàng C10 đã rời” sẽ sai?
4. Với X3, vì sao **fillna(0)** làm churn bị thổi phồng? Cần kiểm tra gì trước khi xác nhận trạng thái?
5. Nêu ít nhất hai trường cần lưu để phân biệt **account migration** với voluntary churn.

### Bài F — Revenue churn có thể cao dù logo churn thấp

Một doanh nghiệp **độc lập** có 5 customers paid đầu kỳ:

- Một customer MRR 500 churn hoàn toàn.
- Bốn customer MRR 25 mỗi người đều tiếp tục trả, không đổi giá.

1. Tính customer churn rate.
2. Tính lost MRR và total start MRR.
3. Tính GRR và NRR (không expansion/contraction/new).
4. Tại sao báo cáo duy nhất “customer churn 20%” chưa đủ?
5. Nếu một account MRR500 là 1 trong 10 accounts của cùng một customer retained, churn có còn là **một customer churn** không?

### Bài G — Thiết kế can thiệp và bảo vệ suy luận

Một nhóm muốn giảm churn B2B bằng webinar và email nhắc sử dụng. Họ đề xuất:

> “Chỉ chọn khách hàng có mặt trong webinar để đo, so với khách không dự để tính tác động. Randomize theo account dù một customer có nhiều account và nhân viên cùng làm việc chéo. Dùng số user truy cập làm n độc lập. Khách mới trong tháng được cộng vào NRR. Nếu một customer xin cancel nhưng paid-through vẫn chưa hết, lập tức ghi churn. Hằng ngày chọn kết quả có p nhỏ nhất trong 20 phân khúc rồi dừng chương trình.”

1. Chỉ ra **ít nhất tám lỗi/giả định chưa được giải quyết**.
2. Đề xuất **randomization unit** và **ITT population** thích hợp nếu khách có nhiều account và tương tác giữa các workspace.
3. Chọn một **primary retention outcome**, một **revenue outcome** và hai **guardrails**.
4. Nêu cách xử lý **cohort maturity, cancellation request, effective paid churn, SRM, multiple testing**.
5. Giải thích vì sao dự đoán khách hàng churn không tự chứng minh webinar giúp giảm churn.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Có **8 account paid** trong base và **3 churned accounts**: A02, A04, A08. Account churn **3/8=37,50%**, retention **5/8=62,50%**. Có **6 paid customers** đầu kỳ. C01 vẫn paid qua A01 MRR150, nên không churn customer. Chỉ **C03 và C06** rời bỏ hoàn toàn. Customer churn **2/6≈33,33%**, retention **4/6≈66,67%**. Phép chia 3/6 sai vì tử số là **accounts**, mẫu số là **customers**.

**Bài B.** Base MRR đầu kỳ **1.000**, end base MRR **720**. Account grain: lost \(200+80+50=330\), contraction \(150-100=50\), expansion \((150-100)+(300-250)=100\). Gross revenue churn \((330+50)/1.000=38\%\); net revenue churn \((330+50-100)/1.000=28\%\); **GRR 62%, NRR 72%**. Customer grain: C01 300→150 (contraction150), C04 200→150 (contraction50), C03 mất80, C06 mất50, C05 expansion50. Lost **130**, contraction **200**, expansion **50**; gross churn **33%**, net churn **28%**, **GRR 67%, NRR 72%**. Khi tổng hợp account của C01 **trước khi phân loại**, account lost200 và account expansion50 trở thành customer contraction150; gross loss/GRR thay đổi. **Net change của tổng base vẫn −280**, nên NRR giữ nguyên.

**Bài C.** Total MRR start **1.000**, end base **720**, new **180+100=280**, end total **1.000**. NRR base phải là **720/1.000=72%**, **không phải 100%**. Paid accounts cuối kỳ **5 retained base+2 new=7**; paid customers cuối kỳ **4 retained base+2 new=6**. Câu sai: “MRR 1.000 không đổi nên churn bằng 0 và NRR=100%.” Câu đúng: “MRR tổng không đổi vì new 280 bù cho giảm ròng 280 ở base; **NRR=72%** và **2/6 paid customers đầu kỳ đã churn**.”

**Bài D.** Cohort 01/2026: M1 **80/100=80%**, M2 **60/100=60%**, M3 **50/100=50%**. M1→M2 period churn \((80-60)/80=25\%\). Cumulative churn tới M2 \(1-60/100=40\%\). Hai tỷ lệ khác vì một tỷ lệ tính **trên 80 customer còn at risk tại M1**, tỷ lệ kia tính **trên 100 customer tại M0**. Weighted M1 retention \((80+72+96)/(100+80+120)=248/300≈82,67\%\). March M2 chưa đến cutoff nên **N/A**, không phải 0. Nếu cho reactivation, **active-at-snapshot** retention có thể tăng; survival “chưa từng churn” là khái niệm khác và không tăng.

**Bài E.** E1: C09 đầu tháng 10 MRR=0 nên **không thuộc paid base**; tăng 0→80 nên đưa vào **reactivation MRR** nếu nhận diện được khách đã từng paid, không gọi là expansion paid base. E2: account X1 **churned account** nếu định nghĩa theo paid MRR cuối kỳ, còn X2 tăng 50. Customer C10 giữ **100+50=150 MRR đầu và cuối**, nên **customer churn=0** và **customer net MRR change=0**. Có thể cần bucket **workspace consolidation/migration** thay vì phân tích mất khách. E3: thiếu snapshot X3 là **unknown**, không có bằng chứng MRR=0; cần kiểm tra billing source, subscription status, account inventory, snapshot completeness, watermark/late events. Các trường hữu ích: **migration_from_account_id, migration_to_account_id, effective_at, customer_id_at_event, cancel_reason, subscription_id**, cùng ngày paid-through.

**Bài F.** Start MRR \(500+4(25)=600\). Một trong năm customers churn ⇒ **logo churn 1/5=20%**. Lost MRR **500**, gross churn \(500/600≈83,33\%\); **GRR=NRR=(600-500)/600=100/600≈16,67\%\)** (không có expansion/contraction). Mất một customer lớn chi phối retention kinh tế; chỉ nói logo churn 20% sẽ che **83,33% base MRR bị mất**. Nếu workspace MRR500 chỉ là một account trong customer vẫn trả tiền qua account khác, **customer churn không tăng** vì khách vẫn retained, dù account churn có thể tăng.

**Bài G.** Những vấn đề: (1) người tham dự webinar **tự chọn**, selection/confounding; (2) nhóm điều trị thực phải được xác định theo **assignment trước can thiệp**, không lọc người đã tham dự; (3) nhiều account thuộc cùng customer có interference nên randomize account có thể contamination; (4) users trong cùng customer không độc lập; (5) cộng new MRR vào NRR là sai; (6) cancel requested khác paid churn effective; (7) cần theo dõi đủ billing window, right censoring; (8) SRM phải theo **đơn vị phân bổ thực**; (9) chọn p nhỏ nhất trong 20 subgroup là multiple testing/cherry-picking; (10) dừng tùy tiện theo p-value gây optional stopping; (11) cần phân tích hỗ trợ/chi phí, credit và guardrails; (12) chưa kiểm tra event/billing quality. Với team/workspace ảnh hưởng lẫn nhau, có thể **randomize theo customer**, ITT trên **all eligible customers assigned**, không chỉ attendees. Primary: **customer paid retention tại kỳ gia hạn đã chốt**; revenue outcome: **customer-level NRR/GRR** trên base; guardrails: **chi phí hỗ trợ, khiếu nại, email opt-out, giảm giá/credit**. Chốt horizon, dunning/grace, alpha/MDE, stopping, SRM, data maturity trước. Model dự đoán churn chỉ **xếp hạng rủi ro**, không chứng minh treatment có tác dụng; cần randomized test hoặc causal design phù hợp.

</details>

## 22. Ghi nhớ

- **Churn phải có grain:** account, customer, user/seat, subscription hay doanh thu. Không trộn tử số ở một grain với mẫu số ở grain khác.
- **Account churn** trong ví dụ là **3/8=37,50%**; **customer churn** là **2/6≈33,33%**, vì **C01 mất A02 nhưng vẫn paid qua A01**.
- **Logo churn** đếm số entity rời bỏ hoàn toàn; **contraction** là giảm MRR ở entity còn trả tiền; **expansion** là tăng MRR ở entity còn trả tiền.
- Tại **account grain**, lost330 + contraction50 − expansion100 ⇒ **GRR 62%, NRR 72%**.
- Tại **customer grain**, lost130 + contraction200 − expansion50 ⇒ **GRR 67%, NRR 72%**. **GRR phụ thuộc cách phân loại ở grain**, NRR của cùng base MRR aggregate vẫn **72%** trong fixture.
- **NRR chỉ đo nhóm khách hàng/tài khoản trả phí đầu kỳ**. Hai khách hàng mới có MRR 280 làm total MRR 1.000→1.000 nhưng **không biến NRR thành 100%**.
- **Paid churn khác cancel request và usage inactivity**. Cần hợp đồng về paid-through date, snapshot cutoff, lifecycle và chu kỳ nhu cầu.
- **Cohort retention** phải so cùng tuổi cohort; **N/A chưa đủ kỳ** không phải 0% churn, và period churn khác cumulative churn.
- **Missing snapshot không tự là MRR=0**; account migrations, FX, subscription changes, reactivations và delayed billing corrections cần được xử lý minh bạch.
- Kết luận thực tiễn cần **logo churn + revenue GRR/NRR + cohort + nguyên nhân đã kiểm chứng + guardrails**, không chỉ tỷ lệ cuối kỳ.

Trước khi gửi một con số churn, hãy tự hỏi: **“Đây là mất người dùng, tài khoản, khách hàng hay MRR của nhóm đầu kỳ — và chúng ta có đang vô tình tính khách mới, chuyển workspace hoặc thiếu dữ liệu thành câu chuyện giữ chân sai không?”**





