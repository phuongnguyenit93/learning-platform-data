# Phân biệt phát hiện trùng bản ghi và đối sánh thực thể

Một hệ thống thương mại điện tử nhận hai bản ghi có cùng `event_id` sau khi API gửi lại: đó có thể là **một sự kiện bị nạp trùng**. Cùng lúc, CRM ghi khách hàng `CRM-101` và ứng dụng di động ghi `APP-900`; hai bản ghi khác mã nhưng có thể phản ánh **cùng một con người**. Nếu dùng `DISTINCT` để xử lý cả hai tình huống, hệ thống có thể vừa **không phát hiện được thực thể trùng**, vừa **ghép nhầm người khác nhau**.

Bài học thuộc chương **Đối sánh thực thể** của mô-đun **DATA_QUALITY**. Theo phạm vi mô-đun, chất lượng dữ liệu được xem xét qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, thiết lập quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng SQL/Java. Trọng tâm của bài là **phân biệt phát hiện trùng bản ghi (duplicate-record detection) với đối sánh thực thể (entity matching/entity resolution)**, sau đó kết nối chúng thành một quy trình dữ liệu an toàn, đo được và có thể kiểm toán.

> **Thông điệp:** **“Hai dòng là bản sao của cùng một bản ghi”** không đồng nghĩa với **“hai bản ghi đại diện cho cùng một thực thể ngoài đời thực”**. Hai nhiệm vụ có mức hạt, bằng chứng, hậu quả sai và chỉ số đánh giá khác nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trùng vật lý, trùng khóa nghiệp vụ, sự kiện retry, bản ghi cập nhật hợp lệ và hai hồ sơ cùng một thực thể.
2. Xác định **mức hạt (grain)**, namespace, khóa ghép và phạm vi thời gian trước khi kiểm tra uniqueness.
3. Giải thích vì sao **khác mã không chứng minh khác người**, và vì sao **trùng tên/số điện thoại không đủ chứng minh cùng người**.
4. Xây quy trình entity matching gồm **chuẩn hóa có kiểm soát → tạo cặp ứng viên (blocking) → so đặc trưng → chấm điểm/quy tắc → phân xử → gán entity ID**.
5. Viết SQL PostgreSQL để đo trùng khóa, phát hiện payload xung đột và tạo các cặp ứng viên liên nguồn.
6. Dùng Java 17+ minh họa kiểm tra khóa nguồn và xếp hạng cặp theo bằng chứng rõ ràng, không tự động ghép thiếu kiểm soát.
7. Đánh giá cả bước tạo ứng viên và bước phân loại bằng **precision, recall, F1**, tách lỗi **false merge** với **missed link**.
8. Thiết kế audit, quality gate, xử lý ngoại lệ, đo tác động downstream và cơ chế **merge/split** có thể phục hồi.

## 2. Hai bài toán khác nhau từ câu hỏi gốc

### 2.1. Phát hiện trùng bản ghi (duplicate-record detection)

Câu hỏi là:

> “Trong tập dữ liệu này, có nhiều dòng biểu diễn **cùng một đơn vị bản ghi được kỳ vọng chỉ xuất hiện một lần** không?”

Ví dụ:

- Một sự kiện với `(tenant_id, source_system, event_id)` được nhận hai lần vì retry.
- Một snapshot `customer_current` có hai dòng cho cùng `(tenant_id, source_customer_id)`, dù hợp đồng chỉ cho một phiên bản hiện hành.
- Một bảng fact có hai dòng cho cùng `(order_id, line_no, business_date)` do JOIN làm nhân bản dữ liệu.

Thường có **khóa xác định rõ**, và việc kiểm tra có thể **chính xác bằng quy tắc** sau khi loại khóa thiếu/sai. Tuy nhiên, trùng khóa **không tự xác định dòng nào đúng**: hai dòng có thể cùng `event_id` nhưng payload khác nhau, cần xử lý xung đột thay vì xóa tùy ý.

### 2.2. Đối sánh thực thể (entity matching/entity resolution)

Câu hỏi là:

> “Hai hồ sơ có **khóa nguồn khác nhau**, thậm chí từ các hệ thống khác nhau, có đại diện cho **cùng một thực thể thật** không?”

Ví dụ:

- `CRM-101` và `APP-900` có thể là cùng một khách hàng.
- `SUPPLIER-44` trong ERP và `VENDOR-B7` của nền tảng hóa đơn có thể cùng một nhà cung cấp.
- Hai địa chỉ viết khác nhau có thể cùng một địa điểm; hai người trùng họ tên và sinh nhật **vẫn có thể khác nhau**.

Nhiệm vụ này thường cần **nhiều thuộc tính, bằng chứng độc lập, thời điểm hiệu lực, mô hình/rule và đôi khi kiểm chứng thủ công**. Một cặp bị đánh giá là match có thể kéo theo việc gộp dữ liệu cá nhân, số dư, quyền truy cập hoặc lịch sử giao dịch. Vì vậy, **false positive (ghép nhầm người khác nhau)** có thể nghiêm trọng hơn việc bỏ sót một cặp thật sự trùng.

### 2.3. So sánh trực tiếp

| Khía cạnh | Phát hiện trùng bản ghi | Đối sánh thực thể |
|---|---|---|
| Mức hạt | Dòng/sự kiện/version theo contract | Thực thể ngoài đời và nhiều hồ sơ mô tả nó |
| Thông tin cốt lõi | Khóa nghiệp vụ, snapshot, idempotency, payload | Tên, mã, địa chỉ, điện thoại, ngày sinh, bằng chứng xác minh |
| Phạm vi thường gặp | Trong nguồn, batch, snapshot hoặc toàn lịch sử | Liên nguồn, liên kỳ, nhiều mã định danh |
| Phương pháp đầu tiên | `GROUP BY`, `COUNT(*)`, unique key, payload hash | Blocking, chuẩn hóa, so đặc trưng, phân loại cặp |
| Loại kết luận | Khóa lặp, số dòng dư, payload conflict | MATCH / NON_MATCH / REVIEW / UNKNOWN |
| Hành động | Chặn retry lặp, dedup khi an toàn, sửa JOIN | Link ID chuẩn, quyết định merge/split và survivorship |
| Metric | Duplicate groups, excess rows, invalid keys | Precision, recall, false merges, missed links, cluster quality |
| Rủi ro sai | Mất hoặc nhân đôi giao dịch/bản ghi | Ghép nhầm danh tính, lộ/sai quyền truy cập, báo cáo sai |
| Cần xác minh độc lập? | Khi cùng khóa nhưng giá trị xung đột | Thường cần khi bằng chứng không đủ hoặc rủi ro cao |

**Ranh giới không tuyệt đối:** Một hệ thống “duplicate customer profiles” có thể thực chất đang làm **entity resolution trong cùng một nguồn**. Do đó tên tác vụ không đủ; phải xem nó tìm **bản sao của cùng một khóa/version** hay tìm **những hồ sơ khác khóa nhưng cùng thực thể**.

## 3. Ví dụ xuyên suốt: hồ sơ khách hàng từ hai hệ thống

Giả sử một snapshot có các hồ sơ sau. Số điện thoại đã được nguồn gắn dưới dạng E.164 **sau bước chuẩn hóa và xác minh kỹ thuật**; đây là dữ liệu giả định phục vụ bài học.

| Record | Tenant | Nguồn | ID tại nguồn | Họ tên | Điện thoại |
|---|---|---|---|---|---|
| R1 | T1 | CRM | C-101 | Nguyễn Văn An | `+84901234567` |
| R2 | T1 | CRM | C-101 | Nguyễn Văn An | `+84901234567` |
| R3 | T1 | APP | A-900 | Nguyễn Văn An | `+84901234567` |
| R4 | T1 | APP | A-901 | Nguyễn Văn Anh | `+84901234568` |
| R5 | T1 | CRM | C-102 | Nguyễn Văn An | `+84907654321` |
| R6 | T1 | APP | A-902 | Nguyễn V. An | Chưa xác minh |
| R7 | T2 | CRM | C-101 | Nguyễn Văn An | `+84901234567` |

Hợp đồng nguồn **giả định** `CRM` chỉ cho một dòng hiện hành của `C-101` trong mỗi snapshot; `R1/R2` vì vậy tạo **một nhóm trùng khóa**, có **một dòng dư** nếu payload tương đương. Trong thực tế phải kiểm tra cả payload và thời điểm cập nhật trước khi quyết định bỏ một dòng.

`R1/R3` lại là **cặp ứng viên đối sánh thực thể**: khác nguồn và khác source ID nhưng tên/điện thoại trùng. Điều đó **chưa tự chứng minh** họ là cùng người vì số điện thoại có thể dùng chung, chuyển chủ, hoặc nguồn đã gắn sai. `R1/R5` trùng tên nhưng số khác; không được tự merge chỉ vì cùng họ tên. `R1/R7` trùng tên, mã và điện thoại nhưng thuộc **hai tenant khác nhau**: mặc định **không được liên kết xuyên tenant** nếu thiếu cơ sở pháp lý và chính sách phân quyền cho phép.

`R6` thiếu điện thoại nên bộ tạo ứng viên chỉ dựa vào số điện thoại sẽ **không bao giờ xem xét** nó, dù thực tế nó có thể trùng một khách hàng khác. Đây là lý do cần phân biệt **độ bao phủ của blocking** với độ chính xác của bước phân loại sau đó.

## 4. Mức hạt và namespace: tránh định nghĩa nhầm “trùng”

Trước khi viết `COUNT(*)`, ghi rõ một dòng biểu diễn cái gì:

- `raw_customer_event`: một **sự kiện CDC**; cùng khách hàng có thể có nhiều sự kiện UPDATE hợp lệ.
- `customer_current_snapshot`: một **bản hiện hành của khách hàng** theo source ID trong một snapshot; lặp khóa có thể vi phạm.
- `customer_history`: một **phiên bản có hiệu lực**; nhiều dòng cùng customer ID có thể hợp lệ nếu khoảng hiệu lực không chồng lấn.
- `golden_customer`: một **thực thể đã giải quyết**, có thể liên kết nhiều source IDs; một global entity ID phải có quy trình cấp/duy trì riêng.

Ví dụ cùng `source_customer_id='C-101'`:

```text
(T1, CRM, C-101, snapshot S1) → 1 record expected
(T1, CRM, C-101, snapshot S2) → 1 record expected

Cùng ID ở S1 và S2 là bình thường với snapshot lịch sử.
Hai dòng cùng ID trong S1 có thể là duplicate.
```

Trong event log, `(tenant_id, source_system, event_id)` có thể phải duy nhất **toàn lịch sử**, không phụ thuộc ngày partition. **Đừng dùng batch mới hoặc surrogate row ID mới để làm một sự kiện retry trở thành “unique”.**

### 4.1. Khóa ghép và khóa nguồn

| Khóa | Ý nghĩa | Không nên làm |
|---|---|---|
| `(tenant,source,source_customer_id)` | Định danh hồ sơ trong namespace của nguồn | So `source_customer_id` riêng giữa các nguồn |
| `(tenant,source,event_id)` | Một sự kiện nguồn | Coi mọi sự kiện UPDATE của cùng khách là duplicate |
| `(snapshot,tenant,source,source_customer_id)` | Một hồ sơ hiện hành tại một snapshot | Dùng nó để suy kết luận người nào trùng liên nguồn |
| `global_entity_id` | Định danh thực thể do quy trình matching quản trị | Tự cấp cùng ID chỉ vì trùng tên hoặc số điện thoại |

Các trường `NULL`, ID rỗng, dấu cách, chuẩn chữ hoa/thường phải được kiểm tra **trước** khi tính uniqueness. Quy tắc chuẩn hóa source ID phải có phiên bản; không mặc định `'ab'` và `'AB'` là một ID nếu nguồn phân biệt hoa/thường.

## 5. Quy trình tổng thể: từ dữ liệu nguồn tới global entity ID

Hai quá trình nên có **ranh giới rõ** nhưng phối hợp trong cùng pipeline:

```text
Raw records, CDC events, manifests
       │
       ▼
Source profiling + key validation
       │
       ├── invalid key / exact retry / conflicting duplicate
       │          │
       │          └── audit, quarantine, idempotent dedup
       ▼
Valid source records (unique within source contract)
       │
       ▼
Standardization + evidence quality
       │  name, phone, date, address, source/tenant, as-of
       ▼
Candidate generation (blocking)
       │
       ├── no candidate (không có nghĩa NON_MATCH chắc chắn)
       ▼
Feature comparison + scoring / rules
       │
       ├── clear non-match → do not link
       ├── review / insufficient evidence → pending review
       └── high-confidence candidate → policy gate
                                        │
                               human/authority approval
                                        │
                                        ▼
                         Link decisions + global entity IDs
                                        │
                           merge / split / survivorship
                                        │
                                        ▼
                         downstream reconciliation + audit
```

Một hệ thống có thể dùng bằng chứng mạnh để tự động link một số cặp đã được chủ nghiệp vụ phê duyệt. Nhưng **score cao không mặc nhiên có nghĩa được phép hợp nhất danh tính** trong mọi trường hợp. Cần xác định ngưỡng theo hậu quả ghép nhầm, kiểm thử với nhãn đã xác minh và cơ chế đảo quyết định.

## 6. Bước một: phát hiện bản ghi trùng bằng SQL chính xác

### 6.1. Dữ liệu minh họa trong PostgreSQL

Giả sử dùng **PostgreSQL 15+** và bảng có một bản hồ sơ hiện hành cho mỗi source key trong snapshot:

```sql
-- Bảng RAW cố ý chưa áp UNIQUE business key
-- để có thể profiling dữ liệu đầu vào bị nạp lặp.
CREATE TABLE raw_customer_profiles (
    snapshot_id TEXT NOT NULL,
    ingest_row_id TEXT NOT NULL,
    tenant_id TEXT,
    source_system TEXT,
    source_customer_id TEXT,
    full_name TEXT,
    phone_e164 TEXT,
    birth_date DATE,
    source_updated_at TIMESTAMPTZ,
    payload_hash TEXT,
    PRIMARY KEY (snapshot_id, ingest_row_id)
);
```

Mức hạt kỳ vọng: **một dòng cho mỗi `(snapshot_id,tenant_id,source_system,source_customer_id)`** trong bảng snapshot hiện hành; đây **không phải** event log CDC.

`payload_hash` nên được tạo từ **payload nguồn đã được chuẩn hóa theo quy tắc version hóa**, không lấy hash của các cột kỹ thuật thay đổi theo lần nạp như `ingest_row_id`. Hash giống nhau hỗ trợ phát hiện bản sao, nhưng cần xem sự tương đương ngữ nghĩa của các trường quan trọng và tránh coi hash là nguồn sự thật tuyệt đối.

### 6.2. Đo khóa thiếu trước khi tính trùng

```sql
-- $1: snapshot_id đã chốt.
WITH scoped AS (
    SELECT
        snapshot_id,
        ingest_row_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(source_customer_id), '') AS customer_key
    FROM raw_customer_profiles
    WHERE snapshot_id = $1
)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE tenant_key IS NULL
           OR source_key IS NULL
           OR customer_key IS NULL
    ) AS invalid_business_key_rows,
    COUNT(*) FILTER (
        WHERE customer_key IS NULL
    ) AS missing_customer_id_rows
FROM scoped;
```

Không dùng `COALESCE(source_customer_id,'UNKNOWN')` để gộp nhiều dòng thiếu mã thành một bản ghi “trùng”. Khi mẫu số bằng 0 hoặc snapshot chưa hoàn tất, kết quả uniqueness phải là **UNKNOWN/NOT_MEASURED**, không tự cho đạt.

### 6.3. Đếm nhóm trùng, số dòng dư và xung đột payload

```sql
WITH eligible AS (
    SELECT
        snapshot_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(source_customer_id), '') AS customer_key,
        payload_hash
    FROM raw_customer_profiles
    WHERE snapshot_id = $1
),
key_groups AS (
    SELECT
        snapshot_id,
        tenant_key,
        source_key,
        customer_key,
        COUNT(*) AS occurrences,
        COUNT(DISTINCT payload_hash) AS non_null_hash_variants,
        COUNT(*) FILTER (WHERE payload_hash IS NULL)
            AS missing_hash_rows
    FROM eligible
    WHERE tenant_key IS NOT NULL
      AND source_key IS NOT NULL
      AND customer_key IS NOT NULL
    GROUP BY
        snapshot_id, tenant_key, source_key, customer_key
)
SELECT
    COUNT(*) AS distinct_source_keys,
    COALESCE(
        SUM(occurrences), 0
    ) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE occurrences > 1
    ) AS duplicate_key_groups,
    COALESCE(
        SUM(occurrences - 1) FILTER (WHERE occurrences > 1), 0
    ) AS duplicate_excess_rows,
    COALESCE(
        SUM(occurrences) FILTER (WHERE occurrences > 1), 0
    ) AS rows_in_duplicate_groups,
    COUNT(*) FILTER (
        WHERE occurrences > 1
          AND (
              non_null_hash_variants > 1
              OR missing_hash_rows > 0
          )
    ) AS duplicate_groups_needing_payload_review
FROM key_groups;
```

Ba metric không được gọi bằng cùng một tên:

- **`duplicate_key_groups`:** số khóa có ít nhất hai dòng.
- **`duplicate_excess_rows`:** tổng `occurrences-1`; số dòng vật lý vượt quá một dòng cho mỗi khóa.
- **`rows_in_duplicate_groups`:** tất cả dòng nằm trong các nhóm trùng, bao gồm dòng đại diện.

Ví dụ một khóa có **4 dòng** và một khóa khác có **2 dòng**: có **2 nhóm**, **6 dòng liên quan**, nhưng chỉ có **4 dòng dư**.

`COUNT(DISTINCT payload_hash)` bỏ qua `NULL`, do đó truy vấn cũng đo `missing_hash_rows`; nhiều dòng có hash rỗng **không được kết luận là bản sao giống nhau**. Hai hash khác nhau có thể do khác thứ tự key JSON hoặc trường không liên quan; cần có hợp đồng canonicalization và kiểm tra nội dung nguồn để phân xử.

### 6.4. Vì sao `DISTINCT` và `ROW_NUMBER` không đủ?

```sql
-- Không tự động đồng nghĩa với phát hiện đúng thực thể:
SELECT DISTINCT full_name, phone_e164
FROM raw_customer_profiles;
```

Truy vấn trên có thể **xóa mất hai người cùng tên và cùng điện thoại dùng chung**, trong khi hai bản ghi retry có thể khác thời điểm nạp nên vẫn còn nếu chọn toàn bộ cột.

```sql
-- Chỉ là ví dụ xếp thứ tự theo phiên bản nguồn; không
-- được dùng để quyết định khi version không đáng tin.
ROW_NUMBER() OVER (
    PARTITION BY snapshot_id, tenant_id,
                 source_system, source_customer_id
    ORDER BY source_updated_at DESC NULLS LAST,
             ingest_row_id DESC
)
```

Nếu cùng khóa có **hai payload xung đột cùng source version**, chọn “dòng mới nhất theo giờ nhận” có thể sai vì event đến ngược thứ tự. Phải có **source sequence/version, chứng cứ hoặc quyết định nghiệp vụ** trước khi chọn bản đúng. Dedup một retry xác minh tương đương khác hoàn toàn việc **hợp nhất hai source customer IDs** thành cùng người.

## 7. Bước hai: chuẩn hóa thuộc tính để tạo bằng chứng đối sánh

Entity matching đòi hỏi so thuộc tính khác nguồn. Nhưng các bước chuẩn hóa phải **tôn trọng ý nghĩa**, không làm mất bằng chứng phân biệt.

| Thuộc tính | Có thể chuẩn hóa | Không nên tự suy ra |
|---|---|---|
| Tên | Unicode NFC, bỏ khoảng trắng dư, chuẩn chữ hoa/thường theo contract | Bỏ dấu tiếng Việt rồi coi hai tên chắc chắn là cùng người |
| Điện thoại | Chuyển theo metadata quốc gia sang E.164, kiểm tra số hợp lệ ở mức kế hoạch đánh số phù hợp | Cùng điện thoại nghĩa là cùng người; điện thoại không đổi chủ |
| Email | Chuẩn domain, xử lý case theo chính sách nguồn, xác minh email | Bỏ dấu chấm và phần sau `+` cho **mọi** nhà cung cấp |
| Ngày sinh | Chuyển sang `DATE` theo định dạng nguồn được xác nhận | Cùng ngày sinh bảo đảm cùng người; thiếu DOB là chắc chắn khác |
| Địa chỉ | Chuẩn thành phần, tỉnh/thành, số nhà, phiên bản danh mục địa lý | Địa chỉ giống nhau thì là một người |
| Mã giấy tờ | Xác minh tính hợp pháp, phạm vi và quyền dùng nguồn tin | Chia sẻ hay nối mã nhận dạng nhạy cảm qua tenant không được phép |

### 7.1. Giữ raw và phiên bản chuẩn hóa

Ví dụ `"Nguyễn  Văn  An"` và `"NGUYỄN VĂN AN"` có thể trở thành dạng so sánh gần nhau sau chuẩn hóa Unicode/khoảng trắng/hoa thường. Tuy nhiên, sự giống tên **không đủ để gộp danh tính**.

Nên lưu riêng:

```text
raw.full_name               -- bản gốc
normalized.name_for_match   -- phục vụ tạo ứng viên
normalizer_version          -- phiên bản logic
normalization_warnings      -- ký tự lạ, thiếu dấu, transliteration
source_system, event_time   -- nguồn và thời điểm hiệu lực
```

Không ép các mã ID, số điện thoại, mã bưu điện thành số học nếu số 0 đầu hoặc ký tự mang ý nghĩa. Các giá trị `NULL` phải được coi là **thiếu bằng chứng**, không phải bằng chứng rằng hai giá trị bằng nhau.

### 7.2. Định nghĩa “khớp” theo thời điểm

Cùng một khách hàng có thể đổi số điện thoại, địa chỉ hoặc họ tên. Ngược lại, số điện thoại có thể được nhà mạng cấp lại cho người khác sau một thời gian. Khi liên kết hồ sơ lịch sử, phải xác định:

- Đang so hồ sơ **ở thời điểm cùng kỳ**, hay “đã từng là một người”?
- Bằng chứng `phone_e164` có `valid_from/valid_to` hoặc thời điểm xác minh không?
- Tên và địa chỉ có được cập nhật sau thay đổi hay là snapshot cũ?
- Quyền truy cập giữa tenant có cho phép xem/so thông tin đó không?

Nếu so bản cũ với bản hiện hành mà không xét hiệu lực thời gian, sẽ có cả **false non-match** (người đổi số) và **false match** (số đã chuyển chủ).

## 8. Bước ba: tạo cặp ứng viên (blocking)

### 8.1. Vì sao không so tất cả cặp?

Với `N` bản ghi, số cặp không có thứ tự khi so toàn bộ tập là:

\[
\frac{N(N-1)}{2}
\]

Với **1.000.000 bản ghi**, có khoảng **499.999.500.000 cặp**. Không thể mặc định chạy so chi tiết mọi cặp với mọi nguồn trong mỗi batch.

**Blocking** dùng những tín hiệu rẻ để giảm số cặp, ví dụ:

- Cùng tenant và số điện thoại E.164 **đã xác minh**.
- Cùng tenant, cùng ngày sinh và tên đã chuẩn hóa có độ tương tự đủ cao.
- Cùng mã tổ chức đã được một nguồn đáng tin xác minh.
- Cùng postcode và một phần tên doanh nghiệp, nếu đơn vị quan sát là doanh nghiệp.

Một blocking rule dùng nhiều cột có thể tạo **cặp ứng viên** nhưng không khẳng định chúng match. Có thể dùng **nhiều blocking passes** để tăng recall, sau đó loại cặp trùng bằng khóa cặp chuẩn và đo số cặp còn lại.

### 8.2. SQL tạo ứng viên theo điện thoại đã chuẩn hóa

Đối với ví dụ, cột `phone_e164` được giả định đã được chuẩn hóa/kiểm tra trước; regex dưới đây chỉ xác thực hình thức E.164 đơn giản, **không thay thế xác minh số điện thoại và quyền sử dụng**.

```sql
-- $1 = snapshot_id cố định; chỉ tạo cặp KHÁC nguồn
-- và trong cùng tenant; không liên kết xuyên tenant.
WITH eligible AS (
    SELECT
        snapshot_id,
        tenant_id,
        source_system,
        source_customer_id,
        full_name,
        phone_e164,
        birth_date
    FROM raw_customer_profiles
    WHERE snapshot_id = $1
      AND tenant_id IS NOT NULL
      AND source_system IS NOT NULL
      AND source_customer_id IS NOT NULL
      AND phone_e164 ~ '^\+[1-9][0-9]{7,14}$'
),
unique_source_records AS (
    -- Chỉ được dùng bản ghi đã được giải quyết trùng khóa
    -- ở bước trước; CTE này minh họa yêu cầu dữ liệu sạch.
    SELECT *
    FROM eligible
)
SELECT
    a.tenant_id,
    a.source_system AS left_source,
    a.source_customer_id AS left_source_id,
    b.source_system AS right_source,
    b.source_customer_id AS right_source_id,
    a.phone_e164 AS shared_phone,
    a.full_name AS left_name,
    b.full_name AS right_name,
    a.birth_date AS left_dob,
    b.birth_date AS right_dob
FROM unique_source_records AS a
JOIN unique_source_records AS b
  ON a.snapshot_id = b.snapshot_id
 AND a.tenant_id = b.tenant_id
 AND a.source_system < b.source_system
 AND a.phone_e164 = b.phone_e164;
```

**Giới hạn quan trọng:** CTE tên `unique_source_records` **chưa tự loại duplicate**; mã nguồn phải bảo đảm bảng đầu vào đã kiểm tra và xử lý `duplicate_excess_rows = 0` theo hợp đồng trước khi áp truy vấn, hoặc sử dụng một bảng accepted đã cưỡng chế unique. Nếu không, một hồ sơ CRM nạp hai lần có thể làm **nhân đôi số cặp ứng viên**, khiến metric entity matching sai.

Dạng `a.source_system < b.source_system` tạo một thứ tự cặp nguồn và tránh so chéo hai chiều A/B đối với *hai nguồn khác nhau*. Nó **không** tạo cặp trong cùng nguồn; nếu bài toán bao gồm hai source IDs khác nhau **trong một hệ thống**, cần blocking rule khác và so thứ tự trên **khóa ghép từng dòng**.

Điện thoại giống nhau chỉ là **tín hiệu**. Có thể có người thân dùng chung số, số tổng đài, tài khoản dùng chung hoặc số đã đổi chủ. Không tự kết luận `MATCH` chỉ vì truy vấn trả cặp.

### 8.3. Đừng để bước tạo ứng viên vô hình với metric

Nếu một người thay số và hai hệ thống lưu số cũ/mới khác nhau, blocking theo số điện thoại **bỏ sót** cặp trùng thật. Cần đánh giá **blocking recall** trên tập gold labels đại diện, tách khỏi precision/recall của mô hình phân loại.

Ví dụ chiến lược:

```text
Pass A: cùng validated phone trong cùng tenant
Pass B: cùng DOB + tên gần giống trong cùng tenant
Pass C: cùng mã định danh tổ chức được xác minh (nếu được phép)
                   │
                   ▼
     UNION các cặp với pair_key chuẩn
                   │
                   ▼
         Feature comparison / review
```

Phải quản lý **tỷ lệ bản ghi không có ứng viên**, số cặp phát sinh mỗi pass, cặp trùng giữa pass, mức độ bao phủ các nhóm thiếu thuộc tính và chi phí xử lý. Đừng coi “không có cặp ứng viên” là bằng chứng `NON_MATCH`.

## 9. Bước bốn: so đặc trưng và quyết định cặp

Một cặp ứng viên có thể có các đặc trưng:

| Feature | Ví dụ | Ý nghĩa |
|---|---|---|
| `verified_phone_equal` | Cùng E.164 đã xác minh | Tín hiệu mạnh trong một số bối cảnh, không tuyệt đối |
| `normalized_name_similarity` | Điểm gần giống của tên | Gợi ý; rất dễ trùng ở tên phổ biến |
| `birth_date_equal` | Ngày sinh giống nhau | Tăng bằng chứng khi trường đáng tin |
| `address_overlap` | Thành phần địa chỉ khớp | Gợi ý; nhiều người cùng địa chỉ |
| `known_identifier_conflict` | Hai ID đã được nguồn thẩm quyền xác nhận thuộc người khác nhau | Có thể là ràng buộc phủ quyết theo policy |
| `temporal_consistency` | Số điện thoại có hiệu lực cùng giai đoạn hay không | Hạn chế ghép nhầm do dữ liệu cũ |

### 9.1. Quy tắc quyết định có ba vùng

Ví dụ **để minh họa**, không phải threshold phổ quát:

```text
evidence score >= 0.90:
    HIGH_CONFIDENCE_CANDIDATE → policy gate / review khi rủi ro cao

0.70 <= evidence score < 0.90:
    REVIEW → kiểm chứng bổ sung

evidence score < 0.70:
    LOW_CONFIDENCE → không tự link
```

Các ngưỡng phải hiệu chỉnh bằng **tập nhãn xác minh**, theo nguồn và hậu quả của false merge. Một điểm 0,92 **không tự mang nghĩa 92% xác suất là cùng người** trừ khi mô hình đã được hiệu chuẩn và kiểm chứng như vậy. Nếu có mâu thuẫn từ bằng chứng có thẩm quyền (ví dụ định danh được xác minh cho hai người khác nhau), policy có thể **chặn merge** dù điểm tương tự cao.

### 9.2. SQL xếp hạng ứng viên bằng `pg_trgm` (mở rộng tùy chọn)

PostgreSQL có extension `pg_trgm` để đo mức tương tự văn bản. Để chạy ví dụ này, phải **có quyền và được phép cài extension**; không mặc định môi trường nào cũng có.

```sql
-- Chỉ chạy khi quản trị viên đã duyệt extension:
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Các cặp candidate được tạo trước (bảng/CTE) và
-- đã kiểm tra 1 cặp chỉ xuất hiện 1 lần.
SELECT
    c.tenant_id,
    c.left_source,
    c.left_source_id,
    c.right_source,
    c.right_source_id,
    SIMILARITY(
        LOWER(BTRIM(c.left_name)),
        LOWER(BTRIM(c.right_name))
    ) AS name_similarity,
    CASE
        WHEN c.left_dob IS NOT NULL
         AND c.right_dob IS NOT NULL
         AND c.left_dob = c.right_dob
        THEN TRUE ELSE FALSE
    END AS same_known_birth_date
FROM dq_entity_candidate_pair AS c
WHERE c.snapshot_id = $1
  AND c.left_name IS NOT NULL
  AND c.right_name IS NOT NULL;
```

`dq_entity_candidate_pair` là **bảng ứng viên đã materialize** từ các blocking passes, với các trường được chọn ở mục 8.2 và `snapshot_id`; nó không được tạo bởi đoạn `CREATE TABLE` này. Trong production, bổ sung pair key ổn định, `blocking_rule_version` và chứng cứ về nguồn từng đặc trưng.

`SIMILARITY` **không xử lý đầy đủ mọi khác biệt tiếng Việt** (dấu, viết tắt, đảo thứ tự tên, chuyển tự) và không chứng minh cùng thực thể. `LOWER` cũng không giải quyết hết Unicode normalization. Cần bộ test tiếng Việt và quy tắc chuẩn hóa đã được kiểm chứng trước khi dùng điểm để đưa ra quyết định.

## 10. Đánh giá matching: không dùng mỗi accuracy

### 10.1. Các kết quả cặp

Với một tập **cặp đã được người đánh giá xác minh**:

| | Thực tế MATCH | Thực tế NON_MATCH |
|---|---:|---:|
| Dự đoán MATCH | **TP**: match đúng | **FP**: ghép nhầm |
| Dự đoán NON_MATCH | **FN**: bỏ sót liên kết | **TN**: không ghép đúng |

Các chỉ số:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
F_1=\frac{2 \times \mathrm{Precision} \times \mathrm{Recall}}{\mathrm{Precision}+\mathrm{Recall}}
\]

Precision nói: **trong những cặp được dự đoán match, có bao nhiêu cặp thật sự match?** Recall nói: **trong những cặp match thật, tìm được bao nhiêu cặp?**

Trong hệ thống thực tế, tỷ lệ cặp **NON_MATCH rất lớn**; chỉ số accuracy tổng thể có thể rất cao ngay cả khi mô hình không tìm ra một cặp match nào. Với bài toán ghép danh tính rủi ro cao, cần xem **FP/false merge**, precision và các mẫu sai theo nhóm; với hệ thống phát hiện gian lận hoặc tổng hợp khách hàng, missed links cũng có chi phí đáng kể.

### 10.2. Ví dụ số có tính cả blocking

Giả sử có **120 cặp MATCH thật** trên toàn tập đã được đánh giá bằng phương pháp gán nhãn phù hợp. Blocking chỉ đưa **100 trong 120 cặp đó** vào danh sách ứng viên; 20 cặp MATCH thật bị bỏ qua trước khi chấm điểm.

Trong **1.000 cặp ứng viên đã có nhãn** gồm 100 cặp MATCH và 900 NON_MATCH, bộ phân loại cho:

| Kết quả trên candidate pairs | Số cặp |
|---|---:|
| TP | 72 |
| FP | 18 |
| FN (trong ứng viên) | 28 |
| TN | 882 |
| **Tổng** | **1.000** |

Tính toán:

```text
Precision trong candidate pool
  = 72 / (72 + 18) = 80%

Classifier recall trong candidate pool
  = 72 / (72 + 28) = 72%

F1 trong candidate pool
  = 2 × 0,80 × 0,72 / (0,80 + 0,72)
  ≈ 75,79%

Blocking recall
  = 100 / 120 ≈ 83,33%

End-to-end recall (trên tất cả match thật)
  = 72 / 120 = 60%

Tổng missed matches:
  28 bị phân loại NON_MATCH trong candidate pool
  + 20 không được blocking tạo ra
  = 48
```

Điểm quan trọng: **Classifier recall 72%** không có nghĩa **end-to-end recall 72%**. Mô hình **không thể phân loại** những cặp không bao giờ được đưa tới nó. Khi blocking quá chặt, việc cải thiện bộ chấm điểm có thể không cải thiện kết quả cuối.

Ví dụ này giả định 120 cặp MATCH thật được xác định bằng **mẫu đánh giá/gold set phù hợp**. Trong hệ thống rất lớn, không thể mặc định biết chính xác toàn bộ MATCH thật; cần đánh giá blocking bằng tập kiểm chứng đủ đa dạng, lấy mẫu có thiết kế và ghi rõ mức bất định. Không suy rộng precision/recall của mẫu đánh giá thuận tiện thành toàn hệ thống.

### 10.3. SQL tính confusion matrix từ nhãn đã phân xử

Giả sử có hai bảng **dự đoán** và **nhãn cuối cùng**:

```text
dq_pair_prediction(
    evaluation_id, pair_id, predicted_label
)
dq_pair_gold_label(
    evaluation_id, pair_id, gold_label
)

predicted_label ∈ {MATCH, NON_MATCH, REVIEW}
gold_label ∈ {MATCH, NON_MATCH, UNDECIDABLE}
```

Đánh giá những cặp **đã có kết luận phân xử** và dự đoán nhị phân:

```sql
WITH labeled AS (
    SELECT
        p.pair_id,
        p.predicted_label,
        g.gold_label
    FROM dq_pair_prediction AS p
    JOIN dq_pair_gold_label AS g
      ON g.evaluation_id = p.evaluation_id
     AND g.pair_id = p.pair_id
    WHERE p.evaluation_id = $1
      AND p.predicted_label IN ('MATCH','NON_MATCH')
      AND g.gold_label IN ('MATCH','NON_MATCH')
)
SELECT
    COUNT(*) FILTER (
        WHERE predicted_label = 'MATCH'
          AND gold_label = 'MATCH'
    ) AS tp,
    COUNT(*) FILTER (
        WHERE predicted_label = 'MATCH'
          AND gold_label = 'NON_MATCH'
    ) AS fp,
    COUNT(*) FILTER (
        WHERE predicted_label = 'NON_MATCH'
          AND gold_label = 'MATCH'
    ) AS fn,
    COUNT(*) FILTER (
        WHERE predicted_label = 'NON_MATCH'
          AND gold_label = 'NON_MATCH'
    ) AS tn,
    COUNT(*) AS assessed_binary_pairs
FROM labeled;
```

**Cần công bố riêng** số cặp `REVIEW`, `UNDECIDABLE`, chưa có gold label và cặp bị bỏ qua ở blocking. Nếu chỉ tính trên những cặp model tự tin/đã được người kiểm tra chấp nhận, chỉ số có thể **thiên lệch nghiêm trọng**. Nên đo review coverage, nhãn chưa kết luận và kiểm tra gold labels có đủ đại diện cho các nhóm/nguồn.

Ngoài ra, luôn kiểm tra `(evaluation_id,pair_id)` **duy nhất** ở cả hai bảng; JOIN hai-nhiều có thể nhân đôi thống kê.

## 11. Rủi ro khi chuyển từ cặp match sang nhóm thực thể

Một mô hình trả về **cặp tương tự**; nhưng bước entity resolution thường cần một tập **entity clusters**.

Giả sử:

```text
A giống B: MATCH
B giống C: MATCH
A khác C: có bằng chứng mạnh là hai người khác nhau
```

Nếu dùng **connected components** trên đồ thị và coi mọi cạnh `MATCH` đều chắc chắn đúng, A, B, C sẽ bị gộp chung một entity. Đó là **lỗi lan truyền liên kết (transitive false merge)**: một cạnh sai có thể làm nhiễm cả nhóm.

### 11.1. Ràng buộc cần trước khi tạo cluster

- Các hồ sơ phải thuộc **phạm vi liên kết được phép** (tenant, tổ chức, loại thực thể, mục đích xử lý).
- Không được gộp khi có **cannot-link constraint** đáng tin, chẳng hạn hai định danh đã được chủ sở hữu xác minh là hai người khác nhau.
- Một source record hiện hành chỉ nên thuộc **một entity cluster theo từng phiên bản quyết định**, trừ khi mô hình đặc biệt cho phép nhiều quan hệ có nhãn khác nhau.
- Cluster cần kiểm tra **tương thích trong nhóm**, không chỉ từng cạnh lẻ; lưu nguồn của các quyết định và mức tin cậy.
- **Không coi phân biệt email/điện thoại là tuyệt đối**: một người có thể có nhiều email; nhiều người cũng có thể dùng chung một email.
- Những cluster lớn hoặc bất thường, hoặc có conflicting verified identifiers, phải được đưa vào `REVIEW/BLOCK`.

### 11.2. Survivorship khác entity matching

**Matching** quyết định các hồ sơ nào có thể cùng thực thể. **Survivorship** chọn giá trị nào sẽ xuất hiện trong hồ sơ chuẩn:

| Trường | Ví dụ nguồn | Quy tắc survivorship cần phê duyệt |
|---|---|---|
| Tên | CRM: Nguyễn Văn An; APP: Nguyen Van An | Ưu tiên tên đã xác minh từ nguồn có thẩm quyền hoặc giữ nhiều alias |
| Điện thoại | CRM số cũ; APP số mới | Dùng hiệu lực và trạng thái xác minh, không lấy timestamp lớn nhất tùy tiện |
| Địa chỉ | ERP: địa chỉ thanh toán; APP: địa chỉ giao | Không ép hai loại địa chỉ vào một trường |
| Ngày sinh | Hai nguồn mâu thuẫn | Tạm giữ xung đột, phân xử có bằng chứng; không chọn theo majority |

**Không cập nhật đè raw.** Bảng golden entity phải lưu **source lineage**, version của rule, nguồn thắng theo từng trường và lịch sử quyết định. Khi có bằng chứng mới, một quyết định merge có thể cần **split** và tái tính consumer downstream.

## 12. Java 17+: tách kiểm tra trùng khóa và đánh giá cặp

Ví dụ Java sau minh họa **hai thao tác khác nhau**. Đầu tiên, đếm trùng source key trong một snapshot. Sau đó, đánh giá một cặp **khác nguồn, cùng tenant** bằng các thuộc tính đã được chuẩn hóa. Điểm số chỉ phục vụ **triage/review**, không tự động merge.

```java
import java.time.LocalDate;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

public final class DuplicateVsEntityMatch {
    private static final Pattern SIMPLE_E164 =
        Pattern.compile("\\+[1-9][0-9]{7,14}");

    public record Profile(
        String snapshot,
        String tenant,
        String source,
        String sourceCustomerId,
        String fullName,
        String phoneE164,
        LocalDate birthDate
    ) {}

    public record SourceKey(
        String snapshot,
        String tenant,
        String source,
        String sourceCustomerId
    ) {}

    public record DuplicateMetrics(
        int eligibleRows,
        int invalidKeyRows,
        int duplicateGroups,
        int duplicateExcessRows
    ) {}

    public enum PairStatus {
        NOT_ELIGIBLE, LOW_EVIDENCE, REVIEW, HIGH_CONFIDENCE_REVIEW
    }

    public record PairEvidence(
        PairStatus status,
        int score,
        boolean verifiedPhoneEquals,
        boolean normalizedNameEquals,
        boolean knownBirthDateEquals
    ) {}

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    public static DuplicateMetrics detectSourceDuplicates(
            List<Profile> rows) {
        if (rows == null)
            throw new IllegalArgumentException("Missing rows");

        Map<SourceKey, Integer> counts = new HashMap<>();
        int invalid = 0;
        for (Profile r : rows) {
            if (r == null || blank(r.snapshot())
                    || blank(r.tenant()) || blank(r.source())
                    || blank(r.sourceCustomerId())) {
                invalid++;
                continue;
            }
            SourceKey key = new SourceKey(
                r.snapshot(), r.tenant(), r.source(),
                r.sourceCustomerId()
            );
            counts.merge(key, 1, Integer::sum);
        }

        int groups = 0;
        int excess = 0;
        for (int count : counts.values()) {
            if (count > 1) {
                groups++;
                excess += count - 1;
            }
        }
        return new DuplicateMetrics(
            rows.size() - invalid, invalid, groups, excess
        );
    }

    // Demo: chuẩn hóa nhẹ cho mục đích SO SÁNH.
    // Không tự xóa dấu tiếng Việt, không thay tên raw.
    private static String normalizedName(String raw) {
        if (blank(raw)) return null;
        return raw.trim().replaceAll("\\s+", " ")
            .toLowerCase(Locale.ROOT);
    }

    private static boolean validPhone(String phone) {
        return phone != null
            && SIMPLE_E164.matcher(phone).matches();
    }

    public static PairEvidence compareForReview(
            Profile a, Profile b) {
        if (a == null || b == null || blank(a.tenant())
                || !a.tenant().equals(b.tenant())
                || blank(a.source()) || blank(b.source())
                || a.source().equals(b.source())
                || blank(a.sourceCustomerId())
                || blank(b.sourceCustomerId())) {
            return new PairEvidence(
                PairStatus.NOT_ELIGIBLE, 0, false, false, false
            );
        }

        boolean samePhone = validPhone(a.phoneE164())
            && validPhone(b.phoneE164())
            && a.phoneE164().equals(b.phoneE164());

        String nameA = normalizedName(a.fullName());
        String nameB = normalizedName(b.fullName());
        boolean sameName = nameA != null
            && nameA.equals(nameB);

        boolean sameDob = a.birthDate() != null
            && a.birthDate().equals(b.birthDate());

        // Điểm minh họa để xếp hàng REVIEW, KHÔNG
        // phải xác suất match, không được tự merge.
        int score = (samePhone ? 60 : 0)
                  + (sameName  ? 25 : 0)
                  + (sameDob   ? 15 : 0);

        PairStatus status = score >= 85
            ? PairStatus.HIGH_CONFIDENCE_REVIEW
            : score >= 60
              ? PairStatus.REVIEW
              : PairStatus.LOW_EVIDENCE;

        return new PairEvidence(
            status, score, samePhone, sameName, sameDob
        );
    }

    public static void main(String[] args) {
        Profile crm = new Profile(
            "S1", "T1", "CRM", "C-101",
            "Nguyễn Văn An", "+84901234567",
            LocalDate.of(1990, 5, 12)
        );
        Profile crmRetry = crm;
        Profile app = new Profile(
            "S1", "T1", "APP", "A-900",
            "Nguyễn Văn An", "+84901234567",
            LocalDate.of(1990, 5, 12)
        );
        Profile differentTenant = new Profile(
            "S1", "T2", "APP", "A-901",
            "Nguyễn Văn An", "+84901234567",
            LocalDate.of(1990, 5, 12)
        );

        System.out.println(detectSourceDuplicates(
            List.of(crm, crmRetry, app)
        ));
        // eligibleRows=3, duplicateGroups=1,
        // duplicateExcessRows=1

        System.out.println(compareForReview(crm, app));
        // HIGH_CONFIDENCE_REVIEW, score=100
        System.out.println(
            compareForReview(crm, differentTenant).status()
        );
        // NOT_ELIGIBLE: khác tenant, không tự link
    }
}
```

**Điều kiện và giới hạn:**

- `SourceKey` gồm **snapshot, tenant, source và source ID**, vì vậy hai hồ sơ ở CRM/APP không bị coi là duplicate của nhau. Trùng source key trong snapshot chỉ là **tín hiệu lỗi theo grain**, chưa đủ quyết định dòng nào giữ.
- `SIMPLE_E164` chỉ kiểm tra hình thức, không xác minh số đang thuộc về ai hoặc còn hiệu lực không. Biến `samePhone` trong ví dụ là so **giá trị đã qua validator**, không phải bằng chứng pháp lý chủ thuê bao.
- Hàm `normalizedName` chỉ chuẩn hóa khoảng trắng ASCII và hoa/thường; thực tế cần Unicode normalization, alias/transliteration có version và kiểm thử tiếng Việt. Code không tự xóa dấu để tránh đồng nhất hai tên sai.
- Điểm `60/25/15` **tự chọn để minh họa**, không được triển khai production như một mô hình được hiệu chuẩn; ngưỡng không có ý nghĩa xác suất.
- Hai hồ sơ khác source/tenant hay thiếu đặc trưng không mặc nhiên là `NON_MATCH` về mặt thế giới thực; `NOT_ELIGIBLE/LOW_EVIDENCE` thể hiện **chưa đủ bằng chứng và chính sách không cho liên kết**.
- Trước khi matching, các source records phải được xác minh unique, và trong thực tế cần thêm **ngày hiệu lực, độ tin cậy của nguồn, conflicting identifiers, human review, audit và các cổng bảo mật**.

## 13. Quản trị quyết định match, merge và split

### 13.1. Lưu quyết định ở mức cặp

Một thiết kế audit đơn giản:

```text
dq_match_decision(
    decision_id,
    snapshot_id,
    tenant_id,
    left_source, left_source_id,
    right_source, right_source_id,
    decision,                 -- MATCH/NON_MATCH/REVIEW/UNDECIDABLE
    decision_method,          -- RULE/MODEL/HUMAN
    score, model_version, blocking_version,
    evidence_ref, reviewer_id,
    decided_at, supersedes_decision_id
)
```

Mỗi cặp cần có **pair key chuẩn, không phụ thuộc chiều A/B**. Khi có nhiều blocking passes, cặp `(A,B)` chỉ được lưu một lần trong cùng evaluation/version. Đừng ghép các thành phần khóa bằng chuỗi không escape, vì có thể va chạm; dùng kiểu cấu trúc/tuple với giới hạn namespace rõ ràng.

Các quyết định phải được **phiên bản hóa**. Khi model/rule mới cho kết quả khác, tạo quyết định mới hoặc trạng thái `SUPERSEDED` có lineage, **không sửa đè audit cũ**.

### 13.2. Gắn source record vào global entity ID

Một mô hình mapping có thể là:

```text
entity_link_history(
    tenant_id,
    source_system,
    source_entity_id,
    global_entity_id,
    valid_from,
    valid_to,
    decision_id,
    link_status
)
```

Phải kiểm tra trong cùng namespace, **một source record hiện hành không đồng thời trỏ đến hai global entity IDs** nếu hợp đồng chỉ cho một liên kết. Sự thay đổi do merge/split cần **validity range không chồng lấn**, timestamp và bằng chứng.

**Global entity ID không nhất thiết được lấy từ tên/phone.** Nên cấp một mã surrogate ổn định dưới chính sách quản trị. Nếu hai entity bị merge, phải xác định một ID đại diện hoặc alias có version; nếu split lại, phải có quy trình khôi phục mà không làm mất liên kết lịch sử.

### 13.3. Merge/split và tác động downstream

Khi link sai hai khách hàng A/B:

- Doanh thu, hạn mức, hồ sơ hỗ trợ, dữ liệu cá nhân, chiến dịch marketing có thể bị trộn.
- Một hệ thống kiểm soát quyền có thể cho người A nhìn dữ liệu người B nếu tin global ID là cùng người.
- Dữ liệu train ML có thể bị **rò rỉ nhãn** hoặc trùng thực thể giữa train/test.

Do đó, **false merge phải được ưu tiên điều tra**. Với consumer nhạy cảm, có thể phải **BLOCK tự động merge**, chỉ công bố `POSSIBLE_MATCH` chờ xác minh. Khi split, cần tái tạo link history, restatement của fact và kiểm tra thông tin đã lan truyền sang consumer nào.

**Quyền riêng tư và phân quyền** phải được thiết kế từ đầu: chỉ dùng thuộc tính cần thiết và được phép, hạn chế sao chép PII vào log, bảo vệ evidence refs, hạn chế cross-tenant matching, quản lý retention và kiểm tra truy cập đối với golden profiles. Hash email/phone đơn giản **không đồng nghĩa ẩn danh an toàn** nếu giá trị có không gian nhỏ, dễ dò hoặc chia sẻ sai mục đích.

## 14. Các chỉ số quản trị chất lượng theo từng bước

### 14.1. Source dedup metrics

| Metric | Công thức/ý nghĩa |
|---|---|
| `invalid_source_key_rows` | Dòng không đủ khóa nguồn theo hợp đồng |
| `duplicate_source_key_groups` | Số nhóm khóa có nhiều hơn một dòng |
| `duplicate_excess_rows` | Tổng `occurrences-1` trên nhóm trùng |
| `conflicting_duplicate_groups` | Nhóm cùng khóa có payload không tương thích |
| `dedup_accepted_rows` | Dòng được giữ sau chính sách dedup |
| `dedup_quarantine_rows` | Dòng cần xử lý, không xóa âm thầm |
| `source_to_accepted_key_mismatch` | Khóa mất, thừa hoặc nhân bản |

### 14.2. Entity matching metrics

| Metric | Công thức/ý nghĩa |
|---|---|
| `candidate_pairs` | Số cặp được blocking tạo, đã unique theo pair key |
| `candidate_reduction_ratio` | 1 − candidate pairs / eligible all-pairs |
| `blocking_recall` | MATCH thật có trong candidate pool / MATCH thật của tập kiểm chứng |
| `pair_precision` | `TP/(TP+FP)` trên tập đã gán nhãn thích hợp |
| `pair_recall` | `TP/(TP+FN)` trong phạm vi đánh giá đã nêu |
| `end_to_end_recall` | MATCH thật phát hiện / toàn bộ MATCH thật theo gold set |
| `false_merge_count` | Cặp/cluster thực thể khác nhau bị ghép |
| `missed_link_count` | Liên kết thật bị bỏ sót |
| `review_pending_pairs` | Cặp chưa đủ bằng chứng hoặc đang chờ phân xử |
| `undecidable_pairs` | Cặp đã xem nhưng không có bằng chứng kết luận |
| `conflicted_clusters` | Nhóm có ràng buộc cannot-link hoặc thuộc tính đã xác minh mâu thuẫn |
| `entity_count_change` | Thay đổi số entity sau merge/split; phải có giải thích |
| `merge_reversal_count` | Số quyết định merge phải hoàn tác, theo thời gian và nguồn |

Không cộng `candidate_pairs` với `duplicate_excess_rows` thành một tỷ lệ chung: hai con số thuộc **hai đơn vị quan sát khác nhau**. Một dòng dữ liệu có thể tham gia nhiều cặp candidate, và một cặp bị loại có thể không làm giảm số dòng lưu.

### 14.3. Quality gate minh họa

| Bối cảnh | Gate | Quyết định |
|---|---|---|
| Nạp fact thanh toán | Khóa event unique, không xung đột payload, đối soát tiền | **BLOCK/quarantine** nếu chưa giải quyết |
| Xây golden customer | Link không vi phạm tenant/cannot-link, có bằng chứng đủ mạnh | **REVIEW/BLOCK** tự động merge khi rủi ro cao |
| Dashboard phân tích thử nghiệm | Có thể giữ cặp `POSSIBLE_MATCH` chưa merge | **WARN** và công bố mức bao phủ/độ bất định |
| Chạy model/rule mới | Golden test, blocking recall và false merge không xuống cấp quá ngưỡng duyệt | **Shadow run** trước khi phát hành |
| Sự cố model gộp sai cluster | Tập khách ảnh hưởng đã khoanh và có kế hoạch split/restate | **BLOCK** consumer nhạy cảm, xử lý và thông báo theo policy |

Các ngưỡng phải do **chủ nghiệp vụ và consumer** phê duyệt; không có một ngưỡng precision/recall “đạt chuẩn” cho mọi bài toán. Với bài toán có hậu quả bảo mật hay tài chính, **một false merge quan trọng** có thể nghiêm trọng hơn nhiều matched pairs đúng.

## 15. Kiểm soát chất lượng, monitoring và vòng đời sự cố

Một pipeline entity matching đáng tin nên có các giai đoạn:

1. **Profiling nguồn:** số dòng, thiếu ID, thiếu phone/email, độ dài tên, phân bố tenant/source, source version và tần suất cập nhật.
2. **Dedup trước matching:** kiểm tra khóa ghép, retry/idempotency, payload conflict; giữ raw và quarantine. Tránh cùng một hồ sơ nạp hai lần làm nhân candidate pairs.
3. **Blocking có phiên bản:** theo dõi số cặp, lý do đưa cặp vào, tỷ lệ candidate/no-candidate và độ bao phủ nhóm.
4. **Đánh giá evidence:** ghi feature values đã được phép, chất lượng/hiệu lực, model version, score và các ràng buộc phủ quyết.
5. **Review/adjudication:** quy trình đánh giá độc lập cho cặp rủi ro cao, nhãn `MATCH/NON_MATCH/UNDECIDABLE` và bằng chứng có kiểm toán.
6. **Entity clustering:** kiểm tra tính nhất quán toàn cluster, source-link uniqueness, cannot-link và giới hạn kích thước cluster bất thường.
7. **Survivorship và publication:** giữ raw, ghi lineage từng trường, publish golden ID theo snapshot, kiểm tra quyền và mục đích sử dụng.
8. **Đối soát đầu-cuối:** không làm mất bản ghi nguồn, không nhân doanh thu, không tự merge trên fact; phân biệt entity count giảm do merge hợp lệ với mất dòng.
9. **Theo dõi drift:** precision/recall theo nhóm, false merges, phân bố score, thay đổi blocking size sau deploy, tần suất split/reversal.
10. **Sửa/khôi phục:** khi phát hiện false merge, đóng băng kết quả ảnh hưởng, lập quyết định split có version, restate downstream và kiểm tra lại.

Ví dụ sau một bản phát hành, `matched_pairs` tăng 30% và số golden entities giảm 20%. Điều này có thể do cải thiện nhận diện thật, hoặc do **merge nhầm diện rộng**. Đừng coi số merge nhiều là KPI thành công. Cần kiểm tra bằng chứng, error rates và hậu quả theo nhóm nguồn/tenant.

Khi dùng `source_updated_at` và lịch sử bản ghi, phải tránh áp luật matching mới lên snapshot cũ rồi công bố thay đổi lịch sử **không có dấu vết**. Một thay đổi quyết định identity có thể yêu cầu consumer tái tính các báo cáo, thậm chí kiểm tra lại quyền truy cập.

## 16. Bài thực hành có đáp án

### 16.1. Bài tập A — Phân biệt loại vấn đề

Một snapshot khách hàng có các dòng:

| Dòng | Tenant | Nguồn | Source ID | Tên | Phone |
|---|---|---|---|---|---|
| A | T1 | CRM | C-1 | Trần Thị Mai | `+84911111111` |
| B | T1 | CRM | C-1 | Trần Thị Mai | `+84911111111` |
| C | T1 | APP | A-8 | Trần Thị Mai | `+84911111111` |
| D | T1 | APP | A-9 | Trần Thị Mai | `+84922222222` |
| E | T2 | CRM | C-1 | Trần Thị Mai | `+84911111111` |

Giả định một dòng hiện hành cho mỗi `(snapshot,tenant,source,source_id)`. Trả lời:

1. Cặp nào là **trùng khóa nguồn**? Có bao nhiêu nhóm trùng và dòng dư?
2. Cặp nào là **ứng viên entity matching liên nguồn**?
3. Có được tự gộp D với A chỉ vì cùng tên? Có được tự gộp E với A vì trùng mọi thứ trừ tenant?
4. Nếu B có số tiền tích lũy khác A, có được `DISTINCT` để giữ đại một dòng không?
5. Sau khi liên kết A và C, có phải xóa C khỏi bảng raw không?

**Đáp án A:**

1. **A/B** có cùng tenant, nguồn và source ID trong một snapshot → **1 nhóm trùng**, **1 dòng dư**. Phải xem payload/sự kiện retry trước khi loại.
2. **A/C** là ứng viên liên nguồn mạnh hơn vì trùng phone và tên trong T1; nhưng vẫn cần kiểm chứng theo policy. D cũng có thể được xét trong pass tên + bằng chứng khác, không tự match.
3. **Không** tự gộp D với A: tên có thể trùng người khác hoặc số đã đổi, cần bằng chứng bổ sung. **Không** gộp xuyên tenant T2 với T1 nếu policy không cho phép.
4. **Không.** Cùng khóa nhưng giá trị xung đột cần giải quyết bằng source version/chứng cứ, không lấy bản ghi bất kỳ.
5. **Không.** Giữ raw A và C với source lineage; global entity ID là **lớp liên kết**, không phải lý do xóa bản ghi gốc.

### 16.2. Bài tập B — Confusion matrix và blocking

Trong một tập kiểm chứng, có **120 cặp MATCH thật**. Blocking tạo được **100** trong số đó và tổng cộng **1.000 cặp ứng viên được gán nhãn**, gồm 100 MATCH, 900 NON_MATCH. Bộ phân loại dự đoán MATCH cho 90 cặp: 72 dự đoán đúng, 18 dự đoán sai. Trong candidate pool, 28 cặp MATCH thật còn lại bị dự đoán NON_MATCH.

Yêu cầu:

1. Tính `TP, FP, FN, TN` trong candidate pool.
2. Tính precision, recall, F1 **của bộ phân loại trên candidate pool**.
3. Tính blocking recall và end-to-end recall.
4. Nêu nguy cơ nếu đội ngũ chỉ báo recall 72% mà không xem blocking.
5. Trong hệ thống tài chính, tại sao precision và false merge có thể quan trọng hơn số cặp link được?

**Đáp án B:**

```text
TP = 72
FP = 18
FN (candidate pool) = 28
TN = 900 - 18 = 882

Precision = 72/(72+18) = 80%
Classifier recall = 72/(72+28) = 72%
F1 ≈ 75,79%

Blocking recall = 100/120 ≈ 83,33%
End-to-end recall = 72/120 = 60%

Bỏ sót trong candidate pool = 28
Bỏ sót ở blocking       = 20
Bỏ sót end-to-end       = 48
```

Nếu không đo blocking, đội ngũ dễ **đánh giá quá cao** khả năng tìm đúng mọi cặp thực thể. Trong nghiệp vụ nhạy cảm, ghép nhầm có thể trộn dữ liệu tài chính và quyền truy cập; cần giới hạn false merge, kiểm chứng độc lập và khả năng split/rollback.

### 16.3. Bài tập C — Thiết kế pipeline an toàn

Giả sử nguồn CRM có 500.000 hồ sơ và APP có 700.000 hồ sơ. Một chiến lược thử nghiệm đưa ra 200.000 candidate pairs theo phone. Sau deploy, lượng candidate pairs tăng gấp ba nhưng số source records không đổi.

Hãy đề xuất các bước điều tra:

1. Kiểm tra trùng khóa nguồn trước và sau deploy, số dòng accepted, số payload conflict.
2. Kiểm tra thay đổi normalizer phone, thiếu số, số giả, số dùng chung và phiên bản blocking rule.
3. Đo phân bố **số ứng viên trên mỗi phone/record**, phát hiện một số phone phổ biến tạo nhiều cặp.
4. Xác nhận `candidate pair key` loại cặp trùng từ nhiều blocking passes, không sinh lại cùng cặp theo thứ tự đảo.
5. Đo false merge/recall trên mẫu kiểm chứng theo nguồn và nhóm rủi ro; không coi số candidate tăng là tiến bộ.
6. Kiểm tra không liên kết xuyên tenant, không tự mở rộng mục đích sử dụng PII và không phát hành global ID chưa duyệt.
7. Nếu lỗi có thể ảnh hưởng consumer, dùng **shadow run**, chặn merge tự động, lập incident và khôi phục rule version cũ; giữ audit đầy đủ.

**Kết luận bài tập:** Một chiến lược matching chỉ tốt khi **tìm được các liên kết đúng và tránh liên kết sai với chi phí chấp nhận được**, không phải khi tạo được nhiều cặp hơn.

## 17. Ghi nhớ

**Phát hiện trùng bản ghi** tập trung vào **một bản ghi/sự kiện/version bị lặp trong phạm vi khóa và mức hạt đã định nghĩa**; giải pháp chính là kiểm tra khóa, xác minh payload, idempotency và đối soát source → accepted → fact. **Đối sánh thực thể** tập trung vào **nhiều hồ sơ khác mã có thể cùng một thực thể thật**; cần blocking, bằng chứng thuộc tính, đánh giá cặp, precision/recall, review, clustering, survivorship, audit và cơ chế merge/split. Đừng dùng `DISTINCT` để thay entity resolution, đừng dùng trùng tên/điện thoại làm chứng cứ đủ để merge, và đừng bỏ qua false merges vì accuracy tổng thể trông cao. Chỉ khi **định nghĩa mức hạt rõ ràng, kiểm soát sai lầm ở từng bước và giữ được nguồn gốc quyết định**, pipeline mới có thể sử dụng dữ liệu đã liên kết một cách đáng tin cậy.
