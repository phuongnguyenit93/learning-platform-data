# Ước lượng customer lifetime value từ dữ liệu và giả định phù hợp

> **Chương:** Giá trị khách hàng  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** xác định CLV/LTV phù hợp với câu hỏi kinh doanh; phân biệt doanh thu và giá trị đóng góp, giá trị đã quan sát và dự báo, trước/sau CAC; xây retention curve từ dữ liệu đủ thời hạn; ước lượng giá trị kỳ hạn cố định bằng dòng tiền chiết khấu; diễn giải giả định churn, margin và discount; phân tích sai lệch do cohort mới chưa đủ theo dõi, chọn mẫu và phân khúc; kiểm độ nhạy, hiệu chỉnh mô hình và đề xuất quyết định có căn cứ.

## 1. Câu hỏi kinh doanh: khách hàng mới đáng giá bao nhiêu?

Một nền tảng phần mềm quản lý lịch hẹn muốn quyết định ưu tiên **cải thiện giữ chân** hay **mở rộng thu hút khách hàng**. Hai kênh đăng ký có cùng doanh thu thuê bao tháng đầu, nhưng người đến từ quảng cáo trả phí hủy dịch vụ nhanh hơn và tốn nhiều chi phí thu hút hơn.

Đội kinh doanh hỏi:

> “Một tài khoản đăng ký mới tạo ra bao nhiêu **giá trị đóng góp kỳ vọng trong 12 tháng**, và giá trị đó có đủ bù **customer acquisition cost (CAC)** hay không? Kết quả nhạy với giả định về duy trì khách hàng đến mức nào?”

Không thể trả lời chỉ bằng **doanh thu tháng đầu**, **tổng doanh thu mọi khách hàng hiện tại** hoặc **trung bình doanh thu của những người còn sống lâu nhất**. Khách hàng chưa đủ 12 tháng quan sát cần được **dự báo có điều kiện**, thay vì mặc định giá trị sau thời điểm cuối dữ liệu bằng 0 hay chỉ lấy những người còn hoạt động.

Trong bài, các số liệu là **dữ liệu giả định để học**, không phải dữ liệu thực của một công ty. Một kế hoạch tốt cần làm rõ ngay từ đầu:

1. **Đơn vị:** một tài khoản thuê bao mới; trong ví dụ mỗi tài khoản chỉ sở hữu một subscription hợp lệ.
2. **Thời điểm khởi đầu:** kỳ thu phí đầu tiên `M0`.
3. **Thước đo giá trị:** contribution margin bằng tiền, sau chi phí biến đổi nhưng **trước CAC**.
4. **Horizon:** 12 kỳ tháng `M0–M11`, không giả định “đến vô hạn” làm báo cáo chính.
5. **Dự báo duy trì:** khả năng còn thuê bao trả phí ở đầu mỗi kỳ, được ước lượng từ các lần gia hạn đã quan sát.
6. **Chiết khấu:** 1% mỗi kỳ tháng trong kịch bản cơ sở.
7. **Chi phí thu hút:** CAC ghi nhận một lần lúc bắt đầu; không trừ trùng vào margin từng tháng.

**Thông điệp cốt lõi:** CLV là **giá trị kỳ vọng theo một định nghĩa, mô hình, mốc thời gian và quần thể**; nó không phải thuộc tính bất biến có thể lấy một số duy nhất rồi dùng cho mọi quyết định.

## 2. Định nghĩa đúng CLV trước khi tính

### 2.1. Revenue LTV, contribution CLV và net value khác nhau

| Khái niệm | Câu hỏi | Có trừ gì? |
|:--|:--|:--|
| **Revenue LTV (doanh thu)** | Một tài khoản dự kiến tạo bao nhiêu doanh thu trong horizon? | Chưa trừ chi phí biến đổi, phục vụ, marketing. |
| **Contribution CLV trước CAC** | Một tài khoản còn đóng góp bao nhiêu sau chi phí biến đổi trực tiếp? | Trừ phí xử lý giao dịch, dịch vụ biến đổi, refunds dự kiến… theo metric contract; **chưa trừ CAC**. |
| **Net acquisition value sau CAC** | Giá trị đóng góp dự kiến còn lại sau thu hút khách hàng? | **Contribution CLV − CAC**, nếu CAC là một khoản riêng và thời điểm hợp lệ. |
| **Accounting profit / NPV của toàn công ty** | Lợi nhuận theo kế toán hoặc dự án hoàn chỉnh là bao nhiêu? | Cần thêm nhiều dòng tiền và chi phí khác; không thể đồng nhất với CLV−CAC. |

Bài chọn **contribution CLV 12 tháng trước CAC** làm kết quả chính, sau đó báo riêng **CLV12 − CAC** và **CLV12/CAC** như các chỉ số diễn giải.

**Không coi revenue LTV là lợi nhuận.** Một khách hàng trả 200.000 VND/tháng nhưng cần 100.000 VND/tháng chi phí biến đổi chỉ đóng góp **100.000 VND/tháng**, dù doanh thu vẫn là 200.000.

### 2.2. Đơn vị và thời điểm tạo giá trị

Trong ví dụ:

- Subscription **trả phí theo tháng, thu trước vào đầu mỗi kỳ**. M0 là lần thanh toán đầu tiên tại signup. M1 là kỳ gia hạn đầu tiên; M2 là kỳ gia hạn thứ hai.
- Giá trị đóng góp tại thời điểm đầu kỳ `t` được mô hình là `m_t` VND **nếu subscription còn trả phí tại đầu kỳ**.
- `t=0` là ngay lúc tài khoản bắt đầu thuê bao, nên không chiết khấu khoản đóng góp đầu kỳ này.
- Không cho phép **quay lại sau churn** trong mô hình cơ sở: một khi hủy vĩnh viễn, trạng thái về sau là không hoạt động. Nếu có tái đăng ký, cần quy tắc và mô hình khác.
- Tất cả tài khoản ở dataset minh họa **bắt đầu bằng một khoản thu phí thành công tại M0**; vì vậy `P(\text{active tại M0})=1`.

Đây là **mô hình contractual subscription** (biết trạng thái hủy/gia hạn từ billing). Không được đem cùng công thức churn áp thẳng sang marketplace không hợp đồng nếu “không mua trong tháng” chưa có nghĩa là khách hàng đã rời bỏ.

### 2.3. CLV “lifetime” và CLV theo horizon

Từ “lifetime” thường khiến người đọc tưởng dự báo đến cuối đời khách hàng. Có ít nhất ba cách tính:

1. **Realized-to-date:** đã thu được bao nhiêu giá trị trong thời gian quan sát.
2. **Fixed-horizon expected CLV:** giá trị kỳ vọng từ M0 tới M11, hoặc 24/36 tháng; dễ quản trị, hạn chế ngoại suy xa.
3. **Unbounded/infinite-horizon expected CLV:** mở đến vô hạn **chỉ nếu giả định mô hình và điều kiện hội tụ hợp lệ**.

**Bài lấy `CLV_{12}` làm trọng tâm.** Kết quả lifetime vô hạn chỉ được so như một bài toán độ nhạy lý thuyết, không phải cam kết khách hàng tồn tại vô hạn.

### 2.4. Thông thường nên chọn “gross margin” hay “contribution margin”?

Không có một cách gộp chi phí phù hợp mọi doanh nghiệp. Một metric contract nên nêu:

- Doanh thu có trừ refunds, taxes thu hộ, credits/discounts hay không?
- Chi phí biến đổi gồm payment processing, hosting theo usage, hỗ trợ biến đổi, logistics/fulfillment, phí đối tác, fraud losses kỳ vọng hay không?
- Chi phí hỗ trợ có thật sự biến đổi theo khách hàng/kỳ hay phần lớn là fixed cost?
- Có cộng upsell, expansion, downgrade và các gói hàng khác vào giá trị không?
- CAC có gồm sales commissions, khuyến mại chào mừng, paid media, chi phí giới thiệu và onboarding một lần hay không?

**Không trừ hai lần:** nếu coupon chào mừng đã giảm doanh thu thực nhận, không tiếp tục trừ nguyên coupon vào CAC nếu chính sách muốn báo net economics một lần. Ngược lại, nếu CAC bao gồm một khoản onboarding một lần, không cộng khoản ấy vào variable servicing cost mỗi tháng.

## 3. Dữ liệu học tập: 1.000 tài khoản thuê bao trong một signup cohort

**Cohort giả định:** đăng ký và thanh toán lần đầu **01/10/2026 lúc 00:00 UTC**. Đo trạng thái thanh toán/gia hạn ở đầu các kỳ:

| Kỳ | Mốc đầu kỳ theo UTC | Ý nghĩa |
|:--|:--|:--|
| **M0** | 01/10/2026 | Tài khoản mới đã trả phí đầu tiên. |
| **M1** | 01/11/2026 | Vẫn hoạt động có thanh toán gia hạn đầu tiên. |
| **M2** | 01/12/2026 | Vẫn hoạt động có thanh toán gia hạn thứ hai. |

Snapshot là **15/12/2026 lúc 12:00 UTC**. Giả định billing đã hoàn tất đối soát ít nhất **7 ngày** sau đầu kỳ và không có lỗi nguồn. M3 (01/01/2027) chưa xảy ra, nên từ **M3 trở đi là phần cần mô hình**, không phải “đã thấy mất toàn bộ người dùng”.

### 3.1. Dữ liệu đã quan sát theo kênh signup

| Nhóm lúc signup | Tài khoản M0 | Còn trả phí M1 | Còn trả phí M2 | Doanh thu/account-month đang trả phí | Chi phí biến đổi/account-month | Contribution/account-month |
|:--|--:|--:|--:|--:|--:|--:|
| **Organic** | **500** | **450** | **405** | **200.000 VND** | **80.000 VND** | **120.000 VND** |
| **Paid** | **500** | **400** | **320** | **200.000 VND** | **100.000 VND** | **100.000 VND** |
| **Tổng** | **1.000** | **850** | **725** | Khác đóng góp theo nhóm | Khác theo nhóm | **Không lấy trung bình mù theo khách còn sống** |

**CAC trung bình trên mỗi account mới được chọn làm giả định riêng:**

| Nhóm | CAC/account, ghi một lần tại M0 | Nguồn giả định |
|:--|--:|:--|
| **Organic** | **120.000 VND** | Chi phí thu hút phân bổ cho nhóm Organic theo chính sách đã chốt. |
| **Paid** | **350.000 VND** | Chi phí quảng cáo/sales phân bổ cho tài khoản mới của nhóm Paid. |

Đây là **CAC bình quân theo cohort**, không phải bằng chứng **incremental/marginal CAC** nếu tăng thêm ngân sách Paid. CAC phân bổ cũng có thể khó xác định cho Organic (SEO, nội dung, thương hiệu); cần công bố chính sách phân bổ và phân tích nhạy.

### 3.2. Sự kiện nguồn cần có trong thực tế

| Bảng nguồn | Grain | Các trường cần có | Vì sao quan trọng? |
|:--|:--|:--|:--|
| `first_paid_subscriptions` | 1 dòng/account mới | `account_id`, `first_paid_at`, `signup_channel`, eligibility | Giữ mẫu số không bị nhân bởi renewal. |
| `billing_transactions` | 1 dòng/giao dịch logic | `transaction_id`, `account_id`, `billing_period`, `paid_at`, `status` | Xác minh thanh toán, không tính invoice chưa trả. |
| `refunds_adjustments` | 1 dòng/điều chỉnh | `transaction_id`, refund, credit, reversal | Không ước lượng tiền không thực nhận. |
| `variable_costs` | account-period hoặc loại chi phí | Cost, currency, cost-attribution version | Tính contribution thay vì doanh thu. |
| `acquisition_costs` | campaign/period/account nếu hợp lệ | Spend, attribution, account count, cost policies | Tách CAC khỏi CLV, tránh double count. |
| `subscription_status` | account-period | Active/paid, cancellation, reactivation, effective_at | Cố định trạng thái churn và model phù hợp. |

Không nên chỉ `INNER JOIN` transactions rồi dùng `COUNT(*)` làm số khách mới: tài khoản thanh toán nhiều kỳ sẽ nhân dòng, còn tài khoản churn có thể biến mất khỏi mẫu số khi phân tích retention.

### 3.3. Chi phí biến đổi không nhất thiết là hằng số

Giả định margin `120.000` / `100.000` VND là **trung bình giữ nguyên cho mọi tháng** trong ví dụ. Thực tế, tài khoản mới có thể tốn nhiều hỗ trợ hơn ở M0, tăng chi phí khi usage tăng, giảm phí khi đạt quy mô, hoặc upsell sang gói mới.

Vì vậy cần kiểm nghiệm:

\[
m_{u,t}
=\mathrm{NetRevenue}_{u,t}
-\mathrm{VariableCost}_{u,t}.
\]

Trong sản phẩm nhiều currency, phải chốt tỷ giá, ngày quy đổi và VAT/tax policy; không cộng VND với USD mà chưa chuyển đơn vị.

## 4. Ước lượng khả năng duy trì theo tháng đúng cách

### 4.1. Retention có điều kiện và survival là hai đại lượng

Với một nhóm thuê bao contractual, gọi:

- `N_t` là số tài khoản từ cohort M0 **còn trả phí tại đầu kỳ t**;
- `r_t=P(\text{còn trả phí tại M}t+1\mid\text{còn trả phí tại M}t)`;
- `S_t=P(\text{còn trả phí tại M}t\mid\text{đã bắt đầu ở M0})`.

Ước lượng retention **có điều kiện** tại bước đã đủ theo dõi:

\[
\hat r_t=\frac{N_{t+1}}{N_t}.
\]

Survival đến kỳ `t`:

\[
S_0=1,\qquad S_t=\prod_{j=0}^{t-1}r_j.
\]

Nếu giả định tất cả `r_t=r` không đổi:

\[
S_t=r^t.
\]

**Không nhầm:** `N_2/N_0` là **cohort survival qua hai lần renewal**; `N_2/N_1` là **retention có điều kiện ở lần renewal thứ hai**. Chúng không bằng nhau.

### 4.2. Tính từ ba điểm đã quan sát

| Nhóm | M0→M1 | M1→M2 | Survival từ M0 đến M2 |
|:--|:--|:--|:--|
| **Organic** | `450/500=90%` | `405/450=90%` | `405/500=81%` |
| **Paid** | `400/500=80%` | `320/400=80%` | `320/500=64%` |

Tỷ lệ churn tháng có điều kiện trong mô hình:

\[
h=1-r.
\]

Do đó `h_O=10\%` mỗi kỳ renewal và `h_P=20\%` mỗi kỳ renewal, **trong dữ liệu đã thấy**.

Nếu gộp hai transition theo **số lượt account đang có nguy cơ hủy ở từng kỳ**:

```text
Organic:
  Gia hạn thành công M0→M1 và M1→M2 = 450 + 405 = 855.
  Số account-renewal có nguy cơ = 500 + 450 = 950.
  r_hat = 855/950 = 90%.

Paid:
  Gia hạn thành công = 400 + 320 = 720.
  Số account-renewal có nguy cơ = 500 + 400 = 900.
  r_hat = 720/900 = 80%.
```

**Lưu ý thống kê:** các lượt account-renewal trong cùng người **không độc lập hoàn toàn**. Công thức gộp ở đây là mô tả/ước lượng tỷ lệ có điều kiện dưới giả định r không đổi; không dùng luôn `950` hoặc `900` như số người độc lập để dựng CI binomial ngây thơ. Có thể bootstrap theo **account/cohort**, fit survival model phù hợp hoặc dùng mô hình phân cấp khi có nhiều cohort.

### 4.3. Tại sao không chia tất cả active đầu tháng cho tổng ban đầu rồi gọi là churn?

`405/500=81\%` là **survival M2**, không phải retention tháng M1→M2. Nếu định nghĩa một mô hình churn hằng tháng mà lấy `r=0,81` từ survival hai kỳ rồi lặp thêm 12 lần, mô hình sẽ **đếm dư churn** và CLV bị lệch.

Ngược lại, lấy **850/1.000=85\%** ở M1 làm một tỷ lệ chung cho mọi kênh có thể che khác biệt Organic 90% vs Paid 80%; nếu tương lai cơ cấu Paid tăng, dùng `r=0,85` cho tất cả sẽ **dự báo quá cao nhóm Paid** và thấp Organic.

### 4.4. Right-censoring, delayed entry và dữ liệu chưa đến hạn

M0–M2 đã hoàn tất trong ví dụ. Nhưng nếu thêm cohort mới đăng ký **01/12**, tới snapshot 15/12 **M1 chưa xảy ra**. Không được ghi những tài khoản ấy vào mẫu số M0→M1 rồi coi tất cả không gia hạn.

Thực hành đúng:

1. Xây **risk set** tại mỗi renewal deadline.
2. Chỉ tính transition mà **thời điểm gia hạn đã xảy ra và dữ liệu được đối soát**.
3. Báo tỷ lệ coverage và số người đủ thời gian quan sát.
4. Nếu churn có censoring/tái kích hoạt, cân nhắc survival/hazard model phù hợp thay cho tỷ lệ đơn giản.
5. Không chỉ lấy những người còn hoạt động tới M2 để ước lượng margin vì điều đó **loại người rời sớm khỏi denominator**.

Đặc biệt, nếu khách thanh toán trả trước kỳ năm, cần quy đổi lại đúng **kỳ giá trị được tạo** và dữ liệu renewal, không coi họ churn chỉ vì **không có invoice trong từng tháng**.

## 5. Công thức CLV kỳ hạn cố định từ doanh thu, margin và discount

### 5.1. Công thức tổng quát theo dòng tiền

Gọi `I_{u,t}` là chỉ báo account `u` hoạt động có thanh toán ở kỳ `t`, `m_{u,t}` là contribution được ghi nhận tại **đầu kỳ** nếu active, `d` là discount rate một tháng.

Với một tài khoản mới được xét từ M0:

\[
\mathrm{CLV}_{H}
=E\left[
\sum_{t=0}^{H-1}
\frac{I_{u,t}\,m_{u,t}}{(1+d)^t}
\right].
\]

**Một phép kỳ vọng hợp lệ hơn** khi margin phụ thuộc trạng thái và hành vi là:

\[
\mathrm{CLV}_H
=\sum_{t=0}^{H-1}
\frac{
P(I_{u,t}=1)\,
E[m_{u,t}\mid I_{u,t}=1]
}{(1+d)^t}.
\]

Trong ví dụ `E[m_{u,t}\mid I_{u,t}=1]=m` không đổi cho mỗi kênh và `P(I_{u,t}=1)=r^t`, nên:

\[
\boxed{\mathrm{CLV}_H
=m\sum_{t=0}^{H-1}
\left(\frac{r}{1+d}\right)^t}.
\]

Với `q=r/(1+d)` và `q\ne1`, dùng tổng cấp số nhân:

\[
\boxed{\mathrm{CLV}_H
=m\frac{1-q^H}{1-q}}.
\]

Nếu `q=1` đúng bằng nhau theo giả định, tổng hữu hạn là `Hm`; không chia cho 0. Ở dữ liệu bài `q<1`. Công thức thường được viết ngắn `m/(1-r)` nhưng **chỉ** phù hợp như trường hợp vô hạn, không chiết khấu và r<1, với nhiều giả định rất mạnh.

### 5.2. Công thức với retention thay đổi theo tháng

Nếu không giả định r hằng tháng:

\[
\mathrm{CLV}_H
=\sum_{t=0}^{H-1}
\frac{S_t\,m_t}{(1+d)^t},
\qquad
S_t=\prod_{j=0}^{t-1}r_j,\quad S_0=1.
\]

Ta có thể đưa vào `r_0,r_1,r_2,\ldots` dự báo theo tuổi subscription, phân khúc hoặc thời điểm lịch; margin `m_t` cũng có thể tăng/giảm theo usage, giá, hỗ trợ hoặc expansion. **Không cần ép mô hình hằng r** nếu dữ liệu lịch sử nhiều cohort cho thấy churn cao ở tháng đầu rồi giảm mạnh sau tháng thứ ba.

### 5.3. Discount rate cần cùng đơn vị thời gian

Trong bài `d=0,01` là **1% mỗi kỳ tháng** (không phải lãi suất năm 1%). Nếu có annual effective discount rate `d_a`, một cách đổi sang monthly effective rate là:

\[
d_m=(1+d_a)^{1/12}-1.
\]

Chiết khấu cần theo **thời điểm thực nhận/chi trả**. Với hóa đơn được thu vào **cuối tháng**, khoản M0 cần thời điểm chiết khấu khác với giả định **thu đầu tháng** của ví dụ. Không đảo vị trí chỉ số `t=0`/`t=1` mà vẫn so nguyên CLV.

### 5.4. Discount khác churn

- **Churn/retention** nói về xác suất tài khoản còn tạo giá trị.
- **Discount** nói về giá trị tiền nhận ở tương lai so với tiền hiện tại.

Một khách hàng có retention cao nhưng margin thấp vẫn có thể tạo ít CLV. Một khách hàng có retention thấp nhưng margin rất cao cũng có thể tạo CLV lớn. Không nên dùng **ARPU × số tháng trung bình** như công thức chính nếu không kiểm khoảng thời gian, điều kiện khách còn sống và dòng tiền.

## 6. Tính contribution CLV 12 tháng cho Organic và Paid

Với `H=12` kỳ M0–M11, `d=1\%`/tháng:

\[
\mathrm{CLV}_{12,O}
=120.000\sum_{t=0}^{11}
\left(\frac{0,90}{1,01}\right)^t.
\]

\[
\mathrm{CLV}_{12,P}
=100.000\sum_{t=0}^{11}
\left(\frac{0,80}{1,01}\right)^t.
\]

Kết quả làm tròn:

| Chỉ số | **Organic** | **Paid** |
|:--|--:|--:|
| M0 contribution nếu active | **120.000 VND** | **100.000 VND** |
| Retention có điều kiện `r` | **90%/tháng** | **80%/tháng** |
| Discount rate `d` | **1%/tháng** | **1%/tháng** |
| **PV contribution CLV3 (M0–M2)** | **322.215 VND** | **241.947 VND** |
| **PV contribution CLV6 (M0–M5)** | **550.202 VND** | **362.180 VND** |
| **PV contribution CLV12 (M0–M11)** | **825.656 VND** | **451.621 VND** |
| CLV24 (chỉ để so độ nhạy) | **1.032.600 VND** | **479.164 VND** |

Ở đây **CLV3** tương ứng với ba kỳ đã quan sát (nếu giả định margin thật đúng như bảng), còn **CLV12** gồm **3 kỳ đã thấy và 9 kỳ dự báo**. Phần M3–M11 **không phải dữ liệu có thật**.

### 6.1. Phân rã giá trị một số tháng

Giá trị kỳ vọng ở tháng `t`, đã chiết khấu về M0:

\[
v_t=m\left(\frac{r}{1+d}\right)^t.
\]

| Kỳ | `S_t` Organic | PV contribution Organic/account mới | `S_t` Paid | PV contribution Paid/account mới |
|:--|--:|--:|--:|--:|
| **M0** | **100,00%** | **120.000 VND** | **100,00%** | **100.000 VND** |
| **M1** | **90,00%** | **106.931 VND** | **80,00%** | **79.208 VND** |
| **M2** | **81,00%** | **95.285 VND** | **64,00%** | **62.739 VND** |
| **M3** | **72,90%** | **84.907 VND** | **51,20%** | **49.694 VND** |
| **M6** | **53,14%** | **60.077 VND** | **26,21%** | **24.695 VND** |
| **M11** | **31,38%** | **33.753 VND** | **8,59%** | **7.699 VND** |

Tổng cả 12 kỳ đúng bằng CLV12 ở mục 6 khi tính trên số không làm tròn.

**Cách hiểu:** `S_{11}=0,31381` của Organic là **xác suất còn trả phí tại đầu M11 theo mô hình**, không phải tỷ lệ retained D11 theo ngày. Cả con số Organic 31,38% và Paid 8,59% ở M11 là **dự báo từ r không đổi**, không có mười một kỳ retention thực đã được quan sát.

### 6.2. Kiểm tra ba tháng quan sát bằng dòng tiền thực theo cohort

Tổng contribution của Organic chưa chiết khấu:

\[
500(120.000)+450(120.000)+405(120.000)
=162.600.000\;\text{VND}.
\]

Chia cho 500 tài khoản mới: **325.200 VND/account** cho M0–M2 **chưa chiết khấu**.

Nếu discount 1%/tháng:

\[
\frac{
500(120.000)
+\frac{450(120.000)}{1,01}
+\frac{405(120.000)}{1,01^2}
}{500}
\approx322.215\;\text{VND/account}.
\]

Paid:

```text
Undiscounted contribution M0–M2:
  (500+400+320) × 100.000 = 122.000.000 VND.
  122.000.000 / 500 = 244.000 VND/account.

Discounted M0–M2:
  100.000 × (1 + 0,80/1,01 + 0,80²/1,01²)
  ≈ 241.947 VND/account.
```

**Không nên báo `CLV12=825.656` như “đã thu” trong ba tháng.** Đã quan sát tối đa M0–M2; chênh từ 322.215 lên 825.656 của Organic là **phần dự báo** theo r, margin và discount.

### 6.3. Doanh thu LTV không đồng nghĩa contribution CLV

Vì hai nhóm đều có doanh thu **200.000 VND** mỗi tháng active, theo cùng r/d:

| Kết quả 12 kỳ | Organic | Paid |
|:--|--:|--:|
| **Revenue LTV12** | **1.376.094 VND** | **903.243 VND** |
| **Contribution CLV12** | **825.656 VND** | **451.621 VND** |

Chênh lệch không phải do người Organic có giá thuê bao cao hơn — **giá tháng bằng nhau** trong ví dụ — mà do **duy trì lâu hơn và chi phí biến đổi thấp hơn**. Khi báo cho tài chính hoặc marketing, luôn ghi rõ đang dùng revenue LTV hay contribution CLV.

### 6.4. Giá trị của toàn cohort và giá trị bình quân khi mix thay đổi

Hai nhóm đều có 500 tài khoản mới:

```text
Mean contribution CLV12/account toàn cohort gốc:
  50% × 825.656 + 50% × 451.621
  ≈ 638.639 VND/account.

Mean acquisition cost toàn cohort:
  50% × 120.000 + 50% × 350.000
  = 235.000 VND/account.

Net contribution sau CAC theo mô hình:
  ≈ 638.639 − 235.000 = 403.639 VND/account.
```

Nếu cơ cấu Paid/Organic thay đổi trong cohort tương lai, giá trị bình quân đổi **ngay cả khi CLV từng nhóm không đổi**. Đây là lý do nên báo **CLV theo cohort×channel**, kèm volume và retention, chứ không chỉ một “CLV người dùng trung bình” duy nhất.

## 7. Đối chiếu CLV với CAC và thời gian hoàn vốn

### 7.1. CLV12 trước CAC và net after CAC

\[
\mathrm{NetValue}_{12}
=\mathrm{ContributionCLV}_{12}
-\mathrm{CAC}.
\]

| Chỉ số | Organic | Paid |
|:--|--:|--:|
| Contribution CLV12 trước CAC | **825.656 VND** | **451.621 VND** |
| CAC tại M0 | **120.000 VND** | **350.000 VND** |
| **CLV12 − CAC** | **705.656 VND** | **101.621 VND** |
| **CLV12/CAC** | **6,88×** | **1,29×** |

Trong **mô hình giả định**, cả hai đều có contribution CLV12 lớn hơn CAC, nhưng **Paid** ít khoảng đệm hơn và nhạy với sai số retention, margin, CAC. Không thể kết luận Paid “nên tăng ngân sách vô hạn”: CAC ở quy mô tăng thêm có thể cao hơn, chất lượng traffic thay đổi và **khác biệt theo kênh chỉ là quan sát, chưa phải hiệu ứng nhân quả của kênh**.

**CLV/CAC là ratio để tham khảo**, không phải quy tắc vạn năng “lớn hơn 3 là tốt” hay “lớn hơn 1 chắc chắn sinh lời”. Các quyết định phải xét cash runway, thời điểm tiền về, fixed costs, cost of capital, rủi ro, độ bất định, opportunity cost và mục tiêu của doanh nghiệp.

### 7.2. Discounted contribution payback

Định nghĩa thời gian hoàn vốn theo tháng:

\[
\mathrm{Payback}
=\min\left\{H:
\sum_{t=0}^{H-1}\frac{r^t m}{(1+d)^t}
\ge\mathrm{CAC}\right\}.
\]

Trong kịch bản:

- **Organic:** M0 contribution 120.000 VND bằng CAC 120.000 VND → **hoàn vốn ngay sau thu M0** theo convention tiền về đầu kỳ. Không có nghĩa doanh nghiệp không cần vốn vận hành.
- **Paid:** PV contribution tích lũy M0–M4 **chưa đủ** 350.000 VND; M0–M5 **≈362.180 VND** → **hoàn vốn ở kỳ thứ sáu**, tức có đủ sáu kỳ đóng góp M0–M5 trong mô hình.

**Giới hạn:** payback theo **giá trị kỳ vọng cohort/account**, không đảm bảo mỗi account Paid đều hoàn vốn ở M5. Có người hủy sớm không hoàn vốn, người ở lâu đóng góp lớn. Không đồng nhất chỉ số kỳ vọng này với thời điểm hoàn vốn thực của từng khách hàng.

### 7.3. CAC không phải giá trị cố định khi tăng quy mô

Nếu tăng chi tiêu quảng cáo, traffic mới có thể có:

- Chi phí CPM/CPC cao hơn hoặc tệp đối tượng ít phù hợp hơn;
- Retention khác cohort gốc;
- Chi phí sales/incentive hoặc support tăng;
- Cannibalization: người lẽ ra đến Organic bị gắn sang Paid;
- Delay từ chi tiêu marketing đến khi tài khoản đầu tiên trả phí.

Nên phân biệt **historical average CAC** với **marginal incremental CAC** của chiến dịch/thử nghiệm tăng ngân sách. Chỉ số CLV12/CAC trung bình ở bảng là **tín hiệu mô hình**, chưa tự chứng minh quyết định marketing tối ưu.

## 8. Độ nhạy: chỉ ba tháng dữ liệu thì tương lai rất bất định

### 8.1. Thay đổi monthly retention tạo chênh CLV lớn

Giữ margin Organic **120.000 VND**, discount 1%, horizon 12 kỳ; chỉ đổi r giả định:

| `r` tháng tương lai | `CLV12` Organic giả định | So với r=90% |
|:--|--:|--:|
| **80%** | **541.946 VND** | Thấp hơn khoảng **283.711 VND** |
| **85%** | **661.879 VND** | Thấp hơn khoảng **163.777 VND** |
| **90% (base)** | **825.656 VND** | — |
| **95%** | **1.051.325 VND** | Cao hơn khoảng **226 nghìn VND** |

Ngay cả khi r chỉ tăng từ 90% lên 95%, CLV12 tăng khoảng **226 nghìn VND**. Điều đó cho thấy **độ nhạy cao với giả định retention kéo dài**. Không báo 825.656 VND như một con số chính xác đến từng đồng khi đầu vào chỉ có hai lần gia hạn.

### 8.2. Thay đổi discount rate

Giữ r và m của bài, đổi discount mỗi kỳ:

| Monthly discount `d` | Organic CLV12 | Paid CLV12 |
|:--|--:|--:|
| **0%** | **861.085 VND** | **465.640 VND** |
| **1%** | **825.656 VND** | **451.621 VND** |
| **2%** | **792.852 VND** | **438.514 VND** |

Vì contribution được thu đầu kỳ trong ví dụ, M0 không đổi theo discount; các kỳ xa hơn giảm nhiều khi `d` cao.

### 8.3. Thay đổi horizon

| Horizon | Organic, r=90% | Paid, r=80% | Cách hiểu |
|:--|--:|--:|:--|
| **3 kỳ** | **322.215 VND** | **241.947 VND** | Cơ sở đã quan sát trong ví dụ. |
| **6 kỳ** | **550.202 VND** | **362.180 VND** | Có 3 kỳ dự báo. |
| **12 kỳ** | **825.656 VND** | **451.621 VND** | Có 9 kỳ dự báo. |
| **24 kỳ** | **1.032.600 VND** | **479.164 VND** | Có 21 kỳ dự báo, rủi ro ngoại suy cao. |

**Không chọn horizon càng dài chỉ để tăng CLV/CAC.** Chọn theo kỳ quyết định, độ ổn định sản phẩm, hợp đồng, khả năng dự báo và khả năng kiểm chứng sau này.

### 8.4. Con số “lifetime vô hạn” chỉ là kiểm tra mô hình

Nếu giả định `r` và `m` hằng mãi, có `q=r/(1+d)<1`:

\[
\mathrm{CLV}_{\infty}=\frac{m}{1-r/(1+d)}.
\]

- Organic: **≈1.101.818 VND**.
- Paid: **≈480.952 VND**.

Các con số này **không phải dự báo chắc có thể thu đủ**. Với sản phẩm phần mềm, giá, chi phí, quy định, cạnh tranh, hành vi người dùng và mô hình kinh doanh có thể thay đổi rất lâu trước “vô hạn”. Vì thế báo cáo chính vẫn là **fixed-horizon CLV12**.

### 8.5. Hướng thay đổi của các giả định

| Thay đổi đầu vào | Tác động thường gặp khi mọi yếu tố khác giữ nguyên |
|:--|:--|
| Monthly retention r **tăng** | `S_t` cao hơn ở t>0 → CLV tăng. |
| Margin m mỗi kỳ **tăng** | CLV tăng tỷ lệ tương ứng nếu m không phụ thuộc survival. |
| Discount d **tăng** | PV kỳ tương lai giảm → CLV giảm. |
| CAC **tăng** | CLV trước CAC không đổi, nhưng `CLV−CAC` và ratio giảm. |
| Refund/variable cost **tăng** | Contribution margin giảm, CLV giảm. |
| Kéo dài horizon | CLV thường tăng nếu contribution tương lai không âm, nhưng sai số dự báo cũng có thể tăng. |
| Tỷ trọng nhóm Paid tăng | CLV bình quân của cohort giảm trong ví dụ vì Paid thấp hơn. |

**Đây là phân tích độ nhạy có điều kiện**, không tự chứng minh can thiệp làm tăng r hay margin sẽ thành công với mức đó.

## 9. Từ dữ liệu quan sát đến khuyến nghị có căn cứ

### 9.1. Phát hiện mô tả không phải nguyên nhân

Trong dữ liệu đã quan sát:

> “Organic có retention mỗi lần gia hạn khoảng 90%, Paid 80%; trong mô hình fixed r, Organic CLV12 825.656 VND và Paid 451.621 VND, trước CAC. Paid có tỷ lệ CLV12/CAC thấp hơn.”

Đây là mô tả + ngoại suy theo mô hình, **không phải bằng chứng**:

- Quảng cáo Paid **gây** churn;
- Người Organic luôn có chất lượng cao hơn;
- Một tính năng onboarding mới sẽ tăng r từ 80% lên 90%;
- Cắt ngân sách Paid ngay lập tức sẽ làm lợi nhuận tăng.

Paid/Organic có thể khác ý định mua, lĩnh vực kinh doanh, giá trị đơn hàng, geography, thiết bị, chương trình khuyến mại, mức hỗ trợ và cơ chế gán nguồn. Ngoài ra **một cohort 500 người/kênh và hai lần renew** không đủ mô tả đường churn trong 12 tháng.

### 9.2. Sổ giả thuyết và bằng chứng cần thu thập

| Giả thuyết | Bằng chứng cần | Điều có thể phản bác |
|:--|:--|:--|
| **H1: Paid chưa đạt giá trị đầu** | Activation D0, thời gian hoàn thành cấu hình, sử dụng tính năng chủ chốt | Paid đã activation bằng Organic nhưng renewal vẫn thấp. |
| **H2: Paid đến từ chiến dịch không khớp nhu cầu** | Campaign/creative, giá trị kỳ vọng trước signup, phân khúc usage | Gap còn tương đương trong từng phân khúc có thể so sánh. |
| **H3: Sự cố thanh toán làm giảm renewal Paid** | Backend payment failures, declines, retry outcomes | Renewal thất bại chủ yếu do hủy chủ động hợp lệ. |
| **H4: Support/chi phí Paid cao do vấn đề sản phẩm** | Ticket per active account, thời gian hỗ trợ, lỗi theo platform | Chi phí chủ yếu do khác mix gói, không phải lỗi sản phẩm. |
| **H5: Nguồn dữ liệu chệch** | Billing reconciliation, backfill, ID mapping, trạng thái trial | Gap nhỏ đi sau sửa tracking/định nghĩa. |

**Đừng làm A/B test lớn cho một giả thuyết có thể giải quyết bằng QA dữ liệu.** Nếu log gia hạn sai, điều đầu tiên là sửa nguồn và tái tính CLV, không phải triển khai công cụ nhắc thanh toán.

### 9.3. Khuyến nghị có điều kiện

Một câu khuyến nghị phù hợp với bằng chứng của bài:

> “Trước tiên đối soát billing và cost attribution; xây thêm các signup cohort đã quan sát ít nhất 6–12 kỳ, phân tầng theo channel/plan và ước lượng retention theo tuổi thuê bao. Dùng CLV12 theo contribution với khoảng kịch bản r/m/d, không coi một ước lượng đơn điểm là chân lý. Với Paid, đánh giá cơ chế failed renewal và first-value activation; chỉ chạy thử nghiệm onboarding/reminder sau khi có giả thuyết cụ thể và guardrails. Khi quyết định tăng chi tiêu, so **incremental contribution CLV** với **incremental CAC** ở quần thể mà quyết định ảnh hưởng.”

Không dùng tỷ lệ `CLV/CAC=1,29×` của Paid để quyết định tăng ngân sách tự động; với sai số mô hình retention, nó có thể đổi đáng kể.

## 10. Từ công thức đơn giản sang một mô hình CLV có thể kiểm chứng

### 10.1. Không ngoại suy r hằng tháng chỉ vì hai transition giống nhau

Với dữ liệu Organic `500→450→405` và Paid `500→400→320`, giả định `r=0,90/0,80` cho mọi kỳ M3–M11 là một **baseline có thể tính minh bạch**, nhưng không tự là mô hình tốt nhất. Trong thực tế:

- **Early churn** thường cao khi khách chưa đạt giá trị đầu; retention có thể tăng sau vài tháng khi nhóm còn lại ổn định hơn.
- **Tenure** quan trọng: retention tháng thứ 1 có thể khác tháng thứ 10.
- Kênh, thiết bị, thị trường, gói, mức sử dụng, nhóm ngành và **cohort calendar** có thể làm tỷ lệ khác nhau.
- Giá, chính sách hủy, campaign, nâng cấp/giảm gói, failed payments hoặc thiên lệch tracking có thể làm quan hệ không ổn định.
- Cohort gần đây có thể chưa đủ M11; không được lấy “đến hiện tại chưa gia hạn” làm churn tương lai.

Một lộ trình phát triển mô hình hợp lý:

| Mức mô hình | Dữ liệu/giả định | Phù hợp khi | Rủi ro chính |
|:--|:--|:--|:--|
| **Baseline r hằng, m hằng** | Vài kỳ renewal, mô hình giải thích rõ | Tạo baseline và dạy tư duy | Ngoại suy quá dài, che tenure effect. |
| **Cohort survival theo tenure** | Nhiều cohort đủ theo dõi M0…M11 | Tính CLV12 từng nhóm với retention curve quan sát | Cohort cũ không còn đại diện tương lai. |
| **Hazard/survival model** | Censoring, covariates, trạng thái theo thời gian | Dự báo xác suất còn active ở từng kỳ | Giả định về censoring/hazard, leakage, calibration. |
| **State-transition / Markov** | Active, paused, churned, reactivated, plan tier | Có thể quay lại hoặc nâng/giảm gói | Sai mô hình trạng thái, số tham số lớn. |
| **Probabilistic transaction model** | Không có hợp đồng, giao dịch rời rạc | Retail/marketplace, “không mua” chưa phải churn | Điều kiện giả định của mô hình BG/NBD/Pareto-NBD, định nghĩa frequency/recency. |
| **Customer-level ML** | Đặc trưng hợp lệ as-of, đủ dữ liệu lịch sử, backtest | Phân khúc lớn, cá nhân hóa có kiểm soát | Leakage, confounding, drift, khó diễn giải. |

Không mặc định mô hình phức tạp hơn luôn chính xác hơn. Một **cohort retention table chất lượng** thường là benchmark quan trọng để kiểm tra liệu mô hình dự báo cá nhân có thật sự cải thiện không.

### 10.2. Phân biệt contractual và non-contractual CLV

**Contractual:** có hợp đồng/trạng thái thanh toán, biết khi nào tài khoản đang active, cancel hoặc dừng renewal. Ta có thể đo **at-risk population** rõ ràng; ví dụ bài thuộc nhóm này.

**Non-contractual:** người dùng mua hàng không theo kỳ cố định. Không mua trong tháng không chứng minh đã churn; cần mô hình xác suất còn sống/khả năng mua lại:

\[
\mathrm{CLV}_{H}
=\sum_{t=0}^{H-1}
\frac{
E[\text{số giao dịch tại }t]
\times E[\text{contribution/giao dịch tại }t]
}{(1+d)^t},
\]

**chỉ nếu** nhân hai kỳ vọng phù hợp (độc lập có điều kiện hoặc mô hình kết hợp). Tổng quát hơn phải lấy `E[\text{transactions}\times\text{margin}]`, không tách bừa khi số giao dịch và margin tương quan.

Với marketplace có người mua nhiều lượt, hãy xác định rõ **frequency/recency, monetary value, customer status và refund**. Không thay “không mua” bằng trạng thái hủy subscription để áp `r=80\%` không căn cứ.

### 10.3. Hành vi tái đăng ký và expansion

Nếu khách có thể:

```text
Active → Paused → Reactivated
Active → Churned → Returned
Basic plan → Pro plan → Downgraded
```

thì survival hấp thụ `S_t=r^t` sẽ **bỏ các lần quay lại/expansion**, làm mô hình sai theo hướng tùy từng sản phẩm. Có thể xây **transition matrix** giữa các trạng thái, tính expected contribution theo trạng thái:

\[
\mathrm{CLV}_H
=\sum_{t=0}^{H-1}
\frac{
\sum_s P(\mathrm{state}_t=s)\,m_{s,t}
}{(1+d)^t}.
\]

Đây là công thức tổng quát hơn; phải ước lượng ma trận chuyển trạng thái từ dữ liệu lịch sử đã đủ hạn và kiểm các đường trạng thái hợp lệ. Trong bài, dùng mô hình đơn giản vì mọi account đã churn **không trở lại** và margin active không đổi.

### 10.4. Tránh leakage khi dự báo CLV tại thời điểm signup

Nếu xây mô hình CLV “khi một khách vừa đăng ký”, mọi đặc trưng phải **đã biết trước hoặc tại lúc dự báo**. Không dùng:

- “Số giao dịch trong M1–M3” để dự báo CLV **as-of M0**;
- “Đã gia hạn M2” làm feature cho dự báo tại signup;
- Tổng số ticket cả năm, khi muốn dự báo ngay tháng đầu;
- Segment được xác định bằng **future lifetime spend** rồi dùng để đo CLV của segment ấy.

Đây là **look-ahead leakage**: mô hình có vẻ rất chính xác khi backtest sai, nhưng không thể vận hành lúc cần dự báo.

Nếu mô hình cập nhật tại **M3 cho các tài khoản còn sống tới M3**, đó là một bài toán khác: giá trị **remaining CLV conditional on survival at M3**. Phải chốt lại thời điểm as-of, quần thể, horizon còn lại và đã xử lý quá khứ hay chưa.

## 11. Backtest dự báo và báo bất định, không chỉ báo một số đơn

### 11.1. Quy trình backtest theo thời điểm thực sự có thể biết

Ví dụ có nhiều signup cohort 2024–2026 với lịch sử đầy đủ:

1. Chọn ngày `as_of` trong quá khứ.
2. Chỉ dùng dữ liệu **đã đến và đủ watermark tại ngày ấy**.
3. Fit survival và margin model trên các cohort còn sớm hơn.
4. Dự báo giá trị **12 tháng từ signup** hoặc **phần còn lại** theo hợp đồng nhất quán.
5. Chờ hoặc dùng các cohort đã có **đủ 12 tháng** để so dự báo với realized 12-month contribution.
6. Báo sai số theo channel, plan, signup month và cả **cohort-level total**, không chỉ trung bình trên account.
7. Lặp các `as_of` khác nhau để nhận diện lỗi theo mùa và model drift.

**Tập test phải đủ horizon**. Nếu cohort chỉ mới sáu tháng, “realized 6 tháng” không thể dùng làm ground truth của CLV12 nếu chưa mô hình censoring đúng.

### 11.2. Kiểm calibration retention và CLV

| Điều cần kiểm | Cách đối chiếu | Câu hỏi |
|:--|:--|:--|
| **Survival calibration** | Dự báo `S_t` vs tỷ lệ còn active thật ở cohort đã chín | Có dự báo quá cao retention M6/M12 không? |
| **Contribution calibration** | Dự báo dòng tiền contribution tháng vs số đã đối soát | Margin bình quân có khác nhóm còn sống không? |
| **CLV total error** | Tổng CLV dự báo trên cohort vs tổng PV realized cùng horizon | Ngân sách phân khúc có bị dự báo lệch hệ thống không? |
| **Segment bias** | Error theo Organic/Paid, tenure, plan, thiết bị, geography | Một nhóm có bị đánh giá quá cao liên tục không? |
| **Interval coverage** | Khoảng dự báo có bao phủ kết quả theo mức thiết kế không? | Có báo bất định quá hẹp? |
| **Stability** | Kết quả qua nhiều tháng/cohort và thay đổi mix | Có phụ thuộc một campaign bất thường không? |

Với dữ liệu độc lập theo account và có đủ các kỳ, có thể **bootstrap account-level** để tạo khoảng bất định cho tỷ lệ r và CLV; với cohort/calendar shocks nên cân nhắc bootstrap theo cohort/block, mô hình phân cấp hoặc mô hình survival với SE đúng cấu trúc. **Không bootstrap từng dòng account-month như các người độc lập**, vì một account có nhiều kỳ lặp lại.

### 11.3. Biến động tham số khác biến động tương lai

Có hai loại bất định:

- **Parameter uncertainty:** chỉ có vài cohort và ít renewal, chưa biết r/m thật đủ chính xác.
- **Outcome/process uncertainty:** ngay cả khi r/m biết chính xác, mỗi khách hàng riêng vẫn có thể churn sớm hoặc ở lâu.

Khoảng tin cậy cho **mean CLV** không phải khoảng dự báo giá trị chắc chắn của **một account bất kỳ**. Khi quyết định marketing, có thể quan trọng cả **mean cohort-level NPV, downside quantiles và thanh khoản**, không chỉ một CLV trung bình.

### 11.4. Scenario tốt hơn độ chính xác giả

Trong slide quyết định, nên báo:

> “Contribution CLV12 Organic ~826 nghìn VND/account và Paid ~452 nghìn VND/account ở mô hình cơ sở r=90%/80%, m=120/100 nghìn VND và d=1% tháng. Các kỳ đầu M0–M2 đã quan sát, M3–M11 là dự báo. Kết quả cần được cập nhật khi có thêm renewal/cohort và so với kịch bản retention/margin bất lợi.”

**Không báo “CLV dự kiến = 825.656,4086449305 VND”** với số thập phân máy tính như độ chính xác đã được dữ liệu hỗ trợ.

## 12. Python/pandas: tính từ account-month rồi đối chiếu mô hình CLV

Ví dụ Python sau **tự dựng 1.000 tài khoản và 2.575 bản ghi kỳ đã trả phí** của M0–M2:

```text
Organic: M0=500, M1=450, M2=405  → 1.355 paid account-month.
Paid:    M0=500, M1=400, M2=320  → 1.220 paid account-month.
Tổng:                                  2.575 paid account-month.
```

Thêm **một log giao dịch trùng `transaction_id`** để minh họa kiểm dedup, sau đó tính renewal rate, 3-month realized discounted contribution, CLV12, net after CAC, payback và sensitivity. Dữ liệu đến hạn qua đầu M2+7 ngày ở snapshot 15/12 đã đủ theo giả định.

**Đây là mã học tập để người học tự chạy với `pandas` và `numpy`; theo quy trình Worker, mã chưa được thực thi trong lúc biên soạn.**

```python
from math import isclose
import numpy as np
import pandas as pd

SNAPSHOT = pd.Timestamp("2026-12-15 12:00:00", tz="UTC")
START = pd.Timestamp("2026-10-01 00:00:00", tz="UTC")
GRACE = pd.Timedelta(days=7)
D = 0.01       # Discount rate per monthly period.
HORIZON = 12   # M0 ... M11, không phải số năm.

# Giá trị đều là giả định cho một cohort học tập.
specs = [
    {"channel": "Organic", "n": (500, 450, 405),
     "revenue": 200_000, "variable_cost": 80_000,
     "cac": 120_000},
    {"channel": "Paid", "n": (500, 400, 320),
     "revenue": 200_000, "variable_cost": 100_000,
     "cac": 350_000},
]

# 1. Một account mới có một dòng; retained nested:
# account #1...#n_M2 thuộc cả M1 và M0.
accounts = []
tx = []
for row in specs:
    channel = row["channel"]
    for idx in range(row["n"][0]):
        account_id = f"{channel[0]}-{idx+1:04d}"
        accounts.append({
            "account_id": account_id,
            "signup_channel": channel,
            "first_paid_at": START,
            "cac_vnd": row["cac"],
        })
    for month, count in enumerate(row["n"]):
        paid_at = START + pd.DateOffset(months=month)
        for idx in range(count):
            account_id = f"{channel[0]}-{idx+1:04d}"
            tx.append({
                "transaction_id": f"{account_id}-M{month}",
                "account_id": account_id,
                "month": month,
                "paid_at": paid_at,
                "ingested_at": paid_at + pd.Timedelta(hours=1),
                "revenue_vnd": row["revenue"],
                "variable_cost_vnd": row["variable_cost"],
            })

accounts = pd.DataFrame(accounts)
events = pd.DataFrame(tx)
assert len(accounts) == 1000
assert accounts["account_id"].is_unique
assert len(events) == 2575
assert events["transaction_id"].is_unique
assert events["month"].between(0, 2).all()

# 2. Một retry giống nội dung M0 đầu tiên.
raw = pd.concat([events, events.iloc[[0]]], ignore_index=True)
assert len(raw) == 2576
duplicates = raw.loc[
    raw.duplicated("transaction_id", keep=False)
]
assert duplicates.groupby("transaction_id")[
    ["account_id", "month", "paid_at", "revenue_vnd",
     "variable_cost_vnd"]
].nunique(dropna=False).le(1).all().all()
events = raw.drop_duplicates("transaction_id").copy()
assert len(events) == 2575

# 3. Chốt maturity cho từng renewal: mốc + 7 ngày.
assert (events["paid_at"] + GRACE <= SNAPSHOT).all()
assert (events["ingested_at"] <= SNAPSHOT).all()
events = events.merge(
    accounts[["account_id", "signup_channel"]],
    on="account_id", how="left", validate="many_to_one"
)
assert events["signup_channel"].notna().all()
assert events.groupby(
    ["account_id", "month"]
).size().max() == 1

counts = events.pivot_table(
    index="signup_channel",
    columns="month",
    values="account_id",
    aggfunc="nunique",
    fill_value=0,
).reindex(index=["Organic", "Paid"], columns=[0, 1, 2])

assert counts.loc["Organic"].tolist() == [500, 450, 405]
assert counts.loc["Paid"].tolist() == [500, 400, 320]
assert counts[0].sum() == len(accounts)
assert counts[0].ge(counts[1]).all()
assert counts[1].ge(counts[2]).all()

# 4. Retention conditional theo account ở risk set, r pooled.
retention = {}
for channel in counts.index:
    n0, n1, n2 = counts.loc[channel, [0, 1, 2]]
    r01 = n1/n0
    r12 = n2/n1
    r_pooled = (n1+n2)/(n0+n1)
    retention[channel] = r_pooled
    assert np.isclose(r01, r12)
    assert np.isclose(r_pooled, r01)

assert np.isclose(retention["Organic"], 0.90)
assert np.isclose(retention["Paid"], 0.80)

# 5. Net contribution per paid account-month từ dữ liệu nguồn.
events["contribution_vnd"] = (
    events["revenue_vnd"] - events["variable_cost_vnd"]
)
margin = events.groupby("signup_channel")[
    "contribution_vnd"
].mean()
assert np.isclose(margin.loc["Organic"], 120_000)
assert np.isclose(margin.loc["Paid"], 100_000)

def clv_fixed(m, r, horizon, d):
    """Contribution PV M0...M(horizon-1) cho account mới."""
    assert horizon >= 1
    assert 0 <= r <= 1
    assert d > -1
    return sum(
        m * (r/(1+d))**t
        for t in range(horizon)
    )

def clv_closed_form(m, r, horizon, d):
    q = r/(1+d)
    if np.isclose(q, 1.0):
        return m*horizon
    return m * (1-q**horizon)/(1-q)

results = []
for row in specs:
    channel = row["channel"]
    m = float(margin.loc[channel])
    r = float(retention[channel])
    cac = float(row["cac"])

    # Dòng tiền 3 kỳ đã đối soát, chiết khấu tại đầu kỳ.
    observed = events.loc[
        events["signup_channel"].eq(channel)
    ].copy()
    observed_pv = (
        observed["contribution_vnd"]
        / (1+D)**observed["month"]
    ).sum() / row["n"][0]
    model_3 = clv_fixed(m, r, 3, D)
    assert np.isclose(observed_pv, model_3)

    model_12 = clv_fixed(m, r, HORIZON, D)
    assert np.isclose(
        model_12, clv_closed_form(m, r, HORIZON, D)
    )
    payback = next(
        (
            months for months in range(1, 25)
            if clv_fixed(m, r, months, D) >= cac
        ), None
    )
    results.append({
        "channel": channel, "r": r, "margin_vnd": m,
        "clv3_vnd": model_3, "clv12_vnd": model_12,
        "cac_vnd": cac,
        "net12_vnd": model_12-cac,
        "clv12_to_cac": model_12/cac,
        "payback_months": payback,
    })

out = pd.DataFrame(results).set_index("channel")
assert abs(out.loc["Organic", "clv3_vnd"]-322215.47) < 1
assert abs(out.loc["Paid", "clv3_vnd"]-241946.87) < 1
assert abs(out.loc["Organic", "clv12_vnd"]-825656.41) < 1
assert abs(out.loc["Paid", "clv12_vnd"]-451621.48) < 1
assert out.loc["Organic", "payback_months"] == 1
assert out.loc["Paid", "payback_months"] == 6
assert abs(out.loc["Organic", "clv12_to_cac"]-6.88047)<1e-4
assert abs(out.loc["Paid", "clv12_to_cac"]-1.29035)<1e-4

combined_clv = out["clv12_vnd"].mean()  # 500/500.
combined_cac = out["cac_vnd"].mean()
assert abs(combined_clv-638638.94) < 1
assert combined_cac == 235_000

# 6. Chạy thử sensitivity, chưa phải phân phối r đã fit.
org_sensitivity = {
    r: clv_fixed(120_000, r, 12, D)
    for r in [0.80, 0.85, 0.90, 0.95]
}
assert abs(org_sensitivity[0.80]-541945.77) < 1
assert abs(org_sensitivity[0.85]-661879.00) < 1
assert abs(org_sensitivity[0.95]-1051324.87) < 1

print("Observed active account counts:\n", counts)
print("Conditional r:", retention)
print("Contribution CLV & payback:\n", out.round(2))
print("Cohort-weighted CLV12:", round(combined_clv))
print("Cohort-weighted CAC:", combined_cac)
print("Organic sensitivity:", {
    r: round(v) for r, v in org_sensitivity.items()
})
```

### 12.1. Giải thích output của Python

- `counts` phải có đúng Organic `[500,450,405]` và Paid `[500,400,320]`, không tạo thêm khách chỉ vì nhiều kỳ thanh toán.
- `events.groupby(...).mean()` cho ra contribution/account-month **trong người còn đang trả phí**; CLV từ signup vẫn nhân thêm **xác suất sống sót `r^t`**, tránh survivor bias.
- `observed_pv` của M0–M2 lấy **dòng tiền đã có**; vì số liệu dựng đúng r hằng nên khớp `model_3`. Với dữ liệu thật, chênh giữa mô hình và observed là một tín hiệu cần kiểm tra.
- `clv12` là giá trị **dự báo theo mô hình từ M0**, không phải số tiền đã thu trong ba tháng.
- `clv12_to_cac` dùng contribution trước CAC chia CAC; `net12` trừ CAC một lần. Nếu margin đã trừ acquisition incentive, phải cập nhật policy để không trừ lặp.
- `payback_months=6` của Paid nghĩa là đủ **sáu kỳ M0–M5**, không có nghĩa mọi khách Paid đều đạt hoàn vốn sau năm tháng.

**Giới hạn code:** chưa xử lý nguồn refunds thật, refunds trễ, churn/rejoin, multi-subscription accounts, variable costs theo usage, currency conversion, missing-not-at-random hay xác suất theo từng tenure. Dùng nó làm **baseline đối soát**, không triển khai sản xuất khi chưa kiểm dữ liệu và metric contract.

## 13. R cơ bản: tính lại 1.000 account, retention và contribution CLV

Đoạn R dưới dùng **base R**; không tải file và không dùng random sample. Các số liệu, đơn vị VND và tháng M0–M2 giữ đúng như Python.

```r
snapshot <- as.POSIXct(
  "2026-12-15 12:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
first_paid_at <- as.POSIXct(
  "2026-10-01 00:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
d <- 0.01

cfg <- data.frame(
  channel=c("Organic","Paid"),
  n0=c(500L,500L),
  n1=c(450L,400L),
  n2=c(405L,320L),
  revenue=c(200000,200000),
  variable_cost=c(80000,100000),
  cac=c(120000,350000),
  stringsAsFactors=FALSE
)

# 1. Tạo account-level cohort 1000 tài khoản.
accounts <- do.call(rbind, lapply(seq_len(nrow(cfg)), function(i) {
  z <- cfg[i, ]
  data.frame(
    account_id=sprintf("%s-%04d", substr(z$channel,1,1),
                       seq_len(z$n0)),
    channel=z$channel,
    first_paid_at=first_paid_at,
    stringsAsFactors=FALSE
  )
}))
stopifnot(
  nrow(accounts)==1000,
  !anyDuplicated(accounts$account_id)
)

# 2. Dựng bảng billing M0/M1/M2 bằng tập active lồng nhau.
# M0: 01/10/2026; M1: 01/11; M2: 01/12.
month_dates <- as.POSIXct(
  c("2026-10-01 00:00:00",
    "2026-11-01 00:00:00",
    "2026-12-01 00:00:00"),
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
tx <- do.call(rbind, lapply(seq_len(nrow(cfg)), function(i) {
  z <- cfg[i, ]
  n_by_month <- c(z$n0,z$n1,z$n2)
  do.call(rbind, lapply(0:2, function(t) {
    account_ids <- sprintf(
      "%s-%04d", substr(z$channel,1,1),
      seq_len(n_by_month[t+1])
    )
    data.frame(
      transaction_id=paste0(account_ids,"-M",t),
      account_id=account_ids,
      channel=z$channel,
      month=t,
      paid_at=month_dates[t+1],
      revenue_vnd=z$revenue,
      variable_cost_vnd=z$variable_cost,
      stringsAsFactors=FALSE
    )
  }))
}))
stopifnot(
  nrow(tx)==2575,
  !anyDuplicated(tx$transaction_id),
  all(tx$paid_at+7*24*3600 <= snapshot)
)

# 3. Đếm distinct active account theo channel, month.
observed_counts <- aggregate(
  account_id ~ channel + month,
  data=tx, FUN=function(x) length(unique(x))
)
counts <- xtabs(account_id ~ channel + month,
                data=observed_counts)
counts <- counts[c("Organic","Paid"),c("0","1","2")]
stopifnot(
  all(as.integer(counts["Organic",])==c(500L,450L,405L)),
  all(as.integer(counts["Paid",])==c(500L,400L,320L))
)

r <- c(
  Organic=(450+405)/(500+450),
  Paid=(400+320)/(500+400)
)
stopifnot(
  abs(r[["Organic"]]-0.90)<1e-12,
  abs(r[["Paid"]]-0.80)<1e-12
)

# 4. Margin giả định theo những account-month còn trả phí.
tx$contribution_vnd <- tx$revenue_vnd - tx$variable_cost_vnd
margin <- tapply(tx$contribution_vnd, tx$channel, mean)
stopifnot(
  margin[["Organic"]]==120000,
  margin[["Paid"]]==100000
)

clv_fixed <- function(m, r, H, d) {
  stopifnot(H>=1, r>=0, r<=1, d>-1)
  m*sum((r/(1+d))^(0:(H-1)))
}
result <- do.call(rbind, lapply(seq_len(nrow(cfg)), function(i) {
  z <- cfg[i, ]
  channel <- z$channel
  m <- margin[[channel]]
  r0 <- r[[channel]]
  clv3 <- clv_fixed(m,r0,3,d)
  clv12 <- clv_fixed(m,r0,12,d)

  # Đối soát PV contribution từ chính dòng billing đã quan sát.
  sub <- tx[tx$channel==channel, ]
  pv_observed <- sum(
    sub$contribution_vnd/(1+d)^sub$month
  )/z$n0
  stopifnot(abs(pv_observed-clv3)<1e-6)

  payback <- which(vapply(1:24,function(H) {
    clv_fixed(m,r0,H,d)>=z$cac
  },logical(1)))[1]
  data.frame(
    channel=channel, r=r0, margin=m,
    clv3=clv3, clv12=clv12,
    cac=z$cac, net12=clv12-z$cac,
    clv_to_cac=clv12/z$cac,
    payback_periods=payback,
    stringsAsFactors=FALSE
  )
}))
stopifnot(
  abs(result$clv12[1]-825656.41)<1,
  abs(result$clv12[2]-451621.48)<1,
  identical(as.integer(result$payback_periods),c(1L,6L))
)

mix_clv12 <- mean(result$clv12)   # 500/500 cohort.
mix_cac <- mean(result$cac)
stopifnot(
  abs(mix_clv12-638638.94)<1,
  mix_cac==235000
)
print(counts)
print(result)
cat("Weighted CLV12:", mix_clv12, "\n")
cat("Weighted CAC:", mix_cac, "\n")
```

**Lưu ý trong R:** `xtabs` lấy **số account duy nhất đã tổng hợp**, không lấy số giao dịch gốc nếu dữ liệu có nhiều invoice cùng tháng. Dữ liệu ví dụ không có duplicate sau chuẩn hóa; với nguồn thực cần audit ID xung đột trước.

## 14. SQL: tạo đúng cohort và risk set trước khi mô hình hóa

Đây là **PostgreSQL minh họa** để trích bảng sống sót M0–M2. Upstream được giả định đã chuẩn hóa:

- `first_paid_accounts` có **một dòng/account mới**, `account_id, first_paid_at, signup_channel`;
- `settled_paid_periods` có **một dòng/account/billing_period** sau dedup, refund policy và đối soát. Không có dòng thì không trả phí ở kỳ đó;
- `billing_period_index` = 0,1,2 được xác định tương ứng M0/M1/M2 theo hợp đồng/thời điểm đầu tiên của mỗi account.

```sql
-- PostgreSQL. Bài dùng cohort bắt đầu 01/10/2026 UTC.
-- :snapshot_utc là TIMESTAMPTZ '2026-12-15 12:00:00+00'.
-- Kiểm nguồn đã hoàn tất 7 ngày sau kỳ M2 trước khi dùng.
WITH cohort AS (
    SELECT account_id, signup_channel
    FROM first_paid_accounts
    WHERE first_paid_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND first_paid_at < TIMESTAMPTZ '2026-10-02 00:00:00+00'
      AND is_eligible = TRUE
),
paid_flags AS (
    SELECT
        a.account_id,
        a.signup_channel,
        MAX(CASE WHEN p.billing_period_index=0 THEN 1 ELSE 0 END)
            AS m0,
        MAX(CASE WHEN p.billing_period_index=1 THEN 1 ELSE 0 END)
            AS m1,
        MAX(CASE WHEN p.billing_period_index=2 THEN 1 ELSE 0 END)
            AS m2
    FROM cohort a
    LEFT JOIN settled_paid_periods p
      ON p.account_id = a.account_id
     AND p.billing_period_index IN (0,1,2)
     AND p.is_successful_paid = TRUE
     AND p.data_finalized_at <= :snapshot_utc
    GROUP BY a.account_id, a.signup_channel
),
by_channel AS (
    SELECT
        signup_channel,
        COUNT(*) AS new_accounts,
        SUM(m0) AS paid_m0,
        SUM(CASE WHEN m0=1 AND m1=1 THEN 1 ELSE 0 END)
            AS paid_m1_continuous,
        SUM(CASE WHEN m0=1 AND m1=1 AND m2=1 THEN 1 ELSE 0 END)
            AS paid_m2_continuous
    FROM paid_flags
    GROUP BY signup_channel
)
SELECT
    signup_channel,
    new_accounts,
    paid_m0, paid_m1_continuous, paid_m2_continuous,
    paid_m1_continuous::numeric / NULLIF(paid_m0,0)
        AS renewal_r01,
    paid_m2_continuous::numeric
        / NULLIF(paid_m1_continuous,0)
        AS renewal_r12,
    (paid_m1_continuous+paid_m2_continuous)::numeric
        / NULLIF(paid_m0+paid_m1_continuous,0)
        AS pooled_renewal_r
FROM by_channel
ORDER BY signup_channel;
```

**Kết quả kiểm tra mong đợi khi dữ liệu khớp bài:** Organic `500,450,405,r=0,90` và Paid `500,400,320,r=0,80`.

### 14.1. Cần thêm gì để tính contribution CLV sản xuất?

SQL trên chỉ dựng **retention risk set**. Một pipeline hoàn chỉnh cần:

1. Một bảng **account-period net contribution** khớp số kỳ, loại trừ giao dịch chưa thu, refund, status reversal và variable costs.
2. Một bảng **CAC by acquisition cohort/channel** có mẫu số account mới và chính sách phân bổ được duyệt.
3. **Watermark/completeness** cho từng billing kỳ; chưa đủ hạn thì không dùng làm churn.
4. Một phiên bản mô hình r/m/d và horizon đã lưu; output **CLV3 observed, CLV12 forecast, net after CAC** tách biệt.
5. Cơ chế xử lý **rejoin, pause, upgrade/downgrade**, nếu business cho phép.
6. Kiểm khả năng tài khoản có nhiều subscription, nhiều currency và bù trừ tiền đúng `account_id + subscription_id`.

**Truy vấn không giải quyết được vấn đề nhận diện causal:** Paid và Organic có thể khác nhau trước signup; kết quả r/CLV theo kênh là **so sánh mô tả**, không phải tác động nhân quả của marketing channel.

### 14.2. Các assert dữ liệu bắt buộc

```text
ACCOUNT COHORT:
  COUNT(*) = COUNT(DISTINCT account_id) = 1.000.
  Organic 500, Paid 500 account mới.

BILLING PERIODS:
  mỗi account/billing_period có tối đa 1 trạng thái paid cuối.
  m0 >= m1_continuous >= m2_continuous.
  không lấy kỳ chưa đến hạn làm hủy.

RENEWAL:
  Organic M1/M0=450/500; M2/M1=405/450.
  Paid M1/M0=400/500; M2/M1=320/400.
  pooled r dùng đúng account-renewal exposure.

ECONOMICS:
  contribution = net revenue − biến phí đúng kỳ.
  CAC không xuất hiện trong monthly contribution nếu
  đã được trừ riêng một lần tại M0.
  Discount monthly dùng cùng quy tắc đầu kỳ.

REPORT:
  CLV3 observed không bị gắn nhãn CLV12 realized.
  M3–M11 có nhãn forecast và mô hình/giả định.
```

## 15. Từ CLV sang quyết định kinh doanh: không bỏ qua nhân quả và giới hạn

### 15.1. Quyết định tăng acquisition spend

Muốn đánh giá chi thêm ngân sách để có khách Paid, cần:

\[
\text{IncrementalNetValue}
\approx\mathrm{IncrementalCLV}_{12}
-\mathrm{IncrementalCAC},
\]

trên **tập khách hàng mới thực sự tạo thêm** do quyết định và theo metric contract phù hợp.

**Lưu ý:** CLV của những account Paid lịch sử không nhất thiết là CLV **incremental** của khách hàng sẽ được mua thêm. Có thể có cannibalization, traffic mix kém dần, cạnh tranh giá và sự khác biệt retention do chiến dịch. Nếu cần đánh giá tác động ngân sách, cân nhắc thử nghiệm theo khu vực/đợt triển khai hoặc thiết kế nâng mức chi có đối chứng, kiểm mức doanh thu/giá trị biên ở quần thể ảnh hưởng.

### 15.2. Quyết định cải thiện retention

Giả sử ý tưởng giảm churn Paid từ `h=20\%` xuống `h=15\%`, tương đương `r=80\%→85\%`, nhưng **chưa có A/B evidence**. Mô hình dự báo:

\[
\Delta\mathrm{CLV}_{12}
=\mathrm{CLV}_{12}(m=100.000,r=0,85,d=0,01)
-\mathrm{CLV}_{12}(100.000,0,80,0,01).
\]

Đây chỉ là **scenario planning**, không phải uplift đã chứng minh. Trong thử nghiệm thực, nên random ở một điểm **trước can thiệp**, theo account hoặc cluster phù hợp, rồi đo:

- **Primary:** retention ở kỳ renewal hoặc contribution CLV **đủ hạn** trong quần thể được phân (ITT), tùy thời gian và khả năng đo.
- **Secondary:** first-value activation, feature adoption, failed renewal recovery, satisfaction.
- **Guardrails:** opt-out, spam complaints, refunds, support load, latency, accessibility, churn ở nhóm khác, chi phí tạo giá trị.
- **Khoảng theo dõi:** đủ để thấy renewal/CLV proxy chín; không thay mục tiêu sau khi thấy biểu đồ.

Không nên coi **“người nhận reminder và vẫn ở lại lâu hơn”** là nhân quả: người được gửi reminder có thể là nhóm active sẵn, dẫn đến **selection bias**.

### 15.3. Quyết định về sản phẩm có margin khác nhau

Một tính năng “premium support” có thể tăng retention nhưng đồng thời tăng chi phí phục vụ. Chỉ tối ưu retention `r` có thể đẩy đội tối ưu một **proxy**.

Ví dụ:

```text
Baseline Paid:
  r=80%, margin/account-month=100.000 VND.

Can thiệp giả định:
  r=85%, margin giảm còn 85.000 VND
  vì chi phí hỗ trợ tăng.

Hai thành phần r và m đổi ngược chiều.
Phải so CLV12 đầy đủ và guardrails,
không tuyên bố "r tăng 5pp ⇒ lợi nhuận chắc tăng".
```

Nếu cần quyết định tăng giá, giảm chi phí hoặc tặng ưu đãi, hãy dự báo **cả retention, net revenue và variable costs** bằng kịch bản thống nhất.

### 15.4. Một memo có thể gửi trưởng nhóm

> **Phát hiện đã quan sát:** cohort trả phí mới có 500 Organic và 500 Paid; Organic còn 450/405 người ở M1/M2, Paid còn 400/320. Tỷ lệ renewal có điều kiện là 90% và 80% trong hai transition đã quan sát.  
> **Dự báo theo giả định:** với margin 120.000/100.000 VND, discount 1% mỗi kỳ và r giữ nguyên tới M11, CLV12 trước CAC khoảng **826 nghìn VND Organic** và **452 nghìn VND Paid**; phần sau M2 là dự báo.  
> **Kinh tế đơn vị:** CAC giả định 120 nghìn/350 nghìn VND, nên net after CAC khoảng 706 nghìn/102 nghìn VND. Kênh Paid có ít vùng đệm hơn, nhưng không thể suy ra kênh Paid gây churn hoặc nên dừng chi tiêu ngay.  
> **Khuyến nghị:** đối soát billing/costs; backtest trên nhiều cohort đã đủ 12 kỳ; cập nhật retention theo tenure và báo kịch bản r/m/d; kiểm cơ chế thất bại gia hạn hoặc chưa đạt giá trị đầu trước khi chạy thí nghiệm retention và trước quyết định tăng ngân sách.

Đây là **khuyến nghị có điều kiện**, không phải dự đoán chắc chắn hay quy tắc đầu tư tự động.

## 16. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Tại sao nguy hiểm? | Cách làm đúng |
|:--|:--|:--|
| **Revenue LTV = profit** | Không trừ variable costs, refunds, support. | Báo rõ revenue LTV và contribution CLV. |
| **Trừ CAC vào margin rồi tiếp tục trừ lần nữa** | Double counting, giá trị bị thấp giả. | Chốt policy: CLV trước CAC, CAC riêng. |
| **Chỉ tính khách còn active đến M2** | Survivorship bias; bỏ người churn sớm. | Từ cohort signup gốc, mọi người vào mẫu số M0. |
| **M3 chưa tới hạn thì điền 0** | Right-censoring gây CLV thấp giả. | Đánh nhãn forecast/pending và đủ watermark. |
| **Coi M2/M0 là retention tháng** | Survival qua hai bước bị nhầm thành conditional renewal. | `r_t=N_{t+1}/N_t`; `S_t=N_t/N_0`. |
| **Lấy 85% retention chung dùng cho mọi kênh** | Paid/Organic có survival và CAC khác. | Segmentation hoặc mô hình có covariates. |
| **r giữ mãi mà không test** | 2 tháng chưa đủ chắc cho 12 tháng. | Backtest cohort cũ, sensitivity, tenure effects. |
| **Đếm invoice retry như payment mới** | Phình doanh thu và số active. | Dedup ID, đối soát status backend. |
| **Dùng cookie làm người** | Gộp máy dùng chung hoặc tách đa thiết bị. | Account/contract ID đáng tin, audit identity. |
| **Gộp account có nhiều subscription sai grain** | Mẫu số/margin sai. | Chốt account vs subscription, join đúng ID. |
| **Lấy no-transaction = churn cho marketplace** | Có thể người dùng chỉ mua không thường xuyên. | Non-contractual purchase model phù hợp. |
| **Lấy ARPU hiện tại nhân “tuổi đời trung bình”** | Thiếu chiết khấu, margin, churn theo tenure. | Dòng tiền kỳ vọng theo thời gian. |
| **Đánh đổi margin lấy retention nhưng không xét economics** | r tăng chưa chắc CLV tăng. | Dự báo đồng thời m và r, đọc contribution. |
| **Dùng dữ liệu tương lai làm feature lúc signup** | Look-ahead leakage, backtest đẹp giả. | Khóa as-of, tách training/validation theo thời gian. |
| **CLV12 forecast bị gọi là đã thu** | Người đọc tưởng cash đã về. | Tách realized M0–M2 và forecast M3–M11. |
| **Lấy historical CAC làm marginal CAC khi scale** | Thị trường/cơ cấu traffic khác. | Đo incremental CAC hoặc phân tích độ nhạy. |
| **CLV/CAC cao ⇒ tự động tăng spend** | Bỏ qua quy mô, cash, rủi ro và causal effect. | Xét economics biên, backtest, guardrails. |
| **Báo số CLV từng đồng nhưng chỉ 2 renewal** | Precision giả, bất định cao. | Làm tròn, nêu scenario/CI nếu có căn cứ. |
| **Một mô hình chung mọi cohort** | Bỏ seasonality và dịch chuyển sản phẩm. | Phân rã và kiểm stability qua nhiều kỳ. |

### 16.1. Kiểm tra logic theo thứ tự

1. **Cohort:** 1 dòng/account signup hợp lệ, định nghĩa kênh tại signup.
2. **Maturity:** mọi kỳ renewal được dùng đã tới hạn và source hoàn tất.
3. **Revenue:** invoice paid thành công; refunds/credits/chargebacks theo policy.
4. **Costs:** biến phí đúng account-period; CAC tách riêng, không trừ trùng.
5. **Retention:** renewal có điều kiện theo risk set và survival theo M0.
6. **Discount:** cashflow timing và `d` cùng đơn vị kỳ.
7. **Model:** r/m constant hay theo tenure, active/churn/rejoin có hợp lệ?
8. **Validation:** observed vs fitted trên kỳ đã thấy; out-of-time backtest khi đủ horizon.
9. **Sensitivity:** horizon, r, m, d, CAC và cơ cấu kênh.
10. **Decision:** kết quả có phân biệt dự báo/mô tả/nhân quả, rủi ro và cơ hội học thêm?

## 17. Bài tập tự kiểm tra: CLV của hai nhóm thuê bao mới

**Tình huống độc lập** với cohort 1.000 khách của bài: một công cụ dịch vụ có **hai nhóm X và Y**, mỗi nhóm **100 tài khoản bắt đầu trả phí tại M0**. Hai renewal đầu M1/M2 đã đủ theo dõi và dữ liệu billing được xác nhận.

| Thuộc tính | **Nhóm X** | **Nhóm Y** |
|:--|--:|--:|
| **Tài khoản trả phí M0** | **100** | **100** |
| **Còn trả phí M1** | **80** | **90** |
| **Còn trả phí M2** | **64** | **81** |
| Doanh thu mỗi account-month active | **90.000 VND** | **120.000 VND** |
| Variable cost mỗi account-month active | **40.000 VND** | **40.000 VND** |
| CAC/account mới tại M0 | **100.000 VND** | **180.000 VND** |

Giả định **contractual, không reactivation**, contribution hằng tháng cho account active, thu phí đầu mỗi tháng, `d=1\%` mỗi tháng, horizon chính **H=6 kỳ M0–M5**. M3–M5 **chưa có dữ liệu**, dùng mô hình `r` hằng bằng retention quan sát. Không đánh đồng đây là kết quả thực đã thu.

**Câu hỏi:**

1. Tính contribution margin `m_X,m_Y` và retention có điều kiện M0→M1, M1→M2; khác gì với survival M2/M0?
2. Ước lượng `r` cho từng nhóm từ số lượt renewal có nguy cơ: `(N_1+N_2)/(N_0+N_1)`. Tính churn có điều kiện.
3. Viết công thức contribution CLV6 có chiết khấu 1%/tháng cho X và Y. Tính CLV6 làm tròn VND.
4. Tính PV contribution **đã quan sát** M0–M2 cho mỗi nhóm. CLV3 có bằng CLV6 không? Phần còn lại là gì?
5. Tính `CLV6−CAC`, `CLV6/CAC` và kỳ hoàn vốn theo PV kỳ vọng. Kết luận nào được phép nói? Kết luận nào không?
6. Nếu người phân tích gọi `64/100=64\%` là “retention tháng M1→M2” của X, hãy sửa.
7. Nếu nguồn billing của cohort đăng ký tuần trước chưa tới hạn M1, có được gán họ churn không?
8. Nếu X là Organic còn Y là Paid, có thể kết luận “Paid tạo ra CLV cao hơn **do** marketing channel” không? Cần dữ liệu/thiết kế gì?
9. Viết đề xuất 2–4 câu nêu **phát hiện, giả định dự báo, giới hạn và bước kiểm chứng tiếp theo**.

### 17.1. Đáp án tự đối chiếu

**1. Margin và survival:**

```text
m_X = 90.000 − 40.000 = 50.000 VND/kỳ active.
m_Y = 120.000 − 40.000 = 80.000 VND/kỳ active.

X:
  r01 = 80/100 = 80%.
  r12 = 64/80  = 80%.
  S2  = 64/100 = 64% = 0,8².

Y:
  r01 = 90/100 = 90%.
  r12 = 81/90  = 90%.
  S2  = 81/100 = 81% = 0,9².
```

**2. Pooled renewal và churn:**

```text
X: (80+64)/(100+80) = 144/180 = 80%, churn 20%.
Y: (90+81)/(100+90) = 171/190 = 90%, churn 10%.
```

**3. CLV6 theo dự báo r cố định, discount 1%:**

\[
\mathrm{CLV}_{6,X}
=50.000\sum_{t=0}^{5}\left(\frac{0,80}{1,01}\right)^t
\approx181.090\;\mathrm{VND}.
\]

\[
\mathrm{CLV}_{6,Y}
=80.000\sum_{t=0}^{5}\left(\frac{0,90}{1,01}\right)^t
\approx366.802\;\mathrm{VND}.
\]

**4. Ba kỳ đã thấy:**

```text
X CLV3 observed PV:
  50.000 + 40.000/1,01 + 32.000/1,01²
  ≈ 120.973 VND/account.

Y CLV3 observed PV:
  80.000 + 72.000/1,01 + 64.800/1,01²
  ≈ 214.810 VND/account.
```

CLV3 **không bằng** CLV6. M3–M5 của CLV6 là **đóng góp tương lai dự báo theo mô hình**, không phải tiền đã thu, cũng không mặc định bằng 0.

**5. Net value và ratio:**

| Chỉ số | X | Y |
|:--|--:|--:|
| **CLV6 contribution trước CAC** | **181.090 VND** | **366.802 VND** |
| CAC | **100.000 VND** | **180.000 VND** |
| **CLV6−CAC** | **81.090 VND** | **186.802 VND** |
| **CLV6/CAC** | **1,81×** | **2,04×** |
| **Payback theo PV kỳ vọng** | **M0–M2 (3 kỳ)** | **M0–M2 (3 kỳ)** |

Được phép nói: **“Trong mô hình giả định 6 kỳ, nhóm Y có contribution CLV và net after CAC cao hơn X.”** Không được nói rằng **mọi tài khoản Y chắc chắn hoàn vốn sau ba tháng**, rằng tác động của kênh đã được chứng minh nhân quả, hoặc rằng CLV6 đã được thu đủ.

**6. Phân biệt survival với renewal:** `64/100=64\%` là survival X **từ M0 đến M2** qua hai lần renewal; tỷ lệ M1→M2 đúng là `64/80=80\%`.

**7. Chưa tới hạn:** giữ trạng thái **censored/chưa đủ theo dõi**, không ghi churn, không đưa vào mẫu số transition M0→M1 đã chín.

**8. Nhân quả:** chỉ có chênh theo nhóm. Người Y có thể khác ý định, gói giá, kênh tuyển, hỗ trợ hoặc địa lý trước khi sử dụng; để kết luận thay đổi marketing channel **gây** CLV cao hơn cần thiết kế can thiệp/rand hoặc nghiên cứu nhân quả phù hợp, cùng chính sách định nghĩa margin và CAC, và kiểm tra selection.

**9. Một câu trả lời tốt:**

> “Trong hai renewal đã hoàn tất, X giữ 80% và Y giữ 90% mỗi kỳ, với margin tương ứng 50.000 và 80.000 VND/tháng active. Giả sử retention và margin tiếp tục ổn định, discount 1% tháng, contribution CLV6 khoảng 181 nghìn VND ở X và 367 nghìn ở Y; phần M3–M5 là dự báo. Chưa thể quy khác biệt này cho kênh acquisition hay khẳng định CLV thực thu. Cần đối soát thêm các cohort lâu năm, chi phí biến đổi và backtest trước khi điều chỉnh ngân sách.”

### 17.2. Python ngắn để người học tự kiểm tra bài tập

```python
from math import isclose

def clv(m, r, horizon, discount):
    return sum(
        m*(r/(1+discount))**t
        for t in range(horizon)
    )

test_groups = {
    "X": {"n": [100,80,64], "m": 50_000, "cac": 100_000},
    "Y": {"n": [100,90,81], "m": 80_000, "cac": 180_000},
}
for name, z in test_groups.items():
    n0, n1, n2 = z["n"]
    r = (n1+n2)/(n0+n1)
    assert isclose(r, n1/n0, rel_tol=1e-12)
    assert isclose(r, n2/n1, rel_tol=1e-12)
    pv3 = clv(z["m"],r,3,.01)
    pv6 = clv(z["m"],r,6,.01)
    payback = next(
        months for months in range(1,20)
        if clv(z["m"],r,months,.01)>=z["cac"]
    )
    print(name, "r",r, "CLV3",round(pv3),
          "CLV6",round(pv6),
          "net6",round(pv6-z["cac"]),
          "ratio",round(pv6/z["cac"],2),
          "payback periods",payback)

assert abs(clv(50_000,.8,6,.01)-181090.23) < 1
assert abs(clv(80_000,.9,6,.01)-366801.54) < 1
assert abs(clv(50_000,.8,3,.01)-120973.43) < 1
assert abs(clv(80_000,.9,3,.01)-214810.31) < 1
```

## 18. Checklist trước khi công bố CLV hoặc dùng để ra quyết định

- [ ] Đã chốt **đơn vị** account/subscription/household và thời điểm first paid; không trộn nhiều subscription trong một mẫu số ngầm định.
- [ ] Nêu rõ **revenue LTV** hay **contribution CLV**, và có/không bao gồm CAC.
- [ ] Net revenue có quy tắc refunds, credits, taxes, currency và chargebacks; variable cost được ghi đúng kỳ và đúng account.
- [ ] CAC theo **cohort×channel** có phương pháp phân bổ minh bạch, không trừ hai lần vào margin.
- [ ] M0, M1, … có **thời điểm thanh toán**, timezone và cách ghi nhận đầu/cuối kỳ rõ ràng.
- [ ] Chỉ các kỳ **đã tới hạn và đối soát nguồn** mới đi vào observed retention; kiểm watermark/billing finalization.
- [ ] `r_t=N_{t+1}/N_t` là **conditional renewal**, `S_t=N_t/N_0` là survival; không tráo hai loại tỷ lệ.
- [ ] Một người nhiều giao dịch cùng kỳ được dedup/aggregate, không bị đếm thành nhiều khách.
- [ ] Dữ liệu **chưa đủ horizon** được xử lý như censored/forecast, không tự coi những kỳ tương lai là churn.
- [ ] Mô hình có định nghĩa **contractual vs non-contractual**, churn, pause/rejoin và việc nâng/hạ gói.
- [ ] Đã chốt **horizon H** và monthly discount `d` phù hợp; không dùng CLV vô hạn không kiểm giả định.
- [ ] Công thức CLV áp survival/margin đúng kỳ; phân biệt `t=0` thu đầu kỳ với thu cuối kỳ.
- [ ] Có bảng **observed contribution M0–M2** đối soát với mô hình trước khi dự báo M3–M11.
- [ ] Dự báo retention/margin đã được **backtest out-of-time**, kiểm calibration theo cohort, channel, plan và độ dài tenure.
- [ ] Có **độ nhạy r/m/d/H/CAC**, khoảng bất định khi đủ dữ liệu, và không báo số CLV giả chính xác.
- [ ] Không dùng feature chỉ biết **sau as-of** để dự báo CLV tại signup.
- [ ] Net after CAC và CLV/CAC đi kèm **payback, volume, cash timing, costs và rủi ro**; không áp quy tắc ratio máy móc.
- [ ] Không diễn giải Organic/Paid CLV khác nhau như **tác động nhân quả của channel** khi chưa có thiết kế phù hợp.
- [ ] Quyết định tăng acquisition spend phân biệt **average CAC lịch sử** với **incremental CAC/CLV biên**.
- [ ] Các khuyến nghị retention có hypothesis, evidence, primary outcome đúng hạn, ITT và guardrails nếu thử nghiệm A/B.
- [ ] Báo cáo ghi **snapshot, metric version, nguồn dữ liệu, assumptions, code, chủ sở hữu và thời điểm cập nhật** để có thể tái chạy.

**Ghi nhớ:** Ước lượng customer lifetime value đáng tin bắt đầu từ **đúng mẫu khách hàng mới, đúng dòng tiền đóng góp và đúng retention đã đủ thời hạn**, rồi mới dự báo những tháng chưa quan sát. Trong ví dụ, `CLV12` khoảng **826 nghìn VND Organic** và **452 nghìn VND Paid** là **ước lượng theo giả định** retention 90%/80%, margin 120/100 nghìn VND và discount 1%/tháng — **không phải tiền đã thu**. Cần tách CAC, báo độ nhạy, kiểm mô hình trên cohort đủ lâu và tránh suy quan hệ nhân quả chỉ từ sự khác biệt theo kênh. Đó là cách DATA_ANALYTICS biến dữ liệu giá trị khách hàng thành **khuyến nghị có căn cứ, giới hạn rõ ràng và có thể kiểm chứng**.

