# Giải thích chênh lệch lợi nhuận bằng biểu đồ cầu nối từ kế hoạch đến thực tế

> **Chương:** Lợi nhuận và hiệu quả đơn vị  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Sử dụng Python hoặc R để khám phá, kiểm tra và phân rã kết quả, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** chuẩn hóa lợi nhuận kế hoạch và thực tế trên cùng phạm vi; dựng biểu đồ cầu nối (profit waterfall/variance bridge) từ chênh lệch sản lượng, cơ cấu sản phẩm, giá bán, biến phí đơn vị và định phí; giải thích phương pháp phân bổ tác động và tương tác; kiểm chứng tổng các driver khớp tuyệt đối; đọc waterfall trong tình huống kinh doanh có thay đổi cơ cấu; viết mã Python, R và SQL để tái lập; nhận diện giới hạn của diễn giải nhân quả.

## 1. Câu hỏi kinh doanh: doanh thu tăng mà lợi nhuận lại giảm, vì sao?

Một doanh nghiệp bán hai dòng sản phẩm:

- **Standard (A):** lượng bán lớn, biên đóng góp theo đơn vị thấp hơn.
- **Premium (B):** lượng bán ít hơn nhưng biên đóng góp theo đơn vị cao hơn.

Cuối tháng, đội bán hàng báo **doanh thu tăng từ 240 triệu lên 265,5 triệu VND**, nhưng tài chính báo **lợi nhuận đóng góp sau định phí giảm từ 60 triệu xuống 56 triệu VND**. Tổng lượng bán còn tăng 5%. Người quản lý đặt câu hỏi:

> “Vì sao doanh thu và số đơn vị tăng nhưng lợi nhuận lại thấp hơn kế hoạch 4 triệu? Do giảm giá, chi phí đầu vào, thay đổi sản phẩm bán ra hay chi phí cố định?”

Một phép trừ `56−60=−4` triệu VND **chỉ cho biết kết quả**, chưa xác định nguyên nhân đóng góp vào biến động. Biểu đồ cầu nối (waterfall) giúp bắt đầu từ **profit kế hoạch**, cộng lần lượt từng tác động có định nghĩa rõ và đi tới **profit thực tế**. Mỗi thanh dương/âm là một **phân bổ số học theo quy tắc đã chọn** — không tự là ước lượng tác động nhân quả.

### 1.1. Hình dung cầu nối

```mermaid
flowchart LR
    A["Kế hoạch 60,0 triệu"] -->|"Volume +5,0"| B["65,0"]
    B -->|"Mix +9,0"| C["74,0"]
    C -->|"Price −4,5"| D["69,5"]
    D -->|"Variable unit cost −7,5"| E["62,0"]
    E -->|"Fixed cost −6,0"| F["Thực tế 56,0 triệu"]
```

Lưu ý sơ đồ này thể hiện **các mốc cộng dồn**, không thay thế một biểu đồ waterfall có thanh nổi. Ở các mục tiếp theo, ta xác minh từng con số, vẽ waterfall đúng quy tắc và dùng các phép kiểm để phát hiện dữ liệu sai.

## 2. Khóa metric contract trước khi tính

### 2.1. Lợi nhuận nào?

Trong bài này, **lợi nhuận được nghiên cứu** là *lợi nhuận đóng góp sau định phí thuộc phạm vi*:

\[
\boxed{
\Pi
=\sum_{i=1}^{K}Q_i(P_i-C_i)-F
}
\]

với:

| Ký hiệu | Ý nghĩa | Đơn vị trong bài |
|:--|:--|:--|
| `i` | Mã dòng sản phẩm/SKU đã ánh xạ ổn định | Standard A, Premium B |
| `Q_i` | Số đơn vị **bán thuần đủ điều kiện** trong kỳ | unit |
| `P_i` | Doanh thu **thuần bình quân/đơn vị**, sau discount/return theo policy | VND/unit |
| `C_i` | **Biến phí bình quân/đơn vị** tương ứng số lượng đó, gồm các khoản đã định nghĩa | VND/unit |
| `m_i=P_i-C_i` | Biên đóng góp/đơn vị (*unit contribution margin*) | VND/unit |
| `F` | Định phí trong cùng kỳ và phạm vi sản phẩm | VND/kỳ |
| `\Pi` | Lợi nhuận đóng góp sau định phí, **không mặc định là lợi nhuận ròng kế toán** | VND/kỳ |

**Đây không phải EBITDA hay net income** nếu còn các lớp như khấu hao, lãi vay, thuế, các khoản một lần hoặc các nguồn doanh thu/chi phí khác ở ngoài phạm vi. Nếu doanh nghiệp cần giải thích P&L hoàn chỉnh, phải bổ sung driver cho các khoản khác, không gọi chênh chưa giải thích là bằng 0.

### 2.2. Kế hoạch và thực tế phải so cùng điều kiện

Trong tình huống giả định:

- **Kỳ:** tháng 10/2026, đã kết thúc; **snapshot thực tế:** 15/11/2026 12:00 UTC sau khi đã đối soát dữ liệu theo giả định.
- **Plan version:** `PLAN-2026-10-V1`, khóa trước kỳ để không thay kế hoạch sau khi biết kết quả.
- **Actual version:** `ACT-2026-10-CLOSED-V1`.
- **Đơn vị bán:** số unit hàng **bán và giữ lại** theo metric contract; không dùng số order chứa nhiều unit để thay cho `Q_i`.
- **Tiền:** toàn bộ là VND, giá/biến phí cùng chính sách **chưa bao gồm các sắc thuế cần xử lý riêng**; discount và refund đã được phản ánh vào doanh thu thuần, không trừ lần nữa.
- **Variable unit cost:** bao gồm giá vốn và biến phí trực tiếp theo đơn vị theo quy tắc cố định cho bài. Không cộng lại các khoản này trong `F`.
- **Fixed cost:** chi phí vận hành thuộc phạm vi như nhân sự cố định, hạ tầng phân bổ, phần marketing cố định; **không** chứa các biến phí đã tính ở `C_i`.
- **Phạm vi:** chỉ **A và B**; không có sản phẩm mới/chấm dứt, điều chỉnh chưa phân loại, khoản lãi/thuế/FX, hàng trả chưa hoàn tất hoặc thiếu hồ sơ.

Đây là **case học tập giả định**, không phải dữ liệu doanh nghiệp có thật. Trong môi trường sản xuất cần xác minh nhiều nguồn thực và chính sách kế toán trước khi chốt bridge.

### 2.3. Số dương/âm phải nhất quán

Với cách trình bày **đi từ kế hoạch sang thực tế**, quy ước:

```text
Positive driver  (+) → làm lợi nhuận thực tế cao hơn kế hoạch.
Negative driver  (−) → làm lợi nhuận thực tế thấp hơn kế hoạch.

Volume tăng ở mức margin tốt       → (+).
Mix chuyển sang sản phẩm margin cao → (+).
Giá bán thực tế thấp hơn plan       → (−).
Biến phí/đơn vị thực tế tăng        → (−).
Định phí thực tế tăng              → (−).
```

Không lấy “actual cost − planned cost” rồi vẽ luôn là thanh **dương** trong profit bridge. **Tăng chi phí** thông thường có dấu **âm** đối với lợi nhuận. Có thể dùng màu sắc thêm, nhưng dấu và nhãn phải đủ nghĩa ngay cả khi in đen trắng.

## 3. Bộ số liệu chính: hai dòng sản phẩm, một tháng

### 3.1. Bảng đầu vào

| Dòng | Kỳ | `Q` unit | `P` nghìn VND/unit | `C` nghìn VND/unit | `m=P−C` nghìn VND/unit |
|:--|:--|--:|--:|--:|--:|
| **Standard A** | **Kế hoạch** | **800** | **200** | **120** | **80** |
| **Premium B** | **Kế hoạch** | **200** | **400** | **220** | **180** |
| **Standard A** | **Thực tế** | **750** | **190** | **124** | **66** |
| **Premium B** | **Thực tế** | **300** | **410** | **235** | **175** |

Định phí: **kế hoạch 40 triệu VND**, **thực tế 46 triệu VND**.

Đơn vị của bảng: `P, C, m` tính bằng **nghìn VND/đơn vị**; từ đây nhiều tổng dùng **triệu VND**, nêu rõ ký hiệu **tr VND**. Ví dụ `800×200 nghìn=160.000 nghìn=160 triệu VND`. Không được lấy `800×200=160.000` rồi gắn nhãn “160.000 triệu”.

### 3.2. Kết quả kế hoạch theo từng dòng

**A — kế hoạch:**

\[
\begin{aligned}
\mathrm{Revenue}_{0,A}&=800\times200.000=160.000.000,\\
\mathrm{VariableCost}_{0,A}&=800\times120.000=96.000.000,\\
\mathrm{Contribution}_{0,A}&=800\times80.000=64.000.000.
\end{aligned}
\]

**B — kế hoạch:**

\[
\begin{aligned}
\mathrm{Revenue}_{0,B}&=200\times400.000=80.000.000,\\
\mathrm{VariableCost}_{0,B}&=200\times220.000=44.000.000,\\
\mathrm{Contribution}_{0,B}&=200\times180.000=36.000.000.
\end{aligned}
\]

**Tổng kế hoạch:**

```text
Revenue plan      = 160 +  80 = 240 triệu VND.
Variable cost     =  96 +  44 = 140 triệu VND.
Contribution      =  64 +  36 = 100 triệu VND.
Fixed cost plan   =                 40 triệu VND.
PROFIT plan       = 100 − 40      = 60 triệu VND.

Total units Q0 = 800 + 200 = 1.000.
Plan mix A = 800/1000 = 80%.
Plan mix B = 200/1000 = 20%.
Plan avg unit contribution = 100 triệu/1.000
                           = 100.000 VND/unit.
```

### 3.3. Kết quả thực tế theo từng dòng

**A — thực tế:**

\[
\begin{aligned}
\mathrm{Revenue}_{1,A}&=750\times190.000=142.500.000,\\
\mathrm{VariableCost}_{1,A}&=750\times124.000=93.000.000,\\
\mathrm{Contribution}_{1,A}&=750\times66.000=49.500.000.
\end{aligned}
\]

**B — thực tế:**

\[
\begin{aligned}
\mathrm{Revenue}_{1,B}&=300\times410.000=123.000.000,\\
\mathrm{VariableCost}_{1,B}&=300\times235.000=70.500.000,\\
\mathrm{Contribution}_{1,B}&=300\times175.000=52.500.000.
\end{aligned}
\]

**Tổng thực tế:**

```text
Revenue actual      = 142,5 + 123,0 = 265,5 triệu VND.
Variable cost       =  93,0 +  70,5 = 163,5 triệu VND.
Contribution        =  49,5 +  52,5 = 102,0 triệu VND.
Fixed cost actual   =                  46,0 triệu VND.
PROFIT actual       = 102,0 − 46,0  = 56,0 triệu VND.

Total units Q1 = 750 + 300 = 1.050.
Actual mix A = 750/1050 = 71,4286%.
Actual mix B = 300/1050 = 28,5714%.
Actual avg unit contribution = 102 triệu/1.050
                             ≈ 97.142,86 VND/unit.
```

### 3.4. Bảng tổng hợp mà quản lý thường nhìn đầu tiên

| Chỉ tiêu | Kế hoạch | Thực tế | `Actual−Plan` | Diễn giải ngắn |
|:--|--:|--:|--:|:--|
| **Số đơn vị net** | **1.000** | **1.050** | **+50** | Tăng **5%** về lượng. |
| **Doanh thu** | **240,0 tr** | **265,5 tr** | **+25,5 tr** | Tăng **10,625%** về doanh thu. |
| **Biến phí** | **140,0 tr** | **163,5 tr** | **+23,5 tr** | Tăng nhanh, phải tách do volume/mix/unit cost. |
| **Contribution** | **100,0 tr** | **102,0 tr** | **+2,0 tr** | Đóng góp tăng ít hơn doanh thu. |
| **Định phí** | **40,0 tr** | **46,0 tr** | **+6,0 tr** | Bất lợi cho lợi nhuận. |
| **Profit sau định phí** | **60,0 tr** | **56,0 tr** | **−4,0 tr** | Thấp hơn kế hoạch **6,67%** so với mức plan. |
| **Contribution margin %** | **41,67%** | **38,42%** | **−3,25 pp** | Tỷ lệ đóng góp/doanh thu suy giảm. |
| **Profit margin %** | **25,00%** | **21,09%** | **−3,91 pp** | Tỷ suất giảm dù doanh thu tăng. |

*Các tỷ lệ và chênh lệch điểm phần trăm được làm tròn khi trình bày; tính bridge bằng giá trị gốc không làm tròn giữa các bước.*

**Phát hiện ban đầu:** có dấu hiệu **pha loãng tỷ suất lợi nhuận**. Tuy nhiên không thể nói “mix xấu đi” chỉ vì contribution margin % giảm: tỷ trọng Premium B **tăng**, và B có **unit contribution plan cao hơn A**. Phải tách **mix** với **price, unit cost và fixed cost**, thay vì suy từ một tỷ lệ tổng hợp.

## 4. Vì sao cần tách Volume và Mix?

### 4.1. Tổng lượng tăng có thể đồng thời đổi tỷ trọng bán

Giả sử doanh nghiệp bán **nhiều hơn** nhưng tập trung vào dòng biên thấp, contribution có thể kém hơn dù `Q_1>Q_0`. Ngược lại, khi tỷ trọng sản phẩm có biên đóng góp cao tăng, kết quả hưởng lợi từ **mix**.

Với hai sản phẩm:

| Thành phần | Plan | Actual | Thay đổi |
|:--|--:|--:|--:|
| Tổng units | 1.000 | 1.050 | **+50** |
| Units Standard A | 800 | 750 | **−50** |
| Units Premium B | 200 | 300 | **+100** |
| Tỷ trọng A | 80% | 71,43% | **−8,57 pp** |
| Tỷ trọng B | 20% | 28,57% | **+8,57 pp** |

Nếu chỉ tính volume driver theo từng SKU tại margin kế hoạch:

\[
\sum_i (Q_{1,i}-Q_{0,i})m_{0,i}
=(-50)(80.000)+(100)(180.000)
=+14.000.000.
\]

Số **+14 triệu** là **quantity impact tổng hợp**, bao gồm **cả tăng tổng lượng lẫn chuyển mix**. Nó không phải tác động “chỉ vì tăng 50 đơn vị” và cần được tách rõ:

\[
\underbrace{+14}_{\mathrm{Quantity\,combined}}
=\underbrace{+5}_{\mathrm{Pure\,Volume}}
+\underbrace{+9}_{\mathrm{Mix}}\quad(\mathrm{triệu\ VND}).
\]

### 4.2. Sản lượng giả định ở cơ cấu kế hoạch

Giữ tỷ trọng plan **A80% / B20%** nhưng áp **tổng lượng thực tế 1.050**:

```text
Expected A at plan mix = 1.050 × 80% = 840 units.
Expected B at plan mix = 1.050 × 20% = 210 units.

Actual A = 750, thấp hơn mốc plan mix 90 units.
Actual B = 300, cao hơn mốc plan mix 90 units.
```

Tổng vẫn là 1.050, nên chuyển 90 units từ A sang B là **thay đổi cơ cấu**, không phải phát sinh 90 units mới.

### 4.3. Tại sao không dùng revenue share thay cho unit share?

Trong mô hình này, profit bằng `Σ Q_i(P_i−C_i)`. Volume/mix theo **unit của SKU** là cách phân rã tự nhiên khi có một đơn vị vật lý có ý nghĩa so sánh.

Nếu doanh nghiệp phân tích dịch vụ có đơn vị không đồng nhất (ví dụ “1 hợp đồng enterprise” và “1 lần đặt chỗ”), không nên cộng unit máy móc. Có thể:

- Chọn một hoạt động chuẩn hóa (equivalent units, weighted transactions, user-months) có thẩm định;
- Tách bridge theo dòng kinh doanh có đơn vị riêng, rồi cộng **contribution VND**;
- Hoặc dùng revenue-based bridge và giải thích cách tính tương tác, tránh trộn volume “số đơn” với mix “doanh thu”.

**Với ví dụ này**, mỗi quantity là **một unit sản phẩm**, cơ cấu theo số unit được định nghĩa rõ từ đầu.

## 5. Phân rã cầu nối: năm driver cộng đúng về thực tế

Đặt:

\[
Q_t=\sum_iQ_{t,i},\quad
s_{t,i}=\frac{Q_{t,i}}{Q_t},\quad
m_{0,i}=P_{0,i}-C_{0,i}.
\]

Với hai mốc `0` (plan), `1` (actual), và `F_0,F_1` là fixed cost cùng phạm vi, chọn **quy ước phân rã theo trình tự**:

1. Giữ **mix plan và unit margin plan** để thay **tổng volume** từ `Q_0` sang `Q_1`.
2. Giữ **unit margin plan** và `Q_1` để thay **mix** từ plan sang actual.
3. Trên **units actual**, thay **giá bán net** từ plan sang actual.
4. Trên **units actual**, thay **unit variable cost** từ plan sang actual.
5. Thay **fixed cost** từ plan sang actual.

Quy ước này giúp có **không có residual** trong mô hình lợi nhuận tuyến tính đã nêu. Nó cũng quyết định khoản tương tác giữa lượng và giá/chi phí **được phân vào driver nào**; không có một cách chia duy nhất đúng cho mọi báo cáo.

### 5.1. Driver 1 — Pure volume: +5 triệu VND

Khi giữ tỷ trọng và unit margin kế hoạch, mỗi unit trung bình plan có contribution:

\[
\bar m_0=\sum_i s_{0,i}m_{0,i}
=0,8(80.000)+0,2(180.000)
=100.000\ \mathrm{VND/unit}.
\]

Doanh nghiệp bán hơn kế hoạch `Q_1-Q_0=50` unit:

\[
\boxed{
\mathrm{Volume}
=(Q_1-Q_0)\bar m_0
=50(100.000)=+5.000.000.
}
\]

Đây là câu trả lời có điều kiện: **nếu chỉ tổng lượng tăng 5% mà vẫn giữ đúng mix, price và cost plan**, profit sẽ tăng **5 triệu VND** so với plan (fixed không đổi). Không phải mọi unit bán thêm đều đóng góp đúng 100.000 VND thực tế.

### 5.2. Driver 2 — Product mix: +9 triệu VND

Ở tổng lượng thực tế `Q_1=1.050`, so **số unit actual** với số **đáng lẽ có theo plan mix**:

\[
\boxed{
\mathrm{Mix}
=\sum_i(Q_{1,i}-Q_1s_{0,i})m_{0,i}.
}
\]

Với A và B:

```text
Plan mix at actual Q1:
  A = 840; B = 210.

Actual mix:
  A = 750; B = 300.

Contribution from shift:
  A: (750−840)×80.000   = −7.200.000 VND.
  B: (300−210)×180.000  = +16.200.000 VND.

Mix variance = +9.000.000 VND.
```

Một cách tính nhanh cho hai SKU:

\[
\mathrm{Mix}
=90(180.000-80.000)
=\boxed{+9.000.000}.
\]

**Cơ cấu Premium B tăng là có lợi xét theo margin kế hoạch**, mặc dù unit margin thực tế của cả hai sản phẩm đã thay đổi. Phần thay đổi unit margin sẽ được giải thích ở các driver **price** và **variable cost**.

### 5.3. Driver 3 — Net selling price: −4,5 triệu VND

Giữ actual units và cost plan. Giá bán thực tế A giảm `200→190 nghìn`, B tăng `400→410 nghìn`:

\[
\boxed{
\mathrm{Price}
=\sum_iQ_{1,i}(P_{1,i}-P_{0,i}).
}
\]

```text
A: 750×(190.000−200.000) = −7.500.000 VND.
B: 300×(410.000−400.000) = +3.000.000 VND.

Price variance = −4.500.000 VND.
```

**Price** ở đây là *net revenue per unit*, đã gồm tác động của discount/markdown trong phạm vi đã chọn. Không thể tự nói A giảm vì đội sales “hạ giá niêm yết”: cũng có thể do khuyến mại sâu hơn, chiết khấu theo kênh, chính sách bundle hoặc refund làm net price thấp đi. Muốn tìm nguyên nhân sâu hơn, cần dữ liệu giá niêm yết, discount, channel và giao dịch gốc.

### 5.4. Driver 4 — Unit variable cost: −7,5 triệu VND

Giữ actual units và actual price. Unit cost A tăng `120→124 nghìn`, B tăng `220→235 nghìn`:

\[
\boxed{
\mathrm{UnitCost}
=-\sum_iQ_{1,i}(C_{1,i}-C_{0,i}).
}
\]

```text
A: −750×(124.000−120.000) = −3.000.000 VND.
B: −300×(235.000−220.000) = −4.500.000 VND.

Variable unit cost variance = −7.500.000 VND.
```

**Chi phí tăng 7,5 triệu ở cùng actual units** là tác động bất lợi trên cầu nối profit. Nó chưa nói tăng do **giá nguyên vật liệu**, **vận chuyển**, **thất thoát**, **năng suất** hay **thay đổi công thức phân bổ**. Các nguyên nhân đó cần phân rã cấp hai nếu dữ liệu cho phép.

### 5.5. Driver 5 — Fixed cost: −6 triệu VND

`F_0=40` triệu và `F_1=46` triệu:

\[
\boxed{
\mathrm{FixedCost}=-(F_1-F_0)
=-(46-40)\ \mathrm{triệu}
=-6.000.000\ \mathrm{VND}.
}
\]

Nếu một khoản tăng định phí là **đầu tư có chủ đích vào năng lực kỳ sau**, vẫn phải ghi tác động bất lợi trong kỳ này; nhưng khuyến nghị không nhất thiết là **cắt ngay toàn bộ 6 triệu**. Cần hỏi chi phí tăng thuộc ngân sách cố định hay **tái phân loại biến phí**, phát sinh một lần hay định kỳ, có được phê duyệt/đem lại lợi ích về sau không.

### 5.6. Cộng dồn thành cầu nối không có chênh lệch dư

| Bước | Driver trên cầu nối | Tác động (triệu VND) | Profit cộng dồn (triệu VND) |
|:--|:--|--:|--:|
| **0** | **Plan profit** | — | **60,0** |
| **1** | Pure volume | **+5,0** | **65,0** |
| **2** | Product mix | **+9,0** | **74,0** |
| **3** | Net selling price | **−4,5** | **69,5** |
| **4** | Unit variable cost | **−7,5** | **62,0** |
| **5** | Fixed cost | **−6,0** | **56,0** |
| **6** | **Actual profit** | — | **56,0** |

\[
\boxed{
60+5+9-4,5-7,5-6=56\ \mathrm{triệu\ VND}.
}
\]

Chênh profit:

\[
\Delta\Pi=\Pi_1-\Pi_0=56-60=\boxed{-4\ \mathrm{triệu\ VND}}.
\]

Tổng các driver:

\[
5+9-4,5-7,5-6=\boxed{-4\ \mathrm{triệu\ VND}}.
\]

**Bất biến bắt buộc:** `plan_profit + Σdrivers = actual_profit`. Nếu không khớp, **không bịa một thanh “Other” để che sai sót** mà chưa đối soát; trước tiên kiểm scope, dữ liệu thiếu, unit, returns, công thức giá/cost, làm tròn và thứ tự decomposition.

## 6. Chứng minh công thức đóng hoàn toàn, không chỉ kiểm bằng số

Đặt:

\[
\Pi_0=\sum_iQ_{0,i}m_{0,i}-F_0,\qquad
\Pi_1=\sum_iQ_{1,i}(P_{1,i}-C_{1,i})-F_1.
\]

Với `Q_{0,i}=Q_0s_{0,i}` và `m_{0,i}=P_{0,i}-C_{0,i}`:

\[
\begin{aligned}
\mathrm{Volume}+\mathrm{Mix}
&=(Q_1-Q_0)\sum_i s_{0,i}m_{0,i}
+\sum_i(Q_{1,i}-Q_1s_{0,i})m_{0,i}\\
&=\sum_i(Q_{1,i}-Q_{0,i})m_{0,i}.
\end{aligned}
\]

Cộng price, cost và fixed:

\[
\begin{aligned}
\sum D
&=\sum_i(Q_{1,i}-Q_{0,i})(P_{0,i}-C_{0,i})\\
&\quad+\sum_iQ_{1,i}(P_{1,i}-P_{0,i})\\
&\quad-\sum_iQ_{1,i}(C_{1,i}-C_{0,i})-(F_1-F_0)\\
&=\sum_iQ_{1,i}(P_{1,i}-C_{1,i})
-\sum_iQ_{0,i}(P_{0,i}-C_{0,i})-F_1+F_0\\
&=\Pi_1-\Pi_0.
\end{aligned}
\]

**Vì vậy residual chính xác bằng 0** nếu cùng tập SKU, cùng định nghĩa `Q,P,C,F`, không có khoản ngoài mô hình, và tính toán không bị sai/cắt làm tròn. Đây là **bất biến đại số** của cách phân rã đã chọn, không phải do bộ số minh họa ngẫu nhiên được thiết kế để khớp.

## 7. Một lớp kiểm chứng thứ hai: phân rã doanh thu và biến phí riêng

Lợi nhuận có dạng:

\[
\Pi=\mathrm{Revenue}-\mathrm{VariableCost}-\mathrm{FixedCost}.
\]

Hãy kiểm ngược các biến động:

```text
Revenue change = 265,5 − 240 = +25,5 triệu.
Variable cost change = 163,5 − 140 = +23,5 triệu.
Fixed cost change = 46 − 40 = +6,0 triệu.

Profit change = +25,5 −23,5 −6,0 = −4,0 triệu.
```

### 7.1. Revenue bridge

Plan average revenue/unit:

\[
\bar P_0=\frac{240\mathrm{\ triệu}}{1.000}=240.000.
\]

| Revenue driver | Công thức | Tác động (tr VND) |
|:--|:--|--:|
| **Volume** | `(1050−1000)×240.000` | **+12,0** |
| **Mix** | `(750−840)×200.000+(300−210)×400.000` | **+18,0** |
| **Price** | `750(190.000−200.000)+300(410.000−400.000)` | **−4,5** |
| **Tổng revenue change** | `+12+18−4,5` | **+25,5** |

`240+25,5=265,5` triệu VND, khớp tổng doanh thu thực tế.

### 7.2. Variable cost bridge

Plan average variable cost/unit:

\[
\bar C_0=\frac{140\mathrm{\ triệu}}{1.000}=140.000.
\]

| Variable cost driver | Công thức | Tăng chi phí (tr VND) |
|:--|:--|--:|
| **Volume** | `(1050−1000)×140.000` | **+7,0** |
| **Mix** | `(750−840)×120.000+(300−210)×220.000` | **+9,0** |
| **Unit variable cost** | `750(124.000−120.000)+300(235.000−220.000)` | **+7,5** |
| **Tổng variable cost change** | `+7+9+7,5` | **+23,5** |

`140+23,5=163,5` triệu VND, khớp tổng biến phí thực tế.

Khi chuyển sang profit bridge, nhớ **đổi dấu chi phí**:

```text
Pure volume profit effect = +12,0 revenue − 7,0 costs
                          = +5,0 triệu VND.

Mix profit effect         = +18,0 revenue − 9,0 costs
                          = +9,0 triệu VND.

Net price effect          = −4,5 triệu VND.
Unit cost profit effect   = −7,5 triệu VND.
Fixed cost profit effect  = −6,0 triệu VND.
```

Đây là **cross-check độc lập về dòng tính** so với công thức unit contribution, dùng để phát hiện công thức sai chiều hoặc chi phí không thuộc đúng scope.

## 8. Nguyên tắc vẽ biểu đồ waterfall không đánh lừa

### 8.1. Thanh tổng và thanh biến động cần hai quy tắc khác nhau

Một biểu đồ waterfall profit bridge chuẩn có:

- **Thanh đầu Plan = 60** bắt đầu từ trục 0.
- **Thanh volume +5** bắt đầu từ cao độ 60, kết thúc tại 65.
- **Thanh mix +9** bắt đầu từ 65, kết thúc 74.
- **Thanh price −4,5** đi **từ 74 xuống 69,5**.
- **Thanh unit cost −7,5** đi từ 69,5 xuống 62.
- **Thanh fixed cost −6** đi từ 62 xuống 56.
- **Thanh cuối Actual = 56** bắt đầu từ trục 0.

**Không** vẽ tất cả các driver là thanh dọc từ trục 0 rồi bảo đó là waterfall: thanh driver phải **nổi giữa hai mức lũy kế** để người xem thấy cách thay đổi profit.

### 8.2. Bản nháp ASCII để hiểu hình dáng

```text
Profit, triệu VND

74,0                         ┌──────────┐
                             │  Mix +9  │
69,5                         └──────────┘ ┌────────────┐
                                          │Price −4,5  │
65,0              ┌──────────┐            └────────────┘
                  │Volume +5 │
62,0              └──────────┘                           ┌──────────────┐
                                                        │Unit cost −7,5│
60,0  ┌──────────┐                                       └──────────────┘
      │Plan 60,0 │                                                       ┌────────────┐
56,0  │          │                                                       │Fixed −6,0  │ ┌──────────┐
      │          │                                                       └────────────┘ │Actual56,0│
 0,0  └──────────┘                                                                       └──────────┘
        Start        volume      mix         price           unit cost       fixed           End

Sơ đồ ASCII chỉ minh họa logic đứng/nổi; hãy dùng bảng mốc
trong mục 5.6 làm số liệu nguồn khi dựng chart thực.
```

### 8.3. Các yêu cầu để waterfall dễ đọc và có thể đối soát

| Thành phần thiết kế | Quy tắc |
|:--|:--|
| **Trục tung** | Ghi **“Profit, triệu VND”**, không để số không có đơn vị. |
| **Cột tổng** | Plan và Actual neo về 0, phân biệt với cột driver nổi. |
| **Màu** | Có thể phân biệt tăng/giảm/tổng bằng màu, nhưng **phải ghi dấu +/−** và nhãn. |
| **Cột driver** | Giá trị **signed variance**, không tự chuyển cost driver sang dương. |
| **Nhãn** | Tránh “chi phí” mơ hồ; dùng “Unit variable cost −7,5” và “Fixed cost −6”. |
| **Đường nối** | Nối mức kết thúc của bar trước với điểm bắt đầu bar sau. |
| **Thứ tự** | Plan → Volume → Mix → Price → Unit cost → Fixed cost → Actual, cố định cho so sánh kỳ. |
| **Precision** | Chart hiển thị 1 chữ số thập phân triệu; tính bằng VND gốc trước làm tròn. |
| **Nguồn** | Ghi plan version, actual snapshot, metric definition, kỳ và phạm vi SKU. |
| **Bất định** | Nếu số thực tế chưa chốt, đánh dấu **PROVISIONAL**, không trộn vào chart FINAL không cảnh báo. |

**Đừng cắt trục tung tùy tiện** làm biến động vài triệu trông như lợi nhuận giảm một nửa. Nếu buộc phải zoom cho chart nhỏ, gắn nhãn trục và cột tổng rõ, hiển thị giá trị tuyệt đối và lý do sử dụng thang đo ấy.

## 9. Đọc waterfall thành câu chuyện kinh doanh, không chỉ bảng số

Một cách diễn giải có thể trình bày cho quản lý:

> “Profit tháng 10/2026 thấp hơn kế hoạch **4 triệu VND**, từ **60** xuống **56 triệu**, mặc dù doanh thu tăng **25,5 triệu**. Tổng lượng tăng 5% đem lại **+5 triệu** ở plan margin; cơ cấu Premium tăng từ 20% lên 28,57% đóng góp thêm **+9 triệu**. Tuy nhiên net price giảm bình quân sau quy mô SKU thực tế làm mất **4,5 triệu**, biến phí/đơn vị tăng làm mất **7,5 triệu**, và định phí cao hơn plan làm mất **6 triệu**. **Ba nhóm bất lợi cộng 18 triệu**, lớn hơn **hai nhóm thuận lợi 14 triệu**, tạo chênh lợi nhuận **−4 triệu**. Đề xuất kiểm chi tiết biến phí của Premium B và khoản tăng định phí trước khi quyết định thay đổi chính sách giá hoặc ngân sách.”

Thông điệp được hỗ trợ trực tiếp:

- **Không phải giảm tổng volume:** volume thực tế cao hơn plan, đóng góp **+5 triệu** theo quy ước.
- **Không phải mix chuyển sang sản phẩm margin thấp:** mix Premium theo unit tăng và có tác động **+9 triệu** theo plan margin.
- **Có bất lợi từ giá bán net, biến phí/đơn vị và định phí:** lần lượt **−4,5; −7,5; −6 triệu**.
- **Chưa biết nguyên nhân gốc:** unit cost B tăng có thể do nhà cung cấp, hiệu suất sử dụng vật tư, cơ cấu option trong SKU, chi phí giao hàng hoặc phân bổ sai; bridge chưa phân biệt được.

**Đừng viết “chi phí tăng gây ra toàn bộ giảm profit”** khi mix và volume thuận lợi đã bù phần nào. Các driver **định lượng đóng góp kế toán theo mô hình**, chưa phải tác động nhân quả được nhận dạng từ một thử nghiệm hay nghiên cứu có đối chứng.

## 10. Thứ tự phân rã, tương tác và những cách tính khác

### 10.1. Cầu nối là một quy tắc gán chênh lệch, không phải sự thật nhân quả duy nhất

Trong trường hợp một SKU:

\[
\Delta(QP)=Q_1P_1-Q_0P_0.
\]

Có ít nhất hai cách tách đúng:

\[
\Delta(QP)
=(Q_1-Q_0)P_0+Q_1(P_1-P_0),
\]

hoặc:

\[
\Delta(QP)
=(Q_1-Q_0)P_1+Q_0(P_1-P_0).
\]

Cả hai **đều cộng đúng**, nhưng một cách đặt phần tương tác `\Delta Q\Delta P` vào **price**, cách kia đặt nó vào **volume**. Trong bài, quy ước đã khóa **price và unit cost tại actual units**, còn volume và mix ở **plan margin**. Vì thế bridge **không có residual**, nhưng thay đổi thứ tự có thể làm số từng driver khác nhau.

**Báo cáo tốt phải lưu:** `decomposition_method="PLAN_MIX_MARGIN_THEN_ACTUAL_Q_PRICE_COST_V1"` hoặc một tên version cụ thể tương đương, không chỉ lưu nhãn chart. Đừng đối chiếu “price impact” giữa hai dashboard dùng công thức khác nhau mà coi là cùng chỉ số.

### 10.2. Ví dụ sai khi dùng plan quantity cho cả price và cost

Trong bộ số chính, nếu vô tình tính các yếu tố giá và cost trên **plan units**, kết quả sẽ thành:

```text
Price effect on PLAN quantity:
  A: 800×(190.000−200.000) = −8.000.000.
  B: 200×(410.000−400.000) = +2.000.000.
  Total price = −6.000.000 VND.

Unit cost effect on PLAN quantity:
  A: −800×(124.000−120.000) = −3.200.000.
  B: −200×(235.000−220.000) = −3.000.000.
  Total unit cost = −6.200.000 VND.
```

Giữ pure volume `+5 triệu`, mix `+9 triệu`, fixed `−6 triệu` từ phương pháp bài:

\[
60+5+9-6-6,2-6=\boxed{55,8\ \mathrm{triệu\ VND}},
\]

**không bằng thực tế 56 triệu** — thiếu **+0,2 triệu** tương tác do thay quantity và giá/cost đồng thời. Nếu đã cam kết dùng plan quantity cho price và cost, phải định nghĩa **interaction effect** rõ:

\[
\sum_i\Delta Q_i\Delta P_i
-\sum_i\Delta Q_i\Delta C_i.
\]

Ở ví dụ:

```text
Price interaction:
  A: (−50)×(−10.000)= +500.000.
  B: (+100)×(+10.000)= +1.000.000.
  Total price interaction = +1.500.000.

Unit cost interaction, dấu đối với profit:
  A: −(−50)×(+4.000)= +200.000.
  B: −(+100)×(+15.000)= −1.500.000.
  Total unit cost interaction = −1.300.000.

Net interaction = +1.500.000−1.300.000
                = +200.000 VND.

55.800.000 + 200.000 = 56.000.000.
```

**Bài học:** không gán `+0,2 triệu` thành “điều chỉnh khác” nếu nó có thể xác định đúng là **cross term của quantity và giá/cost**. Có thể chọn một cách phân rã khác, nhưng **phải nhất quán, version hóa và đối soát được**.

### 10.3. Chênh lệch quantity tổng hợp có thể tách theo nhiều thứ tự

Với đơn vị đồng nhất và plan margin:

```text
Raw quantity effect at plan margins:
  Σ(Q1_i−Q0_i)m0_i = +14 triệu.

Our method:
  Total volume at plan weighted average = +5 triệu.
  Mix at actual total units             = +9 triệu.
```

Một phương pháp khác có thể giữ **actual mix** khi tính volume và dùng total volume plan khi tính mix; kết quả phân bổ từng driver khác. Nếu doanh nghiệp yêu cầu so sánh đa kỳ, phải **chọn một phương pháp và giữ cố định**; không thay thứ tự chỉ vì kỳ này sẽ làm thanh “mix” trông đẹp hơn.

### 10.4. Cẩn trọng với phần trăm và mức tiền

`\Delta\Pi=-4` triệu tương đương:

\[
\frac{-4}{60}\times100\%\approx-6,67\%.
\]

Đây là **% so với profit kế hoạch**; **không** phải thay đổi profit margin theo điểm phần trăm. Profit margin giảm từ `25,00\%` xuống `21,09\%`, tức khoảng **−3,91 điểm phần trăm**. Chênh **−4 triệu VND**, **−6,67%** và **−3,91 pp** là **ba thước đo khác nhau**.

## 11. Tiền đề dữ liệu: waterfall đúng phép tính vẫn có thể sai dữ liệu

### 11.1. Source of truth và grain theo product-period

Nên có một bảng **plan** và một bảng **actual** cùng grain:

| Trường | Mô tả |
|:--|:--|
| `period_id` | Kỳ 2026-10 hoặc một ID đã chuẩn hóa timezone và lịch tài chính. |
| `scenario` | `PLAN` hay `ACTUAL`; không trộn ngân sách ban đầu với forecast mới nhất. |
| `scenario_version` | `PLAN-2026-10-V1` / `ACT-2026-10-CLOSED-V1`. |
| `product_id` | ID ổn định xuyên hai scenario, không join bằng tên hiển thị. |
| `currency` | `VND` cho bài; thực tế phải có FX policy nếu có nhiều tiền tệ. |
| `net_units` | Quantity hợp lệ, sau chính sách returns/cancellations/allowances. |
| `net_revenue_vnd` | Net recognized product revenue trong kỳ và phạm vi. |
| `variable_cost_vnd` | Chi phí biến đổi thuộc đúng net units và chính sách công ty. |
| `unit_net_price_vnd` | `net_revenue / net_units` nếu denominator hợp lệ và cùng grain. |
| `unit_variable_cost_vnd` | `variable_cost / net_units` nếu denominator hợp lệ. |
| `fixed_cost_vnd` | Nên lưu ở bảng cấp **period/scenario**, không copy rồi SUM trên mỗi SKU. |
| `closed_as_of` | Snapshot và watermark của sales, returns, cost accruals. |
| `metric_version` | Cách định nghĩa units, giá net, cost và phân rã. |

**Sai phổ biến:** sau khi join fixed cost chung **40 triệu** vào hai dòng SKU, analyst làm `SUM(fixed_cost)` và báo **80 triệu**. **Định phí kỳ** không phải một thuộc tính cộng lại trên từng dòng sản phẩm trừ khi đã có **phân bổ có tổng bảo toàn** và lưu policy.

### 11.2. Trả hàng, hủy và giảm giá

Nếu `Q` là net units, phải thống nhất cách diễn giải:

- Đơn hàng hủy trước fulfill có thể **không có recognized revenue**, nhưng có booked sales adjustment.
- Hàng trả sau fulfill có thể giảm recognized revenue vào kỳ nhận trả, hoặc vào kỳ gốc tùy metric contract và restatement policy.
- Refund tiền mặt không nhất thiết đúng kỳ với revenue reversal.
- Voucher giảm giá được đưa vào **net selling price** hoặc một driver discount riêng, không vừa trừ net price vừa trừ “discount variance” lần nữa.
- Unit cost của hàng trả có thể có **write-off, reverse COGS, reverse fulfillment cost**; không được áp cùng một `C_i` cho mọi luồng nếu số liệu thực có chi phí riêng.

Trong bài này, số lượng, net price và variable cost **đã được đối soát theo cùng policy**, vì vậy có thể phân rã tuyến tính. Nếu dữ liệu nguồn chưa thống nhất, **đừng vẽ waterfall FINAL** cho đến khi reconciled.

### 11.3. Mã sản phẩm mới, discontinued SKU và mapping

Giả sử actual có sản phẩm C mà plan không có. **Không được đặt giá plan C = 0 và unit cost plan C = 0** chỉ để ép công thức, vì sẽ tạo price/mix effect giả. Có ít nhất ba phương án cần chốt:

1. **Tách “New products / Discontinued products”** thành driver riêng dựa trên contribution của những SKU không có cặp tương ứng; volume/mix/price/cost chỉ tính nhóm SKU chung.
2. **Map vào product family tương đương**, khi có tiêu chuẩn unit và baseline margin hợp lý đã duyệt.
3. Xây **like-for-like (LFL)** bridge cho tập chung và một **scope bridge** cho phần ngoài tập.

Mỗi lựa chọn phải tạo **đường đi rõ từ plan tới actual**, và có risk of reclassification. Không bỏ SKU mới khỏi actual profit khi tính end total chỉ vì không match plan.

### 11.4. Chi phí cố định và phân bổ

Ví dụ thực tế một khoản logistics chuyển từ “biến phí theo đơn” sang “fixed warehouse overhead” trong thực tế. Nếu plan phân loại như variable mà actual phân loại như fixed, waterfall sẽ báo “unit cost tốt lên, fixed cost xấu đi” dù **bản chất kinh tế không đổi**. Trước khi diễn giải driver:

- Kiểm **cost taxonomy** cùng version.
- Xác nhận chính sách allocation của rent, shared staff, cloud, fulfillment overhead.
- Cô lập **reclassification** thành bridge điều chỉnh nếu cần.
- Phân biệt **truly fixed**, **step-fixed** và **variable-like** theo phạm vi hoạt động.
- Nếu có một khoản bất thường như kiện tụng, chi phí tái cấu trúc, cần driver **one-off/other approved** thay vì ép vào unit cost.

Từ “fixed” là giả định liên quan **phạm vi sản lượng và kỳ phân tích**, không có nghĩa mọi định phí sẽ bất biến ở mọi quy mô hoặc dài hạn.

### 11.5. Quy trình chốt dữ liệu

```text
1. Khóa plan version TRƯỚC kỳ; lưu người phê duyệt.
2. Khóa scope sản phẩm, kênh, vùng và đơn vị unit.
3. Đối soát recognized sales / discount / returns / refunds.
4. Đối soát variable cost và cost allocations cùng grain.
5. Đối soát fixed cost với ledger được duyệt.
6. Kiểm snapshot as_of và late accrual/returns watermark.
7. Chuẩn hóa currency/FX và metric policy giữa plan và actual.
8. So gross revenue, variable cost, contribution, fixed, profit.
9. Tính năm drivers theo method version; residual phải 0.
10. Lưu control totals, chart data và decision log.
```

## 12. Python/pandas: tái tính driver và dựng waterfall

Đoạn dưới **tự chứa bộ số đã công bố** và dùng `pandas` cùng `matplotlib` để tính/vẽ. Nó sử dụng **số VND nguyên** cho input và chỉ chia khi tính tỷ trọng. Kết quả chuyển sang triệu VND **khi trình bày**, không làm tròn ở giữa. **Đây là mã để người học tự chạy, không được thực thi trong lúc biên soạn bài.**

### 12.1. Tạo plan/actual và kiểm source totals

```python
import math
import pandas as pd

PLAN_VERSION = "PLAN-2026-10-V1"
ACTUAL_VERSION = "ACT-2026-10-CLOSED-V1"
PERIOD = "2026-10"
MILLION = 1_000_000

plan = pd.DataFrame([
    ("A", 800, 200_000, 120_000),
    ("B", 200, 400_000, 220_000),
], columns=["sku", "units", "net_unit_price", "var_unit_cost"])
actual = pd.DataFrame([
    ("A", 750, 190_000, 124_000),
    ("B", 300, 410_000, 235_000),
], columns=["sku", "units", "net_unit_price", "var_unit_cost"])

fixed_plan = 40_000_000
fixed_actual = 46_000_000

for df in (plan, actual):
    assert df["sku"].is_unique
    assert df["units"].gt(0).all()
    assert df["net_unit_price"].ge(0).all()
    assert df["var_unit_cost"].ge(0).all()
    df["unit_contribution"] = (
        df["net_unit_price"] - df["var_unit_cost"]
    )
    df["revenue_vnd"] = (
        df["units"] * df["net_unit_price"]
    )
    df["variable_vnd"] = (
        df["units"] * df["var_unit_cost"]
    )
    df["contribution_vnd"] = (
        df["units"] * df["unit_contribution"]
    )

p = plan.set_index("sku").sort_index()
a = actual.set_index("sku").sort_index()
assert p.index.equals(a.index)  # Bắt buộc xử lý SKU mới riêng.
assert set(p.index) == {"A", "B"}

def sum_col(df, column):
    return int(df[column].sum())

plan_qty = sum_col(p, "units")
actual_qty = sum_col(a, "units")
plan_revenue = sum_col(p, "revenue_vnd")
actual_revenue = sum_col(a, "revenue_vnd")
plan_variable = sum_col(p, "variable_vnd")
actual_variable = sum_col(a, "variable_vnd")
plan_contribution = sum_col(p, "contribution_vnd")
actual_contribution = sum_col(a, "contribution_vnd")
plan_profit = plan_contribution - fixed_plan
actual_profit = actual_contribution - fixed_actual

assert (plan_qty, actual_qty) == (1_000, 1_050)
assert (plan_revenue, actual_revenue) == (
    240_000_000, 265_500_000
)
assert (plan_variable, actual_variable) == (
    140_000_000, 163_500_000
)
assert (plan_contribution, actual_contribution) == (
    100_000_000, 102_000_000
)
assert (plan_profit, actual_profit) == (
    60_000_000, 56_000_000
)
assert plan_revenue-plan_variable-fixed_plan == plan_profit
assert actual_revenue-actual_variable-fixed_actual == actual_profit
print("Profit plan/actual (tr VND):",
      plan_profit/MILLION, actual_profit/MILLION)
```

### 12.2. Tính volume, mix, price, variable cost và fixed cost

```python
# Sử dụng index SKU đã xác nhận align 1:1.
plan_margin = p["unit_contribution"]
plan_average_margin = plan_contribution / plan_qty
plan_mix = p["units"] / plan_qty

# Giữ plan mix và plan margin ở tổng actual units.
volume_effect = (
    (actual_qty - plan_qty) * plan_average_margin
)
expected_units_at_plan_mix = actual_qty * plan_mix
mix_effect = float((
    (a["units"] - expected_units_at_plan_mix)
    * plan_margin
).sum())

# Price/cost luôn tính tại actual units theo convention.
price_effect = int((
    a["units"] * (
        a["net_unit_price"] - p["net_unit_price"]
    )
).sum())
unit_cost_effect = -int((
    a["units"] * (
        a["var_unit_cost"] - p["var_unit_cost"]
    )
).sum())
fixed_effect = -(fixed_actual - fixed_plan)

drivers = [
    ("Sản lượng", volume_effect),
    ("Cơ cấu", mix_effect),
    ("Giá thuần", price_effect),
    ("Biến phí/đv", unit_cost_effect),
    ("Định phí", fixed_effect),
]
expected_vnd = [5_000_000, 9_000_000, -4_500_000,
                -7_500_000, -6_000_000]
assert all(math.isclose(x, e, abs_tol=1e-6)
           for (_, x), e in zip(drivers, expected_vnd))
assert math.isclose(
    plan_profit + sum(v for _, v in drivers),
    actual_profit,
    abs_tol=1e-6
)

# Bảng kết quả có cumulative profit đúng mốc.
running = float(plan_profit)
bridge_rows = [{
    "step": "Kế hoạch",
    "delta_vnd": None,
    "profit_after_vnd": running,
}]
for name, effect in drivers:
    running += effect
    bridge_rows.append({
        "step": name,
        "delta_vnd": effect,
        "profit_after_vnd": running,
    })
bridge_rows.append({
    "step": "Thực tế",
    "delta_vnd": None,
    "profit_after_vnd": float(actual_profit),
})
bridge = pd.DataFrame(bridge_rows)
assert [
    round(x / MILLION, 6)
    for x in bridge["profit_after_vnd"]
] == [60, 65, 74, 69.5, 62, 56, 56]
print(bridge.to_string(index=False))
```

### 12.3. Kiểm doanh thu và biến phí riêng

```python
# Cross-check: revenue = volume + mix + price.
plan_avg_price = plan_revenue / plan_qty
rev_volume = (actual_qty - plan_qty) * plan_avg_price
rev_mix = float((
    (a["units"] - expected_units_at_plan_mix)
    * p["net_unit_price"]
).sum())
rev_price = price_effect
assert math.isclose(rev_volume, 12_000_000, abs_tol=1e-6)
assert math.isclose(rev_mix, 18_000_000, abs_tol=1e-6)
assert rev_price == -4_500_000
assert math.isclose(
    rev_volume + rev_mix + rev_price,
    actual_revenue - plan_revenue,
    abs_tol=1e-6
)

# Cross-check: variable cost tăng = volume + mix + unit cost.
plan_avg_cost = plan_variable / plan_qty
cost_volume = (actual_qty - plan_qty) * plan_avg_cost
cost_mix = float((
    (a["units"] - expected_units_at_plan_mix)
    * p["var_unit_cost"]
).sum())
cost_unit_change = -unit_cost_effect
assert math.isclose(cost_volume, 7_000_000, abs_tol=1e-6)
assert math.isclose(cost_mix, 9_000_000, abs_tol=1e-6)
assert cost_unit_change == 7_500_000
assert math.isclose(
    cost_volume + cost_mix + cost_unit_change,
    actual_variable - plan_variable,
    abs_tol=1e-6
)

assert math.isclose(
    volume_effect, rev_volume - cost_volume, abs_tol=1e-6
)
assert math.isclose(
    mix_effect, rev_mix - cost_mix, abs_tol=1e-6
)
assert actual_profit-plan_profit == (
    (actual_revenue-plan_revenue)
    - (actual_variable-plan_variable)
    - (fixed_actual-fixed_plan)
)
print("Revenue variance (tr VND):",
      (actual_revenue-plan_revenue)/MILLION)
print("Variable cost variance (tr VND):",
      (actual_variable-plan_variable)/MILLION)
print("Profit variance (tr VND):",
      (actual_profit-plan_profit)/MILLION)
```

### 12.4. Vẽ waterfall thật bằng Matplotlib

Code dưới tạo chart trong lúc **người học tự thực thi**. Các thanh Plan/Actual neo về 0; thanh driver **nổi giữa mức trước và sau**; đường nối dùng số không làm tròn giữa kỳ.

```python
import matplotlib.pyplot as plt

labels = [
    "Kế hoạch", "Sản lượng", "Cơ cấu", "Giá thuần",
    "Biến phí/đv", "Định phí", "Thực tế",
]
effects_m = [v / MILLION for _, v in drivers]
plan_m = plan_profit / MILLION
actual_m = actual_profit / MILLION
width = 0.65

fig, ax = plt.subplots(figsize=(12, 6))
# Cột đầu có đáy 0.
ax.bar(0, plan_m, width=width, bottom=0,
       color="steelblue")
ax.text(0, plan_m + 0.7, f"{plan_m:.1f}",
        ha="center", va="bottom")

running_m = plan_m
for i, value in enumerate(effects_m, start=1):
    next_m = running_m + value
    lower = min(running_m, next_m)

    # Đường nối từ mức đang đứng sang driver kế tiếp.
    ax.plot(
        [i-1 + width/2, i - width/2],
        [running_m, running_m],
        color="gray", linewidth=1
    )
    ax.bar(
        i, abs(value), width=width, bottom=lower,
        color=("seagreen" if value >= 0 else "indianred"),
    )
    ax.text(
        i, max(running_m, next_m) + 0.7,
        f"{value:+.1f}", ha="center", va="bottom"
    )
    running_m = next_m

ax.plot(
    [5 + width/2, 6 - width/2],
    [running_m, running_m],
    color="gray", linewidth=1
)
ax.bar(6, actual_m, width=width, bottom=0,
       color="steelblue")
ax.text(6, actual_m + .7, f"{actual_m:.1f}",
        ha="center", va="bottom")

assert math.isclose(running_m, actual_m, abs_tol=1e-8)
ax.set_xticks(range(len(labels)), labels, rotation=12)
ax.set_ylabel("Lợi nhuận (triệu VND)")
ax.set_title(
    "Profit bridge tháng 10/2026: Kế hoạch → Thực tế"
)
ax.set_ylim(0, 82)
ax.grid(axis="y", alpha=.15)
fig.tight_layout()
plt.show()
```

**Khi làm dashboard sản xuất:** không bắt buộc chọn màu này; nhưng cần hỗ trợ đọc bằng dấu `+/−`, nhãn, thứ tự, phiên bản nguồn và tính toán cross-check. Nếu có actual chưa chốt, ghi chú PROVISIONAL cùng `as_of` rõ ràng.

### 12.5. Những kiểm tra không thể bỏ

```text
assert Plan_Q = sum(plan SKU units)
assert Actual_Q = sum(actual SKU units)
assert Plan_Revenue = Σq0_i×p0_i
assert Actual_Revenue = Σq1_i×p1_i
assert Plan_Cost = Σq0_i×c0_i
assert Actual_Cost = Σq1_i×c1_i
assert ΔProfit = ΔRevenue−ΔVariableCost−ΔFixedCost
assert ΔProfit = Σwaterfall_drivers
assert end_waterfall_profit = actual_profit
assert no_duplicate_product_key
assert no_missing_plan_or_actual_SKU (nếu policy LFL)
assert fixed_cost_not_double_counted_by_SKU
assert units/currency/discount/return_policy consistent
```

Các `assert` trong đoạn mã học tập xác minh **bộ dữ liệu giả định**, không chứng minh dữ liệu thực đã được thu đầy đủ hoặc phản ánh đúng kế toán. Khi dùng dữ liệu thật cần thêm kiểm tra nguồn, màn hình diagnostics và người sở hữu policy.

## 13. R cơ bản: tính cùng profit bridge và vẽ thanh nổi

Đoạn dưới sử dụng **base R**, không phụ thuộc package ngoài. Mọi phép tính bằng VND, đổi sang **triệu VND** ở bảng và biểu đồ cuối. Đây là mã tham khảo để người học tự chạy; **không chạy trong quá trình tạo Markdown**.

```r
plan <- data.frame(
  sku=c("A","B"),
  qty=c(800,200),
  p=c(200000,400000),
  c=c(120000,220000),
  stringsAsFactors=FALSE
)
actual <- data.frame(
  sku=c("A","B"),
  qty=c(750,300),
  p=c(190000,410000),
  c=c(124000,235000),
  stringsAsFactors=FALSE
)
F0 <- 40000000
F1 <- 46000000

stopifnot(
  !anyDuplicated(plan$sku),
  !anyDuplicated(actual$sku),
  setequal(plan$sku,actual$sku)
)
# Không dựa vào thứ tự dòng hai bảng để trừ theo SKU.
actual <- actual[match(plan$sku,actual$sku),]
stopifnot(identical(plan$sku,actual$sku))
stopifnot(
  all(plan$qty>0),all(actual$qty>0),
  all(plan$p>=0),all(actual$p>=0),
  all(plan$c>=0),all(actual$c>=0)
)

m0 <- plan$p-plan$c
m1 <- actual$p-actual$c
Q0 <- sum(plan$qty)
Q1 <- sum(actual$qty)
rev0 <- sum(plan$qty*plan$p)
rev1 <- sum(actual$qty*actual$p)
cost0 <- sum(plan$qty*plan$c)
cost1 <- sum(actual$qty*actual$c)
CM0 <- sum(plan$qty*m0)
CM1 <- sum(actual$qty*m1)
profit0 <- CM0-F0
profit1 <- CM1-F1

stopifnot(
  Q0==1000,Q1==1050,
  rev0==240000000,rev1==265500000,
  cost0==140000000,cost1==163500000,
  CM0==100000000,CM1==102000000,
  profit0==60000000,profit1==56000000
)

# 1. Volume ở plan mix + plan unit contribution.
s0 <- plan$qty/Q0
expected_units <- Q1*s0
avg_margin_plan <- CM0/Q0
volume <- (Q1-Q0)*avg_margin_plan

# 2. Mix ở actual total volume + plan contribution.
mix <- sum((actual$qty-expected_units)*m0)

# 3. Price + variable cost ở actual units.
price <- sum(actual$qty*(actual$p-plan$p))
unit_cost <- -sum(actual$qty*(actual$c-plan$c))
fixed <- -(F1-F0)

effects <- c(
  "Sản lượng"=volume,
  "Cơ cấu"=mix,
  "Giá thuần"=price,
  "Biến phí/đv"=unit_cost,
  "Định phí"=fixed
)
expected <- c(5000000,9000000,-4500000,
              -7500000,-6000000)
stopifnot(
  all(abs(as.numeric(effects)-expected)<1e-6),
  abs(profit0+sum(effects)-profit1)<1e-6
)

# Kiểm chéo revenue vs variable cost:
rev_volume <- (Q1-Q0)*rev0/Q0
rev_mix <- sum((actual$qty-expected_units)*plan$p)
rev_price <- price
var_volume <- (Q1-Q0)*cost0/Q0
var_mix <- sum((actual$qty-expected_units)*plan$c)
var_unit_change <- -unit_cost
stopifnot(
  all(abs(c(rev_volume,rev_mix,rev_price)-
          c(12000000,18000000,-4500000))<1e-6),
  all(abs(c(var_volume,var_mix,var_unit_change)-
          c(7000000,9000000,7500000))<1e-6),
  abs(rev_volume+rev_mix+rev_price-(rev1-rev0))<1e-6,
  abs(var_volume+var_mix+var_unit_change-
      (cost1-cost0))<1e-6
)

levels <- c(profit0,profit0+cumsum(effects),profit1)
stopifnot(
  all(abs(as.numeric(levels)/1e6-
          c(60,65,74,69.5,62,56,56))<1e-8)
)
bridge <- data.frame(
  step=c("Kế hoạch",names(effects),"Thực tế"),
  delta_million=c(NA,unname(effects)/1e6,NA),
  cumulative_million=unname(levels)/1e6,
  row.names=NULL
)
print(bridge)

# 4. Waterfall bằng rect() base R: total cột từ 0,
# driver cột nổi giữa mức lũy kế trước/sau.
labels <- bridge$step
plot(NA,xlim=c(.5,7.5),ylim=c(0,82),
     xaxt="n",xlab="",ylab="Lợi nhuận (triệu VND)",
     main="Profit bridge tháng 10/2026: Kế hoạch → Thực tế")
axis(1,at=1:7,labels=labels,las=2,cex.axis=.75)
rect(.7,0,1.3,profit0/1e6,col="steelblue",border=NA)
text(1,profit0/1e6+1,labels="60,0")

running <- profit0/1e6
for (i in seq_along(effects)) {
  d <- unname(effects[i])/1e6
  finish <- running+d
  x <- i+1
  # Connector: previous total level tới next bar.
  segments(x-1+.3,running,x-.3,running,col="gray40")
  rect(x-.3,min(running,finish),
       x+.3,max(running,finish),
       col=if(d>=0) "seagreen" else "indianred",
       border=NA)
  text(x,max(running,finish)+1,
       labels=sprintf("%+.1f",d))
  running <- finish
}
stopifnot(abs(running-profit1/1e6)<1e-8)
segments(6+.3,running,7-.3,running,col="gray40")
rect(6.7,0,7.3,profit1/1e6,col="steelblue",border=NA)
text(7,profit1/1e6+1,labels="56,0")
```

### 13.1. Cách hiểu đầu ra R

Các thanh driver có mức tác động:

```text
Volume   +5,0 triệu
Mix      +9,0 triệu
Price    −4,5 triệu
UnitCost −7,5 triệu
Fixed    −6,0 triệu

SUM      −4,0 triệu
Plan60,0 + SUM = Actual56,0.
```

Hàm `rect` giúp minh họa **bar nổi**; đây chưa phải biểu đồ production có tooltip, drill-down, phụ đề nguồn, legend/tương phản đã kiểm accessibility hoặc kiểm trạng thái FINAL.

**Đơn vị:** đầu vào `p, c, F` là VND; mã chia `1e6` ở bảng/đồ thị. Không được đổi giá thành “nghìn VND” rồi quên hệ số 1.000 khi tính ảnh hưởng trên lượng.

## 14. SQL/PostgreSQL: lấy plan–actual theo SKU và đối soát không nhân dòng

Ví dụ SQL **tự chứa** bằng `VALUES`, mỗi `scenario × sku` đúng một hàng. Trong kho dữ liệu thật, cần tạo bảng aggregate theo đúng grain **scenario_version × period × product_id**, khóa uniqueness và đối soát nguồn trước khi dùng.

### 14.1. Query tách profit và năm variance driver

```sql
-- PostgreSQL. Dữ liệu giả định, VND nguyên, không tính VAT.
-- Kỳ 2026-10, plan/actual đã cùng metric version và scope.
WITH plan_sku(sku,q0,p0,c0) AS (
    VALUES
    ('A',800::numeric,200000::numeric,120000::numeric),
    ('B',200::numeric,400000::numeric,220000::numeric)
),
actual_sku(sku,q1,p1,c1) AS (
    VALUES
    ('A',750::numeric,190000::numeric,124000::numeric),
    ('B',300::numeric,410000::numeric,235000::numeric)
),
fixed_cost(f0,f1) AS (
    VALUES (40000000::numeric,46000000::numeric)
),
aligned AS (
    SELECT
        p.sku,p.q0,p.p0,p.c0,
        a.q1,a.p1,a.c1
    FROM plan_sku p
    JOIN actual_sku a ON a.sku=p.sku
    -- Với production, xác nhận không có SKU không match
    -- trước khi dùng INNER JOIN (kiểm riêng phía dưới).
),
totals AS (
    SELECT
        SUM(q0) AS total_q0,
        SUM(q1) AS total_q1,
        SUM(q0*p0) AS revenue0,
        SUM(q1*p1) AS revenue1,
        SUM(q0*c0) AS variable0,
        SUM(q1*c1) AS variable1,
        SUM(q0*(p0-c0)) AS cm0,
        SUM(q1*(p1-c1)) AS cm1
    FROM aligned
),
driver_sums AS (
    SELECT
        (t.total_q1-t.total_q0)
            * t.cm0 / NULLIF(t.total_q0,0) AS volume_vnd,
        SUM(
            (x.q1-t.total_q1*x.q0/NULLIF(t.total_q0,0))
            * (x.p0-x.c0)
        ) AS mix_vnd,
        SUM(x.q1*(x.p1-x.p0)) AS price_vnd,
        -SUM(x.q1*(x.c1-x.c0)) AS unit_cost_vnd
    FROM aligned x
    CROSS JOIN totals t
    GROUP BY t.total_q0,t.total_q1,t.cm0
),
bridge AS (
    SELECT
        t.cm0-f.f0 AS plan_profit_vnd,
        t.cm1-f.f1 AS actual_profit_vnd,
        d.volume_vnd,
        d.mix_vnd,
        d.price_vnd,
        d.unit_cost_vnd,
        -(f.f1-f.f0) AS fixed_vnd,
        t.revenue0,t.revenue1,
        t.variable0,t.variable1,
        t.cm0,t.cm1
    FROM totals t
    CROSS JOIN driver_sums d
    CROSS JOIN fixed_cost f
)
SELECT
    plan_profit_vnd,
    volume_vnd,
    mix_vnd,
    price_vnd,
    unit_cost_vnd,
    fixed_vnd,
    actual_profit_vnd,
    (
        volume_vnd+mix_vnd+price_vnd
        +unit_cost_vnd+fixed_vnd
    ) AS summed_variance_vnd,
    (
        actual_profit_vnd-plan_profit_vnd
    ) AS actual_variance_vnd,
    (
        actual_profit_vnd-plan_profit_vnd
        -volume_vnd-mix_vnd-price_vnd
        -unit_cost_vnd-fixed_vnd
    ) AS residual_vnd,
    revenue0,revenue1,variable0,variable1,cm0,cm1
FROM bridge;
```

**Kỳ vọng:**

```text
plan_profit_vnd     = 60.000.000
volume_vnd          = +5.000.000
mix_vnd             = +9.000.000
price_vnd           = −4.500.000
unit_cost_vnd       = −7.500.000
fixed_vnd           = −6.000.000
actual_profit_vnd   = 56.000.000
summed_variance_vnd = −4.000.000
actual_variance_vnd = −4.000.000
residual_vnd        = 0
revenue0/revenue1   = 240.000.000 / 265.500.000
variable0/variable1 = 140.000.000 / 163.500.000
cm0/cm1             = 100.000.000 / 102.000.000
```

### 14.2. Cảnh báo khi `JOIN` bỏ qua sản phẩm mới

Nếu `actual_sku` có C mà `plan_sku` không có, `INNER JOIN` **loại C**, làm cả “profit actual” trong query bị thiếu. Khi vận hành, chạy **kiểm unmapped SKU** riêng trước:

```sql
-- Pseudocode trên hai CTE/bảng plan_sku và actual_sku
-- trong cùng scope. Chạy riêng với bảng/CTE tương ứng.
SELECT
    COALESCE(p.sku,a.sku) AS sku,
    CASE
        WHEN p.sku IS NULL THEN 'NEW_ACTUAL_SKU'
        WHEN a.sku IS NULL THEN 'DISCONTINUED_PLAN_SKU'
        ELSE 'MATCHED'
    END AS mapping_status
FROM plan_sku p
FULL OUTER JOIN actual_sku a ON a.sku=p.sku
WHERE p.sku IS NULL OR a.sku IS NULL;
```

Với bộ bài, truy vấn QA này phải trả **0 dòng**. Với source thật, nếu có SKU lệch phải xử lý **scope/new/discontinued bridge** rõ ràng trước khi kết luận; **không** tự điền các giá plan của SKU mới bằng 0 để giữ residual bằng 0 một cách sai nghĩa.

### 14.3. Không join raw orders với cost ledger trực tiếp khi tính unit price/cost

Một SKU có 100 order lines, 30 giao dịch refund và 10 dòng cost adjustments. Nếu join thẳng theo `sku` có thể tạo:

```text
100 × 30 × 10 = 30.000 dòng join
```

và nhân tiền lên hàng trăm lần. Đúng hơn:

1. Chuẩn hóa orders/returns theo **`product_id × period`** để có net units/net revenue.
2. Chuẩn hóa variable cost theo **`product_id × period`** bằng policy có công thức phân bổ rõ.
3. Đối chiếu fixed cost theo **`period`** riêng.
4. Join các bảng đã tổng hợp với `validate one_to_one`, kiểm uniqueness và coverage.
5. Lưu chi tiết event gốc làm **drill-down/audit**, không làm row-level direct multiplication.

### 14.4. Kiểm reclassification và số âm

Đôi khi actual có:

- Giá trả hàng lớn hơn giá bán, thành net revenue âm ở một SKU/tháng;
- Variable cost âm do credit/recovery;
- Quantity net bằng 0 nhưng có revenue/cost adjustments;
- SKU thay gói hoặc bundle split, tạo đơn vị không so sánh được.

Khi `Q=0` mà revenue/cost vẫn khác 0, **không chia để tạo unit price hoặc unit cost**. Cần chuyển phần đó thành **adjustment/exception driver** với rule được duyệt. Một waterfall phân rã công thức `Q(P-C)` không áp dụng nguyên trạng cho các hàng không thể xác định unit economics.

## 15. Kiểm chất lượng, báo cáo độ chín và phân tích nguyên nhân cấp hai

### 15.1. Phân biệt chênh kế hoạch với dữ liệu chưa chốt

Nếu doanh số thực tế đã có nhưng giá vốn của Premium B chưa đến từ nhà cung cấp, variable cost `235.000/unit` có thể chỉ là **accrual ước lượng**. Khi đó:

```text
plan = LOCKED.
actual revenue = source finalized.
actual variable cost = estimate / pending supplier invoice.
waterfall status = PROVISIONAL, không phải FINAL.
```

Khi hóa đơn đến và làm unit cost B thay đổi, cần cập nhật `actual_version`, so sánh bản cũ/mới và có quy trình restatement. Không xóa số cũ khiến người xem không thể giải thích vì sao dashboard hôm qua khác hôm nay.

### 15.2. Quy tắc kiểm tối thiểu

| Kiểm tra | Tiêu chí | Hành động nếu không đạt |
|:--|:--|:--|
| **Plan frozen** | Đã có `PLAN-2026-10-V1` trước kỳ. | Gắn nhãn revised forecast riêng. |
| **SKU uniqueness** | Một dòng/SKU/scenario/period. | Sửa duplication hoặc aggregate đúng grain. |
| **Like-for-like scope** | Cùng SKU mapping hoặc bridge scope riêng. | Không dùng inner join loại dữ liệu. |
| **Net unit policy** | Returns/cancellations thống nhất quantity và revenue. | Đối soát reconciliation với orders/finance. |
| **Money policy** | Currency, FX, tax, discount đồng nhất. | Không cộng tiền khác đơn vị. |
| **Variable-cost attribution** | Cùng unit/cost taxonomy, không double count. | Kiểm purchase orders/COGS/allocations. |
| **Fixed cost** | Một số kỳ/scope hoặc allocation bảo toàn. | Loại join inflation và reclassification. |
| **Finalization** | Watermark và source close đạt. | Hiển thị PROVISIONAL. |
| **Revenue/cost check** | `\Pi=Revenue−VariableCost−FixedCost`. | DATA_ISSUE, điều tra nguồn. |
| **Bridge check** | `\Pi_0+\Sigma D=\Pi_1` trong tolerance. | Không publish waterfall sai. |
| **Presentation** | Đúng VND/tr VND, dấu, units và phiên bản. | Sửa chart labels/legend. |

Nếu dùng decimal đầy đủ, đặt tolerance cụ thể cho làm tròn (ví dụ **1 VND** hoặc policy từng currency). Không đặt tolerance tùy ý quá lớn đến mức chênh hàng triệu cũng bị coi đạt.

### 15.3. Drill-down đơn giản theo sản phẩm

Ở driver **unit cost −7,5 triệu**:

```text
Standard A:
  750 actual units × unit cost tăng 4.000 = −3.000.000.

Premium B:
  300 actual units × unit cost tăng 15.000 = −4.500.000.

Total unit cost impact = −7.500.000.
```

**Premium B chiếm 4,5/7,5=60% tác động tăng biến phí đơn vị**, dù số lượng B chỉ 300/1050=28,57% tổng số unit thực tế. Đây là một **gợi ý thứ tự điều tra**, không tự kết luận B có vấn đề vận hành.

Khi đi sâu hơn, analyst có thể tách mỗi `C_i`:

\[
C_i
=\mathrm{material}_i+\mathrm{labor}_i
+\mathrm{fulfillment}_i+\mathrm{other\ variable}_i.
\]

Mỗi thành phần cần cùng policy giữa plan và actual. Chỉ sau khi có dữ liệu thành phần mới xác định tác động về giá mua, hao hụt, phí vận chuyển, mix linh kiện hoặc kênh.

### 15.4. Price driver −4,5 triệu cũng có thể tách

`P_i` có thể là:

\[
\mathrm{NetPrice}_i
=\mathrm{ListPrice}_i
-\mathrm{DiscountPerUnit}_i
-\mathrm{NetReturnsAllowancePerUnit}_i.
\]

Nếu A thực tế thấp hơn plan `10.000/unit`, không mặc định đó là quyết định niêm yết. Có thể do:

- Chiến dịch giảm giá theo voucher;
- Tỷ trọng đơn hàng từ kênh wholesale cao;
- Phân bổ bundle đổi phương pháp;
- Đơn có điều chỉnh/return;
- Sai version FX, thuế hoặc nguồn.

**Tách cấp hai phải bảo toàn tổng −4,5 triệu**, không tự cộng thêm một driver “discount variance” vào chart gốc nếu discount đã nằm trong net price.

### 15.5. Đặt giả thuyết điều tra nhưng không hứa causal effect

| Giả thuyết cần xác minh | Bằng chứng/đầu việc | Điều chưa được phép kết luận |
|:--|:--|:--|
| **Giá bán net A giảm do khuyến mại** | Bảng price list, voucher applied, cohorts theo kênh. | “Bỏ khuyến mại sẽ chắc lấy lại 7,5 triệu” nếu cầu và mix thay đổi. |
| **Biến phí B tăng do nhà cung cấp** | PO, invoice, BOM, logistics và quality claims. | “Vendor tăng giá gây toàn bộ −4,5 triệu” khi chưa phân tách cost. |
| **Định phí tăng do vận hành** | Ledger fixed cost, approved headcount, one-off invoices. | “Cắt 6 triệu sẽ không ảnh hưởng tăng trưởng kỳ sau.” |
| **Premium mix thuận lợi** | SKU/channel mix, accepted orders và margin policy. | “Push Premium sẽ luôn tăng profit” khi marketing CAC và capacity thay đổi. |

Các waterfall driver là **phân rã kế toán có điều kiện**. Muốn biết thay giá, ngân sách, khuyến mại hoặc nhà cung cấp **gây** thay đổi profit bao nhiêu, cần mô hình nhu cầu, dự báo cân đối hoặc thử nghiệm/thiết kế nhân quả phù hợp, không chỉ giữ lượng thực tế bất biến một cách tự nhiên.

### 15.6. Scenario planning minh bạch, không ngụy tạo sự chắc chắn

Giữ **actual units/mix và mọi đầu vào khác** cố định chỉ để minh họa:

1. Nếu unit variable cost B giảm từ **235k xuống 225k**, profit tăng `300×10.000=3.000.000`, từ **56 lên 59 triệu VND**.
2. Nếu B trở lại cost plan **220k**, profit tăng `300×15.000=4.500.000`, từ **56 lên 60,5 triệu VND**.
3. Nếu A quay lại net price plan **200k** mà 750 units **không đổi**, profit tăng `750×10.000=7.500.000`, từ **56 lên 63,5 triệu VND**.
4. Nếu fixed cost giảm đúng 6 triệu mà hoạt động không thay đổi, profit từ **56 lên 62 triệu VND**.

**Các con số chỉ là kịch bản ceteris paribus**. Thực tế thay giá có thể thay quantity/mix; giảm fixed có thể giảm năng lực bán hoặc phục vụ; nhà cung cấp rẻ có thể tăng tỷ lệ lỗi. Khi đề xuất, cần nêu **điều kiện**, rủi ro, và cách đo sau hành động.

## 16. Bài tập tự kiểm tra: profit bridge của dịch vụ Basic và Plus

**Tình huống độc lập với hai SKU A/B ở ví dụ chính; không cộng dồn hai tình huống.** Một công ty bán hai gói dịch vụ theo một **đơn vị hợp đồng tháng đã hoàn thành**. Cả Basic và Plus được doanh nghiệp xác nhận có thể cộng **số hợp đồng-tháng** để tính mix hoạt động, và `Q` đo những hợp đồng-tháng đủ điều kiện ghi nhận trong cùng kỳ.

Giả định:

- Giá là **net realized revenue/hợp đồng-tháng** sau discount, không gồm sắc thuế xử lý riêng.
- Unit variable cost bao gồm những chi phí thay đổi theo một hợp đồng-tháng.
- Định phí là phần cố định trong phạm vi này, **không trùng** với biến phí.
- Plan đã được khóa trước kỳ, actual đã đối soát và cùng một SKU mapping.
- Không có gói mới, return, FX, one-off hay phạm vi chi phí ngoài công thức `\Pi=\Sigma Q(P-C)-F`.
- Dùng phương pháp **volume ở plan mix+margin, mix tại actual total units và plan margin, price/cost tại actual units** như mục 5.
- Mọi con số tiền của bảng là **nghìn VND/hợp đồng-tháng** trừ định phí ghi bằng **triệu VND**.

### 16.1. Dữ liệu đầu bài

| Gói | Scenario | Units `Q` | Net price `P` (nghìn) | Variable unit cost `C` (nghìn) |
|:--|:--|--:|--:|--:|
| **Basic (C)** | Kế hoạch | **600** | **150** | **90** |
| **Plus (D)** | Kế hoạch | **400** | **300** | **170** |
| **Basic (C)** | Thực tế | **540** | **155** | **95** |
| **Plus (D)** | Thực tế | **480** | **290** | **185** |

**Fixed cost kế hoạch = 38 triệu VND. Fixed cost thực tế = 42 triệu VND.**

### 16.2. Câu hỏi

1. Tính `m_{0,C},m_{0,D},m_{1,C},m_{1,D}` theo **nghìn VND/unit**. Dòng nào có margin cao hơn ở kế hoạch và thực tế?
2. Tính **plan revenue, plan variable cost, plan contribution và plan profit**. Làm tương tự cho actual.
3. Tính `Q_0,Q_1`, **plan mix Basic/Plus** và **expected units tại Q1 nếu giữ plan mix**.
4. Tính riêng **pure volume** và **mix** profit variance. Nêu vì sao không gọi `\Sigma(Q_1-Q_0)m_0` là pure volume.
5. Tính **price variance** theo actual units: contribution từ Basic và Plus, rồi cộng.
6. Tính **unit variable cost variance** theo actual units: contribution từ Basic và Plus, rồi cộng.
7. Tính **fixed-cost variance**, lập bảng waterfall gồm các mức cộng dồn plan → volume → mix → price → unit cost → fixed → actual.
8. Kiểm chéo `\Delta Revenue-\Delta VariableCost-\Delta FixedCost` có bằng tổng các variance không?
9. Nếu chỉ dùng **plan quantities** cho price và unit-cost effects trong khi vẫn dùng volume/mix tại bài này, số cuối có còn khớp không? Tính **interaction cần bổ sung**.
10. Một quản lý đề nghị “giảm đơn giá Plus thêm 10.000 VND sẽ làm mọi hợp đồng Plus tăng lên”. Có thể dùng bridge để khẳng định chính sách ấy chắc chắn tăng lợi nhuận không? Vì sao?
11. Đề xuất hai kiểm tra dữ liệu trước khi công bố profit bridge và một giả thuyết cần điều tra về cost/price.
12. Viết đoạn kết luận **3–5 câu** cho trưởng nhóm, gồm **profit plan/actual, driver có lợi/bất lợi, giới hạn và khuyến nghị**.

**Hướng dẫn tự giải:** làm từ tổng kế hoạch và thực tế trước. Chỉ sau khi xác nhận `\Pi_0,\Pi_1` mới tính driver. Tách tất cả đơn vị thành **VND** hoặc **triệu VND nhất quán**. Đừng xem đáp án phần tiếp theo trước khi có cầu nối của riêng mình.

## 17. Lời giải bài tập và kiểm toán lại từ hai cách

### 17.1. Margin và kết quả tổng

**1. Unit contribution:**

```text
Basic C:
  Plan m0 = 150.000−90.000 = 60.000 VND/unit.
  Actual m1 = 155.000−95.000 = 60.000 VND/unit.

Plus D:
  Plan m0 = 300.000−170.000 = 130.000 VND/unit.
  Actual m1 = 290.000−185.000 = 105.000 VND/unit.

Plus có unit contribution cao hơn Basic ở cả hai scenario,
nhưng unit margin của Plus giảm từ 130.000 xuống 105.000.
```

**2. Kế hoạch:**

| Thành phần | Basic C | Plus D | Tổng (triệu VND) |
|:--|--:|--:|--:|
| Doanh thu `Q×P` | `600×150k=90,0 tr` | `400×300k=120,0 tr` | **210,0** |
| Biến phí `Q×C` | `600×90k=54,0 tr` | `400×170k=68,0 tr` | **122,0** |
| Contribution | **36,0 tr** | **52,0 tr** | **88,0** |
| Fixed cost | — | — | **38,0** |
| **Profit kế hoạch** | | | **50,0** |

**Thực tế:**

| Thành phần | Basic C | Plus D | Tổng (triệu VND) |
|:--|--:|--:|--:|
| Doanh thu `Q×P` | `540×155k=83,7 tr` | `480×290k=139,2 tr` | **222,9** |
| Biến phí `Q×C` | `540×95k=51,3 tr` | `480×185k=88,8 tr` | **140,1** |
| Contribution | **32,4 tr** | **50,4 tr** | **82,8** |
| Fixed cost | — | — | **42,0** |
| **Profit thực tế** | | | **40,8** |

Do đó:

\[
\boxed{\Delta\Pi=40,8-50=-9,2\ \mathrm{triệu\ VND}}.
\]

### 17.2. Volume và mix

**3. Tổng unit và cơ cấu:**

```text
Q0 = 600+400 = 1.000 units.
Q1 = 540+480 = 1.020 units.

Plan mix:
  Basic 600/1000 = 60%.
  Plus  400/1000 = 40%.

Nếu giữ plan mix ở Q1:
  Basic = 1.020×60% = 612 units.
  Plus  = 1.020×40% = 408 units.

Actual:
  Basic = 540 units, thấp hơn expected 72.
  Plus  = 480 units, cao hơn expected 72.
```

**4. Pure volume:**

\[
\bar m_0
=\frac{600(60.000)+400(130.000)}{1.000}
=88.000\ \mathrm{VND/unit}.
\]

\[
\boxed{\mathrm{Volume}=(1020-1000)\times88.000
=+1.760.000\ \mathrm{VND}.}
\]

**Mix:**

\[
\begin{aligned}
\mathrm{Mix}
&=(540-612)(60.000)+(480-408)(130.000)\\
&=(-72)(60.000)+72(130.000)\\
&=-4.320.000+9.360.000\\
&=\boxed{+5.040.000\ \mathrm{VND}}.
\end{aligned}
\]

Tổng quantity/mix kết hợp:

\[
1.760.000+5.040.000=6.800.000\ \mathrm{VND}.
\]

Đây cũng bằng:

\[
(540-600)60.000+(480-400)130.000
=-3.600.000+10.400.000=+6.800.000.
\]

Gọi toàn bộ `+6,8 triệu` là pure volume là **sai nghĩa**: phần lớn tác động đến từ chuyển tỷ trọng sang Plus có plan margin cao hơn.

### 17.3. Price, unit variable cost và fixed cost

**5. Price ở actual units:**

```text
Basic: 540×(155.000−150.000) = +2.700.000.
Plus:  480×(290.000−300.000) = −4.800.000.

Price effect = −2.100.000 VND.
```

**6. Unit cost ở actual units:**

```text
Basic: −540×(95.000−90.000) = −2.700.000.
Plus:  −480×(185.000−170.000)= −7.200.000.

Unit variable cost effect = −9.900.000 VND.
```

**7. Fixed cost:**

\[
\mathrm{FixedCost}=-(42-38)\ \mathrm{triệu}
=\boxed{-4,0\ \mathrm{triệu\ VND}}.
\]

**Waterfall hoàn chỉnh:**

| Thứ tự | Bước | Driver (triệu VND) | Lợi nhuận lũy kế (triệu VND) |
|:--|:--|--:|--:|
| 0 | **Plan** | — | **50,00** |
| 1 | Volume | **+1,76** | **51,76** |
| 2 | Mix | **+5,04** | **56,80** |
| 3 | Price | **−2,10** | **54,70** |
| 4 | Unit variable cost | **−9,90** | **44,80** |
| 5 | Fixed cost | **−4,00** | **40,80** |
| 6 | **Actual** | — | **40,80** |

\[
\boxed{50+1,76+5,04-2,10-9,90-4,00=40,80}.
\]

### 17.4. Cross-check revenue, cost và interaction

**8. Kiểm chéo P&L:**

```text
Revenue variance:
  222,9−210,0 = +12,9 triệu.

Variable cost variance:
  140,1−122,0 = +18,1 triệu (bất lợi).

Fixed cost variance:
  42,0−38,0 = +4,0 triệu (bất lợi).

Profit variance:
  +12,9−18,1−4,0 = −9,2 triệu.

Bridge variance:
  +1,76+5,04−2,10−9,90−4,00 = −9,20 triệu.

Hai cách khớp nhau.
```

**9. Nếu dùng plan quantity cho price và cost nhưng không thêm interaction:**

```text
Price at plan quantity:
  Basic: 600×(+5.000) = +3.000.000.
  Plus:  400×(−10.000)= −4.000.000.
  Total = −1.000.000.

Cost at plan quantity (profit sign):
  Basic: −600×(+5.000) = −3.000.000.
  Plus:  −400×(+15.000)= −6.000.000.
  Total = −9.000.000.

Wrong mixed-method bridge without interaction:
  50+1,76+5,04−1,00−9,00−4,00
  = 42,80 triệu, không bằng actual 40,80 triệu.
```

Tương tác còn thiếu:

```text
ΔQ Basic = 540−600 = −60.
ΔQ Plus  = 480−400 = +80.

Price interaction:
  (−60)×(+5.000) +80×(−10.000)
  = −300.000−800.000= −1.100.000.

Cost interaction (profit sign):
  −[(−60)×(+5.000) +80×(+15.000)]
  = −[−300.000+1.200.000]
  = −900.000.

Net interaction = −2.000.000.
42,80−2,00=40,80 triệu VND.
```

**Cách tốt hơn:** không pha công thức giữa hai convention nếu không chủ đích; dùng actual units cho price/cost như đã đăng ký, khi đó **không cần một thanh interaction** riêng.

### 17.5. Diễn giải và khuyến nghị

**10. Không thể suy rằng giảm giá Plus chắc tăng lợi nhuận.** Cầu nối chỉ cho biết tại **actual quantity=480**, giảm giá thêm 10.000 VND/unit nếu mọi thứ khác **giữ nguyên** sẽ làm contribution giảm **4.800.000 VND** trước tác động cầu. Nếu giảm giá có thể tăng lượng bán, cần mô hình elasticity, thử nghiệm có đối chứng, cannibalization và capacity/variable cost để tính **profit incremental**; không thể khẳng định kết quả từ waterfall lịch sử.

**11. Hai kiểm tra trước công bố**, ví dụ:

- Đối soát `net_units`, discount và refunds/returns theo **SKU×period** giữa nguồn đơn hàng và bảng actual; xác định có ghi trùng hoặc thiếu units không.
- Đối soát `unit variable cost` theo phiên bản cost taxonomy, actual supplier invoices và allocation, đồng thời kiểm **fixed cost không bị cộng lặp trên mỗi SKU**.

**Một giả thuyết cần kiểm:** đơn giá thực tế Plus giảm từ 300k xuống 290k có thể do chương trình giảm giá; hoặc cost Plus tăng từ 170k lên 185k có thể do nhà cung cấp/chi phí hỗ trợ, cần breakdown chứng từ để giải thích.

**12. Kết luận mẫu:**

> “Lợi nhuận thực tế của hai gói dịch vụ là **40,8 triệu VND**, thấp hơn kế hoạch **50 triệu** một khoản **9,2 triệu**. Volume +1,76 triệu và mix chuyển sang Plus +5,04 triệu là hai yếu tố có lợi, nhưng price −2,10 triệu, unit variable cost −9,90 triệu và fixed cost −4 triệu khiến kết quả cuối thấp hơn plan. Tác động xấu lớn nhất theo phương pháp waterfall là **biến phí/đơn vị**, nhất là Plus (−7,2 triệu trong −9,9 triệu). Đây là phân rã kế toán chưa chứng minh nguyên nhân vận hành hoặc nhân quả; cần kiểm số liệu cost/discount và mô hình hóa thay đổi nhu cầu trước khi đề xuất giảm giá hay cắt định phí.”

### 17.6. Python ngắn để người học tự kiểm bài tập

```python
import math

# Bài tập độc lập Basic/Plus: VND và unit.
q0 = [600, 400]
q1 = [540, 480]
p0 = [150_000, 300_000]
p1 = [155_000, 290_000]
c0 = [90_000, 170_000]
c1 = [95_000, 185_000]
F0, F1 = 38_000_000, 42_000_000

Q0, Q1 = sum(q0), sum(q1)
cm0 = sum(q*(p-c) for q, p, c in zip(q0, p0, c0))
cm1 = sum(q*(p-c) for q, p, c in zip(q1, p1, c1))
profit0, profit1 = cm0-F0, cm1-F1

volume = (Q1-Q0)*cm0/Q0
mix = sum(
    (q1[i]-Q1*q0[i]/Q0)*(p0[i]-c0[i])
    for i in range(2)
)
price = sum(q1[i]*(p1[i]-p0[i]) for i in range(2))
unit_cost = -sum(q1[i]*(c1[i]-c0[i]) for i in range(2))
fixed = -(F1-F0)
effects = [volume, mix, price, unit_cost, fixed]
expected = [1_760_000, 5_040_000, -2_100_000,
            -9_900_000, -4_000_000]

assert (cm0,cm1,profit0,profit1) == (
    88_000_000,82_800_000,50_000_000,40_800_000
)
assert all(math.isclose(x,e,abs_tol=.001)
           for x,e in zip(effects,expected))
assert math.isclose(
    profit0+sum(effects),profit1,abs_tol=.001
)

revenue0 = sum(q*p for q,p in zip(q0,p0))
revenue1 = sum(q*p for q,p in zip(q1,p1))
cost0 = sum(q*c for q,c in zip(q0,c0))
cost1 = sum(q*c for q,c in zip(q1,c1))
assert (revenue0,revenue1,cost0,cost1) == (
    210_000_000,222_900_000,122_000_000,140_100_000
)
assert (
    revenue1-revenue0-(cost1-cost0)-(F1-F0)
) == profit1-profit0 == -9_200_000

running = float(profit0)
points = [running]
for effect in effects:
    running += effect
    points.append(running)
assert [
    round(x/1_000_000,2) for x in points
] == [50,51.76,56.80,54.70,44.80,40.80]
print("Profit bridge cumulative, million VND:",
      [round(v/1e6,2) for v in points])
```

## 18. Giao tiếp với lãnh đạo: một bảng, một biểu đồ và một quyết định

### 18.1. Mẫu thông điệp đúng phạm vi

Một bản tổng kết ngắn gửi quản lý nên có:

1. **Số đầu–cuối**: kế hoạch `60`, thực tế `56` triệu, chênh `−4` triệu.
2. **Hai nhóm động lực có lợi**: volume `+5`, mix `+9` triệu.
3. **Ba nhóm bất lợi**: price `−4,5`, unit cost `−7,5`, fixed `−6` triệu.
4. **Bằng chứng kiểm toán**: phân rã cộng đúng, revenue/cost totals khớp, version và source đã chốt.
5. **Hành động có điều kiện**: ưu tiên drill-down unit cost Premium B, giá bán net Standard A và kiểm fixed expense; chỉ quyết định chính sách sau khi kiểm chứng.

### 18.2. Đừng biến waterfall thành một danh sách trách nhiệm chưa có bằng chứng

Waterfall giúp thấy **tác động số học lớn nhất**, nhưng không đủ để biết **đội nào gây ra** tác động:

- Giá bán net do sales discount, nhưng có thể là thay đổi tập khách, phân bổ promotion hay refund.
- Variable cost do supplier price hoặc delivery efficiency, nhưng cũng có thể do chính sách phân loại cost mới.
- Fixed cost cao hơn có thể là mở rộng đội kỹ thuật đã duyệt, không mặc định là lãng phí.
- Mix Premium tăng là thuận lợi ở plan margin nhưng profitability của Premium thực tế bị suy giảm bởi cost.

Người phân tích phải chuyển mỗi driver thành **giả thuyết và bằng chứng cần kiểm**, tránh dùng waterfall như bản cáo buộc.

### 18.3. Thứ tự ưu tiên điều tra và rủi ro nếu thay chính sách

| Ưu tiên | Phát hiện | Phân tích bổ sung | Rủi ro khi hành động vội |
|:--|:--|:--|:--|
| **1** | Unit cost bất lợi **−7,5 triệu** | Supplier/COGS/fulfillment theo B và A, kiểm policy. | Chuyển vendor có thể làm tăng lỗi/trả hàng. |
| **2** | Fixed cost bất lợi **−6 triệu** | Khoản tăng là recurring/one-off/allocated? | Cắt năng lực cần cho quý tới. |
| **3** | Net price bất lợi **−4,5 triệu** | Phân tích discount, kênh, giá plan/realized. | Tăng giá có thể làm giảm lượng/mix. |
| **Duy trì** | Mix thuận lợi **+9 triệu** | Chất lượng doanh thu Premium và unit economics sau cost. | Chạy theo mix có thể tăng CAC hoặc bottleneck. |

**Khuyến nghị không phải dự báo chắc chắn:** thử nghiệm cải tiến chi phí hoặc chính sách giá cần có nhóm so sánh phù hợp khi khả thi; dự báo kinh tế đơn vị nên xét **demand response, retention, quality, operational capacity và costs**. Không áp điều chỉnh `+3 triệu` trên chart vào tương lai như một kết quả đã xảy ra.

### 18.4. Một mẫu memo có thể chuyển cho stakeholder

> **Kỳ báo cáo:** 10/2026; kế hoạch `PLAN-2026-10-V1`, thực tế `ACT-2026-10-CLOSED-V1` (giả định đã đóng tại 15/11/2026 12UTC).  
> **Kết quả:** revenue tăng từ **240** lên **265,5 triệu VND**, nhưng profit sau định phí giảm từ **60** xuống **56 triệu VND**.  
> **Cầu nối:** volume **+5**, product mix **+9**, price **−4,5**, unit variable cost **−7,5**, fixed cost **−6 triệu VND**; tổng driver **−4 triệu**, khớp variance P&L **−4 triệu**.  
> **Nhận định:** cơ cấu sản phẩm chuyển sang Premium có lợi nếu đánh giá theo unit margin kế hoạch, nhưng giá net, unit cost và định phí xấu hơn đã áp đảo phần cải thiện đó.  
> **Tiếp theo:** kiểm chứng nguyên nhân biến phí B tăng **15.000 VND/unit** và giá net A giảm **10.000 VND/unit** từ chứng từ/campaign mix; rà soát khoản định phí tăng **6 triệu** và các rủi ro chất lượng trước khi đưa ra lựa chọn thay đổi ngân sách, giá hoặc nhà cung cấp.  
> **Giới hạn:** đây là cầu nối **số học**, không chứng minh một quyết định riêng lẻ gây ra từng chênh lệch.

## 19. Checklist trước khi công bố waterfall plan → actual

- [ ] Nêu đúng **profit metric**: contribution after fixed trong phạm vi, không tự gọi là net profit/EBITDA nếu chưa đầy đủ.
- [ ] Xác định **kỳ**, timezone tài chính, ngày khóa, plan version và actual snapshot; không so actual tháng chưa hoàn tất với plan nguyên tháng mà không điều chỉnh.
- [ ] Plan đã được **khóa trước kỳ**, không chỉnh kế hoạch theo actual rồi gọi kết quả tốt hơn.
- [ ] Bảng actual dùng **net recognized units**, revenue sau discount/returns và unit variable cost tương ứng, cùng metric policy.
- [ ] Có **unique product_id × period × scenario_version**, không join theo tên sản phẩm dễ trùng/đổi.
- [ ] Có kiểm like-for-like **plan/actual SKU coverage**; SKU mới hoặc ngừng bán được phân loại vào scope/new-product bridge riêng.
- [ ] Unit quantity **cộng được** giữa các sản phẩm hoặc đã chuẩn hóa hợp lý; không cộng số lượt và số hợp đồng như cùng một đơn vị vật lý.
- [ ] Tiền tệ và tỷ giá đồng nhất, rõ VND/nghìn VND/triệu VND, không nhầm đơn vị.
- [ ] Discount và return đã được xử lý **một lần**; không vừa trừ khỏi net price vừa trừ thêm driver giống hệt.
- [ ] Variable costs có taxonomy, allocation và thời điểm ghi nhận phù hợp; không bị cộng thêm vào fixed.
- [ ] Fixed cost là **một tổng kỳ**, không nhân theo số dòng SKU khi join.
- [ ] Revenue, variable cost, contribution và fixed cost của plan/actual **đối soát nguồn** theo cùng phạm vi.
- [ ] Có timestamp/source watermark cho return, invoice, COGS và accrual để quyết định **FINAL/PROVISIONAL**.
- [ ] Tính volume từ `(Q1−Q0)×plan weighted average contribution`, không gọi cả quantity/mix là pure volume.
- [ ] Tính mix từ `\Sigma (Q1_i−Q1s0_i)m0_i` với **actual total units** và plan unit contribution.
- [ ] Tính price ở **actual units**: `\Sigma Q1_i(P1_i−P0_i)`.
- [ ] Tính unit cost ở **actual units**, có dấu profit: `−\Sigma Q1_i(C1_i−C0_i)`.
- [ ] Tính fixed effect `−(F1−F0)` và nhất quán loại chi phí.
- [ ] Nếu thay thứ tự hoặc base quantities, ghi **method version** và xử lý tương tác; không trộn công thức.
- [ ] Kiểm `Plan profit + SUM(all drivers) = Actual profit` trong tolerance nhỏ có giải thích.
- [ ] Kiểm độc lập `ΔRevenue−ΔVariableCost−ΔFixedCost=ΔProfit`.
- [ ] Waterfall có **thanh tổng neo 0**, **driver là thanh nổi**, đường nối và nhãn signed/đơn vị rõ.
- [ ] Cột “Others” (nếu có) là **nhóm khoản đã định nghĩa và audit**, không dùng để che lỗi công thức.
- [ ] Có drill-down theo SKU/kênh/region và **độ bất định hoặc trạng thái dữ liệu** nếu nguồn chưa final.
- [ ] Không gọi chênh số học là **causal effect**; khuyến nghị thay giá/cost phải xét demand, mix, chất lượng và năng lực.
- [ ] Lưu truy vấn/mã, snapshot, plan version, FX/policy và decision log để có thể tái chạy cùng kết quả.

**Ghi nhớ:** Biểu đồ cầu nối từ kế hoạch đến thực tế là một **phương pháp phân rã biến động lợi nhuận có quy tắc**. Trong ví dụ hai sản phẩm, profit từ **60 triệu** xuống **56 triệu VND** được giải thích **đúng bằng** sản lượng **+5**, cơ cấu Premium **+9**, net price **−4,5**, biến phí đơn vị **−7,5** và định phí **−6 triệu VND**. Hai nhóm thuận lợi cộng **+14 triệu**, ba nhóm bất lợi cộng **−18 triệu**, kết quả **−4 triệu** không dư chênh. DATA_ANALYTICS dùng cầu nối để biến phát hiện “doanh thu tăng, lợi nhuận giảm” thành **một lời giải thích số học minh bạch, đối soát được và các giả thuyết kinh doanh cần kiểm tiếp**, chứ không tự động gắn nguyên nhân nhân quả cho từng thanh.



