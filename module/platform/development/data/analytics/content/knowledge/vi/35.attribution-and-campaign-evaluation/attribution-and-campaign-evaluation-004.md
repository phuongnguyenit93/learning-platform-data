# Phát hiện một đơn hàng được nhiều kênh cùng ghi nhận

## Mục tiêu học tập

Một nền tảng thuê bất động sản ghi nhận **8 đơn đặt thuê hợp lệ** trong một tuần. Báo cáo từ Paid Search, Email, Social, Organic Search, Direct và Affiliate lại cộng được **15 đơn “được ghi nhận bởi kênh”**. Nếu cộng doanh thu trong từng báo cáo kênh, số tiền còn có thể lớn hơn giá trị thực tế của 8 đơn. **Có phải có 15 đơn hàng? Hay một đơn đang được nhiều kênh cùng nhận công?**

Bài học trong chương **Quy gán và đánh giá chiến dịch** của dịch vụ **DATA_ANALYTICS** hướng dẫn cách trả lời bằng dữ liệu: xác định *grain* đúng, tìm một đơn có từ hai kênh khác nhau cùng ghi nhận, phân biệt sự kiện bị gửi lặp với nhiều tiếp xúc marketing hợp lệ, đối soát vào sổ đơn hàng và lựa chọn một quy tắc attribution không tự nhân số đơn hoặc tiền.

Sau bài, bạn có thể:

1. Phân biệt **đơn hàng vật lý**, **ghi nhận chuyển đổi của kênh**, **marketing touchpoint**, **retry/duplicate event** và **multi-channel attribution**.
2. Định nghĩa khóa `order_id`, `canonical_user_id`, `touch_id`, `channel`, conversion time, attribution window, timezone và snapshot đủ dữ liệu.
3. Phát hiện **≥2 kênh khác nhau nhận công cho cùng một `order_id`** bằng SQL, đồng thời nhận ra **hai touchpoints thuộc một kênh** không phải multi-channel.
4. Tính được các lớp đếm: **18 raw claim rows → 16 unique touchpoints → 15 order–channel memberships → 8 unique orders**, từ một bảng giả định tự chứa.
5. Đối soát **8.000.000 VND giá trị đơn thực** với doanh thu kênh được nhận công lặp; phân biệt chênh lệch đếm lặp với **giá trị tăng thêm do quảng cáo**.
6. Áp dụng **first-touch**, **last-touch** và **linear credit theo kênh riêng biệt**, kiểm tra bất biến tổng credit trên mỗi đơn bằng 1 và tổng giá trị phân bổ bằng ledger.
7. Viết truy vấn PostgreSQL, mã Python/pandas và R để tái tạo kết quả, kiểm tra duplicate IDs, chọn touchpoint hợp lệ và báo ngoại lệ.
8. Biết các giới hạn: cross-device identity, trễ dữ liệu, hủy/hoàn, thay đổi cửa sổ attribution, offline conversions, last-click bias, platform self-reporting và thiếu counterfactual.

**Tất cả ngày, mã đơn, kênh, touchpoint và số tiền trong bài đều giả định để học tập**, không phải dữ liệu nội bộ hay báo cáo kinh doanh đã được kiểm định. Đây là bài về cách chuyển câu hỏi kinh doanh thành quy trình phân tích bằng SQL/Python/R và đề xuất cách đối soát có căn cứ; không thực hiện Content QA STEP 6 trong phạm vi viết bài.

## 1. Một đơn có thể được nhiều kênh ghi nhận mà không có thêm đơn mới

### 1.1. Ba loại số đếm không thể dùng thay nhau

Giả sử khách U01:

1. Ngày 08/10, đến từ quảng cáo tìm kiếm trả phí (*Paid Search*).
2. Ngày 09/10, mở đường dẫn trong Email.
3. Ngày 10/10, hoàn tất đơn thuê **O101**.

Hai kênh có thể cùng báo: “Tôi đã có đóng góp vào đơn O101”. Đây là **hai claims về một đơn**. Điều đó **không tạo thêm một đơn thứ hai trong booking ledger**.

| Khái niệm | Grain hợp lý | Ví dụ O101 |
|---|---|---|
| **Đơn đặt thuê hợp lệ** | Một `order_id` duy nhất | **1 đơn** O101 |
| **Touchpoint** | Một tương tác có `touch_id` riêng | **2** touchpoints: Paid Search, Email |
| **Order–channel membership** | Một cặp `(order_id,channel)` duy nhất | **2** cặp: (O101,Paid Search), (O101,Email) |
| **Credit attribution** | Trọng số gán cho channel trên một order | Tùy mô hình: 1/0, 0/1 hoặc 0,5/0,5 |
| **Incremental order** | Chênh lệch so với chính sách đối chứng hợp lệ | **Không thể suy ra** chỉ từ các claims |

**Câu hỏi “đơn nào bị hai kênh ghi nhận?” thuộc kiểm toán attribution**, không tự xác định chiến dịch nào *gây ra* booking. Để đo incrementality thường cần randomized holdout hoặc một thiết kế nhân quả có giả định phù hợp.

### 1.2. Bốn tầng dễ bị lẫn

Ta tách:

- **Tầng 0 — Raw receipt rows:** thông điệp từ SDK, webhook, export của các nền tảng, có thể cùng một `touch_id` được gửi/nhập nhiều lần.
- **Tầng 1 — Unique logical touchpoints:** mỗi `touch_id` hợp lệ chỉ tính một lần sau dedup kỹ thuật; nhiều touchpoint khác ID vẫn tồn tại.
- **Tầng 2 — Unique order–channel claims:** một kênh có thể chạm cùng một đơn hai lần; chỉ tính **một membership** cho mục tiêu “bao nhiêu kênh nhận công cho đơn này”.
- **Tầng 3 — Ledger orders:** mỗi đơn hợp lệ được tính **một lần** và mang một khoản giá trị tài chính đã xác minh.

Một đơn có **hai Paid Search touches** là **hai touchpoints** nhưng chỉ có **một channel membership**. Một đơn có **một Paid Search và một Email** là **hai channel memberships**. **Dedup kỹ thuật và phân bổ công theo kênh là hai thao tác khác nhau**, không nên gộp thành một `DISTINCT` thiếu định nghĩa.

### 1.3. Khi nào thật sự có lỗi double counting?

**Multi-touch hợp lệ:** Hai kênh tham gia vào hành trình của cùng một đơn. Báo cáo “số đơn có tiếp xúc với kênh X” được phép đếm O101 ở cả Paid Search và Email, **miễn có nhãn rõ và không cộng các dòng kênh thành tổng đơn duy nhất**.

**Double counting trong dashboard:** Cộng `COUNT(DISTINCT order_id)` của từng channel để báo “total orders” toàn công ty. Vì các tập channel **chồng lấn**, tổng bị phồng.

**Technical duplication:** Một event/touch claim bị SDK retry ghi hai bản giống nhau, khiến cả số touchpoints và revenue “attributed” bị nhân.

**Duplicate business order:** Cùng một giao dịch thật bị tạo thành **hai order IDs khác nhau** trong ledger, ví dụ lỗi retry API tạo hai booking records. Đây là lỗi **khác**, cần đối soát transaction/payment/reference keys, không thể giải quyết chỉ bằng phân bổ credit kênh.

## 2. Thiết kế phép đo và khóa dữ liệu

### 2.1. Định nghĩa business order

Trong bài, một **đơn hợp lệ** là `order_id` duy nhất:

- Thuộc đúng tenant và phạm vi chiến dịch đang phân tích.
- Có trạng thái `VALID` tại **ledger snapshot được chốt**.
- Xảy ra trong cửa sổ đo đã công bố.
- Có `canonical_user_id` xác định theo chính sách identity hợp lệ.
- Có `net_order_value_vnd` không âm và đã xử lý khoản hủy/hoàn theo định nghĩa giá trị của bài.

**Giá trị đơn ở toy là `net_order_value_vnd` để đối soát; không gọi là lợi nhuận hay contribution margin.** Nếu hệ thống thật có GMV, recognized revenue, margin và refund riêng, cần xác định rõ số nào đang được phân bổ. Một đơn có thể mang giá trị âm do điều chỉnh hoặc 0 sau hoàn toàn bộ, khi đó kiểm toán giá trị khác với kiểm toán số conversion.

### 2.2. Định nghĩa touch claim đủ điều kiện

Giả định một bảng `channel_order_claims` có:

| Trường | Mục đích |
|---|---|
| `receipt_row_id` | Khóa **lần nhận vào kho**; hai bản retry có ID receipt khác nhau. |
| `touch_id` | Định danh **sự kiện tương tác logic**; bản retry giữ cùng touch ID. |
| `order_id` | Đơn mà kênh báo mình tham gia/nhận công. |
| `canonical_user_id` | User của touch; phải khớp user trên đơn theo policy. |
| `channel` | Tên kênh đã canonicalize, ví dụ `Paid Search` và `Email`. |
| `touch_at` | Thời điểm tương tác, không phải thời điểm data được ingest. |
| `source_system` | Nguồn gửi claim, giúp tạo namespace cho event ID. |
| `ingested_at` | Thời điểm kho nhận; dùng cho watermark và audit event đến trễ. |

Với dữ liệu thật, `touch_id` có thể chỉ duy nhất **trong từng source_system/tenant**; khóa kỹ thuật thích hợp thường là `(tenant_id,source_system,touch_id)`. Bộ toy giả định `touch_id` **duy nhất toàn bộ phạm vi bài**.

### 2.3. Cửa sổ attribution và thời điểm cutoff

Giả định:

- Đơn được đặt từ **10/10 đến 17/10/2026** trong toy.
- Múi giờ nghiệp vụ **Asia/Ho_Chi_Minh**.
- Một touch đủ điều kiện nếu xảy ra trong **7 ngày ngay trước đơn**:

\[
\boxed{
\operatorname{order\_at}-7\text{ ngày}
\le\operatorname{touch\_at}
<\operatorname{order\_at}
}.
\]

- Giới hạn trên là **strictly before order**, loại touch phát sinh sau conversion.
- Snapshot giả định đã chứa đủ 18 receipt rows trước khi khóa báo cáo, và ledger tại snapshot đã xác minh cả 8 đơn hợp lệ, không có hoàn/hủy muộn chưa phản ánh.
- Các nguồn trong toy thống nhất định nghĩa `channel`; không có untrusted cross-device link.

**Bán kính 7 ngày là chính sách minh họa**, không phải giá trị luôn phù hợp cho thuê bất động sản; chu kỳ tìm nhà có thể dài hơn. Attribution window dài hơn có thể khiến một đơn được **nhiều kênh claim hơn**, nhưng không làm số đơn ledger tăng.

### 2.4. Bất biến cần giữ

Ký hiệu:

- `O`: tập order IDs hợp lệ từ ledger.
- `C(o)`: tập **kênh phân biệt** có touch claim hợp lệ gắn với order `o`.
- `T(o)`: tập **touch IDs phân biệt** hợp lệ của order `o`.

Ta cần phân biệt:

\[
N_{\mathrm{orders}}=|O|,
\quad
N_{\mathrm{memberships}}=\sum_{o\in O}|C(o)|,
\quad
N_{\mathrm{touches}}=\sum_{o\in O}|T(o)|.
\]

Nếu không có order nào thiếu channel thì:

\[
N_{\mathrm{memberships}}\ge N_{\mathrm{orders}}.
\]

**Khi chỉ cộng membership vào một “tổng đơn” không dedup, phần phồng bằng:**

\[
\boxed{
E_{\mathrm{count}}
=\sum_{o\in O}\big(|C(o)|-1\big)
}.
\]

Nếu có order không có bất cứ channel hợp lệ nào, tổng membership có thể **nhỏ hơn** tổng ledger. Khi đó nên giữ hạng `Unattributed`/`Unknown` hoặc reporting policy rõ ràng; đừng tự giả định mọi order đều có touch.

## 3. Bộ dữ liệu giả định: 8 đơn, 16 touches và 18 dòng raw

### 3.1. Booking ledger — nguồn chuẩn về số đơn và giá trị

Mỗi đơn có **một dòng** ở snapshot cuối; tên `U01`...`U08` là user ID giả định. Tất cả đơn đều ở trạng thái `VALID`:

| Order | User | Ordered at (+07) | Net order value (VND) |
|---|---|---|---:|
| **O101** | U01 | 10/10/2026 12:00 | **1.200.000** |
| **O102** | U02 | 11/10/2026 15:00 | **800.000** |
| **O103** | U03 | 12/10/2026 10:00 | **1.500.000** |
| **O104** | U04 | 13/10/2026 20:00 | **900.000** |
| **O105** | U05 | 14/10/2026 12:00 | **1.100.000** |
| **O106** | U06 | 15/10/2026 09:00 | **700.000** |
| **O107** | U07 | 16/10/2026 18:00 | **1.300.000** |
| **O108** | U08 | 17/10/2026 14:00 | **500.000** |
| **Tổng ledger** | **8 user** | **8 đơn** | **8.000.000** |

\[
\boxed{
N_{\mathrm{ledger}}=8,\qquad
V_{\mathrm{ledger}}=8.000.000\text{ VND}
}.
\]

**Không thể thay số liệu chuẩn này bằng tổng “attributed revenue” tự báo từ các kênh**, vì đó là các tập có thể chồng lấn.

### 3.2. Danh sách 16 touchpoints logic

Tất cả touch xảy ra **trước order** và trong 7 ngày; user của touch trùng user của order. Bảng dưới liệt kê mỗi touch ID **một lần**:

| Touch ID | Order | Channel | Touch at (+07) |
|---|---|---|---|
| **T01** | O101 | Paid Search | 08/10 09:00 |
| **T02** | O101 | Email | 09/10 18:00 |
| **T03** | O102 | Social | 06/10 09:00 |
| **T04** | O102 | Paid Search | 10/10 11:00 |
| **T05** | O103 | Organic Search | 09/10 08:00 |
| **T06** | O104 | Email | 09/10 10:00 |
| **T07** | O104 | Social | 10/10 15:00 |
| **T08** | O104 | Paid Search | 13/10 18:00 |
| **T09** | O105 | Direct | 14/10 08:00 |
| **T10** | O106 | Paid Search | 11/10 08:00 |
| **T11** | O106 | Paid Search | 14/10 09:00 |
| **T12** | O107 | Affiliate | 12/10 10:00 |
| **T13** | O107 | Email | 15/10 16:00 |
| **T14** | O108 | Organic Search | 12/10 13:00 |
| **T15** | O108 | Paid Search | 15/10 10:00 |
| **T16** | O108 | Email | 16/10 19:00 |

Để minh họa lỗi ingestion, giả định nhận thêm **hai receipt rows**:

- Một bản **retry của `T02`** (O101, Email), giữ nguyên `touch_id` và mọi trường nội dung quan trọng.
- Một bản **retry của `T07`** (O104, Social), cũng giữ nguyên `touch_id` và nội dung.

Vì thế:

\[
\boxed{
18\text{ raw receipt rows}
-2\text{ duplicate retry rows}
=16\text{ logical touchpoints}
}.
\]

**T10 và T11 không phải duplicate kỹ thuật:** chúng có **hai touch IDs và timestamps khác nhau**, cùng thuộc Paid Search và cùng gắn O106. Để phát hiện **đa kênh**, ta sẽ gộp chúng thành **một membership `(O106,Paid Search)`** — nhưng không xóa dấu vết của hai touchpoints khi phân tích hành trình.

### 3.3. Bảng kiểm tra theo đơn

| Order | Raw receipt rows | Unique touch IDs | Unique channels | Những kênh claim đơn |
|---|---:|---:|---:|---|
| O101 | **3** | 2 | **2** | Paid Search, Email |
| O102 | 2 | 2 | **2** | Social, Paid Search |
| O103 | 1 | 1 | **1** | Organic Search |
| O104 | **4** | 3 | **3** | Email, Social, Paid Search |
| O105 | 1 | 1 | **1** | Direct |
| O106 | **2** | **2** | **1** | Paid Search, Paid Search |
| O107 | 2 | 2 | **2** | Affiliate, Email |
| O108 | 3 | 3 | **3** | Organic Search, Paid Search, Email |
| **Tổng** | **18** | **16** | **15** | **8 unique order IDs** |

**Có 5 đơn được từ hai kênh khác nhau cùng claim:** **O101, O102, O104, O107, O108**.

\[
\boxed{
\frac{5}{8}=62{,}5\%
}
\]

là **tỷ lệ đơn multi-channel trong bộ toy**.

**O106 không phải multi-channel**, dù có hai touchpoints và hai dòng raw, vì cả hai là Paid Search.

### 3.4. Vì sao “15 channel-conversions” không bằng 15 đơn?

Số unique `(order_id,channel)` bằng:

\[
2+2+1+3+1+1+2+3=\boxed{15}.
\]

Nhưng ledger chỉ có 8 đơn. Nếu báo `COUNT(DISTINCT order_id)` theo từng channel rồi cộng hàng:

\[
\boxed{
E_{\mathrm{count}}=15-8=7\text{ lượt ghi nhận trùng giữa các kênh}
}.
\]

Phần trăm “phồng” so với ledger:

\[
\frac{15-8}{8}\times100\%
=\boxed{87{,}5\%}.
\]

**Đây không phải “tỷ lệ 87,5% đơn bị lặp”.** Tỷ lệ đơn **có ít nhất hai kênh nhận công** là **62,5%**. **87,5%** là phần **thừa của tổng membership so với số đơn ledger**; một đơn được ba kênh nhận công đóng góp **2 lượt thừa**, không chỉ 1.

### 3.5. Phân biệt “số đơn có nhiều claims” và “số đơn đa kênh”

Nếu chỉ viết:

```sql
HAVING COUNT(*) >= 2
```

trên raw receipt rows, ta có **6 đơn**: O101, O102, O104, **O106**, O107, O108.

**Sai lầm:** O106 có hai Paid Search touches nên bị nhận là “đa kênh”, dù chỉ **một tên kênh phân biệt**.

Quy tắc phát hiện **đúng** là:

```sql
HAVING COUNT(DISTINCT channel) >= 2
```

**sau khi** giới hạn vào ledger orders hợp lệ và claims đúng user, đúng attribution window, đúng snapshot. Kết quả là **5 đơn**.

### 3.6. Trạng thái “được hai kênh ghi nhận” có nghĩa gì?

Cần tách hai thông điệp:

1. **Sự thật kiểm toán:** Paid Search và Email đều có claim hợp lệ cho O101; cả hai có thể hiện diện trong customer journey.
2. **Quyết định reporting:** Khi báo tổng số đơn duy nhất và giá trị sổ sách, O101 **chỉ được tính một lần**; nếu cần báo contribution per channel, phải ghi rõ phương pháp phân bổ credit.

**Không kết luận** chỉ từ O101 rằng một kênh đã “ăn cắp công” của kênh kia, quảng cáo là gian lận hay hai kênh đều **làm tăng** xác suất đặt thuê. Đó là những câu hỏi cần bằng chứng khác.

## 4. Hai kiểu phồng số liệu: số đơn và giá trị đơn

### 4.1. Đếm theo nguồn thô: sai ở hai tầng

Nếu JOIN thẳng 18 raw claim rows với 8 ledger orders, rồi:

```sql
SELECT COUNT(*), SUM(order_value_vnd)
FROM raw_claims
JOIN orders USING (order_id);
```

thì **mỗi claim row** có thể mang toàn bộ giá trị đơn dù đơn đó chỉ xảy ra một lần. Trong toy, truy vấn thô như vậy cho:

\[
\boxed{
18\text{ rows},\qquad
16.900.000\text{ VND}
}.
\]

**Điều này không phải doanh thu thật**. Nó nhân giá trị đơn theo số lượng dòng claim, trong đó có cả hai bản retry.

### 4.2. Bỏ retry nhưng vẫn nhân theo touchpoints

Nếu dedup đúng `touch_id`, còn 16 logical touches. Nhưng mỗi touch vẫn tham chiếu nguyên giá trị đơn:

\[
\boxed{
16\text{ touches},\qquad
14.800.000\text{ VND if counted at touch grain}
}.
\]

So với ledger 8 triệu:

\[
14{,}8-8{,}0=6{,}8\text{ triệu VND thừa}.
\]

**Dedup kỹ thuật không tự xử lý multi-touch attribution**. O106 vẫn có hai lần Paid Search hợp lệ nên giá trị O106 vẫn bị nhân 2 nếu tổng ở touch grain.

### 4.3. Gom một lần trên mỗi order–channel

Khi gom `DISTINCT(order_id,channel)`:

\[
\boxed{
15\text{ memberships},\qquad
14.100.000\text{ VND if each channel claims full order value}
}.
\]

Giá trị bị ghi trùng giữa các kênh:

\[
14{,}1-8{,}0
=\boxed{6{,}1\text{ triệu VND thừa}}.
\]

Phần trăm phồng giá trị:

\[
\frac{14{,}1-8{,}0}{8{,}0}
\times100\%
=\boxed{76{,}25\%}.
\]

**Không trộn 76,25% và 87,5%**:

- **87,5%** là độ phồng **số lượt order-channel** so với số order.
- **76,25%** là độ phồng **giá trị đơn được claim đầy đủ** khi cộng từng kênh; mức này khác vì giá trị các đơn không bằng nhau.

### 4.4. Bảng đối soát qua bốn tầng

| Tầng dữ liệu | Grain tổng hợp | Số dòng/lượt | Tổng giá trị nếu mỗi dòng mang đầy đủ order value |
|---|---|---:|---:|
| **Raw receipt** | Mỗi dòng event nhận | **18** | **16.900.000** |
| **Logical touchpoint** | Unique `touch_id` | **16** | **14.800.000** |
| **Channel membership** | Unique `(order_id,channel)` | **15** | **14.100.000** |
| **Order ledger** | Unique `order_id` | **8** | **8.000.000** |

Chênh lệch ở mỗi bước có nguyên nhân khác:

1. `18\to16`: **hai retry duplicates**.
2. `16\to15`: **O106 có hai Paid Search touches** nhưng một channel.
3. `15\to8`: **nhiều kênh cùng claim một số order**.

**Đối soát nguồn nào cũng cần giữ khả năng drill-down từ một số phồng về `order_id` và các `touch_id` cụ thể.**

### 4.5. Phân bố membership và “đơn đa kênh”

Số kênh phân biệt trên mỗi đơn:

| Số kênh claim đơn | Số đơn | Những đơn |
|---:|---:|---|
| **1** | **3** | O103, O105, O106 |
| **2** | **3** | O101, O102, O107 |
| **3** | **2** | O104, O108 |
| **Tổng** | **8** | — |

Kiểm tra:

\[
3(1)+3(2)+2(3)=15\text{ memberships}.
\]

Extra claims:

\[
3(1-1)+3(2-1)+2(3-1)=3+4=\boxed{7}.
\]

**Không nên gọi tất cả 7 là “7 đơn gian lận”**. Đó là **7 lượt membership thừa khi cộng chéo channel**, không phải 7 order records hay 7 khách giả.

## 5. Tổng đơn theo từng kênh không được cộng thành total orders

### 5.1. Báo cáo “đơn có tiếp xúc với kênh” có thể đúng

Sau khi lấy unique `order_id,channel`:

| Channel | Số đơn mà kênh có claim | Giá trị đơn nếu kênh nhận full credit (VND) |
|---|---:|---:|
| **Paid Search** | **5** | **4.100.000** |
| **Email** | **4** | **3.900.000** |
| **Social** | **2** | **1.700.000** |
| **Organic Search** | **2** | **2.000.000** |
| **Direct** | **1** | **1.100.000** |
| **Affiliate** | **1** | **1.300.000** |
| **Tổng cột** | **15** | **14.100.000** |

**Mỗi hàng riêng có thể hợp lệ** nếu tên metric là **“orders touched by channel”** hoặc **“gross claimed order value”**. Nhưng hàng **tổng không phải 15 unique orders hay 14,1 triệu VND ledger**.

### 5.2. Tập hợp chồng lấn: vì sao không cộng độc lập?

Ví dụ:

\[
P=\{O101,O102,O104,O106,O108\}
\]

là các đơn có Paid Search claim.

\[
E=\{O101,O104,O107,O108\}
\]

là các đơn có Email claim.

\[
P\cap E=\{O101,O104,O108\}
\]

gồm **3 đơn được cả Paid Search và Email claim**.

Theo nguyên tắc bao hàm–loại trừ:

\[
|P\cup E|
=|P|+|E|-|P\cap E|
=5+4-3=\boxed{6}.
\]

**Paid Search + Email có 9 channel memberships nhưng chỉ 6 unique orders trong hợp hai kênh ấy.** Với sáu kênh, các giao cắt nhiều chiều phức tạp hơn; đơn giản và chính xác nhất để đếm tổng là **`COUNT(DISTINCT order_id)` trên ledger/tập join đúng grain**.

### 5.3. Pairwise overlap không phải tổng số duplicate độc lập

Một ma trận đồng xuất hiện có thể báo:

| Cặp kênh | Số unique orders thuộc cả hai |
|---|---:|
| **Paid Search & Email** | **3** |
| **Paid Search & Social** | **2** |
| **Email & Social** | **1** |
| **Email & Affiliate** | **1** |
| **Paid Search & Organic Search** | **1** |
| **Email & Organic Search** | **1** |

**Không cộng các giao cắt cặp** rồi nói đó là số đơn đa kênh. O104 thuộc cả Paid–Email, Paid–Social và Email–Social, nên xuất hiện **ba lần ở ba cặp**. O108 cũng xuất hiện ở ba cặp Paid–Email, Paid–Organic và Email–Organic.

### 5.4. Chỉ số nên hiển thị cùng nhau

- **`unique_valid_orders` = 8** — số đơn ledger.
- **`order_channel_memberships` = 15** — số cặp order–channel.
- **`multi_channel_order_count` = 5** — số order với ≥2 kênh.
- **`multi_channel_order_rate` = 5/8 = 62,5%**.
- **`excess_channel_claims` = 15−8 = 7** — chỉ áp dụng khi mọi ledger order có ≥1 eligible claim.
- **`raw_duplicate_receipts` = 18−16 = 2**.
- **`unassigned_orders` = 0** trong toy — tất cả 8 orders có một hoặc nhiều claims.
- **`net_ledger_order_value` = 8.000.000 VND**.

Những số này có ý nghĩa khác nhau, nên **không đặt tên chung là “duplicate conversions”** mà không nói tầng nào đang được kiểm tra.

## 6. Phân bổ credit attribution mà không nhân đơn

### 6.1. Credit-conservation trên mỗi order

Với order `o`, chọn các kênh đủ điều kiện `C(o)` và trọng số `w_{o,c}` sao cho:

\[
\boxed{
w_{o,c}\ge0,\qquad
\sum_{c\in C(o)}w_{o,c}=1
}.
\]

Khi đó:

\[
\operatorname{AttributedOrders}_c
=\sum_{o\in O}w_{o,c},
\]

\[
\operatorname{AttributedValue}_c
=\sum_{o\in O}w_{o,c}V_o,
\]

với `V_o` là **net order value từ ledger**.

Nếu mọi order có attribution hợp lệ và credit bảo toàn:

\[
\boxed{
\sum_c\operatorname{AttributedOrders}_c=8
},
\]

\[
\boxed{
\sum_c\operatorname{AttributedValue}_c
=8.000.000\text{ VND}
}.
\]

**Điều kiện:** Nếu một số đơn không có touch, có thể tạo kênh `Unattributed` với credit 1 hoặc ghi rõ phần không được phân bổ. Nếu chia đều và làm tròn ở mỗi dòng, cần kiểm tra sai số làm tròn trước khi khẳng định tổng exact.

### 6.2. First-touch attribution

**First-touch** gán `w=1` cho channel của **touch sớm nhất trước conversion** trong cửa sổ đã chốt, 0 cho kênh còn lại. Ở order có hai touches cùng timestamp, phải dùng tie-breaker ổn định, ví dụ `touch_id`, không phụ thuộc thứ tự trả về của SQL.

| Order | First valid touch channel |
|---|---|
| O101 | Paid Search |
| O102 | Social |
| O103 | Organic Search |
| O104 | Email |
| O105 | Direct |
| O106 | Paid Search |
| O107 | Affiliate |
| O108 | Organic Search |

First-touch có thể hữu ích để kể câu chuyện **kênh giới thiệu hành trình**, nhưng một touch trước conversion không đồng nghĩa kênh đã gây ra booking.

### 6.3. Last-touch attribution

**Last-touch** gán `w=1` cho channel của touch **muộn nhất nhưng vẫn trước order**.

| Order | Last valid touch channel |
|---|---|
| O101 | Email |
| O102 | Paid Search |
| O103 | Organic Search |
| O104 | Paid Search |
| O105 | Direct |
| O106 | Paid Search |
| O107 | Email |
| O108 | Email |

Nếu chính sách báo cáo là **last non-direct**, kết quả có thể khác. Toy này dùng **last-touch gồm Direct**, vì mọi channel trong bảng có thể nhận credit. Không thay định nghĩa giữa các lần chạy rồi so trend như thể không có thay đổi.

### 6.4. Linear attribution trên **kênh phân biệt**

Để tránh kênh có nhiều lần ghi cùng một order nhận trọng số quá lớn chỉ vì có nhiều touchpoints, ví dụ chọn:

\[
\boxed{
w_{o,c}=\frac1{|C(o)|}
\quad\text{nếu }c\in C(o)
}.
\]

Khi đó:

| Order | Credit theo channel |
|---|---|
| O101 | Paid Search **1/2**, Email **1/2** |
| O102 | Social **1/2**, Paid Search **1/2** |
| O103 | Organic Search **1** |
| O104 | Email **1/3**, Social **1/3**, Paid Search **1/3** |
| O105 | Direct **1** |
| O106 | Paid Search **1** (dù có T10 và T11) |
| O107 | Affiliate **1/2**, Email **1/2** |
| O108 | Organic Search **1/3**, Paid Search **1/3**, Email **1/3** |

**Linear theo touchpoint** là một chính sách khác: O106 có hai touches Paid Search nên nếu chia 1/2 theo hai touchpoints thì Paid Search vẫn nhận tổng 1; nhưng ở đơn có nhiều kênh và không đều số touch, linear theo touchpoint có thể ưu ái kênh gửi nhiều chạm hơn. Bài chọn **linear trên unique order–channel memberships**, không trộn hai định nghĩa.

### 6.5. Kết quả ba mô hình trên cùng 8 đơn

| Channel | First-touch credit (đơn) | First-touch value (VND) | Last-touch credit (đơn) | Last-touch value (VND) | Linear channel credit (đơn quy đổi) | Linear value (VND, xấp xỉ) |
|---|---:|---:|---:|---:|---:|---:|
| **Paid Search** | **2** | **1.900.000** | **3** | **2.400.000** | **8/3 ≈ 2,667** | **2.166.667** |
| **Email** | **1** | **900.000** | **3** | **3.000.000** | **5/3 ≈ 1,667** | **1.716.667** |
| **Social** | **1** | **800.000** | **0** | **0** | **5/6 ≈ 0,833** | **700.000** |
| **Organic Search** | **2** | **2.000.000** | **1** | **1.500.000** | **4/3 ≈ 1,333** | **1.666.667** |
| **Direct** | **1** | **1.100.000** | **1** | **1.100.000** | **1** | **1.100.000** |
| **Affiliate** | **1** | **1.300.000** | **0** | **0** | **1/2 = 0,5** | **650.000** |
| **Tổng** | **8** | **8.000.000** | **8** | **8.000.000** | **8** | **8.000.000** |

**Số tiền linear đã được làm tròn đến VND**; khi tính bằng code, nên dùng `NUMERIC`/full-precision cho trọng số và chỉ làm tròn ở bước hiển thị. Số có đuôi **...667** ở ba kênh thực chất mang phần lẻ 1/3 hoặc 2/3 VND; nếu cộng riêng các số nguyên làm tròn có thể có sai lệch ±1 VND. Bất biến đối soát phải tính **trước làm tròn**.

### 6.6. First-touch, last-touch và linear trả lời ba câu hỏi khác nhau

- **First-touch:** kênh xuất hiện đầu tiên trong tập touchpoints đủ điều kiện.
- **Last-touch:** kênh xuất hiện cuối cùng trước conversion trong tập đó.
- **Linear:** chia credit theo tất cả kênh tham gia; không mặc định kênh nào quan trọng hơn.

Cả ba đều là **quy tắc accounting attribution**, không phải tác động nhân quả. Thay mô hình có thể chuyển credit từ Paid Search sang Email mà **không đổi một đơn ledger nào**.

### 6.7. Điểm chưa giải quyết: cross-device và kênh tự báo

Nếu cùng người dùng có quảng cáo trên điện thoại rồi booking trên laptop, nhưng không có liên kết ID đáng tin, Paid Search có thể bị mất touch. Ngược lại, dùng liên kết nhận dạng thiếu consent có thể vi phạm quyền riêng tư và gây gán sai.

Nếu mỗi nền tảng quảng cáo tự báo conversions trong cửa sổ và phương pháp khác nhau:

- Một nền tảng có thể tính **view-through**.
- Nền tảng khác có thể chỉ tính **click-through**.
- Cùng order có thể được đối chiếu vào hai nguồn với timestamp khác nhau.
- Số liệu mỗi nền tảng có thể dùng **time zone, attribution window và conversion definition** khác.

**Không cộng hai platform dashboards thành một bảng “unique conversions” nếu chưa có canonical order IDs và cùng quy tắc eligibility.**

## 7. SQL PostgreSQL: tạo dữ liệu giả định và phát hiện đa kênh

Các đoạn SQL sau dùng **PostgreSQL** và các bảng tạm `toy_orders`, `toy_raw_claims`, `toy_valid_touches`. Đây là **mô hình dữ liệu 8 đơn/18 receipt rows tự chứa**, không kết nối hệ thống thật. **Chạy mục 7.1 trước** trong một phiên làm việc SQL dùng để thực hành, rồi chạy các truy vấn tiếp theo. Nếu mở một phiên khác, cần tạo lại bảng tạm. Không chỉnh sửa bất kỳ bảng production nào.

### 7.1. Tạo bảng ledger và dữ liệu claim

```sql
-- PostgreSQL: chạy một lần trong phiên thực hành mới.
CREATE TEMP TABLE toy_orders (
    order_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    net_order_value_vnd NUMERIC(18,2) NOT NULL,
    final_status TEXT NOT NULL
);

INSERT INTO toy_orders
    (order_id,user_id,ordered_at,net_order_value_vnd,final_status)
VALUES
    ('O101','U01',TIMESTAMPTZ '2026-10-10 12:00:00+07',1200000,'VALID'),
    ('O102','U02',TIMESTAMPTZ '2026-10-11 15:00:00+07', 800000,'VALID'),
    ('O103','U03',TIMESTAMPTZ '2026-10-12 10:00:00+07',1500000,'VALID'),
    ('O104','U04',TIMESTAMPTZ '2026-10-13 20:00:00+07', 900000,'VALID'),
    ('O105','U05',TIMESTAMPTZ '2026-10-14 12:00:00+07',1100000,'VALID'),
    ('O106','U06',TIMESTAMPTZ '2026-10-15 09:00:00+07', 700000,'VALID'),
    ('O107','U07',TIMESTAMPTZ '2026-10-16 18:00:00+07',1300000,'VALID'),
    ('O108','U08',TIMESTAMPTZ '2026-10-17 14:00:00+07', 500000,'VALID');

CREATE TEMP TABLE toy_raw_claims (
    receipt_row_id TEXT PRIMARY KEY,
    touch_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    touch_at TIMESTAMPTZ NOT NULL
);

INSERT INTO toy_raw_claims
    (receipt_row_id,touch_id,order_id,user_id,channel,touch_at)
VALUES
    ('R01','T01','O101','U01','Paid Search',
        TIMESTAMPTZ '2026-10-08 09:00:00+07'),
    ('R02','T02','O101','U01','Email',
        TIMESTAMPTZ '2026-10-09 18:00:00+07'),
    ('R03','T02','O101','U01','Email',
        TIMESTAMPTZ '2026-10-09 18:00:00+07'), -- retry T02
    ('R04','T03','O102','U02','Social',
        TIMESTAMPTZ '2026-10-06 09:00:00+07'),
    ('R05','T04','O102','U02','Paid Search',
        TIMESTAMPTZ '2026-10-10 11:00:00+07'),
    ('R06','T05','O103','U03','Organic Search',
        TIMESTAMPTZ '2026-10-09 08:00:00+07'),
    ('R07','T06','O104','U04','Email',
        TIMESTAMPTZ '2026-10-09 10:00:00+07'),
    ('R08','T07','O104','U04','Social',
        TIMESTAMPTZ '2026-10-10 15:00:00+07'),
    ('R09','T07','O104','U04','Social',
        TIMESTAMPTZ '2026-10-10 15:00:00+07'), -- retry T07
    ('R10','T08','O104','U04','Paid Search',
        TIMESTAMPTZ '2026-10-13 18:00:00+07'),
    ('R11','T09','O105','U05','Direct',
        TIMESTAMPTZ '2026-10-14 08:00:00+07'),
    ('R12','T10','O106','U06','Paid Search',
        TIMESTAMPTZ '2026-10-11 08:00:00+07'),
    ('R13','T11','O106','U06','Paid Search',
        TIMESTAMPTZ '2026-10-14 09:00:00+07'),
    ('R14','T12','O107','U07','Affiliate',
        TIMESTAMPTZ '2026-10-12 10:00:00+07'),
    ('R15','T13','O107','U07','Email',
        TIMESTAMPTZ '2026-10-15 16:00:00+07'),
    ('R16','T14','O108','U08','Organic Search',
        TIMESTAMPTZ '2026-10-12 13:00:00+07'),
    ('R17','T15','O108','U08','Paid Search',
        TIMESTAMPTZ '2026-10-15 10:00:00+07'),
    ('R18','T16','O108','U08','Email',
        TIMESTAMPTZ '2026-10-16 19:00:00+07');

-- Invariants của raw tables.
SELECT COUNT(*) AS valid_orders,
       SUM(net_order_value_vnd) AS ledger_value_vnd
FROM toy_orders
WHERE final_status = 'VALID';
-- Kỳ vọng: 8, 8000000.

SELECT COUNT(*) AS raw_rows,
       COUNT(DISTINCT touch_id) AS logical_touch_ids,
       COUNT(DISTINCT order_id) AS claimed_order_ids
FROM toy_raw_claims;
-- Kỳ vọng: 18, 16, 8.
```

**Không dùng số `touch_id` distinct ở toàn bộ kho thật nếu touch ID chỉ unique trong mỗi nguồn.** Khi đó phải có `tenant_id,source_system` trong khóa, và kiểm tra sự nhất quán của nội dung.

### 7.2. Phát hiện retry và event ID bị xung đột

```sql
SELECT
    touch_id,
    COUNT(*) AS raw_receipts,
    COUNT(DISTINCT (
        order_id, user_id, channel, touch_at
    )) AS payload_variants,
    STRING_AGG(receipt_row_id, ', '
        ORDER BY receipt_row_id) AS receipt_ids
FROM toy_raw_claims
GROUP BY touch_id
HAVING COUNT(*) > 1
ORDER BY touch_id;
```

Kỳ vọng:

| touch_id | raw_receipts | payload_variants | receipt_ids |
|---|---:|---:|---|
| **T02** | **2** | **1** | R02, R03 |
| **T07** | **2** | **1** | R08, R09 |

**Quy tắc:**

- `raw_receipts>1` và `payload_variants=1` → ứng viên **duplicate ingestion retry**.
- `payload_variants>1` với cùng key → **xung đột định danh/payload**, **không** tùy tiện giữ một dòng rồi che vấn đề.
- Có hai touches **T10,T11** của O106 nhưng touch IDs khác nhau → **không xuất hiện** ở truy vấn này.

### 7.3. Tạo bảng touchpoint hợp lệ, đúng user và attribution window

```sql
-- Dùng sau khi xác minh không có xung đột payload
-- cho cùng một touch_id trong phạm vi toy.
CREATE TEMP VIEW toy_valid_touches AS
WITH eligible AS (
    SELECT
        r.receipt_row_id,
        r.touch_id,
        r.order_id,
        r.user_id,
        r.channel,
        r.touch_at
    FROM toy_raw_claims r
    JOIN toy_orders o
      ON o.order_id = r.order_id
     AND o.user_id = r.user_id
    WHERE o.final_status = 'VALID'
      AND r.touch_at >=
          o.ordered_at - INTERVAL '7 days'
      AND r.touch_at < o.ordered_at
),
ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY touch_id
            ORDER BY receipt_row_id
        ) AS rn
    FROM eligible e
)
SELECT
    touch_id,
    order_id,
    user_id,
    channel,
    touch_at
FROM ranked
WHERE rn = 1;

SELECT
    COUNT(*) AS unique_valid_touches,
    COUNT(DISTINCT order_id) AS touched_orders
FROM toy_valid_touches;
-- Kỳ vọng: 16, 8.
```

**Cảnh báo production:** Không loại bỏ claim sai user/time khỏi audit mà không đo bao nhiêu bị loại. Trong hệ thống thật nên tạo **rejection reasons** (order unknown, identity mismatch, touch after conversion, outside lookback, duplicate ID conflict, late ingestion...). View trên đơn giản hóa vì dữ liệu toy đã bảo đảm các điều kiện.

### 7.4. Danh sách 5 đơn đa kênh: phát hiện chính

```sql
SELECT
    order_id,
    COUNT(DISTINCT channel) AS n_channels,
    STRING_AGG(
        DISTINCT channel, ', ' ORDER BY channel
    ) AS channels_claiming
FROM toy_valid_touches
GROUP BY order_id
HAVING COUNT(DISTINCT channel) >= 2
ORDER BY order_id;
```

**Kỳ vọng:** O101 (2), O102 (2), O104 (3), O107 (2), O108 (3).

**Cần nhớ:** `COUNT(DISTINCT channel)` được tính **trong từng order**; không làm `GROUP BY channel` trước rồi lấy tổng số orders. Nếu muốn tìm một đơn có nhiều **platform accounts** nhưng cùng canonical channel, phải thay trường định danh phù hợp với câu hỏi — chẳng hạn `platform_id` — và nói rõ đang kiểm tra **nhiều account/platform**, không nhất thiết nhiều kênh.

### 7.5. Đối chiếu ba lớp count theo từng đơn

```sql
WITH raw_counts AS (
    SELECT order_id, COUNT(*) AS raw_rows
    FROM toy_raw_claims
    GROUP BY order_id
),
touch_counts AS (
    SELECT
        order_id,
        COUNT(*) AS unique_touch_ids,
        COUNT(DISTINCT channel) AS unique_channels
    FROM toy_valid_touches
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.net_order_value_vnd,
    COALESCE(r.raw_rows,0) AS raw_rows,
    COALESCE(t.unique_touch_ids,0) AS unique_touch_ids,
    COALESCE(t.unique_channels,0) AS unique_channels,
    CASE
        WHEN COALESCE(t.unique_channels,0)>=2
        THEN TRUE ELSE FALSE
    END AS is_multi_channel
FROM toy_orders o
LEFT JOIN raw_counts r ON r.order_id=o.order_id
LEFT JOIN touch_counts t ON t.order_id=o.order_id
WHERE o.final_status='VALID'
ORDER BY o.order_id;
```

Bảng này phải khớp mục 3.3 và giữ mọi order ledger ngay cả nếu chúng có **0 claims**. Trong toy không có order trống, nhưng **LEFT JOIN** bảo toàn population để biết được bao nhiêu order không thể attribution.

### 7.6. Số đơn và giá trị bị nhân ở từng grain

```sql
WITH order_channels AS (
    SELECT DISTINCT order_id,channel
    FROM toy_valid_touches
),
raw_metrics AS (
    SELECT
        COUNT(*) AS n,
        SUM(o.net_order_value_vnd) AS vnd
    FROM toy_raw_claims c
    JOIN toy_orders o ON o.order_id=c.order_id
),
touch_metrics AS (
    SELECT
        COUNT(*) AS n,
        SUM(o.net_order_value_vnd) AS vnd
    FROM toy_valid_touches t
    JOIN toy_orders o ON o.order_id=t.order_id
),
membership_metrics AS (
    SELECT
        COUNT(*) AS n,
        SUM(o.net_order_value_vnd) AS vnd
    FROM order_channels m
    JOIN toy_orders o ON o.order_id=m.order_id
),
ledger_metrics AS (
    SELECT
        COUNT(*) AS n,
        SUM(net_order_value_vnd) AS vnd
    FROM toy_orders
    WHERE final_status='VALID'
)
SELECT 'raw' AS grain,n,vnd FROM raw_metrics
UNION ALL
SELECT 'touch',n,vnd FROM touch_metrics
UNION ALL
SELECT 'order_channel',n,vnd FROM membership_metrics
UNION ALL
SELECT 'ledger_order',n,vnd FROM ledger_metrics;
```

Kỳ vọng bốn dòng **`(18,16.900.000)`**, **`(16,14.800.000)`**, **`(15,14.100.000)`**, **`(8,8.000.000)`**. **Đây là demonstration of join fan-out**, không phải báo cáo doanh thu hợp lệ ở ba dòng đầu.

### 7.7. Đếm theo channel: báo rõ membership chứ không báo tổng duy nhất

```sql
WITH order_channels AS (
    SELECT DISTINCT order_id,channel
    FROM toy_valid_touches
)
SELECT
    m.channel,
    COUNT(*) AS orders_touched_by_channel,
    SUM(o.net_order_value_vnd)
        AS full_claimed_value_vnd
FROM order_channels m
JOIN toy_orders o ON o.order_id=m.order_id
GROUP BY m.channel
ORDER BY orders_touched_by_channel DESC,m.channel;
```

Kỳ vọng:

- Paid Search: **5**, **4.100.000**.
- Email: **4**, **3.900.000**.
- Organic Search: **2**, **2.000.000**.
- Social: **2**, **1.700.000**.
- Affiliate: **1**, **1.300.000**.
- Direct: **1**, **1.100.000**.

**Tổng channel rows là 15; tổng full claimed value 14,1 triệu.** Đặt nhãn cột rõ ràng, không gọi là unique total orders hay ledger revenue.

## 8. SQL: first-touch, last-touch và linear credit

### 8.1. Xác định một winning touch cho mỗi order

```sql
WITH ranked AS (
    SELECT
        t.order_id,
        t.channel,
        t.touch_id,
        t.touch_at,
        ROW_NUMBER() OVER (
            PARTITION BY t.order_id
            ORDER BY t.touch_at ASC,t.touch_id ASC
        ) AS first_rn,
        ROW_NUMBER() OVER (
            PARTITION BY t.order_id
            ORDER BY t.touch_at DESC,t.touch_id DESC
        ) AS last_rn
    FROM toy_valid_touches t
),
winner AS (
    SELECT 'first' AS model,order_id,channel
    FROM ranked WHERE first_rn=1
    UNION ALL
    SELECT 'last' AS model,order_id,channel
    FROM ranked WHERE last_rn=1
)
SELECT
    w.model,
    w.channel,
    COUNT(*) AS credit_orders,
    SUM(o.net_order_value_vnd)
        AS attributed_value_vnd
FROM winner w
JOIN toy_orders o ON o.order_id=w.order_id
GROUP BY w.model,w.channel
ORDER BY w.model,w.channel;
```

**Cảnh báo khi dùng RANK() thay ROW_NUMBER():** Nếu hai touches đồng thời, `RANK()=1` có thể trả **hai winners** cho một order, gây nhân conversion. `ROW_NUMBER()` cùng tie-breaker `touch_id` trả **một winner duy nhất**. Với dữ liệu thật, nếu hai sự kiện đồng thời nhưng không có thứ tự đáng tin, cần một chính sách tie rõ ràng thay vì coi lựa chọn tùy ý là sự thật nguyên nhân.

### 8.2. Chia đều trên các kênh phân biệt

```sql
WITH order_channels AS (
    SELECT DISTINCT order_id,channel
    FROM toy_valid_touches
),
eligible_credits AS (
    SELECT
        order_id,
        channel,
        (
            1::numeric
            / COUNT(*) OVER (PARTITION BY order_id)
        ) AS credit
    FROM order_channels
),
valued_credits AS (
    SELECT
        c.order_id,
        c.channel,
        c.credit,
        c.credit*o.net_order_value_vnd
            AS allocated_value_vnd
    FROM eligible_credits c
    JOIN toy_orders o
      ON o.order_id=c.order_id
)
SELECT
    channel,
    SUM(credit) AS attributed_order_credit,
    SUM(allocated_value_vnd) AS attributed_value_vnd
FROM valued_credits
GROUP BY channel
ORDER BY channel;
```

Kỳ vọng phần **fractional order credit**:

- Paid Search **8/3**; Email **5/3**.
- Social **5/6**; Organic Search **4/3**.
- Direct **1**; Affiliate **1/2**.

Tổng credit **8**, tổng allocated value **8.000.000 VND**. Trong SQL sử dụng `NUMERIC` để không tạo sai số precision do chia nguyên.

### 8.3. Kiểm tra credit trên từng order trước khi tổng hợp channel

```sql
WITH memberships AS (
    SELECT DISTINCT order_id,channel
    FROM toy_valid_touches
),
credits AS (
    SELECT
        order_id,
        channel,
        1::numeric /
        COUNT(*) OVER (PARTITION BY order_id)
            AS credit
    FROM memberships
),
by_order AS (
    SELECT
        order_id,
        SUM(credit) AS sum_credit,
        COUNT(*) AS n_channels
    FROM credits
    GROUP BY order_id
)
SELECT *
FROM by_order
WHERE ABS(sum_credit-1::numeric)>0.000000001;
-- Kỳ vọng: không có dòng nào.
```

**Trong production, còn phải đối chiếu**:

- Số orders trong `by_order` so với ledger orders (không được mất order không có touch mà không có chính sách `Unattributed`).
- `SUM(allocated_value_vnd)` so với `SUM(ledger_value_vnd)` trên đúng eligibility scope.
- Tổng giá trị theo **VND/loại tiền tệ**; không cộng VND và USD như cùng đơn vị.
- Channel taxonomy nhất quán giữa các lần báo cáo.

### 8.4. Sơ đồ pipeline kiểm toán

```mermaid
flowchart TD
    A["Booking ledger: 8 valid order IDs, 8m VND"] --> B["Chốt order grain, status, snapshot"]
    C["Raw channel claims: 18 receipt rows"] --> D["Audit touch ID payload conflicts / retries"]
    D --> E["Dedup kỹ thuật: 16 logical touch IDs"]
    B --> F["JOIN bằng canonical order ID + user"]
    E --> F
    F --> G["Filter lookback 7d, touch before order, reporting scope"]
    G --> H["One distinct order-channel pair: 15 memberships"]
    H --> I{"COUNT distinct channel per order >=2?"}
    I -->|Có| J["5 orders multi-channel; drill-down"]
    I -->|Không| K["3 single-channel orders"]
    H --> L["First / last / linear credit"]
    L --> M["Check credit per order=1; total orders=8, value=8m"]
    J --> M
    K --> M
    M --> N["Báo unique totals riêng channel credit; không suy causal lift"]
```

**Không bắt đầu từ bảng báo cáo quảng cáo rồi coi tất cả conversion IDs trong đó là đơn thật.** Luồng chuẩn đặt **ledger order** làm nguồn đối soát conversion/value, còn touch claims làm thông tin hành trình và tín dụng kênh.

## 9. Python/pandas: tái tạo phát hiện nhiều kênh trên cùng một order

Các đoạn dùng **Python 3, pandas và numpy**; chỉ sử dụng dữ liệu nhân tạo được viết ngay trong bài, không cần đọc tệp ngoài. Chạy mục 9.1 trước và lần lượt tiếp tục.

### 9.1. Tạo 8 ledger orders

```python
import numpy as np
import pandas as pd

order_rows = [
    ("O101","U01","2026-10-10 12:00:00+07:00",1_200_000),
    ("O102","U02","2026-10-11 15:00:00+07:00",  800_000),
    ("O103","U03","2026-10-12 10:00:00+07:00",1_500_000),
    ("O104","U04","2026-10-13 20:00:00+07:00",  900_000),
    ("O105","U05","2026-10-14 12:00:00+07:00",1_100_000),
    ("O106","U06","2026-10-15 09:00:00+07:00",  700_000),
    ("O107","U07","2026-10-16 18:00:00+07:00",1_300_000),
    ("O108","U08","2026-10-17 14:00:00+07:00",  500_000),
]

orders = pd.DataFrame(
    order_rows,
    columns=[
        "order_id","user_id","ordered_at",
        "net_order_value_vnd",
    ],
)
orders["ordered_at"] = pd.to_datetime(
    orders["ordered_at"],utc=True
)
orders["final_status"] = "VALID"

assert len(orders) == 8
assert orders["order_id"].is_unique
assert orders["user_id"].is_unique
assert orders["net_order_value_vnd"].sum() == 8_000_000
assert orders["ordered_at"].dt.tz is not None
assert orders["final_status"].eq("VALID").all()

print(orders)
```

**Lưu ý timezone:** `pd.to_datetime(...,utc=True)` chuyển timestamp `+07` về UTC **giữ nguyên thời điểm thực**. Không lấy ngày theo UTC rồi vô tình đổi quy tắc business date của một đơn gần nửa đêm; nếu báo theo ngày local, chuyển lại `Asia/Ho_Chi_Minh` trước khi lấy date.

### 9.2. Tạo 18 raw receipts có hai bản retry

```python
# Mỗi dòng: receipt ID, logical touch ID, order ID,
# channel, event-time có offset +07.
raw_rows = [
    ("R01","T01","O101","Paid Search",
     "2026-10-08 09:00:00+07:00"),
    ("R02","T02","O101","Email",
     "2026-10-09 18:00:00+07:00"),
    ("R03","T02","O101","Email",
     "2026-10-09 18:00:00+07:00"), # retry
    ("R04","T03","O102","Social",
     "2026-10-06 09:00:00+07:00"),
    ("R05","T04","O102","Paid Search",
     "2026-10-10 11:00:00+07:00"),
    ("R06","T05","O103","Organic Search",
     "2026-10-09 08:00:00+07:00"),
    ("R07","T06","O104","Email",
     "2026-10-09 10:00:00+07:00"),
    ("R08","T07","O104","Social",
     "2026-10-10 15:00:00+07:00"),
    ("R09","T07","O104","Social",
     "2026-10-10 15:00:00+07:00"), # retry
    ("R10","T08","O104","Paid Search",
     "2026-10-13 18:00:00+07:00"),
    ("R11","T09","O105","Direct",
     "2026-10-14 08:00:00+07:00"),
    ("R12","T10","O106","Paid Search",
     "2026-10-11 08:00:00+07:00"),
    ("R13","T11","O106","Paid Search",
     "2026-10-14 09:00:00+07:00"),
    ("R14","T12","O107","Affiliate",
     "2026-10-12 10:00:00+07:00"),
    ("R15","T13","O107","Email",
     "2026-10-15 16:00:00+07:00"),
    ("R16","T14","O108","Organic Search",
     "2026-10-12 13:00:00+07:00"),
    ("R17","T15","O108","Paid Search",
     "2026-10-15 10:00:00+07:00"),
    ("R18","T16","O108","Email",
     "2026-10-16 19:00:00+07:00"),
]

raw = pd.DataFrame(
    raw_rows,
    columns=[
        "receipt_row_id","touch_id","order_id",
        "channel","touch_at",
    ],
)
raw["touch_at"] = pd.to_datetime(
    raw["touch_at"],utc=True
)

assert len(raw) == 18
assert raw["receipt_row_id"].is_unique
assert raw["touch_id"].nunique() == 16
assert raw["order_id"].nunique() == 8

print(raw)
```

**Raw receipts không có `user_id` trong đoạn dữ liệu mô phỏng này**, nên ta lấy user của order khi nối vào ledger; trong pipeline thật, claim source **phải mang identity đủ để kiểm tra** chứ không được lấy user từ ledger rồi coi đó là bằng chứng claim đúng người.

### 9.3. Audit duplicate IDs, nối ledger và lọc lookback

```python
# Hai bản retry có cùng logical touch ID.
retry_counts = raw.groupby("touch_id").size()
retries = retry_counts.loc[retry_counts.gt(1)]
assert retries.to_dict() == {"T02": 2, "T07": 2}

payload_columns = [
    "touch_id","order_id","channel","touch_at"
]
variants = (
    raw[payload_columns]
    .drop_duplicates()
    .groupby("touch_id").size()
)
# Mỗi logical touch ID phải có cùng nội dung trong toy.
assert variants.eq(1).all()

# One ledger row per order; merge validates cardinality.
joined = raw.merge(
    orders,
    on="order_id",
    how="inner",
    validate="many_to_one",
)
assert len(joined) == len(raw)

lookback = pd.Timedelta(days=7)
eligible = joined.loc[
    joined["touch_at"].ge(
        joined["ordered_at"]-lookback
    )
    & joined["touch_at"].lt(
        joined["ordered_at"]
    )
    & joined["final_status"].eq("VALID")
].copy()

assert len(eligible) == 18
assert eligible["touch_id"].nunique() == 16

# Dedup only genuine retries, not distinct touches.
touches = (
    eligible.sort_values("receipt_row_id")
    .drop_duplicates(subset=["touch_id"])
    .copy()
)
assert len(touches) == 16
assert touches["touch_id"].is_unique

print({
    "raw_rows": len(raw),
    "retry_rows": len(raw)-len(touches),
    "logical_touches": len(touches),
    "eligible_order_ids": touches["order_id"].nunique(),
})
```

**Điểm quan trọng:** Vì toy đã cho claims đúng order/user, mã giả lập lấy `user_id` từ ledger khi merge. **Trong sản xuất**, phải kiểm tra `raw.claim_user_id == orders.canonical_user_id` trước khi phân bổ; nếu chỉ JOIN theo order_id mà nguồn có mapping sai, kết quả có thể gán touch cho người không liên quan.

### 9.4. Gộp đúng `order_id + channel`

```python
memberships = (
    touches[["order_id","channel"]]
    .drop_duplicates()
    .sort_values(["order_id","channel"])
    .reset_index(drop=True)
)

assert len(memberships) == 15
assert not memberships.duplicated(
    ["order_id","channel"]
).any()

channels_per_order = (
    memberships.groupby("order_id")
    ["channel"].nunique()
)
expected_channel_counts = {
    "O101":2,"O102":2,"O103":1,"O104":3,
    "O105":1,"O106":1,"O107":2,"O108":3,
}

assert channels_per_order.to_dict() == (
    expected_channel_counts
)
multi_channel_order_ids = set(
    channels_per_order.loc[
        channels_per_order.ge(2)
    ].index
)
assert multi_channel_order_ids == {
    "O101","O102","O104","O107","O108"
}

raw_count_by_order = (
    raw.groupby("order_id").size().rename("raw_rows")
)
touch_count_by_order = (
    touches.groupby("order_id").size()
    .rename("unique_touch_ids")
)
channel_count_by_order = (
    memberships.groupby("order_id").size()
    .rename("unique_channels")
)

audit_table = (
    orders.set_index("order_id")[
        ["net_order_value_vnd"]
    ]
    .join(raw_count_by_order)
    .join(touch_count_by_order)
    .join(channel_count_by_order)
)
audit_table["is_multi_channel"] = (
    audit_table["unique_channels"].ge(2)
)

assert audit_table["raw_rows"].sum() == 18
assert audit_table["unique_touch_ids"].sum() == 16
assert audit_table["unique_channels"].sum() == 15
assert audit_table["is_multi_channel"].sum() == 5
assert not audit_table.loc["O106","is_multi_channel"]

print(audit_table)
```

**Không dùng `touches.groupby("order_id").size()>1` để xác định đa kênh.** O106 có `2` touches nhưng chỉ `1` distinct channel.

### 9.5. Bốn con số phồng trước khi phân bổ credit

```python
with_values = memberships.merge(
    orders[["order_id","net_order_value_vnd"]],
    on="order_id",
    how="left",
    validate="many_to_one",
)

ledger_count = len(orders)
ledger_value = int(
    orders["net_order_value_vnd"].sum()
)

raw_claim_count = len(eligible)
raw_value = int(
    eligible["net_order_value_vnd"].sum()
)

touch_count = len(touches)
touch_value = int(
    touches["net_order_value_vnd"].sum()
)

membership_count = len(memberships)
membership_value = int(
    with_values["net_order_value_vnd"].sum()
)

assert (ledger_count,ledger_value) == (
    8,8_000_000
)
assert (raw_claim_count,raw_value) == (
    18,16_900_000
)
assert (touch_count,touch_value) == (
    16,14_800_000
)
assert (membership_count,membership_value) == (
    15,14_100_000
)
assert membership_count-ledger_count == 7
assert np.isclose(
    (membership_count-ledger_count)/ledger_count,
    .875,
)
assert np.isclose(
    (membership_value-ledger_value)/ledger_value,
    .7625,
)

print(pd.DataFrame([
    ("raw",raw_claim_count,raw_value),
    ("touch",touch_count,touch_value),
    ("order_channel",membership_count,membership_value),
    ("ledger_order",ledger_count,ledger_value),
],columns=["grain","rows_or_claims","full_claimed_value_vnd"]))
```

**Bốn phép tính chỉ minh họa việc nhân order value qua nhiều dòng claims.** Không dùng những giá trị 16,9m/14,8m/14,1m làm revenue thực. **Sổ cái 8m mới là giá trị đơn duy nhất trong bộ toy.**

### 9.6. Báo cáo membership theo channel

```python
channel_membership_report = (
    with_values.groupby("channel")
    .agg(
        orders_touched=("order_id","nunique"),
        full_claimed_value_vnd=(
            "net_order_value_vnd","sum"
        ),
    )
    .sort_values("orders_touched",ascending=False)
)

assert channel_membership_report[
    "orders_touched"
].to_dict() == {
    "Paid Search":5,
    "Email":4,
    "Organic Search":2,
    "Social":2,
    "Affiliate":1,
    "Direct":1,
}

assert channel_membership_report[
    "orders_touched"
].sum() == 15
assert channel_membership_report[
    "full_claimed_value_vnd"
].sum() == 14_100_000

print(channel_membership_report)
```

**Khác biệt thứ tự hiển thị giữa Affiliate/Direct không mang ý nghĩa nghiệp vụ**; đó chỉ là cách sort khi cùng orders_touched=1.

### 9.7. First-touch và last-touch bằng timestamp, không dùng ID số tự nhiên

```python
ordered_touches = touches.sort_values(
    ["order_id","touch_at","touch_id"]
)

first = ordered_touches.drop_duplicates(
    "order_id",keep="first"
)
last = ordered_touches.drop_duplicates(
    "order_id",keep="last"
)

expected_first = {
    "O101":"Paid Search",
    "O102":"Social",
    "O103":"Organic Search",
    "O104":"Email",
    "O105":"Direct",
    "O106":"Paid Search",
    "O107":"Affiliate",
    "O108":"Organic Search",
}
expected_last = {
    "O101":"Email",
    "O102":"Paid Search",
    "O103":"Organic Search",
    "O104":"Paid Search",
    "O105":"Direct",
    "O106":"Paid Search",
    "O107":"Email",
    "O108":"Email",
}

assert dict(
    zip(first["order_id"],first["channel"])
) == expected_first
assert dict(
    zip(last["order_id"],last["channel"])
) == expected_last
assert first["order_id"].is_unique
assert last["order_id"].is_unique

def winner_report(winners):
    return (
        winners.groupby("channel")
        .agg(
            attributed_orders=("order_id","size"),
            attributed_value_vnd=(
                "net_order_value_vnd","sum"
            ),
        )
    )

first_report = winner_report(first)
last_report = winner_report(last)

assert first_report["attributed_orders"].sum() == 8
assert last_report["attributed_orders"].sum() == 8
assert first_report["attributed_value_vnd"].sum() == 8_000_000
assert last_report["attributed_value_vnd"].sum() == 8_000_000
assert first_report.loc[
    "Paid Search","attributed_value_vnd"
] == 1_900_000
assert last_report.loc[
    "Email","attributed_value_vnd"
] == 3_000_000

print("FIRST TOUCH")
print(first_report)
print("LAST TOUCH")
print(last_report)
```

**Trong production, nếu không có đủ timestamps hoặc có sự kiện cùng thời điểm**, first/last cần một tie-breaker và quality gate rõ. `touch_id` trong toy được dùng làm khóa phụ quyết định, không giả định mã ID tăng theo thời gian.

### 9.8. Linear credit trên distinct channel per order

```python
linear = with_values.copy()
linear["n_channels"] = (
    linear.groupby("order_id")["channel"]
    .transform("size")
)
linear["credit"] = 1.0/linear["n_channels"]
linear["allocated_value_vnd"] = (
    linear["credit"]
    *linear["net_order_value_vnd"]
)

by_order = linear.groupby("order_id").agg(
    credit_sum=("credit","sum"),
    allocated_value_sum=("allocated_value_vnd","sum"),
)
expected_value = orders.set_index("order_id")[
    "net_order_value_vnd"
].sort_index()

assert np.allclose(
    by_order["credit_sum"].to_numpy(),
    np.ones(8),
)
assert np.allclose(
    by_order["allocated_value_sum"].sort_index().to_numpy(),
    expected_value.to_numpy(),
)

linear_report = (
    linear.groupby("channel")
    .agg(
        attributed_order_credit=("credit","sum"),
        attributed_value_vnd=("allocated_value_vnd","sum"),
    )
)

assert np.isclose(
    linear_report["attributed_order_credit"].sum(),8
)
assert np.isclose(
    linear_report["attributed_value_vnd"].sum(),
    8_000_000,
)
assert np.isclose(
    linear_report.loc[
        "Paid Search","attributed_order_credit"
    ],8/3,
)
assert np.isclose(
    linear_report.loc[
        "Email","attributed_order_credit"
    ],5/3,
)
assert np.isclose(
    linear_report.loc[
        "Social","attributed_order_credit"
    ],5/6,
)
assert np.isclose(
    linear_report.loc[
        "Organic Search","attributed_order_credit"
    ],4/3,
)
assert np.isclose(
    linear_report.loc[
        "Direct","attributed_order_credit"
    ],1,
)
assert np.isclose(
    linear_report.loc[
        "Affiliate","attributed_order_credit"
    ],1/2,
)

print(linear_report.round(4))
```

**Không dùng `round(credit,2)` trước khi cộng.** Làm tròn 1/3 thành 0,33 có thể khiến tổng credit của O104 chỉ còn 0,99, làm biến mất 0,01 của một đơn dù không có lỗi dữ liệu.

### 9.9. Thống kê cặp kênh đồng nhận một đơn

```python
paid = set(memberships.loc[
    memberships["channel"].eq("Paid Search"),
    "order_id",
])
email = set(memberships.loc[
    memberships["channel"].eq("Email"),
    "order_id",
])
social = set(memberships.loc[
    memberships["channel"].eq("Social"),
    "order_id",
])

assert paid == {
    "O101","O102","O104","O106","O108"
}
assert email == {
    "O101","O104","O107","O108"
}
assert paid & email == {"O101","O104","O108"}
assert paid & social == {"O102","O104"}
assert len(paid | email) == 6

print({
    "PaidSearch_Email_overlap":len(paid&email),
    "PaidSearch_Social_overlap":len(paid&social),
    "PaidSearch_union_Email":len(paid|email),
})
```

**Không cộng pairwise overlap thành “số đơn bị lặp”**. O104 và O108 tham gia nhiều giao cắt; một đơn có ba kênh tạo ba cặp kênh, nhưng vẫn chỉ là một order.

## 10. R base: kiểm tra số đơn đa kênh và đối soát credit

Các đoạn dưới dùng **base R**, không cần package ngoài. Dữ liệu được nhập ngay trong bài và **độc lập với trạng thái biến Python**. Chạy các đoạn R theo thứ tự.

### 10.1. Dựng 8 đơn và 16 touchpoints

```r
business_tz <- "Asia/Ho_Chi_Minh"

orders <- data.frame(
  order_id=sprintf("O%03d",101:108),
  user_id=sprintf("U%02d",1:8),
  order_at=as.POSIXct(
    c(
      "2026-10-10 12:00","2026-10-11 15:00",
      "2026-10-12 10:00","2026-10-13 20:00",
      "2026-10-14 12:00","2026-10-15 09:00",
      "2026-10-16 18:00","2026-10-17 14:00"
    ),
    format="%Y-%m-%d %H:%M",tz=business_tz
  ),
  net_order_value_vnd=c(
    1200000,800000,1500000,900000,
    1100000,700000,1300000,500000
  ),
  final_status=rep("VALID",8),
  stringsAsFactors=FALSE
)

touches_16 <- data.frame(
  touch_id=sprintf("T%02d",1:16),
  order_id=c(
    "O101","O101",
    "O102","O102",
    "O103",
    "O104","O104","O104",
    "O105",
    "O106","O106",
    "O107","O107",
    "O108","O108","O108"
  ),
  channel=c(
    "Paid Search","Email",
    "Social","Paid Search",
    "Organic Search",
    "Email","Social","Paid Search",
    "Direct",
    "Paid Search","Paid Search",
    "Affiliate","Email",
    "Organic Search","Paid Search","Email"
  ),
  touch_at=as.POSIXct(
    c(
      "2026-10-08 09:00","2026-10-09 18:00",
      "2026-10-06 09:00","2026-10-10 11:00",
      "2026-10-09 08:00",
      "2026-10-09 10:00","2026-10-10 15:00",
      "2026-10-13 18:00",
      "2026-10-14 08:00",
      "2026-10-11 08:00","2026-10-14 09:00",
      "2026-10-12 10:00","2026-10-15 16:00",
      "2026-10-12 13:00","2026-10-15 10:00",
      "2026-10-16 19:00"
    ),
    format="%Y-%m-%d %H:%M",tz=business_tz
  ),
  stringsAsFactors=FALSE
)

# Hai retry giữ nguyên logical touch ID và payload.
# Sắp receipt rows đúng thứ tự R01..R18 ở mục 7.1:
# T02 xuất hiện ở R02/R03, T07 ở R08/R09.
raw <- touches_16[c(
  1,2,2,3,4,5,6,7,7,8,9,10,11,12,13,14,15,16
),,drop=FALSE]
row.names(raw) <- NULL
raw$receipt_row_id <- sprintf(
  "R%02d",seq_len(nrow(raw))
)

stopifnot(
  nrow(orders)==8L,
  !anyDuplicated(orders$order_id),
  sum(orders$net_order_value_vnd)==8000000,
  nrow(touches_16)==16L,
  nrow(raw)==18L,
  length(unique(raw$touch_id))==16L,
  !anyDuplicated(raw$receipt_row_id)
)

print(orders)
print(raw)
```

**Rủi ro thực tế:** Trong code toy, `user_id` của touch có thể suy từ ledger do các touch được thiết kế hợp lệ. Trong sản xuất, cần **độc lập kiểm tra touch identity từ nguồn**, không dùng phép suy này để che một claim không thuộc người đặt đơn.

### 10.2. Phát hiện duplicate event payload

```r
counts_by_touch <- table(raw$touch_id)
duplicate_ids <- counts_by_touch[
  counts_by_touch>1L
]

stopifnot(
  identical(
    as.integer(duplicate_ids),
    c(2L,2L)
  ),
  identical(
    names(duplicate_ids),
    c("T02","T07")
  )
)

# Payload signature độc lập receipt_row_id.
signature <- paste(
  raw$order_id,
  raw$channel,
  format(
    raw$touch_at,
    format="%Y-%m-%d %H:%M:%S",
    tz="UTC"
  ),
  sep="|"
)
payload_variants <- tapply(
  signature,raw$touch_id,
  function(x) length(unique(x))
)
stopifnot(all(payload_variants==1L))

cat("Retry touch IDs:\n")
print(duplicate_ids)
```

**Nếu cùng touch ID có hai payload signatures khác nhau**, dữ liệu cần điều tra. Không âm thầm giữ bản đầu như thể nội dung đã được xác minh.

### 10.3. Filter đúng attribution window và dedup touch ID

```r
idx <- match(raw$order_id,orders$order_id)

valid_order_link <- !is.na(idx)
time_ok <- rep(FALSE,nrow(raw))
time_ok[valid_order_link] <- (
  raw$touch_at[valid_order_link] <
    orders$order_at[idx[valid_order_link]]
) & (
  raw$touch_at[valid_order_link] >=
    orders$order_at[idx[valid_order_link]] -
    7*24*60*60
)

eligible <- raw[
  valid_order_link & time_ok,
  ,drop=FALSE
]

stopifnot(nrow(eligible)==18L)

# Dedup technical retries, giữ hai touches cùng channel
# nếu chúng có touch ID khác nhau.
touches <- eligible[
  !duplicated(eligible$touch_id),
  ,drop=FALSE
]
stopifnot(
  nrow(touches)==16L,
  !anyDuplicated(touches$touch_id)
)

print(touches)
```

**Cửa sổ gồm 7×24 giờ trước order**, với các timestamps đã chuẩn hóa. Trong hệ thống có đổi DST hoặc thời gian làm tròn theo ngày lịch, cần ghi đúng định nghĩa `interval '7 days'` so với `7×24 hours`; múi giờ Asia/Ho_Chi_Minh trong ví dụ không đổi giờ mùa hè.

### 10.4. Xác định membership và các đơn đa kênh

```r
memberships <- unique(
  touches[,c("order_id","channel"),drop=FALSE]
)

channels_per_order <- table(
  memberships$order_id
)
expected_counts <- c(
  O101=2L,O102=2L,O103=1L,O104=3L,
  O105=1L,O106=1L,O107=2L,O108=3L
)

stopifnot(
  nrow(memberships)==15L,
  identical(as.integer(channels_per_order),
            as.integer(expected_counts)),
  identical(names(channels_per_order),
            names(expected_counts))
)

multi_ids <- names(channels_per_order)[
  channels_per_order>=2L
]
stopifnot(
  setequal(
    multi_ids,
    c("O101","O102","O104","O107","O108")
  ),
  length(multi_ids)==5L,
  !"O106" %in% multi_ids
)

cat("Multi-channel order IDs:\n")
print(multi_ids)
cat("Multi-channel rate:",length(multi_ids)/8,"\n")
```

**Đây là kiểm tra mục tiêu của bài:** `COUNT(DISTINCT channel)>=2` tại mỗi order. Số lần chạm cùng một channel không biến đơn thành multi-channel.

### 10.5. Đối soát tổng raw, touch, membership và ledger

```r
value_for <- function(order_ids) {
  matched <- match(
    order_ids,orders$order_id
  )
  stopifnot(!anyNA(matched))
  sum(orders$net_order_value_vnd[matched])
}

raw_value <- value_for(raw$order_id)
touch_value <- value_for(touches$order_id)
membership_value <- value_for(
  memberships$order_id
)
ledger_value <- sum(
  orders$net_order_value_vnd
)

stopifnot(
  raw_value==16900000,
  touch_value==14800000,
  membership_value==14100000,
  ledger_value==8000000,
  nrow(memberships)-nrow(orders)==7L,
  isTRUE(all.equal(
    (membership_value-ledger_value)/ledger_value,
    .7625
  ))
)

audit_totals <- data.frame(
  grain=c("raw","touch","order_channel","ledger"),
  rows=c(
    nrow(raw),nrow(touches),
    nrow(memberships),nrow(orders)
  ),
  full_claimed_vnd=c(
    raw_value,touch_value,
    membership_value,ledger_value
  )
)

print(audit_totals)
```

**Không thay ledger_value bằng membership_value**: dù mỗi order–channel pair đều hợp lệ dưới mục tiêu “kênh có tham gia”, một order có thể ở nhiều channel, nên không được cộng nguyên giá trị nhiều lần để ra doanh thu.

### 10.6. First-touch, last-touch và channel linear trong R

```r
ordered_idx <- order(
  touches$order_id,
  touches$touch_at,
  touches$touch_id
)
sorted_touches <- touches[
  ordered_idx,,drop=FALSE
]

first <- sorted_touches[
  !duplicated(sorted_touches$order_id),
  ,drop=FALSE
]
last <- sorted_touches[
  !duplicated(
    sorted_touches$order_id,fromLast=TRUE
  ),
  ,drop=FALSE
]

first_values <- aggregate(
  net_order_value_vnd~channel,
  data=data.frame(
    channel=first$channel,
    net_order_value_vnd=
      orders$net_order_value_vnd[
        match(first$order_id,orders$order_id)
      ],
    stringsAsFactors=FALSE
  ),
  FUN=sum
)
last_values <- aggregate(
  net_order_value_vnd~channel,
  data=data.frame(
    channel=last$channel,
    net_order_value_vnd=
      orders$net_order_value_vnd[
        match(last$order_id,orders$order_id)
      ],
    stringsAsFactors=FALSE
  ),
  FUN=sum
)

stopifnot(
  nrow(first)==8L,
  nrow(last)==8L,
  sum(first_values$net_order_value_vnd)==8000000,
  sum(last_values$net_order_value_vnd)==8000000
)

lin <- memberships
n_by_order <- table(lin$order_id)
n_each <- as.numeric(
  n_by_order[
    match(lin$order_id,names(n_by_order))
  ]
)
lin$credit <- 1/n_each
lin$allocated_value_vnd <- lin$credit *
  orders$net_order_value_vnd[
    match(lin$order_id,orders$order_id)
  ]

linear_values <- aggregate(
  cbind(credit,allocated_value_vnd)~channel,
  data=lin,FUN=sum
)

by_order_credit <- tapply(
  lin$credit,lin$order_id,sum
)

stopifnot(
  all(abs(by_order_credit-1)<1e-10),
  isTRUE(all.equal(sum(lin$credit),8)),
  isTRUE(all.equal(
    sum(lin$allocated_value_vnd),8000000
  ))
)

print("First-touch values:")
print(first_values)
print("Last-touch values:")
print(last_values)
print("Linear by channel:")
print(linear_values)
```

**R cũng cần tính credit trước khi làm tròn.** Đầu ra theo kênh có thể hiện nhiều chữ số thập phân vì `1/3`; khi so với 8 triệu ledger, dùng sai số số học nhỏ, không cộng các giá trị đã làm tròn bằng tay.

### 10.7. Mã phát hiện multi-channel ít dòng nhất

Sau khi có `touches` hợp lệ trong R:

```r
unique_order_channel <- unique(
  touches[c("order_id","channel")]
)
n_channels <- table(
  unique_order_channel$order_id
)
multi_order_ids <- names(
  n_channels[n_channels>=2]
)

stopifnot(
  setequal(
    multi_order_ids,
    c("O101","O102","O104","O107","O108")
  )
)
print(multi_order_ids)
```

**Đoạn code ngắn chỉ an toàn sau khi đã xác minh source, identity, order validity, lookback và duplicate event logic.** Cắt bỏ các bước preflight để “làm báo cáo nhanh” có thể dẫn tới phát hiện sai đơn đa kênh.

## 11. Kiểm tra dữ liệu thật: những lỗi khiến “một đơn nhiều kênh” bị phát hiện sai

### 11.1. Canonical order key phải ổn định

Ở một hệ thống đặt thuê có thể có:

- `booking_id` trong ứng dụng.
- `payment_intent_id` trong cổng thanh toán.
- `external_order_ref` trong quảng cáo.
- `transaction_id` trong webhook.
- `invoice_id` trong hệ thống doanh thu.

**Chúng không mặc nhiên là cùng khóa**. Cần một **mapping có căn cứ** để xác định những bản ghi đó thuộc một đơn kinh doanh nào.

Ví dụ:

| Nguồn | External key | Canonical order ID |
|---|---|---|
| Booking service | `booking-783` | **O101** |
| Payment gateway | `pay-52` | **O101** |
| Paid Search | `conv-10` + reference đã được map | **O101** |
| CRM Email | `msg-conv-4` + reference đã được map | **O101** |

**Đây là mapping minh họa, không phải dữ liệu thật.** Nếu Paid Search không gửi một transaction key có thể match tới ledger, việc quảng cáo đó “claim” cùng order có thể chỉ suy ra ở mức aggregate — không nên **tự đoán** rằng có một `order_id` chung.

### 11.2. Phải xét tenant, hệ thống nguồn và namespace

`order_id='1001'` có thể xuất hiện ở **hai tenant** khác nhau hoặc hai nền tảng order. Nếu JOIN chỉ theo chuỗi `'1001'` có thể ghép nhầm khách hàng và kênh của hai bên.

Khóa an toàn hơn thường là:

\[
\boxed{
(\texttt{tenant\_id},\texttt{canonical\_order\_id})
}.
\]

Khóa sự kiện logic:

\[
(\texttt{tenant\_id},\texttt{source\_system},\texttt{touch\_id}).
\]

**Không dùng quy tắc xóa trùng `touch_id` toàn công ty** nếu các source phát ID trong namespace riêng. Cần lưu cả **source raw key** và **canonical key** để audit.

### 11.3. Một order ID trùng nhưng payload không trùng

Giả sử cùng `touch_id=T02` nhưng:

- Receipt A ghi O101, Email, 09/10.
- Receipt B ghi O107, Paid Search, 15/10.

Đây **không còn là retry của cùng nội dung**. Truy vấn `GROUP BY touch_id HAVING COUNT(*)>1` sẽ cảnh báo, nhưng nếu chỉ `ROW_NUMBER()=1` rồi bỏ receipt B, ta **che mất xung đột** có thể là bug hoặc collision.

Quy trình đúng:

1. Chọn namespace `tenant/source/touch_id`.
2. Đếm số **payload variants** cho từng key.
3. Với key có payload xung đột, gắn `DQ_CONFLICT` và kiểm tra nguồn.
4. Chỉ dedup sau khi xác nhận sự kiện cùng ID thực sự giống nhau hoặc có chính sách sửa lỗi đáng tin.

### 11.4. Một kênh có nhiều touches với cùng order

O106 có T10 (Paid Search ngày 11/10) và T11 (Paid Search ngày 14/10).

- **Touch-level journey:** 2 lần tiếp xúc.
- **Order–channel membership:** 1 kênh Paid Search.
- **Multi-channel flag:** FALSE.
- **Linear channel credit:** Paid Search nhận 1.

Nếu business question là **frequency capping**, ta có thể cần đếm **2 touches**. Nếu question là **“có ít nhất hai kênh ghi nhận cùng đơn không?”**, câu trả lời là **không**. **Cần chọn grain theo câu hỏi, không chọn theo bảng tiện lấy nhất.**

### 11.5. Touch sau khi đơn xảy ra

Ví dụ riêng: O101 được đặt **10/10 lúc 12:00**, có một email follow-up lúc **10/10 lúc 15:00**. Nếu chỉ JOIN theo `order_id` mà không kiểm tra thời gian:

- Email follow-up có thể bị gán là touch **dẫn đến** booking.
- Last-touch có thể chuyển từ Email trước đơn sang một thông điệp **sau đơn**.

**Chính sách toy yêu cầu `touch_at<ordered_at`**, nên email sau đơn **phải bị loại** khỏi attribution cho chính booking đó. Nó vẫn có thể là sự kiện hợp lệ để đánh giá hậu mãi, nhưng không là pre-conversion touch.

### 11.6. Time zone và snapshot

Một order có timestamp UTC nhưng platform export timestamps theo local:

- Nếu một nguồn ghi `2026-10-10 00:30 +07`, nguồn khác coi `2026-10-09 17:30 UTC`, đó là **cùng một thời điểm**.
- Nếu warehouse cắt attribution window theo **ngày khác múi giờ**, eligibility có thể thay đổi.

Cần:

1. Lưu event-time chuẩn (thường UTC).
2. Giữ timezone gốc và chính sách business time.
3. Dùng timestamp-aware comparisons cho lookback, tránh so string ngày.
4. Đặt **ingestion watermark**; khi có late claim, restate/đánh version bảng attribution.

**Đừng đổi silent từ event-time sang ingestion-time** chỉ để có đủ dữ liệu; retry đến ngày hôm sau không có nghĩa touch xảy ra ngày hôm sau.

### 11.7. Refund và hủy booking

Nếu booking O104 bị **hủy hoàn toàn** và không còn đáp ứng định nghĩa `VALID` ở snapshot mới:

- Không được giữ O104 trong mẫu **valid order attribution** nhưng vẫn bỏ giá trị 900.000 ở báo cáo khác.
- Các touch claims của O104 có thể vẫn ở raw logs để audit, nhưng phải **bị loại khỏi attributed valid orders** theo snapshot mới.
- Cả **số đơn ledger** và **tập order–channel memberships được tính trong phân tích** phải dựa trên cùng `valid_status_asof`.

**Tình huống độ nhạy riêng nếu loại duy nhất O104 khỏi toy:**

| Metric | Snapshot gốc | Sau khi loại O104 |
|---|---:|---:|
| Valid orders | **8** | **7** |
| Ledger value | **8,0 triệu** | **7,1 triệu** |
| Raw claim rows (trên valid orders) | **18** | **14** |
| Unique touches | **16** | **13** |
| Unique order–channel memberships | **15** | **12** |
| Multi-channel orders | **5** | **4** |

**Đây là một giả định để luyện đối soát, không thay bộ dữ liệu chính.** Giá trị mới có được do trừ đúng một order O104 và các claims liên quan, không phải cách đánh giá ảnh hưởng chiến dịch.

### 11.8. Hai bản ghi ledger có thể là một giao dịch thực tế

Ngược lại, nếu thanh toán retry tạo O101 và O101b là **hai ledger IDs cho cùng một đặt thuê thật**, `COUNT(DISTINCT order_id)` vẫn đếm **hai**, dù kinh tế chỉ có một giao dịch.

Để phát hiện loại duplicate business này cần:

- Payment/booking idempotency key.
- Transaction reference và customer identity hợp lệ.
- Thông tin listing, thời điểm, số tiền, trạng thái refund.
- Business policy về việc một người có thể đặt hai phòng/đơn thực trong cùng ngày.

**Đừng gộp hai đơn chỉ vì cùng user, cùng số tiền và gần timestamp** — chúng có thể là hai giao dịch hợp lệ. Phép hợp nhất phải có bằng chứng nghiệp vụ và idempotency contract.

### 11.9. Offline conversions và matching không chắc chắn

Với đặt thuê hoàn tất qua nhân viên tư vấn hoặc offline:

- Một offline order có thể không mang ID click/touch.
- Hệ thống quảng cáo có thể báo matched conversion theo một định danh tổng hợp.
- Một nguồn chỉ trả attribution counts, không xuất raw order IDs vì quyền riêng tư.

**Nếu không có linkage order-level đáng tin, không thể chỉ từ tổng 10 conversions ở nền tảng A và 12 ở B mà xác định chính xác có bao nhiêu orders overlap.** Khi đó cần:

- Báo aggregate claims **không cộng như unique orders**.
- Phân loại phần có deterministic match và phần unknown.
- Dùng privacy-preserving clean rooms hoặc phép đo aggregated lift khi thích hợp và được phép.
- Không cố nối danh tính cá nhân từ dữ liệu thiếu quyền sử dụng.

### 11.10. Direct và Organic không đồng nghĩa “không có tác động”

Ở toy, `Direct` và `Organic Search` cũng là channels dùng để mô tả touch. Điều này **không có nghĩa**:

- Direct luôn là kênh đầu tiên/trong sạch.
- Organic Search không chịu ảnh hưởng của paid marketing.
- Last non-direct luôn công bằng hơn last touch.

Ví dụ người dùng nhìn quảng cáo nhiều ngày trước rồi gõ URL trực tiếp có thể được last-touch ghi Direct. **Mô hình attribution là một quy ước báo cáo**, không quan sát trực tiếp “lý do thực” mà khách quyết định thuê.

### 11.11. Data quality gates trước khi publish

Một pipeline nên trả thêm **trạng thái kiểm tra**, không chỉ ra bảng credit:

| Gate | Điều kiện | Nếu không đạt |
|---|---|---|
| **Ledger uniqueness** | Một valid order row trên canonical key tại snapshot | Chặn hoặc quarantine order conflict. |
| **Claim namespace** | `tenant/source/touch_id` đúng grain | Không tự dedup ID trùng xuyên nguồn. |
| **Payload consistency** | Các receipt retry cùng key có nội dung tương đương | Quarantine conflicts, điều tra. |
| **Identity join** | Touch user có liên kết hợp lệ với order user | Không gán credit thiếu căn cứ. |
| **Time eligibility** | Touch xảy ra trước order trong lookback | Loại và báo count/reasons. |
| **Maturity** | Snapshot có đủ trạng thái hoàn/hủy và late events | Gắn provisional / chờ đủ kỳ. |
| **Order coverage** | Ledger orders thiếu claim được đo rõ | Nhãn Unattributed hoặc báo không bao phủ. |
| **Credit conservation** | Tổng credit/order = 1 trong scope | Chặn báo cáo phân bổ. |
| **Value reconciliation** | Tổng attributed value đúng ledger value | Audit rounding, currency, fan-out. |
| **Channel taxonomy** | Tên channel consistent giữa sources/time | Version mapping, không so trend sai. |

## 12. Sensitivity: thay cửa sổ có thể đổi số đơn đa kênh

### 12.1. Cửa sổ 7 ngày là lựa chọn, không phải sự thật cố định

Nếu chọn `[order_at-7\text{ ngày},order_at)`, mọi 16 touches logic trong toy đủ điều kiện.

Nếu **đổi riêng lookback còn 3×24 giờ**, nhưng giữ cùng 8 ledger orders và tập touches, một số touches trở thành **ngoài cửa sổ**. Chúng vẫn là những tương tác đã xảy ra, chỉ không còn thuộc **attribution policy mới**.

### 12.2. Đếm lại cho lookback 3 ngày (tình huống riêng)

| Order | Kênh còn đủ điều kiện trong 3 ngày | Số kênh | Multi-channel? |
|---|---|---:|---|
| O101 | Paid Search, Email | **2** | **Có** |
| O102 | Paid Search | **1** | Không |
| O103 | **Không có** | **0** | Không/Unattributed |
| O104 | Paid Search | **1** | Không |
| O105 | Direct | **1** | Không |
| O106 | Paid Search | **1** | Không |
| O107 | Email | **1** | Không |
| O108 | Paid Search, Email | **2** | **Có** |

**Kết quả 3 ngày theo timestamps toy:**

\[
\boxed{
2\text{ multi-channel orders}
\text{ (O101,O108)}
}.
\]

Tổng memberships:

\[
2+1+0+1+1+1+1+2=\boxed{9}.
\]

Vẫn có **8 ledger orders**, nhưng **O103 không có touch trong cửa sổ 3 ngày**, nên:

\[
9-8=1
\]

**không phải số lượt multi-channel thừa thực**. Đúng hơn:

\[
\sum_{o:|C(o)|>0}(|C(o)|-1)
=(2-1)+(2-1)=\boxed{2},
\]

và có **1 unattributed order**, vì vậy:

\[
9=8+2-1.
\]

**Bẫy quan trọng:** Công thức `N_{\mathrm{memberships}}-N_{\mathrm{ledger}}` chỉ bằng **excess channel memberships** khi **mọi order có ≥1 claim**. Nếu có order không được attribution, phải trừ đúng phần membership thừa và phần coverage thiếu riêng rẽ.

### 12.3. Viết công thức tổng quát cho mọi mức coverage

Gọi:

\[
U=\#\{o\in O:|C(o)|=0\}
\]

là số valid orders không có touch đủ điều kiện, và

\[
E=\sum_{o:|C(o)|>0}\big(|C(o)|-1\big)
\]

là số extra memberships **trên các order đã được claim**.

Khi đó:

\[
\boxed{
N_{\mathrm{memberships}}
=N_{\mathrm{orders}}-U+E
}.
\]

Kiểm tra:

- Lookback **7 ngày**: `15=8-0+7`.
- Lookback **3 ngày**: `9=8-1+2`.

**Công thức này giúp phân biệt hai vấn đề có thể triệt tiêu nhau trong tổng gộp**: attribution thiếu coverage và multi-channel double counting. Một dashboard chỉ báo `memberships-ledger` có thể che cả hai.

### 12.4. Sensitivity theo mô hình phân bổ

Trong cùng 7 ngày:

- First-touch chuyển phần lớn credit về những kênh xuất hiện sớm.
- Last-touch chuyển credit về những kênh sát conversion.
- Linear phân bổ cho mọi unique channel.

**Tổng credited orders và total credited value phải vẫn bằng 8 và 8m**, dù credit theo Paid Search/Email/Social thay đổi. Nếu thay mô hình mà total ledger bị đổi, có thể có lỗi implementation, thay đổi eligibility hoặc dữ liệu mới — không phải một khác biệt attribution hợp lệ đơn thuần.

### 12.5. Không trộn sensitivity với observed reality

Các kịch bản “3 ngày” và “hủy O104” là **những phép thay giả định riêng biệt**. Không được cộng kết quả 3 ngày với kết quả hủy O104 rồi gán đó là một dữ liệu thực thứ ba, trừ khi đề bài xác định rõ **cả hai thay đổi đồng thời** và ta tái tính từ nguồn.

Khi báo so sánh nên có các trường:

- `attribution_model_version`.
- `lookback_duration`.
- `eligible_channel_taxonomy_version`.
- `order_ledger_snapshot_at`.
- `claim_ingestion_cutoff_at`.
- `identity_policy_version`.
- `currency/value_definition`.

**Không so hai dashboard có các version khác nhau như một xu hướng hành vi khách hàng thuần túy.**

## 13. Thiết kế báo cáo kiểm toán để người ra quyết định không bị nhầm

### 13.1. Hai bảng khác nhau cho hai câu hỏi khác nhau

**Bảng A — Reconciliation và cảnh báo đa kênh**:

| KPI | Giá trị toy | Câu hỏi được trả lời |
|---|---:|---|
| Valid unique orders | **8** | Ledger có bao nhiêu đơn? |
| Net ledger order value | **8.000.000 VND** | Giá trị của 8 đơn theo định nghĩa đã chốt là bao nhiêu? |
| Raw claim receipts | **18** | Có bao nhiêu receipt rows vào kho? |
| Unique logical touch IDs | **16** | Có bao nhiêu touches sau khi loại retry? |
| Unique order–channel memberships | **15** | Bao nhiêu cặp đơn/kênh có claim đủ điều kiện? |
| Orders with ≥2 channels | **5** | Bao nhiêu đơn nhiều kênh cùng nhận công? |
| Multi-channel rate | **62,5%** | Trong 8 đơn, bao nhiêu % có ít nhất hai kênh? |
| Extra channel memberships | **7** | Có bao nhiêu lượt thừa khi cộng kênh ở scope đủ coverage? |
| Unattributed orders | **0** | Có bao nhiêu đơn không có claim trong cửa sổ? |
| Full-value membership sum | **14.100.000 VND** | Nếu mỗi channel nhận 100% giá trị, tổng báo cáo kênh bị phồng ra sao? |
| Linear attributed value sum | **8.000.000 VND** | Phân bổ credit có đối soát về ledger không? |

**Bảng B — Attribution credit theo channel**:

- Cột `touch_coverage_orders` = số đơn có channel tham gia.
- Cột `first_touch_credit` = số đơn được gán toàn phần theo first-touch.
- Cột `last_touch_credit` = số đơn được gán toàn phần theo last-touch.
- Cột `linear_order_credit` = số đơn quy đổi phân số theo linear.
- Cột `allocated_value_vnd` theo mô hình đã chốt.

**Không đặt cột “Total 15 orders” dưới bảng A**. Nếu bảng B có nhiều dòng kênh, tổng sau attribution phải được phân bổ theo rule bảo toàn credit, không cộng gross full-order claims để gọi là unique revenue.

### 13.2. Một bảng drill-down phải đủ để tìm nguồn số thừa

Đối với một đơn cần kiểm tra, hiển thị tối thiểu:

| Thuộc tính | Ví dụ O104 |
|---|---|
| Canonical order ID | **O104** |
| Order value / status as-of | **900.000 VND / VALID** |
| Order timestamp | **13/10/2026 20:00 +07** |
| Raw receipt rows | **4** |
| Logical touch IDs | **T06, T07, T08** |
| Duplicate receipt | **T07 xuất hiện 2 lần (R08,R09)** |
| Distinct channels | **Email, Social, Paid Search** |
| `n_channels` | **3** |
| First channel | **Email** |
| Last channel | **Paid Search** |
| Linear channel credit | **1/3 mỗi channel** |
| Linear value per channel | **300.000 VND mỗi channel** |
| Sum allocated value | **900.000 VND** |

**Không hiển thị PII không cần thiết**; các khóa giả định dùng trong bài là mã kỹ thuật. Với sản phẩm thực, phân quyền truy cập và ẩn danh hóa phải được áp dụng.

### 13.3. Mẫu câu báo cáo đúng

> “Trong bộ dữ liệu **giả định**, ledger có **8 đơn hợp lệ, trị giá tổng cộng 8.000.000 VND**. Bảng claims chứa **18 receipt rows**, trong đó hai dòng là retry của cùng `touch_id`, nên còn **16 touchpoints logic**. Sau khi gom một cặp `order_id×channel` một lần, có **15 memberships** trải trên 8 đơn. **Năm đơn** — O101, O102, O104, O107, O108 — được ít nhất hai kênh cùng nhận công, chiếm **62,5%** tổng đơn. Cộng số đơn riêng từng kênh thành 15 sẽ phồng **7 lượt ghi nhận**, còn cộng toàn bộ order value của các membership thành **14,1 triệu VND** sẽ vượt ledger **6,1 triệu**. Phân bổ bằng first-touch, last-touch hoặc linear credit theo unique channel đều phải bảo toàn tổng **8 đơn quy đổi và 8 triệu VND**, dù credit giữa các kênh thay đổi. Điều này là **kiểm toán quy gán**, chưa chứng minh kênh nào tạo incremental bookings.”

**Không nên viết:** “Email và Paid Search đã tạo thêm 6,1 triệu VND doanh thu”, “5 đơn bị gian lận” hoặc “mỗi platform có tổng conversions riêng nên cộng lại là 15 đơn”.

### 13.4. Đặt cảnh báo có ý nghĩa

Một dashboard tốt có thể có **các nhóm trạng thái**:

| Trạng thái | Cách xử lý |
|---|---|
| **VALID_MULTI_CHANNEL** | Cho phép trong journey; không nhân ledger totals; phân bổ credit theo policy. |
| **DUPLICATE_RECEIPT_RETRY** | Dedup technical key sau audit payload. |
| **SAME_CHANNEL_MULTITOUCH** | Không đánh dấu multi-channel; giữ thông tin frequency. |
| **UNKNOWN_ORDER_ID** | Quarantine link, kiểm tra mapping, không tự tạo ledger order. |
| **USER_ID_MISMATCH** | Điều tra identity/mapping và quyền riêng tư. |
| **TOUCH_AFTER_ORDER** | Loại khỏi pre-conversion attribution; giữ audit trail. |
| **OUTSIDE_LOOKBACK** | Không đủ điều kiện trong mô hình này, có thể nằm trong mô hình khác. |
| **PAYLOAD_ID_CONFLICT** | Dừng dedup key xung đột cho tới khi xác minh. |
| **UNATTRIBUTED_ORDER** | Giữ trong ledger, báo coverage và policy credit. |
| **ORDER_NOT_VALID_ASOF** | Không cộng vào valid-order conversion/value. |

**Không dồn tất cả lỗi vào nhãn “duplicate”**. Các trạng thái này có nguyên nhân và ảnh hưởng tới KPI khác nhau.

### 13.5. Dashboard số tổng nên chống cộng nhầm

Một giao diện hữu ích:

1. **Header cố định:** unique valid orders và ledger value.
2. **Attribution coverage:** đơn có/không có touch đủ điều kiện, phân phối số kênh/order.
3. **Raw audit:** retry duplicates, conflicting touch IDs, invalid links.
4. **Channel memberships:** các cột có tên `orders_touched` hoặc `full_claimed_value`, kèm cảnh báo “**hàng kênh có overlap — không cộng ra unique total**”.
5. **Allocated credits:** first/last/linear với tổng bảo toàn.
6. **Quality lineage:** source versions, lookback, identity policy, ledger snapshot và refresh time.

**Khi đổi mô hình attribution**, nên đặt **credit shift** thành một lớp riêng, không lẫn với thay đổi thực của unique bookings.

## 14. Phân biệt attribution với đo tác động chiến dịch

### 14.1. Mô hình attribution không tạo counterfactual

Một đơn được cả Paid Search và Email nhận công không cho biết:

- Nếu **tắt Paid Search**, order có còn xảy ra không?
- Nếu **không gửi Email**, khách có còn đặt thuê không?
- Nếu cả hai kênh cùng được tối ưu, có tạo thêm order mới hay chỉ dịch chuyển thời điểm/kênh?

Các mô hình first/last/linear **chỉ phân phối credit của 8 đơn đã quan sát**. Dù chọn mô hình nào:

\[
\text{Unique ledger orders vẫn là }8.
\]

### 14.2. Incrementality là một estimand khác

Nếu `Y_i(1)` là booking của user khi được gán chiến dịch và `Y_i(0)` khi không được gán, tác động nhân quả trung bình được quan tâm là:

\[
\tau=E[Y_i(1)-Y_i(0)].
\]

Một thí nghiệm holdout hợp lệ có thể ước lượng tác động này. **Bảng 8 orders trong bài không có treatment/control assignment**, nên **không thể tính incremental lift**, dù biết chính xác mọi touchpoint.

**Không gán `8` hay `15` là incremental conversions**. Cả hai đều là số đo quan sát/ghi nhận, không có đối chứng cho kết quả không chạy chiến dịch.

### 14.3. Last-click bias và channel cannibalization

Last-touch có thể ưu tiên kênh chạm sát conversion (Email, Paid Search); first-touch có thể ưu tiên kênh khởi đầu hành trình (Affiliate, Social, Organic Search).

Nếu giảm ngân sách một kênh dựa trên last-touch credit thấp:

- Có thể làm mất những người được kênh đó giới thiệu sớm.
- Booking được chuyển sang kênh còn lại nhưng **không tạo thêm** conversion.
- Số last-touch credit có thể thay đổi mà tổng unique orders không đổi.

**Credit shift không bằng incremental business value**. Cần quyết định ngân sách dựa trên marginal effect và chi phí/biên đóng góp, có guardrails, chứ không chỉ tổng full-claimed revenue của platform.

### 14.4. Dùng kết quả audit để đề xuất một bài toán tiếp theo

Sau khi phát hiện Paid Search và Email cùng nhận công O101/O104/O108, câu hỏi hợp lý là:

> “Email có làm tăng xác suất booking **so với không gửi Email** trên những người đủ điều kiện, trong khi Paid Search vẫn đang hoạt động theo cùng chính sách?”

Thiết kế có thể là **randomized email holdout**, assignment trước khi gửi, cùng outcome window và user identity, tính ITT. Nếu muốn tác động biên của Paid Search cần một thiết kế phù hợp riêng với khả năng spillover, ngân sách và nguồn cung.

**Phát hiện order multi-channel là bước đảm bảo đo lường đúng**, giúp tránh nhân số đơn trước khi đo hiệu quả thực; nó **không thay thế thí nghiệm**.

## 15. Các sai lầm thường gặp khi nhiều kênh cùng nhận một đơn

| Sai lầm | Điều gì sai? | Cách sửa |
|---|---|---|
| Cộng unique conversions **của từng kênh** thành unique conversions **toàn hệ thống** | Tập đơn theo kênh chồng lấn | Đếm unique order IDs trên ledger; tách channel membership. |
| `COUNT(*)` trong raw claims = số đơn | Một order có nhiều claims hoặc retry | Dùng ledger `COUNT(DISTINCT order_id)` sau khi xác minh order grain. |
| `COUNT(DISTINCT touch_id)` = số kênh | Một kênh có thể có nhiều touches | Dùng `COUNT(DISTINCT channel)` theo order. |
| `COUNT(*)>=2` xác định đơn nhiều kênh | O106 có hai Paid Search touches | Đếm kênh **phân biệt**, không đếm raw rows. |
| Coi O101 có hai kênh là hai đơn hợp lệ | Hai nguồn chỉ đang claim một conversion | Khóa `order_id` theo ledger. |
| Coi hai nguồn cùng claim một đơn là gian lận | Multi-touch có thể hoàn toàn hợp lệ | Chỉ kết luận **overlap**, điều tra fraud bằng bằng chứng riêng. |
| Coi hai touches cùng channel là retry | T10 và T11 có IDs/timestamps khác nhau | Dedup theo logical event ID, không theo `(order,channel)` nếu muốn bảo toàn journey. |
| Dedup chỉ theo `order_id` ngay từ đầu | Mất toàn bộ thông tin hành trình đa kênh | Giữ touch-level và membership-level riêng; order-level để đối soát. |
| Dedup theo `touch_id` xuyên nhiều nguồn | ID có thể chỉ unique trong source | Namespace `tenant,source,touch_id`. |
| Gặp ID trùng nhưng payload khác vẫn giữ một dòng bất kỳ | Có thể là ID collision/mapping bug | Quarantine và audit payload variants. |
| Join click event trực tiếp với order rồi `SUM(value)` | Giá trị bị nhân theo số clicks | Aggregate đúng grain hoặc phân bổ credit trước khi cộng. |
| Coi mọi raw claim là touch trước conversion | Có thể là email hậu mãi sau order | Filter `touch_at<order_at` và attribution window. |
| Dùng ingestion timestamp làm thời điểm touch | Late retries chuyển ngày sai | Dùng event-time; ingestion cho watermark. |
| Đổi lookback nhưng không đổi nhãn metric | Multi-channel count thay theo quy tắc | Version lookback/policy và ghi rõ cửa sổ. |
| Báo `memberships-ledger` là số extra trong mọi trường hợp | Nếu có unattributed orders, công thức đơn giản sai | Dùng `memberships=orders-unattributed+extra`. |
| Cho mọi channel 100% giá trị rồi cộng thành ledger value | Không bảo toàn credit trên một order | First/last/linear hoặc mô hình có `Σw=1`. |
| Chia credit đều theo 3 touches nhưng báo là 3 channels | Một channel có thể nhiều touches | Ghi rõ linear by touch hay by distinct channel. |
| Làm tròn 1/3 thành 0,33 trước khi tính tổng | Tổng credit/order có thể còn 0,99 | Giữ `NUMERIC`/full precision, làm tròn khi hiển thị. |
| Dùng `RANK()=1` khi timestamps trùng | Nhiều ties có thể nhận full credit | `ROW_NUMBER()` + tie policy; audit timestamps. |
| Nói First/Last/Linear cho biết ai **gây** booking | Attribution models chỉ phân công observed credit | Incrementality cần holdout/causal design. |
| Tắt kênh last-click thấp vì “không tạo đơn” | Có thể là kênh giới thiệu sớm | Đánh giá tác động biên/marginal lift, không chỉ last-touch. |
| Gọi last-touch Direct là “không có marketing” | Direct có thể theo sau nhiều marketing touches | Giải thích quy tắc Direct/last non-direct và giới hạn. |
| Ghép platform conversion ID với ledger bằng chuỗi trùng ngẫu nhiên | Khóa có thể không cùng namespace | Dùng mapping order-level được xác minh. |
| Ghép hai tenant chỉ bằng order ID | Có thể dùng chung ID ở hai hệ thống | Join bằng canonical `tenant_id,order_id`. |
| Gộp hai ledger orders có cùng user/amount/time | Có thể là hai giao dịch thực | Cần payment/idempotency key đáng tin. |
| Coi đơn refund đã hoàn tất vẫn là valid conversion trong snapshot mới | Trạng thái ledger thay đổi | Cùng as-of snapshot/status policy trong mọi lớp. |
| So tổng attributed value bằng VND với ledger chứa USD | Tổng tiền không cùng đơn vị | Chuẩn hóa tỷ giá/currency theo policy trước đối soát. |
| Im lặng xóa các đơn không có touch | Report mất denominator/coverage | Báo `Unattributed` hoặc tách coverage rõ. |
| Coi số conversion tự báo của mọi platform đều có order ID chuẩn | Một số nguồn chỉ có aggregate/estimated metrics | Phân loại deterministic vs modeled/unknown; không bịa mapping. |
| Khiếu nại rằng 15 claims chứng minh chiến dịch tạo 15 bookings | Không có counterfactual | Khóa reporting grain và tách causal experiment. |
| Không lưu lineage của model/window/snapshot | Hai dashboard khác chính sách nhưng cùng tên | Ghi metadata phiên bản và ngày dữ liệu. |

## 16. Bài tập tự luyện

**Bài 1–13 và 18** sử dụng **bộ toy chính có 8 valid orders và 18 raw receipts** ở mục 3. **Bài 14** thay lookback sang 3 ngày, **Bài 15** giả định loại O104, **Bài 16–17** thêm dữ liệu giả định riêng để kiểm tra lỗi; **không cộng các kịch bản thay đổi này trở lại số liệu chính**. Hãy tự giải trước khi mở đáp án.

### Bài 1 — Ba khái niệm

Giải thích bằng O101 sự khác nhau giữa **valid order**, **logical touchpoint** và **order–channel membership**. Vì sao O101 có hai kênh nhưng chỉ một order?

### Bài 2 — Retry thật sự

Trong 18 raw receipts, những touch IDs nào bị nhận hai lần? Sau dedup đúng, còn bao nhiêu unique touchpoints? Vì sao T10 và T11 không được dedup làm một **sự kiện logic**?

### Bài 3 — Phát hiện đa kênh

Liệt kê đúng **các order IDs có ≥2 distinct channels**. Tính số lượng và tỷ lệ trên 8 ledger orders. O106 thuộc nhóm multi-channel hay không?

### Bài 4 — Ba loại “tổng”

Tính tổng số **raw receipts**, **logical touches**, **unique order–channel pairs** và **unique ledger orders**. Giải thích ba phép giảm từ tầng trước sang tầng sau.

### Bài 5 — Phần đếm thừa

Với mọi đơn đều có claim trong toy 7 ngày, tính `N_{\mathrm{memberships}}-N_{\mathrm{orders}}` và tỷ lệ phồng count. Vì sao đây không phải tỷ lệ đơn multi-channel?

### Bài 6 — Fan-out của order value

Tính tổng giá trị nếu mỗi raw receipt row mang đầy đủ order value, nếu mỗi logical touch mang đầy đủ value và nếu mỗi unique order–channel membership mang đầy đủ value. So từng số với 8.000.000 VND ledger.

### Bài 7 — Phân bố số kênh/order

Có bao nhiêu order có đúng **1, 2, 3 distinct channels**? Dùng phân bố đó kiểm chứng tổng memberships bằng 15 và extra memberships bằng 7.

### Bài 8 — Overlap giữa Paid Search và Email

Liệt kê đơn thuộc Paid Search, đơn thuộc Email và giao hai tập. Tính số unique orders trong hợp Paid Search ∪ Email. Vì sao 5+4 không bằng số unique orders của hợp?

### Bài 9 — First-touch và last-touch

Tìm first và last channel cho **O104** và **O108**. Nếu dùng last-touch, Paid Search nhận bao nhiêu đơn và bao nhiêu VND? Nếu dùng first-touch, Email nhận bao nhiêu đơn và bao nhiêu VND?

### Bài 10 — Linear credit theo kênh phân biệt

Viết tỷ trọng linear cho **O104**, **O106** và **O108**. Giá trị phân bổ theo channel trên O104 là bao nhiêu? Vì sao O106 vẫn cho Paid Search credit=1?

### Bài 11 — Tổng linear credit

Tính tổng linear order credits của **Paid Search** và **Email** bằng phân số, và tổng allocated value cho hai kênh ấy. Kiểm tra rằng tổng credit của cả sáu kênh vẫn bằng 8.

### Bài 12 — Phân biệt câu hỏi

Một đồng nghiệp nói: “Social có 2 orders touched nên Social đã tạo ra 2 incremental bookings”. Câu đó sai ở đâu? Để đo incremental effect của Social, cần bổ sung loại thiết kế hoặc dữ liệu nào?

### Bài 13 — Kiểm toán O104 từ raw đến credit

Với O104, xác định: raw row count, unique touch IDs, unique channels, first/last, giá trị ledger, tổng giá trị bị nhân nếu mỗi raw receipt claim toàn bộ đơn, và tổng giá trị nếu chia linear theo unique channels.

### Bài 14 — Đổi lookback thành 3 ngày (tình huống riêng)

Giữ nguyên orders và timestamps, nhưng chỉ chấp nhận touches trong **72 giờ ngay trước mỗi đơn**. Có bao nhiêu unique memberships, bao nhiêu multi-channel orders, bao nhiêu unattributed orders? Tính extra memberships thực và kiểm tra công thức tổng quát.

### Bài 15 — Hủy đơn O104 (tình huống riêng)

Giả sử O104 bị đánh dấu `CANCELLED` tại snapshot mới và bị loại khỏi valid-order analysis. Tính valid-order count/value, raw claim rows đủ scope, logical touches, order–channel memberships và số multi-channel orders còn lại. Tại sao vẫn phải giữ raw event lịch sử để audit?

### Bài 16 — Touch sau conversion (tình huống riêng)

Giả sử thêm T17 (Email, O101) lúc **10/10/2026 15:00 +07**, trong khi O101 đặt lúc **12:00**. T17 có được tính trong last-touch attribution cho O101 không? Nếu lỡ tính, có thể tạo sai lệch gì?

### Bài 17 — Xung đột touch ID (tình huống riêng)

Giả sử một hệ thống gửi thêm bản ghi touch ID=T02 nhưng lại ghi order O107, channel Paid Search và timestamp khác. Tại sao đây không phải retry hợp lệ và tại sao không nên lấy `ROW_NUMBER=1` bỏ dòng còn lại mà không báo lỗi?

### Bài 18 — Viết memo kiểm toán 7–9 câu

Viết đoạn báo cáo cho CRM/marketing với đủ: ledger orders/value, raw receipts/touches/memberships, multi-channel order count/rate, phần phồng count/value, giải pháp credit conservation, trạng thái retry O101/O104 và giới hạn không được suy incrementality. Nêu hai bước hành động tiếp theo.

## 17. Đáp án và giải thích

<details>
<summary>Mở đáp án sau khi tự tính</summary>

**Bài 1.** O101 là **một đơn hợp lệ** của U01 trị giá 1.200.000 VND. Nó có **hai logical touchpoints T01 (Paid Search) và T02 (Email)** trong 7 ngày trước conversion, nên có hai **order–channel memberships**. Hai membership cùng tham chiếu O101, không tạo một order ID mới.

**Bài 2.** **T02** bị lặp ở R02/R03, **T07** bị lặp ở R08/R09. Có **18 raw rows trừ 2 retry = 16 unique touch IDs**. T10/T11 là hai tương tác Paid Search khác ID/timestamp của O106, nên không phải retry, dù chỉ tạo **một unique channel membership**.

**Bài 3.** Multi-channel orders: **O101, O102, O104, O107, O108**; tổng **5/8=62,5%**. O106 chỉ có Paid Search, nên `is_multi_channel=FALSE`.

**Bài 4.** **18 raw**, **16 logical touches**, **15 unique order–channel pairs**, **8 ledger orders**. `18→16` bỏ hai retry cùng touch ID; `16→15` gộp hai distinct Paid Search touches của O106 thành một channel membership; `15→8` bỏ chồng lấn order khi cộng kênh, không xóa mất thông tin multi-touch.

**Bài 5.** Extra memberships `15−8=7`, tỷ lệ phồng so với ledger `7/8=87,5\%`. Multi-channel order rate là **5/8=62,5%**, vì một order có 3 channels đóng góp **2 extras** nhưng chỉ tính **một order có multi-channel**.

**Bài 6.** Raw receipts **16.900.000 VND**; 16 logical touches **14.800.000 VND**; 15 order–channel memberships **14.100.000 VND**; ledger unique value **8.000.000 VND**. Phần thừa tương ứng là **8,9 triệu**, **6,8 triệu**, **6,1 triệu**. Không có khoản “doanh thu mới” nào ở phần thừa này.

**Bài 7.** **3 đơn** có 1 channel (O103,O105,O106), **3 đơn** có 2 channels (O101,O102,O107), **2 đơn** có 3 channels (O104,O108). Memberships `3×1+3×2+2×3=15`. Extras `3×0+3×1+2×2=7`.

**Bài 8.** Paid Search: `\{O101,O102,O104,O106,O108\}` (5). Email: `\{O101,O104,O107,O108\}` (4). Giao: `\{O101,O104,O108\}` (3). Hợp: `5+4−3=6` unique orders, không phải 9.

**Bài 9.** O104 first **Email**, last **Paid Search**. O108 first **Organic Search**, last **Email**. Theo last-touch, Paid Search nhận **3 đơn** (O102,O104,O106) và **2.400.000 VND**; theo first-touch, Email nhận **1 đơn** (O104) và **900.000 VND**.

**Bài 10.** O104: Email/Social/Paid Search mỗi kênh **1/3** và **300.000 VND**; O106: Paid Search **1** và **700.000 VND**; O108: Organic Search/Paid Search/Email mỗi kênh **1/3** và **166.666,67 VND trước làm tròn**. O106 có hai touches cùng một channel nên unique channel count=1, linear channel credit của Paid Search vẫn là 1.

**Bài 11.** Paid Search credit `1/2+1/2+1/3+1+1/3=\boxed{8/3}`, value **≈2.166.666,67 VND**. Email credit `1/2+1/3+1/2+1/3=\boxed{5/3}`, value **≈1.716.666,67 VND**. Các kênh còn lại: Social `5/6`, Organic `4/3`, Direct `1`, Affiliate `1/2`; tổng `8/3+5/3+5/6+4/3+1+1/2=8`.

**Bài 12.** “2 orders touched” có nghĩa Social có **claims/contacts** với O102 và O104, không phải đã **gây ra 2 bookings mới**. Cần randomized holdout hoặc một thiết kế nhân quả đáng tin, chốt assignment trước exposure và cùng outcome window, rồi so booking/giá trị giữa treatment và control để ước lượng incrementality.

**Bài 13.** O104: **4 raw receipts** (T06, T07, retry T07, T08), **3 logical touches**, **3 distinct channels**, first **Email**, last **Paid Search**, ledger **900.000 VND**. Nếu mỗi raw claim mang nguyên order value, bị tính `4×900.000=3.600.000`. Linear by unique channel: **3×(1/3×900.000)=900.000 VND**, bảo toàn ledger.

**Bài 14.** Với lookback **3 ngày**, O101 và O108 vẫn có 2 channels, các đơn khác tối đa 1; O103 không có touch. Có **9 memberships**, **2 multi-channel orders**, **1 unattributed order**, **2 extra memberships** thực. Bất biến: `9=8−1+2`. Không được gọi `9−8=1` là số extra thực vì nó trộn **2 extras−1 unattributed**.

**Bài 15.** Loại O104: **7 valid orders**, value **7.100.000 VND**, valid-order raw claims **14** (18−4), unique touches **13** (16−3), memberships **12** (15−3), multi-channel orders **4**. Raw claims của đơn hủy vẫn có thể được lưu trong audit trail với quyền truy cập phù hợp, nhưng không được cộng vào `VALID` booking attribution tại snapshot mới.

**Bài 16.** **Không**: T17 lúc 15:00 **sau** O101 đặt lúc 12:00 nên bị loại bởi `touch_at<order_at`. Nếu đưa vào, có thể gây tăng touch/membership count sai, đổi last-touch credit theo thứ tự/tie policy và kể email hậu mãi như nguyên nhân đặt thuê.

**Bài 17.** Cùng `touch_id=T02` nhưng order/channel/timestamp khác là **payload conflict hoặc namespace collision**, không phải bản retry của cùng nội dung. Nếu tự chọn dòng đầu, hệ thống mất dấu mapping lỗi và có thể gán order vào kênh/người sai. Cần audit `tenant,source,touch_id`, kiểm tra payload variants và quarantine trước khi dedup.

**Bài 18.** Ví dụ: “Số đơn hợp lệ từ ledger trong bộ dữ liệu giả định là **8**, tổng giá trị **8.000.000 VND**. Hệ thống tiếp nhận **18 raw channel claim rows**, trong đó hai bản retry của T02 và T07, nên còn **16 logical touchpoints**. Sau khi lấy một cặp order–channel duy nhất, có **15 memberships**. **Năm trong tám đơn** được ít nhất hai kênh nhận công, tương đương **62,5%**. Cộng từng channel thành 15 đơn sẽ làm phồng **7 lượt ghi nhận**; cộng nguyên giá trị order theo memberships thành **14,1 triệu VND** vượt ledger **6,1 triệu**. O106 có hai Paid Search touches nhưng chỉ một channel, nên không phải multi-channel. Cần cố định snapshot và dedup keys, sau đó dùng first/last/linear credit với tổng mỗi order bằng 1 để bảo toàn 8 đơn và 8 triệu VND. Đây không phải bằng chứng kênh nào tạo incremental bookings, vì chưa có counterfactual. Hướng tiếp theo là audit các payload/identity/timestamps ngoài toy và thiết kế holdout khi muốn đo causal lift của một kênh.”

</details>

## Checklist kiểm toán đơn hàng được nhiều kênh cùng ghi nhận

- [ ] Đã xác định **một đơn kinh doanh** là gì; ledger có canonical `tenant_id,order_id` và trạng thái as-of đáng tin.
- [ ] Đã chốt giá trị đối soát là `net_order_value`, revenue, GMV hay margin; không trộn các khái niệm.
- [ ] Đã chốt cửa sổ conversion và **attribution lookback** bằng timestamp, cùng timezone.
- [ ] Đã ghi rõ tập nguồn channel và taxonomy chuẩn; không gộp/tách channel tùy ý giữa các kỳ.
- [ ] Raw receipt ID, logical touch ID và order ID có **grain khác nhau**, không dùng thay nhau.
- [ ] Có `tenant/source` namespace cho logical touch ID; đã kiểm tra xung đột payload.
- [ ] Đã tách **duplicate retries** khỏi hai touches hợp lệ cùng channel.
- [ ] Đã lọc touch **đúng user**, **trước order**, **trong lookback**, đúng scope/snapshot.
- [ ] Đã báo số claims bị loại do unknown order, identity mismatch, outside window, late ingest hoặc payload conflict.
- [ ] Đã tạo một row trên `order_id,channel` để phát hiện **đa kênh**.
- [ ] Đã dùng `COUNT(DISTINCT channel)>=2` **theo order**; không dùng `COUNT(*)>=2` trên raw.
- [ ] Đã tính **multi-channel order count/rate** trên đúng denominator ledger orders.
- [ ] Đã đối chiếu **raw receipts → unique touches → unique memberships → ledger orders**.
- [ ] Đã đo **unattributed orders** và dùng `memberships=orders-unattributed+extras`.
- [ ] Đã phân biệt **orders touched by channel** với **unique total orders**; không cộng chéo các channel rows.
- [ ] Đã đối chiếu giá trị raw/touch/membership với sổ sách, không gọi phần phồng là doanh thu thật.
- [ ] Mô hình attribution **first/last/linear** được ghi rõ, có tie-break policy khi timestamps trùng.
- [ ] Linear by unique channel không bị nhầm với linear by touchpoint.
- [ ] Tổng credit mỗi attributed order bằng **1**, tổng credited orders/value khớp đúng scope ledger.
- [ ] Không làm tròn fractional credits quá sớm; nếu có sai số trình bày phải chú thích.
- [ ] Nếu nguồn không có order-level match đáng tin, báo **unknown/aggregate** thay vì tự đoán order IDs.
- [ ] Đã kiểm tra hủy/hoàn, đơn thiếu validity và khả năng duplicate business orders ở ledger.
- [ ] Đã lưu attribution policy version, ledger snapshot, claim ingestion cutoff và identity policy.
- [ ] Đã đặt tên metric và dashboard đủ rõ để **không gọi 15 memberships là 15 đơn**.
- [ ] Không kết luận **fraud, channel causality hay incremental lift** chỉ từ overlapping claims.
- [ ] Khi cần tối ưu ngân sách, đã tách **accounting attribution** khỏi thí nghiệm holdout/thiết kế nhân quả.
- [ ] Báo cáo có mẫu số, số liệu giả định/thực, phạm vi, kết quả QA và những điểm chưa biết.

## Ghi nhớ

**Một đơn được nhiều kênh cùng ghi nhận không đồng nghĩa có nhiều đơn thật hay có gian lận.** Bài toán đúng là kiểm tra **một order ledger ↔ nhiều logical touches ↔ nhiều distinct channels**, rồi đối soát attribution credit mà không nhân đơn hoặc giá trị. Trong bộ toy có **8 đơn hợp lệ trị giá 8.000.000 VND**, **18 raw receipt rows**, **16 unique touch IDs**, **15 order–channel memberships** và **5 đơn đa kênh** (O101,O102,O104,O107,O108), tức **62,5%**. Hai retry `T02/T07` là lỗi nhân raw rows; O106 có **hai Paid Search touches** nhưng chỉ **một channel**, nên không phải multi-channel. Cộng nguyên full order value theo 15 memberships thành **14.100.000 VND** sẽ vượt ledger **6.100.000 VND**; gán credit first-touch, last-touch hoặc linear by unique channel phải bảo toàn **8 đơn quy đổi và 8 triệu VND**. Nếu có unattributed orders, phải áp dụng **`memberships=orders-unattributed+extras`**, không mặc định `memberships-orders` là số lượt trùng. Trong **DATA_ANALYTICS**, hãy xác minh order keys, identity, thời gian, snapshot, repeat events và chính sách phân bổ trước khi báo cáo. **Attribution giúp kiểm toán ai được nhận công trên những đơn đã xảy ra; chỉ thiết kế nhân quả có đối chứng phù hợp mới giúp ước lượng đơn hoặc giá trị tăng thêm thực sự do chiến dịch.**







