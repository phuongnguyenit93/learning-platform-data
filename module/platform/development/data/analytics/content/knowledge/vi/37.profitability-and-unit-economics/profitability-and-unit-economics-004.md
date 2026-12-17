# Tính lợi nhuận đóng góp sau phí thanh toán, vận chuyển và hàng hoàn

> **Chương:** Lợi nhuận và hiệu quả đơn vị  
> **Dịch vụ học tập:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. “Đơn doanh thu 160.000 đồng” có chắc còn lời?

Một đơn đặt thuê trong ứng dụng trung gian có giá thuê gộp **1.000.000 VND**. Sau điều chỉnh giá thuê và phí dịch vụ, nền tảng được hưởng **160.000 VND doanh thu** cho đơn đã phục vụ. Nếu người phân tích chỉ trừ phí xử lý thanh toán rồi ghi “lãi rất tốt”, họ có thể quên:

- Chi phí **vận chuyển lượt giao** phát sinh khi đơn được gửi đi, ngay cả khi khách hoàn trả sau giao.
- Phí xử lý thanh toán có thể tính trên **tiền khách đã trả ban đầu**, không phải doanh thu nền tảng và **không được hoàn lại** sau refund.
- Đơn **hàng hoàn/hoàn trả bất thường** có thể phải chịu **vận chuyển chiều ngược, kiểm định tình trạng tài sản, phí hoàn tiền và hỗ trợ**, dù doanh thu được đảo về 0.
- Đơn hủy **trước khi thu tiền/giao hàng** có cấu trúc chi phí khác hoàn trả **sau giao**.
- Một đơn giữ giao dịch có contribution dương không bảo đảm **cả cohort 100 đơn** dương nếu một số đơn bị trả lại và phá hủy phần biên.

Bài học giải quyết câu hỏi:

> **“Sau khi tính đúng phí thanh toán, vận chuyển và hàng hoàn, lợi nhuận đóng góp trên mỗi đơn đặt, mỗi đơn giao và toàn cohort thực sự là bao nhiêu? Những ngưỡng chi phí/tỷ lệ hoàn nào làm đơn vị kinh tế chuyển từ dương sang âm?”**

**Tất cả đơn hàng, hợp đồng, phí, ngày, tỷ lệ và mô hình trong bài đều là giả định phục vụ học tập, không phải dữ liệu thật hay phương pháp ghi nhận doanh thu bắt buộc của doanh nghiệp nào.**

## 2. Mục tiêu học tập và sản phẩm đầu ra

Sau bài, người học có thể:

1. Phân biệt **giá trị thuê gộp**, **giá trị thuê sau hoàn**, **tiền thu hộ**, **doanh thu nền tảng** và **lợi nhuận đóng góp (contribution margin)**.
2. Phân loại **đơn phục vụ còn hiệu lực**, **hoàn hàng sau giao và hoàn toàn bộ tiền**, **hủy trước capture/giao** đúng bản chất.
3. Tính phí thanh toán theo **số tiền thực capture**, gồm phí theo phần trăm và phí cố định, và xử lý **non-refundable processing fee**.
4. Tách **giao lượt đi**, **nhận hàng hoàn chiều về**, **kiểm định**, **phí refund**, **hỗ trợ** theo nơi phát sinh.
5. Xây **waterfall per-order**, sau đó tổng hợp về order cohort mà **không bỏ đơn âm**.
6. Kiểm tra bất biến **cash capture − refund = partner payout + platform revenue** dưới hợp đồng agent giả định.
7. Tính CM/đơn còn hiệu lực, CM/đơn hoàn hàng, CM trên **placed**, **dispatched** và **retained** với mẫu số ghi rõ.
8. Tính **tỷ lệ hoàn hàng trên đơn đã giao**, ngưỡng hòa vốn theo return rate, ngưỡng chi phí vận chuyển.
9. Phân tích nhạy cảm với **tỷ lệ hàng hoàn, phí cổng thanh toán, phí giao lượt đi, phí thu hồi chiều về**.
10. Phân biệt **contribution trước marketing/fixed costs** với kết quả sau marketing và lãi/lỗ vận hành.
11. Xây pipeline từ order/payment/refund/logistics ledger ở đúng grain, tránh nhân phí khi join.
12. Tái lập bằng **Python/pandas, base R, SQL PostgreSQL**, có bài tập, đáp án, checklist và một decision memo.

## 3. Quy tắc cần chốt trước: “hàng hoàn” không phải mọi lần trả tài sản thuê

Trong mô hình thuê tài sản, **trả tài sản vào cuối thời hạn thuê** là một hoạt động bình thường. Một giao dịch có thể được hoàn tất hợp lệ dù người dùng đã trao trả tài sản cho đối tác.

Trong bài này dùng **ba trạng thái nghiệp vụ cuối cùng không chồng lấn**:

- **RETAINED_SERVICE (70 đơn):** dịch vụ thuê đã hoàn tất, **không bị hoàn toàn bộ tiền**. Khách có thể được **hoàn một phần giá thuê 100.000 VND** do điều chỉnh dịch vụ, nhưng nền tảng vẫn ghi hoa hồng trên giá trị còn lại và phí dịch vụ. Việc trả tài sản thông thường cuối kỳ thuê **do khách/đối tác thực hiện, không tạo chi phí chuyển hoàn cho nền tảng theo hợp đồng giả định**.
- **RETURN_FULL_REFUND (20 đơn):** tài sản đã giao nhưng khách phát hiện lỗi, **trả hàng bất thường**, hủy dịch vụ và được **hoàn đủ cả tiền thuê 1.000.000 + phí dịch vụ 25.000**. Nền tảng phải thu hồi hàng, kiểm tra tình trạng và chịu các phí đã phát sinh. Đó là **hàng hoàn phát sinh chi phí chiều về** trong bài.
- **CANCEL_BEFORE_CAPTURE (10 đơn):** đơn hủy **trước khi thu tiền và trước khi giao**, không phát sinh giao nhận, không có capture/refund, phí giao dịch hay hỗ trợ biến đổi theo các giả định hẹp của ví dụ. **Không đồng nhất** trạng thái này với hàng hoàn.

Việc dùng từ **“đơn giữ giao dịch”** ở đây nói rằng giao dịch kinh tế vẫn còn hiệu lực sau điều chỉnh một phần, **không** có nghĩa người thuê giữ luôn tài sản.

### Vì sao phân biệt bắt buộc?

Một đơn trả tài sản **đúng hạn** không được gán lỗi **RETURN_FULL_REFUND**. Nếu đội phân tích gộp hai trạng thái, tỷ lệ hoàn bất thường sẽ tăng giả, chi phí vận chuyển chiều về sẽ bị hiểu sai và ngưỡng hòa vốn không còn đúng.

Trên hệ thống thật, cần cùng Operations và Finance chốt taxonomy **physical return vs commercial refund vs cancellation**, và ghi nhận cả trạng thái giao hàng và trạng thái tiền tệ.

## 4. Hợp đồng đo lường của bộ dữ liệu giả định

| Thành phần | Quy tắc cố định của ví dụ |
| --- | --- |
| **Cohort order** | **100 order IDs** được tạo trong **[01/11/2026 00:00+07, 08/11/2026 00:00+07)** |
| **Grain** | Một order logic/`order_id`, không phải một user; một user có thể có nhiều order |
| **Dispatch** | 90 order được thu tiền và giao; 10 hủy trước capture/dispatch |
| **Outcome status** | 70 RETAINED_SERVICE; 20 RETURN_FULL_REFUND; 10 CANCEL_BEFORE_CAPTURE |
| **Giao lượt đi** | Các đơn được giao không muộn hơn **10/11/2026** |
| **Window hoàn bất thường** | Các khiếu nại, trả hàng và hoàn đủ được giả định chốt trong vòng **30 ngày sau giao** |
| **Data-as-of** | **15/12/2026 00:00+07**, dữ liệu giao dịch và refunds được giả định đủ hoàn chỉnh |
| **Timezone** | `Asia/Ho_Chi_Minh`; cửa sổ nửa mở `[start,end)` |
| **Đơn vị tiền** | VND nguyên; trong bảng tổng có thể ghi **triệu VND**, luôn nêu đơn vị |
| **Đối tác/nền tảng** | Nền tảng là **agent** của dịch vụ cho thuê giả định; doanh thu được nhận là commission + service fee đủ điều kiện |
| **Payment gateway** | Phí trên **tiền capture**, không hoàn lại khi refund; phí hoàn toàn bộ được tính riêng |
| **Vận chuyển** | Nền tảng chịu giao lượt đi cho mọi đơn dispatched; chỉ đơn RETURN_FULL_REFUND phát sinh pickup ngược bất thường |
| **Giá trị đầu vào** | Mỗi đơn dispatched được capture **1.025.000 VND**: 1 triệu tiền thuê + 25.000 service fee |
| **Phạm vi contribution** | Platform recognized revenue trừ **payment, delivery, reverse pickup, return inspection, refund processing và support** |
| **Ngoài contribution chính** | Acquisition/marketing spend, fixed overhead, thuế và chi phí vốn; xem riêng ở phần sau |

### Giới hạn kế toán

Bài **giả định nền tảng là agent** và ghi doanh thu **chỉ ở đơn giữ giao dịch**; khoản tiền đối tác nhận không phải doanh thu nền tảng. Nếu nền tảng là principal, nghĩa vụ thực hiện, chính sách hoàn tiền, thuế hay trợ giá khác, cách ghi gross/net revenue có thể khác. **Không dùng waterfall học tập để thay thế kết luận kế toán theo hợp đồng thực tế.**

**Sự trưởng thành của dữ liệu là một giả định:** nếu refunds đến muộn hoặc return window dài hơn 30 ngày, snapshot 15/12 có thể chưa đủ và metrics cần restatement. Không “đóng sổ” dựa chỉ trên việc order đã giao.

## 5. Sơ đồ luồng trạng thái: 100 đặt, 90 giao, 20 hoàn bất thường

~~~mermaid
flowchart TD
    A["100 orders placed"] --> B{"Captured & dispatched?"}
    B -->|No| C["10 canceled pre-capture; CM = 0 giả định"]
    B -->|Yes| D["90 captured + dispatched"]
    D --> E{"Final service outcome?"}
    E -->|Retained| F["70 retained; refund 100k rental; platform revenue 160k"]
    E -->|Full return| G["20 full returns; refund 1.025m; revenue 0"]
    F --> H["Payment fee + outbound + support"]
    G --> I["Payment fee + outbound + reverse + inspection + full-refund fee + support"]
    H --> J["Contribution retained = +87.5k/order"]
    I --> K["Contribution returned = -121.5k/order"]
    C --> L["Cohort contribution"]
    J --> L
    K --> L
~~~

Các đẳng thức về số lượng:

\[
\boxed{100=70+20+10}
\]

\[
\boxed{90=70+20}
\]

**Không tính tỷ lệ hàng hoàn \(20/70\)** rồi gọi đó là tỷ lệ return của đơn đã giao, bởi mẫu số 70 chỉ gồm những đơn **không bị hoàn toàn bộ**.

## 6. Một đơn vẫn có giá trị: gross booking, net booking và doanh thu

Đối với một đơn RETAINED_SERVICE:

| Khoản mục | VND | Giải thích |
| --- | ---: | --- |
| Tiền thuê gộp | **1.000.000** | Gross booking value ban đầu |
| Phí dịch vụ thu từ khách | **25.000** | Phần thêm ngoài tiền thuê |
| **Payment capture** | **1.025.000** | Tiền ban đầu thanh toán |
| Hoàn một phần giá thuê | **−100.000** | Refund concession, dịch vụ vẫn hoàn tất |
| **Net rental booking** | **900.000** | 1.000.000 − 100.000 |
| Hoa hồng nền tảng | **135.000** | 15% × 900.000 |
| Phí dịch vụ đủ điều kiện | **25.000** | Không bị hoàn với trạng thái này |
| **Doanh thu nền tảng** | **160.000** | Commission + fee |
| Phải trả đối tác | **765.000** | 900.000 − 135.000 |
| **Tiền từ khách sau refund** | **925.000** | 1.025.000 − 100.000 |

\[
\boxed{925.000=765.000+160.000}.
\]

Lưu ý **phí cổng thanh toán tính trên 1.025.000**, không phải 925.000 sau refund và cũng không chỉ trên 160.000 doanh thu nền tảng trong quy tắc minh họa.

Đối với đơn **RETURN_FULL_REFUND**:

| Khoản mục | VND |
| --- | ---: |
| Capture ban đầu | **1.025.000** |
| Refund tiền thuê | **1.000.000** |
| Refund phí dịch vụ | **25.000** |
| **Tổng refund** | **1.025.000** |
| Net rental booking | **0** |
| Commission/fee được giữ lại và ghi revenue | **0** |
| Partner payout | **0** |
| Tiền thu ròng cuối cùng từ khách | **0** |

Việc revenue bằng 0 **không làm phí thanh toán và giao nhận trước đó bằng 0**. Đây là điểm trung tâm của unit economics có hàng hoàn.

## 7. Phí thanh toán: tính trên capture và theo chính sách không hoàn phí

Giả định cổng thanh toán thu:

- **2% của số tiền đã capture**;
- **2.000 VND phí cố định** trên mỗi capture;
- **không trả lại phí capture** dù sau đó có refund;
- **4.000 VND phí xử lý riêng mỗi lần hoàn toàn bộ** cho trạng thái RETURN_FULL_REFUND;
- **không thu refund fee đối với khoản hoàn một phần 100.000 VND** trên các đơn vẫn giữ giao dịch (chính sách minh họa);
- 10 đơn hủy trước capture **không có phí**; giả định không tính phí authorization riêng.

Do đó, với **mỗi một trong 90 đơn captured**:

\[
\begin{aligned}
F_{\mathrm{capture}}
&=0,02\times1.025.000+2.000\\
&=20.500+2.000\\
&=\boxed{22.500\ \text{VND/order}}.
\end{aligned}
\]

**Tổng phí capture**:

\[
90(22.500)=\boxed{2.025.000\ \text{VND}}.
\]

**Phí xử lý full refund riêng**:

\[
20(4.000)=\boxed{80.000\ \text{VND}}.
\]

Nếu một analyst dùng \(2\%\times160.000=3.200\) làm phí thanh toán cho đơn retained, người ấy đã bỏ qua tiền khách trả cho đối tác mà cổng thanh toán vẫn xử lý. Nếu dùng \(2\%\times925.000+2.000=20.500\), người ấy **tái tính phí trên dòng tiền ròng** dù fee thật được tính lúc capture ban đầu.

**Tài chính thật cần dùng fee ledger/settlement:** các nhà cung cấp có thể có chính sách refund fee, minimum fee, chargeback, tier pricing và VAT khác nhau. Hàm phí ở đây là **một giả định rõ ràng**, không phổ quát.

## 8. Vận chuyển: lượt giao đã chi không tự biến mất khi trả hàng

Giả định logistics:

| Khoản mục | Đơn chịu phí | VND/order | Số order | Tổng VND |
| --- | --- | ---: | ---: | ---: |
| Giao lượt đi (**outbound delivery**) | Mọi đơn dispatched | **40.000** | **90** | **3.600.000** |
| Lấy hàng hoàn bất thường (**reverse pickup**) | Chỉ RETURN_FULL_REFUND | **30.000** | **20** | **600.000** |
| Kiểm định/khử hỏng sau hoàn | Chỉ RETURN_FULL_REFUND | **15.000** | **20** | **300.000** |
| Hỗ trợ khách/đối tác biến đổi | Mọi đơn dispatched | **10.000** | **90** | **900.000** |

Mấu chốt là **chi phí giao lượt đi 40.000 đã phát sinh cho cả đơn trả hàng**. Đơn hoàn bất thường còn phát sinh **chi phí chiều về 30.000** và kiểm định **15.000**, không được dùng dấu âm cho outbound đã chi như thể bưu tá hoàn lại toàn bộ phí.

Đối với đơn hủy trước capture và dispatch, **không có outbound và reverse pickup** theo giả định. Nếu trong hệ thống thật có phí hủy chuyến, điều phối thất bại hay reservation cost, phải bổ sung thành **một dòng phí của canceled orders**; không được áp 0 mặc định.

### Trả tài sản bình thường có phí chiều về không?

Trong ví dụ này, khoản **trả tài sản cuối kỳ thuê hợp lệ** do khách/đối tác chịu theo hợp đồng, nên **không nằm trong chi phí của nền tảng**. Nếu mô hình kinh doanh thật trả phí giao hai chiều **cho mọi đơn thành công**, phải đưa cả hai chiều vào CM retained; ngưỡng hoàn vốn sẽ khác. **Đây là giả định nghiệp vụ quyết định ý nghĩa con số, không phải chi tiết có thể bỏ qua.**

## 9. Contribution per-order: retained +87.500, full return −121.500

### 9.1. RETAINED_SERVICE

| Dòng VND/đơn | Giá trị |
| --- | ---: |
| **Platform revenue** | **+160.000** |
| Phí capture | **−22.500** |
| Giao lượt đi | **−40.000** |
| Hỗ trợ biến đổi | **−10.000** |
| Pickup hàng hoàn bất thường | **0** |
| Kiểm định hàng hoàn | **0** |
| Phí full refund riêng | **0** |
| **Contribution retained** | **+87.500** |

\[
CM_{\mathrm{retained}}
=160.000-22.500-40.000-10.000
=\boxed{+87.500\ \mathrm{VND}}.
\]

### 9.2. RETURN_FULL_REFUND

| Dòng VND/đơn | Giá trị |
| --- | ---: |
| Platform revenue cuối cùng | **0** |
| Phí capture không được hoàn lại | **−22.500** |
| Giao lượt đi đã phát sinh | **−40.000** |
| Thu hồi chiều về | **−30.000** |
| Kiểm định/khử lỗi | **−15.000** |
| Phí full refund | **−4.000** |
| Hỗ trợ biến đổi | **−10.000** |
| **Contribution returned** | **−121.500** |

\[
\begin{aligned}
CM_{\mathrm{return}}
&=0-(22.500+40.000+30.000+15.000+4.000+10.000)\\
&=\boxed{-121.500\ \mathrm{VND}}.
\end{aligned}
\]

### 9.3. CANCEL_BEFORE_CAPTURE

Theo hợp đồng hẹp của ca: revenue 0, capture 0, shipping 0, support 0 → \(\boxed{CM_{\mathrm{preCaptureCancel}}=0}\). **Đó không phải định luật rằng hủy đơn luôn miễn phí.**

**Một lỗi rất tốn kém:** lọc `order_status = 'COMPLETED'` chỉ còn 70 đơn có revenue, rồi báo **87.500 VND lợi nhuận đóng góp/đơn** cho **toàn bộ 100 đơn đặt**. Đó chỉ là **CM trên mỗi đơn retained**, không tính 20 đơn hoàn trả đang có CM **âm**.

## 10. Từ unit economics sang tổng tiền của 100 order

Tách tất cả dòng phí theo **nguồn tạo ra chúng**:

| Metric cohort | 70 retained | 20 full returns | 10 pre-capture canceled | **Tổng VND** |
| --- | ---: | ---: | ---: | ---: |
| Captured customer cash | **71.750.000** | **20.500.000** | 0 | **92.250.000** |
| Refunded amount | **7.000.000** | **20.500.000** | 0 | **27.500.000** |
| **Customer cash sau refund** | **64.750.000** | **0** | 0 | **64.750.000** |
| Partner payout | **53.550.000** | **0** | 0 | **53.550.000** |
| **Platform revenue** | **11.200.000** | **0** | 0 | **11.200.000** |
| Capture fees | **1.575.000** | **450.000** | 0 | **2.025.000** |
| Outbound delivery | **2.800.000** | **800.000** | 0 | **3.600.000** |
| Reverse pickup | 0 | **600.000** | 0 | **600.000** |
| Return inspection | 0 | **300.000** | 0 | **300.000** |
| Full-refund processing fees | 0 | **80.000** | 0 | **80.000** |
| Support variable costs | **700.000** | **200.000** | 0 | **900.000** |
| **Tổng non-marketing variable costs** | **5.075.000** | **2.430.000** | **0** | **7.505.000** |
| **Contribution** | **+6.125.000** | **−2.430.000** | **0** | **+3.695.000** |

Đối soát tiền:

\[
\boxed{92.250.000-27.500.000=64.750.000}.
\]

\[
\boxed{64.750.000=53.550.000+11.200.000}.
\]

Đối soát chi phí:

\[
\boxed{
2.025.000+3.600.000+600.000+300.000+80.000+900.000
=7.505.000.
}
\]

Đối soát contribution:

\[
\boxed{11.200.000-7.505.000=3.695.000}.
\]

\[
\boxed{
70(87.500)+20(-121.500)+10(0)=3.695.000.
}
\]

Hai đường tính **từ dòng tiền** và **từ status unit economics** phải khớp. Nếu không khớp, cần điều tra refund, partner payout, phí cổng thanh toán, phí vận chuyển hoặc sai join.

**Dòng capture/refund là dòng tiền thu hộ, không phải doanh thu của agent.** Không lấy 64,75 triệu tiền thu ròng cộng tiếp vào 11,2 triệu revenue; chúng liên hệ bởi bất biến cash−partner payout=revenue trong ca.
## 11. Ba mẫu số khác nhau cho “đóng góp trên một đơn”

Toàn cohort có **100 đơn đặt**, **90 đơn thu tiền và giao**, **70 đơn giữ giao dịch**, **20 đơn hoàn toàn bộ sau giao**.

| Câu hỏi | Công thức | Giá trị | Ý nghĩa |
| --- | --- | ---: | --- |
| CM trên **mỗi đơn placed** | 3.695.000 / 100 | **36.950 VND** | Đơn vị kinh tế của mọi booking request trong cohort |
| CM trên **mỗi đơn dispatched** | 3.695.000 / 90 | **41.055,56 VND** | Bao gồm đơn hàng hoàn trong các đơn thực sự giao |
| CM toàn cohort chia số **retained** | 3.695.000 / 70 | **52.785,71 VND** | Phép chia tổng ròng để hình dung gánh nặng returns trên số đơn còn revenue |
| CM của **chính 70 retained** trên retained | 6.125.000 / 70 | **87.500 VND** | Contribution của *trạng thái retained*, **loại** tổn thất returned |
| CM trên **một return** | −2.430.000 / 20 | **−121.500 VND** | Chi phí ròng một return sau khi revenue bị đảo về 0 |

**52.785,71 khác 87.500**, dù cả hai cùng chia cho 70: tử số của chỉ số thứ nhất chứa **toàn bộ 100 orders**, còn chỉ số sau **chỉ chứa 70 retained**.

Các định nghĩa không thay thế nhau. Nếu muốn dự báo lợi nhuận trên **mỗi placed order** từ growth funnel, cần dùng **36.950**, không dùng 87.500. Nếu muốn tối ưu chi phí logistics trên **đơn đã giao**, dùng **41.055,56** với đúng mẫu số.

### Không đổi mẫu số sau khi lọc lỗi

Nếu 20 đơn hoàn hàng bị loại trước khi tính tổng contribution, phép tính **sẽ bị nâng từ 3,695 triệu lên 6,125 triệu**, tức **bỏ sót 2,43 triệu chi phí ròng**. Việc báo riêng CM retained có thể hữu ích để phân tích quy trình thành công, nhưng không được dùng nó làm đánh giá tổng danh mục.

## 12. Tỷ lệ hàng hoàn, hủy và hoàn tiền là ba metric khác nhau

| Metric | Tử số | Mẫu số | Kết quả |
| --- | ---: | ---: | ---: |
| **Pre-capture cancellation rate trên placed** | 10 | 100 | **10%** |
| **Dispatch rate trên placed** | 90 | 100 | **90%** |
| **Retained rate trên dispatched** | 70 | 90 | **77,78%** |
| **Full-return rate trên dispatched** | 20 | 90 | **22,22%** |
| **Full-return rate trên placed** | 20 | 100 | **20%** |
| **Retained rate trên placed** | 70 | 100 | **70%** |
| **Refund incidence trên dispatched** | 90 | 90 | **100%** |
| **Refund money ratio trên captured cash** | 27.500.000 | 92.250.000 | **29,81%** |

**Refund incidence 100% không mâu thuẫn với full-return rate 22,22%.** Ca này giả định **cả 70 đơn retained cũng có hoàn một phần 100.000**; vì vậy mọi đơn dispatched đều có một refund, nhưng chỉ 20 đơn thực sự hoàn hàng bất thường và đảo toàn bộ revenue.

\[
\mathrm{FullReturnRate}_{dispatched}
=\frac{20}{90}\approx\boxed{22,22\%}.
\]

\[
\mathrm{RefundMoneyShare}
=\frac{27.500.000}{92.250.000}
\approx\boxed{29,81\%}.
\]

**Không dùng tổng refund VND để suy số đơn hàng hoàn** nếu khoản hoàn một phần và hoàn toàn bộ có phân phối khác nhau. Cần hai cờ riêng:

- `is_full_return`: vật phẩm đã giao bị hoàn và tiền dịch vụ đảo toàn bộ.
- `has_refund_adjustment`: có một hoặc nhiều khoản hoàn giá trị theo ledger.

Không đo return rate bằng `COUNT(refund_id)`: một order có thể có nhiều refunds hoặc một refund ledger row chứa cả phần tiền thuê và phí.

## 13. Một đơn chuyển từ retained sang returned làm mất bao nhiêu?

Giữ nguyên **tổng số đơn dispatched = 90**. Nếu một đơn vốn được retained nhưng trở thành **RETURN_FULL_REFUND**, với unit economics giữ nguyên:

- CM cũ của đơn: **+87.500 VND**.
- CM mới của đơn: **−121.500 VND**.
- Chênh lệch: \(-121.500-87.500=\boxed{-209.000\ \mathrm{VND}}\).

Có thể giải thích chính xác thành hai phần:

\[
\underbrace{-160.000}_{\text{mất platform revenue}}
+\underbrace{-49.000}_{\text{tốn thêm reverse, inspection, full-refund fee}}
=\boxed{-209.000}.
\]

Vì cùng một đơn **đã capture, đã giao, đã có support**, các khoản **22.500 payment + 40.000 outbound + 10.000 support** là chi phí chung của cả hai trạng thái. Khi chuyển thành full return, chi phí thêm là:

\[
30.000+15.000+4.000=\boxed{49.000\ \mathrm{VND}}.
\]

Cách giải thích này quan trọng để ưu tiên nguyên nhân:

1. **Doanh thu bị đảo 160.000**, do refund đủ tiền và không còn commission/fee.
2. **Chi phí vật lý/processing mới 49.000**, do phải lấy hàng về, kiểm định và refund.
3. Phí capture/giao lượt đi **đã mất** dù giữ hay hoàn; tránh gọi chúng “chi phí mới phát sinh do return” khi tính *chênh lệch* giữa hai trạng thái.

**209.000 không phải tiền tiết kiệm chắc chắn nếu cố ngăn một hàng hoàn**: đó là **mức thay đổi lý thuyết** giữa hai kết cục với các điều kiện giữ nguyên. Biện pháp ngăn return có thể có chi phí riêng, thay đổi conversion hoặc chỉ hoãn refund. Để đo hiệu quả thực phải xét incremental costs và thiết kế kiểm chứng.

## 14. Ngưỡng hòa vốn theo full-return rate trên **dispatched orders**

Gọi:

- \(D=90\) số đơn đã thu tiền và giao, được giữ cố định trong sensitivity.
- \(r\) là tỷ lệ **full return trên dispatched**, từ 0 đến 1.
- \(c_K=+87.500\) VND CM/đơn retained.
- \(c_R=-121.500\) VND CM/đơn full return.
- Canceled pre-capture có CM 0 như trong ca.

CM toàn cohort theo \(r\):

\[
CM(D,r)=D[(1-r)c_K+r c_R].
\]

Thế số:

\[
\boxed{
CM(90,r)=90[87.500(1-r)-121.500r]
=90(87.500-209.000r).
}
\]

Kiểm tra tại \(r=20/90\):

\[
90\left(87.500-209.000\frac{20}{90}\right)
=\boxed{3.695.000\ \mathrm{VND}}.
\]

**Ngưỡng hòa vốn contribution trước marketing/fixed** là \(CM=0\):

\[
87.500-209.000r_{\mathrm{BE}}=0
\]

\[
\boxed{
r_{\mathrm{BE}}
=\frac{87.500}{209.000}
\approx 0,41866
=\mathbf{41,87\%}.
}
\]

Ý nghĩa: **với 90 đơn dispatched và toàn bộ đơn vị kinh tế giả định không đổi**, danh mục dương trước marketing khi full-return rate **thấp hơn khoảng 41,87%**. Đây **không** phải ngưỡng phổ quát ngành thuê hay mục tiêu chất lượng khách; nó không tính chi phí marketing/fixed và giả định 10 pre-capture cancellations vẫn bằng 0.

### Nếu muốn hòa vốn sau 3 triệu chi phí marketing?

Giả sử có **3.000.000 VND marketing spend phân bổ cho chính cohort order này**, **không nằm trong 7.505.000 chi phí biến đổi** và không đồng nhất với CAC nếu chưa có số new users.

\[
CM(D,r)-3.000.000=0
\]

\[
90(87.500-209.000r)-3.000.000=0.
\]

\[
\boxed{
r_{\mathrm{BE,afterMarketing}}
=\frac{90(87.500)-3.000.000}{90(209.000)}
\approx\mathbf{25,92\%}.
}
\]

Hiện tại \(20/90=\boxed{22,22\%}\), chỉ thấp hơn ngưỡng sau marketing **khoảng 3,70 điểm phần trăm**. Bức tranh khác hẳn khi nhìn ngưỡng 41,87% trước marketing.

**Đừng trừ chi phí marketing 3 triệu lần nữa ở công thức CM/order** nếu đã trừ nó ở tổng cohort; chọn **một** cấp phân bổ.

## 15. Lợi nhuận đóng góp khác kết quả sau marketing và chi phí cố định

| Tầng hiệu quả kinh tế | VND | Đã trừ |
| --- | ---: | --- |
| **Platform revenue** | **11.200.000** | Không phải tiền thu hộ đối tác |
| Non-marketing variable costs | **−7.505.000** | Payment, outbound, reverse, inspection, refund processing, support |
| **Contribution trước marketing** | **+3.695.000** | Trên cả 100 placed orders |
| Marketing được phân bổ riêng cho cohort | **−3.000.000** | Giả định bổ sung, không nằm trong variable costs ở trên |
| **Contribution sau marketing** | **+695.000** | Chưa trừ fixed overhead |
| Fixed overhead phân bổ giả định | **−1.200.000** | Chi phí hoạt động cố định minh họa |
| **Kết quả vận hành giản lược** | **−505.000** | Còn thiếu các khoản khác, không phải net income kế toán |

\[
\boxed{
3.695.000-3.000.000=\mathbf{+695.000}.
}
\]

\[
\boxed{
695.000-1.200.000=\mathbf{-505.000}.
}
\]

**Không gọi +695.000 là lợi nhuận ròng của doanh nghiệp** và cũng không gọi −505.000 là số lỗ sau thuế đã kiểm toán. Các khoản marketing và fixed ở đây được **đặt riêng** để minh họa cách mỗi tầng chi phí thay đổi quyết định.

Giả định 3 triệu là **ad spend để thu hút các booking requests thuộc cohort 100 đơn**, không mặc định tất cả 100 đơn thuộc 100 người mới. Do đó:

\[
3.000.000/100=\boxed{30.000\ \text{VND/placed order}}
\]

có thể là **chi phí marketing phân bổ trên một placed order**, **không phải CAC/user**, vì chưa có `user_id` duy nhất và nguồn attribution khách hàng mới.

## 16. Ngưỡng vận chuyển lượt đi: thêm bao nhiêu thì sau marketing hòa vốn?

Trong bộ số chính, 90 đơn được giao, mỗi outbound hiện **40.000 VND**. Nếu nhà vận chuyển tăng **thêm \(x\) VND trên mỗi dispatched order**, giữ nguyên 90, 70 retained, 20 full return:

\[
CM'(x)=3.695.000-90x.
\]

Ngưỡng contribution trước marketing:

\[
3.695.000-90x=0
\quad\Rightarrow\quad
\boxed{x_{\mathrm{BE,preMarketing}}\approx41.055,56\ \mathrm{VND}}.
\]

Sau marketing 3 triệu:

\[
3.695.000-90x-3.000.000=0
\]

\[
\boxed{
x_{\mathrm{BE,afterMarketing}}
=695.000/90
\approx7.722,22\ \mathrm{VND}.
}
\]

**Ý nghĩa:** mức phí giao lượt đi thêm chỉ khoảng **7,72 nghìn VND/đơn dispatched** đã làm CM **sau marketing** hết dương. Giá giao thực tổng cộng tương ứng khoảng **47.722 VND**, nếu mọi giả định khác giữ nguyên.

### Nếu outbound tăng 10.000 VND?

\[
\Delta C=90(10.000)=900.000.
\]

\[
CM'_{\mathrm{beforeMarketing}}
=3.695.000-900.000
=\boxed{2.795.000}.
\]

\[
CM'_{\mathrm{afterMarketing}}
=2.795.000-3.000.000
=\boxed{-205.000}.
\]

**Không mặc định nhà vận chuyển tăng phí mà doanh thu, tỷ lệ hoàn, chiết khấu và số đặt hàng vẫn y nguyên ngoài bài tập nhạy cảm.** Trong quyết định thực, cần xem người thuê phản ứng với phí giao và tác động lên conversion.

## 17. Bảng độ nhạy độc lập: kết quả có thể đổi dấu

Mỗi hàng chỉ thay đổi **một giả định** so baseline, **không cộng lẫn các kịch bản**:

| Kịch bản | Retained / Returned / Canceled | CM trước marketing | CM sau marketing 3 triệu |
| --- | --- | ---: | ---: |
| **Baseline** | **70 / 20 / 10** | **+3.695.000** | **+695.000** |
| **Thêm 9 đơn full return thay cho retained** | **61 / 29 / 10** | **+1.814.000** | **−1.186.000** |
| **Outbound tăng thêm 10.000 VND trên 90 đơn** | 70 / 20 / 10 | **+2.795.000** | **−205.000** |
| **Reverse pickup tăng thêm 15.000 VND trên 20 returns** | 70 / 20 / 10 | **+3.395.000** | **+395.000** |
| **Phí capture tăng từ 2% lên 2,5%** | 70 / 20 / 10 | **+3.233.750** | **+233.750** |
| **Phí full refund tăng từ 4.000 lên 6.000 VND** | 70 / 20 / 10 | **+3.655.000** | **+655.000** |

Kiểm tra kịch bản **9 đơn chuyển trạng thái**:

\[
\Delta CM=9(-209.000)=\boxed{-1.881.000}.
\]

\[
CM'=3.695.000-1.881.000=\boxed{1.814.000}.
\]

\[
r'=\frac{29}{90}\approx32,22\%.
\]

Đó là tăng **10 điểm phần trăm** return rate trên dispatched từ \(20/90\) lên \(29/90\), chứ không phải tăng tương đối 10% so với 22,22%.

### Phí cổng thanh toán lên 2,5%

Mức tăng phí theo tỷ lệ là **0,5 điểm phần trăm** trên capture 1.025.000:

\[
\Delta F_{\mathrm{perCaptured}}=0,005(1.025.000)=\boxed{5.125}.
\]

\[
\Delta F_{\mathrm{cohort}}=90(5.125)=\boxed{461.250}.
\]

\[
CM'=3.695.000-461.250=\boxed{3.233.750}.
\]

**Phí cố định 2.000 VND/capture vẫn giữ nguyên**. Không cộng phí mới lên **net cash 925.000** khi quy tắc gateway định nghĩa trên original capture.

### Độ nhạy là kịch bản, không phải CI

Bảng trên **không** là khoảng tin cậy 95%, không đưa xác suất cho mỗi tình huống và không cho biết ngày mai có bao nhiêu returns. Muốn ước lượng bất định, cần **dữ liệu order/user-level, phân phối giá trị đơn và chi phí, độ trễ hoàn tiền**, sau đó dự báo/backtest hoặc kiểm định phù hợp.

## 18. “Tỷ lệ hoàn chấp nhận được” phải gắn với economics và kênh

Một mục tiêu return rate đơn lẻ như **“dưới 20%”** có thể có nghĩa khác nhau giữa:

- Đồ thuê giá trị cao, commission nhỏ, cước hai chiều lớn.
- Đồ thuê giá trị thấp, ít chi phí reverse.
- Vùng xa có phí vận chuyển tăng theo km.
- Đơn tự nhận/trả tại đối tác.
- Đơn dùng voucher hoặc ưu đãi làm revenue giảm.
- Đơn có xử lý sự cố/tổn thất bảo hiểm đáng kể.

Vì thế, nếu user asks “tỷ lệ hàng hoàn bao nhiêu thì lỗ?”, hãy yêu cầu/ước lượng **đúng contribution mỗi trạng thái**, đồng thời chỉ rõ mẫu số (placed hay dispatched) và tầng chi phí (trước marketing, sau marketing, sau fixed).

Trong ví dụ này:

- **Trước marketing:** break-even return rate trên dispatched ≈ **41,87%**.
- **Sau marketing 3 triệu:** ≈ **25,92%**.
- **Observed của ca giả định:** **22,22%**.
- **Sau cả marketing và fixed overhead 1,2 triệu:** ngưỡng hòa vốn của kết quả vận hành giản lược khoảng **19,54%**; tại tỷ lệ 22,22% kết quả đã **âm 505.000 VND**.

Nếu muốn tính thêm ngưỡng sau marketing **và fixed**:

\[
r_{\mathrm{BE,allAllocated}}
=\frac{90(87.500)-3.000.000-1.200.000}
{90(209.000)}
=\frac{3.675.000}{18.810.000}
\approx\boxed{19,54\%}.
\]

Đây là ngưỡng cho **kết quả vận hành giản lược đã phân bổ fixed**, không tự gọi nó là net-profit break-even của công ty.

## 19. Làm sạch trạng thái và khoản hoàn: không gọi mọi refund là hàng hoàn

Một `refund_event` có thể là:

- Hoàn **một phần giá thuê** do giảm chất lượng nhưng giao dịch còn hiệu lực.
- Hoàn **phí dịch vụ** do chính sách phục vụ.
- Hoàn **toàn bộ** khi hàng lỗi phải thu hồi.
- Hoàn vì **chargeback** nhiều ngày sau giao.
- Điều chỉnh do **trùng capture** hoặc lỗi payment.
- Hoàn lại **tiền cọc** vốn không phải doanh thu, nếu hệ thống có cọc.

**Không chọn trạng thái đơn chỉ bằng `refund_amount > 0`**, vì trong ca này **70 retained cũng có partial rental refund**. Tương tự, không gọi **mọi return shipment** là refund: vật phẩm thuê trả bình thường sau kỳ thuê là business flow hợp lệ.

Để định danh RETURN_FULL_REFUND từ nguồn thật, cần **sự kiện logistics bất thường** hoặc loại khiếu nại rõ, **quyết định commercial outcome**, và refund ledger/settlement xác nhận số tiền đã đảo.

### Quy tắc chuẩn hóa được đề xuất

| Logic dữ liệu | Trạng thái đã chốt |
| --- | --- |
| Chưa capture, chưa dispatch, cancel approved | `CANCEL_BEFORE_CAPTURE` |
| Đã dispatch, dịch vụ hoàn tất, revenue còn được giữ dù có partial refund | `RETAINED_SERVICE` |
| Đã dispatch, trả hàng bất thường, rental + service fee bị refund toàn bộ, revenue reversed | `RETURN_FULL_REFUND` |
| Đang tranh chấp, refund chưa đối soát hoặc thông tin fulfillment thiếu | `PENDING_REVIEW` → **không ép vào ba nhóm đã chốt** |
| Capture trùng, refund vượt tiền đã thu, order ID lỗi | `DATA_ERROR_QUARANTINE` → sửa nguồn và tái tính |

Bộ số 100 đơn giả định đã hoàn tất giải quyết nên không có `PENDING_REVIEW` hay `QUARANTINE`. Dữ liệu thực phải **báo riêng** số nhóm chưa kết thúc và không được âm thầm bỏ mà vẫn gọi mẫu đã đủ maturity.

## 20. Mốc thời gian: captured, shipped, returned, refunded và learned không cùng lúc

Một đơn được đặt ngày 06/11 có thể:

1. Capture thanh toán 1.025.000 ngày **06/11**.
2. Dispatch và trả **40.000 cước giao** ngày **07/11**.
3. Giao ngày **10/11**.
4. Khách báo lỗi và trả hàng ngày **20/11**.
5. Reverse pickup tốn **30.000** ngày **21/11**.
6. Kiểm định hàng hoàn **15.000** ngày **22/11**.
7. Refund **1.025.000** và phí refund **4.000** ngày **23/11**.
8. Phí capture **22.500** vẫn không được hoàn.
9. Bản ghi refund/inspection được ingest hoàn chỉnh ngày **24/11**.

Nếu chốt báo cáo vào **11/11** khi đơn vừa giao, nền tảng có thể đang tính **revenue +160.000 và CM +87.500**. Sau khi hàng bị trả và tiền hoàn toàn bộ, contribution cuối có thể thành **−121.500**. Việc thay đổi sau này là **adjustment theo lifecycle**, không phải một đơn mới phát sinh.

Cần lưu:

- `placed_at`, `captured_at`, `dispatched_at`, `delivered_at`;
- `return_requested_at`, `return_received_at`, `refund_effective_at`;
- `refund_recorded_at`, `cost_posted_at`, `ingested_at`;
- `data_as_of` và `calculation_version`.

**Cửa sổ phân tích cohort** theo `placed_at` khác **kỳ ghi nhận doanh thu** theo chính sách kế toán; không cộng lẫn nếu kỳ liên quan khác nhau. Một câu trả lời tốt phải công bố **cohort-time unit economics** hoặc **calendar-period P&L**, không gọi cả hai là cùng báo cáo.
## 21. Thiết kế dữ liệu theo “grain” để không nhân doanh thu và chi phí

Trong thực tế, một order có thể có:

- **Một** order ID nhưng **nhiều** event trạng thái.
- **Một hoặc nhiều** captures, retries/authorization, adjustments.
- **Nhiều** refund line items (rental amount, service fee, partial goodwill).
- **Hai hoặc nhiều** chuyến logistics (outbound, reverse, redelivery).
- **Nhiều** hóa đơn support/inspection/handling.
- **Nhiều** đơn của cùng một user.

Muốn tính CM đáng tin, phải đưa mỗi nguồn về **một hàng/order** trước khi join.

| Dataset khuyến nghị | Grain / khóa | Nội dung |
| --- | --- | --- |
| `canonical_orders` | `order_id` duy nhất | Placed time, user ID, trạng thái cuối, contract, gross rental amount, fee |
| `payment_captures` | `capture_id` duy nhất | Payment capture actual amount, transaction state |
| `payment_fees` | `payment_fee_id` duy nhất | Actual processing fee, no-refund policy; có thể nhiều line/capture |
| `refund_ledger` | `refund_id` hoặc `refund_line_id` | Rental refund, service fee refund, hiệu lực và cutoff |
| `shipment_ledger` | `shipment_cost_id` | Outbound vs return pickup, cost, partner/courier, timestamps |
| `return_inspection` | `inspection_id` | Hàng hoàn bất thường, kiểm định/khử lỗi, reconditioning |
| `support_cost_ledger` | `support_cost_id` | Chi phí hỗ trợ biến đổi theo order |
| `order_economics_snapshot` | `order_id × snapshot_version` | Các thành phần tiền đã normalize, outcome, CM |
| `order_cohort_summary` | `cohort × data_as_of` | Số đơn theo trạng thái, phí, revenue, CM, QA |

**Lỗi join nhiều-nhiều:** một order có **2 refund lines** và **3 shipment cost lines**. Join trực tiếp sẽ tạo **6 hàng**. Khi đó:

- `SUM(gross_rental_vnd)` có thể bị nhân **6**;
- `SUM(refund_vnd)` có thể bị nhân **3**;
- `SUM(shipping_cost_vnd)` có thể bị nhân **2**.

`COUNT(DISTINCT order_id)` **chỉ sửa count order**, không tự khắc phục các phép SUM tiền. Giải pháp là **refund_by_order**, **cost_by_order**, **payment_by_order** trước, rồi join **one-to-one** vào canonical orders.

### Quy tắc uniqueness

Ở `order_economics_snapshot`, kiểm:

\[
\mathrm{COUNT(*)}=\mathrm{COUNT(DISTINCT\ order\_id)}
\]

trong một `snapshot_version`. Nếu có nhiều version/order, dùng version cụ thể của `data_as_of`, không cộng cùng order ở các bản snapshot khác nhau.

## 22. Nên tính theo tiền thực từ ledger hay phí ước tính?

Có hai lớp sử dụng:

**Phân tích *actual contribution*** sử dụng:

- Processing fee thực do payment provider thu.
- Shipping cost invoice hoặc chi phí chuyển hoàn thực.
- Refund fee và điều chỉnh cuối kỳ.
- Phí support hoặc chi phí xử lý theo chính sách allocation có nguồn.
- Revenue theo hợp đồng và cách ghi nhận đã thống nhất.

**Phân tích *forecast/expected contribution*** sử dụng:

- Tỷ lệ gateway ước tính, cước theo vùng/đơn vị, kỳ vọng số return.
- Chi phí expected risk/repair chưa phát sinh.
- Scenarios cho shipping surge, policy đổi hoặc take-rate khác.

**Không trộn cột actual và expected rồi trình bày như ledger đã quyết toán.** Nếu một order chưa có invoice giao nhận, có thể sử dụng *estimated cost* trong KPI tạm, nhưng phải gắn `cost_status = ESTIMATED`, nguồn tỷ lệ và ngày dự kiến thay bằng actual.

### Một ví dụ chi phí giao nhận bị thiếu

Nếu 20 order returned có reverse pickup **30.000 VND/order** nhưng bảng chi phí chuyển hoàn đến muộn, snapshot sớm sẽ bỏ sót:

\[
20(30.000)=\boxed{600.000\ \mathrm{VND}}.
\]

Khi ấy CM tạm ghi **4.295.000** thay vì **3.695.000**. Sửa/đối soát cost muộn là điều chỉnh dữ liệu kinh tế của cohort, **không phải 600.000 doanh thu mất trong ngày mới**.

## 23. Tách biến đổi số lượng khỏi biến đổi unit cost khi so hai kỳ

Giữa kỳ A và B, nếu CM thay đổi, cần tách:

1. **Mix/trạng thái**: có bao nhiêu placed, dispatched, retained, returned?
2. **Unit revenue**: giá thuê, commission, service fee, refund rate và policy có đổi?
3. **Payment economics**: captured amount, processing rate, fixed fee, chargeback, refund fee có đổi?
4. **Logistics economics**: outbound by zone, reverse pickup, inspection và failed delivery có đổi?
5. **Support economics**: số ticket, chi phí mỗi ticket/đơn, xử lý tổn thất có đổi?
6. **Data quality**: state machine, late ledger, duplicate cost rows, cutoffs có đổi?

Một phép phân rã cơ bản tại cùng cấu trúc unit:

\[
CM=\sum_{s\in\{\mathrm{retained},\mathrm{return},\mathrm{cancel}\}}
N_s\,CM_s.
\]

Nếu \(N_{\mathrm{return}}\) tăng nhưng CM/return không đổi, CM giảm vì **tỷ trọng trả hàng**. Nếu trạng thái không đổi mà phí vận chuyển tăng 10.000, CM giảm vì **chi phí trên đơn**. Trong dữ liệu thực cả hai có thể đồng thời đổi, cần chọn decomposition rule nhất quán và báo phần tương tác.

### Vì sao so trung bình đơn giá dễ gây Simpson's paradox?

Một tháng có nhiều đơn tự nhận/tự trả, tháng sau nhiều đơn giao xa: CM/đơn của cả portfolio giảm dù CM trong mỗi zone không đổi. Không vội kết luận “vận hành kém hiệu quả hơn” nếu **mix geography** đổi.

Nên profile theo **vùng giao, loại tài sản, đối tác, nguồn acquisition, phương thức giao, promo và thời gian**, rồi chuẩn hóa/đối chiếu mix tham chiếu khi cần. **Association theo segment không chứng minh chính sách logistics gây thay đổi**.

## 24. Công thức tổng quát khi tiền thuê và hoàn tiền không đồng nhất

Không phải order nào cũng gross 1 triệu, refund 100.000 hoặc hoa hồng 15%. Với order \(i\):

- \(G_i\): tiền thuê gộp thuộc hợp đồng.
- \(F^{rent}_i\): refund phần tiền thuê; \(0\le F^{rent}_i\le G_i\).
- \(H_i\): service fee ban đầu.
- \(F^{fee}_i\): phần fee hoàn trả; \(0\le F^{fee}_i\le H_i\).
- \(t_i\): commission rate trên **net rental** theo hợp đồng.
- \(P_i\): tiền capture thực tế, có thể nhiều captures gộp.
- \(C^{pay}_i\): tổng phí capture/payment thực hoặc dự toán có trạng thái.
- \(C^{out}_i,C^{rev}_i,C^{inspect}_i,C^{refund}_i,C^{support}_i\): phí theo order sau khi khử duplicate.

**Trong hợp đồng agent giả định và chỉ sau khi obligation đủ điều kiện:**

\[
R_i=t_i(G_i-F^{rent}_i)+(H_i-F^{fee}_i).
\]

\[
C^{nonAd}_i=C^{pay}_i+C^{out}_i+C^{rev}_i+
C^{inspect}_i+C^{refund}_i+C^{support}_i.
\]

\[
\boxed{CM_i=R_i-C^{nonAd}_i.}
\]

Khi trạng thái hủy trước dịch vụ/capture, thành phần revenue được xác nhận bằng policy (ở đây 0). Khi full return sau giao đảo hết revenue, \(F^{rent}=G\) và \(F^{fee}=H\), nên \(R_i=0\), nhưng \(C_i\) vẫn lớn.

**Lưu ý hợp đồng:** một số khoản refund dịch vụ có thể liên quan *contra-revenue*, hoa hồng clawback, phí đối tác chịu, bảo hiểm hoặc thuế. Formula này là **quy tắc quản trị của ca**, cần reconciliation với Finance trước khi dùng làm KPI báo cáo.

### Payment fee cần tính đúng base

Nếu policy cổng thanh toán đúng kiểu ca, với **một capture**:

\[
C^{pay}_i=0,02P_i+2.000.
\]

Nếu một order có **nhiều captures**, không được lấy **2.000 một lần/order** nếu thực tế thu **2.000 mỗi capture**. Tốt nhất đọc **fee ledger**; nếu phải ước tính thì:

\[
C^{pay}_i=\sum_{k\in captures(i)}(rate_{ik}P_{ik}+fixed_{ik}).
\]

Không lặp một capture do event retry.

## 25. Expected contribution khi chưa biết đơn có bị hoàn hay không

Ngay sau dispatch, trạng thái hàng hoàn cuối cùng có thể chưa biết. Với xác suất một đơn dispatched bị **full return** là \(r\), và các unit economics giữ như trên:

\[
E[CM\mid dispatched]
=(1-r)(87.500)+r(-121.500).
\]

\[
\boxed{
E[CM\mid dispatched]=87.500-209.000r.
}
\]

Tại \(r=0,20\):

\[
E[CM]=87.500-209.000(0,20)=\boxed{45.700\ \text{VND}}.
\]

Tại \(r=20/90\):

\[
E[CM]=87.500-209.000(20/90)\approx\boxed{41.055,56}.
\]

Nếu xác suất dispatched trên placed là \(d=0,90\) và canceled pre-capture có CM 0:

\[
\boxed{
E[CM\mid placed]
=d\,(87.500-209.000r)+(1-d)(0).
}
\]

\[
=0,90(41.055,56)
\approx\boxed{36.950\ \text{VND/placed order}}.
\]

**Đây là một mô hình xác suất theo trạng thái**, không phải lời bảo đảm rằng order cá nhân sẽ tạo 36.950 VND. Nó hữu ích để dự báo contribution khi order chưa mature, nhưng phải **fit và backtest** xác suất \(r\) từ cohort đã đủ follow-up, không coi return chưa đến là “không return”.

### Tác động của trạng thái chưa rõ

Nếu có 15 order dispatched mới và còn trong return window, không thể gán `is_return = false` chỉ vì chưa có return event. Khi báo actual, gắn **PENDING_MATURITY**; khi forecast, có thể dùng \(E[CM]\) và công bố giả định, sai số và version. **Tách actual và expected** thành hai cột.

## 26. Đo lường và xác minh cải thiện vận hành: giảm return rate có giá trị bao nhiêu?

Nếu một biện pháp kiểm chất lượng trước giao **thực sự làm giảm một full return** và chuyển nó thành retained hợp lệ mà không làm giảm conversion, lợi ích lý thuyết là **209.000 VND/đơn được cứu** theo chi phí hiện tại.

Nhưng biện pháp mới có thể tốn tiền:

- Phí kiểm định trước giao \(c_{\mathrm{precheck}}\) trên **mọi 90 đơn dispatched**.
- Trì hoãn giao làm tăng tỷ lệ hủy trước capture/giao.
- Chi phí nhân công, hệ thống, vận chuyển đến điểm kiểm định.
- Mất refund/voucher satisfaction nếu chính sách thay đổi.
- Phân loại quality issue lệch theo vendor hoặc khu vực.

Giả sử **kiểm tra trước giao mất 5.000 VND trên 90 đơn**, tổng chi phí mới:

\[
90(5.000)=\boxed{450.000\ \mathrm{VND}}.
\]

Để trang trải khoản này bằng giảm full returns (giữ nguyên mọi economics khác), số full returns kỳ vọng tránh được cần:

\[
N_{\mathrm{avoided}}
\ge\frac{450.000}{209.000}
\approx\boxed{2,15\ \text{returns}}.
\]

Do số đơn là nguyên trong một cohort thực hiện, **ít nhất 3 returns được tránh** mới có CM tăng dương dưới giả định. Nhưng việc giảm returns có thực sự **do kiểm tra** hay chỉ là mùa vụ/mix khách? Cần kiểm chứng bằng **randomized order/partner holdout** hoặc phương pháp nhân quả phù hợp, và tính unit of randomization có interference.

**Đừng lấy 3 × 209.000 làm “doanh thu tăng thêm”**: đó là **contribution difference trước chi phí kiểm tra**, bao gồm phần revenue phục hồi và các chi phí reverse tránh được.

## 27. Kế hoạch phân tích cải thiện unit economics

Một phân tích thực tế nên đi qua:

1. **Chốt mục tiêu:** CM trên placed, dispatched hay retained? Trước/ sau marketing/fixed?
2. **Lấy cohort đủ mature:** theo placed time, cùng số ngày follow-up, snapshot/cutoff rõ.
3. **Tạo order-grain ledger:** captures, refunds, revenue, partner payout và mọi cost lines.
4. **Phân loại trạng thái:** retained partial refund, full return abnormal, canceled pre-capture, pending, lỗi nguồn.
5. **Đối soát tiền và counts:** payment gross, refunds, net cash, payable, revenue, cost sum.
6. **Tính decomposition:** \(CM_{\mathrm{retained}},CM_{\mathrm{return}},N_s\), về toàn cohort.
7. **Profile tail/mix:** shipping zone, asset type, partner, channel, payment method, amount, acquisition.
8. **Giả định và kịch bản:** biến động return rate, phí gateway, cước outbound/reverse, compensation.
9. **Chọn can thiệp:** giảm lỗi giao, kiểm chất lượng, thay carrier, đàm phán payment contract, sửa chính sách return.
10. **Thiết kế xác minh:** thử nghiệm/rollout có guardrails, đo **incremental contribution** không chỉ return rate.
11. **Theo dõi cohort sau can thiệp:** theo đúng horizon/cutoff, tránh immature return bias.
12. **Báo khuyến nghị có giới hạn:** một KPI tốt hơn không bảo đảm lợi nhuận ròng tốt hơn nếu chi phí khác tăng.

**Ví dụ guardrails:** tỉ lệ hoàn do lỗi đối tác, trải nghiệm khách, thời gian giao, on-time delivery, tỷ lệ hoàn tiền đúng hạn, hư hại tài sản, support tickets, customer complaints, partner satisfaction và leakage doanh thu.
## 28. Python/pandas: dựng đúng 100 order và trạng thái thương mại cuối cùng

Ví dụ **tự chứa**, cần Python, NumPy, pandas. Không đọc hệ thống thật. Tạo **100 order IDs duy nhất**, với final statuses đã được chốt ở as-of 15/12/2026:

~~~python
import numpy as np
import pandas as pd

STATUSES = (
    ["RETAINED_SERVICE"] * 70
    + ["RETURN_FULL_REFUND"] * 20
    + ["CANCEL_BEFORE_CAPTURE"] * 10
)
assert len(STATUSES) == 100

orders = pd.DataFrame({
    "order_id": [f"O{i:03d}" for i in range(1, 101)],
    "final_status": STATUSES,
    "placed_at": pd.Timestamp("2026-11-05T12:00:00+07:00"),
    "rental_price_quoted_vnd": 1_000_000,
    "service_fee_quoted_vnd": 25_000,
})

assert len(orders) == 100
assert orders["order_id"].is_unique
assert orders["final_status"].value_counts().to_dict() == {
    "RETAINED_SERVICE": 70,
    "RETURN_FULL_REFUND": 20,
    "CANCEL_BEFORE_CAPTURE": 10,
}

kept = orders["final_status"].eq("RETAINED_SERVICE")
returned = orders["final_status"].eq("RETURN_FULL_REFUND")
canceled = orders["final_status"].eq("CANCEL_BEFORE_CAPTURE")
dispatched = kept | returned

assert kept.sum() == 70
assert returned.sum() == 20
assert canceled.sum() == 10
assert dispatched.sum() == 90
assert not ((kept & returned) | (kept & canceled) | (returned & canceled)).any()

# capture xảy ra một lần chỉ với 90 đơn đã giao; 10 đơn hủy chưa capture.
orders["capture_vnd"] = np.where(dispatched, 1_025_000, 0)

# Refund được chốt cuối lifecycle:
# retained: hoàn một phần giá thuê 100k; không hoàn fee.
# returned: hoàn đủ rental 1m + fee 25k.
orders["refund_rental_vnd"] = np.select(
    [kept, returned],
    [100_000, 1_000_000],
    default=0
)
orders["refund_service_fee_vnd"] = np.where(returned, 25_000, 0)
orders["refund_total_vnd"] = (
    orders["refund_rental_vnd"]
    + orders["refund_service_fee_vnd"]
)

orders["cash_after_refund_vnd"] = (
    orders["capture_vnd"] - orders["refund_total_vnd"]
)

# Phần rental thực sự được ghi doanh thu hoa hồng ở mô hình agent.
orders["net_rental_recognized_vnd"] = np.where(
    kept, 1_000_000 - orders["refund_rental_vnd"], 0
)
orders["commission_vnd"] = np.rint(
    orders["net_rental_recognized_vnd"] * .15
).astype("int64")
orders["platform_service_fee_earned_vnd"] = np.where(
    kept, 25_000, 0
)
orders["platform_revenue_vnd"] = (
    orders["commission_vnd"]
    + orders["platform_service_fee_earned_vnd"]
)
orders["partner_payout_vnd"] = (
    orders["net_rental_recognized_vnd"]
    - orders["commission_vnd"]
)

# Số tiền khách cuối cùng giữ lại qua cổng thanh toán (trước phí).
assert orders["capture_vnd"].sum() == 92_250_000
assert orders["refund_total_vnd"].sum() == 27_500_000
assert orders["cash_after_refund_vnd"].sum() == 64_750_000
assert orders["partner_payout_vnd"].sum() == 53_550_000
assert orders["platform_revenue_vnd"].sum() == 11_200_000
assert (
    orders["cash_after_refund_vnd"]
    == orders["partner_payout_vnd"] + orders["platform_revenue_vnd"]
).all()

print("Order status counts:")
print(orders["final_status"].value_counts())
print("Cash, payout and platform revenue reconciliation: PASS")
~~~

### Những gì bộ dữ liệu giả lập không mô phỏng

- Một user đặt nhiều order hoặc khách thanh toán qua nhiều captures.
- Ngày giao và hoàn khác nhau; code dùng một ngày `placed_at` tượng trưng để chốt cohort.
- Thuế/currency, fee rounding thực, chargeback, khấu trừ phí khi chuyển đối tác, tiền cọc.
- Những order đang `PENDING_REVIEW` hoặc refund chưa đủ maturity.

Vì mục tiêu là minh họa order economics, tất cả các ngoại lệ trên được **đưa vào checklist dữ liệu thật**, không ngầm giả rằng chúng không tồn tại trên hệ thống thật.

## 29. Python: tính riêng phí thanh toán và vận chuyển theo trạng thái

Chạy tiếp từ `orders` ở mục 28:

~~~python
# Phí provider: 2% original capture + 2k fixed/captured payment.
# Không được hoàn trả khi full refund. Cancellation trước capture = 0.
orders["payment_capture_fee_vnd"] = np.where(
    dispatched,
    np.rint(orders["capture_vnd"] * .02).astype("int64") + 2_000,
    0,
)

orders["outbound_delivery_cost_vnd"] = np.where(
    dispatched, 40_000, 0
)
orders["reverse_pickup_cost_vnd"] = np.where(
    returned, 30_000, 0
)
orders["return_inspection_cost_vnd"] = np.where(
    returned, 15_000, 0
)
orders["full_refund_processing_fee_vnd"] = np.where(
    returned, 4_000, 0
)
orders["support_cost_vnd"] = np.where(
    dispatched, 10_000, 0
)

non_ad_cost_columns = [
    "payment_capture_fee_vnd",
    "outbound_delivery_cost_vnd",
    "reverse_pickup_cost_vnd",
    "return_inspection_cost_vnd",
    "full_refund_processing_fee_vnd",
    "support_cost_vnd",
]
orders["non_marketing_variable_cost_vnd"] = (
    orders[non_ad_cost_columns].sum(axis=1).astype("int64")
)

orders["contribution_vnd"] = (
    orders["platform_revenue_vnd"]
    - orders["non_marketing_variable_cost_vnd"]
)
assert (orders.loc[kept, "payment_capture_fee_vnd"] == 22_500).all()
assert (orders.loc[returned, "payment_capture_fee_vnd"] == 22_500).all()
assert (orders.loc[canceled, non_ad_cost_columns] == 0).all().all()

assert (orders.loc[kept, "non_marketing_variable_cost_vnd"] == 72_500).all()
assert (orders.loc[returned, "non_marketing_variable_cost_vnd"] == 121_500).all()
assert (orders.loc[canceled, "contribution_vnd"] == 0).all()
assert (orders.loc[kept, "contribution_vnd"] == 87_500).all()
assert (orders.loc[returned, "contribution_vnd"] == -121_500).all()

expected_cost_totals = {
    "payment_capture_fee_vnd": 2_025_000,
    "outbound_delivery_cost_vnd": 3_600_000,
    "reverse_pickup_cost_vnd": 600_000,
    "return_inspection_cost_vnd": 300_000,
    "full_refund_processing_fee_vnd": 80_000,
    "support_cost_vnd": 900_000,
}
for col, expected in expected_cost_totals.items():
    assert int(orders[col].sum()) == expected, col

assert orders["non_marketing_variable_cost_vnd"].sum() == 7_505_000
assert orders["platform_revenue_vnd"].sum() == 11_200_000
assert orders["contribution_vnd"].sum() == 3_695_000

print("Cost components by order outcome:")
print(orders.groupby("final_status")[non_ad_cost_columns].sum())
print("Total non-marketing variable cost:", 7_505_000)
print("Total contribution:", orders["contribution_vnd"].sum())
~~~

**Cách mở rộng sang dữ liệu thật:** tạo `payment_fee_by_order`, `shipment_cost_by_order`, `return_cost_by_order` và `support_cost_by_order` từ ledger, sau đó dùng hàm tổng cộng. Không hard-code 22.500 hoặc 40.000 cho từng order thật nếu vùng, provider, payment method và hợp đồng khác nhau.

## 30. Python: tổng theo status và mẫu số không bị lọc mất đơn âm

~~~python
summary_by_status = (
    orders.groupby("final_status", as_index=True)
    .agg(
        orders=("order_id", "nunique"),
        capture_vnd=("capture_vnd", "sum"),
        refunded_vnd=("refund_total_vnd", "sum"),
        platform_revenue_vnd=("platform_revenue_vnd", "sum"),
        non_ad_cost_vnd=("non_marketing_variable_cost_vnd", "sum"),
        contribution_vnd=("contribution_vnd", "sum"),
    )
)
assert int(summary_by_status["orders"].sum()) == 100

assert int(summary_by_status.loc[
    "RETAINED_SERVICE", "contribution_vnd"
]) == 6_125_000
assert int(summary_by_status.loc[
    "RETURN_FULL_REFUND", "contribution_vnd"
]) == -2_430_000
assert int(summary_by_status.loc[
    "CANCEL_BEFORE_CAPTURE", "contribution_vnd"
]) == 0

total_cm = orders["contribution_vnd"].sum()
n_placed = len(orders)
n_dispatched = int(dispatched.sum())
n_kept = int(kept.sum())
n_full_return = int(returned.sum())
n_canceled = int(canceled.sum())

cm_per_placed = total_cm / n_placed
cm_per_dispatched = total_cm / n_dispatched
cohort_cm_per_kept_denominator = total_cm / n_kept
cm_of_retained_per_retained = (
    orders.loc[kept, "contribution_vnd"].sum() / n_kept
)

full_return_rate_dispatched = n_full_return / n_dispatched
full_return_rate_placed = n_full_return / n_placed
pre_capture_cancel_rate = n_canceled / n_placed
refund_incidence_dispatched = (
    (orders.loc[dispatched, "refund_total_vnd"] > 0).mean()
)

assert np.isclose(cm_per_placed, 36_950)
assert np.isclose(cm_per_dispatched, 3_695_000/90)
assert np.isclose(cohort_cm_per_kept_denominator, 3_695_000/70)
assert np.isclose(cm_of_retained_per_retained, 87_500)
assert np.isclose(full_return_rate_dispatched, 20/90)
assert np.isclose(full_return_rate_placed, .20)
assert np.isclose(pre_capture_cancel_rate, .10)
assert np.isclose(refund_incidence_dispatched, 1.)

print(summary_by_status)
print("CM per placed:", cm_per_placed)
print("CM per dispatched:", cm_per_dispatched)
print("CM cohort / # retained:", cohort_cm_per_kept_denominator)
print("CM only retained / # retained:", cm_of_retained_per_retained)
print("Return rate on dispatched:", full_return_rate_dispatched)
~~~

**Không được** chọn `orders.loc[orders["platform_revenue_vnd"] > 0]` rồi dùng tổng đó làm CM cohort. Các đơn RETURN_FULL_REFUND revenue 0 nhưng chi phí lớn; lọc theo revenue dương **bỏ phần âm có ý nghĩa kinh doanh**.

## 31. Python: ngưỡng return rate, marketing và sensitivity

~~~python
N_DISPATCHED = 90
N_PLACED = 100
CM_KEPT_VND = 87_500
CM_RETURN_VND = -121_500
DELTA_CM_KEEP_TO_RETURN = CM_KEPT_VND - CM_RETURN_VND  # 209k

MARKETING_ALLOCATED_VND = 3_000_000
FIXED_OVERHEAD_ALLOCATED_VND = 1_200_000

def cm_given_full_returns(n_full_return):
    """Giữ 90 dispatched, 10 pre-capture cancellations CM=0."""
    assert isinstance(n_full_return, int)
    assert 0 <= n_full_return <= N_DISPATCHED
    n_kept = N_DISPATCHED - n_full_return
    return (
        n_kept * CM_KEPT_VND
        + n_full_return * CM_RETURN_VND
    )

assert DELTA_CM_KEEP_TO_RETURN == 209_000
assert cm_given_full_returns(20) == 3_695_000
assert cm_given_full_returns(29) == 1_814_000
assert cm_given_full_returns(29) - cm_given_full_returns(20) == -1_881_000

r_break_even_before_marketing = (
    CM_KEPT_VND / DELTA_CM_KEEP_TO_RETURN
)
r_break_even_after_marketing = (
    N_DISPATCHED*CM_KEPT_VND - MARKETING_ALLOCATED_VND
) / (N_DISPATCHED*DELTA_CM_KEEP_TO_RETURN)
r_break_even_after_all_allocated = (
    N_DISPATCHED*CM_KEPT_VND
    - MARKETING_ALLOCATED_VND
    - FIXED_OVERHEAD_ALLOCATED_VND
) / (N_DISPATCHED*DELTA_CM_KEEP_TO_RETURN)

assert np.isclose(r_break_even_before_marketing, 87.5/209)
assert np.isclose(r_break_even_after_marketing, 4.875/18.81)
assert np.isclose(r_break_even_after_all_allocated, 3.675/18.81)

cm_before_marketing = cm_given_full_returns(20)
cm_after_marketing = cm_before_marketing - MARKETING_ALLOCATED_VND
illustrative_operating_result = (
    cm_after_marketing - FIXED_OVERHEAD_ALLOCATED_VND
)
assert cm_after_marketing == 695_000
assert illustrative_operating_result == -505_000

# Mỗi row là MỘT scenario riêng; không cộng các thay đổi.
scenarios = pd.DataFrame([
    ("baseline", 70, 20, 0),
    ("9_more_full_returns", 61, 29, 0),
    ("outbound_plus_10k_per_dispatched", 70, 20, -90*10_000),
    ("reverse_pickup_plus_15k_per_return", 70, 20, -20*15_000),
    ("payment_rate_plus_0_5pp", 70, 20, -90*5_125),
    ("refund_fee_plus_2k", 70, 20, -20*2_000),
], columns=["scenario", "kept", "returned", "extra_cm_vnd"])

scenarios["cm_before_marketing_vnd"] = (
    scenarios["kept"] * CM_KEPT_VND
    + scenarios["returned"] * CM_RETURN_VND
    + scenarios["extra_cm_vnd"]
)
scenarios["cm_after_marketing_vnd"] = (
    scenarios["cm_before_marketing_vnd"]
    - MARKETING_ALLOCATED_VND
)

assert scenarios["cm_before_marketing_vnd"].tolist() == [
    3_695_000, 1_814_000, 2_795_000,
    3_395_000, 3_233_750, 3_655_000,
]
assert scenarios["cm_after_marketing_vnd"].tolist() == [
    695_000, -1_186_000, -205_000,
    395_000, 233_750, 655_000,
]
assert np.isclose(
    (3_695_000 - MARKETING_ALLOCATED_VND)/N_DISPATCHED,
    695_000/90
)
print("BE return rates:", (
    r_break_even_before_marketing,
    r_break_even_after_marketing,
    r_break_even_after_all_allocated,
))
print(scenarios)
~~~

**Không thay return rate bằng phần trăm của toàn bộ placed khi áp công thức này:** \(r\) ở đây là **returns/90 dispatched**. Nếu số dispatched thay đổi khi áp can thiệp, cần mô hình lại **cả dispatch rate, cancel cost và contribution/order**, không chỉ thay \(r\).

### Nếu pre-check phát sinh 5.000 mỗi dispatched

~~~python
PRECHECK_COST_PER_DISPATCHED = 5_000
precheck_cost = N_DISPATCHED * PRECHECK_COST_PER_DISPATCHED
avoided_returns_for_break_even_expected = (
    precheck_cost / DELTA_CM_KEEP_TO_RETURN
)
min_whole_returns_to_avoid = int(
    np.floor(avoided_returns_for_break_even_expected) + 1
)
assert precheck_cost == 450_000
assert np.isclose(avoided_returns_for_break_even_expected, 450/209)
assert min_whole_returns_to_avoid == 3
print("Need at least 3 actual full returns avoided under assumptions.")
~~~

Kết quả `3` là **bài toán chi phí–lợi ích điều kiện** với 90 dispatched và chi phí kiểm tra trên mọi đơn. Nó **không** chứng minh việc pre-check thật sẽ tránh được ba returns hay không làm tăng cancellation.
## 32. R (base R): tính lại 100 orders và ngưỡng hàng hoàn

Đoạn R tự chứa, không cần package ngoài hoặc tệp dữ liệu thật:

~~~r
status <- c(
  rep("RETAINED_SERVICE", 70),
  rep("RETURN_FULL_REFUND", 20),
  rep("CANCEL_BEFORE_CAPTURE", 10)
)
stopifnot(length(status) == 100L)

kept <- status == "RETAINED_SERVICE"
returned <- status == "RETURN_FULL_REFUND"
canceled <- status == "CANCEL_BEFORE_CAPTURE"
dispatched <- kept | returned

stopifnot(
  sum(kept) == 70,
  sum(returned) == 20,
  sum(canceled) == 10,
  sum(dispatched) == 90
)

# Financial waterfall; all amounts are integer VND in this case.
capture <- ifelse(dispatched, 1025000, 0)
rental_refund <- ifelse(kept, 100000,
                        ifelse(returned, 1000000, 0))
fee_refund <- ifelse(returned, 25000, 0)
total_refund <- rental_refund + fee_refund

net_rental_recognized <- ifelse(kept, 900000, 0)
commission <- net_rental_recognized * .15
platform_fee_earned <- ifelse(kept, 25000, 0)
platform_revenue <- commission + platform_fee_earned
partner_payout <- net_rental_recognized - commission
cash_after_refund <- capture - total_refund

stopifnot(
  sum(capture) == 92250000,
  sum(total_refund) == 27500000,
  sum(cash_after_refund) == 64750000,
  sum(partner_payout) == 53550000,
  sum(platform_revenue) == 11200000,
  all(cash_after_refund == partner_payout + platform_revenue)
)

# 2% captured value + 2000 per captured order, no fee if canceled.
payment_capture_fee <- ifelse(dispatched, capture*.02 + 2000, 0)
outbound <- ifelse(dispatched, 40000, 0)
reverse_pickup <- ifelse(returned, 30000, 0)
inspection <- ifelse(returned, 15000, 0)
full_refund_processing_fee <- ifelse(returned, 4000, 0)
support <- ifelse(dispatched, 10000, 0)

non_marketing_cost <- (
  payment_capture_fee + outbound + reverse_pickup
  + inspection + full_refund_processing_fee + support
)
cm <- platform_revenue - non_marketing_cost

stopifnot(
  all(cm[kept] == 87500),
  all(cm[returned] == -121500),
  all(cm[canceled] == 0),
  sum(payment_capture_fee) == 2025000,
  sum(outbound) == 3600000,
  sum(reverse_pickup) == 600000,
  sum(inspection) == 300000,
  sum(full_refund_processing_fee) == 80000,
  sum(support) == 900000,
  sum(non_marketing_cost) == 7505000,
  sum(cm) == 3695000
)

marketing_allocated <- 3000000
fixed_allocated <- 1200000
cm_after_marketing <- sum(cm) - marketing_allocated
illustrative_operating_result <- (
  cm_after_marketing - fixed_allocated
)
stopifnot(
  cm_after_marketing == 695000,
  illustrative_operating_result == -505000
)

cm_keep <- 87500
cm_return <- -121500
delta_cm <- cm_keep - cm_return
n_dispatched <- sum(dispatched)

be_return_rate <- cm_keep / delta_cm
be_return_rate_after_marketing <- (
  n_dispatched*cm_keep - marketing_allocated
) / (n_dispatched*delta_cm)
be_return_rate_after_allocated_fixed <- (
  n_dispatched*cm_keep - marketing_allocated - fixed_allocated
) / (n_dispatched*delta_cm)

stopifnot(
  isTRUE(all.equal(be_return_rate, 87500/209000)),
  isTRUE(all.equal(
    be_return_rate_after_marketing, 4875000/18810000
  )),
  isTRUE(all.equal(
    be_return_rate_after_allocated_fixed, 3675000/18810000
  ))
)

cat("CM per placed order VND:", sum(cm)/length(status), "\n")
cat("CM per dispatched order VND:", sum(cm)/n_dispatched, "\n")
cat("BE return rate pre-marketing:", be_return_rate, "\n")
cat("BE return rate after marketing:",
    be_return_rate_after_marketing, "\n")
cat("CM after marketing:", cm_after_marketing, "\n")
~~~

**R và Python phải khớp** vì dùng cùng 70/20/10 trạng thái, cùng captured fee và return handling. Nếu lệch, kiểm ngay số tiền fee được refund, số đơn được giao, mẫu số return rate và cách làm tròn theo đồng.

## 33. PostgreSQL: một hàng/order sau khi gom payment, refund và logistics

Để minh họa pipeline có thể tái lập, giả sử hệ thống có **các bảng chuẩn hóa tưởng tượng**:

- `canonical_orders(snapshot_id, order_id, user_id, placed_at, final_status, rental_price_quoted_vnd, service_fee_quoted_vnd, is_test)`: một dòng/order/snapshot.
- `canonical_payment_captures(snapshot_id, capture_id, order_id, captured_vnd)`: có thể nhiều captures/order; logical duplicate đã xử lý.
- `canonical_refund_lines(snapshot_id, refund_line_id, order_id, rental_refund_vnd, service_fee_refund_vnd)`: nhiều dòng/order; refund chỉ thuộc snapshot đã mature.
- `canonical_variable_cost_lines(snapshot_id, cost_line_id, order_id, cost_type, cost_vnd)`: chi phí biến đổi đã phân loại: `CAPTURE_FEE`, `OUTBOUND`, `REVERSE_PICKUP`, `INSPECTION`, `FULL_REFUND_FEE`, `SUPPORT`.

Cần đảm bảo `snapshot_id` đại diện cùng **data-as-of** cho mọi nguồn và đã áp contract/policy về khoản được platform chịu.

~~~sql
WITH params AS (
    SELECT
      '2026-12-15T00:00:00+07'::text AS snapshot_id,
      TIMESTAMPTZ '2026-11-01 00:00:00+07' AS start_at,
      TIMESTAMPTZ '2026-11-08 00:00:00+07' AS end_at
),
cohort AS (
    SELECT
        o.order_id, o.user_id, o.final_status,
        o.rental_price_quoted_vnd, o.service_fee_quoted_vnd
    FROM canonical_orders AS o
    CROSS JOIN params AS p
    WHERE o.snapshot_id = p.snapshot_id
      AND o.placed_at >= p.start_at
      AND o.placed_at < p.end_at
      AND o.is_test = FALSE
      AND o.final_status IN (
        'RETAINED_SERVICE',
        'RETURN_FULL_REFUND',
        'CANCEL_BEFORE_CAPTURE'
      )
),
capture_by_order AS (
    SELECT
        c.order_id,
        SUM(c.captured_vnd) AS captured_vnd
    FROM canonical_payment_captures AS c
    CROSS JOIN params AS p
    WHERE c.snapshot_id = p.snapshot_id
    GROUP BY c.order_id
),
refund_by_order AS (
    SELECT
        r.order_id,
        SUM(r.rental_refund_vnd) AS rental_refund_vnd,
        SUM(r.service_fee_refund_vnd) AS fee_refund_vnd
    FROM canonical_refund_lines AS r
    CROSS JOIN params AS p
    WHERE r.snapshot_id = p.snapshot_id
    GROUP BY r.order_id
),
cost_by_order AS (
    SELECT
        c.order_id,
        SUM(c.cost_vnd) AS non_marketing_variable_cost_vnd,
        SUM(c.cost_vnd) FILTER (
           WHERE c.cost_type = 'CAPTURE_FEE'
        ) AS capture_fee_vnd,
        SUM(c.cost_vnd) FILTER (
           WHERE c.cost_type = 'OUTBOUND'
        ) AS outbound_cost_vnd,
        SUM(c.cost_vnd) FILTER (
           WHERE c.cost_type = 'REVERSE_PICKUP'
        ) AS reverse_pickup_cost_vnd,
        SUM(c.cost_vnd) FILTER (
           WHERE c.cost_type = 'INSPECTION'
        ) AS return_inspection_cost_vnd,
        SUM(c.cost_vnd) FILTER (
           WHERE c.cost_type = 'FULL_REFUND_FEE'
        ) AS full_refund_fee_vnd,
        SUM(c.cost_vnd) FILTER (
           WHERE c.cost_type = 'SUPPORT'
        ) AS support_cost_vnd
    FROM canonical_variable_cost_lines AS c
    CROSS JOIN params AS p
    WHERE c.snapshot_id = p.snapshot_id
      AND c.cost_type IN (
        'CAPTURE_FEE', 'OUTBOUND', 'REVERSE_PICKUP',
        'INSPECTION', 'FULL_REFUND_FEE', 'SUPPORT'
      )
    GROUP BY c.order_id
),
normalized AS (
    SELECT
        o.order_id, o.final_status,
        COALESCE(cap.captured_vnd, 0) AS captured_vnd,
        COALESCE(ref.rental_refund_vnd, 0) AS rental_refund_vnd,
        COALESCE(ref.fee_refund_vnd, 0) AS fee_refund_vnd,
        COALESCE(cost.non_marketing_variable_cost_vnd, 0)
            AS non_marketing_variable_cost_vnd,
        -- Explicit recognized-revenue policy, NOT all customer cash.
        CASE
          WHEN o.final_status = 'RETAINED_SERVICE'
          THEN o.rental_price_quoted_vnd
             - COALESCE(ref.rental_refund_vnd, 0)
          ELSE 0
        END AS recognized_net_rental_vnd,
        CASE
          WHEN o.final_status = 'RETAINED_SERVICE'
          THEN o.service_fee_quoted_vnd
             - COALESCE(ref.fee_refund_vnd, 0)
          ELSE 0
        END AS earned_service_fee_vnd
    FROM cohort AS o
    LEFT JOIN capture_by_order AS cap
      ON cap.order_id = o.order_id
    LEFT JOIN refund_by_order AS ref
      ON ref.order_id = o.order_id
    LEFT JOIN cost_by_order AS cost
      ON cost.order_id = o.order_id
),
order_econ AS (
    SELECT
        n.*,
        n.rental_refund_vnd + n.fee_refund_vnd AS total_refund_vnd,
        n.captured_vnd - n.rental_refund_vnd - n.fee_refund_vnd
            AS cash_after_refund_vnd,
        ROUND(n.recognized_net_rental_vnd::numeric * 0.15)
            AS commission_vnd,
        (
          ROUND(n.recognized_net_rental_vnd::numeric * 0.15)
          + n.earned_service_fee_vnd
        ) AS platform_revenue_vnd,
        (
          n.recognized_net_rental_vnd
          - ROUND(n.recognized_net_rental_vnd::numeric * 0.15)
        ) AS partner_payout_vnd
    FROM normalized AS n
),
reconciled AS (
    SELECT
        e.*,
        e.platform_revenue_vnd
          - e.non_marketing_variable_cost_vnd AS contribution_vnd,
        (
          e.cash_after_refund_vnd
          - e.partner_payout_vnd
          - e.platform_revenue_vnd
        ) AS cash_reconciliation_gap_vnd
    FROM order_econ AS e
)
SELECT
    COALESCE(final_status, 'ALL_ORDERS') AS outcome,
    COUNT(*) AS orders,
    SUM(captured_vnd) AS captured_vnd,
    SUM(total_refund_vnd) AS refund_vnd,
    SUM(cash_after_refund_vnd) AS cash_after_refund_vnd,
    SUM(partner_payout_vnd) AS partner_payout_vnd,
    SUM(platform_revenue_vnd) AS platform_revenue_vnd,
    SUM(non_marketing_variable_cost_vnd) AS variable_cost_vnd,
    SUM(contribution_vnd) AS contribution_vnd,
    SUM(cash_reconciliation_gap_vnd) AS cash_reconciliation_gap_vnd
FROM reconciled
GROUP BY ROLLUP (final_status)
ORDER BY GROUPING(final_status), final_status;
~~~

### Kết quả kỳ vọng nếu bảng nguồn thực chứa chính xác ca 100 đơn

| Nhóm | Orders | Revenue | Non-marketing variable cost | Contribution |
| --- | ---: | ---: | ---: | ---: |
| RETAINED_SERVICE | **70** | **11.200.000** | **5.075.000** | **+6.125.000** |
| RETURN_FULL_REFUND | **20** | **0** | **2.430.000** | **−2.430.000** |
| CANCEL_BEFORE_CAPTURE | **10** | **0** | **0** | **0** |
| **ALL_ORDERS** | **100** | **11.200.000** | **7.505.000** | **+3.695.000** |

Cột `cash_reconciliation_gap_vnd` phải bằng **0** theo hợp đồng giản lược của ca. **Không dùng `COALESCE(cost,0)` để che mất cost ledger thực sự**: query đưa về 0 để tạo phép tính, còn QA bắt buộc phải kiểm **cost completeness theo trạng thái** trước khi công bố. Nếu source chưa có phí, mark `COST_PENDING` và báo provisional.

### Cách tránh ba lỗi dữ liệu đặc biệt nguy hiểm

1. **Không nhân gross booking:** aggregate refund/cost/payment ở `order_id` **trước** khi join, không dùng `COUNT(DISTINCT)` làm giải pháp cho `SUM()`.
2. **Không bỏ hàng hoàn có revenue 0:** bắt đầu từ **cohort tất cả placed orders** và LEFT JOIN nguồn; có 20 returns âm.
3. **Không lẫn snapshot:** `snapshot_id` trên order, capture, refund, cost phải cùng `data_as_of` và đã giải quyết tình huống late fee/return.

**SQL là thiết kế truy vấn minh họa, không khẳng định hệ thống nào có sẵn bốn bảng hoặc ghi nhận revenue theo policy này.** Trên dữ liệu thật cần thêm kiểm uniqueness và xử lý trạng thái `PENDING_REVIEW` trước khi dùng.

## 34. QA bắt buộc trước khi tin một con số lợi nhuận đóng góp

| Lớp | Kiểm tra | Nếu sai |
| --- | --- | --- |
| **Cohort** | `order_id` duy nhất; placed_at trong [start,end); không test/bot | Dừng và dedup/sửa cohort |
| **Maturity** | Đơn đã đủ follow-up/return window, refunds/cost tới đúng cutoff | Gắn provisional, không so các cohort chưa đủ tuổi |
| **Final state** | Một order chỉ thuộc retained/return/canceled hoặc pending riêng | Không ép thiếu thông tin thành không return |
| **Payment** | Capture IDs duy nhất, payment fee có base đúng, gateway settlements khớp | Reconcile provider ledger |
| **Refund** | Không refund vượt captured, không âm bất thường, fee/refund rental tách riêng | Quarantine/đối chiếu |
| **Revenue** | Agent vs principal, commission rate và earned service fee được xác nhận | Finance duyệt policy trước publish |
| **Partner payout** | Payout = net recognized booking − commission trong ca | Reconcile settlement |
| **Outbound shipping** | Đếm **90 dispatched** chứ không chỉ 70 retained | Gỡ bỏ thiếu chi phí đơn hoàn |
| **Return pickup** | Chỉ 20 abnormal full returns, shipment cost IDs duy nhất | Không gán normal rental handback là lỗi |
| **Inspection** | Chi phí kiểm hàng hoàn độc lập, không trùng pickup | Loại double booking |
| **Refund fee** | Charge 4.000 chỉ full returns trong ca; partial refunds miễn | Sửa policy matching |
| **Support** | Phân bổ 10k trên 90 dispatched, không trừ hai lần | Reconcile cost allocation |
| **Unit** | VND nguyên; cost/đơn, per placed, per dispatched ghi mẫu số | Chống sai lệch nghìn/triệu |
| **Reconciliation** | Cash−refund=payout+revenue, revenue−cost=CM | Không publish khi chênh không giải thích |
| **Completeness** | Báo count/value pending, quarantined, late invoices | Không coi missing as zero |
| **Segmentation** | Theo zone, partner, asset, channel, ticket, cohort age | Giảm mix-confounding |
| **Governance** | Data, Finance, Operations đồng xác nhận snapshot và metric | Chưa công bố khi thiếu phê duyệt |

### Test bất biến có tính cơ học

~~~text
Kỳ vọng cho đúng bộ dữ liệu giả định:
100 placed = 70 retained + 20 full returns + 10 pre-capture cancellations
 90 dispatched = 70 retained + 20 full returns
Capture:        92,250,000 VND
Refunds:        27,500,000 VND
Net customer:   64,750,000 VND
Partner payout: 53,550,000 VND
Platform rev:   11,200,000 VND
Payment fees:    2,025,000 VND
Outbound:        3,600,000 VND
Reverse pickup:    600,000 VND
Inspection:        300,000 VND
Refund fees:        80,000 VND
Support:           900,000 VND
Non-ad costs:    7,505,000 VND
Net CM:          3,695,000 VND

PASS iff:
  capture - refunds == net customer
  net customer == partner payout + platform revenue
  platform revenue - non-ad costs == net CM
  70*(+87,500) + 20*(-121,500) + 10*0 == net CM
~~~

## 35. Đề xuất cải thiện: ưu tiên tránh return bất thường hay giảm cước?

Có nhiều đòn bẩy nhưng **không thể kết luận nên chọn cái nào chỉ vì số chi phí lớn**.

### Đòn bẩy 1 — giảm lỗi dẫn đến full returns

- QA trước giao với checklist chất lượng/safety.
- Mô tả tài sản, tình trạng thực, ảnh và giá minh bạch.
- Xác nhận khả năng đáp ứng trước thanh toán/giao.
- Giao hàng đúng thời điểm, giảm hư hại/thiếu phụ kiện.

**Số học điều kiện:** giảm được một return thành retained giúp cải thiện **209.000 VND CM**, nhưng kiểm tra trước giao tốn tiền và có thể làm conversion giảm. Nên đo **incremental CM/placed order** cùng guardrails, không chỉ return rate.

### Đòn bẩy 2 — giảm outbound delivery

Cước lượt đi tổng **3,6 triệu**, bằng gần một nửa non-marketing variable costs (3,6/7,505≈**47,97%**). Đàm phán giảm 5.000/đơn dispatched với 90 đơn không đổi sẽ tiết kiệm:

\[
90(5.000)=\boxed{450.000\ \mathrm{VND}}.
\]

Nhưng carrier rẻ hơn có thể giao chậm, tăng full return hoặc support; phải so **tổng contribution sau phản ứng**, không chỉ phí vận chuyển báo giá.

### Đòn bẩy 3 — tối ưu reverse logistics

20 returns đang có reverse 600.000 và inspection 300.000. Giảm phí thu hồi 10.000/return, giữ tình trạng hàng và thời gian xử lý, tiết kiệm:

\[
20(10.000)=\boxed{200.000\ \mathrm{VND}}.
\]

Nếu bỏ inspection làm hư hại tài sản hoặc gian lận tăng, saving ngắn hạn có thể bị đảo bằng chi phí rủi ro.

### Đòn bẩy 4 — tối ưu payment provider

Một mức giảm phí **0,2 điểm phần trăm** trên capture 1.025.000 của 90 đơn cho lợi ích giả định:

\[
90(0,002)(1.025.000)=\boxed{184.500\ \mathrm{VND}}.
\]

Nhưng có thể đổi payment failure rate, chargeback policy và thời điểm settlement. Cần so **fees + success rate + disputes**, không chỉ price list.

### Đòn bẩy 5 — định giá và cấu trúc phí

Nếu tăng service fee 5.000/đơn retained mà không đổi volume/return (một giả định mạnh), revenue tăng \(70(5.000)=350.000\). Tuy nhiên captured amount và payment fee theo % cũng tăng với các đơn đã capture, customer conversion có thể giảm, fee refunds của returned có thể tăng; không thể khẳng định **CM tăng đúng 350.000** khi tính đầy đủ reaction. Cần mô phỏng elasticity/giá và kiểm chứng.

**Khuyến nghị không xếp ưu tiên chỉ theo tiết kiệm thô:** lựa chọn phải xét chi phí triển khai, xác suất hiệu quả, độ tin cậy, rủi ro khách/đối tác và giá trị gia tăng thực sau tất cả chi phí.
## 36. Mẫu báo cáo quyết định một trang

> **Câu hỏi:** Sau thanh toán, vận chuyển và hàng hoàn bất thường, mỗi đơn đặt thuê còn bao nhiêu lợi nhuận đóng góp? Đòn bẩy nào đáng kiểm chứng?  
> **Tập dữ liệu:** 100 đơn đặt giả định từ 01–07/11/2026 (giờ Việt Nam), chốt final status đến 15/12/2026: **70 retained**, **20 full returns**, **10 pre-capture cancellations**. Có **90 đơn captured/dispatched**.  
> **Định nghĩa kinh tế:** Nền tảng là agent. Một retained order thu capture **1.025.000 VND**, refund một phần **100.000**, platform revenue **160.000**. Capture fee **22.500**, outbound **40.000**, support **10.000**, nên CM retained **+87.500 VND**. Một full return refund cả tiền thuê và fee; revenue 0 nhưng vẫn chịu capture **22.500**, outbound **40.000**, reverse **30.000**, inspection **15.000**, full-refund fee **4.000**, support **10.000**, nên CM **−121.500 VND**.  
> **Kết quả đã chốt của bộ số giả định:** 92,25 triệu capture, 27,5 triệu refund, 64,75 triệu net cash = 53,55 triệu partner payout + 11,2 triệu platform revenue; variable costs 7,505 triệu → **CM cohort +3,695 triệu VND**, tương đương **36.950 VND/placed order**. Return rate **20/90 =22,22% trên dispatched**.  
> **Ngưỡng:** với 90 dispatched và unit economics không đổi, return-rate hòa vốn trước marketing khoảng **41,87%**; nếu phân bổ thêm **3 triệu marketing**, ngưỡng giảm còn **25,92%** và contribution sau marketing chỉ **+695.000**. Sau fixed overhead giả định **1,2 triệu**, kết quả vận hành giản lược **−505.000**.  
> **Độ nhạy:** chỉ cần 9 đơn retained chuyển thành full return thì CM trước marketing còn **1,814 triệu**, sau marketing **−1,186 triệu**. Outbound tăng 10.000/đơn dispatched khiến CM sau marketing **−205.000**.  
> **Khuyến nghị:** Ưu tiên đối soát phí gateway/late refunds và phân loại hàng hoàn bất thường với trả tài sản cuối thuê; chọn một biện pháp QA trước giao hoặc giảm cước để **thử nghiệm có đối chứng**. Đo **incremental CM/placed order** cùng cancellation, on-time delivery, refunds, support và partner quality. Không quyết định chỉ từ CM của 70 đơn retained.  
> **Giới hạn:** số giả định đồng nhất giá trị đơn, chưa có CAC theo user, kết quả ròng sau thuế, phương sai thực nghiệm hoặc ước lượng tác động nhân quả. Cần Finance/Operations/Data xác nhận định nghĩa trước khi dùng để chi tiền thật.

### Câu khuyến nghị không nên dùng

“70 đơn thành công đều lãi 87.500, vậy chúng ta có biên tốt và không cần quan tâm hàng hoàn.”

Câu này **bỏ sót 2,43 triệu CM âm của 20 full returns**. Cách nói đúng là: **“CM retained +87.500/order; CM returned −121.500/order; tổng cohort +3.695.000 trước marketing, với độ nhạy cao với return rate và outbound cost.”**

## 37. Những lỗi thường gặp và cách phát hiện

| Cách làm sai | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi 1.000.000 giá thuê là doanh thu nền tảng | Phóng đại revenue agent | Reconcile commission + fee, 160.000 retained |
| Gọi 1.025.000 capture là revenue | Gồm tiền đối tác và fee, chưa refunds | Cash ledger tách platform revenue |
| Trừ refund full return khỏi revenue lần thứ hai | Revenue đã đảo về 0; double count | Ghi net revenue cuối lifecycle theo policy |
| Tính gateway fee trên platform revenue 160.000 | Bỏ phí xử lý tiền thuê thu hộ | Tính trên capture 1.025.000 |
| Tính gateway fee trên cash sau refund 925.000 | Sai base fee đã charged lúc capture | Dùng provider fee ledger hoặc original capture |
| Đảo cả phí gateway khi refund | Giả định provider hoàn fee không có căn cứ | Contract fee policy, non-refundable |
| Quên phí fixed 2.000/capture | Thiếu phần per-transaction cost | 2% × capture + fixed × số captures |
| Trừ refund fee 4.000 trên mọi partial refund | Sai policy ví dụ; chi phí ảo | Chỉ 20 full returns có fee trong ca |
| Tính outbound chỉ trên 70 retained | Quên 20 returned vẫn từng được giao | Outbound trên 90 dispatched |
| Coi reverse pickup đã nằm trong outbound 40.000 | Thiếu 600.000 hoặc double count nếu contract khác | Tách outbound và reverse theo invoice |
| Gộp trả tài sản bình thường thành return bất thường | Return rate và chi phí lỗi tăng giả | Tách normal rental handback với refund/abnormal return |
| Coi full return có revenue 160.000 | Chưa đảo commission + service fee theo policy | Revenue 0 nhưng costs vẫn dương |
| Coi cancel trước capture giống return sau giao | Gán phí payment/shipping sai | State machine và event clocks riêng |
| Bỏ 10 canceled khỏi mẫu số placed mà không ghi | Per-placed CM và conversion bị sai | 100 placed, 90 dispatched, 70 retained |
| Lọc chỉ revenue >0 rồi tính tổng CM | Mất 20 đơn negative | Bắt đầu từ cohort 100 orders |
| Dùng 20/70 làm return rate | Mẫu số 70 không là dispatched | Return rate =20/90=22,22% |
| Dùng 90/90 refund incidence làm full-return rate | Partial refunds cũng được tính | Tách has_refund vs full_return |
| Gọi +87.500 CM/order là CM của cả cohort | Chỉ thuộc retained | Cohort CM/placed =36.950 |
| Gọi 3,695 triệu “lợi nhuận ròng” | Chưa marketing, overhead, thuế | Đặt nhãn contribution trước marketing |
| Gọi 3 triệu marketing/100 orders là CAC | Thiếu unique new customers | Marketing/placed order, không CAC |
| Trừ marketing cả trong costs/order lẫn sau CM | Double count | Một lần theo scope đã chốt |
| Gộp fixed overhead vào variable CM tùy tiện | Ngưỡng unit economics méo | Tách CM, after marketing, operating result |
| Dùng ngưỡng return rate 41,87% khi xét sau marketing | Bỏ 3 triệu cost | Dùng ngưỡng 25,92% sau marketing |
| Gọi 25,92% là chuẩn ngành | Chỉ đúng với unit economics giả định | Báo model, timeframe, cost scope |
| Dùng return chưa quan sát = not-return | Right censoring/immature cohorts | PENDING_MATURITY hoặc forecast tách riêng |
| Bỏ invoice pickup đến muộn khỏi tháng đặt | CM tạm bị cao | Snapshot/as-of và restatement |
| JOIN refunds × cost_lines rồi SUM gross | Nhân số tiền nhiều lần | Aggregate từng nguồn về order ID |
| COUNT(DISTINCT order_id) để “sửa” SUM | Count đúng nhưng tiền vẫn nhân | Join one-to-one theo order grain |
| Bỏ missing costs thành 0 không cảnh báo | Margin cao giả | Completeness flags, pending cost |
| Khẳng định tránh 1 return chắc tiết kiệm 209.000 | Có thể precheck tốn phí và đổi conversion | Tính incremental net CM với thử nghiệm |
| Chọn carrier chỉ vì cước thấp | Giao chậm, lỗi hàng, refund cao | So toàn bộ CM và guardrails |
| Tính return threshold theo placed mà dùng dispatched formula | Mẫu số không khớp | Ghi r=returns/dispatched và d=dispatched/placed |
| Tưởng 100 orders là 100 khách mới | Order khác user grain | Dùng unique acquired users để tính CAC/CLV |
| Lấy kết quả giả định làm báo cáo doanh nghiệp thật | Không có nguồn hay validation | Gắn nhãn synthetic và yêu cầu ledger thật |

## 38. Bài tập thực hành: tính contribution sau thanh toán, vận chuyển và hoàn hàng

**Chỉ dùng đúng bộ số 100 orders ở bài**: 70 retained, 20 full returns, 10 canceled pre-capture; 90 captured+dispatched. Mọi tiền tính bằng VND trừ khi có ghi đơn vị khác. Các câu hỏi “nếu” là **kịch bản độc lập**.

### Phần A — hiểu trạng thái và waterfall tiền

1. Vì sao “trả tài sản thuê đúng kỳ” không tự là hàng hoàn bất thường?
2. Tổng số đơn `placed`, `dispatched` và `retained` là bao nhiêu?
3. Với 1 triệu rental và fee 25.000, captured amount của một đơn đã thu tiền là bao nhiêu?
4. Đơn retained hoàn một phần rental 100.000: net rental booking là bao nhiêu?
5. Commission 15% của net rental retained là bao nhiêu?
6. Platform revenue một đơn retained là bao nhiêu?
7. Partner payout retained là bao nhiêu?
8. Cash customer sau partial refund một đơn retained là bao nhiêu? Kiểm cash=payout+revenue.
9. Full return hoàn đủ rental và service fee: refund total và revenue cuối cùng là bao nhiêu?
10. Đơn cancel trước capture có tiền capture, refund và vận chuyển bao nhiêu trong ca?

### Phần B — phí thanh toán, vận chuyển và unit CM

11. Tính phí capture theo 2% × 1.025.000 + 2.000.
12. Vì sao không tính phí capture trên 925.000 cash ròng sau refund?
13. Tổng capture fees của 90 đơn là bao nhiêu?
14. Tổng phí full refund 4.000 × 20 orders là bao nhiêu?
15. Tổng outbound delivery 40.000 × 90 là bao nhiêu?
16. Tổng reverse pickup 30.000 × 20 là bao nhiêu?
17. Tổng inspection 15.000 × 20 là bao nhiêu?
18. Tổng support 10.000 × 90 là bao nhiêu?
19. Tính non-marketing variable costs trên một retained order.
20. Tính CM trên một retained order.
21. Tính non-marketing costs trên một returned order và CM returned.
22. Tại sao một full return có revenue 0 mà vẫn có CM âm lớn?
23. Tính contribution thay đổi nếu một retained order chuyển thành full return, mọi điều khác không đổi.

### Phần C — tổng cohort, mẫu số và hòa vốn

24. Tính tổng captured cash, refunded cash và net cash của 100 orders.
25. Tính total partner payout, recognized platform revenue và kiểm cash reconciliation.
26. Tính tổng non-marketing variable costs cohort.
27. Tính total contribution từ revenue−cost và bằng cách cộng theo ba trạng thái.
28. Tính CM trên placed order và dispatched order.
29. Vì sao 3.695.000/70 khác 6.125.000/70?
30. Tính full-return rate trên dispatched và trên placed.
31. Tính refund incidence trên dispatched: tại sao không bằng full-return rate?
32. Tính contribution sau 3 triệu marketing và kết quả sau 1,2 triệu fixed overhead phân bổ.
33. Suy ra công thức \(CM=90(87.500-209.000r)\) và ngưỡng \(r\) hòa vốn trước marketing.
34. Tính ngưỡng \(r\) hòa vốn sau marketing 3 triệu, so với return rate hiện tại.
35. Tính ngưỡng \(r\) hòa vốn sau cả marketing và fixed overhead đã phân bổ.

### Phần D — độ nhạy và ứng dụng

36. Nếu 9 đơn retained chuyển thành full returns, còn 61 retained/29 returned/10 cancel, CM trước và sau marketing là bao nhiêu?
37. Nếu outbound tăng thêm 10.000 trên mọi dispatched, CM trước và sau marketing đổi thành bao nhiêu?
38. Nếu rate gateway tăng từ 2% lên 2,5% (fixed 2.000 vẫn giữ), CM cohort còn bao nhiêu?
39. Nếu precheck 5.000 trên 90 dispatched, cần tránh **ít nhất mấy returns thực** để CM tăng, giả sử mỗi return tránh được chuyển thành retained?
40. Mô tả vì sao một order có 2 refund lines và 3 cost lines có thể nhân tiền khi join; nêu cách khắc phục.
41. Đề xuất cách xác minh chính sách giảm hàng hoàn có **lợi ích tăng thêm**; nêu ít nhất hai guardrails.
42. Viết memo khoảng **120–180 từ** gửi Finance/Operations: khác biệt gross/agent revenue/CM, tổng cohort, hàng hoàn, ngưỡng và bước kiểm chứng.

## 39. Tự đối chiếu bài tập

1. Trả tài sản **theo hợp đồng thuê** là hành trình hoàn tất bình thường; **full return bất thường** sau giao có khiếu nại và refund tiền dịch vụ.
2. **100 placed**, **90 dispatched**, **70 retained**.
3. \(1.000.000+25.000=\boxed{1.025.000\ \mathrm{VND}}\).
4. \(1.000.000-100.000=\boxed{900.000\ \mathrm{VND}}\).
5. \(900.000\times15\%=\boxed{135.000\ \mathrm{VND}}\).
6. \(135.000+25.000=\boxed{160.000\ \mathrm{VND}}\).
7. \(900.000-135.000=\boxed{765.000\ \mathrm{VND}}\).
8. \(1.025.000-100.000=\boxed{925.000}=765.000+160.000\).
9. Refund \(\boxed{1.025.000}\); commission và fee đảo hết nên **platform revenue 0**.
10. Theo giả định hẹp: **capture 0, refund 0, outbound/reverse 0**; hệ thống thật có thể thu cancel/authorization costs.
11. \(0,02(1.025.000)+2.000=\boxed{22.500\ \mathrm{VND}}\).
12. Gateway tính phí **trên original capture**, không trả lại fee khi refund; 925.000 là cash net sau điều chỉnh.
13. \(90(22.500)=\boxed{2.025.000\ \mathrm{VND}}\).
14. \(20(4.000)=\boxed{80.000}\).
15. \(90(40.000)=\boxed{3.600.000}\).
16. \(20(30.000)=\boxed{600.000}\).
17. \(20(15.000)=\boxed{300.000}\).
18. \(90(10.000)=\boxed{900.000}\).
19. \(22.500+40.000+10.000=\boxed{72.500\ \mathrm{VND}}\).
20. \(160.000-72.500=\boxed{+87.500\ \mathrm{VND}}\).
21. \(22.500+40.000+30.000+15.000+4.000+10.000=\boxed{121.500}\); CM \(\boxed{-121.500\ \mathrm{VND}}\).
22. Revenue đảo về 0, nhưng **capture fee non-refundable, outbound sunk, reverse/inspection/refund/support** vẫn phải trả.
23. \(-121.500-(+87.500)=\boxed{-209.000\ \mathrm{VND}}\), gồm revenue mất 160.000 và chi phí thêm 49.000.
24. Captured \(90(1.025.000)=\boxed{92.250.000}\). Refund \(70(100.000)+20(1.025.000)=\boxed{27.500.000}\). Net cash \(\boxed{64.750.000}\).
25. Payout \(70(765.000)=\boxed{53.550.000}\); revenue \(70(160.000)=\boxed{11.200.000}\); tổng \(\boxed{64.750.000}\) bằng net cash.
26. Capture fees 2.025.000 + outbound 3.600.000 + reverse 600.000 + inspection 300.000 + full refund fee 80.000 + support 900.000 = \(\boxed{7.505.000}\).
27. Revenue−cost \(11.200.000-7.505.000=\boxed{3.695.000}\). Theo trạng thái: \(70(87.500)+20(-121.500)+10(0)=\boxed{3.695.000}\).
28. Per placed \(3.695.000/100=\boxed{36.950}\); per dispatched \(3.695.000/90\approx\boxed{41.055,56\ \mathrm{VND}}\).
29. \(3.695.000/70\approx52.785,71\) dùng **CM toàn cohort** có returns âm; \(6.125.000/70=87.500\) dùng **chỉ CM retained**.
30. On dispatched \(20/90=\boxed{22,22\%}\); on placed \(20/100=\boxed{20\%}\).
31. Cả 90 dispatched đều được refund (**70 partial + 20 full**), incidence \(90/90=\boxed{100\%}\). Không phải 90 order return vật lý.
32. \(3.695.000-3.000.000=\boxed{+695.000}\); sau fixed \(695.000-1.200.000=\boxed{-505.000}\), chưa là net income đầy đủ.
33. Gọi \(r\) là full returns/dispatched; CM/order kỳ vọng \(87.500(1-r)-121.500r=87.500-209.000r\). Hòa vốn \(r=87.500/209.000\approx\boxed{41,87\%}\).
34. Sau marketing: \(r=(90\times87.500-3.000.000)/(90\times209.000)\approx\boxed{25,92\%}\), cao hơn 22,22% chỉ khoảng **3,70 pp**.
35. Sau thêm fixed 1,2 triệu: \(r=(7.875.000-3.000.000-1.200.000)/(18.810.000)\approx\boxed{19,54\%}\).
36. 61 retained, 29 returned: \(61(87.500)-29(121.500)=\boxed{1.814.000}\); sau marketing \(\boxed{-1.186.000}\).
37. Cost tăng \(90(10.000)=900.000\); CM trước marketing \(\boxed{2.795.000}\), sau marketing \(\boxed{-205.000}\).
38. Fee tăng 0,5 pp trên 90 capture = \(90(0,005)(1.025.000)=461.250\); CM còn \(\boxed{3.233.750\ \mathrm{VND}}\).
39. Precheck cost \(90(5.000)=450.000\); chênh CM khi tránh một return =209.000; \(450.000/209.000\approx2,15\), nên **ít nhất 3 returns thực** (nguyên) mới tạo cải thiện dương.
40. JOIN tạo **6 hàng/order**, các SUM gross/refund/cost bị nhân; phải **aggregate payment/refund/cost về order ID**, rồi join với canonical order một–một.
41. Có thể randomize **order/partner** đủ điều kiện trước kiểm tra; dùng **ITT** theo nhóm được gán, đo **CM/placed order** sau đủ follow-up, cùng cancellation, delivery delay, partner satisfaction, refunds, inspection cost và cost of test. Kiểm interference khi một partner có nhiều đơn.
42. Memo đạt nếu nêu đúng 100/90/70/20/10; revenue retained 160k và CM retained +87,5k, return CM −121,5k; total CM +3,695m trước marketing; after marketing +695k, sau fixed −505k; full-return rate 22,22% trên dispatched, ngưỡng sau marketing 25,92%, sensitivity và kế hoạch QA/thử nghiệm, tách số giả định khỏi tác động đã đo.

## 40. Checklist triển khai theo vai trò

~~~text
PHẠM VI / TRẠNG THÁI
[ ] Cohort placed_at [start,end) và data_as_of đã chốt.
[ ] Mỗi order_id duy nhất trong một snapshot.
[ ] Normal asset return đúng kỳ thuê khác abnormal full return/refund.
[ ] Retained/returned/pre-capture canceled loại trừ lẫn nhau.
[ ] Pending maturity, unresolved disputes và data errors có nhóm riêng.
[ ] Không tính người dùng như order; CAC chỉ khi có unique acquired users.

REVENUE / CASH
[ ] Platform principal hay agent được Finance xác nhận.
[ ] Gross booking, fee, payment capture, rental refund, fee refund tách.
[ ] Net rental và hoa hồng tính trên base đúng hợp đồng.
[ ] Service fee earned khi retained, đảo khi full return theo policy.
[ ] Partner payout và platform revenue đối soát với cash net.
[ ] Refund không bị trừ khỏi revenue đã ghi ròng lần thứ hai.
[ ] Thuế gián thu, deposit và chargebacks (nếu có) xử lý riêng.

PHÍ THANH TOÁN
[ ] Phí theo rate + fixed dựa trên từng capture, không trên net cash.
[ ] Non-refundable gateway fee khi return được giữ như chi phí.
[ ] Không tính phí xử lý full refund lên partial refund sai policy.
[ ] Một capture_id/payment_fee_id không bị nhân bởi retry/join.
[ ] Settlement fees và refunds đã đủ maturity/cutoff.

VẬN CHUYỂN / RETURN
[ ] Outbound cost tính trên 90 dispatched, gồm 20 returned.
[ ] Reverse pickup chỉ trên abnormal full returns theo hợp đồng.
[ ] Inspection/repair/refund/support không bị ghi hai lần.
[ ] Chi phí normal handback của rental được xác minh ai chịu.
[ ] Carrier invoices, delivered_at, return_received_at được reconcile.
[ ] Order hủy trước capture có cost thật không? Không mặc định 0.

CONTRIBUTION / MẪU SỐ
[ ] CM/order retained +87.500, returned -121.500 trong ca.
[ ] Revenue 11,2m; non-marketing costs 7,505m; CM 3,695m.
[ ] Refund/capture/partner/cash reconciliations bằng 0 gap.
[ ] CM/placed 36.950, CM/dispatched ~41.055,56.
[ ] Full-return rate=20/90, không nhầm 20/100 hay 90/90.
[ ] Ghi rõ before-marketing/after-marketing/after-fixed.
[ ] Marketing spend và fixed không double counted trong CM.
[ ] Ngưỡng return BE trước marketing 41,87%, sau marketing 25,92%.
[ ] Chỉ số có đơn vị và denominator theo cohort/window.

NHẠY CẢM / QUYẾT ĐỊNH
[ ] Kiểm outbound/rate/capture fee, reverse, inspection và return mix.
[ ] Kịch bản nêu assumptions, không gọi CI/forecast đã kiểm chứng.
[ ] Tránh CM +87.500 retained làm đại diện cho toàn 100 orders.
[ ] Kiểm costs âm, pending cost hoặc invoice chưa ghi; không fill 0 mù.
[ ] Can thiệp tính incremental costs và impact lên conversion.
[ ] Xác minh bằng experiment/holdout theo unit thích hợp.
[ ] Guardrails: cancel, refund, quality, delivery, support, partners.
[ ] Team Finance/Operations/Data đồng duyệt metric definition và memo.

KỸ THUẬT / TRUY VẾT
[ ] Refund lines, payment captures, shipment/cost lines aggregate về order.
[ ] Không JOIN nhiều–nhiều rồi SUM gross/payment/shipping.
[ ] Snapshot version, source cutoffs, pipeline version được lưu.
[ ] Có raw-to-curated reconciliation và report missing/quarantined.
[ ] Có readback file Markdown và YAML status nếu đang author Knowledge.
~~~

## 41. Kết luận: hàng hoàn có doanh thu 0 nhưng chi phí không biến mất

Với bộ dữ liệu giả định **100 đơn đặt thuê**, **90 đơn đã thu tiền và giao** tạo ra **70 đơn retained** và **20 đơn hoàn bất thường**, còn **10 đơn hủy trước capture** không phát sinh variable cost theo hợp đồng minh họa. Một đơn retained có **160.000 VND doanh thu nền tảng** và **87.500 VND contribution** sau phí thanh toán, outbound và support. Ngược lại, full return được hoàn toàn bộ tiền thuê lẫn service fee; doanh thu nền tảng trở về **0** nhưng vẫn chịu **121.500 VND chi phí**, tạo **CM −121.500 VND/đơn**.

Cả cohort có capture **92,25 triệu**, hoàn tiền **27,5 triệu**, net cash **64,75 triệu**. Sau trả đối tác **53,55 triệu**, revenue nền tảng là **11,2 triệu**; trừ đủ **7,505 triệu** phí thanh toán, vận chuyển, chiều về, kiểm định, refund và support, contribution chỉ còn **3,695 triệu VND** — tương đương **36.950 VND/placed order**. Nếu có **3 triệu marketing** phân bổ riêng, contribution chỉ còn **695.000 VND**, và sau fixed overhead giả định **1,2 triệu**, kết quả vận hành giản lược là **−505.000 VND**.

Tỷ lệ full return **20/90 =22,22%** thấp hơn ngưỡng hòa vốn contribution trước marketing **41,87%**, nhưng rất gần ngưỡng sau marketing **25,92%**. Chín trường hợp chuyển từ retained sang full return hoặc outbound tăng 10.000/đơn đã đủ để khiến contribution sau marketing âm trong các kịch bản độc lập.

**Ghi nhớ:** Muốn tính lợi nhuận đóng góp đáng tin, hãy giữ **mọi order âm trong cohort**, tính **phí thanh toán theo capture và policy refund**, ghi cả **vận chuyển lượt đi đã phát sinh lẫn chiều thu hồi**, phân biệt **normal rental return với full refund bất thường**, đối soát **cash–payout–revenue**, báo **đúng mẫu số/tầng chi phí** và chỉ khuyến nghị can thiệp sau khi đánh giá **incremental contribution cùng guardrails**.










