# Đánh giá chiến dịch thu hút khách bằng ROAS, chi phí và lợi nhuận tăng thêm

Một chiến dịch quảng cáo có thể báo cáo **ROAS 3,0x** và vẫn làm doanh nghiệp mất tiền. Lý do là doanh thu được nền tảng quảng cáo ghi công không nhất thiết là doanh thu **do quảng cáo tạo ra**. Một phần khách hàng có thể đã mua hàng tự nhiên; chi phí hàng hóa, vận hành và các khoản triển khai cũng cần được tính trước khi gọi chiến dịch là có lãi.

Bài thực hành này thuộc chương **Dự án thực hành** của dịch vụ **DATA_ANALYTICS**. Người học sẽ chuyển câu hỏi kinh doanh thành phép đo, dùng nhóm holdout để ước lượng phần tăng thêm, tính ROAS/CAC/chi phí/lợi nhuận và đưa ra quyết định dựa trên bằng chứng.

**Toàn bộ chiến dịch, con số, nhóm khách hàng, chi phí và kết quả trong bài là dữ liệu tổng hợp hư cấu phục vụ học tập.** Không dùng chúng như benchmark thị trường hoặc kết quả của một doanh nghiệp thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt attributed revenue với incremental revenue.
2. Tính ROAS, incremental ROAS (iROAS), attributed CAC và incremental CAC.
3. Tách chi phí media, chi phí triển khai, giá vốn và contribution profit.
4. Thiết kế holdout/control để ước lượng số khách và doanh thu tăng thêm.
5. Tính break-even iROAS theo gross margin và các chi phí liên quan.
6. Kiểm tra attribution window, duplicate customers, refunds, discounts và eligibility.
7. Đọc độ bất định của conversion uplift và không biến CI của conversion thành CI lợi nhuận một cách máy móc.
8. Thực hiện phân tích bằng SQL, Python và R.
9. Đánh giá độ nhạy khi margin, CAC, doanh thu mỗi khách và chi phí thay đổi.
10. Viết decision memo nêu rõ chiến dịch nên dừng, điều chỉnh, thử nghiệm thêm hay mở rộng.

Sản phẩm cuối là một báo cáo có **metric definitions, data quality checks, attributed ROAS, incremental lift, incremental CAC, incremental contribution, break-even, sensitivity và recommendation**.

## 2. Câu hỏi kinh doanh và phạm vi dự án

Giả sử một nền tảng dịch vụ đặt chỗ chạy chiến dịch quảng cáo số trong 30 ngày để thu hút khách hàng mới.

Data owner và marketing lead muốn trả lời:

> Chiến dịch tạo thêm bao nhiêu khách hàng và doanh thu so với trường hợp không chạy quảng cáo? Sau khi tính giá vốn và chi phí chiến dịch, phần lợi nhuận đóng góp tăng thêm là dương hay âm?

Không thể trả lời câu hỏi này chỉ bằng doanh thu mà ad platform nhận công. Cần xác định một counterfactual: **nếu một nhóm khách đủ điều kiện không được tiếp xúc chiến dịch, kết quả của họ sẽ ra sao?**

### 2.1. Phạm vi đo lường

- **Population:** khách hàng tiềm năng mới đủ điều kiện, chưa có giao dịch trước ngày bắt đầu.
- **Assignment unit:** một khách hàng/identity đã deduplicate trước khi phân nhóm.
- **Treatment:** được phân vào nhóm đủ điều kiện nhận quảng cáo chiến dịch.
- **Holdout/control:** không được phân phối quảng cáo chiến dịch; vẫn có thể tiếp xúc hoạt động marketing thường lệ giống treatment.
- **Outcome window:** 30 ngày kể từ assignment cho mỗi khách.
- **Primary outcome:** số khách hàng mới có giao dịch hợp lệ trong cửa sổ 30 ngày.
- **Revenue:** doanh thu thuần sau discount/refund, không gồm VAT/thuế thu hộ; đo trên mỗi khách đủ điều kiện, kể cả người không mua có doanh thu bằng 0.
- **Profit basis:** gross margin giả định 40% trên doanh thu thuần; trừ chi phí chiến dịch tăng thêm.

Đây là một thí nghiệm holdout ngẫu nhiên hóa ở cấp khách hàng. Nếu không có randomization/holdout hợp lệ, so sánh trước–sau hoặc attribution report chỉ cho biết liên hệ/mô tả, không tự chứng minh incrementality.

## 3. Định nghĩa metric trước khi tính

| Metric | Công thức | Câu hỏi trả lời |
| --- | --- | --- |
| Attributed revenue | Doanh thu được attribution model ghi công cho quảng cáo | Nền tảng/quy tắc attribution ghi nhận bao nhiêu? |
| Media ROAS | Attributed revenue / media spend | Mỗi đồng media spend được ghi nhận bao nhiêu đồng doanh thu? |
| Attributed CAC | Media spend / attributed new customers | Chi phí media cho mỗi khách được attribution? |
| Incremental customers | Khách treatment thực tế − khách treatment kỳ vọng theo holdout | Chiến dịch tạo thêm bao nhiêu khách so với counterfactual? |
| Incremental revenue | Doanh thu treatment − doanh thu treatment kỳ vọng theo holdout | Chiến dịch tạo thêm bao nhiêu doanh thu thuần? |
| iROAS | Incremental revenue / media spend | Mỗi đồng media spend tạo thêm bao nhiêu đồng doanh thu? |
| Incremental CAC | Media spend / incremental customers | Chi phí media cho mỗi khách tăng thêm? |
| Incremental gross profit | Incremental revenue × gross margin | Phần lãi gộp tăng thêm trước chi phí chiến dịch? |
| Incremental contribution | Incremental gross profit − media spend − other incremental campaign costs | Phần đóng góp tăng thêm sau chi phí chiến dịch? |

### 3.1. ROAS không phải ROI hay lợi nhuận

ROAS là tỷ số **doanh thu / chi tiêu quảng cáo**. ROAS 3,0x không có nghĩa lợi nhuận tăng 200%, cũng không có nghĩa chiến dịch có lãi.

Ví dụ: doanh thu tăng thêm 1 đồng nhưng gross margin chỉ 20%, doanh nghiệp chỉ có 0,20 đồng lãi gộp trước khi trừ chi phí quảng cáo. Nếu phải chi 0,50 đồng media, chiến dịch có thể lỗ dù iROAS là 1,0x.

### 3.2. Attributed và incremental

- **Attributed:** doanh thu được quy tắc gán công (last click, first click, position-based, view-through hoặc data-driven) gán cho kênh.
- **Incremental:** phần kết quả cao hơn counterfactual nếu không có chiến dịch, được ước lượng từ thiết kế causal phù hợp.

Một khách có thể nhìn thấy quảng cáo rồi vẫn mua vì nhu cầu có sẵn. Attribution có thể ghi công cho quảng cáo; holdout giúp ước lượng liệu quảng cáo có thực sự làm tăng xác suất mua hay không.

### 3.3. Chi phí nào được tính?

Tách ít nhất:

1. **Media spend:** ngân sách trả cho nền tảng quảng cáo.
2. **Campaign-specific cost:** agency, creative, production, technology hoặc phí triển khai chỉ phát sinh vì chiến dịch.
3. **Cost of goods/services:** giá vốn và chi phí biến đổi phục vụ đơn hàng; phản ánh trong gross margin.
4. **Discount/refund:** phải xác định doanh thu đã trừ các khoản này hay chưa.
5. **Incremental operating cost:** support, onboarding, fulfillment hoặc incentive tăng thêm nếu chưa nằm trong gross margin.

Không trừ một khoản hai lần. Nếu net revenue đã trừ voucher thì không trừ voucher lần nữa. Nếu gross margin đã bao gồm một khoản fulfillment, không tiếp tục trừ lại khoản đó như operating cost.

## 4. Bộ dữ liệu thực hành: randomized holdout

Giả sử 40.000 khách tiềm năng mới đủ điều kiện được chia ngẫu nhiên 50/50:

| Chỉ số trong 30 ngày | Treatment | Holdout |
| --- | ---: | ---: |
| Khách được phân nhóm | 20.000 | 20.000 |
| Khách mới có giao dịch hợp lệ | 600 | 400 |
| Conversion rate | 3,0% | 2,0% |
| Doanh thu thuần | 72.000 USD | 48.000 USD |
| Doanh thu thuần / khách đủ điều kiện | 3,60 USD | 2,40 USD |
| Doanh thu thuần / khách chuyển đổi | 120 USD | 120 USD |

Các giả định về chiến dịch và chi phí:

| Khoản mục | Giá trị |
| --- | ---: |
| Media spend | 24.000 USD |
| Doanh thu được ad platform attribution | 72.000 USD |
| Gross margin trên net revenue | 40% |
| Chi phí chiến dịch tăng thêm ngoài media | 2.000 USD |
| Cửa sổ ghi nhận doanh thu | 30 ngày |

Trong ví dụ, ad platform ghi công toàn bộ 72.000 USD doanh thu treatment theo attribution window đã định nghĩa. Đây là giả định minh họa để thấy attribution và incrementality có thể khác nhau; trong dữ liệu thật, phải đối soát attribution events và không mặc định platform credit là nhân quả.

### 4.1. Kiểm tra logic dữ liệu

- Mỗi khách chỉ xuất hiện một lần trong population sau deduplication.
- Assignment được tạo trước khi chiến dịch phân phối.
- Holdout không bị đưa vào audience quảng cáo chiến dịch.
- Hai nhóm có cùng điều kiện eligibility, thời gian follow-up và định nghĩa conversion.
- Net revenue được ghi nhận theo cùng currency, timezone, refund/discount policy.
- Người chưa mua có net revenue bằng 0, không phải missing.
- Các khoản chi phí chiến dịch có currency và period khớp outcome window.

Nếu assignment được thực hiện theo household, device, geo hoặc cluster thay vì customer, toàn bộ phân tích và standard error phải dùng đúng đơn vị ngẫu nhiên hóa.

## 5. Tính ROAS và CAC theo attribution

### 5.1. Media ROAS

Doanh thu được ad platform ghi công là 72.000 USD, media spend là 24.000 USD:

\[
\mathrm{ROAS}_{attr}
=\frac{72{,}000}{24{,}000}
=\boxed{3.0\times}
\]

Có nghĩa mỗi 1 USD media spend gắn với 3 USD doanh thu được attribution. Đây là chỉ số hữu ích để theo dõi nền tảng/kênh theo một quy tắc nhất quán, nhưng không trả lời có bao nhiêu doanh thu tăng thêm do quảng cáo.

### 5.2. Attributed CAC

Nếu attribution model ghi công 600 khách mới:

\[
\mathrm{CAC}_{attr}
=\frac{24{,}000}{600}
=\boxed{40\text{ USD/khách}}
\]

Đây là **media attributed CAC**. Nếu có thêm agency/creative cost 2.000 USD và muốn CAC theo toàn bộ chi phí chiến dịch, numerator phải là 26.000 USD, khi đó attributed all-in CAC là 43,33 USD/khách. Luôn ghi rõ cost scope.

### 5.3. Không suy ra lợi nhuận từ ROAS

ROAS 3,0x có thể tương ứng với lãi hay lỗ tùy gross margin và các chi phí khác. Với gross margin 40%, nếu toàn bộ 72.000 USD thực sự là incremental revenue thì incremental gross profit là 28.800 USD; nhưng holdout cho thấy chỉ 24.000 USD là phần tăng thêm theo ước lượng điểm. Dùng 72.000 USD thay cho incremental revenue sẽ phóng đại hiệu quả chiến dịch trong case này.

## 6. Ước lượng khách hàng tăng thêm từ holdout

Vì hai nhóm có cùng 20.000 khách:

\[
p_T=\frac{600}{20{,}000}=3.0\%
\qquad
p_C=\frac{400}{20{,}000}=2.0\%
\]

Conversion uplift tuyệt đối:

\[
\Delta_p=p_T-p_C=3.0\%-2.0\%=\boxed{+1.0\text{ pp}}
\]

Relative lift so với holdout:

\[
\frac{3.0\%-2.0\%}{2.0\%}\times100\%
=\boxed{+50\%}
\]

Nếu 20.000 người treatment có hành vi như holdout, số khách dự kiến sẽ là:

\[
20{,}000\times2.0\%=400
\]

Số khách tăng thêm ước lượng:

\[
600-400=\boxed{200\text{ khách}}
\]

Tương đương \(20{,}000\times1.0\%=200\). Đây là ước lượng điểm dựa trên giả định holdout phản ánh counterfactual của treatment.

### 6.1. Incremental CAC

\[
\mathrm{iCAC}_{media}
=\frac{24{,}000}{200}
=\boxed{120\text{ USD/khách tăng thêm}}
\]

Nếu phân bổ cả 2.000 USD chi phí chiến dịch khác:

\[
\mathrm{iCAC}_{all-in}
=\frac{24{,}000+2{,}000}{200}
=\boxed{130\text{ USD/khách tăng thêm}}
\]

So sánh:

| CAC | Giá trị | Denominator |
| --- | ---: | --- |
| Attributed media CAC | 40 USD | 600 khách được attribution |
| Attributed all-in CAC | 43,33 USD | 600 khách được attribution |
| Incremental media CAC | 120 USD | 200 khách tăng thêm so với holdout |
| Incremental all-in CAC | 130 USD | 200 khách tăng thêm so với holdout |

Incremental CAC cao gấp ba attributed media CAC trong ví dụ. Chênh lệch này cho thấy nhiều khách được attribution có thể vốn đã chuyển đổi ngay cả khi không có quảng cáo.

### 6.2. Nếu quy mô nhóm không bằng nhau

Không lấy số conversion treatment trừ số conversion control trực tiếp khi sample sizes khác nhau. Công thức:

\[
\widehat{N}_{inc}
=N_T(\widehat{p}_T-\widehat{p}_C)
\]

Trong đó \(N_T\) là số khách treatment đủ điều kiện; \(\widehat p_C\) là conversion rate holdout dùng làm counterfactual. Ví dụ treatment 30.000 người, holdout 10.000 người, uplift vẫn là 1 pp thì số khách tăng thêm ước lượng là \(30{,}000\times0.01=300\), không phải chênh raw counts.

## 7. Ước lượng doanh thu tăng thêm

Để phản ánh cả số khách mua và giá trị giao dịch, dùng **net revenue trên mỗi khách đủ điều kiện**:

\[
\overline{R}_T=\frac{72{,}000}{20{,}000}=3.60\text{ USD}
\]

\[
\overline{R}_C=\frac{48{,}000}{20{,}000}=2.40\text{ USD}
\]

Incremental revenue trên mỗi khách treatment:

\[
\Delta_R=3.60-2.40=1.20\text{ USD}
\]

Incremental revenue cho 20.000 khách treatment:

\[
\widehat{R}_{inc}=20{,}000\times1.20
=\boxed{24{,}000\text{ USD}}
\]

Có thể tính tương đương:

\[
72{,}000-
20{,}000\times\frac{48{,}000}{20{,}000}
=72{,}000-48{,}000=24{,}000
\]

Vì hai nhóm có cùng conversion value trung bình 120 USD/khách chuyển đổi, 200 khách tăng thêm cũng tương ứng 24.000 USD doanh thu thuần. Trong dữ liệu thật, không giả định AOV giống nhau; dùng chênh lệch **revenue per eligible customer** để giữ estimand theo assignment và phản ánh cả thay đổi về số đơn/giá trị đơn.

### 7.1. Incremental ROAS (iROAS)

\[
\mathrm{iROAS}
=\frac{\widehat R_{inc}}{\mathrm{Media\ spend}}
=\frac{24{,}000}{24{,}000}
=\boxed{1.0\times}
\]

Nghĩa là mỗi 1 USD media spend chỉ tạo thêm khoảng 1 USD doanh thu thuần theo ước lượng holdout. Đây là con số khác hẳn attributed ROAS 3,0x.

### 7.2. Vì sao dùng revenue per eligible user?

Nếu chỉ so sánh doanh thu của người đã mua, ta điều kiện hóa trên một outcome chịu ảnh hưởng bởi treatment. Treatment có thể thay đổi cả xác suất mua và mix khách mua; chỉ so AOV among converters có thể tạo selection bias.

So sánh doanh thu trên **toàn bộ đơn vị được randomize**, trong đó non-buyers có revenue bằng 0, phù hợp với ITT revenue effect. Nếu có nhiều giao dịch mỗi khách, cộng net revenue trong outcome window theo customer trước khi tính trung bình.

## 8. Từ doanh thu tăng thêm sang lợi nhuận đóng góp

Gross margin là 40%, nghĩa là mỗi 1 USD net revenue tạo ra 0,40 USD gross profit sau giá vốn/chi phí biến đổi đã nằm trong margin.

Incremental gross profit:

\[
GP_{inc}=24{,}000\times40\%
=\boxed{9{,}600\text{ USD}}
\]

Tổng chi phí chiến dịch tăng thêm trong ví dụ:

\[
C_{campaign}=24{,}000+2{,}000
=26{,}000\text{ USD}
\]

Incremental contribution sau chi phí chiến dịch:

\[
\Pi_{inc}=GP_{inc}-C_{campaign}
\]

\[
=9{,}600-24{,}000-2{,}000
=\boxed{-16{,}400\text{ USD}}
\]

| Khoản mục | USD | Diễn giải |
| --- | ---: | --- |
| Incremental net revenue | +24.000 | Doanh thu tăng thêm theo holdout |
| COGS/variable costs | −14.400 | 60% net revenue |
| Incremental gross profit | +9.600 | 40% gross margin |
| Media spend | −24.000 | Quảng cáo |
| Other campaign costs | −2.000 | Agency/creative/implementation |
| Incremental contribution | **−16.400** | Âm theo phạm vi chi phí đã định nghĩa |

Đây là **incremental contribution trong cửa sổ 30 ngày**, không phải toàn bộ lợi nhuận kế toán của công ty. Nó chưa cộng giá trị vòng đời tương lai chưa quan sát và không trừ các fixed overhead không tăng thêm. Nếu có retention/LTV đáng tin cậy, có thể mở rộng mô hình ở phần sensitivity; không tự cộng LTV giả định chỉ để biến một chiến dịch lỗ thành có lãi.

### 8.1. Contribution trên mỗi khách tăng thêm

Doanh thu thuần mỗi khách tăng thêm theo giả định là 120 USD; gross profit:

\[
120\times40\%=48\text{ USD}
\]

All-in incremental CAC là 130 USD. Contribution trong 30 ngày trên mỗi khách tăng thêm:

\[
48-130=\boxed{-82\text{ USD/khách}}
\]

Một khách mới có thể tạo giá trị tương lai, nhưng muốn dùng LTV phải ước lượng retention, repeat purchase, margin, discount rate và chi phí phục vụ theo cohort. LTV cần cùng định nghĩa contribution và cùng cost scope với CAC.

## 9. Break-even ROAS và ngưỡng hòa vốn

Nếu chỉ tính media spend và gross margin, break-even iROAS:

\[
\mathrm{iROAS}_{BE}=\frac{1}{m}
=\frac{1}{0.40}=2.5\times
\]

Với 2.000 USD other campaign cost, break-even incremental revenue phải bù cả 26.000 USD:

\[
R_{inc,BE}=\frac{26{,}000}{0.40}
=65{,}000\text{ USD}
\]

So với media spend 24.000 USD:

\[
\mathrm{iROAS}_{BE,all-in}
=\frac{65{,}000}{24{,}000}
=\boxed{2.708\times}
\]

Campaign chỉ hòa vốn theo giả định này khi iROAS khoảng 2,71x; thực tế ước lượng chỉ 1,0x.

### 9.1. Số khách tăng thêm cần để hòa vốn

Nếu mỗi khách tăng thêm tạo 120 USD net revenue và gross margin 40%, gross profit mỗi khách là 48 USD. Để bù 26.000 USD campaign costs:

\[
N_{inc,BE}=\frac{26{,}000}{48}
\approx541.67
\]

Cần khoảng **542 khách tăng thêm**, thay vì 200 khách theo ước lượng điểm. Với treatment audience 20.000 người, uplift cần thiết:

\[
\frac{542}{20{,}000}\approx2.71\text{ pp}
\]

Đây là phép tính hòa vốn dựa trên giả định AOV và margin không đổi. Nếu khách mới có mix giao dịch khác, cần dùng contribution per incremental customer ước lượng từ dữ liệu thay vì 48 USD cố định.

### 9.2. Không nhầm break-even ROAS với target ROAS tùy tiện

Target ROAS của platform có thể được đặt cao hơn break-even để bù uncertainty, overhead, lợi nhuận mục tiêu hoặc rủi ro. Nhưng target phải suy ra từ margin, cost scope và business objective. Một con số “ROAS 3x là tốt” không có ý nghĩa nếu gross margin, attribution và cost definitions khác nhau.

## 10. Độ bất định của incremental customer lift

Conversion rates là 3% ở treatment và 2% ở holdout. Với hai nhóm độc lập, sai số chuẩn gần đúng cho difference in proportions:

\[
SE(\widehat{\Delta}_p)=
\sqrt{\frac{\widehat p_T(1-\widehat p_T)}{n_T}
+\frac{\widehat p_C(1-\widehat p_C)}{n_C}}
\]

Thế số:

\[
SE=\sqrt{\frac{0.03(0.97)}{20{,}000}
+\frac{0.02(0.98)}{20{,}000}}
\approx0.001560
\]

Wald 95% CI minh họa:

\[
0.010\pm1.96(0.001560)
= [0.00694,\;0.01306]
\]

Tức khoảng **+0,694 đến +1,306 điểm phần trăm**. z-statistic gần đúng:

\[
z=\frac{0.010}{0.001560}\approx6.41
\]

P-value hai phía nhỏ hơn 0,001. Điều này cho thấy bằng chứng thống kê mạnh về conversion uplift trong thiết kế/giả định ví dụ.

### 10.1. Chuyển khoảng uplift thành số khách

Với 20.000 treatment-eligible customers:

\[
20{,}000\times[0.00694,\;0.01306]
\approx[139,\;261]\text{ khách}
\]

Đây là khoảng gần đúng cho số khách tăng thêm dựa trên CI của risk difference. Nó **chưa phải** khoảng tin cậy cho incremental revenue hay incremental profit.

### 10.2. Không tự suy ra CI lợi nhuận từ CI conversion

Để có uncertainty cho incremental revenue/profit, cần dữ liệu net revenue **ở cấp khách đủ điều kiện**, gồm cả số 0 cho non-buyers, rồi bootstrap/randomization inference theo đúng assignment unit hoặc dùng estimator/variance phù hợp. Nếu AOV, refunds, order frequency và gross margin biến động, CI conversion không phản ánh toàn bộ variance của revenue/profit.

Không được lấy khoảng 139–261 khách, nhân một AOV giả định, rồi tuyên bố đó là CI profit chính thức mà không nêu giả định. Có thể dùng phép nhân đó như một scenario minh họa khi AOV và margin được cố định, nhưng phải dán nhãn rõ.

### 10.3. Statistical significance không đồng nghĩa có lãi

Conversion uplift có thể dương và có ý nghĩa thống kê trong khi contribution vẫn âm. Trong case này, conversion lift +1 pp có CI không chứa 0; nhưng iROAS point estimate chỉ 1,0x so với break-even all-in 2,708x. Bằng chứng về **tăng chuyển đổi** không tự động là bằng chứng về **tăng lợi nhuận**.

## 11. Kiểm tra thiết kế holdout và giả định nhân quả

Holdout chỉ hữu ích nếu phản ánh được counterfactual. Trước khi tin vào incremental lift, kiểm tra:

| Điều kiện | Câu hỏi kiểm tra |
| --- | --- |
| Random assignment | Assignment được tạo trước exposure và không bị chỉnh theo propensity mua? |
| Stable identity | Một khách có thể xuất hiện ở cả treatment và holdout qua device/account khác không? |
| Suppression | Holdout có thực sự bị loại khỏi campaign audience? |
| Same business-as-usual | Hai nhóm có tiếp xúc các kênh thường lệ tương tự không? |
| Eligibility | Rule có xác định trước, áp dụng giống nhau? |
| Outcome window | Mỗi khách có đủ 30 ngày quan sát? |
| Measurement | Conversion, net revenue và refund được đo cùng cách? |
| Interference | Một nhóm có làm thay đổi trải nghiệm/nguồn lực của nhóm kia? |
| Attrition/missingness | Missing outcome có khác theo assignment? |
| SRM | Tỷ lệ phân nhóm thực tế có phù hợp với allocation plan? |

### 11.1. ITT là phân tích chính khi có non-compliance

Nếu khách được phân vào treatment nhưng không thực sự nhìn thấy quảng cáo, vẫn giữ họ trong treatment theo assignment ban đầu cho phân tích **intention-to-treat (ITT)**. Tương tự, nếu một số holdout vô tình thấy campaign, vẫn giữ theo assignment và điều tra contamination.

Phân tích theo exposure thực tế (*as-treated*) có thể bị selection bias: người được quảng cáo phân phối/nhấp có thể khác người không được phân phối. Nếu cần treatment-on-treated, phải dùng thiết kế/ước lượng nhân quả thích hợp, không đơn giản đổi nhãn nhóm.

### 11.2. Không dùng pre/post làm thay thế holdout một cách máy móc

So doanh thu tháng trước và tháng chạy campaign có thể bị ảnh hưởng bởi:

- Mùa vụ, ngày lễ và xu hướng thị trường.
- Giá, khuyến mãi hoặc thay đổi sản phẩm.
- Đối thủ, thời tiết, nguồn cung và vận hành.
- Mix khách hàng/traffic và ngân sách kênh khác.
- Tracking, attribution window hoặc chính sách refund thay đổi.

Nếu không thể randomize, cân nhắc geo holdout, matched markets, difference-in-differences hoặc synthetic control khi điều kiện phù hợp. Phải trình bày giả định nhận diện và kiểm tra pre-trends/overlap; không gọi một phép so sánh trước–sau là incremental chỉ vì campaign chạy trước khi doanh thu tăng.

### 11.3. SRM và contamination

Với kế hoạch 20.000/20.000, nếu số assignment thực tế lệch lớn, kiểm tra randomization service, eligibility filters, identity joins và suppression logs. Nếu holdout có campaign impressions, ước lượng ITT có thể bị attenuate; báo tỷ lệ contamination và giữ assignment làm nhóm chính.

## 12. SQL: tổng hợp experiment và tính economics

Giả sử warehouse có:

- `campaign_experiment_users`: một dòng cho mỗi khách đã randomize, với `customer_id`, `variant`, `is_eligible`, `converted_30d`, `net_revenue_30d`.
- `campaign_attribution`: doanh thu và khách được attribution theo campaign/window.
- `campaign_costs`: chi phí theo `cost_type` và currency.

Điều kiện quan trọng: `net_revenue_30d` phải bằng **0** cho non-buyers, không phải NULL; refund/discount đã được xử lý; mỗi customer chỉ có một dòng ở đúng assignment unit. Ví dụ PostgreSQL:

~~~sql
WITH arm AS (
  SELECT
    variant,
    COUNT(*) AS eligible_customers,
    COUNT(*) FILTER (
      WHERE converted_30d IS TRUE
    ) AS converted_customers,
    SUM(net_revenue_30d) AS net_revenue
  FROM campaign_experiment_users
  WHERE is_eligible IS TRUE
  GROUP BY variant
),
arm_metrics AS (
  SELECT
    MAX(eligible_customers) FILTER (
      WHERE variant = 'treatment'
    ) AS n_t,
    MAX(eligible_customers) FILTER (
      WHERE variant = 'holdout'
    ) AS n_c,
    MAX(converted_customers) FILTER (
      WHERE variant = 'treatment'
    ) AS customers_t,
    MAX(converted_customers) FILTER (
      WHERE variant = 'holdout'
    ) AS customers_c,
    MAX(net_revenue) FILTER (
      WHERE variant = 'treatment'
    ) AS revenue_t,
    MAX(net_revenue) FILTER (
      WHERE variant = 'holdout'
    ) AS revenue_c
  FROM arm
),
attribution AS (
  SELECT
    SUM(attributed_net_revenue) AS attributed_revenue,
    SUM(attributed_new_customers) AS attributed_customers
  FROM campaign_attribution
  WHERE campaign_id = 'ACQ_001'
),
costs AS (
  SELECT
    COALESCE(SUM(amount) FILTER (
      WHERE cost_type = 'media'
    ), 0) AS media_spend,
    COALESCE(SUM(amount) FILTER (
      WHERE cost_type <> 'media'
    ), 0) AS other_campaign_cost
  FROM campaign_costs
  WHERE campaign_id = 'ACQ_001'
),
base AS (
  SELECT
    a.*,
    at.attributed_revenue,
    at.attributed_customers,
    c.media_spend,
    c.other_campaign_cost,
    (a.customers_t::numeric / NULLIF(a.n_t, 0)
      - a.customers_c::numeric / NULLIF(a.n_c, 0))
      * a.n_t AS incremental_customers,
    (a.revenue_t::numeric / NULLIF(a.n_t, 0)
      - a.revenue_c::numeric / NULLIF(a.n_c, 0))
      * a.n_t AS incremental_revenue
  FROM arm_metrics AS a
  CROSS JOIN attribution AS at
  CROSS JOIN costs AS c
)
SELECT
  incremental_customers,
  incremental_revenue,
  attributed_revenue / NULLIF(media_spend, 0)
    AS attributed_roas,
  incremental_revenue / NULLIF(media_spend, 0)
    AS incremental_roas,
  media_spend / NULLIF(attributed_customers, 0)
    AS attributed_media_cac,
  media_spend / NULLIF(incremental_customers, 0)
    AS incremental_media_cac,
  incremental_revenue * 0.40
    AS incremental_gross_profit,
  incremental_revenue * 0.40
    - media_spend - other_campaign_cost
    AS incremental_contribution,
  (media_spend + other_campaign_cost)
    / NULLIF(media_spend * 0.40, 0)
    AS breakeven_incremental_roas
FROM base;
~~~

Query dùng gross margin 0,40 để minh họa. Production cần lấy margin theo product/category và period đã được finance owner phê duyệt; currency phải đồng nhất. Cần thêm kiểm tra `COUNT(DISTINCT customer_id)` và duplicate, missingness, hai variant tồn tại đầy đủ trước khi chạy phép tính. `NULLIF` tránh chia cho 0 nhưng không tự sửa dữ liệu thiếu.

### 12.1. Kiểm tra grain và completeness

~~~sql
SELECT
  variant,
  COUNT(*) AS rows,
  COUNT(DISTINCT customer_id) AS unique_customers,
  COUNT(*) FILTER (
    WHERE net_revenue_30d IS NULL
  ) AS missing_revenue,
  COUNT(*) FILTER (
    WHERE converted_30d IS NULL
  ) AS missing_conversion
FROM campaign_experiment_users
WHERE is_eligible IS TRUE
GROUP BY variant;
~~~

Nếu `rows` khác `unique_customers`, cần xử lý grain trước khi tính. Nếu non-buyers có doanh thu NULL thay vì 0, phân biệt “không mua” với “không quan sát được”. Không dùng `COALESCE(net_revenue_30d, 0)` một cách mù quáng vì có thể biến missing outcome thành zero revenue.

## 13. Python: tái lập các chỉ số chính

Ví dụ dùng pandas và NumPy với số liệu tổng hợp trong mục 4:

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

arms = pd.DataFrame([
    {
        "variant": "treatment",
        "eligible": 20_000,
        "customers": 600,
        "net_revenue": 72_000.0,
    },
    {
        "variant": "holdout",
        "eligible": 20_000,
        "customers": 400,
        "net_revenue": 48_000.0,
    },
])

assert arms["variant"].is_unique
assert (arms["eligible"] > 0).all()
assert (arms["customers"] <= arms["eligible"]).all()
assert (arms["net_revenue"] >= 0).all()

m = arms.set_index("variant")
t = m.loc["treatment"]
c = m.loc["holdout"]

p_t = t["customers"] / t["eligible"]
p_c = c["customers"] / c["eligible"]
uplift = p_t - p_c
incremental_customers = uplift * t["eligible"]

rev_per_eligible_t = t["net_revenue"] / t["eligible"]
rev_per_eligible_c = c["net_revenue"] / c["eligible"]
incremental_revenue = (
    rev_per_eligible_t - rev_per_eligible_c
) * t["eligible"]

media_spend = 24_000.0
other_cost = 2_000.0
attributed_revenue = 72_000.0
attributed_customers = 600
gross_margin = 0.40

attributed_roas = attributed_revenue / media_spend
incremental_roas = incremental_revenue / media_spend
attributed_cac = media_spend / attributed_customers
incremental_cac = media_spend / incremental_customers
all_in_incremental_cac = (
    media_spend + other_cost
) / incremental_customers
incremental_gross_profit = incremental_revenue * gross_margin
incremental_contribution = (
    incremental_gross_profit - media_spend - other_cost
)
breakeven_iroas = (
    media_spend + other_cost
) / (media_spend * gross_margin)

se = np.sqrt(
    p_t * (1 - p_t) / t["eligible"]
    + p_c * (1 - p_c) / c["eligible"]
)
z = uplift / se
ci_uplift = (uplift - 1.96 * se, uplift + 1.96 * se)
p_value = 2 * norm.sf(abs(z))

print({
    "control_rate": p_c,
    "treatment_rate": p_t,
    "uplift_pp": uplift * 100,
    "incremental_customers": incremental_customers,
    "incremental_revenue": incremental_revenue,
    "attributed_roas": attributed_roas,
    "incremental_roas": incremental_roas,
    "attributed_cac": attributed_cac,
    "incremental_cac": incremental_cac,
    "all_in_incremental_cac": all_in_incremental_cac,
    "incremental_gross_profit": incremental_gross_profit,
    "incremental_contribution": incremental_contribution,
    "breakeven_iroas": breakeven_iroas,
    "uplift_ci_pp": (ci_uplift[0] * 100, ci_uplift[1] * 100),
    "p_value": p_value,
})

assert np.isclose(attributed_roas, 3.0)
assert np.isclose(incremental_roas, 1.0)
assert np.isclose(incremental_customers, 200)
assert np.isclose(incremental_revenue, 24_000)
assert np.isclose(incremental_contribution, -16_400)
assert np.isclose(breakeven_iroas, 2.7083333333)
~~~

Khoảng tin cậy conversion ở đây là Wald approximation. Với dữ liệu khách hàng thực, hãy cân nhắc Newcombe/Wilson hoặc randomization inference và bootstrap theo đúng assignment unit. Để suy luận cho revenue/profit, bootstrap trên net revenue ở cấp khách (kể cả số 0) hoặc dùng estimator phù hợp; không dùng CI conversion như CI profit.

### 13.1. Python: kiểm tra độ nhạy theo gross margin

~~~python
import pandas as pd

media_spend = 24_000
other_cost = 2_000
incremental_revenue = 24_000

scenarios = pd.DataFrame({"gross_margin": [0.30, 0.40, 0.50]})
scenarios["incremental_gross_profit"] = (
    incremental_revenue * scenarios["gross_margin"]
)
scenarios["incremental_contribution"] = (
    scenarios["incremental_gross_profit"]
    - media_spend
    - other_cost
)
scenarios["breakeven_iroas"] = (
    media_spend + other_cost
) / (media_spend * scenarios["gross_margin"])

print(scenarios.round(3))
~~~

Kết quả mong đợi:

| Gross margin | Incremental gross profit | Contribution sau 26.000 USD cost | Break-even iROAS |
| ---: | ---: | ---: | ---: |
| 30% | 7.200 | −18.800 | 3,611x |
| 40% | 9.600 | −16.400 | 2,708x |
| 50% | 12.000 | −14.000 | 2,167x |

Ngay cả khi gross margin tăng từ 40% lên 50%, chiến dịch vẫn âm theo các giả định khác giữ nguyên. Sensitivity giúp xác định biến nào có khả năng làm đổi quyết định; không phải cách chọn margin thuận lợi sau khi xem kết quả.

## 14. R: tính ROAS, incremental CAC và contribution

Ví dụ base R với cùng dữ liệu tổng hợp:

~~~r
arms <- data.frame(
  variant = c("treatment", "holdout"),
  eligible = c(20000, 20000),
  customers = c(600, 400),
  net_revenue = c(72000, 48000)
)

stopifnot(
  !anyDuplicated(arms$variant),
  all(arms$eligible > 0),
  all(arms$customers <= arms$eligible),
  all(arms$net_revenue >= 0)
)

treatment_arm <- arms[arms$variant == "treatment", ]
holdout_arm <- arms[arms$variant == "holdout", ]

p_t <- treatment_arm$customers / treatment_arm$eligible
p_c <- holdout_arm$customers / holdout_arm$eligible
uplift <- p_t - p_c
incremental_customers <- uplift * treatment_arm$eligible

rev_per_eligible_t <- (
  treatment_arm$net_revenue / treatment_arm$eligible
)
rev_per_eligible_c <- (
  holdout_arm$net_revenue / holdout_arm$eligible
)
incremental_revenue <- (
  rev_per_eligible_t - rev_per_eligible_c
) * treatment_arm$eligible

media_spend <- 24000
other_cost <- 2000
attributed_revenue <- 72000
attributed_customers <- 600
gross_margin <- 0.40

attributed_roas <- attributed_revenue / media_spend
incremental_roas <- incremental_revenue / media_spend
attributed_cac <- media_spend / attributed_customers
incremental_cac <- media_spend / incremental_customers
all_in_incremental_cac <- (
  media_spend + other_cost
) / incremental_customers
incremental_gross_profit <- incremental_revenue * gross_margin
incremental_contribution <- (
  incremental_gross_profit - media_spend - other_cost
)
breakeven_iroas <- (
  media_spend + other_cost
) / (media_spend * gross_margin)

se <- sqrt(
  p_t * (1 - p_t) / treatment_arm$eligible
  + p_c * (1 - p_c) / holdout_arm$eligible
)
z <- uplift / se
ci <- uplift + c(-1, 1) * 1.96 * se
p_value <- 2 * pnorm(-abs(z))

results <- data.frame(
  attributed_roas,
  incremental_roas,
  attributed_cac,
  incremental_cac,
  all_in_incremental_cac,
  incremental_customers,
  incremental_revenue,
  incremental_gross_profit,
  incremental_contribution,
  breakeven_iroas,
  uplift_pp = uplift * 100,
  ci_low_pp = ci[1] * 100,
  ci_high_pp = ci[2] * 100,
  p_value
)
print(results)

stopifnot(
  abs(attributed_roas - 3) < 1e-10,
  abs(incremental_roas - 1) < 1e-10,
  abs(incremental_customers - 200) < 1e-10,
  abs(incremental_revenue - 24000) < 1e-10,
  abs(incremental_contribution + 16400) < 1e-10
)
~~~

Lưu ý trong R, dùng tên biến `holdout_arm` và `treatment_arm` thay vì che khuất các hàm phổ biến. Trong pipeline production cần quản lý currency/period bằng metadata và dùng margin đã được finance owner phê duyệt.

## 15. Đánh giá độ nhạy và unit economics

Một kết quả point estimate cần được xem trong nhiều kịch bản hợp lý, nhưng mọi kịch bản phải có căn cứ.

### 15.1. Độ nhạy theo gross margin

| Gross margin | Gross profit tăng thêm | Contribution sau 26.000 USD cost |
| ---: | ---: | ---: |
| 30% | 7.200 USD | −18.800 USD |
| 40% | 9.600 USD | −16.400 USD |
| 50% | 12.000 USD | −14.000 USD |

Kết luận không đổi trong ba kịch bản: chiến dịch vẫn âm trong cửa sổ 30 ngày. Nếu margin thực tế theo category thay đổi mạnh, dùng margin mix theo khách/order thay vì một tỷ lệ chung.

### 15.2. Độ nhạy theo chi phí khác

Giữ incremental revenue 24.000 USD, gross margin 40%, media spend 24.000 USD:

| Other campaign cost | Tổng cost | Contribution |
| ---: | ---: | ---: |
| 0 USD | 24.000 USD | −14.400 USD |
| 2.000 USD | 26.000 USD | −16.400 USD |
| 5.000 USD | 29.000 USD | −19.400 USD |

Không được bỏ chi phí creative/agency chỉ vì nó làm chiến dịch lỗ, nếu đó là chi phí tăng thêm thực sự. Nếu là shared fixed cost không thay đổi theo quyết định, hãy báo riêng incremental contribution và fully allocated profit để stakeholder thấy hai góc nhìn.

### 15.3. Độ nhạy theo net revenue mỗi khách tăng thêm

Với tổng campaign cost 26.000 USD và gross margin 40%:

| Net revenue mỗi khách tăng thêm | Gross profit/khách | Khách tăng thêm cần hòa vốn |
| ---: | ---: | ---: |
| 80 USD | 32 USD | 813 |
| 120 USD | 48 USD | 542 |
| 160 USD | 64 USD | 407 |

Đây là scenario analysis giả định gross margin ổn định. Giá trị mỗi khách tăng thêm cần được ước lượng từ revenue/customer theo assignment, không chỉ từ AOV của nhóm đã chuyển đổi.

### 15.4. LTV và payback

Nếu doanh nghiệp có subscription/repeat purchase, có thể đánh giá contribution LTV:

\[
LTV_{contribution}
=\sum_{t=1}^{H}
\frac{\mathbb{E}[\mathrm{Contribution}_t]}{(1+d)^t}
\]

Trong đó \(H\) là horizon và \(d\) là discount rate theo kỳ. So LTV contribution với incremental CAC, không so doanh thu LTV với CAC. Cần cohort retention thực tế, churn, margin, servicing costs, refund và thời gian payback.

Không dùng projected lifetime revenue chưa được kiểm chứng để che khoản lỗ 30 ngày. Báo riêng:

- Kết quả đã quan sát trong cửa sổ 30 ngày.
- LTV forecast và giả định.
- Sensitivity theo retention/margin/discount rate.
- Payback period và rủi ro forecast.

## 16. Attribution và cost pitfalls cần kiểm soát

### 16.1. Attribution window

Một nền tảng có thể dùng 7-day click/1-day view, nền tảng khác dùng 30-day click. So sánh ROAS giữa kênh mà không đồng bộ attribution window có thể không công bằng. Ghi rõ:

- Click-through và view-through windows.
- Lookback window và timezone.
- Cross-device identity resolution.
- Deduplication giữa platform, analytics và warehouse.
- Refund/cancellation adjustment.
- Cách xử lý delayed conversion và late-arriving events.

### 16.2. Revenue không đồng nghĩa gross profit

Kiểm tra net revenue đã:

- Trừ discount/voucher?
- Trừ refund/cancellation?
- Loại VAT/thuế thu hộ?
- Quy đổi currency theo tỷ giá ngày nào?
- Gộp nhiều orders trên cùng customer trong cùng window?

Finance owner cần xác nhận gross margin theo sản phẩm, vùng và thời gian. Không áp một gross margin trung bình nếu campaign thay đổi product mix đáng kể.

### 16.3. Chi phí media và chi phí marketing toàn phần

Phân biệt:

- Media spend thực tế (không phải ngân sách được duyệt).
- Agency/creative/production/tech costs.
- Discount/incentive nếu chưa được trừ trong net revenue.
- Incremental sales/support/fulfillment labor.
- Shared overhead được phân bổ (báo riêng nếu không tăng theo campaign).

Đặt cùng currency và cùng time period. Không cộng chi phí theo invoice date trong khi revenue theo order date mà không nêu rõ kỳ kế toán.

### 16.4. Cannibalization và channel overlap

Quảng cáo có thể khiến khách chuyển từ organic sang paid attribution mà tổng doanh thu không đổi. Một campaign có thể chiếm credit của email/search brand hoặc campaign khác. Holdout ước lượng **net incremental effect trong môi trường marketing đang tồn tại**; không tự nói đó là hiệu quả độc lập của từng kênh nếu có overlap.

Khi nhiều campaign cùng target một audience, cân nhắc mutually exclusive holdouts, factorial design hoặc geo tests. Nếu mở rộng ngân sách, hiệu quả marginal có thể giảm do audience mới ít propensity hơn hoặc auction price tăng.

## 17. Khung ra quyết định chiến dịch

Không nên dùng một ngưỡng ROAS duy nhất để tự động bật/tắt campaign. Hãy đọc cả incremental effect, profitability, uncertainty, guardrails và khả năng mở rộng.

| Tín hiệu | Diễn giải | Hành động thường cân nhắc |
| --- | --- | --- |
| Attributed ROAS cao, iROAS thấp | Attribution đang ghi công nhiều doanh thu vốn có thể xảy ra | Giảm ngân sách/đổi targeting; giữ holdout |
| iROAS dưới break-even, CI cũng thấp | Bằng chứng hiệu quả kinh tế yếu | Dừng hoặc tái thiết kế campaign |
| iROAS point estimate dưới break-even nhưng CI rộng | Chưa rõ có thể hòa vốn hay không | Thử nghiệm thêm nếu value of information đủ lớn |
| iROAS trên break-even, contribution dương và guardrails ổn | Có tín hiệu khả thi về kinh tế | Pilot mở rộng có kiểm soát |
| Conversion tăng nhưng margin giảm mạnh | Mix khách/sản phẩm có thể kém giá trị | Phân tích contribution theo cohort/product |
| CAC thấp nhưng retention thấp | Khách dễ mua lần đầu nhưng không quay lại | Theo dõi LTV contribution và payback |

### 17.1. Kết luận từ case tổng hợp

| Chỉ số | Giá trị | Đọc như thế nào |
| --- | ---: | --- |
| Attributed ROAS | **3,0x** | Tốt theo số liệu attribution, chưa nói incrementality |
| Attributed media CAC | 40 USD | Mỗi khách được attribution |
| Conversion uplift | +1,0 pp / +50% relative | Có ước lượng 200 khách tăng thêm trên 20.000 treatment |
| Incremental revenue | 24.000 USD | Chênh revenue per eligible user |
| iROAS | **1,0x** | Thấp hơn break-even |
| Incremental media CAC | 120 USD | Cao hơn nhiều so với attributed CAC |
| Incremental contribution | **−16.400 USD** | Âm trong cửa sổ và cost scope đã định nghĩa |
| Break-even iROAS all-in | 2,708x | Mức cần đạt theo margin/cost giả định |

Khuyến nghị cho case minh họa: **không mở rộng ngân sách như hiện tại**. Trước tiên kiểm tra attribution và cost scope, xem nhóm/creative/offer nào có incrementality tốt, thử mức ngân sách hoặc audience mới trong một thiết kế holdout mới, và theo dõi contribution cùng guardrails. Nếu không có giả thuyết cải thiện hợp lý hoặc chi phí thử nghiệm lớn hơn giá trị thông tin, dừng chiến dịch.

### 17.2. Không scale theo average iROAS một cách mù quáng

iROAS hiện tại là hiệu ứng trung bình trong audience và mức chi hiện tại. Khi tăng ngân sách, platform có thể tiếp cận nhóm khách ít propensity hơn, CPM/CPC tăng hoặc frequency gây fatigue. Dùng marginal iROAS hoặc các budget cells/geo holdouts để quyết định phần ngân sách tiếp theo, thay vì giả định mọi USD thêm đều có hiệu quả như USD trước.

## 18. Cấu trúc báo cáo và decision memo

Một báo cáo ngắn nên có:

1. **Business question:** chiến dịch có tạo thêm khách, doanh thu và contribution không?
2. **Design:** randomization unit, treatment/holdout, dates, eligibility, outcome window.
3. **Attribution:** model, window, attributed revenue/customers, media spend.
4. **Incrementality:** conversion rate, revenue per eligible user, incremental customers/revenue, CI.
5. **Unit economics:** margin, CAC/iCAC, gross profit, campaign costs, contribution.
6. **Break-even:** required iROAS, required incremental customers/revenue.
7. **Assumptions:** identity, contamination, missingness, margin, refund, currency.
8. **Sensitivity:** margin, costs, average contribution/customer, LTV if validated.
9. **Guardrails:** refund, complaints, repeat purchase, channel cannibalization.
10. **Decision:** stop, redesign, test further or scale with conditions.

### 18.1. Mẫu decision memo cho case tổng hợp

> **Quyết định đề xuất: chưa mở rộng chiến dịch.** Attribution ghi nhận 72.000 USD doanh thu trên 24.000 USD media spend, tương đương ROAS 3,0x và attributed media CAC 40 USD. Tuy nhiên, holdout ngẫu nhiên cho thấy conversion rate là 3,0% ở treatment và 2,0% ở holdout, tương đương uplift 1,0 điểm phần trăm và khoảng 200 khách tăng thêm trên 20.000 người treatment. Doanh thu tăng thêm ước lượng là 24.000 USD, iROAS 1,0x và incremental media CAC 120 USD. Với gross margin 40% và 2.000 USD chi phí chiến dịch ngoài media, contribution 30 ngày ước lượng là âm 16.400 USD; break-even iROAS all-in khoảng 2,71x. Kết quả conversion uplift cần được đọc cùng kiểm tra assignment, contamination và độ bất định của revenue/profit. Đề nghị giữ holdout, rà soát attribution/cost definitions và thử nghiệm lại audience/creative/offer trước khi cấp thêm ngân sách. Không cộng LTV dự báo vào kết quả 30 ngày cho tới khi có dữ liệu cohort và giả định được Finance xác nhận.

### 18.2. Mẫu executive chart

Khi trình bày, dùng một bảng so sánh metric cùng đơn vị thay vì một con số ROAS lớn đứng riêng:

| Attribution view | Incrementality view | Profitability view |
| --- | --- | --- |
| ROAS 3,0x | iROAS 1,0x | Contribution −16.400 USD |
| Attributed CAC 40 USD | Incremental CAC 120 USD | Break-even iROAS 2,71x |

Ghi rõ các chỉ số thuộc cùng campaign, currency và outcome window. Đánh dấu estimate và confidence interval ở conversion lift; không tạo cảm giác các point estimates là số chắc chắn.

## 19. Những sai lầm thường gặp

| Sai lầm | Vì sao gây hiểu lầm | Cách khắc phục |
| --- | --- | --- |
| Gọi attributed ROAS là incremental ROAS | Attribution credit không phải counterfactual | Dùng holdout/causal design để đo incrementality |
| Lấy toàn bộ platform revenue làm doanh thu tăng thêm | Có thể bao gồm organic demand | So treatment với holdout |
| Tính CAC bằng mọi conversion được click | Clicked users tự chọn, propensity cao | Báo attributed CAC riêng; dùng incremental CAC cho hiệu quả tăng thêm |
| Chỉ trừ media spend | Bỏ creative, agency, incentive và chi phí vận hành | Công bố cost scope và all-in contribution |
| Dùng revenue thay gross profit | Không tính giá vốn/margin | Nhân incremental net revenue với margin phù hợp |
| Trừ voucher hai lần | Net revenue đã giảm discount | Đối soát data dictionary/finance definition |
| Coi non-buyer revenue NULL là 0 | Missingness bị biến thành outcome hợp lệ | Phân biệt no purchase với unobserved |
| So raw conversion counts khi n khác nhau | Bỏ qua denominator | So rates hoặc revenue per eligible unit |
| So AOV chỉ ở converters | Conditioning trên biến chịu treatment ảnh hưởng | Dùng revenue per randomized eligible unit cho ITT |
| Xóa holdout vì làm ROAS thấp | Mất counterfactual | Giữ holdout theo design |
| Chuyển sang as-treated sau khi xem kết quả | Selection bias | Dùng ITT chính, as-treated chỉ là phụ với phương pháp phù hợp |
| Không kiểm tra identity cross-device | Một người có thể ở hai arm | Deduplicate identity trước randomization |
| Không kiểm tra contamination | Holdout vẫn nhận ads | Audit suppression/exposure, báo ITT và contamination |
| Dùng attribution window khác nhau | Kênh không so sánh công bằng | Chuẩn hóa window hoặc báo riêng |
| Dùng margin chung cho product mix khác nhau | Gross profit sai | Finance-approved margin theo category/cohort |
| Cộng LTV dự báo như revenue đã quan sát | Forecast có uncertainty | Báo riêng observed contribution và LTV scenarios |
| Chia cho incremental customers gần 0 | iCAC có thể vô hạn/không ổn định | Báo denominator, CI và undefined nếu không có lift |
| Scale theo average iROAS | Marginal audience có thể kém hơn | Đo marginal iROAS khi tăng budget |
| Dùng conversion CI như profit CI | Bỏ qua variance của revenue/margin/cost | Bootstrap/randomization trên contribution ở cấp unit |
| Kết luận có lãi vì p-value nhỏ | Statistical evidence khác unit economics | Đánh giá iROAS, contribution và break-even |

## 20. Bài tập thực hành

**Quy ước:** Bài 1–15 và 18–20 dùng case tổng hợp ở mục 4. Bài 16–17 là tình huống thiết kế độc lập. Không cộng dữ liệu giữa các tình huống.

### Bài 1 — Conversion rate

Tính conversion rate treatment và holdout từ số khách chuyển đổi và số khách đủ điều kiện.

### Bài 2 — Uplift

Tính absolute uplift theo điểm phần trăm và relative lift so với holdout.

### Bài 3 — Incremental customers

Ước lượng số khách tăng thêm trong 20.000 treatment customers nếu counterfactual rate bằng holdout.

### Bài 4 — Attributed ROAS

Tính media ROAS từ attributed revenue 72.000 USD và media spend 24.000 USD. Giải thích metric này không chứng minh điều gì.

### Bài 5 — Attributed CAC

Tính media attributed CAC nếu platform ghi công 600 khách mới.

### Bài 6 — Incremental CAC

Tính incremental media CAC và all-in incremental CAC khi other campaign cost là 2.000 USD.

### Bài 7 — Incremental revenue

Tính net revenue per eligible customer cho từng nhóm, sau đó tính incremental revenue cho treatment audience.

### Bài 8 — iROAS

Tính incremental ROAS và so với attributed ROAS. Vì sao hai chỉ số khác nhau?

### Bài 9 — Incremental contribution

Với gross margin 40%, tính incremental gross profit và contribution sau media spend cùng 2.000 USD other cost.

### Bài 10 — Break-even

Tính break-even iROAS all-in khi tổng campaign cost là 26.000 USD và gross margin 40%.

### Bài 11 — Khách cần hòa vốn

Nếu mỗi khách tăng thêm tạo 120 USD net revenue và gross margin 40%, cần bao nhiêu incremental customers để bù 26.000 USD cost?

### Bài 12 — Contribution mỗi khách

Tính contribution 30 ngày trên mỗi khách tăng thêm khi all-in incremental CAC là 130 USD.

### Bài 13 — Khoảng tin cậy uplift

Dùng \(p_T=0.03\), \(p_C=0.02\), \(n_T=n_C=20{,}000\). Tính SE và Wald 95% CI cho risk difference.

### Bài 14 — Đọc CI

Chuyển CI uplift ở bài 13 thành khoảng số incremental customers trên 20.000 treatment users. Vì sao không gọi đây là CI profit?

### Bài 15 — Revenue per eligible unit

Vì sao nên so sánh doanh thu trên toàn bộ randomized customers thay vì chỉ AOV trong nhóm đã mua?

### Bài 16 — Tình huống độc lập: non-compliance

Một số khách được gán treatment không nhận impression; một số holdout vẫn nhìn thấy ads. Primary analysis nên giữ nhóm theo exposure thực tế hay assignment? Vì sao?

### Bài 17 — Tình huống độc lập: holdout theo geo

Nếu randomize theo 8 khu vực (4 treatment, 4 holdout), có thể coi hàng nghìn customers là hàng nghìn assignment units độc lập không? Cần chú ý gì?

### Bài 18 — Chi phí và margin

Gross margin đã bao gồm fulfillment variable cost; net revenue đã trừ voucher. Nêu các khoản không được trừ thêm lần nữa khi tính contribution.

### Bài 19 — LTV

Một stakeholder muốn cộng doanh thu LTV dự báo 12 tháng vào incremental revenue 30 ngày để campaign có lãi. Bạn cần yêu cầu bằng chứng và trình bày thế nào?

### Bài 20 — Decision memo

Viết 6–9 câu cho marketing lead, tóm tắt attributed ROAS, iROAS, incremental CAC, contribution, break-even và quyết định đề xuất. Nêu ít nhất hai giới hạn.

## 21. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở lời giải đầy đủ 20 bài tập</summary>

**Bài 1:** Treatment \(600/20{,}000=3.0\%\). Holdout \(400/20{,}000=2.0\%\). Denominator là toàn bộ khách đủ điều kiện được gán nhóm, không chỉ người có click.

**Bài 2:** Absolute uplift \(3\%-2\%=+1.0\) điểm phần trăm. Relative lift \((3\%-2\%)/2\%=+50\%\). Không gọi +1 pp là +1% tương đối.

**Bài 3:** Counterfactual customers trong 20.000 treatment units là \(20{,}000\times2\%=400\). Treatment có 600 nên incremental customers ước lượng \(600-400=\boxed{200}\).

**Bài 4:** \(72{,}000/24{,}000=\boxed{3.0x}\). Nó chỉ nói doanh thu được attribution trên media spend, không chứng minh 72.000 USD là doanh thu tăng thêm hay campaign có lãi.

**Bài 5:** \(24{,}000/600=\boxed{40\text{ USD}}\) media attributed CAC. Nếu cộng 2.000 USD other cost, attributed all-in CAC là \(26{,}000/600=43.33\) USD.

**Bài 6:** Incremental media CAC \(24{,}000/200=\boxed{120\text{ USD}}\). All-in incremental CAC \(26{,}000/200=\boxed{130\text{ USD}}\).

**Bài 7:** Treatment \(72{,}000/20{,}000=3.60\) USD/eligible customer; holdout \(48{,}000/20{,}000=2.40\) USD. Difference \(1.20\) USD mỗi treatment-eligible customer. Tổng incremental revenue \(1.20\times20{,}000=\boxed{24{,}000\text{ USD}}\).

**Bài 8:** iROAS \(24{,}000/24{,}000=\boxed{1.0x}\). Attributed ROAS 3.0x dùng doanh thu platform ghi công; iROAS dùng chênh lệch doanh thu treatment với counterfactual holdout. Attribution có thể ghi công cho khách vốn vẫn mua.

**Bài 9:** Incremental gross profit \(24{,}000\times40\%=9{,}600\) USD. Contribution \(9{,}600-24{,}000-2{,}000=\boxed{-16{,}400\text{ USD}}\).

**Bài 10:** Break-even iROAS all-in \(26{,}000/(24{,}000\times0.40)=\boxed{2.7083x}\). Không có other cost thì break-even media-only là \(1/0.40=2.5x\).

**Bài 11:** Gross profit mỗi khách \(120\times0.40=48\) USD. Số khách hòa vốn \(26{,}000/48=541.67\), làm tròn lên **542 khách tăng thêm**.

**Bài 12:** Gross profit 48 USD trừ all-in incremental CAC 130 USD bằng \(\boxed{-82\text{ USD/khách}}\) trong cửa sổ 30 ngày.

**Bài 13:** \(SE=\sqrt{0.03(0.97)/20{,}000+0.02(0.98)/20{,}000}\approx0.00156045\). CI \(0.01\pm1.96(0.00156045)\approx[0.00694,0.01306]\), tương đương **[+0,694; +1,306] pp**. Đây là Wald approximation.

**Bài 14:** Nhân hai đầu CI với 20.000 treatment users được khoảng **[139; 261] incremental customers**. Đây là CI chuyển từ risk difference với treatment size cố định. Profit còn phụ thuộc revenue/customer, margin, refunds, cost và covariance; không thể gọi là CI profit.

**Bài 15:** Chỉ nhìn người đã mua điều kiện hóa trên outcome bị treatment tác động; treatment có thể đổi cả xác suất mua và thành phần khách mua. Revenue trên toàn bộ randomized customers, kể cả zero cho non-buyers, đo ITT revenue per eligible unit và tránh selection này.

**Bài 16:** Giữ assignment ban đầu cho primary **ITT analysis**. Non-compliance là một phần thực tế của việc triển khai; đổi nhãn theo exposure có thể gây selection bias vì người được phân phối ads khác người không được phân phối. Báo contamination/exposure rate và chỉ làm as-treated phụ với phương pháp thích hợp.

**Bài 17:** Không. Đơn vị randomization là **khu vực**, nên có 8 assignment units, không phải hàng nghìn khách độc lập. Cần cluster-aware inference, xem ICC/design effect và số cụm nhỏ; cân nhắc thêm nhiều khu vực hoặc thiết kế khác.

**Bài 18:** Không trừ lại fulfillment variable cost nếu đã nằm trong gross margin; không trừ voucher lần nữa nếu net revenue đã trừ. Chỉ trừ những khoản incremental campaign/operating cost chưa được phản ánh trong net revenue hoặc gross margin. Ghi rõ shared overhead nếu chỉ phân bổ.

**Bài 19:** Yêu cầu cohort retention, repeat purchase, gross margin, variable servicing cost, refund/churn, discount rate, horizon và calibration/backtest. Trình bày incremental contribution quan sát 30 ngày riêng với LTV forecast và sensitivity; không gộp forecast thành revenue đã xảy ra. Finance owner cần xác nhận giả định.

**Bài 20:** Ví dụ memo 8 câu: “Attribution ghi nhận 72.000 USD doanh thu trên 24.000 USD media spend, ROAS 3,0x và media attributed CAC 40 USD. Holdout 20.000/20.000 cho thấy conversion 3,0% so với 2,0%, tương đương uplift +1 pp và ước lượng 200 khách tăng thêm. Doanh thu thuần tăng thêm ước lượng 24.000 USD, nên iROAS là 1,0x và incremental media CAC là 120 USD. Với gross margin 40% và 2.000 USD chi phí khác, contribution 30 ngày âm 16.400 USD. Break-even iROAS all-in khoảng 2,71x, cao hơn đáng kể kết quả hiện tại. Chúng ta chưa nên mở rộng ngân sách theo cấu hình này. Cần xác minh suppression/identity, attribution window và cost definitions, đồng thời đánh giá guardrails và revenue uncertainty. LTV tương lai chỉ được xem riêng sau khi có dữ liệu cohort và giả định Finance xác nhận.”

</details>

## 22. Checklist trước khi kết luận chiến dịch có hiệu quả

- [ ] Business question và quyết định cần hỗ trợ được ghi rõ.
- [ ] Population, eligibility và assignment unit được xác định trước.
- [ ] Holdout/control có counterfactual hợp lý.
- [ ] Assignment logs và randomization integrity được kiểm tra.
- [ ] Identity deduplication/cross-device joins được xác minh.
- [ ] Holdout suppression và campaign exposure được audit.
- [ ] ITT được dùng làm phân tích chính khi có non-compliance.
- [ ] Outcome window đủ và nhất quán giữa các nhóm.
- [ ] Conversion và net revenue có định nghĩa thống nhất.
- [ ] Non-buyers có revenue zero; missing outcome không bị đổi thành zero.
- [ ] Refund, discount, tax và currency được xử lý nhất quán.
- [ ] Attribution model/window được công bố.
- [ ] Attributed revenue không bị gọi là incremental revenue.
- [ ] Media spend là chi tiêu thực tế, cùng currency/period.
- [ ] Agency/creative/technology và other campaign costs được kiểm kê.
- [ ] Gross margin được Finance owner xác nhận.
- [ ] Không trừ một khoản chi phí hai lần.
- [ ] Attributed CAC và incremental CAC có denominator riêng.
- [ ] Conversion uplift được tính theo rate, không chỉ raw counts.
- [ ] Incremental customers dùng đúng treatment population size.
- [ ] Incremental revenue tính trên revenue per eligible unit.
- [ ] iROAS dùng incremental revenue/media spend.
- [ ] Incremental gross profit dùng margin phù hợp.
- [ ] Contribution trừ đúng incremental campaign costs.
- [ ] Break-even iROAS phản ánh margin và all-in cost scope.
- [ ] CI/p-value được báo cho outcome phù hợp.
- [ ] CI conversion không bị gọi nhầm là CI profit.
- [ ] Revenue/profit uncertainty được ước lượng từ unit-level data.
- [ ] Clustering, interference và contamination được xem xét.
- [ ] SRM và attrition/missingness được kiểm tra.
- [ ] Channel overlap/cannibalization được thảo luận.
- [ ] LTV forecast tách khỏi contribution đã quan sát.
- [ ] Sensitivity theo margin, cost, AOV và retention được trình bày.
- [ ] Scale decision xét marginal iROAS, không chỉ average iROAS.
- [ ] Guardrails (refund, complaint, retention, quality) được xem xét.
- [ ] Primary và exploratory analyses được tách.
- [ ] Query/code, source snapshot và dependencies có thể tái lập.
- [ ] Recommendation có owner, điều kiện và bước tiếp theo.

## 23. Kết luận

Một chiến dịch có thể có **attributed ROAS cao nhưng incremental profit âm**. Để đánh giá đúng, analyst cần đi từ counterfactual đến unit economics:

~~~mermaid
flowchart TD
  A[Campaign question] --> B[Define population and outcome]
  B --> C[Randomized holdout or causal design]
  C --> D[Audit assignment, identity and data]
  D --> E[Estimate incremental customers and revenue]
  E --> F[Calculate iROAS and incremental CAC]
  F --> G[Apply margin and all-in campaign costs]
  G --> H[Break-even and sensitivity]
  H --> I[Decision with uncertainty and guardrails]
~~~

### 23.1. Các con số cần nhớ trong case tổng hợp

| Chỉ số | Kết quả |
| --- | ---: |
| Attributed revenue | 72.000 USD |
| Media spend | 24.000 USD |
| Attributed ROAS | **3,0x** |
| Attributed media CAC | 40 USD |
| Incremental customers | 200 |
| Incremental revenue | 24.000 USD |
| Incremental ROAS | **1,0x** |
| Incremental media CAC | 120 USD |
| Incremental gross profit | 9.600 USD |
| Other campaign cost | 2.000 USD |
| Incremental contribution | **−16.400 USD** |
| Break-even all-in iROAS | **2,708x** |

### 23.2. Bốn nguyên tắc khi báo cáo

**1. Attribution không phải incrementality.** Attribution trả lời ai được ghi công; holdout/causal design trả lời kết quả tăng thêm so với counterfactual.

**2. Revenue không phải profit.** Phải áp gross margin và trừ đúng chi phí chiến dịch; giữ nhất quán định nghĩa net revenue và tránh double-counting.

**3. CAC cần đúng mẫu số.** Attributed CAC dùng khách được attribution; incremental CAC dùng khách tăng thêm. Hai con số có thể khác xa nhau.

**4. Quyết định phải dựa trên economics và uncertainty.** So iROAS với break-even, đọc CI/assumptions, guardrails và marginal performance trước khi scale.

Với dịch vụ **DATA_ANALYTICS**, mục tiêu không phải làm cho một campaign dashboard trông đẹp. Mục tiêu là giúp doanh nghiệp hiểu phần giá trị thực sự do chiến dịch tạo ra, chi phí để tạo phần giá trị đó và điều kiện cần để một quyết định marketing có cơ sở.
