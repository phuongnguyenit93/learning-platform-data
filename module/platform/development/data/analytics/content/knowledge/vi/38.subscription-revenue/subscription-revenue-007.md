# Phân biệt tỷ lệ mất khách hàng với tỷ lệ mất doanh thu định kỳ

Một sản phẩm SaaS có **12 khách hàng doanh nghiệp trả phí** ở đầu tháng. Sang cuối tháng, **3 khách hàng ngừng thuê bao**, tức tỷ lệ mất khách hàng là **25%**. Nhưng ba khách đó chỉ đóng góp **7% MRR đầu kỳ**. Cùng lúc, một số khách còn lại nâng cấp, một số hạ gói, công ty thu hút khách mới và có khách cũ quay lại. Kết quả: **MRR cuối kỳ tăng 8%**, trong khi doanh thu định kỳ của **chính nhóm khách đầu kỳ lại giảm 7%**. Nếu chỉ báo “số khách không đổi” hoặc “MRR tăng”, người quản lý có thể bỏ qua vấn đề giữ chân; nếu chỉ báo “churn 25%”, người quản lý lại có thể đánh giá quá mức số doanh thu đã mất.

Trong chương **Doanh thu thuê bao** của module **DATA_ANALYTICS**, chúng ta học cách phân biệt **customer/logo churn**, **MRR lost from churned accounts**, **gross revenue churn**, **net revenue churn**, **Gross Revenue Retention (GRR)** và **Net Revenue Retention (NRR)**. Bài học biến câu hỏi kinh doanh thành một kế hoạch phân tích: khóa quần thể, thời gian và đơn vị; dựng bảng biến động MRR; phân tách **churn, contraction, expansion, new business và reactivation**; đối soát công thức; làm rõ dữ liệu chưa trưởng thành; sau đó đưa ra hành động có căn cứ.

Ví dụ xuyên suốt sử dụng **dữ liệu giả định** của 12 tài khoản B2B, kỳ tháng **11/2026**, hai snapshot **01/11** và **01/12**, cùng thời điểm chốt dữ liệu **10/12/2026, 12:00 giờ Việt Nam**. Mọi giá trị MRR được đo bằng **triệu VND mỗi tháng, chưa VAT**, với số đầu kỳ **1.000**, cuối kỳ **1.080**. Các con số chỉ phục vụ học tập, **không phải dữ liệu thật của Rental App hay doanh nghiệp nào**.

> **Quy tắc xuyên suốt:** *mất khách hàng* là biến động về **số lượng tài khoản trả phí**; *mất doanh thu định kỳ* là biến động về **giá trị MRR**. Chúng có mẫu số và ý nghĩa khác nhau. Hơn nữa, **MRR là run-rate theo trạng thái thuê bao**, không đồng nghĩa doanh thu đã hạch toán trong kỳ, tiền thu trong kỳ hoặc lợi nhuận.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **đơn vị khách hàng** phù hợp: account, organization, billing customer, user hay subscription, và tránh đếm một khách nhiều lần.
2. Tính **logo/customer churn rate** trên số khách trả phí ở **đầu kỳ**.
3. Tính **MRR lost from churned customers** và tỷ lệ MRR mất riêng vì khách rời đi.
4. Phân biệt churn **toàn tài khoản** với **contraction** do hạ gói, giảm số ghế hay ưu đãi thêm.
5. Tính **gross MRR/revenue churn**, bao gồm khoản giảm từ churn **và contraction** theo định nghĩa đã khóa.
6. Tính **net MRR/revenue churn**, bù trừ expansion của **nhóm tài khoản đầu kỳ**, không bù bằng khách mới hoặc khách tái kích hoạt.
7. Tính và diễn giải **Gross Revenue Retention (GRR)** và **Net Revenue Retention (NRR)**.
8. Lập **MRR waterfall**: opening − churn − contraction + expansion + new + reactivation = closing.
9. Hiểu tại sao **customer churn có thể cao hơn revenue churn**, và trường hợp đảo lại.
10. Đọc đúng tín hiệu **MRR cuối kỳ tăng nhưng NRR của opening cohort dưới 100%**.
11. Xử lý khách mới, tái kích hoạt, tạm ngưng, gia hạn, dunning và hủy đã đặt lịch theo **ngày hiệu lực**.
12. Chuẩn hóa hợp đồng tháng/năm về MRR, tách **MRR, ARR, billed amount, cash và recognized revenue**.
13. Đối soát snapshot với sự kiện thay đổi thuê bao, kiểm soát **as-of, late-arriving data và trùng bản ghi**.
14. Viết Python/pandas để dựng hai snapshot và kiểm tra các bất biến **số khách, MRR và retention**.
15. Viết SQL tính churn theo account grain, có kiểm tra lịch sử để tách **new** và **reactivation**.
16. Lập báo cáo theo cohort/segment, phân tích rủi ro mất khách lớn và đề xuất biện pháp giữ chân **không đánh đồng tương quan với nhân quả**.

## 2. Trước khi tính: khách hàng nào được đếm?

Với SaaS B2B, một tổ chức có thể có **nhiều người dùng, nhiều gói thuê bao, nhiều hóa đơn và một hoặc vài billing contacts**. Nếu lấy số `user_id` có hoạt động làm mẫu số customer churn, một tổ chức có 200 nhân viên có thể bị đếm thành 200 khách; khi hủy một gói nhỏ, nhiều nhân viên biến mất khỏi activity, nhưng doanh nghiệp chưa chắc mất cả tài khoản trả phí.

**Data contract của bài:**

| Đối tượng | Khóa/đơn vị | Ý nghĩa trong bài |
| --- | --- | --- |
| **Customer/logo** | `account_id` duy nhất | Một tổ chức trả phí, bất kể số người dùng hay số subscription. |
| **Paid active at snapshot** | `account_id` có **MRR dương** tại snapshot được chốt | Tài khoản được đếm trong mẫu số churn. |
| **Subscription** | `subscription_id` | Hợp đồng/gói dưới một account; phải tổng về account trước khi đếm logo. |
| **MRR** | Triệu VND/tháng | Giá trị thuê bao định kỳ chuẩn hóa ở snapshot, sau ưu đãi áp dụng theo contract, chưa VAT. |
| **Churned customer** | `account_id` có MRR đầu kỳ dương, cuối kỳ bằng 0 | Mất tài khoản trả phí theo **snapshot definition**. |
| **Contraction** | Account còn trả phí nhưng MRR giảm | Không phải logo churn; là mất giá trị định kỳ. |
| **Expansion** | Account còn trả phí nhưng MRR tăng | Nâng cấp, thêm ghế hoặc tăng giá định kỳ, nếu policy xem là expansion. |
| **New customer** | Không trả phí ở đầu kỳ và **lần đầu trở thành khách trả phí** trong kỳ | Không thuộc nhóm khách đầu kỳ. |
| **Reactivated** | Không trả phí ở đầu kỳ nhưng **đã từng trả phí trước đó**, nay quay lại | Không gộp vào new nếu chính sách phân biệt. |

Trong thực tế, có thể cần khóa ở **`billing_account_id`** hoặc **`organization_id`** nếu tổ chức dùng nhiều tài khoản thanh toán; mục tiêu là **một entity khách hàng ổn định** qua kỳ. Với SaaS cá nhân B2C, một `person_id` có thể là grain tốt hơn, nhưng cần đánh giá quyền riêng tư và độ tin cậy của định danh.

### 2.1. Không nhầm mất một subscription với mất một customer

Account X có gói A MRR 40 triệu và gói B MRR 60 triệu. X hủy gói A, giữ B:

- **Subscription churn:** một subscription đã hủy.
- **Customer/logo churn:** **0 account**, vì X vẫn trả phí.
- **MRR contraction:** **40 triệu**, từ 100 xuống 60.

Chỉ khi **tất cả MRR đủ điều kiện của account về 0**, X mới là **logo churn** theo định nghĩa snapshot của bài.

## 3. Khóa cửa sổ và mốc chốt trước khi so

Chọn tháng 11/2026 theo **giờ Việt Nam (UTC+07:00)**:

- **Snapshot mở kỳ:** `2026-11-01T00:00:00+07:00`.
- **Snapshot đóng kỳ:** `2026-12-01T00:00:00+07:00` — trạng thái ngay khi tháng 11 kết thúc.
- **Dữ liệu được biết đến:** `as_of = 2026-12-10T12:00:00+07:00`.
- **Bộ tài khoản mở kỳ:** những account có **MRR dương** tại 01/11.
- **MRR đầu kỳ:** tổng MRR của đúng những account đó tại 01/11.
- **MRR cuối kỳ:** tổng MRR của mọi account active ở 01/12, bao gồm khách mới và tái kích hoạt.
- **MRR retained cohort:** MRR ở 01/12 nhưng **chỉ tính account có MRR dương tại 01/11**.

Mốc `as_of` khác ngày snapshot: một thay đổi thuê bao có **hiệu lực** ngày 30/11 có thể được nguồn tính cước nạp ngày 03/12; đến ngày 10/12 nó vẫn được đưa vào snapshot cuối tháng 11, nếu quy tắc restatement cho phép. Bản ghi hiệu lực sau 01/12 **không được kéo ngược** vào cuối tháng 11.

### 3.1. Date basis cần ghi rõ

| Trường | Câu hỏi |
| --- | --- |
| `effective_at` | Khi nào MRR thực sự thay đổi theo hợp đồng? |
| `cancel_requested_at` | Khách yêu cầu hủy khi nào? |
| `cancel_effective_at` | Gói ngừng có hiệu lực khi nào? |
| `posted_at`/`ingested_at` | Khi nào kho dữ liệu **nhận/biết** sự kiện? |
| `snapshot_at` | Trạng thái thuê bao được đo tại thời điểm nào? |
| `invoice_date` | Khi nào hóa đơn được phát hành? |
| `payment_captured_at` | Khi nào tiền được thu? |
| `revenue_recognition_period` | Kỳ nào kế toán cho phép ghi nhận doanh thu? |

**Không lấy `cancel_requested_at` làm ngày churn** nếu thuê bao vẫn được cung cấp và trả phí đến `cancel_effective_at` sau đó. Không lấy ngày hóa đơn để dựng active MRR nếu hóa đơn có thể phát trước cả năm.

## 4. Ký hiệu và mô hình thay đổi MRR

Đặt:

- \(N_0\): số khách trả phí ở đầu kỳ.
- \(M_0\): tổng MRR đầu kỳ từ nhóm khách đầu kỳ.
- \(L\): số khách đầu kỳ có MRR về 0 ở cuối kỳ.
- \(C\): MRR đầu kỳ mất toàn bộ vì **logo churn**.
- \(D\): **Contraction MRR** giảm ở các tài khoản còn active.
- \(E\): **Expansion MRR** tăng ở các tài khoản còn active.
- \(W\): **New MRR** từ khách trả phí lần đầu, không có trong nhóm đầu kỳ.
- \(R\): **Reactivation MRR** từ khách không active đầu kỳ nhưng từng trả phí.
- \(M_1\): tổng MRR cuối kỳ từ mọi tài khoản active.

Với phân loại biến động **rời nhau**, công thức:

\[
\boxed{M_1=M_0-C-D+E+W+R.}
\]

Số khách cuối kỳ:

\[
\boxed{N_1=N_0-L+N_{\mathrm{new}}+N_{\mathrm{reactivated}}.}
\]

Hai công thức **không đủ** để kiểm tra mọi event trong kỳ nếu có account churn rồi tái kích hoạt trước cuối kỳ, hoặc nhiều lần đổi gói. Bài dùng **snapshot opening–closing**, nên mỗi account đầu kỳ được so trạng thái tại hai mốc; event-level churn trong kỳ là một chỉ số khác.

### 4.1. Không có mẫu số chung cho mọi loại churn

**Customer churn** dùng **số khách đầu kỳ**. **Revenue churn** dùng **MRR đầu kỳ**. Vì vậy \(\frac{L}{N_0}\) và \(\frac{C+D}{M_0}\) không thể so trực tiếp như thể cả hai là tỷ lệ mất “cùng một lượng”.

## 5. Bộ dữ liệu chính: 12 tài khoản trả phí ở đầu tháng

Giá trị MRR bên dưới đều là **triệu VND/tháng**, sau ưu đãi định kỳ theo hợp đồng, không gồm VAT.

| Account | MRR 01/11 | MRR 01/12 | Phân loại theo snapshot |
| --- | ---: | ---: | --- |
| **A** | **300** | **240** | Còn trả phí, **contraction 60**. |
| **B** | **200** | **250** | Còn trả phí, **expansion 50**. |
| **C** | **150** | **150** | Còn trả phí, không đổi. |
| **D** | **100** | **120** | Còn trả phí, **expansion 20**. |
| **E** | **80** | **80** | Còn trả phí, không đổi. |
| **F** | **60** | **50** | Còn trả phí, **contraction 10**. |
| **G** | **40** | **0** | **Churned account**, mất 40 MRR. |
| **H** | **30** | **30** | Còn trả phí, không đổi. |
| **I** | **20** | **0** | **Churned account**, mất 20 MRR. |
| **J** | **10** | **0** | **Churned account**, mất 10 MRR. |
| **K** | **5** | **5** | Còn trả phí, không đổi. |
| **L** | **5** | **5** | Còn trả phí, không đổi. |
| **Tổng account đầu kỳ** | **1.000** | **930** | **12 ban đầu; 9 còn trả phí**. |

Ba tài khoản không có MRR đầu kỳ nhưng active cuối kỳ:

| Account | MRR 01/11 | MRR 01/12 | Lịch sử |
| --- | ---: | ---: | --- |
| **M** | 0 | **80** | **Khách mới**, trả phí lần đầu tháng 11. |
| **N** | 0 | **40** | **Khách mới**, trả phí lần đầu tháng 11. |
| **O** | 0 | **30** | **Tái kích hoạt**: từng trả phí trước tháng 11, đã không active ở đầu kỳ. |
| **Tổng bổ sung** | **0** | **150** | **2 new + 1 reactivated**. |

Đối soát đầu và cuối:

\[
M_0=300+200+150+100+80+60+40+30+20+10+5+5
=\boxed{1.000}.
\]

\[
M_{1,\mathrm{opening\ cohort}}=\boxed{930}.
\]

\[
M_1=930+80+40+30=\boxed{1.080}.
\]

Số khách cuối kỳ:

\[
N_1=12-3+2+1=\boxed{12\text{ accounts}}.
\]

**Mọi khoản ở ví dụ chính là giả định độc lập với các ví dụ minh họa ở phần sau.** Không cộng dữ liệu của các tình huống độc lập vào 12 account.

## 6. Tính customer/logo churn rate

Trong 12 tài khoản trả phí đầu kỳ, ba tài khoản G, I, J không còn MRR cuối kỳ.

\[
\boxed{
\mathrm{LogoChurnRate}
=\frac{L}{N_0}
=\frac{3}{12}
=25\%.
}
\]

Tỷ lệ **giữ chân logo** của nhóm đầu kỳ:

\[
\mathrm{LogoRetention}=1-\frac{3}{12}
=\boxed{75\%}.
\]

Đây là **monthly snapshot logo churn** của nhóm đầu kỳ, **không phải** tỷ lệ user không hoạt động hoặc tỷ lệ subscription bị downgrade. Khách M/N/O **không được thêm vào mẫu số 12** để làm churn trông thấp hơn.

### 6.1. Vì sao số khách cuối kỳ bằng đầu kỳ vẫn có churn?

Kỳ này:

- Mất **3** khách đầu kỳ.
- Có **2** khách trả phí mới.
- **1** khách trước kia đã rời đi quay lại.

Vì vậy \(12-3+2+1=12\). **Net logo growth = 0%** không có nghĩa không mất khách; gross logo churn vẫn **25%**. Doanh nghiệp có thể tốn chi phí mua mới để bù khách rời đi dù báo cáo tổng số khách đứng yên.

## 7. MRR mất vì các khách đã churn: chỉ 7%

Ba account churn là:

- G: **40** triệu MRR.
- I: **20** triệu MRR.
- J: **10** triệu MRR.

\[
C=40+20+10=\boxed{70\text{ triệu VND MRR}}.
\]

Tỷ lệ MRR mất **chỉ do những logo rời đi**:

\[
\boxed{
\mathrm{ChurnedLogoMRRRate}
=\frac{C}{M_0}
=\frac{70}{1.000}
=7\%.
}
\]

So sánh:

| Metric | Tử số | Mẫu số | Kết quả |
| --- | --- | --- | ---: |
| **Logo churn** | **3 khách rời đi** | **12 khách đầu kỳ** | **25%** |
| **MRR mất vì logo churn** | **70 triệu** | **1.000 triệu MRR đầu kỳ** | **7%** |

Trong ví dụ, những account rời đi có **MRR nhỏ hơn mức bình quân đầu kỳ**. MRR bình quân của toàn bộ account đầu kỳ là \(1.000/12\approx83{,}33\) triệu/account, còn nhóm churn chỉ \(70/3\approx23{,}33\) triệu/account. Do đó một tỷ lệ mất **logo cao** có thể đi cùng tỷ lệ **MRR mất từ logo thấp**.

**Lưu ý về tên:** một số dashboard gọi \(C/M_0\) là “MRR churn rate”; số khác dùng “gross revenue churn” gồm cả contraction. Để tránh hiểu lầm, hãy đặt tên **`churned_account_mrr_rate`** nếu chỉ đo MRR mất từ tài khoản rời đi.

## 8. Contraction: khách không mất nhưng MRR vẫn giảm

Hai account còn trả phí nhưng giảm tiền thuê bao:

- **A:** 300 → 240, giảm **60** triệu MRR.
- **F:** 60 → 50, giảm **10** triệu MRR.

\[
\boxed{D=60+10=70\text{ triệu VND}}.
\]

**Contraction** có thể do hạ gói, giảm số ghế, giảm usage commitment, tái đàm phán giảm giá hay credit định kỳ. Trong fixture, A và F **vẫn active**, nên không thuộc tử số customer churn.

Nếu chỉ nhìn ba logo đã rời đi, bộ phận Customer Success sẽ bỏ sót **70 triệu MRR suy giảm** ở tài khoản còn giữ được. Với sản phẩm bán theo tổ chức, contraction có thể là dấu hiệu đi trước của churn, nhưng **không tự chứng minh** những account này sẽ rời đi trong tháng tiếp theo.

### 8.1. Contraction khác hoàn tiền một lần

Một khoản refund **không lặp lại** 10 triệu trong tháng có thể làm giảm **recognized revenue hoặc cash**, nhưng **không nhất thiết làm giảm MRR run-rate**. Chỉ ghi contraction khi giá trị **cam kết định kỳ tại snapshot giảm** theo data contract, không lấy mọi credit note hay hoàn tiền ngắn hạn làm contraction MRR.

## 9. Expansion: giữ khách và tăng MRR từ chính nhóm đầu kỳ

Hai account còn trả phí nhưng tăng MRR:

- **B:** 200 → 250, tăng **50**.
- **D:** 100 → 120, tăng **20**.

\[
\boxed{E=50+20=70\text{ triệu VND}}.
\]

**Expansion** gồm nâng gói, thêm ghế trả phí, tăng contract run-rate hoặc cross-sell định kỳ trên **account đã active đầu kỳ**. Cần xác nhận các điều chỉnh đều có hiệu lực và đủ điều kiện MRR ở 01/12, không chỉ có một **invoice bất thường**.

Ở fixture, \(D=70\) và \(E=70\), nên expansion **bù đúng phần contraction**, nhưng **không bù phần mất logo 70**. Nhóm account đầu kỳ từ 1.000 xuống 930 MRR.

## 10. Gross revenue churn: tính cả churn và contraction

Theo **định nghĩa được khóa trong bài**:

\[
\boxed{
\mathrm{GrossMRRChurnRate}
=\frac{C+D}{M_0}.
}
\]

Thay số:

\[
\frac{70+70}{1.000}
=\boxed{14\%}.
\]

Đây là tỷ lệ MRR gốc bị mất **trước khi được bù bởi expansion**, xét cùng nhóm khách trả phí đầu kỳ. Một dashboard dùng đúng công thức này cũng có thể gọi là **gross revenue churn**.

**Phân biệt ba số rất dễ bị nhầm:**

- **25%**: logo churn theo **số account**.
- **7%**: MRR mất **chỉ do account churn**.
- **14%**: gross MRR churn **gồm churn + contraction**.

Nếu muốn dùng tên “gross revenue churn”, phải ghi rõ **có bao gồm contraction hay không**, revenue basis là MRR hay recognized revenue và quần thể là opening cohort nào. Không so các số của hai báo cáo khi cùng tên nhưng công thức khác.

## 11. Gross Revenue Retention (GRR)

**GRR** đo tỷ lệ MRR giữ lại từ **nhóm khách đầu kỳ**, **không cho expansion bù lại phần mất**:

\[
\boxed{
\mathrm{GRR}
=\frac{M_0-C-D}{M_0}
=1-\mathrm{GrossMRRChurnRate}.
}
\]

Ví dụ:

\[
\mathrm{GRR}
=\frac{1.000-70-70}{1.000}
=\boxed{86\%}.
\]

GRR không bao gồm MRR từ new hoặc reactivated, không cộng expansion; vì vậy một doanh nghiệp có NRR cao nhờ upsell vẫn có thể có **GRR thấp**, cho thấy **tổn thất và hạ gói** đang cần xử lý.

### 11.1. Giới hạn của GRR

Trong công thức đơn giản, \(0\le\mathrm{GRR}\le100\%\), miễn là mọi account opening cohort có MRR không âm, contraction/churn không bị ghi quá giá trị đầu kỳ và không trùng nhau. Nếu thấy GRR **trên 100%** do dữ liệu này, phải kiểm tra có **expansion/new MRR bị đưa sai vào tử số**, refund âm bất thường hoặc thay đổi currency/identity.

## 12. Net revenue churn: cho phép expansion bù phần mất

**Net MRR churn rate** xét MRR bị mất từ opening cohort **sau khi trừ expansion**:

\[
\boxed{
\mathrm{NetMRRChurnRate}
=\frac{C+D-E}{M_0}.
}
\]

Ví dụ:

\[
\frac{70+70-70}{1.000}
=\boxed{7\%}.
\]

**Net churn có thể âm** nếu expansion lớn hơn churn + contraction. Khi đó MRR từ **cùng nhóm khách đầu kỳ** tăng. **Âm không phải lỗi dữ liệu**, miễn là nguồn và định nghĩa đúng.

### 12.1. Vì sao new MRR không được trừ vào net churn?

New business là khả năng **mua khách mới**, còn net churn/NRR đo khả năng **giữ và mở rộng khách đã có đầu kỳ**. Nếu đưa +120 new MRR vào để giảm tử số churn, hai công ty có cùng vấn đề retention nhưng khác ngân sách acquisition sẽ có retention metrics không so sánh được.

Tương tự, **reactivation +30** không phải expansion của opening cohort vì account O **không trả phí vào đầu kỳ**.

## 13. Net Revenue Retention (NRR)

**NRR** giữ lại MRR của **chính 12 account đầu kỳ**, sau churn, contraction và expansion:

\[
\boxed{
\mathrm{NRR}
=\frac{M_0-C-D+E}{M_0}.
}
\]

Thay số:

\[
\mathrm{NRR}
=\frac{1.000-70-70+70}{1.000}
=\frac{930}{1.000}
=\boxed{93\%}.
\]

Quan hệ với net churn:

\[
\boxed{\mathrm{NRR}=1-\mathrm{NetMRRChurnRate}.}
\]

Vì net churn 7%, NRR 93%. Đây là **khả năng giữ lại giá trị định kỳ từ nhóm khách đầu kỳ**, không phải mức tăng tổng MRR, không phải tỷ lệ gia hạn hợp đồng chỉ theo số đơn và không phải tỷ suất lợi nhuận.

### 13.1. GRR và NRR bổ sung nhau

| Metric | Có bù expansion không? | Có tính khách mới không? | Fixture |
| --- | --- | --- | ---: |
| **GRR** | **Không** | **Không** | **86%** |
| **NRR** | **Có, từ account đầu kỳ** | **Không** | **93%** |
| **Ending MRR growth** | Phản ánh tất cả biến động | **Có** | **+8%** |

Đặt GRR cạnh NRR giúp phát hiện mô hình **“churn nhiều nhưng bù bằng upsell”**. Nếu chỉ xem NRR, tổn thất gross có thể bị che bởi một vài account lớn tăng chi tiêu.

## 14. New MRR và reactivation phải tách riêng

Tại snapshot đầu kỳ, M và N chưa từng là khách trả phí; O từng trả phí trong quá khứ nhưng không active ở 01/11:

\[
W=M+N=80+40=\boxed{120\text{ triệu VND}},
\]

\[
R=O=\boxed{30\text{ triệu VND}}.
\]

**New MRR** không đo tỷ lệ giữ chân khách cũ. **Reactivation** cũng không thuộc nhóm mở kỳ nếu ở 01/11 MRR=0. Một nhóm Customer Success có thể chủ động win-back O, nhưng thành tích đó phải được báo trong **reactivation/win-back**, không đưa vào NRR 93%.

Trong dữ liệu thực, nếu **không có lịch sử first-paid/paid-active** để phân biệt M/N với O, hãy ghi bucket **`unknown_new_vs_reactivated`** và yêu cầu bổ sung history. Đừng gán mọi account chỉ xuất hiện cuối kỳ thành **khách mới**.

## 15. MRR waterfall: đối soát đầu kỳ tới cuối kỳ

~~~text
Opening MRR (12 accounts)       1.000 triệu VND
             │
             ├── Churned logos     −70
             ├── Contraction       −70
             ├── Expansion         +70
             │
             ▼
Opening-cohort ending MRR        930
             │
             ├── New MRR          +120
             ├── Reactivation      +30
             ▼
Closing MRR (12 accounts)       1.080 triệu VND
~~~

Công thức:

\[
\boxed{1.000-70-70+70+120+30=1.080.}
\]

Mức tăng **tổng MRR**:

\[
\frac{1.080-1.000}{1.000}
=\boxed{8\%}.
\]

Đây là **net MRR growth**, khác với **NRR 93%**. Nếu chỉ trình bày “doanh thu định kỳ tăng 8%”, người đọc không biết **93% MRR của khách đầu kỳ được giữ lại**, còn 150 MRR mới/tái kích hoạt phải dùng để bù cho 70 MRR suy giảm ròng.

### 15.1. Hai đối soát độc lập

Theo **giá trị**:

\[
1.000-70-70+70+120+30=\boxed{1.080}.
\]

Theo **số account**:

\[
12-3+2+1=\boxed{12}.
\]

**Cả hai** phải khớp khi snapshot/identity đã khóa. Nếu giá trị khớp nhưng số account khác, cần xem nhiều subscription cùng account, duplicate customer IDs hoặc account đã hợp nhất. Nếu số account khớp mà MRR không khớp, xem currency, discount, proration, thiếu expansion/contraction.

## 16. Tại sao churn 25% nhưng doanh thu tăng 8% không mâu thuẫn?

Trong kỳ, ba logo G, I, J có **tổng MRR nhỏ hơn** account A hoặc B. Mất 3/12 logo là mất **25% số tài khoản**, nhưng chỉ mất **70/1.000 = 7% MRR** vì logo churn. Các account còn lại có contraction 70, expansion 70 và có **150 MRR từ new/reactivation**, nên tổng kết là +80.

Hãy đọc đủ bốn ý:

1. **Logo churn cao:** 25% số account mở kỳ rời đi; cần đánh giá trải nghiệm và mức độ phù hợp phân khúc.
2. **Mất MRR từ logo nhỏ:** 7% giá trị mở kỳ; nhóm rời đi là khách có MRR tương đối thấp.
3. **Gross MRR loss đáng kể:** thêm contraction 70, nên gross MRR churn **14%**, GRR **86%**.
4. **Nguồn tăng trưởng không phải retention:** NRR **93%**, nhưng new/reactivation cộng 150 giúp ending MRR tăng 8%.

**Không suy ngay “mất khách nhỏ nên không quan trọng”.** Khách nhỏ có thể có tốc độ tăng giá trị cao, mang referral, thuộc thị trường chiến lược hoặc có churn như một tín hiệu sớm của lỗi trải nghiệm. Cần kết hợp **đóng góp lợi nhuận, cohort và nguyên nhân** trước khi chọn ưu tiên.

## 17. Tình huống đảo lại: ít logo churn nhưng mất nhiều MRR

**Ví dụ độc lập**, không cộng vào fixture 12 account: có **12 tài khoản, đầu kỳ 1.000 triệu MRR**; trong kỳ chỉ **một account lớn MRR 300 triệu** rời đi; giả sử không có contraction, expansion, new hoặc reactivation.

\[
\mathrm{LogoChurn}=\frac{1}{12}\approx\boxed{8{,}33\%},
\]

\[
\mathrm{MRRLostFromChurnedLogos}=\frac{300}{1.000}=\boxed{30\%},
\]

\[
\mathrm{EndingMRR}=1.000-300=\boxed{700}.
\]

**8,33% khách rời đi** mà **30% MRR biến mất**: nếu chỉ quản trị theo số logo, doanh nghiệp sẽ đánh giá thấp rủi ro **customer concentration**.

### 17.1. Nguy cơ tập trung doanh thu

Với B2B, nên báo:

- Tỷ trọng MRR của **top 1/top 5/top 10** account.
- Logo churn theo band MRR đầu kỳ.
- **Churned MRR theo nhóm khách lớn**.
- Số hợp đồng sắp đến hạn và giá trị MRR đang rủi ro.
- Contraction của nhóm enterprise, không chỉ số account rời hẳn.

Tránh công bố danh tính khách hàng trong dashboard phổ thông; nhóm nhỏ cần quyền truy cập phù hợp.

## 18. Tình huống NRR >100% dù vẫn mất khách

**Ví dụ độc lập**: đầu kỳ có **10 khách**, MRR 100 triệu. Hai khách rời đi, làm mất **10 triệu**; account còn lại contraction **5 triệu**, expansion **25 triệu**. Không tính new/reactivation:

\[
\mathrm{LogoChurn}=\frac{2}{10}=\boxed{20\%}.
\]

\[
\mathrm{GRR}=\frac{100-10-5}{100}=\boxed{85\%},
\]

\[
\mathrm{NRR}=\frac{100-10-5+25}{100}=\boxed{110\%}.
\]

Net revenue churn:

\[
\frac{10+5-25}{100}=\boxed{-10\%}.
\]

**NRR cao hơn 100% không có nghĩa không có khách rời đi**; expansion từ nhóm còn lại có thể vượt tổng MRR mất. Doanh nghiệp cần theo dõi cả **logo churn, GRR và NRR** để không bỏ qua vấn đề giữ chân.

## 19. MRR không phải hóa đơn, dòng tiền hay doanh thu kế toán

Một khách trả **12 triệu VND cho hợp đồng 12 tháng** có thể có run-rate chuẩn hóa:

\[
\mathrm{MRR}=\frac{12\text{ triệu}}{12}
=\boxed{1\text{ triệu VND/tháng}},
\]

với giả định toàn bộ 12 triệu là giá trị thuê bao định kỳ của cùng 12 tháng. **Ngày thanh toán** khách có thể trả trước **12 triệu**, nhưng **MRR không nhảy lên 12 triệu** ở tháng thu tiền.

| Đại lượng | Ví dụ hợp đồng 12 triệu/12 tháng | Ý nghĩa |
| --- | --- | --- |
| **MRR** | **1 triệu/tháng** | Run-rate thuê bao chuẩn hóa. |
| **ARR** | **12 triệu/năm** nếu MRR được annualize | Run-rate tương đương năm, **không phải doanh thu được bảo đảm**. |
| **Invoice/billed amount** | Có thể **12 triệu** trong tháng phát hóa đơn | Giá trị yêu cầu thanh toán, không phải MRR tháng. |
| **Cash receipt** | Có thể **12 triệu** khi thu trước | Dòng tiền, không trực tiếp là recognized revenue. |
| **Recognized revenue** | Có thể phân bổ theo cung cấp dịch vụ, giả sử **1 triệu/tháng** | Phụ thuộc nghĩa vụ thực hiện và chính sách kế toán. |

**Không tính churn của hợp đồng năm chỉ vì tháng này không phát hóa đơn mới.** Nếu thuê bao vẫn có quyền sử dụng dịch vụ trả phí, MRR có thể còn nguyên trong các tháng không thu tiền.

### 19.1. Giá niêm yết và chiết khấu hợp đồng

Nếu list price **2 triệu/tháng** nhưng khách có **chiết khấu định kỳ 25%** trong toàn bộ thời hạn, MRR theo hợp đồng sau ưu đãi có thể là:

\[
2(1-25\%)=\boxed{1{,}5\text{ triệu/tháng}}.
\]

Không lấy 2 triệu nếu định nghĩa MRR là **net contracted recurring value**. Ngược lại, voucher **một lần** chỉ giảm invoice đầu tiên có thể cần theo dõi riêng, không mặc nhiên làm MRR giảm vĩnh viễn. Phải ghi rõ **MRR gross hay net recurring discount**, thời hạn giảm và cách xử lý refund.

## 20. Tạm ngưng, dunning và hủy đặt lịch

Một thuê bao có thể trải qua:

~~~text
Trial/free → Paid active → Payment failed / dunning
                      │                   │
                      │                   ├─ gia hạn grace → Paid active
                      │                   └─ hết grace → Churn effective
                      │
                      ├─ Scheduled cancellation
                      │      └─ quyền trả phí còn đến effective_at
                      ├─ Downgrade → Contraction (vẫn active)
                      ├─ Upgrade → Expansion
                      ├─ Pause/suspend → theo data contract MRR
                      └─ Churn effective → Inactive
                                               └─ Win-back → Reactivation
~~~

### 20.1. Khi nào mới tính churn?

- **Trial expired** mà chưa từng trả phí: không nằm trong paid opening cohort, không phải paid logo churn.
- **Hủy đặt lịch** ngày 20/11 nhưng dịch vụ vẫn trả phí tới 15/12: tại 01/12 **chưa churn** nếu MRR vẫn dương.
- **Thất bại thanh toán** ngày 28/11, đang trong grace và contract vẫn có MRR: tùy policy **chưa churn**; cần theo dõi dunning riêng.
- **Hết grace, MRR thực về 0** trước 01/12: có thể là **involuntary churn**.
- **Pause**: tùy hợp đồng, MRR có thể về 0 hoặc còn khoản recurring tối thiểu; phải xác nhận định nghĩa.
- **Account chuyển sang free**: nếu MRR từ dương về 0 theo định nghĩa paid, thường tính **paid logo churn**, dù vẫn có user hoạt động.

Không dùng `status = canceled` một mình mà bỏ `effective_at`. Sự kiện thao tác của người dùng và trạng thái giá trị thuê bao có thể lệch ngày.

## 21. Cohort churn theo snapshot khác event churn trong kỳ

Giả sử **một khách có MRR 10 triệu đầu 01/11**, ngừng trả phí ngày 10/11, rồi **tái kích hoạt 25/11**, cuối 01/12 lại có MRR 10 triệu.

- **Snapshot opening–closing:** khách vẫn trả phí ở cả hai mốc, **không được đếm là logo churn** trong phép đo hai snapshot, MRR change = 0.
- **Event-level churn:** có một sự kiện churn hiệu lực và một sự kiện reactivation trong kỳ, nếu định nghĩa event đã được khóa.
- **Customer experience:** có thể có sự cố thanh toán hoặc quyết định rời rồi quay lại, cần nghiên cứu riêng.

Đây là một ví dụ **độc lập**; khách này không phải M/N/O của fixture chính.

**Kết luận:** khi báo churn “tháng 11”, phải chỉ rõ đó là **các account mất trạng thái paid giữa hai snapshot** hay **số sự kiện churn phát sinh trong tháng**. Hai số có thể khác nhau; không trộn vào cùng một tử số.

## 22. Rate tháng khác rate năm, và không suy lifetime vô điều kiện

Logo churn **25% tháng** của một fixture 12 account nhỏ **không có nghĩa 25% năm**. Không được nhân thẳng 25% × 12 = 300% rồi gọi “annual churn”.

Nếu — **chỉ nếu** — mỗi tháng khách sống sót có xác suất churn hằng số \(c\), độc lập giữa các tháng và không có ảnh hưởng của thời gian gia hạn/cohort, tỷ lệ sống sót sau 12 tháng:

\[
S(12)=(1-c)^{12}.
\]

Khi \(c=25\%\):

\[
S(12)=0{,}75^{12}\approx\boxed{3{,}17\%}.
\]

Đây là **phép chiếu theo giả định cực mạnh**, **không phải dự báo tin cậy** của fixture. Khách SaaS B2B thường khác nhau rất lớn theo thời hạn hợp đồng, quy mô, onboarding, mùa gia hạn và tenure; một tháng có ba logo nhỏ churn có thể là dao động hoặc sự kiện bất thường. Không lấy \(1/c\) làm customer lifetime chắc chắn nếu churn không ổn định và heterogeneity lớn.

## 23. Khi nào nên phân tích cohort và phân khúc?

Một mức churn toàn công ty có thể che:

- Khách **mới onboard dưới 30/60/90 ngày** rời nhanh vì chưa activation.
- Khách **enterprise có MRR lớn** ít churn nhưng nhiều contraction.
- Gói **monthly** có logo churn cao hơn gói **annual** do thời điểm gia hạn.
- Thị trường/kênh acquisition có mẫu khách khác nhau.
- Các account rời đi vì **involuntary payment churn** thay vì không còn nhu cầu.
- Nhóm **new business tháng trước** có retention khác khách hiện hữu.

Nên lập bảng:

| Chiều phân tích | Grain và mẫu số cần giữ | Điều có thể học |
| --- | --- | --- |
| Cohort first-paid month | Account trả phí lần đầu theo tháng | Tháng nào onboarding/activation tốt hơn? |
| Tenure band | Opening paid accounts còn tồn tại tại đầu kỳ | Khách mới vs khách lâu năm khác churn? |
| Starting MRR band | Phân nhóm theo **MRR đầu kỳ**, không theo MRR sau churn | Có mất nhiều logo nhỏ hay một vài account lớn? |
| Contract cadence | Monthly/annual theo thời hạn hiệu lực | Có bị lệch kỳ gia hạn hay không? |
| Acquisition channel | Gắn từ first-paid attribution có kiểm chứng | Mix khách acquisition ảnh hưởng retention? |
| Product/plan | Gói đầu kỳ, theo account hoặc service unit rõ | Contraction vì downgrade hay churn? |
| Churn reason | Reason code có bằng chứng | Product gap, pricing, support hay payment? |

### 23.1. Cẩn thận Simpson và selection bias

Một tỷ lệ churn tổng giảm có thể chỉ vì tỷ trọng khách enterprise tăng, **trong khi churn ở từng nhóm thực ra không cải thiện**. Hãy phân tích cả **within-segment rates** và **segment composition**. Nếu gán nguyên nhân churn theo phản hồi chỉ của người trả lời khảo sát, còn nhiều người không phản hồi, không coi tỷ lệ lý do là đại diện cho mọi khách đã rời đi.

## 24. Độ bất định: một tháng với 12 logo là mẫu nhỏ

Trong fixture, 3/12 = 25% là **chỉ số quan sát của 12 account giả định**, không có sai số phép chia. Nhưng nếu dùng nó để dự báo churn của những khách/kỳ khác, cần ước lượng **độ bất định thống kê và thiên lệch chọn mẫu**.

Ví dụ nếu giả sử — chỉ để minh họa — 12 account là các phép Bernoulli độc lập cùng xác suất churn \(p\), ước lượng mẫu \(\hat p=3/12=0,25\). Khoảng tin cậy Wilson xấp xỉ 95%:

\[
\boxed{\text{CI Wilson 95\%}\approx[8{,}9\%,\ 53{,}2\%].}
\]

Khoảng khá rộng vì mẫu nhỏ. Đối với một danh mục B2B thực, các account **không nhất thiết độc lập hoặc cùng xác suất**; ảnh hưởng theo phân khúc, sản phẩm, mùa gia hạn, hợp đồng và các cú sốc chung làm giả định Bernoulli đồng nhất đáng nghi.

**Không** dùng khoảng của logo churn để suy khoảng tin cậy **revenue churn**: MRR là trọng số không đồng đều và cần mô hình phù hợp. Cũng không coi 25% là “đúng” cho mọi tháng tương lai chỉ vì đã đo chính xác tháng này.

## 25. Python: tạo bộ dữ liệu và chuẩn hóa về account grain

Các đoạn Python dưới đây dùng **pandas/NumPy**, có thể chạy **liên tiếp trong một notebook** nếu các thư viện được cài đặt. Dữ liệu hoàn toàn được tạo trong bộ nhớ, không truy cập hệ thống thật; **không chạy ví dụ mã tại bước biên soạn bài**.

~~~python
import pandas as pd
import numpy as np

UNIT = 1_000_000  # Một đơn vị MRR trong bảng = 1 triệu VND/tháng
START_AT = pd.Timestamp("2026-11-01T00:00:00+07:00")
END_AT = pd.Timestamp("2026-12-01T00:00:00+07:00")
AS_OF = pd.Timestamp("2026-12-10T12:00:00+07:00")

start_data = [
    ("A", 300), ("B", 200), ("C", 150), ("D", 100),
    ("E", 80), ("F", 60), ("G", 40), ("H", 30),
    ("I", 20), ("J", 10), ("K", 5), ("L", 5),
]
end_data = [
    ("A", 240), ("B", 250), ("C", 150), ("D", 120),
    ("E", 80), ("F", 50), ("H", 30), ("K", 5),
    ("L", 5), ("M", 80), ("N", 40), ("O", 30),
]

opening = pd.DataFrame(
    start_data, columns=["account_id", "start_mrr_m"]
)
closing = pd.DataFrame(
    end_data, columns=["account_id", "end_mrr_m"]
)

assert opening["account_id"].is_unique
assert closing["account_id"].is_unique
assert (opening["start_mrr_m"] > 0).all()
assert (closing["end_mrr_m"] > 0).all()
assert len(opening) == 12
assert len(closing) == 12
assert int(opening["start_mrr_m"].sum()) == 1_000
assert int(closing["end_mrr_m"].sum()) == 1_080
~~~

Với production, nếu một account có nhiều subscriptions, cần **SUM contracted recurring amounts về `account_id` trước** rồi mới dùng `validate="one_to_one"`; không đếm dòng subscription như logo. `start_mrr_m` và `end_mrr_m` là **triệu VND**, không phải số đồng; trong hệ thống thật nên tính bằng **integer VND hoặc decimal minor units**.

## 26. Python: FULL OUTER JOIN và phân nhóm có điều kiện

~~~python
joined = opening.merge(
    closing,
    on="account_id", how="outer", validate="one_to_one",
    indicator=True,
)
joined[["start_mrr_m", "end_mrr_m"]] = (
    joined[["start_mrr_m", "end_mrr_m"]].fillna(0).astype("int64")
)

in_start = joined["start_mrr_m"] > 0
in_end = joined["end_mrr_m"] > 0
churned = in_start & ~in_end
survivors = in_start & in_end
end_only = ~in_start & in_end

assert set(joined.loc[churned, "account_id"]) == {"G", "I", "J"}
assert set(joined.loc[end_only, "account_id"]) == {"M", "N", "O"}
assert int(survivors.sum()) == 9
assert int(churned.sum()) == 3

# 'O' trả phí ở một thời kỳ trước tháng 11 rồi không active đầu kỳ;
# M, N chưa từng trả phí trước thời điểm mở kỳ.
prior_paid_but_inactive_at_start = {"O"}
joined["is_reactivation"] = (
    end_only & joined["account_id"].isin(
        prior_paid_but_inactive_at_start
    )
)
joined["is_new"] = end_only & ~joined["is_reactivation"]

assert set(joined.loc[joined["is_new"], "account_id"]) == {"M", "N"}
assert set(
    joined.loc[joined["is_reactivation"], "account_id"]
) == {"O"}
assert len(joined) == 15  # Hợp hai snapshot: 12 cũ + 3 end-only.
~~~

`fillna(0)` trong phép join chỉ có ý nghĩa **không active ở một snapshot** khi **cả hai nguồn snapshot đã đầy đủ, đúng tenant và as-of**, không phải trường hợp do ETL thiếu dữ liệu. Nếu dữ liệu cuối kỳ bị mất 2 account do lỗi pipeline, biến chúng thành `0` sẽ tạo **logo churn giả**. Trong production phải có completeness flag, watermark và so số nguồn billing.

## 27. Python: phân rã MRR movement và đối soát

~~~python
joined["churned_mrr_m"] = np.where(
    churned, joined["start_mrr_m"], 0
)
joined["contraction_mrr_m"] = np.where(
    survivors,
    (joined["start_mrr_m"] - joined["end_mrr_m"]).clip(lower=0),
    0,
)
joined["expansion_mrr_m"] = np.where(
    survivors,
    (joined["end_mrr_m"] - joined["start_mrr_m"]).clip(lower=0),
    0,
)
joined["new_mrr_m"] = np.where(
    joined["is_new"], joined["end_mrr_m"], 0
)
joined["reactivation_mrr_m"] = np.where(
    joined["is_reactivation"], joined["end_mrr_m"], 0
)

opening_mrr = int(joined["start_mrr_m"].sum())
closing_mrr = int(joined["end_mrr_m"].sum())
lost_churn = int(joined["churned_mrr_m"].sum())
contraction = int(joined["contraction_mrr_m"].sum())
expansion = int(joined["expansion_mrr_m"].sum())
new_mrr = int(joined["new_mrr_m"].sum())
reactivated_mrr = int(joined["reactivation_mrr_m"].sum())

assert (
    opening_mrr, lost_churn, contraction, expansion,
    new_mrr, reactivated_mrr, closing_mrr
) == (1_000, 70, 70, 70, 120, 30, 1_080)

assert (
    opening_mrr - lost_churn - contraction
    + expansion + new_mrr + reactivated_mrr
) == closing_mrr

opening_cohort_closing_mrr = int(
    joined.loc[in_start, "end_mrr_m"].sum()
)
assert opening_cohort_closing_mrr == 930
print(joined.sort_values("account_id"))
~~~

Điểm quan trọng của dữ liệu **disjoint**: account G/I/J chỉ có `churned_mrr_m`; A/F chỉ có `contraction_mrr_m`; B/D chỉ có `expansion_mrr_m`; M/N chỉ new, O chỉ reactivation. Không đưa **toàn bộ mức giảm** của account đã churn vào cả contraction và churn cùng lúc.

## 28. Python: tính churn rates, GRR, NRR và total growth

~~~python
start_logos = int(in_start.sum())
end_logos = int(in_end.sum())
lost_logos = int(churned.sum())
new_logos = int(joined["is_new"].sum())
reactivated_logos = int(joined["is_reactivation"].sum())

logo_churn = lost_logos / start_logos
logo_retention = 1 - logo_churn
churned_logo_mrr_rate = lost_churn / opening_mrr
gross_mrr_churn = (lost_churn + contraction) / opening_mrr
net_mrr_churn = (lost_churn + contraction - expansion) / opening_mrr
grr = (opening_mrr - lost_churn - contraction) / opening_mrr
nrr = (
    opening_mrr - lost_churn - contraction + expansion
) / opening_mrr
total_mrr_growth = closing_mrr / opening_mrr - 1

assert (start_logos, lost_logos, new_logos,
        reactivated_logos, end_logos) == (12, 3, 2, 1, 12)
assert np.isclose(logo_churn, 0.25)
assert np.isclose(logo_retention, 0.75)
assert np.isclose(churned_logo_mrr_rate, 0.07)
assert np.isclose(gross_mrr_churn, 0.14)
assert np.isclose(net_mrr_churn, 0.07)
assert np.isclose(grr, 0.86)
assert np.isclose(nrr, 0.93)
assert np.isclose(total_mrr_growth, 0.08)
assert np.isclose(grr + gross_mrr_churn, 1)
assert np.isclose(nrr + net_mrr_churn, 1)

print({
    "logo_churn_pct": 100 * logo_churn,
    "churned_logo_mrr_pct": 100 * churned_logo_mrr_rate,
    "gross_mrr_churn_pct": 100 * gross_mrr_churn,
    "net_mrr_churn_pct": 100 * net_mrr_churn,
    "GRR_pct": 100 * grr,
    "NRR_pct": 100 * nrr,
    "total_mrr_growth_pct": 100 * total_mrr_growth,
})
~~~

Ở đây cả **net MRR churn** lẫn **MRR mất do logo churn** đều bằng **7%**, nhưng **chỉ là trùng hợp của fixture vì contraction 70 được expansion 70 bù đúng**. Không suy hai khái niệm là một.

## 29. Python: snapshot cohort khác end-company MRR

~~~python
cohort = joined.loc[in_start].copy()
assert len(cohort) == 12
assert int(cohort["start_mrr_m"].sum()) == 1_000
assert int(cohort["end_mrr_m"].sum()) == 930

all_ending = joined.loc[in_end].copy()
assert len(all_ending) == 12
assert int(all_ending["end_mrr_m"].sum()) == 1_080

retained_ending_mrr = int(cohort["end_mrr_m"].sum())
assert np.isclose(retained_ending_mrr / opening_mrr, nrr)

movement_table = pd.DataFrame([
    ("opening_mrr", +1_000),
    ("churned_mrr", -70),
    ("contraction_mrr", -70),
    ("expansion_mrr", +70),
    ("new_mrr", +120),
    ("reactivation_mrr", +30),
], columns=["component", "signed_million_vnd"])
assert int(movement_table["signed_million_vnd"].sum()) == 1_080
print(movement_table)
~~~

Khi làm chart waterfall, tốt nhất đặt **opening** là cột mở, các movement là cột tăng/giảm, **closing** là cột tổng. Không vẽ opening và closing như hai movement thông thường rồi cộng cả hai lại; cũng đừng đổi dấu contraction thành dương khi xuất chart.

## 30. SQL: so hai snapshot đã chuẩn hóa về account grain

Ví dụ cú pháp gần **PostgreSQL**. Các bảng giả định:

- `subscription_mrr_snapshot`: dữ liệu một hàng trên **subscription** tại mỗi snapshot, gồm `account_id`, `subscription_id`, `snapshot_at`, `posted_at`, `mrr_vnd`, `currency`, `quality_status`. Phải có nguồn đầy đủ và không trùng cùng subscription.
- `paid_account_history`: lịch sử đáng tin một hàng/`account_id`, có `first_paid_at`, dùng phân biệt **new** với **reactivated**.
- `account_registry`: mapping account/tenant nếu cần. Trong ví dụ SQL dưới, `account_id` đã là duy nhất theo phạm vi công ty; nhiều tenant phải sử dụng **composite key**.

~~~sql
-- PostgreSQL gần đúng: số liệu kỳ 11/2026, as-of 10/12 12:00 +07.
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
beginning AS (
    SELECT
        s.account_id,
        SUM(s.mrr_vnd)::numeric AS start_mrr_vnd
    FROM subscription_mrr_snapshot s CROSS JOIN params p
    WHERE s.snapshot_at = p.start_at
      AND s.posted_at < p.as_of
      AND s.quality_status = 'PASS'
      AND s.currency = 'VND'
      AND s.mrr_vnd > 0
    GROUP BY s.account_id
),
ending AS (
    SELECT
        s.account_id,
        SUM(s.mrr_vnd)::numeric AS end_mrr_vnd
    FROM subscription_mrr_snapshot s CROSS JOIN params p
    WHERE s.snapshot_at = p.end_at
      AND s.posted_at < p.as_of
      AND s.quality_status = 'PASS'
      AND s.currency = 'VND'
      AND s.mrr_vnd > 0
    GROUP BY s.account_id
),
all_accounts AS (
    SELECT account_id FROM beginning
    UNION
    SELECT account_id FROM ending
),
flags AS (
    SELECT
        x.account_id,
        COALESCE(b.start_mrr_vnd, 0) AS start_mrr_vnd,
        COALESCE(e.end_mrr_vnd, 0) AS end_mrr_vnd,
        h.first_paid_at
    FROM all_accounts x
    LEFT JOIN beginning b USING (account_id)
    LEFT JOIN ending e USING (account_id)
    LEFT JOIN paid_account_history h USING (account_id)
)
SELECT
    f.account_id,
    f.start_mrr_vnd,
    f.end_mrr_vnd,
    CASE
        WHEN start_mrr_vnd > 0 AND end_mrr_vnd = 0
            THEN 'churn'
        WHEN start_mrr_vnd > 0 AND end_mrr_vnd < start_mrr_vnd
            THEN 'contraction'
        WHEN start_mrr_vnd > 0 AND end_mrr_vnd > start_mrr_vnd
            THEN 'expansion'
        WHEN start_mrr_vnd > 0 AND end_mrr_vnd = start_mrr_vnd
            THEN 'stable'
        WHEN start_mrr_vnd = 0 AND end_mrr_vnd > 0
             AND first_paid_at <
                TIMESTAMPTZ '2026-11-01 00:00:00+07'
            THEN 'reactivated'
        WHEN start_mrr_vnd = 0 AND end_mrr_vnd > 0
             AND first_paid_at >=
                TIMESTAMPTZ '2026-11-01 00:00:00+07'
            THEN 'new'
        ELSE 'UNKNOWN_CHECK_HISTORY'
    END AS movement_type
FROM flags f
ORDER BY f.account_id;
~~~

**Điều kiện để SQL có ý nghĩa:**

1. `subscription_mrr_snapshot` đã được **dedup tại `(snapshot_at, subscription_id)`**, vì một account có thể có nhiều subscriptions hợp lệ nhưng một subscription không được lặp do ingest retry.
2. Hai snapshot đều **đầy đủ** và trạng thái MRR có hiệu lực tại đúng thời điểm; `posted_at < as_of` **không** đủ một mình để chứng minh completeness.
3. `paid_account_history` phải có **`first_paid_at` thật**, không dùng `account_created_at` (có thể tạo account free trước lâu).
4. Nếu không có lịch sử của một end-only account, trả **`UNKNOWN_CHECK_HISTORY`**, không tự gán new.
5. Nếu một account có nhiều đồng tiền, normalize về **một MRR VND cùng chính sách FX** trước khi SUM; không cộng USD như VND.
6. `mrr_vnd > 0` chỉ là quy tắc paid active của bài; trạng thái billing, free trials, paused, grace period và refunds phải được đưa về chính sách MRR nhất quán trước khi tạo snapshot.

## 31. SQL: tính các khoản biến động và tỷ lệ giữ chân

Sau khi tạo một bảng `account_mrr_bridge` từ bước SQL trên, một hàng/account và có `start_mrr_vnd`, `end_mrr_vnd`, `movement_type`, ta có thể tổng hợp:

~~~sql
WITH movement AS (
    SELECT
        account_id,
        start_mrr_vnd,
        end_mrr_vnd,
        movement_type,
        CASE WHEN start_mrr_vnd > 0 AND end_mrr_vnd = 0
             THEN start_mrr_vnd ELSE 0 END AS churned_mrr,
        CASE WHEN start_mrr_vnd > 0 AND end_mrr_vnd > 0
                  AND end_mrr_vnd < start_mrr_vnd
             THEN start_mrr_vnd - end_mrr_vnd ELSE 0
             END AS contraction_mrr,
        CASE WHEN start_mrr_vnd > 0 AND end_mrr_vnd > 0
                  AND end_mrr_vnd > start_mrr_vnd
             THEN end_mrr_vnd - start_mrr_vnd ELSE 0
             END AS expansion_mrr,
        CASE WHEN movement_type = 'new'
             THEN end_mrr_vnd ELSE 0 END AS new_mrr,
        CASE WHEN movement_type = 'reactivated'
             THEN end_mrr_vnd ELSE 0 END AS reactivation_mrr
    FROM account_mrr_bridge
),
totals AS (
    SELECT
        COUNT(*) FILTER (WHERE start_mrr_vnd > 0)
            AS start_customers,
        COUNT(*) FILTER (WHERE start_mrr_vnd > 0
                          AND end_mrr_vnd = 0)
            AS churned_customers,
        COUNT(*) FILTER (WHERE end_mrr_vnd > 0)
            AS ending_customers,
        SUM(start_mrr_vnd) AS opening_mrr,
        SUM(end_mrr_vnd) AS ending_mrr,
        SUM(churned_mrr) AS churned_mrr,
        SUM(contraction_mrr) AS contraction_mrr,
        SUM(expansion_mrr) AS expansion_mrr,
        SUM(new_mrr) AS new_mrr,
        SUM(reactivation_mrr) AS reactivation_mrr
    FROM movement
)
SELECT
    *,
    churned_customers::numeric
        / NULLIF(start_customers, 0) AS logo_churn_rate,
    (churned_mrr + contraction_mrr)
        / NULLIF(opening_mrr, 0) AS gross_mrr_churn_rate,
    (churned_mrr + contraction_mrr - expansion_mrr)
        / NULLIF(opening_mrr, 0) AS net_mrr_churn_rate,
    (opening_mrr - churned_mrr - contraction_mrr)
        / NULLIF(opening_mrr, 0) AS grr,
    (opening_mrr - churned_mrr
         - contraction_mrr + expansion_mrr)
        / NULLIF(opening_mrr, 0) AS nrr,
    (
      ending_mrr - (
          opening_mrr - churned_mrr - contraction_mrr
          + expansion_mrr + new_mrr + reactivation_mrr
      )
    ) AS mrr_unexplained_residual
FROM totals;
~~~

**Nếu còn `UNKNOWN_CHECK_HISTORY`**, `mrr_unexplained_residual` sẽ khác 0 khi end-only MRR chưa được phân loại; đó là **cảnh báo nên giữ lại**, không ép vào new để bảng cân bằng. Ngoài tổng residual, cần kiểm tra `start_customers`, `churned_customers` và số accounts từng bucket ở cấp dòng.

### 31.1. Không gọi metric khi mẫu số bằng 0

Nếu doanh nghiệp/sản phẩm **chưa có khách trả phí đầu kỳ**, logo churn và NRR **không xác định**, thay vì 0%. `NULLIF` trong SQL giữ NULL để người xem biết **không có quần thể**; đừng `COALESCE(churn_rate,0)` và gọi retention 100%.

## 32. QA: các lỗi dễ làm “churn” tăng giả

| Kiểm tra | PASS khi | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Opening cohort** | Chỉ account MRR>0 ở 01/11, khóa danh sách. | New/reactivation bị thêm vào mẫu số. |
| **Unique account** | Một account sau tổng nhiều subscription, mapping tenant đúng. | Logo churn bị nhân đôi. |
| **Subscription snapshot** | `(snapshot_at, subscription_id)` duy nhất, có version. | MRR bị cộng trùng. |
| **Snapshot completeness** | Billing nguồn đã gửi đủ record, watermark đạt SLA. | Account thiếu bị coi là churn. |
| **Effective cancellation** | Hủy theo `cancel_effective_at`, không chỉ request. | Churn ghi quá sớm. |
| **Dunning/grace** | Quy tắc paid active rõ và không thay giữa kỳ. | Involuntary churn bị ghi sai. |
| **Annual plan normalization** | Đúng monthly recurring run-rate, discount định kỳ. | MRR tăng giảm theo invoice date giả. |
| **Currency and FX** | Một reporting currency, constant-currency view nếu cần. | FX bị hiểu là expansion. |
| **Contraction vs churn** | Account end MRR>0 chỉ contraction, không mất logo. | Double counting revenue loss. |
| **Expansion attribution** | Chỉ account active đầu kỳ, recurring run-rate. | New MRR bị tính vào NRR. |
| **Reactivation history** | Biết first paid trước kỳ, nếu không thì unknown. | New logo/mrr phóng đại. |
| **Waterfall arithmetic** | M0−C−D+E+W+R=M1. | Thiếu movement, sai dấu. |
| **Retention bounds** | GRR trong 0–100% theo định nghĩa, NRR có thể >100%. | Mẫu số/movement sai. |
| **Revenue vs MRR basis** | MRR không trộn one-time, VAT, refunds/credits không lặp. | Churn giả từ phi recurring. |
| **Segment stability** | Segment theo **đầu kỳ** khi đo churn của cohort. | Reclassification che churn. |
| **Audit trail** | Có snapshot, `as_of`, mapping version, owner, reason. | Không thể giải thích restatement. |

### 32.1. Những trường hợp cần `QUALITY_HOLD`

Đánh dấu không công bố retention như final nếu:

- Snapshot billing cuối kỳ thiếu cả một nhóm account vì pipeline lỗi.
- Cùng `subscription_id` xuất hiện hai lần với MRR khác mà không có version chọn.
- Nhầm nguyên đơn vị USD với VND.
- Nhiều account được merge nhưng các kỳ dùng mapping identity không đồng nhất.
- Dữ liệu history không đủ để tách new/reactivation, residual bridge khác 0.
- Những thay đổi có hiệu lực sau close bị tự backdate vào thời điểm snapshot cũ.

Đừng sửa các vấn đề này bằng cách chọn **một mẫu số đẹp** hoặc đưa mọi MRR dư vào `other`.

## 33. Điều tra churn: tương quan không phải tác động nhân quả

Sau khi biết churn, doanh nghiệp có thể hỏi “Khách nào sắp rời đi và vì sao?” Cần tách hai việc:

1. **Dự báo rủi ro:** dùng engagement, số lần sử dụng tính năng cốt lõi, ticket support, payment retry, số ghế hoạt động, thời gian gần tới renewal. Kiểm tra leakage (dùng cancel event trong tương lai để dự báo churn trước đó), precision/recall, calibration và hiệu quả thực tế.
2. **Ước lượng tác động biện pháp:** một chiến dịch onboarding, giảm giá giữ chân hoặc proactive support có làm **giảm churn hoặc tăng net contribution** so với không can thiệp không? Cần đối chứng, randomization theo account hoặc thiết kế quasi-experimental có giả định rõ.

### 33.1. Vì sao không phát ưu đãi cho mọi khách có risk score cao?

Một số khách rủi ro thấp vẫn mua nếu không giảm; một số khách rủi ro cao sẽ rời đi dù được giảm; một số khách cần hỗ trợ sản phẩm chứ không cần giá thấp. Chỉ nhắm theo risk score có thể **giảm MRR và margin của người vốn vẫn ở lại**.

Nên đo **incremental retained contribution per assigned account**, bao gồm discount cost, chi phí phục vụ và churn/expansion sau can thiệp, không chỉ tổng số khách nhận coupon rồi tiếp tục trả phí.

## 34. Báo cáo quản trị nên thể hiện hai bức tranh

Một dashboard subscription churn tối thiểu nên có:

| Nhóm chỉ số | Giá trị fixture | Cách giải thích |
| --- | ---: | --- |
| **Paid logos đầu kỳ** | **12** | Mẫu số của logo churn. |
| **Churned logos** | **3** | G, I, J: active đầu kỳ, MRR cuối kỳ 0. |
| **Logo churn / retention** | **25% / 75%** | Theo account count, không theo doanh thu. |
| **Opening MRR** | **1.000 triệu** | Mẫu số mọi tỷ lệ revenue retention. |
| **MRR lost from churned logos** | **70 triệu (7%)** | Giá trị chỉ do account churn. |
| **Contraction MRR** | **70 triệu** | Giá trị giảm ở account còn active. |
| **Expansion MRR** | **70 triệu** | Giá trị tăng ở account còn active. |
| **Gross MRR churn / GRR** | **14% / 86%** | Không bù expansion trong GRR. |
| **Net MRR churn / NRR** | **7% / 93%** | Chỉ opening cohort, có expansion. |
| **New / reactivation MRR** | **120 / 30 triệu** | Loại khỏi NRR nhưng cộng closing. |
| **Ending paid logos / MRR** | **12 / 1.080 triệu** | Công ty cuối kỳ, gồm new/reactivated. |
| **Net MRR growth** | **+8%** | Tăng tổng công ty, khác NRR. |

### 34.1. Thứ tự kể câu chuyện cho lãnh đạo

Mở đầu bằng **số khách và giá trị đầu kỳ**. Sau đó nói **churned logos**, **MRR lost**, **contraction**, **expansion**. Trình bày **GRR và NRR** trước khi kể new/reactivation làm closing MRR tăng bao nhiêu. Cuối cùng nêu **nguyên nhân có chứng cứ, phần chưa biết và hành động thử nghiệm**.

> “Trong kỳ tháng 11/2026, có 12 account trả phí đầu kỳ với 1.000 triệu VND MRR. Ba account rời đi, tạo **logo churn 25%**, nhưng chỉ giảm **70 triệu MRR**, tương đương **7% MRR đầu kỳ**. Hai account còn trả phí thu hẹp 70 triệu, trong khi hai account khác mở rộng 70 triệu; do đó **gross MRR churn 14%, GRR 86% và NRR 93%**. Cùng kỳ, khách mới đóng góp 120 triệu, khách tái kích hoạt 30 triệu, khiến MRR cuối kỳ **1.080 triệu (+8%)** và số account vẫn là 12. Vì vậy tăng trưởng tổng MRR **không phủ định rủi ro giữ chân**; nên phân tích churn theo MRR band, tenure và nguyên nhân, đồng thời đo hiệu quả các biện pháp onboarding/retention có đối chứng.”

## 35. Những lỗi diễn giải phổ biến

1. **Lấy số khách cuối kỳ trừ đầu kỳ** rồi gọi logo churn, quên new và reactivation.
2. **Lấy 3/12=25%** rồi nói doanh nghiệp mất **25% doanh thu định kỳ**.
3. **Dùng 70/1.000=7%** làm gross MRR churn dù còn **70 contraction**.
4. **Lấy (C+D−E−W−R)/M0** làm net revenue churn, đưa new/reactivation vào retention.
5. **Dùng ending MRR 1.080 làm mẫu số churn**, thay vì opening MRR 1.000.
6. **Đếm một account có ba subscription thành ba khách**, làm logo churn sai.
7. **Đếm hủy một subscription là churn khách** dù account vẫn còn gói khác trả phí.
8. **Đếm yêu cầu hủy như churn ngay lập tức**, bỏ ngày hiệu lực và grace.
9. **Coi dunning 2 ngày là churn vĩnh viễn**, khi thuê bao vẫn có quyền dịch vụ theo policy.
10. **Coi account chỉ xuất hiện cuối kỳ là new**, bỏ lịch sử reactivation.
11. **Đưa refund một lần hoặc phí triển khai vào MRR contraction**, làm nhiễu recurring run-rate.
12. **Dùng invoice 12 tháng như 12× MRR của tháng phát hóa đơn**.
13. **Lấy revenue recognition hoặc cash collections để thay cho MRR**, không kiểm tra basis.
14. **So snapshot khác currency, timezone, as-of hoặc FX method**, tạo churn giả.
15. **COALESCE thiếu dữ liệu billing thành MRR=0** mà không kiểm tra completeness.
16. **Chỉ xem NRR 93% mà không xem GRR 86%**, bỏ contraction/churn gross.
17. **Chỉ xem ending MRR tăng 8%**, nghĩ retention tốt dù NRR dưới 100%.
18. **Thấy NRR>100% rồi kết luận không có logo churn**, dù expansion bù được phần mất.
19. **Cộng các phần giao nhau trong movement theo snapshot**, tính contraction cho account đã churn rồi lại tính churn.
20. **Lấy average churn rate của các phân khúc không trọng số** làm churn toàn công ty.
21. **Nhân churn tháng ×12** để suy churn năm, không xét survival và heterogeneity.
22. **Dùng một tháng 12 account để forecast chắc chắn cả năm**, bỏ bất định.
23. **Đánh đồng logo churn thấp với rủi ro doanh thu thấp**, bỏ tập trung MRR vào account lớn.
24. **Chạy ưu đãi giữ chân rồi so người redeem với người không redeem**, kết luận nhân quả khi có selection bias.
25. **Tính NRR từ bảng đơn/hóa đơn chưa dedup**, một account nhiều line làm nhân giá trị.

## 36. Bài tập vận dụng

**Bài 1–15** dùng đúng fixture **12 account, mở 1.000 và đóng 1.080 triệu VND MRR**. **Bài 16–20** là tình huống độc lập hoặc thiết kế, không cộng dữ liệu mới vào fixture. Khi làm bài, hãy viết cả **tử số, mẫu số, ngày snapshot và đơn vị**.

1. Phân biệt paid customer/logo, subscription, user và invoice. Vì sao không dùng số user làm customer churn khi bán cho doanh nghiệp?
2. Liệt kê 12 account đầu kỳ và tính tổng MRR mở kỳ, số paid logos mở kỳ.
3. Những account nào churn theo snapshot? Tính số logo churn và tỷ lệ logo churn.
4. Tính logo retention của opening cohort. Vì sao số account cuối kỳ vẫn bằng 12?
5. Tính **MRR lost from churned logos** và tỷ lệ trên opening MRR.
6. Những account nào contraction? Tính tổng contraction.
7. Những account nào expansion? Tính tổng expansion.
8. Tính gross MRR churn rate theo công thức của bài. Tại sao khác 7% churned-logo MRR?
9. Tính GRR và giải thích tại sao không cộng expansion.
10. Tính net MRR churn rate và NRR, nêu quan hệ giữa hai chỉ số.
11. Tính MRR cuối kỳ từ opening MRR và 5 nhóm biến động; kiểm tra residual.
12. Tính số khách mới, khách tái kích hoạt, MRR của hai nhóm; tại sao không dùng chúng để tăng NRR?
13. Tính tỷ lệ tăng trưởng tổng MRR và giải thích vì sao con số này có thể dương khi NRR dưới 100%.
14. Tính MRR bình quân của 12 account đầu kỳ và MRR bình quân ba account churn; nhận xét về logo churn vs revenue churn.
15. Giải thích vì sao **NRR 93%** và **GRR 86%** không mâu thuẫn; bộ phận kinh doanh nên quan sát thêm điều gì?
16. **Tình huống độc lập:** có 12 account và 1.000 triệu MRR đầu kỳ; chỉ một khách MRR 300 triệu churn, không biến động khác. Tính logo churn và MRR churn.
17. **Tình huống độc lập:** có 10 khách, opening MRR 100; hai khách churn mất 10, contraction 5, expansion 25. Tính GRR, NRR và net revenue churn.
18. **Tình huống độc lập:** hợp đồng trả trước 12 triệu VND cho 12 tháng dịch vụ định kỳ. MRR chuẩn hóa là bao nhiêu? Có thể ghi 12 triệu vào MRR của tháng thu tiền không?
19. Nêu ít nhất **sáu kiểm tra QA** để không báo churn giả, gồm identity, snapshot completeness, effective cancellation, history, revenue basis và currency.
20. Viết báo cáo 5–7 câu cho quản lý, gồm logo churn, churned MRR, gross/net revenue churn, GRR, NRR, ending MRR, giới hạn và hành động điều tra.

### Tự đối chiếu

1. **Customer/logo** là một thực thể tổ chức trả phí, **subscription** là hợp đồng/gói dưới account, **user** là người sử dụng, **invoice** là chứng từ tính tiền. Một tổ chức có nhiều user/subscriptions/invoices nhưng vẫn là **một logo** trong contract của bài.
2. A–L là 12 account mở kỳ, MRR tổng \(300+200+150+100+80+60+40+30+20+10+5+5=\boxed{1.000\text{ triệu}}\).
3. G (40), I (20), J (10) có MRR cuối kỳ 0. **3 churned logos**, tỷ lệ \(3/12=\boxed{25\%}\).
4. Retention \(9/12=\boxed{75\%}\). Số cuối kỳ bằng 12 vì \(\boxed{12-3+2+1=12}\): churn 3, new 2 và reactivation 1.
5. MRR lost \(40+20+10=\boxed{70\text{ triệu}}\). Tỷ lệ \(\boxed{70/1.000=7\%}\).
6. A 300→240 giảm **60**, F 60→50 giảm **10**. Tổng contraction \(\boxed{70\text{ triệu}}\).
7. B 200→250 tăng **50**, D 100→120 tăng **20**. Tổng expansion \(\boxed{70\text{ triệu}}\).
8. Gross MRR churn \((70+70)/1.000=\boxed{14\%}\), vì gồm **churn và contraction**, còn 7% chỉ tính MRR của account mất hẳn.
9. GRR \((1.000-70-70)/1.000=\boxed{86\%}\), đo giữ lại **trước expansion**, chỉ trên khách đầu kỳ.
10. Net MRR churn \((70+70-70)/1.000=\boxed{7\%}\). NRR \((1.000-70-70+70)/1.000=\boxed{93\%}\); \(\mathrm{NRR}=1-\mathrm{net\ churn}\).
11. Waterfall \(\boxed{1.000-70-70+70+120+30=1.080}\). Snapshot cuối cũng \(\boxed{1.080}\), residual \(\boxed{0}\).
12. M và N **2 khách mới**, MRR \(80+40=\boxed{120}\); O **1 tái kích hoạt**, MRR \(\boxed{30}\). Cả ba không trả phí ở đầu kỳ, nên không thuộc tử số/mẫu số **NRR opening cohort**.
13. Tổng MRR growth \((1.080-1.000)/1.000=\boxed{+8\%}\). Opening cohort còn 930 (NRR 93%), nhưng new+reactivation 150 bù 70 net MRR mất và tạo tăng trưởng 80.
14. Bình quân opening \(1.000/12\approx\boxed{83,33\text{ triệu/account}}\); bình quân account churn \(70/3\approx\boxed{23,33\text{ triệu/account}}\). Các logo churn có giá trị MRR nhỏ hơn trung bình, nên **25% logo churn** đi với **7% MRR mất từ churned logos**.
15. GRR **86%** không bù expansion, NRR **93%** đã cộng expansion 70 của opening cohort. Nên theo dõi **churned MRR, contraction, expansion, risk theo MRR band, onboarding và chi phí giữ khách**, không chỉ tổng NRR.
16. Logo churn \(1/12\approx\boxed{8,33\%}\); MRR lost from churn \(300/1.000=\boxed{30\%}\). Ít logo rời nhưng doanh thu mất lớn vì account có MRR tập trung.
17. GRR \((100-10-5)/100=\boxed{85\%}\), NRR \((100-10-5+25)/100=\boxed{110\%}\), net revenue churn \((10+5-25)/100=\boxed{-10\%}\). Vẫn có **20% logo churn** nếu hai khách rời trên mười khách mở kỳ.
18. MRR \(12/12=\boxed{1\text{ triệu VND/tháng}}\), nếu cả 12 triệu là giá trị dịch vụ định kỳ đều trong 12 tháng. **Không** ghi MRR 12 triệu chỉ vì khách trả trước toàn bộ; hóa đơn/cash không phải MRR.
19. Ví dụ: **(a)** account key unique sau gom subscription; **(b)** cả hai snapshot đủ dữ liệu và cùng timezone/currency; **(c)** `cancel_effective_at` thay vì request; **(d)** xử lý grace/dunning/paused nhất quán; **(e)** first-paid history tách new/reactivation, thiếu thì unknown; **(f)** MRR chỉ gồm recurring contracted value, không có one-time invoice; **(g)** normalized FX/discount; **(h)** không tính churn cùng contraction; **(i)** MRR waterfall và logo bridge residual 0; **(j)** `as_of`/watermark và version rõ.
20. Ví dụ: “Trong tháng 11/2026, 12 tài khoản trả phí đầu kỳ có tổng **1.000 triệu VND MRR**. Ba tài khoản G/I/J rời đi, tương ứng **logo churn 25%**, nhưng chỉ làm mất **70 triệu MRR, tức 7% opening MRR**. Các tài khoản còn trả phí giảm gói **70 triệu** và mở rộng **70 triệu**, nên **gross MRR churn là 14%, GRR 86%, net MRR churn 7% và NRR 93%**. MRR khách mới **120 triệu** và tái kích hoạt **30 triệu** không thuộc NRR nhưng đưa MRR cuối kỳ lên **1.080 triệu (+8%)**, số account cuối kỳ vẫn **12**. Vì vậy tăng trưởng công ty không phủ định mức suy giảm giá trị trong opening cohort. Đề nghị kiểm tra completeness/cancel effective date, phân tích churn theo starting-MRR band và lý do, sau đó thử nghiệm biện pháp giữ chân với outcome **incremental retained contribution**.”

## Ghi nhớ

**Tỷ lệ mất khách hàng và tỷ lệ mất doanh thu định kỳ không cùng mẫu số và không thay thế nhau.** Customer/logo churn dùng **số khách trả phí đầu kỳ**; MRR churn dùng **MRR đầu kỳ**. Trong ví dụ, **3/12 = 25% logo churn**, nhưng MRR mất từ ba logo chỉ **70/1.000 = 7%**; tính thêm **contraction 70** thì **gross MRR churn = 14% và GRR = 86%**. Nhờ **expansion 70**, **net MRR churn = 7% và NRR = 93%** của opening cohort. **New MRR 120 và reactivation 30** làm MRR cuối kỳ tăng lên **1.080 (+8%)**, nhưng **không được đưa vào NRR**. Hãy khóa **account grain, paid-active status, hai snapshot, `as_of`, MRR run-rate, currency và lịch sử first-paid**; phân biệt **hủy có hiệu lực** với yêu cầu hủy, **contraction** với churn, **MRR** với hóa đơn/tiền thu và **retention** với tăng trưởng mua mới. Luôn đọc **logo churn, MRR lost, GRR, NRR và waterfall** cùng nhau trước khi khuyến nghị cải thiện thuê bao.
