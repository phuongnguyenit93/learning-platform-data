# Sensitivity analysis cho giả định có ảnh hưởng lớn

> **Chương:** Hỗ trợ quyết định  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao kết quả +23 triệu đồng vẫn có thể chưa đủ để ra quyết định?

Một nền tảng cho thuê tài sản xem xét mở **tùy chọn nhận–trả tài sản linh hoạt** tại một khu vực. Nhóm phân tích dự kiến rằng dịch vụ mới sẽ có **lợi nhuận đóng góp tăng thêm 23 triệu VND mỗi tháng** sau chi phí trực tiếp và chi phí cố định tăng thêm. Nếu chỉ trình bày con số này, người quyết định có thể ngay lập tức phê duyệt mở rộng.

Tuy nhiên, 23 triệu phụ thuộc vào nhiều giả định chưa chắc chắn: có bao nhiêu khách chọn tùy chọn mới, tỷ lệ hoàn tất đơn, có bao nhiêu đơn chỉ **thay thế** phương án thuê cũ, phần đóng góp thực của mỗi đơn và chi phí vận hành phát sinh. Chỉ cần giả định về **tỷ lệ chọn dịch vụ mới** giảm đủ mạnh, kết luận có thể đảo từ lãi sang lỗ.

**Sensitivity analysis (phân tích độ nhạy)** đặt câu hỏi:

> “Nếu một hoặc nhiều giả định quan trọng khác đi, kết quả và quyết định sẽ thay đổi bao nhiêu, và tại ngưỡng nào chúng ta phải đổi phương án?”

Mục đích không phải tìm một bộ số làm đề xuất trông đẹp hơn. Mục đích là **nhận diện điều gì khiến khuyến nghị dễ sai**, phân biệt yếu tố kiểm soát được với yếu tố chưa biết, chọn dữ liệu cần xác minh thêm và thiết kế hành động phù hợp với rủi ro.

Toàn bộ dữ liệu, chi phí, xác suất, tác động và tình huống trong bài đều là **hư cấu dùng để học tập**; không phải thông tin thật của Rental App hoặc bất kỳ doanh nghiệp nào.

## 2. Năng lực cần đạt

Sau bài này, người học có thể:

1. Biến lựa chọn kinh doanh thành **mô hình quyết định** có phương án, KPI và ràng buộc.
2. Ghi rõ **giả định gốc, nguồn bằng chứng, đơn vị, phạm vi, độ tin cậy và người chịu trách nhiệm**.
3. Phân biệt **số liệu đã quan sát, ước lượng tham số, giả định quản trị và kịch bản**.
4. Tính toán **lợi nhuận đóng góp tăng thêm**, tránh nhầm tổng đơn mới với đơn thực sự tăng thêm.
5. Thực hiện **one-way sensitivity** với các đầu vào giữ nguyên và **tornado chart** theo phạm vi thay đổi.
6. Dùng **đạo hàm cục bộ, quy đổi 1 điểm phần trăm, elasticity** để so sự nhạy cảm nhưng không đánh đồng đơn vị.
7. Tìm **break-even threshold** theo tỷ lệ chọn dịch vụ, tỷ lệ thay thế, chi phí, số cơ hội và mức đóng góp.
8. Xây **two-way sensitivity matrix** và nhận diện tương tác, vùng chuyển dấu lãi/lỗ.
9. Tạo các **joint scenarios** có giả định nhất quán, thay vì lấy từng giá trị xấu nhất không có căn cứ.
10. Phân biệt **sensitivity scenarios** với **confidence interval, prediction interval, causal effect**.
11. Tính **expected payoff, probability of modeled loss, expected value of perfect information** dưới xác suất giả định rõ.
12. Chỉ ra các giả định **có ảnh hưởng cao và chưa được kiểm chứng** cần ưu tiên nghiên cứu.
13. Phân biệt quyết định **mở rộng ngay, chạy pilot có kiểm soát, trì hoãn hoặc không triển khai**.
14. Tái lập số liệu bằng **Python/pandas, base R và PostgreSQL**.
15. Viết memo có điều kiện ra quyết định, guardrails, rủi ro và checklist chất lượng.

## 3. Hợp đồng bài toán: quyết định trước rồi mới tính

| Trường | Quy ước ca minh họa |
| --- | --- |
| Quyết định | **Triển khai dịch vụ nhận–trả linh hoạt** ở một khu vực trong một tháng, so với **không triển khai** |
| Đơn vị quan sát | **Cơ hội đủ điều kiện tiếp cận tùy chọn**, không đồng nghĩa khách duy nhất |
| Cửa sổ | **Tháng 01/2027** theo `Asia/Ho_Chi_Minh`, tháng giả định trong tương lai |
| Quy mô | **20.000 cơ hội đủ điều kiện trong tháng** |
| Outcome | **Incremental contribution profit** của dịch vụ mới so với business-as-usual |
| Quy mô tiền | VND/tháng; bảng sensitivity thể hiện **triệu VND/tháng** |
| Không triển khai | Lợi nhuận **tăng thêm** quy ước bằng **0**, không có nghĩa doanh nghiệp không có lợi nhuận hiện hữu |
| Triển khai | Được cộng phần đóng góp ròng từ đơn thực sự tăng thêm, trừ chi phí dịch vụ mới trên tất cả đơn dùng dịch vụ và chi phí cố định tăng thêm |
| Mục tiêu | Ưu tiên quyết định có expected incremental value hợp lý **và** qua guardrails an toàn, dịch vụ, ngân sách |
| Khả năng đảo ngược | Một phần chi phí có thể chìm; cần ghi rõ điều kiện dừng/rollback trong policy triển khai thực |
| Nguồn chứng cứ | **Chưa có thí nghiệm hay báo cáo thật**; mọi số là input hư cấu, không gán nhãn “đã được chứng minh” |
| Snapshot | Giả định analysis as-of **15/12/2026**; không xem ngày này là thời điểm có dữ liệu vận hành thực |

**Phạm vi so sánh** là một tháng và một khu vực. Không tự nhân `23 triệu × 12` rồi gọi thành ROI năm nếu các tháng khác có mùa vụ, chi phí khởi động, công suất, thay đổi giá hoặc hiệu ứng học hỏi.

## 4. Bảy giả định gốc và ý nghĩa nghiệp vụ

Đặt:

| Ký hiệu | Giá trị cơ sở | Đơn vị | Diễn giải |
| --- | ---: | --- | --- |
| \(N\) | **20.000** | cơ hội/tháng | Lượt cơ hội có thể chọn dịch vụ mới, đã loại trừ test/ineligible |
| \(d\) | **2,50% = 0,025** | phần cơ hội | Tỷ lệ tạo **yêu cầu cho tùy chọn mới** trên cơ hội đủ điều kiện |
| \(r\) | **80,00% = 0,80** | phần yêu cầu | Tỷ lệ yêu cầu của tùy chọn mới **hoàn tất** |
| \(k\) | **25,00% = 0,25** | phần đơn hoàn tất mới | Tỷ lệ đơn dùng tùy chọn mới **thay thế một đơn đã hoàn tất của phương án cũ** |
| \(m\) | **250.000** | VND/đơn tăng thêm thực | Contribution margin chuẩn của một giao dịch thuê tăng thêm trước chi phí riêng của tùy chọn mới |
| \(v\) | **55.000** | VND/đơn tùy chọn mới hoàn tất | Chi phí trực tiếp **tăng thêm riêng của dịch vụ mới**, kể cả đơn thay thế |
| \(F\) | **30.000.000** | VND/tháng | Chi phí cố định tăng thêm để vận hành tùy chọn trong một tháng |

**Quan trọng về ý nghĩa \(d\):** ở đây \(d\) là tỷ lệ tạo yêu cầu cho **tùy chọn nhận–trả mới**, chưa phải uplift của **tổng đơn thuê toàn nền tảng**. Một số yêu cầu tùy chọn mới có thể là khách **đổi từ hình thức cũ**; đó là lý do cần \(k\).

Nếu \(d\) đã được ước lượng là **tác động nhân quả lên tổng số thuê hoàn tất** từ một A/B test tính trên mọi phương án thuê, **không được nhân thêm \((1-k)\)** vì sẽ trừ cannibalization hai lần. Phải thống nhất estimand trước mọi phép phân tích.

### Đơn vị và mẫu số phải được chốt

- \(d\) lấy mẫu số là **20.000 cơ hội đủ điều kiện**, không phải 20.000 khách duy nhất.
- \(r\) lấy mẫu số **yêu cầu sử dụng tùy chọn mới**, không phải tất cả đơn.
- \(k\) lấy mẫu số **đơn tùy chọn mới đã hoàn tất**; việc kết luận “thay thế” cần thiết kế đo lường/counterfactual phù hợp.
- \(m\) là **đóng góp nền tảng**, không phải GBV hoặc tiền thu hộ đối tác.
- \(v\) phát sinh trên **toàn bộ đơn dùng tùy chọn mới hoàn tất**, dù đơn đó có thực tăng thêm tổng nhu cầu hay chỉ chuyển kênh.
- \(F\) chỉ gồm **chi phí mới do quyết định gây ra**, không cộng phần fixed cost hiện hữu không đổi giữa hai phương án.

## 5. Công thức mô hình: tránh đếm cả đơn chuyển từ kênh cũ thành tăng trưởng

Số yêu cầu cho tùy chọn mới:

\[
R=N\,d.
\]

Số đơn dùng tùy chọn mới **hoàn tất kỳ vọng**:

\[
\boxed{G=N\,d\,r.}
\]

Số đơn hoàn tất **tăng thêm thật trên toàn nền tảng** theo giả định thay thế:

\[
\boxed{Q=G(1-k)=N\,d\,r\,(1-k).}
\]

Lợi nhuận đóng góp tăng thêm:

\[
\boxed{
\Pi(N,d,r,k,m,v,F)
=Q\,m-G\,v-F
=N\,d\,r\,[(1-k)m-v]-F.
}
\]

Đặt phần đóng góp ròng **trên mỗi đơn hoàn tất của tùy chọn mới**:

\[
\boxed{b=(1-k)m-v.}
\]

Trong ca cơ sở:

\[
b=(1-0,25)\times250.000-55.000
=\boxed{132.500\ \mathrm{VND/đơn\ tùy\ chọn\ mới}}.
\]

Phần này không phải margin của riêng khách mới; nó là **giá trị tăng thêm bình quân trên một đơn hoàn tất của tùy chọn mới**, sau khi tính thay thế và chi phí dịch vụ.

Nếu \(b\le0\), tăng mức sử dụng dịch vụ mới **không tự cải thiện** \(\Pi\) trong mô hình tuyến tính; mỗi đơn có thể tăng lỗ. Khi đó cần xét lại định giá/cost/cannibalization, không chỉ đẩy marketing để tăng \(d\).

## 6. Cầu nối lợi nhuận: tính đúng +23 triệu VND

Bắt đầu từ 20.000 cơ hội đủ điều kiện:

\[
\begin{aligned}
R&=20.000(0,025)=\boxed{500\ \text{yêu cầu}},\\
G&=500(0,80)=\boxed{400\ \text{đơn hoàn tất tùy chọn mới}},\\
Q&=400(1-0,25)=\boxed{300\ \text{đơn thuê tăng thêm thực}}.
\end{aligned}
\]

Bảng đối soát:

| Dòng | Phép tính | Triệu VND/tháng |
| --- | --- | ---: |
| Đóng góp từ **300** đơn tăng thêm | \(300\times250.000\) | **+75,00** |
| Chi phí dịch vụ mới cho **400** đơn dùng tùy chọn | \(400\times55.000\) | **−22,00** |
| Chi phí cố định tăng thêm | \(F\) | **−30,00** |
| **Lợi nhuận đóng góp tăng thêm \(\Pi\)** | \(75-22-30\) | **+23,00** |

\[
\boxed{\Pi_{\mathrm{base}}=23.000.000\ \mathrm{VND/tháng}.}
\]

Nếu không triển khai, \(\Pi_0=0\) theo quy ước incremental. Vì vậy **trong bộ giả định cơ sở**, triển khai có modeled payoff **cao hơn 0 khoảng 23 triệu**.

**Nhưng đây là kết quả theo giả định, không phải dự báo đã được xác nhận hoặc kết quả thử nghiệm nhân quả.**

## 7. Ba cách hay nhầm khiến số lãi tăng giả

**Sai 1 — gọi 400 đơn dùng tùy chọn mới là 400 đơn thuê tăng thêm.**

Phép \(400\times250.000\) giả định mọi đơn new-option là tăng thêm; sẽ **bỏ qua 100 đơn thay thế**, làm thổi phồng contribution lên **25 triệu VND** trong mô hình.

**Sai 2 — chỉ tính chi phí dịch vụ \(v\) cho 300 đơn net-new.**

Có **400** đơn dùng dịch vụ mới và đều cần vận hành. Nếu tính \(300\times55.000\), bỏ sót **5,5 triệu VND** chi phí tăng thêm của 100 đơn chuyển kênh.

**Sai 3 — cộng cả GBV và margin.**

`GBV` là giá trị giao dịch gộp, có thể gồm tiền đối tác; `m` trong bài là contribution margin nền tảng. Không được ghi “doanh thu tăng 75 triệu” rồi cũng ghi “lãi tăng 75 triệu” nếu không có contract xác định hai đại lượng.

**Cách phòng ngừa:** biểu diễn theo **hai lớp gross new-option completed \(G\)** và **net-new completed \(Q\)**, làm một bridge từ cohort/counterfactual tới contribution, rồi trừ chi phí có nguồn chứng cứ.

## 8. Sự khác nhau giữa sensitivity, uncertainty, stress test và scenario

| Phương pháp | Câu hỏi | Kết quả | Cần tránh |
| --- | --- | --- | --- |
| **One-way sensitivity** | Thay **một đầu vào**, giữ các đầu vào khác cố định, \(\Pi\) đổi ra sao? | Bảng low/base/high, tornado | Không gọi low/high là CI |
| **Two-way sensitivity** | Hai giả định thay **đồng thời**? | Ma trận, vùng đổi dấu lãi/lỗ | Không coi các ô là xác suất |
| **Scenario analysis** | Một **tổ hợp** kinh doanh cùng thay đổi thì sao? | Thận trọng/cơ sở/thuận lợi | Không tự xem extrema đồng thời là có khả năng xảy ra |
| **Threshold/break-even** | Điểm nào buộc ta đổi quyết định? | \(d^*, k^*, v^*, F^*\) | Không bịa precision khi đầu vào không chắc chắn |
| **Probabilistic sensitivity** | Nếu input có phân phối có căn cứ, phân phối \(\Pi\) như thế nào? | Prob(loss), expected value, quantile | Không gán phân phối tùy ý rồi gọi confidence |
| **Stress test** | Trường hợp rất khó chịu nhưng khả dĩ hoặc cực đoan? | Mức thiệt hại và kế hoạch ứng phó | Không coi stress probability = 95% |
| **Value of information** | Điều tra giả định nào có thể đổi quyết định nhiều nhất? | EVPI/EVSI, research priorities | Không gọi EVPI là số tiền chắc chắn thu được |

Sensitivity analysis đo **độ phụ thuộc của kết luận vào đầu vào**, không tự trả lời các giả định có đúng hay không. Muốn biết xác suất rủi ro cần dữ liệu phù hợp và mô hình bất định được kiểm chứng.

## 9. Thiết kế khoảng biến thiên có lý do trước khi chạy bảng

Một bảng low/high chỉ hữu ích nếu người đọc biết **vì sao** các biên đó được chọn.

Dùng **khoảng kiểm tra giả định**, hoàn toàn minh họa:

| Input | Thấp | Cơ sở | Cao | Lý do minh họa cần xác minh |
| --- | ---: | ---: | ---: | --- |
| \(N\) | **18.000** | **20.000** | **22.000** | Quy mô cơ hội đủ điều kiện ±10% |
| \(d\) | **1,50%** | **2,50%** | **3,50%** | Uptake của tùy chọn mới |
| \(r\) | **70%** | **80%** | **90%** | Đơn new-option có thể hoàn tất |
| \(k\) | **15%** | **25%** | **40%** | Tỷ lệ chuyển từ dịch vụ cũ, có thể khó đo |
| \(m\) | **220.000** | **250.000** | **280.000** | Contribution VND/đơn tăng thêm |
| \(v\) | **45.000** | **55.000** | **70.000** | Chi phí trực tiếp VND/đơn new-option |
| \(F\) | **25 triệu** | **30 triệu** | **40 triệu** | Chi phí cố định incremental/tháng |

Các low/high **không phải khoảng tin cậy 95%** và không đại diện cho độ lệch chuẩn; chúng là phạm vi cần kiểm chứng do analyst giả định để huấn luyện.

**Thiết kế range tốt** cần ghi:

1. Tham số và **đơn vị** (d, r, k là tỷ lệ trong \([0,1]\)).
2. Evidence: dữ liệu thật, thử nghiệm, hợp đồng hay ý kiến chuyên gia.
3. Thời điểm/version và phân khúc.
4. Low/high có thể xảy ra riêng lẻ không, có ràng buộc logic nào?
5. Các input có **phụ thuộc/correlation** với nhau không?
6. Mức thay đổi có đủ để chứa **ngưỡng đảo quyết định** hay chưa?

## 10. One-way sensitivity: chỉ đổi một giả định mỗi lần

Tính \(\Pi\) theo công thức ở mục 5, giữ sáu input còn lại tại cơ sở. Tất cả số dưới đây là **triệu VND/tháng**.

| Tham số thay đổi | \(\Pi\) tại low | \(\Pi\) cơ sở | \(\Pi\) tại high | Độ rộng \(|\Pi_{high}-\Pi_{low}|\) |
| --- | ---: | ---: | ---: | ---: |
| **\(d\): 1,5% → 3,5%** | **+1,80** | **+23,00** | **+44,20** | **42,40** |
| **\(k\): 15% → 40%** | **+33,00** | **+23,00** | **+8,00** | **25,00** |
| **\(m\): 220k → 280k** | **+14,00** | **+23,00** | **+32,00** | **18,00** |
| **\(F\): 25m → 40m** | **+28,00** | **+23,00** | **+13,00** | **15,00** |
| **\(r\): 70% → 90%** | **+16,38** | **+23,00** | **+29,63** | **13,25** |
| **\(N\): 18k → 22k** | **+17,70** | **+23,00** | **+28,30** | **10,60** |
| **\(v\): 45k → 70k** | **+27,00** | **+23,00** | **+17,00** | **10,00** |

*Lưu ý làm tròn:* với \(r=70\%\), \(\Pi=16.375.000\), hiển thị **+16,38m** khi làm tròn hai chữ số thập phân thông thường. Với \(r=90\%\), \(\Pi=29.625.000\), hiển thị **+29,63m** theo quy tắc làm tròn half-up được định nghĩa cho bảng (nếu dùng half-even có thể khác ở chữ số cuối). Code giữ VND nguyên/độ chính xác gốc và **chỉ làm tròn khi trình bày**, không dùng số đã làm tròn để tính độ rộng **13,25m**.

**Trong các khoảng chọn trước này, \(d\) có độ rộng tác động lớn nhất.** Không vì vậy tuyên bố \(d\) là “nguyên nhân gây ra lợi nhuận” hoặc là tham số có uncertainty lớn nhất. Ranges của các input có độ rộng khác nhau và chúng không độc lập về mặt kinh doanh.

## 11. Tornado chart: thứ tự nhạy cảm là thuộc về **những khoảng đã chọn**

Tornado chart xếp các biến theo \(|\Pi_{high}-\Pi_{low}|\), với vạch cơ sở **23 triệu** ở giữa:

- \(d\) rộng **42,40m**, có khả năng đưa kết quả từ sát hòa vốn đến 44,20m.
- \(k\) rộng **25,00m**, cần ưu tiên điều tra cannibalization.
- \(m\) rộng **18,00m**, liên quan unit economics thật.
- \(F\) rộng **15,00m**, thường có thể kiểm qua báo giá/hợp đồng.
- \(r\) rộng **13,25m**.
- \(N\) rộng **10,60m**.
- \(v\) rộng **10,00m**.

**Không tráo độ rộng với xác suất xảy ra.** Một input có phạm vi giả định rộng vì thiếu dữ liệu sẽ cho bar dài; một input có biên hẹp đã xác minh có thể cho bar ngắn dù đạo hàm cục bộ lớn. Ghi rõ ranges và sources ngay dưới chart.

Nếu biểu đồ chỉ có 7 bars mà không có **base, đơn vị, low/high, dấu âm/dương và điều kiện các input còn lại giữ nguyên**, người đọc khó hiểu quyết định.

## 12. Đạo hàm và độ nhạy cục bộ: một điểm phần trăm có giá bao nhiêu?

Với:

\[
\Pi=Ndr[(1-k)m-v]-F,
\quad b=(1-k)m-v,
\]

các đạo hàm cục bộ tại điểm cơ sở là:

\[
\begin{aligned}
\frac{\partial\Pi}{\partial N}&=drb,\\
\frac{\partial\Pi}{\partial d}&=Nrb,\\
\frac{\partial\Pi}{\partial r}&=Ndb,\\
\frac{\partial\Pi}{\partial k}&=-Ndrm,\\
\frac{\partial\Pi}{\partial m}&=Ndr(1-k),\\
\frac{\partial\Pi}{\partial v}&=-Ndr,\\
\frac{\partial\Pi}{\partial F}&=-1.
\end{aligned}
\]

Bảng diễn giải khi thay một tham số cục bộ, giữ đầu vào khác:

| Thay đổi đầu vào | Chênh \(\Pi\) ở điểm cơ sở |
| --- | ---: |
| **\(d\) tăng 1 điểm phần trăm** (2,5% → 3,5%) | **+21,20m VND** |
| **\(k\) tăng 1 điểm phần trăm** (25% → 26%) | **−1,00m VND** |
| **\(r\) tăng 1 điểm phần trăm** (80% → 81%) | **+0,6625m VND** |
| **\(N\) tăng 1.000 cơ hội** | **+2,65m VND** |
| **\(m\) tăng 10.000 VND/đơn net-new** | **+3,00m VND** |
| **\(v\) tăng 10.000 VND/đơn tùy chọn mới** | **−4,00m VND** |
| **\(F\) tăng 1.000.000 VND** | **−1,00m VND** |

Một **điểm phần trăm (percentage point, pp)** không phải **một phần trăm tương đối**. \(d:2,5\%\to3,5\%\) tăng **1pp** nhưng tăng **40% tương đối** so với mốc 2,5%.

Vì mô hình **tuyến tính theo từng biến khi giữ các biến khác**, các chênh trong bảng bằng đạo hàm nhân thay đổi input cho đúng trường hợp one-way. Khi **nhiều biến đổi đồng thời**, có tích chéo, không được cộng tác động cục bộ như một đẳng thức luôn đúng.
## 13. Elasticity: so theo thay đổi tương đối, không chỉ biên VND

Khi \(\Pi\ne0\), **elasticity cục bộ** theo biến \(x\) là:

\[
\boxed{
\varepsilon_{\Pi,x}
=\frac{x}{\Pi}\frac{\partial\Pi}{\partial x}.
}
\]

Tại cơ sở \(\Pi=23m\), những elasticity minh họa là:

| Input | Elasticity của \(\Pi\) tại điểm cơ sở | Ý nghĩa gần đúng khi input tăng 1% **tương đối** |
| --- | ---: | --- |
| \(N\) | \(53/23\approx\) **+2,30** | Lợi nhuận tăng khoảng 2,30% |
| \(d\) | \(53/23\approx\) **+2,30** | Lợi nhuận tăng khoảng 2,30% |
| \(r\) | \(53/23\approx\) **+2,30** | Lợi nhuận tăng khoảng 2,30% |
| \(k\) | \(-25/23\approx\) **−1,09** | Lợi nhuận giảm khoảng 1,09% |
| \(m\) | \(75/23\approx\) **+3,26** | Lợi nhuận tăng khoảng 3,26% |
| \(v\) | \(-22/23\approx\) **−0,96** | Lợi nhuận giảm khoảng 0,96% |
| \(F\) | \(-30/23\approx\) **−1,30** | Lợi nhuận giảm khoảng 1,30% |

Ở đây \(53m\) là đóng góp trước fixed cost, \(75m\) là contribution net-new trước option variable cost, \(22m\) là option variable cost và \(30m\) là fixed cost.

**Cảnh báo:** elasticity dựa trên \(\Pi\) làm mẫu số sẽ **bùng lên khi lợi nhuận cơ sở gần 0**, âm khi lợi nhuận cơ sở âm và khó diễn giải ở \(x=0\). Vì vậy khi đánh giá rủi ro đảo dấu, nên trình bày **threshold và VND outcome** trước elasticity. Xếp hạng theo elasticity khác xếp hạng theo tornado nếu range của từng biến không cùng độ rộng tương đối.

## 14. Ngưỡng hòa vốn của tỷ lệ chọn dịch vụ \(d\)

Ta muốn:

\[
\Pi=Ndr\,b-F\ge0,
\quad b=(1-k)m-v.
\]

Khi \(N>0\), \(r>0\) và \(b>0\), giải:

\[
\boxed{
d^*=\frac{F}{Nr\,b}.
}
\]

Tại cơ sở:

\[
\begin{aligned}
d^*
&=\frac{30.000.000}
{20.000(0,80)(132.500)}\\
&=\frac{30.000.000}{2.120.000.000}\\
&\approx\boxed{1,4151\%}.
\end{aligned}
\]

- Nếu \(d>d^*\), \(\Pi>0\) **trong mô hình và các input khác giữ cơ sở**.
- Nếu \(d=d^*\), \(\Pi=0\).
- Nếu \(d<d^*\), \(\Pi<0\).

Ở \(d=1,50\%\), mô hình còn **lãi 1,80m**, rất sát hòa vốn. Điều này đặt ra câu hỏi **độ chắc chắn của ước lượng uptake**, thay vì chỉ nhấn mạnh dự báo cơ sở 2,50%.

Nếu \(b\le0\) và \(F>0\), không có \(d\in[0,1]\) giúp \(\Pi\ge0\) trong mô hình tuyến tính. Đừng máy móc áp công thức \(d^*\) rồi nhận giá trị âm để đề xuất tăng traffic.

## 15. Ngưỡng hòa vốn của cannibalization \(k\)

Giữ \(N,d,r,m,v,F\) ở cơ sở, giải:

\[
Ndr[(1-k)m-v]-F\ge0.
\]

Với \(G=Ndr>0\) và \(m>0\):

\[
\boxed{
k\le k^*
=1-\frac{v+F/G}{m}.
}
\]

Vì \(G=400\), fixed cost trên một gross completed unit trong ca là \(30m/400=75.000\) VND:

\[
\begin{aligned}
k^*
&=1-\frac{55.000+75.000}{250.000}\\
&=\boxed{48,00\%}.
\end{aligned}
\]

Nếu **trên 48% đơn dùng tùy chọn mới chỉ thay thế đơn cũ**, dự án sẽ lỗ theo model cơ sở còn lại. Điều này giải thích vì sao một tính năng có số lượt sử dụng cao có thể **không tạo tăng trưởng ròng**.

**Nhưng \(k\) là một đối tượng khó đo**, thường đòi hỏi control group hoặc một mô hình phản thực (counterfactual) có căn cứ; không thể xem khách tự chọn phương án nhận–trả cũ trong tháng trước là bằng chứng trực tiếp về cannibalization.

## 16. Các ngưỡng khác: tiền, tỷ lệ hoàn tất và quy mô

Điều kiện hòa vốn \(\Pi=0\) cho từng đầu vào khi các input khác cố định:

| Giả định được giải | Công thức ngưỡng | Giá trị tại cơ sở khác |
| --- | --- | ---: |
| **Fixed cost tối đa \(F^*\)** | \(G[(1-k)m-v]\) | **53.000.000 VND/tháng** |
| **Variable cost tối đa \(v^*\)** | \((1-k)m-F/G\) | **112.500 VND/đơn tùy chọn** |
| **Contribution margin tối thiểu \(m^*\)** | \([v+F/G]/(1-k)\) | **173.333,33 VND/đơn net-new** |
| **Completion rate tối thiểu \(r^*\)** | \(F/[Nd((1-k)m-v)]\) | **45,28%** |
| **Eligible opportunities tối thiểu \(N^*\)** | \(F/[dr((1-k)m-v)]\) | **11.320,75** cơ hội/tháng, nghĩa là từ **11.321** nếu cần số nguyên |
| **Option uptake tối thiểu \(d^*\)** | \(F/[Nr((1-k)m-v)]\) | **1,4151%** |
| **Cannibalization tối đa \(k^*\)** | \(1-(v+F/G)/m\) | **48,00%** |

Dùng **đơn vị gốc** (VND, số cơ hội, tỷ lệ 0–1) trong công thức, không chèn lẫn `30` (triệu) với `250000` (VND).

**Điều kiện miền hợp lệ:** một ngưỡng theo tỷ lệ chỉ khả thi nếu thuộc \([0,1]\); một ngưỡng theo số lượng cần làm tròn theo **quy tắc quyết định** (ví dụ \(N\) là số nguyên); và các công thức có mẫu số bằng 0 phải được kiểm riêng.

Tại fixed cost **53m**, \(\Pi=0\); nếu chi phí cố định cao hơn, việc dùng mức \(F=30m\) trong báo cáo sẽ đánh giá lạc quan.

## 17. Two-way sensitivity: tỷ lệ chọn dịch vụ \(d\) và cannibalization \(k\)

Đây là hai yếu tố vừa có sức ảnh hưởng lớn vừa khó ước lượng. Giữ \(N=20.000, r=0,8, m=250.000, v=55.000, F=30m\); thay \(d\) theo cột, \(k\) theo hàng.

\[
\Pi(d,k)
=20.000\,d\,(0,8)\,[(1-k)250.000-55.000]-30.000.000.
\]

<escape>Đơn vị của các ô: triệu VND/tháng.</escape>

| \(k\)\(/\)\(d\) | **1,0%** | **1,5%** | **2,5%** | **3,5%** |
| --- | ---: | ---: | ---: | ---: |
| **15%** | **−4,80** | **+7,80** | **+33,00** | **+58,20** |
| **25%** | **−8,80** | **+1,80** | **+23,00** | **+44,20** |
| **40%** | **−14,80** | **−7,20** | **+8,00** | **+23,20** |

Tại **\(d=1,5\%\)**, \(k=25\%\) thì vẫn lãi **+1,8m**, nhưng \(k=40\%\) thì lỗ **−7,2m**. **Hai giả định cùng lệch** có thể đảo khuyến nghị ngay cả khi phân tích one-way với các biên riêng chưa xuất hiện dấu âm.

Ngưỡng \(d\) tùy theo mức cannibalization:

\[
\begin{aligned}
d^*(k=15\%)&=\frac{30m}{16.000(157.500)}
\approx\boxed{1,1905\%},\\
d^*(k=25\%)&\approx\boxed{1,4151\%},\\
d^*(k=40\%)&=\frac{30m}{16.000(95.000)}
\approx\boxed{1,9737\%}.
\end{aligned}
\]

**Không xem các ô bảng là các xác suất**. Chúng chỉ trả lời “nếu hai input lần lượt nhận các giá trị này, modeled profit là bao nhiêu?”. Để gắn likelihood phải có evidence riêng.

## 18. Vì sao cộng các tác động one-way không luôn đúng cho joint scenario?

Vì:

\[
\Pi=N\,d\,r\,[(1-k)m-v]-F,
\]

các biến nằm trong **tích số**. Nếu đồng thời hạ \(d\), hạ \(r\), tăng \(k\), chi phí và uptake tương tác:

\[
\Delta\Pi_{\mathrm{joint}}
\ne
\sum_i\left[
\Pi(x_i^{new};x_{-i}^{base})-\Pi_{\mathrm{base}}
\right]
\]

nói chung.

**Ví dụ** \(d\downarrow 1,5\%\) và \(k\uparrow40\%\):

- One-way \(d\) làm lợi nhuận từ **23m xuống 1,8m**: **−21,2m**.
- One-way \(k\) làm lợi nhuận từ **23m xuống 8m**: **−15m**.
- Cộng tuyến tính sai cho \(23-21,2-15=\boxed{-13,2m}\).
- Thay **cả hai** trong công thức đúng cho \(\boxed{-7,2m}\).

Chênh **6,0m** đến từ tương tác \(d\times k\): khi ít đơn dùng dịch vụ hơn, chi phí của cannibalization cao cũng tác động trên tập gross units nhỏ hơn.

**Tornado không thay thế two-way/joint scenario.** Dùng kết quả joint từ công thức gốc, không cộng các cột low-case như thể độ nhạy độc lập tuyến tính.

## 19. Ba kịch bản đồng thời, nhất quán theo nghiệp vụ

Các kịch bản sau là **giả định để luyện tập**, không phải forecast/CI đã được xác minh.

| Input | Thận trọng | Cơ sở | Thuận lợi |
| --- | ---: | ---: | ---: |
| \(N\) | **18.000** | **20.000** | **22.000** |
| \(d\) | **1,50%** | **2,50%** | **3,50%** |
| \(r\) | **70%** | **80%** | **85%** |
| \(k\) | **40%** | **25%** | **15%** |
| \(m\) | **220.000** | **250.000** | **270.000** |
| \(v\) | **70.000** | **55.000** | **45.000** |
| \(F\) | **40m VND** | **30m VND** | **25m VND** |

Tính đúng theo từng kịch bản:

| Đại lượng | Thận trọng | Cơ sở | Thuận lợi |
| --- | ---: | ---: | ---: |
| \(R=Nd\) (yêu cầu kỳ vọng) | **270** | **500** | **770** |
| \(G=Ndr\) (hoàn tất new-option kỳ vọng) | **189** | **400** | **654,5** |
| \(Q=G(1-k)\) (net-new kỳ vọng) | **113,4** | **300** | **556,325** |
| \(Qm\) | **24,948m** | **75,000m** | **150,20775m** |
| \(Gv\) | **13,230m** | **22,000m** | **29,4525m** |
| \(F\) | **40,000m** | **30,000m** | **25,000m** |
| **\(\Pi=Qm-Gv-F\)** | **−28,282m** | **+23,000m** | **+95,75525m** |

**Phần lẻ của đơn hàng** (ví dụ 654,5 đơn) là **kỳ vọng mô hình**, không phải một giao dịch thực có nửa đơn. Không làm tròn \(G,Q\) sớm rồi dùng các số đã làm tròn để tính margin và loss.

**Thận trọng \(-28,282m\)** chứng minh rằng kết luận +23m **không bền vững** khi một số giả định cùng bất lợi. Kịch bản thuận lợi +95,75525m cho thấy upside, nhưng không biết xác suất nào sẽ xảy ra chỉ từ các giá trị này.

### Kịch bản hợp lý khác “tất cả đầu vào tốt nhất”

Các biến có thể **tương quan**: khuyến mãi làm \(d\) tăng nhưng \(m\) giảm; demand tăng có thể làm \(v\) tăng khi thuê ngoài vượt công suất; đơn ưu tiên giờ cao điểm có thể làm \(r\) giảm. Không nên tự gán tổ hợp **\(d\) cao, \(m\) cao, \(v\) thấp** là kịch bản có xác suất lớn nhất nếu chưa có bằng chứng.

## 20. Kết luận quyết định: launch, pilot và không launch

Đặt hai hành động có thể so ngay trong mô hình **một tháng**:

- **Không triển khai:** \(\Pi_0=0\) tăng thêm so với business-as-usual.
- **Triển khai toàn bộ:** \(\Pi_1\) theo các bảng ở trên.

Nếu chỉ nhìn input cơ sở, \(\Pi_1=+23m>0\). Nhưng dưới adverse joint scenario, \(\Pi_1=-28,282m<0\). Vì thế một quyết định có trách nhiệm cần trả lời:

1. **Điều kiện nào phải đúng?** Ví dụ \(d>1,4151\%\) và không tăng \(k\), \(F\), \(v\) quá mức cùng lúc.
2. **Input nào đang thiếu bằng chứng?** \(d,k\) thường có rủi ro đo lường/nhận dạng cao hơn \(F\) nếu đã có báo giá chắc.
3. **Tổn thất xuống thấp đến đâu?** Scenario adverse \(-28,282m\) chưa là worst-case bound, chỉ là một tình huống.
4. **Tốn bao nhiêu để học thêm?** Pilot hoặc A/B test; giá trị thông tin phải tính cùng cost và delay.
5. **Có ràng buộc không thể trade-off bằng tiền?** An toàn, khả năng giao đúng hẹn, quyền lợi đối tác/khách, pháp lý.

**Pilot** là phương án thứ ba thực tế nhưng **không thể trực tiếp gán lợi nhuận bằng 20% của 23m**. Pilot có scale khác, chi phí fixed setup khác, đối tượng tuyển chọn có thể không đại diện. Cần lập mô hình riêng cho pilot trước khi so expected value.

## 21. Gán xác suất cho kịch bản: chỉ là minh họa chủ quan

Giả định một nhóm chuyên gia, **chưa hiệu chỉnh bằng dữ liệu**, tạm gán:

| Kịch bản | Xác suất **giả định** | \(\Pi\) (triệu VND) | \(\Pr(s)\Pi_s\) (triệu VND) |
| --- | ---: | ---: | ---: |
| Thận trọng | **25%** | **−28,282** | **−7,07050** |
| Cơ sở | **50%** | **+23,000** | **+11,50000** |
| Thuận lợi | **25%** | **+95,75525** | **+23,9388125** |
| **Tổng** | **100%** | | **+28,3683125** |

\[
\boxed{\operatorname{E}[\Pi_1]
=0,25(-28,282)+0,50(23)+0,25(95,75525)
=28,3683125\ \mathrm{triệu\ VND}.}
\]

Với \(\Pi_0=0\), nếu **chỉ tối đa hóa kỳ vọng mô hình** và chấp nhận toàn bộ assumptions, lựa chọn triển khai có kỳ vọng tăng thêm dương.

Nhưng xác suất mô phỏng “dự án lỗ” là:

\[
\boxed{\Pr(\Pi_1<0)=25\%}
\]

**chỉ trong tập ba kịch bản và xác suất hư cấu này**. Không gọi đó là xác suất thất bại đã được đo từ thị trường hoặc xác suất có độ tin cậy thống kê 95%.

**Kỳ vọng dương không bắt buộc doanh nghiệp phải mở rộng** nếu rủi ro thanh khoản, an toàn, danh tiếng hoặc khả năng sửa sai không phù hợp. Xác suất/chi phí phải được thảo luận cùng người sở hữu quyết định.

## 22. Expected value of perfect information (EVPI): trần lý tưởng của việc biết thêm

Nếu trước khi bỏ tiền triển khai, doanh nghiệp **biết chính xác kịch bản nào sẽ xảy ra**, họ có thể chọn:

\[
\max(0,\Pi_s)
\]

ở từng trạng thái. Giá trị kỳ vọng khi có thông tin hoàn hảo:

\[
\begin{aligned}
\mathrm{EV\ with\ perfect\ info}
&=0,25\max(0,-28,282)\\
&\quad+0,50\max(0,23)
+0,25\max(0,95,75525)\\
&=\boxed{35,4388125m}.
\end{aligned}
\]

Không có thông tin hoàn hảo và theo tiêu chí max expected incremental payoff:

\[
\max(0,\operatorname{E}[\Pi_1])=\boxed{28,3683125m}.
\]

Do đó:

\[
\boxed{
\mathrm{EVPI}
=35,4388125-28,3683125
=7,0705000\ \mathrm{triệu\ VND}.
}
\]

**Diễn giải chính xác:** trong **mô hình ba kịch bản, xác suất giả định, quyền chọn launch/no-launch và không có delay/switching costs**, **7,0705m** là **giới hạn trên của giá trị kỳ vọng** từ một nguồn tin **hoàn hảo trước khi chốt quyết định**.

- Pilot thực tế chỉ cung cấp thông tin **không hoàn hảo**, có sampling noise, độ trễ và chi phí.
- \(\mathrm{EVSI}\) (expected value of sample information) thường **không vượt EVPI** khi giữ cùng model, information timing và chi phí chuẩn; phải mô hình hóa test accuracy và quyết định hậu nghiệm mới tính được EVSI.
- **Không** được dùng EVPI 7,0705m để tuyên bố “pilot sẽ kiếm thêm đúng 7,07m”.
- Nếu pilot có lợi ích vận hành hoặc tác động trực tiếp khác, phải hạch toán chúng riêng; EVPI ở đây chỉ nói về **thông tin cho lựa chọn full rollout/no rollout**.

## 23. Đâu là giả định có ảnh hưởng **và** có thể thay đổi quyết định?

Tornado giúp nhận diện **range impact** nhưng ưu tiên nghiên cứu cần kết hợp:

\[
\text{Research priority}
\approx f(\text{ảnh hưởng đến quyết định},
          \text{độ bất định},
          \text{khả năng đo},
          \text{chi phí và thời gian học},
          \text{mức độ không đảo ngược}).
\]

Ví dụ:

| Tham số | Tác động | Khó đo/khắc phục | Ưu tiên hành động |
| --- | --- | --- | --- |
| \(d\) uptake new-option | Lớn nhất trong range minh họa | Cao nếu chưa chạy thử đúng exposure | **Thiết kế thí nghiệm/pilot đo adoption** |
| \(k\) cannibalization | Lớn và tương tác với d | Cao, cần counterfactual toàn nền tảng | **Đo sự dịch chuyển từ đơn cũ sang đơn mới** |
| \(m\) contribution margin | Trung bình/lớn | Có thể đối soát ledger, refunds, take rate | **Finance xác nhận unit contribution** |
| \(F\) fixed new costs | Trung bình | Có thể kiểm hợp đồng và chi phí ẩn | **Ký bảng incremental expenses** |
| \(r\) completion | Vừa | Có thể dự báo từ pilot và nguồn hoàn đơn | **Bảo đảm đủ outcome maturity** |
| \(N\) eligible opportunities | Vừa | Thường đo được từ exposure logging | **Kiểm event tracking và unique grain** |
| \(v\) option variable cost | Vừa | Có thể kiểm theo vendor quotes | **Kiểm chi phí trên cả đơn cannibalized** |

Cùng một tham số có thể đứng đầu tornado **nhưng không đáng trả nhiều tiền để nghiên cứu thêm** nếu ngưỡng quyết định đã có bằng chứng chắc chắn ở một phía. Ngược lại, một input có tác động vừa phải nhưng **dễ xác minh với chi phí thấp** có thể là việc nên làm ngay.

## 24. Khoảng tin cậy của một tham số không phải khoảng tin cậy đầy đủ cho lợi nhuận

Giả sử hoàn toàn minh họa: một phép đo ngẫu nhiên **độc lập với bảng kịch bản** báo rằng tham số \(d\) có **khoảng tin cậy 95% từ 1,00% đến 4,00%**. Vì không có kích thước mẫu, variance hay thiết kế thí nghiệm ở đây, hãy xem đó là **thông tin giả định**, không phải CI được tự tính từ dữ liệu bài này.

Giữ mọi input khác tại cơ sở:

\[
\begin{aligned}
\Pi(d=1,0\%)&=20.000(0,01)(0,8)(132.500)-30m
=\boxed{-8,80m},\\
\Pi(d=4,0\%)&=20.000(0,04)(0,8)(132.500)-30m
=\boxed{+54,80m}.
\end{aligned}
\]

Vì hàm \(\Pi(d)\) đơn điệu tăng theo \(d\) trong miền này, **biến đổi khoảng \(d\)** cho một **khoảng lợi nhuận có điều kiện \([-8,80m;54,80m]\)** khi **các input khác xem như cố định và đúng**.

**Không gọi đây là CI 95% cho \(\Pi\) toàn mô hình** nếu \(N,r,k,m,v,F\) cũng không chắc chắn hoặc khoảng \(d\) chưa được xây đúng. Tương tự, không gắn \(\Pr(\Pi<0)=25\%\) từ ba kịch bản vào khoảng CI vừa nêu: chúng là hai cấu trúc bất định khác nhau.

**Điểm quyết định:** mức hòa vốn \(d^*=1,4151\%\) nằm **bên trong** khoảng minh họa \([1\%;4\%]\), nên riêng bằng chứng về \(d\) ở mức này chưa loại trừ khả năng lỗ.

## 25. Một giả định về đo lường có thể phá hỏng toàn bộ sensitivity

Giả sử một A/B test cho thấy **tổng số đơn hoàn tất của toàn nền tảng** tăng từ 10% lên 12,5%: **uplift +2,5pp tổng đơn**. Trong trường hợp đó, \(d=2,5pp\) đã được định nghĩa là **tăng thực của toàn platform**, không phải adoption new-option. Áp \((1-k)\) lần nữa sẽ **double-count cannibalization** và cho lợi nhuận sai.

Ngược lại, nếu báo cáo chỉ cho thấy **2,5% số lượt xem chọn tùy chọn mới**, đó là **adoption của option**, không chứng minh **2,5pp uplift tổng đơn**. Phải đo sự thay thế bằng counterfactual.

Một estimand thực tế có thể thiết kế như:

\[
\Delta_{\mathrm{platform}}
=\mathbb{E}[Y^{\mathrm{all\,completed}}(T=1)]
-\mathbb{E}[Y^{\mathrm{all\,completed}}(T=0)].
\]

Nếu randomized treatment là bật tùy chọn mới cho một nhóm cơ hội đủ điều kiện và control không có tùy chọn, có thể ước lượng uplift tổng platform **trực tiếp**; khi đó cần một **mô hình kinh tế không trừ k lần nữa**, cộng chi phí phục vụ option trên gross option completions đúng phạm vi.

**Sensitivity không cứu được mô hình có định nghĩa estimand sai.** Bước đầu tiên là QA metric và counterfactual, không phải vẽ thêm tornado.

## 26. Cannibalization là giả định về phản thực (counterfactual), không phải nhãn có sẵn

Một giao dịch qua tùy chọn mới **có thể** đã xảy ra ở kênh nhận–trả cũ nếu option mới không tồn tại. Nhưng dữ liệu event thông thường chỉ quan sát:

- Người dùng đã chọn option mới trong treatment.
- Họ có đặt/hoàn thành đơn hay không.
- Lịch sử hành vi trước rollout.
- Số lượng đơn qua kênh cũ thay đổi.

Ta **không quan sát trực tiếp cùng một đơn ở cả hai thế giới** có và không có option mới.

Một A/B experiment theo eligible opportunity/partner/region phù hợp có thể đo **platform-level completed orders**, old-option uptake và new-option uptake theo cùng định nghĩa và maturity. Khi đó, có thể xây ước lượng net lift và mức dịch chuyển, nhưng phải tránh:

- Cross-over/interference giữa khách cùng đối tác hoặc inventory.
- Seasonality/campaign thay đổi trong rollout.
- Self-selection của người chọn option.
- Excluding users sau treatment vì họ không dùng tính năng.
- Nhầm gross adoption với tác động nhân quả lên completed orders.

Nếu không có thiết kế đáng tin, hãy báo \(k=25\%\) là **assumption cần kiểm tra**, không nói là “25% khách chắc chắn chỉ chuyển kênh”.
## 27. Khi mỗi loại đơn có contribution margin khác nhau

Mô hình cơ sở giả định **đơn chuyển từ dịch vụ cũ** và **đơn dùng dịch vụ mới** có cùng contribution chuẩn \(m\) trước phí dịch vụ mới. Nếu business context không như vậy, dùng công thức chi tiết hơn.

Gọi:

- \(m_{\mathrm{new}}\): contribution chuẩn của mỗi đơn hoàn tất qua option mới, **chưa trừ** phí phát sinh \(v\).
- \(m_{\mathrm{old}}\): contribution chuẩn bị mất nếu một đơn dùng option mới thực chất thay thế một đơn theo phương án cũ.
- \(G\): số đơn option mới hoàn tất.
- \(kG\): số đơn option mới **thay thế** đơn cũ (theo counterfactual).

Khi đó:

\[
\boxed{
\Pi
=G\,m_{\mathrm{new}}
-kG\,m_{\mathrm{old}}
-G\,v-F.
}
\]

Khi \(m_{\mathrm{new}}=m_{\mathrm{old}}=m\), công thức trở về:

\[
\Pi=G[(1-k)m-v]-F.
\]

**Không cần đổi mô hình nếu dữ kiện thực sự ủng hộ cùng margin**, nhưng ghi rõ giả định để không che sự khác biệt về take rate, loại tài sản, giá trị giỏ hàng, chi phí hoàn tiền và hỗ trợ.

Ví dụ đơn VIP có margin cao nhưng cần giao tận nơi với chi phí cao, việc dùng một \(m,v\) bình quân trên mọi đơn có thể bỏ qua **sự thay đổi mix theo adoption**. Nên kiểm sensitivity theo phân khúc và tổng hợp về đúng exposure, thay vì cộng tỷ lệ không cùng mẫu số.

## 28. Công suất, ngưỡng và chi phí phi tuyến

Mô hình cơ sở cho \(G=Ndr\) tăng tuyến tính không giới hạn. Trên thực tế:

- **Kho nhận trả** có thể chỉ xử lý 300 đơn/tháng trước khi cần ca thứ hai.
- **Chi phí nhân công** có thể theo block ca, không theo từng đơn lẻ.
- **Dịch vụ quá tải** khiến \(r\) giảm khi \(d\) tăng.
- **Phí giao ngoài giờ** có thể tăng từ 55k lên 95k sau một ngưỡng.
- **Lượng đơn mới** có thể bị giới hạn bởi inventory và tài sản đang thuê.

Ví dụ mô hình mở rộng có capacity \(K\):

\[
G_{\mathrm{served}}=\min(Ndr,K),
\]

và có thể thêm \(F_{\mathrm{extra}}\) nếu \(G>K\). Tuy nhiên không được tự động dùng \(\min(Ndr,K)\) mà bỏ **chi phí/yêu cầu bị từ chối, trải nghiệm khách hoặc spillover**. Cần xác định khách không được phục vụ có tạo chi phí hay chuyển sang hình thức cũ, và đặt hard guards cho safety/SLA.

**Các ngưỡng từ mô hình tuyến tính mục 14–16 chỉ đúng trong miền không có thay đổi cấu trúc chi phí và ràng buộc.** Nếu vùng định mở rộng đã gần giới hạn vận hành, sensitivity cần chạy trên mô hình phi tuyến phù hợp.

## 29. Dependencies và correlation: không mặc định các input độc lập

Bảy tham số không phải bảy đồng xu độc lập:

- \(d\uparrow\) do giảm giá có thể kéo \(m\downarrow\).
- \(d\uparrow\) do campaign mạnh có thể làm \(F\uparrow\) hoặc \(v\uparrow\).
- \(r\downarrow\) khi tài sản cần cho thuê không đủ hoặc đối tác không phản hồi.
- \(k\uparrow\) nếu tiện ích mới chủ yếu hấp dẫn khách vốn đã thuê, dù gross adoption tăng.
- \(N\uparrow\) vì thêm thị trường mới có thể đổi \(m,v,r\) theo vùng.
- \(F\) có thể gắn với quyết định nâng capacity và cải thiện \(r\).

Một Monte Carlo rút từng biến **độc lập** từ low/high một cách tùy tiện có thể tạo tổ hợp **không khả thi** hoặc đánh giá sai tail risk.

Cách làm thực tế:

1. Vẽ **causal/operational dependency map** giữa các input.
2. Kiểm ngày/nhóm nào có cùng lịch sử để ước lượng joint distribution nếu có đủ dữ liệu.
3. Dùng scenario có ràng buộc (ví dụ \(d\) cao kéo \(v\) lên) thay vì tích độc lập.
4. Kiểm rằng biến trong \([0,1]\), counts không âm, chi phí cùng kỳ và capacity không vượt hợp đồng.
5. Gắn nhãn **assumption-driven distribution** nếu xác suất thiếu căn cứ.
6. Làm sensitivity cho **correlation assumption** nếu uncertainty của tail/lỗ ảnh hưởng quyết định.

**Một tập sample số lớn không tự làm mô hình tốt.** Nếu assumptions sai, 100.000 Monte Carlo draws chỉ là 100.000 phép tính dựa trên cấu trúc sai.

## 30. Lợi nhuận kỳ vọng không thay thế chính sách quản lý downside

Trong mô hình ba kịch bản:

- \(E[\Pi]\approx+28,37m\).
- \(\Pr(\Pi<0)=25\%\) theo xác suất giả định.
- Lỗ trong **một** adverse scenario là **−28,282m**.

Nếu nhóm lãnh đạo coi mức lỗ hàng tháng **hơn 20m** là không chấp nhận được khi chưa thử nghiệm, decision policy có thể đặt hard gate:

> “Không full-launch nếu còn kịch bản có cơ sở dẫn tới lỗ trên 20m và chưa có phương án giới hạn mức lỗ/rollback.”

Đó là **risk policy do người chịu trách nhiệm phê duyệt**, không phải kết quả suy trực tiếp từ ML/MAE.

Khi dùng risk measures khác:

- **Value at Risk (VaR)** là một quantile của phân phối loss, với quy ước rõ về tail và xác suất.
- **Expected Shortfall/CVaR** đo bình quân phần tổn thất trong tail theo một định nghĩa chuẩn; cần phân phối phù hợp và đủ dữ liệu.
- **Maximum drawdown/cash exposure** cần chuỗi cashflow và nghĩa vụ tài chính, không thể suy chỉ từ tổng một tháng.
- **Robust/minimax policy** xem xét trường hợp xấu nhất trong tập assumptions, dễ thận trọng quá nếu tập assumptions không hợp lý.

Không tự gọi adverse −28,282m là **VaR 95%** vì bảng này chỉ có ba scenario với xác suất chủ quan. Nếu dùng risk metric, nêu đầy đủ quy tắc tính và giới hạn dữ liệu.

## 31. Có thể quyết định theo nhiều giai đoạn thay vì một lần duy nhất

Có ít nhất ba hướng hành động:

| Phương án | Giá trị cần phân tích | Rủi ro |
| --- | --- | --- |
| **Triển khai rộng ngay** | Full-month \(\Pi\), lợi ích nếu scale đúng, constraints | Fixed cost, rủi ro vận hành và assumption error |
| **Pilot có kiểm soát** | Pilot contribution \(\Pi_{\mathrm{pilot}}\), cost nghiên cứu, EVSI, thời gian đưa kết quả sang thị trường rộng | Pilot không đại diện, cơ chế chọn sample, chậm mở rộng |
| **Không triển khai/hoãn** | Incremental payoff \(0\) trong kỳ, opportunity cost chưa lượng hóa, phí thiết kế có thể đã sunk | Có thể bỏ lỡ nhu cầu thật, đợi lâu làm mất lợi thế |

**Không có sẵn số để tính payoff của pilot**. Ví dụ nếu pilot chỉ chạy 10% traffic, chi phí fixed có thể không giảm còn 10%; và nhân viên dành thời gian học thử vẫn tạo chi phí riêng. Phải có business case pilot độc lập với quy mô, timeline, sample design và khả năng rút kinh nghiệm sang full rollout.

Một quyết định **đảo ngược được** có thể chọn staged rollout với **stop-loss** và learning plan. Quyết định **khó đảo ngược** nên yêu cầu bằng chứng mạnh hơn trước khi rót fixed commitment.

## 32. Giá trị thông tin: nên kiểm giả định nào trước?

Với ba kịch bản hư cấu, **EVPI=7,0705m VND** là upper bound của *chỉ riêng thông tin hoàn hảo* về state trước full-launch/no-launch trong model. Do đó:

- Nếu một báo cáo hoàn hảo giả định có giá **9m VND** và không mang lợi ích khác, chi phí **vượt EVPI**, nên không hợp lý chỉ mua vì khả năng cải thiện quyết định trong model này.
- Một pilot có chi phí nghiên cứu **3m VND** **chưa chắc đáng làm**, vì **EVSI có thể nhỏ hơn 3m**, dù 3m < EVPI.
- Nếu pilot tự tạo contribution, cải thiện quy trình hoặc tránh rủi ro safety, phải định lượng những lợi ích đó riêng — không đánh đồng **value of information** với mọi lợi ích của pilot.
- Nếu việc chờ báo cáo khiến mất mùa kinh doanh, tính **delay cost** vào quyết định.

Ưu tiên thu thập bằng chứng về \(d,k\) không đơn thuần vì hai biến có tornado bar lớn, mà vì chúng **có khả năng đảo quyết định** trong phạm vi chưa chắc chắn. Với \(F,v\), đối soát báo giá/hợp đồng có thể giảm uncertainty nhanh và rẻ hơn nghiên cứu hành vi.

### Quy trình hỏi để chọn nghiên cứu

1. Nếu biết chính xác giả định này, **có kịch bản nào sẽ thay đổi launch/no-launch không?**
2. Có thể đo nó bằng **A/B test, audit, phỏng vấn đối tác, dữ liệu thực hiện** với chi phí/timeline phù hợp không?
3. Cần bao nhiêu **tháng và bao nhiêu quan sát** để phân biệt kết quả qua threshold?
4. Có nguy cơ bị bias vì **lấy mẫu người đã chọn tính năng, không có control** không?
5. Test có làm thay đổi thị trường/đối tác hoặc gây interference không?
6. Nghiên cứu có thể kết thúc **trước điểm không thể đảo ngược** của quyết định không?

## 33. Ràng buộc triển khai: an toàn và trải nghiệm không phải penalty tùy ý

Dù \(\Pi>0\), kế hoạch phải đạt:

- **Thời gian nhận–trả:** tỷ lệ đúng hẹn, thời gian chờ khách.
- **Chất lượng tài sản:** hư hại/thiếu phụ kiện, bàn giao đúng quy trình.
- **Quyền lợi khách/đối tác:** thông tin minh bạch, phí bất ngờ, khả năng khiếu nại.
- **Nhân sự/đối tác:** giới hạn ca, an toàn lao động, lịch kho.
- **Payment/refund:** đối soát tiền thuê, tiền cọc, tiền hoàn.
- **Dữ liệu:** đủ event tracking và ghi nhận actual để biết \(d,r,k\) có thay đổi.
- **Pháp lý và nghĩa vụ:** chính sách dịch vụ, khiếu nại, hợp đồng và quy định địa phương phù hợp.

**Không dùng “lãi +23m” để bỏ qua một guardrail nghiêm trọng.** Các tiêu chí bắt buộc nên là hard constraints, không tùy ý quy đổi thành VND để đánh đổi.

Nếu thử nghiệm và có vấn đề nghiêm trọng, policy cần đường **dừng/rollback, thông báo khách/đối tác và phục hồi** rõ ràng.

## 34. Dữ liệu đầu vào: nguồn nào xác minh tham số nào?

| Input | Nguồn đo thực tế có thể dùng | Lỗi thường gặp |
| --- | --- | --- |
| \(N\) | Eligibility ledger, exposure events, traffic logs | Một user có nhiều exposures; ghi thiếu event |
| \(d\) | New-option request ID / eligible exposure, A/B treatment option uptake | Self-selection, mẫu số bị đổi, nhầm gross adoption với net uplift |
| \(r\) | Finalized new-option completions / valid new-option requests | Outcome chưa mature; hủy bị gán sai |
| \(k\) | Randomized platform-wide completed orders, old vs new option mix | Dùng “khách cũ chọn option mới” như counterfactual đã chứng minh |
| \(m\) | Contribution ledger và refunds, net take rate theo kênh | Lấy GBV hay doanh thu gộp làm margin |
| \(v\) | Vendor invoice, partner handling, pickup/dropoff cost | Chỉ tính trên đơn net-new, bỏ costs of cannibalized orders |
| \(F\) | Signed contracts, staffing, setup amortization đúng kỳ | Bỏ qua cost ẩn hoặc cộng sunk costs hiện hữu |

**Mỗi nguồn phải có** `data_as_of`, `source_quality`, grain, currency, version và nghĩa nghiệp vụ. Nếu một kênh trả tổng invoice tuần nhưng uplift được tính theo tháng, cần quy tắc quy đổi và đối soát đúng kỳ, không nhân số tiền theo số dòng khi join.

## 35. Contract tính toán để hỗ trợ quyết định tái lập được

Một bản decision model tốt có cấu trúc dữ liệu tối thiểu:

| Field | Dạng/kỳ vọng | Ý nghĩa |
| --- | --- | --- |
| `scenario_id` | unique | Không đánh tráo assumptions giữa kịch bản |
| `model_version` | string | Khóa công thức và phạm vi |
| `effective_month` | local month | Tháng thuộc kế hoạch |
| `eligible_opportunities` | \(\ge0\) | \(N\) |
| `option_request_rate` | \([0,1]\) | \(d\) |
| `option_completion_rate` | \([0,1]\) | \(r\) |
| `cannibalization_share` | \([0,1]\) | \(k\) |
| `margin_per_net_new_vnd` | VND/đơn | \(m\) |
| `variable_cost_per_gross_option_vnd` | VND/đơn | \(v\) |
| `incremental_fixed_cost_vnd` | VND/tháng | \(F\) |
| `evidence_source` | type/version/time | Thực đo / ước lượng / giả định |
| `gross_completed_option` | computed | \(G=Ndr\) |
| `net_new_completed` | computed | \(Q=G(1-k)\) |
| `incremental_contribution_vnd` | computed | \(\Pi=Qm-Gv-F\) |
| `breakeven_flag` | bool | \(\Pi\ge0\), không thay thế guardrails |
| `quality_status` | PASS/PENDING/FAIL | Chặn việc publish nếu nguồn sai |
| `decision_owner` | named function/team | Người phê duyệt, override và audit |

**Không có input nguồn** nên các số được tính trong bài chỉ có nhãn **SCENARIO/ASSUMPTION**. Nếu sau này có actual cost, phải tách cột **`modeled_incremental_profit`** và **`observed_finance_actual`**; không ghi đè hồi tố mà không version.
## 36. Python/pandas: dựng mô hình lợi nhuận tự chứa

Các đoạn mã Python từ mục 36 đến 41 chạy **tuần tự trong cùng phiên**, cần Python 3, NumPy, pandas. Không sử dụng bất kỳ dữ liệu hệ thống thật nào.

~~~python
import math
import numpy as np
import pandas as pd

BASE = {
    "N": 20_000,
    "d": .025,
    "r": .80,
    "k": .25,
    "m": 250_000,
    "v": 55_000,
    "F": 30_000_000,
}

def evaluate(p):
    required = {"N","d","r","k","m","v","F"}
    if set(p) != required:
        raise ValueError("Expected exactly N,d,r,k,m,v,F")

    N,d,r,k,m,v,F = [
        float(p[key]) for key in ("N","d","r","k","m","v","F")
    ]
    if not np.isfinite([N,d,r,k,m,v,F]).all():
        raise ValueError("Nonfinite scenario inputs")
    if N < 0 or m < 0 or v < 0 or F < 0:
        raise ValueError("Negative exposure/cost")
    if not (0 <= d <= 1 and 0 <= r <= 1 and 0 <= k <= 1):
        raise ValueError("Rate outside [0,1]")

    requests = N*d
    gross_completed = requests*r
    net_new_completed = gross_completed*(1-k)
    contribution = net_new_completed*m
    variable_cost = gross_completed*v
    profit = contribution-variable_cost-F
    return {
        "requests": requests,
        "gross_completed": gross_completed,
        "net_new_completed": net_new_completed,
        "contribution_vnd": contribution,
        "variable_cost_vnd": variable_cost,
        "fixed_cost_vnd": F,
        "net_contribution_per_gross_vnd": (1-k)*m-v,
        "profit_vnd": profit,
    }

base_result = evaluate(BASE)
assert base_result["requests"] == 500
assert base_result["gross_completed"] == 400
assert base_result["net_new_completed"] == 300
assert base_result["contribution_vnd"] == 75_000_000
assert base_result["variable_cost_vnd"] == 22_000_000
assert base_result["fixed_cost_vnd"] == 30_000_000
assert base_result["net_contribution_per_gross_vnd"] == 132_500
assert base_result["profit_vnd"] == 23_000_000
print("Base-case profit bridge:",base_result)
~~~

**Mã đúng công thức không chứng minh \(d,k,m\) đã được đo đúng**. Phải phân biệt `profit_vnd` modeled với actual P&L. Không launch có \(\Pi=0\) **tăng thêm** so với business-as-usual, không phải tổng lợi nhuận doanh nghiệp bằng 0.

## 37. Python: one-way ranges và tornado chart

~~~python
RANGES = {
    "N": (18_000,22_000),
    "d": (.015,.035),
    "r": (.70,.90),
    "k": (.15,.40),
    "m": (220_000,280_000),
    "v": (45_000,70_000),
    "F": (25_000_000,40_000_000),
}
rows = []
for key,(lo,hi) in RANGES.items():
    low_profit = evaluate({**BASE,key:lo})["profit_vnd"]
    high_profit = evaluate({**BASE,key:hi})["profit_vnd"]
    rows.append({
        "parameter":key,
        "input_low":lo,
        "input_base":BASE[key],
        "input_high":hi,
        "profit_low_vnd":low_profit,
        "profit_base_vnd":base_result["profit_vnd"],
        "profit_high_vnd":high_profit,
        "span_vnd":abs(high_profit-low_profit)
    })
one_way = pd.DataFrame(rows).sort_values(
    "span_vnd",ascending=False
).reset_index(drop=True)

expected_one_way = {
    "d": (1_800_000,44_200_000),
    "k": (33_000_000,8_000_000),
    "m": (14_000_000,32_000_000),
    "F": (28_000_000,13_000_000),
    "r": (16_375_000,29_625_000),
    "N": (17_700_000,28_300_000),
    "v": (27_000_000,17_000_000),
}
assert one_way["parameter"].tolist() == [
    "d","k","m","F","r","N","v"
]
for _,row in one_way.iterrows():
    low_expected,high_expected = expected_one_way[row["parameter"]]
    assert np.isclose(row["profit_low_vnd"],low_expected)
    assert np.isclose(row["profit_high_vnd"],high_expected)

print(one_way.to_string(index=False))

# Optional visualization: lines are analyst-chosen assumption ranges,
# NOT confidence intervals.
import matplotlib.pyplot as plt
fig,ax = plt.subplots(figsize=(9,5))
for i,row in one_way.iterrows():
    left = min(row["profit_low_vnd"],row["profit_high_vnd"])/1e6
    right = max(row["profit_low_vnd"],row["profit_high_vnd"])/1e6
    ax.hlines(i,left,right,linewidth=7)
    ax.plot([left,right],[i,i],marker="o",linestyle="None")
ax.axvline(23,linestyle="--")
ax.axvline(0,linestyle=":")
ax.set_yticks(range(len(one_way)),one_way["parameter"].tolist())
ax.invert_yaxis()
ax.set_xlabel("Incremental profit, million VND/month")
ax.set_title("One-way sensitivity: assumed low/high ranges")
ax.grid(axis="x",alpha=.2)
fig.tight_layout()
plt.show()
~~~

Vạch đứng **23m** là base, vạch **0** là break-even; chỉ ra các giá trị low/high và chiều thay đổi. **Tornado bar không cho xác suất xảy ra**, chỉ phụ thuộc phạm vi low/high đã chọn.

## 38. Python: giải các điểm hòa vốn có điều kiện

~~~python
N,d,r,k,m,v,F = [
    BASE[x] for x in ("N","d","r","k","m","v","F")
]
G = N*d*r
b = (1-k)*m-v
assert G == 400 and b == 132_500

if G <= 0 or b <= 0 or m <= 0 or (1-k) <= 0:
    raise ValueError("Break-even formulas need feasible domain")

d_star = F/(N*r*b)
k_star = 1-(v+F/G)/m
r_star = F/(N*d*b)
N_star = F/(d*r*b)
m_star = (v+F/G)/(1-k)
v_star = (1-k)*m-F/G
F_star = G*b

assert np.isclose(d_star,.014150943396226415)
assert np.isclose(k_star,.48)
assert np.isclose(r_star,.4528301886792453)
assert np.isclose(N_star,11320.75471698113)
assert np.isclose(m_star,173333.33333333334)
assert np.isclose(v_star,112500)
assert np.isclose(F_star,53_000_000)

assert np.isclose(
    evaluate({**BASE,"d":d_star})["profit_vnd"],0,atol=1e-6
)
assert np.isclose(
    evaluate({**BASE,"k":k_star})["profit_vnd"],0,atol=1e-6
)
print({
    "d_min_rate":d_star,
    "k_max_share":k_star,
    "r_min_rate":r_star,
    "N_min_integer":math.ceil(N_star),
    "m_min_vnd":m_star,
    "v_max_vnd":v_star,
    "F_max_vnd":F_star,
})
~~~

**Các điểm hòa vốn không phải target để cải thiện KPI bằng mọi giá.** Ví dụ đẩy \(d\) bằng giảm giá có thể làm \(m\) thay đổi; khi đó cần chạy joint model chứ không chỉ kiểm \(d>d^*\).

## 39. Python: ma trận hai biến và kiểm lỗi cộng tác động

~~~python
d_values = [0.01,0.015,0.025,0.035]
k_values = [0.15,0.25,0.40]

matrix = pd.DataFrame(
    index=k_values,columns=d_values,dtype=float
)
for k_case in k_values:
    for d_case in d_values:
        matrix.loc[k_case,d_case] = evaluate({
            **BASE,"d":d_case,"k":k_case
        })["profit_vnd"]/1e6

matrix.index.name = "cannibalization_k"
matrix.columns.name = "option_adoption_d"

assert np.allclose(matrix.to_numpy(),[
    [-4.8,7.8,33,58.2],
    [-8.8,1.8,23,44.2],
    [-14.8,-7.2,8,23.2],
])

oneway_d = evaluate({**BASE,"d":.015})["profit_vnd"]/1e6
oneway_k = evaluate({**BASE,"k":.40})["profit_vnd"]/1e6
wrong_additive = 23+(oneway_d-23)+(oneway_k-23)
correct_joint = matrix.loc[.40,.015]

assert np.isclose(oneway_d,1.8)
assert np.isclose(oneway_k,8.0)
assert np.isclose(wrong_additive,-13.2)
assert np.isclose(correct_joint,-7.2)
print(matrix)
print("Wrong one-way sum:",wrong_additive)
print("Correct joint:",correct_joint)
~~~

**Chú ý:** với hai input thay đồng thời, biểu thức chứa tương tác \(d\times k\). Kết quả đúng **−7,2m** ở \(d=1,5\%,k=40\%\) chứ không phải **−13,2m** do cộng các tác động one-way.
## 40. Python: ba kịch bản phối hợp, expected profit và EVPI

~~~python
SCENARIOS = [
    {
        "name":"Than_trong","probability":.25,
        "N":18_000,"d":.015,"r":.70,"k":.40,
        "m":220_000,"v":70_000,"F":40_000_000
    },
    {
        "name":"Co_so","probability":.50,
        **BASE
    },
    {
        "name":"Thuan_loi","probability":.25,
        "N":22_000,"d":.035,"r":.85,"k":.15,
        "m":270_000,"v":45_000,"F":25_000_000
    }
]

scenario_rows = []
for case in SCENARIOS:
    params = {key:case[key] for key in BASE}
    result = evaluate(params)
    scenario_rows.append({
        "scenario":case["name"],
        "probability":case["probability"],
        "gross_completed":result["gross_completed"],
        "net_new_completed":result["net_new_completed"],
        "incremental_profit_vnd":result["profit_vnd"],
    })

cases = pd.DataFrame(scenario_rows)
assert np.isclose(cases["probability"].sum(),1)
assert np.allclose(
    cases["gross_completed"].to_numpy(),[189,400,654.5]
)
assert np.allclose(
    cases["net_new_completed"].to_numpy(),
    [113.4,300,556.325]
)
assert np.allclose(
    cases["incremental_profit_vnd"].to_numpy(),
    [-28_282_000,23_000_000,95_755_250]
)

profit = cases["incremental_profit_vnd"].to_numpy()
prob = cases["probability"].to_numpy()
expected_profit = float(np.dot(prob,profit))
with_perfect_information = float(
    np.dot(prob,np.maximum(profit,0))
)
without_perfect_information = max(0,expected_profit)
EVPI = with_perfect_information-without_perfect_information
prob_loss = float(prob[profit<0].sum())

assert np.isclose(expected_profit,28_368_312.5)
assert np.isclose(with_perfect_information,35_438_812.5)
assert np.isclose(EVPI,7_070_500)
assert np.isclose(prob_loss,.25)

print(cases)
print({
    "expected_profit_vnd":expected_profit,
    "EV_with_perfect_info_vnd":with_perfect_information,
    "EVPI_vnd":EVPI,
    "P_loss_under_assumed_scenarios":prob_loss
})
~~~

**Các xác suất là giả định do người phân tích đặt**, không phải tần suất thực tế đã xác minh. Không dùng expected profit **+28,3683125m** hay **EVPI 7,0705m** để ghi vào sổ Finance hoặc tự động ra quyết định full rollout.

## 41. Python: mô phỏng đúng loại bất định và khoảng nhạy có điều kiện

Mô phỏng dưới đây chỉ rút **một trong ba trạng thái với xác suất giả định**. Nó giữ nguyên quan hệ giữa các input bên trong mỗi trạng thái, không bốc N/d/r/k/m/v/F độc lập.

~~~python
rng = np.random.default_rng(seed=20261215)
n_draws = 100_000
states = rng.choice(
    len(cases),size=n_draws,p=prob
)
simulated_profit = profit[states]

mean_mc = float(simulated_profit.mean())
prob_negative_mc = float((simulated_profit < 0).mean())

# Sanity tolerances reflect Monte Carlo randomness, not formal CI.
assert abs(mean_mc-expected_profit) < 1_000_000
assert abs(prob_negative_mc-.25) < .02

# Hypothetical 1%-4% interval of d ONLY; all other inputs fixed:
conditional_profit_endpoints = [
    evaluate({**BASE,"d":.01})["profit_vnd"],
    evaluate({**BASE,"d":.04})["profit_vnd"]
]
assert np.allclose(
    conditional_profit_endpoints,[-8_800_000,54_800_000]
)

print("Monte Carlo E[profit]:",mean_mc)
print("Monte Carlo P(loss), assumed mixture:",prob_negative_mc)
print("Conditional profit endpoints for d:",conditional_profit_endpoints)
~~~

**Monte Carlo không thêm chứng cứ** cho 3 xác suất đã đặt. Tương tự, \([-8,8m;54,8m]\) là khoảng profit khi chỉ thay \(d\), **không** là confidence interval toàn model nếu sáu input còn lại không chắc chắn. Trong môi trường có dữ liệu thật, cần phân phối joint được kiểm chứng và đánh giá model misspecification/tail.

## 42. R (base R): tính lại cầu nối lợi nhuận và one-way sensitivity

Đoạn code R **tự chứa**, chạy được bằng base R, không sử dụng package ngoài.

~~~r
base <- list(
  N=20000,d=.025,r=.80,k=.25,
  m=250000,v=55000,F=30000000
)

evaluate <- function(x) {
  N <- x$N; d <- x$d; r <- x$r; k <- x$k
  m <- x$m; v <- x$v; F <- x$F
  stopifnot(
    all(is.finite(unlist(x))),
    N>=0,m>=0,v>=0,F>=0,
    d>=0,d<=1,r>=0,r<=1,k>=0,k<=1
  )
  requests <- N*d
  gross <- requests*r
  net_new <- gross*(1-k)
  contribution <- net_new*m
  variable_cost <- gross*v
  profit <- contribution-variable_cost-F
  c(
    requests=requests,
    gross_completed=gross,
    net_new_completed=net_new,
    contribution_vnd=contribution,
    variable_cost_vnd=variable_cost,
    fixed_cost_vnd=F,
    incremental_profit_vnd=profit
  )
}

b <- evaluate(base)
stopifnot(
  b["requests"]==500,
  b["gross_completed"]==400,
  b["net_new_completed"]==300,
  b["contribution_vnd"]==75000000,
  b["variable_cost_vnd"]==22000000,
  b["incremental_profit_vnd"]==23000000
)

range <- list(
  N=c(18000,22000),
  d=c(.015,.035),
  r=c(.70,.90),
  k=c(.15,.40),
  m=c(220000,280000),
  v=c(45000,70000),
  F=c(25000000,40000000)
)

one_way <- do.call(rbind,lapply(names(range),function(key) {
  lo <- base; hi <- base
  lo[[key]] <- range[[key]][1]
  hi[[key]] <- range[[key]][2]
  vlow <- unname(evaluate(lo)["incremental_profit_vnd"])
  vhigh <- unname(evaluate(hi)["incremental_profit_vnd"])
  data.frame(
    parameter=key,low_vnd=vlow,high_vnd=vhigh,
    span_vnd=abs(vhigh-vlow)
  )
}))
one_way <- one_way[order(
  -one_way$span_vnd
),]
rownames(one_way) <- NULL
stopifnot(identical(
  one_way$parameter,c("d","k","m","F","r","N","v")
))
stopifnot(isTRUE(all.equal(
  one_way$span_vnd,
  c(42400000,25000000,18000000,15000000,
    13250000,10600000,10000000)
)))
print(one_way)
~~~

Giải thích: R chỉ xử lý dữ liệu đã được tạo cho bài học; không có phép đo `d,k` thật. Nếu các input dùng đơn vị “triệu” nhưng vẫn nhân với \(m,v\) theo VND, kết quả sẽ sai hàng triệu lần.

## 43. R: threshold, ma trận hai biến, kịch bản và EVPI

Đoạn tiếp theo tiếp tục dùng `base` và `evaluate` ở mục 42.

~~~r
N <- base$N; d <- base$d; r <- base$r
k <- base$k; m <- base$m; v <- base$v; F <- base$F
G <- N*d*r
net_per_gross <- (1-k)*m-v

d_star <- F/(N*r*net_per_gross)
k_star <- 1-(v+F/G)/m
F_star <- G*net_per_gross
r_star <- F/(N*d*net_per_gross)

stopifnot(
  isTRUE(all.equal(d_star,0.014150943396226415)),
  isTRUE(all.equal(k_star,0.48)),
  F_star==53000000,
  isTRUE(all.equal(r_star,0.4528301886792453))
)

d_values <- c(.01,.015,.025,.035)
k_values <- c(.15,.25,.40)
matrix_profit_m <- matrix(
  NA_real_,nrow=length(k_values),ncol=length(d_values)
)
for (i in seq_along(k_values)) {
  for (j in seq_along(d_values)) {
    x <- base
    x$k <- k_values[i]
    x$d <- d_values[j]
    matrix_profit_m[i,j] <- unname(
      evaluate(x)["incremental_profit_vnd"]
    )/1e6
  }
}
stopifnot(isTRUE(all.equal(
  unname(matrix_profit_m),
  matrix(c(-4.8,-8.8,-14.8,
           7.8,1.8,-7.2,
           33,23,8,
           58.2,44.2,23.2),nrow=3,ncol=4)
)))
rownames(matrix_profit_m) <- paste0("k=",k_values)
colnames(matrix_profit_m) <- paste0("d=",d_values)
print(matrix_profit_m)

adverse <- list(
  N=18000,d=.015,r=.70,k=.40,
  m=220000,v=70000,F=40000000
)
favorable <- list(
  N=22000,d=.035,r=.85,k=.15,
  m=270000,v=45000,F=25000000
)
state_prob <- c(.25,.50,.25)
state_profit <- c(
  evaluate(adverse)["incremental_profit_vnd"],
  evaluate(base)["incremental_profit_vnd"],
  evaluate(favorable)["incremental_profit_vnd"]
)
expected_profit <- sum(state_prob*state_profit)
perfect_info_payoff <- sum(state_prob*pmax(0,state_profit))
evpi <- perfect_info_payoff-max(0,expected_profit)

stopifnot(
  isTRUE(all.equal(
    unname(state_profit),
    c(-28282000,23000000,95755250)
  )),
  isTRUE(all.equal(expected_profit,28368312.5)),
  isTRUE(all.equal(perfect_info_payoff,35438812.5)),
  isTRUE(all.equal(evpi,7070500))
)
print(list(
  break_even_d=d_star,break_even_k=k_star,
  matrix_profit_m=matrix_profit_m,
  expected_profit=expected_profit,EVPI=evpi
))
~~~

**Với R**, `matrix(...,nrow=3)` lấp theo **cột**, nên vector kỳ vọng được ghi theo thứ tự của các cột \(d\). Không đổi `byrow` tùy ý vì có thể làm kiểm đối soát một ma trận hai chiều sai.
## 44. PostgreSQL: tái lập lợi nhuận ba kịch bản từ `VALUES`

Truy vấn **PostgreSQL tự chứa**, không đọc bảng production. Dùng `numeric` để không tự làm mất phần lẻ số đơn hoàn tất kỳ vọng.

~~~sql
WITH scenarios (
    scenario, scenario_probability,
    n, d, r, k, m, v, f
) AS (
    VALUES
      (
        'Than_trong', 0.25::numeric,
        18000::numeric,0.015::numeric,0.70::numeric,
        0.40::numeric,220000::numeric,70000::numeric,
        40000000::numeric
      ),
      (
        'Co_so',0.50::numeric,
        20000::numeric,0.025::numeric,0.80::numeric,
        0.25::numeric,250000::numeric,55000::numeric,
        30000000::numeric
      ),
      (
        'Thuan_loi',0.25::numeric,
        22000::numeric,0.035::numeric,0.85::numeric,
        0.15::numeric,270000::numeric,45000::numeric,
        25000000::numeric
      )
),
bridges AS (
    SELECT
      scenario,scenario_probability,
      n*d AS option_requests,
      n*d*r AS gross_completed_option,
      n*d*r*(1-k) AS net_new_completed,
      n*d*r*(1-k)*m AS incremental_margin_vnd,
      n*d*r*v AS new_option_variable_cost_vnd,
      f AS incremental_fixed_cost_vnd,
      n*d*r*((1-k)*m-v)-f AS profit_vnd
    FROM scenarios
)
SELECT
    scenario,
    scenario_probability,
    option_requests,
    gross_completed_option,
    net_new_completed,
    incremental_margin_vnd,
    new_option_variable_cost_vnd,
    incremental_fixed_cost_vnd,
    profit_vnd,
    ROUND(profit_vnd/1000000,5) AS profit_million_vnd
FROM bridges
ORDER BY
  CASE scenario
    WHEN 'Than_trong' THEN 1
    WHEN 'Co_so' THEN 2
    ELSE 3
  END;
~~~

Đầu ra kỳ vọng:

| Kịch bản | Option requests | Gross completed | Net-new completed | Margin VND | Option variable cost VND | Fixed VND | Incremental profit VND |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Thận trọng | **270** | **189** | **113,4** | **24.948.000** | **13.230.000** | **40.000.000** | **−28.282.000** |
| Cơ sở | **500** | **400** | **300** | **75.000.000** | **22.000.000** | **30.000.000** | **+23.000.000** |
| Thuận lợi | **770** | **654,5** | **556,325** | **150.207.750** | **29.452.500** | **25.000.000** | **+95.755.250** |

**Đừng dùng `ROUND(gross_completed_option)` trước khi tính contribution**: đây là kỳ vọng số lượng, không phải dữ liệu giao dịch thực. Với actual ledger, số đơn phải nguyên và có ID; với scenario model, phần lẻ trong kỳ vọng là hợp lệ.

## 45. PostgreSQL: one-way sensitivity bằng cùng mô hình có kiểm soát

Đây là truy vấn độc lập trên `VALUES`. Mỗi input được thay **một lần** bằng low/high; phần còn lại lấy từ CTE `base`. Đầu ra 14 dòng, có thể dùng để dựng tornado chart.

~~~sql
WITH base (n,d,r,k,m,v,f) AS (
  VALUES (
    20000::numeric,0.025::numeric,0.80::numeric,
    0.25::numeric,250000::numeric,55000::numeric,
    30000000::numeric
  )
),
bounds (parameter,low_value,high_value) AS (
  VALUES
    ('N',18000::numeric,22000::numeric),
    ('d',0.015::numeric,0.035::numeric),
    ('r',0.70::numeric,0.90::numeric),
    ('k',0.15::numeric,0.40::numeric),
    ('m',220000::numeric,280000::numeric),
    ('v',45000::numeric,70000::numeric),
    ('F',25000000::numeric,40000000::numeric)
),
scenarios AS (
  SELECT
    b.parameter,
    v.band,
    CASE WHEN b.parameter='N' THEN v.value ELSE p.n END AS n,
    CASE WHEN b.parameter='d' THEN v.value ELSE p.d END AS d,
    CASE WHEN b.parameter='r' THEN v.value ELSE p.r END AS r,
    CASE WHEN b.parameter='k' THEN v.value ELSE p.k END AS k,
    CASE WHEN b.parameter='m' THEN v.value ELSE p.m END AS m,
    CASE WHEN b.parameter='v' THEN v.value ELSE p.v END AS v,
    CASE WHEN b.parameter='F' THEN v.value ELSE p.f END AS f
  FROM base AS p
  CROSS JOIN bounds AS b
  CROSS JOIN LATERAL (
    VALUES ('low',b.low_value),('high',b.high_value)
  ) AS v(band,value)
)
SELECT
  parameter,band,
  ROUND(
    (n*d*r*((1-k)*m-v)-f)/1000000,5
  ) AS incremental_profit_million_vnd
FROM scenarios
ORDER BY
  CASE parameter
    WHEN 'd' THEN 1 WHEN 'k' THEN 2
    WHEN 'm' THEN 3 WHEN 'F' THEN 4
    WHEN 'r' THEN 5 WHEN 'N' THEN 6
    ELSE 7
  END,
  CASE band WHEN 'low' THEN 1 ELSE 2 END;
~~~

Truy vấn phải tạo các cặp \(\Pi_{\rm low},\Pi_{\rm high}\) đúng bảng mục 10: \(d\) 1,8/44,2; \(k\) 33/8; \(m\) 14/32; \(F\) 28/13; \(r\) 16,375/29,625; \(N\) 17,7/28,3; \(v\) 27/17 (triệu VND).

**Cẩn trọng với SQL type:** dùng `numeric` cho rate, tránh tính sai do chia nguyên. Mọi `JOIN` với nguồn cost/booking thật phải được tổng hợp về **cùng grain trước**, không join nhiều bảng raw rồi tổng tiền.

## 46. PostgreSQL: ma trận hai biến và EVPI theo xác suất giả định

Truy vấn **two-way sensitivity** với \(d\) theo cột, \(k\) theo hàng, số VND đổi sang triệu ở bước cuối:

~~~sql
WITH uptake (d) AS (
  VALUES
    (0.01::numeric),
    (0.015::numeric),
    (0.025::numeric),
    (0.035::numeric)
),
cannibalization (k) AS (
  VALUES
    (0.15::numeric),
    (0.25::numeric),
    (0.40::numeric)
)
SELECT
  k,d,
  ROUND(
    (
      20000::numeric*d*0.8::numeric
      *((1-k)*250000::numeric-55000::numeric)
      -30000000::numeric
    )/1000000,2
  ) AS profit_million_vnd
FROM cannibalization
CROSS JOIN uptake
ORDER BY k,d;
~~~

Kỳ vọng 12 ô:

- \(k=15\%\): **−4,8; +7,8; +33; +58,2m**.
- \(k=25\%\): **−8,8; +1,8; +23; +44,2m**.
- \(k=40\%\): **−14,8; −7,2; +8; +23,2m**.

Một truy vấn độc lập tính **expected payoff** và **EVPI** từ ba outcomes giả định:

~~~sql
WITH states (scenario,probability,profit_vnd) AS (
  VALUES
    ('Than_trong',0.25::numeric,-28282000::numeric),
    ('Co_so',0.50::numeric,23000000::numeric),
    ('Thuan_loi',0.25::numeric,95755250::numeric)
),
summary AS (
  SELECT
    SUM(probability) AS total_probability,
    SUM(probability*profit_vnd) AS expected_launch_profit,
    SUM(probability*GREATEST(profit_vnd,0))
        AS expected_profit_with_perfect_info,
    SUM(probability) FILTER (WHERE profit_vnd < 0)
        AS assumed_probability_loss
  FROM states
)
SELECT
  total_probability,
  expected_launch_profit,
  expected_profit_with_perfect_info,
  expected_profit_with_perfect_info
    -GREATEST(expected_launch_profit,0)
      AS evpi_vnd,
  assumed_probability_loss
FROM summary;
~~~

Đầu ra:

\[
\boxed{
E[\Pi]=28.368.312,5\ \mathrm{VND};
\quad
EVPI=7.070.500\ \mathrm{VND};
\quad
\Pr(\Pi<0)=0,25.
}
\]

**Chính xác số học** không có nghĩa các xác suất kịch bản đã được hiệu chỉnh. Nếu xác suất thuộc assumptions cần làm sensitivity theo chính chúng (ví dụ chuyển trọng số từ kịch bản thuận lợi sang thận trọng), EVPI sẽ đổi.

## 47. Mẫu memo hỗ trợ quyết định cho Product, Finance và Operations

> **Quyết định:** Có nên mở rộng tùy chọn nhận–trả linh hoạt tại một khu vực cho tháng 01/2027, so với duy trì cách vận hành hiện tại?  
> **Đầu vào:** 20.000 cơ hội đủ điều kiện, option uptake 2,5%, completion 80%, cannibalization 25%, contribution margin net-new 250k VND/đơn, option variable cost 55k VND trên mọi gross completed new-option order, fixed incremental cost 30m VND/tháng. Tất cả là **giả định hư cấu**, chưa có số A/B hoặc ledger để xác nhận.  
> **Kết quả cơ sở:** 500 yêu cầu, 400 hoàn tất dùng option mới, trong đó 300 là net-new; đóng góp +75m, chi phí biến đổi −22m và fixed −30m, **incremental profit +23m VND/tháng**.  
> **Độ nhạy:** Nếu thay một đầu vào trên các khoảng minh họa, uptake \(d\) ảnh hưởng mạnh nhất (lợi nhuận **1,8–44,2m**), sau đó cannibalization \(k\) (**8–33m**). Ngưỡng hòa vốn là \(d^*\approx1,4151\%\), \(k^*=48\%\), fixed cost tối đa **53m** nếu giữ các đầu vào khác cơ sở. Hai chiều \(d=1,5\%,k=40\%\) cho **−7,2m** dù từng low one-way vẫn dương.  
> **Joint scenarios:** Thận trọng **−28,282m**, cơ sở **+23m**, thuận lợi **+95,75525m**. Nếu **chủ quan** gán xác suất 25/50/25%, expected incremental profit **+28,3683125m**, probability of modeled loss **25%**, EVPI **7,0705m**. Các xác suất và EVPI không phải bằng chứng thực tế/đã được chứng minh.  
> **Khuyến nghị:** **Chưa full-launch chỉ dựa vào số cơ sở.** Đề xuất xác nhận hợp đồng F/v, triển khai pilot hoặc thí nghiệm phù hợp để ước lượng net platform effect và cannibalization; có controls về exposure, completion maturity, mix, cost ledger và ảnh hưởng đến đối tác. Tune decision threshold trên dữ liệu phù hợp; quyết định rollout theo **lower-bound evidence, risk tolerance, giới hạn công suất và guardrails**, không chỉ kỳ vọng dương.  
> **Điều kiện dừng/giám sát:** Pause/rollback nếu thiếu event, fulfillment giảm, SLA vi phạm, tổng chi phí ngoài giả định hoặc có tác động nghiêm trọng lên khách/đối tác. Sau pilot, cập nhật sensitivity với confidence/uncertainty thật, không giữ nguyên prior chủ quan mà không ghi version.

### Câu ngắn để đưa vào slide quyết định

**“Lãi cơ sở +23m VND chỉ đúng nếu các giả định đầu vào đủ gần thực tế. Uptake và cannibalization có thể đảo dấu quyết định khi cùng thay đổi; cần kiểm nghiệm các giả định chi phối trước khi chịu chi phí mở rộng không dễ thu hồi.”**

## 48. Các sai lầm thường gặp và cách sửa

| Sai lầm | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Kết quả base +23m ⇒ chắc chắn launch | Không xét uncertainty và downside | Threshold + scenarios + guardrails |
| Xem 400 đơn new-option là 400 đơn net-new | Không xét cannibalization | \(Q=G(1-k)=300\) |
| Chỉ trừ \(v\) của 300 đơn net-new | 400 đơn đều cần vận hành option | \(Gv=400\times55k\) |
| Dùng uplift total platform rồi trừ k nữa | Double-count cannibalization | Chốt estimand; tính platform-wide A/B net uplift trực tiếp |
| Kết quả pilot gross adoption là tăng trưởng causal | Self-selection và substitution | Control group/ITT |
| Gọi 75m là doanh thu GBV | Margin bị lẫn gross transaction | Contribution ledger |
| So 30m fixed của tháng với 250k margin nhưng ghi 30 (không đơn vị) | Lẫn triệu với VND | Cùng unit trong công thức |
| Dùng 23m × 12 làm annual profit chắc chắn | Mùa vụ, fixed setup và cost/capacity khác | Horizon và cohort từng kỳ |
| Dùng one-way low/high như khoảng CI95% | Khoảng do người phân tích chọn | Gắn rõ “assumed sensitivity range” |
| Mỗi input low cho \(\Pi>0\) ⇒ joint luôn >0 | Interactions giữa d/k/r/m | Two-way và coherent scenarios |
| Cộng tác động one-way thành joint chính xác | Cross-product terms | Recalculate original formula |
| Tornado xếp d lớn ⇒ d là yếu tố bất định nhất | Bar phụ thuộc range tùy chọn | Ghi source/range confidence |
| Bỏ qua k vì khó đo | Chưa biết có thể khiến net-new nhỏ | Thiết kế counterfactual audit/test |
| Lấy mẫu chỉ những người đã dùng new option | Selection bias | Random eligible population, ITT |
| Không mature các đơn hủy/hoàn tiền | Completion/margin bị đánh giá cao | As-of lag, final outcome gate |
| Ghép cost invoice với raw orders nhiều–nhiều | Nhân chi phí | Aggregate đúng grain |
| Chỉ có một tỉnh nhưng khuyến nghị toàn quốc | Mismatch mix/contract | Segment sensitivity và pilot đại diện |
| Dùng \(d=3,5\%\) và m cao/v thấp như scenario “chắc chắn” | Correlation không kiểm chứng | Joint scenarios có logic |
| Rút Monte Carlo độc lập mọi input | Tổ hợp không khả thi | Model dependencies, validate joint distribution |
| 100k draws ⇒ confidence cao | Simulation precision != model validity | Stress assumptions và evidence |
| EVPI 7,0705m ⇒ pilot chắc đáng giá 7,0705m | Perfect info là upper bound | Tính EVSI, cost/delay và external validity |
| 25% scenario probability ⇒ measured risk | Gán xác suất chủ quan | Ghi prior/source, sensitivity prior |
| \(\Pi>0\) ⇒ được phép bỏ SLA/safety | Safety không thể đánh đổi tùy ý | Hard constraints |
| Ngưỡng d* luôn cố định 1,4151% | k,m,v,F,N,r có thể thay | Conditional threshold, rerun |
| Chọn k=0 vì model ra lợi nhuận cao | Tối ưu trên giả định không chứng cứ | Confirm substitution effect |
| Khuyến nghị full-launch từ dữ liệu chưa thử nghiệm | Causal d/k chưa rõ | Randomized pilot và future evaluation |
| Gọi modeled contribution là actual finance saving | Không có ledger/counterfactual | Tách modeled, observed, causal |
| Không ghi phiên bản cost/assumptions | Không tái lập decision | Version model/source/as-of |
| Chỉ báo expected upside, bỏ downside | Không phản ánh risk tolerance | Downside scenario, loss exposure |
| Dùng “break-even 1,4151%” với b≤0 | Công thức sai miền | Validate domain và feasibility |
| Giữ G,Q làm tròn sớm | Expected counts có phần lẻ | Tính VND nguyên rồi format |
| Thử nhiều scenarios đến khi có câu chuyện ưng ý | Cherry-picking | Pre-register inputs/ranges và audit |
| Không rõ decision owner/rollback | Không kiểm soát rollout | Quy định owner, gates, postlaunch monitoring |
## 49. Bài tập thực hành: tìm giả định có khả năng đảo quyết định

**Bộ dữ liệu duy nhất:** dùng ca giả định nhận–trả linh hoạt tháng 01/2027: \(N=20.000\) cơ hội; \(d=2,5\%\) option request uptake; \(r=80\%\) completion; \(k=25\%\) substitution; \(m=250.000\) VND/đơn net-new; \(v=55.000\) VND/gross completed option order; \(F=30.000.000\) VND/tháng. Công thức:

\[
G=Ndr,\quad Q=G(1-k),\quad
\Pi=Qm-Gv-F.
\]

\(\Pi\) là **incremental contribution profit** so với không triển khai \((0)\), **không** là lợi nhuận toàn doanh nghiệp. Các scenario và probability hoàn toàn **hư cấu**. Làm bài trước khi xem lời giải ở mục 50.

### A — Mô hình quyết định và chất lượng giả định

1. Một sensitivity analysis khác một bản forecast đơn điểm ở câu hỏi cốt lõi nào?
2. Nêu chính xác hai quyết định đang so sánh và outcome \(\Pi\); tại sao “không triển khai = 0” không đồng nghĩa công ty không có lợi nhuận?
3. \(N\) có đơn vị gì? Một user xuất hiện nhiều lần có thể góp nhiều vào \(N\) không?
4. \(d=2,5\%\) trong ca đo **tổng platform booking uplift** hay **gross new-option request rate**?
5. Giải thích ý nghĩa \(G,Q\) và vì sao \(G\ne Q\) nếu \(k>0\).
6. Tại sao option variable cost \(v\) phải tính trên \(G\), không chỉ \(Q\)?
7. Khi nào áp \((1-k)\) vào một uplift có thể **trừ cannibalization hai lần**?
8. Phân biệt `estimated parameter`, `assumption` và `verified actual` trên ví dụ này.
9. Một đầu vào low/high do analyst đặt có tự là khoảng tin cậy 95% không? Cần ghi gì cạnh nó?
10. Vì sao KPI safety/SLA không nên được loại bỏ chỉ vì \(\Pi>0\)?

### B — Tính base, one-way và các ngưỡng

11. Tính \(R=Nd\), tổng new-option requests.
12. Tính \(G=Ndr\), số completed new-option orders kỳ vọng.
13. Tính \(Q=G(1-k)\), số completed orders tăng thêm thật theo mô hình.
14. Tính contribution \(Qm\), new-option variable cost \(Gv\), fixed \(F\) và \(\Pi\) cơ sở.
15. Tính net contribution per gross completed new-option \(b=(1-k)m-v\).
16. Nếu chỉ \(d\) giảm còn **1,50%**, \(\Pi\) bằng bao nhiêu?
17. Nếu chỉ \(d\) tăng thành **3,50%**, \(\Pi\) bằng bao nhiêu? Tính span tác động.
18. Nếu chỉ \(k\) tăng thành **40%**, \(\Pi\) bằng bao nhiêu?
19. Nếu chỉ \(k\) giảm thành **15%**, \(\Pi\) bằng bao nhiêu? Tính span.
20. Nếu chỉ \(m\) giảm còn **220k VND**, \(\Pi\) bằng bao nhiêu?
21. Nếu chỉ \(v\) tăng lên **70k VND**, \(\Pi\) bằng bao nhiêu?
22. Nếu chỉ \(F\) tăng lên **40m VND**, \(\Pi\) bằng bao nhiêu?
23. Tính \(d^*\) tại điểm hòa vốn, nêu trường hợp \(d^*\) có thể không dùng được.
24. Tính \(k^*\) tại điểm hòa vốn và diễn giải hướng bất đẳng thức.
25. Tính \(F^*,v^*,m^*\) tại hòa vốn; nhớ đơn vị.

### C — Tương tác, kịch bản và giá trị thông tin

26. Tính hai-way cell \((d=1,50\%,k=40\%)\). Nó khác gì với hai one-way riêng?
27. Nếu cộng sai hai hiệu ứng one-way của \(d=1,5\%\) và \(k=40\%\), kết quả bằng bao nhiêu? Chênh với joint outcome đúng?
28. Với \(k=15\%\), cần \(d\) tối thiểu bao nhiêu % để hòa vốn khi các input khác giữ cơ sở?
29. Với \(k=40\%\), cần \(d\) tối thiểu bao nhiêu %?
30. Kịch bản thận trọng \(N=18k,d=1,5\%,r=70\%,k=40\%,m=220k,v=70k,F=40m\): tính \(R,G,Q,\Pi\).
31. Kịch bản thuận lợi \(N=22k,d=3,5\%,r=85\%,k=15\%,m=270k,v=45k,F=25m\): tính \(R,G,Q,\Pi\).
32. Nếu xác suất thận trọng/cơ sở/thuận lợi là **25%/50%/25%** (giả định), tính \(E[\Pi_{\rm launch}]\) và \(\Pr(\Pi_{\rm launch}<0)\).
33. Tính expected payoff nếu có thông tin hoàn hảo trước chọn launch/no-launch, rồi EVPI. Vì sao EVPI không phải giá trị chắc chắn của pilot?
34. Một báo cáo hư cấu cho \(d\) có “CI 95% [1,0%;4,0%]”, nếu các đầu vào khác giữ cơ sở, các profit endpoints là gì? Tại sao chưa thể gọi khoảng này là CI đầy đủ của profit?
35. Nếu nghiên cứu hoàn hảo về kịch bản tốn **9m**, chỉ có lợi ích là thông tin trước full launch/no launch, so với EVPI ở câu 33 thì có đáng mua theo mô hình giả định không?

### D — Tái lập, kiểm soát và trình bày khuyến nghị

36. Tại sao không được lấy **tất cả low outcomes của one-way** rồi cộng thành worst-case một cách máy móc?
37. Giải thích khác nhau giữa **đạo hàm cục bộ** và **tornado span**. Đối với \(d\), 1pp tăng tương ứng bao nhiêu VND profit khi các input khác giữ nguyên?
38. Tại sao elasticity của profit khó diễn giải khi \(\Pi\) gần 0 hoặc âm?
39. Nếu chiến dịch marketing làm \(d\) tăng nhưng \(m\) giảm, khi đánh giá cần dùng phương pháp nào? Vì sao?
40. Nếu option mới có giới hạn 300 hoàn tất/tháng, ba công thức \(G,Q,\Pi\) có cần điều chỉnh không?
41. Nêu ít nhất bốn checks cần có cho **eligible opportunity, completion, margin và cost ledger**.
42. Một analyst báo “tăng trưởng 2,5pp từ A/B của mọi booking rồi nhân thêm \(1-k=75\%\)”. Lỗi estimand là gì? Nên sửa thế nào?
43. Khi chưa có đủ chứng cứ về \(d,k\), khuyến nghị giữa **full launch, pilot, hoãn** phải đề cập những yếu tố gì?
44. Một kết quả Monte Carlo với 100.000 draws có đủ chứng minh xác suất lỗ 25% nếu input probabilities do người phân tích tự đặt không? Nêu lý do.
45. Viết memo **150–220 từ** gửi Product/Operations/Finance, gồm profit cơ sở, ngưỡng và joint downside, dữ liệu cần xác minh, chính sách thử và các tiêu chí dừng.

## 50. Tự đối chiếu 45 bài tập

1. Forecast đơn điểm dự báo “đầu ra kỳ vọng là bao nhiêu”; sensitivity hỏi **kết quả và quyết định đổi thế nào khi assumptions khác đi**, cùng break-even/uncertainty.
2. **Triển khai option mới** vs **không triển khai** trong một tháng/khu vực; \(\Pi\) là profit **tăng thêm**. Baseline 0 chỉ là chênh so với hoạt động hiện hữu, không phủ nhận business-as-usual có lãi/lỗ riêng.
3. \(N\) là **số cơ hội đủ điều kiện**, không nhất thiết người duy nhất. Một người có thể xuất hiện nhiều lần nếu định nghĩa exposure cho phép; phải chống trùng logical opportunity ID.
4. \(d\) là **gross new-option request rate** trên các cơ hội đủ điều kiện, không phải uplift tổng số đơn nền tảng. Cần ước lượng \(k\) nếu muốn net incremental orders.
5. \(G\) là completed new-option orders; \(Q=G(1-k)\) là số thực tăng thêm toàn platform. Với \(k=25\%\), một phần option orders chỉ thay thế đơn cũ.
6. Vì cả **400** đơn completed qua option mới, kể cả **100** đơn chuyển kênh, đều phát sinh thêm chi phí vận hành option.
7. Nếu estimand đã là **tác động net của treatment lên mọi completed rentals** từ một A/B đáng tin, trừ thêm \((1-k)\) sẽ trừ sự thay thế **hai lần**.
8. **Estimated parameter**: giá trị từ dữ liệu/thiết kế đo có uncertainty; **assumption**: chưa xác minh (như \(k=25\%\)); **verified actual**: số đã được ghi nhận và đối soát (ví dụ invoice thực khi có). Bảng bài này **không chứa actual thật**.
9. **Không.** Range do người phân tích đặt không tự có coverage probability; cần nguồn, lý do, kỳ, đơn vị, các điều kiện cố định, correlation, version và phân biệt CI.
10. Safety/SLA/contract là **hard guardrails**, không thể mặc định đổi lấy 23m modeled profit; cần người sở hữu phê duyệt và rollback.
11. \(R=20.000(0,025)=\boxed{500\ \text{yêu cầu}}\).
12. \(G=500(0,8)=\boxed{400\ \text{completed new-option orders}}\).
13. \(Q=400(0,75)=\boxed{300\ \text{net-new completed orders}}\).
14. Contribution \(300(250k)=\boxed{75m}\); variable cost \(400(55k)=\boxed{22m}\); \(F=\boxed{30m}\); \(\Pi=\boxed{+23m\ \mathrm{VND}}\).
15. \(b=0,75(250k)-55k=\boxed{132.500\ \mathrm{VND/gross\ completed\ new\ option}}\).
16. Với \(d=0,015\), \(G=20k(0,015)(0,8)=240\); \(240(132.500)-30m=\boxed{+1,80m}\).
17. \(d=0,035\) ⇒ \(G=560\), \(\Pi=560(132.500)-30m=\boxed{+44,20m}\). Span \(44,20-1,80=\boxed{42,40m}\).
18. \(k=40\%\), \(b=0,60(250k)-55k=95k\), \(\Pi=400(95k)-30m=\boxed{+8m}\).
19. \(k=15\%\), \(b=0,85(250k)-55k=157,5k\), \(\Pi=400(157,5k)-30m=\boxed{+33m}\). Span \(33-8=\boxed{25m}\).
20. \(m=220k\), \(\Pi=300(220k)-22m-30m=\boxed{+14m}\).
21. \(v=70k\), \(\Pi=75m-400(70k)-30m=\boxed{+17m}\).
22. \(F=40m\), \(\Pi=75m-22m-40m=\boxed{+13m}\).
23. \(d^*=F/[Nr((1-k)m-v)]\approx\boxed{1,4151\%}\). Không áp khi denominator \(\le0\), không có miền khả thi hoặc các input thay đồng thời.
24. \(k^*=1-[v+F/G]/m=1-(55k+75k)/250k=\boxed{48\%}\). Với inputs khác cơ sở, để không lỗ cần \(k\le48\%\).
25. \(F^*=G b=\boxed{53.000.000\ \mathrm{VND/tháng}}\); \(v^*=(1-k)m-F/G=\boxed{112.500\ \mathrm{VND/đơn}}\); \(m^*=[v+F/G]/(1-k)\approx\boxed{173.333,33\ \mathrm{VND/đơn}}\).
26. \(d=1,5\%,k=40\%\) ⇒ \(G=240\), \(b=95k\), \(\Pi=240(95k)-30m=\boxed{-7,20m}\). Trong khi one-way chỉ d → +1,8m, chỉ k → +8m, joint đảo dấu.
27. \(23+(1,8-23)+(8-23)=\boxed{-13,2m}\), sai so với joint **−7,2m**; sai lệch **6,0m** do tương tác \(d\times k\).
28. Với \(k=15\%\), \(b=157.500\), \(d^*=30m/[20k(0,8)(157.500)]\approx\boxed{1,1905\%}\).
29. Với \(k=40\%\), \(b=95.000\), \(d^*=30m/[20k(0,8)(95.000)]\approx\boxed{1,9737\%}\).
30. \(R=18.000(0,015)=\boxed{270}\), \(G=270(0,7)=\boxed{189}\), \(Q=189(0,6)=\boxed{113,4}\); \(Qm=24,948m\), \(Gv=13,230m\), \(\Pi=24,948-13,230-40=\boxed{-28,282m}\).
31. \(R=22.000(0,035)=\boxed{770}\), \(G=770(0,85)=\boxed{654,5}\), \(Q=654,5(0,85)=\boxed{556,325}\); \(Qm=150,20775m\), \(Gv=29,4525m\), \(\Pi=\boxed{95,75525m}\).
32. \(E[\Pi]=0,25(-28,282)+0,50(23)+0,25(95,75525)=\boxed{+28,3683125m}\). \(\Pr(\Pi<0)=\boxed{25\%}\), **chỉ theo probabilities giả định**.
33. \(EV_{\text{perfect}}=0,25(0)+0,50(23)+0,25(95,75525)=\boxed{35,4388125m}\). \(EV_{\text{no-info}}=\max(0,28,3683125)=28,3683125m\), nên \(\boxed{EVPI=7,0705m}\). Pilot cho thông tin không hoàn hảo, tốn cost và có delay/external validity, không tự bằng EVPI.
34. \(\Pi(1\%)=160(132.500)-30m=\boxed{-8,80m}\); \(\Pi(4\%)=640(132.500)-30m=\boxed{+54,80m}\). Đây là **conditional transform của một khoảng d giả định**, không bao gồm uncertainty sáu input khác hoặc lỗi thiết kế CI.
35. **Không hợp lý nếu chỉ có lợi ích thông tin**: chi phí 9m vượt **EVPI 7,0705m**, trần expected value of perfect information theo mô hình và xác suất đã đặt. Khả năng có direct pilot benefit là vấn đề khác.
36. Các tham số có tích chéo, low ranges không nhất thiết xảy ra đồng thời và không có xác suất chung; cần **joint scenario** và kiểm logic dependencies. Cộng one-way có thể cho sai cả magnitude.
37. Đạo hàm đo thay đổi **cục bộ trên một đơn vị input**; tornado span đo chênh giữa **low/high do analyst chọn**. Với \(d\) tăng **1pp**, \(\Delta\Pi=20k(0,8)(132.500)(0,01)=\boxed{+21,20m\ \mathrm{VND}}\).
38. Elasticity là \((x/\Pi)(\partial\Pi/\partial x)\), nên khi \(\Pi\to0\) có thể rất lớn/không xác định và khi \(\Pi<0\) dấu tương đối khó diễn giải; trình bày profit VND và threshold trước.
39. Chạy **two-way/joint scenario** cho \(d,m\) và dependencies (ví dụ promotion increase adoption but lower margin); không lấy đạo hàm cục bộ rồi cộng vô điều kiện.
40. **Có.** \(G=Ndr\) có thể là demand gross nhưng **served completed** bị cap 300; cần mô hình hóa rejected demand, fallout, đổi \(r\), fixed capacity step/penalties và fulfillment constraints, không chỉ clip \(G\) mà bỏ hậu quả.
41. Ví dụ: unique eligible opportunity ID/timezone, completeness của exposures, final completion status và outcome maturity, cancellations/refunds, margin net take rate sau partner payouts, invoice cost scope, không double-count sunk cost, `data_as_of` và version.
42. **Double-count substitution**: uplift từ ITT trên **all-platform completed orders** đã là net causal effect, không trừ cannibalization lần hai. Sử dụng trực tiếp net uplift, và tách gross new-option completions để tính variable service cost.
43. Nêu **expected profit và downside**, ngưỡng đảo quyết định, uncertainty của \(d,k\), thí nghiệm/pilot để đo, cost hợp đồng, khả năng đảo ngược, capacity, safety/SLA, customer/partner impact, owner/rollback và tiêu chí khi nào đủ evidence để full-launch.
44. **Không.** 100.000 samples tăng precision của mô phỏng nhưng probabilities đầu vào vẫn chủ quan; không biến distribution assumed thành tần suất thực tế hay CI được hiệu chỉnh.
45. Memo đạt nếu có: \(\Pi_{base}=23m\) từ 400 gross/300 net-new, \(d^*=1,4151\%, k^*=48\%, F^*=53m\); two-way \(d=1,5\%,k=40\%\to-7,2m\), thận trọng \(-28,282m\); probabilities/EVPI chỉ hư cấu; yêu cầu A/B net platform lift, cannibalization, unit contribution, option costs, pilot có đối chứng, guardrails và điều kiện rollback. Không gọi modeled profit là realized saving.
## 51. Checklist trước khi đưa sensitivity analysis vào quyết định

~~~text
A. BÀI TOÁN / PHẠM VI
[ ] Quyết định rõ: triển khai option mới vs không triển khai.
[ ] Phạm vi: một khu vực, tháng 01/2027, timezone VN.
[ ] Baseline no-launch = 0 INCREMENTAL profit, không phải total profit.
[ ] Đơn vị: eligible opportunity, new-option request/completion, net-new order.
[ ] Công thức Pi=N*d*r*((1-k)*m-v)-F được phê duyệt.
[ ] Kỳ và currency đều VND/tháng; làm tròn sau khi tính.
[ ] Có owner, ngày decision freeze và action rollback.

B. NGỮ NGHĨA / DATA CONTRACT
[ ] N=20.000 eligible opportunity exposures, unique opportunity grain.
[ ] d=2,5% GROSS new-option request adoption, KHÔNG là total platform net uplift.
[ ] r=80% finalized completion trên new-option requests.
[ ] k=25% cannibalization của completed new-option orders, cần counterfactual.
[ ] m=250.000 VND/NET-NEW completed order, không phải GBV.
[ ] v=55.000 VND/GROSS completed new-option order, kể cả đơn thay thế.
[ ] F=30m VND incremental/month, không gồm sunk costs bất biến.
[ ] Nếu d đã đo net all-platform A/B uplift, KHÔNG trừ k nữa.
[ ] Mỗi input có evidence_source, data_as_of, version và uncertainty.
[ ] Revenue, contribution, P&L actual, modeled profit giữ riêng.

C. TÍNH CƠ SỞ
[ ] Option requests R=N*d=500.
[ ] Gross completed option G=N*d*r=400.
[ ] Net-new completed Q=G*(1-k)=300.
[ ] Contribution Q*m=75m VND.
[ ] New-option variable cost G*v=22m VND.
[ ] Fixed incremental cost F=30m VND.
[ ] Incremental profit Pi=75-22-30=+23m VND.
[ ] Net contribution per gross option b=132.500 VND.

D. ONE-WAY / TORNADO / THRESHOLD
[ ] Ranges được mô tả là ASSUMED LOW/HIGH, không phải CI95.
[ ] One-way thay 1 biến, giữ các biến khác đúng base.
[ ] d low1,5% -> +1,8m; d high3,5% -> +44,2m, span42,4m.
[ ] k low15% -> +33m; k high40% -> +8m, span25m.
[ ] m span18m; F span15m; r span13,25m.
[ ] N span10,6m; v span10m.
[ ] Tornado sort theo span; có đơn vị, base profit23m và break-even0.
[ ] Không gọi span lớn nhất là tham số có xác suất sai cao nhất.
[ ] d*~1,4151%; k*48%; F*53m VND.
[ ] v*112.500 VND, m*~173.333 VND, r*~45,28%, N*~11.321.
[ ] Không dùng break-even nếu b<=0 hoặc mẫu số/miền không hợp lệ.

E. TWO-WAY / JOINT SCENARIO
[ ] d=1,5%, k=40% -> Pi=-7,2m trong model cơ sở khác.
[ ] Không cộng tác động one-way thành joint nếu có tương tác.
[ ] Scenario thận trọng Pi=-28,282m, cơ sở +23m, thuận lợi +95,75525m.
[ ] Partial expected orders (113,4; 654,5) không phải đơn thật bị cắt đôi.
[ ] Dependencies d/m/v/r/N/k và capacity constraints đã xem xét.
[ ] Pessimistic/upside KHÔNG tự là bounds thống kê hay forecast.
[ ] Không chọn probabilities dựa vào kết luận mong muốn.
[ ] Scenario probability giả định: 25/50/25%, không phải observed likelihood.
[ ] Expected Pi=28,3683125m; assumed Pr(loss)=25%.
[ ] EVPI=7,0705m, upper bound cho giá trị thông tin hoàn hảo.
[ ] EVSI thực cần pilot design, cost, noise, transferability và delay.
[ ] Không gọi EVPI là pilot saving, ROI hoặc confirmed improvement.

F. BẰNG CHỨNG / QUALITY / CAUSAL
[ ] Kiểm request/exposure identity và source completeness.
[ ] Outcome completion/refund đã mature tại data_as_of.
[ ] Data điều trị/control cùng định nghĩa, ITT và mẫu số hợp lệ.
[ ] Cannibalization không bị suy trực tiếp từ self-selected adopters.
[ ] Không đếm trùng substitution khi có net all-platform uplift.
[ ] Finance xác nhận margin/option variable cost/fixed incremental.
[ ] Cost sources, discounts, partner payout, refunds được đối soát.
[ ] Khi nhân join, aggregate về correct grain trước, tránh nhân VND.
[ ] Phi tuyến capacity/ca/fixed costs có mô hình hoặc được cảnh báo.
[ ] Param ranges và stakeholder owners có version/audit trail.
[ ] CI tham số chỉ chuyển sang profit trong điều kiện minh bạch.
[ ] Monte Carlo accuracy không bị nhầm với độ đúng của assumptions.

G. THỬ NGHIỆM / TRIỂN KHAI
[ ] Có lựa chọn full-launch, pilot, trì hoãn/no launch và chi phí mỗi option.
[ ] Pilot có estimand, counterfactual, exposure unit, sampling, guardrails.
[ ] Không tuyên bố lợi nhuận tăng thực từ model chưa có actual data.
[ ] Dự kiến đo d, r, k và contribution theo partner/market/category.
[ ] Có threshold để phê duyệt, dừng hoặc giới hạn rollout.
[ ] Safety, SLA, thời gian nhận trả, quyền lợi khách/đối tác là hard gates.
[ ] Monitor actual vs assumed profit, model drift, cost step changes.
[ ] Có fallback/manual override, rollback và người chịu trách nhiệm.
[ ] Memo phân biệt FACT / ESTIMATE / ASSUMPTION / SCENARIO / DECISION.
~~~

## 52. Kết luận: một đề xuất tốt phải nói **khi nào nó có thể sai**

Phân tích độ nhạy không phải “thêm vài kịch bản đẹp” vào báo cáo. Nó là quá trình **truy xuất các giả định chi phối quyết định**, lượng hóa phạm vi thay đổi của kết quả, xác định **ngưỡng chuyển phương án** và chọn bằng chứng cần thu thập trước khi chịu rủi ro khó đảo ngược.

Trong ca minh họa, 20.000 cơ hội, 2,5% gross adoption, 80% completion và 25% cannibalization tạo **400 đơn hoàn tất qua option mới nhưng chỉ 300 đơn thuê thực tăng thêm**. Sau contribution và incremental service costs, modeled profit là **+23 triệu VND/tháng**. Tỷ lệ gross option uptake \(d\) có tornado span lớn nhất **42,4m** trong các ranges giả định, nhưng kết luận còn phụ thuộc mạnh vào tỷ lệ đơn chuyển từ dịch vụ cũ \(k\).

**Ngưỡng hòa vốn có điều kiện** ở điểm cơ sở là \(d^*\approx1,4151\%\), \(k^*=48\%\), \(F^*=53m\) VND. Tuy nhiên khi **\(d=1,5\%\) và \(k=40\%\) cùng xảy ra**, dự án **lỗ −7,2m** dù one-way d hoặc one-way k trong phạm vi đang xét đều cho lãi. Kịch bản thận trọng kết hợp nhiều giả định bất lợi cho **−28,282m**; đây là stress scenario chứ không phải một xác suất đã đo.

Nếu **giả định** probabilities 25%/50%/25% cho thận trọng/cơ sở/thuận lợi, expected modeled profit là **+28,3683125m**, với \(\Pr(\Pi<0)=25\%\) và **EVPI=7,0705m**. Chúng đều phụ thuộc vào xác suất và payoff mô hình, **không được gọi là realized saving hoặc thống kê thật**. Trong thực tế, việc cần làm thường là đo **net platform lift, completion và cannibalization** bằng thiết kế phù hợp, xác minh **margin/cost** bằng ledger và quyết định **pilot hay mở rộng** theo rủi ro, SLA, an toàn và khả năng rollback.

**Thông điệp cuối:** Đừng chỉ báo “đề xuất có lãi +23m”. Hãy báo **“có lãi theo giả định nào, sẽ lỗ khi nào, tác nhân nào khiến khuyến nghị đảo chiều, bằng chứng nào còn thiếu và chúng ta sẽ đo được điều đó trước khi quyết định hay không.”**














