# Tính GRR và NRR trên cùng tập khách đầu kỳ và kiểm tra khách quay lại

Một doanh nghiệp cung cấp phần mềm thuê bao cho chủ tài sản thấy **tổng doanh thu định kỳ cuối tháng tăng**, dù một số khách cũ ngừng trả phí. Nhóm vận hành gọi đây là “retention tốt”; nhóm phân tích lại phát hiện **GRR và NRR đều dưới 100%**. Hai báo cáo có thể **đồng thời đúng**: doanh thu từ khách mới và khách từng rời bỏ quay lại có thể bù phần doanh thu bị mất ở **những khách đang trả phí đầu kỳ**, nhưng **không làm cho khả năng duy trì khách cũ tự động tốt lên**.

Muốn hiểu đúng tình hình, cần trả lời ba câu hỏi khác nhau:

1. **Tập khách đang trả phí tại thời điểm đầu kỳ giữ lại bao nhiêu doanh thu ở cuối kỳ?** Đây là câu hỏi của **Gross Revenue Retention (GRR)** và **Net Revenue Retention (NRR)**.
2. **Ai là khách quay lại?** Một khách đã rời đi **trước đầu kỳ** và tái đăng ký không thuộc tập khách đang trả phí đầu kỳ; một khách **có trả phí đầu kỳ**, tạm ngừng giữa kỳ rồi quay lại **trước cuối kỳ** vẫn thuộc tập khách đầu kỳ.
3. **Tổng MRR danh mục thay đổi ra sao?** Đây là câu hỏi có thêm khách mới, tái kích hoạt và các điều chỉnh khác; **không phải NRR**.

Bài **“Tính GRR và NRR trên cùng tập khách đầu kỳ và kiểm tra khách quay lại”** thuộc chương **Doanh thu thuê bao** của module **DATA_ANALYTICS**. Trong phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định, phân khúc, dự báo rồi đưa ra khuyến nghị có căn cứ. Vì vậy bài cung cấp một **metric contract**, một **bộ số xuyên suốt có người quay lại ở hai trạng thái khác nhau**, tính toán GRR/NRR, đối soát **MRR bridge**, SQL/Python/R tự chứa, kiểm tra dữ liệu, bài tập có lời giải và checklist.

*Toàn bộ tài khoản, trạng thái hợp đồng, thời gian và số tiền là **dữ liệu giả định** phục vụ học tập, không phải số liệu thực của tổ chức. Bộ số chính và bài tập độc lập **không được cộng lẫn nhau**.*

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa **opening paid customer cohort** cố định tại \(t_0\), không vô tình đưa khách mới hoặc khách quay lại từ quá khứ vào mẫu số retention.
2. Viết công thức GRR/NRR trên **cùng tập khách đầu kỳ**, cùng đơn vị customer/account, cùng MRR và cùng hai mốc.
3. Phân loại **churn, contraction, expansion, unchanged** từ thay đổi MRR ròng ở **cấp account**, không đếm một account nhiều lần.
4. Hiểu GRR **loại expansion**, NRR **gồm expansion của chính opening cohort**, và cả hai **loại new/reactivated MRR từ những account không thuộc opening cohort**.
5. Phân biệt **khách ngừng từ trước rồi quay lại** với **khách đang trả phí đầu kỳ, gián đoạn giữa kỳ rồi quay lại**.
6. Phân biệt **point-to-point snapshot retention** và **event-level churn/reactivation flows** để không trộn định nghĩa.
7. Tính **logo retention**, **tỷ lệ tái kích hoạt của dormant cohort**, **total MRR growth** và trình bày các chỉ số cạnh nhau.
8. Đối soát **annual-to-monthly normalization, recurring vs one-off, discounts, taxes, refunds và currency effects**.
9. Xử lý **canonical account identity**, nhiều subscriptions/plan items, thay ID, merger và customer hierarchy.
10. Biết tại sao missing closing snapshot **không đồng nghĩa MRR bằng 0**.
11. Viết **SQL PostgreSQL**, **Python pandas** và **R base** để tính và kiểm tra toàn bộ bridge.
12. Đọc retention theo segment/cohort, nêu giới hạn diễn giải nhân quả và đề xuất bước xác minh tiếp theo.

## 1. Cần phân biệt ba thước đo ngay từ đầu

| Câu hỏi | Chỉ số | Tập đo | Có tính khách mới trong kỳ? | Có tính khách quay lại đã mất trước đầu kỳ? |
| --- | --- | --- | --- | --- |
| Khách cũ giữ bao nhiêu doanh thu nếu không cộng phần tăng? | **GRR** | **Cùng khách có MRR dương ở \(t_0\)** | **Không** | **Không** |
| Khách cũ giữ bao nhiêu doanh thu nếu tính cả upsell/expansion của chính họ? | **NRR** | **Cùng khách có MRR dương ở \(t_0\)** | **Không** | **Không** |
| Tổng doanh thu định kỳ toàn danh mục tăng/giảm? | **Total MRR growth** | **Tất cả khách tại hai thời điểm** | **Có** | **Có** |
| Bao nhiêu khách cũ đầu kỳ vẫn trả phí cuối kỳ? | **Logo retention** | **Khách có MRR dương ở \(t_0\)** | **Không** | **Không** |
| Bao nhiêu khách đã ngưng từ trước được tái kích hoạt? | **Reactivation / win-back** | **Tập từng trả phí nhưng không trả tại \(t_0\)** | **Không, xét riêng** | **Có, trong chỉ số tái kích hoạt** |

Một vấn đề thường gặp là gọi \(MRR_{all,t_1}/MRR_{all,t_0}\) là **NRR**. Phép chia này có thể gồm khách mới và người quay lại, nên **không đo retention của một tập khách cố định**.

**Quy tắc lõi:** Chốt **cùng một mẫu số opening MRR** và **cùng một tập ID** cho GRR/NRR. Không sửa tập khách sau khi thấy ai churn hoặc ai quay lại.

### 1.1. “Khách” ở cấp nào?

Trong bài, **customer** là **canonical billing account**, không phải:
- Người dùng đăng nhập trong tài khoản doanh nghiệp.
- Một subscription item/module hoặc seat.
- Một hóa đơn.
- Một card thanh toán.
- Một booking giao dịch lẻ.
- Một CRM contact.

Một billing account có ba gói/module vẫn là **một khách** trong logo retention và trong bridge GRR/NRR cấp account. Nếu doanh nghiệp muốn retention **theo sản phẩm**, cần một metric riêng với grain \(account\times product\), không âm thầm chuyển từ account sang subscription line.

### 1.2. MRR ở đây nghĩa là gì?

**Monthly Recurring Revenue (MRR)** là doanh thu thuê bao định kỳ đã được **chuẩn hóa về một tháng** theo policy được chốt; không tự đồng nghĩa với:
- Tiền thu vào ngân hàng trong tháng.
- Tổng invoice gross phát hành.
- Doanh thu ghi nhận theo chuẩn kế toán ở tháng.
- GMV giao dịch trên marketplace.
- Tiền đặt cọc hoàn trả.
- Phí setup một lần.

Nếu gói 1.200.000 VND/năm và revenue contract cho phép quy đổi tuyến tính, MRR chuẩn hóa là **100.000 VND/tháng**, không phải 1.200.000 vào tháng thanh toán rồi 0 các tháng còn lại.

Trong ví dụ xuyên suốt, MRR được ghi bằng **triệu VND/tháng**, đều không âm, đã tách one-off fees và các pass-through amounts.

## 2. Metric contract: chốt thời điểm, tập khách và phiên bản dữ liệu

Ví dụ chính có hai snapshot:

| Trường | Quy định của bài |
| --- | --- |
| **\(t_0\)** | **2026-09-01 00:00 UTC** — trạng thái MRR *effective at* đầu tháng |
| **\(t_1\)** | **2026-10-01 00:00 UTC** — trạng thái MRR *effective at* cuối kỳ đo |
| **Kỳ được đánh giá** | Tháng 09/2026 theo khoảng nửa mở \([t_0,t_1)\) |
| **As-of data** | **2026-10-15 00:00 UTC**, giả định đủ sự kiện/điều chỉnh cho hai mốc |
| **Đơn vị customer** | Canonical billing account, mỗi account **một MRR tổng** tại mỗi snapshot |
| **Opening cohort \(C_0\)** | Tất cả account có \(MRR_i(t_0)>0\) |
| **Khách mới** | Account lần đầu được trả phí trong kỳ, chưa từng có MRR dương trước \(t_0\) |
| **Returning/reactivated** | Account từng trả phí trước \(t_0\), \(MRR(t_0)=0\), rồi \(MRR(t_1)>0\) |
| **Khách gián đoạn rồi quay lại trong kỳ** | Account \(MRR(t_0)>0\), có khoảng bằng 0 sau \(t_0\), cuối kỳ dương |
| **GRR convention** | Account-net snapshot retention, **cap ending MRR ở opening MRR** khi tính gross |
| **NRR convention** | Account-net snapshot retention, ending MRR của **đúng \(C_0\)** |
| **Currency** | VND, các số đã normalized, không phát sinh FX trong fixture |
| **Exclusions** | Setup fees, GMV, pass-through, tax, refundable deposits, trial không thu tiền |
| **Reactivation event metric** | Được báo **riêng** nếu cần phân tích các lần rời đi/quay lại giữa kỳ |

Các mốc `effective_at` và `data_as_of` khác nhau: snapshot trả lời **hợp đồng có hiệu lực ở thời điểm nào**; as-of là **ngày dữ liệu đủ chín để công bố**. Không thay thế snapshot cuối kỳ bằng “hóa đơn cuối cùng có sẵn” nếu không khớp trạng thái hiệu lực.

### 2.1. Tập khách đầu kỳ không được trôi theo dữ liệu cuối kỳ

Gọi:

\[
C_0=\left\{i:MRR_i(t_0)>0\right\}.
\]

Opening MRR:

\[
M_0=\sum_{i\in C_0}MRR_i(t_0).
\]

Ending MRR **của chính nhóm đó**:

\[
M_{1\mid0}=\sum_{i\in C_0}MRR_i(t_1).
\]

Tập \(C_0\) cố định theo \(t_0\), dù:
- Account churn cuối kỳ.
- Account downgrade/upgrade.
- Account tạm churn rồi quay lại trước \(t_1\).
- Account thay tên hoặc chuyển subscription plan.
- Khách mới tham gia trong tháng.
- Khách cũ từ trước \(t_0\) được tái kích hoạt trong tháng.

**Nếu \(M_0=0\), GRR và NRR không xác định**; không gán 0% hay 100% rồi diễn giải như retention hợp lệ.

### 2.2. Ba lớp cần giữ tách biệt

1. **Contract-state snapshot:** MRR tại \(t_0\) và \(t_1\).
2. **Event history:** Các lần start, cancel, lapse, renewal, pause, resume bên trong kỳ và lịch sử trước kỳ.
3. **Financial actuals:** Recurring revenue realized/recognized, cash payments, refunds và booking/usage theo kỳ.

GRR/NRR point-to-point dựa vào lớp 1; nhận diện **từng lần quay lại** cần lớp 2; đối chiếu unit economics thực tế cần lớp 3. Không nói một snapshot tóm tắt được toàn bộ hành trình.

## 3. Công thức GRR và NRR cấp account

Với mỗi \(i\in C_0\), đặt:
- \(m_{i0}=MRR_i(t_0)>0\).
- \(m_{i1}=\max(MRR_i(t_1),0)\), chỉ áp dụng khi closing snapshot **đầy đủ và MRR hợp lệ**, không dùng `max` để che dữ liệu âm lỗi.
- \(Churn_i=m_{i0}\) nếu \(m_{i1}=0\), ngược lại 0.
- \(Contraction_i=\max(m_{i0}-m_{i1},0)\) nếu \(0<m_{i1}<m_{i0}\), ngược lại 0.
- \(Expansion_i=\max(m_{i1}-m_{i0},0)\).

Ở **account-net snapshot convention**, mỗi account thuộc một loại churn, contraction, expansion hoặc unchanged.

\[
Churn=\sum_{i\in C_0}Churn_i,
\quad
Contraction=\sum_{i\in C_0}Contraction_i,
\quad
Expansion=\sum_{i\in C_0}Expansion_i.
\]

### 3.1. Gross Revenue Retention — không cộng expansion

\[
\boxed{
GRR=\frac{M_0-Churn-Contraction}{M_0}
}
\]

Có thể viết tương đương:

\[
GRR
=
\frac{\sum_{i\in C_0}\min(m_{i0},m_{i1})}
{\sum_{i\in C_0}m_{i0}}.
\]

**GRR không tăng nhờ upsell/expansion**, vì mỗi account được giữ tối đa phần MRR gốc của mình.

Với MRR không âm và scope hợp lệ:

\[
0\le GRR\le100\%.
\]

### 3.2. Net Revenue Retention — có expansion của opening cohort

\[
\boxed{
NRR=\frac{M_0-Churn-Contraction+Expansion}{M_0}
}
\]

Tương đương:

\[
NRR
=
\frac{\sum_{i\in C_0}m_{i1}}
{\sum_{i\in C_0}m_{i0}}.
\]

NRR có thể **vượt 100%** nếu expansion của khách đang trả phí đầu kỳ lớn hơn churn+contraction của chính tập đó. Nhưng NRR >100% **không đảm bảo số khách không giảm**.

### 3.3. Ba phép đối soát rất hữu ích

\[
\boxed{
M_{1\mid0}=M_0-Churn-Contraction+Expansion
}
\]

\[
\boxed{
NRR-GRR=\frac{Expansion}{M_0}
}
\]

\[
\boxed{
0\le GRR\le NRR
}
\]

Bất biến cuối chỉ dùng với nonnegative normalized MRR và convention trên. Nếu GRR > NRR, nên kiểm tra GRR đã cộng expansion nhầm, movement bị nhân đôi, hoặc định nghĩa account/period khác nhau.

### 3.4. Vì sao không trừ churn hai lần?

Một account đầu kỳ 80, cuối kỳ 0:
- **Churn =80**.
- **Contraction =0**.
- Không ghi thêm contraction 80.

Một account đầu kỳ 90, cuối kỳ 70:
- **Churn =0**.
- **Contraction =20**.

Một account đầu kỳ 120, cuối kỳ 150:
- **Expansion =30**.
- Không trừ contraction rồi cộng expansion ở cấp account net snapshot.

Đó là cách giữ **movement categories loại trừ nhau ở cấp account trong hai snapshot**.

## 4. Dữ liệu xuyên suốt: tám khách đầu kỳ và những người ngoài tập

Tất cả giá trị là **triệu VND MRR/tháng**. `Prior paid before t0` nghĩa là đã có lịch sử trả phí trước \(t_0\), không nhất thiết còn trả phí ở \(t_0\). Cột `Within-period zero gap` cho biết account từng về 0 sau \(t_0\) rồi trở lại dương trước \(t_1\), dựa trên event history hợp lệ.

| Account | MRR tại \(t_0\) | MRR tại \(t_1\) | Đã trả phí trước \(t_0\)? | Có gap về 0 trong kỳ? | Mô tả |
| --- | ---: | ---: | --- | --- | --- |
| **A** | **120** | **150** | Có | Không | Mở rộng seats/module |
| **B** | **90** | **70** | Có | Không | Thu hẹp subscription |
| **C** | **80** | **0** | Có | Không cần gắn gap | Ngừng trả cuối kỳ |
| **D** | **70** | **70** | Có | Không | Không đổi |
| **E** | **60** | **0** | Có | Không cần gắn gap | Ngừng trả cuối kỳ |
| **F** | **50** | **65** | Có | Không | Mở rộng gói |
| **G** | **40** | **30** | Có | Không | Giảm seats |
| **H** | **30** | **55** | Có | **Có** | Tạm về 0 giữa kỳ, rồi quay lại trước \(t_1\) |
| **I** | **0** | **45** | **Có** | Không áp dụng | Đã ngừng từ tháng 7, nay quay lại |
| **J** | **0** | **100** | **Chưa** | Không áp dụng | Khách hoàn toàn mới |
| **K** | **0** | **40** | **Chưa** | Không áp dụng | Khách hoàn toàn mới |
| **L** | **0** | **0** | Chưa | Không áp dụng | Chưa từng trả phí |
| **M** | **0** | **0** | **Có** | Không áp dụng | Đã ngừng từ trước, chưa quay lại |

**Opening cohort đúng:** \(C_0=\{A,B,C,D,E,F,G,H\}\), vì **chỉ A–H có MRR dương tại \(t_0\)**. Account I dù đã từng trả phí cũng **không** thuộc opening cohort kỳ này; J/K là khách mới nên cũng không thuộc. L/M không có MRR đầu kỳ, cuối kỳ vẫn 0.

### 4.1. Tình huống lịch sử cần đọc chính xác

- **H**: đầu tháng đang trả **30**; có một khoảng subscription MRR bằng 0 giữa tháng; trước cuối tháng khôi phục thành **55**. Trong phép tính point-to-point, H **thuộc \(C_0\)** và kết thúc cao hơn đầu **25**.
- **I**: trước \(t_0\) từng trả phí nhưng đã ngừng, đầu tháng **0**; trong tháng tái đăng ký **45**. I là **reactivated outside opening cohort**, không được đưa 45 vào NRR/GRR.
- **J/K**: chưa trả phí trước \(t_0\), đầu tháng 0, đến \(t_1\) trả phí lần đầu **100** và **40**. Đây là **new MRR**, không phải retention.
- **M**: thuộc nhóm từng trả phí nhưng đang inactive ở \(t_0\) và vẫn inactive ở \(t_1\); có ích khi tính **tỷ lệ quay lại của dormant cohort** nếu nhóm đủ điều kiện được chốt đầy đủ.
- **C/E**: cuối kỳ về 0; nếu event cho biết chính xác ngày churn thì có thể tính churn timing, nhưng không cần timing để xác định **point-to-point churn**.

### 4.2. Vì sao phải có cả snapshot và lịch sử?

Nếu chỉ thấy **H:30→55**, ta biết net expansion **+25**, **không thể biết** H từng gián đoạn và quay lại giữa kỳ. Nếu chỉ thấy **I:0→45**, ta chưa phân biệt được I là **new** hay **win-back** trừ khi kiểm tra lịch sử trước \(t_0\).

Nhận diện khách quay lại **không thể chỉ dựa vào \(MRR(t_0)=0,MRR(t_1)>0\)**: phải biết account đã từng trả phí hay chưa và đã ghép đúng canonical identity hay chưa.

## 5. Tính movement ròng trên tập khách đầu kỳ

Trong convention này, mỗi account mở đầu có **một loại movement ròng**.

| Account thuộc \(C_0\) | Opening | Closing | Phân loại net | Churn | Contraction | Expansion |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| A | 120 | 150 | Expansion | 0 | 0 | **30** |
| B | 90 | 70 | Contraction | 0 | **20** | 0 |
| C | 80 | 0 | Churn | **80** | 0 | 0 |
| D | 70 | 70 | Unchanged | 0 | 0 | 0 |
| E | 60 | 0 | Churn | **60** | 0 | 0 |
| F | 50 | 65 | Expansion | 0 | 0 | **15** |
| G | 40 | 30 | Contraction | 0 | **10** | 0 |
| H | 30 | 55 | Expansion, từng có gap | 0 | 0 | **25** |
| **Tổng \(C_0\)** | **540** | **440** | — | **140** | **30** | **70** |

### 5.1. Opening MRR

\[
M_0=120+90+80+70+60+50+40+30
=\boxed{540\text{ triệu VND}}.
\]

Có **8** paying accounts ở đầu kỳ.

### 5.2. Churn, contraction và expansion

\[
Churn=80_C+60_E=\boxed{140}.
\]

\[
Contraction=20_B+10_G=\boxed{30}.
\]

\[
Expansion=30_A+15_F+25_H=\boxed{70}.
\]

### 5.3. Cầu nối MRR của **cùng** opening cohort

\[
M_{1\mid0}
=540-140-30+70
=\boxed{440\text{ triệu VND}}.
\]

Kiểm tra bằng cộng trực tiếp:

\[
150+70+0+70+0+65+30+55
=\boxed{440}.
\]

Hai cách **phải khớp** trước khi tính retention. Nếu không khớp, khả năng cao có account trùng, mapping khác grain hoặc movement bị phân loại hai lần.

### 5.4. Đừng “chuyển” H ra ngoài cohort vì có gap

H đã có **MRR dương ở \(t_0\)**, nên **vẫn là account của \(C_0\)** trong cả GRR và NRR. Việc H tạm ngừng rồi khôi phục giữa kỳ là một sự kiện **bên trong hành trình**, không tự thay membership của opening cohort. NRR theo snapshot tính đúng **55** closing của H; GRR tính \(\min(30,55)=30\) vì không cộng 25 expansion.

Nếu reporting cần đếm **số lần churn/resume trong tháng**, hãy lập **event bridge riêng**. Không đổi định nghĩa snapshot movement âm thầm để kể thêm câu chuyện về những event ấy.


## 6. Tính GRR và NRR của tám khách đầu kỳ

### 6.1. Gross Revenue Retention

GRR giữ lại phần MRR gốc của mỗi account, không cộng expansion:

\[
GRR
=
\frac{M_0-Churn-Contraction}{M_0}
=
\frac{540-140-30}{540}
=
\frac{370}{540}
\approx\boxed{68{,}52\%}.
\]

Một cách đối chiếu trực tiếp theo account:

| Account | \(\min(MRR_0,MRR_1)\) — MRR giữ lại cho GRR |
| --- | ---: |
| A | **120** (không cộng 30 expansion) |
| B | **70** |
| C | **0** |
| D | **70** |
| E | **0** |
| F | **50** (không cộng 15 expansion) |
| G | **30** |
| H | **30** (không cộng 25 expansion) |
| **Tổng** | **370** |

\[
GRR
=
\frac{120+70+0+70+0+50+30+30}{540}
=
\frac{370}{540}.
\]

Nghĩa là tại cuối tháng, nhóm khách đang trả phí đầu tháng còn giữ lại tương đương **370/540 triệu MRR gốc**, nếu không dùng expansion ở một account để bù MRR mất ở account khác.

### 6.2. Net Revenue Retention

NRR cộng expansion của **chính A–H**:

\[
NRR
=
\frac{M_0-Churn-Contraction+Expansion}{M_0}
=
\frac{540-140-30+70}{540}
=
\frac{440}{540}
\approx\boxed{81{,}48\%}.
\]

Diễn giải: **540 triệu MRR đầu kỳ của tám account** còn **440 triệu ở cuối kỳ** sau churn, contraction và expansion của chính tám account ấy.

### 6.3. Khoảng cách GRR/NRR là expansion trong cohort

\[
NRR-GRR
=
\frac{70}{540}
\approx\boxed{12{,}96\text{ điểm phần trăm}}.
\]

Đây là **điểm phần trăm**, không phải “NRR cao hơn GRR 12,96% theo tỷ lệ tương đối”.

Ở bộ số này:
- Churn+contraction: **170 triệu**.
- Expansion: **70 triệu**.
- Net opening-cohort change: **−100 triệu**.
- GRR: **68,52%**.
- NRR: **81,48%**.

**Expansion có bù một phần khoản mất** nhưng chưa đủ để đạt NRR 100%. Không được nói “tăng trưởng tốt” chỉ vì A/F/H tăng, khi toàn cohort thực tế giảm ròng.

### 6.4. Vì sao không thể lấy MRR của I, J, K để nâng NRR?

I đóng **45 triệu**, J **100**, K **40** ở cuối kỳ, nhưng cả ba có **MRR(t0)=0**. Vì vậy:
- I **ngoài \(C_0\)** dù đã từng là khách cũ.
- J/K **ngoài \(C_0\)** vì mới trả phí.
- Không account nào được cộng closing MRR vào tử số NRR kỳ tháng 9.
- Không account nào được thêm vào mẫu số opening MRR của kỳ này.

Nếu cộng \(45+100+40=185\) vào tử số NRR và giữ denominator 540, báo cáo sẽ hiển thị \(625/540\approx115,74\%\); đó là **tỷ lệ tổng danh mục**, không phải NRR.

## 7. Logo retention: khách còn trả phí khác doanh thu giữ lại

**Logo retention** đếm account, không cộng trọng số MRR.

\[
LogoRetention
=
\frac{\#\{i\in C_0:MRR_i(t_1)>0\}}
{\#C_0}.
\]

Trong tám account A–H:
- Cuối kỳ vẫn trả phí: **A, B, D, F, G, H** — **6 account**.
- Cuối kỳ 0: **C, E** — **2 account**.

\[
LogoRetention=\frac{6}{8}=\boxed{75\%}.
\]

\[
LogoChurnRate=\frac{2}{8}=\boxed{25\%}.
\]

Đây là **logo churn theo snapshot điểm đầu–điểm cuối**. H không là lost logo tại \(t_1\), dù trong kỳ từng có khoảng về 0. Nếu dashboard muốn đo **số sự kiện hủy** hoặc **churned-at-any-time**, phải dùng một chỉ số sự kiện khác với mô tả rõ.

### 7.1. Ba thước đo khác nhau nhưng cùng đúng

| Metric | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| **Logo retention** | **75%** | Sáu trong tám account đầu kỳ còn trả phí cuối kỳ |
| **GRR** | **68,52%** | Giữ lại 370/540 MRR gốc không tính expansion |
| **NRR** | **81,48%** | Giữ lại 440/540 MRR đầu kỳ sau expansion |

Logo retention **không tự xác định** GRR/NRR vì mỗi account có MRR khác nhau. Mất một account 80 triệu không giống mất một account 10 triệu.

### 7.2. Logo retention có thể cao trong khi NRR thấp

Nếu giữ lại 99 khách nhỏ nhưng mất một khách mang phần lớn MRR, logo retention gần 99% mà NRR vẫn thấp. Ngược lại, một vài khách lớn expansion rất mạnh có thể khiến NRR >100% trong khi logo churn đáng kể.

Vì thế dashboard thuê bao nên có **cả logo count, opening/ending MRR, GRR và NRR**, cùng phân tích concentration và một số account lớn có tác động mạnh.

### 7.3. Người quay lại không tự làm logo retention cao hơn

I là **khách từng trả phí từ trước** nhưng tại đầu tháng không trả phí; I quay lại không làm tử số logo retention A–H từ 6 thành 7. Nếu tính \((6+1)/8=87,5\%\), ta đã đưa một **account ngoài mẫu gốc** vào tử số nhưng không vào mẫu số, tạo chỉ số sai định nghĩa.

**Logo retention và win-back rate phải được tính trên hai quần thể khác nhau**.

## 8. Hai dạng “khách quay lại” cần xử lý khác nhau

Nói “khách quay lại trong kỳ” chưa đủ. Cần biết **trạng thái tại đầu kỳ** và **lịch sử thanh toán**.

### 8.1. Nhóm một: đã ngừng **trước \(t_0\)**, tái kích hoạt trong kỳ

**I**:
- Từng trả phí trong quá khứ.
- Đã chấm dứt trước \(t_0\).
- MRR đầu kỳ **0**.
- MRR cuối kỳ **45**.

I là **reactivation outside the opening cohort**. Khoản **45 triệu**:
- Có vào **total ending portfolio MRR**.
- Có vào **reactivated MRR** riêng.
- **Không** vào GRR/NRR A–H.
- **Không** là true-new MRR theo định nghĩa first-ever paying account.

Nếu I bị gán một customer ID mới khi ký lại, muốn nhận diện đúng **reactivation** phải ghép về canonical account cũ; nếu không, có thể bị đếm nhầm thành khách hoàn toàn mới.

### 8.2. Nhóm hai: trả phí tại \(t_0\), gián đoạn rồi quay lại trong kỳ

**H**:
- Opening MRR **30**.
- MRR về **0** trong khoảng giữa kỳ.
- Closing MRR **55**.

H:
- **Có** trong opening cohort A–H.
- Contributes **30 MRR retained** vào GRR (cap ở opening 30).
- Contributes **55 MRR** vào NRR.
- Là **+25 account-net expansion** khi so snapshot.
- Có **in-period churn/resume event** nếu phân tích ledger sự kiện.

Không loại H ra khỏi \(C_0\) vì có gap. Nếu loại H, cả hai chỉ số sẽ đổi mẫu số theo một biến cố **xảy ra sau \(t_0\)**, làm retention sai.

### 8.3. Nhóm ba: khách mới lần đầu trả phí

**J/K**:
- Đầu kỳ chưa từng trả phí.
- Kết kỳ lần đầu có MRR **100** và **40**.
- Thuộc **new-logo MRR**, không phải reactivation.

Nếu hệ thống CRM có một bản ghi lead từ năm trước cho J nhưng J **chưa từng trả phí**, J vẫn là **first-ever paying account** khi trả phí lần đầu. “Từng là lead/người dùng miễn phí” khác “từng là khách trả phí”.

### 8.4. Nhóm bốn: đã ngừng từ trước và vẫn chưa quay lại

**M**:
- Có paid history trước \(t_0\).
- Opening 0, closing 0.
- Không thuộc \(C_0\).
- Không là khách mới hoặc reactivated trong kỳ.

M giúp xác định denominator của một **dormant cohort win-back rate** nếu tất cả account dormant hợp lệ được liệt kê và không thiếu lịch sử.

### 8.5. Sơ đồ logic phân loại

~~~text
Xét canonical account ở t0
           │
           ├── MRR(t0) > 0  ──► OPENING COHORT C0
           │                      │
           │                      ├── MRR(t1) = 0: churn tại cuối kỳ
           │                      ├── 0 < MRR(t1) < MRR(t0): contraction
           │                      ├── MRR(t1) = MRR(t0): unchanged
           │                      └── MRR(t1) > MRR(t0): expansion
           │
           └── MRR(t0) = 0  ──► NGOÀI C0
                                  │
                                  ├── MRR(t1) = 0: still inactive
                                  └── MRR(t1) > 0:
                                         │
                                         ├── ever paid before t0:
                                         │      reactivation / win-back
                                         └── never paid before t0:
                                                new paying customer

Bổ sung event history riêng:
Nếu account thuộc C0 có gap về 0 rồi quay lại trước t1,
giữ membership C0; đánh dấu "in-period resume event".
~~~

Sơ đồ này áp dụng cho account-level MRR không âm ở hai snapshot **đã được QA**. Nếu dữ liệu thiếu/không biết trạng thái, thêm nhánh **UNKNOWN/QUARANTINED**, không cố nhét vào \(MRR=0\).

## 9. Tỷ lệ tái kích hoạt và “khách quay lại” nên đo riêng

**Win-back rate** cần một quần thể có thể quay lại, được chốt trước kỳ:

\[
D_0=
\left\{
i:
MRR_i(t_0)=0
\text{ và }
\exists t<t_0:MRR_i(t)>0
\right\}.
\]

Với bài này, giả định **I và M là toàn bộ dormant accounts đủ điều kiện** (không có account lịch sử khác bị thiếu):

\[
D_0=\{I,M\},
\quad \#D_0=2.
\]

Trong kỳ:
- I quay lại và đóng MRR45.
- M vẫn inactive.

\[
WinBackRate
=
\frac{\#\{i\in D_0:MRR_i(t_1)>0\}}
{\#D_0}
=
\frac{1}{2}
=\boxed{50\%}.
\]

**Đây là ví dụ với mẫu 2 tài khoản**, không đủ để suy khả năng win-back bền vững hay khuyến nghị tăng ngân sách. Nếu lịch sử thực còn 200 dormant accounts mà truy xuất chỉ được I và M, mẫu số 2 là **sai**, không được dùng.

### 9.1. Reactivated MRR là bao nhiêu?

\[
ReactivatedMRR_{outside\ C_0}
=
\sum_{i\in D_0}MRR_i(t_1)
=\boxed{45\text{ triệu}}.
\]

Trong bài, MRR đầu kỳ của tất cả \(D_0\) là 0. Nhưng khoản 45 **chỉ thuộc cầu nối total portfolio MRR**, không thuộc GRR/NRR A–H.

### 9.2. Cần một biến riêng cho in-period resume event

Với H, có thể báo:

- **In-period resumes among \(C_0\):** **1** canonical account, H.
- **In-period gross reactivation amount:** Có thể là **55** ở lần từ 0→55 nếu event ledger áp dụng chính sách đó.
- **Account-net expansion theo hai snapshot:** **+25**.
- **Mức contribution H vào GRR numerator:** **30**.

Không cộng “55 reactivated” của H **thêm một lần** vào \(NRR\): closing H=55 đã nằm trong 440. Cũng không cộng H vào denominator của dormant win-back rate vì H **không dormant tại \(t_0\)**.

### 9.3. Tỷ lệ quay lại theo ngày hoạt động không phải win-back thuê bao

Một account có thể:
- Đăng nhập lại.
- Mở email.
- Truy cập dashboard.
- Đặt một booking.
- Thanh toán phí một lần.

Những hành động đó **không đồng nghĩa** subscription MRR trở lại dương. Nếu đo **product re-engagement**, hãy dùng tên và event definition riêng. Trong bài, **reactivation** đòi hỏi **recurring paid subscription hợp lệ**.

### 9.4. Cần phân biệt paid returning account với renewal

Duy trì gói đang hoạt động và gia hạn trước hạn **không** là win-back; đó là **renewal/continued subscription**. Nếu hợp đồng chưa bao giờ về 0 ở snapshot effective, một invoice renewal phát sinh chỉ là billing event, không có nghĩa account vừa churn rồi quay lại.

Một thời gian grace period vẫn được nhà cung cấp xem là subscription active? Khi đó định nghĩa **effective recurring MRR state** phải có quy tắc rõ trước khi gắn churn/reactivation.

## 10. Cầu nối MRR toàn danh mục: nơi khách mới và quay lại được tính

Tổng MRR tại \(t_0\) bằng **540**, vì mọi account ngoài A–H có MRR bằng 0. Ending MRR toàn danh mục gồm:

1. **Ending MRR của opening cohort:** **440**.
2. **Reactivated outside opening cohort I:** **45**.
3. **First-ever new paying J và K:** **100+40=140**.
4. L và M: **0**.

\[
MRR_{all,t_1}
=
440+45+140
=\boxed{625\text{ triệu VND}}.
\]

### 10.1. Cầu nối hai lớp — tránh trộn NRR và total growth

~~~text
MRR BRIDGE, THÁNG 09/2026 — TRIỆU VND/THÁNG

Opening paying accounts (A–H):                      540
  - Opening cohort churn (C,E)                     -140
  - Opening cohort contraction (B,G)                -30
  + Opening cohort expansion (A,F,H)                +70
                                                    ----
ENDING MRR CỦA CÙNG OPENING COHORT                  440

  + Reactivation outside cohort (I)                 +45
  + First-ever new paying MRR (J,K)                 +140
                                                    ----
TOTAL ENDING PORTFOLIO MRR                          625

GRR = 370 / 540 = 68,52%
NRR = 440 / 540 = 81,48%
Portfolio MRR growth = (625−540)/540 = +15,74%
~~~

### 10.2. Tăng trưởng MRR tổng toàn danh mục

\[
PortfolioMRRGrowth
=
\frac{625-540}{540}
=
\frac{85}{540}
\approx\boxed{+15{,}74\%}.
\]

Lưu ý:
- Existing-cohort net change: **−100**.
- New MRR: **+140**.
- Reactivated MRR outside \(C_0\): **+45**.
- Total net change: \(-100+140+45=\boxed{+85}\).

Một danh mục có thể **tăng tổng MRR 15,74%** dù **NRR chỉ 81,48%**. Đây chính là lý do cần **hai chỉ số khác nhau**, không làm đẹp NRR bằng cách trộn tiền khách mới/quay lại.

### 10.3. Đếm số paying logos toàn danh mục

Tại \(t_0\): có **8** paying accounts.

Tại \(t_1\):
- Từ A–H còn 6.
- I quay lại: +1.
- J/K mới: +2.

\[
PayingAccounts_{t_1}=6+1+2=\boxed{9}.
\]

Tổng paying-account count tăng từ 8 lên 9 (**+12,5%**) nhưng logo retention của opening cohort **vẫn 6/8=75%**.

### 10.4. Đây là growth bridge, chưa phải revenue recognized

MRR tại hai snapshot là **tốc độ doanh thu định kỳ chuẩn hóa tại thời điểm đó**. \(625-540=85\) là biến động **run-rate MRR**, không chứng minh doanh nghiệp đã **thu thêm 85 triệu tiền mặt trong tháng**, cũng không xác định chính xác phần revenue recognized trong 30 ngày. Annual prepayments, giữa-tháng activation, refunds, deferred revenue và proration phải được theo dõi ở các báo cáo kế toán phù hợp.

## 11. Sự kiện churn rồi quay lại trong kỳ: hai loại bridge khác nhau

H minh họa sự khác nhau giữa **đo trạng thái cuối kỳ** và **đếm mọi sự kiện giữa kỳ**.

### 11.1. Point-to-point account-net convention

H có:

\[
MRR_H(t_0)=30,\qquad MRR_H(t_1)=55.
\]

Với snapshot net movement:

\[
\Delta MRR_H=55-30=\boxed{+25}.
\]

Phân loại: **expansion +25**. GRR contribution của H là \(\min(30,55)=30\); NRR contribution của H là 55.

### 11.2. Event-level convention

Giả sử lịch sử hợp đồng có các thời điểm:

| Mốc | MRR của H sau sự kiện | Movement event |
| --- | ---: | ---: |
| **2026-09-01 00:00 UTC** | **30** | Opening state |
| **2026-09-10 00:00 UTC** | **0** | Churn event **−30** |
| **2026-09-25 00:00 UTC** | **55** | Resume/reactivation event **+55** |
| **2026-10-01 00:00 UTC** | **55** | Closing state |

Event ledger của H có **−30+55=+25**, khớp snapshot net change. Nhưng số liệu “gross events” khác: đã có **một churn event** và **một resume event**.

Nếu ghép với mọi account A–H, một **event-level movement bridge** minh họa là:

\[
M_{1\mid0}
=
540
-\underbrace{170}_{\text{C80+E60+H30 churn events}}
-\underbrace{30}_{\text{B20+G10 contraction}}
+\underbrace{45}_{\text{A30+F15 expansion}}
+\underbrace{55}_{\text{H resume}}
=\boxed{440}.
\]

Trong khi **point-to-point account-net bridge** là:

\[
540-140-30+70=\boxed{440}.
\]

Cả hai cân bằng **cùng ending MRR 440**, nhưng **các dòng movement mang nghĩa khác nhau**.

### 11.3. Không lấy churn của event bridge thế vào công thức snapshot GRR

Nếu dùng “churn170 từ event ledger” nhưng giữ contraction30 rồi tính \(GRR=(540-170-30)/540\), sẽ ra \(340/540=62,96\%\), **không phải GRR snapshot đã định nghĩa** (68,52%).

Tại sao? H đã khôi phục subscription trước \(t_1\). Snapshot GRR đo **giá trị MRR gốc vẫn còn cuối kỳ**, nên H đóng **30 retained MRR**. Event-level churn170 đang ghi một biến cố trung gian mà đã được **resume +55** sau đó bù lại. Không thể trộn hai bộ movement mà không có quy tắc chuyển đổi rõ.

**Nguyên tắc:** Chọn **đúng một convention cho từng metric**:
- GRR/NRR point-to-point từ \(MRR(t_0)\) và \(MRR(t_1)\) của \(C_0\).
- Churn/resume event counts và gross movement riêng cho hành vi trong kỳ.
- Tổng closing MRR phải **đối soát** từ cả hai nếu event ledger đầy đủ.

### 11.4. Event bridge có thể cần thêm các loại sự kiện

Trong thực tế có thể có:
- Pause/resume mà không tính là churn do grace-period policy.
- Scheduled downgrade/upgrade giữa tháng, rồi hoàn nguyên.
- Multiple subscriptions tạo gross expansion/contraction trong cùng account.
- Refund, credit adjustment làm invoice amount thay đổi mà MRR contract không thay đổi.
- Merger hoặc transfer giữa canonical accounts.
- FX-only movement.

Event-level reporting cần taxonomy phù hợp; không ép mọi event vào đúng bốn loại net snapshot. **Kết quả cuối kỳ giống nhau không chứng minh event taxonomy giống nhau**.

### 11.5. Khi nào nên báo cả hai?

Báo snapshot GRR/NRR khi hỏi **duy trì run-rate MRR tại hai mốc**. Báo event-level churn/resume khi hỏi:
- Có bao nhiêu lần khách ngừng/gia hạn lại?
- Khách ngừng bao lâu?
- Những chiến dịch win-back nào được sử dụng?
- Sự cố thanh toán có gây gián đoạn?
- Số lần pause/resume ảnh hưởng recognized revenue, support hoặc trải nghiệm ra sao?

Đặt tên rõ **“Point-in-time GRR/NRR”** và **“In-period churn/resume events”** để tránh người đọc nghĩ một số trừ thẳng vào số kia.


## 12. Account-level retention khác subscription-item retention

Một canonical account có thể trả phí cho nhiều module, nhiều workspace hoặc nhiều subscription items. Nếu tính GRR bằng cách cap **từng item** rồi cộng, kết quả có thể khác GRR **ở cấp account**.

### 12.1. Ví dụ độc lập: một khách thay cơ cấu sản phẩm

*Ví dụ P dưới đây **độc lập** với tài khoản A–M, không cộng vào tổng 540/625.*

| Product item của account P | Opening MRR | Closing MRR | Biến động |
| --- | ---: | ---: | ---: |
| Core module | **100** | **60** | −40 |
| Add-on module | **0** | **50** | +50 |
| **Tổng account P** | **100** | **110** | **+10** |

**Account-level GRR**, với cùng account P:

\[
GRR_{account,P}
=
\frac{\min(100,110)}{100}
=\boxed{100\%}.
\]

**Account-level NRR**:

\[
NRR_{account,P}
=
\frac{110}{100}
=\boxed{110\%}.
\]

Nếu **cap từng item**, gross retention item-level là:

\[
\frac{\min(100,60)+\min(0,50)}{100}
=\frac{60}{100}
=\boxed{60\%}.
\]

Đây là một **product/line-item retention metric khác**. Nó có thể hữu ích để biết core module bị giảm nhưng không được gọi là **GRR account-level** khi metric contract đã chọn customer=account. New add-on MRR ở **account cũ P** vẫn là expansion của opening account, **không phải new-customer MRR**.

### 12.2. Chuyển gói không tự tạo churn

Account P chuyển từ "Legacy Core" sang "New Core" với subscription ID mới. Nếu join chỉ theo `subscription_id`, hệ thống có thể thấy:
- Legacy subscription 100→0: churn100.
- New subscription 0→110: new110.

Nhưng ở grain **canonical account**, account P là **100→110**, tức **expansion10**. Nếu đang đo retention theo sản phẩm thì migration nên được đánh dấu và có rule riêng; nếu đo customer GRR, **không được làm mất identity** khi subscription item thay ID.

### 12.3. Một account có nhiều team/seats

Thêm 10 seats cho account A có thể nâng MRR A từ120 lên150. Trong account-level logo retention:
- Số paying logos của A **vẫn là 1**.
- Expansion A =30.
- Không có 10 new customers chỉ vì thêm seats.

Nếu một doanh nghiệp hoạt động dưới 5 billing entities độc lập, cần chính sách customer hierarchy rõ để xác định đó là 5 accounts hay 1 enterprise logo; không dùng lúc thì contact ID, lúc thì legal entity ID.

## 13. Canonical identity: một khách quay lại có thể mang ID mới

Nhận diện reactivation yêu cầu lịch sử trả phí **trên cùng khách có thực**. Đây thường là phần khó nhất của phân tích win-back, không phải phép chia GRR.

### 13.1. Các trường hợp cần phân biệt

| Tình huống | Có nên xem là new/returning? | Cách xử lý |
| --- | --- | --- |
| Account I đổi email rồi trở lại với cùng pháp nhân | **Returning**, nếu identity mapping được xác minh | Dùng canonical account ID |
| Account cũ đổi subscription ID khi nâng gói | **Không phải new logo** | Aggregate theo canonical account |
| Account bị migrate sang billing provider khác | **Không mặc định churn+new** | Mapping lịch sử trước và sau migration |
| Một doanh nghiệp tách thành hai pháp nhân | **Phụ thuộc contract** | Tạo policy split và restatement |
| Hai doanh nghiệp merge và billing chung | **Phụ thuộc contract** | Chọn unit nhất quán, bridge điều chỉnh |
| Người dùng của account A lập một account mới cho công ty khác | **Có thể new** | Xác minh legal/customer ownership |
| Một user tải lại app/đổi máy | **Không đủ bằng chứng trả phí mới** | Không suy customer identity từ device |
| Referral lead có từ trước nhưng chưa bao giờ trả phí | **New paying khi first-paid**, không là win-back | Dùng paid history, không lead history |
| Account đổi currency hoặc plan billing interval | Không nhất thiết churn | Normalize revenue và identity |

### 13.2. Không được “ghép ID” tùy tiện để đẹp chỉ số

Nếu thay đổi canonical mapping làm một churn event biến mất, cần nguồn xác minh: billing migration logs, legal entity mapping, contract transfer hoặc customer master được quản lý. Không ghép hai account vì cùng tên gần giống hoặc cùng số điện thoại chưa đủ bằng chứng.

Ngược lại, nếu mapping source chắc chắn đã lỗi dẫn đến churn+new giả, phải sửa theo rule có thể audit và **restate lịch sử** khi cần. Báo version của `canonical_customer_mapping` để người đọc hiểu tại sao số các kỳ cũ đổi.

### 13.3. Phạm vi customer hierarchy thay đổi là thay đổi metric

Một tổ chức có thể báo retention ở hai cấp:
- **Billing-account GRR/NRR:** Mỗi billing account là một khách.
- **Enterprise-group GRR/NRR:** Nhiều billing accounts thuộc một legal group được gom thành một khách.

Khi chuyển cấp:
- Số logos đổi.
- Net contraction và expansion có thể bù nhau bên trong group.
- GRR có thể đổi vì cap `min(opening, closing)` tại cấp khác nhau.

Vì vậy dashboard cần hiện **grain**, không chỉ tên “GRR”. Không so GRR ở account-level tháng trước với GRR ở enterprise-level tháng này rồi diễn giải biến động là churn thực.

### 13.4. History đủ dài để nhận diện win-back

Một bảng chỉ có 90 ngày giao dịch có thể gắn I là new nếu lần trả phí trước đó cách sáu tháng. Định nghĩa first-ever/returning yêu cầu:
- Lịch sử paid subscription phù hợp về thời gian.
- Dữ liệu đã migrate từ billing system cũ nếu có.
- Quy tắc archived/merged accounts.
- Cửa sổ lưu trữ được biết, với nhãn **unknown history** nếu không đủ.

**Không bao giờ xem “không tìm thấy trong bảng đang có” là “chưa từng trả phí trong đời”** nếu hệ thống không bảo đảm full history.

## 14. Chuẩn hóa MRR từ hợp đồng tháng, quý và năm

MRR là một **tốc độ doanh thu định kỳ normalized**, không phải số tiền thực nhận trong tháng.

### 14.1. Quy đổi các kỳ thanh toán

Với recurring contract amount \(P\) cho \(k\) tháng, nếu không có điều chỉnh khác:

\[
MRR=\frac{P}{k}.
\]

Ví dụ:
- Gói tháng **2,4 triệu VND/tháng** → MRR=**2,4 triệu**.
- Gói quý **9 triệu VND cho 3 tháng** → MRR=**3 triệu**.
- Gói năm **24 triệu VND cho 12 tháng** → MRR=**2 triệu**.

Với account A trong bộ số chính, có thể giả định giá annual recurring là:
- Opening annual recurring value **1.440 triệu VND/năm** → \(1.440/12=\boxed{120}\) triệu MRR.
- Closing annual recurring value **1.800 triệu VND/năm** → \(1.800/12=\boxed{150}\) triệu MRR.

Không được ghi toàn bộ **1.440 triệu** vào opening MRR chỉ vì invoice annual đã phát hành. Con số đó là **annual recurring contract amount**, không cùng đơn vị với các MRR monthly khác.

### 14.2. ARR và MRR: cần thống nhất definition

Trong trường hợp đơn giản, có thể dùng:

\[
ARR=12\times MRR.
\]

Nhưng những hợp đồng seasonal, usage-based, one-off, ramp pricing, early termination, recurring credit hoặc điều chỉnh lịch sử có thể khiến việc annualize không đủ đơn giản. Cần chỉ rõ:
- Contracted vs billed vs recognized recurring.
- Annualization policy với quarterly/yearly contracts.
- Effective date của recurring upgrade/downgrade.
- Trial, grace, suspended, canceled và past-due status.
- Các khoản có thật sự lặp lại theo hợp đồng hay không.

Không gọi tổng **invoice cash** của kỳ thành MRR.

### 14.3. Khuyến mại làm thay đổi MRR khi nào?

Giả sử một account có list price 100 triệu MRR nhưng được:
- **Giảm giá recurring trong hợp đồng** còn80 trong cả năm.
- Hoặc **voucher một lần** 20 triệu cho invoice đầu.
- Hoặc **credit memo do lỗi dịch vụ**.

Cách phản ánh trong MRR có thể khác:
- **Recurring contracted discount** thường tác động normalized recurring amount theo metric policy.
- **One-time voucher** thường không phải thay đổi run-rate recurring MRR nếu hợp đồng tháng sau vẫn100.
- **Credit/refund** do xử lý chất lượng không tự là contraction nếu subscription contract không đổi.

Cần đối soát **Finance recognized revenue** và **commercial recurring revenue policy**, không tự quyết mọi giảm tiền mặt là churn/contraction.

### 14.4. Proration giữa kỳ và snapshot state

Account nâng gói ngày 20/09. Có thể chỉ thu **phần tiền tỷ lệ ngày** trong tháng 9, nhưng tại \(t_1\) MRR mới là **full-month run-rate** của gói đã có hiệu lực. Vì thế:
- **Prorated invoice actuals** phục vụ accounting/cash collection.
- **MRR snapshot** phục vụ run-rate retention.

Không lấy invoice proration làm closing MRR nếu muốn GRR/NRR theo snapshot.

### 14.5. Currency và FX effect

Nếu account trả 100 USD MRR ở cả hai mốc, nhưng báo VND thay đổi chỉ do tỷ giá, đó không phải expansion số lượng sản phẩm. Có hai cách báo:
- **Reported-currency MRR retention** theo tỷ giá policy mỗi snapshot.
- **Constant-currency retention** quy đổi cùng FX baseline.

Cần giữ source currency, FX rate/version, và tách **FX-only movements** nếu quan trọng. Không thay đổi cách quy đổi giữa các kỳ mà tiếp tục gọi chênh là organic expansion.

## 15. Không phải mọi khoản tiền liên quan thuê bao đều được tính vào GRR/NRR

| Khoản mục | Có phải normalized recurring MRR? | Lý do |
| --- | --- | --- |
| Subscription fee cố định theo tháng | **Có**, nếu hợp lệ | Nghĩa vụ định kỳ |
| Phí annual recurring được chuẩn hóa 12 tháng | **Có**, theo policy | Không phụ thuộc tháng nhận cash |
| Gói seats tính phí lặp lại hàng tháng | **Có**, theo contract | Recurring quantity × recurring price |
| Add-on module trả phí định kỳ | **Có**, nếu đúng grain | Expansion/contraction của account |
| Setup/onboarding fee một lần | **Không** | One-off services |
| GMV khách thuê thanh toán cho chủ tài sản | **Không** | Thường không là doanh thu thuê bao |
| Refundable deposit | **Không** | Khoản có nghĩa vụ hoàn trả |
| Tax thu hộ | **Không** trong recurring net policy giả định | Không phải subscription revenue giữ lại |
| Usage charges không có cam kết recurring | **Tùy contract** | Có thể cần usage-based revenue metric riêng |
| Recurring minimum commitment | **Có thể có** | Định nghĩa contracted recurring floor |
| Voucher một lần | **Không tự điều chỉnh MRR** | Chỉ trừ theo policy riêng |
| Provider pass-through fees | **Không tự là MRR** | Phân loại theo agent/principal policy |
| Account quá hạn thanh toán nhưng subscription còn hiệu lực | **Tùy status policy** | Cần tách billed, collected, active contracted |
| Account canceled nhưng vẫn trong paid-through period | **Tùy effective date** | Trạng thái tại snapshot là căn cứ |

### 15.1. Negative MRR là cảnh báo chứ không phải “contraction cực lớn”

Trong công thức bài, normalized account MRR **không âm**. Nếu thấy \(MRR<0\):
- Có thể credit memo/refund đang bị trộn vào subscription snapshot.
- Có thể duplicate negative line do điều chỉnh hóa đơn.
- Có thể wrong currency conversion hoặc contract mapping.
- Có thể sổ sách phản ánh liability/credit balance, không phải negative recurring contract.

Cần **quarantine và sửa nguồn**, không tự dùng `ABS(MRR)` hoặc ép mọi âm thành 0 để làm GRR/NRR có vẻ hợp lệ. Đây là quy tắc QA, không phải lời khuyên che đi refund.

### 15.2. Định nghĩa “churn” phải dựa trên MRR effective state

Một hợp đồng không gia hạn vào 01/10 có thể thực tế hết hạn ở 00:00 \(t_1\). Nếu snapshot effective-at ở \(t_1\) cho MRR0, account churn trong phép đo này. Nếu kỳ sử dụng còn đến 15/10, MRR có thể vẫn dương tại \(t_1\) dù đã gửi email hủy trước đó. Điều quan trọng là **contract effective state**, không phải sự kiện nhấn nút hủy.

### 15.3. Tính đúng ở cấp account trước, rồi mới tính theo segment

Nên aggregate:
1. Subscription item histories.
2. Valid recurring components tại mỗi snapshot.
3. Normalized MRR từng account.
4. Canonical customer mapping.
5. Opening cohort \(C_0\).
6. Account-net movements.
7. GRR/NRR theo toàn bộ hoặc **segment được chốt ở \(t_0\)**.

Nếu nhóm theo current plan ở \(t_1\), những khách đã downgrade hoặc churn có thể bị xếp sang nhóm khác hoặc mất thông tin plan, tạo **post-outcome segmentation bias**.

## 16. Phân tích GRR/NRR theo phân khúc mà không đổi cohort

Để minh họa, giả sử **segment đã được chốt tại \(t_0\)**:
- **Enterprise:** A, B, C, D.
- **SMB:** E, F, G, H.

Hai nhóm **không giao nhau** và phủ hết tám opening accounts. I/J/K không được thêm vào segment retention dù có closing MRR dương.

### 16.1. Enterprise A–D

Opening:

\[
M_{0,Enterprise}
=120+90+80+70
=\boxed{360}.
\]

Ending của cùng accounts:

\[
M_{1,Enterprise}
=150+70+0+70
=\boxed{290}.
\]

Churn C80, contraction B20, expansion A30:

\[
GRR_{Enterprise}
=\frac{360-80-20}{360}
=\frac{260}{360}
\approx\boxed{72{,}22\%}.
\]

\[
NRR_{Enterprise}
=\frac{290}{360}
\approx\boxed{80{,}56\%}.
\]

Logo retention \(=3/4=\boxed{75\%}\).

### 16.2. SMB E–H

Opening:

\[
M_{0,SMB}
=60+50+40+30
=\boxed{180}.
\]

Ending:

\[
M_{1,SMB}
=0+65+30+55
=\boxed{150}.
\]

Churn E60, contraction G10, expansion F15+H25=40:

\[
GRR_{SMB}
=\frac{180-60-10}{180}
=\frac{110}{180}
\approx\boxed{61{,}11\%}.
\]

\[
NRR_{SMB}
=\frac{150}{180}
\approx\boxed{83{,}33\%}.
\]

Logo retention \(=3/4=\boxed{75\%}\).

### 16.3. Đối chiếu phân khúc

| Tại \(t_0\) | Opening accounts | Opening MRR | Ending MRR của cùng cohort | GRR | NRR | Logo retention |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Enterprise** | 4 | **360** | **290** | **72,22%** | **80,56%** | **75%** |
| **SMB** | 4 | **180** | **150** | **61,11%** | **83,33%** | **75%** |
| **Toàn bộ** | **8** | **540** | **440** | **68,52%** | **81,48%** | **75%** |

Enterprise có GRR cao hơn SMB nhưng NRR thấp hơn SMB, bởi **SMB expansion 40 trên opening180** tương đối lớn, trong khi Enterprise expansion30 trên opening360. Không thể gọi một segment “khỏe hơn toàn diện” chỉ từ một tỷ lệ.

### 16.4. Gộp tỷ lệ bằng opening-MRR weights, không lấy mean tùy tiện

\[
NRR_{all}
=
\frac{360\,NRR_{Enterprise}+180\,NRR_{SMB}}
{360+180}
=
\frac{290+150}{540}
=\boxed{81{,}48\%}.
\]

Bình quân không trọng số:

\[
\frac{80{,}56\%+83{,}33\%}{2}
\approx81{,}94\%,
\]

**không bằng** portfolio NRR 81,48%. Với GRR, bình quân không trọng số \( (72,22\%+61,11\%)/2\approx66,67\%\) cũng khác toàn bộ **68,52%**.

Điều này đặc biệt quan trọng nếu Enterprise có vài accounts rất lớn và SMB có nhiều accounts nhỏ: **tỷ lệ của mỗi segment không có quyền số bằng nhau về doanh thu**.

### 16.5. Nhãn segment sau kỳ không dùng để đánh giá cohort gốc

Giả sử account B downgrade từ Enterprise plan sang SMB plan giữa kỳ. Nếu gán B vào **SMB theo plan tại \(t_1\)**:
- Enterprise mất một account đang contraction.
- SMB nhận account với opening MRR90 từ nhóm khác.
- Hai segment không còn là **quần thể được chốt ở đầu kỳ**.

Một dashboard cho retention theo segment cần lưu **segment_at_t0**. Nếu muốn đo luồng chuyển plan, xây thêm **plan-migration matrix** riêng, không thay cohort segmentation.

### 16.6. Không xem chênh segment là hiệu ứng nhân quả

SMB NRR83,33% cao hơn Enterprise80,56% không có nghĩa chuyển account từ Enterprise sang SMB **làm NRR tăng**. Khách khác quy mô, nhu cầu, hợp đồng và giá; sample chỉ tám accounts. Phân khúc giúp đặt giả thuyết về churn/expansion, không tự giải thích nguyên nhân hoặc hiệu quả chính sách.


## 17. SQL PostgreSQL tự chứa: GRR, NRR, logo và reactivation

Đoạn SQL sau tạo **toàn bộ A–M từ `VALUES`**, không truy cập dữ liệu thật. MRR đơn vị **triệu VND/tháng**; các flag paid history và in-period gap đã được chuẩn hóa từ nguồn giả định. Nó tính:
- Opening cohort và retained MRR.
- Churn/contraction/expansion **ròng cấp account**.
- GRR/NRR và logo retention.
- New MRR, reactivated MRR, total MRR growth.
- Dormant-cohort win-back rate.

### 17.1. Query tính đủ cầu nối

~~~sql
-- PostgreSQL. Synthetic fixture; NOT a production source.
-- mrr0/mrr1 are explicit, QA-approved nonnegative normalized MRR.
-- Each row is a unique canonical billing account.
WITH
accounts(
    account_id, mrr0, mrr1,
    paid_before_t0, had_gap_in_period, segment_at_t0
) AS (
    VALUES
      ('A',120::numeric,150::numeric,TRUE,FALSE,'Enterprise'),
      ('B', 90::numeric, 70::numeric,TRUE,FALSE,'Enterprise'),
      ('C', 80::numeric,  0::numeric,TRUE,FALSE,'Enterprise'),
      ('D', 70::numeric, 70::numeric,TRUE,FALSE,'Enterprise'),
      ('E', 60::numeric,  0::numeric,TRUE,FALSE,'SMB'),
      ('F', 50::numeric, 65::numeric,TRUE,FALSE,'SMB'),
      ('G', 40::numeric, 30::numeric,TRUE,FALSE,'SMB'),
      ('H', 30::numeric, 55::numeric,TRUE,TRUE, 'SMB'),
      ('I',  0::numeric, 45::numeric,TRUE,FALSE,NULL::text),
      ('J',  0::numeric,100::numeric,FALSE,FALSE,NULL::text),
      ('K',  0::numeric, 40::numeric,FALSE,FALSE,NULL::text),
      ('L',  0::numeric,  0::numeric,FALSE,FALSE,NULL::text),
      ('M',  0::numeric,  0::numeric,TRUE,FALSE,NULL::text)
),
account_movements AS (
    SELECT
      account_id, mrr0, mrr1,
      paid_before_t0, had_gap_in_period, segment_at_t0,
      (mrr0 > 0) AS in_opening_cohort,

      CASE
        WHEN mrr0 > 0 AND mrr1 = 0 THEN mrr0
        ELSE 0::numeric
      END AS churn,

      CASE
        WHEN mrr0 > 0 AND mrr1 > 0 AND mrr1 < mrr0
          THEN mrr0 - mrr1
        ELSE 0::numeric
      END AS contraction,

      CASE
        WHEN mrr0 > 0 AND mrr1 > mrr0 THEN mrr1 - mrr0
        ELSE 0::numeric
      END AS expansion,

      CASE
        WHEN mrr0 > 0 THEN LEAST(mrr0, mrr1)
        ELSE 0::numeric
      END AS gross_retained_mrr,

      CASE
        WHEN mrr0 = 0 AND mrr1 > 0 AND paid_before_t0
          THEN mrr1
        ELSE 0::numeric
      END AS reactivated_mrr_outside_cohort,

      CASE
        WHEN mrr0 = 0 AND mrr1 > 0 AND NOT paid_before_t0
          THEN mrr1
        ELSE 0::numeric
      END AS first_new_mrr
    FROM accounts
),
totals AS (
    SELECT
      SUM(mrr0) FILTER (WHERE in_opening_cohort)
        AS opening_cohort_mrr,

      SUM(mrr1) FILTER (WHERE in_opening_cohort)
        AS ending_existing_mrr,

      SUM(gross_retained_mrr) AS gross_retained_mrr,
      SUM(churn) AS churn_mrr,
      SUM(contraction) AS contraction_mrr,
      SUM(expansion) AS expansion_mrr,

      SUM(reactivated_mrr_outside_cohort) AS reactivated_mrr,
      SUM(first_new_mrr) AS first_new_mrr,

      SUM(mrr0) AS opening_all_mrr,
      SUM(mrr1) AS ending_all_mrr,

      COUNT(*) FILTER (WHERE in_opening_cohort)
        AS opening_logos,
      COUNT(*) FILTER (
        WHERE in_opening_cohort AND mrr1 > 0
      ) AS retained_logos,

      COUNT(*) FILTER (
        WHERE mrr0 = 0 AND paid_before_t0
      ) AS dormant_start_count,
      COUNT(*) FILTER (
        WHERE mrr0 = 0 AND paid_before_t0 AND mrr1 > 0
      ) AS winback_count,

      COUNT(*) FILTER (
        WHERE in_opening_cohort
          AND had_gap_in_period
          AND mrr1 > 0
      ) AS opening_cohort_resume_count
    FROM account_movements
)
SELECT
  opening_cohort_mrr,
  ending_existing_mrr,
  gross_retained_mrr,
  churn_mrr,
  contraction_mrr,
  expansion_mrr,
  reactivated_mrr,
  first_new_mrr,
  opening_all_mrr,
  ending_all_mrr,

  ROUND(
    100 * gross_retained_mrr
    / NULLIF(opening_cohort_mrr, 0), 2
  ) AS grr_pct,

  ROUND(
    100 * ending_existing_mrr
    / NULLIF(opening_cohort_mrr, 0), 2
  ) AS nrr_pct,

  ROUND(
    100 * retained_logos::numeric
    / NULLIF(opening_logos, 0), 2
  ) AS logo_retention_pct,

  ROUND(
    100 * (ending_all_mrr - opening_all_mrr)
    / NULLIF(opening_all_mrr, 0), 2
  ) AS portfolio_growth_pct,

  ROUND(
    100 * winback_count::numeric
    / NULLIF(dormant_start_count, 0), 2
  ) AS winback_rate_pct,

  opening_logos, retained_logos,
  dormant_start_count, winback_count,
  opening_cohort_resume_count
FROM totals;
~~~

**Kết quả dự kiến:**

| Trường | Giá trị |
| --- | ---: |
| `opening_cohort_mrr` | **540** |
| `ending_existing_mrr` | **440** |
| `gross_retained_mrr` | **370** |
| `churn_mrr` | **140** |
| `contraction_mrr` | **30** |
| `expansion_mrr` | **70** |
| `reactivated_mrr` | **45** |
| `first_new_mrr` | **140** |
| `opening_all_mrr` | **540** |
| `ending_all_mrr` | **625** |
| `grr_pct` | **68,52** |
| `nrr_pct` | **81,48** |
| `logo_retention_pct` | **75,00** |
| `portfolio_growth_pct` | **15,74** |
| `winback_rate_pct` | **50,00** |
| `opening_logos` / `retained_logos` | **8 / 6** |
| `dormant_start_count` / `winback_count` | **2 / 1** |
| `opening_cohort_resume_count` | **1** |

Không dùng riêng dòng `winback_count=1` để suy chiến dịch win-back hiệu quả: fixture chỉ có hai dormant accounts và không có nhóm đối chứng.

### 17.2. Vì sao query dựa trên account rows thay vì invoice rows?

Một account có:
- Hai subscriptions.
- Ba invoice lines.
- Nhiều payments/refunds.
- Một migration event.

Nếu JOIN raw invoices với subscriptions và group theo account mà không aggregate đúng grain, MRR có thể bị **nhân lặp**, làm NRR/GRR sai dù công thức chia vẫn chạy. Query học tập ở đây đã bắt đầu ở **một dòng/canonical account**, nên không có fanout đó.

Trong production phải **chuẩn hóa MRR từ subscription items về account ở mỗi snapshot trước**, sau đó mới tính movement.

### 17.3. Query event riêng cho trường hợp H

Dưới đây là một **fixture SQL độc lập** cho chuỗi thời điểm của H. Nó cho thấy snapshot movement **+25** nhưng event log có churn **−30** và resume **+55**.

~~~sql
WITH
h_states(effective_at, mrr_after_event) AS (
    VALUES
      (TIMESTAMPTZ '2026-09-01 00:00:00+00',30::numeric),
      (TIMESTAMPTZ '2026-09-10 00:00:00+00', 0::numeric),
      (TIMESTAMPTZ '2026-09-25 00:00:00+00',55::numeric),
      (TIMESTAMPTZ '2026-10-01 00:00:00+00',55::numeric)
),
changes AS (
    SELECT
      effective_at,
      mrr_after_event,
      LAG(mrr_after_event) OVER (
        ORDER BY effective_at
      ) AS mrr_before
    FROM h_states
)
SELECT
  effective_at,
  mrr_before,
  mrr_after_event,
  mrr_after_event - mrr_before AS delta_mrr,
  CASE
    WHEN mrr_before > 0 AND mrr_after_event = 0
      THEN 'churn_event'
    WHEN mrr_before = 0 AND mrr_after_event > 0
      THEN 'resume_event'
    WHEN mrr_before IS NULL THEN 'opening_state'
    WHEN mrr_after_event > mrr_before THEN 'expansion'
    WHEN mrr_after_event < mrr_before THEN 'contraction'
    ELSE 'no_change'
  END AS event_type
FROM changes
ORDER BY effective_at;
~~~

Đây chỉ là phân loại trạng thái **qua các mốc đã liệt kê**. Nếu event source thiếu một lần pause/resume, không thể suy tất cả gross events đúng từ một vài snapshot. Với hai kỳ, tính điểm–điểm **từ dòng opening30 và closing55**; không cộng các dòng \(\Delta MRR\) của timestamp opening khi chưa có `mrr_before`.

## 18. SQL production: lịch sử trả phí và snapshot phải được đối soát trước

Khác với `VALUES` học tập, dữ liệu production thường có **subscription effective intervals** và các events hợp đồng. Khung sau minh họa đường đi nhưng **không thể chạy nguyên trạng nếu chưa thay bằng bảng dữ liệu thật** và xác nhận tính hợp lệ của các cột.

### 18.1. Tạo MRR account tại hai mốc theo hiệu lực

~~~sql
-- TEMPLATE, not executable without source tables.
-- Contract intervals must be normalized and non-overlapping
-- for each subscription_item_id before the join.
WITH
anchors(snapshot_at) AS (
    VALUES
      (TIMESTAMPTZ '2026-09-01 00:00:00+00'),
      (TIMESTAMPTZ '2026-10-01 00:00:00+00')
),
active_item_mrr AS (
    SELECT
      a.snapshot_at,
      s.canonical_account_id,
      s.subscription_item_id,

      -- monthly_recurring_mrr_vnd must ALREADY be normalized.
      s.monthly_recurring_mrr_vnd AS mrr
    FROM anchors a
    JOIN normalized_subscription_intervals s
      ON s.effective_from <= a.snapshot_at
     AND (
       s.effective_to IS NULL
       OR a.snapshot_at < s.effective_to
     )
    WHERE s.is_recurring = TRUE
      AND s.is_valid_contract_state = TRUE
),
per_account_per_snapshot AS (
    SELECT
      snapshot_at,
      canonical_account_id,
      SUM(mrr) AS account_mrr
    FROM active_item_mrr
    GROUP BY snapshot_at, canonical_account_id
)
SELECT *
FROM per_account_per_snapshot;
~~~

**Quan trọng:** Query trên tạo **chỉ những account có ít nhất một recurring item hợp lệ** tại mốc. Để gán zero cho account không còn active, cần **customer universe và source-completeness check**, sau đó mới LEFT JOIN và tạo trạng thái 0 xác minh.

Đừng làm `COALESCE(missing_account_mrr,0)` khi billing snapshot chưa chốt hoặc dữ liệu migrate thiếu. “Không tìm thấy row” có thể nghĩa là **0 thật**, cũng có thể là **lỗi ETL**.

### 18.2. Lịch sử win-back cần nhìn trước \(t_0\)

Một account ngoài \(C_0\) có \(mrr_0=0,mrr_1>0\) chưa đủ để gọi new. Muốn phân loại phải có một tín hiệu **ever-paid-before-\(t_0\)** hợp lệ, ví dụ từ bảng **verified historical paid intervals**, không từ current invoices.

~~~sql
-- TEMPLATE: history table MUST cover all relevant old systems.
WITH
paid_pre_t0 AS (
    SELECT DISTINCT canonical_account_id
    FROM verified_paid_history
    WHERE valid_paid_from
      < TIMESTAMPTZ '2026-09-01 00:00:00+00'
      AND ever_had_positive_recurring_mrr = TRUE
)
SELECT
  s.canonical_account_id,
  s.mrr0,
  s.mrr1,
  CASE
    WHEN s.mrr0 > 0 THEN 'opening_cohort'
    WHEN s.mrr0 = 0 AND s.mrr1 > 0
         AND h.canonical_account_id IS NOT NULL
      THEN 'reactivated_outside_cohort'
    WHEN s.mrr0 = 0 AND s.mrr1 > 0
         AND h.canonical_account_id IS NULL
      THEN 'first_new_candidate'
    ELSE 'inactive'
  END AS classification
FROM validated_account_mrr_snapshots s
LEFT JOIN paid_pre_t0 h
  ON h.canonical_account_id = s.canonical_account_id;
~~~

Nhãn `first_new_candidate` chỉ được xác nhận thành **first-ever new** nếu lịch sử **đủ coverage**, không bị giới hạn vào một billing system mới hoặc retention period quá ngắn. Nếu history thiếu, dùng **UNKNOWN_HISTORY** và dừng việc gán new/returning cho những account liên quan.

### 18.3. Chốt identity và snapshot trước khi phân loại event

Quy trình hợp lý:
1. Validate canonical account mapping và subscription item identity.
2. Dedup contract intervals, xử lý overlap, grace/pause và canceled status.
3. Normalize recurring components theo currency, billing cycle, discount policy.
4. Snapshot effective \(t_0,t_1\), chốt `data_as_of`.
5. Kiểm tra source completeness, quarantine unknown/negative MRR.
6. Xây tập account universe gồm all active at either endpoint và historical dormant eligible khi cần.
7. Tính account-level opening/closing MRR.
8. Chốt `C0`, tính GRR/NRR.
9. Phân loại outside-cohort new/reactivated bằng full historical paid evidence.
10. So sánh event ledger nếu muốn biết gap/resume/timing; không thay point-to-point movement.
11. Đối soát total portfolio bridge và Finance/contract snapshot.
12. Lưu metric version/query/as-of/owner, rồi mới công bố.

### 18.4. Điều gì xảy ra khi hai bản ghi cùng effective timestamp?

Nếu subscription system ghi hai updates cho cùng item với cùng `effective_at` (ví dụ cancel rồi renew trong một giao dịch), cần quy tắc **transaction ordering, revision ID và final-state precedence**. Không dùng `MAX(mrr)` hoặc `MIN(mrr)` để chọn trạng thái tùy tiện. Một status cuối đáng tin phải dựa trên source-of-truth hoặc chính sách deterministic được phê duyệt.

### 18.5. Không suy reactivation từ một thanh toán bất kỳ

Thanh toán khoản nợ cũ, credit card retry, phí setup một lần hoặc hoàn phí không tự cho MRR dương tại \(t_1\). Win-back chỉ xảy ra khi **contracted/billed recurring state** (theo metric contract đã chốt) trở lại dương.

Nếu contract phục hồi vào 05/10, account vẫn MRR0 tại snapshot 01/10. Không “kéo” reactivation sau t1 về tháng 9 để nâng total ending MRR hoặc NRR.


## 19. Python pandas: tính GRR/NRR, phân loại returner và đối soát bridge

Mã Python dưới **tự chứa A–M**, dùng Python 3 và `pandas`, không đọc file hay truy cập hệ thống sản phẩm. Nó mô phỏng **hai snapshot đã được QA** và một số flag paid-history/gap. Kết quả học tập có các `assert` để kiểm tra các con số đã tính tay.

~~~python
import math
import pandas as pd


# Đơn vị: triệu VND / tháng.
# Một dòng trên mỗi canonical billing account.
rows = [
    ("A", 120, 150, True,  False, "Enterprise"),
    ("B",  90,  70, True,  False, "Enterprise"),
    ("C",  80,   0, True,  False, "Enterprise"),
    ("D",  70,  70, True,  False, "Enterprise"),
    ("E",  60,   0, True,  False, "SMB"),
    ("F",  50,  65, True,  False, "SMB"),
    ("G",  40,  30, True,  False, "SMB"),
    ("H",  30,  55, True,  True,  "SMB"),
    ("I",   0,  45, True,  False, None),
    ("J",   0, 100, False, False, None),
    ("K",   0,  40, False, False, None),
    ("L",   0,   0, False, False, None),
    ("M",   0,   0, True,  False, None),
]

accounts = pd.DataFrame(
    rows,
    columns=[
        "account_id", "mrr0", "mrr1",
        "ever_paid_before_t0", "had_zero_gap", "segment_t0"
    ],
)

assert accounts["account_id"].is_unique
assert accounts[["mrr0", "mrr1"]].notna().all().all()
assert (accounts[["mrr0", "mrr1"]] >= 0).all().all()

# Chốt opening cohort CHỈ từ mrr0.
accounts["in_opening_cohort"] = accounts["mrr0"].gt(0)
is_opening = accounts["in_opening_cohort"]

# Point-to-point account-net movement, không cộng event trong kỳ.
accounts["churn"] = accounts["mrr0"].where(
    is_opening & accounts["mrr1"].eq(0), 0
)
accounts["contraction"] = (
    accounts["mrr0"] - accounts["mrr1"]
).where(
    is_opening
    & accounts["mrr1"].gt(0)
    & accounts["mrr1"].lt(accounts["mrr0"]),
    0,
)
accounts["expansion"] = (
    accounts["mrr1"] - accounts["mrr0"]
).where(
    is_opening & accounts["mrr1"].gt(accounts["mrr0"]),
    0,
)

# Cap EACH ACCOUNT ở opening MRR, sau khi đã tổng item.
accounts["gross_retained"] = accounts[
    ["mrr0", "mrr1"]
].min(axis=1).where(is_opening, 0)

# Outside-cohort movement cần FULL paid-history flag.
is_outside = ~is_opening
had_paid = accounts["ever_paid_before_t0"]
accounts["reactivated_outside_mrr"] = accounts["mrr1"].where(
    is_outside & had_paid & accounts["mrr1"].gt(0), 0
)
accounts["first_new_mrr"] = accounts["mrr1"].where(
    is_outside & ~had_paid & accounts["mrr1"].gt(0), 0
)

opening = accounts.loc[is_opening].copy()
dormant = accounts.loc[is_outside & had_paid].copy()

M0 = opening["mrr0"].sum()
M1_existing = opening["mrr1"].sum()
gross_retained = opening["gross_retained"].sum()
churn = opening["churn"].sum()
contraction = opening["contraction"].sum()
expansion = opening["expansion"].sum()

grr = gross_retained / M0
nrr = M1_existing / M0

opening_logos = len(opening)
retained_logos = int(opening["mrr1"].gt(0).sum())
logo_retention = retained_logos / opening_logos

reactivated_mrr = accounts["reactivated_outside_mrr"].sum()
first_new_mrr = accounts["first_new_mrr"].sum()
opening_all = accounts["mrr0"].sum()
ending_all = accounts["mrr1"].sum()
portfolio_growth = (ending_all - opening_all) / opening_all

dormant_start = len(dormant)
returned = int(dormant["mrr1"].gt(0).sum())
winback_rate = returned / dormant_start

in_period_resumes_from_c0 = int(
    (opening["had_zero_gap"] & opening["mrr1"].gt(0)).sum()
)

print(
    "Opening cohort:",
    opening["account_id"].tolist(),
)
print("Opening MRR:", M0)
print("Existing ending MRR:", M1_existing)
print(
    "Churn / contraction / expansion:",
    churn, contraction, expansion,
)
print("GRR: {:.2%}".format(grr))
print("NRR: {:.2%}".format(nrr))
print("Logo retention: {:.2%}".format(logo_retention))
print(
    "New / outside reactivated MRR:",
    first_new_mrr, reactivated_mrr,
)
print("Ending total MRR:", ending_all)
print("Portfolio growth: {:.2%}".format(portfolio_growth))
print(
    "Dormant / winback / rate:",
    dormant_start, returned, winback_rate,
)
print("In-period C0 resumes:", in_period_resumes_from_c0)

# Các bất biến tiền tệ và count phải khớp.
assert opening_logos == 8 and retained_logos == 6
assert math.isclose(M0, 540.0)
assert math.isclose(M1_existing, 440.0)
assert math.isclose(gross_retained, 370.0)
assert math.isclose(churn, 140.0)
assert math.isclose(contraction, 30.0)
assert math.isclose(expansion, 70.0)
assert math.isclose(M0 - churn - contraction + expansion, 440.0)

assert math.isclose(grr, 370 / 540)
assert math.isclose(nrr, 440 / 540)
assert math.isclose(nrr - grr, 70 / 540)
assert math.isclose(logo_retention, 0.75)

assert math.isclose(reactivated_mrr, 45.0)
assert math.isclose(first_new_mrr, 140.0)
assert math.isclose(opening_all, 540.0)
assert math.isclose(ending_all, 625.0)
assert math.isclose(
    ending_all, M1_existing + reactivated_mrr + first_new_mrr
)
assert math.isclose(portfolio_growth, 85 / 540)

assert dormant_start == 2 and returned == 1
assert math.isclose(winback_rate, 0.5)
assert in_period_resumes_from_c0 == 1

# Không được chuyển H ra ngoài cohort chỉ vì có gap.
h = accounts.set_index("account_id").loc["H"]
i = accounts.set_index("account_id").loc["I"]
assert bool(h["in_opening_cohort"])
assert bool(h["had_zero_gap"])
assert math.isclose(h["expansion"], 25.0)
assert not bool(i["in_opening_cohort"])
assert math.isclose(i["reactivated_outside_mrr"], 45.0)

# Phân khúc chốt ở t0. Gộp bằng opening MRR.
segment = opening.groupby("segment_t0").agg(
    opening_accounts=("account_id", "size"),
    retained_accounts=("mrr1", lambda s: int(s.gt(0).sum())),
    mrr0=("mrr0", "sum"),
    mrr1=("mrr1", "sum"),
    gross_retained=("gross_retained", "sum"),
    churn=("churn", "sum"),
    contraction=("contraction", "sum"),
    expansion=("expansion", "sum"),
)
segment["grr"] = segment["gross_retained"] / segment["mrr0"]
segment["nrr"] = segment["mrr1"] / segment["mrr0"]
segment["logo_retention"] = (
    segment["retained_accounts"] / segment["opening_accounts"]
)

print("Retention by opening segment:")
print(segment.to_string())

assert math.isclose(segment.loc["Enterprise", "mrr0"], 360)
assert math.isclose(segment.loc["Enterprise", "mrr1"], 290)
assert math.isclose(segment.loc["Enterprise", "grr"], 260/360)
assert math.isclose(segment.loc["SMB", "mrr0"], 180)
assert math.isclose(segment.loc["SMB", "mrr1"], 150)
assert math.isclose(segment.loc["SMB", "grr"], 110/180)

weighted_grr = (
    segment["gross_retained"].sum() / segment["mrr0"].sum()
)
weighted_nrr = segment["mrr1"].sum() / segment["mrr0"].sum()
assert math.isclose(weighted_grr, grr)
assert math.isclose(weighted_nrr, nrr)

# Event example RIÊNG: H 30 -> 0 -> 55, net +25.
h_states = [30.0, 0.0, 55.0]
h_event_deltas = [
    curr - prev
    for prev, curr in zip(h_states[:-1], h_states[1:])
]
assert h_event_deltas == [-30.0, 55.0]
assert math.isclose(sum(h_event_deltas), 25.0)

# Trình bày cảnh báo: không lấy event churn(-30)
# thay cho snapshot churn của H (=0).
print("H gross event changes:", h_event_deltas)
print("H snapshot net expansion:", h["expansion"])
~~~

### 19.1. Điều gì tạo độ tin cậy cho con số?

Các `assert` ở đây chỉ kiểm chứng **số học trên fixture**. Để báo GRR/NRR production, phải xác nhận:
- `mrr0` và `mrr1` đều là normalized recurring MRR hợp lệ.
- `ever_paid_before_t0` thật sự dựa trên **lịch sử trả phí đầy đủ**.
- Mỗi `account_id` canonical có một dòng, không bị double counting.
- Closing zeros là **zero thật đã xác minh**, không phải hàng thiếu do ETL.
- Flag `had_zero_gap` được dựng từ hợp đồng/event history, không phải từ hai snapshot.
- Segment thuộc trạng thái **tại \(t_0\)**, không phải current plan sau khi churn.

### 19.2. Vì sao không dùng mẫu số account đang active cuối kỳ?

Nếu lấy `opening = accounts[accounts["mrr1"] > 0]`, hai account C/E bị loại khỏi mẫu trước khi tính GRR/NRR. Retention sẽ **bị thổi phồng** vì ta đã chọn quần thể dựa vào outcome cuối kỳ. Cần chọn membership **chỉ bằng mrr0**.

### 19.3. Vì sao MRR ròng và dòng tiền không tương đương?

Đoạn mã không đọc `invoice_amount` hay `cash_collected`. Nó tính normalized run-rate của cùng cohort. Một account đóng tiền năm có thể có cash lớn ở một tháng nhưng cùng MRR qua các tháng. Không so kết quả Python này trực tiếp với cash-in-bank mà không có reconciliation và policy.

## 20. R base: tái tạo cùng cohort và tỷ lệ quay lại

Đoạn R dùng **base R** để người học đối chiếu không phụ thuộc pandas. Nó không đọc file, không gọi API; dữ liệu A–M được khai báo ngay trong code.

~~~r
# MRR tính bằng triệu VND/tháng.
accounts <- data.frame(
  account_id = LETTERS[1:13],
  mrr0 = c(120,90,80,70,60,50,40,30,0,0,0,0,0),
  mrr1 = c(150,70,0,70,0,65,30,55,45,100,40,0,0),
  paid_before_t0 = c(rep(TRUE,9),FALSE,FALSE,FALSE,TRUE),
  had_zero_gap = c(rep(FALSE,7),TRUE,rep(FALSE,5)),
  segment_t0 = c(
    rep("Enterprise",4),
    rep("SMB",4),
    rep(NA_character_,5)
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(accounts) == 13,
  !anyDuplicated(accounts$account_id),
  all(!is.na(accounts$mrr0)),
  all(!is.na(accounts$mrr1)),
  all(accounts$mrr0 >= 0),
  all(accounts$mrr1 >= 0)
)

accounts$in_c0 <- accounts$mrr0 > 0
accounts$churn <- ifelse(
  accounts$in_c0 & accounts$mrr1 == 0,
  accounts$mrr0, 0
)
accounts$contraction <- ifelse(
  accounts$in_c0
    & accounts$mrr1 > 0
    & accounts$mrr1 < accounts$mrr0,
  accounts$mrr0 - accounts$mrr1, 0
)
accounts$expansion <- ifelse(
  accounts$in_c0
    & accounts$mrr1 > accounts$mrr0,
  accounts$mrr1 - accounts$mrr0, 0
)
accounts$gross_retained <- ifelse(
  accounts$in_c0,
  pmin(accounts$mrr0, accounts$mrr1),
  0
)
accounts$reactivated_outside_mrr <- ifelse(
  !accounts$in_c0
    & accounts$paid_before_t0
    & accounts$mrr1 > 0,
  accounts$mrr1, 0
)
accounts$first_new_mrr <- ifelse(
  !accounts$in_c0
    & !accounts$paid_before_t0
    & accounts$mrr1 > 0,
  accounts$mrr1, 0
)

opening <- accounts[accounts$in_c0, ]
dormant <- accounts[
  !accounts$in_c0 & accounts$paid_before_t0, ]

M0 <- sum(opening$mrr0)
M1_existing <- sum(opening$mrr1)
gross_retained <- sum(opening$gross_retained)
churn <- sum(opening$churn)
contraction <- sum(opening$contraction)
expansion <- sum(opening$expansion)

grr <- gross_retained / M0
nrr <- M1_existing / M0

opening_logos <- nrow(opening)
retained_logos <- sum(opening$mrr1 > 0)
logo_retention <- retained_logos / opening_logos

reactivated_mrr <- sum(accounts$reactivated_outside_mrr)
first_new_mrr <- sum(accounts$first_new_mrr)
opening_all <- sum(accounts$mrr0)
ending_all <- sum(accounts$mrr1)
portfolio_growth <- (ending_all-opening_all) / opening_all

dormant_n <- nrow(dormant)
returning_n <- sum(dormant$mrr1 > 0)
winback_rate <- returning_n / dormant_n
cohort_resumes <- sum(
  opening$had_zero_gap & opening$mrr1 > 0
)

cat(sprintf(
  "GRR=%.2f%%, NRR=%.2f%%\n",
  grr*100, nrr*100
))
cat(sprintf(
  "Logo=%.2f%%, Winback=%.2f%%\n",
  logo_retention*100, winback_rate*100
))
cat(sprintf(
  "Existing ending=%.1f, All ending=%.1f\n",
  M1_existing, ending_all
))
cat(sprintf(
  "New=%.1f, Reactivated=%.1f\n",
  first_new_mrr, reactivated_mrr
))

stopifnot(
  opening_logos == 8,
  retained_logos == 6,
  abs(M0-540) < 1e-9,
  abs(M1_existing-440) < 1e-9,
  abs(gross_retained-370) < 1e-9,
  abs(churn-140) < 1e-9,
  abs(contraction-30) < 1e-9,
  abs(expansion-70) < 1e-9,
  abs(M0-churn-contraction+expansion-440) < 1e-9,
  abs(grr-370/540) < 1e-9,
  abs(nrr-440/540) < 1e-9,
  abs(nrr-grr-70/540) < 1e-9,
  abs(logo_retention-0.75) < 1e-9,
  abs(reactivated_mrr-45) < 1e-9,
  abs(first_new_mrr-140) < 1e-9,
  abs(opening_all-540) < 1e-9,
  abs(ending_all-625) < 1e-9,
  abs(ending_all-M1_existing-reactivated_mrr-first_new_mrr)
    < 1e-9,
  abs(portfolio_growth-85/540) < 1e-9,
  dormant_n == 2,
  returning_n == 1,
  abs(winback_rate-0.5) < 1e-9,
  cohort_resumes == 1
)

# Mỗi segment dùng opening-segment assignment.
segment_names <- c("Enterprise", "SMB")
segment_rows <- lapply(segment_names, function(seg) {
  s <- opening[opening$segment_t0 == seg, ]

  data.frame(
    segment = seg,
    opening_logos = nrow(s),
    retained_logos = sum(s$mrr1 > 0),
    opening_mrr = sum(s$mrr0),
    ending_mrr = sum(s$mrr1),
    gross_mrr = sum(s$gross_retained),
    churn = sum(s$churn),
    contraction = sum(s$contraction),
    expansion = sum(s$expansion),
    grr = sum(s$gross_retained) / sum(s$mrr0),
    nrr = sum(s$mrr1) / sum(s$mrr0),
    stringsAsFactors = FALSE
  )
})

segments <- do.call(rbind, segment_rows)
print(segments)

stopifnot(
  abs(segments$opening_mrr[1]-360) < 1e-9,
  abs(segments$ending_mrr[1]-290) < 1e-9,
  abs(segments$grr[1]-260/360) < 1e-9,
  abs(segments$opening_mrr[2]-180) < 1e-9,
  abs(segments$ending_mrr[2]-150) < 1e-9,
  abs(segments$grr[2]-110/180) < 1e-9
)

weighted_grr <- (
  sum(segments$gross_mrr) / sum(segments$opening_mrr)
)
weighted_nrr <- (
  sum(segments$ending_mrr) / sum(segments$opening_mrr)
)
stopifnot(
  abs(weighted_grr-grr) < 1e-9,
  abs(weighted_nrr-nrr) < 1e-9
)

# H: opening=30, gap=0, close=55.
# Event changes -30, +55; account-net snapshot change +25.
h_events <- c(30,0,55)
h_deltas <- diff(h_events)
stopifnot(
  identical(h_deltas, c(-30,55)),
  sum(h_deltas) == 25,
  opening$expansion[opening$account_id == "H"] == 25
)
cat("H event deltas:", h_deltas, "\n")
~~~

### 20.1. Vì sao mỗi ngôn ngữ cần đọc đúng account grain?

Trong cả Python/R:
- **A–H** được xác định bằng \(mrr0>0\).
- **I/M** là dormant tại \(t_0\) có paid history.
- **J/K** là first-ever new paying cuối kỳ.
- **H** vẫn là opening customer dù có gap.
- Phép `min(mrr0,mrr1)` cho GRR áp dụng **sau khi aggregate account MRR**, không trước ở từng subscription item.
- **Đơn vị** luôn là triệu VND/tháng cho mọi phép cộng.

Nếu dữ liệu thật có 1 account nhiều dòng, việc chạy công thức trên raw rows có thể cho ra một con số trông hợp lý mà vẫn sai grain.

### 20.2. Điều code không thể suy ra

Đoạn mã không biết:
- H ngừng vì lỗi thanh toán hay chủ động cancel.
- I quay lại nhờ chiến dịch marketing hay vốn có nhu cầu.
- J/K có giá trị dài hạn tốt hay không.
- Upsell A/F/H là do sản phẩm, giá niêm yết, hết discount hay FX.
- MRR thực được recognized vào Finance P&L theo tháng như thế nào.

Để chuyển báo cáo retention thành khuyến nghị can thiệp, cần **nguồn hợp đồng, support, product events, pricing history, counterfactual hoặc thí nghiệm phù hợp**, không kết luận nguyên nhân từ MRR bridge đơn lẻ.


## 21. Data QA: các lỗi có thể làm GRR/NRR sai mà cầu nối vẫn cân bằng

Một bridge có thể khớp cả hai vế **nhưng vẫn sai về mặt dữ liệu nguồn**. Ví dụ một tài khoản mất closing row do lỗi ETL: nếu analyst tự gán closing=0, churn tăng giả; công thức \(opening-churn+...\) vẫn khớp ending MRR giả. Cần kiểm tra **source completeness và contract semantics**, không chỉ phép cộng.

### 21.1. Checklist chất lượng dữ liệu theo tầng

| Tầng | Kiểm tra | Khi sai sẽ gây điều gì? |
| --- | --- | --- |
| **Customer master** | Canonical IDs, mergers/splits, archived accounts | Churn+new/reaction giả khi ID đổi |
| **Historical paid coverage** | Hệ thống cũ, full-time paid history, first-ever paid | I bị nhận nhầm new |
| **Subscription state** | Effective start/end, paused/canceled/grace semantics | Churn/return bị gán sai ngày |
| **Subscription item** | Không overlap, không trùng row version | MRR bị nhân nhiều lần |
| **Billing interval** | Monthly/quarterly/annual normalization | Chia sai kỳ, MRR phóng đại |
| **Price and discounts** | Recurring vs one-off, price migration | Expansion giả hoặc mất contraction |
| **Currency** | FX policy, constant-currency comparability | FX-only growth thành upsell giả |
| **Tax/one-off/pass-through** | Loại khỏi recurring MRR | GRR/NRR biến dạng do tiền không định kỳ |
| **Effective timestamps** | Cùng timezone, khoảng nửa mở, time precision | Sai trạng thái đúng tại \(t_0,t_1\) |
| **Data as-of** | Đủ source ingestion, late adjustments | Một số account biến mất |
| **Snapshot completeness** | Đủ danh mục active, lapsed, archived liên quan | Missing khác zero nhưng bị nhầm |
| **Refund/finality** | Paid state và actual cash phân biệt | Thanh toán đảo ngược bị tính sai |
| **Denominator** | Chỉ account có \(MRR(t_0)>0\) | New/reactivated lọt vào NRR |
| **Segmentation** | Segment đúng \(t_0\), không post-period | So kênh/plan sai quần thể |
| **Reporting convention** | Account-net vs event-level | Churn được tính trùng |
| **Finance parity** | Đồng nhất contracted/billed/recognized policy | Dashboard khác ledger không giải thích |
| **Version control** | Metric, customer map, query, as-of | Không tái tạo số kỳ trước |

### 21.2. Các bất biến nên kiểm tra trước khi công bố

Với mọi account trong fixture:
- `mrr0` và `mrr1` không âm, có đơn vị đồng nhất.
- Một canonical account có **đúng một row** tại mỗi snapshot sau aggregate.
- Không có null chưa phân loại trong các account đủ điều kiện.
- Account thuộc \(C_0\) chỉ do `mrr0>0`, không phụ thuộc closing state.
- Tất cả \(C_0\) được giữ trong kết quả kể cả `mrr1=0`.
- `churn`, `contraction` và `expansion` là nonnegative.
- Mỗi account \(C_0\) có đúng một net movement category.
- \(M_{1\mid0}=M_0-Churn-Contraction+Expansion\).
- \(GRR=(M_0-Churn-Contraction)/M_0\).
- \(NRR=M_{1\mid0}/M_0\).
- \(NRR-GRR=Expansion/M_0\).
- \(0\le GRR\le100\%\) và \(NRR\ge GRR\).
- Tổng opening segment MRR bằng \(M_0\) khi segments không trùng và đầy đủ.
- Tổng closing segment MRR của opening cohort bằng \(M_{1\mid0}\).
- \(MRR_{all,t_1}=M_{1\mid0}+NewMRR+ReactivatedMRR+OtherEligibleMovements\).
- Dormant denominator không bao gồm account đang active ở \(t_0\).
- In-period resumes của \(C_0\) không bị cộng lại như new/returning MRR ngoài cohort.

**Bất biến cân bằng chỉ là điều kiện cần.** Nó không tự chứng minh currency, price, history hoặc contract status đã đúng.

### 21.3. Thiếu closing row: ba cách xử lý cần phân biệt

1. **Đã xác minh hợp đồng không còn hiệu lực, MRR=0:** Account thuộc \(C_0\) được ghi **0** và tính churn.
2. **Không thấy closing row do warehouse bị trễ/mất một partition:** **UNKNOWN**, không tự biến thành 0; hoãn công bố hoặc sửa nguồn.
3. **Account chuyển hệ thống billing nhưng mapping chưa hoàn chỉnh:** **IDENTITY/MIGRATION ISSUE**; xác minh và reconcile trước khi quyết định churn.

Một truy vấn `LEFT JOIN` rồi `COALESCE(mrr1,0)` chỉ an toàn **sau khi nguồn bảo đảm rằng absence nghĩa là không có active recurring contract**. Trong dữ liệu production nhiều ETL và subscription systems, điều kiện ấy cần được kiểm chứng.

### 21.4. Negative MRR và account transfers

Nếu account MRR âm do credit memo, cần đưa vào bảng **adjustment** thay vì ép vào normalized contract MRR. Nếu doanh nghiệp mua một công ty, chuyển accounts hoặc chuyển hợp đồng giữa pháp nhân, cần policy về:
- Scope organic vs acquired revenue.
- Mapping customer identity trước/sau.
- Baseline restatement hay adjustment bridge.
- Cách xử lý enterprise merger và divestiture.
- Thời điểm effective khi transfer.

Không gọi một account chuyển billing entity thành **new logo** nếu đó chỉ là một migration kỹ thuật. Đồng thời không tự gộp hai khách thật có hợp đồng riêng chỉ để cải thiện retention.

### 21.5. Outlier diagnosis

Với dataset lớn, nên xem:
- Những account đóng góp nhiều nhất vào churn/contraction.
- Expansion tập trung vào bao nhiêu khách.
- Những contract có MRR tăng >x lần do price/billing-cycle conversion.
- Account có `mrr0` hoặc `mrr1` quá lớn so nguồn Finance.
- Những khách churn rồi quay lại nhiều lần trong tháng.
- Khách có paid history bị missing khi di chuyển hệ thống.
- Unusually high win-back counts từ source retry/renewal event.
- Tỷ trọng new vs reactivation đổi bất thường theo thời gian.

Không tự loại một customer lớn khỏi NRR vì nó làm tỷ lệ xấu; nếu là outlier hợp lệ, nó là một phần của rủi ro doanh thu cần được ghi nhận.

## 22. GRR/NRR theo tháng, quý và 12 tháng: không thay mẫu số tùy tiện

### 22.1. Monthly GRR/NRR

Tháng 9 sử dụng \(C_{2026\text{-}09\text{-}01}\) tại mốc 01/09 và snapshot 01/10. Tháng 10 có thể sử dụng một **tập \(C_0\) mới** tại 01/10. Hai monthly rates không có mẫu số cố định chung:

- C0 tháng 9 là A–H (8 paying accounts).
- C0 tháng 10 sẽ gồm A,B,D,F,G,H,I,J,K (9 paying accounts), theo bộ số giả định và giả sử không có đổi sau \(t_1\).

Do đó:
- Không dùng monthly NRR tháng 9 để mô tả retention 12 tháng.
- Không trung bình số học 12 monthly NRRS rồi gọi là trailing 12-month NRR.
- Không suy số account cuối kỳ tháng 10 bằng cách dùng riêng logo retention tháng 9 nếu không biết new/reactivation.

### 22.2. Twelve-month cohort NRR

Tại ngày \(T\), muốn đo **trailing-12-month NRR** phải chốt:

\[
C_{T-12m}
=\{i:MRR_i(T-12m)>0\},
\]

rồi lấy:

\[
NRR_{12m}
=
\frac{\sum_{i\in C_{T-12m}}MRR_i(T)}
{\sum_{i\in C_{T-12m}}MRR_i(T-12m)}.
\]

Đây là **cùng cohort cách nhau 12 tháng**. Những account mới và những account đã ngừng trước baseline rồi reactivated trong khoảng 12 tháng không thuộc cohort, trừ khi chúng đã paying ở baseline 12 tháng trước.

Nếu một account có MRR dương ở baseline, churn giữa năm và return trước T, nó **vẫn** thuộc 12-month opening cohort: cùng nguyên tắc với H.

### 22.3. Không nhân 12 monthly NRR tùy tiện

Về đại số, có những tình huống đặc biệt trong đó tích các tỷ số liên tiếp telescopes nếu **numerator/denominator đúng là cùng đại lượng portfolio ở hai đầu liên tiếp**, nhưng monthly NRR thông thường **loại khách mới và reactivated ngoài cohort của từng tháng**, nên tử số tháng này **không nhất thiết bằng mẫu số tháng sau**. Ngoài ra product mixes, canonical identity, currency policy và acquisition khác nhau.

Vì vậy **không mặc định**:

\[
NRR_{12m}=\prod_{k=1}^{12}NRR_{month,k}.
\]

Muốn đo 12-month NRR, hãy **trực tiếp lấy cùng tập khách tại baseline T−12 tháng** và MRR ở T.

### 22.4. Retention curve theo “tuổi account”

Có thể group các account theo **first-ever paying month** và đo MRR theo tháng tuổi:
- Month0 opening recurring MRR/cohort baseline.
- Month1, 3, 6, 12 MRR của **cùng cohort**.
- Logo retention tương ứng.
- Expansion và contraction theo account.
- Người tạm churn rồi return được ghi như một hành trình, không đổi membership.
- Nếu cần, báo paid-resume events riêng theo cohort.

Phải ghi rõ **cohort age** và **maturity**: cohort mới chưa đủ tháng 12 không phải có 0% retention tháng 12.

### 22.5. Một thay đổi định nghĩa có thể giả tạo trend

Nếu tháng 9 retention đo theo account, tháng 10 đo theo subscription item; hoặc tháng 9 dùng contract MRR, tháng 10 dùng cash-billed MRR; trend sẽ không so được.

Cần lưu:
- `metric_definition_version`.
- `canonical_account_mapping_version`.
- `source_as_of`.
- `currency_fx_policy`.
- `snapshot_effective_at`.
- `group_at_baseline`.
- `revenue_scope`.

Nếu thay định nghĩa, **restate lịch sử** khi có thể, hoặc đánh dấu rõ đường đứt (definition break). Đừng gọi thay đổi attribution/identity là cải thiện retention.

## 23. Báo cáo quyết định: giữ khách, win-back và expansion cần nhìn cùng nhau

### 23.1. Mẫu KPI card trên cùng dữ liệu

~~~text
SUBSCRIPTION REVENUE — SEPTEMBER 2026
Effective snapshots: 2026-09-01 → 2026-10-01 UTC
Data as-of: 2026-10-15 00:00 UTC
Grain: canonical billing account
Unit: triệu VND normalized MRR / tháng

OPENING COHORT (A–H)
  Opening paying logos                         8
  Opening MRR                                540
  Churn (C, E)                              -140
  Contraction (B, G)                         -30
  Expansion (A, F, H)                        +70
  Ending MRR of SAME C0                     440
  Retained paying logos                      6

  GRR                                      68,52%
  NRR                                      81,48%
  Logo retention                           75,00%

OUTSIDE OPENING COHORT
  Old lapsed account reactivated (I)          +45
  First-ever new accounts (J, K)             +140
  Total portfolio ending MRR                 625

  Portfolio MRR growth                     +15,74%

RETURNING-ACCOUNT DIAGNOSTICS
  Dormant at t0 with paid history (I, M)        2
  Win-back at t1 (I)                           1
  Illustrative win-back rate                50,00%
  Opening-cohort in-period resume (H)          1

IMPORTANT:
  H remains in C0 (GRR cap 30; NRR close 55).
  I is outside C0 (reactivated MRR 45).
  New/reactivated outside C0 never enter NRR.
  Finance/metric owners and source versions:
  REQUIRED before real publication.
~~~

Mẫu trên chỉ dùng **số giả định**. Khi triển khai thật, cần bổ sung source owner, quality status, dashboard date, FX policy, metric version và nguyên tắc xử lý mergers/adjustments.

### 23.2. Cách viết kết quả có căn cứ

> “Trong tháng 9/2026, tám tài khoản trả phí đầu kỳ có **540 triệu MRR**. Tại snapshot 01/10, sáu tài khoản còn trả phí, với **440 triệu MRR** sau **140 triệu churn, 30 triệu contraction và 70 triệu expansion**. Theo định nghĩa account-net point-to-point, **GRR là 68,52%**, **NRR là 81,48%** và **logo retention là 75%**. Ngoài tập đầu kỳ, account I từng ngừng trước đó nay tái kích hoạt thêm **45 triệu MRR**, còn hai account mới J/K thêm **140 triệu**, làm tổng MRR danh mục tăng lên **625 triệu (+15,74%)**. Account H vẫn thuộc opening cohort vì có MRR dương đầu kỳ dù gián đoạn giữa tháng. Các số liệu mô tả biến động doanh thu; chưa đủ bằng chứng để quy nguyên nhân cho chiến dịch win-back, chính sách giá hay tính năng sản phẩm.”

Đoạn báo cáo tránh ba nhầm lẫn:
- **Portfolio growth không phải NRR**.
- **Win-back của I không phải expansion của opening cohort**.
- **H gián đoạn rồi quay lại không được đếm lần hai**.

### 23.3. Từ GRR thấp đến câu hỏi cần điều tra

Với churn C80 và E60:
- Hai account này chiếm phần lớn MRR mất — vì sao chấm dứt hợp đồng?
- Có thể là contract hết hạn, thiếu giá trị, cạnh tranh, billing errors hoặc chính sách giá; **chưa có bằng chứng nào trong bảng MRR**.
- C/E có bị đổi ID do migration không?
- Có refund/credit hoặc suspended status sai không?
- Churn có trùng kỳ gia hạn và có thể phòng ngừa bằng onboarding/success support không?
- Các khoản mất có tập trung ở nhóm segment hoặc sản phẩm nào?

Với contraction B20/G10:
- Có giảm seats, bỏ add-on hoặc recurring discount?
- Có thay đổi giá hay billing cycle bị normalize sai?
- Có giảm nhu cầu thật hay chỉ transfer giữa subscriptions?

Với expansion A30/F15/H25:
- Có tăng usage/seats/module thực hay chỉ tăng giá?
- H quay lại vì khắc phục billing issue hay có chương trình win-back?
- Expansion có bền đến các kỳ sau hay chỉ một promotion tạm thời?

**Không gắn reason code bằng suy luận trực tiếp từ chênh MRR**. Nên đối chiếu contract changes, CRM reasons, support notes, consent-valid product events và Finance.

### 23.4. Khi nào nên thử chương trình win-back?

I quay lại là tín hiệu vận hành đáng theo dõi, nhưng **I/M =1/2=50%** không chứng minh chương trình đã tăng tỷ lệ quay lại. Có thể:
- I vốn định quay lại khi có nhu cầu.
- Chương trình nhắm đúng account có xác suất tự quay lại cao.
- Một đợt billing recovery được ghi như reactivation.
- Số account quá ít để suy hiệu quả.

Nếu cần đánh giá nhân quả:
1. Xác định **dormant eligible cohort tại \(t_0\)**.
2. Randomize account (hoặc cluster nếu spillover) vào outreach vs holdout khi phù hợp.
3. Chốt outcome: paid reactivation, reactivated MRR, contribution sau discount/outreach, retention tiếp.
4. Giữ mọi account được gán trong denominator ITT, kể cả không phản hồi.
5. Theo dõi tác dụng phụ: spam/complaints, discount cost, churn sau comeback, support burden.
6. Báo uncertainty và giới hạn sample/currency/period.

Không đánh giá hiệu quả win-back bằng “NRR tăng” nếu win-back của dormant accounts **không thuộc opening cohort NRR**, dù chiến dịch có thể làm **portfolio growth** tốt lên.

### 23.5. Phân biệt retention và giá trị kinh tế thực

Một khách quay lại ở MRR45 có thể:
- Nhận recurring discount lớn.
- Tốn chi phí onboarding lại.
- Có risk churn sớm.
- Mua nhiều hơn hoặc ít hơn trước.
- Có contribution margin khác với các account mới.

Cần theo dõi **gross/contribution margin** và giá trị cohort theo thời gian để biết win-back có bền vững không. MRR là **run-rate doanh thu**, chưa là unit economic profit.

### 23.6. Độ bất định: mô tả toàn danh mục khác dự báo

Nếu nguồn thật đã chứa **toàn bộ tài khoản hợp lệ** ở hai mốc và đã chốt Finance, GRR/NRR của kỳ đó là **thống kê mô tả portfolio đã biết**, không mặc định cần sampling CI cho những con số lịch sử ấy. Tuy nhiên, khi:
- Dự báo GRR/NRR tương lai.
- So phân khúc ít khách.
- Suy tác động của chương trình.
- Đánh giá hiệu quả trên quần thể khác.

cần xem biến thiên nhiều kỳ, concentration, phụ thuộc trong enterprise groups và uncertainty của thiết kế phù hợp. Bootstrap account có thể minh họa một giả định resampling, **không sửa được source missing, FX sai hoặc account identity sai**.

### 23.7. Một quyết định không nên làm chỉ vì NRR 81,48%

Không nên vội:
- Cắt chi phí customer success theo mọi account vì NRR đang thấp.
- Tặng voucher hàng loạt để đẩy win-back mà không biết margin/causal lift.
- Xếp H thành lost customer rồi lại new customer để gọi “new MRR cao”.
- Chia closing portfolio625 cho opening540 rồi báo NRR115,74%.
- Thưởng đội sales vì “retention tăng” khi nguồn tăng trưởng chỉ từ new logos.
- Gộp Enterprise/SMB bằng trung bình tỷ lệ không trọng số.
- Dùng một kỳ một tháng để kết luận customer lifetime retention.

Nên **kiểm tra dữ liệu và lý do biến động**, xác định phần business có thể can thiệp, rồi dùng thử nghiệm/phương pháp đánh giá phù hợp trước khi thay chính sách diện rộng.


## 24. Các lỗi diễn giải GRR/NRR và khách quay lại thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| **Lấy total ending MRR / total opening MRR gọi NRR.** | Trộn new/reactivated MRR | Tử số chỉ closing MRR của \(C_0\) |
| **Dùng toàn bộ khách có MRR cuối kỳ làm cohort.** | Loại churned accounts, tăng giả retention | Cố định \(C_0\) tại \(t_0\) |
| **Cộng returning I vào NRR vì “khách cũ”.** | I không paying ở \(t_0\) | I thuộc reactivation ngoài cohort |
| **Loại H khỏi opening cohort vì từng churn giữa kỳ.** | Chọn membership theo sự kiện hậu kỳ | H vẫn thuộc \(C_0\); snapshot 30→55 |
| **Đếm H thêm lần nữa vào new MRR ở cuối kỳ.** | Double count closing revenue | H=55 đã nằm trong existing ending MRR |
| **Dùng event churn H30 như snapshot churn của H.** | GRR bị giảm giả | Theo snapshot H net expansion25, GRR giữ 30 |
| **Gọi mọi account 0→positive là first-new.** | Lẫn win-back với acquisition | Kiểm tra paid history trước \(t_0\) |
| **Chỉ xem lịch sử thanh toán 90 ngày.** | Khách ngừng lâu bị coi là new | Dùng full relevant paid history |
| **Số CRM leads cũ được gọi là returning paying.** | Lead chưa chắc từng trả phí | Dựa trên recurring paid state |
| **Đếm một doanh nghiệp qua nhiều subscription IDs.** | Sai logo count, churn+new giả | Canonical account mapping |
| **Cap MRR ở từng product item rồi gọi account GRR.** | Product churn không bù cross-sell trong account | Aggregate account trước rồi cap |
| **Cộng expansion của account mới vào NRR.** | NRR bị phóng đại | Chỉ expansion từ \(C_0\) |
| **Trừ full churn đồng thời trừ full contraction của cùng account.** | Double-count loss | Net movement categories loại trừ nhau |
| **Dùng invoices cash làm MRR.** | Annual cash spike tạo growth giả | Normalize recurring rate |
| **Tính MRR năm như MRR tháng.** | Đơn vị sai 12 lần | Convert theo billing cycle |
| **Trộn GMV marketplace vào subscription MRR.** | Revenue phạm vi khác | Chỉ recurring product contract hợp lệ |
| **Xem credit/refund một lần như contraction.** | Hạ run-rate không có thay đổi hợp đồng | Tách one-off adjustments |
| **Lấy MRR âm và ABS để tính retention.** | Che lỗi credit/mapping | Quarantine, xác minh policy |
| **Xem missing closing row là 0.** | Churn giả khi ETL thiếu | Source completeness trước `COALESCE` |
| **Dùng plan ở \(t_1\) để chia cohort ở \(t_0\).** | Selection theo kết quả/downgrade | Dùng segment/plan tại baseline |
| **Bình quân không trọng số NRR các segment.** | Mất quyền số opening MRR | Ratio of sums hoặc weighted theo \(M_{0,g}\) |
| **Gọi 50% win-back từ hai dormant accounts là thành công chắc chắn.** | Quá ít dữ liệu; thiếu đối chứng | Báo n và CI/phương pháp đánh giá phù hợp |
| **Gọi I quay lại là bằng chứng campaign hiệu quả.** | Không có counterfactual | Randomized win-back holdout khi khả thi |
| **Một account renewal bị ghi thành reactivation.** | Nhầm invoice event với contract status | Kiểm tra trạng thái MRR effective |
| **Khách đổi email/subscription ID thành churn+new.** | Identity drift | Mapping xác minh; restatement |
| **Monthly NRR được nhân/bình quân thành annual NRR.** | Opening cohort mỗi tháng khác | Đo trực tiếp same cohort sau 12 tháng |
| **Tỷ lệ GRR/NRR là accounting net profit.** | Không tính cost và margin | Dùng margin/cohort profitability riêng |
| **NRR cao chứng minh khách hài lòng.** | Giá tăng/FX/discount có thể đóng góp | Xem expansion drivers và trải nghiệm |
| **NRR thấp tự chứng minh sản phẩm kém.** | Churn có nhiều lý do và data errors | Kiểm tra reason/counterfactual |
| **Chọn một mốc as-of khác để làm đẹp chỉ số.** | Không tái lập/thiên lệch kỳ | Chốt effective dates/as-of trước phân tích |

### 24.1. Ba câu kiểm tra nhanh khi thấy một con số retention

**Câu 1. Tập khách nào nằm trong mẫu số?** Nếu không trả lời được “những canonical accounts có MRR dương tại thời điểm nào”, chưa nên tin GRR/NRR.

**Câu 2. Những khách quay lại có MRR đầu kỳ bằng 0 hay dương?** Nếu dương, họ thuộc opening cohort dù từng có gap; nếu bằng 0, phải xét lịch sử để phân biệt win-back với new.

**Câu 3. Các khoản tiền là recurring MRR tại snapshot hay giao dịch/invoice/credit trong tháng?** Nếu không cùng đơn vị và thời điểm, bridge có thể cân bằng mà không mang nghĩa retention.

### 24.2. “Có thêm khách” chưa nói “giữ khách tốt”

Tổng paying logos có thể tăng nhờ new/returning accounts ngay khi original cohort churn lớn. Tương tự, tổng MRR có thể tăng vì hợp đồng mới rất lớn trong khi GRR của khách đầu kỳ thấp. Hai tình hình dẫn tới **hành động quản trị khác nhau**:
- Nếu existing cohort suy yếu: điều tra churn/contraction và product/contract fit.
- Nếu new acquisition mạnh: xem acquisition cost, conversion và giá trị dài hạn.
- Nếu win-back mạnh: xem contribution sau discount và sức bền tái đăng ký.

Không dùng tổng tăng trưởng để che việc không giữ được khách đang trả phí.

## 25. Bài tập độc lập: cùng opening cohort, khách quay lại và MRR tổng

*Đây là **bộ số thứ hai độc lập** với A–M ở các phần trước. Không cộng các số trong hai ví dụ.*

Một công ty có sản phẩm SaaS dành cho chủ tài sản chốt snapshot:
- \(t_0=\) **2026-04-01 00:00 UTC**.
- \(t_1=\) **2026-05-01 00:00 UTC**.
- `data_as_of` = **2026-05-15 00:00 UTC**, giả định đầy đủ dữ liệu hợp đồng và paid history.
- MRR tính bằng **triệu VND/tháng**, tất cả đều là normalized recurring MRR không âm, đã loại one-off fees/tax/pass-through.
- Customer grain: **canonical billing account**. Không có account merger/split/FX và không có MRR bất hợp lệ.
- Trong các account từng trả phí nhưng đang inactive ở \(t_0\), chỉ có **W và Z** đủ điều kiện đo win-back trong ví dụ.

| Account | Segment tại \(t_0\) | Opening MRR | Closing MRR | Từng trả phí trước \(t_0\)? | Ghi chú |
| --- | --- | ---: | ---: | --- | --- |
| **P** | Growth | **100** | **120** | Có | Mở rộng gói |
| **Q** | Growth | **80** | **60** | Có | Giảm seats |
| **R** | Growth | **70** | **0** | Có | Ngừng trả |
| **S** | Growth | **60** | **60** | Có | Không đổi |
| **T** | Starter | **50** | **80** | Có | Tăng MRR |
| **U** | Starter | **40** | **0** | Có | Ngừng trả |
| **V** | Starter | **20** | **35** | Có | Có gap về 0 ngày 12/04, trở lại dương ngày 25/04 |
| **W** | Không thuộc opening | **0** | **35** | **Có** | Đã ngừng từ tháng 2, quay lại trong tháng 4 |
| **X** | Không thuộc opening | **0** | **90** | **Chưa** | Khách first-ever paying |
| **Y** | Không thuộc opening | **0** | **25** | **Chưa** | Khách first-ever paying |
| **Z** | Không thuộc opening | **0** | **0** | **Có** | Chưa quay lại |

Chú ý: **V** đang trả phí tại \(t_0\), còn **W** có MRR0 tại \(t_0\). Hai account đều có sự kiện “quay lại” trong lịch sử nhưng **không có cùng vai trò trong retention**.

### Phần A — Tính GRR, NRR trên cùng cohort

1. Liệt kê **opening cohort \(C_0\)** và số paying logos đầu kỳ.
2. Tính **opening cohort MRR \(M_0\)**.
3. Phân loại account nào churn, contraction, expansion hoặc unchanged theo **net snapshot**; tính tổng từng loại.
4. Tính **ending MRR của chính \(C_0\)** bằng hai cách: cộng closing rows và công thức bridge.
5. Tính GRR **phần trăm**.
6. Tính NRR **phần trăm**.
7. Tính chênh NRR−GRR theo **điểm phần trăm**.
8. Tính logo retention và logo churn trên opening cohort.
9. Với V, tính retained contribution vào GRR numerator và MRR contribution vào NRR numerator. Có được loại V khỏi \(C_0\) vì có gap không?
10. Nếu event ledger của V có 20→0→35, tính tổng hai event deltas. Có được dùng churn event20 của V như churn snapshot để tính GRR không?

### Phần B — New, reactivation và tổng danh mục

11. Account nào là **reactivation outside \(C_0\)**? Tính reactivated MRR.
12. Account nào là **first-ever new paying**? Tính new MRR.
13. Tính **total ending portfolio MRR** và total MRR growth so đầu kỳ.
14. Có bao nhiêu paying accounts ở \(t_1\)? Tổng paying logos tăng bao nhiêu so \(t_0\)?
15. Với dormant baseline set \(\{W,Z\}\), tính win-back rate và nêu giới hạn.
16. Nếu analyst lấy toàn bộ closing portfolio MRR chia opening MRR rồi gọi đó là NRR, ra bao nhiêu và sai ở đâu?
17. Nếu W quay lại bằng **customer_id khác**, bước nào phải làm trước khi gán W là new hay returning?
18. Nếu X có hồ sơ CRM lead từ năm trước nhưng chưa từng có subscription trả phí, X là returning paying hay new paying?

### Phần C — Phân khúc và dữ liệu hợp đồng

19. Tính GRR/NRR riêng cho segment **Growth P–S** và **Starter T–V** theo segment ở \(t_0\).
20. Vì sao không lấy trung bình không trọng số NRR của hai segment làm NRR portfolio?
21. Một account độc lập AA có hai subscription items: Core **60→40**, Add-on **0→30**. Tính account-level GRR/NRR của AA và chỉ ra vì sao gross retention từng item khác. *Không cộng AA vào P–Z.*
22. Nếu một account đang có annual recurring contract **360 triệu VND/năm**, MRR chuẩn hóa là bao nhiêu? Nếu billing tháng này thu đủ 360, có được gọi MRR=360 không?
23. Nếu closing MRR của R bị **thiếu do ETL**, có được tự gán 0 và báo churn70 không?
24. Nếu dòng credit memo −10 triệu xuất hiện nhưng recurring contract của Q không đổi, có được gọi −10 là contraction MRR không?
25. Nếu doanh nghiệp tăng NRR chỉ do tỷ giá VND thay đổi khi hợp đồng USD giữ nguyên, nên báo thêm phép kiểm tra gì?

### Phần D — Diễn giải và quyết định

26. Viết một báo cáo 5–7 câu, có \(M_0\), churn/contraction/expansion, GRR, NRR, logo retention, new MRR, reactivation MRR và portfolio growth.
27. Giải thích vì sao **tổng MRR tăng** không chứng minh **khả năng giữ khách đầu kỳ cải thiện**.
28. Nêu ít nhất ba nguồn cần đối chiếu để tìm hiểu R/U churn và V/W quay lại.
29. Nếu công ty muốn biết một chiến dịch win-back **gây ra** bao nhiêu reactivation tăng thêm, mô tả một thiết kế đánh giá khả thi.
30. Vì sao không đủ căn cứ dùng tỷ lệ win-back của hai tài khoản W/Z để quyết định ngân sách lớn?

**Tự tính và viết lời giải trước khi xem phần tự đối chiếu.** Trong đề, GRR/NRR luôn là **account-net point-to-point**; event log riêng của V chỉ để phân tích lịch sử churn/resume giữa kỳ. Đừng đưa W/X/Y vào opening cohort dù chúng đóng tiền tại cuối kỳ.


## 26. Lời giải bài tập và giải thích từng bước

### Đáp án phần A — Cố định quần thể và tính retention

**1. Opening cohort:**

\[
C_0=\{P,Q,R,S,T,U,V\}.
\]

Có **7 paying logos** tại \(t_0\). Không gồm W dù W từng trả phí, vì tại \(t_0\) W có MRR0.

**2. Opening MRR:**

\[
M_0=100+80+70+60+50+40+20
=\boxed{420\text{ triệu VND}}.
\]

**3. Movement ròng theo account:**

| Account trong \(C_0\) | Opening | Closing | Net movement |
| --- | ---: | ---: | --- |
| P | 100 | 120 | **Expansion +20** |
| Q | 80 | 60 | **Contraction −20** |
| R | 70 | 0 | **Churn −70** |
| S | 60 | 60 | **Unchanged 0** |
| T | 50 | 80 | **Expansion +30** |
| U | 40 | 0 | **Churn −40** |
| V | 20 | 35 | **Expansion +15**, có gap bên trong kỳ |

Tổng:

\[
Churn=70+40=\boxed{110}.
\]

\[
Contraction=\boxed{20}.
\]

\[
Expansion=20+30+15=\boxed{65}.
\]

**4. Ending MRR của cùng \(C_0\):**

Từ bridge:

\[
M_{1\mid0}
=420-110-20+65
=\boxed{355}.
\]

Từ snapshot:

\[
120+60+0+60+80+0+35
=\boxed{355}.
\]

Đã khớp. **Không thêm W/X/Y** vào con số 355.

**5. GRR:**

\[
GRR
=\frac{420-110-20}{420}
=\frac{290}{420}
\approx\boxed{69{,}05\%}.
\]

Gross retained MRR là **290**, không gồm phần expansion65.

**6. NRR:**

\[
NRR
=\frac{420-110-20+65}{420}
=\frac{355}{420}
\approx\boxed{84{,}52\%}.
\]

**7. Chênh GRR–NRR:**

\[
NRR-GRR
=\frac{65}{420}
\approx\boxed{15{,}48\text{ điểm phần trăm}}.
\]

Đơn vị là **điểm phần trăm**, không phải MRR hoặc tỉ lệ % tương đối.

**8. Logo retention/churn:**

Cuối kỳ còn P,Q,S,T,V, tức **5/7**:

\[
LogoRetention=\frac{5}{7}
\approx\boxed{71{,}43\%}.
\]

Hai account R/U churn ở snapshot:

\[
LogoChurn=\frac{2}{7}
\approx\boxed{28{,}57\%}.
\]

**9. V quay lại trong kỳ:**

V có \(MRR(t_0)=20>0\), nên **vẫn thuộc \(C_0\)** dù từng tạm về0. GRR contribution của V là:

\[
\min(20,35)=\boxed{20}.
\]

NRR numerator contribution của V là **35**; net expansion của V là **+15**. Không loại V khỏi opening cohort.

**10. Event-level của V:**

\[
20\longrightarrow0\longrightarrow35,
\]

nên event changes lần lượt **−20** và **+35**:

\[
-20+35=\boxed{+15},
\]

khớp snapshot \(35-20=+15\).

Nếu cộng event churn20 của V vào snapshot churn R70+U40=110 thì số churn sẽ thành130; thế nó trực tiếp vào snapshot GRR:

\[
\frac{420-130-20}{420}
=\frac{270}{420}
\approx64{,}29\%
\]

là **sai định nghĩa của bài**. V đã khôi phục trước snapshot \(t_1\), nên vẫn giữ 20 MRR gốc khi tính GRR điểm–điểm.

### Đáp án phần B — Tái kích hoạt, khách mới và tăng trưởng tổng

**11.** Account W đã trả phí trong quá khứ, MRR0 ở đầu kỳ, MRR35 ở cuối kỳ. Vì vậy W là **reactivation ngoài \(C_0\)** với:

\[
ReactivatedMRR=\boxed{35}.
\]

**12.** X và Y chưa từng trả phí trước \(t_0\) và có MRR cuối kỳ90 và25:

\[
NewMRR=90+25=\boxed{115}.
\]

Không gọi W là new hoặc đưa V vào outside-cohort reactivation.

**13.** Tổng closing portfolio MRR:

\[
MRR_{all,t_1}
=355+35+115
=\boxed{505\text{ triệu}}.
\]

Portfolio MRR growth:

\[
\frac{505-420}{420}
=\frac{85}{420}
\approx\boxed{+20{,}24\%}.
\]

**14.** Cuối kỳ có:
- 5 logos giữ lại từ \(C_0\).
- W reactivated: 1.
- X/Y new: 2.

\[
PayingLogos_{t_1}=5+1+2=\boxed{8}.
\]

Tổng paying logos từ **7→8**, tăng **1 account** hoặc \(1/7\approx\boxed{14{,}29\%}\). Nhưng logo retention opening cohort vẫn **5/7=71,43%**, không phải 8/7.

**15.** Dormant population đã chốt ở \(t_0\) là W/Z:
- W quay lại, Z chưa.
- Win-back count1, eligible dormant2.

\[
WinBackRate=\frac{1}{2}
=\boxed{50\%}.
\]

Đây là tỷ lệ **mô tả từ đúng hai account**. Không đủ để khẳng định chất lượng sản phẩm hay hiệu quả chiến dịch; không có random control và cỡ mẫu quá nhỏ.

**16.** Nếu dùng toàn bộ closing MRR chia opening MRR:

\[
\frac{505}{420}\approx\boxed{120{,}24\%}.
\]

Đây là **total ending/opening MRR ratio**, tương đương \(1+\)portfolio growth, **không phải NRR** vì đã cộng W35 và X/Y115 ngoài \(C_0\). NRR đúng là **355/420=84,52%**.

**17.** Nếu W có customer ID mới, cần:
- Xác minh legal/billing identity và lịch sử subscription.
- Nối ID mới về **canonical account** cũ theo evidence được quản lý.
- Rà soát xem có thực sự chuyển tổ chức khác hay chỉ thay email/system.
- Restate nếu trước đó bị ghi thành churn+new giả.
- Chỉ sau đó mới gán W **reactivation**.

Không tự ghép theo tên giống nhau hoặc thông tin mơ hồ.

**18.** X có thể đã là **lead/free user** từ năm trước nhưng **chưa từng có MRR dương/paid recurring history**. Trong metric contract first-ever paying, X là **khách mới trả phí**, không phải reactivation.

### Đáp án phần C — Segment và normalization

**19. Segment Growth P–S:**

Opening:

\[
M_{0,Growth}
=100+80+70+60
=\boxed{310}.
\]

Closing:

\[
M_{1,Growth}
=120+60+0+60
=\boxed{240}.
\]

Churn R70, contraction Q20, expansion P20. Gross retained:

\[
GRR_{Growth}
=\frac{310-70-20}{310}
=\frac{220}{310}
\approx\boxed{70{,}97\%}.
\]

\[
NRR_{Growth}
=\frac{240}{310}
\approx\boxed{77{,}42\%}.
\]

**Segment Starter T–V:**

Opening:

\[
M_{0,Starter}
=50+40+20
=\boxed{110}.
\]

Closing:

\[
M_{1,Starter}
=80+0+35
=\boxed{115}.
\]

Churn U40, contraction0, expansion T30+V15=45:

\[
GRR_{Starter}
=\frac{110-40}{110}
=\frac{70}{110}
\approx\boxed{63{,}64\%}.
\]

\[
NRR_{Starter}
=\frac{115}{110}
\approx\boxed{104{,}55\%}.
\]

Starter NRR vượt100% vì expansion45 lớn hơn churn40 **trên chính segment opening cohort**, dù Starter mất 1 trong 3 logos. Đây là ví dụ NRR cao **không có nghĩa** không mất khách.

**20.** NRR portfolio đúng:

\[
NRR_{all}
=
\frac{310\,NRR_{Growth}
+110\,NRR_{Starter}}{420}
=
\frac{240+115}{420}
=\boxed{84{,}52\%}.
\]

Trung bình không trọng số \( (77,42\%+104,55\%)/2\approx\boxed{90{,}98\%}\) **không phải portfolio NRR** vì Growth có opening310 còn Starter chỉ110. Luôn gộp bằng **ratio of sums** hoặc weighted theo opening MRR.

**21. Account AA, ví dụ item độc lập:**

Core: **60→40**; add-on **0→30**. Tổng account:

\[
MRR_{AA,0}=60,\qquad MRR_{AA,1}=40+30=70.
\]

Account-level GRR:

\[
GRR_{AA}
=\frac{\min(60,70)}{60}
=\boxed{100\%}.
\]

Account-level NRR:

\[
NRR_{AA}
=\frac{70}{60}
\approx\boxed{116{,}67\%}.
\]

Nếu cap từng item: \( \big(\min(60,40)+\min(0,30)\big)/60=40/60\approx66,67\%\). Đây là **product-item gross retention**, không phải account-level GRR. Đừng cộng AA vào cohort P–V.

**22. Annual normalized MRR:**

\[
MRR=\frac{360}{12}
=\boxed{30\text{ triệu VND/tháng}}.
\]

Thu đủ 360 triệu tiền mặt khi invoice annual đến hạn **không làm normalized MRR thành 360**.

**23.** Không. Nếu closing MRR R **mất do ETL** thì outcome R là **unknown** cho tới khi đối soát subscription state và completeness. Không tự gán0 rồi ghi churn70; chỉ tính churn sau khi xác nhận recurring MRR effective ở \(t_1\) thật sự bằng0.

**24.** Một credit memo −10 là điều chỉnh tiền/hoá đơn, không tự là contraction recurring MRR nếu contract Q không đổi. Kiểm tra pricing/contract effective state và whether revenue is already net of credits; tách recurring vs one-off adjustments.

**25.** Nên tính thêm **constant-currency GRR/NRR** và tách **FX movement** khỏi organic expansion/contraction. Dùng cùng FX baseline rate, có source currency và policy version; không gán FX-only increase cho upsell.

### Đáp án phần D — Báo cáo và quyết định

**26. Báo cáo mẫu:**

> “Trong tháng 4/2026, bảy billing accounts đang trả phí đầu kỳ có **420 triệu MRR**. Tại snapshot 01/05, chính nhóm này còn **355 triệu MRR**, sau **110 triệu churn, 20 triệu contraction và 65 triệu expansion**, tương ứng **GRR 69,05%**, **NRR 84,52%** và **logo retention 71,43%**. Account V gián đoạn rồi quay lại trong tháng nhưng vẫn thuộc opening cohort, vì có MRR dương ở cả hai snapshot. Ngoài tập đầu kỳ, W là account cũ tái kích hoạt đóng góp **35 triệu MRR**, còn X/Y là hai khách first-ever paying đóng góp **115 triệu MRR**. Vì vậy tổng portfolio MRR tăng từ **420 lên 505 triệu (+20,24%)**, dù retained MRR của khách đầu kỳ giảm. Những chênh lệch này mang tính mô tả và chưa xác định lý do churn hoặc tác động của một chương trình win-back.”

**27.** Tổng MRR tăng nhờ new115 + reactivated35, trong khi chính opening cohort giảm \(420-355=65\) triệu ròng. Phép chia tổng danh mục trả lời **growth**, còn NRR trả lời **retention trên cùng cohort**. Nếu trộn chúng, doanh nghiệp có thể bỏ lỡ vấn đề churn của khách đang sử dụng.

**28.** Nguồn nên đối chiếu gồm:
- **Billing subscription contract history:** Effective dates, cancel/resume, renewal, seats, product migration.
- **Canonical customer master:** Mapping ID khi account đổi email hoặc billing provider.
- **CRM/customer success notes:** Lý do hủy, downgrade, chủ động tái đăng ký, policy chăm sóc.
- **Support/payment failures:** Auto-billing retry, payment method hết hạn, sự cố nền tảng.
- **Product usage/engagement events:** Có thực sự giảm mức sử dụng trước khi churn không.
- **Finance invoices/credits:** Refund, recurring discount, FX, late postings.

Không khẳng định nguyên nhân từ bảng MRR mà không đối chiếu.

**29.** Chốt một **dormant eligible cohort** trước outreach, randomize account vào **win-back treatment** (ví dụ nhắc gia hạn/ưu đãi có kiểm soát) và **holdout** khi phù hợp. Đo **paid reactivation, reactivated MRR, contribution sau discount/cost, retention tiếp** theo cùng horizon; dùng ITT trên toàn bộ accounts được gán. Cần kiểm tra spillover/contamination, đủ mẫu, privacy/consent, thử nghiệm có thể triển khai và guardrails như complaint/support burden. Chênh giữa treatment và control mới có thể hỗ trợ ước lượng **incremental win-back effect** trong phạm vi assumptions, không chỉ đếm “người dùng mã”.

**30.** Hai account W/Z có quá ít thông tin để suy tỷ lệ trong tương lai: chỉ một thay đổi làm tỷ lệ từ 50% thành0% hoặc100%; nhóm không có đối chứng và không biết liệu W vốn định quay lại. Quyết định ngân sách cần **dữ liệu nhiều cohort, cấu trúc chi phí, giá trị khách, thiết kế đánh giá và độ bất định**.

### Tự đối chiếu ba điều không mâu thuẫn

Trong bộ số P–Z:
- **GRR =69,05%**: chỉ giữ 290/420 MRR gốc.
- **NRR =84,52%**: giữ 355/420 sau expansion của đúng opening cohort.
- **Tổng MRR tăng +20,24%**: vì thêm 35 reactivation ngoài cohort và 115 new MRR.

Cùng lúc, **Starter NRR=104,55%** dù **U churn 40**, vì T/V expansion45; **V có gap** nhưng không làm thay opening membership. Mọi kết quả nhất quán khi quần thể, thời gian và định nghĩa movement được chốt rõ.


## 27. Checklist trước khi công bố GRR, NRR và khách quay lại

### A. Phạm vi khách hàng và thời điểm

- [ ] Câu hỏi kinh doanh rõ: giữ doanh thu khách đầu kỳ, tổng tăng trưởng hay win-back?
- [ ] `menuLevel2`/metric contract không bị thay bằng một phép chia khác.
- [ ] Đơn vị customer là **canonical billing account**, không lẫn user/seat/subscription ID.
- [ ] \(t_0\) và \(t_1\) là **effective snapshot timestamps** rõ timezone.
- [ ] `data_as_of` đủ trễ để nhận điều chỉnh/hợp đồng và nguồn đã chốt.
- [ ] Opening cohort **chỉ gồm accounts có normalized MRR dương ở \(t_0\)**.
- [ ] Cohort membership không bị đổi dựa vào việc churn/return ở giữa hoặc cuối kỳ.
- [ ] Tất cả opening accounts đều có closing state **hợp lệ**, gồm account có MRR0 thật.
- [ ] MRR0 và MRR1 có cùng currency, interval, revenue scope và rounding policy.
- [ ] Nếu opening MRR0 bằng0 cho toàn cohort, báo N/A thay vì retention 0/0.
- [ ] Khách trả phí đầu kỳ rồi gián đoạn/return trước cuối kỳ **vẫn ở opening cohort**.
- [ ] Khách có MRR0 đầu kỳ rồi quay lại từ lịch sử cũ **nằm ngoài opening cohort**.
- [ ] Khách mới first-ever trả phí được phân loại riêng với reactivation.
- [ ] Khách chỉ là lead/free user trong quá khứ không tự là reactivated paying.
- [ ] Phân loại returning dựa trên **lịch sử thanh toán đủ dài**, không chỉ bảng recent payments.

### B. Tính toán account-level GRR/NRR

- [ ] Mỗi account được aggregate **tất cả recurring subscription items** thành một MRR ở từng mốc.
- [ ] Đã định nghĩa account-net point-to-point movement rõ ràng.
- [ ] Churn, contraction, expansion và unchanged là các loại net movement loại trừ nhau.
- [ ] Churn account cuối kỳ0 được tính opening MRR đúng một lần.
- [ ] Không vừa ghi full churn vừa ghi contraction cho cùng account.
- [ ] GRR numerator dùng \(\sum\min(MRR_0,MRR_1)\) của **từng opening account**.
- [ ] NRR numerator dùng \(\sum MRR_1\) của **đúng opening cohort**.
- [ ] GRR không cộng expansion của khách đầu kỳ.
- [ ] NRR có cộng expansion của khách đầu kỳ.
- [ ] Không đưa new MRR của khách mới vào NRR.
- [ ] Không đưa reactivated MRR của khách đã ngừng từ trước \(t_0\) vào NRR.
- [ ] Đã kiểm tra \(M_{1\mid0}=M_0-Churn-Contraction+Expansion\).
- [ ] Đã kiểm tra \(NRR-GRR=Expansion/M_0\).
- [ ] Đã kiểm tra \(0\le GRR\le100\%\) và \(NRR\ge GRR\) theo assumption không âm.
- [ ] GRR/NRR được báo kèm **opening MRR, ending MRR, số account**, không chỉ %.
- [ ] Không tính GRR ở cấp item rồi gọi là account-level GRR.
- [ ] Không tính \(\sum_c GRR_c/n_c\) hoặc mean không trọng số segment thay tỷ lệ tổng.
- [ ] Segment/customer size/plan được chốt **tại \(t_0\)**, không theo trạng thái cuối kỳ.

### C. Tách khách quay lại và hai kiểu movement

- [ ] Có **paid-before-\(t_0\)** flag đáng tin cậy và mapping canonical ID.
- [ ] Account opening0, closing>0, paid-history true được gán **reactivation outside cohort**.
- [ ] Account opening0, closing>0, never-paid được gán **first-new**.
- [ ] Account opening>0, gap về0 rồi closing>0 vẫn tính NRR từ closing MRR của opening cohort.
- [ ] Số lần churn/resume giữa kỳ được đo **riêng** nếu cần.
- [ ] Không thay event churn/resume amounts vào công thức snapshot GRR một cách tùy tiện.
- [ ] Không cộng resume của account opening vào new/reactivated outside-cohort MRR.
- [ ] Dormant win-back rate có denominator **toàn bộ dormant eligible ở \(t_0\)**.
- [ ] Không loại dormant không phản hồi khỏi mẫu số win-back.
- [ ] Paid win-back không lẫn login/re-engagement/one-off payment.
- [ ] Grace-period, pause, invoice retry và renewal có policy rõ để tránh reactivation giả.
- [ ] Không lấy win-back count như bằng chứng nhân quả về hiệu quả chiến dịch.
- [ ] Báo win-back sample size và phương pháp đánh giá nếu đưa ra khuyến nghị.

### D. Revenue, contract và Finance QA

- [ ] MRR đã normalize đúng hợp đồng tháng/quý/năm, không dùng annual invoice làm monthly MRR.
- [ ] Phí setup, one-off, taxes và pass-through không bị trộn vào recurring scope.
- [ ] Với marketplace, GMV không bị gọi là subscription revenue.
- [ ] Recurring discounts và one-time credits/vouchers có policy nhất quán.
- [ ] Billed/contracted/recognized MRR semantics được công bố và đối soát.
- [ ] Negative MRR đã được điều tra, không impute bằng `ABS` hoặc silent clipping.
- [ ] Null hoặc missing closing rows không bị `COALESCE` thành churn trước QA.
- [ ] Historical billing migrations, account transfers và legal-group changes được đối soát.
- [ ] FX-only movements được tách hoặc constant-currency được báo khi phù hợp.
- [ ] Subscription intervals không overlap gây duplicate MRR.
- [ ] Invoice/payment/ticket/events được aggregate đúng grain trước khi JOIN.
- [ ] Source coverage theo account/period được xác minh, có data-quality flags.
- [ ] Tổng opening và ending MRR khớp contract source theo cùng metric definition.
- [ ] Portfolio bridge thỏa \(MRR_{all,t_1}=ExistingEnding+New+Reactivation+Other\).
- [ ] MRR snapshot không bị hiểu thành actual cash collection trong kỳ.
- [ ] Có người sở hữu metric, định nghĩa nguồn, as-of, version và reconciliation log.

### E. Phân tích xu hướng và ra quyết định

- [ ] Logo retention được tính trên **cùng opening account IDs**.
- [ ] New-logo growth và portfolio MRR growth được báo riêng với NRR.
- [ ] Tỷ lệ 12 tháng được đo trên **cùng cohort cách nhau 12 tháng**, không lấy trung bình monthly NRR.
- [ ] Đã kiểm tra customer concentration, top churn và top expansion.
- [ ] Đã kiểm tra expansion do seats/modules so price/discount/FX.
- [ ] Không khẳng định nguyên nhân churn chỉ từ chênh MRR.
- [ ] Không quy công win-back cho marketing nếu thiếu counterfactual đáng tin.
- [ ] Có cân nhắc contribution margin và retention sau comeback, không chỉ MRR mới quay lại.
- [ ] Khi dữ liệu đủ toàn portfolio, không mặc định cần CI lấy mẫu cho số lịch sử.
- [ ] Khi dự báo hoặc thử nghiệm, có uncertainty, thiết kế phù hợp và guardrails.
- [ ] Quyền riêng tư và quyền truy cập paid history/customer data được tuân thủ.
- [ ] Các kết luận ghi rõ **observed**, **modeled** và **causal evidence** nếu có.
- [ ] Có kế hoạch xác minh nguyên nhân, owner và bước tiếp theo thay vì chỉ một KPI.

**Ghi nhớ:** GRR và NRR phải tính trên **cùng những khách có MRR dương ở đầu kỳ** và cùng normalized recurring revenue contract. **GRR** loại expansion; **NRR** cộng expansion của **chính opening cohort**. Khách đã ngừng từ trước rồi quay lại được tính **reactivation ngoài opening cohort**; khách có MRR dương đầu kỳ, gián đoạn giữa kỳ rồi quay lại vẫn thuộc opening cohort khi đo point-to-point retention. Đừng trộn **event-level churn/resume** với **snapshot net movements**, và đừng gọi **tổng MRR tăng do khách mới/win-back** là khả năng giữ doanh thu khách cũ. Trong **DATA_ANALYTICS**, cầu nối doanh thu chỉ đáng tin khi **customer identity, thời điểm, currency, contract MRR, cohort và nguồn dữ liệu** đều được xác minh trước khi đưa ra khuyến nghị.
