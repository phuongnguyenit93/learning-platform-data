# Đo gross retention, net retention và mở rộng tài khoản khi phù hợp

Một nền tảng công nghệ phục vụ doanh nghiệp quản lý tài sản cho thuê có **doanh thu thuê bao định kỳ từ tài khoản doanh nghiệp**. Trong tháng, doanh thu định kỳ tổng cộng tăng từ 400 lên 464 triệu đồng. Báo cáo kinh doanh gọi đó là “tăng trưởng 16%”. Nhưng có một câu hỏi khác: **“Chỉ tính những tài khoản đã là khách hàng ở đầu tháng, doanh thu từ họ được giữ lại bao nhiêu?”** Nếu những khách hàng cũ giảm tổng doanh thu từ 400 còn 364 triệu đồng, tăng trưởng tổng thể đang được bù bởi **khách hàng mới**, chứ không phải sự mở rộng ròng từ khách hàng hiện hữu.

Để phân biệt hai câu chuyện, doanh nghiệp có thể dùng **Gross Revenue Retention (GRR)** và **Net Revenue Retention (NRR)**. GRR cho thấy mức doanh thu định kỳ từ **khách hàng đầu kỳ** còn lại sau khi trừ khách hàng mất và giảm quy mô, **không cho tăng thêm bù trừ**. NRR lấy cùng cohort đầu kỳ nhưng **cho phép expansion** của tài khoản hiện hữu bù lại churn và contraction. Một NRR cao không tự có nghĩa khách hàng đều hài lòng; có thể một vài tài khoản lớn mở rộng rất mạnh trong lúc nhiều tài khoản nhỏ rời đi.

Bài **“Đo gross retention, net retention và mở rộng tài khoản khi phù hợp”** thuộc chương **Giá trị khách hàng** của module **DATA_ANALYTICS**. Module hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Vì vậy, bài học không chỉ đưa ra công thức chia: trọng tâm là **metric contract, dữ liệu đối soát, cầu nối doanh thu, điều kiện áp dụng và cách diễn giải có trách nhiệm**.

**Giới hạn ngữ cảnh quan trọng:** GRR/NRR theo doanh thu định kỳ thường phù hợp khi có **hợp đồng thuê bao, phí sử dụng tài khoản định kỳ, seats hoặc modules gia hạn**. Nếu mô hình kinh doanh chủ yếu là **giao dịch thuê tài sản, hoa hồng hoặc GMV biến động theo nhu cầu**, không được tự gọi tổng giao dịch tháng sau là MRR/NRR thuê bao. Phần sau có hướng dẫn khi nào nên dùng các chỉ số **repeat purchasing, retained GMV hay cohort contribution** thay thế.

*Các ID tài khoản, mốc thời gian, số tiền và kết quả ví dụ đều là giả định phục vụ học tập, không phải dữ liệu thật của tổ chức.*

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **gross revenue retention**, **net revenue retention**, **logo retention**, **new-business growth** và **total recurring revenue growth**.
2. Xác định tập **tài khoản có recurring revenue dương ở đầu kỳ** làm cohort mẫu số.
3. Dựng cầu nối **opening MRR → churn → contraction → expansion → ending MRR**, tách **new logos** khỏi cohort hiện hữu.
4. Tính GRR, NRR và tăng trưởng tổng doanh thu từ một bảng account-level có thể tái lập.
5. Giải thích vì sao **GRR thông thường không vượt 100%**, trong khi **NRR có thể vượt 100%**.
6. Đọc sự khác nhau giữa **tỷ lệ giữ tài khoản** và **tỷ lệ giữ doanh thu**, kể cả khi một khách hàng lớn chi phối kết quả.
7. Xử lý doanh thu theo **thời điểm, tiền tệ, discounts, hủy–tái kích hoạt, account merger, upgrade và downgrade** bằng quy tắc rõ ràng.
8. Phân biệt **expansion thực sự** với tăng giá, thay đổi tỷ giá, one-off fees hoặc sai lệch billing.
9. Tính bridge và retention theo phân khúc mà không lấy trung bình phần trăm không trọng số.
10. Tạo phép tính mẫu bằng **SQL PostgreSQL, Python pandas và R base**, kiểm tra tính cân bằng của doanh thu.
11. Đánh giá tính phù hợp của GRR/NRR với **marketplace giao dịch**, tránh áp dụng MRR khi không có doanh thu định kỳ.
12. Viết khuyến nghị có căn cứ dựa trên retention, concentration, chất lượng tăng trưởng, cohort và guardrails.

## 1. Chốt câu hỏi kinh doanh trước khi chọn retention metric

Từ “retention” có thể chỉ việc **còn tài khoản**, **còn trả tiền**, **giữ được mức doanh thu**, **tiếp tục giao dịch** hoặc **tiếp tục dùng tính năng**. Chúng không cùng một mẫu số.

| Câu hỏi | Chỉ số phù hợp | Đơn vị chính |
| --- | --- | --- |
| Có bao nhiêu tài khoản trả phí đầu kỳ vẫn trả phí cuối kỳ? | **Logo/account retention** | Tài khoản |
| Bao nhiêu doanh thu định kỳ đầu kỳ được bảo toàn mà không nhờ upsell? | **GRR** | Tiền định kỳ từ opening cohort |
| Expansion của khách hàng đầu kỳ có bù churn và contraction không? | **NRR** | Tiền định kỳ từ opening cohort |
| Tổng recurring revenue tăng bao nhiêu? | **Total MRR growth** | Toàn bộ portfolio, gồm khách mới |
| Khách hàng mới đóng góp bao nhiêu MRR cuối kỳ? | **New logo MRR** | Tiền từ khách không thuộc opening cohort |
| Người thuê cũ có tiếp tục gửi yêu cầu hoặc giao dịch? | **Repeat transaction/behavior retention** | Người dùng, giao dịch |
| Nhà cung cấp tài sản có tăng volume giao dịch? | **Retained GMV/take-rate/contribution cohort** khi được định nghĩa rõ | GMV hoặc contribution margin |

**Một decision contract minh họa:**

> “Trong tài khoản doanh nghiệp đã có MRR dương tại 00:00 UTC ngày 01/11/2026, bao nhiêu phần trăm doanh thu định kỳ từ họ còn được duy trì đến 00:00 UTC ngày 01/12/2026, tách phần mất, giảm và mở rộng? Mục tiêu là biết churn/contraction có đang được che bởi tăng trưởng từ tài khoản mới hay không.”

Từ câu hỏi này, doanh nghiệp chọn **GRR và NRR theo opening-account cohort**; không dùng tổng MRR cuối kỳ/tổng MRR đầu kỳ để thay NRR.

### 1.1. Một chỉ số có thể đẹp trong khi chỉ số khác xấu

- **Logo retention cao, GRR thấp:** Nhiều tài khoản còn trả phí nhưng vài tài khoản lớn giảm mạnh; mất nhiều doanh thu dù số khách còn đông.
- **GRR thấp, NRR cao:** Nhiều giảm/mất nhưng một nhóm mở rộng rất mạnh; tăng ròng che rủi ro.
- **NRR dưới 100%, total MRR tăng:** Khách hàng mới bù hơn phần suy giảm ở khách hàng cũ.
- **NRR trên 100%, logo retention thấp:** Một số khách lớn mở rộng đủ bù nhiều khách nhỏ rời đi; chất lượng tệp khách hàng cần xem riêng.

Không nên tìm một “retention KPI” duy nhất cho mọi quyết định. Hãy giữ ít nhất **logo retention, GRR, NRR, new MRR và bridge tuyệt đối** khi mô hình dữ liệu cho phép.

## 2. Định nghĩa doanh thu định kỳ: MRR và ARR không phải mọi khoản thu

**Monthly Recurring Revenue (MRR)** là đại lượng được chuẩn hóa theo tháng từ các khoản **lặp lại theo hợp đồng/chính sách doanh thu** phù hợp. **Annual Recurring Revenue (ARR)** đôi khi được tính như MRR × 12 ở cùng snapshot nếu các giả định chuẩn hóa nhất quán; ARR không mặc nhiên bằng doanh thu ghi nhận theo chuẩn kế toán trong năm.

### 2.1. Các khoản có thể vào recurring revenue

Ví dụ đối với một SaaS dành cho doanh nghiệp quản lý cho thuê:
- Phí nền tảng hàng tháng cho tài khoản.
- Số seat doanh nghiệp có phí định kỳ.
- Phí module trả định kỳ khi đã được quyền sử dụng.
- Phần subscription contract đã chuẩn hóa theo kỳ tháng.
- Giá thuê bao đã điều chỉnh discount có tính lặp lại theo contract nếu metric quy định như vậy.

### 2.2. Các khoản thường không nên tự đưa vào MRR

- Phí thiết lập/onboarding thu **một lần**.
- Phí phạt, hoàn tiền một lần, điều chỉnh billing không lặp lại.
- Tiền đặt cọc của người thuê hoặc tiền đi qua tài khoản hộ chủ tài sản.
- GMV toàn bộ giao dịch thuê, nếu chỉ một phần là doanh thu nền tảng.
- Hoa hồng giao dịch thay đổi ngẫu nhiên theo từng booking mà không có cam kết doanh thu định kỳ.
- Thuế thu hộ hoặc khoản pass-through không phải doanh thu doanh nghiệp.
- Doanh thu ghi nhận kế toán theo tháng nếu lệch bản chất với contracted recurring run rate.

**Cần có định nghĩa từ Finance/RevOps/Analytics Engineering**: gross hay net of recurring discounts, currency base, treatment của annual plans, annual prepayments, usage commitments và bad debt. Không gọi tất cả dòng invoice thành recurring MRR.

### 2.3. Ví dụ chuẩn hóa kỳ thanh toán

Một hợp đồng phí **120 triệu đồng/năm** trả một lần đầu năm, không đổi điều khoản, có thể có **normalized MRR = 10 triệu đồng** trong hệ thống subscription metrics. Không ghi **120 triệu MRR** vào tháng thanh toán và **0 MRR** trong 11 tháng sau chỉ vì tiền mặt đi qua ngân hàng như vậy.

Tương tự, không lấy **doanh thu được ghi nhận 10 triệu** rồi gọi là **MRR từ hợp đồng** nếu thời điểm và cách ghi nhận không phù hợp. Hai chỉ số có thể gần nhau nhưng cần ledger và quy tắc riêng.

## 3. Cohort và mẫu số: “khách hàng đầu kỳ” là ai?

Đối với GRR/NRR truyền thống, chọn tập:

\[
C_0=\{i: \mathrm{MRR}_i(t_0)>0\},
\]

với \(t_0\) là **mốc đầu kỳ** được đóng băng. MRR đầu kỳ:

\[
M_0=\sum_{i\in C_0}\mathrm{MRR}_i(t_0).
\]

Mẫu số là **doanh thu định kỳ đầu kỳ của chính cohort này**, không phải:
- Tổng MRR của cả người mới đến trong kỳ.
- Tổng MRR cuối kỳ.
- Số lượng tài khoản.
- Doanh thu giao dịch/GMV không phải recurring.
- MRR của khách hàng ở cuối kỳ được truy ngược bằng trạng thái hiện tại.

### 3.1. Đơn vị account và cách xác định account identity

Một công ty có thể có nhiều user, nhiều workspace và nhiều subscription item. Tùy mục tiêu:
- **B2B account:** Tính theo `billing_account_id` / customer organization, tổng các subscription items hợp lệ.
- **Workspace-level:** Chỉ hợp lý nếu mỗi workspace có contract và vòng đời độc lập.
- **User-level paid subscription:** Có thể dùng user là subscription entity nếu thật sự người dùng tự trả phí.
- **Multi-entity enterprise:** Cần chính sách khi các tài khoản con thuộc cùng pháp nhân, sáp nhập, tách hoặc chuyển billing owner.

Không lấy user login làm logo nếu một doanh nghiệp có 30 seat. Một tổ chức vẫn giữ hợp đồng dù 5 nhân viên đổi tài khoản; logo không nên bị tính churn chỉ vì user IDs biến động.

### 3.2. Mốc đầu kỳ và cuối kỳ phải nhất quán

Ví dụ tháng 11/2026:
- `t0 = 2026-11-01T00:00:00Z`.
- `t1 = 2026-12-01T00:00:00Z`.
- Opening MRR: trạng thái hợp lệ **ngay tại t0**.
- Closing MRR: trạng thái hợp lệ **ngay tại t1**.
- Contract intervals nên dùng **nửa mở `[valid_from, valid_to)`** để không đếm hai lần ở ranh.
- Có **as-of data snapshot** và ingestion/billing close để tránh con số thay đổi vì backfill.
- Nếu kỳ tài chính dùng múi giờ hay ngày chốt khác, phải ghi rõ mốc và chính sách.

Một báo cáo “MRR November” không nên lúc thì lấy cuối ngày 30/11, lúc thì lấy đầu ngày 01/11 mà không chuẩn hóa thời điểm.

## 4. Revenue bridge: phân biệt năm dòng thay đổi chính

Với **cùng cohort \(C_0\)**, đặt \(\mathrm{MRR}_{i,0}\) và \(\mathrm{MRR}_{i,1}\) là MRR đầu và cuối kỳ, theo cùng định nghĩa/tiền tệ.

**Churn MRR:** Tài khoản đầu kỳ có MRR dương, cuối kỳ về **0**:

\[
Churn
=
\sum_{i\in C_0:\,MRR_{i,1}=0}MRR_{i,0}.
\]

**Contraction MRR:** Tài khoản còn trả phí nhưng giảm mức MRR:

\[
Contraction
=
\sum_{i\in C_0:\,0<MRR_{i,1}<MRR_{i,0}}
(MRR_{i,0}-MRR_{i,1}).
\]

**Expansion MRR:** Tài khoản đầu kỳ có MRR dương và cuối kỳ tăng:

\[
Expansion
=
\sum_{i\in C_0:\,MRR_{i,1}>MRR_{i,0}}
(MRR_{i,1}-MRR_{i,0}).
\]

**Existing cohort ending MRR:** Tổng MRR cuối kỳ của \(C_0\):

\[
M_{1,\mathrm{existing}}
=
M_0-Churn-Contraction+Expansion.
\]

**New MRR:** MRR ở \(t_1\) từ những tài khoản **không có MRR dương tại t0** và được phân loại là **new/reactivated** theo contract:

\[
M_{1,\mathrm{total}}
=
M_{1,\mathrm{existing}}+M_{1,\mathrm{other}}.
\]

Trong một bridge đơn giản **không có reactivation của tài khoản lịch sử, acquisition/merger, FX adjustment hay những loại ngoại lệ khác**, \(M_{1,\mathrm{other}}\) có thể ghi là **New Logo MRR**.

### 4.1. GRR và NRR tính từ opening cohort

\[
\boxed{
GRR
=
\frac{M_0-Churn-Contraction}{M_0}
}.
\]

\[
\boxed{
NRR
=
\frac{M_0-Churn-Contraction+Expansion}{M_0}
=
\frac{M_{1,\mathrm{existing}}}{M_0}
}.
\]

Khi \(M_0>0\) và MRR hợp lệ **không âm**, dạng GRR tiêu chuẩn thuộc \([0,100\%]\). NRR có thể **trên 100%** nếu expansion vượt churn và contraction. Nếu \(M_0=0\), tỷ lệ không xác định: ghi **N/A** thay vì chia 0 hoặc tự thay bằng 100%.

Một phép kiểm tra:

\[
NRR-GRR=\frac{Expansion}{M_0}.
\]

Đẳng thức đúng khi **cả hai metric sử dụng cùng cohort, opening denominator và convention thành phần**. Không dùng nó với hai báo cáo có cách xử lý FX, account hoặc reactivation khác nhau.

### 4.2. Quy tắc “đầu–cuối kỳ” khác event-level movement bridge

Một account có thể:
- Mở đầu 100.
- Thêm seats lên 120 giữa tháng.
- Hạ xuống 90 cuối tháng.

Với **point-in-time net account bridge** dùng trong bài, account đóng góp **contraction 10** (100→90), không đồng thời expansion 20 và contraction 30. Nếu muốn **gross in-period movements**, có thể báo riêng **+20 upsell, −30 downgrade**, nhưng phải có movement ledger và quy tắc không đếm trùng. Hai bảng bridge khác nhau **về convention**, dù cùng đưa về ending MRR 90.

Đừng gọi mọi event upgrade trong kỳ là “expansion NRR” khi account cuối kỳ đã giảm ròng. Bài chọn **net change trên từng tài khoản đầu kỳ giữa hai snapshot**, để phép tính GRR/NRR tái lập được.

## 5. Bộ số chính: tám tài khoản đầu kỳ và hai khách hàng mới

*Dataset giả định này dùng đơn vị **triệu VND MRR/tháng**, đã chuẩn hóa cùng currency và cùng định nghĩa recurring revenue. Mọi tài khoản A–H có opening MRR dương vào 01/11/2026. D và các tài khoản còn lại được đánh giá ở 01/12/2026; I và J là khách hàng mới, không có MRR dương tại t0. Không có reactivation, FX hoặc one-off fee trong bài toán này.*

| Account | Plan tại đầu kỳ | MRR 01/11 | MRR 01/12 | Diễn biến trong bridge |
| --- | --- | ---: | ---: | --- |
| **A** | Enterprise | **100** | **120** | Expansion +20 |
| **B** | Business | **80** | **90** | Expansion +10 |
| **C** | Business | **60** | **45** | Contraction −15 |
| **D** | Enterprise | **50** | **0** | Churn −50 |
| **E** | Pro | **40** | **40** | Không đổi |
| **F** | Pro | **30** | **24** | Contraction −6 |
| **G** | Pro | **20** | **25** | Expansion +5 |
| **H** | Pro | **20** | **20** | Không đổi |
| **I** | Khách mới | **0** | **70** | New MRR +70 |
| **J** | Khách mới | **0** | **30** | New MRR +30 |

Cả 10 account IDs là **định danh giả**. Plan là **snapshot đầu kỳ** của A–H để phân khúc; không giả định có chuyển plan nếu bảng không ghi.

### 5.1. Opening recurring revenue

\[
M_0=100+80+60+50+40+30+20+20
=\boxed{400\text{ triệu VND MRR}}.
\]

Tài khoản I/J **không vào mẫu số**, vì opening MRR của họ bằng 0.

### 5.2. Churn, contraction và expansion

Churn:
\[
Churn=50\text{ (account D)}.
\]

Contraction:
\[
Contraction=15+6=\boxed{21}.
\]

Expansion:
\[
Expansion=20+10+5=\boxed{35}.
\]

MRR cuối kỳ của cohort đầu kỳ:

\[
M_{1,\mathrm{existing}}
=400-50-21+35
=\boxed{364}.
\]

Đối chiếu trực tiếp: \(120+90+45+0+40+24+25+20=364\). Hai cách phải khớp.

### 5.3. New logo MRR và tổng MRR cuối kỳ

Khách mới I/J đóng góp:

\[
New\ MRR=70+30=\boxed{100}.
\]

\[
M_{1,\mathrm{total}}=364+100
=\boxed{464}.
\]

Cầu nối:

~~~text
ĐẦU KỲ 01/11                      400
   - Churn (D)                     -50
   - Contraction (C,F)             -21
   + Expansion (A,B,G)             +35
                                     ---
MRR CUỐI KỲ CỦA OPENING COHORT    364
   + New logo MRR (I,J)           +100
                                     ---
TỔNG MRR CUỐI KỲ 01/12            464
~~~

**Cùng tăng trưởng tổng +64 triệu**, nhưng account hiện hữu **giảm ròng 36 triệu**. Đây là lý do total MRR growth và NRR trả lời hai câu hỏi khác nhau.

## 6. Tính GRR, NRR và phân rã tăng trưởng đúng mẫu số

### 6.1. GRR: doanh thu còn giữ nếu bỏ qua mọi expansion

\[
GRR
=
\frac{400-50-21}{400}
=\frac{329}{400}
=\boxed{82{,}25\%}.
\]

Có nghĩa: ở đầu kỳ, 400 triệu MRR từ 8 khách hàng; nếu **không cho doanh thu tăng thêm của khách cũ bù mất mát**, phần giữ lại tương đương 329 triệu, bằng **82,25%**. GRR không phải 7/8 logos còn trả tiền; logo retention là chỉ số khác.

### 6.2. NRR: doanh thu ròng của cùng opening cohort

\[
NRR
=
\frac{400-50-21+35}{400}
=\frac{364}{400}
=\boxed{91\%}.
\]

Chênh:

\[
NRR-GRR
=91\%-82{,}25\%
=\boxed{8{,}75\text{ điểm phần trăm}},
\]

khớp \(Expansion/M_0=35/400=8{,}75\%\).

**NRR 91% không có nghĩa** 91% tài khoản còn hoạt động. Nó có nghĩa ending MRR từ **chính tám account đầu kỳ** bằng 91% opening MRR của họ.

### 6.3. Tổng MRR growth có thể dương dù NRR dưới 100%

\[
Growth_{\mathrm{total}}
=\frac{464-400}{400}
=\boxed{+16\%}.
\]

Về số tuyệt đối:

\[
\underbrace{-36}_{\text{net change existing}}
+
\underbrace{100}_{\text{new}}
=\boxed{+64}.
\]

Cần đặt cạnh nhau:

| Chỉ số | Tử số / mẫu số | Kết quả | Câu hỏi |
| --- | --- | ---: | --- |
| **GRR** | 329 / 400 | **82,25%** | Giữ bao nhiêu nếu không có expansion? |
| **NRR** | 364 / 400 | **91%** | Doanh thu từ cohort cũ giữ ròng bao nhiêu? |
| **Opening logo retention** | 7 / 8 | **87,5%** | Bao nhiêu tài khoản đầu kỳ còn MRR dương? |
| **Total MRR growth** | (464−400)/400 | **+16%** | Toàn danh mục có tăng tổng quy mô không? |
| **New MRR share of closing** | 100 / 464 | **21,55%** | Bao nhiêu phần closing đến từ khách mới? |

Với câu hỏi “Khách hàng hiện hữu có khỏe hơn không?”, chỉ dùng **+16% total growth** sẽ **che GRR thấp và NRR dưới 100%**. Nhưng GRR/NRR cũng không nói đầy đủ **vì sao** họ giảm, hoặc việc giảm có tránh được hay không.

### 6.4. Định nghĩa monetary retention khác “net logo growth”

Có tổ chức dùng cụm “net retention” để chỉ **số khách còn sau khi thêm khách mới**. Cách gọi này dễ nhầm với **Net Revenue Retention**. Để tránh sai nghĩa, báo rõ:

- **Logo retention:** 7/8 = 87,5%.
- **NRR (revenue):** 364/400 = 91%.
- **Net number of paying accounts:** đầu 8, cuối 9 (7 hiện hữu còn trả tiền + 2 mới), **tăng 1 account**, tức +12,5% về số logo tổng.

**Không đặt nhãn “NRR = 9/8 = 112,5%”**; đó là tăng trưởng tổng logo nếu dùng định nghĩa riêng, không phải NRR doanh thu từ opening cohort.


## 7. Logo retention, revenue retention và rủi ro tập trung khách hàng

Doanh thu không phân phối đều cho mọi tài khoản. Một khách Enterprise 100 triệu MRR có trọng số doanh thu lớn hơn một khách Pro 20 triệu MRR, nhưng **logo retention** chỉ tính cả hai là **một khách**.

### 7.1. Công thức logo retention

Đặt \(L_0=|C_0|\) là số tài khoản có MRR dương đầu kỳ. Đặt \(L_{retained}\) là số tài khoản thuộc \(C_0\) còn MRR dương cuối kỳ.

\[
Logo\ Retention
=
\frac{L_{retained}}{L_0}.
\]

Trong bảng A–H:
- Đầu kỳ: **8 logos**.
- Cuối kỳ, trong chính cohort: A, B, C, E, F, G, H = **7 logos**.
- D về 0 = **1 logo churn**.

\[
Logo\ Retention=\frac{7}{8}=\boxed{87{,}5\%}.
\]

\[
Logo\ Churn\ Rate=1-\frac78=\boxed{12{,}5\%}.
\]

**Logo retention 87,5%** có thể đi kèm **GRR 82,25%** vì doanh thu churn/contraction **không đồng đều** giữa các tài khoản.

### 7.2. Một account churn lớn ảnh hưởng tỷ lệ doanh thu khác một account nhỏ

Trong ví dụ, D mất 50 trên opening MRR 400, tức **12,5 điểm phần trăm của opening MRR**. Đây là đúng **1 logo trong 8 logos**. Nếu D chỉ có opening MRR 2 triệu, logo churn vẫn 1/8, nhưng ảnh hưởng lên revenue retention giảm đáng kể.

Vì vậy:
- Logo retention có ích cho câu hỏi **bao nhiêu khách hàng còn trả phí**.
- GRR/NRR có ích cho câu hỏi **bao nhiêu giá trị định kỳ còn lại**.
- Nên báo thêm **median account MRR**, distribution, contribution của top accounts và percent expansion/churn tập trung.

### 7.3. Một vài khách lớn có thể che vấn đề rộng

Giả sử trong một tình huống khác có 100 tài khoản đầu kỳ. 90 tài khoản nhỏ co lại hoặc rời đi, còn 10 tài khoản rất lớn tăng mạnh. **NRR có thể vượt 100%**, dù một phần lớn số logos đang suy yếu. Nếu chỉ đọc NRR, nhóm sản phẩm có thể bỏ sót trải nghiệm của khách nhỏ, độ lệ thuộc vào top accounts và khả năng tái diễn doanh thu mở rộng.

Các phép kiểm tra nên có:
- Tỷ lệ **logos churn** và **logos contraction**.
- Tổng **churn + contraction** theo top accounts và segment.
- Tỷ lệ **expansion concentration**: top 1/top 5 khách đóng góp bao nhiêu expansion.
- **GRR theo segment** để xem nơi churn/contraction tập trung.
- Lý do hủy, downgrade và giảm seats.
- Khác biệt giữa **customer retention** và **subscription item retention**.

Không kết luận “khách hàng hài lòng” chỉ từ một tỷ lệ tiền tệ; cần dùng evidence từ hành vi, nhu cầu, hợp đồng và phản hồi.

## 8. Phân tích theo segment: gộp bằng doanh thu, không bình quân tỷ lệ

Plan đầu kỳ cho A–H là:
- **Enterprise:** A=100→120, D=50→0.
- **Business:** B=80→90, C=60→45.
- **Pro:** E=40→40, F=30→24, G=20→25, H=20→20.

Bảng bridge theo **plan tại đầu kỳ**, không tự phân loại account theo plan cuối kỳ sau khi upgrade/downgrade.

| Opening plan | Start MRR | Churn | Contraction | Expansion | End existing MRR |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Enterprise** | **150** | **50** | 0 | **20** | **120** |
| **Business** | **140** | 0 | **15** | **10** | **135** |
| **Pro** | **110** | 0 | **6** | **5** | **109** |
| **Tổng** | **400** | **50** | **21** | **35** | **364** |

### 8.1. Tính theo segment

Enterprise:

\[
GRR_E=\frac{150-50}{150}
=\boxed{66{,}67\%},
\quad
NRR_E=\frac{120}{150}=\boxed{80\%}.
\]

Business:

\[
GRR_B=\frac{140-15}{140}
=\boxed{89{,}29\%},
\quad
NRR_B=\frac{135}{140}
\approx\boxed{96{,}43\%}.
\]

Pro:

\[
GRR_P=\frac{110-6}{110}
\approx\boxed{94{,}55\%},
\quad
NRR_P=\frac{109}{110}
\approx\boxed{99{,}09\%}.
\]

Đọc kết quả có trách nhiệm:
- Enterprise có mức revenue churn lớn trong dữ liệu giả định này vì D về 0; **chỉ có 2 Enterprise accounts**, nên một khách có thể chi phối mạnh.
- Pro có NRR gần 100% nhưng vẫn có contraction tại F và expansion tại G.
- Business có expansion B bù một phần contraction C, song tổng còn dưới 100%.

### 8.2. Vì sao không lấy trung bình ba NRR?

Trung bình không trọng số:

\[
(80\%+96{,}43\%+99{,}09\%)/3
\approx\boxed{91{,}84\%}.
\]

Nhưng tỷ lệ tổng đúng:

\[
NRR_{\mathrm{all}}
=\frac{120+135+109}{150+140+110}
=\frac{364}{400}
=\boxed{91\%}.
\]

Khác biệt đến từ **mẫu số MRR khác nhau**. Với chỉ số **đô-la/đồng giữ lại trên toàn portfolio**, phải gộp tử số/mẫu số hoặc dùng trọng số \(StartMRR_s/M_0\). Bình quân tỷ lệ ngang nhau chỉ hợp lý nếu chủ đích muốn mỗi **segment** có trọng số như nhau, và khi đó phải đặt **tên estimand khác**.

### 8.3. Cohort được định nghĩa trước khi biết outcome

Nếu phân nhóm theo **plan cuối kỳ**, các account đã downgrade có thể bị chuyển khỏi nhóm xuất phát, và account churn không còn plan cuối kỳ; điều này làm các nhóm so không còn đại diện cho **quần thể đầu kỳ**. Đối với retention theo plan, nên snapshot **plan tại \(t_0\)**, không tái gán bằng kết quả sau biến cố.

Có thể báo thêm **current-plan contribution** cho mục đích vận hành cuối kỳ, nhưng đó là một phân tích khác, không thay GRR/NRR của opening-plan cohorts.

## 9. Khi NRR vượt 100% nhưng GRR vẫn thấp

Xét **bộ số giả định độc lập** với bảng A–J; không cộng các con số giữa hai tình huống:

| Thành phần | Triệu VND MRR |
| --- | ---: |
| Opening MRR của khách cũ | **1.000** |
| Churn MRR của khách cũ | **80** |
| Contraction MRR của khách cũ | **100** |
| Expansion MRR của khách cũ | **250** |
| Ending MRR của opening cohort | **1.070** |

\[
GRR
=\frac{1.000-80-100}{1.000}
=\boxed{82\%}.
\]

\[
NRR
=\frac{1.000-80-100+250}{1.000}
=\boxed{107\%}.
\]

Tình huống này cho thấy:
- **18% opening MRR** bị mất hoặc giảm nếu không tính bù expansion.
- **25% opening MRR** được bổ sung bởi expansion.
- Kết quả ròng của cohort là **+7%**.

**NRR 107% không xóa rủi ro GRR 82%.** Nếu expansion 250 chỉ đến từ một tài khoản bất thường và không thể duy trì, khả năng tăng trưởng tương lai có thể kém ổn định. Cần xem **concentration, contractual term, recurring nature và lịch sử nhiều kỳ**.

### 9.1. “Net retention vượt 100%” không có nghĩa 107% logos còn lại

Logo retention, dù đo dưới định nghĩa thông thường, không thể lớn hơn 100% khi chỉ xét cohort ban đầu và mỗi logo được đếm một lần. NRR >100% biểu thị **doanh thu định kỳ ròng từ khách cũ tăng**, không phải phát sinh thêm khách mới trong opening cohort.

### 9.2. Dùng GRR và NRR để ưu tiên câu hỏi khác nhau

- **GRR thấp:** Ưu tiên tìm nguyên nhân churn/contraction; xem value realization, hủy, downtime, chất lượng dịch vụ và cạnh tranh.
- **NRR cao nhưng GRR thấp:** Kiểm tra expansion có phân tán/lặp lại không; tránh che “leaky bucket”.
- **GRR cao, NRR xấp xỉ 100%:** Doanh thu giữ tốt nhưng cơ hội upsell hiện tại có thể hạn chế hoặc chưa triển khai; chưa kết luận sản phẩm “không tăng trưởng”.
- **GRR và NRR thấp:** Cần xem cùng lúc mất khách, giảm sử dụng, chuyển đổi gói và hiệu quả giữ chân.

Không gắn ngưỡng “GRR tốt phải ≥X” hay “NRR đẹp phải ≥Y” như chuẩn mọi thị trường; mục tiêu phụ thuộc đơn vị kinh doanh, pricing model, hợp đồng và cohort mix.

## 10. Expansion account: mở rộng thật hay thay đổi thước đo?

**Expansion** trong bridge là **chênh tăng recurring MRR ròng ở những tài khoản đã có MRR dương đầu kỳ**. Nhưng nguồn tăng có thể khác nhau:
- Thêm **seats/người dùng có trả phí**.
- Nâng từ plan thấp lên plan cao.
- Mua thêm **module/add-on** định kỳ.
- Mở rộng tài khoản ở workspace/khu vực mới **trong cùng billing customer**.
- Sử dụng vượt cam kết nếu recurring-metric contract bao gồm phần usage đã đạt tính lặp lại.
- Tăng giá hợp đồng, hết discount, đổi tỷ giá báo cáo.

Không phải mọi nguồn là **product-led value expansion**. Muốn khuyến nghị upsell, cần tách **quantity growth**, **price/mix**, **FX**, **discount expiration** và các adjustment khác.

### 10.1. Ví dụ cùng tăng 20 nhưng hai nguyên nhân

**Trường hợp A — mở rộng seats:**
- Đầu kỳ: 10 seats × 10 triệu/seat/tháng = 100 triệu.
- Cuối kỳ: 12 seats × 10 triệu/seat/tháng = 120 triệu.
- Expansion = +20 triệu do **tăng số seats**.

**Trường hợp B — tăng đơn giá:**
- Đầu kỳ: 10 seats × 10 = 100 triệu.
- Cuối kỳ: 10 seats × 12 = 120 triệu.
- Expansion trong NRR bridge theo doanh thu = +20 triệu, nhưng **không chứng minh thêm 2 users/seats hoặc tăng usage**.

Nếu mục tiêu là **đánh giá doanh thu từ account**, cả hai có thể là recurring expansion theo quy ước tiền tệ. Nếu mục tiêu là **phát hiện product adoption/seat growth**, trường hợp B phải được phân loại riêng là **price-driven**.

### 10.2. Tách price và quantity theo một quy ước nhất quán

Giả sử một subscription item có:

\[
MRR=q\times p,
\]

với \(q\) là seats và \(p\) là recurring monthly price/seat. Nếu \(q_0=10,p_0=10,q_1=12,p_1=11\):

\[
MRR_0=100,\qquad MRR_1=132,\qquad \Delta MRR=32.
\]

Có thể phân rã **price-first**:

\[
\Delta MRR
=
q_0(p_1-p_0)+(q_1-q_0)p_1.
\]

\[
=10(11-10)+(12-10)\cdot11
=\boxed{10+22=32}.
\]

Hoặc **quantity-first**:

\[
\Delta MRR
=
(q_1-q_0)p_0+q_1(p_1-p_0)
=\boxed{20+12=32}.
\]

Hai cách phân rã **đều cộng đúng 32**, nhưng phân bổ **tương tác price × quantity** khác nhau. Không trộn hai convention giữa các kỳ rồi giải thích “seat-driven growth tăng”. Nếu cần so động lực tăng trưởng, ghi rõ phương pháp phân rã, product mix và chính sách discount.

### 10.3. Expansion cần được phân biệt với “mở rộng khả năng phục vụ”

Trong nền tảng cho thuê:
- **Expansion tài khoản đối tác** có thể là thêm listing inventory hoặc nhiều chi nhánh, nhưng chỉ trở thành **MRR expansion** nếu hợp đồng định kỳ thật sự tăng tiền.
- **Tăng giao dịch** của một nhà cung cấp có thể là tăng GMV hoặc commission, **không phải MRR expansion** nếu không có contracted recurring component.
- **Tăng số user miễn phí** trong tài khoản doanh nghiệp không làm tăng MRR nếu hợp đồng flat fee.
- **Tăng seats trả phí** có thể làm tăng recurring MRR ngay cả khi actual app usage chưa tăng; cần theo dõi utilization riêng.

Không đánh đồng **business footprint expansion**, **usage expansion** và **revenue expansion**.

## 11. Hủy, tái kích hoạt, chuyển gói và những account biến động trong kỳ

### 11.1. Churn tại cuối kỳ hay churn event giữa kỳ?

Một account có MRR 100 tại \(t_0\), hủy ngày 10, tái kích hoạt và có MRR 100 tại \(t_1\). Trong **point-in-time opening/closing snapshot**, account đó:
- Opening MRR = 100.
- Closing MRR = 100.
- **NRR contribution =100/100**, không giảm ròng.
- Có **in-period churn và reactivation events**, nhưng không thể phát hiện từ hai snapshot đơn giản.

Nếu nhu cầu là đo **vòng đời hợp đồng/sự cố gián đoạn**, cần movement/event ledger riêng. NRR point-in-time không thay thế cancellation/churn incidence. Có thể báo “gross churn event during period” riêng và giữ cầu nối snapshot được đối soát.

### 11.2. Người trả phí cũ đã churn trước t0 rồi quay lại kỳ này

Account K có MRR=0 tại đầu kỳ và MRR=40 cuối kỳ, nhưng đã là khách trả phí năm ngoái. K **không thuộc opening MRR cohort \(C_0\)**. Thường nên đưa vào dòng **reactivation MRR**, không gọi là **new-logo MRR** nếu muốn phân biệt khách thật sự mới với khách quay lại.

Cầu nối mở rộng:

\[
M_{1,\mathrm{total}}
=
M_{1,\mathrm{existing}}
+New\ Logo\ MRR
+Reactivation\ MRR
+Other\ Adjustments,
\]

với các thành phần không trùng nhau. **Reactivation không vào numerator NRR của opening cohort nếu opening MRR=0**, vì không có recurring revenue đầu kỳ của account ấy để giữ lại trong mẫu số.

### 11.3. Multiple subscriptions trong một account

Giả sử một account có:
- Module A: 100→80 (contraction 20).
- Module B: 0→30 (new module expansion 30).
- Tổng account: 100→110 (net expansion 10).

Nếu bridge theo **account net change**, expansion đóng góp **10**, không đồng thời contraction 20 và expansion 30. Nhưng **product-level movement ledger** có thể ghi rõ hai dòng −20 và +30 để giải thích mix.

Không có một cách duy nhất cho mọi phân tích, nhưng phải ghi convention: **account net bridge** hay **subscription-item gross movement bridge**. Trộn hai cách trong cùng bảng sẽ làm GRR/NRR không khớp hoặc khó so.

### 11.4. Sáp nhập, tách và chuyển billing owner

Khi hai tài khoản A và B nhập thành C:
- Nếu chỉ dựa `billing_account_id`, A/B có thể bị coi churn và C là khách mới.
- Nhưng về kinh tế có thể chỉ là **account migration** dưới cùng doanh nghiệp.
- Cần canonical customer mapping và chính sách **merger/split/transfer** theo customer hierarchy/version.
- Nếu doanh nghiệp **thật sự mua lại** danh mục hoặc chuyển doanh thu từ tổ chức khác, có thể cần dòng **acquisition/transfer adjustment** riêng thay vì “organic NRR”.

Không lặng lẽ sửa lịch sử tên account để làm NRR cao hơn. Phải lưu mapping và cách restatement để người đọc tái lập.

### 11.5. Refund, discount và kỳ dùng thử

- **Free trial** có MRR 0: thường không thuộc opening paid cohort; khi chuyển trả phí là new paying contribution, không phải expansion của paid opening cohort.
- **Recurring discount** giảm hoặc hết hạn có thể thay MRR theo chính sách, cần phân loại price/discount effect.
- **One-off credit/refund** không nên tự biến thành MRR contraction/churn nếu không thay recurring contract.
- **Non-payment:** Hợp đồng còn hiệu lực nhưng bị treo dịch vụ có thể được ghi theo chính sách “contracted MRR”, “billed MRR” hoặc “collectible MRR” khác nhau; không gộp nếu Finance chưa xác nhận.
- **Mid-month cancellation:** Cần nhất quán với **snapshot MRR tại t1**, không tự dùng recognized partial-month revenue như run rate.

## 12. FX, giá, doanh thu được ghi nhận và khả năng so sánh kỳ

### 12.1. Reported-currency NRR có thể bị biến động tỷ giá

Một account nước ngoài có recurring MRR **1.000 USD** tại cả \(t_0\) và \(t_1\). Không có churn, contraction hay expansion theo giá gốc. Nhưng nếu đổi sang VND theo tỷ giá tại từng ngày, doanh thu báo cáo có thể tăng/giảm chỉ vì FX.

Để hiểu **organic retention**, nhiều tổ chức bổ sung:
- **Reported NRR:** Theo policy quy đổi báo cáo.
- **Constant-currency NRR:** Giữ một tỷ giá tham chiếu cố định cho cả hai mốc trong kỳ so, cùng account cohort.

Cần ghi rõ policy currency conversion, ngày tham chiếu và cách xử lý thay đổi tiền tệ hợp đồng. Không cộng tổng MRR của USD và VND khi chưa quy đổi nhất quán, và không gọi FX gain là expansion seats.

### 12.2. MRR khác doanh thu được ghi nhận và cash collection

Một account có hợp đồng annual prepaid vẫn có normalized recurring run rate; số tiền được **thu một lần** không làm MRR tháng ấy tăng bằng số tiền thu. Revenue recognition theo chuẩn kế toán có thể khác snapshot contracted MRR khi có proration, performance obligations hoặc điều kiện ghi nhận.

Khi báo **customer value**, có thể cần nhiều lớp:
- Contracted recurring run rate.
- Billed recurring amounts.
- Recognized subscription revenue.
- Cash collection.
- Contribution margin / gross margin nếu tính economics.
- Lifetime value hoặc cohort contribution dựa trên kỳ dài hơn.

**Không đổi tên các lớp ấy thành GRR/NRR mà giữ cùng công thức** nếu nguồn và đơn vị khác. Nếu muốn đo recurring realized revenue retention, cần đặt tên và hợp đồng riêng, tránh so trực tiếp với SaaS NRR từ contracted MRR.

### 12.3. Những kiểm tra tạo sai số âm thầm

- Account đổi currency rồi bị nhân tỷ giá hai lần.
- Annual plan bị ghi full annual payment trong một tháng.
- Free trials được cộng vào opening paying cohort dù giá bằng 0.
- Refund một lần bị trừ khỏi recurring MRR.
- Month-end chốt khác timezone dẫn tới chuyển kỳ.
- Multi-product JOIN nhân subscription items thành nhiều dòng.
- Subscription có valid_from/valid_to chồng lấn.
- Giá đầu và cuối kỳ dùng price list **hôm nay**, không phải contract effective price tại mỗi ngày.
- Account ID migration gây churn/new giả.
- Partial MRR snapshot và recognized revenue bị trộn.

Các vấn đề này phải được giải quyết ở **data contract và đối soát ledger**, không thể sửa chỉ bằng một phép tính tỷ lệ.


## 13. Khi nào GRR/NRR **không** phù hợp với nền tảng giao dịch?

Một marketplace cho thuê có thể tạo doanh thu chủ yếu từ **hoa hồng trên giao dịch thành công**. Người dùng có thể thuê một tài sản năm nay và không thuê thêm trong 12 tháng vì nhu cầu tự nhiên ít lặp. Chủ tài sản có thể giao dịch theo mùa, không có cam kết trả phí mỗi tháng.

Trong tình huống ấy:
- **GMV** là giá trị giao dịch, không nhất thiết là doanh thu thuộc nền tảng.
- **Revenue** từ take rate có thể biến động theo volume, hủy/hoàn trả và seasonality.
- **MRR/ARR** từ subscription chỉ có nếu có hợp đồng/định nghĩa recurring hợp lệ.
- **Logo retention theo trả phí** cũng có thể không có nghĩa khi khách là người giao dịch lẻ không trả phí định kỳ.

**Không lấy GMV tháng 12 của các khách đã giao dịch tháng 11 rồi gọi đó là “SaaS NRR”**. Đó có thể là **cohort GMV retention** theo một định nghĩa khác, cần ghi rõ tính biến động và thời điểm.

### 13.1. Một ví dụ giao dịch độc lập

Giả sử cohort có **100 người thuê** đã hoàn tất giao dịch trong quý Q1, với **GMV hợp lệ 1.000 triệu VND**. Trong Q2:
- Những người thuộc **chính cohort Q1** tạo GMV hợp lệ **700 triệu**.
- Khách giao dịch mới ngoài cohort tạo GMV **500 triệu**.
- Tổng Q2 GMV đạt **1.200 triệu**.

Từ dữ liệu đó:

\[
\text{Q2 GMV của Q1 cohort}/\text{Q1 GMV của Q1 cohort}
=\frac{700}{1.000}=\boxed{70\%}.
\]

\[
\text{Total GMV growth}
=\frac{1.200-1.000}{1.000}
=\boxed{20\%}.
\]

Nhưng **70% ở đây không phải GRR 70% hoặc NRR 70% của subscription MRR**, vì:
- Các giao dịch là hành vi có thể không lặp mỗi quý.
- Giá trị mỗi chuyến/giao dịch khác nhau và có mùa vụ.
- GMV có thể chứa tiền chủ tài sản nhận; doanh thu thật của nền tảng chỉ là một phần.
- Không có hợp đồng recurring ở mẫu số.
- “Churn” theo không giao dịch quý sau có thể phản ánh **đã hoàn thành nhu cầu thuê** chứ không phải rời bỏ sản phẩm.

Nếu muốn đánh giá **tái sử dụng sản phẩm**, có thể đo số người giao dịch Q1 quay lại giao dịch Q2, số giao dịch/người, thời gian tới giao dịch kế tiếp, contribution margin và chất lượng outcome. Nếu muốn đo **giá trị từ đối tác cung cấp**, định nghĩa riêng retained supplier contribution hoặc listing activity.

### 13.2. Khi nào vẫn dùng GRR/NRR được trên marketplace?

Nếu cùng marketplace có:
- Gói **subscription định kỳ cho nhà quản lý tài sản**.
- Phí **seat hàng tháng** cho phần mềm quản trị.
- Add-on có **recurring contract** rõ ràng.

thì có thể đo **GRR/NRR trên dòng subscription đó**, tách khỏi:
- GMV giao dịch,
- phí hoa hồng,
- quảng cáo one-off,
- khoản trả hộ chủ tài sản.

Một doanh nghiệp đa mô hình có thể công bố **NRR của SaaS accounts** và **repeat GMV của marketplace** cùng lúc, nhưng **không cộng tử số của hai KPI** hoặc trình bày như một đơn vị đồng nhất.

### 13.3. Cẩn thận với usage-based revenue

Nếu có phí sử dụng tính theo số giao dịch nhưng **được ghi nhận mỗi tháng**:
- “Có hóa đơn hàng tháng” **không đồng nghĩa có recurring contracted MRR**.
- Một metric **usage revenue retention** có thể hữu ích nếu quy tắc cohort, cửa sổ và biến động được định nghĩa rõ.
- Khi phần phí có **commitment tối thiểu** và phần overage, nên tách committed recurring run rate với usage-dependent components hoặc định nghĩa retention bao gồm usage theo convention được chấp thuận.
- Cần báo mức phụ thuộc vào **seasonality, volume/mix và take rate**, không tự giải thích mọi tăng giảm usage là upsell/downsell.

Câu hỏi đúng là: **“Khoản giá trị đang đo có bản chất kinh tế và quy tắc tính lặp lại nào?”** Trả lời câu đó trước khi chọn tên GRR/NRR.

## 14. Thiết kế dữ liệu: account bridge phải có thể đối soát

Một hệ thống có thể lưu:
- Account master.
- Subscription contracts và effective intervals.
- Subscription items (seats, modules, recurring prices).
- Billing ledger và invoices.
- FX rates.
- Account hierarchy/merger mapping.
- Account status/reason codes.
- CRM customer success notes.

Để tính retention, bước đầu nên xây **hai snapshot cùng granularity**: một dòng mỗi **canonical paying account** tại \(t_0\) và \(t_1\). Các nguồn phức tạp được gộp **trước khi FULL OUTER JOIN**.

### 14.1. Một bản ghi MRR account snapshot

| Trường | Ý nghĩa |
| --- | --- |
| `account_id` | Canonical billing/customer entity |
| `snapshot_at` | Timestamp mốc hợp lệ (UTC hoặc policy) |
| `mrr_base_currency` | Nonnegative normalized MRR |
| `currency_policy_version` | Cách quy đổi và loại FX |
| `plan_at_snapshot` | Plan tại mốc, không suy từ hiện tại |
| `subscription_status` | Active/trial/past due/canceled theo contract |
| `contract_id` | Khóa nguồn để audit |
| `feature_or_product_family` | Dòng subscription được phép vào chỉ số |
| `mrr_definition_version` | Quy tắc gross/net discounts, annualization |
| `data_as_of` | Thời điểm chốt dữ liệu/billing close |
| `is_test` | Loại test/internal theo chính sách |

Nếu source chứa nhiều subscription items, phải **aggregate lên account** trước tính retention; không JOIN các items của đầu kỳ trực tiếp với items cuối kỳ khi không có khóa item duy nhất vì dễ sinh **many-to-many fanout**.

### 14.2. Output bridge một dòng mỗi account

| Trường | Công dụng |
| --- | --- |
| `account_id` | Định danh |
| `opening_mrr` | MRR tại t0, 0 nếu không có |
| `closing_mrr` | MRR tại t1, 0 nếu không có |
| `in_opening_cohort` | Opening MRR dương |
| `opening_plan` | Segment tiền biến động |
| `churn_mrr` | Mất hết MRR của account mở đầu |
| `contraction_mrr` | Mức giảm nhưng account còn MRR |
| `expansion_mrr` | Mức tăng ròng account cũ |
| `new_or_reactivated_mrr` | MRR ở t1 ngoài opening cohort, phân loại bổ sung khi có lịch sử |
| `retained_logo` | Opening positive và closing positive |
| `movement_reason` | Reason code verified, không suy chỉ từ số |
| `bridge_version` | Công thức point-to-point hay gross in-period |

Một bridge đúng theo convention trong bài thỏa:

\[
\boxed{
ClosingMRR
=
OpeningMRR
-Churn-Contraction
+Expansion
+NewOrReactivated
}
\]

ở tổng portfolio, **nếu không có các adjustment khác**. Khi có FX/migration/acquisition adjustments, phải thêm dòng riêng và giữ phương trình cân bằng.

### 14.3. Quy tắc nhập dữ liệu trước khi tính

1. Đảm bảo hai snapshot dùng **cùng account hierarchy** đã được xác minh.
2. Mỗi snapshot có **một dòng/account**, không có null/negative MRR bất thường.
3. Quy đổi currency nhất quán và lưu tỷ giá/phiên bản.
4. Phân biệt paid, trial, canceled, past due theo policy.
5. Chốt \(t_0,t_1,\mathrm{as\_of}\).
6. Xác định opening cohort **trước khi nhìn closing revenue**.
7. Ghi các account absent ở một đầu kỳ; không dùng INNER JOIN làm mất churn/new.
8. Xuất **từng dòng bridge** để audit trước khi tổng hợp.
9. Đối chiếu account totals với finance source và total MRR.
10. Mới tính GRR/NRR theo portfolio và segment.

**Một phép chia đúng không đảm bảo source đúng**: nếu subscription bị nhân đôi trong JOIN, bridge có thể cộng đẹp mà cả opening/closing đều sai.

## 15. SQL PostgreSQL: tính bridge và GRR/NRR tự chứa

Đoạn SQL sau sử dụng **`VALUES`** của bảng A–J ở phần 5; không truy cập hệ thống thật. Đây là **snapshot bridge theo account net change**, không phải event-level movement. MRR giả định nonnegative, đơn vị triệu VND/tháng.

~~~sql
WITH
opening(account_id, opening_plan, opening_mrr) AS (
    VALUES
      ('A', 'Enterprise', 100.0::numeric),
      ('B', 'Business',    80.0::numeric),
      ('C', 'Business',    60.0::numeric),
      ('D', 'Enterprise',  50.0::numeric),
      ('E', 'Pro',         40.0::numeric),
      ('F', 'Pro',         30.0::numeric),
      ('G', 'Pro',         20.0::numeric),
      ('H', 'Pro',         20.0::numeric)
),
closing(account_id, closing_mrr) AS (
    VALUES
      ('A', 120.0::numeric),
      ('B',  90.0::numeric),
      ('C',  45.0::numeric),
      -- D vắng mặt cuối kỳ: closing MRR = 0.
      ('E',  40.0::numeric),
      ('F',  24.0::numeric),
      ('G',  25.0::numeric),
      ('H',  20.0::numeric),
      ('I',  70.0::numeric),
      ('J',  30.0::numeric)
),
aligned AS (
    SELECT
      COALESCE(o.account_id, c.account_id) AS account_id,
      o.opening_plan,
      COALESCE(o.opening_mrr, 0::numeric) AS opening_mrr,
      COALESCE(c.closing_mrr, 0::numeric) AS closing_mrr
    FROM opening o
    FULL OUTER JOIN closing c
      ON o.account_id = c.account_id
),
movements AS (
    SELECT
      account_id,
      opening_plan,
      opening_mrr,
      closing_mrr,
      CASE WHEN opening_mrr > 0 AND closing_mrr = 0
        THEN opening_mrr ELSE 0 END AS churn_mrr,
      CASE WHEN opening_mrr > closing_mrr
                     AND closing_mrr > 0
        THEN opening_mrr - closing_mrr
        ELSE 0 END AS contraction_mrr,
      CASE WHEN opening_mrr > 0
                     AND closing_mrr > opening_mrr
        THEN closing_mrr - opening_mrr
        ELSE 0 END AS expansion_mrr,
      CASE WHEN opening_mrr = 0 AND closing_mrr > 0
        THEN closing_mrr ELSE 0 END AS new_mrr,
      CASE WHEN opening_mrr > 0 THEN 1 ELSE 0 END
        AS opening_logo,
      CASE WHEN opening_mrr > 0 AND closing_mrr > 0
        THEN 1 ELSE 0 END AS retained_logo
    FROM aligned
),
totals AS (
    SELECT
      SUM(opening_mrr) AS start_mrr,
      SUM(churn_mrr) AS churn_mrr,
      SUM(contraction_mrr) AS contraction_mrr,
      SUM(expansion_mrr) AS expansion_mrr,
      SUM(new_mrr) AS new_mrr,
      SUM(closing_mrr) AS total_end_mrr,
      SUM(closing_mrr) FILTER (WHERE opening_mrr > 0)
        AS existing_end_mrr,
      SUM(opening_logo) AS opening_logos,
      SUM(retained_logo) AS retained_logos
    FROM movements
)
SELECT
    start_mrr,
    churn_mrr,
    contraction_mrr,
    expansion_mrr,
    existing_end_mrr,
    new_mrr,
    total_end_mrr,
    opening_logos,
    retained_logos,
    ROUND(
      100 * (start_mrr - churn_mrr - contraction_mrr)
      / NULLIF(start_mrr, 0), 2
    ) AS grr_pct,
    ROUND(
      100 * existing_end_mrr / NULLIF(start_mrr, 0), 2
    ) AS nrr_pct,
    ROUND(
      100.0 * retained_logos
      / NULLIF(opening_logos, 0), 2
    ) AS logo_retention_pct,
    ROUND(
      100 * (total_end_mrr - start_mrr)
      / NULLIF(start_mrr, 0), 2
    ) AS total_mrr_growth_pct
FROM totals;
~~~

Kết quả mong đợi:

| start | churn | contraction | expansion | existing end | new | total end | logos opening/retained |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **400** | **50** | **21** | **35** | **364** | **100** | **464** | **8 / 7** |

| GRR | NRR | Logo retention | Total MRR growth |
| ---: | ---: | ---: | ---: |
| **82,25%** | **91,00%** | **87,50%** | **16,00%** |

### 15.1. Tại sao cần `FULL OUTER JOIN`?

- Nếu **INNER JOIN** opening với closing, account D vắng cuối kỳ sẽ bị loại và **churn bị mất khỏi báo cáo**.
- Account I/J mới **không nằm trong opening**, nhưng vẫn cần được đưa vào cầu nối tổng MRR.
- `FULL OUTER JOIN` kết hợp với `COALESCE(...,0)` giúp phân biệt bốn tình huống: opening only, closing only, cả hai và account giữ mức.
- Trong production, null MRR có thể là **unknown/data missing** chứ không phải 0; chỉ fill 0 khi có bằng chứng snapshot hoàn chỉnh và absence được xác minh. Không dùng COALESCE để che hệ thống nguồn bị thiếu.

### 15.2. Kiểm tra tổng bằng truy vấn chi tiết

Có thể thay phần `SELECT` cuối bằng:

~~~sql
-- Khung kiểm tra trên CTE movements của query phía trên.
SELECT
    account_id, opening_plan,
    opening_mrr, closing_mrr,
    churn_mrr, contraction_mrr, expansion_mrr, new_mrr,
    opening_mrr - churn_mrr - contraction_mrr
      + expansion_mrr + new_mrr AS calculated_closing
FROM movements
ORDER BY account_id;
~~~

Đoạn thứ hai là **khung dùng trong cùng câu truy vấn có CTE movements**; không chạy độc lập vì `movements` chỉ tồn tại trong phạm vi CTE của câu lệnh đầu tiên. Mỗi dòng phải thỏa `calculated_closing = closing_mrr`. Trong hệ thống lớn, cần thêm các movement category (reactivation/FX/transfer) nếu có.

### 15.3. Nên xây segment aggregation ở lớp nào?

Sau khi có bảng `movements` một dòng/account, nhóm theo **opening_plan** **chỉ cho các account opening_mrr > 0** và tính lại các tổng. Không lấy average của `account_nrr` từng người vì:
- Account có opening MRR rất khác nhau.
- Một account có opening MRR rất nhỏ và ending lớn có tỷ lệ cực cao, nhưng trọng số tiền thấp.
- Account mới có opening MRR=0 không có NRR riêng hữu hạn.

Ở segment \(s\), dùng:

\[
NRR_s
=
\frac{\sum_{i\in C_0\cap s}closing_i}
{\sum_{i\in C_0\cap s}opening_i}.
\]

Đây là công thức nhất quán với GRR/NRR portfolio, có thể mở rộng theo plan, region, account size hoặc customer success owner **đã snapshot tại t0**.

## 16. Python pandas: tái tạo bridge và kiểm tra ràng buộc

Đoạn mã dưới sử dụng Python 3, pandas và thư viện chuẩn `math`. Không đọc tệp, không kết nối hệ thống ngoài; các dữ liệu đều là giả định từ bảng A–J.

~~~python
import math
import pandas as pd


# 1) Account snapshot tại đầu kỳ.
opening = pd.DataFrame([
    ("A", "Enterprise", 100.0),
    ("B", "Business",    80.0),
    ("C", "Business",    60.0),
    ("D", "Enterprise",  50.0),
    ("E", "Pro",         40.0),
    ("F", "Pro",         30.0),
    ("G", "Pro",         20.0),
    ("H", "Pro",         20.0),
], columns=["account_id", "opening_plan", "opening_mrr"])

# 2) D churn nên vắng ở closing. I/J là khách mới.
closing = pd.DataFrame([
    ("A", 120.0), ("B", 90.0), ("C", 45.0),
    ("E", 40.0), ("F", 24.0), ("G", 25.0),
    ("H", 20.0), ("I", 70.0), ("J", 30.0),
], columns=["account_id", "closing_mrr"])

assert opening["account_id"].is_unique
assert closing["account_id"].is_unique
assert (opening["opening_mrr"] > 0).all()
assert (closing["closing_mrr"] >= 0).all()

# 3) Outer join hai snapshot account-level.
bridge = opening.merge(
    closing, on="account_id",
    how="outer", validate="one_to_one",
    indicator=True
)
bridge["opening_mrr"] = bridge["opening_mrr"].fillna(0.0)
bridge["closing_mrr"] = bridge["closing_mrr"].fillna(0.0)

is_existing = bridge["opening_mrr"] > 0
is_active_end = bridge["closing_mrr"] > 0

# 4) Point-to-point NET movement theo từng account.
bridge["churn_mrr"] = (
    (is_existing & ~is_active_end)
    * bridge["opening_mrr"]
)
bridge["contraction_mrr"] = (
    (is_existing & is_active_end)
    * (bridge["opening_mrr"] - bridge["closing_mrr"]).clip(lower=0)
)
bridge["expansion_mrr"] = (
    is_existing
    * (bridge["closing_mrr"] - bridge["opening_mrr"]).clip(lower=0)
)
bridge["new_mrr"] = (
    (~is_existing) * bridge["closing_mrr"]
)
bridge["retained_logo"] = (
    is_existing & is_active_end
).astype(int)

print(bridge[[
    "account_id", "opening_mrr", "closing_mrr",
    "churn_mrr", "contraction_mrr",
    "expansion_mrr", "new_mrr"
]].to_string(index=False))

# 5) Kiểm tra cân bằng từng account và tổng portfolio.
reconciled = (
    bridge["opening_mrr"]
    - bridge["churn_mrr"]
    - bridge["contraction_mrr"]
    + bridge["expansion_mrr"]
    + bridge["new_mrr"]
)
assert all(
    math.isclose(x, y, rel_tol=0, abs_tol=1e-9)
    for x, y in zip(reconciled, bridge["closing_mrr"])
)

start = bridge["opening_mrr"].sum()
churn = bridge["churn_mrr"].sum()
contraction = bridge["contraction_mrr"].sum()
expansion = bridge["expansion_mrr"].sum()
new = bridge["new_mrr"].sum()
existing_end = bridge.loc[is_existing, "closing_mrr"].sum()
total_end = bridge["closing_mrr"].sum()

grr = (start - churn - contraction) / start
nrr = existing_end / start
opening_logos = int(is_existing.sum())
retained_logos = int(bridge["retained_logo"].sum())
logo_retention = retained_logos / opening_logos
total_growth = (total_end - start) / start

assert math.isclose(start, 400.0)
assert math.isclose(churn, 50.0)
assert math.isclose(contraction, 21.0)
assert math.isclose(expansion, 35.0)
assert math.isclose(new, 100.0)
assert math.isclose(existing_end, 364.0)
assert math.isclose(total_end, 464.0)
assert math.isclose(grr, 0.8225)
assert math.isclose(nrr, 0.91)
assert math.isclose(logo_retention, 0.875)
assert math.isclose(total_growth, 0.16)
assert math.isclose(nrr - grr, expansion / start)

print("GRR:", f"{grr:.2%}")
print("NRR:", f"{nrr:.2%}")
print("Logo retention:", f"{logo_retention:.2%}")
print("Total MRR growth:", f"{total_growth:.2%}")

# 6) Segment theo opening_plan của opening cohort.
existing = bridge.loc[is_existing].copy()
by_plan = existing.groupby("opening_plan").agg(
    start_mrr=("opening_mrr", "sum"),
    end_mrr=("closing_mrr", "sum"),
    churn_mrr=("churn_mrr", "sum"),
    contraction_mrr=("contraction_mrr", "sum"),
    expansion_mrr=("expansion_mrr", "sum"),
    n_opening=("account_id", "size"),
    n_retained=("retained_logo", "sum"),
)
by_plan["grr"] = (
    (by_plan["start_mrr"]
     - by_plan["churn_mrr"]
     - by_plan["contraction_mrr"])
    / by_plan["start_mrr"]
)
by_plan["nrr"] = (
    by_plan["end_mrr"] / by_plan["start_mrr"]
)
print(by_plan.to_string())
~~~

### 16.1. Vì sao dùng `indicator=True`?

Cột `_merge` cho biết account:
- `left_only`: có opening nhưng không có closing, có thể churn.
- `right_only`: không có opening nhưng có closing, có thể new hoặc reactivated.
- `both`: có mặt ở hai snapshot.

Trong production, **absence không tự bằng 0** nếu extract chưa hoàn chỉnh. Cần có trạng thái data quality và source completeness; đừng coi một lỗi ingest là 100% churn.

### 16.2. Cách tránh sai số float trong tiền tệ

Ví dụ dùng `float` để ngắn và assertions với `math.isclose`. Với dữ liệu tiền tệ thật:
- Có thể dùng **integer minor units** hoặc Decimal.
- Giữ đúng độ chính xác và currency convention từ finance source.
- Tránh liên tục round MRR từng item trước aggregation nếu làm mất số lẻ.
- Đặt tolerance đối soát có lý do, ghi rõ precision.
- Đừng che chênh lệch lớn bằng tolerance quá rộng.

Code mẫu là thực hành logic bridge, **chưa chứng minh ledger production đã đạt chất lượng**.

## 17. R base: GRR/NRR theo account và theo plan

Ví dụ R dưới đây dùng base R, tự tạo cùng bộ số A–J và tính GRR/NRR mà không cần package ngoài.

~~~r
opening <- data.frame(
  account_id = LETTERS[1:8],
  opening_plan = c(
    "Enterprise", "Business", "Business", "Enterprise",
    "Pro", "Pro", "Pro", "Pro"
  ),
  opening_mrr = c(100, 80, 60, 50, 40, 30, 20, 20),
  stringsAsFactors = FALSE
)

closing <- data.frame(
  account_id = c("A", "B", "C", "E", "F", "G", "H", "I", "J"),
  closing_mrr = c(120, 90, 45, 40, 24, 25, 20, 70, 30),
  stringsAsFactors = FALSE
)

stopifnot(
  !anyDuplicated(opening$account_id),
  !anyDuplicated(closing$account_id),
  all(opening$opening_mrr > 0),
  all(closing$closing_mrr >= 0)
)

# 1) Full outer merge trên canonical account ID.
bridge <- merge(
  opening, closing, by="account_id", all=TRUE
)
bridge$opening_mrr[is.na(bridge$opening_mrr)] <- 0
bridge$closing_mrr[is.na(bridge$closing_mrr)] <- 0

existing <- bridge$opening_mrr > 0
active_end <- bridge$closing_mrr > 0

# 2) Point-to-point account-level net movements.
bridge$churn_mrr <- ifelse(
  existing & !active_end, bridge$opening_mrr, 0
)
bridge$contraction_mrr <- ifelse(
  existing & active_end,
  pmax(bridge$opening_mrr - bridge$closing_mrr, 0),
  0
)
bridge$expansion_mrr <- ifelse(
  existing,
  pmax(bridge$closing_mrr - bridge$opening_mrr, 0),
  0
)
bridge$new_mrr <- ifelse(
  !existing, bridge$closing_mrr, 0
)
bridge$retained_logo <- as.integer(existing & active_end)

# 3) Reconciliation per account.
calculated_end <- (
  bridge$opening_mrr
  - bridge$churn_mrr
  - bridge$contraction_mrr
  + bridge$expansion_mrr
  + bridge$new_mrr
)
stopifnot(all(abs(
  calculated_end - bridge$closing_mrr
) < 1e-9))

start <- sum(bridge$opening_mrr)
churn <- sum(bridge$churn_mrr)
contraction <- sum(bridge$contraction_mrr)
expansion <- sum(bridge$expansion_mrr)
new <- sum(bridge$new_mrr)
existing_end <- sum(bridge$closing_mrr[existing])
total_end <- sum(bridge$closing_mrr)

grr <- (start - churn - contraction) / start
nrr <- existing_end / start
logo_retention <- sum(bridge$retained_logo) / sum(existing)
total_growth <- (total_end - start) / start

stopifnot(
  start == 400,
  churn == 50,
  contraction == 21,
  expansion == 35,
  new == 100,
  existing_end == 364,
  total_end == 464,
  abs(grr - 0.8225) < 1e-9,
  abs(nrr - 0.91) < 1e-9,
  abs(logo_retention - 0.875) < 1e-9,
  abs(total_growth - 0.16) < 1e-9
)

cat(sprintf("GRR = %.2f%%\n", 100 * grr))
cat(sprintf("NRR = %.2f%%\n", 100 * nrr))
cat(sprintf("Logo retention = %.2f%%\n", 100 * logo_retention))
cat(sprintf("Total MRR growth = %.2f%%\n", 100 * total_growth))

# 4) Segment chỉ trên opening cohort; plan tại t0.
by_plan <- aggregate(
  cbind(
    opening_mrr, closing_mrr,
    churn_mrr, contraction_mrr,
    expansion_mrr, retained_logo
  ) ~ opening_plan,
  data=bridge[existing, ], FUN=sum
)
by_plan$grr <- (
  (by_plan$opening_mrr
   - by_plan$churn_mrr
   - by_plan$contraction_mrr)
  / by_plan$opening_mrr
)
by_plan$nrr <- (
  by_plan$closing_mrr / by_plan$opening_mrr
)
print(by_plan)
~~~

**Dự kiến:** GRR **82,25%**, NRR **91%**, logo retention **87,5%**, total MRR growth **16%**. Theo plan, Enterprise **66,67% / 80%**, Business **89,29% / 96,43%**, Pro **94,55% / 99,09%** tương ứng GRR/NRR.

### 17.1. R không tự xác minh “khách mới thật”

Với chỉ hai snapshot, tài khoản I/J có opening MRR bằng 0 và closing dương; code gọi đó là `new_mrr` cho fixture vì giả định họ là **new logos thật**. Trong dữ liệu thực, account có thể:
- Đã churn từ năm trước và vừa quay lại.
- Được chuyển từ account ID khác.
- Là account trial trở thành paid.
- Là product line được chuyển billing.

Muốn tách **new**, **reactivation**, **migration**, cần **lịch sử và metadata ngoài hai snapshot**. Không dùng tên cột trong đoạn code để khẳng định một điều chưa được nguồn xác minh.

### 17.2. Rounding và dữ liệu âm

Dữ liệu thực có credit memo, negative invoice lines và refund; đó không đồng nghĩa **negative recurring MRR contract**. Tùy quy định, các điều chỉnh này cần được tách khỏi account recurring snapshot. Nếu account MRR âm xuất hiện, phải **quarantine/đối soát** trước khi dùng công thức GRR/NRR không âm của bài; không tự lấy trị tuyệt đối.


## 18. Đảm bảo dữ liệu đúng trước khi công bố retention

Một cầu nối có thể cân bằng về số học mà vẫn **sai dữ liệu nguồn**. Nếu closing snapshot bị mất một tài khoản do lỗi extraction, phương trình opening − churn vẫn có thể khớp closing sai, nhưng churn đã tăng giả.

### 18.1. Những phép đối soát cần có

| Tầng | Kiểm tra | Nguy cơ |
| --- | --- | --- |
| **Customer master** | Canonical account ID, merger/split, mapping history | Account đổi ID thành churn + new giả |
| **Contract** | Start/end effective times, recurring obligations | Hợp đồng hết hạn bị giữ MRR |
| **Subscription item** | Một item/interval hợp lệ, không overlap | MRR bị nhân hai lần |
| **Billing period** | Monthly/annual và annualization | Thu trước cả năm bị ghi thành MRR của một tháng |
| **Payment and credits** | One-off invoice, refund, tax, pass-through | Trộn tiền thu với recurring revenue |
| **Currency** | FX rules, version, constant currency policy | FX movement bị coi expansion |
| **Snapshot completeness** | Đủ account/subscription ở t0 và t1 | Missing closing row thành churn giả |
| **Null vs zero** | 0 hợp lệ khác NULL/unavailable | Nguyên nhân churn không xác minh |
| **Account cohort** | Opening MRR>0, membership chốt tại t0 | Khách mới lọt vào NRR |
| **Movement convention** | Account net vs item gross | Đếm trùng contraction và expansion |
| **Bridge total** | Opening − churn − contraction + expansion + new = closing | Thiếu adjustment/duplicate |
| **Finance parity** | Cùng revenue definition với finance source | Dashboard và ledger không thống nhất |
| **Segment snapshot** | Plan và account size tại t0 | Lọc người bằng trạng thái hậu kỳ |
| **Data lineage** | Query, as-of, version, owner, restatement | Không tái lập được kỳ trước |

**Không dùng `COALESCE(missing_mrr,0)` trước khi xác minh snapshot đã đầy đủ.** Khi thiếu dữ liệu chưa biết nguyên nhân, ghi `UNKNOWN` và dừng công bố chỉ số thay vì tự biến mất dữ liệu thành churn.

### 18.2. Bất biến kiểm tra cho công thức đã chọn

Với recurring MRR không âm và mẫu số \(M_0>0\):

1. \(0\le GRR\le100\%\).
2. \(NRR\ge GRR\), nếu expansion ≥0.
3. \(NRR-GRR=Expansion/M_0\).
4. \(EndingExisting=M_0-Churn-Contraction+Expansion\).
5. \(EndingTotal=EndingExisting+New+Reactivation+Other\) theo movement categories thực.
6. Retained logos không vượt opening logos.
7. Một account trong bridge **net account movement** không vừa churn vừa expansion cùng kỳ.
8. Với mỗi account, calculated closing phải khớp nguồn closing.
9. Các segment không trùng nhau, gộp doanh thu phải đúng toàn cohort.
10. Tổng tiền phải đối soát với Finance sau khi áp cùng policy/currency.

Nếu GRR >100%, hãy kiểm tra xem expansion đã vô tình được cộng vào GRR, opening denominator bị thấp giả, hay đã trộn kỳ/currency/nguồn.

### 18.3. Phát hiện nguyên nhân từ các account đóng góp lớn

Khi NRR giảm mạnh, cần nhìn **account-level contribution**:
- Ai churn với số MRR lớn?
- Ai downgrade, giảm seats, hết quyền module, hoặc nhận recurring discount?
- Ai được ghi nhận expansion do hết discount/tăng đơn giá, không phải do usage?
- Có account nào thay ID/merge hoặc có closing source chưa đầy đủ?
- Các biến động có tập trung ở customer success owner, plan, thời điểm gia hạn hay region?
- Có source drift như chuyển từ billed MRR sang contracted MRR mà chưa version?

**Reason codes** nên được đối chiếu hợp đồng, CRM, support notes và dữ liệu nghiệp vụ có quyền; không tự kết luận “do UX kém” từ một số âm.

### 18.4. Về độ bất định thống kê

Khi báo đủ toàn bộ paying accounts của kỳ và source đã đối soát, GRR/NRR là **thống kê mô tả của danh mục đó**, không cần mặc định một CI lấy mẫu cho giá trị đã biết. Khi muốn dự báo tương lai hoặc suy ra một quần thể khác, cần xem lịch sử nhiều kỳ, cohort mix, sự phụ thuộc giữa accounts, tập trung doanh thu và giả định lấy mẫu.

Bootstrap theo account có thể minh họa sự dao động trong một giả định sampling phù hợp, nhưng **không sửa được missing billing, FX sai hoặc account mapping sai**. Với ít khách lớn, phải xem distribution và concentration thay vì chỉ một SE.

## 19. Dashboard: trình bày đủ bridge, tỷ lệ và quy mô

Một KPI card chỉ có “NRR 91%” thường không đủ. Người đọc cần thấy **số tiền MRR, số logos, các nguồn tăng/giảm và chính sách phân loại**.

### 19.1. Thẻ KPI minh họa

~~~text
CUSTOMER VALUE — RECURRING REVENUE RETENTION
Kỳ: 2026-11-01 → 2026-12-01, UTC
Đơn vị: triệu VND normalized MRR / tháng

Opening paying accounts:                    8
Opening MRR:                               400
Churn MRR:                                 -50
Contraction MRR:                           -21
Expansion MRR:                             +35
Existing-cohort ending MRR:                364

GRR:                                    82,25%
NRR:                                    91,00%
Logo retention:                         87,50%

New-logo MRR (I,J):                        100
Total ending MRR:                          464
Total MRR growth:                       +16,00%

Grain: billing account (canonical ID)
Bridge convention: point-to-point account net
Exclusions: one-off fees, pass-through, GMV
Source owner/metric version/finance as-of: cần điền thật
~~~

Ở hệ thống production, cần có nguồn/timestamp phiên bản cụ thể, tình trạng reconciliation và người chịu trách nhiệm; không giữ “cần điền thật” trong một dashboard đã phát hành.

### 19.2. Bộ biểu đồ bổ sung

| Thành phần | Mục đích | Cần ghi rõ |
| --- | --- | --- |
| **Waterfall MRR** | Opening, churn, contraction, expansion, new, closing | Account-net hay movement-event bridge |
| **GRR/NRR trend** | Khả năng duy trì và mở rộng khách cũ | Cùng period/horizon và currency |
| **Logo vs revenue retention** | Phân biệt số khách và giá trị tiền | n, MRR tổng và concentration |
| **Plan/size segments** | Phân khúc mất doanh thu ở đâu | Segment chốt tại đầu kỳ |
| **Expansion drivers** | Seats, module, price, FX, discounts | Không gọi tăng giá là usage growth |
| **Top-account concentration** | Mức lệ thuộc vài account lớn | Share of churn/expansion |
| **Cohort chart** | So NRR theo tuổi khách hàng | Cohort maturity, baseline và age |
| **Data-quality panel** | Ledger parity, source completeness | Trạng thái chốt dữ liệu |

### 19.3. Monthly, quarterly và trailing 12-month retention khác nhau

- **Monthly NRR:** Opening cohort của đầu tháng, so closing cuối tháng.
- **Quarterly NRR:** Opening cohort đầu quý, so end quý.
- **Trailing-12-month NRR:** Cùng những account tồn tại **12 tháng trước**, so recurring revenue ở hai mốc cách nhau 12 tháng.
- **New-customer cohort retention:** Nhóm bắt đầu trả phí cùng kỳ được theo dõi theo tuổi; cần định nghĩa thời điểm baseline và maturity.

Không lấy **trung bình 12 monthly NRR** rồi đặt tên “12-month NRR”. Những tháng ấy có opening cohort và denominators khác nhau, nên công thức không tương đương.

### 19.4. Đọc kết quả theo plan với quy mô thật

Enterprise trong bộ số có GRR 66,67% nhưng chỉ **2 account đầu kỳ, MRR 150**. Pro có 4 account đầu kỳ, MRR 110. Một khách Enterprise churn có thể khiến tỷ lệ của segment đổi rất mạnh.

Vì thế mỗi segment cần **opening logos, opening MRR, churn/contraction/expansion và ending MRR**, không chỉ tỷ lệ phần trăm hay màu heatmap.

## 20. Chuyển kết quả thành quyết định có căn cứ

### 20.1. GRR/NRR thấp: bắt đầu từ nguồn suy giảm

Trong ví dụ chính:
- D churn **50**.
- C và F contraction **21**.
- A, B, G expansion **35**.
- I/J new MRR **100**.

Câu hỏi tiếp theo cần được điều tra:
1. D rời đi vì hợp đồng kết thúc, thiếu nhu cầu, sự cố sản phẩm, cạnh tranh hay lỗi customer mapping?
2. C/F giảm vì số seats, modules, chính sách giá hoặc recurring discount?
3. A/B/G tăng do sử dụng nhiều hơn hay do price/FX/discount?
4. Suy giảm có lặp lại theo cohort, kỳ gia hạn, account size hay customer success owner?
5. Khách mới I/J có retention và chi phí thu hút ra sao, hay đang được dùng để bù churn liên tục?

Không suy lý do rời bỏ chỉ từ hiệu số trong billing.

### 20.2. Khi muốn “tăng NRR” bằng mở rộng tài khoản

Trước upsell, cần xem:
- Account đã nhận giá trị từ sản phẩm chưa?
- Có nhu cầu thật cho seats, module hoặc workspace mới không?
- Expansion có gây tăng support cost, mức sử dụng không hiệu quả hoặc churn kỳ sau không?
- Nếu NRR tăng do hết discount, liệu customer sentiment và renewal risk có xấu đi không?
- Có nên ưu tiên giảm contraction trước khi thúc expansion không?

**Expansion tốt cho doanh thu không đồng nghĩa được người dùng hưởng lợi**, và không nên gây áp lực upsell khi thiếu cơ sở nhu cầu.

### 20.3. Đánh giá hiệu quả một chương trình retention

Nếu nhóm muốn thử onboarding có cấu trúc cho account mới:
- Chốt account đủ điều kiện **trước can thiệp**.
- Khi khả thi, randomize account/cụm hợp đồng vào treatment và control.
- Đo GRR/NRR trên cùng baseline revenue cohort và horizon.
- Báo thêm logo retention, churn/contraction absolute amounts và margin.
- Guardrails: complaints, ticket, spam outreach, discount cost, churn kỳ tiếp.
- Cân nhắc số lượng ít, accounts lớn và dependency.

Không kết luận “Customer Success gọi nhiều làm NRR cao” từ tương quan quan sát: khách có nhu cầu mạnh có thể tự liên hệ nhiều, trong khi khách rủi ro được hỗ trợ nhiều hơn.

### 20.4. Mẫu diễn giải cho quản lý

> “Trong tháng 11/2026, tám tài khoản có **400 triệu MRR đầu kỳ** còn **364 triệu MRR cuối kỳ**, tương ứng NRR **91%**. Nếu không tính 35 triệu expansion, GRR là **82,25%**, phản ánh 50 triệu churn và 21 triệu contraction. Hai khách mới đóng góp 100 triệu, giúp total MRR tăng **16%** lên 464 triệu, nhưng không thể gọi đó là sự tăng trưởng của opening cohort. Nên xác minh lý do biến động ở D/C/F, phân loại expansion theo seats và price, đồng thời theo dõi concentration, retention qua nhiều kỳ và outcome khách hàng trước khi đổi chính sách.”

## 21. Bài tập độc lập: GRR, NRR và chất lượng tăng trưởng

*Bộ số dưới đây **độc lập** với A–J và ví dụ NRR 107% ở phần trước. Không cộng các case.*

Một công ty cung cấp phần mềm quản trị tài sản có **6 account trả phí đầu kỳ**, hai account mới ở cuối kỳ. Đơn vị là **triệu VND normalized MRR/tháng**, mọi giá trị đã có source hợp lệ; không có FX, reactivation, mergers hoặc one-off fees trong bài.

| Account | Segment tại t0 | Opening MRR | Closing MRR |
| --- | --- | ---: | ---: |
| **K** | Large | **100** | **120** |
| **L** | Large | **80** | **60** |
| **M** | Large | **60** | **0** |
| **N** | SMB | **40** | **40** |
| **O** | SMB | **20** | **30** |
| **P** | SMB | **20** | **10** |
| **Q** | New | **0** | **70** |
| **R** | New | **0** | **50** |

### Phần A — Cầu nối và retention

1. Tập account nào thuộc opening cohort? Tổng opening MRR?
2. Tính churn, contraction, expansion và tài khoản đóng góp từng dòng.
3. Tính ending MRR của opening cohort bằng cầu nối và bằng cộng trực tiếp.
4. Tính GRR, NRR và chênh NRR−GRR.
5. Tính logo retention và logo churn.
6. Tính new MRR, total ending MRR và total MRR growth.
7. Vì sao total MRR growth dương khi NRR dưới 100%?
8. K chiếm bao nhiêu phần trăm expansion của opening cohort?
9. Nếu báo NRR = total ending MRR / opening MRR, sai ở đâu?

### Phần B — Phân khúc và nguồn

10. Tính GRR/NRR riêng cho Large và SMB.
11. Trung bình không trọng số NRR hai segment có bằng portfolio NRR không?
12. Nếu closing account P bị mất do extract lỗi, có được gán churn không?
13. Q từng trả phí năm trước và quay lại: nên đổi loại movement nào?
14. Nếu K tăng 100→120 vì seats 10→12, đơn giá giữ nguyên, diễn giải nguồn tăng?
15. Một account khác tăng MRR VND chỉ do tỷ giá trong khi USD contract không đổi: organic expansion có tăng không?
16. Khi tính GRR/NRR theo plan, vì sao dùng plan cuối kỳ có thể sai?
17. Nếu chỉ có hóa đơn giao dịch không định kỳ, có được gọi số tiền này là SaaS MRR không?

### Phần C — Khuyến nghị

18. Tại sao nhóm được Customer Success hỗ trợ nhiều có NRR cao chưa chứng minh chương trình hỗ trợ hiệu quả?
19. Nêu hai guardrails khi thử một chiến dịch giữ chân tài khoản SMB.
20. Nêu hai giả thuyết kiểm chứng được về nguyên nhân contraction.
21. Nếu GRR thấp nhưng NRR>100% trong một case khác, cần xem những gì?
22. Mô tả quy tắc xử lý account chuyển ID và một dòng credit/refund một lần.
23. Viết báo cáo ngắn về case K–R có số và giới hạn rõ.

**Tự giải trước khi xem lời giải.** Bài dùng **account net changes giữa hai snapshot**, không suy in-period transactions nếu dữ liệu chưa cung cấp.

## 22. Lời giải và tự kiểm tra số liệu

### Đáp án phần A

**1.** Opening cohort = **K, L, M, N, O, P**; 6 accounts, tổng:

\[
M_0=100+80+60+40+20+20=\boxed{320}.
\]

**2.** Churn M=60; contraction L=20 và P=10, tổng **30**; expansion K=20 và O=10, tổng **30**.

**3.** Existing ending:

\[
320-60-30+30=\boxed{260}.
\]

Đối chiếu trực tiếp \(120+60+0+40+30+10=260\).

**4.** GRR:

\[
GRR=\frac{320-60-30}{320}
=\frac{230}{320}
=\boxed{71{,}875\%}.
\]

NRR:

\[
NRR=\frac{320-60-30+30}{320}
=\frac{260}{320}
=\boxed{81{,}25\%}.
\]

\[
NRR-GRR=81{,}25\%-71{,}875\%
=\boxed{9{,}375\text{ pp}}
=\frac{30}{320}.
\]

**5.** K,L,N,O,P còn trả phí, tức **5/6=83,33% logo retention**. M churn, nên **1/6=16,67% logo churn**.

**6.** New Q/R đóng góp \(70+50=120\). Tổng closing MRR \(260+120=\boxed{380}\). Total MRR growth:

\[
\frac{380-320}{320}
=\frac{60}{320}
=\boxed{+18{,}75\%}.
\]

**7.** Khách hiện hữu giảm ròng **60**, còn khách mới thêm **120**, nên tổng portfolio tăng **60**. NRR vẫn chỉ tính khách cũ: 260/320=81,25%.

**8.** K tạo 20/30 = **66,67%** tổng expansion của opening cohort; trong bộ số nhỏ này, expansion khá tập trung ở K. Cần xem nhiều account và nhiều kỳ ở production.

**9.** \(380/320=118{,}75\%\) là **total closing/opening ratio** bao gồm Q/R. Nó **không phải NRR**, vì NRR phải loại MRR của khách không thuộc opening cohort.

### Đáp án phần B

**10. Large:** K,L,M: opening 240, churn 60, contraction 20, expansion 20, ending 180.

\[
GRR_{Large}
=\frac{240-60-20}{240}
=\boxed{66{,}67\%},
\qquad
NRR_{Large}=\frac{180}{240}=\boxed{75\%}.
\]

**SMB:** N,O,P: opening 80, contraction 10, expansion 10, ending 80.

\[
GRR_{SMB}
=\frac{80-10}{80}
=\boxed{87{,}5\%},
\qquad
NRR_{SMB}
=\frac{80}{80}
=\boxed{100\%}.
\]

**11.** Trung bình không trọng số \( (75\%+100\%)/2=87{,}5\%\) khác NRR portfolio \(260/320=81{,}25\%\), vì Large có opening MRR 240 còn SMB chỉ 80.

**12.** Nếu P mất do extract lỗi, **không** gán P churn. Xác minh source completeness, khôi phục data, đối soát billing rồi mới đưa closing MRR; giữ unknown nếu chưa xác định.

**13.** Nếu có lịch sử trả phí trước đó, Q nên được phân loại là **reactivation** thay cho true-new (khi metric contract phân biệt hai loại). Q vẫn **ngoài opening cohort**, NRR của K–P không đổi.

**14.** K tăng do **billable seat quantity expansion** +20, nếu thực sự có thêm hai seats trả phí và contract recurring effective ở t1. Không suy use tăng chỉ từ license seats.

**15.** Organic expansion theo USD contract không tăng; reported VND MRR có thể tăng do **FX effect**. Báo constant-currency retention hoặc tách FX.

**16.** Plan cuối kỳ có thể bị thay bởi downgrade/upgrade hoặc mất khi account churn. Dùng plan cuối sẽ phân nhóm theo kết quả thay vì opening population. Phân tích retention theo **opening plan**.

**17.** Không. Invoice giao dịch không định kỳ, GMV, commission hoặc cash collection không mặc nhiên là contracted MRR. Cần chứng minh recurring revenue hoặc dùng repeat transaction/cohort revenue metric khác.

### Đáp án phần C

**18.** Tương quan giữa CS contacts và NRR chịu selection: khách sẵn nhu cầu có thể chủ động yêu cầu hỗ trợ, hoặc khách rủi ro được CS gọi nhiều hơn. Muốn đánh giá tác động, cần thiết kế A/B trên account hợp lệ trước can thiệp hoặc phương pháp nhận diện phù hợp.

**19.** Ví dụ: support cost/ticket volume, recurring discount expense, spam/complaints, margin, khả năng duy trì renewal hoặc trải nghiệm khách.

**20.** Hai giả thuyết:
- “L/P giảm MRR vì **billable seats giảm**.” Kiểm tra seat history, pricing và contract effective.
- “Contraction tăng sau sự cố độ tin cậy của sản phẩm.” Đối chiếu uptime/support incidents, thời điểm downgrade và nhóm tương đồng. Chưa thể kết luận từ bridge.

**21.** Kiểm tra expansion concentration, seats vs price/FX, logo churn, khả năng duy trì của upsell, quality of recurring revenue và các phân khúc mất khách.

**22.** Account đổi ID phải có canonical mapping và xử lý migration để không tạo churn+new giả. Credit/refund một lần cần tách khỏi normalized recurring MRR, không tự coi là contraction.

**23. Mẫu báo cáo:**

> “Sáu khách hàng trả phí đầu kỳ có tổng normalized MRR **320 triệu VND**, cuối kỳ còn **260 triệu**, tương ứng **NRR 81,25%**. Sau khi loại 30 triệu expansion, **GRR đạt 71,88%**, phản ánh 60 triệu churn và 30 triệu contraction; năm trong sáu tài khoản còn trả phí (**logo retention 83,33%**). Hai khách mới đóng góp 120 triệu nên tổng portfolio tăng từ 320 lên 380 triệu (**+18,75%**), nhưng đó không phải tăng trưởng của khách cũ. Cần đối soát nguyên nhân M churn, L/P giảm, động lực K/O mở rộng và mức tập trung ở khách lớn trước khi đề xuất chương trình giữ chân. Các số liệu hiện mang tính mô tả và chưa chứng minh hiệu quả của bất kỳ chính sách nào.”

### Ý nghĩa quan trọng nhất

**NRR 81,25% và total MRR growth +18,75% có thể đồng thời đúng**. Một bên theo **opening customer cohort**, bên kia theo **toàn portfolio**. Bảo vệ quần thể và mẫu số chính là điều phân biệt phân tích retention có căn cứ với một phép chia đánh lừa người đọc.

## 23. Checklist trước khi công bố GRR/NRR

### Định nghĩa và phạm vi

- [ ] Câu hỏi kinh doanh cần phân tích được ghi rõ.
- [ ] Đã kiểm tra nguồn doanh thu thật sự **recurring**; không biến GMV thành MRR.
- [ ] Account/customer grain và canonical identity có nguồn chuẩn.
- [ ] Cohort gồm accounts có opening MRR dương tại t0.
- [ ] Mốc t0/t1, timezone, finance close và report as-of được chốt.
- [ ] Currency, giá, annualization, recurring discount được định nghĩa nhất quán.
- [ ] Trial, non-payment, reactivation, merger/split, acquisition và transfer có quy tắc.
- [ ] Không đưa new MRR của accounts ngoài cohort vào NRR.
- [ ] Phân biệt logo retention với revenue retention.

### Tính toán và data quality

- [ ] Mỗi account một dòng tại mỗi snapshot sau khi aggregate subscription items.
- [ ] Không có overlapping intervals hoặc JOIN fanout làm nhân MRR.
- [ ] Missing closing MRR không bị âm thầm thay bằng churn/0.
- [ ] Có phân loại churn, contraction, expansion theo convention nhất quán.
- [ ] Biết khác nhau giữa account-net bridge và gross in-period movement.
- [ ] Tách new, reactivation, price/FX và other adjustments khi cần.
- [ ] Bridge mỗi account cân bằng; tổng khớp Finance source.
- [ ] GRR không chứa expansion, NRR chứa expansion của cohort cũ.
- [ ] Đã kiểm tra \(0\le GRR\le100\%\), \(NRR\ge GRR\) theo assumptions.
- [ ] Đã kiểm tra \(NRR-GRR=Expansion/M_0\).
- [ ] Có account IDs/snapshot lineage, metric version, source owner và chính sách rounding.
- [ ] Không dùng raw invoice rows/cash transactions như normalized recurring MRR.
- [ ] Đã rà soát MRR âm, refund, taxes, pass-through và one-off phí.

### Phân tích, diễn giải và ra quyết định

- [ ] GRR, NRR, logo retention, new MRR và total growth được báo riêng.
- [ ] Có cả số tiền tuyệt đối và phần trăm, không chỉ KPI card.
- [ ] Segments chốt tại t0 và gộp bằng opening MRR, không bình quân % tùy tiện.
- [ ] Kiểm tra concentration của top expansions và churned accounts.
- [ ] Tách tăng seats/modules khỏi tăng giá, hết discount hoặc FX.
- [ ] Không gọi NRR>100% là mọi tài khoản đều khỏe.
- [ ] Không coi GRR thấp tự chứng minh lỗi sản phẩm nếu chưa kiểm tra contract/reason.
- [ ] So sánh cùng kỳ thời gian, không thay trailing-12-month bằng trung bình monthly NRR.
- [ ] Với marketplace thu phí giao dịch, cân nhắc repeat GMV/contribution thay vì SaaS NRR.
- [ ] Có outcome downstream và margin/guardrails nếu chọn chương trình giữ chân.
- [ ] Không suy tác động nhân quả từ tương quan giữa nhóm CS và NRR.
- [ ] Thông tin khách hàng/doanh thu được bảo vệ theo quyền và mục đích.
- [ ] Báo rõ source, giả định, điều chưa xác minh và người phụ trách bước tiếp.
- [ ] Khi dữ liệu chưa đầy đủ, hoãn kết luận thay vì đưa ra tỷ lệ giả chính xác.

**Ghi nhớ:** **GRR** đo recurring revenue của khách hàng đầu kỳ **giữ được khi không tính expansion**, còn **NRR** cho phép expansion của **chính khách hàng đầu kỳ** bù churn/contraction. Tổng MRR có thể tăng nhờ khách mới ngay cả khi khách cũ giảm. Trước khi khuyến nghị mở rộng tài khoản hoặc điều chỉnh chương trình giữ chân, phải biết khoản thu có thật sự định kỳ không, phân biệt seats/price/FX, đối soát bridge và hiểu rủi ro tập trung. Trong **DATA_ANALYTICS**, số đo giá trị khách hàng chỉ đáng tin khi cohort, đơn vị tiền tệ và nguồn dữ liệu đều được định nghĩa rõ.
