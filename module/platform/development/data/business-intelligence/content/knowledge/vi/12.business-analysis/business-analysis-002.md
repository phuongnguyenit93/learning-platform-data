# Phân rã chênh lệch thực tế so với kế hoạch hoặc kỳ gốc

## 1. Từ “chênh bao nhiêu?” tới “chênh do đâu và cần làm gì?”

Một báo cáo Business Intelligence (BI) thường bắt đầu bằng hai con số: **thực tế** (Actual) và **kế hoạch** (Plan/Budget) hoặc **kỳ gốc** (Baseline/Prior period). Tuy nhiên, nếu doanh thu thực tế cao hơn kế hoạch 800.000 VND, kết luận “kinh doanh tốt hơn” có thể quá vội: lượng bán tăng nhưng cơ cấu chuyển sang sản phẩm giá thấp, giá bán thực nhận giảm, chi phí đầu vào tăng hoặc một kênh không gửi đủ dữ liệu.

**Phân rã chênh lệch** (*variance decomposition*) là chuyển một chênh lệch tổng thành các **đóng góp định lượng có quy tắc**, chẳng hạn:

- Chênh do **sản lượng** bán nhiều/ít hơn.
- Chênh do **cơ cấu** sản phẩm, kênh, vùng hoặc nhóm khách hàng thay đổi.
- Chênh do **giá bán, chiết khấu, đơn giá vốn** thay đổi.
- Chênh do **mức bao phủ dữ liệu, phân loại, lịch chốt hoặc quy tắc ghi nhận** không tương đương.

Đích của phân tích không phải một biểu đồ waterfall bắt mắt; đích là **một phép giải thích có thể đối soát trở lại chỉ số tổng, khoanh vùng vấn đề và liên kết với hành động kinh doanh**.

Bài học thuộc chương **Phân tích kinh doanh** trong học phần **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định, chuẩn hóa KPI, mô hình hóa dữ liệu, kiểm tra số liệu và trình bày trên Excel, Power BI, Tableau hoặc Looker.

Sau bài, người học có thể:

1. Thiết kế phép so sánh Actual–Plan và Actual–Prior trên **cùng phạm vi, đơn vị và kỳ**.
2. Tính chênh lệch tuyệt đối, tương đối và phân biệt **tốt/xấu theo bản chất KPI**.
3. Phân rã doanh thu thành **volume, mix và price** theo một thứ tự tính toán minh bạch, không cộng trùng.
4. Phân rã **lãi gộp** thành tác động lượng, cơ cấu, giá bán và giá vốn đơn vị.
5. Kiểm tra tổng các thành phần **khớp đúng chênh lệch gốc**, kể cả khi có số âm, thay đổi danh mục và dữ liệu đến muộn.
6. Xây bảng phục vụ phân tích, truy vấn SQL đối chiếu, dashboard drill-down và đề xuất hành động dựa trên bằng chứng.

## 2. Chốt “một phép so sánh có ý nghĩa” trước khi tính

### 2.1. Kế hoạch, kỳ gốc và thực tế là ba khái niệm khác nhau

| Mốc | Ý nghĩa | Câu hỏi nên trả lời |
|---|---|---|
| **Actual (A)** | Kết quả quan sát đã kiểm tra theo một phiên dữ liệu | Đã thực hiện được bao nhiêu? |
| **Plan/Budget/Target (P)** | Mục tiêu được phê duyệt cho kỳ và phạm vi nhất định | Có đạt cam kết không? |
| **Prior/Baseline (B)** | Kết quả của kỳ so sánh như tháng trước, cùng kỳ năm trước, hoặc điểm trước can thiệp | Tăng/giảm so với mốc lịch sử thế nào? |
| **Forecast (F)** | Ước tính kết quả tương lai hoặc cuối kỳ từ thông tin hiện tại | Dự kiến sẽ về đích ở đâu? |

Một dashboard có thể cần cả `A - P`, `A - B` và `F - P` nhưng **không đặt chung một nhãn “variance”** khi mỗi phép so sánh hỗ trợ quyết định khác nhau. Kế hoạch đã được duyệt phải có **phiên bản và ngày khóa**; việc cập nhật kế hoạch sau khi biết thực tế sẽ đổi câu hỏi quản trị và có thể che việc không đạt mục tiêu ban đầu.

### 2.2. Hợp đồng so sánh

Trước khi phân tích, thống nhất:

| Thuộc tính | Ví dụ yêu cầu | Rủi ro khi không thống nhất |
|---|---|---|
| **KPI** | Doanh thu thuần VND, chưa VAT, sau giảm giá và hoàn theo định nghĩa đã duyệt | Actual thuần nhưng Plan là doanh thu gộp |
| **Thời gian** | Tháng 11/2026, giờ Việt Nam; cùng số ngày có thể so sánh | Actual mới đến ngày 20, Plan là cả tháng |
| **Nguồn và trạng thái** | Chỉ đơn `completed`, refund `approved`, cùng thời điểm chốt | Actual và Plan dùng hai tập đơn |
| **Đơn vị** | VND, sản phẩm là “chiếc”, không cộng sản phẩm theo kg với sản phẩm theo chiếc | Giá bình quân và volume vô nghĩa |
| **Grain** | Tháng × SKU × cửa hàng × kênh | Plan ở tháng/vùng nhưng Actual ở ngày/đơn |
| **Phạm vi thực thể** | Cửa hàng còn hoạt động, cùng khu vực hoặc tập like-for-like | Tăng doanh thu do mới mở thêm cửa hàng bị hiểu là hiệu quả cải thiện |
| **Quy tắc cơ cấu** | Mã SKU, vùng tại thời điểm bán hoặc vùng hiện hành | Chuyển nhóm làm số các vùng đổi giả |
| **Chất lượng** | Mọi nguồn dự kiến đã đủ và đối soát; ngoại lệ có ngưỡng được duyệt | Mất file bị coi là doanh thu bằng 0 |
| **Phiên bản** | Plan v1 đã khóa; Actual bản được duyệt ở mốc `as_of_utc` | So các lần chạy không tái hiện được |

**So sánh hai con số không cùng định nghĩa không phải là phân rã nguyên nhân**. Nếu dữ liệu chưa tương thích, cần điều chỉnh hợp pháp về cùng cơ sở hoặc ghi rõ `NOT_COMPARABLE`, thay vì ép khớp bằng một khoản “other” không thể giải thích.

## 3. Chênh lệch tuyệt đối, tỷ lệ và dấu thuận/nghịch

Với một KPI doanh thu:

```text
Chênh tuyệt đối so với kế hoạch = Actual - Plan
Chênh % so với kế hoạch     = (Actual - Plan) / Plan × 100%

Chênh tuyệt đối so kỳ gốc   = Actual - Prior
Tăng trưởng so kỳ gốc       = (Actual - Prior) / Prior × 100%
```

Ví dụ giả định doanh thu Actual = **44,8 triệu VND**, Plan = **44 triệu VND**, Prior = **42 triệu VND**:

| Phép so sánh | Chênh tuyệt đối | Chênh tương đối | Cách đọc |
|---|---:|---:|---|
| Actual − Plan | +0,8 triệu | **+1,82%** (làm tròn) | Vượt kế hoạch 0,8 triệu |
| Actual − Prior | +2,8 triệu | **+6,67%** (làm tròn) | Cao hơn kỳ gốc 2,8 triệu |

Hai tỷ lệ không mâu thuẫn: mẫu số và câu hỏi khác nhau. **Không cộng** +1,82% với +6,67%.

**Dấu số khác đánh giá tốt/xấu.** Chênh doanh thu dương có thể thuận lợi, chênh chi phí dương thường bất lợi nếu cùng mức hoạt động và phạm vi. Nhưng chi phí tăng do số đơn tăng mạnh có thể là hệ quả của tăng sản lượng, cần bóc tách thành chi phí biến đổi/định phí. Với tỷ lệ khiếu nại hoặc thời gian giao hàng, giá trị âm so với Plan có thể là kết quả tốt.

Các tỷ lệ cần kiểm soát:

- **Plan = 0:** không chia 0; hiển thị **N/A** cho tỷ lệ và giữ chênh tuyệt đối.
- **Plan âm hoặc KPI có dấu** (lãi/lỗ, dòng tiền): công thức phần trăm có thể gây hiểu nhầm; nêu quy tắc mẫu số và ưu tiên chênh tuyệt đối.
- **Plan rất nhỏ:** tỷ lệ phần trăm có thể cực lớn dù chênh giá trị nhỏ; cần hiển thị hai loại chênh và mức trọng yếu.
- **Thay đổi định nghĩa/đơn vị:** đánh dấu không so sánh được thay vì làm tròn để che khác biệt.
- **Điểm phần trăm khác phần trăm:** tỷ lệ chuyển đổi từ 10% lên 12% là **+2 điểm phần trăm** và **+20% tương đối**, không phải “tăng 2%” nếu chưa nêu cơ sở.

## 4. Chọn các cấp phân rã từ tổng tới nguyên nhân

Một phân tích kinh doanh hiệu quả thường có ba lớp, nhưng **không nên cộng lẫn ba lớp thành một waterfall**:

1. **Cầu nối tổng (*bridge*):** Actual − Plan = tác động sản lượng + cơ cấu + giá (và các yếu tố khác đã định nghĩa), không đếm trùng.
2. **Lát cắt đóng góp:** phân rã theo vùng, cửa hàng, SKU, kênh, phân khúc khách, ngày... để chỉ ra nơi chênh lệch xảy ra.
3. **Giả thuyết và bằng chứng vận hành:** chương trình khuyến mại, hết hàng, giá đối thủ, lịch mở bán, chất lượng giao hàng, thay đổi chính sách và dữ liệu lỗi.

Ví dụ có thể nói “giá bán thực nhận đóng góp **−0,2 triệu VND** vào tổng chênh”, đồng thời “SKU B có chênh doanh thu **−4,4 triệu VND**”. **Không cộng** −0,2 và −4,4: đây là hai cách cắt cùng một mức biến động, một theo **driver**, một theo **đối tượng**.

Phân tích phải đi từ **mức tổng có ý nghĩa** xuống tới **mức chi tiết mà quyết định kinh doanh có thể tác động**. Thấy giảm doanh thu ở “Vùng Đông” chưa đủ; cần biết giảm ở cửa hàng mở liên tục, cửa hàng mới/đóng, SKU, kênh, sản lượng hay giá bán, nhưng không được suy nguyên nhân nhân quả chỉ từ tương quan.

## 5. Phân rã doanh thu thành sản lượng, cơ cấu và giá

### 5.1. Khởi đầu: định nghĩa doanh thu đúng hạt dữ liệu

Trong một **tập SKU so sánh được**, giả định giá bán thực nhận sau giảm giá của SKU `i` là `p_i` và số lượng bán là `q_i`, cùng **đơn vị chiếc** và cùng quy tắc ghi nhận. Khi đó:

```text
Revenue = Σ(q_i × p_i)

R0 = Σ(q0_i × p0_i)    (kế hoạch hoặc kỳ gốc)
R1 = Σ(q1_i × p1_i)    (thực tế)
ΔR = R1 - R0
```

`p_i` trong ví dụ là **giá thuần bình quân/đơn vị thực tế ở SKU**, đã bao gồm chiết khấu liên quan đến đơn vị theo chính sách; **không tự đồng nhất** nó với giá niêm yết. Nếu cần phân rã giá niêm yết và chiết khấu riêng, phải có dữ liệu và công thức không cộng trùng.

Đây là mô hình **giá × lượng bán** đơn giản, không tự chứa khoản hoàn tiền ghi vào ngày khác, VAT, doanh thu dịch vụ, ngoại tệ hoặc phí vận chuyển. Khi phân tích doanh thu thuần tài chính, cần **cầu nối riêng** cho các khoản ngoài mô hình và đảm bảo mỗi khoản xuất hiện đúng một lần.

### 5.2. Phân rã hai nhân tố theo từng SKU

Một cách phân rã **chính xác** không có phần dư là:

```text
ΔR_i = (q1_i - q0_i) × p0_i       [Tác động lượng ở giá gốc]
     + q1_i × (p1_i - p0_i)      [Tác động giá ở lượng thực tế]
```

Khai triển:

```text
(q1 - q0) × p0 + q1 × (p1 - p0)
= q1×p0 - q0×p0 + q1×p1 - q1×p0
= q1×p1 - q0×p0.
```

**Thứ tự phân rã này có quy tắc**, không phải đáp án nhân quả duy nhất. Nếu đo giá ở lượng gốc rồi lượng ở giá thực tế, các khoản riêng lẻ sẽ khác do phần tương tác, nhưng tổng vẫn phải bằng `ΔR`. Không được trộn tác động lượng từ cách A với tác động giá từ cách B vì có thể tính trùng hoặc bỏ mất phần tương tác.

### 5.3. Tách thêm **mix** để thấy thay đổi cơ cấu danh mục

Khi mọi SKU cùng đơn vị lượng đo (ví dụ chiếc), đặt:

```text
Q0 = Σq0_i              (tổng lượng gốc)
Q1 = Σq1_i              (tổng lượng thực tế)
p̄0 = R0 / Q0            (giá bình quân theo cơ cấu gốc)

Volume effect = (Q1 - Q0) × p̄0
Mix effect    = Σ(q1_i × p0_i) - Q1 × p̄0
Price effect  = Σ[q1_i × (p1_i - p0_i)]

Đối chứng: ΔR = Volume effect + Mix effect + Price effect.
```

- **Volume effect:** chỉ thay tổng lượng, giữ **giá và tỷ trọng SKU gốc**.
- **Mix effect:** giữ tổng lượng thực tế nhưng đổi tỷ trọng SKU từ cơ cấu gốc sang cơ cấu thực tế, định giá bằng **giá gốc từng SKU**.
- **Price effect:** thay giá SKU ở **sản lượng thực tế**.

Điều kiện: `Q0 > 0`, các SKU có cặp giá có thể so sánh, không trộn “chiếc”, “kg”, “lít” thành một tổng lượng vô nghĩa. Nếu doanh nghiệp bán nhiều đơn vị khác loại, cần chọn một **đơn vị quy đổi được phê duyệt**, phân rã ở từng nhóm đồng nhất hoặc dùng một mô hình driver khác.

## 6. Ví dụ chi tiết: doanh thu tăng nhưng cơ cấu và giá kéo lùi

Một nhà bán lẻ giả định so sánh **kế hoạch và thực tế của tháng 11/2026** trên **hai SKU có cùng đơn vị chiếc**. Đây là dữ liệu minh họa, không có hàng hoàn, VAT hay khoản phí ngoài giá bán thực nhận. Đã xác nhận đủ nguồn và kế hoạch cùng phạm vi.

### 6.1. Dữ liệu đầu vào

| SKU | Lượng Plan (chiếc) | Giá Plan (VND/chiếc) | Doanh thu Plan | Lượng Actual | Giá Actual (VND/chiếc) | Doanh thu Actual |
|---|---:|---:|---:|---:|---:|---:|
| **A** | 100 | 200.000 | **20.000.000** | 120 | 210.000 | **25.200.000** |
| **B** | 80 | 300.000 | **24.000.000** | 70 | 280.000 | **19.600.000** |
| **Tổng** | **180** | — | **44.000.000** | **190** | — | **44.800.000** |

Tổng chênh `ΔR = 44.800.000 − 44.000.000 = +800.000 VND`, tương đương **+1,82%** so kế hoạch (làm tròn). Nếu chỉ xem thẻ KPI tổng, doanh nghiệp “vượt” kế hoạch; nhưng chưa rõ điều gì xảy ra.

### 6.2. Phân rã hai nhân tố ở từng SKU

| SKU | Lượng ở giá kế hoạch: (`q1 − q0`) × `p0` | Giá ở lượng thực tế: `q1 × (p1 − p0)` | Chênh doanh thu SKU |
|---|---:|---:|---:|
| **A** | `(120−100)×200.000 = +4.000.000` | `120×10.000 = +1.200.000` | **+5.200.000** |
| **B** | `(70−80)×300.000 = −3.000.000` | `70×(−20.000) = −1.400.000` | **−4.400.000** |
| **Tổng** | **+1.000.000** | **−200.000** | **+800.000** |

Theo cách phân rã hai nhân tố, **tác động lượng và thay đổi danh mục đang gộp trong +1.000.000 VND**, còn tác động thay giá ở lượng thực tế là **−200.000 VND**.

### 6.3. Phân rã ba nhân tố volume–mix–price

Tổng lượng tăng từ **180 lên 190 chiếc**. Giá bình quân theo cơ cấu kế hoạch:

```text
p̄0 = 44.000.000 / 180
   ≈ 244.444,4444 VND/chiếc

Volume effect
   = (190 - 180) × (44.000.000 / 180)
   ≈ +2.444.444,4444 VND

Tổng lượng thực tế định giá theo giá kế hoạch từng SKU:
   = 120 × 200.000 + 70 × 300.000
   = 45.000.000 VND

Mix effect
   = 45.000.000 - 190 × (44.000.000 / 180)
   ≈ -1.444.444,4444 VND

Price effect
   = 120 × (210.000 - 200.000)
     + 70 × (280.000 - 300.000)
   = +1.200.000 - 1.400.000
   = -200.000 VND

Bridge:
   +2.444.444,4444
   -1.444.444,4444
   -  200.000
   = +800.000 VND (chưa làm tròn trung gian)
```

| Bước cầu nối | Mức đóng góp gần đúng (triệu VND) | Lũy kế (triệu VND) |
|---|---:|---:|
| Doanh thu Plan | — | **44,00** |
| Tổng sản lượng tăng 10 chiếc, giữ cơ cấu gốc | **+2,4444** | 46,4444 |
| Chuyển cơ cấu từ B sang A ở giá gốc | **−1,4444** | 45,0000 |
| Thay đổi giá bán thực nhận | **−0,2000** | **44,8000** |
| Doanh thu Actual | — | **44,80** |

**Đọc kết quả:** tổng lượng tăng tạo sức kéo khoảng **+2,44 triệu**, nhưng cơ cấu chuyển về SKU A có giá kế hoạch thấp hơn B làm giảm doanh thu kỳ vọng khoảng **−1,44 triệu**; giá thực nhận giảm ròng **−0,20 triệu**. Nhờ tăng lượng, tổng vẫn vượt kế hoạch **0,80 triệu**.

Đây là **phân bổ chênh lệch theo công thức**, không tự chứng minh rằng khách chuyển từ B sang A **vì** khuyến mại, thiếu hàng hay giá đối thủ. Để xác nhận nguyên nhân cần dữ liệu tồn kho, chiến dịch, chuyển đổi khách, thay đổi giá và thông tin vận hành.

### 6.4. Hình dung cầu nối (*waterfall*)

```mermaid
flowchart LR
    A["Plan: 44,00 triệu"] --> B["Volume: +2,4444"]
    B --> C["Mix: −1,4444"]
    C --> D["Price: −0,2000"]
    D --> E["Actual: 44,80 triệu"]
```

Biểu đồ waterfall nên có **điểm đầu, đóng góp dương/âm và điểm cuối**, cùng đơn vị, kỳ, chiều so sánh và quy tắc làm tròn. Nếu biểu đồ hiển thị số đã làm tròn đến 0,01 triệu, có thể có phần sai số nhỏ khi cộng bằng mắt; **tính bằng số chưa làm tròn** và chỉ làm tròn để hiển thị.

## 7. Biến thể: phân rã lãi gộp theo giá, lượng, mix và giá vốn

Doanh thu vượt kế hoạch chưa chắc **lãi gộp** cũng vượt. Với cùng hai SKU, bổ sung **giá vốn đơn vị (COGS/chiếc)**. Không bao gồm chi phí cố định, VAT, hoàn tiền hoặc các chi phí ngoài giá vốn trong tình huống này:

| SKU | Giá vốn Plan/chiếc | Giá vốn Actual/chiếc | Lãi gộp đơn vị Plan (`p0−c0`) | Lãi gộp đơn vị Actual (`p1−c1`) |
|---|---:|---:|---:|---:|
| A | 140.000 | 155.000 | 60.000 | 55.000 |
| B | 210.000 | 205.000 | 90.000 | 75.000 |

Lãi gộp kế hoạch:

```text
GP0 = 100 × (200.000 - 140.000)
    + 80 × (300.000 - 210.000)
    = 6.000.000 + 7.200.000
    = 13.200.000 VND

GP1 = 120 × (210.000 - 155.000)
    + 70 × (280.000 - 205.000)
    = 6.600.000 + 5.250.000
    = 11.850.000 VND

ΔGP = -1.350.000 VND
```

Tách bốn tác động theo **quy tắc dùng lượng thực tế cho thay giá/giá vốn**:

```text
m0_i = p0_i - c0_i            (lãi gộp kế hoạch/đơn vị)
Q0 = 180, Q1 = 190
m̄0 = GP0 / Q0

Volume margin effect
    = (Q1 - Q0) × m̄0
    ≈ +733.333,3333 VND

Mix margin effect
    = Σ(q1_i × m0_i) - Q1 × m̄0
    = (120×60.000 + 70×90.000)
      - 190×(13.200.000/180)
    ≈ -433.333,3333 VND

Selling-price effect
    = Σ[q1_i × (p1_i - p0_i)]
    = -200.000 VND

Unit-cost effect
    = -Σ[q1_i × (c1_i - c0_i)]
    = -(120×15.000 + 70×(-5.000))
    = -1.450.000 VND

Tổng = +733.333,3333 - 433.333,3333
       - 200.000 - 1.450.000
     = -1.350.000 VND
```

| Driver | Tác động tới lãi gộp (triệu VND, làm tròn) |
|---|---:|
| Sản lượng | +0,7333 |
| Cơ cấu | −0,4333 |
| Giá bán thực nhận | −0,2000 |
| Giá vốn đơn vị | −1,4500 |
| **Tổng chênh lãi gộp** | **−1,3500** |

**Kết luận quan trọng:** doanh thu **+0,8 triệu** so Plan, nhưng lãi gộp **−1,35 triệu**; yếu tố giá vốn đơn vị xấu đi là tác động bất lợi lớn nhất theo quy tắc phân rã này. Cần kiểm tra giá nhập, tỷ giá, chi phí logistics vốn hóa, cơ cấu nhà cung cấp, chất lượng và điều chỉnh giá vốn, chứ không dừng ở đánh giá “vượt doanh thu”.

Không được giải thích `cost effect` là nguyên nhân duy nhất của lợi nhuận ròng khi chưa có chi phí bán hàng, marketing, nhân sự, khấu hao và các khoản khác. Khi phân tích lợi nhuận hoạt động, cần thêm cầu nối các loại chi phí phù hợp.

## 8. Cách xử lý các yếu tố không khớp mô hình giá × lượng

### 8.1. Hàng mới, ngừng bán và thiếu giá gốc

Công thức volume–mix–price cổ điển giả định có **giá kế hoạch `p0_i`** cho mỗi SKU được so sánh. Nếu SKU mới chỉ có Actual, `q0_i = 0` và `p0_i` không tồn tại hoặc không được phê duyệt; không tự điền `p0_i = 0`, vì sẽ làm “price effect” thành toàn bộ doanh thu sản phẩm mới.

Một thiết kế minh bạch:

1. Xác định **tập SKU chung (*comparable set*)** có đầy đủ giá và lượng cơ sở.
2. Phân rã volume/mix/price chỉ trong tập chung.
3. Tách **tác động SKU mới**, **SKU ngừng bán** và **phạm vi thay đổi** thành các khoản bridge riêng, với quy tắc rõ.
4. Kiểm tra tổng mọi khoản vẫn khớp `Actual − Baseline`.

Ví dụ Plan chỉ có A/B, Actual có thêm C trị giá 2 triệu; nếu A/B thay đổi +0,8 triệu theo công thức và không có giao dịch khác, chênh tổng danh mục là **+2,8 triệu**, trong đó **+0,8 triệu tập SKU chung** và **+2 triệu sản phẩm mới**. Nhưng nếu C thay thế nhu cầu của A/B, con số +2 triệu là **đóng góp kế toán của nhóm mới**, không tự chứng minh tác động tăng thêm do ra mắt C.

### 8.2. Hoàn tiền, chiết khấu và doanh thu thuần

Nếu mô hình giá đơn vị đã là **giá thực nhận sau giảm giá**, **không được trừ toàn bộ giảm giá lần nữa** ở cuối bridge. Nếu mục tiêu là doanh thu thuần có hoàn tiền đến muộn, một cách cấu trúc:

```text
ΔNetRevenue
  = ΔSalesAfterDiscount (giải thích bằng volume/mix/price)
    - ΔApprovedRefunds (theo kỳ ghi nhận hoàn)
    + ΔOtherApprovedAdjustments
```

Ở đây các khoản điều chỉnh khác phải có **quy tắc dấu và loại trừ trùng**. Ví dụ refund chỉ được trừ ở nhánh refund nếu chưa làm giảm doanh thu dòng bán ở nhánh đầu. Nếu nguồn đã ghi một dòng điều chỉnh âm trong fact bán và cũng có fact hoàn, cần xác nhận một sự kiện được tính ở đâu.

### 8.3. Giá, tỷ giá, kênh và chính sách giá

Muốn tách **giá niêm yết, giảm giá, tỷ giá, vận chuyển** thành driver riêng, phải có trường và công thức phù hợp; không coi tất cả là “giá”. Với nhiều đồng tiền, chọn **tỷ giá cố định** để loại ảnh hưởng tỷ giá hoặc thêm một tác động ngoại hối theo thứ tự phân rã nhất quán. **Không cộng VND và USD** rồi dùng volume–mix–price.

### 8.4. Mix theo cửa hàng, kênh, phân khúc

Mix có thể là tỷ trọng SKU, kênh hay vùng, nhưng **mỗi cách nhóm dẫn tới một bài toán khác**. Nếu giá/biên đơn vị khác nhau theo kênh, mix kênh có thể giải thích doanh thu bình quân thay đổi. Không cộng “mix sản phẩm” và “mix kênh” được tính độc lập như hai khoản bổ sung của cùng một bridge: chúng **có thể cùng mô tả một phần dịch chuyển**. Khi cần đồng thời nhiều chiều, hãy thiết kế phân rã đa chiều/chuỗi phân rã có thứ tự và thuyết minh cách phân bổ phần tương tác.

## 9. So sánh với kỳ gốc: phải bảo đảm *like-for-like*

Phương pháp ở phần 5 vẫn có thể dùng cho **Actual − Prior** nếu thay `q0, p0` bằng dữ liệu kỳ gốc, nhưng phải đánh giá:

| Vấn đề | Tình huống | Cách kiểm soát |
|---|---|---|
| **Mùa vụ** | Tháng 12 thường khác tháng 11 | Ưu tiên cùng kỳ năm trước khi thích hợp, hoặc tách yếu tố mùa vụ |
| **Số ngày kinh doanh** | Tháng 2 ít ngày hơn tháng 3 | Có thể so doanh thu/ngày hoạt động, nhưng vẫn công bố tổng |
| **Lịch lễ, thứ trong tuần** | Hai kỳ có số ngày cuối tuần khác nhau | Lập lịch so sánh tương thích hoặc nêu ảnh hưởng |
| **Mở/đóng cửa hàng** | Có thêm ba cửa hàng trong Actual | Tách tăng trưởng cửa hàng hiện hữu (*same-store*) và cửa hàng mới |
| **Chuyển vùng/tái cơ cấu** | Cửa hàng đổi vùng giữa hai kỳ | Chọn vùng tại thời điểm bán hay cơ cấu hiện hành, giữ cùng định nghĩa |
| **Danh mục đổi** | SKU mới, SKU ngừng bán, thay đơn vị đóng gói | Chia tập comparable và phần bổ sung/loại bỏ |
| **Giá và lạm phát** | Giá thay do thay đổi điều kiện thị trường | Phân tách price khi dữ liệu cho phép; không tuyên bố nguyên nhân nhân quả |
| **Thay KPI/nguồn** | Kỳ gốc thiếu kênh WEB, Actual có cả WEB | Đưa về cùng phạm vi hoặc đánh dấu không so sánh được |

**Tăng trưởng like-for-like** không đồng nhất với tăng trưởng toàn doanh nghiệp. Nếu chuỗi mở thêm cửa hàng, có thể báo:

- **Total growth:** chênh toàn chuỗi đã gồm đóng/mở theo chính sách.
- **Comparable-store growth:** chỉ so các cửa hàng đáp ứng điều kiện hoạt động ở cả hai kỳ.
- **Contribution from openings/closures:** phần chênh thuộc thay đổi mạng lưới và phạm vi.

Nhớ công bố **danh sách cửa hàng đủ điều kiện và quy tắc thời gian**, thay vì định nghĩa “cửa hàng giống nhau” bằng tên gần giống hoặc ID hiện hành không có lịch sử.

Nếu chỉ biết **tổng doanh thu kỳ trước** mà không có lượng và giá ở grain cần thiết, chỉ tính được **chênh tổng**, không được tự dựng price/mix/volume từ một số tổng duy nhất.

## 10. Mô hình dữ liệu để phân rã chênh lệch nhất quán

Một thiết kế dữ liệu phục vụ BI nên tách **fact kế hoạch** và **fact thực tế** theo grain vốn có, rồi đưa về grain đối chiếu có đủ chiều chung.

```mermaid
flowchart LR
    P["Plan snapshot / budget version"] --> S["Aligned comparison grain"]
    A["Actual fact sales / costs"] --> S
    D["DimMonth / DimSKU / DimStore / DimChannel"] --> S
    S --> Q{"Coverage, KPI, currency, grain OK?"}
    Q -->|Yes| B["Variance components / bridge"]
    Q -->|No| E["Exception / NOT_COMPARABLE"]
    B --> V["Reconciliation and lineage"]
    V --> W["Excel / Power BI / Tableau / Looker"]
```

### 10.1. Ví dụ cấu trúc

| Bảng | Grain | Trường chính | Mục đích |
|---|---|---|---|
| `fact_plan_product_month` | Tháng × SKU × cửa hàng × kênh × phiên Plan | `plan_qty`, `plan_unit_price_vnd`, `plan_version` | Giữ kế hoạch **đã khóa**, không ghi đè |
| `fact_actual_sales_line` | Một dòng bán hoàn tất đã kiểm tra | `quantity`, `net_sales_amount_vnd`, `business_date` | Nguồn thực tế để đối soát |
| `mart_actual_product_month` | Tháng × SKU × cửa hàng × kênh | `actual_qty`, `actual_sales_vnd`, `actual_unit_price_vnd` | Tổng hợp phù hợp grain so sánh |
| `dim_product` | SKU hoặc phiên bản thuộc tính có hiệu lực | `product_id`, nhóm sản phẩm, đơn vị | Xác định tập comparable, mix |
| `dim_store_history` | Một phiên bản cửa hàng | `store_id`, vùng, ngày hiệu lực | So theo vùng lịch sử hoặc hiện hành |
| `dim_month` | Một kỳ tháng nghiệp vụ | `month_start`, kỳ tài chính, số ngày hoạt động | Kỳ so sánh thống nhất |
| `variance_result` (nếu lưu) | Kỳ × phạm vi × phiên Plan/Actual × driver | `variance_amount_vnd`, `driver_code` | Waterfall, kiểm soát phiên bản và drill |

**Không ép kế hoạch tháng thành 30 hoặc 31 ngày bằng cách lặp nguyên giá trị Plan trên từng ngày.** Làm vậy sẽ nhân Plan khi dashboard cộng theo ngày. Muốn phân tích chênh **theo ngày**, cần có **quy tắc phân bổ kế hoạch tháng** theo ngày làm việc, mùa vụ hoặc trọng số được nghiệp vụ duyệt; nếu không, chỉ so ở mức tháng.

**Giá thực tế bình quân SKU** nên tính `SUM(actual_sales_vnd) / SUM(actual_qty)` tại đúng SKU/kỳ/nhóm; không lấy `AVG(unit_price)` trên dòng giao dịch nếu lượng từng dòng khác nhau. Phải tách trường hợp `actual_qty = 0` hoặc âm theo cơ chế hoàn/trả để tránh giá trung bình vô nghĩa.

### 10.2. Khóa và lớp ngữ nghĩa

- Kế hoạch và thực tế cùng sử dụng **mã SKU/cửa hàng/kênh đã chuẩn**; mọi mapping cần ngày hiệu lực và bằng chứng.
- Khóa tự nhiên của hàng Plan bao gồm **`plan_version`**; cùng tháng/SKU có thể xuất hiện trong nhiều phiên bản nhưng chỉ một phiên được chọn cho một phép đối chiếu.
- Cần tránh JOIN chi tiết Actual với các bản Plan trùng phiên hoặc các phiên bản SCD2 không giới hạn ngày hiệu lực; điều này có thể **nhân doanh thu**.
- Có thể giữ `variance_method` (ví dụ `BASE_PRICE_ACTUAL_QTY`) và `metric_version` để giải thích vì sao cùng ΔR nhưng các driver riêng thay đổi khi đổi phương pháp.
- Lớp semantic công bố **Actual, Plan, Variance, Variance %, Volume/Mix/Price**, trạng thái đầy đủ và cấu trúc drill. Mỗi measure phải truy được công thức và nguồn.

## 11. Truy vấn SQL minh họa để tính variance bridge

Ví dụ tiếp tục sử dụng dữ liệu hai SKU của phần 6. Giả sử đã có **bảng đối chiếu được kiểm chứng** `variance_product_month` gồm đúng một dòng cho mỗi (`month_start`, `product_id`, `plan_version`), và mỗi dòng có:

```text
month_start, product_id, plan_version,
plan_qty, plan_unit_price_vnd,
actual_qty, actual_unit_price_vnd
```

Bảng này chỉ chứa SKU đồng nhất đơn vị, có **cả hai bộ số Plan và Actual hợp lệ** ở cùng phạm vi; các SKU mới/ngừng bán nằm ở bảng ngoại lệ riêng nếu chưa có quy tắc cho tập comparable. SQL dưới đây minh họa cho **PostgreSQL** và đo theo **VND chính xác**; người học cần điều chỉnh tên cột/kiểu cho hệ dữ liệu sử dụng.

```sql
WITH aligned AS (
    SELECT
        product_id,
        plan_qty::NUMERIC AS q0,
        actual_qty::NUMERIC AS q1,
        plan_unit_price_vnd::NUMERIC AS p0,
        actual_unit_price_vnd::NUMERIC AS p1
    FROM variance_product_month
    WHERE month_start = DATE '2026-11-01'
      AND plan_version = 'APPROVED_V1'
),
totals AS (
    SELECT
        COUNT(*) AS sku_rows,
        SUM(CASE
                WHEN q0 IS NULL OR q1 IS NULL
                  OR p0 IS NULL OR p1 IS NULL
                  OR q0 < 0 OR q1 < 0 THEN 1 ELSE 0
            END) AS invalid_rows,
        SUM(q0) AS q0_total,
        SUM(q1) AS q1_total,
        SUM(q0 * p0) AS revenue_plan,
        SUM(q1 * p1) AS revenue_actual,
        SUM(q1 * p0) AS actual_mix_at_plan_price,
        SUM(q1 * (p1 - p0)) AS price_effect
    FROM aligned
)
SELECT
    revenue_plan,
    revenue_actual,
    revenue_actual - revenue_plan AS variance_vnd,
    (q1_total - q0_total)
        * revenue_plan / NULLIF(q0_total, 0) AS volume_effect_vnd,
    actual_mix_at_plan_price
        - q1_total * revenue_plan / NULLIF(q0_total, 0)
        AS mix_effect_vnd,
    price_effect AS price_effect_vnd,
    (revenue_actual - revenue_plan)
      - (
          (q1_total - q0_total)
            * revenue_plan / NULLIF(q0_total, 0)
          + actual_mix_at_plan_price
          - q1_total * revenue_plan / NULLIF(q0_total, 0)
          + price_effect
        ) AS bridge_residual_vnd
FROM totals
WHERE sku_rows > 0
  AND invalid_rows = 0
  AND q0_total > 0;
```

**Đầu ra mong đợi:** Plan 44.000.000, Actual 44.800.000, variance **+800.000 VND**, volume ≈ +2.444.444,4444, mix ≈ −1.444.444,4444, price −200.000, **bridge residual = 0 VND** (theo phép số học chính xác, trước sai số biểu diễn nếu engine có các kiểu numeric khác).

### 11.1. Khi truy vấn không trả dòng không được coi là PASS

`WHERE` cuối chỉ cho kết quả khi có dữ liệu và đạt các điều kiện kiểm tra cơ bản. **0 dòng ở bước này nghĩa là không đủ điều kiện tính**, không phải chênh 0. Pipeline cần kiểm tra thêm:

1. Tập SKU mong đợi đã đủ; không có SKU mới/ngừng bán bị **lọc mất mà không được đưa vào bridge riêng**.
2. Không có trùng khóa (`month_start`, `product_id`, `plan_version`) hoặc ghép khác grain.
3. `actual_unit_price_vnd` được tính đúng từ **doanh thu và lượng** ở SKU; không lấy giá trung bình không trọng số.
4. Tập nguồn Actual hoàn chỉnh, cột thời gian đúng kỳ và tiền cùng đồng tiền; refunds được xử lý theo hợp đồng.
5. Tất cả các bộ chiều/cửa hàng/kênh trong phạm vi đều so sánh được; không có Plan lỗi mapping.

Nếu có SKU với `q1=0` và giá Actual không xác định, công thức vẫn cần một chính sách hợp lệ: có thể **giữ giá Plan làm giá tham chiếu** cho dòng không bán thực tế vì tác động giá bằng 0 ở dòng đó, nhưng phải ghi **quy tắc do nghiệp vụ duyệt** và không suy ra giá bán thực tế 0. Trong SQL minh họa, bảng aligned phải cung cấp `p1` đã xử lý theo hợp đồng; không thay null tự động trong mọi trường hợp.

### 11.2. Kiểm tra từng SKU và chênh lệch tổng

```sql
SELECT
    product_id,
    plan_qty * plan_unit_price_vnd AS plan_revenue_vnd,
    actual_qty * actual_unit_price_vnd AS actual_revenue_vnd,
    (actual_qty - plan_qty)
        * plan_unit_price_vnd AS quantity_at_base_price_vnd,
    actual_qty *
        (actual_unit_price_vnd - plan_unit_price_vnd)
        AS price_at_actual_qty_vnd
FROM variance_product_month
WHERE month_start = DATE '2026-11-01'
  AND plan_version = 'APPROVED_V1'
ORDER BY product_id;
```

Tổng hai driver theo SKU phải bằng `R1−R0`; tổng tác động lượng theo SKU **+1.000.000 VND** bằng **volume + mix** của bridge ba nhân tố (`+2.444.444,4444 −1.444.444,4444`). Đây là một **phép kiểm chéo độc lập về công thức** giúp phát hiện chồng lấn hoặc dùng sai lượng trong tác động giá.

## 12. Kiểm tra đối soát và bẫy dữ liệu trước khi giải thích

Một bảng bridge có tổng đóng góp bằng ΔR là điều kiện **cần nhưng chưa đủ**. Các driver có thể cộng khớp một tổng **sai từ dữ liệu nguồn**.

| Nhóm kiểm tra | Ví dụ phép kiểm | Nếu sai phải làm gì? |
|---|---|---|
| **Tính đúng KPI** | Actual doanh thu theo đúng trạng thái/hoàn/VAT; Plan trên cùng cơ sở | Xác nhận lại hợp đồng, không vội phân tích driver |
| **Coverage** | Đủ ngày, cửa hàng, kênh và SKU theo danh sách kỳ vọng | Phân loại thiếu nguồn hay không phát sinh đã xác nhận |
| **Độ duy nhất** | Không có dòng Actual trùng retry, Plan trùng version | Dedupe đúng khóa/phiên bản, đối soát lại |
| **Grain và JOIN** | Nối Plan–Actual đúng SKU/tháng/cửa hàng/kênh; không nhân fact bởi dimension lịch sử | Kiểm tra cardinality trước và sau JOIN |
| **Đơn vị lượng** | Các SKU so sánh cùng “chiếc”, kg được đổi đúng quy tắc | Tách nhóm hoặc quy đổi được duyệt |
| **Tiền tệ/giá** | VND có cùng VAT/discount/refund và quy tắc đơn giá | Điều chỉnh hợp đồng, giữ nguồn gốc |
| **Thời điểm** | Actual, Plan/Prior ở cùng kỳ, cùng timezone/cơ cấu | Đồng bộ mốc, áp dụng like-for-like |
| **Snapshot** | Plan đã phê duyệt và không bị cập nhật lại; Actual dùng đúng `as_of` | Lưu hai phiên và báo giới hạn so sánh |
| **Đối soát tổng** | `Σ driver = Actual − Plan` theo VND **chưa làm tròn** | Kiểm tra phần tương tác/nhóm thiếu, không đẩy tùy ý vào “other” |
| **Đối soát nguồn** | SUM doanh thu/giá vốn ở bảng chuẩn khớp tổng nguồn cùng định nghĩa | Điều tra ETL, nguồn trễ, mapping, ngoại lệ |

### Tách “dữ liệu thiếu” khỏi “thực tế bằng 0”

Nếu một cửa hàng không xuất hiện trong Actual vì tệp POS chưa đến, không được tự gán `actual_qty=0`, tính volume giảm sâu rồi kết luận bán kém. Chỉ ghi 0 khi có **bằng chứng nguồn đã chốt đầy đủ và không có giao dịch**, hoặc theo một quy tắc dữ liệu được xác nhận tương đương.

**Bẫy số âm:** doanh thu thuần có thể âm trong kỳ chỉ có hoàn tiền, lợi nhuận có thể âm, lượng hoàn hàng có thể âm theo quy tắc ghi nhận. Với trường hợp đó, mô hình `price × q` ở các SKU bán mới có thể không phù hợp trực tiếp; cần tách dòng bán, dòng hoàn và định nghĩa chỉ số có dấu trước khi phân rã.

## 13. Từ đóng góp định lượng đến điều tra nguyên nhân thực tế

Phân rã là **mô tả điều đã biến động**, chưa chứng minh nguyên nhân. Một quy trình điều tra có thể theo thứ tự:

1. **Tổng:** Actual − Plan hoặc Actual − Prior; xác nhận chênh và trọng yếu.
2. **Cầu nối driver:** volume/mix/price/cost/refunds; xác định driver chính.
3. **Đóng góp theo nhóm:** sản phẩm, cửa hàng, kênh, vùng, ngày; dùng cả **chênh tuyệt đối và tỷ trọng đóng góp**.
4. **Tìm bất thường:** SKU giảm mạnh, tỷ lệ hết hàng, giá thực nhận giảm, tỷ lệ hoàn tăng, cửa hàng mới/đóng, lỗi cập nhật nguồn.
5. **Kiểm tra giả thuyết:** đối chiếu dữ liệu tồn kho, giá niêm yết, chương trình khuyến mại, lưu lượng truy cập, đối thủ (nếu có nguồn tin hợp lệ), đơn hủy, log vận hành.
6. **Đánh giá phương án:** chọn hành động có chủ sở hữu, dự kiến chi phí/tác động, rủi ro và thời điểm đo lại.
7. **Theo dõi sau can thiệp:** quan sát chỉ số, so với nhóm/kỳ so sánh phù hợp; tránh khẳng định tác động nhân quả khi không có thiết kế đánh giá.

Ví dụ với phần 6:

- Phát hiện **mix effect −1,44 triệu**: kiểm tra SKU B có bị **hết hàng**, giảm trưng bày, đổi vị trí hiển thị hay giảm nhu cầu không; cần dữ liệu tương ứng.
- Phát hiện **price effect −0,20 triệu**: xem thay đổi bảng giá, mã khuyến mại, tỷ trọng chương trình giảm giá, lỗi mapping giá và sản phẩm.
- Với **unit-cost effect −1,45 triệu**: trao đổi bộ phận mua hàng về giá nhập, chi phí được ghi vào COGS, nhà cung cấp và phương pháp giá vốn; không mặc nhiên quy do bộ phận bán hàng.

Một bảng **ưu tiên hành động** nên có:

| Giả thuyết | Chỉ báo ủng hộ/không ủng hộ | Chủ kiểm tra | Hành động thử | Cách đánh giá |
|---|---|---|---|---|
| SKU B thiếu tồn làm lệch mix | Số ngày hết hàng, tồn cuối ngày, đơn không đáp ứng | Quản lý hàng hóa | Kiểm tra bổ sung tồn tại cửa hàng trọng điểm | Theo dõi availability, lượng bán B và mix theo kỳ so sánh |
| Giảm giá ròng ở B tăng | Giá thực nhận, tỷ lệ mã giảm, chính sách giá | Thương mại | Rà soát chương trình và quyền phê duyệt | Kiểm tra giá thực nhận và biên đơn vị |
| Giá vốn A tăng | Giá nhập, chi phí vận chuyển được phân bổ, đơn giá nhà cung cấp | Mua hàng/tài chính | Đối chiếu đơn mua, cơ sở tính COGS | Theo dõi giá vốn/chiếc và lãi gộp |

**Một số driver lớn không tự chứng minh yếu tố có thể kiểm soát**. Doanh thu vùng giảm có thể do bão, sự cố nguồn hay mùa vụ; cần phân biệt yếu tố nội bộ và ngoại cảnh trước khi giao trách nhiệm.

## 14. Trình bày trên Excel, Power BI, Tableau và Looker

| Công cụ | Cách thực hiện | Kiểm tra quan trọng |
|---|---|---|
| **Excel** | Bảng SKU Plan/Actual với cột quantity, unit price, revenue; công thức driver; PivotTable theo nhóm; biểu đồ waterfall | Mã SKU kiểu Text, kế hoạch không nhân theo ngày, công thức chưa làm tròn và dòng “checksum” |
| **Power BI** | Semantic model có fact Plan/Actual và dimension chung; measure `Actual`, `Plan`, `Variance`, `Variance %`; waterfall/ma trận drill-down | Grain và quan hệ, filter tháng, phiên kế hoạch, RLS, measure ratio đúng mẫu số |
| **Tableau** | Data source Plan/Actual đã căn grain; calculated fields driver; waterfall bằng running total, drill theo SKU/vùng | Mức chi tiết (*LOD*) và phép tổng hợp không nhân giá trị Plan, kiểm tra bộ lọc |
| **Looker** | Dùng dữ liệu chuẩn Plan/Actual và semantic measures hoặc bảng variance đã đối soát; Explore theo kỳ/nhóm | Khai báo khóa/grain, join relationship, định nghĩa measure và quyền |

### 14.1. Excel: công thức dễ kiểm chứng

Giả sử ở mỗi dòng SKU:

- Cột `B`: `plan_qty`, `C`: `plan_price`.
- Cột `D`: `actual_qty`, `E`: `actual_price`.

```text
F2 = B2*C2                  [Plan revenue]
G2 = D2*E2                  [Actual revenue]
H2 = G2-F2                  [Variance]
I2 = (D2-B2)*C2             [Quantity at base price]
J2 = D2*(E2-C2)             [Price at actual quantity]
K2 = H2-I2-J2               [Control: phải bằng 0]
```

Sau khi tổng hai dòng, tính volume/mix dựa trên **tổng quantity**, **tổng plan revenue** và `SUMPRODUCT(actual_qty, plan_price)`. Đừng tính giá bình quân bằng `AVERAGE(C2:C3)` rồi nhân tổng lượng nếu tỷ trọng SKU khác nhau. Nếu dữ liệu đến từ Excel nhập tay, khóa ô công thức quan trọng và có sheet riêng cho Plan đã duyệt, không ghi đè khi điều chỉnh forecast.

### 14.2. Power BI: DAX cho chênh tổng ở đúng grain

Với hai bảng đã được mô hình hóa hợp lệ và được lọc bởi **cùng chiều tháng/cửa hàng/kênh**, có thể khai báo measure minh họa:

```dax
Actual Sales VND =
SUM ( FactActual[net_sales_amount_vnd] )

Plan Sales VND =
SUM ( FactPlanMonth[planned_sales_amount_vnd] )

Variance VND =
[Actual Sales VND] - [Plan Sales VND]

Variance % =
DIVIDE ( [Variance VND], [Plan Sales VND] )
```

**Điều kiện quan trọng:** `FactActual` có thể ở ngày/dòng hàng trong khi `FactPlanMonth` ở tháng. Cần thiết kế dimension **tháng** và bộ lọc phù hợp, hoặc phân bổ Plan xuống ngày theo chính sách được duyệt trước khi dùng slicer ngày. Nếu tháng có nhiều dòng Plan do `plan_version`, phải chọn **một** phiên đã khóa. Đoạn DAX trên chỉ là khung measure tổng; waterfall volume/mix/price nên tính từ bảng **đã căn grain và kiểm tra** thay vì cố áp dụng phép tổng sai bằng row context.

### 14.3. Thiết kế dashboard giải thích được, không chỉ đẹp

Một trang variance hiệu quả có thể có:

1. Thẻ **Actual | Plan | Δ VND | Δ%**, cùng kỳ và phiên.
2. **Waterfall driver**: Plan → Volume → Mix → Price → Other đã định nghĩa (nếu có) → Actual.
3. **Bảng đóng góp SKU/cửa hàng**: Plan, Actual, Δ, % Δ, đơn vị lượng, tỷ lệ đóng góp chênh.
4. **Biểu đồ xu hướng** Actual–Plan/Prior theo ngày/tuần để thấy sai lệch hình thành khi nào.
5. **Chỉ báo chất lượng**: nguồn còn thiếu, số dòng ngoại lệ, mốc dữ liệu, phạm vi like-for-like.
6. **Drill-through** tới fact hợp lệ và sự kiện liên quan cho người đủ quyền, không làm lộ dữ liệu ngoài phạm vi phân quyền.

Với biểu đồ waterfall, tránh tô “đỏ = xấu” chỉ dựa trên dấu toán học: chi phí tiết kiệm là **variance âm nhưng thuận lợi**. Nếu muốn phân biệt hiệu quả, cần thêm quy tắc `favorable/unfavorable` theo loại KPI.

## 15. Bài thực hành: giải thích hụt doanh thu bằng mix và giá

**Bối cảnh độc lập**, không cộng chung với ví dụ phần 6: một nhóm BI so sánh **Actual và Plan tháng 12/2026** của hai SKU cùng đơn vị “chiếc”. Dữ liệu đã đầy đủ, không có hoàn tiền, VAT, ngoại tệ hoặc sản phẩm mới. `unit_price` là **giá thực nhận sau giảm giá**, tính theo số tiền/chiếc ở cùng SKU; đơn hàng có thể chứa nhiều chiếc. Bảng Plan đã được duyệt và không thay đổi.

| SKU | Số lượng Plan | Giá Plan (VND/chiếc) | Số lượng Actual | Giá Actual (VND/chiếc) |
|---|---:|---:|---:|---:|
| **X** | 50 | 100.000 | 60 | 110.000 |
| **Y** | 30 | 200.000 | 20 | 190.000 |

**Nhiệm vụ:**

1. Tính doanh thu Plan/Actual cho X, Y, toàn danh mục; tính `Actual − Plan` và tỷ lệ % trên Plan.
2. Theo **công thức hai nhân tố** phần 5.2, tính tác động lượng/giá từng SKU và tổng; kiểm tra tổng đúng ΔR.
3. Theo **công thức ba nhân tố** phần 5.3, tính `Q0`, `Q1`, giá bình quân Plan, volume effect, mix effect và price effect. Nêu **vì sao volume effect có thể bằng 0 dù số lượng từng SKU thay đổi**.
4. Vẽ cầu nối Plan → Volume → Mix → Price → Actual với đơn vị triệu VND và ghi kiểm tra tổng.
5. Nếu báo cáo chỉ cho thấy chênh tổng **−600.000 VND**, nêu **ít nhất ba câu hỏi vận hành** cần kiểm tra trước khi kết luận nguyên nhân.
6. Giả sử thực tế có thêm SKU Z bán 10 chiếc với giá thực nhận 150.000 VND/chiếc nhưng **không có giá kế hoạch Z**. Hãy nêu cách tách tập SKU chung và phần SKU mới; tính chênh toàn danh mục mới **theo quy tắc chỉ cộng đóng góp doanh thu Z**, chưa tự gán Z vào price/mix cổ điển.
7. Chỉ ra cách kiểm tra rằng doanh thu Plan và Actual cùng kỳ, đủ dữ liệu và không bị nhân bởi JOIN sau khi đưa lên Power BI/Tableau/Looker.

### Gợi ý tự đối chiếu

**Kết quả cơ bản:**

| SKU | Plan revenue | Actual revenue | Δ doanh thu |
|---|---:|---:|---:|
| X | `50×100.000 = 5.000.000` | `60×110.000 = 6.600.000` | **+1.600.000** |
| Y | `30×200.000 = 6.000.000` | `20×190.000 = 3.800.000` | **−2.200.000** |
| **Tổng** | **11.000.000** | **10.400.000** | **−600.000** |

Tỷ lệ chênh = `−600.000 / 11.000.000 × 100% ≈ −5,45%`.

**Hai nhân tố theo SKU:**

- X: lượng `(60−50)×100.000 = +1.000.000`; giá `60×(110.000−100.000) = +600.000` → tổng **+1.600.000**.
- Y: lượng `(20−30)×200.000 = −2.000.000`; giá `20×(190.000−200.000) = −200.000` → tổng **−2.200.000**.
- Tổng lượng theo SKU **−1.000.000**, giá **+400.000**, cộng bằng **−600.000 VND**.

**Ba nhân tố:**

```text
Q0 = 50 + 30 = 80 chiếc
Q1 = 60 + 20 = 80 chiếc
p̄0 = 11.000.000 / 80 = 137.500 VND/chiếc

Volume effect = (80 - 80) × 137.500 = 0 VND

Doanh thu tại lượng Actual và giá Plan:
  60×100.000 + 20×200.000 = 10.000.000 VND

Mix effect = 10.000.000 - 80×137.500
           = -1.000.000 VND

Price effect
  = 60×(110.000−100.000) + 20×(190.000−200.000)
  = +400.000 VND

Bridge: 11.000.000 + 0 - 1.000.000 + 400.000
      = 10.400.000 VND
```

**Diễn giải:** tổng số chiếc không đổi nhưng cơ cấu chuyển từ Y (giá kế hoạch cao hơn) sang X (giá kế hoạch thấp hơn) tạo tác động mix **−1 triệu**; thay đổi giá bán thực nhận bù lại **+0,4 triệu**, dẫn tới tổng hụt **0,6 triệu**. Sản lượng tổng giữ nguyên **không có nghĩa hiệu suất từng SKU giữ nguyên**.

**SKU mới:** nếu chỉ có thêm Z trị giá `10×150.000 = 1.500.000 VND`, tổng Actual mới = **11.900.000 VND**. Plan vẫn **11.000.000**; chênh toàn danh mục = **+900.000 VND**. Giải thích minh bạch: **−600.000 VND tập X/Y so sánh được + 1.500.000 VND SKU mới = +900.000 VND**. Không tùy tiện đặt `p0_Z=0` rồi tuyên bố toàn bộ khoản đó là “tăng giá”.

Các giả thuyết cần điều tra: Y hết hàng? kênh bán của Y có giảm lưu lượng? X có chương trình đẩy hàng? đơn giá thực nhận từng kênh có đổi? kế hoạch số lượng có dựa trên đủ ngày kinh doanh? Đây là câu hỏi cần **dữ liệu kiểm chứng**, không phải kết luận tự động từ công thức.

## 16. Các lỗi tư duy và tính toán thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng Actual cả tháng so với Plan mới qua 20 ngày hoặc ngược lại | Variance sai quy mô kỳ | Chọn cùng phạm vi ngày, công bố mức hoàn thành so kế hoạch |
| Lấy Actual thuần so Plan gộp | Sai bản chất KPI | Chốt hợp đồng trạng thái, VAT, hoàn, chiết khấu |
| Tính `% Δ` với Plan = 0 | Chia 0 hoặc tỷ lệ vô nghĩa | Giữ chênh tuyệt đối, hiển thị N/A |
| Coi chênh chi phí dương là thuận lợi | Đánh giá KPI ngược | Quy định `favorable/unfavorable` theo loại KPI |
| Dùng giá bình quân không trọng số | Sai mix và price | `SUM(revenue)/SUM(quantity)` trong cùng grain |
| Cộng driver phân rã với đóng góp vùng/SKU | Tính trùng cùng biến động | Chỉ cộng các driver **trong cùng một bridge** |
| Trộn volume cách A với price cách B | Phần tương tác bị đếm trùng hoặc bỏ | Công bố một phương pháp nhất quán, kiểm tra residual |
| Trộn kg và chiếc trong một `Q` | Volume/mix không có nghĩa | Phân nhóm đơn vị hoặc quy đổi được duyệt |
| Lấy SKU mới có `p0=0` như giá gốc | Gán sai price effect | Tách SKU mới khỏi tập comparable |
| Chỉ nhìn chênh tổng | Các tác động trái chiều bù trừ | So từng driver và từng nhóm có đóng góp lớn |
| Chỉ tính trên những dòng Actual đã đến | Lỗi mất nguồn bị hiểu thành bán 0 | Dùng danh mục kỳ vọng, batch control, cờ chất lượng |
| JOIN Plan nhiều phiên hoặc dimension SCD2 không lọc ngày | Nhân doanh thu/mục tiêu | Kiểm tra khóa, phiên, cardinality và tổng trước/sau JOIN |
| Gán “do mix” = “do khách thích A hơn” | Nhầm phân bổ toán học thành nguyên nhân | Kiểm tra tồn kho, giá, chiến dịch, hành vi, mùa vụ |
| Làm tròn từng driver trước khi đối soát | Bridge xuất hiện phần dư giả | Tính chính xác, làm tròn ở giao diện |
| Sửa Plan v1 sau khi có Actual | Làm mất dấu đánh giá cam kết | Khóa phiên Plan và quản lý forecast riêng |

## 17. Checklist trước khi công bố phân tích variance

- [ ] Đã thống nhất KPI, Plan/Prior, phạm vi, kỳ, timezone, đơn vị, trạng thái, refund và phiên dữ liệu.
- [ ] Plan có **phiên bản khóa**; không thay mục tiêu sau khi thấy Actual mà không công bố lý do.
- [ ] Actual và Plan/Prior cùng **grain hoặc có quy tắc đưa về cùng grain** được duyệt.
- [ ] Đã kiểm tra số ngày/kênh/cửa hàng/SKU kỳ vọng; nguồn chưa đến **không bị thay thành 0**.
- [ ] Khóa SKU/cửa hàng/kênh đúng, mapping theo ngày hiệu lực và JOIN không nhân bản ghi.
- [ ] Mỗi loại KPI có **đánh giá thuận/bất lợi** theo ngữ nghĩa, không chỉ theo dấu.
- [ ] Chênh tuyệt đối, chênh %, điểm phần trăm, mẫu số bằng 0 được biểu diễn đúng.
- [ ] Volume/mix/price có **đơn vị lượng tương thích**, dữ liệu giá/lượng so sánh được, phương pháp rõ ràng.
- [ ] Sản phẩm mới/ngừng bán, cửa hàng mới/đóng, hoàn tiền và các yếu tố ngoài mô hình đã **được tách/ghi giới hạn**.
- [ ] Tổng driver **khớp đúng Actual − Baseline trước làm tròn**; có kiểm tra chéo số liệu và nguồn.
- [ ] Nếu phân tích lãi gộp, giá vốn đơn vị, giá bán và sản lượng được dùng đúng; không suy diễn toàn bộ lợi nhuận ròng.
- [ ] Kỳ gốc đã được rà soát **mùa vụ, lịch ngày, same-store, lịch sử phân vùng** và thay đổi KPI.
- [ ] Các lát cắt SKU/vùng/cửa hàng **không bị cộng trùng** với driver của cùng bridge.
- [ ] Có đường drill từ driver → nhóm → giao dịch hoặc bằng chứng vận hành theo quyền được phép.
- [ ] Kết luận phân biệt **đóng góp định lượng**, **giả thuyết** và **nguyên nhân đã được kiểm chứng**.
- [ ] Mỗi đề xuất có chủ sở hữu, hành động, kỳ theo dõi và tiêu chí đánh giá, không chỉ có biểu đồ.

**Phân rã chênh lệch là cầu nối giữa dữ liệu và quyết định.** Từ một chênh lệch tổng, người phân tích cần giữ vững nghĩa KPI, mô hình hóa đúng grain, dùng một phương pháp phân rã kiểm chứng được, rồi truy tới sản phẩm, kênh và vận hành để xác định việc nên làm. Khi có tính đối soát, lịch sử, quyền truy cập và quy tắc cập nhật rõ ràng, những phân tích trong Excel, Power BI, Tableau hoặc Looker mới đủ tin cậy để giúp doanh nghiệp điều chỉnh kế hoạch và cải thiện kết quả kinh doanh.
