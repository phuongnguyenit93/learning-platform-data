# Kiểm tra số lượng quan hệ một-một, một-nhiều và nhiều-nhiều

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **bội số quan hệ (relationship cardinality)** và phân biệt quan hệ **một-một (1:1)**, **một-nhiều (1:N)**, **nhiều-nhiều (N:M)** với số hàng vật lý sinh ra sau `JOIN`.
2. Đọc đúng ràng buộc **tối thiểu–tối đa** như `0..1`, `1..1`, `0..N`, `1..N`; xác định bên nào là đối tượng cha, bên nào là con và một quan hệ có bắt buộc không.
3. Phát hiện **khóa ngoại mồ côi**, **khóa liên kết NULL**, **nhiều bản con vượt giới hạn**, **thiếu quan hệ bắt buộc**, **cặp liên kết trùng** và **join fan-out**.
4. Thiết kế bộ chỉ số có mẫu số rõ ràng theo **hàng con, đối tượng cha và cặp quan hệ logic**, không dùng `COUNT(*)` sai grain.
5. Thực hành với **PostgreSQL**: `LEFT JOIN`, `GROUP BY`, `COUNT(child_id)`, `NOT EXISTS`, kiểm tra bridge table, ràng buộc FK/UNIQUE và đối soát theo từng nhóm.
6. Xây bộ đánh giá bằng **Java 17** dùng định danh có kiểu, phân loại đúng từng lỗi, xử lý dữ liệu thiếu và ghi kết quả có thể truy vết.
7. Đặt SLO, triển khai giám sát pipeline, phân biệt quan hệ hợp lệ theo thời gian và kiểm soát đồng thời sáu chiều chất lượng trong **DATA_QUALITY**.

## 1. Vì sao “hai bảng join được” chưa có nghĩa liên kết đúng?

Trong module **DATA_QUALITY**, kiểm tra chất lượng phải xét **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không dừng ở định dạng. Ở chương **Toàn vẹn liên kết**, câu hỏi không chỉ là “khóa ngoại có tồn tại không?” mà còn là:

> **Đối với một đối tượng và tại một thời điểm xác định, số lượng quan hệ được phép là bao nhiêu?**

Ví dụ một hệ thống bán hàng có:

- Một khách hàng được phép có **nhiều đơn hàng**.
- Mỗi đơn hàng bắt buộc thuộc về **đúng một khách hàng**.
- Một khách hàng bắt buộc có **đúng một hồ sơ định danh đã xác minh**.
- Một khách hàng có thể gắn **nhiều nhãn phân loại**, và một nhãn có thể gắn với **nhiều khách hàng**.

Nếu cơ sở dữ liệu chỉ bảo đảm `orders.customer_id` là `INTEGER`, chưa đủ chứng minh khách hàng tồn tại. Nếu chỉ bảo đảm `profiles.profile_id` là duy nhất, chưa đủ chứng minh một khách hàng không có **hai profile**. Nếu chỉ có hai khóa ngoại ở bảng nối, chưa đủ ngăn **hai hàng cùng một cặp (customer, tag)**.

### 1.1. Ba mức kiểm soát liên kết

| Cấp | Câu hỏi | Lỗi điển hình |
|---|---|---|
| **Tham chiếu (existence)** | Khóa con có chỉ tới đối tượng thực sự tồn tại không? | `orders.customer_id = 'C99'` nhưng không có C99 |
| **Số lượng/bội số (cardinality)** | Mỗi bên có số liên kết trong giới hạn được phê duyệt không? | C02 có 2 profile trong quan hệ 1:1 |
| **Ngữ nghĩa/thời gian (semantic and temporal)** | Liên kết đúng loại đối tượng, cùng tenant và có hiệu lực tại thời điểm xét không? | Order của tenant T1 trỏ customer T2; mapping hết hiệu lực |

Một ràng buộc FOREIGN KEY thông thường giải quyết tốt **một phần cấp tham chiếu**; nó không tự xác minh toàn bộ số lượng tối thiểu, tính chính xác nghiệp vụ, điều kiện cùng tenant hoặc hiệu lực lịch sử.

## 2. Các khái niệm cần cố định trước khi kiểm tra

### 2.1. Grain là đơn vị của một hàng

**Grain** mô tả một hàng là gì:

| Bảng | Grain minh họa | Khóa logic |
|---|---|---|
| `customers` | Một hàng cho một khách hàng hiện hành | `customer_id` |
| `customer_profiles` | Một hàng cho một phiên bản/hồ sơ hiện hành | `profile_id`; giới hạn theo `customer_id` |
| `orders` | Một hàng cho một đơn hàng logic | `order_id` |
| `tags` | Một hàng cho một nhãn chuẩn | `tag_id` |
| `customer_tag_links` | Một hàng cho một **cặp liên kết logic** khách–nhãn | `(customer_id, tag_id)` |
| `order_events` | Một hàng cho một sự kiện của đơn | `event_id` |
| `customer_profiles_scd2` | Một hàng cho một phiên bản theo thời gian | `(customer_id, valid_from)` hoặc surrogate và kiểm tra overlap |

Nếu `orders` là bảng nhật ký sự kiện chứ không phải bảng current, một order ID xuất hiện nhiều lần có thể hợp lệ. **Không sử dụng cùng truy vấn uniqueness/cardinality cho mọi grain.**

### 2.2. Cardinality tối thiểu và tối đa

| Ký hiệu | Diễn giải | Ví dụ |
|---|---|---|
| `0..1` | Không có hoặc một | Khách có thể chưa có profile tùy chọn |
| `1..1` | Đúng một | Mỗi đơn POSTED phải có một customer hợp lệ |
| `0..N` | Không có hoặc nhiều | Khách có thể chưa mua đơn nào |
| `1..N` | Ít nhất một, không giới hạn trên | Mỗi bộ chứng từ đã chốt phải có ít nhất một dòng |
| `2..5` | Từ hai đến năm | Một quy trình phê duyệt yêu cầu 2–5 người duyệt |

**1:1, 1:N, N:M chỉ mô tả mô hình tổng quát.** Để kiểm thử tự động, phải quy định tối thiểu/tối đa **ở cả hai đầu** và điều kiện áp dụng.

Ví dụ “khách hàng–profile là 1:1” chưa cho biết **khách mới chưa onboarding có được thiếu profile hay không**. Quy tắc `0..1` cho khách khác `1..1` dù cùng giới hạn tối đa một profile.

### 2.3. Namespace, trạng thái và thời điểm

Một số ràng buộc quan trọng:

- `customer_id = '42'` ở tenant T1 không nhất thiết là cùng khách `42` ở T2. Khóa liên kết có thể là **`(tenant_id, customer_id)`**.
- Profile đã vô hiệu hóa có còn được tính không? Nếu đo hiện hành, chỉ xét bản **ACTIVE** có hiệu lực.
- Một order gắn với khách đã bị hợp nhất có cần chuyển sang canonical ID không? Phải có **quy tắc mapping đã duyệt**, không tự ghép.
- Sự kiện đến trước khi danh mục khách đồng bộ có được **tạm chờ** không? Cần có cutoff/SLA và trạng thái `PENDING`.

Một bản ghi hợp lệ ở ảnh chụp hôm nay có thể **không hợp lệ ở thời điểm lịch sử**, hoặc ngược lại. Do vậy luôn lưu snapshot và nguyên tắc chọn quan hệ tại thời điểm đánh giá.

## 3. Một-một (1:1): đúng một hay không quá một?

Giả sử hợp đồng nói mỗi khách hàng **đã hoàn tất xác minh** phải có đúng một hồ sơ hiện hành.

~~~mermaid
flowchart LR
    C["Customers\ncustomer_id"] -->|"1 : 1 (bắt buộc)"| P["Profiles\nprofile_id, customer_id"]
~~~

Có hai dạng khác nhau:

1. **Không quá một (`0..1`)**: mỗi khách hàng có 0 hoặc 1 profile.
2. **Đúng một (`1..1`)**: mỗi khách hàng phải có chính xác 1 profile.

Đối với khách C02 có **hai hồ sơ**, cả hai dạng đều **FAIL_MAX**. Với C03 chưa có profile: `0..1` có thể **PASS**, nhưng `1..1` là **FAIL_MIN**.

### 3.1. Những gì PRIMARY KEY và UNIQUE thật sự đảm bảo

Giả sử bảng:

~~~text
customer_profiles(
    profile_id   PRIMARY KEY,
    customer_id,
    ...
)
~~~

`PRIMARY KEY(profile_id)` chỉ nói **mỗi hàng profile có một mã kỹ thuật khác nhau**. Nó không ngăn hai profile cùng `customer_id`. Nếu nghiệp vụ yêu cầu tối đa một profile hiện hành, cần unique constraint hoặc unique index đúng **scope hiện hành** và quy tắc dữ liệu tương ứng.

Ngay cả `UNIQUE(customer_id)` cũng không tự bảo đảm **mọi khách hàng đều có profile**: một customer hoàn toàn không có hàng con vẫn hợp lệ dưới ràng buộc unique. Kiểm tra `1..1` cần **đối soát từ phía cha**.

### 3.2. Không gọi thiếu profile là lỗi quan hệ nếu không bắt buộc

Với `0..1`, customer không có profile là trường hợp **được phép**; không nên coi là sự cố. Với `1..1`, customer không có profile sau cutoff đã chốt là một **vi phạm tính đầy đủ quan hệ**.

Nếu trạng thái onboarding chưa hoàn tất, có thể đặt quy tắc áp dụng riêng:

~~~text
IF customer.onboarding_status = VERIFIED
THEN active_profile_count MUST equal 1
ELSE rule result = NOT_APPLICABLE
~~~

Điều kiện trên chỉ là ví dụ; phải dựa vào hợp đồng sản phẩm thực tế, không tự suy tất cả khách chưa VERIFIED đều được bỏ qua.

## 4. Một-nhiều (1:N): nhiều ở một đầu, đúng một ở đầu kia

Mô hình customer–order:

~~~mermaid
flowchart LR
    C["Customers"] -->|"1 : N"| O["Orders"]
~~~

Đây thực chất gồm **hai phép kiểm tra tách biệt**:

- **Nhìn từ customer:** một customer có thể có **0, 1 hoặc nhiều order** (`0..N`) nếu nghiệp vụ cho phép.
- **Nhìn từ order:** mỗi order bắt buộc có **một customer đang có hiệu lực** (`1..1`) theo hợp đồng minh họa.

Nếu một order có `customer_id = NULL`, nó **thiếu tham chiếu**. Nếu `customer_id = C99` nhưng C99 không tồn tại, nó **mồ côi** (*orphan*). Nếu một customer không có order, đó **không phải lỗi** khi phía customer là `0..N`.

### 4.1. Đếm sai với LEFT JOIN

Đây là câu SQL **dễ sai**:

~~~sql
SELECT c.customer_id, COUNT(*) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
~~~

Với customer **không có đơn**, `LEFT JOIN` vẫn sinh **một hàng** với các cột `orders` là NULL. `COUNT(*)` vì thế trả **1**, không phải 0.

Đúng hơn khi `order_id` là khóa không NULL:

~~~sql
SELECT c.customer_id, COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
~~~

Đây là nguyên tắc nền tảng khi đo `0..N`, `1..N` và `1..1` từ **bên cha**.

### 4.2. Nhiều đơn không đồng nghĩa khách hàng trùng

C01 có hai order O01 và O02 là hợp lệ trong quan hệ `1:N`. Đây không phải lỗi uniqueness của bảng orders, vì `order_id` của hai đơn khác nhau. Chỉ khi bảng `orders_current` có **hai hàng cùng order ID logic** mới có thể là duplicate ở grain đơn hàng.

## 5. Nhiều-nhiều (N:M): bảng nối và tính duy nhất của cặp

Một khách có thể có nhiều tag; một tag có thể gắn với nhiều khách.

~~~mermaid
flowchart LR
    C["Customers"] --> L["CustomerTagLinks"]
    L --> T["Tags"]
~~~

Trong mô hình quan hệ, N:M thường được biểu diễn bằng **bảng nối (bridge/junction table)** có hai khóa ngoại:

~~~text
customer_tag_links(
    link_id,
    customer_id,
    tag_id
)
~~~

Một bảng nối đúng hợp đồng cần kiểm tra ít nhất:

1. `customer_id` của mỗi link có tham chiếu tới customer hợp lệ không?
2. `tag_id` có tham chiếu tới tag hợp lệ không?
3. Một cặp `(customer_id,tag_id)` có bị lưu **hai lần** khi grain cho phép một cặp hay không?
4. Có quy tắc bắt buộc **ít nhất một tag cho từng customer** hay **ít nhất một customer cho từng tag** không?
5. Nếu link có `valid_from/valid_to`, có cho phép một cặp tái xuất hiện ở các khoảng hiệu lực **không chồng nhau** không?

**Hai khóa ngoại hợp lệ không đủ để bảo đảm cặp liên kết duy nhất.** Một bảng có 2 link cùng `(C02,T1)` vẫn có thể qua cả hai FOREIGN KEY.

### 5.1. Bội số khi JOIN N:M

Ví dụ customer C01 có hai tag T1, T2 và ba order O01, O02, O08. Nếu join đồng thời:

~~~sql
SELECT *
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN customer_tag_links AS l
  ON l.customer_id = c.customer_id
WHERE c.customer_id = 'C01';
~~~

Ta có thể thu **3 × 2 = 6 hàng**. Đây là **join fan-out**, không phải sáu order hay sáu quan hệ customer–tag.

Nếu `SUM(o.amount_vnd)` sau join, mỗi order của C01 bị cộng **hai lần**. Muốn đo tổng tiền theo khách, phải tổng hợp orders ở grain order/customer trước khi join tags, hoặc dùng `EXISTS` khi chỉ cần lọc khách có tag.

## 6. Bộ dữ liệu ví dụ xuyên suốt

Các ví dụ sau sử dụng **bốn khách hàng, bốn profile, bảy order, ba tag và bảy link**. Đây là dữ liệu minh họa của một snapshot đã chốt, chỉ dùng ID giả.

### 6.1. Danh mục khách hàng

| customer_id | Ghi chú |
|---|---|
| C01 | Có một profile, hai order |
| C02 | Có hai profile — vi phạm tối đa một |
| C03 | Chưa có profile |
| C04 | Có một profile |

### 6.2. Quan hệ 1:1: Profiles

| profile_id | customer_id |
|---|---|
| P01 | C01 |
| P02 | C02 |
| P03 | C02 |
| P04 | C04 |

Đếm theo **bốn customer**:

| customer_id | Profile đang có | Theo `1..1` | Theo `0..1` |
|---|---:|---|---|
| C01 | 1 | PASS | PASS |
| C02 | 2 | FAIL_MAX | FAIL_MAX |
| C03 | 0 | FAIL_MIN | PASS |
| C04 | 1 | PASS | PASS |

Kết quả:

- Có **2/4 customer** đáp ứng **đúng một profile** = **50%**.
- Có **3/4 customer** đáp ứng **không quá một profile** = **75%**.
- Có **1 customer thiếu** profile theo hợp đồng bắt buộc: C03.
- Có **1 customer vượt tối đa**: C02, **1 hàng profile dư**.
- Cả bốn hàng profile đều tham chiếu tới customer có thật. **100% FK tồn tại** nhưng **quan hệ 1:1 vẫn lỗi**.

### 6.3. Quan hệ 1:N: Orders

| order_id | customer_id | Trạng thái tham chiếu |
|---|---|---|
| O01 | C01 | VALID |
| O02 | C01 | VALID |
| O03 | C02 | VALID |
| O04 | C99 | ORPHAN — C99 không tồn tại |
| O05 | NULL | MISSING_FK |
| O06 | C03 | VALID |
| O07 | C04 | VALID |

Phép đo:

- **7 order** trong phạm vi.
- **5 order** có khách hàng tồn tại.
- **1 order có FK khác NULL nhưng mồ côi** (O04).
- **1 order thiếu FK** (O05).
- Nếu quan hệ bắt buộc, tỷ lệ order có tham chiếu hợp lệ = **5/7 ≈ 71,43%**.
- Trong **6 order có FK khác NULL**, tỷ lệ FK trỏ tới customer tồn tại = **5/6 ≈ 83,33%**.
- Theo phía customer, số order hợp lệ của C01, C02, C03, C04 lần lượt là **2, 1, 1, 1**.

Đây là **hai tỷ lệ khác nhau**: một số đo gồm lỗi NULL và orphan trong toàn bộ order, một số đo chỉ các FK đã được cung cấp. Không được chỉ công bố 83,33% rồi che order O05 không có khách.

### 6.4. Quan hệ N:M: Customer–Tag

Tags: `T1`, `T2`, `T3`.

| link_id | customer_id | tag_id | Kết quả |
|---|---|---|---|
| L01 | C01 | T1 | VALID_PAIR |
| L02 | C01 | T2 | VALID_PAIR |
| L03 | C02 | T1 | VALID_PAIR |
| L04 | C02 | T1 | DUPLICATE_PAIR |
| L05 | C99 | T2 | ORPHAN_CUSTOMER |
| L06 | C03 | T99 | ORPHAN_TAG |
| L07 | C04 | T3 | VALID_PAIR |

Trong bảy hàng link:

- **4 cặp logic hợp lệ, phân biệt**: (C01,T1), (C01,T2), (C02,T1), (C04,T3).
- **1 hàng cặp trùng dư**: L04.
- **2 link mồ côi**: L05 thiếu customer, L06 thiếu tag.
- Tỷ lệ link được chấp nhận duy nhất và đủ tham chiếu = **4/7 ≈ 57,14%**.
- Trong **5 link có hai đầu tồn tại**, cặp duy nhất được chấp nhận là 4/5 = **80%**.

Không được cộng **4 cặp duy nhất** với **5 FK có đủ hai đầu** để suy ra số link được chấp nhận: chúng đo ở cấp khác nhau. Một link có thể đạt cả hai FK nhưng vẫn là **cặp duplicate**.

## 7. Thực hành PostgreSQL: tạo bảng và dữ liệu

Các câu lệnh sau chạy trong PostgreSQL với **bảng tạm**. Chúng cố ý **chưa có FK/UNIQUE nghiệp vụ ở bảng con/bridge**, để người học nhìn thấy dữ liệu lỗi cần kiểm soát. Chỉ giữ PRIMARY KEY kỹ thuật cho từng hàng.

~~~sql
CREATE TEMP TABLE dq_customers (
    customer_id TEXT PRIMARY KEY
);

CREATE TEMP TABLE dq_customer_profiles (
    profile_id TEXT PRIMARY KEY,
    customer_id TEXT
);

CREATE TEMP TABLE dq_orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT
);

CREATE TEMP TABLE dq_tags (
    tag_id TEXT PRIMARY KEY
);

CREATE TEMP TABLE dq_customer_tag_links (
    link_id TEXT PRIMARY KEY,
    customer_id TEXT,
    tag_id TEXT
);

INSERT INTO dq_customers VALUES
    ('C01'), ('C02'), ('C03'), ('C04');

INSERT INTO dq_customer_profiles VALUES
    ('P01','C01'),
    ('P02','C02'),
    ('P03','C02'),
    ('P04','C04');

INSERT INTO dq_orders VALUES
    ('O01','C01'),
    ('O02','C01'),
    ('O03','C02'),
    ('O04','C99'),
    ('O05',NULL),
    ('O06','C03'),
    ('O07','C04');

INSERT INTO dq_tags VALUES
    ('T1'), ('T2'), ('T3');

INSERT INTO dq_customer_tag_links VALUES
    ('L01','C01','T1'),
    ('L02','C01','T2'),
    ('L03','C02','T1'),
    ('L04','C02','T1'),
    ('L05','C99','T2'),
    ('L06','C03','T99'),
    ('L07','C04','T3');
~~~

**Phạm vi:** toàn bộ dữ liệu trên là một snapshot minh họa. Hệ thống thật phải cố định `snapshot_id`, `as_of`, tenant/source, trạng thái `ACTIVE`, thời điểm hiệu lực và phiên bản quy tắc.

### 7.1. Tiền kiểm: PK của bảng cha và khóa tham chiếu

Trong ví dụ, bảng `dq_customers` và `dq_tags` có PRIMARY KEY nên một ID danh mục không thể bị trùng. Trong staging thực tế, nếu danh mục cha đã có hai hàng cùng ID, join có thể nhân hàng con. **Phải kiểm tra grain và uniqueness bảng cha trước khi kết luận về cardinality bảng con.**

Phân biệt các lỗi:

- `customer_id IS NULL` ở order: thiếu FK, thuộc chiều **completeness**.
- `customer_id='C99'`: đã có FK nhưng không tìm thấy cha, thuộc **referential integrity**.
- Khách C02 có hai profile: vượt **max cardinality**.
- Hai link `(C02,T1)`: lỗi **uniqueness của cặp** trong bridge.
- Một FK khác NULL trỏ đúng khách nhưng **sai tenant** có thể vẫn bị xem là hợp lệ nếu join thiếu tenant. Nên dùng **khóa ghép có đầy đủ namespace**.

## 8. PostgreSQL: kiểm tra quan hệ một-một (1:1)

### 8.1. Đếm profile từ mỗi customer

~~~sql
WITH profile_per_customer AS (
    SELECT
        c.customer_id,
        COUNT(p.profile_id) AS profile_count
    FROM dq_customers AS c
    LEFT JOIN dq_customer_profiles AS p
      ON p.customer_id = c.customer_id
    GROUP BY c.customer_id
)
SELECT
    customer_id,
    profile_count,
    CASE
      WHEN profile_count = 0 THEN 'FAIL_MIN_MANDATORY'
      WHEN profile_count = 1 THEN 'PASS'
      ELSE 'FAIL_MAX'
    END AS mandatory_one_to_one,
    CASE
      WHEN profile_count <= 1 THEN 'PASS'
      ELSE 'FAIL_MAX'
    END AS optional_one_to_one
FROM profile_per_customer
ORDER BY customer_id;
~~~

**Vì sao `COUNT(p.profile_id)` mà không phải `COUNT(*)`?** C03 không có profile, `LEFT JOIN` vẫn sinh một hàng bên trái; `COUNT(*)` sẽ ra 1 và đánh dấu PASS sai. `profile_id` có PRIMARY KEY, không NULL nên `COUNT(p.profile_id)` phản ánh đúng số hàng con khớp.

### 8.2. Metric theo khách hàng và số profile dư

Dùng lại CTE `profile_per_customer` ở mục 8.1:

~~~sql
SELECT
    COUNT(*) AS customers_evaluated,
    COUNT(*) FILTER (WHERE profile_count = 0)
        AS customers_without_profile,
    COUNT(*) FILTER (WHERE profile_count = 1)
        AS customers_with_exactly_one,
    COUNT(*) FILTER (WHERE profile_count > 1)
        AS customers_with_too_many,
    COALESCE(SUM(GREATEST(profile_count - 1, 0)), 0)
        AS excess_profile_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE profile_count = 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS mandatory_one_to_one_pass_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE profile_count <= 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS optional_one_to_one_pass_pct
FROM profile_per_customer;
~~~

Kết quả: **4 customer**, thiếu profile **1**, có đúng một **2**, vượt giới hạn **1**, profile dư **1**, tỷ lệ mandatory **50%**, optional **75%**.

**Đếm theo customer**, không đếm theo profile ID. Nếu có 1 customer với 100 profile, tổng số profile dư là 99 nhưng chỉ **một customer** vi phạm max; hai chỉ số phục vụ các mục đích khác nhau.

### 8.3. Tìm profile mồ côi theo hướng ngược

Ngay cả khi mọi customer có profile, có thể còn những profile không gắn customer nào trong danh mục.

~~~sql
SELECT
    p.profile_id,
    p.customer_id,
    CASE
      WHEN p.customer_id IS NULL THEN 'MISSING_CUSTOMER_FK'
      WHEN c.customer_id IS NULL THEN 'ORPHAN_PROFILE'
      ELSE 'VALID_REFERENCE'
    END AS reference_result
FROM dq_customer_profiles AS p
LEFT JOIN dq_customers AS c
  ON c.customer_id = p.customer_id
ORDER BY p.profile_id;
~~~

Dữ liệu ví dụ: **cả bốn profile có FK hợp lệ**. Điều này **không chứng minh quan hệ 1:1 đạt**: C02 vẫn có 2 profile và C03 vẫn thiếu profile bắt buộc.

## 9. PostgreSQL: kiểm tra quan hệ một-nhiều (1:N)

### 9.1. Kiểm tra mọi order có khách hợp lệ hay không

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    CASE
      WHEN o.customer_id IS NULL
        OR BTRIM(o.customer_id) = ''
        THEN 'MISSING_FK'
      WHEN c.customer_id IS NULL
        THEN 'ORPHAN_FK'
      ELSE 'VALID_FK'
    END AS reference_result
FROM dq_orders AS o
LEFT JOIN dq_customers AS c
  ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

Kết quả: O01, O02, O03, O06, O07 **VALID_FK**; O04 **ORPHAN_FK**; O05 **MISSING_FK**.

Nếu một FK được phép NULL (quan hệ tùy chọn), `MISSING_FK` có thể là **PASS_OPTIONAL_UNLINKED** thay vì vi phạm. Lỗi cần được phân loại **sau khi biết chính sách tối thiểu**.

### 9.2. Tỷ lệ hợp lệ theo hàng con

~~~sql
WITH evaluated AS (
    SELECT
        o.order_id,
        o.customer_id,
        CASE
          WHEN o.customer_id IS NULL
            OR BTRIM(o.customer_id) = ''
            THEN 'MISSING_FK'
          WHEN c.customer_id IS NULL
            THEN 'ORPHAN_FK'
          ELSE 'VALID_FK'
        END AS result_code
    FROM dq_orders AS o
    LEFT JOIN dq_customers AS c
      ON c.customer_id = o.customer_id
)
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE result_code = 'VALID_FK')
        AS valid_orders,
    COUNT(*) FILTER (WHERE result_code = 'MISSING_FK')
        AS missing_fk_orders,
    COUNT(*) FILTER (WHERE result_code = 'ORPHAN_FK')
        AS orphan_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE result_code = 'VALID_FK')
        / NULLIF(COUNT(*), 0), 2
    ) AS mandatory_reference_pass_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE result_code = 'VALID_FK')
        / NULLIF(COUNT(*) FILTER (
            WHERE result_code IN ('VALID_FK', 'ORPHAN_FK')
        ), 0), 2
    ) AS reference_exists_among_provided_pct
FROM evaluated;
~~~

Kết quả: `total_orders=7`, `valid_orders=5`, `missing_fk_orders=1`, `orphan_orders=1`, **mandatory pass = 71,43%**, **exists among provided = 83,33%**.

Không thay mẫu số bằng chỉ những order join được, vì nếu vậy **mọi order mồ côi đều bị loại khỏi phép đo**.

### 9.3. Đếm số order hợp lệ trên mỗi customer

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS valid_orders
FROM dq_customers AS c
LEFT JOIN dq_orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Dự kiến: C01 → 2; C02, C03, C04 → 1. Nếu quy tắc phía cha là `0..N` thì tất cả đều hợp lệ kể cả khách không có order. Nếu quy tắc `1..N` thì cần kiểm tra:

~~~sql
WITH order_per_customer AS (
    SELECT c.customer_id, COUNT(o.order_id) AS n_orders
    FROM dq_customers AS c
    LEFT JOIN dq_orders AS o
      ON o.customer_id = c.customer_id
    GROUP BY c.customer_id
)
SELECT customer_id, n_orders
FROM order_per_customer
WHERE n_orders < 1;
~~~

Bộ dữ liệu ví dụ không có customer nào thiếu đơn. Nhưng điều đó **không làm O04/O05 hợp lệ**: hướng cha→con và con→cha là hai phép đo khác nhau.

### 9.4. Vì sao JOIN có thể làm sai số lượng?

Nếu `customers` đã bị trùng business key, một order có thể khớp **hai hàng customer**, làm `COUNT(o.order_id)` sau join tăng. Vì thế bước trước khi đo 1:N là xác minh **uniqueness của khóa cha** và đúng namespace.

Đối với bảng dữ liệu nhiều tenant, phải join theo cả `tenant_id` và `customer_id` nếu khóa cha là composite. So khớp chỉ theo `customer_id` có thể nhận một khách **sai tenant** và tạo PASS giả.

## 10. PostgreSQL: kiểm tra quan hệ nhiều-nhiều (N:M)

### 10.1. Phân loại lỗi hai đầu liên kết

~~~sql
WITH refs AS (
    SELECT
        l.link_id,
        l.customer_id,
        l.tag_id,
        c.customer_id IS NOT NULL AS customer_exists,
        t.tag_id IS NOT NULL AS tag_exists
    FROM dq_customer_tag_links AS l
    LEFT JOIN dq_customers AS c
      ON c.customer_id = l.customer_id
    LEFT JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
)
SELECT
    link_id, customer_id, tag_id,
    customer_exists, tag_exists,
    CASE
      WHEN customer_id IS NULL OR BTRIM(customer_id) = ''
        THEN 'MISSING_CUSTOMER_FK'
      WHEN tag_id IS NULL OR BTRIM(tag_id) = ''
        THEN 'MISSING_TAG_FK'
      WHEN NOT customer_exists THEN 'ORPHAN_CUSTOMER'
      WHEN NOT tag_exists THEN 'ORPHAN_TAG'
      ELSE 'BOTH_REFERENCES_VALID'
    END AS reference_result
FROM refs
ORDER BY link_id;
~~~

L05 → `ORPHAN_CUSTOMER`; L06 → `ORPHAN_TAG`; L01–L04 và L07 có **cả hai đầu tham chiếu hợp lệ**. Trong hệ thống thật một link có thể thiếu cả hai đầu: nếu cần báo **đầy đủ lỗi**, nên lưu cờ riêng cho mỗi đầu bên cạnh `reference_result` ưu tiên.

### 10.2. Đếm cặp duplicate theo grain bridge

~~~sql
SELECT
    l.customer_id,
    l.tag_id,
    COUNT(*) AS copies
FROM dq_customer_tag_links AS l
JOIN dq_customers AS c
  ON c.customer_id = l.customer_id
JOIN dq_tags AS t
  ON t.tag_id = l.tag_id
GROUP BY l.customer_id, l.tag_id
HAVING COUNT(*) > 1
ORDER BY copies DESC, l.customer_id, l.tag_id;
~~~

Kết quả duy nhất: **(C02,T1) xuất hiện 2 lần**.

Truy vấn dùng `JOIN` chỉ để tập trung vào **cặp có hai đầu hợp lệ**. Các link orphan **không được biến mất khỏi phép kiểm tra tổng thể**; chúng phải được báo bằng truy vấn mục 10.1 và metric tổng hợp tiếp theo.

### 10.3. Tổng hợp số link hợp lệ, link lỗi và cặp phân biệt

~~~sql
WITH annotated AS (
    SELECT
        l.link_id, l.customer_id, l.tag_id,
        (c.customer_id IS NOT NULL AND t.tag_id IS NOT NULL)
            AS both_exist,
        (c.customer_id IS NULL) AS orphan_customer,
        (t.tag_id IS NULL) AS orphan_tag
    FROM dq_customer_tag_links AS l
    LEFT JOIN dq_customers AS c
      ON c.customer_id = l.customer_id
    LEFT JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
),
numbered AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id, tag_id
            ORDER BY link_id
        ) AS pair_occurrence
    FROM annotated AS a
)
SELECT
    COUNT(*) AS raw_links,
    COUNT(*) FILTER (WHERE both_exist)
        AS links_with_both_references,
    COUNT(*) FILTER (WHERE orphan_customer)
        AS links_with_orphan_customer,
    COUNT(*) FILTER (WHERE orphan_tag)
        AS links_with_orphan_tag,
    COUNT(*) FILTER (
        WHERE both_exist AND pair_occurrence = 1
    ) AS accepted_unique_pairs,
    COUNT(*) FILTER (
        WHERE both_exist AND pair_occurrence > 1
    ) AS duplicate_extra_links,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE both_exist AND pair_occurrence = 1
        ) / NULLIF(COUNT(*), 0), 2
    ) AS accepted_unique_link_pct
FROM numbered;
~~~

Với dữ liệu mẫu:

~~~text
raw_links                  = 7
links_with_both_references = 5
links_with_orphan_customer = 1
links_with_orphan_tag      = 1
accepted_unique_pairs      = 4
duplicate_extra_links      = 1
accepted_unique_link_pct   = 57.14
~~~

**Điểm kỹ thuật:** `ROW_NUMBER()` chỉ dùng để **đếm số hàng dư** cho mỗi cặp logic, không phải để âm thầm xóa link hoặc quyết định link ID nào đúng. Nếu nội dung link có trạng thái/giá trị khác nhau, cần xét **phiên bản, hiệu lực và nguồn chuẩn**. Ví dụ dùng quan hệ không có version: mỗi cặp chỉ được phép tồn tại một lần trong snapshot.

Nếu muốn đo số **nhóm cặp trùng** thay vì số hàng dư, dùng `GROUP BY customer_id,tag_id HAVING COUNT(*)>1` trên tập hai đầu hợp lệ. Hai metric đó có thể chênh đáng kể: một cặp lặp 100 lần là **1 nhóm lỗi nhưng 99 hàng dư**.

### 10.4. Độ phủ quan hệ theo mỗi đầu

Nếu cần biết mỗi customer có bao nhiêu tag **phân biệt hợp lệ**, bắt đầu từ các cặp đã loại orphan và duplicate rồi mới group theo customer:

~~~sql
WITH valid_pairs AS (
    SELECT DISTINCT
        l.customer_id, l.tag_id
    FROM dq_customer_tag_links AS l
    JOIN dq_customers AS c
      ON c.customer_id = l.customer_id
    JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
)
SELECT
    c.customer_id,
    COUNT(v.tag_id) AS distinct_valid_tags
FROM dq_customers AS c
LEFT JOIN valid_pairs AS v
  ON v.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Dự kiến: C01 → 2; C02 → 1; C03 → 0; C04 → 1. C03 có một link tới tag T99 **không tồn tại**, nên số tag hợp lệ của C03 là **0**.

Nếu yêu cầu mọi customer VERIFIED có ít nhất một tag, C03 vi phạm điều kiện tối thiểu. Nếu chỉ yêu cầu `0..N`, C03 có 0 tag hợp lệ là **được phép**, nhưng link L06 vẫn là **orphan phải xử lý**.

## 11. Thiết kế ràng buộc CSDL để phòng ngừa lỗi

Trong hệ thống vận hành thật, kết hợp **kiểm tra dữ liệu** với ràng buộc/transaction. Hai mục tiêu khác nhau:

- **Phòng ngừa:** không cho dữ liệu mới vi phạm điều kiện cơ bản.
- **Phát hiện và đối soát:** tìm lỗi lịch sử, lỗi dữ liệu đã nạp từ upstream, vi phạm giữa bảng/phiên bản hoặc thiếu quan hệ bắt buộc.

### 11.1. 1:1 bằng khóa ngoại và UNIQUE

Một thiết kế cho quan hệ **không quá một profile/customer**:

~~~sql
CREATE TABLE customers_checked (
    customer_id TEXT PRIMARY KEY
);

CREATE TABLE profiles_checked (
    profile_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL UNIQUE,
    CONSTRAINT fk_profile_customer
      FOREIGN KEY (customer_id)
      REFERENCES customers_checked(customer_id)
);
~~~

Hai constraint `NOT NULL` và `UNIQUE` bảo đảm mỗi profile tham chiếu **một** customer và không có **hai profile cùng customer**; FK bảo đảm customer tồn tại.

Nhưng **không bảo đảm mỗi customer có ít nhất một profile**. Quy tắc `1..1` ở hướng customer→profile vẫn cần workflow giao dịch, kiểm tra deferred/đối soát hoặc thiết kế trạng thái nghiệp vụ phù hợp.

Với một profile **tùy chọn**, chính sách NULL cần xem xét riêng. Ở ví dụ này FK bắt buộc trên bản ghi profile: mỗi profile phải có customer; điều đó **không** buộc mọi customer có profile.

### 11.2. 1:N bằng FK ở bảng “nhiều”

~~~sql
CREATE TABLE orders_checked (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    CONSTRAINT fk_order_customer
      FOREIGN KEY (customer_id)
      REFERENCES customers_checked(customer_id)
);
~~~

Một customer có thể xuất hiện ở **nhiều order**, nên **không** thêm `UNIQUE(customer_id)` vào orders nếu quan hệ 1:N. Thêm UNIQUE sai sẽ biến quan hệ thành 1:1 và từ chối đơn hợp lệ thứ hai.

Ràng buộc FK ở order ngăn orphan tại thời điểm CSDL kiểm tra, nhưng **không** yêu cầu mọi customer phải có ít nhất một order. Muốn đảm bảo `1..N` ở hướng customer→orders, cần quy tắc theo trạng thái và thời điểm (ví dụ bộ chứng từ đã chốt phải có ít nhất một dòng), thường phải kiểm tra **ngoài một FOREIGN KEY đơn lẻ**.

### 11.3. N:M bằng bridge có hai FK và UNIQUE pair

~~~sql
CREATE TABLE tags_checked (
    tag_id TEXT PRIMARY KEY
);

CREATE TABLE customer_tag_links_checked (
    link_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id TEXT NOT NULL
        REFERENCES customers_checked(customer_id),
    tag_id TEXT NOT NULL
        REFERENCES tags_checked(tag_id),
    CONSTRAINT uq_customer_tag
        UNIQUE (customer_id, tag_id)
);
~~~

Thiết kế này ngăn:

- Link thiếu customer/tag.
- Link tham chiếu tới customer/tag không tồn tại.
- Hai link cùng **cặp customer–tag** trong bảng.

Nhưng không tự bắt buộc **mỗi customer có một tag**, không xác minh một link đúng nghiệp vụ, và chưa giải quyết các trường hợp link có nhiều **phiên bản thời gian**.

### 11.4. Khi nào ràng buộc không đủ?

- **Nhiều tenant:** nếu khóa là `(tenant_id,customer_id)`, FK và UNIQUE phải gồm tenant đúng scope.
- **Soft delete:** FK vẫn có thể trỏ đến hàng cha bị vô hiệu; quy tắc “parent ACTIVE” cần kiểm tra thêm.
- **SCD Type 2:** FK trỏ ID có tồn tại không có nghĩa ID có hiệu lực **tại event time**.
- **Temporal overlap:** hai mapping khác hàng vẫn có thể cùng hiệu lực; cần kiểm tra interval và constraint phù hợp.
- **Tạm chờ đồng bộ:** dữ liệu landing có thể cho phép orphan tạm trong thời gian ngắn; tầng chuẩn hóa phải có deadline/cutoff và quyết định cách ly.

Không tắt FK ở bảng đích chuẩn chỉ để “cho pipeline chạy qua” nếu chưa có quy trình kiểm soát thay thế được phê duyệt.

## 12. Cardinality theo thời gian: cùng khóa nhưng khác phiên bản

Một lỗi rất dễ bị bỏ qua là dùng dimension lịch sử để join vào fact mà không dùng **thời điểm hiệu lực**.

Giả sử cùng customer C01 có hai phiên bản:

~~~text
customer_sk | customer_id | valid_from | valid_to
101         | C01         | 2026-01-01 | 2026-06-01
102         | C01         | 2026-06-01 | NULL
~~~

Theo khoảng **[valid_from,valid_to)**, một event ngày 10/02/2026 phải khớp **chỉ phiên bản 101**. Nếu join chỉ theo `customer_id`, event đó có thể khớp **cả hai phiên bản**, nhân bản fact.

### 12.1. Join theo thời gian hiệu lực

~~~sql
-- Minh họa cho fact_events và customer_dim_scd2
-- đã có sẵn, không phải các bảng temp ở mục 7:
SELECT
    f.event_id,
    f.customer_id,
    d.customer_sk
FROM fact_events AS f
LEFT JOIN customer_dim_scd2 AS d
  ON d.customer_id = f.customer_id
 AND f.event_at >= d.valid_from
 AND (
      d.valid_to IS NULL
      OR f.event_at < d.valid_to
 );
~~~

Vẫn phải kiểm tra **mỗi fact có tối đa một phiên bản khớp**. Nếu dimension có khoảng hiệu lực chồng nhau, ngay cả join đúng as-of vẫn trả nhiều hàng.

### 12.2. Kiểm tra overlap phiên bản

~~~sql
SELECT
    a.customer_id,
    a.customer_sk AS first_version,
    b.customer_sk AS second_version
FROM customer_dim_scd2 AS a
JOIN customer_dim_scd2 AS b
  ON b.customer_id = a.customer_id
 AND b.customer_sk > a.customer_sk
 AND a.valid_from < COALESCE(
      b.valid_to, 'infinity'::timestamptz
 )
 AND b.valid_from < COALESCE(
      a.valid_to, 'infinity'::timestamptz
 );
~~~

Nếu có dòng, hai phiên bản của cùng customer **cùng hiệu lực** ở một khoảng thời gian, làm vi phạm cardinality khi fact cần đúng một dimension version. Cần kiểm tra chất lượng nguồn/transaction của dimension, không “sửa” bằng cách `SELECT DISTINCT` sau join.

### 12.3. Khi parent bị xóa hoặc thay mã

Nếu một customer đã được merge vào canonical ID khác:

- Hợp đồng có cho order lịch sử vẫn trỏ source ID cũ không?
- Có crosswalk VERIFIED với hiệu lực phù hợp để nối không?
- Link mới có phải chờ mapping master data không?
- Những báo cáo/permission nào bị ảnh hưởng khi chuyển ID?

Không tự gộp hai customer dựa vào tên giống nhau để làm mất orphan; việc quyết định **cùng một thực thể** thuộc quy trình identity resolution và kiểm tra accuracy, không phải chỉ là join kỹ thuật.

## 13. Phân biệt lỗi liên kết với phép JOIN sinh nhiều dòng

**Cardinality của dữ liệu nguồn** và **số hàng kết quả truy vấn** không đồng nghĩa. Một bảng chuẩn có quan hệ hợp lệ 1:N và N:M vẫn có thể sinh tích Descartes cục bộ khi join đồng thời nhiều tập con.

### 13.1. Ví dụ 1:N kết hợp 1:N

Một customer có hai order và hai tag. Join cả hai:

~~~sql
SELECT
    c.customer_id,
    o.order_id,
    l.tag_id
FROM dq_customers AS c
JOIN dq_orders AS o
  ON o.customer_id = c.customer_id
JOIN dq_customer_tag_links AS l
  ON l.customer_id = c.customer_id
WHERE c.customer_id = 'C01';
~~~

C01 có O01/O02 và T1/T2, nên trả **bốn hàng**. Nếu lấy `COUNT(*)` và gọi đó là “số đơn” hoặc “số tag” thì sai. Muốn đếm order, dùng bảng orders theo grain order. Muốn đếm số cặp khách–tag, cần khử cặp duplicate ở bridge theo quy tắc trước.

### 13.2. Khi cần lọc có tồn tại quan hệ, dùng EXISTS

~~~sql
SELECT
    o.order_id, o.customer_id
FROM dq_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM dq_customer_tag_links AS l
    JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
    WHERE l.customer_id = o.customer_id
      AND l.tag_id = 'T1'
);
~~~

`EXISTS` trả về mỗi order **một lần** khi điều kiện lọc được đáp ứng, kể cả khi bridge có hai link `(C02,T1)`. Điều đó hữu ích cho truy vấn nghiệp vụ nhưng **không thay thế phép đo duplicate ở bridge**; lỗi L04 vẫn phải được phát hiện ở kiểm soát riêng.

### 13.3. COUNT(DISTINCT) không sửa mọi lỗi

Ví dụ `SUM(DISTINCT amount_vnd)` không phải giải pháp cho double count khi hai order hợp lệ có cùng amount: nó sẽ chỉ cộng một số tiền. `COUNT(DISTINCT order_id)` có thể đo số order sau join nếu grain và khóa đúng, nhưng không giải quyết lỗi foreign key, cặp bridge trùng hoặc phép tổng tiền bị nhân.

Cách đúng: **xác định grain, kiểm tra uniqueness đầu vào, tổng hợp trước khi join hoặc dùng EXISTS**, rồi theo dõi số hàng trước/sau mỗi phép join quan trọng.

## 14. Java 17: đánh giá 1:1, 1:N và N:M theo khóa logic

Đoạn mã sau sử dụng Java 17 và đúng bộ dữ liệu ở mục 6. Mục tiêu không phải “tự sửa dữ liệu”, mà là **đếm và phân loại lỗi** theo chính sách.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class RelationshipCardinalityEvaluator {

    record Customer(String id) {}
    record Profile(String id, String customerId) {}
    record Order(String id, String customerId) {}
    record Tag(String id) {}
    record Link(String id, String customerId, String tagId) {}
    record Pair(String customerId, String tagId) {}

    static boolean provided(String value) {
        return value != null && !value.isBlank();
    }

    static <T> void requireUnique(Set<T> keys, T value) {
        if (value == null || !keys.add(value)) {
            throw new IllegalArgumentException(
                "Missing or duplicate identity: " + value);
        }
    }

    public static void main(String[] args) {
        List<Customer> customers = List.of(
            new Customer("C01"), new Customer("C02"),
            new Customer("C03"), new Customer("C04")
        );
        List<Profile> profiles = List.of(
            new Profile("P01","C01"),
            new Profile("P02","C02"),
            new Profile("P03","C02"),
            new Profile("P04","C04")
        );
        List<Order> orders = List.of(
            new Order("O01","C01"),
            new Order("O02","C01"),
            new Order("O03","C02"),
            new Order("O04","C99"),
            new Order("O05",null),
            new Order("O06","C03"),
            new Order("O07","C04")
        );
        List<Tag> tags = List.of(
            new Tag("T1"), new Tag("T2"), new Tag("T3")
        );
        List<Link> links = List.of(
            new Link("L01","C01","T1"),
            new Link("L02","C01","T2"),
            new Link("L03","C02","T1"),
            new Link("L04","C02","T1"),
            new Link("L05","C99","T2"),
            new Link("L06","C03","T99"),
            new Link("L07","C04","T3")
        );

        // Validate identity grain of parent tables.
        Set<String> customerIds = new HashSet<>();
        for (Customer c : customers) {
            requireUnique(customerIds, c.id());
        }
        Set<String> tagIds = new HashSet<>();
        for (Tag t : tags) {
            requireUnique(tagIds, t.id());
        }

        // 1:1: count each profile against its referenced customer.
        Map<String, Integer> profileCounts = new HashMap<>();
        int orphanProfiles = 0;
        Set<String> profileIds = new HashSet<>();
        for (Profile p : profiles) {
            requireUnique(profileIds, p.id());
            if (!provided(p.customerId())
                    || !customerIds.contains(p.customerId())) {
                orphanProfiles++;
                continue;
            }
            profileCounts.merge(p.customerId(), 1, Integer::sum);
        }
        int exactlyOne = 0;
        int withoutProfile = 0;
        int tooManyProfiles = 0;
        int extraProfileRows = 0;
        for (String customer : customerIds) {
            int count = profileCounts.getOrDefault(customer, 0);
            if (count == 0) withoutProfile++;
            else if (count == 1) exactlyOne++;
            else {
                tooManyProfiles++;
                extraProfileRows += count - 1;
            }
        }

        // 1:N: every order must point to one existing customer.
        int validOrders = 0;
        int missingCustomerFk = 0;
        int orphanOrders = 0;
        Map<String, Integer> ordersPerCustomer = new HashMap<>();
        Set<String> orderIds = new HashSet<>();
        for (Order o : orders) {
            requireUnique(orderIds, o.id());
            if (!provided(o.customerId())) {
                missingCustomerFk++;
            } else if (!customerIds.contains(o.customerId())) {
                orphanOrders++;
            } else {
                validOrders++;
                ordersPerCustomer.merge(
                    o.customerId(), 1, Integer::sum);
            }
        }

        // N:M: validate both references, then count distinct pairs.
        Set<Pair> validPairs = new HashSet<>();
        Set<String> linkIds = new HashSet<>();
        int orphanLinkCustomer = 0;
        int orphanLinkTag = 0;
        int duplicatePairRows = 0;
        for (Link link : links) {
            requireUnique(linkIds, link.id());
            boolean customerExists = provided(link.customerId())
                    && customerIds.contains(link.customerId());
            boolean tagExists = provided(link.tagId())
                    && tagIds.contains(link.tagId());

            if (!customerExists) orphanLinkCustomer++;
            if (!tagExists) orphanLinkTag++;
            if (!customerExists || !tagExists) continue;

            Pair pair = new Pair(
                link.customerId(), link.tagId());
            if (!validPairs.add(pair)) {
                duplicatePairRows++;
            }
        }

        System.out.printf(
            "1:1 exactlyOne=%d missing=%d tooMany=%d extra=%d"
                + " orphanProfiles=%d%n",
            exactlyOne, withoutProfile, tooManyProfiles,
            extraProfileRows, orphanProfiles
        );
        System.out.printf(
            "1:N validOrders=%d missingFk=%d orphan=%d%n",
            validOrders, missingCustomerFk, orphanOrders
        );
        System.out.println("Orders per customer: "
                + ordersPerCustomer);
        System.out.printf(
            "N:M distinctValidPairs=%d extraDuplicates=%d"
                + " orphanCustomers=%d orphanTags=%d%n",
            validPairs.size(), duplicatePairRows,
            orphanLinkCustomer, orphanLinkTag
        );
    }
}
~~~

Kết quả logic:

~~~text
1:1 exactlyOne=2 missing=1 tooMany=1 extra=1 orphanProfiles=0
1:N validOrders=5 missingFk=1 orphan=1
Orders per customer: {C01=2, C02=1, C03=1, C04=1}
N:M distinctValidPairs=4 extraDuplicates=1 orphanCustomers=1 orphanTags=1
~~~

Thứ tự in các phần tử của `HashMap` không được bảo đảm; **giá trị đếm** mới là điều cần so.

### 14.1. Điều ví dụ Java bảo đảm

- Khóa parent `customer_id`/tag và ID của từng hàng child/bridge không được trùng trong danh sách input.
- Đếm **mỗi customer** đúng một lần khi kiểm tra 1:1; không để profile trùng làm “biến” một customer thành hai.
- Không gọi order NULL là orphan: **thiếu FK** và **FK không trỏ tới đâu** là hai loại lỗi khác nhau.
- Tách **hai đầu** link N:M; nếu một link sai cả hai đầu, cả hai cờ lỗi vẫn được đếm.
- Khóa cặp link dùng `record Pair`, không nối chuỗi bằng delimiter dễ va chạm.
- Không dùng `link_id` duy nhất làm bằng chứng cặp `customer_id/tag_id` duy nhất.

### 14.2. Giới hạn khi dùng trong production

- Dữ liệu được load vào RAM, không phù hợp với bảng hàng trăm triệu dòng; dùng SQL/stream processor có state, checkpoint và partition theo đúng khóa.
- Ví dụ không có `tenant_id`, `valid_from`, trạng thái ACTIVE/DELETED. Nếu có, phải bổ sung vào **grain, scope và điều kiện hiệu lực**.
- `provided()` dùng `isBlank()` để xác định thiếu; nó không tự chuẩn hóa mã. Nếu nguồn coi `"C01"` khác `"c01"` thì code phải tôn trọng chính sách đó.
- Không chứng minh mapping thuộc **đúng thực thể ngoài đời** chỉ vì chuỗi ID khớp; cần kiểm tra **accuracy** với nguồn chuẩn.
- Không kiểm soát cạnh tranh ghi: dùng DB constraint/transaction để phòng ngừa, các chỉ số DQ để đối soát.
- Khi thiếu manifest nguồn hoặc snapshot chưa final, phép đếm có thể thiếu **cả tập đối tượng** và phải công bố trạng thái `UNKNOWN`/provisional thay vì PASS.

## 15. Đo chỉ số: mẫu số là cha, con hay cặp quan hệ?

Một lỗi phổ biến là có một chỉ số `relationship_quality = 99%` nhưng không nói tỷ lệ dựa trên **customer**, **order**, **profile** hay **link**. Cần đặt tên và mẫu số rõ.

### 15.1. Metric cho 1:1

Giả sử \(P\) là số đối tượng cha đủ điều kiện, \(n_i\) là số profile hiện hành hợp lệ liên kết tới cha thứ \(i\).

\[
\operatorname{ExactlyOnePassRate}
=\frac{|\{i:n_i=1\}|}{P}.
\]

\[
\operatorname{AtMostOnePassRate}
=\frac{|\{i:n_i\le1\}|}{P}.
\]

\[
\operatorname{ExcessProfileRows}
=\sum_i \max(n_i-1,0).
\]

Ở ví dụ: `P=4`, exactly-one = **2/4 = 50%**, at-most-one = **3/4 = 75%**, excess profile rows = **1**.

**Nhớ đo orphan profile riêng**, vì công thức \(n_i\) chỉ đếm profile đã ghép được với cha.

### 15.2. Metric cho 1:N

Đặt \(O\) là số order đủ điều kiện, \(V\) là số order có FK và cha hợp lệ:

\[
\operatorname{MandatoryParentReferenceRate}
=\frac{V}{O}.
\]

Ví dụ: **5/7 ≈ 71,43%**. Nếu chỉ dùng những order có FK được cung cấp, tỷ lệ **5/6 ≈ 83,33%** là **reference-exists-among-provided**, một metric phụ với mẫu số khác.

Đối với customer phải có ít nhất một order, đo **cha**:

\[
\operatorname{ParentMinOnePassRate}
=\frac{|\{c:\text{valid order count}(c)\ge1\}|}
{\text{số customer phải có order}}.
\]

Không lẫn tỷ lệ của các order với tỷ lệ của các customer.

### 15.3. Metric cho N:M

Đặt:

- \(R\): số hàng link vật lý của snapshot.
- \(B\): số hàng link có cả hai đầu tham chiếu hợp lệ.
- \(U\): số cặp logic phân biệt trong tập \(B\).
- \(E=B-U\): số link thừa do cặp lặp, nếu hợp đồng một cặp/mỗi snapshot.

Khi mẫu số dương:

\[
\operatorname{BothReferencesValid}=\frac{B}{R};
\qquad
\operatorname{AcceptedUniqueLinkRate}=\frac{U}{R};
\qquad
\operatorname{ExtraPairRate}=\frac{E}{B}.
\]

Với ví dụ: \(R=7\), \(B=5\), \(U=4\), \(E=1\). Kết quả **71,43%**, **57,14%**, **20%** tương ứng.

**Số link có lỗi không phải luôn cộng được từ các cột lỗi** nếu một link thiếu cả customer lẫn tag. Hãy phân biệt **số hàng vi phạm phân biệt** với **số lần vi phạm từng quy tắc**.

### 15.4. Mẫu số bằng không

Nếu không có customer hay order thuộc phạm vi kỳ:

- Với 1:1, tỷ lệ có mẫu số `P=0` là **NO_DATA / NOT_APPLICABLE** theo hợp đồng, không tự gán 100%.
- Với 1:N, `O=0` có thể hoàn toàn bình thường trong cửa sổ không hoạt động hoặc là dấu hiệu nguồn mất sự kiện. Cần kiểm tra **manifest/heartbeat**.
- Với N:M, `R=0` không chứng minh mọi đối tượng bắt buộc đã có link; cần kiểm tra từ phía cha và tập quan hệ kỳ vọng.

Nếu nguồn chuẩn chưa final hoặc snapshot của hai bên không cùng cutoff, nên đánh dấu **UNKNOWN / PROVISIONAL** và đánh giá lại khi có đủ bằng chứng.

## 16. Toàn vẹn liên kết theo thời gian và luồng dữ liệu

### 16.1. Dữ liệu đến lệch thứ tự

Một order có thể xuất hiện ở raw trước customer tương ứng vài phút do ingest hai nguồn độc lập. Nếu kiểm tra ngay, order là orphan **tạm thời**. Giải pháp không phải luôn bỏ qua:

1. Ghi `first_seen_at`, source, business key và deadline chấp nhận đồng bộ.
2. Phân loại `PENDING_REFERENCE` trong cửa sổ được phê duyệt.
3. Đối soát lại sau watermark/manifest chốt.
4. Nếu quá hạn vẫn thiếu cha, phân loại `FAIL_ORPHAN` và xử lý theo rủi ro.
5. Nếu tới cha sau hạn, số liệu referential coverage ở cutoff mới có thể cải thiện, nhưng **timeliness của quy tắc đồng bộ** đã trượt.

Đừng đổi dữ liệu thiếu cha thành một customer giả “UNKNOWN” rồi coi đó là cùng một khách hợp lệ.

### 16.2. Soft delete và quyền sử dụng liên kết

Một FK tham chiếu customer **vẫn tồn tại vật lý** nhưng customer đã `DELETED` hoặc `INACTIVE`. Tùy hợp đồng:

- Order lịch sử có thể được phép trỏ customer không còn active.
- Order mới tạo có thể bị cấm trỏ customer đã vô hiệu.
- Chính sách lưu trữ dữ liệu có thể yêu cầu xóa/anonymize một số thuộc tính, nhưng vẫn giữ khóa truy vết hợp pháp.

Vì vậy phân biệt **FK_EXISTS** với **BUSINESS_REFERENCE_ALLOWED_AT_TIME**. Không dùng duy nhất `REFERENCES customer(id)` để kết luận hợp lệ về mọi ngữ nghĩa.

### 16.3. Giới hạn theo trạng thái

Ví dụ một invoice ở trạng thái `DRAFT` có thể chưa có dòng hàng; ở `ISSUED` phải có ít nhất một dòng và tổng dòng khớp giá trị hóa đơn:

~~~text
IF invoice.status = ISSUED
THEN COUNT(valid_invoice_lines) >= 1
AND SUM(line_amount) = invoice.total_amount
~~~

Đây là sự phối hợp **cardinality, completeness và accuracy**. Cần chỉ rõ thời điểm phát hành và snapshot trong quy tắc để không gọi invoice đang soạn là lỗi.

## 17. Giám sát, SLO và quy trình xử lý

### 17.1. Bộ chỉ số nên có

| Chỉ số | Grain/mẫu số | Mục đích |
|---|---|---|
| `mandatory_1to1_pass_rate` | Customer đủ điều kiện | Đếm đúng một profile |
| `optional_1to1_pass_rate` | Customer đủ điều kiện | Không quá một profile |
| `missing_required_child_count` | Customer/invoice đủ điều kiện | Phát hiện thiếu tối thiểu |
| `excess_child_rows` | Số hàng con vượt max | Đánh giá mức dư |
| `mandatory_fk_pass_rate` | Hàng con/order | Đo parent reference bắt buộc |
| `orphan_fk_count` | Hàng con có FK | Phát hiện tham chiếu không tồn tại |
| `missing_fk_count` | Hàng con thuộc phạm vi | Phát hiện cột FK thiếu |
| `valid_bridge_pair_count` | Cặp link phân biệt | Số quan hệ N:M đáng tin |
| `duplicate_bridge_pair_groups` | Nhóm cặp logic | Phát hiện cặp lặp |
| `duplicate_bridge_extra_rows` | Hàng link dư | Định lượng fan-out |
| `bridge_orphan_by_side` | Hàng link | Phân biệt sai đầu customer/tag |
| `reference_pending_age_p95` | Sự kiện đang chờ | Độ trễ đồng bộ |
| `stage_join_multiplier` | Hàng trước/sau JOIN | Phát hiện tăng số hàng bất thường |
| `unverifiable_reference_count` | Hàng thiếu danh mục/nguồn chuẩn | Không gọi UNKNOWN là PASS |

Dashboard nên phân nhóm theo **source, tenant, partition, trạng thái, ngày nghiệp vụ, loại quan hệ và owner**. Những mã ID có cardinality cao nên lưu trong log/trace có phân quyền, **không** làm label metric hàng loạt.

### 17.2. Ví dụ SLO/guardrail

Một chính sách minh họa:

- **100% order POSTED** có một customer reference hợp lệ tại thời điểm giao dịch, sau khi quá hạn đồng bộ được thỏa thuận.
- **100% khách VERIFIED** có đúng một profile ACTIVE sau onboarding.
- **0 cặp (customer,tag) ACTIVE trùng** tại một snapshot final.
- **0 FK mồ côi** trong các bảng settlement trọng yếu; nếu có, giữ công bố hoặc cách ly có truy vết.

Đây là mục tiêu **minh họa**, không phải ngưỡng chung cho mọi doanh nghiệp. Có thể cho phép `0..N` với tag, hoặc không bắt buộc profile với nhóm khách khác. Mỗi guardrail cần **điều kiện áp dụng, cutoff, phạm vi, mức tác động, owner và hành động**.

### 17.3. Quy trình phản ứng khi phát hiện vi phạm

1. **Xác minh mô hình:** quan hệ 1:1, 1:N hay N:M; tối thiểu và tối đa ở **cả hai đầu**; grain và điều kiện trạng thái.
2. **Kiểm tra nguồn chuẩn:** snapshot cha/con có đồng bộ chưa? manifest và mapping version đủ tin không?
3. **Phân loại lỗi:** FK NULL, orphan, thiếu child bắt buộc, vượt max, pair duplicate, sai tenant hoặc reference hết hiệu lực.
4. **Trích ID bị ảnh hưởng:** `parent_id`, `child_id`, `link_id`, số quan hệ thực tế, điều kiện, thời gian.
5. **Xem nguyên nhân:** ingest lệch thứ tự, retry/backfill, khóa trùng, CDC, soft delete, dimension SCD2 overlap, ETL join fan-out.
6. **Chọn biện pháp có bằng chứng:** chờ đồng bộ có deadline, khôi phục cha, sửa mapping, deduplicate idempotent hoặc quarantine. Không tự tạo parent giả để làm hết orphan.
7. **Đo lại cả hai hướng:** child→parent và parent→child, bridge uniqueness và downstream KPI; xác nhận không gây mất dữ liệu.
8. **Lưu lịch sử:** run ID, snapshot, rule version, kết quả trước/sau, owner, phê duyệt và thời điểm tái công bố.

Kết quả đo kỹ thuật có thể `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`; quyết định nghiệp vụ như `HOLD_PUBLISH`, `QUARANTINE` hoặc `ALERT_ONLY` nên được lưu riêng. Một quy tắc không áp dụng cho customer mới **không được tự tính là PASS**.

### 17.4. Mẫu kết quả kiểm soát

~~~text
rule_id: DQ-REL-CUSTOMER-PROFILE-01
rule_version: 1
relationship_type: ONE_TO_ONE
parent_dataset: customers
child_dataset: customer_profiles
scope: VERIFIED_ACTIVE
snapshot_id: snap-20261210-0200
parent_id: C02
expected_min_links: 1
expected_max_links: 1
observed_valid_links: 2
result: FAIL
reason_code: EXCESS_ACTIVE_PROFILES
affected_child_ids: [P02, P03]
owner: Customer Master Data Owner
disposition: INVESTIGATE_AND_HOLD
~~~

Bản ghi trên chỉ sử dụng ID giả. Trong môi trường sản xuất, không đưa thông tin định danh nhạy cảm hoặc dữ liệu cá nhân vào log/bảng giám sát không được phân quyền.

## 18. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách xử lý |
|---|---|---|
| Dùng `COUNT(*)` sau `LEFT JOIN` | Customer không có child vẫn ra một hàng | Dùng `COUNT(child_pk)` |
| Chỉ có PK trên profile nên kết luận 1:1 | PK trên hàng không giới hạn số profile/customer | `UNIQUE(customer_id)` đúng scope và đối soát từ cha |
| Chỉ kiểm tra FK con→cha | Không phát hiện cha thiếu child bắt buộc | Đếm ngược từ cha và áp min/max |
| Đếm `COUNT(DISTINCT customer_id)` sau join | Không cho biết child nào bị orphan hoặc duplicate | Đo theo đúng grain và trích ngoại lệ |
| Dùng `INNER JOIN` để tính tỷ lệ FK hợp lệ | Orphan/NULL bị loại khỏi mẫu số | Bắt đầu từ tập con kỳ vọng, `LEFT JOIN` |
| Cho mỗi customer chỉ có một order vì mô hình 1:N | Biến sai thành 1:1 | Để customer có nhiều order; FK ở orders |
| Có hai FK nên bridge không thể trùng | Hai link cùng cặp vẫn tham chiếu hợp lệ | `UNIQUE(customer_id,tag_id)` đúng scope |
| Xem `COUNT(*)` sau join tags là số order | Quan hệ N:M nhân hàng | Tổng hợp trước, `EXISTS`, kiểm tra fan-out |
| Dùng `SUM(DISTINCT amount)` chống double count | Hai order khác nhau có thể cùng số tiền | Giữ grain order và khóa logic |
| Gắn mọi orphan vào một parent “UNKNOWN” | Gộp các đối tượng không biết danh tính | Quarantine/pending, giữ khóa nguồn |
| Chỉ join theo ID mà bỏ tenant | Có thể ghép sai khách của tenant khác | FK/unique composite đúng namespace |
| Join SCD2 không theo event time | Một fact có thể khớp nhiều phiên bản | As-of join và kiểm tra overlap |
| Coi mọi dữ liệu chưa đồng bộ là FAIL vĩnh viễn | Hệ thống bất đồng bộ có grace period | Pending có deadline và lưu lịch sử SLO |
| Tự `DISTINCT` bridge rồi kết luận hết lỗi | Che duplicate có thật | Báo link dư và sửa có truy vết |
| Mẫu số bằng 0 thì cho 100% | Không có cơ sở đánh giá hoặc nguồn mất dữ liệu | NO_DATA/UNKNOWN theo contract |
| Quan hệ hợp lệ thì coi nội dung chính xác | Parent tồn tại nhưng có thể sai đối tượng | Kiểm tra identity và accuracy độc lập |

## 19. Bài tập thực hành có lời giải

### Bài tập A — 1:1 bắt buộc và tùy chọn

Bốn customer C01–C04 có số profile tương ứng: **1, 2, 0, 1**.

**Câu hỏi:**

1. Nếu mỗi customer phải có đúng một profile, có bao nhiêu customer PASS?
2. Nếu profile là tùy chọn nhưng tối đa một, có bao nhiêu PASS?
3. Có bao nhiêu customer thiếu profile, bao nhiêu customer vượt max và bao nhiêu profile dư?
4. Vì sao cả bốn profile tham chiếu đúng parent vẫn chưa đủ để đánh giá 1:1 là PASS?

**Đáp án:** (1) **2/4 = 50%**. (2) **3/4 = 75%**. (3) Thiếu **1** (C03), vượt max **1** (C02), dư **1** profile. (4) Referential existence chỉ kiểm tra cha có tồn tại; nó không kiểm tra **số lượng hồ sơ trên một cha**.

### Bài tập B — 1:N và hai mẫu số

Có bảy order, năm order trỏ customer tồn tại, một FK `C99` không tồn tại và một FK NULL.

**Câu hỏi:**

1. Tỷ lệ order có FK hợp lệ trên tất cả order?
2. Tỷ lệ reference tồn tại trên những order có FK khác NULL?
3. Có được xem một customer không có order là lỗi nếu hợp đồng cho `0..N` không?
4. Vì sao `COUNT(*)` sau `LEFT JOIN` có thể trả 1 cho customer có 0 order?

**Đáp án:** (1) **5/7 ≈ 71,43%**. (2) **5/6 ≈ 83,33%**. (3) Không. (4) `LEFT JOIN` tạo một hàng cha với cột con NULL, `COUNT(*)` vẫn đếm hàng đó; cần `COUNT(o.order_id)`.

### Bài tập C — Bridge N:M

Bảy link gồm bốn cặp hợp lệ duy nhất, một link trùng cặp, một orphan customer và một orphan tag.

**Câu hỏi:**

1. Có bao nhiêu hàng link vật lý? Bao nhiêu cặp hợp lệ duy nhất?
2. Bao nhiêu link có **cả hai FK tồn tại**?
3. Tỷ lệ link được chấp nhận trên toàn bộ là bao nhiêu?
4. Dùng hai FOREIGN KEY có bảo đảm không trùng cặp chưa? Cần constraint nào?
5. C03 có một link tới T99 không tồn tại. Có được tính C03 có một tag hợp lệ không?

**Đáp án:** (1) **7 hàng, 4 cặp hợp lệ duy nhất**. (2) **5 link**. (3) **4/7 ≈ 57,14%**. (4) Chưa; cần `UNIQUE(customer_id,tag_id)` đúng điều kiện active/grain. (5) Không: T99 không tồn tại, nên C03 có **0 tag hợp lệ**.

### Bài tập D — Join fan-out

Một customer có ba order với số tiền **100.000, 150.000, 200.000 VND**, và hai tag phân biệt. SQL join customer→orders→tag links rồi `SUM(order.amount)`.

**Câu hỏi:**

1. Truy vấn có thể sinh bao nhiêu hàng?
2. Tổng tiền nào được tính nếu tiền bị nhân theo tag?
3. Tổng tiền thật theo order là bao nhiêu?
4. Vì sao `SUM(DISTINCT amount)` không phải giải pháp tổng quát?

**Đáp án:** (1) **3 × 2 = 6 hàng**. (2) Có thể báo **900.000 VND**. (3) **450.000 VND**. (4) Hai order khác nhau có thể bằng tiền; DISTINCT trên amount sẽ bỏ mất một order hợp lệ. Đúng hơn là tổng hợp ở grain order trước khi join tags hoặc dùng `EXISTS` nếu chỉ lọc.

### Bài tập E — Tối thiểu, tối đa và trạng thái

Một invoice có hai trạng thái: `DRAFT` được phép chưa có dòng, `ISSUED` bắt buộc có từ **1 đến 20 dòng**. Tại snapshot:

~~~text
INV-01: DRAFT,  0 line
INV-02: ISSUED, 0 line
INV-03: ISSUED, 8 lines
INV-04: ISSUED, 23 lines
~~~

**Câu hỏi:** Phân loại từng invoice. Tại sao không dùng duy nhất `COUNT(lines) >= 1` cho toàn bảng?

**Đáp án:** INV-01 **PASS hoặc NOT_APPLICABLE** đối với min-1 tùy policy DRAFT; INV-02 **FAIL_MIN**, INV-03 **PASS**, INV-04 **FAIL_MAX**. Chỉ kiểm tra `>=1` trên toàn bảng vừa gắn lỗi sai cho DRAFT, vừa không phát hiện INV-04 vượt 20.

### Bài tập F — Tham chiếu tạm thiếu và tính kịp thời

Một order phát sinh lúc 09:00, hệ thống nhận lúc 09:01 nhưng customer tham chiếu chưa đồng bộ. Hợp đồng cho phép chờ tối đa **5 phút kể từ lúc nhận**. Customer đến lúc 09:09.

**Câu hỏi:**

1. Lúc 09:03 nên đánh giá như thế nào?
2. Lúc 09:07, trước khi customer tới, trạng thái ra sao?
3. Sau 09:09 có thể xem quan hệ đã được khôi phục không?
4. Việc sửa được orphan có xóa vi phạm SLA đồng bộ không?

**Đáp án:** (1) **PENDING_REFERENCE** nếu chứng cứ nguồn đủ và chưa qua deadline 09:06. (2) Đã quá hạn nên **FAIL_OVERDUE_REFERENCE** theo hợp đồng, cần cảnh báo/quarantine. (3) Có thể đánh giá PASS referential integrity ở snapshot sau nếu customer đúng identity và hợp lệ. (4) **Không**, deadline 09:06 vẫn đã trượt; giữ lịch sử SLO.

## 20. Checklist triển khai

- [ ] Mỗi dataset có **grain, khóa cha/con và namespace/tenant** được chủ sở hữu xác nhận.
- [ ] Hợp đồng ghi rõ **quan hệ 1:1, 1:N, N:M và min/max ở cả hai đầu**.
- [ ] Có điều kiện **bắt buộc/tùy chọn** theo trạng thái nghiệp vụ và thời gian.
- [ ] Kiểm tra **uniqueness khóa cha** trước khi đo số lượng liên kết bằng JOIN.
- [ ] Dùng **LEFT JOIN từ tập cần đánh giá**; không để orphan/NULL biến mất khỏi mẫu số.
- [ ] Với `LEFT JOIN`, dùng **`COUNT(child_pk)`** để đếm 0 con chính xác.
- [ ] 1:1 đo cả **parent thiếu child** lẫn **parent có quá nhiều child**, và orphan child.
- [ ] 1:N đo **FK của từng hàng con** và min/max của mỗi parent khi contract có yêu cầu.
- [ ] N:M kiểm tra **hai FK, tính duy nhất của cặp, số link dư, độ phủ theo mỗi đầu**.
- [ ] Có FK/UNIQUE/NOT NULL/partial index phù hợp, không dùng constraint quá chặt hoặc quá lỏng.
- [ ] Nếu dữ liệu lịch sử SCD2, dùng **as-of join** và kiểm tra khoảng hiệu lực chồng nhau.
- [ ] Kiểm tra **join fan-out** trước `COUNT`, `SUM(amount)` và KPI tài chính.
- [ ] Phân biệt **MISSING_FK, ORPHAN_FK, FAIL_MIN, FAIL_MAX, DUPLICATE_PAIR, UNKNOWN**.
- [ ] Có snapshot, cutoff, manifest/heartbeat, trạng thái final và grace period cho dữ liệu đến lệch thứ tự.
- [ ] Metric công bố đúng **grain/mẫu số**: hàng con, parent hay cặp quan hệ.
- [ ] Có cảnh báo theo source/tenant/kỳ/rủi ro và cách xử lý giữ được dấu vết.
- [ ] Tối ưu kịp thời nhưng không làm hỏng **đầy đủ, hợp lệ, chính xác, nhất quán và duy nhất**.
- [ ] Sửa/nạp bù idempotent và đo lại cả hai hướng quan hệ cùng dữ liệu downstream.

## Ghi nhớ

- **Toàn vẹn liên kết không chỉ là khóa ngoại có tồn tại.** Phải kiểm soát số lượng liên kết được phép ở cả hai đầu và đúng ngữ nghĩa, phạm vi, thời gian.
- Quan hệ **1:1** yêu cầu phân biệt `0..1` với `1..1`; quan hệ **1:N** cho phép nhiều con nhưng thường yêu cầu mỗi con có đúng một cha; quan hệ **N:M** cần bridge có **hai FK và kiểm tra cặp trùng**.
- Đếm đúng grain: `COUNT(child_pk)` sau `LEFT JOIN`, kiểm tra parent từ phía parent, child từ phía child, cặp link theo khóa ghép; không dùng `COUNT(*)` sau join fan-out làm KPI.
- **FK NULL, orphan, vượt max, thiếu min và duplicate pair là các loại vi phạm khác nhau.** Cần reason code, mẫu số và trạng thái xác minh rõ.
- SQL/Java giúp phát hiện và đối soát, còn kết quả dữ liệu đáng tin cần **nguồn chuẩn, constraint, lịch sử hiệu lực, cutoff, giám sát pipeline và phối hợp đủ sáu chiều DATA_QUALITY**.
