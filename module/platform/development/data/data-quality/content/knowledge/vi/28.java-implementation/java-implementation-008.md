# Phát hiện trùng lặp bằng khóa nghiệp vụ bất biến

## 1. Vì sao khóa nghiệp vụ bất biến là nền tảng để đo tính duy nhất?

Trong **DATA_QUALITY**, dữ liệu được đánh giá theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Khi một API nhận đơn hàng, một CDC connector đồng bộ bản ghi hay một message broker giao lại sự kiện, nguồn có thể xuất hiện nhiều hàng có vẻ “giống nhau”. Tuy nhiên, **giống payload**, **trùng mã sự kiện**, **trùng khóa nghiệp vụ** và **trùng thực thể thật** là bốn khái niệm khác nhau.

Xét các tình huống:

- Broker giao lại event `E16/v1` hai lần: đó là **transport redelivery**; hai lần nhận không tạo hai đơn hàng.
- Source công bố `E07/v1` rồi cập nhật thành `E07/v2`: đó là **revision** của một logical event; cả hai không được đồng thời xuất hiện trong current view.
- Source công bố hai logical events khác nhau `E02` và `E04` nhưng cùng `(tenant=A,order_number=INV-002)`: có **business-key collision** cần phát hiện.
- Hai tenants A và B đều có order `INV-001`: không phải duplicate nếu hợp đồng nói order number chỉ unique **trong một tenant**.
- Hai bản ghi cùng business key nhưng amount khác nhau: phải **giữ bằng chứng và điều tra**, không dùng `DISTINCT` để chọn một hàng rồi xem như dữ liệu đã đúng.

Nếu người lập trình Java chỉ viết `new HashSet<>(rows)` hoặc `Map.put(orderNo,row)`, dữ liệu có thể bị mất **trước khi hệ thống kịp chấm quality**. Ngược lại, `COUNT(*)-COUNT(DISTINCT event_id)` chỉ cho biết một loại transport/revision duplication, **không tự phản ánh uniqueness nghiệp vụ**.

### 1.1. Mục tiêu của bài

Sau bài học, người học có thể:

1. Định nghĩa **khóa nghiệp vụ bất biến** cùng phạm vi unique, thời gian hiệu lực và canonicalization version.
2. Phân biệt **physical receipt**, **source event identity**, **event revision**, **business key**, **entity identity** và **business duplicate**.
3. Xây pipeline Java 17 xử lý **retries**, **source revisions** và **khóa nghiệp vụ trùng** theo đúng thứ tự.
4. Dùng Java `record`, `Map`, `Set`, `Comparator` và immutable collections để phát hiện collision có evidence mà không âm thầm xóa rows.
5. Xây **test fixture có 20 physical receipts →18 event versions →17 current logical events →16 records có business key hợp lệ**, gồm **5 nhóm business-key trùng**.
6. Tính đúng `eligible_n`, `distinct_business_keys_n`, `duplicate_groups_n`, `extra_occurrences_n`, `records_in_duplicate_groups_n`, `invalid_key_n` và các tỷ lệ liên quan.
7. Đối chiếu logic Java với PostgreSQL `ROW_NUMBER`/`GROUP BY` và một kiểm tra uniqueness trên database với đúng scope.
8. Xử lý **business key changes, CDC tombstones, concurrency, race conditions, late updates, quarantine, redrive** và audit.
9. Thiết kế chất lượng release gate, incident runbook, benchmark và test âm tính cho các trường hợp nguy hiểm.

### 1.2. Cấu trúc tư duy đúng

```mermaid
flowchart TD
    A["Physical receipts + source snapshot"]
    B["Validate event identity/version/payload"]
    C["Collapse verified retries only"]
    D["Choose authoritative current revision"]
    E["Verify immutable business-key invariant"]
    F["Canonicalize and validate business keys"]
    G["Group independent current events by business key"]
    H["Unique groups / duplicate groups + evidence"]
    I["DQ metrics, quality gate, quarantine/review"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Điểm mấu chốt là **không nhóm bằng business key quá sớm**. Phải xác định event nào là một lần gửi lại, event nào là revision của cùng source event, rồi mới so **các logical events còn hiệu lực** theo khóa nghiệp vụ.

### 1.3. Một câu hỏi phải trả lời trước khi viết code

“Hai records có cùng order number thì chắc chắn là duplicate không?”

**Chưa chắc.** Bạn cần biết:

- Khóa `order_number` có chỉ unique trong tenant, merchant, source system hay trong một khoảng thời gian?
- Event `UPDATE` có giữ cùng business key của `CREATE` hay làm phát sinh thực thể mới?
- Mã đơn có thể được tái sử dụng khi sang kỳ tài chính/đơn vị kinh doanh mới không?
- Hai sự kiện có thể là **dòng chi tiết của cùng một đơn** thay vì hai records ở **order-header grain** không?
- Normalization có được chủ hệ thống chấp thuận hay chỉ là suy đoán của pipeline?
- Khi thấy collision, hệ thống có bằng chứng đủ để phân biệt **đơn hàng trùng thật** với **sự kiện chồng lấn do tích hợp** không?

Phát hiện cùng key là **tín hiệu chắc chắn có collision theo rule đã định nghĩa**; việc tự động xóa một record cần thêm **chính sách chọn bản có thẩm quyền** và thường là một bước review riêng.

## 2. Mô hình định danh: bốn tầng không được trộn lẫn

### 2.1. Physical receipt: một lần được giao

`receipt_id` định danh mỗi lần message/gateway/batch worker **nhận** dữ liệu. Một message có thể được broker giao lại vì crash sau khi ghi dữ liệu nhưng trước ACK, retry network hoặc replay.

```text
receipt_id=r17, event_id=E16, revision=1, order=INV-008
receipt_id=r19, event_id=E16, revision=1, order=INV-008
```

Nếu payload/event identity hợp lệ và giống hệt nhau, hai receipts là **một event version** đã được giao hai lần. Tăng `physical_receipts_n`, tăng `verified_redeliveries_n` nhưng **không tăng current logical event count**.

### 2.2. Source event version: sự kiện logic ở một revision

Ví dụ:

```text
source=SYN_ORDERS tenant=A event_id=E07 revision=1
  order=INV-005 amount=500

source=SYN_ORDERS tenant=A event_id=E07 revision=2
  order=INV-005 amount=550
```

Đây là **hai phiên bản cùng source event**, không phải hai independent business orders. Current authoritative view chọn revision2 **theo source version/commit order được xác nhận**, không dựa vào receipt nào đến sau nếu nguồn có out-of-order delivery.

**Quy tắc bất biến:** nếu business key thực sự immutable, cả v1 và v2 của `E07` phải có cùng normalized business key `(A,INV-005)`. Nếu v2 đổi sang `INV-999`, cần reason `IMMUTABLE_BUSINESS_KEY_CHANGED` hoặc một correction/rekey workflow có authority; không im lặng coi v2 là một order mới.

### 2.3. Business key: thực thể nghiệp vụ theo hợp đồng

Trong ví dụ bài học:

\[
\mathrm{BusinessKey}
=\left(\mathrm{source\_system},
\mathrm{tenant\_id},
\mathrm{normalized\_order\_number}\right).
\]

Các thuộc tính:

- **Stable:** không thay khi sửa amount, status, shipping date, metadata.
- **Scoped:** order number `INV-001` có thể hợp lệ ở A và B.
- **Canonicalized:** trim whitespace và upper-case theo **versioned policy** của nguồn giả.
- **Validated:** missing/blank, format sai hoặc ambiguous normalization không được tự cho vào một nhóm “NULL” chung.
- **Business-grain aware:** ví dụ là order header, không phải order lines hay shipment events.

Nếu contract của công ty nói order ID unique trên **toàn nền tảng, không theo source**, hãy bỏ source khỏi composite key khi đã có một authority mapping; nếu một order có thể tồn tại ở hai source mirrors, thêm `source_system` sẽ **che duplicate liên nguồn**. Không có một composite key đúng cho mọi business domain.

### 2.4. Entity identity: có thể khác business key

Một **customer master entity** có thể được match bằng nhiều hồ sơ, còn `customer_id` có thể đổi khi merge. Một **invoice** có thể có natural key theo company, fiscal year và invoice sequence. Một mã do hệ thống tạo nhưng được tái sử dụng có thể chỉ unique theo effective dates.

| Tầng | Khóa minh họa | Đếm cái gì? |
|---|---|---|
| Physical | `receipt_id` | Lần nhận message. |
| Event version | `(source,tenant,event_id,revision)` | Versioned source events. |
| Logical event | `(source,tenant,event_id)` và authoritative current revision. | Events còn hiệu lực. |
| Business key | `(source,tenant,canonical_order_number)` | Các order headers có cùng business identifier. |
| Golden entity | `approved_entity_id` sau reconciliation. | Thực thể doanh nghiệp đã được xác minh. |

**Không dùng “bảng có một primary key tự tăng” để khẳng định nghiệp vụ không trùng.** Database surrogate primary key bảo vệ row identity, còn uniqueness nghiệp vụ thường đòi **unique business constraint** đúng grain.

### 2.5. Khóa bất biến không phải payload bất biến

Amount có thể đổi hợp lệ từ500 sang550 trên revision mới. Nếu dùng `(order_number,amount)` làm uniqueness key, hệ thống sẽ:

1. Coi E07/v1 và E07/v2 là hai order khác nhau chỉ vì amount đổi.
2. Bỏ lỡ duplicate order cùng number nhưng amount khác.
3. Tạo “identity churn” khi currency, item count hoặc address thay đổi.

Do đó **không đưa các trường có thể cập nhật vào immutable key** trừ khi business contract nói đó là một thành phần định danh thực sự.

### 2.6. Khóa NULL, khóa rỗng và normalization

Ví dụ:

```text
"INV-004"  → "INV-004"
" inv-004 " → "INV-004"
NULL       → INVALID_MISSING_BUSINESS_KEY
"   "      → INVALID_BLANK_BUSINESS_KEY
"INV 004"  → INVALID_FORMAT (theo policy chỉ [A-Z0-9-]+)
```

Các phép biến đổi có rủi ro:

- `toUpperCase()` không truyền locale có thể phụ thuộc môi trường; dùng `Locale.ROOT` nếu contract case-insensitive độc lập locale.
- Unicode normalization (NFC/NFKC) có thể gộp chuỗi khác nhau nếu policy chưa chấp thuận.
- Bỏ dấu tiếng Việt/transliteration có thể làm sụp hai mã không tương đương.
- Dùng `strip()` thay `trim()` ảnh hưởng danh mục Unicode whitespace; phải kiểm test.
- `NULL` không được tự biến thành literal string `"null"` hoặc một business key chung.
- Source IDs nhạy cảm có thể được lưu bằng keyed digest cho monitoring, nhưng digest không tự thay equality proof nếu có collisions hoặc đổi salt.

**Version hóa `normalization_rule_version` và kiểm collision qua nhiều source snapshots trước khi rollout.**

### 2.7. Khóa do người dùng được sửa thì làm sao?

Nếu một “mã đơn” có thể được sửa, nó **không phải immutable key** theo nghĩa được sử dụng trong bài. Có thể cần:

1. Source-authoritative surrogate stable ID như `order_uuid`.
2. A separate alias/rekey history table `old_key,new_key,effective_from,approved_by`.
3. Domain-specific composite key và valid-time constraints.
4. Manual entity-resolution workflow thay vì tự collapse keys.

Gọi một trường mutable là “immutable” trong Java không làm dữ liệu nghiệp vụ bất biến. Java `record` giúp tránh thay field trong object, nhưng **không bảo đảm source không phát hành version mới với key khác**; cần kiểm rule qua revisions và cả database.

## 3. Đúng thứ tự: retry → revision → business duplicate

### 3.1. Bước 1 — xác minh và gộp exact redeliveries

Nhóm theo:

```text
(source_system,tenant_id,event_id,event_revision)
```

Trong cùng nhóm, nếu payload fields **giống** theo contract:

- Giữ một canonical representative (thường earliest valid source/ingestion commit).
- Đếm surplus receipts là `verified_redeliveries_n`.
- Giữ mọi `receipt_id` trong audit.

Nếu payload khác cho cùng event version:

- **Không chọn bản cuối**.
- Ghi `EVENT_VERSION_PAYLOAD_CONFLICT`.
- Quarantine/hold affected scope, tìm source revision authority.

Không dùng `amount.equals` của `BigDecimal` một cách mù khi contract coi `500.0` và `500.00` bằng nhau: trong Java `BigDecimal.equals` còn so scale. Cần định nghĩa **payload semantic equality** theo schema; ví dụ minh họa dùng `BigDecimal.valueOf(long)` với cùng scale cho các exact retries.

### 3.2. Bước 2 — chọn authoritative current event revision

Sau khi xác minh từng revision, nhóm theo:

```text
(source_system,tenant_id,event_id)
```

Chọn revision current theo **source revision number, CDC LSN hoặc authoritative commit ordering**. Các revisions cũ vẫn ở historical ledger. Khi chọn:

- Kiểm version monotonic và conflict.
- Kiểm immutable business key across revisions.
- Kiểm tombstone/deletes và effective-time semantics nếu có.
- Không mặc định `MAX(ingested_at)` là revision mới nhất.

Nếu source phát E07/v2 và E07/v1 được giao lại sau v2, current vẫn là **v2**. Nếu `order_number` bất ngờ đổi giữa v1 và v2, đó là **business key integrity violation**, không được tách thành hai current orders theo key mới/cũ.

### 3.3. Bước 3 — kiểm và chuẩn hóa business key

Sau khi có current logical events:

```text
raw order number null/blank/invalid
  → INVALID_BUSINESS_KEY + reason/evidence

valid order number
  → canonicalOrderNumber using known normalization version
  → BusinessKey(source,tenant,canonicalOrderNumber)
```

**Không** trộn record invalid key vào mẫu số của một tỷ lệ **duplicate among eligible valid keys** trừ khi rule contract quy định denominator khác. Phải ghi `invalid_key_n`, `eligible_n` và `unknown_n` độc lập; không để một NULL “biến mất” mà dashboard báo 100% uniqueness.

### 3.4. Bước 4 — nhóm độc lập theo business key

Chỉ nhóm **current authoritative logical events có key hợp lệ**:

```text
business key K
  1 event     → UNIQUE_KEY
  2+ events   → BUSINESS_KEY_COLLISION / DUPLICATE_GROUP
```

Một nhóm collision có thể gồm events có **same amount** hoặc **different amount**. Hệ thống cần gắn evidence:

- Key và source/tenant scope.
- Số logical events và event IDs/revisions.
- First/last source commit time, source offsets/digests.
- Các payload fields khác nhau.
- Impacted downstream datasets.
- Review status và authorized resolution action.

**Không** tự gọi mọi collision là “hai đối tượng nghiệp vụ chắc chắn giống nhau” nếu source/alias domain chưa được kiểm. Chúng là **vi phạm uniqueness rule đang áp**, đủ để HOLD một gate CRITICAL nhưng cần policy để quyết định xử lý.

### 3.5. Bước 5 — phục hồi và audit

Khi phát hiện duplicate:

```mermaid
flowchart LR
    A["Collision on stable business key"]
    B["Keep all raw/source evidence"]
    C{"Has authoritative dedup/reconciliation policy?"}
    D["Quarantine / manual review + HOLD"]
    E["Apply authorized survivor/link/merge"]
    F["Versioned correction + replay"]
    G["Recompute unique groups / DQ metrics"]
    A --> B --> C
    C -->|"No"| D
    C -->|"Yes"| E --> F --> G
    D --> F
```

Nếu không biết **bản nào đúng**, “cứ giữ earliest row” có thể xóa mất giao dịch hợp lệ hoặc giữ bản lỗi. Duplicate detection và duplicate *resolution* là hai quy trình khác nhau.

## 4. Golden fixture: 20 receipts, 18 versioned events, 17 current events

Để SQL và Java có thể kiểm độc lập, ta dùng một bộ **dữ liệu tổng hợp hoàn toàn giả**, source `SYN_ORDERS`, hai tenants `A` và `B`, rule uniqueness tại **order-header grain**. Source đảm bảo `event_id` unique trong từng tenant và có `revision` tăng đơn điệu. Key nghiệp vụ có dạng:

\[
K=(\mathrm{SYN\_ORDERS},\mathrm{tenant},\mathrm{normalizedOrderNo}).
\]

Normalization phiên bản `ORDER_KEY_V1`: `strip()` rồi `toUpperCase(Locale.ROOT)`; mã hợp lệ khớp regex `[A-Z0-9-]{1,32}`. Giá trị NULL/blank trả status invalid, không tạo key giả.

### 4.1. Bảng 20 physical receipts

| Receipt | Tenant | Event/revision | Raw order no | Amount | Phân loại |
|---|---|---|---|---:|---|
| r01 | A | E01/v1 | INV-001 | 100 | Original. |
| r02 | A | E02/v1 | INV-002 | 200 | Original. |
| r03 | A | E03/v1 | INV-003 | 300 | Original. |
| r04 | A | E04/v1 | INV-002 | 200 | **Business key duplicate** với E02. |
| r05 | A | E05/v1 | INV-004 | 400 | Original. |
| r06 | A | E06/v1 | ` inv-004 ` | 400 | **Business key duplicate** với E05 sau normalization. |
| r07 | A | E07/v1 | INV-005 | 500 | Historical revision. |
| r08 | A | E07/v2 | INV-005 | 550 | **Current revision** thay v1, key bất biến. |
| r09 | B | E08/v1 | INV-001 | 800 | **Không duplicate** với A/INV-001. |
| r10 | B | E09/v1 | INV-002 | 900 | Original. |
| r11 | B | E10/v1 | INV-002 | 900 | **Business key duplicate** với E09. |
| r12 | B | E11/v1 | INV-003 | 1000 | Original. |
| r13 | B | E12/v1 | NULL | 1100 | **INVALID_MISSING_BUSINESS_KEY**. |
| r14 | A | E13/v1 | INV-006 | 1200 | Original. |
| r15 | A | E14/v1 | INV-006 | 1250 | **Business duplicate** với E13; amount khác. |
| r16 | A | E15/v1 | INV-007 | 1300 | Original. |
| r17 | A | E16/v1 | INV-008 | 1400 | Original. |
| r18 | B | E17/v1 | `inv-003 ` | 1000 | **Business duplicate** với E11 sau normalization. |
| r19 | A | E16/v1 | INV-008 | 1400 | **Verified exact retry** của r17. |
| r20 | B | E11/v1 | INV-003 | 1000 | **Verified exact retry** của r12. |

Các receipts r19/r20 có **physical receipt ID và ingestion time khác**, nhưng cùng source event ID/revision/payload. Event revision E07/v2 là **một cập nhật hợp lệ**; hai independent events E13/E14 là **collision nghiệp vụ có amount bất đồng** chứ không phải versioning.

### 4.2. Bảng nhóm khóa nghiệp vụ sau canonicalization

| Tenant | Normalized order no | Current event IDs | Số events | Kết quả |
|---|---|---|---:|---|
| A | INV-001 | E01 | 1 | UNIQUE. |
| A | INV-002 | E02,E04 | 2 | **DUPLICATE_GROUP**. |
| A | INV-003 | E03 | 1 | UNIQUE. |
| A | INV-004 | E05,E06 | 2 | **DUPLICATE_GROUP**. |
| A | INV-005 | E07/v2 | 1 | UNIQUE. |
| A | INV-006 | E13,E14 | 2 | **DUPLICATE_GROUP, amount conflict**. |
| A | INV-007 | E15 | 1 | UNIQUE. |
| A | INV-008 | E16 | 1 | UNIQUE. |
| B | INV-001 | E08 | 1 | UNIQUE. |
| B | INV-002 | E09,E10 | 2 | **DUPLICATE_GROUP**. |
| B | INV-003 | E11,E17 | 2 | **DUPLICATE_GROUP**. |

Event E12 có NULL order number nên **không nằm trong 11 nhóm key**; nó xuất hiện ở báo cáo invalid business key riêng.

### 4.3. Kiểm đúng mẫu số

```text
Physical receipts                         = 20
Verified transport retry surplus         =  2 (r19,r20)
Distinct source event/version tuples     = 18
Superseded historical event versions     =  1 (E07/v1)
Authoritative current logical events     = 17
Invalid current business keys            =  1 (E12)
Eligible current events (valid key)      = 16
Distinct scoped business keys            = 11
Business-key duplicate groups            =  5
Additional occurrences beyond one/key   =  5
Records belonging to duplicate groups   = 10
Current valid-key events in unique groups=  6
```

Conservation:

\[
\begin{aligned}
20&=18+2 && \text{(versioned rows + exact retries)},\\
18&=17+1 && \text{(current events + superseded versions)},\\
17&=16+1 && \text{(eligible + invalid key)},\\
16&=11+5 && \text{(scoped distinct keys + extra occurrences)},\\
16&=10+6 && \text{(events in duplicate groups + unique-only events)}.
\end{aligned}
\]

Nếu một dashboard nói `20−11=9 duplicates`, nó đã trộn **transport retries**, **source revisions**, **invalid keys** và **business collisions**. Con số **5 extra occurrences** chỉ có nghĩa theo **16 current events có business key hợp lệ**.

### 4.4. Ba tỷ lệ “duplicate” khác nhau

\[
\begin{aligned}
\mathrm{ExtraOccurrenceRate}
&=\frac{\sum_K\max(0,n_K-1)}{eligible_n}
=\frac5{16}=\boxed{31{,}25\%},\\
\mathrm{AffectedRecordRate}
&=\frac{\sum_{K:n_K>1}n_K}{eligible_n}
=\frac{10}{16}=\boxed{62{,}5\%},\\
\mathrm{DuplicateKeyGroupShare}
&=\frac{\#\{K:n_K>1\}}{\#\{K\}}
=\frac5{11}\approx\boxed{45{,}45\%}.
\end{aligned}
\]

Đây là **các metric khác nhau**:

- `5/16`: có ít nhất năm occurrences phải được giải quyết nếu muốn còn một record cho mỗi business key; **không** chỉ định bản nào phải xóa.
- `10/16`: mười current events thuộc các nhóm collision và cần review.
- `5/11`: năm trong mười một scoped keys hiện không duy nhất.

**Không đưa E12 invalid-key vào denominator16 để làm tỷ lệ duplicate thấp hơn**. Thay vào đó công bố thêm `invalid_business_key_rate=1/17≈5,88%` và coverage `16/17≈94,12%`; nếu policy yêu cầu uniqueness cho toàn bộ17 events, metric phải ghi **NOT_FULLY_EVALUATED/FAIL_VALIDITY** chứ không tự tuyên bố “uniqueness của tất cả events=68,75%”.

### 4.5. Count và amount để bắt lỗi double-count

Trong current authoritative view, amounts:

```text
E01 100, E02 200, E03 300, E04 200
E05 400, E06 400, E07/v2 550
E08 800, E09 900, E10 900
E11 1000, E12 1100 (invalid business key)
E13 1200, E14 1250, E15 1300
E16 1400, E17 1000
```

Tổng tất cả **17 current logical events**:

\[
T_{\mathrm{current}}=\boxed{13000}.
\]

Nếu loại E12 khỏi **eligible-key population**:

\[
T_{\mathrm{eligible}}=13000-1100=\boxed{11900}.
\]

Raw physical receipts cộng thêm **E07/v1=500**, retry E16 `1400`, retry E11 `1000`:

\[
T_{\mathrm{raw}}=13000+500+1400+1000
=\boxed{15900}.
\]

Những totals này chỉ giúp **kiểm parity và phát hiện thao tác đếm thừa**, **không** cho phép chọn một survivor trong các nhóm business duplicate. Tổng sau xử lý duplicate chỉ xác định được khi có **resolution policy** và bằng chứng nguồn.

### 4.6. Một bản sao khác tenant và một phiên bản sửa amount

Hai kiểm tra âm tính quan trọng:

1. **A/INV-001 E01 và B/INV-001 E08** không collision vì tenant là thành phần business key.
2. **E07/v1 amount500 và E07/v2 amount550** không collision vì chỉ có một authoritative current logical event `E07/v2`.

Nếu code phát hiện **6 nhóm duplicate** thay vì5, hãy kiểm có đang gộp hai tenants hay coi hai revisions của E07 thành hai orders. Nếu code phát hiện **4 nhóm** thay vì5, hãy kiểm normalization cho `inv-004` hoặc `inv-003` có bị bỏ quên.

## 5. Java 17: thiết kế bất biến và thuật toán phát hiện duplicate

### 5.1. Vì sao dùng `record` và khóa có cấu trúc?

Java 17 hỗ trợ `record` để khai báo value objects rõ ràng. Một `BusinessKey` nên chứa đúng các thành phần định danh nghiệp vụ, không chứa amount hay receipt time:

```java
record BusinessKey(
    String source, String tenant, String normalizedOrderNo
) {}
```

Java sinh `equals`/`hashCode` dựa trên ba thành phần. Hai `BusinessKey("SYN_ORDERS","A","INV-001")` bằng nhau; `BusinessKey("SYN_ORDERS","B","INV-001")` **khác** nhau.

Đừng dùng một chuỗi ghép tùy ý như `tenant+"|"+orderNo` nếu giá trị có thể chứa dấu `|`. Value object và database compound key tránh ambiguous delimiter parsing. Khi serialize ID cho log/evidence, dùng format versioned và escaping rõ.

### 5.2. Pipeline hai giai đoạn dedupe

Thay vì:

```java
// Sai: ghi đè event cũ, mất evidence duplicates.
Map<String, Event> orders = new HashMap<>();
for (Event event : events) {
    orders.put(event.rawOrderNo(), event);
}
```

dùng:

```text
receipts
→ Map<EventVersionKey,Receipt>
  - exact repeats → count verified retries
  - payload mismatch under same version → reject
→ Map<EventIdentity,Event> current versions
  - choose highest source-authoritative revision
  - verify immutable business key across revisions
→ Map<BusinessKey,List<Event>> current eligible events
  - group size 1 = unique
  - group size >1 = collision evidence
→ Metrics + failed-key group details
```

Một `HashMap` không có thứ tự ổn định, nên khi **xuất report** phải sort theo tenant/business key/source event ID để logs và tests tái lập. Việc chọn canonical state phải dựa version, không dựa thứ tự iteration.

### 5.3. Mã Java thuần JDK 17, phần 1: model và fixture

Đoạn dưới đây và phần tiếp theo là **một tệp Java duy nhất** tên `ImmutableBusinessKeyDedupDemo.java`. Các khối Java được chia để giải thích; khi muốn chạy, **ghép nội dung của mục 5.3–5.6 theo thứ tự trong cùng class**. Không tạo các tệp khác trong dự án ở bước biên soạn kiến thức này.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class ImmutableBusinessKeyDedupDemo {
    static final String SOURCE="SYN_ORDERS";
    static final Instant BASE =
        Instant.parse("2026-12-09T09:00:00Z");
    static final Pattern ORDER_FORMAT =
        Pattern.compile("[A-Z0-9-]{1,32}");

    record BusinessKey(
        String source,String tenant,String normalizedOrderNo
    ) {}

    record EventIdentity(
        String source,String tenant,String eventId
    ) {}

    record EventVersionKey(
        EventIdentity identity,int revision
    ) {}

    record Event(
        String source,String tenant,String eventId,
        int revision,String rawOrderNo,BigDecimal amount
    ) {
        EventIdentity identity() {
            return new EventIdentity(source,tenant,eventId);
        }
        EventVersionKey versionKey() {
            return new EventVersionKey(identity(),revision);
        }
        String ref() {
            return eventId+"/v"+revision;
        }
    }

    record Receipt(
        String receiptId,Event event,Instant ingestedAt
    ) {}

    // key=null chỉ được dùng khi reason khác "OK".
    record KeyCheck(BusinessKey key,String reason) {
        boolean valid() {
            return "OK".equals(reason);
        }
    }

    record DuplicateGroup(
        BusinessKey key,List<String> eventRefs,
        boolean amountDisagreement
    ) {}

    record InvalidKeyEvent(
        String eventRef,String tenant,String reason
    ) {}

    record Report(
        int physicalReceipts,int eventVersionRows,
        int verifiedRetries,int supersededRevisions,
        int currentEvents,int eligibleEvents,
        int invalidKeyEvents,int distinctBusinessKeys,
        int duplicateGroups,int extraOccurrences,
        int recordsInDuplicateGroups,int uniqueOnlyRecords,
        BigDecimal rawAmountSum,BigDecimal currentAmountSum,
        BigDecimal eligibleAmountSum,
        List<DuplicateGroup> duplicateDetails,
        List<InvalidKeyEvent> invalidDetails
    ) {}

    private ImmutableBusinessKeyDedupDemo() {}

    static Event event(
        String tenant,String id,int version,
        String rawOrderNo,long amount
    ) {
        return new Event(
            SOURCE,tenant,id,version,rawOrderNo,
            BigDecimal.valueOf(amount));
    }

    static Receipt receipt(int physicalNo,Event e) {
        return new Receipt(
            String.format(Locale.ROOT,"r%02d",physicalNo),
            e,BASE.plusSeconds(physicalNo*60L));
    }

    static List<Receipt> goldenReceipts() {
        Event e11=event("B","E11",1,"INV-003",1000);
        Event e16=event("A","E16",1,"INV-008",1400);

        return List.of(
            receipt( 1,event("A","E01",1,"INV-001", 100)),
            receipt( 2,event("A","E02",1,"INV-002", 200)),
            receipt( 3,event("A","E03",1,"INV-003", 300)),
            receipt( 4,event("A","E04",1,"INV-002", 200)),
            receipt( 5,event("A","E05",1,"INV-004", 400)),
            receipt( 6,event("A","E06",1," inv-004 ",400)),
            receipt( 7,event("A","E07",1,"INV-005", 500)),
            receipt( 8,event("A","E07",2,"INV-005", 550)),
            receipt( 9,event("B","E08",1,"INV-001", 800)),
            receipt(10,event("B","E09",1,"INV-002", 900)),
            receipt(11,event("B","E10",1,"INV-002", 900)),
            receipt(12,e11),
            receipt(13,event("B","E12",1,null,      1100)),
            receipt(14,event("A","E13",1,"INV-006",1200)),
            receipt(15,event("A","E14",1,"INV-006",1250)),
            receipt(16,event("A","E15",1,"INV-007",1300)),
            receipt(17,e16),
            receipt(18,event("B","E17",1,"inv-003 ",1000)),
            receipt(19,e16), // exact retry of r17
            receipt(20,e11)  // exact retry of r12
        );
    }

    // Các hàm còn lại của class được nối tiếp ở mục 5.4–5.6.
```

Trong fixture này, `ingestedAt` trên retries khác nhau vì mỗi physical receipt có thời điểm được nhận, nhưng **không nằm trong Event payload**. Chính sách gộp exact retries so **source event identity/version/payload**, không đòi cùng ingestion timestamp.

### 5.4. Mã Java phần 2: chuẩn hóa khóa và xác minh bản tin

Ghép ngay bên dưới `goldenReceipts()`, **chưa đóng dấu ngoặc class**:

```java
    static KeyCheck checkBusinessKey(Event e) {
        String raw=e.rawOrderNo();
        if (raw==null) {
            return new KeyCheck(
                null,"INVALID_MISSING_BUSINESS_KEY");
        }

        String normalized=raw.strip()
            .toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            return new KeyCheck(
                null,"INVALID_BLANK_BUSINESS_KEY");
        }
        if (!ORDER_FORMAT.matcher(normalized).matches()) {
            return new KeyCheck(
                null,"INVALID_FORMAT_BUSINESS_KEY");
        }
        return new KeyCheck(
            new BusinessKey(
                e.source(),e.tenant(),normalized),
            "OK");
    }

    static void require(boolean ok,String label) {
        if (!ok) throw new IllegalStateException(label);
    }

    static Map<EventVersionKey,Receipt> dedupeVersions(
        List<Receipt> receipts
    ) {
        Map<EventVersionKey,Receipt> accepted=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();

        for (Receipt r : receipts) {
            Objects.requireNonNull(r,"receipt");
            Objects.requireNonNull(r.event(),"event");
            Objects.requireNonNull(r.ingestedAt(),"ingestedAt");
            require(receiptIds.add(r.receiptId()),
                "DUPLICATE_RECEIPT_ID");
            Event e=r.event();
            require(
                SOURCE.equals(e.source())
                && e.tenant()!=null && !e.tenant().isBlank()
                && e.eventId()!=null && !e.eventId().isBlank()
                && e.revision()>0
                && e.amount()!=null,
                "INVALID_EVENT_ENVELOPE");

            EventVersionKey key=e.versionKey();
            Receipt previous=accepted.putIfAbsent(key,r);
            if (previous!=null) {
                // Trong fixture, exact payload record equality được
                // dùng; production phải có schema/digest contract.
                if (!previous.event().equals(e)) {
                    throw new IllegalStateException(
                        "EVENT_VERSION_PAYLOAD_CONFLICT: "+key);
                }
                if (r.ingestedAt().isBefore(
                        previous.ingestedAt())) {
                    accepted.put(key,r);
                }
            }
        }
        return Map.copyOf(accepted);
    }

    static String invariantKeySignature(Event e) {
        KeyCheck check=checkBusinessKey(e);
        if (check.valid()) {
            BusinessKey k=check.key();
            return "VALID|"+k.source()+"|"+
                k.tenant()+"|"+k.normalizedOrderNo();
        }
        // Các invalid-key revisions không được tự coi
        // cùng identity khi raw key đổi NULL → blank, v.v.
        return check.reason()+"|"+
            String.valueOf(e.rawOrderNo());
    }

    static Map<EventIdentity,Event> latestCurrentEvents(
        Map<EventVersionKey,Receipt> acceptedVersions
    ) {
        Map<EventIdentity,Event> current=new HashMap<>();
        Map<EventIdentity,String> keySignatures=
            new HashMap<>();

        for (Receipt r : acceptedVersions.values()) {
            Event e=r.event();
            EventIdentity identity=e.identity();
            String signature=invariantKeySignature(e);
            String previousSignature=
                keySignatures.putIfAbsent(identity,signature);
            if (previousSignature!=null
                && !previousSignature.equals(signature)) {
                throw new IllegalStateException(
                    "IMMUTABLE_BUSINESS_KEY_CHANGED: "+identity);
            }

            Event previous=current.get(identity);
            if (previous==null ||
                e.revision()>previous.revision()) {
                current.put(identity,e);
            }
        }
        return Map.copyOf(current);
    }
```

**Điểm an toàn của hàm:** `dedupeVersions` **không** dùng `Map.put` để ghi đè payload conflict; nó kiểm `equals` trước. `latestCurrentEvents` kiểm khóa xuyên revision bằng `invariantKeySignature` trước khi chọn revision lớn nhất, vì vậy source-rekey trái phép phải làm FAIL thay vì tự tách identity.

Giới hạn của ví dụ: `String` signature nối bằng dấu `|` chỉ là một cách viết gọn cho fixture có regex key hạn chế; production nên so **structured BusinessKey hoặc typed key-check states** trực tiếp, vì delimiter trong tenant/source strings có thể gây ambiguity nếu không validate. Source commit ordering và CDC tombstones được bàn ở các mục sau; code giả định source revisions là số nguyên đáng tin, version lớn hơn có thẩm quyền.

### 5.5. Mã Java phần 3: tạo nhóm và thống kê

```java
    static BigDecimal sumRaw(List<Receipt> receipts) {
        BigDecimal total=BigDecimal.ZERO;
        for (Receipt r : receipts) {
            total=total.add(r.event().amount());
        }
        return total;
    }

    static BigDecimal sumEvents(Iterable<Event> events) {
        BigDecimal total=BigDecimal.ZERO;
        for (Event e : events) {
            total=total.add(e.amount());
        }
        return total;
    }

    static Report detect(List<Receipt> receipts) {
        Map<EventVersionKey,Receipt> versioned=
            dedupeVersions(receipts);
        Map<EventIdentity,Event> current=
            latestCurrentEvents(versioned);

        Map<BusinessKey,List<Event>> byBusinessKey=
            new HashMap<>();
        List<InvalidKeyEvent> invalid=new ArrayList<>();
        List<Event> eligible=new ArrayList<>();

        for (Event e : current.values()) {
            KeyCheck check=checkBusinessKey(e);
            if (!check.valid()) {
                invalid.add(new InvalidKeyEvent(
                    e.ref(),e.tenant(),check.reason()));
                continue;
            }
            eligible.add(e);
            byBusinessKey.computeIfAbsent(
                check.key(),ignored -> new ArrayList<>()
            ).add(e);
        }

        List<DuplicateGroup> duplicates=new ArrayList<>();
        int extra=0;
        int affected=0;
        int uniqueOnly=0;

        for (Map.Entry<BusinessKey,List<Event>> entry
                : byBusinessKey.entrySet()) {
            List<Event> events=entry.getValue();
            if (events.size()==1) {
                uniqueOnly++;
                continue;
            }
            extra+=events.size()-1;
            affected+=events.size();

            List<String> refs=events.stream()
                .map(Event::ref)
                .sorted()
                .toList();
            boolean amountsDiffer=false;
            BigDecimal first=events.get(0).amount();
            for (Event e : events) {
                if (first.compareTo(e.amount())!=0) {
                    amountsDiffer=true;
                    break;
                }
            }
            duplicates.add(new DuplicateGroup(
                entry.getKey(),refs,amountsDiffer));
        }

        duplicates.sort(Comparator
            .comparing((DuplicateGroup g)->g.key().tenant())
            .thenComparing(g->g.key().normalizedOrderNo()));
        invalid.sort(Comparator
            .comparing(InvalidKeyEvent::tenant)
            .thenComparing(InvalidKeyEvent::eventRef));

        Report result=new Report(
            receipts.size(),versioned.size(),
            receipts.size()-versioned.size(),
            versioned.size()-current.size(),
            current.size(),eligible.size(),invalid.size(),
            byBusinessKey.size(),duplicates.size(),extra,
            affected,uniqueOnly,
            sumRaw(receipts),sumEvents(current.values()),
            sumEvents(eligible),
            List.copyOf(duplicates),List.copyOf(invalid));

        require(
            result.physicalReceipts()
                ==result.eventVersionRows()
                 +result.verifiedRetries(),
            "RETRY_COUNT_INVARIANT");
        require(
            result.eventVersionRows()
                ==result.currentEvents()
                 +result.supersededRevisions(),
            "REVISION_COUNT_INVARIANT");
        require(
            result.currentEvents()
                ==result.eligibleEvents()
                 +result.invalidKeyEvents(),
            "ELIGIBILITY_INVARIANT");
        require(
            result.eligibleEvents()
                ==result.distinctBusinessKeys()
                 +result.extraOccurrences(),
            "DISTINCT_KEY_INVARIANT");
        require(
            result.eligibleEvents()
                ==result.recordsInDuplicateGroups()
                 +result.uniqueOnlyRecords(),
            "DUPLICATE_GROUP_INVARIANT");

        return result;
    }
```

Không có bước `removeIf` hay `Map.put` làm mất duplicate business events. `duplicates` chỉ là **danh sách evidence**; dữ liệu vẫn giữ nguyên để quarantine, review và xử lý theo authority.

### 5.6. Mã Java phần 4: unit assertions và hàm `main`

Phần cuối của class:

```java
    static void sameAmount(
        BigDecimal actual,String expected
    ) {
        require(
            actual.compareTo(new BigDecimal(expected))==0,
            "AMOUNT_EXPECTED_"+expected);
    }

    static DuplicateGroup findGroup(
        Report r,String tenant,String orderNo
    ) {
        return r.duplicateDetails().stream()
            .filter(g->g.key().tenant().equals(tenant)
                && g.key().normalizedOrderNo().equals(orderNo))
            .findFirst().orElseThrow();
    }

    static void goldenOracle(Report r) {
        require(r.physicalReceipts()==20,"PHYSICAL_20");
        require(r.eventVersionRows()==18,"VERSIONED_18");
        require(r.verifiedRetries()==2,"RETRIES_2");
        require(r.supersededRevisions()==1,"SUPERSEDED_1");
        require(r.currentEvents()==17,"CURRENT_17");
        require(r.eligibleEvents()==16,"ELIGIBLE_16");
        require(r.invalidKeyEvents()==1,"INVALID_1");
        require(r.distinctBusinessKeys()==11,"KEYS_11");
        require(r.duplicateGroups()==5,"GROUPS_5");
        require(r.extraOccurrences()==5,"EXTRA_5");
        require(r.recordsInDuplicateGroups()==10,"AFFECTED_10");
        require(r.uniqueOnlyRecords()==6,"UNIQUE_ONLY_6");
        sameAmount(r.rawAmountSum(),"15900");
        sameAmount(r.currentAmountSum(),"13000");
        sameAmount(r.eligibleAmountSum(),"11900");

        require(r.invalidDetails().equals(List.of(
            new InvalidKeyEvent(
                "E12/v1","B","INVALID_MISSING_BUSINESS_KEY")
        )), "INVALID_E12_ORACLE");

        require(findGroup(r,"A","INV-002").eventRefs()
                .equals(List.of("E02/v1","E04/v1")),
            "A_INV_002");
        require(findGroup(r,"A","INV-004").eventRefs()
                .equals(List.of("E05/v1","E06/v1")),
            "A_INV_004_NORMALIZATION");
        require(findGroup(r,"A","INV-006").eventRefs()
                .equals(List.of("E13/v1","E14/v1")),
            "A_INV_006_CONFLICT");
        require(findGroup(r,"B","INV-002").eventRefs()
                .equals(List.of("E09/v1","E10/v1")),
            "B_INV_002");
        require(findGroup(r,"B","INV-003").eventRefs()
                .equals(List.of("E11/v1","E17/v1")),
            "B_INV_003_NORMALIZATION");
        require(findGroup(r,"A","INV-006")
                .amountDisagreement(),
            "AMOUNT_DISAGREEMENT_MUST_REMAIN_EVIDENCE");
        require(r.duplicateDetails().stream()
                .noneMatch(g->g.key().normalizedOrderNo()
                    .equals("INV-001")),
            "CROSS_TENANT_FALSE_POSITIVE");
        require(r.duplicateDetails().stream()
                .noneMatch(g->g.key().normalizedOrderNo()
                    .equals("INV-005")),
            "REVISION_FALSE_POSITIVE");
    }

    static void sameVersionConflictNegativeTest(
        List<Receipt> fixture
    ) {
        List<Receipt> corrupted=new ArrayList<>(fixture);
        corrupted.add(receipt(
            21,event("A","E16",1,"INV-008",9999)));
        boolean caught=false;
        try {
            detect(corrupted);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "EVENT_VERSION_PAYLOAD_CONFLICT");
        }
        require(caught,"MUST_REJECT_SAME_VERSION_CONFLICT");
    }

    static void immutableKeyChangeNegativeTest(
        List<Receipt> fixture
    ) {
        List<Receipt> corrupted=new ArrayList<>(fixture);
        corrupted.add(receipt(
            21,event("A","E07",3,"INV-999",550)));
        boolean caught=false;
        try {
            detect(corrupted);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "IMMUTABLE_BUSINESS_KEY_CHANGED");
        }
        require(caught,"MUST_REJECT_BUSINESS_KEY_CHANGE");
    }

    public static void main(String[] args) {
        List<Receipt> data=goldenReceipts();
        Report report=detect(data);
        goldenOracle(report);
        sameVersionConflictNegativeTest(data);
        immutableKeyChangeNegativeTest(data);

        System.out.println(
            "RECEIPTS=20 VERSIONS=18 RETRIES=2"
            +" SUPERSEDED=1 CURRENT=17");
        System.out.println(
            "ELIGIBLE=16 INVALID_KEY=1 DISTINCT_KEYS=11"
            +" DUPLICATE_GROUPS=5 EXTRA=5"
            +" AFFECTED=10 UNIQUE_ONLY=6");
        System.out.println(
            "AMOUNTS raw=15900 current=13000 eligible=11900");
        for (DuplicateGroup g : report.duplicateDetails()) {
            System.out.println(
                "DUP "+g.key().tenant()+"/"+
                g.key().normalizedOrderNo()+" "+
                String.join(",",g.eventRefs())+
                " amount_disagreement="+
                g.amountDisagreement());
        }
        for (InvalidKeyEvent bad : report.invalidDetails()) {
            System.out.println(
                "INVALID "+bad.tenant()+"/"+bad.eventRef()
                +" "+bad.reason());
        }
        System.out.println(
            "PASS: exact duplicate keys, retry/revision"
            +" and negative conflict oracles");
    }
}
```

### 5.7. Vì sao `Report` không dùng `double` làm mẫu số?

Các counts nguyên được lưu bằng `int` trong fixture nhỏ, nhưng trong production có thể dùng `long` và những số đo cần độ chính xác cao có thể dùng `BigInteger`/`BigDecimal`. Dưới đây là cách tính tỷ lệ chính xác theo mẫu số đã công bố:

```java
// Đoạn minh họa, nằm ngoài main của lớp nếu thêm vào
// source file thực thi.
BigDecimal extraOccurrenceRate =
    BigDecimal.valueOf(report.extraOccurrences())
      .divide(
          BigDecimal.valueOf(report.eligibleEvents()),
          6,java.math.RoundingMode.HALF_UP
      );
// 0.312500 = 31.25%
```

Nếu `eligibleEvents()==0`, **không chia 0** hay mặc định 0%: cần `NOT_APPLICABLE` khi expected truly empty hoặc `NOT_EVALUATED/UNKNOWN` khi không thể xác nhận input. Một metric phải mang **numerator, denominator, grain, validity status, source snapshot và rule version**, không chỉ một tỷ lệ floating-point.

### 5.8. Output kỳ vọng

Sau khi ghép các phần 5.3–5.6 thành một class, nếu có JDK 17 thì:

```text
javac ImmutableBusinessKeyDedupDemo.java
java ImmutableBusinessKeyDedupDemo
```

Output **dự kiến suy ra từ fixture và mã**, không khẳng định đã compile/chạy trong giai đoạn STEP4:

```text
RECEIPTS=20 VERSIONS=18 RETRIES=2 SUPERSEDED=1 CURRENT=17
ELIGIBLE=16 INVALID_KEY=1 DISTINCT_KEYS=11 DUPLICATE_GROUPS=5 EXTRA=5 AFFECTED=10 UNIQUE_ONLY=6
AMOUNTS raw=15900 current=13000 eligible=11900
DUP A/INV-002 E02/v1,E04/v1 amount_disagreement=false
DUP A/INV-004 E05/v1,E06/v1 amount_disagreement=false
DUP A/INV-006 E13/v1,E14/v1 amount_disagreement=true
DUP B/INV-002 E09/v1,E10/v1 amount_disagreement=false
DUP B/INV-003 E11/v1,E17/v1 amount_disagreement=false
INVALID B/E12/v1 INVALID_MISSING_BUSINESS_KEY
PASS: exact duplicate keys, retry/revision and negative conflict oracles
```

Các dòng `DUP` được sort theo tenant và normalized order number; chương trình không phụ thuộc thứ tự iteration của `HashMap` để xuất evidence.

### 5.9. Các giới hạn đã được nêu rõ của mã minh họa

- **Single JVM, snapshot bất biến:** dữ liệu nằm trong bộ nhớ; production cần durable event ledger, committed snapshot và thread/concurrency control.
- **Source revision integer:** v2 có thẩm quyền theo contract giả; production phải kiểm CDC LSN/source commit sequence, out-of-order handling và tombstone.
- **String equality:** ví dụ dùng `Event.equals` cho typed record; production cần raw digest/schema/semantic equality với canonicalization version và hash collision defense.
- **Normalization V1:** `strip + uppercase ROOT` được cho phép trong fixture; không tự đúng cho mọi locale/country/mã chứng từ.
- **Key signature giản lược:** production nên so typed key states và validate source/tenant strings, không dùng delimiter khi không có escaping.
- **Không tự chữa duplicate:** `Report` chỉ ghi nhóm và evidence; business owner quyết định merge/delete/rekey.
- **Privacy:** source/tenant/order IDs trong bài là giả; thực tế cần masking/ACL, không log PII hoặc merchant identifiers không được phép.

**Vì sao phải phân tầng:** chỉ sau khi xử lý retries và revisions mới có thể nói “có 5 business-key extra occurrences” trên 16 current eligible events. Nếu source event identities chưa đáng tin, không được chạy business duplicate gate như thể canonicalization đã hoàn tất.

## 6. PostgreSQL đối chiếu Java: canonicalize source events rồi mới GROUP BY business key

### 6.1. SQL không dùng `DISTINCT` để “chữa” duplicate một cách âm thầm

Java là trọng tâm bài, nhưng một kiểm thử **độc lập bằng SQL** giúp phát hiện lỗi trong thuật toán Java. Trình tự tương ứng:

```text
raw receipts → (source,eventId,revision) validation
→ one representative per event version
→ newest authoritative revision per source event
→ normalized eligible business key
→ duplicate group metrics + reasons
```

Một truy vấn sai thường thấy:

```sql
-- SAI về nghĩa nghiệp vụ: giữ một row mà không giữ evidence
SELECT DISTINCT ON (tenant_id,order_no) *
FROM raw_receipts
ORDER BY tenant_id,order_no,ingested_at DESC;
```

Cách này có thể loại `E02` hoặc `E04` theo thời gian nhận, đồng thời **đếm lẫn retry và revision**. Một current view được duyệt có thể yêu cầu một canonical representative, nhưng **bước đo duplicate phải diễn ra trước quyết định resolution và giữ đầy đủ event IDs**.

### 6.2. SQL tự chứa: 20 receipts và các phép đếm chuẩn

Truy vấn sau dùng PostgreSQL `VALUES`/CTE, **không tạo bảng hoặc đọc dữ liệu production**. Nó tái tạo chính xác fixture ở mục 4. `ingested_at` không cần mô phỏng trong phép đếm này vì mỗi same-version retry có payload identical; production phải có committed snapshot và canonical receipt selection riêng.

```sql
WITH
raw (
    receipt_id,source_name,tenant_id,event_id,
    revision,raw_order_no,amount
) AS (
    VALUES
      ('r01'::text,'SYN_ORDERS'::text,'A'::text,
       'E01'::text,1,'INV-001'::text,100::numeric),
      ('r02','SYN_ORDERS','A','E02',1,'INV-002',200),
      ('r03','SYN_ORDERS','A','E03',1,'INV-003',300),
      ('r04','SYN_ORDERS','A','E04',1,'INV-002',200),
      ('r05','SYN_ORDERS','A','E05',1,'INV-004',400),
      ('r06','SYN_ORDERS','A','E06',1,' inv-004 ',400),
      ('r07','SYN_ORDERS','A','E07',1,'INV-005',500),
      ('r08','SYN_ORDERS','A','E07',2,'INV-005',550),
      ('r09','SYN_ORDERS','B','E08',1,'INV-001',800),
      ('r10','SYN_ORDERS','B','E09',1,'INV-002',900),
      ('r11','SYN_ORDERS','B','E10',1,'INV-002',900),
      ('r12','SYN_ORDERS','B','E11',1,'INV-003',1000),
      ('r13','SYN_ORDERS','B','E12',1,NULL::text,1100),
      ('r14','SYN_ORDERS','A','E13',1,'INV-006',1200),
      ('r15','SYN_ORDERS','A','E14',1,'INV-006',1250),
      ('r16','SYN_ORDERS','A','E15',1,'INV-007',1300),
      ('r17','SYN_ORDERS','A','E16',1,'INV-008',1400),
      ('r18','SYN_ORDERS','B','E17',1,'inv-003 ',1000),
      ('r19','SYN_ORDERS','A','E16',1,'INV-008',1400),
      ('r20','SYN_ORDERS','B','E11',1,'INV-003',1000)
),
version_profiles AS (
    SELECT
      source_name,tenant_id,event_id,revision,
      COUNT(*)::bigint AS physical_n,
      COUNT(DISTINCT ROW(raw_order_no,amount))::bigint
        AS payload_variants
    FROM raw
    GROUP BY source_name,tenant_id,event_id,revision
),
version_rows AS (
    SELECT DISTINCT ON (
      r.source_name,r.tenant_id,r.event_id,r.revision
    )
      r.*
    FROM raw AS r
    JOIN version_profiles AS p
      ON p.source_name=r.source_name
     AND p.tenant_id=r.tenant_id
     AND p.event_id=r.event_id
     AND p.revision=r.revision
    WHERE p.payload_variants=1
    ORDER BY r.source_name,r.tenant_id,
             r.event_id,r.revision,r.receipt_id
),
revision_key_check AS (
    SELECT
      source_name,tenant_id,event_id,
      COUNT(DISTINCT
        COALESCE(UPPER(BTRIM(raw_order_no)),'<NULL>')
      ) AS invariant_key_variants
    FROM version_rows
    GROUP BY source_name,tenant_id,event_id
),
ranked_revisions AS (
    SELECT
      v.*,
      ROW_NUMBER() OVER (
        PARTITION BY source_name,tenant_id,event_id
        ORDER BY revision DESC
      ) AS revision_rank
    FROM version_rows AS v
),
current_events AS (
    SELECT r.*
    FROM ranked_revisions AS r
    WHERE r.revision_rank=1
),
key_checks AS (
    SELECT
      c.*,
      UPPER(BTRIM(c.raw_order_no)) AS canonical_order_no,
      CASE
        WHEN c.raw_order_no IS NULL
          THEN 'INVALID_MISSING_BUSINESS_KEY'
        WHEN BTRIM(c.raw_order_no)=''
          THEN 'INVALID_BLANK_BUSINESS_KEY'
        WHEN UPPER(BTRIM(c.raw_order_no))
               !~ '^[A-Z0-9-]{1,32}$'
          THEN 'INVALID_FORMAT_BUSINESS_KEY'
        ELSE 'OK'
      END AS key_state
    FROM current_events AS c
),
eligible AS (
    SELECT * FROM key_checks WHERE key_state='OK'
),
business_groups AS (
    SELECT
      source_name,tenant_id,canonical_order_no,
      COUNT(*)::bigint AS group_n,
      COUNT(DISTINCT amount)::bigint AS amount_variants,
      STRING_AGG(
        event_id||'/v'||revision::text,','
        ORDER BY event_id,revision
      ) AS member_events
    FROM eligible
    GROUP BY source_name,tenant_id,canonical_order_no
),
summary AS (
    SELECT
      (SELECT COUNT(*) FROM raw) AS physical_receipts,
      (SELECT COUNT(*) FROM version_rows) AS versioned_events,
      (SELECT COUNT(*) FROM current_events) AS current_events,
      (SELECT COUNT(*) FROM eligible) AS eligible_events,
      (SELECT COUNT(*) FROM key_checks
       WHERE key_state<>'OK') AS invalid_key_events,
      (SELECT COUNT(*) FROM business_groups) AS distinct_keys,
      (SELECT COUNT(*) FROM business_groups
       WHERE group_n>1) AS duplicate_groups,
      (SELECT COALESCE(SUM(group_n-1),0)
       FROM business_groups WHERE group_n>1)
         AS extra_occurrences,
      (SELECT COALESCE(SUM(group_n),0)
       FROM business_groups WHERE group_n>1)
         AS affected_events,
      (SELECT COUNT(*) FROM business_groups
       WHERE group_n=1) AS unique_only_events,
      (SELECT SUM(amount) FROM raw) AS raw_sum,
      (SELECT SUM(amount) FROM current_events) AS current_sum,
      (SELECT SUM(amount) FROM eligible) AS eligible_sum,
      (SELECT COUNT(*) FROM version_profiles
       WHERE payload_variants>1) AS payload_conflicts,
      (SELECT COUNT(*) FROM revision_key_check
       WHERE invariant_key_variants>1) AS key_change_conflicts
)
SELECT *,
  physical_receipts-versioned_events
    AS verified_retry_surplus_if_no_conflicts,
  versioned_events-current_events AS superseded_revisions
FROM summary;
```

### 6.3. Expected SQL result

```text
physical_receipts                    = 20
versioned_events                     = 18
current_events                       = 17
eligible_events                      = 16
invalid_key_events                   =  1
distinct_keys                        = 11
duplicate_groups                     =  5
extra_occurrences                    =  5
affected_events                      = 10
unique_only_events                   =  6
raw_sum                              = 15900
current_sum                          = 13000
eligible_sum                         = 11900
payload_conflicts                    =  0
key_change_conflicts                 =  0
verified_retry_surplus_if_no_conflicts= 2
superseded_revisions                 =  1
```

Kết quả này phải khớp chính xác với Java ở **counts, amounts và member event IDs**. Một truy vấn aggregate thành công nhưng `payload_conflicts>0` hay `key_change_conflicts>0` **không được PASS**. SQL minh họa có thể bỏ những conflicted event versions khỏi `version_rows`; trong production phải **gate trước khi dùng summary** để không báo ít duplicate hơn vì record bị mất do conflict.

### 6.4. SQL liệt kê đúng năm nhóm collision

Để tự kiểm thứ tự và member IDs mà không phụ thuộc truy vấn ở 6.2, có thể dùng một bảng values **đã canonicalize** (chỉ các current eligible source events). Đây là một **test ở tầng business grouping**, không thay identity validation ở query chính:

```sql
WITH current_eligible(
    source_name,tenant_id,event_id,raw_order_no,amount
) AS (
    VALUES
      ('SYN_ORDERS'::text,'A'::text,'E01'::text,
       'INV-001'::text,100::numeric),
      ('SYN_ORDERS','A','E02','INV-002',200),
      ('SYN_ORDERS','A','E03','INV-003',300),
      ('SYN_ORDERS','A','E04','INV-002',200),
      ('SYN_ORDERS','A','E05','INV-004',400),
      ('SYN_ORDERS','A','E06',' inv-004 ',400),
      ('SYN_ORDERS','A','E07','INV-005',550),
      ('SYN_ORDERS','B','E08','INV-001',800),
      ('SYN_ORDERS','B','E09','INV-002',900),
      ('SYN_ORDERS','B','E10','INV-002',900),
      ('SYN_ORDERS','B','E11','INV-003',1000),
      ('SYN_ORDERS','A','E13','INV-006',1200),
      ('SYN_ORDERS','A','E14','INV-006',1250),
      ('SYN_ORDERS','A','E15','INV-007',1300),
      ('SYN_ORDERS','A','E16','INV-008',1400),
      ('SYN_ORDERS','B','E17','inv-003 ',1000)
)
SELECT
    tenant_id,UPPER(BTRIM(raw_order_no)) AS order_no,
    COUNT(*) AS group_n,
    COUNT(DISTINCT amount)>1 AS amount_disagreement,
    STRING_AGG(event_id,',' ORDER BY event_id) AS event_ids
FROM current_eligible
GROUP BY source_name,tenant_id,UPPER(BTRIM(raw_order_no))
HAVING COUNT(*)>1
ORDER BY tenant_id,order_no;
```

| Tenant | Order no | Events | Different amount |
|---|---|---|---|
| A | INV-002 | E02,E04 | false |
| A | INV-004 | E05,E06 | false |
| A | INV-006 | E13,E14 | **true** |
| B | INV-002 | E09,E10 | false |
| B | INV-003 | E11,E17 | false |

**Cảnh báo về normalization parity:** PostgreSQL `BTRIM + UPPER` trong ví dụ và Java `strip + toUpperCase(Locale.ROOT)` khớp với **ký tự ASCII** của fixture; với Unicode/locales đặc biệt, hai engines có thể khác. Trước khi đưa vào production, định nghĩa normalization source-of-truth (thư viện/ICU/version, collation, Unicode normalization, business aliases), test chung và không đo duplicate cross-engine khi canonicalization chưa tương đương.

### 6.5. Database UNIQUE constraint có thay DQ detection không?

Nếu business rule thật sự yêu cầu **một current order per tenant/order number**, database có thể bảo vệ invariant trên một bảng **current authoritative orders**, ví dụ:

```sql
-- Ví dụ schema độc lập: đừng chạy lên bảng đã có dữ liệu trùng
-- nếu chưa thiết kế migration/backfill/exception policy.
CREATE TABLE current_order_headers (
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    order_no_norm text NOT NULL,
    source_event_id text NOT NULL,
    source_revision bigint NOT NULL,
    amount numeric(18,2) NOT NULL,
    CONSTRAINT current_order_business_key_unique
      UNIQUE (source_name,tenant_id,order_no_norm),
    CONSTRAINT current_order_key_not_blank
      CHECK (order_no_norm<>'')
);
```

Một `UNIQUE` constraint ngăn **hai rows current có cùng key được commit** trong DB transaction concurrency model của nó, nhưng:

- Nó không tự phân biệt source retries, event revisions, business conflicts hoặc case-normalization.
- Nó không chữa dữ liệu đã trùng; nhập batch có thể lỗi và cần quarantine staging.
- Nó không bảo đảm toàn bộ external sources/partitions đã có mặt.
- Nếu current table dùng `soft_deleted`/valid-time states, constraint phải phù hợp trạng thái và lịch sử.
- Nó không thay việc lưu **các records bị từ chối và evidence**, cũng không thay uniqueness quality metric/report.
- Nếu tenant/source không phải part của actual business scope, constraint này có thể che cross-source duplicates.

Production nên có **cả write-time protection** (constraint/transaction) **và read-time quality controls** (profiling/monitoring/audit). `UNIQUE` không phải bằng chứng không có duplicate ở mọi upstream systems.

### 6.6. Phân biệt unique constraint với unique index trên NULL

Nếu `order_no_norm` NULL, một số database semantics cho phép nhiều NULL ở unique constraint trừ khi dùng hình thức ràng buộc riêng. Với bài này, business key **phải hợp lệ và NOT NULL**, nên khai báo `NOT NULL` và **đánh giá missing-key quality rule riêng**.

Không dùng `NULL` làm “khóa chung” để gộp tất cả records thiếu ID rồi gọi chúng là duplicate. Một khóa thiếu là lỗi **completeness/validity**, không tự chứng minh hai thực thể là một.

## 7. Những lựa chọn về key có thể tạo false positive và false negative

### 7.1. Thiếu tenant trong key: false positive

Giả sử Java nhóm bằng `normalizedOrderNo`:

```text
A/INV-001 → E01
B/INV-001 → E08
```

Nó sẽ coi hai đơn hợp lệ ở hai tenants là duplicate. Dưới contract `(source,tenant,order)`, phải có **hai business keys khác nhau**. Nếu nhóm sai, có thể báo **6 duplicate groups** hoặc nhiều hơn tùy tập dữ liệu, phát sinh false positives trong quality alerts.

### 7.2. Thêm amount/status vào key: false negative

Hai events:

```text
A/INV-006 E13 amount=1200
A/INV-006 E14 amount=1250
```

Nếu nhóm `(tenant,order_no,amount)`, chúng rơi vào hai groups và duplicate bị **bỏ sót**. Amount là một thuộc tính nghiệp vụ **cần so sánh** để làm evidence, không phải thành phần của immutable identity.

### 7.3. Không normalize: bỏ trùng ký tự

```text
A raw "INV-004"  from E05
A raw " inv-004 " from E06
```

Raw string equality trả **khác**; khi normalization theo source contract, hai mã giống nhau và cùng business key. Không normalize hoặc normalize không nhất quán giữa SQL/Java sẽ làm **false negatives**.

### 7.4. Normalize quá mạnh: gộp hai khóa hợp lệ

Ví dụ domain có hai mã khác nhau:

```text
INV-A-01
INVA-01
```

Nếu tùy tiện **bỏ mọi dấu gạch nối**, cả hai thành `INVA01`; có thể tạo false-positive collision. Không áp `replaceAll("[^A-Z0-9]","")` cho identifiers nếu dấu cách/hyphen là một phần có ý nghĩa. Normalization phải được **domain owner** duyệt và có regression tests.

### 7.5. Gộp line-items như order headers

Một order có ba dòng chi tiết `order_no=INV-100` và `line_no=1,2,3`. Nếu grain là **order line**, business key đúng có thể `(tenant,order_no,line_no)`. Group chỉ theo `order_no` sẽ báo duplicate cho ba rows **hoàn toàn hợp lệ**.

Ngược lại, nếu rule đo **order-header uniqueness**, dữ liệu order lines phải aggregate/resolve về header grain trước khi kiểm, không đổi key ad hoc giữa các truy vấn.

### 7.6. Reuse business ID theo thời gian

Một hệ thống legacy có thể reset invoice sequence mỗi năm. Nếu contract nói `invoice_no` chỉ unique theo `(legal_entity,fiscal_year)`, dùng `invoice_no` toàn thời gian sẽ tạo false positives. Nếu bỏ `fiscal_year` khỏi key khi dữ liệu có lịch sử nhiều năm là không đúng.

Đối với keys có **valid-time overlap constraints**, một định danh có thể được reuse **sau khi hiệu lực cũ kết thúc** nhưng không được overlap. Khi đó uniqueness có thể là **temporal uniqueness**, không chỉ `GROUP BY(key) HAVING COUNT(*)>1` trên mọi lịch sử.

### 7.7. Multisource mirrors và entity-resolution

Nếu ERP và CRM cùng chứa bản sao **cùng một invoice**, dùng key `(source,tenant,invoice)` sẽ coi chúng khác nhau và bỏ mất duplicate cross-source. Tuy nhiên loại bỏ `source` cũng có thể tạo false positives nếu hai hệ thống dùng namespace độc lập.

Cần **cross-source canonical identifier map** có authority (ví dụ source-system mapping table, approved global invoice ID hoặc entity matching policy), cùng confidence/evidence nếu mapping xác suất. Không biến fuzzy match score thành deterministic duplicate bằng cách gộp raw keys ngẫu nhiên.

### 7.8. Hash collisions và canonical digest

Dùng `hashCode()` hoặc một hash rút gọn làm khóa thay cho original canonical key có thể gây **hash collisions**. Một HashMap của Java vẫn so `equals`, nên hash collision chỉ là bucket collision chứ không đồng nghĩa business duplicates. Nhưng nếu tự lưu **chỉ 32-bit hash** trong DB làm key identity, hai giá trị khác nhau có thể bị coi là một.

Đối với huge identifiers, có thể dùng strong digest để truy xuất nhanh, **nhưng** cần giữ raw canonical key ở nơi có quyền và kiểm equality/collision strategy. Với PII, keyed hash/HMAC và access controls có thể phù hợp hơn raw logs; đừng công bố hash như “không còn nhạy cảm” theo mặc định.

### 7.9. Khóa thay đổi theo revision không phải duplicate

Nếu E07/v3 đổi `INV-005→INV-999`:

- Dưới immutable-key contract, đây là **vi phạm identity invariant** hoặc một rekey có thẩm quyền chưa được xử lý.
- Không tự tạo key `INV-999` như một order thứ hai, cũng không xóa `INV-005` mà không lưu lineage.
- Cần old→new alias/rekey workflow và timeline, đánh giá consumers affected.
- Phải giữ revision ledger/approval để tránh mất bản ghi khi replay.

Khi source khẳng định business key thực sự mutable, **sửa định nghĩa invariant** và chọn stable source ID khác; không cưỡng ép source bằng code.

## 8. Java chạy nhiều workers: concurrency, idempotency và uniqueness không thể chỉ dựa vào `HashMap`

### 8.1. Tình huống race condition kinh điển

Giả sử hai consumers cùng nhận:

```text
Worker W1: E02, tenant A, INV-002
Worker W2: E04, tenant A, INV-002
```

Nếu mỗi worker xử lý một JVM:

```text
W1: local Map does not contain INV-002 → insert
W2: local Map does not contain INV-002 → insert
```

Cả hai đều thấy “unique”, nhưng source thực có hai events cùng khóa. **Thread-safe ConcurrentHashMap cũng không giải quyết được uniqueness giữa nhiều JVM/processes/partitions** nếu chúng không chia sẻ durable authoritative state.

### 8.2. Phân tầng kiểm soát

| Lớp | Kiểm soát | Giới hạn |
|---|---|---|
| Java local batch | `Map<BusinessKey,List<Event>>` để phát hiện collisions. | Chỉ phạm vi snapshot/batch đang được quét. |
| Shared state store | State keyed by canonical business key, có version/fencing/transaction. | Cần eviction/replay và bảo đảm consistency. |
| Relational database | `UNIQUE(source,tenant,order_no_norm)` trên authoritative current view. | Có thể reject writes, cần staging/quarantine evidence. |
| CDC/event log | Immutable event revisions, source commit order và idempotent processing. | Không tự bảo đảm business uniqueness. |
| Periodic DQ reconciliation | Full/snapshot scan phát hiện violations đã lọt qua ingest controls. | Có độ trễ theo lịch chạy, phải kiểm source coverage. |

Nhiều hệ thống cần **cả ingest-time protection lẫn periodic verification** vì source có thể ghi từ đường khác, mang dữ liệu legacy hoặc bị backfill ngoài pipeline chính.

### 8.3. Thiết kế business-key claim có transaction

Một bảng claim minh họa:

```sql
CREATE TABLE dq_current_key_claims (
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    order_no_norm text NOT NULL,
    authoritative_event_id text NOT NULL,
    current_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    PRIMARY KEY (
      source_name,tenant_id,order_no_norm
    )
);

CREATE TABLE dq_key_collision_cases (
    case_id text PRIMARY KEY,
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    order_no_norm text NOT NULL,
    first_event_id text NOT NULL,
    conflicting_event_id text NOT NULL,
    detection_snapshot_id text NOT NULL,
    case_state text NOT NULL,
    detected_at timestamptz NOT NULL
);
```

Khi xử lý một event mới có key:

```text
BEGIN TRANSACTION
  1. Insert/verify physical receipt idempotently.
  2. Check source identity and event version conflict.
  3. Resolve authorized current revision with revision fence.
  4. Validate immutable normalized business key.
  5. Try claim/update business key in durable store.
     - no owner: create claim for this source event.
     - same owner/source logical event: revision update.
     - different owner: create collision case + quarantine/HOLD.
  6. Store DQ outcome + outbox event in same transaction.
COMMIT
ACK message after durable commit
```

Một PostgreSQL pattern để claim lần đầu:

```sql
INSERT INTO dq_current_key_claims (
  source_name,tenant_id,order_no_norm,
  authoritative_event_id,current_revision,source_snapshot_id
) VALUES (
  :source,:tenant,:order_no_norm,
  :event_id,:revision,:snapshot_id
)
ON CONFLICT (
  source_name,tenant_id,order_no_norm
) DO NOTHING
RETURNING authoritative_event_id;
```

Nếu `RETURNING` không trả row, code **phải đọc claim hiện tại trong transaction và so authoritative event identity**, sau đó ghi collision evidence hoặc xử lý update của cùng owner. **`DO NOTHING` một mình không phải duplicate detection**, bởi nó lặng lẽ bỏ yêu cầu nếu không kiểm xung đột.

Trong môi trường concurrency, cần xử lý race giữa `INSERT` và `SELECT`, transaction isolation/locking phù hợp, retries và idempotent outbox; unique constraint là tuyến phòng thủ cuối chứ không thay một transaction/state-machine đúng. Không phụ thuộc “SELECT trước rồi INSERT sau” mà thiếu ràng buộc duy nhất.

### 8.4. Idempotency keys khác business keys

```text
Receipt idempotency:
  (source,physical_receipt_id)

Source event/version idempotency:
  (source,tenant,event_id,revision)

Business uniqueness:
  (source,tenant,normalized_order_no)

Collision-case idempotency:
  (rule_version,snapshot_scope,business_key,
   sorted_event_identity_set_digest)
```

Một `receipt_id` mới có thể giao lại **cùng event version**. Một `event_id` khác có thể mang **cùng business key**. Một revision mới có thể giữ **cùng event ID và business key** nhưng payload mới. **Không dùng một khóa cho tất cả các lớp idempotency/uniqueness.**

### 8.5. At-least-once, exactly-once và ACK sau commit

Message brokers thường có khả năng giao lại khi consumer crash. Một luồng an toàn:

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Java Consumer
    participant D as Durable DQ DB
    B->>C: event E04/v1
    C->>D: TX: receipt, identity, business-key claim
    D-->>C: Collision A/INV-002 committed
    C->>B: ACK after commit
    Note over C,D: Retry cannot erase collision evidence
```

Nếu ACK **trước** durable commit, crash có thể làm mất event và biến collision thành false PASS. Nếu broker giao lại **sau** commit nhưng trước ACK, idempotency state bảo vệ không tạo trùng collision case hoặc cộng thêm số events.

“Exactly-once” của một stream runtime không tự bảo đảm exactly-once trên **mọi external side effect** như database, email, downstream API. Cần transactional outbox/inbox, stable keys và replay policy phù hợp.

### 8.6. CDC updates, deletes và current-vs-history

Sự kiện E07/v2 giữ business key INV-005 nhưng đổi amount. Một consumer nhận v2 có thể:

1. Kiểm source revision mới hơn v1.
2. Giữ immutable key.
3. Update current amount500→550.
4. Không tăng current order count, không tạo duplicate.
5. Giữ historical v1 for audit.

Nếu `DELETE`/tombstone xóa E07 có authority:

- Current view có thể loại E07 theo domain state.
- Claim key `INV-005` có thể giải phóng, giữ tombstone hoặc dành vĩnh viễn tùy **reuse policy**.
- Historical duplicates vẫn được lưu theo as-of snapshot.
- Mọi indexed/aggregated metrics có **retraction/recompute**, không chỉ append.
- Nếu key được tái sử dụng sau khi xóa, cần hợp đồng effective-time rõ, không mặc định “cứ xóa là mã được cấp lại”.

### 8.7. Out-of-order versions và source authority

```text
09:00 receive E07/v2 amount550
09:01 receive E07/v1 amount500 (redelivery delayed)
```

Current vẫn phải là **v2**, không chọn `MAX(ingested_at)`. Nếu nguồn cho phép version gaps `v1→v3`, có thể cần tạm **WAITING_FOR_MISSING_REVISION** theo hợp đồng hoặc chấp nhận v3 khi source commit ordering chứng minh nó hoàn chỉnh. Không biến gaps thành một business duplicate.

Nếu cùng `event_id/revision` có hai payload khác nhau, cần **EVENT_VERSION_PAYLOAD_CONFLICT**. Source sequence/LSN/transaction ID, digest và schema version là căn cứ điều tra; ingest arrival order không tự là source truth.

### 8.8. State TTL và time-bounded uniqueness

Một state store không thể giữ mọi business key mãi mãi mà không có chính sách retention. Tuy nhiên xóa key quá sớm có thể khiến một order cũ được gửi lại trở thành “order mới” và thoát duplicate detection.

Cần phân biệt:

- **Transport dedupe TTL:** khoảng giữ source event/version idempotency để chống retry.
- **Business key uniqueness horizon:** toàn thời gian sống của order hoặc theo effective period của business contract.
- **Audit retention:** thời gian giữ evidence và historical collision decisions.
- **Late-event window:** khoảng mà source được phép gửi bản sửa hoặc backfill.

Không lấy broker retry retention 24 giờ làm uniqueness horizon nếu business keys phải duy nhất suốt nhiều năm. Muốn xóa state cũ, cần committed checkpoints/snapshots, durable claims hoặc partitioned historical uniqueness index có authority.

### 8.9. Partition theo khóa và global grouping

Nếu stream chia partitions theo `event_id` thì E02 và E04 (khác event IDs) có thể ở **hai shards khác nhau** dù cùng business key INV-002. Local Map của từng shard không thấy collision. Các chiến lược:

1. Repartition theo **canonical BusinessKey** trước uniqueness check.
2. Dùng centralized/transactional key registry.
3. Có batch reconciliation global với full key/identity coverage.

Một `COUNT(DISTINCT)` local cộng lại không bằng global distinct nếu một business key xuất hiện ở nhiều partitions. Sketches (như HLL) có thể ước lượng số keys để profiling, nhưng **không thay exact member IDs và evidence** khi cần quyết định quarantine.

### 8.10. Lỗi Kafka key, tenant và bảo mật

Một topic partition key có thể chứa tenant/order, dễ lộ thông tin khi gửi log/metrics nếu không kiểm. Nên:

- Encode partition key theo schema có version; không concat tùy ý các fields có ký tự phân tách.
- Giữ tenant isolation, authorization và PII masking.
- Đảm bảo same BusinessKey đến cùng authority/partition **nếu** dùng partition-local detection.
- Chú ý re-partition, topic migration và consumer group scaling làm thay đổi local state affinity.
- Đảm bảo recovery/rebalance restore state từ checkpoint và replay không nhân counts.

**Concurrency-safe không đồng nghĩa đúng nghĩa nghiệp vụ**: một transaction có thể nhất quán nhưng dùng key sai grain, vẫn tạo kết luận sai. Cần cả business contract và kỹ thuật.

## 9. Metric design và quality gates: công bố đúng cả duplicates lẫn coverage

### 9.1. Những con số phải có cùng snapshot

| Metric | Golden fixture | Ý nghĩa |
|---|---:|---|
| `physical_receipts_n` | 20 | Tổng physical deliveries. |
| `event_version_rows_n` | 18 | Unique source/event/version sau verified retries. |
| `verified_redeliveries_n` | 2 | Lượt giao thừa. |
| `current_logical_events_n` | 17 | Events current sau revision reconciliation. |
| `invalid_business_key_n` | 1 | E12 key NULL. |
| `eligible_business_key_events_n` | 16 | Current events có key hợp lệ. |
| `distinct_business_keys_n` | 11 | Scoped unique business identifiers. |
| `duplicate_groups_n` | 5 | Keys có ít nhất 2 current events. |
| `extra_occurrences_n` | 5 | Tổng `group_size−1`. |
| `affected_events_n` | 10 | Events thuộc duplicate groups. |
| `unique_only_events_n` | 6 | Events trong nhóm size1. |
| `payload_conflicts_n` | 0 | Same source/event/revision khác payload. |
| `immutable_key_change_n` | 0 | Same source/event across revisions đổi key. |

**Số lượng duplicate nhóm không thay được số event bị ảnh hưởng.** Một group size100 chỉ có một duplicate group nhưng có **99 extra occurrences và100 affected events**; nếu chỉ báo “1 nhóm lỗi” sẽ đánh giá thấp impact.

### 9.2. Denominator và trạng thái chưa đánh giá

Những tỷ lệ nên có tên và mẫu số rõ:

\[
\begin{aligned}
\mathrm{EligibleCoverage}
&=\frac{16}{17}=94{,}1176\ldots\%,\\
\mathrm{InvalidKeyRate}
&=\frac1{17}=5{,}8823\ldots\%,\\
\mathrm{ExtraOccurrenceRate}
&=\frac5{16}=31{,}25\%,\\
\mathrm{AffectedRecordRate}
&=\frac{10}{16}=62{,}5\%,\\
\mathrm{DuplicateGroupShare}
&=\frac5{11}\approx45{,}45\%.
\end{aligned}
\]

Nếu `eligible_n=0` và source manifest chưa final, không báo `0/0=0% duplicate`; dùng **NOT_EVALUATED_SOURCE_INCOMPLETE**. Nếu expected thật sự rỗng được chứng minh, báo **NOT_APPLICABLE_EXPECTED_EMPTY** theo policy.

Nếu canonicalization có event-version conflict, không dùng chỉ 16 eligible current events còn lại để báo “PASS uniqueness” cho toàn population. Khi một event bị quarantine, cần ghi `unknown/undetermined_n` để tránh mẫu số giả.

### 9.3. Uniqueness dimension và validity/completeness dimension độc lập

E12 có NULL order number. Nó nên tạo:

```text
DQ business key validity/completeness:
  E12 → INVALID_MISSING_BUSINESS_KEY

DQ scoped uniqueness:
  E12 → NOT_ASSESSED_NO_VALID_BUSINESS_KEY
```

Không dùng:

```text
NULL, NULL, NULL → one "duplicate NULL key" group
```

trừ khi domain contract thật sự coi NULL là một giá trị business identifier có ý nghĩa (hiếm trong order numbering). Một violation của **key validity** không tự chứng minh **duplicate identity**.

### 9.4. Quality gate theo mức độ quan trọng

Một policy ví dụ, không phải SLA bắt buộc cho mọi hệ thống:

```text
Critical order-header uniqueness:
  source manifest final and complete? otherwise HOLD
  event/version integrity verified? otherwise HOLD
  immutable key invariant satisfied? otherwise HOLD
  invalid business keys == 0? otherwise FAIL_VALIDITY
  duplicate business key groups == 0? otherwise FAIL_UNIQUENESS
  all applicable records evaluated? otherwise NOT_EVALUATED
  if all gates PASS → release eligible data
```

Golden fixture có **1 invalid key** và **5 duplicate groups**, nên **FAIL** cả validity/completeness và uniqueness. Nếu source manifest còn thiếu, có thể đồng thời có `NOT_EVALUATED_SOURCE_INCOMPLETE`; một subset không có duplicate **không** được công bố là cả nguồn đã unique.

Với profiling/WARN, có thể không chặn phát hành nhưng cần log affected records/IDs và owner response. Một business-controlled exception cần **reason, scope, expiry, approver, consumer impact** và không đổi historical metric từ FAIL thành PASS.

### 9.5. Một JSON kết quả có metadata rõ

```json
{
  "evaluation_run_id": "SYN-DQ-JAVA-008",
  "dataset": "synthetic_order_headers",
  "source_system": "SYN_ORDERS",
  "tenant_scope": ["A", "B"],
  "source_snapshot_id": "SYN-S1",
  "manifest_id": "SYN-EVENTS-17-FINAL",
  "source_event_grain": "source+tenant+event_id",
  "business_key_schema": ["source","tenant","normalized_order_no"],
  "normalization_version": "ORDER_KEY_V1",
  "rule_id": "DQ-ORDER-UNIQUE",
  "rule_version": "v1",
  "counts": {
    "physical_receipts": 20,
    "versioned_events": 18,
    "verified_redeliveries": 2,
    "current_events": 17,
    "valid_key_events": 16,
    "invalid_key_events": 1,
    "distinct_business_keys": 11,
    "duplicate_key_groups": 5,
    "extra_occurrences": 5,
    "affected_events": 10
  },
  "rates": {
    "eligible_coverage": 0.9411764705882353,
    "extra_occurrence_rate": 0.3125,
    "affected_record_rate": 0.625
  },
  "decision": {
    "status": "FAIL",
    "reason_codes": [
      "INVALID_BUSINESS_KEY",
      "DUPLICATE_BUSINESS_KEY"
    ],
    "publish_allowed": false
  },
  "evidence_ref": "restricted://synthetic/dq/order-unique-008"
}
```

Đây là **contract minh họa**, không phải response API thật. `source_snapshot_id`/`manifest_id` là nhãn giả lập. Production phải thực sự có expected source manifest/CDC cutoff phù hợp với source; không tự cho rằng `17 current events` là toàn bộ events đáng lẽ phải nhận chỉ vì `Map.size()==17`.

### 9.6. DQ metric không thể tách khỏi data profiling và lineage

Khi một group INV-006 có hai amounts1200 và1250, ngoài uniqueness cần điều tra:

- **Accuracy:** authoritative amount theo source/ledger nào?
- **Consistency:** tổng tiền ở customer order view và invoice ledger có khớp không?
- **Completeness:** có source event/version bị mất khiến current winner sai không?
- **Timeliness:** một event có đến sau cutoff hay không?
- **Validity:** order number có hợp lệ theo schema/source version không?

Chỉ có `duplicate_groups_n=5` chưa đủ RCA. Data profiling theo **tenant/source/day/batch**, check schema/identity và lineage của payload giúp tìm upstream bug thay vì chỉ xóa records downstream.

### 9.7. Phát hiện duplicate không đồng nghĩa giải quyết duplicate

Không được làm:

```text
detect collision → pick MAX(ingested_at) as winner
  → DROP other event → reset duplicate_groups=0 → PASS
```

Một resolver hợp lệ phải định nghĩa:

- **Who owns truth?** System of record hay human reviewer?
- **Decision criteria:** verified source commit order, business state, signed correction/merge.
- **Scope of correction:** current view, historical as-of, downstream references/foreign keys.
- **Reversibility/audit:** lưu cả hai event IDs, payload digests và revision IDs.
- **Revalidation:** sau correction/replay, chạy lại exact uniqueness và các quality rules phụ thuộc.

Nếu không có authority hoặc amounts khác nhau, **HOLD/REVIEW_PENDING** có thể là quyết định duy nhất an toàn.

## 10. Distributed monitoring: phát hiện duplicate trễ, source gaps và thay đổi theo thời gian

### 10.1. Đừng chỉ chạy uniqueness trong một batch đầu vào

Giả sử hôm nay E04 đến còn E02 đã vào kho hôm qua. Nếu Java chỉ nhóm các events nhận trong batch hôm nay, nhóm `INV-002` có size1 và trông **unique**, dù full current snapshot có E02/E04.

Cần **state qua batches** hoặc reconciliation theo authoritative source snapshot. Định nghĩa:

```text
batch_duplicate = same key appears >1 inside this batch
global_current_duplicate = same business key has >1
  authoritative current source events in full scope
```

Hai metric khác nhau. DQ gate cho business uniqueness thường cần **global current scope**, không chỉ batch-local set.

### 10.2. Event time và ingest time khác nhau

Một source event có `business_day=2026-12-08` nhưng `ingested_at=2026-12-10` vì backfill. Nếu uniqueness window dựa **business day**, partition filter theo ingestion day có thể bỏ mất một event cũ cùng key.

Hãy lưu:

```text
source_event_time
business_valid_from/business_day
source_commit_time/offset
receipt_ingested_at
as_of_evaluation
source_snapshot_id
```

Khi so records, dùng **time scope của business key contract**; khi quyết định snapshot visibility, dùng **source commit/snapshot authority**; khi đánh SLA, dùng arrival timing. Không trộn các timestamp thành một.

### 10.3. Missing source partition có thể che duplicates

Nếu một tenant partition thiếu, `COUNT(DISTINCT)` trên observed có thể báo keys unique nhưng business record trùng nằm ở partition bị mất. Source expected manifest nên độc lập:

```text
expected_partitions_n
observed_partitions_n
expected_event_ids_or_control_totals
observed_event_identity_coverage
missing_source_events
evaluation_coverage
```

Nếu expected manifest chưa final, uniqueness result trên subset phải ghi **PARTIAL/NOT_EVALUATED**, không biến thành PASS vì `duplicate_groups=0`.

### 10.4. Cross-window corrections

Một event E13 bị sửa `business_day` từ ngày08 sang ngày09 nhưng giữ order key INV-006. Nếu uniqueness đang áp theo per-day scoped rule, cần reconcile:

- **Old day08:** retract E13 contribution.
- **New day09:** add E13 và kiểm collision mới.
- **Historical views:** giữ old/new states theo authoritative revisions.
- **Global key uniqueness:** vẫn cùng business key nếu day không phải thành phần key; không làm thêm logical orders.

Nếu source key thực sự theo `(tenant,year,order_no)`, đổi year có thể là **immutable key mutation**, cần authorized rekey policy chứ không chỉ move partitions.

### 10.5. Kiểm “không có duplicate” cần bounded completeness

Một kiểm tra exact trên full **observed** snapshot có thể chứng minh:

```text
No duplicate business keys among observed canonical
  eligible events of source snapshot S1.
```

Nó **không** tự chứng minh:

```text
No duplicate business keys among all source events
  that were expected by business deadline.
```

Điều thứ hai cần expected manifest/producer completeness/finality và rule evaluation coverage. Với duplicates là rule zero-tolerance, một observed collision đã đủ chứng minh FAIL; nhưng **zero observed collisions không đủ chứng minh toàn nguồn PASS** khi dữ liệu chưa đầy đủ.

### 10.6. Approximate cardinality chỉ dùng đúng mục đích

HyperLogLog có thể ước lượng `COUNT(DISTINCT business_key)` để giám sát xu hướng rất lớn và giảm memory; nó **không cung cấp exact member IDs** hay bằng chứng chắc chắn rằng hai events có cùng key. Nếu release gate yêu cầu uniqueness exact, cần hash/group comparison đầy đủ hoặc durable keyed state.

Sampling cũng có thể **bỏ sót duplicate hiếm**; một sample không thấy collision không chứng minh không có collision trong population. Có thể dùng sampling/sketches để **ưu tiên điều tra**, công bố RSE/CI đúng loại nếu có, nhưng không tự đổi exact gate thành approximate PASS.

### 10.7. Benchmark: tối ưu nhưng vẫn bảo toàn key groups

Một benchmark hợp lệ phải so:

```text
same source snapshot/manifest
same canonicalization & event revision contract
same BusinessKey schema + normalization version
same tenant/day/scope
same exact group members and invalid key IDs
same duplicate metrics/denominators/reason codes
same security boundary
```

Đo `physical bytes,CPU,memory/shuffle,p50/p95 latency,conflict backlog,revision replay latency`. Khi so Java local grouping với distributed grouping, không tuyên bố performance cải thiện nếu **mất các collision cross-shard** hoặc rút ngắn state TTL trái business contract.

## 11. Runbook xử lý trùng lặp nghiệp vụ trong pipeline Java

### 11.1. Từ phát hiện đến điều tra

Một runbook thực tế nên theo đúng thứ tự:

1. **Khóa ngữ cảnh:** source/tenant/business grain, source snapshot, cutoff, rule version và normalization version.
2. **Xác minh source completeness:** manifest/partition control totals đầy đủ và evaluator đã chạy xong chưa?
3. **Đối chiếu transport:** physical receipts, exact retries và lỗi same-version payload conflicts.
4. **Đối chiếu revisions:** các events hiện hành đã được chọn theo authoritative version/LSN chưa?
5. **Kiểm immutable-key violations:** có source-rekey chưa được chấp thuận không?
6. **Kiểm invalid key:** missing/blank/invalid business keys được quarantine/report riêng.
7. **Nhóm current eligible events:** lấy exact group members, keys và count.
8. **Phân loại collision:** identical business content, conflicting attributes, multi-source mirror hoặc order-line granularity error.
9. **Xác định owner và impact:** nguồn nào chịu trách nhiệm, consumers nào đã nhận dữ liệu?
10. **Áp chính sách resolution nếu có:** merge/link/delete/hold bằng source authority, không chọn winner theo arrival time.
11. **Replay có kiểm soát:** ghi audit history, giữ old/new revisions và idempotent alerts/outbox.
12. **Re-evaluate quality gates:** uniqueness, completeness, accuracy, consistency và consumer reconciliation.

### 11.2. Khi một hệ thống báo quá nhiều duplicate groups

Nếu số nhóm trùng tăng bất thường:

- Kiểm có bỏ `tenant/source/legal_entity/fiscal_year` khỏi composite business key không.
- Kiểm order-line grain bị chấm bằng order-header key.
- Kiểm event revisions đang bị coi là independent events.
- Kiểm normalization quá mạnh, đặc biệt dấu gạch nối, Unicode, casefold và empty strings.
- Kiểm source mapping changes/rekey migration.
- Kiểm stream rebalance/replay đang nhân source events hay chỉ nhân physical receipts.
- Đối chiếu golden fixture và exact member IDs trước khi nới threshold.

**Đừng vội tăng tolerated duplicates từ0 lên5** để dashboard hết đỏ; business-key schema drift có thể là một lỗi nghiêm trọng ở tầng định danh.

### 11.3. Khi count duplicate giảm đột ngột sau một lần deploy

Một giảm từ5 nhóm xuống0 có thể do:

```text
good cause:
  source đã sửa bug và authorized corrections được ghi nhận.

bad causes:
  Map.put() chỉ giữ một event per business key.
  DISTINCT ON raw_order_no đã xóa evidence.
  thêm amount/status vào BusinessKey.
  chỉ quét một partition/tenant thay vì full scope.
  bỏ nhóm invalid/unavailable khỏi denominator.
  canonicalizer nhận conflict nhưng silent skip.
```

Trước khi kết luận chất lượng tăng, kiểm **group membership oracle, source expected coverage, invalid/unknown counts, source snapshot và sự khác biệt trong rule/normalization version**.

### 11.4. Khi E13 và E14 cùng khóa nhưng amount khác

Golden:

```text
A/INV-006:
  E13/v1 amount=1200
  E14/v1 amount=1250
```

Việc amount khác nhau **không làm business key khác nhau**, đồng thời **không chứng minh tự động** nên lấy bản nào. Quy trình:

1. Ghi collision case với cả hai event identities, payload/source digests và amounts.
2. Kiểm system of record, source commit IDs, authoritative order header, external invoice/ledger references.
3. Xác định là duplicate ingestion, duplicate business creation hay hai entities dùng nhầm mã.
4. Nếu có approved correction, dùng event revision/alias/merge có audit và cập nhật downstream FK/aggregates.
5. Nếu chưa xác định, **REVIEW_PENDING/HOLD**; không dùng `MAX(amount)` hoặc `MAX(ingested_at)` chọn winner.
6. Re-run affected rules và control totals trên updated snapshot.

### 11.5. Khi E07/v2 xuất hiện trước E07/v1

Nếu worker nhận v2 trước, rồi v1:

- Source event identity vẫn `E07`, revision v2 current nếu source order authoritative.
- v1 chỉ đi vào history, không tạo thêm current order.
- Business key across revisions phải là `A/INV-005`.
- Replay không được giảm current amount550 thành500 chỉ vì v1 đến sau.
- Monitoring nên tách `late_revision_delivery` khỏi business duplicate.

Nếu source source-version contract không được xác nhận, có thể HOLD thay vì tự đoán thứ tự cập nhật từ wall clock.

### 11.6. Khi record E12 thiếu business key

```text
B/E12/v1 rawOrderNo=NULL
amount=1100
```

Nó là một **current event** và phải tiếp tục được đối soát/giữ audit. Nhưng nó không có một scoped valid BusinessKey để đánh giá uniqueness:

```text
invalid_business_key_n += 1
eligible_business_key_n unchanged
unique_key_group membership = none
quality outcome = FAIL_REQUIRED_BUSINESS_KEY
uniqueness applicability = NOT_ASSESSED_INVALID_KEY
```

Không coi E12 là business duplicate của bất kỳ NULL khác; không bỏ E12 khỏi `current_logical_events_n` để tạo cảm giác source hoàn toàn hợp lệ.

### 11.7. Khi Kafka/queue giao cùng event nhiều lần

Ví dụ r19 là E16/v1 gửi lại:

- `physical_receipts_n` tăng1.
- `verified_redeliveries_n` tăng1 nếu payload cùng version identical.
- `event_version_rows_n`, `current_events_n` và `duplicate_groups_n` **không đổi**.
- Event ack/offset/receipt ledger và outbox phải idempotent.
- Không tạo collision case cho E16 nếu chỉ có một current logical event INV-008.

Nếu retry mang amount9999 dưới cùng E16/v1, nó **không phải verified retry**, cần payload conflict. Không cho “idempotent skip theo ID” che payload bất đồng có thể là integrity/security incident.

### 11.8. Khi một business key đổi sau correction

Giả sử E07/v3 gửi `INV-999`:

```text
old authoritative event: E07/v2 → A/INV-005
new source revision:      E07/v3 → A/INV-999
```

Nếu hợp đồng khóa bất biến, Java báo **IMMUTABLE_BUSINESS_KEY_CHANGED**, HOLD và review rekey authority. Nếu domain chấp thuận rekey, cần một bảng mapping old→new có effective time, source commit sequence, approvals và consumer lineage. Không sửa `raw_order_no` trong lịch sử rồi làm biến mất vi phạm ban đầu.

### 11.9. Khi duplicate nằm ở hai shards khác nhau

Hai events E02/E04 có thể đi hai partitions. Một local batch scan của shard1 chỉ thấy E02, shard2 chỉ thấy E04; cả hai “unique” tại chỗ.

- Kiểm partition key có phải canonical business key không.
- Kiểm global key registry/claim uniqueness.
- Đối chiếu snapshot inventory và cross-shard sort/group.
- Nếu state bị restore sau rebalance, replay phải idempotent.
- Nếu thiếu source partition, HOLD vì uniqueness trên observed subset chưa đủ.

**Một Java Map đúng thuật toán trên phạm vi sai vẫn cho kết luận chất lượng sai.**

### 11.10. Theo dõi business-key collision và độ trễ điều tra

Operational dashboard nên có:

```text
current_duplicate_key_groups
current_affected_event_count
extra_occurrence_count
invalid_key_count
identity_payload_conflict_count
immutable_key_change_count
pending_review_cases
case_age_p50_p95,oldest_open_case_age
recovered/reconciled_case_rate
source_manifest_coverage
current_evaluation_coverage
redelivery_rate,revision_out_of_order_rate
incident_owner,consumer_impact,rule_version
```

Phải phân biệt **current snapshot metrics** với **số cases lịch sử đã từng tạo**. Một nhóm duplicate tồn tại qua 30 lần evaluator chạy không nên bị đếm là 30 duplicate groups current; nếu muốn historical incident detections thì dùng metric khác.

### 11.11. Bảo vệ evidence và dữ liệu nhạy cảm

Một collision key có thể chứa invoice number, customer reference hoặc merchant identifiers. Không đẩy raw key/amounts vào chat, pager hay public dashboard nếu không có quyền:

- Lưu case IDs, metrics aggregate và restricted evidence refs.
- Row-level security/tenant isolation cho cả current key registry lẫn history.
- Mask/parameterize logs; không log raw payload hoặc customer PII khi không cần.
- Theo dõi ai được quyền approve merge/delete, có audit và dual control khi rủi ro cao.
- Chỉ xuất data thật vào nhóm giải quyết sự cố đã được ủy quyền.

**An toàn dữ liệu không đối lập với auditability:** có thể lưu đầy đủ evidence trong kho bảo mật và chỉ hiển thị opaque IDs/digests có thể truy xuất khi được cấp quyền.

## 12. Những anti-patterns cần loại bỏ trước khi triển khai

### 12.1. `Map.put(key,row)` làm mất bản ghi

Nếu dùng:

```java
Map<String,Event> lastWins=new HashMap<>();
for (Event e : currentEvents) {
    lastWins.put(e.rawOrderNo(),e);
}
```

thì Java âm thầm **thay thế** một event khi key lặp và có thể giảm `duplicate_groups_n` xuống0. Đây là **data loss trong quality pipeline**. Muốn phát hiện, dùng `Map<BusinessKey,List<Event>>` hoặc count/claim ledger, không chọn survivor trước khi tạo evidence.

### 12.2. `Set<Event>` không phải uniqueness theo business key

Java `record.equals` so mọi component. E02 và E04 có event IDs khác nhau nên **không bằng nhau**, dù same BusinessKey. Một `HashSet<Event>` chỉ loại exact record duplicates theo full value equality, không đo đúng business uniqueness.

### 12.3. Dedupe bằng raw payload hash mà không có source identity

Hai đơn khác nhau có thể có amount, customer, timestamp giống nhau. Hash payload trùng không đủ chứng minh same source event. Ngược lại, cùng order qua revision có payload khác. Cần **source event identity, revision và business key** đúng vai trò. Raw digest có ích để xác minh retry, không thay business uniqueness.

### 12.4. Lấy `MAX(ingested_at)` làm authoritative revision

Một bản tin E07/v1 có thể đến sau v2 do queue replay. Nếu chọn latest ingestion làm current, code sẽ khôi phục amount500 sai thay vì550. Dùng source-authoritative revision/LSN.

### 12.5. Coi mọi NULL key là trùng nhau

Không có khóa để định danh không chứng minh hai business entities là một. Các records thiếu mã phải tạo `INVALID_MISSING_BUSINESS_KEY` và không biến thành một “duplicate NULL group”.

### 12.6. Normalize bằng locale hoặc regex không được duyệt

`toUpperCase()` phụ thuộc default locale; `replaceAll("[^A-Z0-9]","")` có thể xóa dấu có nghĩa; `strip()` và `BTRIM()` có thể khác đối với Unicode whitespace. Test SQL–Java parity và phiên bản normalization, không phụ thuộc môi trường tùy ý.

### 12.7. Dùng exact current snapshot nhưng gọi là source-complete

Một `Map.size()` trên rows đã nhận không cho biết producer có gửi đủ partitions/events. Nếu source manifest chưa final hoặc pipeline bỏ source shard, một báo cáo zero duplicates có thể là false-green. Cần independent source completeness.

### 12.8. Chạy local Map trên parallel workers rồi cộng kết quả

Hai keys trùng ở hai workers đều size1 tại chỗ; cộng local duplicate groups được0, global đúng1. Phải partition theo business key hoặc dùng global keyed state.

### 12.9. Gán duplicate resolver là “giữ bản lớn hơn”

E13 amount1200, E14 amount1250; việc chọn MAX amount không có căn cứ để khẳng định đơn hàng thật là1250. Duplicates có thể là fraud/data-entry mistake/legitimate reissue; cần source-of-truth và approval.

### 12.10. Làm rỗng nhóm lỗi bằng `DISTINCT` trước khi tính metric

`SELECT DISTINCT business_key` luôn trả một row per key. Sau đó `HAVING COUNT(*)>1` sẽ không bao giờ thấy duplicate — lỗi rất dễ che khi pipeline chỉ xuất danh sách keys thay vì member events. Chấm uniqueness **trên canonical source events**, chưa resolution.

### 12.11. Đồng nhất duplicate group count với số bản ghi lỗi

Nếu một key có100 events, `duplicate_groups=1` nhưng `affected_events=100,extra=99`. Metrics phải có cả group counts và member counts/denominator. Đừng dùng một số không định nghĩa rõ để so SLA.

### 12.12. ACK broker trước transaction commit

Nếu ACK rồi worker crash trước khi ghi event/collision case, dữ liệu có thể mất vĩnh viễn và uniqueness false PASS. Ưu tiên durable commit rồi ACK, idempotent replay và outbox; không hứa exactly-once tuyệt đối nếu external side effects không được bao phủ.

### 12.13. Bỏ historical revisions khi mới nhận v2

Nếu xóa v1 khỏi source ledger, không thể chứng minh vì sao E07 current amount550, khi nào nó đổi và liệu business key có bất biến qua toàn bộ revisions. Giữ history theo retention/permission và current state riêng.

### 12.14. Xóa business-key claim quá sớm theo TTL của broker

Business identity có thể unique nhiều năm; broker retries chỉ kéo dài vài ngày. TTL quá ngắn có thể tạo false negatives khi backfill hoặc migration. TTL uniqueness phải theo **business reuse horizon**, không copy default queue retention.

### 12.15. Sai scope khi tính uniqueness và validity

Nếu bỏ tenant, A/INV-001 và B/INV-001 bị false-positive; nếu loại invalid E12 khỏi `current_n`, `eligible coverage` bị thổi phồng. Phải báo **scope và numerator/denominator** cho mỗi metric.

### 12.16. Chỉ test totals thay vì exact group membership

Một thuật toán có thể vẫn báo **5 duplicate groups** nhưng gộp sai E01/E08 và bỏ qua E05/E06. Golden tests phải so đúng `(BusinessKey, event members, reason codes)`, không chỉ group count.

## 13. Bài thực hành

Các bài 1–9 dùng **golden fixture mục 4**, trừ khi đề nói đây là **biến thể riêng**. Những mutations không cộng dồn. Bài 10 là thiết kế production tổng hợp. Khi trả lời, phân biệt **event/receipt/business grain**, snapshot và authority, đồng thời tính đúng **mẫu số**, không chỉ một Boolean `duplicate`.

### Bài 1 — Định danh và khóa nghiệp vụ bất biến

1. Giải thích sự khác nhau giữa `receipt_id`, `event_id`, `event_revision` và `BusinessKey`.
2. Khi một broker giao lại E16/v1, các counts ở bốn tầng thay đổi thế nào?
3. E07/v1 và E07/v2 có phải hai business orders không? Vì sao?
4. Tại sao `amount` không nên nằm trong business key của order header?
5. A/INV-001 và B/INV-001 có collision không theo contract của fixture?
6. Nếu invoice number chỉ unique trong `(legal_entity,fiscal_year)`, composite key cần gì?
7. Nếu bảng có surrogate auto-increment `id` unique, có tự chứng minh order_number không trùng không?
8. Một source có thể đổi mã đơn theo revision thì nên làm gì với khái niệm immutable key?
9. Phân biệt business-key collision và duplicate entity thật cần source-of-truth review.

### Bài 2 — Golden fixture: counts và groups

1. Có bao nhiêu physical receipts, verified retries và distinct source event/version tuples?
2. Có bao nhiêu superseded revisions và authoritative current events?
3. Liệt kê current event bị invalid key và reason.
4. Tính current eligible events và distinct scoped business keys.
5. Liệt kê chính xác năm `BusinessKey` bị trùng cùng member event IDs.
6. Nhóm nào có amount disagreement? Hai amounts là bao nhiêu?
7. E07 có mặt trong duplicate group nào không?
8. Vì sao E01/E08 không thuộc cùng duplicate group dù raw order number giống nhau?
9. Tính `extra_occurrences_n, affected_events_n, unique_only_events_n`.
10. Kiểm các conservation equations 20=18+2,18=17+1,17=16+1,16=11+5 và16=10+6.

### Bài 3 — Tỷ lệ chất lượng và mẫu số

1. Tính ExtraOccurrenceRate với denominator eligible.
2. Tính AffectedRecordRate.
3. Tính DuplicateGroupShare.
4. Tính InvalidBusinessKeyRate với denominator current.
5. Tính EligibleCoverage và giải thích nó không đồng nghĩa UniquenessRate.
6. Vì sao `20−11` không là số business duplicates hợp lệ?
7. Tính raw, current và eligible amount totals.
8. Nếu `eligible_n=0` nhưng manifest unavailable, có nên báo uniqueness PASS=100% không?
9. Nếu một group có 100 current events, counts group/extra/affected là bao nhiêu?
10. Có thể nói “5 duplicate groups ⇒ 5 records sai” không? Giải thích.

### Bài 4 — Java model và canonicalization

1. Vì sao Java `BusinessKey` là `record(source,tenant,normalizedOrderNo)`?
2. `EventVersionKey` và `EventIdentity` khác nhau chỗ nào?
3. Mục đích của `dedupeVersions` và `latestCurrentEvents`?
4. Vì sao `dedupeVersions` kiểm payload equality trước khi nhận retry?
5. Source E07/v1 đến sau v2: current nên là version nào?
6. Khi E07/v3 đổi `INV-005→INV-999`, expect lỗi gì?
7. Tại sao `Map<BusinessKey,List<Event>>` an toàn hơn `Map<BusinessKey,Event>` trong detector?
8. Nếu `Event.equals` so cả amount và ID, E13/E14 có bị coi là bằng nhau không? Điều đó liên quan gì uniqueness?
9. Vì sao code sort `DuplicateGroup` và member refs trước output?
10. Nếu đổi source/tenant normalization version giữa hai lần chạy, có nên so counts như thể cùng rule?

### Bài 5 — Chuẩn hóa key và false results

1. Viết normalized order number của `" inv-004 "` và `"inv-003 "` theo ORDER_KEY_V1.
2. Vì sao thiếu normalization sẽ làm giảm số duplicate groups?
3. Vì sao bỏ mọi dấu gạch nối có thể gây false positive?
4. `toUpperCase()` default locale có rủi ro gì? Hướng xử lý?
5. Tại sao SQL `BTRIM/UPPER` và Java `strip/toUpperCase(ROOT)` cần parity tests?
6. Một order có ba order lines. Khóa đúng cho line-level uniqueness có thể là gì?
7. Khi key null, có được gộp tất cả null rows thành một nhóm duplicate không?
8. Nếu business key là natural key nhưng có thể tái sử dụng sau khi đóng order, cần định nghĩa thêm yếu tố gì?
9. Vì sao dùng hash 32-bit làm key cuối cùng có thể tạo collision giả?
10. Nếu nguồn gắn cùng mã đơn cho hai thực thể thật, detection biết được điều gì và chưa biết điều gì?

### Bài 6 — SQL và database constraints

1. Vì sao `SELECT DISTINCT ON (tenant,order_no)` trước metric có thể che duplicate?
2. Tại sao `version_profiles` phải nhóm theo source/tenant/event/revision?
3. `COUNT(DISTINCT ROW(order_no,amount))` phát hiện gì? Chưa chứng minh gì?
4. `ROW_NUMBER() PARTITION BY source,tenant,event ORDER BY revision DESC` có mục đích gì?
5. Trong SQL, `UPPER(BTRIM(raw_order_no))` trả gì cho E06, E17 và E12?
6. Vì sao `GROUP BY(source,tenant,canonical_order_no) HAVING COUNT(*)>1` phải áp sau canonicalization?
7. Nếu SQL có `payload_conflicts=1` nhưng summary duplicate groups=4, có được xem là PASS không?
8. Unique constraint trên `(source,tenant,order_no_norm)` có thể bảo vệ điều gì và không bảo vệ điều gì?
9. `ON CONFLICT DO NOTHING` đơn độc có đủ tạo audit collision case không?
10. Vì sao `NOT NULL`/invalid-key control phải đi kèm UNIQUE?

### Bài 7 — Concurrency, idempotency và distributed state

1. W1 xử lý E02 và W2 xử lý E04 trong hai JVM. Local Maps có phát hiện global collision không?
2. Khi hai workers cùng claim A/INV-002, DB unique constraint giải quyết race theo hướng nào?
3. Phân biệt receipt idempotency key, source event-version key và business uniqueness key.
4. Vì sao ACK broker trước durable commit có thể làm mất collision?
5. Khi broker retry sau commit, phải giữ những counts nào không đổi?
6. Khi stateful stream partition theo event_id, tại sao E02/E04 dễ bị tách shard?
7. Có thể cộng local `COUNT(DISTINCT business_key)` ở hai shards để có global distinct không?
8. Vì sao `ConcurrentHashMap` không tự sửa concurrency giữa các service instances?
9. Nêu hai nguy cơ khi state TTL ngắn hơn business key reuse horizon.
10. Một job outbox thất bại sau DB commit cần replay thế nào để không tạo hai incidents?

### Bài 8 — CDC revisions, deletes và business rekey

1. E07/v1 amount500, v2 amount550: current amount và historical evidence là gì?
2. Nếu v1 được giao lại sau v2, current có đổi không?
3. Nếu E07/v3 amount600, key giữ INV-005, nó có tạo duplicate group mới không?
4. Nếu v3 đổi key thành INV-999, hệ thống nên làm gì?
5. Khi một event được DELETE, business-key claim được giải phóng khi nào?
6. Nếu một correction chuyển business_day từ08 sang09, cần cập nhật những partitions nào?
7. Nếu source bỏ event_id revision number và chỉ có arrival order, có nên tự chọn latest ingestion làm authoritative không?
8. Nếu cùng event_id/version có payload khác nhau, có thể coi một bản là retry rồi xóa bản còn lại không?
9. Vì sao phải giữ historical as-of metrics khi một duplicate được sửa?
10. Khi source partition cuối chưa tới, uniqueness result của current observed rows phải ghi trạng thái nào?

### Bài 9 — Incident response và quality gates

1. Golden fixture kích hoạt những rule failures nào?
2. E13 và E14 có amount khác, có được chọn MAX(amount) làm winner không?
3. Nếu số duplicate groups từ5 về0 sau deploy, nêu bốn nguyên nhân kỹ thuật có thể sai.
4. Nếu source manifest chưa có, `duplicate_groups=0` có đủ xác nhận PASS không?
5. Một collision key được report mỗi phút trong 30 phút, có nên tạo 30 incidents không?
6. Có thể tự động thay `FAIL_UNIQUENESS` thành PASS khi on-call ACK alert không?
7. Những fields nào cần giữ trong collision evidence cho RCA?
8. Khi xuất dashboard cho đa tenant, cần lưu ý bảo mật gì?
9. Nếu code Java báo 5 duplicate groups nhưng member IDs khác oracle, kết quả có đáng tin không?
10. Phân biệt `REVIEW_PENDING` với `RESOLVED` và `SOURCE_INCOMPLETE`.

### Bài 10 — Thiết kế hệ thống nhiều nguồn

Một hệ thống nhận đơn hàng từ API, CDC ERP và queue, có nhiều tenants, đơn hàng có line-items, corrections, soft deletes và bulk backfills. Hãy:

1. Chọn source event ID và business key theo **order-header grain**, bao gồm scope hợp lệ.
2. Thiết kế một separate key cho **order-line uniqueness**.
3. Đề xuất canonicalization/normalization rules và version metadata.
4. Viết pipeline Java từ raw receipts đến duplicate collision cases.
5. Thiết kế database constraints/claims để bảo vệ concurrent writes.
6. Đề xuất behavior cho same event/version different payload, source revision thay amount và revision thay business key.
7. Thiết kế CDC tombstone/rekey và state TTL theo business horizon.
8. Đặt release gates và các trường `NOT_EVALUATED` khi source/reference/manifest thiếu.
9. Nêu ít nhất 20 audit fields cho evaluation/collision evidence.
10. Thiết kế benchmark/shadow canary, stop/rollback conditions và operations runbook sau rollout.

## 14. Đáp án và hướng dẫn giải

### 14.1. Bài 1 — Tầng định danh

1. `receipt_id` là **một lần nhận**; `event_id` định danh sự kiện ở source/tenant scope; `revision` là phiên bản của source event; `BusinessKey` định danh **order-header nghiệp vụ** theo source/tenant/order number đã chuẩn hóa. Chúng không có cùng grain.
2. Retry E16/v1 tăng **physical receipts +1** và **verified redelivery surplus +1** nếu payload giống hệt, nhưng **event-version count**, **current logical event count** và **business-key count/duplicates** đều không đổi.
3. E07/v1→v2 là một logical event `E07` có source revision mới. Chỉ v2 còn hiệu lực trong current snapshot; v1 là history, không phải business duplicate.
4. Amount có thể sửa hợp lệ mà order identity giữ nguyên; thêm amount vào key sẽ làm bỏ sót E13/E14 có same order number nhưng amounts1200/1250, đồng thời khiến corrections tạo identities giả.
5. **Không.** Tenant A và tenant B là hai namespaces độc lập theo hợp đồng. `BusinessKey(A,INV-001) != BusinessKey(B,INV-001)`.
6. Nếu `invoice_no` được reset theo năm/pháp nhân, business key có thể `(legal_entity,fiscal_year,invoice_no)` và cần áp đúng effective time; không chỉ dùng invoice number.
7. Surrogate `id` chỉ unique database row ID. Hai rows có `id=101` và102 vẫn có thể cùng `order_no=INV-002`; cần business uniqueness check/constraint.
8. Nếu business key có thể thay, hãy chọn stable source UUID/entity ID hoặc quản lý **rekey/alias history có authority**; không dùng phép `record` immutable để “ép” source key không đổi.
9. Collision là **hai current logical events có cùng key theo rule**; chưa chắc hai physical/business entities thực tế là một. Resolution đòi source-of-truth evidence, authority và thường human review.

### 14.2. Bài 2 — Counts và exact member groups

```text
physical receipts=20
source event versions=18
verified retries=2 (r19/r17 and r20/r12)
superseded revisions=1 (E07/v1)
authoritative current logical events=17
invalid current key=1 (B/E12/v1, NULL order number)
eligible current events=16
distinct scoped business keys=11
duplicate groups=5
extra occurrences=5
affected events=10
unique-only events=6
```

Năm nhóm:

| BusinessKey | Members | Count |
|---|---|---:|
| `(SYN_ORDERS,A,INV-002)` | E02/v1,E04/v1 | 2 |
| `(SYN_ORDERS,A,INV-004)` | E05/v1,E06/v1 | 2 |
| `(SYN_ORDERS,A,INV-006)` | E13/v1,E14/v1 | 2 |
| `(SYN_ORDERS,B,INV-002)` | E09/v1,E10/v1 | 2 |
| `(SYN_ORDERS,B,INV-003)` | E11/v1,E17/v1 | 2 |

Chỉ nhóm **A/INV-006** có amount disagreement **1200 vs1250**. E07 current v2 trong **A/INV-005 group size1**, không là duplicate. E01 và E08 có cùng raw `INV-001` nhưng **khác tenants**, nên là hai keys.

Conservation:

\[
20=18+2,\quad
18=17+1,\quad
17=16+1,\quad
16=11+5,\quad
16=10+6.
\]

Mỗi đẳng thức nói về một bước lọc/chuẩn hóa khác nhau. Thấy totals đúng **không đủ**; phải xác nhận exact member IDs và reason codes.

### 14.3. Bài 3 — Denominators và amounts

\[
\begin{aligned}
\mathrm{ExtraOccurrenceRate}
&=5/16=31{,}25\%,\\
\mathrm{AffectedRecordRate}
&=10/16=62{,}5\%,\\
\mathrm{DuplicateGroupShare}
&=5/11\approx45{,}45\%,\\
\mathrm{InvalidKeyRate}
&=1/17\approx5{,}88\%,\\
\mathrm{EligibleCoverage}
&=16/17\approx94{,}12\%.
\end{aligned}
\]

Eligible coverage là mức độ **có khóa đủ để kiểm uniqueness**, không nói key có duy nhất hay không. DuplicateGroupShare có denominator **11 key groups**, không **16 records**, nên không được gọi là “45,45% bản ghi lỗi”.

`20−11=9` là sai vì 20 receipts gồm hai exact transport retries, một superseded revision và một event không có business key. Đếm extra đúng trên **16 eligible current events** là `16−11=5`.

Amount totals:

```text
raw physical receipts sum=15900
current logical events sum=13000
eligible-key current events sum=11900
invalid E12 amount=1100
raw extra over current=2900
  E07/v1 500 + E16 retry 1400 + E11 retry 1000
```

Nếu `eligible_n=0` và manifest chưa có, **không** báo 100% uniqueness hay 0% duplicate; báo `NOT_EVALUATED_SOURCE_INCOMPLETE`. Nếu group có100 current events cùng key, nó tạo **1 duplicate group, 99 extra occurrences và100 affected events**.

“5 duplicate groups ⇒5 records sai” không chính xác: fixture có **10 records thuộc nhóm collision**, còn số **5 extra** chỉ là mức thấp nhất phải được giải quyết để còn một record per key; chọn những records cụ thể phải có resolution policy.

### 14.4. Bài 4 — Java identity và revision pipeline

1. `BusinessKey` là `record` trên đúng ba thành phần source/tenant/normalizedOrderNo, để equality/`hashCode` có ngữ nghĩa business key trong immutable value object.
2. `EventVersionKey` gồm `EventIdentity` cộng `revision`; `EventIdentity` không chứa revision, dùng để nhận ra các phiên bản của **cùng** source event.
3. `dedupeVersions` gộp verified repeated receipts của same version; `latestCurrentEvents` chọn một authoritative revision per source event và kiểm immutable key qua revisions.
4. Payload khác dưới cùng event/version có thể là corruption, nguồn ghi sai revision hoặc tấn công; bỏ bằng key mà không so payload sẽ che **EVENT_VERSION_PAYLOAD_CONFLICT**.
5. E07/v2 current dù v1 đến muộn hơn; source revision thắng ingestion order nếu source version authoritative.
6. E07/v3 đổi key `INV-005→INV-999` gây **IMMUTABLE_BUSINESS_KEY_CHANGED** và yêu cầu review/rekey authority.
7. `Map<BusinessKey,List<Event>>` giữ **mọi independent current events** và member evidence. `Map<BusinessKey,Event>` có thể ghi đè và mất chính records cần kiểm.
8. `Event.equals` so eventId và các fields nên E13/E14 khác nhau, dù có same business key `A/INV-006`. Muốn uniqueness, nhóm bằng `BusinessKey`, không dùng full event equality.
9. Sort theo tenant/business key và member refs cho deterministic output/tests, không phụ thuộc iteration order của `HashMap`.
10. Normalization version/source scope đổi là **rule version/semantics đổi**. Phải chạy cross-version parity, ghi config và không so hai metrics như thể trên cùng phép đo.

### 14.5. Bài 5 — Chuẩn hóa và bẫy false results

1. `" inv-004 "→"INV-004"`, `"inv-003 "→"INV-003"` sau `strip()` và `toUpperCase(Locale.ROOT)`.
2. Không normalize sẽ tách E05/E06 hoặc E11/E17 thành các keys khác nhau và **bỏ sót hai nhóm duplicate** trong fixture, nếu các nhóm khác giữ nguyên.
3. Domain có thể phân biệt `INV-A-01` và `INVA-01`; bỏ dấu hyphen tùy tiện làm hai keys nhập một → false positive.
4. `String.toUpperCase()` mặc định locale có thể đổi case mapping tùy môi trường. Nếu domain case-insensitive theo invariant chung, dùng `Locale.ROOT` cùng policy được duyệt và test Unicode.
5. Java `strip` và SQL `BTRIM` xử lý khoảng trắng theo implementation khác nhau, case mapping/collation cũng có thể khác; cần golden Unicode/locale test, một normalization contract/version được thống nhất.
6. Với order lines, key có thể là `(source,tenant,order_number,line_number)`; không nhóm tất cả lines vào một order-header duplicate.
7. **Không.** NULL key tạo `INVALID_MISSING_BUSINESS_KEY` và uniqueness not-assessed; không chứng minh hai thực thể cùng identity.
8. Khi key được reuse theo thời gian, cần **effective-time/lifecycle contract hoặc scope mở rộng** (fiscal year, entity/period) và temporal uniqueness policies.
9. Hash32-bit có khả năng collision giữa các key khác nhau; lưu **chỉ hash** làm authoritative ID có thể gộp nhầm. Java `HashMap` còn so equals, nhưng DB dùng hash-only unique key là rủi ro riêng.
10. Detection biết **có collision dưới invariant hiện hành**, chưa biết authoritative business entity truth hoặc bản nào nên merge/delete. Cần source/master reference và review.

### 14.6. Bài 6 — SQL đối chiếu và UNIQUE constraints

1. `DISTINCT ON (tenant,order_no)` giữ một row của mỗi business key, làm **mất các source event members** trước khi đo. Một query sau đó không thể tái tạo đúng collision counts và evidence.
2. `version_profiles` nhóm theo `(source,tenant,event_id,revision)` để phân biệt same-version retry với revision mới. Nếu bỏ revision, E07/v1 và E07/v2 có payload khác sẽ bị báo conflict sai.
3. `COUNT(DISTINCT ROW(raw_order_no,amount))` phát hiện **typed payload variants** trong fixture; chưa chứng minh raw JSON/bytes/schema/unknown fields/digests tương đương và chưa bao phủ source authority.
4. `ROW_NUMBER()...ORDER BY revision DESC` chọn revision cao nhất của **mỗi logical event**, không chọn một event per business key.
5. `UPPER(BTRIM())` cho E06→INV-004, E17→INV-003, E12→NULL. E12 phải được gắn `INVALID_MISSING_BUSINESS_KEY` và không thành một key group.
6. `GROUP BY(source,tenant,canonical_order_no)` sau canonicalization chỉ chứa **independent current source events**; tránh đếm lặp physical retries và superseded revisions.
7. **Không.** `payload_conflicts=1` chứng minh một event-version chưa đáng tin; mọi summary bỏ event conflict có thể thiếu dữ liệu. Gate phải HOLD và lưu evidence trước khi suy uniqueness toàn nguồn.
8. `UNIQUE(source,tenant,order_no_norm)` bảo vệ two current DB rows khỏi cùng key ở **một database/transaction boundary**, nhưng không chứng minh source completeness, retry/version semantics hoặc correct normalization; không tự phân loại/quarantine events bị reject.
9. `ON CONFLICT DO NOTHING` chỉ không insert, **không** tự ghi collision evidence. Cần kiểm `RETURNING`, đọc existing owner/ID, transactional claim/review case/outbox.
10. Nếu key NULL, nhiều database cho phép unique constraints xử lý NULL khác nonNULL; trong bài key nghiệp vụ bắt buộc có nghĩa. Dùng `NOT NULL` và validation riêng để không hợp thức hóa records mất identity.

### 14.7. Bài 7 — Concurrency và idempotent processing

1. Không. Hai JVM có state riêng, E02/E04 ở hai workers đều có thể thấy local group size1; **global collision A/INV-002 bị bỏ sót**.
2. Dùng durable unique business key claim với transaction: chỉ một claim owner thành công; yêu cầu thứ hai phải kiểm existing owner và ghi collision/review hoặc authorized update, không silent discard.
3. Receipt idempotency là `(source,receipt_id)`; event-version idempotency `(source,tenant,event_id,revision)`; business uniqueness `(source,tenant,normalized_order_no)`. Ba lớp xử lý **delivery**, **source event state** và **business identity**.
4. ACK trước commit có thể khiến broker coi đã xử lý thành công trong khi DB chưa lưu receipt/collision; crash tạo missing event và false PASS. Commit durable trước ACK, cho phép retry idempotent.
5. Sau commit, retry làm tăng physical deliveries/duplicate receipt observations theo event log nếu chúng được ghi, nhưng **authoritative current event count, business key groups, collision cases và current DQ metrics** không được nhân.
6. Hash partition theo `event_id` gửi E02 và E04 (khác IDs) tới các shards khác nhau dù cùng `BusinessKey`; local state không tự phát hiện.
7. Không. Distinct counts chỉ cộng được khi partitions rời nhau theo business key. Nếu cùng key cross-shard, sum local distinct sẽ lớn hơn global distinct; cần global keyed merge/exact state.
8. `ConcurrentHashMap` chỉ đồng bộ các threads chia sẻ **cùng instance JVM**; không bảo vệ state của các instances hoặc transactions trong DB riêng biệt.
9. TTL quá ngắn có thể **(a)** coi old event retry/backfill là event mới, **(b)** cho cùng business key được cấp lại trái contract vì claim đã bị evict. State horizon phải theo business validity/reuse policy.
10. Ghi collision case và **outbox event** trong một transaction với stable case key; worker outbox retry dispatch có idempotency key, downstream receiver dedupe. Không tạo một incident mới mỗi lần delivery retry.

### 14.8. Bài 8 — CDC và immutable-key enforcement

1. Current E07/v2 amount **550**, historical v1 amount **500** giữ trong version ledger. Business key `A/INV-005` không đổi.
2. Không. Một delayed v1 delivery không được thay v2 hiện hành; authoritative source revision order quyết định, không phải receive time.
3. E07/v3 amount600 cùng key INV-005 chỉ **update current**; không tạo independent logical event hoặc business duplicate.
4. Nếu `INV-005→INV-999` trái immutable-key contract, gắn **IMMUTABLE_BUSINESS_KEY_CHANGED**, HOLD/quarantine và yêu cầu approved rekey workflow nếu domain thực sự cho phép.
5. Claim được release/retained/alias theo **source/business reuse policy**, tombstone authority và retention; không tự release chỉ vì thấy một DELETE hoặc TTL hết hạn.
6. Reconcile **cả old day08 và new day09** cùng expected manifests/current aggregates; event identity và business key vẫn phải xử lý theo domain contract.
7. Không. Ingestion arrival order có thể bị đảo bởi retries, late deliveries và backfills. Nếu không có source authoritative commit order, cần HOLD/reconciliation hoặc thẩm quyền rõ.
8. Không. Same source/event/version payload conflict là **EVENT_VERSION_PAYLOAD_CONFLICT**, không phải verified retry; cần evidence và ngăn silent data loss.
9. Historical results cho biết khi nào uniqueness từng FAIL, ai đã thấy dữ liệu, correction nào được approved, và liệu downstream đã publish dữ liệu sai trước khi sửa không.
10. Nếu source partition chưa hoàn tất, report chỉ là **PARTIAL/NOT_EVALUATED_SOURCE_INCOMPLETE** cho full intended population, dù observed subset có/không collision; một observed duplicate có thể vẫn đủ chứng minh FAIL.

### 14.9. Bài 9 — Incidents, quyết định và bảo mật

1. Golden FAIL **business-key uniqueness** (5 duplicate groups) và **required business-key validity/completeness** (E12 NULL). Source event/version payload và immutable-key revision checks không FAIL trong fixture.
2. Không. Amount1200/1250 là **evidence of disagreement**, không phải authority. Cần master/source transaction, commit/revision lineage và reviewer trước merge.
3. Bốn ví dụ giảm giả: **(a)** `Map.put` ghi đè duplicate events; **(b)** thêm amount vào business key; **(c)** bỏ normalization khiến E05/E06 và E11/E17 tách; **(d)** query mất source shard/tenant partition; hoặc `DISTINCT` trước đếm.
4. Không. Khi source manifest unavailable, zero observed collisions không chứng minh toàn source unique; `NOT_EVALUATED_SOURCE_INCOMPLETE` và HOLD nếu critical.
5. Không. Incident key nên stable theo source/tenant/business key/rule/scope; lặp đánh giá chỉ update cùng case với timestamps/history, không tạo 30 current duplicates.
6. ACK xác nhận người trực đã đọc cảnh báo, **không** là bằng chứng collision được sửa. Historical FAIL vẫn cần giữ; chỉ resolved after authorized correction and re-evaluation.
7. Evidence: source/tenant/business key, key schema/version, source event IDs/revisions, receipt IDs, payload digests, source commit offsets, snapshots/cutoffs, amounts discrepancy, affected consumers, case owner và approval/replay history.
8. Giữ tenant isolation, ACL, masking, scoped aggregate dashboards, restricted evidence refs; không phơi bày raw order/customer identifiers hoặc transaction amounts trái quyền.
9. Không. Có thể báo đúng tổng5 nhưng gộp nhầm E01/E08 và bỏ E05/E06. Exact member list per group là một phần của correctness oracle.
10. `REVIEW_PENDING`: collision có evidence nhưng chưa có quyết định authoritative. `RESOLVED`: đã áp correction/merge hợp lệ và rechecked. `SOURCE_INCOMPLETE`: chưa đủ expected source evidence để đánh giá cả population; không tự coi là resolved.

### 14.10. Bài 10 — Thiết kế production mẫu

**(1) Identity/grain:** với source events, key `(source_system,tenant_id,event_id,source_revision)` cho versioned source event, `(source_system,tenant_id,event_id)` cho logical event current. Order-header business key có thể `(legal_entity,tenant_id,authoritative_order_uuid)` nếu có global UUID, hoặc `(source_scope,tenant_id,canonical_order_no)` theo source contract; không dùng surrogate row ID làm business uniqueness.

**(2) Order-line key:** nếu một order có nhiều lines, dùng `(header_business_key,line_number_or_line_uuid)` theo business contract. Một order có ba lines không tạo ba duplicate headers.

**(3) Canonicalization:** trim/Unicode/casefold/aliases/collation theo domain owner, có `normalization_rule_version,source_schema_version,code_build_digest`, test cả SQL/Java với Unicode, NULL, separators và source migration.

**(4) Java processing:** raw receipt ledger → validate envelope/source version/payload digest → collapse verified retries → resolve current revision/tombstone → verify immutable business key → validate/normalize scoped key → global group/claim → collision/invalid reason codes + evidence → release gate/outbox/replay.

**(5) Concurrency:** durable unique key claim/constraint trong authoritative current DB, transactional update with source revision fence, idempotent receipt/event keys và outbox. Race on key claim phải ghi collision case, không `DO NOTHING` rồi bỏ dữ liệu.

**(6) Error handling:** same event/version but different payload ⇒ HOLD conflict; newer authoritative revision with new amount/same key ⇒ update current, preserve history; revision changes immutable key ⇒ reject until approved rekey/alias.

**(7) CDC/tombstones:** source commit LSN, old/new revision, valid time, tombstone state và retraction; uniqueness TTL theo business horizon, không lấy retry retention. Reconcile historical/consumer references after rekey.

**(8) Release gates:** source manifest completeness, identity/version integrity, key validity, exact uniqueness over full scope, applied rule evaluation coverage, evidence retention. Source/reference unavailable ⇒ `NOT_EVALUATED`/HOLD, không giả PASS.

**(9) Audit fields (hơn20):**

```text
evaluation_run_id,environment,source_system,tenant_id
dataset_id,entity_grain,rule_id,rule_version
business_key_schema,normalization_version
raw_order_no_ref,canonical_business_key_ref
receipt_id,source_event_id,event_revision
source_commit_LSN,source_snapshot_id,manifest_ref
raw_payload_digest,canonical_payload_digest
source_event_time,received_at,ingested_at,evaluated_at
physical_receipts_n,versioned_events_n
current_logical_events_n,invalid_key_n,eligible_n
distinct_business_keys_n,duplicate_groups_n
extra_occurrences_n,affected_events_n
duplicate_member_event_refs,amount_disagreement
payload_conflict_n,immutable_key_change_n
source_presence_state,evaluation_coverage
quality_decision,case_id,case_state,owner
resolution_action,approval_id,replay_run_id
evidence_ref,retention_policy,policy_version
```

Không đưa raw sensitive values lên dashboard; dùng restricted refs và audit quyền truy cập. Nếu field chưa biết, ghi `UNKNOWN/NOT_AVAILABLE` thay vì biến thành0.

**(10) Benchmark/canary và rollback:** chạy exact Java↔SQL parity trên cùng source snapshot, kiểm từng key/member IDs, invalid/unknown counts, group extra/affected, revisions/negative tests. Đo CPU, memory, I/O, p95 latency, cross-shard grouping, late replay và collision-resolution backlog. **STOP/rollback** nếu bất kỳ: key scope mismatch, source event mất/nhân, source completeness giảm, same-version conflict bị che, illegal key mutation được chấp nhận, duplicate member parity sai, privacy leak hoặc critical gate false PASS. Shadow rollout giữ old/new metrics versioned để đối chiếu. Runbook theo mục11, có owner, recovery evidence và consumer reconciliation.

## 15. Checklist triển khai phát hiện trùng lặp bằng Java

### 15.1. Trước khi xác định BusinessKey

1. **Business grain được ký duyệt:** order header khác order line, invoice khác payment event.
2. **Source authority rõ:** có system of record và mapping nếu một entity xuất hiện ở nhiều nguồn.
3. **Tenant/scope đúng:** key không bỏ tenant hoặc legal entity khi các namespaces độc lập.
4. **Thời gian hiệu lực rõ:** global lifetime uniqueness hay giới hạn theo fiscal year/valid interval.
5. **Trường immutable thật sự:** amount/status/address không lẫn với identity nếu có thể update.
6. **Rekey được mô hình riêng:** alias/history/approval cho identifier có thể đổi.
7. **Normalization có version:** locale, whitespace, Unicode, case, separators được domain owner duyệt.
8. **Key validity rõ:** NULL, blank, malformed và mixed-case được xử lý theo reason codes.
9. **Hash chỉ là accelerator:** không thay exact structured equality proof khi business critical.
10. **Business exception có scope:** planned reuse/reissued invoice là quy tắc đã duyệt, không sửa key tùy tiện.

### 15.2. Khi ingest source receipts và revisions

11. **Receipt IDs được kiểm:** cùng receipt ID không được âm thầm ghi lại payload khác.
12. **Event ID/version scope rõ:** source/tenant/event/revision là lớp khác BusinessKey.
13. **Retry được xác minh payload:** same event/version/digest, không chỉ cùng event ID.
14. **Payload conflicts làm HOLD:** không chọn latest raw receipt.
15. **Revisions chọn theo authority:** source commit/CDC version, không chọn bằng `ingested_at`.
16. **Immutability qua mọi revisions:** E07/v1/v2 giữ cùng canonical BusinessKey.
17. **Current và historical tách riêng:** không cộng cả v1/v2 vào current uniqueness metric.
18. **Deletes/tombstones có policy:** current state và claim retention/reuse được kiểm.
19. **Late updates được replay:** old/new windows/partitions được reconcile theo snapshot.
20. **Nguồn có manifest độc lập:** không suy “đã đủ” từ `Map.size()` của observed.

### 15.3. Khi detect và xuất kết quả DATA_QUALITY

21. **Chỉ group current eligible events:** không group physical retries hoặc invalid NULL keys.
22. **Giữ mọi member event IDs:** không `Map.put` hoặc `DISTINCT` làm mất evidence.
23. **Cross-tenant false positives được test:** A/INV-001 khác B/INV-001.
24. **Mutable-field false negatives được test:** E13/E14 amount khác vẫn trùng INV-006.
25. **Normalization collisions được test:** E05/E06 và E11/E17 cùng key.
26. **Revision false positives được test:** E07/v1/v2 không tính business duplicate.
27. **Nhóm trùng thật được liệt kê:** năm golden groups và đúng event members.
28. **Mẫu số đúng:** eligible16 khác current17 và receipts20.
29. **Metrics đủ loại:** groups5, extra5, affected10, distinct keys11, unique-only6.
30. **Validity và uniqueness tách biệt:** E12 invalid key được báo độc lập.

### 15.4. Khi triển khai nhiều workers và vận hành

31. **Shared/global authority:** local HashMap không tự giải quyết cross-JVM collisions.
32. **Durable unique claim/constraint:** transactional upsert/rollback và audit case.
33. **No silent `DO NOTHING`:** conflict phải được inspect và classified.
34. **Commit trước ACK:** at-least-once replay có idempotency keys và outbox.
35. **State TTL theo business horizon:** không chỉ theo broker retry window.
36. **Correctness oracle per group:** so members, reasons, revisions và amounts, không chỉ total5.
37. **Shadow benchmark/parity:** Java↔SQL cùng snapshots/config; measure memory, CPU, I/O, p95.
38. **Release HOLD khi không đáng tin:** source missing, payload conflict, illegal key change, incomplete evaluation.
39. **Privacy/authorization:** business identifiers và evidence/claims được phân quyền theo tenant.
40. **RCA và post-fix replay:** owner, approvals, case history, consumer reconciliation, regression tests.

## 16. Tổng kết và bảng nhớ nhanh

### 16.1. Một sơ đồ diễn giải dễ nhớ

```text
20 physical receipts
    |
    | Verify 2 exact same-version redeliveries:
    v
18 distinct source event/revision states
    |
    | Supersede E07/v1 with E07/v2:
    v
17 authoritative current logical events
    |
    | Flag E12 missing business key:
    v
16 current events with valid immutable business keys
    |
    | Group by (source,tenant,canonical order number):
    v
11 distinct business keys
    |
    +--  5 duplicate key groups
    |     (10 affected events, 5 extra occurrences)
    |
    +--  6 unique-only business keys/events
```

Trong quá trình này **không xóa bất kỳ source event bị nghi trùng nghiệp vụ nào**; chỉ gộp các exact transport retries và chọn current revision bằng source authority để xác định đúng population trước khi chấm.

### 16.2. Đối chiếu ba thứ thường bị gọi chung là “duplicate”

| Trường hợp | Example | Cách xử lý |
|---|---|---|
| Transport redelivery | r17/r19 cùng E16/v1; r12/r20 cùng E11/v1 | Xác minh cùng event/version/payload; idempotent receipt handling. |
| Source revision | E07/v1 amount500, E07/v2 amount550 | Chọn v2 current; lưu v1 history; kiểm key bất biến. |
| Business-key duplicate | E02 và E04 cùng A/INV-002 | Giữ cả hai independent events; báo collision và owner review. |
| Invalid key | E12 orderNo=NULL | Báo FAIL required key, uniqueness NOT_ASSESSED cho E12. |
| Different tenant, same order no | E01 A/INV-001 và E08 B/INV-001 | Hai business keys hợp lệ; không collision theo contract. |
| Same key, different amount | E13/E14 A/INV-006 amounts1200/1250 | Duplicate group + amount disagreement; không tự chọn winner. |

### 16.3. Bảng số liệu golden fixture

| Câu hỏi | Đáp án |
|---|---|
| Có bao nhiêu physical receipts? | **20**. |
| Bao nhiêu verified exact retries? | **2**. |
| Bao nhiêu source event/revision tuples? | **18**. |
| Bao nhiêu superseded revisions? | **1** — E07/v1. |
| Bao nhiêu current logical events? | **17**. |
| Bao nhiêu current events missing/invalid key? | **1** — E12/v1. |
| Bao nhiêu eligible current events? | **16**. |
| Bao nhiêu scoped distinct business keys? | **11**. |
| Bao nhiêu duplicate groups? | **5**. |
| Bao nhiêu extra occurrences? | **5** =16−11. |
| Bao nhiêu affected events trong duplicate groups? | **10**. |
| Bao nhiêu unique-only events? | **6**. |
| Duplicate extra occurrence rate? | **5/16=31,25%**. |
| Affected record rate? | **10/16=62,5%**. |
| Duplicate key group share? | **5/11≈45,45%**. |
| Key validity coverage? | **16/17≈94,12%**. |
| Amount SUM raw/current/eligible? | **15900 / 13000 / 11900**. |
| Có được tự động xóa E13 hoặc E14 không? | **Không**, cần source truth/resolution policy. |

### 16.4. Năm câu hỏi kiểm tra cuối bài

**Câu 1.** Vì sao E07/v1 và E07/v2 không làm tăng duplicate groups?

**Đáp án:** Hai rows có cùng source/tenant/event ID nhưng là **hai revisions của một logical event**. Trong current snapshot chỉ lấy **v2**, vẫn giữ business key `A/INV-005`; v1 là lịch sử.

**Câu 2.** Vì sao A/INV-001 và B/INV-001 không trùng?

**Đáp án:** Trong fixture, namespace order number được phân biệt theo **tenant**. Composite BusinessKey gồm tenant, nên hai key khác nhau dù raw order number giống nhau.

**Câu 3.** Nếu Java group theo `(orderNo,amount)`, chuyện gì xảy ra với E13/E14?

**Đáp án:** E13 amount1200 và E14 amount1250 bị tách thành hai groups, nên duplicate **A/INV-006** bị bỏ sót. Amount cần được so để làm evidence, **không phải thành phần immutable identity**.

**Câu 4.** Vì sao Java `Map.put(businessKey,event)` không phải detector an toàn?

**Đáp án:** Nó ghi đè khi key lặp, mất một current event mà không giữ member list, khiến `duplicate_groups` có thể báo0. Dùng `Map<BusinessKey,List<Event>>` hoặc durable key claims/collision ledger, giữ đầy đủ evidence trước resolution.

**Câu 5.** Một worker đọc từ shard A và worker khác từ shard B, cả hai thấy không trùng. Có thể kết luận toàn hệ thống không duplicate không?

**Đáp án:** **Không.** Hai independent events E02/E04 có thể nằm ở hai shards nhưng cùng business key. Cần grouping/claim authority toàn scope và source manifest đầy đủ; zero local collisions không chứng minh global uniqueness.

### 16.5. Quy trình quyết định trong production

```text
1. Has source manifest/finality and evaluation scope been verified?
   NO → NOT_EVALUATED_SOURCE_INCOMPLETE / HOLD.

2. Have physical receipts been checked against versioned identity?
   CONFLICT → HOLD + identity evidence.
   EXACT REDelivery → count physical only; do not multiply events.

3. Is authoritative current revision known?
   NO → HOLD / authority reconciliation.
   KEY MUTATION → IMMUTABLE_BUSINESS_KEY_CHANGED + review.

4. Does every applicable current event have a valid BusinessKey?
   NO → FAIL_REQUIRED_KEY / NOT_ASSESSED uniqueness for those.

5. Do distinct current events share a scoped BusinessKey?
   YES → FAIL_UNIQUENESS + duplicate member evidence.
   NO  → PASS uniqueness if scope complete and policy satisfied.

6. Is there an approved collision resolution?
   YES → versioned correction + replay + re-evaluation.
   NO  → QUARANTINE / REVIEW_PENDING / HOLD.
```

### 16.6. Lời kết

**Phát hiện trùng lặp bằng khóa nghiệp vụ bất biến** trong Java đòi hỏi **đúng định nghĩa business identity** trước khi tối ưu code. Một khóa không được thay bởi status/amount, không được vô tình bỏ tenant/grain và không được chuẩn hóa vượt contract. Java `record` và `Map<BusinessKey,List<Event>>` giúp biểu diễn khóa, giữ đầy đủ các member và tạo evidence; tuy nhiên tính đúng đắn trong pipeline phân tán vẫn phụ thuộc **source revisions, transactional state, source manifest, CDC replay và kiểm soát concurrency**.

Trong fixture này, **20 physical receipts** không đồng nghĩa20 orders: hai là exact retries, một revision cũ bị supersede, một current event thiếu business key. Sau canonicalization, chỉ **16 eligible current events** tạo **11 scoped keys**, trong đó **5 khóa bị trùng** và **10 events bị ảnh hưởng**. Đây là kết quả phát hiện và đánh giá chất lượng, **không phải chỉ thị xóa tự động năm records**.

**Ghi nhớ:** **Trùng một lần nhận không phải trùng một sự kiện; trùng một phiên bản không phải trùng một order; và cùng khóa nghiệp vụ trong hai sự kiện độc lập mới là collision cần kiểm theo đúng business contract.** Trong **DATA_QUALITY**, hãy giữ nguyên bằng chứng, báo đúng mẫu số và trạng thái chưa đánh giá, dùng **Java 17 cùng SQL đối chiếu**, kiểm revision/manifest và chỉ xử lý duplicate sau khi đã xác nhận thẩm quyền, tác động và cơ chế replay.
