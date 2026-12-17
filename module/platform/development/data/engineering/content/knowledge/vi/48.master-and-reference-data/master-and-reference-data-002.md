# Chuẩn hóa mã tham chiếu theo thời gian hiệu lực và giữ khả năng truy ngược giá trị gốc

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt mã vùng do nguồn gửi với mã vùng chuẩn dùng để phân tích.
- Thiết kế ánh xạ có thời gian hiệu lực, xử lý đúng ngày chuyển mã và dữ liệu đến muộn.
- Chặn những đơn hàng không khớp hoặc khớp nhiều quy tắc thay vì âm thầm làm sai báo cáo.
- Lưu đủ nguồn gốc để giải thích một giá trị đã chuẩn hóa và tính lại kết quả khi quy tắc thay đổi.
- Kiểm chứng việc tính lại không làm mất tiền, nhân đôi đơn hoặc thay đổi dữ liệu gốc.

Trong DATA_ENGINEERING, chuẩn hóa mã tham chiếu nằm giữa lớp thu thập và các mô hình phục vụ phân tích. Một pipeline có thể nạp dữ liệu bằng Spark, điều phối theo lô hoặc xử lý thời gian thực, rồi xây dựng bảng bằng dbt. Dù dùng công cụ nào, các điều kiện về thời gian hiệu lực, chất lượng và truy ngược vẫn phải giống nhau.

## 1. Một mã nguồn không nhất thiết có một ý nghĩa mãi mãi

Dữ liệu tham chiếu là tập mã được quản lý để nhiều hệ thống hiểu thống nhất các khái niệm như vùng, đơn vị tính, trạng thái hoặc loại sản phẩm. Chuẩn hóa không chỉ là thay chuỗi `N` thành một chuỗi khác. Một mã có thể được dùng lại hoặc đổi đích theo thời gian.

Giả sử quy tắc đã được phê duyệt là:

| Bộ mã | Mã nguồn | Khoảng ngày nghiệp vụ | Mã chuẩn |
|---|---|---|---|
| REGION_DEMO | N | Trước ngày 10/01/2026 | R1 |
| REGION_DEMO | N | Từ đầu ngày 10/01/2026 | R2 |

`REGION_DEMO` là tên bộ mã dùng trong ví dụ, áp dụng chung cho hai nguồn CRM và SHOP của tình huống. Trong hệ thống thực, chỉ dùng chung bộ mã khi có bằng chứng hai nguồn dùng cùng ngữ nghĩa. Nếu mỗi nguồn có định nghĩa riêng, khóa tra cứu phải chứa nguồn hoặc mã bộ mã tương ứng.

Tra một bảng chỉ có `N → R2` sẽ áp quy tắc hiện tại lên cả lịch sử. Kết quả nhìn vẫn hợp lệ vì không có ô trống, nhưng đơn cũ bị đưa sang vùng sai. Vấn đề không phải cú pháp của mã mà là thiếu ngữ cảnh hiệu lực.

### Ba câu hỏi khác nhau

1. **Giá trị nguồn là gì?** Nguồn đã gửi `N`.
2. **Theo ngày nghiệp vụ, giá trị chuẩn là gì?** Trước mốc chuyển đổi là `R1`, từ mốc đó là `R2`.
3. **Pipeline đã dùng quyết định nào để tạo kết quả?** Chẳng hạn bản ánh xạ `region-demo-v1`, quy tắc `M1` hoặc `M2`.

Cần lưu được cả ba câu trả lời. Một mã chuẩn đơn lẻ không đủ để giải thích lịch sử.

## 2. Chọn đúng thời gian để tra cứu

### 2.1. Ngày nghiệp vụ khác ngày nạp

Với đơn hàng, ngày nghiệp vụ là ngày phát sinh đơn trong trường `day`. Ngày nạp là lúc hệ thống nhận hoặc xử lý bản ghi.

Ví dụ, O1 phát sinh ngày 09/01/2026 nhưng được nạp lại sau ngày chuyển mã. O1 vẫn phải nhận `R1`. Nếu dùng ngày chạy pipeline hoặc ngày hiện tại để tra cứu, kết quả sẽ thay đổi mỗi lần xử lý lại.

| Loại thời gian | Ý nghĩa | Vai trò |
|---|---|---|
| `day` | Ngày nghiệp vụ của đơn | Chọn khoảng hiệu lực trong ví dụ |
| `ingested_at` | Lúc nhận bản ghi | Theo dõi độ trễ và vận hành |
| `valid_from`, `valid_to` | Khoảng quy tắc có giá trị trong nghiệp vụ | Xác định đích chuẩn hóa |
| `published_at` | Lúc công bố một bản ánh xạ | Truy vết quyết định đã biết tại từng thời điểm |

Không thay ngày nghiệp vụ bằng thời điểm nạp chỉ vì dữ liệu đến muộn.

### 2.2. Dùng khoảng nửa kín

Biểu diễn khoảng theo quy ước:

```text
[valid_from, valid_to)

valid_from được tính vào khoảng.
valid_to không được tính vào khoảng.
NULL ở đầu: không giới hạn về quá khứ.
NULL ở cuối: không giới hạn về tương lai.
```

Hai quy tắc trong tình huống trở thành:

```text
M1: (-∞, 2026-01-10)  N → R1
M2: [2026-01-10, +∞)  N → R2
```

Đừng dùng `BETWEEN valid_from AND valid_to` nếu cả hai đầu được tính vào. Ngày 10/01 có thể khớp cả M1 lẫn M2, khiến một đơn thành hai dòng sau phép nối.

Ví dụ này dùng kiểu `DATE`, vì đầu vào chỉ có ngày. Nếu dữ liệu thực dùng timestamp, phải xác nhận ngày hiệu lực thuộc múi giờ nghiệp vụ nào rồi chuyển thành mốc thời gian nhất quán. Không tự giả định ngày hiệu lực là nửa đêm UTC. Việc ép timestamp thành ngày trước khi xác định múi giờ có thể đổi vùng của các đơn sát biên.

## 3. Mô hình dữ liệu bảo toàn bằng chứng

Có thể tách thành ba lớp:

```text
Nguồn → Đơn thô bất biến
                 │
                 ├─ Bộ mã + ngày nghiệp vụ
                 ↓
          Bản ánh xạ đã phê duyệt
                 ↓
        Đơn đã chuẩn hóa → Bảng tổng hợp
```

### 3.1. Lớp thô

Giữ nguyên:

- `order_id`: mã đơn.
- `source` và `local_id`: khóa hồ sơ tại nguồn.
- `day`: ngày nghiệp vụ.
- `region_code`: mã vùng nguồn.
- `amount`: giá trị đơn.

Không ghi đè `region_code` bằng mã chuẩn. Nếu nguồn sửa dữ liệu, lưu phiên bản hoặc sự kiện sửa theo chính sách của hệ thống, không xóa mất bằng chứng về giá trị đã nhận.

Khóa hồ sơ phải là cặp `(source, local_id)`. Chỉ `local_id` không đủ vì hai hệ thống có thể phát cùng một mã.

### 3.2. Bảng quy tắc tham chiếu

Một thiết kế tối thiểu cho phép tái lập kết quả:

| Trường | Mục đích |
|---|---|
| `mapping_release` | Bản ánh xạ cố định mà pipeline sử dụng |
| `mapping_id` | Định danh một quy tắc trong bản đó |
| `code_set` | Phạm vi/ngữ nghĩa của bộ mã |
| `source_code` | Mã nguồn cần tra |
| `canonical_code` | Mã chuẩn được phê duyệt |
| `valid_from`, `valid_to` | Khoảng hiệu lực nghiệp vụ |
| `decision_id`, `reason` | Tham chiếu quyết định và lý do sửa |
| `published_at`, người phê duyệt | Dấu vết quản trị |

Một `mapping_release` có thể chứa nhiều `mapping_id`. Khóa kỹ thuật của quy tắc có thể là cặp `(mapping_release, mapping_id)`. Các khoảng cho cùng bộ mã và mã nguồn **trong cùng một bản ánh xạ** không được chồng lên nhau.

Không kiểm tra chồng lấn giữa tất cả bản ánh xạ như thể chúng là một bản. Hai bản đã công bố có thể chứa các khoảng trùng nhau vì bản sau sửa kết luận của bản trước.

### 3.3. Lớp chuẩn hóa

Ngoài giá trị chuẩn, giữ:

```text
order_id, source, local_id, day, amount
region_code_raw, region_code_standard
code_set, mapping_release, mapping_id
region_valid_from, region_valid_to
normalization_status, pipeline_run_id
```

Trong kho dữ liệu, `pipeline_run_id` thường liên kết đến nhật ký có thời điểm chạy, phiên bản mã và các nguồn đầu vào. Không cần sao chép mọi thông tin phê duyệt vào từng đơn nếu đã có khóa nối đến bản ánh xạ bất biến.

Cần phân biệt:

- **Truy ngược nguồn**: từ đơn chuẩn hóa tìm lại mã `N`, ngày, nguồn và hồ sơ đã nhận.
- **Truy ngược quyết định**: tìm bản ánh xạ và quy tắc khiến `N` trở thành `R1` hay `R2`.
- **Truy ngược tác động**: tìm bảng tổng hợp, phân vùng và báo cáo phụ thuộc phải tính lại khi quy tắc đổi.

## 4. Tình huống thực hành: một mã vùng, hai khoảng hiệu lực

Phần này tập trung vào nhánh mã vùng của tình huống **Tách hai hồ sơ bị ghép nhầm**. Việc phân giải khách hàng và việc chuẩn hóa vùng là hai quyết định khác nhau; không suy ra vùng từ khách hàng hay từ số liên lạc.

### Dữ liệu đầu vào

```csv
order_id,source,local_id,day,region_code,amount
O1,CRM,A1,2026-01-09,N,80
O2,SHOP,B8,2026-01-10,N,20
O3,CRM,A2,2026-01-11,N,50
O4,SHOP,B9,2026-01-11,N,10
```

Quy tắc bắt buộc:

- Mã nguồn `N` thành `R1` trước ngày 10/01/2026.
- Mã nguồn `N` thành `R2` từ đầu ngày 10/01/2026.
- Mọi đơn vẫn giữ `N` ở trường mã gốc.
- Giữ đủ bốn mã đơn duy nhất. Tổng giá trị là 160; đầu vào không nêu đơn vị tiền, vì vậy không tự gắn đơn vị.
- O1 và O2 là hai ca kiểm thử biên bắt buộc.

### Bài làm cần nộp

1. Bảng quy tắc có khoảng hiệu lực và bản ánh xạ.
2. Bảng trước/sau theo từng mã đơn, có mã nguồn, mã chuẩn và quy tắc đã áp dụng.
3. Các kiểm tra phát hiện chồng khoảng, không khớp, khớp nhiều và nhân đôi đơn.
4. Kết quả đối soát số đơn, tổng giá trị và tổng theo vùng.
5. Một truy vấn truy ngược từ O1/O2 đến quy tắc; một truy vấn so sánh hai lần chuẩn hóa.
6. Mô tả cách xử lý khi chạy lại cùng dữ liệu hoặc khi công bố bản quy tắc sửa lịch sử.

Hãy tự giải trước khi xem phần tự đối chiếu ở cuối bài.

## 5. Ví dụ SQL: khớp duy nhất rồi mới tạo đầu ra

Đoạn SQL dưới đây minh họa bằng PostgreSQL, chạy trong một phiên thực hành trống. Các bảng `TEMP` chỉ tồn tại trong phiên. Trong dbt hoặc Spark, có thể triển khai cùng logic bằng mô hình staging, mô hình trung gian và kiểm tra chất lượng tương ứng.

### 5.1. Tạo đầu vào và bản quy tắc

```sql
CREATE TEMP TABLE raw_order (
    order_id    text PRIMARY KEY,
    source      text NOT NULL,
    local_id    text NOT NULL,
    day         date NOT NULL,
    region_code text NOT NULL,
    amount      numeric(18, 2) NOT NULL
);

INSERT INTO raw_order VALUES
('O1', 'CRM',  'A1', DATE '2026-01-09', 'N', 80),
('O2', 'SHOP', 'B8', DATE '2026-01-10', 'N', 20),
('O3', 'CRM',  'A2', DATE '2026-01-11', 'N', 50),
('O4', 'SHOP', 'B9', DATE '2026-01-11', 'N', 10);

CREATE TEMP TABLE region_map (
    mapping_release text NOT NULL,
    mapping_id      text NOT NULL,
    code_set        text NOT NULL,
    source_code     text NOT NULL,
    canonical_code  text NOT NULL,
    valid_from      date,
    valid_to        date,
    PRIMARY KEY (mapping_release, mapping_id),
    CHECK (
        valid_from IS NULL OR valid_to IS NULL
        OR valid_from < valid_to
    )
);

INSERT INTO region_map VALUES
('region-demo-v1', 'M1', 'REGION_DEMO', 'N', 'R1',
 NULL, DATE '2026-01-10'),
('region-demo-v1', 'M2', 'REGION_DEMO', 'N', 'R2',
 DATE '2026-01-10', NULL);
```

Ở ví dụ sản xuất, bảng bản phát hành còn có trạng thái phê duyệt và các trường quản trị đã nêu. Không để mô hình phân tích tự chọn bản nháp chỉ vì nó có thời điểm cập nhật mới nhất.

### 5.2. Kiểm tra khoảng hiệu lực

Truy vấn sau phải trả về **không dòng nào**:

```sql
SELECT
    a.mapping_release, a.code_set, a.source_code,
    a.mapping_id AS rule_a, b.mapping_id AS rule_b
FROM region_map AS a
JOIN region_map AS b
  ON a.mapping_release = b.mapping_release
 AND a.code_set = b.code_set
 AND a.source_code = b.source_code
 AND a.mapping_id < b.mapping_id
 AND daterange(a.valid_from, a.valid_to, '[)')
     && daterange(b.valid_from, b.valid_to, '[)');
```

`daterange` và toán tử `&&` là cách PostgreSQL biểu diễn và kiểm tra giao nhau của khoảng. Cận `NULL` trong hàm tạo range là cận không giới hạn. Điều kiện sắp thứ tự `mapping_id` giúp mỗi cặp vi phạm chỉ xuất hiện một lần.

Không chồng khoảng chưa đủ bảo đảm đầy đủ: giữa hai quy tắc có thể còn khoảng trống. Vì vậy vẫn phải kiểm tra khả năng khớp trên từng đơn đầu vào. Nếu bộ mã bắt buộc bao phủ một giai đoạn kể cả khi chưa có giao dịch, cần thêm kiểm tra độ phủ của chính giai đoạn được cam kết.

### 5.3. Nối theo ngày, đếm số quy tắc khớp

```sql
CREATE TEMP TABLE order_region_candidate AS
SELECT
    o.order_id, o.source, o.local_id, o.day, o.amount,
    o.region_code AS region_code_raw,
    m.code_set, m.mapping_release, m.mapping_id,
    m.canonical_code AS region_code_standard,
    m.valid_from AS region_valid_from,
    m.valid_to AS region_valid_to
FROM raw_order AS o
LEFT JOIN region_map AS m
  ON m.mapping_release = 'region-demo-v1'
 AND m.code_set = 'REGION_DEMO'
 AND m.source_code = o.region_code
 AND (m.valid_from IS NULL OR o.day >= m.valid_from)
 AND (m.valid_to IS NULL OR o.day < m.valid_to);

CREATE TEMP TABLE order_region_match AS
SELECT order_id, COUNT(mapping_id) AS match_count
FROM order_region_candidate
GROUP BY order_id;

-- Kết quả phải rỗng trước khi công bố đầu ra.
SELECT order_id, match_count
FROM order_region_match
WHERE match_count <> 1;
```

Dùng `COUNT(mapping_id)`, không dùng `COUNT(*)`: một đơn không khớp vẫn tạo một dòng từ `LEFT JOIN`, nhưng `mapping_id` là `NULL`.

Không đặt điều kiện ngày ở `WHERE` sau `LEFT JOIN` nếu mục tiêu là giữ lại đơn không khớp để kiểm tra. Những dòng không khớp có thể bị loại trước khi được ghi nhận lỗi.

### 5.4. Chặn lỗi, tạo bảng đã chuẩn hóa

```sql
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM order_region_match WHERE match_count <> 1
    ) THEN
        RAISE EXCEPTION
            'Cannot publish: some orders have zero or multiple region rules';
    END IF;
END
$$;

CREATE TEMP TABLE order_region_normalized AS
SELECT
    c.*,
    'MATCHED'::text AS normalization_status,
    'demo-run-001'::text AS pipeline_run_id
FROM order_region_candidate AS c
JOIN order_region_match AS q USING (order_id)
WHERE q.match_count = 1;

ALTER TABLE order_region_normalized
    ADD PRIMARY KEY (order_id);
```

Trong notebook hoặc công cụ SQL, cấu hình dừng thực thi khi có lỗi. Trong pipeline, bước công bố chỉ chạy khi bước kiểm tra thành công. Một câu `SELECT` phát hiện lỗi không tự động ngăn các bước phía sau.

Với luồng cần tiếp tục phục vụ dù có mã lạ, có thể đưa dòng lỗi vào bảng chờ thay vì dừng toàn bộ lô. Khi đó phải công bố rõ số lượng và giá trị đang chờ. Không coi bảng chỉ gồm dòng hợp lệ là đủ đại diện cho toàn bộ đầu vào.

## 6. Đối soát kết quả, không chỉ đếm dòng

### 6.1. Các bất biến của phép chuẩn hóa

Chuẩn hóa vùng là phép bổ sung thuộc tính, không tạo đơn mới và không thay giá trị đơn. Bốn điều kiện cần giữ:

```text
Số dòng đầu ra = số dòng đầu vào.
Số order_id duy nhất = số dòng đầu ra.
Tổng amount đầu ra = tổng amount đầu vào.
Mã vùng nguồn trên từng order_id không bị thay đổi.
```

Có thể kiểm tra:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_order_count,
    SUM(amount) AS amount_total
FROM order_region_normalized;

SELECT region_code_standard, COUNT(*) AS order_count,
       SUM(amount) AS amount_total
FROM order_region_normalized
GROUP BY region_code_standard
ORDER BY region_code_standard;

-- Phải rỗng: bản gốc không bị sửa khi chuẩn hóa.
SELECT n.order_id
FROM order_region_normalized AS n
JOIN raw_order AS r USING (order_id)
WHERE n.region_code_raw IS DISTINCT FROM r.region_code
   OR n.amount IS DISTINCT FROM r.amount
   OR n.day IS DISTINCT FROM r.day
   OR n.source IS DISTINCT FROM r.source
   OR n.local_id IS DISTINCT FROM r.local_id;

-- Phải rỗng: kiểm tra cụ thể hai bên của biên.
SELECT order_id, day, region_code_standard
FROM order_region_normalized
WHERE (order_id = 'O1' AND region_code_standard <> 'R1')
   OR (order_id = 'O2' AND region_code_standard <> 'R2');
```

Cần kiểm tra cả số đơn và tổng tiền. Nếu một đơn được nhân đôi, một đơn khác bị mất với cùng giá trị, tổng tiền có thể vẫn đúng. Cũng cần kiểm tra từng dòng, vì tổng 160 không phát hiện được việc phân toàn bộ đơn vào sai vùng.

### 6.2. Truy ngược đến quy tắc đã dùng

```sql
SELECT
    n.order_id, n.source, n.local_id, n.day,
    n.region_code_raw, n.region_code_standard,
    n.mapping_release, n.mapping_id,
    m.valid_from, m.valid_to
FROM order_region_normalized AS n
JOIN region_map AS m
  ON m.mapping_release = n.mapping_release
 AND m.mapping_id = n.mapping_id
WHERE n.order_id IN ('O1', 'O2')
ORDER BY n.order_id;
```

Phép truy ngược này dùng khóa quy tắc đã lưu, không tra lại bằng “bản mới nhất”. Nếu tra lại bằng bản hiện tại, bạn chỉ biết hệ thống sẽ làm gì hôm nay, không biết vì sao báo cáo trước đây ra kết quả đó.

Trong sản xuất, nên có khóa ngoại hoặc kiểm tra tương đương bảo đảm `mapping_release, mapping_id` trên đầu ra luôn tìm được quy tắc đã công bố.

## 7. Tính lại lịch sử và vận hành an toàn

### 7.1. Phân biệt hai loại thay đổi

**Thay đổi có hiệu lực trong tương lai:** công bố quy tắc mới cho khoảng chưa đến. Các đơn quá khứ vẫn có thể giữ cùng kết quả.

**Sửa sai lịch sử:** một quyết định mới điều chỉnh ý nghĩa của mã cho khoảng đã qua. Pipeline phải tìm những đơn thuộc mã và khoảng bị ảnh hưởng, tính lại vùng, rồi tính lại các bảng tổng hợp phụ thuộc.

Thời điểm công bố không nhất thiết trùng thời điểm hiệu lực. Ví dụ, hôm nay mới phát hiện quy tắc áp dụng từ một ngày trước đó bị sai. Nếu chỉ lưu một `updated_at`, không thể phân biệt “nghiệp vụ có hiệu lực từ khi nào” với “hệ thống biết điều đó từ khi nào”.

Tối thiểu hãy giữ các bản ánh xạ bất biến để tái lập. Nếu phải trả lời đồng thời “kết luận hiện nay về quá khứ” và “kết luận đã biết tại thời điểm lập báo cáo”, cần quản lý thêm lịch sử thời gian hệ thống, hoặc chốt bản ánh xạ trên từng bản báo cáo. Đó là hai nhu cầu khác nhau, không nên trộn vào một cột ngày.

### 7.2. Quy trình công bố một bản sửa

1. Lưu quyết định sửa với phạm vi mã, bộ mã và khoảng ngày bị ảnh hưởng.
2. Tạo bản ánh xạ ứng viên, chưa cho báo cáo sản xuất dùng.
3. Chạy kiểm tra khoảng, số quy tắc khớp và các ca biên.
4. Tính lại dữ liệu ảnh hưởng từ bản thô, không biến đổi ngược từ mã chuẩn cũ.
5. So sánh kết quả cũ/mới theo `order_id`; đối soát tổng và phân bố vùng.
6. Tính lại mô hình phụ thuộc theo sơ đồ nguồn gốc dữ liệu.
7. Công bố đồng bộ đầu ra và bản ánh xạ, hoặc hoán đổi bảng ứng viên một cách nguyên tử.
8. Lưu bản cũ theo thời hạn để giải thích và hoàn tác nếu cần.

Không chỉ “xóa bộ nhớ đệm” rồi coi như xong. Bảng tổng hợp theo vùng, bảng phục vụ báo cáo và các trích xuất đã được vật hóa có thể đều cần tính lại. Quyền truy cập vào thông tin hồ sơ vẫn phải được giữ khi tạo bảng chờ hoặc nhật ký.

### 7.3. Tránh trùng khi chạy lại

Với cùng dữ liệu thô, cùng bản ánh xạ và cùng phiên bản logic, các trường nghiệp vụ phải cho cùng kết quả. Đây là tính lặp an toàn.

Chọn rõ khóa ghi:

- Bảng chỉ lưu trạng thái hiện hành: cập nhật/thay thế theo `order_id` đã được xác nhận là duy nhất trong phạm vi hệ thống.
- Bảng lưu nhiều phiên bản kết quả: dùng khóa phiên bản, chẳng hạn `(order_id, mapping_release)`, và có cách chọn đúng một bản để báo cáo.
- Nếu mã đơn chỉ duy nhất trong từng nguồn, phải mở rộng khóa thành `(source, order_id)` và dùng nhất quán trong mọi phép nối, kiểm tra và ghi.

Trong dữ liệu thực hành, bốn mã O1–O4 là duy nhất toàn tập. Việc chạy lại không được chèn thêm bốn dòng vào bảng hiện hành. `pipeline_run_id` có thể khác giữa hai lần chạy, nhưng đó không phải lý do tạo bản sao nghiệp vụ.

### 7.4. Đơn đến muộn và điều phối

Với dữ liệu tăng dần, chỉ đọc những phân vùng có thời điểm sự kiện mới nhất sẽ bỏ sót đơn cũ đến muộn. Chỉ đọc thay đổi của bảng đơn cũng bỏ sót tác động từ việc sửa bảng ánh xạ.

Cần hai tín hiệu độc lập:

- Đơn mới hoặc đơn nguồn được sửa.
- Bản ánh xạ mới ảnh hưởng đến những ngày nghiệp vụ cũ.

Một luồng thời gian thực cũng không làm mất nhu cầu tính lại. Watermark có thể giúp quản lý trạng thái xử lý, nhưng không phải quyền tự động loại bỏ mọi sự kiện đến sau. Cần chính sách cho dữ liệu quá muộn, lưu hàng chờ hoặc xử lý bù, cùng cơ chế kiểm tra tổng sau xử lý bù.

Trong dbt, nên tách mô hình thô, ánh xạ hợp lệ, kết quả chuẩn hóa và kiểm tra singular cho khoảng chồng lấn/khớp nhiều. Trong Spark, không giải quyết việc khớp nhiều bằng `dropDuplicates` tùy tiện; phải sửa quy tắc hoặc đưa lỗi ra hàng chờ. Bộ điều phối chỉ đánh dấu công bố hoàn tất sau khi các kiểm tra dữ liệu phụ thuộc đã đạt.

## 8. So sánh hai lần chuẩn hóa

Giả sử hệ thống đã lưu hai ảnh chụp kết quả cùng cấu trúc:

- `normalized_before`: bản đang phục vụ.
- `normalized_after`: bản ứng viên tính lại.

Truy vấn dưới đây phát hiện cả đổi vùng, mất đơn và thêm đơn. Hai bảng phải duy nhất theo `order_id` trước khi so sánh:

```sql
SELECT
    COALESCE(b.order_id, a.order_id) AS order_id,
    b.region_code_standard AS region_before,
    a.region_code_standard AS region_after,
    b.mapping_release AS release_before,
    a.mapping_release AS release_after,
    CASE
        WHEN b.order_id IS NULL THEN 'ADDED'
        WHEN a.order_id IS NULL THEN 'REMOVED'
        ELSE 'REGION_CHANGED'
    END AS change_type
FROM normalized_before AS b
FULL OUTER JOIN normalized_after AS a USING (order_id)
WHERE b.order_id IS NULL
   OR a.order_id IS NULL
   OR b.region_code_standard
      IS DISTINCT FROM a.region_code_standard;
```

Đây là truy vấn mẫu cho hai ảnh chụp do hệ thống lưu, không phải các bảng được tạo trong đoạn SQL thực hành ở mục 5. Không tự bịa bản ánh xạ cũ của tình huống: dữ liệu đã cho chỉ xác nhận mã nguồn `N`, chưa nêu một kết quả vùng chuẩn cũ.

Nếu mã vùng không đổi nhưng quy tắc giải thích đã đổi, truy vấn trên không liệt kê dòng đó. Khi kiểm toán quyết định, cần so sánh thêm `mapping_release` và `mapping_id`; đây là biến động nguồn gốc, không nhất thiết là thay đổi số liệu nghiệp vụ.

### Không trộn lỗi vùng với lỗi gán khách hàng

Trong tình huống chung, sau quyết định tách đã được phê duyệt, A1 và B8 thuộc C1, A2 thuộc C2, còn B9 chờ xác minh. Vì vậy các tổng khách hàng là C1 = 100, C2 = 50, chờ = 10.

Việc B9 chờ gán khách hàng **không ngăn** O4 có vùng R2, vì O4 vẫn có mã vùng và ngày hợp lệ. Nếu chỉ tổng hợp những đơn đã có khách hàng, báo cáo vùng sẽ mất 10 và tổng giảm từ 160 xuống 150. Hãy giữ hai trạng thái chất lượng riêng:

```text
customer_resolution_status = PENDING
region_normalization_status = MATCHED
```

Không dùng số liên lạc chung để suy ra chủ đơn, cũng không dùng mã vùng để tự động ghép hồ sơ. Chuẩn hóa tham chiếu và phân giải dữ liệu chủ có thể dùng chung nền tảng nguồn gốc dữ liệu nhưng có tiêu chí quyết định khác nhau.

## 9. Tự đối chiếu bài thực hành

### 9.1. Bảng trước và sau

“Trước” dưới đây là dữ liệu nguồn chưa bổ sung vùng chuẩn, không phải một giả định rằng mã chuẩn cũ bằng `N`.

| Đơn | Nguồn/hồ sơ | Ngày | Mã nguồn trước | Mã gốc giữ lại sau | Vùng chuẩn sau | Quy tắc | Giá trị |
|---|---|---|---|---|---|---|---:|
| O1 | CRM/A1 | 2026-01-09 | N | N | R1 | M1 | 80 |
| O2 | SHOP/B8 | 2026-01-10 | N | N | R2 | M2 | 20 |
| O3 | CRM/A2 | 2026-01-11 | N | N | R2 | M2 | 50 |
| O4 | SHOP/B9 | 2026-01-11 | N | N | R2 | M2 | 10 |

Cả M1 và M2 thuộc `region-demo-v1`. O1 là bằng chứng cho nửa khoảng trước mốc. O2 chứng minh ngày bắt đầu của M2 được tính vào M2, không còn thuộc M1.

### 9.2. Các kết quả kiểm tra

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Quy tắc chồng lấn trong cùng bản | 0 cặp |
| Đơn không khớp | 0 |
| Đơn khớp nhiều quy tắc | 0 |
| Số dòng đầu ra | 4 |
| Số mã đơn duy nhất | 4 |
| Tổng đầu vào/đầu ra | 160 / 160 |
| R1 | 1 đơn, tổng 80 |
| R2 | 3 đơn, tổng 80 |
| Đơn bị sửa mã nguồn | 0 |
| Chạy lại cùng bản vào bảng hiện hành | Vẫn 4 đơn, tổng 160 |

Tổng theo khách hàng sau tách, nếu đối soát đồng thời, vẫn là `100 + 50 + 10 = 160`. Không cộng tổng theo vùng với tổng theo khách hàng: đó là hai cách chia cùng một tập đơn, không phải hai tập doanh thu độc lập.

### 9.3. Kiểm thử lỗi có chủ đích

Trong bản sao dữ liệu thử nghiệm, không phải trên bảng đang phục vụ:

1. **Cho M1 kết thúc vào 11/01 thay vì 10/01:** O2 khớp hai quy tắc; kiểm tra khoảng và kiểm tra `match_count` đều phải báo lỗi.
2. **Cho M2 bắt đầu vào 11/01:** O2 không khớp; dòng này phải được giữ trong kiểm tra hoặc hàng chờ, không âm thầm biến mất.
3. **Thêm một đơn có mã vùng chưa có quy tắc:** trạng thái phải là chưa chuẩn hóa, không tự gán R2 làm mặc định.
4. **Nạp lại O1 sau ngày chuyển mã:** kết quả vẫn là R1.
5. **Chạy lại cùng đầu vào:** số dòng nghiệp vụ không tăng; so sánh các trường nghiệp vụ không thấy thay đổi.
6. **Thay bản ánh xạ nhưng chưa công bố:** bảng đang phục vụ vẫn phải dùng bản đã chốt.

Nếu thiết kế bảng sản xuất có ràng buộc ngăn khoảng chồng lấn ngay khi ghi, ca kiểm thử thứ nhất đạt khi lệnh ghi bị từ chối; không cần cố vượt ràng buộc để đưa lỗi vào dữ liệu thật.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ lưu `N → R2` hiện hành | Lịch sử bị đổi nghĩa | Nối theo khoảng hiệu lực và ngày nghiệp vụ |
| Dùng ngày chạy để tra cứu | Nạp lại cho kết quả khác | Dùng ngày sự kiện đã xác định |
| Ghi đè `N` bằng `R1/R2` | Không còn bằng chứng nguồn | Tách cột raw và chuẩn |
| Khoảng có hai đầu cùng đóng | Đơn ở ngày biên bị nhân đôi | Dùng khoảng `[from, to)` |
| Dùng `INNER JOIN` rồi chỉ đối soát phần còn lại | Mã lạ biến mất khỏi tổng | Giữ dòng không khớp để kiểm tra/hàng chờ |
| Lấy ngẫu nhiên một dòng khi khớp nhiều | Che lỗi quản trị quy tắc | Chặn công bố, sửa khoảng |
| Mỗi nguồn có nghĩa khác nhau nhưng dùng chung mã | Chuẩn hóa nhầm phạm vi | Đưa nguồn/bộ mã vào khóa tra |
| Tính lại bảng chi tiết nhưng quên bảng tổng hợp | Báo cáo không nhất quán | Theo dõi phụ thuộc và công bố đồng bộ |
| Bỏ đơn chưa có khách hàng khỏi báo cáo vùng | Thất thoát tổng 10 trong ví dụ | Phân biệt trạng thái từng thuộc tính |

## Kết luận

Một phép chuẩn hóa mã tham chiếu đáng tin cậy phải trả lời được: **mã nguồn nào, ở ngày nghiệp vụ nào, theo bản quyết định nào, trở thành mã chuẩn nào**.

Trong ví dụ, `N` không biến mất. O1 giữ `N` và nhận R1; O2–O4 giữ `N` và nhận R2. Khi có sai sót hoặc quy tắc mới, đội dữ liệu có thể tính lại từ đầu vào có bằng chứng, kiểm tra tác động và công bố kết quả mà không nhân đôi đơn hay làm mất tổng 160.

