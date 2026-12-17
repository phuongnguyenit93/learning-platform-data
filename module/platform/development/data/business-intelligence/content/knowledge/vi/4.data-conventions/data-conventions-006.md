# Quy định cách hiểu giá trị rỗng, bằng không và chưa xác định

Trong **Business Intelligence (BI)**, dữ liệu được dùng để chuẩn hóa chỉ số, xây dựng mô hình, lập báo cáo và hỗ trợ quyết định kinh doanh. Nếu một nhóm hiểu ô trống là **0**, nhóm khác hiểu là **chưa đo**, còn dashboard tự hiển thị **0** thay cho mọi giá trị thiếu, cùng một nguồn dữ liệu có thể tạo ra các kết luận trái ngược. Vì vậy, **quy ước dữ liệu** phải nêu rõ *giá trị gì được biết, giá trị gì chưa biết, trường hợp nào không áp dụng và giá trị nào không hợp lệ* trước khi viết công thức trong Excel, SQL, Power BI, Tableau hay Looker.

Sau bài học, bạn có thể:

- Phân biệt **giá trị rỗng (missing/blank/null)**, **số không (0)**, **chưa xác định (unknown)** và **không áp dụng (not applicable)**.
- Đề xuất quy tắc lưu trữ, chuẩn hóa, kiểm tra và hiển thị giá trị thiếu cho từng trường dữ liệu.
- Tính chỉ số đúng khi có dữ liệu thiếu, đặc biệt với phép đếm, trung bình, tỷ lệ và mẫu số bằng 0.
- Kiểm tra kết quả giữa dữ liệu nguồn, bảng tính, mô hình BI và dashboard bằng một ví dụ có thể đối soát.

## 1. Giá trị rỗng, bằng không và chưa xác định không đồng nghĩa

Xét trường `stock_qty`, biểu diễn lượng hàng thực có của một mã sản phẩm tại cửa hàng vào thời điểm chốt:

| Biểu diễn ở dữ liệu nguồn | Ý nghĩa **có thể** xảy ra | Có thể tự coi là 0? |
|---|---|---|
| `0` (số) | Đã kiểm kê và xác nhận không còn hàng. | **Có**, nếu dữ liệu đo hợp lệ. |
| `"0"` (chuỗi ký tự) | Nguồn gửi một số dưới dạng văn bản. | Chỉ sau khi kiểm tra và chuyển kiểu thành số `0`. |
| `NULL` / `null` | Không có giá trị số được lưu hoặc truyền đến. | **Không**; cần tra nguyên nhân. |
| `""` (chuỗi rỗng) | Trường văn bản có độ dài bằng 0. | **Không**; cần quy tắc chuẩn hóa. |
| `"   "` (chỉ có khoảng trắng) | Có ký tự nhưng không có nội dung hữu ích. | **Không**; thường cắt khoảng trắng trước khi đánh giá. |
| Không tồn tại bản ghi | Đối tượng chưa được gửi, chưa nằm trong nguồn, hoặc nằm ngoài phạm vi. | **Không**; chưa biết có thể suy ra 0 hay không. |
| `"N/A"` | Người nhập đánh dấu “không áp dụng”; cũng có thể là văn bản không chuẩn. | **Không**, và không mặc nhiên đồng nghĩa với `NULL`. |
| `"?"`, `"UNKNOWN"` | Người nhập hoặc hệ thống biết rằng chưa xác định được giá trị. | **Không**. |
| `-1`, `9999`, `1900-01-01` | Có thể là mã thay thế (sentinel) của hệ thống cũ. | **Không**; phải dựa trên tài liệu nguồn để giải mã. |

**Giá trị bằng không** là một phép đo hợp lệ: doanh thu ngày đó có thể là 0 đồng, số lượt truy cập có thể là 0 hoặc tồn kho có thể là 0 đơn vị. **Giá trị rỗng** mô tả sự vắng mặt của một giá trị trong cấu trúc dữ liệu; tự nó không trả lời *vì sao* giá trị vắng mặt. **Chưa xác định** là một trạng thái tri thức: đối tượng có thuộc phạm vi, nhưng tại thời điểm báo cáo ta chưa có một giá trị được xác nhận. Trạng thái này thường được thể hiện qua `NULL` **kèm mã lý do**, thay vì chỉ dựa vào ký tự trống.

Ví dụ, một đơn hàng có `delivered_at = NULL` có thể là **chưa giao**, **chưa đồng bộ sự kiện giao**, hoặc **không áp dụng giao hàng** với đơn nhận tại quầy. Cả ba trường hợp có cùng `NULL` ở cột thời gian nhưng tác động lên KPI rất khác nhau. Không thể suy luận đúng từ `NULL` nếu bỏ qua trạng thái đơn và quy tắc nghiệp vụ.

## 2. Từ biểu diễn kỹ thuật đến ý nghĩa nghiệp vụ

### 2.1. Nhận diện rỗng ở từng công cụ

| Nền tảng | Cách biểu diễn phổ biến | Điểm dễ nhầm |
|---|---|---|
| **SQL** | `NULL` | `NULL = 0` không đúng; kết quả là **UNKNOWN** trong logic ba giá trị. `WHERE` chỉ giữ các điều kiện **TRUE**. |
| **CSV / nguồn văn bản** | Ô trống, `""`, `" "`, chuỗi `NULL` hoặc `N/A` | CSV không có một cách mã hóa `NULL` bắt buộc; phải cấu hình cách đọc. |
| **Excel** | Ô thực sự trống, công thức trả `""`, số `0`, lỗi `#N/A` | Ô trống nhìn giống công thức cho `""`; `#N/A` là giá trị lỗi Excel, không phải văn bản `"N/A"`. |
| **Power Query** | `null`, chuỗi `""`, số `0` | Chuỗi rỗng không tự động có nghĩa là `null`. |
| **Power BI / DAX** | `BLANK()`, số `0` | `BLANK()` có ngữ nghĩa riêng; một số phép so sánh không nghiêm ngặt có thể coi blank tương đương 0. |
| **Tableau** | `NULL`, số `0` | Hàm `ZN()` đổi giá trị số `NULL` thành 0; chỉ phù hợp khi đó là chủ đích nghiệp vụ. |
| **Looker** | Giá trị SQL `NULL` trong nguồn hoặc semantic model | Cách hiển thị/định dạng có thể che mất khác biệt giữa thiếu dữ liệu và 0. |

Trong SQL, cần kiểm tra thiếu bằng `IS NULL` hoặc `IS NOT NULL`, không viết `field = NULL`. Điều kiện `field <> 0` cũng **không** tự lấy thêm các dòng `NULL`, vì `NULL <> 0` cho kết quả UNKNOWN.

```sql
-- Ví dụ kiểu SQL thông dụng:
SELECT * FROM inventory WHERE stock_qty = 0;       -- chỉ số 0 thật
SELECT * FROM inventory WHERE stock_qty IS NULL;   -- thiếu giá trị
SELECT * FROM inventory WHERE stock_qty <> 0;      -- không lấy dòng NULL

-- Chỉ dùng khi quy tắc thực sự cần gộp hai nhóm:
SELECT * FROM inventory
WHERE stock_qty <> 0 OR stock_qty IS NULL;
```

Một trường văn bản như `customer_note` có thể quy ước chuỗi rỗng và chuỗi toàn dấu cách đều là “không nhập ghi chú”. Nhưng quy ước đó **không tự động áp dụng** cho trường `stock_qty`, `revenue`, `event_time`, `customer_id` hay `discount_rate`. Với mỗi trường, cần có từ điển dữ liệu cụ thể.

### 2.2. Dùng trạng thái tường minh khi thiếu dữ liệu mang nhiều ý nghĩa

Một mô hình dễ kiểm tra có hai cột riêng:

```text
stock_qty       : số nguyên không âm, cho phép NULL
stock_data_state: MEASURED | NOT_COLLECTED | PENDING |
                  UNKNOWN | INVALID | NOT_APPLICABLE
```

| `stock_data_state` | Ý nghĩa | `stock_qty` chuẩn hóa | Quy tắc ban đầu |
|---|---|---|---|
| `MEASURED` | Số lượng đã được đo và xác nhận. | Số nguyên `>= 0`, **bao gồm 0**. | Có thể dùng tính tồn kho và các KPI dựa trên số đo. |
| `NOT_COLLECTED` | Đáng lẽ phải thu thập nhưng chưa đo/nhập. | `NULL` | Yêu cầu bổ sung phép đo; không thay bằng 0. |
| `PENDING` | Đang đợi hệ thống hoặc tác vụ xác nhận. | `NULL` | Theo dõi độ trễ và thời điểm dự kiến đồng bộ. |
| `UNKNOWN` | Chưa biết giá trị và chưa xác định được nguyên nhân chính xác. | `NULL` | Điều tra nguyên nhân; không đoán giá trị. |
| `INVALID` | Nguồn có dữ liệu nhưng vi phạm quy tắc chất lượng. | `NULL`; giữ riêng giá trị gốc | Đưa vào danh sách lỗi cần xử lý. |
| `NOT_APPLICABLE` | Chỉ tiêu không có ý nghĩa với đối tượng này. | `NULL` | Không đưa vào mẫu số chỉ số không áp dụng. |

Đây là **bộ mã minh họa**, không phải danh sách bắt buộc cho mọi doanh nghiệp. Có thể tách thêm `NOT_YET_DUE`, `SUPPRESSED` (ẩn do chính sách truy cập) hoặc `NOT_REPORTED` nếu nghiệp vụ cần. Quy tắc quan trọng hơn tên mã: **trạng thái phải định nghĩa được, không chồng chéo tùy ý và truy vết được về nguồn**.

Với trường đã xác nhận số đo, cần kiểm tra điều kiện `stock_data_state = 'MEASURED'` đi kèm `stock_qty IS NOT NULL AND stock_qty >= 0`. Khi trạng thái khác `MEASURED`, cột số đã chuẩn hóa thường để `NULL`, còn dữ liệu gốc được lưu trong vùng kiểm toán. Không chèn một mã giả như `-1` vào cột số lượng rồi cho tham gia `SUM`/`AVG`.

## 3. Quy ước cụ thể cho ba loại tình huống

### 3.1. Khi nào hiển thị và tính bằng 0?

Chỉ chấp nhận `0` khi nguồn hoặc quy tắc suy diễn có **bằng chứng đủ tin cậy** rằng giá trị thật bằng 0. Ví dụ:

- Biên bản kiểm kê xác nhận tồn kho bằng 0.
- Ngày báo cáo không phát sinh đơn, **và** hệ thống ghi nhận đơn đã hoàn tất đồng bộ trong ngày, lịch ngày/phạm vi cửa hàng đã được đối chiếu đầy đủ; lúc đó “số đơn = 0” có cơ sở.
- Một bản ghi giảm giá có chính sách mặc định **không giảm giá** khi trường giảm giá không được nhập, nếu quy tắc này được xác nhận và không che giấu lỗi tích hợp.

Không suy ra “không có đơn” chỉ vì bảng giao dịch không có bản ghi: có thể nguồn ETL chưa tải xong, cửa hàng mới không được nối dữ liệu hoặc bộ lọc sai. Tương tự, nếu bảng tồn kho thiếu một SKU, trước hết phải đối chiếu với **danh mục SKU chuẩn** để biết nó còn thuộc phạm vi hay không.

### 3.2. Khi nào để rỗng hoặc ghi là chưa xác định?

Giữ `NULL` trong cột giá trị số khi không có giá trị đo đáng tin cậy. Để phân biệt nguyên nhân, lưu trạng thái riêng, thời điểm ghi nhận và mã lỗi hoặc nguồn. Không tự động **điền giá trị trung bình, 0, hoặc giá trị kỳ trước** vào cột gốc; nếu cần ước lượng, lưu ở cột khác như `estimated_stock_qty` và đánh dấu phương pháp, phiên bản, độ tin cậy.

“Chưa xác định” đôi khi là **kết quả** hợp lệ của một phép tính: tỷ lệ `0/0` không được biểu diễn là `0%`. Trong BI, nếu mẫu số bằng 0, có thể trả `NULL`/`BLANK()` để dashboard hiện **“Không đủ dữ liệu”** hoặc **“Không áp dụng”** tùy đúng ngữ cảnh. Cần chọn một diễn giải cụ thể; không để giao diện tự đoán.

### 3.3. Khi nào dùng “không áp dụng”?

“Không áp dụng” nghĩa là **câu hỏi không phù hợp với đối tượng đó**. Chẳng hạn phí giao hàng đối với đơn tự lấy tại quầy có thể không áp dụng; kỳ bảo hành với hàng dịch vụ có thể có cách định nghĩa riêng. Nhóm này thường không thuộc mẫu số của chỉ số chỉ áp dụng cho đối tượng liên quan. Nhưng phải thận trọng: “chưa biết khách có đủ điều kiện bảo hành không” **khác** “khách không thuộc diện bảo hành”.

## 4. Ví dụ xuyên suốt: tồn kho tại một cửa hàng

Giả sử doanh nghiệp bán lẻ đánh giá tình trạng hết hàng của **các SKU còn trong danh mục bán tại cửa hàng**, tại thời điểm chốt **31/07/2026, 23:59:59 (Asia/Ho_Chi_Minh)**. Mỗi dòng là một SKU tại cửa hàng và thời điểm chốt; không có SKU lặp. Dữ liệu dưới đây **hoàn toàn giả định** để minh họa cách tính.

| SKU | Trong danh mục bán? | Giá trị nguồn `raw_qty` | `stock_data_state` | `stock_qty` chuẩn hóa | Diễn giải |
|---|---|---|---|---:|---|
| A | Có | `0` | `MEASURED` | **0** | Đã xác nhận hết hàng. |
| B | Có | `15` | `MEASURED` | 15 | Còn hàng. |
| C | Có | `""` | `NOT_COLLECTED` | `NULL` | Chưa kiểm kê. |
| D | **Không** | `"N/A"` | `NOT_APPLICABLE` | `NULL` | SKU đã ngừng bán ở cửa hàng. |
| E | Có | `"0"` | `MEASURED` | **0** | Chuỗi `"0"` đã được kiểm tra và chuyển số. |
| F | Có | `NULL` | `PENDING` | `NULL` | Đang đợi hệ thống đồng bộ. |
| G | Có | `7` | `MEASURED` | 7 | Còn hàng. |
| H | Có | `3` | `MEASURED` | 3 | Còn hàng. |
| I | Có | `-2` | `INVALID` | `NULL` | Số âm không hợp lệ với tồn kho vật lý theo quy ước ví dụ. |
| J | Có | `"?"` | `UNKNOWN` | `NULL` | Chưa xác định số lượng và nguyên nhân. |

Giả sử KPI được phê duyệt như sau:

> **Tỷ lệ SKU hết hàng trên số SKU đã đo hợp lệ** = số SKU còn trong danh mục bán, có số lượng đo hợp lệ **bằng 0** / số SKU còn trong danh mục bán và có số lượng đo hợp lệ. Chỉ số phải công bố kèm **tỷ lệ bao phủ dữ liệu** để người đọc biết mức độ đầy đủ của phép đo.

Từng bước đối soát:

1. **Phạm vi danh mục:** 9 SKU gồm A, B, C, E, F, G, H, I, J. D nằm ngoài danh mục, nên không tính.
2. **SKU đã đo hợp lệ:** 5 SKU gồm A, B, E, G, H (`MEASURED` và `stock_qty` là số nguyên không âm).
3. **SKU hết hàng:** 2 SKU gồm A và E (giá trị bằng 0 thật).
4. **Chưa có số đo hợp lệ:** 4 SKU gồm C (`NOT_COLLECTED`), F (`PENDING`), I (`INVALID`), J (`UNKNOWN`). Không ai được tự đổi chúng thành 0.

\[
\text{Tỷ lệ hết hàng trên SKU đã đo} = \frac{2}{5} \times 100\% = 40{,}00\%
\]

\[
\text{Tỷ lệ bao phủ dữ liệu} = \frac{5}{9} \times 100\% \approx 55{,}56\%
\]

**Diễn giải đúng:** 40% *trong nhóm có số đo hợp lệ* đang hết hàng; chỉ 55,56% SKU còn bán có số đo dùng được. Không được nói “40% toàn bộ danh mục đang hết hàng” khi chưa biết tình trạng của bốn SKU còn lại. Nếu cả bốn chưa đo đều còn hàng, tỷ lệ thực của toàn bộ 9 SKU là `2/9 ≈ 22,22%`; nếu cả bốn đều hết hàng thì là `6/9 ≈ 66,67%`. Khoảng này chỉ minh họa **mức bất định**, không phải ước lượng chính thức.

Nếu người lập báo cáo thay mọi `NULL` bằng 0, họ sẽ báo **6 SKU hết hàng trên 9 SKU** hay **66,67%** mà không có bằng chứng. Nếu chỉ loại `NULL` nhưng không công bố mức bao phủ, người xem có thể hiểu sai kết quả 40%. Hai lỗi đều ảnh hưởng đến quyết định nhập hàng.

## 5. Quy ước ảnh hưởng trực tiếp đến phép tổng hợp

### 5.1. COUNT, SUM và AVG

Trong SQL, các phép tổng hợp có hành vi khác nhau với `NULL`:

```sql
-- Dữ liệu số minh họa: [0, 10, NULL]
SELECT
    COUNT(*) AS records_count,       -- 3 bản ghi
    COUNT(value) AS known_count,     -- 2 giá trị không NULL
    SUM(value) AS sum_value,         -- 10
    AVG(value) AS avg_known          -- 5.0
FROM sample_values;
```

Nếu ai đó thay `NULL` bằng 0 trước khi tính trung bình, kết quả trở thành `(0 + 10 + 0) / 3 = 3,33`, dù thực tế chỉ biết hai số đo `0` và `10`. `SUM(value)` thường bỏ qua `NULL`, nhưng `SUM` trên tập không có giá trị số hợp lệ có thể trả `NULL` thay vì `0`; cần quy ước rõ cách báo cáo trường hợp không có dữ liệu. `COUNT(*)` đếm dòng, không xác nhận rằng trường cần đo đã có dữ liệu.

### 5.2. Tỷ lệ và mẫu số bằng 0

| Tử số | Mẫu số | Cách hiểu đúng |
|---:|---:|---|
| `0` | `10` | Tỷ lệ bằng **0%**, nếu cả hai số đều có nghĩa và cùng phạm vi. |
| `4` | `10` | Tỷ lệ bằng **40%**. |
| `0` | `0` | **Không xác định/không đủ mẫu số**; không hiển thị 0% theo thói quen. |
| `NULL` | `10` | Chưa có tử số hợp lệ; không suy ra 0%. |
| `4` | `NULL` | Chưa có mẫu số hợp lệ; không thể kết luận tỷ lệ. |

`NULLIF(denominator, 0)` trong SQL hoặc `DIVIDE(numerator, denominator)` trong DAX giúp xử lý mẫu số bằng 0, nhưng **không thay thế** bước định nghĩa mẫu số phù hợp nghiệp vụ.

### 5.3. Điều kiện lọc có thể âm thầm loại giá trị thiếu

Ví dụ `WHERE stock_qty > 0` chỉ lấy SKU đo hợp lệ còn hàng. Nó **không** lấy SKU chưa đo. Nếu dùng điều kiện này để xây dựng mẫu số tỷ lệ hết hàng thì toàn bộ SKU bằng 0 cũng bị loại và phép tính vô nghĩa. Hãy xác định tập đối tượng theo phạm vi và `stock_data_state`, sau đó phân loại kết quả 0 hay dương.

## 6. Tính lại ví dụ bằng SQL, Excel và Power BI

### 6.1. SQL: xác định số đo hợp lệ trước khi tính tỷ lệ

Giả định bảng chuẩn hóa `inventory_snapshot` có đúng một dòng cho mỗi `(store_id, snapshot_at, sku)`, các trường `in_assortment` (Boolean), `stock_data_state` (mã), `stock_qty` (số nguyên cho phép `NULL`). Truy vấn PostgreSQL sau tính cho **một cửa hàng và một thời điểm** đã chọn; giá trị `:store_id` và `:snapshot_at` là tham số do ứng dụng truyền vào, trong đó `:snapshot_at` phải đúng thời điểm chốt và cùng kiểu thời gian với cột nguồn.

```sql
WITH scoped AS (
    SELECT sku, stock_data_state, stock_qty
    FROM inventory_snapshot
    WHERE store_id = :store_id
      AND snapshot_at = :snapshot_at
      AND in_assortment IS TRUE
), counts AS (
    SELECT
        COUNT(*) AS in_scope_skus,
        COUNT(*) FILTER (
            WHERE stock_data_state = 'MEASURED'
              AND stock_qty IS NOT NULL
              AND stock_qty >= 0
        ) AS measured_skus,
        COUNT(*) FILTER (
            WHERE stock_data_state = 'MEASURED'
              AND stock_qty = 0
        ) AS stockout_skus
    FROM scoped
)
SELECT
    in_scope_skus,
    measured_skus,
    stockout_skus,
    ROUND(100.0 * stockout_skus / NULLIF(measured_skus, 0), 2)
        AS stockout_rate_pct,
    ROUND(100.0 * measured_skus / NULLIF(in_scope_skus, 0), 2)
        AS data_coverage_pct
FROM counts;
```

**Kết quả cần thu được:** `in_scope_skus = 9`, `measured_skus = 5`, `stockout_skus = 2`, `stockout_rate_pct = 40.00`, `data_coverage_pct = 55.56`. Truy vấn giả định quy tắc dữ liệu đầu vào đã được kiểm soát để mọi dòng `MEASURED` có `stock_qty` không âm và khác `NULL`. Nếu điều kiện này bị vi phạm, cần báo lỗi chất lượng trước khi tin vào tỷ lệ.

Không dùng `COALESCE(stock_qty, 0)` trước khi tính `stockout_skus`: hành động đó sẽ biến C, F, I, J thành các SKU “hết hàng” giả. Có thể dùng `COALESCE` trong một trường hiển thị **chỉ khi đã xác minh 0 là giá trị mặc định đúng**, đồng thời vẫn bảo toàn cột gốc và dấu vết chuyển đổi.

### 6.2. Excel: phân biệt ô trống và số 0 bằng cờ trạng thái

Giả sử dữ liệu đã chuẩn hóa nằm trong Excel Table tên `Inventory`, với cột Boolean `in_assortment`, mã `stock_data_state` và số `stock_qty`. Những dòng chưa có giá trị số để ô `stock_qty` thực sự trống; kiểm tra `stock_data_state` trước khi tính.

**Số SKU trong danh mục bán:**

```excel
=COUNTIFS(Inventory[in_assortment],TRUE)
```

**Số SKU có trạng thái số đo hợp lệ:**

```excel
=COUNTIFS(Inventory[in_assortment],TRUE,Inventory[stock_data_state],"MEASURED")
```

**Số SKU đã đo và có tồn kho đúng bằng 0:**

```excel
=COUNTIFS(Inventory[in_assortment],TRUE,Inventory[stock_data_state],"MEASURED",Inventory[stock_qty],0)
```

Trong ví dụ, ba ô kết quả theo thứ tự là **9, 5, 2**. Nếu đặt tên các ô kết quả là `InScope`, `Measured`, `Stockouts`, tỷ lệ có thể viết:

```excel
=IF(Measured=0,"Không đủ dữ liệu",Stockouts/Measured)
=IF(InScope=0,"Không áp dụng",Measured/InScope)
```

Định dạng kết quả số thành phần trăm; giữ kết quả thông báo dạng văn bản khi mẫu số không có. Dấu phân tách đối số `,` hoặc `;` tùy cấu hình Excel. `COUNTIFS(...,0)` trên một cột **có thể** đếm cả ô trống, vì vậy tiêu chí `stock_data_state = "MEASURED"` là thiết yếu; cần thêm kiểm tra dữ liệu để không có dòng `MEASURED` nhưng `stock_qty` trống hoặc chứa văn bản lỗi.

Trong Excel, `COUNT(A2:A100)` đếm các ô số, **bao gồm 0** nhưng không đếm chữ; `COUNTA` đếm cả ô có công thức trả `""`; `COUNTBLANK` có thể đếm ô trống và ô có công thức trả `""`. Các hàm này trả lời **câu hỏi về kiểu/biểu diễn của ô**, chưa thay cho quy ước trạng thái nghiệp vụ.

### 6.3. Power BI: bảo toàn BLANK và tính các measure có ý nghĩa

Nếu bảng `Inventory` đã được chuẩn hóa ở Power Query hoặc tầng dữ liệu, có thể xây dựng các measure DAX sau:

```dax
In-Scope SKUs =
CALCULATE(
    COUNTROWS('Inventory'),
    'Inventory'[in_assortment] = TRUE()
)

Measured SKUs =
CALCULATE(
    [In-Scope SKUs],
    'Inventory'[stock_data_state] = "MEASURED",
    NOT ISBLANK('Inventory'[stock_qty]),
    'Inventory'[stock_qty] >= 0
)

Stockout SKUs =
CALCULATE(
    [Measured SKUs],
    'Inventory'[stock_qty] == 0
)

Stockout Rate = DIVIDE([Stockout SKUs], [Measured SKUs])
Data Coverage = DIVIDE([Measured SKUs], [In-Scope SKUs])
```

Trong DAX, phép so sánh nghiêm ngặt `== 0` phân biệt `BLANK()` với số `0`; phép `= 0` có thể coi `BLANK()` bằng 0 trong một số ngữ cảnh. Định dạng hai measure tỷ lệ thành phần trăm và quy định hiển thị `BLANK()` khi mẫu số không có. Dữ liệu cần một dòng/SKU/cửa hàng/thời điểm; nếu visual hiển thị nhiều snapshot cùng lúc, hãy chọn một snapshot hoặc thiết kế measure lấy đúng thời điểm, không cộng đếm SKU lặp qua thời gian.

Trong **Tableau**, sử dụng `ISNULL()` để phát hiện giá trị thiếu; chỉ dùng `IFNULL()` hoặc `ZN()` thay bằng 0 khi quy tắc nghiệp vụ cho phép. Trong **Looker**, định nghĩa số đo và bộ lọc tập đủ điều kiện ở tầng semantic model; tránh định dạng `NULL` thành ký tự `0` chỉ để làm dashboard trông đầy đủ hơn.

## 7. Chuẩn hóa dữ liệu ở đâu và kiểm soát ra sao?

Một chuỗi xử lý nhất quán nên có các bước sau:

1. **Lưu dữ liệu gốc:** giữ chuỗi nguồn như `""`, `"0"`, `-2`, `"N/A"` và metadata nguồn, thời gian tải, mã đối tượng để kiểm toán; tránh mất bằng chứng do thay thế hàng loạt.
2. **Xác định phạm vi đối tượng:** đối chiếu danh mục SKU, cửa hàng, lịch và phiên bản nguồn; bản ghi vắng mặt có thể là lỗi tải hoặc ngoài danh mục.
3. **Chuẩn hóa kiểu dữ liệu:** `TRIM` khoảng trắng ở trường văn bản; chuyển `"0"` thành số 0 sau kiểm tra; nhận diện mã thay thế chỉ khi có quy tắc nguồn.
4. **Gắn ý nghĩa:** điền `stock_data_state` theo bằng chứng; `UNKNOWN` chỉ khi chưa thể xác định nguyên nhân, không phải lựa chọn mặc định để bỏ qua điều tra.
5. **Kiểm tra ràng buộc:** ví dụ `MEASURED` phải có số nguyên không âm; `INVALID` phải có lý do; mỗi SKU có đúng một dòng cho kỳ/snapshot; `NOT_APPLICABLE` khớp phạm vi.
6. **Tính chỉ số và mức bao phủ:** công bố tỷ lệ hết hàng trên SKU đã đo **kèm** tỷ lệ đủ dữ liệu, số lượng chờ đồng bộ và số lỗi.
7. **Định dạng hiển thị nhất quán:** trong bảng, biểu đồ, export và API, không tự động biến giá trị chưa biết thành 0.

Một bản **hợp đồng dữ liệu (data contract)** cho mỗi trường nên ghi:

| Thuộc tính | Ví dụ cho `stock_qty` |
|---|---|
| Ý nghĩa và grain | Số đơn vị hàng khả dụng theo SKU/cửa hàng/tại thời điểm chốt. |
| Kiểu, miền giá trị | Số nguyên không âm, `NULL` khi không có số đo hợp lệ. |
| Giá trị 0 | Có kiểm kê/xác nhận và hết hàng thực sự. |
| Cách diễn giải `NULL` | Không đủ; phải kết hợp với `stock_data_state`. |
| Không áp dụng | SKU ngoài danh mục bán ở cửa hàng tại thời điểm chốt. |
| Dữ liệu chưa xác định | `UNKNOWN` hoặc mã nguyên nhân cụ thể; cột số để `NULL`. |
| Tài liệu lỗi/giá trị ngoại lệ | Giữ nguồn gốc, báo lỗi khi âm hoặc không chuyển được kiểu. |
| Quy tắc tổng hợp | Chỉ tính hết hàng trên các bản ghi `MEASURED` hợp lệ; báo coverage. |
| Chủ sở hữu và cập nhật | Bộ phận vận hành/phụ trách dữ liệu; lịch snapshot, ngưỡng chấp nhận. |

### Quy tắc hiển thị trên dashboard

| Ý nghĩa | Gợi ý hiển thị | Người xem cần hiểu |
|---|---|---|
| Đã đo và bằng 0 | **0** | Giá trị hợp lệ, có thể dẫn đến cảnh báo hết hàng. |
| Đã đo và lớn hơn 0 | **15**, **7**... | Giá trị hợp lệ tại thời điểm chốt. |
| Chưa thu thập | **Chưa có dữ liệu** | Cần thực hiện đo/nhập. |
| Đang đồng bộ | **Chờ cập nhật** | Giá trị chưa hoàn tất quy trình thu thập. |
| Không xác định | **Chưa xác định** | Chưa rõ giá trị hoặc nguyên nhân. |
| Không hợp lệ | **Lỗi dữ liệu** | Không dùng tính KPI trước khi làm rõ. |
| Không áp dụng | **Không áp dụng** | Chỉ tiêu không có ý nghĩa với đối tượng. |

Dùng nhãn chữ và chú giải rõ ràng, không chỉ màu sắc; giữ cùng quy ước khi tải Excel/CSV và khi xem dashboard. Không hiển thị dấu gạch `—` cho tất cả trạng thái nếu người dùng cần phân biệt đang chờ dữ liệu với không áp dụng. Nếu một KPI không có mẫu số, ghi rõ lý do **“Không đủ dữ liệu để tính”** thay cho số 0 giả.

## 8. Các kiểm tra cần thực hiện trước khi xuất bản báo cáo

| Kiểm tra | Kỳ vọng với ví dụ | Lỗi có thể phát hiện |
|---|---|---|
| Đối soát tập đối tượng | 10 SKU nguồn = 9 trong danh mục + 1 ngoài danh mục. | Thiếu SKU, lọc nhầm, nhân bản dòng. |
| Đối soát trạng thái | 9 trong danh mục = 5 `MEASURED` + 4 chưa có số đo hợp lệ. | Tự chuyển giá trị rỗng thành 0. |
| Kiểm tra miền | 5 dòng `MEASURED` có số nguyên `>= 0`. | Dòng I với `-2` lọt vào phép cộng. |
| Kiểm tra nhóm 0 | Đúng 2 SKU là A và E. | Dòng C, F, I, J bị tính là hết hàng. |
| Kiểm tra KPI | `2/5 = 40%`, coverage `5/9 ≈ 55,56%`. | Dùng sai mẫu số hoặc che giấu dữ liệu thiếu. |
| Không có số đo hợp lệ | Tỷ lệ hết hàng hiển thị “Không đủ dữ liệu”. | Hiển thị `0%` trong trường hợp `0/0`. |
| Kiểm tra cập nhật | Snapshot và thời điểm chốt được lưu rõ. | Trộn giá trị chưa đồng bộ với snapshot cũ. |

Theo dõi **tỷ lệ thiếu dữ liệu theo lý do** qua thời gian. Nếu báo cáo hết hàng giảm nhưng số SKU `PENDING` tăng, không thể kết luận vận hành tốt hơn mà chưa điều tra. Đồng thời cần phân biệt thay đổi định nghĩa báo cáo với việc dữ liệu nguồn được cập nhật; nếu cần sửa số liệu của kỳ đã công bố, lưu phiên bản và lý do điều chỉnh.

## 9. Bài tập áp dụng và tự đối chiếu

Dùng bảng SKU ở mục 4 và các định nghĩa đã chốt. Hãy tự trả lời trước khi xem phần đối chiếu:

1. Nếu nhân viên nhập `0` ở SKU C nhưng **không có biên bản kiểm kê**, có nên chuyển C từ `NOT_COLLECTED` sang `MEASURED` và tăng số SKU hết hàng không? Cần bằng chứng gì?
2. Một dashboard tính `(A + E + C + F + I + J) / 9 = 6/9`. Công thức này đã đánh đồng những trạng thái nào với 0? Hậu quả với quyết định nhập hàng?
3. Nếu sau đồng bộ xác minh F có tồn kho `4` và được đổi sang `MEASURED`, với các SKU khác giữ nguyên, tỷ lệ hết hàng và coverage mới là bao nhiêu?
4. Trong nhóm chỉ gồm ba số `0`, `10`, `NULL`, hãy so sánh `COUNT(*)`, `COUNT(value)`, `AVG(value)` và trung bình sau khi tự ý đổi `NULL` thành `0`.
5. Nếu tại một cửa hàng không có SKU nào thuộc phạm vi, nên hiển thị tỷ lệ hết hàng là `0%`, “Không áp dụng” hay “Hết hàng 100%”? Giải thích dựa vào mẫu số.

**Tự đối chiếu:**

1. **Không.** Một giá trị vừa nhập chưa chứng minh đã đo thật; cần đối chiếu biên bản/sự kiện kiểm kê hoặc quy trình xác nhận hợp lệ, sau đó mới đổi trạng thái.
2. Công thức coi `NOT_COLLECTED`, `PENDING`, `INVALID` và `UNKNOWN` như các phép đo bằng 0; 66,67% là tỷ lệ sai và có thể kích hoạt nhập hàng thừa.
3. Tập đã đo gồm **6 SKU**, số hết hàng vẫn **2**, nên tỷ lệ là `2/6 ≈ 33,33%`; coverage là `6/9 ≈ 66,67%`. Cần phân biệt cải thiện chất lượng dữ liệu với thay đổi tồn kho thực.
4. `COUNT(*) = 3`, `COUNT(value) = 2`, `AVG(value) = 5`; thay `NULL` thành 0 khiến trung bình thành khoảng `3,33` mà không có phép đo bổ sung.
5. Mẫu số bằng **0**, nên tỷ lệ không có nghĩa; dùng nhãn **“Không áp dụng”** cho ngữ cảnh không có SKU thuộc phạm vi. Nếu có SKU thuộc phạm vi nhưng không SKU nào đo được, dùng **“Không đủ dữ liệu”**.

**Ghi nhớ:** Số **0** là một kết quả; **rỗng** là biểu diễn thiếu giá trị; **chưa xác định** và **không áp dụng** là những ý nghĩa nghiệp vụ khác nhau. Báo cáo đáng tin cậy cần bảo toàn cả **giá trị, lý do thiếu, phạm vi đo và mức độ bao phủ**, để Excel, SQL và các công cụ BI diễn giải nhất quán cùng một thực tế kinh doanh.
