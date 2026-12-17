# Kết hợp quy mô tác động, phân khúc và bối cảnh thời gian

Một dashboard báo **tỷ lệ chuyển đổi (CVR) tháng 11 giảm từ 8,0% xuống 6,6%**. Người quản lý vội kết luận “trải nghiệm người dùng đang xấu đi” và đề nghị thay toàn bộ luồng mua. Nhưng khi tách nhóm, CVR của **phiên khách chưa từng mua** tăng từ **5,0% lên 5,5%**, còn CVR của **phiên khách đã từng mua** tăng từ **10,0% lên 11,0%**. Chuyện gì xảy ra? Tỷ trọng phiên của nhóm chưa từng mua tăng mạnh từ **40% lên 80%**. Chỉ số chung giảm dù từng nhóm đều cải thiện vì **cơ cấu tổng thể đã thay đổi**. Đây là một ví dụ của hiện tượng thường liên quan tới *Simpson's paradox*.

Một câu chuyện dữ liệu có ích không dừng ở “đường biểu đồ đi xuống”. Nó cần kết hợp **ba chiều**:

1. **Quy mô tác động:** thay đổi tuyệt đối bao nhiêu phiên, đơn, khách, tiền hoặc điểm phần trăm; mẫu số là gì?
2. **Phân khúc:** nhóm nào, quy mô mỗi nhóm ra sao, có khác biệt do hiệu suất bên trong nhóm hay do tỷ trọng nhóm?
3. **Bối cảnh thời gian:** dữ liệu thuộc kỳ nào, đã chốt chưa, diễn biến trong kỳ ra sao, có sự kiện hay thay đổi tracking cần kiểm chứng không?

Bài thuộc chương **Kể chuyện bằng dữ liệu**, module **DATA_ANALYTICS**: biến câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm tra giả thuyết, phân khúc và đưa ra khuyến nghị có căn cứ. Tất cả số liệu, sự kiện và đơn vị kinh tế trong ví dụ là **giả định phục vụ học tập**, không phải kết quả hoạt động hay doanh thu thực của một công ty.

> **Thông điệp trung tâm:** “Tỷ lệ tổng giảm” là **quan sát**; “tỷ trọng các nhóm thay đổi” là **một phân rã mô tả có thể kiểm tra**; “một chiến dịch gây ra biến động” là **giả thuyết nhân quả chưa được chứng minh**. Phải trình bày ba mức khẳng định khác nhau bằng ngôn ngữ khác nhau.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển câu hỏi kinh doanh thành **luận điểm kiểm chứng được**, không biến giả thuyết thành kết luận.
2. Trình bày đồng thời **mức hiện tại, chênh lệch tuyệt đối, chênh lệch tương đối và mẫu số**.
3. Phân biệt thay đổi **điểm phần trăm (pp)** với **% thay đổi tương đối**.
4. Phân biệt số phiên, số đơn, tỷ lệ chuyển đổi, AOV và đóng góp kinh tế giả định.
5. Xác định **đơn vị phân tích (session)**, định nghĩa phân khúc tại thời điểm phiên và phạm vi thời gian.
6. Tái dựng chính xác bảng tháng 10/11 gồm **10.000 phiên mỗi tháng**, **800 và 660 chuyển đổi**.
7. Giải thích vì sao **CVR chung giảm 1,4 pp** dù CVR của hai nhóm đều tăng.
8. Đối soát thay đổi **+240 chuyển đổi New, −380 Returning**, tổng **−140**.
9. Chuẩn hóa tỷ trọng phân khúc và tính **CVR tháng 11 tại cơ cấu tháng 10 là 8,8%**.
10. Phân rã biến động tổng theo **hiệu ứng tỷ lệ trong nhóm và hiệu ứng cơ cấu nhóm**, ghi rõ phương pháp.
11. Tính phân rã **đối xứng Shapley +0,7 pp và −2,1 pp**, cộng đúng **−1,4 pp**.
12. Chọn biểu đồ làm rõ **quy mô, composition và thời gian**, không đánh lừa thị giác.
13. Phân tích diễn biến bốn tuần tháng 11 mà không **trung bình tỷ lệ tuần sai mẫu số**.
14. Phân biệt **sự kiện có timestamp** với bằng chứng rằng sự kiện đó gây ra thay đổi.
15. Nhận diện khả năng **seasonality, selection, campaign mix, tracking change, late data**.
16. Đánh giá độ bất định, cỡ mẫu và giới hạn của ước lượng binomial khi có phiên lặp theo khách.
17. Dựng **Python/pandas** để tính chỉ số, phân rã, kiểm tra đối soát và định dạng bảng kể chuyện.
18. Viết **SQL** giữ đúng grain, segment as-of, denominator và snapshot trước khi đưa vào slide/dashboard.
19. Soạn một **executive summary/memo** gồm phát hiện, quy mô, giải thích mô tả, giới hạn và hành động.
20. Giải 20 bài thực hành, tự kiểm tra các phép tính, biểu đồ và cách phát ngôn có trách nhiệm.

## 2. Ba trụ cột của một câu chuyện ra quyết định

| Trụ cột | Câu hỏi cốt lõi | Nếu bỏ qua |
| --- | --- | --- |
| **Quy mô tác động** | Bao nhiêu đơn bị giảm, giảm bao nhiêu pp, nhóm nào đủ lớn để ảnh hưởng tổng? | Chỉ nêu % thay đổi lớn ở một nhóm rất nhỏ, thổi phồng mức độ ưu tiên. |
| **Phân khúc** | Hiệu suất bên trong nhóm thay đổi hay tỷ trọng nhóm thay đổi? | Đánh đồng biến động cơ cấu với chất lượng sản phẩm. |
| **Thời gian** | Khi nào thay đổi, trước hay sau sự kiện, dữ liệu có cùng độ trưởng thành? | Kể một câu chuyện không khớp ngày, seasonality hoặc dữ liệu backfill. |

Một phát hiện thuyết phục thường có cấu trúc:

> **Kết quả → mức độ → phân khúc → diễn biến theo thời gian → giới hạn → quyết định cần kiểm chứng.**

Đây không phải công thức kể chuyện duy nhất. Đôi khi cần bắt đầu bằng **rủi ro quan trọng** hoặc **một vấn đề an toàn** thay vì chỉ số giảm nhiều nhất; nhưng phải luôn giữ **nguồn, đơn vị, mẫu số và mức tin cậy**.

## 3. Hợp đồng dữ liệu của tình huống thực hành

Bộ dữ liệu giả định gồm các **eligible sessions** của dịch vụ S trong **hai tháng hoàn chỉnh 10/2026 và 11/2026**, timezone `Asia/Ho_Chi_Minh`, chốt số theo snapshot **10/12/2026 08:00+07**. Một eligible session có **tối đa một completed order** được ghi nhận chuyển đổi trong cùng phiên theo quy tắc attribution của bài. `Conversions` trong bài bằng **số phiên chuyển đổi**, đồng thời bằng số đơn được quy chiếu theo quy ước một đơn/phiên. Nếu hệ thống thực có nhiều đơn/phiên, phải định nghĩa lại metric thay vì mặc nhiên áp dụng.

| Thuộc tính | Quy tắc trong fixture |
| --- | --- |
| **Grain nguồn** | Một dòng mỗi `session_id`, bất biến trong snapshot. |
| **Grain bảng tổng hợp** | `local_month × customer_status_at_session`, hoặc `week × status`. |
| **Tử số** | Số phiên có **một completed order hợp lệ** trong phiên. |
| **Mẫu số** | Số **eligible sessions** cùng phạm vi ngày/nhóm/kênh, không phải unique users. |
| **New** | Tại **bắt đầu phiên**, khách chưa có completed order hợp lệ **trước** phiên đó. |
| **Returning** | Tại bắt đầu phiên, khách đã có completed order hợp lệ trước đó. |
| **Lịch sử** | Trạng thái tại phiên được tính bằng lịch sử trước thời điểm phiên, không tính lại sau khi lọc tháng. |
| **Bao phủ** | Mọi phiên trong fixture thuộc đúng **một trong hai nhóm**, không có unknown/anonymous. |
| **Thời gian** | Tháng theo lịch địa phương, không cộng tuần giao nhau. |
| **Dữ liệu chốt** | Snapshot có quality PASS, numerator/denominator đã trưởng thành; điều này **chỉ là giả định của fixture**. |
| **Chỉ số kinh tế mở rộng** | Nếu dùng, đóng góp giả định **40.000 VND/chuyển đổi**, không phải giá trị thực được kiểm chứng. |

Trong production, người chưa đăng nhập có thể không được phân loại new/returning một cách chắc chắn. Khi có `UNKNOWN`, phải báo coverage và xử lý như **tầng riêng** hoặc thiết kế phạm vi đánh giá; **không tự xóa các phiên chưa biết** rồi gọi phần còn lại là toàn traffic.

## 4. Bảng tháng 10 và tháng 11: mọi số có thể tự tính

| Tháng | Phân khúc tại phiên | Eligible sessions | Chuyển đổi | CVR |
| --- | --- | ---: | ---: | ---: |
| **10/2026** | **New** | **4.000** | **200** | **5,0%** |
| **10/2026** | **Returning** | **6.000** | **600** | **10,0%** |
| **10/2026** | **Tổng** | **10.000** | **800** | **8,0%** |
| **11/2026** | **New** | **8.000** | **440** | **5,5%** |
| **11/2026** | **Returning** | **2.000** | **220** | **11,0%** |
| **11/2026** | **Tổng** | **10.000** | **660** | **6,6%** |

Công thức gốc:

\[
\mathrm{CVR}(S)=\frac{\#\text{ phiên chuyển đổi trong }S}
{\#\text{ phiên hợp lệ trong }S}.
\]

\[
\mathrm{CVR}_{10}=\frac{200+600}{4000+6000}
=\frac{800}{10000}=\boxed{8{,}0\%}.
\]

\[
\mathrm{CVR}_{11}=\frac{440+220}{8000+2000}
=\frac{660}{10000}=\boxed{6{,}6\%}.
\]

Tháng 10 và tháng 11 đều có **10.000 phiên** trong tình huống học tập nên thay đổi số chuyển đổi và thay đổi CVR có cùng tỷ lệ tương đối. **Đây không phải quy luật chung**: khi số phiên thay đổi, cần tách traffic volume khỏi conversion efficiency.

## 5. Quy mô tác động: số tuyệt đối, điểm phần trăm, phần trăm tương đối

Thay đổi số chuyển đổi:

\[
\Delta C=C_{11}-C_{10}=660-800=\boxed{-140\text{ chuyển đổi}}.
\]

Thay đổi **điểm phần trăm**:

\[
\Delta \mathrm{CVR}=6{,}6\%-8{,}0\%
=\boxed{-1{,}4\text{ điểm phần trăm}}.
\]

Thay đổi **tương đối so với tỷ lệ kỳ trước**:

\[
\frac{6{,}6\%-8{,}0\%}{8{,}0\%}
=\boxed{-17{,}5\%}.
\]

**Cách nói đúng:** “CVR giảm **1,4 điểm phần trăm**, tương đương **17,5% so với mức 8,0% tháng trước**.” **Cách nói mơ hồ/sai:** “CVR giảm 1,4%” khi thực ra muốn nói 1,4 pp; hoặc “mất 17,5 điểm phần trăm”.

Một câu chuyện tốt thường ghi **cả ba số**: `8,0% → 6,6%`, `−1,4 pp`, `−140 chuyển đổi trên cùng 10.000 phiên mỗi tháng`. Với mục tiêu ưu tiên nguồn lực, **mức tác động tuyệt đối** đôi khi quan trọng hơn thứ tự các tỷ lệ thay đổi.

## 6. Bên trong từng phân khúc đang xảy ra điều gì?

| Nhóm | CVR 10/2026 | CVR 11/2026 | Chênh điểm pp | Chênh tương đối |
| --- | ---: | ---: | ---: | ---: |
| **New** | **5,0%** | **5,5%** | **+0,5 pp** | **+10%** |
| **Returning** | **10,0%** | **11,0%** | **+1,0 pp** | **+10%** |
| **Tổng** | **8,0%** | **6,6%** | **−1,4 pp** | **−17,5%** |

Cả hai nhóm đều tăng CVR **theo tỷ lệ quan sát**, trong khi tổng giảm. Điều này không mâu thuẫn toán học: CVR tổng không phải trung bình đơn giản của 5% và 10%; nó là trung bình **có trọng số theo số phiên**.

Không tuyên bố “trải nghiệm trong mỗi nhóm đã thực sự cải thiện có ý nghĩa thống kê” chỉ vì phần trăm quan sát cao hơn; cần xem thiết kế đo lường, sai số ước lượng, seasonality, tracking và lặp lại theo khách hàng.

## 7. Phân khúc là cách chia tổng thể, không chỉ hai màu trên biểu đồ

Tỷ trọng traffic:

| Phân khúc | Tỷ trọng 10/2026 | Tỷ trọng 11/2026 | Thay đổi |
| --- | ---: | ---: | ---: |
| **New** | \(4000/10000=\) **40%** | \(8000/10000=\) **80%** | **+40 pp** |
| **Returning** | \(6000/10000=\) **60%** | \(2000/10000=\) **20%** | **−40 pp** |
| **Tổng** | **100%** | **100%** | **0 pp** |

Nhóm New có CVR thấp hơn Returning ở **cả hai tháng**. Khi tỷ trọng New tăng mạnh, trung bình có trọng số của tổng sẽ bị kéo về mức thấp của New, ngay cả khi CVR của New và Returning đều tăng.

**Không gọi biến động tỷ trọng là bằng chứng chiến dịch mang về nhiều “khách mới”** nếu chưa kiểm nguồn acquiring/channel, danh tính và định nghĩa phân khúc. Fixture chỉ nói về **phiên có trạng thái chưa từng mua**, không đo trực tiếp **số khách mới duy nhất**.

## 8. Công thức tỷ lệ tổng có trọng số

Đặt \(s\in\{N,R\}\) là hai phân khúc, \(w_{s,t}\) là tỷ trọng **phiên** của nhóm \(s\) trong tháng \(t\), \(r_{s,t}\) là CVR của nhóm đó. Khi các nhóm loại trừ nhau và bao phủ đủ mẫu số:

\[
\boxed{R_t=\sum_s w_{s,t}r_{s,t}},
\qquad \sum_s w_{s,t}=1.
\]

Tháng 10:

\[
R_{10}=0{,}4(0{,}05)+0{,}6(0{,}10)
=0{,}02+0{,}06=\boxed{0{,}08}.
\]

Tháng 11:

\[
R_{11}=0{,}8(0{,}055)+0{,}2(0{,}11)
=0{,}044+0{,}022=\boxed{0{,}066}.
\]

**Không** lấy \((5{,}5\%+11\%)/2=8{,}25\%\) làm CVR tháng 11: cách đó tự giả định mỗi nhóm có đúng **50% phiên**, trong khi New chiếm **80%**.

## 9. Kiểm tra nghịch lý Simpson trước khi kể nguyên nhân

Hiện tượng minh họa có ba điều kiện rõ:

1. Hai phân khúc có **mức CVR nền khác nhau** (New thấp hơn Returning).
2. **Tỷ trọng phiên giữa hai nhóm dịch chuyển mạnh** theo thời gian.
3. **Tỷ lệ tổng được tính trên cùng grain/phạm vi**, không cộng tỷ lệ.

Chính vì vậy, mặc dù \(r_{N,11}>r_{N,10}\) và \(r_{R,11}>r_{R,10}\), tổng \(R_{11}<R_{10}\) vẫn có thể xảy ra.

Đây là **phân tích mô tả**, không đủ để kết luận “mọi vấn đề nằm ở marketing” hay “product hoàn toàn vô can”. Phân khúc New/Returning có thể **ẩn những khác biệt khác**: nguồn traffic, loại thiết bị, sản phẩm, trạng thái tồn kho, giá, thời gian trong ngày, quốc gia hoặc tracking. Phải kiểm tra các chiều hợp lệ trước khi khẳng định một nguyên nhân.

## 10. Phân rã theo số chuyển đổi: nhóm nào đóng góp vào thay đổi?

| Nhóm | Chuyển đổi T10 | Chuyển đổi T11 | Chênh tuyệt đối |
| --- | ---: | ---: | ---: |
| **New** | 200 | 440 | **+240** |
| **Returning** | 600 | 220 | **−380** |
| **Tổng** | 800 | 660 | **−140** |

\[
\boxed{(+240)+(-380)=-140}.
\]

New có thêm 240 chuyển đổi **vì đồng thời có nhiều phiên hơn và rate cao hơn**; Returning mất 380 chuyển đổi **dù rate tăng** vì số phiên giảm sâu. Đây là **đóng góp theo thay đổi số đơn**, **không** phải phân rã riêng hiệu ứng hiệu suất so với hiệu ứng composition.

Nếu báo “Returning gây ra 271% mức giảm” từ \(380/140\), số này **có thể >100%** do New bù lại +240; phải trình bày cả hai dấu, không dùng pie chart 100% cho các đóng góp có giá trị âm/dương.

## 11. Chuẩn hóa phân khúc: “tháng 11 nếu cơ cấu như tháng 10?”

Giữ **CVR theo nhóm của tháng 11**, nhưng dùng **trọng số phiên của tháng 10**:

\[
R_{11\mid w_{10}}
=0{,}4(5{,}5\%)+0{,}6(11{,}0\%)
=\boxed{8{,}8\%}.
\]

Giải thích: trên tổng 10.000 phiên giả định với **cơ cấu 40% New / 60% Returning**, nhưng **giữ nguyên mức CVR của hai nhóm trong tháng 11**, số chuyển đổi dự tính theo phép chuẩn hóa sẽ là:

\[
10000(0{,}088)=\boxed{880\text{ chuyển đổi}}.
\]

So với tháng 10, CVR chuẩn hóa này **cao hơn 0,8 pp**; so với tháng 11 thực tế (6,6%), nó **cao hơn 2,2 pp**, tương đương 220 chuyển đổi trên **10.000 phiên giả định**.

**Cảnh báo:** 880 là **kết quả counterfactual theo công thức chuẩn hóa composition**, **không phải forecast có thể thực hiện ngay**. Không thể tùy ý “đổi 4.000 phiên New thành Returning” như thay một nhãn; lịch sử mua, đặc điểm người dùng và nguồn kênh gắn với hành vi, nên rate của các nhóm **có thể thay đổi nếu can thiệp vào mix**.

## 12. Phân rã theo phương pháp tuần tự: phải nói rõ thứ tự

Đặt \(w_t\) là tỷ trọng nhóm, \(r_t\) là CVR nhóm. Một cách phân rã:

\[
R_{11}-R_{10}
=\sum_s w_{s,10}(r_{s,11}-r_{s,10})
 +\sum_s(w_{s,11}-w_{s,10})r_{s,11}.
\]

**Bước 1 — rate effect tại cơ cấu tháng 10:**

\[
0{,}4(5{,}5\%-5{,}0\%)
 +0{,}6(11{,}0\%-10{,}0\%)
=\boxed{+0{,}8\text{ pp}}.
\]

**Bước 2 — mix effect tại rate tháng 11:**

\[
(0{,}8-0{,}4)(5{,}5\%)
 +(0{,}2-0{,}6)(11{,}0\%)
=\boxed{-2{,}2\text{ pp}}.
\]

Đối soát:

\[
\boxed{+0{,}8-2{,}2=-1{,}4\text{ pp}}.
\]

Trong bảng điều hành, có thể chú thích **“phân rã theo thứ tự: giữ mix tháng 10 trước, sau đó đổi mix sang tháng 11”**. Nếu đảo thứ tự, phân bổ phần giao thoa giữa thay đổi mix/rate cho hai hiệu ứng sẽ khác, dù **tổng −1,4 pp giữ nguyên**.

## 13. Phân rã đối xứng kiểu Shapley để giảm phụ thuộc thứ tự

Với hai mốc thời gian và các nhóm đã định nghĩa cố định, có thể chia đều phần tương tác giữa hai thứ tự:

\[
\mathrm{RateEffect}
=\sum_s\frac{w_{s,10}+w_{s,11}}{2}
  (r_{s,11}-r_{s,10}).
\]

\[
\mathrm{MixEffect}
=\sum_s(w_{s,11}-w_{s,10})
  \frac{r_{s,10}+r_{s,11}}{2}.
\]

Trong fixture:

\[
\mathrm{RateEffect}
=0{,}6(0{,}5\text{ pp})+0{,}4(1{,}0\text{ pp})
=\boxed{+0{,}7\text{ pp}}.
\]

\[
\mathrm{MixEffect}
=0{,}4(5{,}25\%)-0{,}4(10{,}5\%)
=\boxed{-2{,}1\text{ pp}}.
\]

\[
\boxed{(+0{,}7)+(-2{,}1)=-1{,}4\text{ pp}}.
\]

**Cách đọc:** theo quy tắc phân rã đối xứng được chọn, thay đổi rate trong nhóm góp **+0,7 pp**, thay đổi cơ cấu góp **−2,1 pp**, kết quả CVR tổng giảm **−1,4 pp**. Đây là **đóng góp đại số theo mô hình phân rã**, **không phải ước lượng tác động nhân quả của việc đổi mix**.

## 14. Hai phép phân rã cùng đúng nhưng không được trộn

| Phương pháp | Rate effect | Mix effect | Tổng | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| **Tuần tự: đổi rate tại mix T10, rồi đổi mix tại rate T11** | **+0,8 pp** | **−2,2 pp** | **−1,4 pp** | Nêu rõ mốc chuẩn hóa 40/60. |
| **Đối xứng Shapley** | **+0,7 pp** | **−2,1 pp** | **−1,4 pp** | Chia tương tác đều giữa hai thứ tự. |

Tránh slide này ghi “rate effect +0,8” còn slide kia ghi “mix effect −2,1” rồi cộng thành **−1,3 pp**: đó là **trộn phương pháp không hợp lệ**. Mỗi waterfall phải gắn **tên phương pháp, kỳ gốc, công thức và số kiểm tra tổng**.

Nếu phát hiện dữ liệu `UNKNOWN` hoặc một phân khúc mới không có ở kỳ trước, cần có chính sách về **tập nhóm so sánh, nhóm xuất hiện mới/biến mất, regularization và denominator**; không dùng trực tiếp công thức hai nhóm như thể tất cả phiên đã được phân loại.

## 15. Bối cảnh thời gian: dữ liệu đã đủ trưởng thành chưa?

Các giả định để so tháng 10 và tháng 11:

- Cả hai tháng đều **kết thúc** trước snapshot **10/12/2026 08:00+07**.
- `eligible_session`, `converted_session`, quy tắc attribution và product scope không đổi.
- Session time được quy đổi về `Asia/Ho_Chi_Minh` **trước** khi gắn `local_month`.
- Không tự đánh `converted=0` nếu đơn vẫn chờ xác nhận/còn trong conversion window.
- Không dùng số từ một nguồn as-of 10/12 để so với mẫu số từ as-of 01/12 mà không báo version.
- Mọi phiên đủ điều kiện chỉ có một `session_id`; user có thể có nhiều session nhưng không được nhân dòng bởi JOIN orders.

**Không so tháng 11 đủ 30 ngày với “tháng 12 đến hôm nay”** mà không điều chỉnh exposure/day-of-week và độ trưởng thành của chuyển đổi. Nếu cần so month-to-date, phải nêu **đến cùng số ngày/giờ và cùng thời gian chờ kết quả**.

## 16. Bảng 4 tuần tháng 11: nhìn động học của composition

Chia tháng 11 thành **4 khoảng thời gian rời nhau bao trùm đủ ngày 01–30/11**. Bảng dưới đây được tạo riêng để **cộng khớp hoàn toàn** 8.000 New sessions/440 New conversions và 2.000 Returning sessions/220 Returning conversions của tháng 11:

| Tuần tháng 11 | New sessions | New conversions | Returning sessions | Returning conversions | Tổng sessions | Tổng conversions | CVR tổng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **01–07** | **1.000** | **55** | **1.000** | **110** | **2.000** | **165** | **8,25%** |
| **08–14** | **2.000** | **110** | **500** | **55** | **2.500** | **165** | **6,60%** |
| **15–21** | **2.500** | **137** | **300** | **33** | **2.800** | **170** | **6,07%** |
| **22–30** | **2.500** | **138** | **200** | **22** | **2.700** | **160** | **5,93%** |
| **Tổng T11** | **8.000** | **440** | **2.000** | **220** | **10.000** | **660** | **6,60%** |

Ở tuần đầu, New chiếm **50% phiên**, CVR chung **8,25%**. Ở tuần cuối, New chiếm \(2500/2700\approx\boxed{92{,}59\%}\), CVR chung **5,93%**. Trong cùng các tuần, CVR New xấp xỉ **5,5%** và Returning **11%** (chỉ có sai khác làm tròn ở vài phiên), nên đường CVR tổng đi xuống chủ yếu cùng biến động **composition** trong dữ liệu minh họa.

Không cộng các **tỷ lệ tuần** để ra tỷ lệ tháng. Không lấy trung bình không trọng số bốn CVR tuần vì số sessions tuần lần lượt là 2.000, 2.500, 2.800, 2.700. **CVR tháng phải là \(660/10000=6,6\%\)**.

## 17. Khi vẽ đường thời gian, thêm ngữ cảnh mà không bịa nguyên nhân

Giả sử **một chiến dịch thu hút người dùng mới được lên lịch chạy ngày 08/11/2026**. Đây là **một giả thuyết tình huống**, chưa được xác minh bằng log chiến dịch, và bản thân lịch chạy không chứng minh chiến dịch tạo ra sự thay đổi mix. Cách đặt chú thích:

> “Giả định có mốc vận hành 08/11; cần đối chiếu log triển khai, nguồn traffic và tracking trước khi kết luận liên quan tới tỷ trọng New.”

**Không** đặt nhãn “Campaign 08/11 khiến CVR giảm” chỉ vì từ tuần 2 trở đi CVR chung thấp hơn. Cần tách các khả năng: tăng traffic New thật, định nghĩa phân khúc đổi, batch session bị lỗi, công cụ attribution khác, thay đổi sản phẩm, kỳ nghỉ/khuyến mại, ngày trong tuần, thị trường khác biệt hoặc hành vi tự chọn kênh.

Trong chart, nếu thiếu bằng chứng về sự kiện, có thể chỉ đánh dấu **“mốc cần kiểm tra”** chứ không gọi đó là nguyên nhân. Chú thích phải đủ ngắn để đọc và đủ chính xác để không tô hồng sự chắc chắn.

## 18. Độ dài kỳ và so sánh cùng exposure

Tháng 10 có **31 ngày**, tháng 11 có **30 ngày**. Trong fixture tổng sessions mỗi tháng đều 10.000 nên **CVR không bị thay đổi bởi đơn vị ngày**, nhưng số phiên/ngày khác:

\[
\overline S_{10}=10000/31\approx\boxed{322{,}58\text{ phiên/ngày}},
\quad
\overline S_{11}=10000/30\approx\boxed{333{,}33\text{ phiên/ngày}}.
\]

Việc CVR tổng giảm **không đồng nghĩa lượng traffic/ngày giảm**. Với KPI volume hoặc GMV, khi kỳ có số ngày khác nhau, nên báo cả **total** và **per-day** (nếu có ý nghĩa) và kiểm tra sự khác biệt thứ/ngày lễ.

Đừng tự động chuẩn hóa theo số ngày khi mục tiêu là **ngân sách/quota trọn tháng**; mỗi metric phục vụ câu hỏi khác nhau. Nêu rõ đang đánh giá **“sản lượng cả tháng”** hay **“hiệu suất trung bình theo ngày”**.

## 19. Chọn biểu đồ theo câu hỏi: không vẽ cùng một thông tin ba lần

| Câu hỏi | Biểu đồ thường phù hợp | Bẫy cần tránh |
| --- | --- | --- |
| **CVR tổng thay đổi bao nhiêu?** | Line/dot chart hai tháng, có giá trị, pp và mẫu số; có thể dùng KPI comparison. | Trục y cắt sát 6,6% làm biến động nhỏ trông như sụp đổ không giới hạn; hoặc dùng trục 0–100% làm biến động biến mất. |
| **New/Returning bên trong ra sao?** | Slope chart/line 2 series có nhãn từng giá trị. | Chỉ chọn nhóm tốt nhất, bỏ đi tổng hoặc nhóm nhỏ. |
| **Traffic mix đổi thế nào?** | 100% stacked bar theo hai tháng, hiển thị **4000/6000** và **8000/2000** song song tỷ trọng. | Pie chart một tháng khiến khó so biến động giữa kỳ. |
| **Bao nhiêu chuyển đổi thay đổi theo nhóm?** | Diverging bars **+240 New, −380 Returning**, tổng −140. | Pie chart tổng 100% khi có giá trị âm và dương. |
| **Rate effect vs mix effect?** | Waterfall đúng dấu, tổng từ 8,0% đến 6,6%, ghi rõ phân rã **Shapley**. | Dùng rate effect của phương pháp này, mix effect của phương pháp khác. |
| **Diễn biến trong tháng?** | Line CVR theo tuần kèm traffic share New và volume; annotation có bằng chứng. | Chỉ vẽ CVR tổng rồi gán mọi biến động cho một sự kiện. |
| **Nội dung tác động ở quy mô nào?** | Số chuyển đổi, pp, số phiên và ước lượng tài chính **tách biệt đơn vị**. | Vẽ VND và % trên trục kép dễ gây cảm giác liên hệ nhân quả. |

Nên coi **các biểu đồ là chuỗi lập luận**, không phải mỗi biểu đồ một thông điệp độc lập. Một hình minh họa trực quan:

~~~text
01. BỨC TRANH CHUNG              02. PHÂN KHÚC
CVR: 8,0% → 6,6%                New: 5,0 → 5,5%
800 → 660 chuyển đổi           Returning: 10,0 → 11,0%
          │                               │
          └──────────┬────────────────────┘
                     ▼
03. CƠ CẤU: New sessions 40% → 80%
                     │
04. PHÂN RÃ SHAPLEY: +0,7 pp RATE / −2,1 pp MIX
                     │
05. THEO TUẦN: kiểm tra sự dịch chuyển composition
                     │
06. KẾT LUẬN MÔ TẢ → giả thuyết → quyết định kiểm chứng
~~~

Nếu dashboard cho phép drill, giữ cùng **metric version, thời gian, sample eligibility và as-of** giữa các chart; khác scope phải có filter chip/legend riêng.

## 20. Quy mô tuyệt đối giúp đặt đúng mức độ ưu tiên

Một phân khúc có tỷ lệ thay đổi rất lớn nhưng chỉ vài phiên có thể ít ảnh hưởng tổng, còn một thay đổi nhỏ trong nhóm hàng triệu phiên có thể rất quan trọng. Với mỗi phát hiện cần báo tối thiểu:

- **Denominator:** bao nhiêu phiên/khách/đơn đã đủ điều kiện.
- **Numerator:** bao nhiêu sự kiện thành công/thất bại.
- **Baseline:** trước là bao nhiêu, ở cùng định nghĩa.
- **Absolute change:** đơn vị nghiệp vụ, ví dụ **−140 chuyển đổi**.
- **Relative change:** so với mức nào, ví dụ **−17,5% so với 800 chuyển đổi**.
- **Segment size:** nhóm New T11 **8.000 phiên**, Returning **2.000 phiên**.
- **Statistical uncertainty/coverage:** có thiếu nhãn hay thay đổi bản ghi chưa chốt không?
- **Economic proxy:** chỉ nếu hệ số lợi ích được kiểm chứng hoặc ghi rõ **giả định minh họa**.

Một tiêu đề “New CVR tăng 10%” có thể nghe ấn tượng, nhưng mức gốc là **5,0% lên 5,5%**, chỉ **+0,5 pp**. Một slide tốt ghi cả hai và đặt trong context tỷ trọng **40%→80%**.

## 21. Không chắc chắn: số đếm lớn chưa tự chứng minh nguyên nhân

Nếu **tạm giả định** mỗi phiên là một phép thử Bernoulli độc lập, tỷ lệ mẫu \(p\) có sai số chuẩn xấp xỉ:

\[
\mathrm{SE}(\hat p)=\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Với hai tập phiên độc lập theo giả định đơn giản, sai số chuẩn của chênh CVR:

\[
\mathrm{SE}(\hat p_{11}-\hat p_{10})
\approx\sqrt{\frac{0{,}08(0{,}92)}{10000}
           +\frac{0{,}066(0{,}934)}{10000}}
\approx0{,}00368.
\]

Khoảng minh họa **95% theo xấp xỉ chuẩn không điều chỉnh cluster** cho chênh −1,4 pp:

\[
-1{,}4\text{ pp}\ \pm 1{,}96(0{,}368\text{ pp})
\approx\boxed{[-2{,}12;\,-0{,}68]\text{ pp}}.
\]

**Không nên dùng khoảng này như CI chính thức của dữ liệu production** nếu một khách có nhiều phiên, thời gian phụ thuộc nhau, nguồn kênh chọn mẫu hoặc conversion window chưa trưởng thành. Có thể cần **cluster-robust SE theo user, block bootstrap theo ngày/tuần hoặc mô hình chuỗi thời gian**. Bên cạnh đó, hai tháng được quan sát chứ **không ngẫu nhiên phân công điều trị**, nên độ tin cậy thống kê của khác biệt **không chứng minh** điều gì gây ra khác biệt.

Các mức tăng **+0,5 pp New** và **+1,0 pp Returning** cũng cần khoảng bất định riêng trước khi gọi là “cải thiện bền vững”. Phân rã Shapley dựa trên **số quan sát** chỉ là phép tính trên các tỷ lệ đã đo, không tự cung cấp CI hoặc causal effect.

## 22. Bối cảnh thời gian và các sự kiện có thể gây nhiễu

Trước khi đưa một annotation “sự kiện A gây ra biến động B”, cần kiểm tra:

| Khả năng | Dữ liệu đối chiếu cần có | Mức kết luận trước khi kiểm |
| --- | --- | --- |
| **Thay đổi chiến dịch/kênh acquisition** | Log ngân sách, impression, click, campaign ID, first-touch/multi-touch rule. | **Giả thuyết** về thay đổi traffic mix. |
| **Tracking/ETL mới** | Version SDK, event counts, schema changes, watermark, QA gate. | Có thể là **measurement artifact**. |
| **Promo/giá/sản phẩm** | Lịch phát hành, ưu đãi theo nhóm, inventory, eligibility. | Chưa biết có ảnh hưởng rate không. |
| **Seasonality** | Cùng kỳ năm trước, weekday mix, lễ/đặc thù thị trường. | Hai tháng đơn lẻ không đủ tách seasonality. |
| **Chất lượng traffic** | Source/medium/device/region, bot filtering, matched attribution. | New vs Returning có thể che thay đổi cơ cấu nội nhóm. |
| **Incident/outage** | Incident timeline, latency/errors, customer complaints. | Cần khớp thời điểm/phạm vi và kiểm tra diễn biến. |
| **Late conversions** | Cohort maturity, event_time, recorded_at, conversion window. | Tháng gần nhất có thể bị **đánh giá thiếu**. |

**Tương quan thời gian không đủ làm bằng chứng nhân quả**. Nếu một chiến dịch bắt đầu ngày 08/11 và New share tăng từ tuần thứ hai, còn phải loại trừ campaign chạy cùng những thay đổi khác hoặc người dùng tự chọn kênh. Có thể cần **A/B test, geo holdout, difference-in-differences hoặc thiết kế bán thực nghiệm** nếu muốn kết luận tác động.

## 23. Dòng thời gian của một báo cáo có thể tái hiện

Đề xuất các mốc:

~~~text
01/10                  31/10 01/11               30/11 10/12 08:00+07
 |------ tháng 10 ------|  |------- tháng 11 ------|     │
                                                       snapshot freeze
                                                          │
                                               kiểm tra data quality/labels
                                                          │
                                                  story version v1
                                                          │
                                                người nhận ra quyết định
~~~

Ghi `observation_time`, `data_as_of`, `story_published_at`, `source_version` riêng. Nếu dữ liệu backfill sau **10/12** làm tăng completed conversions của tháng 11, phải lập **revision** và giải thích mức thay đổi; không thay số trong slide cũ rồi coi các giá trị lúc trước “chưa từng tồn tại”.

Một bài kể chuyện về **tháng 11** không nên ghi “từ đầu năm đến nay” nếu dataset chỉ có Oct/Nov. Mọi timeline chart phải khớp giới hạn được công bố, không vẽ thêm data points giả để đường trend mượt hơn.

## 24. Sự dịch chuyển composition có thể cần phân tích sâu hơn

New/Returning chỉ là một cách chia. Trong thực tế cần thử các chiều hợp lệ:

- **Nguồn traffic:** Paid/Organic/Referral, chiến dịch cụ thể có tagging ổn định không?
- **Thiết bị:** iOS/Android/Web, version app, tỷ lệ lỗi checkout.
- **Địa lý:** vùng/thị trường, currency/timezone, chính sách giao hàng.
- **Sản phẩm/gói:** danh mục, giá, availability; không trộn đơn có quyền mua khác nhau.
- **Khách hàng:** tuổi tài khoản, hành vi mua, cohort acquisition, frequency.
- **Thời gian:** weekday/weekend, ca giờ, trước/sau sự kiện, data maturity.

Nhưng **càng cắt nhiều nhóm càng dễ tìm khác biệt ngẫu nhiên**. Xây hierarchy dựa trên giả thuyết kinh doanh trước, dùng minimum sample/uncertainty, báo tất cả các nhóm quan trọng, tránh chỉ chọn **“nhóm xấu nhất”** sau khi xem dữ liệu rồi tuyên bố là nguyên nhân.

Nếu cần dashboard drill từ tổng → segment → channel → device, giữ **tập phiên đủ điều kiện và định nghĩa conversion** bất biến; khi thiếu group/unknown phải hiển thị rõ. Đừng dùng các phân khúc có thể **chồng nhau** trong phép tổng cộng tỷ trọng 100%.

## 25. Khi số liệu bị “lệch” vì định nghĩa mẫu số

Ví dụ lỗi thường gặp:

1. Tháng 10 dùng `COUNT(DISTINCT session_id)` nhưng tháng 11 dùng **số event page_view**.
2. Tháng 11 có tracker ghi nhận cả bot sessions còn tháng 10 đã lọc.
3. Một session có hai đơn, tử số đếm **2 order**, mẫu số đếm 1 session nhưng vẫn gọi “session conversion rate”.
4. Returning được xác định **sau tháng 11** nên lộ thông tin giao dịch tương lai vào nhãn tại phiên.
5. Mẫu số là phiên **eligible**, tử số gồm cả đơn không thuộc phiên eligible.
6. Dữ liệu tháng 11 chưa hết conversion window nên một số `pending` bị tạm ghi 0.
7. Timezone UTC đổi sang local_month sau khi đã GROUP BY, gây sai biên ngày.
8. Snapshot của numerator là 10/12 nhưng denominator chốt 01/12.
9. Join session-to-order làm **fanout**, nhân bản số phiên khi đếm rows.
10. Có segment `UNKNOWN` nhưng tỷ trọng New/Returning được tính trên **classified only**, rồi gọi là toàn population.

**Trước khi kể câu chuyện Simpson's paradox phải chứng minh đó không phải lỗi đo lường.** Kiểm tra một phiên duy nhất, nhất quán time window, trạng thái đủ điều kiện và đối soát **New + Returning = All** theo cùng metric.

## 26. Từ phân rã mô tả đến giả thuyết có thể kiểm định

Phát hiện mô tả:

> “Trong fixture, sự dịch chuyển trọng số về New có mức CVR thấp hơn đủ lớn để kéo CVR tổng xuống, dù tỷ lệ quan sát từng nhóm tăng.”

Các **giả thuyết** tiếp theo:

- Một kênh acquisition đưa nhiều **eligible sessions New** hơn nhưng có intent khác trước.
- Khách Returning có ít sessions hơn vì retention/frequency thay đổi hoặc cách định danh đổi.
- Có **thay đổi tracking** khiến một số phiên được gắn nhãn New thay vì Returning.
- Lịch sử đơn đầu tiên bị thiếu dẫn đến phân loại Returning sai.
- Kỳ mua lặp có seasonality hoặc một chương trình bán hàng đã kết thúc.

Để kiểm định, lập bảng **bằng chứng cần thu thập**, người sở hữu, cutoff và tiêu chuẩn chấp nhận. Không tự tuyên bố chính sách thay đổi campaign là khuyến nghị tối ưu nếu chưa biết chi phí acquisition, unit economics, chất lượng phiên, và liệu có thể tăng Returning traffic mà không ảnh hưởng rate.

## 27. Chuyển quy mô chuyển đổi thành con số kinh tế có điều kiện

Giả sử hoàn toàn **để minh họa**, một phiên chuyển đổi đem lại **40.000 VND đóng góp ròng biên**, không phụ thuộc phân khúc và không tính chi phí can thiệp bổ sung. Với **10.000 phiên mỗi tháng**:

\[
800(40000)=\boxed{32{,}0\text{ triệu VND}}
\quad\text{(mô hình giả định T10)}.
\]

\[
660(40000)=\boxed{26{,}4\text{ triệu VND}}
\quad\text{(mô hình giả định T11)}.
\]

\[
(660-800)(40000)=\boxed{-5{,}6\text{ triệu VND}}.
\]

Đây là **thay đổi giá trị đóng góp dự tính khi nhân số chuyển đổi quan sát với hệ số kinh tế giả định**, **không phải khoản tiền thực sự đã mất do một chiến dịch hoặc do UI lỗi**.

Nếu chuẩn hóa T11 theo mix T10, chênh **880−660=220** chuyển đổi ở tổng 10.000 phiên giả định có thể được quy thành \(220\times40000=\boxed{8{,}8\text{ triệu VND}}\) **chỉ như kịch bản toán học**. Không gọi đó là “cơ hội doanh thu chắc chắn thu hồi được” vì:

- Không thể điều khiển nhãn New/Returning như một nút điều chỉnh.
- CVR theo nhóm có thể đổi khi thay nguồn traffic/mix.
- Chi phí để thu hút/giữ chân, rủi ro, biên lợi nhuận theo khách chưa được đo.
- Thay đổi đơn hoàn tất có thể không phải **incremental causal lift** so với phương án đối chứng.

Trong báo cáo điều hành, tốt nhất đặt nhãn **“Illustrative contribution scenario — assumptions, not realized P&L”** ngay cạnh số tiền.

## 28. Lựa chọn câu chuyện theo đối tượng nhận

| Người nhận | Câu chuyện nên ưu tiên | Tránh |
| --- | --- | --- |
| **Ban lãnh đạo** | Một câu headline có đơn vị + quy mô, nguồn biến động mô tả, rủi ro chính, hành động có owner. | 20 biểu đồ và không có quyết định được đề xuất. |
| **Product** | CVR từng nhóm, funnel/technical errors, cách xác minh UX, giới hạn causal claim. | Kết luận checkout hỏng vì CVR tổng giảm. |
| **Growth/Marketing** | Mix acquisition, chất lượng các kênh, cohort maturity, CAC/biên lợi nhuận sau xác minh. | Kết luận đổi kênh đã gây thay đổi từ biểu đồ đơn. |
| **Finance** | Orders, đơn vị tiền, giá trị đóng góp thực đo vs giả định, budget và đối soát ledger. | Trộn model contribution với recognized revenue. |
| **Data Engineering** | Grain, bot filtering, session identity, late conversions, version/as-of, QA failures. | Chỉ gửi screenshot mà không có query/filter scope. |

Nội dung có thể **đổi thứ tự** theo vai trò, nhưng **không đổi sự thật, mẫu số hoặc mức chắc chắn**. Slide dành cho lãnh đạo có thể 1 phút đọc; phụ lục nên đủ nguồn và phép tính để người phân tích tái hiện.

## 29. Một storyline 5 trang có thể đưa vào cuộc họp

| Trang | Tiêu đề khuyến nghị | Bằng chứng cần hiện | Câu hỏi kết nối |
| --- | --- | --- | --- |
| **1. Kết quả** | “CVR tổng T11 giảm **1,4 pp**; số chuyển đổi giảm **140**” | T10 800/10.000 8%; T11 660/10.000 6,6%. | Điều gì trong tổng thể đã thay đổi? |
| **2. Phân khúc** | “CVR quan sát New và Returning **cùng tăng**” | New 5→5,5%; Returning 10→11%, kèm số phiên. | Vậy vì sao CVR tổng giảm? |
| **3. Cơ cấu** | “Tỷ trọng phiên New tăng **40%→80%**” | 100% stacked bar có counts 4k/6k → 8k/2k. | Mức đóng góp số học của composition là bao nhiêu? |
| **4. Phân rã & thời gian** | “Shapley: **+0,7 pp rate / −2,1 pp mix**; theo tuần New share tăng” | Waterfall đối soát −1,4; trend 4 tuần và source QA. | Điều gì đã gây ra thay đổi mix? |
| **5. Quyết định** | “Xác minh channel/identity/maturity trước khi đổi sản phẩm hoặc ngân sách” | Evidence gaps, owner, đề xuất audit/holdout. | Khi nào đủ căn cứ để can thiệp? |

**Tiêu đề slide là kết luận được dữ liệu hỗ trợ**, không phải mô tả “Biểu đồ 4”. Nếu mới chỉ có quan sát, dùng **“trùng với sự dịch chuyển cơ cấu”**, không dùng “do chiến dịch 08/11” khi chưa kiểm định.

## 30. Mẫu executive summary 6 câu, có giới hạn

> “Trong kỳ giả định tháng 11/2026, CVR phiên của dịch vụ S giảm từ **8,0% (800/10.000)** xuống **6,6% (660/10.000)**, tương đương **−1,4 điểm phần trăm** hay **−140 chuyển đổi**, tại snapshot **10/12 08:00+07**. Tuy nhiên CVR quan sát trong từng nhóm đều tăng: **New 5,0%→5,5%**, **Returning 10,0%→11,0%**. Đồng thời tỷ trọng phiên New tăng từ **40% lên 80%**, khiến tỷ lệ tổng thay đổi theo cơ cấu; phân rã đối xứng cho **+0,7 pp từ thay đổi rate trong nhóm**, **−2,1 pp từ mix**, đối soát **−1,4 pp**. Bảng bốn tuần cho thấy tỷ trọng New tăng dần cùng CVR chung giảm, nhưng **không xác định nguyên nhân** của biến động. Đề nghị Data kiểm tra session eligibility/segment history/as-of, Growth kiểm tra source/campaign mix, Product kiểm tra funnel theo nhóm và thực hiện đánh giá có đối chứng trước khi thay đổi lớn. Mọi quy đổi sang tiền, nếu dùng, phải ghi rõ hệ số contribution giả định và không gọi là lợi nhuận mất do nguyên nhân đã chứng minh.”

Đây là **mẫu cách kể chuyện từ số liệu**, không phải báo cáo một sự kiện xảy ra thực tế. Một bản phát hành thật cần link metric dictionary, filter context, phương pháp phân rã và owner.

## 31. Hợp đồng bảng dữ liệu và lịch sử để tái hiện kết quả

Các lớp gợi ý:

| Lớp | Grain và trường cần có | Lưu ý |
| --- | --- | --- |
| `session_events` | Một `session_id` cùng `session_start_at`, `user_id` hợp lệ, source/region, ingestion watermark. | Không `COUNT(*)` sau JOIN many-to-many; chống bot/duplicate. |
| `eligible_session_snapshot` | Một dòng/eligible `session_id`, `customer_status_at_session`, `converted`, `month`, `week`, `snapshot_id`, `quality_status`. | Đây là **fact chính** của phân tích. |
| `completed_orders` | Một dòng/`order_id`, `session_id`, `completed_at`, `recorded_at`, `status`, lịch sử trước kỳ. | Dùng để gắn segment trước phiên và conversion sau phiên; kiểm cap 1/session. |
| `marketing_events` | Event/campaign ID, event time, rollout scope, version, source evidence. | Dùng để **annotate**, không tự kết luận causal effect. |
| `story_snapshots` | `story_id`, `data_as_of`, `metric_version`, filters, decomposition_method, outputs. | Giữ số đã công bố và revisions. |

Tiêu chuẩn cơ bản: `session_id` **unique**, tháng và tuần **từ timezone nghiệp vụ**, `converted` chỉ trong \(\{0,1\}\) khi đủ maturity, `customer_status_at_session` **New/Returning** đủ coverage, source version cố định giữa hai tháng.

## 32. SQL: tạo bảng theo tháng và phân khúc từ fact đúng grain

Ví dụ **PostgreSQL**, giả định bảng `eligible_session_snapshot` đã chuẩn hóa **một record/session** gồm `service_id`, `snapshot_id`, `session_start_utc`, `customer_status_at_session` (`New`/`Returning`), `converted` kiểu Boolean và `quality_status`. Trong production phải kiểm quyền dữ liệu và tính đầy đủ trước khi chạy tổng hợp.

~~~sql
-- PostgreSQL: an toan hon voi timestamp nửa mở và timezone.
WITH scoped AS (
    SELECT
        s.session_id,
        DATE_TRUNC(
            'month',
            s.session_start_utc AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS local_month,
        s.customer_status_at_session AS segment,
        s.converted
    FROM eligible_session_snapshot s
    WHERE s.service_id = 'S'
      AND s.snapshot_id = 'sessions_asof_20261210_0800'
      AND s.quality_status = 'PASS'
      AND s.session_start_utc >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND s.session_start_utc <
          TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND s.customer_status_at_session IN ('New', 'Returning')
)
SELECT
    local_month, segment,
    COUNT(DISTINCT session_id) AS eligible_sessions,
    COUNT(DISTINCT session_id) FILTER (WHERE converted)
        AS converted_sessions,
    COUNT(DISTINCT session_id) FILTER (WHERE converted)::numeric
        / NULLIF(COUNT(DISTINCT session_id), 0) AS cvr
FROM scoped
GROUP BY local_month, segment
ORDER BY local_month, segment;
~~~

Kỳ vọng bốn hàng:

- 2026-10-01 **New 4.000/200/5%**, **Returning 6.000/600/10%**.
- 2026-11-01 **New 8.000/440/5,5%**, **Returning 2.000/220/11%**.

Query trên **có điều kiện** đúng khi đã xác minh **toàn bộ phiên eligible đều có nhãn và converted đã chốt**; nếu bỏ qua những phiên `UNKNOWN` ở `WHERE`, nó có thể làm tỷ lệ sai lệch và không thể được gọi “CVR của mọi phiên”. Phải có **QA coverage và completeness gate** riêng, không coi `WHERE quality_status='PASS'` là bằng chứng cả population đã được ingest.

## 33. SQL: mức tổng phải cộng tử số/mẫu số, không AVG tỷ lệ

Giả sử view `monthly_segment_story` được tạo từ câu SQL ở mục 32:

~~~sql
-- monthly_segment_story:
-- local_month, segment, eligible_sessions, converted_sessions, cvr.
SELECT
    local_month,
    SUM(eligible_sessions) AS total_sessions,
    SUM(converted_sessions) AS total_conversions,
    SUM(converted_sessions)::numeric
        / NULLIF(SUM(eligible_sessions), 0) AS total_cvr,
    SUM(eligible_sessions) FILTER (WHERE segment = 'New')::numeric
        / NULLIF(SUM(eligible_sessions), 0) AS new_session_share
FROM monthly_segment_story
WHERE local_month IN (DATE '2026-10-01', DATE '2026-11-01')
GROUP BY local_month
ORDER BY local_month;
~~~

Kỳ vọng:

| Month | Total sessions | Total converted | Overall CVR | New session share |
| --- | ---: | ---: | ---: | ---: |
| **2026-10** | **10.000** | **800** | **8,0%** | **40%** |
| **2026-11** | **10.000** | **660** | **6,6%** | **80%** |

**Không dùng** `AVG(cvr)` hay `SUM(cvr)` để tính tổng. Nếu session groups không độc lập, phân khúc chồng lấn hoặc chưa biết nhãn, **SUM session counts** sẽ không bằng full eligible sessions; phải giải quyết trước khi báo. Nếu có dữ liệu không hoàn tất conversion window, báo `PENDING`/incomplete chứ không tự ép 0.

## 34. SQL: gắn nhãn New/Returning theo lịch sử trước phiên

Ví dụ logic để tránh “lọc riêng tháng 11 rồi ai cũng New”: cần xét **first completed order trước phiên**, trên lịch sử đã cho phép và định danh ổn định.

~~~sql
-- Illustrative SQL only. Full history must exist BEFORE Oct 2026.
WITH first_completed AS (
    SELECT
        o.user_id, MIN(o.completed_at) AS first_completed_at
    FROM completed_orders o
    WHERE o.service_id = 'S'
      AND o.status = 'COMPLETED'
      AND o.recorded_at <=
          TIMESTAMPTZ '2026-12-10 08:00:00+07'
    GROUP BY o.user_id
),
classified AS (
    SELECT
        s.session_id, s.user_id, s.session_start_utc,
        CASE WHEN f.first_completed_at < s.session_start_utc
             THEN 'Returning'
             ELSE 'New'
        END AS customer_status_at_session
    FROM eligible_sessions s
    LEFT JOIN first_completed f
        ON f.user_id = s.user_id
    WHERE s.service_id = 'S'
      AND s.session_start_utc >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND s.session_start_utc <
          TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND s.user_id IS NOT NULL
)
SELECT customer_status_at_session, COUNT(*) AS n_sessions
FROM classified
GROUP BY customer_status_at_session;
~~~

**Giới hạn của minh họa:** `first_completed_at` phải dùng dữ liệu **thực sự có thể biết tại thời điểm phân loại**, tránh gộp định danh hồi tố hoặc bản ghi giao dịch chưa hiện hữu làm thay đổi cohort cũ mà không có revision. Nếu đơn đã được hoàn tất trong quá khứ nhưng `recorded_at` muộn hơn thời điểm phiên, phải làm rõ mục tiêu là **trạng thái hành vi thực** hay **trạng thái có thể biết lúc ra quyết định**. Nếu `user_id` NULL không nên tự mặc định New; cần luồng `Unknown`. Đối với hệ thống có login nhiều thiết bị, identity stitching và eligibility phải có version.

## 35. SQL: kiểm tra nguồn, coverage và không nhân dòng trước khi viết slide

Một truy vấn metric vẫn có thể trả số sai nếu dữ liệu đến chậm hoặc `session_id` lặp. Ví dụ PostgreSQL kiểm tra toàn bộ population trong cùng snapshot:

~~~sql
WITH scoped AS (
    SELECT
        s.session_id, s.customer_status_at_session AS segment,
        s.converted, s.quality_status,
        s.session_start_utc
    FROM eligible_session_snapshot s
    WHERE s.service_id = 'S'
      AND s.snapshot_id = 'sessions_asof_20261210_0800'
      AND s.session_start_utc >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND s.session_start_utc <
          TIMESTAMPTZ '2026-12-01 00:00:00+07'
),
by_month AS (
    SELECT
        DATE_TRUNC(
            'month',
            session_start_utc AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS local_month,
        COUNT(*) AS n_rows,
        COUNT(DISTINCT session_id) AS n_distinct_sessions,
        COUNT(*) FILTER (WHERE converted IS NULL)
            AS n_conversions_unknown,
        COUNT(*) FILTER (
            WHERE segment NOT IN ('New','Returning')
               OR segment IS NULL
        ) AS n_unclassified,
        COUNT(*) FILTER (
            WHERE quality_status <> 'PASS'
               OR quality_status IS NULL
        ) AS n_quality_not_pass,
        COUNT(*) FILTER (WHERE converted IS TRUE)
            AS converted_rows
    FROM scoped
    GROUP BY 1
)
SELECT *
FROM by_month
ORDER BY local_month;
~~~

Với fixture **kỳ vọng cho mỗi tháng**: `n_rows=10000`, `n_distinct_sessions=10000`, `n_conversions_unknown=0`, `n_unclassified=0`, `n_quality_not_pass=0`; `converted_rows=800` tháng 10, `660` tháng 11. Cần có kiểm tra **session eligibility và source completeness ở upstream**, không chỉ count trên bảng chưa biết đã nạp đủ chưa. Nếu 20.000 phiên là dự đoán của hệ thống khác nhưng chưa đối soát, đừng dùng các con số mong đợi để **ép query** thành kết quả.

Khi QA fail, trình bày `QUALITY_HOLD`/`INCOMPLETE` và nguyên nhân, **không** chọn bỏ qua các hàng khó rồi vẫn gọi là “CVR toàn bộ phiên”. `COUNT(DISTINCT session_id)` có thể giảm ảnh hưởng duplicate tới mẫu số, nhưng **không làm hết vấn đề fanout** nếu conversion/segment trên các bản duplicate mâu thuẫn.

## 36. Python: dựng bảng tháng và kiểm tra tổng thể

Các khối Python sau dùng **pandas và NumPy**; chúng được viết để **chạy theo thứ tự trong cùng notebook** nếu đã cài thư viện. Đây là **mã minh họa, chưa thực thi trong quy trình biên soạn bài**. Các số đầu vào được khai báo trong bài, không tải dữ liệu của khách hàng thật.

~~~python
import numpy as np
import pandas as pd

DATA_AS_OF = pd.Timestamp("2026-12-10T08:00:00+07:00")
data = [
    ("2026-10", "New",       4000, 200),
    ("2026-10", "Returning", 6000, 600),
    ("2026-11", "New",       8000, 440),
    ("2026-11", "Returning", 2000, 220),
]
monthly = pd.DataFrame(
    data, columns=["month", "segment", "sessions", "conversions"]
)
monthly["cvr"] = monthly["conversions"] / monthly["sessions"]

# Một hàng duy nhất cho mỗi month × segment.
assert not monthly.duplicated(["month", "segment"]).any()
assert (monthly["sessions"] > 0).all()
assert (monthly["conversions"] >= 0).all()
assert (monthly["conversions"] <= monthly["sessions"]).all()
assert set(monthly["segment"]) == {"New", "Returning"}

total = monthly.groupby("month", as_index=True).agg(
    sessions=("sessions", "sum"),
    conversions=("conversions", "sum"),
)
total["cvr"] = total["conversions"] / total["sessions"]

assert total.loc["2026-10", "sessions"] == 10000
assert total.loc["2026-10", "conversions"] == 800
assert total.loc["2026-11", "sessions"] == 10000
assert total.loc["2026-11", "conversions"] == 660
assert np.isclose(total.loc["2026-10", "cvr"], 0.08)
assert np.isclose(total.loc["2026-11", "cvr"], 0.066)

absolute_delta = int(
    total.loc["2026-11", "conversions"]
    - total.loc["2026-10", "conversions"]
)
pp_delta = 100 * (
    total.loc["2026-11", "cvr"] - total.loc["2026-10", "cvr"]
)
relative_delta = (
    total.loc["2026-11", "cvr"] / total.loc["2026-10", "cvr"] - 1
)
assert absolute_delta == -140
assert np.isclose(pp_delta, -1.4)
assert np.isclose(relative_delta, -0.175)
~~~

`pp_delta=-1.4` được lưu ở **đơn vị điểm phần trăm**, còn `relative_delta=-0.175` là **tỷ lệ tương đối**; nếu in `"−17.5%"` thì nhân 100 khi format. Không dùng format “0,014%” cho thay đổi 0,014 điểm tỷ lệ khi ý định là **1,4 pp**.

## 37. Python: kiểm tra mix, standardization và hai phép phân rã

~~~python
# Pivot ở month × segment từ chính bảng đầu vào.
sessions = monthly.pivot(
    index="month", columns="segment", values="sessions"
).sort_index()
conversions = monthly.pivot(
    index="month", columns="segment", values="conversions"
).sort_index()
rates = conversions / sessions
weights = sessions.div(sessions.sum(axis=1), axis=0)

w0 = weights.loc["2026-10"]
w1 = weights.loc["2026-11"]
r0 = rates.loc["2026-10"]
r1 = rates.loc["2026-11"]
overall0 = float((w0 * r0).sum())
overall1 = float((w1 * r1).sum())
observed_delta = overall1 - overall0

assert np.isclose(w0["New"], 0.4)
assert np.isclose(w1["New"], 0.8)
assert np.isclose(r0["New"], 0.05)
assert np.isclose(r1["New"], 0.055)
assert np.isclose(r0["Returning"], 0.10)
assert np.isclose(r1["Returning"], 0.11)
assert np.isclose(observed_delta, -0.014)

nov_at_oct_mix = float((w0 * r1).sum())
sequential_rate = float((w0 * (r1 - r0)).sum())
sequential_mix = float(((w1 - w0) * r1).sum())
assert np.isclose(nov_at_oct_mix, 0.088)
assert np.isclose(sequential_rate, 0.008)
assert np.isclose(sequential_mix, -0.022)
assert np.isclose(
    sequential_rate + sequential_mix, observed_delta
)

# Symmetric Shapley-style 2-period decomposition.
shapley_rate = float(
    (((w0 + w1) / 2) * (r1 - r0)).sum()
)
shapley_mix = float(
    ((w1 - w0) * ((r0 + r1) / 2)).sum()
)
assert np.isclose(shapley_rate, 0.007)
assert np.isclose(shapley_mix, -0.021)
assert np.isclose(shapley_rate + shapley_mix, observed_delta)

segment_counts_delta = (
    conversions.loc["2026-11"] - conversions.loc["2026-10"]
)
assert segment_counts_delta.to_dict() == {
    "New": 240, "Returning": -380
}
assert int(segment_counts_delta.sum()) == -140

print("Standardized Nov at Oct mix:", nov_at_oct_mix)
print("Sequential effects:", sequential_rate, sequential_mix)
print("Symmetric effects:", shapley_rate, shapley_mix)
~~~

**Không cộng chéo phương pháp:** `sequential_rate + shapley_mix = +0,8 −2,1 = −1,3 pp` sẽ không đối soát observed delta. Các phân rã mô tả dựa trên nhóm có nhãn rõ, và **không thể tách toàn bộ nhân quả bằng phép cộng này**. Nếu thêm nhiều phân khúc hoặc rate không xác định vì một nhóm chưa xuất hiện ở kỳ trước, cần xử lý chính sách chuẩn hóa trước khi tính.

## 38. Python: dựng bốn tuần và kiểm tra consistency theo thời gian

~~~python
weekly = pd.DataFrame([
    ("01–07", 1000, 55, 1000, 110),
    ("08–14", 2000, 110, 500, 55),
    ("15–21", 2500, 137, 300, 33),
    ("22–30", 2500, 138, 200, 22),
], columns=[
    "week_nov", "new_sessions", "new_conversions",
    "returning_sessions", "returning_conversions"
])
weekly["total_sessions"] = (
    weekly["new_sessions"] + weekly["returning_sessions"]
)
weekly["total_conversions"] = (
    weekly["new_conversions"] + weekly["returning_conversions"]
)
weekly["overall_cvr"] = (
    weekly["total_conversions"] / weekly["total_sessions"]
)
weekly["new_share"] = (
    weekly["new_sessions"] / weekly["total_sessions"]
)
weekly["new_cvr"] = (
    weekly["new_conversions"] / weekly["new_sessions"]
)
weekly["returning_cvr"] = (
    weekly["returning_conversions"] / weekly["returning_sessions"]
)

assert int(weekly["new_sessions"].sum()) == 8000
assert int(weekly["new_conversions"].sum()) == 440
assert int(weekly["returning_sessions"].sum()) == 2000
assert int(weekly["returning_conversions"].sum()) == 220
assert int(weekly["total_sessions"].sum()) == 10000
assert int(weekly["total_conversions"].sum()) == 660
assert np.isclose(
    weekly.loc[0, "overall_cvr"], 165 / 2000
)
assert np.isclose(
    weekly.loc[3, "overall_cvr"], 160 / 2700
)
assert np.isclose(weekly.loc[3, "new_share"], 2500 / 2700)

# Monthly CVR is ratio of sums, NOT mean of weekly ratios.
weighted_monthly = (
    weekly["total_conversions"].sum() /
    weekly["total_sessions"].sum()
)
assert np.isclose(weighted_monthly, 0.066)
assert not np.isclose(weekly["overall_cvr"].mean(), 0.066)
print(weekly[[
    "week_nov", "new_share", "new_cvr",
    "returning_cvr", "overall_cvr"
]])
~~~

**Trên bốn tuần** có tỷ trọng New tăng dần, nhưng đây vẫn là quan sát cùng một tháng, **không chứng minh** tồn tại một xu hướng lâu dài. Khi trình bày, có thể vẽ chart theo ngày thực tế và tô bóng `week_nov`, tránh đặt 4 điểm cách đều nếu các khoảng chứa 7/7/7/9 ngày mà người xem tưởng cùng số ngày.

## 39. Python: ước lượng bất định và kịch bản giá trị có điều kiện

~~~python
oct_rate = float(total.loc["2026-10", "cvr"])
nov_rate = float(total.loc["2026-11", "cvr"])
oct_n = int(total.loc["2026-10", "sessions"])
nov_n = int(total.loc["2026-11", "sessions"])

# Teaching-only iid Bernoulli approximation; NOT cluster-adjusted.
se_diff = np.sqrt(
    oct_rate * (1 - oct_rate) / oct_n
    + nov_rate * (1 - nov_rate) / nov_n
)
ci95 = (
    (nov_rate - oct_rate) - 1.96 * se_diff,
    (nov_rate - oct_rate) + 1.96 * se_diff
)
assert np.isclose(se_diff, 0.0036775535346205363)
assert np.isclose(ci95[0], -0.02120800492785625)
assert np.isclose(ci95[1], -0.006791995072143748)

ASSUMED_CONTRIBUTION_VND_PER_CONVERSION = 40_000
oct_contribution = 800 * ASSUMED_CONTRIBUTION_VND_PER_CONVERSION
nov_contribution = 660 * ASSUMED_CONTRIBUTION_VND_PER_CONVERSION
delta_contribution = nov_contribution - oct_contribution
standardized_nov_conversions = 10000 * nov_at_oct_mix
illustrative_opportunity = (
    standardized_nov_conversions - 660
) * ASSUMED_CONTRIBUTION_VND_PER_CONVERSION

assert oct_contribution == 32_000_000
assert nov_contribution == 26_400_000
assert delta_contribution == -5_600_000
assert np.isclose(standardized_nov_conversions, 880)
assert np.isclose(illustrative_opportunity, 8_800_000)

print("Approx iid CI for Nov-Oct CVR:", ci95)
print("Illustrative change in contribution (VND):",
      delta_contribution)
print("Mix-standardization scenario (VND):",
      illustrative_opportunity)
~~~

**Hai cảnh báo:** (1) CI xấp xỉ trên chưa điều chỉnh vì nhiều phiên thuộc cùng user và có thể bị phụ thuộc thời gian; dùng phương pháp thống kê đúng thiết kế trước khi công bố. (2) Giá trị tiền chỉ là **phép nhân hệ số giả định 40.000 VND/phiên chuyển đổi**, **không phải khoản thiệt hại do một nguyên nhân đã đo hoặc doanh thu đã ghi sổ**.

## 40. Checklist QA trước khi kể một câu chuyện số liệu

| Nhóm kiểm tra | Câu hỏi nghiệm thu |
| --- | --- |
| **Business question** | Người nhận sẽ quyết định điều gì? KPI có gắn với hành động không? |
| **Population & grain** | `session_id` một dòng, các phiên đủ điều kiện được phân loại đầy đủ? |
| **Numerator/denominator** | Conversion cùng eligibility, window, attribution và status? |
| **Unit & scale** | Nêu số tuyệt đối, %, pp, ngày, đơn vị tiền, mẫu số? |
| **Time & maturity** | Timezone, tháng đầy đủ, event time/as-of/late events đã đối soát? |
| **Segmentation** | New/Returning tính tại thời điểm phiên từ lịch sử đủ, unknown rõ? |
| **Reconciliation** | Oct 4k+6k=10k, 200+600=800; Nov 8k+2k=10k, 440+220=660? |
| **Within rates** | New 5,0→5,5%; Returning 10,0→11,0%, không nhầm với tổng? |
| **Mix weights** | 40/60→80/20, tỷ lệ cộng đủ 100%, nhóm loại trừ nhau? |
| **Decomposition** | Nêu tuần tự hay Shapley, kiểm \(rate+mix=-1,4\) pp? |
| **Temporal checks** | 4 tuần cộng đúng 10k/660, không AVG tỷ lệ; annotations có nguồn? |
| **Uncertainty** | Có repeated users/cluster, cỡ mẫu nhóm, CI/selection limits? |
| **Causal claims** | Phân biệt observation, algebraic explanation và tác động can thiệp? |
| **Financial context** | Giá trị giả định/actual, margin, cost, không gọi số quy đổi là P&L? |
| **Visual quality** | Trục, nhãn, màu, small multiples, mẫu số và nguồn đúng? |
| **Security/privacy** | Không tiết lộ dữ liệu có định danh; suppress nhóm nhỏ? |
| **Decision handoff** | Owner, hypothesis test, deadline, trigger theo dõi và revision? |

**Một bài kể chuyện fail QA phải sửa nguồn hoặc câu kết luận trước khi phát hành**. Việc chọn biểu đồ đẹp hơn không khắc phục sai đơn vị, thiếu phiên hoặc leakage.

## 41. Những sai lầm thường gặp

1. **Nói “CVR giảm 1,4%”** trong khi thực ra giảm **1,4 điểm phần trăm**.
2. **Chỉ nêu −17,5%** mà không nói baseline 8,0%, 10.000 phiên và −140 chuyển đổi.
3. **Kết luận trải nghiệm giảm** chỉ vì CVR chung giảm, không xem phân khúc.
4. **Kết luận sản phẩm chắc chắn cải thiện** vì rate trong nhóm tăng, bỏ qua statistical uncertainty.
5. **AVG 5,5% và 11% thành 8,25%** dù tháng 11 mix là 80/20.
6. **Cộng phần trăm của từng nhóm** thành tỷ lệ tổng.
7. **Dùng tỷ trọng số khách** làm trọng số cho **CVR theo phiên**.
8. **Gọi New sessions là unique new users**, dù một khách có thể có nhiều phiên trước lần mua đầu.
9. **Dùng Returning label sau tháng 11** để phân loại lịch sử lúc bắt đầu phiên.
10. **Chỉ ra +240 New nhưng bỏ −380 Returning**, làm người xem tưởng chuyển đổi tăng.
11. **Lấy −380/−140 rồi vẽ pie chart >100%** cho các đóng góp có dấu.
12. **Trộn rate +0,8 (tuần tự) với mix −2,1 (Shapley)**, tạo −1,3 pp sai.
13. **Gọi mix effect −2,1 pp là causal effect của marketing**, chưa chứng minh.
14. **Coi 8,8% chuẩn hóa như dự báo có thể triển khai**, giả sử đổi mix mà rates không đổi.
15. **Nhân chênh 220 với tiền rồi tuyên bố có thể thu hồi ngay**, không tính chi phí/hành vi.
16. **Nói doanh thu thực giảm 5,6 triệu** dù đó chỉ là giả định 40k/conversion.
17. **Dùng kỳ 30 ngày so với kỳ chưa đủ ngày** hoặc chưa trưởng thành.
18. **Tính tháng theo UTC rồi sau đó đổi sang giờ Việt Nam**, làm sai kỳ biên.
19. **AVG CVR 4 tuần** dù traffic tuần khác nhau, thay vì 660/10000.
20. **Ghi “campaign 08/11 gây ra giảm CVR”** chỉ vì annotation nằm trước biến động.
21. **Gắn nhãn tracking outage là thay đổi hành vi**, không kiểm source/data quality.
22. **Gán `converted=0` cho đơn còn pending**, làm tháng mới có CVR thấp giả.
23. **Join session và order sinh nhiều rows/session**, làm counts sai.
24. **Ẩn nhóm UNKNOWN**, khiến tổng New+Returning thấp hơn toàn bộ eligible traffic.
25. **Chọn chỉ phân khúc có biến động đẹp** sau khi xem mọi subgroup, bỏ multiple testing.
26. **Tự xem iid CI là chắc chắn**, bỏ phụ thuộc cùng user/chuỗi thời gian.
27. **Dùng màu đỏ/xanh mà thiếu nhãn**, người xem không phân biệt rate với mix.
28. **Chỉ có slide nhiều biểu đồ không có luận điểm**, không chỉ rõ hành động.
29. **Lấy effect algebraic làm khuyến nghị dừng chiến dịch**, không có kiểm chứng nguồn/chi phí.
30. **Sửa snapshot sau khi báo cáo mà không có revision**, kết quả không tái lập.
31. **Phát biểu “đã chứng minh nguyên nhân”** dù chỉ quan sát hai tháng không có đối chứng.
32. **Bỏ privacy/security**, xuất danh sách phiên hoặc user IDs ngoài phạm vi được phép.

## 42. Bài tập vận dụng

**Bài 1–17** dùng một fixture duy nhất của dịch vụ S: hai tháng đã hoàn tất **10/2026 và 11/2026**, snapshot **10/12/2026 08:00+07**, múi giờ Việt Nam, một eligible session/record, tối đa một converted completed order/session. Tháng 10: **New 4.000 phiên, 200 chuyển đổi; Returning 6.000 phiên, 600 chuyển đổi**. Tháng 11: **New 8.000/440; Returning 2.000/220**. Bốn tuần tháng 11: **01–07 (1000/55 New, 1000/110 Returning)**; **08–14 (2000/110, 500/55)**; **15–21 (2500/137, 300/33)**; **22–30 (2500/138, 200/22)**. Phân khúc tại thời điểm **bắt đầu phiên**; các nhóm được giả định loại trừ nhau, đủ coverage. Nếu cần quy đổi tiền, chỉ dùng giả định **40.000 VND đóng góp/phiên chuyển đổi**, không coi là thực đo. **Bài 18–20** là tình huống/chương trình ra quyết định độc lập, không cộng dữ liệu vào fixture. Ghi đúng đơn vị, mẫu số, phương pháp phân rã và giới hạn.

1. Viết một câu headline mô tả thay đổi CVR tổng T10→T11 mà không quy nguyên nhân.
2. Tính CVR chung của từng tháng và số chuyển đổi tương ứng.
3. Tính thay đổi tuyệt đối số chuyển đổi, thay đổi CVR theo điểm phần trăm và thay đổi tương đối (%).
4. Tính CVR New/Returning từng tháng, chênh pp và thay đổi tương đối theo từng nhóm.
5. Tính tỷ trọng phiên New/Returning T10 và T11. Vì sao không dùng tỷ trọng số khách duy nhất?
6. Tính CVR chung T11 từ \(w_Nr_N+w_Rr_R\). Vì sao không được lấy trung bình 5,5% và 11%?
7. Tính số chuyển đổi thay đổi của từng nhóm và kiểm tra tổng bằng −140.
8. Chuẩn hóa CVR T11 theo mix T10, quy thành số chuyển đổi trên 10.000 phiên và so với actual T11.
9. Dùng cách phân rã **tuần tự** (rate tại mix T10, mix tại rate T11) để tính hai hiệu ứng và đối soát.
10. Dùng cách **Shapley đối xứng** để tính rate/mix effects và đối soát. Tại sao hai cặp số khác cách tuần tự?
11. Tính New share tuần đầu và tuần cuối tháng 11, CVR chung mỗi tuần.
12. Đối soát bốn tuần về total New/Returning sessions/conversions và CVR cả tháng. Có được AVG CVR tuần không?
13. Tính số phiên trung bình/ngày của tháng 10 (31 ngày) và tháng 11 (30 ngày); điều này có ý nghĩa gì?
14. Với giả định 40.000 VND/chuyển đổi, tính giá trị đóng góp minh họa hai tháng và chênh. Có thể nói “thiệt hại do UX” không?
15. Từ kết quả chuẩn hóa T11 tại mix T10, tính chênh chuyển đổi và mức quy đổi giả định. Vì sao đó không phải lợi ích chắc chắn đạt được nếu thay mix?
16. Giả định iid Bernoulli (chỉ để học), tính sai số chuẩn chênh CVR và khoảng 95% xấp xỉ; nêu hai lý do không nên dùng nguyên xi trong production.
17. Liệt kê ít nhất ba nguồn sai lệch tracking/data và hai kiểm tra grain/maturity trước khi công bố kết luận Simpson.
18. **Tình huống độc lập:** Có log “chiến dịch bắt đầu 08/11” và CVR chung giảm sau đó. Soạn một câu annotation có trách nhiệm và đề xuất thiết kế kiểm chứng causal effect nếu thực sự cần.
19. **Tình huống độc lập:** Một biểu đồ cho CVR New theo session, biểu đồ khác cho tỷ trọng New theo unique users, và báo cáo kết luận “mix giải thích −2,1 pp”. Chỉ ra lỗi đơn vị và cách sửa.
20. Viết memo **5–7 câu** cho lãnh đạo: quy mô thay đổi, các phân khúc, thay đổi mix, phương pháp phân rã, diễn biến theo tuần, giới hạn nguyên nhân và hai hành động kiểm chứng.

### Tự đối chiếu

1. Ví dụ: “CVR phiên tháng 11 của dịch vụ S **giảm 8,0%→6,6% (−1,4 pp)** trên **10.000 phiên mỗi tháng**, tương ứng **−140 chuyển đổi**; cần xem phân khúc và bối cảnh trước khi quy nguyên nhân.” Không dùng chữ “do sản phẩm” khi chưa chứng minh.
2. T10 \((200+600)/(4000+6000)=800/10000=\boxed{8,0\%}\), **800 chuyển đổi**. T11 \((440+220)/(8000+2000)=660/10000=\boxed{6,6\%}\), **660 chuyển đổi**.
3. Chuyển đổi \(660-800=\boxed{-140}\). CVR \(6,6-8,0=\boxed{-1,4\text{ điểm pp}}\). Tương đối \((6,6-8,0)/8,0=\boxed{-17,5\%}\). Không gọi −1,4 pp là −1,4% tương đối.
4. New \(200/4000=5,0\%\) → \(440/8000=5,5\%\): **+0,5 pp**, +10% tương đối. Returning \(600/6000=10,0\%\) → \(220/2000=11,0\%\): **+1,0 pp**, +10% tương đối. Đây là thay đổi tỷ lệ **quan sát**, chưa chứng minh bền vững/nhân quả.
5. T10 New \(4000/10000=\boxed{40\%}\), Returning **60%**; T11 New \(8000/10000=\boxed{80\%}\), Returning **20%**. Vì KPI cần giải thích là **CVR theo phiên**, trọng số phải là **số phiên**, không phải số người.
6. T11 \(0,8(0,055)+0,2(0,11)=0,044+0,022=\boxed{0,066=6,6\%}\). Trung bình đơn giản 8,25% áp trọng số 50/50 không tồn tại ở T11.
7. New \(440-200=\boxed{+240}\), Returning \(220-600=\boxed{-380}\), tổng \(240-380=\boxed{-140}\). Đóng góp có dấu không biểu diễn bằng pie chart chia 100%.
8. \(R_{11\mid w_{10}}=0,4(0,055)+0,6(0,11)=\boxed{8,8\%}\), trên 10.000 phiên là \(\boxed{880}\) conversion giả định. So actual T11 660 là **+220 chuyển đổi giả định**, không là đơn tăng thực.
9. Rate effect tại mix T10 \(0,4(0,5\text{ pp})+0,6(1,0\text{ pp})=\boxed{+0,8\text{ pp}}\). Mix effect tại rate T11 \(0,4(5,5\%)-0,4(11\%)=\boxed{-2,2\text{ pp}}\). Tổng **−1,4 pp**.
10. Rate đối xứng \(\frac{0,4+0,8}{2}(0,5\text{ pp})+\frac{0,6+0,2}{2}(1\text{ pp})=\boxed{+0,7\text{ pp}}\); mix \((0,8-0,4)(5,25\%)+(0,2-0,6)(10,5\%)=\boxed{-2,1\text{ pp}}\), tổng **−1,4 pp**. Khác do chia phần giao thoa khác nhau; cả hai là phân rã mô tả, không causal effect.
11. Tuần 01–07 New share \(1000/2000=\boxed{50\%}\), CVR \((55+110)/2000=\boxed{8,25\%}\). Tuần 22–30 New share \(2500/2700\approx\boxed{92,59\%}\), CVR \((138+22)/2700=160/2700\approx\boxed{5,93\%}\). Không kết luận xu hướng dài hạn từ bốn điểm.
12. Tổng bốn tuần New sessions \(1000+2000+2500+2500=\boxed{8000}\), New conversions \(55+110+137+138=\boxed{440}\); Returning sessions \(1000+500+300+200=\boxed{2000}\), Returning conversions \(110+55+33+22=\boxed{220}\). Cả tháng \(660/10000=\boxed{6,6\%}\). Không AVG tỷ lệ tuần thiếu trọng số sessions.
13. Tháng 10 \(10000/31\approx\boxed{322,58}\) phiên/ngày, tháng 11 \(10000/30\approx\boxed{333,33}\) phiên/ngày. Dù totals bằng nhau, exposure/ngày khác; CVR giảm không cho biết số phiên/ngày giảm.
14. T10 \(800\times40000=\boxed{32,0\text{ triệu VND}}\), T11 \(660\times40000=\boxed{26,4\text{ triệu}}\), chênh \(\boxed{-5,6\text{ triệu}}\). **Không** nói “thiệt hại do UX”; cả hệ số 40k và can thiệp/nhân quả chưa kiểm chứng.
15. Chênh \(880-660=\boxed{220}\) chuyển đổi trên 10k phiên **chuẩn hóa giả định**, quy đổi \(220\times40000=\boxed{8,8\text{ triệu VND}}\) *kịch bản*. Không thể biến một New thành Returning tùy ý và giả định rates/cost giữ nguyên; chưa có causal identification.
16. \(\mathrm{SE}\approx\sqrt{0,08(0,92)/10000+0,066(0,934)/10000}=\boxed{0,003678}\) tỷ lệ, tức **0,368 pp**. Khoảng 95% xấp xỉ cho chênh CVR là **[−2,12; −0,68] pp**. Có thể sai vì sessions lặp theo user, phụ thuộc thời gian, seasonality, data coverage hoặc selection; không chứng minh nguyên nhân.
17. Ví dụ sai lệch: (a) session duplicate/bot filtering khác kỳ, (b) conversion window chưa maturity, (c) identity stitching đổi New/Returning, (d) join fanout, (e) timestamp UTC/local, (f) status order bị restate. QA: một `session_id` một dòng, `converted` 0/1 chốt và source watermark đạt; tổng phân khúc bằng tổng population, cùng snapshot/as-of; đối soát raw event/eligible.
18. Annotation: “Theo log cần kiểm chứng, chiến dịch được lên lịch 08/11; cùng thời đoạn tỷ trọng phiên New tăng, **chưa đủ bằng chứng quy nguyên nhân**.” Nếu cần causal, thiết kế **holdout ngẫu nhiên/geo experiment** khi khả thi, đo source mix và conversion trên cùng eligibility/cửa sổ, kiểm tra spillover và pre-trends; nếu quan sát, cân nhắc DiD với giả định và kiểm định phù hợp.
19. **Sai đơn vị:** CVR dùng tỷ trọng **session**, nhưng chart mix dùng **unique users**, nên \(w_s r_s\) không tái dựng CVR tổng. Cần tính **số eligible sessions theo phân khúc tại phiên** và tỷ trọng trên cùng phạm vi, ghi rõ user-vs-session nếu muốn trình bày bổ sung.
20. Ví dụ: “Trong fixture tháng 11/2026, CVR theo phiên giảm **8,0%→6,6% (−1,4 pp)** trên **10.000 phiên mỗi tháng**, tương ứng **−140 chuyển đổi**. CVR quan sát New tăng **5,0%→5,5%** và Returning **10,0%→11,0%**, nhưng tỷ trọng phiên New tăng **40%→80%**. Phân rã **Shapley đối xứng** cho **+0,7 pp hiệu ứng rate và −2,1 pp hiệu ứng mix**, khớp −1,4 pp. Trong bốn tuần T11, tỷ trọng New tăng từ **50% lên khoảng 92,59%**, đồng thời CVR chung giảm từ **8,25% xuống khoảng 5,93%**. Đây là mô tả, chưa kết luận chiến dịch hoặc UX gây ra biến động; các phép quy đổi thành tiền cũng chỉ là giả định. Đề nghị Data xác minh lịch sử gán segment, eligibility và snapshot, Growth/Marketing đối chiếu log nguồn traffic/campaign, rồi thiết kế kiểm định có đối chứng trước khi đổi chiến lược.”

## Ghi nhớ

**Kể chuyện bằng dữ liệu có giá trị khi kết hợp đúng quy mô, phân khúc và bối cảnh thời gian, đồng thời không vượt quá điều dữ liệu thực sự chứng minh.** Trong fixture, CVR tổng giảm **8,0%→6,6%** trên **10.000 phiên mỗi tháng**, tương đương **−1,4 điểm phần trăm, −17,5% tương đối và −140 chuyển đổi**; nhưng CVR New **5,0%→5,5%**, Returning **10,0%→11,0%** đều tăng theo quan sát. Tỷ trọng phiên New **40%→80%** khiến chỉ số tổng giảm: chuẩn hóa T11 theo mix T10 cho **8,8%**, phương pháp tuần tự phân rã **+0,8/−2,2 pp**, còn Shapley đối xứng **+0,7/−2,1 pp**; cả hai cộng **−1,4 pp** nhưng **không được trộn phương pháp**. Bốn tuần tháng 11 cộng đúng **10.000 phiên/660 chuyển đổi**; CVR tháng phải lấy **tổng chuyển đổi/tổng phiên**, không AVG các CVR tuần. Mọi câu chuyện cần khóa **grain, denominator, timezone, label as-of, data maturity và snapshot**, cho thấy **quy mô tuyệt đối + tỷ lệ + thành phần + diễn biến**, đặt annotation có chứng cứ, báo độ bất định và tránh dùng **Simpson's paradox như bằng chứng nhân quả**. Nếu quy đổi −140 chuyển đổi bằng giả định 40.000 VND/đơn, con số **−5,6 triệu VND** chỉ là **kịch bản contribution chưa đo thực**, không phải tổn thất do chiến dịch hay sản phẩm đã được xác định. Kết thúc bằng **câu hỏi có thể kiểm định, chủ sở hữu, dữ liệu cần thêm và quyết định có điều kiện**, không bằng một hình ảnh đẹp mà thiếu bối cảnh.


