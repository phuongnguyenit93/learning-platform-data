# Lập bảng đối soát chênh lệch với số liệu phòng tài chính tại ngày chốt

Ngày chốt tháng, dashboard kinh doanh báo **1.250 triệu VND doanh số** còn báo cáo phòng tài chính báo **1.102 triệu VND doanh thu**. Hai bên đều đã kiểm tra tổng cộng, nhưng vẫn lệch **148 triệu VND**. Có phải dữ liệu phòng tài chính thiếu giao dịch, hệ thống bán hàng ghi trùng, hay khách chưa thanh toán? Câu trả lời không thể có chỉ bằng cách lấy hai tổng trừ nhau: **doanh số theo đơn đặt** và **doanh thu được phép ghi nhận trong kỳ kế toán** có thể là hai chỉ số khác nhau. Ngoài khác biệt hợp lệ về thời điểm, còn có dữ liệu lỗi, đơn chưa đủ điều kiện, hủy/hoàn, nguồn ngoại tuyến và nhật ký ghi nhận đến muộn.

Trong chương **Bán hàng và doanh thu** của module **DATA_ANALYTICS**, bài này hướng dẫn biến một tình huống tranh luận số liệu thành **bảng đối soát có thể kiểm toán**, áp dụng Python/pandas và SQL để khám phá dữ liệu, xác định nguyên nhân và đưa ra khuyến nghị có căn cứ. Quy trình cốt lõi là **khóa định nghĩa cùng thời điểm chốt → chọn grain → chuẩn hóa dấu, tiền tệ, kỳ → lập cầu nối điều chỉnh không chồng lấn → khớp với sổ phụ và sổ cái → điều tra phần dư chưa giải thích → xác nhận với từng chủ dữ liệu → lưu version và sign-off**.

Một ví dụ giả định xuyên suốt sử dụng **hai luồng bán hàng Online và Sales-assisted**. Trong tháng **10/2026**, tổng doanh số theo hệ thống vận hành là **1.250 triệu VND**. Tại ngày chốt **05/11/2026 lúc 18:00, giờ Việt Nam (UTC+07)**, các khoản điều chỉnh hợp lệ có tổng tác động **−148 triệu VND**, đưa về **1.102 triệu VND doanh thu được phòng tài chính ghi nhận cho kỳ tháng 10**. Tất cả số tiền đều **không gồm VAT và phí giao hàng**, đơn vị minh họa **triệu VND**, và đều là **dữ liệu học tập tự tạo**. Không xem số này là số liệu thực của bất kỳ công ty nào.

> **Giới hạn quan trọng:** “doanh số vận hành”, “gross bookings”, “tiền đã thu”, “doanh thu được ghi nhận”, “doanh thu thuần” và “lợi nhuận” **không tự là cùng một chỉ số**. Bài sử dụng chính sách ghi nhận được giả định rõ cho fixture; khi triển khai thật phải xác nhận với kế toán về nghĩa vụ thực hiện, hóa đơn, VAT, credit notes, điều chỉnh sau khóa sổ và chuẩn mực hiện hành. Không tự đưa một đơn chưa thu tiền ra khỏi doanh thu chỉ vì “chưa thanh toán”: **bán chịu đã hoàn thành nghĩa vụ có thể vẫn được ghi nhận doanh thu**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt doanh số theo **đơn đặt**, doanh số sau ưu đãi, đơn đã hoàn tất, doanh thu tài chính, dòng tiền thu được và công nợ phải thu.
2. Chốt đúng **kỳ tháng 10, ngày chốt 05/11, múi giờ, thời điểm dữ liệu có mặt, đơn vị tiền tệ và phiên bản báo cáo**.
3. Nêu đúng **grain** của bảng đơn, dòng hàng, thanh toán, hoàn tiền, hóa đơn, sổ phụ doanh thu và bút toán sổ cái.
4. Xây dựng bảng cầu nối **từ 1.250 xuống 1.102 triệu VND** có từng loại chênh lệch, dấu cộng/trừ và nguồn chứng từ.
5. Phân biệt **sai khác định nghĩa hợp lệ** với **sai dữ liệu cần sửa**, và tránh gán toàn bộ chênh lệch là thất thoát.
6. Xử lý nhóm **chưa đủ điều kiện ghi nhận**, hủy, refund/credit note, hoãn ghi nhận, doanh thu từ đơn kỳ trước, hóa đơn ngoại tuyến và dữ liệu trùng.
7. Ngăn **double counting** giữa cancellation và refund, giữa booking đã tồn tại và hóa đơn bổ sung, giữa một đơn và nhiều thanh toán.
8. Dùng **signed adjustment ledger** để bảo toàn đẳng thức **số đầu + điều chỉnh = số đối chiếu**.
9. Tính **phần dư đối soát (*unexplained residual*)** và quy tắc quản lý khi số tài chính chưa khớp dự kiến.
10. Hiểu sự khác biệt giữa **`order_placed_at`, `fulfilled_at`, `accounting_period` và `posted_at`**.
11. Lập **bảng đối soát theo luồng bán** mà không giả định sổ cái có sẵn dimension phân bổ marketing.
12. Dùng **pandas** tạo dữ liệu giả định, tổng hợp nhóm nguyên nhân, đối soát tổng/kênh và tạo snapshot as-of.
13. Dùng **SQL** tổng hợp độc lập các bảng trước JOIN, giữ phiên bản sổ cái và xuất bảng residual.
14. Thiết kế checklist QA, audit trail, owner, SLA, materiality threshold và phê duyệt báo cáo.
15. Giải thích giới hạn suy luận kinh doanh: tăng doanh số dashboard chưa chắc là tăng **doanh thu được ghi nhận**, lợi nhuận hoặc tiền thu.
16. Viết một báo cáo ngắn cho quản lý với **số đã giải thích, số chưa giải thích, hành động và mức độ chắc chắn**.

## 2. Vì sao hai bộ phận có thể đúng nhưng số không bằng nhau?

**Phòng kinh doanh** thường muốn theo dõi đơn đặt, giá trị đặt hàng và tốc độ chốt giao dịch. **Phòng tài chính** thường cần doanh thu **theo nghĩa vụ đã thực hiện và kỳ ghi nhận**, khoản giảm được phép, bút toán đã hạch toán cùng chính sách đối soát.

| Chỉ số | Grain thường gặp | Câu hỏi trả lời | Giới hạn |
| --- | --- | --- | --- |
| **Gross order value** | Đơn / dòng hàng | Giá trị hàng được đặt trước khấu trừ. | Gồm đơn có thể chưa hoàn thành hoặc bị hủy. |
| **Net bookings** | Đơn đã trừ chiết khấu | Giá trị đơn đã đặt sau ưu đãi áp dụng. | **Không đồng nghĩa** được ghi nhận doanh thu ngay. |
| **Paid orders** | Đơn/capture thanh toán | Đã có khoản thanh toán thành công? | Thu tiền không luôn bằng doanh thu kỳ này. |
| **Fulfilled sales** | Phần hàng/dịch vụ đã cung cấp | Nghĩa vụ đã hoàn tất đến đâu? | Cần policy ghi nhận, có thể chỉ một phần của đơn. |
| **Recognized revenue** | Thành phần doanh thu / journal line | Giá trị được ghi nhận vào kỳ kế toán nào? | Có thể từ đơn đặt kỳ trước; cũng có khoản tháng này phải hoãn. |
| **Cash receipts** | Payment / giao dịch ngân hàng | Thực thu lúc nào? | Thu trước, công nợ và hoàn tiền làm lệch doanh thu. |
| **Net revenue after credits** | Sổ doanh thu và credit note | Doanh thu được giữ lại sau điều chỉnh hợp lệ? | Cần xác định ngày hiệu lực, kỳ và chống trùng. |
| **Contribution / profit** | Doanh thu trừ các chi phí liên quan | Còn đóng góp kinh tế bao nhiêu? | Không thể suy chỉ từ tổng sales. |

Ví dụ, một đơn **100 triệu VND** ký tháng 10 và thu tiền tháng 10 nhưng dịch vụ thực hiện tháng 11: trong **bookings tháng 10** có thể có 100 triệu; doanh thu kế toán tháng 10 có thể **chưa có 100 triệu**. Ngược lại, dịch vụ được thực hiện tháng 10 trên một hợp đồng ký tháng 09 có thể **tạo doanh thu tháng 10** dù không nằm trong bookings mới tháng 10.

## 3. Trước khi kéo dữ liệu phải khóa câu hỏi

Một câu hỏi đủ cụ thể:

> “Đối với **kỳ kế toán tháng 10/2026**, ở **snapshot chốt 05/11/2026 18:00 UTC+07**, vì sao **doanh số đơn đặt sau ưu đãi** theo hệ thống vận hành khác **doanh thu thuần đã hạch toán trong kỳ** theo phòng tài chính, khi tất cả số tiền đã quy về **VND chưa VAT và chưa phí giao hàng**? Mỗi khoản chênh có chứng từ gì, có trùng không và còn bao nhiêu chưa giải thích?”

Đây là câu hỏi **đối soát định nghĩa và dữ liệu**, không phải ngay lập tức là câu hỏi “doanh số giảm vì lý do thị trường nào” hay “bộ phận nào sai”.

### 3.1. Các chiều cần điền vào data contract

| Thuộc tính | Quy ước fixture |
| --- | --- |
| **Kỳ vận hành** | **[2026-10-01 00:00+07, 2026-11-01 00:00+07)** cho `order_placed_at`. |
| **Kỳ tài chính** | `accounting_period = 2026-10`, doanh thu phù hợp chính sách ghi nhận của fixture. |
| **Ngày chốt** | `as_of = 2026-11-05T18:00:00+07:00` (tức 11:00 UTC). |
| **Điều kiện xuất hiện** | Chỉ dùng bản ghi có `posted_at < as_of`; bản ghi đúng tại cutoff thuộc snapshot tiếp theo. |
| **Doanh số vận hành** | `booked_merchandise_value_after_approved_discounts`, chưa VAT/shipping, gồm những trạng thái sẽ được điều chỉnh. |
| **Doanh thu tài chính** | `recognized_net_revenue`, chưa VAT/shipping, theo kỳ tài chính và bút toán hợp lệ đến cutoff. |
| **Đơn vị** | **Triệu VND** trong bảng học tập; mã dùng **VND nguyên đồng** để tránh sai số tiền. |
| **Dimension giải thích** | `sale_route = Online` hoặc `Sales-assisted`, từ mapping order/invoice đã khóa; không phải mặc nhiên là attribution kênh quảng cáo. |
| **Status** | Phân loại tại cutoff, có lịch sử trạng thái và chứng từ. |
| **Nguồn** | Bản chụp hệ thống đơn + reconciliation ledger + sổ phụ tài chính/GL đã xác thực. |
| **Phiên bản** | `recon_policy_v1`, `finance_close_v1`, báo cáo được lưu lịch sử. |

Nếu một nguồn dùng UTC, nguồn kia lưu giờ Việt Nam, cần đổi múi giờ **trước khi phân kỳ**. Sử dụng `BETWEEN` cả hai đầu dễ đếm hai lần bản ghi đúng 00:00 ngày đầu tháng sau; nên dùng **khoảng nửa mở**.

## 4. Ba đồng hồ và hai kiểu báo cáo theo kỳ

~~~text
Ngày đặt đơn              Ngày thực hiện        Ngày bản ghi có mặt
order_placed_at           fulfilled_at          posted_at
      │                        │                     │
      ├──→ October bookings   ├──→ October revenue  ├──→ close as-of
      │                        │                     │
      └── CÓ THỂ khác kỳ nhau ┘                     │
                                                   ▼
                               Snapshot 05/11 18:00 UTC+07
~~~

Ngoài ba mốc này còn có `accounting_period` và `accounting_recognized_at`, được xác định theo **chính sách kế toán**, không tự bằng `fulfilled_at` trong mọi trường hợp.

### 4.1. Order-cohort view

Trả lời: **những đơn được đặt trong tháng 10 hiện có giá trị thuần bao nhiêu, sau các điều chỉnh được biết tới ngày chốt?**

- Bao gồm đơn đặt tháng 10; có thể cập nhật sau tháng 10 khi refund/return đến muộn.
- Doanh số theo cohort **không tự bằng doanh thu được ghi nhận kỳ 10**.
- Có ích cho tăng trưởng đơn, hoàn trả theo cohort, AOV theo tháng đặt.

### 4.2. Finance-period view

Trả lời: **trong kỳ kế toán tháng 10, doanh thu nào được ghi nhận hợp lệ?**

- Có thể gồm dịch vụ của **đơn đặt tháng 09** nhưng thực hiện tháng 10.
- Có thể **loại/hoãn** phần đơn tháng 10 mà nghĩa vụ chưa hoàn thành.
- Có các credit notes, điều chỉnh và bút toán theo chính sách ký duyệt.

**Bảng đối soát nối hai view**, không ép tất cả bút toán của kỳ tài chính phải mang `order_placed_at` trong tháng đang xem.

## 5. Bộ số liệu chính: hai luồng bán hàng

Tất cả tiền dưới đây tính bằng **triệu VND**, chưa VAT/shipping và **đã trừ chiết khấu thương mại ở nguồn vận hành**:

| Luồng | Doanh số vận hành theo đơn đặt tháng 10 | Doanh thu được finance ghi nhận kỳ tháng 10 tại close |
| --- | ---: | ---: |
| **Online** | **800** | **672** |
| **Sales-assisted** | **450** | **430** |
| **Tổng** | **1.250** | **1.102** |

Chênh tổng:

\[
\mathrm{Gap}_{\mathrm{ops-finance}}
=1250-1102
=\boxed{148\text{ triệu VND}}.
\]

Chênh theo luồng:

\[
\mathrm{Online}:800-672=\boxed{128},\qquad
\mathrm{Sales\!-\!assisted}:450-430=\boxed{20}.
\]

**Đừng bắt đầu bằng cách phân bổ toàn bộ 148 vào “thiếu doanh thu”**. Cần xem phần nào là khác basis hợp lệ, phần nào thuộc khoản điều chỉnh và phần nào thực sự là sự cố dữ liệu.

## 6. Quy ước dấu cho bảng cầu nối

Đặt:

\[
\begin{aligned}
O_c &= \text{doanh số vận hành tại nguồn của luồng }c,\\
a_{jc} &= \text{điều chỉnh có dấu thuộc loại }j\text{ và luồng }c,\\
\widehat{F}_c &= O_c + \sum_j a_{jc},\\
F_c &= \text{doanh thu tài chính thực tế tại close},\\
\mathrm{Residual}_c &= F_c-\widehat{F}_c.
\end{aligned}
\]

**Dấu âm** nghĩa là khoản cần trừ khỏi số vận hành để chuyển sang đúng basis tài chính; **dấu dương** nghĩa là phải cộng phần thuộc doanh thu kỳ tài chính nhưng chưa ở nguồn vận hành.

Không nên dùng `ABS(finance - ops)` cho từng dòng trước khi cộng: làm vậy sẽ mất dấu và không đối soát được.

Trong sổ cái, doanh thu thường có **normal credit balance**. Hệ thống có thể lưu debit và credit với dấu khác nhau. Cần chuẩn hóa `recognized_revenue_vnd` về **một quy ước tăng doanh thu là số dương, giảm là số âm** trước khi so với vận hành, không cộng thẳng debit/credit như cùng một dấu.

## 7. Bảng đối soát chính: từ 1.250 về 1.102

Các khoản điều chỉnh trong ví dụ **đã qua đối soát cấp giao dịch và không chồng lấn cùng tác động kinh tế**. Mỗi khoản âm trừ giá trị có trong nguồn vận hành; mỗi khoản dương cộng giá trị đủ điều kiện của finance nhưng **chưa ở nguồn vận hành tháng 10**.

| Khoản điều chỉnh từ ops sang finance | Online | Sales-assisted | Tổng |
| --- | ---: | ---: | ---: |
| **Doanh số theo hệ thống vận hành** | **800** | **450** | **1.250** |
| Trừ đơn chưa capture/chưa đủ điều kiện trong fixture | **−70** | **−20** | **−90** |
| Trừ đơn đã hủy, chưa đủ điều kiện doanh thu | **−25** | **−10** | **−35** |
| Trừ refund/credit note của phần không bị hủy | **−15** | **−10** | **−25** |
| Trừ phần nghĩa vụ còn phải hoãn ghi nhận | **−40** | **−80** | **−120** |
| Cộng doanh thu kỳ này từ đơn/hợp đồng kỳ trước | **+35** | **+60** | **+95** |
| Cộng hóa đơn ngoại tuyến đủ điều kiện, chưa trong ops | **0** | **+45** | **+45** |
| Trừ các sự kiện doanh số bị ghi trùng ở nguồn ops | **−13** | **−5** | **−18** |
| **Doanh thu ước tính sau cầu nối** | **672** | **430** | **1.102** |
| **Doanh thu tài chính tại close** | **672** | **430** | **1.102** |
| **Phần dư chưa giải thích (finance − bridge)** | **0** | **0** | **0** |

Đẳng thức tổng:

\[
\boxed{
1250-90-35-25-120+95+45-18
=1102.
}
\]

Theo luồng:

\[
\begin{aligned}
\mathrm{Online}:&
\ 800-70-25-15-40+35+0-13=\boxed{672},\\
\mathrm{Sales\!-\!assisted}:&
\ 450-20-10-10-80+60+45-5=\boxed{430}.
\end{aligned}
\]

### 7.1. Điều gì đã được “giải thích”?

Tổng các khoản giảm:

\[
90+35+25+120+18=\boxed{288\text{ triệu}}.
\]

Tổng các khoản cộng:

\[
95+45=\boxed{140\text{ triệu}}.
\]

Tác động ròng:

\[
-288+140=\boxed{-148\text{ triệu}}.
\]

Số 148 **được đối soát về mặt tính toán** nếu các khoản có chứng từ, độc nhất và phù hợp policy. **Residual 0 không tự chứng minh mọi giao dịch đã được ghi đúng**: hai lỗi bù trừ trái dấu cũng có thể tạo tổng bằng nhau. Cần kiểm tra cấp đơn, chứng từ và từng bucket.

## 8. Bucket 1: 90 triệu đơn chưa đủ điều kiện

Trong fixture, **90 triệu VND** là giá trị những đơn được tạo trong hệ thống bán hàng nhưng tại thời điểm chốt **chưa có capture thanh toán hợp lệ, chưa được thực hiện và theo chính sách giả định chưa đủ điều kiện ghi nhận doanh thu**:

- Online: **70 triệu**.
- Sales-assisted: **20 triệu**.

**Không diễn giải thành quy tắc “mọi công nợ chưa thu đều không có doanh thu”.** Một giao dịch bán chịu đã giao hàng/cung cấp dịch vụ và thỏa điều kiện ghi nhận có thể được ghi **doanh thu và khoản phải thu**, dù khách chưa chuyển tiền.

Để phân loại đúng, cần xem:

1. `order_status_at_close`.
2. Payment authorization, capture, failed/pending state.
3. `fulfilled_at`, sự chuyển giao quyền kiểm soát hoặc tiến độ thực hiện.
4. Điều khoản hợp đồng, điều kiện nghiệm thu.
5. Mapping chứng từ và journal line hoặc deferred liability.

Nếu chỉ có `paid_at IS NULL`, **không đủ** để quyết định trừ doanh thu.

## 9. Bucket 2: 35 triệu đơn bị hủy

**35 triệu** là những khoản đã có trong số vận hành nhưng **bị hủy hoặc đảo trước khi được giữ lại như doanh thu theo chính sách**, đã xác nhận trong snapshot close:

- Online **−25 triệu**.
- Sales-assisted **−10 triệu**.

Một đơn có thể có:

~~~text
Order created  →  Payment reserved  →  Order canceled
                                          │
                                          ├─ cancel/revenue reversal
                                          └─ cash refund/payment release
~~~

Nếu **revenue reversal** đã trừ giá trị đơn hủy khỏi doanh thu, **cash refund** chỉ là chuyển tiền hoàn lại của cùng khoản này. Không trừ thêm ở bucket refund chỉ vì có sự kiện `refund_paid` khác ID.

### 9.1. Một ví dụ chống đếm đôi

Đơn có giá trị sau chiết khấu **5 triệu VND**, được ghi vào bookings, sau đó hủy toàn bộ. Ledger có reversal doanh thu **−5 triệu** và payment gateway có cash refund **5 triệu**. Cầu nối doanh thu nên có:

\[
5-5=\boxed{0\text{ triệu doanh thu thuần}},
\]

không phải:

\[
5-5-5=-5.
\]

`order_id`, `order_line_id`, `reversal_reference_id` hoặc `economic_impact_key` giúp xác định **một tác động kinh tế** dù có nhiều bản ghi vận hành.

## 10. Bucket 3: 25 triệu hoàn/credit note hợp lệ

Trong fixture:

- Online **−15 triệu**.
- Sales-assisted **−10 triệu**.

Đây là khoản giảm doanh thu của **các giao dịch đã nằm trong số vận hành và không nằm trong bucket hủy**. Ví dụ có thể gồm **hoàn tiền một phần sau giao hàng** hoặc **credit note hợp lệ**. Chỉ đưa vào nếu chính sách finance xác định làm giảm doanh thu **của kỳ tháng 10 tại close**.

Đừng gắn nhãn `refund` cho mọi khoản chuyển tiền ra. Có thể có:

- Tiền ký quỹ được hoàn, không phải revenue reversal.
- Phí chargeback tách khỏi doanh thu hàng hóa.
- Hoàn một phần VAT/phí giao hàng, không cùng revenue basis.
- Customer credit dùng cho đơn tương lai.
- Tiền trả khách do đơn bị hủy đã được trừ trong bucket 2.

**Bài toán cần đối soát theo thành phần kinh tế**, không chỉ theo amount khớp nhau.

## 11. Bucket 4: hoãn ghi nhận 120 triệu

Các đơn tháng 10 có thể đã thanh toán hoặc được xác nhận nhưng **nghĩa vụ cung cấp hàng/dịch vụ chưa hoàn thành trong tháng 10**. Theo giả định fixture, finance **chưa ghi nhận doanh thu của kỳ 10** cho phần đó:

- Online **−40 triệu**.
- Sales-assisted **−80 triệu**.
- Tổng **−120 triệu**.

Khoản này khác bucket “payment chưa đủ điều kiện” bởi nghĩa vụ chưa hoàn thành mặc dù các đơn có thể đã đủ điều kiện thương mại và tiền đã thu.

### 11.1. Hoãn doanh thu không đồng nghĩa mất doanh thu

Một hợp đồng dịch vụ **120 triệu** khách đặt tháng 10, hoàn tất trong tháng 11 có thể có:

- Bookings tháng 10: **+120 triệu**.
- Recognized revenue tháng 10: **0**, nếu chưa hoàn thành điều kiện ghi nhận.
- Recognized revenue tháng 11: có thể **+120 triệu** khi điều kiện được đáp ứng.

Không ghi “mất 120 triệu doanh thu” khi chỉ **lệch kỳ ghi nhận**. Nếu dịch vụ cung cấp từng phần, phải phân bổ theo nghĩa vụ thực hiện thay vì đảo toàn bộ máy móc.

## 12. Bucket 5: +95 triệu từ đơn/hợp đồng kỳ trước

Finance ghi nhận trong kỳ tháng 10 phần hàng/dịch vụ **được thực hiện tháng 10** nhưng **đơn đặt/hợp đồng thuộc kỳ trước**:

- Online **+35 triệu**.
- Sales-assisted **+60 triệu**.
- Tổng **+95 triệu**.

Vì nguồn vận hành đang lọc **`order_placed_at` tháng 10**, các khoản này **không có trong số 1.250 triệu**. Đưa chúng vào cầu nối không phải “tạo thêm doanh thu” mà là **chuyển từ order-cohort basis sang finance-period basis**.

### 12.1. Kiểm tra không trùng với một nguồn khác

Khoản +95 cần có `source_order_id`, `fulfillment_event_id`, `revenue_schedule_id` và journal mapping; không được cộng nếu hợp đồng đó đã được ghi trong một bảng doanh thu tháng 10 khác hoặc bị duplicate qua nhiều lịch trình.

Trường hợp một hợp đồng có **nhiều performance obligations** cần xét phần nào đã được ghi nhận, không lấy toàn bộ face value của hợp đồng làm một khoản cộng.

## 13. Bucket 6: +45 triệu hóa đơn ngoại tuyến

Fixture giả định có **45 triệu doanh thu sales-assisted** đã giao hàng/dịch vụ đủ điều kiện và có hóa đơn/bút toán tài chính tháng 10, nhưng **chưa được hệ thống bán hàng trực tuyến trích xuất vào snapshot ops**.

Khoản cộng phải được chứng minh là:

1. Có giao dịch thật và chứng từ, không phải đơn test.
2. Đúng kỳ finance và đã qua điều kiện ghi nhận.
3. Chưa nằm trong 1.250 triệu vận hành hoặc +95 triệu kỳ trước.
4. Thuộc mapping Sales-assisted đã được phê duyệt.
5. Không bị cộng hai lần do invoice split hoặc nhiều dòng hóa đơn.

Nếu nguồn ops có bản ghi ngoại tuyến nhưng thiếu `order_id`, không được bịa ID bằng tên khách để “làm số khớp”. Cần bảng `external_invoice_reference` có kiểm soát và xác nhận quyền sử dụng dữ liệu.

## 14. Bucket 7: −18 triệu bị ghi trùng vận hành

Analytics có thể nhận cùng sự kiện `order_completed` từ **client và server**, hoặc retry làm hai dòng event cùng chỉ một khoản giá trị đơn. Fixture có:

- Online **−13 triệu**.
- Sales-assisted **−5 triệu**.
- Tổng **−18 triệu**.

Đây thường là **vấn đề chất lượng dữ liệu nguồn ops**, khác với **sai khác thời điểm ghi nhận doanh thu**.

### 14.1. Phân biệt duplicate với nhiều giao dịch thật

Một order có:

- Hai `purchase_event_id` khác nhau nhưng cùng `economic_component_id`, cùng khoản thanh toán → **có nguy cơ trùng**.
- Hai order lines khác nhau, mỗi dòng có hàng được giao → **không trùng** chỉ vì cùng `order_id`.
- Hai payment attempts, một capture thành công → không đếm thành hai đơn paid.
- Hai captures thành công thuộc **hai giao dịch thật** → không tự xóa vì cùng khách.

Cần dedup theo **business key và economic impact**, không chỉ theo `customer_id`, amount và ngày.

## 15. Vì sao bảng đã khớp tổng vẫn chưa chắc đúng?

Một bảng bridge có thể có **residual = 0** nhưng:

- Hai khoản trùng đã bị ghi một âm và một dương, che nhau.
- Khoản +95 và −120 mang **sai accounting period** nhưng bù chéo.
- VAT bị gộp ở một kênh và tách ở kênh kia.
- Khoản refund được trừ **hai lần** nhưng một khoản missing invoice được cộng dư.
- Dữ liệu luồng Online/Sales-assisted không có đường dẫn từ journal line, do người lập báo cáo tự phân bổ để khớp.
- Nguồn đã bị sửa **sau cutoff** nhưng vẫn được dùng để tái tạo báo cáo cũ.

Vì vậy một bảng đối soát tin cậy cần **hai tầng**: (1) tổng cộng khớp, (2) từng khoản có chứng từ và hợp đồng ngữ nghĩa đúng.

### 15.1. Thứ tự kiểm tra

1. **Cross-foot:** tổng các luồng bằng tổng toàn công ty.
2. **Vertical bridge:** doanh số nguồn cộng điều chỉnh bằng finance.
3. **Evidence:** mỗi adjustment có ID và tài liệu hỗ trợ.
4. **Temporal:** đúng accounting period và `posted_at` trước cutoff.
5. **Uniqueness:** một tác động kinh tế được cộng/trừ một lần.
6. **Sign-off:** finance và owner hệ thống vận hành xác nhận định nghĩa.

## 16. Phần dư chưa giải thích: tuyệt đối không nhét vào “khác”

Đặt:

\[
\boxed{
\mathrm{Residual}
=F-\left(O+\sum_j a_j\right).
}
\]

Ở fixture chính:

\[
1102-(1250-90-35-25-120+95+45-18)
=\boxed{0}.
\]

Đây là **kết quả hoàn chỉnh của fixture**, sau khi đã kiểm chứng toàn bộ tám bước nguồn/điều chỉnh.

### 16.1. Tình huống độc lập: finance chỉ báo 1.099 triệu

Giả sử **ở một tình huống khác**, bảng bridge như cũ vẫn dự đoán **1.102 triệu**, nhưng GL được xác nhận chỉ **1.099 triệu**. Phần dư:

\[
\mathrm{Residual}
=1099-1102
=\boxed{-3\text{ triệu VND}}.
\]

Nghĩa là **finance thấp hơn bridge 3 triệu**, chưa biết nguyên nhân. Không tự sửa bucket “khác” **−3** để bảng đẹp. Cần mở một `recon_case_id`, kiểm tra journal missing/duplicate, VAT, policy, cutoff, reversal và cấp tài khoản. **Đây là tình huống riêng, không thay số finance 1.102 của fixture chính**.

### 16.2. Ngưỡng trọng yếu (*materiality*)

Một tổ chức có thể đặt threshold như **max(1 triệu VND, 0,1% finance revenue)** để yêu cầu escalation, nhưng đây chỉ là ví dụ **chính sách**, không phải nguyên tắc kế toán chung. Với finance 1.102 triệu:

\[
0{,}1\%\times1102=1{,}102\text{ triệu},
\]

ngưỡng ví dụ là **1,102 triệu**; residual 3 triệu sẽ vượt ngưỡng. **Dù residual nhỏ hơn threshold vẫn không được bỏ qua gian lận, sai phạm pháp lý hay lỗi hệ thống có tính hệ thống**.

## 17. Bảng đối soát chuẩn phải có những cột nào?

| Nhóm cột | Trường đề xuất | Tác dụng |
| --- | --- | --- |
| **Phạm vi** | `entity_id`, `currency`, `accounting_period`, `sale_route` | Không gộp nhiều công ty hoặc tiền tệ không đổi. |
| **Nguồn** | `source_system`, `source_snapshot_id`, `raw_record_id` | Truy nguyên số ops và finance. |
| **Khóa kinh tế** | `order_id`, `order_line_id`, `invoice_line_id`, `economic_impact_key` | Ghép đúng khoản, chống trùng. |
| **Điều chỉnh** | `recon_item_id`, `reason_code`, `signed_amount_vnd` | Có dấu rõ và phân loại không chồng lấn. |
| **Thời gian** | `order_placed_at`, `fulfilled_at`, `effective_at`, `posted_at` | Phân biệt cohort, kỳ ghi nhận, trạng thái dữ liệu. |
| **Kế toán** | `journal_id`, `journal_line_id`, `gl_account`, `accounting_period`, `debit_vnd`, `credit_vnd` | Đối chiếu tới chứng từ sổ phụ/sổ cái. |
| **Trạng thái** | `business_status_at_close`, `quality_status`, `evidence_status` | Tách verified, pending và rejected. |
| **Quản trị** | `owner`, `approved_by`, `policy_version`, `as_of`, `report_version` | Trách nhiệm và audit trail. |

Nên lưu `raw_record_id` để quay về nguồn, nhưng không bắt người xem dashboard tự truy cập dữ liệu cá nhân nhạy cảm. Chi tiết khách hàng được phân quyền; báo cáo phổ thông chỉ hiển thị aggregate.

## 18. Không JOIN các grain khác nhau trước khi kiểm tra

Một hệ thống có thể có:

~~~text
sales_orders          1 row / order_id
    │
    ├── sales_order_lines         n rows / order_id
    ├── payment_attempts          m rows / order_id
    ├── refunds                   k rows / order_line_id
    └── fulfillment_events        q rows / order_line_id

finance_journal_lines  n rows / journal_id
    │
    └── subledger_order_mapping   0..many / order_line_id
~~~

Nếu một đơn có **3 dòng hàng**, **2 payment attempts** và **2 refund entries**, JOIN thẳng các bảng có thể tạo **3×2×2=12 dòng** trước khi `SUM`. Revenue, payment và refund có nguy cơ bị nhân số.

Quy trình chuẩn:

1. Chuẩn hóa và dedup **mỗi nguồn theo grain hợp lệ**.
2. Aggregate đến đúng **economic component / order_line / invoice_line**.
3. Kiểm tra business key unique sau mỗi bước.
4. JOIN theo khóa và **cardinality được mong đợi**.
5. Khi đối soát cuối, tổng hợp theo **cùng `accounting_period`, currency và route**, rồi so ledger.

**Cảnh báo:** finance GL có thể chỉ có `gl_account` và `cost_center`, **không có `sale_route`**. Không tự dùng tỷ lệ 800:450 để chia tài chính nếu chưa có bảng mapping có chứng cứ; khi không map được, nên đối soát **tổng toàn doanh nghiệp** trước và ghi phần theo luồng là **unallocated**.

## 19. Thời điểm ghi nhận, cutoff và các snapshot

Ví dụ trong fixture:

- **02/11 08:00 UTC+07**: chỉ có số ops gốc **1.250 triệu**, chưa nạp các adjustment trong ledger.
- **04/11 12:00 UTC+07**: đã biết các khoản **hủy −35**, **payment chưa đủ điều kiện −90**, **duplicate −18**, **refund/credit note −25**, tổng **−168**, còn **1.082 triệu** ở bridge tạm thời.
- **05/11 18:00 UTC+07**: nhận tiếp điều chỉnh **hoãn −120**, **đơn kỳ trước +95**, **hóa đơn ngoại tuyến +45**, nên bridge cuối **1.102 triệu**, khớp GL.

| Snapshot as-of | Base ops | Signed adjustments đã biết | Bridge as-of | Tình trạng |
| --- | ---: | ---: | ---: | --- |
| **02/11 08:00** | 1.250 | **0** | **1.250** | Preliminary, chưa đối soát. |
| **04/11 12:00** | 1.250 | **−168** | **1.082** | Đang đối soát. |
| **05/11 18:00** | 1.250 | **−148** | **1.102** | Close theo fixture. |

**1.082 triệu ở snapshot trung gian không phải finance recognized revenue đã chốt.** Đó chỉ là số bridge chưa nhận đủ các điều chỉnh hợp lệ.

### 19.1. Không cập nhật kỳ cũ im lặng

Nếu một bút toán liên quan tháng 10 được phát hiện **sau khóa sổ**, có thể được ghi ở kỳ sau hoặc phải restatement, tùy chính sách đã phê duyệt. Không tự chèn vào báo cáo `finance_close_v1` của ngày 05/11 và tuyên bố đã là dữ liệu biết từ trước. Hãy ghi:

- `original_close_as_of`.
- `restated_at` và `restatement_reason`.
- `affected_accounting_period`.
- `approved_by`.
- Chênh trước/sau và ảnh hưởng tới KPI.

### 19.2. Late-arriving data khác điều chỉnh kế toán

Một file bị nạp trễ nhưng thực tế đã hạch toán trước cutoff là **data ingestion issue**; một bút toán mới sau cutoff là **accounting adjustment**. Chúng có thể liên quan cùng giao dịch nhưng cách sửa báo cáo lịch sử khác nhau.

## 20. Những loại chênh lệch thường gặp ngoài fixture

| Nguyên nhân | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **Chiết khấu chồng lấn** | Ops trừ coupon header nhiều lần hoặc finance ghi net một lần. | Recon dòng hàng với coupon allocation và invoice. |
| **VAT / taxes** | Một bên bao gồm 10% VAT, bên kia không. | Chuẩn hóa basis trước, không gán vào “doanh thu tăng”. |
| **Shipping / handling** | Phí vận chuyển bị cộng vào gross sales ở một nguồn. | Tách merchant revenue và thu hộ/pass-through theo policy. |
| **Currency / FX** | Đơn nhiều tiền tệ, tỷ giá khác ngày hoặc làm tròn khác. | Chốt conversion rate và ngày, đối soát foreign amount trước. |
| **Credit notes / bad debt** | Khoản nợ không thu hoặc credit note sau bán. | Phân biệt **tổn thất tín dụng** với revenue reversal theo kế toán. |
| **Gift card / advance payment** | Thu tiền trước nhưng chưa giao hàng. | Xem nghĩa vụ hợp đồng, deferred revenue. |
| **Subscription / deferred service** | Booking cả năm nhưng doanh thu chia theo kỳ. | Recognition schedule riêng với đơn đặt. |
| **Refund duplication** | Hai hệ thống phát cùng một khoản đảo doanh thu. | Dedupe theo economic impact, không theo amount đơn lẻ. |
| **Rounding** | Lệch vài đồng khi phân bổ voucher hoặc VAT. | Integer minor units, deterministic remainder. |
| **Migration / mapping** | SKU, route, cost center đổi sau kỳ. | Giữ mapping version có hiệu lực tại thời điểm. |
| **Chargeback fee** | Phí và khoản hoàn bị trừ như nhau vào revenue. | Tách phí vận hành khỏi doanh thu nếu revenue basis không gồm. |
| **Manual finance journal** | Có bút toán tổng hợp không ghép trực tiếp order. | Theo dõi journal ID, owner, lý do, chứng từ và hạn chế mapping. |

### 20.1. Một ví dụ VAT độc lập

Nếu hóa đơn giả định có **110 triệu VND gồm VAT 10%**, và toàn bộ phần hàng hóa chịu cùng mức thuế theo giả định:

\[
\mathrm{NetBeforeVAT}=110/1{,}10=\boxed{100\text{ triệu VND}},
\]

\[
\mathrm{VAT}=\boxed{10\text{ triệu VND}}.
\]

Không cộng **110 triệu** từ hóa đơn vào **100 triệu doanh thu không VAT** của ledger. **Ví dụ VAT này độc lập, không cộng 100 hoặc 110 vào fixture 1.250/1.102**; thuế suất thật phụ thuộc hàng hóa, thời điểm và luật áp dụng.

## 21. Quy trình phân tích từ câu hỏi kinh doanh tới khuyến nghị

Một quy trình khả dụng trong DATA_ANALYTICS:

1. **Đặt câu hỏi:** đối soát *tháng nào*, *metric nào* và *đúng snapshot nào*?
2. **Định nghĩa:** xây data contract thống nhất cho ops và finance.
3. **Đọc cấu trúc:** grain, business keys, trạng thái, `accounting_period`, `posted_at`.
4. **Kiểm tra cơ sở:** currency, VAT, discounts, shipping, revenue sign.
5. **Tạo bộ dữ liệu as-of:** chỉ dùng records được biết trước cutoff; status tại cutoff.
6. **Chia bucket nguyên nhân:** điều chỉnh có dấu, không chồng lấn, có evidence.
7. **Lập bridge:** theo tổng và chiều phân bổ hợp lệ.
8. **Tính residual:** không che phần chưa giải thích.
9. **Đánh giá rủi ro:** materiality, repeated issues, data quality, compliance.
10. **Phối hợp owner:** finance sign-off, sales ops, payment, engineering, product.
11. **Xuất báo cáo versioned:** snapshot, policy, data sources, số liệu/giới hạn.
12. **Theo dõi hậu chốt:** restatement, reconciliation aging và cải thiện pipeline.

**Không cần bắt hai nguồn có cùng tổng ngay từ đầu.** Mục tiêu là chứng minh **vì sao chúng khác**, đâu là lỗi cần sửa và đâu là chênh lệch kinh doanh/kế toán có chủ đích.

## 22. Python: dựng số liệu vận hành và GL theo đúng luồng

Đoạn mã sau dùng pandas và NumPy, tạo fixture **hoàn toàn trong bộ nhớ**. Khi người học thực hành, chạy các khối Python **theo thứ tự trong cùng một notebook**. Số tiền lưu bằng **integer VND**, còn bảng minh họa dùng triệu VND.

~~~python
import numpy as np
import pandas as pd

M = 1_000_000  # 1 triệu VND
AS_OF = pd.Timestamp("2026-11-05T18:00:00+07:00")
BASE_AS_OF = pd.Timestamp("2026-11-02T08:00:00+07:00")

base = pd.DataFrame({
    "sale_route": ["Online", "Sales-assisted"],
    "booked_vnd": [800 * M, 450 * M],
}).set_index("sale_route")

finance = pd.DataFrame({
    "sale_route": ["Online", "Sales-assisted"],
    "recognized_vnd": [672 * M, 430 * M],
}).set_index("sale_route")

assert base.index.is_unique
assert finance.index.is_unique
assert int(base["booked_vnd"].sum()) == 1_250 * M
assert int(finance["recognized_vnd"].sum()) == 1_102 * M
assert int(base.loc["Online", "booked_vnd"]) == 800 * M
assert int(finance.loc["Sales-assisted", "recognized_vnd"]) == 430 * M
~~~

Trong dữ liệu thật, finance recognized amount thường cần tổng từ **sổ phụ và journal lines**, không phải một dòng tổng kênh được tạo thủ công. Fixture dùng hai dòng để tập trung vào **phương pháp đối soát**.

## 23. Python: signed adjustment ledger với chứng từ và posted_at

Mỗi dòng trong fixture là một **khoản tổng hợp theo loại/luồng đã được chứng minh không chồng lấn**. Production nên có **một dòng trên economic component/correction**, với `economic_impact_key`, `journal_line_id`, `source_order_id` và đủ chứng từ. Dòng Online không có hóa đơn ngoại tuyến không được thêm vào ledger.

~~~python
rows = [
    # recon_id, route, reason, signed_million_vnd, posted_at
    ("R01", "Online", "cancellation", -25,
     "2026-11-02T09:00:00+07:00"),
    ("R02", "Sales-assisted", "cancellation", -10,
     "2026-11-02T09:00:00+07:00"),
    ("R03", "Online", "payment_not_eligible", -70,
     "2026-11-03T10:00:00+07:00"),
    ("R04", "Sales-assisted", "payment_not_eligible", -20,
     "2026-11-03T10:00:00+07:00"),
    ("R05", "Online", "duplicate_ops", -13,
     "2026-11-03T11:00:00+07:00"),
    ("R06", "Sales-assisted", "duplicate_ops", -5,
     "2026-11-03T11:00:00+07:00"),
    ("R07", "Online", "refund_credit_note", -15,
     "2026-11-04T11:00:00+07:00"),
    ("R08", "Sales-assisted", "refund_credit_note", -10,
     "2026-11-04T11:00:00+07:00"),
    ("R09", "Online", "unfulfilled_deferral", -40,
     "2026-11-04T14:00:00+07:00"),
    ("R10", "Sales-assisted", "unfulfilled_deferral", -80,
     "2026-11-04T14:00:00+07:00"),
    ("R11", "Online", "prior_period_fulfilled", +35,
     "2026-11-05T11:00:00+07:00"),
    ("R12", "Sales-assisted", "prior_period_fulfilled", +60,
     "2026-11-05T11:00:00+07:00"),
    ("R13", "Sales-assisted", "offline_invoice", +45,
     "2026-11-05T14:00:00+07:00"),
]

adjustments = pd.DataFrame(
    rows,
    columns=["recon_id", "sale_route", "reason",
             "signed_million_vnd", "posted_at"],
)
adjustments["signed_vnd"] = adjustments["signed_million_vnd"] * M
adjustments["posted_at"] = pd.to_datetime(
    adjustments["posted_at"], utc=True
)
adjustments["accounting_period"] = "2026-10"
adjustments["evidence_status"] = "VERIFIED"
adjustments["recon_policy_version"] = "recon_policy_v1"

assert len(adjustments) == 13
assert adjustments["recon_id"].is_unique
assert adjustments["sale_route"].isin(base.index).all()
assert (adjustments["posted_at"] < AS_OF).all()
assert adjustments["evidence_status"].eq("VERIFIED").all()
assert int(adjustments["signed_vnd"].sum()) == -148 * M
~~~

Vì `posted_at` là **thời điểm ledger giải thích được nạp và xác thực**, không nhất thiết bằng ngày đặt đơn/ghi nhận kế toán, nó được dùng để tái hiện **snapshot as-of**. Không coi ngày nạp adjustment là **accounting period** của khoản doanh thu.

## 24. Python: dựng bảng cầu nối và tính residual

~~~python
by_route = (
    adjustments.groupby("sale_route")["signed_vnd"]
               .sum()
               .reindex(base.index, fill_value=0)
)
recon = base.join(finance, how="outer")
recon["signed_adjustments_vnd"] = by_route
recon["bridge_revenue_vnd"] = (
    recon["booked_vnd"] + recon["signed_adjustments_vnd"]
)
recon["residual_vnd"] = (
    recon["recognized_vnd"] - recon["bridge_revenue_vnd"]
)

assert int(recon.loc["Online", "signed_adjustments_vnd"]) == -128 * M
assert int(
    recon.loc["Sales-assisted", "signed_adjustments_vnd"]
) == -20 * M
assert int(recon.loc["Online", "bridge_revenue_vnd"]) == 672 * M
assert int(recon.loc["Sales-assisted", "bridge_revenue_vnd"]) == 430 * M
assert int(recon["bridge_revenue_vnd"].sum()) == 1_102 * M
assert (recon["residual_vnd"] == 0).all()

print(recon)
~~~

**Không** thay `finance` bằng `recon["bridge_revenue_vnd"]` rồi thông báo hai nguồn khớp. Dữ liệu finance phải được lấy **độc lập**; nếu dựng finance từ chính bridge, kiểm tra residual 0 trở thành một đẳng thức vòng tròn, không còn là đối soát.

### 24.1. Cầu nối theo lý do

~~~python
by_reason = (
    adjustments.pivot_table(
        index="reason",
        columns="sale_route",
        values="signed_vnd",
        aggfunc="sum",
        fill_value=0,
    )
    .reindex(columns=base.index, fill_value=0)
)
by_reason["Total"] = by_reason.sum(axis=1)

expected_reasons = {
    "payment_not_eligible": -90 * M,
    "cancellation": -35 * M,
    "refund_credit_note": -25 * M,
    "unfulfilled_deferral": -120 * M,
    "prior_period_fulfilled": +95 * M,
    "offline_invoice": +45 * M,
    "duplicate_ops": -18 * M,
}
assert by_reason["Total"].to_dict() == expected_reasons
assert int(by_reason["Total"].sum()) == -148 * M
assert int(by_reason["Online"].sum()) == -128 * M
assert int(by_reason["Sales-assisted"].sum()) == -20 * M
print(by_reason)
~~~

Trong workflow thật, các buckets cần có **quan hệ bất giao (disjoint economic impacts)** được kiểm chứng; việc `pivot_table` cộng đúng số tiền **không chứng minh** hai nguồn hủy/refund không trùng tác động.

## 25. Python: tái hiện các snapshot trước ngày chốt

~~~python
snapshot_times = [
    "2026-11-02T08:00:00+07:00",
    "2026-11-04T12:00:00+07:00",
    "2026-11-05T18:00:00+07:00",
]

def bridged_total_as_of(timestamp: str) -> dict:
    cutoff = pd.Timestamp(timestamp)
    known = adjustments.loc[adjustments["posted_at"] < cutoff]
    delta_vnd = int(known["signed_vnd"].sum())
    return {
        "as_of": timestamp,
        "base_vnd": int(base["booked_vnd"].sum()),
        "known_adjustments_vnd": delta_vnd,
        "bridge_vnd": int(base["booked_vnd"].sum()) + delta_vnd,
        "known_rows": len(known),
    }

vintages = pd.DataFrame(
    [bridged_total_as_of(t) for t in snapshot_times]
)
np.testing.assert_array_equal(
    vintages["bridge_vnd"].to_numpy(),
    [1_250 * M, 1_082 * M, 1_102 * M],
)
np.testing.assert_array_equal(
    vintages["known_adjustments_vnd"].to_numpy(),
    [0, -168 * M, -148 * M],
)
np.testing.assert_array_equal(
    vintages["known_rows"].to_numpy(),
    [0, 8, 13],
)
print(vintages)
~~~

**Số 1.082 ở snapshot giữa là số bridge tạm thời**, chưa có nghĩa phòng tài chính đã chốt doanh thu 1.082. Không đối chiếu nó với finance close 1.102 mà bỏ nhãn ngày chốt.

## 26. Python: kịch bản phần dư chưa giải thích và trọng yếu

~~~python
bridge_final_vnd = int(recon["bridge_revenue_vnd"].sum())
assert bridge_final_vnd == 1_102 * M

# TÌNH HUỐNG ĐỘC LẬP, KHÔNG SỬA FIXTURE CHÍNH.
hypothetical_finance_vnd = 1_099 * M
hypothetical_residual_vnd = (
    hypothetical_finance_vnd - bridge_final_vnd
)
threshold_vnd = max(
    1 * M,
    int(round(0.001 * (1_102 * M))),
)

assert hypothetical_residual_vnd == -3 * M
assert threshold_vnd == 1_102_000
assert abs(hypothetical_residual_vnd) > threshold_vnd
print({
    "hypothetical_residual_vnd": hypothetical_residual_vnd,
    "illustrative_threshold_vnd": threshold_vnd,
    "action": "OPEN_RECON_CASE",
})
~~~

Nếu threshold được định nghĩa trong chính sách theo phần trăm một cơ sở khác, phải tính theo cơ sở đó. **Ngưỡng báo động không hợp thức hóa việc bỏ qua lỗi phát hiện có chủ đích, giao dịch nhạy cảm hoặc vi phạm quy định.**

## 27. SQL: xây bảng đối soát ba nguồn mà không nhân dòng

Ví dụ gần cú pháp PostgreSQL, với ba bảng **đã chuẩn hóa và có khóa hợp lệ**:

- `ops_booking_components`: `component_id` là một bản ghi thành phần doanh số có thể chứa duplicate events ở source nhưng đã được đánh dấu/có chỉnh trong reconciliation ledger; `order_placed_at`, `posted_at`, `sale_route`, `booked_vnd`, `currency`.
- `reconciliation_items`: một dòng/correction có dấu đã qua kiểm chứng, `recon_item_id`, `economic_impact_key`, `signed_vnd`, `sale_route`, `accounting_period`, `posted_at`, `evidence_status`.
- `finance_revenue_subledger`: một dòng/journal revenue component có `journal_line_id`, `accounting_period`, `posted_at`, `sale_route` từ mapping có chứng từ và `normalized_revenue_vnd` (+ credit doanh thu, − debit đảo theo convention).

Lưu ý: trong production, **sổ cái có thể không có `sale_route`**. Khi đó phải nối journal line tới invoice/order mapping đã kiểm tra **không nhân bản**, hoặc chỉ đối soát tổng ở cấp entity/account trước.

~~~sql
-- PostgreSQL minh họa: period October 2026, close 05 Nov 18:00 +07.
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-11-02 08:00:00+07' AS base_as_of,
        TIMESTAMPTZ '2026-11-05 18:00:00+07' AS as_of
),
ops AS (
    SELECT
        o.sale_route,
        SUM(o.booked_vnd) AS ops_vnd
    FROM ops_booking_components o
    CROSS JOIN params p
    WHERE o.order_placed_at >= p.start_at
      AND o.order_placed_at < p.end_at
      AND o.posted_at < p.base_as_of
      AND o.currency = 'VND'
    GROUP BY o.sale_route
),
bridge_items AS (
    SELECT
        a.sale_route,
        SUM(a.signed_vnd) AS adjustment_vnd
    FROM reconciliation_items a
    CROSS JOIN params p
    WHERE a.accounting_period = DATE '2026-10-01'
      AND a.posted_at < p.as_of
      AND a.evidence_status = 'VERIFIED'
      AND a.recon_policy_version = 'recon_policy_v1'
      AND a.currency = 'VND'
    GROUP BY a.sale_route
),
finance AS (
    SELECT
        f.sale_route,
        SUM(f.normalized_revenue_vnd) AS finance_vnd
    FROM finance_revenue_subledger f
    CROSS JOIN params p
    WHERE f.accounting_period = DATE '2026-10-01'
      AND f.posted_at < p.as_of
      AND f.quality_status = 'PASS'
      AND f.currency = 'VND'
    GROUP BY f.sale_route
),
routes AS (
    SELECT sale_route FROM ops
    UNION
    SELECT sale_route FROM bridge_items
    UNION
    SELECT sale_route FROM finance
)
SELECT
    r.sale_route,
    COALESCE(o.ops_vnd, 0) AS ops_vnd,
    COALESCE(a.adjustment_vnd, 0) AS adjustment_vnd,
    COALESCE(o.ops_vnd, 0)
      + COALESCE(a.adjustment_vnd, 0) AS bridge_vnd,
    COALESCE(f.finance_vnd, 0) AS finance_vnd,
    COALESCE(f.finance_vnd, 0)
      - COALESCE(o.ops_vnd, 0)
      - COALESCE(a.adjustment_vnd, 0) AS residual_vnd
FROM routes r
LEFT JOIN ops o USING (sale_route)
LEFT JOIN bridge_items a USING (sale_route)
LEFT JOIN finance f USING (sale_route)
ORDER BY r.sale_route;
~~~

**Quan trọng:** `COALESCE(..., 0)` chỉ an toàn khi có **kiểm tra nguồn đầy đủ** và hợp đồng xác nhận “không có bản ghi = không có giá trị”. Nếu pipeline finance bị ngắt, không có dòng **không có nghĩa finance revenue = 0**; phải gắn **QUALITY_HOLD**. `routes` lấy hợp ba nguồn để không bỏ lỡ route chỉ có trên finance hoặc adjustments.

### 27.1. Đừng dùng số tổng của bridge để sinh “finance”

Không tạo `finance` CTE bằng `ops + bridge_items`: như vậy residual luôn 0 do cách viết. Phải lấy finance **từ sổ phụ/GL độc lập**, có quyền phê duyệt và cutoff.

## 28. SQL: kiểm tra nguyên nhân, trùng và sai kỳ

### 28.1. Đối soát theo reason

~~~sql
SELECT
    sale_route,
    reason_code,
    COUNT(*) AS recon_rows,
    SUM(signed_vnd) AS signed_total_vnd
FROM reconciliation_items
WHERE accounting_period = DATE '2026-10-01'
  AND posted_at <
      TIMESTAMPTZ '2026-11-05 18:00:00+07'
  AND evidence_status = 'VERIFIED'
GROUP BY sale_route, reason_code
ORDER BY sale_route, reason_code;
~~~

### 28.2. Một correction ID có nhiều bản ghi

~~~sql
SELECT
    recon_item_id,
    COUNT(*) AS row_count,
    COUNT(DISTINCT signed_vnd) AS distinct_amount_count
FROM reconciliation_items
WHERE accounting_period = DATE '2026-10-01'
GROUP BY recon_item_id
HAVING COUNT(*) > 1;
~~~

Trùng `recon_item_id` là cảnh báo. Nhưng **hai ID khác nhau** vẫn có thể là cùng một `economic_impact_key` (ví dụ cancellation và cash refund) → cần thêm đối chiếu **theo impact key và loại tác động**. Một impact key có thể có nhiều dòng hợp lệ **nếu** contract quy định phân bổ line/currency; không mù quáng xóa mọi `COUNT>1` nếu không xem business semantics.

### 28.3. Bút toán bị nạp sau cutoff

~~~sql
SELECT
    accounting_period,
    journal_line_id,
    posted_at,
    normalized_revenue_vnd
FROM finance_revenue_subledger
WHERE accounting_period = DATE '2026-10-01'
  AND posted_at >=
      TIMESTAMPTZ '2026-11-05 18:00:00+07'
ORDER BY posted_at, journal_line_id;
~~~

Câu lệnh này phát hiện **bản ghi thuộc kỳ kế toán tháng 10 xuất hiện sau close**, để lập danh sách cần review/restatement theo chính sách. **Không tự kết luận phải sửa sổ đã khóa**; kỳ kế toán, phê duyệt và materiality do phòng tài chính quyết định.

## 29. Đối soát về nguồn chứng từ: “match” không chỉ là số bằng nhau

Một mục đối soát lý tưởng phải truy nguyên được:

~~~text
sales_order_line / fulfillment
      │
      ├── payment_capture / receipt
      ├── invoice_line / credit_note_line
      └── revenue_schedule
               │
               ▼
          subledger_entry
               │
               ▼
      finance_journal_line  →  GL account / period
               │
               ▼
     recognized revenue as-of close
~~~

**Một đơn nhiều hóa đơn** hoặc **một hóa đơn nhiều dòng** đòi hỏi bảng mapping có weight rõ. Kiểm tra:

- Tổng net amount của invoice components khớp các order components liên quan, sau discount/refund theo policy.
- Journal debits/credits đối ứng với subledger và GL account kỳ chính xác.
- Có trường `mapping_status = MATCHED / UNMATCHED / AMBIGUOUS`.
- Không chấp nhận auto-match chỉ vì **amount bằng nhau**: hai giao dịch khác có thể cùng giá.
- Các bút toán manual không có order key cần **owner, chứng từ, phê duyệt** và báo trong bucket riêng.

### 29.1. Không ép dimension thiếu

Ví dụ `finance_revenue_subledger` có doanh thu **1.102 triệu**, nhưng chỉ **1.000 triệu** có thể nối đáng tin về route Online/Sales-assisted; còn **102 triệu** không có mapping. Khi đó chỉ **tổng 1.102** là đáng tin ở cấp công ty, phân tách theo route cần báo **mapped 1.000, unallocated 102**, không áp cơ học tỷ trọng của ops để biến thành **672/430**. **Tình huống này độc lập**, không thay giả định fixture chính đã có mapping route đầy đủ.

## 30. QA và quy trình sign-off tại ngày chốt

| Kiểm tra | Tiêu chí PASS | Rủi ro nếu sai |
| --- | --- | --- |
| **Period & cutoff** | Kỳ 10/2026, UTC+07, `posted_at < as_of`, snapshot version rõ. | Dùng dữ liệu tương lai hoặc thiếu ngày cuối kỳ. |
| **Doanh số basis** | Sau ưu đãi hợp lệ, chưa VAT/shipping. | Chênh giả do gross/net. |
| **Finance basis** | Revenue accounts/net credits theo policy, debit/credit chuẩn dấu. | So với cash/AR hoặc sign đảo. |
| **Grain** | `order_line_id`, `payment_capture_id`, `invoice_line_id`, `journal_line_id` không bị nhân bản. | Trùng doanh thu. |
| **Bridge semantics** | Mỗi bucket có policy, bằng chứng và phần kinh tế không chồng lấn. | Hai điều chỉnh trừ cùng giao dịch. |
| **Finance độc lập** | Lấy từ sổ phụ/GL, không sinh bằng bridge. | Residual bằng 0 giả. |
| **Order state as-of** | Đúng trạng thái được biết tại close. | Dùng refund/cancel của tương lai. |
| **Deferred/prior revenue** | Có schedule, obligation, mapping đúng kỳ. | Dịch sai doanh thu qua kỳ. |
| **Refund/credit note** | Tác động revenue giảm một lần; phí và cash tách rõ. | Double counting. |
| **Currency/tax/FX** | Một currency basis, VAT/shipping/fees theo contract. | Cộng tiền không cùng đơn vị. |
| **Cross-foot** | Tổng route = total; source + signed bridge = finance. | Thiếu route hoặc sai phép cộng. |
| **Residual** | 0 hoặc giải thích/escallation theo threshold. | Lấp lỗi bằng “other”. |
| **Evidence & ownership** | ID chứng từ, source, owner, trạng thái verified. | Không thể kiểm toán. |
| **Close approval** | Finance reviewer và data owner sign-off, version bị khóa. | Báo cáo không có trách nhiệm pháp lý/vận hành. |
| **Post-close** | Có quy trình restatement và báo delta kỳ cũ. | Lịch sử bị sửa âm thầm. |
| **Access** | Chỉ công bố mức tổng hợp cần thiết, quản lý PII. | Lộ dữ liệu giao dịch. |

### 30.1. Trách nhiệm giữa các bộ phận

| Bucket | Owner chính đề xuất | Chứng từ/kiểm tra |
| --- | --- | --- |
| Payment không đủ điều kiện | Payment/Finance ops | Gateway capture, fulfillment, hợp đồng. |
| Cancellation | Sales ops / Order management | Order history, cancel approval, reversal. |
| Refund/credit note | Billing/Finance | Credit note, refund ledger, impact key. |
| Deferred revenue | Revenue accounting | Delivery evidence, recognition schedule. |
| Prior-period fulfilled | Revenue accounting + fulfillment | Schedule kỳ trước, current completion. |
| Offline invoice | Sales ops + invoicing | Invoice ID, invoice-to-order mapping. |
| Duplicate ops | Data engineering / tracking | Event key, retry/source logs. |
| Residual unknown | Data analytics + finance reviewer | Recon case và checklist điều tra. |

**Sign-off tốt** không chỉ là “đã gửi email đồng ý”, mà nên lưu `approved_by`, `approved_at`, `policy_version`, dữ liệu nguồn/snapshot và hash/version báo cáo.

## 31. Những sai lầm thường gặp

1. **Gọi bookings và recognized revenue là một chỉ số**, rồi gắn mọi chênh là lỗi.
2. **Dùng hai ngày chốt khác nhau** cho ops và finance mà không gắn nhãn.
3. **So kỳ đơn đặt với kỳ kế toán** nhưng bỏ bridge deferrals và prior-period recognition.
4. **Gọi mọi đơn chưa thu tiền là không có doanh thu**, bỏ trường hợp bán chịu hợp lệ.
5. **Gọi mọi khoản tiền nhận trước là doanh thu đã ghi nhận**, dù nghĩa vụ chưa thực hiện.
6. **Trừ cancellation và cash refund cùng khoản doanh thu hai lần**.
7. **Trừ refund full amount khi chỉ hoàn một phần**.
8. **Cộng +45 hóa đơn ngoại tuyến nhưng hóa đơn đã có trong ops**, tạo double counting.
9. **Cộng hợp đồng kỳ trước toàn bộ** mà không biết phần nào hoàn thành trong tháng.
10. **Không chuẩn hóa dấu debit/credit**, biến doanh thu âm thành dương.
11. **Cộng VAT, phí ship và hàng hóa** như cùng doanh thu trước thuế.
12. **Cộng nhiều tiền tệ**, không kiểm tra FX và minor units.
13. **JOIN 3 order lines × 2 payment attempts × 2 refund events**, làm nhân giá trị.
14. **Xóa mọi bản ghi cùng order ID**, mất nhiều dòng/hóa đơn hợp lệ.
15. **Chỉ khớp tổng mà không khớp item**, để lỗi âm/dương bù nhau.
16. **Dùng finance dựng từ bridge**, khiến residual 0 một cách vô nghĩa.
17. **Dùng status hiện tại để dựng lại report lịch sử**, gây look-ahead.
18. **Đổi kỳ ghi nhận kế toán bằng cách backdate bút toán sau khóa sổ** mà không được phép.
19. **Đẩy 3 triệu chưa giải thích vào “other”**, thay vì mở case.
20. **Phân bổ GL không có route bằng tỷ lệ ops tùy ý**, khiến bảng kênh khớp giả.
21. **Không có version restatement**, làm báo cáo tháng trước bị sửa không dấu vết.
22. **Coi tăng bookings đồng nghĩa tăng lợi nhuận/incrementality**, bỏ chi phí, refund và counterfactual.

## 32. Bài tập vận dụng

**Bài 1–16** sử dụng **fixture chính 1.250/1.102 triệu VND**. **Bài 17–20** là tình huống độc lập/thiết kế, không cộng số giả định mới vào fixture. Tất cả amounts ở bảng chính là **triệu VND, chưa VAT/shipping**, và cutoff **05/11/2026 18:00 UTC+07**.

1. Vì sao không thể lấy 1.250 trừ 1.102 rồi ngay lập tức kết luận dữ liệu tài chính bị thiếu 148?
2. Trong fixture, thời gian kỳ vận hành, kỳ tài chính và cutoff as-of là gì? `posted_at` dùng vào việc gì?
3. Tính chênh tổng và chênh theo hai luồng Online/Sales-assisted trước cầu nối.
4. Liệt kê bảy loại signed adjustments và tổng tiền của từng loại.
5. Tính tổng các khoản điều chỉnh âm, tổng các khoản dương và hiệu ứng ròng.
6. Tính doanh thu Online sau bridge từ 800 cùng các khoản liên quan.
7. Tính doanh thu Sales-assisted sau bridge từ 450 cùng các khoản liên quan.
8. Tính bridge total và residual so với finance actual 1.102.
9. Trình bày bằng ví dụ vì sao **90 triệu đơn chưa đủ điều kiện** không chứng minh mọi công nợ chưa thu phải trừ doanh thu.
10. Giải thích khác biệt giữa **−120 triệu deferral** và **+95 triệu prior-period fulfilled**.
11. Vì sao không được cộng khoản +45 hóa đơn ngoại tuyến nếu đã có trong ops? Cần những bằng chứng gì?
12. Vì sao cash refund của đơn đã có cancellation revenue reversal không phải giảm doanh thu lần hai?
13. Tính bridge theo các snapshot **02/11 08:00**, **04/11 12:00** và **05/11 18:00**.
14. Nếu chênh lệch có dấu đúng nhưng `economic_impact_key` bị trùng, residual 0 có chứng minh dữ liệu đúng không? Vì sao?
15. Tại sao GL không có `sale_route` không được tự phân bổ theo tỷ trọng bookings? Có thể báo ở mức nào?
16. Viết đẳng thức residual, nêu hướng dấu khi finance thấp hơn bridge và liên hệ phép đối soát 1.102.
17. **Tình huống độc lập:** bridge vẫn ra 1.102, finance báo **1.099**. Residual là bao nhiêu, hành động gì?
18. **Tình huống độc lập:** hóa đơn **110 triệu VND gồm VAT 10%** trên hàng hóa giả định chịu cùng thuế suất. Doanh thu chưa VAT và VAT là bao nhiêu?
19. Thiết kế ít nhất **sáu kiểm tra QA** cho quy trình đối soát chốt kỳ, gồm cutoff, double count, grain, period, currency và finance independence.
20. Viết báo cáo 5–7 câu cho quản lý với số gốc, các nhóm điều chỉnh chính, số finance, residual, các giới hạn và trách nhiệm follow-up.

### Tự đối chiếu

1. **Ops và finance đo khác basis và có thể khác kỳ.** 148 là gap cần giải thích, không mặc nhiên là thất thu hay lỗi của finance.
2. Vận hành theo `order_placed_at` **[01/10 00:00+07, 01/11 00:00+07)**, finance theo **accounting_period 2026-10**, close **05/11 18:00+07**. `posted_at < as_of` quyết định bản ghi **đã có mặt** ở snapshot.
3. Tổng \(1250-1102=\boxed{148}\). Online \(800-672=\boxed{128}\); Sales-assisted \(450-430=\boxed{20}\), đơn vị triệu VND.
4. **Đơn payment chưa đủ điều kiện −90**, **hủy −35**, **refund/credit note −25**, **deferral −120**, **prior-period fulfilled +95**, **offline invoice +45**, **duplicate ops −18**.
5. Điều chỉnh âm \(−90−35−25−120−18=\boxed{−288}\). Dương \(+95+45=\boxed{+140}\). Ròng \(\boxed{−148}\).
6. Online \(800−70−25−15−40+35+0−13=\boxed{672}\).
7. Sales-assisted \(450−20−10−10−80+60+45−5=\boxed{430}\).
8. Bridge \(1250−90−35−25−120+95+45−18=\boxed{1102}\). Finance \(\boxed{1102}\); residual \(1102−1102=\boxed{0}\).
9. **−90** gồm các đơn giả định **chưa đủ điều kiện doanh thu** (chưa capture và chưa thực hiện), không phải mọi receivable. Bán chịu đã hoàn thành nghĩa vụ có thể ghi doanh thu và phải thu.
10. **−120** là phần booking tháng 10 **chưa thực hiện, hoãn ghi nhận tháng 10**; **+95** là phần của **đơn/hợp đồng kỳ trước được thực hiện và ghi nhận trong tháng 10**. Đây là cầu nối giữa hai period bases, không nhất thiết là lost sales.
11. Cộng lại sẽ **đếm hai lần cùng tác động kinh tế**. Cần invoice ID/line, ngày thực hiện, journal mapping, accounting period, bằng chứng invoice chưa nằm trong ops/bridge khác, sale_route được phê duyệt.
12. Cash refund thực hiện **nghĩa vụ trả tiền** của khoản doanh thu đã đảo khi hủy; không tự tạo revenue reversal mới. Dùng `economic_impact_key` và source references để ngăn double count.
13. **02/11 08:00: 1.250** (không có adjustments). **04/11 12:00: 1.082** (−168). **05/11 18:00: 1.102** (−148). Các snapshot đầu chưa chốt.
14. **Không.** Trùng impact key có thể gây bù sai hoặc sai revenue classification dù tổng khớp; phải so transaction-level, reason code và journal evidence.
15. GL route không có chứng từ thì phân bổ theo ops có thể bóp méo revenue của các route. Nên đối soát **tổng entity/account** đáng tin, báo phần **unallocated** và nâng cấp invoice-to-order mapping.
16. \(\mathrm{Residual}=F-(O+\sum a_j)\); âm nghĩa **finance nhỏ hơn bridge**. Fixture \(1102−1102=\boxed{0}\).
17. \(1099−1102=\boxed{−3\text{ triệu VND}}\). Mở case điều tra journal, sign, timing, VAT, missing/duplicate, owner và materiality; không tự thêm “other −3” vào fixture chính.
18. \(110/1,10=\boxed{100}\) triệu chưa VAT, VAT \(\boxed{10}\) triệu. Đây là ví dụ độc lập; không cộng vào fixture.
19. Ví dụ: **(a)** cùng accounting period và nửa mở/UTC+07; **(b)** `posted_at<as_of` + snapshot/version; **(c)** unique order/line/invoice/journal IDs; **(d)** refund/cancellation không cùng impact; **(e)** FX/currency/VAT/shipping basis thống nhất; **(f)** finance độc lập với bridge; **(g)** line→invoice→subledger cross-foot; **(h)** mapping route có chứng từ; **(i)** residual escalation; **(j)** finance sign-off và khóa close.
20. Ví dụ: “Tại kỳ tháng 10/2026 và cutoff **05/11/2026 18:00 giờ Việt Nam**, hệ thống vận hành ghi **1.250 triệu VND** giá trị đơn sau ưu đãi, còn phòng tài chính ghi **1.102 triệu VND** doanh thu hợp lệ. Khoản điều chỉnh giảm gồm đơn chưa đủ điều kiện **−90**, hủy **−35**, refund/credit note **−25**, hoãn ghi nhận **−120** và duplicate ops **−18 triệu**, tổng **−288 triệu**. Khoản điều chỉnh cộng gồm doanh thu từ kỳ trước được thực hiện tháng 10 **+95** và hóa đơn ngoại tuyến đủ điều kiện **+45 triệu**, tổng **+140 triệu**. Cầu nối ra **1.102 triệu**, khớp finance và có **residual 0** theo fixture. Các khoản timing/recognition là chênh lệch basis hợp lệ, còn duplicate ops cần sửa nguồn; phải tiếp tục xác minh chứng từ từng bucket, không chỉ tổng. Đề nghị finance và sales ops xác nhận policy/sign-off, data engineering sửa ghi trùng, đồng thời lưu snapshot/as-of và audit trail cho mọi restatement.”

## Ghi nhớ

**Bảng đối soát tại ngày chốt không nhằm “ép hai dashboard bằng nhau”, mà phải giải thích được từng khác biệt theo kỳ, grain, chính sách và chứng từ.** Hãy bắt đầu từ **doanh số vận hành**, cộng **signed adjustments** không chồng lấn để chuyển tới **doanh thu được finance ghi nhận**, rồi tính **residual = finance − bridge**. Trong fixture, **1.250 −90 −35 −25 −120 +95 +45 −18 = 1.102 triệu VND**, khớp finance, residual **0**; nhưng **residual 0 chưa chứng minh chất lượng ở cấp giao dịch**. Phân biệt **đơn chưa đủ điều kiện** với công nợ bán chịu, **hủy** với cash refund, **booking tháng hiện tại** với doanh thu từ đơn kỳ trước, **dữ liệu nạp muộn** với điều chỉnh kỳ kế toán, và **doanh thu** với tiền thu hay lợi nhuận. Luôn cố định **cutoff, accounting period, currency, source snapshot, owner, reason code, evidence và policy version**, không che phần dư chưa giải thích hoặc sửa sổ đã chốt một cách im lặng.
