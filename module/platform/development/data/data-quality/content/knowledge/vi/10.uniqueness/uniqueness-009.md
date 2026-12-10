# Lựa chọn bản ghi đại diện theo quy tắc xác định

## 1. Tại sao `DISTINCT` hoặc “giữ dòng mới nhất” chưa đủ?

Trong một pipeline đơn hàng, bảng tiếp nhận có thể chứa ba dòng cùng `order_id`:

| Dòng tiếp nhận | Phiên bản đơn | Tổng tiền | Thời điểm nhận | Nguyên nhân |
|---|---:|---:|---|---|
| `r01` | 1 | 100 | 09:01 | Trạng thái ban đầu. |
| `r02` | 2 | 120 | 10:01 | Đơn được cập nhật. |
| `r03` | 2 | 120 | 10:02 | Retry của cùng sự kiện phiên bản 2. |

Nếu chỉ dùng `SELECT DISTINCT`, hai dòng phiên bản 2 vẫn có thể khác ID kỹ thuật, thời điểm nhận và metadata. Nếu dùng `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ingested_at DESC)`, kết quả có vẻ hợp lý trong ví dụ này nhưng sẽ sai khi **bản cũ đến muộn**. Nếu bỏ mọi dòng trùng `order_id`, ta còn có nguy cơ xóa nhầm **lịch sử thay đổi hợp lệ**.

**Lựa chọn bản ghi đại diện (representative record selection)** là xác định **một dòng hay một trạng thái canonical** cho mỗi khóa nghiệp vụ và mốc đánh giá theo **quy tắc có thể lặp lại**. Trong module **DATA_QUALITY**, thao tác này đóng góp cho chiều **tính duy nhất (uniqueness)**, đồng thời đòi hỏi kiểm tra:

- **Đầy đủ:** khóa, revision và metadata có hiện diện không?
- **Hợp lệ:** dữ liệu và thao tác cập nhật có nằm trong hợp đồng không?
- **Nhất quán:** hai bản cùng phiên bản có đưa ra hai trạng thái khác nhau không?
- **Chính xác:** giá trị được chọn có được xác minh bằng chứng bên ngoài không?
- **Kịp thời:** sự kiện đến muộn và watermark có ảnh hưởng snapshot không?

**Phải phân biệt:** *chọn được bản đại diện* không chứng minh rằng dữ liệu nguồn không trùng, không chứng minh bản đại diện chính xác so với thực tế và cũng không đồng nghĩa được phép xóa lịch sử.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định khóa, grain, phạm vi snapshot và ý nghĩa của các dòng lặp.
2. Thiết kế quy tắc lựa chọn **xác định (deterministic)**, không phụ thuộc thứ tự đọc, số worker hay thời điểm retry.
3. Phân biệt bản sao retry, phiên bản hợp lệ, bản cũ đến muộn, xung đột đồng phiên bản và tombstone.
4. Dùng PostgreSQL với `DENSE_RANK`, kiểm tra hòa, kiểm tra uniqueness, rồi chọn ID kỹ thuật ổn định chỉ khi đủ điều kiện.
5. Dùng Java 17 để kiểm soát cùng logic và ghi lý do chọn/từ chối.
6. Đo tỷ lệ trùng thực sự, xung đột, độ bao phủ, tính đầy đủ của snapshot và xử lý quality gate.

## 2. Trước khi chọn: một dòng đại diện cho cái gì?

Mọi thuật toán lựa chọn đại diện đều bắt đầu bằng **grain**:

| Tập dữ liệu | Grain | Khóa nghiệp vụ ví dụ | Không được nhầm với |
|---|---|---|---|
| `raw_order_events` | Một lần nhận thông điệp/event. | `(batch_id, ingest_row_id)` | Một đơn hàng hiện hành. |
| Trạng thái đơn tại thời điểm chốt | Một đơn của một nguồn trong snapshot. | `(source_system, order_id)` | Mọi event lịch sử của đơn. |
| Dòng hàng | Một line thuộc một đơn và snapshot. | `(source_system, order_id, line_id)` | Đơn tổng hợp. |
| Khách hàng hợp nhất đa nguồn | Một thực thể canonical tại mốc đánh giá. | `(canonical_customer_id, as_of)` | Mã khách hàng của riêng một nguồn. |
| Kết quả rule | Một kết quả cuối cho một dòng/rule/run. | `(run_id, ingest_row_id, rule_id, rule_version)` | Các lần retry thực thi rule. |

Trong bài này, **khóa chọn đại diện** là `(source_system, order_id)`, sau khi đã lọc đúng batch và mốc lịch sử. Vì vậy:

- `WEB/O100` và `PARTNER/O100` được xem là **hai đơn khác nhau**, dù có cùng `order_id`.
- Hai thông điệp `WEB/O100` có thể là **hai phiên bản khác nhau**, không mặc nhiên là duplicate cần xóa.
- Hai lần tiếp nhận cùng `source_event_id`, cùng payload logic nhưng có `ingest_row_id` khác nhau là **retry vật lý**, có thể hợp nhất idempotent.
- Hai giá trị khác nhau ở **cùng revision** không được xử lý bằng cách chọn dòng có ID nhỏ nhất trước khi xác minh ngữ nghĩa.

Nếu nghiệp vụ yêu cầu hợp nhất đơn đa nguồn, phải có **identity mapping** được duyệt và một rule khác để xác định hai bản ghi thật sự là cùng một giao dịch. Dùng `order_id` giống nhau để tự gộp có thể làm mất đơn thật.

### 2.1. Chọn “một dòng” khác với hợp nhất nhiều dòng

**Representative selection** chọn một ứng viên đã tồn tại làm bằng chứng cho trạng thái hiện hành. **Survivorship/field-level merge** có thể tổng hợp email từ CRM, địa chỉ từ WEB và hạn mức từ ERP thành một bản ghi mới không trùng bất kỳ payload nguồn nào.

Đây là hai nghiệp vụ khác nhau:

| Kỹ thuật | Kết quả | Rủi ro nếu lẫn lộn |
|---|---|---|
| Giữ một event/version có thẩm quyền | Chọn ID/phiên bản cụ thể, có lineage. | Lấy event cũ hoặc một bản mâu thuẫn chỉ vì sắp xếp tùy tiện. |
| Hợp nhất nhiều trường từ nhiều nguồn | Tạo canonical record mới từ nhiều ứng viên. | Tạo quan hệ trường không hợp lệ, mất provenance từng field. |
| Dedupe retry | Loại bớt các lần nhận cùng một **sự kiện logic**. | Xóa nhầm các phiên bản cập nhật hợp lệ. |
| Gộp gần giống (fuzzy dedupe) | Đề xuất nhiều khóa có thể thuộc một thực thể. | Gộp nhầm người hoặc giao dịch nếu thiếu ngưỡng và kiểm duyệt. |

Bài học tập trung vào **lựa chọn bản ghi đại diện xác định cho một khóa nghiệp vụ**, không coi bài toán fuzzy identity resolution là một phép `DISTINCT` đơn giản.

## 3. Mô hình dữ liệu và thứ tự sự kiện đáng tin

Giả định bảng `raw_order_events` có các cột:

| Cột | Kiểu | Vai trò |
|---|---|---|
| `batch_id` | `text` | Tập đầu vào được giao để đánh giá. |
| `ingest_row_id` | `text` | Khóa kỹ thuật **duy nhất, ổn định** của một lần nhận trong batch. |
| `source_system`, `order_id` | `text` | Khóa đơn theo nguồn. |
| `source_event_id` | `text` | ID sự kiện logic do nguồn cung cấp, dùng phân biệt retry. |
| `order_revision` | `bigint` | Phiên bản đơn **tăng nghiêm ngặt theo cùng khóa** theo contract giả định. |
| `event_at` | `timestamptz` | Thời điểm nghiệp vụ của sự kiện. |
| `ingested_at` | `timestamptz` | Thời điểm hệ thống tiếp nhận. |
| `operation` | `text` | `UPSERT` hoặc `DELETE`. |
| `total_amount` | `numeric(18,2)` | Tổng tiền khi UPSERT; null khi DELETE. |
| `currency_code` | `text` | Đơn vị tiền khi UPSERT; null khi DELETE. |
| `order_status` | `text` | `NEW` hoặc `PAID` trong ví dụ; null khi DELETE. |

Giả định quan trọng: **`order_revision` có thứ tự được nguồn bảo đảm** cho mỗi `(source_system, order_id)`. Nếu nguồn không có revision đáng tin, có thể dùng `event_at` cùng một `source_sequence` ổn định hoặc thứ tự CDC (LSN/offset) **nếu chính hợp đồng nguồn bảo đảm ngữ nghĩa đó**. Không thể tự suy rằng event ID có dạng chuỗi tăng dần, hoặc đồng hồ trên mọi hệ thống được đồng bộ hoàn toàn.

### 3.1. Hai trục thời gian

Để tái hiện kết quả, chốt cả:

- `as_of`: chỉ xét sự kiện có `event_at <= as_of`, tức trạng thái nghiệp vụ tại mốc cần đánh giá.
- `knowledge_cutoff`: chỉ xét sự kiện được tiếp nhận trước hoặc tại `ingested_at <= knowledge_cutoff`, tức thông tin job **đã biết**.

Ví dụ đơn `O400` có revision 5 được nhận lúc 12:31 và revision 4 đến muộn lúc 13:45. Với cutoff 15:00, **revision 5 phải thắng**, dù revision 4 có `ingested_at` mới hơn.

Nếu một revision cao hơn được tạo cho thời điểm tương lai so với `as_of`, nó **chưa thuộc snapshot** và không được dùng. Nếu `event_at` thiếu hoặc sai kiểu, đưa vào rule dữ liệu đầu vào và cảnh báo; không âm thầm bỏ qua rồi công bố snapshot đủ dữ liệu.

### 3.2. Bản ghi xóa và bản ghi thiếu thông tin

| Trạng thái đầu vào | Ý nghĩa | Có được fallback phiên bản cũ? |
|---|---|---|
| Không có event cho khóa trong phạm vi kỳ vọng. | Chưa có bằng chứng trạng thái. | Không tự giả định chưa từng có đơn; đối soát manifest. |
| Revision mới là `UPSERT` hợp lệ. | Trạng thái hiện hành có nội dung. | Không cần fallback. |
| Revision mới là `DELETE` hợp lệ (*tombstone*). | Đơn đã được đánh dấu xóa theo contract. | **Không** hồi sinh revision UPSERT cũ. |
| Revision mới là `UPSERT` thiếu `total_amount`. | Sự kiện mới không hợp lệ/không đầy đủ. | **Không** lén chọn revision cũ và đánh dữ liệu đạt. |
| Hai event cùng revision đưa ra nội dung khác nhau. | Nguồn vi phạm tính duy nhất của revision hoặc có lỗi đồng bộ. | `UNRESOLVED`, yêu cầu điều tra/sequence đáng tin. |
| Hai lần nhận cùng event ID, cùng payload logic. | Retry vật lý. | Có thể giữ một đại diện kỹ thuật, vẫn ghi count retry. |

Tombstone không nhất thiết xóa raw: dữ liệu có thể cần lịch sử phục vụ kiểm toán hoặc chính sách retention riêng. Với dữ liệu nhạy cảm, quyền xóa và nghĩa vụ lưu giữ phải được kiểm soát, không tự hồi sinh dữ liệu từ những bản cũ.

## 4. Quy tắc chọn đại diện theo từng tầng

Một thuật toán xác định nên được mô tả dưới dạng **hợp đồng**, không chỉ là một `ORDER BY`:

1. **Phạm vi:** cố định dataset, `batch_id`/snapshot, nguồn, `as_of` và `knowledge_cutoff`.
2. **Khóa:** kiểm tra khóa nghiệp vụ `source_system + order_id` có mặt và đúng chuẩn. Nếu thiếu, cách ly; không gộp mọi dòng `order_id = NULL` thành một nhóm.
3. **ID sự kiện:** kiểm tra `(source_system, source_event_id)` xác định một payload logic. Retry cùng payload được phép; cùng event ID nhưng khác payload là **xung đột nguồn**.
4. **Thứ tự phiên bản:** với mỗi khóa nghiệp vụ, chọn revision lớn nhất trong tập event đã thấy. Không dùng `MAX(ingested_at)` để đo trạng thái mới nhất.
5. **Đồng revision:** so sánh toàn bộ các thuộc tính logic dùng trong contract (operation, event time, số tiền, currency, status, ID sự kiện). Hai trạng thái khác nhau ở cùng revision → **UNRESOLVED**.
6. **Kiểm tra giá trị phiên bản đang thắng:** UPSERT phải đủ trường và đúng miền; DELETE phải có payload tombstone đúng contract. Lỗi → **NOT_EVALUATED** của phép chọn, kèm lỗi dữ liệu đầu vào.
7. **Chọn đại diện kỹ thuật:** chỉ khi các bản revision thắng đồng nhất, dùng `MIN(ingest_row_id)` làm ID ổn định đại diện cho nhiều lần nhận cùng event. Không dùng MIN để hóa giải hai số tiền mâu thuẫn.
8. **Ghi outcome:** `SELECTED`, `DELETED`, `UNRESOLVED`, `NOT_EVALUATED`; lưu `reason_code`, `selected_source_event_id`, revision, ID raw và các ứng viên bị loại.
9. **Kiểm tra hậu chọn:** xác nhận mỗi khóa chỉ có một trạng thái cuối, đầy đủ dữ liệu kỳ vọng, kiểm tra tính hợp lệ/chính xác/nhất quán của kết quả được chọn và quality gate trước publish.

```mermaid
flowchart TD
    A["Raw events + manifest"] --> B["Kiểm tra khóa, event ID, kiểu và revision"]
    B --> C["Chốt as_of và knowledge_cutoff"]
    C --> D["Giữ revision cao nhất theo business key"]
    D --> E{"Các sự kiện revision thắng đồng nhất?"}
    E -->|Không| F["UNRESOLVED + conflict evidence"]
    E -->|Có| G{"Payload phiên bản thắng hợp lệ?"}
    G -->|Không| H["NOT_EVALUATED + input error"]
    G -->|Có| I{"Operation?"}
    I -->|DELETE| J["DELETED + tombstone lineage"]
    I -->|UPSERT| K["SELECTED + stable ingest_row_id"]
    F --> L["Metrics / quality gate / review"]
    H --> L
    J --> L
    K --> M["Post-selection checks / curated snapshot"]
    M --> L
```

**Tính xác định** nghĩa là với cùng raw snapshot, cùng rule/policy version và cùng mốc thời gian, đầu ra giống nhau **bất kể thứ tự đọc, chia partition hay retry chạy job**. Nó không nghĩa là giá trị chọn được chắc chắn đúng nghiệp vụ; cần kiểm thử và đối soát riêng.

## 5. Ví dụ 13 lần tiếp nhận, 7 khóa nghiệp vụ

Giả sử tất cả event thuộc batch `B-091`, có `event_at <= 10/12/2026 14:00 UTC` và `ingested_at <= 10/12/2026 15:00 UTC`. Các số tiền và trạng thái chỉ minh họa, cùng tiền tệ VND.

| Row ID | Nguồn/đơn | Revision | Operation | Số tiền | Event time (UTC) | Ingest time (UTC) | Ghi chú |
|---|---|---:|---|---:|---|---|---|
| `r01` | `WEB/O100` | 1 | UPSERT | 100 | 09:00 | 09:01 | Lịch sử. |
| `r02` | `WEB/O100` | 2 | UPSERT | 120 | 10:00 | 10:01 | Bản mới. |
| `r03` | `WEB/O100` | 2 | UPSERT | 120 | 10:00 | 10:02 | Retry **cùng source_event_id** với r02. |
| `r04` | `WEB/O200` | 3 | UPSERT | 50 | 11:00 | 11:01 | Hai event ID khác nhau cùng revision. |
| `r05` | `WEB/O200` | 3 | UPSERT | 55 | 11:00 | 11:02 | Mâu thuẫn với r04. |
| `r06` | `WEB/O300` | 1 | UPSERT | 70 | 08:00 | 08:01 | Trước khi bị xóa. |
| `r07` | `WEB/O300` | 2 | DELETE | — | 12:00 | 12:01 | Tombstone hợp lệ. |
| `r08` | `PARTNER/O100` | 1 | UPSERT | 200 | 09:30 | 09:31 | Khác khóa với WEB/O100. |
| `r09` | `WEB/O400` | 5 | UPSERT | 90 | 12:30 | 12:31 | Revision mới hơn. |
| `r10` | `WEB/O400` | 4 | UPSERT | 85 | 12:00 | 13:45 | Revision cũ đến muộn. |
| `r11` | `WEB/O500` | 4 | UPSERT | 40 | 10:00 | 10:01 | Bản trước, hợp lệ. |
| `r12` | `WEB/O500` | 5 | UPSERT | `NULL` | 11:00 | 11:01 | Revision thắng nhưng thiếu số tiền. |
| `r13` | `WEB/O600` | 1 | UPSERT | 0 | 10:00 | 10:01 | Số 0 hợp lệ theo contract. |

**Các ID sự kiện logic** được đặt tương ứng `ev-w100-1`, `ev-w100-2`, `ev-w100-2` (r02/r03 trùng vì retry), `ev-w200-a`, `ev-w200-b`, `ev-w300-1`, `ev-w300-2`, `ev-p100-1`, `ev-w400-5`, `ev-w400-4`, `ev-w500-4`, `ev-w500-5`, `ev-w600-1`.

### Kết quả hợp nhất

| Khóa nghiệp vụ | Trạng thái resolution | Bằng chứng | Vì sao |
|---|---|---|---|
| `WEB/O100` | **SELECTED** | `r02` / rev 2 / 120 | Rev 2 thắng rev 1; r03 chỉ là retry logic giống hệt. Chọn row ID ổn định nhỏ nhất trong retry. |
| `WEB/O200` | **UNRESOLVED** | `r04`, `r05` | Cùng rev 3 nhưng khác số tiền và event ID; không được chọn ngẫu nhiên. |
| `WEB/O300` | **DELETED** | `r07` / rev 2 | Tombstone thắng rev 1. Không hồi sinh r06. |
| `PARTNER/O100` | **SELECTED** | `r08` / rev 1 / 200 | Khóa nguồn khác WEB/O100. |
| `WEB/O400` | **SELECTED** | `r09` / rev 5 / 90 | Rev 5 thắng rev 4 dù r10 đến muộn hơn. |
| `WEB/O500` | **NOT_EVALUATED** | `r12` / rev 5 | Revision cao nhất không hợp lệ; không fallback rev 4 một cách âm thầm. |
| `WEB/O600` | **SELECTED** | `r13` / rev 1 / 0 | Số 0 không đồng nghĩa thiếu. |

Tổng cộng có **4 SELECTED**, **1 DELETED**, **1 UNRESOLVED**, **1 NOT_EVALUATED** trên bảy khóa.

### Phân biệt ba chỉ số dễ bị đánh đồng

- **Số dòng raw:** 13.
- **Số khóa nghiệp vụ quan sát được:** 7.
- **Số dòng vượt quá một dòng/khóa nếu cần một snapshot:** `13 − 7 = 6`. Đây chỉ là *consolidation surplus* (số dòng dư khi gộp về snapshot), **không phải sáu retry sai**. Phần lớn là revision lịch sử hợp lệ; chỉ **r03** là retry cùng event ID trong ví dụ.

Với giả định tập expected có đúng bảy khóa này:

\[
\mathrm{DecisionCoverage}
=\frac{4+1}{7}\times100\%\approx71{,}43\%
\]

\[
\mathrm{UsableCurrentValueCoverage}
=\frac{4}{7}\times100\%\approx57{,}14\%
\]

**DELETED** là một quyết định xác định, nhưng không tạo đơn hiện hành. **UNRESOLVED** và **NOT_EVALUATED** không được tính là bản ghi sạch. Trong sản xuất, nếu manifest còn khóa mà cả bảng raw không có, phải bổ sung trạng thái `NO_CANDIDATE`; không dùng mỗi bảy khóa quan sát làm mẫu số theo thói quen.

## 6. PostgreSQL: chọn bản đại diện mà không che hòa mâu thuẫn

Ví dụ sau là truy vấn **độc lập có dữ liệu `VALUES`** để thực hành. Nó:

1. Chốt `as_of` và `knowledge_cutoff`.
2. Nhóm theo `(source_system, order_id)`.
3. Dùng `DENSE_RANK` giữ **tất cả** sự kiện ở revision lớn nhất.
4. Đếm số event ID và số trạng thái logic khác nhau ở revision thắng.
5. Chỉ chọn `MIN(ingest_row_id)` khi các candidate **đồng nhất**.
6. Không lấy giá trị của revision cũ khi revision thắng thiếu trường.

```sql
WITH input_rows (
    ingest_row_id, source_system, order_id, source_event_id,
    order_revision, event_at, ingested_at,
    operation, total_amount, currency_code, order_status
) AS (
    VALUES
      ('r01','WEB','O100','ev-w100-1',1,
       '2026-12-10 09:00+00'::timestamptz,
       '2026-12-10 09:01+00'::timestamptz,
       'UPSERT',100.00::numeric,'VND','PAID'),
      ('r02','WEB','O100','ev-w100-2',2,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:01+00'::timestamptz,
       'UPSERT',120.00,'VND','PAID'),
      ('r03','WEB','O100','ev-w100-2',2,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:02+00'::timestamptz,
       'UPSERT',120.00,'VND','PAID'),
      ('r04','WEB','O200','ev-w200-a',3,
       '2026-12-10 11:00+00'::timestamptz,
       '2026-12-10 11:01+00'::timestamptz,
       'UPSERT',50.00,'VND','NEW'),
      ('r05','WEB','O200','ev-w200-b',3,
       '2026-12-10 11:00+00'::timestamptz,
       '2026-12-10 11:02+00'::timestamptz,
       'UPSERT',55.00,'VND','NEW'),
      ('r06','WEB','O300','ev-w300-1',1,
       '2026-12-10 08:00+00'::timestamptz,
       '2026-12-10 08:01+00'::timestamptz,
       'UPSERT',70.00,'VND','PAID'),
      ('r07','WEB','O300','ev-w300-2',2,
       '2026-12-10 12:00+00'::timestamptz,
       '2026-12-10 12:01+00'::timestamptz,
       'DELETE',NULL::numeric,NULL::text,NULL::text),
      ('r08','PARTNER','O100','ev-p100-1',1,
       '2026-12-10 09:30+00'::timestamptz,
       '2026-12-10 09:31+00'::timestamptz,
       'UPSERT',200.00,'VND','PAID'),
      ('r09','WEB','O400','ev-w400-5',5,
       '2026-12-10 12:30+00'::timestamptz,
       '2026-12-10 12:31+00'::timestamptz,
       'UPSERT',90.00,'VND','NEW'),
      ('r10','WEB','O400','ev-w400-4',4,
       '2026-12-10 12:00+00'::timestamptz,
       '2026-12-10 13:45+00'::timestamptz,
       'UPSERT',85.00,'VND','NEW'),
      ('r11','WEB','O500','ev-w500-4',4,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:01+00'::timestamptz,
       'UPSERT',40.00,'VND','NEW'),
      ('r12','WEB','O500','ev-w500-5',5,
       '2026-12-10 11:00+00'::timestamptz,
       '2026-12-10 11:01+00'::timestamptz,
       'UPSERT',NULL::numeric,'VND','NEW'),
      ('r13','WEB','O600','ev-w600-1',1,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:01+00'::timestamptz,
       'UPSERT',0.00,'VND','PAID')
),
visible AS (
    SELECT i.*
    FROM input_rows AS i
    WHERE i.event_at <=
          '2026-12-10 14:00+00'::timestamptz
      AND i.ingested_at <=
          '2026-12-10 15:00+00'::timestamptz
),
ranked AS (
    SELECT v.*,
        DENSE_RANK() OVER (
            PARTITION BY source_system, order_id
            ORDER BY order_revision DESC
        ) AS revision_rank
    FROM visible AS v
),
latest AS (
    SELECT * FROM ranked WHERE revision_rank = 1
),
assessed AS (
    SELECT
        source_system, order_id,
        MAX(order_revision) AS chosen_revision,
        COUNT(*) AS copies_at_latest_revision,
        COUNT(DISTINCT source_event_id) AS distinct_event_ids,
        COUNT(DISTINCT (
            operation, event_at, total_amount,
            currency_code, order_status
        )) AS distinct_logical_payloads,
        BOOL_AND(
            source_event_id IS NOT NULL
            AND (
                (operation = 'UPSERT'
                 AND total_amount IS NOT NULL
                 AND total_amount >= 0
                 AND currency_code IN ('VND')
                 AND order_status IN ('NEW','PAID'))
                OR
                (operation = 'DELETE'
                 AND total_amount IS NULL
                 AND currency_code IS NULL
                 AND order_status IS NULL)
            )
        ) AS all_latest_valid,
        MIN(ingest_row_id) AS representative_row_id
    FROM latest
    GROUP BY source_system, order_id
)
SELECT
    a.source_system, a.order_id, a.chosen_revision,
    a.copies_at_latest_revision,
    a.distinct_event_ids,
    a.distinct_logical_payloads,
    CASE
        WHEN a.distinct_event_ids <> 1
          OR a.distinct_logical_payloads <> 1
            THEN 'UNRESOLVED'
        WHEN a.all_latest_valid IS DISTINCT FROM TRUE
            THEN 'NOT_EVALUATED'
        WHEN chosen.operation = 'DELETE'
            THEN 'DELETED'
        ELSE 'SELECTED'
    END AS selection_status,
    CASE
        WHEN a.distinct_event_ids = 1
         AND a.distinct_logical_payloads = 1
         AND a.all_latest_valid
        THEN a.representative_row_id
        ELSE NULL
    END AS selected_ingest_row_id,
    CASE
        WHEN a.distinct_event_ids = 1
         AND a.distinct_logical_payloads = 1
         AND a.all_latest_valid
         AND chosen.operation = 'UPSERT'
        THEN chosen.total_amount
        ELSE NULL
    END AS current_total_amount
FROM assessed AS a
JOIN latest AS chosen
  ON chosen.source_system = a.source_system
 AND chosen.order_id = a.order_id
 AND chosen.ingest_row_id = a.representative_row_id
ORDER BY a.source_system, a.order_id;
```

### Diễn giải truy vấn

- `DENSE_RANK` giữ cả hai ứng viên của `WEB/O200` tại revision 3; nếu dùng `ROW_NUMBER` chọn ngay một dòng, xung đột tiền **50 với 55** có thể biến mất khỏi báo cáo.
- `COUNT(DISTINCT source_event_id)` và `COUNT(DISTINCT (...))` phát hiện nhiều event ID hoặc nhiều trạng thái logic ở revision cao nhất. Cả hai điều kiện phải đạt trước khi dùng `MIN(ingest_row_id)` làm đại diện kỹ thuật.
- `BOOL_AND` buộc tất cả bản sao revision thắng hợp lệ. Với `WEB/O500`, `total_amount = NULL` khiến `all_latest_valid = false`, do đó `NOT_EVALUATED` chứ không chọn revision 4.
- `WEB/O300` có `DELETE` hợp lệ ở revision 2. Đầu ra là `DELETED` và `current_total_amount = NULL`; không đưa `r06` vào bảng đơn đang hoạt động.
- `PARTNER/O100` là một nhóm khác `WEB/O100`. Nếu nguồn có order ID trùng là một vấn đề identity mapping chứ không phải duplicate theo khóa của bài.
- `MIN(ingest_row_id)` chỉ xác định **dòng bằng chứng** giữa các bản cùng event/payload; nó không được dùng để phân xử khác biệt nghiệp vụ.

**Điều kiện bắt buộc của ví dụ:** `ingest_row_id` là duy nhất trong batch, `order_revision` dương và không null, `source_system/order_id` không null/trắng, `source_event_id` ổn định. Truy vấn mẫu dùng `VALUES` sạch về metadata để minh họa thuật toán; **không** được áp nguyên truy vấn lên bảng chứa metadata lỗi và giả định những dòng bị loại khỏi `WHERE` là không tồn tại.

## 7. Preflight dữ liệu thực trước khi xếp hạng

Trong production, thay `input_rows` bằng bảng thật `raw_order_events` và chốt `:batch_id`, `:as_of`, `:knowledge_cutoff` bằng tham số có kiểu từ scheduler. Một số kiểm tra cần chạy **trước** khi chọn:

### 7.1. Kiểm tra thiếu khóa, revision, event ID và thời gian

```sql
SELECT
    batch_id,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_business_key,
    COUNT(*) FILTER (
        WHERE ingest_row_id IS NULL OR BTRIM(ingest_row_id) = ''
           OR source_event_id IS NULL OR BTRIM(source_event_id) = ''
    ) AS missing_technical_or_event_id,
    COUNT(*) FILTER (
        WHERE order_revision IS NULL OR order_revision <= 0
    ) AS invalid_revision,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_timestamps
FROM raw_order_events
WHERE batch_id = :batch_id
GROUP BY batch_id;
```

Nếu bất kỳ bộ đếm lỗi nào lớn hơn 0, job phải ghi bằng chứng và chặn chứng nhận **độ bao phủ toàn bộ batch** cho đến khi xác định tác động; không được lọc các dòng lỗi rồi gọi phần còn lại là snapshot đầy đủ.

### 7.2. ID kỹ thuật và event ID có thật sự duy nhất?

Khóa `(batch_id, ingest_row_id)` cần duy nhất. Với `(source_system, source_event_id)`, **nhiều lần nhận cùng event ID được phép nếu payload logic giống nhau**, nhưng không được mang các giá trị khác nhau:

```sql
-- Trùng ID kỹ thuật: cần sửa trước khi chọn representative_row_id.
SELECT ingest_row_id, COUNT(*) AS physical_rows
FROM raw_order_events
WHERE batch_id = :batch_id
GROUP BY ingest_row_id
HAVING COUNT(*) > 1;

-- Cùng event ID mà có nhiều payload logic khác nhau.
SELECT
    source_system, source_event_id,
    COUNT(*) AS raw_receipts,
    COUNT(DISTINCT (
        order_id, order_revision, event_at,
        operation, total_amount, currency_code, order_status
    )) AS distinct_payloads
FROM raw_order_events
WHERE batch_id = :batch_id
GROUP BY source_system, source_event_id
HAVING COUNT(DISTINCT (
    order_id, order_revision, event_at,
    operation, total_amount, currency_code, order_status
)) > 1;
```

Với retry, `ingested_at` có thể khác nhau nhưng payload logic giống nhau; giữ `first_seen_at` theo **lần đầu tiếp nhận**, `receipt_count` và tất cả ID raw để đối soát. Một ID sự kiện bị tái sử dụng cho payload khác là lỗi nguồn **không thể khắc phục bằng `DISTINCT`**.

Với dữ liệu streaming nhiều batch, cần phạm vi phát hiện retry **liên batch** nữa: nếu cùng `source_event_id` xuất hiện ở hai batch, có thể là replay hợp lệ nhưng phải có idempotency key toàn luồng và lịch sử đã xử lý. Chỉ kiểm tra trong một batch không bảo vệ được việc nhân bản ở bảng đích.

### 7.3. Chỉ một candidate thực sự hợp lệ sau đánh giá?

Không phải lúc nào cũng nên dùng `rank = 1` rồi chọn. Tại revision thắng:

- `source_event_id` chưa rõ hoặc conflict → `UNRESOLVED`.
- UPSERT thiếu `total_amount` → `NOT_EVALUATED` của selection, **FAIL** của rule completeness số tiền.
- UPSERT có số tiền âm khi contract cấm → `NOT_EVALUATED` của selection, **FAIL** của rule validity tiền.
- DELETE hợp lệ → `DELETED`; nếu downstream yêu cầu một đơn đang hoạt động, không xuất hiện ở current snapshot.
- Hai candidate hoàn toàn giống nhau (retry) → `SELECTED` hoặc `DELETED` với ID đại diện **ổn định** và metric retry.

Nếu dữ liệu cần kiểm tra **accuracy** so với hóa đơn, lựa chọn revision cao nhất chưa đủ chứng minh số tiền là đúng: phải đối soát với chứng từ độc lập có thời gian hiệu lực phù hợp.

## 8. Java 17: bộ chọn kết quả có kiểm soát và ổn định

Đoạn Java dưới đây minh họa lựa chọn representative dựa trên cùng giả định:

- Mọi event đã parse timestamp, amount; metadata đầu vào có cấu trúc.
- Revision tăng theo thứ tự nguồn cho từng khóa.
- Đối với revision mới nhất, **một event logic** có thể được nhận nhiều lần, nhưng không được có hai sự kiện hoặc payload mâu thuẫn.
- `ingestRowId` chỉ dùng làm **bằng chứng kỹ thuật**, không dùng để quyết định phiên bản nghiệp vụ.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RepresentativeOrderSelector {
    enum Operation { UPSERT, DELETE }
    enum Status { SELECTED, DELETED, UNRESOLVED, NOT_EVALUATED }

    record Key(String source, String orderId) {}

    record Event(
        String ingestRowId,
        String source,
        String orderId,
        String sourceEventId,
        long revision,
        Instant eventAt,
        Instant ingestedAt,
        Operation operation,
        BigDecimal amount,
        String currency,
        String orderStatus
    ) {
        Key key() { return new Key(source, orderId); }
    }

    record LogicalState(
        Key key,
        long revision,
        Instant eventAt,
        Operation operation,
        BigDecimal amount,
        String currency,
        String orderStatus
    ) {}

    record Decision(
        Key key,
        Status status,
        long latestRevision,
        String selectedIngestRowId,
        String selectedSourceEventId,
        BigDecimal currentAmount,
        String reasonCode,
        int receiptsAtLatestRevision
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    private static LogicalState logicalState(Event e) {
        // Coi 120.0 và 120.00 là cùng một số theo contract monetary.
        BigDecimal amount = e.amount() == null
            ? null : e.amount().stripTrailingZeros();
        return new LogicalState(
            e.key(), e.revision(), e.eventAt(), e.operation(),
            amount, e.currency(), e.orderStatus());
    }

    private static boolean payloadValid(Event e) {
        if (e.operation() == Operation.DELETE) {
            return e.amount() == null
                && e.currency() == null
                && e.orderStatus() == null;
        }
        return e.operation() == Operation.UPSERT
            && e.amount() != null && e.amount().signum() >= 0
            && "VND".equals(e.currency())
            && ("NEW".equals(e.orderStatus())
                || "PAID".equals(e.orderStatus()));
    }

    public static List<Decision> select(
        List<Event> input,
        Instant asOf,
        Instant knowledgeCutoff
    ) {
        Objects.requireNonNull(input);
        Objects.requireNonNull(asOf);
        Objects.requireNonNull(knowledgeCutoff);

        Set<String> receiptIds = new HashSet<>();
        Map<String, LogicalState> payloadByEventId = new HashMap<>();
        Map<Key, List<Event>> visible = new HashMap<>();

        for (Event e : input) {
            Objects.requireNonNull(e);
            if (!present(e.ingestRowId()) || !present(e.source())
                    || !present(e.orderId()) || !present(e.sourceEventId())
                    || e.revision() <= 0 || e.eventAt() == null
                    || e.ingestedAt() == null || e.operation() == null) {
                throw new IllegalArgumentException(
                    "Invalid event metadata; quarantine before selection");
            }
            if (!receiptIds.add(e.ingestRowId())) {
                throw new IllegalArgumentException(
                    "Duplicate ingest row ID: " + e.ingestRowId());
            }

            String eventKey = e.source() + "\u0000" + e.sourceEventId();
            LogicalState previous = payloadByEventId.putIfAbsent(
                eventKey, logicalState(e));
            if (previous != null && !previous.equals(logicalState(e))) {
                throw new IllegalArgumentException(
                    "Conflicting retries for event ID: " + eventKey);
            }

            if (!e.eventAt().isAfter(asOf)
                    && !e.ingestedAt().isAfter(knowledgeCutoff)) {
                visible.computeIfAbsent(
                    e.key(), k -> new ArrayList<>()).add(e);
            }
        }

        List<Decision> result = new ArrayList<>();
        for (var entry : visible.entrySet()) {
            Key key = entry.getKey();
            List<Event> history = entry.getValue();
            long latestRevision = history.stream()
                .mapToLong(Event::revision).max().orElseThrow();
            List<Event> latest = history.stream()
                .filter(e -> e.revision() == latestRevision).toList();

            long distinctEventIds = latest.stream()
                .map(Event::sourceEventId).distinct().count();
            Set<LogicalState> states = new HashSet<>();
            for (Event e : latest) states.add(logicalState(e));

            if (distinctEventIds != 1 || states.size() != 1) {
                result.add(new Decision(
                    key, Status.UNRESOLVED, latestRevision,
                    null, null, null, "SAME_REVISION_CONFLICT",
                    latest.size()));
                continue;
            }

            // Chỉ phá hòa kỹ thuật SAU KHI các nội dung logic đồng nhất.
            Event representative = latest.stream()
                .min(Comparator.comparing(Event::ingestRowId))
                .orElseThrow();
            boolean valid = latest.stream().allMatch(
                RepresentativeOrderSelector::payloadValid);
            if (!valid) {
                result.add(new Decision(
                    key, Status.NOT_EVALUATED, latestRevision,
                    null, representative.sourceEventId(), null,
                    "INVALID_LATEST_PAYLOAD", latest.size()));
                continue;
            }
            if (representative.operation() == Operation.DELETE) {
                result.add(new Decision(
                    key, Status.DELETED, latestRevision,
                    representative.ingestRowId(),
                    representative.sourceEventId(), null,
                    "AUTHORITATIVE_TOMBSTONE", latest.size()));
            } else {
                result.add(new Decision(
                    key, Status.SELECTED, latestRevision,
                    representative.ingestRowId(),
                    representative.sourceEventId(),
                    representative.amount(), "LATEST_VALID_REVISION",
                    latest.size()));
            }
        }
        result.sort(
            Comparator.comparing((Decision d) -> d.key().source())
                .thenComparing(d -> d.key().orderId()));
        return List.copyOf(result);
    }
}
```

### Điểm cần hiểu trong Java

- `LogicalState` dùng `BigDecimal.stripTrailingZeros()` để `120.0` và `120.00` có cùng giá trị theo contract về tiền. Nếu **scale chính là thông tin nghiệp vụ cần kiểm tra**, đừng chuẩn hóa scale trước khi đối chiếu; tạo rule riêng.
- Map `payloadByEventId` phát hiện **cùng ID sự kiện nhưng payload khác nhau** trên toàn input. Nó cho phép nhiều receipt giống hệt logic dù `ingestedAt` khác nhau. Bước preflight thực tế có thể ghi retry và chọn `first_seen_at` để giữ knowledge cutoff chính xác.
- `Set<LogicalState>` và `distinctEventIds` đều phải cho thấy một trạng thái logic duy nhất. Nếu một trong hai không đạt, không gọi `min(ingestRowId)` để chọn người thắng.
- `NOT_EVALUATED` khi revision mới nhất không hợp lệ **không được chuyển thành SELECTED của revision cũ**. Trạng thái này cần kết hợp `FAIL` ở rule input completeness/validity để giải thích.
- `DELETE` là một kết quả resolution hợp lệ, không phải một UPSERT thiếu tiền. Quyết định xóa có thể tác động đến các bảng serving; giữ bằng chứng tombstone và lịch sử đã được phép lưu.
- `select` chỉ xuất kết quả cho các khóa có event đã thấy trong cutoff. Để tính **coverage trên tập kỳ vọng**, cần một danh sách expected keys độc lập và đối chiếu bổ sung `NO_CANDIDATE`.

**Phạm vi ví dụ:** code Java chủ ý không tạo lớp kết nối DB hoặc xử lý source ID không tồn tại; nó nhận input đã chuẩn hóa kiểu và trả kết quả giải thích được. Trong production, lưu `run_id`, `rule_version`, `as_of`, `knowledge_cutoff`, identity policy version và trạng thái job vào bảng kết quả.

## 9. Sai lầm thường gặp: “deterministic” không đồng nghĩa “hợp lệ”

| Cách làm | Trông có vẻ hợp lý | Sai ở đâu? |
|---|---|---|
| `ROW_NUMBER() ... ORDER BY ingested_at DESC` | Chọn dòng nhận mới nhất. | Revision cũ đến muộn có thể ghi đè trạng thái mới. |
| `ROW_NUMBER() ... ORDER BY event_at DESC` | Chọn event time mới nhất. | Hai event cùng thời điểm có thể mâu thuẫn; cần sequence/revision đáng tin. |
| `ROW_NUMBER() ... ORDER BY revision DESC, ingest_row_id ASC` | Luôn có đúng một dòng, lặp lại được. | Che mâu thuẫn trong cùng revision nếu chưa kiểm tra các candidate hòa. |
| `GROUP BY key; MAX(total_amount)` | Không còn nhiều dòng. | Số tiền lớn nhất không có nghĩa là bản mới nhất hoặc đúng. |
| `SELECT DISTINCT *` | Xóa hàng giống nhau. | ID tiếp nhận hoặc timestamp khác nhau khiến retry không biến mất; có thể mất chứng cứ. |
| `DISTINCT ON (key)` không có `ORDER BY` đầy đủ | Câu SQL ngắn. | Dòng được giữ có thể phụ thuộc execution plan/thứ tự vật lý. |
| Chọn revision hợp lệ cao nhất, bỏ revision mới hơn bị lỗi | “Cứ có dữ liệu để chạy.” | Che mất vi phạm của phiên bản mới và phục vụ trạng thái stale. |
| Bỏ tombstone vì cột amount null | “Lọc dữ liệu thiếu.” | Hồi sinh một đơn đã bị xóa. |
| Đếm mọi revision cũ là duplicate sai | Tỷ lệ trùng rất lớn. | Lịch sử CDC nhiều phiên bản có thể hoàn toàn hợp lệ. |
| Chọn đúng một dòng rồi không kiểm tra nữa | “Đã đạt uniqueness.” | Bản được chọn có thể không chính xác, không hợp lệ hoặc thiếu thuộc tính. |

### 9.1. `DISTINCT ON` khi nào dùng được?

PostgreSQL hỗ trợ `DISTINCT ON (business_key)`, rất hữu ích sau khi **đã chứng minh mọi candidate đồng hạng mang cùng giá trị** và có thứ tự xác định:

```sql
-- Chỉ dùng sau preflight và khi tie ở revision cao nhất đã được giải quyết.
SELECT DISTINCT ON (source_system, order_id)
       source_system, order_id, ingest_row_id,
       order_revision, total_amount
FROM dq_eligible_latest_rows
ORDER BY
    source_system, order_id,
    order_revision DESC,
    ingest_row_id ASC;
```

`dq_eligible_latest_rows` trong ví dụ là **tập đã vượt kiểm tra conflict/validity**, không phải bảng raw tùy ý. Nếu quan hệ phiên bản của nguồn không bảo đảm tổng thứ tự thì không thể biến một phép chọn kỹ thuật thành kết luận nghiệp vụ.

### 9.2. Dữ liệu thiếu khóa hoặc batch rỗng

`PARTITION BY order_id` sẽ tạo nhóm riêng cho mọi dòng có `order_id IS NULL`, dù chúng có thể là nhiều đơn không liên quan. Cần rule completeness cho khóa, đưa dòng thiếu khóa vào quarantine và **không chọn một đại diện giả**.

Nếu cả batch chưa đến, truy vấn selection trả **0 dòng**, không phải “0 duplicate, 100% unique”. Cần so manifest: số nguồn/batch/partition, số event hoặc khoảng revision dự kiến, watermark và SLA. Đây là vấn đề completeness/timeliness cấp tập dữ liệu, ảnh hưởng điều kiện chứng nhận uniqueness.

## 10. Đo uniqueness đúng và theo dõi độ bao phủ

Một hệ thống giám sát tốt phân biệt **số lần nhận**, **số sự kiện logic**, **số phiên bản lịch sử**, **số khóa nghiệp vụ** và **số nhóm quyết định được**:

| Metric | Tử số / cách tính | Mẫu số | Điều cần tránh |
|---|---|---|---|
| **Physical receipt count** | `COUNT(*)` raw | Không phải tỷ lệ | Không đồng nhất với số đơn hiện hành. |
| **Distinct source-event count** | Số cặp `(source_system, source_event_id)` không null | Toàn bộ input hợp lệ | Không dùng một sự kiện retry nhiều lần làm nhiều event. |
| **Exact retry receipts** | Tổng `MAX(receipts_per_event − 1, 0)` trên event ID có cùng payload | Tổng receipt đủ điều kiện | Phải tách retry giống hệt và trùng event ID xung đột. |
| **Historical revision count** | Số revision logic của một key | Số key/số phiên bản theo phạm vi | Nhiều revision không nhất thiết là dữ liệu lỗi. |
| **Same-revision conflict rate** | Nhóm key có nhiều event/payload mâu thuẫn ở revision thắng | Nhóm key có revision thắng đã xác định | Đừng tự chọn MIN/MAX rồi che conflict. |
| **Decision coverage** | Số nhóm `SELECTED + DELETED` | Số key kỳ vọng cần ra quyết định | Không coi `NOT_EVALUATED` là PASS. |
| **Active-value coverage** | Số key `SELECTED` có trạng thái hiện hành | Số key kỳ vọng phải còn hoạt động | `DELETED` là quyết định nhưng không có current value. |
| **Uniqueness of curated snapshot** | Key có đúng một bản active trong bảng serving | Key active được kỳ vọng | Không chỉ đếm trên các key đã publish nếu còn key bị thiếu. |
| **Post-selection DQ** | Key đại diện đạt completeness/validity/accuracy/consistency | Key có đại diện đã được kiểm tra | Uniqueness không thay cho các chiều khác. |

Với 13 receipt của mục 5:

- **Bảy** khóa nghiệp vụ quan sát được; **năm** nhóm có hơn một receipt, nhưng không phải cả năm đều là lỗi.
- **Một** receipt retry dư đã xác nhận (`r03`) từ cùng `source_event_id` và payload, không phải sáu receipt dư nói chung.
- **Một** nhóm xung đột revision thắng (`WEB/O200`).
- **Một** nhóm có latest payload không hợp lệ (`WEB/O500`).
- **Năm trên bảy** nhóm có quyết định xác định, trong đó một nhóm là tombstone.

**Record error rate** còn phải dựa trên định nghĩa: nếu đếm *khóa có vấn đề xử lý* thì `2/7 ≈ 28,57%` cho `O200/O500`; nếu đếm **số lượt rule FAIL** thì cần kết quả của các rule rõ ràng và mẫu số lượt kiểm tra. `UNRESOLVED` có thể phát sinh một `FAIL` của rule uniqueness logic; `NOT_EVALUATED` ở phép chọn có thể đi kèm `FAIL` của rule completeness giá trị. Không cộng hai mã reason của một khóa rồi gọi thành hai bản ghi lỗi.

### 10.1. SQL đối chiếu danh sách khóa kỳ vọng với kết quả

Giả sử `dq_expected_keys` có mỗi khóa `(run_id, source_system, order_id)` **một lần**; `dq_selection_results` lưu đúng một kết quả cuối cho mỗi khóa cùng `rule_version`:

```sql
WITH expected AS (
    SELECT source_system, order_id
    FROM dq_expected_keys
    WHERE run_id = :run_id
),
decisions AS (
    SELECT source_system, order_id, selection_status
    FROM dq_selection_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT e.source_system, e.order_id, d.selection_status
    FROM expected AS e
    LEFT JOIN decisions AS d
      ON d.source_system = e.source_system
     AND d.order_id = e.order_id
)
SELECT
    COUNT(*) AS expected_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'SELECTED'
    ) AS selected_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'DELETED'
    ) AS deleted_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'UNRESOLVED'
    ) AS unresolved_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'NOT_EVALUATED'
           OR selection_status IS NULL
    ) AS not_evaluated_or_missing,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE selection_status IN ('SELECTED', 'DELETED')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS decision_coverage_pct
FROM joined;
```

Để tìm **kết quả lạc ngoài manifest**, cần thêm anti-join từ `dq_selection_results` về `dq_expected_keys`. Nếu `expected_keys = 0` thì tỷ lệ trả `NULL` nhờ `NULLIF`; cần đối soát manifest/batch scheduler, không tự báo 100%.

### 10.2. Kiểm tra hậu chọn: bảng active phải thật sự duy nhất

Sau khi chỉ publish các nhóm `SELECTED` và bảo đảm idempotent upsert, bảng `curated_current_orders` có thể được kiểm tra:

```sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS active_versions
FROM curated_current_orders
WHERE snapshot_id = :snapshot_id
GROUP BY source_system, order_id
HAVING COUNT(*) <> 1;
```

Truy vấn phát hiện **key đang xuất hiện nhiều lần**, nhưng **không phát hiện key hoàn toàn mất khỏi curated table**. Muốn kiểm tra cả thiếu key, join với `expected_active_keys`. Ngoài ra, nên có ràng buộc database `UNIQUE(snapshot_id, source_system, order_id)` để ngăn ghi trùng từ đầu. Nếu bảng theo thời gian có nhiều bản lịch sử, uniqueness phải áp ở **grain active/as-of**, không chặn lịch sử hợp lệ.

## 11. Quality gate, quarantine, replay và giám sát

```mermaid
flowchart LR
    A["Raw receipts / CDC / manifest"] --> B["Profiling + validation + event-ID check"]
    B --> C["As-of + knowledge cutoff"]
    C --> D["DENSE_RANK latest revision"]
    D --> E["Tie / conflict / payload validation"]
    E -->|SELECTED| F["Upsert current snapshot"]
    E -->|DELETED| G["Tombstone current state"]
    E -->|UNRESOLVED| H["Quarantine conflicted group"]
    E -->|NOT_EVALUATED| I["Repair missing/invalid input"]
    F --> J["Post-selection uniqueness + other DQ rules"]
    G --> J
    H --> K["Metrics + incident ownership"]
    I --> K
    J --> K
    K --> L["Quality gate / publish / replay"]
```

### Những tình huống cần cảnh báo riêng

| Tình huống | Outcome chọn | Hành động |
|---|---|---|
| Hai event ID khác nhau ở cùng revision với tổng tiền khác nhau. | `UNRESOLVED` | Cách ly nhóm, yêu cầu owner nguồn làm rõ sequence hoặc revision. |
| Retry giống hệt tăng đột biến ở một nguồn. | Vẫn `SELECTED` nếu chỉ là retry. | Theo dõi retry rate; kiểm tra transport, consumer ACK, idempotency. |
| Revision cũ đến muộn. | Revision mới vẫn thắng nếu policy thứ tự đúng. | Ghi late-event metric, đo SLA, không ghi đè current. |
| UPSERT mới nhất thiếu số tiền. | `NOT_EVALUATED` của selection; completeness `FAIL`. | Không fallback âm thầm; quarantine input, phản hồi nguồn. |
| DELETE mới nhất hợp lệ. | `DELETED`. | Áp tombstone đúng chỗ, giữ lineage theo retention policy. |
| Thiếu ID khóa hoặc event ID. | Không đủ điều kiện lựa chọn. | Đưa vào preflight quarantine, không tự gộp `NULL`. |
| Batch chưa đến hoặc thiếu partition. | Không thể xác nhận selection coverage. | Kiểm tra manifest, watermark và timeliness, chặn chứng nhận theo SLA. |
| Snapshot đã publish hai bản active cùng khóa. | Hậu chọn uniqueness `FAIL`. | Kiểm tra race/upsert/transaction; sửa và replay idempotent. |

**Tách hai loại hành động:** khi nguồn gửi hai bản mâu thuẫn, chất lượng **bản ghi nguồn** có lỗi; khi resolver không có policy hoặc DB không sẵn sàng, đó là **lỗi thực thi/cấu hình**, không nên quy mọi bản ghi là sai. `NOT_EVALUATED` không được tính là `PASS` hoặc lặng lẽ biến khỏi dashboard.

### 11.1. Bằng chứng cần lưu

Mỗi quyết định cần mang tối thiểu:

```text
run_id
snapshot_id
batch_id
source_system
order_id
rule_id / rule_version
as_of / knowledge_cutoff
source_event_id / chosen_revision
selected_ingest_row_id (nếu có)
selection_status / reason_code
candidate_count / retry_receipts / conflict_details
raw_payload_reference / checked_at / owner
```

Không nhất thiết lưu toàn bộ payload nhạy cảm vào bảng metrics công khai. Dùng ID bằng chứng, checksum hoặc đường dẫn có phân quyền. Lịch sử retry, update và delete cần tuân thủ retention/privacy policy.

### 11.2. Idempotency và race condition

Một job retry có thể chạy hai lần trên cùng batch. Nếu mỗi lần `INSERT` tất cả kết quả vào `curated_current_orders` mà không khóa, uniqueness vẫn thất bại dù resolver chọn đúng một dòng.

Quy trình sản xuất cần:

1. Tính quyết định cho một `run_id/snapshot_id` bất biến và kiểm tra completeness của expected keys.
2. Dùng transaction, staging và `MERGE/INSERT ... ON CONFLICT` phù hợp với khóa duy nhất thực sự.
3. Đảm bảo **không có hai job cùng overwrite trạng thái current** theo thứ tự bất định; dùng version check/optimistic concurrency hoặc quản lý quyền publish snapshot.
4. Tách **lịch sử các attempt** với **kết quả cuối** theo `(run_id, business_key, rule_version)`.
5. Gắn checksum/lineage để nhận biết chạy lại cùng dữ liệu và phân biệt **reproduce** với **re-evaluate**.

**Reproduce:** dùng cùng raw event set, `as_of`, cutoff, revision policy và rule version để tạo lại kết quả cũ. **Re-evaluate:** chủ động nhận thêm late events hoặc policy mới, tạo kết quả theo run/version khác; không xóa kết quả cũ rồi cho rằng dữ liệu tự “hết trùng”.

## 12. Bài thực hành: chọn đại diện và giải thích bằng chứng

Sử dụng 13 receipt, bảy khóa và hợp đồng `order_revision` ở mục 5. Tất cả giá trị amount dưới đây là ví dụ, không phải số liệu sản xuất.

### Bài 1 — Chọn đại diện

1. Liệt kê `source_system, order_id, selected_ingest_row_id, selection_status` cho bảy khóa.
2. Vì sao `r03` được coi là retry, còn `r01` không phải retry? Revision khác có nghĩa gì?
3. Với `WEB/O200`, hai dòng cùng revision có số tiền khác nhau. Vì sao chọn `MIN(ingest_row_id)` không đủ?
4. Với `WEB/O300`, nếu lọc mọi dòng có `total_amount IS NULL` trước khi xếp revision, kết quả sai như thế nào?
5. Với `WEB/O400`, nếu dùng `MAX(ingested_at)`, dòng nào được chọn? Vì sao điều đó vi phạm contract?
6. Vì sao `PARTNER/O100` không được loại như một bản trùng của `WEB/O100`?

### Bài 2 — Chỉ số uniqueness và coverage

1. Tính số receipt raw, số khóa nghiệp vụ quan sát, số receipt dư nếu mỗi khóa chỉ còn một đại diện.
2. Trong số receipt dư, xác định **chính xác** bao nhiêu bản là retry cùng event ID trong ví dụ.
3. Tính `decision coverage` và `usable current value coverage` trên bảy khóa kỳ vọng.
4. Nếu thêm một khóa `WEB/O700` trong manifest nhưng không có event, số đo coverage mới là bao nhiêu?
5. Nếu `WEB/O500` có số tiền null ở revision mới nhất, nên làm gì với revision 4? Có được đếm như SELECTED hợp lệ không?

### Bài 3 — Kiểm tra SQL và Java

1. Dùng `DENSE_RANK` thay `ROW_NUMBER`, tạo hai phiên bản cùng mức rank và chứng minh các candidate mâu thuẫn đều được giữ để phân loại.
2. Viết `GROUP BY source_system, source_event_id` và đếm các payload logic khác nhau. Tạo hai receipt có cùng event ID nhưng total khác nhau.
3. Đảo thứ tự `List<Event>` và chia dữ liệu thành nhiều batch xử lý nội bộ trong Java; so sánh kết quả sau khi gom theo khóa.
4. Tạo hai receipt giống hệt dữ liệu nghiệp vụ nhưng `ingested_at` khác nhau; bảo đảm selection vẫn ổn định theo `ingest_row_id`.
5. Thêm revision 6 của `WEB/O100` là `UPSERT` nhưng thiếu currency; dự kiến trạng thái selection nào?

### Bài 4 — Tình huống stream và khôi phục

Giả sử nguồn gửi event `WEB/O400` revision 6 với `event_at = 14:30`, nạp lúc 14:31, trong khi mốc `as_of` của run gốc là 14:00 và cutoff 15:00.

1. Vì sao revision 6 **không thuộc** snapshot `as_of 14:00` dù đã được hệ thống biết?
2. Khi chạy snapshot mới `as_of 15:00`, revision 6 có thể thắng như thế nào?
3. Nếu revision 6 là DELETE, output current còn bản UPSERT không?
4. Nếu nguồn mất cả batch `B-091`, làm sao phát hiện mà không chỉ đếm số duplicate?
5. Đề xuất quality gate cho xung đột đồng revision, lỗi payload mới nhất, snapshot thiếu khóa và bảng curated trùng key.

### Đáp án đối chiếu

| Khóa | Selection | Đại diện |
|---|---|---|
| `WEB/O100` | `SELECTED` | `r02`, revision 2, amount 120. |
| `WEB/O200` | `UNRESOLVED` | Không chọn; `r04/r05` mâu thuẫn. |
| `WEB/O300` | `DELETED` | `r07` tombstone, không hồi sinh `r06`. |
| `PARTNER/O100` | `SELECTED` | `r08`, nguồn độc lập. |
| `WEB/O400` | `SELECTED` | `r09`, revision 5; không chọn `r10` đến muộn. |
| `WEB/O500` | `NOT_EVALUATED` | Revision 5 không hợp lệ; không chọn revision 4. |
| `WEB/O600` | `SELECTED` | `r13`, tổng tiền 0 là hợp lệ. |

**Bài 2:** `13` receipt và `7` khóa. `13 − 7 = 6` là **dòng dư để biến thành snapshot một trạng thái/khóa**, nhưng phần lớn là history; trong ví dụ chỉ `r03` là **một receipt retry dư cùng event ID**. Decision coverage = `5/7 ≈ 71,43%`; usable current value coverage = `4/7 ≈ 57,14%`. Nếu thêm expected key `WEB/O700` chưa có event, hai tỷ lệ lần lượt còn `5/8 = 62,5%` và `4/8 = 50%`; `O700` cần `NO_CANDIDATE`/missing-key coverage, không được bỏ khỏi mẫu số.

**Bài 3:** trùng cùng revision chưa chắc có cùng payload. `DENSE_RANK` giữ cả hai; `ROW_NUMBER` trước kiểm tra tie sẽ che conflict. Mọi lần nhận cùng `source_event_id` mà mang payload khác là input error. Việc đảo thứ tự danh sách **không được** làm đổi quyết định. Revision mới thiếu currency được đánh `NOT_EVALUATED`, còn rule completeness/validity riêng phải ghi `FAIL`.

**Bài 4:** revision 6 có `event_at > as_of 14:00` nên không được dùng ở run gốc. Với `as_of 15:00` và cutoff phù hợp, nếu revision 6 đã đến và hợp lệ thì nó thắng revision 5. Nếu là DELETE hợp lệ, kết quả là `DELETED`. Batch mất toàn bộ cần expected batch/partition manifest, SLA ingestion và watermark để phát hiện.

## 13. Checklist đưa representative selection vào pipeline

1. **Đúng khóa và grain:** chốt nguồn + business key, loại bản ghi, partition và mốc snapshot; không gộp khóa null.
2. **Phân biệt event với state:** revision lịch sử không tự động là duplicate; retry cùng event ID phải có payload giống nhau.
3. **Thứ tự có thẩm quyền:** revision/sequence theo hợp đồng nguồn, không mặc định chọn ingestion time hoặc thứ tự vật lý.
4. **Xử lý hòa trước khi phá hòa:** chỉ dùng ID kỹ thuật ổn định giữa các candidate có ý nghĩa nghiệp vụ **đồng nhất**.
5. **Không che lỗi mới nhất:** payload revision thắng sai → `NOT_EVALUATED` và input rule FAIL; không fallback bản cũ bí mật.
6. **Không hồi sinh bản đã xóa:** tombstone được ghi thành quyết định có lineage, phân biệt với giá trị thiếu.
7. **Chốt thời gian và phiên bản:** `as_of`, `knowledge_cutoff`, raw snapshot, nguồn/identity policy và `rule_version`.
8. **Giữ bằng chứng:** raw row ID, source event ID, chosen revision, candidate count, conflict/retry details và reason code.
9. **Đo đủ mẫu số:** raw receipts, logical events, retry, conflict, expected keys, decision coverage và post-selection uniqueness.
10. **Vận hành an toàn:** unique constraints, idempotent upsert, concurrency control, quality gate, quarantine, cảnh báo watermark và replay có thể tái hiện.

**Ghi nhớ:** “Lựa chọn bản ghi đại diện theo quy tắc xác định” không phải là xóa mọi dòng trùng khóa hay lấy dòng đến sau cùng. Một kết quả đáng tin cậy phải dựa trên **grain và phiên bản nguồn đúng**, kiểm tra **đồng revision có thực sự cùng ý nghĩa**, xử lý **retry, bản cũ đến muộn và tombstone**, đồng thời **giữ đầy đủ bằng chứng khi chưa thể quyết định**. Khi kết hợp SQL/Java, kiểm soát quality gate và chỉ số có mẫu số rõ ràng, hệ thống DATA_QUALITY mới vừa bảo đảm tính duy nhất của snapshot vừa không đánh mất lịch sử nghiệp vụ.
