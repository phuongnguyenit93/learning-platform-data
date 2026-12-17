# Tính doanh số sau chiết khấu theo dòng hàng và toàn đơn

Một cửa hàng có hai loại giảm giá: sản phẩm A giảm 10% ngay trên dòng hàng và đơn hàng được trừ thêm 50.000 VND khi khách nhập mã ưu đãi. Đội bán hàng muốn biết **doanh số sau chiết khấu** của cả đơn, đội phân tích muốn phân bổ doanh thu đúng cho từng SKU, còn kế toán cần biết khoản hoàn trả diễn ra sau đó có làm giảm doanh thu bao nhiêu. Nếu trừ mã giảm toàn đơn vào **từng dòng** hoặc trừ lại từ một trường tổng đã là giá sau giảm, doanh thu có thể bị thấp hơn thực tế. Nếu chia coupon theo tỷ lệ rồi làm tròn độc lập, các dòng có thể **không cộng đúng tổng đơn**.

Bài này thuộc chương **Bán hàng và doanh thu** của module **DATA_ANALYTICS**. Chúng ta sẽ chuyển câu hỏi kinh doanh thành hợp đồng tính toán: **chọn đúng đơn vị dữ liệu → xác định giá trước ưu đãi → áp dụng chiết khấu dòng → phân bổ chiết khấu toàn đơn → kiểm tra làm tròn/giới hạn → đối soát tổng → xử lý hoàn trả và kỳ ghi nhận riêng → đề xuất chỉ số có căn cứ**. Các ví dụ Python/pandas và SQL giúp triển khai lại quy trình trên dữ liệu thực khi có đủ chính sách nghiệp vụ.

Ví dụ xuyên suốt là **4 đơn hàng giả định, 11 dòng, 14 sản phẩm**, đơn vị tiền tệ **VND nguyên đồng**: tổng tiền trước ưu đãi **1.770.000 VND**; giảm giá trực tiếp theo dòng **234.000 VND**; giảm giá cấp đơn **133.600 VND**; doanh số sau chiết khấu **1.402.400 VND**. Sau đó có một tình huống **trả lại một sản phẩm trị giá sau phân bổ 90.000 VND**, khiến doanh thu thuần sau trả hàng còn **1.312.400 VND**. **Tất cả dữ liệu là tình huống học tập giả định**, không phải số liệu doanh nghiệp; khoản giảm giá và hoàn tiền được định nghĩa sao cho không chồng lấn.

> **Quy ước:** bài dùng *doanh số hàng hóa sau chiết khấu* theo **order cohort**, chưa VAT, chưa phí giao hàng, chưa chi phí hàng bán và chưa xét điều kiện ghi nhận doanh thu theo chuẩn mực kế toán. Không được tự gọi chỉ số này là **lợi nhuận** hoặc **doanh thu đã được kế toán ghi nhận**. Những điều kiện pháp lý, kế toán, thuế và cách hỗ trợ chiết khấu từ bên thứ ba phải căn cứ hợp đồng và chính sách thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá niêm yết, giá trị dòng gộp, giảm giá theo dòng, giảm giá toàn đơn, doanh số sau giảm giá và doanh thu sau hoàn trả**.
2. Chọn đúng **grain**: `order_id`, `order_line_id`, sản phẩm bán ra và sự kiện hoàn/đổi.
3. Áp dụng đúng thứ tự **giảm giá dòng trước**, sau đó tính và phân bổ **mã ưu đãi toàn đơn** trên các dòng còn đủ điều kiện.
4. Phân biệt **giảm giá %** với **giảm giá cố định**, cùng điều kiện ngưỡng, giới hạn tiền và cách cộng dồn ưu đãi.
5. Viết công thức đối soát **gross − line discounts − order discounts = net sales before returns**.
6. Phân bổ mã giảm giá toàn đơn theo **trọng số dòng sau giảm giá**, không nhân nguyên coupon lên mọi dòng.
7. Dùng **phần dư lớn nhất (*largest remainder*)** để làm tròn integer VND mà vẫn giữ tổng phân bổ đúng tới 1 VND.
8. Xử lý đúng dòng **giá sau giảm bằng 0**, coupon vượt giá trị đủ điều kiện, đơn âm/0 và chính sách không áp dụng ưu đãi.
9. Tính tỷ lệ giảm giá thực tế theo **mẫu số thống nhất**, tránh cộng hai tỷ lệ % có cơ sở khác nhau.
10. Phân biệt **đơn đặt, đơn thanh toán, đơn đã giao, đơn hủy, hoàn một phần và trả hàng** với các kỳ cập nhật khác nhau.
11. Phân bổ hoàn tiền sau chiết khấu về **dòng và đơn vị sản phẩm thực bán** mà không trừ hai lần.
12. Tính **AOV, net sales theo SKU và tỷ lệ giảm giá** theo đúng số đơn/số đơn vị.
13. Dùng **pandas** để tái tạo 4 đơn, kiểm tra uniqueness, phân bổ coupon chính xác và theo dõi khoản hoàn.
14. Viết **SQL** tổng hợp cấp dòng/đơn, tính phân bổ đồng theo quy tắc ổn định và kiểm tra sai lệch.
15. Giải thích khác biệt giữa **giá khách thanh toán, khoản merchant nhận, chiết khấu do nền tảng tài trợ, doanh thu kế toán và lợi nhuận**.
16. Lập checklist chất lượng dữ liệu và khuyến nghị phân tích doanh số có căn cứ, không suy luận tăng trưởng doanh thu chỉ từ tăng tỷ lệ dùng coupon.

## 2. Trước hết hãy phân biệt những số tiền đang nói tới

Trong một đơn hàng, hệ thống có thể hiển thị nhiều trường có tên gần giống nhau:

| Khái niệm | Ký hiệu | Cách đọc |
| --- | --- | --- |
| **Đơn giá niêm yết** | \(p_i\) | Giá một đơn vị dòng i trước ưu đãi, theo cùng revenue basis. |
| **Số lượng** | \(q_i\) | Số đơn vị sản phẩm tại dòng i, phải hợp lệ. |
| **Giá trị gộp dòng** | \(G_i=q_ip_i\) | Thành tiền dòng **trước mọi giảm giá**. |
| **Chiết khấu trực tiếp dòng** | \(L_i\) | Giảm % theo dòng, flash sale hoặc khoản cố định đã hợp lệ. |
| **Cơ sở tính coupon cấp đơn** | \(B_i=G_i-L_i\) | Giá trị còn lại của dòng sau giảm trực tiếp. |
| **Coupon toàn đơn phân bổ vào dòng** | \(A_i\) | Phần giảm giá cấp đơn **gắn lại vào dòng i**. |
| **Doanh số sau mọi chiết khấu dòng** | \(N_i=B_i-A_i\) | Giá trị dòng **trước hoàn trả, thuế, phí vận chuyển**. |
| **Doanh số đơn trước hoàn** | \(N_o=\sum_{i\in o}N_i\) | Tổng dòng sau hai tầng giảm giá. |
| **Giảm do hủy/hoàn trả** | \(R_o\) | Giá trị doanh số đã bán bị đảo/hoàn hợp lệ; xử lý ở bước sau. |
| **Doanh số thuần sau trả hàng** | \(N_o-R_o\) | Còn lại sau chiết khấu và reversal, theo kỳ/cơ sở báo cáo đã chốt. |

**Giảm giá (*discount*)** là thay đổi giá bán theo chính sách tại thời điểm giao dịch. **Hoàn tiền (*refund*)** hoặc **đảo doanh thu do hủy** là sự kiện sau đó; không được nhập một khoản hoàn vào cả discount và refund rồi trừ hai lần.

### 2.1. Hợp đồng ví dụ

- Grain của bảng dòng là **một `order_line_id` duy nhất trong một `order_id`**.
- Bốn đơn được giả định **đặt, thanh toán và đủ điều kiện doanh số trong tháng 10/2026**, cùng currency VND; khi nói “as-of 01/11” và “as-of 15/11” ta đang nhìn lại **cùng cohort đơn tháng 10**.
- Mọi đơn được giả định **đã thanh toán và có hàng hóa đủ điều kiện** tại thời điểm lập báo cáo trước hoàn, chưa có canceled order trong bốn đơn.
- Giá và discount theo **VND nguyên đồng**, không VAT, không shipping.
- Các giá trị `line_discount_vnd` trong bảng **đã là tiền áp dụng thực tế cho toàn dòng**, không phải đơn giá giảm/đơn vị.
- `order_coupon_vnd` là **coupon thực sự áp dụng sau kiểm tra policy**, không phải coupon người dùng chỉ yêu cầu nhưng vượt giới hạn.
- Tất cả dòng được phép nhận phân bổ coupon toàn đơn, trừ dòng có **giá trị sau chiết khấu dòng bằng 0**.
- Trong fixture, coupon cấp đơn được phân bổ **theo tỷ trọng tiền \(B_i\)**; doanh nghiệp khác có thể áp dụng một quy tắc riêng nhưng phải rõ, nhất quán và kiểm toán được.

## 3. Công thức theo thứ tự tính

Với từng dòng i của đơn o:

\[
\begin{aligned}
G_i &= q_i p_i,\\
B_i &= G_i-L_i,\\
B_o &= \sum_{i\in o}B_i,\\
D_o &= \min\left(\mathrm{CouponRequested}_o,\ B_o\right),\\
A_i &\approx D_o\frac{B_i}{B_o}\quad\text{(phân bổ có làm tròn, khi } B_o>0\text{)},\\
N_i &= B_i-A_i,\\
N_o &= \sum_{i\in o}N_i=B_o-D_o.
\end{aligned}
\]

Trong đó \(D_o\) là số **coupon toàn đơn thực áp dụng**. Công thức \(\min\) chỉ mô tả giới hạn **không vượt phần doanh số đủ điều kiện** trong fixture; production còn phải tính **minimum spend, SKU exclusions, max discount, expiry, coupon stackability, ưu đãi do bên thứ ba tài trợ**, v.v.

Đẳng thức quan trọng:

\[
\boxed{
\sum_i G_i
-\sum_i L_i
-\sum_o D_o
=\sum_i N_i.
}
\]

Nếu phân bổ bằng số nguyên đồng, bắt buộc:

\[
\boxed{\sum_{i\in o}A_i=D_o,\qquad 0\le A_i\le B_i.}
\]

Không được gán \(A_i=D_o\) cho **tất cả dòng**: đơn có ba dòng và coupon 30.000 VND sẽ bị trừ **90.000 VND** nếu làm vậy.

### 3.1. Coupon không được dùng để “sửa” giá âm

Nếu hệ thống cho `line_discount_vnd > gross_vnd`, báo **QUALITY_HOLD** hoặc áp quy tắc cap có chứng cứ; không âm thầm chuyển thành doanh thu âm. Khi \(B_o=0\), coupon áp dụng phải bằng **0**; không thể chia tỷ trọng cho mẫu số 0.

## 4. Bộ dữ liệu xuyên suốt: bốn đơn, mười một dòng

**Tất cả số tiền VND; giảm giá dòng là khoản tiền trên toàn dòng.**

| Order | Dòng / SKU | Số lượng | Đơn giá | Gross \(G_i\) | Giảm dòng \(L_i\) | Cơ sở \(B_i\) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **O101** | A | 2 | 120.000 | **240.000** | 24.000 | **216.000** |
| O101 | B | 1 | 180.000 | **180.000** | 20.000 | **160.000** |
| O101 | C | 1 | 100.000 | **100.000** | 0 | **100.000** |
| **O102** | D | 1 | 150.000 | **150.000** | 0 | **150.000** |
| O102 | E | 2 | 60.000 | **120.000** | 20.000 | **100.000** |
| O102 | F | 1 | 50.000 | **50.000** | 0 | **50.000** |
| **O103** | G | 1 | 80.000 | **80.000** | 80.000 | **0** |
| O103 | H | 1 | 200.000 | **200.000** | 50.000 | **150.000** |
| O103 | I | 1 | 50.000 | **50.000** | 0 | **50.000** |
| **O104** | J | 1 | 400.000 | **400.000** | 40.000 | **360.000** |
| O104 | K | 2 | 100.000 | **200.000** | 0 | **200.000** |
| **Tổng** | **11 dòng** | **14** | — | **1.770.000** | **234.000** | **1.536.000** |

Coupon toàn đơn **thực tế áp dụng**:

| Order | Gross | Tổng giảm dòng | Cơ sở sau dòng \(B_o\) | Coupon toàn đơn \(D_o\) | Net trước hoàn |
| --- | ---: | ---: | ---: | ---: | ---: |
| **O101** | 520.000 | 44.000 | **476.000** | **47.600** | **428.400** |
| **O102** | 320.000 | 20.000 | **300.000** | **10.000** | **290.000** |
| **O103** | 330.000 | 130.000 | **200.000** | **20.000** | **180.000** |
| **O104** | 600.000 | 40.000 | **560.000** | **56.000** | **504.000** |
| **Tổng** | **1.770.000** | **234.000** | **1.536.000** | **133.600** | **1.402.400** |

Các giá trị coupon được **chọn giả định**, không phải tất cả đơn đều có coupon 10%: **O102 là voucher 10.000 VND cố định**. O101/O103/O104 có coupon bằng 10% cơ sở sau giảm dòng. Phân biệt loại coupon này rất quan trọng khi tổng hợp tác động.

## 5. Đơn O101: giảm giá từng dòng rồi mới giảm toàn đơn

O101 có ba dòng:

- A: hai chiếc, giá gốc \(2\times120.000=240.000\); giảm dòng **24.000**, còn **216.000**.
- B: một chiếc 180.000, giảm dòng **20.000**, còn **160.000**.
- C: một chiếc 100.000, không giảm dòng, còn **100.000**.

\[
B_{\mathrm{O101}}
=216.000+160.000+100.000
=\boxed{476.000}.
\]

Coupon đơn là **47.600 VND**, tương đương 10% của 476.000. Phân bổ theo \(B_i/B_o\):

\[
A_A=47.600\frac{216.000}{476.000}=\boxed{21.600},
\]

\[
A_B=47.600\frac{160.000}{476.000}=\boxed{16.000},
\qquad
A_C=47.600\frac{100.000}{476.000}=\boxed{10.000}.
\]

Doanh số cuối từng dòng:

| Dòng | Sau giảm dòng | Coupon được phân bổ | Net dòng |
| --- | ---: | ---: | ---: |
| A | 216.000 | 21.600 | **194.400** |
| B | 160.000 | 16.000 | **144.000** |
| C | 100.000 | 10.000 | **90.000** |
| **Tổng** | **476.000** | **47.600** | **428.400** |

Hai phép kiểm tra độc lập:

\[
194.400+144.000+90.000=\boxed{428.400},
\]

\[
520.000-44.000-47.600=\boxed{428.400}.
\]

**Không** tính coupon 10% trên gross 520.000 rồi trừ thêm 44.000 nếu chương trình quy định giảm toàn đơn **sau** giảm dòng. Làm như thế sẽ trừ 52.000 thay vì 47.600, thấp hơn doanh số đúng **4.400 VND**.

## 6. Đơn O102: vì sao phân bổ đến từng đồng cần quy tắc làm tròn?

O102 có ba dòng đủ điều kiện sau giảm dòng:

\[
B_D=150.000,\quad B_E=100.000,\quad B_F=50.000,
\quad B_o=300.000.
\]

Coupon cấp đơn cố định **10.000 VND**.

Giá trị phân bổ lý tưởng trước làm tròn:

\[
\begin{aligned}
A_D^*&=10.000(150.000/300.000)=5.000,\\
A_E^*&=10.000(100.000/300.000)=3.333{,}333\ldots,\\
A_F^*&=10.000(50.000/300.000)=1.666{,}666\ldots.
\end{aligned}
\]

Nếu dùng **floor** từng dòng, chỉ phân bổ:

\[
5.000+3.333+1.666=\boxed{9.999},
\]

thiếu **1 VND** so với coupon thực tế. Nếu dùng làm tròn độc lập không có đối soát, các ví dụ khác cũng có thể vượt tổng voucher.

Áp dụng **largest remainder**:

1. Chia tỷ lệ lý tưởng và lấy phần nguyên: D **5.000**, E **3.333**, F **1.666**.
2. Còn **1 VND** chưa phân bổ.
3. Phần lẻ lớn nhất thuộc **F** \((0{,}666\ldots)\), nên F được thêm **1 VND**.
4. Kết quả: **D 5.000; E 3.333; F 1.667**.

| Dòng O102 | Sau giảm dòng | Phần coupon | Net dòng |
| --- | ---: | ---: | ---: |
| D | 150.000 | **5.000** | **145.000** |
| E | 100.000 | **3.333** | **96.667** |
| F | 50.000 | **1.667** | **48.333** |
| **Tổng** | **300.000** | **10.000** | **290.000** |

Với phần dư bằng nhau, dùng tie-breaker **ổn định** (ví dụ `order_line_id` tăng dần). Không để thứ tự đọc bảng hoặc thứ tự worker xử lý quyết định dòng nào nhận thêm 1 đồng.

## 7. Đơn O103: dòng miễn phí và mẫu số bằng 0

Trong O103:

- G có gross 80.000, giảm dòng 80.000 ⇒ **B_G = 0**.
- H có gross 200.000, giảm dòng 50.000 ⇒ **B_H = 150.000**.
- I có gross 50.000, không giảm dòng ⇒ **B_I = 50.000**.

Cơ sở coupon:

\[
B_{\mathrm{O103}}=0+150.000+50.000=\boxed{200.000}.
\]

Coupon O103 là **20.000**, phân bổ:

\[
A_G=\boxed{0},
\quad A_H=20.000(150/200)=\boxed{15.000},
\quad A_I=\boxed{5.000}.
\]

Net:

| Dòng | B | Coupon phân bổ | Net |
| --- | ---: | ---: | ---: |
| G | **0** | **0** | **0** |
| H | 150.000 | 15.000 | **135.000** |
| I | 50.000 | 5.000 | **45.000** |
| **Tổng** | **200.000** | **20.000** | **180.000** |

Một dòng **miễn phí sau giảm dòng** vẫn là dòng bán/khuyến mại có thể cần ghi nhận inventory và cost, nhưng **không được phân bổ thêm coupon** khiến doanh số của nó âm. Đừng tự bỏ dòng miễn phí khỏi số lượng sản phẩm giao nếu bài toán nghiệp vụ vẫn cần theo dõi quà tặng.

## 8. Đơn O104: phân bổ coupon trước khi xem hoàn trả

O104 có:

- J: gross **400.000**, giảm dòng 40.000 ⇒ B_J **360.000**.
- K: hai sản phẩm, gross **200.000**, không giảm dòng ⇒ B_K **200.000**.
- Tổng B **560.000**; coupon đơn **56.000**.

Coupon theo tỷ lệ 10%:

\[
A_J=36.000,\qquad A_K=20.000.
\]

| Dòng | B | Coupon | Net trước hoàn |
| --- | ---: | ---: | ---: |
| J | 360.000 | 36.000 | **324.000** |
| K (2 sản phẩm) | 200.000 | 20.000 | **180.000** |
| **Tổng O104** | **560.000** | **56.000** | **504.000** |

Vì K có **2 sản phẩm giống nhau** và net dòng **180.000**, phần giá sau mọi giảm giá cho mỗi sản phẩm K là:

\[
180.000/2=\boxed{90.000\text{ VND}}.
\]

Nếu khách trả lại **1 trong 2 sản phẩm K** và theo chính sách fixture được hoàn **đúng giá đã thanh toán cho đơn vị ấy**, giá trị hoàn là **90.000 VND**, **không phải đơn giá niêm yết 100.000 VND**. Ta chỉ trừ khoản này **một lần** ở bước xử lý hoàn; tổng đơn gốc đã ghi coupon **56.000** rồi.

## 9. Bảng kết quả đã phân bổ đầy đủ theo từng dòng

| Order | SKU | Gross | Giảm dòng | B | Phân bổ coupon đơn | Doanh số dòng sau giảm |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| O101 | A | 240.000 | 24.000 | 216.000 | 21.600 | **194.400** |
| O101 | B | 180.000 | 20.000 | 160.000 | 16.000 | **144.000** |
| O101 | C | 100.000 | 0 | 100.000 | 10.000 | **90.000** |
| O102 | D | 150.000 | 0 | 150.000 | 5.000 | **145.000** |
| O102 | E | 120.000 | 20.000 | 100.000 | 3.333 | **96.667** |
| O102 | F | 50.000 | 0 | 50.000 | 1.667 | **48.333** |
| O103 | G | 80.000 | 80.000 | 0 | 0 | **0** |
| O103 | H | 200.000 | 50.000 | 150.000 | 15.000 | **135.000** |
| O103 | I | 50.000 | 0 | 50.000 | 5.000 | **45.000** |
| O104 | J | 400.000 | 40.000 | 360.000 | 36.000 | **324.000** |
| O104 | K | 200.000 | 0 | 200.000 | 20.000 | **180.000** |
| **Tổng** | **11 dòng** | **1.770.000** | **234.000** | **1.536.000** | **133.600** | **1.402.400** |

Kiểm tra:

\[
\boxed{
1.770.000-234.000-133.600
=1.402.400.
}
\]

Đây là **doanh số theo giao dịch trước hoàn trả**, không phải số tiền khách thực giữ lại sau mọi sự kiện tương lai và cũng không phải revenue đã công nhận theo kế toán.

### 9.1. Tại sao phải phân bổ coupon vào dòng?

Nếu chỉ lưu coupon **ở header**, tổng doanh số cấp đơn có thể đúng, nhưng:

- Báo cáo doanh số SKU sẽ **phóng đại** khi tổng hợp net dòng không trừ phần coupon.
- Tỷ lệ margin theo sản phẩm dễ sai.
- Hoàn một phần không biết phần coupon đã áp dụng cho SKU được trả.
- Phân tích category, promotion funding, commission dễ đếm chéo.

Do đó, bảng dòng thường cần giữ đồng thời **gross, line discount, allocated order discount và net**, còn header giữ **tổng coupon thực áp dụng** để đối soát.

## 10. Phương pháp largest remainder: thuật toán phân bổ integer VND

Cho một đơn có cơ sở \(B_1,\dots,B_k\) đều là **số nguyên VND không âm**, coupon thực áp dụng \(D\) cũng là số nguyên và \(0\le D\le B=\sum_iB_i\).

Với mỗi dòng:

\[
\begin{aligned}
Q_i &= \left\lfloor\frac{D B_i}{B}\right\rfloor,\\
r_i &= (D B_i)\bmod B,\\
R &= D-\sum_i Q_i.
\end{aligned}
\]

Chọn **R dòng có phần dư \(r_i\) cao nhất**, tie-break bằng `order_line_id`, rồi tăng phân bổ của những dòng ấy thêm 1 VND:

\[
A_i=Q_i+\mathbb 1(i\text{ được chọn}).
\]

Kết quả đảm bảo:

\[
\sum_i A_i=D.
\]

Vì \(D\le B\), phép chia theo trọng số đảm bảo không phân bổ cao hơn \(B_i\), kể cả khi áp dụng bước phát đồng dư một VND với quy tắc ổn định. **Trong triển khai**, vẫn nên chạy assert cho `0≤A_i≤B_i` để phát hiện dữ liệu/phân bổ bất thường.

### 10.1. Khi có nhiều coupon

Không tự lấy tổng hai mã rồi áp dụng nếu hệ thống không cho **stack**. Cần xác định thứ tự và base của từng ưu đãi:

~~~text
Giá trị gộp dòng (gross)
    └─ Giảm trực tiếp dòng / markdown / promotion SKU
         └─ Cơ sở dòng sau giảm (B_i)
              └─ Kiểm tra coupon toàn đơn, cap và eligible lines
                   └─ Phân bổ coupon thực dùng (A_i)
                        └─ Net dòng / net toàn đơn
                             └─ Sau bán: hủy, trả hàng, refund adjustments
~~~

Nếu **coupon 1** được tính trước **coupon 2** trên số dư sau coupon 1, phải tái phân bổ theo chính sách. Không có công thức chung cho mọi chiến dịch.

## 11. Giảm giá % không đồng nghĩa cộng các tỷ lệ %

Giả sử một dòng hoặc đơn có **giảm 10% trước**, rồi giảm tiếp **10% trên phần còn lại**:

\[
100.000(1-10\%)(1-10\%)
=\boxed{81.000}.
\]

Tổng giảm thực tế là **19% giá gốc**, không phải 20%:

\[
1-(1-0{,}10)(1-0{,}10)=\boxed{19\%}.
\]

Nếu chương trình quy định **hai khoản 10% cùng tính trên giá gốc**, kết quả có thể là 80.000; nhưng đó là **chính sách khác**, phải lưu rõ trong dữ liệu.

### 11.1. Minh họa từ O101

O101 có giảm dòng **44.000** trên gross **520.000**:

\[
44.000/520.000\approx\boxed{8{,}46\%}.
\]

Coupon toàn đơn **47.600** tính trên **476.000** sau giảm dòng:

\[
47.600/476.000=\boxed{10{,}00\%}.
\]

Nhưng tỷ lệ giảm thực trên gross:

\[
(44.000+47.600)/520.000
=91.600/520.000
\approx\boxed{17{,}62\%},
\]

không phải **8,46%+10%=18,46%**. Các % **khác mẫu số**, không được cộng trực tiếp.

## 12. Tỷ lệ giảm giá tổng trên toàn bộ ví dụ

Các giá trị tổng:

\[
\begin{aligned}
G &=1.770.000,\\
L &=234.000,\\
B &=1.536.000,\\
D &=133.600,\\
N &=1.402.400.
\end{aligned}
\]

Tỷ lệ giảm dòng trên **gross**:

\[
\mathrm{LineDiscountRate}
=234.000/1.770.000
\approx\boxed{13{,}22\%}.
\]

Tỷ lệ coupon trên **số dư sau giảm dòng**:

\[
\mathrm{OrderCouponRate}
=133.600/1.536.000
\approx\boxed{8{,}70\%}.
\]

Tỷ lệ giảm giá **tổng cộng trên gross**:

\[
\boxed{
\mathrm{EffectiveDiscountRate}
=\frac{234.000+133.600}{1.770.000}
\approx20{,}77\%.
}
\]

Nếu giữ các phân số chính xác:

\[
1-
\left(1-\frac{234.000}{1.770.000}\right)
\left(1-\frac{133.600}{1.536.000}\right)
\approx\boxed{20{,}77\%}.
\]

Đừng lấy **13,22% + 8,70% = 21,92%** làm tỷ lệ giảm tổng, vì cơ sở của discount tầng hai đã giảm bởi tầng một.

### 12.1. Giá trị giữ lại sau hai tầng giảm

\[
\frac{1.402.400}{1.770.000}
\approx\boxed{79{,}23\%}.
\]

Giá trị này là **tỷ lệ doanh số sau giảm trên gross** của fixture, không phải gross margin, contribution margin hay tỷ lệ giữ khách.

## 13. Tổng hợp theo đơn, theo sản phẩm và theo người mua

**Cùng một giao dịch có nhiều cấp tổng hợp**:

| Câu hỏi | Grain cần tổng hợp | Mẫu số / lưu ý |
| --- | --- | --- |
| Mỗi đơn còn bao nhiêu sau mọi ưu đãi? | `order_id` | Sum **net lines**; không trừ coupon header lần nữa. |
| SKU A tạo doanh số bao nhiêu? | `sku_id`, sau khi tổng từ dòng | Dùng \(N_i\) đã phân bổ coupon toàn đơn. |
| Tổng tiền mỗi khách đã mua? | `customer_id`, theo policy | Một khách có thể có nhiều đơn. |
| Average order value (AOV) | Tổng net đơn / số đơn đủ điều kiện | Không chia cho số dòng hoặc số sản phẩm. |
| Average selling price/units | Tổng net dòng / số đơn vị phù hợp | Tách quà tặng và trả hàng theo định nghĩa. |
| Discount rate | Tổng discount / tổng gross cùng population | Không lấy trung bình % không trọng số qua các đơn. |

Trong fixture có **4 đơn**, AOV trước hoàn:

\[
\mathrm{AOV}_{\mathrm{after\ discount}}
=1.402.400/4
=\boxed{350.600\text{ VND/đơn}}.
\]

Tổng số đơn vị trên các dòng:

\[
4+4+3+3=\boxed{14\text{ đơn vị}}.
\]

Doanh số sau giảm trên một **đơn vị xuất ra**:

\[
1.402.400/14
\approx\boxed{100.171{,}43\text{ VND/đơn vị}}.
\]

Đây là bình quân gồm **một sản phẩm G có net bằng 0**. Tùy mục tiêu, báo cáo giá bán trung bình có thể loại **quà tặng miễn phí** khỏi mẫu số, nhưng phải ghi chính sách rõ; không âm thầm bỏ G để làm ASP tăng.

## 14. Hoàn trả sau mua: một sự kiện khác với coupon

Giả sử O104 có **một K được trả** sau khi đơn đã ghi doanh số. Giá trị ròng trước trả của dòng K **180.000** cho **hai sản phẩm**, nên mỗi sản phẩm có giá sau hai tầng chiết khấu **90.000 VND**. Trong fixture không có phí hoàn, thuế hay phí vận chuyển.

Khi xác nhận hoàn trả **một đơn vị K**:

\[
\boxed{
\mathrm{ReturnReversal}_{\mathrm{O104}}
=90.000\text{ VND}.
}
\]

Doanh số O104 sau hoàn:

\[
504.000-90.000
=\boxed{414.000\text{ VND}}.
\]

Doanh số toàn bộ bốn đơn sau hoàn:

\[
\boxed{
1.402.400-90.000
=1.312.400\text{ VND}.
}
\]

Không trừ lại coupon đã phân bổ cho K, vì **90.000 VND/đơn vị đã là số sau coupon**. Nếu tính refund bằng giá niêm yết 100.000 hoặc trừ thêm 10.000 coupon, báo cáo sẽ sai.

### 14.1. Cùng một đơn có thể có nhiều trạng thái

O104 vẫn là **một đơn đã bán**, có **một phần sản phẩm được trả**. Nếu KPI là:

- **Số đơn đặt:** vẫn có O104.
- **Số đơn có bất kỳ trả hàng:** O104 đếm 1.
- **Số đơn đã hoàn toàn bộ:** O104 không thuộc.
- **Doanh số thuần sau trả hàng:** ghi **414.000**.
- **Số đơn vị giữ lại:** O104 từ 3 đơn vị còn **2**.

Sau hoàn một K, toàn fixture còn **13 đơn vị** nếu tính số đơn vị được giữ. Không dùng **14 sản phẩm gốc** làm mẫu số cho một chỉ số “giá bán bình quân trên đơn vị giữ lại” trừ khi có lý do nghiệp vụ.

## 15. Đơn hủy, ghi nhận đơn và kỳ kế toán

Ba trạng thái cần tách:

1. **Booked / placed order:** khách đã đặt, có thể chưa thanh toán/giao hàng.
2. **Confirmed/fulfilled:** đơn đủ điều kiện ghi nhận theo quy tắc doanh số vận hành.
3. **Recognized revenue:** doanh thu được ghi nhận theo hợp đồng và chuẩn mực kế toán; có thể khác ngày đặt, đặc biệt với dịch vụ hoặc sản phẩm chưa bàn giao.

Nếu một đơn có gross 500.000, line discount 50.000, coupon đơn 45.000 nhưng **bị hủy toàn bộ trước khi đủ điều kiện ghi doanh thu**, không được ghi **405.000 doanh số thuần đã xác nhận** rồi lại tính **405.000 hoàn trả như một giao dịch bán** nếu basis chính xác là **doanh số của đơn đã hoàn thành**. Khi theo dõi **bookings** rồi cancellation reversal, một signed ledger có thể ghi cả +405.000 và −405.000, net 0; đó là **basis khác**.

### 15.1. Tại sao ngày tháng quan trọng?

- `order_placed_at`: ngày khách đặt.
- `paid_at`: ngày thanh toán hợp lệ.
- `fulfilled_at`: ngày hoàn tất giao hàng/dịch vụ.
- `refund_effective_at`: ngày tác động hoàn trả.
- `posted_at`: ngày warehouse nhận sự kiện; có thể trễ.
- `accounting_recognized_at`: thời điểm kế toán cho phép ghi nhận.

Một đơn tháng 10 được trả tháng 11 có thể xuất hiện ở **báo cáo hoàn trả tháng 11**, nhưng **order-cohort lifetime net sales tháng 10** cũng cần phản ánh khoản hoàn đó khi nhìn ở snapshot tháng 12. Không trộn **ngày hiệu lực hoàn** với **ngày đặt đơn** rồi gọi hai báo cáo cùng một chỉ số.

## 16. Thuế, phí giao hàng và nguồn tài trợ giảm giá

Các trường dễ bị gộp sai:

| Thành phần | Ví dụ | Cách xử lý cần hỏi |
| --- | --- | --- |
| **VAT / sales tax** | Thuế theo địa phương | Giá/discount đang gồm hay chưa gồm VAT? Chính sách revenue basis nào? |
| **Shipping fee** | Khách trả phí giao hàng | Có phải doanh thu của người bán không, hay khoản thu hộ? |
| **Shipping voucher** | Miễn phí ship 30.000 | Thường thuộc **khoản phí vận chuyển**, không tự phân vào hàng hóa nếu policy khác. |
| **Merchant-funded discount** | Người bán chịu 20.000 coupon | Có thể giảm consideration của người bán và margin. |
| **Platform-funded voucher** | Nền tảng hoàn tiền 20.000 cho người bán | Giá khách trả có thể giảm, nhưng khoản người bán nhận và cách ghi nhận phải xét hợp đồng/chuẩn mực. |
| **Manufacturer rebate** | Hãng bù chi phí chương trình | Có thể ghi theo điều khoản riêng, không tự cộng vào revenue dòng. |
| **Loyalty points/gift card** | Dùng điểm hoặc thẻ quà | Cần phân biệt **phương thức thanh toán/nghĩa vụ** với giảm giá thật. |

Ví dụ đơn 200.000 được khách trả 180.000 sau voucher 20.000 do nền tảng tài trợ, nền tảng có thể hoàn bù người bán 20.000. **Customer-paid amount** là 180.000, nhưng **merchant settlement** có thể là 200.000 trước phí; revenue recognized cần xét quyền/nghĩa vụ. Không mặc định “giảm 20.000 vào doanh số người bán” trong mọi giao dịch.

**Trong fixture chính**, toàn bộ line/order discounts được giả định **giảm giá hàng hóa do người bán chịu**, không có khoản platform reimbursement và không có VAT/shipping. Điều này khiến công thức rõ; ngoài đời phải thêm funding source vào hợp đồng dữ liệu.

## 17. Điều kiện coupon, chính sách stacking và giới hạn áp dụng

Không phải mọi đơn đủ điều kiện cho mọi coupon:

- **Ngưỡng tối thiểu:** đơn đạt 300.000 VND *trước hay sau* giảm dòng?
- **SKU exclusions:** giảm toàn đơn có áp dụng cho nhóm hàng được trợ giá, quà tặng, thuốc hoặc phí giao hàng không?
- **Max cap:** 20% tối đa 50.000 VND; tính discount nào trước?
- **Số mã được dùng:** một hay nhiều coupon/đơn, có cộng với flash sale không?
- **Cửa sổ hiệu lực:** mã còn hạn tại `order_placed_at` hay `paid_at`?
- **Phần trợ giá:** merchant, platform, partner; ai chịu chi phí thực tế?
- **Lợi ích mua nhiều:** mua hai tặng một, mix-and-match có thể phân bổ khác giảm tỷ lệ đều.

### 17.1. Coupon lớn hơn cơ sở đủ điều kiện

Một ví dụ **độc lập**: đơn sau chiết khấu dòng chỉ còn **70.000 VND**, nhưng khách nhập voucher cố định **100.000 VND**. Nếu policy cho phép giảm tối đa tới 0:

\[
D=\min(100.000,70.000)=\boxed{70.000},
\qquad N=0.
\]

**Không** ghi net sales −30.000 VND. Nhưng cũng **không** mặc định mọi chương trình cấp coupon được áp khi giá trị đơn nhỏ hơn mức tối thiểu; eligibility phải được kiểm trước.

### 17.2. Coupon có loại trừ sản phẩm

Ví dụ độc lập: một đơn có dòng ăn uống 200.000 đủ điều kiện và gift card 100.000 **không đủ điều kiện**. Coupon 10% chỉ tính trên **200.000**, nên giảm tối đa **20.000** cho dòng ăn uống, không 30.000 cho toàn đơn. Trong triển khai, đặt `eligible_order_coupon_base_i = B_i` hoặc **0** cho dòng excluded, rồi phân bổ trên tổng **eligible base**, không trên tất cả dòng.

## 18. Tổ chức dữ liệu: tránh nhân bản coupon khi JOIN

Thiết kế một schema:

~~~text
orders
  order_id, customer_id, order_placed_at, status
  currency, order_coupon_applied_vnd, coupon_policy_version
  paid_at, fulfilled_at, source_version

order_lines
  order_line_id, order_id, sku_id, quantity, unit_price_vnd
  line_discount_applied_vnd, tax_basis, coupon_eligible

returns_and_refunds
  refund_id, order_line_id, quantity_returned
  signed_revenue_reversal_vnd, refund_effective_at, posted_at
  quality_status, economic_impact_key

sales_snapshots
  order_cohort, as_of_at, definition_version
  gross_vnd, line_discount_vnd, order_discount_vnd
  sales_after_discount_vnd, return_reversal_vnd
  net_sales_after_returns_vnd, quality_status
~~~

Mỗi bảng có **grain riêng**:

- `orders`: một hàng trên đơn.
- `order_lines`: một hàng trên dòng hàng.
- `returns_and_refunds`: có thể **nhiều khoản refund** cho một dòng theo thời gian.

Nếu JOIN tất cả rồi `SUM(orders.order_coupon_applied_vnd)`, coupon header bị lặp **mỗi dòng**; nếu một dòng có hai refund events, phần gross và discount có thể bị **nhân đôi tiếp**. Hãy tính tổng các nguồn về đúng grain **trước JOIN**.

### 18.1. Một đơn nhiều dòng, một mã giảm giá

O101 có **ba dòng** và coupon header **47.600 VND**. JOIN header vào lines rồi:

\[
\mathrm{SUM}(\text{header coupon})=3\times47.600
=\boxed{142.800},
\]

**sai** so với coupon thực chỉ **47.600**. Mọi báo cáo ở cấp line phải dùng **allocated order discount** đã phân bổ, hoặc tổng coupon từ header tại grain order; không cộng header coupon lặp qua dòng.

## 19. Python: dựng fixture đúng grain và ràng buộc dữ liệu

Các đoạn mã Python sau dùng `pandas` và `numpy`, được thiết kế để chạy **theo thứ tự trong một notebook**. Chúng tạo dữ liệu giả định trong bộ nhớ. Bài không chạy mã tại bước biên soạn; khi áp dụng thực tế cần kiểm thử với dữ liệu/phần mềm và chính sách doanh nghiệp.

### 19.1. Khai báo orders và 11 dòng

~~~python
import pandas as pd
import numpy as np

orders = pd.DataFrame([
    ("O101", 47_600),
    ("O102", 10_000),
    ("O103", 20_000),
    ("O104", 56_000),
], columns=["order_id", "coupon_vnd"]).set_index("order_id")

items = [
    # order_id, line_id, sku, quantity, unit_price, line_discount_vnd
    ("O101", "O101-A", "A", 2, 120_000, 24_000),
    ("O101", "O101-B", "B", 1, 180_000, 20_000),
    ("O101", "O101-C", "C", 1, 100_000, 0),
    ("O102", "O102-D", "D", 1, 150_000, 0),
    ("O102", "O102-E", "E", 2, 60_000, 20_000),
    ("O102", "O102-F", "F", 1, 50_000, 0),
    ("O103", "O103-G", "G", 1, 80_000, 80_000),
    ("O103", "O103-H", "H", 1, 200_000, 50_000),
    ("O103", "O103-I", "I", 1, 50_000, 0),
    ("O104", "O104-J", "J", 1, 400_000, 40_000),
    ("O104", "O104-K", "K", 2, 100_000, 0),
]
cols = [
    "order_id", "order_line_id", "sku_id",
    "quantity", "unit_price_vnd", "line_discount_vnd",
]
lines = pd.DataFrame(items, columns=cols)
assert len(lines) == 11
assert lines["order_line_id"].is_unique
assert orders.index.is_unique
assert set(lines["order_id"]) == set(orders.index)

lines["gross_vnd"] = lines["quantity"] * lines["unit_price_vnd"]
lines["base_vnd"] = lines["gross_vnd"] - lines["line_discount_vnd"]

assert (lines["quantity"] > 0).all()
assert (lines["unit_price_vnd"] >= 0).all()
assert (lines["line_discount_vnd"] >= 0).all()
assert (lines["base_vnd"] >= 0).all()
assert int(lines["quantity"].sum()) == 14
assert int(lines["gross_vnd"].sum()) == 1_770_000
assert int(lines["line_discount_vnd"].sum()) == 234_000
assert int(lines["base_vnd"].sum()) == 1_536_000
assert int(orders["coupon_vnd"].sum()) == 133_600
~~~

**Giữ tiền ở integer VND** để tránh sai số dấu phẩy động khi phân bổ. Trong ví dụ production có tiền tệ với đơn vị nhỏ nhất là cent, hãy chuyển tất cả giá về **minor currency units** trước khi chia tỷ trọng.

## 20. Python: hàm phân bổ coupon nguyên đồng theo largest remainder

### 20.1. Phân bổ từng đơn với ràng buộc cứng

~~~python
def allocate_order(group: pd.DataFrame, coupon: int) -> pd.DataFrame:
    """Trả về bản sao với allocated_order_coupon_vnd ở từng dòng."""
    result = group.copy()
    bases = result["base_vnd"].astype("int64")
    total_base = int(bases.sum())
    coupon = int(coupon)

    if coupon < 0 or coupon > total_base:
        raise ValueError("Coupon ngoài khoảng [0, total_base]")

    if total_base == 0:
        # Khi cơ sở bằng 0, coupon cũng phải bằng 0 theo assert trên.
        result["allocated_order_coupon_vnd"] = 0
        return result

    # Tính bằng integer: không có lỗi precision do float.
    portions = []
    for base in bases:
        numerator = coupon * int(base)
        quotient, remainder = divmod(numerator, total_base)
        portions.append((quotient, remainder))

    allocated = [q for q, r in portions]
    remainders = [r for q, r in portions]
    remaining = coupon - sum(allocated)

    # Lấy remainder lớn nhất; tie break theo line_id cố định.
    ranking = sorted(
        range(len(result)),
        key=lambda i: (-remainders[i], str(result.iloc[i]["order_line_id"])),
    )
    for i in ranking[:remaining]:
        allocated[i] += 1

    result["allocated_order_coupon_vnd"] = allocated
    assert sum(allocated) == coupon
    assert all(
        0 <= a <= int(b)
        for a, b in zip(allocated, bases)
    )
    return result

pieces = []
for order_id, group in lines.groupby("order_id", sort=False):
    coupon = int(orders.loc[order_id, "coupon_vnd"])
    pieces.append(allocate_order(group, coupon))

allocated_lines = pd.concat(pieces, ignore_index=True)
allocated_lines["net_vnd"] = (
    allocated_lines["base_vnd"]
    - allocated_lines["allocated_order_coupon_vnd"]
)
assert allocated_lines["order_line_id"].is_unique
assert (allocated_lines["net_vnd"] >= 0).all()
~~~

Đây là **phân bổ tỷ lệ** chứ không phải logic xác định khách có đủ điều kiện coupon. Dữ liệu fixture đã giả định eligibility và `coupon_vnd` thực áp dụng được xác nhận **trước khi chạy hàm**.

### 20.2. Vì sao thuật toán giữ đúng tổng?

Với mỗi dòng, phần chia nguyên không vượt tỷ lệ lý tưởng. Phần chưa phân bổ chính là tổng các phần lẻ được giữ lại; phát mỗi đồng còn lại cho những phần dư lớn nhất thì **tổng đồng được phát bằng coupon**. Quy tắc ổn định bảo đảm chạy lại không đổi phân bổ vì thứ tự dòng trả từ cơ sở dữ liệu khác nhau.

Không dùng `round()` mặc định của ngôn ngữ và trông chờ tổng tự khớp: quy tắc tie-break, floor và remainder phải được ghi thành **data contract**.

## 21. Python: kiểm tra dòng, đơn, SKU và tổng doanh số

~~~python
expected_coupon = {
    "O101-A": 21_600, "O101-B": 16_000, "O101-C": 10_000,
    "O102-D": 5_000, "O102-E": 3_333, "O102-F": 1_667,
    "O103-G": 0, "O103-H": 15_000, "O103-I": 5_000,
    "O104-J": 36_000, "O104-K": 20_000,
}
got = allocated_lines.set_index("order_line_id")[
    "allocated_order_coupon_vnd"
].to_dict()
assert got == expected_coupon

per_order = allocated_lines.groupby("order_id", sort=True).agg(
    gross_vnd=("gross_vnd", "sum"),
    line_discount_vnd=("line_discount_vnd", "sum"),
    base_vnd=("base_vnd", "sum"),
    allocated_coupon_vnd=("allocated_order_coupon_vnd", "sum"),
    net_vnd=("net_vnd", "sum"),
    units=("quantity", "sum"),
)
per_order["coupon_header_vnd"] = orders["coupon_vnd"]
assert (per_order["allocated_coupon_vnd"]
        == per_order["coupon_header_vnd"]).all()
assert (
    per_order["gross_vnd"]
    - per_order["line_discount_vnd"]
    - per_order["allocated_coupon_vnd"]
    == per_order["net_vnd"]
).all()

expected_net = pd.Series({
    "O101": 428_400, "O102": 290_000,
    "O103": 180_000, "O104": 504_000,
}, name="net_vnd").rename_axis("order_id")
pd.testing.assert_series_equal(per_order["net_vnd"], expected_net)
assert int(per_order["net_vnd"].sum()) == 1_402_400
assert int(per_order["allocated_coupon_vnd"].sum()) == 133_600

sku_sales = allocated_lines.groupby("sku_id")["net_vnd"].sum()
assert sku_sales.loc["A"] == 194_400
assert sku_sales.loc["G"] == 0
assert sku_sales.loc["K"] == 180_000
assert int(sku_sales.sum()) == 1_402_400
print(per_order)
print(sku_sales)
~~~

**Kiểm tra kép**: tổng doanh số từ `per_order`, từ `sku_sales` và từ **từng dòng** phải bằng **1.402.400**. Nếu bảng SKU vượt tổng đơn, thường do bỏ phân bổ coupon header hoặc JOIN nhân dòng.

## 22. Python: tổng discount rate và AOV không sai mẫu số

~~~python
gross = int(allocated_lines["gross_vnd"].sum())
line_discount = int(allocated_lines["line_discount_vnd"].sum())
order_discount = int(
    allocated_lines["allocated_order_coupon_vnd"].sum()
)
base_total = gross - line_discount
net = int(allocated_lines["net_vnd"].sum())
n_orders = len(orders)
n_units = int(allocated_lines["quantity"].sum())

line_discount_rate = line_discount / gross
order_coupon_rate = order_discount / base_total
effective_discount_rate = (line_discount + order_discount) / gross
share_kept = net / gross
aov = net / n_orders
net_per_unit = net / n_units

assert gross == 1_770_000
assert line_discount == 234_000
assert order_discount == 133_600
assert net == 1_402_400
assert np.isclose(line_discount_rate, 0.13220339, atol=1e-7)
assert np.isclose(order_coupon_rate, 0.08697917, atol=1e-7)
assert np.isclose(effective_discount_rate, 0.20768362, atol=1e-7)
assert np.isclose(
    1 - (1 - line_discount_rate) * (1 - order_coupon_rate),
    effective_discount_rate,
)
assert aov == 350_600
assert n_units == 14
print({
    "line_discount_pct_of_gross": 100 * line_discount_rate,
    "order_coupon_pct_of_post_line_base": 100 * order_coupon_rate,
    "all_discounts_pct_of_gross": 100 * effective_discount_rate,
    "net_share_of_gross_pct": 100 * share_kept,
    "aov_vnd": aov,
    "net_per_unit_vnd": net_per_unit,
})
~~~

**Không tính trung bình phần trăm giảm giá của bốn đơn rồi gọi là tỷ lệ giảm của toàn quần thể.** Muốn tỷ lệ trên doanh số, phải lấy **tổng discount / tổng gross** đúng scope, vì các đơn có giá trị khác nhau.

## 23. Python: ghi khoản hoàn theo dòng và áp vào net

Giả định **chỉ có một lần hoàn** trong fixture: O104-K trả một trong hai sản phẩm, giá net **90.000 VND/đơn vị**. Phần mã coupon O104-K đã nằm trong net 180.000.

~~~python
refund_events = pd.DataFrame([
    ("RET-001", "O104-K", 1, 90_000, "2026-11-10T10:00:00Z"),
], columns=[
    "refund_id", "order_line_id",
    "quantity_returned", "revenue_reversal_vnd", "posted_at",
])
refund_events["posted_at"] = pd.to_datetime(
    refund_events["posted_at"], utc=True
)

assert refund_events["refund_id"].is_unique
assert set(refund_events["order_line_id"]).issubset(
    set(allocated_lines["order_line_id"])
)

line_refunds = refund_events.groupby("order_line_id").agg(
    units_returned=("quantity_returned", "sum"),
    refund_vnd=("revenue_reversal_vnd", "sum"),
)
after_returns = allocated_lines.join(
    line_refunds, on="order_line_id"
)
after_returns["units_returned"] = (
    after_returns["units_returned"].fillna(0).astype("int64")
)
after_returns["refund_vnd"] = (
    after_returns["refund_vnd"].fillna(0).astype("int64")
)

assert (after_returns["units_returned"]
        <= after_returns["quantity"]).all()
assert (after_returns["refund_vnd"]
        <= after_returns["net_vnd"]).all()

after_returns["net_after_return_vnd"] = (
    after_returns["net_vnd"] - after_returns["refund_vnd"]
)
assert int(after_returns["refund_vnd"].sum()) == 90_000
assert int(after_returns["net_after_return_vnd"].sum()) == 1_312_400
assert int(after_returns["quantity"].sum()
           - after_returns["units_returned"].sum()) == 13
assert int(
    after_returns.loc[
        after_returns["order_id"] == "O104",
        "net_after_return_vnd",
    ].sum()
) == 414_000
~~~

Đoạn mã minh họa **số refund đã xác nhận có tác động giảm doanh thu**. Thực tế, cần đối soát refund cash, cancellation reversal, merchant-funded vs third-party-funded, phần phí/thuế và trạng thái `posted_at`; **không** cộng cùng tác động hai lần nếu payment gateway gửi retry.

### 23.1. Tính theo snapshot as-of

Nếu báo cáo tại cutoff **01/11/2026**, khoản trả ngày **10/11** chưa có → doanh số sau giảm còn **1.402.400**. Báo cáo order-cohort tháng 10 nhìn tới cutoff **15/11/2026**, với khoản trả đã xác nhận, có thể tính **1.312.400**. Phải ghi `as_of` và **refund maturity**, không âm thầm sửa dashboard cũ mà không có version.

## 24. SQL: tính gross và line discounts theo đúng grain

Giả định hai bảng:

- `orders`: **một hàng/`order_id`**, có `order_coupon_applied_vnd`, `order_status`, `order_placed_at`, `currency`.
- `order_lines`: **một hàng/`order_line_id`**, có `order_id`, `qty`, `unit_price_vnd`, `line_discount_applied_vnd` và `coupon_eligible`.

~~~sql
-- PostgreSQL gần đúng: aggregate lines TRƯỚC khi ghép header.
WITH clean_lines AS (
    SELECT
        l.order_id,
        l.order_line_id,
        l.sku_id,
        l.qty::bigint AS qty,
        l.unit_price_vnd::bigint AS unit_price_vnd,
        l.line_discount_applied_vnd::bigint AS line_discount_vnd,
        l.qty::bigint * l.unit_price_vnd::bigint AS gross_vnd,
        (
            l.qty::bigint * l.unit_price_vnd::bigint
            - l.line_discount_applied_vnd::bigint
        ) AS base_vnd
    FROM order_lines l
    WHERE l.qty > 0
      AND l.unit_price_vnd >= 0
      AND l.line_discount_applied_vnd >= 0
),
order_line_totals AS (
    SELECT
        order_id,
        SUM(gross_vnd) AS gross_vnd,
        SUM(line_discount_vnd) AS line_discount_vnd,
        SUM(base_vnd) AS base_vnd
    FROM clean_lines
    GROUP BY order_id
)
SELECT
    o.order_id,
    t.gross_vnd,
    t.line_discount_vnd,
    t.base_vnd,
    o.order_coupon_applied_vnd,
    t.base_vnd - o.order_coupon_applied_vnd
        AS order_net_before_returns_vnd
FROM orders o
JOIN order_line_totals t USING (order_id)
WHERE o.order_status = 'confirmed_paid'
  AND o.currency = 'VND'
  AND o.order_placed_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
  AND o.order_placed_at < TIMESTAMPTZ '2026-11-01 00:00:00+00';
~~~

**Điều kiện production bắt buộc:** đảm bảo `order_id` unique trong `orders`, `order_line_id` unique trong `order_lines`, `0 ≤ line_discount ≤ gross`, `0 ≤ coupon_applied ≤ eligible_base`. Cần dùng **status as-of** và watermark nếu làm báo cáo lịch sử; truy vấn trên `order_status` hiện tại không tái hiện được snapshot cũ khi sau đó có cancel/refund.

## 25. SQL: phân bổ coupon toàn đơn theo phần dư lớn nhất

Ý tưởng kỹ thuật trong PostgreSQL: tính **trọng số trên các dòng đủ điều kiện**, lấy quotient và remainder nguyên, đếm số đồng còn thiếu sau floor, rồi dùng `ROW_NUMBER()` ưu tiên phần dư lớn nhất. Pseudocode có thể điều chỉnh tên bảng và phạm vi promotion:

~~~sql
-- Inputs đã QA, không có dòng trùng:
-- sales_line_base(order_id, order_line_id, base_vnd, coupon_eligible)
-- applied_order_coupon(order_id, coupon_vnd)
WITH eligible AS (
    SELECT
        l.order_id,
        l.order_line_id,
        CASE WHEN l.coupon_eligible
             THEN l.base_vnd ELSE 0 END::numeric AS weight_vnd,
        l.base_vnd::numeric AS full_base_vnd,
        o.coupon_vnd::numeric AS coupon_vnd
    FROM sales_line_base l
    JOIN applied_order_coupon o USING (order_id)
),
weighted AS (
    SELECT
        *,
        SUM(weight_vnd) OVER (PARTITION BY order_id) AS weight_total
    FROM eligible
),
raw AS (
    SELECT
        *,
        CASE WHEN weight_total > 0 THEN
            FLOOR(coupon_vnd * weight_vnd / weight_total)
        ELSE 0 END AS floor_vnd,
        CASE WHEN weight_total > 0 THEN
            MOD(coupon_vnd * weight_vnd, weight_total)
        ELSE 0 END AS remainder_num
    FROM weighted
),
ranked AS (
    SELECT
        *,
        coupon_vnd
          - SUM(floor_vnd) OVER (PARTITION BY order_id)
            AS residual_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY remainder_num DESC, order_line_id ASC
        ) AS residual_rank
    FROM raw
)
SELECT
    order_id,
    order_line_id,
    full_base_vnd,
    (
        floor_vnd
        + CASE WHEN residual_rank <= residual_vnd
               THEN 1 ELSE 0 END
    )::bigint AS allocated_coupon_vnd
FROM ranked
ORDER BY order_id, order_line_id;
~~~

**Đây là khung minh họa**, không tự động hoàn chỉnh mọi trường hợp production. Chỉ chạy khi:

- `coupon_vnd` là **số nguyên không âm** đã cap trên **tổng `weight_vnd`**.
- Nếu **weight_total = 0** thì coupon được áp phải **0**.
- `base_vnd ≥ 0`, `coupon_eligible` đúng policy, `order_line_id` unique và tie-break cố định.
- `NUMERIC` được dùng để tránh overflow và lỗi số thực; chuyển về bigint chỉ sau QA.
- Cần kiểm tra lại **SUM(allocated_coupon_vnd)=coupon_vnd mỗi đơn**, không vượt `base_vnd`.

Nếu eligibility loại trừ một dòng, trọng số của dòng đó bằng 0, phần coupon được phân vào **các dòng đủ điều kiện**. Đừng vô tình chia coupon cho cả shipping hay gift card nếu rule không cho phép.

### 25.1. Vì sao không thể lấy `ROUND(coupon * B_i / B_o)` rồi thôi?

Mỗi dòng có thể tròn lên hoặc xuống độc lập. Ví dụ O102, 10.000 VND chia theo 150k/100k/50k sẽ có các phần lẻ \((0, 1/3, 2/3)\). Một đồng dư phải được gán có chủ đích; kết quả chính xác **5.000/3.333/1.667**. Việc phân bổ khác một đồng ở từng SKU có thể nhỏ, nhưng khi tổng hợp hàng triệu đơn, không đối soát sẽ gây sai revenue và refund.

## 26. SQL: ghi hoàn trả theo đúng phần doanh số đã thu

Khi một order line đã có `net_vnd`, cộng các **revenue reversals đã xác nhận** theo `order_line_id` trước khi JOIN để tránh nhân số:

~~~sql
WITH valid_refunds AS (
    SELECT
        r.order_line_id,
        SUM(r.revenue_reversal_vnd) AS reversed_vnd,
        SUM(r.quantity_returned) AS returned_units
    FROM refund_revenue_events r
    WHERE r.quality_status = 'PASS'
      AND r.posted_at < TIMESTAMPTZ '2026-11-15 00:00:00+00'
    GROUP BY r.order_line_id
)
SELECT
    l.order_line_id,
    l.order_id,
    l.quantity,
    l.net_after_discounts_vnd,
    COALESCE(r.reversed_vnd, 0) AS reversed_vnd,
    l.net_after_discounts_vnd - COALESCE(r.reversed_vnd, 0)
        AS net_after_returns_vnd
FROM sales_lines_allocated l
LEFT JOIN valid_refunds r USING (order_line_id);
~~~

`refund_revenue_events` phải là **ledger tác động doanh thu chuẩn hóa**, không phải mọi giao dịch **cash refund** từ payment gateway. Nếu cancellation reversal đã xóa doanh thu, một cash refund gắn cùng tác động **không được trừ doanh thu lần hai**. Cần dedup theo `economic_impact_key`, chống hai refunds cùng ID khác nguồn, kiểm tra `returned_units≤sold_units`.

## 27. Chất lượng dữ liệu và đối soát bắt buộc

| Kiểm tra | Điều kiện PASS | Hệ quả nếu sai |
| --- | --- | --- |
| **Dòng duy nhất** | `(order_id, order_line_id)` unique. | Cộng lặp gross và discount. |
| **Header duy nhất** | Một `order_id` mỗi header version. | Nhân coupon hoặc đếm đơn sai. |
| **Số lượng, giá hợp lệ** | \(q_i>0\), đơn giá/basis hợp đồng rõ. | Gross sai. |
| **Line discount cap** | \(0\le L_i\le q_ip_i\). | Base âm giả. |
| **Order coupon cap** | \(0\le D_o\le\sum eligible\, B_i\). | Net âm hoặc ưu đãi vượt giá trị. |
| **Allocation invariant** | \(\sum_iA_i=D_o\), \(0\le A_i\le B_i\). | Net SKU không cộng khớp đơn. |
| **Rounding deterministic** | Minor units, tie-break cố định, version chính sách. | Lệch 1 VND giữa các lần chạy. |
| **Header/line reconciliation** | Gross−discounts=net mỗi đơn và toàn kỳ. | Trừ coupon lặp. |
| **Status as-of** | Dùng trạng thái được biết tại cutoff. | Kỳ cũ đổi số do sự kiện tương lai. |
| **Refund uniqueness** | Một economic reversal chỉ tính một lần. | Trừ hoàn/hủy hai lần. |
| **Refund không vượt net** | Tổng revenue reversal đúng dòng/kỳ, có lý do khi vượt. | Net âm phi logic. |
| **Tax/shipping basis** | Cùng chính sách có/không gồm VAT, phí ship. | So chéo kỳ sai. |
| **Funding source** | Merchant/platform/partner support tách rõ. | Sai doanh thu người bán, margin. |
| **FX/currency** | VND cùng đơn vị; dùng tỷ giá và ngày rõ. | Cộng nhiều tiền tệ như cùng số. |
| **Maturity/watermark** | Refunds/cancels được chốt theo SLA. | So cohort chưa đủ thời gian với cohort đã chốt. |
| **Privacy/access** | Giao dịch nhạy cảm có phân quyền, aggregate khi công bố. | Lộ thông tin khách hàng. |

### 27.1. QA không kết thúc ở phép cộng

Một bảng có thể cân đúng **1.402.400 VND** nhưng vẫn sai **cách chia coupon giữa SKU** hoặc dùng giá đã gồm thuế với chi phí không gồm thuế. Cần kiểm tra cả **ngữ nghĩa discount, policy version, loại trừ SKU, funding và as-of status**, không chỉ đối soát tổng.

## 28. Những tình huống khó hơn ví dụ chính

### 28.1. Mua X tặng Y và giá quà tặng bằng 0

Nếu chương trình “mua hai tặng một”, quà tặng có thể ghi giá 0, hoặc giảm 100% ở một dòng. Phải giữ **quantity, cost và fulfilment**, nhưng không phân thêm coupon lên dòng có base 0. Nếu policy yêu cầu phân bổ consideration cho hàng hóa trong bundle, cách tính kế toán có thể khác **phân bổ giảm giá thương mại** trong bài; ghi rõ hai basis.

### 28.2. Chiết khấu nhiều cấp và nhiều thời điểm

Chính sách có thể là:

1. Product markdown 15%.
2. Coupon cấp danh mục 10%.
3. Voucher đơn 30.000 VND.
4. Điểm thưởng quy đổi.

Nếu tất cả đều áp dụng trên **số dư từng tầng**, phải lưu **thứ tự, eligible base và cap**. Không được lấy 15%+10% =25% một cách tùy tiện; cũng không tự coi điểm thưởng là discount khi về bản chất là phương tiện thanh toán hoặc khoản nghĩa vụ khác.

### 28.3. Order-level discount có refund riêng

Một số nền tảng có thể **thu hồi lại voucher** khi khách trả một phần làm đơn xuống dưới ngưỡng tối thiểu. Trong trường hợp đó, refund thực trả có thể **khác phần net tiền của SKU bị trả**. Cần lấy **chứng từ refund/repricing thực tế** hoặc áp quy tắc thương mại đã công bố, không luôn mặc định refund = net_line/quantity.

**Fixture O104** dùng chính sách đơn giản **giữ nguyên coupon sau partial return**, nên một K được hoàn **90.000 VND**; không khái quát con số này thành mọi hệ thống.

### 28.4. Đổi hàng và bán lại

Khách trả sản phẩm X để đổi Y có thể có **revenue reversal X và giao dịch Y mới** hoặc điều chỉnh chênh lệch trên cùng order. Phải bảo toàn `original_order_line_id` và `replacement_line_id`, tránh vừa trừ X hai lần vừa ghi thêm Y hai lần.

### 28.5. Dòng có giá âm

Hệ thống đôi khi mã hóa giảm giá như **một line item âm**. Nếu lại lấy line discount từ metadata rồi trừ lần nữa, discount bị đếm đôi. Cần chuẩn hóa một mô hình:

- **Phương án A:** price lines dương + discount metadata.
- **Phương án B:** price lines + signed promotion adjustment lines.

Chọn **một** cách làm revenue net, có bridge để giải thích nguồn, không cộng chồng cả hai.

## 29. Đánh giá kết quả kinh doanh vượt ra ngoài doanh số thuần

Tổng net sau discount **1.402.400 VND** chưa nói chương trình khuyến mại có tốt hay không:

- Có thể số lượng mua tăng vì giảm giá, nhưng **gross margin giảm mạnh**.
- Một số khách có thể vẫn mua nếu không nhận coupon (**cannibalization**).
- Giá trị đơn tăng vì khách mua thêm hàng không cần thiết, dẫn tới **hoàn trả/churn** nhiều hơn.
- Coupon có thể được sử dụng chủ yếu bởi khách đã trung thành, làm giảm doanh thu tự nhiên.
- Những sản phẩm có chi phí fulfilment cao có thể có **contribution âm**.

### 29.1. Ví dụ biên lợi nhuận giả định, không gộp vào số liệu gốc

Giả sử **chi phí hàng bán và fulfilment biến đổi** của các sản phẩm được giữ sau trả hàng là **900.000 VND**, chưa gồm chi marketing và phí cố định:

\[
\mathrm{ContributionBeforeMarketing}
=1.312.400-900.000
=\boxed{412.400\text{ VND}}.
\]

Đây là **giả định bổ sung**; nếu tổng chi phí thay đổi do trả hàng và xử lý refund, phải đưa chi phí đó vào phép tính. **Không** gọi 412.400 là lợi nhuận ròng của doanh nghiệp.

### 29.2. Chiến dịch có làm doanh số tăng thêm không?

Số gross/net của đơn có coupon là **dữ liệu quan sát**, không tự cho biết khách sẽ mua gì **khi không có coupon**. Đánh giá tác động cần:

- **A/B holdout** phân bổ khách/đơn vị phù hợp trước khi áp mã.
- So **net contribution per assigned customer** hoặc outcome hợp lệ khác.
- Guardrail: hoàn trả, khiếu nại, giá trị đơn, mua lại và gian lận voucher.
- Không chỉ phân tích **người đã nhập coupon**, vì đó là tập chọn sau phân bổ và có thể khác nhu cầu với người không nhập.

Không suy “coupon tạo ra 1.402.400 VND doanh số tăng thêm” từ bốn đơn, vì một phần hoặc toàn bộ các đơn có thể vẫn xảy ra không cần giảm giá.

## 30. Dashboard và báo cáo vận hành nên có gì?

Một dashboard nên tách **ba tầng giá trị**:

| Tầng | Metric đề xuất | Chú thích cần thấy |
| --- | --- | --- |
| **Giá và ưu đãi** | Gross, line discounts, applied order coupons, effective discount rate | Nêu base của từng tỷ lệ %, funding source, SKU eligibility. |
| **Bán hàng đã ghi nhận** | Net before returns, order count, units, AOV, net per SKU | Chỉ đơn đủ điều kiện, không cộng coupon header vào net dòng. |
| **Hậu bán** | Canceled amount, return revenue reversal, net after returns, refund rate | Snapshot `as_of`, chốt kỳ và ngăn double count. |
| **Kinh tế** | Margin/contribution after variable costs, promotion cost, customer outcomes | Không đồng nhất doanh số với lợi nhuận hoặc uplift. |

### 30.1. Bảng đối soát tối thiểu

Cho kỳ fixture:

| Bước | VND |
| --- | ---: |
| Gross goods value | **1.770.000** |
| Trừ line discounts | **−234.000** |
| Subtotal sau giảm dòng | **1.536.000** |
| Trừ allocated order discounts | **−133.600** |
| Net sales before returns | **1.402.400** |
| Trừ return reversal có chứng từ | **−90.000** |
| Net sales after returns | **1.312.400** |

Hãy lưu **tổng tại header** và **phân bổ tại line** cùng `calculation_version`, `currency`, `as_of`; khi một chương trình thay quy tắc, có thể tính lại lịch sử hoặc so hai version minh bạch.

## 31. Những sai lầm thường gặp

1. **Trừ coupon toàn đơn một lần cho mỗi dòng**, khiến chiết khấu bị nhân bản.
2. **Cộng tổng net dòng rồi trừ coupon header lần nữa**, trừ hai lần một coupon.
3. **Tính coupon theo gross** khi policy quy định theo **subtotal sau giảm dòng**.
4. **Dùng `line_discount` theo đơn vị nhưng hiểu là tổng dòng**, hoặc ngược lại.
5. **Cộng các tỷ lệ % ở các tầng giảm giá**, dù mẫu số khác nhau.
6. **Dùng float cho tiền**, để sai số rounding lan qua hàng triệu dòng.
7. **ROUND từng dòng độc lập**, khiến coupon được phân bổ không khớp tổng header.
8. **Không có tie-break ổn định**, chạy lại dữ liệu cho phân bổ khác một đồng.
9. **Phân coupon vào dòng giá sau discount bằng 0**, sinh net âm.
10. **Không cap coupon theo giá trị đủ điều kiện**, để đơn có net âm giả.
11. **Phân discount vào gift card/shipping** dù policy loại trừ.
12. **Bỏ qua funding source**, khiến giá khách trả bị nhầm với revenue merchant.
13. **Dùng order header subtotal đã net discount rồi tiếp tục trừ line discount**, giảm doanh số hai lần.
14. **Lấy trung bình discount % các đơn**, thay vì tổng discount/tổng gross.
15. **Tính AOV trên số dòng hoặc số lượng sản phẩm**, không phải số đơn.
16. **Hoàn K theo giá niêm yết 100.000**, thay vì giá net 90.000 theo chính sách fixture.
17. **Trừ refund rồi lại trừ dòng coupon đã có trong giá net refunded**.
18. **JOIN order lines với nhiều refund events** mà không aggregate, làm nhân tiền.
19. **Gọi booking là recognized revenue** dù chưa fulfilment hoặc kế toán chưa ghi nhận.
20. **Dùng status hiện tại để tái tạo snapshot cũ**, gây data leakage theo thời gian.
21. **Đếm coupon requested như coupon applied**, dù chưa qua eligibility/cap.
22. **Xem doanh số có coupon là uplift do coupon gây ra**, không có counterfactual.

## 32. Bài tập vận dụng

**Bài 1–16** sử dụng đúng bộ dữ liệu bốn đơn của mục 4–9. **Bài 17–20** là tình huống độc lập hoặc thiết kế, không cộng thêm vào doanh số fixture. Tất cả số tiền VND, chưa VAT/shipping.

1. Giải thích khác biệt giữa gross dòng, chiết khấu trực tiếp dòng, coupon toàn đơn phân bổ và net dòng. Vì sao coupon phải được phân bổ?
2. Tính gross, tổng giảm dòng và subtotal sau giảm dòng của **O101**.
3. O101 có coupon **47.600 VND**. Tính tiền phân bổ coupon cho A/B/C và net từng dòng.
4. Kiểm tra hai cách tính net O101: từ tổng dòng sau phân bổ và từ gross trừ hai loại giảm giá.
5. O102 có subtotal sau line discount **300.000** và coupon **10.000**. Tính các phần phân bổ lý tưởng trước làm tròn cho D/E/F.
6. Dùng largest remainder để phân O102 coupon tới đồng nguyên; net D/E/F là bao nhiêu?
7. Vì sao không phân coupon O103 vào G? Tính net của H/I và tổng net O103.
8. Tính subtotal, coupon, net của O104; số tiền net sau mọi giảm giá cho **mỗi đơn vị K** là bao nhiêu?
9. Tính tổng gross, tổng line discounts, tổng order coupons và net trước trả hàng của bốn đơn.
10. Tính effective discount rate của toàn fixture trên gross, làm tròn hai chữ số sau dấu thập phân.
11. Tính line discount rate trên gross, order coupon rate trên subtotal sau giảm dòng. Vì sao không cộng thẳng hai tỷ lệ này?
12. Tổng có bao nhiêu **đơn, dòng và đơn vị sản phẩm**? Tính AOV sau chiết khấu trước hoàn.
13. Tính doanh số SKU K trước hoàn và doanh số O104 sau khi trả lại một sản phẩm K theo chính sách fixture.
14. Tính net sales toàn fixture sau khoản hoàn K **90.000 VND**.
15. Nếu JOIN coupon header của O101 vào ba dòng rồi `SUM(header_coupon)`, kết quả sai là bao nhiêu? Lệch bao nhiêu so với coupon đúng?
16. Một người tính net bằng cách **cộng net đã phân bổ 1.402.400 rồi trừ tiếp coupon 133.600**. Giá trị sai là bao nhiêu và sai vì nguyên nhân gì?
17. **Tình huống độc lập:** giảm 10% rồi giảm tiếp 10% trên số dư từ giá 100.000 VND. Giá cuối và discount hiệu dụng là bao nhiêu?
18. **Tình huống độc lập:** đơn đủ điều kiện còn 70.000 VND nhưng coupon requested 100.000, policy cho phép cap đến 0. Coupon applied và net là bao nhiêu?
19. Liệt kê **sáu invariant/QA** để bảo đảm tính đúng doanh số cấp dòng/đơn, gồm ít nhất một kiểm tra rounding, một kiểm tra refund và một kiểm tra thời gian.
20. Viết một báo cáo 4–6 câu gửi quản lý nêu gross, hai tầng discount, net trước/sau hoàn, giới hạn về doanh thu kế toán và một khuyến nghị đánh giá hiệu quả coupon.

### Tự đối chiếu

1. Gross \(G_i=q_ip_i\); giảm dòng \(L_i\) làm cơ sở \(B_i=G_i-L_i\); coupon cấp đơn được chia thành \(A_i\); net \(N_i=B_i-A_i\). Phân bổ giúp tổng doanh số theo **SKU** khớp tổng đơn, đồng thời biết phần giảm liên quan tới dòng khi refund.
2. O101 gross \(240.000+180.000+100.000=\boxed{520.000}\); giảm dòng \(24.000+20.000=\boxed{44.000}\); subtotal \(520.000-44.000=\boxed{476.000}\).
3. Coupon A \(47.600(216/476)=\boxed{21.600}\); B \(47.600(160/476)=\boxed{16.000}\); C \(\boxed{10.000}\). Net A **194.400**, B **144.000**, C **90.000**.
4. Tổng dòng \(194.400+144.000+90.000=\boxed{428.400}\). Gross trừ discount \(520.000-44.000-47.600=\boxed{428.400}\).
5. D **5.000**; E **3.333,333…**; F **1.666,667…** đồng. Phần lẻ cần phân tiếp, không chỉ floor toàn bộ.
6. Floor D 5.000/E 3.333/F 1.666 còn thiếu **1 đồng**; F có phần dư lớn nhất nên coupon D **5.000**, E **3.333**, F **1.667**. Net D **145.000**, E **96.667**, F **48.333**; tổng **290.000**.
7. G có gross 80.000 và giảm dòng 80.000 nên **B_G=0**, coupon phân bổ bằng 0. H 150.000−15.000=**135.000**, I 50.000−5.000=**45.000**, tổng O103 **180.000**.
8. O104 gross **600.000**, giảm dòng **40.000**, base **560.000**, coupon **56.000**, net **504.000**. Dòng K có net **180.000** cho 2 sản phẩm, nên **90.000 VND/đơn vị K**.
9. Gross **1.770.000**, giảm dòng **234.000**, coupon toàn đơn **133.600**, net trước trả **1.402.400 VND**.
10. Tổng giảm \(234.000+133.600=367.600\), tỷ lệ \(367.600/1.770.000\approx\boxed{20,77\%}\).
11. Giảm dòng \(234.000/1.770.000\approx\boxed{13,22\%}\); coupon trên subtotal \(133.600/1.536.000\approx\boxed{8,70\%}\). Hai tỷ lệ khác mẫu số, không cộng thành 21,92% để gọi effective discount rate.
12. **4 đơn, 11 dòng, 14 sản phẩm**. AOV \(1.402.400/4=\boxed{350.600\text{ VND/đơn}}\).
13. SKU K net trước hoàn **180.000**, hoàn một K theo giá net 90.000 nên doanh số O104 sau hoàn \(504.000-90.000=\boxed{414.000}\). Phần K còn lại net **90.000**.
14. Tổng sau hoàn \(1.402.400-90.000=\boxed{1.312.400\text{ VND}}\).
15. Coupon header bị lặp ba lần: \(3\times47.600=\boxed{142.800}\), lớn hơn đúng **95.200 VND**; do JOIN header vào từng line rồi SUM.
16. Kết quả sai \(1.402.400-133.600=\boxed{1.268.800}\). Coupon đã nằm trong net từng dòng, nên trừ lần nữa là **double counting**.
17. \(100.000\times0,9\times0,9=\boxed{81.000}\); giảm thực \(19.000/100.000=\boxed{19\%}\), không phải 20%.
18. Coupon applied \(\min(100.000,70.000)=\boxed{70.000}\), net \(70.000-70.000=\boxed{0}\), với giả định đơn được phép sử dụng coupon.
19. Ví dụ: **unique** line/header IDs; `qty>0`, `0≤line_discount≤gross`; **coupon applied≤eligible subtotal**; sum allocated per order = header coupon; all line nets ≥0; gross−line discounts−coupon=net ở mỗi đơn/tổng; `refund_id/economic_impact_key` không trùng; sum refunds≤net được hoàn; `posted_at≤as_of` và status phù hợp tại cutoff; currency/tax/funding/version nhất quán.
20. Ví dụ: “Trong bộ dữ liệu giả định bốn đơn, doanh số hàng hóa trước ưu đãi là **1.770.000 VND**. Giảm trực tiếp theo dòng **234.000 VND** còn **1.536.000 VND**, sau phân bổ thêm coupon cấp đơn **133.600 VND** thì doanh số sau chiết khấu đạt **1.402.400 VND**. Một sản phẩm K của O104 được trả theo giá net **90.000 VND**, đưa doanh số sau trả hàng còn **1.312.400 VND** tại snapshot có sự kiện hoàn đã xác nhận. Đây là **doanh số order-cohort theo chính sách fixture**, chưa tự đồng nhất với doanh thu kế toán hoặc lợi nhuận. Đề xuất đối soát refund, VAT/funding và thử nghiệm hiệu quả coupon trên **net contribution per customer** với nhóm đối chứng nếu muốn ước lượng giá trị tăng thêm.”

## Ghi nhớ

**Doanh số sau chiết khấu phải được tính một lần ở từng tầng và đối soát chính xác giữa dòng hàng và đơn.** Bắt đầu từ \(G_i=q_ip_i\), trừ **giảm trực tiếp dòng** để có \(B_i\), kiểm tra coupon cấp đơn **thực áp dụng**, rồi **phân bổ coupon theo cơ sở đủ điều kiện** bằng quy tắc đồng nguyên có **largest remainder**; doanh số dòng là \(N_i=B_i-A_i\). Trong ví dụ, **gross 1.770.000 − giảm dòng 234.000 − coupon đơn 133.600 = 1.402.400 VND** trước trả hàng, sau một khoản hoàn **90.000 VND** còn **1.312.400 VND**. Không trừ coupon header lần hai, không cộng các tỷ lệ % khác mẫu số, không chia voucher vào dòng net 0, không hoàn hàng theo giá niêm yết nếu khách chỉ thanh toán giá sau ưu đãi. Luôn ghi rõ **grain, currency, policy, funding, thời điểm chốt và revenue basis** trước khi dùng dữ liệu để khuyến nghị kinh doanh.
