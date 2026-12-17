# Tra cứu theo ngưỡng chiết khấu và kiểm tra giá trị ngay tại ranh giới

Trong **Business Intelligence (BI)**, không ít khoản tiền trên báo cáo được tính theo **quy tắc ngưỡng**: đơn hàng từ mức nào được chiết khấu bao nhiêu, khách hàng đạt cấp thành viên nào, phí vận chuyển thay đổi tại mức giá trị nào. Những công thức này đặc biệt dễ sai tại **ranh giới**: 499.999 đồng có khác 500.000 đồng không? Đơn đúng 1.000.000 đồng thuộc mức 3% hay 5%? Nếu bảng ngưỡng bị sắp xếp sai, Excel có báo lỗi hay âm thầm trả một tỷ lệ khác?

Bài học thuộc chương **Tra cứu và đối chiếu Excel** của module `BUSINESS_INTELLIGENCE`, tập trung vào cách **tra cứu gần đúng theo ngưỡng dưới**, kiểm thử chính xác các mức ranh giới và đối soát kết quả để các báo cáo Excel, Power BI, Tableau hoặc Looker không bất nhất về doanh số sau chiết khấu.

Sau bài học, bạn có thể:

- Chuyển quy tắc chiết khấu thành bảng ngưỡng **không chồng lấn, không có khoảng trống** và có diễn giải dấu `≥`, `<` rõ ràng.
- Dùng `XLOOKUP` với `match_mode = -1`, `VLOOKUP` với `range_lookup = TRUE` hoặc `INDEX` + `MATCH` để lấy **mức ngưỡng cao nhất không vượt giá trị cần tra**.
- Phân biệt **tra cứu chính xác** và **tra cứu gần đúng theo khoảng**; giải thích vì sao chọn sai chế độ tra cứu gây sai tiền.
- Lập các phép thử `T−1`, `T`, `T+1` cho từng ngưỡng, đồng thời kiểm tra trường hợp trống, âm, sai kiểu và quy tắc lỗi thời.
- Đối soát mức chiết khấu, tiền chiết khấu, tiền phải trả và tổng theo bậc; phân biệt **chiết khấu một mức áp trên toàn bộ đơn** với **chiết khấu lũy tiến theo từng phần giá trị**.

## 1. Bắt đầu từ hợp đồng nghiệp vụ, không từ công thức Excel

Giả sử một doanh nghiệp bán lẻ áp dụng **một tỷ lệ chiết khấu cho toàn bộ giá trị đủ điều kiện của mỗi đơn**, dựa vào số tiền **trước chiết khấu**. Quy tắc giả định:

| Giá trị đơn trước chiết khấu, VND | Chiết khấu áp trên toàn bộ đơn |
|---|---:|
| Từ **0** đến **dưới 500.000** | **0%** |
| Từ **500.000** đến **dưới 1.000.000** | **3%** |
| Từ **1.000.000** đến **dưới 2.000.000** | **5%** |
| Từ **2.000.000 trở lên** | **8%** |

Trong ví dụ này, **giá trị đúng bằng ngưỡng thuộc bậc mới**. Vì vậy, `500.000` nhận **3%** chứ không phải 0%; `1.000.000` nhận **5%** chứ không phải 3%; `2.000.000` nhận **8%** chứ không phải 5%.

Viết gọn quy tắc theo hàm từng đoạn:

\[
r(x)=\begin{cases}
0\%, & 0\leq x<500{,}000\\
3\%, & 500{,}000\leq x<1{,}000{,}000\\
5\%, & 1{,}000{,}000\leq x<2{,}000{,}000\\
8\%, & x\geq2{,}000{,}000.
\end{cases}
\]

`x` là **giá trị đơn đủ điều kiện trước chiết khấu**, kiểu số, đơn vị **VND nguyên**. Trong ví dụ: mỗi `order_id` là một đơn riêng; không gộp nhiều đơn để đạt ngưỡng, không tính phí vận chuyển hoặc thuế vào `x`, không áp thêm mã giảm giá khác, và không xử lý đổi trả trong cùng phép tra cứu. Giả định quy tắc có hiệu lực với tất cả đơn trong bộ dữ liệu học tập.

**Lưu ý nghiệp vụ:** bốn khoảng trên là **bậc chiết khấu áp cho toàn đơn** (*single-rate, all-units discount*), **không phải** công thức bậc thang lũy tiến chỉ chiết khấu phần giá trị vượt ngưỡng. Hai cơ chế cho kết quả tiền khác nhau; xem mục 10.

### 1.1. Các trường cần ghi trước khi triển khai

| Thành phần | Định nghĩa áp dụng trong bài |
|---|---|
| Khóa tính | Một đơn `order_id` duy nhất. |
| Giá trị xét ngưỡng | Tổng tiền hàng đủ điều kiện của đơn **trước** chiết khấu, VND nguyên. |
| Biên khoảng | **Ngưỡng dưới bao gồm** (`≥`); ngưỡng trên **không bao gồm** (`<`). |
| Phạm vi | Không xét cửa hàng, kênh, khách hàng hoặc ngày hiệu lực khác trong bộ mẫu. |
| Tiền chiết khấu | `ROUND(giá trị xét ngưỡng × tỷ lệ, 0)` theo quy tắc làm tròn ví dụ. |
| Tiền phải trả | `giá trị xét ngưỡng − tiền chiết khấu` (chưa thuế/phí). |
| Giá trị không hợp lệ | Trống, văn bản, âm hoặc có phần lẻ VND → **không tự gán mức 0%**. |
| Đơn 0 đồng | Cho phép `0` để thử quy tắc, nhận 0%; trong hệ thống thật cần thêm quy định đơn 0 đồng có đủ điều kiện không. |

Các quy tắc về tư cách đơn, thời điểm hiệu lực và làm tròn phải được chủ sở hữu chính sách xác nhận. Nếu thực tế chiết khấu phụ thuộc thêm mã khuyến mãi, nhóm khách hàng hoặc ngày đặt hàng, **không được dùng một bảng ngưỡng chung cho tất cả** mà thiếu các khóa đó.

## 2. Chuẩn bị bảng ngưỡng để Excel tra cứu đúng

Tạo worksheet `Rules`; nhập dữ liệu **đúng kiểu số** ở vùng `A1:B5`:

| Ô/hàng | A — `min_amount_vnd` | B — `discount_rate` |
|---:|---:|---:|
| 1 | `min_amount_vnd` | `discount_rate` |
| 2 | **0** | **0%** |
| 3 | **500000** | **3%** |
| 4 | **1000000** | **5%** |
| 5 | **2000000** | **8%** |

Giá trị cột A là **số Excel** (`0`, `500000`, `1000000`, `2000000`), không nhập các chuỗi chứa dấu phân cách do tự gõ tùy cấu hình máy. Có thể hiển thị định dạng hàng nghìn sau khi đã nhập đúng số. Cột B lưu **tỷ lệ thực** tương ứng `0`, `0,03`, `0,05`, `0,08`, định dạng **Percentage**; không lưu số `3` rồi lại định dạng 3%.

**Bốn quy tắc sống còn** với bảng này:

1. **Ngưỡng tăng nghiêm ngặt:** `0 < 500000 < 1000000 < 2000000`, không có giá trị trùng nhau.
2. **Bắt đầu bằng ngưỡng thấp nhất hợp lệ:** `0`, để đơn giá trị 0–499.999 có bậc 0% thay vì trả lỗi.
3. **Không có bậc giao nhau:** một số tiền hợp lệ chỉ thuộc đúng một khoảng.
4. **Giữ một phiên bản quy tắc có hiệu lực:** khi thay chính sách, lưu ngày hiệu lực và kiểm tra lại thay vì sửa lịch sử âm thầm.

### 2.1. Vì sao chỉ cần ngưỡng dưới?

Với các ngưỡng **đã sắp tăng dần**, ta có thể suy ra bậc từ **mức cao nhất không lớn hơn số tiền cần tra** (*largest lower bound*):

```text
0         500.000        1.000.000            2.000.000     +∞
|--- 0% ---|---- 3% --------|------ 5% ------------|---- 8% ---->
            ^ bao gồm       ^ bao gồm             ^ bao gồm
```

Số **999.999** chọn ngưỡng dưới **500.000** → 3%; số **1.000.000** chọn đúng ngưỡng **1.000.000** → 5%. Không cần lập cột “ngưỡng tối đa” riêng nếu mỗi bậc được xác định bằng **ngưỡng dưới bao gồm** và bậc tiếp theo.

Nếu chính sách có **khoảng bị loại trừ**, ngưỡng áp dụng riêng cho nhóm khách, hoặc một số khoảng không hợp lệ, kiểu tra cứu gần đúng đơn giản **không đủ**: khi đó cần cột ngưỡng trên, điều kiện phù hợp và kiểm tra không chồng lấn.

## 3. Bộ đơn hàng dùng xuyên suốt bài học

Tạo worksheet `Orders`, các cột **A:E**:

```text
A: order_id
B: eligible_amount_vnd
C: discount_rate
D: discount_amount_vnd
E: payable_vnd
```

Nhập dữ liệu vào `Orders!A1:B13` theo bảng dưới đây; các cột C:E sẽ tính bằng công thức. Mỗi dòng đại diện **một đơn**; toàn bộ số liệu là **giả định để học**.

| Hàng Excel | `order_id` (A) | `eligible_amount_vnd` (B) | Bậc phải nhận | Tiền chiết khấu dự kiến, VND |
|---:|---|---:|---:|---:|
| 2 | O01 | 0 | 0% | 0 |
| 3 | O02 | 499.999 | 0% | 0 |
| 4 | O03 | **500.000** | **3%** | 15.000 |
| 5 | O04 | 500.001 | 3% | 15.000 |
| 6 | O05 | 750.000 | 3% | 22.500 |
| 7 | O06 | 999.999 | 3% | 30.000 |
| 8 | O07 | **1.000.000** | **5%** | 50.000 |
| 9 | O08 | 1.000.001 | 5% | 50.000 |
| 10 | O09 | 1.500.000 | 5% | 75.000 |
| 11 | O10 | 1.999.999 | 5% | 100.000 |
| 12 | O11 | **2.000.000** | **8%** | 160.000 |
| 13 | O12 | 2.000.001 | 8% | 160.000 |

**Lưu ý nhập liệu:** các dấu chấm ngăn nghìn trong bảng trên chỉ giúp đọc số; khi gõ ô B, nhập số nguyên **không có ký tự văn bản**. Cần thống nhất cấu hình Excel để `500000` là số, không phải chuỗi. Trong các công thức bên dưới, giả định tên worksheet đúng `Rules` và `Orders`, và dấu phân cách đối số là `,`; nếu Excel của bạn dùng `;`, thay dấu phẩy **giữa các đối số** bằng dấu chấm phẩy.

Ba con số tổng dùng để đối soát toàn bảng:

- **Giá trị xét ngưỡng:** **12.750.000 VND**.
- **Tổng tiền chiết khấu** sau khi làm tròn từng đơn: **677.500 VND**.
- **Tổng tiền phải trả:** **12.072.500 VND**.

Tất cả tổng này tính từ **12 đơn của cùng một bộ dữ liệu**, không cộng cả dòng tổng vào phạm vi hoặc gộp với ví dụ độc lập khác.

## 4. `XLOOKUP`: lấy ngưỡng đúng hoặc ngưỡng nhỏ hơn gần nhất

Với Excel hỗ trợ `XLOOKUP` (ví dụ Microsoft 365, Excel 2021 hoặc các bản mới hơn), công thức tại **`Orders!C2`** là:

```excel
=XLOOKUP(B2,Rules!$A$2:$A$5,Rules!$B$2:$B$5,"NO_RULE",-1)
```

Ý nghĩa từng đối số:

| Đối số | Giá trị | Tác dụng |
|---|---|---|
| `lookup_value` | `B2` | Số tiền của đơn đang tính. |
| `lookup_array` | `Rules!$A$2:$A$5` | Danh sách **ngưỡng dưới**. |
| `return_array` | `Rules!$B$2:$B$5` | Tỷ lệ của bậc ngưỡng tương ứng. |
| `if_not_found` | `"NO_RULE"` | Ký hiệu thiếu quy tắc, không tự biến thành 0%. |
| `match_mode` | **`-1`** | Tìm **khớp chính xác**, nếu không có thì chọn **giá trị nhỏ hơn gần nhất**. |

Đây là điểm cốt lõi: nếu `B2 = 750000`, không có ngưỡng chính xác 750.000; Excel chọn ngưỡng dưới **500.000** và trả **3%**. Nếu `B2 = 1000000`, có khớp chính xác nên trả **5%**. Nếu một số nằm **dưới ngưỡng thấp nhất**, tra cứu không có bậc và sẽ dùng giá trị `if_not_found`; bài học xử lý dữ liệu đầu vào không hợp lệ ở mục 8.

`XLOOKUP` với `match_mode=-1` **khác** `match_mode=1` (khớp chính xác hoặc **lớn hơn gần nhất**) và **khác** chế độ mặc định `match_mode=0` (**chỉ chính xác**). Dùng `1` sẽ có nguy cơ lấy **bậc tiếp theo** cho số tiền chưa đạt ngưỡng; dùng mặc định `0` sẽ trả thiếu kết quả cho các số nằm giữa các ngưỡng.

### 4.1. Đưa kiểm tra dữ liệu vào trước tra cứu

Với dữ liệu thực, không nên cho người nhập `−50000`, chữ `"500000"` hoặc ô trống đi vào phép tra cứu. Có thể dùng công thức an toàn hơn tại `Orders!C2`:

```excel
=IF(NOT(ISNUMBER(B2)),"INVALID_AMOUNT",
   IF(OR(B2<0,B2<>ROUND(B2,0)),"INVALID_AMOUNT",
      XLOOKUP(B2,Rules!$A$2:$A$5,Rules!$B$2:$B$5,"NO_RULE",-1)))
```

Công thức này:

- Giữ **giá trị số** hợp lệ, không âm, nguyên VND, kể cả số **0**.
- Trả `INVALID_AMOUNT` cho ô trống, chuỗi văn bản, số âm hoặc số có phần lẻ VND.
- Trả `NO_RULE` nếu không tìm được bậc, **không âm thầm gán 0%**.
- Trả tỷ lệ số (`0%`, `3%`, `5%`, `8%`) khi hợp lệ.

Thứ tự `IF` lồng nhau có chủ đích: kiểm tra **`ISNUMBER(B2)` trước**, để phép `ROUND` không chạy trên chuỗi chữ gây lỗi. Nếu chính sách cho phép phần lẻ tiền, phải thay điều kiện nguyên VND và quy tắc làm tròn theo đơn vị tiền chính thức, không tự áp quy tắc ví dụ này.

Kéo công thức từ C2 xuống **C13**. Dấu `$` cố định bảng ngưỡng, trong khi `B2` thay thành `B3`, `B4`... khi sao chép. Nếu quên `$`, bảng ngưỡng có thể trượt xuống thành `A3:A6`, `A4:A7` và trả sai ở những dòng sau.

## 5. `VLOOKUP` gần đúng: phù hợp nhưng bắt buộc sắp xếp ngưỡng

Đối với Excel cũ chưa có `XLOOKUP`, tại `Orders!C2` có thể dùng:

```excel
=VLOOKUP(B2,Rules!$A$2:$B$5,2,TRUE)
```

Trong đó:

- `B2`: số tiền cần tra.
- `Rules!$A$2:$B$5`: bảng có **cột ngưỡng nằm đầu tiên**.
- `2`: trả cột thứ hai (tỷ lệ).
- `TRUE`: **tra cứu gần đúng** theo quy tắc bậc dưới.

`VLOOKUP(...,TRUE)` tìm bậc phù hợp khi **cột đầu tiên được sắp xếp tăng dần**. Nếu ngưỡng bị xáo trộn, Excel có thể trả **một tỷ lệ sai mà không báo lỗi rõ**. Bởi vậy kiểm tra sắp xếp là **yêu cầu chất lượng dữ liệu**, không chỉ thói quen định dạng.

Để kiểm tra đầu vào trước khi tra cứu và tránh `#N/A` không được giải thích:

```excel
=IF(NOT(ISNUMBER(B2)),"INVALID_AMOUNT",
   IF(OR(B2<0,B2<>ROUND(B2,0)),"INVALID_AMOUNT",
      IFERROR(VLOOKUP(B2,Rules!$A$2:$B$5,2,TRUE),"NO_RULE")))
```

`IFERROR` ở đây chỉ thay **lỗi tra cứu** bằng nhãn điều tra; **nó không bắt được trường hợp tra cứu trả một tỷ lệ sai do bảng ngưỡng chưa sắp xếp**. Kiểm tra bảng `Rules` phải được thực hiện riêng.

### 5.1. `TRUE` không phải `FALSE`

| Công thức khi `B2 = 750000` | Kết quả | Có đúng chính sách? |
|---|---|---|
| `VLOOKUP(B2,Rules!$A$2:$B$5,2,TRUE)` | **3%** | **Đúng**: chọn bậc 500.000. |
| `VLOOKUP(B2,Rules!$A$2:$B$5,2,FALSE)` | `#N/A` | **Không phù hợp**: chỉ tìm đúng giá trị 750.000 trong cột ngưỡng. |
| `XLOOKUP(B2,Rules!$A$2:$A$5,Rules!$B$2:$B$5)` | `#N/A` | **Không phù hợp**: mặc định chỉ tìm chính xác. |
| `XLOOKUP(B2,Rules!$A$2:$A$5,Rules!$B$2:$B$5,"NO_RULE",-1)` | **3%** | **Đúng**: chính xác hoặc ngưỡng dưới gần nhất. |

Chú ý `VLOOKUP` nếu **bỏ hẳn đối số cuối** thì mặc định là gần đúng (`TRUE`), nhưng trong báo cáo nghiệp vụ luôn nên **ghi `TRUE` hoặc `FALSE` tường minh** để tránh hiểu nhầm.

### 5.2. `INDEX` + `MATCH` là cách thay thế

Trên bảng ngưỡng **đã sắp tăng dần**, công thức tương đương:

```excel
=INDEX(Rules!$B$2:$B$5,MATCH(B2,Rules!$A$2:$A$5,1))
```

`MATCH(...,1)` chọn vị trí của ngưỡng **lớn nhất không vượt** `B2`, với giả định dãy ngưỡng sắp tăng dần. Nó cũng cần xử lý dữ liệu đầu vào và giá trị dưới ngưỡng nhỏ nhất như công thức `VLOOKUP`. Nếu dùng `XMATCH`, `match_mode=-1` mang ý nghĩa **khớp chính xác hoặc nhỏ hơn gần nhất**; phân biệt rõ với `MATCH` cũ có mã `1` cho tra cứu gần đúng dạng này.

## 6. Kiểm tra ngay tại ranh giới: `T−1`, `T`, `T+1`

Phần lớn lỗi về bậc xuất hiện khi một phép so sánh `>` bị viết thay cho `>=`, hoặc công thức tra cứu chọn bậc cao hơn khi số tiền chưa đạt ngưỡng. Với dữ liệu VND **nguyên** trong ví dụ, kiểm thử mỗi ngưỡng `T` bằng ba điểm:

1. **`T−1`**: đúng một đồng **dưới** ngưỡng, phải thuộc bậc cũ.
2. **`T`**: đúng **bằng** ngưỡng, phải thuộc **bậc mới**.
3. **`T+1`**: đúng một đồng **trên** ngưỡng, vẫn thuộc bậc mới.

| Ngưỡng đang kiểm tra | Số tiền thử, VND | Tỷ lệ kỳ vọng | Lý do |
|---|---:|---:|---|
| 500.000 | **499.999** (`T−1`) | **0%** | Chưa đạt 500.000. |
| 500.000 | **500.000** (`T`) | **3%** | Bắt đầu bậc 3%. |
| 500.000 | **500.001** (`T+1`) | **3%** | Vẫn trong bậc 3%. |
| 1.000.000 | **999.999** (`T−1`) | **3%** | Chưa đạt 1.000.000. |
| 1.000.000 | **1.000.000** (`T`) | **5%** | Bắt đầu bậc 5%. |
| 1.000.000 | **1.000.001** (`T+1`) | **5%** | Vẫn trong bậc 5%. |
| 2.000.000 | **1.999.999** (`T−1`) | **5%** | Chưa đạt 2.000.000. |
| 2.000.000 | **2.000.000** (`T`) | **8%** | Bắt đầu bậc 8%. |
| 2.000.000 | **2.000.001** (`T+1`) | **8%** | Vẫn trong bậc 8%. |

Ngưỡng **0** là trường hợp đặc biệt: `0` hợp lệ và nhận 0%, còn `−1` phải trả `INVALID_AMOUNT` theo hợp đồng. Kiểm thử thêm một giá trị **bất kỳ giữa bậc** như `750.000` → 3%, và giá trị **trên ngưỡng cuối** như `2.500.000` → 8%.

### 6.1. Tạo bảng `Tests` để chạy kiểm thử tự động

Tạo worksheet `Tests`:

| Cột | Nội dung | Ví dụ |
|---|---|---|
| A — `test_id` | Mã phép thử | `B500_LOWER`, `B500_EXACT`, `B500_UPPER`. |
| B — `test_amount` | Số tiền thử, VND | `499999`, `500000`, `500001`. |
| C — `expected_rate` | Mức do **hợp đồng nghiệp vụ** xác nhận | `0%`, `3%`, `3%`. |
| D — `actual_rate` | Kết quả công thức tra cứu | `XLOOKUP` hoặc `VLOOKUP`. |
| E — `test_result` | `PASS`/`FAIL` | So sánh C với D. |

Đặt tại `Tests!D2`:

```excel
=XLOOKUP(B2,Rules!$A$2:$A$5,Rules!$B$2:$B$5,"NO_RULE",-1)
```

Và `Tests!E2`:

```excel
=IF(AND(ISNUMBER(C2),ISNUMBER(D2)),
   IF(ABS(C2-D2)<0.000000001,"PASS","FAIL"),"FAIL")
```

Kéo xuống cho các ca thử **giá trị hợp lệ** trong bảng ranh giới. Kỳ vọng **9/9 PASS** cho ba ngưỡng dương, cộng các ca giá trị giữa bậc nếu có. Với kiểm thử âm/trống/văn bản, dùng **công thức tra cứu có kiểm tra hợp lệ** ở mục 4.1 và so sánh nhãn `INVALID_AMOUNT` thay vì đưa thẳng dữ liệu sai vào `XLOOKUP` không bảo vệ.

Không tự tạo cột `expected_rate` bằng **cùng một công thức tra cứu** đang được kiểm thử. Làm như thế có thể cho `PASS` hàng loạt ngay cả khi logic sai. Đáp án cần lấy **độc lập từ bảng quy tắc và ranh giới đã phê duyệt**.

### 6.2. Vì sao phải kiểm tra thêm tiền chiết khấu?

Chỉ kiểm tra tỷ lệ là cần thiết nhưng chưa đủ. Tại mức **999.999**, tỷ lệ là **3%** và số tiền chiết khấu sau làm tròn là **30.000**; tại **1.000.000**, tỷ lệ là **5%**, số tiền chiết khấu là **50.000**. Nếu công thức làm tròn hoặc đơn vị bị sai, tỷ lệ đúng mà tiền giảm vẫn sai.

Nên có **hai lớp kiểm thử**: (a) **bậc** có đúng tại `T−1/T/T+1` không; (b) **tiền chiết khấu và tiền phải trả** có đúng khi dùng bậc đó không.

## 7. Tính tiền chiết khấu và tiền phải trả

Sau khi có tỷ lệ ở `Orders!C2:C13`, đặt công thức tại `Orders!D2`:

```excel
=IF(ISNUMBER(C2),ROUND(B2*C2,0),"")
```

Và `Orders!E2`:

```excel
=IF(ISNUMBER(D2),B2-D2,"")
```

Sao chép tới dòng **13**. `ROUND(...,0)` trong ví dụ làm tròn **tới đồng nguyên** cho mỗi đơn trước khi cộng tổng; việc làm tròn **mỗi đơn** có thể khác làm tròn **sau khi cộng toàn kỳ**. Không thay đổi thứ tự nếu chính sách nghiệp vụ đã chọn cách làm tròn theo đơn.

| Đơn | Giá trị trước CK | Tỷ lệ | Chiết khấu sau ROUND | Phải trả |
|---|---:|---:|---:|---:|
| O01 | 0 | 0% | 0 | 0 |
| O02 | 499.999 | 0% | 0 | 499.999 |
| O03 | 500.000 | 3% | 15.000 | 485.000 |
| O04 | 500.001 | 3% | 15.000 | 485.001 |
| O05 | 750.000 | 3% | 22.500 | 727.500 |
| O06 | 999.999 | 3% | 30.000 | 969.999 |
| O07 | 1.000.000 | 5% | 50.000 | 950.000 |
| O08 | 1.000.001 | 5% | 50.000 | 950.001 |
| O09 | 1.500.000 | 5% | 75.000 | 1.425.000 |
| O10 | 1.999.999 | 5% | 100.000 | 1.899.999 |
| O11 | 2.000.000 | 8% | 160.000 | 1.840.000 |
| O12 | 2.000.001 | 8% | 160.000 | 1.840.001 |
| **Tổng** | **12.750.000** | **Không cộng tỷ lệ** | **677.500** | **12.072.500** |

Kiểm tra tổng tại `Orders!B14`, `D14`, `E14` sau khi đặt **dòng tổng nằm ngoài** các vùng dữ liệu `B2:B13`, `D2:D13`, `E2:E13`:

```excel
B14: =SUM(B2:B13)
D14: =SUM(D2:D13)
E14: =SUM(E2:E13)
```

Và phép đối soát:

```excel
=B14-D14-E14
```

Kỳ vọng **0 VND**. Có thể dùng `=SUMPRODUCT(--(ABS(B2:B13-D2:D13-E2:E13)>0))` để đếm số đơn có sai lệch giữa tiền gốc, chiết khấu và tiền phải trả, nhưng chỉ dùng khi các cột đều là **số hợp lệ**; nếu có dòng lỗi/thiếu, hãy **chặn phát hành và đánh dấu lỗi**, không cho các ô trống được ngầm coi là 0 rồi kết luận đối soát PASS.

### 7.1. Cảnh báo về “bước nhảy” tại ngưỡng

Vì **tỷ lệ mới áp trên toàn bộ đơn**, tiền phải trả có thể **giảm khi giá trị đơn vừa tăng 1 đồng qua ngưỡng**:

- `999.999` nhận 3% → chiết khấu 30.000 → phải trả **969.999**.
- `1.000.000` nhận 5% → chiết khấu 50.000 → phải trả **950.000**.
- Giá trị trước chiết khấu tăng 1 đồng, nhưng số phải trả **giảm 19.999 đồng**.

Tương tự, `1.999.999` → phải trả **1.899.999**, còn `2.000.000` → phải trả **1.840.000**; chênh tiền phải trả **−59.999 đồng**. Đây là hệ quả **toán học của chính sách bậc toàn đơn**, không nhất thiết là lỗi tra cứu. Nếu doanh nghiệp không muốn hiện tượng này, chủ sở hữu phải xem xét **thiết kế chính sách**, không sửa ngầm công thức Excel thành một phép tra cứu khác.

## 8. Kiểm soát lỗi dữ liệu và tính toàn vẹn của bảng ngưỡng

### 8.1. Kiểm tra ngưỡng tăng nghiêm ngặt

Trên `Rules`, có thể đặt ở `C3` rồi kéo tới `C5`:

```excel
=IF(AND(ISNUMBER(A3),ISNUMBER(A2),A3>A2),"OK","CHECK_THRESHOLD")
```

Điều kiện `A3>A2` bắt lỗi **bị sắp sai** hoặc **ngưỡng trùng nhau** giữa các dòng liền kề. Ngoài ra phải kiểm tra `A2=0`, tất cả ngưỡng là số nguyên không âm và mọi mức `discount_rate` là số trong khoảng được phê duyệt, ví dụ `0%–100%` theo chính sách. Đừng dựa vào hình thức ô đã được định dạng phần trăm mà bỏ qua kiểu dữ liệu thật.

Một phép kiểm tra đơn giản với bảng đang có bốn dòng:

```excel
=AND(Rules!A2=0,COUNT(Rules!A2:A5)=4,
     Rules!A3>Rules!A2,Rules!A4>Rules!A3,Rules!A5>Rules!A4)
```

Trả `TRUE` mới cho phép tiếp tục; trong workbook thực tế, nên đưa trạng thái kiểm tra này vào một ô **Data Quality** rõ ràng và báo lỗi nếu bảng ngưỡng mở rộng nhưng công thức kiểm tra chưa được cập nhật.

### 8.2. Những lỗi điển hình của bảng dữ liệu

| Lỗi | Hậu quả có thể xảy ra | Cách kiểm soát |
|---|---|---|
| **Bảng ngưỡng không tăng dần** | `VLOOKUP(TRUE)` trả bậc sai không nhất thiết báo lỗi. | Sắp xếp, kiểm tra nghiêm ngặt và thử ranh giới. |
| **Có hai dòng ngưỡng 500.000** | Bậc không xác định nếu hai tỷ lệ khác nhau. | Khóa ngưỡng duy nhất theo phiên bản/nhóm quy tắc. |
| **Thiếu ngưỡng 0** | Số tiền dưới 500.000 có thể trả `#N/A`. | Có bậc cơ sở 0% từ mức 0 nếu hợp đồng quy định. |
| **Cột ngưỡng chứa chuỗi `'500000'`** | So khớp giữa số và chữ có thể không như mong đợi. | Dùng `ISNUMBER`, chuẩn hóa kiểu đầu vào và bảng quy tắc. |
| **Số âm/ô trống** | Có thể bị tra nhầm thành mức 0 hoặc sinh lỗi. | Kiểm tra hợp lệ trước khi tra cứu, báo `INVALID_AMOUNT`. |
| **Nhập `3` thay vì `3%`** | Chiết khấu 300% thay vì 3%. | Kiểm tra miền giá trị và định dạng tỷ lệ thật. |
| **Ngưỡng tính theo nghìn VND nhưng đơn theo VND** | Chọn bậc 8% cho gần như mọi đơn. | Dùng cùng đơn vị, tên trường và điều kiện đối soát. |
| **Quên `$` trong địa chỉ bảng ngưỡng** | Kéo công thức làm trượt khoảng tham chiếu. | Dùng tham chiếu tuyệt đối hoặc Excel Table. |
| **Thay quy tắc mới lên bảng cũ** | Đơn lịch sử bị tính lại bằng chính sách hiện tại. | Lưu phiên bản, ngày hiệu lực và snapshot đã công bố. |
| **Làm tròn trước khi xét ngưỡng** | `499999,6` bị làm tròn lên 500.000 và đổi bậc. | Quy định thời điểm/đơn vị làm tròn; kiểm tra giá trị xét ngưỡng trước. |
| **Tham chiếu dòng tổng trong công thức** | Tổng tiền chiết khấu bị tính lặp. | Giữ dữ liệu nguồn và dòng tổng tách biệt. |

### 8.3. Giá trị sát ngưỡng ở định dạng số thực

Excel lưu nhiều số dưới dạng **số chấm động**. Nếu nguồn có giá trị phần lẻ VND hoặc kết quả tính nhiều bước, số hiển thị `500.000` có thể thực chất là `499999,999...` hoặc `500000,000...`. Việc định dạng ô chỉ che phần thập phân, **không thay giá trị dùng để tra cứu**.

Trong bài này, hợp đồng quy định đầu vào là **VND nguyên**, nên cần **chuẩn hóa thành số nguyên theo quy tắc nghiệp vụ trước khi so ngưỡng**. Không tùy tiện dùng `ROUND(B2,0)` làm đầu vào tra cứu mà không có phê duyệt: khi số gốc 499.999,6, làm tròn trước có thể đẩy đơn lên bậc 3% mặc dù số chưa tròn chưa đạt 500.000. Việc cho phép phần lẻ hoặc quy đổi tiền tệ phải có chính sách riêng.

Với số quá lớn, Excel có giới hạn **15 chữ số có nghĩa**; không dùng tra cứu số tiền và khóa định danh siêu dài như số thực khi độ chính xác tuyệt đối ở mức đồng là bắt buộc. Nên quản trị bằng kiểu số thích hợp ở hệ thống nguồn/Power Query/warehouse và đối soát lại.

## 9. Thực hành bằng Excel Table để tránh lỗi khi thêm bậc

Khi bảng quy tắc có thể mở rộng, hãy chuyển `Rules!A1:B5` thành **Excel Table** (Insert → Table), đặt tên `DiscountRules`. Chuyển `Orders!A1:E13` thành Table tên `OrdersData`, với các cột đúng tên đã khai báo.

Ví dụ công thức tra cứu bằng **structured references** trong `OrdersData[discount_rate]`:

```excel
=XLOOKUP([@eligible_amount_vnd],
         DiscountRules[min_amount_vnd],
         DiscountRules[discount_rate],
         "NO_RULE",-1)
```

Và cột tiền chiết khấu:

```excel
=IF(ISNUMBER([@discount_rate]),
    ROUND([@eligible_amount_vnd]*[@discount_rate],0),"")
```

Table giúp công thức/mảng ngưỡng **mở rộng khi thêm dòng**. Tuy nhiên, **Table không tự bảo đảm bảng ngưỡng được sắp đúng**; nếu dùng `VLOOKUP(TRUE)` hoặc `MATCH(...,1)`, sau khi thêm bậc mới cần **sắp xếp lại theo ngưỡng dưới** và chạy kiểm tra nghiêm ngặt. Bảng Table cũng không thay thế quản trị phiên bản quy tắc hoặc quyền sửa dữ liệu.

### 9.1. Ai được quyền sửa chính sách?

Các ngưỡng và tỷ lệ nên nằm trong **bảng quy tắc có người sở hữu**, không hard-code rải rác ở từng trang của workbook. Quy trình thay đổi có thể gồm: yêu cầu thay đổi → xác nhận biên khoảng/tác động tài chính → kiểm thử ranh giới → phê duyệt → công bố phiên bản mới. Người dùng báo cáo có thể **tra cứu** nhưng không nhất thiết có quyền sửa bảng ngưỡng.

Đặt thông tin **phiên bản chính sách, ngày hiệu lực, người phê duyệt và thời điểm chốt dữ liệu** gần báo cáo đối soát để khi số doanh thu thay đổi có thể tìm đúng nguyên nhân.

## 10. Phân biệt chiết khấu “toàn đơn” với “lũy tiến từng phần”

Đây là lỗi nghiệp vụ rất phổ biến. Bảng ngưỡng mục 1 được định nghĩa là **một mức duy nhất áp cho toàn bộ đơn**. Với đơn **1.500.000 VND**, tỷ lệ được tra là **5%**, nên:

\[
\text{Chiết khấu toàn đơn}=1{,}500{,}000\times5\%=75{,}000\ \text{VND}.
\]

Nếu chính sách **khác** quy định chiết khấu **lũy tiến theo từng phần tiền** với chính các mức 0%, 3%, 5%, 8%, thì với đơn 1.500.000 VND:

| Phần giá trị của đơn | Tỷ lệ lũy tiến | Chiết khấu phần đó |
|---|---:|---:|
| 0 đến 500.000 | 0% | 0 |
| Trên 500.000 đến 1.000.000 (500.000) | 3% | 15.000 |
| Trên 1.000.000 đến 1.500.000 (500.000) | 5% | 25.000 |
| **Tổng lũy tiến** | — | **40.000 VND** |

Vậy **75.000 VND** và **40.000 VND** có thể đều đúng, nhưng thuộc **hai chính sách khác nhau**. Chỉ dùng `XLOOKUP(...,-1)` để tìm **một mức** rồi nhân với **toàn bộ số tiền** sẽ **không thực hiện công thức lũy tiến**. Muốn tính lũy tiến phải áp tỷ lệ cho **từng phần giá trị** nằm giữa các ngưỡng, hoặc dùng bảng/quy trình tính phù hợp rồi đối soát từng phần.

Nếu yêu cầu nghiệp vụ dùng các từ “chiết khấu bậc thang”, “lũy tiến”, “tăng theo doanh số” nhưng không nói **áp tỷ lệ lên phần vượt ngưỡng hay toàn đơn**, phải làm rõ **trước khi lập công thức**. Tại ranh giới, sai cơ chế có thể dẫn đến điều chỉnh chiết khấu và giá sau giảm rất lớn.

## 11. Quy tắc thay đổi theo ngày, nhóm khách hoặc kênh bán

Ở bài tập cơ bản, một bảng `Rules` áp cho mọi đơn. Trong thực tế, có thể xuất hiện:

- Khách hàng `VIP` và `STANDARD` dùng **các bảng ngưỡng khác nhau**.
- Chính sách từ **01/08/2026** thay cho chính sách cũ của tháng 7.
- Kênh `web` có chương trình riêng với kênh `store`.
- Khuyến mãi có mã ưu tiên, giới hạn trần chiết khấu hoặc điều kiện loại hàng.

Lúc này, khóa quy tắc có thể gồm `(rule_version, customer_segment, channel, effective_from, min_amount_vnd)` cùng quy tắc hết hạn; không thể chỉ tra theo số tiền trên **mọi dòng của bảng chung** vì dễ chọn ngưỡng của nhóm khác.

Một quy trình an toàn là **xác định đúng phiên bản và tập quy tắc có hiệu lực trước**, sau đó tra ngưỡng trong **tập đã chọn**. Cần kiểm tra không có hai phiên bản chồng hiệu lực cho cùng phân khúc/kênh, đồng thời lưu **rule_id/rule_version** đã áp lên đơn để hỗ trợ kiểm toán.

```mermaid
flowchart TD
    A[Đơn hàng + thời điểm + nhóm khách/kênh] --> B{Đầu vào hợp lệ?}
    B -- Không --> X[INVALID_AMOUNT / cách ly]
    B -- Có --> C[Chọn phiên bản quy tắc có hiệu lực]
    C --> D{Tập ngưỡng đầy đủ, hợp lệ?}
    D -- Không --> Y[NO_RULE / chặn công bố]
    D -- Có --> E[Tra ngưỡng dưới lớn nhất không vượt số tiền]
    E --> F[Tính tỷ lệ, chiết khấu, phải trả]
    F --> G[Kiểm thử ranh giới và đối soát]
    G --> H[Báo cáo BI / Excel / Power BI / Tableau / Looker]
```

Với lịch sử báo cáo, “giá trị doanh thu sau giảm” phải thống nhất **chiết khấu đã ghi nhận theo đơn lúc bán** hay **chiết khấu mô phỏng lại bằng quy tắc hiện hành**. Hai góc nhìn này không được đặt chung tên chỉ số mà thiếu mô tả.

## 12. Đối soát chiết khấu và KPI báo cáo

Trong ví dụ, các kết quả theo **bậc áp dụng** là:

| Bậc chiết khấu | Các đơn | Số đơn | Tổng giá trị trước CK | Tổng chiết khấu |
|---|---|---:|---:|---:|
| 0% | O01, O02 | 2 | 499.999 | 0 |
| 3% | O03–O06 | 4 | 2.750.000 | 82.500 |
| 5% | O07–O10 | 4 | 5.500.000 | 275.000 |
| 8% | O11, O12 | 2 | 4.000.001 | 320.000 |
| **Tổng** | **12 đơn** | **12** | **12.750.000** | **677.500** |

Chú ý: tổng tiền chiết khấu theo nhóm là **tổng các giá trị đã làm tròn trên từng đơn**. Nếu chỉ lấy tổng giá trị của bậc nhân tỷ lệ rồi làm tròn một lần, có thể ra kết quả khác trong các bộ dữ liệu thực; đừng lấy hai phép tính khác chính sách để khẳng định có lỗi.

### 12.1. Kiểm tra số đơn và từng dòng

Với cấu trúc bài thực hành, có thể đặt các công thức kiểm tra ngoài bảng `Orders`:

```excel
=COUNTA(Orders!$A$2:$A$13)
```

Kỳ vọng **12** mã đơn, nhưng `COUNTA` không tự bảo đảm mã không trùng. Nếu kiểm tra duy nhất bằng các hàm hiện đại, có thể dùng `=ROWS(UNIQUE(Orders!$A$2:$A$13))` sau khi đã xác minh không có ô trống; kết quả mong đợi **12**. Trong Excel không hỗ trợ `UNIQUE`, có thể dùng cột phụ `=COUNTIF($A$2:$A$13,A2)` và kiểm tra mỗi mã có số lần xuất hiện **1**.

Phép đối soát toàn bảng:

\[
12{,}750{,}000-677{,}500=12{,}072{,}500\ \text{VND}.
\]

Và với từng dòng:

\[
\text{eligible\_amount} - \text{discount\_amount} = \text{payable}.
\]

Nếu có dòng bị `INVALID_AMOUNT` hoặc `NO_RULE`, cần đếm riêng và **chặn hoặc gắn trạng thái báo cáo chưa hoàn chỉnh** theo chính sách; không để công thức trả chuỗi trống rồi cho `SUM` cộng những dòng còn lại và tuyên bố “đã đối soát toàn bộ 12 đơn”.

### 12.2. Chênh lệch cần kiểm tra trước khi kết luận

Nếu tổng chiết khấu không khớp với hệ thống bán hàng, hãy kiểm tra theo thứ tự:

1. **Tập đơn:** có đúng 12 `order_id` khác nhau và đúng kỳ báo cáo không?
2. **Đơn vị tiền:** hai phía đều là VND nguyên hay một bên dùng nghìn VND?
3. **Giá trị xét ngưỡng:** trước chiết khấu, không lẫn phí/thuế, không bị nhân dòng khi nối hàng hóa?
4. **Bảng ngưỡng:** đầy đủ, tăng dần, không trùng, đúng phiên bản và đúng ranh giới `≥`/`<`?
5. **Chế độ tra cứu:** `XLOOKUP` dùng `-1`, `VLOOKUP` dùng `TRUE`, có tham chiếu cố định?
6. **Làm tròn:** theo từng đơn hay toàn kỳ, số chữ số thập phân, đơn vị tiền tệ?
7. **Loại chiết khấu:** toàn đơn hay lũy tiến, có mã giảm giá hoặc trần chiết khấu khác?
8. **Dữ liệu đã ghi nhận:** đơn điều chỉnh/hoàn/hủy có thay đổi số tiền sau khi áp quy tắc không?

Đừng sửa một tỷ lệ tại ô kết quả để khớp báo cáo. Phải giải thích chênh lệch qua **dữ liệu nguồn, phiên bản quy tắc hoặc logic nghiệp vụ** và tái tính nhất quán.

## 13. Kết nối với Excel, Power BI, Tableau và Looker

### 13.1. Excel và Power Query

Trong Excel, bảng `DiscountRules` cùng công thức `XLOOKUP` giúp người phân tích kiểm tra ngưỡng nhanh. Khi dữ liệu nhiều hoặc đến từ nhiều file, có thể chuẩn hóa kiểu số, kiểm tra ràng buộc và lấy đúng phiên bản trong **Power Query** trước khi nạp bảng. Không tự động dùng thao tác *Merge* theo điều kiện bằng khóa ngưỡng **chính xác** rồi kỳ vọng các giá trị giữa hai ngưỡng có kết quả: bài toán là **interval/threshold lookup**, không phải nối bằng (`amount = min_amount`).

### 13.2. Power BI

Power BI có thể lưu bảng quy tắc riêng, nhưng quan hệ bằng nhau giữa fact đơn và ngưỡng dưới **không tự thực hiện tra cứu gần đúng**. Cần tính ngưỡng ở bước ETL/Power Query, SQL hoặc biểu thức phù hợp, sau đó lưu **tỷ lệ và `rule_version` đã gán** cho từng đơn. Measure tổng chiết khấu nên cộng **tiền chiết khấu từng đơn đã tính đúng**, không lấy `SUM(amount) × một tỷ lệ chung` khi nhiều bậc cùng tồn tại.

### 13.3. Tableau và Looker

Tableau và Looker có thể hiển thị báo cáo theo nhóm chiết khấu, nhưng quy tắc ghép khoảng nên được quản trị nhất quán trong nguồn/mô hình ngữ nghĩa. Không tự thêm một phép join `amount = threshold` khiến các đơn 750.000 hay 1.500.000 thành `NULL` hoặc biến mất; không định nghĩa một bộ `IF` khác nhau ở mỗi workbook/Explore mà không kiểm thử ranh giới.

Với cả bốn công cụ, các trường nghiệp vụ nên mang tên có nghĩa: `eligible_amount_vnd`, `applied_discount_rate`, `discount_amount_vnd`, `payable_vnd`, `discount_rule_version`, `order_date`, `data_as_of`. Khi nhìn thấy **đơn 1.000.000 VND nhận 5%**, người quản lý phải truy được **quy tắc ngưỡng dưới bao gồm 1.000.000** chứ không chỉ một con số tổng.

## 14. Bài tập thực hành

Dùng **đúng bảng `Rules` và 12 đơn ở mục 2–3** (đơn vị VND nguyên, chiết khấu toàn bộ đơn, làm tròn chiết khấu theo từng đơn). Tự giải trước khi mở đáp án.

1. Vì sao `VLOOKUP(...,FALSE)` không tìm được tỷ lệ của một đơn 750.000 VND? Phải dùng `VLOOKUP` thế nào khi bảng ngưỡng đã sắp tăng dần?
2. Hãy viết `XLOOKUP` với `match_mode` phù hợp cho `Orders!B2`, dùng `Rules!A2:A5` và `Rules!B2:B5`. Mức `500.000` và `1.000.000` phải nhận tỷ lệ bao nhiêu?
3. Dùng quy tắc `T−1/T/T+1`, cho biết tỷ lệ của **999.999**, **1.000.000**, **1.000.001**, **1.999.999**, **2.000.000**, **2.000.001** VND.
4. Tính tiền chiết khấu và tiền phải trả của **O06 (999.999)** và **O07 (1.000.000)**. Vì sao đơn có số tiền trước giảm lớn hơn lại có thể trả ít hơn?
5. Tính tổng giá trị trước giảm, tổng chiết khấu và tiền phải trả của cả 12 đơn. Viết phép đối soát để kết quả bằng 0.
6. Giả sử vô tình đổi vị trí hai dòng ngưỡng **500.000** và **1.000.000** trong `Rules`. Điều gì nguy hiểm khi dùng `VLOOKUP(TRUE)`? Nêu một cách phát hiện trước khi công bố.
7. Nếu `Orders!B2` chứa chuỗi văn bản `"500000"`, hoặc số `−10`, công thức của mục 4.1 cần trả trạng thái nào? Vì sao không được mặc định 0%?
8. Với đơn **1.500.000**, tính chiết khấu của chính sách **toàn đơn** và của chính sách **lũy tiến từng phần**. Hai giá trị bằng nhau không?
9. Một chính sách mới bắt đầu ngày 01/08/2026, tăng ngưỡng 5% từ 1 triệu lên 1,2 triệu. Có nên sửa `Rules` hiện tại rồi tính lại tất cả đơn của tháng 7 không? Cần bổ sung thuộc tính gì?
10. Nếu bảng Excel có một đơn được nhân thành ba dòng do nối với ba mặt hàng, rồi áp chiết khấu theo **giá trị từng dòng**, có thể sai như thế nào so với quy tắc dựa trên **tổng đơn**?

### Đáp án tự đối chiếu

1. `FALSE` yêu cầu ngưỡng **khớp chính xác**, trong khi 750.000 không nằm ở cột `min_amount`. Dùng `=VLOOKUP(750000,Rules!$A$2:$B$5,2,TRUE)` trả **3%**, với điều kiện ngưỡng được sắp tăng dần.
2. `=XLOOKUP(B2,Rules!$A$2:$A$5,Rules!$B$2:$B$5,"NO_RULE",-1)`. **500.000 → 3%** và **1.000.000 → 5%** vì ngưỡng dưới được bao gồm.
3. Theo thứ tự: **3%**, **5%**, **5%**, **5%**, **8%**, **8%**.
4. O06: `ROUND(999999×3%,0)=30.000`, phải trả **969.999**. O07: `1.000.000×5%=50.000`, phải trả **950.000**. Chính sách một tỷ lệ áp toàn đơn tạo **bước nhảy chiết khấu** tại ngưỡng.
5. Giá trị trước chiết khấu **12.750.000**, chiết khấu **677.500**, phải trả **12.072.500** VND; `12.750.000−677.500−12.072.500=0`.
6. `VLOOKUP(TRUE)` **cần cột tra cứu tăng dần**; nếu sai thứ tự có thể trả tỷ lệ sai một cách âm thầm. Dùng kiểm tra `A3>A2`, `A4>A3`, `A5>A4` và các bài thử `T−1/T/T+1`.
7. `INVALID_AMOUNT` vì đầu vào không phải số hợp lệ theo hợp đồng hoặc là số âm. Gán 0% sẽ che lỗi nguồn và làm sai doanh số sau giảm.
8. Toàn đơn: **75.000 VND**. Lũy tiến: `0 + 500000×3% + 500000×5% = 40.000 VND`. Khác nhau vì công thức và đối tượng áp tỷ lệ khác nhau.
9. **Không.** Cần giữ `rule_version`, `effective_from`/`effective_to`, ngày đơn và cách tra quy tắc có hiệu lực. Tháng 7 phải giữ đúng chính sách tại thời điểm đã áp, trừ khi có quy trình điều chỉnh hồi tố được duyệt.
10. Quy tắc yêu cầu **xác định bậc theo tổng đơn trước giảm**. Tra bậc trên từng dòng hàng có thể chọn bậc thấp hơn và gây tổng chiết khấu sai; nếu lặp lại **toàn bộ** tiền giảm của đơn trên mỗi dòng lại có thể **nhân chiết khấu**. Cần tính theo đơn, sau đó phân bổ xuống dòng nếu nghiệp vụ yêu cầu và kiểm tra tổng phân bổ bằng tổng chiết khấu đơn.

## 15. Checklist kiểm thử trước khi công bố quy tắc chiết khấu

| Nội dung | Câu hỏi kiểm tra |
|---|---|
| **Loại chính sách** | Áp một tỷ lệ cho **toàn đơn** hay lũy tiến trên **từng phần vượt ngưỡng**? |
| **Đơn vị và grain** | Số tiền là VND/nghìn VND, trước hay sau chiết khấu, một dòng/đơn hay dòng hàng? |
| **Biên khoảng** | Dấu `≥` tại ngưỡng dưới và `<` tại ngưỡng trên có được mô tả rõ? |
| **Bảng ngưỡng** | Bắt đầu đúng mốc hợp lệ, ngưỡng tăng nghiêm ngặt, không trùng, đúng kiểu số? |
| **Chế độ tra cứu** | `XLOOKUP` dùng `-1`; `VLOOKUP` dùng `TRUE` với bảng ngưỡng đã sắp tăng? |
| **Khóa cố định** | Vùng ngưỡng được `$` cố định hoặc dùng structured reference khi sao chép? |
| **Kiểm thử ranh giới** | `T−1`, `T`, `T+1` của mọi ngưỡng đã PASS độc lập? |
| **Giá trị lỗi** | Trống, text, âm, phần lẻ VND, dưới ngưỡng thấp nhất được gắn trạng thái thay vì gán 0%? |
| **Làm tròn** | Làm tròn theo đơn hay cuối kỳ, theo bao nhiêu chữ số? |
| **Đối soát** | Tổng trước giảm − tổng chiết khấu = tổng phải trả; không còn đơn lỗi chưa xử lý? |
| **Hiệu lực phiên bản** | Ngày đơn, phiên bản chính sách, nhóm khách/kênh và chủ sở hữu đã rõ? |
| **Báo cáo BI** | Excel, Power BI, Tableau và Looker cho cùng bậc, cùng đơn vị và cùng kết quả đối soát? |

**Ghi nhớ:** Tra cứu ngưỡng chiết khấu là bài toán tìm **mốc dưới lớn nhất không vượt giá trị xét ngưỡng**, khi chính sách định nghĩa **mốc dưới được bao gồm**. `XLOOKUP(...,-1)` và `VLOOKUP(...,TRUE)` giải được bài toán này nếu đầu vào và bảng quy tắc hợp lệ; riêng `VLOOKUP` yêu cầu dãy ngưỡng tăng dần. Kiểm tra **ngay tại `T−1`, `T`, `T+1`**, quản trị phiên bản quy tắc và đối soát tiền từng đơn là những bước không thể bỏ qua trước khi đưa chỉ số chiết khấu lên báo cáo phục vụ quyết định kinh doanh.
