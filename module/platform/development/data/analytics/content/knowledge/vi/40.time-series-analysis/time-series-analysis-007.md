# Điều chỉnh cơ cấu hoặc chuẩn hóa khi so sánh qua nhiều giai đoạn

## 1. Tại sao tỷ lệ chung giảm dù mọi phân khúc đều cải thiện?

Giám đốc sản phẩm quan sát báo cáo: “Tỷ lệ người dùng đủ điều kiện hoàn tất một yêu cầu đặt thuê trong bảy ngày giảm từ **44% tháng 01/2026** xuống **31% tháng 06/2026**. Quy trình mới có làm hiệu quả kém đi không?”

Khi tách khách hàng theo tình trạng **mới** và **quay lại**, số liệu giả định lại cho thấy:

- **Khách mới:** tỷ lệ chuyển đổi **20% → 25%**.
- **Khách quay lại:** tỷ lệ chuyển đổi **50% → 55%**.
- **Cơ cấu người đủ điều kiện:** khách mới tăng từ **20% lên 80%** tổng tập quan sát.

Tỷ lệ tổng giảm **13 điểm phần trăm (pp)**, trong khi cả hai phân khúc tăng **5 pp**. Đây là ví dụ điển hình của **hiệu ứng thay đổi cơ cấu (composition effect)** và một tình huống đảo chiều kiểu **nghịch lý Simpson**. Kết luận “sản phẩm kém hơn” từ tỷ lệ chung là chưa đủ căn cứ.

Trong chương **Phân tích chuỗi thời gian**, dịch vụ **DATA_ANALYTICS** giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo nhằm đưa ra khuyến nghị có căn cứ. Đối với xu hướng nhiều kỳ, câu hỏi cần là:

> **Tỷ lệ biến động vì hành vi trong từng nhóm thay đổi, vì tỷ trọng các nhóm thay đổi, hay cả hai?** Khi chuẩn hóa về một cơ cấu tham chiếu, xu hướng còn như thế nào và giới hạn diễn giải là gì?

**Phạm vi bài:** phân tích mô tả và chuẩn hóa tỷ lệ có mẫu số theo nhiều giai đoạn; không đồng nhất số chuẩn hóa với kết quả thực tế, và không suy nguyên nhân hay tác động của một can thiệp chỉ từ xu hướng.

**Toàn bộ số liệu, phân khúc, thời điểm và chi phí trong bài là dữ liệu tổng hợp giả định dùng cho học tập, không phải dữ liệu nội bộ hay số liệu của doanh nghiệp thực tế.**

## 2. Sau bài học, người học sẽ làm được gì?

1. Chốt **đơn vị quan sát, tử số, mẫu số, thời điểm và cửa sổ trưởng thành** của một chỉ số chuỗi thời gian.
2. Phân biệt **counts, rates, shares, weighted averages, standardized rates** và các chỉ số đổi gốc.
3. Nhận biết **Simpson reversal** khi cơ cấu phân khúc thay đổi qua nhiều kỳ.
4. Tính tỷ lệ gộp đúng bằng **tổng kết quả / tổng đối tượng đủ điều kiện**.
5. Dùng **direct standardization** với trọng số tham chiếu cố định và hiểu tại sao kết quả là **counterfactual descriptive mix**, không phải tỷ lệ quan sát.
6. Lựa chọn tham chiếu **kỳ gốc**, **cơ cấu gộp nhiều kỳ** hoặc **quần thể mục tiêu ngoại sinh**, nêu ưu và nhược điểm.
7. Phân rã thay đổi tỷ lệ gộp thành **within-segment effect** và **composition effect** bằng công thức đối xứng.
8. Xử lý phân khúc vắng mặt, mẫu số bằng 0, source thiếu, khách lặp kỳ, thay đổi định nghĩa và xu hướng mùa vụ.
9. Báo **bất định của tỷ lệ đã chuẩn hóa** mà không nhầm độ chính xác số học với bằng chứng thống kê hay quan hệ nhân quả.
10. Tái lập bằng **Python, SQL, R**, giải bài tập độc lập và viết readout rõ ràng cho quyết định kinh doanh.

## 3. “Điều chỉnh cơ cấu” không đồng nghĩa “làm đẹp xu hướng”

Ba hoạt động thường được gọi chung là chuẩn hóa, nhưng phục vụ các câu hỏi khác nhau:

| Hoạt động | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| **Chuẩn hóa mẫu số/exposure** | Đơn hàng trên 1.000 lượt truy cập; ticket trên 1.000 chuyến giao | Khối lượng khác nhau đã được tính đến chưa? |
| **Chuẩn hóa cơ cấu phân khúc** | Tỷ lệ chuyển đổi nếu mọi tháng đều có 20% khách mới, 80% quay lại | Có còn xu hướng nếu giữ nguyên mix? |
| **Chuẩn hóa thời gian/tiền tệ** | Doanh thu mỗi ngày kinh doanh, constant-currency, giá trị thực sau lạm phát | Các kỳ có cùng số ngày và sức mua/đơn vị tiền không? |
| **Điều chỉnh mùa vụ** | So cùng tháng năm trước hoặc dùng mô hình seasonal | Phần chênh có thể do lịch/mùa không? |
| **Index về kỳ gốc** | Tháng 01 = 100 | Chỉ số thay đổi tương đối bao nhiêu so với mốc? |
| **Z-score** | \((x-\mu)/\sigma\) theo một tập tham chiếu | Giá trị lệch bao nhiêu độ lệch chuẩn so với phân phối tham chiếu? |

**Giữ một mẫu số đúng không tự xử lý thay đổi mix.** Ví dụ tỷ lệ chuyển đổi đã có mẫu số người đủ điều kiện, nhưng nếu ngày càng nhiều khách mới vốn có baseline chuyển đổi thấp, tỷ lệ gộp vẫn đổi vì cấu trúc.

**Z-score theo từng tháng có thể xóa mất xu hướng mức độ**, vì mỗi tháng bị ép mean về 0. Không sử dụng z-score từng kỳ như một cách “công bằng hóa” so sánh doanh thu hoặc hiệu suất nếu mục tiêu là giữ thông tin chênh lệch giữa kỳ.

## 4. Hợp đồng đo lường cho bộ ví dụ sáu tháng

| Trường | Quy tắc trong ví dụ |
| --- | --- |
| **Population** | Người dùng đủ điều kiện thấy luồng đặt thuê, một dòng trên **canonical_user_id × tháng cohort** |
| **Tử số** | Số người trong cohort có **ít nhất một đặt thuê được xác nhận** trong **bảy ngày** kể từ lần đủ điều kiện đầu tiên của tháng |
| **Mẫu số** | Số người đủ điều kiện tại lần exposure đầu tiên của tháng, gồm người không xác nhận |
| **Phân khúc** | **Mới / Quay lại**, xác định **trước hoặc tại exposure đầu tiên** dựa trên lịch sử hợp lệ đã biết tại lúc đó |
| **Giai đoạn** | Sáu cohort tháng **01/2026–06/2026**, timezone **Asia/Ho_Chi_Minh** |
| **Cửa sổ theo dõi** | \([t_0,t_0+7\text{ ngày})\), không phải chỉ đến ngày cuối tháng |
| **As-of nguồn** | Giả định dữ liệu outcome, eligibility và identity đều **COMPLETE lúc 10/07/2026** |
| **Trùng người qua tháng** | Một khách có thể có mặt ở nhiều tháng, nhưng **không được trùng trong cùng tháng** |
| **Trọng số chuẩn hóa kỳ gốc** | **20% Mới / 80% Quay lại**, từ tỷ trọng của tháng 01 |
| **Trọng số chuẩn hóa gộp sáu kỳ** | Tổng đối tượng eligible từng nhóm trên sáu tháng, **giữ cố định** cho từng tháng |
| **Đơn vị báo cáo** | Tỷ lệ phần trăm (%) và thay đổi **điểm phần trăm (pp)** |
| **Mục đích** | Mô tả chênh lệch **within vs mix**, không ước lượng treatment effect |

Người đủ điều kiện 30/06 cần đủ bảy ngày theo dõi sang tháng 07. Vì vậy **không** lấy dataset snapshot lúc 01/07 rồi coi mọi người cuối tháng 06 chưa xác nhận là không chuyển đổi. Cohort chỉ “đủ tuổi” khi mỗi người đã có horizon và dữ liệu hậu kiểm cần thiết.

**Chốt phân khúc trước kết quả:** người “Mới” có thể trở thành “Quay lại” sau một đặt thuê trong tháng. Không được **phân lại theo outcome cuối kỳ** rồi gọi đó là phân khúc tại eligibility; việc này gây *post-outcome selection* và làm so sánh sai.

## 5. Cơ sở toán học: tỷ lệ tổng là trung bình có trọng số

Với kỳ \(t\), phân khúc \(g\), đặt:

- \(n_{t,g}\): người **eligible** thuộc nhóm \(g\) ở kỳ \(t\).
- \(y_{t,g}\): người chuyển đổi trong horizon hợp lệ.
- \(r_{t,g}=y_{t,g}/n_{t,g}\): tỷ lệ của nhóm, **chỉ tính khi \(n_{t,g}>0\)**.
- \(N_t=\sum_g n_{t,g}\): tổng người đủ điều kiện.
- \(w_{t,g}=n_{t,g}/N_t\): **tỷ trọng cơ cấu ở kỳ t**, \(\sum_g w_{t,g}=1\).

Tỷ lệ toàn kỳ:

\[
\boxed{
R_t^{raw}=\frac{\sum_g y_{t,g}}{\sum_g n_{t,g}}
=\sum_g w_{t,g}r_{t,g}.
}
\]

Hai thứ thay đổi theo thời gian: **\(r_{t,g}\)** (hiệu quả trong nhóm) và **\(w_{t,g}\)** (cơ cấu nhóm). Nếu chỉ nhìn \(R_t^{raw}\), không thể biết phần đóng góp của từng thay đổi.

**Không tính** \(R_t^{raw}=\frac{1}{G}\sum_g r_{t,g}\) nếu nhóm có mẫu số khác nhau; đó là **trung bình các phân khúc với trọng số bằng nhau**, một estimand khác.

## 6. Dữ liệu gốc: tháng nào cũng 1.000 người đủ điều kiện

Bộ ví dụ có sáu tháng độc lập về **số dòng cohort** nhưng không giả định user-month records độc lập về thống kê:

| Tháng | Mới eligible | Mới converted | Quay lại eligible | Quay lại converted | Tổng eligible | Tổng converted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **2026-01** | **200** | **40** | **800** | **400** | **1.000** | **440** |
| **2026-02** | **300** | **63** | **700** | **357** | **1.000** | **420** |
| **2026-03** | **400** | **88** | **600** | **312** | **1.000** | **400** |
| **2026-04** | **500** | **115** | **500** | **265** | **1.000** | **380** |
| **2026-05** | **700** | **168** | **300** | **162** | **1.000** | **330** |
| **2026-06** | **800** | **200** | **200** | **110** | **1.000** | **310** |
| **Tổng sáu tháng** | **2.900** | **674** | **3.100** | **1.606** | **6.000** | **2.280** |

Tất cả \(0\le y\le n\), tổng người từng tháng bằng 1.000 và nguồn đã giả định COMPLETE. Nhóm **Mới** tăng tỷ trọng từ **20% → 80%**. Nếu vẽ duy nhất tổng converted, số người chuyển đổi 440→310 cũng giảm; không được gọi đó là bằng chứng quy trình cho từng nhóm tệ đi.

**Lưu ý grain:** 6.000 là **user-month eligibility records**, không có nghĩa có 6.000 người duy nhất trên cả sáu tháng nếu khách lặp qua các kỳ. Các bảng kết quả phải ghi rõ mẫu số theo kỳ và cách suy luận thống kê.

## 7. Tính tỷ lệ chuyển đổi trong từng phân khúc

| Tháng | \(r_{\mathrm{Mới}}\) | \(r_{\mathrm{Quay\ lại}}\) | Tỷ trọng Mới |
| --- | ---: | ---: | ---: |
| 2026-01 | **20%** | **50%** | **20%** |
| 2026-02 | **21%** | **51%** | **30%** |
| 2026-03 | **22%** | **52%** | **40%** |
| 2026-04 | **23%** | **53%** | **50%** |
| 2026-05 | **24%** | **54%** | **70%** |
| 2026-06 | **25%** | **55%** | **80%** |

Tính tháng 01:

\[
r_{\mathrm{Mới},Jan}=40/200=\boxed{20\%},
\qquad
r_{\mathrm{Quay\ lại},Jan}=400/800=\boxed{50\%}.
\]

Tháng 06:

\[
r_{\mathrm{Mới},Jun}=200/800=\boxed{25\%},
\qquad
r_{\mathrm{Quay\ lại},Jun}=110/200=\boxed{55\%}.
\]

**Cả hai phân khúc đều tăng 5 pp**. Đây là thay đổi tỷ lệ **có điều kiện theo nhãn phân khúc**. Không tự suy “mỗi người cải thiện 5 pp” vì các tập user của từng tháng có thể khác người và khác đặc trưng trong nhóm.

## 8. Tỷ lệ gộp thô qua sáu giai đoạn

Tỷ lệ tổng bằng tổng converted chia tổng eligible:

| Tháng | Converted / eligible | \(R_t^{raw}\) | Chênh so tháng trước |
| --- | --- | ---: | ---: |
| **2026-01** | 440 / 1.000 | **44%** | — |
| **2026-02** | 420 / 1.000 | **42%** | **−2 pp** |
| **2026-03** | 400 / 1.000 | **40%** | **−2 pp** |
| **2026-04** | 380 / 1.000 | **38%** | **−2 pp** |
| **2026-05** | 330 / 1.000 | **33%** | **−5 pp** |
| **2026-06** | 310 / 1.000 | **31%** | **−2 pp** |

Từ đầu đến cuối:

\[
\boxed{\Delta R^{raw}=31\%-44\%=-13\ \mathrm{pp}.}
\]

Tỷ lệ thay đổi *tương đối* lại là:

\[
\frac{31\%-44\%}{44\%}\approx\boxed{-29{,}55\%}.
\]

**−13 pp khác −29,55% tương đối.** Một dashboard ghi “giảm 13%” không rõ nghĩa sẽ dễ gây hiểu lầm.

## 9. Tại sao Simpson reversal xuất hiện?

Gọi \(w_t\) là tỷ trọng khách Mới. Vì trong mỗi tháng tỷ lệ Quay lại cao hơn Mới **30 pp**, ta có:

\[
R_t^{raw}=w_t r_{t,M}+(1-w_t)r_{t,Q}.
\]

Ở Jan:

\[
R_{Jan}=0{,}2(0{,}20)+0{,}8(0{,}50)
=0{,}44.
\]

Ở Jun:

\[
R_{Jun}=0{,}8(0{,}25)+0{,}2(0{,}55)
=0{,}31.
\]

**Hai nhóm đều tốt hơn nhưng nhóm có baseline thấp lại chiếm nhiều hơn**, kéo tỷ lệ tổng xuống. Đây là một cấu trúc **Simpson reversal across time**: hướng thay đổi ở aggregate ngược với hướng thay đổi trong từng nhóm.

**Không gọi mix shift là lỗi dữ liệu mặc định.** Nếu chiến lược mở rộng sang khách mới, tỷ trọng Mới tăng có thể là kết quả kinh doanh mong muốn. Tỷ lệ tổng vẫn là **số thực của từng kỳ**; chuẩn hóa bổ sung một phép so sánh “giữ mix cố định”, không thay thế số thô.

## 10. Direct standardization: giữ tỷ trọng khách cố định ở kỳ gốc

Chọn vector trọng số tham chiếu \(w_g^\star\), không thay theo tháng, \(\sum_g w_g^\star=1\). **Tỷ lệ chuẩn hóa trực tiếp**:

\[
\boxed{
R_t^{std}(w^\star)=\sum_g w_g^\star r_{t,g}.
}
\]

Chọn kỳ gốc **Jan 2026** có \(w_M^\star=0{,}20\), \(w_Q^\star=0{,}80\).

\[
R_{Jan}^{std}=0{,}2(20\%)+0{,}8(50\%)
=\boxed{44\%}.
\]

\[
R_{Jun}^{std}=0{,}2(25\%)+0{,}8(55\%)
=\boxed{49\%}.
\]

\[
\boxed{
\Delta R^{std}
=49\%-44\%
=+5\ \mathrm{pp}.
}
\]

**Jun chuẩn hóa 49% không phải tỷ lệ chuyển đổi thực của tháng 06.** Nó diễn giải: “Nếu tháng 06 có cùng cơ cấu Mới/Quay lại **20/80** của tháng 01, và **giữ nguyên các tỷ lệ tháng 06 trong từng nhóm**, tỷ lệ tổng giả định sẽ là 49%.”

Trong dữ liệu thực, việc thay mix có thể đồng thời thay cả thành phần **bên trong từng nhóm**, saturation, seasonality và hành vi. Do đó đây là một **điều chỉnh mô tả**, không phải một can thiệp khả thi để biến 31% thành 49%.

## 11. Chuỗi tỷ lệ gộp và chuẩn hóa: cùng một dữ liệu, hai góc nhìn

| Tháng | Tỷ trọng Mới quan sát | **Raw rate** | **Jan-mix standardized rate** |
| --- | ---: | ---: | ---: |
| **2026-01** | 20% | **44%** | **44%** |
| **2026-02** | 30% | **42%** | **45%** |
| **2026-03** | 40% | **40%** | **46%** |
| **2026-04** | 50% | **38%** | **47%** |
| **2026-05** | 70% | **33%** | **48%** |
| **2026-06** | 80% | **31%** | **49%** |

Chuỗi **raw** giảm qua sáu tháng. Chuỗi **standardized theo Jan mix** tăng **1 pp/tháng** vì mỗi phân khúc đều tăng đúng 1 pp/tháng trong toy. Hai đường đều đúng nhưng trả lời **hai câu hỏi khác nhau**.

Một biểu đồ tốt cần vẽ **hai đường với legend rõ**, không đặt nhãn duy nhất “conversion rate” cho cả hai. Nên thêm đường **tỷ trọng Mới** ở panel riêng, không dùng trục phụ dễ gây hiểu nhầm độ lớn.

## 12. Chọn kỳ tham chiếu: khi nào dùng đầu kỳ?

**Kỳ đầu** là lựa chọn có ý nghĩa khi mục tiêu là so với **cấu trúc vận hành ban đầu**. Ưu điểm: dễ giải thích và có thể khóa trước khi xem outcome kỳ mới. Hạn chế:

- Kỳ gốc có thể bất thường vì campaign, seasonality hoặc onboarding change.
- Nhóm có tỷ trọng rất nhỏ ở kỳ gốc có thể bị **ít được đại diện** trong kết quả chuẩn hóa.
- Các nhóm xuất hiện sau kỳ gốc mà chưa tồn tại ở gốc có **trọng số bằng 0**, khiến tác động của nhóm mới bị che.
- Kỳ gốc là mẫu hữu hạn, tỷ trọng 20/80 cũng có thể có bất định nếu dùng để suy rộng.

Nếu mục tiêu đánh giá chiến lược mở rộng tập khách mới, báo **raw mix, số khách, conversion từng phân khúc và standardization** cùng nhau; không sử dụng một mình chỉ số standardized để đánh giá toàn bộ chiến lược.

## 13. Chuẩn hóa bằng cơ cấu gộp tất cả sáu kỳ

Tổng eligible **Mới** trong sáu tháng:

\[
200+300+400+500+700+800
=\boxed{2.900}.
\]

Tổng eligible **Quay lại**:

\[
800+700+600+500+300+200
=\boxed{3.100}.
\]

Nếu chọn một **tham chiếu gộp sáu kỳ cố định**:

\[
w_M^{pool}=2900/6000\approx0{,}483333,\quad
w_Q^{pool}=3100/6000\approx0{,}516667.
\]

Áp dụng **cùng trọng số này cho mọi tháng**, kết quả:

| Tháng | \(R_t^{std}(\text{pooled mix})\) |
| --- | ---: |
| 2026-01 | **35,5%** |
| 2026-02 | **36,5%** |
| 2026-03 | **37,5%** |
| 2026-04 | **38,5%** |
| 2026-05 | **39,5%** |
| 2026-06 | **40,5%** |

Vì cả hai phân khúc tăng 5 pp từ Jan đến Jun nên **mọi bộ trọng số cố định hợp lệ** đều cho thay đổi **+5 pp** trong ví dụ. Nhưng **mức chuẩn hóa tuyệt đối** khác: Jan-mix cho 44→49%, pooled-mix cho 35,5→40,5%.

**Cảnh báo look-ahead:** Nếu muốn xuất dashboard theo thời gian thực tại tháng 02/2026, không được dùng cơ cấu của **tháng 03–06/2026** làm “tham chiếu đã biết từ tháng 02” mà không nói đó là phép điều chỉnh **hậu nghiệm**. Trong production, khóa reference cohort/version trước kỳ cần dự báo/ra quyết định; nếu dùng pooled mix cho phân tích lịch sử, công bố **ngày xây tham chiếu**.

## 14. Cơ cấu ngoại sinh: áp dụng khi quần thể mục tiêu đã được định trước

Một chương trình có thể muốn chuẩn hóa về **cơ cấu khách hàng mục tiêu của năm tài chính** do Finance/Product chốt trước:

\[
w^\star=(0{,}40\text{ Mới};\ 0{,}60\text{ Quay lại}).
\]

Ví dụ với bộ dữ liệu hiện tại:

\[
R_{Jan}^{std,40/60}=0{,}4(20\%)+0{,}6(50\%)
=\boxed{38\%},
\]

\[
R_{Jun}^{std,40/60}=0{,}4(25\%)+0{,}6(55\%)
=\boxed{43\%}.
\]

Chênh **+5 pp** như trên. Nhưng nếu nhóm A tốt lên và nhóm B tệ đi, **chọn tham chiếu 20/80, 40/60 hay 50/50 có thể thay đổi cả mức độ và dấu của trend chuẩn hóa**. Vì vậy trọng số phải đến từ **câu hỏi kinh doanh**, được versioned và công bố, không được chọn sau khi xem để có kết quả thuận lợi.

## 15. Phân rã thay đổi thô: hiệu quả trong nhóm hay dịch chuyển mix?

Với \(R_t=\sum_g w_{t,g}r_{t,g}\), ta muốn tách chênh tổng giữa kỳ 0 và kỳ 1:

\[
\Delta R
=R_1-R_0.
\]

Một cách phân rã chính xác, **đối xứng giữa hai kỳ**, là Kitagawa/Shapley hai thành phần:

\[
\boxed{
\Delta R_{\mathrm{within}}
=\sum_g\frac{w_{1,g}+w_{0,g}}{2}(r_{1,g}-r_{0,g}).
}
\]

\[
\boxed{
\Delta R_{\mathrm{mix}}
=\sum_g\frac{r_{1,g}+r_{0,g}}{2}(w_{1,g}-w_{0,g}).
}
\]

\[
\boxed{
\Delta R=\Delta R_{\mathrm{within}}+\Delta R_{\mathrm{mix}}.
}
\]

Đây là một **đồng nhất thức đại số**, phân bổ phần tương tác theo quy tắc đối xứng, không phải mô hình ước lượng treatment effect. Các kiểu decomposition khác (giữ cố định cơ cấu đầu kỳ hoặc cuối kỳ) có thể phân bổ phần tương tác khác nhau; phải gắn tên công thức.

## 16. Tính decomposition Jan → Jun bằng hai phân khúc

| Phân khúc | \(w_0\) Jan | \(w_1\) Jun | \(r_0\) Jan | \(r_1\) Jun |
| --- | ---: | ---: | ---: | ---: |
| **Mới** | **0,20** | **0,80** | **0,20** | **0,25** |
| **Quay lại** | **0,80** | **0,20** | **0,50** | **0,55** |

Phần thay đổi **within**:

\[
\begin{aligned}
\Delta R_{\mathrm{within}}
&=\frac{0{,}20+0{,}80}{2}(0{,}25-0{,}20)\\
&\quad+\frac{0{,}80+0{,}20}{2}(0{,}55-0{,}50)\\
&=0{,}5(0{,}05)+0{,}5(0{,}05)\\
&=\boxed{+0{,}05=+5\ \mathrm{pp}}.
\end{aligned}
\]

Phần thay đổi **mix**:

\[
\begin{aligned}
\Delta R_{\mathrm{mix}}
&=\frac{0{,}20+0{,}25}{2}(0{,}80-0{,}20)\\
&\quad+\frac{0{,}50+0{,}55}{2}(0{,}20-0{,}80)\\
&=0{,}225(0{,}60)+0{,}525(-0{,}60)\\
&=0{,}135-0{,}315\\
&=\boxed{-0{,}18=-18\ \mathrm{pp}}.
\end{aligned}
\]

Đối soát:

\[
\boxed{-13\ \mathrm{pp}=+5\ \mathrm{pp}-18\ \mathrm{pp}.}
\]

**Cách đọc:** Kết quả trong hai nhóm tăng, đóng góp **+5 pp** theo phương pháp đối xứng; tỷ trọng chuyển về nhóm baseline thấp đóng góp **−18 pp**; tổng quan sát giảm **−13 pp**.

**Không gọi −18 pp “thiệt hại do chương trình thu hút khách mới”.** Mix thay đổi có thể gắn với chiến lược, mùa vụ hoặc nguồn traffic, và những thay đổi không đo được trong từng nhóm vẫn tồn tại. Decomposition chỉ giải thích **phân rã toán học của số quan sát**.

## 17. Phân rã từng cặp tháng để phát hiện thời điểm mix đổi nhanh

Do tỷ lệ trong mỗi nhóm tăng đúng **1 pp mỗi tháng**, khoảng cách giữa hai nhóm luôn **30 pp**. Theo công thức đối xứng:

| Giai đoạn | Thay đổi tỷ trọng Mới | Within contribution | Mix contribution | Raw rate change |
| --- | ---: | ---: | ---: | ---: |
| Jan → Feb | +10 pp | **+1 pp** | **−3 pp** | **−2 pp** |
| Feb → Mar | +10 pp | **+1 pp** | **−3 pp** | **−2 pp** |
| Mar → Apr | +10 pp | **+1 pp** | **−3 pp** | **−2 pp** |
| Apr → May | **+20 pp** | **+1 pp** | **−6 pp** | **−5 pp** |
| May → Jun | +10 pp | **+1 pp** | **−3 pp** | **−2 pp** |
| **Jan → Jun** | **+60 pp** | **+5 pp** | **−18 pp** | **−13 pp** |

Việc cơ cấu Mới tăng mạnh nhất vào **Apr → May** trùng với tháng raw rate giảm mạnh nhất. Đây là **phát hiện mô tả**. Để biết vì sao tỷ trọng Mới tăng (campaign, thay đổi nguồn traffic, organic growth, tái định nghĩa returning) cần dữ liệu và phân tích nguyên nhân riêng.

## 18. Đừng cộng dồn “contribution” bằng phần trăm tương đối

Trong bảng trên, các thành phần **within/mix/raw** là **điểm phần trăm**, cộng được trên thang tỷ lệ tuyệt đối. Trái lại:

- Raw 44→42% là **−2 pp**, nhưng relative change **−4,55%**.
- 42→40% là **−2 pp**, relative change **−4,76%**.
- 44→31% là **−13 pp**, relative change **−29,55%**.

Không cộng số relative percentages từng tháng để suy Jan→Jun: **lợi suất tương đối** cần tính theo tỷ số nhân:

\[
\frac{R_{Jun}}{R_{Jan}}
=\prod_{t=Feb}^{Jun}\frac{R_t}{R_{t-1}}
=\frac{31}{44}.
\]

Trong bài phân rã một **rate level**, dùng **pp** nhất quán, không ghi “mix giảm 18%” khi kết quả chính xác là **−18 điểm phần trăm**.

## 19. Chỉ số gốc 100: hữu ích nhưng không thay thế chuẩn hóa mix

Nếu đặt Jan = 100 cho mỗi series:

\[
Index_t=100\times\frac{R_t}{R_{Jan}},
\]

thì:

| Tháng | Raw rate | **Raw index (Jan=100)** | Jan-mix standardized | **Standardized index (Jan=100)** |
| --- | ---: | ---: | ---: | ---: |
| Jan | 44% | **100,00** | 44% | **100,00** |
| Feb | 42% | **95,45** | 45% | **102,27** |
| Mar | 40% | **90,91** | 46% | **104,55** |
| Apr | 38% | **86,36** | 47% | **106,82** |
| May | 33% | **75,00** | 48% | **109,09** |
| Jun | 31% | **70,45** | 49% | **111,36** |

Index giúp nhìn **mức biến động tương đối từ một gốc**. Nhưng nếu chỉ đổi cả raw series thành index, **Simpson reversal vẫn còn**: 100→70,45. Muốn kiểm soát mix cần **tính standardized rates trước**, rồi mới đổi gốc nếu cần.

**Không áp index khi tỷ lệ kỳ gốc =0**: phép chia không xác định. Với chỉ số có giá trị âm hoặc thay dấu, index ratio có thể khó diễn giải; cần metric contract thích hợp.

## 20. Tổng hợp nhiều tháng: mẫu số phải đi cùng tử số

Trong toy:

\[
\mathrm{TotalConverted}_{6m}
=440+420+400+380+330+310
=\boxed{2.280}.
\]

\[
\mathrm{TotalEligible}_{6m}
=6(1.000)=\boxed{6.000\ \text{user-month}}.
\]

Tỷ lệ gộp trên **user-month records**:

\[
\boxed{R_{6m}^{raw}=2280/6000=38\%.}
\]

Vì **mỗi tháng có chính xác 1.000 eligible**, trung bình đơn giản sáu tỷ lệ monthly cũng là:

\[
(44+42+40+38+33+31)/6=38\%.
\]

**Đây là trùng hợp có điều kiện do mẫu số bằng nhau.** Nếu số eligible theo tháng khác nhau, cần tính tỷ lệ gộp theo **tổng tử số / tổng mẫu số**, không trung bình tỷ lệ. Và 6.000 user-month **không** phải 6.000 distinct users; muốn metric “tỷ lệ người duy nhất trong cả sáu tháng” cần xác định một outcome/horizon khác và khử lặp customer ID.

## 21. Mẫu số bằng 0: không được tự gán tỷ lệ phân khúc bằng 0%

Nếu một tháng **không có khách Quay lại** (\(n_{t,Q}=0\)):

\[
r_{t,Q}=\frac{y_{t,Q}}{0}
\quad\text{không xác định}.
\]

Nếu trọng số tham chiếu dành cho Quay lại **80%**, không thể tính trực tiếp:

\[
0{,}2r_{t,M}+0{,}8r_{t,Q}
\]

khi \(r_{t,Q}\) không có estimate. Gán \(r_{t,Q}=0\) sẽ tạo một **giảm giả**. Các lựa chọn cần quyết định trước:

1. **Đánh dấu standardized rate là UNKNOWN** cho kỳ không có support.
2. **Gộp nhóm theo rule định trước** nếu thực sự có thể diễn giải, không tùy ý sau khi xem kết quả.
3. **Model-based standardization** để dự đoán xác suất cho ô thiếu từ dữ liệu khác, với assumptions, validation và uncertainty rõ ràng.
4. Giới hạn **population chung có positivity/support** và công bố đã thay đổi estimand.

**Không chọn bỏ ô thiếu và tự renormalize trọng số** mà vẫn gọi cùng một chỉ số chuẩn hóa qua mọi tháng: trọng số đã đổi, tính so sánh mất.

## 22. Nhãn phân khúc và định nghĩa chỉ số phải bất biến hoặc có cầu nối

Một chuỗi dài có thể bị “gãy” vì:

- Tháng 04 đổi định nghĩa **Mới** từ “chưa mua lần nào” thành “chưa mua 30 ngày”.
- Tháng 05 chuyển từ **first eligible exposure** sang **mọi lượt session** làm denominator khác.
- Một thay đổi identity graph hợp nhất guest/account IDs, khiến New share sụt do dedup.
- Một thị trường mới có timezone, traffic mix và payment behavior khác.
- Hệ thống chuyển từ **order created** sang **order confirmed**.
- Đổi **cửa sổ conversion từ D7 sang D14** giữa hai tháng.
- Tỷ lệ không bao gồm khách hàng retry/canceled ở một kỳ nhưng lại bao gồm ở kỳ khác.

Nếu định nghĩa khác nhau, **không sử dụng direct standardization để “sửa” mọi thứ**. Phải backfill bằng contract nhất quán, dual-run hai định nghĩa hoặc tách **methodology break** khỏi business trend.

**Điều chỉnh cơ cấu chỉ có ý nghĩa sau khi đo lường cùng một hiện tượng trong từng phân khúc.**

## 23. Source completeness và cohort maturity qua nhiều kỳ

Trong ví dụ, mọi người thuộc tháng 06 có đủ D7 theo dõi tới đầu tháng 07, as-of **10/07/2026** có thể kiểm tra source complete. Trên dữ liệu thật cần:

| Rủi ro | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Right-censoring** | Người exposed 30/06 chưa đủ 7 ngày vào 01/07 | Chỉ dùng cohort trưởng thành hoặc survival model |
| **Lag trong order confirmation** | Booking xác nhận chậm và backfill sau cutoff | Watermark, restatement policy |
| **Source outage** | 200 user events bị mất trên Android | UNKNOWN/missing, không gán zero converted |
| **Denominator mất** | Bỏ người rời luồng sớm khỏi eligible | Phóng đại rate |
| **Duplicate identity** | Một người trong tháng có hai guest IDs | Dedup theo canonical ID và source key |
| **Returners history thiếu** | Khách cũ bị xếp Mới | Mix sai, chuẩn hóa cũng sai |
| **Late cancellations** | Confirmed rồi bị hủy, chính sách khác giữa các kỳ | Chốt trạng thái outcome và adjustment window |
| **Time zone mismatch** | Một sự kiện 00:30 giờ VN bị vào tháng trước theo UTC | Dùng cohort-month local calendar nhất quán |

Đối với D7 conversion, outcome xuất hiện **sau kỳ calendar** chưa chắc là sai: đó là **cohort follow-up theo user t0**. Nhưng phải mô tả rõ “đặt thuê trong 7 ngày từ exposure” thay vì “đơn phát sinh trong cùng tháng”.

## 24. Vì sao một user có mặt nhiều tháng ảnh hưởng phép suy luận?

Phép tính 44%, 31%, chuẩn hóa 49% và decomposition **vẫn đúng về số học** khi một người xuất hiện trong nhiều tháng với ID ổn định. Tuy nhiên:

- Conversion của cùng người ở các tháng có thể tương quan.
- Users hoạt động thường xuyên có nhiều **user-month records**, nên kết quả trên unit user-month khác trên unit unique user.
- Mùa vụ, chiến dịch và thay đổi sản phẩm cùng ảnh hưởng nhiều user qua thời gian.
- Standard error kiểu **hai mẫu binomial độc lập Jan/Jun** có thể không phản ánh đúng dependence nếu cùng người lặp tháng.

Nếu muốn suy rộng về các giai đoạn tương lai, cân nhắc **cluster bootstrap theo canonical_user_id** hoặc mô hình có cấu trúc repeated measures; nếu shock chung theo thời gian, cần thêm cách xử lý **time-cluster, autocorrelation và số kỳ giới hạn**. Không nhân số bản ghi để làm confidence interval giả hẹp.

## 25. Sai số của tỷ lệ chuẩn hóa dưới mô hình mẫu đơn giản

Giả sử trong **mỗi phân khúc của một tháng**, \(y_{t,g}\sim Binomial(n_{t,g},p_{t,g})\) và các phân khúc độc lập, **trọng số tham chiếu \(w^\star\) được coi là cố định/đã chốt ngoại sinh**. Phương sai xấp xỉ plug-in:

\[
\boxed{
\widehat{\mathrm{Var}}(R_t^{std})
=\sum_g (w_g^\star)^2
\frac{\hat p_{t,g}(1-\hat p_{t,g})}{n_{t,g}}.
}
\]

Đây là xấp xỉ tính theo **independent binomial strata**, có thể không phù hợp với sampling fraction, clustering, overdispersion, matching hoặc model-based estimates. Với cohort **census từ hệ thống** đã COMPLETE, standardized rate là một **phép mô tả đã biết của tập dữ liệu**; CI kiểu sampling chỉ liên quan khi có một quần thể mục tiêu lớn hơn cần suy luận.

**Lưu ý:** Trọng số Jan-mix được lấy từ chính dữ liệu tháng Jan, không phải hoàn toàn ngoại sinh. Công thức trên **điều kiện hóa trên reference weights đã chốt**. Nếu muốn suy luận về quá trình tạo ra cả reference mix, phải tính thêm bất định của việc ước lượng trọng số, tương quan với rate và thiết kế mẫu.

## 26. CI minh họa: xu hướng chuẩn hóa +5 pp chưa chắc đủ độ chính xác

Giữ reference weights \(w^\star=(0{,}2,0{,}8)\). Với Jan:

\[
\begin{aligned}
\hat V_{Jan}
&=(0{,}2)^2\frac{0{,}2(0{,}8)}{200}
+(0{,}8)^2\frac{0{,}5(0{,}5)}{800}\\
&=\boxed{0{,}000232}.
\end{aligned}
\]

\[
SE_{Jan}=\sqrt{0{,}000232}
\approx0{,}015232
\quad(1{,}5232\ \mathrm{pp}).
\]

Normal CI xấp xỉ 95% cho **mean rate chuẩn hóa Jan**:

\[
\boxed{44\%\pm1{,}96(1{,}5232\ \mathrm{pp})
\approx[41{,}01\%;46{,}99\%].}
\]

Với Jun:

\[
\begin{aligned}
\hat V_{Jun}
&=(0{,}2)^2\frac{0{,}25(0{,}75)}{800}
+(0{,}8)^2\frac{0{,}55(0{,}45)}{200}\\
&=\boxed{0{,}000801375}.
\end{aligned}
\]

\[
SE_{Jun}\approx0{,}028309
\quad(2{,}8309\ \mathrm{pp}).
\]

\[
\boxed{CI_{Jun,95\%}^{approx}
\approx[43{,}45\%;54{,}55\%].}
\]

Nếu **giả định thêm Jan/Jun là các mẫu độc lập**, variance của chênh bằng tổng hai variance; \(SE_{\Delta}\approx0{,}032146\), dẫn tới:

\[
\boxed{
CI_{\Delta,95\%}^{approx}
=5\ \mathrm{pp}\pm1{,}96(3{,}2146\ \mathrm{pp})
\approx[-1{,}30;\ 11{,}30]\ \mathrm{pp}.
}
\]

Khoảng này **bao gồm 0**. Vì vậy không được tuyên bố “đã chứng minh tỷ lệ chuẩn hóa tăng” ở mức ý nghĩa thông thường chỉ nhờ +5 pp trong toy **dưới giả định suy luận độc lập trên**. Nếu cùng users lặp tháng, công thức CI của chênh phải sửa covariance/cluster; nếu là census, những CI này không cần để tường thuật đúng các số trong toy.

## 27. Standardization không xóa toàn bộ khác biệt giữa các phân khúc

Giữ mix Mới/Quay lại cố định chỉ kiểm soát được **một chiều thành phần**. Trong nhóm Mới còn có thể thay đổi:

- Thiết bị, địa lý, nguồn traffic, mục đích thuê, mức giá.
- First-time exposure khác thời điểm trong funnel.
- Tỷ lệ tài khoản guest vs đăng ký, mức xác thực.
- Mức khuyến mãi, khả năng có hàng, trải nghiệm thanh toán.

Một quy trình hợp lý:

1. Bắt đầu từ **ít phân khúc định nghĩa ổn định** và đủ support.
2. Quan sát mix trong và giữa nhóm, tránh tạo quá nhiều ô có n nhỏ.
3. Dùng **multiway standardization** nếu có số lượng đủ, ví dụ \((\text{new/returning})\times(\text{mobile/web})\).
4. Nếu nhiều chiều liên tục, cân nhắc mô hình tỷ lệ có fixed reference distribution, **marginal standardization/g-computation** hoặc weighting có kiểm chứng.
5. Báo rõ phần nào đã điều chỉnh, phần nào chưa.

**Cảnh báo positivity:** Nếu trong một kỳ không có user thuộc tổ hợp “returning × thiết bị mới”, không thể suy tỷ lệ của ô đó trực tiếp. Mô hình có thể ngoại suy, nhưng phải gắn nhãn và làm sensitivity.

## 28. Định nghĩa phân khúc bằng biến hậu outcome là một lỗi nghiêm trọng

Ví dụ sai: xếp người dùng là **“Quay lại” nếu họ đặt thuê ít nhất hai lần trong chính tháng đang đánh giá**, rồi so conversion D7 giữa Mới/Quay lại. Nhãn đã được tạo bằng outcome/hành vi sau t0 nên:

- Tử số và mẫu số bị phụ thuộc vào kết quả.
- Cơ cấu \(w_{t,g}\) có thể thay đổi do chính conversion rate.
- Chuẩn hóa qua nhãn đó **không có nghĩa giữ mix khách trước khi chuyển đổi**.

Hãy dùng phân khúc **as-of t0** như “đã từng confirmed booking trước exposure đầu tháng”, không dùng lịch sử tương lai. Nếu dữ liệu snapshot hiện tại đã chứa future status, cần dựng **slowly changing dimension / as-of join** theo historical event time.

## 29. Điều chỉnh seasonality: một vấn đề khác thay đổi cơ cấu

Chuỗi sáu tháng có thể chịu **mùa du lịch, ngày nghỉ, campaign calendar và nguồn hàng**. Chuẩn hóa tỷ trọng Mới/Quay lại không tự loại mùa:

- Nếu trong cả hai nhóm conversion tăng nhờ **mùa cao điểm**, standardized rate cũng tăng.
- Nếu số ngày làm việc thay đổi, tổng đơn hàng có thể đổi dù rate per exposure ổn định.
- Nếu cùng tháng của năm trước có peak, so MoM thiếu seasonality context.

Cách đánh giá mùa vụ:

1. Vẽ dữ liệu theo thời gian có đủ **nhiều chu kỳ mùa**.
2. So **YoY cùng tháng** khi định nghĩa nhất quán, nếu có.
3. Dùng seasonal indicators/STL hoặc regression với season terms, kiểm tra breakpoints và drift.
4. Nếu mục tiêu là **standardized conversion trend không chịu mix và seasonality**, cần nói rõ hai tầng adjustment, không gộp tên “đã chuẩn hóa” mơ hồ.

**Không dùng STL trên chỉ sáu tháng để tuyên bố đã nhận dạng mùa vụ năm**: không đủ một chu kỳ 12 tháng.

## 30. Ngày làm việc, độ dài kỳ và exposure cũng cần nhất quán

Ví dụ độc lập: một nhóm vận hành xử lý:

| Giai đoạn | Số ticket giải quyết | Số ngày làm việc | Ticket/ngày làm việc |
| --- | ---: | ---: | ---: |
| P1 | **220** | **22** | **10,0** |
| P2 | **210** | **20** | **10,5** |

Tổng ticket giảm **220→210**, nhưng throughput tính trên ngày làm việc tăng **10→10,5 ticket/ngày**. Khi so năng suất, có thể còn cần **giờ nhân công, staffing capacity, case complexity và chất lượng** để tránh suy từ exposure sai.

Ví dụ thứ hai, 200 lỗi trên 10.000 lượt giao (20 lỗi/1.000 lượt) so với 240 lỗi trên 16.000 lượt giao (15 lỗi/1.000 lượt): số lỗi tăng nhưng **tỷ lệ lỗi theo exposure giảm**.

Đây là **normalization theo denominator**, không phải standardization theo customer mix. Nếu mix lỗi nhẹ/nặng hoặc vị trí giao thay đổi, có thể cần **điều chỉnh cơ cấu lần nữa**. Không thay một mẫu số bằng một mẫu số “đẹp” hơn nếu không phù hợp economic estimand.

## 31. Constant currency và giá trị thực: chuẩn hóa số tiền khác chuẩn hóa tỷ lệ

Khi báo doanh thu qua nhiều giai đoạn, cần phân biệt:

- **Nominal revenue:** giá trị quy đổi theo giao dịch/chính sách tỷ giá báo cáo của từng kỳ.
- **Constant-currency revenue:** tính cùng một tỷ giá tham chiếu cho các kỳ để cô lập phần thay đổi do FX, theo **rule áp dụng nhất quán**.
- **Real revenue:** điều chỉnh theo một chỉ số giá phù hợp để so sức mua, thường cần chọn **base period** và hiểu basket của index.
- **Volume hoặc unit economics:** quantity, price và mix sản phẩm có thể thay đổi; tỷ giá/correction alone không tách product mix.

Ví dụ *tách biệt*: một hợp đồng ghi nhận **100 USD** ở cả hai kỳ. Nếu FX VNĐ/USD là **25.000** rồi **26.000**, giá trị VNĐ theo spot từng kỳ từ **2,5 lên 2,6 triệu**, dù USD contract **không đổi**. Dùng cùng FX 25.000 cho hai kỳ thì constant-currency revenue vẫn **2,5 triệu VNĐ**.

**Đây không phải bài toán “tỷ lệ conversion có thay đổi mix”**, nhưng chung nguyên tắc: nếu đơn vị hoặc cơ cấu tham chiếu đổi theo kỳ, chênh tổng có thể chứa **thành phần đo lường** chứ không phản ánh toàn bộ kết quả hoạt động.

## 32. Trọng số theo exposure, theo khách hay theo doanh thu?

Lựa chọn trọng số quyết định **estimand**:

| Mục tiêu | Đơn vị/mẫu số thích hợp | Nguy cơ khi chọn sai |
| --- | --- | --- |
| Tỷ lệ người xác nhận một yêu cầu | **Người eligible** hoặc lượt yêu cầu theo contract | Mix user/session khác nhau |
| Tỷ lệ lỗi của đơn giao | **Số giao dịch/units** có nguy cơ lỗi | Khách mua nhiều chi phối kết quả |
| Doanh thu bình quân trên khách | **Đúng số khách trong cohort** | Chỉ chọn buyers làm denominator |
| Chất lượng phục vụ có trọng số giá trị | **Order value hoặc contribution** nếu được định nghĩa | Không còn là unit fill/order fill |
| Tỷ lệ nhân viên hoàn tất công việc | **Task exposure**; có thể tách complexity | Mỗi nhân viên workload khác nhau |

Trong bộ bài chính, \(w_{t,g}\) là **tỷ trọng người eligible**, không phải tỷ trọng conversion hay doanh thu. Nếu dùng **converted share** làm weight, trọng số phụ thuộc outcome: phép chuẩn hóa trở nên méo mó.

## 33. Có nên làm biến mất mix effect khỏi dashboard không?

**Không.** Một tổ chức cần xem ít nhất bốn lớp:

1. **Raw business outcome:** 44→31% cho tập user eligible thực tế, và số converted 440→310.
2. **Mix trend:** tỷ trọng Mới 20→80%, quy mô từng nhóm.
3. **Within-segment rates:** Mới 20→25%, Quay lại 50→55%.
4. **Standardized trend + decomposition:** Jan-mix 44→49%; within +5 pp, mix −18 pp.

Nếu sản phẩm thực sự hướng tới khách mới, raw conversion giảm vẫn ảnh hưởng **số người xác nhận và doanh thu dự kiến**. Standardization cho biết không nên gán toàn bộ sự sụt giảm đó cho **suy giảm trong nhóm**, nhưng **không loại bỏ trách nhiệm cải thiện trải nghiệm khách mới hoặc đánh giá economics của kế hoạch mở rộng**.

Một dashboard chỉ hiển thị standardized 49% mà giấu raw 31% sẽ làm mất thông tin về performance đối với **tập khách thực tế**.

## 34. Diễn giải “nếu giữ cơ cấu cũ” như một mô phỏng mô tả

Khi số eligible của tháng Jun bằng 1.000, chuẩn hóa theo mix Jan có thể diễn giải dưới dạng:

- **200 khách Mới giả định**, 25% conversion → **50 conversions kỳ vọng**.
- **800 khách Quay lại giả định**, 55% conversion → **440 conversions kỳ vọng**.
- Tổng **490 conversions trên 1.000 eligible giả định** → standardized rate **49%**.

Thực tế tháng Jun là **800 Mới** và **200 Quay lại**, nên:

\[
200_{\mathrm{Mới\ converted}}
+110_{\mathrm{Quay\ lại\ converted}}
=\boxed{310\ \mathrm{converted\ thực}}.
\]

**490 không phải số confirmed bookings thực đã phát sinh**, và **490−310=180** cũng không tự là lượng booking có thể cứu bằng một chính sách đổi cơ cấu khách hàng. Đây là **expected count theo mix tham chiếu**, chưa xét khả năng thực thi thay mix, năng lực phục vụ và các hiệu ứng tổng cân bằng thị trường.

## 35. Chuẩn hóa có thể cần điều chỉnh theo nhiều chiều

Nếu có \(G\) nhóm ổn định và mọi nhóm có tỷ lệ quan sát:

\[
R_t^{std}=\sum_{g=1}^{G}w_g^\star r_{t,g}.
\]

Khi phân nhóm gồm **cohort type × device × market**, ô có thể rất nhỏ, đặc biệt ở đầu chuỗi. Kiểm tra:

- **Support/positivity:** mọi ô có trọng số tham chiếu dương đều có đủ dữ liệu qua các kỳ.
- **Consistency:** phân nhóm đặt trước outcome, không đổi label giữa kỳ.
- **Stability:** standardized rates không hoàn toàn do một ô n nhỏ chi phối.
- **Uncertainty:** variance và covariance của rate estimates, reference weights nếu ước lượng.
- **Common support:** nếu sản phẩm mới ra mắt ở thị trường X, trước đây không có dữ liệu cho X; không được gán một rate vô căn cứ cho các kỳ trước.

Nếu phân tích nhiều chiều dẫn tới hàng nghìn ô rỗng, sử dụng **statistical modeling** có thể hợp lý hơn direct cell rates, nhưng phải gắn rõ là **model-adjusted estimates**, không ngụy trang thành weighted observed data.

## 36. Một ví dụ đổi dấu khi lựa chọn trọng số ảnh hưởng kết luận

Để thấy lý do không chọn reference tùy tiện, xét **ví dụ độc lập** (không liên quan bộ sáu tháng):

| Phân khúc | Rate kỳ 0 | Rate kỳ 1 | Thay đổi |
| --- | ---: | ---: | ---: |
| A | 20% | 30% | **+10 pp** |
| B | 60% | 55% | **−5 pp** |

Nếu trọng số tham chiếu **A20%/B80%**:

\[
\Delta R^{std}_{20/80}
=0{,}2(10\ \mathrm{pp})+0{,}8(-5\ \mathrm{pp})
=\boxed{-2\ \mathrm{pp}}.
\]

Nếu trọng số tham chiếu **A80%/B20%**:

\[
\Delta R^{std}_{80/20}
=0{,}8(10\ \mathrm{pp})+0{,}2(-5\ \mathrm{pp})
=\boxed{+7\ \mathrm{pp}}.
\]

Hai kết quả đều đúng theo **hai quần thể mục tiêu khác nhau**. Nếu định nghĩa quần thể nào sẽ được áp chính sách, đó là câu hỏi phải chốt trước khi chọn reference; không thể tùy chọn reference sau khi thấy đáp án.

## 37. Quy trình phân tích chuỗi thời gian có kiểm soát cơ cấu

Một workflow dễ kiểm toán:

1. **Khóa metric contract:** unit, numerator, denominator, period, time zone, follow-up horizon.
2. **Kiểm tra source completeness và độ tuổi cohort**, data-quality gates; thiếu thì không xuất trend hoàn chỉnh.
3. **Khóa stable segmentation** theo trạng thái as-of trước outcome.
4. **Aggregate raw \(n,y\)** trên đúng period×segment, kiểm tra \(0\le y\le n\).
5. **Tính raw rate và mix weights** đúng theo mẫu số.
6. **Chọn reference weights** theo kinh doanh và ghi rõ version, population, as-of.
7. **Tính standardized rate**, không lấp ô n=0 bằng 0% tùy ý.
8. **Phân rã within/mix** bằng phương pháp được gọi tên, đối soát tổng thay đổi.
9. **Vẽ raw, standardized, mix và within rates** trên thang/đơn vị phù hợp.
10. **Đánh giá temporal dependence, CI và seasonal/confounding changes** nếu suy luận ra ngoài dữ liệu.
11. **Triển khai readout** gồm observed facts, adjusted comparison, missingness, uncertainty và next checks.

### Sơ đồ luồng

~~~mermaid
flowchart TD
    A["Câu hỏi KPI theo thời gian"] --> B["Chốt eligibility, outcome D7, cohort month và as-of"]
    B --> C["QA dữ liệu: ID, trạng thái, maturity, source coverage"]
    C --> D{"Source COMPLETE, segments stable?"}
    D -->|"Không"| E["Đánh dấu UNKNOWN và điều tra, không điền zero"]
    D -->|"Có"| F["Tổng n và y theo period × segment"]
    F --> G["Raw R theo từng tháng và mix weights w(t)"]
    G --> H["Chọn weights tham chiếu đã versioned"]
    H --> I{"Tất cả ô reference-positive có support?"}
    I -->|"Không"| J["Đổi scope/model có assumptions hoặc không công bố"]
    I -->|"Có"| K["Tính standardized rate cố định weights"]
    K --> L["Within vs mix decomposition"]
    L --> M["So raw, adjusted, phân khúc, seasonality và CI"]
    M --> N["Readout, caveats và hướng kiểm chứng"]
~~~

Lưu ý: **không cần causal adjustment để được phép tính một descriptive standardized rate**, nhưng không thể dùng rate đó làm bằng chứng nhân quả về feature release hoặc campaign.

## 38. SQL — dữ liệu tự chứa và hai bộ trọng số tham chiếu

Ví dụ **PostgreSQL-style** sử dụng CTE VALUES, không cần bảng ngoài. Dữ liệu đã được tổng hợp đúng grain **month×segment**, các ô n>0. Trong production, phải dựng bảng này từ event-level records đủ maturity bằng **canonical-user dedup** và as-of join, không lấy created_order count chia số session count.

~~~sql
WITH cell_data(month_id, segment, eligible_n, converted_y) AS (
    VALUES
      ('2026-01','New',200,40),
      ('2026-01','Returning',800,400),
      ('2026-02','New',300,63),
      ('2026-02','Returning',700,357),
      ('2026-03','New',400,88),
      ('2026-03','Returning',600,312),
      ('2026-04','New',500,115),
      ('2026-04','Returning',500,265),
      ('2026-05','New',700,168),
      ('2026-05','Returning',300,162),
      ('2026-06','New',800,200),
      ('2026-06','Returning',200,110)
),
base_counts AS (
    SELECT segment, eligible_n AS n_base
    FROM cell_data
    WHERE month_id = '2026-01'
),
base_ref AS (
    SELECT
        segment,
        n_base::numeric / SUM(n_base) OVER () AS w_base
    FROM base_counts
),
pooled_counts AS (
    SELECT
        segment,
        SUM(eligible_n) AS n_pooled
    FROM cell_data
    GROUP BY segment
),
pooled_ref AS (
    SELECT
        segment,
        n_pooled::numeric / SUM(n_pooled) OVER ()
            AS w_pooled
    FROM pooled_counts
),
monthly AS (
    SELECT
        c.month_id,
        COUNT(*) AS n_cells,
        SUM(c.eligible_n) AS eligible_n,
        SUM(c.converted_y) AS converted_y,
        BOOL_AND(
            c.eligible_n > 0
            AND c.converted_y >= 0
            AND c.converted_y <= c.eligible_n
        ) AS valid_cells,
        SUM(
            c.converted_y::numeric
            / NULLIF(c.eligible_n, 0)
            * b.w_base
        ) AS std_base_rate,
        SUM(
            c.converted_y::numeric
            / NULLIF(c.eligible_n, 0)
            * p.w_pooled
        ) AS std_pooled_rate,
        SUM(CASE WHEN c.segment='New'
            THEN c.eligible_n ELSE 0 END)::numeric
            / NULLIF(SUM(c.eligible_n),0)
            AS new_share
    FROM cell_data c
    JOIN base_ref b USING (segment)
    JOIN pooled_ref p USING (segment)
    GROUP BY c.month_id
)
SELECT
    month_id,
    eligible_n,
    converted_y,
    CASE WHEN n_cells = 2 AND valid_cells
         THEN converted_y::numeric / NULLIF(eligible_n,0)
         ELSE NULL END AS raw_rate,
    CASE WHEN n_cells = 2 AND valid_cells
         THEN std_base_rate
         ELSE NULL END AS std_jan_mix_rate,
    CASE WHEN n_cells = 2 AND valid_cells
         THEN std_pooled_rate
         ELSE NULL END AS std_pooled_mix_rate,
    new_share,
    (n_cells=2 AND valid_cells) AS qa_pass
FROM monthly
ORDER BY month_id;
~~~

Kết quả kỳ vọng: raw **0,44; 0,42; 0,40; 0,38; 0,33; 0,31**; std Jan-mix **0,44; 0,45; 0,46; 0,47; 0,48; 0,49**; std pooled-mix **0,355 đến 0,405**.

**SQL toy chưa thay các kiểm định nguồn thực:** production cần **unique (month_id,segment)** trước khi JOIN, exactly two stable segments có reference weights, coverage per month, denominator từ canonical eligible users, source COMPLETE, outcome D7 matured, và check không có invalid/unknown segment bị loại khỏi JOIN. Nếu reference JOIN không match một segment, SQL có thể drop rows và vẫn tính ra số đẹp. Cần **anti-join/coverage gate riêng** trước khi công bố.

## 39. Python — dữ liệu sáu tháng, tỷ lệ gộp và hai loại chuẩn hóa

Mã dùng **pandas và NumPy**, không cần file bên ngoài. Dữ liệu **tổng hợp giả định**. Đọc từ trên xuống; các phần Python sau dùng DataFrame **ts** được tạo ở đây. Không thực thi mã trong bước soạn bài Knowledge.

~~~python
import numpy as np
import pandas as pd

ts = pd.DataFrame({
    "month": [
        "2026-01", "2026-02", "2026-03",
        "2026-04", "2026-05", "2026-06",
    ],
    "n_new": [200, 300, 400, 500, 700, 800],
    "y_new": [40, 63, 88, 115, 168, 200],
    "n_returning": [800, 700, 600, 500, 300, 200],
    "y_returning": [400, 357, 312, 265, 162, 110],
})

# Contract: one canonical user-month eligibility, both groups
# are exclusive/exhaustive, every row has matured D7 outcomes.
assert ts["month"].is_unique
assert (ts["n_new"] > 0).all()
assert (ts["n_returning"] > 0).all()
assert (ts["y_new"].between(0, ts["n_new"])).all()
assert (
    ts["y_returning"].between(0, ts["n_returning"])
).all()

ts["n_total"] = ts["n_new"] + ts["n_returning"]
ts["y_total"] = ts["y_new"] + ts["y_returning"]
ts["r_new"] = ts["y_new"] / ts["n_new"]
ts["r_returning"] = (
    ts["y_returning"] / ts["n_returning"]
)
ts["w_new"] = ts["n_new"] / ts["n_total"]
ts["w_returning"] = (
    ts["n_returning"] / ts["n_total"]
)
ts["raw_rate"] = ts["y_total"] / ts["n_total"]

assert (ts["n_total"] == 1000).all()
assert ts["n_total"].sum() == 6000
assert ts["y_total"].sum() == 2280
assert ts["n_new"].sum() == 2900
assert ts["n_returning"].sum() == 3100
assert ts["y_new"].sum() == 674
assert ts["y_returning"].sum() == 1606

# Jan mix: chosen once and kept fixed for ALL months.
w_ref_new = float(ts.loc[0, "w_new"])
w_ref_returning = float(ts.loc[0, "w_returning"])
assert np.isclose(w_ref_new, .20)
assert np.isclose(w_ref_returning, .80)

# Historical pooled mix: descriptive reference as of Jul 2026.
w_pool_new = (
    ts["n_new"].sum() / ts["n_total"].sum()
)
w_pool_returning = 1.0 - w_pool_new

ts["std_jan_rate"] = (
    w_ref_new * ts["r_new"]
    + w_ref_returning * ts["r_returning"]
)
ts["std_pool_rate"] = (
    w_pool_new * ts["r_new"]
    + w_pool_returning * ts["r_returning"]
)

assert np.allclose(
    ts["raw_rate"],
    [.44, .42, .40, .38, .33, .31],
)
assert np.allclose(
    ts["std_jan_rate"],
    [.44, .45, .46, .47, .48, .49],
)
assert np.allclose(
    ts["std_pool_rate"],
    [.355, .365, .375, .385, .395, .405],
)
assert np.isclose(
    ts["raw_rate"].mean(), 2280/6000
)
print(ts[[
    "month", "n_total", "y_total", "w_new",
    "r_new", "r_returning", "raw_rate",
    "std_jan_rate", "std_pool_rate"
]])
~~~

**Điều mã chưa chứng minh:** completeness của nguồn event, segment as-of, absence of duplicate users hay outcomes D7 không bị backfill trễ. Các asserts chỉ kiểm tra consistency của bảng toy đã khai báo.

## 40. Python — phân rã within/mix và kiểm tra identity

Tiếp nối bảng **ts** ở mục 39. Hàm dưới đây triển khai **Kitagawa/Shapley đối xứng**, áp dụng được cho nhiều nhóm miễn vector rates/weights cùng thứ tự và tất cả các nhóm có support.

~~~python
import numpy as np

def decompose_two_periods(r0, r1, w0, w1):
    r0 = np.asarray(r0, dtype=float)
    r1 = np.asarray(r1, dtype=float)
    w0 = np.asarray(w0, dtype=float)
    w1 = np.asarray(w1, dtype=float)
    assert r0.shape == r1.shape == w0.shape == w1.shape
    assert np.isclose(w0.sum(), 1.0)
    assert np.isclose(w1.sum(), 1.0)
    assert np.all((r0 >= 0) & (r0 <= 1))
    assert np.all((r1 >= 0) & (r1 <= 1))
    within = (((w0 + w1) / 2) * (r1-r0)).sum()
    mix = (((r0 + r1) / 2) * (w1-w0)).sum()
    raw_change = (w1*r1).sum() - (w0*r0).sum()
    assert np.isclose(within+mix, raw_change)
    return {
        "within": float(within),
        "mix": float(mix),
        "raw_change": float(raw_change),
    }

def rate_weight_pair(row):
    rates = np.array(
        [row["r_new"], row["r_returning"]]
    )
    weights = np.array(
        [row["w_new"], row["w_returning"]]
    )
    return rates, weights

r0, w0 = rate_weight_pair(ts.iloc[0])
r1, w1 = rate_weight_pair(ts.iloc[-1])
d = decompose_two_periods(r0, r1, w0, w1)
assert np.isclose(d["within"], .05)
assert np.isclose(d["mix"], -.18)
assert np.isclose(d["raw_change"], -.13)

monthly_changes = []
for i in range(1, len(ts)):
    left, lw = rate_weight_pair(ts.iloc[i-1])
    right, rw = rate_weight_pair(ts.iloc[i])
    k = decompose_two_periods(left, right, lw, rw)
    monthly_changes.append({
        "from_month": ts.loc[i-1, "month"],
        "to_month": ts.loc[i, "month"],
        **k,
    })
diff_df = pd.DataFrame(monthly_changes)
assert np.allclose(diff_df["within"], .01)
assert np.allclose(
    diff_df["mix"],
    [-.03, -.03, -.03, -.06, -.03],
)
assert np.allclose(
    diff_df["raw_change"],
    [-.02, -.02, -.02, -.05, -.02],
)
assert np.isclose(diff_df["within"].sum(), .05)
assert np.isclose(diff_df["mix"].sum(), -.18)
print("Jan-Jun symmetric decomposition:", d)
print(diff_df)
~~~

Trong tình huống tổng quát, **within** và **mix contributions theo từng tháng** có thể thay đổi phức tạp; tổng hai thành phần của các cặp liên tiếp vẫn cộng đúng tổng raw change nếu từng tháng dùng cùng phân khúc và identity được áp dụng chính xác. Tuy nhiên tổng từng thành phần theo từng bước **không nhất thiết trùng** decomposition trực tiếp kỳ đầu→kỳ cuối do khác đường đi/trọng số tương tác. Ví dụ toy trùng nhờ cấu trúc đơn giản.

## 41. Python — khoảng tin cậy minh họa, với cảnh báo về giả định

Code chỉ dành cho **independent binomial strata, fixed reference weights và hai kỳ độc lập**. Nó không xử lý covariance do users lặp kỳ, source missing, seasonality hoặc uncertainty của reference weights. Không dùng CI này làm causal interval.

~~~python
import numpy as np

def conditional_std_variance(row, wn=.20, wr=.80):
    p_new = float(row["r_new"])
    p_return = float(row["r_returning"])
    n_new = int(row["n_new"])
    n_return = int(row["n_returning"])
    return (
        wn**2 * p_new*(1-p_new)/n_new
        + wr**2 * p_return*(1-p_return)/n_return
    )

jan = ts.iloc[0]
jun = ts.iloc[-1]
v_jan = conditional_std_variance(jan)
v_jun = conditional_std_variance(jun)
se_jan = np.sqrt(v_jan)
se_jun = np.sqrt(v_jun)

p_jan = float(jan["std_jan_rate"])
p_jun = float(jun["std_jan_rate"])
ci_jan = (p_jan-1.96*se_jan, p_jan+1.96*se_jan)
ci_jun = (p_jun-1.96*se_jun, p_jun+1.96*se_jun)

# Additional assumption: two monthly samples independent.
delta = p_jun-p_jan
se_delta = np.sqrt(v_jan+v_jun)
ci_delta = (
    delta-1.96*se_delta,
    delta+1.96*se_delta,
)

assert np.isclose(v_jan, .000232)
assert np.isclose(v_jun, .000801375)
assert np.allclose(ci_jan, [.4101461694, .4698538306])
assert np.allclose(ci_jun, [.4345152075, .5454847925])
assert np.allclose(
    ci_delta, [-.0130064552, .1130064552]
)
print({
    "Jan_95CI_assuming_iid": ci_jan,
    "Jun_95CI_assuming_iid": ci_jun,
    "Delta_Jun_minus_Jan": delta,
    "Delta_95CI_assuming_independent_months": ci_delta,
})
~~~

**CI of a standardized mean is not a predictive interval for one person.** Nếu hai tháng dùng cùng một nhóm customers, hãy ước lượng covariance hoặc cluster bootstrap theo user. Nếu full-population facts là mục tiêu, ưu tiên **source quality, definition continuity và coverage** thay vì in CI mặc định.

## 42. Python — vẽ hai đường tỷ lệ và một biểu đồ mix riêng

Biểu đồ mẫu sử dụng **Matplotlib**; dữ liệu lấy từ **ts** ở mục 39:

~~~python
import matplotlib.pyplot as plt

x = ts["month"].tolist()
fig, axes = plt.subplots(
    2, 1, figsize=(10, 7), sharex=True,
    gridspec_kw={"height_ratios": [2, 1]},
)
axes[0].plot(
    x, ts["raw_rate"]*100,
    marker="o", linewidth=2,
    label="Thực tế (raw mix)"
)
axes[0].plot(
    x, ts["std_jan_rate"]*100,
    marker="s", linewidth=2,
    label="Chuẩn hóa: Jan mix 20/80"
)
axes[0].set_ylabel("Tỷ lệ chuyển đổi (%)")
axes[0].set_ylim(0, 60)
axes[0].legend(loc="best")
axes[0].grid(alpha=.2)
axes[0].set_title(
    "Cùng dữ liệu, hai câu hỏi: raw vs fixed-mix"
)

axes[1].plot(
    x, ts["w_new"]*100,
    marker="d", linewidth=2,
    label="Tỷ trọng khách Mới"
)
axes[1].set_ylabel("Khách Mới (%)")
axes[1].set_ylim(0, 100)
axes[1].set_xlabel("Tháng cohort")
axes[1].grid(alpha=.2)
axes[1].legend(loc="best")

plt.xticks(rotation=30)
plt.tight_layout()
plt.show()
~~~

**Đồ thị nên ghi rõ “Jan-mix standardized là tỷ lệ hypothetical với weights 20/80”**. Nếu chỉ có các đường mà không giải thích tham chiếu, người xem có thể tưởng 49% là tỷ lệ thực tháng 06. Tránh dùng đường standardized làm KPI duy nhất cho performance đối với dân số khách thật.

## 43. R base — tái lập rate, weights và phân rã đối xứng

Code **R base** tự chứa, dùng cùng số liệu; không cần package ngoài, không chạy trong bước soạn bài.

~~~r
df <- data.frame(
  month=c(
    "2026-01","2026-02","2026-03",
    "2026-04","2026-05","2026-06"
  ),
  n_new=c(200,300,400,500,700,800),
  y_new=c(40,63,88,115,168,200),
  n_ret=c(800,700,600,500,300,200),
  y_ret=c(400,357,312,265,162,110),
  stringsAsFactors=FALSE
)

stopifnot(
  length(unique(df$month))==6,
  all(df$n_new>0),
  all(df$n_ret>0),
  all(df$y_new>=0 & df$y_new<=df$n_new),
  all(df$y_ret>=0 & df$y_ret<=df$n_ret)
)

df$n <- df$n_new+df$n_ret
df$y <- df$y_new+df$y_ret
df$r_new <- df$y_new/df$n_new
df$r_ret <- df$y_ret/df$n_ret
df$w_new <- df$n_new/df$n
df$w_ret <- df$n_ret/df$n
df$raw <- df$y/df$n

base_weights <- c(
  new=df$w_new[1],
  returning=df$w_ret[1]
)
pool_weights <- c(
  new=sum(df$n_new)/sum(df$n),
  returning=sum(df$n_ret)/sum(df$n)
)
df$std_base <- (
  base_weights["new"]*df$r_new +
  base_weights["returning"]*df$r_ret
)
df$std_pool <- (
  pool_weights["new"]*df$r_new +
  pool_weights["returning"]*df$r_ret
)

stopifnot(
  sum(df$n)==6000,
  sum(df$y)==2280,
  isTRUE(all.equal(
    df$raw, c(.44,.42,.40,.38,.33,.31)
  )),
  isTRUE(all.equal(
    unname(df$std_base),
    c(.44,.45,.46,.47,.48,.49)
  )),
  isTRUE(all.equal(
    unname(df$std_pool),
    c(.355,.365,.375,.385,.395,.405)
  ))
)

rates0 <- c(df$r_new[1], df$r_ret[1])
rates1 <- c(df$r_new[6], df$r_ret[6])
weights0 <- c(df$w_new[1], df$w_ret[1])
weights1 <- c(df$w_new[6], df$w_ret[6])

within <- sum(
  (weights0+weights1)/2 * (rates1-rates0)
)
mix <- sum(
  (rates0+rates1)/2 * (weights1-weights0)
)
raw_change <- df$raw[6]-df$raw[1]
stopifnot(
  isTRUE(all.equal(within, .05)),
  isTRUE(all.equal(mix, -.18)),
  isTRUE(all.equal(raw_change, -.13)),
  isTRUE(all.equal(within+mix, raw_change))
)

print(df[,c(
  "month","n","y","w_new","r_new","r_ret",
  "raw","std_base","std_pool"
)])
print(list(
  base_weights=base_weights,
  pool_weights=pool_weights,
  within=within,
  mix=mix,
  raw_change=raw_change
))
~~~

Python/R kiểm tra được **phép toán trên toy**, không thay thế quality assurance của user IDs, source maturity, segment as-of hoặc kiểm định nhân quả. Khi dữ liệu thật có missing cells, trước tiên xác định **điều kiện support và quy tắc xử lý NULL**, không dùng numeric fillna(0) để vượt qua lỗi.

## 44. Bài tập thực hành độc lập: tỷ lệ hoàn thành theo nhóm khách SMB và Enterprise

Một nền tảng SaaS muốn đánh giá **tỷ lệ hoàn thành một bước kích hoạt trong D7** trên các tài khoản đủ điều kiện. Đây là **bài tập giả định độc lập** với ví dụ khách Mới/Quay lại sáu tháng; **không cộng hai bộ dữ liệu hoặc dùng chung reference weights**.

### 44.1. Hợp đồng dữ liệu

- **Period**: ba cohort tháng **07, 08, 09/2026** tại Asia/Ho_Chi_Minh.
- **Unit**: canonical account × cohort month, tối đa một eligible/account/tháng.
- **Outcome**: hoàn thành bước kích hoạt trong \([t_0,t_0+7d)\) từ lần eligible đầu tiên của tháng.
- **Phân khúc cố định as-of t0**: **SMB** (doanh nghiệp nhỏ) và **Enterprise**; không phân lại sau activation.
- **As-of**: giả định **10/10/2026** đủ D7 và source COMPLETE cho cả ba tháng.
- **Mẫu số**: eligible accounts, bao gồm người không hoàn thành; số converted luôn trong \([0,n]\).
- **Đơn vị kết quả**: tỷ lệ % và thay đổi điểm phần trăm (pp).

### 44.2. Bộ số liệu chưa xử lý

| Tháng | SMB eligible | SMB activated | Enterprise eligible | Enterprise activated | Tổng eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| **2026-07** | **100** | **20** | **300** | **180** | **400** |
| **2026-08** | **200** | **50** | **200** | **130** | **400** |
| **2026-09** | **300** | **90** | **100** | **70** | **400** |

### 44.3. Yêu cầu

1. Tính **SMB rate**, **Enterprise rate**, **SMB eligible share** và **overall raw rate** của từng tháng.
2. Tính tổng converted từng tháng, và đối soát tổng ba tháng **eligible/activated**.
3. Dùng **cơ cấu July (25% SMB/75% Enterprise)** làm reference, tính standardized rate cho cả ba kỳ.
4. Dùng cơ cấu **eligible gộp cả ba tháng** làm tham chiếu cố định; tính weights và standardized rates.
5. Tính chênh **July→September** theo pp cho raw, July-mix standardized, pooled standardized.
6. Dùng **Kitagawa/Shapley đối xứng** phân rã raw change July→September thành within và mix contributions, kiểm tra tổng chính xác.
7. Phân rã từng bước **July→August** và **August→September** rồi đối soát.
8. Diễn giải số **activated giả định** nếu September có **400 eligible** với **cơ cấu July**, và so với actual September activated. Vì sao không tự gọi chênh là tác động của một chính sách?
9. Tính **thay đổi tương đối (%)** của raw July→September, phân biệt với **−10 pp**; so với relative change của July-mix standardized.
10. Một analyst lấy \((r_{SMB}+r_{Enterprise})/2\) làm rate thực tế mọi tháng. Khi nào phép tính có nghĩa và tại sao đây **không** là raw rate July/September?
11. **Tình huống dữ liệu khác, không cộng vào bảng ba tháng:** October có **360 SMB eligible**, nhưng **0 Enterprise eligible**. Có thể tính standardized October về reference July 25%/75% mà **không model/extrapolate** không? Nếu October source activation chưa COMPLETE, có được gán remaining customers là non-activated không?
12. Có thể gọi một standardized trend là **causal effect của release tháng 08** không? Nếu muốn đánh giá release, cần thêm thiết kế/kiểm định nào?
13. Viết readout 4–6 câu gửi Product/Growth ghi rõ raw vs adjusted, within/mix, reference weights và một giới hạn dữ liệu.

**Hãy tự giải trước khi xem lời giải.** Với mỗi phép chia, ghi mẫu số và phân khúc; giữ đơn vị **điểm phần trăm**, không cộng số phần trăm tương đối như các khoản tuyệt đối.

## 45. Tự đối chiếu bài tập SMB/Enterprise

### 45.1. Rates và cơ cấu từng tháng

| Tháng | SMB rate | Enterprise rate | SMB eligible share | Overall raw rate |
| --- | ---: | ---: | ---: | ---: |
| **July** | **20/100=20%** | **180/300=60%** | **100/400=25%** | **200/400=50%** |
| **August** | **50/200=25%** | **130/200=65%** | **200/400=50%** | **180/400=45%** |
| **September** | **90/300=30%** | **70/100=70%** | **300/400=75%** | **160/400=40%** |

Tổng eligible = \(400+400+400=\boxed{1.200\ \text{account-months}}\).

Tổng activated = \(200+180+160=\boxed{540\ \text{activated account-months}}\).

Gộp số dòng ba kỳ có tỷ lệ **540/1.200 = 45%**, không phải tỷ lệ distinct accounts trong ba tháng nếu khách có thể lặp.

### 45.2. Chuẩn hóa theo cơ cấu July

Trọng số July: \(w_{SMB}^\star=100/400=0{,}25\) và \(w_{Ent}^\star=300/400=0{,}75\).

\[
R_{Jul}^{std}
=0{,}25(20\%)+0{,}75(60\%)
=\boxed{50\%}.
\]

\[
R_{Aug}^{std}
=0{,}25(25\%)+0{,}75(65\%)
=\boxed{55\%}.
\]

\[
R_{Sep}^{std}
=0{,}25(30\%)+0{,}75(70\%)
=\boxed{60\%}.
\]

Raw **50→45→40%** đi xuống, trong khi standardized **50→55→60%** đi lên.

### 45.3. Chuẩn hóa theo cơ cấu gộp ba tháng

SMB eligible = \(100+200+300=\boxed{600}\). Enterprise eligible = \(300+200+100=\boxed{600}\). Tổng = 1.200, do đó weights gộp là **50%/50%**.

\[
R_{Jul}^{std,pool}
=0{,}5(20\%)+0{,}5(60\%)
=\boxed{40\%}.
\]

\[
R_{Aug}^{std,pool}
=0{,}5(25\%)+0{,}5(65\%)
=\boxed{45\%}.
\]

\[
R_{Sep}^{std,pool}
=0{,}5(30\%)+0{,}5(70\%)
=\boxed{50\%}.
\]

**Rate July raw là 50%**, còn **July pooled-standardized là 40%**. Không có mâu thuẫn: hai mẫu số/mix khác nhau.

### 45.4. Thay đổi đầu–cuối kỳ theo điểm phần trăm

\[
\Delta R^{raw}=40\%-50\%
=\boxed{-10\ \mathrm{pp}}.
\]

\[
\Delta R^{std,Jul}=60\%-50\%
=\boxed{+10\ \mathrm{pp}}.
\]

\[
\Delta R^{std,pool}=50\%-40\%
=\boxed{+10\ \mathrm{pp}}.
\]

Tương tự ví dụ chính, kết quả chuẩn hóa theo hai references có **mức khác nhau**, nhưng change bằng nhau vì SMB và Enterprise cùng tăng **10 pp**.

### 45.5. Kitagawa/Shapley July→September

| Group | \(w_0\) Jul | \(w_1\) Sep | \(r_0\) Jul | \(r_1\) Sep |
| --- | ---: | ---: | ---: | ---: |
| SMB | **0,25** | **0,75** | **0,20** | **0,30** |
| Enterprise | **0,75** | **0,25** | **0,60** | **0,70** |

Within:

\[
\Delta_{\mathrm{within}}
=\frac{0{,}25+0{,}75}{2}(0{,}30-0{,}20)
+\frac{0{,}75+0{,}25}{2}(0{,}70-0{,}60)
=\boxed{+0{,}10=+10\ \mathrm{pp}}.
\]

Mix:

\[
\Delta_{\mathrm{mix}}
=\frac{0{,}20+0{,}30}{2}(0{,}75-0{,}25)
+\frac{0{,}60+0{,}70}{2}(0{,}25-0{,}75)
\]

\[
=0{,}25(0{,}50)+0{,}65(-0{,}50)
=0{,}125-0{,}325
=\boxed{-0{,}20=-20\ \mathrm{pp}}.
\]

Đối soát:

\[
\boxed{-10\ \mathrm{pp}=+10\ \mathrm{pp}-20\ \mathrm{pp}}.
\]

### 45.6. Phân rã từng bước

| Giai đoạn | Within | Mix | Raw change |
| --- | ---: | ---: | ---: |
| **July→August** | **+5 pp** | **−10 pp** | **−5 pp** |
| **August→September** | **+5 pp** | **−10 pp** | **−5 pp** |
| **Tổng** | **+10 pp** | **−20 pp** | **−10 pp** |

Kiểm tra \(\Delta w_{SMB}=+0{,}25\) từng bước, khoảng cách giữa hai nhóm **40 pp**, nên mỗi mix contribution = \(-0{,}25\times40\ \mathrm{pp}=-10\ \mathrm{pp}\).

### 45.7. September nếu giả định giữ mix July

Với 400 eligible tháng September nhưng dùng mix July **25% SMB / 75% Enterprise**:

- **100 SMB × 30% = 30 activations giả định**.
- **300 Enterprise × 70% = 210 activations giả định**.
- Tổng **240/400 = 60%**, khớp standardized September.

Thực tế September: **90 SMB + 70 Enterprise = 160/400 = 40%**.

**240−160=80** là chênh theo **mô phỏng cơ cấu**, không tự là 80 activations sẽ tăng nếu Product “thay mix”. Mix có thể không thể can thiệp trực tiếp; và nếu thay mix, segment-specific rates có thể cũng thay.

### 45.8. Phần trăm tương đối khác điểm phần trăm

Raw July→September:

\[
\frac{40\%-50\%}{50\%}
=\boxed{-20\%\ \text{tương đối}},
\]

so với **−10 pp** tuyệt đối.

July-mix standardized:

\[
\frac{60\%-50\%}{50\%}
=\boxed{+20\%\ \text{tương đối}},
\]

so với **+10 pp** tuyệt đối.

### 45.9. Trung bình đơn giản hai segment rates

Ở July: \((20\%+60\%)/2=\boxed{40\%}\), **không** bằng raw 50%. Ở September: \((30\%+70\%)/2=\boxed{50\%}\), **không** bằng raw 40%.

Phép trung bình này **có nghĩa nếu mục tiêu thực sự là quần thể tham chiếu 50/50**, giống pooled mix của bài. Nhưng không được tự gọi nó là observed overall rate nếu tỷ trọng eligible của kỳ không phải 50/50.

### 45.10. October không có Enterprise hoặc source chưa hoàn chỉnh

Nếu October có \(n_{Ent}=0\), rate Enterprise \(y/0\) **không xác định**. July-mix chuẩn hóa cần trọng số Enterprise **75%**, do đó **không thể tính trực tiếp** từ October observed cells; phải báo **UNKNOWN** hoặc dùng mô hình có giả định và external validation.

Nếu source activation October chưa COMPLETE, không được gán “chưa thấy activation” thành “failed activation”. Cần khóa cohort maturity/source watermark và chỉ công bố khi đủ follow-up hoặc ghi provisional/partial với phương pháp phù hợp.

### 45.11. Có phải tác động của release tháng August?

**Không.** July–September raw giảm và standardized tăng là **association/time-series decomposition**. Release tháng August có thể trùng với seasonality, thay acquisition mix, pricing, data instrumentation và user behavior.

Nếu muốn causal impact, cần **randomized holdout**, staged rollout hợp lệ hoặc quasi-experimental design phù hợp (DiD, synthetic controls, ITS với các assumptions và đủ kỳ trước/sau). Outcome phải được định nghĩa trước và theo dõi đủ D7; giữ denominator, as-of và clustering thích hợp.

### 45.12. Readout mẫu

> “Trong ba cohort giả định, tỷ lệ hoàn thành D7 quan sát giảm **50%→40% (−10 pp)**, trong khi tỷ lệ của SMB tăng **20%→30%** và Enterprise tăng **60%→70%**. Cơ cấu SMB tăng từ **25% lên 75%**, nên khi chuẩn hóa mọi kỳ về cơ cấu July 25/75, tỷ lệ tương ứng tăng **50%→60% (+10 pp)**. Phân rã đối xứng cho thấy **within +10 pp, mix −20 pp**, tổng cộng đúng mức giảm raw **−10 pp**. Con số 60% là tỷ lệ mô phỏng theo mix July, **không phải** observed September 40% hay bằng chứng release gây tăng trưởng. Trước khi điều chỉnh mục tiêu hoặc triển khai thay đổi, cần kiểm tra history phân khúc, độ trưởng thành D7, source completeness và thiết kế đánh giá có đối chứng nếu cần kết luận nhân quả.”

## 46. Kiểm tra chất lượng dữ liệu trước khi đưa standardized trend lên dashboard

| Gate | Kiểm tra cụ thể | Điều kiện công bố |
| --- | --- | --- |
| **Identity** | Mỗi canonical user chỉ một eligible record trong tháng | Không trùng denominator/outcome |
| **Eligibility** | Có snapshot eligibility tại lần exposure đầu tiên | Không chỉ chọn người đã bắt đầu checkout |
| **Outcome** | Confirmed booking D7 theo cùng state definition | Không đếm pending/failed như confirmed |
| **Follow-up** | Mọi thành viên đủ D7 hoặc dùng phương pháp censoring hợp lệ | Không biến immature thành zero |
| **Completeness** | Đủ event coverage cho eligibility, identity và conversion | Missing ≠ failed conversion |
| **Segmentation** | New/Returning as-of trước outcome | Không gắn nhãn bằng hành vi tương lai |
| **Exclusive/exhaustive** | Tổng segment n = total n, unknown được báo riêng | Không drop user khi JOIN reference |
| **Denominator** | \(0\le y_{t,g}\le n_{t,g}\); n=0 là undefined | Không điền ô n=0 thành rate0 |
| **Time** | Tất cả cohort month theo một timezone | Không lẫn UTC ngày cuối tháng |
| **Reference version** | Trọng số khóa rõ ngày/quần thể/business goal | Không chọn reference để đạt kết quả tốt |
| **Reference support** | Ô có reference weight dương phải có rate estimate hợp lệ | UNKNOWN hoặc model-validated |
| **Metric continuity** | D7 window, booking state, traffic eligibility nhất quán | Có methodology break nếu thay đổi |
| **Arithmetic** | Raw = total y/total n; std = sum ref-weighted rates | Residual trong tolerance |
| **Decomposition** | Within + mix = raw period change | Không dư thành phần “Other” vô cớ |
| **Repeated users** | Có user_id để đánh giá dependence | Không dùng SE binomial độc lập nếu không phù hợp |
| **Time-series** | Có seasonal events, instrumentation changes, relevant context | Không gọi trend là causal |
| **Publication** | Raw, standardized, reference, segment mix cùng hiển thị | Không che observed performance |

**Một phép cộng đúng không chứng minh dữ liệu đúng**. Nếu Android telemetry mất 30% events, có thể cả converted và eligible cùng bị thiếu, khiến rate nhìn bình thường nhưng dân số và mix sai. Cần completeness checks độc lập dựa trên source counts/quality dimensions.

### Tình huống NULL dễ bị bỏ qua

Khi reference JOIN dùng inner join, một group mới hoặc misspelled có thể biến mất khỏi bảng trước khi tính tổng. Nếu sau JOIN, \(n_{total}=900\) nhưng nguồn canonical có 1.000 eligible, tỷ lệ được tính vẫn có thể nằm trong \([0,1]\) và nhìn hợp lý. Cần:

1. So **distinct segment set** ở mọi kỳ với reference segment set.
2. So **tổng n trước JOIN và sau JOIN**.
3. So **tổng converted trước và sau**, không chỉ rate.
4. Cảnh báo **missing/unknown segment share** theo kỳ.
5. Không renormalize reference weights tự động nếu một segment bị mất.

## 47. Những sai lầm thường gặp khi so sánh nhiều giai đoạn

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| **So raw rate mà không xem mix** | Có thể diễn giải sai Simpson reversal | Segment rates + weights qua thời gian |
| **Thay raw bằng standardized rồi giấu raw** | Che hiệu quả trên tập khách thực | Hiển thị song song |
| **Trung bình tỷ lệ phân khúc không trọng số** | Không bằng tỷ lệ gộp thực | Sum y / sum n |
| **Trung bình tỷ lệ tháng khi n khác nhau** | Tháng ít người bị cho weight quá lớn | Tổng converted/tổng eligible |
| **Tỷ trọng Converted dùng làm reference** | Weight phụ thuộc outcome | Weight từ eligible population |
| **Dùng weights mỗi tháng để gọi standardized** | Vẫn là raw weighting, không giữ mix | Reference weights cố định |
| **Chọn reference sau khi nhìn dấu kết quả** | Cherry-picking | Pre-specify business target |
| **Pooled weights dùng để backtest real-time trước khi có các kỳ sau** | Future information/look-ahead | Versioned historical vs decision-time ref |
| **Trọng số không cộng thành 1** | Rate chuẩn hóa không đúng quy mô | Validate normalization |
| **N=0 nghĩa là rate=0%** | Tạo performance giảm giả | UNKNOWN/model với assumption |
| **Drop ô missing, rồi đổi weight theo tháng** | So các target populations khác nhau | Complete reference support hoặc tách scope |
| **Segment đổi quy tắc giữa các tháng** | Trend có methodology break | Backfill/dual-run |
| **Phân khúc dựa trên conversion trong kỳ** | Outcome leakage và selection bias | Segment as-of trước outcome |
| **D7 tháng cuối chưa trưởng thành** | Tỷ lệ giảm do right-censoring | Cohort maturity và watermark |
| **Missing events coi là không converted** | Outcome error theo device/kênh | Source completeness/UNKNOWN |
| **User lặp tháng bị coi IID** | SE/CI có thể sai | Cluster/repeated-measures inference |
| **Confusing CI of rate with individual probability** | Sai nghĩa bất định | Descriptive vs inference/prediction |
| **CI không vượt 0 nghĩa là mọi phân khúc đều tốt hơn** | Có thể heterogeneity ngược | CIs và sample sizes theo subgroup |
| **Within effect gọi causal effect** | Decomposition không có treatment design | RCT/quasi-experiment |
| **Mix effect gọi thiệt hại của campaign** | Không có counterfactual | Separate incrementality evaluation |
| **Đổi gốc=100 xem là đã điều chỉnh mix** | Simpson reversal vẫn tồn tại | Standardize trước, index sau |
| **Đổi tỷ lệ pp thành relative % rồi cộng tuyến tính** | Sai phép tính | Giữ pp, relative ratios nhân |
| **Chỉ dùng 6 tháng để điều chỉnh mùa năm** | Không nhận dạng chu kỳ 12 tháng | Nhiều mùa, external calendar |
| **Z-score theo từng tháng** | Có thể xóa dấu chênh levels | Fixed reference scale nếu mục tiêu phù hợp |
| **Chia số event cho số người** | Units khác nhau, interpretation mơ hồ | Metric numerator/denominator contract |
| **So tổng ticket giữa kỳ khác số ngày làm việc** | Năng suất nhìn sai | Per-day/per-hour exposure |
| **Chuyển USD/VNĐ khác FX policy** | Chênh do FX | Constant currency riêng |
| **Điều chỉnh quá nhiều phân khúc n rất nhỏ** | Overfit/variance, positivity failure | Segment support/model validation |
| **Gộp các loại khách với outcome khác nghĩa** | Không có cùng estimand | Same funnel and states |
| **Tin một residual=0 là toàn bộ QA** | Lỗi nguồn đồng nhất vẫn khớp số học | Independent lineage/coverage checks |
| **Định dạng tỷ lệ 31 thành 31% khi dữ liệu là 0,31 mà không ghi unit** | Số liệu có thể sai 100× | Contract tỷ lệ [0,1] và hiển thị % |

## 48. Mẫu readout một trang cho báo cáo tháng

| Trường báo cáo | Giá trị trên ví dụ giả định |
| --- | --- |
| **Business question** | Conversion D7 giảm do kết quả trong nhóm hay mix khách? |
| **Kỳ theo dõi** | Cohort tháng 01–06/2026, as-of 10/07/2026 |
| **Đơn vị** | canonical user×month eligibility; D7 confirmed booking |
| **Segmentation** | Mới/Quay lại, khóa trước first eligible exposure |
| **Volume** | 1.000 eligible/tháng; Jan 440 và Jun 310 converted |
| **Raw conversion** | **44%→31%**, **−13 pp** |
| **Tỷ trọng Mới** | **20%→80%**, **+60 pp** |
| **Mới rate** | **20%→25%**, **+5 pp** |
| **Quay lại rate** | **50%→55%**, **+5 pp** |
| **Reference weights** | Jan mix **20% Mới / 80% Quay lại** |
| **Jan-mix standardized** | **44%→49%**, **+5 pp** |
| **Pooled reference** | 2.900/6.000 Mới và 3.100/6.000 Quay lại |
| **Pooled-mix standardized** | **35,5%→40,5%**, **+5 pp** |
| **Decomposition** | **Within +5 pp; Mix −18 pp**, tổng **−13 pp** |
| **Uncertainty** | CI giả định IID độc lập cho Δstd: **[−1,30; +11,30] pp**; cần cluster nếu users lặp |
| **Source caveat** | Số liệu giả định đủ D7; thực tế phải QA history, missingness, seasonality |
| **Causal caveat** | Không chứng minh release/campaign gây cải thiện |
| **Next checks** | Xem lý do tỷ trọng Mới tăng, economics/new user experience và đánh giá chính sách có đối chứng |

Một đoạn executive readout có thể dùng:

> “Tỷ lệ conversion D7 quan sát qua sáu cohort giảm **44% xuống 31% (−13 pp)**. Tuy nhiên, tỷ lệ của khách Mới tăng **20%→25%** và khách Quay lại tăng **50%→55%**, trong khi tỷ trọng Mới tăng **20%→80%**. Khi giữ cơ cấu tháng 01 cố định **20/80**, tỷ lệ chuẩn hóa tăng **44%→49% (+5 pp)**; phân rã đối xứng ghi nhận **within +5 pp và mix −18 pp**, đối soát đúng chênh tổng. Tỷ lệ chuẩn hóa là phép so sánh hypothetical theo cơ cấu tham chiếu, không thay thế raw 31% và chưa xác lập nguyên nhân của mix shift. Trước kết luận chính sách, cần kiểm tra phân khúc as-of, đủ D7, missingness, seasonality và test phù hợp nếu muốn đo tác động nhân quả.”

**Không viết “sản phẩm tăng tỷ lệ thành công 5 pp chắc chắn”**: chuẩn hóa mô tả within-group trend nhưng chưa loại time-varying confounders hoặc sampling/model uncertainty.

## 49. Checklist trước khi công bố chuỗi đã điều chỉnh cơ cấu

### Hợp đồng metric và dữ liệu

- [ ] Câu hỏi nêu rõ raw rate, standardized rate hay rate trên quần thể mục tiêu.
- [ ] Numerator, denominator, grain và timezone có định nghĩa thống nhất qua kỳ.
- [ ] Outcomes có follow-up đủ trưởng thành, không coi chưa quan sát là thất bại.
- [ ] Tất cả user-month records dedup theo canonical ID trong từng kỳ.
- [ ] Nếu user lặp nhiều kỳ, đơn vị inference được mô tả.
- [ ] Source completeness bao phủ eligibility, outcome và identity.
- [ ] Nhãn phân khúc xác định **as-of trước outcome**, ổn định giữa kỳ.
- [ ] Các phân khúc loại trừ nhau, bao phủ population cần so; unknown share được báo.
- [ ] Mọi ô có \(n\ge0\), \(0\le y\le n\); n=0 được đánh dấu UNKNOWN.
- [ ] Không bỏ mẫu số người không chuyển đổi.
- [ ] Không đổi confirmed-state definition hoặc D7/D14 window giữa các kỳ.

### Trọng số và standardization

- [ ] Chọn kỳ gốc/pooled/target population **vì câu hỏi kinh doanh**, không vì dấu của đáp án.
- [ ] Trọng số tham chiếu cố định qua tất cả kỳ so sánh và có **version**.
- [ ] Kiểm tra \(\sum_g w_g^\star=1\) và không có trọng số âm nếu dùng direct standardization.
- [ ] Nếu dùng historical pooled weights, ghi rõ as-of và điều kiện hindsight.
- [ ] Reference-positive segments có support/data/model hợp lệ trong mọi kỳ.
- [ ] Không tự điền n=0 thành r=0 hoặc renormalize thiếu một nhóm.
- [ ] Raw rate bằng **sum converted/sum eligible**, không mean segment rates tùy tiện.
- [ ] Standardized rate bằng \(\sum w^\star r\) với weights đã khóa.
- [ ] Nếu gọi “điều chỉnh theo cơ cấu”, nêu cụ thể đã điều chỉnh theo **những chiều nào**.
- [ ] Nếu dùng index base100, không coi đó là điều chỉnh cơ cấu; giá trị gốc không bằng 0.

### Phân rã, suy luận và thời gian

- [ ] Gọi tên phương pháp decomposition: symmetric Kitagawa/Shapley trong bài.
- [ ] Với mỗi cặp kỳ, **within + mix = raw change** trong tolerance.
- [ ] Báo pp khác relative %, giữ cùng tỷ lệ đơn vị.
- [ ] Nếu có multi-period path decomposition, không tự khẳng định bằng two-endpoint contributions trong mọi trường hợp.
- [ ] Không gọi mix effect/within effect là **causal treatment effect**.
- [ ] Kiểm tra date breakpoints, campaign, instrumentation, seasonality, price và channel changes.
- [ ] Nếu báo CI, nêu population/inference assumptions, clustering, reference uncertainty và đơn vị.
- [ ] Không dùng CI độc lập cho user lặp tháng khi dependence có ý nghĩa.
- [ ] Nếu full census là mục tiêu, nêu số mô tả và data quality thay vì CI bắt buộc.
- [ ] Không khẳng định mùa năm từ chuỗi chỉ sáu tháng.

### Cách trình bày và quyết định

- [ ] Hiển thị **raw + standardized + mix share + segment-specific rates**.
- [ ] Trục biểu đồ và legend ghi rõ percent, reference và data as-of.
- [ ] Có volumes eligible/converted để người đọc thấy cỡ mẫu.
- [ ] Nêu standardized rate là hypothetical mix, không phải realized conversions.
- [ ] Đặt cảnh báo cho phân khúc mất support/nhãn đổi/missing source.
- [ ] Nếu đề xuất thay chính sách, xét causal design và economic impact riêng.
- [ ] Có người chịu trách nhiệm metric contract, reference version và QA khi backfill.
- [ ] Có readout mô tả, giới hạn suy luận, next checks và điều kiện rollback nếu metric thay.

## 50. Kết luận: phải giữ nguyên quần thể so sánh trong câu hỏi, không che số thực

Với metric theo phân khúc:

\[
\boxed{
R_t^{raw}=\sum_g w_{t,g}r_{t,g},\qquad
R_t^{std}=\sum_g w_g^\star r_{t,g}.
}
\]

**Raw rate** phản ánh dân số thực từng kỳ. **Standardized rate** phản ánh một quần thể tham chiếu giả định hoặc đã chốt. Cả hai cần được báo, vì “hiệu quả của tập khách thực tế” và “xu hướng trong điều kiện giữ mix cố định” là **hai câu hỏi kinh doanh khác nhau**.

Trong toy sáu tháng:

\[
\boxed{
\Delta R^{raw}=-13\ \mathrm{pp}
=\underbrace{+5\ \mathrm{pp}}_{\mathrm{within}}
+\underbrace{(-18\ \mathrm{pp})}_{\mathrm{mix}}.
}
\]

Chuẩn hóa theo Jan mix cho **+5 pp**, còn raw rate **giảm 13 pp**. Phép phân rã giúp tránh gán toàn bộ sự thay đổi aggregate cho chất lượng sản phẩm, nhưng không biến một biểu đồ mô tả thành bằng chứng nhân quả.

**Ghi nhớ:** **Điều chỉnh cơ cấu hoặc chuẩn hóa khi so sánh qua nhiều giai đoạn phải bắt đầu từ tử số/mẫu số, grain và cửa sổ quan sát nhất quán; tiếp theo khóa reference weights và kiểm tra support; cuối cùng trình bày raw, standardized, within/mix, bất định và giới hạn diễn giải.** Chỉ dùng kết quả để khuyến nghị thay đổi khi đã đánh giá cả xu hướng khách thực tế, tính hợp lệ dữ liệu và — nếu cần kết luận tác động — một thiết kế nhân quả phù hợp.
