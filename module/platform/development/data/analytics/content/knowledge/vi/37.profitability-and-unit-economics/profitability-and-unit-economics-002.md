# Phân loại chi phí biến đổi và chi phí cố định trong phạm vi quyết định

Một nền tảng cho thuê đang cân nhắc tăng số giao dịch hoàn tất từ **1.000 lên 1.400 lượt mỗi tháng**. Nếu lấy tổng chi phí hiện tại chia cho 1.000 giao dịch, rồi nhân chi phí bình quân ấy với 400 giao dịch bổ sung, ta có thể kết luận sai rằng việc mở rộng quá tốn kém. Ngược lại, nếu chỉ nhân chi phí thanh toán và hỗ trợ **trên mỗi giao dịch** mà quên khoản mở thêm ca trực khi vượt **1.200 giao dịch/tháng**, ta lại đánh giá quá cao lợi nhuận. Cả hai sai lầm đến từ việc phân loại chi phí không gắn với **quyết định, động lực phát sinh chi phí và phạm vi công suất**.

Câu hỏi đúng không chỉ là **“Khoản chi này cố định hay biến đổi?”**, mà là:

> **“Nếu thực hiện quyết định cụ thể này, trong khoảng thời gian và quy mô đang xét, khoản chi nào sẽ thay đổi, thay đổi theo tác nhân nào và những khoản nào có thể tránh được?”**

Một khoản lương cố định theo tháng có thể không đổi khi tăng 100 giao dịch trong tuần tới, nhưng sẽ cần tuyển thêm nhân sự nếu tăng khối lượng liên tục trong sáu tháng. Một phí xử lý thanh toán thường biến đổi theo giao dịch nhưng có thể bao gồm cả phí tối thiểu cố định; chi phí hạ tầng có thể cố định ở một tier rồi tăng **theo bậc** khi vượt ngưỡng tải. Vì vậy, **“cố định” hay “biến đổi” là thuộc tính của chi phí *trong một phạm vi phân tích xác định*, không phải nhãn vĩnh viễn của một hóa đơn**.

Bài **“Phân loại chi phí biến đổi và chi phí cố định trong phạm vi quyết định”** nằm trong chương **Lợi nhuận và hiệu quả đơn vị** của module **DATA_ANALYTICS**. Module giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài đưa ra **quy tắc phân loại, ví dụ marketplace cho thuê, công thức contribution, kịch bản công suất, cầu nối lợi nhuận, cách ước lượng cost behavior, SQL/Python/R, bài tập có lời giải và checklist**.

*Toàn bộ tên khoản chi, kỳ, đơn vị tiền và giá trị số dưới đây là **dữ liệu giả định phục vụ học tập**, không phải chi phí của tổ chức thực. Những ví dụ độc lập được ghi rõ và không được cộng lẫn nhau. Trong từng bảng cần phân biệt **triệu VND** với **nghìn VND**.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Nêu đúng **decision object**, **cost object**, **activity driver**, **time horizon** và **relevant range** trước khi dán nhãn chi phí.
2. Phân biệt **variable, fixed, step-fixed, mixed/semi-variable, capacity-dependent** và chi phí có tính **phi tuyến**.
3. Không nhầm **direct/indirect** với **variable/fixed**, hoặc **product cost/period cost** với **relevant/irrelevant**.
4. Phân biệt chi phí **avoidable, incremental, sunk, committed, opportunity** và chi phí phân bổ khi ra quyết định.
5. Tính **unit contribution**, **tổng contribution**, **contribution margin ratio**, **operating result trong phạm vi chi phí** và **break-even**.
6. Dựng cầu nối **doanh thu nền tảng → biến phí → contribution → định phí → kết quả đóng góp sau định phí**.
7. Tính đúng tác động của **đổi sản lượng** khi chưa/vừa/vượt ngưỡng công suất.
8. Xử lý các khoản **marketing, voucher, refund, cloud, nhân sự, payment fee, support** theo cơ chế thực tế thay vì theo tên.
9. Phân biệt **average allocated cost** với **incremental/marginal relevant cost**, tránh lấy cost bình quân làm quyết định giá.
10. Chỉ ra các giới hạn của **high-low method**, hồi quy chi phí, và giả định linear cost trong một khoảng hoạt động.
11. Tạo kịch bản và đối soát bằng **SQL PostgreSQL, Python pandas và R base** từ dữ liệu tự chứa.
12. Viết khuyến nghị cho quản lý với giả định, tính bất định và những dữ liệu cần kiểm chứng.

## 1. Cùng một khoản chi có thể có nhiều cách phân loại đúng

Giả sử doanh nghiệp thuê một nhóm chăm sóc khách hàng trả lương cố định 90 triệu VND/tháng. Có thể đồng thời mô tả khoản này là:
- **Fixed trong ngắn hạn** khi tăng từ 1.000 lên 1.100 giao dịch mà không đổi ca trực hoặc nhân sự.
- **Step-fixed trong trung hạn** nếu vượt công suất buộc thuê thêm một nhóm.
- **Direct cost của chức năng customer support** nếu cost object là bộ phận hỗ trợ.
- **Indirect cost đối với từng booking** nếu không thể truy vết 90 triệu tới một giao dịch cụ thể.
- **Avoidable trong một quyết định đóng hoàn toàn bộ phận ở dài hạn** nếu hợp đồng lao động và pháp lý cho phép giảm chi thực.
- **Unavoidable trong quyết định chạy thêm một chiến dịch marketing tuần tới** nếu nhân sự vẫn được trả lương như cũ.

Không có mâu thuẫn: mỗi cách gọi trả lời **một câu hỏi khác nhau**.

### 1.1. Một cost-classification contract nên có năm trường

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Decision** | Đang quyết định thay đổi điều gì? | Mở rộng 1.000 → 1.400 bookings/tháng |
| **Cost object** | Chi phí được quy về đơn vị nào? | Completed booking, customer, listing, market, team |
| **Driver** | Hoạt động nào làm cost thay đổi? | Số booking thành công, thanh toán, ticket, seat, listing |
| **Horizon** | Xét tuần, tháng, quý hay năm? | Một tháng vận hành hoặc sáu tháng kế hoạch |
| **Relevant range** | Trong dải hoạt động nào công thức đúng? | Base team xử lý tối đa 1.200 bookings/tháng |

Đừng để một báo cáo ghi “support cost cố định” mà không có **horizon** và **capacity**. Khi so nhiều phương án, phải giữ cùng contract hoặc ghi rõ sự khác biệt.

### 1.2. Bốn loại câu hỏi ra quyết định

- **Pricing:** Nhận thêm một đơn booking ở giá thấp có tạo contribution dương không, khi có công suất dư?
- **Capacity:** Có nên thuê thêm đội để xử lý số booking vượt ngưỡng không?
- **Channel acquisition:** Có nên chi thêm 60.000 VND để thu hút một booking hợp lệ, với xác suất và margin nào?
- **Keep/stop:** Có nên dừng một thị trường, sản phẩm hay nhóm khách khi một số khoản “allocated overhead” vẫn tồn tại dù dừng?

Mỗi quyết định có **relevant costs** khác nhau. Không dùng một bảng chi phí bình quân của tháng làm đáp án cho tất cả.

## 2. Xác định unit và doanh thu trước khi nói về unit economics

Trên nền tảng cho thuê có thể có nhiều đơn vị:
- **Listing:** Tin đăng/tài sản có thể cho thuê.
- **Request:** Yêu cầu liên hệ hoặc đặt thuê.
- **Booking:** Đơn được chấp nhận/đặt thành công, nhưng có thể bị hủy.
- **Completed rental:** Giao dịch thực hoàn tất theo policy, sau đối soát refund.
- **Transacting user:** Người dùng có ít nhất một completed rental.
- **B2B account:** Một doanh nghiệp sở hữu nhiều listings/users và có thể trả phí thuê bao.

Nếu muốn phân tích **unit contribution per completed booking**, denominator là **completed bookings**, không phải **số request**, **số tài khoản**, hay **GMV**.

### 2.1. GMV không phải doanh thu toàn bộ của nền tảng

Ví dụ một rental booking có GMV **1.500.000 VND**, với nền tảng thu **20% service fee/take rate**:

\[
GMV_{booking}=1{,}5\text{ triệu VND},
\]

\[
PlatformRevenue_{booking}
=1{,}5\times20\%
=\boxed{0{,}30\text{ triệu VND}}.
\]

1,2 triệu còn lại có thể thuộc chủ tài sản, chưa kể thuế/chi phí pass-through theo hợp đồng. Không dùng 1,5 triệu làm “doanh thu platform” nếu nền tảng chỉ hưởng 0,3 triệu.

### 2.2. Unit phải khớp với cost driver

- **Payment processing fee:** Có thể phụ thuộc **giá trị thanh toán** hoặc số giao dịch, không nhất thiết một mức phẳng mỗi booking.
- **Support:** Có thể phụ thuộc số ticket, thời gian xử lý và loại sự cố, không chỉ số orders.
- **Fraud/risk:** Có thể phụ thuộc GMV, địa bàn, cohort hoặc đối tác; dùng expected cost cần nêu phương pháp.
- **Hosting:** Có thể phụ thuộc requests, bytes, storage hoặc bậc capacity.
- **Acquisition incentive:** Có thể phụ thuộc first-paying customer, referral, completed booking hoặc redeemed coupon.
- **Shared payroll:** Thường cố định trong kỳ ngân sách tới một ngưỡng workload.

Một mô hình bình quân theo booking là **xấp xỉ hữu ích trong một mix cố định**, không phải quy luật rằng mỗi loại đơn gây cùng chi phí.

## 3. Biến phí: tổng tiền đổi khi hoạt động thay đổi

**Variable cost (chi phí biến đổi)** là khoản mà **tổng chi phí trong phạm vi xét** thay đổi theo một activity driver, nếu giữ các điều kiện khác không đổi. Trong mô hình tuyến tính đơn giản:

\[
VC(Q)=vQ,
\]

trong đó:
- \(Q\) là số units đủ điều kiện, ví dụ completed bookings/tháng.
- \(v\) là biến phí trên mỗi unit.
- \(VC(Q)\) là tổng biến phí.

Khi \(Q=0\), chi phí thành phần \(vQ=0\) theo mô hình. Trong thực tế có thể có minimum fee, free tier, cap hoặc mức phí lũy tiến làm mô hình không còn chính xác ngoài dải phù hợp.

### 3.1. Tổng biến phí và biến phí/unit

Nếu phí xử lý bình quân 18.000 VND/booking:

| Completed bookings | Tổng payment fee | Payment fee/booking |
| ---: | ---: | ---: |
| **500** | **9 triệu VND** | **18.000 VND** |
| **1.000** | **18 triệu VND** | **18.000 VND** |
| **1.400** | **25,2 triệu VND** | **18.000 VND** |

**Tổng tăng theo \(Q\)** nhưng **đơn giá \(v\) không đổi** trong giả định. Không gọi payment fee “fixed” chỉ vì cost per booking bằng nhau.

### 3.2. Biến phí có thể không tỷ lệ với số booking

Phí payment gateway được tính **1,2% GMV**: nếu GMV/booking thay đổi, phí theo booking không còn cố định 18.000 VND. Khi đó một công thức đúng hơn là:

\[
PaymentCost
=\sum_{j\in CompletedOrders}
GMV_j\times1{,}2\%.
\]

Tương tự, support cost có thể là:

\[
SupportVariableCost
=\sum_j Tickets_j\times HandlingCostPerTicket_j,
\]

trong khi booking count chỉ là **proxy**. Nếu conversion mix chuyển sang bookings phức tạp, assumption \(v=constant\) cần được kiểm tra lại.

### 3.3. Biến phí bình quân khác chi phí biên đúng nghĩa

Trong một khoảng vận hành tuyến tính, \(v\) xấp xỉ chi phí để xử lý thêm một đơn vị, nhưng nếu:
- Một khách đặt đơn thứ hai không cần hỗ trợ thêm.
- Giá trị order lớn khiến fee %GMV tăng.
- Trạm thanh toán đạt ngưỡng giảm đơn giá.
- Fraud risk tăng phi tuyến.
- Một booking chiếm suất listing khan hiếm.

thì **incremental cost của booking kế tiếp** có thể khác biến phí bình quân lịch sử. Quyết định biên cần mô hình **cost function tại điểm hoạt động và thay đổi dự kiến**.

## 4. Định phí: tổng ít đổi trong một vùng và một thời gian

**Fixed cost (chi phí cố định)** là chi phí có **tổng tiền không thay đổi theo activity driver** trong một **relevant range/horizon**. Mô hình đơn giản:

\[
FC(Q)=F.
\]

Ví dụ phí thuê văn phòng nhóm vận hành 35 triệu VND/tháng không tăng khi booking từ 800 lên 1.000, nếu:
- Không cần thêm diện tích.
- Hợp đồng không đổi.
- Đang xét một kỳ ngắn.
- Không đưa tình huống đóng/mở toàn bộ cơ sở vào mô hình.

### 4.1. Phí cố định trên mỗi đơn giảm khi sản lượng tăng

Giữ \(F=180\) triệu/tháng trong vùng công suất:

| Bookings | Tổng fixed cost | Allocated fixed cost/booking |
| ---: | ---: | ---: |
| **600** | **180 triệu** | **300.000 VND** |
| **1.000** | **180 triệu** | **180.000 VND** |
| **1.200** | **180 triệu** | **150.000 VND** |

Tổng định phí **giữ nguyên** nhưng định phí phân bổ **trên booking giảm**. Điều này tạo **operating leverage**, song không có nghĩa số tiền thật phải trả cho fixed resources giảm.

### 4.2. Nguy cơ dùng allocated fixed cost làm chi phí biên

Nếu ở 1.000 bookings đang có 180 triệu fixed cost, một đơn mới thứ 1.001 **không tự làm doanh nghiệp trả thêm 180.000 VND** cho nhân sự và văn phòng. Doanh nghiệp vẫn trả 180 triệu trong giả định công suất dư. Dùng \((v+F/1.000)\) như **cash cost của một booking tăng thêm** có thể khiến từ chối đơn có contribution dương.

Ngược lại, nếu booking thứ 1.201 buộc tuyển thêm đội, nói “fixed cost không đổi” cũng sai. Cần xem **bậc capacity** ở phần sau.

### 4.3. Fixed không đồng nghĩa sunk

Lương tháng tới có thể cố định theo booking count nhưng **tránh được** nếu quyết định đóng cơ sở đủ sớm và đúng hợp đồng. Ngược lại, phí thiết lập đã thanh toán năm trước là **sunk**, dù từng được capitalized/amortized. **Fixed vs variable** là cách cost thay đổi theo volume; **sunk vs avoidable** là cách cost thay đổi giữa các quyết định hiện tại.

## 5. Step-fixed, mixed và chi phí theo công suất

Không phải mọi chi phí đều thuộc chính xác hai nhóm \(F\) hoặc \(vQ\).

### 5.1. Step-fixed cost

Một nhóm hỗ trợ đang xử lý tối đa **1.200 completed bookings/tháng**. Nếu vượt 1.200, phải tăng đội/hosting tier thêm **35 triệu VND/tháng**. Mô hình:

\[
StepCost(Q)=
\begin{cases}
0,& Q\le1.200,\\
35,& 1.200<Q\le1.600.
\end{cases}
\]

Đơn vị \(StepCost\) là **triệu VND/tháng**. Nếu \(Q>1.600\), mô hình này **không còn xác định đầy đủ**; cần thêm thông tin về bước công suất kế tiếp.

Đây là **cost cố định theo bậc**, không phải “mỗi booking >1.200 tự phát sinh thêm 35 triệu”. Chi phí bậc được chi **một lần** khi mở capacity tier.

### 5.2. Mixed hoặc semi-variable cost

Một gói hạ tầng có **phí cơ bản 8 triệu/tháng**, cộng **2.000 VND/booking**:

\[
C_{\mathrm{mixed}}(Q)=8+0{,}002Q
\]

với đơn vị **triệu VND**, \(Q\) là số bookings/tháng. Ở 1.000 đơn, cost = \(8+2=10\) triệu; 1.400 đơn, cost = \(8+2{,}8=10{,}8\) triệu.

**Lưu ý:** Đây là **ví dụ riêng** để nhận diện mixed cost; **không cộng nó vào bảng chi phí xuyên suốt ở phần 8**, vì bảng đó đã có gói core infrastructure với policy khác.

### 5.3. Không tuyến tính và volume discounts

Chi phí có thể:
- Giảm rate/booking khi đạt tier số giao dịch.
- Tăng risk cost khi khối lượng fraud-prone traffic tăng.
- Chuyển phần hỗ trợ từ human sang automation sau một khoản đầu tư cố định.
- Có minimum commitment với vendor.
- Phát sinh phí vượt ngưỡng (overage).

Khi đó có thể mô hình hóa **piecewise cost** hoặc **lookup theo tiers**, thay vì ép mọi điểm vào một đường thẳng. Cần thẩm định hợp đồng và đo chi phí thực theo driver.

### 5.4. Relevant range không phải footnote trang trí

Công thức \(TotalCost=F+vQ\) chỉ đúng khi:
- Mix sản phẩm/đơn có thể xem tương đương.
- Capacity, nhân sự và công nghệ không thay đổi bậc.
- Unit prices/fees giữ ổn định.
- Không có thay đổi bất thường về volume, fraud, thời vụ.
- Horizon không dài tới mức phải tăng/giảm cấu trúc.

Dùng công thức này cho 1.400 bookings khi capacity cơ sở chỉ 1.200 mà không cộng step cost là **ngoại suy sai phạm vi**.

## 6. Đừng nhầm “direct/indirect” với “variable/fixed”

Hai trục phân loại khác nhau:

| | **Variable theo booking** | **Fixed theo booking trong kỳ** |
| --- | --- | --- |
| **Direct đối với booking** | Payment transaction fee, voucher/order, phí xử lý từng giao dịch | Khoản thuê riêng thiết bị cho một booking cố định đã ký nếu tồn tại |
| **Indirect đối với booking** | Tổng phí hạ tầng biến theo traffic nhưng không truy vết tin cậy từng order | Lương đội chung, thuê văn phòng, core infra base tier |

Một khoản **direct** có thể **fixed** nếu thuộc riêng một sản phẩm/chiến dịch nhưng không đổi theo số bookings. Một khoản **indirect** có thể **variable** nếu phát sinh theo hệ thống (traffic/cloud) mà không thể gán trực tiếp cho từng đơn.

### 6.1. Cũng đừng nhầm fixed với irrelevant

Một khoản fixed **có thể relevant** nếu quyết định làm nó thay đổi: mở một ca trực mới 35 triệu/tháng là fixed theo volume trong tier mới nhưng **incremental và avoidable** khi so phương án tăng công suất với không tăng.

Một khoản variable **có thể irrelevant** nếu cả hai phương án tạo **cùng volume** và khoản cost giống nhau. Relevance phụ thuộc **chênh lệch giữa các phương án**, không phải nhãn loại.

### 6.2. Direct cost không tự đồng nghĩa avoidable

Phí giấy phép đã ký riêng cho chiến dịch nhưng không thể hủy trong năm có thể được **truy vết trực tiếp vào chiến dịch** nhưng vẫn phải trả nếu dừng chiến dịch tháng tới. Trong quyết định stop/continue ngắn hạn, tiền phải trả như nhau là **không chênh lệch**, dù bảng kế toán gắn nó vào chiến dịch.

### 6.3. Product/period classification là trục thứ ba

Kế toán tài chính phân biệt COGS, operating expense, capitalized development hoặc period costs theo quy định; phân tích quyết định cần thấy **cash/incremental economics**. Không tự đổi nhãn trong sổ kế toán theo sở thích:
- Giữ Finance account/classification gốc.
- Tạo **mapping sang behavior và decision relevance** có version.
- Giải thích khoản nào đã ở gross profit/contribution và khoản nào chưa.
- Đối soát các bảng quản trị trở lại nguồn Finance.

**Một khoản chi có thể thuộc COGS về kế toán nhưng fixed theo booking trong kỳ**, hoặc thuộc OPEX về sổ sách nhưng variable theo acquisition; không gộp các khái niệm.


## 7. Bảng phân loại chi phí thường gặp trên nền tảng cho thuê

Bảng dưới là **giả thuyết phân loại để kiểm chứng**, không phải luật bất biến áp dụng mọi công ty.

| Khoản chi | Driver có thể phù hợp | Behavior trong phạm vi ví dụ | Khi nào đổi phân loại hoặc cần tách? |
| --- | --- | --- | --- |
| **Phí thanh toán** | GMV, payment count | Biến đổi theo thanh toán | Có minimum monthly fee, FX, phí tier hoặc refund |
| **Chi trả/payment payout** | Payout count | Biến đổi theo payout | Một payout có thể gộp nhiều bookings |
| **Chi phí hỗ trợ từng đơn** | Ticket, handling minutes | Biến đổi kỳ vọng theo case/order | Nếu đội salaried có công suất dư, cash effect ngắn hạn có thể là 0 |
| **Fraud/chargeback reserve** | Order risk × exposure | Biến đổi kỳ vọng theo mix | Rủi ro không đồng đều, cần expected loss và actual loss |
| **Ưu đãi platform-funded** | Redeemed eligible order | Biến đổi theo redemption | Cap ngân sách, voucher stacking, supplier cofunding |
| **Hoa hồng referral** | Qualified new account | Biến đổi theo new account | Không được nhân theo mọi booking khách ấy tạo |
| **Media acquisition** | Click/impression/campaign budget | Có thể là budget cố định hoặc theo event | Không phải tự động một phí per completed booking |
| **Nhân viên support có lương tháng** | Ca trực, workload capacity | Cố định trong một tier | Bậc mới khi tuyển thêm hoặc có overtime |
| **Core hosting minimum fee** | Subscription/tier | Cố định trong tier | Overage theo request/CPU/bytes |
| **Cloud request overage** | API requests/storage | Biến đổi theo request | Free tier, cap, prepaid credits |
| **Thuê văn phòng vận hành** | Thời gian/diện tích | Cố định trong kỳ thuê | Có thể tránh ở quyết định đóng cơ sở dài hạn |
| **Agency retainer** | Thời gian/contract | Cố định theo hợp đồng ngắn hạn | Tránh được khi hợp đồng hết, có variable bonus |
| **SaaS license theo seats** | Paid seats | Step/mixed tùy license | Mua thêm một seat hoặc bậc bundle |
| **Phát triển phần mềm đã chi** | Dự án quá khứ | Sunk với quyết định hiện tại | Chi phí bảo trì tương lai lại có thể relevant |
| **Đội mới mở rộng capacity** | Vượt ngưỡng | Step-fixed/avoidable | Không bắt buộc nếu phương án không vượt ngưỡng |
| **GMV chuyển cho chủ tài sản** | Giá trị booking | **Pass-through**, không mặc nhiên là expense của platform | Phụ thuộc mô hình principal vs agent và policy doanh thu |

### 7.1. “Support cost 22.000/booking” có thể là một tỷ lệ mô hình

Nếu support payroll được trả cố định, rồi kế toán lấy 22 triệu chia 1.000 bookings, ta được **22.000 VND allocated cost/booking**, nhưng đó **không nhất thiết là variable cash cost**. Chỉ khi 22.000 phản ánh **tăng chi phí kỳ vọng** theo booking (ví dụ đội external support tính theo case, overtime hoặc consumables) mới phù hợp đưa vào \(vQ\) trong phân tích short-run.

Trong bộ số xuyên suốt, khoản 22.000 VND được **giả định có bằng chứng** là biến phí hỗ trợ/service-partner phát sinh thêm theo completed booking ở current mix. Lương nhân viên support cố định nằm **riêng** trong fixed operating pool. Cách tách này tránh cộng cùng một loại tiền hai lần.

### 7.2. Voucher là variable theo redemption, không nhất thiết theo tổng orders

Nếu voucher chỉ dành cho người đủ điều kiện và có cap một lần/account, công thức cost có thể là:

\[
VoucherCost
=\sum_{j\in EligibleRedemptions}
PlatformFundedDiscount_j.
\]

Không nên nhân discount với mọi booking nếu thực tế chỉ một phần có redemption. Trong scenario sau, **400 program-associated bookings** được giả định là có voucher 40.000/booking; không suy ngược rằng toàn bộ 400 là *incremental bookings do voucher tạo ra*.

### 7.3. Chi phí theo customer khác chi phí theo booking

Một referral payout 200.000 VND cho **first qualified paying customer** không nên được tính lần nữa mỗi khi khách ấy đặt thuê nhiều lần. Nếu dùng denominator completed bookings, cần có allocation rõ hoặc giữ khoản referral như **customer acquisition cost** ở cấp cohort.

Do đó **unit economics** có thể cần nhiều cấp:
- Margin/booking để đánh giá giao dịch thêm.
- Margin/active customer per month để đánh giá phục vụ.
- Customer acquisition cost và lifetime contribution để đánh giá thu hút.
- Listing/market profitability để kiểm tra vận hành nguồn cung.

Một mô hình đúng grain tránh gọi mọi khoản là “biến phí trên mỗi đơn” chỉ vì cuối cùng có thể chia cho số đơn.

## 8. Metric contract và bộ số xuyên suốt

*Bộ số chính là một thị trường cho thuê giả định trong một tháng, theo mô hình doanh nghiệp **chỉ ghi nhận phí dịch vụ nền tảng** và coi phần GMV của đối tác là pass-through. Tất cả bookings đều hoàn tất, hợp lệ sau policy hoàn tiền, GMV đồng nhất và không có VAT/refunds trong fixture. Đơn vị tiền trong các bảng tổng là **triệu VND**; chi phí mỗi booking được ghi **nghìn VND**.*

### 8.1. Định nghĩa kinh tế cho mỗi completed booking

| Chỉ số một booking | Giá trị | Vai trò |
| --- | ---: | --- |
| **GMV** | **1.500.000 VND** | Giá trị giao dịch, không phải toàn bộ revenue platform |
| **Take rate platform** | **20%** | Mức phí dịch vụ nền tảng |
| **Platform revenue trước khuyến mại** | **300.000 VND** | \(1.500.000\times20\%\) |
| **Payment processing** | **18.000 VND** | Biến phí theo booking ở mix giả định |
| **Service partner/support biến đổi** | **22.000 VND** | Biến phí xử lý ngoài fixed team |
| **Expected fraud/refund risk cost** | **10.000 VND** | Chi phí rủi ro kỳ vọng, không trùng refund ledger |
| **Payout transaction cost** | **5.000 VND** | Chi phí chi trả cho đối tác |
| **Tổng biến phí thường** | **55.000 VND** | 18+22+10+5 |
| **Unit contribution thường** | **245.000 VND** | 300−55 |

Khi tính bằng triệu VND:

\[
RevenuePerBooking=0{,}300,
\quad
v=0{,}055,
\quad
uCM=0{,}300-0{,}055=\boxed{0{,}245}.
\]

### 8.2. Chi phí cố định trong tháng khi workload không vượt 1.200 bookings

| Khoản chi cố định/tháng | Triệu VND | Giả định |
| --- | ---: | --- |
| **Core operations và support salaries** | **95** | Không đổi trong dải \(Q\le1.200\) |
| **Core infrastructure/base subscription** | **30** | Tier đã ký; overage ở bước riêng |
| **Văn phòng/giấy phép vận hành** | **35** | Không đổi trong horizon một tháng |
| **Nhân sự quản lý và công cụ chung liên quan vận hành** | **20** | Không trùng biến phí/support per case |
| **Tổng base fixed operating cost** | **180** | Paid trong các phương án duy trì operation tháng ấy |

Với **1.200<Q\le1.600 bookings**, doanh nghiệp cần **mở thêm ca/hosting tier** có **35 triệu VND/tháng step-fixed incremental cost**. Phí này **không phải 35 triệu/booking**; là một khoản theo bậc, có thể tránh nếu không vượt capacity.

Bài **không giả định** rằng nhân sự/support, cloud và giá giữ nguyên vô hạn ngoài 1.600. Nếu quyết định kéo dài sang các quý khác, cần thiết kế lại capacity và fixed cost.

### 8.3. Các kịch bản được so

- **Kịch bản A — Base:** 1.000 completed bookings, không mở capacity tier.
- **Kịch bản B — Sử dụng đủ capacity:** 1.200 completed bookings, chưa mở tier.
- **Kịch bản C — Tăng lên 1.400 nhờ nhu cầu không kèm ưu đãi riêng:** Có khoản step 35; không thêm marketing/voucher trong mô hình.
- **Kịch bản D — Tăng lên 1.400 với chương trình cho 400 bookings:** Ngoài step 35, mô hình giả định **400 completed bookings thuộc chương trình** có acquisition expense **60.000 VND/booking** và voucher platform-funded **40.000 VND/booking**. Các bookings khác không nhận hai khoản này.

**D là một kịch bản chi phí có điều kiện, không phải bằng chứng nhân quả.** Một booking được gắn attribution cho chương trình không chắc sẽ không xảy ra nếu bỏ chương trình. Không suy 400 là **incremental due to marketing** nếu chưa có đối chứng.

### 8.4. Những thành phần không có trong fixture

- Corporate income tax, amortization, interest và overhead không thuộc operation đang ra quyết định.
- Chi phí cơ hội khi listing khan hiếm; phần sau sẽ thảo luận.
- Capital expenditure mới và changeover costs khác bước 35.
- Cost biến đổi theo GMV mix, region, category, refund hoặc payment method.
- Program costs khác các khoản đã nêu.
- Bất định về demand response khi đổi ưu đãi.

Vì thế kết quả của bài là **operating contribution sau các chi phí được mô hình hóa**, **không tự là net accounting profit toàn công ty**.

## 9. Kịch bản A: 1.000 giao dịch và bridge lợi nhuận

### 9.1. Doanh thu thuộc nền tảng

Với \(Q=1.000\):

\[
GMV_A=1.000\times1{,}5
=\boxed{1.500\text{ triệu VND}},
\]

\[
Revenue_A=1.000\times0{,}30
=\boxed{300\text{ triệu VND}}.
\]

Không đưa toàn bộ 1.500 triệu GMV vào tử số contribution của platform.

### 9.2. Tổng biến phí

\[
VC_A=1.000\times0{,}055
=\boxed{55\text{ triệu VND}}.
\]

Theo bốn dòng:
- Payment: \(1.000\times0{,}018=18\) triệu.
- Service/support: \(1.000\times0{,}022=22\) triệu.
- Risk expected cost: \(1.000\times0{,}010=10\) triệu.
- Payout: \(1.000\times0{,}005=5\) triệu.

Tổng \(18+22+10+5=\boxed{55}\).

### 9.3. Contribution và kết quả sau base fixed cost

\[
CM_A
=Revenue_A-VC_A
=300-55
=\boxed{245\text{ triệu VND}}.
\]

\[
OperatingResult_A
=CM_A-F
=245-180
=\boxed{65\text{ triệu VND}}.
\]

Cầu nối:

~~~text
BASE CASE: 1.000 COMPLETED BOOKINGS / THÁNG
GMV (pass-through phần chủ tài sản)            1.500
Platform revenue (20% GMV)                       300
  - Payment fee                                   -18
  - Service/support biến đổi                     -22
  - Expected risk cost                            -10
  - Payout fee                                     -5
                                                -----
Contribution trước fixed cost                    245
  - Base operating fixed costs                   -180
                                                -----
KẾT QUẢ SAU CHI PHÍ MÔ HÌNH HÓA                   65
~~~

### 9.4. Đơn vị tiền và ba tỷ lệ dễ nhầm

- **Unit contribution:** \(245/1.000=\boxed{0{,}245\text{ triệu/booking}}\) = 245.000 VND.
- **Contribution margin rate trên platform revenue:** \(245/300=\boxed{81{,}67\%}\).
- **Allocated base fixed/booking:** \(180/1.000=\boxed{0{,}180\text{ triệu/booking}}\).
- **Full modeled average cost/booking:** \((55+180)/1.000=\boxed{0{,}235\text{ triệu}}\).
- **Operating result/booking:** \(65/1.000=\boxed{0{,}065\text{ triệu}}\).

Các tỷ lệ trả lời câu hỏi khác nhau:
- Unit CM dùng để xem mỗi booking thêm đóng góp trước chi phí fixed.
- Average full cost gồm phân bổ F theo sản lượng của kỳ.
- Result/booking là số bình quân sau chi phí trong scope, **không phải cash marginal profit của một đơn thêm**.

## 10. Kịch bản B/C: capacity step làm thay đổi kết luận

### 10.1. 1.200 bookings chưa vượt ngưỡng

\[
Revenue_B=1.200(0{,}30)=\boxed{360}.
\]

\[
VC_B=1.200(0{,}055)=\boxed{66}.
\]

\[
CM_B=360-66=\boxed{294}.
\]

\[
Result_B=294-180=\boxed{114\text{ triệu}}.
\]

Từ 1.000 lên 1.200 trong cùng tier, chênh:

\[
\Delta Result_{A\to B}
=200(0{,}245)=\boxed{+49\text{ triệu}}.
\]

Không nhân 200 với **0,235 triệu average cost base** vì phần fixed 180 không thay đổi khi từ 1.000 lên 1.200.

### 10.2. 1.400 bookings phải mở tier 35 triệu

\[
Revenue_C=1.400(0{,}30)=\boxed{420}.
\]

\[
VC_C=1.400(0{,}055)=\boxed{77}.
\]

\[
CM_C=420-77=\boxed{343}.
\]

\[
Fixed_C=180+35=\boxed{215}.
\]

\[
Result_C=343-215=\boxed{128\text{ triệu VND}}.
\]

So với base A:

\[
\Delta Result_{A\to C}
=(1.400-1.000)(0{,}245)-35
=98-35
=\boxed{+63\text{ triệu}}.
\]

Nếu bỏ sót step35, sẽ báo sai result C thành **163 triệu** thay vì **128 triệu**, thổi phồng tác động **35 triệu**.

### 10.3. Kết quả không tăng đều ở điểm mở capacity

Ngay trước ngưỡng:

\[
Result(1.200)=1.200(0{,}245)-180=\boxed{114}.
\]

Ngay sau ngưỡng:

\[
Result(1.201)=1.201(0{,}245)-180-35
=\boxed{79{,}245}.
\]

Chỉ thêm một booking trong **mô hình quyết định nguyên bậc** khiến tổng result giảm từ 114 xuống **79,245 triệu**, vì phải trả trọn bước 35. Trong thực tế có thể có overtime/tạm thuê linh hoạt để tránh “bước cứng”; đây là điều cần khảo sát, không tự mặc định tồn tại.

### 10.4. Bao nhiêu bookings thêm để bù bước 35?

Nếu đang ở 1.200 bookings, muốn mở tier và **ít nhất không làm result giảm**, số bookings bổ sung cần thỏa:

\[
\Delta Q(0{,}245)\ge35.
\]

\[
\Delta Q\ge\frac{35}{0{,}245}
\approx142{,}857.
\]

Vì bookings là số nguyên:

\[
\boxed{\Delta Q_{minimum}=143\text{ bookings}},
\]

nghĩa là đạt **1.343 bookings** (giả sử cost và revenue giữ nguyên trong tier mới).

Ở 1.400, có 200 bookings thêm so 1.200:

\[
\Delta Result_{B\to C}
=200(0{,}245)-35
=49-35
=\boxed{+14\text{ triệu}}.
\]

Đây là lập luận khác với tăng từ 1.000 lên 1.400 (+63). **Counterfactual/điểm xuất phát của quyết định** quyết định khoản nào relevant.

## 11. Kịch bản D: marketing và voucher biến đổi theo tập booking của chương trình

Giữ tổng số completed bookings bằng 1.400, giả định **400 bookings thuộc chương trình**; mỗi booking thuộc tập này có:
- Acquisition expense trực tiếp: **60.000 VND**.
- Voucher platform-funded: **40.000 VND**.
- Hai dòng chi **không trùng** với biến phí thường 55.000 và không trùng nhau.
- Platform revenue 300.000/booking là **trước voucher**, nên voucher chỉ được trừ một lần riêng.

### 11.1. Hai khoản biến đổi do chương trình

\[
ProgramAcquisitionCost
=400(0{,}060)
=\boxed{24\text{ triệu}}.
\]

\[
PlatformVoucherCost
=400(0{,}040)
=\boxed{16\text{ triệu}}.
\]

\[
ProgramCost=24+16=\boxed{40\text{ triệu}}.
\]

**Trong dữ liệu thật**, media spend thường là ngân sách campaign, không đơn giản 60.000 × những booking được gán; dùng công thức này chỉ khi nguồn chứng minh chi phí contractually phát sinh theo từng booking hoặc đây là **giả định scenario**. Không lấy attribution per conversion làm khẳng định chi phí biên causal.

### 11.2. Contribution sau program costs

\[
CM_{D,preprogram}=1.400(0{,}245)=343.
\]

\[
CM_{D,afterprogram}=343-40=\boxed{303}.
\]

\[
Result_D=303-180-35=\boxed{88\text{ triệu}}.
\]

So với base A (1.000 bookings, không program):

\[
\Delta Result_{A\to D}
=(1.400-1.000)(0{,}245)
-35-40
=\boxed{+23\text{ triệu}}.
\]

Cùng việc tăng 400 bookings nhưng:
- **Scenario C, không thêm marketing/voucher:** \(+63\) so base.
- **Scenario D, có marketing/voucher cho 400 bookings:** \(+23\) so base.

**Không được kết luận campaign *đã gây ra* thêm 400 bookings**. Đây chỉ là **cost-revenue scenario** giả định số bookings ở hai phương án, không có RCT/counterfactual để đo incrementality.

### 11.3. Vì sao so với 1.200 cần cẩn trọng?

Kịch bản B ở 1.200 bookings tạo **114 triệu** result. D tại 1.400 bookings với 40 triệu program costs tạo **88 triệu**. Chênh:

\[
88-114=\boxed{-26\text{ triệu}}.
\]

Nghĩa là nếu **chọn B hay D như hai phương án thực sự thay thế và các giả định doanh thu/chi phí đúng**, D có result thấp hơn mặc dù nhiều giao dịch hơn. Một chương trình có thể **tốt hơn mức nền thấp** nhưng **kém một phương án khả thi khác**, do đó cần so với **best feasible alternative**, không chỉ kỳ hiện tại.

### 11.4. Cầu nối so sánh cả bốn kịch bản

| Chỉ số, triệu VND/tháng | **A: 1.000** | **B: 1.200** | **C: 1.400** | **D: 1.400 có chương trình** |
| --- | ---: | ---: | ---: | ---: |
| Platform revenue | **300** | **360** | **420** | **420** |
| Variable operation costs | **55** | **66** | **77** | **77** |
| Contribution trước chương trình | **245** | **294** | **343** | **343** |
| Acquisition+voucher chương trình | **0** | **0** | **0** | **40** |
| Base fixed | **180** | **180** | **180** | **180** |
| Step fixed khi vượt 1.200 | **0** | **0** | **35** | **35** |
| **Operating result trong scope** | **65** | **114** | **128** | **88** |
| Chênh result so A | **0** | **+49** | **+63** | **+23** |

**Mọi khoản tiền trong bảng là triệu VND**, không phải “VND mỗi booking”. Nếu dùng GMV thay platform revenue, bốn dòng result sẽ bị phóng đại nghiêm trọng.

### 11.5. Một phép diễn giải unit contribution với chương trình

Với một **program-associated booking**:
- Platform revenue trước discount: **300.000**.
- Biến phí thường: **55.000**.
- Acquisition: **60.000**.
- Voucher: **40.000**.
- **Contribution sau biến phí trực tiếp: 145.000 VND**.

\[
uCM_{program}
=0{,}300-0{,}055-0{,}060-0{,}040
=\boxed{0{,}145\text{ triệu}}.
\]

Với 1.000 bookings không thuộc chương trình: \(1.000(0{,}245)=245\) triệu. Với 400 thuộc chương trình: \(400(0{,}145)=58\) triệu. Tổng \(245+58=303\) triệu trước fixed, khớp bridge ở trên.

**Đây là phân loại kịch bản theo cost attach**, không có nghĩa mỗi program-associated booking đều là một **causal incremental booking**.

## 12. Điểm hòa vốn và lợi thế quy mô: dùng đúng dải công suất

### 12.1. Điểm hòa vốn trong base tier

Nếu không có chương trình và \(Q\le1.200\):

\[
Result(Q)=0{,}245Q-180,
\]

đơn vị triệu VND/tháng. Điểm hòa vốn liên tục:

\[
Q^*=\frac{180}{0{,}245}
\approx734{,}694.
\]

Vì booking đếm số nguyên:

\[
\boxed{Q^*_{integer}=735\text{ completed bookings/tháng}}.
\]

Ở 735: \(735(0{,}245)-180=0{,}075\) triệu, vừa trên 0. Ở 734: \(734(0{,}245)-180=-0{,}170\) triệu, còn dưới 0.

### 12.2. Margin of safety so với điểm hòa vốn base

Ở 1.000 bookings:

\[
MarginOfSafety_{units}
=1.000-735
=\boxed{265\text{ bookings}}.
\]

Tỷ lệ theo ngưỡng nguyên:

\[
265/1.000=\boxed{26{,}5\%}.
\]

Nếu dùng nghiệm liên tục \(734{,}694\), tỷ lệ có thể chênh một phần nhỏ. Khi báo cáo, nên ghi rõ cách làm tròn vì doanh nghiệp không thể có 0,694 completed booking.

### 12.3. Vì sao không áp \(215/0,245\) như một nghiệm mới ở trên 1.200?

Trong step tier \((1.200,1.600]\):

\[
Result(Q)=0{,}245Q-215.
\]

Giải \(0{,}245Q-215=0\) cho \(Q\approx877{,}55\). Nhưng **877,55 không nằm trong miền \(Q>1.200\)**, nên **không phải** điểm hòa vốn có nghĩa của step tier đang xét. Trong miền step tier, result vẫn dương dưới giả định dữ liệu; điều đáng quan tâm là **bước giảm kết quả tại 1.201** và số bookings thêm để bù fixed step.

Một cách giải bài toán có piecewise cost phải:
1. Viết từng hàm theo miền.
2. Giải trong từng miền.
3. Loại nghiệm **không thuộc miền**.
4. Kiểm tra các điểm gián đoạn/threshold.
5. Xét alternative capacity như overtime trước khi commit.

### 12.4. Break-even của campaign khi vượt capacity

Giả sử có \(m\) bookings bổ sung so với base A, **tất cả \(m\)** thuộc chương trình với cost cộng thêm \(0{,}10\) triệu/booking, và booking total \(1.000+m\). Với \(200<m\le600\), phải mở step 35:

\[
\Delta Result(m)
=m(0{,}245-0{,}100)-35
=\boxed{0{,}145m-35}.
\]

Điểm hòa vốn của **incremental decision so base A trong miền step**:

\[
m\ge\frac{35}{0{,}145}
\approx241{,}379.
\]

Tức ít nhất **242 bookings bổ sung**, tổng volume **1.242** (nếu tổng program costs thật sự thay đổi theo \(m\) và các giả định khác giữ nguyên).

Nhưng trong \(0\le m\le200\) **không có step cost**, nên mọi \(m>0\) có unit CM sau chương trình 0,145 sẽ làm result tăng trong mô hình. Ở \(m=201\) có một **bước giảm**; đến \(m=242\), result mới hòa lại so base A. Đây là minh họa lý do **điểm hòa vốn cho quyết định phụ thuộc vào relevant range**, không chỉ có một số chung.

### 12.5. Tính margin ratio trên doanh thu nào?

Với baseline:

\[
ContributionMarginRatio
=
\frac{0{,}245}{0{,}300}
=\boxed{81{,}67\%}.
\]

Nếu chia cho **GMV 1,5 triệu** lại được \(0{,}245/1{,}5=16{,}33\%\). Cả hai có thể là một loại tỷ số nếu ghi tên rõ, nhưng **không thể thay thế nhau**:
- 81,67% là contribution trên **platform revenue**.
- 16,33% là contribution trên **GMV**, không phải standard CM rate dựa trên platform revenue.
- GMV không phải revenue trong mô hình platform-agent đã giả định.

Khi so với LTV/CAC, payback hoặc tài liệu Finance, phải thống nhất **đơn vị tiền và mẫu số doanh thu**.


## 13. Relevant, avoidable, sunk và opportunity cost

Để trả lời “**có nên thực hiện phương án X không?**”, không chỉ nhìn cost behavior theo volume mà cần xác định **relevant cost**: khoản chi hoặc giá trị cơ hội **khác nhau giữa các phương án khả thi**.

### 13.1. Nguyên tắc chênh lệch giữa các phương án

Với hai phương án A và B:

\[
\Delta EconomicValue_{B-A}
=
\Delta Revenue
-\Delta AvoidableCashCosts
-\Delta OpportunityCosts
+\Delta OtherRelevantBenefits.
\]

Chi phí đã phát sinh và **không thể thay đổi** bởi quyết định đang xét không làm thay đổi hiệu số. Nhưng một khoản fixed theo booking **mới phát sinh** ở B vẫn relevant, như bước 35 triệu.

### 13.2. Năm loại chi phí thường bị trộn

| Khái niệm | Định nghĩa ra quyết định | Ví dụ trong nền tảng |
| --- | --- | --- |
| **Incremental cost** | Chi phí tăng nếu chọn B thay A | Thanh toán cho 400 bookings thêm, ca trực mới |
| **Avoidable cost** | Khoản tương lai không còn phát sinh nếu bỏ hoạt động | Chi phí vendor có thể hủy sau thời hạn notice |
| **Sunk cost** | Đã chi và không thể thu hồi do quyết định hôm nay | Dự án viết mã phân tích năm trước |
| **Committed/unavoidable in horizon** | Phải trả trong kỳ ở mọi phương án đang xét | Thuê văn phòng với hợp đồng không thể hủy ngay |
| **Opportunity cost** | Giá trị của lựa chọn tốt nhất bị hy sinh | Một booking giảm giá chiếm chỗ của booking giá thường |

Tất cả đều phụ thuộc **alternative và horizon**. Sunk cost về quá khứ không nên ảnh hưởng quyết định tiếp tục/dừng trừ khi thông tin quá khứ giúp dự báo cost/benefit tương lai; nhưng **cam kết phải trả ở tương lai** có thể relevant cho bài toán thanh khoản và compliance, dù không chênh giữa hai phương án.

### 13.3. Vì sao tiền đã chi không được dùng để “cứu” một chương trình yếu?

Giả sử đã chi 50 triệu VND thiết kế voucher landing page tháng trước; chi phí này **không thể lấy lại**. Hôm nay cần quyết định chạy tiếp hay dừng:

- **Nếu chạy tiếp:** Có thể phát sinh voucher, marketing và support kỳ sau.
- **Nếu dừng:** Một số khoản tương lai sẽ tránh được.
- **50 triệu quá khứ:** Vẫn không lấy lại được ở cả hai phương án.

Không nên nói “đã mất 50 nên phải chạy để không phí”. Cần so **relevant future cash flows và effects**.

Nhưng cũng không bỏ qua 50 triệu khi đánh giá **lợi nhuận tổng dự án toàn vòng đời** hoặc báo cáo actuals; chỉ là **không dùng khoản sunk để làm lệch quyết định biên từ hôm nay**.

### 13.4. Một khoản fixed có thể tránh được khi bỏ phân khúc

Giả sử một thị trường nhỏ có doanh thu platform 80 triệu, biến phí 45 triệu, và được phân bổ 50 triệu corporate overhead:
- Contribution = \(80-45=\boxed{35}\) triệu.
- Báo cáo segment sau allocated overhead = \(35-50=\boxed{-15}\) triệu.

Nếu dừng thị trường **không giảm được** 50 triệu overhead (vẫn phải duy trì nhân sự và nền tảng), nhưng làm mất contribution 35 triệu, thì dừng thị trường **làm kết quả chung xấu đi 35 triệu** trước các khoản liên quan khác, dù segment nhìn kế toán âm 15.

Nếu dừng thực sự tránh được 40 triệu **chi phí riêng của thị trường** chưa tính trong biến phí, thì so sánh thay đổi: phải thêm **avoidable cost** và mọi ảnh hưởng khác. Bài học: không dùng **allocated overhead** như chi phí tiết kiệm chắc chắn.

### 13.5. Opportunity cost ở thị trường nguồn cung khan hiếm

Giả sử một listing chỉ còn **một suất thuê**:
- Booking thông thường có contribution **245.000 VND**.
- Booking chương trình có contribution sau chi phí trực tiếp **145.000 VND**.
- Nếu chương trình **lấp suất trống sẽ không được ai mua**, giá trị đóng góp từ booking chương trình là **+145.000 VND** trước fixed capacity.
- Nếu booking chương trình **thay thế chắc chắn booking thông thường** cùng slot, chênh giá trị của việc chọn program thay regular là:

\[
145.000-245.000=\boxed{-100.000\text{ VND}}.
\]

Đây là **opportunity cost/cannibalization**, không nhất thiết xuất hiện như một invoice expense trong ledger.

Không được tự cộng **245.000 opportunity cost** vào mọi program booking khi chưa có chứng cứ nguồn cung đầy và booking regular bị mất. Cần dữ liệu inventory availability, booking requests, willingness-to-pay và counterfactual từ thử nghiệm/phương pháp phù hợp.

### 13.6. Relevant cost không bằng “cash cost duy nhất”

Một thay đổi có thể làm:
- Giảm thời gian phản hồi của host.
- Tăng cancellations/refunds.
- Tăng rủi ro pháp lý hoặc fraud.
- Làm người dùng khác mất booking.
- Buộc trì hoãn dự án công nghệ có giá trị khác.

Những hiệu ứng có thể có **giá trị kinh tế** nhưng không có invoice trực tiếp; cần ước lượng có giới hạn, đặt guardrails và không coi là số tiền đã biết nếu chưa có dữ liệu.

## 14. Giá, contribution và quyết định nhận thêm giao dịch

### 14.1. Một booking có contribution dương chưa chắc nên nhận

Khi năng lực phục vụ còn dư và booking không thay booking khác, có thể xem **incremental revenue minus incremental cost**. Nhưng khi không còn capacity hoặc có rủi ro:
- Cần thêm fixed step.
- Có thể đánh đổi booking margin cao lấy booking margin thấp.
- Có thể giảm chất lượng dịch vụ cho nhiều người khác.
- Cần tiếp tục kiểm tra expected refund/fraud và margin mix.

Vì thế câu “**mọi booking contribution dương đều tốt**” chỉ đúng trong điều kiện cụ thể. Phải xem **cả chi phí cơ hội và khả năng phục vụ**.

### 14.2. Pricing floor không phải một con số vĩnh viễn

Giả sử một booking có platform fee \(r\) và biến phí thường \(v=55.000\). Với **một booking tăng thêm ở công suất dư**, trước opportunity cost và biến phí riêng chiến dịch:

\[
IncrementalContribution=r-v.
\]

Nếu platform revenue của booking thấp hơn 55.000, contribution trực tiếp âm dưới các assumptions đó. Nhưng **55.000 không phải giá tối thiểu dài hạn**: về dài hạn còn chi phí công suất, nhân sự, hạ tầng, acquisition, phát triển sản phẩm và lợi nhuận mục tiêu cần bù.

Ngược lại, không tự dùng **average full cost** của kỳ trước làm giá sàn cho một booking tăng thêm khi fixed không đổi. Quyết định pricing nên xem **customer response, demand elasticity, capacity, competition, margin và policy**.

### 14.3. Margin rate có thể cao nhưng giá trị tuyệt đối thấp

Tỷ suất contribution 81,67% trên revenue 300.000 nghe lớn. Nhưng **245.000 VND/booking** và 1.000 bookings chỉ tạo 245 triệu để bù fixed180, còn result65. Một thị trường khác có margin rate thấp hơn nhưng đủ volume có thể tạo contribution tuyệt đối cao hơn.

Cần báo cả:
- **Contribution per booking**.
- **Tổng contribution trong kỳ**.
- **Định phí và chi phí bậc công suất**.
- **Kết quả sau relevant costs**.
- **Số giao dịch và active customers**.
- **Khả năng duy trì volume và mix**.

### 14.4. Khi định phí thực sự biến đổi về dài hạn

Một thị trường hiện xử lý 1.000 bookings/tháng có thể:
- Dùng công suất nhàn rỗi trong tuần này.
- Cần thêm ca khi đạt 1.201 bookings tháng tới.
- Sau một năm duy trì 2.500 bookings, phải thuê thêm văn phòng/operations engineering và cloud cluster mới.

Nếu horizon chuyển từ **một tháng** sang **một năm**, không giữ fixed180 và step35 vĩnh viễn. Cần **scenario capacity planning** và hợp đồng vendor/pháp lý theo năm. Một khoản **fixed ngắn hạn** là khoản **có thể biến đổi khi quyết định được triển khai đủ lâu**.

## 15. Chi phí bình quân phân bổ vs chi phí thực chênh lệch

### 15.1. Vì sao không lấy biến phí và định phí bình quân rồi nhân khối lượng tăng?

Ở 1.000 bookings:
- Tổng chi phí modeled = \(55+180=235\) triệu.
- Average cost = \(235/1.000=\boxed{235.000\text{ VND/booking}}\).

Nếu forecast thêm 200 bookings ở cùng tier rồi tính “additional cost” là \(200\times235.000=47\) triệu, sẽ **đếm 36 triệu fixed cost phân bổ** không thực sự tăng. Biến phí cần thêm chỉ:

\[
\Delta VC=200\times55.000=\boxed{11\text{ triệu}}.
\]

Phần doanh thu tăng:

\[
\Delta Revenue=200\times300.000=\boxed{60\text{ triệu}}.
\]

\[
\Delta Result=60-11=\boxed{49\text{ triệu}}.
\]

Đây là chênh đúng giữa A (65) và B (114).

### 15.2. Average cost có thể giảm chỉ vì quy mô tăng

| Scenario | Variable costs | Fixed costs | Tổng costs | Cost bình quân/booking |
| --- | ---: | ---: | ---: | ---: |
| **A: 1.000** | 55 | 180 | 235 | **235.000 VND** |
| **B: 1.200** | 66 | 180 | 246 | **205.000 VND** |
| **C: 1.400** | 77 | 215 | 292 | **208.571 VND** |
| **D: 1.400 có program** | 77+40=117 | 215 | 332 | **237.143 VND** |

Bảng cho thấy:
- A → B: average cost giảm nhờ scale trong tier.
- B → C: average cost tăng nhẹ vì mở tier 35.
- C → D: average cost tăng vì costs của program 40, dù số bookings bằng nhau.

**Không xem thay đổi average cost là bằng chứng hiệu suất nghiệp vụ tự cải thiện hay suy giảm** nếu cost mix, volume và quyết định khác nhau.

### 15.3. Chi phí phân bổ vẫn hữu ích — nếu đặt đúng câu hỏi

Phân bổ định phí không phải sai về bản chất. Nó có thể hữu ích để:
- Lập ngân sách và theo dõi cost center.
- Tính kết quả full-absorption theo policy.
- Tính giá mục tiêu dài hạn.
- Đánh giá tỷ suất của toàn thị trường sau shared costs, nếu tiêu chí phân bổ được công bố.
- Đối soát cost pool với Finance.

Nhưng **đơn vị chi phí được phân bổ** không tự là **khoản tránh được khi bỏ một order**, hoặc **khoản tăng khi nhận thêm một order**.

### 15.4. So hai phân khúc với fixed cost dùng chung

Giả sử hai segment A/B dùng một core server chung có fixed60 triệu. Nếu chọn allocation theo số bookings, A sẽ gánh nhiều fixed hơn khi volume tăng. Nếu chọn allocation theo bytes sử dụng, kết quả có thể đảo. Trong cả hai trường hợp, **server bill thật vẫn là 60 triệu** trừ khi contract/cloud tier thay đổi.

Báo đồng thời:
- Segment contribution **trước shared allocation**.
- Allocated shared cost theo policy và total reconciliation.
- Segment result **sau allocation**.
- Khoản shared cost **tránh được khi dừng segment** nếu có xác minh.

Không đóng một phân khúc chỉ vì tỷ lệ allocated overhead làm báo cáo đỏ.

## 16. Ước lượng cost behavior từ dữ liệu: high-low và hồi quy

Khi chưa có bảng tariff/vendor rõ, analytics có thể dùng dữ liệu lịch sử để **ước lượng mối quan hệ giữa cost và driver**. Nhưng mô hình thống kê không tự chứng minh quan hệ nhân quả cost với volume nếu có thay đổi theo thời gian, mùa vụ, mix, inflation hoặc capacity tiers.

### 16.1. High-low method: bộ số độc lập

*Không cộng bộ số này vào fixed180/variable55 của phần 8. Đây là một **cost pool hỗn hợp giả định riêng** cho ví dụ đo lường.*

Một bộ phận có mixed support/tooling costs:

| Tháng | Completed bookings | Tổng mixed costs |
| --- | ---: | ---: |
| **Low activity** | **800** | **64 triệu VND** |
| **High activity** | **1.200** | **80 triệu VND** |

Giả sử trong cùng relevant range:

\[
Cost(Q)=F+vQ.
\]

Ước lượng biến phí per booking:

\[
\hat v
=
\frac{80-64}{1.200-800}
=\frac{16}{400}
=\boxed{0{,}04\text{ triệu}}
=\boxed{40.000\text{ VND/booking}}.
\]

Ước lượng fixed base:

\[
\hat F=64-800(0{,}04)
=\boxed{32\text{ triệu}}.
\]

Do đó:

\[
\widehat {Cost}(Q)=32+0{,}04Q.
\]

Ở 1.000 bookings:

\[
\widehat{Cost}(1.000)
=32+40
=\boxed{72\text{ triệu}}.
\]

### 16.2. High-low dễ sai khi hai điểm cực trị không đại diện

- Tháng có volume cao trùng mùa cao điểm, chi phí nhân công overtime tăng khác tuyến tính.
- Tháng thấp có một refund lớn hoặc một hóa đơn annual tooling.
- Giá vendor thay đổi giữa hai tháng.
- Có automation hoặc cloud tier mới.
- Mix giao dịch chuyển từ booking đơn giản sang case phức tạp.
- Low/high theo **cost** bị chọn thay vì theo **activity driver**, tạo bias.

High-low là phép tính dạy nguyên lý, **không thay được kiểm tra toàn bộ lịch sử, hợp đồng và quy tắc cost allocation**.

### 16.3. Hồi quy tuyến tính: mạnh hơn nhưng không thần kỳ

Có thể mô hình:

\[
Cost_t
=\alpha+\beta Bookings_t+\epsilon_t,
\]

với \(\alpha\) gần chi phí fixed và \(\beta\) gần biến phí/booking **nếu assumptions phù hợp**.

Nên kiểm tra:
- Có đủ số tháng/tuần độc lập đáng kể hay không.
- Mô hình residual theo volume và thời gian có dấu hiệu phi tuyến không.
- Có capacity change points (ví dụ 1.200) không.
- Price inflation, vendor tariffs và seasonality.
- Sự đồng biến do một biến nền (marketing campaign vừa tăng bookings vừa tăng support costs) khiến \(\beta\) không là pure incremental cost.
- Độ ổn định ngoài sample, không chỉ \(R^2\).

Cách cải thiện gồm:
- Biến **step indicator** \(1(Q>1.200)\).
- Tách variable driver theo transaction value, tickets, API requests.
- Fixed effects tháng/market hoặc controls khi hợp lý.
- Phân tích theo cost center và vendor thay vì tổng gộp.
- Cross-check predicted rates với invoice schedule và thực tế làm việc.

### 16.4. Không suy hạch toán từ tương quan

Nếu chi phí support tăng cùng bookings, có thể đó là variable cost, nhưng cũng có thể team vừa **tuyển một nhóm cố định** trước mùa cao điểm và volume cùng tăng theo mùa. Phân tích nên kết hợp **cost contract/process knowledge** với dữ liệu, tránh chỉ nhìn hệ số hồi quy rồi gắn nhãn.

### 16.5. Unit metric phải có currency và interval

Nếu biến phí 0,04 được ước lượng bằng **triệu VND/booking**, không được đưa nó vào công thức tính bằng **VND/booking** mà quên nhân một triệu. Nếu cost pool ở tuần nhưng bookings theo tháng, slope không có ý nghĩa ổn định.

Với biến phí theo GMV, nên dùng cả **cost per VND transaction value** nếu driver thực là phí phần trăm, chứ không ép về cost per count khi order value thay đổi.

## 17. Hợp đồng dữ liệu cho phân loại chi phí

Để tái lập bài toán, cần liên kết **event/booking source**, **cost ledger** và **decision assumptions**.

### 17.1. Những nguồn thường cần

| Nguồn | Grain | Trường hoặc kiểm tra chính |
| --- | --- | --- |
| **Canonical completed bookings** | `booking_id` | `completed_at`, `gmv`, `currency`, `final_status`, refund flag |
| **Platform revenue** | `booking_id` hoặc revenue event | `take_rate`, `platform_revenue`, net/gross-of-voucher convention |
| **Payment fees** | Payment/settlement ID | Billed fees, refunds, volume tiers, FX |
| **Support tickets/cost** | Ticket/case | Handling minutes, vendor rate, internal salaries riêng |
| **Risk costs** | Case/order/cohort | Fraud expected losses, chargeback finality |
| **Partner payout fees** | Payout transaction | Payout ID, commission vs pass-through |
| **Voucher/referral campaigns** | Redemption/new account | Funding entity, amount, cap, business key |
| **Acquisition costs** | Campaign/invoice line | Cost object, date, currency, cohort |
| **Payroll** | Team/cost center/month | Fixed base, overtime, staff changes, allocation |
| **Cloud vendor invoices** | Service/tier/period | Base tier, overage, usage driver |
| **Facility and licenses** | Contract/month | Committed amount, termination and renewal terms |
| **Capacity plan** | Market/service/month | Threshold, available slots, incremental step |
| **Decision scenario** | Scenario × period | Baseline \(Q\), target \(Q\), incremental drivers, horizon |
| **FX/currency** | Currency/date/source | Conversion rate and policy version |

**Không JOIN raw tickets với raw payment events theo booking trước khi aggregate riêng**: một booking có ba tickets và hai payment events sẽ thành sáu dòng, nhân doanh thu/phí. Aggregate từng dòng chi **về booking** hoặc giữ cost driver độc lập rồi mới tổng hợp.

### 17.2. Một bảng chi phí đã được chuẩn hóa

| Trường | Vai trò |
| --- | --- |
| `cost_item_id` | Unique invoice/expense source ID |
| `cost_center` | Owner và cost purpose |
| `cost_object` | Booking, customer, listing, market, team |
| `driver_name` | Booking count, GMV, ticket, payout, FTE, contract tier |
| `period_start/end` | Kỳ ghi nhận chi phí |
| `amount_base_currency` | Tiền sau FX policy |
| `fixed_component` | Phần fixed được chốt theo contract |
| `variable_rate` | Đơn giá gắn driver |
| `step_threshold` | Ngưỡng workload nếu có |
| `step_increment` | Chi phí mở bậc |
| `avoidable_for_decision` | Có/không/cần xác minh |
| `scope_version` | Mapping kế toán → decision model |
| `source_as_of` | Mốc chốt Finance |

Một bảng phân loại chuẩn nên có **evidence**: source invoice, vendor tier, nhân sự ca trực hoặc cost-accounting policy, không chỉ một flag `is_variable` không rõ nguồn.

### 17.3. As-of, refund và thay đổi contract

- Completed booking hôm nay có thể bị refund sau một tuần.
- Finance có thể ghi payment fee theo settlement date khác booking date.
- Vendor cloud chốt kỳ hóa đơn vào đầu tháng sau.
- Hợp đồng thuê văn phòng hoặc team headcount có thể đổi giữa tháng.
- FX conversion có thể cần theo booking day hoặc invoice day.
- Một tool được trả phí annual nhưng phục vụ nhiều kỳ.

Cần chọn **accrual/recognition rules** hoặc **cash decision model** nhất quán và có reconciliation giữa hai lớp. Không để difference do accounting timing bị hiểu nhầm là thay đổi cost behavior.

### 17.4. Dữ liệu thật cần được bảo vệ

Chi phí vận hành, hợp đồng vendor, lương và điều khoản thương mại có thể nhạy cảm. Nên làm việc với:
- Tài khoản, booking IDs đã pseudonymize khi cần.
- Quyền tối thiểu theo công việc.
- Tổng hợp theo nhóm đủ lớn.
- Không lộ chi tiết lương/contract không cần thiết trong báo cáo.
- Lưu lineage và version, tránh copy bảng nguồn sang nơi không được phép.

**Câu hỏi cuối trước khi tính:** “Nếu kỳ này tăng từ Q sang Q+ΔQ, dòng nguồn nào trong ledger thật sự đổi, vì sao, ở kỳ nào, và theo contract nào?” Khi trả lời được, việc phân loại fixed/variable mới có ý nghĩa ra quyết định.


## 18. SQL PostgreSQL: tính bốn kịch bản theo cùng cost contract

Đoạn SQL **tự chứa** sau dùng `VALUES`, không kết nối nguồn production. Tất cả tiền đều là **triệu VND/tháng**; \(Q\) là completed bookings. Nó đưa **base fixed** và **step-fixed** ra hai cột riêng, không lặp chi phí một lần cho từng booking.

~~~sql
-- PostgreSQL: giả định phục vụ học tập.
-- Unit: triệu VND; 1 booking có GMV 1.5 triệu.
WITH
unit_assumptions AS (
    SELECT
      1.50::numeric AS gmv_per_booking,
      0.20::numeric AS take_rate,
      0.018::numeric AS payment_per_booking,
      0.022::numeric AS service_per_booking,
      0.010::numeric AS risk_per_booking,
      0.005::numeric AS payout_per_booking,

      180::numeric AS base_fixed_month,
      1200::integer AS base_capacity,
      1600::integer AS max_modeled_capacity,
      35::numeric AS step_fixed_month,

      0.060::numeric AS acquisition_per_program_booking,
      0.040::numeric AS voucher_per_program_booking
),
scenario_inputs(scenario, bookings, program_bookings) AS (
    VALUES
      ('A_base',           1000, 0),
      ('B_base_capacity',  1200, 0),
      ('C_extra_tier',     1400, 0),
      ('D_program',        1400, 400)
),
per_scenario AS (
    SELECT
      s.scenario,
      s.bookings,
      s.program_bookings,
      u.gmv_per_booking * u.take_rate AS revenue_unit,
      u.payment_per_booking
        + u.service_per_booking
        + u.risk_per_booking
        + u.payout_per_booking AS normal_variable_unit,
      u.acquisition_per_program_booking
        + u.voucher_per_program_booking AS program_variable_unit,
      u.base_fixed_month,
      CASE
        WHEN s.bookings > u.base_capacity
          THEN u.step_fixed_month
        ELSE 0::numeric
      END AS step_fixed_month
    FROM scenario_inputs s
    CROSS JOIN unit_assumptions u
    WHERE s.bookings BETWEEN 0 AND u.max_modeled_capacity
      AND s.program_bookings BETWEEN 0 AND s.bookings
),
cost_bridge AS (
    SELECT
      scenario,
      bookings,
      program_bookings,
      bookings * revenue_unit AS platform_revenue,
      bookings * normal_variable_unit AS normal_variable_cost,
      program_bookings * program_variable_unit AS program_cost,
      base_fixed_month,
      step_fixed_month,
      bookings * (revenue_unit - normal_variable_unit)
        AS contribution_before_program
    FROM per_scenario
)
SELECT
  scenario,
  bookings,
  program_bookings,
  platform_revenue,
  normal_variable_cost,
  contribution_before_program,
  program_cost,
  base_fixed_month,
  step_fixed_month,
  contribution_before_program
    - program_cost
    - base_fixed_month
    - step_fixed_month AS operating_result,

  ROUND(
    (normal_variable_cost + program_cost
       + base_fixed_month + step_fixed_month)
    / NULLIF(bookings, 0), 6
  ) AS modeled_cost_per_booking_million
FROM cost_bridge
ORDER BY scenario;
~~~

Kết quả kỳ vọng:

| Scenario | Bookings | Revenue | Normal VC | CM trước chương trình | Program cost | Fixed + step | Result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **1.000** | **300** | **55** | **245** | **0** | **180** | **65** |
| **B** | **1.200** | **360** | **66** | **294** | **0** | **180** | **114** |
| **C** | **1.400** | **420** | **77** | **343** | **0** | **215** | **128** |
| **D** | **1.400** | **420** | **77** | **343** | **40** | **215** | **88** |

### 18.1. SQL mới là công thức; không tự là thực tế kinh doanh

Các dòng `VALUES` đưa số liệu giả định vào công thức. Trong production cần:
- Lấy revenue từ **canonical completed bookings/platform revenue**, không từ raw GMV nếu doanh nghiệp là agent.
- Lấy variable payment/support/risk/payout từ nguồn có policy được chốt.
- Lấy payroll, hosting base, văn phòng và capacity-tier contracts từ Finance/Operations.
- Xác nhận 400 `program_bookings` từ data source hợp lệ, không coi attribution là incrementality.
- Tránh thay `risk_per_booking` bằng một khoản actual chargeback rải rác mà quên lookback/finality.
- Kiểm tra những kịch bản \(Q>1.600\) không được xử lý bởi cost model hiện tại; không âm thầm extrapolate.

### 18.2. Những check SQL cần đi kèm

Trong sản xuất nên kiểm tra:
- `COUNT(DISTINCT booking_id)` khớp completed booking count sau refund QA.
- Mỗi booking có một nguồn revenue canonical.
- Payment fees, support tickets và voucher events được **aggregate riêng** trước khi nối.
- `source_cost_id` không bị dùng hai lần trong direct và fixed pools.
- Hóa đơn thuê tài sản/payout pass-through không tự biến thành revenue hoặc variable expense sai phía platform.
- Chi phí theo ngày được gắn đúng calendar/contract period và currency.
- Capacity tier 35 chỉ tính **một lần** nếu mở trong tháng; nếu mở giữa tháng, có policy prorate.
- Voucher đã được trừ khỏi revenue hay sẽ được trừ như cost — **chỉ một lần**.
- Reconciliation bridge từng scenario khớp bằng tổng cost components.

### 18.3. Truy vấn high-low mẫu độc lập

Đoạn sau dùng **chỉ hai điểm của phần 16**, không đọc bảng scenario phía trên:

~~~sql
WITH cost_points(bookings, mixed_cost_million) AS (
    VALUES (800::numeric, 64::numeric),
           (1200::numeric, 80::numeric)
),
extremes AS (
    SELECT
      MIN(bookings) AS low_q,
      MAX(bookings) AS high_q,
      MIN(mixed_cost_million) AS low_cost,
      MAX(mixed_cost_million) AS high_cost
    FROM cost_points
)
SELECT
  (high_cost-low_cost)
    / NULLIF(high_q-low_q, 0) AS estimated_variable_per_booking,
  low_cost - low_q *
    ((high_cost-low_cost)
     / NULLIF(high_q-low_q, 0)) AS estimated_fixed_cost
FROM extremes;
~~~

Kết quả dự kiến: **0,04 triệu VND/booking** và **32 triệu VND fixed**. Ở dữ liệu thật, phải chọn chi phí tương ứng **theo low/high activity**, không lấy `MIN(cost)` và `MAX(cost)` nếu chi phí không đơn điệu. Query đơn giản này chỉ phù hợp với **hai điểm minh họa** được thiết kế có cost tăng cùng hoạt động.

## 19. Python pandas: mô hình kịch bản, reconciliation và sensitivity

Đoạn Python dùng Python 3, `pandas` và `math`; không truy cập files, ngân hàng hay hệ thống nội bộ.

~~~python
import math
import pandas as pd


# Tiền tính bằng triệu VND; mỗi Q là completed bookings.
GMV_UNIT = 1.5
TAKE_RATE = 0.20
REVENUE_UNIT = GMV_UNIT * TAKE_RATE  # 0.300

VARIABLE_COMPONENTS = {
    "payment": 0.018,
    "service": 0.022,
    "risk": 0.010,
    "payout": 0.005,
}
VARIABLE_UNIT = sum(VARIABLE_COMPONENTS.values())  # 0.055
CONTRIBUTION_UNIT = REVENUE_UNIT - VARIABLE_UNIT  # 0.245

BASE_FIXED = {
    "core_ops_salaries": 95.0,
    "core_infrastructure": 30.0,
    "office_licenses": 35.0,
    "management_tools": 20.0,
}
BASE_FIXED_TOTAL = sum(BASE_FIXED.values())  # 180
BASE_CAPACITY = 1200
MAX_MODELED_CAPACITY = 1600
STEP_FIXED = 35.0

PROGRAM_ACQUISITION_UNIT = 0.060
PROGRAM_VOUCHER_UNIT = 0.040


def evaluate_scenario(bookings, program_bookings=0):
    """Return a model bridge, NOT a causal effect estimate."""
    assert isinstance(bookings, int) and bookings >= 0
    assert isinstance(program_bookings, int)
    assert 0 <= program_bookings <= bookings
    assert bookings <= MAX_MODELED_CAPACITY, (
        "Outside relevant range: require new cost model"
    )

    revenue = bookings * REVENUE_UNIT
    normal_variable = bookings * VARIABLE_UNIT
    contribution = revenue - normal_variable

    marketing = program_bookings * PROGRAM_ACQUISITION_UNIT
    voucher = program_bookings * PROGRAM_VOUCHER_UNIT
    program_cost = marketing + voucher

    step = STEP_FIXED if bookings > BASE_CAPACITY else 0.0
    total_fixed = BASE_FIXED_TOTAL + step
    result = contribution - program_cost - total_fixed

    total_cost = normal_variable + program_cost + total_fixed
    average_cost = total_cost / bookings if bookings else float("nan")

    return {
        "bookings": bookings,
        "program_bookings": program_bookings,
        "platform_revenue": revenue,
        "normal_variable_cost": normal_variable,
        "contribution_before_program": contribution,
        "program_marketing": marketing,
        "platform_voucher": voucher,
        "program_cost": program_cost,
        "base_fixed": BASE_FIXED_TOTAL,
        "step_fixed": step,
        "total_fixed": total_fixed,
        "operating_result": result,
        "modeled_average_cost": average_cost,
    }


scenarios = {
    "A_base": evaluate_scenario(1000),
    "B_base_capacity": evaluate_scenario(1200),
    "C_extra_tier": evaluate_scenario(1400),
    "D_program": evaluate_scenario(1400, 400),
}

report = pd.DataFrame.from_dict(scenarios, orient="index")
print(report.to_string(float_format=lambda x: f"{x:.6f}"))

# Kiểm tra phép cộng cho từng scenario.
for _, r in report.iterrows():
    assert math.isclose(
        r["platform_revenue"]
        - r["normal_variable_cost"]
        - r["program_cost"]
        - r["total_fixed"],
        r["operating_result"],
        abs_tol=1e-9
    )
    assert math.isclose(
        r["program_marketing"] + r["platform_voucher"],
        r["program_cost"],
        abs_tol=1e-9
    )

assert math.isclose(REVENUE_UNIT, 0.300)
assert math.isclose(VARIABLE_UNIT, 0.055)
assert math.isclose(CONTRIBUTION_UNIT, 0.245)
assert math.isclose(BASE_FIXED_TOTAL, 180.0)

assert math.isclose(
    report.loc["A_base", "operating_result"], 65
)
assert math.isclose(
    report.loc["B_base_capacity", "operating_result"], 114
)
assert math.isclose(
    report.loc["C_extra_tier", "operating_result"], 128
)
assert math.isclose(
    report.loc["D_program", "operating_result"], 88
)
assert math.isclose(
    report.loc["D_program", "program_cost"], 40
)

delta_A_to_B = (
    report.loc["B_base_capacity", "operating_result"]
    - report.loc["A_base", "operating_result"]
)
delta_A_to_C = (
    report.loc["C_extra_tier", "operating_result"]
    - report.loc["A_base", "operating_result"]
)
delta_A_to_D = (
    report.loc["D_program", "operating_result"]
    - report.loc["A_base", "operating_result"]
)
delta_B_to_D = (
    report.loc["D_program", "operating_result"]
    - report.loc["B_base_capacity", "operating_result"]
)

assert math.isclose(delta_A_to_B, 49)
assert math.isclose(delta_A_to_C, 63)
assert math.isclose(delta_A_to_D, 23)
assert math.isclose(delta_B_to_D, -26)

print("Changes vs base (B,C,D):",
      delta_A_to_B, delta_A_to_C, delta_A_to_D)
print("Change of D vs B:", delta_B_to_D)

# Break-even trong base tier.
base_breakeven = math.ceil(
    BASE_FIXED_TOTAL / CONTRIBUTION_UNIT
)
assert base_breakeven == 735
assert math.isclose(
    evaluate_scenario(1201)["operating_result"],
    79.245, abs_tol=1e-9
)

# Tại 1200 bookings, số bookings bổ sung để bù step 35.
extra_units_for_step = math.ceil(
    STEP_FIXED / CONTRIBUTION_UNIT
)
assert extra_units_for_step == 143

# Nếu mọi booking bổ sung so base được gán program
# với chi phí 0.10/booking, trong step tier:
program_unit_contribution = (
    CONTRIBUTION_UNIT
    - PROGRAM_ACQUISITION_UNIT
    - PROGRAM_VOUCHER_UNIT
)
incremental_units_for_step = math.ceil(
    STEP_FIXED / program_unit_contribution
)
assert math.isclose(program_unit_contribution, 0.145)
assert incremental_units_for_step == 242

# Bảng sensitivity giả định cùng revenue/cost mix và tier.
for q in (1000, 1200, 1201, 1242, 1343, 1400):
    n_program = max(0, q - 1000)
    print(q, evaluate_scenario(q, n_program)["operating_result"])

# Mixed-cost high-low: bộ số ĐỘC LẬP, không cộng main model.
q_low, cost_low = 800, 64.0
q_high, cost_high = 1200, 80.0
v_est = (cost_high - cost_low) / (q_high - q_low)
f_est = cost_low - v_est * q_low

assert math.isclose(v_est, 0.04)
assert math.isclose(f_est, 32)
assert math.isclose(f_est + v_est * 1000, 72)
print("High-low independent example:", v_est, f_est)
~~~

### 19.1. Điểm mạnh và giới hạn của code

Code giúp:
- Tính tất cả scenario từ **cùng contract**.
- Tách voucher và marketing theo **số booking đủ điều kiện**.
- Ngăn scenario vượt 1.600 bị âm thầm extrapolate.
- Đối soát tổng result với từng cost component.
- Đổi \(Q\) để kiểm tra bước công suất.
- Phân biệt **bảng sensitivity điều kiện** với causal forecasting.

Nhưng code **không** xác nhận demand 1.400 thật có thể đạt, thị trường đủ inventory, hay voucher tạo thêm khách. Điều đó cần product/operations evidence và **thiết kế đo lường nhân quả** khi quyết định liên quan tác động của chương trình.

### 19.2. Chi phí tiền tệ không nên tự tin dùng float trong ledger sản xuất

Bài dùng `float` vì đơn vị triệu VND và số giả đơn giản; khi làm việc với hóa đơn:
- Dùng **integer VND** hoặc kiểu decimal/numeric thích hợp.
- Có quy tắc rounding và precision.
- Không thay null/missing source bằng 0 nếu chưa xác minh.
- Cần FX policy nếu nhiều tiền tệ.
- Đối soát invoice/source IDs và refunds riêng.
- Không chấp nhận chênh lớn chỉ vì `math.isclose` cho phép một tolerance rộng.

**Các assertions trong code là kiểm tra học tập, không thay một vòng QA source thật.**


## 20. R base: tái lập cầu nối và ngưỡng công suất

Ví dụ R tự chứa dùng **base R**, không cần package hoặc dữ liệu bên ngoài. Nó tái tạo đúng bốn kịch bản chính và ví dụ high-low riêng, không cố suy quan hệ nhân quả giữa marketing và sản lượng.

~~~r
# Đơn vị: triệu VND/tháng, bookings là số nguyên.
gmv_unit <- 1.5
take_rate <- 0.20
revenue_unit <- gmv_unit * take_rate

variable_components <- c(
  payment = 0.018,
  service = 0.022,
  expected_risk = 0.010,
  payout = 0.005
)
variable_unit <- sum(variable_components)
contribution_unit <- revenue_unit - variable_unit

base_fixed_components <- c(
  core_ops_salaries = 95,
  core_infrastructure = 30,
  office_licenses = 35,
  management_tools = 20
)
base_fixed <- sum(base_fixed_components)

base_capacity <- 1200
max_modeled_capacity <- 1600
step_fixed <- 35
marketing_unit <- 0.060
voucher_unit <- 0.040

evaluate_scenario <- function(bookings, program_bookings=0) {
  stopifnot(
    length(bookings) == 1,
    bookings >= 0,
    bookings == floor(bookings),
    bookings <= max_modeled_capacity,
    length(program_bookings) == 1,
    program_bookings >= 0,
    program_bookings == floor(program_bookings),
    program_bookings <= bookings
  )

  revenue <- bookings * revenue_unit
  variable_cost <- bookings * variable_unit
  contribution <- revenue - variable_cost

  marketing <- program_bookings * marketing_unit
  voucher <- program_bookings * voucher_unit
  program_cost <- marketing + voucher

  step <- if (bookings > base_capacity) step_fixed else 0
  total_fixed <- base_fixed + step

  result <- contribution - program_cost - total_fixed
  total_cost <- variable_cost + program_cost + total_fixed

  c(
    bookings = bookings,
    program_bookings = program_bookings,
    platform_revenue = revenue,
    normal_variable = variable_cost,
    contribution_before_program = contribution,
    marketing = marketing,
    voucher = voucher,
    program_cost = program_cost,
    base_fixed = base_fixed,
    step_fixed = step,
    total_fixed = total_fixed,
    operating_result = result,
    avg_cost_per_booking = if (bookings > 0)
      total_cost / bookings else NA_real_
  )
}

scenario_A <- evaluate_scenario(1000)
scenario_B <- evaluate_scenario(1200)
scenario_C <- evaluate_scenario(1400)
scenario_D <- evaluate_scenario(1400, 400)

scenarios <- rbind(
  A_base = scenario_A,
  B_base_capacity = scenario_B,
  C_extra_tier = scenario_C,
  D_program = scenario_D
)

print(round(scenarios, 6))

# Bất biến cầu nối.
calculated_results <- (
  scenarios[, "platform_revenue"]
  - scenarios[, "normal_variable"]
  - scenarios[, "program_cost"]
  - scenarios[, "total_fixed"]
)

stopifnot(
  abs(revenue_unit - 0.3) < 1e-9,
  abs(variable_unit - 0.055) < 1e-9,
  abs(contribution_unit - 0.245) < 1e-9,
  base_fixed == 180,
  all(abs(
    calculated_results - scenarios[, "operating_result"]
  ) < 1e-9),
  abs(scenario_A["operating_result"] - 65) < 1e-9,
  abs(scenario_B["operating_result"] - 114) < 1e-9,
  abs(scenario_C["operating_result"] - 128) < 1e-9,
  abs(scenario_D["operating_result"] - 88) < 1e-9,
  abs(scenario_D["program_cost"] - 40) < 1e-9
)

delta_A_B <- (
  scenario_B["operating_result"]
  - scenario_A["operating_result"]
)
delta_A_C <- (
  scenario_C["operating_result"]
  - scenario_A["operating_result"]
)
delta_A_D <- (
  scenario_D["operating_result"]
  - scenario_A["operating_result"]
)
delta_B_D <- (
  scenario_D["operating_result"]
  - scenario_B["operating_result"]
)

stopifnot(
  abs(delta_A_B - 49) < 1e-9,
  abs(delta_A_C - 63) < 1e-9,
  abs(delta_A_D - 23) < 1e-9,
  abs(delta_B_D + 26) < 1e-9
)
cat(sprintf(
  "Delta vs A: B=%.1f, C=%.1f, D=%.1f\n",
  delta_A_B, delta_A_C, delta_A_D
))

# Break-even trong base tier: ceiling vì bookings là integer.
break_even_base <- ceiling(base_fixed / contribution_unit)
additional_for_step <- ceiling(step_fixed / contribution_unit)

program_unit_cm <- (
  contribution_unit - marketing_unit - voucher_unit
)
additional_for_program_step <- ceiling(
  step_fixed / program_unit_cm
)

stopifnot(
  break_even_base == 735,
  additional_for_step == 143,
  abs(program_unit_cm - 0.145) < 1e-9,
  additional_for_program_step == 242,
  abs(evaluate_scenario(1201)["operating_result"]
      - 79.245) < 1e-9
)

cat(sprintf(
  "Base break-even Q=%d, step extra=%d, program step extra=%d\n",
  break_even_base,
  additional_for_step,
  additional_for_program_step
))

# Kiểm tra breakpoints; mô hình là piecewise, không smooth.
for (q in c(1000, 1200, 1201, 1242, 1343, 1400)) {
  program <- max(0, q - 1000)
  result <- evaluate_scenario(q, program)["operating_result"]
  cat(sprintf("Q=%d, promo=%d, result=%.3f\n",
              q, program, result))
}

# Bộ high-low là ví dụ độc lập, KHÔNG cộng chi phí chính.
low_q <- 800
high_q <- 1200
low_cost <- 64
high_cost <- 80

v_est <- (high_cost-low_cost) / (high_q-low_q)
f_est <- low_cost - v_est * low_q
stopifnot(
  abs(v_est - 0.04) < 1e-9,
  abs(f_est - 32) < 1e-9,
  abs(f_est + 1000 * v_est - 72) < 1e-9
)
cat(sprintf(
  "High-low v=%.3f million/booking, F=%.1f million\n",
  v_est, f_est
))
~~~

### 20.1. Những gì R/Python xác minh được

Cả hai đoạn mã:
- Có **định nghĩa biến phí, định phí và bậc capacity tách riêng**.
- Phân biệt total cost và per-unit allocated cost.
- Tạo scenario ở cùng đơn vị tiền.
- Bảo toàn phương trình revenue − costs = result.
- Kiểm tra chênh giữa A/B/C/D.
- Không tính step35 cho bookings bằng hoặc dưới 1.200.
- Không cho sử dụng cost model trên 1.600 mà không có cấu hình mới.
- Có high-low case độc lập để người học thực hành.

Nhưng mã **không kiểm chứng giả định demand**, không đo opportunity cost, không chứng minh 400 bookings chương trình là incremental, và không thay Finance QA. Phân tích tác động chương trình cần đối chứng như A/B test hoặc phương pháp nhân quả với giả định được công bố.

## 21. Những phép kiểm tra trước khi khuyến nghị mở rộng

### 21.1. Kiểm tra doanh thu và contribution

| Kiểm tra | Lỗi có thể xảy ra | Cách đối soát |
| --- | --- | --- |
| **Principal vs agent revenue** | Coi GMV toàn bộ là revenue | Kiểm tra hợp đồng/take rate và Finance |
| **Completed booking count** | Đếm requests/canceled/duplicate | Canonical bookings và final status |
| **Revenue amount** | Voucher đã trừ khỏi net revenue nhưng lại trừ tiếp | Gross-vs-net voucher convention |
| **Payment fee** | Percent-of-GMV bị ép thành flat fee khi GMV mix đổi | Gateway invoice × GMV/payments |
| **Support variable** | Lương cố định bị trừ cả ở v và F | Cost pool và payroll reconciliation |
| **Risk cost** | Expected reserve và actual refunds đếm trùng | Loss accounting/finality rule |
| **Payout cost** | Một payout gộp nhiều bookings | Payout grain và allocation |
| **Campaign cost** | Media/agency/voucher tính hai lần | Cost source IDs, attribution scope |
| **Fixed cost** | Lương/office/pricing hợp đồng đã đổi | Month-level Finance và headcount |
| **Step cost** | Mở tier nhưng quên 35 hoặc trừ 35 cho mỗi booking | Capacity contract và invoice |
| **Currency** | VND nghìn/triệu hoặc USD bị cộng sai | Unit conversion và FX policy |
| **Period timing** | Booking tháng này, fee settle tháng sau | Accrual/reconciliation as-of |
| **Source completeness** | Missing order là 0, thiếu vendor invoice | QA cảnh báo và chốt nguồn |
| **Shared overhead** | Phân bổ cho segment rồi coi là khoản tránh được | Avoidability decision check |
| **Supply opportunity cost** | Không tính displacement của regular bookings | Inventory/supplier-level analysis |

### 21.2. Các bất biến toán học

Trong mô hình chính và không có khoản khác:

\[
PlatformRevenue
=Q\times0{,}300.
\]

\[
VariableCost
=Q\times(0{,}018+0{,}022+0{,}010+0{,}005)
=Q\times0{,}055.
\]

\[
ProgramCost
=ProgramBookings\times(0{,}060+0{,}040).
\]

\[
OperatingResult
=PlatformRevenue-VariableCost
-ProgramCost-180-StepCost(Q).
\]

Nếu kết quả không khớp dù cùng một cost contract, chưa nên công bố. Ngoài mô hình, cần thêm đúng các khoản liên quan như supplier cofunding, refunds, taxes, FX, incremental fixed allocations hoặc opportunity costs nếu câu hỏi yêu cầu.

### 21.3. Phân biệt kiểm tra kết quả với kiểm tra giả định

Một bảng cộng chính xác không chứng minh:
- 1.400 bookings sẽ thực sự xảy ra khi tăng chi marketing.
- Take rate 20% giữ nguyên khi tăng volume.
- Variable support thật sự tăng đúng 22.000/booking.
- Fraud risk không thay đổi theo cohort.
- Ca trực mới có thể thuê với giá 35 triệu.
- Nguồn cung đủ khả dụng.
- Voucher không làm những khách full-price chuyển qua giá thấp.
- 400 program-associated bookings là khách/giao dịch **tăng thêm**.

Đây là những **assumptions phải đo/kiểm tra riêng** bằng nguồn thật, thử nghiệm hoặc analysis plan.

### 21.4. Sensitivity trước khi quyết định

Một báo cáo scenario nên kiểm tra ít nhất:
- Bookings ±10% quanh dự báo.
- Take rate và giá trị booking mix.
- Payment fee theo GMV và currency.
- Support contacts per booking.
- Refund/fraud rate.
- Program expense per eligible booking.
- Bậc capacity và threshold thay thế.
- Chi phí fixed nào tránh được nếu không mở rộng.
- Supplier response/availability và cannibalization.
- Hợp đồng dài hạn, thời gian thuê thêm nhân sự.

Bảng sensitivity cần **ghi rõ điều kiện cố định biến nào**. Không tự diễn giải thay đổi một tham số kế toán là **tác động nhân quả có thể xảy ra** nếu hành vi khách và supply đồng thời thay đổi.

## 22. Báo cáo cho người ra quyết định: điều gì chắc, điều gì giả định?

Một bảng tốt cần cho quản lý thấy **scenario, phạm vi chi phí, capacity threshold và chênh result** chứ không chỉ một tỷ lệ lợi nhuận.

### 22.1. Mẫu bảng một trang

~~~text
UNIT ECONOMICS — MARKETPLACE RENTAL BOOKING SCENARIOS
Scope: một tháng, completed bookings
Unit: triệu VND; platform acts as agent (revenue=20% GMV)

Price / booking (platform revenue):                0,300
Variable operations / booking:                     0,055
Contribution / booking (no campaign):              0,245

Base fixed monthly operating costs:               180
Capacity threshold:                              1.200 bookings
Additional step fixed beyond threshold:            35
Cost model validated range:                 0–1.600 bookings

                       A        B        C        D
Bookings             1.000    1.200    1.400    1.400
Revenue                300      360      420      420
Normal variable         55       66       77       77
Campaign                0        0        0       40
Fixed + step          180      180      215      215
Result                  65      114      128       88

Delta vs A               0      +49      +63      +23
Delta D vs B                               -26 (D-B)

Caution: D assumes 400 program-associated bookings,
not 400 causally incremental bookings.
Exclude corporate net-profit items outside stated scope.
~~~

### 22.2. Mẫu diễn giải có trách nhiệm

> “Trong mô hình giả định có platform revenue 300.000 VND và biến phí thường 55.000 VND trên mỗi completed booking, unit contribution là **245.000 VND**. Ở 1.000 bookings/tháng, contribution 245 triệu trừ định phí 180 triệu cho kết quả **65 triệu**. Tăng lên 1.200 bookings trong cùng công suất cho kết quả **114 triệu**; tăng lên 1.400 phải trả thêm **35 triệu step-fixed**, nên kết quả là **128 triệu**, không phải 163 triệu. Nếu 400 bookings trong kịch bản 1.400 còn chịu thêm tổng 40 triệu chi marketing và voucher, kết quả giảm còn **88 triệu**. Đây là dự báo có điều kiện, chưa ước lượng được marketing thực sự tạo thêm bao nhiêu bookings. Trước khi quyết định, cần xác minh chi phí công suất, customer mix, nguồn cung, mức tránh được của các khoản cố định và hiệu ứng tăng thêm của campaign.”

### 22.3. Các đồ thị nên sử dụng

| Biểu đồ | Mục đích | Điểm cần lưu ý |
| --- | --- | --- |
| **Cost–volume–profit** | Revenue, VC, total modeled cost theo bookings | Vẽ **bước nhảy tại Q>1.200** |
| **Scenario waterfall** | Bridge A→C hoặc A→D | Tách variable margin, step35, program40 |
| **Unit contribution distribution** | Đơn theo GMV, take rate, fee, refund | Không dùng average che đơn lỗ |
| **Capacity utilization** | Workload, support shifts, inventory | Capacity công nghệ và supply có thể khác |
| **Break-even curve** | Những vùng Q có result dương/âm | Nghiệm chỉ hợp lệ trong miền |
| **Sensitivity tornado** | Tác động giả định về volume, take rate, cost rates | Không đọc là causal response |
| **Cost reconciliation table** | Finance source → cost pools → scenarios | Bắt sai scope, duplicate và timing |
| **Cohort contribution** | Chi phí acquisition/retention và giá trị qua kỳ | Không trộn customer-level và booking-level |

### 22.4. Phân biệt actual, model và experiment

Nên gắn ba loại nhãn trên dashboard:
- **Actual observed:** Doanh thu, booking count, payroll, invoices đã đối soát.
- **Scenario modeled:** Result với \(Q=1.400\), variable/unit, step policy và promotion assumptions.
- **Causal estimate:** Chênh booking/contribution do một chương trình gây ra, cần thiết kế đối chứng và uncertainty.

Không đặt một đường “scenario projection” và gọi nó là **tác động thật của chiến dịch** chỉ vì công thức chạy tốt.

### 22.5. Hành động tiếp theo

Nếu mục tiêu là mở rộng từ 1.200 sang 1.400:
1. Xác minh giá thuê thêm ca hoặc hosting tier: **35 triệu có thật không, một lần hay theo tháng?**
2. Xem có **phương án overtime/automation** để không trả trọn step cho số đơn ít.
3. Kiểm tra nguồn cung có chỗ trống và regular bookings có bị thay thế không.
4. Nếu dùng voucher, **randomize/geo-test** khi phù hợp để biết demand tăng thêm, không chỉ attributed bookings.
5. So biên lợi nhuận theo cohort, refund, support/risk cùng horizon.
6. Chọn phương án tối ưu trong **tập các lựa chọn khả thi**, không chỉ tốt hơn một baseline yếu.
7. Ghi owner, thời điểm kiểm tra lại model và trigger đổi cost assumption.

**Câu hỏi ra quyết định cuối:** “Chúng ta có đủ bằng chứng về **mức contribution tăng thêm sau các chi phí *có thể tránh được hoặc phát sinh mới***, xét nguồn cung và horizon, để chấp nhận rủi ro của phương án này không?”


## 23. Những sai lầm phân loại và ra quyết định thường gặp

| Sai lầm | Vì sao làm sai phân tích | Cách sửa |
| --- | --- | --- |
| **“Lương luôn là fixed.”** | Có overtime, headcount steps hoặc trả theo ca | Chốt horizon/capacity và hợp đồng lao động |
| **“Cloud luôn là variable.”** | Có prepaid base tier, reserved capacity, overage | Tách base/usage/step |
| **“Thuê văn phòng không bao giờ relevant.”** | Có thể tránh khi đóng cơ sở dài hạn | Xét termination terms và horizon |
| **“Chi phí trực tiếp chắc chắn là biến phí.”** | Direct marketing retainer có thể fixed | Phân loại hai trục độc lập |
| **“Biến phí chắc chắn relevant.”** | Nếu hai phương án cùng workload, cost không đổi | Tính chênh giữa alternatives |
| **“Fixed cost chắc chắn irrelevant.”** | Capacity tier mới là chi phí incremental | Đưa bước mới vào scenario |
| **“Fixed per booking luôn không đổi.”** | Chia định phí cho nhiều bookings làm giảm tỷ lệ | Ghi **tổng F cố định**, tỷ lệ F/Q biến thiên |
| **“Đơn vị unit là người dùng hay booking đều được.”** | Driver và mẫu số khác nhau | Chọn grain theo quyết định |
| **“GMV là doanh thu nền tảng.”** | Phần lớn tiền có thể thuộc đối tác | Kiểm tra principal/agent và take rate |
| **“Một user có hai đơn là một đơn.”** | Nhầm buyer count và booking count | Dùng canonical completed order ID |
| **“Đơn hủy không có chi phí.”** | Payment, refund, support có thể phát sinh dù không completed | Mô hình riêng cancel/reversal costs |
| **“Support cost/booking có được bằng phép chia payroll.”** | Allocated rate chưa chắc variable | Xác minh thực tăng theo ticket/workload |
| **“Risk expected cost và refund actual cùng là expense mới.”** | Có thể đếm trùng provision/realized loss | Chọn convention và reconciliation |
| **“Tổng fixed180 biến mất nếu ngừng một kênh.”** | Shared contract có thể vẫn phải trả | Kiểm tra avoidability |
| **“Đã chi thiết kế voucher nên phải chạy cho đáng.”** | Sunk cost fallacy | Chỉ so relevant future changes |
| **“Đơn contribution dương luôn nên nhận.”** | Có opportunity cost khi inventory đầy | So giá trị lựa chọn thay thế |
| **“Từ 1.200→1.201 chỉ mất 55 nghìn biến phí.”** | Bỏ qua step-fixed35 triệu | Phân tích piecewise tại threshold |
| **“1.201 bookings làm cost step35 cho từng booking.”** | Nhân định phí bậc theo từng đơn | Ghi step một lần/tier |
| **“Dùng 35 triệu cho mọi Q>1.600.”** | Chưa biết tier tiếp theo | Dừng model ngoài relevant range |
| **“Giá sàn dài hạn bằng biến phí đơn.”** | Bỏ mọi fixed/capacity và lợi nhuận mục tiêu | Dùng margin pricing theo horizon |
| **“Average full cost là incremental cost.”** | Phân bổ F không phản ánh cash delta | Dùng \(\Delta Cost\) giữa phương án |
| **“Program-associated orders đều causal incremental.”** | Attribution không có counterfactual | Thử nghiệm/causal estimation |
| **“Voucher cost chỉ phát sinh cho các orders tăng thêm.”** | Người vốn mua cũng có thể redeem | Tính trên tất cả eligible redemptions thật |
| **“Trừ voucher vừa khỏi platform net revenue vừa như cost.”** | Double count discount | Revenue before/after discount policy |
| **“Chi phí marketing luôn per paid booking.”** | Media có thể mua impressions/clicks/budget | Chọn đúng driver và cohort |
| **“High-low slope luôn là biến phí thật.”** | Mix/seasonality/tier và time confounding | Dùng cost contract và validation |
| **“Mô hình cost tuyến tính extrapolate vô hạn.”** | Thay đổi staffing, tiers, risk | Relevant range và scenario piecewise |
| **“Lấy một lần kết quả dương để kết luận chương trình có lãi chắc chắn.”** | Demand forecast và source có uncertainty | Stress testing và đo causal effects |
| **“Allocated overhead được chi riêng cho từng segment.”** | Tổng corporate cost không đổi theo segment | Reconcile pooled cost và avoidable portion |
| **“Tổng cost bằng nhau nghĩa là hai phương án tương đương.”** | Revenue, opportunity và service quality có thể khác | So incremental economics và guardrails |
| **“Model profit = accounting net profit.”** | Có taxes, depreciation, corporate overhead ngoài scope | Đặt tên operating contribution/result trong scope |

### 23.1. Những kiểm tra ngữ nghĩa đơn giản

Trước khi chấp nhận một nhãn “fixed” hoặc “variable”, thử hỏi:

1. **Nếu bookings bằng 0 trong một tháng, khoản này có vẫn phải trả không?** Nếu có, có thể là fixed/committed, nhưng cần phân biệt khoản đã trả trước và minimum fee.
2. **Nếu tăng thêm đúng một booking khi có công suất dư, chi phí này có tăng thật không?**
3. **Nếu vượt ngưỡng 1.200 bookings, phải ký thêm hợp đồng/ca trực gì?**
4. **Nếu dừng kênh hoặc thị trường vào ngày mai, khoản chi nào thực sự không còn?**
5. **Nếu tất cả listing đang kín, booking mới có chiếm chỗ một booking khác không?**
6. **Nếu kéo dài horizon từ một tuần lên một năm, phân loại có thay đổi không?**

Những câu hỏi này thường phát hiện lỗi trước cả khi xây mô hình hồi quy hay dashboard.

### 23.2. Mức chính xác giả không làm lập luận mạnh hơn

Một bảng ghi “incremental result = +23,000000 triệu” có thể rất chính xác về số học nhưng thiếu bằng chứng rằng:
- Volume tăng đúng 400.
- Promo costs áp đúng 400 mà không cannibalize.
- Step fixed 35 là mức hợp đồng thật.
- Support cost/booking không đổi.
- Nhu cầu đủ và supply không nghẽn.

Báo cáo nên dùng **độ chính xác tương xứng với dữ liệu**, kèm sensitivity. Không được dùng nhiều chữ số thập phân để thay cho **độ chắc chắn kinh doanh**.

## 24. Bài tập độc lập: phân loại và quyết định vượt ngưỡng công suất

*Bài tập này dùng **bộ dữ liệu giả định mới**, độc lập với bộ số 1.000–1.400 bookings và high-low ở các phần trước. **Không cộng hoặc ghép dữ liệu hai case.***

Một nền tảng đặt thuê tài sản tính economics cho một tháng. Doanh nghiệp hoạt động theo mô hình agent, chỉ ghi nhận **phí dịch vụ nền tảng**, không ghi toàn bộ GMV như doanh thu.

### 24.1. Revenue và biến phí một completed booking

| Thành phần | Giá trị/booking | Bản chất |
| --- | ---: | --- |
| GMV | **1.250.000 VND** | Giá trị giao dịch |
| Platform take rate | **20%** | Phí dịch vụ |
| Platform revenue trước voucher | **250.000 VND** | Doanh thu nền tảng |
| Payment fee | **15.000 VND** | Biến phí theo booking ở mix bài |
| Service/support case cost | **25.000 VND** | Biến phí theo booking ở mix bài |
| Risk-related variable expected cost | **10.000 VND** | Biến phí kỳ vọng |
| **Tổng biến phí thường** | **50.000 VND** | Cộng ba dòng |

### 24.2. Fixed cost và capacity

- **Base operating fixed cost =120 triệu VND/tháng** cho tới và gồm **1.000 completed bookings/tháng**.
- Nếu có hơn 1.000 và tới **1.350 bookings/tháng**, cần **một khoản step-fixed 18 triệu VND/tháng** để mở ca/hạ tầng.
- Không có cost tier khác được mô tả ngoài 1.350.
- Fixed120 không tăng theo booking trong base tier; step18 chỉ trả khi vượt threshold.

### 24.3. Các scenario

- **A:** 800 completed bookings, không chương trình.
- **B:** 1.000 completed bookings, không chương trình.
- **C:** 1.100 completed bookings, không chương trình.
- **D:** 1.100 completed bookings, trong đó **300 bookings thuộc chương trình** chịu thêm:
  - Marketing/direct acquisition expense **50.000 VND/booking thuộc chương trình**.
  - Voucher do nền tảng tài trợ **20.000 VND/booking thuộc chương trình**.
  - Không có fixed setup cost khác.
  - Program cost trên 300 là **giả định scenario**, không chứng minh 300 đơn là causal incremental.

Mọi voucher được trừ **một lần riêng** vì revenue 250.000 VND/booking ghi **trước voucher**; không có refund, tax hoặc GMV mix change trong bài. Số tiền aggregate tính bằng **triệu VND/tháng**.

### Phần A — Công thức và phân loại

1. Định nghĩa **variable cost**, **fixed cost** và **step-fixed** trong phạm vi case, nêu driver/horizon.
2. Tính **unit platform revenue**, **unit variable cost** và **unit contribution không có chương trình**.
3. Vì sao GMV 1.250.000 không được thay revenue 250.000?
4. Tính total fixed ở A/B/C/D.
5. Marketing50.000 và voucher20.000 trong D là variable theo driver nào? Có thể gọi trực tiếp 300 bookings đó là 300 bookings tăng thêm vì chương trình không?
6. Tính **average allocated base fixed/booking** ở A và B. Tổng base fixed có thay đổi không?

### Phần B — Tính bốn kịch bản

7. Tính platform revenue, biến phí thường, contribution trước fixed và operating result của **A**.
8. Tính bốn giá trị tương ứng của **B**; chênh result B−A?
9. Tính bốn giá trị tương ứng của **C**, nhớ step18; chênh C−A và C−B?
10. Tính tổng marketing cost, voucher cost và **operating result của D**.
11. Tính chênh D−A, D−B và D−C. Vì sao cùng 1.100 bookings mà C và D cho result khác?
12. Tính **unit contribution sau chi phí chương trình** cho một program-associated booking và tổng CM trước fixed của D bằng hai cách.
13. Tính **average modeled cost/booking** ở A, B, C, D, với tất cả cost trong scope.
14. Tính **base-tier break-even bookings** khi không có chương trình.
15. Đang ở 1.000 bookings với result của B, cần ít nhất bao nhiêu **regular bookings** tăng thêm để bù step18? Bao nhiêu bookings tổng?
16. Kết quả ở 1.001 bookings không chương trình là bao nhiêu? Vì sao có thể thấp hơn ở 1.000?
17. Nếu so C và D, khoản nào cần được đưa vào **incremental cost giữa hai phương án** và khoản nào không đổi?
18. Nếu ai đó lấy average cost ở A nhân số bookings tăng thêm 300 để dự đoán incremental costs A→C, sai ở đâu?

### Phần C — Quyết định có điều kiện và nguồn dữ liệu

19. Nếu D có 300 program-associated bookings nhưng chưa có control, có được kết luận marketing tạo thêm 300 giao dịch không?
20. Một program booking với unit CM dương 130.000 VND **thay** một regular booking có unit CM 200.000 trên cùng suất listing; chênh contribution là bao nhiêu? Khi nào chênh đó relevant?
21. Base fixed120 gồm lương đã cam kết trong tháng. Nếu dừng market ngày mai nhưng vẫn phải trả lương tháng này, có được ghi toàn bộ 120 là cash saving không?
22. Nếu support25.000/booking thực tế chỉ là payroll cố định đã được tính trong 120, phải sửa cost bridge thế nào?
23. Nếu một booking có refund tuần sau và payment fee vẫn phát sinh, cần làm gì trước khi coi booking “completed có contribution dương”?
24. Nêu **ba dấu hiệu** khiến mô hình tuyến tính bị vượt relevant range.
25. Viết đoạn báo cáo 5–7 câu so C/D với A/B, phân biệt unit contribution, fixed step, chênh result và giới hạn causal.

**Tự tính trước khi xem đáp án.** Phân loại chi phí phải dựa trên **hành vi tiền theo decision/horizon**, không phải tên tài khoản chi phí trong bảng kế toán.

## 25. Lời giải bài tập và tự kiểm tra từng phép tính

### Đáp án phần A — Contract

**1.** Biến phí thường thay đổi với **số completed bookings** trong case (payment/support/risk). Base fixed120 giữ nguyên tới 1.000 bookings trong **một tháng**; step-fixed18 phát sinh **một lần mỗi tháng** khi bookings>1.000 và tới 1.350. Đây là mô hình trong **relevant range**, không phải thuộc tính vĩnh viễn của payroll.

**2. Unit economics:**

\[
RevenueUnit
=1{,}25\times20\%
=\boxed{0{,}25\text{ triệu VND}}.
\]

\[
VCUnit
=0{,}015+0{,}025+0{,}010
=\boxed{0{,}05\text{ triệu}}.
\]

\[
CMUnit
=0{,}25-0{,}05
=\boxed{0{,}20\text{ triệu}}
=\boxed{200.000\text{ VND}}.
\]

**3.** Platform là agent thu phí20%; phần GMV thuộc chủ tài sản không phải doanh thu platform trong contract này. Do đó tính margin từ 250.000 revenue, không phải 1.250.000 GMV.

**4. Total fixed:**
- A/B: **120 triệu**.
- C/D: **120+18=138 triệu**.

**5.** Marketing và voucher là **scenario variable per program-associated completed booking**, không phải per mọi booking trong doanh nghiệp. 300 bookings được gắn chi phí **không chắc là 300 bookings incremental** nếu không có counterfactual; attribution có thể ghi cả khách vốn sẽ mua.

**6.** Allocated base fixed:
- A: \(120/800=\boxed{0{,}15\text{ triệu}}\) =150.000 VND/booking.
- B: \(120/1.000=\boxed{0{,}12\text{ triệu}}\) =120.000 VND/booking.

Tổng tiền base fixed **vẫn 120 triệu**, chỉ phân bổ theo số units khác nhau.

### Đáp án phần B — Cầu nối bốn phương án

**7. Scenario A, 800 bookings:**

\[
Revenue_A=800(0{,}25)=\boxed{200}.
\]

\[
VC_A=800(0{,}05)=\boxed{40}.
\]

\[
CM_A=200-40=\boxed{160}.
\]

\[
Result_A=160-120=\boxed{40}.
\]

Tất cả tổng tiền ở đây là **triệu VND/tháng**.

**8. Scenario B, 1.000 bookings:**

\[
Revenue_B=1.000(0{,}25)=\boxed{250}.
\]

\[
VC_B=1.000(0{,}05)=\boxed{50}.
\]

\[
CM_B=\boxed{200},\qquad
Result_B=200-120=\boxed{80}.
\]

\[
\Delta Result_{B-A}=80-40=\boxed{+40}.
\]

Không cộng fixed thêm vì chưa mở capacity tier.

**9. Scenario C, 1.100 bookings:**

\[
Revenue_C=1.100(0{,}25)=\boxed{275}.
\]

\[
VC_C=1.100(0{,}05)=\boxed{55}.
\]

\[
CM_C=275-55=\boxed{220}.
\]

\[
Result_C=220-120-18=\boxed{82}.
\]

\[
\Delta Result_{C-A}=82-40=\boxed{+42}.
\]

\[
\Delta Result_{C-B}=82-80=\boxed{+2}.
\]

Nếu quên step18 sẽ báo result C=100, cao hơn đúng 18 triệu.

**10. Scenario D:**

\[
Marketing_D=300(0{,}05)=\boxed{15}.
\]

\[
Voucher_D=300(0{,}02)=\boxed{6}.
\]

\[
ProgramCost_D=15+6=\boxed{21}.
\]

\[
Result_D
=220-21-120-18
=\boxed{61\text{ triệu}}.
\]

**11.** Các chênh:

\[
\Delta Result_{D-A}=61-40=\boxed{+21}.
\]

\[
\Delta Result_{D-B}=61-80=\boxed{-19}.
\]

\[
\Delta Result_{D-C}=61-82=\boxed{-21}.
\]

C và D có cùng volume 1.100 và same normal variable+fixed costs, nhưng D có thêm **21 triệu** chi phí marketing/voucher, nên result thấp hơn đúng 21.

**12.** Program-associated booking CM:

\[
CM_{program}
=0{,}25-0{,}05-0{,}05-0{,}02
=\boxed{0{,}13\text{ triệu}}
=\boxed{130.000\text{ VND}}.
\]

Cách 1 tổng CM sau chương trình, trước fixed:

\[
CM_D
=1.100(0{,}20)-21
=\boxed{199}.
\]

Cách 2: 800 regular bookings và 300 program bookings:

\[
CM_D=800(0{,}20)+300(0{,}13)
=160+39
=\boxed{199}.
\]

Hai cách phải khớp.

**13. Average modeled cost/booking:**

| Scenario | Normal VC | Program cost | Fixed total | Tổng cost | Average cost/booking |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 40 | 0 | 120 | **160** | **200.000 VND** |
| **B** | 50 | 0 | 120 | **170** | **170.000 VND** |
| **C** | 55 | 0 | 138 | **193** | **175.455 VND** |
| **D** | 55 | 21 | 138 | **214** | **194.545 VND** |

Ví dụ C: \(193/1.100\) triệu per booking \(\approx175.455\) VND/booking. Những con số này là **cost bình quân phân bổ**, không tự là marginal cost.

**14. Base-tier break-even:**

\[
Q^*=\frac{120}{0{,}20}
=\boxed{600\text{ bookings/tháng}}.
\]

Vì 600 nằm trong \(Q\le1.000\), nghiệm hợp lệ.

**15. Đang ở 1.000, mở step18:**

\[
\Delta Q(0{,}20)\ge18
\quad\Longrightarrow\quad
\boxed{\Delta Q\ge90}.
\]

Tức cần ít nhất **1.090 bookings tổng**, nếu mix và prices/costs giữ nguyên. Ở 1.090, result \(218-138=\boxed{80}\), bằng B.

**16. Ở 1.001 bookings:**

\[
Result(1.001)
=1.001(0{,}20)-120-18
=\boxed{62{,}2\text{ triệu}}.
\]

Thấp hơn B=80 vì **booking thứ 1.001 khiến phải trả trọn step18**: chênh \(62{,}2-80=-17{,}8\) triệu. Nếu có overtime alternative hoặc threshold khác, kết luận thay đổi.

**17. C vs D:** Revenue275, VC55 và fixed138 là như nhau; **chi phí chương trình21 triệu** là khoản chênh chính của D. Nếu marketing có thêm tác động lên refund/quality, phải bổ sung các khoản liên quan đã xác minh. Không trừ fixed138 lần hai khi tính chênh D−C.

**18.** A average full cost = \(160/800=0{,}20\) triệu/booking; nếu lấy \(300\times0{,}20=60\) triệu làm incremental cost A→C sẽ sai vì:
- Biến phí thường tăng \(300(0{,}05)=15\) triệu.
- Step fixed mới tăng **18 triệu**.
- Tổng incremental cost đúng (không program) =**33 triệu**, không phải 60.

Revenue tăng từ200 lên275=+75; \(\Delta Result=75-33=\boxed{42}\) triệu, khớp C−A.

### Đáp án phần C — Diễn giải và quyết định

**19.** Không. Một booking được gán campaign không chứng minh sẽ không xảy ra nếu không marketing. Cần RCT/holdout/geo hoặc nghiên cứu nhân quả với assumptions rõ để ước lượng incremental orders và CM.

**20.** Program CM130.000 thay regular CM200.000:

\[
130.000-200.000=\boxed{-70.000\text{ VND}}.
\]

Chênh này relevant **nếu thật sự chiếm một suất listing mà booking regular có thể mua**. Khi slot dư và không có khách khác, program booking có thể đóng góp +130.000 trước fixed. Không tự cộng opportunity loss vào mọi booking khi thiếu bằng chứng displacement.

**21.** Không. Nếu fixed120 theo hợp đồng vẫn phải trả khi dừng market trong tháng, đó không phải cash saving của quyết định hôm nay. Đối với dài hạn, cần kiểm tra khoản nào tránh được khi chấm dứt hợp đồng/headcount, notice/termination costs và chi phí chung vẫn tồn tại.

**22.** Nếu support25.000 chỉ là **allocated payroll** đã nằm trong base fixed120, phải **loại nó khỏi biến phí \(v\)** để tránh double count, hoặc sửa fixed pool nếu chứng cứ cho thấy đó là cash variable thực. Sau khi sửa cost taxonomy, **tính lại toàn bộ scenarios/break-even**; không chỉ đổi tên cột.

**23.** Cần chờ finality phù hợp, đối chiếu `booking_id`, refund status, coupon cost và payment fee không hoàn lại, tách canceled/partial-refund economics và ghi cost đúng period/as-of. Không tự loại cả payment fee chỉ vì order bị refund.

**24.** Ba ví dụ:
- Q vượt ngưỡng capacity1.000 hoặc quá upper modeled range1.350.
- Variable rate thay đổi vì GMV/take rate/payment tier hoặc fraud mix khác.
- Horizon kéo dài khiến staffing/contract có thể tăng hoặc giảm; hoặc supplier/inventory bị khan hiếm.

**25. Mẫu báo cáo:**

> “Với platform revenue 250.000 VND và biến phí thường 50.000 VND trên mỗi completed booking, unit contribution là **200.000 VND**. Ở 800 bookings, contribution 160 triệu trừ base fixed120 triệu cho result **40 triệu**; tăng lên 1.000 bookings trong cùng tier cho result **80 triệu**. Ở 1.100 bookings, phải mở thêm capacity tier 18 triệu nên result không có chương trình là **82 triệu**, chỉ cao hơn phương án 1.000 hai triệu. Nếu 300 bookings ở cùng volume còn chịu 15 triệu marketing và 6 triệu voucher, result giảm xuống **61 triệu**: cao hơn base800 là 21 triệu nhưng thấp hơn phương án 1.000 là 19 triệu. Vì đây là scenario, chưa thể nói chương trình tạo thêm 300 bookings; cần kiểm tra nguồn cung, tính avoidable của fixed cost và hiệu ứng tăng thêm của chiến dịch trước rollout. Mọi so sánh sử dụng cùng horizon một tháng và phạm vi chi phí được công bố.”

### Kết luận từ bài tập

Cả ba nhận định có thể cùng đúng:
- **“Volume tăng từ 800 lên 1.100 có thể tạo result cao hơn base.”**
- **“Mở capacity để tăng từ 1.000 lên 1.100 chỉ tạo thêm 2 triệu nếu không có program.”**
- **“Cùng 1.100 bookings nhưng marketing+voucher làm result thấp hơn 21 triệu.”**

Điều quyết định không phải gắn nhãn một khoản chi “fixed” hay “variable” một lần rồi dùng mãi, mà là **xác định khoản tiền nào thay đổi khi chuyển từ phương án thực tế đang có sang phương án được đề xuất**.


## 26. Checklist trước khi phân loại chi phí và khuyến nghị

### Quyết định, unit và phạm vi

- [ ] Đã ghi **quyết định cần so sánh** cùng các phương án thực sự khả thi.
- [ ] Có mốc baseline rõ: Q bao nhiêu, kỳ nào, segment/market nào.
- [ ] **Cost object** được chốt: booking, customer, account, listing, team hoặc thị trường.
- [ ] Đã phân biệt completed orders, requests, người mua và GMV.
- [ ] Biết doanh nghiệp ghi **GMV hay chỉ platform fee** theo mô hình principal/agent.
- [ ] Driver của từng cost item được ghi rõ, không suy chỉ từ tên sổ kế toán.
- [ ] Có **time horizon** theo tháng/quý/năm tương ứng quyết định.
- [ ] Có **relevant range**, min/max Q và capacity threshold.
- [ ] Không ngoại suy mô hình tuyến tính ngoài dải đã xác minh.
- [ ] Các alternative được tính với cùng unit, currency, market mix hoặc có điều chỉnh rõ.
- [ ] Có owner của revenue và cost metric contracts.

### Phân loại fixed, variable và các loại khác

- [ ] Tổng biến phí thay theo đúng driver và per-unit rate được kiểm chứng.
- [ ] Tổng fixed được giữ nguyên trong tier, không nhân per-unit allocated fixed như cash tăng thêm.
- [ ] Có tách **step-fixed** khi vượt ca trực, server tier hoặc inventory capacity.
- [ ] Chi phí **mixed** có fixed base và variable component rõ ràng.
- [ ] Thông tin tier discount, fee minima và nonlinear risk đã được xem.
- [ ] Không nhầm **direct/indirect** với **variable/fixed**.
- [ ] Không nhầm **COGS/OPEX** với cash relevance trong quyết định.
- [ ] Không tính lương support cố định một lần trong fixed và lần nữa trong variable rate.
- [ ] Chi phí cloud base và overage được tách theo hợp đồng thật.
- [ ] Variable per customer không tự thành variable per booking.
- [ ] Voucher expense gắn với eligible redemptions, không mọi bookings nếu cap.
- [ ] Media spend gắn đúng driver và quyết định, không giả định per-booking cost có tính nhân quả.
- [ ] Refund/risk expected costs được đối soát để tránh double count.
- [ ] Sunk cost không được dùng làm lý do tiếp tục phương án kém.
- [ ] Có xem **avoidable cost** và termination costs khi dừng hoạt động.
- [ ] Shared/allocated overhead không tự được coi là tiền tiết kiệm khi bỏ một segment.
- [ ] Opportunity cost khi nguồn cung khan hiếm được cân nhắc nhưng không tự bịa con số.
- [ ] Có phân biệt fixed ngắn hạn với khả năng thay đổi dài hạn.

### Tính toán unit economics và profitability

- [ ] Platform revenue tính theo đúng take rate và policy; không coi toàn GMV là revenue.
- [ ] Có cầu nối từ revenue đến biến phí, contribution, fixed và operating result.
- [ ] Giá trị **unit contribution** và mẫu số per-unit được viết rõ.
- [ ] Có báo cả **total contribution** và **contribution margin rate** trên revenue phù hợp.
- [ ] Không dùng average full cost làm incremental cost của booking tiếp theo.
- [ ] Nếu có step, chi phí chỉ cộng **một lần mỗi tier** trong kỳ.
- [ ] Kiểm tra đúng điểm ngưỡng, ví dụ Q=1.200 và Q=1.201.
- [ ] Nghiệm break-even đã được xác minh nằm trong miền cost function.
- [ ] Chênh result giữa các alternative được tính từ \(\Delta Revenue-\Delta RelevantCost\).
- [ ] Tất cả program/coupon costs đã được trừ đúng một lần theo revenue convention.
- [ ] Chi phí cố định trong phạm vi mô hình và overhead ngoài phạm vi được nêu.
- [ ] Không gọi operating contribution trong scope là net accounting profit.
- [ ] Đã thử scenario theo volume, GMV/booking, take rate, risk, support, capacity và program cost.
- [ ] Các con số tiền dùng đơn vị VND/nghìn/triệu đồng nhất, có quy tắc làm tròn.
- [ ] Kịch bản độ nhạy kế toán không bị trình bày như dự báo causal response.

### Dữ liệu và QA

- [ ] Một canonical completed booking ID được đếm một lần.
- [ ] Có finality/refund policy và data-as-of cho revenue/cost.
- [ ] Payment, payout, tickets và coupon events đã aggregate đúng grain trước JOIN.
- [ ] Không có many-to-many fanout làm nhân doanh thu hoặc chi phí.
- [ ] Source cost IDs là duy nhất, có cost center, driver và currency.
- [ ] Invoice period/recognition timing được đối soát với booking period.
- [ ] FX, platform vs partner funded cost và pass-through được xử lý nhất quán.
- [ ] Fixed vendor invoice, payroll và capacity contracts đã được xác minh.
- [ ] Chi phí actual khác giả định scenario được phân biệt.
- [ ] Các tổng nguồn Finance khớp model bridge sau adjustments đã ghi.
- [ ] Missing cost/revenue được đánh dấu chưa xác minh, không tự biến thành zero.
- [ ] Nếu ước lượng regression/high-low, đã kiểm tra outliers, tiers, seasonality và mix.
- [ ] Có versioning cost taxonomy, query và snapshot để người khác tái lập.
- [ ] Dữ liệu hợp đồng/lương/customer được bảo vệ theo quyền truy cập.

### Kết luận và khuyến nghị

- [ ] So sánh phương án với **best feasible alternative**, không chỉ baseline thuận tiện.
- [ ] Có kiểm tra khách và đối tác chịu tác động khi tăng volume.
- [ ] Nếu dự kiến marketing tạo demand, có kiểm chứng **incrementality** thay vì chỉ attribution.
- [ ] Có ghi điều gì đang là **observed**, điều gì **modeled**, điều gì đã có **causal evidence**.
- [ ] Có uncertainty/sensitivity phù hợp, không trình bày estimate giả là kết quả chắc chắn.
- [ ] Có guardrails về cancellation, support, fraud, supplier response và inventory.
- [ ] Không khuyến nghị đóng segment chỉ vì allocated overhead làm result âm.
- [ ] Không khuyến nghị mở tier nếu chưa kiểm tra workload/capacity và khả năng thuê thêm.
- [ ] Có người chịu trách nhiệm cập nhật giả định và thời điểm đánh giá lại.
- [ ] Kết luận nêu rõ đơn vị, kỳ, scope, nguồn số và bước kiểm chứng tiếp theo.

**Ghi nhớ:** Một chi phí không “cố định” hay “biến đổi” mãi mãi. **Chi phí biến đổi** thay theo driver trong relevant range; **chi phí cố định** giữ tổng tiền ổn định trong horizon/tier; **step-fixed** thay đổi ở ngưỡng capacity; **mixed cost** có cả phần cơ bản và phần theo activity. Để ra quyết định, còn phải xác định khoản nào **thực sự khác giữa các phương án**, khoản nào **có thể tránh được**, khoản nào **đã chìm**, và **chi phí cơ hội** của nguồn lực khan hiếm. Trong **DATA_ANALYTICS**, hãy bắt đầu từ câu hỏi kinh doanh và cost contract, dựng revenue–cost bridge có thể đối soát, kiểm tra công suất và sensitivity trước khi khuyến nghị thay đổi giá, ngân sách hay quy mô vận hành.
