# Phân biệt giá trị hợp đồng, tiền đã thu và doanh thu định kỳ tháng (MRR)

> **Điểm cốt lõi:** **Giá trị hợp đồng (contract value)** nói về giá trị cam kết trong thời hạn hợp đồng; **tiền đã thu (cash collected)** nói về dòng tiền thực nhận theo ngày thanh toán; **MRR (Monthly Recurring Revenue)** là **giá trị thuê bao định kỳ đã chuẩn hóa về một tháng tại một thời điểm**. Ba con số có thể rất khác nhau mà **đều đúng**. Không lấy hóa đơn năm trả trước làm MRR của một tháng, không coi MRR là tiền đã vào ngân hàng, và không tự xem toàn bộ giá trị giao dịch là doanh thu kế toán đã ghi nhận.

Đây là bài thuộc chương **Doanh thu thuê bao** của module **DATA_ANALYTICS**. Phạm vi module là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài học tập trung vào **hợp đồng đo lường, dữ liệu thời gian hiệu lực, đối soát hóa đơn và thanh toán, MRR waterfall**, cùng cách giải thích hạn chế của từng chỉ số.

**Sau bài học, người học có thể:**

1. Phân biệt **TCV**, **ACV**, **billings**, **cash collected**, **accounts receivable**, **MRR**, **ARR run-rate** và **revenue recognition**.
2. Tính MRR của gói **trả theo tháng** và **trả trước 12 tháng**, không cộng phí triển khai một lần vào MRR.
3. Tạo hai ảnh chụp MRR và tách biến động thành **new**, **expansion**, **contraction**, **churn** và **reactivation** khi có.
4. Giải thích vì sao **hợp đồng còn hiệu lực nhưng chưa thu tiền** vẫn có thể được tính vào MRR theo chính sách eligibility, trong khi tiền nhận trước cho năm sau **không tạo MRR đột biến**.
5. Đối soát bộ giả định **7 thuê bao**, **9 hóa đơn**, **8 khoản thanh toán logic** và **một webhook thanh toán lặp**.
6. Viết **Python/pandas**, **base R** và **SQL** để khôi phục các số theo đúng grain và ngày hiệu lực; nhận diện rủi ro của annual prepay, midmonth activation và late events.
7. Đề xuất báo cáo có định nghĩa, mẫu số, đối tượng và độ trưởng thành rõ ràng, không nhầm số liệu quản trị với kế toán.

**Toàn bộ khách hàng, gói thuê bao và số tiền dưới đây là ví dụ giả định phục vụ học tập**; không mô tả sản phẩm, bảng giá hay kết quả thực của bất kỳ doanh nghiệp nào. Đơn vị tiền trong các bảng là **nghìn VND**. Ví dụ, `12.000` nghĩa là **12 triệu VND**.

## 1. Cùng một khách, ba câu trả lời khác nhau

Giả sử một chủ nhà ký hợp đồng sử dụng phần mềm quản lý thuê nhà trong **12 tháng**, có giá **12 triệu VND**, thu **toàn bộ 12 triệu tại ngày bắt đầu**.

| Câu hỏi | Giá trị minh họa | Điều được đo |
|---|---:|---|
| Hợp đồng năm có giá trị bao nhiêu? | **12.000 nghìn VND** | **Contracted recurring value trong 12 tháng** |
| Ngày ký/thanh toán đã nhận bao nhiêu tiền? | **12.000 nghìn VND** | **Cash collected** tại ngày thanh toán thành công |
| Mỗi tháng hợp đồng đóng góp bao nhiêu giá trị định kỳ? | **1.000 nghìn VND/tháng** | **MRR = 12.000/12** khi thuê bao hoạt động |

Ba chỉ số trên **không được cộng lại** thành 25 triệu. Chúng là ba cách biểu diễn **cùng một quan hệ kinh tế**: giá trị cam kết, dòng thu tiền và giá trị định kỳ.

**Câu hỏi cần hỏi trước khi báo “doanh thu tháng”**: người yêu cầu muốn biết **hợp đồng mới ký**, **hóa đơn phát hành**, **tiền thu được**, **MRR tại cuối kỳ**, hay **doanh thu đủ điều kiện ghi nhận trong kỳ**?

### 1.1. Vì sao bài này dùng ví dụ SaaS/thuê bao?

Ứng dụng thuê nhà có thể có **dịch vụ phần mềm thu phí định kỳ cho chủ nhà/đối tác** trong một **kịch bản giả định**. Điều này khác với **tiền thuê phòng của khách**: tổng tiền lưu trú/GMV không tự là doanh thu thuê bao của nền tảng. Ví dụ dùng mô hình thuê bao để minh họa đo lường, **không khẳng định sản phẩm thực tế có gói phí như vậy**.

## 2. Định nghĩa các chỉ số theo câu hỏi và đơn vị

| Chỉ số | Công thức / nguồn | Đơn vị | Cảnh báo |
|---|---|---|---|
| **TCV (Total Contract Value)** | Tổng giá trị các khoản có phạm vi trong **thời hạn hợp đồng đã cam kết**, theo policy | VND/hợp đồng | Cần nói có gồm setup, usage, thuế, discount hay không |
| **ACV (Annual Contract Value)** | Giá trị hợp đồng quy về **một năm theo policy**; thường `TCV/term\_years` cho hợp đồng fixed term phù hợp | VND/năm | Không đồng nghĩa một năm đã thu tiền |
| **Billings / invoiced amount** | Tổng hóa đơn hợp lệ phát hành trong kỳ | VND/kỳ | Hóa đơn chưa chắc đã được thanh toán |
| **Cash collected** | Tổng `payment_id` **thành công và thực nhận** trong kỳ | VND/kỳ | Không tự là doanh thu đã cung cấp dịch vụ |
| **Accounts receivable (AR)** | Hóa đơn đến hạn/chưa thu theo ledger và policy | VND tại thời điểm | Cần tính credit notes, write-offs và payment allocations |
| **MRR** | Tổng giá trị **định kỳ chuẩn hóa theo tháng** của các thuê bao eligible đang active tại snapshot | VND/tháng | **Không** là cash trong tháng hoặc booking GMV |
| **ARR run-rate** | `12\times MRR` tại snapshot theo policy | VND/năm (tốc độ thường niên hóa) | **Không** là TCV bảo đảm hay revenue kế toán năm tới |
| **Recognized revenue** | Giá trị được ghi nhận theo **nghĩa vụ thực hiện, vai trò và chính sách kế toán** | VND/kỳ | Có thể khác MRR, hóa đơn và tiền thu |

Trong ví dụ, để tránh nhầm phạm vi, **TCV của các hợp đồng năm chỉ gồm recurring fees cố định trong thời hạn năm, chưa bao gồm thuế hay khoản không định kỳ**. Với **thuê bao tháng có thể hủy từng tháng**, không suy ra TCV 12 tháng đã cam kết chỉ từ `12\times MRR`.

### 2.1. Thuật ngữ “revenue” trong MRR không tự bằng revenue kế toán

MRR là **operating KPI chuẩn hóa giá trị định kỳ**. Việc ghi nhận doanh thu trong sổ sách còn phụ thuộc **nghĩa vụ thực hiện (performance obligations)**, điều khoản hủy/hoàn, phí không hoàn lại, thuế, dịch vụ nhiều kỳ, vai trò **principal/agent**, và chính sách tài chính áp dụng. Bài chỉ dạy phép phân tích vận hành, **không đưa ra bút toán hạch toán**.

## 3. Khóa hợp đồng đo lường và mốc thời gian

Ta chọn **business timezone Asia/Ho_Chi_Minh** và ảnh chụp:

\[
t_{\mathrm{asof}}=\text{15/12/2026 00:00+07}.
\]

Mọi sự kiện có `effective_at` **trước hoặc đúng** mốc này theo quy tắc ảnh chụp; các dòng thanh toán dùng khoảng **`paid_at<t_{\mathrm{asof}}`**. Hai kỳ dòng tiền được so là **tháng 11 đầy đủ** và **01–14/12**, không gọi nửa đầu tháng 12 là một tháng hoàn tất.

**Định nghĩa MRR của bài:**

\[
\boxed{\mathrm{MRR}(t)=
\sum_{s\in\mathrm{active\ eligible}(t)}
\mathrm{normalized\ recurring\ monthly\ fee}_s(t)}.
\]

- **Unit:** Một `subscription_id` active với một **price interval không chồng lấn** tại thời điểm `t`.
- **Eligibility:** Hợp đồng đã có hiệu lực và dịch vụ có quyền sử dụng; có khoản recurring có thể thu theo hợp đồng. Thuê bao **đã kích hoạt nhưng hóa đơn chưa được thanh toán** vẫn thuộc active MRR **trong bộ ví dụ này**, không đồng nghĩa doanh nghiệp đã thu tiền.
- **Monthly plan:** `MRR=phí recurring mỗi tháng` theo giá sau **recurring discount** nếu có.
- **Annual prepay:** `MRR=phí recurring năm / 12` trong kỳ hiệu lực, **không nhân toàn bộ invoice vào tháng thu**.
- **One-time fees:** Phí onboarding, migration, setup một lần **không thuộc MRR**.
- **End exclusive:** Nếu subscription end effective lúc `01/12 00:00`, nó **không còn active** tại snapshot ngày 01/12.
- **Price version:** Nâng/hạ gói tạo price interval mới bắt đầu đúng `effective_at`, không ghi đè giá lịch sử.

**Không áp chính sách này cho mọi trường hợp mà không xem xét:** Hợp đồng free trial, hợp đồng bị pause do không trả tiền, khoản usage-based, seat-based mid-cycle, discounts, refunds/credits và currency cần quy tắc MRR riêng. Đặc biệt, “active” theo product access có thể **khác** “eligible for MRR” trong chính sách tài chính; phải version hóa.

### 3.1. Phân biệt ngày ký, ngày bắt đầu dịch vụ và ngày nhận tiền

Một hợp đồng ký tháng 10 nhưng start tháng 11 không tự tạo MRR tháng 10 nếu hợp đồng chưa hiệu lực. Ngược lại, một hợp đồng trả trước tháng 10 nhưng cung cấp dịch vụ trong tháng 11 **có thể có MRR tháng 11 dù cash tháng 11 bằng 0**. Vì vậy cần ít nhất:

```text
contract_signed_at
service_start_at
service_end_at / cancel_effective_at
price_effective_from / price_effective_to
invoice_issued_at
payment_succeeded_at
event_ingested_at
snapshot_as_of
```

Không thay `effective_at` bằng **thời điểm hệ thống nhận webhook**; retry và ingest muộn có thể khiến tháng bị dịch.

## 4. Dataset chính: bảy thuê bao và những thay đổi có hiệu lực

Bảng là **kịch bản giá recurring và vòng đời**. Ký hiệu `[start,end)`: gồm ngày đầu, **không** gồm ngày kết thúc.

| Subscription | Khách giả định | Gói/giá recurring | Hiệu lực | Trạng thái/thay đổi |
|---|---|---|---|---|
| **s01** | Alpha | **1.000/tháng** | từ **01/11** | Active liên tục |
| **s02** | Beta | **12.000/12 tháng**, trả trước | **01/10/2026–01/10/2027** | Active, hợp đồng năm |
| **s03** | Gamma | **600/tháng** | **01/11–01/12** | **Churn hiệu lực 01/12** |
| **s04** | Delta | **1.500/tháng** tới 30/11, **2.000/tháng** từ 01/12 | từ **01/11** | **Expansion +500 MRR**, giá mới không sửa giá cũ |
| **s05** | Epsilon | **24.000/12 tháng**, trả trước | **01/11/2026–01/11/2027** | Active, hợp đồng năm |
| **s06** | Zeta | **800/tháng**, thêm **3.000 phí setup một lần** | từ **01/12** | **New MRR +800**, setup không vào MRR |
| **s07** | Eta | **1.200/tháng** | từ **10/12** | **New MRR +1.200**, hóa đơn đầu chưa được thanh toán as-of |

Tất cả tiền là **nghìn VND**. Với các gói tháng, hợp đồng **gia hạn theo tháng và có thể hủy**, không giả định khách cam kết trả đủ 12 tháng. Không có FX, voucher, refunds hoặc công nợ quá hạn phức tạp trong bộ chính.

### 4.1. Quy tắc tính recurring monthly fee trên từng dòng

| Subscription | Giá đã thỏa thuận | **Monthly normalized MRR khi active** |
|---|---:|---:|
| s01 Alpha | 1.000/tháng | **1.000** |
| s02 Beta | 12.000/năm | **1.000** |
| s03 Gamma | 600/tháng | **600** trước 01/12, **0** sau |
| s04 Delta | 1.500 rồi 2.000/tháng | **1.500** trước 01/12, **2.000** sau |
| s05 Epsilon | 24.000/năm | **2.000** |
| s06 Zeta | 800/tháng + setup 3.000 | **800**, **không** là 3.800 |
| s07 Eta | 1.200/tháng, chưa trả invoice đầu | **1.200** từ 10/12 theo eligibility policy |

Với Beta:

\[
\mathrm{MRR}_{s02}=12.000/12=\boxed{1.000}.
\]

Với Epsilon:

\[
\mathrm{MRR}_{s05}=24.000/12=\boxed{2.000}.
\]

**Không** dùng `12.000+24.000=36.000` làm MRR tháng 11; đó là **tổng giá trị hai hợp đồng năm**, còn **đóng góp MRR** của chúng là **3.000**.

## 5. Ledger hóa đơn và thanh toán: tiền được nhận khi nào?

Trong ví dụ, hóa đơn gồm phần **recurring charge** và phần **one-time setup**. Các khoản thu thành công có `payment_id` duy nhất; ngày thu được giả định là ngày provider xác nhận thành công. **Một hóa đơn chưa thu không tạo cash collected**.

| Invoice | Thuê bao | Ngày phát hành 2026 | Recurring charge | Setup một lần | **Hóa đơn tổng** | Ngày tiền vào | Trạng thái |
|---|---|---|---:|---:|---:|---|---|
| **i01** | s02 Beta | **01/10** | **12.000** | 0 | **12.000** | **01/10** | Đã thu |
| **i02** | s01 Alpha | **01/11** | **1.000** | 0 | **1.000** | **01/11** | Đã thu |
| **i03** | s03 Gamma | **01/11** | **600** | 0 | **600** | **01/11** | Đã thu |
| **i04** | s04 Delta | **01/11** | **1.500** | 0 | **1.500** | **02/11** | Đã thu |
| **i05** | s05 Epsilon | **01/11** | **24.000** | 0 | **24.000** | **01/11** | Đã thu |
| **i06** | s01 Alpha | **01/12** | **1.000** | 0 | **1.000** | **02/12** | Đã thu |
| **i07** | s04 Delta | **01/12** | **2.000** | 0 | **2.000** | **01/12** | Đã thu |
| **i08** | s06 Zeta | **01/12** | **800** | **3.000** | **3.800** | **02/12** | Đã thu |
| **i09** | s07 Eta | **10/12** | **1.200** | 0 | **1.200** | **—** | **Chưa thu as-of** |

**Không có invoice cho s02 Beta ở tháng 11 hoặc tháng 12** vì đã thanh toán hợp đồng năm vào tháng 10. **Không có invoice cho s05 Epsilon trong tháng 12** vì đã trả trước năm vào tháng 11. Tuy vậy, **cả hai vẫn đóng góp MRR mỗi tháng chúng hoạt động**.

### 5.1. Raw payment receipts có một webhook retry

Ledger logic có **8 khoản thanh toán thành công**, tương ứng tám invoice đầu. Giả sử hệ thống nhận thêm một webhook lặp của `payment_id=p08` (invoice i08, 3.800) ở ngày khác. Khi đó:

- **Raw payment receipts:** 9.
- **Unique `payment_id` success:** 8.
- **Cash collected logic:** không tăng thêm vì bản gửi lại.
- Nếu cộng thô 9 receipts, tiền thu bị **thổi thêm 3.800**.

Dữ liệu production cần kiểm tra **payment_id/currency/amount/status**, tái dựng trạng thái giao dịch nếu một payment ID có nhiều lần cập nhật. **Không** dedup mọi payment theo `invoice_id` nếu một hóa đơn có nhiều khoản thanh toán thành công hợp lệ.

## 6. Giá trị hợp đồng: fixed-term TCV khác ARR run-rate

Trong bảy thuê bao, chỉ **Beta** và **Epsilon** có thời hạn 12 tháng cam kết được xác định rõ. Theo policy TCV **chỉ gồm recurring fees fixed term**:

\[
\begin{aligned}
\mathrm{TCV}_{s02}&=\boxed{12.000},\\
\mathrm{TCV}_{s05}&=\boxed{24.000},\\
\mathrm{TCV}_{\mathrm{two\ fixed\ contracts}}
&=12.000+24.000=\boxed{36.000}.
\end{aligned}
\]

Đơn vị nghìn VND cho **toàn thời hạn hợp đồng**. Nếu annualize hai hợp đồng dài đúng một năm, `ACV_{s02}=12.000` và `ACV_{s05}=24.000` nghìn VND/năm.

**Không cộng ngầm** giá trị giả định của s01/s03/s04/s06/s07 trong 12 tháng vào `TCV=36.000`. Đây là thuê bao tháng **không cam kết đủ 12 tháng**, nên `12\times MRR` là **kịch bản run-rate**, không phải hợp đồng khách có nghĩa vụ trả.

### 6.1. Nếu hợp đồng có setup fee, TCV thay đổi theo policy

Với s06 Zeta có recurring fee **800/tháng** và setup fee **3.000 một lần**. Một dashboard báo `contracted recurring value` sẽ **không** tính setup vào recurring TCV; một dashboard `total contracted fees` có thể **có** setup trong một kỳ hợp đồng xác định. Nếu hợp đồng là **month-to-month không cam kết năm**, không được tự tạo “TCV năm” bằng `800\times12+3.000` rồi coi như chắc chắn thu được.

TCV/ACV thường là **booking/contracting metrics**; cash collected là **payments**, còn MRR là **active recurring run-rate**. Nêu đầy đủ định nghĩa thay vì nói ba khái niệm này “là doanh thu năm” như nhau.

## 7. Tiền đã thu theo ngày thanh toán: khác cả hợp đồng và MRR

Chốt theo **payment succeeded date** và khử trùng payment ID. Kết quả:

| Kỳ tiền thu | Khoản thanh toán logic | **Cash collected (nghìn VND)** |
|---|---|---:|
| **10/2026** | i01 (Beta trả trước năm) | **12.000** |
| **11/2026** | i02+i03+i04+i05 | **27.100** |
| **01–14/12/2026** | i06+i07+i08 | **6.800** |
| **Đến trước 15/12** | 8 payments success | **45.900** |

\[
\begin{aligned}
\mathrm{Cash}_{Nov}&=1.000+600+1.500+24.000
=\boxed{27.100},\\
\mathrm{Cash}_{Dec1:14}&=1.000+2.000+3.800
=\boxed{6.800},\\
\mathrm{Cash}_{Oct:Dec14}&=12.000+27.100+6.800
=\boxed{45.900}.
\end{aligned}
\]

**Tại sao tiền thu tháng 11 cao?** Epsilon đã trả **24.000** một lần cho 12 tháng. Điều này không có nghĩa doanh nghiệp cung cấp **24 triệu dịch vụ định kỳ riêng trong tháng 11**.

**Tại sao tháng 12 thu 6.800 dù thuê bao đang active nhiều hơn?** Beta/Epsilon trả trước, Eta **đã active nhưng chưa thanh toán** invoice đầu, còn 3.000 trong tiền thu của Zeta là **setup one-time**, không phải MRR.

**Cẩn trọng:** Payment success date chưa chắc trùng **ngày tiền settle vào tài khoản ngân hàng**. Cash collected ở đây là **gross successful payment receipts theo ledger giả định**, chưa khấu trừ phí gateway/settlement delay và không thay thế báo cáo cash bank.

## 8. MRR tại ba ảnh chụp, không phải tiền thu của tháng

Ta đo `MRR(t)` tại đúng thời điểm, với end-exclusive và giá áp dụng tại `t`.

| Thuê bao | **30/11 cuối ngày** | **01/12 đầu ngày** | **15/12 00:00** |
|---|---:|---:|---:|
| s01 Alpha | **1.000** | **1.000** | **1.000** |
| s02 Beta | **1.000** | **1.000** | **1.000** |
| s03 Gamma | **600** | **0** | **0** |
| s04 Delta | **1.500** | **2.000** | **2.000** |
| s05 Epsilon | **2.000** | **2.000** | **2.000** |
| s06 Zeta | **0** | **800** | **800** |
| s07 Eta | **0** | **0** | **1.200** |
| **Tổng MRR** | **6.100** | **6.800** | **8.000** |

Đơn vị **nghìn VND/tháng**. Lưu ý **15/12** là ảnh chụp **đầu ngày**, không phải tổng doanh thu đã thực hiện từ 01–14/12.

### 8.1. Tính MRR cuối tháng 11

\[
\mathrm{MRR}_{Nov30}
=1.000+1.000+600+1.500+2.000
=\boxed{6.100\ \text{nghìn VND/tháng}}.
\]

Cash collected tháng 11 là **27.100**, lớn gấp nhiều lần **MRR cuối tháng 11** do khoản thu năm của Epsilon. Hai số **không mâu thuẫn**, vì khác đối tượng đo.

### 8.2. Tính MRR ngày 01/12

\[
\mathrm{MRR}_{Dec1}
=1.000+1.000+2.000+2.000+800
=\boxed{6.800}.
\]

Gamma đã churn, Delta tăng giá recurring, Zeta mới active, Eta **chưa bắt đầu** nên không tính.

### 8.3. Tính MRR ngày 15/12

\[
\mathrm{MRR}_{Dec15}
=6.800+1.200
=\boxed{8.000\ \text{nghìn VND/tháng}}.
\]

Eta được tính **dù hóa đơn i09 chưa paid**, bởi nó đã bắt đầu cấp dịch vụ và là khoản recurring có thể thu theo hợp đồng dưới **eligibility policy của bài**. Nếu doanh nghiệp định nghĩa MRR chỉ cho **đã trả tiền** hoặc có **delinquency grace window**, cần công bố policy khác, không dùng lẫn.

## 9. MRR waterfall: New, Expansion, Churn khác cash movement

Từ **MRR cuối ngày 30/11** đến **MRR tại 15/12 00:00**:

| Movement | Thuê bao | **Thay đổi MRR (nghìn VND/tháng)** |
|---|---|---:|
| **Starting MRR** | 5 thuê bao còn active cuối 30/11 | **6.100** |
| **New MRR** | Zeta +800, Eta +1.200 | **+2.000** |
| **Expansion MRR** | Delta 1.500→2.000 | **+500** |
| **Contraction MRR** | Không có trong ví dụ | **0** |
| **Churned MRR** | Gamma không active từ 01/12 | **−600** |
| **Reactivation MRR** | Không có | **0** |
| **Ending MRR** | 6 thuê bao active tại 15/12 | **8.000** |

\[
\boxed{
\mathrm{Ending\ MRR}
=\mathrm{Starting\ MRR}
+\mathrm{New}
+\mathrm{Expansion}
-\mathrm{Contraction}
-\mathrm{Churn}
+\mathrm{Reactivation}
}
\]

\[
6.100+2.000+500-0-600+0
=\boxed{8.000}.
\]

**Net new MRR** trong cửa sổ này:

\[
\Delta\mathrm{MRR}=8.000-6.100
=\boxed{+1.900}.
\]

**Không nhầm:** `\Delta MRR=1.900` là **thay đổi run-rate một tháng giữa hai ảnh chụp**, **không** phải “đã thu thêm 1.900 tiền trong kỳ”. Cash collected trong `[01/12,15/12)` là **6.800**.

### 9.1. Dùng đúng “starting” snapshot

Nếu chọn ngày bắt đầu 01/12 **sau khi các biến động có hiệu lực**, MRR đầu ngày đã là **6.800**, còn movement tới 15/12 chỉ gồm **Eta +1.200**. Hai waterfall đều đúng **nếu hai mốc snapshot được ghi rõ**, nhưng không được cộng churn/expansion/Zeta lần nữa khi bắt đầu từ snapshot 01/12.

### 9.2. Khách hàng mới chưa trả tiền và MRR

Trong ví dụ, Eta đóng góp **1.200 new MRR** từ 10/12 dù chưa trả invoice. Điều này chỉ hợp lệ với **policy active contracted MRR** đã nêu. Nên đặt một **collection risk flag** và phân tích aged receivables riêng, không xóa Eta khỏi MRR tùy hứng để làm số cash và MRR “trông khớp”.

## 10. ARR run-rate khác TCV và ACV

Tại 15/12, active MRR **8.000 nghìn VND/tháng**, nên ARR run-rate:

\[
\boxed{\mathrm{ARR}_{Dec15}=12\times8.000=96.000\ \text{nghìn VND/năm}}.
\]

**96 triệu VND/năm là annualized run-rate tại ảnh chụp**, không phải toàn bộ giá trị khách đã cam kết trả năm sau. Năm thuê bao còn lại ngoài hai hợp đồng năm có thể được hủy từng tháng, đổi giá hoặc chưa thu tiền.

| Metric | Kết quả giả định | Không được gọi là |
|---|---:|---|
| **TCV recurring hai fixed-term contracts** | **36.000 nghìn VND** trong hai hợp đồng mỗi hợp đồng 12 tháng | TCV của cả bảy khách |
| **ACV hai fixed-term contracts** | **36.000 nghìn VND/năm** | Cash thu trong riêng một tháng |
| **MRR 15/12** | **8.000 nghìn VND/tháng** | Hóa đơn hoặc cash tháng 12 |
| **ARR run-rate 15/12** | **96.000 nghìn VND/năm** | Doanh thu tương lai bảo đảm theo hợp đồng |
| **Cash 01–14/12** | **6.800 nghìn VND** | Monthly recurring revenue |

**Ví dụ độc lập, không cộng vào bộ chính:** Một hợp đồng recurring **48.000 nghìn VND** trong **24 tháng** có `ACV=48.000/2=24.000` nghìn VND/năm nếu áp annualization tuyến tính, không có biến động giá hay phí ngoài định kỳ. Với hợp đồng có ramp-up, usage fee, setup fee, hủy sớm và tax, phải công bố cách định nghĩa TCV/ACV và thời gian cam kết.

### 10.1. Đừng biến ARR run-rate thành cash forecast

ARR giả định MRR hiện tại duy trì 12 tháng; nó chưa dự báo churn, expansion, renewal, loss of collection, FX, market demand và thay đổi pricing. Dự báo tài chính cần thêm horizon, phân khúc, mô hình retained subscriptions, điều khoản billing, uncertainty và chính sách recognized revenue.

## 11. Billings và AR khác cash collected

Trong ledger, có **9 invoices** phát hành và **8 payments thành công** (tính một lần theo payment ID), còn invoice i09 của Eta chưa thu.

| Kỳ phát hành | Recurring invoice lines | One-time setup | **Billings** | **Cash received cùng kỳ** | Chênh |
|---|---:|---:|---:|---:|---:|
| **10/2026** | **12.000** | **0** | **12.000** | **12.000** | **0** |
| **11/2026** | **27.100** | **0** | **27.100** | **27.100** | **0** |
| **01–14/12** | **5.000** | **3.000** | **8.000** | **6.800** | **1.200** |
| **Tổng** | **44.100** | **3.000** | **47.100** | **45.900** | **1.200** |

Đơn vị **nghìn VND**. Ở **bộ dữ liệu học** mọi invoice đã trả được thanh toán ngay cùng kỳ phát hành, không có opening AR/credits/partial payments, nên tổng billings−cash = **1.200**, tương ứng i09 unpaid.

**Không dùng billings tháng−cash tháng làm AR cuối tháng một cách phổ quát.** Nếu hóa đơn tháng 11 được thanh toán tháng 12, dòng tiền tháng 12 không ghép đúng invoice issue month. Nếu có opening receivables, prepaid credits, partial payments, write-offs, FX hoặc nhiều payments/invoice, phải dùng **invoice ledger + payment allocations + opening/closing balance** để tính AR.

### 11.1. Vì sao có MRR nhưng chưa có cash?

Eta:
- `service_start_at=10/12`, hợp đồng `1.200/tháng` đang cung cấp dịch vụ.
- Invoice `i09` đã phát hành **1.200**, chưa có payment success trước cutoff.
- `MRR_{s07}(15/12)=1.200` theo policy active contracted.
- `Cash_{s07}(01\text{–}14/12)=0`, `AR_{i09}=1.200` trong kịch bản không có credit/partial payment.

Nên hiển thị **collection risk** thay vì tự loại khỏi MRR vì invoice unpaid. Nếu muốn exclude overdue/noncollectible, cần quy tắc eligibility, grace period, event effective time và metric version nhất quán.

### 11.2. Invoice lines không phải subscriptions

Invoice i08 của Zeta có **một dòng recurring 800** và **một dòng setup 3.000**, nhưng chỉ có **một subscription s06**. Delta có hai khoảng giá lịch sử, nhưng tại từng snapshot chỉ có một khoảng có hiệu lực. Không `COUNT(invoice_line_id)` để tính số thuê bao active hoặc MRR.

## 12. Dịch vụ đã cung cấp khác cả MRR snapshot và cash

Một ví dụ **straight-line service-value proxy**, **không phải bút toán revenue kế toán**:

- Tháng 11 đủ 30 ngày: Alpha/Beta/Gamma/Delta/Epsilon active toàn tháng; monthly rates cộng **6.100**.
- Trong `[01/12,15/12)`, Alpha/Beta/Delta/Epsilon/Zeta active 14 ngày, monthly rates cộng **6.800**.
- Eta active từ 10/12, nên có **5 ngày** được cung cấp trước cutoff, monthly rate **1.200**.
- Dùng **31 ngày lịch tháng 12** và không tính **one-time setup 3.000** trong proxy recurring service.

\[
\begin{aligned}
\mathrm{RecurringServiceProxy}_{Nov}&=\boxed{6.100},\\
\mathrm{RecurringServiceProxy}_{Dec1:14}
&=\frac{14}{31}\times6.800+\frac{5}{31}\times1.200\\
&=\frac{101.200}{31}\approx
\boxed{3.264{,}52\ \text{nghìn VND}}.
\end{aligned}
\]

| Câu hỏi | **Tháng 11 đủ tháng** | **01–14/12 (14 ngày)** |
|---|---:|---:|
| **Cash collected** | **27.100** | **6.800** |
| **Billings** | **27.100** | **8.000** |
| **Recurring-service proxy** | **6.100** | **≈3.264,52** |
| **MRR snapshot cuối khoảng** | **6.100** (30/11) | **8.000** (15/12 00:00) |

Chỉ số thứ ba là **mô hình mô tả day-count**, chưa phải revenue theo chuẩn kế toán. Revenue recognition còn phụ thuộc **performance obligations, principal/agent, setup fee, tax, contractual refunds và cách phân bổ consideration**. Việc annual cash Epsilon **24.000** thu tháng 11 và Beta **12.000** thu tháng 10 không có nghĩa toàn bộ giá trị đó được cung cấp dịch vụ trong tháng thu.

**Không nói doanh thu tháng 12 là 8.000 chỉ vì MRR ngày 15/12 là 8.000.** MRR là tốc độ tại thời điểm; dịch vụ tháng 12 mới được quan sát 14 ngày. Nếu áp chính sách khác (service days vs calendar month, year contract days), kết quả phân bổ dịch vụ có thể khác và phải ghi rõ.

## 13. Proration, discount, seat, usage và FX

### 13.1. Midmonth activation: invoice đầu không tự là normalized MRR

Eta bắt đầu **10/12** với recurring contract price **1.200/tháng**, nên `MRR(15/12)=1.200`. Trong **bộ chính**, invoice đầu i09 **1.200** là hóa đơn đủ theo chu kỳ bắt đầu 10/12, chưa thanh toán.

**Ví dụ độc lập:** Giá 1.200/tháng, bắt đầu ngày 16 của tháng 30 ngày, thu 15 ngày phần tháng đầu:

\[
\mathrm{ProratedFirstInvoice}=1.200\times15/30=\boxed{600}.
\]

Theo policy normalized recurring, MRR sau activation vẫn có thể là **1.200** dù invoice đầu **600**. **Không đưa tình huống prorate này vào dataset bảy thuê bao**.

### 13.2. Discount recurring khác one-time coupon

- Giá niêm yết **1.000/tháng**, **giảm giá 20% trong toàn bộ kỳ** → MRR contracted net có thể là **800**.
- Mã giảm giá **500 chỉ invoice đầu** → invoice/cash đầu giảm; normalized steady-state MRR có thể không đổi theo policy.
- Giá ưu đãi **ba tháng rồi tăng** → cần **price intervals có effective dates**; không dùng giá tương lai ghi đè MRR quá khứ.
- Có add-on định kỳ → có thể thuộc MRR; one-time installation, migration, setup thường **loại** khỏi recurring base.

Phải nêu metric là **gross/list-price MRR** hay **net contracted MRR after recurring discounts**. Không dùng hai định nghĩa trong cùng bảng thời gian rồi kết luận MRR đổi.

### 13.3. Seats, usage-based và tiền tệ

Với seat-based pricing có commitments rõ, có thể dùng `MRR_t=paid\_seats_t\times contract\_price\_per\_seat_t`. Nhưng số seat đã sử dụng miễn phí chưa chắc là paid seats.

Usage-based không có minimum recurring commitment thường cần một chỉ số **usage revenue** riêng; không cộng số tháng tiêu thụ bất kỳ vào contracted MRR rồi gọi chắc chắn lặp lại.

Nếu giá bằng USD nhưng dashboard VND, phải công bố **FX rate tại snapshot** hoặc **constant-currency policy**, tách biến động tỷ giá khỏi true expansion.

### 13.4. Trial, pause và delinquency

Free trial chưa có nghĩa vụ recurring trả tiền có thể bị loại khỏi paid MRR theo policy. Thuê bao tạm ngừng, dunning, invoice quá hạn phải có **grace window và eligibility effective time**; không được coi mọi payment failure là churn ngay, cũng không giữ mãi các hợp đồng đã thực sự hủy.

## 14. Hợp đồng ký nhưng chưa hiệu lực: TCV tăng, MRR chưa tăng

**Kịch bản độc lập**, không nhập vào bảy thuê bao chính: Một khách ký hợp đồng 12 tháng với recurring TCV **24.000 nghìn VND** ngày **10/12/2026**, nhưng dịch vụ bắt đầu **01/01/2027**, chưa phát hành invoice và chưa nhận tiền trước 15/12.

- **Signed TCV** có thể tăng **24.000** tại ngày ký.
- **Cash collected** trước 15/12 vẫn **0**.
- **MRR 15/12** vẫn **0**, vì thuê bao chưa effective.
- **MRR 01/01** có thể thành **2.000** nếu dịch vụ bắt đầu đúng thỏa thuận.
- **Recognized service revenue** không tự tăng 24.000 trước khi cung cấp dịch vụ.

Nếu khách **gia hạn** cùng gói mà không ngắt dịch vụ, renewed TCV có thể tăng nhưng MRR **không phải new MRR**: đó là **renewal**. Tách ngày `signed_at`, `effective_at`, `invoice_at` và `payment_at` là cách ngăn **bookings/backlog ≠ current MRR**.

## 15. NRR và GRR chỉ xét thuê bao có từ đầu kỳ

Starting cohort có **5 active subscriptions** và MRR **6.100** tại cuối 30/11. Tới 15/12:
- Churn Gamma: **600**.
- Expansion Delta: **500**.
- Contraction: **0**.
- New Zeta và Eta: **2.000**, **không** nằm trong numerator retention của starting cohort.

\[
\mathrm{GRR}
=\frac{6.100-600-0}{6.100}
=\frac{5.500}{6.100}
\approx\boxed{90{,}16\%},
\]

\[
\mathrm{NRR}
=\frac{6.100+500-600-0}{6.100}
=\frac{6.000}{6.100}
\approx\boxed{98{,}36\%}.
\]

Nếu cộng `2.000` new MRR vào NRR, kết quả đo **acquisition + retention** chứ không còn retention của starting cohort.

**Logo churn rate** trong starting 5 là `1/5=20\%`, nhưng churned MRR chia starting MRR là `600/6.100\approx9{,}84\%`. Mỗi khách có recurring value khác nhau, nên logo churn không tự là revenue churn.

**Chú ý cửa sổ:** 30/11 tới 15/12 là **15 ngày ảnh chụp**, không phải một tháng đầy đủ. GRR/NRR trên đây chỉ là **minh họa cơ chế**. Khi báo monthly retention, chọn hai mốc cuối tháng tương ứng và cùng điều kiện eligibility/maturity.

## 16. Chọn KPI nào cho từng quyết định?

| Câu hỏi | KPI phù hợp | Không được nhầm |
|---|---|---|
| Đội sales đã ký bao nhiêu giá trị cam kết? | **Signed TCV/ACV** với term/scope | MRR đã active, cash hay revenue recognized |
| Phát hành hóa đơn bao nhiêu? | **Billings** | Tiền đã thu đủ |
| Tiền nào đã được payment provider xác nhận? | **Cash collected** từ unique payment IDs | Giá trị dịch vụ thực hiện |
| Khách còn nợ bao nhiêu? | **AR và aging** | Billings−cash cùng kỳ nếu có opening balance |
| Có bao nhiêu recurring value đang active? | **MRR tại snapshot** | Cash của tháng |
| Run-rate giữ nguyên cho 12 tháng? | **ARR = 12×MRR** | Hợp đồng bắt buộc trả đủ 12 tháng |
| MRR thay đổi vì sao? | **New/expansion/contraction/churn waterfall** | Net payment flow |
| Khách hiện hữu giữ recurring value thế nào? | **GRR/NRR starting cohort** | Acquisition từ khách mới |
| Có bao nhiêu dịch vụ đã được cung cấp? | **Revenue recognition policy / service-value** | Gross invoice/GMV |

Một tiêu đề dashboard đầy đủ hơn “Revenue 8 triệu” là:

> “**Active contracted MRR = 8.000 nghìn VND/tháng tại 15/12/2026 00:00 +07, 6 thuê bao**, hợp đồng năm chia 12, setup fee loại trừ, Eta unpaid nhưng eligible theo policy v1, không phải tiền mặt đã thu.”

Định nghĩa là một phần của dữ liệu; khi thay đổi eligibility hoặc discount normalization phải **version metric**, không âm thầm thay chuỗi lịch sử.

## 17. Python: price intervals và MRR snapshot

Dùng **Python 3/pandas/NumPy**, dữ liệu tự chứa, không gọi API. Có **8 dòng price interval** cho **7 thuê bao**, vì Delta có hai mức giá theo thời gian. Một dòng interval **không phải một thuê bao mới**.

```python
import pandas as pd
import numpy as np

tz = "Asia/Ho_Chi_Minh"
cutoff = pd.Timestamp("2026-12-15 00:00:00", tz=tz)
nov_end = pd.Timestamp("2026-11-30 23:59:59", tz=tz)
dec_start = pd.Timestamp("2026-12-01 00:00:00", tz=tz)

rows = [
    # subscription, customer, start, end (exclusive), cadence, recurring amount
    ("s01","Alpha","2026-11-01",None,"monthly",1000),
    ("s02","Beta","2026-10-01","2027-10-01","annual",12000),
    ("s03","Gamma","2026-11-01","2026-12-01","monthly",600),
    ("s04","Delta","2026-11-01","2026-12-01","monthly",1500),
    ("s04","Delta","2026-12-01",None,"monthly",2000),
    ("s05","Epsilon","2026-11-01","2027-11-01","annual",24000),
    ("s06","Zeta","2026-12-01",None,"monthly",800),
    ("s07","Eta","2026-12-10",None,"monthly",1200),
]
terms = pd.DataFrame(rows, columns=[
    "subscription_id","customer","effective_from",
    "effective_to","cadence","recurring_amount_k"
])
for col in ["effective_from", "effective_to"]:
    terms[col] = pd.to_datetime(
        terms[col], errors="coerce"
    ).dt.tz_localize(tz)

terms["mrr_k"] = np.where(
    terms["cadence"].eq("annual"),
    terms["recurring_amount_k"] / 12,
    terms["recurring_amount_k"],
)

assert len(terms) == 8
assert terms["subscription_id"].nunique() == 7
assert terms["mrr_k"].ge(0).all()

def active_at(timestamp):
    selected = terms.loc[
        (terms["effective_from"] <= timestamp)
        & (
            terms["effective_to"].isna()
            | (timestamp < terms["effective_to"])
        )
    ].copy()
    assert selected["subscription_id"].is_unique
    return selected

pre = active_at(nov_end)
dec1 = active_at(dec_start)
now = active_at(cutoff)

assert (len(pre), len(dec1), len(now)) == (5, 5, 6)
assert pre["mrr_k"].sum() == 6100
assert dec1["mrr_k"].sum() == 6800
assert now["mrr_k"].sum() == 8000

expected_now = {
    "s01":1000, "s02":1000, "s04":2000,
    "s05":2000, "s06":800, "s07":1200
}
assert (
    now.set_index("subscription_id")["mrr_k"].to_dict()
    == expected_now
)
print("MRR:", pre["mrr_k"].sum(), dec1["mrr_k"].sum(),
      now["mrr_k"].sum())
```

**Khi đọc kết quả:** Gamma kết thúc hiệu lực **đúng 01/12**, nên không nằm trong MRR ảnh chụp ngày đó. Delta tại 30/11 là 1.500, tại 01/12 là 2.000; nếu chỉ lấy “giá mới nhất” để tính snapshot quá khứ, pre-MRR sẽ sai **500**. Eta active nhưng unpaid vẫn xuất hiện ở MRR theo rule đã chốt.

## 18. Python: invoice ledger và payment ledger tách riêng

Một invoice có recurring line, có thể có setup line; một payment ID ghi nhận tiền thành công, không được nhân khi webhook retry. Ví dụ đơn giản mỗi invoice đã paid được trả đủ trong cùng kỳ phát hành.

```python
invoice_rows = [
    # invoice_id, subscription_id, issued date, recurring, setup
    ("i01","s02","2026-10-01",12000,0),
    ("i02","s01","2026-11-01",1000,0),
    ("i03","s03","2026-11-01",600,0),
    ("i04","s04","2026-11-01",1500,0),
    ("i05","s05","2026-11-01",24000,0),
    ("i06","s01","2026-12-01",1000,0),
    ("i07","s04","2026-12-01",2000,0),
    ("i08","s06","2026-12-01",800,3000),
    ("i09","s07","2026-12-10",1200,0),
]
invoices = pd.DataFrame(invoice_rows, columns=[
    "invoice_id","subscription_id","issued_date",
    "recurring_invoice_k","setup_invoice_k"
])
invoices["issued_at"] = pd.to_datetime(
    invoices["issued_date"]
).dt.tz_localize(tz)
invoices["invoiced_total_k"] = (
    invoices["recurring_invoice_k"] + invoices["setup_invoice_k"]
)

payment_rows = [
    # receipt ID, payment ID, invoice ID, payment date, amount
    ("r01","p01","i01","2026-10-01",12000),
    ("r02","p02","i02","2026-11-01",1000),
    ("r03","p03","i03","2026-11-01",600),
    ("r04","p04","i04","2026-11-02",1500),
    ("r05","p05","i05","2026-11-01",24000),
    ("r06","p06","i06","2026-12-02",1000),
    ("r07","p07","i07","2026-12-01",2000),
    ("r08","p08","i08","2026-12-02",3800),
    ("r09","p08","i08","2026-12-02",3800), # retry
]
raw_payments = pd.DataFrame(payment_rows, columns=[
    "receipt_id","payment_id","invoice_id",
    "paid_date","amount_k"
])
raw_payments["paid_at"] = pd.to_datetime(
    raw_payments["paid_date"]
).dt.tz_localize(tz)

assert len(invoices) == 9
assert invoices["invoice_id"].is_unique
assert len(raw_payments) == 9
assert raw_payments["payment_id"].nunique() == 8

# Retry có cùng payload; nếu correction, phải tái dựng ledger state.
fields = ["invoice_id","paid_date","amount_k"]
consistent = (
    raw_payments.groupby("payment_id")[fields]
    .nunique(dropna=False).max(axis=1)
)
assert consistent.eq(1).all()
payments = (
    raw_payments.drop_duplicates("payment_id", keep="first")
    .loc[lambda x: x["paid_at"] < cutoff].copy()
)

assert len(payments) == 8
assert invoices["recurring_invoice_k"].sum() == 44100
assert invoices["setup_invoice_k"].sum() == 3000
assert invoices["invoiced_total_k"].sum() == 47100
assert payments["amount_k"].sum() == 45900
assert raw_payments["amount_k"].sum() == 49700

cash_per_invoice = payments.groupby("invoice_id")[
    "amount_k"
].sum()
invoices["collected_k"] = (
    invoices["invoice_id"].map(cash_per_invoice)
    .fillna(0).astype(int)
)
invoices["open_k"] = (
    invoices["invoiced_total_k"] - invoices["collected_k"]
)
assert invoices["open_k"].ge(0).all()
assert invoices["open_k"].sum() == 1200
assert invoices.loc[
    invoices["invoice_id"] == "i09", "open_k"
].iloc[0] == 1200

def monthly_sum(frame, date_col, amount_col):
    return (
        frame.groupby(frame[date_col].dt.strftime("%Y-%m"))[
            amount_col
        ].sum().reindex(
            ["2026-10", "2026-11", "2026-12"], fill_value=0
        )
    )

month_billed = monthly_sum(
    invoices, "issued_at", "invoiced_total_k"
)
month_collected = monthly_sum(
    payments, "paid_at", "amount_k"
)
assert month_billed.tolist() == [12000, 27100, 8000]
assert month_collected.tolist() == [12000, 27100, 6800]

print(pd.DataFrame({
    "Billings": month_billed, "Collected": month_collected
}))
```

Nếu một invoice có **hai payments hợp lệ**, vẫn phải cộng đủ hai `payment_id`. Nếu khoản tiền chưa được provider xác nhận thành công, không được đưa vào cash. Để tính receivables trong hệ thống thật, cần thêm **opening AR, credit notes, partial payments, refunds, allocation và write-offs**.

## 19. Python: MRR waterfall, TCV, ARR và retention

Dùng `pre` và `now` từ mục 17. Mỗi subscription hiện diện ở cả hai snapshot có thể **expansion** hoặc **contraction**; chỉ xuất hiện ở cuối là **new**, chỉ xuất hiện ở đầu là **churn**.

```python
pre_rates = pre.set_index("subscription_id")["mrr_k"].to_dict()
end_rates = now.set_index("subscription_id")["mrr_k"].to_dict()
pre_ids, end_ids = set(pre_rates), set(end_rates)
common = pre_ids & end_ids

new_mrr = sum(end_rates[k] for k in end_ids - pre_ids)
churn_mrr = sum(pre_rates[k] for k in pre_ids - end_ids)
expansion_mrr = sum(
    max(end_rates[k] - pre_rates[k], 0) for k in common
)
contraction_mrr = sum(
    max(pre_rates[k] - end_rates[k], 0) for k in common
)

starting_mrr, ending_mrr = sum(pre_rates.values()), sum(end_rates.values())
net_new_mrr = new_mrr + expansion_mrr - contraction_mrr - churn_mrr

assert starting_mrr == 6100
assert new_mrr == 2000  # Zeta 800 + Eta 1200
assert churn_mrr == 600  # Gamma
assert expansion_mrr == 500  # Delta
assert contraction_mrr == 0
assert net_new_mrr == 1900
assert ending_mrr == starting_mrr + net_new_mrr == 8000

arr_runrate_k = 12 * ending_mrr
fixed_tcv_k = terms.loc[
    terms["subscription_id"].isin(["s02", "s05"]),
    "recurring_amount_k"
].sum()

grr = (starting_mrr - churn_mrr - contraction_mrr) / starting_mrr
nrr = (
    starting_mrr + expansion_mrr - contraction_mrr - churn_mrr
) / starting_mrr

assert arr_runrate_k == 96000
assert fixed_tcv_k == 36000
assert np.isclose(grr, 5500/6100)
assert np.isclose(nrr, 6000/6100)

print({
    "start_mrr": starting_mrr,
    "new": new_mrr, "expansion": expansion_mrr,
    "contraction": contraction_mrr, "churn": churn_mrr,
    "end_mrr": ending_mrr, "net_new": net_new_mrr,
    "ARR_runrate": arr_runrate_k, "fixed_TCV": fixed_tcv_k,
    "GRR_percent": grr*100, "NRR_percent": nrr*100,
})
```

**Giới hạn:** Nếu một thuê bao churn rồi reactivated **giữa hai snapshots**, hai ảnh chụp không đủ để nhận diện mọi chuyển động. Báo cáo production cần **event/change ledger** với mốc hiệu lực, taxonomy new/upgrade/downgrade/churn/reactivation và reconciled snapshots.

## 20. Python: minh họa service proxy và lỗi chuẩn hóa recurring

```python
import matplotlib.pyplot as plt

mrr_by_snapshot = pd.Series(
    [6100, 6800, 8000],
    index=["30/11", "01/12", "15/12"]
)
fig, ax = plt.subplots(figsize=(7, 4))
ax.bar(mrr_by_snapshot.index, mrr_by_snapshot.values)
ax.set_ylabel("Nghìn VND / tháng")
ax.set_title("MRR tại ba snapshot")
plt.show()

fig, ax = plt.subplots(figsize=(7, 4))
ax.bar(month_collected.index, month_collected.to_numpy())
ax.set_ylabel("Nghìn VND / kỳ")
ax.set_title("Cash collected theo ngày thanh toán")
plt.show()

# Service-value proxy, 14 ngày của nhóm s01/s02/s04/s05/s06;
# thêm 5 ngày của Eta. Không phải recognized accounting revenue.
dec_service_proxy = 6800 * (14 / 31) + 1200 * (5 / 31)
assert np.isclose(dec_service_proxy, 101200 / 31)
assert np.isclose(dec_service_proxy, 3264.516129032258)

wrong_nov_mrr = 6100 - 2000 + 24000  # Epsilon annual invoice
wrong_dec_mrr = ending_mrr + 3000      # Zeta one-time setup
assert wrong_nov_mrr == 28100
assert wrong_dec_mrr == 11000
assert 12 * wrong_dec_mrr == 132000
assert 12 * wrong_dec_mrr - arr_runrate_k == 36000
```

Nhầm **24.000 annual prepay của Epsilon** thành MRR tháng 11 làm MRR tăng giả từ **6.100 lên 28.100** (dư **22.000**). Nhầm **setup 3.000** của Zeta thành recurring MRR khiến MRR hiện tại sai **11.000** thay vì **8.000**, ARR run-rate sai thêm **36.000 nghìn VND/năm**.

**Không trộn kiểu dữ liệu:** Cash theo calendar period là **flow**; MRR tại `t` là **stock/run-rate**. Tháng 11 đã đủ ngày, 01–14/12 chưa đủ kỳ. Mọi biểu đồ phải ghi **đơn vị, ngày snapshot, cohort và phạm vi phí**.

## 21. R: tính độc lập MRR từ price intervals

Đây là ví dụ **base R** không cần dữ liệu ngoài. `Date` được hiểu theo lịch Việt Nam của ví dụ; production có timestamps `POSIXct` cần chuyển timezone trước khi chốt ngày.

```r
terms <- data.frame(
  id = c("s01","s02","s03","s04","s04","s05","s06","s07"),
  start = as.Date(c(
    "2026-11-01","2026-10-01","2026-11-01","2026-11-01",
    "2026-12-01","2026-11-01","2026-12-01","2026-12-10"
  )),
  end = as.Date(c(
    NA_character_,"2027-10-01","2026-12-01","2026-12-01",
    NA_character_,"2027-11-01",NA_character_,NA_character_
  )),
  cadence = c(
    "monthly","annual","monthly","monthly",
    "monthly","annual","monthly","monthly"
  ),
  price_k = c(1000,12000,600,1500,2000,24000,800,1200),
  stringsAsFactors = FALSE
)
terms$mrr_k <- ifelse(
  terms$cadence == "annual",
  terms$price_k / 12, terms$price_k
)

active_at <- function(day) {
  x <- terms[terms$start <= day &
    (is.na(terms$end) | day < terms$end), , drop=FALSE]
  stopifnot(!anyDuplicated(x$id))
  x
}

pre <- active_at(as.Date("2026-11-30"))
dec1 <- active_at(as.Date("2026-12-01"))
now <- active_at(as.Date("2026-12-15"))

stopifnot(
  nrow(terms) == 8L,
  length(unique(terms$id)) == 7L,
  nrow(pre) == 5L, nrow(dec1) == 5L, nrow(now) == 6L,
  sum(pre$mrr_k) == 6100,
  sum(dec1$mrr_k) == 6800,
  sum(now$mrr_k) == 8000
)

start_mrr <- setNames(pre$mrr_k, pre$id)
end_mrr <- setNames(now$mrr_k, now$id)
start_ids <- names(start_mrr)
end_ids <- names(end_mrr)
common <- intersect(start_ids, end_ids)

new <- sum(end_mrr[setdiff(end_ids, start_ids)])
churn <- sum(start_mrr[setdiff(start_ids, end_ids)])
expansion <- sum(pmax(end_mrr[common] - start_mrr[common], 0))
contraction <- sum(pmax(start_mrr[common] - end_mrr[common], 0))

stopifnot(
  new == 2000, churn == 600, expansion == 500, contraction == 0,
  sum(pre$mrr_k) + new + expansion - churn == sum(now$mrr_k),
  12 * sum(now$mrr_k) == 96000
)

fixed_tcv_k <- sum(terms$price_k[
  terms$id %in% c("s02","s05")
])
stopifnot(fixed_tcv_k == 36000)
grr <- (6100 - 600) / 6100
nrr <- (6100 + 500 - 600) / 6100
stopifnot(isTRUE(all.equal(grr, 5500/6100)))
stopifnot(isTRUE(all.equal(nrr, 6000/6100)))

print(c(
  starting_mrr=6100, new=new, expansion=expansion,
  contraction=contraction, churn=churn, ending_mrr=8000,
  fixed_tcv=fixed_tcv_k, arr_runrate=96000,
  grr=grr, nrr=nrr
))
```

### 21.1. R: invoices và payment success logic

```r
invoices <- data.frame(
  id = sprintf("i%02d", 1:9),
  date = as.Date(c(
    "2026-10-01","2026-11-01","2026-11-01","2026-11-01",
    "2026-11-01","2026-12-01","2026-12-01","2026-12-01",
    "2026-12-10"
  )),
  recurring_k = c(
    12000,1000,600,1500,24000,1000,2000,800,1200
  ),
  setup_k = c(0,0,0,0,0,0,0,3000,0),
  stringsAsFactors = FALSE
)
invoices$total_k <- invoices$recurring_k + invoices$setup_k

raw_payments <- data.frame(
  receipt = sprintf("r%02d", 1:9),
  payment_id = c(sprintf("p%02d", 1:8), "p08"),
  invoice_id = c(sprintf("i%02d", 1:8), "i08"),
  date = as.Date(c(
    "2026-10-01","2026-11-01","2026-11-01","2026-11-02",
    "2026-11-01","2026-12-02","2026-12-01","2026-12-02",
    "2026-12-02"
  )),
  amount_k = c(
    12000,1000,600,1500,24000,1000,2000,3800,3800
  )
)
stopifnot(
  nrow(invoices) == 9L,
  sum(invoices$recurring_k) == 44100,
  sum(invoices$setup_k) == 3000,
  sum(invoices$total_k) == 47100,
  nrow(raw_payments) == 9L,
  length(unique(raw_payments$payment_id)) == 8L
)
payments <- raw_payments[
  !duplicated(raw_payments$payment_id), ,
  drop=FALSE
]
stopifnot(nrow(payments) == 8L, sum(payments$amount_k) == 45900)

periods <- c("2026-10","2026-11","2026-12")
month_sum <- function(amount, date) {
  x <- tapply(amount, format(date, "%Y-%m"), sum)
  as.numeric(x[periods])
}
billings <- month_sum(invoices$total_k, invoices$date)
cash <- month_sum(payments$amount_k, payments$date)

stopifnot(
  identical(billings, c(12000,27100,8000)),
  identical(cash, c(12000,27100,6800))
)
print(data.frame(month=periods, billings_k=billings, cash_k=cash))
```

Trong production, không chỉ dùng `!duplicated(payment_id)` nếu cùng payment ID có pending→success hoặc amount correction. Cần historical **payment state as-of** và allocation cho invoice. `billings-cash` chỉ bằng AR trong ví dụ không có opening balance/partial payments.

## 22. SQL: điểm MRR tại snapshot và movement giữa hai mốc

**Giả định data contract** `subscription_price_intervals(subscription_id,effective_from,effective_to,cadence,recurring_amount_vnd,eligible_for_mrr)`:
- `effective_from` inclusive, `effective_to` exclusive; có thể NULL khi chưa kết thúc.
- `recurring_amount_vnd` là **monthly fee** cho cadence monthly, **annual fee** cho cadence annual.
- Mỗi `subscription_id` có tối đa một active eligible price interval tại mỗi ảnh chụp; phí setup được lưu **riêng**.
- `timestamptz` và calendar được chốt theo Asia/Ho_Chi_Minh; tiền SQL là **VND**, không phải nghìn VND.

```sql
-- PostgreSQL-style demonstration, không chạy trên hệ thống thật.
WITH snapshots AS (
    SELECT 'Nov30' AS label,
        TIMESTAMPTZ '2026-11-30 23:59:59+07' AS as_of
    UNION ALL SELECT 'Dec01', TIMESTAMPTZ '2026-12-01 00:00:00+07'
    UNION ALL SELECT 'Dec15', TIMESTAMPTZ '2026-12-15 00:00:00+07'
),
active AS (
    SELECT
        s.label, p.subscription_id,
        CASE
            WHEN p.cadence = 'annual'
                THEN p.recurring_amount_vnd / 12.0
            WHEN p.cadence = 'monthly'
                THEN p.recurring_amount_vnd
            ELSE NULL
        END AS monthly_mrr_vnd
    FROM snapshots AS s
    JOIN subscription_price_intervals AS p
      ON p.effective_from <= s.as_of
     AND (p.effective_to IS NULL OR s.as_of < p.effective_to)
     AND p.eligible_for_mrr = TRUE
)
SELECT
    label,
    COUNT(DISTINCT subscription_id) AS active_subscriptions,
    SUM(monthly_mrr_vnd) AS mrr_vnd_per_month
FROM active
GROUP BY label
ORDER BY label;
```

Expected result **nếu input tương đương bộ số giả định**:

```text
Nov30: 5 subscriptions, MRR 6,100,000 VND/month
Dec01: 5 subscriptions, MRR 6,800,000 VND/month
Dec15: 6 subscriptions, MRR 8,000,000 VND/month
```

Để tạo MRR movement từ hai snapshot đã chuẩn hóa một dòng/`subscription_id`, dùng `FULL OUTER JOIN`:

```sql
-- start_rate / end_rate: views one row per subscription.
SELECT
    COALESCE(s.subscription_id, e.subscription_id) AS subscription_id,
    COALESCE(s.mrr_vnd, 0) AS start_mrr_vnd,
    COALESCE(e.mrr_vnd, 0) AS end_mrr_vnd,
    CASE WHEN s.subscription_id IS NULL
         THEN COALESCE(e.mrr_vnd, 0) ELSE 0 END AS new_mrr_vnd,
    CASE WHEN e.subscription_id IS NULL
         THEN COALESCE(s.mrr_vnd, 0) ELSE 0 END AS churn_mrr_vnd,
    CASE WHEN s.subscription_id IS NOT NULL
           AND e.subscription_id IS NOT NULL
         THEN GREATEST(e.mrr_vnd - s.mrr_vnd, 0)
         ELSE 0 END AS expansion_mrr_vnd,
    CASE WHEN s.subscription_id IS NOT NULL
           AND e.subscription_id IS NOT NULL
         THEN GREATEST(s.mrr_vnd - e.mrr_vnd, 0)
         ELSE 0 END AS contraction_mrr_vnd
FROM start_rate AS s
FULL OUTER JOIN end_rate AS e
  ON e.subscription_id = s.subscription_id;
```

**Giới hạn:** Query dựa hai snapshots sẽ bỏ sót churn rồi reactivation **giữa kỳ**. Cần change-event history nếu muốn phân loại từng movement. Không lấy sự tăng invoices làm expansion nếu recurring contract fee không đổi.

## 23. SQL: tính billings và cash theo **hai đồng hồ riêng**

Tách **invoice issued time** và **payment succeeded time**. Dữ liệu ví dụ có 9 invoices với `47.100 nghìn VND` tổng hóa đơn và 8 payments unique với `45.900 nghìn VND` tiền thu. Một hợp đồng năm có thể đã invoice/paid trước nhiều tháng so với service interval.

Giả định hai **canonical views**:
- `invoice_ledger_asof(invoice_id, issued_at, recurring_charge_vnd, setup_charge_vnd)`: một dòng/invoice đã phát hành, as-of 15/12.
- `successful_payments_asof(payment_id, invoice_id, paid_at, amount_vnd)`: một dòng/**payment ID đã xác nhận success**, đã khử retry và tái dựng state tại as-of.
- `raw_payment_receipts` là staging raw, **không** dùng để cộng cash nếu có retry p08.
- Các time columns là `timestamptz`; tiền có đơn vị **VND** (khác bảng số học theo nghìn VND).

```sql
-- PostgreSQL-style example. Tính hai aggregate RIÊNG rồi mới join.
WITH month_spine AS (
    SELECT DATE '2026-10-01' AS month_key
    UNION ALL SELECT DATE '2026-11-01'
    UNION ALL SELECT DATE '2026-12-01'
),
billings AS (
    SELECT
        date_trunc(
            'month', issued_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_key,
        COUNT(DISTINCT invoice_id) AS invoice_count,
        SUM(recurring_charge_vnd) AS recurring_invoiced_vnd,
        SUM(setup_charge_vnd) AS setup_invoiced_vnd,
        SUM(recurring_charge_vnd + setup_charge_vnd)
            AS total_invoiced_vnd
    FROM invoice_ledger_asof
    WHERE issued_at < TIMESTAMPTZ '2026-12-15 00:00:00+07'
    GROUP BY 1
),
collections AS (
    SELECT
        date_trunc(
            'month', paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_key,
        COUNT(DISTINCT payment_id) AS payment_count,
        SUM(amount_vnd) AS collected_vnd
    FROM successful_payments_asof
    WHERE paid_at < TIMESTAMPTZ '2026-12-15 00:00:00+07'
    GROUP BY 1
)
SELECT
    m.month_key,
    COALESCE(i.invoice_count, 0) AS invoices_issued,
    COALESCE(p.payment_count, 0) AS payments_successful,
    COALESCE(i.recurring_invoiced_vnd, 0) AS recurring_billings_vnd,
    COALESCE(i.setup_invoiced_vnd, 0) AS one_time_setup_vnd,
    COALESCE(i.total_invoiced_vnd, 0) AS total_billings_vnd,
    COALESCE(p.collected_vnd, 0) AS cash_collected_vnd
FROM month_spine AS m
LEFT JOIN billings AS i ON m.month_key = i.month_key
LEFT JOIN collections AS p ON m.month_key = p.month_key
ORDER BY m.month_key;
```

Kết quả dự kiến từ **đúng bộ giả định**, đơn vị VND:

```text
month       billings       cash_collected
2026-10     12,000,000     12,000,000
2026-11     27,100,000     27,100,000
2026-12      8,000,000      6,800,000  (only through Dec 14)
TOTAL       47,100,000     45,900,000
```

**Không dùng `SUM(invoice_lines)` nhân với từng payment** trong cùng join — một invoice nhiều lines/payments sẽ gây **fanout**. `COALESCE(...,0)` chỉ hợp lệ khi dữ liệu nguồn được xác nhận **đầy đủ**; thiếu partition do lỗi ETL không được hiểu là tháng doanh thu bằng 0.

### 23.1. SQL QA uniqueness và lịch sử hiệu lực

```sql
-- Subscription không được có >1 price interval active cùng một as-of.
SELECT subscription_id, COUNT(*) AS active_intervals
FROM subscription_price_intervals
WHERE eligible_for_mrr = TRUE
  AND effective_from <= TIMESTAMPTZ '2026-12-15 00:00:00+07'
  AND (
    effective_to IS NULL OR
    TIMESTAMPTZ '2026-12-15 00:00:00+07' < effective_to
  )
GROUP BY subscription_id
HAVING COUNT(*) > 1;

-- Payment success ledger: một payment ID chỉ một dòng logic.
SELECT payment_id, COUNT(*) AS n
FROM successful_payments_asof
GROUP BY payment_id
HAVING COUNT(*) > 1;

-- Raw receipts có payment retry hoặc state updates cần phân loại.
SELECT payment_id, COUNT(*) AS raw_receipts
FROM raw_payment_receipts
GROUP BY payment_id
HAVING COUNT(*) > 1;

-- Một invoice ID không được tạo nhiều invoice canonical rows.
SELECT invoice_id, COUNT(*) AS n
FROM invoice_ledger_asof
GROUP BY invoice_id
HAVING COUNT(*) > 1;
```

**Lưu ý trạng thái:** `ROW_NUMBER()` giữ receipt đầu chỉ đúng với **retry bất biến** như p08 trong bài. Nếu payment thay đổi trạng thái pending→success, cần lấy **canonical latest state as-of** theo source-of-truth, không xóa receipt mới như “bản lặp”. Nếu chargeback/refund xảy ra, nên có ledger reversal và điều chỉnh cash/AR theo policy.

### 23.2. Công nợ không phải hiệu `billings\_month - cash\_month` tổng quát

Một truy vấn production về AR cần lấy **invoice balances tại snapshot**, đối chiếu mọi `payment\_allocation_id`, credits, refunds/chargebacks, write-offs, opening balance. Trong bộ học, tất cả invoice cũ đã trả đủ, chỉ còn i09 `1.200 nghìn VND` unpaid. Không suy mọi chênh lệch cùng tháng là công nợ nếu kỳ thanh toán lệch ngày.

## 24. Checklist trước khi công bố TCV, cash và MRR

### 24.1. Contract và lifecycle

1. **Contract grain:** Một `contract_id`/`subscription_id` theo policy; hợp đồng tháng và năm có phân loại chính xác?
2. **Value scope:** TCV/ACV gồm recurring only hay setup/usage/tax? Term năm có thực sự **committed** không?
3. **Timing:** `signed_at`, `service_start_at`, `cancel_effective_at` và `price_effective_at` tách biệt?
4. **Price intervals:** Không chồng lấn trong cùng subscription; Delta không giữ cả hai giá khi tính snapshot?
5. **Eligibility:** Active, free trial, paused, unpaid, overdue và grace period có version rule?
6. **Cadence:** Monthly price không bị chia 12; annual recurring amount đã chia 12; currency quy đổi theo policy?
7. **One-time fees:** Setup 3.000 của Zeta bị loại khỏi MRR/ARR run-rate đúng policy?
8. **Forecast:** Có gọi ARR run-rate là kỳ vọng có mô hình hay nhầm với TCV đã cam kết?

### 24.2. Invoice, payment và dữ liệu sự kiện

9. **Invoice grain:** i01–i09 unique, recurring line/one-time line phân biệt, credit notes có ghi?
10. **Payment grain:** 9 raw receipts → 8 unique successful payment IDs? p08 retry loại một lần?
11. **Payment state:** Success tại as-of, không tính pending, failed, voided; corrections có ledger?
12. **Date clocks:** Issued date, succeeded date, service effective date và ingestion date không dùng thay nhau?
13. **Currency:** Đúng đơn vị VND vs nghìn VND; FX và tax đã xử lý thống nhất?
14. **Cash scope:** Gross payment success hay bank settlement net fees? Tên metric phản ánh nguồn?
15. **AR:** Invoice i09 unpaid 1.200, không đẩy tiền chưa thu vào cash?
16. **Completeness:** Dữ liệu late-arriving, retry, missing payments có được kiểm tra? Missing không tự bằng zero.
17. **Reconciliation:** Billings **47.100**, collected **45.900**, open **1.200** tại snapshot, trong giả định không có credit/partial payment?

### 24.3. MRR, waterfall và quyết định

18. **MRR snapshots:** Nov30 **6.100**, Dec1 **6.800**, Dec15 **8.000** nghìn VND/tháng?
19. **Movement:** Starting **6.100 + New 2.000 + Expansion 500 − Churn 600 = Ending 8.000**?
20. **ARR/TCV:** ARR run-rate **96.000**, fixed-term recurring TCV **36.000**, không gộp thành cùng estimand?
21. **Retention:** NRR/GRR loại new MRR khỏi starting cohort, cùng mốc thời gian?
22. **Recognized revenue:** Đã tách khỏi MRR và billings chưa? Fee structure và nghĩa vụ thực hiện được rà soát?
23. **Small samples:** Một khách churn có thể làm NRR biến động mạnh; có báo counts/cohorts không?
24. **Action:** Nếu cần phân tích tác động của campaign, có dùng randomized holdout/causal identification thay vì chỉ so MRR trước sau?
25. **Reproducibility:** Lưu chính sách metrics, snapshot, mã truy vấn, cost scope, data quality flags và ngày báo cáo?

### 24.4. Mẫu báo cáo cho bộ phận kinh doanh và tài chính

> “Tính tới **15/12/2026 00:00+07**, trong bảy thuê bao giả định có **sáu thuê bao active**, tạo **MRR 8.000 nghìn VND/tháng** và **ARR run-rate 96.000 nghìn VND/năm**. MRR cuối tháng 11 là **6.100**, thay đổi nhờ **new +2.000**, **expansion +500** và **churn −600**. Chỉ hai hợp đồng năm Beta và Epsilon có **TCV recurring cố định 36.000 nghìn VND**; không thể gọi ARR run-rate của tất cả khách là TCV đã cam kết. Từ tháng 10 tới trước cutoff, **billings 47.100** và **cash collected 45.900 nghìn VND**, còn invoice Eta **1.200** chưa thu. Khoản Epsilon trả trước 24.000 trong tháng 11 làm cash tháng 11 **27.100**, nhưng MRR snapshot tháng 11 chỉ **6.100**. Đây là các chỉ số vận hành với định nghĩa riêng, không tự là recognized revenue kế toán hoặc dự báo chắc chắn cho năm tới.”

## 25. Bài tập thực hành

Trừ câu ghi rõ **“kịch bản độc lập”**, bài 1–20, 23–24 dùng bộ **bảy thuê bao** và invoice/payment ledger ở mục 4–5; snapshot **15/12/2026 00:00 +07**. Đơn vị là **nghìn VND**, trừ khi ghi rõ.

**Bài 1 — Định nghĩa.** Nêu sự khác nhau giữa TCV, tiền đã thu và MRR. Vì sao không cộng chúng để được “doanh thu”?

**Bài 2 — Ba mốc thời gian.** Chỉ ra khác biệt giữa `signed_at`, `effective_at`, `invoice_issued_at` và `payment_succeeded_at`.

**Bài 3 — Annual normalization.** Beta trả 12.000 cho 12 tháng và Epsilon trả 24.000 cho 12 tháng. Mỗi thuê bao đóng góp bao nhiêu MRR khi active?

**Bài 4 — Giá tháng.** MRR của Alpha, Gamma, Delta, Zeta, Eta theo từng khoảng hiệu lực là bao nhiêu? Gói nào có thay đổi giữa November và December?

**Bài 5 — MRR cuối 30/11.** Tính tổng và số subscription active lúc cuối 30/11.

**Bài 6 — MRR đầu 01/12.** Gamma churn, Delta upgrade và Zeta bắt đầu. Tính tổng MRR và số active subscriptions ngay sau các thay đổi.

**Bài 7 — MRR 15/12.** Eta bắt đầu 10/12 nhưng chưa thanh toán i09. MRR và số active subscriptions tại snapshot là bao nhiêu theo policy của bài?

**Bài 8 — Waterfall.** Từ MRR cuối 30/11 tới 15/12, tính New, Expansion, Contraction, Churn và Net New MRR.

**Bài 9 — Trả tiền ≠ MRR.** Tại sao Epsilon có cash 24.000 trong tháng 11 nhưng MRR chỉ 2.000/tháng? Beta không thu tiền tháng 11 nhưng vẫn có MRR bao nhiêu?

**Bài 10 — Setup một lần.** Zeta thanh toán invoice 3.800, trong đó setup 3.000 và recurring 800. MRR Zeta là bao nhiêu? Nếu cộng setup nhầm vào MRR sẽ sai bao nhiêu?

**Bài 11 — ARR run-rate.** Tính `12\times MRR(15/12)`. Vì sao không gọi đó là TCV đã cam kết của cả bảy khách?

**Bài 12 — Fixed TCV và ACV.** Tính recurring TCV và ACV của hai hợp đồng năm Beta/Epsilon, không đưa thuê bao tháng vào cam kết 12 tháng.

**Bài 13 — Billings theo tháng.** Tính billings từ invoices tháng 10, tháng 11 và 01–14/12; trong billings December có bao nhiêu là setup?

**Bài 14 — Cash theo tháng.** Tính cash collected tháng 10, tháng 11, 01–14/12, và tổng tới cutoff.

**Bài 15 — Webhook retry.** Có bao nhiêu raw payment receipts, bao nhiêu logical unique payment IDs? Nếu cộng raw sẽ bị đội bao nhiêu, vì sao?

**Bài 16 — Invoice chưa thu.** i09 có amount 1.200, no payment. Tính outstanding đơn giản và giải thích tác động riêng lên billings, cash, MRR.

**Bài 17 — Gross recurring invoices khác MRR.** Recurring invoice lines tổng tháng 11 là 27.100; MRR Nov30 là 6.100. Nguyên nhân chính là gì?

**Bài 18 — GRR/NRR.** Tính GRR và NRR dựa trên starting MRR 6.100, churn 600, expansion 500, không có contraction. Tại sao không cộng new 2.000 vào NRR?

**Bài 19 — Logo churn vs revenue churn.** Có 1 trong 5 starting subscriptions churn. Tính logo churn rate và churned MRR/start MRR.

**Bài 20 — Service proxy.** Nếu theo minh họa day-count ở mục 12, tính recurring service proxy 01–14/12 và giải thích vì sao khác MRR tại 15/12.

**Bài 21 — Proration (kịch bản độc lập).** Thuê bao mới giá 1.200/tháng, bắt đầu ngày 16 trong tháng 30 ngày và invoice phần 15 ngày còn lại. Tính invoice đầu và normalized MRR.

**Bài 22 — Hợp đồng ký chưa effective (kịch bản độc lập).** Hợp đồng năm 24.000 ký 10/12, start 01/01, chưa thu tiền. Đến 15/12 TCV ký, cash và MRR lần lượt thế nào?

**Bài 23 — Kiểm thử SQL/data.** Nêu ít nhất sáu kiểm tra trước khi dùng MRR và cash cho dashboard: grain, time interval, annual normalization, one-time fee, payment states, currency và as-of.

**Bài 24 — Báo cáo.** Viết 5–7 câu cho giám đốc kinh doanh/tài chính, có TCV, cash, MRR, ARR, movement, invoice outstanding, ví dụ annual prepay, và giới hạn kế toán.

## 26. Đáp án và gợi ý tự đối chiếu

1. **TCV** đo giá trị trong thời hạn hợp đồng theo phạm vi đã định; **cash** là tiền payment success; **MRR** là giá trị recurring chuẩn hóa mỗi tháng của active subscriptions tại snapshot. Đây là các góc nhìn **khác thời gian và đơn vị**, không cộng cùng thành revenue.
2. `signed_at` là ngày ký; `effective_at` là ngày gói có quyền sử dụng/price hiệu lực; `invoice_issued_at` là lúc lập hóa đơn; `payment_succeeded_at` là lúc ghi nhận khoản thanh toán thành công. Có thể cách nhau hàng tháng.
3. Beta `12.000/12=\boxed{1.000}`; Epsilon `24.000/12=\boxed{2.000}` nghìn VND/tháng.
4. Alpha **1.000**; Gamma **600 trước 01/12, 0 sau**; Delta **1.500 trước 01/12 và 2.000 sau**, nên **expansion +500**; Zeta **800 từ 01/12**; Eta **1.200 từ 10/12**. Hai annual plans khác được liệt kê riêng.
5. Nov30 có **5 subscriptions** s01–s05; MRR `1.000+1.000+600+1.500+2.000=\boxed{6.100}`.
6. Dec1 có **5 subscriptions** s01,s02,s04,s05,s06; MRR `6.100−600+500+800=\boxed{6.800}`.
7. Dec15 có **6 subscriptions**, MRR `6.800+1.200=\boxed{8.000}`. Eta active theo `eligible\_for\_MRR` dù invoice chưa thanh toán, nhưng cần phân tích collection risk riêng.
8. New **2.000** = Zeta800+Eta1.200; Expansion **500** (Delta), Contraction **0**, Churn **600** (Gamma), Reactivation **0**. Net New MRR `2.000+500−600=\boxed{1.900}`; Ending 6.100+1.900=**8.000**.
9. Epsilon thu **24.000** trả trước cho 12 tháng nên normalized MRR **2.000**; Beta thu **12.000 từ tháng 10** nên tháng 11 cash **0** từ Beta nhưng MRR **1.000**.
10. Zeta **MRR=800**, setup one-time **3.000** bị loại. Nếu đưa vào, MRR Zeta sai **3.800** và tổng MRR hiện tại sai **11.000** thay vì 8.000, dư **3.000**.
11. `ARR=12\times8.000=\boxed{96.000}` nghìn VND/năm run-rate. Các thuê bao tháng không cam kết một năm; ARR chịu churn, prices, FX và payment risk nên không phải TCV chắc chắn.
12. TCV recurring Beta **12.000** và Epsilon **24.000**, tổng `\boxed{36.000}` nghìn VND theo hai fixed-term contracts. Vì mỗi hợp đồng đúng 12 tháng, annualized ACV tương ứng là **12.000** và **24.000**, tổng **36.000 nghìn VND/năm**.
13. Billings: October **12.000**, November **27.100**, Dec1–14 **8.000**, tổng **47.100**. Trong December có **3.000 setup one-time**; recurring invoice lines Dec **5.000**.
14. Cash: October **12.000**, November **27.100**, Dec1–14 **6.800**; tổng `\boxed{45.900}`. Khác 47.100 billings do i09 **1.200 chưa thu**.
15. **9 raw receipts, 8 unique payment IDs**. r09 gửi lặp p08 amount **3.800**, nên tổng raw **49.700**, dư **3.800** so với 45.900. Dedup trên canonical `payment_id` sau kiểm tra payload/state.
16. Invoice i09 **1.200** tạo billings December **+1.200**, cash **+0**, outstanding đơn giản **1.200**. MRR Eta **1.200** từ 10/12 theo active policy, không tự xóa vì chưa có payment.
17. Epsilon phát hành/thu invoice annual **24.000 trong tháng 11**, nhưng chỉ góp **2.000 MRR**; các hóa đơn tháng khác cũng chỉ đo invoicing, không phải run-rate tại snapshot.
18. `GRR=(6.100−600)/6.100≈\boxed{90{,}16\%}`; `NRR=(6.100+500−600)/6.100≈\boxed{98{,}36\%}`. New MRR thuộc khách mới, không thuộc starting cohort nên loại khỏi numerator retention.
19. Logo churn `1/5=\boxed{20\%}`; MRR churn `600/6.100≈\boxed{9{,}84\%}`. Hai tỷ lệ khác vì subscription có recurring value khác nhau.
20. `6.800\times14/31+1.200\times5/31=101.200/31≈\boxed{3.264{,}52}` nghìn VND recurring-service proxy, vì mới 14 ngày quan sát; MRR **8.000** là monthly run-rate tại ngày 15/12, không phải giá trị dịch vụ của 14 ngày.
21. Prorated first invoice `1.200\times15/30=\boxed{600}`; normalized active MRR có thể vẫn **1.200** theo contracted monthly recurring rate. Đây là ca độc lập.
22. Trước 15/12: signed TCV **24.000**, cash **0**, active MRR **0**. Khi start 01/01 có thể ghi **2.000 MRR**, nhưng chưa tự chứng minh recognized revenue 24.000.
23. Ví dụ: unique subscription IDs; no overlapping active intervals; annual amount /12; one-time fees excluded; price changes time-versioned; payment_id unique after state reconciliation; payment success and invoice allocations; timezone và as-of; FX; no missing ingestion; trial/pause/unpaid eligibility version; bridge starting+movements=ending.
24. Một báo cáo đạt có: **TCV cố định 36.000**, cash thành công tổng **45.900**, billings **47.100**, AR đơn giản i09 **1.200**, MRR **6.100→8.000** (New +2.000, Expansion +500, Churn −600), ARR run-rate **96.000**; nhắc Epsilon annual prepay **24.000 tháng 11**, không đưa setup vào MRR, và nói rõ MRR/cash/TCV **không tự là revenue kế toán**.

## 27. Ghi nhớ

- **TCV** = giá trị hợp đồng cam kết trong thời hạn theo scope; **cash collected** = tiền thanh toán thành công ở event date; **MRR** = giá trị định kỳ chuẩn hóa một tháng của các thuê bao eligible tại snapshot. **Ba chỉ số không thể dùng thay nhau.**
- Bộ giả định gồm **7 subscriptions, 8 price intervals, 9 invoices, 9 raw payment receipts nhưng chỉ 8 payment IDs success**. Giữ grain riêng cho hợp đồng, price intervals, invoice lines và payment IDs.
- MRR từ **6.100 (30/11) → 6.800 (01/12) → 8.000 (15/12)** nghìn VND/tháng. Waterfall **+2.000 new, +500 expansion, −600 churn**, net change **+1.900**.
- Hai hợp đồng năm cố định **TCV recurring 36.000**, đóng góp MRR chỉ **3.000**. Tổng ARR run-rate của cả cơ sở tại 15/12 **96.000** là **tốc độ thường niên hóa**, không phải giá trị chắc chắn thu trong năm tới.
- Cash **12.000 tháng 10, 27.100 tháng 11, 6.800 từ 01–14/12**, tổng **45.900**; billings **47.100** và invoice i09 unpaid **1.200**. Annual prepay và setup một lần làm cash/billings lệch mạnh MRR.
- **Không tính setup 3.000 vào MRR**; không lấy annual invoice 24.000 làm giá recurring của một tháng; không lấy giá price interval mới đè lịch sử cũ.
- MRR/ARR là **metric quản trị**, **không tự là doanh thu kế toán recognized**. Cần tách service-value, performance obligations, cash settlement, taxes, discounts, refunds và principal/agent policy khi phân tích tài chính.
- Muốn tin các so sánh, luôn lưu **effective dates, timezone, snapshot, eligibility policy, billing cadence, payment state, FX và metric version**; đối soát số học và làm rõ **cửa sổ 01–14/12 chưa đủ tháng**.








