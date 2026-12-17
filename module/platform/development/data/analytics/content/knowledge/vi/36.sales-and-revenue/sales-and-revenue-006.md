# Phân bổ giảm giá toàn đơn và xử lý chênh lệch làm tròn

Giả sử một đơn thuê thiết bị gồm ba dòng hàng có giá trị trước giảm lần lượt **120.000**, **80.000** và **50.000 VND**. Khách được áp mã giảm **20.001 VND trên toàn đơn**. Nếu chia giảm giá theo tỷ trọng từng dòng rồi làm tròn độc lập, có thể xảy ra tình trạng tổng giảm giá dòng **không khớp 20.001 VND**. Nếu dồn số lẻ cho dòng cuối mà không có quy tắc, số tiền ghi nhận theo sản phẩm, hoàn trả một phần và báo cáo lợi nhuận đều có thể sai hoặc không tái lập được.

Vấn đề không chỉ là “chia đều vài đồng”. Một hệ thống bán hàng/cho thuê phải trả lời đồng thời: **dòng nào được hưởng giảm giá**, tính tỷ trọng trên **giá nào**, làm tròn theo **đơn vị tiền tệ nào**, xử lý **chênh lệch sau làm tròn** ra sao, và **đối soát đơn–dòng–đơn vị hàng–hoàn tiền** như thế nào. Nếu bảng tính cho ra số tổng đúng nhưng không giải thích được từng khoản phân bổ, báo cáo doanh thu theo SKU và quy trình hoàn tiền vẫn có thể thiếu tin cậy.

Bài **“Phân bổ giảm giá toàn đơn và xử lý chênh lệch làm tròn”** thuộc chương **Bán hàng và doanh thu**, học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, sau đó đưa ra khuyến nghị có căn cứ. Bài này tập trung vào một kỹ thuật nền tảng cho **doanh thu giao dịch chính xác**: phân bổ giảm giá cấp đơn theo tỷ trọng hợp lệ, xử lý phần lẻ bằng quy tắc **largest remainder (phần dư lớn nhất)**, kiểm định bất biến số học và chuẩn bị dữ liệu đáng tin để phân tích hiệu quả khuyến mãi.

**Mọi ID đơn hàng, mặt hàng, tỷ lệ thuế giả định, số tiền và tình huống trong bài đều được tạo để học; không phải số liệu hoặc chính sách thương mại thực tế của Rental App.** Ví dụ chính gồm **7 đơn, 19 dòng**, tổng giá trị gốc **1.277.000 VND**, tổng giảm giá cấp đơn **116.003 VND** và tổng còn lại theo phạm vi khoản mục ví dụ **1.160.997 VND**. Bài dùng **số nguyên VND** cho tính toán thanh toán; cách làm cần điều chỉnh theo currency minor unit, loại thuế và hợp đồng của từng hệ thống.

**Nguyên tắc:** phân bổ giảm giá là **quy tắc phân chia số tiền đã được chấp nhận của đơn**, không tạo doanh thu/giảm giá mới. Bất biến phải giữ:

\[
\boxed{\sum_i d_i=D_{\mathrm{order}}},\qquad
\boxed{\sum_i n_i=\sum_i b_i^{\mathrm{pre}}-D_{\mathrm{order}}},
\]

trong đó \(d_i\) là giảm giá cấp đơn phân cho dòng \(i\); \(b_i^{\mathrm{pre}}\) là giá trị dòng **sau giảm giá riêng của dòng nhưng trước giảm giá toàn đơn**; \(n_i=b_i^{\mathrm{pre}}-d_i\). Những thành phần **thuế, phí, tiền cọc, gift card hoặc hoàn trả** phải theo hợp đồng riêng, không tự nhập chung vào một định nghĩa “doanh thu”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **giá trị gốc dòng**, **giảm giá riêng dòng**, **giảm giá cấp đơn**, **giá trị còn lại** và **doanh thu được ghi nhận**.
2. Chốt **đơn vị phân bổ** là dòng hàng hay đơn vị sản phẩm, thay vì cộng nhầm ở cấp order.
3. Định nghĩa **điều kiện được giảm** cho merchandise, shipping, service fee, deposit, gift card và các trường hợp bị loại.
4. Tính **cơ sở phân bổ sau giảm giá riêng dòng** và hệ số tỷ trọng theo từng đơn.
5. Tính phần giảm lý thuyết có số lẻ và chỉ ra sai lệch khi **làm tròn từng dòng độc lập**.
6. Áp dụng thuật toán **largest remainder** với số nguyên, tie-break ổn định và kiểm không vượt trần.
7. Phân biệt làm tròn giá trị của từng đơn với **làm tròn sau khi cộng nhiều đơn**.
8. Xử lý đơn có giảm giá bằng 0, dòng có giá trị bằng 0, không có dòng eligible và giảm giá lớn hơn cơ sở hợp lệ.
9. Đọc bảng ví dụ 7 đơn/19 dòng, đối soát từ cấp dòng lên đơn và tổng kỳ.
10. Xử lý **nhiều dòng cùng phần dư**, tránh kết quả phụ thuộc thứ tự dòng từ cơ sở dữ liệu.
11. Hiểu cách phối hợp **giảm giá riêng sản phẩm, mã toàn đơn, nhiều voucher, miễn vận chuyển** mà không double count.
12. Giữ phân bổ gốc khi **hoàn trả một phần** và phân bổ tiếp từ dòng xuống từng đơn vị sản phẩm.
13. Phân biệt chiết khấu thương mại, payment method, gift card, điểm thưởng, VAT và các khoản **không tự tương đương giảm doanh thu**.
14. Viết code pandas/Python và SQL có thể tái lập, dùng **integer arithmetic** để không mất VND.
15. Thiết kế **data quality checks**, golden test, đối soát ledger/transaction và thông tin kiểm toán.
16. Tránh kết luận sai rằng tăng giảm giá trong dữ liệu quan sát **gây** tăng đơn hàng nếu chưa có thiết kế nhân quả.
17. Viết memo cho người ra quyết định, có mẫu số, định nghĩa, điều kiện áp dụng và giới hạn.

## 2. Vì sao có sai lệch làm tròn khi chia một mã giảm toàn đơn?

Một đơn gồm ba mặt hàng:

| Dòng | Giá trước giảm toàn đơn | Tỷ trọng | Giảm giá lý thuyết khi đơn giảm 20.001 VND |
|---|---:|---:|---:|
| A | 120.000 VND | 48% | **9.600,48 VND** |
| B | 80.000 VND | 32% | **6.400,32 VND** |
| C | 50.000 VND | 20% | **4.000,20 VND** |
| **Tổng** | **250.000 VND** | **100%** | **20.001,00 VND** |

Nếu đơn vị tính cuối cùng là **VND nguyên** và làm tròn xuống từng dòng:

\[
9.600+6.400+4.000=\boxed{20.000\text{ VND}},
\]

thiếu **1 VND** so với mã đã áp. Nếu làm tròn mỗi dòng bằng một quy tắc khác như half-up, ở ví dụ này cũng chỉ ra **20.000 VND**. Không thể “bỏ qua 1 đồng” nếu cần báo cáo đúng số tiền thanh toán và đối soát tự động.

Giải pháp: giữ từng dòng ở **phần nguyên**, rồi phân phối phần còn thiếu dựa trên **phần dư phân số lớn nhất**. Ở bảng trên, dòng A có phần dư **0,48**, lớn hơn B **0,32** và C **0,20**, nên A nhận thêm **1 VND**:

\[
(d_A,d_B,d_C)=(9.601,\;6.400,\;4.000),
\]

\[
\sum_i d_i=\boxed{20.001},\qquad
(n_A,n_B,n_C)=(110.399,\;73.600,\;46.000).
\]

Tổng còn lại:

\[
110.399+73.600+46.000
=\boxed{229.999\text{ VND}}
=250.000-20.001.
\]

**Điều quan trọng:** dòng nào nhận 1 VND cuối là một **quy tắc chia số nguyên có thể kiểm toán**, không phải một tín hiệu rằng sản phẩm đó được khách ưu tiên hơn hoặc khuyến mãi có tác dụng lớn hơn.

## 3. Hợp đồng dữ liệu cần chốt trước khi phân bổ

Một phép chia đúng về toán có thể sai về nghiệp vụ nếu cơ sở phân bổ được lấy nhầm.

| Thành phần | Định nghĩa trong bài | Câu hỏi phải làm rõ ở hệ thống thật |
|---|---|---|
| `order_id` | Một giao dịch/đơn duy nhất | Order sửa, đặt lại, chia shipment có giữ ID? |
| `line_id` | Dòng duy nhất **trong order** | Một SKU có thể xuất hiện nhiều dòng? |
| `quantity` | Số đơn vị của dòng | Cho phép quantity thập phân với dịch vụ theo giờ? |
| `unit_price_vnd` | Giá mỗi đơn vị trước giảm giá | Đã bao gồm VAT chưa, có giá động? |
| `gross_line_vnd` | `quantity × unit_price_vnd` | Có phí trên line khác giá sản phẩm? |
| `line_discount_vnd` | Giảm giá chỉ áp cho dòng, trước order coupon | Thứ tự áp dụng nhiều promo? |
| `pre_order_net_vnd` | `gross_line_vnd − line_discount_vnd` | Có thể âm do refund hay không? |
| `eligible_order_discount` | Có thuộc cơ sở được hưởng mã toàn đơn? | Shipping, fee, gift card, sản phẩm loại trừ? |
| `allocation_base_vnd` | `pre_order_net_vnd` nếu eligible, ngược lại 0 | Tax-inclusive hay tax-exclusive basis? |
| `order_discount_vnd` | Số giảm toàn đơn đã được **chấp nhận, sau cap** | Có vượt giá trị hàng eligible không? |
| `allocated_order_discount_vnd` | Số nguyên VND giảm được gán cho line | Quy tắc rounding và tie-break? |
| `net_line_vnd` | `pre_order_net_vnd − allocated_order_discount_vnd` | Là total charge hay recognized revenue? |
| `currency` | VND trong ví dụ | VND, USD, JPY: minor unit/rounding khác |
| `allocation_version` | Tên phiên bản thuật toán | Repricing/returns có giữ bản phân bổ gốc? |
| `order_created_at` | Timestamp của đơn | Revenue period theo booking/fulfillment/invoice? |

**Không có quy tắc chung rằng mọi loại chi phí trong checkout đều được nhận voucher.** Một mã “giảm phí vận chuyển” phải có eligibility và mục tiêu khác một mã giảm merchandise. Tiền cọc có thể là khoản phải trả lại, gift card có thể là nghĩa vụ hoặc phương tiện thanh toán; không tự đặt các khoản đó chung với doanh thu bán hàng.

### 3.1. Dòng và đơn là hai grain khác nhau

Với một đơn có ba lines:

- Bảng `order_header`: một hàng, có `order_discount_vnd=20.001`.
- Bảng `order_lines`: ba hàng, mỗi hàng có gross, eligibility và allocation.
- Nếu join header vào lines rồi làm `SUM(order_discount_vnd)`, có thể ra **60.003 VND** vì giá trị header bị lặp ba lần.
- Tổng discount trên line là `SUM(allocated_order_discount_vnd)`; tổng discount đã duyệt theo đơn là `SUM(order_header.order_discount_vnd)` trên **header-grain**.

Một bài toán analytics nghiêm túc cần xác định **grain trước khi SUM**.

### 3.2. Thứ tự áp dụng promo là một quyết định bắt buộc

Bài dùng giả định:

1. Giá gốc dòng = quantity × unit price.
2. Áp giảm giá riêng của dòng nếu có.
3. Tính **cơ sở eligible còn lại**.
4. Áp đúng **một khoản giảm cấp đơn đã hợp lệ/capped**.
5. Phân bổ khoản đó xuống các dòng eligible.
6. Tính phần còn lại trên từng dòng.
7. Thuế, phí thanh toán, ghi nhận doanh thu, settlement/refund theo policy riêng.

Nếu thực tế áp mã trước giảm giá dòng, hoặc nhiều mã cạnh tranh/cộng dồn, kết quả có thể khác. Không dùng con số phân bổ của bài để phát biểu chính sách thật khi chưa xác nhận promotion engine contract.

## 4. Xây dựng cơ sở phân bổ và các bất biến

Với đơn \(o\), dòng \(i\):

- \(g_i\): giá trị gốc.
- \(\ell_i\): giảm giá riêng dòng.
- \(p_i=g_i-\ell_i\): giá trị dòng trước mã toàn đơn.
- \(e_i\in\{0,1\}\): eligibility cho mã toàn đơn.
- \(b_i=e_i p_i\): cơ sở phân bổ.
- \(B_o=\sum_{i\in o} b_i\): tổng cơ sở eligible.
- \(D_o\): mã giảm cấp đơn **được chấp nhận**, tính bằng VND nguyên.

Điều kiện dữ liệu hợp lệ:

\[
g_i\ge0,\quad0\le\ell_i\le g_i,\quad
0\le D_o\le B_o.
\]

Nếu \(B_o=0\), chỉ hợp lệ khi \(D_o=0\) trong **mô hình giảm hàng eligible của bài**. Nếu \(D_o>0\) nhưng không có eligible base, phải **báo lỗi đầu vào hoặc trả về promotion engine để xử lý**, không phân bổ âm/ảo sang phí không eligible.

Các bất biến:

\[
\boxed{d_i\in\mathbb Z_{\ge0}},\quad
\boxed{d_i=0\text{ nếu }b_i=0},\quad
\boxed{d_i\le b_i},
\]

\[
\boxed{\sum_{i\in o}d_i=D_o},\quad
\boxed{n_i=p_i-d_i\ge0},
\]

\[
\boxed{\sum_{i\in o} n_i
=\sum_{i\in o}g_i
-\sum_{i\in o}\ell_i-D_o}.
\]

**Phạm vi này giả định không có khoản hoàn trả âm trong các dòng sale gốc.** Returns/refunds nên được lưu như **sự kiện điều chỉnh có dấu và tham chiếu đơn gốc**, không trộn một dòng âm tùy tiện vào cùng thuật toán phân bổ hàng bán mới.

### 4.1. Các phân bổ phải được tính riêng cho từng order

Không phân bổ tổng tất cả coupon của tháng cho tất cả dòng trong tháng. Một line chỉ được hưởng coupon **thuộc chính order của nó**. Nếu cộng dồn các order trước khi phân bổ, mã của người A có thể “chảy” sang hàng của người B; tổng tháng vẫn đúng nhưng đối soát từng đơn sai nghiêm trọng.

## 5. Phân bổ lý thuyết theo tỷ trọng

Khi \(B_o>0\):

\[
\boxed{q_i=D_o\frac{b_i}{B_o}}.
\]

Trong đó \(q_i\) là số VND lý thuyết, **có thể không nguyên**. Nếu không eligible, \(b_i=0\Rightarrow q_i=0\).

Tổng:

\[
\sum_i q_i
=D_o\frac{\sum_i b_i}{B_o}
=\boxed{D_o}.
\]

Có nghĩa **phép chia theo tỷ trọng bản thân không mất tiền**. Sai lệch xuất hiện khi ta bắt buộc biểu diễn kết quả ở **số nguyên VND**.

### 5.1. Vì sao không dùng cùng một phần trăm cho mọi dòng, rồi round riêng?

Về số thực, cùng một phần trăm \(D_o/B_o\) trên từng eligible line chính là pro-rata; vấn đề là **cách rời rạc hóa**. Nếu mỗi line dùng `round(q_i)` độc lập:

- Tổng có thể thiếu VND.
- Tổng có thể thừa VND.
- Kết quả có thể phụ thuộc quy tắc `round half to even` hay `half up`.
- Nếu phần dư được sửa bằng cách “đẩy vào dòng cuối”, thứ tự đầu vào từ DB khiến phân bổ không xác định.

Do đó thuật toán phải **vừa gần tỷ trọng gốc vừa giữ tổng chính xác**.

## 6. Largest remainder — thuật toán phân phần lẻ lớn nhất

Với \(B_o>0\), dùng:

\[
f_i=\lfloor q_i\rfloor,\qquad
r_i=q_i-f_i\in[0,1).
\]

Phần giảm còn phải phân:

\[
R_o=D_o-\sum_i f_i.
\]

Vì \(D_o\) nguyên và \(\sum_i q_i=D_o\), ta có:

\[
R_o=\sum_i r_i,
\]

một **số nguyên không âm**, nhỏ hơn số dòng có \(r_i>0\) (nếu có phần dư). Quy tắc:

1. Gán \(f_i\) VND cho từng eligible line.
2. Xếp các dòng có \(b_i>0\) theo **phần dư \(r_i\) giảm dần**.
3. Nếu phần dư bằng nhau, dùng **`line_id` tăng dần** (hoặc quy tắc ổn định đã công bố).
4. Cho **thêm 1 VND** vào đúng \(R_o\) dòng đầu danh sách.
5. Không đổi giá trị giảm giá cấp đơn \(D_o\); kiểm tổng sau cùng.

Vì mỗi dòng chỉ nhận thêm tối đa 1 VND và \(0\le D_o\le B_o\), giá trị phân bổ không âm, không vượt cơ sở dòng trong tình huống integer VND hợp lệ của bài.

### 6.1. Tránh số thực bằng tử số nguyên

Có thể tính **chính xác** mà không cần làm tròn binary float:

\[
D_ob_i=B_of_i+t_i,\qquad
f_i=\left\lfloor\frac{D_ob_i}{B_o}\right\rfloor,\qquad
t_i=(D_ob_i)\bmod B_o.
\]

Vì mọi \(t_i\) có **cùng mẫu số \(B_o\)** trong một order, xếp theo \(t_i\) là xếp theo phần dư \(r_i=t_i/B_o\).

**Thực thi an toàn:** Python `int` có số nguyên độ chính xác tùy ý; với SQL dùng `NUMERIC` đủ precision cho tích `D × b_i`, tránh overflow nếu hệ thống dùng BIGINT. Dữ liệu đơn giá decimal hoặc nhiều đồng tiền cần chuyển sang **minor units đã chuẩn hóa đúng** trước khi dùng phép nhân nguyên.

### 6.2. Pseudocode độc lập ngôn ngữ

~~~text
allocate(order):
    assert unique(order_id, line_id)
    B = sum(eligible ? pre_order_net : 0)
    D = approved_order_discount

    if B == 0:
        assert D == 0
        return zero_allocation

    assert 0 <= D <= B

    for each line:
        basis = eligible ? pre_order_net : 0
        floor_discount = (D * basis) // B
        remainder_num  = (D * basis) % B

    R = D - sum(floor_discount)

    candidates = lines with basis > 0
    sort candidates by (
        remainder_num DESC,
        stable_line_id ASC
    )

    add 1 VND to the first R candidates

    assert sum(allocated_discount) == D
    assert all(0 <= discount_i <= basis_i)
    assert sum(net_line) == sum(pre_order_net) - D
~~~

**Tie-break công bố là điều kiện tái lập.** Nếu hai dòng cùng phần dư và không có thứ tự rõ, hai lần chạy có thể cho cùng tổng tiền nhưng khác phân bổ cho SKU. Với hàng triệu giao dịch, việc luôn ưu tiên `line_id` nhỏ nhất có thể tạo lệch 1 VND có hệ thống trên các dòng trùng giá; có thể cân nhắc tie-break ổn định theo hash có seed/version nếu thực sự cần phân tán công bằng, nhưng tuyệt đối không dùng thứ tự ngẫu nhiên không lưu lại.

## 7. Bảng dữ liệu mô phỏng: 7 đơn, 19 dòng

Mọi dòng có `line_discount_vnd=0` trong **bộ dữ liệu chính**; phần giảm riêng dòng được thực hành bằng **một tình huống S01 độc lập** ở mục sau. `unit_price_vnd` và `quantity` đã được nhân để ra giá trị dòng trước giảm toàn đơn.

| Order | Dòng | Loại | SL × đơn giá VND | Gross VND | Được giảm cấp đơn? |
|---|---|---|---|---:|---|
| O101 | O101-A | hàng thuê | 1 × 120.000 | 120.000 | Có |
| O101 | O101-B | hàng thuê | 2 × 40.000 | 80.000 | Có |
| O101 | O101-C | hàng thuê | 1 × 50.000 | 50.000 | Có |
| O102 | O102-A | hàng thuê | 1 × 101.000 | 101.000 | Có |
| O102 | O102-B | hàng thuê | 1 × 101.000 | 101.000 | Có |
| O102 | O102-C | hàng thuê | 1 × 98.000 | 98.000 | Có |
| O103 | O103-A | hàng thuê | 1 × 150.000 | 150.000 | Có |
| O103 | O103-B | hàng thuê bị loại promo | 1 × 100.000 | 100.000 | **Không** |
| O103 | O103-C | hàng thuê | 1 × 50.000 | 50.000 | Có |
| O104 | O104-A | hàng thuê | 1 × 50.000 | 50.000 | Có |
| O104 | O104-B | phí vận chuyển | 1 × 12.000 | 12.000 | **Không** |
| O104 | O104-C | phí dịch vụ | 1 × 3.000 | 3.000 | **Không** |
| O105 | O105-A | hàng dùng thử giá 0 | 1 × 0 | 0 | Có nhưng base =0 |
| O105 | O105-B | hàng thuê | 1 × 20.000 | 20.000 | Có |
| O105 | O105-C | hàng thuê | 1 × 30.000 | 30.000 | Có |
| O106 | O106-A | bộ thiết bị | 2 × 99.000 | 198.000 | Có |
| O106 | O106-B | phụ kiện | 3 × 33.000 | 99.000 | Có |
| O107 | O107-A | phí vận chuyển | 1 × 12.000 | 12.000 | Không |
| O107 | O107-B | phí dịch vụ | 1 × 3.000 | 3.000 | Không |

**Lưu ý nguồn doanh thu:** khi tính số tiền order payment components ở đây, phí vận chuyển/dịch vụ vẫn là dòng **phải thu** trong ví dụ, dù **không được hưởng voucher**. Không mặc nhiên xem tất cả phí là cùng một loại doanh thu được ghi nhận; tùy chính sách kế toán, pháp lý, thuế và vai trò đại lý/chủ thể cung ứng.

### 7.1. Header giảm giá từng đơn

| Order | Gross VND | Eligible base VND | Giảm toàn đơn VND | Còn lại VND |
|---|---:|---:|---:|---:|
| **O101** | 250.000 | 250.000 | **20.001** | **229.999** |
| **O102** | 300.000 | 300.000 | **1** | **299.999** |
| **O103** | 300.000 | 200.000 | **25.001** | **274.999** |
| **O104** | 65.000 | 50.000 | **49.999** | **15.001** |
| **O105** | 50.000 | 50.000 | **10.001** | **39.999** |
| **O106** | 297.000 | 297.000 | **11.000** | **286.000** |
| **O107** | 15.000 | 0 | **0** | **15.000** |
| **Tổng 7 đơn** | **1.277.000** | **1.147.000** | **116.003** | **1.160.997** |

Giá trị còn lại là **net của các thành phần trong dataset trước các điều chỉnh khác**. Chưa có tax/settlement/refund, cũng chưa chắc bằng revenue kế toán tại một kỳ.

## 8. Đơn O101 — chia theo tỷ trọng, dư 1 VND

O101 có \(B=250.000\), \(D=20.001\):

| Dòng | Base | Quota lý thuyết | Floor | Phần dư | +1 VND? | Giảm phân bổ | Net |
|---|---:|---:|---:|---:|---|---:|---:|
| O101-A | 120.000 | 9.600,48 | 9.600 | **0,48** | **Có** | **9.601** | **110.399** |
| O101-B | 80.000 | 6.400,32 | 6.400 | 0,32 | Không | 6.400 | 73.600 |
| O101-C | 50.000 | 4.000,20 | 4.000 | 0,20 | Không | 4.000 | 46.000 |
| **Tổng** | **250.000** | **20.001,00** | **20.000** | **1,00** | **1 VND** | **20.001** | **229.999** |

Đây là kết quả từ **mỗi phần giảm phân bổ được làm tròn đúng 1 VND**, không giữ “0,48 VND” ở ledger nếu currency settlement không cho đơn vị nhỏ hơn VND.

**Không làm lại phân bổ khi chỉ sắp xếp bảng:** nếu order lines được trả về theo O101-C, O101-A, O101-B thì kết quả phải **giống hệt**.

## 9. Đơn O102 — trùng phần dư và tie-break có kiểm toán

O102 có ba base: 101.000, 101.000, 98.000 VND; giảm toàn đơn chỉ **1 VND**.

\[
q_A=\frac{101.000}{300.000}\approx0,336667,\quad
q_B\approx0,336667,\quad
q_C\approx0,326667.
\]

Cả ba floor bằng 0, phần dư cần phân **R=1**. A và B có **phần dư cao nhất bằng nhau**. Quy tắc tie-break được công bố là `line_id` tăng dần nên **O102-A** nhận 1 VND.

| Dòng | Discount | Net |
|---|---:|---:|
| O102-A | **1** | **100.999** |
| O102-B | 0 | 101.000 |
| O102-C | 0 | 98.000 |
| **Tổng** | **1** | **299.999** |

Không dùng `ORDER BY remainder DESC` **mà thiếu tie-break** nếu muốn tái lập từng line. Cũng không ghi sai rằng “chỉ A được giảm” theo ý nghĩa marketing; **1 VND được phân về A do ràng buộc số nguyên**, không phản ánh ý định ưu đãi dòng A.

## 10. Đơn O103 — giảm toàn đơn không áp cho mọi hàng

O103 có:

- O103-A: 150.000 VND, eligible.
- O103-B: 100.000 VND, **không eligible**.
- O103-C: 50.000 VND, eligible.
- Giảm toàn đơn \(D=25.001\) VND.

**Tổng gross là 300.000 nhưng tổng cơ sở eligible chỉ là 200.000 VND.**

\[
q_A=25.001\cdot\frac{150.000}{200.000}
=18.750,75.
\]

\[
q_B=0,\qquad
q_C=25.001\cdot\frac{50.000}{200.000}
=6.250,25.
\]

Sau largest remainder:

| Dòng | Gross | Eligible base | Allocated discount | Net |
|---|---:|---:|---:|---:|
| O103-A | 150.000 | 150.000 | **18.751** | 131.249 |
| O103-B | 100.000 | **0** | **0** | 100.000 |
| O103-C | 50.000 | 50.000 | **6.250** | 43.750 |
| **Tổng** | **300.000** | **200.000** | **25.001** | **274.999** |

**Sai lầm nguy hiểm:** chia 25.001 theo **gross 300.000** sẽ gán một phần voucher sang O103-B dù điều kiện khuyến mãi loại dòng đó. Tổng đơn có thể vẫn đúng nhưng discount liability, SKU net revenue, thuế và hoàn tiền theo line sẽ không khớp contract.

## 11. O104, O105, O107 — ba ranh giới dữ liệu

### 11.1. O104: giảm gần bằng toàn bộ hàng eligible

O104 có merchandise **50.000 VND** được giảm, phí vận chuyển **12.000** và dịch vụ **3.000** không được giảm. Mã giảm **49.999 VND** phải được phân **toàn bộ vào merchandise**, còn lại dòng hàng **1 VND**. Hai dòng phí vẫn **12.000 và 3.000 VND**. Tổng còn lại **15.001 VND**.

Không áp giảm cả 49.999 lên order gross 65.000 theo tỷ trọng tổng ba dòng, vì như vậy phí không eligible sẽ chịu giảm.

Nếu voucher là **50.001 VND** nhưng eligible base chỉ 50.000, input **không hợp lệ** trong mô hình hiện tại. Có thể cap promo thành 50.000 **ở promotion engine đã được phê duyệt**, rồi mới allocation; không âm thầm tự cap ở tầng analytics để che lỗi.

### 11.2. O105: một dòng giá 0 vẫn xuất hiện trong order

O105 có:

- O105-A: 0 VND, eligible flag = true nhưng **base = 0**, nên discount = 0.
- O105-B: 20.000 VND.
- O105-C: 30.000 VND.
- Discount = 10.001 VND.

Quota B = 4.000,40; quota C = 6.000,60; R=1 nên C nhận thêm 1.

| Dòng | Giảm phân bổ | Còn lại |
|---|---:|---:|
| O105-A | **0** | **0** |
| O105-B | **4.000** | **16.000** |
| O105-C | **6.001** | **23.999** |
| **Tổng** | **10.001** | **39.999** |

Không chia một phần coupon cho dòng giá 0 chỉ vì nó có `eligible=true`.

### 11.3. O107: không có dòng eligible, nhưng discount cũng bằng 0

O107 gồm hai dòng phí không eligible: 12.000 và 3.000 VND. \(B=0\), \(D=0\), phân bổ **0 cho cả hai dòng**; tổng còn lại **15.000 VND**.

Nếu \(B=0\) và \(D>0\), **không tính D/B**, không trả NaN tùy tiện rồi ghi giá trị âm cho dòng phí: cần trạng thái **INVALID_PROMOTION_BASE** hoặc nghiệp vụ xác định khoản giảm thuộc loại khác.

## 12. O106 — phân bổ xuống line trước, rồi xuống từng đơn vị sản phẩm

O106 có:

| Dòng | Số lượng | Đơn giá | Gross | Giảm toàn đơn được chia |
|---|---:|---:|---:|---:|
| O106-A (bộ thiết bị) | **2** | 99.000 | 198.000 | **7.333** |
| O106-B (phụ kiện) | **3** | 33.000 | 99.000 | **3.667** |
| **Tổng** | **5** | — | **297.000** | **11.000** |

Cơ sở tỷ trọng **2/3 và 1/3**.

\[
q_A=11.000\cdot\frac{198.000}{297.000}
=7.333,\overline{3};
\]

\[
q_B=11.000\cdot\frac{99.000}{297.000}
=3.666,\overline{6}.
\]

Floor 7.333 và 3.666, R=1; dòng B có phần dư lớn hơn nên phân bổ **[7.333, 3.667]**. Net theo line:

- A: 198.000−7.333 = **190.667 VND**.
- B: 99.000−3.667 = **95.333 VND**.
- Tổng = **286.000 VND**.

**Nếu muốn hoàn trả 1 trong 2 bộ thiết bị**, không được chia 7.333/2 thành 3.666,5 VND rồi trả tiền có nửa VND; phải phân tiếp **7.333 VND** xuống **hai đơn vị** có định danh ổn định.

## 13. Phân bổ tiếp về từng đơn vị để xử lý hoàn trả một phần

Với các đơn vị cùng giá trong một line, số giảm cấp line là \(d_i\), số lượng nguyên là \(q_i\):

\[
a=\left\lfloor\frac{d_i}{q_i}\right\rfloor,\qquad
r=d_i\bmod q_i.
\]

Cho **\(a+1\) VND** vào \(r\) đơn vị đầu theo **unit_index ổn định**, và \(a\) VND vào các đơn vị còn lại.

### 13.1. O106-A — hai bộ thiết bị

\[
d_A=7.333,\quad q_A=2
\implies a=3.666,\quad r=1.
\]

| Unit | Giá gốc | Giảm được lưu cố định | Net unit |
|---|---:|---:|---:|
| **O106-A-01** | 99.000 | **3.667** | **95.333** |
| **O106-A-02** | 99.000 | **3.666** | **95.334** |
| **Tổng line** | **198.000** | **7.333** | **190.667** |

Nếu **chỉ O106-A-01 được hoàn trả**, giá trị hàng sau giảm gắn với unit đó là **95.333 VND** trong ví dụ. Phần giảm 3.667 đã cấp cho unit hoàn được **đảo ngược/ghi nhận vào refund reference** theo policy. Unit A-02 giữ **giảm 3.666**, **net 95.334**; không tự phân bổ lại coupon toàn đơn cho các đơn vị còn lại.

### 13.2. O106-B — ba phụ kiện

\[
d_B=3.667,\quad q_B=3
\implies a=1.222,\quad r=1.
\]

| Unit | Giá gốc | Giảm | Net unit |
|---|---:|---:|---:|
| O106-B-01 | 33.000 | 1.223 | 31.777 |
| O106-B-02 | 33.000 | 1.222 | 31.778 |
| O106-B-03 | 33.000 | 1.222 | 31.778 |
| **Tổng line** | **99.000** | **3.667** | **95.333** |

Đơn giá trong cùng line có thể giống nhau nhưng **net từng unit lệch 1 VND** do làm tròn. Cần giữ unit allocation/reference để refund đúng, thay vì chia ngược từ tổng order sau khi đã có return.

### 13.3. Tại sao không chạy lại allocation sau hoàn trả?

Nếu xóa A-01 khỏi order rồi reallocate 11.000 VND theo các line còn lại, có thể:

- Làm đổi discount đang gắn với B và A-02.
- Làm đổi net sales của SKU không bị trả.
- Phát sinh khoản thu/hoàn bổ sung không có trong giao dịch gốc.
- Không tái lập được refund 95.333 VND đã thực hiện.

**Chính sách hoàn tiền thật có thể yêu cầu thu hồi ưu đãi khi đơn không còn đạt điều kiện tối thiểu**; đó phải là **một rule điều chỉnh riêng, minh bạch**, không phải side effect của việc tính lại allocation từ các line còn lại. Đừng tự viết lại lịch sử.

## 14. Thứ tự áp dụng giảm giá riêng dòng và mã giảm toàn đơn

Một **tình huống S01 độc lập**, không cộng vào 7 đơn chính:

- S01-A: giá gốc 100.000 VND, giảm giá riêng dòng **20.000 VND** → còn 80.000.
- S01-B: giá gốc 100.000, không giảm riêng dòng → còn 100.000.
- Giảm cấp đơn: **18.001 VND**, cả hai dòng eligible.

Nếu tính đúng trên **giá sau giảm riêng dòng**, eligible base = 180.000:

\[
q_A=18.001\cdot\frac{80.000}{180.000}
=8.000,\overline{4};
\]

\[
q_B=18.001\cdot\frac{100.000}{180.000}
=10.000,\overline{5}.
\]

Floor = [8.000,10.000], R=1 → B nhận thêm 1:

| Dòng | Gross | Giảm riêng dòng | Giảm cấp đơn | Net |
|---|---:|---:|---:|---:|
| S01-A | 100.000 | 20.000 | **8.000** | **72.000** |
| S01-B | 100.000 | 0 | **10.001** | **89.999** |
| **Tổng** | **200.000** | **20.000** | **18.001** | **161.999** |

Nếu lấy gross ban đầu 100.000/100.000 làm tỷ trọng, mỗi dòng được coi như đóng góp bằng nhau, trái với **quy tắc stacking giả định**. Tổng order vẫn có thể khớp nhưng net theo dòng khác.

### 14.1. Nhiều voucher không nhất thiết tương đương một voucher tổng

Giả sử có hai mã cấp đơn, voucher thứ nhất áp trước voucher thứ hai:

1. Cần xác định voucher thứ hai được phân bổ trên **base trước hay sau voucher thứ nhất**.
2. Cần xác định eligibility của **từng mã**; không phải luôn giống nhau.
3. Cần lưu **discount_id, sequence, funding source** (seller/platform/partner) và allocation của từng mã.
4. Tổng discount của cùng line không được vượt giá trị còn lại hợp lệ, trừ khi policy cố ý cho rebate/dư tài khoản.
5. Không tự gộp nhiều voucher thành một \(D\) rồi chia một lần nếu cần **hoàn theo nguồn tài trợ**, thuế hoặc chính sách khác.
6. Làm tròn cho mỗi voucher có thể tạo phân bổ line khác so với gộp voucher rồi làm tròn; **cần định nghĩa cách nào là source-of-truth**.

## 15. VAT, phí vận chuyển, tiền cọc và phương tiện thanh toán

### 15.1. Giảm giá không đồng nghĩa đã xử lý thuế

Thuế suất, tax base, thời điểm tính VAT và rounding policy **phụ thuộc luật áp dụng, loại giao dịch, hóa đơn và hệ thống kế toán**. Bài không định nghĩa một chính sách thuế bắt buộc cho Việt Nam hoặc Rental App.

Có thể có các biến:

- `pre_tax_merchandise_vnd`: giá hàng trước thuế.
- `discount_before_tax_vnd`: giảm giá ảnh hưởng tax base nếu policy/luật cho phép.
- `taxable_net_vnd`: cơ sở tính thuế đã điều chỉnh.
- `tax_vnd`: tính theo thuế suất/hóa đơn hợp lệ.
- `shipping_charge_vnd`: có thể tax eligibility riêng.
- `deposit_vnd`: có thể là khoản giữ/hoàn, không mặc nhiên doanh thu.
- `gift_card_redeemed_vnd`: có thể là **phương tiện thanh toán/giảm nghĩa vụ**, không phải discount hàng.

Không đưa một gift-card redemption như voucher giảm giá rồi vừa giảm net sales vừa giảm khoản phải thu: điều này có thể **double count** ảnh hưởng.

### 15.2. Một minh họa làm tròn thuế **thuần túy số học**

Giả sử ba dòng chịu một **thuế suất giả định 10%**, net taxable mỗi dòng **105 VND**. Nếu tính thuế từng dòng rồi làm tròn **half-up tới 1 VND**:

- Mỗi dòng 105×10% = 10,5 → **11 VND**.
- Tổng làm tròn từng dòng = **33 VND**.

Nếu tính thuế trên **tổng 315 VND** rồi mới làm tròn half-up:

- 315×10% =31,5 → **32 VND**.

**Chênh 1 VND** có thể xảy ra giữa hai cấp độ làm tròn. Trong một hệ thống hóa đơn theo policy tổng thuế 32, có thể phân 32 VND về ba dòng bằng largest remainder, thu được **11, 11, 10 VND** theo tie-break — tổng khớp 32. Nhưng phương án nào **được phép trên hóa đơn** phải do chính sách thuế/kế toán hợp lệ quyết định; không lấy ví dụ số nhỏ này làm hướng dẫn kê khai thuế.

### 15.3. Giảm phí vận chuyển khác mã giảm hàng

Nếu chương trình “miễn vận chuyển” làm shipping charge từ 12.000 thành 0, cần ghi rõ là:

- Giá phí giao hàng được giảm/được tài trợ riêng, hay
- Khoản marketing subsidy bù vào phí, hay
- Bên bán nhận phí vận chuyển từ đối tác.

Nó có **cơ sở eligible khác** mã merchandise. Không gộp tất cả giảm giá vào hàng hóa rồi diễn giải nhầm lãi gộp SKU. Tương tự, voucher được đối tác tài trợ có thể cần revenue/cost classification khác voucher do merchant tài trợ.

## 16. Currency, quy tắc làm tròn và tính tất định

### 16.1. Dùng minor unit theo currency, không dùng “hai số lẻ” cho mọi tiền tệ

| Loại tiền | Cách làm được cân nhắc | Cảnh báo |
|---|---|---|
| VND trong ví dụ | Số nguyên VND | Giao dịch/tài chính thật có thể có quy tắc làm tròn khác |
| USD | Số nguyên cents | Đừng giữ float 10.01 như sổ cái chính |
| JPY | Số nguyên yen | Không ép 2 chữ số thập phân |
| Currency khác | Dùng currency metadata/minor unit theo hệ thống | FX và settlement rounding cần rule riêng |

**Không tự đổi tỷ giá giữa các dòng order:** một đơn phải có **currency gốc xác định**. Nếu báo cáo hợp nhất theo VND, quy đổi FX ở một lớp riêng với thời điểm tỷ giá và rounding rule đã duyệt.

### 16.2. Vì sao float không phù hợp để quyết định VND cuối?

Trong binary floating point, nhiều số như `0.1`, `0.2` không có biểu diễn chính xác. Nếu dùng float làm cơ sở xét “fractional remainder bằng nhau”, những sai lệch rất nhỏ có thể thay thứ tự nhận 1 VND.

Với tiền đã ở số nguyên minor units, dùng:

\[
f_i=(D b_i)\operatorname{//} B,
\quad
t_i=(D b_i)\bmod B.
\]

**Không có sai số dấu chấm động trong phần quotient/remainder.** Nếu đầu vào ở `DECIMAL(18,2)` hay dạng tiền thập phân, chuyển/kiểm về minor units theo currency trước; không ngầm dùng `int(19.99)` sẽ cắt mất phần cents.

### 16.3. Tính tất định và idempotency

Cùng input `order_id, line_id, eligible base, approved discount, algorithm_version` phải cho **cùng allocated amounts** bất kể:

- Dòng trong SQL/Pandas được sắp lại.
- Job chạy trên server khác.
- Retry API gọi lần hai.
- Bộ dữ liệu được chia partition khác nhau.

Khi order được chỉnh sửa, không tự **overwrite** allocation cũ: sinh **phiên bản điều chỉnh** hoặc bút toán reversal theo policy để có dấu vết. Nếu allocation đã dùng để thu tiền/hoàn tiền/thuế, việc reprocess cần idempotent và có reference gốc.

## 17. Tách doanh thu trước giảm, mức giảm và giá trị còn lại trong báo cáo

Khi dựng dashboard bán hàng, ít nhất cần phân biệt:

\[
\mathrm{GrossBeforeDiscount}
=\sum_i g_i,
\]

\[
\mathrm{LineDiscount}
=\sum_i \ell_i,
\quad
\mathrm{OrderDiscountAllocated}
=\sum_i d_i,
\]

\[
\mathrm{NetOfDiscount}
=\sum_i(g_i-\ell_i-d_i).
\]

Trong **7 đơn mô phỏng**:

| Chỉ số | Giá trị VND |
|---|---:|
| Tổng giá gốc các thành phần đơn `gross_line_vnd` | **1.277.000** |
| Tổng giảm riêng từng dòng `line_discount_vnd` | **0** |
| Tổng giảm toàn đơn **trên header** | **116.003** |
| Tổng giảm toàn đơn **đã phân xuống line** | **116.003** |
| Tổng còn lại `net_line_vnd` | **1.160.997** |
| Tổng eligible base | **1.147.000** |
| Phần gốc **không eligible** | **130.000** |

Đối soát:

\[
1.277.000-0-116.003
=\boxed{1.160.997}.
\]

**130.000 VND không eligible** gồm O103-B 100.000, O104 phí 15.000 và O107 phí 15.000. Nó không phải “doanh thu không thể giảm giá trong mọi chương trình”; đây chỉ là điều kiện của **mã toàn đơn đang xét**.

### 17.1. Gross discount rate dùng mẫu số nào?

Một báo cáo có thể định nghĩa:

\[
\mathrm{DiscountRate}_{\mathrm{gross}}
=\frac{\mathrm{TotalDiscount}}{\mathrm{GrossBeforeDiscount}},
\]

hoặc:

\[
\mathrm{DiscountRate}_{\mathrm{eligible}}
=\frac{\mathrm{OrderDiscount}}{\mathrm{EligibleBase}}.
\]

Ở ví dụ, hai mẫu số **khác nhau**:

- Trên gross toàn bộ thành phần đơn: \(116.003/1.277.000\approx 9,084\%\).
- Trên eligible base: \(116.003/1.147.000\approx 10,114\%\).

Không nói một tỷ lệ là “tỷ lệ giảm giá” mà không công bố **mẫu số và khoản mục bao gồm/loại trừ**. Nếu dashboard chỉ nhìn merchandise, phải loại phí đúng cách ở cả tử/mẫu theo policy.

### 17.2. AOV và doanh thu dòng không được double count header

Với 7 order IDs khác nhau:

- Có thể tính **giá trị còn lại bình quân trên đơn** của các *payment components trong ví dụ* là \(1.160.997/7\approx165.856,71\) VND.
- Đây **không mặc nhiên là AOV kinh doanh chuẩn** nếu AOV thường loại phí/cọc/thuế hoặc xử lý hoàn tiền.
- Khi báo cáo theo SKU, dùng **sum net_line_vnd của merchandise lines**, không gán cả header discount cho mọi SKU rồi cộng lại.
- Khi báo cáo tổng đơn, giữ mỗi order một lần; không lấy **số hàng line=19** làm mẫu số AOV.

## 18. Python/pandas — tạo 7 đơn và 19 dòng tự chứa

Đoạn mã sau là **ví dụ để chạy trong notebook**. Không cần truy cập API, database hoặc file riêng. Mọi giá trị tiền chính là **int VND**.

### 18.1. Bảng order headers

~~~python
import pandas as pd
import numpy as np

orders = pd.DataFrame(
    [
        ("O101", 20001),
        ("O102", 1),
        ("O103", 25001),
        ("O104", 49999),
        ("O105", 10001),
        ("O106", 11000),
        ("O107", 0),
    ],
    columns=["order_id", "order_discount_vnd"],
)

assert orders["order_id"].is_unique
assert orders["order_discount_vnd"].ge(0).all()
assert int(orders["order_discount_vnd"].sum()) == 116003
~~~

### 18.2. Bảng line items

Mỗi record có: `order_id, line_id, line_type, quantity, unit_price_vnd, line_discount_vnd, eligible`.

~~~python
line_records = [
    ("O101", "O101-A", "merchandise", 1, 120000, 0, True),
    ("O101", "O101-B", "merchandise", 2, 40000,  0, True),
    ("O101", "O101-C", "merchandise", 1, 50000,  0, True),

    ("O102", "O102-A", "merchandise", 1, 101000, 0, True),
    ("O102", "O102-B", "merchandise", 1, 101000, 0, True),
    ("O102", "O102-C", "merchandise", 1, 98000,  0, True),

    ("O103", "O103-A", "merchandise", 1, 150000, 0, True),
    ("O103", "O103-B", "excluded_merchandise", 1, 100000, 0, False),
    ("O103", "O103-C", "merchandise", 1, 50000,  0, True),

    ("O104", "O104-A", "merchandise", 1, 50000, 0, True),
    ("O104", "O104-B", "shipping",    1, 12000, 0, False),
    ("O104", "O104-C", "service_fee", 1, 3000,  0, False),

    ("O105", "O105-A", "sample_merchandise", 1, 0,     0, True),
    ("O105", "O105-B", "merchandise", 1, 20000, 0, True),
    ("O105", "O105-C", "merchandise", 1, 30000, 0, True),

    ("O106", "O106-A", "merchandise", 2, 99000, 0, True),
    ("O106", "O106-B", "merchandise", 3, 33000, 0, True),

    ("O107", "O107-A", "shipping",    1, 12000, 0, False),
    ("O107", "O107-B", "service_fee", 1, 3000,  0, False),
]

lines = pd.DataFrame(
    line_records,
    columns=[
        "order_id", "line_id", "line_type",
        "quantity", "unit_price_vnd",
        "line_discount_vnd", "eligible",
    ],
)

lines["gross_line_vnd"] = (
    lines["quantity"] * lines["unit_price_vnd"]
)

lines["pre_order_net_vnd"] = (
    lines["gross_line_vnd"]
    - lines["line_discount_vnd"]
)

lines["allocation_base_vnd"] = (
    lines["pre_order_net_vnd"].where(
        lines["eligible"], 0
    )
)

assert len(lines) == 19
assert not lines.duplicated(
    ["order_id", "line_id"]
).any()

assert set(lines["order_id"]) == set(orders["order_id"])
assert lines["quantity"].gt(0).all()
assert lines["unit_price_vnd"].ge(0).all()
assert lines["line_discount_vnd"].ge(0).all()
assert (
    lines["line_discount_vnd"]
    <= lines["gross_line_vnd"]
).all()

assert int(lines["gross_line_vnd"].sum()) == 1277000
assert int(lines["allocation_base_vnd"].sum()) == 1147000
assert int(lines["pre_order_net_vnd"].sum()) == 1277000

print(lines.head(10).to_string(index=False))
~~~

**Không lấy `eligible=True` làm đủ để nhận giảm:** O105-A có true nhưng base 0. Chỉ line có **allocation_base_vnd > 0** mới có thể nhận VND dư trong thuật toán.

## 19. Tiền kiểm: không phân bổ khi header hoặc line sai

Trước khi tính, khóa quy tắc mỗi order có header đúng một lần và không để số giảm vượt tổng eligible base.

~~~python
base_by_order = (
    lines.groupby("order_id", as_index=False)
    .agg(
        eligible_base_vnd=(
            "allocation_base_vnd", "sum"
        ),
        gross_vnd=("gross_line_vnd", "sum"),
        pre_order_net_vnd=(
            "pre_order_net_vnd", "sum"
        ),
        line_count=("line_id", "size"),
    )
)

order_checks = orders.merge(
    base_by_order,
    on="order_id",
    how="left",
    validate="one_to_one",
)

assert order_checks["eligible_base_vnd"].notna().all()

valid_discount = (
    order_checks["order_discount_vnd"].ge(0)
    & order_checks["order_discount_vnd"].le(
        order_checks["eligible_base_vnd"]
    )
)

assert valid_discount.all()
assert order_checks["line_count"].min() >= 1
assert order_checks["gross_vnd"].sum() == 1277000

print(order_checks.to_string(index=False))
~~~

Nếu nguồn có cùng `order_id` nhiều header versions, cần **xác định bản hiệu lực (as-of) trước**. Dùng `MAX(discount)` tùy tiện có thể lấy khoản giảm của phiên bản chưa thanh toán. Nếu một mã đã vượt eligible base, nên trả về **invalid order/promotion contract** để điều tra chứ không cắt tiền trong báo cáo rồi giấu chênh với payment processor.

## 20. Hàm phân bổ chính xác bằng số nguyên VND

### 20.1. Cài đặt largest remainder, không dùng float

~~~python
def allocate_one_order(group, approved_discount_vnd):
    """
    group: tất cả line của MỘT order.
    approved_discount_vnd: integer VND được chấp nhận ở header.

    Output: 1 row/line, discount allocated và net line.
    Tie-break: line_id ASC trong một order.
    """
    if group["order_id"].nunique() != 1:
        raise ValueError("Group must contain one order_id")

    if group["line_id"].duplicated().any():
        raise ValueError("Duplicate line_id in order")

    out = (
        group.sort_values("line_id", kind="stable")
        .reset_index(drop=True)
        .copy()
    )

    D = int(approved_discount_vnd)

    bases = [
        int(v) for v in out["allocation_base_vnd"]
    ]
    ids = out["line_id"].astype(str).tolist()
    B = sum(bases)

    if D < 0 or B < 0:
        raise ValueError("Negative monetary input")

    if D > B:
        raise ValueError("Discount exceeds eligible base")

    if B == 0:
        if D != 0:
            raise ValueError(
                "Nonzero discount with zero eligible base"
            )
        floors = [0] * len(out)
        remainders = [0] * len(out)
    else:
        pairs = [
            divmod(D*b, B) for b in bases
        ]
        floors = [x[0] for x in pairs]
        remainders = [x[1] for x in pairs]

    residual = D - sum(floors)

    ranked = sorted(
        [i for i, b in enumerate(bases) if b > 0],
        key=lambda i: (
            -remainders[i],
            ids[i],
        ),
    )

    if residual < 0 or residual > len(ranked):
        raise AssertionError("Invalid rounding residual")

    allocated = floors.copy()

    for i in ranked[:residual]:
        allocated[i] += 1

    out["floor_order_discount_vnd"] = floors
    out["remainder_numerator"] = remainders
    out["allocated_order_discount_vnd"] = allocated

    out["net_line_vnd"] = (
        out["pre_order_net_vnd"]
        - out["allocated_order_discount_vnd"]
    )

    assert sum(allocated) == D
    assert all(
        0 <= a <= b for a, b in zip(allocated, bases)
    )
    assert out["net_line_vnd"].ge(0).all()
    assert (
        int(out["net_line_vnd"].sum())
        == int(out["pre_order_net_vnd"].sum())-D
    )

    return out
~~~

**Lợi điểm:** dùng `divmod(D*b, B)`, nên **không có sai số do float** trong việc xếp phần dư. `remainder_numerator` được ghi lại để audit; nó có đơn vị “tử số phần dư trên mẫu số chung B”, **không phải VND để hạch toán**.

### 20.2. Áp dụng cho từng order

~~~python
discount_map = dict(
    zip(
        orders["order_id"],
        orders["order_discount_vnd"],
    )
)

allocated = pd.concat(
    [
        allocate_one_order(
            group,
            discount_map[order_id],
        )
        for order_id, group in lines.groupby(
            "order_id", sort=True
        )
    ],
    ignore_index=True,
)

assert len(allocated) == len(lines) == 19
assert not allocated.duplicated(
    ["order_id", "line_id"]
).any()

assert int(
    allocated["allocated_order_discount_vnd"].sum()
) == 116003

assert int(allocated["net_line_vnd"].sum()) == 1160997

print(allocated[[
    "order_id", "line_id",
    "gross_line_vnd",
    "allocation_base_vnd",
    "floor_order_discount_vnd",
    "remainder_numerator",
    "allocated_order_discount_vnd",
    "net_line_vnd",
]].to_string(index=False))
~~~

Ở ví dụ, `D=0`, `B=0` của O107 được xử lý an toàn; không có phép chia cho 0.

## 21. Golden tests: khóa kết quả từng line và từng order

Để tránh một refactor đổi tie-break hoặc cách làm tròn mà không ai phát hiện, dùng **golden expected allocations**.

### 21.1. Kỳ vọng đúng 19 lines

~~~python
expected_allocations = {
    "O101-A": 9601,
    "O101-B": 6400,
    "O101-C": 4000,
    "O102-A": 1,
    "O102-B": 0,
    "O102-C": 0,
    "O103-A": 18751,
    "O103-B": 0,
    "O103-C": 6250,
    "O104-A": 49999,
    "O104-B": 0,
    "O104-C": 0,
    "O105-A": 0,
    "O105-B": 4000,
    "O105-C": 6001,
    "O106-A": 7333,
    "O106-B": 3667,
    "O107-A": 0,
    "O107-B": 0,
}

got_allocations = (
    allocated.set_index("line_id")[
        "allocated_order_discount_vnd"
    ].astype(int).to_dict()
)

assert got_allocations == expected_allocations
~~~

Đây là test **số học của dữ liệu giả định**, không là bằng chứng luật thuế/định khoản kế toán thật được đáp ứng.

### 21.2. Đối soát từng order với header

~~~python
check_by_order = (
    allocated.groupby("order_id")
    .agg(
        gross=("gross_line_vnd", "sum"),
        line_discounts=("line_discount_vnd", "sum"),
        eligible_base=("allocation_base_vnd", "sum"),
        alloc_discount=(
            "allocated_order_discount_vnd", "sum"
        ),
        net=("net_line_vnd", "sum"),
        line_n=("line_id", "size"),
    )
    .reset_index()
    .merge(
        orders,
        on="order_id",
        how="inner",
        validate="one_to_one",
    )
)

assert (
    check_by_order["alloc_discount"]
    == check_by_order["order_discount_vnd"]
).all()

assert (
    check_by_order["net"]
    == check_by_order["gross"]
       - check_by_order["line_discounts"]
       - check_by_order["order_discount_vnd"]
).all()

assert check_by_order["gross"].sum() == 1277000
assert check_by_order["eligible_base"].sum() == 1147000
assert check_by_order["alloc_discount"].sum() == 116003
assert check_by_order["net"].sum() == 1160997

print(check_by_order.to_string(index=False))
~~~

`validate="one_to_one"` đảm bảo **một header trên mỗi order** trong bảng đối soát. Không cộng `order_discount_vnd` lặp từ header vào từng line rồi lấy sum theo tháng.

### 21.3. Kiểm tính tất định khi đổi thứ tự input

~~~python
shuffled = lines.sample(
    frac=1, random_state=42
)

again = pd.concat(
    [
        allocate_one_order(
            group, discount_map[order_id]
        )
        for order_id, group in shuffled.groupby(
            "order_id", sort=True
        )
    ],
    ignore_index=True,
)

assert (
    again.set_index("line_id")[
        "allocated_order_discount_vnd"
    ].astype(int).to_dict()
    == expected_allocations
)

print("Deterministic allocation: PASS")
~~~

Thử nghiệm đổi thứ tự là test quan trọng: **cùng số tiền mà line nhận khác đi** khi query trả hàng khác thứ tự là lỗi **tái lập**, đặc biệt khi có refund.

## 22. Golden tests cho đầu vào lỗi và điểm biên

### 22.1. Discount lớn hơn eligible base phải bị từ chối

~~~python
o104 = lines.loc[
    lines["order_id"].eq("O104")
]

try:
    allocate_one_order(o104, 50001)
    raise AssertionError("Expected ValueError")
except ValueError as exc:
    assert "exceeds eligible base" in str(exc)

print("Over-discount blocked.")
~~~

**Đừng “sửa” bằng cách gán line shipping phần dư 1 VND**, vì shipping không eligible.

### 22.2. Eligible base bằng 0

~~~python
o107 = lines.loc[
    lines["order_id"].eq("O107")
]

good = allocate_one_order(o107, 0)

assert good[
    "allocated_order_discount_vnd"
].eq(0).all()

try:
    allocate_one_order(o107, 1)
    raise AssertionError("Expected ValueError")
except ValueError as exc:
    assert "exceeds eligible base" in str(exc)

print("Zero-base policy checked.")
~~~

Ở cài đặt hiện tại, `D>B` được kiểm trước trường hợp `B==0`; vì vậy `B=0,D=1` đi vào thông báo “exceeds eligible base”. Nếu muốn mã lỗi `ZERO_ELIGIBLE_BASE` riêng cho telemetry, đổi thứ tự kiểm tra và **viết lại test tương ứng**, không để hai đường đi không được kiểm toán.

### 22.3. Tie-break O102 đúng cùng hai base

~~~python
o102 = allocated.loc[
    allocated["order_id"].eq("O102")
].set_index("line_id")

assert o102.loc[
    "O102-A", "allocated_order_discount_vnd"
] == 1

assert o102.loc[
    "O102-B", "allocated_order_discount_vnd"
] == 0

assert o102.loc[
    "O102-C", "allocated_order_discount_vnd"
] == 0
~~~

Đây là kết quả **quy ước**: nếu đổi tie-break policy, O102-B có thể nhận 1 VND thay A; tổng order vẫn đúng. Cần lưu version khi đổi policy.

## 23. Phân bổ từ line xuống unit và xử lý một lần hoàn trả

Ví dụ unit-level ở đây **chỉ áp cho bộ chính, nơi line discounts đều bằng 0** và mỗi đơn vị trong một line có cùng đơn giá. Với line-level discounts hoặc unit prices khác nhau, phải phân rã giá trị **trước mã toàn đơn** xuống từng unit trước, rồi mới phân order allocation tương ứng; không lấy một đơn giá chung không tồn tại.

### 23.1. Sinh unit allocations tất định

~~~python
unit_rows = []

for row in allocated.itertuples(index=False):
    qty = int(row.quantity)
    disc = int(row.allocated_order_discount_vnd)

    each, extras = divmod(disc, qty)

    for pos in range(1, qty+1):
        unit_discount = (
            each + (1 if pos <= extras else 0)
        )
        unit_price = int(row.unit_price_vnd)

        unit_rows.append({
            "order_id": row.order_id,
            "line_id": row.line_id,
            "unit_index": pos,
            "unit_id": (
                f"{row.line_id}-{pos:02d}"
            ),
            "unit_gross_vnd": unit_price,
            "unit_order_discount_vnd": unit_discount,
            "unit_net_vnd": (
                unit_price-unit_discount
            ),
        })

units = pd.DataFrame(unit_rows)

assert units["unit_id"].is_unique

line_unit_check = (
    units.groupby(["order_id", "line_id"])
    .agg(
        unit_gross=("unit_gross_vnd", "sum"),
        unit_discount=(
            "unit_order_discount_vnd", "sum"
        ),
        unit_net=("unit_net_vnd", "sum"),
    )
    .reset_index()
)

for row in allocated.itertuples(index=False):
    one = line_unit_check.loc[
        line_unit_check["line_id"].eq(row.line_id)
    ].iloc[0]

    assert one["unit_gross"] == row.gross_line_vnd
    assert one["unit_discount"] == (
        row.allocated_order_discount_vnd
    )
    assert one["unit_net"] == row.net_line_vnd
~~~

### 23.2. Kiểm chính xác năm units O106

~~~python
expected_o106_units = {
    "O106-A-01": (3667, 95333),
    "O106-A-02": (3666, 95334),
    "O106-B-01": (1223, 31777),
    "O106-B-02": (1222, 31778),
    "O106-B-03": (1222, 31778),
}

actual_o106 = units.loc[
    units["order_id"].eq("O106")
].set_index("unit_id")

for unit_id, (disc, net) in expected_o106_units.items():
    assert actual_o106.loc[
        unit_id, "unit_order_discount_vnd"
    ] == disc
    assert actual_o106.loc[
        unit_id, "unit_net_vnd"
    ] == net

assert actual_o106["unit_net_vnd"].sum() == 286000

print(actual_o106.to_string())
~~~

### 23.3. Một item hoàn trả: giữ allocation gốc

~~~python
refund_item = units.loc[
    units["unit_id"].eq("O106-A-01")
].iloc[0]

returned_gross = int(
    refund_item["unit_gross_vnd"]
)

reversed_discount = int(
    refund_item["unit_order_discount_vnd"]
)

refund_before_tax_fees = int(
    refund_item["unit_net_vnd"]
)

assert returned_gross == 99000
assert reversed_discount == 3667
assert refund_before_tax_fees == 95333

original_o106_net = 286000
remaining_o106_net = (
    original_o106_net-refund_before_tax_fees
)

assert remaining_o106_net == 190667

# Toàn bộ 7 đơn còn lại theo một mô phỏng refund:
remaining_all_orders_net = (
    1160997-refund_before_tax_fees
)
assert remaining_all_orders_net == 1065664
~~~

Giá trị hoàn trong code là **phần net hàng trước thuế/phí và điều kiện trả lại**. Refund thực tế có thể gồm/không gồm phí vận chuyển, thuế, phí dịch vụ, phí hủy, voucher reversal và chính sách trả hàng. Phải do payment/order state machine và quy định hợp lệ quyết định; analytics không tự phát lệnh refund bằng con số ví dụ.

**Đừng ghi đè order O106 thành giá trị gốc mới:** sổ giao dịch nên lưu order allocation bất biến và **một sự kiện refund/reversal tham chiếu unit_id**. Khi cần tính net after returns, cộng các bút toán theo dấu đúng kỳ/as-of.

## 24. Một phương án dùng Decimal khi có tiền thập phân đầu vào

Nếu đơn giá nguồn là chuỗi thập phân như `"19.99"` USD, nên dùng `Decimal` trước khi chuyển thành **cents**. Ví dụ độc lập với VND:

~~~python
from decimal import Decimal, ROUND_HALF_UP


def usd_to_cents(value_text):
    amount = Decimal(value_text)

    cents = (
        amount * Decimal("100")
    ).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP,
    )

    return int(cents)


assert usd_to_cents("19.99") == 1999
assert usd_to_cents("0.01") == 1
assert usd_to_cents("10.00") == 1000
~~~

Phép biến đổi giả định **chuỗi là số USD chuẩn** và rounding half-up được policy cho phép. Nếu nguồn có **precision lớn hơn currency minor unit**, không tự làm tròn mỗi unit trước khi nhân quantity nếu hợp đồng yêu cầu tính theo precision lớn rồi làm tròn ở cấp line. Cần khóa **thứ tự phép tính và currency metadata** trước khi chuyển.

**Sai dễ gặp:** `float("19.99")*100` có thể biểu diễn không chính xác; dùng `int(...) `có thể cắt xuống 1998 trong những giá trị biên. Decimal từ chuỗi hoặc integer minor units bảo đảm tái lập tốt hơn.

## 25. SQL PostgreSQL — phân bổ bằng FLOOR, MOD và window functions

Giả định có **hai bảng đã được QA**:

- `analytics.order_headers_clean`: một hàng mỗi `order_id` và `order_discount_vnd` nguyên, currency chuẩn.
- `analytics.order_lines_clean`: một hàng mỗi `(order_id,line_id)`, `quantity, unit_price_vnd, line_discount_vnd, eligible_order_discount` đúng contract.

Đây là **SQL minh họa**, không khẳng định đây là tên bảng trong hệ thống thật. Nó giả định các ràng buộc mục 4 được kiểm trước khi chạy. Dùng `NUMERIC` cho phép nhân để tránh overflow nếu giá trị lớn; nếu hệ dữ liệu có `DECIMAL` nhỏ hơn precision cần thiết, cũng có thể overflow/truncate.

### 25.1. Tính basis, quotient và remainder theo order

~~~sql
WITH raw_lines AS (
    SELECT
        l.order_id,
        l.line_id,
        l.quantity::numeric AS quantity,
        l.unit_price_vnd::numeric AS unit_price_vnd,
        l.line_discount_vnd::numeric AS line_discount_vnd,
        l.eligible_order_discount,
        (
            l.quantity::numeric
            * l.unit_price_vnd::numeric
        ) AS gross_line_vnd
    FROM analytics.order_lines_clean l
),
line_values AS (
    SELECT
        *,
        gross_line_vnd-line_discount_vnd
            AS pre_order_net_vnd
    FROM raw_lines
),
line_basis AS (
    SELECT
        *,
        CASE
            WHEN eligible_order_discount IS TRUE
            THEN pre_order_net_vnd
            ELSE 0::numeric
        END AS allocation_base_vnd
    FROM line_values
),
with_header AS (
    SELECT
        l.*,
        h.order_discount_vnd::numeric
            AS order_discount_vnd,

        SUM(l.allocation_base_vnd) OVER (
            PARTITION BY l.order_id
        ) AS eligible_base_total_vnd
    FROM line_basis l
    JOIN analytics.order_headers_clean h
      ON h.order_id = l.order_id
),
quotients AS (
    SELECT
        *,
        CASE
            WHEN eligible_base_total_vnd > 0
            THEN FLOOR(
                order_discount_vnd
                * allocation_base_vnd
                / eligible_base_total_vnd
            )
            ELSE 0::numeric
        END AS floor_discount_vnd,

        CASE
            WHEN eligible_base_total_vnd > 0
            THEN MOD(
                order_discount_vnd
                * allocation_base_vnd,
                eligible_base_total_vnd
            )
            ELSE 0::numeric
        END AS remainder_num
    FROM with_header
),
ranked AS (
    SELECT
        *,
        SUM(floor_discount_vnd) OVER (
            PARTITION BY order_id
        ) AS sum_floor_vnd,

        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE
                    WHEN allocation_base_vnd > 0
                    THEN 0 ELSE 1
                END,
                remainder_num DESC,
                line_id ASC
        ) AS remainder_rank
    FROM quotients
),
allocated AS (
    SELECT
        *,
        floor_discount_vnd
        + CASE
            WHEN allocation_base_vnd > 0
             AND remainder_rank <= (
                 order_discount_vnd-sum_floor_vnd
             )
            THEN 1::numeric
            ELSE 0::numeric
          END AS allocated_order_discount_vnd
    FROM ranked
)
SELECT
    order_id,
    line_id,
    gross_line_vnd,
    line_discount_vnd,
    pre_order_net_vnd,
    allocation_base_vnd,
    floor_discount_vnd,
    remainder_num,
    remainder_rank,
    allocated_order_discount_vnd,
    (
        pre_order_net_vnd
        - allocated_order_discount_vnd
    ) AS net_line_vnd
FROM allocated
ORDER BY order_id, line_id;
~~~

**Điểm quan trọng:**

- `SUM(allocation_base) OVER(PARTITION BY order_id)` giữ đúng mẫu số của từng đơn.
- `FLOOR(D×base/B)` và `MOD(D×base,B)` sử dụng phép toán số chính xác nếu input đã là số nguyên minor units.
- `ROW_NUMBER` chọn phần dư lớn nhất, rồi tie-break `line_id`.
- Dòng có base 0 xếp sau và không được cộng 1.
- **Không chạy trên headers bị trùng hoặc line invalid**; join sẽ fanout và làm hỏng cả basis.
- Cần khóa currency và promotion stacking version; query này **không tự gắn VAT/refund**.
- `NUMERIC` có thể lớn; trong production cần kiểm hiệu năng và giới hạn precision theo database.

### 25.2. Kiểm lỗi đầu vào trước SQL phân bổ

Trước khi chạy query, kiểm bằng SQL hoặc validation pipeline:

~~~sql
-- 1. Header bị trùng ID?
SELECT order_id, COUNT(*) AS n
FROM analytics.order_headers_clean
GROUP BY order_id
HAVING COUNT(*) <> 1;

-- 2. Line bị trùng trong cùng order?
SELECT order_id, line_id, COUNT(*) AS n
FROM analytics.order_lines_clean
GROUP BY order_id, line_id
HAVING COUNT(*) <> 1;

-- 3. Dòng có giá/SL/discount không hợp lệ?
SELECT *
FROM analytics.order_lines_clean
WHERE quantity <= 0
   OR unit_price_vnd < 0
   OR line_discount_vnd < 0
   OR line_discount_vnd >
      quantity::numeric * unit_price_vnd::numeric;
~~~

Đây là **ba truy vấn kiểm tra riêng**, không phải một query thực thi duy nhất. Mỗi query lý tưởng trả **0 dòng** với source sạch. Thêm kiểm `D <= SUM(eligible base per order)`, order currency không trộn và mọi line có header tương ứng. Nếu dữ liệu thật chứa returns âm trong cùng line table, phải phân biệt record types trước khi áp ràng buộc trên **sale original lines**.

## 26. SQL đối soát đúng một header một order

Sau khi tạo bảng/view `analytics.order_line_allocations_v1` từ logic SQL đã kiểm (giả định được materialize), có thể kiểm:

~~~sql
WITH per_order AS (
    SELECT
        order_id,
        SUM(pre_order_net_vnd) AS pre_order_total,
        SUM(allocated_order_discount_vnd)
            AS discount_allocated,
        SUM(net_line_vnd) AS net_total
    FROM analytics.order_line_allocations_v1
    GROUP BY order_id
)
SELECT
    p.order_id,
    p.pre_order_total,
    p.discount_allocated,
    h.order_discount_vnd,
    p.net_total
FROM per_order p
JOIN analytics.order_headers_clean h
  ON h.order_id = p.order_id
WHERE p.discount_allocated
          <> h.order_discount_vnd
   OR p.net_total
          <> p.pre_order_total-h.order_discount_vnd;
~~~

Trong môi trường đã materialize đúng, query trả **0 dòng lỗi**. View/materialization ở ví dụ phải giữ nguyên các trường `pre_order_net_vnd`, `allocated_order_discount_vnd` và `net_line_vnd` từ SELECT mục 25; nếu đổi schema thì cần cập nhật truy vấn kiểm tương ứng.

Không chỉ kiểm tổng toàn tháng. Một tháng có hai order sai ngược dấu vẫn có thể **tổng discount đúng** nhưng booking/refund từng order sai.

## 27. Data QA và những lỗi logic thường ẩn sau tổng đúng

| Kiểm tra | Quy tắc | Ví dụ lỗi |
|---|---|---|
| Order header unique | 1 `order_id` / effective version | Join fanout giảm giá |
| Line key unique | 1 `(order_id,line_id)` | Cộng SKU trùng |
| Currency | Cùng minor unit mỗi order | USD cents trộn VND |
| Quantity/price | Positive qty, nonnegative price | Negative gross không được xử lý |
| Line discount cap | \(0\le\ell_i\le g_i\) | Line net âm |
| Eligible basis | \(b_i=0\) nếu excluded | Shipping bị nhận coupon |
| Order discount cap | \(0\le D\le B\) | Voucher tràn sang line phí |
| Exact residual | \(R=D-\sum floor\) nguyên không âm | Float rounding làm sai R |
| Deterministic tie-break | Remainder DESC + line ID ASC | Re-run đổi line nhận 1 VND |
| Line cap | \(0\le d_i\le b_i\) | Net line âm |
| Order conservation | \(\sum d_i=D\) | Thiếu/thừa 1 VND |
| Payment conservation | \(\sum n_i=\sum p_i-D\) | Sai giá trị còn lại |
| Zero/NA | Không chia khi eligible base=0 | NaN bị tự đổi 0 trong order có D>0 |
| Multiple promo stacking | Thứ tự, source, base rõ | Mã 2 dùng sai gross |
| Return references | Refund tham chiếu unit/line gốc | Hoàn lại coupon khác |
| Tax policy | Tax base/rate/rounding rõ | Chênh line tax vs invoice tax |
| Fees & deposits | Không nhầm revenue/tender | Gift card bị trừ đôi |
| History/version | Algorithm/promo version, as-of | Reprocess thay lịch sử |
| Reconciliation | Header, line, unit, journal cùng khớp | Tổng tháng khớp, đơn sai |

### 27.1. Vì sao cần cả kiểm không âm lẫn kiểm tổng?

Có thể có một allocation sai như:

- Dòng A nhận giảm **150.001 VND** dù base 150.000.
- Dòng C nhận **−125.000 VND**.
- Tổng giảm vẫn có thể đúng \(25.001\) VND.

Tổng sum bằng D **không đủ**. Cần kiểm **0≤allocation≤base**, đúng eligibility, đúng hàng, đúng currency và đúng version.

### 27.2. Chênh 1 VND nhỏ về tiền nhưng lớn về dữ liệu

Một chênh một đơn chỉ 1 VND có thể:

- Làm fail đối soát payment/settlement tự động.
- Dẫn tới refund sai khi hàng được trả.
- Làm báo cáo SKU phân bổ khác nhau giữa các job.
- Gây ra số công nợ hoặc tax mismatch lặp lại nhiều triệu giao dịch.
- Khiến tái lập dữ liệu lịch sử bất khả nếu tie-break không ổn định.

Do đó **không đặt ngưỡng bỏ qua chênh nhỏ** ở bất biến số học. Có thể đặt materiality thresholds cho business analysis, **không** cho conservation từng giao dịch trong currency minor units.

## 28. Kiến trúc dữ liệu tối thiểu để audit giảm giá

~~~mermaid
flowchart TD
    A["Order header: approved D, currency, promo policy"] --> C["Validation: đúng order & eligible bases"]
    B["Order lines: gross, quantity, line discounts, eligibility"] --> C
    C --> D{"0 <= D <= sum eligible base?"}
    D -->|Không| E["Quarantine / promotion-engine resolution"]
    D -->|Có| F["Largest remainder, deterministic tie-break"]
    F --> G["Allocated discount + net line, version"]
    G --> H["Unit allocation nếu cần partial return"]
    H --> I["Refund/reversal tham chiếu unit gốc"]
    G --> J["Order/line/unit/ledger reconciliation"]
    I --> J
    J --> K["Sales analytics, SKU margin, discount dashboard"]
~~~

### 28.1. Những trường nên lưu khi materialize phân bổ

- `order_id`, `line_id`, `currency`, `order_version`.
- `promotion_id` hoặc `order_discount_component_id` nếu có nhiều voucher.
- `gross_line_minor`, `line_discount_minor`, `pre_order_net_minor`.
- `allocation_base_minor`, `eligible_flag` và eligibility_rule_version.
- `approved_order_discount_minor` tại header.
- `floor_allocation_minor`, `remainder_numerator`, `remainder_rank`.
- `allocated_order_discount_minor`, `net_line_minor`.
- `rounding_method=largest_remainder`, `tie_break_version`.
- `created_at`, `snapshot/as_of`, `pipeline_run_id`.
- Refund link tới **original order_line/unit allocation** và state version.

Không nhất thiết lưu mọi trường trung gian mãi mãi nếu có khả năng audit/reproduce từ nguồn immutable, nhưng **các input, logic/version và kết quả tài chính phải truy vết được**.

### 28.2. Phân biệt batch backfill và online checkout

Nếu checkout engine và analytics pipeline dùng hai thuật toán khác nhau:

- Có thể hiển thị giá từng line khác với hóa đơn.
- Refund service dùng một discount khác analytics.
- Báo cáo ngày hôm nay không khớp settlement ngày trước.

Nên có **source-of-truth allocation contract** dùng chung hoặc có test bảo đảm hai implementation tương đương. Analytics không được lặng lẽ “tính lại chuẩn hơn” một allocation đã lưu để sửa số kế toán mà không có adjustment event.

## 29. Dashboard, thông báo sự cố và memo

### 29.1. Dashboard nội bộ nên trả lời được

| Câu hỏi | Metric cần có | Cảnh báo |
|---|---|---|
| Tổng giảm giá cấp đơn tháng này? | `SUM(approved_order_discount_minor)` **ở header** | Tránh join fanout |
| Tổng giảm theo SKU? | `SUM(allocated_order_discount_minor)` **ở line** | Eligibility và tie-break ảnh hưởng SKU |
| Net after discounts? | `SUM(pre_order_net)-SUM(allocated)` | Chưa mặc nhiên là recognized revenue |
| Có order mismatch? | Count và danh sách `Σline_discount_alloc != header_discount` | Mục tiêu **0 order** |
| Có line net âm? | Count `allocated > base` | Mục tiêu 0; cần investigation |
| Có discount ở line excluded? | Count `eligible=false AND allocated!=0` | Mục tiêu 0 |
| Zero eligible base với D>0? | Count order invalid | Quarantine, không tự cap |
| Bao nhiêu đơn cần làm tròn? | Count `R_o>0` | Phải có version/tie-break |
| Refund mapping còn khớp? | Unit gross/discount/net và refund references | Không recompute lịch sử |
| Mức giảm theo eligible base? | `SUM(discount)/SUM(eligible_base)` trong scope | Phân biệt weighted và avg rate |

### 29.2. Memo mẫu cho người ra quyết định

> Trong **7 đơn hàng mô phỏng, 19 dòng**, tổng giá trị các thành phần trước giảm là **1.277.000 VND**. Mã giảm toàn đơn được chấp nhận có tổng **116.003 VND**; sau phân bổ về dòng theo **eligible base và phương pháp largest remainder**, tổng phần còn lại là **1.160.997 VND**. Hệ thống giữ bất biến giảm giá cấp header bằng tổng giảm đã phân về line **cho từng đơn**, không chỉ tổng kỳ. Ở O101, việc làm tròn từng dòng độc lập gây thiếu 1 VND; phần dư lớn nhất thuộc dòng O101-A nên phân bổ cuối là **9.601/6.400/4.000 VND**, tổng đúng **20.001 VND**. Ở O103, sản phẩm không eligible và ở O104, phí vận chuyển/dịch vụ không nhận voucher merchandise. Khi hoàn trả một bộ thiết bị O106-A-01, giá trị hàng trước thuế/phí dự kiến theo allocation gốc là **95.333 VND**; không chia lại ưu đãi của các dòng còn lại. Cần lưu algorithm version và tie-break, đối soát order/line/unit/refund cùng hệ thống thuế/kế toán đã phê duyệt. Đây là số liệu kỹ thuật **mô phỏng**, không kết luận giảm giá làm tăng đơn hoặc doanh thu.

Memo tốt **không dùng** “doanh thu tăng/giảm do khuyến mãi” khi chỉ có bảng phân bổ tiền. Muốn biết ưu đãi có làm thay đổi chuyển đổi hoặc lợi nhuận, cần phân tích hành vi/chính sách và thiết kế thử nghiệm riêng.

## 30. Hai tầng làm tròn không luôn tương đương phân bổ trực tiếp tới từng unit

Đây là một tình huống tinh tế khi một dòng chứa nhiều đơn vị hàng. Có **hai thiết kế**:

1. **Line-first (bài đang dùng):** phân mã cấp đơn vào **dòng**, bảo toàn chính xác line allocation; sau đó chia từng line discount cho units của dòng.
2. **Unit-first:** coi mọi đơn vị trong order là đối tượng phân bổ gốc, rồi cộng unit discounts trở lại line.

Hai cách đều có thể bảo toàn **tổng D** nhưng **khác 1 VND ở line/SKU**, vì làm tròn xảy ra ở **hai phân hoạch khác nhau**.

### 30.1. Đối chiếu O106

O106 có hai bộ thiết bị giá 99.000 VND/đơn vị và ba phụ kiện giá 33.000 VND/đơn vị; tổng eligible base **297.000**, discount **11.000**.

**Line-first, đã tính ở trên:**

- Line A tổng discount **7.333** → units **[3.667, 3.666]**.
- Line B tổng discount **3.667** → units **[1.223, 1.222, 1.222]**.
- Tổng **11.000 VND**.

**Unit-first, nếu áp trực tiếp lên cả 5 units trong một danh sách:**

\[
q_{\mathrm{kit\,unit}}=11.000\times\frac{99.000}{297.000}
=3.666,\overline 6,
\]

\[
q_{\mathrm{accessory\,unit}}=11.000\times\frac{33.000}{297.000}
=1.222,\overline2.
\]

Floor của năm unit = \(2\times3.666+3\times1.222=10.998\). Còn **2 VND**, cả hai kit có phần dư lớn nhất và cùng nhận thêm 1:

- Kit units: **[3.667, 3.667]** → line A tổng **7.334**.
- Accessory units: **[1.222, 1.222, 1.222]** → line B tổng **3.666**.
- Tổng vẫn **11.000 VND**.

| Cách | Line A | Line B | Tổng discount order |
|---|---:|---:|---:|
| **Line-first** | **7.333** | **3.667** | 11.000 |
| **Unit-first** | **7.334** | **3.666** | 11.000 |

Vậy **phân bổ theo một grain trước** là một phần của **business contract**. Không được vừa lưu line-first vào hóa đơn, vừa cho refund service tính lại unit-first rồi đòi tổng theo line giống nhau. Nếu yêu cầu ưu tiên tax/invoice line, line-first có lý do; nếu sản phẩm được lưu theo serial/unit từ đầu, unit-first cũng có thể là một thiết kế hợp lệ, miễn xác định rõ và kiểm đúng policy.

### 30.2. Một bài kiểm đơn giản cho unit-first

Không cần viết lại whole engine: chỉ cần nhận ra khi chia 11.000 VND theo vector giá đơn vị:

\[
[99.000,99.000,33.000,33.000,33.000],
\]

với denominator 297.000, sẽ có **hai unit kit nhận phần dư thêm**, khác với line-first. Đây là **khác biệt do nơi áp dụng rounding**, không phải do tính sai ở một trong hai thuật toán.

## 31. Nhiều mã giảm và nguồn tài trợ có thể cần hai lớp đối soát

Trong thương mại điện tử hoặc nền tảng thuê, một đơn có thể nhận:

- Giảm riêng dòng do người bán.
- Giảm toàn đơn do chiến dịch của nền tảng.
- Mã được một đối tác đồng tài trợ.
- Miễn phí vận chuyển.
- Điểm thưởng/credit.
- Gift card hoặc voucher dạng **phương tiện thanh toán**.
- Điều chỉnh thủ công sau checkout.

Không tự gộp chúng thành một trường `discount_vnd` nếu có **nguồn tài trợ, thuế, điều kiện hoặc thời điểm ghi nhận** khác nhau.

### 31.1. Ma trận loại khuyến mãi

| Khoản | Có thể giảm amount trên line? | Cần định nghĩa riêng |
|---|---|---|
| Product markdown | Có thể là giá bán/thuê đã thay | List price so sale price, audit |
| Line coupon | Giảm chỉ line eligible | Áp trước/sau các mã |
| Order coupon | Cần phân tới eligible lines | Pro-rata và largest remainder |
| Shipping subsidy | Không nhất thiết giảm merchandise | Loại phí, nguồn tài trợ |
| Seller reimbursement | Có thể là receivable/settlement | Funding arrangement |
| Platform promotion | Có thể giảm khoản khách thanh toán | Ai chịu chi phí/ghi sổ? |
| Gift card redemption | Thường cần phân biệt **tender/liability** | Không double-count như discount |
| Deposit/hold | Không tự là revenue/discount | Refund và trạng thái hợp đồng |
| Refund | Bút toán điều chỉnh của giao dịch gốc | Giữ original allocation |

**Không có mô hình accounting duy nhất đúng cho mọi chương trình**; cần tuân theo hợp đồng và quy tắc kế toán/thuế áp dụng. Tài liệu này là hướng dẫn phân bổ phục vụ analytics, không phải quy trình định khoản đã được phê duyệt.

### 31.2. Phân bổ theo discount component

Nếu order có nhiều coupon, schema gợi ý:

| order_id | discount_component_id | funding_source | approved_amount_minor |
|---|---|---|---:|
| S02 | CODE_A | seller | 15.000 |
| S02 | CODE_B | platform | 5.000 |

Đây là **ví dụ S02 độc lập**, không thuộc 7 đơn. Mỗi component cần:

1. Eligibility riêng.
2. Cơ sở sau các component trước theo stacking rule.
3. Tổng giảm cấp component theo header.
4. Allocation xuống line.
5. Tổng tất cả component discounts không vượt dòng còn lại hợp lệ.
6. Khi refund, chỉ đảo các component thực sự phân cho returned units.
7. Đối soát chi phí tài trợ giữa seller/platform như một bài toán tiếp theo, không gộp tùy tiện vào net revenue.

Một dòng có thể có discount component A=10.000, component B=5.000, nhưng không được làm `SUM(header code A + header code B)` trên line table đã join 3 dòng rồi coi là tổng chi phí khuyến mãi.

## 32. Đối soát refund và thời điểm ghi nhận doanh thu

### 32.1. Ba sự kiện không phải một

Một hành trình giả định:

1. **Đặt và thanh toán O106:** giá trị các line sau giảm **286.000 VND** trong ví dụ.
2. **Trả lại 1 bộ thiết bị O106-A-01:** phần hàng net theo original allocation **95.333 VND**.
3. **Bút toán điều chỉnh/refund:** ghi giảm khoản phù hợp ở đúng kỳ và theo state, không làm biến mất giao dịch đã thu.

Nếu hệ thống báo **gross bookings** theo ngày đặt và **net recognized revenue** theo ngày hoàn thành dịch vụ, hai metric có thể khác cả **giá trị lẫn thời điểm**. Đừng tự lấy `SUM(net_line_vnd)` làm revenue được ghi nhận theo chuẩn kế toán tại ngày checkout.

### 32.2. Ledger adjustments thay vì ghi đè order lines

Một bảng điều chỉnh mô phỏng có thể gồm:

| adjustment_id | order_id | unit_id | refund_net_before_tax_vnd | Dấu ảnh hưởng tới net order |
|---|---|---|---:|---|
| REF001 | O106 | O106-A-01 | 95.333 | **−95.333 VND** |

Nếu chỉ có REF001 trong bộ 7 đơn, net của các thành phần giả định **sau phần refund hàng trước thuế/phí** là:

\[
1.160.997-95.333=\boxed{1.065.664\text{ VND}}.
\]

Đây là **tình huống thêm adjustment**, không thay kết quả gốc 7 đơn, và không mặc nhiên là tiền thực trả qua gateway.

### 32.3. Coupon minimum basket và hoàn một phần

Một coupon có thể yêu cầu giỏ hàng đạt **giá trị tối thiểu**. Sau return, order có thể không còn đạt điều kiện. Khi đó policy có thể quy định:

- Giữ ưu đãi trên hàng được giữ;
- Thu hồi một phần toàn đơn;
- Thu phí/điều chỉnh số hoàn;
- Áp khác với dịch vụ đang dùng dở hoặc hàng đã giao.

Phải lưu **quy tắc chính sách được đồng ý**, ngày hiệu lực và kết quả adjustment; không tự suy từ largest remainder rằng cần thu lại voucher hoặc khách được hoàn bao nhiêu. **Phân bổ và quyền được hoàn tiền là hai vấn đề liên quan nhưng không trùng nhau.**

## 33. Đánh giá hiệu quả khuyến mãi không chỉ từ amount đã phân bổ

Bài toán phân bổ chính xác cho biết **một khoản giảm đã được phân đi đâu**. Nó không trả lời:

- Nếu không có voucher, bao nhiêu khách vẫn thuê?
- Voucher có làm tăng số đơn xác nhận hay chỉ giảm giá các đơn vốn sẽ đặt?
- Doanh thu sau giảm có đủ bù logistics, khấu hao thiết bị và phí dịch vụ?
- Chương trình làm tăng booking của khách mới hay đơn lặp của khách cũ?
- Dòng hàng được giảm nhiều hơn có bán chạy vì giảm giá hay vì nhu cầu mùa vụ?
- Có cannibalization giữa các nhóm hàng/kênh hay không?
- Tác động có bền sau kỳ ưu đãi, ảnh hưởng retention và margin như thế nào?

Để trả lời, cần thêm dữ liệu và giả định đúng.

### 33.1. Một thiết kế A/B đơn giản

Giả thuyết: “Cung cấp mã giảm **một khoản cố định trên đơn eligible** cho nhóm khách được chọn làm tăng tỷ lệ confirmed bookings mà không làm giảm contribution margin trên mỗi eligible user quá mức.”

Thiết kế minh họa:

1. **Unit randomization:** `user_id` đủ điều kiện trước khi biết outcome, assignment cố định.
2. **Treatment:** được cấp mã voucher rõ ràng theo rule đã thống nhất.
3. **Control:** không được cấp mã mới, các điều kiện khác cố giữ tương đương.
4. **Primary:** xác suất có confirmed booking trong horizon đủ trưởng thành, trên **mọi user được gán** (ITT).
5. **Secondary:** số đơn/eligible user, gross merchandise amount, net of discounts, repeat booking.
6. **Guardrails:** contribution margin, canceled/refunded bookings, hỗ trợ khách, fairness, frequency và spam.
7. **Định nghĩa chi phí ưu đãi:** theo approved discount và nguồn tài trợ; không đếm coupon “được phát nhưng không sử dụng” như đã được redeem.
8. **Power/MDE:** tính theo conversion baseline và unit độc lập, không xem line items cùng user là độc lập.
9. **Analysis:** intention-to-treat; không lọc primary chỉ những người **đã redeem voucher**, vì redeem là hành vi sau assignment.
10. **Kết luận:** ước lượng tác động của **được cấp voucher** trong điều kiện thử nghiệm, không phải hiệu quả của **một đồng discount phân cho dòng A**.

Nếu không randomize được, cần causal design có giả định phù hợp và sensitivity; so user dùng voucher với user không dùng thường có **selection bias** vì người có nhu cầu cao dễ áp voucher hơn.

### 33.2. Metric theo tầng

| Tầng | Chỉ số | Câu hỏi |
|---|---|---|
| **Cơ học tiền tệ** | D vs sum allocated D | Thuật toán có bảo toàn tiền không? |
| **Bán hàng** | Gross, net of discounts, eligible value | Chi phí ưu đãi phân vào đâu? |
| **Vận hành** | Refund, cancellation, settlement mismatch | Có tiền lệch hoặc lỗi hoàn trả? |
| **Phân khúc** | Discount by product/category/cohort | Nhóm nào *được phân* giảm nhiều? |
| **Dự báo** | Promo cost forecast, redemption propensity | Cần dữ liệu lịch sử và backtest |
| **Nhân quả** | Incremental confirmed bookings, margin/user | Phải có experiment/design |

**Lưu ý:** nhìn thấy một category nhận nhiều discount là **một mô tả đã tính theo giá trị dòng và eligibility**, không phải category đó “được khuyến mãi nhiều nên khách mua nhiều hơn” theo nghĩa tác động nhân quả.

## 34. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Chia discount theo số dòng, không theo eligible value | Dòng rẻ/đắt bị chia thiếu hợp lý | Pro-rata theo contract |
| Dùng gross cả shipping cho coupon hàng | Discount tràn vào phí excluded | Eligibility rõ theo line |
| Dùng gross trước line discount khi stacking yêu cầu sau | Sai tỷ trọng | Pre-order-net basis |
| `ROUND(D*b/B)` độc lập mỗi dòng | Có thể thiếu/thừa VND | Floor + largest remainder |
| Luôn dồn phần lẻ vào dòng cuối | Phụ thuộc ORDER BY | Sort remainder và tie-break |
| Dùng float để xếp phần dư | Kết quả 1 VND thiếu ổn định | `divmod`/DECIMAL exact |
| Không lưu tie-break/version | Reprocess đổi SKU net | Stable line ID và algorithm version |
| Eligible=true nhưng base 0 vẫn nhận 1 VND | Net line âm | Chỉ dòng có base>0 |
| Không check giảm giá ≤ eligible base | Voucher tràn đơn | Quarantine hoặc promotion cap đã duyệt |
| B=0,D>0 bị chia cho 0 | NaN/inf đi vào tiền | Validation trước chia |
| Discount=0 nhưng still rank/fill sai | Sinh giảm giả | Return zeros |
| Tổng tháng bằng nhau nên bỏ check từng order | Sai đơn bù trừ nhau | Per-order conservation |
| SUM(header_discount) sau join lines | Đếm mỗi coupon nhiều lần | Header grain, allocated line grain |
| Một SKU xuất hiện hai line bị tự gộp trước khi chia | Mất ID hoàn tiền | Line_id identity, không group sai |
| Một order có nhiều header versions | Join fanout/misprice | Chọn effective header version |
| Phân bổ trực tiếp units khi invoice dùng line-first | Khác line allocation 1 VND | Khóa allocation grain |
| Unit refund chia giá trị line thành số thập phân VND | Refund không khả thi | Unit-level largest remainder |
| Khi return tính lại mã cho hàng còn lại | Đổi lịch sử SKU | Giữ original allocation, adjustment riêng |
| Dùng line net làm recognized revenue luôn | Bỏ qua fulfillment/refund/tax | Kế toán recognition policy |
| Gift card bị tính vừa giảm giá vừa payment | Double count | Separate discount and tender |
| Deposit được coi là revenue | Sai bản chất nghĩa vụ | Policy liabilities |
| Vat line vs invoice rounding bị bỏ qua | Lệch hóa đơn | Tax rounding scope và reconciliation |
| Đổi tất cả currency sang 2 decimals | JPY/VND/FX sai | Minor-unit metadata |
| Không kiểm amount âm/overflow | Net âm, silent truncation | Numeric validation và NUMERIC |
| Xóa refund event khỏi lịch sử order | Mất audit trail | Immutable original + adjustments |
| Thêm line discount vào numerator hai lần | Net bị trừ đôi | Component IDs và stacking order |
| Promo cap áp trong analytics mà không ghi nhận | Khác checkout/payment truth | Source-approved cap and version |
| Chỉ dùng aggregate mean/weighted rate không nêu basis | So sai discount rates | Tử/mẫu theo grain rõ |
| Một line nhận giảm > eligible base dù total đúng | Ghi giá âm | Check per-line cap |
| “Giảm giá tạo thêm doanh thu” từ bảng phân bổ | Causal overclaim | A/B hoặc causal design |
| Lọc A/B chỉ người đã dùng voucher | Post-treatment selection | ITT theo random assignment |
| Tính 1 VND mismatch là không đáng kể rồi bỏ qua | Reconciliation fail | Exact minor-unit invariants |

## 35. Bài tập thực hành

### Đề bài

Dùng **bộ 7 đơn/19 dòng** ở mục 7; các tình huống S01, S02, thuế giả định và A/B là **ví dụ riêng**, không cộng vào bộ 7 đơn. Hãy ghi rõ **order_id, line_id, điều kiện eligible, đơn vị VND và quy tắc làm tròn**. Nếu dùng code pandas, chạy các khối theo thứ tự và đối chiếu output.

1. Phân biệt `gross_line_vnd`, `line_discount_vnd`, `pre_order_net_vnd`, `allocated_order_discount_vnd`, `net_line_vnd`.
2. Vì sao giảm giá cấp đơn không nên gán **đủ D** cho mỗi line?
3. Viết công thức cơ sở phân bổ \(b_i\) và tổng \(B_o\).
4. Tại sao một line có `eligible=True` nhưng `gross=0` không nhận VND discount?
5. Phát biểu các ràng buộc không âm, trần giảm và bảo toàn tổng.
6. Phân biệt làm tròn độc lập từng dòng với largest remainder.
7. Tính gross, eligible base và discount O101.
8. Tính quota lý thuyết theo tỷ trọng cho ba dòng O101.
9. Nếu chỉ floor các quota O101, tổng thiếu bao nhiêu VND?
10. Dòng nào nhận 1 VND dư của O101? Tính discount và net cho cả ba dòng.
11. Vì sao O102 chỉ giảm 1 VND nhưng không thể chia đều thành ba số nguyên?
12. Nếu O102-A và O102-B có phần dư bằng nhau, quy tắc nào quyết định ai nhận VND?
13. Tính từng quota và phân bổ cuối cho O102.
14. Vì sao không được lấy gross 300.000 làm cơ sở của O103?
15. Tính eligible base, allocation và net của cả ba dòng O103.
16. Nếu discount O104 tăng từ 49.999 lên 50.001 VND, phải làm gì?
17. O104 có bao nhiêu VND phí không eligible? Tổng net là bao nhiêu?
18. Giải thích O105-A có base 0 nhưng vẫn là một dòng dữ liệu hợp lệ.
19. Phân bổ 10.001 VND cho ba dòng O105 và tính net từng dòng.
20. O107 có B=0 và D=0: giải thích kết quả; điều gì xảy ra nếu D=1?
21. Tính quota dòng O106-A và O106-B trước làm tròn.
22. Tính allocation discount O106 và net từng line.
23. Phân bổ 7.333 VND giảm của O106-A cho hai units.
24. Phân bổ 3.667 VND giảm của O106-B cho ba units.
25. Nếu trả lại O106-A-01, giá trị hàng net trước thuế/phí là bao nhiêu? Phần giảm của unit hoàn là bao nhiêu?
26. Sau refund một unit ở câu 25, còn lại bao nhiêu giá trị net thuộc O106 theo ví dụ?
27. Vì sao không reallocate 11.000 VND lên hàng còn lại khi O106-A-01 được hoàn?
28. Phân biệt **line-first** với **unit-first** trong O106. Hai phương pháp cho discount line A/B thế nào?
29. Tính tổng gross, eligible base, header discount và net của toàn bộ 7 đơn.
30. Tính discount rate trên gross và trên eligible base; vì sao chúng khác?
31. Tại sao tính AOV của 7 order phải chia cho 7 chứ không phải 19?
32. Vì sao `SUM(order_discount_vnd)` trên join order_header→order_lines dễ gây double counting?
33. Với S01 riêng: tính base sau line discount và giảm cấp đơn trên hai dòng.
34. Tổng net after both discounts trong S01 là bao nhiêu?
35. Khi có hai voucher khác eligibility/funding, vì sao không nên cộng chúng rồi pro-rata một lần mặc định?
36. Với ba dòng taxable net 105 VND và thuế suất giả định 10%, chênh rounding per-line và invoice-level là bao nhiêu?
37. Nếu invoice tax 32 VND trong ví dụ câu 36, phân 32 VND cho ba dòng theo largest remainder thế nào?
38. Vì sao gift card redemption không nên tự coi là discount merchandise?
39. Currency USD "19.99" nếu lưu theo cents là bao nhiêu? Vì sao không dùng `int(float("19.99")*100)`?
40. Viết pseudocode dùng integer quotient và remainder để phân bổ một đơn.
41. Kể ít nhất năm golden/QA assertions cần có trước và sau phân bổ.
42. Nếu hai dòng cùng phần dư và database trả về thứ tự khác, làm thế nào bảo đảm tái lập?
43. Vì sao một order có refund không được bị xóa hoặc sửa âm thầm ở bảng gốc?
44. Tại sao tính VAT sau giảm cần biết **tax base, rounding scope và loại khoản mục**?
45. Nêu hai ví dụ cách một tổng discount tháng **đúng** vẫn che lỗi từng đơn.
46. Nêu sự khác nhau giữa sales net of discounts và recognized revenue.
47. Thiết kế A/B khuyến mãi: unit randomization, primary, guardrails, ITT.
48. Vì sao so người đã redeem voucher với người chưa redeem không chứng minh hiệu quả coupon?
49. Viết memo 6–8 câu trình bày tổng bộ 7 đơn, O101/O103/O106 và các kiểm soát cần có.
50. Nếu cần đổi thuật toán tie-break từ line_id ASC sang hash ổn định, cần quản trị gì?

## 36. Gợi ý tự đối chiếu và đáp án

1. Gross là quantity×unit price; line discount trừ riêng dòng; pre-order net = gross−line discount; allocated order discount là phần D cấp đơn gán cho line; net line = pre-order net−allocated D.
2. Vì D là **một số tiền duy nhất ở header**, mỗi line chỉ nhận **phần tỷ trọng**; gán toàn D cho mọi line sẽ nhân số giảm theo line count.
3. \(p_i=g_i-\ell_i,\ b_i=e_ip_i,\ B_o=\sum_{i\in o}b_i\).
4. Dòng 0 VND có allocation base 0; quota \(D×0/B=0\), không được gán 1 VND làm net âm.
5. \(0\le D\le B\), \(0\le d_i\le b_i\), \(d_i\in\mathbb Z\), \(\sum d_i=D\), \(\sum n_i=\sum p_i-D\).
6. Làm tròn từng quota độc lập có thể làm tổng khác D; largest remainder floor trước, chia đúng R đồng cho các phần dư lớn nhất.
7. O101 gross/base **250.000**, approved D **20.001 VND**.
8. Quota A **9.600,48**; B **6.400,32**; C **4.000,20 VND**.
9. Floors = 9.600+6.400+4.000=20.000, **thiếu 1 VND**.
10. O101-A có remainder 0,48 cao nhất; discount [**9.601, 6.400, 4.000**]; net [**110.399, 73.600, 46.000**], tổng **229.999**.
11. 1 VND/3 không biểu diễn bằng ba số nguyên VND bằng nhau; cần một rule cấp VND.
12. **Tie-break đã công bố**: trong bài chọn `line_id ASC`, nên A thắng B.
13. Quotas [≈0,336667; ≈0,336667; ≈0,326667], discounts [**1,0,0**], net [**100.999,101.000,98.000**].
14. O103-B 100.000 **không eligible**; denominator của voucher chỉ 150.000+50.000=**200.000**.
15. O103 discounts [**18.751,0,6.250**], net [**131.249,100.000,43.750**]; tổng **274.999 VND**.
16. Nếu D=50.001 nhưng eligible B=50.000, **không được allocation**; trả về lỗi hoặc dùng khoản giảm sau cap **đã được promotion engine hợp lệ chấp nhận**.
17. Phí excluded 12.000+3.000=**15.000 VND**; O104 net **15.001 VND**.
18. Line 0 giá hợp lệ có thể là hàng mẫu; nó có base/discount/net bằng 0 nhưng vẫn cần lưu để đối soát/fulfillment.
19. O105 discounts [**0,4.000,6.001**], net [**0,16.000,23.999**], tổng **39.999 VND**.
20. B=0,D=0 → hai dòng allocation **0**, net **15.000**. B=0,D=1 → invalid, không được chia cho 0 hoặc gán sang phí.
21. A \(11.000×198.000/297.000=7.333,\overline3\); B \(=3.666,\overline6\).
22. Discount A/B **7.333/3.667**; net **190.667/95.333**, tổng **286.000 VND**.
23. Kit units A-01/A-02 giảm [**3.667,3.666**], net [**95.333,95.334**].
24. Accessory units B-01/B-02/B-03 giảm [**1.223,1.222,1.222**], net [**31.777,31.778,31.778**].
25. O106-A-01 refund phần hàng net **95.333 VND**, tương ứng discount gốc **3.667 VND** (chưa thuế/phí).
26. O106 sau phần refund này có net còn lại \(286.000-95.333=\boxed{190.667}\) VND.
27. Vì sẽ làm đổi discount của units không hoàn, phá original invoice/refund references; nếu thu hồi voucher do chính sách thì cần adjustment riêng.
28. **Line-first:** A **7.333**, B **3.667**. **Unit-first:** A **7.334**, B **3.666**, vì hai kit units nhận phần dư trước. Cả hai tổng **11.000** nhưng policy/ledger phải chọn rõ.
29. Bộ chính gross **1.277.000**, eligible base **1.147.000**, header/allocated D **116.003**, net **1.160.997 VND**.
30. Gross discount rate \(116.003/1.277.000≈\boxed{9,084\%}\); eligible rate \(116.003/1.147.000≈\boxed{10,114\%}\). Denominators chứa/không chứa dòng excluded.
31. Grain AOV là **order**: 7 order IDs; 19 lines là đơn vị quan sát khác, chia 19 thành net/line chứ không AOV.
32. Một header D bị lặp theo số lines trong join, làm sum D phình; dùng sum D ở header hoặc sum **allocation theo line**.
33. S01 pre-order eligible base A/B = **80.000/100.000**, tổng **180.000**; D=18.001 phân [**8.000,10.001**].
34. S01 gross 200.000−line discount 20.000−order discount 18.001 = **161.999 VND**.
35. Mỗi coupon có eligibility, stack order, funding và refund semantics khác; gộp có thể phân sai line/funding và thay kết quả rounding.
36. Per-line tax 105×10%=10,5 half-up→11 cho 3 dòng =33; invoice-level 315×10%=31,5 half-up→32; chênh **1 VND**.
37. Invoice-level 32/3 =10,666… mỗi dòng, floor [10,10,10] còn 2 VND; chọn hai line đầu theo stable tie-break → [**11,11,10**].
38. Gift card thường cần theo dõi như **phương tiện thanh toán/giảm nghĩa vụ**, không mặc định giảm giá hàng; nếu vừa trừ doanh thu vừa trừ khoản thanh toán sẽ double count.
39. **1.999 cents**; float có sai số binary, `int()` cắt xuống, không phù hợp quyết định cent; dùng Decimal từ chuỗi hoặc nguyên cents.
40. Với B>0 và D<=B: cho từng line `f=(D*b)//B`, `rem=(D*b)%B`; R=D−sum f; sort rem DESC, tie line_id ASC; cộng 1 vào R dòng đầu; assert sum D và cap.
41. Ví dụ: header unique, line keys unique, qty>0, prices≥0, line discount≤gross, D≤B, currency consistent, allocated≤base, excluded lines discount0, sum allocation = D, sum net = sum pre_order net−D, deterministic on shuffle.
42. Sort **remainder numerator DESC rồi stable_line_id ASC**, lưu tie-break version; không dựa vào input order từ database.
43. Refund là điều chỉnh có thời điểm và tham chiếu gốc; xóa/overwrite mất audit trail, làm thay đổi báo cáo lịch sử và refund của các unit còn lại.
44. Taxability có thể khác theo loại hàng/phí; line vs invoice rounding có thể lệch 1 VND, nên phải theo tax rules/rounding scope hợp lệ thay vì áp chung.
45. Ví dụ order A thiếu 1 VND và order B thừa 1 VND nên tổng tháng bằng nhau; hoặc coupon của order A bị phân sang order B, tổng discount vẫn đúng nhưng từng order sai.
46. Net sales after discount là số giao dịch sau trừ giảm theo scope; recognized revenue có thể khác do fulfillment, quyền hoàn trả, tiền cọc, agent/principal, tax và thời điểm hạch toán.
47. Randomize user đủ điều kiện thành treatment nhận voucher vs control, primary confirmed booking/assigned user (ITT) trong horizon trưởng thành; guardrails net margin, cancellations/refunds, support complaints và fairness; khóa MDE/power.
48. Redeem xảy ra sau assignment và phụ thuộc nhu cầu; so redeemers với nonredeemers tạo selection bias. ITT so **nhóm được gán**.
49. Ví dụ: “Trong **7 đơn/19 dòng mô phỏng**, gross các thành phần là **1.277.000 VND** và tổng voucher cấp đơn **116.003 VND**. Khi áp pro-rata trên eligible base, largest remainder bảo toàn đúng tổng giảm trên từng order; net còn lại **1.160.997 VND**. O101 có 1 VND lẻ được phân cho O101-A, đưa ba allocations về **9.601/6.400/4.000 VND**. O103 loại một sản phẩm 100.000 VND khỏi cơ sở hưởng giảm. O106 có hai mức làm tròn, line-first cần lưu unit allocations để refund một unit **95.333 VND** trước thuế/phí. Hệ thống cần kiểm cap, eligibility, stable tie-break, header/line/unit sums và refund references, cùng tax/accounting policy riêng. Kết quả phân bổ **không chứng minh voucher làm tăng đơn**, muốn biết tác động cần thử nghiệm.”
50. Cần **algorithm_version, tie_break_version, seed/hash contract, migration/restate policy, golden tests, invoice/refund compatibility, báo cáo chênh per-line và dấu vết phê duyệt**, không áp đổi ngầm trên giao dịch đã settled.

## 37. Checklist kiểm tra trước khi công bố hoặc dùng allocation để hoàn tiền

- [ ] Đã xác nhận đề bài: giảm toàn đơn trên **eligible merchandise** hay giảm loại phí khác?
- [ ] Đã chốt grain: `order_id`, `line_id`, có cần `unit_id` không?
- [ ] Mỗi order header đúng một effective version; line key là duy nhất trong order.
- [ ] Tất cả đơn và dòng có currency/minor-unit metadata đồng nhất.
- [ ] `gross_line_vnd=quantity×unit_price_vnd`, quantity và price hợp lệ.
- [ ] `line_discount_vnd` không âm, không vượt gross.
- [ ] Đã chốt stacking: line discount trước/sau order discount.
- [ ] `pre_order_net_vnd` được tính đúng trước mã toàn đơn.
- [ ] Eligibility được xác định theo đúng promotion contract của dòng.
- [ ] Shipping, service fee, deposit và gift card không tự bị trộn vào voucher hàng.
- [ ] Eligible base = 0 cho line không được giảm, kể cả có gross dương.
- [ ] Dòng giá 0 không nhận discount dù eligible flag true.
- [ ] Header discount đã được **approved/capped** trước phân bổ.
- [ ] Mỗi order thỏa `0<=D<=eligible_base`.
- [ ] `B=0,D=0` trả all-zero allocation, không có NaN.
- [ ] `B=0,D>0` bị chặn/quarantine, không tự chia cho phí.
- [ ] Quota tính bằng integer product và denominator đúng mỗi order.
- [ ] Chia floor và remainder bằng `divmod` hoặc DECIMAL exact.
- [ ] Tính residual `R=D−sum floor`, không âm và nguyên.
- [ ] Sắp remainder DESC với tie-break ổn định được công bố.
- [ ] Cấp đúng 1 VND cho R dòng hợp lệ, không cấp dòng base0.
- [ ] Discount line là số nguyên minor unit, không chứa phần thập phân chưa thanh toán.
- [ ] Mọi dòng thỏa `0<=allocated_discount<=eligible_base`.
- [ ] Mọi dòng thỏa `net_line=pre_order_net−allocated_discount>=0`.
- [ ] **Mọi order** thỏa `sum line allocated_discount = header D`.
- [ ] **Mọi order** thỏa `sum net_line = sum pre_order_net − header D`.
- [ ] Tổng kỳ đối soát về đúng tổng headers/lines, không bù trừ lỗi giữa đơn.
- [ ] Không `SUM(header_discount)` trên line-grain sau join.
- [ ] Không dùng `AVG(discount_rate_row)` thay cho weighted discount rate.
- [ ] Có golden tests O101/O102/O103/O104/O105/O106/O107.
- [ ] Có test shuffle order lines không làm đổi output.
- [ ] Có test cùng phần dư và tie-break, zero price và invalid over-discount.
- [ ] Có test khi quantity>1 và phần dư phân xuống units.
- [ ] Đã chốt **line-first hay unit-first**, không trộn hai cách.
- [ ] Original unit/line allocations được giữ bất biến cho partial refund.
- [ ] Refund tham chiếu unit/order gốc và đi qua adjustment policy, không overwrite.
- [ ] Coupon minimum basket/return policy được xử lý riêng nếu áp dụng.
- [ ] Nhiều coupons có component, funding, eligibility và sequence rõ.
- [ ] Tax base, tax rate, rounding scope và hóa đơn được xử lý theo policy hợp lệ.
- [ ] Net of discount không bị gọi luôn là recognized revenue.
- [ ] Gift card, deposit, seller subsidies và shipping không bị double count.
- [ ] Pipeline có algorithm_version, tie_break_version, currency và audit fields.
- [ ] Khi đổi thuật toán đã xem migration/backfill và invoice compatibility.
- [ ] Dashboard hiển thị mẫu số, loại khoản mục, currency và as-of.
- [ ] Có kiểm lỗi đối soát ở cấp order/line/unit, không chỉ threshold “bỏ qua 1 VND”.
- [ ] Dữ liệu tổng trong bài được ghi rõ là **mô phỏng**, không phải KPI thật.
- [ ] Nếu hỏi hiệu quả khuyến mãi, dùng kết quả business và causal design chứ không chỉ amount đã phân.
- [ ] Báo cáo tách **số tiền → cơ sở phân bổ → rounding → conservation → giới hạn kế toán → khuyến nghị**.

**Ghi nhớ:** giảm giá cấp đơn là một **khoản tiền đã được xác định ở header**; việc phân về line phải giữ **đúng eligibility, đúng cơ sở sau các giảm giá trước đó, đúng minor unit và đúng tổng**, ngay cả khi mỗi quota có phần lẻ. **Largest remainder với số nguyên và tie-break ổn định** xử lý chênh lệch làm tròn có thể kiểm toán. Nhưng **grain của allocation, VAT, nhiều nguồn tài trợ và chính sách hoàn trả** vẫn là những quyết định nghiệp vụ riêng cần chốt trước khi triển khai. Khi bảo toàn đầy đủ từ **order → line → unit → refund**, dữ liệu bán hàng/cho thuê mới đủ tin cậy để phân tích doanh thu, sản phẩm và hiệu quả khuyến mãi có căn cứ.


