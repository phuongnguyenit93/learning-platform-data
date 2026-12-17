# Đối soát MRR đầu kỳ, từng khoản biến động và MRR cuối kỳ

## 1. Câu hỏi kinh doanh: MRR cuối tháng tăng 4 triệu đến từ đâu?

Một công ty cung cấp dịch vụ thuê bao báo **Monthly Recurring Revenue (MRR)** cuối tháng 10 là **104 triệu VNĐ**, trong khi đầu tháng là **100 triệu VNĐ**. Nếu chỉ nói “MRR tăng 4%”, quản lý chưa biết công ty tăng trưởng nhờ khách mới, khách cũ mở rộng gói, khách quay lại, hay liệu churn của khách hiện hữu đang bào mòn nền doanh thu.

Một **MRR bridge/waterfall** trả lời được câu hỏi đó bằng một phương trình có thể kiểm toán:

\[
\boxed{
MRR_{\mathrm{closing}}
=MRR_{\mathrm{opening}}
+MRR_{\mathrm{new}}
+MRR_{\mathrm{reactivated}}
+MRR_{\mathrm{expansion}}
-MRR_{\mathrm{contraction}}
-MRR_{\mathrm{churn}}.
}
\]

Trong ví dụ xuyên suốt của bài:

\[
\boxed{
104=100+13+7+10-5-21
}\quad \text{(triệu VNĐ/tháng)}.
\]

Con số tăng ròng **+4 triệu** che giấu **+30 triệu thành phần tăng** và **−26 triệu thành phần giảm**. Hai công ty có cùng tăng ròng +4 triệu có thể có sức khỏe doanh thu thuê bao rất khác nếu một công ty tăng nhờ upsell bền vững còn công ty kia phải mua liên tục khách mới để bù churn.

Trong chương **Doanh thu thuê bao**, dịch vụ **DATA_ANALYTICS** tập trung chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định và dự báo rồi đưa ra khuyến nghị có căn cứ. Bài học này xây **hợp đồng dữ liệu, phép đối soát và cách đọc biến động**, không coi một đồ thị đẹp là bằng chứng cho chất lượng pipeline kế toán.

**Toàn bộ tài khoản, giá gói, số tiền và ngày trong bài là dữ liệu giả định phục vụ học tập**, không phải số thực của công ty nào.

## 2. Mục tiêu sau bài học

Người học có thể:

1. Định nghĩa MRR như một **đại lượng dòng doanh thu lặp lại được chuẩn hóa theo tháng tại một thời điểm**, không nhầm với bookings, billings, cash hay revenue recognized.
2. Chốt **đơn vị tài khoản thanh toán, định nghĩa active paid, currency, giá sau recurring discount, timezone và hai snapshot đầu/cuối kỳ**.
3. Phân loại không chồng lấn **New, Reactivated, Expansion, Contraction, Churn** và xác định tài khoản không đổi.
4. Tính **opening MRR, closing MRR, gross movements và net new MRR** từ bảng tài khoản.
5. Đối soát **số tài khoản active, logo churn, Gross Revenue Retention (GRR), Net Revenue Retention (NRR), gross/net MRR churn**.
6. Phân biệt phương pháp **đối chiếu hai snapshot** với **cộng các sự kiện trong tháng**, nhất là tài khoản có nhiều chuyển đổi.
7. Xử lý đúng annual plans, proration, coupon, trial, failed payment, dunning, pause, refund, scheduled downgrade và credit note.
8. Đối soát sổ giao dịch, bảng subscription, lịch sử thay đổi gói và trạng thái as-of mà không nhân dòng JOIN.
9. Dùng Python, SQL và R tái lập phép tính và đặt quality gates trước khi công bố dashboard.
10. Giải bài tập độc lập có trường hợp churn rồi quay lại trong cùng tháng, viết readout với cảnh báo và bước kiểm chứng.

## 3. MRR là gì, và không phải là gì?

Trong bài, **MRR** là tổng **giá trị dịch vụ thuê bao định kỳ đang có hiệu lực, quy đổi về một tháng**, của những tài khoản được xem là **active paid** tại một mốc snapshot. MRR là một **stock/level metric** — ảnh chụp tốc độ doanh thu định kỳ — không phải tổng tiền đã thu trong cả tháng.

| Chỉ số | Câu hỏi trả lời | Vì sao khác MRR? |
| --- | --- | --- |
| **MRR tại 01/11** | Tốc độ doanh thu thuê bao lặp lại theo tháng đang có hiệu lực ở mốc đó? | Là snapshot, không phải tổng giao dịch tháng 10 |
| **ARR run-rate** | MRR hiện tại nhân 12 theo quy ước vận hành? | \(12\times MRR\) là run-rate, không tự bằng doanh thu thực năm tới |
| **Bookings** | Giá trị cam kết hợp đồng mới/đổi gói? | Có thể gồm nhiều năm, khoản một lần và chưa thực hiện |
| **Billings/invoices** | Đã phát hành hóa đơn bao nhiêu trong kỳ? | Khách annual có thể trả một lần cho 12 tháng |
| **Cash collected** | Đã thực nhận qua ngân hàng/cổng thanh toán bao nhiêu? | Có nợ, prepayment, failed payment và refunds |
| **Recognized revenue** | Bao nhiêu doanh thu được ghi nhận theo dịch vụ đã cung cấp/kế toán? | Phụ thuộc lịch thực hiện, nghĩa vụ và chính sách kế toán |
| **Usage/overage revenue** | Doanh thu phát sinh theo mức sử dụng? | Không phải recurring committed MRR nếu không có cam kết định kỳ |
| **One-time setup fee** | Phí triển khai thu một lần? | Không cộng vào MRR nếu không tái diễn |
| **Deferred revenue** | Tiền/hóa đơn đã nhận nhưng chưa được ghi nhận doanh thu? | Là khái niệm kế toán khác mức MRR run-rate |

**Ví dụ:** Khách trả trước gói 12 tháng **12.000.000 VNĐ**, mức dịch vụ định kỳ bình quân là **1.000.000 VNĐ/tháng** theo giả định hợp đồng phẳng, không có discount/biến phí riêng. Snapshot MRR = **1.000.000**, không phải **12.000.000**. Hóa đơn/cash có thể là 12 triệu tại một thời điểm; recognized revenue theo kỳ cần tuân thủ chính sách kế toán.

## 4. Hợp đồng metric phải chốt trước khi tính

| Thành phần | Hợp đồng cho ví dụ chính |
| --- | --- |
| **Tháng quan sát** | Tháng 10/2026 tại múi giờ **Asia/Ho_Chi_Minh** |
| **Opening cutoff** | **01/10/2026 00:00:00 +07:00**: MRR active ngay trước khi xử lý các thay đổi hiệu lực từ thời điểm này |
| **Closing cutoff** | **01/11/2026 00:00:00 +07:00**: trạng thái trước các thay đổi có hiệu lực từ tháng 11 |
| **Cửa sổ movement** | \([01/10/2026\ 00{:}00,\ 01/11/2026\ 00{:}00)\) theo giờ Việt Nam |
| **Đơn vị phân tích** | **billing_account_id** đã chuẩn hóa; có thể có nhiều subscription line trên một account |
| **MRR tại cấp account** | Tổng net committed monthly recurring value của các line **active paid** tại cutoff |
| **Currency** | **VNĐ**, báo các bảng tổng hợp theo **triệu VNĐ/tháng** |
| **Số âm của MRR account** | Không hợp lệ trong ví dụ; account có MRR ≥ 0, biến động contraction/churn được ghi âm |
| **Recurring discount** | Trừ khỏi MRR trong khoảng discount thực sự có hiệu lực theo contract |
| **One-time credit, tax, usage, deposit** | Không tính vào MRR trừ khi contract/chính sách xác định là khoản recurring committed |
| **Account history** | Có cờ **đã từng paid trước opening cutoff** để phân biệt New với Reactivated |
| **Điểm chốt báo cáo** | **15/11/2026** sau khi giả định nguồn lifecycle, price và corrections đã COMPLETE |
| **Phương pháp chính** | **So sánh MRR đầu/cuối theo cùng account**, phân nhóm chuyển đổi *ròng* trong kỳ |
| **Phạm vi** | Các khách thuê bao paid đủ điều kiện; free trial/free tier có MRR = 0 |

Hai mốc phải **cùng quy ước thời gian**. Nếu opening snapshot được chụp **sau** event hiệu lực lúc 00:00 mà movement ledger vẫn cộng event ấy vào kỳ, MRR sẽ bị đếm hai lần. Do đó ví dụ quy định snapshot đầu kỳ đại diện **trạng thái trước các event trong nửa khoảng tháng 10**.

## 5. Chuẩn hóa gói tháng, quý, năm và giảm giá

Với recurring net contract price tính trên một chu kỳ có \(k\) tháng theo hợp đồng đã quy ước:

\[
\boxed{
MRR_{\mathrm{line}}=
\frac{\mathrm{RecurringNetContractAmount}}{k}.
}
\]

Ví dụ:

| Hợp đồng giả định | Giá cam kết recurring sau discount | Chu kỳ | MRR normalized |
| --- | ---: | ---: | ---: |
| Gói tháng | **2.000.000** | 1 tháng | **2.000.000 VNĐ/tháng** |
| Gói 3 tháng | **5.400.000** | 3 tháng | **1.800.000 VNĐ/tháng** |
| Gói 12 tháng | **12.000.000** | 12 tháng | **1.000.000 VNĐ/tháng** |
| Gói năm có recurring discount | **9.600.000** | 12 tháng | **800.000 VNĐ/tháng** |
| Free trial | **0** | bất kỳ | **0 VNĐ/tháng** |

Không áp quy tắc chia 12 một cách mù quáng cho **hợp đồng 13 tháng có tháng free, khoản triển khai một lần hoặc ramp pricing**. Nếu giá theo từng giai đoạn, cần một **term schedule** và policy xác định MRR tại mỗi thời điểm; với các hợp đồng phức tạp phải phối hợp định nghĩa với Finance.

**Prorated invoice không nhất thiết thay đổi MRR.** Khách bắt đầu gói 6 triệu/tháng vào giữa tháng có thể bị thu ít hơn 6 triệu trên hóa đơn đầu tiên do proration; snapshot cuối tháng vẫn có MRR 6 triệu nếu recurring committed rate có hiệu lực là 6 triệu/tháng. Không thay recurring run-rate bằng một khoản invoice proration.

## 6. Mô hình trạng thái của tài khoản thuê bao

Một billing account có thể ở trạng thái:

- **Never-paid:** chưa từng là tài khoản paid; MRR đầu = 0.
- **Active paid:** có hợp đồng recurring đủ điều kiện tại snapshot; account MRR > 0.
- **Inactive/lapsed paid:** từng có paid trước opening nhưng MRR = 0 ở opening.
- **Paused:** cần policy rõ về việc service/cam kết thu tiền có tạm ngưng không; không tự coi paused luôn là churn.
- **Dunning/grace:** thanh toán thất bại nhưng hợp đồng chưa chấm dứt; phân loại MRR tùy policy Finance đã chốt.
- **Canceled with future effective end:** yêu cầu hủy đã tạo nhưng MRR vẫn tồn tại trước ngày hiệu lực kết thúc.

**New ≠ Reactivated.** New là tài khoản trước opening không có paid history và từ 0 thành positive MRR; Reactivated là tài khoản từng paid trong quá khứ, ở opening là 0, đến closing trở lại positive MRR.

Với một account mở đầu positive và kết thúc positive:

- Tăng MRR → **Expansion** bằng \(MRR_{end}-MRR_{start}\).
- Giảm MRR → **Contraction** bằng \(MRR_{start}-MRR_{end}\).
- Không đổi → **Stable**, delta = 0.

Với account mở đầu positive nhưng cuối bằng 0 → **Churn** bằng toàn bộ MRR đầu kỳ. **Không được cộng thêm contraction** từ cùng account theo phương pháp hai snapshot.

## 7. Dữ liệu ví dụ chính: 15 tài khoản, 10 active đầu kỳ

Mỗi dòng là **một billing account** với **MRR normalized**, đơn vị **triệu VNĐ/tháng**, không phải số hóa đơn phát hành.

| Account | MRR opening | MRR closing | Lịch sử trước t0 | Nhóm theo hai snapshot |
| --- | ---: | ---: | --- | --- |
| **A** | 20 | 25 | Đang paid | Expansion **+5** |
| **B** | 16 | 13 | Đang paid | Contraction **−3** |
| **C** | 14 | 0 | Đang paid | Churn **−14** |
| **D** | 12 | 17 | Đang paid | Expansion **+5** |
| **E** | 10 | 10 | Đang paid | Stable |
| **F** | 8 | 6 | Đang paid | Contraction **−2** |
| **G** | 7 | 0 | Đang paid | Churn **−7** |
| **H** | 6 | 6 | Đang paid | Stable |
| **I** | 4 | 4 | Đang paid | Stable |
| **J** | 3 | 3 | Đang paid | Stable |
| **K** | 0 | 6 | Chưa từng paid | New **+6** |
| **L** | 0 | 4 | Chưa từng paid | New **+4** |
| **M** | 0 | 3 | Chưa từng paid | New **+3** |
| **N** | 0 | 5 | Từng paid nhưng inactive ở opening | Reactivated **+5** |
| **O** | 0 | 2 | Từng paid nhưng inactive ở opening | Reactivated **+2** |
| **Tổng** | **100** | **104** | 15 account IDs | **Delta +4** |

Tổng opening chỉ gồm 10 account **A–J** đang paid:

\[
20+16+14+12+10+8+7+6+4+3
=\boxed{100\ \text{triệu VNĐ/tháng}}.
\]

Tổng closing gồm **A, B, D, E, F, H, I, J, K, L, M, N, O**:

\[
25+13+17+10+6+6+4+3+6+4+3+5+2
=\boxed{104\ \text{triệu VNĐ/tháng}}.
\]

Từ dữ liệu này, ta xây một bảng movement **không trùng nhau** theo rule đầu/cuối, không cần đoán từ hóa đơn.

## 8. New MRR — tài khoản lần đầu trở thành paid

K, L, M không có paid history trước t0, opening MRR = 0, closing > 0:

\[
\mathrm{NewMRR}=6+4+3
=\boxed{13\ \text{triệu VNĐ/tháng}}.
\]

Số **new paid accounts cuối kỳ** trong bridge = **3**. Không đánh đồng với số signups, free trials, new invoices hoặc leads trong tháng. Nếu một trial bắt đầu tháng 10 nhưng chỉ trả tiền từ tháng 11, nó **không** làm New MRR tại closing 01/11 theo cutoff này, trừ khi recurring paid rate đã thực sự có hiệu lực trước cutoff.

**Cần prior-paid history đủ dữ liệu:** Nếu K thực ra từng trả tiền trên một account ID đã merge nhưng hệ thống mất lịch sử, K có thể bị phân loại nhầm New thay vì Reactivated. MRR closing vẫn có thể đúng **104**, trong khi movement composition sai.

## 9. Reactivated MRR — khách cũ quay lại

N, O từng có paid contract trước opening, nhưng ở opening là inactive MRR=0; closing lần lượt 5 và 2:

\[
\mathrm{ReactivatedMRR}=5+2
=\boxed{7\ \text{triệu VNĐ/tháng}}.
\]

Số tài khoản reactivated = **2**. Không gọi Reactivated là New chỉ vì một invoice mới được phát hành hoặc một subscription_id mới được tạo cho cùng billing account.

Trong phương pháp hai snapshot, một account **đã paid ở opening và churn rồi quay lại trước closing** không thuộc Reactivated tại kỳ này nếu MRR closing vẫn positive; nó là **contraction/expansion/stable theo chênh endpoint**. Phân tích **gross intramonth churn và recovery** là một bảng event-flow riêng, sẽ giải thích ở phần sau.

## 10. Expansion MRR — khách đầu kỳ tăng cam kết định kỳ

A tăng từ 20 lên 25, D từ 12 lên 17:

\[
\mathrm{ExpansionMRR}
=(25-20)+(17-12)
=\boxed{10\ \text{triệu VNĐ/tháng}}.
\]

Expansion có thể đến từ nâng gói, thêm seats, tăng định mức recurring contract hoặc recurring discount hết hiệu lực theo policy. **Tăng một khoản one-time usage fee** không tự làm expansion MRR nếu không thay committed recurring amount.

Theo rule hai snapshot, Expansion chỉ tính **phần chênh dương cuối kỳ** ở các account đã active paid đầu kỳ. Nếu một account thay đổi 3 lần và cuối tháng tăng ròng 2, chỉ ghi **+2 Expansion** trong snapshot bridge, dù event gross có thể ghi nhiều khoản tăng/giảm.

## 11. Contraction MRR — khách đầu kỳ giảm nhưng còn paid

B giảm từ 16 xuống 13; F giảm từ 8 xuống 6:

\[
\mathrm{ContractionMRR}
=(16-13)+(8-6)
=\boxed{5\ \text{triệu VNĐ/tháng}}.
\]

Trong waterfall, contraction **trừ 5**:

\[
\Delta MRR_{\mathrm{contraction}}=-5.
\]

Contraction có thể do hạ tier, bớt seats hoặc recurring discount mới. Nếu client bị downgrade **scheduled cho tháng 11**, closing tháng 10 vẫn là mức cũ và event không được ghi vào movement tháng 10.

Không ghi contraction 14 của C trước khi ghi churn 14 cho C trong **cùng snapshot bridge**; điều đó đếm hai lần phần giảm của C. Account C có opening14→closing0 nên chỉ được phân vào **Churn −14**.

## 12. Churn MRR — mất toàn bộ MRR của account active đầu kỳ

C: 14→0; G: 7→0:

\[
\mathrm{ChurnMRR}=14+7
=\boxed{21\ \text{triệu VNĐ/tháng}}.
\]

Trong waterfall:

\[
\Delta MRR_{\mathrm{churn}}=-21.
\]

**MRR churn khác logo churn.** Hai tài khoản rời đi trên 10 tài khoản active đầu kỳ là **20% logo churn**, còn MRR mất do churn là **21/100 = 21% opening MRR**. Một khách có MRR lớn churn có thể ảnh hưởng nhiều hơn nhiều khách nhỏ.

Nếu tài khoản bị failed payment nhưng còn quyền sử dụng hoặc hợp đồng chưa kết thúc theo chính sách, không tự đặt MRR=0 chỉ vì charge_attempt thất bại. Cần authoritative **subscription entitlement/contract state** và quy tắc Finance.

## 13. MRR bridge hoàn chỉnh: 100 → 104

| Thành phần | MRR movement (triệu VNĐ/tháng) | MRR tích lũy theo thứ tự trình bày |
| --- | ---: | ---: |
| **MRR đầu kỳ** | **100** | **100** |
| **New** | **+13** | **113** |
| **Reactivated** | **+7** | **120** |
| **Expansion** | **+10** | **130** |
| **Contraction** | **−5** | **125** |
| **Churn** | **−21** | **104** |
| **MRR cuối kỳ** | — | **104** |

\[
\boxed{
\mathrm{ClosingMRR}
=100+13+7+10-5-21
=104\ \text{triệu VNĐ/tháng}.
}
\]

**Net New MRR** là tổng signed movements trong kỳ:

\[
\boxed{
\mathrm{NetNewMRR}
=13+7+10-5-21
=+4\ \text{triệu VNĐ/tháng}.
}
\]

**Tốc độ tăng trưởng MRR kỳ này:**

\[
\frac{104-100}{100}
=\boxed{+4\%}.
\]

**Đối soát quan trọng:** Số chênh **từ hai snapshot** và **tổng signed movements** phải **bằng nhau**. Nếu không bằng, phải tạm dừng công bố để kiểm tra thiếu event, duplicate event, giá không đồng bộ, FX policy, late correction, history hoặc join fanout.

## 14. Số tài khoản thuê bao có active paid cũng phải đối soát

Trong ví dụ:

| Thành phần số account | Số lượng |
| --- | ---: |
| **Opening active paid** | **10** |
| **New paid** | **+3** |
| **Reactivated** | **+2** |
| **Churn logo** | **−2** |
| **Closing active paid** | **13** |

\[
\boxed{13=10+3+2-2}.
\]

**Expansion và Contraction** không tự làm tăng/giảm số account active paid khi tài khoản vẫn có MRR > 0. Cần lưu ý một account có nhiều subscriptions có thể hủy một line nhưng **không churn logo/account** nếu vẫn còn line recurring khác.

**Logo churn rate** của nhóm active đầu kỳ:

\[
\frac{2}{10}=\boxed{20\%}.
\]

**Logo retention** của nhóm active đầu kỳ:

\[
\frac{10-2}{10}=\boxed{80\%}.
\]

Không lấy **13/10 = 130%** làm logo retention: 13 gồm new và reactivated. Nó là **active account count closing/opening ratio**, không phải tỷ lệ giữ chân trên opening cohort.

## 15. Net Revenue Retention (NRR) từ những tài khoản có MRR đầu kỳ

NRR đo **MRR cuối kỳ của nhóm tài khoản active tại đầu kỳ** so với MRR opening, *không cộng MRR của khách mới hoặc khách inactive quay lại* theo định nghĩa của bài:

\[
\boxed{
NRR=
\frac{OpeningMRR+ExpansionMRR-ContractionMRR-ChurnMRR}
{OpeningMRR}.
}
\]

Trong ví dụ:

\[
NRR=\frac{100+10-5-21}{100}
=\frac{84}{100}
=\boxed{84\%}.
\]

Kiểm tra trực tiếp trên nhóm **A–J**:

\[
MRR_{\mathrm{end,opening\ accounts}}
=25+13+0+17+10+6+0+6+4+3
=84.
\]

Tổng closing MRR 104 gồm **84 của nhóm opening active**, cộng **13 New** và **7 Reactivated**. Điều này giải thích vì sao công ty có thể **MRR tổng tăng 4%** mà **NRR dưới 100%**.

**NRR 84% không có nghĩa “84% account còn hoạt động”**: tài khoản giữ lại vẫn có thể expansion/contraction. Logo retention trong ví dụ là **80%**, hai chỉ số trả lời hai câu hỏi khác.

## 16. Gross Revenue Retention (GRR) và churn theo tiền

GRR đo mức MRR của nhóm opening **sau khi trừ contraction và churn, không cho expansion bù trừ**:

\[
\boxed{
GRR=
\frac{OpeningMRR-ContractionMRR-ChurnMRR}
{OpeningMRR}.
}
\]

\[
GRR=\frac{100-5-21}{100}
=\boxed{74\%}.
\]

Với định nghĩa của bài:

\[
GrossMRRChurnRate=
\frac{ContractionMRR+ChurnMRR}{OpeningMRR}
=\frac{5+21}{100}
=\boxed{26\%}.
\]

\[
NetMRRChurnRate=
\frac{Contraction+Churn-Expansion}{OpeningMRR}
=\frac{5+21-10}{100}
=\boxed{16\%}.
\]

**Quan hệ:** \(GRR=1-GrossMRRChurnRate=74\%\); \(NRR=1-NetMRRChurnRate=84\%\). Những hệ thức này phụ thuộc chính sách **cohort mở đầu** và cách xử lý churn/recovery trong phương pháp snapshot; đừng áp cho một dashboard có định nghĩa event-flow khác.

Nếu công ty muốn chỉ số "**churn MRR rate**" theo nghĩa *chỉ đóng hẳn*, sẽ là \(21/100=\boxed{21\%}\), **khác gross MRR churn 26%** vốn gồm contraction. Tên chỉ số phải chỉ ra tử số.

## 17. Bridge tháng hiện tại khác NRR của cohort hiện hữu

Có hai phép tổng hợp cần đặt cạnh nhau:

**Toàn bộ MRR bridge (bao gồm additions):**

\[
\Delta MRR=13_{\mathrm{New}}+7_{\mathrm{Reactivated}}
+10_{\mathrm{Expansion}}-5_{\mathrm{Contraction}}-21_{\mathrm{Churn}}
=\boxed{+4}.
\]

**Nhóm active tại opening (không gồm khách mới/quay lại):**

\[
\Delta MRR_{\mathrm{opening\ cohort}}
=10-5-21
=\boxed{-16}.
\]

Nghĩa là:

- Các account active đầu kỳ có **MRR giảm ròng 16 triệu**.
- New + Reactivated bổ sung **20 triệu**.
- Tổng công ty vẫn tăng **4 triệu**.

Khi mở dashboard, chỉ báo "**MRR growth +4%**" có thể che nguy cơ **mất 16% từ installed base**. Chính sách ưu tiên kiểm tra churn của C/G, lý do downgrade ở B/F và chất lượng expansion A/D có thể quan trọng không kém việc tiếp tục thu hút account mới.

## 18. Snapshot bridge và event-flow bridge không phải lúc nào có cùng gross components

**Phương pháp bài chính:** So sánh mỗi billing account **một lần** giữa đầu kỳ và cuối kỳ, gán **một nhóm chuyển động ròng**. Tổng các deltas bằng closing−opening.

**Event-flow bridge:** Cộng tất cả biến đổi MRR theo **thời điểm hiệu lực**, giữ cả các lần tăng/giảm đã bị đảo lại trong cùng tháng. Tổng signed deltas vẫn bằng closing−opening nếu events COMPLETE; nhưng tổng **gross expansion, gross contraction, gross churn** có thể khác phương pháp hai snapshot.

Một micro-example **độc lập**: account Q có MRR:

\[
10\ \xrightarrow{+6}\ 16\ \xrightarrow{-4}\ 12.
\]

Snapshot bridge: opening 10, closing 12 → **Expansion +2**.

Event-flow bridge: **Expansion +6, Contraction −4**, net +2.

Nếu báo "+6 expansion" trong một tháng nhưng lại dùng "-4 contraction" ở dashboard khác có rule snapshot, NRR/GRR phân rã có thể không còn so được. Cần chọn **một contract decomposition** và duy trì nó qua dashboard, CFO deck và số liệu đối soát.

## 19. Churn rồi quay lại trong cùng tháng: trường hợp dễ nhất để đếm hai lần

Micro-example **khác** với bảng 15 account: tài khoản R có opening MRR **8 triệu**, hủy hiệu lực giữa tháng về 0, rồi paid lại **6 triệu** trước closing:

\[
8\ \xrightarrow{\mathrm{churn}\ -8}\ 0
\xrightarrow{\mathrm{return}\ +6}\ 6.
\]

Theo snapshot bridge: account R từ **8 → 6**, nên là **Contraction 2 triệu**, **không** được đồng thời gán account này vào Churn và Reactivated trong waterfall đầu/cuối.

Theo event-flow, có thể thấy **Churn −8** và **Recovery +6**. Một số hệ thống gọi event sau đó là Reactivation, nhưng khi dùng nó để tính NRR/GRR cần quy ước rõ cohort và policy **win-back within-period**, tránh tính như khách mới 100% hoặc làm méo retention.

**Hai bridge có thể cùng closing MRR nhưng NRR/GRR khác nếu gross components được định nghĩa khác.** Đừng gộp gross event flows vào các tỷ số retention theo phương pháp net endpoint mà không chuẩn hóa.

## 20. Account mới rồi churn trước closing có biến động MRR dù net cuối bằng 0

Giả sử một account chưa từng paid:

\[
0\ \xrightarrow{\mathrm{new}\ +3}\ 3
\xrightarrow{\mathrm{churn}\ -3}\ 0
\quad \text{trong cùng tháng}.
\]

Snapshot bridge **đầu 0, cuối 0 → delta 0**, không có New MRR cuối kỳ. Event-flow có New +3 và Churn −3, nhưng không làm closing MRR khác.

Đây không có nghĩa account “không từng được bán” hoặc **zero recognized revenue**: account có thể đã nhận dịch vụ/có hóa đơn trong một phần tháng. Cần một **gross bookings/events/activity report khác** để đánh giá acquisition và trial-to-paid, bên cạnh snapshot MRR bridge.

**Không tự thêm New +3 của account này vào snapshot bridge mà quên Churn −3**: làm tổng closing bị cao giả 3 triệu.

## 21. Khi một account có nhiều subscription lines

Ví dụ một account có hai sản phẩm:

| Tài khoản X | Line | MRR đầu | MRR cuối |
| --- | --- | ---: | ---: |
| X | Core | 6 | 0 |
| X | Add-on | 4 | 10 |
| **Account X** | **Tổng** | **10** | **10** |

Nếu tính theo **subscription-line**, Core có churn −6 và Add-on expansion +6. Nhưng ở **billing-account level**, tổng MRR account X không đổi 10, nên được **Stable** trong snapshot bridge cấp account.

Đây là **hai góc nhìn đều có thể hợp lệ**, nhưng không được tính churn cấp line rồi diễn giải như **logo churn cấp account**. Một thao tác migration/merge từ line cũ sang line mới có thể làm line-level churn/new tăng vọt dù khách và MRR account không đổi.

**Quy tắc:** Chuẩn hóa toàn bộ recurring lines và dedup tại **billing_account_id + snapshot_cutoff**, rồi **SUM** trước khi phân loại New/Expansion/Contraction/Churn cấp account.

## 22. Chuyển subscription ID, account merge và plan migration

Các lỗi thường gặp:

1. Khách đổi từ monthly sang annual, hệ thống tạo **subscription_id mới**: có thể bị báo **Churn old + New new** nếu chỉ theo subscription ID.
2. Khách thanh toán qua một tổ chức mới, chuyển account_id: phải có **canonical account mapping** có hiệu lực theo thời gian và chính sách migration.
3. Hủy gói cũ và bật gói mới trong cùng ngày: không được nhân hai dòng có interval overlap hoặc lấy trạng thái trung gian sai.
4. Hệ thống price book đổi mã plan: **SKU đổi** nhưng recurring commitment có thể không đổi.
5. Nhiều invoice trong cùng tháng vì retries: **mỗi invoice không phải một tài khoản mới**.
6. Duplicate webhook từ payment provider: có thể phát sinh hai lifecycle events cùng ID nghiệp vụ.

Trong production, nên dựng bảng **account-level MRR snapshots** có uniqueness và bảng **business event history** riêng để truy vết nguyên nhân. Không vá lỗi bằng cách chỉ COUNT DISTINCT cuối query: nếu JOIN đã nhân MRR amount, **SUM vẫn sai**.

## 23. Dunning, failed payment, grace, paused và scheduled cancellation

Một hệ thống thuê bao không nên đánh dấu churn dựa trên một cột “payment failed” duy nhất:

| Tình huống | MRR tại closing theo ví dụ policy | Điều cần xác minh |
| --- | --- | --- |
| **Invoice failed, dịch vụ vẫn active trong grace** | Có thể **giữ recurring commitment** | Hợp đồng, entitlement và policy Finance |
| **Đã hết grace, subscription chấm dứt hiệu lực** | **0** từ effective end | Timestamp thật, không dùng request time |
| **Cancel requested 20/10, effective 15/11** | **Vẫn có MRR 01/11** | Scheduled end chưa có hiệu lực tại cutoff |
| **Pause billing/service, commitment tạm dừng** | Thường **0 hoặc trạng thái riêng** theo contract | Có quyền hưởng dịch vụ và nghĩa vụ thanh toán không |
| **Pause chỉ tạm dừng nhắc thanh toán** | Có thể vẫn **MRR > 0** | Không tự xóa MRR vì paused flag |
| **Free trial chưa paid** | **0** | Trial start không đồng nghĩa New MRR |
| **One-time credit/refund** | Thường không đổi MRR contract | Tách credit note và recurring discount |
| **Recurring price reduction từ 25/10** | Giảm MRR tại closing | Giá recurring mới và effective_at |

Trong bài, các event hợp lệ theo **contract state** mới được đưa vào MRR; cash collection là báo cáo khác. Nếu công ty dùng **paid-invoice-based MRR**, phải công bố đó là một **định nghĩa vận hành khác**, không giả vờ so ngang với committed MRR của công ty khác.

## 24. Upgrade/downgrade giữa tháng và proration

Ví dụ tài khoản ở gói **2 triệu/tháng** đầu tháng, upgrade ngày **16/10** lên **3 triệu/tháng**:

- MRR opening = **2 triệu**.
- MRR closing = **3 triệu**.
- Expansion MRR trong snapshot bridge = **+1 triệu/tháng**.
- Invoice tháng 10 có thể gồm pro-rated difference khác **1 triệu**, tùy số ngày, timezone, tax, invoice schedule và policy.

Nếu plan tăng giá scheduled **01/11 00:00** đúng bằng closing cutoff nhưng snapshot hợp đồng closing đại diện **trước event 01/11**, movement tháng 10 vẫn là **0**; thay đổi nằm trong tháng 11.

**Không đặt event vào kỳ dựa trên created_at** khi contract effective_at khác. Một lệnh upgrade tạo ngày 28/09 nhưng chỉ có hiệu lực 10/10 là movement của tháng 10 theo contract trên.

## 25. Recurring discount và incentive: ghi net hay gross MRR?

Ví dụ gói có list price **5 triệu/tháng**, recurring discount **1 triệu/tháng trong 6 tháng**:

\[
MRR_{\mathrm{net}}=5-1=\boxed{4\ \text{triệu/tháng}}
\]

trong khoảng discount có hiệu lực, theo metric net committed MRR của bài.

Khi discount hết hiệu lực và khách tiếp tục hợp đồng ở **5 triệu/tháng**, tăng MRR **+1 triệu** có thể được phân loại **Expansion** theo movement endpoint. Nhưng nó là **price/discount-driven expansion**, không hẳn upsell hay tăng số seats.

Trong báo cáo chuyên sâu nên tách **price increase, discount expiry, upsell, seat expansion** bên dưới mục Expansion nếu các trường nguyên nhân đáng tin cậy. Điều này giúp tránh diễn giải “sales upsell tốt lên” khi thay đổi chỉ do coupon hết hạn.

**Không cộng giá gross 5 triệu vào MRR rồi trừ recurring discount ở hệ thống invoice riêng nhưng lại coi 5 triệu là net MRR**. Một metric phải chốt gross/net consistency.

## 26. Currency và FX translation không phải expansion sản phẩm

Nếu có thuê bao USD, EUR và VNĐ, doanh nghiệp có thể:

- **Phân tích local-currency MRR:** giữ recurring contract rate trong chính currency, tránh biến động FX.
- **Báo converted reporting-currency MRR:** dùng một FX policy có version; có thể chuyển đổi tại opening và closing bằng một tỷ giá cố định hoặc tỷ giá tại từng thời điểm.

Ví dụ độc lập: một line có contract **100 USD/tháng** không đổi. Nếu tỷ giá báo cáo VNĐ từ **25.000 lên 26.000 VNĐ/USD**, equivalent MRR theo tỷ giá mỗi kỳ chuyển từ 2,5 triệu lên 2,6 triệu VNĐ dù **khách không upgrade**.

Không ghi +0,1 triệu vào **customer Expansion** nếu đó chỉ là FX translation. Khi công ty quy đổi bằng tỷ giá từng snapshot, waterfall cần một mục **FX translation** riêng hoặc một bridge **constant-currency** song song:

\[
MRR_{end}^{reporting}
=MRR_{start}^{reporting}
+\Delta MRR_{\mathrm{operational}}
+\Delta MRR_{\mathrm{FX}}
+\Delta MRR_{\mathrm{correction/reclassification}}
\]

trong phạm vi và quy tắc đã chốt. Các ví dụ cơ bản của bài **không có FX** nên bridge 6 thành phần là đủ. Không tự gộp FX/reclassification vào New hoặc Expansion chỉ để cân số.

## 27. MRR đo tại snapshot, còn realized recognized revenue là flow

Một account đóng MRR **6 triệu/tháng** từ 16/10 có thể:

- MRR đầu 01/10 = **0**.
- MRR cuối 01/11 = **6 triệu/tháng**.
- New MRR trong bridge = **+6 triệu/tháng**.
- Revenue recognized cho dịch vụ **16–31/10** có thể **nhỏ hơn 6 triệu**, tùy accounting period và service delivery.
- Invoice tháng 10 có thể là prorated amount, hoặc bill trước một chu kỳ dài.

Vì vậy, **số New MRR +6 không phải “doanh thu thêm 6 triệu trong tháng 10”**. Để đối soát kế toán, cần một cầu nối riêng giữa recurring contract schedule, billings, cash, deferred revenue và recognized revenue theo chính sách Finance.

Một hệ thống phân tích có thể duy trì đồng thời hai metric **MRR run-rate** và **recognized subscription revenue** miễn rằng tên, timestamp, scope và nguồn được mô tả chính xác.

## 28. MRR âm có ý nghĩa gì?

**Account MRR âm** thường là lỗi dữ liệu hoặc biểu diễn không phù hợp trong hợp đồng chỉ số đang dùng: recurring contractual entitlement có thể xuống 0, nhưng không phải mức âm do refund/credit note.

**MRR movement âm** là bình thường: Contraction −5 và Churn −21 trong ví dụ. Nên lưu:

- **MRR opening/closing account**: số không âm, đơn vị VNĐ/tháng.
- **Signed delta**: closing−opening, có thể âm.
- **Churn/contraction magnitude**: số dương ở các cột định lượng nguyên nhân, nhưng trừ khi làm waterfall.

Một recurring rebate lớn hơn giá plan có thể tạo bill âm do credit; cần hỏi Finance metric net recurring MRR có được xuống âm không. Trong bài, **vi phạm này cần kiểm tra**, không âm thầm clip mọi dữ liệu về 0 vì clip có thể giấu lỗi pricing.

## 29. MRR đối soát là một identity, không phải giả thuyết nhân quả

Với cùng một tập canonical accounts và state snapshots:

\[
\sum_{a}\left(MRR_{a,end}-MRR_{a,start}\right)
=\sum_aMRR_{a,end}-\sum_aMRR_{a,start}.
\]

Khi phân loại mọi account thành đúng một movement:

\[
\boxed{\Delta MRR
=New+Reactivated+Expansion-Contraction-Churn.}
\]

Đây là **đẳng thức kế toán của một decomposition đã chốt**, không phải kết quả kiểm định thống kê. Nếu reconciliation delta khác 0, nguyên nhân có thể là số âm bị đảo dấu, missing account, join fanout, currency conversion hoặc các movement chưa phân loại.

**Không suy “chiến dịch làm tăng MRR 13 triệu” chỉ từ New MRR +13**: New MRR ghi nhận các account mới tại closing, không cho biết họ sẽ đăng ký hay không nếu không chạy chiến dịch. Đánh giá causal campaign lift cần nhóm phản thực, assignment và outcome tương ứng.

## 30. Thiết kế bảng dữ liệu tối thiểu để đối soát được

Một thiết kế dữ liệu có thể kiểm toán nên tách ba lớp:

| Lớp | Grain | Trường và kiểm tra quan trọng |
| --- | --- | --- |
| **Subscription line as-of snapshot** | billing_account_id + subscription_line_id + snapshot_cutoff | monthly_normalized_mrr, recurring discount, currency, active_paid, effective_from/to, price version |
| **Canonical billing account history** | billing_account_id + history cutoff | prior-paid flag, first-paid-at, merge map, history completeness |
| **Lifecycle/price event journal** | stable event_id | occurred_at, effective_at, recorded_at, old/new price, source, reason, retry/correction flag |
| **Billing/invoice ledger** | invoice_line_id hoặc stable transaction ID | billings, taxes, credit, refund, payments, FX |
| **Recognized revenue ledger** | finance entry/period | revenue recognition, service period, adjustments |
| **Source completeness** | source × period × system | watermarks, backfill, duplicate counts, late events, version |

**Không JOIN trực tiếp raw invoice lines với raw subscription lines để cộng MRR**. Một account có ba invoices và hai subscription lines có thể tạo sáu hàng sau JOIN, nhân cả MRR. Tổng hợp **từng nguồn về grain phù hợp trước**.

MRR nên được tính từ **contract/entitlement recurring value**, còn invoice/revenue ledger dùng để **đối soát diễn giải kinh tế** và xác minh trạng thái, không thay thế nhãn MRR một cách tùy tiện.

## 31. Các quality gates trước khi giải thích “MRR tăng 4%”

| Gate | Điều kiện PASS | Nếu FAIL |
| --- | --- | --- |
| **Uniqueness** | Mỗi account × cutoff có đúng một aggregated MRR | Sửa dedup, không dùng COUNT DISTINCT che SUM |
| **Coverage** | Tất cả paid lines của hai cutoff có source COMPLETE | Không điền missing snapshot thành zero |
| **Time** | start/end và effective_at dùng timezone, nửa khoảng đã chốt | Quay lại build as-of state |
| **Contract value** | MRR normalized net recurring, không usage/tax/one-off | Tách giá gói và hóa đơn |
| **Status** | Paid entitlement, paused/dunning/cancel policy thống nhất | Gắn UNKNOWN hoặc audit |
| **History** | Known prior-paid cho account từ 0 lên >0 | Không tự gọi New khi mất history |
| **Identity** | Merge, replacement và multiple subscription lines đúng canonical account | Chặn fake churn/new |
| **FX** | Constant-currency hoặc FX translation tách riêng | Không đẩy FX vào expansion |
| **No negative level** | Account-level MRR ≥ 0 theo contract | Kiểm tra refund và allocation |
| **Movement partition** | Mỗi account thuộc chính xác một nhãn | Không double count gross flow |
| **Account bridge** | 10+3+2−2=13 | Tìm thiếu/duplicate accounts |
| **MRR bridge** | 100+13+7+10−5−21=104 | Xác định delta chưa phân loại |
| **Restatement policy** | Snapshot được chốt as-of, late corrections rõ | Không tự so dashboard khác version |

Không “tự làm cho khớp” bằng một dòng **Other** âm/dương không có giải thích. Nếu dùng **Other/FX/correction** là một component thật, phải có line-item evidence, owner, version và giải thích tại sao nó cần xuất hiện.

## 32. Sơ đồ dữ liệu: vì sao phải tính account-level trước

~~~mermaid
flowchart TD
    A["Contract & subscription lines"] --> B["Recurring net price, discount, status & FX rules"]
    B --> C["Opening snapshot: một MRR/account"]
    B --> D["Closing snapshot: một MRR/account"]
    H["Prior paid account history"] --> E["Join full list canonical accounts"]
    C --> E
    D --> E
    E --> F["Phân loại một movement/account: New, Reac, Expansion, Contraction, Churn, Stable"]
    F --> G["SUM opening, movements và closing"]
    G --> I{"Bridge residual = 0?"}
    I -->|"Không"| J["QA source completeness, ID, effective_at, FX và corrections"]
    J --> C
    I -->|"Có"| K["GRR, NRR, account retention, net new MRR"]
    K --> L["Readout và nguồn đối soát Finance"]
~~~

**Không nhầm “residual = 0” với “dữ liệu tuyệt đối đúng”**. Một lỗi source khiến giá opening và closing cùng bị nhân đôi vẫn có thể tạo bridge khớp. Cần cả independent checks với subscription truth, invoice/revenue facts, duplicate detection và account count.

## 33. SQL — dựng snapshot account-level rồi mới phân loại movement

Ví dụ **PostgreSQL-style**, giả định:

- **subscription_line_mrr_snapshots** có một dòng duy nhất trên **billing_account_id × subscription_line_id × snapshot_cutoff**, chứa net_committed_mrr_vnd và is_active_paid. Snapshot tại start phản ánh **trạng thái ngay trước những thay đổi có hiệu lực từ start**, tại end phản ánh trạng thái ngay trước end.
- **billing_account_paid_history** có một dòng trên billing_account_id, cờ ever_paid_before_start và history_complete_at_start. Đối với account mới K/L/M, cờ false và history complete; N/O true.
- **source_completeness_snapshot** có flags cho **toàn bộ source** (cả hai cutoff), được kiểm tra ở pipeline **trước** query. Nếu source incomplete phải chặn báo cáo, vì absence của một line không tự có nghĩa MRR bằng 0.
- Toàn bộ monetary fields đã chuẩn hóa về **VNĐ/tháng** theo cùng FX policy; account mapping đã canonicalized.

Query **không lấy invoices** làm MRR, **không nhân raw rows** khi join với lịch sử. Các khoản contraction/churn xuất dạng **magnitude dương** để cuối cùng trừ đúng một lần:

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS t0,
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS t1
),
per_account AS (
    SELECT
        s.billing_account_id,
        SUM(CASE
            WHEN s.snapshot_cutoff = p.t0
             AND s.is_active_paid IS TRUE
            THEN s.net_committed_mrr_vnd
            ELSE 0
        END) AS opening_mrr_vnd,
        SUM(CASE
            WHEN s.snapshot_cutoff = p.t1
             AND s.is_active_paid IS TRUE
            THEN s.net_committed_mrr_vnd
            ELSE 0
        END) AS closing_mrr_vnd
    FROM subscription_line_mrr_snapshots AS s
    CROSS JOIN params AS p
    WHERE s.snapshot_cutoff IN (p.t0, p.t1)
    GROUP BY s.billing_account_id
),
classified AS (
    SELECT
        a.billing_account_id,
        a.opening_mrr_vnd AS m0,
        a.closing_mrr_vnd AS m1,
        CASE
            WHEN a.opening_mrr_vnd < 0
              OR a.closing_mrr_vnd < 0
              THEN 'INVALID_NEGATIVE_LEVEL'
            WHEN a.opening_mrr_vnd = 0
             AND a.closing_mrr_vnd > 0
             AND h.history_complete_at_start IS DISTINCT
                 FROM TRUE
              THEN 'UNKNOWN_HISTORY'
            WHEN a.opening_mrr_vnd = 0
             AND a.closing_mrr_vnd > 0
             AND h.ever_paid_before_start IS TRUE
              THEN 'Reactivated'
            WHEN a.opening_mrr_vnd = 0
             AND a.closing_mrr_vnd > 0
             AND h.ever_paid_before_start IS FALSE
              THEN 'New'
            WHEN a.opening_mrr_vnd > 0
             AND a.closing_mrr_vnd = 0
              THEN 'Churn'
            WHEN a.opening_mrr_vnd > 0
             AND a.closing_mrr_vnd > a.opening_mrr_vnd
              THEN 'Expansion'
            WHEN a.opening_mrr_vnd > 0
             AND a.closing_mrr_vnd < a.opening_mrr_vnd
              THEN 'Contraction'
            WHEN a.opening_mrr_vnd = a.closing_mrr_vnd
              THEN 'Stable'
            ELSE 'UNCLASSIFIED'
        END AS movement
    FROM per_account AS a
    LEFT JOIN billing_account_paid_history AS h
      ON h.billing_account_id = a.billing_account_id
)
SELECT
    COUNT(*) AS n_accounts_in_union,
    COUNT(*) FILTER (WHERE m0 > 0)
        AS opening_paid_accounts,
    COUNT(*) FILTER (WHERE m1 > 0)
        AS closing_paid_accounts,
    SUM(m0) AS opening_mrr_vnd,
    SUM(m1) AS closing_mrr_vnd,
    SUM(CASE WHEN movement='New' THEN m1 ELSE 0 END)
        AS new_mrr_vnd,
    SUM(CASE WHEN movement='Reactivated' THEN m1 ELSE 0 END)
        AS reactivated_mrr_vnd,
    SUM(CASE WHEN movement='Expansion' THEN m1-m0 ELSE 0 END)
        AS expansion_mrr_vnd,
    SUM(CASE WHEN movement='Contraction' THEN m0-m1 ELSE 0 END)
        AS contraction_mrr_magnitude_vnd,
    SUM(CASE WHEN movement='Churn' THEN m0 ELSE 0 END)
        AS churn_mrr_magnitude_vnd,
    COUNT(*) FILTER (WHERE movement='New') AS new_accounts,
    COUNT(*) FILTER (WHERE movement='Reactivated') AS reactivated_accounts,
    COUNT(*) FILTER (WHERE movement='Churn') AS churn_accounts,
    COUNT(*) FILTER (
        WHERE movement IN (
            'INVALID_NEGATIVE_LEVEL',
            'UNKNOWN_HISTORY',
            'UNCLASSIFIED'
        )
    ) AS invalid_or_unknown_accounts
FROM classified;
~~~

### 33.1. Những điều SQL phải kiểm tra ngoài kết quả

**SQL này không tự kiểm chứng mọi giả định dữ liệu.** Bắt buộc có:

1. **Unique billing_account_id × subscription_line_id × snapshot_cutoff**: nếu line bị lặp, SUM opening/closing cao giả.
2. **Lịch sử complete:** nếu cờ ever_paid false vì mất dữ liệu, New bị thổi phồng. Query chỉ chặn trường hợp cờ history_complete không true.
3. **Không bỏ account chỉ xuất hiện ở opening:** account churn phải còn trong per_account với closing=0; khi source COMPLETE và line đóng không hiện ở closing, tổng CASE tự cho 0.
4. **Không bỏ account chỉ xuất hiện ở closing:** New/Reactivated vẫn có trong per_account.
5. **Nguồn có đủ coverage ở cả hai cutoff**; một snapshot bị mất nguyên một batch không được hiểu là hàng loạt churn.
6. **Không dùng max subscription MRR ở mức account** khi có nhiều lines; cần SUM contract values đã chuẩn hóa.
7. **Không dùng chung paid history với trial history**: ever_paid chỉ true khi đã paid thật theo contract.
8. **Gate invalid_or_unknown_accounts = 0** trước khi tin movement; nếu không, tổng delta hai snapshot có thể đúng nhưng New/Reactivated decomposition thiếu.
9. **Đối soát phần còn lại**: \(\mathrm{Closing}-\mathrm{Opening}-\mathrm{New}-\mathrm{Reactivated}-\mathrm{Expansion}+\mathrm{Contraction}+\mathrm{Churn}=0\).
10. Nếu có FX translation/rounding/correction không phải các movement trên, phải **bổ sung component có lineage** hoặc chạy constant-currency view; không “nhét” vào expansion.

Nếu muốn xem từng account, giữ kết quả của CTE **classified** để kiểm tra dòng biến động A–O. Trong production cần lưu **snapshot version, run timestamp, source watermark và cost/price-policy version** để các kỳ báo cáo có thể tái lập.

## 34. Python — tái tạo đủ 15 billing accounts và phân loại MRR movement

Python dùng **pandas**, một dòng trên account. Dữ liệu khai báo **triệu VNĐ/tháng**, không phải VNĐ. Mã tự chứa, không yêu cầu file ngoài và **không được thực thi trong lượt biên soạn bài**.

~~~python
import numpy as np
import pandas as pd

# account_id, opening_MRR_million_VND, closing_MRR,
# has_ever_paid_before_opening
rows = [
    ("A", 20, 25, True),
    ("B", 16, 13, True),
    ("C", 14,  0, True),
    ("D", 12, 17, True),
    ("E", 10, 10, True),
    ("F",  8,  6, True),
    ("G",  7,  0, True),
    ("H",  6,  6, True),
    ("I",  4,  4, True),
    ("J",  3,  3, True),
    ("K",  0,  6, False),
    ("L",  0,  4, False),
    ("M",  0,  3, False),
    ("N",  0,  5, True),
    ("O",  0,  2, True),
]
accounts = pd.DataFrame(
    rows,
    columns=[
        "billing_account_id",
        "opening_mrr_m",
        "closing_mrr_m",
        "ever_paid_before_t0",
    ],
)
assert len(accounts) == 15
assert accounts["billing_account_id"].is_unique
assert (accounts[["opening_mrr_m",
                 "closing_mrr_m"]] >= 0).all().all()
assert not accounts["ever_paid_before_t0"].isna().any()

def movement_label(row):
    start = row["opening_mrr_m"]
    end = row["closing_mrr_m"]
    was_paid = row["ever_paid_before_t0"]
    if start == 0 and end > 0:
        return "Reactivated" if was_paid else "New"
    if start > 0 and end == 0:
        return "Churn"
    if start > 0 and end > start:
        return "Expansion"
    if start > 0 and 0 < end < start:
        return "Contraction"
    if start == end:
        return "Stable"
    raise ValueError("Invalid subscription MRR state")

accounts["movement"] = accounts.apply(
    movement_label, axis=1
)
accounts["delta_mrr_m"] = (
    accounts["closing_mrr_m"] - accounts["opening_mrr_m"]
)
assert accounts["opening_mrr_m"].sum() == 100
assert accounts["closing_mrr_m"].sum() == 104
assert accounts["delta_mrr_m"].sum() == 4

expected_counts = {
    "New": 3,
    "Reactivated": 2,
    "Expansion": 2,
    "Contraction": 2,
    "Churn": 2,
    "Stable": 4,
}
actual_counts = accounts["movement"].value_counts().to_dict()
assert all(
    actual_counts.get(k, 0) == v
    for k, v in expected_counts.items()
)
print(accounts)
~~~

**Ngữ nghĩa:** Có cờ prior-paid **True** ở N/O trong khi opening=0; đây là hai Reactivated, không phải New. Các tài khoản A–J có opening positive và True. Nếu cờ prior-paid thiếu trong dữ liệu thật, cần **UNKNOWN** thay vì tự coi False.

## 35. Python — bảng waterfall, NRR/GRR và logo churn

Tiếp nối DataFrame **accounts** đã tạo ở mục 34:

~~~python
import numpy as np

movement_signed = accounts.groupby("movement")[
    "delta_mrr_m"
].sum()
new_mrr = float(movement_signed.get("New", 0))
reac_mrr = float(movement_signed.get("Reactivated", 0))
expansion = float(movement_signed.get("Expansion", 0))
contraction = -float(
    movement_signed.get("Contraction", 0)
)
churn = -float(movement_signed.get("Churn", 0))
opening = float(accounts["opening_mrr_m"].sum())
closing = float(accounts["closing_mrr_m"].sum())

bridge = (
    opening + new_mrr + reac_mrr
    + expansion - contraction - churn
)
assert (opening, closing) == (100, 104)
assert (new_mrr, reac_mrr, expansion) == (13, 7, 10)
assert (contraction, churn) == (5, 21)
assert np.isclose(bridge, closing)
assert np.isclose(
    accounts["delta_mrr_m"].sum(),
    new_mrr + reac_mrr + expansion - contraction - churn
)

net_new_mrr = closing - opening
mrr_growth = net_new_mrr / opening
retained_existing_mrr = (
    opening + expansion - contraction - churn
)
nrr = retained_existing_mrr / opening
grr = (opening - contraction - churn) / opening
gross_mrr_churn = (contraction + churn) / opening
net_mrr_churn = (
    contraction + churn - expansion
) / opening
logo_churn_count = int(
    (accounts["movement"] == "Churn").sum()
)
opening_paid_count = int(
    (accounts["opening_mrr_m"] > 0).sum()
)
closing_paid_count = int(
    (accounts["closing_mrr_m"] > 0).sum()
)
logo_churn_rate = logo_churn_count / opening_paid_count
logo_retention = 1 - logo_churn_rate

assert np.isclose(net_new_mrr, 4)
assert np.isclose(mrr_growth, .04)
assert np.isclose(retained_existing_mrr, 84)
assert np.isclose(nrr, .84)
assert np.isclose(grr, .74)
assert np.isclose(gross_mrr_churn, .26)
assert np.isclose(net_mrr_churn, .16)
assert (opening_paid_count, closing_paid_count) == (10, 13)
assert (logo_churn_count, logo_churn_rate) == (2, .20)
assert np.isclose(logo_retention, .8)

print({
    "opening_MRR_million": opening,
    "new": new_mrr,
    "reactivated": reac_mrr,
    "expansion": expansion,
    "contraction_magnitude": contraction,
    "churn_magnitude": churn,
    "closing_MRR_million": closing,
    "net_new_MRR_million": net_new_mrr,
    "growth_rate": mrr_growth,
    "NRR": nrr,
    "GRR": grr,
    "gross_MRR_churn_rate": gross_mrr_churn,
    "net_MRR_churn_rate": net_mrr_churn,
    "logo_churn_rate": logo_churn_rate,
})
~~~

Không xem **NRR=84%** là xác suất một tài khoản individual giữ lại 84% doanh thu. NRR là tỷ số aggregate MRR của opening cohort, còn logo retention mới là **8/10** trong ví dụ.

## 36. Python — chênh lệch snapshot và gross event-flow

Một ví dụ **độc lập**, không cộng vào 15 tài khoản:

~~~python
import pandas as pd

# Q: mở 10, tăng +6 rồi giảm -4, cuối 12.
q_event = pd.DataFrame({
    "event": ["upgrade", "downgrade"],
    "signed_delta_mrr": [6, -4],
})
assert q_event["signed_delta_mrr"].sum() == 2
q_snapshot_delta = 12 - 10
assert q_snapshot_delta == 2
gross_expansion_event = q_event.loc[
    q_event["signed_delta_mrr"] > 0,
    "signed_delta_mrr",
].sum()
gross_contraction_event = -q_event.loc[
    q_event["signed_delta_mrr"] < 0,
    "signed_delta_mrr",
].sum()
assert gross_expansion_event == 6
assert gross_contraction_event == 4

# R: đã paid 8, tạm chấm dứt rồi lại paid 6.
r_events = [-8, 6]
assert sum(r_events) == -2
assert 8 + sum(r_events) == 6

# Snapshot-level R mở 8 đóng 6 = contraction magnitude 2;
# event-flow R có churn 8 và recovery 6.
print({
    "Q_snapshot_expansion": q_snapshot_delta,
    "Q_event_expansion": gross_expansion_event,
    "Q_event_contraction": gross_contraction_event,
    "R_snapshot_contraction": 8-6,
    "R_event_churn": 8,
    "R_event_recovery": 6,
})
~~~

**Cùng net delta không đảm bảo cùng gross movement categories.** Không gọi event-flow recovery của account R đang active ở opening là **Reactivated** trong snapshot waterfall theo quy tắc đã chốt; đó là một cách phân loại event riêng. Khi dùng số này cho NRR/GRR, phải nêu rõ đo **end-of-period installed base** hay **gross churn/recovery events**.

## 37. R base — đối chiếu độc lập 15 account, MRR bridge và retention

Code **R base** tự chứa, không cần cài package; tiền trong vector là **triệu VNĐ/tháng**. Mã được trình bày để người học tái lập, **không thực thi khi biên soạn**.

~~~r
account <- LETTERS[1:15]
opening <- c(20,16,14,12,10,8,7,6,4,3, 0,0,0,0,0)
closing <- c(25,13, 0,17,10,6,0,6,4,3, 6,4,3,5,2)
prior_paid <- c(rep(TRUE,10), rep(FALSE,3), TRUE, TRUE)

d <- data.frame(
  account, opening, closing,
  prior_paid, stringsAsFactors=FALSE
)
stopifnot(
  nrow(d) == 15,
  anyDuplicated(d$account) == 0,
  all(d$opening >= 0),
  all(d$closing >= 0),
  sum(d$opening) == 100,
  sum(d$closing) == 104
)

classify <- function(x0, x1, was_paid) {
  if (x0 == 0 && x1 > 0) {
    if (was_paid) return("Reactivated")
    return("New")
  }
  if (x0 > 0 && x1 == 0) return("Churn")
  if (x0 > 0 && x1 > x0) return("Expansion")
  if (x0 > 0 && x1 < x0) return("Contraction")
  if (x0 == x1) return("Stable")
  stop("Invalid MRR state")
}

d$movement <- mapply(
  classify,
  d$opening,
  d$closing,
  d$prior_paid,
  USE.NAMES=FALSE
)
d$delta <- d$closing - d$opening
movement_delta <- tapply(
  d$delta, d$movement, sum
)

new <- unname(movement_delta["New"])
reactivated <- unname(movement_delta["Reactivated"])
expansion <- unname(movement_delta["Expansion"])
contraction <- -unname(movement_delta["Contraction"])
churn <- -unname(movement_delta["Churn"])
stable <- unname(movement_delta["Stable"])
bridge <- sum(d$opening) + new + reactivated +
          expansion - contraction - churn

opening_accounts <- sum(d$opening > 0)
closing_accounts <- sum(d$closing > 0)
churn_accounts <- sum(d$movement == "Churn")
nrr <- (100+expansion-contraction-churn)/100
grr <- (100-contraction-churn)/100
gross_mrr_churn <- (contraction+churn)/100
net_mrr_churn <- (contraction+churn-expansion)/100

stopifnot(
  new==13,
  reactivated==7,
  expansion==10,
  contraction==5,
  churn==21,
  stable==0,
  bridge==104,
  sum(d$delta)==4,
  opening_accounts==10,
  closing_accounts==13,
  churn_accounts==2,
  isTRUE(all.equal(nrr, .84)),
  isTRUE(all.equal(grr, .74)),
  isTRUE(all.equal(gross_mrr_churn, .26)),
  isTRUE(all.equal(net_mrr_churn, .16))
)
print(d)
print(list(
  signed_delta_by_movement=movement_delta,
  opening_mrr=sum(d$opening),
  closing_mrr=sum(d$closing),
  net_new_mrr=sum(d$delta),
  NRR=nrr, GRR=grr,
  gross_mrr_churn_rate=gross_mrr_churn,
  net_mrr_churn_rate=net_mrr_churn,
  logo_churn_rate=churn_accounts/opening_accounts
))
~~~

Python và R cùng trả về **104 closing, +4 net new MRR, NRR84%, GRR74%**. Đây chỉ là sự nhất quán **trên dữ liệu giả định**; không chứng minh nguồn CRM/billing của công ty thật đã được đối soát.

## 38. Bảng readout nên đồng thời có MRR và số tài khoản

Một bảng tóm tắt MRR có ích cho Finance/Growth:

| Movement | **Số billing accounts** | **MRR signed (triệu VNĐ/tháng)** | Tỷ lệ trên opening MRR |
| --- | ---: | ---: | ---: |
| **New** | **3** | **+13** | **+13%** |
| **Reactivated** | **2** | **+7** | **+7%** |
| **Expansion** | **2** | **+10** | **+10%** |
| **Contraction** | **2** | **−5** | **−5%** |
| **Churn** | **2** | **−21** | **−21%** |
| **Stable** | **4** | **0** | **0%** |
| **Net movement** | Không cộng số account có ý nghĩa đơn nhất | **+4** | **+4%** |

Các tỷ lệ trên opening MRR là **contributions to period growth**, **không phải** tỷ trọng MRR cuối kỳ hoặc conversion rate. Ví dụ **New +13%** nói MRR New bằng 13% opening MRR, không có nghĩa 13% người dùng mới trả tiền.

Thêm các dòng tổng:

| KPI | Giá trị | Diễn giải |
| --- | ---: | --- |
| **Opening MRR** | **100 triệu** | Run-rate tại 01/10 theo contract |
| **Closing MRR** | **104 triệu** | Run-rate tại 01/11 theo contract |
| **MRR growth** | **+4%** | Total snapshot-to-snapshot |
| **Active paid accounts** | **10 → 13** | Count theo canonical billing account |
| **Opening cohort closing MRR** | **84 triệu** | Không gồm New và Reactivated |
| **NRR** | **84%** | Expansion bù một phần churn/contraction |
| **GRR** | **74%** | Không cộng expansion |
| **Logo churn** | **20%** | 2/10 opening accounts mất paid ở closing |
| **Gross MRR churn (incl. contraction)** | **26%** | (5+21)/100 |
| **Net MRR churn** | **16%** | (5+21−10)/100 |

Đây là cách một người quản lý biết rằng **tăng trưởng tổng dương** chưa đủ để bỏ qua **chất lượng giữ chân doanh thu từ khách hiện hữu**.

## 39. Báo cáo hiện trạng và cảnh báo mà không giả vờ có khoảng tin cậy

Nếu dữ liệu là **toàn bộ billing accounts của công ty tại hai mốc** và đã COMPLETE, MRR opening/closing là **các số xác định từ contract**, không phải sample estimates cần gắn 95% CI theo thói quen.

Thay vào đó, cần ưu tiên ba tầng bất định:

1. **Measurement uncertainty:** thiếu subscription lines, contract net price, failed webhook, FX, late corrections và account identity. Một bridge ra residual 0 **không tự loại trừ** tầng này.
2. **Definition sensitivity:** dùng committed MRR hay paid-invoice MRR; tính reactivation lúc nào, dunning/grace/churn trong kỳ ra sao, event-flow hay snapshot bridge. Các quy tắc khác nhau tạo **chỉ số khác nhau**.
3. **Forecast uncertainty:** nếu muốn dự đoán MRR tháng 11 hoặc churn tương lai, cần mô hình thời gian, cohort, seasonality, dunning behavior và out-of-time evaluation; không nhân tỷ lệ churn tháng 10 rồi gọi là forecast chắc chắn.

**Không tự gắn CI 95% vào MRR cuối kỳ 104 triệu khi nó là census của source đầy đủ.** Nếu muốn phân tích tác động chính sách giảm churn, randomization/sampling uncertainty của **incremental MRR effect** là vấn đề khác và cần thiết kế thích hợp.

## 40. Bài tập độc lập: tám tài khoản và một trường hợp quay lại

Đây là bộ dữ liệu **giả định độc lập**, không được cộng vào 15 tài khoản A–O ở ví dụ chính. MRR tính bằng **triệu VNĐ/tháng**, opening 01/09/2026 và closing 01/10/2026, quy tắc snapshot giống bài chính.

| Account | Opening MRR | Closing MRR | Paid history trước opening |
| --- | ---: | ---: | --- |
| **P** | **12** | **15** | Đang paid |
| **Q** | **9** | **7** | Đang paid |
| **R** | **8** | **0** | Đang paid |
| **S** | **6** | **6** | Đang paid |
| **T** | **5** | **5** | Đang paid |
| **U** | **0** | **4** | Chưa từng paid |
| **V** | **0** | **3** | Chưa từng paid |
| **W** | **0** | **2** | Từng paid nhưng inactive ở opening |

Giả định tất cả snapshots, account IDs, prices và history đã **COMPLETE**, không có FX, refunds hay double count. U, V là New nếu closing positive; W là Reactivated.

### Câu hỏi

1. Tính **opening MRR, closing MRR** bằng cách cộng các account tương ứng.
2. Phân loại mỗi account thành **New, Reactivated, Expansion, Contraction, Churn hoặc Stable** theo hai snapshot. Có bao nhiêu account trong từng loại?
3. Tính New, Reactivated, Expansion, Contraction magnitude, Churn magnitude; xác minh bridge và **net new MRR**.
4. Tính **MRR growth** trên opening MRR.
5. Đối soát **số active accounts opening → closing** và **logo churn rate**.
6. Tính **NRR**, **GRR**, **gross MRR churn rate** (bao gồm contraction) và **net MRR churn rate**.
7. Tính **closing MRR của riêng opening cohort** và đối soát với New+Reactivated để ra closing toàn công ty.
8. Một đồng nghiệp báo **win rate người dùng mới = New MRR/opening MRR**. Vì sao sai đơn vị?
9. **Tình huống thay thế độc lập trên đúng tám account, chỉ đổi R:** R mở đầu 8, churn về 0 trong tháng nhưng trước closing quay lại gói **6**, nên R có closing 6 thay vì 0. Giữ mọi account khác như cũ. Theo **snapshot bridge**, tính closing mới, Contraction, Churn, NRR, GRR và số account active closing.
10. Ở tình huống thay thế, nếu dùng **event-flow** với sự kiện R **Churn −8** rồi **Recovery +6**, vì sao gross churn khác snapshot bridge dù closing giống nhau? Viết phương trình signed event flow đầy đủ.
11. Giả sử U New +4 rồi churn −4 **trước closing** (một ví dụ khác, không áp vào bảng gốc). Theo snapshot U 0→0 sẽ đóng góp thế nào so với event-flow? Cần báo cáo nào để không bỏ mất lịch sử acquisition?
12. Viết readout 4–6 câu nêu opening/closing, movement bridge, NRR/GRR, bẫy snapshot-event và một hành động QA trước khi báo cáo Finance.

**Hãy tự giải trước khi xem đáp án.** Không gộp các tình huống thay thế cùng lúc khi chưa công bố cohort/case; giữ đơn vị **triệu VNĐ/tháng** nhất quán.

## 41. Tự đối chiếu bài tập

### 41.1. Opening và closing từ từng account

Opening MRR chỉ có P–T:

\[
12+9+8+6+5
=\boxed{40\ \text{triệu VNĐ/tháng}}.
\]

Closing:

\[
15+7+0+6+5+4+3+2
=\boxed{42\ \text{triệu VNĐ/tháng}}.
\]

Delta = **+2 triệu**, không phải tổng tất cả invoices phát hành trong tháng.

### 41.2. Phân loại không trùng account

| Movement | Account | MRR movement (triệu VNĐ/tháng) |
| --- | --- | ---: |
| **Expansion** | P: 12→15 | **+3** |
| **Contraction** | Q: 9→7 | **−2** |
| **Churn** | R: 8→0 | **−8** |
| **Stable** | S: 6→6, T: 5→5 | **0** |
| **New** | U: 0→4, V: 0→3 | **+7** |
| **Reactivated** | W: 0→2, từng paid | **+2** |

Số account: **Expansion 1, Contraction 1, Churn 1, Stable 2, New 2, Reactivated 1**; tổng **8**.

### 41.3. Waterfall và net new MRR

\[
\boxed{
Closing=40+7+2+3-2-8
=42.
}
\]

\[
\boxed{
NetNewMRR=7+2+3-2-8
=+2\ \text{triệu VNĐ/tháng}.
}
\]

Một cách đối soát: tổng các movement tăng **7+2+3=12**; tổng mức giảm **2+8=10**; **12−10=+2**.

### 41.4. MRR growth

\[
\frac{42-40}{40}
=\boxed{+5\%}.
\]

Tăng trưởng tổng dương không nói riêng nhóm mở đầu giữ được bao nhiêu MRR.

### 41.5. Số active accounts và logo churn

Ở opening có **P,Q,R,S,T = 5** paid accounts. Closing có **P,Q,S,T,U,V,W = 7** paid accounts.

\[
\boxed{7=5+2_{\mathrm{New}}+1_{\mathrm{Reactivated}}-1_{\mathrm{Churn}}}.
\]

Logo churn opening cohort:

\[
\boxed{1/5=20\%}.
\]

Logo retention opening cohort là **4/5 = 80%**. Không gọi 7/5 = 140% là logo retention.

### 41.6. NRR, GRR, gross/net MRR churn

\[
NRR=\frac{40+3-2-8}{40}
=\frac{33}{40}
=\boxed{82{,}5\%}.
\]

\[
GRR=\frac{40-2-8}{40}
=\frac{30}{40}
=\boxed{75\%}.
\]

\[
GrossMRRChurn=\frac{2+8}{40}
=\boxed{25\%}.
\]

\[
NetMRRChurn=\frac{2+8-3}{40}
=\boxed{17{,}5\%}.
\]

Chỉ **MRR bị churn hẳn** là 8/40 = **20% opening MRR**, khác gross churn có thêm contraction. Đây là sự khác nhau về **tử số**, không phải phép tính sai.

### 41.7. Closing MRR của opening cohort

P+Q+R+S+T cuối kỳ:

\[
15+7+0+6+5
=\boxed{33\ \text{triệu VNĐ/tháng}}.
\]

\[
33+7_{\mathrm{New}}+2_{\mathrm{Reactivated}}
=\boxed{42}.
\]

Vậy opening cohort mất ròng **7 triệu MRR** từ **40 xuống 33**, trong khi new/reactivated đóng thêm **9 triệu** để công ty tăng ròng **2 triệu**.

### 41.8. New MRR/opening MRR không phải conversion rate

\[
7/40=17{,}5\%.
\]

Đây có thể được gọi là **contribution of New MRR as % opening MRR**, không phải “17,5% người dùng mới chuyển đổi”. Conversion rate cần **số account trả tiền mới / số eligible trials/signups/leads** với t0, population và kỳ theo dõi thống nhất; không thể lấy số tiền chia số tiền để ra tỷ lệ chuyển đổi người dùng.

### 41.9. R churn rồi quay lại 6 triệu trước closing — snapshot bridge mới

Trong tình huống **thay thế**, chỉ đổi R: **8→6**, các account khác giữ nguyên. R được phân loại **Contraction 2** theo hai snapshots, không còn Churn cuối kỳ.

| Thành phần | MRR signed mới (triệu VNĐ/tháng) |
| --- | ---: |
| Opening | **40** |
| New U/V | **+7** |
| Reactivated W | **+2** |
| Expansion P | **+3** |
| Contraction Q và R | **−4** |
| Churn cuối kỳ | **0** |
| **Closing mới** | **48** |

\[
\boxed{
40+7+2+3-4=48.
}
\]

**NRR mới:**

\[
\frac{40+3-4}{40}
=\boxed{97{,}5\%}.
\]

**GRR mới:**

\[
\frac{40-4}{40}
=\boxed{90\%}.
\]

**Số account paid closing mới = 8** vì R lại positive. Logo churn của opening cohort tại closing = **0/5 = 0%**, theo snapshot definition. MRR growth thay thế = \((48-40)/40=\boxed{20\%}\).

Đừng gộp kết quả 48 với bảng gốc closing42: đây là **một tình huống thay thế**, không phải cùng một run có hai kết quả.

### 41.10. Event-flow của R trong tình huống thay thế

Theo lifecycle event-flow có thể ghi **Churn R −8** rồi **Recovery R +6**. Cùng các event khác:

\[
\boxed{
40+7_{\mathrm{New}}
+2_{\mathrm{Reactivated\ W}}
+3_{\mathrm{Expansion\ P}}
-2_{\mathrm{Contraction\ Q}}
-8_{\mathrm{Churn\ R}}
+6_{\mathrm{Recovery\ R}}
=48.
}
\]

Ở đây **event churn gross = 8**, còn **snapshot churn = 0** vì account R vẫn positive tại closing. Snapshot tính R là **Contraction 2**, trong khi event-flow có **Churn −8 và Recovery +6**.

Khi trình bày **NRR/GRR theo snapshot**, dùng **97,5%/90%**. Nếu muốn đo **gross churn events**, có thể báo event churn8 riêng, nhưng **không gắn nó lên GRR snapshot như cùng một phép đo**.

### 41.11. U New rồi Churn trước closing

Micro-case độc lập: U opening0, vào paid4 rồi chấm dứt về0 trước closing:

- **Snapshot U:** \(0\to0\), Stable/No change về MRR, **net movement 0**.
- **Event-flow U:** **New +4** và **Churn −4**, **net 0**.

Nếu cập nhật U=0 vào bảng gốc tám account, closing toàn cohort giảm từ **42 xuống 38**, và snapshot bridge chỉ còn New của V=+3. Nhưng đây là **bảng giả định mới**, không phải kết quả bài chính hoặc tình huống R đã quay lại.

Để không bỏ mất acquisition events trong tháng, cần **new paid activations, trial-to-paid events và gross intramonth churn report** riêng, cùng một **snapshot MRR bridge** để giải thích closing run-rate.

### 41.12. Readout mẫu

> “Ở tám billing accounts giả định, MRR đầu kỳ là **40 triệu VNĐ/tháng** và cuối kỳ **42 triệu**, tăng ròng **+2 triệu (+5%)**. Phân rã gồm **New +7, Reactivated +2, Expansion +3, Contraction −2 và Churn −8**, đối soát chính xác với MRR cuối. Tuy nhiên, opening cohort chỉ còn **33/40 triệu MRR (NRR 82,5%)**, còn **GRR 75%**, nên additions đang bù phần doanh thu mất từ khách hiện hữu. Nếu R churn rồi quay lại trước closing, bridge snapshot đổi thành **48 triệu MRR** và R chỉ là contraction ròng, trong khi event-flow vẫn ghi churn/recovery nội kỳ. Trước khi công bố cho Finance, cần xác nhận recurring contract state, prior-paid history, effective dates, subscription-ID migrations và phương pháp snapshot/event decomposition đã chốt.”

## 42. Kiểm tra nguyên nhân khi bridge không khớp

Giả sử dashboard báo closing MRR **104**, opening100, nhưng tổng movement lại **+6**. Residual:

\[
\mathrm{Residual}
=104-[100+6]
=\boxed{-2\ \text{triệu VNĐ/tháng}}.
\]

Không nên tạo một dòng “miscellaneous −2” không có nguồn. Một quy trình audit:

1. **Xác nhận opening/closing từ cùng source version**, normalized recurring value và cùng timezone.
2. **Chọn một account-grain view**, xét cả accounts có mặt chỉ ở một cutoff; check duplicates và negative levels.
3. So \(\mathrm{m1-m0}\) theo từng account với signed movement đã phân loại; ưu tiên kiểm tra top absolute differences.
4. Kiểm tra **event effective_at vs created_at**, planned changes vào tháng sau, backdated corrections và payment retry.
5. Kiểm tra source completeness: missing snapshot có thể tạo churn giả; missing account history gây New/Reactivated sai.
6. Kiểm tra plan migration, subscription line replacement, account merge, recurring discount và proration.
7. Nếu multi-currency, tính constant currency và riêng **FX translation**; không biến FX thành expansion.
8. Khi xác định nguyên nhân, sửa transformation hoặc thêm **movement category có lineage**, rồi tái chạy reconciliation.
9. Khóa báo cáo với metric version, snapshot hash/revision, owner Finance/Data và lịch restatement.

**Residual = 0 là điều kiện cần cho bridge, nhưng chưa đủ để chứng nhận mọi giá trị đúng.** Cần kiểm tra logic MRR độc lập với contract/revenue ledger và count paid accounts; nếu có cùng một lỗi nhân đôi ở cả hai snapshot, residual vẫn có thể bằng 0.

## 43. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| **MRR = tiền thu tháng này** | Annual prepay tạo spike giả | Phân biệt monthly run-rate, billings, cash |
| **MRR = recognized revenue** | Sai timing accounting | Revenue recognition ledger riêng |
| **Giá plan 12 tháng tính nguyên vào MRR** | MRR phóng đại 12× trong ví dụ flat | Normalize theo số tháng phù hợp |
| **Cộng one-time setup fee** | MRR tăng không lặp lại | Recurring committed only |
| **Cộng usage overage không cam kết** | MRR phụ thuộc consumption | Usage revenue báo riêng |
| **Đưa VAT vào net MRR** | Sai contract scope | Chốt tax-exclusive metric |
| **Dùng invoice prorated làm MRR** | MRR phụ thuộc ngày invoice | Dùng recurring rate effective |
| **Không trừ recurring discount** | Net MRR bị thổi phồng | Net committed price theo effective period |
| **Trừ một lần credit note thành contraction MRR** | Nhầm adjustment với recurring price change | Phân loại recurring vs one-time |
| **Failed payment = churn ngay** | Churn giả khi còn grace/entitlement | Finance subscription policy |
| **Cancel requested = effective churn** | Event ghi sai tháng | effective_at, không request_at |
| **Trial signup = New MRR** | Cộng free vào paid | Paid conversion effective |
| **New và Reactivated gộp tùy ý** | Giấu win-back và sai new acquisition | Prior-paid history đầy đủ |
| **MRR đầu/cuối không cùng currency rule** | FX nhìn như expansion | Constant currency hoặc FX bridge riêng |
| **Một account nhiều line = nhiều account** | Logo count/churn sai | Aggregate lines theo canonical account |
| **Subscription ID migration = churn + new** | Tăng gross movements giả | Identity/crosswalk as-of |
| **JOIN invoice lines với subscription lines** | MRR bị nhân | Aggregate tại grain trước khi join |
| **Không có snapshot = MRR 0** | Churn hàng loạt do outage | Source completeness gate |
| **Account history thiếu => New** | New MRR giả, Reac thấp | UNKNOWN và history QA |
| **Cộng cả contraction và churn của account 14→0** | Double count phần mất | Một classification/account/period |
| **Event +6/−4 gọi snapshot expansion +6** | Decomposition không so được | Chốt net endpoint vs gross event method |
| **Account 8→0→6 vẫn ghi churn snapshot8** | GRR/NRR không theo endpoint | Snapshot 8→6 là Contraction2 |
| **Account 0→3→0 làm closing New+3** | Closing overstated | Event flow +3−3; snapshot zero |
| **MRR growth = NRR** | Khách mới có thể bù existing churn | NRR chỉ opening cohort |
| **Logo retention = closing logos/opening logos** | Có New/Reac trong closing | Giữ opening cohort riêng |
| **Gross revenue churn = chỉ full churn** | Bỏ contraction nếu definition gồm nó | Nêu tử số rõ |
| **Tạo Other để ép residual về 0** | Giấu lỗi nguồn | Audit account-level residual |
| **Chỉ nhìn residual=0 để tuyên bố chính xác** | Lỗi đồng nhất vẫn lọt | Independent source/count QA |
| **Coi New MRR là incremental campaign revenue** | Không có phản thực | Causal experiment riêng |
| **Không version definition và cutoff** | Dashboard đổi khi refresh | Snapshot, policy, restatement log |
| **Dùng 104×12 như realized ARR năm tới** | Run-rate không phải forecast chắc chắn | Ghi ARR run-rate và uncertainty |

## 44. Mẫu báo cáo một trang gửi Finance, Product và Growth

| Trường | Kết quả trên dữ liệu giả định |
| --- | --- |
| **Đơn vị báo cáo** | billing account, VNĐ/tháng, net committed recurring |
| **Cửa sổ** | Opening 01/10/2026, Closing 01/11/2026; as-of report 15/11 |
| **Phương pháp** | Two-snapshot **net account movement**, không phải gross events |
| **Opening MRR** | **100 triệu VNĐ/tháng** |
| **New MRR** | **+13 triệu**, 3 accounts chưa từng paid |
| **Reactivated MRR** | **+7 triệu**, 2 accounts từng paid |
| **Expansion MRR** | **+10 triệu**, 2 opening paid accounts |
| **Contraction MRR** | **−5 triệu**, 2 opening paid accounts |
| **Churn MRR** | **−21 triệu**, 2 opening paid accounts |
| **Closing MRR** | **104 triệu VNĐ/tháng** |
| **Net New MRR** | **+4 triệu (+4%)** |
| **Opening cohort closing MRR** | **84 triệu** |
| **NRR / GRR** | **84% / 74%** |
| **Logo churn / retention** | **20% / 80%** |
| **Account bridge** | **10 + 3 + 2 − 2 = 13 active paid** |
| **Revenue recognized/cash** | **Không suy ra từ MRR bridge; đối soát riêng** |
| **FX/adjustments** | Không có trong giả định; nếu có tách component/version |
| **Residual** | **0** trên dữ liệu đối soát giả định |
| **Ưu tiên QA** | Prior-paid history, billing active state, cutoffs, annual normalization và refunds |
| **Quyết định gợi ý** | Điều tra churn/contraction opening cohort, kiểm chứng expansion bền vững trước khi scale |

Đoạn diễn giải mẫu:

> “MRR thuê bao net committed trong tháng 10/2026 tăng từ **100 lên 104 triệu VNĐ/tháng**, tương ứng **+4%**. Bridge theo account-level snapshots gồm **New +13, Reactivated +7, Expansion +10, Contraction −5 và Churn −21 triệu**, khớp MRR closing. Dù tổng tăng, nhóm khách active đầu kỳ chỉ còn **84 triệu MRR**, nên **NRR=84%** và **GRR=74%**; account logo churn là **2/10 (20%)**. Đây là chỉ số run-rate theo hợp đồng, **không** là tiền thu hoặc doanh thu kế toán tháng 10. Cần kiểm tra lý do C/G rời bỏ và B/F downgrade, đồng thời xác minh subscription status, đồng bộ cutoffs và prior-paid history trước khi ra quyết định ngân sách giữ chân.”

Đoạn này nêu **đúng mô hình MRR** và điểm cần xử lý, không tự diễn giải New MRR là lift nhân quả hoặc suy churn kỳ sau từ một tháng dữ liệu.

## 45. Checklist nghiệm thu MRR bridge trước khi phát hành

### 45.1. Metric contract và kế toán

- [ ] Có tiêu đề và định nghĩa **MRR net committed recurring** hoặc chính xác metric khác đang dùng.
- [ ] Chốt timezone, opening/closing cutoff, nửa khoảng effective dates và reporting as-of.
- [ ] **Billing account** là đơn vị chính, không đổi sang subscription ID/event count ở giữa phép tính.
- [ ] Một tài khoản nhiều subscription lines đã được SUM đúng, không nhân fanout.
- [ ] Monthly/quarterly/annual plans có normalization policy được kiểm tra.
- [ ] Recurring discounts được tính **đúng hiệu lực**, không trừ nhầm one-time credit.
- [ ] One-off setup fee, usage uncommitted, tax, deposit và payment retries không bị cộng vào MRR.
- [ ] MRR account opening/closing **không âm** theo contract; signed changes được giữ âm/dương đúng chiều.
- [ ] Currency và FX translation được xử lý nhất quán; nếu đổi tỷ giá, có component riêng.
- [ ] Phân biệt MRR run-rate với bookings, invoices, collected cash, deferred và recognized revenue.
- [ ] Không dùng invoice proration thay recurring rate.

### 45.2. Nguồn dữ liệu và lịch sử

- [ ] Source subscription/contract snapshots COMPLETE ở cả hai cutoff.
- [ ] Unique subscription line × cutoff, rồi unique **account × cutoff** sau aggregation.
- [ ] Có canonical billing account mapping và account merge/replacement policy.
- [ ] Paid history đủ để phân biệt **Never-paid New** và **Previously paid Reactivated**.
- [ ] Không tự biến UNKNOWN history thành New.
- [ ] Churn, pause, dunning, grace và scheduled cancellation được Finance xác nhận.
- [ ] Effective_at dùng để gán movement, không nhầm với created_at/ingested_at.
- [ ] Duplicate webhooks và sự kiện retry được khử theo stable business ID.
- [ ] Có nguồn/giải thích cho corrections và late events; lưu snapshot revision.
- [ ] Missing snapshot/account không tự được gán MRR 0 nếu source incomplete.
- [ ] Có independent reconciliation với contract truth và đủ nguồn billed/recognized revenue để giải thích bất thường.

### 45.3. Movement và retention

- [ ] Chỉ dùng **một movement label/account/kỳ** cho snapshot decomposition.
- [ ] New = opening0, closing positive, **chưa từng paid**.
- [ ] Reactivated = opening0, closing positive, **đã từng paid** trước opening.
- [ ] Expansion = opening positive, closing cao hơn opening.
- [ ] Contraction = opening positive, closing thấp nhưng còn positive.
- [ ] Churn = opening positive, closing0; không đồng thời ghi contraction cho chính account đó.
- [ ] Stable và zero–zero accounts có delta0, không làm tăng New MRR snapshot.
- [ ] Mỗi account chỉ được tính MRR opening/closing đúng một lần.
- [ ] Phương trình **Opening+New+Reactivated+Expansion−Contraction−Churn=Closing** PASS.
- [ ] Đã đối soát **Opening logo+New logo+Reactivated logo−Churn logo=Closing logo**.
- [ ] Nếu có residual, điều tra account-level thay vì chèn Other không rõ nguồn.
- [ ] NRR và GRR tính **trên opening active cohort**, không cộng New/Reactivated vào tử số retention.
- [ ] Logo churn/retention có đúng **opening paid denominator**.
- [ ] Churn MRR và gross MRR churn (gồm contraction) được ghi tên rõ.
- [ ] Không trộn gross event-flow churn/recovery với snapshot-defined churn/GRR/NRR.
- [ ] Có giải thích riêng nếu account churn rồi quay lại hoặc new rồi churn trong cùng tháng.

### 45.4. Diễn giải, quyết định và quản trị

- [ ] MRR growth, NRR, GRR, logo churn và các components hiển thị cạnh nhau.
- [ ] Dashboard ghi đơn vị **triệu VNĐ/tháng**, không gọi thành tiền đã thu trong tháng.
- [ ] MRR run-rate nhân 12 chỉ được gọi ARR run-rate, không là realized next-year revenue.
- [ ] Có bản giải thích expansion từ upsell/price/discount nếu nguồn nguyên nhân đủ tin cậy.
- [ ] Có chủ sở hữu data/Finance, source lineage, run ID, as-of và metric version.
- [ ] Restatement cũ/mới được ghi nhận, không thay số âm thầm khi refresh.
- [ ] Không dùng New MRR làm bằng chứng chiến dịch tạo tăng trưởng nhân quả nếu chưa có holdout.
- [ ] Nếu dự báo kỳ tiếp theo, có maturity, temporal validation, assumptions và uncertainty riêng.
- [ ] Có ngưỡng cảnh báo khi GRR/NRR hoặc churn thay đổi, không chỉ khi net MRR âm.
- [ ] Các tài khoản nhạy cảm, thông tin thanh toán và subscription events được bảo vệ theo quyền truy cập; báo cáo quản lý ưu tiên aggregation.
- [ ] Người đọc có thể đi từ waterfall tới **account-level deltas** để giải thích mọi khoản biến động.

## 46. Kết luận: giữ cả đẳng thức và câu chuyện kinh doanh

Một MRR bridge đáng tin phải có **hai đặc tính**:

1. **Đúng về kế toán dữ liệu**: cùng phạm vi recurring, cùng account, cùng currency, đúng effective time và identity; mọi account chỉ thuộc một lớp movement theo quy tắc, tổng biến động bằng closing−opening.
2. **Đúng về diễn giải quản trị**: nêu rõ dòng tăng đến từ New, Reactivated, Expansion; dòng giảm đến từ Contraction, Churn; tách GRR/NRR của **opening cohort** khỏi tăng trưởng toàn công ty và không gọi MRR là recognized revenue.

Trong ví dụ chính:

\[
\boxed{
100_{\mathrm{Opening}}
+13_{\mathrm{New}}
+7_{\mathrm{Reactivated}}
+10_{\mathrm{Expansion}}
-5_{\mathrm{Contraction}}
-21_{\mathrm{Churn}}
=104_{\mathrm{Closing}}
}
\quad \text{triệu VNĐ/tháng}.
\]

MRR tăng **4%**, nhưng **NRR 84%** và **GRR 74%** cho biết nhóm active đầu kỳ đang bị mất MRR đáng kể. Doanh nghiệp vẫn có thể tăng trưởng nhờ additions, song cần kiểm tra **chất lượng giữ chân, lý do downgrade, nguồn expansion** và sự khác biệt giữa **MRR snapshot** với **gross events trong tháng**.

**Ghi nhớ:** **Đối soát MRR không chỉ là làm cho phép cộng bằng nhau.** Hãy xác minh state, effective time, paid history, currency và grain; giữ các thành phần tăng/giảm đúng dấu; phân biệt **stock recurring run-rate với tiền/dịch vụ đã ghi nhận**; luôn đặt **MRR growth cạnh NRR, GRR và logo churn**. Khi cần kiểm chứng một chiến dịch hoặc chính sách làm thay đổi MRR, dùng **thiết kế nhân quả riêng**, không suy tác động chỉ từ waterfall.
