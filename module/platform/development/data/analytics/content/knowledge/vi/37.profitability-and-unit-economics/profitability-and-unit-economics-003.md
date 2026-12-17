# Phân biệt lợi nhuận gộp với lợi nhuận đóng góp sau chi phí phục vụ

Một ứng dụng kết nối khách thuê chỗ ở với chủ nhà có **48.000.000 VND giá trị booking đã hoàn tất** trong hai tháng. Do nền tảng đóng vai trò **đại lý (*agent*)**, phần phí được hưởng theo giả định chỉ bằng **15% giá trị giao dịch**, tức **7.200.000 VND**. Sau trừ chi phí xử lý thanh toán và hạ tầng giao dịch, báo cáo quản trị cho thấy **lợi nhuận gộp 6.000.000 VND** và **gross margin 83,33%**. Nghe có vẻ sản phẩm rất có lãi.

Tuy nhiên, để **phục vụ** các booking đó còn cần hỗ trợ khách/chủ nhà, quản lý rủi ro, khuyến mãi, xử lý booking hủy và marketing. Sau các khoản liên quan, **lợi nhuận đóng góp sau marketing chỉ còn 3.200.000 VND**. Nếu chi phí cố định của giai đoạn là **3.600.000 VND**, kết quả vận hành đơn giản hóa là **lỗ 400.000 VND**.

Bốn con số **7,2 triệu doanh thu phí → 6 triệu lợi nhuận gộp → 3,2 triệu đóng góp sau marketing → âm 0,4 triệu sau chi phí cố định** có thể cùng đúng. Chúng chỉ khác **lớp chi phí được trừ**, chứ không phải mâu thuẫn sổ sách.

Bài **“Phân biệt lợi nhuận gộp với lợi nhuận đóng góp sau chi phí phục vụ”** thuộc chương **Lợi nhuận và hiệu quả đơn vị**, module **DATA_ANALYTICS**. Ta sẽ chuyển câu hỏi “mỗi booking thực sự đóng góp bao nhiêu?” thành một **metric contract** có thể kiểm tra, tính với Python/pandas, phân tích theo tháng, kiểm tra mẫu số và kịch bản điểm hòa vốn, rồi đưa ra khuyến nghị có căn cứ thay vì chỉ nhìn gross margin.

> **Tất cả tài khoản, booking, khoản phí và chi phí trong bài đều là số liệu giả định phục vụ học tập.** Đây là **bảng phân tích quản trị minh họa**, không phải báo cáo kế toán đã kiểm toán hoặc chính sách ghi nhận doanh thu theo VAS/IFRS. Cách đánh giá **principal/agent, phân loại khuyến mãi, cost of revenue, thuế, dự phòng, hoàn tiền, phí thanh toán** cần được Finance/Accounting xác nhận theo hợp đồng thực. Mã Python dành cho người học tự thực hành; lượt biên soạn Markdown này **không chạy Python hoặc vòng Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **GMV/booking value**, **doanh thu phí nền tảng**, **lợi nhuận gộp**, **contribution margin** và **kết quả sau chi phí cố định**.
2. Chốt đúng **đơn vị phân tích**: accepted booking, fulfilled booking, buyer, cost event, tháng.
3. Hiểu tại sao doanh nghiệp **agent** không thể tự xem toàn bộ tiền khách trả là doanh thu của mình.
4. Xây **profitability waterfall** từ doanh thu tới gross profit, CM1, CM2 và operating result.
5. Phân nhóm **cost of revenue**, **variable cost-to-serve**, **marketing**, **fixed overhead** theo một chính sách thống nhất.
6. Phân biệt **chi phí biến đổi theo giao dịch** với **chi phí cố định** và **chi phí nửa biến đổi**.
7. Tính gross margin và contribution margin theo **mẫu số doanh thu**, không nhầm tỷ lệ tính trên GMV.
8. Tính **contribution per fulfilled booking** và giải thích việc phân bổ chi phí các booking bị hủy cho đơn hoàn tất.
9. Phân biệt chi tiêu marketing **trên booking có giá trị** với **CAC của khách hàng mới**.
10. Kiểm tra tính **bảo toàn tổng chi phí** từ order-level ledger tới tháng và toàn kỳ.
11. Nhận diện lỗi **join fanout**, chi phí trùng sự kiện, chi phí nằm sai tháng và khoản thiếu dữ liệu.
12. Phân tích **tháng có GMV tăng nhưng lợi nhuận giảm**, hoặc ngược lại, do mix/cost/margin.
13. Kiểm tra **độ nhạy với phí nền tảng, phí xử lý, hỗ trợ, khuyến mãi, marketing**.
14. Tính điểm hòa vốn dựa trên **unit contribution** và nêu rõ giả định khi thay đổi quy mô.
15. Hiểu đổi cách trình bày **khuyến mãi từ expense sang contra-revenue** có thể làm tỷ lệ gross margin đổi nhưng **không đổi economics**.
16. Giải thích vì sao **CM2 dương chưa chứng minh CAC payback hay CLV dương**.
17. Xác định cần A/B test hoặc phương pháp nhân quả khi đánh giá **incremental margin** của chiến dịch.
18. Viết báo cáo cho nhóm Product/Sales/Finance với số lượng booking, biên lợi nhuận và hạn chế dữ liệu minh bạch.

## 2. Từ câu hỏi kinh doanh đến một hợp đồng số liệu

**Câu hỏi minh họa:** “Trong các booking được thực hiện xong tháng 11 và tháng 12/2026, sau khi trừ chi phí trực tiếp, chi phí phục vụ, khuyến mãi và marketing, nền tảng còn đóng góp bao nhiêu để bù đắp chi phí cố định?”

### 2.1. Phạm vi và ngày hiệu lực

| Thuộc tính | Quy ước của bài | Tại sao quan trọng? |
| --- | --- | --- |
| **Kỳ phân tích** | 01/11–31/12/2026 (UTC, theo tháng hoàn thành dịch vụ) | Một booking tạo trong tháng khác có thể completed trong tháng xét |
| **Snapshot giả định** | 05/01/2027 00:00 UTC | Đủ thời gian ghi nhận các sự kiện được dựng tới tháng 12 |
| **Đơn thành công** | `status="fulfilled"`, booking ID duy nhất | Không lấy booking hủy vào GMV đã phục vụ |
| **Đơn hủy** | `status="cancelled_before_capture"` | Không có revenue; vẫn có chi phí hỗ trợ hủy |
| **Mô hình kinh doanh** | Giả định **agent**, phí nền tảng = 15% completed GMV | Không tự ghi 100% GMV thành platform revenue |
| **Phí xử lý giao dịch** | 2% completed GMV | Khoản trực tiếp trong cost of revenue ở bài |
| **Chi phí hạ tầng giao dịch** | 20.000 VND/fulfilled booking | Khoản trực tiếp trong cost of revenue ở bài |
| **Hỗ trợ khách/chủ nhà** | 50.000 VND/fulfilled booking | Cost-to-serve sau gross profit |
| **Trust/risk operation** | 20.000 VND/fulfilled booking | Cost-to-serve sau gross profit |
| **Khuyến mãi nền tảng tài trợ** | 50.000 VND/fulfilled booking | Quản trị trình bày dưới gross profit; kế toán cần xác nhận |
| **Xử lý booking bị hủy** | 80.000 VND/cancelled booking | Chi phí phục vụ không thể bỏ qua |
| **Marketing** | 800.000 VND tháng 11; 400.000 tháng 12 | Chi phí của **toàn scope**, không gán causal cho từng booking |
| **Chi phí cố định** | 2.400.000 VND tháng 11; 1.200.000 tháng 12 | Trừ khi tính kết quả sau đóng góp |
| **Currency** | VND, integer | Không cộng các đồng tiền khác nhau |
| **Thuế/VAT, refunds sau stay** | Không có trong dữ liệu dựng | Cần chính sách riêng nếu áp dụng thật |

### 2.2. Năm cấp dữ liệu cần tách

| Cấp (*grain*) | Một hàng đại diện | Ví dụ sử dụng |
| --- | --- | --- |
| **Accepted booking** | Một booking ID đã chấp nhận, có thể hủy | Đếm 14 accepted, cancellation rate |
| **Fulfilled booking** | Một booking thực hiện xong | 12 đơn, completed GMV, phí nền tảng |
| **Cost event** | Một dòng chi phí thực tế hoặc khoản dựa trên driver | Payment processing, support, cancellation |
| **Period cost** | Một chi phí tại cấp tháng/campaign | Marketing budget, fixed overhead |
| **Buyer** | Một user/account hợp lệ | Unique buyers, kiểm tra không nhầm CAC |

Sai lầm điển hình: một booking có **năm cost events**, nếu nối fee revenue row vào bảng cost rows rồi cộng revenue, fee của booking có thể bị **nhân năm**. Đúng hơn là tính **một bộ measure/order**, aggregate lên tháng, sau đó mới nối khoản marketing/fixed ở cấp tháng.

### 2.3. Bốn khái niệm chính

**GMV/booking value:** tổng giá trị giao dịch giữa khách và chủ nhà theo hợp đồng đo lường đã chốt. Đây **không tự là doanh thu của nền tảng**.

**Gross profit (lợi nhuận gộp) theo bảng quản trị bài:**

\[
\boxed{
GrossProfit
=RecognizedPlatformRevenue
-CostOfRevenue.
}
\]

Cost of revenue trong ví dụ bao gồm **processor fee** và **transaction infrastructure**, nhưng **không** gồm customer support, trust operations, platform-funded promo, marketing hay fixed overhead. Nếu Finance phân loại support vào cost of revenue, gross profit theo sổ sách sẽ khác; **điều cần so là công thức và phạm vi, không chỉ nhãn chỉ số**.

**Contribution margin sau cost-to-serve:**

\[
\boxed{
CM1
=GrossProfit
-Support
-TrustRisk
-Promotions
-CancellationHandling.
}
\]

**Contribution sau marketing:**

\[
\boxed{
CM2
=CM1-Marketing.
}
\]

Sau đó, một chỉ số vận hành đơn giản hóa:

\[
\boxed{
OperatingResult_{\mathrm{simplified}}
=CM2-FixedOverhead.
}
\]

**Không gọi tự động kết quả này là EBITDA, EBIT hoặc net profit** nếu chưa xử lý depreciation, payroll classification, taxes, cost allocations, accruals và các khoản khác.

### 2.4. Sơ đồ *profitability waterfall*

~~~text
Completed booking GMV                    48.000.000 VND
        | Giả định platform là agent, take rate 15%
        v
Recognized platform commission           7.200.000 VND
        - Payment processor fees           960.000
        - Transaction infrastructure       240.000
        = GROSS PROFIT                    6.000.000
        - Customer/host support            600.000
        - Trust/risk servicing             240.000
        - Platform-funded promotions       600.000
        - Cancellation handling           160.000
        = CONTRIBUTION CM1                4.400.000
        - Marketing spend                1.200.000
        = CONTRIBUTION CM2                3.200.000
        - Fixed overhead                 3.600.000
        = SIMPLIFIED OPERATING RESULT      -400.000
~~~

Điểm cốt lõi: **gross profit chưa phản ánh đầy đủ cost-to-serve**. CM1/CM2 làm lộ các lớp chi phí mà gross margin không cho thấy.

## 3. Dữ liệu giả định: 14 accepted bookings, 12 completed

### 3.1. Giá trị booking và buyer

Giả định có 14 booking được hệ thống chấp nhận trong giai đoạn; 12 hoàn tất và 2 hủy **trước khi capture thanh toán**. Hai booking hủy **không có phí xử lý payment**, nhưng tiêu tốn chi phí hỗ trợ hủy 80.000 VND mỗi booking. Không có partial refunds hay chargeback sau stay trong bộ dữ liệu dựng.

| Booking | Buyer | Fulfillment month / status | Face value (VND) |
| --- | --- | --- | ---: |
| **D01** | u01 | Nov — fulfilled | **2.000.000** |
| **D02** | u02 | Nov — fulfilled | **3.000.000** |
| **D03** | u03 | Nov — fulfilled | **4.000.000** |
| **D04** | u04 | Nov — fulfilled | **2.000.000** |
| **D05** | u05 | Nov — fulfilled | **5.000.000** |
| **D06** | u06 | Nov — fulfilled | **3.000.000** |
| **D07** | u07 | Nov — fulfilled | **6.000.000** |
| **D08** | u08 | Nov — fulfilled | **5.000.000** |
| **D09** | u09 | Dec — fulfilled | **4.000.000** |
| **D10** | u10 | Dec — fulfilled | **6.000.000** |
| **D11** | **u01** | Dec — fulfilled | **4.000.000** |
| **D12** | **u03** | Dec — fulfilled | **4.000.000** |
| **C13** | u11 | Nov — **cancelled_before_capture** | **2.000.000** |
| **C14** | u12 | Dec — **cancelled_before_capture** | **3.000.000** |
| **Tổng accepted** | **12 user khác nhau** | **14 booking** | **53.000.000** |

**Hai buyer u01/u03 quay lại ở tháng 12**, nên 12 completed bookings chỉ có **10 distinct completed buyers**. Tổng 14 accepted bookings có 12 user khác nhau vì u11/u12 chỉ tạo booking rồi hủy. Để xác định **new customer acquisition**, cần lịch sử dài hơn và một định nghĩa khách mới; chỉ nhìn hai tháng không đủ.

### 3.2. Chốt đúng ba mẫu số

\[
\boxed{
AcceptedBookingValue=53.000.000,\quad
CancelledFaceValue=5.000.000,\quad
CompletedGMV=48.000.000.
}
\]

\[
\boxed{
\#Accepted=14,\quad
\#Completed=12,\quad
\#Cancelled=2.
}
\]

Tỷ lệ hủy theo số booking accepted:

\[
\operatorname{CancellationRate}
=\frac{2}{14}
\approx\boxed{14{,}29\%}.
\]

Tỷ lệ hủy theo face value:

\[
\frac{5.000.000}{53.000.000}
\approx\boxed{9{,}43\%}.
\]

**Hai tỷ lệ khác nhau** vì booking hủy có giá trị trung bình khác completed bookings. Không được gọi tỷ lệ theo số lượng là “9,43% giá trị bị hủy”.

### 3.3. Tổng theo tháng

| Tháng hoàn tất / hủy | Completed bookings | Completed GMV | Accepted value | Cancelled value |
| --- | ---: | ---: | ---: | ---: |
| **11/2026** | **8** | **30.000.000** | **32.000.000** | **2.000.000** |
| **12/2026** | **4** | **18.000.000** | **21.000.000** | **3.000.000** |
| **Toàn kỳ** | **12** | **48.000.000** | **53.000.000** | **5.000.000** |

Trong dữ liệu dựng, **booking accepted và fulfillment xảy ra cùng tháng** đối với từng completed booking. Đây là **đơn giản hóa**, không mặc định áp dụng cho sản phẩm thực: booking có thể tạo trước nhiều tháng, hoàn thành sau và thu tiền ở các ngày khác. Khi tính gross profit theo tháng **fulfillment**, cần đối soát revenue recognition đúng month chứ không chỉ dựa vào booked month.

## 4. Tầng 1: doanh thu nền tảng và cost of revenue

### 4.1. Platform revenue từ giao dịch đã hoàn tất

Giả định nền tảng là **agent** và được hưởng **15%** completed GMV, không ghi phí từ hai booking hủy:

\[
\boxed{
Revenue_{\mathrm{agent}}
=48.000.000\times15\%
=\boxed{7.200.000\ \text{VND}}.
}
\]

Theo tháng:

- **November:** 30m GMV × 15% = **4,5m platform revenue**.
- **December:** 18m GMV × 15% = **2,7m platform revenue**.

**Không gọi 48m là platform revenue** trong contract agent của ví dụ. Nếu doanh nghiệp thực đóng vai trò **principal**, revenue recognition có thể khác đáng kể; Finance phải xác nhận bản chất nghĩa vụ và hợp đồng trước khi chuyển từ GMV sang revenue.

### 4.2. Hai loại cost of revenue của bài

**Phí xử lý thanh toán** giả định 2% trên giá trị completed booking đã được capture:

\[
\boxed{
ProcessorFees=48.000.000\times2\%
=\boxed{960.000\text{ VND}}.
}
\]

**Hạ tầng trực tiếp phục vụ giao dịch:** 20.000 VND/fulfilled booking:

\[
\boxed{
TransactionInfrastructure
=12\times20.000
=\boxed{240.000\text{ VND}}.
}
\]

**Cost of revenue (COGS theo định nghĩa quản trị):**

\[
\boxed{
CoR=960.000+240.000
=\boxed{1.200.000\text{ VND}}.
}
\]

Với hai booking hủy trước capture trong dữ liệu dựng, **processing fee=0** và **transaction infrastructure trực tiếp cho completed=0** ở hai booking ấy; chi phí hỗ trợ hủy vẫn có ở lớp **cost-to-serve**. Dữ liệu thật có thể có pre-authorization, phí thanh toán không hoàn, chargeback hoặc hỗ trợ trước booking; phải theo event cost thực và policy.

### 4.3. Lợi nhuận gộp và gross margin

\[
\boxed{
GrossProfit
=7.200.000-1.200.000
=\boxed{6.000.000\text{ VND}}.
}
\]

\[
\boxed{
GrossMargin
=\frac{6.000.000}{7.200.000}
=\boxed{83{,}33\%}.
}
\]

**Gross margin phải có mẫu số revenue**, không phải GMV. Nếu ai đó chia \(6m/48m=12{,}5\%\) rồi gắn nhãn gross margin, họ đang tính **gross profit as a percentage of GMV**, một tỷ số khác.

### 4.4. Lãi gộp trên một đơn hoàn tất

\[
\begin{aligned}
AverageGMVPerCompleted
&=\frac{48.000.000}{12}=4.000.000,\\
RevenuePerCompleted
&=\frac{7.200.000}{12}=600.000,\\
CoRPerCompleted
&=\frac{1.200.000}{12}=100.000,\\
GrossProfitPerCompleted
&=\frac{6.000.000}{12}
=\boxed{500.000\text{ VND}}.
\end{aligned}
\]

Đây là **trung bình mô tả trong bộ booking**, không phải lời hứa mỗi booking mới sẽ có cùng economics. Chi phí xử lý theo **% GMV**, nên booking 6 triệu tạo chi phí khác booking 2 triệu; còn hạ tầng 20k là cố định theo order trong giả định.

## 5. Tầng 2: lợi nhuận đóng góp sau chi phí phục vụ

### 5.1. Cost-to-serve là gì?

**Cost-to-serve** là chi phí phát sinh để hoàn tất và bảo vệ trải nghiệm của một đơn hàng/khách hàng, ngoài các khoản CoR mà contract quản trị đã đưa vào lợi nhuận gộp. Nó có thể bao gồm:

- nhân sự hỗ trợ xử lý ticket theo giờ/ticket;
- đối soát thông tin đặt chỗ và liên hệ chủ nhà;
- chống gian lận, xác thực, trust & safety;
- trợ giá/voucher thuộc chi phí nền tảng tài trợ;
- hủy/đổi lịch/hoàn tiền cần nhân sự can thiệp;
- phí dispute/chargeback nếu phát sinh.

**Không phải mọi khoản trong danh sách đều biến đổi tuyến tính:** lương nhân viên cố định có thể vừa chứa *capacity cost* vừa có chi phí tăng thêm theo số ticket. Ví dụ bài dùng giá unit giả định để học kỹ thuật, sau đó phải đo **cost driver thực**.

### 5.2. Bốn khoản trừ ở CM1

| Khoản | Driver | Chi phí toàn kỳ |
| --- | --- | ---: |
| **Customer/host support** | 12 completed × 50.000 | **600.000 VND** |
| **Trust/risk operations** | 12 completed × 20.000 | **240.000 VND** |
| **Platform-funded promotions** | 12 completed × 50.000 | **600.000 VND** |
| **Cancellation handling** | 2 cancelled × 80.000 | **160.000 VND** |
| **Tổng cost-to-serve sau CoR** | | **1.600.000 VND** |

\[
\boxed{
CM1
=6.000.000-1.600.000
=\boxed{4.400.000\text{ VND}}.
}
\]

\[
\boxed{
CM1Margin
=\frac{4.400.000}{7.200.000}
=\boxed{61{,}11\%}.
}
\]

**Lợi nhuận gộp 6m và CM1 4,4m không mâu thuẫn**: CM1 trừ thêm 1,6m chi phí chưa nằm trong CoR.

### 5.3. Chi phí booking hủy phải xuất hiện trong economics

Nếu chỉ lọc `status="fulfilled"` và bỏ hoàn toàn cancelled bookings khỏi bảng chi phí, doanh nghiệp sẽ có vẻ **mỗi đơn hoàn tất mang lại giá trị cao hơn thực tế**. Hai đơn hủy không tạo platform revenue nhưng cần **160.000 VND** xử lý.

Một cách trình bày:

\[
\boxed{
CancellationCostPerCompleted
=\frac{160.000}{12}
\approx13.333\text{ VND}.
}
\]

Đây là **phân bổ chi phí hủy của toàn scope lên số completed bookings** để tính economics aggregate, **không** có nghĩa mỗi đơn hoàn tất thực phát sinh 13.333 VND do hủy. Nếu đổi cancellation rate, ratio này cũng đổi.

Tính theo số accepted bookings thay vì completed:

\[
\frac{160.000}{14}
\approx11.429\text{ VND/accepted}.
\]

**Cả hai đúng dưới mẫu số được ghi rõ**. Không được so hai nhóm có cancellation rate rất khác mà chỉ nhìn cost per fulfilled booking và bỏ đi lớp chi phí cho đơn hủy.

### 5.4. Lợi nhuận đóng góp trước marketing trên một đơn completed

\[
\boxed{
CM1PerCompleted
=\frac{4.400.000}{12}
\approx366.667\text{ VND/đơn completed}.
}
\]

Phân rã trung bình:

\[
600.000\ \text{revenue}
-100.000\ \text{CoR}
-50.000\ \text{support}
-20.000\ \text{risk}
-50.000\ \text{promo}
-13.333\ \text{allocated cancellation handling}
\approx\boxed{366.667}.
\]

Đây là **phép bình quân qua scope**, không gán 160k cancellation cost vào từng order trong sổ cost event. Cần phân biệt **actual transaction cost** với **management allocation**.

## 6. Tầng 3: đóng góp sau marketing và kết quả sau fixed overhead

### 6.1. Marketing là chi phí của toàn scope, không tự là CAC

Giả định marketing spend hai tháng:

- **November:** 800.000 VND.
- **December:** 400.000 VND.
- **Tổng:** **1.200.000 VND**.

\[
\boxed{
CM2
=CM1-Marketing
=4.400.000-1.200.000
=\boxed{3.200.000\text{ VND}}.
}
\]

\[
\boxed{
CM2Margin
=\frac{3.200.000}{7.200.000}
=\boxed{44{,}44\%}.
}
\]

Marketing spend chia **12 completed bookings**:

\[
\frac{1.200.000}{12}
=\boxed{100.000\text{ VND/fulfilled booking}}.
\]

**Không gọi đây là CAC (customer acquisition cost)**. Cùng kỳ chỉ có **10 distinct fulfilled buyers**, trong đó u01 và u03 có hai đơn; việc lấy \(1,2m/10=120.000\text{ VND/buyer}\) cũng **chưa chứng minh chi phí có được khách mới**. CAC thật cần phân biệt **khách lần đầu**, bao gồm chi phí của người **không chuyển đổi** và phạm vi chiến dịch, rồi tránh nhầm attribution với incrementality.

### 6.2. Đóng góp sau marketing trên một đơn completed

\[
\boxed{
CM2PerCompleted
=\frac{3.200.000}{12}
\approx266.667\text{ VND/đơn}.
}
\]

Từ average gross profit 500.000 VND/order, sau hỗ trợ, rủi ro, voucher, chi phí hủy được phân bổ và marketing, còn bình quân **266.667 VND** để bù đắp fixed overhead và các khoản chưa nằm trong model.

### 6.3. Chi phí cố định không biến thành chi phí đơn hàng chỉ bằng phép chia

Giả định fixed overhead toàn kỳ là **3.600.000 VND** (không nằm trong CoR/CM1/CM2):

\[
\boxed{
OperatingResult_{\mathrm{simple}}
=3.200.000-3.600.000
=\boxed{-400.000\text{ VND}}.
}
\]

\[
\boxed{
OperatingMargin_{\mathrm{simple}}
=\frac{-400.000}{7.200.000}
=\boxed{-5{,}56\%}.
}
\]

Nếu phân bổ fixed overhead đều vào 12 completed bookings:

\[
\frac{3.600.000}{12}=300.000\text{ VND/order}.
\]

Mỗi đơn dường như có **chi phí cố định 300k**, nhưng điều đó **không có nghĩa phục vụ thêm một booking sẽ làm chi phí cố định tăng 300k**. Đây là allocation cho báo cáo, không phải **marginal cost**. Khi đánh giá giảm/đẩy ngân sách, phải hỏi fixed overhead có **thay đổi theo volume** hay không.

## 7. Bảng kết quả theo tháng và điểm hòa vốn

### 7.1. Profitability waterfall theo tháng

| Chỉ số (VND) | November 2026 | December 2026 | Tổng kỳ |
| --- | ---: | ---: | ---: |
| **Completed bookings** | **8** | **4** | **12** |
| **Completed GMV** | **30.000.000** | **18.000.000** | **48.000.000** |
| **Platform fee revenue (15%)** | **4.500.000** | **2.700.000** | **7.200.000** |
| Payment processing (2% GMV) | −600.000 | −360.000 | −960.000 |
| Transaction infrastructure | −160.000 | −80.000 | −240.000 |
| **Gross profit** | **3.740.000** | **2.260.000** | **6.000.000** |
| Customer/host support | −400.000 | −200.000 | −600.000 |
| Trust/risk operations | −160.000 | −80.000 | −240.000 |
| Platform-funded promos | −400.000 | −200.000 | −600.000 |
| Cancellation handling | −80.000 | −80.000 | −160.000 |
| **CM1 after cost-to-serve** | **2.700.000** | **1.700.000** | **4.400.000** |
| Marketing spend | −800.000 | −400.000 | −1.200.000 |
| **CM2 after marketing** | **1.900.000** | **1.300.000** | **3.200.000** |
| Fixed overhead | −2.400.000 | −1.200.000 | −3.600.000 |
| **Simplified operating result** | **−500.000** | **+100.000** | **−400.000** |

**Cần so cùng chính sách và time attribution.** Trong ví dụ, marketing được ghi theo tháng chi tiêu, còn platform revenue theo tháng fulfillment và cancellation cost theo tháng hủy. Việc CM2 theo tháng có yếu tố **chi phí/tài khoản không cùng cohort**; đây là bảng P&L quản trị theo **calendar period**, không phải **cohort LTV**.

### 7.2. Tháng 12 GMV thấp hơn nhưng kết quả tốt hơn?

November completed GMV **30m**, December **18m** (giảm **40%**). Song result đi từ **−500k** lên **+100k**. Lý do của ví dụ:

- Nền tảng earned fee giảm từ **4,5m xuống 2,7m**.
- Cost of revenue cũng giảm theo số booking/GMV.
- Marketing từ **800k xuống 400k**.
- Fixed overhead từ **2,4m xuống 1,2m**.
- CM2 December **1,3m** đủ bù fixed **1,2m**.

**Không kết luận “December hiệu quả hơn” về mặt tăng trưởng dài hạn** chỉ từ hai tháng giả định; volume và mix, ngân sách, fixed allocation, mùa du lịch khác nhau. Cần đánh giá **marginal contribution**, sample size và mục tiêu kinh doanh.

### 7.3. Unit economics có thể biến đổi theo giá trị đơn

Đối với một completed booking có GMV \(g\), giả định:

\[
Revenue=0{,}15g,
\qquad
Processor=0{,}02g.
\]

Các biến phí khác trên completed booking:

- Infra: 20.000.
- Support: 50.000.
- Risk: 20.000.
- Promo: 50.000.

Với tỷ lệ hủy và ngân sách marketing **giữ đúng mức bình quân quan sát**, ta có **cancellation cost allocated ≈13.333/fulfilled** và **marketing spent/fulfilled=100.000**. Vì vậy:

\[
\boxed{
CM2_{\mathrm{unit}}(g)
\approx(0{,}15-0{,}02)g
-\left(20.000+50.000+20.000+50.000
+13.333+100.000\right).
}
\]

Tại \(g=4.000.000\):

\[
\boxed{
CM2_{\mathrm{unit}}
\approx520.000-253.333
=\boxed{266.667\text{ VND/fulfilled booking}}.
}
\]

**Đây là linear approximation**, không phải causal model hay dự báo được đảm bảo: marketing spend không nhất thiết biến đổi tuyến tính theo booking; fixed support capacity có thể nhảy bậc khi cần thuê thêm người; cancellation rate và mix có thể đổi.

### 7.4. Điểm hòa vốn: nêu rõ giả định tăng quy mô

Giả sử **mọi khoản biến phí/marketing và chi phí hủy bình quân giữ nguyên trên mỗi completed booking**, fixed overhead vẫn là **3,6m** trong cùng khoảng thời gian, average GMV và take rate không đổi:

\[
\boxed{
N_{\mathrm{breakeven}}
=\left\lceil
\frac{3.600.000}
{3.200.000/12}
\right\rceil
=\lceil13{,}5\rceil
=\boxed{14\text{ completed bookings}}.
}
\]

Nếu tạo được **14 completed bookings** dưới cùng đơn vị economics:

\[
14\times\frac{3.200.000}{12}
-3.600.000
\approx\boxed{+133.333\text{ VND}}.
\]

**Không đồng nghĩa chỉ cần thêm hai booking bất kỳ là chắc có lãi.** Phép tính giả định **bookings tăng mà average GMV, support mix, promo, marketing cost và cancellation ratio vẫn giữ nguyên**; nếu phải tăng quảng cáo/nhân sự hoặc giảm giá mạnh để có hai booking, giá trị thực có thể thấp hơn.

### 7.5. Độ nhạy chi phí

| Kịch bản (giữ 12 completed bookings) | CM2 | Kết quả sau fixed | Chênh so base |
| --- | ---: | ---: | ---: |
| **Base** | **3.200.000** | **−400.000** | — |
| **Support +25.000/order** | **2.900.000** | **−700.000** | −300.000 |
| **Promo +50.000/order** | **2.600.000** | **−1.000.000** | −600.000 |
| **Take rate giảm từ 15% xuống 14%** | **2.720.000** | **−880.000** | −480.000 |
| **Payment fee từ 2% lên 2,5% GMV** | **2.960.000** | **−640.000** | −240.000 |

Nên nhìn **incremental contribution** thay vì chỉ một gross margin cao: một thay đổi phí nền tảng **1 điểm phần trăm** trên GMV 48m tương ứng **480k** fee revenue; điều này không phải “giảm doanh thu một phần trăm” mà là giảm **một điểm % của GMV fee rate**, tức giảm **6,67% của base commission revenue** \(480k/7,2m\).

## 8. Phân loại chi phí và tính nhất quán khi trình bày

### 8.1. Cost of revenue hay cost-to-serve?

Không có một bảng taxonomy quản trị áp dụng y nguyên cho mọi doanh nghiệp. Ví dụ:

- **Support** có thể được Finance xếp vào cost of revenue nếu là phần không thể thiếu để cung cấp dịch vụ; trong bài đặt dưới gross profit để làm nổi bật cost-to-serve.
- **Fraud losses** có thể thuộc CoR, operating expense hoặc reserve theo nature/policy.
- **Cloud infrastructure** có phần biến đổi theo booking và phần fixed capacity/engineering; bài dùng 20k/order trực tiếp.
- **Cancellation handling** ở ví dụ là cost-to-serve của đơn hủy, nhưng có thể xuất hiện trong COGS ở một doanh nghiệp khác.
- **Marketing** gồm acquisition/retention/campaign management; không phải mọi marketing spend là biến phí trực tiếp của đơn thành công.

**So sánh hai công ty qua “gross margin” chỉ đáng tin khi revenue policy và cost classification đủ tương đồng.** Cần công bố **cost line coverage** và reconciliation, không chỉ phần trăm.

### 8.2. Khuyến mãi: expense hay giảm revenue?

Trong **bảng quản trị chính**, 600k platform-funded promo được đặt **sau gross profit**. Nếu theo chính sách trình bày khác được Finance chấp thuận, một số ưu đãi có thể là **contra-revenue**. Giả sử **chỉ chuyển cách phân loại** của đúng 600k, không thay đổi dòng tiền hay giao dịch:

| Chỉ số | Promo dưới GP (base) | Promo giảm revenue (alternate) |
| --- | ---: | ---: |
| Revenue báo cáo | **7.200.000** | **6.600.000** |
| Cost of revenue | **1.200.000** | **1.200.000** |
| **Gross profit** | **6.000.000** | **5.400.000** |
| **Gross margin** | **83,33%** | **81,82%** |
| Cost-to-serve còn lại dưới GP | **1.600.000** | **1.000.000** |
| **CM1** | **4.400.000** | **4.400.000** |
| Marketing | 1.200.000 | 1.200.000 |
| **CM2** | **3.200.000** | **3.200.000** |
| Simplified operating result | **−400.000** | **−400.000** |

Ở alternate: \(5,4m-1,0m=4,4m\). **Không được vừa trừ promo khỏi revenue vừa trừ lần nữa trong cost-to-serve**. Và phải chốt **khuyến mãi nào thật sự là khoản giảm consideration theo chuẩn mực**, không tự chuyển cột chỉ để làm gross margin đẹp hơn.

### 8.3. Actual, allocated, forecast và incremental: bốn nhãn khác

| Loại số liệu | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| **Actual directly incurred** | Phí processor trên captured GMV, ticket support có bằng chứng | Chi phí có chứng từ/driver thực |
| **Allocated management cost** | Phân 160k cost hủy lên 12 completed bookings | Dùng cho bình quân, không biến thành direct cost của từng booking |
| **Forecast / scenario** | 14 completed giữ unit economics không đổi | Phép giả định, không phải realized P&L |
| **Incremental causal cost/benefit** | Chi phí tạo thêm một completed booking nhờ campaign | Cần causal design/holdout và chi phí tăng thêm |

Nếu chi phí processor đã được payment gateway **trừ net khỏi settlement**, tránh ghi giảm cash lần thứ hai và vẫn đảm bảo chi phí được phản ánh **một lần** trong profitability ledger.

## 9. Thực hành Python: xây profitability waterfall minh bạch

Các ô dưới đây dùng **pandas, NumPy, matplotlib**, tự tạo dữ liệu. Chạy **theo thứ tự** khi thực hành. Mọi assertion là kết quả dự kiến của số liệu giả định, chưa được xác nhận bằng việc chạy mã trong lượt viết Markdown này.

### Ô 1 — Contract, thời gian và chi phí đơn vị

~~~python
import numpy as np
import pandas as pd

AS_OF = pd.Timestamp("2027-01-05T00:00:00Z")
START_AT = pd.Timestamp("2026-11-01T00:00:00Z")
MODEL_VERSION = "agent_unit_economics_gm_cm1_cm2_v1"

PLATFORM_FEE_BPS = 1_500  # 15%
PROCESSOR_BPS = 200        # 2%

INFRA_VND_PER_COMPLETED = 20_000
SUPPORT_VND_PER_COMPLETED = 50_000
RISK_VND_PER_COMPLETED = 20_000
PROMO_VND_PER_COMPLETED = 50_000
CANCEL_HANDLING_VND = 80_000

def basis_points_fee(amount_vnd, bps):
    """Bộ dữ liệu dựng có phí nguyên VND chính xác."""
    x = int(amount_vnd) * int(bps)
    if x % 10_000 != 0:
        raise ValueError("Demo yêu cầu chia hết VND")
    return x // 10_000

assert PLATFORM_FEE_BPS == 1_500
assert PROCESSOR_BPS == 200
assert AS_OF > START_AT
assert AS_OF.tzinfo is not None

print("Metric contract:", MODEL_VERSION)
print("Snapshot:", AS_OF)
~~~

Với số liệu tiền thật, nên lưu integer theo đơn vị tiền nhỏ nhất hoặc `Decimal`, chốt rounding theo từng giao dịch rồi mới tổng hợp; **không dùng float cho sổ tiền**. Phần giá trị chia ở Python để hiển thị tỷ lệ mới có thể dùng float với độ chính xác phù hợp.

### Ô 2 — Tạo 12 fulfilled và 2 cancelled bookings

~~~python
booking_specs = [
    # id, user, month, status, value in VND
    ("D01", "u01", "2026-11", "fulfilled", 2_000_000),
    ("D02", "u02", "2026-11", "fulfilled", 3_000_000),
    ("D03", "u03", "2026-11", "fulfilled", 4_000_000),
    ("D04", "u04", "2026-11", "fulfilled", 2_000_000),
    ("D05", "u05", "2026-11", "fulfilled", 5_000_000),
    ("D06", "u06", "2026-11", "fulfilled", 3_000_000),
    ("D07", "u07", "2026-11", "fulfilled", 6_000_000),
    ("D08", "u08", "2026-11", "fulfilled", 5_000_000),

    ("D09", "u09", "2026-12", "fulfilled", 4_000_000),
    ("D10", "u10", "2026-12", "fulfilled", 6_000_000),
    ("D11", "u01", "2026-12", "fulfilled", 4_000_000),
    ("D12", "u03", "2026-12", "fulfilled", 4_000_000),

    ("C13", "u11", "2026-11",
     "cancelled_before_capture", 2_000_000),
    ("C14", "u12", "2026-12",
     "cancelled_before_capture", 3_000_000),
]

bookings = pd.DataFrame(
    booking_specs,
    columns=[
        "booking_id", "user_id",
        "period", "status", "face_value_vnd",
    ]
)
bookings["booking_at_utc"] = pd.to_datetime(
    bookings["period"] + "-15", utc=True
)

assert len(bookings) == 14
assert bookings["booking_id"].is_unique
assert bookings["user_id"].nunique() == 12
assert bookings["face_value_vnd"].sum() == 53_000_000
assert bookings["booking_at_utc"].ge(START_AT).all()
assert bookings["booking_at_utc"].lt(AS_OF).all()

print(bookings.to_string(index=False))
~~~

Trong bài, accepted month và fulfillment/cancellation month **tình cờ trùng**, nên tạo `period` trực tiếp. Ở sản phẩm thật phải có **booked_at, cancelled_at, fulfilled_at** riêng, không đổi nghĩa một cột khi làm báo cáo theo tháng.

### Ô 3 — Lọc đúng completed/cancelled và kiểm tra mẫu số

~~~python
completed = bookings.loc[
    bookings["status"].eq("fulfilled")
].copy()
cancelled = bookings.loc[
    bookings["status"].eq("cancelled_before_capture")
].copy()

assert len(completed) == 12
assert len(cancelled) == 2
assert completed["booking_id"].is_unique
assert cancelled["booking_id"].is_unique
assert completed["user_id"].nunique() == 10
assert bookings["user_id"].nunique() == 12

completed_gmv = int(completed["face_value_vnd"].sum())
cancelled_value = int(cancelled["face_value_vnd"].sum())
accepted_value = int(bookings["face_value_vnd"].sum())

assert completed_gmv == 48_000_000
assert cancelled_value == 5_000_000
assert accepted_value == 53_000_000
assert completed_gmv + cancelled_value == accepted_value
assert np.isclose(len(cancelled) / len(bookings), 2 / 14)
assert np.isclose(cancelled_value / accepted_value, 5 / 53)

print({
    "accepted_bookings": len(bookings),
    "completed_bookings": len(completed),
    "cancelled_bookings": len(cancelled),
    "completed_gmv_vnd": completed_gmv,
    "accepted_value_vnd": accepted_value,
})
~~~

Nếu dùng **14 accepted bookings** làm denominator của completed revenue/order, ta đang đo **revenue per accepted booking**, không phải revenue per fulfilled booking. Cả hai có thể hữu ích nhưng **không thể thay tên cho nhau**.

### Ô 4 — Tính platform fee và hai dòng cost of revenue cho từng đơn

~~~python
completed["platform_revenue_vnd"] = (
    completed["face_value_vnd"].map(
        lambda amount: basis_points_fee(
            amount, PLATFORM_FEE_BPS
        )
    )
)
completed["processor_fee_vnd"] = (
    completed["face_value_vnd"].map(
        lambda amount: basis_points_fee(
            amount, PROCESSOR_BPS
        )
    )
)
completed["transaction_infra_vnd"] = (
    INFRA_VND_PER_COMPLETED
)
completed["cost_of_revenue_vnd"] = (
    completed["processor_fee_vnd"]
    + completed["transaction_infra_vnd"]
)
completed["gross_profit_vnd"] = (
    completed["platform_revenue_vnd"]
    - completed["cost_of_revenue_vnd"]
)

assert int(completed["platform_revenue_vnd"].sum()) == (
    7_200_000
)
assert int(completed["processor_fee_vnd"].sum()) == (
    960_000
)
assert int(completed["transaction_infra_vnd"].sum()) == (
    240_000
)
assert int(completed["cost_of_revenue_vnd"].sum()) == (
    1_200_000
)
assert int(completed["gross_profit_vnd"].sum()) == (
    6_000_000
)
assert completed["gross_profit_vnd"].gt(0).all()

print(completed[[
    "booking_id", "face_value_vnd",
    "platform_revenue_vnd", "cost_of_revenue_vnd",
    "gross_profit_vnd",
]].to_string(index=False))
~~~

Chỉ số `gross_profit_vnd` ở đây dùng **CoR quản trị đã định nghĩa**. Nếu ở dữ liệu thật support/trust cost được phân vào cost of revenue theo policy kế toán, gross profit sẽ khác, nhưng **phải giữ nguyên tổng chi phí sau khi chuyển loại**, không trừ hai lần.

### Ô 5 — Gross margin đúng mẫu số revenue

~~~python
fee_revenue = int(
    completed["platform_revenue_vnd"].sum()
)
cor = int(completed["cost_of_revenue_vnd"].sum())
gross_profit = int(completed["gross_profit_vnd"].sum())

gross_margin = gross_profit / fee_revenue
gross_profit_as_gmv_share = gross_profit / completed_gmv

assert fee_revenue == 7_200_000
assert cor == 1_200_000
assert gross_profit == 6_000_000
assert np.isclose(gross_margin, 5/6)
assert np.isclose(gross_profit_as_gmv_share, 0.125)
assert not np.isclose(
    gross_margin, gross_profit_as_gmv_share
)

print("Gross margin on REVENUE:", f"{gross_margin:.2%}")
print("Gross profit / GMV (different metric):",
      f"{gross_profit_as_gmv_share:.2%}")
~~~

**83,33% và 12,50%** đều có thể là tỷ số đúng nhưng mẫu số khác nhau. Một biểu đồ mang tên “gross margin” mà không nêu mẫu số khiến quyết định pricing hoặc so đối thủ dễ sai.

### Ô 6 — Tính chi phí phục vụ trên từng completed booking

~~~python
completed["support_cost_vnd"] = (
    SUPPORT_VND_PER_COMPLETED
)
completed["risk_cost_vnd"] = RISK_VND_PER_COMPLETED
completed["platform_promo_vnd"] = (
    PROMO_VND_PER_COMPLETED
)
completed["direct_service_costs_vnd"] = (
    completed["support_cost_vnd"]
    + completed["risk_cost_vnd"]
    + completed["platform_promo_vnd"]
)
completed["cm_before_cancellation_vnd"] = (
    completed["gross_profit_vnd"]
    - completed["direct_service_costs_vnd"]
)

assert int(completed["support_cost_vnd"].sum()) == (
    600_000
)
assert int(completed["risk_cost_vnd"].sum()) == 240_000
assert int(completed["platform_promo_vnd"].sum()) == (
    600_000
)
assert int(
    completed["direct_service_costs_vnd"].sum()
) == 1_440_000
assert int(
    completed["cm_before_cancellation_vnd"].sum()
) == 4_560_000

print(completed[[
    "booking_id", "gross_profit_vnd",
    "direct_service_costs_vnd",
    "cm_before_cancellation_vnd",
]].to_string(index=False))
~~~

**4,56m** ở đây là *contribution của completed bookings trước khi gộp cancellation handling*. Nó **không phải CM1 của toàn scope** vì **hai đơn hủy** có chi phí chưa được đưa vào bảng `completed`.

### Ô 7 — Chi phí hai booking hủy, không gán revenue giả

~~~python
cancelled["cancellation_handling_vnd"] = (
    CANCEL_HANDLING_VND
)
cancelled["platform_revenue_vnd"] = 0
cancelled["processor_fee_vnd"] = 0

cancel_handling_total = int(
    cancelled["cancellation_handling_vnd"].sum()
)

assert len(cancelled) == 2
assert cancel_handling_total == 160_000
assert cancelled["platform_revenue_vnd"].eq(0).all()
assert cancelled["processor_fee_vnd"].eq(0).all()
assert completed["booking_id"].isin(
    cancelled["booking_id"]
).sum() == 0

print(cancelled[[
    "booking_id", "face_value_vnd",
    "cancellation_handling_vnd",
]].to_string(index=False))
~~~

Với dữ liệu sản phẩm thực, booking hủy **sau khi capture tiền** có thể tạo **processor fee không hoàn, phí refund, chargeback** và chi phí chăm sóc khác. Cần lấy **cost event thực**, không mặc định hủy luôn bằng zero payment fee như bộ demo.

### Ô 8 — Tính CM1 toàn scope và margin

~~~python
support_total = int(
    completed["support_cost_vnd"].sum()
)
risk_total = int(
    completed["risk_cost_vnd"].sum()
)
promo_total = int(
    completed["platform_promo_vnd"].sum()
)

cm1 = (
    gross_profit
    - support_total
    - risk_total
    - promo_total
    - cancel_handling_total
)
cm1_margin = cm1 / fee_revenue

assert (support_total, risk_total, promo_total) == (
    600_000, 240_000, 600_000
)
assert cancel_handling_total == 160_000
assert cm1 == 4_400_000
assert np.isclose(cm1_margin, 4_400_000 / 7_200_000)

completed_cm_before_cancel = int(
    completed["cm_before_cancellation_vnd"].sum()
)
assert completed_cm_before_cancel == 4_560_000
assert cm1 == (
    completed_cm_before_cancel - cancel_handling_total
)

print("Gross profit:", gross_profit)
print("CM1 after all cost-to-serve:", cm1)
print("CM1 margin on revenue:", f"{cm1_margin:.2%}")
~~~

Nếu bỏ hai đơn hủy khỏi **mọi bảng** từ đầu, CM1 dễ bị báo sai thành **4,56m**. Vì hủy không tạo realized commission nhưng vẫn tiêu tốn hỗ trợ, **cost attribution phải giữ cả lifecycle không chuyển đổi**.

### Ô 9 — Chi phí marketing và fixed overhead theo tháng

~~~python
period_costs = pd.DataFrame({
    "period": ["2026-11", "2026-12"],
    "marketing_spend_vnd": [800_000, 400_000],
    "fixed_overhead_vnd": [2_400_000, 1_200_000],
})

assert period_costs["period"].is_unique
assert period_costs["marketing_spend_vnd"].sum() == (
    1_200_000
)
assert period_costs["fixed_overhead_vnd"].sum() == (
    3_600_000
)

marketing_total = int(
    period_costs["marketing_spend_vnd"].sum()
)
fixed_total = int(
    period_costs["fixed_overhead_vnd"].sum()
)

cm2 = cm1 - marketing_total
simplified_operating_result = cm2 - fixed_total

assert cm2 == 3_200_000
assert simplified_operating_result == -400_000
assert np.isclose(cm2 / fee_revenue, 4/9)
assert np.isclose(
    simplified_operating_result / fee_revenue,
    -1/18
)

print({
    "gross_profit": gross_profit,
    "cm1": cm1,
    "cm2": cm2,
    "operating_result": simplified_operating_result,
})
~~~

**Marketing và fixed overhead đều được ghi ở cấp tháng**. Không nối `period_costs` trực tiếp với 8 completed bookings tháng 11 rồi `SUM(marketing_spend_vnd)`: 800.000 VND sẽ bị nhân tám lần.
### Ô 10 — Tổng hợp completed booking theo tháng trước khi join chi phí kỳ

~~~python
fulfilled_monthly = (
    completed.groupby("period")
    .agg(
        completed_bookings=("booking_id", "nunique"),
        completed_gmv_vnd=("face_value_vnd", "sum"),
        platform_revenue_vnd=("platform_revenue_vnd", "sum"),
        processor_fee_vnd=("processor_fee_vnd", "sum"),
        infrastructure_vnd=("transaction_infra_vnd", "sum"),
        cost_of_revenue_vnd=("cost_of_revenue_vnd", "sum"),
        gross_profit_vnd=("gross_profit_vnd", "sum"),
        support_vnd=("support_cost_vnd", "sum"),
        risk_vnd=("risk_cost_vnd", "sum"),
        promo_vnd=("platform_promo_vnd", "sum"),
    )
    .sort_index()
)

cancelled_monthly = (
    cancelled.groupby("period")
    .agg(
        cancelled_bookings=("booking_id", "nunique"),
        cancelled_face_value_vnd=("face_value_vnd", "sum"),
        cancellation_handling_vnd=(
            "cancellation_handling_vnd", "sum"
        ),
    )
)

month_bridge = (
    fulfilled_monthly
    .merge(
        cancelled_monthly,
        left_index=True, right_index=True,
        how="outer", validate="one_to_one",
    )
    .merge(
        period_costs.set_index("period"),
        left_index=True, right_index=True,
        how="left", validate="one_to_one",
    )
    .fillna(0)
    .sort_index()
)

assert month_bridge.index.tolist() == [
    "2026-11", "2026-12"
]
assert month_bridge["completed_bookings"].tolist() == [
    8, 4
]
assert month_bridge["completed_gmv_vnd"].tolist() == [
    30_000_000, 18_000_000
]
assert month_bridge["cancelled_bookings"].tolist() == [
    1, 1
]
assert month_bridge["cancelled_face_value_vnd"].tolist() == [
    2_000_000, 3_000_000
]
assert month_bridge["platform_revenue_vnd"].tolist() == [
    4_500_000, 2_700_000
]

print(month_bridge.to_string())
~~~

Sau khi đưa **bookings**, **cancelled cost** và **monthly marketing/fixed** về đúng **một hàng/tháng**, mới join để dựng báo cáo tháng. Nếu có nhiều cancellation event/booking thật, cần dedupe đúng `cancel_event_id` và xử lý partial cancellation theo delta.

### Ô 11 — Tính gross profit, CM1, CM2 và operating result theo tháng

~~~python
month_bridge["cm1_vnd"] = (
    month_bridge["gross_profit_vnd"]
    - month_bridge["support_vnd"]
    - month_bridge["risk_vnd"]
    - month_bridge["promo_vnd"]
    - month_bridge["cancellation_handling_vnd"]
)
month_bridge["cm2_vnd"] = (
    month_bridge["cm1_vnd"]
    - month_bridge["marketing_spend_vnd"]
)
month_bridge["simplified_operating_result_vnd"] = (
    month_bridge["cm2_vnd"]
    - month_bridge["fixed_overhead_vnd"]
)

month_bridge["gross_margin"] = (
    month_bridge["gross_profit_vnd"]
    / month_bridge["platform_revenue_vnd"]
)
month_bridge["cm1_margin"] = (
    month_bridge["cm1_vnd"]
    / month_bridge["platform_revenue_vnd"]
)
month_bridge["cm2_margin"] = (
    month_bridge["cm2_vnd"]
    / month_bridge["platform_revenue_vnd"]
)

assert month_bridge["cost_of_revenue_vnd"].tolist() == [
    760_000, 440_000
]
assert month_bridge["gross_profit_vnd"].tolist() == [
    3_740_000, 2_260_000
]
assert month_bridge["cm1_vnd"].tolist() == [
    2_700_000, 1_700_000
]
assert month_bridge["cm2_vnd"].tolist() == [
    1_900_000, 1_300_000
]
assert month_bridge[
    "simplified_operating_result_vnd"
].tolist() == [-500_000, 100_000]

assert int(
    month_bridge["gross_profit_vnd"].sum()
) == gross_profit
assert int(
    month_bridge["cm1_vnd"].sum()
) == cm1
assert int(
    month_bridge["cm2_vnd"].sum()
) == cm2
assert int(
    month_bridge["simplified_operating_result_vnd"].sum()
) == simplified_operating_result

print(month_bridge[[
    "completed_gmv_vnd",
    "platform_revenue_vnd", "gross_profit_vnd",
    "cm1_vnd", "cm2_vnd",
    "simplified_operating_result_vnd",
]].to_string())
~~~

Điểm cần kiểm tra: **CM1 tháng November=2,7m**, December=1,7m; **CM2 tháng November=1,9m**, December=1,3m. Hai tháng đều có CM2 dương, nhưng chỉ December có **simplified operating result dương** sau fixed overhead giả định.

### Ô 12 — Đơn vị tính và phân biệt buyer, accepted, completed

~~~python
n_completed = len(completed)
n_accepted = len(bookings)
n_completed_buyers = (
    completed["user_id"].nunique()
)

unit_summary = {
    "gmv_per_completed_vnd":
        completed_gmv / n_completed,
    "revenue_per_completed_vnd":
        fee_revenue / n_completed,
    "cost_of_revenue_per_completed_vnd":
        cor / n_completed,
    "gross_profit_per_completed_vnd":
        gross_profit / n_completed,
    "cm1_per_completed_vnd":
        cm1 / n_completed,
    "cm2_per_completed_vnd":
        cm2 / n_completed,
    "marketing_per_completed_vnd":
        marketing_total / n_completed,
    "marketing_per_completed_buyer_vnd":
        marketing_total / n_completed_buyers,
    "cancellation_cost_per_completed_vnd":
        cancel_handling_total / n_completed,
    "cancellation_cost_per_accepted_vnd":
        cancel_handling_total / n_accepted,
}

assert n_completed == 12
assert n_accepted == 14
assert n_completed_buyers == 10
assert np.isclose(
    unit_summary["gmv_per_completed_vnd"], 4_000_000
)
assert np.isclose(
    unit_summary["revenue_per_completed_vnd"], 600_000
)
assert np.isclose(
    unit_summary["gross_profit_per_completed_vnd"], 500_000
)
assert np.isclose(
    unit_summary["cm1_per_completed_vnd"],
    4_400_000 / 12
)
assert np.isclose(
    unit_summary["cm2_per_completed_vnd"],
    3_200_000 / 12
)
assert np.isclose(
    unit_summary["marketing_per_completed_vnd"], 100_000
)
assert np.isclose(
    unit_summary["marketing_per_completed_buyer_vnd"],
    120_000
)

print(pd.Series(unit_summary).round(2).to_string())
~~~

Marketing **100.000 VND/completed booking** và **120.000 VND/distinct completed buyer** chỉ là **cost allocation ratios**. Chúng **không phải CAC**, vì u01/u03 lặp lại, chưa biết ai là new customer, marketing có thể tác động tới người không chuyển đổi và còn chi phí acquiring khác.

### Ô 13 — Chứng minh join fanout làm phình marketing và overhead

~~~python
# Sai: đính chi phí toàn tháng lên từng order rồi SUM cost.
wrong_order_join = completed.merge(
    period_costs,
    on="period",
    how="left",
    validate="many_to_one",
)

wrong_marketing_sum = int(
    wrong_order_join["marketing_spend_vnd"].sum()
)
wrong_fixed_sum = int(
    wrong_order_join["fixed_overhead_vnd"].sum()
)
correct_marketing_sum = marketing_total
correct_fixed_sum = fixed_total

assert len(wrong_order_join) == 12
assert wrong_marketing_sum == 8_000_000
assert wrong_fixed_sum == 24_000_000
assert correct_marketing_sum == 1_200_000
assert correct_fixed_sum == 3_600_000

# 8 completed Nov * 800k + 4 Dec * 400k
assert wrong_marketing_sum == (
    8 * 800_000 + 4 * 400_000
)
assert wrong_fixed_sum == (
    8 * 2_400_000 + 4 * 1_200_000
)

print({
    "INCORRECT_MARKETING": wrong_marketing_sum,
    "CORRECT_MARKETING": correct_marketing_sum,
    "INCORRECT_FIXED": wrong_fixed_sum,
    "CORRECT_FIXED": correct_fixed_sum,
})
~~~

**Không dùng `SUM(DISTINCT marketing_spend_vnd)` để sửa join**, vì hai tháng hoặc hai campaign có thể có **cùng số tiền chi tiêu hợp lệ**. Cách đúng là **tổng hợp mỗi nguồn về grain chung**, giữ period spend đúng một lần.

### Ô 14 — Đổi cách trình bày promotion, không trừ hai lần

~~~python
# Managerial alternative:
# Chuyển 600k platform-funded promos sang contra-revenue.
# Không thay cash, underlying booking hoặc cost phát sinh.
net_revenue_with_contra_promo = (
    fee_revenue - promo_total
)
gross_profit_after_reclass = (
    net_revenue_with_contra_promo - cor
)

# Promo không được trừ lần thứ hai trong cost-to-serve.
cost_to_serve_without_promo = (
    support_total
    + risk_total
    + cancel_handling_total
)
cm1_alternate = (
    gross_profit_after_reclass
    - cost_to_serve_without_promo
)
cm2_alternate = cm1_alternate - marketing_total
operating_alternate = cm2_alternate - fixed_total

assert net_revenue_with_contra_promo == 6_600_000
assert gross_profit_after_reclass == 5_400_000
assert np.isclose(
    gross_profit_after_reclass
    / net_revenue_with_contra_promo,
    5_400_000 / 6_600_000,
)
assert cm1_alternate == cm1 == 4_400_000
assert cm2_alternate == cm2 == 3_200_000
assert operating_alternate == (
    simplified_operating_result
)

print({
    "base_gross_margin": gross_margin,
    "reclassified_gross_margin":
        gross_profit_after_reclass
        / net_revenue_with_contra_promo,
    "cm2_after_reclass": cm2_alternate,
})
~~~

Một thay đổi **khoản mục kế toán/trình bày** có thể làm **reported revenue và gross margin đổi** mà không thay cash economics. Bài không khẳng định promo thực tế **phải** là contra-revenue; cách xử lý phụ thuộc đối tượng nhận ưu đãi, hợp đồng và chính sách Finance.

### Ô 15 — Điểm hòa vốn với giả định unit economics giữ nguyên

~~~python
unit_cm2 = cm2 / n_completed

# Chỉ minh họa: giả định unit_cm2 không đổi khi scale.
needed_completed = int(
    np.ceil(fixed_total / unit_cm2)
)
scenario_completed = 14
scenario_cm2 = unit_cm2 * scenario_completed
scenario_operating = scenario_cm2 - fixed_total

assert np.isclose(unit_cm2, 3_200_000 / 12)
assert needed_completed == 14
assert np.isclose(
    scenario_operating,
    133_333.33333333302,
    atol=0.01,
)
assert scenario_operating > 0

print("Base completed:", n_completed)
print("CM2 per completed booking:", unit_cm2)
print("Completed needed (simple scenario):",
      needed_completed)
print("Result at 14 completed:", round(scenario_operating))
~~~

**Break-even dự báo không phải kết quả đã xảy ra.** Để có thêm hai completed bookings, marketing budget, take rate, đối tác, staffing và tỷ lệ hủy có thể thay đổi. Với bước nhảy fixed capacity, phép chia tuyến tính không còn đúng.

### Ô 16 — Sensitivity theo support, promo, fee rate và processor fee

~~~python
scenario_rows = []

def economic_scenario(
    name,
    extra_support_per_booking=0,
    extra_promo_per_booking=0,
    platform_fee_bps=PLATFORM_FEE_BPS,
    processor_fee_bps=PROCESSOR_BPS,
):
    scenario_revenue = sum(
        basis_points_fee(g, platform_fee_bps)
        for g in completed["face_value_vnd"]
    )
    scenario_processor = sum(
        basis_points_fee(g, processor_fee_bps)
        for g in completed["face_value_vnd"]
    )
    scenario_cm2 = (
        scenario_revenue
        - scenario_processor
        - int(completed["transaction_infra_vnd"].sum())
        - support_total
        - extra_support_per_booking * n_completed
        - risk_total
        - promo_total
        - extra_promo_per_booking * n_completed
        - cancel_handling_total
        - marketing_total
    )
    return {
        "scenario": name,
        "cm2_vnd": scenario_cm2,
        "operating_result_vnd": scenario_cm2 - fixed_total,
    }

scenario_rows = [
    economic_scenario("base"),
    economic_scenario(
        "support_plus_25k",
        extra_support_per_booking=25_000,
    ),
    economic_scenario(
        "promo_plus_50k",
        extra_promo_per_booking=50_000,
    ),
    economic_scenario(
        "take_rate_14pct",
        platform_fee_bps=1_400,
    ),
    economic_scenario(
        "processor_fee_2_5pct",
        processor_fee_bps=250,
    ),
]
sensitivity = pd.DataFrame(scenario_rows)

assert sensitivity["cm2_vnd"].tolist() == [
    3_200_000, 2_900_000, 2_600_000,
    2_720_000, 2_960_000,
]
assert sensitivity["operating_result_vnd"].tolist() == [
    -400_000, -700_000, -1_000_000,
    -880_000, -640_000,
]

print(sensitivity.to_string(index=False))
~~~

Đây là **one-factor-at-a-time scenario**: giữ mọi yếu tố khác không đổi. Trong thực tế, phí nền tảng có thể ảnh hưởng **khả năng chuyển đổi, giá booking, take rate negotiated**, còn tăng promo có thể thay **demand**, nên thay một input không đủ suy tác động thật. Dùng kịch bản để xác định **đòn bẩy đáng kiểm chứng**, không thay causal test.

### Ô 17 — Thiếu chi phí hủy làm CM1 sai như thế nào?

~~~python
# Lỗi nguồn phổ biến: chỉ lấy bảng fulfilled rồi báo CM1,
# khiến cancellation handling expense bị thiếu hoàn toàn.
cm1_if_cancellations_missing = int(
    completed["cm_before_cancellation_vnd"].sum()
)
cm2_if_cancellations_missing = (
    cm1_if_cancellations_missing - marketing_total
)
operating_if_cancellations_missing = (
    cm2_if_cancellations_missing - fixed_total
)

assert cm1_if_cancellations_missing == 4_560_000
assert cm1_if_cancellations_missing - cm1 == 160_000
assert cm2_if_cancellations_missing == 3_360_000
assert operating_if_cancellations_missing == -240_000
assert operating_if_cancellations_missing > (
    simplified_operating_result
)

# Cột event_id/booking_id từ nguồn thực cần có watermark
# và reconciliation trước khi "finalize" báo cáo tháng.
print({
    "incorrect_cm1_missing_cancel_cost":
        cm1_if_cancellations_missing,
    "correct_cm1_all_scope": cm1,
    "incorrect_operating_result":
        operating_if_cancellations_missing,
    "correct_operating_result":
        simplified_operating_result,
})
~~~

Sai lệch **160.000 VND** bằng đúng chi phí hai booking hủy. Đây là vấn đề **coverage của bảng chi phí**, không phải tăng hiệu quả thật. Nếu event chi phí hủy đến warehouse muộn hoặc bị ghi vào tháng sau, phải có **backfill policy** và ghi chú snapshot.

### Ô 18 — Vẽ waterfall và bảng bàn giao quản trị

~~~python
import matplotlib.pyplot as plt

stages = pd.Series({
    "Platform fee revenue": fee_revenue,
    "Gross profit": gross_profit,
    "CM1 after cost-to-serve": cm1,
    "CM2 after marketing": cm2,
    "After fixed overhead": simplified_operating_result,
})
assert stages.tolist() == [
    7_200_000, 6_000_000, 4_400_000,
    3_200_000, -400_000
]

fig, ax = plt.subplots(figsize=(10, 5))
bars = ax.bar(
    stages.index,
    stages.to_numpy() / 1_000_000,
)
ax.axhline(0, linewidth=1)
ax.set(
    ylabel="Triệu VND",
    title="Profitability layers — dữ liệu giả định",
)
ax.tick_params(axis="x", rotation=20)
for bar, val in zip(bars, stages):
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        val / 1_000_000,
        f"{val/1_000_000:.2f}m",
        ha="center",
        va="bottom" if val >= 0 else "top",
    )
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version": MODEL_VERSION,
    "as_of_exclusive_utc": str(AS_OF),
    "scope": "completed Nov-Dec; cancellations by period",
    "revenue_policy": "illustrative agent 15 percent",
    "promo_presentation": "managerial expense below gross profit",
    "accepted_bookings": len(bookings),
    "fulfilled_bookings": len(completed),
    "cancelled_bookings": len(cancelled),
    "distinct_completed_buyers": n_completed_buyers,
    "accepted_value_vnd": accepted_value,
    "completed_gmv_vnd": completed_gmv,
    "cancelled_face_vnd": cancelled_value,
    "platform_fee_revenue_vnd": fee_revenue,
    "processor_fee_vnd": int(
        completed["processor_fee_vnd"].sum()
    ),
    "infrastructure_cost_vnd": int(
        completed["transaction_infra_vnd"].sum()
    ),
    "gross_profit_vnd": gross_profit,
    "support_cost_vnd": support_total,
    "risk_cost_vnd": risk_total,
    "platform_promo_vnd": promo_total,
    "cancellation_handling_vnd": cancel_handling_total,
    "cm1_vnd": cm1,
    "marketing_spend_vnd": marketing_total,
    "cm2_vnd": cm2,
    "fixed_overhead_vnd": fixed_total,
    "simplified_operating_result_vnd":
        simplified_operating_result,
    "gross_margin": gross_margin,
    "cm2_margin": cm2 / fee_revenue,
    "cashflow_scope_note":
        "Not a cash-flow or audited financial statement",
}])

assert handoff.shape == (1, 28)
assert handoff.loc[0, "accepted_bookings"] == 14
assert handoff.loc[0, "fulfilled_bookings"] == 12
assert handoff.loc[0, "distinct_completed_buyers"] == 10
assert handoff.loc[0, "platform_fee_revenue_vnd"] == 7_200_000
assert handoff.loc[0, "gross_profit_vnd"] == 6_000_000
assert handoff.loc[0, "cm1_vnd"] == 4_400_000
assert handoff.loc[0, "cm2_vnd"] == 3_200_000
assert handoff.loc[
    0, "simplified_operating_result_vnd"
] == -400_000

print(handoff.round(4).to_string(index=False))
~~~

Bảng bàn giao production cần bổ sung **Finance owner**, hợp đồng principal/agent, revenue recognition trigger, tax/VAT, promo contra-revenue policy, FX, chargeback/refund, actual cost-event IDs, processor settlement fees, support/risk ticket ledger, marketing scope/owner, fixed cost allocation basis, data ingestion watermark, metric/version code và ngày close được duyệt.

## 10. So sánh gross margin và contribution margin: diễn giải cần chính xác

### 10.1. Hai câu hỏi khác nhau

**Gross margin cao có nghĩa gì?** Trong contract bài, phí nền tảng sau các chi phí được phân loại là cost of revenue còn tỷ trọng cao. Nó **không cho biết** sản phẩm đã có đủ tiền trả customer support, trust & safety, vouchers, marketing hay fixed overhead.

**Contribution margin cao có nghĩa gì?** Sau các chi phí vận hành/marketing được xác định cho scope, vẫn còn tiền **đóng góp cho fixed overhead hoặc lợi nhuận**. Nhưng CM1/CM2 chỉ có ý nghĩa khi **phân loại chi phí đồng nhất** và các chi phí biến đổi thiết yếu không bị thiếu.

Hai tỷ lệ cơ bản:

\[
\boxed{
GrossMargin=\frac{GrossProfit}{Revenue},
\qquad
CM2Margin=\frac{CM2}{Revenue}.
}
\]

Trong bài:

\[
GrossMargin=\frac{6{,}0}{7{,}2}
=\boxed{83{,}33\%},
\]

\[
CM2Margin=\frac{3{,}2}{7{,}2}
=\boxed{44{,}44\%}.
\]

Chênh **38,89 điểm phần trăm** không phải một chỉ số “khách hàng kém chất lượng” mà phản ánh **2,8 triệu VND** đã trừ thêm sau gross profit (**1,6m cost-to-serve +1,2m marketing**), với mẫu số fee revenue 7,2m.

### 10.2. Thước đo per order phải đúng population

| Thước đo | Tử số | Mẫu số | Kết quả |
| --- | --- | --- | ---: |
| GMV/fulfilled | 48m | 12 fulfilled | **4,00m VND** |
| Platform fee/fulfilled | 7,2m | 12 fulfilled | **600.000 VND** |
| Gross profit/fulfilled | 6m | 12 fulfilled | **500.000 VND** |
| CM1/fulfilled | 4,4m | 12 fulfilled | **≈366.667 VND** |
| CM2/fulfilled | 3,2m | 12 fulfilled | **≈266.667 VND** |
| Marketing/fulfilled | 1,2m | 12 fulfilled | **100.000 VND** |
| Marketing/completed buyer | 1,2m | 10 buyer duy nhất | **120.000 VND** |
| Cancellation cost/accepted | 160k | 14 accepted | **≈11.429 VND** |

Không lấy average GMV 4m làm mẫu số để báo **CM2 margin** mà không đổi tên. Nếu lấy \(3,2m/48m=6,67\%\), đó là **CM2/GMV**; tỷ số này có thể hữu ích để so với take rate nhưng **không phải CM2 margin trên platform revenue**.

### 10.3. Contribution âm của một booking có phải nên dừng mọi đơn tương tự?

Không thể trả lời chỉ từ số trung bình. Cần tách:

- **Actual incremental processing/service cost** cho đơn đó;
- **Marketing spend đã chìm** (*sunk*) hay còn có thể tránh;
- **Capacity constraint**: thêm một booking có làm phải tuyển thêm support không?
- **Promo có thể tránh/nhắm lại** không?
- **Cancellation/chargeback risk** có phụ thuộc phân khúc?
- **Booking contribution trong nhiều kỳ** nếu user lặp lại, nhưng không tự dùng CLV thiếu dữ liệu.

Khi quyết định nhận thêm một booking, **marginal contribution** có thể khác average CM2 vì marketing/fixed overhead đã phát sinh. Ngược lại, nếu cần chi quảng cáo thêm để tạo booking đó thì incremental cost có thể cao hơn average 100k.

### 10.4. Một “đơn có lãi” không đồng nghĩa “khách hàng có lãi”

Nếu một buyer có ba booking, **marketing acquisition cost ban đầu** có thể chỉ phát sinh một lần, nhưng support và transaction costs phát sinh theo từng booking. Muốn đánh giá **cohort-level CLV**, cần horizon, repeat probability, margin per repeat, retention, cost-to-serve theo thời gian và phương pháp chiết khấu khi phù hợp.

**LTV/CAC > 1** không có ý nghĩa nếu tử số là **GMV** thay vì contribution value hoặc mẫu số “CAC” chỉ lấy marketing chia tổng người mua (bao gồm repeat buyers và nonacquisition spend).

## 11. Cách xây dashboard profitability từ dữ liệu thật

### 11.1. Grain và source-of-truth

| Dữ liệu | Grain đề xuất | Cần kiểm tra |
| --- | --- | --- |
| Booking lifecycle | Một `booking_id`, event changes riêng | Accepted/cancelled/fulfilled, ngày hiệu lực |
| Service fulfillment | Một nghĩa vụ thực hiện/booking | Không ghi revenue từ booked-at nếu policy không cho phép |
| Platform fee ledger | Một khoản earned fee/booking/service | Fee rate, vouchers, tax, commission adjustment |
| Payment processor ledger | Một processor fee transaction | Fee base, refund/chargeback, payout net vs gross |
| Infrastructure/compute ledger | Event driver hoặc usage allocation | Biến đổi theo giao dịch vs fixed reserved capacity |
| Support tickets | Ticket ID/booking ID hoặc work log | Cost per ticket, nhiều ticket/booking, unmatched |
| Trust/risk expense | Cost event hoặc reserve unit | Tránh đếm trùng chargeback và compensation |
| Platform-funded promo | Promo redemption ID/booking ID | Contra-revenue vs expense và funding source |
| Marketing spend | Campaign/day/account | Đối soát total spend, không nhân row join |
| Fixed overhead | Cost center × month | Scope, allocation rules, avoided/fixed cost |
| Report | Unit × period × model/version | Waterfall có thể đối soát từng tầng |

**Một bảng chi phí có thể liên quan nhiều booking**, ví dụ một nhân viên xử lý 20 ticket; phải có **cost allocation rule** minh bạch. Đừng lấy toàn bộ lương team và chia đôi vào các nhóm tự chọn rồi coi là direct variable cost.

### 11.2. Kiểm tra tháng và phân bổ chi phí

Các quy tắc tối thiểu:

- **Revenue recognition** theo thời điểm được Finance chấp thuận, không theo event ingest.
- **Processor fee** nên gắn với giao dịch và ngày phát sinh/ngày kế toán theo policy nhất quán.
- **Customer support** có thể phát sinh **trước/sau fulfillment**, nên nếu dùng fulfillment-cohort cost cần chỉ rõ attribution window.
- **Marketing spend** theo campaign/day là chi phí period; gắn theo cohort chỉ khi có quy tắc cost attribution rõ ràng.
- **Refund/chargeback** có thể xuất hiện sau khi sổ tháng đóng; cần late adjustment/reopening policy.
- **Accepted-but-cancelled bookings** có cost nhưng không revenue; giữ trong cost scope.
- **Fixed allocations** có thể làm segment P&L âm dù incremental economics của segment vẫn dương; không dùng allocation vô điều kiện để đóng cửa một kênh.

### 11.3. Đối soát chi phí theo nguồn, tránh ghi hai lần

Giả sử cost to serve đã gồm **voucher 50.000 VND/order**, đồng thời feed platform revenue đã **net-of-promotion**. Nếu trừ voucher thêm một lần trong CM1 sẽ làm contribution sai thấp **600.000 VND** ở ví dụ. Trường hợp tương tự:

- Payment gateway báo **gross charge + processing fee**, còn bank settlement trả **net after fee**: không trừ fee hai lần.
- Refund ledger và chargeback loss có thể có quan hệ cùng một order: cần loại double recognition.
- Host payout là chuyển phần của chủ nhà trong mô hình **agent**, không mặc nhiên là platform cost of revenue lần thứ hai sau khi revenue đã net.
- Paid media cost được ghi theo ad account và được phân bổ vào channels: tổng phân bổ không được vượt tổng media spend được ghi trong scope.

**Tất cả chi phí phải có lineage tới một nguồn hoặc allocation rule**, đồng thời có **bucket unmatched/unallocated** khi chưa đủ thông tin; không ép dữ liệu cho vừa một tỷ lệ margin đẹp.

## 12. Phân tích độ bất định và hành động dựa trên số liệu

### 12.1. Cỡ mẫu chỉ 12 completed bookings

Một booking 6 triệu đóng góp fee 900k, trong khi booking 2 triệu chỉ 300k. Tính bình quân trên 12 đơn có thể **che mất biến thiên lớn** theo loại chỗ ở và market. Với bộ dựng này không có sampling design đại diện, nên không lấy gross margin 83,33% làm “ước lượng chính xác” cho toàn ngành.

Khi có dữ liệu thật, hãy phân nhóm theo:

- thị trường và loại chỗ ở;
- giá trị booking, độ dài lưu trú;
- nguồn traffic (paid/organic) và mix khách mới/returning;
- tỷ lệ hủy, refund, chargeback;
- chi phí support theo ticket, thủ công/tự động;
- ưu đãi được tài trợ bởi nền tảng hay đối tác;
- tỷ lệ host payout/fee negotiated;
- mùa vụ và điều kiện cung cầu.

**Không gọi sự khác biệt CM2 giữa hai nhóm là tác động của chính sách** nếu không có thiết kế causal hoặc điều chỉnh confounding hợp lý.

### 12.2. Khi nào nên chạy thí nghiệm?

Giả sử đội Growth muốn **tăng trợ giá 50.000 VND mỗi completed booking** để kích cầu. Bảng sensitivity cho thấy nếu **không tăng volume**, CM2 giảm **600.000 VND**. Nhưng chiến dịch có thể tăng conversion/retention. Câu hỏi thực sự:

\[
\boxed{
\text{Incremental contribution}
=
\Delta\text{recognized platform fees}
-\Delta\text{all relevant variable costs}
-\Delta\text{promo spending}.
}
\]

Nếu không randomize hoặc kiểm soát phù hợp, những khách được nhận promo có thể vốn đã định đặt phòng, khiến attributed bookings tăng mà **incremental bookings rất ít**.

Một thử nghiệm phù hợp:

1. Chốt **eligible user population** và điều kiện nhận promo trước treatment.
2. Randomize ở cấp user/account hoặc geo phù hợp, tránh contamination.
3. Primary outcome: **incremental net contribution trong horizon chốt trước**, hoặc order-level outcome khi margin chưa có đủ.
4. Theo dõi guardrails: cancellations, refunds, fraud, support workload và host satisfaction.
5. Chờ đủ thời gian fulfillment/refund maturity trước khi công bố kết luận cuối.
6. Báo effect size/CI, marketing/subsidy cost, sample size/power và trade-off.
7. Phân tích **intent-to-treat**, không chỉ người redeem voucher (redeem có thể là post-treatment).
8. Nếu cần tối ưu acquisition, đo cost/first new buyer và repeat contribution ở horizon dài hơn, không tự gắn CAC vào mọi đơn.

### 12.3. Khi nhận được một con số “biên lợi nhuận âm”, hãy hỏi

- Biên đang tính trên **platform revenue hay GMV**?
- Là **gross margin, CM1 margin, CM2 margin, operating margin** hay một metric khác?
- Đã trừ **những khoản chi phí nào**, có bị double count không?
- Cost và revenue có **cùng period, cohort, booking status** không?
- Fixed overhead đang là **actual cost** hay allocated?
- Có **khuyến mãi của đối tác** bị ghi thành chi phí công ty không?
- Có thiếu cost của **hủy, hoàn, dispute, support** không?
- Báo cáo dùng **data watermark** và snapshot nào, đã có backfill chưa?
- Nếu muốn hành động, thay đổi volume có làm chi phí tăng **tuyến tính** không?

Đây là các câu hỏi giúp chuyển sự khác biệt giữa dashboard Sales, Product và Finance thành một kế hoạch điều tra có thể kiểm chứng.

## 13. Những sai lầm thường gặp

| Lỗi | Hậu quả | Cách đúng |
| --- | --- | --- |
| Lấy GMV 48m làm doanh thu nền tảng agent | Phóng đại revenue, sai margin | Dùng platform fee 7,2m theo contract |
| Gọi profit/GMV là gross margin | Đổi mẫu số mà không đổi tên | GP/platform revenue = 83,33% |
| Gọi gross profit 6m là “lợi nhuận cuối cùng” | Bỏ 2,8m servicing + marketing và 3,6m fixed | Waterfall GP→CM1→CM2→operating |
| Lọc toàn bộ cancellation cost | CM1 sai cao 160k | Giữ cost của 2 booking hủy |
| Coi cost của cancelled là 0 vì revenue=0 | Bỏ support/refund/risk cost | Gắn cost event dù không completed |
| Cộng 800k marketing cho mỗi booking November | Fanout cost 8 lần | Aggregate monthly spend riêng |
| Dùng SUM(DISTINCT marketing spend) để chữa fanout | Có thể xóa chi phí kỳ hợp lệ cùng giá trị | Sửa grain và join |
| Coi marketing/completed booking là CAC | Không phải new customers; bỏ nonconverters | Đo true acquisition cohort/cost |
| Coi CM2/fulfilled là marginal profit | Average gồm allocated cancellation/marketing | Tách actual marginal variable costs |
| Coi fixed overhead/order là cost tăng thêm | Allocated fixed ≠ marginal | Scenario theo capacity và avoidability |
| Trừ promo như contra-revenue và như expense | Double count 600k | Một classification được phê duyệt |
| Trừ host payout lần nữa khi fee revenue đã net | Double count tiền của chủ nhà | Principal/agent và settlement policy |
| So November và December không xét mix | Price, cancellations, marketing/fixed khác | Segmentation và bridge theo cost drivers |
| Coi booking accepted là completed | Revenue và cost denominator sai | Lifecycle/status theo as-of |
| Bỏ processor refunds/chargeback | CM overstated | Cost ledger/cutoff đầy đủ |
| Gộp VND với USD | Số tổng vô nghĩa | Chuẩn hóa currency/FX đúng policy |
| Ghi revenue tại booked_at dù policy fulfillment | Lệch tháng | Finance-approved recognition trigger |
| Bỏ cost late arriving rồi xem CM1 tăng | Tracking/ingestion issue | Watermark và snapshot reconciliation |
| Gọi CM2 dương là LTV/CAC tốt | Chưa có cohort horizon, true CAC | CLV/retention/payback study riêng |
| Gọi difference between segments causal | Selection và confounding | Randomization/counterfactual |
| Chọn chính sách phân loại để gross margin đẹp | Metric shopping | Version, owner, ledger reconciliation |
| Đọc scenario 14 đơn như dự báo chắc chắn | Unit costs và marketing scale phi tuyến | Sensitivity + capacity constraints |

## 14. Bài tập thực hành

**Bài 1 — Đơn vị và phạm vi.** Nêu grain của accepted booking, fulfilled booking, cancellation event, monthly marketing spend và bảng cuối cùng. Tại sao không join tất cả ở order row rồi SUM?

**Bài 2 — GMV và accepted.** Với 14 booking face 53m, 12 completed GMV48m và 2 cancelled face5m, tính cancellation rate theo số booking và theo face value. Vì sao hai tỷ lệ khác?

**Bài 3 — Doanh thu agent.** Giả định platform hưởng fee15% trên GMV completed 48m, tính doanh thu phí. Có được gọi GMV48m là platform revenue không? Điều kiện nào cần Finance duyệt?

**Bài 4 — Cost of revenue.** Tính processor fee2% trên GMV, transaction infrastructure 20k/order và CoR tổng. Tính gross profit và gross margin đúng mẫu số.

**Bài 5 — Cost-to-serve.** Tính support50k, risk20k, promo50k cho 12 completed và cancellation handling80k cho 2 canceled. Từ GP6m, tính CM1.

**Bài 6 — CM2 và operating result.** Nếu marketing tháng 11 là800k, tháng12 là400k, fixed overhead tổng3,6m, hãy tính CM2, CM2 margin và kết quả sau fixed. Lợi nhuận gộp dương có bảo đảm kết quả vận hành dương không?

**Bài 7 — Per-unit economics.** Tính GMV, fee revenue, CoR, GP, CM1 và CM2 trung bình trên **một completed booking**. Chi phí cancellation 160k chia lên 12 completed mang ý nghĩa gì?

**Bài 8 — Buyer khác booking.** D01–D12 có 12 orders nhưng chỉ 10 distinct completed buyers. Tính marketing/booking và marketing/completed buyer. Phép nào là CAC thật?

**Bài 9 — Theo tháng.** Tính revenue/GP/CM1/CM2/operating result cho November và December. Vì sao December completed GMV thấp hơn nhưng simplified operating result dương?

**Bài 10 — Fanout.** Nếu join marketing per month xuống từng order rồi SUM, khoản 800k November và 400k December biến thành tổng bao nhiêu? Nêu cách đúng để sửa.

**Bài 11 — Promo classification.** Nếu chuyển 600k platform-funded promo từ operating expense thành contra-revenue (giả định Finance cho phép), revenue, gross profit, CM1, CM2 và gross margin sẽ đổi thế nào?

**Bài 12 — Break-even.** Với CM2=3,2m từ 12 completed booking và fixed3,6m, tính tối thiểu bao nhiêu completed bookings để hòa vốn nếu unit economics không đổi. Vì sao giả định này dễ sai khi tăng quy mô?

**Bài 13 — Sensitivity.** Tính CM2 và operating result nếu support tăng25k/booking; promo tăng50k/booking; hoặc take rate giảm từ15% còn14%, mỗi kịch bản giữ các yếu tố khác cố định.

**Bài 14 — Cancelled cost bị thiếu.** Nếu bảng cost chỉ giữ fulfilled orders và quên 160k cancellation handling, CM1/CM2/operating result được báo sai bao nhiêu?

**Bài 15 — Incrementality.** Một voucher thêm50k có thể tăng booking conversion. Có thể dựa vào số attributed bookings để khẳng định chương trình tăng contribution không? Đề xuất A/B với outcome/guardrail phù hợp.

**Bài 16 — Báo cáo quản trị.** Viết 7–9 câu cho stakeholder phân biệt GMV, agent revenue, gross profit, CM1, CM2 và operating result; trình bày cost classification, sample size, rủi ro cùng một hành động kiểm định tiếp theo.

### Đáp án tự đối chiếu

1. **Bài 1:** Accepted một `booking_id`; completed lọc theo lifecycle; cancellation mỗi event/booking hủy; marketing **một campaign/month** hoặc month aggregate; final **một month**. Nếu join monthly spend trực tiếp với N bookings rồi SUM, spend bị nhân N lần.
2. **Bài 2:** Hủy theo số \(2/14≈14,29\%\); theo face value \(5/53≈9,43\%\). Face value của đơn hủy nhỏ hơn average completed, nên rate theo value thấp hơn rate theo count.
3. **Bài 3:** Fee revenue \(48m\times15\%=\boxed{7,2m}\). Không gọi GMV48m là platform revenue khi agent chỉ hưởng phí. Finance phải xác nhận principal/agent, performance obligations, service completion, VAT/contra-revenue và treatment chargebacks.
4. **Bài 4:** Processor \(48m\times2\%=960k\); infrastructure \(12\times20k=240k\); CoR **1,2m**. Gross profit \(7,2-1,2=\boxed{6m}\). Gross margin \(6/7,2=\boxed{83,33\%}\), không phải 6/48.
5. **Bài 5:** Support **600k**; risk **240k**; promo **600k**; cancellation handling **160k**. CM1 \(6m-(0,6+0,24+0,6+0,16)m=\boxed{4,4m}\).
6. **Bài 6:** Marketing **1,2m**, CM2 \(4,4-1,2=\boxed{3,2m}\); CM2 margin \(3,2/7,2≈44,44\%\). Sau fixed \(3,2-3,6=\boxed{-0,4m}\). **Không**, GP dương không bảo đảm kết quả sau fixed overhead dương.
7. **Bài 7:** Trên 12 completed: GMV **4m/order**, fee revenue **600k/order**, CoR **100k/order**, GP **500k/order**, CM1 **≈366.667/order**, CM2 **≈266.667/order**. 160k cancellation handling chia completed là **management allocation** của scope, không phải chi phí thực của từng completed order.
8. **Bài 8:** Marketing/fulfilled \(1,2m/12=\boxed{100k}\); marketing/distinct completed buyer \(1,2m/10=\boxed{120k}\). **Không phép nào tự là CAC**, vì chưa có new-customer cohort và tổng acquisition cost/đối tượng không chuyển đổi.
9. **Bài 9:** November fee **4,5m**, GP **3,74m**, CM1 **2,7m**, CM2 **1,9m**, op **−0,5m**. December fee **2,7m**, GP **2,26m**, CM1 **1,7m**, CM2 **1,3m**, op **+0,1m**. December có marketing/fixed thấp hơn, không phải tự chứng minh product profitability tăng vĩnh viễn.
10. **Bài 10:** Sai \(8\times800k+4\times400k=\boxed{8m}\), đúng **1,2m**. Aggregate spend theo month trước và merge vào monthly completed KPIs với `validate="one_to_one"`.
11. **Bài 11:** Revenue **6,6m**; CoR vẫn **1,2m**; GP **5,4m**; gross margin \(5,4/6,6≈\boxed{81,82\%}\). Cost-to-serve còn lại không gồm promo chỉ **1,0m**; CM1 vẫn **4,4m**, CM2 **3,2m**, op **−0,4m**. Không trừ promo hai lần.
12. **Bài 12:** Unit CM2 \(3,2m/12≈266.667\); break-even completed \(\lceil3,6m/266.667\rceil=\boxed{14}\). Có thể sai khi marketing cần tăng, capacity/fixed costs nhảy bậc, GMV/fee mix hoặc cancellations đổi.
13. **Bài 13:** Support +25k/order ⇒ giảm300k, CM2 **2,9m**, operating **−0,7m**. Promo +50k/order ⇒ giảm600k, CM2 **2,6m**, op **−1,0m**. Take rate giảm1 điểm % ×48m ⇒ giảm480k fee, CM2 **2,72m**, op **−0,88m**.
14. **Bài 14:** Thiếu 160k cost hủy ⇒ sai cao **160k**: CM1 báo **4,56m** thay **4,4m**; CM2 **3,36m** thay **3,2m**; op **−0,24m** thay **−0,4m**.
15. **Bài 15:** **Không**. Attributed bookings không phải incremental orders. Randomize eligible users vào voucher/holdout, đo **incremental contribution** từ fee recognized trừ variable service/promo/processing cost, theo dõi cancellations/refunds/support/fraud, báo CI và maturity.
16. **Bài 16:** Ví dụ: “Trong bộ dữ liệu dựng có 14 booking được chấp nhận, tổng face value 53 triệu VND, nhưng hai booking hủy trước capture nên chỉ 12 booking fulfilled, GMV 48 triệu. Theo giả định agent hưởng fee15%, platform revenue là 7,2 triệu, không phải 48 triệu. Processor fee 960 nghìn và transaction infrastructure 240 nghìn tạo cost of revenue 1,2 triệu, nên gross profit còn 6 triệu và gross margin 83,33%. Sau support, trust/risk, trợ giá và xử lý hai đơn hủy tổng 1,6 triệu, CM1 giảm còn 4,4 triệu. Marketing 1,2 triệu làm CM2 còn 3,2 triệu, nhưng fixed overhead 3,6 triệu khiến simplified operating result âm 400 nghìn. Các khoản promo có thể được Finance phân loại khác, nên không so gross margin giữa doanh nghiệp nếu không có metric contract. Bộ ví dụ chỉ có 12 đơn hoàn tất nên cần kiểm tra cost driver và độ bất định trước khi ngoại suy. Trước khi tăng promo, nên thử nghiệm holdout để đo incremental contribution chứ không chỉ xem conversion được attributed.”

## 15. Checklist triển khai profitability và unit economics

### Hợp đồng và nguồn dữ liệu

- [ ] Revenue là **platform fee** hay gross consideration theo đánh giá principal/agent đã duyệt?
- [ ] Có nguồn confirmed/fulfilled/cancelled/partial refunded và effective timestamps.
- [ ] Có hợp đồng fee, discounts, subsidies, VAT/tax và các khoản được giữ hộ.
- [ ] Có bảng cost events đúng transaction IDs, dấu chi phí và currency.
- [ ] Đã chốt cost of revenue, cost-to-serve, marketing và fixed overhead theo **taxonomy nhất quán**.
- [ ] Đã chốt kỳ phân tích theo booking cohort, fulfillment period hay accounting month.
- [ ] Có Finance owner và data owner cho mỗi tầng chi phí.
- [ ] Có retry/duplicate/backfill/late adjustment policy, refund/chargeback maturity và audit trail.
- [ ] Có nguồn chi phí của các booking **không chuyển đổi**, không chỉ completed bookings.
- [ ] Không gọi net cash settlement, host payout hoặc GMV là revenue nếu không có căn cứ.

### Lợi nhuận gộp và lợi nhuận đóng góp

- [ ] Gross profit = recognized revenue − **cost of revenue được định nghĩa**.
- [ ] Gross margin chia cho **revenue**, không mặc định GMV.
- [ ] CM1 trừ đủ support, trust/risk, promo và cancellation handling trong scope.
- [ ] CM2 trừ marketing thực trong scope, không trừ lại chi phí đã có.
- [ ] Chi phí cố định tách riêng trước khi gọi operating result.
- [ ] Promo/discount không bị double count giữa contra-revenue và operating expense.
- [ ] Processor fees không bị double count giữa gross và net settlement.
- [ ] Chi phí của host không bị trừ trùng khi agent revenue đã net theo hợp đồng.
- [ ] Có đối soát per booking và monthly totals với source-of-truth.
- [ ] Không làm tròn từng đơn rồi cộng gây sai tổng VND khi tính fee %.

### Unit economics và quyết định

- [ ] Báo n accepted, n cancelled, n completed, n distinct buyers.
- [ ] Mọi tỷ lệ ghi rõ mẫu số: revenue, GMV, accepted, completed hay buyer.
- [ ] Allocated fixed/marketing cost không được gọi tự động là marginal cost.
- [ ] Marketing/booking không bị gọi thành CAC khi chưa có new customer definition.
- [ ] Có sensitivity theo take rate, GMV, support, promo, cancellations, processor fees.
- [ ] Break-even công bố giả định unit CM2 và fixed capacity không đổi.
- [ ] Không suy CLV/payback từ một cửa sổ ngắn hoặc chỉ từ GMV.
- [ ] Không suy causal impact từ attributed conversions hay segment differences.
- [ ] Nếu đề xuất coupon/retargeting, cần holdout hoặc causal design với **incremental contribution**.
- [ ] Có cảnh báo dữ liệu dựng/n nhỏ và những khoản chi phí/thuế chưa đưa vào.
- [ ] Báo metric version, as-of snapshot, query/code owner và lịch close.

## Ghi nhớ

- **Completed GMV 48m không phải doanh thu nền tảng agent**. Với fee giả định 15%, platform revenue chỉ **7,2m VND**.
- **Gross profit = 6m** sau trừ **960k processor** và **240k transaction infrastructure**; gross margin trên fee revenue **83,33%**.
- **CM1 = 4,4m** sau thêm **600k support + 240k risk + 600k promo + 160k xử lý đơn hủy**.
- **CM2 = 3,2m** sau marketing **1,2m**; CM2 margin **44,44%**.
- Sau fixed overhead **3,6m**, simplified operating result **−400k** dù gross profit và CM2 đều dương.
- Có **14 accepted orders**, **12 fulfilled**, **2 cancelled**, **10 distinct fulfilled buyers**; mẫu số khác tạo chỉ số khác.
- **Chi phí của booking bị hủy không được mất đi** khi lọc revenue trên completed orders.
- **Marketing 100k/completed booking không tự là CAC**; chi phí bình quân không tự là chi phí tăng thêm của đơn mới.
- **Trừ promo khỏi revenue thay vì expense** có thể đổi reported gross margin từ **83,33% xuống 81,82%** nhưng vẫn giữ CM1 **4,4m** và CM2 **3,2m** nếu không đếm hai lần.
- Điểm hòa vốn **14 completed bookings** chỉ có nghĩa trong **kịch bản unit economics, cancellation ratio và fixed overhead không đổi**.
- **Gross margin, CM1, CM2 và kết quả vận hành** trả lời các câu hỏi khác nhau; muốn ra quyết định cần contract, cost driver và phép thử incrementality phù hợp.

Tư duy **“chốt doanh thu nền tảng thay vì GMV → gắn chi phí đúng grain và đúng phân loại → đối soát gross profit → bổ sung support/risk/promo/cancellation cost → trừ marketing ra CM2 → giữ fixed overhead riêng → so mẫu số, sensitivity và incremental contribution → kiểm tra accounting policy với Finance”** giúp người làm DATA_ANALYTICS phân biệt lợi nhuận gộp với lợi nhuận đóng góp sau chi phí phục vụ một cách minh bạch, có thể kiểm chứng và hữu ích cho quyết định kinh doanh.
