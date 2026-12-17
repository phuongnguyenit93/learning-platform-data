# Chốt quy tắc cho dùng thử, giảm giá, quá hạn và hủy có hiệu lực cuối kỳ

## Mục tiêu học tập

Một khách hàng đăng ký thuê bao nhưng chưa hết **dùng thử miễn phí**; khách khác đã thanh toán gói năm; một người có **giảm giá định kỳ**; người khác **quá hạn thanh toán**; một người đã bấm “hủy” nhưng được sử dụng dịch vụ **đến hết kỳ đã trả tiền**. Ở cuối tháng, ai được coi là đang có thuê bao? Ai được đưa vào **MRR**? Khi nào mới tính **churn**, và cần đối soát với invoice, tiền thu thực tế ra sao?

Bài học trong chương **Doanh thu thuê bao** của **DATA_ANALYTICS** hướng dẫn cách **chốt một bộ quy tắc tính toán có thể kiểm tra và lập trình được**. Mục tiêu là chuyển câu hỏi kinh doanh thành một *data contract*, mô hình trạng thái theo thời gian và phép phân tích có thể tái lập bằng SQL/Python/R, không dùng các nhãn trạng thái trong dashboard như những chân lý không cần định nghĩa.

Sau bài này, người học có thể:

1. Phân biệt **trial, paid, discounted, grace/past due, suspended, cancel pending, cancellation effective** theo thời điểm *as-of*.
2. Viết rõ quy tắc **ngày bắt đầu bao gồm, ngày kết thúc loại trừ**; hiểu vì sao bấm hủy cuối kỳ **không đồng nghĩa hủy có hiệu lực ngay**.
3. Tính **MRR danh nghĩa**, **MRR ròng theo giá giảm định kỳ**, **MRR có rủi ro thu tiền**, số thuê bao có quyền sử dụng và số thuê bao đang tạo MRR dương.
4. Chuẩn hóa gói năm về MRR mà **không nhầm MRR với doanh thu kế toán hay tiền mặt đã thu**.
5. Tính đúng tác động của **khuyến mại một lần** khác với **giảm giá lặp lại**, kể cả 100% discount, thời điểm hết hạn và thứ tự áp dụng.
6. Đặt quy tắc đối với invoice quá hạn, **grace period**, khôi phục dịch vụ sau thu tiền, hủy tức thời và hủy có hiệu lực cuối kỳ.
7. Tái tạo một bộ số liệu giả định **13 thuê bao**, chốt MRR ở **hai mốc cách nhau một giây** quanh thời điểm gia hạn: **2.300 → 2.450 nghìn VND**, với bridge **+100 −450 +500 = +150 nghìn VND**.
8. Viết truy vấn SQL, mã Python và R có kiểm tra bất biến, phân tích edge cases và nêu giới hạn của kết quả.

**Phạm vi:** Các gói thuê bao giả định của một nền tảng cho thuê bất động sản. Mọi tên tài khoản, giá, thời điểm và trạng thái bên dưới là **dữ liệu học tập tự dựng**, không phải chính sách hay số liệu thực tế của doanh nghiệp. Không có `PRACTICE_CONTEXT` bổ sung được giao. Bài xây dựng **một chính sách đo lường minh họa**, không tuyên bố đó là chuẩn kế toán hay là cách mọi công ty SaaS đều dùng.

## 1. Vì sao phải chốt quy tắc trước khi lập dashboard?

### 1.1. Một thuê bao có nhiều loại trạng thái đồng thời

Ví dụ một người đã mua gói trả phí và đồng ý giữ quyền truy cập tới ngày 01/11:

- **Contract:** đăng ký còn hiệu lực đến hết chu kỳ.
- **Billing:** có thể đã thanh toán hoặc đang chờ thu nợ.
- **Entitlement:** có/không được truy cập tính năng theo chính sách.
- **Cancellation intent:** đã yêu cầu hủy, nhưng ngày hủy có thể ở tương lai.
- **Commercial run rate:** một phần hoặc toàn bộ giá gói được tính vào MRR theo quy ước.

Một cột `subscription_status` duy nhất như `active` có thể **không đủ** cho tất cả KPI. Nếu dùng nó để tính MRR, số người có quyền sử dụng và số người đã trả tiền, ba bảng có thể mâu thuẫn.

**Thiết kế tốt:** lưu **các sự kiện và mốc thời gian bất biến**; từ đó tính những trạng thái khác nhau **tại một thời điểm as-of**. Không viết lại thời điểm quá khứ bằng trạng thái hiện tại.

### 1.2. Các số đo cần phân biệt

| Chỉ số | Câu hỏi trả lời | Có phải số tiền thu trong tháng? |
|---|---|---|
| **List/nominal MRR** | Giá gói quy đổi tháng trước giảm giá định kỳ là bao nhiêu? | **Không** |
| **Net contracted/eligible MRR** | Với chính sách điều kiện và recurring discounts, run rate tại snapshot là bao nhiêu? | **Không** |
| **At-risk MRR** | Bao nhiêu MRR đang nằm trong grace do thanh toán quá hạn? | **Không**; chỉ là phần trong MRR có rủi ro |
| **Recognized revenue** | Doanh thu được công nhận trong khoảng kế toán nào? | **Không nhất thiết** |
| **Invoice amount** | Đã lập hóa đơn/ghi khoản phải thu bao nhiêu? | **Không** |
| **Cash collected** | Đã nhận tiền thực tế bao nhiêu trong khoảng thời gian? | **Có**, theo định nghĩa dòng tiền |
| **Subscriber entitlement** | Bao nhiêu hợp đồng/tài khoản được cấp quyền truy cập? | **Không phải tiền** |
| **Monetizing subscriptions** | Có bao nhiêu thuê bao có `net_MRR>0`? | **Không bằng số invoice đã thanh toán** |
| **Scheduled cancellation MRR** | Bao nhiêu run rate có nguy cơ mất vào kỳ tiếp theo do đã đặt lịch hủy? | **Chưa phải churn hiện tại** |

**MRR không phải một chuẩn kế toán bắt buộc:** đây là chỉ số quản trị với công thức phải được công bố. Một doanh nghiệp có thể đặt *committed MRR*, *billed MRR* và *recoverable MRR* khác nhau; **không so hai hệ thống có quy tắc khác nhau như cùng một metric**.

### 1.3. Những câu hỏi cần chốt trước khi triển khai

1. Trial có quyền sử dụng nhưng chưa trả tiền: **có tính vào MRR không?**
2. Giảm giá một lần trên hóa đơn đầu: **có làm thay đổi run rate lâu dài không?**
3. Giảm giá lặp lại 20% trong ba kỳ: **dùng giá gốc hay giá sau giảm trong net MRR?**
4. Invoice quá hạn nhưng khách còn 7 ngày grace: **MRR được giữ, treo hay loại?**
5. Quá hạn hết grace: **mốc nào khiến MRR về 0?**
6. Hủy vào ngày 15, vẫn dùng hết đến ngày 01 tháng sau: **churn tháng nào?**
7. Gói năm trả 1,2 triệu trước: **MRR là 1,2 triệu hay 100 nghìn?**
8. Thuê bao có **recurring discount 100%**: được quyền sử dụng nhưng có là khách tạo doanh thu không?
9. Nếu refund hoặc restore đến muộn: **bản báo cáo as-of được version thế nào?**

Mỗi câu hỏi cần có **quy tắc rõ, thời điểm hiệu lực, test case và người sở hữu quyết định**. Nếu hai nhóm sản phẩm và tài chính áp hai bộ quy tắc khác nhau, giải pháp không phải là “chỉnh dashboard cho giống nhau” mà là **công bố định nghĩa và mục đích từng KPI**.

## 2. Bộ quy tắc chuẩn minh họa của bài

### 2.1. Quy ước thời gian

Trong toàn bộ ví dụ chính:

- Múi giờ nghiệp vụ: **Asia/Ho_Chi_Minh**, UTC+07.
- Mỗi giai đoạn hiệu lực theo khoảng **đóng–mở**: `[start_at,end_at)`.
- Một thuê bao được tính ở thời điểm `t` nếu đã bắt đầu (`t>=start_at`) và chưa chấm dứt (`end_at` rỗng hoặc `t<end_at`).
- **Đúng tại `end_at`** thì trạng thái hiệu lực trước đó **đã kết thúc**.
- Mọi timestamp trong code là **timestamp có offset/múi giờ**, không là chuỗi ngày được so sánh từ điển.
- `requested_at` thể hiện **ý định người dùng**, còn `effective_at` quyết định **hiệu lực trong tính KPI**.

Với thanh toán quá hạn, phép tính grace dùng **7×24 giờ** kể từ `past_due_at`. Trong ví dụ UTC+07 không có đổi giờ mùa hè. Nếu hệ thống dùng ngày lịch nghiệp vụ hoặc timezone có DST, phải chốt công thức riêng thay vì mặc định mọi khái niệm “7 ngày” giống nhau.

### 2.2. Trial chưa chuyển đổi: quyền truy cập không đồng nghĩa MRR

**Chính sách TRIAL:**

- Khách được quyền thử trong `[trial_start_at,trial_end_at)` theo điều kiện trial.
- **MRR = 0** khi chưa có `paid_effective_at` hợp lệ.
- Trial hết hạn **không tự biến thành paid** chỉ vì một timer chạy hết.
- Trial chỉ chuyển sang paid khi có sự kiện **kích hoạt trả phí hợp lệ** theo policy (ví dụ payment confirmed và entitlement chuyển sang paid).
- Nếu trial hết hạn mà không có paid activation, gắn `TRIAL_EXPIRED` và **không tính new paid MRR**.

Ví dụ: trial hết hạn **01/11 00:00** nhưng người dùng không xác nhận gói trả phí: tại **31/10 23:59:59** là trial, tại **01/11 00:00** là trial expired; MRR vẫn **0** ở cả hai bên.

**Không dùng biến `trial_end_at` làm `paid_start_at`** nếu chưa có điều kiện chuyển đổi trả phí được chứng minh.

### 2.3. Paid subscription: phí chu kỳ và MRR quy đổi

Với gói thu `P` mỗi `L` tháng, nominal MRR:

\[
\boxed{\operatorname{ListMRR}=\frac{P}{L}}.
\]

Ví dụ:

- Gói tháng 300.000 VND/1 tháng → list MRR **300.000 VND**.
- Gói năm 1.200.000 VND/12 tháng → list MRR **100.000 VND**.

**Không đưa cả hóa đơn năm 1.200.000 vào MRR tại tháng thu.** Tiền có thể thu trước, còn MRR là **run rate quy đổi tháng**. Việc ghi nhận doanh thu kế toán của gói năm cần phân bổ theo thời gian/nghĩa vụ cung cấp dịch vụ theo chính sách phù hợp, có thể **khác phép lấy 1/12** trong từng tháng lịch.

### 2.4. Giảm giá lặp lại và giảm giá một lần

Đối với **giảm giá lặp lại theo tỷ lệ `d`**, có hiệu lực ở `[discount_start_at,discount_end_at)`:

\[
\boxed{
\operatorname{NetMRR}(t)
=\operatorname{ListMRR}(1-d)
},\qquad 0\le d\le1.
\]

Khi hết cửa sổ giảm giá và gói còn hiệu lực, net MRR trở lại list MRR, **trừ khi có giảm giá mới hoặc thay đổi gói**.

Đối với **giảm giá một lần** như voucher **100.000 VND trên hóa đơn đầu tiên**:

- Là điều chỉnh **invoice/thu tiền** của kỳ được áp dụng.
- **Không giảm MRR lặp lại** trong chính sách minh họa này.
- Có thể ảnh hưởng recognized revenue và số tiền phải thu trong kỳ theo quy tắc kế toán; **không bỏ qua** nó khi đối soát tài chính.

**Không phân loại discount theo tên mã coupon**, mà theo hợp đồng: phạm vi một lần hay lặp lại, thời hạn, tỷ lệ/số tiền, thứ tự áp dụng, cap và điều kiện hợp lệ.

Với **recurring discount 100%**, một subscription có thể còn entitlement nhưng **net MRR = 0**. Vì vậy phải phân biệt **đang có hợp đồng/được dùng dịch vụ** với **đang tạo MRR dương**.

### 2.5. Quá hạn và grace period bảy ngày

Trong chính sách minh họa, một subscription đã trả phí trước đó nhưng khoản gia hạn bị quá hạn:

| Điều kiện ở thời điểm `t` | Entitlement | MRR quản trị | Cờ rủi ro |
|---|---|---|---|
| `t<past_due_at` hoặc không có khoản quá hạn | Theo trạng thái paid | Tính nếu đủ điều kiện | Không có do invoice này |
| `past_due_at<=t<past_due_at+7 ngày` | **Giữ quyền dùng** trong grace | **Vẫn tính net MRR** | **Có: AT_RISK** |
| `t>=past_due_at+7 ngày` và chưa thu được tiền/khôi phục | **Tạm ngưng** | **MRR = 0** | `SUSPENDED` |
| Khoản nợ được xử lý hợp lệ, entitlement được khôi phục | Theo sự kiện reactivation có hiệu lực | Tính lại từ thời điểm khôi phục | Theo chính sách mới |

**Lựa chọn policy quan trọng:** Bài này **giữ MRR trong grace để phản ánh hợp đồng/entitlement còn hoạt động**, nhưng báo riêng `at_risk_mrr`. Doanh nghiệp khác có thể loại past-due ngay khỏi MRR, hoặc có metric “collectible MRR” riêng. **Không trình bày số MRR grace như tiền đã thu hay chắc chắn có thể thu**.

Mốc chấm grace là **end exclusive**. Nếu quá hạn lúc **29/10 00:00**, bảy ngày grace kết thúc **05/11 00:00**; tại đúng 05/11 00:00, MRR = 0 nếu chưa khôi phục.

### 2.6. Hủy tức thời và hủy có hiệu lực cuối kỳ

**Immediate cancellation:**

- `cancel_effective_at` là mốc dừng entitlement.
- Tại `t>=cancel_effective_at`, không tính MRR.
- Refund/proration phải được xử lý **riêng** theo chính sách tài chính.

**Cancel at period end:**

- `cancel_requested_at` là lúc khách bấm hủy.
- `cancel_effective_at` bằng **cuối kỳ đã trả tiền** theo lịch hợp đồng, có thể là đầu kỳ tiếp theo.
- Trong `[requested_at,effective_at)`, subscription có thể mang nhãn **CANCEL_PENDING**, **vẫn có entitlement** và **vẫn tính MRR** nếu không bị các điều kiện khác loại.
- Từ **đúng `effective_at` trở đi**, subscription chấm dứt; **MRR về 0**.

Ví dụ:

| Event | Timestamp +07 | Ý nghĩa |
|---|---|---|
| Khách yêu cầu hủy | **15/10 12:00** | `cancel_requested_at` |
| MRR snapshot cuối tháng | **31/10 23:59:59** | Vẫn trong kỳ: **được tính MRR** |
| Ngày kỳ mới bắt đầu | **01/11 00:00** | `cancel_effective_at`: **MRR = 0** |

**Không tính churn MRR vào ngày 15/10 nếu chính sách là hủy cuối kỳ.** Tuy nhiên vẫn có thể báo **scheduled_to_cancel_mrr** để dự báo rủi ro. Khi đã gửi yêu cầu hủy nhưng có invoice quá hạn, grace hoặc fraud hold, entitlement có thể chịu **quy tắc ưu tiên khác**; cần tính đúng thứ tự ưu tiên, không tự động cho mọi `cancel_pending` MRR dương.

### 2.7. Thứ tự ưu tiên trạng thái

Để xử lý một subscription có nhiều cờ đồng thời, áp quy tắc tại thời điểm `t` theo thứ tự:

1. **Chưa đến `service_start_at`:** `SCHEDULED`, chưa có entitlement/MRR.
2. **Đã đến `cancel_effective_at` hợp lệ:** `CANCELLED`, MRR = 0.
3. **Trial còn trong cửa sổ và chưa kích hoạt trả phí:** `TRIAL`, MRR = 0.
4. **Không có paid activation sau trial hết hạn:** `TRIAL_EXPIRED`, MRR = 0.
5. **Có paid activation nhưng đã quá grace limit mà chưa khôi phục:** `SUSPENDED`, MRR = 0.
6. **Có paid activation và đang trong grace:** `GRACE_AT_RISK`, vẫn được tính net MRR theo chính sách.
7. **Đã yêu cầu hủy cuối kỳ nhưng chưa đến effective end:** `CANCEL_PENDING`, vẫn được tính net MRR.
8. **Có paid activation, không bị loại:** `PAID_ACTIVE`, tính net MRR.

**Quy tắc về các trường đồng thời:** Nếu một thuê bao vừa `cancel_pending` vừa `past_due` trong grace, bài ưu tiên hiển thị `GRACE_AT_RISK` là trạng thái rủi ro hiện tại, nhưng vẫn giữ **hai cờ độc lập** `cancel_pending=true` và `past_due=true` trong kết quả. MRR chỉ được tính **một lần**, không nhân theo số cờ.

### 2.8. Sơ đồ trạng thái và sự kiện

```mermaid
flowchart TD
    A["SCHEDULED — chưa đến service_start"] -->|Trial bắt đầu| B["TRIAL: có entitlement; MRR=0"]
    A -->|Paid activation| C["PAID_ACTIVE: tính net MRR"]
    B -->|Trial kết thúc, không kích hoạt paid| D["TRIAL_EXPIRED: MRR=0"]
    B -->|Thanh toán/kích hoạt paid hợp lệ| C
    C -->|Discount recurring hiệu lực| C
    C -->|Yêu cầu hủy cuối kỳ| E["CANCEL_PENDING: vẫn MRR, dự báo churn"]
    E -->|Đến cancel_effective_at| F["CANCELLED: MRR=0"]
    C -->|Quá hạn thanh toán| G["GRACE_AT_RISK: còn MRR; cờ rủi ro"]
    E -->|Quá hạn thanh toán| G
    G -->|Thu hồi trong grace| C
    G -->|Hết 7 ngày chưa khôi phục| H["SUSPENDED: MRR=0"]
    H -->|Khôi phục hợp lệ| C
    C -->|Hủy tức thời| F
    D -->|Đăng ký mới thành công| C
    F -->|Resubscribe hợp lệ| C
```

**Sơ đồ là một mô hình nghiệp vụ minh họa, không thay event log.** Trong hệ thống thật cần lưu bản ghi reactivation với ngày có hiệu lực, xét trường hợp trial extension, chargeback, nhiều invoices, grace lặp, pause/resume, đổi gói và hoàn tiền để xác định trạng thái theo từng subscription cycle.

## 3. Data contract đủ để tính chính sách

### 3.1. Các thực thể và grain

| Thực thể | Grain hợp lý | Trường chính |
|---|---|---|
| **Subscription** | Một `tenant_id×subscription_id` | `canonical_user_id`, product, plan, service start, cancellation fields |
| **Plan version** | Một plan × effective interval | `price_cycle_vnd`, `billing_interval_months`, currency, price version |
| **Trial interval** | Một trial phase × subscription | `trial_start_at`, `trial_end_at`, conversion/paid activation |
| **Discount** | Một discount rule × scope/interval | `kind=RECURRING_PERCENT/ONE_TIME`, value, `valid_from`, `valid_to` |
| **Invoice** | Một invoice ID | Invoice due, amount, status, payment relation |
| **Payment/settlement** | Một payment/refund event | Amount, settled time, settlement status, source/transaction ID |
| **Cancellation** | Một request/action event | `requested_at`, `effective_at`, mode `IMMEDIATE/PERIOD_END` |
| **State as-of** | Một `subscription_id×as_of_at×policy_version` | normalized list MRR, net MRR, entitlement, risk, lifecycle |

**Không JOIN subscription×discount×invoice×payment raw rồi SUM MRR.** Một subscription có thể có nhiều invoices, discount events hoặc retries; nếu nhân dòng, MRR sẽ bị phồng. Hãy dựng một **subscription snapshot một dòng/ID/as-of**, chọn đúng plan/discount interval rồi mới tổng hợp.

### 3.2. Bốn loại thời gian cần tách

| Cột | Nghĩa | Ví dụ |
|---|---|---|
| `event_at` | Thời điểm sự kiện xảy ra theo nguồn | Khách yêu cầu hủy **15/10 12:00** |
| `effective_at` | Thời điểm sự kiện thay đổi quyền/trạng thái thương mại | Hủy có hiệu lực **01/11 00:00** |
| `ingested_at` | Thời điểm warehouse nhận event | Có thể **sau** event/effective |
| `as_of_at` | Mốc giả định mà báo cáo đang tái tạo | **31/10 23:59:59** hoặc **01/11 00:00** |

Còn `ledger_snapshot_at`/`data_cutoff_at` cho biết **những nguồn dữ liệu đã sẵn có khi chốt báo cáo**. Một event backdated tới 31/10 nhưng ingest ngày 03/11 có thể khiến báo cáo cần **restate**; không nên lặng lẽ thay số quá khứ mà không lưu version.

### 3.3. Quy ước về chiết khấu và số tiền

Mỗi discount được mô tả ít nhất bằng:

- `discount_kind`: `RECURRING_PERCENT`, `RECURRING_FIXED` hoặc `ONE_TIME`.
- `discount_value`: tỷ lệ trong `[0,1]` hoặc số tiền đúng đơn vị.
- `discount_start_at` và `discount_end_at` (**end exclusive**).
- `applies_to_plan_version` và `applies_to_cycle`.
- `stacking_rule` và `max_discount` nếu nhiều ưu đãi.

**Để làm ví dụ số học đơn giản, mỗi subscription toy có nhiều nhất một recurring discount đang hiệu lực tại một thời điểm; chỉ dùng recurring percentage.** Một voucher một lần trên invoice của S03 không ảnh hưởng công thức `net_MRR`. Trong production, giảm giá cố định và stacking cần quy tắc thứ tự, tax và caps, không dùng phép trừ bất kỳ.

### 3.4. Từ entitlement đến MRR đủ điều kiện

Gọi:

\[
L_i(t)=\frac{\operatorname{cycle\_price}_i(t)}
{\operatorname{billing\_interval\_months}_i(t)},
\]

\[
D_i(t)=
\begin{cases}
d_i,& \text{recurring discount đang hiệu lực ở }t,\\
0,& \text{nếu không.}
\end{cases}
\]

Và `E_i(t)\in\{0,1\}` là **MRR eligibility flag** được tính bằng trạng thái phía trên (paid active, cancel pending trước effective date, grace còn hiệu lực).

Khi giá/giảm giá ở đây không âm:

\[
\boxed{
\operatorname{NetMRR}_i(t)
=E_i(t)\,L_i(t)(1-D_i(t))
}.
\]

Tổng toàn bộ scope:

\[
\boxed{
\operatorname{NetMRR}(t)=\sum_i\operatorname{NetMRR}_i(t)
}.
\]

**At-risk MRR** trong chính sách minh họa:

\[
\operatorname{AtRiskMRR}(t)
=\sum_i\mathbf 1\{\operatorname{state}_i(t)
=\operatorname{GRACE\_AT\_RISK}\}
\operatorname{NetMRR}_i(t).
\]

Vì `AtRiskMRR` là **tập con** của `NetMRR`, **không cộng thêm nó** vào tổng MRR lần nữa.

### 3.5. Ba loại số đếm thuê bao

Trong ca này:

1. **`entitled_count`:** số subscription có entitlement thương mại/trial ở thời điểm `t`, kể cả trial và 100% discount; không bao gồm suspended/cancelled/scheduled/trial expired.
2. **`commercial_entitled_count`:** số subscription đã được kích hoạt paid contract, đang đủ điều kiện sử dụng (paid/grace/cancel pending), kể cả recurring discount 100%.
3. **`monetizing_count`:** số subscription có `NetMRR_i(t)>0`.

**Không dùng nhãn `paid_count` mà không định nghĩa.** Một subscription được kích hoạt theo hợp đồng trả phí nhưng hiện được discount 100% có thể nằm trong commercial entitled, song không nằm trong monetizing count. Trial có quyền sử dụng nhưng không có paid activation, nên không nằm trong hai count sau.

## 4. Bộ dữ liệu giả định gồm 13 thuê bao

### 4.1. Hai mốc snapshot cách nhau một giây

Trong bài, so:

\[
t_0=\text{2026-10-31 23:59:59+07},
\]

\[
t_1=\text{2026-11-01 00:00:00+07}.
\]

- `t_0`: snapshot **cuối tháng 10** (*October EOM MRR*).
- `t_1`: snapshot **ngay đầu tháng 11** (*November opening MRR*).

**Hai snapshot cách nhau đúng một giây, không phải hai tháng doanh thu được kiếm ra trong một giây.** Chênh lệch MRR giữa chúng phản ánh các **mốc hiệu lực** đúng tại ngày gia hạn. Nó không đo doanh thu được ghi nhận trong suốt tháng 10 hoặc tháng 11.

Toàn bộ dữ liệu toy có cùng tenant, tiền tệ VND, plan version và policy version; mỗi subscription có một ID duy nhất. Giá trong bảng tính bằng **nghìn VND cho mỗi chu kỳ**. Quy đổi MRR cũng dùng **nghìn VND/tháng**.

### 4.2. Danh sách 13 subscription và hợp đồng

| Subscription | Phí chu kỳ / số tháng | Trạng thái/sự kiện chính | Mốc hiệu lực trong toy |
|---|---:|---|---|
| **S01** | **300 / 1** | Trả phí thông thường | Paid từ **01/10 00:00** |
| **S02** | **500 / 1** | **Recurring discount 20%** | Paid từ 01/10; giảm giá `[01/10 00:00,01/11 00:00)` |
| **S03** | **200 / 1** | Voucher **một lần 100** trên invoice đầu | Paid từ 01/10; voucher không là recurring discount |
| **S04** | **400 / 1** | **Trial chưa chuyển đổi** | Trial `[25/10 00:00,03/11 00:00)` |
| **S05** | **600 / 1** | **Trial đã chuyển paid** | Trial 15/10→25/10; paid effective **25/10 00:00** |
| **S06** | **250 / 1** | **Invoice quá hạn, đang trong grace** | Paid từ 01/10; `past_due_at=29/10 00:00`; grace hết **05/11 00:00** |
| **S07** | **350 / 1** | **Quá hạn đã hết grace** | Paid từ 01/10; `past_due_at=20/10 00:00`; grace hết **27/10 00:00** |
| **S08** | **450 / 1** | **Yêu cầu hủy cuối kỳ** | Paid từ 01/10; yêu cầu **15/10 12:00**; hủy hiệu lực **01/11 00:00** |
| **S09** | **150 / 1** | **Hủy tức thời đã hiệu lực** | Paid từ 01/09; hủy hiệu lực **10/10 00:00** |
| **S10** | **1.200 / 12** | Trả trước gói năm | Paid từ 01/10; `1.200/12=100` MRR |
| **S11** | **300 / 1** | **Recurring discount 100% không có ngày kết thúc** | Paid contract từ 01/10; net MRR **0** |
| **S12** | **500 / 1** | **Lên lịch bắt đầu ở kỳ mới** | Service/paid effective **01/11 00:00** |
| **S13** | **180 / 1** | **Trial kết thúc, không chuyển paid** | Trial `[20/10 00:00,01/11 00:00)`; không có paid activation |

Các mốc không nêu giờ đều là **giờ +07**. S04 và S13 **không có paid activation** trong dữ liệu được chốt. S06/S07 **không có sự kiện thu hồi nợ hoặc khôi phục** trước `t_1`. S08 không có phản hồi rút yêu cầu hủy. S11 có entitlement thương mại nhưng được discount định kỳ 100%; chưa được phép gọi là người đã trả tiền thực tế.

### 4.3. Trạng thái và MRR ở hai mốc

| ID | Trạng thái `t_0` | Net MRR `t_0` (nghìn VND) | Trạng thái `t_1` | Net MRR `t_1` | Vì sao? |
|---|---|---:|---|---:|---|
| **S01** | `PAID_ACTIVE` | **300** | `PAID_ACTIVE` | **300** | Gói tháng không giảm giá |
| **S02** | `PAID_ACTIVE` | **400** | `PAID_ACTIVE` | **500** | Discount 20% **hết ở `t_1`** |
| **S03** | `PAID_ACTIVE` | **200** | `PAID_ACTIVE` | **200** | Voucher một lần **không trừ vào MRR** |
| **S04** | `TRIAL` | **0** | `TRIAL` | **0** | Trial còn tới 03/11 |
| **S05** | `PAID_ACTIVE` | **600** | `PAID_ACTIVE` | **600** | Trial đã chuyển paid từ 25/10 |
| **S06** | `GRACE_AT_RISK` | **250** | `GRACE_AT_RISK` | **250** | Chưa hết bảy ngày grace |
| **S07** | `SUSPENDED` | **0** | `SUSPENDED` | **0** | Grace hết 27/10, chưa khôi phục |
| **S08** | `CANCEL_PENDING` | **450** | `CANCELLED` | **0** | Hủy có hiệu lực đúng `t_1` |
| **S09** | `CANCELLED` | **0** | `CANCELLED` | **0** | Hủy tức thời từ 10/10 |
| **S10** | `PAID_ACTIVE` | **100** | `PAID_ACTIVE` | **100** | Annual `1.200/12` |
| **S11** | `PAID_ACTIVE` | **0** | `PAID_ACTIVE` | **0** | Discount định kỳ 100% |
| **S12** | `SCHEDULED` | **0** | `PAID_ACTIVE` | **500** | Paid bắt đầu đúng `t_1` |
| **S13** | `TRIAL` | **0** | `TRIAL_EXPIRED` | **0** | Trial hết ở `t_1`, không chuyển paid |
| **Tổng** | **13 thuê bao** | **2.300** | **13 thuê bao** | **2.450** | **+150 nghìn VND** |

Hai phép cộng cần có khả năng kiểm tra độc lập:

\[
\begin{aligned}
\operatorname{MRR}(t_0)
&=300+400+200+600+250+450+100\\
&=\boxed{2.300\text{ nghìn VND/tháng}},
\end{aligned}
\]

\[
\begin{aligned}
\operatorname{MRR}(t_1)
&=300+500+200+600+250+100+500\\
&=\boxed{2.450\text{ nghìn VND/tháng}}.
\end{aligned}
\]

**Đổi ra VND:** `MRR(t_0)=2.300.000 VND/tháng`, `MRR(t_1)=2.450.000 VND/tháng`. **Không** viết MRR 2.300 VND hay doanh thu đã thu 2,45 triệu trong một giây.

### 4.4. Bridge MRR qua ranh giới gia hạn

Ở `t_0`:

- S02 đang discount 20%, nên MRR **400**.
- S08 đang chờ hủy cuối kỳ, nên MRR **450**.
- S12 chưa bắt đầu, nên MRR **0**.

Đúng tại `t_1`:

- **S02: +100** do discount recurring hết hiệu lực (400→500).
- **S08: −450** do cancel at period end có hiệu lực (450→0).
- **S12: +500** do paid activation bắt đầu (0→500).
- S13 trial hết nhưng MRR **0→0**, nên **không có tác động tiền**.

\[
\boxed{
\Delta\operatorname{MRR}
=100-450+500
=+150\text{ nghìn VND/tháng}
}.
\]

Tỷ lệ biến động snapshot MRR:

\[
\boxed{
\frac{2.450-2.300}{2.300}
\approx+6{,}52\%
}.
\]

**Không nói “doanh thu tháng 11 đã tăng 6,52%”**. Đây là thay đổi **run rate ở hai thời điểm**. Chưa xét booking, recognized revenue, tỷ lệ thu hồi nợ hay biến động trong toàn tháng.

### 4.5. Bridge khác với chỉ số churn

Trong chính sách này:

- **Scheduled cancellation MRR tại `t_0`:** **450** nghìn (S08).
- **Effective churn MRR do S08 tại `t_1`:** **450** nghìn, vì đúng lúc ấy entitlement kết thúc.
- **Discount expiry uplift:** **100** nghìn (S02), **không phải new subscription MRR**.
- **New paid activation:** **500** nghìn (S12).
- **Trial expiry S13:** giảm số trial, **không tạo revenue churn** vì chưa từng có paid MRR.
- **S07 suspended:** đã có MRR bằng 0 **trước cả hai mốc**, nên **không được trừ lại** 350 trong bridge `t_0→t_1`.

**Không dùng một nhãn “churn” cho tất cả các chuyển trạng thái**. Hủy cuối kỳ, hết grace, hết trial và hết discount có logic và ảnh hưởng tài chính khác nhau.

### 4.6. List MRR trước discount, net MRR và MRR rủi ro

Ở `t_0`, các subscription thương mại đủ điều kiện là S01, S02, S03, S05, S06, S08, S10, S11. List MRR (nghìn VND):

\[
300+500+200+600+250+450+100+300
=\boxed{2.700}.
\]

Recurring discount:

- S02: `500×20\%=100`.
- S11: `300×100\%=300`.

Vậy:

\[
\operatorname{NetMRR}(t_0)
=2.700-100-300=\boxed{2.300}.
\]

Ở `t_1`, S08 ra khỏi tập đủ điều kiện và S12 đi vào:

\[
\operatorname{ListMRR}(t_1)
=2.700-450+500=\boxed{2.750}.
\]

S02 hết discount, chỉ còn S11 giảm 300:

\[
\operatorname{NetMRR}(t_1)
=2.750-300=\boxed{2.450}.
\]

**At-risk MRR:** S06 đang trong grace ở cả hai thời điểm:

\[
\boxed{
\operatorname{AtRiskMRR}(t_0)
=\operatorname{AtRiskMRR}(t_1)
=250\text{ nghìn VND/tháng}
}.
\]

**Đây là phần 250 đã nằm trong 2.300/2.450**, không cộng thêm. Nếu cần metric phụ `NetMRRExcludingGrace`, các số sẽ là **2.050** và **2.200** nghìn, nhưng **không gọi chúng là tiền chắc chắn thu được**.

### 4.7. Các count không đồng nghĩa nhau

| Chỉ số ở snapshot | `t_0` | `t_1` | Giải thích |
|---|---:|---:|---|
| **Subscription records trong toy** | **13** | **13** | Tổng số bản ghi không tự bằng số đang hoạt động |
| **Commercial entitled** | **8** | **8** | Gồm S11 discount 100% |
| **Monetizing (MRR > 0)** | **7** | **7** | S08 rời và S12 vào đúng `t_1` |
| **Trial entitlement** | **2** | **1** | S13 trial expired ở `t_1` |
| **Total entitlement (commercial + trial)** | **10** | **9** | Chỉ báo quyền truy cập |
| **Grace at risk** | **1** | **1** | S06 |
| **Suspended** | **1** | **1** | S07 |
| **Scheduled cancel pending** | **1** | **0** | S08 chỉ pending trước ngày hiệu lực |
| **MRR (nghìn VND/tháng)** | **2.300** | **2.450** | MRR tăng dù monetizing count không đổi |

**Bẫy thường gặp:** Nếu dashboard chỉ cho biết “7 khách trả tiền” ở cả hai snapshot, người đọc có thể tưởng doanh thu không đổi. Thực tế **tổng MRR tăng** vì S12 vào, S08 ra và discount S02 hết. **Count** và **MRR** là hai khái niệm khác nhau.

### 4.8. Timeline các sự kiện sát ranh giới

```mermaid
flowchart LR
    A["15/10: S08 yêu cầu hủy cuối kỳ"] --> B["31/10 23:59:59: S08 MRR=450, S02=400, S12=0"]
    B --> C["01/11 00:00: S08 hiệu lực hủy, S02 hết discount, S12 bắt đầu"]
    C --> D["01/11 00:00: S08 MRR=0, S02=500, S12=500"]
    D --> E["Nov opening MRR=2.450 nghìn, bridge +150"]
```

**S04 chưa hết trial ngày 01/11; S13 vừa hết trial mà chưa chuyển paid.** Cả hai không tự tạo doanh thu. Trong những hệ thống có sự kiện đồng thời, cần quy định thứ tự hiệu lực theo timestamp và event precedence, không dựa vào thứ tự log nhận được.

## 5. Invoice, cash và recognized revenue không bằng snapshot MRR

### 5.1. S10 trả trước một năm, MRR vẫn là 100 nghìn

S10 có giá gói **1.200.000 VND/12 tháng**. Nếu khách thanh toán một hóa đơn ngay ngày 01/10:

- **Invoice face amount** của giao dịch năm có thể là **1.200.000 VND**.
- **Cash collected** lúc thanh toán có thể là **1.200.000 VND**.
- **MRR quy đổi** theo chính sách bài học: `1.200.000/12=100.000 VND/tháng` ở cả hai snapshot.
- **Recognized revenue** cần xem dịch vụ được cung cấp qua thời gian, chính sách kế toán và các khoản phân bổ; **không mặc định nhận toàn bộ 1,2 triệu vào tháng 10**.

**Không chia tiền thu thực tế trong tháng cho số subscription và gọi là ARPU/MRR nếu chưa khóa metric.**

### 5.2. S03 nhận voucher một lần 100 nghìn

S03 gói tháng **200.000 VND**, voucher một lần **100.000 VND** trên hóa đơn đầu (giả sử điều kiện coupon hợp lệ):

| Metric | Ví dụ S03 |
|---|---|
| List MRR | **200.000 VND/tháng** |
| Net contracted MRR theo chính sách bài | **200.000 VND/tháng** |
| Hóa đơn đầu trước giảm | **200.000 VND** |
| Voucher một lần | **−100.000 VND** |
| Số còn phải thu trên hóa đơn đầu | **100.000 VND** (nếu chưa xét thuế/phí/credit khác) |

**Không có mâu thuẫn giữa net MRR 200 nghìn và hóa đơn đầu 100 nghìn:** chúng là hai chỉ tiêu khác định nghĩa. Tuy nhiên finance phải hạch toán discount đúng; MRR contract run rate không được dùng để che việc invoice thật ít tiền hơn.

### 5.3. S06 đang grace: có MRR nhưng chưa thu được khoản quá hạn

S06 list/net MRR **250.000 VND/tháng** ở cả hai mốc, gắn cờ **AT_RISK**. Khoản gia hạn đang overdue nên:

- **Không coi 250 nghìn là cash collected**.
- Không tự suy recognized revenue sẽ luôn bằng 250 nghìn; cần chính sách kế toán, khả năng thu hồi và nghĩa vụ cung cấp dịch vụ.
- Nếu hết grace chưa khôi phục, `NetMRR` sẽ về 0 theo **policy của bài**, kể cả invoice amount vẫn còn là khoản phải thu.

**MRR nói về run rate tại snapshot; AR/aging nói về khả năng thu tiền; cash nói về dòng tiền.** Không dùng một trường `amount` chung cho ba câu hỏi.

### 5.4. Hủy cuối kỳ không tự tạo refund

S08 yêu cầu hủy **15/10**, có hiệu lực **01/11**:

- Có thể vẫn hưởng dịch vụ trong thời gian đã trả.
- MRR giữ **450.000** ở cuối tháng 10, về 0 ở mở đầu tháng 11.
- **Không tự tạo hoàn tiền ngày 15/10** chỉ vì khách nhấn hủy; refund phụ thuộc điều khoản thanh toán và quyết định xử lý.
- Nếu khách được hoàn tiền sớm hoặc hủy thực sự có hiệu lực ngay, phải cập nhật **sự kiện hiệu lực** và hạch toán theo chính sách tương ứng, không tiếp tục dùng ví dụ cancel-at-EOP.

### 5.5. Không thể suy doanh thu tháng từ hai điểm MRR

Hai trạng thái:

\[
MRR(\text{31/10 23:59:59})=2.300.000,
\]

\[
MRR(\text{01/11 00:00:00})=2.450.000
\]

**không đủ** để suy:

- Invoice tháng 10 là bao nhiêu.
- Tiền đã thu trong tháng 10.
- Doanh thu kế toán tháng 10.
- Net revenue sau refund trong tháng 11.
- Churn rate cả tháng 11.

Để trả lời cần **toàn bộ event-time ledger/contract intervals**, không chỉ hai ảnh chụp. Một khách có thể nâng gói ngày 05, hạ gói ngày 15 và hủy ngày 25, trong khi MRR cuối tháng vẫn bằng đầu tháng; nhiều biến động trong tháng bị ẩn nếu chỉ so snapshots.

## 6. Các quyết định ranh giới và các trường hợp khó

### 6.1. Một giây trước và đúng tại ngày hết kỳ

Với S08:

\[
\operatorname{NetMRR}_{S08}
(\text{31/10 23:59:59})=450.000,
\]

\[
\operatorname{NetMRR}_{S08}
(\text{01/11 00:00:00})=0.
\]

Nếu code dùng `t<=cancel_effective_at` thay vì `t<cancel_effective_at`, **ở đúng 01/11 00:00 S08 sẽ bị tính thừa 450 nghìn**. Đó là lỗi *off-by-one boundary*, đặc biệt dễ xảy ra khi tính bằng cột `DATE` thay vì timestamp.

**Quy tắc duy nhất:** mọi khoảng hiệu lực dạng `[start,end)`; tại `t=end` thì trạng thái trước **không còn hiệu lực**. Cần test cả **t−1 giây**, **t chính xác** và **t+1 giây**.

### 6.2. Hết giảm giá cùng lúc hủy

Giả sử một subscription **vừa hết discount vừa hủy có hiệu lực ở `t_1`**:

- Trước `t_1`: đang hoạt động, tính discount nếu nó còn hiệu lực.
- Tại `t_1`: cancellation đã hiệu lực, **MRR = 0**, bất kể list price hay discount mới.

**Ưu tiên kiểm tra eligibility trước khi tính monetary MRR**. Không được tính một bước “discount expired + uplift” cho subscription đã hủy rồi lại để một số dương rơi vào MRR cuối. Khi xây bridge theo account, dùng chênh **MRR thực của từng ID**; nếu muốn tách drivers chi tiết, phải quy ước thứ tự và tránh hai sự kiện cùng nhận credit cho cùng một khoản tiền.

### 6.3. Hủy cuối kỳ và quá hạn

Một khách có `cancel_effective_at=01/11` nhưng invoice overdue và grace hết từ 27/10:

- Tại 31/10 đã **SUSPENDED**, MRR = 0 do hết grace theo chính sách.
- Tại 01/11 cũng **CANCELLED**, MRR = 0.
- Bridge 31/10→01/11 cho thuê bao ấy là **0**, không phải thêm một khoản churn âm.

**Không trừ MRR hai lần** vì có hai lý do trạng thái trở thành 0. Cần giữ cờ `reason_suspended` và `reason_cancel_effective` để giải thích lifecycle mà không nhân ảnh hưởng tài chính.

### 6.4. Thử hết hạn, chưa thu được tiền

S13 hết trial ở `t_1` và **không có `paid_effective_at`**:

- Trial count từ 1 → 0 đối với S13.
- MRR từ 0 → 0.
- Conversion to paid **không xảy ra**.

**Không chờ xem người dùng có gia hạn tháng sau rồi backfill paid conversion vào ngày trial hết** nếu product thực tế chỉ kích hoạt khi thanh toán thành công. Nếu có chính sách tự chuyển paid khi card authorization và hợp đồng đã cam kết, phải định nghĩa **event chuyển đổi** tương ứng rõ ràng.

### 6.5. Khách có gói thuê bao thương mại nhưng discount 100%

S11:

- Paid contract/entitlement theo hệ thống thương mại: **Có**.
- Recurring discount: **100%**.
- Net MRR: **0**.
- Monetizing subscription: **Không**.
- Cash collected từ khoản recurring fee ở chu kỳ này: có thể **0**.

Nếu dashboard “Active Paid = 8” và “Paying Subscribers = 7”, cả hai có thể đúng **nếu tên và định nghĩa được công bố**. Không sửa dashboard bằng cách loại S11 khỏi mọi số đếm, bởi quyền truy cập của họ vẫn tồn tại.

### 6.6. Quá hạn nhưng sau đó thu được tiền

S07 trong dữ liệu toy **không khôi phục** trước hai snapshot. Nếu ngày 02/11 doanh nghiệp thu hồi khoản nợ và khôi phục:

- Phải ghi **payment settled** và **reactivation effective** có timestamp.
- MRR được tính lại từ **mốc khôi phục theo policy**, có thể khác ngày thanh toán ghi nhận.
- Không mặc định backfill các ngày 27/10–01/11 thành MRR dương chỉ vì một sự kiện tương lai.
- Nếu có chính sách backdated entitlement/revenue, cần version và làm rõ mục đích quản trị, không âm thầm viết lại churn lịch sử.

Trong báo cáo cohort, phân biệt **reactivation** với **new paid acquisition** và **recovery in grace**. Với S06 nếu thanh toán trong grace, số MRR **có thể không thay đổi** vì trong chính sách này MRR đã được giữ xuyên grace; chỉ giảm **at-risk MRR**.

### 6.7. Tạm dừng gói (pause), đổi gói và nhiều subscription/user

Bài toy chưa có `pause` hoặc `plan_change`, nên không tự suy từ các ví dụ:

- Pause vẫn giữ contract nhưng entitlement tạm tắt và MRR có thể về 0 hoặc tiếp tục theo chính sách.
- Upgrade giữa chu kỳ có thể tạo **prorated invoice**, nhưng MRR theo `new plan` từ effective timestamp; hai chỉ tiêu khác nhau.
- Một user có hai subscription song song hợp lệ có thể đóng góp **hai subscription MRR**, nhưng nếu KPI là **paying customers** cần `COUNT(DISTINCT canonical_user_id)` trên các hợp đồng đủ điều kiện.
- Refund và đổi gói trong ngày có thể gây nhiều events; cần một **effective interval table** đã resolve thứ tự và không chồng lấn trạng thái cho cùng subscription.

**Một đơn vị phân tích phải có tên rõ:** customer, account, subscription, invoice, payment hay revenue recognition line. Không lấy MRR theo subscription rồi mặc định số subscription bằng số account trả phí.

## 7. SQL PostgreSQL: dựng 13 subscription và chính sách as-of

### 7.1. Những cột tối thiểu của bộ toy

Để dễ kiểm tra, ví dụ có hai bảng tạm:

**`toy_contracts`** có **một dòng/subscription**: ID, phí chu kỳ **nghìn VND**, số tháng/chu kỳ, `service_start_at` và `paid_effective_at`.

**`toy_policy_events`** có tối đa **một dòng/subscription** cho các tình huống đặc biệt của toy: trial end, past due, cancel request/effective, discount recurring start/end, voucher một lần. **Trong sản xuất có thể có nhiều sự kiện**, nên không thể giả định cứ thế pivot thành một hàng mà không có mô hình hiệu lực và audit event conflicts.

Các đoạn SQL chỉ tạo **TEMP TABLE** trong phiên thực hành. Mọi timestamp có offset `+07`. Chạy **mục 7.2 rồi 7.3 và 7.4** trong một session PostgreSQL mới; đoạn 7.4 dùng hai bảng tạm từ các bước trước. Không chạy trên production hoặc đổi tên bảng thật.

### 7.2. Tạo bảng hợp đồng giả định

```sql
CREATE TEMP TABLE toy_contracts (
    subscription_id TEXT PRIMARY KEY,
    cycle_price_k NUMERIC(18,4) NOT NULL,
    billing_months INTEGER NOT NULL,
    service_start_at TIMESTAMPTZ NOT NULL,
    paid_effective_at TIMESTAMPTZ
);

INSERT INTO toy_contracts
    (subscription_id,cycle_price_k,billing_months,
     service_start_at,paid_effective_at)
VALUES
    ('S01', 300, 1, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S02', 500, 1, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S03', 200, 1, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S04', 400, 1, TIMESTAMPTZ '2026-10-25 00:00:00+07',
                    NULL),
    ('S05', 600, 1, TIMESTAMPTZ '2026-10-15 00:00:00+07',
                    TIMESTAMPTZ '2026-10-25 00:00:00+07'),
    ('S06', 250, 1, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S07', 350, 1, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S08', 450, 1, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S09', 150, 1, TIMESTAMPTZ '2026-09-01 00:00:00+07',
                    TIMESTAMPTZ '2026-09-01 00:00:00+07'),
    ('S10',1200,12, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S11', 300, 1, TIMESTAMPTZ '2026-10-01 00:00:00+07',
                    TIMESTAMPTZ '2026-10-01 00:00:00+07'),
    ('S12', 500, 1, TIMESTAMPTZ '2026-11-01 00:00:00+07',
                    TIMESTAMPTZ '2026-11-01 00:00:00+07'),
    ('S13', 180, 1, TIMESTAMPTZ '2026-10-20 00:00:00+07',
                    NULL);

ALTER TABLE toy_contracts
ADD CONSTRAINT toy_valid_billing_months
CHECK (billing_months > 0);

SELECT COUNT(*) AS n_subscriptions
FROM toy_contracts;
-- Kỳ vọng: 13.
```

**Không có `trial_end_at` trong bảng hợp đồng chính**: đó là dữ kiện sự kiện/policy, được nối từ bảng thứ hai. Trong hệ thống thật, có thể giữ nó trên subscription phase đã được chuẩn hóa; không bắt buộc đúng schema này.

### 7.3. Tạo dữ liệu trial, past due, discount và cancellation

```sql
CREATE TEMP TABLE toy_policy_events (
    subscription_id TEXT PRIMARY KEY
      REFERENCES toy_contracts(subscription_id),
    trial_end_at TIMESTAMPTZ,
    past_due_at TIMESTAMPTZ,
    cancel_requested_at TIMESTAMPTZ,
    cancel_effective_at TIMESTAMPTZ,
    recurring_discount_rate NUMERIC(6,4),
    discount_start_at TIMESTAMPTZ,
    discount_end_at TIMESTAMPTZ,
    one_time_coupon_k NUMERIC(18,4)
);

INSERT INTO toy_policy_events (
    subscription_id,trial_end_at,past_due_at,
    cancel_requested_at,cancel_effective_at,
    recurring_discount_rate,discount_start_at,
    discount_end_at,one_time_coupon_k
)
VALUES
    ('S02',NULL,NULL,NULL,NULL,
      0.20,
      TIMESTAMPTZ '2026-10-01 00:00:00+07',
      TIMESTAMPTZ '2026-11-01 00:00:00+07',NULL),
    ('S03',NULL,NULL,NULL,NULL,
      NULL,NULL,NULL,100),
    ('S04',TIMESTAMPTZ '2026-11-03 00:00:00+07',
      NULL,NULL,NULL,NULL,NULL,NULL,NULL),
    ('S05',TIMESTAMPTZ '2026-10-25 00:00:00+07',
      NULL,NULL,NULL,NULL,NULL,NULL,NULL),
    ('S06',NULL,TIMESTAMPTZ '2026-10-29 00:00:00+07',
      NULL,NULL,NULL,NULL,NULL,NULL),
    ('S07',NULL,TIMESTAMPTZ '2026-10-20 00:00:00+07',
      NULL,NULL,NULL,NULL,NULL,NULL),
    ('S08',NULL,NULL,
      TIMESTAMPTZ '2026-10-15 12:00:00+07',
      TIMESTAMPTZ '2026-11-01 00:00:00+07',
      NULL,NULL,NULL,NULL),
    ('S09',NULL,NULL,
      TIMESTAMPTZ '2026-10-10 00:00:00+07',
      TIMESTAMPTZ '2026-10-10 00:00:00+07',
      NULL,NULL,NULL,NULL),
    ('S11',NULL,NULL,NULL,NULL,
      1.00,
      TIMESTAMPTZ '2026-10-01 00:00:00+07',
      NULL,NULL),
    ('S13',TIMESTAMPTZ '2026-11-01 00:00:00+07',
      NULL,NULL,NULL,NULL,NULL,NULL,NULL);

SELECT COUNT(*) AS n_special_subscriptions
FROM toy_policy_events;
-- Kỳ vọng: 10 subscription có sự kiện đặc biệt.
```

**Trong bài**, hai bản ghi **S08/S09** chỉ có một cancellation effective timestamp mỗi subscription, không có sự kiện “rút yêu cầu hủy”. Nếu dữ liệu thực có cancel/resume/re-cancel, cần giải quyết **lịch sử hiệu lực** chứ không `MAX(cancel_effective_at)` rồi coi đó là sự thật bất biến.

### 7.4. Truy vấn trạng thái và MRR tại hai snapshot

Truy vấn sau **tự phân loại state tại `t_0` và `t_1`**, dùng các điều kiện ưu tiên tương ứng mục 2.7. Nó tạo **TEMP VIEW** để các truy vấn tổng hợp và bridge phía sau chạy độc lập trong cùng một session thực hành.

```sql
CREATE TEMP VIEW toy_mrr_snapshots AS
WITH snapshot_times(snapshot, as_of_at) AS (
    VALUES
      ('t0_oct_eom',
       TIMESTAMPTZ '2026-10-31 23:59:59+07'),
      ('t1_nov_open',
       TIMESTAMPTZ '2026-11-01 00:00:00+07')
),
resolved AS (
    SELECT
        t.snapshot,
        t.as_of_at,
        c.subscription_id,
        c.cycle_price_k / c.billing_months::numeric
            AS list_mrr_k,
        p.one_time_coupon_k,
        (
            p.cancel_requested_at IS NOT NULL
            AND t.as_of_at >= p.cancel_requested_at
            AND p.cancel_effective_at IS NOT NULL
            AND t.as_of_at < p.cancel_effective_at
        ) AS cancel_pending_flag,
        (
            p.past_due_at IS NOT NULL
            AND t.as_of_at >= p.past_due_at
            AND t.as_of_at <
              p.past_due_at + INTERVAL '7 days'
        ) AS in_grace_flag,
        CASE
            WHEN p.recurring_discount_rate IS NOT NULL
             AND p.discount_start_at IS NOT NULL
             AND t.as_of_at >= p.discount_start_at
             AND (
                 p.discount_end_at IS NULL
                 OR t.as_of_at < p.discount_end_at
             )
            THEN p.recurring_discount_rate
            ELSE 0::numeric
        END AS active_discount_rate,
        CASE
            WHEN t.as_of_at < c.service_start_at
              THEN 'SCHEDULED'
            WHEN p.cancel_effective_at IS NOT NULL
             AND t.as_of_at >= p.cancel_effective_at
              THEN 'CANCELLED'
            WHEN p.trial_end_at IS NOT NULL
             AND t.as_of_at < p.trial_end_at
             AND (
                 c.paid_effective_at IS NULL
                 OR t.as_of_at < c.paid_effective_at
             )
              THEN 'TRIAL'
            WHEN c.paid_effective_at IS NULL
             AND p.trial_end_at IS NOT NULL
             AND t.as_of_at >= p.trial_end_at
              THEN 'TRIAL_EXPIRED'
            WHEN c.paid_effective_at IS NULL
             OR t.as_of_at < c.paid_effective_at
              THEN 'NOT_YET_PAID'
            WHEN p.past_due_at IS NOT NULL
             AND t.as_of_at >=
               p.past_due_at + INTERVAL '7 days'
              THEN 'SUSPENDED'
            WHEN p.past_due_at IS NOT NULL
             AND t.as_of_at >= p.past_due_at
              THEN 'GRACE_AT_RISK'
            WHEN p.cancel_requested_at IS NOT NULL
             AND p.cancel_effective_at IS NOT NULL
             AND t.as_of_at >= p.cancel_requested_at
             AND t.as_of_at < p.cancel_effective_at
              THEN 'CANCEL_PENDING'
            ELSE 'PAID_ACTIVE'
        END AS subscription_state
    FROM snapshot_times t
    CROSS JOIN toy_contracts c
    LEFT JOIN toy_policy_events p
      ON p.subscription_id=c.subscription_id
),
scored AS (
    SELECT
        *,
        (
            subscription_state IN (
                'PAID_ACTIVE','CANCEL_PENDING',
                'GRACE_AT_RISK'
            )
        ) AS commercial_entitled,
        (
            subscription_state IN (
                'PAID_ACTIVE','CANCEL_PENDING',
                'GRACE_AT_RISK','TRIAL'
            )
        ) AS entitled,
        CASE
            WHEN subscription_state IN (
                'PAID_ACTIVE','CANCEL_PENDING',
                'GRACE_AT_RISK'
            )
            THEN list_mrr_k
            ELSE 0::numeric
        END AS eligible_list_mrr_k,
        CASE
            WHEN subscription_state IN (
                'PAID_ACTIVE','CANCEL_PENDING',
                'GRACE_AT_RISK'
            )
            THEN list_mrr_k *
                 (1-active_discount_rate)
            ELSE 0::numeric
        END AS net_mrr_k
    FROM resolved
)
SELECT
    snapshot,
    subscription_id,
    subscription_state,
    cancel_pending_flag,
    in_grace_flag,
    active_discount_rate,
    eligible_list_mrr_k,
    net_mrr_k,
    CASE WHEN subscription_state='GRACE_AT_RISK'
         THEN net_mrr_k ELSE 0::numeric
    END AS at_risk_mrr_k,
    commercial_entitled,
    entitled,
    CASE WHEN net_mrr_k>0 THEN TRUE ELSE FALSE END
        AS monetizing
FROM scored
;

SELECT *
FROM toy_mrr_snapshots
ORDER BY snapshot,subscription_id;
```

**Kỳ vọng 26 dòng** = 13 subscription × 2 snapshot. Tại `t_0`, S02=400, S08=450 và S12=0; tại `t_1`, S02=500, S08=0, S12=500. S04 trial cả hai, S13 trial→trial expired, S06 grace cả hai, S07 suspended cả hai, S11 0 MRR do discount 100%.

**Cột `one_time_coupon_k` được giữ để phục vụ kiểm toán invoice, nhưng không tham gia công thức `net_mrr_k`**, đúng chính sách của bài.

### 7.5. Tổng hợp KPI theo snapshot

Để dùng cùng logic, truy vấn mục 7.4 đã tạo view `toy_mrr_snapshots`. Đoạn sau **chạy được độc lập** sau khi tạo view; không phải sao chép lại phần phân loại trạng thái:

```sql
SELECT
    snapshot,
    COUNT(*) AS subscription_records,
    COUNT(*) FILTER (
        WHERE commercial_entitled
    ) AS commercial_entitled_count,
    COUNT(*) FILTER (
        WHERE entitled
    ) AS entitled_count,
    COUNT(*) FILTER (
        WHERE subscription_state='TRIAL'
    ) AS trial_count,
    COUNT(*) FILTER (
        WHERE subscription_state='SUSPENDED'
    ) AS suspended_count,
    COUNT(*) FILTER (
        WHERE subscription_state='GRACE_AT_RISK'
    ) AS grace_count,
    COUNT(*) FILTER (
        WHERE subscription_state='CANCEL_PENDING'
    ) AS pending_cancel_count,
    COUNT(*) FILTER (
        WHERE net_mrr_k>0
    ) AS monetizing_count,
    SUM(eligible_list_mrr_k) AS list_mrr_k,
    SUM(net_mrr_k) AS net_mrr_k,
    SUM(
        CASE WHEN subscription_state='GRACE_AT_RISK'
             THEN net_mrr_k ELSE 0::numeric END
    ) AS at_risk_mrr_k
FROM toy_mrr_snapshots
GROUP BY snapshot
ORDER BY snapshot;
```

**Kỳ vọng:**

| Metric | `t_0` | `t_1` |
|---|---:|---:|
| `subscription_records` | **13** | **13** |
| `commercial_entitled_count` | **8** | **8** |
| `entitled_count` | **10** | **9** |
| `trial_count` | **2** | **1** |
| `suspended_count` | **1** | **1** |
| `grace_count` | **1** | **1** |
| `pending_cancel_count` | **1** | **0** |
| `monetizing_count` | **7** | **7** |
| `list_mrr_k` | **2.700** | **2.750** |
| `net_mrr_k` | **2.300** | **2.450** |
| `at_risk_mrr_k` | **250** | **250** |

**Quan trọng:** View tạm chỉ tồn tại trong **phiên SQL hiện tại**. Nếu mở session mới, chạy lại mục 7.2–7.4 trước. Trong một triển khai thực, nên viết cùng một view/function có test thay vì copy-paste công thức sang hai dashboard dễ phân kỳ.

### 7.6. Bridge theo subscription ID để giải thích +150

Sau khi tạo view `toy_mrr_snapshots`, phép nối hai snapshot bằng **subscription_id**:

```sql
SELECT
    subscription_id,
    MAX(net_mrr_k) FILTER (
        WHERE snapshot='t0_oct_eom'
    ) AS mrr_t0_k,
    MAX(net_mrr_k) FILTER (
        WHERE snapshot='t1_nov_open'
    ) AS mrr_t1_k,
    MAX(net_mrr_k) FILTER (
        WHERE snapshot='t1_nov_open'
    ) -
    MAX(net_mrr_k) FILTER (
        WHERE snapshot='t0_oct_eom'
    ) AS delta_mrr_k
FROM toy_mrr_snapshots
GROUP BY subscription_id
ORDER BY subscription_id;
```

Kết quả khác 0 phải **chỉ có ba subscription**:

| Subscription | `MRR_t0` | `MRR_t1` | `delta_mrr` | Nguyên nhân |
|---|---:|---:|---:|---|
| **S02** | **400** | **500** | **+100** | Hết recurring discount |
| **S08** | **450** | **0** | **−450** | Hủy có hiệu lực cuối kỳ |
| **S12** | **0** | **500** | **+500** | Paid activation |
| **Tổng** | — | — | **+150** | Khớp 2.450−2.300 |

**Không dùng chênh của một subscription đang discount 100% để tính churn theo số người trả tiền** nếu net MRR bằng 0 ở cả hai mốc. Nếu cần `gross MRR churn` và `customer churn` phải có metric và logic riêng.

### 7.7. Kiểm tra ranh giới đúng tại ngày hiệu lực

Với view đã tạo, kiểm tra trực tiếp các thuê bao có **sự kiện đúng nửa đêm**:

```sql
SELECT
    subscription_id,
    snapshot,
    subscription_state,
    active_discount_rate,
    net_mrr_k
FROM toy_mrr_snapshots
WHERE subscription_id IN ('S02','S08','S12','S13')
ORDER BY subscription_id,snapshot;
```

Kỳ vọng:

- S02: discount `0,20` → `0`, MRR **400→500**.
- S08: `CANCEL_PENDING` → `CANCELLED`, MRR **450→0**.
- S12: `SCHEDULED` → `PAID_ACTIVE`, MRR **0→500**.
- S13: `TRIAL` → `TRIAL_EXPIRED`, MRR **0→0**.

**Không được chuyển S13 từ trial sang paid chỉ vì hết giờ thử.** Và không được ghi S08 churn từ ngày `cancel_requested_at`.

### 7.8. Tự kiểm tra grace hết hạn đúng `end_exclusive`

```sql
SELECT
    p.subscription_id,
    p.past_due_at,
    p.past_due_at + INTERVAL '7 days'
        AS grace_end_exclusive,
    (
        TIMESTAMPTZ '2026-11-01 00:00:00+07'
        >= p.past_due_at
        AND
        TIMESTAMPTZ '2026-11-01 00:00:00+07'
        < p.past_due_at + INTERVAL '7 days'
    ) AS within_grace_at_nov_open,
    (
        TIMESTAMPTZ '2026-11-05 00:00:00+07'
        < p.past_due_at + INTERVAL '7 days'
    ) AS still_within_grace_at_nov05
FROM toy_policy_events p
WHERE p.subscription_id IN ('S06','S07')
ORDER BY p.subscription_id;
```

Kỳ vọng:

| ID | Grace end exclusive | `within_grace_at_nov_open` | `still_within_grace_at_nov05` |
|---|---|---|---|
| **S06** | **05/11 00:00** | **TRUE** | **FALSE** |
| **S07** | **27/10 00:00** | **FALSE** | **FALSE** |

**Không tự xem invoice được thu vào ngày 05/11 nếu không có payment-settled event.** Truy vấn chỉ kiểm tra mốc policy, không truy cập dữ liệu cash.

### 7.9. Quality gates cho dữ liệu thuê bao

Trước khi tính snapshot, nên kiểm tra quan hệ thời gian và discount:

```sql
SELECT
    c.subscription_id,
    c.billing_months,
    c.cycle_price_k,
    c.service_start_at,
    c.paid_effective_at,
    p.trial_end_at,
    p.cancel_requested_at,
    p.cancel_effective_at,
    p.recurring_discount_rate
FROM toy_contracts c
LEFT JOIN toy_policy_events p
  ON p.subscription_id=c.subscription_id
WHERE c.billing_months <= 0
   OR c.cycle_price_k < 0
   OR (
       c.paid_effective_at IS NOT NULL
       AND c.paid_effective_at < c.service_start_at
   )
   OR (
       p.trial_end_at IS NOT NULL
       AND p.trial_end_at <= c.service_start_at
   )
   OR (
       p.cancel_requested_at IS NOT NULL
       AND p.cancel_effective_at IS NOT NULL
       AND p.cancel_effective_at < p.cancel_requested_at
   )
   OR (
       p.recurring_discount_rate IS NOT NULL
       AND (
         p.recurring_discount_rate < 0
         OR p.recurring_discount_rate > 1
         OR p.discount_start_at IS NULL
       )
   )
   OR (
       p.discount_start_at IS NOT NULL
       AND p.discount_end_at IS NOT NULL
       AND p.discount_end_at <= p.discount_start_at
   );
-- Kỳ vọng: 0 dòng lỗi trong toy.
```

Ở hệ thống thật còn cần:

- Kiểm tra **unique tenant/subscription/event IDs**, không chỉ `subscription_id` trần.
- Kiểm tra **plan version effective interval** có chồng lấn không.
- Phân biệt **no event** với **missing event ingestion**; không biến missing paid status thành trial expired mà không có metadata.
- Kiểm tra nhiều invoices past due, partial payment, grace extension, reactivation, manual override và policy exceptions.
- Giới hạn **một trạng thái có hiệu lực cho mỗi subscription ở một thời điểm**, dù có nhiều flags phụ.
- So `SUM(subscription.net_mrr)` từ detail với số tổng dashboard, không cộng MRR theo số invoices hoặc payments.
- Khóa policy_version, as_of_at, ledger_snapshot_at, input watermark và currency.

### 7.10. Một số bất biến SQL nên tự động hóa

```sql
SELECT
    snapshot,
    COUNT(*) AS n_rows,
    COUNT(DISTINCT subscription_id) AS n_unique_subs,
    SUM(net_mrr_k) AS total_net_mrr_k,
    SUM(eligible_list_mrr_k) AS total_list_mrr_k,
    SUM(
      CASE WHEN subscription_state='GRACE_AT_RISK'
           THEN net_mrr_k ELSE 0::numeric END
    ) AS risk_mrr_k,
    MIN(net_mrr_k) AS min_net_mrr_k
FROM toy_mrr_snapshots
GROUP BY snapshot
ORDER BY snapshot;
```

**Kỳ vọng:** mỗi snapshot **13 rows, 13 distinct subscriptions**, MRR **2.300/2.450**, list MRR **2.700/2.750**, at-risk **250/250**, mọi net MRR không âm trong toy.

**Bất biến chi tiết:**

\[
\sum_i\operatorname{NetMRR}_i(t)
=\operatorname{NetMRR}(t),
\]

\[
\operatorname{AtRiskMRR}(t)\le
\operatorname{NetMRR}(t),
\]

\[
\operatorname{NetMRR}_i(t)\le
\operatorname{EligibleListMRR}_i(t)
\]

trong chính sách discount-only `0\le d\le1` của bài. Trong thực tế các khoản credit âm, phí vượt plan hoặc price adjustments phức tạp có thể cần định nghĩa kiểm tra khác; **đừng áp invariant không phù hợp lên dữ liệu mà chưa hiểu business rules**.

## 8. Từ toy SQL đến triển khai thực tế

### 8.1. Mô hình hóa lịch sử dạng event thay vì overwrite status

Một log thuê bao có thể gồm:

```text
subscription_created
trial_started
trial_extended
trial_ended
payment_authorized
payment_settled
paid_activation_effective
invoice_due
invoice_past_due
grace_started
grace_ended
payment_recovered
discount_started
discount_expired
plan_upgraded
cancel_requested
cancel_revoked
cancel_effective
subscription_reactivated
```

**Không nhất thiết mọi hệ thống có đầy đủ các event names này**; đây là một danh sách khái niệm minh họa. Cần mapping sự kiện thực tới data contract, xác minh nguồn authoritative cho **commercial entitlement**, **billing**, **cancellation** và **revenue**.

### 8.2. Một subscription có thể có nhiều giai đoạn hiệu lực

Ví dụ khách:

1. Trial 01/10–08/10.
2. Paid 08/10–01/11.
3. Đặt lịch cancel 20/10, rút cancel 25/10.
4. Trễ invoice 01/11, vào grace.
5. Thu hồi 05/11, tiếp tục paid.

Nếu bảng chỉ giữ **trạng thái mới nhất** `active`, sẽ không thể tái tạo chính xác `state_asof(21/10)` là cancel pending, `state_asof(26/10)` là paid active. Cần giữ lịch sử **event/effective intervals** và áp **event precedence**.

**Có thể dùng SCD type 2 hoặc event sourcing** để dựng subscription snapshot, nhưng phải giải quyết:

- Hai sự kiện đồng thời: cái nào ưu tiên?
- Bản ghi đến trễ/backdated: restatement policy?
- Event được hủy/bù trừ: bản cũ còn được dùng không?
- Customer đổi identity: cần canonical mapping as-of.
- Đổi giá/plan từ ngày nào: tránh lấy giá hiện tại cho lịch sử.

### 8.3. Dedup thanh toán không giống dedup subscription

Một invoice có thể có:

- Hai payment attempts thất bại.
- Một retry thành công.
- Một payment reversal.
- Một refund/adjustment.

Không thể suy payment successful bằng `COUNT(payment_attempts)>0`. Một subscription có **một hợp đồng**, nhiều invoices và nhiều payment rows. Để tính MRR, trước hết xác định **commercial state**; để tính cash, đối soát **settled transactions**; để tính recognized revenue, dùng **accounting postings** theo chính sách. **Ba phép đo không được JOIN raw rồi SUM trên cùng một bảng tạm chưa QA.**

### 8.4. Ranh giới thời gian của subscription khác ranh giới ghi nhận doanh thu

MRR đầu tháng 11 là run rate lúc `2026-11-01 00:00+07`, không cần đợi hết tháng 11. Còn doanh thu ghi nhận trong **tháng 11** có thể cần:

- Lịch phân bổ doanh thu cho từng service day hoặc performance obligation.
- Điều chỉnh refunds, credits, chargebacks.
- Sổ phải thu/phải trả và xác nhận settlement.
- Xử lý prepayment và deferred revenue.

**Không chia MRR đầu tháng 11 cho 30 ngày rồi gọi là báo cáo doanh thu kế toán chính thức.** MRR có thể biến đổi giữa kỳ; recognized revenue tuân theo event và chính sách riêng.

## 9. Python/pandas: tạo 13 thuê bao và tái tạo hai snapshot

Các đoạn mã Python **tự chứa dữ liệu giả định**, chỉ cần `pandas` và `numpy`. Chạy lần lượt trong một notebook; bài viết **không chạy mã Python lên tệp hoặc hệ thống nào**. Số tiền trong code tính theo **nghìn VND**, giống bảng mục 4.

### 9.1. Hợp đồng và các sự kiện đặc biệt

```python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
GRACE_DAYS = 7

# Hợp đồng: id, price/cycle (thousand VND),
# billing months/cycle, service start, paid effective.
contract_rows = [
    ("S01",  300,  1, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S02",  500,  1, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S03",  200,  1, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S04",  400,  1, "2026-10-25 00:00", None),
    ("S05",  600,  1, "2026-10-15 00:00", "2026-10-25 00:00"),
    ("S06",  250,  1, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S07",  350,  1, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S08",  450,  1, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S09",  150,  1, "2026-09-01 00:00", "2026-09-01 00:00"),
    ("S10", 1200, 12, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S11",  300,  1, "2026-10-01 00:00", "2026-10-01 00:00"),
    ("S12",  500,  1, "2026-11-01 00:00", "2026-11-01 00:00"),
    ("S13",  180,  1, "2026-10-20 00:00", None),
]

contracts = pd.DataFrame(
    contract_rows,
    columns=[
        "subscription_id", "cycle_price_k",
        "billing_months", "service_start_at",
        "paid_effective_at",
    ],
)

# Events được keyed theo subscription_id;
# chỉ liệt kê những account có sự kiện đặc biệt.
events = {
    "S02": {
        "discount_pct": .20,
        "discount_start_at": "2026-10-01 00:00",
        "discount_end_at": "2026-11-01 00:00",
    },
    "S03": {"one_time_coupon_k": 100},
    "S04": {"trial_end_at": "2026-11-03 00:00"},
    "S05": {"trial_end_at": "2026-10-25 00:00"},
    "S06": {"past_due_at": "2026-10-29 00:00"},
    "S07": {"past_due_at": "2026-10-20 00:00"},
    "S08": {
        "cancel_requested_at": "2026-10-15 12:00",
        "cancel_effective_at": "2026-11-01 00:00",
    },
    "S09": {
        "cancel_requested_at": "2026-10-10 00:00",
        "cancel_effective_at": "2026-10-10 00:00",
    },
    "S11": {
        "discount_pct": 1.00,
        "discount_start_at": "2026-10-01 00:00",
    },
    "S13": {"trial_end_at": "2026-11-01 00:00"},
}

events_df = (
    pd.DataFrame.from_dict(events, orient="index")
    .rename_axis("subscription_id")
    .reset_index()
)

subs = contracts.merge(
    events_df,
    on="subscription_id",
    how="left",
    validate="one_to_one",
)

assert len(subs) == 13
assert subs["subscription_id"].is_unique
assert subs["billing_months"].gt(0).all()
assert subs["cycle_price_k"].ge(0).all()
assert subs["cycle_price_k"].notna().all()
```

**Không dùng `how='inner'` để nối events vào contracts**: S01/S10/S12 không có event đặc biệt nhưng phải giữ trong tập tính MRR. `validate='one_to_one'` giúp phát hiện event bảng toy bị lặp ID.

### 9.2. Chuyển thời gian và kiểm tra schema

```python
date_fields = [
    "service_start_at",
    "paid_effective_at",
    "trial_end_at",
    "past_due_at",
    "cancel_requested_at",
    "cancel_effective_at",
    "discount_start_at",
    "discount_end_at",
]

# Input là local wall-clock time, tất cả theo +07.
for col in date_fields:
    parsed = pd.to_datetime(
        subs[col],
        format="%Y-%m-%d %H:%M",
        errors="coerce",
    )
    subs[col] = parsed.dt.tz_localize(TZ)

subs["discount_pct"] = (
    subs["discount_pct"].fillna(0.0).astype(float)
)
subs["one_time_coupon_k"] = (
    subs["one_time_coupon_k"].fillna(0.0)
)

def local_time(value):
    return pd.Timestamp(value).tz_localize(TZ)

T0 = local_time("2026-10-31 23:59:59")
T1 = local_time("2026-11-01 00:00:00")

assert (T1-T0) == pd.Timedelta(seconds=1)
assert subs["service_start_at"].notna().all()
assert subs["discount_pct"].between(0,1).all()
assert not subs[
    "paid_effective_at"
].lt(subs["service_start_at"]).fillna(False).any()

bad_trial = (
    subs["trial_end_at"].notna()
    & subs["trial_end_at"].le(
        subs["service_start_at"]
    )
)
assert not bad_trial.any()

bad_cancel = (
    subs["cancel_requested_at"].notna()
    & subs["cancel_effective_at"].notna()
    & subs["cancel_effective_at"].lt(
        subs["cancel_requested_at"]
    )
)
assert not bad_cancel.any()

bad_discount = (
    subs["discount_end_at"].notna()
    & subs["discount_start_at"].notna()
    & subs["discount_end_at"].le(
        subs["discount_start_at"]
    )
)
assert not bad_discount.any()

assert np.isclose(
    subs.loc[
        subs["subscription_id"].eq("S03"),
        "one_time_coupon_k",
    ].iloc[0],100,
)

print(subs.head())
```

**Không chọn `errors='coerce'` rồi xem mọi timestamp parse lỗi như `NaT` hợp lệ ở production.** Ở đây nó cho phép cột tùy chọn không có giá trị; hệ thống thật phải so **số ô timestamp bị parse lỗi** với số ô trống được phép và quarantine dữ liệu lỗi định dạng.

### 9.3. Hàm phân loại trạng thái tại một thời điểm

```python
def reached(t, event_time):
    return pd.notna(event_time) and t >= event_time

def classify_at(row, t):
    service_start = row["service_start_at"]
    paid_start = row["paid_effective_at"]
    trial_end = row["trial_end_at"]
    cancel_end = row["cancel_effective_at"]
    past_due = row["past_due_at"]
    cancel_requested = row["cancel_requested_at"]

    # 1. Chưa tới ngày bắt đầu dịch vụ.
    if t < service_start:
        return "SCHEDULED"

    # 2. Hủy có hiệu lực: end exclusive.
    if reached(t, cancel_end):
        return "CANCELLED"

    # 3. Trial còn hiệu lực trước paid activation.
    if (
        pd.notna(trial_end)
        and t < trial_end
        and (pd.isna(paid_start) or t < paid_start)
    ):
        return "TRIAL"

    # 4. Trial hết mà không bao giờ kích hoạt paid.
    if (
        pd.isna(paid_start)
        and pd.notna(trial_end)
        and t >= trial_end
    ):
        return "TRIAL_EXPIRED"

    # 5. Hợp đồng paid chưa bắt đầu.
    if pd.isna(paid_start) or t < paid_start:
        return "NOT_YET_PAID"

    # 6. Grace hết, chưa có sự kiện recovery trong toy.
    if (
        pd.notna(past_due)
        and t >= past_due + pd.Timedelta(days=GRACE_DAYS)
    ):
        return "SUSPENDED"

    # 7. Có khoản quá hạn, trong grace.
    if reached(t, past_due):
        return "GRACE_AT_RISK"

    # 8. Yêu cầu cancel cuối kỳ, vẫn trước effective end.
    if (
        reached(t, cancel_requested)
        and pd.notna(cancel_end)
        and t < cancel_end
    ):
        return "CANCEL_PENDING"

    # 9. Paid active bình thường.
    return "PAID_ACTIVE"

def active_discount(row, t):
    rate = float(row["discount_pct"])
    start = row["discount_start_at"]
    end = row["discount_end_at"]

    if (
        rate > 0
        and reached(t,start)
        and (pd.isna(end) or t < end)
    ):
        return rate
    return 0.0

COMMERCIAL_STATES = {
    "PAID_ACTIVE","CANCEL_PENDING","GRACE_AT_RISK",
}
ENTITLED_STATES = COMMERCIAL_STATES | {"TRIAL"}

for sid in ("S04","S05","S08","S13"):
    row = subs.set_index(
        "subscription_id"
    ).loc[sid]
    print(sid,classify_at(row,T0),classify_at(row,T1))
```

**Cùng một `subscription_id` phải có nhiều trạng thái qua thời gian**, chứ không copy `current_status` từ kho hiện tại về hai snapshot lịch sử. Hàm `classify_at` trong toy giả định mọi sự kiện recovery/cancel revocation **không xảy ra**; nếu có, cần áp đúng lịch sử trạng thái và các effective intervals.

### 9.4. Tính state, entitlement và MRR từng subscription

```python
records = []
for snapshot_name, t in [("t0",T0),("t1",T1)]:
    for _, row in subs.iterrows():
        state = classify_at(row,t)
        eligible_commercial = state in COMMERCIAL_STATES
        eligible_entitlement = state in ENTITLED_STATES
        list_mrr = (
            float(row["cycle_price_k"])
            / int(row["billing_months"])
            if eligible_commercial else 0.0
        )
        discount = active_discount(row,t)
        net_mrr = list_mrr*(1-discount)
        risk_mrr = (
            net_mrr
            if state == "GRACE_AT_RISK" else 0.0
        )

        records.append({
            "snapshot":snapshot_name,
            "as_of_at":t,
            "subscription_id":row["subscription_id"],
            "state":state,
            "discount_pct":discount,
            "commercial_entitled":eligible_commercial,
            "entitled":eligible_entitlement,
            "list_mrr_k":list_mrr,
            "net_mrr_k":net_mrr,
            "at_risk_mrr_k":risk_mrr,
            "monetizing":net_mrr>0,
        })

snapshots = pd.DataFrame(records)

assert len(snapshots)==26
assert not snapshots.duplicated(
    ["snapshot","subscription_id"]
).any()
assert snapshots.groupby("snapshot").size().eq(13).all()
assert snapshots["net_mrr_k"].ge(0).all()
assert (
    snapshots["net_mrr_k"]
    <=snapshots["list_mrr_k"]
).all()
assert (
    snapshots["at_risk_mrr_k"]
    <=snapshots["net_mrr_k"]
).all()

detail = snapshots.pivot(
    index="subscription_id",
    columns="snapshot",
    values="net_mrr_k",
).sort_index()

expected_t0 = {
    "S01":300,"S02":400,"S03":200,
    "S04":0,"S05":600,"S06":250,
    "S07":0,"S08":450,"S09":0,
    "S10":100,"S11":0,"S12":0,"S13":0,
}
expected_t1 = {
    "S01":300,"S02":500,"S03":200,
    "S04":0,"S05":600,"S06":250,
    "S07":0,"S08":0,"S09":0,
    "S10":100,"S11":0,"S12":500,"S13":0,
}

assert detail["t0"].to_dict() == expected_t0
assert detail["t1"].to_dict() == expected_t1

print(detail)
```

**Nguyên tắc:** Tính MRR **một lần trên một subscription** sau khi giải quyết state/discount. **Không nhân MRR với số trial events, invoices hoặc payment attempts**. S03 có coupon một lần nhưng net MRR vẫn 200; S10 được chuẩn hóa 1.200/12=100; S11 net MRR=0.

### 9.5. Tổng hợp KPI bằng đúng các định nghĩa đã khóa

```python
summary = (
    snapshots.groupby("snapshot",sort=True)
    .agg(
        subscription_records=(
            "subscription_id","size"
        ),
        commercial_entitled_count=(
            "commercial_entitled","sum"
        ),
        entitled_count=("entitled","sum"),
        monetizing_count=("monetizing","sum"),
        list_mrr_k=("list_mrr_k","sum"),
        net_mrr_k=("net_mrr_k","sum"),
        at_risk_mrr_k=("at_risk_mrr_k","sum"),
        trial_count=(
            "state",lambda x: x.eq("TRIAL").sum()
        ),
        suspended_count=(
            "state",lambda x: x.eq("SUSPENDED").sum()
        ),
        pending_cancel_count=(
            "state",
            lambda x: x.eq("CANCEL_PENDING").sum()
        ),
    )
)

assert summary["subscription_records"].to_dict() == {
    "t0":13,"t1":13
}
assert summary["commercial_entitled_count"].to_dict() == {
    "t0":8,"t1":8
}
assert summary["entitled_count"].to_dict() == {
    "t0":10,"t1":9
}
assert summary["monetizing_count"].to_dict() == {
    "t0":7,"t1":7
}
assert summary["trial_count"].to_dict() == {
    "t0":2,"t1":1
}
assert summary["suspended_count"].to_dict() == {
    "t0":1,"t1":1
}
assert summary["pending_cancel_count"].to_dict() == {
    "t0":1,"t1":0
}
assert summary["list_mrr_k"].to_dict() == {
    "t0":2700,"t1":2750
}
assert summary["net_mrr_k"].to_dict() == {
    "t0":2300,"t1":2450
}
assert summary["at_risk_mrr_k"].to_dict() == {
    "t0":250,"t1":250
}

print(summary)
```

**Các count giữ nguyên hoặc thay đổi khác MRR**, vì một subscription có thể có giá 0, bị discount hết hạn hay thay đổi entitlement không đi kèm tiền. **Đừng tính ARPU = tổng MRR/chỉ số đếm tùy tiện**; nếu cần MRR/subscription, hãy nói rõ mẫu số là 7 monetizing, 8 commercial entitled hay 13 records.

### 9.6. Bridge account-level từ `t_0` sang `t_1`

```python
bridge = detail.copy()
bridge["delta_mrr_k"] = (
    bridge["t1"]-bridge["t0"]
)

nonzero = (
    bridge.loc[
        bridge["delta_mrr_k"].ne(0),
        "delta_mrr_k",
    ].to_dict()
)

assert nonzero == {
    "S02":100.0,
    "S08":-450.0,
    "S12":500.0,
}
assert np.isclose(
    bridge["delta_mrr_k"].sum(),150
)
assert np.isclose(
    summary.loc["t1","net_mrr_k"]
    -summary.loc["t0","net_mrr_k"],
    150,
)

revenue_bridge = {
    "discount_expiry":100.0,
    "end_period_cancellation":-450.0,
    "new_paid_activation":500.0,
}
assert np.isclose(
    sum(revenue_bridge.values()),150
)

opening_mrr_vnd = int(
    summary.loc["t1","net_mrr_k"]*1000
)
oct_eom_mrr_vnd = int(
    summary.loc["t0","net_mrr_k"]*1000
)

assert opening_mrr_vnd==2_450_000
assert oct_eom_mrr_vnd==2_300_000

print(bridge)
print(revenue_bridge)
print("MRR at t0/t1 (VND per month):",
      oct_eom_mrr_vnd,opening_mrr_vnd)
```

**Bảng bridge chỉ có ba khoản tiền thay đổi, không phải ba event duy nhất.** S13 có event trial expire ngay tại `t_1` nhưng MRR vẫn 0; các sự kiện không làm thay đổi tiền vẫn quan trọng cho funnel/trial conversion và QA.

### 9.7. Unit tests cho đúng mốc hiệu lực

```python
by_id = subs.set_index("subscription_id")

s02 = by_id.loc["S02"]
s05 = by_id.loc["S05"]
s06 = by_id.loc["S06"]
s07 = by_id.loc["S07"]
s08 = by_id.loc["S08"]
s12 = by_id.loc["S12"]
s13 = by_id.loc["S13"]

# Discount end exclusive.
assert np.isclose(
    active_discount(s02,T0),.20
)
assert np.isclose(
    active_discount(s02,T1),0
)

# Trial -> paid chỉ khi paid activation thực sự tới.
assert classify_at(
    s05,local_time("2026-10-24 23:59:59")
)=="TRIAL"
assert classify_at(
    s05,local_time("2026-10-25 00:00:00")
)=="PAID_ACTIVE"

# End-of-period cancel: pending đến trước boundary,
# CANCELLED từ đúng boundary.
assert classify_at(s08,T0)=="CANCEL_PENDING"
assert classify_at(s08,T1)=="CANCELLED"
assert classify_at(
    s08,local_time("2026-11-01 00:00:01")
)=="CANCELLED"

# Scheduled future paid activation.
assert classify_at(s12,T0)=="SCHEDULED"
assert classify_at(s12,T1)=="PAID_ACTIVE"

# Trial hết mà không được chuyển paid.
assert classify_at(s13,T0)=="TRIAL"
assert classify_at(s13,T1)=="TRIAL_EXPIRED"

# Grace 7 ngày đúng end-exclusive.
assert classify_at(s06,T1)=="GRACE_AT_RISK"
assert classify_at(
    s06,local_time("2026-11-04 23:59:59")
)=="GRACE_AT_RISK"
assert classify_at(
    s06,local_time("2026-11-05 00:00:00")
)=="SUSPENDED"
assert classify_at(
    s07,local_time("2026-10-26 23:59:59")
)=="GRACE_AT_RISK"
assert classify_at(
    s07,local_time("2026-10-27 00:00:00")
)=="SUSPENDED"

print("Boundary tests: PASS")
```

**Đây là các edge tests thiết yếu**: `end_exclusive` cần hoạt động y hệt với trial, discount, grace, cancel và future activation. Trong production, thử thêm trường hợp nhiều event có timestamp bằng nhau, discount stacking và trial extension.

### 9.8. Sensitivity: grace chỉ còn ba ngày

Giữ toàn bộ dữ liệu, chỉ đổi `GRACE_DAYS=3` trong hàm `classify_at` rồi chạy lại `snapshots`:

- S06 quá hạn **29/10 00:00**; grace ba ngày kết thúc **01/11 00:00**.
- `t_0` vẫn trong grace; MRR S06 **250**.
- `t_1` đã hết grace; MRR S06 **0**.
- Do đó `MRR(t_0)=2.300`, `MRR(t_1)=2.450-250=\boxed{2.200}` nghìn.

Bridge mới:

\[
100-450+500-250
=\boxed{-100\text{ nghìn VND/tháng}}.
\]

**Đây là so sánh độ nhạy của policy**, không chứng minh hành vi khách thay đổi do rút grace. Không cộng kết quả này vào bộ số liệu chính. Nếu muốn so dashboard giữa hai chính sách, **phải ghi `grace_policy_version`**.

### 9.9. Sensitivity: đổi giảm giá một lần thành giảm giá recurring

Nếu voucher **100.000 VND** của S03 đổi thành **recurring discount 50%** (cùng gói 200.000 VND/tháng), tác động sẽ khác:

- Trong chính sách chính, S03 net MRR **200** ở cả `t_0,t_1`.
- Nếu recurring discount 50% có hiệu lực xuyên cả hai mốc, S03 net MRR **100** tại mỗi mốc.
- Khi đó `MRR(t_0)=2.200` và `MRR(t_1)=2.350` nghìn, còn bridge **+150** không đổi.

**Kết quả này chỉ đúng nếu thời hạn recurring discount bao phủ cả hai snapshot.** Nếu hết discount tại `t_1`, S03 sẽ còn tạo thêm price uplift; cần tính lại theo chính sách thời gian. Không gọi voucher một lần “MRR discount” chỉ vì invoice đầu ít tiền hơn.

### 9.10. Sensitivity: S13 chuyển paid đúng lúc trial hết

Trong một **kịch bản khác**, S13 hoàn tất paid activation ở **01/11 00:00** (gói tháng **180.000 VND**):

- `t_0`: S13 vẫn trial, MRR **0**.
- `t_1`: S13 đã paid, MRR **180**.
- MRR mở đầu tháng 11 thành `2.450+180=\boxed{2.630}` nghìn.
- MRR tăng từ `2.300` thành `2.630`, tức **+330 nghìn VND/tháng**.

Trong ca chính, không có event paid activation cho S13. **Đừng dùng số +180 từ kịch bản này trong báo cáo chính**.

### 9.11. Mẫu code xử lý mốc hiệu lực cho một bảng lớn

Mã Python phía trên dùng `iterrows()` để dễ hiểu từng quy tắc. Với hàng triệu subscriptions:

- Dựng **effective interval table** và dùng phép so timestamp vectorized/SQL.
- Tiền xử lý discount thành **một discount effective at snapshot** cho mỗi subscription; không lặp do JOIN.
- Tách **policy engine/state resolver** khỏi lớp aggregate KPI.
- Chạy unit tests trên các edge cases, kiểm tra data freshness và full reconciliation.
- Lưu kết quả theo khóa `tenant_id,subscription_id,as_of_at,policy_version`.

**Không tối ưu bằng cách loại bớt kiểm tra boundary hoặc dedup**; những lỗi ấy có thể làm thay đổi trực tiếp reported churn, trial conversion và revenue metrics.

## 10. R base: tái tạo state machine và MRR

Đoạn R dưới chỉ dùng **base R**. Dữ liệu được dựng trực tiếp, không cần file ngoài hoặc bảng nguồn thật. Chạy theo thứ tự trong một R session. **Mã chưa được chạy bởi Worker trong giai đoạn viết bài**.

### 10.1. Khởi tạo các hợp đồng

```r
business_tz <- "Asia/Ho_Chi_Minh"
grace_days <- 7

local_time <- function(x) {
  as.POSIXct(
    x,
    format="%Y-%m-%d %H:%M:%S",
    tz=business_tz
  )
}

contract_ids <- sprintf("S%02d",1:13)
start_strings <- c(
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-25 00:00:00",
  "2026-10-15 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-09-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-11-01 00:00:00",
  "2026-10-20 00:00:00"
)
paid_strings <- c(
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  NA,
  "2026-10-25 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-09-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-10-01 00:00:00",
  "2026-11-01 00:00:00",
  NA
)

subs <- data.frame(
  id=contract_ids,
  price_cycle_k=c(
    300,500,200,400,600,250,350,
    450,150,1200,300,500,180
  ),
  billing_months=c(
    1,1,1,1,1,1,1,1,1,12,1,1,1
  ),
  service_start_at=local_time(start_strings),
  paid_effective_at=local_time(paid_strings),
  stringsAsFactors=FALSE
)

date_fields <- c(
  "trial_end_at","past_due_at",
  "cancel_requested_at","cancel_effective_at",
  "discount_start_at","discount_end_at"
)

# Khởi tạo các event-time columns bằng NA POSIXct đúng type.
for (field in date_fields) {
  subs[[field]] <- as.POSIXct(
    rep(NA_real_,nrow(subs)),
    origin="1970-01-01",
    tz=business_tz
  )
}
subs$discount_pct <- rep(0,nrow(subs))
subs$one_time_coupon_k <- rep(0,nrow(subs))

stopifnot(
  nrow(subs)==13L,
  !anyDuplicated(subs$id),
  all(subs$billing_months>0),
  all(subs$price_cycle_k>=0),
  all(!is.na(subs$service_start_at))
)

print(subs[c(
  "id","price_cycle_k","billing_months",
  "service_start_at","paid_effective_at"
)])
```

**Không lấy thứ tự ngày từ tên thuê bao S01–S13**: mã định danh chỉ là khóa, không phải timestamp hoặc subscription sequence.

### 10.2. Ghi các event ở đúng subscription

```r
events <- list(
  S02=list(
    discount_pct=.20,
    discount_start_at="2026-10-01 00:00:00",
    discount_end_at="2026-11-01 00:00:00"
  ),
  S03=list(one_time_coupon_k=100),
  S04=list(trial_end_at="2026-11-03 00:00:00"),
  S05=list(trial_end_at="2026-10-25 00:00:00"),
  S06=list(past_due_at="2026-10-29 00:00:00"),
  S07=list(past_due_at="2026-10-20 00:00:00"),
  S08=list(
    cancel_requested_at="2026-10-15 12:00:00",
    cancel_effective_at="2026-11-01 00:00:00"
  ),
  S09=list(
    cancel_requested_at="2026-10-10 00:00:00",
    cancel_effective_at="2026-10-10 00:00:00"
  ),
  S11=list(
    discount_pct=1.00,
    discount_start_at="2026-10-01 00:00:00"
  ),
  S13=list(trial_end_at="2026-11-01 00:00:00")
)

for (sid in names(events)) {
  i <- match(sid,subs$id)
  stopifnot(!is.na(i))
  attrs <- events[[sid]]

  for (field in names(attrs)) {
    value <- attrs[[field]]
    if (field %in% date_fields) {
      subs[i,field] <- local_time(value)
    } else {
      subs[i,field] <- as.numeric(value)
    }
  }
}

stopifnot(
  isTRUE(all.equal(
    subs$discount_pct[subs$id=="S02"],.20
  )),
  isTRUE(all.equal(
    subs$discount_pct[subs$id=="S11"],1.00
  )),
  subs$one_time_coupon_k[
    subs$id=="S03"
  ]==100,
  sum(!is.na(subs$past_due_at))==2L,
  sum(!is.na(subs$cancel_effective_at))==2L
)

print(subs)
```

**Không bỏ qua các subscription không có special events**: S01/S10/S12 vẫn tham gia báo cáo. Trong production, event table một–nhiều phải được resolve thành intervals trước khi dùng cùng kiểu gán cột theo ID này.

### 10.3. Hàm tính trạng thái và discount

```r
has_reached <- function(t,event_at) {
  !is.na(event_at) && t>=event_at
}

state_at <- function(row,t) {
  service_start <- row$service_start_at
  paid_start <- row$paid_effective_at
  trial_end <- row$trial_end_at
  cancel_end <- row$cancel_effective_at
  past_due <- row$past_due_at
  cancel_requested <- row$cancel_requested_at

  if (t<service_start) {
    return("SCHEDULED")
  }
  if (has_reached(t,cancel_end)) {
    return("CANCELLED")
  }
  if (
    !is.na(trial_end) &&
    t<trial_end &&
    (is.na(paid_start) || t<paid_start)
  ) {
    return("TRIAL")
  }
  if (
    is.na(paid_start) &&
    !is.na(trial_end) &&
    t>=trial_end
  ) {
    return("TRIAL_EXPIRED")
  }
  if (is.na(paid_start) || t<paid_start) {
    return("NOT_YET_PAID")
  }
  if (
    !is.na(past_due) &&
    t>=past_due+grace_days*24*60*60
  ) {
    return("SUSPENDED")
  }
  if (has_reached(t,past_due)) {
    return("GRACE_AT_RISK")
  }
  if (
    has_reached(t,cancel_requested) &&
    !is.na(cancel_end) &&
    t<cancel_end
  ) {
    return("CANCEL_PENDING")
  }
  "PAID_ACTIVE"
}

discount_at <- function(row,t) {
  rate <- row$discount_pct
  start <- row$discount_start_at
  end <- row$discount_end_at

  if (
    rate>0 &&
    has_reached(t,start) &&
    (is.na(end) || t<end)
  ) {
    return(rate)
  }
  0
}

commercial_states <- c(
  "PAID_ACTIVE","CANCEL_PENDING","GRACE_AT_RISK"
)
entitled_states <- c(commercial_states,"TRIAL")

t0 <- local_time("2026-10-31 23:59:59")
t1 <- local_time("2026-11-01 00:00:00")

stopifnot(
  as.numeric(difftime(t1,t0,units="secs"))==1
)
```

**Không dùng `Sys.time()` trong bài thực hành**: mốc `as-of` cần cố định và có timezone. Một dashboard refresh vào buổi sáng không được âm thầm đổi logic so với snapshot đã công bố vào đêm trước.

### 10.4. Tính 26 trạng thái và tổng MRR

```r
make_snapshot <- function(label,t) {
  states <- vapply(
    seq_len(nrow(subs)),
    function(i) {
      state_at(subs[i,,drop=FALSE],t)
    },
    character(1)
  )
  discounts <- vapply(
    seq_len(nrow(subs)),
    function(i) {
      discount_at(subs[i,,drop=FALSE],t)
    },
    numeric(1)
  )

  commercial <- states %in% commercial_states
  entitled <- states %in% entitled_states
  list_mrr <- ifelse(
    commercial,
    subs$price_cycle_k/subs$billing_months,
    0
  )
  net_mrr <- list_mrr*(1-discounts)
  risk_mrr <- ifelse(
    states=="GRACE_AT_RISK",net_mrr,0
  )

  data.frame(
    snapshot=rep(label,nrow(subs)),
    id=subs$id,
    state=states,
    discount_pct=discounts,
    commercial_entitled=commercial,
    entitled=entitled,
    monetizing=net_mrr>0,
    list_mrr_k=list_mrr,
    net_mrr_k=net_mrr,
    risk_mrr_k=risk_mrr,
    stringsAsFactors=FALSE
  )
}

snap <- rbind(
  make_snapshot("t0",t0),
  make_snapshot("t1",t1)
)
row.names(snap) <- NULL

stopifnot(
  nrow(snap)==26L,
  !anyDuplicated(snap[c("snapshot","id")]),
  all(snap$net_mrr_k>=0),
  all(snap$net_mrr_k<=snap$list_mrr_k),
  all(snap$risk_mrr_k<=snap$net_mrr_k)
)

net_by_t <- tapply(
  snap$net_mrr_k,snap$snapshot,sum
)
list_by_t <- tapply(
  snap$list_mrr_k,snap$snapshot,sum
)
risk_by_t <- tapply(
  snap$risk_mrr_k,snap$snapshot,sum
)

stopifnot(
  isTRUE(all.equal(
    unname(net_by_t),c(2300,2450)
  )),
  isTRUE(all.equal(
    unname(list_by_t),c(2700,2750)
  )),
  isTRUE(all.equal(
    unname(risk_by_t),c(250,250)
  ))
)

print(snap)
print(net_by_t)
print(list_by_t)
print(risk_by_t)
```

**Kỳ vọng t0/t1:** list MRR **2.700/2.750**, net MRR **2.300/2.450**, at-risk MRR **250/250**. Đây là **nghìn VND/tháng**. Một thuê bao gói năm đóng góp **100**, không phải **1.200**.

### 10.5. Tính các count ở snapshot

```r
count_metric <- function(t,expr) {
  sum(expr(t))
}

by_t <- split(snap,snap$snapshot)

count_summary <- data.frame(
  snapshot=names(by_t),
  subscription_records=vapply(
    by_t,nrow,integer(1)
  ),
  commercial_entitled=vapply(
    by_t,
    function(x) sum(x$commercial_entitled),
    integer(1)
  ),
  monetizing=vapply(
    by_t,
    function(x) sum(x$monetizing),
    integer(1)
  ),
  trial=vapply(
    by_t,
    function(x) sum(x$state=="TRIAL"),
    integer(1)
  ),
  entitled=vapply(
    by_t,
    function(x) sum(x$entitled),
    integer(1)
  ),
  pending_cancel=vapply(
    by_t,
    function(x) sum(x$state=="CANCEL_PENDING"),
    integer(1)
  ),
  stringsAsFactors=FALSE
)

stopifnot(
  identical(
    count_summary$subscription_records,c(13L,13L)
  ),
  identical(
    count_summary$commercial_entitled,c(8L,8L)
  ),
  identical(
    count_summary$monetizing,c(7L,7L)
  ),
  identical(
    count_summary$trial,c(2L,1L)
  ),
  identical(
    count_summary$entitled,c(10L,9L)
  ),
  identical(
    count_summary$pending_cancel,c(1L,0L)
  )
)

print(count_summary)
```

**Số hợp đồng active thương mại 8 không bằng số người trả tiền thật**, vì S11 có recurring discount 100%. Nếu cần số người duy nhất, cần thêm user ID và định nghĩa mối quan hệ user–subscription.

### 10.6. Bridge tại boundary, kiểm tra ba subscription thay đổi

```r
before <- snap[snap$snapshot=="t0",,drop=FALSE]
after <- snap[snap$snapshot=="t1",,drop=FALSE]

idx <- match(before$id,after$id)
stopifnot(!anyNA(idx))

bridge <- data.frame(
  id=before$id,
  mrr_t0_k=before$net_mrr_k,
  mrr_t1_k=after$net_mrr_k[idx],
  stringsAsFactors=FALSE
)
bridge$delta_k <- bridge$mrr_t1_k-bridge$mrr_t0_k

nonzero <- bridge[bridge$delta_k!=0,,drop=FALSE]

stopifnot(
  setequal(nonzero$id,c("S02","S08","S12")),
  nonzero$delta_k[nonzero$id=="S02"]==100,
  nonzero$delta_k[nonzero$id=="S08"]==-450,
  nonzero$delta_k[nonzero$id=="S12"]==500,
  sum(bridge$delta_k)==150,
  sum(after$net_mrr_k)-sum(before$net_mrr_k)==150
)

print(nonzero)
print(bridge)
```

**Chỉ các delta MRR khác 0 được đưa vào waterfall tiền.** S13 chuyển TRIAL→TRIAL_EXPIRED không có delta MRR, nhưng vẫn cần báo trong conversion funnel.

### 10.7. Unit tests cho end-exclusive và grace

```r
get_sub <- function(sid) {
  x <- subs[subs$id==sid,,drop=FALSE]
  stopifnot(nrow(x)==1L)
  x
}

stopifnot(
  state_at(get_sub("S08"),t0)=="CANCEL_PENDING",
  state_at(get_sub("S08"),t1)=="CANCELLED",
  state_at(get_sub("S12"),t0)=="SCHEDULED",
  state_at(get_sub("S12"),t1)=="PAID_ACTIVE",
  state_at(get_sub("S13"),t0)=="TRIAL",
  state_at(get_sub("S13"),t1)=="TRIAL_EXPIRED",
  state_at(
    get_sub("S05"),
    local_time("2026-10-24 23:59:59")
  )=="TRIAL",
  state_at(
    get_sub("S05"),
    local_time("2026-10-25 00:00:00")
  )=="PAID_ACTIVE",
  state_at(
    get_sub("S06"),
    local_time("2026-11-04 23:59:59")
  )=="GRACE_AT_RISK",
  state_at(
    get_sub("S06"),
    local_time("2026-11-05 00:00:00")
  )=="SUSPENDED",
  isTRUE(all.equal(
    discount_at(get_sub("S02"),t0),.20
  )),
  isTRUE(all.equal(
    discount_at(get_sub("S02"),t1),0
  ))
)

cat("R boundary tests PASS\n")
```

**Thời gian đến hạn grace và cancellation là điều kiện trạng thái.** Với code thực, dùng test harness chạy mỗi policy version và kiểm tra từng giây ranh giới, đặc biệt khi timezone của warehouse khác timezone của sản phẩm.

### 10.8. Phép thử thay đổi grace sang ba ngày trong R

Nếu đổi chính sách grace từ `7` ngày thành `3` ngày:

```r
original_grace <- grace_days
grace_days <- 3

short_t0 <- make_snapshot("t0",t0)
short_t1 <- make_snapshot("t1",t1)

stopifnot(
  sum(short_t0$net_mrr_k)==2300,
  sum(short_t1$net_mrr_k)==2200,
  sum(short_t1$net_mrr_k)
    -sum(short_t0$net_mrr_k)==-100
)

# Khôi phục policy gốc để không làm các phép
# kiểm tra phía sau bị đổi ngầm.
grace_days <- original_grace
stopifnot(grace_days==7)

cat("Short-grace scenario:",2200-2300,"\n")
```

**Chỉ là phép nhạy chính sách.** Không xem chênh `−100` nghìn trong kịch bản grace 3 ngày là doanh thu thực hay tác động nhân quả của việc thắt chặt dunning.

## 11. Phân tích thuê bao từ KPI đến quyết định kinh doanh

### 11.1. Báo cáo nên có ba lớp, không chỉ một dòng MRR

**Lớp A — Commercial run rate:**

- `NetMRR` và `EligibleListMRR` theo subscription.
- MRR theo gói tháng/năm, theo phân khúc và theo phiên bản giá.
- Phần giảm bởi recurring discounts.
- MRR trong grace và MRR sau khi loại grace nếu doanh nghiệp cần metric phụ.

**Lớp B — Lifecycle và entitlement:**

- Trial đang hoạt động, trial expired chưa converted, conversion to paid.
- Commercial entitled và monetizing.
- Cancellation requested, scheduled to cancel, cancellation effective.
- Past due in grace, suspended, reactivated.

**Lớp C — Billing/finance đối soát:**

- Invoices issued/due/overdue.
- Settled collections, refunds, adjustments.
- Recognized revenue và deferred revenue nếu có.
- Sự khác biệt giữa run rate, amount invoiced và amount collected.

**Không đặt ba lớp lên một trục tiền rồi cộng các metric với nhau.** Ví dụ `AtRiskMRR=250` là **một phần của `NetMRR=2.300`**, không phải một khoản cộng thêm 250 vào revenue.

### 11.2. Bảng scorecard có thể dùng ngay

| Metric | Snapshot cuối 31/10 `t_0` | Snapshot đầu 01/11 `t_1` | Cách hiểu |
|---|---:|---:|---|
| **List MRR đủ điều kiện** | 2.700 | 2.750 | Nghìn VND/tháng, trước recurring discount |
| **Net MRR** | **2.300** | **2.450** | Nghìn VND/tháng, sau recurring discount |
| **Recurring discount impact** | **400** | **300** | List−Net; S02 hết giảm, S11 vẫn 100% |
| **At-risk MRR trong grace** | 250 | 250 | Đã nằm trong Net MRR |
| **Commercial entitled** | 8 | 8 | Thuê bao thương mại còn entitlement |
| **Monetizing count** | 7 | 7 | Thuê bao có MRR dương |
| **Trial count** | 2 | 1 | S13 hết trial, chưa paid |
| **Pending cancel count** | 1 | 0 | S08 pending đến đúng thời điểm hiệu lực |
| **Effective churn MRR ở boundary** | — | **450** | S08: MRR 450→0 |
| **New paid MRR ở boundary** | — | **500** | S12: MRR 0→500 |
| **Discount expiry uplift** | — | **100** | S02: 400→500 |
| **MRR bridge net change** | — | **+150** | 100−450+500 |

Tất cả giá trị tiền ở bảng tính bằng **nghìn VND/tháng**, không phải doanh thu được ghi nhận trong tháng. Với company dashboard, cần hiện **policy_version, as_of_at, ledger_snapshot_at** ở phần metadata để tránh so nhầm.

### 11.3. Một đoạn báo cáo dành cho Product/Finance

> “Trên **13 thuê bao giả định** và chính sách MRR đã khóa, run rate cuối tháng 10 tại **31/10/2026 23:59:59 +07** là **2.300.000 VND/tháng**. Tại đúng **01/11/2026 00:00 +07**, MRR tăng thành **2.450.000 VND/tháng**, chênh **+150.000 VND/tháng (+6,52%)**. Cầu nối được đối soát theo từng subscription: **S02 hết giảm giá recurring +100.000**, **S08 hủy có hiệu lực cuối kỳ −450.000** và **S12 bắt đầu trả phí +500.000**. S08 đã yêu cầu hủy từ 15/10 nhưng vẫn đóng góp MRR ở snapshot 31/10; S13 hết trial tại 01/11 nhưng chưa được kích hoạt paid, nên không tạo MRR. Có **250.000 VND/tháng** MRR đang trong grace của S06 ở cả hai snapshot; đây là phần có rủi ro thu tiền, không phải tiền đã thu. S11 được recurring discount 100%, vẫn có entitlement nhưng không tạo MRR dương. Chỉ số này phản ánh **run rate tại thời điểm**, không đại diện cho hóa đơn, tiền thu hay doanh thu kế toán của tháng 11.”

**Không viết:** “Đã thu thêm 150.000 VND trong một giây”, “S08 churn từ 15/10” hoặc “S13 tự động trả phí ngày hết trial”.

### 11.4. Báo cáo pending cancellation riêng với churn thực

Đối với S08:

| Thời điểm | Cancellation requested? | Cancellation effective? | MRR | Ghi nhận trong metric nào? |
|---|---|---|---:|---|
| **14/10** | Chưa | Chưa | **450** | Active |
| **15/10 12:00** | Có | Chưa | **450** | Scheduled to cancel, chưa churn |
| **31/10 23:59:59** | Có | Chưa | **450** | EOM MRR và scheduled cancellation MRR |
| **01/11 00:00** | Có | **Có** | **0** | Effective cancellation/churn MRR tại boundary |

**Cancellation intent rate** có thể là chỉ số dự báo quan trọng, nhưng **khác churn rate theo effective end**. Nếu khách rút yêu cầu hủy trước ngày hiệu lực, có thể không có churn thực tế, dù đã từng xuất hiện trong thống kê hủy dự kiến.

### 11.5. “New MRR”, “Expansion”, “Churn” và discount expiry

Để đánh giá chênh `MRR_{t_1}-MRR_{t_0}`, có thể dùng các bucket **chính sách minh họa**:

- **New paid MRR:** thuê bao chưa đủ điều kiện MRR ở `t_0`, kích hoạt paid hợp lệ ở `t_1` (S12 **+500**).
- **Churn MRR:** MRR dương ở `t_0`, về 0 ở `t_1` do cancellation effective (S08 **−450**).
- **Discount expiry uplift:** net MRR tăng do recurring discount hết hạn (S02 **+100**).
- **Grace suspension loss:** MRR về 0 do quá hạn vượt grace (không có sự kiện mới giữa hai snapshot chính).
- **Reactivation MRR:** từ suspended/cancelled về paid theo activation mới (không có ở bridge chính).
- **Plan expansion/contraction:** giá gói/seat/quantity theo hợp đồng đổi (không có ở toy).

Một công ty có thể gộp discount expiry vào **Expansion MRR**. Nếu vậy cần công bố định nghĩa, và **không đồng thời cộng nó trong cả Expansion và Discount Expiry**. Điều quan trọng là **mỗi subscription delta được phân loại đúng một lần trong phép đối soát tiền**, hoặc có một cơ chế phân bổ tương tác rõ ràng nếu nhiều sự kiện đồng thời.

### 11.6. Tăng MRR nhưng monetizing count không đổi

Ở `t_0` có 7 subscriptions MRR dương, và ở `t_1` cũng 7. Nếu ai đó kết luận “số khách trả phí không đổi, nên MRR không đổi”, họ đã bỏ qua:

- Giá thực thu đang chịu discount có thể thay đổi.
- Subscription giá cao/thấp vào và ra thay nhau.
- Billing interval và plan mix khác.
- Chỉ số `subscription_count` không dùng trọng số số tiền.

**Net MRR phải tổng giá trị theo subscription; không thể suy từ biến động số lượng một mình.**

### 11.7. Tỷ lệ trial-to-paid không thể chỉ lấy `new paid MRR/trial count`

S05 từng trial rồi đã paid từ 25/10. S12 bắt đầu paid ở `t_1` nhưng **không có trial**. S13 trial expired và **không paid**. Nếu chỉ nhìn `NewMRR=500` và `TrialCount(t_0)=2` rồi tính “trial conversion rate”, mẫu số/tử số **không cùng cohort**.

Đo trial conversion đúng hơn:

\[
\operatorname{TrialConversionRate}(H)
=\frac{
\#\{\text{trial cohort đủ thời gian theo dõi đã paid trong }H\}
}{
\#\{\text{trial cohort đủ thời gian theo dõi}\}
}.
\]

Phải chốt:

- Cohort theo **trial_started_at** hay **trial_ended_at**.
- Hạn theo dõi `H` tính từ mốc nào.
- Có tính early conversion trước trial end không.
- Các trial còn đang diễn ra có đủ thời gian follow-up chưa.
- Trial extension, multiple trials/user, partial activation và account merge.

**Không coi trial S04 chưa hết kỳ là conversion failure chỉ vì snapshot được chốt trước ngày 03/11.**

### 11.8. Tác động của grace tới cả trải nghiệm và tiền thu

Giữ grace 7 ngày có thể:

- Giảm mất entitlement đột ngột với khách gặp lỗi thanh toán.
- Tăng cơ hội recovery nếu payment retry thành công.
- Nhưng giữ `NetMRR` trong grace lâu hơn, dù tiền chưa được thu.

Rút còn 3 ngày có thể khiến reported MRR tại `t_1` giảm thêm **250 nghìn** trong **kịch bản toy**, nhưng **không chứng minh** rằng chính sách ba ngày gây mất doanh thu hoặc giảm/không giảm thu hồi ngoài đời.

Để đánh giá causal effect của dunning/grace policy, cần theo dõi:

- Probability of recovery theo overdue age.
- Payment success và thời gian settlement.
- Reactivation, complaints, support cost, chargebacks.
- Retention dài hạn/CLV và fairness trải nghiệm.
- Thí nghiệm/quasi-experiment hợp lệ, không chỉ so MRR sau khi đổi policy.

**Đánh giá một quy tắc có thể gồm hai câu hỏi độc lập:** (1) Quy tắc **định nghĩa** MRR ra sao? (2) Quy tắc **vận hành** có làm thay đổi hành vi/giá trị thật không?

## 12. Chốt policy như một hợp đồng dữ liệu có thể kiểm toán

### 12.1. Bảng quyết định cuối cùng cho bài

| Trường hợp | Entitlement ở as-of | Commercial MRR eligibility | Net MRR theo chính sách toy |
|---|---|---|---|
| Trial còn hiệu lực, chưa paid | Có | **Không** | **0** |
| Trial hết, không paid | Không | **Không** | **0** |
| Trial đã chuyển paid hợp lệ | Có | **Có** | List MRR sau recurring discount |
| Paid, không discount | Có | Có | List MRR |
| Paid, recurring discount 20% còn hạn | Có | Có | **80% list MRR** |
| Paid, recurring discount 100% còn hạn | Có | Có | **0** |
| Paid, one-time invoice voucher | Có | Có | **Không trừ voucher vào recurring MRR** |
| Past due trong grace 7 ngày | Có | **Có**, có cờ risk | List MRR sau recurring discount |
| Past due quá grace, chưa recovery | Không | **Không** | **0** |
| Cancel requested nhưng end chưa tới | Có nếu không điều kiện loại khác | Có nếu đủ paid/grace | MRR theo chính sách hiện hành |
| Cancel effective ngay tại as-of | **Không** | **Không** | **0** |
| Scheduled service_start ở tương lai | Chưa | **Không** | **0** |
| Annual paid contract còn hiệu lực | Có | Có | Cycle price/12, sau recurring discount |

**Không dùng bảng này như quy phạm kế toán hay luật sản phẩm.** Đây là policy minh họa để tạo metric nhất quán. Nếu Finance quyết định past-due phải bị loại ngay, phải đặt **policy version khác** và tính lại toàn bộ series, không âm thầm thay định nghĩa mid-report.

### 12.2. Tên metric nên thể hiện scope

Thay vì một cột `mrr` mơ hồ:

- `subscription_net_mrr_k_vnd_asof`.
- `subscription_list_mrr_k_vnd_asof`.
- `grace_at_risk_mrr_k_vnd_asof`.
- `commercial_entitled_subscription_count`.
- `trial_entitled_subscription_count`.
- `positive_mrr_subscription_count`.
- `scheduled_cancel_mrr_k_vnd_asof`.
- `effective_cancel_churn_mrr_k_vnd_between_snapshots`.

**Tên dài hơn một chút nhưng giảm sự nhập nhằng**, nhất là khi Product, Billing, Finance và Growth có thói quen dùng từ “active”, “paid”, “revenue” khác nhau.

### 12.3. Khóa báo cáo, phân quyền, và nguồn authoritative

Một bảng curated nên có:

| Cột | Mục đích |
|---|---|
| `tenant_id`, `subscription_id` | Khóa scope và hợp đồng |
| `canonical_user_id` | Mapping người dùng, có kiểm soát quyền riêng tư |
| `as_of_at` | Snapshot timestamp |
| `policy_version` | Công thức state/MRR đã chốt |
| `input_watermark_at` | Mốc nguồn ingestion đã sẵn sàng |
| `ledger_snapshot_at` | Snapshot billing/finance áp dụng |
| `plan_version_id` | Đúng giá/interval ở effective time |
| `subscription_state` | State resolver output |
| `entitled_flag`, `commercial_flag` | Các trạng thái dùng để đếm |
| `net_mrr_vnd`, `list_mrr_vnd` | Số tiền đã chuẩn hóa |
| `at_risk_mrr_vnd` | Tập con MRR cần giám sát |
| `cancel_pending_flag` | Intent không đồng nghĩa churn |
| `issue_codes` | Missing/invalid/conflicting dữ liệu |

**Không hiển thị PII hoặc payment details không cần thiết trong dashboard.** Chỉ chia sẻ aggregate hoặc các ID kỹ thuật dưới phân quyền thích hợp.

### 12.4. Bốn bất biến phải đối soát ở mỗi lần refresh

**Bất biến 1 — Một subscription chỉ một dòng ở một as-of/policy:**

\[
\operatorname{count}(tenant,subscription,asof,policy)
=1.
\]

**Bất biến 2 — Cộng MRR từ detail đến tổng:**

\[
\operatorname{NetMRR}_{dashboard}(t)
=\sum_i\operatorname{NetMRR}_i(t).
\]

**Bất biến 3 — Bridge theo ID:**

\[
\boxed{
\sum_i\left[
\operatorname{NetMRR}_i(t_1)
-\operatorname{NetMRR}_i(t_0)
\right]
=\operatorname{NetMRR}(t_1)
-\operatorname{NetMRR}(t_0).
}
\]

**Bất biến 4 — Risk là tập con của MRR:**

\[
0\le\operatorname{AtRiskMRR}(t)
\le\operatorname{NetMRR}(t)
\]

trong chính sách toy với MRR không âm.

Nếu một bất biến không đạt, **đừng tự điều chỉnh số ở dashboard**; điều tra grain, mapping, mốc thời gian, effective end, trạng thái và discount stacking.

### 12.5. Hai báo cáo có thể khác nhau mà cùng đúng

Giả sử Product báo ở `t_0`:

- “**10 subscriptions có entitlement**” gồm 8 commercial + 2 trial.

Finance/Billing báo:

- “**7 subscriptions đang tạo MRR dương**”.
- “**2.300.000 VND/tháng net MRR**”.
- “**250.000 VND/tháng đang trong grace**”.

Không có mâu thuẫn nếu **định nghĩa khác nhau được công bố**. Tranh luận chỉ xảy ra khi gọi cả ba là “active paying subscriptions” rồi so các con số.

### 12.6. Ưu tiên QA theo rủi ro tài chính

Một thứ tự thực dụng:

1. **Duplicate subscription IDs / JOIN fan-out:** có thể nhân mọi KPI.
2. **Boundary cancellation và grace:** trực tiếp làm churn/MRR lệch.
3. **Discount recurring vs one-time:** có thể sai run rate nhiều kỳ.
4. **Annual normalization:** có thể khiến MRR bị phồng gấp 12 lần.
5. **Trial activation rules:** sai trial conversion/new paid MRR.
6. **Late events, refund, restatement:** sai lịch sử và so sánh giữa báo cáo.
7. **Metric naming/lineage:** người dùng báo cáo có thể diễn giải sai dù phép tính đúng.

**Không nên ưu tiên sửa một số đếm trial nhỏ mà bỏ qua lỗi annual MRR hoặc nhân subscription qua invoice events**, vì tác động tới báo cáo tài chính có thể lớn hơn nhiều.

## 13. Những lỗi phổ biến và cách tránh

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Gọi mọi `subscription_status='active'` là “đã trả tiền” | Trial, grace, discount 100% có thể bị đếm như cash-paying | Tách lifecycle/entitlement/billing/MRR. |
| Tính trial vào MRR dù chưa paid activation | Phồng MRR, sai conversion-to-paid | Trial MRR=0, chỉ kích hoạt paid khi có event đủ điều kiện. |
| Trial hết tự động tạo paid MRR | S13 sai thành +180 dù không paid | Cần `paid_effective_at` có nguồn đáng tin. |
| Coi S04 chưa hết trial là failure | Bias conversion rate do chưa đủ thời gian theo dõi | Chốt trial cohort và maturity/horizon. |
| Dùng ngày trial end cho paid start khi thanh toán thất bại | Tạo phantom paid subscribers | Phân biệt hết thử và thành công chuyển gói. |
| Dùng voucher một lần để giảm MRR lâu dài | S03 bị tính thiếu recurring run rate | One-time coupon ảnh hưởng invoice, không tự ảnh hưởng MRR. |
| Bỏ recurring discount khi tính net MRR | S02 t0 sai 500 thay vì 400 | Áp đúng effective interval và tỷ lệ discount. |
| Discount hết ở `t_1` nhưng vẫn dùng `t<=discount_end` | S02 t1 bị thiếu 100 | Khoảng hiệu lực `[start,end)`. |
| Discount 100% làm xóa luôn subscription khỏi mọi số đếm | S11 mất entitlement | Tách commercial entitled và monetizing. |
| Trừ nhiều coupons/discounts mà không có stacking rule | Giá âm/không thể đối soát | Có hợp đồng giảm giá, cap và thứ tự áp dụng. |
| Gói năm thu 1.200 nghìn bị tính MRR 1.200 | MRR gấp 12 lần mức quy đổi của S10 | `ListMRR=cycle_price/billing_months`. |
| Coi cash collected của gói năm là recognized revenue tháng đầu | Dễ ghi nhận sai doanh thu tài chính | Ledger recognized revenue và deferred revenue riêng. |
| Quá hạn là tự động churn ngay | Grace bị bỏ qua, metric lệch policy | Dùng `past_due_at` và grace end đúng mốc. |
| Đã ở grace thì coi tiền chắc chắn thu được | Nhầm run rate với cash | Báo `at_risk_mrr` và accounts receivable riêng. |
| Hết grace mà vẫn giữ MRR vô hạn | S07 bị tính thêm 350 | `t>=grace_end` → suspended MRR=0 trong policy này. |
| Khôi phục sau quá hạn rồi tự backfill quá khứ | Viết lại lịch sử ngoài chính sách | Ghi `reactivation_effective_at`, version restatement. |
| Cộng `AtRiskMRR` vào `NetMRR` | Double count S06 | At-risk là tập con của net. |
| Khách bấm hủy ngày 15 nên MRR về 0 ngày 15 | S08 bị churn sớm 450 | Dùng `cancel_effective_at`, không dùng `requested_at`. |
| Hủy cuối kỳ nhưng tính còn active ở đúng `effective_at` | S08 bị tính thừa 450 tại `t_1` | So `t<effective_end`, không `t<=end`. |
| Đếm “pending cancel” là “effective churn” cùng tháng | Làm churn quá sớm hoặc double count | Scheduled vs effective metrics riêng. |
| Subscription vừa hết grace vừa hủy và bị trừ hai lần | Churn waterfall quá âm | Xác định state precedence và delta theo account. |
| Chỉ so record count 13→13 để kết luận MRR không đổi | MRR đã tăng 150 | Tính MRR money-weighted và bridge ID. |
| Số monetizing 7→7 nghĩa không có net new/churn | S08 ra/S12 vào có thể bù nhau | Xem transitions/gross flows và revenue delta. |
| Lấy invoice count làm subscription count | Một subscription có nhiều invoices | Aggregate theo subscription ID và snapshot. |
| JOIN subscription × invoice × payment rồi SUM MRR | Fan-out tạo tiền ảo | Resolve từng nguồn tới subscription grain. |
| Dùng `current_status` để tái tạo kỳ trước | History bị viết lại theo ngày hiện tại | Event-time/effective intervals và as-of snapshots. |
| So chuỗi text timestamp thay vì timestamp-aware values | Sai boundary/timezone | Chuẩn hóa timezone và kiểu dữ liệu. |
| Dùng ngày cuối tháng 23:59:59 ở mọi timezone làm chuẩn bắt buộc | Có fractional seconds và lịch tính theo timezone khác | Dùng mốc đóng–mở/snapshot rõ ràng. |
| MRR đầu tháng 11 là doanh thu được ghi nhận tháng 11 | Nhầm run rate với accounting | Tách recognized revenue theo service/recognition period. |
| Tỷ lệ churn chỉ lấy cancel requests/paid subscription count | Không phản ánh effective churn/mẫu số đúng | Định nghĩa cohort, hazard, time window và MRR churn. |
| Trial conversion tính new paid MRR / trial count | S12 không có trial, S04 chưa đủ thời gian | Dùng trial cohort đủ maturity và paid activation. |
| Lấy `MRR_t1-MRR_t0` làm hiệu quả causal của chính sách | Snapshot là kế toán mô tả | Cần experiment/counterfactual nếu muốn tác động chính sách. |
| Đổi grace từ 7 sang 3 ngày rồi so chuỗi không version | S06 thay state do định nghĩa chứ không do hành vi | Ghi `policy_version` và tính lại lịch sử khi so. |
| Thiếu ledger snapshot/ingestion watermark | Event đến trễ làm số tháng trước âm thầm đổi | Lưu nguồn, as-of, revision và reconciliation notes. |
| Bỏ qua giảm giá/voucher vì báo net MRR nhìn vẫn tăng | Không đối soát tài chính, sai chi phí thực thu | Đọc invoice, cash, refunds và recognized revenue riêng. |
| Trộn VND với nghìn VND | MRR sai 1.000 lần | Ghi đơn vị ở từng trường, kiểm tra khi chuyển đổi. |
| Dùng đơn vị user thay subscription khi một người có nhiều gói | Sai denominator và loại churn | Khóa `COUNT(DISTINCT user_id)` hoặc subscription ID theo câu hỏi. |
| Coi bộ toy 13 bản ghi như chính sách đã có của công ty | Chưa kiểm chứng hợp đồng thực và hệ thống billing | Nêu giả định; xác nhận policy và owner trước production. |

## 14. Bài tập tự luyện

**Bài 1–14 và 18–20** dùng **bộ dữ liệu 13 subscription** của mục 4 và hai snapshot `t_0`/`t_1`, trừ chỗ đề nói rõ là **một kịch bản độ nhạy riêng**. **Bài 15–17** là các trường hợp giả định bổ sung, **không cộng dồn** vào bộ toy chính. Hãy tự giải trước khi mở đáp án.

### Bài 1 — Định nghĩa trial và paid

Cho S04, S05 và S13. Ở `t_0` và `t_1`, mỗi thuê bao ở trạng thái nào? Thuê bao nào đã chuyển từ trial sang paid trước hai snapshot? Vì sao S13 hết trial không tạo new MRR?

### Bài 2 — Giảm giá recurring

S02 có giá gói **500 nghìn VND/tháng**, recurring discount **20%** trong khoảng đến trước 01/11 00:00. Tính MRR ở `t_0` và `t_1`. Chênh thuộc bucket nào của waterfall?

### Bài 3 — Voucher một lần

S03 có gói **200 nghìn VND/tháng**, voucher một lần **100 nghìn** trên invoice đầu. Tính net MRR của S03 ở hai snapshot và số tiền còn phải thu ở invoice đầu nếu không có thuế/phí/credit khác. Vì sao hai số tiền khác?

### Bài 4 — Quá hạn và grace

S06 quá hạn 29/10 00:00, S07 quá hạn 20/10 00:00. Với grace **7 ngày tròn**, tính grace end exclusive của từng thuê bao, state và MRR ở hai snapshot. Nếu xem riêng `AtRiskMRR` thì tổng là bao nhiêu?

### Bài 5 — Hủy cuối kỳ

S08 đã yêu cầu hủy ngày 15/10 12:00 nhưng `cancel_effective_at=01/11 00:00`. Tính state/MRR ở `t_0,t_1`, scheduled cancel MRR cuối tháng 10 và effective churn MRR tại ranh giới. Tại sao không ghi churn ngày yêu cầu?

### Bài 6 — Hủy tức thời

S09 đã hủy tức thời từ 10/10 00:00. Có tính vào MRR cuối tháng 10 hoặc đầu tháng 11 không? Việc subscription record còn trong kho có nghĩa nó đang hoạt động không?

### Bài 7 — Gói năm

S10 có hóa đơn gói năm **1.200.000 VND/12 tháng**. Tính list/net MRR ở cả hai snapshot. Nếu dashboard cộng nguyên **1.200 nghìn** thay vì **100 nghìn**, số MRR `t_0` và `t_1` sẽ phồng thêm bao nhiêu?

### Bài 8 — Recurring discount 100%

S11 có gói tháng **300 nghìn**, recurring discount 100% chưa có ngày kết thúc. S11 có được tính vào `commercial_entitled_count` và `monetizing_count` không? MRR là bao nhiêu?

### Bài 9 — Dựng tổng MRR

Tính net MRR của 13 subscription ở `t_0` và `t_1` bằng cách liệt kê các ID có MRR dương. Tính chênh tiền và phần trăm thay đổi.

### Bài 10 — List MRR và at-risk

Tính list MRR của các subscription thương mại đủ điều kiện ở cả hai snapshot, tổng recurring discount, và net MRR sau discount. Tính at-risk MRR, cùng `NetMRRExcludingGrace` tại mỗi snapshot. Có được cộng AtRiskMRR vào NetMRR để ra “total revenue” không?

### Bài 11 — Counts

Đếm số subscription records, commercial entitled, monetizing, trial và total entitled ở mỗi snapshot. Vì sao `commercial_entitled_count` không bằng `monetizing_count`? Vì sao `monetizing_count` không đổi dù MRR tăng?

### Bài 12 — Bridge đúng trên subscription ID

Liệt kê các subscription có net MRR khác nhau ở `t_0` và `t_1`, chênh của từng ID, rồi giải thích tổng `+150` nghìn. Tại sao S07 và S13 không đóng góp tiền trong bridge này?

### Bài 13 — Đổi grace thành ba ngày (độ nhạy riêng)

Giữ toàn bộ dữ liệu nhưng thay `grace_days` từ 7 xuống **3**. Tính net MRR ở `t_0,t_1`, chênh lệch và phần thay đổi do S06. Đó có phải bằng chứng rút grace ba ngày làm giảm số tiền thu thực không?

### Bài 14 — Đổi một-time voucher thành recurring discount (độ nhạy riêng)

Thay voucher một lần S03 bằng **recurring discount 50%** còn hiệu lực qua cả hai snapshot, giữ mọi dữ kiện khác. Tính net MRR của S03, tổng MRR hai thời điểm và bridge mới.

### Bài 15 — Trial chuyển paid đúng boundary (tình huống riêng)

Thay giả định S13: ở đúng `01/11 00:00`, khách hoàn tất paid activation cho gói tháng **180 nghìn VND**. Tính MRR tổng ở `t_1` và chênh so với `t_0`. Có thể làm vậy trong dữ liệu gốc nếu chưa có paid event không?

### Bài 16 — Hủy sớm (tình huống riêng)

Giả sử S08 không hủy cuối kỳ mà hủy **có hiệu lực ngay 15/10 12:00**; các thuê bao khác giữ nguyên. Tính MRR ở `t_0,t_1` và bridge. Hãy giải thích vì sao số chênh giữa hai snapshot có thể **tăng** dù doanh nghiệp đã mất MRR sớm hơn.

### Bài 17 — Discount và cancel cùng lúc (tình huống riêng)

Một gói **500 nghìn VND/tháng** được giảm recurring 20% cho tới trước 01/11, đồng thời cancel effective đúng **01/11 00:00**. Tính net MRR một giây trước và đúng tại boundary. Có được ghi price uplift +100 nghìn vào net MRR cuối không?

### Bài 18 — Khác nhau giữa MRR và tiền đã thu

Giải thích vì sao có thể đồng thời đúng rằng: S10 có cash collected **1.200.000 VND** trên một invoice năm nhưng MRR chỉ **100.000 VND/tháng**; S03 có invoice đầu **100.000 VND** sau voucher nhưng MRR **200.000 VND/tháng**; S06 có MRR **250.000 VND/tháng** dù khoản gia hạn đang overdue.

### Bài 19 — Phát hiện lỗi data model

Một subscription có 3 payment attempts và 2 invoice events; bảng dimension subscription chứa MRR **300.000 VND/tháng**. Nếu JOIN cả hai bảng thô vào subscription và SUM MRR, con số có thể phồng thành bao nhiêu? Nêu cách sửa và hai kiểm tra tự động nên có.

### Bài 20 — Viết memo 7–9 câu

Viết báo cáo cho Product/Growth/Finance với đủ: **chính sách trial**, **recurring vs one-time discount**, **grace 7 ngày**, **cancel at period end**, hai mốc thời gian, MRR `t_0,t_1`, bridge, at-risk và giới hạn của MRR so với cash/recognized revenue. Không kết luận causal effect hoặc nói tiền đã thu thêm khi chỉ có snapshot.

## 15. Đáp án và giải thích

<details>
<summary>Mở đáp án sau khi tự giải</summary>

**Bài 1.** S04 ở `t_0,t_1` đều là **TRIAL** vì trial hết 03/11 và chưa có paid activation, MRR **0/0**. S05 ở cả hai snapshot là **PAID_ACTIVE**, MRR **600/600** nghìn, vì trial kết thúc và paid được kích hoạt **25/10**. S13 ở `t_0` là **TRIAL**, ở `t_1` là **TRIAL_EXPIRED**, MRR **0/0**. **S05** là trial đã chuyển paid trước hai snapshot. S13 không được chuyển paid chỉ vì hết trial; thiếu sự kiện paid hợp lệ.

**Bài 2.** S02 list MRR **500** nghìn. Trong `[01/10,01/11)` discount 20%, net MRR `500(1-0,2)=400` ở `t_0`. Tại đúng `t_1=01/11 00:00`, discount đã hết hiệu lực, net MRR **500**. Chênh **+100 nghìn VND/tháng**, thuộc **Discount Expiry Uplift** theo bridge bài, không phải subscription acquisition.

**Bài 3.** S03 net MRR **200/200 nghìn VND/tháng**. Hóa đơn đầu `200−100=100` nghìn VND nếu không có thuế/phí/credit khác. Coupon `ONE_TIME` chỉ giảm một invoice theo chính sách, không giảm giá lặp lại đã cam kết trong MRR quản trị. Finance cần ghi nhận voucher đúng ở doanh thu/chiết khấu thực tế.

**Bài 4.** S06: `past_due_at=29/10`, grace 7 ngày hết **05/11 00:00**; `t_0,t_1` đều trước grace end nên `GRACE_AT_RISK`, MRR **250/250**. S07: quá hạn 20/10, grace hết **27/10 00:00**, nên ở cả hai snapshot là `SUSPENDED`, MRR **0/0**. Tổng `AtRiskMRR(t_0)=AtRiskMRR(t_1)=250` nghìn VND/tháng do S06; số này **đã nằm trong NetMRR**, không phải cash.

**Bài 5.** S08 `t_0` là `CANCEL_PENDING`, MRR **450**. Ở `t_1` đúng `cancel_effective_at`, là `CANCELLED` và MRR **0**. `ScheduledCancelMRR(t_0)=450`; effective cancellation churn MRR qua boundary là **−450** (hay churn magnitude **450** nếu báo trị tuyệt đối). Yêu cầu hủy ngày 15/10 mới là **intent**; quyền và contract còn hiệu lực tới trước 01/11.

**Bài 6.** S09 `cancel_effective_at=10/10 00:00`; `t_0,t_1` đều sau đó, nên **CANCELLED, MRR 0**. Bản ghi lịch sử vẫn được giữ để audit/cohort, không tự là subscription đang tạo MRR hoặc entitlement.

**Bài 7.** S10 `1.200/12=100` nghìn VND/tháng ở cả `t_0` và `t_1`. Nếu thay nhầm 100 bằng 1.200, từng snapshot **bị phồng 1.100 nghìn**: MRR `t_0` sai thành **3.400**, `t_1` sai thành **3.550** nghìn. Bridge giữa hai snapshot vẫn **+150** nếu cùng sai ở cả hai, nhưng **cả hai mức MRR tuyệt đối đều sai**.

**Bài 8.** S11 có contract/entitlement trong chính sách, nên **commercial_entitled=TRUE**. Recurring discount **100%** khiến net MRR `300(1-1)=0` ở cả hai mốc, nên **monetizing=FALSE**. Không được tự khẳng định khách đã chuyển tiền vì nguồn đang nói về entitlement và giá hợp đồng.

**Bài 9.** Ở `t_0` các MRR dương là: S01 **300**, S02 **400**, S03 **200**, S05 **600**, S06 **250**, S08 **450**, S10 **100**; tổng **2.300 nghìn VND/tháng**. Ở `t_1`: S01 **300**, S02 **500**, S03 **200**, S05 **600**, S06 **250**, S10 **100**, S12 **500**; tổng **2.450**. Chênh **+150 nghìn**, tỷ lệ `150/2.300≈+6,52\%`.

**Bài 10.** `t_0` list MRR đủ điều kiện **2.700**, recurring discount **400** (S02 100, S11 300), net **2.300**. `t_1` list MRR **2.750**, discount **300** (S11), net **2.450**. `AtRiskMRR` **250/250**, nên `NetMRRExcludingGrace` **2.050/2.200** nghìn. **Không cộng 250 vào total** vì nó nằm bên trong tổng net MRR.

**Bài 11.** Subscription records **13/13**. Commercial entitled **8/8**. Monetizing **7/7**. Trial **2/1** (S04+S13 ở `t_0`, chỉ S04 ở `t_1`). Total entitled **10/9**. Commercial entitled lớn hơn monetizing vì **S11 có discount 100%**. Monetizing vẫn 7 vì S08 rời và S12 vào, nhưng MRR tăng nhờ mix, discount S02 hết và giá trị từng subscription khác.

**Bài 12.** Chỉ có **S02 +100**, **S08 −450**, **S12 +500**, tất cả tính bằng nghìn VND/tháng. Tổng `100-450+500=+150`. S07 đã hết grace và có MRR=0 **trước** `t_0`, nên không tạo delta mới giữa hai mốc. S13 có trial→trial expired nhưng chưa từng có MRR dương, nên delta bằng 0.

**Bài 13.** Grace ba ngày của S06: từ **29/10 00:00** đến trước **01/11 00:00**. Tại `t_0` S06 còn grace, MRR 250; tại `t_1` grace vừa hết, MRR 0. Net MRR tổng `t_0=2.300`, `t_1=2.200` nghìn. Bridge `+100−450+500−250=\boxed{-100}` nghìn. Đây là **thay policy đo lường** trên cùng dữ liệu toy, không chứng minh cash collection thực giảm do rút grace.

**Bài 14.** Nếu S03 recurring discount 50% có hiệu lực **ở cả hai mốc**, net MRR S03 `200(1-0,5)=100` ở `t_0,t_1`. Tổng MRR `t_0=2.300−100=\boxed{2.200}`; `t_1=2.450−100=\boxed{2.350}`; bridge **+150 nghìn** không đổi. Số tiền giảm so baseline không được nhầm với khuyến mại một lần của ca chính.

**Bài 15.** Nếu S13 paid activation đúng `t_1`, MRR S13 **0→180**, còn các subscription khác giữ nguyên; tổng `MRR(t_1)=2.450+180=\boxed{2.630}` nghìn VND/tháng, chênh từ t0 `2.630−2.300=\boxed{+330}` nghìn. **Không có event paid activation** trong bộ toy chính, nên không được tính +180 khi báo cáo ca chính.

**Bài 16.** Nếu S08 hủy hiệu lực **15/10 12:00** thay vì 01/11, MRR S08 ở **cả hai** snapshot sẽ là 0. Vì vậy `MRR(t_0)=2.300−450=\boxed{1.850}` nghìn, `MRR(t_1)=2.450` nghìn; bridge `2.450−1.850=\boxed{+600}` nghìn. Chênh snapshot **lớn hơn** vì mất MRR xảy ra **trước mốc t0**, bị loại khỏi cả hai kỳ so sánh; điều đó **không đồng nghĩa hoạt động kinh doanh tốt hơn**.

**Bài 17.** Gói 500 có discount recurring 20% còn hiệu lực đến trước 01/11, nên một giây trước boundary MRR **400 nghìn**. Đúng `01/11 00:00`, cancellation effective có ưu tiên, MRR **0**. Chênh **−400 nghìn**. **Không được ghi price uplift +100 vào MRR cuối** sau khi hợp đồng đã hủy; nếu bridge muốn trình bày cả hai event cần một quy ước phân bổ tương tác không double count, tổng delta luôn −400.

**Bài 18.** **S10:** hóa đơn năm có thể thu trước 1.200.000 VND, còn run rate tháng theo `1.200.000/12=100.000`. **S03:** invoice đầu `200.000−100.000=100.000` nhưng recurring run rate theo contract vẫn 200.000. **S06:** MRR 250.000 được giữ vì grace theo policy, dù khoản phải thu quá hạn và cash có thể bằng 0. Ba metric **invoice/cash/MRR** không cùng grain và thời gian, không được ép thành một con số.

**Bài 19.** Nếu JOIN 1 subscription × 3 payment attempts × 2 invoice events, có thể thành **6 joined rows**. `SUM(300.000)` bị nhân thành **1.800.000 VND/tháng** thay vì 300.000. Cách sửa: aggregate/dedup payment và invoice về một dòng/ID hoặc tách chúng khỏi bảng tính MRR; tính MRR theo subscription snapshot duy nhất. Kiểm tra: (i) **one row per subscription/as-of/policy**, (ii) **SUM(detail MRR) trước/sau JOIN không đổi**, (iii) không để status/cancel/refund effective intervals xung đột.

**Bài 20.** Ví dụ: “Chúng tôi dùng chính sách minh họa tính MRR theo thuê bao đủ điều kiện tại `as-of`, trial chưa paid có MRR bằng 0. Giảm giá **recurring** trừ vào net MRR trong khoảng còn hiệu lực, còn voucher **một lần** chỉ giảm invoice của kỳ áp dụng. Quá hạn trong **7 ngày grace** vẫn giữ MRR nhưng được đánh dấu at-risk; quá grace chưa thu hồi thì MRR về 0. Với hủy có hiệu lực **cuối kỳ**, ngày yêu cầu là tín hiệu dự báo, chưa phải effective churn. Trên 13 thuê bao giả định, MRR tại **31/10/2026 23:59:59 +07** là **2.300.000 VND/tháng**, tại đúng **01/11/2026 00:00 +07** là **2.450.000 VND/tháng**. Bridge là **S02 +100.000** do hết discount, **S08 −450.000** do hủy cuối kỳ và **S12 +500.000** do paid activation, tổng **+150.000**. Trong số này có **250.000 VND/tháng** at-risk MRR của S06 trong grace ở cả hai snapshot, không phải tiền đã thu. S13 hết trial nhưng không chuyển paid; S11 discount 100% vẫn có entitlement nhưng net MRR 0. Những con số này mô tả **run rate**, không phải doanh thu đã ghi nhận hay tiền mặt trong tháng, và không là bằng chứng nhân quả của bất kỳ thay đổi sản phẩm nào.”

</details>

## Checklist chốt chính sách và triển khai báo cáo

- [ ] Đã xác định rõ **MRR dùng cho quản trị**, không nhầm với cash, invoices hoặc recognized revenue.
- [ ] Đã chốt **tenant, subscription, customer** và grain của từng chỉ số.
- [ ] Đã chốt **as-of timestamp**, timezone, effective intervals `[start,end)`.
- [ ] Đã phân biệt **event/request time**, **effective time**, **ingested time** và **ledger snapshot time**.
- [ ] Đã xác minh subscription trial **chưa paid** không tạo MRR.
- [ ] Trial conversion chỉ có khi có **paid activation đủ điều kiện**.
- [ ] Trial expired không tự được gán conversion hay revenue churn.
- [ ] Đã chuẩn hóa gói năm/gói nhiều tháng bằng `cycle_price/billing_months`.
- [ ] Đã phân biệt `RECURRING_PERCENT`, `RECURRING_FIXED` và `ONE_TIME` theo hợp đồng.
- [ ] Đã chốt discount start/end, stacking/cap và kiểm tra rate hợp lệ.
- [ ] Discount recurring được tính theo **effective interval**, hết tại `end_at`.
- [ ] Voucher một lần không bị trừ khỏi MRR lặp lại trong policy đã chốt.
- [ ] Thuê bao discount 100% được phân biệt **entitled** với **monetizing**.
- [ ] Đã chốt grace dài bao nhiêu ngày/giờ và tính đúng `grace_end_exclusive`.
- [ ] MRR trong grace được gắn cờ **AT_RISK**, không bị cộng thêm vào tổng MRR.
- [ ] Quá grace, recovery/suspension có **event effective** rõ ràng.
- [ ] Đã tách cancel request, cancel scheduled và cancel effective.
- [ ] Cancel at period end vẫn được tính MRR **trước `cancel_effective_at`**, không tính tại/ sau mốc ấy.
- [ ] Cancel immediate và cancellation refund/proration được xử lý riêng theo chính sách.
- [ ] Nếu vừa overdue vừa cancel pending, có **state precedence** và cờ phụ độc lập.
- [ ] Một subscription không bị trừ churn hai lần do hai events cùng dẫn MRR về 0.
- [ ] Đã kiểm tra S02 **400→500**, S08 **450→0**, S12 **0→500**.
- [ ] Đã kiểm tra S13 **TRIAL→TRIAL_EXPIRED, 0→0** và S07 vẫn suspended.
- [ ] Đã kiểm tra **MRR(t0)=2.300**, **MRR(t1)=2.450** nghìn VND/tháng.
- [ ] Bridge **+100−450+500=+150** nghìn VND/tháng; reconciliation residual ≈0.
- [ ] List MRR **2.700/2.750**, net MRR **2.300/2.450**, discount impact **400/300**.
- [ ] `AtRiskMRR=250` tại cả hai snapshot, không trùng đếm.
- [ ] Đã phân biệt count **13 records / 8 commercial / 7 monetizing / 2→1 trial**.
- [ ] Đã bảo đảm một dòng/subscription/as-of/policy, không JOIN fan-out invoices/payments.
- [ ] Đã kiểm tra thiếu event, event conflict, late ingestion, identity và effective time.
- [ ] Đã khóa plan version, policy version, currency và nguồn giá.
- [ ] Đã đối soát MRR detail với dashboard và bridge account-level với tổng.
- [ ] Nếu phân tích trial conversion/churn rate, đã chốt cohort, denominator và maturity.
- [ ] Nếu thay grace/cancel/discount policy, có phân tích độ nhạy và phiên bản riêng.
- [ ] Không gọi `MRR(t1)−MRR(t0)` là realized revenue, cash hay causal lift.
- [ ] Báo cáo cho người quyết định có **giới hạn**, risk flags và các bước kiểm chứng tiếp theo.
- [ ] Dữ liệu minh họa được gắn nhãn **giả định**, không ghi là chính sách chính thức hoặc QA chuyên môn đã hoàn tất.

## Ghi nhớ

**Tính đúng doanh thu thuê bao bắt đầu bằng chốt quy tắc thời gian và trạng thái, không bắt đầu bằng `SUM(amount)`.** Trong chính sách minh họa: **trial chưa paid có MRR=0**; **recurring discount** làm giảm net MRR khi còn hiệu lực, còn **one-time voucher** ảnh hưởng invoice chứ không tự thay đổi run rate; **quá hạn trong grace 7 ngày** vẫn giữ MRR nhưng báo riêng at-risk; **quá grace** MRR về 0 cho tới khi có recovery hợp lệ; **hủy có hiệu lực cuối kỳ** vẫn đóng góp MRR trước ngày hiệu lực và ngừng từ **đúng boundary**. Với bộ dữ liệu giả định **13 thuê bao**, cuối tháng 10 có **2.300.000 VND/tháng MRR**, mở đầu tháng 11 có **2.450.000 VND/tháng**, chênh **+150.000** từ **S02 hết giảm giá +100.000, S08 hủy có hiệu lực −450.000, S12 bắt đầu paid +500.000**. Khoản **250.000 VND/tháng trong grace** đã nằm trong MRR chứ không phải tiền đã thu; S11 discount 100% vẫn có quyền dùng nhưng tạo MRR 0; S13 hết trial không tự chuyển paid. **MRR không bằng tiền mặt, số tiền hóa đơn hay doanh thu ghi nhận theo chuẩn kế toán**, và bridge giữa hai snapshot không xác định tác động nhân quả của một chính sách. Trong **DATA_ANALYTICS**, hãy xây state machine/as-of data contract, kiểm tra event/effective time, SQL/Python/R, đối soát một dòng/subscription và version chính sách trước khi khuyến nghị về trial, dunning, ưu đãi hoặc churn.









