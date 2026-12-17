# Phân biệt doanh thu, lợi nhuận và giá trị kỳ vọng vòng đời

> **Chương:** Giá trị khách hàng  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. “Một khách đem về một triệu” có nghĩa là gì?

Một khách hàng hoàn tất đơn thuê có giá đặt thuê **1.000.000 VND**. Nhà quản lý nói: “Khách ấy tạo một triệu doanh thu; nếu chi 90.000 đồng để thu hút khách mới thì chắc chắn có lãi.”

Tuyên bố này có thể sai ở nhiều lớp:

- **1.000.000 VND** là giá trị giao dịch giữa khách thuê và bên cung cấp tài sản, chưa chắc là **doanh thu của nền tảng**.
- Sau hoàn một phần tiền, phần giá trị giao dịch ròng có thể chỉ là **900.000 VND**.
- Nền tảng có thể chỉ được ghi nhận **hoa hồng và phí dịch vụ**, ví dụ **160.000 VND** trên đơn.
- Xử lý thanh toán, hỗ trợ, bảo vệ rủi ro và trợ giá có thể tiêu tốn **55.000 VND**, để lại **105.000 VND lợi nhuận đóng góp** trước chi phí thu hút.
- **90.000 VND CAC** là chi phí thu hút **mỗi khách mới**, không phải mặc định mỗi đơn.
- Một khách có thể **không hoàn tất đơn nào**, có một đơn hoặc nhiều đơn qua các tháng.
- Chi phí cố định, thuế, khấu hao và những khoản chưa đưa vào mô hình vẫn có thể làm doanh nghiệp **lỗ** dù lợi nhuận đóng góp dương.

Bài này xây dựng từ **sổ kinh tế một đơn**, qua **cohort khách mới 100 người**, tới **giá trị kỳ vọng chiết khấu trong ba tháng**. Đồng thời chỉ ra điều gì được biết từ giao dịch đã ghi nhận, điều gì là **ước lượng tương lai** và điều gì cần thêm dữ liệu để quyết định đầu tư tiếp.

**Toàn bộ số liệu, tài khoản, dòng tiền, chính sách phí, ngày tháng và dự báo trong bài đều là giả định phục vụ học tập, không phải thông tin tài chính thật của một doanh nghiệp.** Các nguyên tắc ghi nhận doanh thu phụ thuộc hợp đồng và chuẩn mực áp dụng; ví dụ này cố ý đơn giản hóa và không thay thế đánh giá kế toán chính thức.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **gross booking value (GBV/GMV)**, **net booking value**, **tiền thu hộ**, **doanh thu ghi nhận**, **lãi gộp/đóng góp**, **kết quả vận hành** và **lợi nhuận ròng**.
2. Dựng **waterfall kinh tế một đơn** không cộng hai lần phí, tiền hoàn và khoản trả đối tác.
3. Dùng mẫu số **khách mới đủ điều kiện** cho CAC, doanh thu/khách và CLV kỳ vọng.
4. Tính **expected orders = xác suất có giao dịch × số đơn kỳ vọng có điều kiện**.
5. Tính **CLV theo đóng góp**, chiết khấu giá trị tương lai và trừ CAC **một lần**.
6. Phân biệt **CLV dự phóng có thời hạn** với giá trị vòng đời vô hạn và chi phí đã phát sinh.
7. Kiểm tra độ nhạy theo tần suất mua lại, unit margin, CAC và discount rate.
8. Nhận biết **right censoring, cohort mix, late refunds, selection bias** và rủi ro dự báo.
9. Tái lập ví dụ bằng **Python/pandas, R và SQL** với kiểm tra số học, grain và đơn vị.
10. Viết khuyến nghị kinh doanh đúng mức bằng chứng, không xem GBV là lợi nhuận hoặc CLV là tiền chắc chắn thu được.

## 2. Bản đồ các khái niệm giá trị thường bị trộn lẫn

| Khái niệm | Diễn giải | Đơn vị / mẫu số | Không được hiểu là |
| --- | --- | --- | --- |
| **Gross booking value** | Giá trị đặt thuê trước khoản hoàn/giảm trừ đã định nghĩa | VND trên đơn hoặc tổng kỳ | Doanh thu nền tảng |
| **Net booking value** | Giá trị thuê còn lại sau khoản hoàn/giảm trừ tương ứng | VND | Lợi nhuận |
| **Cash collected** | Tiền được thu/giữ qua dòng thanh toán theo cutoff | VND dòng tiền | Doanh thu đã được ghi nhận |
| **Recognized platform revenue** | Phần doanh thu nền tảng có quyền hưởng, theo hợp đồng/chuẩn mực | VND trong kỳ ghi nhận | Toàn bộ tiền thu hộ |
| **Variable servicing costs** | Chi phí tăng thêm gắn với việc phục vụ giao dịch | VND/đơn hoặc kỳ | Tất cả chi phí công ty |
| **Contribution** | Doanh thu nền tảng trừ chi phí biến đổi được xác định | VND/đơn, VND/khách | Lợi nhuận ròng |
| **CAC** | Chi phí thu hút trên một người dùng mới đủ điều kiện, theo chính sách attribution | VND/**khách mới** | Chi phí của mỗi đơn |
| **Operating result** | Thu nhập sau các nhóm chi phí được đưa vào báo cáo vận hành | VND/kỳ | Nhất thiết bằng lợi nhuận sau thuế |
| **Expected CLV / LTV** | Giá trị kỳ vọng của dòng kinh tế tương lai từ một khách, theo horizon và discount | VND/**khách** tại thời điểm định giá | Tiền đã thu được hoặc lợi nhuận được bảo đảm |
| **Net expected CLV after CAC** | Hiện giá đóng góp kỳ vọng trừ CAC tại t0 | VND/khách | Lợi nhuận tài chính toàn công ty |

**Không có một định nghĩa CLV duy nhất trong mọi tài liệu.** Một số nhóm gọi tổng doanh thu dự kiến là *revenue LTV*, số khác dùng **margin-based CLV**, hoặc trừ/không trừ CAC. Mỗi dashboard phải đặt tên đúng: trong bài, metric chính là **CLV đóng góp ba tháng sau CAC**.

## 3. Chốt hợp đồng đo lường của ca học tập

Giả sử một nền tảng thuê đóng vai trò **đại lý trung gian** trong giao dịch được mô tả. Một cohort gồm **100 user được thu hút thành công cùng thời điểm**:

| Thành phần | Quy tắc được giả định |
| --- | --- |
| **Cohort** | 100 người dùng mới hợp lệ, có signup đầu tiên ngày **01/09/2026 00:00+07** |
| **Đơn vị phân tích** | Một `user_id`; mỗi user có thể tạo 0, 1 hoặc nhiều đơn |
| **M1 — quan sát** | **Tháng 09/2026**, các đơn đã hoàn tất trong `[01/09,01/10)` |
| **M2 — dự báo** | Tháng 10/2026 |
| **M3 — dự báo** | Tháng 11/2026 |
| **Thời điểm lập dự báo** | **08/10/2026 00:00+07**, tức sau khi M1 đóng và nguồn M1 được giả định đầy đủ |
| **Ingestion/refund lag** | Giả định đủ 7 ngày sau hết tháng 9 để xử lý event và hoàn tiền đã biết |
| **Thời hạn mô hình** | **3 tháng** M1–M3, không suy vô hạn sau M3 |
| **Tỷ lệ chiết khấu** | **1% mỗi tháng**, dòng đóng góp giả định nhận ở cuối M1/M2/M3 |
| **Acquisition cost** | **9.000.000 VND** cho 100 người tại t0, tương đương **90.000 VND/khách** |
| **Fixed overhead** | **2.000.000 VND** phân bổ cho báo cáo kết quả vận hành **M1**; không đưa vào unit contribution/CLV chính |
| **Doanh thu/đơn** | Theo waterfall giả định ở mục 4; tất cả đơn ví dụ có cùng cấu trúc tiền |
| **Định nghĩa người có giao dịch tháng** | User có **ít nhất một đơn COMPLETED hợp lệ** trong tháng |
| **Mẫu số customer value** | Cả **100 user mới**, gồm cả những người không có đơn |
| **Mục tiêu** | Hiểu sự khác biệt giữa số đã biết, số dự báo và giá trị kinh tế phục vụ quyết định |

**M1 là số thực hiện của *bộ dữ liệu giả định***; M2/M3 là các giả định dự báo **ở thời điểm 08/10**. Việc thời điểm 08/10 nằm trong quá khứ khi đọc bài không biến M2/M3 thành quan sát thực tế; người học đang tái hiện một phép dự báo được khóa theo cutoff giả định.

Tất cả phép tính dùng VND **nguyên** hoặc triệu VND khi ghi rõ. Không cộng thêm một kịch bản ngoài cohort 100 user này vào các tổng của ca.

## 4. Waterfall một đơn: từ tiền thuê gộp đến doanh thu nền tảng

Giả sử một **đơn COMPLETED hợp lệ** có:

| Dòng giao dịch | Số tiền VND | Quy ước |
| --- | ---: | --- |
| Giá trị thuê ban đầu (**gross booking value**) | **1.000.000** | Giá thuê, chưa tính phí dịch vụ do nền tảng thu riêng |
| Hoàn tiền một phần liên quan giá thuê | **−100.000** | Giá trị thuê được điều chỉnh theo giả định |
| **Net booking value** | **900.000** | 1.000.000 − 100.000 |
| Hoa hồng nền tảng (**15% net booking**) | **135.000** | 900.000 × 15% |
| Phí dịch vụ nền tảng thu khách thuê | **25.000** | Giả định không hoàn và ghi nhận khi hoàn tất |
| **Doanh thu nền tảng ghi nhận** | **160.000** | 135.000 + 25.000 |
| Phải trả đối tác cung cấp tài sản | **765.000** | 900.000 − 135.000 |
| Tiền thu ròng từ khách, sau hoàn | **925.000** | 1.000.000 + 25.000 − 100.000 |

Kiểm tra hai vế dòng tiền trước chi phí vận hành:

\[
\boxed{925.000=765.000+160.000}.
\]

Trong **giả định nền tảng là đại lý**, **765.000 VND** thuộc đối tác, không phải doanh thu/lợi nhuận của nền tảng. **160.000 VND** mới là doanh thu nền tảng được ghi nhận cho một đơn đã hoàn tất.

\[
\text{Commission}=15\%\times\text{Net booking value}=135.000.
\]

\[
\boxed{\text{Platform revenue/order}=135.000+25.000=160.000\ \text{VND}.}
\]

**Không nhầm “commission take rate 15%” với “tổng doanh thu nền tảng/net GBV 17,78%”**: tỷ số thứ hai gồm thêm phí dịch vụ. Cũng không cộng lại `gross booking value` vào 160.000 vì nó đã chứa phần tiền của đối tác.

### Giả định ghi nhận doanh thu

Ví dụ giả định nền tảng là **agent**, không là **principal** của dịch vụ cho thuê; khoản phí và hoa hồng được ghi nhận khi nghĩa vụ dịch vụ đã đáp ứng. Nếu hợp đồng, quyền kiểm soát dịch vụ, chính sách hủy/hoàn hoặc quy định ghi nhận khác, kế toán phải đánh giá lại. **Không khẳng định mọi ứng dụng cho thuê đều ghi doanh thu theo net commission.** Thuế gián thu, khoản khuyến mại có xử lý *contra-revenue*, thời điểm settlement và các khoản điều chỉnh khác đều được **loại khỏi phép tính minh họa** và phải làm rõ nếu sử dụng thật.

## 5. Đơn hàng không chỉ có doanh thu: chi phí biến đổi phục vụ một đơn

Bốn khoản chi phí biến đổi được giả định:

| Thành phần | VND/đơn | Bản chất |
| --- | ---: | --- |
| Xử lý thanh toán | **18.000** | Phí cho đơn/luồng thanh toán theo hợp đồng giả định |
| Hỗ trợ khách và đối tác | **12.000** | Chi phí biến đổi phân bổ theo hoạt động phục vụ |
| Tổn thất/rủi ro giao dịch kỳ vọng | **5.000** | **Dự phòng kỳ vọng**, không nhất thiết là tiền chi ngay |
| Trợ giá giao/nhận do nền tảng chịu | **20.000** | Chi phí trợ giá của nền tảng, không trừ trùng khỏi GBV |
| **Tổng chi phí biến đổi** | **55.000** | 18.000 + 12.000 + 5.000 + 20.000 |

Doanh thu nền tảng:

\[
R_{\mathrm{order}}=160.000.
\]

Lợi nhuận đóng góp (*contribution*) của một đơn:

\[
\boxed{
CM_{\mathrm{order}}
=R_{\mathrm{order}}-C_{\mathrm{variable,order}}
=160.000-55.000
=105.000\ \text{VND}.
}
\]

\[
\text{Contribution margin rate}
=\frac{105.000}{160.000}
=\boxed{65,625\%}.
\]

**Đây không phải lợi nhuận ròng/đơn.** CAC được tính trên user mới, ngoài 55.000 VND/đơn. Các chi phí cố định như công nghệ, quản lý, thuê văn phòng, khấu hao và thuế chưa được phân bổ vào 105.000.

### Gross margin và contribution có luôn giống nhau?

Không. **Gross profit** trong báo cáo tài chính dùng doanh thu trừ **cost of revenue** theo chính sách kế toán; **contribution margin** thường trừ các chi phí biến đổi cần cho quyết định và có thể bao gồm cả những khoản được trình bày trong nhóm chi phí vận hành theo kế toán. Trong ca này, **55.000** là **hệ thống chi phí biến đổi quản trị** được quy định rõ; không tự gắn nhãn “giá vốn đã kiểm toán”.

## 6. 72 đơn tháng đầu: số tiền nào là tiền của nền tảng?

Trong M1, cohort 100 người có **60 người hoàn tất ít nhất một đơn**, tạo **72 đơn COMPLETED duy nhất**. Mỗi đơn giả định có đúng waterfall ở mục 4 và chi phí ở mục 5.

| Metric của 72 đơn M1 | Công thức | Kết quả |
| --- | --- | ---: |
| **Gross booking value** | 72 × 1.000.000 | **72.000.000 VND** |
| Hoàn giá thuê | 72 × 100.000 | **7.200.000 VND** |
| **Net booking value** | 72 × 900.000 | **64.800.000 VND** |
| Phải trả đối tác | 72 × 765.000 | **55.080.000 VND** |
| Commission revenue | 72 × 135.000 | **9.720.000 VND** |
| Service fee revenue | 72 × 25.000 | **1.800.000 VND** |
| **Doanh thu nền tảng M1** | 9.720.000 + 1.800.000 | **11.520.000 VND** |
| Tiền thu ròng sau hoàn | 72 × 925.000 | **66.600.000 VND** |
| Tổng chi phí biến đổi | 72 × 55.000 | **3.960.000 VND** |
| **Contribution M1** | 11.520.000 − 3.960.000 | **7.560.000 VND** |

Kiểm tra chi trả:

\[
\boxed{
66.600.000=55.080.000+11.520.000.
}
\]

**Không viết** “tháng 9 doanh thu 72 triệu” chỉ vì 72 triệu là tổng giá trị đặt thuê ban đầu. Trong hợp đồng *agent* đã giả định, đó là **giá trị giao dịch gộp**, còn **doanh thu nền tảng 11,52 triệu**.

Một người có thể thực hiện nhiều đơn. Vì vậy **72 đơn không đồng nghĩa 72 khách mới** và **60 người giao dịch không phải 60 người được thu hút**.

## 7. Phân biệt đóng góp, CAC và kết quả vận hành M1

Giả định công ty đã chi **9.000.000 VND** thu hút **100 user mới** ở t0 và phân bổ **2.000.000 VND** chi phí cố định cho báo cáo vận hành M1.

Sơ đồ đơn giản:

~~~text
72 đơn COMPLETED trong tháng 9
       |
Gross booking value             72.000.000
       |- Refunds                -7.200.000
       v
Net booking value               64.800.000
       |- Partner remittance    -55.080.000
       |+ Platform service fee   +1.800.000
       v
Platform recognized revenue     11.520.000
       |- Variable costs         -3.960.000
       v
Contribution M1                  7.560.000
       |- Acquisition spend      -9.000.000
       v
Contribution after CAC          -1.440.000
       |- Allocated fixed cost   -2.000.000
       v
Illustrative operating result   -3.440.000 VND
~~~

Công thức:

\[
\boxed{
\mathrm{Result}_{M1}
=11.520.000-3.960.000-9.000.000-2.000.000
=-3.440.000\ \text{VND}.
}
\]

Đây là **kết quả vận hành giản lược** trước các khoản khác và thuế. **Không gọi -3,44 triệu là lỗ ròng chính thức**; mô hình không bao quát đầy đủ tất cả các mục báo cáo tài chính và chính sách phân bổ.

### Tại sao đóng góp dương mà tháng đầu lỗ?

Do **CAC 9 triệu phát sinh một lần tại đầu cohort**, trong khi một số giao dịch/đóng góp có thể đến ở các tháng tiếp theo. Đây là lý do cần xem **đường thu hồi CAC và CLV có điều kiện**, nhưng **không được coi dự phóng tương lai là cách xóa lỗ M1 đã ghi nhận**.

## 8. Chọn đúng mẫu số: ba chỉ số khác nhau từ cùng 100 user

Ta có:

- **100** user mới đã thu hút và đủ điều kiện.
- **60** user giao dịch ít nhất một đơn trong M1.
- **72** đơn đã hoàn tất trong M1.

Từ đó:

\[
\mathrm{CAC}_{\mathrm{acquired}}
=\frac{9.000.000}{100}
=\boxed{90.000\ \text{VND/user mới}}.
\]

\[
\mathrm{ContributionPerAcquiredUser}_{M1}
=\frac{7.560.000}{100}
=\boxed{75.600\ \text{VND/user}}.
\]

\[
\mathrm{ContributionPerTransactor}_{M1}
=\frac{7.560.000}{60}
=\boxed{126.000\ \text{VND/người giao dịch}}.
\]

\[
\mathrm{OrdersPerTransactor}_{M1}
=\frac{72}{60}
=\boxed{1,2}.
\]

Một **CAC trên người giao dịch** \(9.000.000/60=150.000\) VND là **một tỷ số khác**, có điều kiện hậu acquisition. Nếu dùng nó, phải gọi đúng là “chi phí acquisition trên người có giao dịch M1” thay vì CAC/user acquired. Nó có thể biến đổi khi tỷ lệ activation đổi, ngay cả khi chi phí thu hút ban đầu không đổi.

**Không chia 9 triệu cho 72 đơn rồi gọi đó là CAC.** CAC là chỉ số theo **khách**; số đơn chỉ là grain phù hợp để tính transaction unit economics.

## 9. Lợi nhuận có nhiều tầng: cần đặt tên “đã trừ chi phí nào?”

| Chỉ số M1 | Số tiền VND | Đã trừ những gì? |
| --- | ---: | --- |
| Gross booking value | **72.000.000** | Chưa trừ hoàn, đối tác, chi phí |
| Net booking value | **64.800.000** | Hoàn giá thuê 7,2 triệu |
| Platform revenue | **11.520.000** | Không tính tiền đối tác; gồm commission + fee |
| Contribution | **7.560.000** | Revenue trừ 3,96 triệu biến đổi |
| Contribution after CAC | **−1.440.000** | Contribution trừ 9 triệu acquisition |
| Illustrative operating result | **−3.440.000** | Trừ thêm 2 triệu overhead phân bổ |

Một quyết định hỗ trợ từng đơn có thể cần **incremental contribution**. Quyết định xem cả công ty có lãi có thể cần **EBIT/EBITDA/net income**, cấu trúc vốn, thuế và khấu hao. Quyết định xem acquisition có bền vững có thể cần **CLV sau CAC**, payback, cost of capital, churn và rủi ro mô hình.

**Một số âm hay dương không thay thế metric khác.** Kết quả M1 âm không chứng minh cohort không có giá trị vòng đời; ngược lại CLV dự báo dương cũng không chứng minh hoạt động hiện tại đã có lợi nhuận ròng.

## 10. Doanh thu/khách và contribution/khách là hai “giá trị” khác nhau

Ở M1:

\[
\mathrm{PlatformRevenuePerAcquiredUser}
=\frac{11.520.000}{100}
=\boxed{115.200\ \text{VND}}.
\]

\[
\mathrm{ContributionPerAcquiredUser}
=\frac{7.560.000}{100}
=\boxed{75.600\ \text{VND}}.
\]

\[
\mathrm{GrossGBVPerAcquiredUser}
=\frac{72.000.000}{100}
=\boxed{720.000\ \text{VND}}.
\]

Một slide ghi “giá trị khách = 720.000 VND” mà không ghi rõ **gross GBV/user tại M1** có thể khiến marketing hiểu sai rằng nền tảng nhận 720.000 doanh thu từ mỗi user. Trong mô hình agent, con số đó có bao gồm tiền của đối tác.

**Chỉ số cần gắn thời hạn:** 115.200, 75.600 và 720.000 là các tỷ số **M1** đã quan sát trong dữ liệu giả định, không phải kết quả “vòng đời”.

## 11. Từ số đã biết sang kỳ vọng M2/M3: mô hình phải có xác suất và điều kiện

Dự báo với hai thành phần cho từng tháng \(m\):

- \(p_m=\Pr(\text{user có ≥1 đơn COMPLETED trong tháng }m)\).
- \(q_m=E[\text{số đơn trong tháng }m\mid\text{có ít nhất 1 đơn}]\).

Số đơn kỳ vọng **trên một user mới bất kỳ**:

\[
\boxed{
E[N_m]=p_m q_m.
}
\]

Đây là **luật kỳ vọng có điều kiện**, không giả định độc lập giữa hai biến. Với nhóm không có đơn, \(N_m=0\).

| Tháng của cohort | Trạng thái tại 08/10 | Xác suất có đơn \(p_m\) | Đơn kỳ vọng nếu có đơn \(q_m\) | Đơn kỳ vọng / user \(p_mq_m\) | Đơn toàn cohort |
| --- | --- | ---: | ---: | ---: | ---: |
| **M1 — 09/2026** | **Đã quan sát** | 60/100 = **60%** | 72/60 = **1,2** | **0,72** | **72** |
| **M2 — 10/2026** | **Dự báo** | **45%** | **1,4** | **0,63** | **63 kỳ vọng** |
| **M3 — 11/2026** | **Dự báo** | **30%** | **1,5** | **0,45** | **45 kỳ vọng** |
| **Tổng horizon** | Quan sát + dự báo | — | — | **1,80 đơn/user** | **180 đơn** |

Giá trị 45% và 30%, cũng như 1,4 và 1,5, là **giả định minh họa có thể được ước lượng từ những cohort lịch sử tương đương**; bài này không trình bày một ước lượng đã kiểm định hay xác nhận dự báo ấy sẽ thành hiện thực.

**Không gọi \(p_m\) là survival/retention rate nếu không có định nghĩa trạng thái.** User giao dịch M3 có thể **không** giao dịch M2 nhưng quay lại; \(p_m\) chỉ là xác suất có giao dịch trong tháng, không tự là xác suất còn “sống” liên tục.

### Tương quan giữa các tháng có làm hỏng tổng kỳ vọng?

Không: nhờ **tính tuyến tính của kỳ vọng**, \(E[N_1+N_2+N_3]=E[N_1]+E[N_2]+E[N_3]\) dù hành vi các tháng tương quan. Tuy nhiên, **khoảng bất định của tổng** cần covariance/động lực từng user; không được dùng công thức phương sai độc lập khi hành vi lặp theo người.
## 12. Tổng kinh tế ba tháng: phải tách “đã thấy” với “dự báo”

Áp cùng unit economics **160.000 VND doanh thu**, **55.000 VND chi phí biến đổi**, **105.000 VND contribution mỗi đơn** ở cả M1–M3.

| Chỉ số | M1 đã biết | M2 kỳ vọng | M3 kỳ vọng | Tổng M1–M3 |
| --- | ---: | ---: | ---: | ---: |
| **Người có giao dịch** | **60** | **45 kỳ vọng** | **30 kỳ vọng** | **Không cộng thành unique users** |
| **Đơn COMPLETED** | **72** | **63 kỳ vọng** | **45 kỳ vọng** | **180 đơn** |
| Gross booking value (triệu VND) | 72 | 63 | 45 | **180** |
| Net booking value (triệu VND) | 64,8 | 56,7 | 40,5 | **162** |
| **Platform revenue (triệu VND)** | **11,52** | **10,08** | **7,20** | **28,80** |
| Variable costs (triệu VND) | 3,96 | 3,465 | 2,475 | **9,90** |
| **Contribution trước CAC (triệu VND)** | **7,56** | **6,615** | **4,725** | **18,90** |

**Đơn vị được ghi ngay ở tên từng dòng tiền:** số **72** trong dòng gross booking nghĩa là **72 triệu VND**. Số **3,465** trong dòng variable costs nghĩa là **3,465 triệu = 3.465.000 VND**; dấu phẩy biểu thị phần thập phân theo cách viết Việt Nam. Hai dòng người/đơn phía trên là **số đếm**, không phải tiền.

Tổng đóng góp ba tháng **chưa chiết khấu**:

\[
72(105.000)+63(105.000)+45(105.000)
=\boxed{18.900.000\ \text{VND}}.
\]

Trên một user **được thu hút**:

\[
\frac{18.900.000}{100}
=\boxed{189.000\ \text{VND/user}}.
\]

Trừ CAC **một lần**:

\[
\boxed{
\mathrm{CLV}_{3,\mathrm{undiscounted,afterCAC}}
=189.000-90.000
=99.000\ \text{VND/user}.
}
\]

Đó là kết quả **hỗn hợp thực hiện M1 + dự báo M2/M3**, không phải số tiền chắc chắn thu được và cũng **chưa tính chiết khấu**.

**Không cộng 60+45+30=135 rồi gọi đó là “135 khách quay lại duy nhất”.** Một user có thể giao dịch ở nhiều tháng; số trên là **user-months có giao dịch**, không phải `COUNT(DISTINCT user_id)` toàn horizon.

## 13. Công thức CLV: chiết khấu theo tháng và trừ CAC một lần

Gọi:

- \(p_m\): xác suất một user mới bất kỳ có ≥1 đơn hợp lệ trong tháng \(m\).
- \(q_m\): số đơn kỳ vọng **có điều kiện đã có đơn** trong tháng \(m\).
- \(c_m\): contribution kỳ vọng cho một đơn trong tháng \(m\).
- \(r\): discount rate mỗi tháng, cùng kỳ đơn vị với dòng đóng góp.
- \(CAC_0\): chi phí acquisition trên một user tại thời điểm t0.
- \(H\): số tháng horizon. Ở đây **\(H=3\)**.

\[
\boxed{
\mathrm{PVContribution}_{H}
=\sum_{m=1}^{H}\frac{p_mq_mc_m}{(1+r)^m}.
}
\]

\[
\boxed{
\mathrm{NetExpectedCLV}_{H,\mathrm{afterCAC}}
=-CAC_0+\sum_{m=1}^{H}\frac{p_mq_mc_m}{(1+r)^m}.
}
\]

Hợp đồng phép tính:

1. **Dòng đóng góp ở cuối tháng** → chiết khấu \(m=1,2,3\).
2. **CAC phát sinh tại t0** → trừ ở giá trị hiện tại, **không** chiết khấu.
3. **Chỉ lấy contribution 105.000 VND/đơn**, không lấy tổng GBV 1 triệu làm lợi nhuận.
4. Không thêm phần sau M3 nếu chưa có giả định về hành vi, unit economics và terminal value.
5. Không cộng lại “CAC trên mỗi đơn” nếu 105.000 **chưa trừ CAC**; tránh trừ marketing hai lần.

### Tính từng tháng

\[
\begin{aligned}
\mathrm{PV}_1
&=\frac{0,60(1,2)(105.000)}{1,01}
=\boxed{74.851,49\ \text{VND/user}},\\
\mathrm{PV}_2
&=\frac{0,45(1,4)(105.000)}{1,01^2}
=\boxed{64.846,58\ \text{VND/user}},\\
\mathrm{PV}_3
&=\frac{0,30(1,5)(105.000)}{1,01^3}
=\boxed{45.860,38\ \text{VND/user}}.
\end{aligned}
\]

Tổng PV của contribution:

\[
\boxed{
\mathrm{PVContribution}_3
=74.851,49+64.846,58+45.860,38
\approx185.558,45\ \text{VND/user}.
}
\]

Trừ CAC 90.000 tại t0:

\[
\boxed{
\mathrm{NetExpectedCLV}_{3,\mathrm{afterCAC}}
\approx\mathbf{95.558,45\ \text{VND/user}}.
}
\]

Đổi sang **cả cohort 100 user** khi dùng cùng mô hình bình quân:

\[
\boxed{100\times95.558,45\approx9.555.845\ \text{VND hiện giá sau CAC}}.
\]

**Không gọi 9,556 triệu VND là lợi nhuận đã hiện thực hóa.** Hai trong ba tháng còn là dự báo tại cutoff của bài. Đây là **giá trị hiện tại của dòng contribution dự kiến sau CAC**, trước chi phí cố định, thuế và các khoản chưa mô hình hóa.

## 14. Tại sao CLV sau CAC khác doanh thu và lợi nhuận ròng?

Tóm tắt trên một user được thu hút, ba tháng:

| Đại lượng | VND/user | Thời gian / ý nghĩa |
| --- | ---: | --- |
| **Gross GBV kỳ vọng, không chiết khấu** | **1.800.000** | 1,8 đơn × 1 triệu tiền thuê gộp |
| **Net booking value kỳ vọng** | **1.620.000** | 1,8 × 900.000 |
| **Platform revenue kỳ vọng, không chiết khấu** | **288.000** | 1,8 × 160.000 |
| **Variable costs kỳ vọng, không chiết khấu** | **99.000** | 1,8 × 55.000 |
| **Contribution kỳ vọng, không chiết khấu** | **189.000** | 1,8 × 105.000 |
| **Contribution kỳ vọng, hiện giá t0** | **185.558** | Chiết khấu 1%/tháng |
| **CAC tại t0** | **90.000** | 9 triệu/100 user |
| **CLV 3 tháng, hiện giá sau CAC** | **95.558** | 185.558 − 90.000 |
| **Kết quả vận hành M1 đã ghi nhận** | **−34.400** | −3,44 triệu / 100 user, **chỉ M1**, có 2 triệu fixed |

Dòng cuối là một **phép chia bình quân cho cùng 100 user để đối chiếu**, không phải thành phần cộng vào CLV ba tháng. **Không được lấy -34.400 M1 cộng 95.558 ba tháng**: chúng chồng về M1, trừ CAC và có phạm vi fixed cost khác nhau.

Một công ty có thể có **CLV dự báo dương nhưng báo cáo lãi/lỗ tháng đầu âm**. Đồng thời một cohort có GBV lớn vẫn có thể có CLV âm nếu contribution thấp, refund/risk cao hoặc CAC lớn.

## 15. “Lifetime” có thể dài hơn ba tháng: đặt tên horizon trung thực

Tên metric chính của bài là:

\[
\mathrm{NetExpectedCLV}_{3m,\mathrm{afterCAC}}.
\]

Đó là **CLV dự phóng trong ba tháng**, không phải một ước lượng tin cậy của **toàn bộ vòng đời khách**.

Mô hình tổng quát:

\[
\mathrm{CLV}_{H}
=-CAC_0+\sum_{m=1}^{H}\frac{E[CM_m]}{(1+r)^m}.
\]

Nếu muốn dùng **horizon nhiều năm** hoặc giới hạn \(H\to\infty\), cần giả định rõ:

- **Mô hình còn hoạt động/đặt đơn và tái kích hoạt** theo thời gian.
- Độ bền của đơn giá, hoa hồng, phí, refunds và cost-to-serve.
- Sự thay đổi trong cạnh tranh, mùa vụ, nguồn cung, quy định và chính sách thu hút.
- Churn/retention model, cohort maturity, survival censoring và tình trạng client tracking.
- Discount rate tương thích kỳ tiền và risk adjustments.
- Terminal value (nếu có) và độ nhạy của kết quả với đuôi dự báo.

**Không dùng** \(p_m=0,30\) của M3 rồi giả định mọi tháng sau đều 30% nếu không có căn cứ; chỉ một thay đổi nhỏ ở tail dài hạn có thể làm CLV vô hạn rất nhạy.

Nếu contribution sau tháng 3 có thể âm, CLV ba tháng **không chắc là cận dưới** của CLV cả đời. Một horizon hữu hạn phải được gọi đúng horizon và hạn chế so với các tổ chức dùng lifetime horizon khác.

## 16. Thu hồi CAC (*payback*): cùng tiền, câu hỏi khác CLV

**Undiscounted accumulated contribution per acquired user**:

- Cuối M1: \(0,72(105.000)=\boxed{75.600}\) VND, **chưa đủ** trả CAC 90.000.
- Cuối M2: \(75.600+0,63(105.000)=75.600+66.150=\boxed{141.750}\) VND, **vượt** CAC.
- Cuối M3: \(141.750+47.250=\boxed{189.000}\) VND.

Nếu chiết khấu về t0:

- Cuối M1: **74.851,49** VND/user, dưới 90.000.
- Cuối M2 cộng dồn: \(74.851,49+64.846,58=\boxed{139.698,07}\) VND/user, vượt 90.000.

**Kết luận đúng:** theo dự báo, *contribution payback* đạt **muộn nhất vào cuối M2** theo quy ước theo tháng. Không thể nói “hoàn vốn vào ngày thứ 37” nếu chưa có lịch tiền theo ngày hoặc giả định phân phối giao dịch trong tháng.

**Payback contribution không phải thời điểm công ty hết lỗ ròng**: các khoản fixed costs có thể phát sinh ở những tháng khác và chưa được mô hình hóa. Thu hồi dự kiến M2 cũng không đảm bảo dòng tiền mặt đến đủ vì thanh toán với đối tác, công nợ và chargebacks có lịch riêng.

### Ratio nào có thể dùng?

\[
\mathrm{PVContribution}_3/CAC
=185.558,45/90.000
\approx\boxed{2,06}.
\]

Đây là tỷ số **PV contribution trước CAC so với CAC**, không phải “revenue LTV/CAC” hay bằng chứng một quy tắc 3× nào đó áp dụng phổ quát. Chỉ số có thể hữu ích để so **cùng định nghĩa/horizon/kỳ chiết khấu**; để quyết định còn cần rủi ro, overhead, nguồn vốn và tăng trưởng.

## 17. Phân tích độ nhạy: CLV là hàm của giả định

Dùng **cùng 100 user, cùng unit economics và horizon**. Mỗi hàng sau đổi **một giả định** so với baseline; **không cộng các kịch bản** với nhau.

| Kịch bản | Điều thay đổi | Net expected CLV 3m sau CAC |
| --- | --- | ---: |
| **Baseline** | p=(60%,45%,30%), q=(1,2;1,4;1,5), CM=105k, CAC=90k, r=1% | **95.558 VND/user** |
| **Giao dịch M2/M3 thấp hơn 20% theo p** | p2=36%, p3=24%; M1 giữ như quan sát | **73.417 VND/user** |
| **Contribution/order giảm 10.000 VND** | CM=95.000 ở cả ba tháng; CAC giữ nguyên | **77.886 VND/user** |
| **CAC tăng lên 120.000 VND** | Chi thu hút cho cohort tăng lên 12 triệu, mọi thứ khác giữ nguyên | **65.558 VND/user** |
| **Không chiết khấu** | r=0%, mọi giả định khác giữ nguyên | **99.000 VND/user** |

Phép tính của kịch bản giảm xác suất giao dịch:

\[
\mathrm{CLV}^{\mathrm{lowActivity}}
=105.000\left(
\frac{0,72}{1,01}
+\frac{0,36(1,4)}{1,01^2}
+\frac{0,24(1,5)}{1,01^3}
\right)-90.000
\approx\boxed{73.417}.
\]

**Đây là kịch bản nhạy cảm, không phải khoảng tin cậy thống kê.** Nó chưa cho biết xác suất p2/p3 thực sự thấp hơn 20% hay rủi ro đuôi như thế nào. Một bước làm tốt hơn là mô hình hóa **phân phối bất định** của retention, orders và CM, kiểm chứng dự báo trên nhiều cohort lịch sử đã trưởng thành.

### Vì sao thay CAC đúng 30.000 làm CLV giảm 30.000?

Vì \(CAC_0\) trừ **một lần ở t0**, các dòng tiền contribution không thay đổi. Do đó:

\[
95.558,45-(120.000-90.000)
=\boxed{65.558,45}.
\]

Không được tăng CAC và đồng thời giảm contribution mỗi đơn do “marketing cost” nếu cùng khoản marketing đã nằm trong CAC; phải tránh **double counting**.

## 18. Nguồn bất định lớn hơn số thập phân của công thức

Một công thức cho ra “95.558,4533 VND” **không có nghĩa CLV được biết tới phần lẻ đồng**.

Nguồn sai số có thể gồm:

- \(p_2,p_3\) ước lượng từ các cohort lịch sử **không giống cohort mới**.
- \(q_m\) thay đổi khi customer mix, chất lượng nguồn cung, giá và promotions đổi.
- Phí dịch vụ hoặc tỷ lệ hoa hồng không cố định theo order/partner.
- Refunds có độ trễ, dẫn đến net GBV tháng trước bị **restated**.
- Chi phí support/risk có tail cao, không ổn định khi có sự cố.
- Không phải user nào cũng có một đơn chuẩn 1 triệu; phân phối đơn thật thường **lệch phải**.
- Một user có nhiều đơn khiến quan sát theo order **không độc lập**.
- CAC attribution, organic uplift, chiết khấu và hiệu quả marketing có thể không ổn định.
- Mốc thời gian và lựa chọn những user có đủ follow-up tạo **selection/censoring bias**.

Nên báo **“khoảng 95,6 nghìn VND/user theo các giả định nêu trên”**, cùng kịch bản, dữ liệu nguồn và horizon. Không coi giá trị có nhiều chữ số sau dấu phẩy là độ chính xác dự báo.

### Nếu muốn khoảng bất định thống kê

Cần **dữ liệu cấp user** về acquisition, các đơn và contribution ở từng tháng, cohort và kênh, sau đó có thể:

1. Resample **ở cấp user** (cluster bootstrap theo user khi có nhiều đơn).
2. Ước lượng mô hình xác suất hoạt động/tần suất phù hợp.
3. Truyền bất định của \(p_m,q_m,c_m\) qua mô phỏng/ước lượng.
4. Thẩm định bằng các cohort lịch sử **ngoài mẫu theo thời gian**.
5. Báo khoảng bất định **tách với** kịch bản quản trị.

Một bảng trung bình \(p,q\) đơn thuần **không đủ** để suy phương sai CLV từng người hay CI CLV mean.

## 19. Churn, reactivation và *right censoring* trong giá trị vòng đời

Người không giao dịch M2 có thể:

- Không còn nhu cầu ở M2 nhưng quay lại M3.
- Vẫn dùng app để tìm kiếm, chưa phát sinh đơn.
- Không quan sát được do lỗi tracking/identity.
- Đã rời bỏ thực sự.
- Chỉ chưa đủ thời gian follow-up nếu cohort mới.

Vì thế, \(p_m=\Pr(\text{có đơn trong tháng }m)\) **không tự** là “retention survival” theo nghĩa người dùng không thể quay lại.

### Mô hình survival khác với mô hình số đơn

Nếu định nghĩa **churn là trạng thái hấp thụ** (đã churn thì không tái kích hoạt), có thể xây:

\[
E[CM_m]=S_m \times E[\text{CM}_m\mid\text{còn hoạt động}],
\]

với \(S_m\) là survival probability có quy tắc rõ. Nhưng nếu khách có thể **reactivate**, cần trạng thái chuyển dịch hoặc mô hình repeat purchase khác. **Không lắp mô hình survival hấp thụ** cho một sản phẩm có nhiều hành vi quay lại theo mùa mà không kiểm chứng.

### Right censoring không phải giá trị 0

Một khách đăng ký 15/11/2026 chỉ có dữ liệu đến 01/12 **chưa thể** được gán “không giao dịch ở tháng thứ ba”. Muốn so CLV theo cohort:

- Chỉ dùng cohort **đủ maturity** cho phép đo thực hiện tương ứng.
- Hoặc dùng phương pháp survival/censoring với giả định rõ.
- Giữ đúng mốc t0 và horizon từ **thời điểm thu hút**, không trộn lịch calendar month không đồng nhất.
- Công bố tỷ lệ follow-up đủ của từng nhóm.

Trong ca này, **cả 100 user cùng t0 01/09** để tránh bài toán lệch cơ hội quan sát; M2/M3 còn chưa hoàn tất **theo cutoff dự báo**, nên được tính bằng **kỳ vọng**, tuyệt đối không gán số thực hiện 0.

## 20. Giá trị kỳ vọng trên mọi khách khác giá trị trên người đã giao dịch

Tháng đầu:

\[
\Pr(\text{có giao dịch M1})=60\%.
\]

Đóng góp bình quân **trên người đã giao dịch M1**:

\[
E[CM_1\mid N_1>0]
=1,2(105.000)=\boxed{126.000\ \text{VND}}.
\]

Đóng góp **trên mọi người được thu hút**:

\[
E[CM_1]=0,60(126.000)=\boxed{75.600\ \text{VND}}.
\]

Nếu bộ phận phân tích chỉ giữ **60 người đã đặt đơn** để tính CLV rồi áp cho **100 người acquisition**, sẽ mắc **selection bias**: 40 người chưa giao dịch biến mất khỏi mẫu số.

Giá trị trên **transactor** hữu ích cho câu hỏi “một khách đã giao dịch có đóng góp bao nhiêu?”, nhưng câu hỏi **“có nên chi tiền thu hút một người mới bất kỳ?”** cần giá trị **per acquired user** — chính là lý do nhân \(p_m\).

**Giá trị trung bình không phải giá trị từng cá nhân.** Một số người có thể âm ròng, một số có thể tạo phần lớn contribution. Để target khác nhau, cần ước lượng và kiểm tra theo cohort/segment với nguồn đủ mẫu, không gán đồng loạt 95.558 VND “đảm bảo” cho từng người.

## 21. Principal/agent và ghi nhận doanh thu: không có công thức chung mọi nền tảng

Trong hợp đồng giả định ở mục 4, nền tảng là **agent**, nên doanh thu chỉ gồm phần commission 135.000 và fee 25.000. Với một mô hình **principal** kiểm soát hàng hóa/dịch vụ trước khi chuyển giao, cách trình bày doanh thu có thể khác đáng kể.

Những điểm cần xác nhận với kế toán/pháp chế nội bộ trước khi dùng thật:

1. Ai có trách nhiệm chính cung cấp dịch vụ và rủi ro giao hàng/cho thuê?
2. Ai có quyền định giá, kiểm soát tài sản/dịch vụ trước khi chuyển giao?
3. Hoa hồng/phí được **earned/recognized** ở thời điểm nào? Hoàn/hủy ảnh hưởng thế nào?
4. Thuế GTGT/thuế gián thu có nằm trong khoản thu thập dữ liệu không?
5. Khuyến mại do ai chịu — đối tác hay nền tảng? Có bị phân loại là **contra-revenue** không?
6. Có **khoản ký quỹ/tiền cọc** phải trả lại, không phải doanh thu?
7. Partner payout, công nợ và phí payment có được reconcile với ledger không?
8. Điều chỉnh cho fraud/chargeback và revenue reversals ở thời điểm nào?

**Không áp ví dụ agent thành hướng dẫn ghi nhận doanh thu pháp lý.** Đặc biệt, tiền cọc hoàn lại thường là nghĩa vụ phải trả hoặc khoản giữ hộ theo hợp đồng, không tự cộng vào doanh thu dịch vụ.

## 22. Refunds, thời điểm ghi nhận và dòng tiền: ba chiếc đồng hồ

Một đơn có thể:

- Được **tạo** ngày 29/09.
- Hoàn tất dịch vụ ngày 30/09.
- Có **refund điều chỉnh** ngày 03/10.
- Đối tác được chuyển tiền ngày 05/10.
- Phần phí xử lý thanh toán được đối soát ngày 07/10.

Các mốc không thể thay thế nhau:

| Đồng hồ | Câu hỏi |
| --- | --- |
| `order_completed_at` | Dịch vụ được hoàn tất lúc nào, thuộc kỳ doanh thu nào theo policy? |
| `refund_effective_at` | Khoản giảm trừ áp cho giao dịch/kỳ nào? |
| `cash_settled_at` | Tiền thực nhận/chuyển lúc nào? |
| `ingested_at` | Hệ thống phân tích biết đến bản ghi lúc nào? |
| `data_as_of` | Báo cáo đã biết những điều chỉnh nào tại cutoff? |

Ca này giả định mọi refund của đơn M1 đã được biết ở **08/10** và đơn vị ghi nhận đã xác định policy hợp lệ. Do đó 72 đơn có **7,2 triệu refund** trong phép tính M1. Nếu về sau xuất hiện hoàn tiền bổ sung, revenue/contribution của cùng cohort có thể **được điều chỉnh lại**, không phải “doanh thu tự sinh thêm của tháng có refund”.

**Không nhầm doanh thu với cash.** Số tiền khách trả qua cổng thanh toán có thể được nền tảng tạm giữ để chuyển cho đối tác; phần ấy không tạo revenue của agent.
## 23. Từ metric tổng sang bảng dữ liệu: ba grain không được nhân lên bởi phép join

Các lớp dữ liệu điển hình:

| Bảng | Grain / khóa duy nhất | Công việc |
| --- | --- | --- |
| **Cohort/acquisition users** | Một dòng/`user_id` | Mẫu số 100, signup t0, channel, acquisition eligibility |
| **Completed orders** | Một dòng/`order_id` | Giá thuê, service fee, trạng thái đã hoàn tất, người giao dịch |
| **Refund/adjustment ledger** | Một dòng/`refund_id` hoặc adjustment ID | Một order có thể có **nhiều** lần hoàn/điều chỉnh |
| **Order variable costs** | Một dòng/order-cost component hoặc tổng đã chuẩn hóa/order | Payment, support, risk expected, subsidy |
| **Acquisition spend** | Một dòng/`cohort_id` × cost source có chính sách attribution | CAC cohort tại t0 |
| **Monthly customer outcomes** | Một dòng/`user_id` × tháng theo t0 | Có giao dịch, số đơn, contribution |
| **CLV model** | Một dòng/`cohort_id` × model version × horizon | Các \(p_m,q_m,c_m,r,CAC\), cutoff và dự báo |

**Không join thẳng `orders` với nhiều `refunds` và nhiều `cost_lines` rồi SUM tất cả**. Một đơn có hai lần refund và ba khoản cost sẽ thành **sáu dòng**; tiền thuê, commission và các khoản có thể bị nhân. Cách đúng là **aggregate mỗi nguồn về order ID trước**, sau đó join one-to-one.

Tương tự, không join **acquisition spend 9 triệu** vào 72 order rows rồi `SUM(acquisition_spend)`; tổng sẽ thành **648 triệu** nếu lặp trên mỗi order. CAC phải được tính ở grain **cohort/user acquired**, sau khi đã biết số người duy nhất.

### Sơ đồ luồng đối soát

~~~mermaid
flowchart TD
    A["100 acquired users at t0"] --> B["User-month exposure frame"]
    C["Canonical completed orders"] --> D["Order grain ledger"]
    E["Refund adjustments"] --> F["Refund sum / order_id"]
    F --> D
    G["Variable costs / order"] --> D
    D --> H["Orders + platform revenue + contribution by user-month"]
    B --> H
    H --> I["M1 realized metrics"]
    H --> J["Historical mature cohorts for p/q/c forecasts"]
    K["Cohort CAC spend"] --> L["PV contribution - CAC"]
    I --> L
    J --> L
    L --> M["Versioned CLV3 + sensitivity + decision"]
~~~

Một dashboard giá trị khách hàng tốt cần hiển thị **100 user**, **60 transactors M1**, **72 orders M1**, **nguồn tiền theo order** và **giả định tương lai** dưới dạng các trường khác nhau.

## 24. Python/pandas: dựng 100 user và đúng 72 đơn M1

Đoạn code **tự chứa**, chỉ cần Python, pandas, NumPy. Các đơn được tạo để khớp **chính xác** bảng giả định: 12 người đầu có **2 đơn/người**, 48 người tiếp có **1 đơn/người**, 40 người cuối **0 đơn**.

~~~python
import numpy as np
import pandas as pd

N_ACQUIRED = 100
CAC_SPEND_VND = 9_000_000
CAC_PER_ACQUIRED = CAC_SPEND_VND / N_ACQUIRED
FIXED_ALLOCATED_M1_VND = 2_000_000

ids = [f"U{i:03d}" for i in range(1, N_ACQUIRED + 1)]
order_counts = [2] * 12 + [1] * 48 + [0] * 40
assert len(order_counts) == N_ACQUIRED
assert sum(order_counts) == 72
assert sum(n > 0 for n in order_counts) == 60

users = pd.DataFrame({
    "user_id": ids,
    "cohort_id": "C2026-09-01",
    "signup_at": pd.Timestamp("2026-09-01T00:00:00+07:00"),
    "orders_m1_expected_from_fabricated_ledger": order_counts,
})
assert users["user_id"].is_unique

# Tạo chính xác 72 order IDs độc nhất, M1 đã hoàn tất.
records = []
for user_id, n_orders in zip(ids, order_counts):
    for _ in range(n_orders):
        records.append({
            "order_id": f"O{len(records) + 1:03d}",
            "user_id": user_id,
            "completed_at": pd.Timestamp(
                "2026-09-15T12:00:00+07:00"
            ),
            "gross_booking_vnd": 1_000_000,
            "refund_vnd": 100_000,
            "service_fee_vnd": 25_000,
            "commission_rate": .15,
            "payment_cost_vnd": 18_000,
            "support_cost_vnd": 12_000,
            "expected_risk_cost_vnd": 5_000,
            "pickup_subsidy_vnd": 20_000,
        })

orders = pd.DataFrame(records)
assert len(orders) == 72
assert orders["order_id"].is_unique
assert orders["user_id"].nunique() == 60
assert set(orders["user_id"]).issubset(set(users["user_id"]))

month_start = pd.Timestamp("2026-09-01T00:00:00+07:00")
month_end = pd.Timestamp("2026-10-01T00:00:00+07:00")

assert (orders["completed_at"] >= month_start).all()
assert (orders["completed_at"] < month_end).all()
assert CAC_PER_ACQUIRED == 90_000

print("Acquired users:", len(users))
print("M1 transactors:", orders["user_id"].nunique())
print("M1 completed orders:", len(orders))
~~~

**Ý nghĩa của code:** đây là dữ liệu tạo minh họa, không phải đọc log giao dịch thật. Việc gán cùng ngày hoàn tất cho 72 đơn chỉ giúp giữ phép tính dễ tái lập, **không biểu thị distribution of order timing** ngoài đời. Dữ liệu nguồn thực phải được build từ order ledger, kiểm status, refund, timezone và dedup.

## 25. Python: waterfall từng đơn và đối soát M1

Chạy tiếp từ `orders` ở mục 24.

~~~python
o = orders.copy()

o["net_booking_vnd"] = (
    o["gross_booking_vnd"] - o["refund_vnd"]
)
o["commission_vnd"] = (
    o["net_booking_vnd"] * o["commission_rate"]
).round().astype("int64")

o["partner_payout_vnd"] = (
    o["net_booking_vnd"] - o["commission_vnd"]
)
o["platform_revenue_vnd"] = (
    o["commission_vnd"] + o["service_fee_vnd"]
)

variable_components = [
    "payment_cost_vnd",
    "support_cost_vnd",
    "expected_risk_cost_vnd",
    "pickup_subsidy_vnd",
]
o["variable_cost_vnd"] = o[variable_components].sum(axis=1)
o["contribution_vnd"] = (
    o["platform_revenue_vnd"] - o["variable_cost_vnd"]
)
o["cash_collected_net_refund_vnd"] = (
    o["gross_booking_vnd"]
    + o["service_fee_vnd"]
    - o["refund_vnd"]
)

assert (o["net_booking_vnd"] >= 0).all()
assert (o["commission_vnd"] == 135_000).all()
assert (o["platform_revenue_vnd"] == 160_000).all()
assert (o["variable_cost_vnd"] == 55_000).all()
assert (o["contribution_vnd"] == 105_000).all()
assert (o["partner_payout_vnd"] == 765_000).all()
assert (o["cash_collected_net_refund_vnd"] == 925_000).all()
assert (
    o["cash_collected_net_refund_vnd"]
    == o["partner_payout_vnd"] + o["platform_revenue_vnd"]
).all()

sum_cols = [
    "gross_booking_vnd", "refund_vnd", "net_booking_vnd",
    "commission_vnd", "service_fee_vnd",
    "partner_payout_vnd", "platform_revenue_vnd",
    "cash_collected_net_refund_vnd",
    "variable_cost_vnd", "contribution_vnd",
]
totals = o[sum_cols].sum().astype("int64")

assert totals["gross_booking_vnd"] == 72_000_000
assert totals["refund_vnd"] == 7_200_000
assert totals["net_booking_vnd"] == 64_800_000
assert totals["commission_vnd"] == 9_720_000
assert totals["service_fee_vnd"] == 1_800_000
assert totals["partner_payout_vnd"] == 55_080_000
assert totals["platform_revenue_vnd"] == 11_520_000
assert totals["cash_collected_net_refund_vnd"] == 66_600_000
assert totals["variable_cost_vnd"] == 3_960_000
assert totals["contribution_vnd"] == 7_560_000

month1_operating_result = (
    totals["contribution_vnd"]
    - CAC_SPEND_VND
    - FIXED_ALLOCATED_M1_VND
)
assert month1_operating_result == -3_440_000

print("Order economics M1:")
print(totals)
print("Illustrative operating result M1:", month1_operating_result)
~~~

### Vì sao kiểm từng order trước khi kiểm tổng?

Nếu một order có `refund_vnd > gross_booking_vnd` do lỗi, phép tổng vẫn có thể “trùng kỳ” khi các order khác bù lại. Nên kiểm **constraints ở cấp order**, currency, IDs và trạng thái. Với số tiền có phần lẻ trong hợp đồng thật, cần policy rounding theo đồng hoặc đơn vị tiền nhỏ nhất; không tự ép tất cả giá trị thập phân từ hệ thống float thành “đúng”.

## 26. Python: giữ cả 40 user chưa có đơn trong mẫu số

~~~python
order_by_user = (
    o.groupby("user_id", as_index=False)
     .agg(
         completed_orders=("order_id", "nunique"),
         platform_revenue_vnd=("platform_revenue_vnd", "sum"),
         variable_cost_vnd=("variable_cost_vnd", "sum"),
         contribution_vnd=("contribution_vnd", "sum"),
     )
)

per_user = users[["user_id", "cohort_id"]].merge(
    order_by_user,
    how="left",
    on="user_id",
    validate="one_to_one",
)

for col in [
    "completed_orders", "platform_revenue_vnd",
    "variable_cost_vnd", "contribution_vnd"
]:
    per_user[col] = per_user[col].fillna(0).astype("int64")

per_user["has_completed_m1"] = (
    per_user["completed_orders"] > 0
)

assert len(per_user) == 100
assert per_user["user_id"].is_unique
assert per_user["has_completed_m1"].sum() == 60
assert (per_user["completed_orders"] == 0).sum() == 40
assert per_user["completed_orders"].sum() == 72
assert per_user["platform_revenue_vnd"].sum() == 11_520_000
assert per_user["contribution_vnd"].sum() == 7_560_000

per_acquired = (
    per_user["contribution_vnd"].sum() / len(per_user)
)
per_transactor = (
    per_user["contribution_vnd"].sum()
    / per_user["has_completed_m1"].sum()
)

assert np.isclose(per_acquired, 75_600)
assert np.isclose(per_transactor, 126_000)
assert np.isclose(CAC_SPEND_VND / len(per_user), 90_000)

print("Contribution per acquired user:", per_acquired)
print("Contribution per M1 transactor:", per_transactor)
print("CAC per acquired user:", CAC_PER_ACQUIRED)
~~~

Điều kiện để `fillna(0)` hợp lệ ở đây là: **bảng đơn M1 đã được xác nhận đầy đủ** tại `data_as_of`; không có order row nghĩa là **không có completed order**. Nếu nguồn bị backlog hoặc thiếu trạng thái, `NaN` không tự tương đương “không mua”.

Việc `LEFT JOIN` từ **100 acquired users** thay vì bắt đầu từ 72 orders chính là cách tránh làm CLV/user bị cao do đánh rơi **40 người có contribution M1 bằng 0**.

## 27. Python: tính CLV ba tháng và xác minh doanh thu dự kiến

~~~python
forecast = pd.DataFrame([
    # month index, label, transactor probability, orders/transactor, state
    (1, "2026-09", .60, 1.2, "observed_M1"),
    (2, "2026-10", .45, 1.4, "forecast_M2"),
    (3, "2026-11", .30, 1.5, "forecast_M3"),
], columns=[
    "month_index", "month_label",
    "p_transact", "orders_if_transacting", "status"
])

HORIZON_MONTHS = 3
MONTHLY_DISCOUNT_RATE = .01
CONTRIBUTION_PER_ORDER_VND = 105_000
REVENUE_PER_ORDER_VND = 160_000
VARIABLE_COST_PER_ORDER_VND = 55_000

forecast["expected_orders_per_acquired"] = (
    forecast["p_transact"] * forecast["orders_if_transacting"]
)
forecast["expected_orders_cohort"] = (
    forecast["expected_orders_per_acquired"] * N_ACQUIRED
)
forecast["revenue_cohort_vnd"] = (
    forecast["expected_orders_cohort"] * REVENUE_PER_ORDER_VND
)
forecast["variable_cost_cohort_vnd"] = (
    forecast["expected_orders_cohort"] * VARIABLE_COST_PER_ORDER_VND
)
forecast["contribution_cohort_vnd"] = (
    forecast["expected_orders_cohort"] * CONTRIBUTION_PER_ORDER_VND
)
forecast["pv_contribution_per_acquired_vnd"] = (
    forecast["expected_orders_per_acquired"]
    * CONTRIBUTION_PER_ORDER_VND
    / (1 + MONTHLY_DISCOUNT_RATE) ** forecast["month_index"]
)

assert np.allclose(
    forecast["expected_orders_cohort"], [72, 63, 45]
)
assert np.allclose(
    forecast["revenue_cohort_vnd"],
    [11_520_000, 10_080_000, 7_200_000]
)
assert np.allclose(
    forecast["variable_cost_cohort_vnd"],
    [3_960_000, 3_465_000, 2_475_000]
)
assert np.allclose(
    forecast["contribution_cohort_vnd"],
    [7_560_000, 6_615_000, 4_725_000]
)

assert np.isclose(forecast["expected_orders_cohort"].sum(), 180)
assert np.isclose(forecast["revenue_cohort_vnd"].sum(), 28_800_000)
assert np.isclose(forecast["variable_cost_cohort_vnd"].sum(), 9_900_000)
assert np.isclose(forecast["contribution_cohort_vnd"].sum(), 18_900_000)

pv_contribution = forecast["pv_contribution_per_acquired_vnd"].sum()
clv_after_cac = pv_contribution - CAC_PER_ACQUIRED

assert np.isclose(pv_contribution, 185_558.45330636387)
assert np.isclose(clv_after_cac, 95_558.45330636387)
assert np.isclose(
    clv_after_cac * N_ACQUIRED, 9_555_845.330636387
)

print(forecast)
print("PV contribution per acquired user:", pv_contribution)
print("Net expected CLV3 after CAC:", clv_after_cac)
~~~

**Phân biệt hai thời điểm:** M1 được biết ở cutoff **08/10**, nhưng các giá trị PV được **quy về t0 01/09** cho câu hỏi kinh tế của acquisition cohort. Đây là một **ước lượng cập nhật sau tháng 1**, không phải mô hình được đánh giá “đúng khả năng dự báo tại ngày signup”. Nếu muốn backtest quyết định thu hút tại 01/09, phải sử dụng **chỉ các feature/cohort đã biết trước 01/09**, không dùng dữ liệu M1 sau đó làm đầu vào lịch sử.

## 28. Python: so kịch bản và payback, không đánh đồng với CI

~~~python
p_base = np.array([.60, .45, .30])
q_base = np.array([1.2, 1.4, 1.5])

def clv_horizon(p, q, margin_per_order, cac, monthly_rate):
    assert len(p) == len(q) == 3
    assert all(0 <= v <= 1 for v in p)
    assert all(v >= 1 for v in q)  # q là đơn kỳ vọng khi đã có đơn
    assert monthly_rate > -1

    discounted = [
        p[m - 1] * q[m - 1] * margin_per_order
        / (1 + monthly_rate) ** m
        for m in range(1, 4)
    ]
    return sum(discounted) - cac

scenarios = {
    "baseline": clv_horizon(
        p_base, q_base, 105_000, 90_000, .01
    ),
    "future_active_prob_minus_20_percent": clv_horizon(
        np.array([.60, .36, .24]), q_base, 105_000, 90_000, .01
    ),
    "all_month_margin_95k_stress_test": clv_horizon(
        p_base, q_base, 95_000, 90_000, .01
    ),
    "cac_120k": clv_horizon(
        p_base, q_base, 105_000, 120_000, .01
    ),
    "zero_discount": clv_horizon(
        p_base, q_base, 105_000, 90_000, 0.
    ),
}

assert np.isclose(scenarios["baseline"], 95_558.45330636387)
assert np.isclose(
    scenarios["future_active_prob_minus_20_percent"],
    73_417.05967479406
)
assert np.isclose(
    scenarios["all_month_margin_95k_stress_test"],
    77_886.21965813875
)
assert np.isclose(scenarios["cac_120k"], 65_558.45330636387)
assert np.isclose(scenarios["zero_discount"], 99_000)

# Contribution payback theo cuối tháng, không suy ra ngày cụ thể.
per_month_undiscounted = (
    forecast["expected_orders_per_acquired"] * 105_000
)
per_month_discounted = (
    forecast["pv_contribution_per_acquired_vnd"]
)

assert per_month_undiscounted.iloc[0] < CAC_PER_ACQUIRED
assert per_month_undiscounted.iloc[:2].sum() > CAC_PER_ACQUIRED
assert per_month_discounted.iloc[0] < CAC_PER_ACQUIRED
assert per_month_discounted.iloc[:2].sum() > CAC_PER_ACQUIRED

print(pd.Series(scenarios).round(2))
print("Payback by end of M2 in both conventions (under assumptions)")
~~~

**Về phép stress-test unit margin 95.000:** kịch bản này thay contribution **ở cả M1, M2, M3** như một **bài kiểm thử nhạy cảm toàn bộ unit economics**. Vì **M1 đã được quan sát là 105.000** trong dữ liệu giả định, đây **không phải** dự báo rằng tháng 9 bỗng thay đổi trong lịch sử. Nếu chỉ lo chi phí tương lai tăng, cần giữ M1 ở 105.000 và giảm contribution **riêng M2/M3**, cho một kết quả khác. Hãy ghi rõ đó là *counterfactual sensitivity*, không gọi là “dự báo mới sau cutoff”.

## 29. R: tính lại cùng cohort, CAC, chiết khấu và sensitivity

Đoạn **base R** tự chứa, tái lập cùng bộ số học mà không dùng dữ liệu thật:

~~~r
n_acquired <- 100L
acquisition_cost_vnd <- 9000000
fixed_allocated_m1_vnd <- 2000000

orders_per_user_m1 <- c(rep(2L, 12), rep(1L, 48), rep(0L, 40))
stopifnot(
  length(orders_per_user_m1) == n_acquired,
  sum(orders_per_user_m1) == 72,
  sum(orders_per_user_m1 > 0) == 60
)

gross_per_order <- 1000000
refund_per_order <- 100000
net_booking <- gross_per_order - refund_per_order
commission <- 0.15 * net_booking
service_fee <- 25000
platform_revenue <- commission + service_fee
partner_payout <- net_booking - commission
cash_collected <- gross_per_order + service_fee - refund_per_order

variable_cost <- 18000 + 12000 + 5000 + 20000
contribution_per_order <- platform_revenue - variable_cost

stopifnot(
  net_booking == 900000,
  commission == 135000,
  platform_revenue == 160000,
  partner_payout == 765000,
  cash_collected == 925000,
  contribution_per_order == 105000,
  cash_collected == partner_payout + platform_revenue
)

n_orders_m1 <- sum(orders_per_user_m1)
platform_revenue_m1 <- n_orders_m1 * platform_revenue
variable_cost_m1 <- n_orders_m1 * variable_cost
contribution_m1 <- n_orders_m1 * contribution_per_order

stopifnot(
  n_orders_m1 == 72,
  platform_revenue_m1 == 11520000,
  variable_cost_m1 == 3960000,
  contribution_m1 == 7560000,
  contribution_m1 - acquisition_cost_vnd
    - fixed_allocated_m1_vnd == -3440000
)

months <- data.frame(
  m = 1:3,
  p_transact = c(.60, .45, .30),
  orders_if_transacting = c(1.2, 1.4, 1.5)
)
months$expected_orders_per_user <- with(
  months, p_transact * orders_if_transacting
)
months$expected_orders_cohort <- (
  n_acquired * months$expected_orders_per_user
)
months$contribution_cohort <- (
  months$expected_orders_cohort * contribution_per_order
)

rate_monthly <- .01
months$pv_contribution_per_user <- with(
  months,
  expected_orders_per_user * contribution_per_order /
    (1 + rate_monthly) ^ m
)

cac_user <- acquisition_cost_vnd / n_acquired
pv_contribution <- sum(months$pv_contribution_per_user)
net_clv_3 <- pv_contribution - cac_user

stopifnot(
  isTRUE(all.equal(months$expected_orders_cohort, c(72, 63, 45))),
  isTRUE(all.equal(sum(months$contribution_cohort), 18900000)),
  isTRUE(all.equal(pv_contribution, 185558.45330636387)),
  isTRUE(all.equal(net_clv_3, 95558.45330636387))
)

clv_scenario <- function(p, q, margin, cac = 90000, rate = .01) {
  stopifnot(length(p) == 3L, length(q) == 3L, rate > -1)
  sum(p * q * margin / (1 + rate) ^ (1:3)) - cac
}

stopifnot(
  isTRUE(all.equal(
    clv_scenario(c(.60, .36, .24), c(1.2, 1.4, 1.5), 105000),
    73417.05967479406
  )),
  isTRUE(all.equal(
    clv_scenario(c(.60, .45, .30), c(1.2, 1.4, 1.5), 95000),
    77886.21965813875
  ))
)

print(months)
cat("CAC VND/user:", cac_user, "\n")
cat("Expected 3-month CLV after CAC:", round(net_clv_3, 2), "\n")
~~~

**Tại sao Python và R phải khớp?** Vì đây là cùng 100 acquired users, 72 đơn M1, một order waterfall và một bảng giả định M2/M3. Nếu không khớp, kiểm thời điểm chiết khấu \(m=1\), mẫu số CAC, tiền VND hay triệu, các dấu refund và việc trừ CAC một lần.

## 30. PostgreSQL: tính M1 từ user frame và order/refund ledger

Ba bảng **minh họa**:

- `eligible_acquired_users(user_id, cohort_id, signup_at, is_test)`: **một hàng/user**.
- `canonical_completed_orders(order_id, user_id, completed_at, gross_booking_vnd, service_fee_vnd, commission_rate, payment_cost_vnd, support_cost_vnd, expected_risk_cost_vnd, pickup_subsidy_vnd, snapshot_id)`: **một hàng/order tại snapshot**, chỉ đơn đã hoàn tất đúng chính sách.
- `canonical_refund_adjustments(refund_id, order_id, refund_vnd, recorded_at)`: mỗi refund **một bản logical**, có thể nhiều refund/order.

Ví dụ SQL PostgreSQL dưới đây tính theo **cohort ID có 100 user**; `snapshot_id` được giả định trỏ tới order ledger đã materialize theo **cutoff 08/10/2026**. Đây là **schema minh họa**, không khẳng định những bảng này có sẵn.

~~~sql
WITH
params AS (
    SELECT
        'C2026-09-01'::text AS cohort_id,
        '2026-10-08T00:00:00+07'::text AS snapshot_id,
        TIMESTAMPTZ '2026-09-01 00:00:00+07' AS month_start,
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS month_end,
        TIMESTAMPTZ '2026-10-08 00:00:00+07' AS data_as_of
),
frame AS (
    SELECT u.user_id
    FROM eligible_acquired_users AS u
    CROSS JOIN params AS p
    WHERE u.cohort_id = p.cohort_id
      AND u.is_test = FALSE
),
completed AS (
    SELECT o.*
    FROM canonical_completed_orders AS o
    CROSS JOIN params AS p
    WHERE o.snapshot_id = p.snapshot_id
      AND o.completed_at >= p.month_start
      AND o.completed_at < p.month_end
),
refund_per_order AS (
    SELECT
        r.order_id,
        SUM(r.refund_vnd) AS refund_vnd
    FROM canonical_refund_adjustments AS r
    CROSS JOIN params AS p
    WHERE r.recorded_at < p.data_as_of
    GROUP BY r.order_id
),
order_with_refund AS (
    SELECT
        o.*,
        COALESCE(r.refund_vnd, 0) AS refund_vnd
    FROM completed AS o
    LEFT JOIN refund_per_order AS r
      ON r.order_id = o.order_id
    -- Refund > giá thuê là lỗi cần quarantine/upstream QA;
    -- điều kiện sau không tự biến lỗi thành số 0.
    WHERE COALESCE(r.refund_vnd, 0) BETWEEN 0 AND o.gross_booking_vnd
),
order_econ AS (
    SELECT
        order_id, user_id,
        gross_booking_vnd,
        refund_vnd,
        (gross_booking_vnd - refund_vnd) AS net_booking_vnd,
        ROUND(
            (gross_booking_vnd - refund_vnd) * commission_rate
        ) AS commission_vnd,
        service_fee_vnd,
        (
            payment_cost_vnd + support_cost_vnd
            + expected_risk_cost_vnd + pickup_subsidy_vnd
        ) AS variable_cost_vnd
    FROM order_with_refund
),
by_user AS (
    SELECT
        user_id,
        COUNT(*) AS completed_orders,
        SUM(gross_booking_vnd) AS gross_booking_vnd,
        SUM(refund_vnd) AS refund_vnd,
        SUM(net_booking_vnd) AS net_booking_vnd,
        SUM(commission_vnd + service_fee_vnd) AS platform_revenue_vnd,
        SUM(variable_cost_vnd) AS variable_cost_vnd,
        SUM(commission_vnd + service_fee_vnd - variable_cost_vnd)
            AS contribution_vnd
    FROM order_econ
    GROUP BY user_id
),
user_frame AS (
    SELECT
        f.user_id,
        COALESCE(b.completed_orders, 0) AS completed_orders,
        COALESCE(b.gross_booking_vnd, 0) AS gross_booking_vnd,
        COALESCE(b.refund_vnd, 0) AS refund_vnd,
        COALESCE(b.net_booking_vnd, 0) AS net_booking_vnd,
        COALESCE(b.platform_revenue_vnd, 0) AS platform_revenue_vnd,
        COALESCE(b.variable_cost_vnd, 0) AS variable_cost_vnd,
        COALESCE(b.contribution_vnd, 0) AS contribution_vnd
    FROM frame AS f
    LEFT JOIN by_user AS b ON f.user_id = b.user_id
)
SELECT
    COUNT(*) AS acquired_users,
    COUNT(*) FILTER (WHERE completed_orders > 0) AS m1_transactors,
    SUM(completed_orders) AS completed_orders_m1,
    SUM(gross_booking_vnd) AS gross_booking_vnd_m1,
    SUM(refund_vnd) AS refund_vnd_m1,
    SUM(net_booking_vnd) AS net_booking_vnd_m1,
    SUM(platform_revenue_vnd) AS platform_revenue_vnd_m1,
    SUM(variable_cost_vnd) AS variable_cost_vnd_m1,
    SUM(contribution_vnd) AS contribution_vnd_m1,
    ROUND(
        SUM(contribution_vnd)::numeric / NULLIF(COUNT(*), 0), 2
    ) AS contribution_per_acquired_vnd
FROM user_frame;
~~~

### Kết quả mong đợi nếu bảng nguồn chứa đúng ca học tập

- Acquired users **100**, transactors **60**, completed orders **72**.
- Gross booking **72.000.000**, refunds **7.200.000**, net booking **64.800.000**.
- Platform revenue **11.520.000**, variable costs **3.960.000**, contribution **7.560.000 VND**.
- Contribution / acquired user **75.600 VND**.

### Các kiểm tra không được bỏ khi chạy trên hệ thống thật

1. **Frame user duy nhất:** `cohort_id` và `user_id` không có duplicate; trạng thái test/bot chính xác.
2. **Order grain:** `order_id` đúng một dòng ở `completed`; nếu có nhiều event COMPLETED cùng order, phải canonicalize theo order state trước.
3. **Refund grain:** nhiều refund/order được **aggregate trước khi join**. `COUNT(DISTINCT order_id)` không chữa việc `SUM` tiền thuê bị nhân do join sai.
4. **Late refunds:** refund thuộc đơn tháng 9 có thể đến tháng 10; `data_as_of` quyết định bản nào đã biết; báo restatement khi số kỳ cũ đổi.
5. **Refund anomaly:** `WHERE refund <= gross` trong ví dụ **loại** bản nghi lỗi; cần đếm và quarantine **riêng** chứ không lặng lẽ bỏ khỏi KPI được công bố.
6. **Service fee/commission:** hợp đồng có thể điều chỉnh khi hoàn tiền; ví dụ giả định fee cố định, commission trên net GBV.
7. **Đơn vị:** tiền nguyên VND, tỷ lệ commission dạng **0,15** thay vì **15**.
8. **Time:** `completed_at` là timestamp nghiệp vụ chứ không phải `ingested_at`, mốc [start,end) theo timezone đúng.
9. **Source snapshot:** `snapshot_id` là mô tả nhất quán của cả order/refund/contract; không tự ghép order snapshot cũ với refund vượt cutoff.
10. **Chi phí và CAC:** các cost components không có CAC, CAC nằm trên cohort; một `SUM(CAC)` qua order rows sẽ nhân sai.
11. **Kế toán:** `platform_revenue_vnd` là **quy tắc agent giả định**, phải được xác nhận trước khi đưa vào báo cáo tài chính.
12. **Quyền truy cập:** chỉ dùng trường cần thiết, không đưa thông tin thanh toán nhạy cảm vào bảng phân tích.

## 31. Kiểm định mô hình trên cohort đã trưởng thành và theo thời gian

Một CLV dự báo có thể **đúng về phép cộng nhưng sai về khả năng dự đoán**. Kế hoạch validation:

1. **Backtest theo cutoff thật:** tại mỗi t0/cutoff lịch sử, chỉ dùng thông tin **đã có lúc đó** để ước lượng \(p_m,q_m,c_m\).
2. **Giữ các cohort sau ngoài mẫu:** dự báo theo cohort M1/M2/M3 rồi so với số thực tế sau khi đủ follow-up và refund lag.
3. Đánh giá **calibration** của xác suất có giao dịch, không chỉ AUC cho yes/no.
4. Đo MAE/bias của **orders/user**, **platform revenue/user**, **contribution/user** ở từng tháng.
5. Phân tích lỗi theo **channel, device, vùng, tenure, campaign, new vs repeat** mà không trộn mẫu số.
6. Kiểm độ nhạy khi **giá thuê/take rate/cost-to-serve** dịch chuyển.
7. Báo **độ phân tán, percentiles, tail risks**, không chỉ mean trên 100 user.
8. Nếu ước lượng ở user-level, kiểm trọng số và sự phụ thuộc của các đơn trong cùng user.
9. Kiểm những kỳ có **late refunds/chargebacks** và tái báo theo as-of nhất quán.
10. Ghi `model_version`, `metric_definition_version`, `source_cutoff`, forecast horizon và approver.

**Một bảng p/q minh họa không phải kết quả validation.** Muốn dùng để tăng ngân sách acquisition thật, cần kiểm accuracy, profitability constraints và kịch bản giảm hiệu quả khi scale.
## 32. So CLV giữa nhóm khách: điều chỉnh mix và không dùng giá trị trung bình như chân lý

Nếu muốn so khách từ kênh Organic/Paid hoặc các phân khúc hành vi, phải chốt:

- **Cùng horizon** ba tháng và **cùng thời điểm t0**.
- CAC có tính cả creative, media, agency, sales, incentive, attribution nào?
- Commission rate, fee, refunds và cost-to-serve có tương đương?
- Nhóm A và B khác về **khu vực, nguồn cung, mục đích thuê, giá tài sản, thời gian** không?
- Follow-up đủ cho mọi user? Nếu không, dự báo hoặc survival/censoring được xử lý ra sao?
- Giá trị báo trên **mọi user acquired**, không chỉ những người mua.
- Mẫu số n, khoảng bất định, người có giá trị âm và phân phối tail được công bố.

### Sai lầm mix thường gặp

Một tháng tăng tỷ lệ khách có nhu cầu thuê cao sẽ làm **GBV/user gộp** và có thể CLV dự báo tăng, ngay cả khi **từng kênh có giá trị giảm**. Điều này có thể do thay đổi cơ cấu hoặc acquisition strategy chứ không tự chứng minh UX làm tốt hơn.

Khi so, nên tính:

\[
\mathrm{CLV}_{cohort}
=\sum_s w_s\,\mathrm{CLV}_s
\]

nếu mọi \(\mathrm{CLV}_s\) cùng metric, cùng discount date và \(w_s\) là tỷ trọng **acquired users**. Có thể **chuẩn hóa về cơ cấu kênh tham chiếu** để tách đổi mix khỏi đổi kết quả bên trong.

**Không lấy CLV cao của một nhóm nhỏ rồi nhân với toàn bộ khách mới** khi mở rộng ngân sách. Những khách đến sau có thể có propensity thấp hơn, CAC tăng hoặc nguồn cung bị giới hạn; CLV theo marginal acquired user có thể thấp hơn cohort trung bình.

## 33. Marketing CAC, attribution và lợi ích tăng thêm không đồng nghĩa

Giả sử công ty chi thêm tiền quảng cáo và có nhiều signup hơn. Tỷ số CAC mô tả:

\[
\frac{\text{acquisition spend được quy cho cohort}}{\text{user acquired theo hợp đồng đo}}.
\]

Nó **không tự chứng minh** quảng cáo tạo ra toàn bộ số signup quan sát:

- Một số người có thể đăng ký Organic dù không thấy quảng cáo.
- Marketing tác động lên nhu cầu có sẵn, người dùng có thể chuyển kênh nhưng không tăng số khách thực sự.
- Attribution last-touch có thể chuyển công lao từ kênh khác.
- Ưu đãi có thể làm tăng CAC hoặc giảm contribution nhưng không được ghi đồng nhất trong các bảng.
- Chỉ nhìn những user đăng ký sau khi bấm quảng cáo có thể loại bỏ đối chứng và tạo selection bias.

### Chỉ số để quyết định mở rộng acquisition

- **Expected CLV contribution after CAC** theo cohort/kênh, với forecast uncertainty.
- **Marginal CAC / incremental users** nếu có thiết kế đánh giá quảng cáo.
- **Contribution payback** và nhu cầu vốn để chịu lỗ giai đoạn đầu.
- **Net contribution / eligible acquired user**, không chỉ ROAS đo theo gross GBV.
- **Guardrails:** refund, cancellation, support load, gian lận, supply, khách/đối tác bị ảnh hưởng.
- **Đánh giá incrementality:** A/B holdout, geo-experiment hoặc thiết kế nhân quả có giả định rõ, khi thích hợp.

**Một CLV mô tả dương không phải bằng chứng chiến dịch marketing gây ra giá trị mới.** Câu hỏi “khách này đáng giá bao nhiêu?” khác “nếu tăng ngân sách cho kênh này, giá trị kinh tế ròng tăng bao nhiêu?”.

## 34. Khi dự báo CLV thấp hoặc âm, xử lý thế nào?

Trước khi gắn nhãn một user là “không có giá trị”, cần xét:

1. **Độ trưởng thành:** người mới chưa kịp mua có thể vẫn tạo đơn trong tương lai.
2. **Nguồn dữ liệu:** event/order thiếu, refund đổ nhầm kỳ, identity lặp.
3. **Mục tiêu:** không phải mọi khách đều cần tạo lợi nhuận ngay; có thể có chiến lược tăng cung/cầu, nhưng giá trị dài hạn phải được chứng minh.
4. **Chi phí phân bổ:** khách hàng có bị gán chi phí cố định tùy tiện không?
5. **Không chắc chắn:** một ước lượng âm nhẹ có thể nằm trong khoảng sai số rất lớn.
6. **Chi phí phục vụ về sau:** các khách có nhiều ticket/refund có đóng góp khác trung bình không?
7. **Quyền riêng tư và công bằng:** không dùng dự báo giá trị để từ chối quyền lợi hoặc đối xử không phù hợp với người dùng.

**Không xóa khách khỏi báo cáo vì dự báo CLV âm**; đó có thể là một phần thực của hệ kinh tế. Thay vì phản ứng tùy tiện, cần profile nguyên nhân, kiểm độ tin cậy và thử thay đổi trải nghiệm/chi phí được phép để đo **uplift**.

## 35. Mẫu báo cáo một trang cho trưởng nhóm kinh doanh

> **Câu hỏi:** Một khách mới đem lại bao nhiêu giá trị cho nền tảng, và thời điểm nào có khả năng thu hồi CAC?  
> **Quần thể/cutoff:** Cohort giả định 100 user được thu hút tại 01/09/2026; M1 đã quan sát và giả định nguồn hoàn chỉnh tại 08/10/2026; M2/M3 là forecast.  
> **Phân biệt khái niệm:** Đơn thuê có gross GBV **1.000.000 VND**, hoàn giá thuê **100.000**, net GBV **900.000**; theo giả định nền tảng là agent, commission + fee tạo **160.000 doanh thu nền tảng**, chi phí biến đổi **55.000**, contribution **105.000 VND/đơn**.  
> **M1 thực hiện của ca:** 100 acquired users, 60 transactors, 72 completed orders; gross booking **72 triệu**, platform revenue **11,52 triệu**, contribution **7,56 triệu**. Sau CAC **9 triệu** và overhead phân bổ **2 triệu**, kết quả vận hành đơn giản **−3,44 triệu VND**.  
> **Dự báo M2/M3:** 63 và 45 đơn kỳ vọng, tổng horizon **180 đơn**, contribution chưa chiết khấu **18,9 triệu VND**.  
> **Giá trị kỳ vọng:** PV contribution ba tháng **185.558 VND/user**; trừ CAC 90.000 → **CLV_3 sau CAC khoảng 95.558 VND/khách**. Payback contribution theo dự báo **đến cuối M2**.  
> **Rủi ro:** Các số M2/M3 chưa được quan sát; khả năng giao dịch, hoàn tiền, CAC và chi phí phục vụ có thể đổi. Stress test p2/p3 giảm 20% đưa CLV về **khoảng 73.417 VND/user**.  
> **Hành động:** Xác nhận revenue recognition và refund ledger; thẩm định mô hình trên nhiều cohort mature; xem độ nhạy, giá trị ròng và incrementality trước khi điều chỉnh ngân sách. Không gọi CLV dự phóng là lợi nhuận ròng đã thu được.

**Mẫu memo tốt phải có cả giới hạn và bước kiểm chứng** — không chỉ một số CLV lớn được đóng khung.

## 36. Những lỗi giải thích và tính toán thường gặp

| Lỗi | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “1 triệu GBV = 1 triệu doanh thu” | Nền tảng agent chỉ hưởng hoa hồng/phí | Doanh thu giả định **160.000/đơn** |
| “900.000 net GBV là tiền nền tảng giữ” | Phần lớn thuộc đối tác | Trả đối tác **765.000**; platform revenue **160.000** |
| Cộng 160.000 revenue vào 925.000 cash | Revenue đã nằm trong cash thu hộ | Đối soát **925.000=765.000+160.000** |
| Tính hoa hồng 15% trên gross 1 triệu dù policy trên net | Bỏ qua refund | **15%×900.000=135.000** |
| Coi commission 15% bằng tỷ lệ platform revenue/net GBV | Phí dịch vụ riêng 25.000 | Phân biệt 15% commission và 17,78% effective fee+commission |
| Gọi 105.000/đơn là lợi nhuận ròng | Chưa trừ CAC/fixed/tax | Gọi là **contribution trước CAC** |
| Trừ CAC trong variable cost/order rồi trừ tiếp CLV | Double counting marketing | CAC ở t0 trừ **một lần** |
| Chia 9 triệu CAC cho 72 đơn | Sai grain | CAC = 9 triệu/100 user acquired |
| Bỏ 40 user không có đơn M1 | Selection bias làm revenue/user/CLV cao | Frame 100 acquired users, LEFT JOIN orders |
| Cộng 60+45+30 rồi gọi 135 unique customers | Một user có thể giao dịch nhiều tháng | Đây là **transacting user-months**, không unique users |
| Coi p2=45% là retention survival | Có thể reacquire/reactivate | Gọi **probability of transacting in month** |
| Lấy số dự báo 63/45 đơn như số đã ghi nhận | Mix forecast với actual | Gắn **observed/forecast** và cutoff |
| Lấy GBV/khách thay margin-based CLV | Bỏ partner payout và costs | Dùng `p×q×contribution` |
| Quên discount hoặc discount CAC tại t0 | Sai thời điểm giá trị | CAC t0, contribution ở cuối M1–M3 |
| Đưa CLV 3 tháng thành “lifetime vĩnh viễn” | Horizon ngắn, còn tail chưa biết | Đặt nhãn **CLV_3m** |
| Dùng \(p_m\) làm trạng thái churn hấp thụ | Khách có thể quay lại sau gap | Mô hình trạng thái/reactivation phù hợp |
| Gộp đủ mọi customer mà không xem channel mix | Mean bị composition effect | Phân tầng/chuẩn hóa/có n |
| Không tính late refunds | Revenue/CM kỳ cũ bị sai | Data-as-of và restatement bridge |
| `COUNT(DISTINCT order_id)` để chữa SUM bị nhân do join | Distinct count không chống nhân tiền | Aggregate refund/cost về order rồi join |
| Chỉ dùng user đã phản hồi chiến dịch để tính hiệu quả | Post-treatment selection bias | Đánh giá ITT/incrementality |
| Từ CLV dương kết luận công ty đang có lãi | Fixed costs, taxes, funding chưa đủ | Kết quả vận hành/net income riêng |
| Báo CLV chính xác tới từng xu | Forecast rất bất định | Báo gần đúng, sensitivity và validation |
| Dùng expected CLV cao để phân biệt đối xử với khách | Có rủi ro fairness/privacy | Giới hạn mục đích và human oversight |

## 37. Bài tập thực hành: tách doanh thu, lợi nhuận và CLV

**Chỉ dùng đúng cohort 100 user và waterfall một đơn trong bài.** M1 đã quan sát trong dữ liệu học tập; M2/M3 là giả định tương lai. Không cộng thêm khách/đơn từ ví dụ khác.

### Phần A — order economics

1. Giải thích khác biệt giữa gross booking value, net booking value và recognized platform revenue.
2. Với một đơn gross 1.000.000 và refund 100.000, net booking là bao nhiêu?
3. Commission là 15% net booking; commission VND là bao nhiêu?
4. Phí dịch vụ 25.000 làm tổng platform revenue trên đơn bằng bao nhiêu?
5. Partner payout là bao nhiêu? Kiểm \(cash=partner+platform\).
6. Tính tổng 4 chi phí biến đổi và contribution/order.
7. Tính tỷ lệ contribution margin trên platform revenue.
8. Vì sao contribution 105.000 chưa phải net profit?
9. Nếu đơn bị hoàn 100% giá thuê và policy vẫn thu fee 25.000, có được gọi 1 triệu là doanh thu nền tảng không? Cần kiểm thêm giả định gì?
10. Nếu nền tảng là principal thay vì agent, vì sao không thể sao chép nguyên cách ghi 160.000 revenue sang?

### Phần B — M1 actual và CAC

11. Tính gross booking và refund của 72 đơn M1.
12. Tính net booking M1, commission M1 và phí dịch vụ M1.
13. Tính platform revenue M1, tổng biến phí và contribution M1.
14. Kiểm tra tổng tiền khách thu ròng bằng partner payout cộng platform revenue M1.
15. Tính CAC trên một **acquired user** và so với chỉ số chi phí trên một transactor M1.
16. Tính contribution M1 trên acquired user và trên transactor M1.
17. Tính kết quả vận hành M1 nếu trừ 9 triệu CAC và 2 triệu overhead phân bổ.
18. Vì sao 40 user không có đơn vẫn phải nằm trong mẫu số của customer value trên acquired user?
19. Vì sao 60 người giao dịch và 72 đơn không được dùng thay thế nhau trong cùng KPI?

### Phần C — expected CLV và độ nhạy

20. Với \(p_2=45\%\) và \(q_2=1,4\), số đơn kỳ vọng M2 của cohort là bao nhiêu?
21. Với \(p_3=30\%\) và \(q_3=1,5\), số đơn kỳ vọng M3 là bao nhiêu?
22. Tính tổng số đơn kỳ vọng M1–M3 trên cohort và trên một acquired user.
23. Tính tổng platform revenue, variable costs và contribution ba tháng **chưa chiết khấu**.
24. Tính CLV ba tháng sau CAC **chưa chiết khấu** trên acquired user.
25. Với \(r=1\%\) tháng và đóng góp nhận cuối tháng, tính PV contribution mỗi user ở M1/M2/M3.
26. Tính \(\mathrm{PVContribution}_3\) và \(\mathrm{NetExpectedCLV}_{3,\mathrm{afterCAC}}\) mỗi user.
27. Tổng CLV chiết khấu sau CAC cho cohort 100 user là bao nhiêu?
28. Có thể gọi tổng CLV ấy là lợi nhuận ròng đã hiện thực hóa không? Vì sao?
29. Contribution payback sau CAC theo dự báo đạt vào cuối tháng nào? Có thể suy ngày chính xác không?
30. Tính tỷ số PV contribution trước CAC/CAC, ghi đúng nhãn và horizon.
31. Nếu xác suất transactor M2/M3 đều giảm tương đối 20%, CLV sau CAC còn khoảng bao nhiêu?
32. Nếu CAC tăng từ 90.000 lên 120.000 VND/user, CLV thay đổi thế nào?
33. Nếu bỏ chiết khấu, CLV chưa chiết khấu tăng/giảm so với baseline bao nhiêu?
34. Nếu bảng refund tới muộn sau 08/10, một đơn M1 bị thay đổi điều chỉnh thì cần làm gì để báo cáo còn có thể đối soát?

### Phần D — phân tích và quyết định

35. Nêu hai nguyên nhân khiến CLV trung bình của user từ Paid khác Organic mà không phải do UX.
36. Tại sao chỉ dùng 60 transactors để ước lượng giá trị của *một người mới bất kỳ* là selection bias?
37. Tại sao biết \(p_m,q_m\) nhưng không có dữ liệu user-level thì không suy được CI CLV đáng tin?
38. Thiết kế một phép kiểm tra xem tăng ngân sách marketing có tạo **lợi ích tăng thêm** hay chỉ chuyển người dùng từ Organic sang Paid.
39. Đề xuất ít nhất ba guardrails khi triển khai chiến dịch dựa trên CLV.
40. Viết một memo **120–180 từ** cho người quản lý: khác biệt GBV–doanh thu–contribution–lợi nhuận, CLV ba tháng, giới hạn và hành động tiếp.

## 38. Tự đối chiếu bài tập

1. **Gross** là giá thuê ban đầu, **net booking** đã trừ refunds theo policy; platform revenue theo hợp đồng agent chỉ là phần commission/fee của nền tảng.
2. **900.000 VND**.
3. \(900.000\times0,15=\boxed{135.000\ \mathrm{VND}}\).
4. \(135.000+25.000=\boxed{160.000\ \mathrm{VND}}\).
5. \(900.000-135.000=\boxed{765.000}\); cash net \(1.000.000+25.000-100.000=\boxed{925.000}=765.000+160.000\).
6. \(18.000+12.000+5.000+20.000=\boxed{55.000}\); contribution \(\boxed{105.000\ \mathrm{VND}}\).
7. \(105.000/160.000=\boxed{65,625\%}\).
8. Chưa trừ **CAC, overhead, thuế/khấu hao và những khoản chưa mô hình hóa**.
9. Không; GBV ban đầu không là platform revenue. Phải kiểm commission trên net, điều khoản **service fee khi refund toàn bộ** và thời điểm ghi nhận.
10. Quan hệ principal/agent phụ thuộc quyền kiểm soát/hợp đồng và cách ghi gross/net; cần đánh giá kế toán, không sao chép.
11. \(72\times1.000.000=\boxed{72.000.000}\), refunds \(72\times100.000=\boxed{7.200.000}\).
12. Net booking **64.800.000**, commission **9.720.000**, service fee **1.800.000 VND**.
13. Platform revenue **11.520.000**, variable costs **3.960.000**, contribution **7.560.000 VND**.
14. Cash **66.600.000** = partner payout **55.080.000** + platform revenue **11.520.000**.
15. CAC/acquired \(9.000.000/100=\boxed{90.000}\); chi phí trên transactor \(9.000.000/60=\boxed{150.000\ \mathrm{VND}}\), khác mẫu số.
16. \(7.560.000/100=\boxed{75.600}\) per acquired; \(7.560.000/60=\boxed{126.000}\) per transactor.
17. \(7.560.000-9.000.000-2.000.000=\boxed{-3.440.000\ \mathrm{VND}}\), kết quả vận hành đơn giản, không phải net profit chính thức.
18. Vì acquisition spend chi cho **100**, còn nhiều user không giao dịch M1; bỏ người 0 làm per-acquired value tăng giả.
19. **60 user** là distinct transactors; **72 orders** là giao dịch; nhiều đơn/user, grain khác nhau.
20. \(100\times0,45\times1,4=\boxed{63\ \text{đơn kỳ vọng}}\).
21. \(100\times0,30\times1,5=\boxed{45\ \text{đơn kỳ vọng}}\).
22. \(72+63+45=\boxed{180\ \text{đơn}}\), chia 100 thành **1,80 đơn/acquired user**.
23. Revenue \(180\times160.000=\boxed{28.800.000}\), variable \(180\times55.000=\boxed{9.900.000}\), contribution **18.900.000 VND**.
24. \(18.900.000/100-90.000=\boxed{99.000\ \mathrm{VND/user}}\).
25. PV M1 **74.851,49**, M2 **64.846,58**, M3 **45.860,38 VND/user**.
26. PV contribution \(\boxed{185.558,45}\); net expected CLV after CAC \(\boxed{95.558,45\ \mathrm{VND/user}}\).
27. \(100\times95.558,45\approx\boxed{9.555.845\ \mathrm{VND}}\) hiện giá theo mô hình.
28. **Không**, M2/M3 là forecast, fixed/tax/khấu hao chưa mô hình; CLV discount khác lãi/lỗ đã phát sinh.
29. Đến **cuối M2** theo bảng tháng: M1 contribution per acquired **75.600** <90.000, cộng M2 **66.150** vượt; không suy ngày.
30. \(185.558,45/90.000\approx\boxed{2,06}\), nhãn **PV contribution trước CAC / CAC, 3 tháng**, không là revenue LTV/CAC.
31. Kỳ vọng \(\boxed{73.417\ \mathrm{VND/user}}\), khi p2=36%, p3=24%, q, margin, CAC, rate giữ như cũ.
32. CLV giảm **30.000** còn \(\boxed{65.558\ \mathrm{VND/user}}\).
33. Không discount cho CLV \(\boxed{99.000}\); cao hơn baseline chiết khấu khoảng **3.442 VND/user**.
34. Rà soát order-level adjustment/refund effective date và ingestion cutoff, version lại snapshot và phát hành **restatement bridge** giữa hai as-of; không lén thay số quá khứ.
35. Ví dụ **nguồn cung khu vực**, ý định thuê, loại tài sản, mức giá, chiến dịch, mùa vụ, khuyến mại, tỷ lệ hoàn, chi phí phục vụ và mix khách.
36. Transactor là **nhóm chọn sau khi có hành vi**, thường đóng góp cao hơn người không mua; loại 40 user làm sai giá trị kỳ vọng trên acquisition.
37. Chỉ có expected mean, thiếu phân phối số đơn/giá trị/refund cấp user và tương quan giữa các tháng, không đủ phương sai/CI.
38. Thử nghiệm **holdout/geo-randomization** có thiết kế, đo incremental acquired users và **incremental contribution after spend** theo ITT, kiểm cannibalization/channel shift, đủ horizon.
39. Ví dụ: **refund/cancel**, **support complaints**, **payment failure**, tác động lên nguồn cung/đối tác, chi phí acquisition tăng, privacy/unwanted contact và fairness.
40. Memo đạt nếu nêu đúng: **GBV đơn 1 triệu**, revenue 160.000, contribution 105.000; M1 72 đơn/11,52 triệu revenue/7,56 triệu contribution nhưng M1 vận hành **−3,44 triệu**; CLV_3 sau CAC **~95,6 nghìn/user** từ M2/M3 forecast; kiểm model, refunds và incrementality trước quyết định.

## 39. Checklist chất lượng trước khi dùng CLV để ra quyết định

~~~text
NGỮ NGHĨA / KẾ TOÁN
[ ] GBV gross, refunds, net GBV được định nghĩa đúng hợp đồng.
[ ] Principal/agent status được xác minh bởi người chịu trách nhiệm.
[ ] Commission rate tính trên đúng base và service fee có policy rõ.
[ ] Thuế, khuyến mại, voucher, tiền cọc và refund không bị cộng trùng.
[ ] Cash collected/payout/recognized revenue được tách riêng.
[ ] Order contribution có danh sách variable cost minh bạch.
[ ] Contribution không bị gọi nhầm là gross/net profit.
[ ] CAC và fixed expenses được tách, không double count.

GRAIN / DATA-AS-OF
[ ] Acquired user frame có một hàng/user và đầy đủ người 0 đơn.
[ ] Order ledger một hàng/order COMPLETED, không đếm SDK retry.
[ ] Refund/adjustment nhiều dòng/order đã aggregate trước khi join.
[ ] Trạng thái hủy/hoàn, currency và time window được kiểm chứng.
[ ] Không dùng SUM(acquisition_spend) trên bảng order nhiều hàng.
[ ] Cohort t0, M1–M3, đơn vị tháng và discount rate cùng chuẩn.
[ ] Data-as-of và ingestion lag được lưu; late refunds có restatement.
[ ] Có độ trưởng thành follow-up và xử lý censoring.

DỰ BÁO / CLV
[ ] M1 observed được tách M2/M3 forecast.
[ ] p = xác suất transacting, q = đơn kỳ vọng có điều kiện.
[ ] p không bị gọi nhầm là survival nếu có reactivation.
[ ] Forecast p/q/margin có lineage, model version và assumptions.
[ ] CAC được trừ một lần ở t0; future cash discounted cuối tháng.
[ ] Horizon 3 tháng được nói rõ, không gọi CLV vô hạn.
[ ] Có sensitivity CAC, margin, repeat rates và discount rate.
[ ] Không dựng CI từ vài trung bình khi thiếu user-level data.
[ ] Model backtest theo cutoff lịch sử, kiểm calibration và bias.
[ ] Không lấy expected CLV làm realized revenue hoặc profit.

QUYẾT ĐỊNH / ĐẠO ĐỨC
[ ] So contribution payback và yêu cầu vốn vận hành.
[ ] So segments với cùng horizon, mẫu số acquired và channel mix.
[ ] Không gán CLV trung bình như giá trị chắc chắn của từng người.
[ ] Kiểm CAC marginal và incrementality trước mở rộng marketing.
[ ] Có guardrails về refunds, support, nguồn cung và quyền riêng tư.
[ ] Quyết định khách hàng không dùng segment score để phân biệt đối xử.
[ ] Người phụ trách kế toán, tài chính, analytics và sản phẩm được nêu.
[ ] Memo có số thực hiện, dự báo, độ bất định, giới hạn và bước kế.
~~~

## 40. Kết luận: giá trị giao dịch, giá trị của nền tảng và giá trị tương lai là ba câu chuyện

Trong ca học tập, **1 triệu VND giá trị thuê gộp trên một đơn** không đồng nghĩa **1 triệu doanh thu nền tảng**. Sau hoàn giá thuê, nền tảng với vai trò agent chỉ có **160.000 VND doanh thu hoa hồng/phí**, trừ **55.000 VND biến phí** còn **105.000 VND contribution** trước CAC và chi phí cố định.

Với **100 khách mới**, tháng đầu tạo **72 đơn** và **7,56 triệu VND contribution**, nhưng kết quả vận hành giản lược là **−3,44 triệu VND** khi trừ chi phí thu hút và overhead được giả định. Khi mô hình hóa thêm M2/M3, **180 đơn kỳ vọng trong ba tháng** tạo **18,9 triệu VND contribution chưa chiết khấu**; hiện giá contribution là **185.558 VND trên mỗi người được thu hút**, và **CLV dự phóng ba tháng sau CAC** là **khoảng 95.558 VND/user**.

**Ba lớp không được thay thế cho nhau:**

- **Giá trị giao dịch:** khách và đối tác trao đổi bao nhiêu, với gross/net GBV.
- **Hiệu quả kinh tế đã ghi nhận:** nền tảng hưởng doanh thu nào, đã trừ những chi phí nào, kỳ nào thực sự có lãi/lỗ.
- **Giá trị kỳ vọng vòng đời:** dòng đóng góp tương lai có xác suất và thời điểm rõ ràng, có chiết khấu, có CAC, horizon và bất định.

**Ghi nhớ:** quyết định đúng không phải chọn số lớn nhất để đưa lên dashboard. Hãy dùng **đúng hợp đồng ghi nhận doanh thu, đúng mẫu số khách hàng, đúng grain đơn, đúng cutoff, đúng loại lợi nhuận và đúng trạng thái thực hiện/dự báo**, rồi kiểm chứng tác động kinh doanh bằng dữ liệu ngoài mẫu và thực nghiệm khi cần.





