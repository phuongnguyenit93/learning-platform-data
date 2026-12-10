# Phân tích miền giá trị, tần suất và các giá trị phổ biến

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **miền giá trị** theo kiểu dữ liệu, ngữ nghĩa nghiệp vụ, nhóm bản ghi và thời điểm hiệu lực; phân biệt giá trị thiếu, không hợp lệ và hiếm gặp.
2. Tạo **bảng phân phối tần suất**, tính tỷ lệ, số giá trị phân biệt (*cardinality*), giá trị phổ biến nhất (*mode*), nhóm Top-K và phần đuôi phân phối.
3. Phân tích sự khác biệt giữa giá trị **gốc** và **sau chuẩn hóa**, phát hiện sai chính tả, sai mã, giá trị mặc định bất thường, lệch phân phối và thay đổi miền giá trị.
4. Dùng **SQL/PostgreSQL** để khảo sát dữ liệu phân loại, số và thời gian; dùng **Java** để đếm tần suất theo quy tắc có thể tái sử dụng.
5. Diễn giải các kết quả profiling theo tác động đến sáu khía cạnh chất lượng dữ liệu, tránh kết luận sai từ mẫu dữ liệu nhỏ, cửa sổ thời gian chưa hoàn tất hoặc nguồn tham chiếu chưa đủ tin cậy.

**Vị trí trong module DATA_QUALITY:** Đây là một kỹ thuật **data profiling** thuộc chương **Khảo sát dữ liệu**. Module DATA_QUALITY không dừng ở việc kiểm tra định dạng; người học cần đánh giá tính **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, xây dựng quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Phân tích miền giá trị và tần suất giúp phát hiện nơi cần điều tra, từ đó mới thiết lập kiểm soát phù hợp.

## 1. Miền giá trị là gì?

**Miền giá trị (value domain)** là tập hoặc khoảng giá trị có thể xuất hiện của một thuộc tính **trong một ngữ cảnh xác định**. Cần phân biệt hai góc nhìn:

- **Miền quan sát được (observed domain):** những giá trị thực sự xuất hiện trong tập dữ liệu khảo sát. Ví dụ cột `order_status` đang chứa `PAID`, `FAILED`, `PENDING`, ` paid ` và `FINSHED`.
- **Miền được phép (allowed/expected domain):** những giá trị hoặc điều kiện được nghiệp vụ, hợp đồng dữ liệu, tài liệu chuẩn hay bảng tham chiếu có thẩm quyền quy định. Ví dụ chỉ chấp nhận `PAID`, `FAILED`, `PENDING`.

Miền quan sát được khác miền cho phép **chưa đủ chứng minh bản ghi sai**: quy tắc có thể vừa thay đổi, phiên bản dịch vụ có thể khác hoặc nguồn tham chiếu chưa cập nhật. Mặt khác, một giá trị thuộc miền cho phép vẫn có thể **không chính xác** nếu sự kiện thực tế khác với trạng thái đang lưu.

| Loại thuộc tính | Miền quan sát và miền kỳ vọng thường được biểu diễn thế nào? | Ví dụ dấu hiệu cần kiểm tra |
| --- | --- | --- |
| **Phân loại hữu hạn** | Danh sách mã trạng thái, phương thức thanh toán, kênh bán | Mã chưa đăng ký, mã lỗi chính tả, giá trị mặc định `UNKNOWN` tăng cao |
| **Định danh** | Chuỗi có quy tắc cấu trúc và quan hệ tham chiếu; cardinality thường cao | `order_id` trống, khóa trùng trong bảng yêu cầu một dòng/đơn |
| **Số đo** | Khoảng, đơn vị, độ chính xác, điều kiện theo nghiệp vụ | Số âm không được phép, giá trị 0 tăng đột biến, đỉnh phân phối tại 999999 |
| **Ngày/giờ** | Khoảng thời gian hiệu lực, múi giờ, thứ tự các mốc sự kiện | Sự kiện ở tương lai bất hợp lý, ngày mặc định `1970-01-01`, độ trễ tăng |
| **Văn bản tự do** | Quy tắc độ dài, ký tự, ngôn ngữ, mức độ đầy đủ; khó có danh sách đóng | Chuỗi rỗng, chỉ dấu cách, placeholder `N/A`, văn bản bị cắt ở cùng độ dài |

Với trường `amount_vnd`, miền `NUMERIC(18,2)` là giới hạn kiểu dữ liệu, **không phải** miền nghiệp vụ. Một khoản hoàn tiền có thể cho phép số âm, trong khi tiền phải thu của đơn hàng có thể chỉ chấp nhận giá trị không âm. Cần định nghĩa quy tắc theo `transaction_type` hoặc trạng thái, không áp một cận chung vô điều kiện.

### Ba câu hỏi trước khi profiling

1. **Một dòng dữ liệu đại diện cho điều gì (*grain*)?** Một đơn hàng, dòng hàng, lần thay đổi trạng thái hay sự kiện thanh toán? Không có grain thì số lần xuất hiện chưa có ý nghĩa nghiệp vụ.
2. **Phạm vi quan sát là gì?** Hệ thống nguồn, tập khách hàng, phiên bản schema, kênh, khu vực và khoảng thời gian nào? Phân phối chung có thể che đi lỗi chỉ xảy ra ở một phân nhóm.
3. **Nguồn nào định nghĩa miền kỳ vọng?** API contract, quy tắc đã phê duyệt, danh mục mã có hiệu lực hay dữ liệu đối soát? Cần biết phiên bản và thời điểm hiệu lực của nguồn chuẩn.

## 2. Tần suất, giá trị phổ biến và các chỉ số cơ bản

**Tần suất tuyệt đối** của giá trị `v` là số bản ghi có giá trị đó trong tập đánh giá. **Tần suất tương đối** là tỷ lệ số bản ghi đó trên tổng bản ghi thích hợp:

\[
f(v) = \frac{n(v)}{N}\times 100\%
\]

Trong đó `n(v)` là số dòng mang giá trị `v`, còn `N` là **mẫu số được công bố rõ**: tổng dòng đầu vào, tổng dòng không thiếu hoặc tổng thực thể duy nhất tùy câu hỏi. Cần nêu mẫu số mỗi lần báo cáo; không thể so sánh trực tiếp hai tỷ lệ nếu một tỷ lệ loại `NULL` và tỷ lệ kia giữ lại `NULL`.

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `row_count` | Số dòng được khảo sát | Phân biệt dòng vật lý với thực thể duy nhất |
| `missing_count`, `missing_rate` | Số và tỷ lệ giá trị bị xem là thiếu | Quy định rõ `NULL`, chuỗi rỗng, chỉ dấu cách và placeholder có được tính là thiếu không |
| `distinct_count` | Số giá trị phân biệt | `COUNT(DISTINCT col)` trong SQL bỏ qua `NULL`; số phân biệt thay đổi sau chuẩn hóa |
| `frequency_count`, `frequency_pct` | Số và tỷ lệ của từng giá trị | Cần giữ cả giá trị hiếm, không chỉ Top-K |
| **Mode** | Giá trị hoặc các giá trị xuất hiện nhiều nhất | Có thể có nhiều mode cùng tần suất; mode phổ biến không có nghĩa là giá trị đúng |
| `top_k_coverage` | Phần trăm số dòng thuộc K giá trị phổ biến nhất | Có ích với dữ liệu phân loại; dễ che phần đuôi bất thường |
| `invalid_domain_rate` | Tỷ lệ nằm ngoài miền được phép | Chỉ có ý nghĩa khi miền kỳ vọng phù hợp ngữ cảnh và được cập nhật |
| `rare_value_count` | Số giá trị có tần suất thấp theo tiêu chí định trước | Hiếm không tự động là sai, đặc biệt với mã đơn hoặc sự kiện hiếm |

Với cột định danh có nhiều giá trị gần như chỉ xuất hiện một lần, bảng Top-10 ít hữu ích hơn kiểm tra **tỷ lệ trùng khóa** và độ bao phủ. Với cột trạng thái chỉ có vài giá trị, thay đổi từ 95% `PAID` xuống 70% có thể là tín hiệu đáng điều tra. Với trường văn bản chứa thông tin cá nhân, không nên xuất các giá trị phổ biến ra dashboard hoặc log nếu không có quyền và lý do nghiệp vụ rõ ràng.

## 3. Ví dụ: cùng một cột, hai bức tranh phân phối

Giả sử tập khảo sát có **1.000 dòng đơn hàng**, gồm các giá trị gốc của `order_status`:

| Giá trị gốc | Số dòng | Tỷ lệ trên 1.000 dòng |
| --- | ---: | ---: |
| `PAID` | 940 | 94,0% |
| `FAILED` | 40 | 4,0% |
| `PENDING` | 10 | 1,0% |
| ` paid ` (có dấu cách và chữ thường) | 6 | 0,6% |
| `NULL` | 3 | 0,3% |
| `FINSHED` (sai mã so với danh mục) | 1 | 0,1% |
| **Tổng** | **1.000** | **100%** |

Nếu hợp đồng dữ liệu cho phép chuẩn hóa `TRIM` và chuyển chữ hoa, phân phối **sau chuẩn hóa** là:

| Giá trị chuẩn hóa | Số dòng | Diễn giải |
| --- | ---: | --- |
| `PAID` | 946 | Gồm 940 giá trị chuẩn và 6 biến thể định dạng |
| `FAILED` | 40 | Thuộc miền cho phép |
| `PENDING` | 10 | Thuộc miền cho phép |
| `NULL` | 3 | Thiếu trạng thái |
| `FINSHED` | 1 | Ngoài miền cho phép |

Như vậy, **6 dòng** có vấn đề định dạng/canonicalization, **3 dòng** thiếu giá trị, **1 dòng** có mã ngoài miền. Nếu hợp đồng yêu cầu lưu **chính xác** dạng chữ hoa không có khoảng trắng, cả 6 dòng biến thể vẫn là vi phạm contract, dù ánh xạ được về `PAID`. Nếu contract cho phép các biến thể khi nhập, chúng có thể được chấp nhận sau chuẩn hóa nhưng cần theo dõi nguồn phát sinh.

Trong ví dụ này:

- Số giá trị phân biệt **không tính `NULL`** là **5** trước chuẩn hóa (`PAID`, `FAILED`, `PENDING`, ` paid `, `FINSHED`) và **4** sau chuẩn hóa.
- Mode trước và sau chuẩn hóa đều là `PAID`; tỷ lệ mode từ **94,0%** lên **94,6%**.
- Tỷ lệ trạng thái bị thiếu = `3/1000 = 0,3%`; tỷ lệ ngoài miền sau chuẩn hóa = `1/1000 = 0,1%`.

Không nên gộp ba loại vấn đề thành một tỷ lệ “lỗi” khi chưa định nghĩa mục đích phép đo. Quan trọng hơn, **đơn ở trạng thái `PAID` không nhất thiết đã thanh toán thật**; xác thực tính chính xác cần đối chiếu với giao dịch có thẩm quyền, không thể suy ra từ tần suất.

## 4. Quy trình profiling có thể tái hiện

```mermaid
flowchart TD
    A["Chọn grain, phạm vi và cửa sổ thời gian"] --> B["Giữ giá trị gốc và khảo sát NULL / blank"]
    B --> C["Đếm phân biệt, tần suất và Top-K"]
    C --> D["Chuẩn hóa theo contract đã duyệt"]
    D --> E["So với miền tham chiếu có hiệu lực"]
    E --> F["So sánh theo nguồn, nhóm và thời gian"]
    F --> G["Phân loại bất thường, xác minh với nghiệp vụ"]
    G --> H["Lập quy tắc, chỉ số và cảnh báo pipeline"]
```

Một bản kết quả profiling nên lưu tối thiểu: tên bảng/nguồn, trường, *grain*, số dòng quan sát, cách lấy mẫu, khoảng thời gian, thời điểm chạy, phiên bản quy tắc chuẩn hóa, phiên bản miền tham chiếu, mẫu số, số lượng và tỷ lệ của từng nhóm. Thông tin đó giúp giải thích vì sao hai lần chạy cùng câu SQL cho kết quả khác nhau.

Nên làm **hai lượt thống kê**: lượt đầu trên dữ liệu gốc để thấy lỗi mã hóa/nhập liệu; lượt sau trên dữ liệu đã chuẩn hóa theo quy tắc được duyệt. Nếu chỉ thống kê giá trị đã chuẩn hóa, các biến thể gốc biến mất và ta mất khả năng điều tra hệ thống sinh lỗi.

### Chọn tập dữ liệu cần đo

- **Toàn bộ dữ liệu:** phù hợp khi quy mô cho phép và cần chính xác, đặc biệt để phát hiện giá trị rất hiếm.
- **Theo batch hoặc cửa sổ thời gian:** phù hợp giám sát vận hành; phải dùng cùng định nghĩa batch và chỉ so sánh các cửa sổ đã đủ dữ liệu.
- **Lấy mẫu:** hữu ích để khám phá nhanh tập lớn, nhưng mẫu nhỏ dễ bỏ sót giá trị hiếm; nên lấy mẫu phù hợp theo nguồn/kênh và ghi rõ số lượng, cách lấy mẫu, seed hoặc định danh snapshot nếu cần tái hiện.

Ví dụ, giá trị lỗi xuất hiện ở tỷ lệ **0,1%** có khả năng không được chọn trong một mẫu ngẫu nhiên nhỏ. Vì vậy **không tìm thấy lỗi trong mẫu không chứng minh toàn bộ dữ liệu không có lỗi**. Các kiểm soát quan trọng như mã thanh toán không hợp lệ hoặc bản ghi trùng gây chuyển tiền cần kiểm tra trên tập thích hợp thay vì chỉ dựa vào mẫu khám phá.

## 5. Thực hành SQL: khảo sát miền giá trị thô

Các ví dụ dưới đây dùng **PostgreSQL** và giả định bảng `staging_orders` có một dòng vật lý cho mỗi bản ghi trong tập tiếp nhận:

```text
staging_orders(
    order_id TEXT,
    order_status TEXT,
    sales_channel TEXT,
    amount_vnd NUMERIC(18, 2),
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)
```

Trong các truy vấn, khảo sát batch tiếp nhận từ **01/12/2026 00:00** đến trước **08/12/2026 00:00**, múi giờ Việt Nam. Đây là một cửa sổ minh họa; khi triển khai, chọn cửa sổ dựa trên lịch nạp và SLA của nguồn. Cần hiểu rằng `ingested_at` chọn **dữ liệu đã đến hệ thống**; sự kiện chưa được nhận sẽ không nằm trong tập này.

### 5.1. Đếm giá trị gốc, kể cả `NULL`

```sql
SELECT
    order_status AS raw_status,
    COUNT(*) AS frequency_count,
    ROUND(
        100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2
    ) AS frequency_pct
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
GROUP BY order_status
ORDER BY frequency_count DESC, raw_status NULLS LAST;
```

`GROUP BY order_status` tạo **một nhóm cho các giá trị `NULL`**. `COUNT(*)` đếm cả các dòng này; trái lại `COUNT(order_status)` sẽ bỏ chúng. Biểu thức `SUM(COUNT(*)) OVER ()` tính tổng số dòng của tất cả nhóm, làm mẫu số của phần trăm; `NULLIF(..., 0)` ngăn chia cho 0. Nếu không có dòng trong batch, truy vấn không trả nhóm nào: hệ thống giám sát nên ghi nhận **batch rỗng** riêng.

Trước khi chuẩn hóa, nên quan sát `NULL`, `''`, `' '` và `'PAID '` **riêng**. Việc `TRIM` rồi đếm ngay có thể làm mất dấu hiệu có giá trị gốc sai chuẩn. Cũng cần phân biệt chuẩn hóa chữ hoa/thường với thay đổi ý nghĩa nghiệp vụ: hai mã gần giống chưa chắc tương đương.

### 5.2. Cardinality, thiếu dữ liệu và tỷ lệ missing

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(order_status) AS non_null_count,
    COUNT(*) FILTER (
        WHERE order_status IS NULL OR BTRIM(order_status) = ''
    ) AS missing_count,
    COUNT(DISTINCT order_status) AS raw_distinct_count,
    COUNT(DISTINCT NULLIF(UPPER(BTRIM(order_status)), ''))
        AS normalized_distinct_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE order_status IS NULL OR BTRIM(order_status) = ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS missing_pct
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07';
```

`COUNT(DISTINCT ...)` bỏ `NULL` theo ngữ nghĩa SQL. Do đó con số `normalized_distinct_count` **không bao gồm nhóm thiếu**, và không nên công bố “chỉ có bốn trạng thái” mà quên các giá trị thiếu. `BTRIM` bỏ khoảng trắng thông thường ở hai đầu, nhưng không mặc định xử lý mọi ký tự khoảng trắng Unicode hoặc biến thể mã hóa. Quy tắc chuẩn hóa phải được xác định theo contract, bảng mã và nguồn dữ liệu thực tế.

### 5.3. Đối chiếu với miền cho phép, không mất bản ghi lỗi

Giả định tập trạng thái được duyệt trong batch là `PAID`, `FAILED`, `PENDING`, và contract yêu cầu lưu mã chữ hoa không có khoảng trắng ở hai đầu. Truy vấn dùng bảng `VALUES` để minh họa; trong hệ thống thật nên đọc bảng tham chiếu có chủ sở hữu, phiên bản và thời gian hiệu lực:

```sql
WITH allowed(status_code) AS (
    VALUES ('PAID'), ('FAILED'), ('PENDING')
),
normalized AS (
    SELECT
        order_id,
        order_status AS raw_status,
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
),
classified AS (
    SELECT
        n.*,
        CASE
            WHEN n.canonical_status IS NULL THEN 'MISSING'
            WHEN a.status_code IS NULL THEN 'OUT_OF_DOMAIN'
            WHEN n.raw_status IS DISTINCT FROM n.canonical_status
                THEN 'FORMAT_VARIANT'
            ELSE 'VALID'
        END AS quality_flag
    FROM normalized AS n
    LEFT JOIN allowed AS a
      ON a.status_code = n.canonical_status
)
SELECT
    quality_flag,
    COUNT(*) AS row_count,
    ROUND(
        100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2
    ) AS pct_of_batch
FROM classified
GROUP BY quality_flag
ORDER BY row_count DESC, quality_flag;
```

Thứ tự trong `CASE` có ý nghĩa: xét **thiếu** trước, rồi **ngoài miền**, sau đó mới xét **biến thể định dạng**. Nhờ thế, ví dụ `FINSHED` nằm ở `OUT_OF_DOMAIN`, còn ` paid ` nằm ở `FORMAT_VARIANT` khi có thể chuẩn hóa về `PAID`. Nếu dữ liệu có nhiều loại lỗi đồng thời, một nhãn loại trừ nhau này chỉ dùng để **tóm tắt**; nên lưu thêm các cờ lỗi độc lập để không bỏ mất thông tin.

**Không dùng kết quả `FORMAT_VARIANT` như bằng chứng bản ghi đã thanh toán thành công.** Kết luận đó cần đối chiếu với sự kiện thanh toán, còn quy tắc trên chỉ đánh giá miền và chuẩn hóa. Nếu bộ mã được phép thay đổi theo thời gian hoặc nguồn, phép nối `allowed` còn phải xét `event_at`, `source_system` và phiên bản tham chiếu tương ứng.

## 6. Top-K, mode và phần đuôi phân phối

Truy vấn sau tìm những **mức tần suất cao nhất** sau chuẩn hóa, gồm các giá trị đồng hạng. `DENSE_RANK` giúp không tự ý loại bớt các nhóm có cùng số lần xuất hiện:

```sql
WITH frequency AS (
    SELECT
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status,
        COUNT(*) AS frequency_count
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
    GROUP BY NULLIF(UPPER(BTRIM(order_status)), '')
),
ranked AS (
    SELECT
        canonical_status,
        frequency_count,
        DENSE_RANK() OVER (ORDER BY frequency_count DESC) AS frequency_rank,
        ROUND(
            100.0 * frequency_count
            / NULLIF(SUM(frequency_count) OVER (), 0), 2
        ) AS frequency_pct
    FROM frequency
)
SELECT canonical_status, frequency_count, frequency_pct,
       frequency_rank
FROM ranked
WHERE frequency_rank <= 3
ORDER BY frequency_rank, canonical_status NULLS LAST;
```

**Cách diễn giải:**

- `frequency_rank = 1` xác định mode; nếu nhiều giá trị có cùng tần suất cao nhất, tất cả là mode.
- `DENSE_RANK <= 3` lấy **ba mức tần suất đầu tiên**, có thể trả **hơn ba giá trị** khi có hòa. Nếu sản phẩm cần **đúng ba hàng**, dùng `ROW_NUMBER` với quy tắc phá hòa rõ ràng và chấp nhận rằng các giá trị hòa có thể bị cắt.
- `NULL` vẫn được giữ như một nhóm thiếu. Nếu thống kê Top-K chỉ trên giá trị hợp lệ, phải lọc rõ nhóm thiếu/ngoài miền **và công bố mẫu số mới**.
- Top-K che khuất **đuôi dài (*long tail*)**: một mã lỗi chỉ xuất hiện một lần sẽ không lọt Top-3 nhưng vẫn có thể khiến giao dịch quan trọng bị từ chối. Hãy lưu cả thống kê phần đuôi và nhóm `OTHER` khi vẽ biểu đồ.

Với cột có nhiều giá trị phân biệt (ví dụ địa chỉ, định danh, mã tham chiếu), có thể tìm **giá trị lặp nhiều nhất** để điều tra mặc định bất thường hoặc gắn trùng, nhưng cần giới hạn dữ liệu cá nhân trong kết quả. Với cột có ít giá trị như `is_active`, tỷ lệ Top-1 quá cao không tự động là bất thường; có thể phản ánh quy trình bình thường.

### Các cách xem đuôi phân phối

| Phép quan sát | Câu hỏi thực tế |
| --- | --- |
| Bao nhiêu giá trị chỉ xuất hiện một lần? | Có mã phát sinh tự do, typo, key gần như duy nhất hoặc dữ liệu phân loại bị nhiễu? |
| Bao nhiêu bản ghi nằm ngoài Top-5? | Có sự phân tán mới so với kỳ trước không? |
| Các mã hiếm nằm ở nguồn hay kênh nào? | Lỗi tập trung ở phiên bản ứng dụng hoặc tích hợp mới? |
| Top-1 biến động bao nhiêu theo ngày? | Hành vi thay đổi hay pipeline đang làm rơi một nhóm trạng thái? |
| Giá trị `UNKNOWN`, `N/A`, `0`, `1970-01-01` xuất hiện khi nào? | Có luồng dùng mặc định để che thiếu dữ liệu thật không? |

Một giá trị hiếm có thể hợp lệ nhưng vẫn đáng quan sát, chẳng hạn giao dịch hoàn tiền giá trị lớn. Trái lại, một giá trị rất phổ biến như `UNKNOWN` có thể là vấn đề nghiêm trọng nếu trường đó bắt buộc và ảnh hưởng phân tích.

## 7. Phân phối theo nhóm và thời gian: tìm lỗi bị che khuất

Phân phối toàn bộ dataset có thể ổn định trong khi một nguồn lỗi tăng mạnh. Ví dụ 99% dữ liệu đến từ kênh Web có trạng thái chuẩn, nhưng 1% đến từ tích hợp mới chứa 30% mã ngoài miền. Tỷ lệ lỗi toàn bộ chỉ khoảng 0,3%, dễ bị bỏ qua nếu không chia nhóm.

Để xem tỷ lệ giá trị ngoài miền và thiếu theo kênh:

```sql
WITH batch AS (
    SELECT
        sales_channel,
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
)
SELECT
    sales_channel,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE canonical_status IS NULL
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE canonical_status IS NOT NULL
          AND canonical_status NOT IN ('PAID', 'FAILED', 'PENDING')
    ) AS out_of_domain_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE canonical_status IS NOT NULL
              AND canonical_status NOT IN ('PAID', 'FAILED', 'PENDING')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS out_of_domain_pct
FROM batch
GROUP BY sales_channel
ORDER BY out_of_domain_pct DESC NULLS LAST, total_rows DESC;
```

Ở đây `NOT IN` được áp dụng sau điều kiện `canonical_status IS NOT NULL`, để phân biệt thiếu với ngoài miền. Nếu danh mục trạng thái thật lưu ở bảng tham chiếu, ưu tiên `LEFT JOIN`/`NOT EXISTS` với đúng phiên bản và thời gian hiệu lực. Nếu một kênh có ít bản ghi, tỷ lệ 50% dựa trên 2 dòng khác rất nhiều với 50% dựa trên 20.000 dòng: phải hiển thị **số lượng cùng tỷ lệ**.

Các chiều phân nhóm hữu ích gồm: `source_system`, `sales_channel`, khu vực, phiên bản schema, ngày/hour sự kiện, ngày ingest, phân khúc sản phẩm và loại giao dịch. Chọn chiều phục vụ giả thuyết điều tra; tránh chia quá nhỏ làm các nhóm có số lượng thấp và nhiễu.

### So sánh các cửa sổ thời gian tương đương

Có thể tính tần suất từng trạng thái theo ngày **tiếp nhận** để thấy pipeline nhận gì mỗi ngày:

```sql
WITH daily AS (
    SELECT
        (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS ingestion_day_vn,
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
)
SELECT
    ingestion_day_vn,
    canonical_status,
    COUNT(*) AS frequency_count,
    ROUND(
        100.0 * COUNT(*)
        / NULLIF(SUM(COUNT(*)) OVER (PARTITION BY ingestion_day_vn), 0),
        2
    ) AS pct_of_day
FROM daily
GROUP BY ingestion_day_vn, canonical_status
ORDER BY ingestion_day_vn, frequency_count DESC, canonical_status;
```

Khi phân tích **nghiệp vụ xảy ra ngày nào**, dùng `event_at` thay vì `ingested_at` và cần tính đến bản ghi đến muộn. Không so sánh ngày hiện tại mới có một phần dữ liệu với ngày đã chốt, cũng không nhầm sụt giảm vào cuối tuần hay ngày lễ với lỗi hệ thống. Nếu không có dòng nào trong ngày, truy vấn trên **không tự phát sinh ngày có 0 bản ghi**; muốn phát hiện ngày thiếu dữ liệu cần đối chiếu với lịch kỳ vọng hoặc tạo lịch ngày đầy đủ.

## 8. Miền số: histogram, phân vị và các điểm tụ bất thường

Với dữ liệu số liên tục, liệt kê mọi giá trị không có nhiều ý nghĩa. Ta thường kết hợp **min/max, trung bình, trung vị, phân vị, tỷ lệ 0/âm/NULL và histogram**. Các phép đo này chỉ là bước khảo sát; việc một số nằm ở cực trị thống kê không có nghĩa nó vi phạm quy tắc nghiệp vụ.

### 8.1. Thống kê số tiền đơn hàng

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(amount_vnd) AS non_null_amount_count,
    COUNT(*) FILTER (WHERE amount_vnd IS NULL) AS missing_amount_count,
    COUNT(*) FILTER (WHERE amount_vnd = 0) AS zero_amount_count,
    COUNT(*) FILTER (WHERE amount_vnd < 0) AS negative_amount_count,
    MIN(amount_vnd) AS min_amount_vnd,
    MAX(amount_vnd) AS max_amount_vnd,
    ROUND(AVG(amount_vnd), 2) AS mean_amount_vnd,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY amount_vnd::double precision
    ) AS median_amount_vnd,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY amount_vnd::double precision
    ) AS p95_amount_vnd
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07';
```

`PERCENTILE_CONT` nội suy phân vị và phép ép kiểu `double precision` phù hợp **khảo sát**, nhưng có thể làm mất độ chính xác với số tiền rất lớn; các phép tính, đối soát tài chính chính thức nên dùng `NUMERIC` và quy tắc tiền tệ được định nghĩa rõ. Trung bình có thể tăng mạnh vì một số đơn rất lớn, trong khi trung vị gần như không đổi; phải xem cả hai và phân nhóm theo loại đơn.

### 8.2. Phân nhóm histogram có dải ngoài cận

```sql
SELECT
    WIDTH_BUCKET(
        amount_vnd, 0::numeric, 1000000::numeric, 10
    ) AS bucket_no,
    COUNT(*) AS frequency_count
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
  AND amount_vnd IS NOT NULL
GROUP BY bucket_no
ORDER BY bucket_no;
```

Trong ví dụ, các bucket `1..10` lần lượt biểu diễn các khoảng rộng **100.000 VND** từ `0` đến **dưới** `1.000.000 VND`. Bucket `0` chứa số nhỏ hơn `0`; bucket `11` chứa số từ `1.000.000` trở lên. **`NULL` không xuất hiện trong histogram** vì đã được lọc; phải theo dõi thiếu dữ liệu riêng. Nếu dữ liệu có đuôi dài, có thể dùng thang log hoặc phân vị để quan sát chi tiết, nhưng cần chỉ rõ cách phân nhóm và không xóa các giá trị ngoài khoảng.

### 8.3. Các mẫu số học đáng điều tra

- Một cột số tiền có **nhiều số 0 bất thường** có thể là dữ liệu chưa tính xong hoặc ưu đãi 100%; phải xem loại giao dịch trước khi đánh dấu sai.
- Một đỉnh sắc ở `999999`, `-1` hoặc `9999-12-31` có thể là **giá trị sentinel/mặc định** hoặc hoàn toàn hợp lệ theo contract; cần xác minh nguồn phát.
- Phân phối có hai cụm xa nhau có thể phản ánh hai nhóm sản phẩm/kênh khác nhau, cũng có thể do trộn **VND với đơn vị nghìn VND**.
- Độ lệch cực lớn có thể do sai dấu thập phân, nhân bản khi `JOIN`, lỗi chuyển đổi đơn vị hoặc thay đổi cơ cấu khách hàng.
- Cardinality số tiền giảm đột ngột có thể do làm tròn mất độ chính xác, lỗi parse hoặc sử dụng giá trị mặc định.

Đối với các nhóm tiền tệ, không so trực tiếp số tiền khác đơn vị: phải quy đổi theo **quy tắc tỷ giá và thời điểm áp dụng** nếu nghiệp vụ cho phép. Histogram và phân vị không tự xác nhận tính chính xác của từng giao dịch; đối chiếu giao dịch cần nguồn độc lập.

## 9. Miền thời gian: ngày phổ biến, thời điểm bất thường và độ trễ

Trường thời gian có thể được khảo sát theo giờ/ngày trong tuần, năm, giá trị min/max, tỷ lệ trống, mốc mặc định và khoảng cách giữa các sự kiện. Cần phân biệt **thời điểm sự kiện (`event_at`)** và **thời điểm nhận (`ingested_at`)**; chúng trả lời các câu hỏi khác nhau.

Giả sử nghiệp vụ dự kiến bản ghi được nhận tối đa **15 phút** sau sự kiện và chấp nhận sai lệch đồng hồ nguồn **5 phút**. Đây là ngưỡng minh họa, chỉ được dùng khi phù hợp SLA và tính chất nguồn:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_timestamp_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
          AND ingested_at < event_at - INTERVAL '5 minutes'
    ) AS suspicious_future_event_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
          AND ingested_at - event_at > INTERVAL '15 minutes'
    ) AS late_ingestion_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS p95_event_to_ingestion_minutes
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07';
```

`p95_event_to_ingestion_minutes` tính trên dòng có đủ hai timestamp; nó có thể chứa độ trễ âm khi đồng hồ nguồn lệch. Cần kiểm tra cả phần đuôi âm, phần đuôi dương và **mẫu số hợp lệ** trước khi công bố. Nếu muốn đo đến lúc dashboard có dữ liệu, phải có thêm thời điểm dữ liệu được **commit/sẵn sàng tiêu thụ** ở hệ thống đích: `ingested_at` chỉ phản ánh khâu tiếp nhận.

Phân phối số đơn theo giờ có thể biến đổi theo múi giờ và lịch làm việc; luôn xác định múi giờ hiển thị trước khi kết luận “đột ngột không có giao dịch lúc 0 giờ”. Với quy trình chạy theo lô hằng ngày, khoảng trống vài giờ có thể bình thường. Một bảng lịch sử từ năm trước không bị xem là kém kịp thời chỉ vì `event_at` cũ; tính kịp thời phụ thuộc **hạn chót và mục đích sử dụng**.

## 10. Phát hiện thay đổi phân phối và giá trị mới

Profiling tại một thời điểm giúp biết tình trạng hiện tại; **theo dõi biến động (distribution drift)** giúp phát hiện thay đổi qua thời gian. Không phải mọi thay đổi là lỗi: ra mắt sản phẩm mới, điều chỉnh trạng thái nghiệp vụ, mùa vụ hay chương trình khuyến mại đều có thể làm phân phối thay đổi hợp lệ.

### 10.1. So sánh bảng tần suất giữa hai kỳ

Giả sử nguồn có ba mã hợp lệ `PAID`, `FAILED`, `PENDING`:

| Trạng thái | Kỳ chuẩn | Kỳ hiện tại | Thay đổi điểm phần trăm |
| --- | ---: | ---: | ---: |
| `PAID` | 90% | 80% | -10 |
| `FAILED` | 8% | 18% | +10 |
| `PENDING` | 2% | 2% | 0 |

Sự chuyển dịch 10 điểm phần trăm từ `PAID` sang `FAILED` có thể là lỗi thanh toán thật, thay đổi tỷ lệ khách mới hoặc mapping trạng thái ở một nguồn tích hợp. Cần đối chiếu số đơn, phân nhóm theo kênh và xác minh với nguồn giao dịch trước khi kết luận.

Một chỉ số định lượng đơn giản để so sánh hai phân phối trên **cùng tập nhãn** là *total variation distance*:

\[
D_{TV}(P,Q)=\frac{1}{2}\sum_{c\in C}|P(c)-Q(c)|
\]

Với các tỷ lệ biểu diễn trong đoạn `[0,1]`, chỉ số từ `0` (hai phân phối giống nhau) đến `1` (không có khối xác suất trùng nhau). Với bảng trên: `(|0,90-0,80| + |0,08-0,18| + |0,02-0,02|)/2 = 0,10`. Đây là **độ lớn thay đổi**, không phải xác suất lỗi hay bằng chứng nguyên nhân.

Muốn so sánh có ý nghĩa, phải:

1. Cố định cùng **định nghĩa nhóm**, đơn vị, trạng thái và grain; tính cả nhóm `NULL`/`OTHER`/giá trị mới nếu có.
2. Chọn cửa sổ tương đương về ngày trong tuần, thời điểm chốt và nguồn; không trộn batch chưa hoàn tất với batch đầy đủ.
3. Quan sát song song **số lượng tuyệt đối**, tỷ lệ và kích thước mẫu. Cùng mức thay đổi 10 điểm phần trăm có độ tin cậy rất khác nhau khi N=10 và N=100.000.
4. Kiểm tra sự thay đổi hợp lệ do phát hành phiên bản, quy trình nghiệp vụ, chiến dịch hoặc danh mục tham chiếu mới.
5. Khi cảnh báo lặp lại, xác định **ngưỡng theo mức ảnh hưởng nghiệp vụ**, thử trên dữ liệu lịch sử, giảm báo động giả; không đặt một ngưỡng tùy ý cho mọi cột.

### 10.2. Ba loại cảnh báo cần tách biệt

| Loại cảnh báo | Ví dụ | Phương pháp xác minh |
| --- | --- | --- |
| **Xuất hiện giá trị mới** | `order_status='COMPLETE'` lần đầu thấy | Đối chiếu phiên bản hợp đồng và lịch sử thay đổi danh mục; kiểm tra bản ghi nguồn |
| **Giá trị hợp lệ đổi tần suất bất thường** | `FAILED` từ 8% lên 18% | So nhóm, cửa sổ thời gian, lỗi thanh toán và thay đổi sản phẩm |
| **Miền biến mất / dữ liệu thiếu** | Trạng thái `PENDING` đột nhiên về 0, tổng đơn giảm mạnh | Kiểm tra số bản ghi nguồn, thời điểm ingest, filter, schema và logic chuyển trạng thái |

**Không thấy một giá trị trong batch nhỏ không có nghĩa giá trị đó đã bị loại khỏi hệ thống.** Khi giám sát danh mục thay đổi, nên lưu cả `first_seen_at`, `last_seen_at`, số lượng, nguồn, trạng thái phê duyệt và phiên bản contract để giải thích thay đổi.

## 11. Thực hành Java: đếm tần suất và phân loại miền

Java có thể dùng cho kiểm tra tại API, consumer hoặc một job profiling. Ví dụ Java 17+ sau đếm tần suất trên danh sách trạng thái, phân biệt **nhóm thiếu** bằng một kiểu khóa riêng để tránh nhầm với chuỗi sentinel như `"<NULL>"` vốn cũng có thể là dữ liệu thật:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class StatusProfiler {
    record Category(String value, boolean missing) {}

    record Profile(long total, long missing, long outOfDomain,
                   Map<Category, Long> frequencies) {}

    private static final Set<String> ALLOWED =
        Set.of("PAID", "FAILED", "PENDING");

    static Category categorize(String raw) {
        if (raw == null || raw.strip().isEmpty()) {
            return new Category(null, true);
        }
        return new Category(raw.strip().toUpperCase(Locale.ROOT), false);
    }

    static Profile profile(List<String> rawStatuses) {
        Map<Category, Long> counts = rawStatuses.stream()
            .map(StatusProfiler::categorize)
            .collect(Collectors.groupingBy(
                category -> category, Collectors.counting()
            ));

        long missing = counts.getOrDefault(new Category(null, true), 0L);
        long invalid = counts.entrySet().stream()
            .filter(entry -> !entry.getKey().missing()
                && !ALLOWED.contains(entry.getKey().value()))
            .mapToLong(Map.Entry::getValue)
            .sum();

        return new Profile(rawStatuses.size(), missing, invalid,
                           Map.copyOf(counts));
    }

    public static void main(String[] args) {
        List<String> sample = Arrays.asList(
            "PAID", " paid ", "FAILED", null, "FINSHED"
        );
        Profile result = profile(sample);
        System.out.println("Total: " + result.total());
        System.out.println("Missing: " + result.missing());
        System.out.println("Out of domain: " + result.outOfDomain());
        System.out.println("Frequencies: " + result.frequencies());
    }
}
```

**Kết quả kỳ vọng:** `total = 5`, `missing = 1`, `outOfDomain = 1`; nhóm `PAID` sau chuẩn hóa có tần suất `2`. Thứ tự in của `Map` không được đảm bảo, nên khi tạo báo cáo Top-K cần sắp xếp tường minh theo số lần xuất hiện và quy tắc phá hòa.

`String.strip()` và `Locale.ROOT` phù hợp cho ví dụ mã ASCII `PAID/FAILED/PENDING`, nhưng chưa bảo đảm chuẩn hóa mọi biến thể Unicode hoặc dấu cách đặc biệt; với dữ liệu thật cần nhất quán giữa Java, SQL và hợp đồng dữ liệu. Một bước chuẩn hóa có thể làm mất dấu vết mã gốc; nên **giữ cả giá trị raw và canonical** khi ghi nhận lỗi để phân tích nguồn sinh ra biến thể.

**Giới hạn vận hành:** Cách đếm bằng `Map` giữ một mục cho mỗi giá trị phân biệt, sử dụng bộ nhớ xấp xỉ theo số lượng giá trị phân biệt `U`, không phù hợp để nạp vô hạn định danh vào RAM. Với dữ liệu rất lớn, dùng aggregation trên DB, phân vùng và cơ chế streaming/state store phù hợp; cân nhắc thuật toán đếm xấp xỉ như HyperLogLog để **ước lượng cardinality** khi không cần độ chính xác tuyệt đối. Các quy tắc xử lý tài chính và phát hiện mã cấm phải dùng kiểm tra chính xác ở điểm cần thiết.

## 12. Biến kết quả profiling thành quy tắc và giám sát pipeline

Phân tích miền là bước **khảo sát**, còn quy tắc chất lượng dùng để đưa ra hành động có thể lặp lại. Không nên lấy mọi giá trị hiếm hay mọi biến động nhỏ làm sự cố. Ví dụ một pipeline đơn hàng có thể đặt mục tiêu minh họa như sau:

| Tín hiệu | Định nghĩa đo | Hành động đề xuất |
| --- | --- | --- |
| Missing status | Dòng có `NULL` hoặc chuỗi trống sau quy tắc chuẩn hóa / tổng dòng của batch | Cách ly nếu trạng thái bắt buộc; điều tra nguồn và theo dõi tỷ lệ theo kênh |
| Outside allowed domain | Dòng có mã chuẩn hóa không thuộc bộ mã đang có hiệu lực / tổng dòng đủ mã | Giữ raw, mã lỗi và version danh mục; xác minh thay đổi contract |
| Format variant | Dòng có mã sau chuẩn hóa hợp lệ nhưng raw khác canonical / tổng dòng | Chặn hoặc tự sửa theo contract; theo dõi nguồn tạo biến thể |
| Top-1 concentration | Tần suất mode / tổng dòng trong phạm vi cùng grain | Cảnh báo thay đổi lớn so với baseline tương đương; kiểm tra số lượng và cơ cấu |
| New category count | Số giá trị chuẩn hóa lần đầu xuất hiện trong kỳ | Đối chiếu hệ thống đăng ký mã và lịch phát hành |
| Rare invalid values | Số mã ngoài miền chỉ xuất hiện ít lần nhưng có tác động | Không bỏ qua vì nằm ngoài Top-K; ưu tiên theo rủi ro |
| Numeric sentinel ratio | Dòng chứa giá trị mặc định đã được quy định là không hợp lệ / tổng dòng áp dụng | Phát hiện lỗi mapping hoặc lấp thiếu bằng giá trị mặc định |
| Profile freshness | Thời gian giữa lúc cửa sổ dữ liệu được chốt và lúc báo cáo profiling hoàn tất | Theo dõi SLA, retry, backfill và phiên bản kết quả |

Các ngưỡng phải lấy từ mục tiêu nghiệp vụ, quy mô và đường cơ sở thực tế. Chẳng hạn, tỷ lệ thiếu địa chỉ không thể so giữa đơn nhận tại cửa hàng và đơn phải giao tận nơi; tương tự trạng thái `PENDING` có thể rất phổ biến ở một nguồn mới tiếp nhận nhưng hiếm trong bảng đơn đã chốt. Luôn tính trên **tập bản ghi thực sự bắt buộc đáp ứng điều kiện đó**.

### Lưu kết quả có khả năng kiểm toán

Một cấu trúc kết quả minh họa:

```json
{
  "dataset": "staging_orders",
  "column": "order_status",
  "grain": "one physical row per ingested order record",
  "window_start": "2026-11-30T17:00:00Z",
  "window_end_exclusive": "2026-12-07T17:00:00Z",
  "normalization_rule": "trim_upper_v1",
  "allowed_domain_version": "approved_statuses_v3",
  "row_count": 1000,
  "missing_count": 3,
  "outside_domain_count": 1,
  "format_variant_count": 6,
  "top_value": "PAID",
  "top_value_frequency": 946
}
```

Đây là dữ liệu **minh họa tương ứng với ví dụ 1.000 dòng**, không phải kết quả thực tế từ truy vấn. Hai timestamp UTC biểu diễn đúng khoảng từ 01/12/2026 00:00 đến trước 08/12/2026 00:00 theo múi giờ `+07`. Trong sản phẩm thật còn cần định danh batch/snapshot, thời điểm tính, chủ sở hữu quy tắc, phiên bản truy vấn, lineage và vị trí lưu danh sách bản ghi lỗi. Tránh đưa giá trị cá nhân hoặc dữ liệu nhạy cảm vào báo cáo profiling công khai; với các trường đó có thể lưu thống kê tổng hợp hoặc định danh đã được kiểm soát.

## 13. Hiệu năng, độ tin cậy và các bẫy thường gặp

| Bẫy | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra schema và regex | Mã đúng dạng nhưng sai nghiệp vụ vẫn lọt qua | Đối chiếu miền đã phê duyệt và giá trị có thẩm quyền |
| Loại `NULL` trước khi tính tần suất | Tỷ lệ nhìn đẹp nhưng mất tín hiệu thiếu dữ liệu | Báo riêng missing, khai báo rõ mẫu số |
| Chỉ xem Top-10 | Mã hiếm sai hoặc bất thường nhỏ không được phát hiện | Theo dõi phần đuôi, new values, out-of-domain riêng |
| Chuẩn hóa trước khi lưu raw | Mất bằng chứng lỗi case/space/mã hóa từ nguồn | Giữ raw và canonical cùng mã quy tắc |
| Phân phối chung che lỗi theo nguồn | Nhóm nhỏ có tỷ lệ lỗi cao bị lấn át | Xem theo kênh, nguồn, phiên bản, thời gian; kèm số lượng |
| So các cửa sổ chưa hoàn tất | Báo động giả do dữ liệu đến muộn hoặc lịch nạp | So batch đã chốt và theo cùng SLA/timezone |
| Dùng miền hiện tại cho dữ liệu quá khứ | Đánh dấu sai các mã từng hợp lệ hoặc bỏ sót mã cũ | Dùng tham chiếu theo hiệu lực thời gian và phiên bản |
| Coi giá trị phổ biến là đúng | Lỗi lặp số lượng lớn bị xem thành bình thường | Xác minh với bằng chứng độc lập khi đánh giá accuracy |
| Đếm bản ghi mà quên grain/duplicate | Tần suất bị nhân lên do retry hoặc `JOIN` many-to-many | Xác định khóa nghiệp vụ, kiểm tra trùng và grain trước |
| Đếm `COUNT(DISTINCT)` trên dữ liệu khổng lồ mọi phút | Tăng tải CPU/bộ nhớ, chậm pipeline | Lấy mẫu cho khám phá, dùng bảng tổng hợp, phân vùng hoặc ước lượng có khai báo sai số |
| Coi mọi giá trị hiếm là lỗi | Chặn trường hợp hợp lệ, gây báo động giả | Kiểm tra domain và tác động trước khi đặt ngưỡng |

Một hệ thống vận hành tốt có thể dùng bảng profile theo ngày và theo nguồn, lưu tần suất nhóm mã chuẩn trong kho phân tích, sau đó tính chênh lệch với baseline. Tính toán thường xuyên cần chú ý chi phí `GROUP BY` cardinality cao, truy vấn quét toàn bảng, phân vùng theo `ingested_at`, cơ chế tăng dần và việc hiệu chỉnh khi có backfill. Đối với các chỉ số được dùng để khóa giao dịch, cần xác định độ chính xác và thời điểm cập nhật đủ cho hành động đó.

## 14. Bài thực hành tổng hợp

Một hệ thống tiếp nhận đơn hàng cho biết sau khi phát hành phiên bản ứng dụng mới:

- Tỷ lệ `FAILED` tăng từ 4% lên 12% ở kênh Mobile, nhưng kênh Web không thay đổi.
- Xuất hiện mã gốc ` failed ` và `PENDNG`.
- Tổng số bản ghi Mobile tăng nhanh; một số bản ghi có `order_id` lặp.
- Dashboard chỉ hiển thị 5 mã trạng thái phổ biến nhất và bỏ các mã ít gặp vào `OTHER`.

**Yêu cầu điều tra:**

1. Xác định grain của bảng, cách chọn tập dữ liệu và mẫu số để so sánh trước/sau phát hành. Kiểm tra có retry hoặc ghi trùng khiến tỷ lệ bị bóp méo hay không.
2. Chạy thống kê miền **gốc** và **đã chuẩn hóa**. Phân biệt ` failed ` với `PENDNG` theo contract được phê duyệt.
3. Lập bảng tần suất theo `sales_channel` và ngày; kiểm tra Top-K **cùng phần đuôi** để thấy các mã ít gặp.
4. Đối chiếu sự kiện thanh toán hoặc nhật ký lỗi của Mobile để kiểm tra việc `FAILED` tăng có phản ánh giao dịch thực tế hay do mapping trạng thái mới.
5. Đề xuất quy tắc phát hiện mã ngoài miền, cảnh báo thay đổi phân phối và quy trình lưu/cách ly bản ghi lỗi. Nêu cách xử lý khi danh mục trạng thái được cập nhật hợp lệ.

**Gợi ý đánh giá:** ` failed ` là **biến thể định dạng** nếu quy tắc cho phép chuẩn hóa thành `FAILED` (và có thể là vi phạm lưu trữ nếu contract yêu cầu canonical). `PENDNG` là **ngoài miền**, không được tự động coi là `PENDING` chỉ dựa trên khoảng cách ký tự. Việc `FAILED` tăng có thể là thay đổi thật hoặc lỗi tích hợp; cần bằng chứng từ hệ thống thanh toán và kiểm tra cơ cấu dữ liệu. Sự xuất hiện của `order_id` trùng đòi hỏi xác định grain và cơ chế retry trước khi chọn đếm theo dòng hay theo đơn. Dashboard chỉ hiển thị Top-5 chưa đủ phát hiện mọi mã lỗi.

## Checklist áp dụng

- [ ] Chốt grain, mục tiêu nghiệp vụ, nguồn, khoảng thời gian và cách lấy mẫu.
- [ ] Lưu thống kê gốc gồm `NULL`, chuỗi rỗng, placeholder và các giá trị bất thường.
- [ ] Định nghĩa chuẩn hóa phù hợp contract; phân tích song song raw và canonical.
- [ ] Tính `COUNT(*)`, missing, distinct, frequency, mode, Top-K và phần đuôi; công bố mẫu số.
- [ ] Phân biệt miền quan sát với miền hợp lệ theo phiên bản và hiệu lực thời gian.
- [ ] Chia theo nguồn/kênh/phiên bản và cửa sổ thời gian tương đương; kèm kích thước mẫu.
- [ ] Với dữ liệu số và thời gian, quan sát min/max, phân vị, bucket, giá trị mặc định và độ trễ.
- [ ] Xác minh các giá trị hiếm hoặc biến động đáng kể bằng chứng cứ và chủ sở hữu nghiệp vụ.
- [ ] Định nghĩa mã lỗi, cách xử lý bản ghi, ngưỡng cảnh báo và cách backfill/replay an toàn.
- [ ] Lưu phiên bản profile, quy tắc, thời điểm chạy và điều kiện lọc để tái hiện kết quả.

## Ghi nhớ

Phân tích miền giá trị cho biết **dữ liệu có những giá trị nào**; phân phối tần suất cho biết **mỗi giá trị xuất hiện bao nhiêu lần và tập trung ở đâu**; phân tích Top-K cùng phần đuôi giúp phát hiện **giá trị phổ biến bất thường lẫn mã lỗi hiếm**. Đây là bằng chứng khảo sát mạnh để thiết kế kiểm soát chất lượng trong DATA_QUALITY, nhưng **không tự chứng minh dữ liệu chính xác**. Kết luận đáng tin cậy cần đi kèm đúng grain, mẫu số, bối cảnh nguồn/thời gian, miền tham chiếu có thẩm quyền và xác minh nguyên nhân trước khi sửa hoặc chặn pipeline.
