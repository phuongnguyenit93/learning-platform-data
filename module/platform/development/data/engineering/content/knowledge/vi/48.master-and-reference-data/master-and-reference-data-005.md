# Tách lại hai khách hàng bị ghép nhầm và tính lại các bảng phụ thuộc

Ghép nhầm hồ sơ không chỉ làm sai tên khách hàng. Nó làm sai chủ sở hữu của đơn hàng, doanh thu theo khách hàng và mọi bảng tổng hợp đi sau. Cách sửa đúng là lưu bằng chứng của quyết định tách, sửa liên kết với hồ sơ nguồn, rồi tái tính các dữ liệu phụ thuộc mà không làm mất đơn hoặc tạo thêm khách hàng khi chạy lại.

Bài này thuộc chương **Dữ liệu chủ và tham chiếu** của DATA_ENGINEERING. Tình huống kết hợp quản lý định danh khách hàng với ánh xạ mã vùng có hiệu lực theo ngày. Các nguyên tắc áp dụng cho kho dữ liệu hoặc lakehouse, dù tác vụ được triển khai bằng SQL, dbt hay Spark.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt hồ sơ nguồn, khách hàng chuẩn và liên kết giữa chúng.
- Tách một cụm ghép sai dựa trên bằng chứng xác minh, không dựa vào thông tin liên lạc dùng chung.
- Chọn tên đại diện theo độ tin cậy của nguồn trước, độ mới sau.
- Tính lại fact và các bảng tổng hợp theo quyết định đã sửa.
- Kiểm tra tính bảo toàn, nguồn gốc và khả năng chạy lại không tạo tác dụng phụ, gọi là tính lũy đẳng.

Đây là một **hiệu chỉnh lịch sử**: các đơn đã có được gán lại theo danh tính đúng. Không phải chỉ đổi chủ sở hữu cho những đơn phát sinh từ ngày sửa trở đi. Ngược lại, vùng chuẩn được chọn theo **ngày của từng đơn**, không theo ngày chạy sửa.

## 2. Dữ liệu thực hành

### 2.1. Hồ sơ từ hai hệ thống

```csv
source,local_id,verified_id,contact,display_name,updated_on
CRM,A1,V1,P7,An,2026-01-03
SHOP,B8,V1,P7,An Nguyen,2026-01-10
CRM,A2,V2,P7,Binh,2026-01-04
SHOP,B9,,P7,Binh Tran,2026-01-11
```

Khóa hồ sơ là cặp `(source, local_id)`. Không dùng riêng `local_id`, vì hai hệ thống khác nhau có thể cấp cùng một mã nội bộ.

Một lần nạp cũ đã gán `CRM/A1`, `SHOP/B8` và `CRM/A2` vào C1 vì cùng có liên lạc P7. `SHOP/B9` chưa được gán.

### 2.2. Đơn hàng

```csv
order_id,source,local_id,day,region_code,amount
O1,CRM,A1,2026-01-09,N,80
O2,SHOP,B8,2026-01-10,N,20
O3,CRM,A2,2026-01-11,N,50
O4,SHOP,B9,2026-01-11,N,10
```

`amount` là giá trị theo cùng một đơn vị giả định; tình huống không quy định loại tiền. Trước sửa, C1 có 150 và nhóm chưa xác minh có 10. Tổng là 160.

Quyết định nghiệp vụ đã được cho:

1. Chỉ tự động ghép khi có cùng mã xác minh không rỗng.
2. Giữ V1 ở C1; chuyển V2 sang C2.
3. Để B9 chờ xác minh, không gán theo P7 hoặc theo tên gần giống.
4. Ưu tiên tên CRM; nếu các dòng có cùng độ tin cậy, chọn dòng mới nhất.
5. Mã vùng nguồn N ánh xạ sang R1 trước ngày 10/01/2026, sang R2 từ đầu ngày 10/01/2026. Luôn giữ lại mã N trên từng đơn.

## 3. Chẩn đoán: tách liên kết, không xóa hồ sơ

### 3.1. Vì sao phải tách?

P7 là liên lạc của gia đình, không phải bằng chứng rằng các hồ sơ là cùng một người. Trong cụm C1 đang tồn tại hai mã xác minh khác nhau: V1 và V2. Theo quy tắc của bài, chúng phải thuộc hai khách hàng chuẩn khác nhau.

Hai thao tác dễ nhầm cần được phân biệt:

- **Tách danh tính:** đổi liên kết `CRM/A2 → C1` thành `CRM/A2 → C2`.
- **Chọn thuộc tính đại diện:** chọn tên An cho C1, Binh cho C2.

Đổi tên C1 thành “An và Binh”, hoặc sao chép C1 thành một dòng khác nhưng không sửa liên kết, đều không giải quyết được chủ sở hữu của O3.

### 3.2. Bảng ánh xạ trước và sau

| Hồ sơ nguồn | Mã xác minh | Trước sửa | Sau sửa | Căn cứ |
|---|---|---|---|---|
| CRM/A1 | V1 | C1 | C1 | Giữ định danh đã được quyết định cho V1 |
| SHOP/B8 | V1 | C1 | C1 | Cùng V1 với CRM/A1 |
| CRM/A2 | V2 | C1 | C2 | V2 khác V1, phải tách khỏi C1 |
| SHOP/B9 | Rỗng | Chưa gán | Chưa gán | Chưa có bằng chứng xác minh |

Sau sửa, C1 có hai hồ sơ nguồn, C2 có một hồ sơ và một hồ sơ nằm trong hàng chờ. Hai hồ sơ nguồn của C1 không có nghĩa là hai khách hàng.

Không xóa CRM/A2 khỏi dữ liệu nguồn. Hồ sơ này vẫn tồn tại, chỉ liên kết của nó thay đổi. Cũng không xóa C1 rồi tạo lại, vì việc giữ C1 cho V1 giúp hạn chế thay đổi không cần thiết ở các hệ thống phụ thuộc.

### 3.3. Chọn tên đúng

| Khách hàng | Các tên có thể chọn | Tên chuẩn | Lý do |
|---|---|---|---|
| C1 | An từ CRM; An Nguyen từ SHOP | An | CRM được ưu tiên dù SHOP cập nhật muộn hơn |
| C2 | Binh từ CRM | Binh | Hồ sơ đã xác minh cho V2 |
| Chưa gán | Binh Tran từ SHOP/B9 | Không tạo khách hàng | Không được dùng tên để suy ra V2 |

Thứ tự lựa chọn là **độ tin cậy nguồn → thời điểm cập nhật → khóa phụ ổn định**. Khóa phụ như `source, local_id` làm cho kết quả có tính xác định khi hai dòng hòa nhau. Nó chỉ phá hòa, không làm tăng độ tin cậy của nguồn.

## 4. Mô hình dữ liệu và dấu vết cần giữ

Một thiết kế tối thiểu có các lớp sau:

| Lớp/bảng | Mức chi tiết và khóa | Vai trò |
|---|---|---|
| `raw_profile` | Một hồ sơ nguồn; `(source, local_id)` | Giữ dữ liệu gốc của lần chụp đầu vào |
| `raw_order` | Một đơn; `order_id` | Giữ chủ thể nguồn, ngày, mã vùng nguồn và số tiền |
| `customer_master` | Một khách hàng; `customer_id` | Giữ mã xác minh và thuộc tính chuẩn |
| `customer_link` | Một liên kết hiện hành cho mỗi `(source, local_id)` | Tra từ hồ sơ nguồn sang khách hàng chuẩn |
| `repair_event`, `split_before` | Một quyết định; một ảnh chụp liên kết trước sửa | Lưu lý do, phạm vi, trạng thái trước sửa |
| `identity_review_queue` | Một mục chờ cho mỗi hồ sơ nguồn | Không làm biến mất trường hợp chưa đủ bằng chứng |
| `order_enriched` | Một dòng cho mỗi `order_id` | Chứa khách hàng chuẩn và vùng chuẩn, vẫn giữ khóa/mã nguồn |
| Các mart | Theo ngày, khách hàng hoặc vùng | Tổng hợp lại từ fact đã sửa |

Các ràng buộc quan trọng:

- `customer_link` có khóa chính `(source, local_id)`; `customer_id` được phép rỗng cho hồ sơ chờ.
- `customer_master.customer_id` là khóa chính; mã xác minh không rỗng là duy nhất trong phạm vi bài. C1 gắn V1, C2 gắn V2.
- `order_enriched.order_id` là duy nhất.
- Liên kết không rỗng phải trỏ tới khách hàng tồn tại.
- Các khoảng hiệu lực của cùng một mã vùng nguồn không được chồng lấn.

Không dùng `contact` làm khóa duy nhất. Không biến chuỗi rỗng của `verified_id` thành một “mã xác minh chung” để ghép mọi hồ sơ thiếu mã.

### 4.1. Đường phụ thuộc cần tái tính

```text
raw_profile ──> customer_link ──> customer_master
                       │
raw_order ──────────────┼──> order_enriched
quy tắc vùng theo ngày ┘           │
                                  v
                          mart_daily_sales
                             /         \
                  mart_owner_sales   mart_region_sales

repair_event + split_before: lưu quyết định và trạng thái trước sửa
identity_review_queue: giữ hồ sơ chưa được phân giải
```

Trong triển khai thực tế, cần rà cả bảng huấn luyện, chỉ mục tìm kiếm, bản xuất và bộ nhớ đệm có sử dụng khách hàng chuẩn. Không chỉ sửa bảng mà màn hình đang hiển thị.

### 4.2. Lưu dấu vết trước khi sửa

Mỗi quyết định nên có:

- Mã quyết định ổn định, ví dụ `tach-ho-so-khach-hang-v1`.
- Phiên bản đầu vào hoặc watermark, bộ quy tắc và người/phê duyệt chịu trách nhiệm.
- Lý do: liên lạc P7 dùng chung; cụm có V1 và V2 khác nhau.
- Liên kết trước/sau và thời điểm áp dụng.

Ảnh chụp trước sửa phải được ghi **một lần**. Nếu lần chạy thứ hai lại chụp trạng thái đã sửa làm “trước sửa”, bạn sẽ mất khả năng chứng minh O3 đã chuyển từ C1 sang C2.

Nếu hệ thống dùng dimension loại SCD2, phải phân biệt thời gian hiệu lực nghiệp vụ với thời điểm hệ thống biết về hiệu chỉnh. Không nối mọi phiên bản dimension vào một đơn. Bài thực hành dưới đây dùng liên kết hiện hành để lập lại lịch sử đúng, còn ảnh chụp quyết định giữ lịch sử thay đổi.

## 5. Quy trình sửa an toàn

### Bước 1: cố định phạm vi và đầu vào

Chạy trên bản chụp gồm đúng bốn hồ sơ và bốn đơn trong đề. Kiểm tra trạng thái ban đầu, khóa duy nhất và tổng 160. Không để tác vụ nạp khác đồng thời thay đổi các liên kết đang sửa.

Kiểm tra C2 chưa được cấp cho danh tính khác. Nếu V2 đã được gắn với một mã khách hàng khác trong hệ thống thật, phải giải quyết xung đột đó trước, không tự động đổi hoặc nhân đôi danh tính.

### Bước 2: ghi nhận quyết định và ảnh chụp trước sửa

Lưu cả bốn liên kết, kể cả B9 chưa gán. Ghi quyết định tách trước khi thay đổi dữ liệu. Cùng một mã quyết định phải luôn mang cùng nội dung và phiên bản đầu vào.

### Bước 3: sửa định danh và thuộc tính

Bảo đảm tồn tại đúng C1/V1 và C2/V2. Cập nhật các liên kết theo bảng ở mục 3.2 rồi tính tên đại diện. Không cấp C3 khi chạy lại cùng quyết định.

### Bước 4: giữ B9 trong hàng chờ

Một mục hàng chờ có thể gồm:

| source | local_id | Trạng thái | Lý do | Bằng chứng cần bổ sung |
|---|---|---|---|---|
| SHOP | B9 | PENDING | Thiếu mã xác minh; P7 không phân biệt được người | Mã xác minh hoặc quyết định đối soát được phép sử dụng |

Không tự chọn C2 chỉ vì tên “Binh Tran” gần với “Binh”. Đơn O4 vẫn được giữ trong fact và vẫn đóng góp 10 vào tổng.

### Bước 5: ánh xạ vùng theo ngày của đơn

Dùng khoảng **đóng ở đầu, mở ở cuối**: `[valid_from, valid_to)`.

| Mã nguồn | Vùng chuẩn | valid_from | valid_to, không bao gồm |
|---|---|---|---|
| N | R1 | Không giới hạn dưới | 2026-01-10 |
| N | R2 | 2026-01-10 | Không giới hạn trên |

Điều kiện nối:

```sql
o.region_code = r.source_region_code
AND (r.valid_from IS NULL OR o.day >= r.valid_from)
AND (r.valid_to   IS NULL OR o.day <  r.valid_to)
```

`NULL` trong hai cột biên ở đây có nghĩa là không giới hạn, không có nghĩa là thiếu quy tắc.

O1 ngày 09/01 thuộc R1. O2 đúng ngày 10/01 thuộc R2. Không dùng `BETWEEN` với hai đầu đều bao gồm cho các khoảng liền nhau, vì ngày biên có thể khớp hai dòng và nhân đôi đơn.

Đề dùng kiểu ngày. Nếu nguồn thật dùng timestamp, phải thống nhất múi giờ nghiệp vụ trước khi xác định “đầu ngày”, không tự lấy ngày theo múi giờ của máy chạy.

### Bước 6: dựng bản mới, kiểm tra rồi công bố đồng bộ

Tính fact mới ở vùng tạm, kiểm tra các bất biến rồi thay fact và mart trong cùng một giao dịch hoặc cùng một phiên bản công bố. Không để người dùng đọc fact mới nhưng mart cũ.

Với kho/lakehouse không hỗ trợ giao dịch nhiều bảng, có thể dựng tất cả bảng theo cùng `run_id`, kiểm tra rồi chuyển con trỏ phiên bản mà người đọc sử dụng. Đổi từng bảng độc lập chưa đủ để bảo đảm tính nhất quán toàn bộ đồ thị.

## 6. Minh họa SQL cho quyết định tách

Các đoạn SQL sau dùng cú pháp PostgreSQL và minh họa một lần sửa trên **sandbox chỉ chứa dữ liệu bài tập**. Không phải lệnh đã chạy trên một hệ thống thật.

Giả sử hai CSV đã được nạp thành `raw_profile`, `raw_order`; cột ngày dùng kiểu `date`, tiền dùng `numeric`. Chuỗi rỗng của mã xác minh được chuẩn hóa thành SQL `NULL`. Các bảng đích đã được tạo với khóa như mục 4:

- `customer_master(customer_id, verified_id, display_name)`.
- `customer_link(source, local_id, customer_id, decision_id)`, có đủ bốn dòng của bảng trước sửa.
- `repair_event(event_id, decision_key, reason)`, khóa chính `event_id`.
- `split_before(event_id, source, local_id, customer_id)`, khóa chính ba cột đầu.
- `identity_review_queue(source, local_id, reason, decision_id)`, khóa chính hai cột đầu.

Ở trạng thái đầu sandbox, bản ghi master C1 đã gắn V1; lỗi nằm ở việc A2 cũng bị liên kết vào C1. C2 chưa có. Các đoạn ở mục 6–8 là các phần nối tiếp của **cùng một giao dịch**; chưa `COMMIT` giữa chừng.

### 6.1. Khóa phạm vi và chống tái sử dụng sai mã quyết định

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

-- Khóa mức bảng để minh họa đơn giản trên sandbox nhỏ.
LOCK TABLE customer_master, customer_link, repair_event, split_before
IN SHARE ROW EXCLUSIVE MODE;

DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM customer_master
    WHERE (customer_id = 'C1' AND verified_id IS DISTINCT FROM 'V1')
       OR (customer_id = 'C2' AND verified_id IS DISTINCT FROM 'V2')
       OR (verified_id = 'V1' AND customer_id <> 'C1')
       OR (verified_id = 'V2' AND customer_id <> 'C2')
  ) THEN
    RAISE EXCEPTION 'Xung dot giua ma khach hang va ma xac minh';
  END IF;

  IF EXISTS (
    SELECT 1 FROM repair_event
    WHERE event_id = 'tach-ho-so-khach-hang-v1'
      AND decision_key IS DISTINCT FROM
          'fixture-v1|V1=C1|V2=C2|SHOP/B9=WAIT|N@2026-01-10'
  ) THEN
    RAISE EXCEPTION 'Ma quyet dinh da duoc dung voi noi dung khac';
  END IF;
END $$;

WITH new_event AS (
  INSERT INTO repair_event(event_id, decision_key, reason)
  VALUES (
    'tach-ho-so-khach-hang-v1',
    'fixture-v1|V1=C1|V2=C2|SHOP/B9=WAIT|N@2026-01-10',
    'P7 dung chung; tach V2 khoi V1, B9 chua du bang chung'
  )
  ON CONFLICT (event_id) DO NOTHING
  RETURNING event_id
)
INSERT INTO split_before(event_id, source, local_id, customer_id)
SELECT e.event_id, l.source, l.local_id, l.customer_id
FROM new_event e
CROSS JOIN customer_link l
JOIN (VALUES
  ('CRM', 'A1'), ('SHOP', 'B8'), ('CRM', 'A2'), ('SHOP', 'B9')
) AS target(source, local_id)
  ON target.source = l.source AND target.local_id = l.local_id;

DO $$
BEGIN
  IF (
    SELECT COUNT(*) FROM split_before
    WHERE event_id = 'tach-ho-so-khach-hang-v1'
  ) <> 4 THEN
    RAISE EXCEPTION 'Anh chup truoc sua thieu hoac sai pham vi';
  END IF;
END $$;
```

`new_event` chỉ có dòng khi quyết định được tạo lần đầu. Vì vậy lần chạy lại không ghi đè ảnh chụp ban đầu. Nếu giao dịch thất bại, bản ghi quyết định và ảnh chụp cũng được rollback.

Trong vận hành, khóa theo phạm vi khách hàng và điều phối để tránh khóa toàn bảng lớn. Vẫn phải ngăn được hai tác vụ đồng thời cấp hai khách hàng cho cùng mã xác minh.

### 6.2. Tạo đúng master và chọn tên theo quy tắc

```sql
WITH identity_target(verified_id, customer_id) AS (
  VALUES ('V1', 'C1'), ('V2', 'C2')
),
ranked AS (
  SELECT
    t.customer_id, t.verified_id, p.display_name,
    ROW_NUMBER() OVER (
      PARTITION BY t.verified_id
      ORDER BY
        CASE p.source WHEN 'CRM' THEN 0 ELSE 1 END,
        p.updated_on DESC NULLS LAST,
        p.source, p.local_id
    ) AS rn
  FROM raw_profile p
  JOIN identity_target t ON t.verified_id = p.verified_id
)
INSERT INTO customer_master(customer_id, verified_id, display_name)
SELECT customer_id, verified_id, display_name
FROM ranked
WHERE rn = 1
ON CONFLICT (customer_id) DO UPDATE
SET display_name = EXCLUDED.display_name;
```

Mã khách hàng là đích cố định của quyết định; không dùng `MAX(customer_id) + 1` hoặc cấp một mã mới ở mỗi lần chạy. Kiểm tra xung đột trước đó và ràng buộc duy nhất của `verified_id` bảo vệ quan hệ C1/V1, C2/V2.

### 6.3. Cập nhật liên kết và hàng chờ

```sql
UPDATE customer_link AS l
SET customer_id = target.customer_id,
    decision_id = 'tach-ho-so-khach-hang-v1'
FROM (VALUES
  ('CRM',  'A1', 'C1'::text),
  ('SHOP', 'B8', 'C1'::text),
  ('CRM',  'A2', 'C2'::text),
  ('SHOP', 'B9', NULL::text)
) AS target(source, local_id, customer_id)
WHERE l.source = target.source AND l.local_id = target.local_id;

INSERT INTO identity_review_queue(source, local_id, reason, decision_id)
VALUES (
  'SHOP', 'B9',
  'Thieu verified_id; contact P7 dung chung, khong du de ghep',
  'tach-ho-so-khach-hang-v1'
)
ON CONFLICT (source, local_id) DO UPDATE
SET reason = EXCLUDED.reason,
    decision_id = EXCLUDED.decision_id;
```

Lần chạy lại có thể cập nhật kỹ thuật cùng giá trị, nhưng không thay đổi trạng thái nghiệp vụ và không thêm mục chờ trùng.

## 7. Tính lại fact và các bảng phụ thuộc

### 7.1. Dựng fact tạm và giữ mã nguồn

Tiếp tục giao dịch đang mở:

```sql
CREATE TEMP TABLE repair_region_rule ON COMMIT DROP AS
SELECT *
FROM (VALUES
  ('N'::text, 'R1'::text, NULL::date, DATE '2026-01-10'),
  ('N'::text, 'R2'::text, DATE '2026-01-10', NULL::date)
) AS r(source_region_code, region_id, valid_from, valid_to);

CREATE TEMP TABLE stage_order_enriched ON COMMIT DROP AS
SELECT
  o.order_id, o.source, o.local_id, o.day,
  o.region_code AS source_region_code,
  r.region_id,
  l.customer_id,
  o.amount,
  'tach-ho-so-khach-hang-v1'::text AS decision_id
FROM raw_order o
LEFT JOIN customer_link l
  ON l.source = o.source AND l.local_id = o.local_id
LEFT JOIN repair_region_rule r
  ON r.source_region_code = o.region_code
 AND (r.valid_from IS NULL OR o.day >= r.valid_from)
 AND (r.valid_to   IS NULL OR o.day <  r.valid_to);
```

Dùng `LEFT JOIN` để đơn chưa gán khách hàng không bị rơi khỏi tập dữ liệu. Tuy nhiên, không được coi lỗi thiếu dòng liên kết hoặc thiếu vùng là một trường hợp chờ hợp lệ. Trạng thái chờ của B9 là có chủ ý; vùng không ánh xạ được phải chặn lần công bố.

Có thể kiểm tra số quy tắc vùng khớp từng đơn độc lập:

```sql
SELECT o.order_id, COUNT(r.source_region_code) AS matching_rules
FROM raw_order o
LEFT JOIN repair_region_rule r
  ON r.source_region_code = o.region_code
 AND (r.valid_from IS NULL OR o.day >= r.valid_from)
 AND (r.valid_to   IS NULL OR o.day <  r.valid_to)
GROUP BY o.order_id
HAVING COUNT(r.source_region_code) <> 1;
```

Kết quả đúng là không có dòng. Giá trị 0 là thiếu quy tắc; lớn hơn 1 là chồng lấn. Cả hai đều cần xử lý trước khi xuất dữ liệu.

### 7.2. Chặn sai lệch trước khi thay bảng đích

Đặt bảng kỳ vọng riêng để kiểm tra cả chủ sở hữu lẫn vùng, không chỉ tổng tiền:

```sql
CREATE TEMP TABLE expected_order ON COMMIT DROP AS
SELECT *
FROM (VALUES
  ('O1'::text, 'C1'::text, 'R1'::text, 80::numeric),
  ('O2'::text, 'C1'::text, 'R2'::text, 20::numeric),
  ('O3'::text, 'C2'::text, 'R2'::text, 50::numeric),
  ('O4'::text, NULL::text, 'R2'::text, 10::numeric)
) AS e(order_id, customer_id, region_id, amount);

DO $$
BEGIN
  IF (SELECT COUNT(*) FROM stage_order_enriched) <> 4
     OR (SELECT COUNT(DISTINCT order_id) FROM stage_order_enriched) <> 4
     OR (SELECT SUM(amount) FROM stage_order_enriched)
        IS DISTINCT FROM 160::numeric THEN
    RAISE EXCEPTION 'Sai so don, trung ma don hoac sai tong tien';
  END IF;

  IF EXISTS (
    SELECT 1 FROM raw_order o
    WHERE NOT EXISTS (
      SELECT 1 FROM customer_link l
      WHERE l.source = o.source AND l.local_id = o.local_id
    )
  ) THEN
    RAISE EXCEPTION 'Don hang thieu dong lien ket ho so nguon';
  END IF;

  IF EXISTS (
    (SELECT order_id, customer_id, region_id, amount
     FROM stage_order_enriched
     EXCEPT
     SELECT order_id, customer_id, region_id, amount FROM expected_order)
    UNION ALL
    (SELECT order_id, customer_id, region_id, amount FROM expected_order
     EXCEPT
     SELECT order_id, customer_id, region_id, amount
     FROM stage_order_enriched)
  ) THEN
    RAISE EXCEPTION 'Chu so huu, vung hoac gia tri tung don khong dung';
  END IF;
END $$;
```

Một tổng 160 đúng vẫn có thể che giấu việc gán O3 sai khách hàng. Kiểm tra cấp dòng và kiểm tra tổng hợp bổ sung cho nhau.

### 7.3. Dựng lại các mart trong cùng giao dịch

Các bảng đích dưới đây đã tồn tại:

- `order_enriched`: các cột như bảng tạm vừa dựng, khóa `order_id`.
- `mart_daily_sales(day, owner_bucket, region_id, total_amount, order_count)`.
- `mart_owner_sales(owner_bucket, total_amount, order_count)`.
- `mart_region_sales(region_id, total_amount, order_count)`.

Nhãn `PENDING` chỉ là nhóm báo cáo, không phải một khách hàng được tạo trong master. Trong bài, nó không trùng bất kỳ mã khách hàng nào.

```sql
-- Full rebuild chỉ dành cho sandbox bốn đơn của bài.
DELETE FROM order_enriched;
INSERT INTO order_enriched(
  order_id, source, local_id, day, source_region_code,
  region_id, customer_id, amount, decision_id
)
SELECT
  order_id, source, local_id, day, source_region_code,
  region_id, customer_id, amount, decision_id
FROM stage_order_enriched;

DELETE FROM mart_daily_sales;
INSERT INTO mart_daily_sales(
  day, owner_bucket, region_id, total_amount, order_count
)
SELECT
  day, COALESCE(customer_id, 'PENDING'), region_id,
  SUM(amount), COUNT(*)
FROM order_enriched
GROUP BY day, COALESCE(customer_id, 'PENDING'), region_id;

DELETE FROM mart_owner_sales;
INSERT INTO mart_owner_sales(owner_bucket, total_amount, order_count)
SELECT owner_bucket, SUM(total_amount), SUM(order_count)
FROM mart_daily_sales
GROUP BY owner_bucket;

DELETE FROM mart_region_sales;
INSERT INTO mart_region_sales(region_id, total_amount, order_count)
SELECT region_id, SUM(total_amount), SUM(order_count)
FROM mart_daily_sales
GROUP BY region_id;
```

Đây là phép **tính lại từ nguồn**, không phải cộng thêm phần chênh lệch vào tổng cũ. Khi chạy lại, cách cộng thêm 50 vào C2 có thể làm C2 thành 100; tính lại hoặc thay đúng phân vùng sẽ tránh lỗi đó.

Với dữ liệu lớn, có thể chỉ dựng lại phạm vi bị tác động, nhưng phải lấy **hợp của khóa cũ và mới**. O3 làm thay đổi cả C1 lẫn C2. Nếu chỉ làm mới C2, C1 có thể vẫn giữ 150. Nếu mart có khóa ngày và vùng, phải xử lý các tổ hợp cũ/mới liên quan và xóa tổ hợp không còn dữ liệu, không chỉ upsert các dòng còn xuất hiện.

Thay đổi quy tắc vùng là một nhánh tác động riêng: các đơn mang mã N trong khoảng áp dụng cũng phải được xét, kể cả đơn không đổi chủ sở hữu.

## 8. Đối soát, truy nguyên và kết thúc giao dịch

### 8.1. Kết quả tự đối chiếu ở cấp đơn

| Đơn | Khóa hồ sơ nguồn | Khách hàng sau sửa | Mã vùng nguồn | Vùng chuẩn | amount |
|---|---|---|---|---|---:|
| O1 | CRM/A1 | C1 | N | R1 | 80 |
| O2 | SHOP/B8 | C1 | N | R2 | 20 |
| O3 | CRM/A2 | C2 | N | R2 | 50 |
| O4 | SHOP/B9 | Chưa gán | N | R2 | 10 |

Hai kiểm tra biên không thể bỏ qua là O1 và O2. Ngày cập nhật của hồ sơ không tham gia chọn vùng cho đơn.

### 8.2. Kết quả tổng hợp

| Nhóm chủ sở hữu | Trước sửa | Sau sửa | Số đơn sau sửa |
|---|---:|---:|---:|
| C1 | 150 | 100 | 2 |
| C2 | Chưa có | 50 | 1 |
| PENDING | 10 | 10 | 1 |
| Tổng | 160 | 160 | 4 |

| Vùng chuẩn | Các đơn | Tổng | Số đơn |
|---|---|---:|---:|
| R1 | O1 | 80 | 1 |
| R2 | O2, O3, O4 | 80 | 3 |

Tổng theo chủ sở hữu và tổng theo vùng là hai cách phân nhóm **cùng bốn đơn**. Không cộng 160 của hai báo cáo thành 320.

Kiểm tra sau khi dựng lại:

```sql
SELECT * FROM mart_owner_sales ORDER BY owner_bucket;
SELECT * FROM mart_region_sales ORDER BY region_id;

SELECT
  COUNT(*) AS rows_count,
  COUNT(DISTINCT order_id) AS unique_orders,
  SUM(amount) AS total_amount,
  COUNT(*) FILTER (WHERE source_region_code <> 'N'
                     OR source_region_code IS NULL) AS changed_source_codes
FROM order_enriched;
-- Kỳ vọng: 4, 4, 160, 0.

SELECT
  (SELECT SUM(amount) FROM raw_order) AS raw_total,
  (SELECT SUM(amount) FROM order_enriched) AS fact_total,
  (SELECT SUM(total_amount) FROM mart_daily_sales) AS daily_total,
  (SELECT SUM(total_amount) FROM mart_owner_sales) AS owner_total,
  (SELECT SUM(total_amount) FROM mart_region_sales) AS region_total;
-- Cả năm giá trị đều là 160.
```

Kiểm tra cả tên master C1 = An, C2 = Binh; bốn liên kết đúng bảng mục 3.2; hàng chờ chỉ có SHOP/B9; không có liên kết trỏ tới khách hàng không tồn tại.

### 8.3. Truy vấn tìm đơn đổi chủ sở hữu

So sánh với ảnh chụp **của quyết định**, không so với bảng đã bị ghi đè:

```sql
SELECT
  o.order_id, o.source, o.local_id,
  b.customer_id AS old_customer_id,
  l.customer_id AS new_customer_id,
  o.amount
FROM raw_order o
JOIN split_before b
  ON b.event_id = 'tach-ho-so-khach-hang-v1'
 AND b.source = o.source AND b.local_id = o.local_id
JOIN customer_link l
  ON l.source = o.source AND l.local_id = o.local_id
WHERE b.customer_id IS DISTINCT FROM l.customer_id
ORDER BY o.order_id;
```

Kỳ vọng duy nhất:

| order_id | source | local_id | old_customer_id | new_customer_id | amount |
|---|---|---|---|---|---:|
| O3 | CRM | A2 | C1 | C2 | 50 |

`IS DISTINCT FROM` so sánh được cả giá trị rỗng. Nếu dùng `<>`, những chuyển đổi từ chưa gán sang đã gán hoặc ngược lại có thể bị bỏ sót. O4 chưa gán trước và sau nên không xuất hiện ở kết quả này.

Truy vấn giúp giải thích chính xác điều gì thay đổi. Không dùng kết quả đó để khẳng định mọi thay đổi của lần sửa đều nằm ở O3: vùng chuẩn của các đơn còn được tính theo quy tắc thời gian riêng.

### 8.4. Commit hoặc rollback

Chỉ sau khi các truy vấn và kỳ vọng trên đều khớp mới kết thúc:

```sql
COMMIT;
-- Nếu có sai lệch hoặc ngoại lệ, không cố COMMIT:
-- ROLLBACK; tìm nguyên nhân rồi chạy lại trên đầu vào nhất quán.
```

Trong tác vụ tự động, biến mọi kiểm tra bắt buộc thành điều kiện làm job thất bại, không chỉ ghi cảnh báo. Đánh dấu thành công hoặc làm mới bản xuất sau khi công bố phiên bản đã kiểm tra.

Nếu đã commit mà cần đảo quyết định, lập một quyết định bù có dấu vết và kiểm tra tác động. Không chép ngược ảnh chụp một cách mù quáng nếu sau đó đã có quyết định mới hoặc dữ liệu mới.

## 9. Thử chạy lại để kiểm tra tính lũy đẳng

Chạy lại các bước sửa với **cùng bốn hồ sơ, cùng bốn đơn, cùng quyết định và cùng quy tắc vùng**. Đối chiếu:

| Hạng mục | Sau lần 1 | Sau lần 2 |
|---|---|---|
| Master trong phạm vi bài | C1/V1/An; C2/V2/Binh | Không đổi; không có C3 |
| Liên kết | A1, B8 → C1; A2 → C2; B9 chưa gán | Không đổi |
| Hàng chờ | Một dòng SHOP/B9 | Vẫn một dòng |
| Quyết định | Một mã quyết định | Không thêm quyết định trùng |
| Ảnh chụp trước sửa | Ba hồ sơ ở C1; B9 chưa gán | Không bị thay bằng trạng thái sau sửa |
| Đơn và tổng | 4 mã duy nhất, tổng 160 | Không đổi |
| Tổng khách hàng | C1 = 100; C2 = 50; chờ = 10 | Không đổi |
| Tổng vùng | R1 = 80; R2 = 80 | Không đổi |

Có hai câu hỏi khác nhau:

- **So với trạng thái gốc của quyết định, đơn nào đổi chủ?** Luôn là O3, kể cả sau lần chạy thứ hai, vì ảnh chụp trước sửa được giữ nguyên.
- **Lần chạy thứ hai tạo thêm thay đổi nghiệp vụ nào?** Không có. Chụp kết quả sau lần 1 rồi so với sau lần 2 theo hai chiều; các cột nghiệp vụ phải giống nhau.

Thời điểm job chạy hoặc log kỹ thuật có thể khác, nhưng không được dùng điều đó để che việc tăng số khách hàng hay nhân đôi doanh thu.

Nếu B9 sau này có thêm mã xác minh, đó là đầu vào mới và cần một quyết định mới. Không chạy lại quyết định cũ để đưa một hồ sơ đã được xử lý về trạng thái chờ.

## 10. Bài tập thực hành

Thực hiện trên bản sao dữ liệu, không xem bảng tự đối chiếu khi đang viết truy vấn:

1. Nạp hai CSV và tạo ánh xạ ban đầu với ba hồ sơ ở C1, B9 chưa gán. Kiểm chứng tổng trước sửa.
2. Viết bảng quyết định tách và giải thích vì sao P7 không đủ để ghép.
3. Sửa master, liên kết và tên đại diện; giữ B9 trong hàng chờ.
4. Ánh xạ vùng theo ngày, giữ mã gốc; thêm kiểm tra O1 và O2.
5. Tính lại fact, mart ngày, mart chủ sở hữu và mart vùng.
6. Viết truy vấn tìm các đơn đổi chủ sở hữu, sau đó chạy lại cùng quyết định.

**Sản phẩm cần nộp:**

- Bảng ánh xạ trước/sau và lý do tách.
- Hai bản ghi master, bảng hàng chờ, dấu vết quyết định và ảnh chụp trước sửa.
- Fact có cả khóa nguồn, mã vùng nguồn và vùng chuẩn.
- Kết quả đối soát cấp dòng, theo khách hàng, theo vùng và toàn bộ dữ liệu.
- Truy vấn đổi chủ với kết quả, cùng bằng chứng hai lần chạy không tạo khách hàng hoặc đơn mới.

### Những lỗi cần tự tìm

- Chọn An Nguyen vì chỉ sắp xếp theo ngày mới nhất.
- Gán B9 vào C2 theo tên hoặc liên lạc dùng chung.
- Nối chỉ bằng `local_id`, hoặc nối nhiều phiên bản liên kết làm nhân đôi đơn.
- Dùng `INNER JOIN` vào master rồi bỏ mất O4 và 10 ở nhóm chờ.
- Ánh xạ vùng theo ngày chạy job hoặc dùng biên ngày chồng lấn.
- Chỉ cập nhật C2 mà không trừ ảnh hưởng khỏi C1.
- Ghi đè ảnh chụp trước sửa khi chạy lại.
- Kiểm tra tổng 160 nhưng không kiểm tra từng chủ sở hữu và bốn mã đơn duy nhất.

## Kết luận

Một lần tách đúng phải thay đổi **liên kết danh tính**, không phá dữ liệu nguồn; chọn thuộc tính theo quy tắc rõ ràng; giữ trường hợp chưa chắc chắn trong hàng chờ; và tính lại toàn bộ nhánh phụ thuộc. Bằng chứng hoàn tất của bài là C1 = 100, C2 = 50, chờ = 10; R1 = R2 = 80; tổng 160 với bốn đơn duy nhất, cùng kết quả không đổi khi chạy lại.
