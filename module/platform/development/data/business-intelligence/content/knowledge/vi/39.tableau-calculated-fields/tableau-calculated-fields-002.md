# Sửa lỗi trộn trường tổng hợp với trường chưa tổng hợp trong biểu thức

## 1. Nhận diện lỗi aggregate và non-aggregate

Khi tạo calculated field trong Tableau, bạn có thể gặp thông báo:

```text
Cannot mix aggregate and non-aggregate arguments with this function
```

Lỗi xuất hiện khi một biểu thức kết hợp giá trị đã được tổng hợp với giá trị chưa được tổng hợp trong cùng phép tính, trong khi Tableau không thể xác định một mức chi tiết nhất quán để đánh giá biểu thức.

Ví dụ:

```tableau
SUM([Sales]) / [Quantity]
```

`SUM([Sales])` là giá trị tổng hợp ở mức mark của view; `[Quantity]` là giá trị ở cấp dòng dữ liệu. Tableau không thể tự quyết định nên chia tổng doanh thu cho Quantity của dòng nào.

Để sửa đúng, trước tiên phải trả lời câu hỏi nghiệp vụ:

- Bạn muốn tính trên từng dòng dữ liệu rồi mới tổng hợp?
- Bạn muốn tính trực tiếp trên các tổng tại mức chi tiết của biểu đồ?
- Bạn muốn so sánh với một giá trị được tính ở mức chi tiết độc lập với view?

Ba mục tiêu này có thể dùng ba cách viết khác nhau. Chỉ thêm `SUM`, `AVG` hoặc `ATTR` cho hết lỗi mà không xác định ý nghĩa sẽ khiến số liệu sai dù công thức đã hợp lệ.

Bài này giải thích row-level calculation, aggregate calculation, view level of detail, cách dùng `ATTR`/`MIN`/`MAX`, conditional aggregation, LOD expression và table calculation. Ví dụ xuyên suốt dùng dữ liệu bán hàng nhỏ để người học tự kiểm tra kết quả.

Đây là bài thuộc chương **Trường tính toán Tableau** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt biểu thức ở cấp dòng với biểu thức tổng hợp ở cấp view.
2. Giải thích vì sao Tableau báo lỗi khi trộn hai mức tính toán.
3. Sửa biểu thức bằng cách giữ toàn bộ phép tính ở row level hoặc aggregate level.
4. Dùng conditional aggregation để lọc dòng trước khi tổng hợp.
5. Dùng `ATTR` khi một mark chỉ có một giá trị dimension phù hợp.
6. Chọn `MIN`/`MAX` theo ý nghĩa dữ liệu, không dùng tùy tiện để né lỗi.
7. Nhận biết cách LOD expression thay đổi mức chi tiết và tương tác với filter.
8. Dùng table calculation trên kết quả tổng hợp.
9. Kiểm tra kết quả tại nhiều mức chi tiết và grand total.

## 2. Tableau tính toán ở những mức nào?

Trong Tableau, một calculated field có thể được đánh giá ở cấp dòng dữ liệu hoặc ở cấp tổng hợp của view. Hai loại này khác nhau về thời điểm và phạm vi dữ liệu được tính.

### 2.1. Row-level calculation

Row-level calculation tham chiếu các trường chưa tổng hợp. Tableau đánh giá biểu thức cho từng dòng trong nguồn dữ liệu.

Ví dụ:

```tableau
[Profit] / [Sales]
```

Với mỗi giao dịch, Tableau chia Profit của dòng đó cho Sales của cùng dòng. Nếu lưu calculated field này với tên `[Row Margin]` và kéo vào view theo Region, Tableau vẫn phải chọn một phép tổng hợp cho measure này, ví dụ `AVG([Row Margin])` hoặc `SUM([Row Margin])`.

Hai phép tổng hợp trên có ý nghĩa khác nhau. Trung bình tỷ lệ biên lợi nhuận của từng dòng không giống biên lợi nhuận tính từ tổng lợi nhuận chia tổng doanh thu.

### 2.2. Aggregate calculation

Aggregate calculation dùng các hàm tổng hợp như `SUM`, `AVG`, `MIN`, `MAX`, `COUNT` hoặc `COUNTD`.

Ví dụ:

```tableau
SUM([Profit]) / SUM([Sales])
```

Biểu thức tính tổng Profit chia tổng Sales tại mức chi tiết hiện tại của view. Nếu view có Region, phép tính được thực hiện riêng cho mỗi Region; nếu view chỉ có một KPI tổng, phép tính được thực hiện cho toàn bộ phạm vi đang lọc.

Khi kéo một aggregate calculated field lên shelf, Tableau thường hiển thị tiền tố `AGG`, ví dụ `AGG(Profit Margin)`. Đây là nhãn giao diện cho biết calculated field đã chứa phép tổng hợp; `AGG` không phải hàm mà người dùng gõ vào công thức.

### 2.3. View level of detail

View level of detail (mức chi tiết của view) được quyết định bởi các dimension tham gia vào view, chẳng hạn:

- Rows và Columns.
- Pages.
- Marks card: Color, Size, Label, Detail và Path.

Ví dụ:

| Dimension trong view | Mỗi mark đại diện cho |
|---|---|
| Không có dimension | Toàn bộ tập dữ liệu đang lọc |
| Region | Một vùng |
| Region + Category | Một cặp vùng và danh mục |
| Region + Category + Order ID | Một đơn hàng trong một vùng và danh mục |

Aggregate calculation được tính tại mức chi tiết này. Khi thêm hoặc bỏ một dimension, số mark và phạm vi tổng hợp có thể thay đổi. Vì vậy, một công thức hợp lệ vẫn có thể cho kết quả khác khi view thay đổi.

## 3. Dữ liệu mẫu dùng xuyên suốt

Giả sử nguồn dữ liệu có grain một dòng cho mỗi đơn hàng:

| Order ID | Region | Sales | Profit | Quantity | Region Target |
|---|---|---:|---:|---:|---:|
| O-101 | East | 100 | 20 | 2 | 280 |
| O-102 | East | 200 | 50 | 4 | 280 |
| O-103 | West | 150 | 30 | 3 | 230 |
| O-104 | West | 50 | -10 | 1 | 230 |

Các giá trị tiền trong ví dụ dùng cùng một đơn vị giả định.

Kết quả chuẩn:

| Region | Tổng Sales | Tổng Profit | Tổng Quantity | Target vùng |
|---|---:|---:|---:|---:|
| East | 300 | 70 | 6 | 280 |
| West | 200 | 20 | 4 | 230 |
| **Tổng** | **500** | **90** | **10** | **510** |

Một số chỉ số:

- Revenue per unit toàn bộ: 500 / 10 = 50.
- Average order value: 500 / 4 = 125.
- Gross margin toàn bộ: 90 / 500 = 18%.
- Gross margin East: 70 / 300 = 23,33%.
- Gross margin West: 20 / 200 = 10%.

Row margin từng đơn lần lượt là 20%, 25%, 20% và -20%. Trung bình cộng của bốn tỷ lệ là 11,25%, khác với gross margin toàn bộ 18%. Đây là ví dụ quan trọng cho thấy chọn hàm tổng hợp sai có thể làm thay đổi ý nghĩa KPI.

## 4. Ví dụ lỗi: trộn tổng hợp và chưa tổng hợp

### 4.1. Chia tổng Sales cho Quantity chưa tổng hợp

Công thức không hợp lệ:

```tableau
SUM([Sales]) / [Quantity]
```

Vế trái là tổng Sales của mark. Vế phải là Quantity ở cấp dòng. Nếu mark đại diện cho Region East, có nhiều dòng với Quantity là 2 và 4; Tableau không có một Quantity duy nhất để dùng làm mẫu số.

Nếu mục tiêu là doanh thu trên mỗi đơn vị hàng, dùng:

```tableau
SUM([Sales]) / SUM([Quantity])
```

Kết quả toàn bộ là 500 / 10 = 50. East là 300 / 6 = 50; West là 200 / 4 = 50.

Nếu mục tiêu là doanh thu trên một đơn hàng, dùng:

```tableau
SUM([Sales]) / COUNTD([Order ID])
```

Kết quả toàn bộ là 500 / 4 = 125. Không dùng Quantity làm mẫu số cho chỉ số giá trị đơn trung bình.

### 4.2. So sánh dimension chưa tổng hợp với tổng Sales

Công thức không hợp lệ:

```tableau
IF [Region] = "East" THEN
    SUM([Sales])
END
```

Điều kiện `[Region] = "East"` là row-level, còn `SUM([Sales])` là aggregate. Có hai cách sửa tùy mục đích.

**Cách A — lọc từng dòng trước, rồi tổng hợp:**

```tableau
SUM(
    IF [Region] = "East" THEN
        [Sales]
    END
)
```

Đây là conditional aggregation. Điều kiện và Sales đều được đánh giá ở cấp dòng bên trong `SUM`. Nếu view không phân nhóm theo Region, tổng là 300; nếu view có Region, East nhận 300 và các vùng còn lại không có giá trị phù hợp.

**Cách B — kiểm tra Region của từng mark:**

```tableau
IF ATTR([Region]) = "East" THEN
    SUM([Sales])
END
```

Cách này phù hợp khi mỗi mark chỉ có đúng một Region. Nếu mark chứa nhiều Region, `ATTR([Region])` trả dấu `*` để biểu thị có nhiều giá trị, vì vậy điều kiện không còn đại diện cho một vùng cụ thể.

Không chọn cách B chỉ để hết lỗi nếu view đang tổng hợp nhiều Region trong một mark.

## 5. Ba chiến lược sửa lỗi

Khi Tableau báo lỗi, hãy xác định muốn tính ở cấp nào trước khi thay công thức.

### 5.1. Giữ phép tính ở row level

Nếu nghiệp vụ cần đánh giá từng dòng, hãy dùng các trường chưa tổng hợp trong toàn bộ biểu thức:

```tableau
IF [Sales] > 100 THEN
    [Profit]
ELSE
    0
END
```

Đặt tên ví dụ `[Profit on Large Orders]`. Khi kéo vào view, chọn phép tổng hợp phù hợp:

```tableau
SUM([Profit on Large Orders])
```

Cách này phù hợp với điều kiện theo giao dịch, ví dụ:

- Lợi nhuận của đơn có Sales trên 100.
- Doanh thu của đơn thuộc kênh Online.
- Đánh dấu đơn có số lượng lớn.

### 5.2. Giữ phép tính ở aggregate level

Nếu nghiệp vụ cần so sánh các tổng tại mức mark, hãy tổng hợp tất cả trường trước khi so sánh:

```tableau
IF SUM([Sales]) > 250 THEN
    SUM([Profit])
ELSE
    0
END
```

Biểu thức hợp lệ vì điều kiện và nhánh kết quả đều dùng giá trị aggregate (hằng số 0 được Tableau xử lý phù hợp trong biểu thức).

Nếu view ở cấp Region:

- East có Sales 300, vượt 250, kết quả trả Profit 70.
- West có Sales 200, không vượt 250, kết quả trả 0.

Đây là phép kiểm tra trên tổng của từng mark, không phải kiểm tra từng đơn hàng.

### 5.3. Đưa dimension về aggregate có chủ đích

Nếu mỗi mark chỉ có một giá trị Region, có thể dùng `ATTR`:

```tableau
IF ATTR([Region]) = "East" THEN
    SUM([Sales])
ELSE
    0
END
```

Nếu Region là dimension duy nhất trong mỗi mark, East trả 300 và West trả 0. Nếu view chỉ có một mark cho tất cả vùng, `ATTR([Region])` trả `*`; biểu thức không thể chọn riêng East.

Đây là lý do cần hiểu level of detail của view trước khi dùng `ATTR`.

## 6. Khi nào dùng ATTR, MIN hoặc MAX?

`ATTR(expression)` trả giá trị nếu tất cả các dòng trong mark có cùng một giá trị khác null; nếu có nhiều giá trị, Tableau hiển thị `*`. Null được bỏ qua trong phép kiểm tra này.

Ví dụ, `Region Target` được lặp lại trên từng đơn hàng nhưng có một giá trị duy nhất cho mỗi Region:

```tableau
IF SUM([Sales]) >= ATTR([Region Target]) THEN
    "Đạt kế hoạch"
ELSE
    "Chưa đạt"
END
```

Khi view có Region:

- East: 300 >= 280, trả “Đạt kế hoạch”.
- West: 200 < 230, trả “Chưa đạt”.

Ở grand total có cả East và West, `ATTR([Region Target])` có nhiều giá trị nên không thể đại diện cho tổng target. Không dùng `MIN([Region Target])` để thay thế một cách máy móc: MIN sẽ trả 230, làm tổng Sales 500 bị so với target của West và tạo kết luận sai.

Nếu cần tổng target 510, nên dùng bảng kế hoạch có grain một dòng cho mỗi kỳ-vùng, được mô hình hóa đúng với fact bán hàng, hoặc tạo phép tính LOD/relationship phù hợp để mỗi target chỉ được tính một lần. Không cộng target bị lặp trên từng đơn.

### 6.1. MIN và MAX không phải cách né lỗi

`MIN([Target])` hoặc `MAX([Target])` là aggregate calculation hợp lệ nếu câu hỏi nghiệp vụ thật sự cần giá trị nhỏ nhất/lớn nhất trong mark. Chúng cũng có thể phù hợp khi một target được lặp lại và ta đã xác nhận mọi dòng trong mark đều có cùng giá trị.

Không dùng MIN hoặc MAX nếu:

- Mark có nhiều target khác nhau.
- Bạn cần tổng target nhưng MIN/MAX chỉ trả một giá trị.
- Bạn chưa xác minh grain của bảng kế hoạch.

Hãy chọn phép tổng hợp dựa trên định nghĩa dữ liệu, không dựa trên việc công thức có hết báo lỗi hay không.

## 7. Conditional aggregation: điều kiện row-level bên trong hàm tổng hợp

Một mẫu rất hữu ích trong Tableau là đặt điều kiện cấp dòng bên trong hàm aggregate:

```tableau
SUM(
    IF [Region] = "East" THEN
        [Sales]
    END
)
```

Tableau đánh giá IF trên từng dòng, giữ Sales của East và trả null cho các vùng khác; sau đó SUM cộng các giá trị được giữ lại.

Các ví dụ khác:

**Doanh thu kênh Online**

```tableau
SUM(
    IF [Channel] = "Online" THEN
        [Sales]
    END
)
```

**Lợi nhuận của đơn có Sales trên 100**

```tableau
SUM(
    IF [Sales] > 100 THEN
        [Profit]
    END
)
```

**Đếm số đơn có doanh thu trên 100**

```tableau
COUNTD(
    IF [Sales] > 100 THEN
        [Order ID]
    END
)
```

Các biểu thức này đều giữ điều kiện và giá trị ở cấp dòng bên trong hàm tổng hợp. Chúng khác với việc đặt một trường chưa tổng hợp cạnh một hàm tổng hợp ở cùng cấp biểu thức.

## 8. So sánh tỷ lệ ở cấp dòng và tỷ lệ trên tổng

Đây là lỗi nghiệp vụ thường gặp ngay cả khi công thức không báo lỗi.

### 8.1. Tỷ lệ của từng đơn

Calculated field row-level:

```tableau
Row Margin =
IF [Sales] <> 0 THEN
    [Profit] / [Sales]
END
```

Nếu dùng `AVG([Row Margin])`, kết quả toàn bộ bốn đơn là:

```text
(20% + 25% + 20% - 20%) / 4 = 11,25%
```

Đây là trung bình cộng tỷ lệ của từng đơn; mỗi đơn có trọng số bằng nhau.

### 8.2. Biên lợi nhuận trên tổng

Nếu KPI là biên lợi nhuận chung, dùng:

```tableau
Gross Margin =
IF SUM([Sales]) <> 0 THEN
    SUM([Profit]) / SUM([Sales])
END
```

Kết quả:

```text
90 / 500 = 18%
```

Đây là tỷ lệ có trọng số theo doanh thu. Với East, kết quả là 70 / 300 = 23,33%; West là 20 / 200 = 10%.

Không thay `SUM([Profit]) / SUM([Sales])` bằng `AVG([Profit] / [Sales])` nếu định nghĩa KPI yêu cầu biên lợi nhuận trên tổng. Cả hai đều có thể hợp lệ về cú pháp nhưng trả lời hai câu hỏi khác nhau.

## 9. Dùng LOD expression khi cần mức chi tiết độc lập

LOD (Level of Detail) expression cho phép chỉ định mức chi tiết dùng để tính, thay vì phụ thuộc hoàn toàn vào dimension đang có trong view.

Ba loại chính:

- `FIXED`: tính theo các dimension được chỉ định, không phụ thuộc view level of detail.
- `INCLUDE`: bổ sung dimension vào mức chi tiết của view khi tính.
- `EXCLUDE`: loại dimension khỏi mức chi tiết của view khi tính.

### 9.1. So sánh Sales từng dòng với trung bình toàn bảng

Nếu mục tiêu là so sánh Sales của từng dòng với trung bình Sales toàn bộ nguồn dữ liệu, Tableau hỗ trợ table-scoped LOD:

```tableau
[Sales] - { AVG([Sales]) }
```

Phần `[Sales]` là giá trị cấp dòng; biểu thức LOD trong ngoặc nhọn tính trung bình ở mức bảng. Đây là một trường hợp cụ thể mà LOD giúp so sánh hai mức chi tiết.

### 9.2. FIXED theo Region

Ví dụ tính tổng Sales cố định theo Region:

```tableau
{ FIXED [Region] : SUM([Sales]) }
```

Kết quả theo dữ liệu mẫu là 300 cho East và 200 cho West. Nếu view thêm Category, giá trị theo Region có thể được lặp lại trên các mark Category thuộc cùng vùng, vì LOD có mức chi tiết thô hơn view.

Khi LOD có mức chi tiết mịn hơn view, Tableau phải tổng hợp kết quả LOD để đưa về mức mark. Khi LOD thô hơn view, giá trị có thể bị lặp lại. Vì vậy, hãy kiểm tra cách Tableau tổng hợp trường LOD trên shelf và cách grand total được tính.

### 9.3. FIXED và thứ tự filter

FIXED LOD được đánh giá trước dimension filters thông thường, ngoại trừ extract filters, data source filters và context filters. Vì vậy, nếu người dùng lọc Region trên Filters shelf, một FIXED LOD toàn bảng có thể vẫn tính trên các vùng đã bị ẩn khỏi view.

Ví dụ tỷ trọng Sales của vùng so với tổng Sales toàn bộ:

```tableau
SUM([Sales]) /
ATTR({ FIXED : SUM([Sales]) })
```

Nếu lọc bỏ một vùng bằng dimension filter, mẫu số FIXED vẫn có thể bao gồm vùng bị lọc. Đây là hành vi hữu ích nếu mục tiêu là so sánh phần đang hiển thị với toàn công ty; nếu muốn filter Region tác động đến mẫu số, hãy cân nhắc dùng context filter hoặc thiết kế INCLUDE/EXCLUDE phù hợp.

Không dùng LOD chỉ để tránh lỗi aggregate/non-aggregate. Chỉ dùng khi thực sự cần một mức chi tiết khác với view.

## 10. Table calculations cũng cần đầu vào aggregate phù hợp

Table calculation được tính trên các mark sau khi view đã được tạo. Đầu vào thường là aggregate expression:

```tableau
RUNNING_SUM(SUM([Sales]))
```

Ví dụ này tính tổng lũy kế Sales theo thứ tự của các mark trong view. Cấu hình Compute Using quyết định hướng tính và cách chia partition.

Một ví dụ khác:

```tableau
WINDOW_AVG(AVG([Discount]))
```

Table calculation không phải cách tổng quát để trộn row-level field với aggregate field. Hãy bảo đảm đối số bên trong table calculation đã được tổng hợp ở mức view thích hợp.

## 11. Vì sao không nên tắt Aggregate Measures để sửa lỗi?

Trong menu Analysis, tùy chọn **Aggregate Measures** điều khiển việc Tableau có tổng hợp measures theo level of detail của view hay hiển thị dữ liệu ở dạng disaggregated.

Tắt Aggregate Measures làm view hiển thị các bản ghi chi tiết hơn. Nó không phải cách sửa chuẩn cho một calculated field đang trộn aggregate và non-aggregate.

Tắt tổng hợp có thể:

- Tạo rất nhiều mark.
- Làm view khó đọc.
- Làm tăng tải truy vấn và ảnh hưởng hiệu năng.
- Thay đổi câu hỏi mà biểu đồ đang trả lời.

Hãy sửa calculated field theo đúng mức tính toán thay vì thay đổi toàn bộ chế độ tổng hợp của view để né thông báo lỗi.

## 12. Quy trình chẩn đoán từng bước

Khi gặp lỗi, làm theo trình tự:

1. **Đọc toàn bộ biểu thức.** Gạch chân các trường dạng `[Field]` và các hàm aggregate như `SUM`, `AVG`, `MIN`, `MAX`, `COUNTD`.
2. **Đánh dấu mức tính toán.** Xác định phần nào row-level, phần nào aggregate-level hoặc table calculation.
3. **Viết lại câu hỏi nghiệp vụ.** Bạn cần tính theo từng dòng, theo mark, hay theo một mức LOD khác?
4. **Chọn một chiến lược.** Giữ toàn bộ row-level; tổng hợp tất cả đầu vào; dùng conditional aggregation; hoặc dùng ATTR/LOD nếu có lý do.
5. **Kiểm tra ngữ nghĩa hàm tổng hợp.** SUM, AVG, MIN, MAX và COUNTD không thể thay thế lẫn nhau.
6. **Kiểm tra level of detail của view.** Thử ở cấp Region, Region + Category và grand total.
7. **Kiểm tra filter.** Thử dimension filter, context filter và measure filter nếu có LOD.
8. **Đối chiếu với phép tính độc lập.** Dùng dữ liệu mẫu hoặc bảng kiểm soát để xác nhận kết quả.

## 13. Bảng tóm tắt các mẫu công thức

| Nhu cầu | Công thức phù hợp | Lưu ý |
|---|---|---|
| Tỷ lệ ở từng dòng | `[Profit] / [Sales]` | Row-level; chọn cách tổng hợp sau đó |
| Biên lợi nhuận tổng | `SUM([Profit]) / SUM([Sales])` | Aggregate ở mức view |
| Doanh thu trên đơn vị | `SUM([Sales]) / SUM([Quantity])` | Cùng mức aggregate |
| Giá trị đơn trung bình | `SUM([Sales]) / COUNTD([Order ID])` | Đếm đơn phân biệt |
| Tổng Sales của East | `SUM(IF [Region] = "East" THEN [Sales] END)` | Điều kiện row-level bên trong SUM |
| Chỉ mark East mới hiện Sales | `IF ATTR([Region]) = "East" THEN SUM([Sales]) END` | Chỉ phù hợp khi mark có một Region |
| Sales lũy kế | `RUNNING_SUM(SUM([Sales]))` | Table calculation |
| Tổng Sales cố định theo Region | `{ FIXED [Region] : SUM([Sales]) }` | LOD; kiểm tra replication và filter order |

## 14. Những lỗi thường gặp

| Lỗi | Vì sao không phù hợp | Cách xử lý |
|---|---|---|
| `SUM([Sales]) / [Quantity]` | Aggregate chia row-level | Chọn `SUM([Quantity])` hoặc tính từng dòng trước |
| `IF [Region] = "East" THEN SUM([Sales]) END` | Điều kiện row-level, kết quả aggregate | Dùng ATTR cho một Region mỗi mark hoặc conditional aggregation |
| Thêm `MIN` chỉ để hết lỗi | Có thể lấy giá trị nhỏ nhất thay vì giá trị cần thiết | Xác nhận grain và định nghĩa |
| Dùng `ATTR` khi mark có nhiều dimension value | ATTR trả `*` | Tăng level of detail hoặc dùng conditional aggregation |
| Dùng AVG thay SUM mà không xét KPI | Đổi trọng số và ý nghĩa chỉ số | Viết rõ KPI là trung bình dòng hay tỷ lệ trên tổng |
| Cộng target bị lặp theo từng transaction | Target bị nhân lên theo số dòng fact | Dùng target fact đúng grain hoặc LOD phù hợp |
| Dùng FIXED và nghĩ mọi filter đều tác động | FIXED bỏ qua dimension filters thông thường | Dùng context filter hoặc LOD khác theo yêu cầu |
| Dùng LOD mà không kiểm tra view level | Giá trị LOD có thể bị lặp hoặc tổng hợp lại | Kiểm tra mức chi tiết và aggregation trên shelf |
| Dùng table calculation với field chưa tổng hợp | Đầu vào không đúng mức tính toán | Dùng aggregate expression bên trong |
| Tắt Aggregate Measures để né lỗi | Thay đổi granularity toàn view, có thể tăng số mark | Sửa công thức theo row/aggregate level |

## 15. Bài thực hành độc lập: sửa công thức và giữ đúng ý nghĩa KPI

**Tình huống giả định riêng:** nhóm BI tạo worksheet bán hàng theo Region. Nguồn dữ liệu có grain một dòng mỗi đơn hàng và các trường Order ID, Region, Sales, Profit, Quantity, Region Target. Region Target được lặp trên các đơn hàng trong cùng vùng.

### 15.1. Dữ liệu

| Order ID | Region | Sales | Profit | Quantity | Region Target |
|---|---|---:|---:|---:|---:|
| O-101 | East | 100 | 20 | 2 | 280 |
| O-102 | East | 200 | 50 | 4 | 280 |
| O-103 | West | 150 | 30 | 3 | 230 |
| O-104 | West | 50 | -10 | 1 | 230 |

### 15.2. Yêu cầu

1. Giải thích vì sao `SUM([Sales]) / [Quantity]` không hợp lệ.
2. Viết công thức doanh thu trên mỗi đơn vị hàng.
3. Viết công thức giá trị đơn hàng trung bình bằng COUNTD.
4. Sửa biểu thức `IF [Region] = "East" THEN SUM([Sales]) END` theo hai cách và giải thích khác biệt.
5. Viết conditional aggregation tính tổng Sales của East.
6. Viết Gross Margin theo từng dòng và Gross Margin trên tổng.
7. Tính trung bình Row Margin và giải thích vì sao khác Gross Margin toàn bộ.
8. Dùng ATTR([Region Target]) để đánh giá từng vùng có đạt kế hoạch hay không.
9. Giải thích vì sao ATTR([Region Target]) không cung cấp tổng target ở grand total.
10. Viết một FIXED LOD tính tổng Sales theo Region và giải thích vì sao giá trị có thể lặp khi thêm Category.
11. Nêu cách kiểm tra tác động của dimension filter lên FIXED LOD.
12. Viết Sales lũy kế bằng table calculation và xác định Compute Using cần cấu hình.

### 15.3. Gợi ý tự đối chiếu

| Chỉ tiêu | East | West | Tổng |
|---|---:|---:|---:|
| Sales | 300 | 200 | 500 |
| Profit | 70 | 20 | 90 |
| Quantity | 6 | 4 | 10 |
| Target vùng | 280 | 230 | Không dùng ATTR để tính tổng |
| Gross Margin | 23,33% | 10% | 18% |

Các kết quả khác:

```text
Sales per unit = 500 / 10 = 50
Average order value = 500 / 4 = 125
Row Margin trung bình = (20% + 25% + 20% - 20%) / 4 = 11,25%
Gross Margin tổng = 90 / 500 = 18%
Tổng target đúng = 280 + 230 = 510
```

## 16. Checklist trước khi lưu calculated field

- [ ] Đã xác định công thức cần chạy ở row level, aggregate level hay table calculation.
- [ ] Không trộn field chưa tổng hợp với giá trị đã tổng hợp trong cùng biểu thức.
- [ ] Các đối số của hàm aggregate có cùng mức tính toán.
- [ ] Nếu dùng IF, điều kiện và kết quả có mức tính toán nhất quán.
- [ ] Nếu dùng conditional aggregation, điều kiện row-level nằm bên trong hàm aggregate.
- [ ] Nếu dùng ATTR, đã xác minh mỗi mark chỉ có một giá trị phù hợp.
- [ ] Nếu dùng MIN/MAX, phép lấy min/max đúng với định nghĩa dữ liệu.
- [ ] Đã phân biệt trung bình tỷ lệ từng dòng với tỷ lệ trên tổng.
- [ ] Đã kiểm tra grain của target, budget hoặc quota trước khi cộng.
- [ ] Nếu dùng LOD, đã kiểm tra mức chi tiết, replication và thứ tự filter.
- [ ] Nếu dùng table calculation, đã kiểm tra Compute Using và partition.
- [ ] Đã kiểm tra kết quả theo dimension, filter và grand total.
- [ ] Đã đối soát bằng dữ liệu mẫu hoặc phép tính độc lập.

## 17. Tài liệu tham khảo

- Tableau Help: [Aggregate Functions in Tableau](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_aggregate_create.htm)
- Tableau Help: [How Level of Detail Expressions Work in Tableau](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod_overview.htm)
- Tableau Help: [Level of Detail Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod.htm)
- Tableau Help: [Data Aggregation in Tableau](https://help.tableau.com/current/pro/desktop/en-us/calculations_aggregation.htm)
- Tableau Help: [Types of Calculations in Tableau](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_understand_types.htm)

**Kết luận:** Lỗi trộn aggregate và non-aggregate là dấu hiệu biểu thức đang kết hợp hai mức tính toán khác nhau. Hãy xác định muốn tính theo từng dòng, theo mark của view hay theo một mức LOD độc lập. Sau đó chọn cách viết phù hợp: giữ row-level, tổng hợp tất cả đầu vào, dùng conditional aggregation, ATTR hoặc LOD. Cuối cùng kiểm tra ở nhiều level of detail, filter và grand total để bảo đảm công thức vừa hợp lệ vừa giữ đúng ý nghĩa nghiệp vụ.
