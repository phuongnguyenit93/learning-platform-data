# Đánh giá tồn kho, thiếu hàng và tác động của thời gian bổ sung

## 1. Một kho còn hàng cuối tháng vẫn có thể để mất nhiều đơn

Một nhóm vận hành báo cáo: “Cuối tháng SKU A còn 50 sản phẩm và SKU B còn 40 sản phẩm; tồn kho không có vấn đề.” Nhưng lịch sử giao dịch và nhận hàng cho thấy **SKU A có 4 ngày chạm mức không sẵn hàng**, SKU B có 2 ngày, tổng cộng **120 đơn vị nhu cầu trong tháng không được phục vụ ngay**. Tại sao tồn cuối vẫn dương? Hàng bổ sung có thể đến **sau khi nhu cầu đã mất**, nên số dư tại ngày cuối không phản ánh lịch sử khả dụng trong cả tháng.

Đồng thời, nhà cung cấp thông báo có thể giảm thời gian bổ sung trung bình từ **5 xuống 3 ngày** cho A và **8 xuống 5 ngày** cho B. Điều đó có thể giúp giảm điểm đặt hàng lại và safety stock, nhưng **không thể** lấy mức giảm số ngày rồi nhân trực tiếp thành số đơn hàng được cứu nếu chưa có mô hình nhu cầu, tồn kho, order policy và phản thực.

Trong chương **Vận hành và hiệu suất**, dịch vụ **DATA_ANALYTICS** chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này giải quyết ba câu hỏi liên quan nhưng **khác nhau**:

1. **Đối soát:** Tồn kho thực sự di chuyển thế nào trong kỳ? Có ngày và SKU-location nào hết hàng?
2. **Mô tả:** Bao nhiêu nhu cầu được đáp ứng, bao nhiêu bị mất hoặc chậm? Thời gian bổ sung có biến động như thế nào?
3. **Quyết định:** Nếu thời gian bổ sung ngắn và ổn định hơn, mức tồn bảo vệ, chi phí tồn kho và rủi ro thiếu hàng có thể thay đổi ra sao **dưới những giả định chính sách cụ thể**?

**Mọi dữ liệu sản phẩm, ngày, chi phí, phân phối nhu cầu và lead time trong bài đều là giả định học tập, không phải dữ liệu thực tế của tổ chức nào.** Các phép tính minh họa đúng trong điều kiện đã nêu; chưa tự chứng minh tác động nhân quả của bất kỳ nhà cung cấp hoặc chính sách nào.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn đúng **grain SKU × location × thời điểm**, phân biệt hàng vật lý, hàng có thể bán, hàng đã đặt và hàng đang về.
2. Đối soát **opening inventory + receipts + returns + transfers − sales − write-offs − transfers out = ending inventory** theo hợp đồng số liệu.
3. Phân biệt **quan sát bán được** với **nhu cầu thật khi thiếu hàng**; nhận diện sales data bị *censored*.
4. Tính **unit fill rate, stockout-day rate, in-stock rate và cost of unserved demand** với mẫu số rõ ràng.
5. Định nghĩa và đo **replenishment lead time** từ mốc đặt PO đến mốc hàng *sellable*, không chỉ đến lúc xe vào cổng.
6. Tính **lead-time demand**, safety stock và reorder point dưới các giả định xác suất đã công bố.
7. So sánh chính sách **lead time cố định** và **lead time biến động**, hiểu vì sao variance của thời gian bổ sung quan trọng.
8. Lượng hóa tác động của **kịch bản rút ngắn lead time** lên reorder point, safety stock và holding cost **với cùng mục tiêu service**.
9. Biết giới hạn của công thức normal approximation, chính sách min/max, điểm đặt hàng theo inventory position và stockout do nhiều nguyên nhân.
10. Tái lập phép tính bằng Python, SQL, R; giải bài độc lập và viết readout có cảnh báo, kiểm tra dữ liệu và đề xuất thử nghiệm.

## 3. Hợp đồng đo lường của tình huống xuyên suốt

| Thuộc tính | Quy định trong ví dụ |
| --- | --- |
| **Phạm vi** | Một kho phục vụ một kênh bán, hai SKU **A** và **B**; không được hoán đổi sản phẩm |
| **Cửa sổ kết quả** | 30 ngày giả định từ **01/09/2026 00:00** đến trước **01/10/2026 00:00** theo Asia/Ho_Chi_Minh |
| **Grain tồn kho** | **SKU × warehouse × event timestamp**, sau đó tổng hợp về SKU-day |
| **Đơn vị** | **Sản phẩm** (units), không phải số lượt đơn hàng; giá tiền bằng VNĐ |
| **Nhu cầu** | **Unconstrained customer demand** trong 30 ngày — trong ví dụ coi là biết được đầy đủ |
| **Bán được** | Đơn vị đã xuất bán hợp lệ và khách được phục vụ, không đếm booking hủy/trùng |
| **Unserved demand** | Đơn vị nhu cầu không bán được do thiếu hàng; coi là **lost sales** trong ví dụ |
| **Backorders** | Không cho phép; mọi nhu cầu chưa phục vụ trong kỳ **không ghi backorder** |
| **Tồn cuối** | Sellable on-hand tại đúng cuối kỳ; không tính hàng đang về |
| **Lịch sử stockout** | Số ngày có ít nhất một khoảng thời gian SKU không thể đáp ứng nhu cầu |
| **Dữ liệu PO** | Lead time đo từ **PO released** tới **stock sellable available**, không phải invoice date |
| **Kế hoạch tồn kho** | Liên tục theo dõi **inventory position**; dùng reorder point và lô đặt hàng cố định |
| **Dự báo planning** | Nhu cầu ngày có mean/SD ổn định và độc lập; lead time ngẫu nhiên độc lập với demand |
| **Mức service cho tính ROP** | **Cycle service level mục tiêu xấp xỉ 95%** theo normal approximation |
| **Bài toán kịch bản** | Giữ demand/cost/order policy như cũ; chỉ đổi mean và SD của lead time |

Trong vận hành thật, cần quyết định thêm: reserved stock, damaged/quarantine, returns, nhiều kho, substitutions, transfer, perishables và policy cho khách chờ hàng. Mọi kết luận phải giữ phạm vi cụ thể, không tự áp số liệu một kho cho toàn hệ thống.

## 4. Ba mức “còn hàng” cần tách

| Khái niệm | Định nghĩa | Không nên dùng thay cho |
| --- | --- | --- |
| **Physical on-hand** | Hàng đang có trong kho theo sổ vật lý | Hàng chắc chắn sẵn bán |
| **Sellable on-hand** | Hàng thực sự có thể dùng để đáp ứng đơn, loại damaged/hold/quarantine, tính reservations theo policy | Hàng đang vận chuyển |
| **On-order** | Hàng đã có PO hợp lệ nhưng chưa nhận thành sellable stock | Hàng đã có sẵn cho khách hôm nay |
| **Backorders** | Cam kết nhu cầu chưa được giao theo policy | Lost sales, nếu khách đã bỏ mua |
| **Inventory position (IP)** | Sellable on-hand + on-order − backorders (và reservations nếu contract yêu cầu) | Tồn kho cuối ngày hoặc doanh số |
| **Available-to-promise (ATP)** | Lượng có thể cam kết tại mốc giao theo reservations, receipts dự kiến và policy | Toàn bộ on-order chưa chắc đúng ngày |

Tại một thời điểm, **on-hand thấp hơn reorder point** chưa chắc cần tạo PO nếu đã có hàng đang về đủ. Ngược lại, on-hand còn nhiều nhưng đã cam kết cho đơn khác thì **khả năng phục vụ yêu cầu mới** có thể thấp.

Khi tính chính sách đặt hàng lại, phải nêu **inventory position đúng grain SKU-location và cùng thời điểm**. Không lấy một số toàn doanh nghiệp để ra quyết định đặt hàng cho một kho.

## 5. Sổ vận động tồn kho: identity phải khớp trước khi tính KPI

Với SKU \(s\) ở một warehouse trong kỳ, quy ước các loại hàng:

\[
\begin{aligned}
I_{end}
={}&I_{begin}+\mathrm{Receipts}_{sellable}
+\mathrm{Returns}_{restocked}+\mathrm{TransfersIn}\\
&-\mathrm{SalesIssued}-\mathrm{WriteOffs}
-\mathrm{TransfersOut}-\mathrm{OtherAuditedAdjustments}.
\end{aligned}
\]

Các giá trị trên là **số lượng đơn vị**, mọi khoản điều chỉnh có phải đi kèm ký hiệu và nguồn. Đừng cộng PO chưa nhận vào \(\mathrm{Receipts}\). Đừng trừ **lost demand** khỏi tồn vật lý vì đó là nhu cầu **không bán được**.

Trong bộ toy, không có returns, transfer, write-off hay shrinkage:

| SKU | Tồn đầu kỳ | Nhận hàng sellable | Bán ra hợp lệ | Tồn cuối kỳ | Kiểm tra |
| --- | ---: | ---: | ---: | ---: | --- |
| **A** | **300** | **260** | **510** | **50** | 300+260−510=50 |
| **B** | **190** | **180** | **330** | **40** | 190+180−330=40 |
| **Tổng** | **490** | **440** | **840** | **90** | 490+440−840=90 |

Như vậy, tồn cuối của cả hai SKU **dương** và sổ lượng **khớp**. Điều này chỉ khẳng định **phép đối soát vật lý theo dữ liệu giả định**, chưa nói nhu cầu đã được phục vụ tốt.

**Mọi lần nhận hàng trong sổ phải có thời điểm chuyển thành sellable.** Một xe đến warehouse lúc 18:00 nhưng kiểm đếm/QA xong hôm sau không được xem là hàng sẵn bán trước lúc hoàn tất QA.

## 6. Nhu cầu, bán được và phần khách không được phục vụ

Giả định mô hình học tập có **ground truth về tổng nhu cầu** nhờ ghi nhận yêu cầu mua ngay cả khi hết hàng:

| SKU | Nhu cầu thật 30 ngày | Bán thành công | Nhu cầu mất do thiếu hàng | Fill rate |
| --- | ---: | ---: | ---: | ---: |
| **A** | **600** | **510** | **90** | **85,00%** |
| **B** | **360** | **330** | **30** | **91,67%** |
| **Tổng** | **960** | **840** | **120** | **87,50%** |

Với mô hình **lost sales/no backorder**:

\[
\mathrm{Demand}_{s}
=\mathrm{Fulfilled}_{s}+\mathrm{Lost}_{s}.
\]

\[
\boxed{
\mathrm{UnitFillRate}
=\frac{\sum_s\mathrm{Fulfilled}_s}
{\sum_s\mathrm{TrueDemand}_s}.
}
\]

Áp dụng:

\[
FR_A=\frac{510}{600}=\boxed{85\%},
\qquad
FR_B=\frac{330}{360}\approx\boxed{91{,}67\%},
\]

\[
\boxed{
FR_{overall}=\frac{510+330}{600+360}
=\frac{840}{960}
=87{,}50\%.
}
\]

**Không** lấy trung bình giản đơn \((85+91{,}67)/2\) làm fill rate tổng: hai SKU có **mẫu số demand khác nhau**. Tổng phải theo **cùng đơn vị sản phẩm**, có thể thay bằng value-weighted nếu câu hỏi về doanh thu, nhưng đó là KPI khác.

## 7. Vì sao sales observed không phải lúc nào cũng là true demand?

Khi hết hàng, hệ thống POS có thể ghi **0 đơn vị bán ra** nhưng khách có thể vẫn muốn mua. Nếu một analyst dùng sales để dự báo demand, số liệu của ngày stockout bị **censor**:

- Bán 0 có thể do **không ai muốn mua** hoặc do **sản phẩm không có sẵn**.
- Bán ít có thể do **nhiều giờ hết hàng** chứ không do nhu cầu giảm.
- Chỉ xem các ngày in-stock làm mẫu có thể gây selection bias nếu supply và demand liên quan.
- Dùng sales làm demand làm reorder point thấp, khiến stockout tiếp diễn: một **vòng phản hồi xấu**.

**Trong toy**, 600 và 360 là demand đã biết từ giả định học tập. **Trong dữ liệu thực**, lost demand thường **không quan sát trực tiếp**. Có thể có signals như add-to-cart thất bại, search intent, unavailable impressions, backorder requests, substitutions, waitlist và phỏng vấn, nhưng mỗi nguồn có **coverage/selection** riêng.

Nếu chỉ có 840 sales, **không được tự khai demand=960** hay fill rate=87,5% ngoài toy; cần mô hình latent demand và validation, hoặc ghi KPI là **fulfilled volume** thay vì giả mạo fill rate.

## 8. Stockout day rate không phải unit fill rate

Giả định operational event log ghi:

| SKU | Ngày quan sát | Số ngày có ít nhất một khoảng stockout | Ngày không có stockout |
| --- | ---: | ---: | ---: |
| **A** | **30** | **4** | **26** |
| **B** | **30** | **2** | **28** |
| **Tổng SKU-days** | **60** | **6** | **54** |

\[
\boxed{
\mathrm{StockoutSKUdayRate}=\frac{6}{60}
=10\%.
}
\]

\[
\boxed{\mathrm{NoStockoutSKUdayRate}=\frac{54}{60}=90\%.}
\]

**Đây không phải** “10% khách bị mất đơn” hoặc “90% unit fill”. Một ngày chạm 0 tồn trong **5 phút** và ngày hết hàng **12 giờ** đều được đếm một stockout SKU-day. **Fill rate 87,5%** đo theo đơn vị nhu cầu, không theo số ngày.

Một thiết kế tốt hơn có thể đo **stockout minutes / selling minutes**, **in-stock rate tại giờ khách truy cập**, hoặc **available-to-promise success**. Luôn ghi denominator và độ phân giải thời gian.

## 9. Tồn cuối dương không xóa lịch sử thiếu hàng

Trong toy:

- A bán 510, lost 90, nhận thêm 260 và cuối kỳ còn 50.
- B bán 330, lost 30, nhận thêm 180 và cuối kỳ còn 40.
- Hàng có thể **về muộn sau một giai đoạn hết hàng**, khiến inventory phục hồi trước ngày chốt.

Ví dụ một chuỗi hợp lý cho A: trước khi nhận hàng, nhu cầu tích lũy là **390**; từ tồn đầu 300, A phục vụ 300 và mất **90**. Sau đó A nhận 260, phục vụ thêm **210** và còn **50**. Tổng:

\[
\mathrm{Demand}=390+210=600,\quad
\mathrm{Sales}=300+210=510,\quad
\mathrm{Lost}=90,\quad
\mathrm{Ending}=260-210=50.
\]

Không cần mọi ngày có nhu cầu đều 20; **20/ngày ở phần dự báo là mean planning**, không phải bắt buộc ngày nào cũng có đúng 20 khách muốn mua. Đừng dùng tồn cuối để suy không có stockout trong ngày/tuần trước đó.

## 10. Chi phí nhu cầu bị mất: chỉ là *potential contribution at risk*

Giả sử nếu mỗi đơn vị lost demand được phục vụ và không phát sinh thay thế/hoàn tiền, **biên đóng góp tăng thêm** giả định là:

| SKU | Lost units | CM/unit nếu được phục vụ | CM cơ hội chưa phục vụ |
| --- | ---: | ---: | ---: |
| **A** | **90** | **40.000 VNĐ** | **3.600.000 VNĐ** |
| **B** | **30** | **30.000 VNĐ** | **900.000 VNĐ** |
| **Tổng** | **120** | — | **4.500.000 VNĐ** |

\[
90(40.000)+30(30.000)=\boxed{4.500.000\ \mathrm{VNĐ}}.
\]

**Đây không phải doanh thu mất đã được kế toán xác nhận**, cũng không là lợi ích nhân quả chắc chắn nếu giảm lead time. Có khách có thể chờ để mua sau, thay bằng SKU khác, hoặc không sẵn lòng trả theo giá giả định. **CM/unit** khác revenue/unit; chi phí giao hàng, thanh toán và phục vụ có thể khác nhau.

Mục đích bảng là **ước lượng quy mô opportunity at risk có điều kiện**, không cộng trực tiếp toàn bộ 4,5 triệu vào lợi ích của bất cứ chương trình nhà cung cấp nào.

## 11. Đo lead time đúng mốc: đặt hàng đến lúc có thể bán

Trong ví dụ, **replenishment lead time \(L\)** là số ngày từ khi **PO được release hợp lệ** đến khi hàng đã **nhận, kiểm đếm, qua QA và chuyển trạng thái sellable** cho cùng SKU-location.

Các mốc dễ nhầm:

1. **PO drafted:** mới tạo nháp, chưa gửi nhà cung cấp.
2. **PO released/acknowledged:** đã tạo cam kết và bắt đầu tính \(L\) theo contract.
3. **Supplier shipped:** hàng rời kho nhà cung cấp.
4. **Arrived at gate:** đến kho nhưng chưa chắc được phép bán.
5. **Received:** đã nhận nhưng có thể đang kiểm đếm.
6. **QA cleared/sellable:** hàng có thể đáp ứng đơn, mốc kết thúc \(L\) trong bài.

Nếu nhà cung cấp cải thiện **shipping transit** hai ngày nhưng **QA queue** tăng ba ngày, thời gian **sellable replenishment** có thể dài hơn. Phải đo end-to-end theo nhu cầu kinh doanh, không chỉ theo SLA vận tải.

Một PO giao nhiều đợt cần quy tắc **partial receipt**: từng receipt line có ngày sellable và số lượng, không ép cả PO vào một lead time chung nếu 20% hàng về trước, 80% về sau. Với stockout risk, **units delivered by promised date** có thể quan trọng hơn trung bình lead time trên PO.

## 12. Mean lead time và biến động của lead time đều quan trọng

Dữ liệu giả định dùng để *thiết kế* chính sách, có thể được ước lượng từ lịch sử PO đủ tin cậy trong thực tế:

| SKU | Daily demand mean \(\mu_d\) | Daily demand SD \(\sigma_d\) | Lead time mean \(\mu_L\) | Lead time SD \(\sigma_L\) |
| --- | ---: | ---: | ---: | ---: |
| **A** | **20 units/day** | **6 units/day** | **5 ngày** | **2 ngày** |
| **B** | **12 units/day** | **4 units/day** | **8 ngày** | **3 ngày** |

Hai bộ tham số **không được suy từ 30 ngày demand aggregate 600 và 360**: tổng demand cho thấy mean 20/12 đơn vị/ngày nhưng **không đủ để xác định SD 6/4 hoặc lead time 5±2, 8±3**. SD và LT ở đây là **assumptions planning độc lập được cung cấp**. Trong dữ liệu thật cần daily time series, PO event journal và uncertainty của ước lượng.

Điểm kinh doanh quan trọng:

- LT trung bình tăng → cần phòng vệ cho **nhiều ngày cầu hơn**.
- LT dao động lớn → rủi ro **cầu tích lũy trong lúc chờ hàng** rộng hơn.
- Giảm mean LT nhưng không giảm variability vẫn có thể không đủ để đạt service target với tồn mỏng.
- Một số “đến hàng cực muộn” có thể quan trọng hơn trung bình, đặc biệt với demand spikes hoặc SLA phân phối heavy-tail.

## 13. Demand during lead time là biến ngẫu nhiên tổng hợp

Nếu \(D_t\) là demand mỗi ngày, \(L\) là số ngày từ PO release đến sellable receipt, thì:

\[
D_L=\sum_{t=1}^{L} D_t.
\]

Trong giả định **daily demand iid**, \(L\) độc lập với daily demand, có moment hữu hạn:

\[
\boxed{
\mathbb E[D_L]=\mu_d\,\mu_L
}
\]

và theo quy tắc phương sai toàn phần:

\[
\boxed{
\mathrm{Var}(D_L)
=\mu_L\sigma_d^2+\mu_d^2\sigma_L^2.
}
\]

Số hạng thứ nhất đến từ **demand variation khi phải chờ**. Số hạng thứ hai đến từ **lead-time variation nhân với demand rate**.

**Đây là công thức mô hình, không phải định luật cho mọi hệ thống.** Nếu \(L\) và demand có quan hệ (ví dụ nhà cung cấp trễ đúng dịp khuyến mãi), daily demand autocorrelation, seasonality, order crossover, capacity constraints hoặc nhiều PO giao phần, variance có thể khác. Với lead time liên tục, cấu trúc ngày cũng cần quy ước tổng cầu trong khoảng thời gian thực.

## 14. Mức service phải đặt tên đúng trước khi chọn z

**Cycle service level (CSL)** trong một mô hình reorder-point lý tưởng là xác suất **không bị thiếu hàng trong một replenishment cycle / demand during protection period** theo assumptions.

**Unit fill rate** là tỷ trọng **đơn vị nhu cầu thực sự đáp ứng ngay** trên tổng số đơn vị được yêu cầu.

Hai chỉ số **không bằng nhau**. Một chu kỳ có thiếu 1 đơn vị đã tính là cycle thất bại, nhưng có thể vẫn phục vụ 99,9% units; một chu kỳ bị thiếu 100 đơn vị cũng là một chu kỳ thất bại. Vì thế:

> **CSL mục tiêu 95% không có nghĩa unit fill rate chắc chắn 95%, không có nghĩa 95% ngày còn hàng, và không có nghĩa nhu cầu mất sẽ giảm 95%.**

Trong tính toán toy, ta dùng \(z=1{,}645\) là mức xấp xỉ percentile 95% một phía của **phân phối chuẩn**, để xây **reorder point**; không gọi đó là bằng chứng hệ thống thật sẽ đạt 95% CSL khi chưa backtest/simulate chính sách.

## 15. Reorder point khi thời gian bổ sung cố định

Với chính sách continuous review, nếu \(L\) được coi cố định tại \(\mu_L\), demand từng ngày độc lập có cùng \(\mu_d\) và \(\sigma_d\), thì:

\[
\sigma_{D_L}=\sigma_d\sqrt{\mu_L},
\]

\[
\boxed{
ROP_{\mathrm{fixed\ L}}
=\mu_d\mu_L+z\sigma_d\sqrt{\mu_L}.
}
\]

**A**, nếu *sai lầm* coi \(L=5\) ngày không đổi:

\[
\mathbb E[D_L]=20(5)=100,\quad
\sigma_{D_L}=6\sqrt5\approx13{,}416.
\]

\[
SS_A^{fixed}
=\lceil1{,}645(13{,}416)\rceil
=\boxed{23\ \text{units}},
\qquad
ROP_A^{fixed}=100+23=\boxed{123}.
\]

**B**, nếu \(L=8\) ngày không đổi:

\[
\mathbb E[D_L]=12(8)=96,\quad
\sigma_{D_L}=4\sqrt8\approx11{,}314.
\]

\[
SS_B^{fixed}
=\lceil1{,}645(11{,}314)\rceil
=\boxed{19},
\qquad
ROP_B^{fixed}=96+19=\boxed{115}.
\]

**Không sử dụng 123/115 làm policy cuối** khi dữ liệu lead-time giả định có SD dương 2/3 ngày. Công thức này chỉ để thấy nếu bỏ qua uncertainty của thời gian bổ sung, điểm đặt hàng có thể thấp đáng kể.

## 16. Reorder point khi thời gian bổ sung biến động

Dưới giả định đã công bố ở mục 13:

\[
\boxed{
SS=\left\lceil z
\sqrt{\mu_L\sigma_d^2+\mu_d^2\sigma_L^2}
\right\rceil,
\qquad
ROP=\mu_d\mu_L+SS.
}
\]

\(\lceil\cdot\rceil\) là **làm tròn lên một unit** sau khi tính safety stock vì sản phẩm không chia nhỏ. Quy tắc làm tròn có thể khác với hàng bán theo khối lượng hoặc pallet; phải công bố đơn vị.

### A: 20 ± 6 units/day, lead time 5 ± 2 ngày

\[
\mathbb E[D_L]=20(5)=100.
\]

\[
\mathrm{Var}(D_L)
=5(6^2)+20^2(2^2)
=180+1600
=\boxed{1780}.
\]

\[
\sigma_{D_L}=\sqrt{1780}
\approx42{,}190.
\]

\[
SS_A=\lceil1{,}645\sqrt{1780}\rceil
=\boxed{70},\qquad
ROP_A=100+70=\boxed{170\ \text{units}}.
\]

### B: 12 ± 4 units/day, lead time 8 ± 3 ngày

\[
\mathbb E[D_L]=12(8)=96.
\]

\[
\mathrm{Var}(D_L)
=8(4^2)+12^2(3^2)
=128+1296
=\boxed{1424}.
\]

\[
\sigma_{D_L}=\sqrt{1424}
\approx37{,}736.
\]

\[
SS_B=\lceil1{,}645\sqrt{1424}\rceil
=\boxed{63},\qquad
ROP_B=96+63=\boxed{159\ \text{units}}.
\]

| SKU | Mean demand over L | SD demand over L | Safety stock target | ROP |
| --- | ---: | ---: | ---: | ---: |
| **A** | **100** | **42,190** | **70** | **170** |
| **B** | **96** | **37,736** | **63** | **159** |

Đây là **planning reorder thresholds**, không phải lượng bán/nhận kho trong tháng 9. Chúng dựa trên tham số phân phối giả định và **normal approximation cho demand during lead time**.

## 17. Cái giá của việc giả định lead time luôn bằng trung bình

| SKU | ROP nếu \(L\) cố định | ROP với \(\sigma_L\) > 0 | Chênh |
| --- | ---: | ---: | ---: |
| A | **123** | **170** | **+47 units** |
| B | **115** | **159** | **+44 units** |

Ở A, phần demand variance do demand hàng ngày là **180**, còn phần do lead-time variation là **1.600**, tức phần lớn total variance 1.780 trong toy đến từ **thời gian nhà cung cấp không ổn định**. B tương tự: **128** so **1.296**.

Điều này không có nghĩa phải giữ mọi đơn hàng 170/159 units trên kệ. ROP là **ngưỡng inventory position kích hoạt bổ sung**, không là số hàng vật lý bắt buộc ở thời điểm nào. Mức tồn trung bình còn phụ thuộc lot size, order pipeline, review frequency, seasonality và chính sách xử lý thiếu hàng.

**Không nên trừ trực tiếp ROP khỏi on-hand cuối tháng rồi gọi phần chênh là số lượng cần mua**. Phải xem hàng đang đặt, backorders, reservations và ngày khả dụng dự kiến.

## 18. Inventory position quyết định *khi nào đặt*, không chỉ on-hand

Giả sử tại một mốc ra quyết định **khác ngày cuối kỳ tháng 9**, tình trạng được kiểm tra như sau:

| SKU | Sellable on-hand | On-order chưa nhận | Backorders | Inventory position | ROP |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | **80** | **60** | **0** | **140** | **170** |
| **B** | **95** | **70** | **0** | **165** | **159** |

\[
IP_A=80+60-0=\boxed{140}<170
\quad\Rightarrow\quad
\text{đến ngưỡng cần xét PO cho A}.
\]

\[
IP_B=95+70-0=\boxed{165}\ge159
\quad\Rightarrow\quad
\text{chưa kích hoạt PO mới theo rule đơn giản cho B}.
\]

Nếu policy là continuous review fixed-order-quantity, giả định lô đặt **A: 200 units; B: 150 units**, thì tại snapshot này **A đặt 200** và B **chưa đặt**. Lượng 200 **không bằng** \(170-140=30\); 30 chỉ là khoảng thiếu tới ngưỡng, còn fixed lot size được xác định bởi policy/cost khác.

**Tình huống IP trên độc lập với hai số tồn cuối 50/40 trong tháng 9.** Không ghép các snapshot khác ngày để tạo lịch sử đặt hàng không có thật.

## 19. Continuous review và periodic review có vùng bảo vệ khác nhau

Với continuous review, khi kiểm tra gần liên tục và đặt PO ngay khi \(IP\le ROP\), **protection period** thường gắn với lead time.

Với periodic review mỗi \(R\) ngày, đơn đặt hàng chỉ có cơ hội phát ra tại kỳ review, nên protection period có thể là **lead time + review interval**. Một công thức minh họa cho target **order-up-to**:

\[
S\approx\mu_d(\mu_L+R)
+z\sqrt{(\mu_L+R)\sigma_d^2
+\mu_d^2\sigma_L^2}.
\]

**Chỉ dùng** dưới assumptions demand độc lập, lead time độc lập, review cố định và normal approximation tương tự. Nếu review mỗi tuần nhưng vẫn dùng ROP continuous review không điều chỉnh, số lần stockout có thể cao hơn dự kiến.

**Không lấy công thức mục 16 áp cho periodic review rồi tuyên bố đã đạt 95% CSL**. Phải đồng nhất policy thực tế, lịch review, lot size, minimum order quantity (MOQ), truck/pallet và supplier cut-off time.

## 20. Kịch bản cải thiện thời gian bổ sung

Giả sử qua một đề án vận hành có thể thay đổi **phân phối lead time end-to-end** như sau. Giữ nguyên \(\mu_d,\sigma_d,z=1{,}645\), cùng continuous review và các điều kiện mô hình:

| SKU | Lead time hiện tại mean ± SD | Kịch bản mean ± SD | Ý nghĩa giả định |
| --- | --- | --- | --- |
| **A** | **5 ± 2 ngày** | **3 ± 1 ngày** | Nhanh hơn và ít trễ hơn |
| **B** | **8 ± 3 ngày** | **5 ± 1,5 ngày** | Nhanh hơn và giảm tail variation |

Đây là **kịch bản “nếu phân phối thay đổi như vậy”**, không phải kết quả một thử nghiệm nhà cung cấp có đối chứng. Cũng không thể giả định biến động lead time giảm chỉ từ một lời cam kết “giao nhanh hơn trung bình”.

### SKU A sau cải thiện

\[
\mathbb E[D_L]'_A=20(3)=60.
\]

\[
\mathrm{Var}(D_L)'_A
=3(6^2)+20^2(1^2)
=108+400=\boxed{508}.
\]

\[
\sigma'_{D_L,A}=\sqrt{508}\approx22{,}539.
\]

\[
SS'_A=\lceil1{,}645\sqrt{508}\rceil
=\boxed{38},\quad
ROP'_A=60+38=\boxed{98}.
\]

### SKU B sau cải thiện

\[
\mathbb E[D_L]'_B=12(5)=60.
\]

\[
\mathrm{Var}(D_L)'_B
=5(4^2)+12^2(1{,}5^2)
=80+324=\boxed{404}.
\]

\[
\sigma'_{D_L,B}=\sqrt{404}\approx20{,}100.
\]

\[
SS'_B=\lceil1{,}645\sqrt{404}\rceil
=\boxed{34},\quad
ROP'_B=60+34=\boxed{94}.
\]

## 21. So sánh tồn bảo vệ trước và sau cải thiện lead time

| Chỉ số | **A hiện tại** | **A cải thiện** | **B hiện tại** | **B cải thiện** |
| --- | ---: | ---: | ---: | ---: |
| **Mean LT (ngày)** | 5 | 3 | 8 | 5 |
| **SD LT (ngày)** | 2 | 1 | 3 | 1,5 |
| **Mean demand during LT (units)** | 100 | 60 | 96 | 60 |
| **SD demand during LT** | 42,190 | 22,539 | 37,736 | 20,100 |
| **Safety stock (units)** | **70** | **38** | **63** | **34** |
| **ROP (units)** | **170** | **98** | **159** | **94** |

Safety stock giảm:

\[
\boxed{\Delta SS_A=70-38=32\ \text{units}},
\qquad
\boxed{\Delta SS_B=63-34=29\ \text{units}}.
\]

ROP giảm:

\[
\boxed{\Delta ROP_A=170-98=72},
\qquad
\boxed{\Delta ROP_B=159-94=65}.
\]

Ở A, giảm ROP **72** gồm **40 units giảm nhu cầu kỳ vọng trong lúc chờ** và **32 units giảm safety stock**. Ở B, giảm ROP **65** gồm **36 units giảm nhu cầu kỳ vọng** và **29 units giảm safety stock**.

**Không lấy 72+65=137 rồi gọi đó là “giảm tồn kho trung bình chắc chắn 137 units”**. ROP là ngưỡng trigger, trong khi average on-hand chịu ảnh hưởng của lot size, backlog, arrival timing, demand, policy và triển khai thực tế.

## 22. Tác động kinh tế giả định của giảm safety stock

Giả sử:

| SKU | Giá vốn/unit | Holding rate/tháng trên vốn hàng | Holding cost/unit-tháng |
| --- | ---: | ---: | ---: |
| **A** | **150.000 VNĐ** | **2%** | **3.000 VNĐ** |
| **B** | **100.000 VNĐ** | **2%** | **2.000 VNĐ** |

Nếu việc thay đổi chính sách **thật sự làm average safety-stock units giảm đúng 32 và 29**, đồng thời chi phí nắm giữ trên unit vẫn như cũ:

\[
\mathrm{HoldingCostSaving}_A
=32(3.000)=\boxed{96.000\ \mathrm{VNĐ/tháng}}.
\]

\[
\mathrm{HoldingCostSaving}_B
=29(2.000)=\boxed{58.000\ \mathrm{VNĐ/tháng}}.
\]

\[
\boxed{\mathrm{PotentialMonthlyHoldingSaving}
=154.000\ \mathrm{VNĐ/tháng}}.
\]

Khoản **giải phóng giá trị vốn tồn kho** tiềm năng nếu giảm và giữ ít đi 32/29 sản phẩm:

\[
32(150.000)+29(100.000)
=4.800.000+2.900.000
=\boxed{7.700.000\ \mathrm{VNĐ}}.
\]

**7,7 triệu là lượng vốn nằm trong đơn vị hàng ít cần dự trữ hơn theo assumption, không phải lợi nhuận, cash ngay lập tức hoặc doanh thu.** Nếu tồn đã mua chưa thể trả lại, giải phóng vốn có thể xảy ra dần qua bán ra và giảm các PO tiếp theo. Chi phí giảm tồn kho có thể gồm carrying, obsolescence, shrinkage; rate 2% toy không đại diện mọi doanh nghiệp.

Để ước lượng net benefit thật, phải trừ **phí nhà cung cấp giao nhanh, số chuyến hàng, chi phí vận tải, kiểm đếm, tăng workload và rủi ro stockout mới**. Chỉ giữ holding saving 154k và bỏ các khoản còn lại sẽ là partial analysis.

## 23. Mục tiêu 95% CSL không tự chứng minh đã giảm stockout

Reorder point 170/159 trước và 98/94 sau được xây **cùng z=1,645** để duy trì mục tiêu **trong mô hình**.

Điều đó **không** cho phép kết luận:

- Số ngày thiếu hàng sẽ giảm chính xác từ 6 xuống 3.
- Unit fill rate sẽ tăng đúng từ 87,5% lên 95%.
- Nhu cầu mất 120 units sẽ được cứu toàn bộ.
- Các đơn vị safety stock giảm tương ứng 1:1 với actual ending inventory.
- SKU A luôn hết hàng vì lead time, không phải do tính sai demand hay đặt PO quá trễ.

**Tại sao?** Tồn kho thực tế còn phụ thuộc **vị trí đặt hàng, lô MOQ, schedule, forecast error, cung ứng đứt quãng và năng lực xử lý hàng khi đến**. Để kiểm chứng nên chạy **discrete-event simulation/backtest theo order events** rồi thử nghiệm chính sách có kiểm soát.

## 24. Lead time mean giảm nhưng tail vẫn xấu có thể dẫn tới false confidence

Hai nhà cung cấp có cùng mean LT **5 ngày** nhưng distribution khác nhau:

- Nhà cung cấp X: gần như luôn 4–6 ngày.
- Nhà cung cấp Y: đa số 2 ngày nhưng đôi khi trễ 20 ngày.

Mean giống nhau không đảm bảo cùng **stockout risk**. Nếu decision depends on high service level, cần thêm:

- Median và **P90/P95/P99 lead time** theo SKU–supplier–lane.
- **On-time-in-full (OTIF)** trên quantity, không chỉ PO arrived.
- Số lần giao từng phần và khoảng thời gian tới **đủ quantity sellable**.
- Variation theo weekday, mùa, promotion, holiday và cut-off.
- Lead time **order-to-available**, không phải ship-to-arrival.
- Clusters và **heavy tail** thay vì giả định normal nếu history cho thấy distribution lệch mạnh.

Mô hình normal demand-during-lead-time trong bài là **điểm khởi đầu đơn giản**; nếu demand intermittent, LT heavy-tailed hoặc tương quan, dùng **empirical lead-time demand quantile / simulation** có kiểm chứng.

## 25. Làm sao ước lượng đúng lead time từ dữ liệu PO?

Với mỗi **purchase order line**, tối thiểu cần:

| Trường | Ý nghĩa |
| --- | --- |
| **po_line_id** | ID duy nhất của dòng PO; retries không làm mới ID |
| **sku_id, warehouse_id, supplier_id** | Grain và phân khúc |
| **released_at** | Bắt đầu đếm LT khi PO có hiệu lực |
| **promised_at** | SLA ban đầu, không dùng thay actual |
| **received_qty và received_at** | Số lượng và thời điểm kho nhận |
| **qa_cleared_qty và sellable_at** | Số hàng thực tế có thể phục vụ đơn |
| **ordered_qty, canceled_qty** | Phân biệt giao thiếu và PO điều chỉnh |
| **line_status** | Open, partially delivered, completed, canceled |
| **source_version, correction flag** | Audit timestamp và corrections |

**Mẫu chỉ lấy các PO đã hoàn tất** có thể thiên lệch: PO trễ cực dài vẫn đang mở nên **không có complete lead time**, dễ khiến mean được đo quá thấp. Phải coi những PO chưa xong là **right-censored/incomplete** khi đánh giá SLA hoặc dùng mô hình thời gian hoàn thành.

Một cách báo đơn giản:

- **Mean/median time to first sellable unit**.
- **Mean/median time to 90% hoặc 100% ordered sellable units**.
- **P95 time-to-in-full**, với quy tắc PO canceled và unit-level.
- **OTIF share** theo PO lines, theo units và theo promised date.
- **Outstanding orders aging** theo thời gian chưa giao; không bỏ chúng khỏi mẫu.

Nếu một PO 100 units nhận 10 units ngày thứ 2 và 90 units ngày thứ 14, gán toàn PO lead time=2 ngày sẽ phóng đại năng lực bổ sung.

## 26. Backorders, lost sales và substitutions là những cơ chế khác nhau

Trong toy, toàn bộ 120 unserved units được gọi **lost sales**, không tạo hàng nợ. Trong hệ thống khác:

| Trạng thái khi thiếu hàng | Tác động lên dữ liệu | Cách đo |
| --- | --- | --- |
| **Lost sale** | Khách bỏ mua, không có fulfillment sau | Lost demand estimate, contribution at risk |
| **Backorder** | Khách chờ giao; đơn còn mở | On-time fulfillment, backlog aging, service level |
| **Substitution** | Khách lấy SKU khác | Displacement/cannibalization, category-level service |
| **Cancel after backorder** | Ban đầu chờ nhưng sau bỏ | Tách intent, backlog và cancellations |
| **Waitlist** | Có ý định nhưng chưa thành đơn ràng buộc | Conversion of waitlist, selection |
| **Partial fulfillment** | Một đơn có nhiều units được phục vụ một phần | Unit fill vs order-complete fill |

**Không cộng backordered units vào lost units trong cùng KPI** nếu chúng được giao sau. Nhưng cũng không gọi backorder fulfilled late là **fill immediately**. Một tổ chức có thể có **immediate unit fill rate**, **on-time order fill rate** và **ultimate fulfillment rate**, với các mẫu số/time horizons khác nhau.

## 27. Tính stockout cost: không nhân lost units bằng giá bán nếu hỏi lợi nhuận

Với lost sales, **gross revenue at risk** theo list price có thể giúp hiểu doanh thu tiềm năng, nhưng quyết định cân đối tồn thường cần **incremental contribution** sau biến phí.

\[
\mathrm{PotentialLostCM}
=\sum_s\widehat{\mathrm{LostDemand}}_s
\times \mathrm{IncrementalCMPerFulfilledUnit}_s.
\]

Trong ví dụ là **4,5 triệu VNĐ tiềm năng**. Để đo lợi ích của chính sách mới:

\[
\boxed{
\Delta\mathrm{NetCM}
=\mathrm{IncrementalContributionFromRecoveredOrders}
-\mathrm{ExtraHolding}
-\mathrm{Expedite/Transportation}
-\mathrm{ImplementationCost}.
}
\]

Phép tính cần xử lý **substitution, backorder recovery và demand displacement** để không double count. Không coi mọi lost intent đã quan sát là doanh thu chắc chắn, cũng không được khẳng định lead-time reduction **gây ra** recovered orders chỉ từ before/after không có đối chứng.

## 28. Inventory turnover và days of inventory: cần dữ liệu theo thời gian

Các KPI kinh điển:

\[
\mathrm{InventoryTurnover}
=\frac{\mathrm{COGS\ over\ period}}
{\mathrm{AverageInventoryValue\ over\ same\ period}},
\]

\[
\mathrm{DIO}\approx
\frac{\mathrm{AverageInventoryValue}}
{\mathrm{COGS\ per\ day}}.
\]

**Không đủ dữ liệu để tính chính xác average inventory value hoặc DIO** từ chỉ opening 300/190 và closing 50/40 trong ví dụ. Nếu nhận hàng dồn ngày 28, average sẽ khác nhận ngày 10 dù hai snapshot giống nhau.

Muốn tính cần **daily/time-weighted inventory snapshots**, cost policy theo SKU và cost of sales phù hợp. Cũng phải phân biệt **sellable vs total owned inventory**; hàng quarantine có thể chiếm vốn nhưng không giúp immediate service.

## 29. Tồn dư và thiếu hàng có thể cùng xuất hiện

Một dashboard với tổng tồn cao không đảm bảo availability:

- A hết hàng trong 4 ngày dù B còn hàng.
- Size M hết nhưng size XL dư; hai size không thay thế được.
- Cửa hàng 1 thiếu trong khi cửa hàng 2 dư; chuyển kho có lead time riêng.
- Hàng sắp hết hạn nằm trong kho nhưng không được phép giao.

Phân tích cần tối thiểu theo **SKU-location-time**; tổng inventory value chỉ mô tả vốn. Để đo khả năng phục vụ demand, phải nối **availability snapshot tại thời điểm nhu cầu** với **demand event**, không chỉ với tổng hàng cuối ngày.

Nếu tính aggregated service rate cho SKU có giá trị rất khác nhau, nên báo cả **unit-weighted** và **value/contribution-weighted** outcomes. Đừng trộn units của các sản phẩm không cùng unit of measure (cái, kg, lít) mà không chuẩn hóa.

## 30. Data contract cho phân tích kho, nhu cầu và PO

| Nguồn giả định | Grain/khóa | Cột tối thiểu | Cảnh báo |
| --- | --- | --- | --- |
| **Item master** | sku_id + version | UOM, pack size, lifecycle | Cùng mã SKU nhưng đơn vị thùng/cái |
| **Warehouse master** | warehouse_id | timezone, cut-off, sellable policy | Nhầm kho/cửa hàng |
| **Inventory movement journal** | stable movement_id | sku, warehouse, effective_at, type, signed_qty, reference_id | Retry webhooks, backdating |
| **Inventory snapshot** | sku + warehouse + as_of_ts | on_hand sellable, reserved, damaged, source_complete | Dòng rỗng không tự là 0 |
| **Sales fulfilled** | order_line_id, sku, warehouse | fulfilled_qty, issued_at, status | Cancel, returns, split shipment |
| **Demand capture** | demand_event_id + SKU-location-time | requested_qty, fulfilled_qty, lost/backorder/substitute | Lost intent thường không được quan sát |
| **PO lines** | po_line_id | released_at, ordered_qty, supplier, lane | Draft PO không phải released |
| **Receipt and QA events** | receipt_event_id | po_line_id, qty, received_at, sellable_at | Partial receipts và QA delays |
| **Unit economics** | sku + valid_from | incremental contribution, landed cost, holding rate | Nhầm doanh thu với CM |
| **Source completeness** | dataset + sku/location + period | watermark, expected/seen, data quality flags | Missing thường bị hiểu là zero |

Định nghĩa business events **độc lập với biểu diễn kỹ thuật**: nếu hệ thống WMS ghi một lần nhận 50 units bằng 5 messages retries, phải dedup theo stable business ID. Nếu PO giao 20 rồi 30 units vào hai thời điểm, cần **hai receipt events hợp lệ**, không gộp theo PO nếu phân tích SLA thời điểm.

**As-of là bắt buộc**: một audit correction nhập ngày 05/10 cho hàng đã chuyển trạng thái sellable từ 20/09 có thể làm bảng tồn của tháng 9 được restate. Cần phân biệt **historical best-known truth** với **what operational system knew at that time**.

## 31. QA quan trọng trước khi coi sales = fulfilled và lost = demand−sales

1. **Sellable balances không âm** theo policy, hoặc âm hợp lệ chỉ ở lớp accounting adjustments với lý do.
2. Demand capture có **stable dedup ID**; không cộng một yêu cầu mua đã retry nhiều lần thành nhiều customers.
3. Sales issued phản ánh **units thực sự phục vụ**, không đếm pending, canceled, duplicate refunds.
4. **Returns** làm tăng tồn sellable chỉ khi qua kiểm định và restocked, không dùng payment refund để tự cộng hàng.
5. **Missing demand log không là demand zero**, nhất là trong giờ ngừng hiển thị trang sản phẩm.
6. Tách **seller-side stockout** với **distribution/website outage**: một đơn thất bại không nhất thiết do hết hàng.
7. Nếu SKU có **substitutions**, demand của SKU gốc và SKU thay phải được xử lý để không cộng quá số khách.
8. Nếu có **reservations, on-order, backorders**, IP phải trừ/cộng đúng theo policy.
9. Giá trị cost giữ **effective_date**, không áp giá vốn hiện tại cho toàn bộ lịch sử một cách mù quáng.
10. Đảm bảo mọi ngày trong cửa sổ 30 ngày được gắn coverage; không chỉ lấy ngày có bán.

**Nhận xét:** Inventory ledger có thể hoàn hảo mà lost demand estimate vẫn kém tin cậy. Khi điều đó xảy ra, công bố **inventory balance và sales** như dữ liệu quan sát, còn **unserved demand** gắn nhãn modeled/estimated cùng uncertainty.

## 32. SQL — đối soát tồn đầu, nhận, bán và tồn cuối theo SKU

Ví dụ **PostgreSQL-style** cho dữ liệu đã chuẩn hóa. Các bảng giả định:

- **inventory_snapshots**: một dòng trên sku_id × warehouse_id × as_of_utc; sellable_on_hand_qty, source_complete.
- **inventory_movements**: unique event_id, sku_id, warehouse_id, effective_at, movement_type và qty_units là **magnitude dương**; receipts, sales, returns/restock, write-off, transfer được phân loại. Query toy chỉ xét **RECEIPT_SELLABLE** và **SALE_ISSUED** vì không có những movement khác.
- **demand_daily_verified**: một dòng trên sku × warehouse × local_day, demand_units, fulfilled_units, lost_units, source_complete. Để đếm ngày 0 demand phải có dòng dữ liệu 0; nếu không đủ nguồn, chặn fill-rate.

Trước query cần QA **uniqueness**, source completeness cho **cả hai snapshots, toàn bộ movement journal và demand capture**, cùng chính sách UOM. Không có dòng movement chỉ được hiểu là biến động 0 sau khi đã xác nhận journal COMPLETE. Query giữ riêng \(\mathrm{residual}\) để phát hiện sai:

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-09-01 00:00:00+07' AS t0,
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS t1
),
opening AS (
    SELECT
        s.sku_id, s.warehouse_id,
        s.sellable_on_hand_qty AS beginning_qty,
        s.source_complete AS opening_complete
    FROM inventory_snapshots s
    CROSS JOIN params p
    WHERE s.as_of_utc = p.t0
),
closing AS (
    SELECT
        s.sku_id, s.warehouse_id,
        s.sellable_on_hand_qty AS ending_qty,
        s.source_complete AS closing_complete
    FROM inventory_snapshots s
    CROSS JOIN params p
    WHERE s.as_of_utc = p.t1
),
sku_keys AS (
    SELECT sku_id, warehouse_id FROM opening
    UNION
    SELECT sku_id, warehouse_id FROM closing
),
movements AS (
    SELECT
        m.sku_id, m.warehouse_id,
        SUM(CASE WHEN m.movement_type = 'RECEIPT_SELLABLE'
            THEN m.qty_units ELSE 0 END) AS receipts_qty,
        SUM(CASE WHEN m.movement_type = 'SALE_ISSUED'
            THEN m.qty_units ELSE 0 END) AS sold_qty,
        COUNT(*) FILTER (WHERE m.movement_type NOT IN
            ('RECEIPT_SELLABLE','SALE_ISSUED'))
            AS n_unmodeled_events
    FROM inventory_movements m
    CROSS JOIN params p
    WHERE m.effective_at >= p.t0
      AND m.effective_at < p.t1
    GROUP BY m.sku_id, m.warehouse_id
),
demand_agg AS (
    SELECT
        d.sku_id, d.warehouse_id,
        COUNT(*) AS n_daily_rows,
        BOOL_AND(d.source_complete IS TRUE)
            AS all_days_complete,
        SUM(d.demand_units) AS demand_qty,
        SUM(d.fulfilled_units) AS demand_fulfilled_qty,
        SUM(d.lost_units) AS lost_qty
    FROM demand_daily_verified d
    WHERE d.local_day >= DATE '2026-09-01'
      AND d.local_day < DATE '2026-10-01'
    GROUP BY d.sku_id, d.warehouse_id
)
SELECT
    k.sku_id, k.warehouse_id,
    o.beginning_qty, c.ending_qty,
    COALESCE(m.receipts_qty, 0) AS receipts_qty,
    COALESCE(m.sold_qty, 0) AS sold_qty,
    (o.beginning_qty
      + COALESCE(m.receipts_qty, 0)
      - COALESCE(m.sold_qty, 0)
      - c.ending_qty) AS inventory_balance_residual_qty,
    m.n_unmodeled_events,
    d.n_daily_rows,
    d.all_days_complete,
    d.demand_qty, d.demand_fulfilled_qty, d.lost_qty,
    CASE WHEN
        o.opening_complete IS TRUE
        AND c.closing_complete IS TRUE
        AND d.all_days_complete IS TRUE
        AND d.n_daily_rows = 30
        AND COALESCE(m.n_unmodeled_events, 0) = 0
        AND d.demand_qty > 0
    THEN d.demand_fulfilled_qty::numeric
         / NULLIF(d.demand_qty, 0)
    ELSE NULL END AS unit_fill_rate
FROM sku_keys k
LEFT JOIN opening o
  ON o.sku_id = k.sku_id
 AND o.warehouse_id = k.warehouse_id
LEFT JOIN closing c
  ON c.sku_id = k.sku_id
 AND c.warehouse_id = k.warehouse_id
LEFT JOIN movements m
  ON m.sku_id = k.sku_id
 AND m.warehouse_id = k.warehouse_id
LEFT JOIN demand_agg d
  ON d.sku_id = k.sku_id
 AND d.warehouse_id = k.warehouse_id
ORDER BY k.warehouse_id, k.sku_id;
~~~

**Đọc code đúng ngữ nghĩa:**

- Chỉ khi cả opening và closing có **complete snapshots**, residual mới được xét để nghiệm thu; nếu một phía NULL, biểu thức residual NULL, không phải 0.
- Nếu có returns, write-offs, transfers hoặc corrections thì phải **mở rộng đầy đủ mô hình movement**; query cố ý hiển thị **n_unmodeled_events** thay vì giấu chúng.
- **COALESCE(m.receipts_qty, 0)** và **COALESCE(m.sold_qty, 0)** chỉ hợp lệ khi đã kiểm tra **movement source COMPLETE** ở ngoài query; nếu source thiếu, không coi zero/residual=0 là bằng chứng tồn kho đúng.
- Nếu demand source missing, trả fill_rate **NULL**, không suy ra lost=0 từ sales.
- Cần kiểm tra **demand_qty = demand_fulfilled_qty + lost_qty** và **sales ledger = demand_fulfilled** trong toy. Trong thực tế, backorders, multi-day fulfillment, returns hay substitutions có thể khiến hai hệ không khớp theo cùng ngày.
- Với kho có 2 SKU, n_daily_rows=30 per SKU nghĩa là coverage đủ 30 local days; trong production nhiều SKU/location có expected active dates khác nhau, cần calendar table.
- **Một residual=0 chỉ là phép kiểm lượng**, không chứng minh hàng đúng thời điểm khách cần.

## 33. Python — kiểm tra sổ kho, unit fill và stockout-day

Mã **pandas** bên dưới tái tạo toàn bộ bảng tổng hợp giả định và kiểm tra identity. Đây là công cụ thực hành, **không thực thi trong bước viết Knowledge**.

~~~python
import numpy as np
import pandas as pd

inventory = pd.DataFrame([
    # SKU, beginning, receipts, sold, ending,
    # true demand (toy), lost units, stockout days
    ("A", 300, 260, 510, 50, 600, 90, 4),
    ("B", 190, 180, 330, 40, 360, 30, 2),
], columns=[
    "sku", "begin", "receipts", "sold", "end",
    "true_demand", "lost_units", "stockout_days",
]).set_index("sku")

assert inventory.index.is_unique
assert (inventory >= 0).all().all()
inventory["stock_residual"] = (
    inventory["begin"] + inventory["receipts"]
    - inventory["sold"] - inventory["end"]
)
inventory["demand_residual"] = (
    inventory["sold"] + inventory["lost_units"]
    - inventory["true_demand"]
)
assert (inventory["stock_residual"] == 0).all()
assert (inventory["demand_residual"] == 0).all()

inventory["unit_fill"] = (
    inventory["sold"] / inventory["true_demand"]
)
inventory["stockout_day_rate"] = (
    inventory["stockout_days"] / 30
)
assert np.isclose(inventory.loc["A", "unit_fill"], .85)
assert np.isclose(
    inventory.loc["B", "unit_fill"], 330/360
)

total_demand = int(inventory["true_demand"].sum())
total_sold = int(inventory["sold"].sum())
total_lost = int(inventory["lost_units"].sum())
overall_fill = total_sold / total_demand
stockout_sku_days = int(
    inventory["stockout_days"].sum()
)
all_sku_days = len(inventory) * 30
stockout_sku_day_rate = (
    stockout_sku_days / all_sku_days
)
assert (total_demand, total_sold, total_lost) == (
    960, 840, 120
)
assert np.isclose(overall_fill, .875)
assert np.isclose(stockout_sku_day_rate, .10)
assert inventory["end"].sum() == 90

cm_per_unit = pd.Series(
    {"A": 40_000, "B": 30_000}
)
inventory["potential_lost_cm_vnd"] = (
    inventory["lost_units"] * cm_per_unit
)
assert int(inventory["potential_lost_cm_vnd"].sum()) == (
    4_500_000
)
print(inventory)
print({
    "true_demand_units": total_demand,
    "sold_units": total_sold,
    "lost_units": total_lost,
    "unit_fill": overall_fill,
    "stockout_sku_day_rate": stockout_sku_day_rate,
    "potential_lost_contribution_vnd":
        inventory["potential_lost_cm_vnd"].sum(),
})
~~~

**Không lấy 4.500.000 VNĐ output làm observed lost revenue**. Đây là potential contribution under scenario assumptions, không phải Finance recognized revenue hoặc causal effect của rút ngắn LT.

## 34. Python — tính reorder point theo thời gian bổ sung biến động

Dùng **z = 1,645** và các planning assumptions của bài. Code kiểm tra hai trạng thái **hiện tại/cải thiện** và policy fixed-L benchmark. Các phép làm tròn dùng **math.ceil sau khi đã nhân z với SD**.

~~~python
import math
import pandas as pd

Z_CSL95 = 1.645

def reorder_point(
    demand_mean_day,
    demand_sd_day,
    lead_mean_days,
    lead_sd_days,
    z=Z_CSL95,
):
    if not (
        demand_mean_day >= 0 and
        demand_sd_day >= 0 and
        lead_mean_days > 0 and
        lead_sd_days >= 0
    ):
        raise ValueError("Invalid demand/lead parameters")
    mean_lead_demand = (
        demand_mean_day * lead_mean_days
    )
    variance = (
        lead_mean_days * demand_sd_day**2
        + demand_mean_day**2 * lead_sd_days**2
    )
    sd = math.sqrt(variance)
    safety = math.ceil(z * sd)
    return {
        "lead_demand_mean": mean_lead_demand,
        "lead_demand_variance": variance,
        "lead_demand_sd": sd,
        "safety_stock": safety,
        "reorder_point": mean_lead_demand + safety,
    }

assumptions = pd.DataFrame([
    ("A", "current", 20, 6, 5, 2),
    ("B", "current", 12, 4, 8, 3),
    ("A", "improved", 20, 6, 3, 1),
    ("B", "improved", 12, 4, 5, 1.5),
], columns=[
    "sku", "scenario", "mu_d", "sd_d", "mu_l", "sd_l",
])
results = []
for row in assumptions.itertuples(index=False):
    x = reorder_point(
        row.mu_d, row.sd_d, row.mu_l, row.sd_l
    )
    results.append({
        "sku": row.sku,
        "scenario": row.scenario,
        **x,
    })
rop_table = pd.DataFrame(results).set_index([
    "sku", "scenario"
])
assert rop_table.loc[
    ("A", "current"), "lead_demand_variance"
] == 1780
assert rop_table.loc[
    ("B", "current"), "lead_demand_variance"
] == 1424
assert rop_table.loc[
    ("A", "improved"), "lead_demand_variance"
] == 508
assert rop_table.loc[
    ("B", "improved"), "lead_demand_variance"
] == 404
assert rop_table["safety_stock"].to_list() == [
    70, 63, 38, 34
]
assert rop_table["reorder_point"].to_list() == [
    170, 159, 98, 94
]

# So sánh fixed-L chỉ để minh họa thiếu variance LT.
fixed = []
for sku, mu_d, sd_d, mu_l in [
    ("A", 20, 6, 5),
    ("B", 12, 4, 8),
]:
    fixed.append(reorder_point(
        mu_d, sd_d, mu_l, lead_sd_days=0
    )["reorder_point"])
assert fixed == [123, 115]
print(rop_table)
~~~

Đây là **mô hình định lượng planning**, không phải đoạn code đo được CSL thực. Cần dùng daily demand/PO history đã kiểm chứng, cùng policy và empirical backtest nếu muốn áp dụng.

## 35. Python — inventory position và dự toán holding saving

Code độc lập với monthly opening/closing stock: **inventory position ở một thời điểm ra quyết định riêng**, không lấy tồn cuối tháng làm IP tức thời.

~~~python
import pandas as pd

decision = pd.DataFrame([
    # sku, sellable, on_order, backlog,
    # ROP, fixed_order_qty
    ("A", 80, 60, 0, 170, 200),
    ("B", 95, 70, 0, 159, 150),
], columns=[
    "sku", "on_hand", "on_order", "backorders",
    "reorder_point", "fixed_order_qty"
]).set_index("sku")

decision["inventory_position"] = (
    decision["on_hand"]
    + decision["on_order"]
    - decision["backorders"]
)
decision["trigger"] = (
    decision["inventory_position"]
    <= decision["reorder_point"]
)
decision["planned_po_qty"] = (
    decision["trigger"] * decision["fixed_order_qty"]
)
assert decision.loc["A", "inventory_position"] == 140
assert decision.loc["B", "inventory_position"] == 165
assert bool(decision.loc["A", "trigger"]) is True
assert bool(decision.loc["B", "trigger"]) is False
assert decision["planned_po_qty"].to_list() == [
    200, 0
]

stock = pd.DataFrame([
    ("A", 70, 38, 150_000, .02),
    ("B", 63, 34, 100_000, .02),
], columns=[
    "sku", "safety_old", "safety_new",
    "unit_cost_vnd", "monthly_holding_rate",
]).set_index("sku")
stock["safety_units_reduced"] = (
    stock["safety_old"] - stock["safety_new"]
)
stock["potential_monthly_holding_saving_vnd"] = (
    stock["safety_units_reduced"]
    * stock["unit_cost_vnd"]
    * stock["monthly_holding_rate"]
)
stock["potential_stock_capital_released_vnd"] = (
    stock["safety_units_reduced"]
    * stock["unit_cost_vnd"]
)
assert stock["safety_units_reduced"].to_list() == [
    32, 29
]
assert stock[
    "potential_monthly_holding_saving_vnd"
].sum() == 154_000
assert stock[
    "potential_stock_capital_released_vnd"
].sum() == 7_700_000
print(decision)
print(stock)
~~~

**Không sử dụng kết quả saving làm realized profit.** Để giảm average safety stock thực sự cần điều chỉnh policy, vận hành ổn định và theo dõi fill/stockout; holding rate 2% và đơn giá chỉ là assumptions.

## 36. Empirical lead-time demand quantile khi phân phối không chuẩn

Nếu có **nhiều chu kỳ độc lập/PO events đủ maturity**, có thể trực tiếp ước lượng demand tích lũy trong lead time từ một mẫu historical hợp lệ rồi lấy quantile service. Một phương án:

\[
\widehat{ROP}_{empirical}
=Q_{0.95}
\left(
\left\{D_{\mathrm{observed\ lead\ window},i}\right\}_{i=1}^{n}
\right),
\]

với điều kiện đã xây được **unconstrained demand** và lead time đại diện cho chính policy. Nếu dữ liệu thiếu hàng khiến sales censored hoặc chỉ có completed POs, quantile bị bias.

**Không** tự lấy từng historical window chồng lấn làm các quan sát độc lập để tính confidence interval; demand mùa và supplier outages tạo phụ thuộc. Cần train/validation theo thời gian, empirical coverage và stress periods.

Một chính sách đơn giản có thể coi normal approximation là baseline rồi kiểm tra:

- Observed stockout cycles dưới từng chính sách trong lịch sử.
- Phần lớn lỗi ở **lead-time tail** hay **demand spike**.
- Safety stock sensitivity nếu thay \(z\), \(\mu_d\), \(\sigma_d\), \(\mu_L\), \(\sigma_L\).
- Recovery từ partial deliveries, order crossover và expedite.
- Trade-off holding cost vs service at SKU-location.

Nếu sample rất nhỏ, percentile 95% có thể không ổn định; đừng in con số 170/159 như một guarantee.

## 37. R base — kiểm tra độc lập tồn kho, service và reorder point

Code R không cần package ngoài. Các giá trị được cung cấp trực tiếp từ bộ dữ liệu **giả định hai SKU**. Mã chỉ được trình bày để học viên tái lập, **không chạy trong bước viết Knowledge**.

~~~r
stock <- data.frame(
  sku=c("A","B"),
  begin=c(300,190),
  receipts=c(260,180),
  sold=c(510,330),
  end=c(50,40),
  demand=c(600,360),
  lost=c(90,30),
  stockout_days=c(4,2),
  cm_unit_vnd=c(40000,30000)
)

stopifnot(
  all(stock$begin + stock$receipts -
      stock$sold == stock$end),
  all(stock$sold + stock$lost == stock$demand),
  sum(stock$demand) == 960,
  sum(stock$sold) == 840,
  sum(stock$lost) == 120,
  isTRUE(all.equal(
    sum(stock$sold)/sum(stock$demand), .875
  )),
  isTRUE(all.equal(
    sum(stock$stockout_days)/(2*30), .10
  )),
  sum(stock$lost*stock$cm_unit_vnd) == 4500000
)

calc_rop <- function(mu_d, sd_d, mu_l, sd_l,
                     z=1.645) {
  stopifnot(
    mu_d>=0, sd_d>=0, mu_l>0, sd_l>=0
  )
  mean_during_l <- mu_d*mu_l
  var_during_l <- (
    mu_l*sd_d^2 + mu_d^2*sd_l^2
  )
  sigma <- sqrt(var_during_l)
  safety <- ceiling(z*sigma)
  list(
    mean_during_l=mean_during_l,
    variance=var_during_l,
    sd=sigma,
    safety_stock=safety,
    rop=mean_during_l+safety
  )
}

a <- calc_rop(20,6,5,2)
b <- calc_rop(12,4,8,3)
a_new <- calc_rop(20,6,3,1)
b_new <- calc_rop(12,4,5,1.5)

stopifnot(
  a$variance==1780,
  b$variance==1424,
  a_new$variance==508,
  b_new$variance==404,
  a$safety_stock==70,
  b$safety_stock==63,
  a$rop==170,
  b$rop==159,
  a_new$safety_stock==38,
  b_new$safety_stock==34,
  a_new$rop==98,
  b_new$rop==94
)

reduced_safety <- c(
  A=a$safety_stock-a_new$safety_stock,
  B=b$safety_stock-b_new$safety_stock
)
unit_cost_vnd <- c(A=150000,B=100000)
monthly_carry_rate <- .02
potential_holding_saving <- sum(
  reduced_safety * unit_cost_vnd *
    monthly_carry_rate
)
potential_capital_release <- sum(
  reduced_safety * unit_cost_vnd
)
stopifnot(
  identical(unname(reduced_safety), c(32,29)),
  potential_holding_saving==154000,
  potential_capital_release==7700000
)

print(stock)
print(list(
  unit_fill=sum(stock$sold)/sum(stock$demand),
  stockout_sku_day_rate=sum(stock$stockout_days)/60,
  current_rop=c(A=a$rop,B=b$rop),
  improved_rop=c(A=a_new$rop,B=b_new$rop),
  safety_reduction=reduced_safety,
  possible_monthly_holding_saving_vnd=
    potential_holding_saving,
  possible_capital_release_vnd=
    potential_capital_release
))
~~~

R/Python cùng kiểm tra số học trên **một tập assumptions**, không xác nhận một nhà cung cấp ngoài thực tế sẽ đạt phân phối lead time mới, và cũng không suy thay đổi chính sách đã cứu được 120 lost units.

## 38. Phân rã lợi ích: giảm mean lead time khác giảm SD

Không phải lúc nào đề xuất “giao nhanh hơn” cũng làm lead time ổn định hơn. Giữ các tham số demand và z ở toy, tính lại reorder point cho bốn cấu hình:

| SKU | Kịch bản mean LT, SD LT | Expected demand over LT | Safety stock | ROP |
| --- | --- | ---: | ---: | ---: |
| **A** | **Current: 5, 2 ngày** | 100 | 70 | **170** |
| A | **Chỉ mean giảm: 3, 2** | 60 | 68 | **128** |
| A | **Chỉ SD giảm: 5, 1** | 100 | 40 | **140** |
| A | **Cả mean và SD giảm: 3, 1** | 60 | 38 | **98** |
| **B** | **Current: 8, 3 ngày** | 96 | 63 | **159** |
| B | **Chỉ mean giảm: 5, 3** | 60 | 62 | **122** |
| B | **Chỉ SD giảm: 8, 1,5** | 96 | 35 | **131** |
| B | **Cả mean và SD giảm: 5, 1,5** | 60 | 34 | **94** |

Một quan sát quan trọng:

- Ở A, **chỉ mean giảm**: ROP từ 170 xuống 128, nhưng safety stock chỉ giảm **70→68**; phần lớn giảm do **ít ngày demand cần che phủ**.
- Ở A, **chỉ SD giảm**: ROP từ 170 xuống 140, safety stock giảm **70→40** dù mean lead time giữ nguyên.
- Ở B, **chỉ mean giảm**: ROP 159→122; chỉ SD giảm: 159→131; cả hai: 159→94.

Kết luận: **SLA trung bình và SLA ổn định là hai đặc tính**. Nếu nhà cung cấp báo lead time trung bình cải thiện, cần xem **p95, SD, in-full và tỷ lệ giao trễ**, không tự giả định safety stock sẽ giảm như kịch bản có cả hai cải thiện.

## 39. Giá trị kinh tế phải tính theo policy và chi phí thật

Một chính sách tốt có thể thay đổi đồng thời:

| Cơ chế | Có thể giảm chi phí | Có thể tăng chi phí/rủi ro |
| --- | --- | --- |
| **Giao nhanh** | Safety stock, capital tied up, lost sales | Premium freight, supplier fee |
| **Giao ổn định** | Safety buffer, firefighting | Supplier qualification, audits |
| **Đặt hàng thường xuyên** | Cycle stock bình quân, tuổi hàng | Transaction cost, vận tải, MOQ |
| **Đặt lô lớn** | Freight/unit, PO overhead | Cycle stock, obsolescence, expiry |
| **Chuyển kho nhanh** | Stockout cục bộ | Transfer/handling cost, cannibalize kho khác |
| **Dự báo demand tốt hơn** | Forecast error, safety buffer | Model/measurement maintenance, drift |
| **Tăng safety stock** | Lost sales/backorders | Holding, cash, storage, write-offs |

Do đó một **net economic objective** có thể là:

\[
\begin{aligned}
ExpectedNetBenefit ={}&
\mathrm{RecoveredIncrementalContribution}\\
&+\mathrm{AvoidedHolding/Obsolescence}\\
&-\mathrm{ExtraFreight/SupplierFees}\\
&-\mathrm{OperatingImplementationCost}.
\end{aligned}
\]

Với các assumptions toy, **154.000 VNĐ/tháng** là chỉ một **thành phần tiềm năng của vế benefits**, còn **4,5 triệu VNĐ contribution at risk** không được cộng toàn bộ nếu chưa xác định lost units nào thật sự được cứu bởi chính sách.

Nếu supplier đề xuất phí nhanh thêm **300.000 VNĐ/tháng**, nhưng lợi ích saving holding chỉ **154.000** theo giả định, sẽ còn thiếu **146.000 VNĐ** trước khi tính recovered sales, giảm risk, labor và các chi phí khác. Không thể kết luận lời/lỗ toàn bộ nếu chưa ước lượng các thành phần còn lại.

## 40. Khi nào cần forecast nhu cầu theo phân khúc?

Daily mean/SD của A và B có thể thay đổi theo:

- **Ngày trong tuần** và giờ cao điểm.
- **Mùa, lễ, chiến dịch, thời tiết** và biến động giá.
- **SKU mới** thiếu lịch sử (cold start).
- **SKU chậm bán/intermittent** với nhiều ngày demand=0.
- **Store/warehouse region** và thời điểm supplier cut-off.
- **Lost sales censoring**: chỉ ghi sales là demand khi có hàng.
- **Substitution và cross-SKU promotions**.

Với nhu cầu có mùa, nên tính **demand forecast cho đúng lead-time window**, không lấy mean 30 ngày mới nhất nhân số ngày cố định một cách máy móc. Với nhu cầu intermittent hoặc heavy-tail, có thể dùng các mô hình count/quantile, forecast-by-segment và scenario stress.

Không chạy một model phức tạp chỉ vì có Python/R; hãy bắt đầu từ **baseline seasonal naive hoặc moving average** có đo bias, MAE và service outcomes trên **out-of-time periods**. Sau đó đánh giá liệu model có tạo lợi ích hơn baseline trong **chính sách inventory** hay chỉ cải thiện một chỉ số dự báo.

## 41. Backtest chính sách thay vì chỉ backtest lỗi dự báo

Một cách đánh giá thực tế cần **historical replay/simulation**:

1. Đặt **decision timestamp** tại từng ngày/ca; chỉ dùng demand, inventory và PO events có sẵn tại timestamp.
2. Tái tạo sellable on-hand, on-order, backorders, reservations và pipeline outstanding.
3. Sử dụng chính sách continuous hoặc periodic review đã công bố để phát PO tại thời điểm hợp lệ.
4. Phát sinh lead time theo distribution phù hợp hoặc replay lịch sử **có kiểm soát phụ thuộc/time trends**.
5. Fulfill demand theo thứ tự thời gian và recording lost/backorder/substitution đúng policy.
6. Đo fill rate, cycle service, stockout minutes, on-time fulfillment, average stock, orders và total variable cost.
7. So baseline policy với candidate policy trên **cùng demand paths** khi simulation (common random numbers), tránh nhiễu ngẫu nhiên không cần thiết.
8. Stress peak weeks, supplier outages, demand spikes, long-tail delays và partial receipts.
9. Kiểm tra confidence intervals với unit of independence phù hợp (week, supplier, location), không xem từng unit demand như randomization unit nếu có phụ thuộc.
10. Chỉ triển khai khi service guardrails và economic criteria đạt trong nhiều giả định hợp lý.

**Lưu ý causal:** Replay trên synthetic demand không tạo ra phản thực quan sát được cho một can thiệp supplier. Nó cung cấp **model-based policy comparison**, cần validation và pilot thực tế.

## 42. Thiết kế pilot đánh giá tác động giảm lead time

Giả sử hai nhóm warehouse–SKU tương đương, một nhóm áp dụng supplier/process mới, nhóm còn lại giữ baseline. Nếu việc áp dụng có thể randomize:

- **Đơn vị phân bổ** là SKU–warehouse, supplier–lane hoặc location cluster tùy interference và chia sẻ hàng.
- Xác định lịch pre-treatment, randomization, rollout date và eligible inventory policies.
- Đo **actual end-to-end lead time** trước/sau, **OTIF/late tail** và lead-time variance.
- Outcome vận hành: **immediate unit fill**, backorders, stockout hours/days, lost demand estimate có uncertainty.
- Outcome kinh tế: **incremental CM**, holding, freight, expedite, spoilage, stock capital and liquidity.
- Kiểm tra **inventory starting conditions**, seasonality, demand spikes, supplier capacity và sample ratio.
- Nếu kho chia chuyển hàng nhau, cần xử lý **spillover**: nhóm C có thể bị lấy hàng hỗ trợ T.
- Giữ **intent-to-treat**, kể cả supplier/new policy giao trễ, chứ không chỉ chọn PO đã giao nhanh rồi so hiệu quả.
- Theo dõi đủ thời gian cho inventory policy thay đổi và procurement pipeline cũ đi qua hệ thống.

Nếu không thể randomize, cân nhắc matched lanes, staggered rollout hoặc Difference-in-Differences với **assumptions xu hướng song song**, không có shock đồng thời và đủ dữ liệu trước/sau. Không coi correlation giữa LT thấp và fill rate cao là causal certainty; nhà cung cấp tốt có thể phục vụ SKU dễ và vùng demand ổn định ngay từ đầu.

## 43. Khuyến nghị đọc KPI theo ba tầng

| Tầng | KPI | Quyết định hỗ trợ |
| --- | --- | --- |
| **Đo thực tế** | Beginning/end stock, receipts, sellable availability, inventory residual | Tin được sổ lượng không? |
| **Đo trải nghiệm** | Demand, immediate fill, stockout SKU-days/minutes, backorders, substitutions | Khách mất cơ hội mua ở đâu? |
| **Đo cung ứng** | Actual order-to-sellable LT, SD, P90/P95, OTIF, partial receipts | Nút thắt ở supplier, transit hay QA? |
| **Lập kế hoạch** | Forecast demand during LT, safety stock, ROP, IP | Cần đặt hàng khi nào và tại đâu? |
| **Kinh tế** | Potential lost CM, average holding, freight, capital, spoilage | Trade-off service–cost có đáng không? |
| **Đánh giá thay đổi** | Out-of-time replay, controlled pilot, uncertainty, guardrails | Chính sách mới có cải thiện thật không? |

**Không dùng một “điểm hiệu suất tồn kho” gộp mọi KPI mà không giải thích mẫu số và trade-off.** Nhân viên có thể tối ưu giảm tồn trung bình bằng cách trì hoãn mua hàng, làm mất fill rate; hoặc tối ưu fill bằng cách giữ quá nhiều hàng dẫn tới obsolescence.

## 44. Sơ đồ quyết định từ giao dịch đến chính sách bổ sung

~~~mermaid
flowchart TD
    A["Xác định SKU-location, cửa sổ và policy lost/backorder"] --> B["QA tồn đầu + receipts - sales - adjustments = tồn cuối"]
    B --> C["Nối demand tại thời điểm yêu cầu và sellable availability"]
    C --> D["Unit fill, stockout intervals, latent-demand uncertainty"]
    D --> E["PO released → partial receipt → QA sellable"]
    E --> F["Mean, SD, quantiles LT và OTIF, kể cả PO chưa hoàn tất"]
    F --> G["Ước lượng demand during lead time"]
    G --> H["Safety stock, ROP, inventory position, MOQ"]
    H --> I["Current vs improved LT mean/SD scenarios"]
    I --> J["Simulation: service, average inventory, cost"]
    J --> K{"Có bằng chứng đủ để đổi vận hành?"}
    K -->|"Chưa"| L["Bổ sung dữ liệu, backtest và stress periods"]
    K -->|"Có pilot"| M["Controlled pilot, guardrails và marginal economics"]
    L --> N["Readout với assumptions và rủi ro"]
    M --> N
~~~

Điểm mấu chốt: **tồn cuối dương** không thay cho demand history, và **lead time trung bình giảm** không thay cho bằng chứng service cải thiện. Mỗi bước phải có nguồn dữ liệu, timestamp và giả định.

## 45. Bài tập độc lập: đánh giá SKU C và D tại một kho khác

Đây là **tình huống mới độc lập** với A/B của ví dụ chính, không được cộng số lượng hoặc tiền với tình huống A/B. Một kho bán hai SKU C và D trong **28 ngày** (01/10–28/10/2026 theo giờ Việt Nam). Dữ liệu kho, nhu cầu và lost sales đã được kiểm tra complete **trong giả định học tập**, không có backorders, substitutions, returns, transfers hay write-offs.

### 45.1. Dữ liệu vận hành trong 28 ngày

| Chỉ số | **SKU C** | **SKU D** |
| --- | ---: | ---: |
| **Opening sellable units** | **200** | **140** |
| **Sellable receipts trong kỳ** | **230** | **150** |
| **Fulfilled/sold units** | **385** | **260** |
| **True unconstrained demand** | **420** | **280** |
| **Days with ≥1 stockout interval** | **3** | **2** |
| **Incremental CM/unit nếu phục vụ lost demand** | **25.000 VNĐ** | **20.000 VNĐ** |

**Chưa cho sẵn ending stock và lost units** — hãy suy từ sổ và demand. True demand được coi là biết được trong bộ giả định này; dữ liệu production thường phải đo/ước lượng.

### 45.2. Tham số lập kế hoạch và cải thiện LT

| Tham số | **SKU C** | **SKU D** |
| --- | ---: | ---: |
| **Daily demand mean \(\mu_d\)** | **15 units/day** | **10 units/day** |
| **Daily demand SD \(\sigma_d\)** | **5 units/day** | **3 units/day** |
| **Mean lead time hiện tại \(\mu_L\)** | **4 ngày** | **6 ngày** |
| **SD lead time hiện tại \(\sigma_L\)** | **1 ngày** | **2 ngày** |
| **Mean lead time cải thiện** | **3 ngày** | **4 ngày** |
| **SD lead time cải thiện** | **0,5 ngày** | **1 ngày** |
| **Giá vốn/unit** | **120.000 VNĐ** | **80.000 VNĐ** |
| **Holding rate/tháng** | **2%** | **2%** |

Giả định daily demands iid, lead time độc lập với demand, continuous review và mục tiêu CSL xấp xỉ **95%**, lấy **z=1,645**. Với safety stock, dùng **làm tròn lên số nguyên** sau khi nhân z với SD.

### 45.3. Inventory position ở một mốc quyết định riêng

| SKU | Sellable on-hand | On-order chưa nhận | Backorders |
| --- | ---: | ---: | ---: |
| **C** | **40** | **30** | **0** |
| **D** | **50** | **55** | **0** |

Mốc quyết định này **khác mốc closing của bảng 28 ngày**. Không trộn hai thời điểm.

### 45.4. Yêu cầu

1. Tính **ending sellable inventory** của C và D bằng identity.
2. Tính **lost units** mỗi SKU, tổng lost và unit fill rate theo SKU/toàn kho.
3. Tính **stockout SKU-day rate** và giải thích vì sao không bằng unit fill rate.
4. Tính **potential lost contribution** theo từng SKU và toàn kho; giải thích mức chắc chắn của ước lượng.
5. Tính **mean lead-time demand, variance, SD** theo chính sách hiện tại.
6. Tính **safety stock và ROP** cho C/D theo z=1,645; nêu rõ thứ tự làm tròn.
7. Nếu **giả sử sai lead time cố định** ở đúng mean hiện tại, tính ROP benchmark và chỉ ra mức thấp hơn so với có LT variability.
8. Tính lại mean lead-time demand, variance, safety stock và ROP nếu **mean và SD lead time cùng cải thiện** theo bảng.
9. Tính **safety stock units giảm**, **ROP giảm** và tách mức giảm do expected demand during LT với safety stock.
10. Tính **potential holding saving/tháng** và **giá trị vốn hàng có thể được giải phóng** nếu average safety stock thật sự giảm đúng như policy.
11. Tính inventory position ở mốc quyết định. Với **current ROP**, SKU nào đến ngưỡng cần xét đặt PO? Với **improved ROP**, kết luận threshold có đổi không?
12. Nếu có **20 lost units của D thực ra là backorders vẫn được giao tuần sau**, thay vì permanent lost sales, phép tính fill rate và lost CM phải được định nghĩa lại như thế nào? Không cộng hai trường hợp vào cùng một bảng.
13. Nếu chỉ có **sales 385/260** mà không có nguồn true demand 420/280, có thể công bố fill rate và 55 lost units như số quan sát không?
14. Giải thích ít nhất **ba rủi ro khi triển khai LT improvement**, gồm việc PO chưa hoàn tất, demand seasonality và chi phí giao nhanh.
15. Viết một readout 4–6 câu gửi Operations và Finance, nêu service, planning assumptions, kịch bản saving, và gap cần kiểm chứng.

**Hãy tự làm trước khi đọc đáp án.** Không dùng dữ liệu của A/B để ước lượng C/D, không tự gọi normal-approximation ROP là guarantee service thực, và không gọi potential capital release thành recognized profit.

## 46. Tự đối chiếu bài tập

### 46.1. Ending inventory và sổ cân bằng

Với C:

\[
I_{end,C}=200+230-385
=\boxed{45\ \text{units}}.
\]

Với D:

\[
I_{end,D}=140+150-260
=\boxed{30\ \text{units}}.
\]

Kho còn **75 sellable units** vào closing theo dữ liệu toy. Không suy từ 45/30 rằng cả kỳ không có stockout: các ngày nhận hàng có thể đến sau khoảng thiếu hàng.

### 46.2. Lost units và fill rate

Lost:

\[
Lost_C=420-385=\boxed{35},
\qquad
Lost_D=280-260=\boxed{20},
\]

\[
\boxed{Lost_{overall}=35+20=55\ \text{units}}.
\]

Fill rate:

\[
FR_C=385/420\approx\boxed{91{,}67\%},
\]

\[
FR_D=260/280\approx\boxed{92{,}86\%},
\]

\[
\boxed{
FR_{\mathrm{overall}}=(385+260)/(420+280)
=645/700
\approx92{,}14\%.
}
\]

Không lấy trung bình giản đơn hai rate theo SKU vì denominator demand **420 khác 280**.

### 46.3. Stockout SKU-day

\[
\mathrm{StockoutSKUdayRate}
=\frac{3+2}{28\times2}
=\frac{5}{56}
\approx\boxed{8{,}93\%}.
\]

Đây là **5 SKU-days có ít nhất một khoảng stockout**, không là 5 ngày lịch khác nhau của cả kho (hai SKU có thể stockout cùng một ngày). Nó cũng không bằng tỷ lệ lost units \(55/700\approx7{,}86\%\) hay unit fill rate 92,14%.

### 46.4. Contribution at risk

\[
CM_C=35(25.000)
=\boxed{875.000\ \mathrm{VNĐ}}.
\]

\[
CM_D=20(20.000)
=\boxed{400.000\ \mathrm{VNĐ}}.
\]

\[
\boxed{PotentialLostCM=1.275.000\ \mathrm{VNĐ}}.
\]

Chỉ là **potential incremental contribution** nếu toàn bộ lost demand thật sự chuyển thành sale mà không có substitutions, backorder recovery hoặc đổi chi phí. Không tự coi đó là lợi ích nhân quả của giải pháp lead time.

### 46.5. Mean/variance/SD lead-time demand hiện tại

**C:**

\[
\mathbb E[D_L]=15(4)=\boxed{60}.
\]

\[
\mathrm{Var}(D_L)
=4(5^2)+15^2(1^2)
=100+225=\boxed{325}.
\]

\[
\sigma_{D_L}=\sqrt{325}
\approx\boxed{18{,}028}.
\]

**D:**

\[
\mathbb E[D_L]=10(6)=\boxed{60}.
\]

\[
\mathrm{Var}(D_L)
=6(3^2)+10^2(2^2)
=54+400=\boxed{454}.
\]

\[
\sigma_{D_L}=\sqrt{454}
\approx\boxed{21{,}307}.
\]

### 46.6. Safety stock và ROP hiện tại

\[
SS_C=\lceil1{,}645\sqrt{325}\rceil
=\boxed{30},
\qquad ROP_C=60+30=\boxed{90}.
\]

\[
SS_D=\lceil1{,}645\sqrt{454}\rceil
=\boxed{36},
\qquad ROP_D=60+36=\boxed{96}.
\]

**Chỉ làm tròn lên ở bước safety stock cuối.** Nếu làm tròn SD trước khi nhân z, kết quả có thể khác tại ngưỡng.

### 46.7. Coi sai LT cố định để thấy nguy cơ đánh giá thấp

Với \(\sigma_L=0\) và mean L không đổi:

\[
SS_C^{fixed}
=\lceil1{,}645(5\sqrt4)\rceil
=\lceil16{,}45\rceil
=17,
\quad ROP_C^{fixed}=60+17=\boxed{77}.
\]

\[
SS_D^{fixed}
=\lceil1{,}645(3\sqrt6)\rceil
=13,
\quad ROP_D^{fixed}=60+13=\boxed{73}.
\]

So ROP có LT biến động: C **90 vs 77** (thấp 13), D **96 vs 73** (thấp 23). Đây là khoảng chênh do giả định bỏ variance lead time trong mô hình, không đo stockout thật.

### 46.8. Sau khi LT cải thiện

**C:** Mean L=3, SD L=0,5:

\[
\mathbb E[D_L]'_C=15(3)=\boxed{45}.
\]

\[
\mathrm{Var}(D_L)'_C
=3(5^2)+15^2(0{,}5^2)
=75+56{,}25=\boxed{131{,}25}.
\]

\[
\sigma'_{D_L,C}=\sqrt{131{,}25}
\approx11{,}456,\quad
SS'_C=\lceil1{,}645(11{,}456)\rceil
=\boxed{19}.
\]

\[
\boxed{ROP'_C=45+19=64}.
\]

**D:** Mean L=4, SD L=1:

\[
\mathbb E[D_L]'_D=10(4)=\boxed{40}.
\]

\[
\mathrm{Var}(D_L)'_D
=4(3^2)+10^2(1^2)
=36+100=\boxed{136}.
\]

\[
\sigma'_{D_L,D}=\sqrt{136}
\approx11{,}662,\quad
SS'_D=\lceil1{,}645(11{,}662)\rceil
=\boxed{20}.
\]

\[
\boxed{ROP'_D=40+20=60}.
\]

### 46.9. Giảm safety stock và reorder point

| SKU | Safety stock cũ → mới | Giảm SS | ROP cũ → mới | Giảm ROP |
| --- | --- | ---: | --- | ---: |
| **C** | **30→19** | **11** | **90→64** | **26** |
| **D** | **36→20** | **16** | **96→60** | **36** |

C: ROP giảm **26 = 15 expected demand units + 11 safety units**.

D: ROP giảm **36 = 20 expected demand units + 16 safety units**.

**Không** gọi 26+36=62 là average inventory chắc chắn giảm; chỉ nói **reorder thresholds giảm theo model**.

### 46.10. Holding saving và vốn hàng tiềm năng

Holding cost/unit-tháng:

\[
C:120.000(2\%)=\boxed{2.400\ \mathrm{VNĐ}},
\quad
D:80.000(2\%)=\boxed{1.600\ \mathrm{VNĐ}}.
\]

Potential saving/tháng:

\[
C:11(2.400)=\boxed{26.400\ \mathrm{VNĐ}},
\]

\[
D:16(1.600)=\boxed{25.600\ \mathrm{VNĐ}},
\]

\[
\boxed{Total=52.000\ \mathrm{VNĐ/tháng}}.
\]

Capital potentially released:

\[
11(120.000)+16(80.000)
=1.320.000+1.280.000
=\boxed{2.600.000\ \mathrm{VNĐ}}.
\]

Đây là **lượng vốn hàng ít cần nắm giữ hơn nếu trung bình tồn giảm đúng 11/16 units**, không phải cash released tức thì hay lợi nhuận đã ghi nhận. Cần trừ chi phí chuyển đổi chính sách, supplier premium, vận tải và inventory transition.

### 46.11. Inventory position và trigger

\[
IP_C=40+30-0=\boxed{70},
\quad
IP_D=50+55-0=\boxed{105}.
\]

**Current policy:** \(70<90\) nên C đến ngưỡng cần xét PO; \(105\ge96\) nên D chưa đến ngưỡng.

**Improved policy assumptions:** \(70\ge64\), \(105\ge60\), nên **cả hai chưa đến ngưỡng trigger** tại cùng snapshot giả định. Điều này **không chứng minh** bỏ qua PO sẽ an toàn trong hệ thống thật: các đơn đang về và phân phối lead time mới phải đúng như assumption, demand/pipeline cần cập nhật.

### 46.12. Nếu D có backorders thay vì lost sales

Đây là **cách định nghĩa service thay thế**, không phải cộng thêm 20 units vào lost:

- Nếu 20 units của D là **backordered và giao tuần sau**, immediate fill cho D vẫn là \(260/280\approx92{,}86\%\) **tại thời điểm yêu cầu** (theo đúng phân biệt immediate và late).
- Nhưng **eventual fulfillment** của đúng demand D trong horizon đủ dài có thể là \((260+20)/280=100\%\), nếu cả 20 giao thật và không cancel.
- **Permanent lost units** D trong scenario này sẽ là **0**, không phải 20; potential permanent lost CM 400k không được ghi như mất vĩnh viễn.
- Cần đo **lateness penalties, cancellation risk, working capital, transport và cost to serve backlog** theo policy.

Backorder là một **nghĩa vụ chưa giao**, phải trừ khỏi inventory position khi tính IP; ví dụ bảng IP mục 45.3 giả định backorders **0** là một thời điểm/quy tắc độc lập, không tự sửa lại mà không xác định lịch outstanding orders.

### 46.13. Không có true demand thì không có fill rate đáng tin

Chỉ có sales **385/260** không thể suy tự động demand **420/280**. Cần nguồn intent, demand estimate hoặc cơ chế quan sát đủ khi hết hàng. Nếu không, công bố sales fulfilled và stockout intervals với coverage, còn lost demand/fill rate ghi **UNKNOWN hoặc modeled với interval**, không bịa 55 lost units như số quan sát thực.

### 46.14. Ít nhất ba rủi ro triển khai

- **Open PO censoring:** chỉ xem PO đã nhận có thể khiến lead time trông ngắn giả; cần xét incomplete/canceled lines.
- **Seasonality/promotions:** demand trong LT mới có thể khác lịch sử; một ROP cố định không đủ cho peak weeks.
- **Expedited freight/supplier fees:** saving holding 52k có thể thấp hơn chi phí trả thêm cho nhà cung cấp.
- **Inventory in transition:** tồn đã mua và outstanding PO cần thời gian để phản ánh mức safety mới.
- **Supplier capacity/interference:** ưu tiên một SKU/lane có thể làm SKU/lane khác giao chậm hơn.
- **Data quality:** partial receipts, damaged goods và source outage không được gán sellable.
- **Model shape:** normal approximation có thể lệch nếu demand intermittent hoặc lead-time tail dày.

### 46.15. Readout mẫu

> “Trong tình huống giả định 28 ngày, C/D đáp ứng được **645/700 đơn vị nhu cầu (92,14%)**, với **5/56 SKU-days có stockout intervals** và ending stock vẫn dương **45/30 units**. Dưới giả định cầu ngày độc lập và lead time ngẫu nhiên độc lập, reorder point theo mục tiêu normal CSL xấp xỉ 95% là **90/96 units**, có thể giảm về **64/60** nếu mean và SD lead time cải thiện đúng kịch bản. Safety stock tương ứng giảm **11/16 units**, mang lại **52.000 VNĐ holding cost/tháng tiềm năng** và **2,6 triệu VNĐ vốn hàng ít cần nắm giữ hơn** nếu average stock thực sự giảm. Số tiền đó chưa trừ expedite/implementation cost và **không chứng minh sẽ cứu toàn bộ 55 lost units**. Cần xác minh demand chưa phục vụ, PO release-to-sellable timeline, partial receipts và chạy backtest/pilot theo SKU-location trước khi đổi reorder policy.”

## 47. Những lỗi phân tích thường gặp

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| **Tồn cuối dương = không thiếu hàng** | Hàng có thể về sau khi khách bỏ mua | Stockout interval và demand-event time |
| **Sales = true demand** | Demand bị censored khi hết hàng | Lost demand measurement/model |
| **Sales 0 = demand 0** | Có thể hết hàng hoặc website không hiển thị | Availability và source coverage |
| **Fulfilled units/days = fill rate** | Mẫu số phải là demand units | Tính unit fill theo quantity |
| **Trung bình giản đơn fill rates SKU** | Demand volumes khác nhau | Sum fulfilled / sum demand |
| **Stockout days = lost-unit share** | Một ngày thiếu hàng không nói lost quantity | Báo hai KPI riêng |
| **Gộp lost sales và backorders** | Một phần được giao muộn, không mất vĩnh viễn | Separate immediate/eventual fill |
| **Lost units × list price = lost profit** | Chưa trừ variable cost và substitution | Incremental contribution at risk |
| **120 lost units chắc do supplier chậm** | Có thể forecast thấp/đặt muộn/stock mismatch | Root cause và causal design |
| **PO created time = thời gian lead time** | Draft và released khác nhau | PO release → sellable time |
| **Supplier shipped = available stock** | Transit/QA/putaway vẫn cần thời gian | End-to-end release-to-available |
| **Lấy mean LT từ completed POs** | Outstanding late POs bị bỏ, selection | Censoring-aware service analysis |
| **Partial receipt coi là full receipt** | Phóng đại số lượng giao đúng hạn | Quantity-weighted OTIF, sellable dates |
| **Lead time fixed tại mean** | Bỏ mất variance LT | Dùng \(\sigma_L\) và stress tails |
| **ROP = số on-hand cần giữ mọi lúc** | ROP là ngưỡng inventory position | IP + order policy |
| **On-hand < ROP ⇒ chắc chắn đặt hàng** | Có thể đã có đủ on-order | On-hand + on-order − backlog |
| **ROP − IP = lô đặt cố định** | Fixed Q/MOQ có quy tắc riêng | Chốt replenishment policy |
| **Công thức continuous cho periodic review** | Protection period khác | Demand over L+review interval |
| **CSL95% = unit fill95%** | Hai xác suất/mẫu số khác nhau | Đo/ước lượng riêng CSL và fill |
| **z=1,645 luôn bảo đảm 95%** | Normal approx và data assumptions có thể sai | Empirical backtest/quantile |
| **Bỏ correlation demand–LT** | Supplier chậm vào kỳ peak | Joint distribution/scenario |
| **Giảm mean LT ⇒ SD cũng giảm** | Không có bảo đảm | Đo riêng mean, SD, P95 và OTIF |
| **Safety stock giảm ⇒ stock ngay lập tức giảm** | Existing stock và outstanding POs | Transition plan và monitor |
| **ROP giảm 72 ⇒ average stock giảm72** | Trigger threshold khác average on-hand | Simulation và time-weighted inventory |
| **Giải phóng 7,7m = profit 7,7m** | Vốn lưu động khác P&L | Holding saving, capital riêng |
| **Chỉ báo holding saving, bỏ expedite fee** | Net benefit bị thổi | Full marginal cost/benefit |
| **Chỉ nhìn 2 inventory snapshots để tính DIO** | Không biết tồn trung bình theo ngày | Daily/time-weighted inventory |
| **Trộn đơn vị cái/kg/thùng** | Aggregate không còn nghĩa | UOM conversion/version |
| **Một receipt retry = nhiều receipts** | Nhân tồn kho | Dedup stable event ID |
| **Missing data được điền 0** | Source outages thành stockout giả | Completeness/UNKNOWN |
| **Chỉ chọn ngày còn hàng để fit demand** | Selection bias do supply–demand | Demand estimation với censoring |
| **Tối ưu forecast MAE ⇒ chắc chắn tối ưu tồn** | Mục tiêu vận hành là service–cost | Policy backtest/pilot |
| **Trước/sau supplier tốt hơn = causal lift** | Seasonality/selection không kiểm soát | Randomized/causal design |
| **Chuyển hàng giữa kho không có tác dụng phụ** | Kho nguồn có thể thiếu | Account for spillover |
| **Cắt safety stock như kịch bản ngay lập tức** | Transition và SLA chưa đủ evidence | Controlled rollout & guardrails |

## 48. Mẫu readout một trang gửi Operations, Supply Chain và Finance

| Hạng mục | Kết quả trên dữ liệu giả định A/B |
| --- | --- |
| **Business question** | Thiếu hàng thực thế nào; rút ngắn và ổn định LT có thể ảnh hưởng tồn bảo vệ ra sao? |
| **Population** | Một warehouse, **2 SKU A/B**, 30 ngày tháng 9/2026 |
| **Inventory source** | Opening + sellable receipts − fulfilled sales = closing; không có return/transfer/write-off trong toy |
| **Inventory reconciliation** | A **300+260−510=50**; B **190+180−330=40** |
| **Demand source** | True demand **giả định quan sát đầy đủ**, ngoài thực tế phải validate |
| **Demand/fulfilled/lost** | **960 / 840 / 120 units** |
| **Unit fill rate** | A **85%**; B **91,67%**; overall **87,5%** |
| **Stockout SKU-day** | **6/60=10%**; không phải lost-unit percentage |
| **Potential lost contribution** | **4,5 triệu VNĐ** với margin/intent assumptions; không chắc thu hồi |
| **Planning demand** | A **20±6 units/day**; B **12±4 units/day** |
| **Current LT** | A **5±2 ngày**; B **8±3 ngày** |
| **Current ROP** | A **170** (SS70); B **159** (SS63), z=1,645 |
| **Scenario improved LT** | A **3±1 ngày**; B **5±1,5 ngày** |
| **Scenario improved ROP** | A **98** (SS38); B **94** (SS34) |
| **Potential reduced safety units** | A **32**, B **29**, không bằng mức giảm average stock đã xác nhận |
| **Potential holding saving** | **154.000 VNĐ/tháng** nếu average safety reduction hiện thực |
| **Potential capital tied in safety** | **7,7 triệu VNĐ** ít cần dự trữ hơn theo assumptions, không là profit |
| **Uncertainty** | Demand/lead iid, normal approx, supplier SLA improvement chưa được chứng minh |
| **Next steps** | Audit demand capture và PO effective times, replay/pilot, quantify freight/carry/service trade-offs |

Một đoạn giải thích mẫu:

> “Trong 30 ngày giả định, kho A/B bán **840/960 units** nhu cầu thực, đạt immediate unit fill rate **87,5%**, dù tồn cuối cả hai SKU vẫn dương. Lịch sử ghi **6/60 SKU-days có stockout**, nên cần rà soát thời điểm nhận hàng và phần demand bị che khi không sẵn hàng. Với nhu cầu ngày và lead-time distribution đã giả định, chính sách continuous review ở z=1,645 cho ROP **170/159 units**; nếu mean/SD lead time thật sự cải thiện theo kịch bản, ROP có thể giảm **98/94** mà giữ mục tiêu CSL trong mô hình. Phần safety stock giảm 32/29 units hàm ý potential holding saving khoảng **154.000 VNĐ/tháng**, nhưng chưa tính freight/implementation và không chứng minh đã cứu 120 lost units. Trước khi thay đổi PO policy, cần đối soát release-to-sellable time, incomplete/partial POs, estimated lost demand và chạy pilot theo SKU-location.”

Đây là readout **có điều kiện theo mô hình**, tránh khẳng định 154k là realized saving hoặc 4,5m sẽ được tạo thêm chắc chắn.

## 49. Checklist nghiệm thu phân tích tồn kho và lead time

### 49.1. Sổ kho và định nghĩa hàng sẵn bán

- [ ] Chốt SKU-location, đơn vị đo (cái/thùng/kg), timezone, ngày và snapshot cutoff.
- [ ] Phân biệt **physical**, **sellable**, **reserved**, **on-order** và **backorders**.
- [ ] Inventory position dùng cùng unit và cùng thời điểm với reorder policy.
- [ ] Có stable event IDs và dedup receipts, sales, transfers, returns, write-offs.
- [ ] Source opening/closing và movements COMPLETE; missing không thành zero.
- [ ] Kiểm tra inventory balance residual từng SKU-location trước khi tổng hợp.
- [ ] Không cộng **lost sales** vào stock decrements vì không xuất hàng.
- [ ] Quan sát SKU-day/time, không chỉ monthly ending balance.
- [ ] Có rule damaged/quarantine, QA release, expiry và reservations.
- [ ] Tồn về kho được tính sellable **chỉ khi qua bước sẵn phục vụ**.
- [ ] Hàng giao partial và PO chưa hoàn tất được ghi riêng.

### 49.2. Demand và service quality

- [ ] Ghi rõ KPI là fulfilled units, demand, immediate fill hay ultimate fill.
- [ ] Unit fill có đúng mẫu số true unconstrained demand và không double count.
- [ ] Nếu true demand không quan sát, báo estimated/model-based và uncertainty.
- [ ] Không thay demand bằng sales trong các khoảng stockout.
- [ ] Source intent có coverage cả khi product unavailable.
- [ ] Stockout rate có mẫu số minutes/hours/SKU-days rõ ràng.
- [ ] Báo stockout intervals và fill rate riêng, không hoán đổi.
- [ ] Tách lost sales, backorders, substitutions, cancellations và waitlist.
- [ ] Nếu nhiều SKU có unit không tương thích, không cộng units tùy ý.
- [ ] Potential lost contribution không bị gọi realized lost revenue hay causal lift.

### 49.3. Lead time và reorder policy

- [ ] Định nghĩa LT từ **PO released đến sellable available**, không chỉ arrival.
- [ ] Phân biệt first-delivered và in-full, theo quantity và PO line.
- [ ] Không chỉ lấy completed POs để báo LT nếu outstanding bị censor.
- [ ] Có mean, SD, P90/P95 và OTIF theo supplier/SKU/lane khi đủ dữ liệu.
- [ ] Kiểm tra seasonality và correlation demand–lead time.
- [ ] Ghi \(\mu_d,\sigma_d,\mu_L,\sigma_L\), horizon và nguồn estimation.
- [ ] Giả định **demand iid và LT độc lập** chỉ dùng khi hợp lý.
- [ ] Normal approximation và **z=1,645** được ghi như model assumption, không guarantee.
- [ ] Safety stock rounding theo unit/pack size được công bố.
- [ ] Phân biệt continuous review với periodic review protection period.
- [ ] ROP là ngưỡng inventory position, không phải average on-hand stock.
- [ ] Lot size, minimum order, multiple outstanding POs và supplier cut-offs được áp dụng đúng.
- [ ] Không tự biến giảm ROP thành giảm tồn trung bình đúng cùng số unit.
- [ ] Có sensitivity nếu chỉ mean LT giảm hoặc chỉ SD LT giảm.
- [ ] Nếu dữ liệu heavy-tail/intermittent, có empirical/simulation validation.

### 49.4. Kinh tế và triển khai

- [ ] Holding rate và unit cost có cùng time/currency basis.
- [ ] Capital potentially released được tách khỏi P&L holding saving.
- [ ] Supplier/expedite/transport/QA/implementation costs được cân nhắc.
- [ ] Không cộng tất cả lost CM như lợi ích chắc chắn của dự án LT.
- [ ] Có demand/lead-time stress periods và supplier failure modes.
- [ ] Có backtest simulation với decision-time available information.
- [ ] Nếu kết luận causal, có controlled pilot hoặc assumptions của phương pháp quan sát.
- [ ] Có guardrails cho fill, stockout, backorder aging, write-off và data completeness.
- [ ] Có kế hoạch xử lý pipeline PO đã đặt trước khi cắt safety stock.
- [ ] Có owner, version, source lineage, báo cáo tháng/tuần, stop/rollback criteria.
- [ ] Báo tách **observed facts, model assumptions, scenarios, economic potential và unverified causal effects**.

## 50. Kết luận: nhìn theo thời gian, không chỉ theo số dư

Vấn đề tồn kho có hai lớp cần đối soát đồng thời:

\[
\boxed{
I_{end}
=I_{begin}+\mathrm{SellableReceipts}
-\mathrm{FulfilledSales}
\quad\text{(trong toy không có adjustments)}
}
\]

và:

\[
\boxed{
\mathrm{TrueDemand}
=\mathrm{FulfilledUnits}
+\mathrm{LostUnits}
\quad\text{(khi không có backorders/substitutions)}
}.
\]

Trong ví dụ A/B, cả hai **tồn cuối dương** nhưng unit fill chỉ **87,5%**. Từ mô hình demand during lead time:

\[
\boxed{
ROP=\mu_d\mu_L
+\left\lceil1{,}645
\sqrt{\mu_L\sigma_d^2+\mu_d^2\sigma_L^2}
\right\rceil
}
\]

ta có ROP hiện tại **A=170, B=159**, và trong kịch bản LT nhanh/ổn định hơn **A=98, B=94**, với **same assumed 95% cycle service target trong normal approximation**. Đây là một **dự toán policy**, chưa phải đo lường lợi ích triển khai.

**Ghi nhớ:** **Đánh giá tồn kho, thiếu hàng và lead time phải theo SKU–kho–thời điểm, nối sổ vật lý với true demand và PO release-to-sellable events**. Tồn cuối tốt không bảo đảm fill rate tốt; lead time trung bình ngắn không bảo đảm ít thiếu hàng nếu tail xấu; giảm safety stock lý thuyết không đồng nghĩa tiền tiết kiệm đã có. Muốn khuyến nghị đáng tin, phải **đối soát dữ liệu, công bố assumptions, lượng hóa service–cost trade-off, rồi kiểm tra bằng backtest hoặc pilot có kiểm soát**.
