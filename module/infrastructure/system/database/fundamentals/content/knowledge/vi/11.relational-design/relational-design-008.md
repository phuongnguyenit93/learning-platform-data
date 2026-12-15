# Các lựa chọn ánh xạ kiểu cha–con vào bảng

Một hệ thống quản lý tài sản có cả **tài sản vật lý** (máy tính, máy in) và **tài sản số** (tệp dữ liệu, giấy phép sử dụng phần mềm). Cả hai đều có mã tài sản và tên; nhưng tài sản vật lý có số sê-ri và khối lượng, còn tài sản số có định dạng tệp và kích thước byte. Nên lưu tất cả vào **một bảng**, tạo **một bảng tài sản chung kèm các bảng riêng**, hay **mỗi loại một bảng hoàn chỉnh**?

Đó là bài toán **ánh xạ kiểu cha–con (supertype–subtype)** từ mô hình thực thể – quan hệ mở rộng (**EER, Enhanced Entity–Relationship**) sang mô hình quan hệ. Lựa chọn ánh xạ ảnh hưởng trực tiếp tới ràng buộc toàn vẹn, sự lặp dữ liệu, độ phức tạp của SQL, hiệu năng truy vấn và khả năng thêm kiểu mới.

Trong chương **Thiết kế quan hệ** của mô-đun **DATABASE_FUNDAMENTALS**, bài học này kết nối mô hình thực thể với cấu trúc bảng, định danh, khóa chính/khóa ngoại, chuẩn hóa, SQL, giao dịch và chỉ mục. Các ví dụ sử dụng **PostgreSQL**; nguyên tắc mô hình hóa có tính khái quát, còn chi tiết constraint và tính năng của từng DBMS cần được kiểm tra theo sản phẩm, phiên bản.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kiểu cha (supertype)** với **kiểu con (subtype)**, đặc biệt phân biệt quan hệ *is-a* với quan hệ *has-a* hay quan hệ một–nhiều.
2. Xác định hai chiều ràng buộc chuyên biệt hóa: **toàn phần/từng phần (total/partial)** và **loại trừ/chồng lấn (disjoint/overlapping)**.
3. So sánh ba chiến lược ánh xạ chính: **một bảng cho cả phân cấp**, **bảng cha + bảng con**, **một bảng cho mỗi kiểu con cụ thể**.
4. Lựa chọn **PK, FK, UNIQUE, NOT NULL, CHECK** phù hợp và nhận ra những bất biến khó thực thi bằng các constraint SQL thông thường.
5. Đọc và viết ví dụ DDL/SQL PostgreSQL cho từng chiến lược, cùng ví dụ truy vấn và thay đổi kiểu.
6. Đánh giá ảnh hưởng tới toàn vẹn dữ liệu, truy vấn đa hình, khả năng mở rộng, migration và vận hành.

## 2. Hiểu đúng kiểu cha và kiểu con

**Kiểu cha** là kiểu thực thể mô tả các thuộc tính, định danh và quy tắc chung. **Kiểu con** mô tả một tập con các thực thể kiểu cha có thuộc tính hoặc hành vi chuyên biệt. Quan hệ này gọi là **chuyên biệt hóa** (*specialization*) khi đi từ cha đến con, hoặc **khái quát hóa** (*generalization*) khi gom các kiểu con thành kiểu cha.

Ví dụ:

| Kiểu | Thuộc tính |
|---|---|
| **Asset (cha)** | `asset_id`, `asset_name` |
| **PhysicalAsset (con)** | Thuộc tính chung của Asset; thêm `serial_number`, `weight_kg` |
| **DigitalAsset (con)** | Thuộc tính chung của Asset; thêm `file_format`, `size_bytes` |

Một máy tính có mã tài sản `301` là một **PhysicalAsset** và đồng thời cũng là một **Asset**. Nó **giữ cùng một danh tính**, không phải một tài sản cha độc lập và một tài sản con độc lập.

```mermaid
classDiagram
    class Asset {
        +BIGINT asset_id
        +TEXT asset_name
    }
    class PhysicalAsset {
        +TEXT serial_number
        +NUMERIC weight_kg
    }
    class DigitalAsset {
        +TEXT file_format
        +BIGINT size_bytes
    }
    Asset <|-- PhysicalAsset
    Asset <|-- DigitalAsset
```

**Đây là quan hệ “là một” (*is-a*)**: tài sản vật lý *là một* tài sản. Nó khác với:

- **Quan hệ một–nhiều (1:N):** khách hàng **có nhiều** đơn hàng. Đơn hàng không phải là một loại khách hàng; đơn hàng có định danh riêng và FK `customer_id`.
- **Quan hệ thành phần (*part-of/has-a*):** máy tính **có** các linh kiện. Linh kiện không phải kiểu con của máy tính.
- **Quan hệ tự tham chiếu:** nhân viên có người quản lý cũng là nhân viên; hai bản ghi là **hai cá thể khác nhau**, không phải một cá thể ở hai kiểu.

Khi ánh xạ supertype–subtype, câu hỏi trọng tâm là **cùng một thực thể được biểu diễn ở những bảng nào**, và cách giữ nhất quán giữa các phần biểu diễn đó.

## 3. Các ràng buộc EER cần xác định trước khi chọn bảng

### 3.1. Toàn phần (total) và từng phần (partial)

- **Chuyên biệt hóa toàn phần (total):** mọi thực thể thuộc kiểu cha **phải thuộc ít nhất một kiểu con**. Ví dụ, nếu hệ thống chỉ quản lý tài sản vật lý và tài sản số thì mọi `Asset` bắt buộc thuộc ít nhất một trong hai kiểu.
- **Chuyên biệt hóa từng phần (partial):** một thực thể kiểu cha **có thể chưa thuộc kiểu con nào**. Ví dụ, tài sản đang phân loại có thể được tạo ở mức `Asset` rồi xác định loại sau.

Toàn phần là ràng buộc về **tồn tại kiểu con**, không đơn giản là “cột loại không được NULL”. Một bảng cha có `asset_kind = 'PHYSICAL'` nhưng chưa có hàng ở bảng con vật lý vẫn vi phạm quy tắc toàn phần về nghiệp vụ.

### 3.2. Loại trừ nhau (disjoint) và chồng lấn (overlapping)

- **Loại trừ nhau (disjoint):** một thực thể thuộc **tối đa một** kiểu con trong tập đang xét. Trong ví dụ giả định, một tài sản được phân loại **hoặc vật lý hoặc số**.
- **Chồng lấn (overlapping):** một thực thể có thể thuộc **nhiều kiểu con cùng lúc**. Ví dụ, một nhân viên có thể đồng thời thuộc kiểu **Người hướng dẫn (Mentor)** và **Người kiểm thử (Tester)**.

Hai chiều này **độc lập**: một phân cấp có thể total-disjoint, partial-disjoint, total-overlapping hoặc partial-overlapping.

| Quy tắc | Một tài sản chỉ thuộc Physical | Một tài sản thuộc cả Physical và Digital | Một tài sản chưa thuộc kiểu con nào |
|---|---|---|---|
| **Total + Disjoint** | Hợp lệ | Không hợp lệ | Không hợp lệ |
| **Partial + Disjoint** | Hợp lệ | Không hợp lệ | Hợp lệ |
| **Total + Overlapping** | Hợp lệ | Hợp lệ | Không hợp lệ |
| **Partial + Overlapping** | Hợp lệ | Hợp lệ | Hợp lệ |

Bảng này giả định chỉ có hai kiểu con đang xét. Tính hợp lệ của từng trường hợp thay đổi theo **quy tắc được nghiệp vụ xác nhận**, không suy ra chỉ từ tên của kiểu con.

### 3.3. Câu hỏi phải có lời giải trước khi ánh xạ

1. Kiểu cha có được tạo **độc lập** khi chưa biết kiểu con hay không?
2. Một thực thể có thể mang **nhiều vai trò/kiểu con** đồng thời không?
3. Mã `asset_id` có phải là định danh **duy nhất trên toàn phân cấp** không?
4. Hệ thống khác có cần **FK trỏ tới bất kỳ Asset nào** mà không cần biết kiểu con không?
5. Kiểu con có bao nhiêu trường riêng và các trường này có bắt buộc?
6. Người dùng thường đọc **tất cả tài sản**, hay chủ yếu chỉ một loại tài sản?
7. Nếu đổi loại, có phải giữ **cùng danh tính và lịch sử** không?

Những câu trả lời này quyết định liệu một cách ánh xạ có bảo toàn ngữ nghĩa và ràng buộc hay không.

## 4. Tổng quan ba cách ánh xạ phổ biến

Từ cùng một phân cấp `Asset → PhysicalAsset, DigitalAsset`, ta có ba cách chính:

| Chiến lược | Tên thường dùng | Cách lưu một tài sản vật lý |
|---|---|---|
| **Một bảng cho cả phân cấp** | *Single table inheritance*, *table per hierarchy* (**TPH**) | Một hàng trong `assets` chứa thuộc tính chung, `asset_kind` và các trường vật lý |
| **Bảng cha và bảng con** | *Class table inheritance*, *table per type* (**TPT/Joined**) | Một hàng ở `assets` và một hàng ở `physical_assets` **cùng khóa** |
| **Một bảng cho mỗi kiểu cụ thể** | *Concrete table inheritance*, *table per concrete class* (**TPC**) | Một hàng ở `physical_assets` chứa cả thuộc tính chung lẫn riêng, không cần hàng cha |

Tên TPH/TPT/TPC phổ biến trong một số ORM; tài liệu của các công cụ khác có thể dùng tên khác hoặc giới hạn khác. Đây là **các chiến lược biểu diễn lược đồ**, không phải ba luật bất biến áp dụng cho mọi hệ quản trị.

```mermaid
flowchart TB
    E["Mô hình EER: Asset có PhysicalAsset và DigitalAsset"]
    E --> A["TPH: một bảng có cột phân loại"]
    E --> B["TPT: bảng Asset + hai bảng con cùng PK"]
    E --> C["TPC: hai bảng kiểu cụ thể chứa cả thuộc tính chung"]
```

Ba phần tiếp theo mô tả những **thiết kế thay thế**. DDL dùng tên bảng `demo_*` khác nhau để người đọc có thể quan sát và so sánh mà không nhầm rằng cả ba phải được triển khai đồng thời trong một hệ thống.

## 5. Lựa chọn A: một bảng cho toàn phân cấp (TPH)

### 5.1. Nguyên tắc

Gộp tất cả thuộc tính chung và thuộc tính riêng vào **một bảng**, có cột **discriminator** (dấu phân loại) như `asset_kind`:

| asset_id | asset_name | asset_kind | serial_number | weight_kg | file_format | size_bytes |
|---:|---|---|---|---:|---|---:|
| 301 | Máy tính A | PHYSICAL | SN-301 | 2.50 | NULL | NULL |
| 302 | Tài liệu B | DIGITAL | NULL | NULL | PDF | 102400 |

`NULL` trong trường chuyên biệt **có thể là kết quả hợp lệ của việc cột không áp dụng cho loại đó**, khác với thiếu dữ liệu bắt buộc. Các điều kiện `CHECK` nên thể hiện rõ sự phân biệt này.

### 5.2. DDL PostgreSQL minh họa

Ví dụ giả định phân cấp **total + disjoint**: mỗi tài sản đúng một trong hai loại.

```sql
CREATE TABLE demo_assets_single (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    asset_kind TEXT NOT NULL
        CHECK (asset_kind IN ('PHYSICAL', 'DIGITAL')),

    -- Thuộc tính riêng của PHYSICAL:
    serial_number TEXT UNIQUE,
    weight_kg NUMERIC(12,3),

    -- Thuộc tính riêng của DIGITAL:
    file_format TEXT,
    size_bytes BIGINT,

    CONSTRAINT ck_weight_positive
        CHECK (weight_kg IS NULL OR weight_kg > 0),
    CONSTRAINT ck_size_nonnegative
        CHECK (size_bytes IS NULL OR size_bytes >= 0),
    CONSTRAINT ck_asset_type_fields
        CHECK (
            (
                asset_kind = 'PHYSICAL'
                AND serial_number IS NOT NULL
                AND weight_kg IS NOT NULL
                AND file_format IS NULL
                AND size_bytes IS NULL
            )
            OR
            (
                asset_kind = 'DIGITAL'
                AND serial_number IS NULL
                AND weight_kg IS NULL
                AND file_format IS NOT NULL
                AND size_bytes IS NOT NULL
            )
        )
);
```

Vì `asset_kind` được khai báo `NOT NULL` và các nhánh dùng `IS NULL`/`IS NOT NULL`, ràng buộc đảm bảo các trường bắt buộc cho từng loại không bị bỏ trống. Điều này quan trọng vì trong SQL, biểu thức `CHECK` trả về **UNKNOWN** (ví dụ do `NULL`) thông thường vẫn không bị từ chối; không nên thay `IS NOT NULL` bằng các so sánh dễ sinh UNKNOWN.

```sql
INSERT INTO demo_assets_single
    (asset_id, asset_name, asset_kind, serial_number, weight_kg)
VALUES
    (301, 'Máy tính A', 'PHYSICAL', 'SN-301', 2.500);

INSERT INTO demo_assets_single
    (asset_id, asset_name, asset_kind, file_format, size_bytes)
VALUES
    (302, 'Tài liệu B', 'DIGITAL', 'PDF', 102400);

SELECT asset_id, asset_name, serial_number, weight_kg
FROM demo_assets_single
WHERE asset_kind = 'PHYSICAL';
```

Nếu thử chèn một hàng `PHYSICAL` không có `serial_number`, constraint `ck_asset_type_fields` sẽ từ chối. Nếu thử điền cả `serial_number` lẫn `file_format` cho một hàng `DIGITAL`, constraint cũng từ chối theo quy tắc loại trừ của ví dụ.

### 5.3. Ưu điểm và hạn chế

**Ưu điểm:**

- Một khóa chính chung; bảng nghiệp vụ khác có thể đặt FK trực tiếp tới `demo_assets_single(asset_id)`.
- Truy vấn toàn bộ kiểu cha **không cần JOIN hoặc UNION giữa các bảng subtype**.
- Có thể thực thi nhiều ràng buộc total-disjoint bằng `NOT NULL` và `CHECK` trong cùng một hàng.
- Thay đổi một số thuộc tính chung thường chỉ tác động một bảng.

**Hạn chế:**

- Càng nhiều kiểu con và thuộc tính riêng, càng có nhiều cột không áp dụng (thường là `NULL`).
- Thêm một kiểu con có thể phải thêm cột, sửa ràng buộc và các phần mã liên quan.
- `NOT NULL` trên từng cột chuyên biệt không sử dụng trực tiếp được cho tất cả hàng; phải kiểm tra có điều kiện.
- Một discriminator duy nhất phù hợp với **disjoint**, nhưng không biểu diễn trực tiếp việc một cá thể thuộc **nhiều subtype**. Với overlapping, cần thiết kế các dấu vai trò hoặc cơ chế khác; việc nhét mọi vai trò vào một chuỗi `asset_kind` dễ gây mâu thuẫn.

Không phải mọi cột `NULL` đều gây sai chuẩn hóa. Đánh giá chuẩn hóa phải xét khóa, phụ thuộc hàm và ngữ nghĩa dữ liệu, không chỉ đếm số ô `NULL`.

## 6. Lựa chọn B: bảng cha và bảng con (TPT/Joined)

### 6.1. Nguyên tắc

Tạo một bảng **chung** chứa định danh và thuộc tính dùng cho mọi tài sản; mỗi kiểu con có bảng riêng chứa **chỉ các thuộc tính chuyên biệt**. Một tài sản vật lý được lưu bằng hai hàng chia sẻ **cùng `asset_id`**.

```text
demo_assets_joined
  asset_id (PK) | asset_name | asset_kind
  301           | Máy tính A | PHYSICAL

demo_physical_assets_joined
  asset_id (PK, FK -> demo_assets_joined) | serial_number | weight_kg
  301                                      | SN-301        | 2.500
```

Điểm then chốt: `physical_assets.asset_id` vừa là **PK của bảng con** vừa là **FK tới bảng cha**. Ràng buộc `PRIMARY KEY` bảo đảm mỗi tài sản chỉ có tối đa một hàng trong kiểu con đó; FK bảo đảm hàng con không tồn tại nếu không có hàng cha. Đây là quan hệ **cùng danh tính (shared primary key)**, thường được mô tả bằng quan hệ 1:0..1 giữa hai bảng.

### 6.2. DDL PostgreSQL có kiểm tra loại con

Để minh họa rõ phân cấp **disjoint**, ví dụ bổ sung `asset_kind` ở bảng cha và một giá trị loại cố định tại mỗi bảng con. FK ghép `(asset_id, asset_kind)` giúp ngăn gắn sai loại.

```sql
CREATE TABLE demo_assets_joined (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    asset_kind TEXT NOT NULL
        CHECK (asset_kind IN ('PHYSICAL', 'DIGITAL')),
    UNIQUE (asset_id, asset_kind)
);

CREATE TABLE demo_physical_assets_joined (
    asset_id BIGINT PRIMARY KEY,
    asset_kind TEXT NOT NULL DEFAULT 'PHYSICAL'
        CHECK (asset_kind = 'PHYSICAL'),
    serial_number TEXT NOT NULL UNIQUE,
    weight_kg NUMERIC(12,3) NOT NULL CHECK (weight_kg > 0),
    CONSTRAINT fk_physical_parent
        FOREIGN KEY (asset_id, asset_kind)
        REFERENCES demo_assets_joined (asset_id, asset_kind)
        ON DELETE CASCADE
        ON UPDATE RESTRICT
);

CREATE TABLE demo_digital_assets_joined (
    asset_id BIGINT PRIMARY KEY,
    asset_kind TEXT NOT NULL DEFAULT 'DIGITAL'
        CHECK (asset_kind = 'DIGITAL'),
    file_format TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    CONSTRAINT fk_digital_parent
        FOREIGN KEY (asset_id, asset_kind)
        REFERENCES demo_assets_joined (asset_id, asset_kind)
        ON DELETE CASCADE
        ON UPDATE RESTRICT
);
```

`UNIQUE(asset_id, asset_kind)` ở bảng cha cho phép FK ghép tham chiếu đúng cặp khóa theo quy tắc PostgreSQL. Vì `asset_id` vốn là PK, cặp này cũng duy nhất về mặt logic; chỉ mục/constraint bổ sung có chi phí và trong thiết kế thực tế cần cân nhắc. Ý nghĩa của FK ghép là:

- Hàng trong `demo_physical_assets_joined` chỉ có thể tham chiếu cha có `asset_kind = 'PHYSICAL'`.
- Hàng trong `demo_digital_assets_joined` chỉ có thể tham chiếu cha có `asset_kind = 'DIGITAL'`.
- Một `asset_id` không thể đồng thời có hàng ở cả hai bảng con **theo các constraint hiện tại**, vì hàng cha chỉ có một giá trị `asset_kind`.

Ví dụ thêm dữ liệu trong một transaction:

```sql
BEGIN;

INSERT INTO demo_assets_joined (asset_id, asset_name, asset_kind)
VALUES
    (301, 'Máy tính A', 'PHYSICAL'),
    (302, 'Tài liệu B', 'DIGITAL');

INSERT INTO demo_physical_assets_joined
    (asset_id, serial_number, weight_kg)
VALUES (301, 'SN-301', 2.500);

INSERT INTO demo_digital_assets_joined
    (asset_id, file_format, size_bytes)
VALUES (302, 'PDF', 102400);

COMMIT;
```

Cùng một `asset_id` đại diện cho **một tài sản xuyên hai bảng**. Muốn đọc thuộc tính chung và riêng của tài sản vật lý, cần JOIN:

```sql
SELECT a.asset_id, a.asset_name,
       p.serial_number, p.weight_kg
FROM demo_assets_joined AS a
JOIN demo_physical_assets_joined AS p
  ON p.asset_id = a.asset_id
ORDER BY a.asset_id;
```

Nếu muốn đọc tất cả tài sản, chỉ cần truy vấn bảng cha để lấy trường chung; khi cần thêm trường chuyên biệt cho mọi loại, có thể dùng các `LEFT JOIN` hoặc các truy vấn phân nhánh.

### 6.3. Giới hạn quan trọng: FK từ con tới cha chưa đảm bảo “total”

Trong ví dụ, DBMS vẫn cho phép:

```sql
INSERT INTO demo_assets_joined (asset_id, asset_name, asset_kind)
VALUES (303, 'Máy in chưa nhập chi tiết', 'PHYSICAL');
```

Lúc này đã có **hàng cha PHYSICAL** nhưng chưa có hàng trong `demo_physical_assets_joined`. Các FK và `CHECK` ở trên vẫn hợp lệ. Vì thế, ví dụ thực thi **disjoint** ở các bảng con, nhưng **chưa thực thi bắt buộc có subtype** đối với mọi hàng cha.

Có thể tìm những hàng thiếu bản ghi kiểu con:

```sql
SELECT a.asset_id, a.asset_kind
FROM demo_assets_joined AS a
LEFT JOIN demo_physical_assets_joined AS p
  ON p.asset_id = a.asset_id
LEFT JOIN demo_digital_assets_joined AS d
  ON d.asset_id = a.asset_id
WHERE (a.asset_kind = 'PHYSICAL' AND p.asset_id IS NULL)
   OR (a.asset_kind = 'DIGITAL' AND d.asset_id IS NULL);
```

Nếu đặc tả EER là **total**, đây là sự khác biệt cần xử lý. Lựa chọn gồm: buộc ứng dụng tạo cha và con **cùng giao dịch**, kiểm chứng khi hoàn tất quy trình, hoặc dùng cơ chế ràng buộc/trigger phù hợp để DBMS thực thi bất biến tại thời điểm cần thiết. **Chỉ việc thao tác trong transaction không tự tạo ra constraint bắt buộc có bảng con**; transaction chỉ bảo đảm nguyên tử các lệnh được thực hiện.

Nếu đặc tả là **partial**, việc có cha nhưng chưa có con có thể hoàn toàn hợp lệ; khi đó phải điều chỉnh ý nghĩa và phạm vi của cột `asset_kind` cho phù hợp, chẳng hạn cho phép trạng thái chưa phân loại.

### 6.4. Ưu điểm và hạn chế

**Ưu điểm:**

- Mỗi bảng chuyên biệt có các cột riêng và `NOT NULL` đúng theo loại, tránh nhiều trường không áp dụng.
- Thuộc tính chung chỉ lưu một lần; thay đổi ở mức cha không cần đồng bộ nhiều bản sao.
- Có bảng cha **làm đích FK thống nhất** cho tất cả các loại tài sản.
- Dễ mô hình hóa **overlapping** bằng cách cho phép một `asset_id` xuất hiện ở nhiều bảng con khi nghiệp vụ cho phép (và thiết kế không đặt ràng buộc loại trừ như ví dụ).

**Hạn chế:**

- Đọc đủ thông tin một subtype thường cần JOIN; truy vấn nhiều loại có thể phức tạp.
- Tạo, xóa và chuyển kiểu yêu cầu phối hợp nhiều bảng, thường cần transaction.
- FK từ con tới cha chỉ bảo đảm **con có cha**, không mặc định bảo đảm **mọi cha có con**.
- Kiểm soát “một hàng cha thuộc đúng một subtype” có thể cần discriminator ghép như ví dụ hoặc cơ chế kiểm tra khác; với nhiều bảng con, quản lý thêm kiểu và migration phải được thiết kế cẩn thận.

**Hành vi xóa:** `ON DELETE CASCADE` từ cha tới con phù hợp nếu hàng con là phần mở rộng phụ thuộc của **cùng một thực thể**. Xóa hàng con riêng lẻ **không tự xóa hàng cha**. Nếu dùng subtype để ghi lịch sử cần lưu giữ, chính sách xóa phải được xem xét lại.

## 7. Lựa chọn C: mỗi kiểu cụ thể có một bảng hoàn chỉnh (TPC)

### 7.1. Nguyên tắc

Không tạo bảng cha vật lý. Mỗi bảng subtype chứa **cả thuộc tính dùng chung lẫn thuộc tính riêng**:

```text
demo_physical_assets_concrete
  asset_id | asset_name | serial_number | weight_kg

demo_digital_assets_concrete
  asset_id | asset_name | file_format | size_bytes
```

Cách này phù hợp nhất khi **mọi đối tượng đều thuộc một kiểu cụ thể**, các kiểu đủ độc lập và phần lớn truy vấn/quan hệ gắn với riêng từng loại. Nếu có thực thể cha **chưa thuộc subtype** (partial specialization), chỉ hai bảng concrete sẽ không lưu được thực thể đó nếu không bổ sung cấu trúc khác.

### 7.2. Ví dụ DDL và truy vấn tập hợp

```sql
CREATE TABLE demo_physical_assets_concrete (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    serial_number TEXT NOT NULL UNIQUE,
    weight_kg NUMERIC(12,3) NOT NULL CHECK (weight_kg > 0)
);

CREATE TABLE demo_digital_assets_concrete (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    file_format TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0)
);

INSERT INTO demo_physical_assets_concrete
    (asset_id, asset_name, serial_number, weight_kg)
VALUES (301, 'Máy tính A', 'SN-301', 2.500);

INSERT INTO demo_digital_assets_concrete
    (asset_id, asset_name, file_format, size_bytes)
VALUES (302, 'Tài liệu B', 'PDF', 102400);

CREATE VIEW demo_all_assets_concrete AS
SELECT asset_id, asset_name, 'PHYSICAL'::TEXT AS asset_kind
FROM demo_physical_assets_concrete
UNION ALL
SELECT asset_id, asset_name, 'DIGITAL'::TEXT AS asset_kind
FROM demo_digital_assets_concrete;

SELECT asset_id, asset_name, asset_kind
FROM demo_all_assets_concrete
ORDER BY asset_id;
```

`UNION ALL` giữ nguyên tất cả các hàng của hai bảng, **không tự loại trùng**. Từng bảng có PK riêng nhưng nếu ứng dụng chèn cùng `asset_id = 301` ở cả hai bảng, các PK **vẫn có thể hợp lệ** và view sẽ trả hai hàng cùng mã. Như vậy **không có ràng buộc PK toàn cục giữa hai bảng** trong thiết kế thuần TPC này.

### 7.3. Ưu điểm và hạn chế

**Ưu điểm:**

- Mỗi bảng có đúng những cột áp dụng cho kiểu đó; `NOT NULL` và constraint riêng được khai báo trực tiếp.
- Truy vấn chỉ một loại thường đơn giản, không cần JOIN với bảng cha.
- Dễ thay đổi một số thuộc tính riêng mà ít tác động các subtype khác.

**Hạn chế:**

- Thuộc tính chung như `asset_name` và các quy tắc chung phải **lặp lại trong định nghĩa của các bảng**; khi thêm/sửa thuộc tính chung cần thay đổi nhiều nơi.
- Truy vấn “tất cả tài sản” thường cần `UNION ALL` hoặc lớp kết hợp tương đương.
- Không có một **bảng cha thực** để FK thông thường từ bảng khác tham chiếu bất kỳ tài sản nào. Trong PostgreSQL, không thể dùng một view `UNION ALL` thông thường làm đích của FK.
- Tính duy nhất của `asset_id` **trên toàn phân cấp** không được bảo đảm bởi các PK riêng rẽ; cần cơ chế cấp ID và ràng buộc phù hợp nếu đây là yêu cầu.
- Nếu một thực thể xuất hiện ở nhiều subtype chồng lấn, thuộc tính chung có nguy cơ **bị nhân bản và không nhất quán**.
- Partial specialization hoặc việc thay đổi loại có thể đòi hỏi thêm bảng, chuyển dữ liệu và xử lý tham chiếu phức tạp.

Giải pháp như tạo **bảng đăng ký định danh chung** có thể giải quyết FK hoặc tính duy nhất xuyên kiểu, nhưng khi đó kiến trúc đã trở thành một **biến thể lai**, không còn là TPC thuần chỉ có các bảng con.

## 8. Bảng so sánh để lựa chọn

| Tiêu chí | TPH: một bảng | TPT: cha + con | TPC: mỗi kiểu một bảng |
|---|---|---|---|
| Thuộc tính chung | Một bản trong mỗi hàng của bảng duy nhất | Một lần ở hàng bảng cha | Lặp lại trong từng bảng subtype |
| Thuộc tính riêng | Các cột không áp dụng thường là `NULL` | Nằm ở bảng con phù hợp | Nằm trong bảng kiểu cụ thể |
| Truy vấn mọi tài sản | Đọc một bảng | Đọc bảng cha cho trường chung; JOIN nếu cần chi tiết | Thường `UNION ALL` các bảng cụ thể |
| Truy vấn đầy đủ một subtype | Lọc discriminator | JOIN cha với con | Đọc một bảng subtype |
| FK từ đối tượng khác tới mọi loại | Dễ, một PK chung | Dễ, FK tới PK bảng cha | Khó, vì không có bảng cha làm đích |
| Ràng buộc total-disjoint | Có thể kiểm tra bằng `CHECK` trong một hàng | Cần chú ý kiểm tra **cha phải có con**, ngoài các FK | Phụ thuộc cách cấp ID và bảo đảm mỗi thực thể thuộc đúng một bảng |
| Overlapping subtypes | Không thuận tiện nếu chỉ có một discriminator | Tự nhiên hơn với nhiều bảng con cùng khóa cha, nếu cho phép | Có nguy cơ nhân bản thuộc tính chung |
| Thêm kiểu con | Sửa bảng chung và constraint | Thêm bảng con; có thể sửa discriminator/constraint | Thêm bảng và các truy vấn hợp nhất |
| Độ phức tạp ghi | Thường một bảng | Thường nhiều bảng trong một transaction | Một bảng subtype, nhưng đổi kiểu phức tạp |
| Nguy cơ chính | Cột không áp dụng và constraint có điều kiện | Thiếu hàng con hoặc sai loại nếu thiếu ràng buộc | Trùng định danh xuyên bảng, lặp quy tắc và thiếu FK cha |

**Không có chiến lược tối ưu tuyệt đối.** Cần lựa chọn theo tính đúng của mô hình nghiệp vụ trước, sau đó mới đánh giá SQL, index, chi phí JOIN/UNION, khối lượng ghi và yêu cầu mở rộng. Tránh suy rằng một kỹ thuật luôn “nhanh hơn” nếu chưa có tải và truy vấn thực tế để đo.

## 9. Ánh xạ partial, total, disjoint và overlapping

### 9.1. Với phân cấp total + disjoint

Mỗi thực thể **đúng một** subtype:

- **TPH:** một cột `asset_kind` bắt buộc, cộng `CHECK` có điều kiện, thường diễn đạt rõ nhất. Đặc biệt khi các subtype ít thuộc tính riêng.
- **TPT:** bảng cha và subtype cùng PK; FK ghép với discriminator có thể ngăn nhầm loại như ví dụ. Cần **bổ sung bảo đảm hàng con tồn tại** nếu đòi total tại thời điểm dữ liệu được chấp nhận.
- **TPC:** khả thi nếu mọi kiểu đều có bảng cụ thể và không cần cha độc lập. Cần giải quyết định danh toàn cục và tham chiếu đa hình nếu có.

### 9.2. Với phân cấp partial + disjoint

Một thực thể có thể chỉ thuộc kiểu cha:

- **TPH:** cho phép loại `BASE` hoặc trạng thái chưa xác định và quy định các cột subtype tương ứng.
- **TPT:** có thể lưu riêng hàng cha chưa có bảng con; tuy nhiên cột discriminator phải cho phép và diễn đạt đúng trạng thái này.
- **TPC:** chỉ bảng con không lưu được hàng kiểu cha độc lập. Cần cấu trúc bổ sung nếu nghiệp vụ cần lưu.

### 9.3. Với phân cấp overlapping

Ví dụ một `Employee` có thể vừa là `Mentor` vừa là `Tester`. Một giá trị đơn `employee_kind = 'MENTOR'` hoặc `'TESTER'` không mô tả được cả hai vai trò cùng lúc.

**TPT với bảng cha và các bảng vai trò** thường tự nhiên:

```text
employees(employee_id PK, full_name)
mentors(employee_id PK, FK -> employees, mentor_level)
testers(employee_id PK, FK -> employees, test_specialty)
```

Nếu một `employee_id` có hàng trong cả hai bảng `mentors` và `testers`, nó đồng thời có hai vai trò. Để **cấm** chồng lấn thì phải bổ sung constraint/logic thích hợp; FK riêng của mỗi bảng không tự cấm điều đó.

TPH vẫn có thể biểu diễn overlapping bằng nhiều cột đánh dấu hoặc các trường điều kiện, nhưng cần xử lý tổ hợp vai trò và trường áp dụng tương ứng. TPC thuần có nguy cơ trùng thuộc tính chung giữa các bảng vai trò.

### 9.4. “Đúng một” khác “nhiều nhất một”

Trong TPT, cấu trúc bảng con có PK=FK thường đảm bảo **một hàng cha có nhiều nhất một hàng trong từng bảng con**. Muốn total-disjoint đúng nghĩa, cần cả:

1. **Loại trừ:** không thể đồng thời có hàng ở hai kiểu con loại trừ nhau.
2. **Bao phủ:** mọi hàng cha phải có ít nhất một hàng trong đúng kiểu con.

Các FK một chiều từ con sang cha thường chỉ bảo đảm sự tồn tại của cha. Nếu không có thêm ràng buộc, có thể vẫn tồn tại cha **không có con**. Đó là lý do một lược đồ trông “đúng quan hệ 1:1” vẫn chưa chắc thực thi đúng toàn bộ đặc tả EER.

## 10. Chọn khóa, quan hệ tham chiếu và tính toàn vẹn

### 10.1. Dùng chung định danh giữa cha và con

Đối với TPT, cách chuẩn là:

```sql
-- Mẫu minh họa; không chạy độc lập:
CREATE TABLE child_type (
    asset_id BIGINT PRIMARY KEY
        REFERENCES parent_type(asset_id),
    subtype_attribute TEXT NOT NULL
);
```

Mỗi hàng con **không cần một ID mới hoàn toàn khác** nếu nó biểu diễn chính thực thể cha. Nếu thêm `child_id` làm PK độc lập và `asset_id` là FK không duy nhất, một tài sản có thể có **nhiều hàng con** cùng kiểu, trái với định nghĩa “một thực thể ở một subtype”. Nếu thật sự cần các bản ghi lặp, cần xác định đó có phải là **một quan hệ 1:N khác** hay không.

### 10.2. FK từ bảng nghiệp vụ khác

Giả sử bảng `asset_events` ghi sự kiện cho **mọi loại tài sản**:

- Với **TPH**, FK trỏ tới `demo_assets_single(asset_id)`.
- Với **TPT**, FK trỏ tới `demo_assets_joined(asset_id)`.
- Với **TPC** thuần, hai bảng cụ thể không tạo một đích FK chung. Một cặp `(asset_kind, asset_id)` trong bảng sự kiện chỉ mô tả **tham chiếu đa hình ở mức ứng dụng**; FK SQL thông thường không tự chọn giữa các bảng đích theo `asset_kind`.

Nếu hệ thống thường xuyên cần nhiều quan hệ như `asset_events`, `asset_permissions` hoặc `asset_owners` trỏ tới **Asset nói chung**, sự tồn tại của bảng cha là một tiêu chí thiết kế đáng kể.

### 10.3. Ràng buộc kiểu chuyên biệt

Ví dụ: tài sản vật lý phải có `serial_number` không rỗng, tài sản số phải có `file_format`. Có thể:

- Dùng **TPH** với `CHECK` theo discriminator.
- Dùng **TPT** với `NOT NULL` ngay trong bảng con và ràng buộc bảo đảm loại con đúng với loại cha.
- Dùng **TPC** với `NOT NULL` ở bảng cụ thể; đồng thời phải giữ nhất quán thuộc tính chung nếu một thực thể được biểu diễn ở nhiều bảng.

Đừng kỳ vọng DBMS tự hiểu quan hệ EER từ **tên bảng** hoặc **tên cột**. Lược đồ phải khai báo constraint thực sự, và những ràng buộc vượt khả năng của constraint cần được xử lý bằng thiết kế và cơ chế bổ sung.

## 11. Khi thêm subtype mới hoặc chuyển kiểu của một thực thể

### 11.1. Thêm kiểu `ServiceAsset`

Giả sử nghiệp vụ bổ sung **tài sản dạng dịch vụ** với thuộc tính riêng `service_provider` và `renewal_date`.

| Chiến lược | Thay đổi thường cần |
|---|---|
| **TPH** | Thêm cột chuyên biệt; mở rộng discriminator/`CHECK` và mã ứng dụng hiểu loại mới |
| **TPT** | Thêm bảng `service_assets`; cập nhật quy tắc phân loại và ràng buộc kiểu cha/con |
| **TPC** | Thêm bảng kiểu cụ thể chứa cả thuộc tính chung; cập nhật `UNION ALL`/view, truy vấn và cơ chế ID nếu có |

Nếu hệ thống mở rộng subtype thường xuyên, tác động schema và độ khó migration trở thành tiêu chí cần đánh giá, ngoài hiệu năng đọc ở thời điểm hiện tại.

### 11.2. Chuyển từ Physical sang Digital

Khi một tài sản đổi loại nhưng vẫn giữ `asset_id`:

- **TPH:** sửa discriminator và các cột chuyên biệt **trong cùng một hàng**, sao cho ràng buộc `CHECK` cuối cùng vẫn đúng. Ví dụ thường cần đặt các trường vật lý về `NULL` và điền trường số trong cùng câu `UPDATE`.
- **TPT:** phối hợp xóa/chuyển bản ghi subtype cũ, cập nhật discriminator và tạo subtype mới **trong một transaction**. Với constraint `ON UPDATE RESTRICT` ở ví dụ, thao tác thay đổi loại cha khi con cũ còn tồn tại sẽ bị chặn; phải lập thứ tự migration hợp lệ.
- **TPC:** chuyển hàng giữa hai bảng cụ thể, đồng thời xử lý những tham chiếu vốn đang trỏ tới bảng cũ. Không có bảng cha chung nên thay đổi thường phức tạp hơn nếu nhiều quan hệ bên ngoài phụ thuộc ID.

Trước khi triển khai cần trả lời: “đổi loại” có thật sự giữ nguyên **cùng thực thể**, hay đây là **một thực thể mới thay thế thực thể cũ**? Nếu ý nghĩa nghiệp vụ thay đổi, không thể quyết định chỉ từ kỹ thuật SQL.

### 11.3. Tương thích truy vấn và migration

Một thay đổi ánh xạ có thể khiến ứng dụng phải thay `SELECT`, `JOIN`, API hoặc đối tượng ORM. Nên duy trì hợp đồng dữ liệu rõ ràng, kiểm thử các truy vấn đa hình, kiểm tra thống kê/index và triển khai migration có thể kiểm soát. Với bảng lớn, các thao tác viết lại bảng hoặc tạo chỉ mục có thể ảnh hưởng khóa và thời gian xử lý.

## 12. Tác động đến chuẩn hóa và hiệu năng

### 12.1. Chuẩn hóa và thuộc tính chung

TPT lưu thuộc tính chung ở bảng cha, tránh phải cập nhật nhiều bản sao khi cùng một thực thể được tham gia ở nhiều subtype. TPC lặp cấu trúc thuộc tính chung qua các bảng, nhưng **lặp định nghĩa cột ở các bảng khác nhau** không mặc nhiên là vi phạm chuẩn hóa của từng quan hệ; nguy cơ đặc biệt rõ khi **một thực thể xuất hiện ở nhiều bảng** và giá trị chung bị sao chép.

TPH có nhiều cột không áp dụng, nhưng không thể tuyên bố “TPH luôn phi chuẩn hóa” nếu chưa phân tích các phụ thuộc hàm, tính loại trừ và quy tắc nghiệp vụ.

### 12.2. Đọc, ghi và chỉ mục

| Tình huống | Nhận xét thực tế |
|---|---|
| Đọc thông tin chung của mọi tài sản | TPH/TPT thường đơn giản vì có một bảng chung; TPC cần kết hợp |
| Đọc đủ thông tin một subtype | TPH lọc discriminator; TPT JOIN; TPC đọc một bảng |
| Chèn một tài sản đầy đủ | TPH thường một hàng; TPT cần hàng cha và hàng con; TPC một hàng subtype |
| Thay thuộc tính chung | TPH/TPT có một nơi ghi theo từng tài sản; TPC có thể cần phối hợp nếu thực thể hiện ở nhiều bảng |
| Thêm subtype mới | TPH cần sửa cấu trúc bảng chính; TPT thêm bảng và quy tắc; TPC thêm bảng cùng logic hợp nhất |
| Chỉ mục | Phụ thuộc lọc theo loại, tần suất JOIN, kích thước từng bảng và tải ghi thực tế |

Trong PostgreSQL, TPH có thể cân nhắc **chỉ mục từng phần** (*partial index*) cho các truy vấn của một subtype:

```sql
CREATE INDEX idx_assets_physical_name
ON demo_assets_single (asset_name)
WHERE asset_kind = 'PHYSICAL';
```

Chỉ mục từng phần này có thể hữu ích khi thường xuyên tìm tài sản vật lý theo tên; nó không có nghĩa là mọi truy vấn sẽ dùng chỉ mục. Ví dụ TPH đã có chỉ mục phục vụ `UNIQUE(serial_number)`, nên không cần tạo thêm một chỉ mục giống hệt cho số sê-ri. Hãy kiểm tra `EXPLAIN` và chi phí ghi trước khi tạo chỉ mục bổ sung.

### 12.3. Đừng chọn mô hình chỉ vì sợ JOIN

Một câu JOIN không tự chứng minh thiết kế chậm; DBMS có bộ tối ưu, chỉ mục và thống kê. Ngược lại, một bảng rất rộng với nhiều subtype cũng có thể gây khó quản lý và tăng chi phí lưu trữ. Cần đo kế hoạch truy vấn, dữ liệu đại diện và tải đọc/ghi trước khi quyết định đánh đổi.

## 13. Hai kiểu “kế thừa” thường gây nhầm lẫn

### 13.1. Supertype–subtype không phải quan hệ cha–con do FK 1:N

| Ví dụ | Bản chất | Biểu diễn quan hệ |
|---|---|---|
| `Employee → Manager` | Manager **là một loại** Employee, cùng định danh | Supertype–subtype; thường PK con = FK cha nếu TPT |
| `Customer → Orders` | Customer **có nhiều** Orders, mỗi Order là thực thể khác | Quan hệ 1:N; `orders.customer_id` là FK, `order_id` là PK riêng |
| `Department → Employees` | Một phòng ban **có** nhân viên; nhân viên không phải kiểu con của phòng ban | Quan hệ 1:N hoặc cơ chế phân công khác |
| `Product → ProductImages` | Ảnh là thành phần/thực thể phụ thuộc sản phẩm, không phải loại sản phẩm | Quan hệ sở hữu/thành phần, thường 1:N |

Không nên ánh xạ mọi quan hệ có chữ “cha–con” thành bảng TPT. Cần hỏi “**Con có phải chính là một dạng của cha không?**” để xác định *is-a*.

### 13.2. EER subtype khác tính năng kế thừa bảng của một DBMS

PostgreSQL có `INHERITS` và cơ chế phân vùng bảng; nhưng cú pháp kế thừa vật lý/DDL của DBMS **không tự đồng nghĩa** với quy tắc supertype–subtype EER. Đặc biệt, các hành vi kế thừa constraint, FK, PK hoặc `UNIQUE` có giới hạn và khác nhau giữa các tính năng. Không nên dùng `INHERITS` chỉ vì mô hình khái niệm có hình tam giác kế thừa mà chưa xác minh những bất biến được DBMS thực thi.

Tương tự, “inheritance” của ORM là cơ chế ánh xạ **đối tượng trong mã chương trình** tới bảng. Mô hình EER là đặc tả **ngữ nghĩa dữ liệu**; một ORM có thể giúp triển khai một chiến lược nhưng không thay thế việc kiểm tra constraint thực tế trong cơ sở dữ liệu.

## 14. Quy trình chọn ánh xạ và kiểm tra thiết kế

Để ra quyết định cho một phân cấp:

1. **Xác định ngữ nghĩa:** viết câu “X là một loại Y” và kiểm tra thật sự dùng **cùng danh tính** hay không.
2. **Xác định ràng buộc EER:** total/partial, disjoint/overlap, các kiểu có được thay đổi hay tồn tại cùng lúc không.
3. **Xác định khóa toàn cục:** dữ liệu và bảng khác có cần tham chiếu một kiểu cha chung không.
4. **Liệt kê thuộc tính:** trường nào chung, trường nào chỉ áp dụng cho từng loại, trường nào bắt buộc.
5. **Chọn chiến lược sơ bộ:** TPH cho phân cấp đơn giản loại trừ; TPT khi cần subtype chuyên biệt, bảng cha chung hoặc overlapping; TPC khi các kiểu cụ thể khá độc lập và không cần nhiều quan hệ tới kiểu cha.
6. **Viết bất biến cần thực thi:** PK/FK/UNIQUE/CHECK/NOT NULL; kiểm tra các bất biến **không được các constraint tự bảo đảm**, nhất là total participation trong TPT và ID toàn cục trong TPC.
7. **Thử dữ liệu biên:** tạo hàng cha không có con, hàng con sai loại, hai subtype cùng ID, thiếu trường bắt buộc, đổi loại, xóa cha hoặc đổi khóa.
8. **Đánh giá thực tế:** truy vấn đa hình, chỉ mục, migrations, quyền truy cập, lịch sử, đồng thời và khả năng thêm subtype.

### 14.1. Cây quyết định gợi ý

```mermaid
flowchart TD
    A["Có thực sự là quan hệ is-a, cùng định danh?"] -->|Không| Z["Mô hình quan hệ FK / thành phần theo nghiệp vụ"]
    A -->|Có| B{"Các subtype có thể chồng lấn?"}
    B -->|Có| C["Cân nhắc bảng cha + bảng vai trò/con (TPT)"]
    B -->|Không| D{"Có cần FK chung tới kiểu cha?"}
    D -->|Có| E{"Nhiều cột riêng và constraint phức tạp?"}
    E -->|Có| F["Cân nhắc TPT"]
    E -->|Ít| G["Cân nhắc TPH"]
    D -->|Không| H{"Mỗi kiểu đủ độc lập, phân cấp total?"}
    H -->|Có| I["Có thể cân nhắc TPC hoặc TPH"]
    H -->|Không| J["Ưu tiên biểu diễn được cha độc lập: TPH/TPT"]
```

Đây là **công cụ gợi ý**, không phải thuật toán quyết định tuyệt đối. Một lựa chọn chỉ hợp lệ khi bảo toàn các bất biến của nghiệp vụ và được kiểm tra trên các tình huống dữ liệu thật.

## 15. Bài tập vận dụng

**Tình huống:** Nền tảng học tập quản lý `LearningResource` có `resource_id`, `title`. Hiện có hai loại: `VideoResource` có `duration_seconds` bắt buộc và `DocumentResource` có `page_count` bắt buộc. Mọi tài nguyên phải thuộc **đúng một** loại. Bảng `enrollments`/`learning_events` cần tham chiếu tới **bất kỳ tài nguyên nào**; hệ thống sẽ bổ sung thêm loại `InteractiveResource` trong tương lai.

**Yêu cầu:**

1. Xác định kiểu cha, kiểu con và phân loại **total/partial**, **disjoint/overlapping**.
2. Thiết kế một bảng theo **TPH**, nêu các cột và một `CHECK` bảo đảm mỗi loại có trường bắt buộc tương ứng.
3. Thiết kế theo **TPT**, nêu PK/FK cần có. Với các FK từ con tới cha thông thường, điều gì **chưa được bảo đảm**?
4. Giải thích vì sao **TPC thuần** gây khó cho `learning_events(resource_id)` khi cần FK tới mọi loại tài nguyên.
5. Nếu thêm `InteractiveResource`, cách nào đòi thay đổi cấu trúc bảng chung, cách nào thường thêm bảng mới?
6. Giả sử một tác giả tài nguyên có thể đồng thời là **Người kiểm duyệt** và **Người hướng dẫn**. Đây có phải cùng loại ràng buộc disjoint như Video/Document không?

<details>
<summary>Gợi ý đối chiếu</summary>

1. `LearningResource` là cha; `VideoResource` và `DocumentResource` là con. Vì mỗi tài nguyên phải có **đúng một** loại: **total + disjoint**.
2. TPH có `resource_id PK`, `title NOT NULL`, `resource_kind NOT NULL`, `duration_seconds`, `page_count`. Ràng buộc kiểm tra dạng:

   ```sql
   CHECK (
       (resource_kind = 'VIDEO'
        AND duration_seconds IS NOT NULL
        AND duration_seconds > 0
        AND page_count IS NULL)
       OR
       (resource_kind = 'DOCUMENT'
        AND page_count IS NOT NULL
        AND page_count > 0
        AND duration_seconds IS NULL)
   )
   ```

   Cần thêm `CHECK` giới hạn `resource_kind` và `NOT NULL` cho cột này. Đây là **đoạn constraint minh họa**, không phải câu SQL độc lập.
3. TPT có `learning_resources(resource_id PK, title, resource_kind)`, `video_resources(resource_id PK/FK, duration_seconds NOT NULL)` và `document_resources(resource_id PK/FK, page_count NOT NULL)`. FK con→cha bảo đảm có cha; chưa tự bảo đảm **mỗi cha có đúng một con**. Có thể thêm discriminator và FK ghép để bảo đảm không sai loại, cùng một cơ chế bảo đảm total.
4. TPC chỉ có bảng video/document; FK SQL thông thường không thể trỏ tới “video **hoặc** document” như một đích duy nhất. Có thể dùng định danh chung và bảng đăng ký riêng, nhưng đó là một biến thể kết hợp thêm cấu trúc.
5. TPH thường thêm cột riêng và sửa `CHECK` ở bảng chung; TPT thường thêm bảng `interactive_resources` cùng thay đổi quy tắc; TPC thêm bảng cụ thể và cập nhật các truy vấn hợp nhất.
6. **Không.** Vai trò người kiểm duyệt và người hướng dẫn có thể **chồng lấn**; có thể lưu một người ở nhiều bảng vai trò cùng ID theo TPT nếu phù hợp. Không nên ép hai vai trò này vào discriminator loại trừ khi nghiệp vụ cho phép cả hai.

</details>

## 16. Tổng kết

- **Kiểu cha–con (supertype–subtype)** là quan hệ **is-a**: một thực thể kiểu con cũng chính là một thực thể kiểu cha, mang **cùng định danh**.
- **TPH** gộp tất cả vào **một bảng** với discriminator và constraint có điều kiện; đơn giản cho truy vấn chung, phù hợp nhiều phân cấp total-disjoint.
- **TPT** dùng **bảng cha + bảng con** có PK của con đồng thời là FK về cha; tách thuộc tính rõ ràng, hỗ trợ tham chiếu chung và thường thuận lợi hơn cho overlapping.
- **TPC** dùng **bảng cho từng kiểu cụ thể** với cả thuộc tính chung; tiện truy vấn riêng loại nhưng khó bảo đảm định danh/FK toàn cục và phải kết hợp khi đọc mọi loại.
- **Total/partial** và **disjoint/overlapping** là các quy tắc nghiệp vụ độc lập; chọn bảng không tự động thực thi mọi quy tắc. Cần kiểm tra PK, FK, UNIQUE, CHECK, NULLability và cả trường hợp đòi cơ chế bổ sung.
- Khi quyết định, hãy ưu tiên **đúng ngữ nghĩa và ràng buộc dữ liệu**, sau đó đo chi phí JOIN/UNION, chỉ mục, thay đổi schema và vận hành.

Một lược đồ quan hệ tốt không chỉ lưu được dữ liệu hợp lệ hôm nay mà còn duy trì **danh tính và ý nghĩa của thực thể** khi có thêm subtype, đổi loại hoặc phát sinh mối quan hệ tham chiếu mới.
