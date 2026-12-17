# Theo dõi chuyển gói giữa tháng và phân biệt điều chỉnh hóa đơn với thay đổi MRR

> **Chương:** Doanh thu thuê bao  
> **Dịch vụ học tập:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Đổi gói ngày 16, hóa đơn chênh 150.000 nhưng MRR tăng 300.000: có sai không?

Một doanh nghiệp cung cấp gói thuê bao cho đối tác đăng tài sản trên nền tảng thuê: **Basic 200.000 VND/tháng**, **Pro 500.000 VND/tháng** và **Team 1.200.000 VND/tháng**. Ngày **16/04/2027**, một đối tác chuyển từ Basic sang Pro.

Nếu tháng có 30 ngày, dịch vụ gói cũ đã dùng 15 ngày và gói mới được dùng 15 ngày:

- Phần Basic chưa sử dụng được ghi **credit −100.000 VND**.
- Phần Pro còn lại được ghi **charge +250.000 VND**.
- **Điều chỉnh hóa đơn trong tháng** = \(+150.000\) VND.
- **Thay đổi MRR khi quyền sử dụng Pro có hiệu lực** = \(500.000-200.000=\boxed{+300.000\ \text{VND/tháng}}\).

Hai kết quả khác nhau là **đúng**: một kết quả đo **phần tiền dịch vụ của 15 ngày còn lại**; kết quả kia đo **tốc độ doanh thu thuê bao định kỳ được chuẩn hóa theo tháng** tại thời điểm gói mới bắt đầu.

Sai lầm nguy hiểm là:

> “Hóa đơn tăng 150.000 đồng, vậy expansion MRR tháng này chỉ tăng 150.000 đồng.”

Nếu làm vậy, toàn bộ KPI expansion, contraction, NRR và dự báo doanh thu lặp lại sẽ bị sai.

Bài học hướng dẫn **tính MRR theo hợp đồng có hiệu lực**, **tính điều chỉnh hóa đơn theo thời gian cung cấp dịch vụ**, **tách credit một lần/thuế/hóa đơn trùng khỏi MRR** và **đối soát hai dòng số liệu mà không ép chúng bằng nhau**.

**Toàn bộ tên tài khoản, số tiền, ngày, hợp đồng, hóa đơn, thuế và quy trình trong bài là dữ liệu học tập giả định; không phản ánh dữ liệu thật của Rental App hay một nhà cung cấp cụ thể.**

## 2. Mục tiêu học tập và năng lực đầu ra

Sau bài, người học có thể:

1. Định nghĩa **MRR, ARR run-rate, expansion, contraction, churn, new MRR**, tách khỏi invoice, collection, recognized revenue và deferred revenue.
2. Dùng **effective_at** để xác định trạng thái thuê bao ở đầu/cuối kỳ, khác **posted_at** của invoice/credit note.
3. Phân biệt **chuyển gói ngày 16**, **giảm giá định kỳ từ ngày 16**, **goodwill credit một lần**, **hóa đơn trùng được đảo** và **thuế chỉ ghi trên hóa đơn**.
4. Tính **proration theo ngày** cho tháng 30 ngày, có điều kiện hoàn phần chưa sử dụng của gói cũ.
5. Xây bridge từ **MRR đầu kỳ → MRR cuối kỳ** bằng các loại movement độc quyền.
6. Xây bridge độc lập từ **service consideration của tháng → invoice net posted**, phân bổ đúng service period.
7. Giải thích vì sao **5.250.000 VND closing MRR** khác **4.775.000 VND service consideration tháng 4 sau one-off credit** và khác **5.995.000 VND tổng hóa đơn đã ghi**.
8. Tính **NRR, GRR, logo churn, ARPA** đúng tập thuê bao và chỉ số đầu kỳ.
9. Phân biệt **thay đổi hợp đồng có hiệu lực**, **thay đổi đã lên lịch** và **điều chỉnh hóa đơn hậu kiểm**.
10. Xác minh với **Python/pandas, R, PostgreSQL**, tránh event trùng, join nhiều–nhiều và leakage dữ liệu tương lai.
11. Lập dashboard và checklist chất lượng có **đúng khóa, thời gian, snapshot, đơn vị và quy tắc điều chỉnh lại báo cáo**.
12. Trình bày kết luận kinh doanh có giới hạn rõ, không coi mọi biến động tiền thu hoặc hóa đơn là biến động thuê bao.

## 3. Hợp đồng đo lường của ca 10 tài khoản

Một tính toán MRR không có ý nghĩa nếu không biết **đối tượng, quyền sử dụng và thời điểm**.

| Thuộc tính | Quy ước giả định |
| --- | --- |
| **Sản phẩm** | Gói thuê bao hàng tháng cho **workspace đối tác** trên sàn cho thuê; không phải doanh thu từng giao dịch thuê |
| **Đơn vị đếm** | Một `account_id` = một workspace, tối đa một gói trả phí có hiệu lực tại một thời điểm trong ví dụ |
| **Kỳ báo cáo** | **Tháng 04/2027**, từ `2027-04-01 00:00+07` đến trước `2027-05-01 00:00+07` |
| **Timezone** | `Asia/Ho_Chi_Minh` cho hợp đồng và billing events |
| **Tháng để proration** | **30 ngày**; chuyển gói có hiệu lực đúng `2027-04-16 00:00+07` |
| **Ngày ở gói cũ** | Từ 01/04 đến hết 15/04: **15/30 ngày** |
| **Ngày ở gói mới** | Từ 16/04 đến hết 30/04: **15/30 ngày** |
| **MRR** | Tổng **giá gói định kỳ sau giảm giá *định kỳ* đang có hiệu lực** ở thời điểm chốt, chuẩn hóa VND/tháng |
| **MRR không gồm** | Thuế, goodwill credit một lần, hóa đơn trùng, phí một lần, khoản trả trước kỳ sau |
| **Invoice posted** | Tổng các dòng charge/credit/tax **được phát hành** trong tháng; **không mặc định đã thu tiền** |
| **Revenue trong ca** | Để dạy reconciliation, giả định dịch vụ được cung cấp đều theo ngày, current-period goodwill credit giảm consideration của tháng 4; đây là **policy minh họa**, không phải kết luận kế toán áp dụng chung |
| **Data-as-of** | **03/05/2027 00:00+07**, giả định đã có đủ các dòng hóa đơn được ghi đến cuối 30/04; correction đến sau phải restate có version |
| **Tiền tệ** | VND; không có FX, thuế gián thu được nêu riêng, không tính các transaction fees của đơn thuê |
| **Nguồn số** | 10 tài khoản hư cấu với hợp đồng và invoice lines liệt kê đầy đủ bên dưới |

**MRR là KPI quản trị**, không phải một dòng tiền hoặc bút toán kế toán tự động. Giá trị MRR chuẩn hóa của hợp đồng có thể khác số tiền ghi nhận trong tháng ngay cả khi công ty tính toán đúng.

### Không gộp doanh thu thuê bao với doanh thu giao dịch thuê

Đối tác trả tiền cho tính năng đăng tin, hỗ trợ quản lý hoặc công cụ vận hành bằng **subscription fee**. Nếu nền tảng đồng thời thu hoa hồng trên giao dịch thuê, đây là **một stream doanh thu khác**. Bài chỉ đo MRR của **subscription product**; không đưa giá trị thuê gộp, tiền thu hộ hay transaction commission vào MRR.

## 4. Danh mục giá và cách xử lý giảm giá định kỳ

| Gói | Giá định kỳ chuẩn (VND/tháng) | Mô tả giả định |
| --- | ---: | --- |
| **Basic** | **200.000** | Tài khoản đối tác với tính năng cơ bản |
| **Pro** | **500.000** | Tính năng quản lý và phân tích nâng cao |
| **Team** | **1.200.000** | Nhóm cùng vận hành nhiều listing |

Không có tính tiền theo số giao dịch trong ca; một account chỉ có **một subscription active** tại một thời điểm. Mọi giá là **giá chưa bao gồm thuế**.

Định nghĩa:

\[
\boxed{
MRR_i(t)=
\begin{cases}
\text{recurring\_list\_price}_i(t)-\text{active\_recurring\_discount}_i(t),&
\text{nếu thuê bao đang active tại }t;\\
0,&\text{nếu chưa active/đã cancel có hiệu lực tại }t.
\end{cases}
}
\]

- **Giảm giá định kỳ:** nếu hợp đồng giảm 50.000 VND/tháng **từ 16/04 trở đi**, MRR giảm 50.000 khi hiệu lực bắt đầu.
- **Goodwill một lần:** ví dụ trừ 100.000 VND vào hóa đơn tháng 4 vì sự cố dịch vụ, **không đổi giá cam kết hàng tháng** → MRR không đổi.
- **Giảm giá kỳ đầu chỉ áp một lần:** nếu không thay quyền thu tiền kỳ tương lai, thường **không** tự làm MRR recurring giảm; cần policy nhất quán khi báo “net contracted MRR”.
- **Thuế:** không tạo subscription revenue trong phép đo này, kể cả khi invoice total cao hơn.
- **Khoản thu trước cho kỳ sau:** không cộng thêm MRR vì tài khoản đã được đếm theo hợp đồng đang hoạt động.

Nếu một hợp đồng có giá bậc thang, trả theo năm, nhiều seat, usage và coupon phức tạp, cần bổ sung quy tắc riêng (mục 30); không áp công thức quá đơn giản lên dữ liệu thật.

## 5. Tập tài khoản: 8 mở đầu kỳ, 2 mới trong tháng

Bảng dưới là **nguồn hợp đồng đầy đủ để giải bài**, mọi thay đổi ghi ngày **16/04/2027** trừ khi nêu khác:

| Account | Gói / mức MRR tại 01/04 (VND) | Sự kiện có hiệu lực 16/04 | MRR tại 30/04 (VND) |
| --- | --- | --- | ---: |
| **A01** | Basic **200.000** | Upgrade lên Pro | **500.000** |
| **A02** | Team **1.200.000** | Downgrade xuống Pro | **500.000** |
| **A03** | Pro **500.000** | Không đổi gói; có goodwill credit hóa đơn một lần | **500.000** |
| **A04** | Basic **200.000** | Chấm dứt hợp đồng, hoàn tiền phần chưa sử dụng | **0** |
| **A05** | Pro **500.000** | Không đổi gói; phát hành trùng invoice rồi đảo | **500.000** |
| **A06** | Basic **200.000** | Giữ Basic nhưng giảm định kỳ **50.000/tháng** từ 16/04 | **150.000** |
| **A07** | Pro **500.000** | Upgrade lên Team | **1.200.000** |
| **A08** | Team **1.200.000** | Không đổi; tháng 4 phát hành invoice trả trước tháng 5 | **1.200.000** |
| **A09** | Chưa đăng ký, **0** | New Pro active từ 16/04 | **500.000** |
| **A10** | Chưa đăng ký, **0** | New Basic active từ 16/04 | **200.000** |
| **Tổng** | **4.500.000** | Các thay đổi có hiệu lực | **5.250.000** |

Thêm một sự kiện **đã lên lịch nhưng chưa có hiệu lực trong tháng 4**: A05 dự kiến chuyển Pro → Basic **01/05/2027**, làm MRR từ **500.000 → 200.000** khi ngày 01/05 bắt đầu. **Sự kiện tương lai này KHÔNG được làm closing MRR ngày 30/04 thấp hơn.**

### Kiểm tổng đầu kỳ

\[
MRR_{\mathrm{opening}}
=200.000+1.200.000+500.000+200.000+
500.000+200.000+500.000+1.200.000
=\boxed{4.500.000}.
\]

A09 và A10 **chưa active** ở thời điểm đầu kỳ nên MRR bằng 0. Đừng tính logo mới vào 8 opening accounts khi tính retention.

### Kiểm tổng cuối kỳ

\[
\begin{aligned}
MRR_{\mathrm{closing}}={}&500.000+500.000+500.000+0\\
&+500.000+150.000+1.200.000+1.200.000\\
&+500.000+200.000\\
={}&\boxed{5.250.000\ \mathrm{VND/tháng}}.
\end{aligned}
\]

Closing có **9 tài khoản đang active**: 8 opening −1 churn +2 new.

## 6. Tách “chuyển gói” và “điều chỉnh billing” từ đầu vào

Các loại sự kiện cần **phân loại theo tác động**, không chỉ theo số tiền dương/âm:

| Sự kiện | Ví dụ | Thay MRR? | Tạo điều chỉnh invoice? |
| --- | --- | --- | --- |
| **Upgrade effective** | A01 Basic→Pro | **Có, +300.000** | Có thể có credit/charge pro-rata |
| **Downgrade effective** | A02 Team→Pro | **Có, −700.000** | Có thể có credit nhiều hơn charge |
| **New subscription active** | A09 Pro từ 16/04 | **Có, +500.000** | Billed nửa tháng, +250.000 |
| **Cancel effective** | A04 từ 16/04 | **Có, −200.000** | Credit phần chưa sử dụng, −100.000 |
| **Recurring discount effective** | A06 giảm định kỳ 50k | **Có, −50.000** | Credit trong April chỉ −25.000 |
| **One-off goodwill credit** | A03 tháng 4 −100k | **Không** | Có, −100.000 |
| **Invoice duplication** | A05 +500k rồi reversal −500k | **Không** | Hai dòng hóa đơn triệt tiêu nhau |
| **Tax-only correction** | A06 +20k thuế điều chỉnh | **Không** | Có, nhưng không là doanh thu thuê bao |
| **May prebill** | A08 +1.200.000 cho tháng 5 | **Không cộng thêm** | Có dòng phát hành trong tháng 4 |
| **Scheduled May contract change** | A05 Pro→Basic từ 01/05 | **Chưa** tại 30/04 | Tùy billing kỳ sau |

**Quy tắc:** chỉ sự kiện thay **contracted recurring rate hoặc subscription active state**, và **đã có hiệu lực theo effective_at**, mới thuộc movement của MRR. Sự kiện chỉ đổi **invoice_amount**, **payment status** hoặc **tax amount** không đủ điều kiện.

## 7. MRR đầu kỳ, cuối kỳ và bridge doanh thu định kỳ

Đặt các biến:

- \(B\): opening MRR của tài khoản active tại đầu kỳ.
- \(N\): new MRR của tài khoản lần đầu active trong kỳ.
- \(E\): expansion MRR từ account đang active tăng **giá recurring**.
- \(C\): contraction MRR từ account đang active giảm **giá recurring** nhưng vẫn active, ghi số dương magnitude.
- \(X\): churned MRR khi account mở đầu kỳ ngừng trả tiền và không active cuối kỳ, ghi số dương magnitude.
- \(R\): reactivation MRR của account đã từng churn trước kỳ rồi trở lại (trong ca này **0**).

Với policy **không có nhiều chu kỳ vào/ra trong tháng**, các nhóm movement không chồng lấn, ta có:

\[
\boxed{
MRR_{\mathrm{close}}=B+N+R+E-C-X.
}
\]

Áp cho ví dụ:

| Movement | Account | VND/tháng |
| --- | --- | ---: |
| **Opening MRR** | 8 tài khoản đầu kỳ | **4.500.000** |
| New MRR | A09 +500.000; A10 +200.000 | **+700.000** |
| Expansion MRR | A01 +300.000; A07 +700.000 | **+1.000.000** |
| Contraction MRR | A02 −700.000; A06 −50.000 | **−750.000** |
| Churned MRR | A04 chấm dứt −200.000 | **−200.000** |
| Reactivation MRR | Không có | **0** |
| **Closing MRR** | 9 tài khoản active | **5.250.000** |

\[
\boxed{
4.500.000+700.000+1.000.000-750.000-200.000
=5.250.000.
}
\]

Net change in MRR:

\[
\boxed{\Delta MRR=5.250.000-4.500.000=+750.000\ \mathrm{VND/tháng}}.
\]

Đây là **tăng 750.000 VND của tốc độ recurring/tháng**. Không có phép chứng minh nào nói tài khoản phải trả thêm 750.000 ngay trong tháng 4.

## 8. Tại sao gói chuyển giữa tháng làm invoice chỉ bằng một phần của ΔMRR?

Gọi \(P_{\mathrm{old}}\) là recurring price trước 16/04, \(P_{\mathrm{new}}\) sau khi hiệu lực. Giả định:

- Đổi gói đúng **00:00 ngày 16/04**.
- Gói cũ áp dụng **15 ngày**; gói mới **15 ngày**.
- Cước proration tuyến tính theo **ngày lịch**, không theo giờ hoặc billing anniversary khác.
- Giá gói cố định VND/tháng; không có tax trong dòng service.

Thì service consideration tháng 4:

\[
\boxed{
S_{\mathrm{April}}
=\frac{15}{30}P_{\mathrm{old}}
+\frac{15}{30}P_{\mathrm{new}}.
}
\]

Nếu khách đã được bill trọn tháng theo giá cũ lúc 01/04, adjustment cho phần kỳ còn lại là:

\[
\boxed{
\mathrm{CreditUnusedOld}
=-\frac{15}{30}P_{\mathrm{old}},
\qquad
\mathrm{ChargeRemainingNew}
=+\frac{15}{30}P_{\mathrm{new}}.
}
\]

\[
\boxed{
\mathrm{InvoiceProrationNet}
=\frac{15}{30}(P_{\mathrm{new}}-P_{\mathrm{old}})
=\frac12\Delta MRR.
}
\]

**Đẳng thức nửa tháng chỉ đúng trong ca này**, vì toàn bộ thay đổi có hiệu lực đúng giữa **tháng 30 ngày**, và cách tính phí được định nghĩa tương ứng. Chuyển ngày khác, tháng 28/31 ngày, timezone, subscription billing anniversary hoặc cách tính theo giây có thể cho tỷ số khác.

Ví dụ A01:

\[
-\frac{15}{30}(200.000)+\frac{15}{30}(500.000)
=-100.000+250.000=\boxed{+150.000}.
\]

Nhưng MRR:

\[
\Delta MRR_{A01}=500.000-200.000=\boxed{+300.000}.
\]

Không đổi contract delta sang proration amount bằng cách nhân thẳng vào mục expansion MRR.

## 9. Timeline ba lớp: effective_at, service_period, posted_at

~~~mermaid
flowchart TD
    A["01/04: opening recurring contracts 4,500,000 MRR"] --> B["01/04: original April invoices 4,500,000"]
    B --> C["16/04: 7 effective contract events"]
    C --> D["16/04: new recurring run-rate 5,250,000 MRR"]
    C --> E["16/04: proration on April service +375,000 net"]
    E --> F["20/04: goodwill credit A03 -100,000"]
    F --> G["Other postings: duplicate/reversal net 0, tax +20,000, May prebill +1,200,000"]
    D --> H["30/04 closing MRR 5,250,000"]
    G --> I["April net posted invoices 5,995,000 (multi-service-period)"]
    H --> J["May 01 scheduled A05 downgrade effective AFTER April cutoff"]
~~~

Sơ đồ cố ý có **hai dòng không nhập vào nhau**:

- **Contract/effective-time stream:** giá thuê bao định kỳ active thay đổi lúc 16/04 → MRR biến động.
- **Billing/posted-time stream:** invoice, credit note, duplicate/reversal, tax, prebill được phát hành theo ngày ghi sổ → tổng hóa đơn thay đổi.

Một invoice posted ngày 25/04 cho dịch vụ tháng **5** không trở thành doanh thu phục vụ trong tháng 4, và cũng không tạo “new MRR” tháng 4.

## 10. Quy tắc tính tại mốc thời gian: tránh off-by-one

Thời điểm chốt MRR tháng 4 có thể được định nghĩa bằng:

\[
\boxed{MRR_{\mathrm{AprilClose}}=
\sum_{i}MRR_i(t),\quad t\to (01/05/2027\ 00{:}00+07)^{-}.}
\]

Tức là **trạng thái ngay trước khi bắt đầu tháng 5**. Có thể chọn snapshot `2027-04-30 23:59:59.999+07` theo độ phân giải cho phép, nhưng cách khái quát an toàn là **as-of exclusive**:

- Chọn tất cả events với `effective_at < 2027-05-01 00:00+07`.
- Giữ sự kiện hợp lệ cuối cùng theo `effective_at, event_version` tại từng account/subscription.
- Event A05 **effective 01/05 00:00** phải được **loại khỏi closing April** dù đã được lập lịch và ghi vào hệ thống từ tháng 4.
- Nếu có credit note ngày 20/04 **cho dịch vụ April**, nó ảnh hưởng invoice/consideration April theo policy, **không tự thay contract state**.
- Nếu có hóa đơn tháng 5 phát hành ngày 25/04, quyết định inclusion vào **total invoice posted April** theo `posted_at`; recognition theo `service_period`.

**Không nhầm `created_at` hoặc `ingested_at` với `effective_at`** khi query hợp đồng, đặc biệt lúc có sửa lịch sử/backfill.
## 11. Tính proration từng account: bảng không thể bỏ khi reconcile

Bảng này xem mọi thay đổi có hiệu lực **16/04**. Cột **“Service tháng 4 trước goodwill”** là phần gói đã phục vụ theo giá định kỳ của từng nửa tháng, chưa tính credit một lần A03:

| Account | Old MRR (VND/tháng) | New MRR | Credit phần cũ chưa dùng | Charge phần mới | **Net adjustment ngày 16/04** | **Service April trước goodwill** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A01 | 200.000 | 500.000 | −100.000 | +250.000 | **+150.000** | **350.000** |
| A02 | 1.200.000 | 500.000 | −600.000 | +250.000 | **−350.000** | **850.000** |
| A03 | 500.000 | 500.000 | 0 | 0 | **0** | **500.000** |
| A04 | 200.000 | 0 | −100.000 | 0 | **−100.000** | **100.000** |
| A05 | 500.000 | 500.000 | 0 | 0 | **0** | **500.000** |
| A06 | 200.000 | 150.000 | −100.000 | +75.000 | **−25.000** | **175.000** |
| A07 | 500.000 | 1.200.000 | −250.000 | +600.000 | **+350.000** | **850.000** |
| A08 | 1.200.000 | 1.200.000 | 0 | 0 | **0** | **1.200.000** |
| A09 | 0 | 500.000 | 0 | +250.000 | **+250.000** | **250.000** |
| A10 | 0 | 200.000 | 0 | +100.000 | **+100.000** | **100.000** |
| **Tổng** | **4.500.000** | **5.250.000** | **−1.150.000** | **+1.525.000** | **+375.000** | **4.875.000** |

Kiểm:

\[
\boxed{-1.150.000+1.525.000=+375.000}.
\]

\[
\boxed{4.500.000+375.000=4.875.000}.
\]

**Lưu ý:** phần **credit old** của A06 ghi −100.000 rồi charge new +75.000 là cách biểu diễn *đảo phần giá cũ và tính lại mức giá có discount*; một billing engine khác có thể chỉ phát hành **một dòng credit −25.000**. Hai cách biểu diễn đều cho cùng net adjustment và cùng April consideration, nhưng **không được cộng cả hai dạng cùng lúc**.

### Trách nhiệm của người đọc bảng

- “Old MRR” của A09/A10 là **0** vì chưa active, nên **không có credit**.
- “New MRR” của A04 là **0** sau hủy, nên có **credit** nhưng không có charge gói mới.
- “Old/New MRR” của A06 khác do **recurring discount**, không do chuyển tên gói; nó vẫn là contraction.
- A03, A05, A08 không đổi MRR tháng 4 dù có thể có invoice lines riêng **ngoài bảng proration**.
- Tổng **+375.000 invoice proration** không bằng tổng MRR movement **+750.000 VND/tháng**. Chênh lệch là do **15/30 ngày**.

## 12. Đối soát một account nâng gói: A01

A01 được bill Basic cho toàn tháng **200.000** ngày 01/04. Từ 16/04:

\[
\text{Credit Basic unused}=200.000\times(-15/30)=-100.000.
\]

\[
\text{Charge Pro remaining}=500.000\times(15/30)=+250.000.
\]

\[
\text{Total invoice net April}=200.000-100.000+250.000
=\boxed{350.000}.
\]

MRR đầu tháng **200.000**, MRR cuối tháng **500.000**, expansion **+300.000**. Vì chỉ cung cấp Pro trong **15 ngày**, doanh thu dịch vụ theo policy ngày không phải full Pro **500.000** cho cả tháng, cũng không phải toàn bộ **300.000 expansion** cộng vào bill.

**Lỗi hay gặp:** phát hành 250.000 charge Pro nhưng quên credit 100.000 Basic; khoản billed April trở thành 450.000, tức khách bị tính trùng 100.000 cho 15 ngày cuối.

## 13. Đối soát hạ gói: A02

A02 được bill Team full tháng **1.200.000**. Ngày 16/04 downgrade xuống Pro:

\[
\mathrm{CreditTeamUnused}=-600.000,
\]

\[
\mathrm{ChargeProRemaining}=+250.000.
\]

\[
\mathrm{ProrationNet}=-600.000+250.000
=\boxed{-350.000}.
\]

\[
\mathrm{ServiceApril}=1.200.000-350.000
=\boxed{850.000}.
\]

Nhưng contraction MRR:

\[
500.000-1.200.000=\boxed{-700.000\ \mathrm{VND/tháng}}.
\]

**−350.000** là credit net **tháng 4**, còn **−700.000** là giảm tốc độ định kỳ full-month kể từ 16/04. Không nhân cả hai vào MRR bridge. Nếu hợp đồng không hoàn unused period mà chỉ đổi giá từ kỳ sau, invoice và timing phải theo chính sách khác; **đó là business contract khác ca đang học**.

## 14. Đơn hủy giữa kỳ: A04 và chữ “churn”

A04 đã trả trước Basic **200.000** cho tháng 4. Hợp đồng hủy có hiệu lực 16/04 và được **credit nửa tháng chưa dùng 100.000**, theo giả định bảo đảm hủy giữa kỳ và refund unused service.

\[
\mathrm{MRRChange}_{A04}=0-200.000
=\boxed{-200.000\ \mathrm{VND/tháng}}.
\]

\[
\mathrm{AprilServiceConsideration}_{A04}
=200.000-100.000=\boxed{100.000}.
\]

A04 được tính **churned logo** và **churned MRR −200.000** ở snapshot cuối tháng. **Không** gọi credit −100.000 là “churn MRR −100.000”.

Phân biệt ba biến:

1. **Cancellation requested_at:** ngày người dùng nhấn yêu cầu hủy.
2. **Contract effective_end_at:** thời điểm kết thúc quyền dùng trả phí, dùng cho MRR.
3. **Credit note posted_at:** ngày điều chỉnh hóa đơn được ghi sổ.

Nếu user yêu cầu hủy ngày 20/04 nhưng gói vẫn có hiệu lực tới **01/05**, April closing MRR **vẫn active**, trừ khi hợp đồng định nghĩa khác. *Churn thực sự* phải dựa vào **effective entitlement**, không chỉ click nút “cancel”.

## 15. Giảm giá định kỳ giữa kỳ: A06 không đổi tên gói

A06 vẫn Basic, nhưng từ 16/04 có ưu đãi **50.000 VND/tháng** kéo dài vào các kỳ tiếp theo.

\[
MRR_{\mathrm{old}}=200.000,\quad
MRR_{\mathrm{new}}=200.000-50.000=\boxed{150.000}.
\]

\[
\mathrm{ContractionMRR}_{A06}=\boxed{-50.000}.
\]

April service consideration:

\[
15/30\times200.000+15/30\times150.000
=\boxed{175.000}.
\]

Điều chỉnh invoice **−25.000** nếu đã bill full Basic 200.000.

**Không phải mọi coupon đều làm MRR giảm.** Nếu coupon chỉ giảm một hóa đơn tháng 4 **và hết hiệu lực cuối tháng 4**, chính sách MRR có thể ghi **full contracted recurring price** nếu giá kỳ sau không đổi. Trong bài, A06 được mô tả **giảm định kỳ từ 16/04 trở đi** nên bắt buộc tính contraction −50.000. Hãy nhìn **discount_scope** và **effective_end_at**, không nhìn dấu “−” trên invoice line.

## 16. Khách mới nửa tháng: A09 và A10

A09 đăng ký Pro từ 16/04, A10 đăng ký Basic từ 16/04:

| Account | Full monthly rate / New MRR | April service | Giải thích |
| --- | ---: | ---: | --- |
| **A09** | **500.000** | **250.000** | 15/30 tháng Pro |
| **A10** | **200.000** | **100.000** | 15/30 tháng Basic |
| **Tổng** | **+700.000 MRR** | **+350.000 billed/consideration tháng 4** | Hai lớp thước đo |

Cả hai đều **new logos** ở kỳ này. Đừng coi A09 “new MRR =250.000” rồi “expansion thêm 250.000 tháng sau” nếu không có thay đổi hợp đồng. Tháng đầu prorated charge không chia new MRR thành hai movement.

## 17. Goodwill credit một lần: A03 làm invoice và consideration giảm, không đổi MRR

A03 có gói Pro **500.000/tháng**, không hạ gói. Ngày 20/04 nền tảng phát hành **goodwill credit −100.000** cho **dịch vụ tháng 4**, được mô tả trong hợp đồng học tập là **giảm consideration của kỳ hiện tại**, nhưng **giá recurring/entitlement từ tháng 5 vẫn 500.000**.

Kết quả dưới policy minh họa:

| Metric A03 | Giá trị |
| --- | ---: |
| MRR ngày 01/04 | **500.000** |
| MRR ngày 30/04 | **500.000** |
| Expansion/contraction MRR | **0** |
| Invoice charge April Pro | **+500.000** |
| One-off goodwill credit April | **−100.000** |
| Net invoice April service | **400.000** |
| Net consideration được phân bổ cho dịch vụ April trong ví dụ | **400.000** |

**Hai lưu ý quan trọng:**

- Một **credit một lần** có thể giảm doanh thu được ghi nhận kỳ nào tùy **performance obligation**, lý do chiết khấu và chính sách kế toán; không tự mặc định lúc nào cũng giảm recognized revenue của cùng tháng ghi credit. Ở đây **đã quy định rõ** credit liên quan dịch vụ tháng 4.
- Nếu credit là giảm giá **lặp lại hàng tháng theo điều khoản mới**, A03 sẽ có contract rate mới và **contraction MRR**. Không phân loại chỉ theo `line_type = CREDIT`; cần `is_recurring`, service period và contract linkage.

## 18. Hóa đơn trùng và dòng đảo: A05 không phải expansion rồi contraction

A05 có Pro **500.000 MRR** và một invoice đúng ngày 01/04 **500.000**. Do lỗi hệ thống, có thêm invoice trùng **+500.000** ngày 12/04, được đảo toàn bộ bằng credit note **−500.000** ngày 23/04.

| Invoice line A05 | Service period | Amount VND | Tác động MRR |
| --- | --- | ---: | ---: |
| Invoice Pro đúng | 04/2027 | **+500.000** | Không tạo MRR movement nếu hợp đồng đã active |
| Invoice trùng do lỗi | 04/2027 | **+500.000** | **0** |
| Reversal invoice trùng | 04/2027 | **−500.000** | **0** |
| **Net April service invoiced** | | **500.000** | **MRR vẫn 500.000** |

Net extra của lỗi:

\[
+500.000-500.000=\boxed{0}.
\]

Khi phát hành invoice trùng, hệ thống có thể tạm xuất hiện **accounts receivable cao giả**; đảo sau đó sửa AR. Nếu khách đã thanh toán invoice trùng, còn phải xử lý tiền hoàn hoặc bù trừ công nợ — **cash collected không tự bằng invoice net posted**.

**Không nên “xóa không để dấu” dòng sai khỏi audit ledger.** Cần giữ `duplicate_invoice_id`, `reversal_of_id`, thời điểm correction và snapshot, để giải thích vì sao report trước ngày 23/04 khác report sau đó.

## 19. Điều chỉnh thuế chỉ ghi trên hóa đơn: A06 +20.000

Ngoài giảm giá định kỳ, A06 có một dòng **thuế điều chỉnh +20.000 VND** được ghi ngày 22/04 theo tình huống giả định. Khoản này được xem là **thuế thu hộ/phải nộp** chứ không phải revenue thuê bao trong policy bài học.

Do đó:

\[
\Delta \mathrm{InvoiceTotal}=+20.000,\quad
\Delta \mathrm{MRR}=0,\quad
\Delta \mathrm{PlatformRevenue}=0
\]

cho **riêng dòng thuế**.

Không suy một mức thuế pháp lý từ số 20.000: đây là **khoản adjustment giả định để minh họa phân loại**; thuế thực phụ thuộc dịch vụ, địa điểm, thời điểm và luật áp dụng.

A06 có April service consideration **175.000** nhưng nếu trên invoice có tax true-up **20.000**, tổng *invoice amount* liên quan A06 có thể là **195.000**. Chỉ **175.000** là service consideration trong mô hình; thuế không thuộc tử số MRR.

## 20. Lập hóa đơn sớm cho tháng sau: A08 có invoice nhưng không có MRR thứ hai

A08 Team active cả tháng 4 với **MRR 1.200.000**. Do billing cadence giả định, doanh nghiệp phát hành một hóa đơn **+1.200.000 ngày 25/04** cho **dịch vụ tháng 5/2027**, ngoài invoice dịch vụ tháng 4 **+1.200.000** đã ghi ngày 01/04.

| Dòng A08 | Posted date | Service month | Invoice VND | April MRR |
| --- | --- | --- | ---: | ---: |
| April Team | 01/04 | **04/2027** | **+1.200.000** | Đã nằm trong **1.200.000** |
| May prebill Team | 25/04 | **05/2027** | **+1.200.000** | **Không cộng thêm** |

Theo accounting policy giản lược, **May prebill** làm phát sinh **receivable/deferred revenue** tại thời điểm hóa đơn, sau đó doanh thu phục vụ tháng 5 được ghi nhận khi nghĩa vụ thực hiện theo điều kiện hợp đồng. Nếu khách trả ngay, cash tăng vào tháng 4 nhưng vẫn **không** làm April MRR thành 2.400.000.

**Không dùng tổng invoice posted tháng 4 để ước lượng active run-rate**. MRR A08 ở April close vẫn chỉ **1.200.000 VND/tháng**, bất kể thanh toán sớm mấy kỳ.

## 21. Tổng invoice posted April: bảng bridge 5.995.000 VND

Để minh họa đối soát hóa đơn, giả định tất cả các dòng dưới đây đều **được phát hành/post trong tháng 4**. Đây là **giá trị invoice net of issued credit notes**, không đồng nghĩa số tiền khách đã trả.

| Nhóm invoice lines trong tháng 04/2027 | Amount VND | Phân loại |
| --- | ---: | --- |
| Original April recurring bills của 8 accounts active từ đầu kỳ | **+4.500.000** | Service month **April** |
| Proration net ngày 16/04 (A01, A02, A04, A06, A07, A09, A10) | **+375.000** | Service month **April** |
| Goodwill one-off credit A03 | **−100.000** | Service month **April**, không thay recurring contract |
| Invoice A05 bị phát hành trùng | **+500.000** | Lỗi billing |
| Reversal của invoice A05 trùng | **−500.000** | Đảo lỗi |
| Tax-only correction A06 | **+20.000** | Tax liability, không là subscription revenue |
| Prebill A08 cho **May** | **+1.200.000** | Service month **May**, không là April service |
| **Net invoice posted trong April** | **5.995.000** | Bao gồm **nhiều kỳ và loại dòng** |

Kiểm:

\[
\begin{aligned}
\mathrm{InvoiceNetPostedApril}
={}&4.500.000+375.000-100.000\\
&+500.000-500.000+20.000+1.200.000\\
={}&\boxed{5.995.000\ \text{VND}}.
\end{aligned}
\]

**Net invoice posted April lớn hơn closing MRR April 745.000**, nhưng **chênh lệch không thể được gọi là “revenue tăng đột biến”**. Trong đó có May prebill, tax và các khác biệt thời gian giữa normalized MRR và April consumption.

Người phân tích phải xây bridge **theo service_period và line_type**, không lấy một số tổng hóa đơn và coi nó là recurring revenue.

## 22. Reconcile dịch vụ tháng 4: 4.875.000 trước goodwill, 4.775.000 sau

Bỏ các dòng không phải service month April (thuế, May prebill) và triệt tiêu invoice trùng/reversal:

\[
\begin{aligned}
\mathrm{AprilServiceGrossContractual}
&=4.500.000+375.000\\
&=\boxed{4.875.000}.
\end{aligned}
\]

**Goodwill credit A03** liên quan **dịch vụ April** được giả định làm giảm consideration kỳ hiện tại:

\[
\mathrm{AprilServiceNetConsideration}
=4.875.000-100.000
=\boxed{4.775.000\ \mathrm{VND}}.
\]

Trong mô hình ghi nhận dịch vụ **đều theo ngày** và không có performance obligation/carryover khác, **4.775.000** cũng là **revenue April được ghi nhận theo policy giả định**. Đây không phải quy tắc tổng quát rằng invoice net luôn là recognized revenue.

Đối chiếu với invoice ledger:

\[
\boxed{
5.995.000
-\underbrace{1.200.000}_{\mathrm{May\ prebill}}
-\underbrace{20.000}_{\mathrm{tax}}
=\boxed{4.775.000}.
}
\]

Dòng duplicate/reversal của A05 **net 0**. Nếu báo cáo chốt trước reversal được phát hành ngày 23/04, invoice net posted tại thời điểm đó có thể **tạm cao thêm 500.000**; cần snapshot version và đối soát những invoice được đảo sau cutoff.

## 23. Vì sao 4.875.000 service theo ngày không bằng closing MRR 5.250.000?

Mọi movement trong ca có hiệu lực **chính giữa tháng 30 ngày**. Tổng annualized monthly entitlement run-rate:

\[
MRR_{\mathrm{01{-}15/04}}=\boxed{4.500.000}.
\]

\[
MRR_{\mathrm{16{-}30/04}}=\boxed{5.250.000}.
\]

Trước goodwill, total service consideration tháng:

\[
\boxed{
\mathrm{AprilServiceGross}
=\frac{15}{30}(4.500.000)
+\frac{15}{30}(5.250.000)
=4.875.000.
}
\]

Closing MRR **5.250.000** mô tả **mức recurring run-rate tại ngày 30/04**, không phải giá trị đã phục vụ toàn tháng 4.

\[
5.250.000-4.875.000=\boxed{375.000}.
\]

Đây là mức chênh theo **timing** do một nửa tháng vẫn ở mức MRR opening 4,5 triệu. Đừng tự thêm 375.000 vào revenue April để “khớp với MRR cuối kỳ”.

Goodwill −100.000 tạo thêm một chênh với *net service consideration*:

\[
5.250.000-4.775.000=\boxed{475.000}.
\]

Trong đó **375.000 do timing của recurring contracts**, còn **100.000 do one-off credit phân bổ cho April** theo policy đã chốt.

## 24. Ba số dễ bị nhầm nhất, đặt cạnh nhau

| Chỉ số | Số VND | Định nghĩa và phạm vi |
| --- | ---: | --- |
| **Opening MRR** | **4.500.000/tháng** | Giá định kỳ active tại 01/04 |
| **Closing MRR** | **5.250.000/tháng** | Giá định kỳ active ngay trước 01/05 |
| **MRR growth trong tháng** | **+750.000/tháng** | Net of new/expansion/contraction/churn |
| **April gross service at contractual recurring prices** | **4.875.000** | Giá theo ngày của hợp đồng hiệu lực trong April |
| **April net service consideration sau goodwill một lần** | **4.775.000** | Service April trừ A03 one-off current-period credit |
| **Net invoices posted trong April** | **5.995.000** | Service April + tax + invoice May, sau đảo invoice trùng |
| **Cash collected trong April** | **Không biết từ dữ liệu đề** | Cần `payment_settled` và refund cash ledger |
| **Deferred revenue cho May prebill** | **1.200.000** | Theo policy đơn giản trước khi cung cấp dịch vụ tháng 5 |
| **Net invoice errors sau reversal** | **0** | A05 duplicate +500.000 và reversal −500.000 |

**MRR không phải số tiền khách sẽ trả cho April trong mọi trường hợp**; nó cũng không phải cash collection hay recognized revenue của tháng 4.

### Một kiểm tra nhanh về đơn vị

“MRR 5.250.000” là **VND/tháng**, còn “Invoice 5.995.000” là **VND theo các dòng đã phát hành trong một tháng**. Không trừ hai số mà không giải thích **đơn vị thời gian và scope** rồi gắn nhãn phần chênh là churn, ARPU hay doanh thu bất thường.
## 25. Bridge hai chiều: hợp đồng MRR và hóa đơn phải được giải thích riêng

Không cần ép **closing MRR = invoice posted**, nhưng cần giải thích đầy đủ từng số:

**Luồng A — contracted recurring run-rate**

\[
\begin{aligned}
\mathrm{OpeningMRR} &=4.500.000,\\
\mathrm{New} &=+700.000,\\
\mathrm{Expansion} &=+1.000.000,\\
\mathrm{Contraction} &=-750.000,\\
\mathrm{Churn} &=-200.000,\\
\mathrm{ClosingMRR} &=\boxed{5.250.000}.
\end{aligned}
\]

**Luồng B — invoicing và service period**

\[
\begin{aligned}
\mathrm{OriginalAprilBills} &=4.500.000,\\
\mathrm{NetProrationApril} &=+375.000,\\
\mathrm{OneOffCreditApril} &=-100.000,\\
\mathrm{DuplicateAndReversal} &=0,\\
\mathrm{TaxOnlyAdjustment} &=+20.000,\\
\mathrm{MayPrebill} &=+1.200.000,\\
\mathrm{NetPostedAprilInvoices} &=\boxed{5.995.000}.
\end{aligned}
\]

**Luồng C — giả định dịch vụ phục vụ trong April**

\[
\mathrm{AprilServiceNet}
=4.500.000+375.000-100.000
=\boxed{4.775.000}.
\]

Luồng A dựa **entitlement/rate tại thời điểm**. Luồng B dựa **hóa đơn/credit note đã ghi**. Luồng C dựa **dịch vụ được cung cấp cho một kỳ và điều chỉnh consideration thuộc chính kỳ đó**. Những luồng này có thể giao nhau về nguồn dữ liệu nhưng **không dùng chung quy tắc thời gian**.

## 26. NRR và GRR: dùng cohort đầu kỳ, không cho new MRR vào retention

Để đo giữ chân doanh thu, lấy **8 tài khoản active ở opening** với MRR gốc **4,5 triệu**. A09 và A10 mới trong kỳ nên **không** tính vào NRR/GRR của opening cohort.

### Net Revenue Retention — NRR

Theo policy bài học:

\[
\mathrm{NRR}
=\frac{
B+E-C-X
}{B}.
\]

\[
\mathrm{NRR}
=\frac{4.500.000+1.000.000-750.000-200.000}
{4.500.000}
=\frac{4.550.000}{4.500.000}
\approx\boxed{101,11\%}.
\]

NRR có thể **trên 100%** dù có một tài khoản churn và một tài khoản downgrade, vì expansion trên những tài khoản giữ lại đủ bù contraction/churn.

### Gross Revenue Retention — GRR

GRR loại expansion, chỉ đo phần opening MRR **còn giữ sau contraction và churn**:

\[
\mathrm{GRR}
=\frac{B-C-X}{B}.
\]

\[
\mathrm{GRR}
=\frac{4.500.000-750.000-200.000}{4.500.000}
=\frac{3.550.000}{4.500.000}
\approx\boxed{78,89\%}.
\]

Đây là GRR theo **định nghĩa giảm recurring price và churn trong tháng**. Trong dữ liệu thật, multi-subscription, temporary pauses hoặc discount và refund có thể đòi hỏi policy khác nhưng **không được sửa định nghĩa giữa các kỳ**.

### Bài kiểm tra giải thích NRR

- **MRR đầu kỳ:** 4,5 triệu.
- **MRR của 8 opening accounts còn ở cuối kỳ:** 4,55 triệu (không có A09, A10).
- **MRR 2 new accounts:** 0,7 triệu.
- **Closing MRR:** \(4,55+0,7=\boxed{5,25}\) triệu.

Không tính \((5,25/4,5)=116,67\%\) rồi gọi là NRR; đó là **tỷ lệ tăng tổng MRR**, đã gồm khách mới.

## 27. Logo churn, net logo growth và ARPA: mẫu số tài khoản khác MRR

| KPI | Công thức | Kết quả |
| --- | --- | ---: |
| **Opening paid logos** | A01–A08 active | **8** |
| **New paid logos** | A09, A10 | **2** |
| **Churned paid logos** | A04 | **1** |
| **Closing paid logos** | \(8+2-1\) | **9** |
| **Gross logo churn rate** | \(1/8\) | **12,50%** |
| **Logo retention rate** | \(7/8\) | **87,50%** |
| **Net logo growth** | \((9-8)/8\) | **+12,50%** |
| **Opening ARPA** | \(4.500.000/8\) | **562.500 VND/active account/tháng** |
| **Closing ARPA** | \(5.250.000/9\) | **583.333,33 VND/active account/tháng** |
| **Net MRR growth** | \(750.000/4.500.000\) | **+16,67%** |

**Tài khoản A04 trả một phần tiền tháng 4 không làm nó trở thành logo active ở April close.** Logo status theo **entitlement hiệu lực tại cutoff**.

**ARPA không phải invoice average.** A09/A10 trả nửa tháng nhưng ở April close có recurring full-month contract price; ARPA closing lấy MRR closing/closing active paid accounts. Nếu muốn billed revenue/paid account trong tháng, phải định nghĩa riêng.

### Trường hợp có nhiều subscription trên một account

Nếu một account trả tiền cho nhiều workspace hoặc nhiều subscription:

- **MRR** thường tổng recurring components đủ điều kiện theo subscription line item;
- **Paid logos** thường đếm unique customer/account theo contract của KPI;
- không gộp invoice lines thành nhiều logos;
- cần quy tắc hủy một subscription nhưng còn subscription khác: **contraction** ở account-level, không nhất thiết **logo churn**.

Trong ca này quy tắc một account–một subscription giúp bài tập tính đơn giản.

## 28. Annualized run-rate không phải số hóa đơn 12 tháng

Có thể biểu diễn tốc độ doanh thu định kỳ tại April close:

\[
\boxed{\mathrm{ARR}_{runrate}=12\times MRR_{\mathrm{close}}
=12\times5.250.000
=63.000.000\ \mathrm{VND/năm}}.
\]

**ARR run-rate 63 triệu không đồng nghĩa revenue thực tế của 12 tháng tới chắc chắn 63 triệu.** Trong thực tế, tháng 5 có thể xuất hiện:

- A05 **downgrade đã lên lịch** từ Pro 500.000 xuống Basic 200.000;
- cancellations/expansions/new accounts khác;
- coupon hết hạn, tỷ giá và usage biến động;
- thay đổi giá hoặc phí theo hợp đồng;
- công nợ quá hạn, sửa hóa đơn hoặc refund.

Tương tự, nhân **April net service 4.775.000 × 12** không phải ARR chuẩn, vì nó bao gồm **phần thời gian chưa đầy của account mới, đổi gói ngày 16 và credit một lần**. Cần tách **contracted run-rate** khỏi **period financial performance**.

## 29. Đã lên lịch, đã ký và đã có hiệu lực là ba trạng thái khác nhau

A05 dự kiến hạ Pro→Basic từ **01/05/2027**:

| Ngày | Thông tin đã biết | MRR A05 được ghi tại thời điểm |
| --- | --- | ---: |
| **20/04** | Request downgrade cho 01/05 | **500.000** |
| **30/04, ngay trước 01/05** | Downgrade có lịch nhưng chưa effective | **500.000** |
| **01/05 từ 00:00+07**, nếu có hiệu lực như dự kiến | Basic thay Pro | **200.000** |

Tác động dự kiến **−300.000 MRR** thuộc **tháng 5**, không được ghi vào contraction April. Nếu một dashboard muốn báo **committed future contraction**, hãy lập **metric riêng** có nhãn scheduled/committed, không trộn vào realized closing MRR.

Một bản hợp đồng có thể có:

- `request_at`: khi user yêu cầu.
- `approved_at`: khi được duyệt.
- `effective_at`: khi entitlement/giá thay đổi.
- `billing_posted_at`: khi invoice/credit được ghi.
- `ingested_at`: khi data warehouse nhìn thấy.
- `cancelled_at` hoặc `superseded_at`: khi yêu cầu bị hủy/thay thế.

**Đừng dùng `posted_at` của invoice A05 duplicate/reversal để suy hợp đồng đã nâng rồi hạ trong tháng 4.** Không có sự kiện gói nào như vậy.

## 30. Có subscription trả năm, usage hoặc seat thì mở rộng định nghĩa như thế nào?

Ca 10 account dùng giá **monthly flat** để làm rõ nguyên lý. Dữ liệu thuê bao thực có thể phức tạp hơn:

| Tình huống | Nguyên tắc đo MRR đề xuất | Rủi ro sai |
| --- | --- | --- |
| **Annual prepaid contract** | Lấy **giá trị recurring đủ điều kiện / 12 tháng** nếu hợp đồng có mức cam kết theo năm và policy chấp nhận | Coi toàn bộ invoice trả trước là MRR tháng xuất hóa đơn |
| **Annual commitment trả từng đợt** | Chuẩn hóa committed recurring consideration về tháng, độc lập cadence thu tiền | MRR nhảy theo lần thu |
| **Seat-based pricing** | Tổng recurring seat fee có hiệu lực theo seat count × giá, sau recurring discounts | Coi mỗi thay đổi seat là new customer |
| **Usage-based ngoài cam kết** | Thường theo dõi usage revenue riêng, hoặc chỉ đưa **minimum committed** vào MRR theo policy | Gộp usage spikes vào recurring run-rate |
| **Temporary coupon** | Xác định discount chỉ một lần hay làm thay đổi recurring price trong thời gian hiệu lực | Chỉ nhìn invoice amount và tự suy churn |
| **Free trial** | Paid MRR thường 0 trước paid conversion theo policy | Coi trial activation là new paid MRR |
| **Pause/freeze** | Quy tắc MRR 0 hay recurring giảm tùy quyền dùng/billing contract; ghi riêng pause | Coi tất cả pause là permanent churn |
| **Add-on recurring** | Cộng recurring add-on đang effective vào subscription MRR | Bỏ add-on hoặc đếm gấp đôi |
| **Tax/security deposit** | Loại khỏi recurring revenue KPI | Đếm tiền thu hộ/thuế như MRR |
| **Foreign-currency contract** | Chốt currency conversion/constant-currency policy và version FX | Nhầm FX gain thành expansion MRR |

**Không áp một tiêu chuẩn kinh doanh duy nhất cho mọi công ty.** MRR phụ thuộc phạm vi sản phẩm và hợp đồng; quan trọng là **một policy nhất quán, có công bố** để so qua thời gian.

### Ví dụ riêng về annual prepaid (không cộng vào ca A01–A10)

Một subscription năm **12.000.000 VND** trả một lần, không có discount hoặc usage:

- MRR chuẩn hóa giả định **1.000.000 VND/tháng** khi effective.
- Invoice có thể **12.000.000 VND** vào ngày bắt đầu.
- Cash collected chỉ có khi thực tế thanh toán.
- Deferred revenue/recognized revenue theo obligation và chính sách ghi nhận.
- Không coi invoice 12 triệu là **12 triệu MRR**, và **không cộng** tài khoản này vào tổng ca 10 tài khoản.

## 31. Thời gian sự kiện và tính lặp lại báo cáo: cần hai loại snapshot

Có **hai câu hỏi as-of khác nhau**:

1. **Contract state as-of effective time:** Hợp đồng nào có hiệu lực tại 30/04?
2. **Information available as-of knowledge time:** Tại thời điểm report được chạy, hệ thống **đã nhận được** những event nào?

Ví dụ A06 được đổi recurring discount từ 16/04 nhưng event chỉ đến warehouse **02/05**. Khi chạy báo cáo sáng 01/05, có thể A06 vẫn được đọc là **200.000** thay vì **150.000**. Sau backfill sáng 03/05, closing April MRR đúng thành **150.000** và tổng 5,25 triệu.

Đây là vấn đề **bitemporal**:

- `effective_at` biểu thị **khi hợp đồng thật thay đổi**.
- `recorded_at`/`ingested_at` biểu thị **khi hệ thống biết**.
- `superseded_by`/`event_version` phân biệt sửa dữ liệu với sự kiện kinh tế mới.

Để truy vết, báo cáo cần lưu:

`report_month, business_as_of, data_as_of, metric_definition_version, pipeline_version, source_snapshot_id`.

Một báo cáo MRR đã publish tháng 4 không nên **âm thầm đổi** khi dữ liệu đến muộn; lập **restatement bridge** giữa bản cũ và mới.

### Hai loại thay đổi sau khi chốt tháng

- **Real business change effective ở tháng 5:** A05 downgrade 01/05 → thuộc May MRR, không sửa April.
- **Correction ghi tháng 5 nhưng effective từ tháng 4:** A06 discount 16/04 đến muộn → phải **restatement April** với version và nguyên nhân, không coi là contraction mới của May nếu event thật hiệu lực tháng 4.

Điều này giúp tránh **đếm hai lần** movement khi nhận dữ liệu muộn.

## 32. Data model đề xuất: hợp đồng, sự kiện và invoice lines có khóa khác nhau

| Bảng minh họa | Grain/key | Trường tối thiểu |
| --- | --- | --- |
| `subscription_contracts` | `subscription_id` | `account_id`, `plan_id`, `currency`, `billing_term`, `status`, `created_at` |
| `subscription_change_events` | `event_id` (một event logic) | `subscription_id`, `account_id`, `event_type`, `effective_at`, `recorded_at`, `prior_mrr`, `new_mrr`, `version` |
| `recurring_discount_terms` | `discount_term_id` | `subscription_id`, `amount`, `effective_start`, `effective_end`, `is_recurring` |
| `invoice_headers` | `invoice_id` | `account_id`, `posted_at`, `currency`, `status`, `voided_at` |
| `invoice_line_items` | `invoice_line_id` | `invoice_id`, `account_id`, `service_month`, `line_type`, `amount_vnd`, `reversal_of_line_id` |
| `payment_settlements` | `settlement_id` | `invoice_id`, `paid_amount`, `settled_at`, `refund_settled_at` |
| `mrr_daily_snapshot` | `date × subscription_id × source_version` | `effective_rate`, `status`, `policy_version`, `is_provisional` |
| `monthly_invoice_reconciliation` | `report_month × service_month × line_type × version` | `amount_vnd`, `posted_at` window, `tax_flag`, `source_count` |

**Quy tắc uniqueness:**

- `event_id` không được nhân do retries/backfill.
- `invoice_line_id` chỉ một dòng kinh tế trong sổ tại mỗi snapshot; reversal là dòng **riêng** có `reversal_of_line_id`.
- `account_id` có thể nhiều invoices, payments và events; không join tất cả rồi **SUM tiền và MRR** trên kết quả nhiều–nhiều.
- Đưa invoice lines về `account × service_month × line_type`, và contract state về `account × effective_period`, rồi **reconcile ở mức tổng** bằng key/cutoff rõ.

### Hai “nguồn sự thật” với hai câu hỏi

- **Contract/subscription service:** nguồn chính cho **giá định kỳ hiệu lực, active status, entitlement** → MRR.
- **Billing/finance ledger:** nguồn chính cho **invoice, credit note, tax, settlement, deferred and recognized revenue** theo policy → invoices/period revenue.

Nếu cần thống nhất số, so **các bridge được định nghĩa**, không sửa một nguồn cho trùng số của nguồn kia.

## 33. Lỗi join phổ biến: một account có nhiều events và nhiều invoice lines

A01 có:

- Một initial subscription row.
- Một effective upgrade event.
- Hai adjustment lines (`credit -100.000`, `charge +250.000`).

Nếu join subscription × events × invoice lines mà **không định nghĩa grain**, một mức MRR có thể bị **đếm hai lần** trong `SUM(mrr_vnd)`. Tương tự, một invoice line có thể bị nhân bởi nhiều historical events.

`COUNT(DISTINCT account_id)` chỉ bảo vệ đếm account; **không sửa** tổng amount bị nhân. Tốt nhất:

1. Deduplicate event history theo event ID/version.
2. Xây **một row/account cho opening và closing MRR** ở đúng `effective_as_of`.
3. Aggregate invoice lines **độc lập** theo posted-period, service-month và line type.
4. Kiểm `COUNT(*)=COUNT(DISTINCT account_id)` trên snapshot MRR của một-account-một-subscription trong ca.
5. Reconcile **total** sau khi đã aggregate, không join raw payment/refund lines vào từng subscription state.

**Với multi-subscription customer trong dữ liệu thật**, grain MRR đúng có thể là **subscription line** rồi mới group về account; không gò ép one-row/account nếu doanh nghiệp có hơn một subscription active/account.

## 34. Các trường hợp cần xử lý riêng trước khi báo cáo MRR

| Tình huống | Nguy cơ | Xử lý |
| --- | --- | --- |
| **Scheduled downgrade chưa effective** | Churn/contraction sớm | Chỉ tính từ effective_at |
| **Cancel requested nhưng còn quyền đến cuối kỳ** | Logo churn sớm | Dùng entitlement_end và contract policy |
| **Recurring discount hết hạn** | Expansion xuất hiện dù không đổi tên plan | Chốt policy, event `DISCOUNT_EXPIRED` |
| **One-off discount** | Contraction ảo | Phân loại non-recurring adjustment |
| **Invoice trùng rồi reverse** | Expansion/churn ảo | Không sinh MRR event, đối soát reversal link |
| **Tax-only line** | MRR bị phóng đại | Loại khỏi recurring |
| **Invoice trước kỳ** | MRR tăng giả trong tháng phát hành | Gắn service_month, deferred policy |
| **Payment failed/dunning** | Churn giả trước khi entitlement hết | Phân biệt collectability và active entitlement |
| **Payment/refund trong kỳ khác** | Cash và revenue bị đồng nhất | Nhãn posted/settled/service/effective dates |
| **Partial credits vì lỗi dịch vụ** | Revenue/MRR phân loại sai | Liên kết credit với kỳ và type |
| **Currency FX** | MRR thay đổi do tỷ giá | Có constant-currency reconciliation |
| **Switch plan nhiều lần trong tháng** | Sum gross movement sai/đếm nhiều | Policy chronological movements và month-end net change |
| **Pause và reactivation** | New vs reactivation vs churn nhầm | State machine và lookback policy |
| **Backdated events** | MRR tháng cũ đổi sau close | Version và restatement |
| **Seat/usage** | Variable amount gây MRR nhiễu | Committed recurring vs metered usage tách riêng |

**Không gắn nhãn “churned MRR” chỉ vì invoice âm**. Churn là **sự kiện quyền thuê bao/contract**; credit note không tự chứng minh subscription bị chấm dứt.
## 35. Python/pandas: dựng 10 tài khoản và MRR snapshot từ trạng thái hợp đồng

Mã sau **tự chứa**, cần Python 3 và pandas; **không** đọc dữ liệu thật. Số liệu hợp đồng là bộ 10 account được định nghĩa ở mục 5.

~~~python
import pandas as pd
import numpy as np

PLAN_RATES = {
    "Basic": 200_000,
    "Pro": 500_000,
    "Team": 1_200_000,
}

# Opening recurring rate tại 01/04, bao gồm 2 accounts chưa active có MRR=0.
opening = {
    "A01": 200_000,
    "A02": 1_200_000,
    "A03": 500_000,
    "A04": 200_000,
    "A05": 500_000,
    "A06": 200_000,
    "A07": 500_000,
    "A08": 1_200_000,
    "A09": 0,
    "A10": 0,
}

# Những sự kiện có effective_at đúng 16/04.
# value là net recurring rate SAU khi change; không chứa one-off credits.
april_effective_events = [
    ("A01", "EXPANSION", 500_000),
    ("A02", "CONTRACTION", 500_000),
    ("A04", "CHURN", 0),
    ("A06", "CONTRACTION_RECURRING_DISCOUNT", 150_000),
    ("A07", "EXPANSION", 1_200_000),
    ("A09", "NEW", 500_000),
    ("A10", "NEW", 200_000),
]
future_events_not_april = [
    ("A05", "CONTRACTION_SCHEDULED", 200_000, "2027-05-01T00:00:00+07:00")
]

closing = opening.copy()
records = []
for account_id, kind, new_rate in april_effective_events:
    old_rate = closing[account_id]
    delta = new_rate - old_rate
    records.append({
        "account_id": account_id,
        "movement_type": kind,
        "before_mrr_vnd": old_rate,
        "after_mrr_vnd": new_rate,
        "delta_mrr_vnd": delta,
        "effective_at": "2027-04-16T00:00:00+07:00",
    })
    closing[account_id] = new_rate

m = pd.DataFrame(records)
assert len(opening) == 10
assert len(m) == 7
assert m["account_id"].is_unique
assert sum(opening.values()) == 4_500_000
assert sum(closing.values()) == 5_250_000
assert sum(v > 0 for v in opening.values()) == 8
assert sum(v > 0 for v in closing.values()) == 9
assert m["delta_mrr_vnd"].sum() == 750_000

# Positive/negative movement buckets are computed from contracts,
# never from invoice credits/charges.
bucket = {
    "new_mrr": int(m.loc[m["movement_type"].eq("NEW"),
                         "delta_mrr_vnd"].sum()),
    "expansion_mrr": int(m.loc[m["movement_type"].eq("EXPANSION"),
                               "delta_mrr_vnd"].sum()),
    "contraction_mrr_magnitude": int(-m.loc[
        m["movement_type"].str.startswith("CONTRACTION"),
        "delta_mrr_vnd"
    ].sum()),
    "churn_mrr_magnitude": int(-m.loc[
        m["movement_type"].eq("CHURN"),
        "delta_mrr_vnd"
    ].sum()),
}
assert bucket == {
    "new_mrr": 700_000,
    "expansion_mrr": 1_000_000,
    "contraction_mrr_magnitude": 750_000,
    "churn_mrr_magnitude": 200_000,
}
assert (
    4_500_000 + bucket["new_mrr"] + bucket["expansion_mrr"]
    - bucket["contraction_mrr_magnitude"]
    - bucket["churn_mrr_magnitude"]
) == 5_250_000

# Event effective 01/05 của A05 KHÔNG được áp vào closing 30/04.
assert closing["A05"] == 500_000
print("Closing rates VND/month:")
print(pd.Series(closing, name="closing_mrr_vnd"))
print("MRR movement buckets:", bucket)
~~~

**Chú ý:** `opening` đưa A09 và A10 với rate 0 để code dễ so sánh; khi triển khai thật, hai account đó có thể chưa có record opening. Query cần **FULL OUTER JOIN** opening/closing states, hoặc tạo frame hợp lệ rồi `COALESCE(mrr,0)`; không được mất account mới vì chỉ `INNER JOIN`.

## 36. Python: tự dựng invoice line ledger và đối soát 5.995.000

Bên dưới tạo **các dòng invoice độc lập với movement buckets**. Giả định tháng 4 được bill đầu tháng cho 8 account đã active, và mọi thay đổi effective ngày 16/04 được tính nửa tháng.

~~~python
lines = []

def add_invoice_line(account_id, kind, service_month, amount_vnd,
                     posted_date, note=""):
    lines.append({
        "account_id": account_id,
        "line_type": kind,
        "service_month": service_month,
        "amount_vnd": int(amount_vnd),
        "posted_date": posted_date,
        "note": note,
    })

# 01/04: bill toàn tháng cho 8 active opening accounts.
for account_id, old_monthly_rate in opening.items():
    if old_monthly_rate > 0:
        add_invoice_line(
            account_id, "APR_ORIGINAL_SERVICE", "2027-04",
            old_monthly_rate, "2027-04-01"
        )

# 16/04: old 15 days used, remaining 15/30 days re-priced.
for account_id, kind, new_rate in april_effective_events:
    old_rate = opening[account_id]
    if old_rate > 0:
        add_invoice_line(
            account_id, "APR_UNUSED_OLD_CREDIT", "2027-04",
            -(old_rate // 2), "2027-04-16", kind
        )
    if new_rate > 0:
        add_invoice_line(
            account_id, "APR_NEW_REMAINING_CHARGE", "2027-04",
            new_rate // 2, "2027-04-16", kind
        )

# Các adjustments KHÔNG đổi recurring contract rate.
add_invoice_line(
    "A03", "GOODWILL_ONE_OFF", "2027-04",
    -100_000, "2027-04-20", "Credit current April service"
)
add_invoice_line(
    "A05", "DUPLICATE_BILLING_ERROR", "2027-04",
    +500_000, "2027-04-12", "Accidental extra invoice"
)
add_invoice_line(
    "A05", "DUPLICATE_REVERSAL", "2027-04",
    -500_000, "2027-04-23", "Reverse erroneous invoice"
)
add_invoice_line(
    "A06", "TAX_ONLY_CORRECTION", None,
    +20_000, "2027-04-22", "Not subscription revenue"
)
add_invoice_line(
    "A08", "MAY_PREBILL", "2027-05",
    +1_200_000, "2027-04-25", "Service to be delivered in May"
)

inv = pd.DataFrame(lines)
assert inv["account_id"].isin(opening.keys()).all()
assert (inv["posted_date"].str[:7] == "2027-04").all()

def sum_kind(kinds):
    return int(inv.loc[inv["line_type"].isin(kinds),
                       "amount_vnd"].sum())

apr_original = sum_kind(["APR_ORIGINAL_SERVICE"])
apr_credit = sum_kind(["APR_UNUSED_OLD_CREDIT"])
apr_recharge = sum_kind(["APR_NEW_REMAINING_CHARGE"])
apr_proration = apr_credit + apr_recharge
goodwill = sum_kind(["GOODWILL_ONE_OFF"])
duplicate_net = sum_kind(["DUPLICATE_BILLING_ERROR",
                          "DUPLICATE_REVERSAL"])
tax = sum_kind(["TAX_ONLY_CORRECTION"])
may_prebill = sum_kind(["MAY_PREBILL"])

assert apr_original == 4_500_000
assert apr_credit == -1_150_000
assert apr_recharge == 1_525_000
assert apr_proration == 375_000
assert goodwill == -100_000
assert duplicate_net == 0
assert tax == 20_000
assert may_prebill == 1_200_000

apr_gross_service = apr_original + apr_proration
apr_net_service = apr_gross_service + goodwill + duplicate_net
posted_invoice_total = int(inv["amount_vnd"].sum())

assert apr_gross_service == 4_875_000
assert apr_net_service == 4_775_000
assert posted_invoice_total == 5_995_000
assert posted_invoice_total - tax - may_prebill == apr_net_service

# Net invoice per service month/type; no raw join with contract changes.
print(inv.sort_values(["posted_date", "account_id", "line_type"]))
print("April recurring service before goodwill:", apr_gross_service)
print("April net service consideration:", apr_net_service)
print("Invoice posted total (incl. tax and May):", posted_invoice_total)
~~~

### Kiểm độc lập theo account

~~~python
april_lines = inv.loc[
    inv["service_month"].eq("2027-04")
    & ~inv["line_type"].eq("GOODWILL_ONE_OFF")
]
april_before_goodwill_by_account = april_lines.groupby(
    "account_id"
)["amount_vnd"].sum()

expected_april_pre_goodwill = {
    "A01": 350_000,
    "A02": 850_000,
    "A03": 500_000,
    "A04": 100_000,
    "A05": 500_000,
    "A06": 175_000,
    "A07": 850_000,
    "A08": 1_200_000,
    "A09": 250_000,
    "A10": 100_000,
}
assert april_before_goodwill_by_account.to_dict() == (
    expected_april_pre_goodwill
)
assert apr_gross_service == (
    (sum(opening.values()) + sum(closing.values())) // 2
)
print("Per-account April proration reconciliation: PASS")
~~~

Điểm cần nhận ra: A05 có duplicate invoice line và reversal line, nhưng **tổng theo account vẫn 500.000**; A03 goodwill được loại khỏi phép kiểm **trước goodwill**, rồi mới trừ riêng khi tính net consideration. Hai nguồn **contract rates** và **invoice ledger** đều đối soát, không lấy invoice line để dựng lại plan history.

## 37. Python: NRR, GRR, ARPA và đúng cohort

Chạy tiếp từ `opening`, `closing` và `bucket`:

~~~python
opening_active_accounts = [
    a for a, rate in opening.items() if rate > 0
]
closing_active_accounts = [
    a for a, rate in closing.items() if rate > 0
]
opening_mrr = sum(opening.values())
closing_mrr = sum(closing.values())

opening_cohort_closing_mrr = sum(
    closing[a] for a in opening_active_accounts
)
new_mrr = bucket["new_mrr"]

assert opening_cohort_closing_mrr == 4_550_000
assert closing_mrr == opening_cohort_closing_mrr + new_mrr

nrr = opening_cohort_closing_mrr / opening_mrr
grr = (
    opening_mrr - bucket["contraction_mrr_magnitude"]
    - bucket["churn_mrr_magnitude"]
) / opening_mrr
logo_churn = sum(
    closing[a] == 0 for a in opening_active_accounts
) / len(opening_active_accounts)

opening_arpa = opening_mrr / len(opening_active_accounts)
closing_arpa = closing_mrr / len(closing_active_accounts)
net_mrr_growth = (closing_mrr - opening_mrr) / opening_mrr
arr_run_rate = 12 * closing_mrr

assert np.isclose(nrr, 4.55/4.5)
assert np.isclose(grr, 3.55/4.5)
assert np.isclose(logo_churn, 1/8)
assert np.isclose(opening_arpa, 562_500)
assert np.isclose(closing_arpa, 5_250_000/9)
assert np.isclose(net_mrr_growth, 750_000/4_500_000)
assert arr_run_rate == 63_000_000

print({
    "NRR": round(nrr, 6),
    "GRR": round(grr, 6),
    "logo_churn_rate": round(logo_churn, 6),
    "opening_ARPA": opening_arpa,
    "closing_ARPA": closing_arpa,
    "net_MRR_growth": net_mrr_growth,
    "ARR_run_rate": arr_run_rate,
})
~~~

**Lưu ý về bất định:** các kết quả từ bộ 10 account **là phép tính chính xác theo dữ kiện hư cấu**, không ước lượng variance hay CI cho một tổng thể khách hàng. Nếu dùng để phân tích retention thực tế, hãy tính segment/cohort, maturity, sample size và sai số phù hợp trước khi đề xuất chính sách.

## 38. R (base R): kiểm độc lập MRR movement và invoice bridge

Ví dụ base R tự chứa, không cần tệp ngoài:

~~~r
account <- sprintf("A%02d", 1:10)
opening <- c(
  200000, 1200000, 500000, 200000, 500000,
  200000, 500000, 1200000, 0, 0
)
closing <- c(
  500000, 500000, 500000, 0, 500000,
  150000, 1200000, 1200000, 500000, 200000
)
stopifnot(
  length(opening) == 10L,
  length(closing) == 10L,
  sum(opening) == 4500000,
  sum(closing) == 5250000,
  sum(opening > 0) == 8L,
  sum(closing > 0) == 9L
)

delta <- closing - opening
movement <- ifelse(
  opening == 0 & closing > 0, "new",
  ifelse(
    opening > 0 & closing == 0, "churn",
    ifelse(delta > 0, "expansion",
           ifelse(delta < 0, "contraction", "no_change"))
  )
)
d <- data.frame(
  account, opening, closing, delta, movement,
  stringsAsFactors = FALSE
)

new_mrr <- sum(delta[movement == "new"])
expansion_mrr <- sum(delta[movement == "expansion"])
contraction_mrr <- -sum(delta[movement == "contraction"])
churn_mrr <- -sum(delta[movement == "churn"])

stopifnot(
  new_mrr == 700000,
  expansion_mrr == 1000000,
  contraction_mrr == 750000,
  churn_mrr == 200000,
  sum(opening) + new_mrr + expansion_mrr -
      contraction_mrr - churn_mrr == sum(closing)
)

# Every April event is effective at day 16 of a 30-day month.
proration_net <- sum((closing - opening) / 2)
april_gross_service <- sum(opening) + proration_net
goodwill_credit <- -100000
tax_adjustment <- 20000
duplicate_error <- 500000
duplicate_reversal <- -500000
may_prebill <- 1200000

april_net_service <- april_gross_service + goodwill_credit
invoice_posted_total <- (
  april_net_service + tax_adjustment
  + duplicate_error + duplicate_reversal + may_prebill
)

stopifnot(
  proration_net == 375000,
  april_gross_service == 4875000,
  april_net_service == 4775000,
  invoice_posted_total == 5995000
)

nrr <- sum(closing[opening > 0]) / sum(opening)
grr <- (sum(opening) - contraction_mrr - churn_mrr)/sum(opening)
arpa_open <- sum(opening)/sum(opening > 0)
arpa_close <- sum(closing)/sum(closing > 0)
arr_run_rate <- sum(closing)*12

stopifnot(
  isTRUE(all.equal(nrr, 4.55/4.5)),
  isTRUE(all.equal(grr, 3.55/4.5)),
  arpa_open == 562500,
  isTRUE(all.equal(arpa_close, 5250000/9)),
  arr_run_rate == 63000000
)
print(d)
cat("Opening / closing MRR:", sum(opening), sum(closing), "\n")
cat("April gross / net service:", april_gross_service,
    april_net_service, "\n")
cat("Net invoice posted:", invoice_posted_total, "\n")
cat("NRR / GRR:", nrr, grr, "\n")
~~~

**Trong R code**, `proration_net = (closing-opening)/2` chỉ đúng vì mọi economic movement của ca cùng hiệu lực giữa tháng. Nếu A01 đổi 05/04 còn A02 đổi 28/04, cần tính `days_remaining / days_in_period` **riêng từng sự kiện**, không dùng hệ số 1/2 hàng loạt.
## 39. PostgreSQL: tạo opening/closing MRR từ event hiệu lực

Để chuyển logic vào dữ liệu thật, giả sử hệ thống có **hai bảng minh họa**, không khẳng định chúng tồn tại:

- `canonical_subscription_rate_events(event_id, account_id, subscription_id, effective_at, recorded_at, event_version, net_monthly_rate_vnd, is_current_record)`: các mốc **giá recurring sau discount** và quyền thuê bao, `net_monthly_rate_vnd=0` khi cancel effective; mỗi event logic đã khử trùng, có initial activation từ trước April khi phù hợp.
- `canonical_invoice_lines(snapshot_id, invoice_line_id, account_id, posted_at, service_month, line_type, amount_vnd, reversal_of_line_id)`: **một dòng/line ID** đã được post, giữ cả correction/reversal; `service_month` có thể NULL cho tax-only line.

Đối với một business snapshot, `is_current_record` nghĩa là **bản ghi hiện hành của từng event** sau khi hợp nhất sửa lỗi cùng `event_id`; không phải subscription hiện đang active. Trước query, phải có unique constraint `event_id × version` và policy canonicalization nhất quán.

~~~sql
WITH params AS (
    SELECT
      TIMESTAMPTZ '2027-04-01 00:00:00+07' AS april_start,
      TIMESTAMPTZ '2027-05-01 00:00:00+07' AS may_start,
      TIMESTAMPTZ '2027-05-03 00:00:00+07' AS data_as_of
),
events AS (
    SELECT
        e.account_id,
        e.subscription_id,
        e.event_id,
        e.effective_at,
        e.recorded_at,
        e.event_version,
        e.net_monthly_rate_vnd
    FROM canonical_subscription_rate_events AS e
    CROSS JOIN params AS p
    WHERE e.is_current_record = TRUE
      AND e.recorded_at < p.data_as_of
      AND e.net_monthly_rate_vnd >= 0
),
opening_rate AS (
    SELECT DISTINCT ON (e.account_id)
        e.account_id,
        e.net_monthly_rate_vnd AS opening_mrr_vnd
    FROM events AS e
    CROSS JOIN params AS p
    WHERE e.effective_at < p.april_start
    ORDER BY
      e.account_id,
      e.effective_at DESC,
      e.event_version DESC,
      e.event_id DESC
),
closing_rate AS (
    SELECT DISTINCT ON (e.account_id)
        e.account_id,
        e.net_monthly_rate_vnd AS closing_mrr_vnd
    FROM events AS e
    CROSS JOIN params AS p
    WHERE e.effective_at < p.may_start
    ORDER BY
      e.account_id,
      e.effective_at DESC,
      e.event_version DESC,
      e.event_id DESC
),
one_account AS (
    SELECT
      COALESCE(o.account_id, c.account_id) AS account_id,
      COALESCE(o.opening_mrr_vnd, 0) AS opening_mrr_vnd,
      COALESCE(c.closing_mrr_vnd, 0) AS closing_mrr_vnd
    FROM opening_rate AS o
    FULL OUTER JOIN closing_rate AS c
      ON c.account_id = o.account_id
),
classified AS (
    SELECT
      account_id,
      opening_mrr_vnd,
      closing_mrr_vnd,
      closing_mrr_vnd - opening_mrr_vnd AS delta_mrr_vnd,
      CASE
        WHEN opening_mrr_vnd = 0 AND closing_mrr_vnd > 0
          THEN 'NEW_OR_REACTIVATED_REVIEW'
        WHEN opening_mrr_vnd > 0 AND closing_mrr_vnd = 0
          THEN 'CHURN'
        WHEN closing_mrr_vnd > opening_mrr_vnd
          THEN 'EXPANSION'
        WHEN closing_mrr_vnd < opening_mrr_vnd
          THEN 'CONTRACTION'
        ELSE 'NO_CHANGE'
      END AS movement_class
    FROM one_account
)
SELECT
    account_id,
    opening_mrr_vnd,
    closing_mrr_vnd,
    delta_mrr_vnd,
    movement_class
FROM classified
ORDER BY account_id;
~~~

**Quan trọng về độ chính xác của `NEW_OR_REACTIVATED_REVIEW`:** opening rate 0 rồi closing >0 **chưa đủ** để phân biệt new logo với reactivation. Cần `first_paid_activation_at` và historical churn/activation trước kỳ. Ca A09/A10 được **định nghĩa là new**, nên hai dòng đó thuộc new MRR; dữ liệu thật phải phân loại bằng lịch sử account, không chỉ bằng chênh lệch hai ảnh chụp.

**Quan trọng về multi-subscription:** query trên gộp theo một `account_id` vì ca giả định **một subscription/account**. Nếu nhiều subscription đồng thời, phải chốt `subscription_id` làm grain trước, rồi `SUM` về account; không lấy `DISTINCT ON (account_id)` vì sẽ mất subscription phụ.

### Nếu muốn tổng bridge bằng SQL

Sau CTE `classified`, một truy vấn tổng hợp minh họa:

~~~sql
SELECT
    SUM(opening_mrr_vnd) AS opening_mrr_vnd,
    SUM(closing_mrr_vnd) AS closing_mrr_vnd,
    SUM(closing_mrr_vnd - opening_mrr_vnd) AS net_change_mrr_vnd,
    SUM(GREATEST(delta_mrr_vnd, 0)) FILTER (
        WHERE movement_class = 'EXPANSION'
    ) AS expansion_mrr_vnd,
    SUM(GREATEST(delta_mrr_vnd, 0)) FILTER (
        WHERE movement_class = 'NEW_OR_REACTIVATED_REVIEW'
    ) AS new_or_reactivated_mrr_vnd,
    SUM(GREATEST(-delta_mrr_vnd, 0)) FILTER (
        WHERE movement_class = 'CONTRACTION'
    ) AS contraction_mrr_magnitude_vnd,
    SUM(GREATEST(-delta_mrr_vnd, 0)) FILTER (
        WHERE movement_class = 'CHURN'
    ) AS churn_mrr_magnitude_vnd
FROM classified;
~~~

**Đoạn này là phần SELECT thay thế sau CTE `classified` của query trước**, không phải query độc lập có thể chạy ngay khi chưa có CTE. Trong ca hư cấu, kỳ vọng opening **4,5m**, closing **5,25m**, net **+750k**, expansion **1m**, new/reac **700k** (vì hai account đều new), contraction **750k**, churn **200k**.

### Kiểm dữ liệu đến muộn

Đừng tự dùng `NOW()` thay `data_as_of` trong báo cáo có version: chạy lại tháng trước vài ngày sau có thể cho con số khác mà không giải thích. Chốt **business cutoff** và **knowledge cutoff** rồi restate có audit.

## 40. PostgreSQL: tổng hóa đơn posted theo loại dòng và service month

Query độc lập từ hợp đồng MRR, chỉ tính **invoice lines được post trong April**:

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2027-04-01 00:00:00+07' AS april_start,
        TIMESTAMPTZ '2027-05-01 00:00:00+07' AS may_start,
        '2027-05-03T00:00:00+07'::text AS snapshot_id
),
posted AS (
    SELECT
        l.invoice_line_id,
        l.account_id,
        l.service_month,
        l.line_type,
        l.amount_vnd
    FROM canonical_invoice_lines AS l
    CROSS JOIN params AS p
    WHERE l.snapshot_id = p.snapshot_id
      AND l.posted_at >= p.april_start
      AND l.posted_at < p.may_start
),
summary AS (
    SELECT
        line_type,
        service_month,
        COUNT(*) AS line_count,
        SUM(amount_vnd) AS amount_vnd
    FROM posted
    GROUP BY line_type, service_month
)
SELECT *
FROM summary
ORDER BY service_month NULLS LAST, line_type;
~~~

Các dòng được mong đợi từ ca hư cấu:

- April original service **+4.500.000**.
- Credit phần old unused **−1.150.000**.
- Charge phần new remaining **+1.525.000**.
- Goodwill credit **−100.000**.
- Invoice duplicate **+500.000**; reversal **−500.000**.
- Tax-only **+20.000** (service_month NULL).
- May prebill **+1.200.000** (service_month `2027-05`).

Muốn report ba số độc lập, có thể viết:

~~~sql
WITH p AS (
    SELECT
      TIMESTAMPTZ '2027-04-01 00:00:00+07' AS april_start,
      TIMESTAMPTZ '2027-05-01 00:00:00+07' AS may_start,
      '2027-05-03T00:00:00+07'::text AS snapshot_id
),
posted AS (
    SELECT l.service_month, l.line_type, l.amount_vnd
    FROM canonical_invoice_lines AS l CROSS JOIN p
    WHERE l.snapshot_id = p.snapshot_id
      AND l.posted_at >= p.april_start
      AND l.posted_at < p.may_start
)
SELECT
    SUM(amount_vnd) AS all_net_invoices_posted_april_vnd,
    SUM(amount_vnd) FILTER (
      WHERE service_month = DATE '2027-04-01'
        AND line_type NOT IN ('TAX_ONLY')
    ) AS net_april_service_invoices_vnd,
    SUM(amount_vnd) FILTER (
      WHERE service_month = DATE '2027-05-01'
    ) AS may_service_prebilled_in_april_vnd,
    SUM(amount_vnd) FILTER (
      WHERE line_type = 'TAX_ONLY'
    ) AS tax_only_vnd
FROM posted;
~~~

**Định nghĩa schema trong đoạn SQL này:** `service_month` lưu dưới dạng **DATE đầu tháng** (`2027-04-01`, `2027-05-01`), khác cách hiển thị chuỗi `"2027-04"` trong ví dụ Python. Khi nguồn là TEXT, phải chuẩn hóa về DATE trước khi so; không tự giả loại dữ liệu.

**Net April service invoices** trong ca = **4.775.000** vì goodwill giảm April consideration và duplicate+reversal bằng 0. Tuy nhiên, `SUM(invoice lines)` ở đây **chưa tự chứng minh recognized revenue**; để kết luận kế toán cần hợp đồng, nghĩa vụ cung cấp và allocation policy.

### Không join hai SELECT raw rồi SUM

Không nối `subscription_rate_events` với `canonical_invoice_lines` trên `account_id` và tính:

`SUM(net_monthly_rate_vnd), SUM(amount_vnd)`

từ bảng join. Một account có nhiều history events và nhiều invoice lines → **nhân MRR lẫn invoice**. Giữ **hai report riêng** và đối soát các thành phần bằng cấp độ đã tổng hợp.

## 41. QA trước khi công bố “MRR tăng” hoặc “doanh thu thuê bao tăng”

| Lớp kiểm | Câu hỏi xác minh | Xử lý khi sai |
| --- | --- | --- |
| **Source contract** | Giá gói/discount nào thực sự có hiệu lực 16/04? | Đối chiếu entitlement và hợp đồng |
| **Subscription grain** | Một subscription active/account trong ca? | Nếu không, chuyển sang grain subscription |
| **Initial state** | Đủ 8 opening accounts và giá 4,5 triệu? | Dừng tính retention nếu thiếu |
| **New logos** | A09/A10 thực sự mới hay reactivated? | Kiểm first_paid_at và lịch sử |
| **Effective clock** | Timestamp 16/04 ở timezone đúng? | Chuẩn hóa offset; kiểm ngày tháng |
| **Future schedules** | A05 01/05 không lọt April? | Dùng `effective_at < end` |
| **Recurring discount** | A06 −50k *định kỳ*, không phải credit một lần? | Đối chiếu discount term |
| **Non-recurring credit** | A03 −100k không giảm price May? | Không gắn contraction |
| **Duplicate and reversal** | A05 +500k/−500k có khóa liên kết? | Reconcile; không sửa MRR |
| **Invoice months** | A08 May prebill không tính April service? | Đổi service period/deferred |
| **Tax** | A06 +20k chỉ tax, không là platform revenue? | Loại khỏi recurring và service revenue |
| **Proration** | 15/30 theo policy và full vs partial period? | Recompute per event |
| **Month bridge** | Old 4,5m; new 5,25m; delta +0,75m? | Kiểm biến động từng account |
| **Invoice bridge** | 4,5+0,375−0,1+0+0,02+1,2=5,995m? | Kiểm từng posted line |
| **April service** | 4,875m trước goodwill; 4,775m sau goodwill? | Kiểm performance/service month |
| **NRR/GRR** | Exclude 2 new accounts; chỉ opening cohort 8? | Không gọi growth là NRR |
| **Paid logo count** | Opening 8, closing 9, churned 1? | Kiểm active status at cutoff |
| **Cash** | Có actual payment settlements chưa? | Đừng tự suy cash=invoice |
| **Restatement** | Event/credit đến muộn có version/data_as_of? | Báo chênh bản trước và bản sau |
| **Governance** | Finance xác nhận invoice/revenue policy, Product xác nhận entitlement, Data xác nhận grain? | Chưa publish nếu thiếu phê duyệt |

### Những bất biến cơ học của ca

~~~text
Contract MRR:
  opening_mrr                     4,500,000 VND/month
  new_mrr                          +700,000
  expansion_mrr                  +1,000,000
  contraction_mrr                  -750,000
  churned_mrr                      -200,000
  closing_mrr                     5,250,000
  delta_mrr                        +750,000

Invoice posted in April:
  april original charges          4,500,000 VND
  unused-period credits          -1,150,000
  new-remaining charges          +1,525,000
  goodwill one-off                 -100,000
  duplicate bill                   +500,000
  duplicate reversal               -500,000
  tax-only correction               +20,000
  May prebill                     +1,200,000
  invoice posted net              5,995,000

April service:
  contractual service              4,875,000 VND
  goodwill allocated April          -100,000
  net service consideration        4,775,000
  invoice posted - May prebill
    - tax-only                      4,775,000

PASS iff MRR bridge, invoice bridge, per-account
proration and NRR/GRR cohort all reconcile.
These numbers are fictional teaching data.
~~~

## 42. Nếu marketing hỏi “chiến dịch nào làm MRR tăng?”, phải thêm nhận dạng nhân quả

Bảng cho thấy A09/A10 mới +700k và expansion +1m; nó **không** tự chứng minh các chiến dịch acquisition hoặc upsell **gây ra** movement ấy.

Cần xác định:

- Ai **eligible** được upsell, nhận thông điệp/kích hoạt và vào thời điểm nào?
- Ai được **ngẫu nhiên** đưa vào treatment/control nếu có A/B?
- Đơn vị random là **account, workspace hay customer group**? Có nhiều workspace/user và network effect không?
- Primary metric là **incremental MRR trên eligible account**, net service revenue, CLV hay contribution?
- Có coupon recurring gây contraction (A06) hoặc credit một lần gây billing noise (A03) không?
- Cần theo dõi **retention và churn về sau**, không chỉ MRR ngay tháng đầu.
- CI, time horizon, guardrails như complaint, downgrade, refund và payment failure là gì?

**Ví dụ phân biệt:** chiến dịch giảm giá 50.000/tháng có thể giữ được A06 ở lại nhưng cũng làm MRR của A06 giảm. Hiệu quả nhân quả của chiến dịch phải so với counterfactual A06 có thể churn nếu không nhận discount, **không chỉ nhìn movement −50.000 rồi kết luận chiến dịch xấu**.

Ngược lại, invoice May prebill +1.200.000 không phải acquisition, expansion hay uplift MRR. Giải thích từ finance và từ product experimentation cần có **nguồn và mục tiêu đo lường riêng**.

## 43. Mẫu decision memo gửi Product, Finance và Growth

> **Câu hỏi:** Khi các đối tác đổi gói giữa tháng 4/2027, liệu MRR và hóa đơn có khớp; con số nào nên dùng để đánh giá sức khỏe thuê bao?  
> **Tập dữ liệu:** 10 account hư cấu, giá Basic 200k, Pro 500k, Team 1,2m VND/tháng. Tám active opening; bảy thay đổi effective **16/04**; hai new logos; một churn; một recurring discount; các adjustments hóa đơn và May prebill. Tháng 30 ngày, cutoff hợp đồng ngay trước 01/05.  
> **Kết quả MRR:** Opening **4,5m**, new **+0,7m**, expansion **+1,0m**, contraction **−0,75m**, churn **−0,2m** → closing **5,25m VND/tháng**, net growth **+16,67%**. **NRR 101,11%**, **GRR 78,89%**, paid logos **8→9**.  
> **Kết quả billing:** Sự kiện giữa tháng chỉ tạo net proration **+0,375m**, nên April contractual service **4,875m**. Goodwill một lần **−0,1m** làm current-period net service **4,775m** theo policy ví dụ. Duplicate/reversal A05 net 0; tax-only **+0,02m** và May prebill **+1,2m** làm **net invoices posted April 5,995m**. Không có dữ liệu settlement để tính cash.  
> **Khuyến nghị:** Báo **closing MRR** từ contract effective state; báo **billing** theo posted/service period và line type; đối soát bridge thay vì ép chúng bằng nhau. Kiểm discount A06 là recurring, credit A03 là một lần, A05 future downgrade chỉ effective May. Version các adjustment đến muộn.  
> **Giới hạn:** Bộ dữ liệu giả định; annual contracts, usage, FX, multi-subscriptions và phức tạp kế toán thực cần policy và đối soát riêng. Tăng MRR không tự chứng minh chiến dịch tạo incremental value.

### Ba câu nên tránh khi báo cáo

1. “Invoice posted April là 5,995m nên April MRR =5,995m.” — **Sai:** invoice chứa May prebill và tax.
2. “A03 được credit 100k, vậy A03 contraction MRR 100k.” — **Sai:** credit chỉ một lần.
3. “Proration giữa tháng +375k là net MRR growth +375k.” — **Sai:** net MRR growth **+750k/tháng**.
## 44. Bài tập thực hành: chuyển gói giữa tháng và điều chỉnh hóa đơn

**Dữ liệu duy nhất:** dùng 10 account A01–A10 trong mục 5, bảng giá Basic/Pro/Team, các sự kiện effective đúng **16/04/2027**, tháng 30 ngày, invoice ledger tại mục 21. Mọi khoản tiền VND, các câu “nếu” phải ghi rõ trạng thái và thời gian. **Chưa xem phần tự đối chiếu ở mục 45 khi làm bài.**

### Phần A — định nghĩa và mốc thời gian

1. Viết định nghĩa **MRR** theo hợp đồng của bài; MRR có phải tiền đã thu trong kỳ không?
2. Phân biệt **effective_at, posted_at, service_month và data_as_of**.
3. Nhắc lại recurring monthly list price của Basic, Pro, Team.
4. A09/A10 thuộc opening paid logos hay new paid logos? Vì sao?
5. Đổi gói lúc 00:00 ngày 16/04 trong tháng 30 ngày, gói cũ và gói mới mỗi gói phục vụ bao nhiêu ngày?
6. Vì sao **một credit note âm** không mặc nhiên là contraction/churn MRR?
7. Tính old/new MRR và \(\Delta MRR\) của A01.
8. Tính old/new MRR và \(\Delta MRR\) của A02.
9. Tính movement của A04 khi cancel có hiệu lực 16/04.
10. A06 giữ Basic nhưng giảm định kỳ 50.000/tháng: thuộc loại MRR movement nào và bao nhiêu?

### Phần B — proration và trường hợp cụ thể

11. A01 được bill 200.000 full Basic lúc 01/04: tính old-unused credit, new Pro charge và net April service.
12. A02 được bill 1,2 triệu Team: tính credit, charge và net April service khi xuống Pro ngày 16/04.
13. A04 cancel giữa kỳ: tính credit chưa dùng và service April còn lại.
14. A06 giảm định kỳ từ 200.000 xuống 150.000: tính net proration adjustment và service April.
15. A07 nâng Pro 500.000 lên Team 1,2 triệu: tính credit, charge, net proration và service April.
16. A09 active Pro ngày 16/04: tính new MRR và April first invoice.
17. A10 active Basic ngày 16/04: tính new MRR và April first invoice.
18. A03 được goodwill credit một lần 100.000 cho service April: MRR, net service consideration April là bao nhiêu?
19. A05 có invoice đúng +500.000, invoice trùng +500.000 và reversal −500.000: net posted service April của A05 và \(\Delta MRR\) là bao nhiêu?
20. A08 có April invoice 1,2 triệu và May prebill 1,2 triệu đều posted April: April MRR và April service của A08 là bao nhiêu?
21. Tính tổng old-unused credits ngày 16/04 của A01, A02, A04, A06, A07.
22. Tính tổng new-remaining charges ngày 16/04 của A01, A02, A06, A07, A09, A10.

### Phần C — ba bridge và phân loại hóa đơn

23. Tổng original April charges đầu tháng là bao nhiêu? Có mấy account được bill full tháng lúc 01/04?
24. Net proration adjustment cả 7 sự kiện ngày 16/04 là bao nhiêu?
25. Goodwill credit một lần thuộc April làm giảm net service consideration bao nhiêu và có giảm closing MRR không?
26. Hai dòng invoice trùng và reversal của A05 làm đổi tổng invoice net bao nhiêu? Có thể bỏ chúng khỏi audit trail không?
27. Tax-only adjustment A06 +20.000 ảnh hưởng invoice total, MRR và subscription revenue theo policy thế nào?
28. May prebill A08 +1.200.000 ảnh hưởng April invoice posted, April recognized service và April MRR ra sao?
29. Tính **April contractual service before goodwill** từ original charge + net proration.
30. Tính **April net service consideration** sau goodwill một lần.
31. Tính **net invoices posted April**, gồm tax-only, duplicate/reversal và May prebill.
32. Lấy invoice posted April trừ tax và May prebill có khớp April net service không? Viết số đối soát.

### Phần D — MRR movement và retention

33. Tính opening MRR của A01–A08 (A09/A10 opening 0).
34. New MRR của A09/A10 là bao nhiêu, có phải +350.000 không? Giải thích.
35. Tổng expansion MRR của A01 và A07.
36. Tổng contraction MRR magnitude của A02 và A06.
37. Churned MRR của A04.
38. Dùng bridge để tính closing MRR của 10 account.
39. Tính net MRR growth rate trong tháng, phân biệt với NRR.
40. Tính NRR và GRR của **8 account opening**, không tính A09/A10.
41. Tính paid logo churn, opening ARPA, closing ARPA và ARR run-rate tại April close.

### Phần E — kiểm soát dữ liệu và ra quyết định

42. A05 đã yêu cầu downgrade 20/04, nhưng `effective_at=01/05`. Có được giảm MRR April close 300.000 không? Nếu May 01 hiệu lực thì thay đổi MRR thuộc tháng nào?
43. Sự kiện recurring discount A06 hiệu lực 16/04 nhưng đến warehouse 02/05. Báo cáo April được chốt 01/05 trước khi biết event: phải xử lý thế nào khi phát hiện muộn? Có được cộng vào contraction May như một thay đổi kinh tế mới không?
44. Vì sao JOIN trực tiếp `subscription_change_events` và `invoice_lines` trên `account_id` dễ làm sai SUM MRR và SUM invoices? Nêu grain an toàn.
45. Viết memo **120–180 từ** cho Finance và Product: closing MRR, phân loại movement, April service, invoice posted, trường hợp A03/A05/A06/A08, dữ liệu thiếu để tính cash và hai kiểm soát cần triển khai.

## 45. Tự đối chiếu 45 bài tập

1. **MRR** là tổng recurring net contracted price đang active, chuẩn hóa VND/tháng tại thời điểm chốt; **không** phải cash thu trong tháng.
2. `effective_at` quyết định khi giá/quyền dùng đổi; `posted_at` khi invoice line ghi sổ; `service_month` kỳ cung cấp dịch vụ; `data_as_of` khi pipeline đã biết dữ liệu.
3. Basic **200.000**, Pro **500.000**, Team **1.200.000 VND/tháng**.
4. **New paid logos** vì active lần đầu 16/04; opening chưa trả phí và MRR bằng 0.
5. Gói cũ **15 ngày (01–15/04)**; gói mới **15 ngày (16–30/04)**.
6. Credit có thể là goodwill, unused-period adjustment, duplicate reversal, tax hoặc refund; chỉ thay contract recurring entitlement khi có event hiệu lực tương ứng.
7. A01 **200.000→500.000**, expansion MRR **+300.000 VND/tháng**.
8. A02 **1.200.000→500.000**, contraction MRR **−700.000 VND/tháng**.
9. A04 **200.000→0**, churn MRR **−200.000**, churn paid logo **1**.
10. A06 recurring discount giảm giá 200.000→150.000 nên **contraction −50.000 MRR/tháng**, dù vẫn gói Basic.
11. Credit Basic **−100.000**, charge Pro **+250.000**, proration **+150.000**, April service \(200.000+150.000=\boxed{350.000}\).
12. Credit Team **−600.000**, charge Pro **+250.000**, net adjustment **−350.000**, April service **850.000**.
13. Credit unused **−100.000**, April service A04 **100.000**, closing MRR **0**.
14. Net adjustment **−25.000**, April service **175.000**; MRR delta **−50.000**.
15. Credit Pro **−250.000**, charge Team **+600.000**, adjustment **+350.000**, April service **850.000**.
16. New MRR A09 **+500.000**, April prorated invoice **+250.000**.
17. New MRR A10 **+200.000**, April prorated invoice **+100.000**.
18. A03 MRR **500.000 không đổi**; April service net consideration **400.000** theo policy goodwill liên quan April.
19. \(500.000+500.000-500.000=\boxed{500.000}\) net April service posted; **MRR delta 0**. Giữ audit trail và reversal linkage.
20. A08 April MRR **1.200.000/tháng**, April service **1.200.000**; May prebill là service May, không tính hai lần.
21. \(-100.000-600.000-100.000-100.000-250.000=\boxed{-1.150.000}\).
22. \(250.000+250.000+75.000+600.000+250.000+100.000=\boxed{+1.525.000}\).
23. **4.500.000 VND** original charges từ **8 accounts** active đầu kỳ.
24. \(-1.150.000+1.525.000=\boxed{+375.000}\), bằng nửa net \(\Delta MRR\) trong case.
25. Giảm **100.000 VND** April consideration; **không** giảm MRR nếu đúng là credit một lần cho service April.
26. \(\boxed{0}\) net thêm; **không** xóa dấu vết, vì cần khắc phục AR, xử lý payment và giải thích snapshot cũ.
27. Invoice total **+20.000**, MRR **0**, platform subscription revenue **0** đối với riêng tax-only line.
28. Invoice posted April **+1.200.000**, April service **0**, April MRR **0 tăng thêm** đối với dòng May prebill. A08 vốn có MRR 1,2 triệu.
29. \(4.500.000+375.000=\boxed{4.875.000\ \mathrm{VND}}\).
30. \(4.875.000-100.000=\boxed{4.775.000\ \mathrm{VND}}\).
31. \(4.500.000+375.000-100.000+500.000-500.000+20.000+1.200.000=\boxed{5.995.000}\).
32. \(5.995.000-1.200.000-20.000=\boxed{4.775.000}\), khớp April service net theo policy; duplicate/reversal đã tự triệt tiêu.
33. **4.500.000 VND/tháng** opening từ A01–A08.
34. **+700.000 VND/tháng**, *không phải* +350.000; 350.000 là hai nửa-tháng invoice charges.
35. A01 +300.000 và A07 +700.000 → **+1.000.000 expansion MRR**.
36. A02 −700.000 và A06 −50.000 → **750.000 contraction MRR magnitude**.
37. **200.000 VND/tháng** churned MRR (A04).
38. \(4.500.000+700.000+1.000.000-750.000-200.000=\boxed{5.250.000\ \mathrm{VND/tháng}}\).
39. \(750.000/4.500.000\approx\boxed{16,67\%}\) net total MRR growth; **NRR 101,11%** chỉ trên opening cohort và loại new MRR.
40. NRR \((4,5+1,0-0,75-0,2)/4,5=\boxed{101,11\%}\). GRR \((4,5-0,75-0,2)/4,5=\boxed{78,89\%}\).
41. Logo churn \(1/8=\boxed{12,50\%}\); opening ARPA \(4.500.000/8=\boxed{562.500}\); closing ARPA \(5.250.000/9\approx\boxed{583.333,33}\) VND/account/tháng; ARR run-rate \(12(5.250.000)=\boxed{63.000.000}\) VND/năm.
42. **Không** giảm trong April. A05 closing April vẫn Pro **500.000**; từ **01/05**, nếu event có hiệu lực, contraction **−300.000 MRR** thuộc May.
43. Gắn April provisional/restatement: hiệu lực kinh tế **16/04**, không phải 02/05; chạy lại April với `data_as_of` mới và báo bridge giữa hai versions. **Không** coi là economic contraction May mới.
44. Một account có nhiều events × nhiều invoice lines gây nhiều hàng, làm `SUM(mrr)` và `SUM(invoice_amount)` bị nhân. Xây **one account/subscription state tại mỗi cutoff**, aggregate invoice theo **invoice_line_id/service_month/line_type** trước, đối soát **cấp tổng**.
45. Memo đạt nếu nêu đúng **opening 4,5m, closing 5,25m MRR**, movement new+0,7m, expansion+1m, contraction−0,75m, churn−0,2m; MRR net+0,75m, April contractual service4,875m, one-off A03−0,1m → net service4,775m, posted invoices5,995m gồm A05 duplicate/reversal net0, A06 tax+0,02m, A08 May prebill+1,2m; **không có settlement nên chưa biết cash**; kiểm effective-vs-posted, recurring discount-vs-one-off và double counts.

## 46. Checklist khi lập dashboard MRR và reconciliation

~~~text
PHẠM VI / ĐỊNH NGHĨA
[ ] MRR là recurring contracted rate active, VND/tháng, chưa tax.
[ ] Phân biệt new, expansion, contraction, churn và reactivation.
[ ] Tách transaction-rental revenue khỏi subscription revenue.
[ ] Không dùng invoice posted hay cash settled thay MRR.
[ ] Phân loại annual prepaid, seat/usage, free trial, discount, pause.
[ ] Ghi rõ account vs subscription vs subscription-line grain.

THỜI ĐIỂM
[ ] Tháng báo cáo dùng [start,end), timezone +07 nhất quán.
[ ] Closing April dùng effective_at < 2027-05-01 00:00+07.
[ ] Chuyển gói 16/04 tạo 15 ngày old +15 ngày new.
[ ] Request/cancellation date khác effective entitlement end.
[ ] A05 scheduled 01/05 không xuất hiện trong April closing.
[ ] Invoice posted_at khác service_month, effective_at và settled_at.
[ ] Có data_as_of, metric policy version, restatement khi late events.

MRR CONTRACT BRIDGE
[ ] Opening MRR 4,500,000 VND/month.
[ ] New +700,000; expansion +1,000,000.
[ ] Contraction -750,000; churn -200,000.
[ ] Closing MRR 5,250,000; net change +750,000.
[ ] A06 recurring discount -50,000 được tính contraction.
[ ] A03 one-off goodwill credit không làm contraction.
[ ] A05 duplicate invoice/reversal không tạo movement MRR.
[ ] A08 May prebill không tạo new MRR.
[ ] MRR 01-15/04 4,500,000; 16-30/04 5,250,000.

BILLING / SERVICE BRIDGE
[ ] Original April bills 4,500,000, 8 active accounts.
[ ] Unused old credits -1,150,000 và new charges +1,525,000.
[ ] Net proration +375,000 (case 15/30), không là ΔMRR.
[ ] April contractual service 4,875,000.
[ ] Goodwill A03 -100,000 allocated to April per policy.
[ ] April net service consideration 4,775,000.
[ ] A05 duplicate +500,000/reversal -500,000 net 0.
[ ] A06 tax-only +20,000 không tính vào service revenue.
[ ] A08 May prebill +1,200,000 thuộc service month May.
[ ] Net invoices posted April 5,995,000.
[ ] Invoice posted - May prebill - tax = April net service.
[ ] Không suy cash collected từ issued invoice nếu chưa settlement.

RETENTION / KHÁCH HÀNG
[ ] Opening paid logos 8, new 2, churn 1, closing 9.
[ ] NRR chỉ opening cohort: 101.11% theo ca.
[ ] GRR chỉ opening cohort: 78.89% theo ca.
[ ] Net total MRR growth 16.67% KHÁC NRR.
[ ] ARPA opening 562,500, closing ~583,333.33 VND/account.
[ ] ARR 63m là run-rate, không là forecast guaranteed.

DỮ LIỆU / KIỂM SOÁT
[ ] Contract rate events unique và có event_version/canonicalization.
[ ] Invoice lines unique, correction liên kết reversal_of_line_id.
[ ] Không raw join invoice × rate events rồi SUM cả hai.
[ ] Source financial ledger và subscription entitlement đối chiếu riêng.
[ ] Multi-subscription accounts không bị DISTINCT ON(account_id) bỏ mất.
[ ] Tax-only, deposits, one-offs và deferred revenue có mã riêng.
[ ] Late corrections được báo version/restatement, không sửa lặng lẽ.
[ ] Finance, Product và Data đồng ký định nghĩa và completeness.
[ ] Kết luận growth không mặc định causal; cần experiment nếu quy cho chiến dịch.
~~~

## 47. Kết luận: hai luồng số đúng có thể khác nhau mà không có lỗi

Trong bộ dữ liệu thuê bao hư cấu, 8 tài khoản trả phí đầu tháng tạo **4,5 triệu VND MRR**. Các thay đổi có hiệu lực 16/04 — nâng/hạ gói, giảm giá định kỳ, hủy và hai khách mới — đưa closing MRR lên **5,25 triệu VND/tháng**, tăng ròng **750.000 VND/tháng**. Net retention trên opening cohort là **101,11% NRR**, còn GRR **78,89%** vì expansion bù lại phần mất từ downgrade, discount và churn.

Nhưng vì các thay đổi bắt đầu đúng giữa **tháng 30 ngày**, hóa đơn prorated chỉ thay đổi ròng **375.000 VND**. Giá trị dịch vụ thực hiện tháng 4 theo mức giá hợp đồng là **4.875.000**, giảm còn **4.775.000** sau goodwill credit một lần A03 liên quan tháng 4. Tổng hóa đơn được phát hành trong tháng là **5.995.000** vì còn có tax-only adjustment **20.000** và hóa đơn trả trước May **1.200.000**, trong khi invoice trùng A05 và reversal **triệt tiêu nhau**.

Không số nào trong ba số **5,25m MRR**, **4,775m April service net** và **5,995m invoice posted** là bản sao của hai số còn lại. Chúng trả lời **ba câu hỏi khác nhau**: gói định kỳ đang có hiệu lực ở thời điểm chốt, giá trị dịch vụ thuộc tháng, và hóa đơn được ghi trong tháng.

**Ghi nhớ:** Khi phân tích đổi gói giữa tháng, hãy dựng **MRR từ trạng thái hợp đồng theo effective_at**, tính **proration từ số ngày phục vụ**, đối chiếu **invoice từ posted_at cùng service_period**, tách **recurring discount khỏi credit một lần**, loại **thuế và hóa đơn trùng khỏi MRR**, và công bố **data_as_of/restatement**. Chỉ từ đó mới có nền tảng đáng tin để phân tích tăng trưởng, retention và quyết định kinh doanh.
