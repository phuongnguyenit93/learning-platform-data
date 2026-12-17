# So sánh giá trị vòng đời theo biên đóng góp với chi phí thu hút khách

## 1. Tại sao CLV lớn hơn CAC chưa chắc là lý do đủ để mở rộng ngân sách?

Một báo cáo marketing viết: “Khách hàng mang lại doanh thu vòng đời 1.200.000 VNĐ, chi phí thu hút khách (CAC) chỉ 300.000 VNĐ; tỷ lệ LTV/CAC bằng 4, vậy chiến dịch chắc chắn có lãi.” Phép chia có thể đúng, nhưng **hai đại lượng chưa chắc cùng đơn vị kinh tế**. Doanh thu 1,2 triệu không phải phần doanh nghiệp thực sự giữ lại sau chi phí cung ứng, thanh toán, hỗ trợ, khuyến mãi và hoàn tiền. CAC cũng có thể mới bao gồm media spend mà bỏ phí agency, công cụ và incentive thu hút.

Ngay cả khi dùng **CLV theo biên đóng góp**, một kết quả dương nhỏ vẫn dễ đảo dấu vì khách hàng mua lại ít hơn dự kiến, biên đóng góp giảm, acquisition cost tăng hoặc doanh thu đến quá muộn. Ngoài ra, kênh được **quy gán** nhiều khách không tự chứng minh chiến dịch đã **tạo thêm** từng ấy khách.

Trong chương **Lợi nhuận và hiệu quả đơn vị**, dịch vụ **DATA_ANALYTICS** biến câu hỏi kinh doanh thành kế hoạch phân tích: dùng Python hoặc R khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo để đưa ra khuyến nghị có căn cứ. Với unit economics, câu hỏi phải bắt đầu bằng:

> “Trên **mỗi khách hàng mới được thu hút theo định nghĩa thống nhất**, giá trị đóng góp đã quan sát và dự báo trong horizon cụ thể là bao nhiêu, CAC đầy đủ là bao nhiêu, độ bất định có thể khiến chênh lệch đổi dấu hay không?”

**Nguyên tắc:** So **CM-LTV với CAC có cùng cohort, mẫu số, thời điểm, đơn vị tiền và phạm vi chi phí**. Ghi rõ các số đã quan sát, các số mô hình dự báo và những chi phí chưa có trong phép so sánh. Không coi CLV/CAC trên một cohort là hiệu ứng nhân quả của marketing.

Toàn bộ tình huống, số tiền, doanh thu và hành vi trong bài là **dữ liệu tổng hợp giả định phục vụ học tập**, không phải số liệu của doanh nghiệp thực tế.

## 2. Kết quả cần đạt

Sau bài này, người học có thể:

1. Phân biệt **GMV, recognized revenue, gross profit, contribution margin, CM-LTV và net lifetime value**.
2. Chốt **cohort khách hàng mới, grain canonical customer, t0, horizon, tiền tệ, đối tượng CAC và phạm vi chi phí**.
3. Xây contribution ledger có **refund, chi phí biến đổi và giá trị âm**, tránh ghi chi phí thu hút hai lần.
4. Tính **observed 180-day contribution** theo mọi acquired users, gồm người không mua.
5. Cộng **forecast tail D180–D364** để có một **CM-LTV365 danh nghĩa giả định**, không gọi là lifetime vô hạn.
6. Tính CAC đầy đủ theo kênh, **CM-LTV/CAC, CM-LTV−CAC, net unit margin và break-even future tail**.
7. Tổng hợp đa kênh bằng **trọng số số khách hoặc tổng tiền**, tránh trung bình tỷ số kênh tùy tiện.
8. Đánh giá **cohort maturity, selection, missingness, out-of-time calibration, uncertainty và stress scenarios**.
9. Phân biệt **CM-LTV/CAC dự báo ở ngân sách hiện tại** với **incremental CAC, marketing lift và marginal economics khi scale**.
10. Tái lập số học bằng Python, SQL, R; giải một bài độc lập và viết readout cho quyết định ngân sách.

## 3. Bốn lớp kinh tế thường bị gọi chung là “LTV”

| Đại lượng | Nội dung | Rủi ro nếu đem so trực tiếp với CAC |
| --- | --- | --- |
| **GMV / gross booking value** | Tổng giá trị đơn đặt thuê hoặc giao dịch đi qua nền tảng | Có thể bao gồm tiền thuộc nhà cung cấp, không phải doanh thu nền tảng |
| **Net recognized revenue** | Doanh thu được ghi nhận theo contract accounting sau các điều chỉnh tương ứng | Chưa trừ mọi chi phí để phục vụ giao dịch |
| **Gross profit** | Revenue trừ cost of goods/services theo quy tắc kế toán | Có thể chưa phản ánh payment fee, support, risk cost |
| **Contribution margin (CM)** | Revenue hợp lệ **trừ các khoản chi phí biến đổi được định nghĩa rõ**, trước acquisition spend nếu hợp đồng chỉ số quy định | Đây là cơ sở phù hợp hơn để so với CAC, nhưng chưa là lợi nhuận ròng doanh nghiệp |
| **Observed CM per acquired customer** | Tổng CM trong cửa sổ đã trưởng thành / mọi acquired customers | Không tự bao gồm tương lai chưa quan sát |
| **Forecast CM-LTV** | CM kỳ vọng trong một horizon tương lai theo mô hình | Có model, sampling, process và market uncertainty |
| **CM-LTV trừ CAC** | Giá trị kỳ vọng còn lại trên acquired customer trong cùng phạm vi | Có thể chưa trừ fixed/overhead, cost of capital, tax |
| **Causal incremental value** | Chênh CM nếu được và không được gán một chính sách | Cần counterfactual, không suy từ score CLV cao |

**GMV không phải revenue, revenue không phải CM, CM không phải net profit.** Tùy mô hình nền tảng là agent hay principal và chính sách kế toán, cách ghi nhận revenue có thể khác. Bài không áp đặt một quy tắc ghi nhận doanh thu cho mọi sản phẩm.

## 4. Contribution margin: đừng nhân doanh thu bằng một tỷ lệ tùy ý

Một contract minh họa cho giao dịch của một marketplace:

| Khoản mục trên một booking giả định | Số tiền (VNĐ) | Cách hiểu |
| --- | ---: | --- |
| **GMV giá trị đặt thuê** | **1.000.000** | Không tự là doanh thu nền tảng |
| **Phí nền tảng đủ điều kiện ghi nhận** | **+200.000** | Minh họa take rate 20%, trước điều chỉnh |
| **Hoàn phí/reversal hợp lệ** | **−20.000** | Theo policy đã chốt |
| **Net platform revenue** | **180.000** | Phần revenue sau hoàn phí |
| **Phí thanh toán biến đổi** | **−12.000** | Phát sinh theo giao dịch |
| **Chi phí hỗ trợ biến đổi** | **−20.000** | Phân bổ theo driver phục vụ |
| **Dự phòng rủi ro biến đổi** | **−8.000** | Theo economic contract |
| **Hạ tầng biến đổi** | **−5.000** | Không tính overhead cố định |
| **Contribution trước acquisition** | **135.000** | 180.000−12.000−20.000−8.000−5.000 |

Giả sử **mã ưu đãi dùng để thu hút khách** đã được ghi trong acquisition cost và **chưa trừ ở net revenue**. Không được tiếp tục trừ khoản đó lần nữa khi tính CM. Ngược lại, nếu promotion làm giảm revenue đã ghi sổ, phải kiểm tra ledger để không cộng nó vào CAC thêm lần nữa.

\[
\boxed{
CM_{\mathrm{booking}}
=Revenue_{\mathrm{net}}
-Cost_{\mathrm{payment}}
-Cost_{\mathrm{support}}
-Cost_{\mathrm{risk}}
-Cost_{\mathrm{variable\ service}}.
}
\]

Đây chỉ là **ví dụ định nghĩa CM**. Không dùng 135.000 VNĐ làm margin cho mọi booking trong các bảng cohort tiếp theo; các bảng cohort được cho **trực tiếp bằng contribution đã chuẩn hóa**, không suy từ một booking cố định.

### Phân biệt “fully loaded CAC” và overhead

Trong bài, CAC bao gồm các **chi phí thu hút được quy thuộc vào cohort**, ví dụ media, agency/creative và incentive acquisition, theo một chính sách phân bổ đã công bố. Không có nghĩa phải chia **toàn bộ overhead, chi phí văn phòng và R&D** vào CAC. Hãy gọi rõ **CAC theo contract nào**; số nào chưa có sẽ thuộc phân tích lợi nhuận toàn doanh nghiệp riêng.

## 5. Công thức CM-LTV và CAC phải chung đối tượng

Với acquired customer \(u\), horizon \(H\) ngày từ t0, đóng góp kinh tế có thể âm, bằng 0 hoặc dương:

\[
CM_{u,[0,H)}
=\sum_{j:\ 0\le t_{uj}<H}
\mathrm{SignedContribution}_{uj}.
\]

Với cohort có \(N\) acquired users, **mean observed CM**:

\[
\boxed{
\widehat{\mu}_{CM,H}
=\frac{1}{N}\sum_{u=1}^{N}CM_{u,[0,H)}.
}
\]

Khi có tail chưa quan sát:

\[
\boxed{
\widehat{CM\text{-}LTV}_{365}
=\widehat{\mu}_{CM,180}^{observed}
+\widehat{T}_{D180:D364}^{forecast}.
}
\]

Với acquisition cost \(A\) của **chính cohort đó**:

\[
\boxed{
CAC=\frac{A_{\mathrm{eligible\ acquisition}}}
{N_{\mathrm{acquired\ users}}}.
}
\]

Unit economics theo contribution và cùng basis:

\[
\mathrm{CM\text{-}LTV/CAC}
=\frac{\widehat{CM\text{-}LTV}}{CAC},
\]

\[
\boxed{
\mathrm{NetUnitValue}
=\widehat{CM\text{-}LTV}-CAC.
}
\]

Nếu denominator của LTV là **active buyers**, còn denominator của CAC là **all acquired users**, phép trừ và chia **không còn cùng đối tượng**. Đừng dùng mean CM trên buyers để quyết định có thể trả bao nhiêu cho một **new acquisition**.

## 6. Hợp đồng đo lường của tình huống xuyên suốt

| Thành phần | Định nghĩa ví dụ giả định |
| --- | --- |
| **Cohort** | **10.000 canonical customers mới**, cùng t0 = **01/01/2026 00:00 Asia/Ho_Chi_Minh** |
| **Kênh phân loại** | **Paid Search (4.000)** và **Paid Social (6.000)**, gắn nhãn một lần tại acquisition, loại trừ nhau |
| **Acquired customer** | ID duy nhất thỏa tiêu chí khách hàng mới; gồm người không đặt thuê |
| **Historical window** | **D0–D179**, từ t0 tới **trước t0+180 ngày** (30/06/2026 00:00) |
| **Forecast horizon** | **D180–D364**, từ t0+180 đến trước t0+365 (01/01/2027 00:00) |
| **Điểm chấm tail** | **t0+180**, chỉ dùng features có sẵn trước thời điểm này |
| **Data completeness giả định** | Source CM180 và acquisition cost **đã COMPLETE tại điểm chấm** trong bộ dữ liệu lý tưởng hóa |
| **Economic value** | Contribution danh nghĩa trên acquired user, đã trừ variable service/refunds theo contract nhưng **chưa trừ acquisition cost** |
| **CM-LTV365** | Tổng observed 180d + forecast 185d, **không phải lifetime vô hạn**, không chiết khấu |
| **CAC** | Media + agency/creative + incentive acquisition được phân bổ đúng kênh, không nằm trong CM ledger |
| **Currency** | VNĐ; một số bảng ghi triệu hoặc nghìn VNĐ và luôn ghi đơn vị |
| **Mục đích** | So CM-LTV365 giả định với CAC và đánh giá độ nhạy của quyết định |

**Lưu ý thời gian:** Tại đúng mốc t0+180, các khoản refund nhập muộn có thể khiến observed 180d chưa COMPLETE trong hệ thống thật. Ví dụ giả định nguồn đã hoàn chỉnh để tập phép tính. Trong sản xuất, cần **watermark, accounting cutoff, dữ liệu được phép biết tại prediction time**; tuyệt đối không dùng booking D180–D364 để huấn luyện/chấm dự báo tại D180.

Hai kênh được gán nhãn độc quyền theo rule acquisition được chốt. Đây là **phân nhóm kế toán chi phí**, không chứng minh từng khách hoàn toàn incremental do paid media: có thể vẫn có khách tự mua nếu không chạy campaign. Bài sẽ phân biệt vấn đề nhân quả ở phần sau.

## 7. Dữ liệu contribution 180 ngày: bao gồm 0 và số âm

### 7.1. Paid Search, 4.000 acquired customers

| CM180 trên một customer | Số users | Tổng CM180 |
| --- | ---: | ---: |
| **−50.000 VNĐ** | **400** | **−20.000.000 VNĐ** |
| **0 VNĐ** | **1.600** | **0 VNĐ** |
| **+400.000 VNĐ** | **1.400** | **560.000.000 VNĐ** |
| **+800.000 VNĐ** | **600** | **480.000.000 VNĐ** |
| **Tổng Paid Search** | **4.000** | **1.020.000.000 VNĐ** |

\[
\boxed{
\widehat{\mu}_{Search,180}
=1.020.000.000/4.000
=255.000\ \mathrm{VNĐ/customer}.
}
\]

### 7.2. Paid Social, 6.000 acquired customers

| CM180 trên một customer | Số users | Tổng CM180 |
| --- | ---: | ---: |
| **−40.000 VNĐ** | **600** | **−24.000.000 VNĐ** |
| **0 VNĐ** | **2.400** | **0 VNĐ** |
| **+300.000 VNĐ** | **2.400** | **720.000.000 VNĐ** |
| **+600.000 VNĐ** | **600** | **360.000.000 VNĐ** |
| **Tổng Paid Social** | **6.000** | **1.056.000.000 VNĐ** |

\[
\boxed{
\widehat{\mu}_{Social,180}
=1.056.000.000/6.000
=176.000\ \mathrm{VNĐ/customer}.
}
\]

### 7.3. Toàn cohort

\[
CM180_{\mathrm{total}}
=1.020.000.000+1.056.000.000
=\boxed{2.076.000.000\ \mathrm{VNĐ}}.
\]

\[
\boxed{
\widehat{\mu}_{180,\mathrm{overall}}
=2.076.000.000/10.000
=207.600\ \mathrm{VNĐ/customer}.
}
\]

Có **1.000/10.000 khách CM âm (10%)**, **4.000 khách bằng 0 (40%)**, **5.000 khách có CM dương (50%)**. Khách có CM âm **không phải dữ liệu lỗi mặc định**: có thể do refund và chi phí phục vụ hợp lệ. Không cắt âm về 0 để làm đẹp báo cáo.

Nếu chỉ chia tổng CM **dương** cho **5.000 người dương**:

\[
\frac{560+480+720+360}{5.000}
\text{ triệu VNĐ}
=\boxed{424.000\ \mathrm{VNĐ/positive\ CM\ customer}},
\]

thì mẫu số đã **chọn theo kết quả**. Không lấy 424.000 VNĐ so với CAC của **mọi acquired users** để kết luận một acquisition mới sẽ sinh lời. Giá trị đúng trên cohort gốc vẫn là **207.600 VNĐ trong 180 ngày**.

## 8. CAC phải bao gồm những khoản nào?

Giả định chi phí thu hút được phân bổ như sau (khác chi phí giao dịch đã nằm trong CM):

| Khoản CAC **trên acquired customer** | **Paid Search** | **Paid Social** |
| --- | ---: | ---: |
| **Media spend** | **280.000 VNĐ** | **240.000 VNĐ** |
| **Agency/creative/acquisition operations** | **30.000 VNĐ** | **25.000 VNĐ** |
| **Acquisition incentive đã tách khỏi CM ledger** | **20.000 VNĐ** | **15.000 VNĐ** |
| **Fully allocated CAC theo contract** | **330.000 VNĐ** | **280.000 VNĐ** |
| **Acquired customers** | **4.000** | **6.000** |
| **Tổng acquisition cost** | **1.320.000.000 VNĐ** | **1.680.000.000 VNĐ** |

Kiểm tra chi phí theo kênh:

\[
4.000(280.000+30.000+20.000)
=\boxed{1.320.000.000}.
\]

\[
6.000(240.000+25.000+15.000)
=\boxed{1.680.000.000}.
\]

Trên toàn cohort:

\[
\boxed{
CAC_{\mathrm{overall}}
=\frac{1.320.000.000+1.680.000.000}{10.000}
=300.000\ \mathrm{VNĐ/customer}.
}
\]

**Không** lấy chi phí Paid Search chia cho số **clicks** nếu CLV đo trên acquired customers. CAC có thể có nhiều biến thể (new paying customer, new account, activated customer); mỗi biến thể cần **đúng mẫu số**. Phân loại kênh bằng UTM/last touch là một quy tắc attribution, không tự là bằng chứng số acquisitions gây ra bởi quảng cáo.

## 9. Phần tail chưa quan sát phải được dán nhãn “forecast”

Giả sử một mô hình dự báo đã được đánh giá trên các cohort lịch sử trưởng thành (trong bài **chỉ giả định**, chưa cung cấp kết quả backtest) cho:

| Kênh | Observed CM D0–D179 | **Forecast tail D180–D364** | **Nominal CM-LTV365** |
| --- | ---: | ---: | ---: |
| **Paid Search** | **255.000 VNĐ** | **115.000 VNĐ** | **370.000 VNĐ** |
| **Paid Social** | **176.000 VNĐ** | **84.000 VNĐ** | **260.000 VNĐ** |

Tính:

\[
\mathrm{CM\text{-}LTV}_{365,Search}
=255.000+115.000
=\boxed{370.000\ \mathrm{VNĐ/customer}}.
\]

\[
\mathrm{CM\text{-}LTV}_{365,Social}
=176.000+84.000
=\boxed{260.000\ \mathrm{VNĐ/customer}}.
\]

Đây là **mean cohort CM-LTV365 giả định** tại mốc 180 ngày, không phải số tiền chắc chắn từ từng khách; thực tế D180–D364 chưa hoàn tất ở prediction time. Không được ghi “đã thu được 370.000 VNĐ” nếu mới thu được **255.000** và 115.000 còn là forecast.

## 10. Kết quả CM-LTV/CAC và CM-LTV trừ CAC theo kênh

| Chỉ số | Paid Search | Paid Social |
| --- | ---: | ---: |
| **CM-LTV365 nominal / acquired user** | **370.000 VNĐ** | **260.000 VNĐ** |
| **Fully allocated CAC / acquired user** | **330.000 VNĐ** | **280.000 VNĐ** |
| **CM-LTV/CAC** | **1,1212×** | **0,9286×** |
| **CM-LTV−CAC / acquired user** | **+40.000 VNĐ** | **−20.000 VNĐ** |
| **Net unit value / CAC** | **+12,12%** | **−7,14%** |
| **Total expected CM-LTV365** | **1.480.000.000 VNĐ** | **1.560.000.000 VNĐ** |
| **Total cohort CAC** | **1.320.000.000 VNĐ** | **1.680.000.000 VNĐ** |
| **Total expected net contribution after acquisition** | **+160.000.000 VNĐ** | **−120.000.000 VNĐ** |

Đối soát:

\[
\mathrm{Search}:\
(370.000-330.000)\times4.000
=\boxed{+160.000.000\ \mathrm{VNĐ}}.
\]

\[
\mathrm{Social}:\
(260.000-280.000)\times6.000
=\boxed{-120.000.000\ \mathrm{VNĐ}}.
\]

**Đây là CM unit economics danh nghĩa trong 365 ngày trước fixed costs, rủi ro mô hình và giá trị vốn theo thời gian.** Số dương ở Search không có nghĩa **ngay tại ngày acquisition** đã thu đủ tiền để bù CAC; số âm ở Social trong một kịch bản chưa chứng minh mọi campaign Social đều lỗ.

## 11. Cách tổng hợp hai kênh đúng: tính trên tổng tiền

Tổng CM-LTV kỳ vọng:

\[
4.000(370.000)+6.000(260.000)
=\boxed{3.040.000.000\ \mathrm{VNĐ}}.
\]

Tổng CAC:

\[
4.000(330.000)+6.000(280.000)
=\boxed{3.000.000.000\ \mathrm{VNĐ}}.
\]

\[
\boxed{
\mathrm{CM\text{-}LTV}_{365,\mathrm{overall}}
=3.040.000.000/10.000
=304.000\ \mathrm{VNĐ/customer}.
}
\]

\[
\boxed{
\mathrm{NetUnitValue}_{\mathrm{overall}}
=304.000-300.000
=+4.000\ \mathrm{VNĐ/customer}.
}
\]

\[
\boxed{
\mathrm{Overall}\ \mathrm{CM\text{-}LTV/CAC}
=\frac{3.040.000.000}{3.000.000.000}
\approx1{,}01333\times.
}
\]

Tổng net expected contribution sau acquisition:

\[
\boxed{
160.000.000-120.000.000
=40.000.000\ \mathrm{VNĐ}.
}
\]

**Không** lấy trung bình đơn giản \((1{,}1212+0{,}9286)/2\) rồi gọi là tỷ lệ của toàn doanh nghiệp: số khách và mức CAC mỗi kênh khác nhau. Ngay cả **trung bình ratio theo số khách** cũng không bằng tổng CLV/tổng CAC khi CAC per user khác nhau. Nếu cần ratio overall, **chia tổng CM-LTV cho tổng CAC**.

Điểm quan trọng: overall net **+4.000 VNĐ/customer** mỏng hơn nhiều so với +40.000 ở Search. **Kết quả tổng hợp che đi kênh Social đang âm theo base assumptions.** Nhưng không được lập tức chuyển toàn bộ ngân sách sang Search khi chưa xét quy mô thị trường, marginal CAC, saturation, mix khách và hiệu ứng tăng thêm thực tế.

## 12. Break-even future tail trên mỗi acquired customer

Với CM180 đã quan sát, để **CM-LTV365 danh nghĩa = CAC**, cần:

\[
\boxed{
\mathrm{Tail}_{\mathrm{break-even}}
=CAC-\mathrm{ObservedCM}_{180}.
}
\]

| Kênh | CAC | Observed CM180 | **Tail cần để hòa vốn** | Tail base forecast |
| --- | ---: | ---: | ---: | ---: |
| **Paid Search** | **330.000** | **255.000** | **75.000 VNĐ** | **115.000 VNĐ** |
| **Paid Social** | **280.000** | **176.000** | **104.000 VNĐ** | **84.000 VNĐ** |
| **Overall per acquired user** | **300.000** | **207.600** | **92.400 VNĐ** | **96.400 VNĐ** |

Điểm hòa vốn của Search thấp hơn base forecast tail **40.000 VNĐ**, còn Social cần tail **cao hơn base 20.000 VNĐ**. Overall chỉ có **4.000 VNĐ đệm** trên một khách, dễ bị xóa bởi sai số mô hình và chi phí.

**Ngưỡng hòa vốn ở đây chỉ là nominal contribution sau acquisition theo contract**: chưa có fixed cost, chiết khấu dòng tiền, chi phí vốn hay safety buffer. Không đổi tên 92.400 VNĐ thành “ngưỡng doanh thu” vì nó là **contribution** sau variable costs.

## 13. Trước khi đề xuất ngân sách, hãy xem khả năng đổi dấu

Cùng observed 180d và CAC, thay giả định tail:

| Kênh | **Low tail** | **Base tail** | **High tail** |
| --- | ---: | ---: | ---: |
| **Paid Search** | **75.000 VNĐ** | **115.000 VNĐ** | **150.000 VNĐ** |
| **Paid Social** | **60.000 VNĐ** | **84.000 VNĐ** | **120.000 VNĐ** |

Các kịch bản **giả định để stress test**, không phải quantiles hoặc credible interval đã được hiệu chỉnh.

| Kịch bản | Search net tổng | Social net tổng | **Net tổng sau acquisition** | **Net / 10.000 users** |
| --- | ---: | ---: | ---: | ---: |
| **Low** | **0 VNĐ** | **−264.000.000 VNĐ** | **−264.000.000 VNĐ** | **−26.400 VNĐ** |
| **Base** | **+160.000.000 VNĐ** | **−120.000.000 VNĐ** | **+40.000.000 VNĐ** | **+4.000 VNĐ** |
| **High** | **+300.000.000 VNĐ** | **+96.000.000 VNĐ** | **+396.000.000 VNĐ** | **+39.600 VNĐ** |

Chẳng hạn Low:

\[
\mathrm{Social}\ CM\text{-}LTV_{365}
=176.000+60.000=236.000,
\]

\[
6.000(236.000-280.000)
=\boxed{-264.000.000\ \mathrm{VNĐ}}.
\]

High:

\[
\mathrm{Search}:\ 4.000(255.000+150.000-330.000)
=300.000.000,
\]

\[
\mathrm{Social}:\ 6.000(176.000+120.000-280.000)
=96.000.000.
\]

**Low/Base/High là kịch bản tham số, không phải CI 95%.** Không suy xác suất lỗ từ chỉ ba giá trị này. Muốn ước lượng xác suất net dương/âm phải đặc tả mô hình xác suất cho future contribution, CAC, channel mix và dependence, rồi kiểm chứng calibration trên các cohort có đủ 365 ngày.

## 14. Đừng nhầm LTV observed, LTV forecast và LTV causal

Ba mệnh đề cần phân biệt:

1. **Observed fact:** “10.000 acquired users có 2,076 tỷ VNĐ CM trong D0–D179, trung bình 207.600 VNĐ theo nguồn đã hoàn tất.”
2. **Forecast:** “Nếu tail model đúng, CM-LTV365 kỳ vọng 304.000 VNĐ/customer, so với CAC 300.000, net danh nghĩa +4.000 VNĐ/customer.”
3. **Causal acquisition value:** “Nếu dừng chiến dịch paid media, doanh nghiệp mất bao nhiêu **khách/CM tăng thêm** so với phản thực?” — **chưa có dữ liệu** trong ví dụ để trả lời.

Trên một dashboard, ba số này nên được đặt ở ba dòng khác nhau, mỗi dòng có định nghĩa, as-of và bằng chứng. Không lấy “khách được gán nguồn Paid Search” đồng nghĩa “khách do Paid Search tạo ra mà nếu không chạy sẽ không có”.

## 15. LTV bình quân, median và khách âm/zero phản ánh những rủi ro khác nhau

Trong hai phân phối 180d:

| Đặc điểm | Paid Search | Paid Social | Toàn cohort |
| --- | ---: | ---: | ---: |
| Acquired users | **4.000** | **6.000** | **10.000** |
| Mean CM180 | **255.000** | **176.000** | **207.600** |
| Median CM180 | **200.000** | **150.000** | **150.000 VNĐ** |
| CM âm | **400 (10%)** | **600 (10%)** | **1.000 (10%)** |
| CM bằng 0 | **1.600 (40%)** | **2.400 (40%)** | **4.000 (40%)** |
| CM dương | **2.000 (50%)** | **3.000 (50%)** | **5.000 (50%)** |

**Kiểm tra median:** Search có vị trí 2.000 là giá trị 0, vị trí 2.001 là 400.000, nên median của 4.000 users là **200.000 VNĐ**. Social có vị trí 3.000 là 0, vị trí 3.001 là 300.000, nên median **150.000 VNĐ**. Ở **10.000 users gộp**, đúng 5.000 người có CM **không dương** và 5.000 người có CM dương: vị trí 5.000 là 0, vị trí 5.001 là 300.000, nên **median tổng là 150.000 VNĐ**.

Median tổng phải tính từ **phân phối gộp**, không bằng trung bình tùy tiện hai median hoặc bằng tỷ lệ zero.

Mean CM180 **207.600** không cho biết một khách ngẫu nhiên sẽ mang lại đúng số đó. Nếu tính toán ngân sách cho 10.000 acquisitions, mean phù hợp cho tổng value kỳ vọng, nhưng phân phối âm/zero, tail và độ lệch giữa nhóm ảnh hưởng risk, cash flow và khả năng dự báo từng khách.

**Không tự lấy các nhóm có CM dương làm “những khách đáng mua” ở thời điểm acquisition**, vì nhãn CM dương chỉ biết sau quan sát. Cần mô hình dùng feature hợp lệ tại decision time và đánh giá ngoài mẫu.

## 16. Tái dựng median trên phân phối gộp thay vì lấy trung bình median kênh

Từ phân phối gộp theo giá trị tăng dần:

| CM180/cust | Search | Social | **Tổng người** | Tích lũy |
| --- | ---: | ---: | ---: | ---: |
| **−50.000** | 400 | 0 | **400** | **400** |
| **−40.000** | 0 | 600 | **600** | **1.000** |
| **0** | 1.600 | 2.400 | **4.000** | **5.000** |
| **300.000** | 0 | 2.400 | **2.400** | **7.400** |
| **400.000** | 1.400 | 0 | **1.400** | **8.800** |
| **600.000** | 0 | 600 | **600** | **9.400** |
| **800.000** | 600 | 0 | **600** | **10.000** |

Median của **10.000 quan sát** là trung bình vị trí 5.000 và 5.001:

\[
\boxed{
\mathrm{Median}_{overall}
=\frac{0+300.000}{2}
=150.000\ \mathrm{VNĐ}.
}
\]

Tỷ lệ khách CM **≤0 là 50%**, nhưng median theo quy tắc lấy trung bình hai vị trí vẫn là 150.000 vì số quan sát chẵn và hai vị trí trung tâm nằm ở hai bậc khác nhau. Những quy ước quantile khác có thể cho giá trị khác nếu định nghĩa khác được công bố.

**Median overall là 150.000 VNĐ** theo quy tắc median cho số quan sát chẵn. Khi triển khai ở production, nên tính từ bảng opportunity/customer-level thật hoặc bảng tần suất đã đối soát, không đoán bằng trung bình median các nhóm.

## 17. Độ phân tán giữa khách không phải sai số chuẩn của mean

Đổi đơn vị **nghìn VNĐ** để tính thuận tiện. Với mỗi kênh, dùng \(n\) khách, mean \(\bar x\) và sample SD:

\[
s^2=\frac{\sum_u(x_u-\bar x)^2}{n-1},
\qquad SE(\bar x)=\frac{s}{\sqrt n}.
\]

Số học trên các phân phối minh họa:

| Đại lượng trên CM180 (nghìn VNĐ) | Paid Search | Paid Social | Toàn cohort |
| --- | ---: | ---: | ---: |
| **N** | **4.000** | **6.000** | **10.000** |
| **Mean** | **255,00** | **176,00** | **207,60** |
| **Sample SD** | **295,38** | **202,96** | **247,19** |
| **SE mean giả định IID** | **4,67** | **2,62** | **2,47** |
| **95% normal CI mean180 xấp xỉ** | **[245,85;264,15]** | **[170,86;181,14]** | **[202,76;212,44]** |

Ví dụ Search có \(SE\approx4{,}6703\) nghìn VNĐ, nên:

\[
CI^{approx}_{95\%,Search,180}
=255\pm1{,}96(4{,}6703)
\approx\boxed{[245{,}85;\ 264{,}15]}
\ \text{nghìn VNĐ/customer}.
\]

**SD ≈295 nghìn** cho biết khách khác nhau thế nào; **SE ≈4,67 nghìn** nói về độ bất định của **mean dưới giả định lấy mẫu độc lập từ một quần thể ổn định**. Không dùng CI của mean làm khoảng dự báo value cho một customer mới.

Nếu 4.000 và 6.000 users là **toàn bộ finite cohort đang mô tả** và sổ sách COMPLETE, mean 180d của chính cohort là số đã biết, không có sampling error từ việc quan sát toàn bộ cohort. CI ở đây chỉ có ý nghĩa nếu muốn suy ra một **superpopulation/các cohort tương tự** với assumptions đại diện, độc lập và không drift.

Nếu nhiều người cùng household, chiến dịch/market, hoặc activity phụ thuộc mạnh, IID SE có thể thấp sai; cần suy luận đúng clustering/design.

## 18. CI của 180 ngày không tự là CI cho CM-LTV365

Trong ví dụ Search:

\[
\widehat{\mu}_{180}=255.000,\qquad
\widehat{Tail}_{185d}=115.000.
\]

Lấy CI 180d **[245.846;264.154]** rồi cộng 115.000 VNĐ có thể tạo **[360.846;379.154]**. Khoảng đó chỉ có ý nghĩa là **CI giả định tail được biết chính xác bằng một hằng số 115.000** cùng mọi assumption sampling. Trong thực tế, 115.000 là forecast chưa quan sát, có thể lệch rất nhiều.

Tương tự, dải Low–High tail 75.000–150.000 của Search **không phải CI 95%**. Muốn một khoảng probabilistic cho CM-LTV365, cần:

- Mô hình phân phối contribution tương lai của từng cohort/user, có tương quan giữa repeat, order value, churn và margin.
- Uncertainty của tham số, dữ liệu huấn luyện và drift giữa cohort.
- Phương pháp xử lý censoring, refunds và tail zero/negative.
- Kiểm định **coverage/calibration trên out-of-time cohorts đủ 365 ngày**.
- Xem độ không chắc của CAC, cost allocation, discount rate nếu quyết định dựa trên net value.

Một mô hình future tail sai **10.000 VNĐ/customer** đã lớn hơn **+4.000 đệm overall**. Không nên thông báo “lợi nhuận chắc chắn” chỉ vì CI sampling của observed 180d khá hẹp.

## 19. Cửa sổ 180 ngày chưa đủ: vì sao cohort phải trưởng thành?

Nếu ngày 15/07/2026 tính “180d contribution” cho khách mới acquired 01/06/2026:

- Khách mới chỉ hơn 40 ngày theo dõi; không thể ghi cả 180 ngày là **0 sau ngày cuối log**.
- Những khách từng mua lại có cơ hội tạo nhiều CM hơn người mới.
- So cohort có maturity khác nhau mà không điều chỉnh sẽ làm kênh có khách mới hơn nhìn kém.
- Chỉ giữ người đã mua lại đủ 2 lần tạo survivorship bias và thổi mean.

Hai hướng giải:

1. **Matured-cohort analysis:** chỉ lấy khách đã đủ \(H\) ngày và source COMPLETE để đo observed \(H\)-day value.
2. **Censoring-aware forecast:** nếu muốn dùng khách chưa đủ H, dùng mô hình có survival/exposure time và assumptions, tách observed-to-date khỏi forecast.

Trong bài, **mọi 10.000 users đều giả định đã đủ 180d** tại điểm chấm và ledger COMPLETE. Nếu dữ liệu thực có refund đến trễ, cần policy restatement, watermark và trạng thái COMPLETE riêng; missing không được điền thành zero.

## 20. Định nghĩa CAC không được đổi khi so các kênh

Một dashboard có thể hiển thị:

- **Platform-reported CAC:** media spend chia số conversions theo attribution window của nền tảng quảng cáo.
- **Blended acquisition CAC:** tổng chi phí thu hút chia số acquired customers của cùng cohort trên mọi kênh có liên quan.
- **Fully allocated channel CAC:** media, agency/creative, incentive thu hút phân bổ theo từng kênh theo quy tắc.
- **Incremental CAC:** **chi phí tăng thêm / số khách mới thực sự tăng thêm do chính sách**, cần counterfactual.

Chúng **không nhất thiết bằng nhau**. Nếu nền tảng vừa ghi credit một người cho Search vừa ghi credit cho Social, tổng conversions ghi công có thể vượt unique acquired customers; dùng tổng credited conversions để chia chi phí sẽ **làm CAC thấp giả**.

Điều kiện để so sánh đáng tin:

| Kiểm tra | Tại sao cần? |
| --- | --- |
| **Canonical ID và new-customer definition** | Không đếm guest/login hai lần hoặc returners thành new |
| **Attribution rule cố định** | Một người không xuất hiện ở hai channel cohorts nếu yêu cầu phân vùng độc quyền |
| **Chi phí đủ phạm vi** | Không so kênh chỉ media với kênh media+creative+incentive |
| **Kỳ chi phí phù hợp cohort** | Không chia spend tháng 1 cho khách được ghi nhận tháng 4 mà không có chính sách |
| **Cost allocation version** | Chi phí shared không biến mất, hoặc bị phân bổ hai lần |
| **Incentive ledger nhất quán** | Không trừ incentive cả trong CM và CAC |
| **Refund/chargeback policy** | Revenue/CM có thể đổi khi deal bị hoàn |
| **Currency và FX convention** | Không cộng USD/VNĐ mà không quy đổi thống nhất |

Với **cùng một tổng acquisition cost**, số buyers thường không vượt số acquired users, nên CAC **trên mỗi buyer** sẽ lớn hơn hoặc bằng CAC **trên mỗi acquired customer**. Nhưng khi tử số cost, cohort hoặc định nghĩa buyer thay đổi thì không thể so máy móc. Điều cốt lõi là **đúng tử số/mẫu số**, không thuộc lòng một mức CAC chung cho mọi mục tiêu.

## 21. “LTV/CAC lớn hơn 1” là hòa vốn lý thuyết, không phải tiêu chuẩn mọi doanh nghiệp

Trong mô hình contribution danh nghĩa, chưa chiết khấu và chưa trừ fixed costs:

\[
\mathrm{CM\text{-}LTV/CAC}=1
\iff
\mathrm{CM\text{-}LTV}-CAC=0.
\]

Một tỷ lệ **1,013×** chỉ là phần thặng dư mỏng trên CAC được định nghĩa trong bài. Nếu doanh nghiệp có **hurdle rate** nội bộ giả định như CM-LTV/CAC ≥ **1,20×** để chịu rủi ro và overhead, thì **cả Search 1,121× lẫn Social 0,929× và overall 1,013× đều chưa đạt ngưỡng đó**.

Mức **1,20×** ở đây **chỉ để minh họa một quy tắc nội bộ giả định**, không phải benchmark phổ quát hoặc khuyến nghị áp cho mọi doanh nghiệp. Ngưỡng thật phụ thuộc cost of capital, payback, biên lợi nhuận, rủi ro, tăng trưởng, nhu cầu vốn lưu động, product maturity và mục tiêu chiến lược.

Một chiến dịch có LTV/CAC kỳ vọng dương **có thể vẫn làm tăng rủi ro thanh khoản** nếu chi phí acquisition phải trả ngay còn contribution tới rất muộn.

## 22. CAC trả tại t0 nhưng CM đến theo thời gian: payback cần nhìn dòng tiền

Giả định CAC được thanh toán gần ngày acquisition. Observed cumulative CM tại D180:

| Kênh | Cumulative CM per acquired D180 | CAC | **Đã thu hồi CAC bằng CM tới D180?** |
| --- | ---: | ---: | --- |
| **Paid Search** | **255.000** | **330.000** | **Chưa** |
| **Paid Social** | **176.000** | **280.000** | **Chưa** |
| **Overall** | **207.600** | **300.000** | **Chưa** |

Ở cuối D365 **theo base forecast**, Search đạt 370.000 >330.000 nên **có thể** hoàn vốn trong khoảng D180–D365 **nếu cumulative CM thực tăng theo cách được dự báo và không đảo ngược bởi refund/chi phí âm**. Social chỉ đạt 260.000 <280.000, nên **không đạt break-even nominal 365d** trong kịch bản này.

Không tính **payback date chính xác** từ chỉ hai mốc D180 và D365. Cần dòng CM theo ngày/tuần/tháng. Một bảng giả định thêm cho Search:

| Thời điểm | Cumulative CM/user minh họa | Còn thiếu để bù CAC 330k |
| --- | ---: | ---: |
| **D180 observed** | **255.000 VNĐ** | **75.000 VNĐ** |
| **D270 forecast** | **315.000 VNĐ** | **15.000 VNĐ** |
| **D365 forecast** | **370.000 VNĐ** | **Đã vượt 40.000 VNĐ** |

Dưới giả định cumulative CM **không giảm** và forecast đúng, điểm vượt CAC nằm **sau D270 và không muộn hơn D365**. Không thể xác định ngày cụ thể nếu không biết dòng tiền ở khoảng giữa; nếu CM có khoản âm sau booking, tổng tích lũy có thể giảm trở lại.

**Payback period, present value và CM-LTV/CAC là ba chỉ số khác nhau.** Một kênh có LTV/CAC cao nhưng hoàn vốn chậm chưa chắc phù hợp với doanh nghiệp cần tiền mặt trong sáu tháng tới.

## 23. Discounted CM-LTV: đồng tiền tương lai có giá trị hiện tại khác

Nếu dùng effective annual discount rate \(r\), một dòng CM phát sinh sau \(t\) ngày tính từ acquisition có PV:

\[
\mathrm{PV}(CM_t)
=\frac{CM_t}{(1+r)^{t/365}},
\quad r>-1.
\]

CM-LTV danh nghĩa và CM-LTV đã chiết khấu:

\[
\boxed{
CM\text{-}LTV_{H}^{PV}
=\mathbb E\!\left[
\sum_{0\le t<H}
\frac{CM_t}{(1+r)^{t/365}}
\right].
}
\]

Ví dụ **độc lập**, 100.000 VNĐ CM nhận **đúng một năm sau acquisition**, với rate giả định 10%/năm:

\[
\mathrm{PV}=\frac{100.000}{1{,}10}
\approx\boxed{90.909\ \mathrm{VNĐ}}.
\]

Để tính **PV365 của cohort chính**, phải biết **timing tất cả CM flows**, gồm D0–D179 và forecast D180–D364; **không đủ dữ liệu để suy PV chỉ từ tổng 255k/176k và tail 115k/84k**. Không chiết khấu chỉ tail rồi cộng với observed 180d danh nghĩa để tuyên bố tổng đó là PV từ t0.

Nếu CAC trả tại t0, net discounted unit value được tính bằng **PV của CM flows − CAC tại t0** (hoặc PV của mọi khoản CAC theo lịch chi tiêu nếu không trả ngay). Phải nhất quán **nominal cash flows với nominal rate**, real với real, FX và tax assumptions.

## 24. Model future tail: từ xác suất mua lại tới CM dự kiến

Ở mức khái niệm, mỗi tháng/tuần tương lai có thể có:

- **P(active)** hoặc survival/churn probability.
- **Số booking dự kiến** có điều kiện người còn khả năng mua.
- **Doanh thu ròng/booking** và distribution của đơn hàng.
- **Biến phí/booking**, hỗ trợ, hoàn tiền, discount, fraud.
- **Tương quan** giữa activity, order size và contribution margin.

Một biểu thức an toàn là:

\[
\mathbb E[CM_{u,t}\mid X_{u,t0}]
=\mathbb E[
N_{u,t}\times M_{u,t}
-C^{extra}_{u,t}
\mid X_{u,t0}],
\]

trong đó \(N\) là số giao dịch, \(M\) là CM mỗi giao dịch (nếu định nghĩa đó thích hợp) và \(C^{extra}\) là các chi phí biến đổi không đi theo từng giao dịch. **Không mặc định**
\(\mathbb E[NM]=\mathbb E[N]\mathbb E[M]\) **nếu \(N,M\) có tương quan**.

Từ đó, một forecast tail:

\[
\widehat T_{D180:D364}
=\frac{1}{N_{\mathrm{cohort}}}
\sum_{u}
\sum_{t=180}^{364}
\widehat{\mathbb E}[CM_{u,t}\mid\mathcal I_{u,t0+180}],
\]

với thông tin \(\mathcal I\) **thực sự có tại prediction timestamp**. Nếu chỉ cần **cohort-level tail mean**, có thể dùng mô hình tổng hợp; nếu muốn quyết định ở user-level thì cần đánh giá calibration và prediction uncertainty tương ứng.

**Đừng huấn luyện mô hình với dữ liệu D180–D364 của chính customer rồi tuyên bố nó dự báo đúng tại D180.** Đây là target leakage, làm unit economics quá lạc quan.

## 25. Kiểm định mô hình: đừng chỉ báo R² hoặc MAE

Một mô hình CLV dùng cho budget decisions cần:

1. **Prediction timestamp** rõ: t0 acquisition hoặc t0+180 reforecast; feature chỉ trước timestamp.
2. **Matured labels**: D365 đóng đầy đủ, đủ các khách zero/negative.
3. **Out-of-time split**: train các cohort cũ, validation, test các cohort mới; tránh leakage qua user/household.
4. **Mean calibration**: tổng forecast CM so với realized CM theo cohort/kênh.
5. **Error distribution**: signed bias, MAE, RMSE, zero/negative tail.
6. **Subgroup calibration**: Paid Search/Social, acquisition month, market, paid incentive, device/version.
7. **Predictive interval coverage** nếu công bố probabilistic intervals; kiểm tra cả high-value và negative tail.
8. **Model benchmark**: so với historical mean, cohort average hoặc stage-based model đơn giản.
9. **Drift monitor**: changes in mix, CAC, repeat, refunds, margin và data source coverage.
10. **Financial sensitivity**: sai số bao nhiêu VNĐ/customer có thể làm quyết định đổi dấu?

Nếu overall margin chỉ **+4.000 VNĐ/customer**, một lỗi tail-model bias **+10.000 VNĐ/customer** theo chiều overforecast sẽ khiến net value thật có thể chuyển thành **−6.000 VNĐ/customer** trong điều kiện mọi khoản khác giữ nguyên.

Không dùng một model calibration tốt cho **mean** để tuyên bố từng cá nhân sẽ có CM đúng bằng số forecast. Và **ranking khách có LTV cao** không tự là bằng chứng marketing treatment trên họ tạo incremental CM cao.

## 26. Rủi ro thay đổi channel mix: thặng dư tổng có thể biến mất

Trong base scenario, giữ **net unit value Search +40k** và **Social −20k**. Khi tỷ trọng khách theo kênh thay đổi, weighted net thay theo:

\[
\mathrm{NetPerUser}(w)
=w(40.000)+(1-w)(-20.000),
\]

trong đó \(w\) là **tỷ trọng Search trong acquired cohort**.

| Tỷ trọng Search/Social | Mean net unit value base |
| --- | ---: |
| **20% / 80%** | **−8.000 VNĐ/customer** |
| **40% / 60% hiện tại** | **+4.000 VNĐ/customer** |
| **70% / 30%** | **+22.000 VNĐ/customer** |

Đây là phép **mix sensitivity khi giữ nguyên economics mỗi kênh**, không phải forecast phản ứng thực khi chuyển ngân sách. Nếu tăng Search spend nhiều, **marginal CAC có thể cao hơn 330k**, khách mới có thể ít ý định mua hơn, auction prices tăng và channel overlaps thay đổi.

Một số nên trình bày song song: **current average CAC, LTV by cohort, expected net by current mix, sensitivity if mix shifts, and marginal economics**. Đừng lấy số trung bình cohort cũ làm bằng chứng có thể scale vô hạn.

## 27. CAC trung bình từ báo cáo và incremental CAC là hai câu hỏi khác nhau

Giả sử một thử nghiệm ngân sách **hoàn toàn độc lập** với cohort 10.000 người ở trên:

- Doanh nghiệp chi thêm **60.000.000 VNĐ** acquisition cost (tất cả chi phí trong scope).
- Công cụ attribution ghi nhận **300 new acquisitions** được credit cho chiến dịch.
- Một thiết kế causal holdout hợp lệ ước lượng chỉ có **150 acquisitions thật sự tăng thêm** so với không chạy phần ngân sách này.
- Giả sử contribution LTV365 trên **150 khách thực sự tăng thêm** là **370.000 VNĐ/khách**, trước spend mới, và không có các thay đổi khác về contribution.

**Attributed cost per credited customer:**

\[
\frac{60.000.000}{300}
=\boxed{200.000\ \mathrm{VNĐ}}.
\]

**Incremental CAC** theo phản thực:

\[
\boxed{
iCAC=\frac{60.000.000}{150}
=400.000\ \mathrm{VNĐ/incremental\ customer}.
}
\]

Giá trị CM-LTV365 tăng thêm từ **150 incremental customers**:

\[
150\times370.000=\boxed{55.500.000\ \mathrm{VNĐ}}.
\]

Sau ngân sách tăng thêm:

\[
\boxed{
\Delta\mathrm{NetCM}
=55.500.000-60.000.000
=-4.500.000\ \mathrm{VNĐ}.
}
\]

Nếu nhìn attributed CAC 200.000 và CLV 370.000 sẽ dễ kết luận có lãi, nhưng theo **incrementality assumption** của ví dụ, một acquired customer tăng thêm tốn 400.000, **lớn hơn** CM-LTV 370.000.

**Giới hạn rất quan trọng:** Để kết luận net effect của chính sách, phải đo **tất cả thay đổi contribution giữa T/C**, kể cả những khách hàng vốn sẽ mua nhưng bị thay đổi giá, khuyến mãi hoặc hành vi, chứ không chỉ nhân số incremental customers với LTV giả định. Công thức 150×370.000 chỉ hợp lệ **trong mô hình đơn giản đã tuyên bố**: chính sách không tác động value của các khách hàng khác và 150 khách thực sự thêm có CM-LTV như giả định.

## 28. Tại sao so CAC với CLV của “khách đã mua” sẽ gây lạc quan?

Trong cohort 10.000:

- Có **5.000 người với CM180 > 0**, 4.000 bằng 0 và 1.000 âm.
- Tổng contribution của người dương = **2.120 triệu VNĐ**; mean **424.000 VNĐ/trên người CM dương**.
- Tổng cohort sau khi trừ nhóm âm = **2.076 triệu VNĐ**, mean trên acquired users **207.600 VNĐ**.
- CAC average là **300.000 VNĐ trên mỗi acquired user**.

So **424.000** với **300.000** ngầm giả định **mọi người vừa được thu hút đều chắc chắn thuộc nhóm CM dương**, bỏ qua half cohort còn lại và phần chi phí. Đây là **selection on observed outcome**, không phải một ước lượng LTV của acquisition mới.

Một câu hỏi khác vẫn hợp lệ: “Giá trị bình quân của người đã có CM dương là bao nhiêu?” — trả lời 424.000 theo 180d. Nhưng **không** được so nó với CAC trên **toàn bộ acquisitions** để tuyên bố chi phí thu hút hoàn vốn.

Nếu muốn đánh giá **cost per new paying customer**, định nghĩa paying customer từ domain và tính cả chi phí acquisition **phân bổ đúng mẫu số paying customers**. Đó là **một KPI khác**, không thay thế CM-LTV/CAC trên acquired cohort.

## 29. Giá trị cao không đồng nghĩa can thiệp marketing có hiệu ứng cao

Hai vấn đề cần phân biệt:

1. **Predictive CLV:** Khách nào có xu hướng tạo nhiều contribution trong 365 ngày theo hành vi/đặc điểm tại prediction time?
2. **Causal treatment uplift:** Nếu thêm một voucher/email/ad cho khách đó, contribution có **tăng thêm so với nếu không gửi** không?

Một người có predicted CM-LTV cao có thể **mua tự nhiên**, không cần thêm khuyến mãi. Một khách có CM-LTV thấp vì lỗi onboarding có thể hưởng lợi nhiều từ hỗ trợ, nhưng việc gửi ưu đãi bừa bãi có thể tạo negative CM hoặc tăng complaint.

Định nghĩa causal incremental contribution:

\[
\tau_{CM}
=\mathbb E[
CM_{365}(Z=1)-CM_{365}(Z=0)
],
\]

trên người đủ điều kiện được **gán chính sách** tại một t0 rõ. Đây **không** là \(\mathbb E[CM_{365}\mid\mathrm{opened\ offer}]\) trừ \(\mathbb E[CM_{365}\mid\mathrm{not\ opened}]\) vì opened là hậu treatment và có selection.

Để quyết định **thêm ngân sách** cần so incremental contribution với **incremental cost**, không chỉ lấy CLV lịch sử của người dùng có source campaign tag. Nếu dùng A/B, giữ **intention-to-treat** theo assignment, kể cả người không xem hay mở tin, và đo source domain/ledger, không dùng report attribution làm phản thực.

## 30. Thiết kế experiment tăng ngân sách marketing theo unit economics

Một thiết kế đơn giản nếu có thể randomize:

1. Khóa **eligible market/users/geo** trước t0, xác định đơn vị randomization theo mức interference thực tế.
2. Gán chính sách ngân sách/tiếp cận **T** và đối chứng **C**; giữ các điều kiện nền giống nhau.
3. Chốt primary là **net contribution trong horizon đủ theo dõi**, hoặc incremental customer value phù hợp; kèm guardrails như opt-out, refund, fraud.
4. Chốt **incremental spend** = chi phí T−C trên population/horizon tương ứng, gồm cost phục vụ thay đổi.
5. Ghi assignment và source authoritative, không chỉ clicks/delivered.
6. Kiểm tra sample-ratio mismatch, contamination, cross-user/geo spillovers, follow-up maturity và missingness.
7. Ước lượng ITT trên **toàn assigned units**: difference in contribution và uncertainty, có thể cộng lifetime forecast nhưng gắn đúng nhãn và model uncertainty.
8. Phân biệt **incremental acquisition counts** với **incremental CM trên khách hiện có**.
9. Báo kỳ vọng và downside scenarios; không extrapolate lift khi scale không kiểm chứng.

Nếu không randomize user được vì ad auction hoặc branding, cân nhắc **geo lift** với đủ thị trường và inference theo cluster, hoặc phương pháp quan sát có giả định rõ (DiD, matched markets, MMM). Không gọi mọi observational adjusted result là causal certainty.

## 31. Kiểm tra maturity, source completeness và hàng chục lý do số CM sai

| Vấn đề | Ví dụ sai | Hậu quả |
| --- | --- | --- |
| **Acquisition identity** | Guest/login cùng người thành 2 ID | LTV/user và CAC/user lệch |
| **New-customer rule** | Người returning bị tính new | CAC denominator, retention mix sai |
| **Acquisition channel overlap** | Một người credited cho 2 kênh | Tổng paid acquisitions vượt unique |
| **Lookback window** | Cùng attribution campaign đổi 7→30d | CAC channel đổi dù booking thật không đổi |
| **Matured cohort** | 45d customers được báo full 180d | Underestimate CM vì chưa đủ thời gian |
| **Payment/revenue state** | Booking PENDING/failed coi là confirmed | Revenue/CM thổi phồng |
| **Refund/chargeback** | Late refunds không được trừ | CM cao giả |
| **Cost of service** | Payment/support/fraud costs thiếu | Margin lạc quan |
| **Creative/agency allocation** | Shared cost không phân bổ kênh | CAC thấp giả |
| **Incentive double count** | Coupon trừ ở net revenue và CAC | CM/CAC thấp giả |
| **Cost double omission** | Coupon không ở revenue lẫn CAC | CM/CAC cao giả |
| **Event grain** | Join order lines với CRM contacts nhân row | Revenue double count |
| **FX/inflation** | Trộn USD và VNĐ | Chênh CLV−CAC vô nghĩa |
| **As-of mismatch** | LTV backfilled nhưng cost chưa restate | So hai phiên bản khác nhau |
| **Missing feature/outcome** | Không có events bị coi zero spend/value | Bias theo kênh/device |
| **Unrecognized liabilities** | Fraud/returns chưa dự phòng | CM cao giả |
| **Customer support obligations** | Chỉ tính contribution dương, bỏ servicing | Sai lifecycle net value |

Số tiền của cohort đã trưởng thành là số **đã ghi nhận theo contract**, nhưng có thể đổi khi **restatement chính sách**. Cần lưu metric version, cost ledger version, as-of và cutoff. Không dùng sự chính xác của công thức thay thế việc kiểm tra nguồn dữ liệu.

## 32. Missingness: 500 khách bổ sung thiếu CM180 không được gộp vào zero

**Tình huống sensitivity tách biệt:** Giả sử ngoài 10.000 acquired users có đủ ledger ở trên còn **500 eligible acquired users khác bị thiếu outcome 180d** vì một kết nối dữ liệu lỗi. Quần thể mở rộng là **10.500**, không phải 10.000.

Tổng CM180 của 10.000 người đã biết: **2.076 triệu VNĐ**. Nếu CM180 bình quân của 500 người missing là \(m_{\mathrm{missing}}\):

\[
\boxed{
\mu_{180,\ 10.500}
=\frac{2.076.000.000+500m_{\mathrm{missing}}}
{10.500}.
}
\]

| Giả định mean CM180 của 500 missing users | Mean CM180 trên 10.500 acquired users |
| --- | ---: |
| **−50.000 VNĐ** | **195.333 VNĐ** |
| **0 VNĐ** | **197.714 VNĐ** |
| **+300.000 VNĐ** | **212.000 VNĐ** |

Các số này là **độ nhạy theo giả định**, không phải 95% CI hay bounds chắc chắn. 500 người thiếu có thể tập trung ở channel khác, khách refund hoặc device dùng offline nên **missing not at random (MNAR)**.

Chưa có **CAC và forecast tail** của 500 người bị thiếu, nên **không thể** cộng họ vào cùng 10.000 rồi giữ CAC300.000/tail96.400 như cũ để công bố CLV365/CAC trên 10.500. Cần nguồn chi phí, định danh, completeness và modeling của population mở rộng.

## 33. Phần lớn rủi ro nằm ở giả định tail, không phải số chữ số thập phân

Ở toàn cohort gốc:

\[
\widehat{CM\text{-}LTV}_{365}
=207.600+96.400=304.000,
\]

\[
\mathrm{CAC}=300.000,\quad
\mathrm{Net}=+4.000\ \mathrm{VNĐ}.
\]

Nếu forecast tail **cao hơn thực tế 10.000 VNĐ/user**, tức realized tail chỉ đạt 86.400:

\[
207.600+86.400-300.000
=\boxed{-6.000\ \mathrm{VNĐ/user}}.
\]

Ở 10.000 người đó là **−60 triệu VNĐ**, thay vì +40 triệu của base. Chỉ sai một assumption tail rất nhỏ **so với LTV365 304k** đã làm decision sign đổi.

Vì vậy, trong báo cáo:

- Ghi **low/base/high** theo cohort/channel với lý do đặt assumptions.
- Kiểm tra tính hợp lý của **repeat orders, returns, margin, customer mix, cash timing và cost**.
- Nêu rõ **break-even tail** theo channel và overall; nếu forecast sát ngưỡng, đặt ưu tiên cao cho validation.
- Nếu số liệu công bố là **forecast interval**, phải nói phương pháp xác suất và kiểm định coverage; không gọi scenario envelope là 95% CI.
- Nếu dùng CLV/CAC để duyệt ngân sách lớn, phải tính cả **uncertainty khi scale** và cost có thể thay đổi tại margin.

**Cần trả lời “dự báo có thể sai bao nhiêu” trước khi trả lời “sẽ lãi bao nhiêu”.**

## 34. Điều khoản quyết định: có thể tạm dừng scale mà vẫn học được

Một scorecard thực tế nên chia:

| Câu hỏi | Tiêu chí triển khai |
| --- | --- |
| **Đúng đơn vị?** | CM per acquired vs CAC per acquired, không double count |
| **Data hợp lệ?** | Domain state, refunds, costs, identity, source COMPLETE |
| **Dự báo có căn cứ?** | Out-of-time backtest, calibration, drift, uncertainty |
| **Horizon đúng?** | 180d observed vs D180–D364 forecast; cash payback có mốc |
| **Đạt economic hurdle?** | LTV/CAC, net per user, break-even, fixed/overhead risk |
| **Có hành động phù hợp?** | Kênh có đủ scale, creative, audience, consent/cost controls |
| **Có causal evidence?** | Incrementality test nếu đề xuất tăng marketing spend |
| **Có guardrails?** | Refund, opt-out, fraud, unfair exclusion, user trust |
| **Có phương án đảo ngược?** | Budget cap, stop criteria, monthly cohort monitoring |

Với **base overall +4.000 VNĐ/user**, hợp lý khi coi đây là một **giả thuyết kinh tế cần kiểm định**, không phải một margin an toàn. Quyết định thực tế có thể là **giới hạn ngân sách thử nghiệm**, cải thiện chất lượng cost/CM data và đo effect thật của việc tăng spend trước khi rollout.

**Không ép mọi hoạt động phải dừng ngay chỉ vì ratio <1 trong một horizon ngắn.** Có thể có giá trị dài hạn khác nhưng phải đo hoặc dự báo có căn cứ, và tuân thủ rủi ro/liquidity; không được tự gán lifetime tail vô hạn để “cứu” một quyết định lỗ.

## 35. Sơ đồ từ sổ giao dịch tới quyết định ngân sách

~~~mermaid
flowchart TD
    A["Câu hỏi ngân sách và economic estimand"] --> B["Chốt acquired cohort, t0, horizon, currency"]
    B --> C["Canonical user ID và kênh acquisition độc quyền"]
    C --> D["Đối soát CM ledger: refunds và biến phí"]
    C --> E["Đối soát CAC ledger: media, agency, incentive"]
    D --> F["Observed CM theo mọi acquired users 180d"]
    E --> G["CAC theo chính cohort và kênh"]
    F --> H["D180–D364 forecast từ model đã backtest"]
    H --> I["Nominal CM-LTV365 = observed + forecast"]
    I --> J["LTV/CAC, unit net, break-even, mix"]
    G --> J
    J --> K["Sensitivity, discount, payback và guardrails"]
    K --> L{"Có quyết định mở rộng ngân sách?"}
    L -->|"Có"| M["Incrementality/geo experiment và marginal CAC"]
    L -->|"Chưa"| N["Backtest tail, QA cost và cohort monitoring"]
    M --> O["Net incremental contribution + uncertainty"]
    N --> O
    O --> P["Quyết định, owner và rollback plan"]
~~~

Đừng đảo ngược quy trình bằng cách lấy một tỷ lệ LTV/CAC từ báo cáo quảng cáo chưa rõ mẫu số rồi xem đó là **bằng chứng nhân quả** hoặc **giá trị sau thuế**.

## 36. Python — dựng cohort 10.000 acquired users và kiểm tra CM180

Code dùng pandas/NumPy, **không cần dữ liệu ngoài**. Đây là một **bộ dữ liệu tổng hợp để tập số học**, chưa thực thi khi biên soạn bài; không suy rằng các cohort thật sẽ có phân phối tương tự.

~~~python
import numpy as np
import pandas as pd

# Một ID/acquired user; amounts đã là signed CM
# sau variable transaction/service costs, TRƯỚC CAC.
search_values = np.repeat(
    [-50_000, 0, 400_000, 800_000],
    [400, 1600, 1400, 600],
)
social_values = np.repeat(
    [-40_000, 0, 300_000, 600_000],
    [600, 2400, 2400, 600],
)

search = pd.DataFrame({
    "canonical_user_id": [
        f"S-{i:05d}" for i in range(len(search_values))
    ],
    "channel": "Paid Search",
    "cm180_vnd": search_values,
})
social = pd.DataFrame({
    "canonical_user_id": [
        f"M-{i:05d}" for i in range(len(social_values))
    ],
    "channel": "Paid Social",
    "cm180_vnd": social_values,
})
cohort = pd.concat(
    [search, social], ignore_index=True
)

assert len(cohort) == 10_000
assert cohort["canonical_user_id"].is_unique
assert len(search) == 4000
assert len(social) == 6000
assert search["cm180_vnd"].sum() == 1_020_000_000
assert social["cm180_vnd"].sum() == 1_056_000_000
assert cohort["cm180_vnd"].sum() == 2_076_000_000

observed = cohort.groupby("channel").agg(
    n_acquired=("canonical_user_id", "size"),
    total_cm180_vnd=("cm180_vnd", "sum"),
    mean_cm180_vnd=("cm180_vnd", "mean"),
    median_cm180_vnd=("cm180_vnd", "median"),
    sd_cm180_vnd=("cm180_vnd", "std"),
)
assert np.isclose(
    observed.loc["Paid Search", "mean_cm180_vnd"],
    255_000
)
assert np.isclose(
    observed.loc["Paid Social", "mean_cm180_vnd"],
    176_000
)
assert np.isclose(cohort["cm180_vnd"].mean(), 207_600)
assert np.isclose(cohort["cm180_vnd"].median(), 150_000)
assert np.isclose(
    observed.loc["Paid Search", "median_cm180_vnd"],
    200_000
)
assert np.isclose(
    observed.loc["Paid Social", "median_cm180_vnd"],
    150_000
)
assert int((cohort["cm180_vnd"] < 0).sum()) == 1000
assert int((cohort["cm180_vnd"] == 0).sum()) == 4000
assert int((cohort["cm180_vnd"] > 0).sum()) == 5000

positive_cm_mean = cohort.loc[
    cohort["cm180_vnd"] > 0, "cm180_vnd"
].mean()
assert np.isclose(positive_cm_mean, 424_000)

print(observed)
print({
    "all_mean_cm180_vnd": cohort["cm180_vnd"].mean(),
    "all_median_cm180_vnd": cohort["cm180_vnd"].median(),
    "positive_only_mean_vnd": positive_cm_mean,
})
~~~

**Quan trọng:** 424.000 VNĐ ở cuối code là mean của người **đã có outcome CM>0**, không phải expected value của một acquisition mới. Khi phân tích khách mới, mẫu số cần giữ **mọi khách được thu hút**.

## 37. Python — tính CAC đủ phạm vi và CM-LTV365 theo kênh

Tiếp nối **cohort** và **observed** ở mục 36. Các chi phí acquisition được cho bằng **VNĐ trên mỗi acquired customer**; trong production phải đến từ cost ledger và chính sách phân bổ được đối soát.

~~~python
import numpy as np
import pandas as pd

acquisition_cost = pd.DataFrame({
    "channel": ["Paid Search", "Paid Social"],
    "media_per_acquired_vnd": [280_000, 240_000],
    "agency_per_acquired_vnd": [30_000, 25_000],
    "incentive_per_acquired_vnd": [20_000, 15_000],
    "future_tail_cm_per_acquired_vnd": [115_000, 84_000],
}).set_index("channel")

acquisition_cost["cac_per_acquired_vnd"] = (
    acquisition_cost["media_per_acquired_vnd"]
    + acquisition_cost["agency_per_acquired_vnd"]
    + acquisition_cost["incentive_per_acquired_vnd"]
)

economics = observed.join(
    acquisition_cost, validate="one_to_one"
)
assert economics.notna().all().all()
economics["cm_ltv365_nominal_vnd"] = (
    economics["mean_cm180_vnd"]
    + economics["future_tail_cm_per_acquired_vnd"]
)
economics["net_unit365_vnd"] = (
    economics["cm_ltv365_nominal_vnd"]
    - economics["cac_per_acquired_vnd"]
)
economics["ltv_cac_ratio"] = (
    economics["cm_ltv365_nominal_vnd"]
    / economics["cac_per_acquired_vnd"]
)
economics["break_even_tail_vnd"] = (
    economics["cac_per_acquired_vnd"]
    - economics["mean_cm180_vnd"]
)
economics["total_ltv365_vnd"] = (
    economics["n_acquired"]
    * economics["cm_ltv365_nominal_vnd"]
)
economics["total_cac_vnd"] = (
    economics["n_acquired"]
    * economics["cac_per_acquired_vnd"]
)
economics["total_net_vnd"] = (
    economics["total_ltv365_vnd"]
    - economics["total_cac_vnd"]
)

assert np.allclose(
    economics["cm_ltv365_nominal_vnd"],
    [370_000, 260_000],
)
assert np.allclose(
    economics["cac_per_acquired_vnd"],
    [330_000, 280_000],
)
assert np.allclose(
    economics["net_unit365_vnd"],
    [40_000, -20_000],
)
assert np.allclose(
    economics["break_even_tail_vnd"],
    [75_000, 104_000],
)
assert np.allclose(
    economics["total_net_vnd"],
    [160_000_000, -120_000_000],
)

total_ltv = economics["total_ltv365_vnd"].sum()
total_cac = economics["total_cac_vnd"].sum()
overall_ltv_per_user = total_ltv / len(cohort)
overall_cac_per_user = total_cac / len(cohort)
overall_net_per_user = (
    total_ltv - total_cac
) / len(cohort)
overall_ratio = total_ltv / total_cac

assert total_ltv == 3_040_000_000
assert total_cac == 3_000_000_000
assert np.isclose(overall_ltv_per_user, 304_000)
assert np.isclose(overall_cac_per_user, 300_000)
assert np.isclose(overall_net_per_user, 4_000)
assert np.isclose(overall_ratio, 304/300)

print(economics[[
    "n_acquired", "mean_cm180_vnd",
    "future_tail_cm_per_acquired_vnd",
    "cm_ltv365_nominal_vnd", "cac_per_acquired_vnd",
    "net_unit365_vnd", "ltv_cac_ratio",
    "break_even_tail_vnd",
]])
print({
    "overall_ltv_per_acquired": overall_ltv_per_user,
    "overall_cac_per_acquired": overall_cac_per_user,
    "overall_net_per_acquired": overall_net_per_user,
    "overall_ltv_cac": overall_ratio,
})
~~~

**Lưu ý về thứ tự kênh trong code:** Bảng pandas được tạo với Paid Search rồi Paid Social; nếu thứ tự thay đổi khi dùng dữ liệu thật, hãy kiểm tra kết quả bằng **tên kênh** thay vì dựa vào vị trí hàng.

## 38. Python — stress tail và channel mix thay vì chỉ có Base

~~~python
import numpy as np
import pandas as pd

tail_assumptions = {
    "Low": {"Paid Search": 75_000, "Paid Social": 60_000},
    "Base": {"Paid Search": 115_000, "Paid Social": 84_000},
    "High": {"Paid Search": 150_000, "Paid Social": 120_000},
}

rows = []
for scenario, tails in tail_assumptions.items():
    net_total = 0.0
    for channel, row in economics.iterrows():
        assumed_tail = tails[channel]
        net_per_user = (
            row["mean_cm180_vnd"]
            + assumed_tail
            - row["cac_per_acquired_vnd"]
        )
        channel_net = row["n_acquired"] * net_per_user
        net_total += channel_net
        rows.append({
            "scenario": scenario,
            "channel": channel,
            "tail_vnd": assumed_tail,
            "net_per_acquired_vnd": net_per_user,
            "channel_total_net_vnd": channel_net,
        })
    print(scenario, "overall net VND:", net_total)

stress = pd.DataFrame(rows)
totals = stress.groupby("scenario")[
    "channel_total_net_vnd"
].sum()

assert np.isclose(totals["Low"], -264_000_000)
assert np.isclose(totals["Base"], 40_000_000)
assert np.isclose(totals["High"], 396_000_000)

# Mix sensitivity: giữ nguyên per-channel net để minh họa.
search_net_per_user = 40_000
social_net_per_user = -20_000
mix = pd.Series([.20, .40, .70], index=[
    "Search20%", "Search40%", "Search70%"
])
mix_net = (
    mix * search_net_per_user
    + (1-mix) * social_net_per_user
)
assert np.allclose(mix_net, [-8_000, 4_000, 22_000])

print(stress)
print(totals)
print("Mix sensitivity:", mix_net)
~~~

**Đây là scenario analysis**, không phải các xác suất xảy ra Low/Base/High. Mix sensitivity giữ nguyên economics ở từng kênh, trong khi **marginal CAC khi đổi ngân sách thực có thể khác**.

## 39. Python — SE/CI cho observed CM180 và giới hạn của chúng

Đoạn code tiếp nối **cohort** ở mục 36. Nó tính **normal CI xấp xỉ cho mean 180d**, không cho future CM-LTV365. Không chạy code này trong lúc soạn bài.

~~~python
import numpy as np
import pandas as pd

def mean_ci95_iid(values):
    """Illustrative CI for mean under independent sampling."""
    a = np.asarray(values, dtype=float)
    n = a.size
    assert n > 1
    mu = float(a.mean())
    sd = float(a.std(ddof=1))
    se = sd / np.sqrt(n)
    return {
        "n": n,
        "mean_vnd": mu,
        "sd_vnd": sd,
        "se_mean_vnd": se,
        "ci95_lower_vnd": mu - 1.96*se,
        "ci95_upper_vnd": mu + 1.96*se,
    }

by_channel = {
    channel: mean_ci95_iid(g["cm180_vnd"])
    for channel, g in cohort.groupby("channel")
}
overall = mean_ci95_iid(cohort["cm180_vnd"])

search_ci = by_channel["Paid Search"]
social_ci = by_channel["Paid Social"]
assert np.isclose(
    search_ci["sd_vnd"], 295_375.7127844565
)
assert np.isclose(
    social_ci["sd_vnd"], 202_955.3279522139
)
assert np.isclose(
    overall["sd_vnd"], 247_192.9417176864
)
assert np.isclose(
    search_ci["ci95_lower_vnd"], 245_846.21182463
)
assert np.isclose(
    search_ci["ci95_upper_vnd"], 264_153.78817537
)
assert np.isclose(
    social_ci["ci95_lower_vnd"], 170_864.52164614
)
assert np.isclose(
    social_ci["ci95_upper_vnd"], 181_135.47835386
)
assert np.isclose(
    overall["ci95_lower_vnd"], 202_755.01834233
)
assert np.isclose(
    overall["ci95_upper_vnd"], 212_444.98165767
)

print("By channel (CM180 sampling CI):", by_channel)
print("Overall (CM180 sampling CI):", overall)
~~~

Một báo cáo tốt ghi: **“95% approximate CI của mean CM180, conditional on iid superpopulation assumptions”**. Không ghi “95% CM-LTV365 nằm trong khoảng này”, cũng không dùng CI của mean làm interval từng người. Nếu cohort là census đúng 10.000 người, mean CM180 của chính cohort là **số mô tả đã biết** khi ledger COMPLETE.

## 40. SQL — tính CM180 từ ledger cấp khách trước khi ghép CAC

Ví dụ **PostgreSQL-style** giả định các bảng nguồn sau, không yêu cầu chúng tồn tại trong môi trường của người học:

- **acquired_customer_cohort_snapshot**: một dòng trên **cohort_id + canonical_user_id**, có acquisition_channel, acquired_at, matured_180d và cm_source_complete_180d.
- **customer_contribution_ledger**: một dòng trên **ledger_entry_id**, gắn canonical_user_id, occurred_at và **signed_cm_vnd**; đã dedup, có policy refund/service cost rõ, **không bao gồm cost acquisition**.
- **acquisition_cost_ledger**: các khoản media/agency/incentive đã phân bổ theo **cohort_id + channel**, có category, amount_vnd và policy version; đã dedup.
- **channel_tail_forecast_snapshot**: một dòng trên **cohort_id + channel + model_version + prediction_as_of** có **forecast_tail_mean_vnd_per_acquired**; model được chốt ở t0+180, không dùng future labels.

Query minh họa nguyên tắc **tổng hợp từng customer trước, rồi mới cộng theo channel, sau đó mới JOIN costs**. Không JOIN raw transaction ledger trực tiếp với raw cost ledger trên channel vì rất dễ nhân dòng cả hai phía.

~~~sql
WITH cohort AS (
    SELECT
        a.cohort_id,
        a.canonical_user_id AS user_id,
        a.acquisition_channel AS channel,
        a.acquired_at AS t0,
        a.matured_180d,
        a.cm_source_complete_180d
    FROM acquired_customer_cohort_snapshot AS a
    WHERE a.cohort_id = 'synthetic-2026-01-01'
),
per_user_cm AS (
    SELECT
        c.cohort_id,
        c.channel,
        c.user_id,
        c.matured_180d,
        c.cm_source_complete_180d,
        -- Không có dòng ledger => 0 chỉ khi source COMPLETE.
        COALESCE(SUM(l.signed_cm_vnd), 0)
            AS observed_cm180_from_ledger_vnd
    FROM cohort AS c
    LEFT JOIN customer_contribution_ledger AS l
      ON l.canonical_user_id = c.user_id
     AND l.occurred_at >= c.t0
     AND l.occurred_at < c.t0 + INTERVAL '180 days'
    GROUP BY
        c.cohort_id, c.channel, c.user_id,
        c.matured_180d, c.cm_source_complete_180d
),
evaluable AS (
    SELECT
        cohort_id,
        channel,
        user_id,
        CASE
            WHEN matured_180d IS TRUE
             AND cm_source_complete_180d IS TRUE
            THEN observed_cm180_from_ledger_vnd
            ELSE NULL
        END AS cm180_vnd
    FROM per_user_cm
),
by_channel AS (
    SELECT
        cohort_id,
        channel,
        COUNT(*) AS n_acquired,
        COUNT(cm180_vnd) AS n_evaluable,
        COUNT(*) - COUNT(cm180_vnd) AS n_incomplete,
        SUM(cm180_vnd) AS observed_total_cm180_vnd,
        AVG(cm180_vnd) AS observed_mean_cm180_evaluable_vnd
    FROM evaluable
    GROUP BY cohort_id, channel
),
cost_by_channel AS (
    SELECT
        cohort_id,
        acquisition_channel AS channel,
        SUM(allocated_acquisition_cost_vnd)
            AS total_acquisition_cost_vnd
    FROM acquisition_cost_ledger
    WHERE cohort_id = 'synthetic-2026-01-01'
      AND cost_category IN (
          'MEDIA', 'AGENCY_CREATIVE', 'ACQUISITION_INCENTIVE'
      )
    GROUP BY cohort_id, acquisition_channel
),
forecast AS (
    SELECT
        f.cohort_id,
        f.channel,
        f.forecast_tail_mean_vnd_per_acquired
            AS tail_mean_vnd_per_acquired
    FROM channel_tail_forecast_snapshot AS f
    WHERE f.cohort_id = 'synthetic-2026-01-01'
      AND f.model_version = 'cm-tail-frozen-demo-v1'
      AND f.prediction_as_of =
          TIMESTAMPTZ '2026-06-30 00:00:00+07'
)
SELECT
    s.channel,
    s.n_acquired,
    s.n_evaluable,
    s.n_incomplete,
    s.observed_total_cm180_vnd,
    s.observed_mean_cm180_evaluable_vnd,
    c.total_acquisition_cost_vnd,
    f.tail_mean_vnd_per_acquired,
    -- Không công bố unit economics nếu missing source.
    CASE
        WHEN s.n_acquired = s.n_evaluable
         AND c.total_acquisition_cost_vnd IS NOT NULL
         AND f.tail_mean_vnd_per_acquired IS NOT NULL
        THEN c.total_acquisition_cost_vnd::numeric
             / NULLIF(s.n_acquired, 0)
        ELSE NULL
    END AS cac_per_acquired_vnd,
    CASE
        WHEN s.n_acquired = s.n_evaluable
         AND c.total_acquisition_cost_vnd IS NOT NULL
         AND f.tail_mean_vnd_per_acquired IS NOT NULL
        THEN s.observed_mean_cm180_evaluable_vnd
             + f.tail_mean_vnd_per_acquired
        ELSE NULL
    END AS nominal_cm_ltv365_per_acquired_vnd,
    CASE
        WHEN s.n_acquired = s.n_evaluable
         AND c.total_acquisition_cost_vnd IS NOT NULL
         AND f.tail_mean_vnd_per_acquired IS NOT NULL
        THEN s.observed_mean_cm180_evaluable_vnd
             + f.tail_mean_vnd_per_acquired
             - c.total_acquisition_cost_vnd::numeric
               / NULLIF(s.n_acquired, 0)
        ELSE NULL
    END AS net_unit365_vnd
FROM by_channel AS s
LEFT JOIN cost_by_channel AS c
  ON c.cohort_id = s.cohort_id
 AND c.channel = s.channel
LEFT JOIN forecast AS f
  ON f.cohort_id = s.cohort_id
 AND f.channel = s.channel
ORDER BY s.channel;
~~~

### 40.1. Khi nào SQL này chưa đủ để công bố CM-LTV/CAC?

1. **Source completeness của CAC** chưa được kiểm chứng độc lập: có một số chi phí media nhưng thiếu agency thì tổng vẫn khác NULL. Cần **cost category coverage gate** ngoài query hoặc bổ sung nguồn completeness đã đối soát.
2. Nếu bảng forecast có **hơn một dòng cùng cohort/channel/model/as-of**, LEFT JOIN có thể nhân bản by_channel. Cần **uniqueness constraint** trước query.
3. Nếu ledger bị double count vì refund lặp, sai amount/currency, hoặc acquisition incentives nằm ở cả CM và CAC, công thức vẫn chạy nhưng kết quả không đúng.
4. Nếu cohort snapshot không unique canonical ID hoặc user đổi channel theo version, cùng một người có thể vào nhiều nhóm. **Không dùng DISTINCT một cách mù quáng** để che lỗi identity mapping.
5. Nếu source incomplete có quan hệ với channel, mean trên evaluable users là một **complete-case statistic**, không suy được đúng mean của mọi acquired users.
6. Nếu scoring tại D180 nhưng ledger chỉ được backfill ở D195, việc sử dụng data đến D195 có thể là **hậu thông tin của prediction timestamp**, trừ khi định nghĩa rõ analysis retrospective khác.
7. Tail forecast theo channel chỉ là **point estimate**, chưa có uncertainty, model calibration hoặc stress test.

Không cộng các dòng cost acquisition đã phân bổ theo **booking** vào cả ledger CM và cost ledger nữa. Muốn trình bày overall ratio, hãy lấy **SUM tổng expected CM365 / SUM acquisition cost** sau khi xác nhận mọi kênh hoàn chỉnh, không AVG các channel ratios.

## 41. R base — tính độc lập CM-LTV/CAC, scenarios và median

Code R tự chứa, không cần package ngoài; các khoản tiền trong biến **..._k** dùng **nghìn VNĐ** nên tổng muốn đổi ra VNĐ phải nhân 1.000.

~~~r
search_k <- rep(
  c(-50, 0, 400, 800),
  times=c(400, 1600, 1400, 600)
)
social_k <- rep(
  c(-40, 0, 300, 600),
  times=c(600, 2400, 2400, 600)
)
all_k <- c(search_k, social_k)

stopifnot(
  length(search_k) == 4000,
  length(social_k) == 6000,
  length(all_k) == 10000,
  sum(search_k) == 1020000,
  sum(social_k) == 1056000,
  sum(all_k) == 2076000,
  mean(search_k) == 255,
  mean(social_k) == 176,
  isTRUE(all.equal(mean(all_k), 207.6)),
  median(search_k) == 200,
  median(social_k) == 150,
  median(all_k) == 150
)

segments <- data.frame(
  channel=c("Paid Search", "Paid Social"),
  acquired=c(4000,6000),
  observed_cm180_k=c(255,176),
  tail_base_k=c(115,84),
  media_cac_k=c(280,240),
  agency_cac_k=c(30,25),
  incentive_cac_k=c(20,15)
)

segments$cac_k <- with(
  segments,
  media_cac_k + agency_cac_k + incentive_cac_k
)
segments$cm_ltv365_k <- (
  segments$observed_cm180_k + segments$tail_base_k
)
segments$net_per_user_k <- (
  segments$cm_ltv365_k - segments$cac_k
)
segments$ltv_cac <- segments$cm_ltv365_k /
                    segments$cac_k
segments$net_total_k <- (
  segments$acquired * segments$net_per_user_k
)
segments$break_even_tail_k <- (
  segments$cac_k - segments$observed_cm180_k
)

total_ltv_k <- sum(
  segments$acquired * segments$cm_ltv365_k
)
total_cac_k <- sum(
  segments$acquired * segments$cac_k
)
net_total_k <- total_ltv_k - total_cac_k

stopifnot(
  identical(as.numeric(segments$cac_k), c(330,280)),
  identical(as.numeric(segments$cm_ltv365_k), c(370,260)),
  identical(as.numeric(segments$net_per_user_k), c(40,-20)),
  identical(as.numeric(segments$break_even_tail_k), c(75,104)),
  total_ltv_k == 3040000,
  total_cac_k == 3000000,
  net_total_k == 40000,
  isTRUE(all.equal(total_ltv_k/total_cac_k, 304/300))
)

low_tail <- c(75,60)
high_tail <- c(150,120)
scenario_net <- function(tail) {
  sum(segments$acquired * (
    segments$observed_cm180_k + tail - segments$cac_k
  ))
}
stopifnot(
  scenario_net(low_tail) == -264000,
  scenario_net(segments$tail_base_k) == 40000,
  scenario_net(high_tail) == 396000
)

print(segments)
print(list(
  overall_mean_cm180_k=mean(all_k),
  overall_median_cm180_k=median(all_k),
  overall_ltv365_k=total_ltv_k/sum(segments$acquired),
  overall_cac_k=total_cac_k/sum(segments$acquired),
  overall_net_k=net_total_k/sum(segments$acquired),
  overall_ratio=total_ltv_k/total_cac_k,
  scenario_net_total_k=c(
    low=scenario_net(low_tail),
    base=scenario_net(segments$tail_base_k),
    high=scenario_net(high_tail)
  )
))
~~~

Các asserts kiểm tra **số học của kịch bản tổng hợp**. R/Python/SQL không tự xác nhận doanh thu thực, fraud cost, channel attribution hay chất lượng mô hình future tail nếu nguồn và phương pháp không được kiểm định.

## 42. Bài tập thực hành độc lập: CM-LTV365 và CAC của 2.000 khách

Một dịch vụ khác có **2.000 canonical acquired customers** tại cùng t0. Đây là một **bộ dữ liệu giả định hoàn toàn riêng**, không cộng vào cohort 10.000 của ví dụ chính hoặc ví dụ chi ngân sách thêm 60 triệu.

Tất cả 2.000 customers đã đủ 180 ngày, có signed contribution ledger COMPLETE theo contract. **Observed CM180** là tổng contribution thực trong 180 ngày đầu, tính trên mọi acquired users, gồm cả 0 và âm trong dữ liệu gốc. Đề chỉ cung cấp **mean** theo kênh, **không cung cấp phương sai hoặc dữ liệu cá nhân**, nên không thể suy ra một sample CI 95% từ bảng này.

Mô hình future tail D180–D364 được **giả định**, chưa có out-of-time validation trong bài; không chiết khấu dòng tiền. Giá trị theo đơn vị **nghìn VNĐ trên mỗi acquired customer**, trừ khi bảng ghi tổng.

| Chỉ số | **Paid Search (E1)** | **Paid Social (E2)** |
| --- | ---: | ---: |
| **Acquired customers** | **800** | **1.200** |
| **Observed CM180 / acquired** | **220** | **160** |
| **Forecast tail D180–D364 / acquired (Base)** | **100** | **70** |
| **Media CAC / acquired** | **240** | **215** |
| **Agency/creative CAC / acquired** | **25** | **20** |
| **Acquisition incentive CAC / acquired** | **15** | **15** |

Các khoản incentive acquisition ở bảng đã **tách khỏi observed CM ledger và future tail**, nên chỉ ghi trong CAC, không trừ hai lần. Không có fixed overhead trong phạm vi tính.

Để stress test, dùng giả định tail thay thế:

| Kênh | **Low tail** | **Base tail** | **High tail** |
| --- | ---: | ---: | ---: |
| **E1** | **60** | **100** | **135** |
| **E2** | **50** | **70** | **110** |

**Yêu cầu:**

1. Tính **CAC đầy đủ** trên acquired customer cho E1 và E2; tổng acquisition cost từng kênh.
2. Tính **nominal CM-LTV365** từng kênh theo Base, **CM-LTV/CAC**, **net per acquired** và **net tổng từng kênh**.
3. Tính **tổng observed CM180**, total forecast tail, total nominal CM-LTV365, total CAC và total net của cohort 2.000.
4. Tính overall **mean CM180, tail, CM-LTV365, CAC, net** trên mỗi acquired; giải thích vì sao không dùng trung bình đơn giản hai kênh.
5. Tính **overall CM-LTV/CAC** bằng tỷ lệ **tổng tiền**, không phải trung bình ratio.
6. Tính **break-even future tail** riêng E1/E2 và overall; so với Base forecast.
7. Tính **total net** trong Low/Base/High; kịch bản nào đổi dấu?
8. Giả sử CAC và observed CM giữ nguyên, nhưng phần tail thực sau này chỉ là **E1 80 nghìn, E2 60 nghìn**. Tính net thực mới và đánh giá mức nhạy.
9. Ở D180 cả hai kênh đã **thu hồi đủ CAC** chưa? Có thể xác định **ngày payback chính xác** từ hai điểm D180/D365 không?
10. Với chỉ mean, N và tail forecast cho sẵn, có thể công bố **95% CI của CM-LTV365** không? Thiếu điều kiện và dữ liệu gì?
11. Một chiến dịch **độc lập** chi thêm **20 triệu VNĐ**, công cụ attribution ghi **100 acquired customers** nhưng thiết kế đối chứng hợp lệ chỉ cho **60 incremental acquisitions**. Tính **credited CAC** và **incremental CAC**. Nếu 60 khách incremental thật có CM-LTV365 giả định **320 nghìn/khách**, không có tác động value trên khách khác và spend là tất cả incremental cost, net incremental của chiến dịch là bao nhiêu?
12. Viết một readout 4–6 câu phân biệt observed/forecast, net unit economics, scenario risk, data quality và bước kiểm chứng trước mở rộng ngân sách.

**Gợi ý:** Mọi tỷ lệ, chi phí và contribution phải cùng **nghìn VNĐ/customer** trước khi nhân số người; khi ra tổng tiền, đổi đơn vị theo \(1.000\ \mathrm{VNĐ} = 1\) nghìn VNĐ.

## 43. Tự đối chiếu bài tập 2.000 acquired customers

### 43.1. CAC đầy đủ theo kênh

\[
CAC_{E1}=240+25+15
=\boxed{280\ \text{nghìn VNĐ/acquired}}.
\]

\[
CAC_{E2}=215+20+15
=\boxed{250\ \text{nghìn VNĐ/acquired}}.
\]

Tổng acquisition cost:

\[
800\times280.000
=\boxed{224.000.000\ \mathrm{VNĐ}},
\]

\[
1.200\times250.000
=\boxed{300.000.000\ \mathrm{VNĐ}}.
\]

### 43.2. CM-LTV365/CAC và net theo kênh

| Chỉ số Base (nghìn VNĐ/acquired, trừ khi ghi tổng) | E1 | E2 |
| --- | ---: | ---: |
| **Observed CM180** | **220** | **160** |
| **Future tail base** | **100** | **70** |
| **Nominal CM-LTV365** | **320** | **230** |
| **CAC** | **280** | **250** |
| **CM-LTV/CAC** | **320/280 ≈ 1,1429×** | **230/250 = 0,9200×** |
| **Net per acquired** | **+40** | **−20** |
| **Tổng net channel** | **+32.000.000 VNĐ** | **−24.000.000 VNĐ** |

E1: \(800(320-280)=\boxed{+32.000}\) **nghìn VNĐ**.

E2: \(1.200(230-250)=\boxed{-24.000}\) **nghìn VNĐ**.

### 43.3. Tổng các phần

**Observed CM180:**

\[
800(220.000)+1.200(160.000)
=176.000.000+192.000.000
=\boxed{368.000.000\ \mathrm{VNĐ}}.
\]

**Future tail Base:**

\[
800(100.000)+1.200(70.000)
=80.000.000+84.000.000
=\boxed{164.000.000\ \mathrm{VNĐ}}.
\]

**Total nominal CM-LTV365:**

\[
\boxed{368.000.000+164.000.000
=532.000.000\ \mathrm{VNĐ}}.
\]

**Total CAC:**

\[
\boxed{224.000.000+300.000.000
=524.000.000\ \mathrm{VNĐ}}.
\]

**Total net after acquisition:**

\[
\boxed{532.000.000-524.000.000
=8.000.000\ \mathrm{VNĐ}}.
\]

### 43.4. Bình quân đúng trên 2.000 acquired customers

| Giá trị | Phép chia | Mean / acquired |
| --- | --- | ---: |
| **Observed CM180** | 368m/2.000 | **184.000 VNĐ** |
| **Forecast tail** | 164m/2.000 | **82.000 VNĐ** |
| **Nominal CM-LTV365** | 532m/2.000 | **266.000 VNĐ** |
| **CAC** | 524m/2.000 | **262.000 VNĐ** |
| **Net CM-LTV365−CAC** | 8m/2.000 | **+4.000 VNĐ** |

Không lấy \((320+230)/2=275\) nghìn rồi gọi overall LTV khi E1 có 800 người còn E2 có 1.200. Overall LTV = **266 nghìn**, không phải 275.

### 43.5. Overall ratio theo tổng tiền

\[
\boxed{
\mathrm{Overall\ CM\text{-}LTV/CAC}
=532/524
\approx1{,}01527\times.
}
\]

Net/CAC tương ứng:

\[
8/524\approx\boxed{1{,}53\%}.
\]

**Ratio 1,015× không phải 101,5% lợi nhuận**: đó là **CM-LTV / acquisition cost**, với thặng dư tương đối chỉ khoảng 1,53% của CAC trước các chi phí ngoài phạm vi.

### 43.6. Điểm hòa vốn của tail

\[
Tail_{BE,E1}=280-220
=\boxed{60\ \text{nghìn VNĐ}}.
\]

\[
Tail_{BE,E2}=250-160
=\boxed{90\ \text{nghìn VNĐ}}.
\]

Overall:

\[
Tail_{BE,overall}=262-184
=\boxed{78\ \text{nghìn VNĐ/acquired}}.
\]

Base E1 forecast 100k vượt BE60k **40k**. Base E2 forecast70k thấp hơn BE90k **20k**. Overall Base tail82k vượt BE78k **4k** — đệm mỏng.

### 43.7. Low/Base/High

| Scenario | E1 net tổng | E2 net tổng | **Net cả 2.000 acquired** |
| --- | ---: | ---: | ---: |
| **Low** | **0 VNĐ** | **−48.000.000 VNĐ** | **−48.000.000 VNĐ** |
| **Base** | **+32.000.000 VNĐ** | **−24.000.000 VNĐ** | **+8.000.000 VNĐ** |
| **High** | **+60.000.000 VNĐ** | **+24.000.000 VNĐ** | **+84.000.000 VNĐ** |

Low E1: \(800(220+60-280)=0\) nghìn.

Low E2: \(1.200(160+50-250)=-48.000\) nghìn.

High E1: \(800(220+135-280)=+60.000\) nghìn.

High E2: \(1.200(160+110-250)=+24.000\) nghìn.

Kết luận **đổi dấu giữa Low và Base**, nên cần xác thực mô hình tail trước khi coi net base dương là chắc chắn.

### 43.8. Actual tail thấp hơn Base

Nếu tail thật E1=80k, E2=60k:

\[
Net_{E1}=800(220+80-280)
=800(20)=\boxed{+16.000\ \text{nghìn VNĐ}}.
\]

\[
Net_{E2}=1.200(160+60-250)
=1.200(-30)=\boxed{-36.000\ \text{nghìn VNĐ}}.
\]

\[
\boxed{Net_{\mathrm{overall}}
=16.000.000-36.000.000
=-20.000.000\ \mathrm{VNĐ}}.
\]

Chỉ đổi giả định tail đã khiến net từ **+8 triệu Base** sang **−20 triệu**, dù acquired N, CAC và observed CM180 giữ nguyên.

### 43.9. Payback

Ở D180:

- E1 đã quan sát 220k CM, thấp hơn CAC280k.
- E2 đã quan sát 160k CM, thấp hơn CAC250k.

**Cả hai chưa thu hồi CAC tại D180**. Theo forecast Base D365, E1 đạt320k >280k nên có thể vượt trong khoảng D180–D365 nếu dòng CM thực theo đúng kịch bản và tính lũy kế không đảo ngược; E2 đạt230k <250k nên **chưa đạt break-even danh nghĩa trong 365d**.

Không có dòng contribution theo thời gian đủ chi tiết để xác định chính xác ngày payback. Hai mốc tổng không cho một ngày cụ thể.

### 43.10. Chưa có CI cho CLV365

Đề chỉ cho **N, mean observed CM180, tail scenarios và CAC**, không cho distribution/variance của CM từng customer, covariance, uncertainty của tail parameters hoặc dữ liệu validation. Vì thế **không thể tự công bố 95% CI cho CM-LTV365**.

Ngay cả khi có CI mean CM180, đó cũng **không tự bao gồm** tail forecast uncertainty, missingness, CAC allocation và drift. Low/Base/High là **độ nhạy tham số**, không phải 95% probabilistic interval.

### 43.11. Credited CAC và incremental CAC độc lập

Chi phí bổ sung **20 triệu VNĐ**, attributed acquired=100:

\[
CAC_{\mathrm{credited}}=20.000.000/100
=\boxed{200.000\ \mathrm{VNĐ}}.
\]

Theo causal holdout, acquired tăng thêm chỉ **60**:

\[
\boxed{
iCAC=20.000.000/60
\approx333.333\ \mathrm{VNĐ/incremental\ customer}.
}
\]

Giả sử 60 khách thật sự tăng thêm có CM-LTV365 320.000, không có tác động tới CM khách khác:

\[
\Delta CM=60\times320.000
=19.200.000\ \mathrm{VNĐ}.
\]

\[
\boxed{
\Delta\mathrm{NetCM}
=19.200.000-20.000.000
=-800.000\ \mathrm{VNĐ}.
}
\]

Đây là một **simplified causal economics scenario** theo các giả định đã nêu; hiệu ứng thực tế có thể gồm changes in existing customers, margin/discount và interactions, nên cần đo total CM trên các nhánh thích hợp.

### 43.12. Readout mẫu

> “Trong cohort giả định 2.000 acquired customers, CM180 đã quan sát bình quân **184.000 VNĐ/người** và CAC đầy đủ theo contract bình quân **262.000 VNĐ/người**. Nếu forecast tail D180–D364 đạt mức Base **82.000 VNĐ/người**, nominal CM-LTV365 là **266.000 VNĐ**, tỷ lệ **CM-LTV/CAC≈1,015×**, net expected contribution sau acquisition chỉ **+4.000 VNĐ/người**. Theo Low tail, tổng net chuyển từ **+8 triệu VNĐ** sang **−48 triệu VNĐ**, nên chưa đủ cơ sở coi biên an toàn. E1 có net per acquired dự báo dương, E2 âm, nhưng việc chuyển thêm ngân sách cần xem marginal CAC, source completeness và thử nghiệm tăng trưởng có đối chứng. Trước quyết định scale, nên kiểm tra refund/cost allocation, backtest tail trên matured cohorts và giám sát payback cùng guardrails.”

## 44. Những sai lầm thường gặp khi so CM-LTV với CAC

| Sai lầm | Tại sao sai? | Cách sửa |
| --- | --- | --- |
| **So GMV với CAC** | GMV không phải doanh thu nền tảng | Chốt revenue recognition và contribution |
| **So revenue LTV với fully loaded CAC** | Bỏ variable cost/refunds | Dùng CM-LTV theo contract |
| **Gọi CM sau CAC là lợi nhuận ròng** | Chưa gồm fixed, overhead, tax, vốn | Ghi đúng “net contribution after CAC” |
| **Lấy buyer-only LTV chia acquisition CAC** | Hai mẫu số khác nhau | CM trên tất cả acquired users |
| **Loại customers CM âm hoặc zero** | Thổi phồng mean LTV | Giữ signed CM và zero users |
| **Dùng CAC media-only cho kênh A, fully-loaded cho B** | So không cùng cost scope | Cost allocation chuẩn và version |
| **Trừ coupon/incentive hai lần** | Bóp méo margin | Khóa cost/revenue contract và đối soát |
| **Bỏ coupon/incentive hoàn toàn** | LTV/CAC cao giả | Quy định nó nằm đúng một nơi |
| **Một người được credit hai nguồn paid** | N acquired bị nhân | Canonical ID và channel exclusivity |
| **Attribution = incremental new customers** | Credit không phải phản thực | Incrementality test và iCAC |
| **Average CAC = marginal CAC** | Scale gây saturation và mix change | Response curve và incremental spend experiments |
| **Cộng order lines sau JOIN nhiều-nhiều** | CM total bị nhân dòng | Aggregate transaction theo user trước |
| **Đếm returning customer thành new** | Cohort và CAC denominator sai | New definition, identity as-of |
| **Observed 180d gọi là lifetime value** | Thiếu tail 185d và beyond | Ghi 180d observed vs 365d forecast |
| **CM future forecast gọi đã thu được** | Sai mức độ bằng chứng | Label forecast, model version và uncertainty |
| **Mean cohort là giá trị chắc chắn từng khách** | Heterogeneity cao | Median, distribution, predictive intervals |
| **CI mean CM180 = CI CM-LTV365** | Không gồm forecast uncertainty | Tách sampling và model/scenario |
| **Low/High scenario là CI95** | Không có probability/coverage | Ghi rõ assumptions, không gán confidence |
| **Cohort chưa trưởng thành có full-horizon zero** | Right censoring | Matured cohort hoặc model phù hợp |
| **Không có events = CM 0** | Có thể missing source | Completeness flags/UNKNOWN |
| **Bỏ refund đến trễ** | CM inflated | Restatement, cutoffs, adjustment policy |
| **Dùng feature tương lai để dự báo tại acquisition** | Target leakage | As-of features và out-of-time test |
| **Dùng model fit/test cùng cohort** | Overfitting, optimistic bias | Temporal holdout và calibration |
| **Trung bình trực tiếp channel LTV/CAC** | Sai trọng số cost | Tổng LTV/tổng CAC |
| **Giả định channel mix không đổi khi tăng ngân sách** | Audience/auction composition đổi | Mix/marginal sensitivity |
| **Dùng nominal LTV trừ discounted CAC** | Không đồng nhất thời gian | Discount mọi cash flow tới cùng mốc |
| **Từ LTV/CAC>1 suy đã thu hồi CAC tại D180** | CM tương lai có thể chưa về | Payback theo dòng tiền |
| **Đánh giá khách chỉ bằng LTV kinh tế** | Có thể làm hại trải nghiệm/quyền lợi | Privacy, fairness và service guardrails |
| **Không xét uncertainty khi thặng dư mỏng** | Dễ scale vào khoản lỗ | Break-even tail và low/base/high |
| **Tối ưu predictive CLV thay vì causal uplift** | Có thể target người tự mua | Randomized holdout/incremental CM |
| **Không tách fixed costs và capital constraints** | Net unit dương không đồng nghĩa khả thi | Kế hoạch dòng tiền và hurdle phù hợp |
| **Ngoại suy 365d thành lifetime vô hạn** | Tail dài không được xác minh | Horizon cố định, multi-cohort backtests |

## 45. Mẫu báo cáo một trang cho cohort 10.000 người

| Trường | Nội dung nên báo trên dữ liệu tổng hợp |
| --- | --- |
| **Câu hỏi** | CM-LTV365 danh nghĩa trên một acquired customer so với CAC đầy đủ có dư địa không? |
| **Population** | **10.000 unique acquired users** t0=01/01/2026; Search4.000/Social6.000 |
| **Source observed** | CM180 đã trưởng thành, signed ledger COMPLETE; tổng **2.076 triệu VNĐ** |
| **Observed CM180 mean** | Search **255k**, Social **176k**, overall **207,6k VNĐ/acquired** |
| **Customer heterogeneity** | Overall median **150k**, 10% negative, 40% zero, 50% positive |
| **Forecast tail** | D180–D364: Search **115k**, Social **84k**, overall **96,4k VNĐ/acquired** |
| **CM-LTV365 nominal** | Search **370k**, Social **260k**, overall **304k VNĐ/acquired** |
| **CAC contract** | Media + agency/creative + acquisition incentive, không trùng CM ledger |
| **CAC** | Search **330k**, Social **280k**, overall **300k VNĐ/acquired** |
| **LTV/CAC** | Search **1,1212×**, Social **0,9286×**, overall **1,0133×** |
| **Net CM-LTV−CAC** | Search **+40k**, Social **−20k**, overall **+4k VNĐ/acquired** |
| **Expected total net** | Search **+160m**, Social **−120m**, overall **+40m VNĐ** |
| **Break-even tail** | Search **75k**, Social **104k**, overall **92,4k VNĐ/acquired** |
| **Scenario total net** | Low **−264m**, Base **+40m**, High **+396m VNĐ** |
| **Observed mean uncertainty** | Overall CM180 normal CI xấp xỉ **202,76k–212,44k** nếu suy superpopulation IID |
| **Còn chưa biết** | Tail forecast error, cost drift, future refunds, payback và marginal CAC |
| **Causal limitation** | Channel tagging và CLV/CAC không chứng minh incremental acquisition value |
| **Đề xuất trước scale** | Audit cost/refund, backtest future tail, test incremental budget, monitor cash/payback |

Một đoạn readout tốt:

> “Trong cohort giả định 10.000 khách mới, CM180 quan sát là **207,6 nghìn VNĐ/customer**. Nếu forecast tail 185 ngày tiếp theo đạt mức Base **96,4 nghìn**, nominal CM-LTV365 là **304 nghìn**, chỉ cao hơn fully allocated CAC bình quân **300 nghìn** khoảng **4 nghìn VNĐ/customer**. Search có thặng dư dự báo **+40 nghìn**, Social **−20 nghìn**; tổng hợp hai kênh chỉ còn **+40 triệu VNĐ**, và kịch bản tail Low làm tổng chuyển thành **−264 triệu VNĐ**. Các số tail là giả định dự báo chưa được xác thực ở bài, không phải CM đã ghi nhận hoặc bằng chứng tăng trưởng nhân quả. Trước khi tăng ngân sách, cần đối soát refund/agency/incentive, kiểm định mô hình trên cohort đủ 365 ngày, đánh giá incremental CAC và đặt giới hạn ngân sách theo rủi ro/payback.”

Đừng viết “Search chắc chắn lời 160 triệu” hoặc “Social chắc chắn lỗ 120 triệu” vì đây là **base scenario**, chưa trừ toàn bộ chi phí ngoài phạm vi và chưa có uncertainty của forecast tail.

## 46. Checklist trước khi duyệt ngân sách bằng CM-LTV/CAC

### Định nghĩa và data grain

- [ ] Chốt **business estimand**: giá trị đóng góp danh nghĩa hoặc PV trong horizon nào.
- [ ] CM được xây từ net revenue và variable cost thực, không phải GMV.
- [ ] Có định nghĩa **acquired/new** theo canonical ID, một người chỉ một dòng cohort.
- [ ] Kênh attribution acquisition có rule và version; cộng unique users không bị nhân.
- [ ] CM-LTV và CAC **cùng tập acquired customers, currency và time basis**.
- [ ] Không thay mẫu số acquired thành buyer/active/converted ở giữa phép tính.
- [ ] Những người CM=0/âm được giữ trong mean cohort.
- [ ] Refund, discounts và incentive được ghi **đúng một nơi**, không thiếu/đếm hai lần.
- [ ] Đã đối soát source ledger, join cardinality, currency/FX và corrections.

### CAC và contribution cost

- [ ] Media, agency/creative, acquisition incentive và acquisition operations có phạm vi rõ.
- [ ] Shared costs có allocation policy được kiểm tra và versioned.
- [ ] Chi phí phục vụ giao dịch được trừ trong CM, không bỏ quên.
- [ ] Fixed costs/overhead được nêu là trong hay ngoài scope, không gọi sai net profit.
- [ ] CAC được tính trên tất cả acquired users thuộc cohort tương ứng.
- [ ] Có kiểm tra cost source COMPLETE, không coi missing cost thành 0.
- [ ] Nếu cần causal iCAC, có kết quả acquired incremental từ thiết kế phù hợp.
- [ ] Không so media-only CAC của một kênh với fully allocated CAC của kênh khác.

### Dữ liệu, dự báo và uncertainty

- [ ] Đã chốt t0, 180d observed và 185d future tail trên cùng relative-time logic.
- [ ] Source CM180 matured, COMPLETE; missing và late refunds có policy.
- [ ] Forecast model dùng feature tại prediction time, không có future leakage.
- [ ] Có train/validation/test theo thời gian và matured labels 365d.
- [ ] Có mean calibration, bias, distribution error và kiểm tra theo channel/cohort.
- [ ] Báo forecast tail riêng observed, Low/Base/High chỉ là scenarios khi chưa có coverage.
- [ ] Nếu công bố interval, ghi rõ loại CI/PI, phương pháp và assumptions.
- [ ] Bắt lỗi khi observed mean CI bị trình bày nhầm thành CLV365 confidence.
- [ ] Có sensitivity với repeat rate, negative value, refund, margin và CAC.
- [ ] Có break-even tail và economic hurdle phù hợp chứ không mặc định 1× là đủ.
- [ ] Không extrapolate forecast beyond validated horizon thành lifetime vô hạn.

### Quyết định và quản trị

- [ ] Báo **CM-LTV/CAC, net per acquired, total net, payback và cash timing** riêng.
- [ ] Overall ratio tính bằng tổng expected LTV / tổng CAC, không AVG các channel ratios.
- [ ] Channel mix và marginal spend/cac thay đổi khi scale đã được xem xét.
- [ ] Không suy high predictive value = high incremental marketing uplift.
- [ ] Nếu quyết định thêm ngân sách, có experiment/causal design hoặc nêu rõ gap.
- [ ] Guardrails gồm refund, complaint, opt-out, privacy, fairness, fraud và chất lượng hỗ trợ.
- [ ] Không gắn nhãn “khách giá trị thấp” để phân biệt phẩm giá con người hoặc từ chối nghĩa vụ dịch vụ.
- [ ] Có chủ sở hữu metric, báo cáo scenario, stop/rollback criteria và thời điểm review.
- [ ] Các phiên bản code, assumptions, cost allocation, ledger và model snapshots được lưu để audit.
- [ ] Kết luận tách **số liệu quan sát**, **ước lượng dự báo**, **độ bất định**, **giới hạn nhân quả** và **đề xuất kiểm chứng**.

## 47. Kết luận: một tỷ lệ duy nhất chưa đủ cho quyết định unit economics

Để so sánh **giá trị vòng đời theo biên đóng góp với chi phí thu hút khách**, cần đi qua đúng chuỗi logic:

\[
\boxed{
\underbrace{\mathrm{ObservedCM}_{180}}_{\text{đã đối soát}}
+
\underbrace{\mathrm{ForecastTail}_{185}}_{\text{giả định + bất định}}
=\mathrm{CM\text{-}LTV}_{365}
}
\]

\[
\boxed{
\mathrm{CM\text{-}LTV}_{365}
-\underbrace{\mathrm{FullyAllocatedCAC}}_{\text{cùng acquired cohort}}
=\mathrm{NetUnitValue}_{365}.
}
\]

Sau đó đặt câu hỏi **liệu net unit value có bền trong scenarios hợp lý, có cash payback đủ sớm, model đã backtest trên cohort trưởng thành và incremental CAC khi mở rộng ngân sách có khác average CAC không**.

**Ghi nhớ:** **CM-LTV/CAC là một chỉ số hiệu quả đơn vị theo định nghĩa, không phải giấy chứng nhận lợi nhuận và cũng không phải bằng chứng nhân quả.** Giữ đúng cohort/mẫu số, không đếm chi phí hai lần, phân biệt 180d observed với 185d forecast, báo độ nhạy và cash timing. **Dùng unit economics để đặt ngưỡng học hỏi và quyết định có kiểm soát, không dùng một tỷ lệ cao để thay thế kiểm định về dữ liệu và tăng trưởng tăng thêm.**
