# Kiểm tra tệp, cấu trúc và dấu hiệu lô nạp không đầy đủ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định rõ **lô nạp (batch)**, **manifest**, **tệp**, **partition**, **logical record**, **record version**, **cutoff** và những trạng thái cần có trước khi công bố dữ liệu.
2. Kiểm tra **sự tồn tại, danh tính, phiên bản, dung lượng, checksum, định dạng, encoding, schema, header và tính đọc được** của tệp; phân biệt dấu hiệu *đang upload* với tệp đã đóng.
3. Phát hiện lô nạp **thiếu tệp, thiếu partition, thiếu số bản ghi, thiếu kỳ, nhận nhầm phiên bản, có tệp trùng/thừa**, hoặc chỉ tải được một phần dù một vài tệp đã qua kiểm tra.
4. Thiết kế **kiểm soát ở cấp manifest → file → logical record → batch → data product**, tránh việc kiểm một tệp thành công rồi kết luận toàn bộ lô hoàn tất.
5. Diễn giải đúng **độ đầy đủ, hợp lệ, tính kịp thời, nhất quán, duy nhất và độ chính xác** trong phạm vi kiểm soát batch; không xem tệp parse được là dữ liệu nghiệp vụ chính xác.
6. Thực hành **PostgreSQL** để lưu expected file manifest, actual observed files, trạng thái kiểm tra, số lượng, lỗi và bằng chứng; triển khai truy vấn tìm file thiếu/thừa/trùng, lệch checksum/schema, thiếu record và lô chưa đủ điều kiện công bố.
7. Thực hành **Java 17+** dùng NIO, SHA-256, decoder UTF-8 nghiêm ngặt và bộ kiểm tra cấu trúc CSV có giới hạn hợp đồng; định nghĩa rõ khi nào cần thư viện parser chuyên dụng.
8. Xây dựng **runbook, cảnh báo, idempotency, retry, backfill, bảo mật, lineage và kiểm thử** để phát hiện, cách ly và khôi phục lô nạp thiếu một cách có thể kiểm toán.

**Bối cảnh:** Đây là bài thuộc chương **Kiểm soát theo lô** của module **DATA_QUALITY**. Module tập trung đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm tra định dạng; người học thực hành data profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng **SQL/Java**. Chủ đề trực tiếp là **kiểm tra tệp, cấu trúc và dấu hiệu lô nạp không đầy đủ**.

**Nguyên tắc:** *Một tệp đọc được không bảo đảm cả lô đã đủ; một lô có đủ số tệp không bảo đảm mỗi tệp đủ nội dung; và đủ nội dung kỹ thuật không đồng nghĩa dữ liệu nghiệp vụ chính xác.* Kết luận phải dựa trên **danh sách kỳ vọng độc lập**, bằng chứng nguồn và một **cutoff** rõ ràng.

## 1. Tình huống mở đầu: tất cả tệp đã tải đều hợp lệ, nhưng batch vẫn thiếu

Hệ thống bán hàng nhận dữ liệu theo ngày `2026-12-09` từ ba nguồn:

| Tệp kỳ vọng theo manifest đã chốt | Nguồn | Kỳ/partition | Số logical records kỳ vọng |
| --- | --- | --- | ---: |
| `web-orders-20261209.csv` | WEB | 2026-12-09 | 5.000 |
| `pos-orders-20261209.csv` | POS | 2026-12-09 | 3.000 |
| `partner-orders-20261209.csv` | PARTNER | 2026-12-09 | 2.000 |
| **Toàn lô** | | | **10.000** |

Tại cutoff `2026-12-10 07:00:00+07:00`, ingestion ghi nhận:

| Tệp quan sát | Header/UTF-8/CSV | Checksum so manifest | Số record đọc được | Trạng thái |
| --- | --- | --- | ---: | --- |
| WEB | PASS | PASS | 5.000 | COMPLETE |
| POS | PASS | PASS | 3.000 | COMPLETE |
| PARTNER | Chưa có file | Không thể kiểm | 0 | MISSING |

Nếu chỉ chạy:

```sql
SELECT COUNT(*) FROM files_loaded WHERE parse_status = 'PASS';
-- 2
```

rồi ghi `"100% loaded files valid"`, hệ thống có thể tạo ảo giác chất lượng tốt. Hai tệp đã nhận **đều hợp lệ**, nhưng **toàn bộ lô chỉ có 8.000/10.000 logical records kỳ vọng** (dưới các điều kiện manifest đã duyệt). File PARTNER chưa đến và **không được tính là tệp có 0 lỗi**.

\[
\text{File coverage}=\frac{2}{3}\approx66{,}67\%,
\qquad
\text{Record coverage theo manifest}=\frac{8000}{10000}=80\%.
\]

Vì `expected_files=3` và `observed_verified_files=2`, quyết định nên là **`INCOMPLETE_BATCH`** hoặc **`NOT_READY`** theo chính sách phát hành, dù 8.000 dòng đã nhận parse thành công. Nếu đây là báo cáo tài chính bắt buộc đầy đủ cả ba nguồn, phải **chặn công bố**. Với một dashboard cho phép dữ liệu tạm thời, phải ghi **`PARTIAL/PROVISIONAL`**, phạm vi rõ và bằng chứng nguồn bị thiếu; không được đặt tên output như một snapshot hoàn chỉnh.

### 1.1. Tình huống khó hơn: đủ ba file nhưng thiếu 200 record

Giả sử PARTNER cuối cùng xuất hiện; file còn nguyên cấu trúc CSV và được đọc thành công, nhưng chỉ có **1.800 dòng** thay vì 2.000. Manifest và checksum cần được đọc đúng:

- Nếu manifest đã chốt **dung lượng/checksum cho đúng file 2.000 dòng** và actual khác checksum, tệp có dấu hiệu **truncated/wrong version/tampering**.
- Nếu manifest chỉ có expected count mà **không có checksum** hoặc producer đã phát hành manifest không khớp, cần so số record và điều tra producer; không tự khẳng định “cắt đuôi file” khi chưa có bằng chứng byte.
- Nếu actual file có 2.000 physical lines nhưng parser chỉ tạo 1.800 logical records, cần xét **CSV multiline, blank lines, record rejection và cách đếm**.

Kết luận được hỗ trợ là **`RECORD_COUNT_MISMATCH`** hoặc **`STRUCTURE_ERROR`** theo bằng chứng cụ thể, **không** tự suy “200 khách hàng chắc chắn bị mất” nếu grain và manifest chưa cùng định nghĩa.

### 1.2. Ba loại “đã xong” khác nhau

| Mức | Điều kiện kết luận | Điều chưa được chứng minh |
| --- | --- | --- |
| **File arrived** | Object/message có thể quan sát và có locator | Đã upload xong hoặc nội dung đúng |
| **File verified** | Version/size/hash/format/schema/parse/record count đạt theo contract | Cả batch có đủ mọi tệp khác |
| **Batch complete** | Manifest đã chốt, mọi file/partition expected được kiểm, reconciliation đạt và dependency sẵn sàng | Mọi giá trị nghiệp vụ trong từng dòng chính xác |

**Không lấy `file_exists=true` làm `batch_complete=true`.**

## 2. Khái niệm và đơn vị kiểm soát

| Khái niệm | Định nghĩa vận hành | Ví dụ |
| --- | --- | --- |
| **Logical batch** | Một tập dữ liệu được xác định bởi khóa kỳ, nguồn, phạm vi và version | Tất cả orders 2026-12-09 |
| **Batch ID** | Định danh duy nhất cho lần phát hành/nhận có chủ đích | `orders-20261209-source-v1` |
| **Manifest** | Danh sách nguồn/tệp/partition và điều kiện kỳ vọng | Ba expected files, counts và digests |
| **Expected file** | Đối tượng nguồn bắt buộc theo manifest | `partner-orders-...csv` |
| **Observed object** | Phiên bản tệp thật sự được nhìn thấy | Object version `V5` trong kho |
| **File identity** | Namespace + logical file key + immutable object version/digest | `partner/v5/2026-12-09` |
| **Physical line** | Dòng văn bản theo ký tự xuống dòng | Không bằng CSV logical record khi có quoted newline |
| **Logical record** | Đơn vị dữ liệu parse theo contract | Một order trong CSV/JSONL |
| **Record version** | Một phiên bản cụ thể của bản ghi nguồn | `order-9@batch-v2` |
| **Partition/kỳ** | Đơn vị kỳ vọng theo source/calendar | `source=POS, business_date=2026-12-09` |
| **As-of/cutoff** | Thời điểm dữ liệu và phiên bản nguồn được phép dùng | 07:00 ngày 10/12 tại +07 |
| **Watermark** | Dấu mốc tiến độ sự kiện đã xử lý với ngữ nghĩa được định nghĩa | Tối đa event time được producer xác nhận |
| **Finalization** | Nguồn công bố manifest/file set đã chốt | `FINALIZED` với authority |
| **Gate** | Điều kiện bắt buộc có outcome và evidence | `expected_file_count = verified_file_count` |

### 2.1. Nguồn sự thật cho “kỳ vọng” phải độc lập

Lỗi phổ biến:

```text
expected_files = count(files_that_arrived)
received_files = count(files_that_arrived)
=> always 100%
```

Một expected manifest phải đến từ **hợp đồng nguồn, lịch phát sinh, bảng phân vùng kỳ vọng hoặc nguồn kiểm soát có thẩm quyền**, không được tính từ những file đã tới rồi tự coi là danh sách đủ.

Manifest nên có `manifest_version`, `source_owner`, `valid_from`/`recorded_at` hoặc snapshot, trạng thái `DRAFT/FINALIZED/REVOKED`, thời hạn cuối và bằng chứng nguồn. Nếu manifest **chưa có hoặc chưa FINALIZED**, không được kết luận lô đủ dù tình cờ có 3 file. Có thể tạm đánh `MANIFEST_NOT_READY` và tiếp tục nhận dữ liệu ở trạng thái provisional.

### 2.2. Grain của record count

Ví dụ một CSV chứa:

```text
3 physical lines
1 header
1 logical record with multiline quoted note (2 physical lines)
```

Một phép `wc -l` không thể nói chính xác số logical records. Tương tự:

- Một Kafka record có thể mang **một** business event hoặc một batch chứa **mảng nhiều events**.
- Một Parquet row group có thể chứa hàng nghìn logical rows; số row groups không phải số row.
- Một API page có thể trả danh sách nhiều objects, có pagination token.
- Một payment có thể có nhiều retry attempts, nhưng batch manifest đếm **logical payments**.

Hãy ghi rõ `record_count_kind` như `CSV_LOGICAL_ROWS_EXCLUDING_HEADER`, `PARQUET_ROWS`, `EVENTS` hay `DISTINCT_BUSINESS_ENTITIES`; chỉ so các số đếm **cùng ngữ nghĩa**.

## 3. Những tầng kiểm tra cần thiết

```mermaid
flowchart TD
    A["Expected manifest + source contract"] --> B{"Manifest FINALIZED?"}
    B -->|"Không"| N["MANIFEST_NOT_READY"]
    B -->|"Có"| C["Resolve expected file identities"]
    C --> D["Observe immutable file versions"]
    D --> E{"Đủ expected files/partitions?"}
    E -->|"Không"| M["INCOMPLETE_BATCH + evidence"]
    E -->|"Có"| F["Bytes size/hash/compression/encoding"]
    F --> G{"File identity + integrity đúng?"}
    G -->|"Không"| Q["FILE_INTEGRITY_FAILURE"]
    G -->|"Có"| H["Structure/schema/parser/readability"]
    H --> I{"Schema and parse pass?"}
    I -->|"Không"| R["STRUCTURE_ERROR / quarantine"]
    I -->|"Có"| J["Logical rows + trailer/manifest counts"]
    J --> K{"Counts and reconciliation pass?"}
    K -->|"Không"| S["COUNT_MISMATCH"]
    K -->|"Có"| L["Check every source and batch gate"]
    L --> T{"All applicable gates ready/pass?"}
    T -->|"Không"| U["BLOCKED / NOT_READY"]
    T -->|"Có"| V["ELIGIBLE_TO_PUBLISH"]
```

**Thứ tự không bắt buộc phải tuần tự trong engine**: một số kiểm tra có thể chạy song song. Nhưng khi kết luận, **mọi kiểm soát bắt buộc và bằng chứng của chúng phải được xét**; không “pass file” để bỏ qua trạng thái manifest hoặc reconciliation.

### 3.1. Các nhóm điều kiện

| Nhóm | Kiểm tra | Outcome không đạt |
| --- | --- | --- |
| Availability | Expected file/partition có đến đúng cutoff? | `MISSING_EXPECTED_FILE` |
| Identity | Đúng object version, source, business date, logical key? | `WRONG_FILE_VERSION` hoặc `UNEXPECTED_FILE` |
| Integrity | Byte size, SHA-256, declared compression, checksum match? | `CHECKSUM_MISMATCH`, `SIZE_MISMATCH` |
| Serialization | File thực sự giải nén, giải mã và parse được? | `DECOMPRESSION_FAILURE`, `INVALID_UTF8` |
| Schema | Header/field names/count/order/types/schema version? | `SCHEMA_MISMATCH` |
| Completeness | Row count, partitions, trailer count, expected keys? | `RECORD_COUNT_MISMATCH` |
| Uniqueness | File duplicate, duplicate record IDs, replay? | `DUPLICATE_FILE_VERSION`, `DUPLICATE_RECORD` |
| Referential/Consistency | Foreign-key references, source-control totals? | `ORPHAN_REFERENCE`, `RECONCILIATION_DELTA` |
| Timeliness | File/record đến trước deadline, watermark? | `LATE_FILE`, `MISSING_PERIOD` |
| Publication | Tất cả evidence finalized và no mandatory failures? | `BLOCKED`, `INDETERMINATE` |

**Cùng một tệp có thể có nhiều findings**. Ví dụ file đến muộn và checksum lệch: lưu hai reason codes có nguồn/bằng chứng, không chỉ một chuỗi `"bad batch"`.

## 4. Kiểm tra danh tính và tính toàn vẹn của tệp

### 4.1. Tên và đường dẫn không đủ để nhận dạng phiên bản

Hai upload có thể cùng tên:

```text
s3://landing/orders-20261209.csv  version V1, digest abc...
s3://landing/orders-20261209.csv  version V2, digest def...
```

Nếu ingestion chỉ đọc `latest`, chạy lại sau khi đối tác overwrite sẽ ra kết quả **khác** dù dùng cùng logical file name. Cần lưu **immutable version ID**, checksum, source namespace và source manifest version. Một URL HTTP không hỗ trợ versioning cần **snapshot/copy có quyền và checksum** tại lúc nhận, không tin filename làm định danh lịch sử.

### 4.2. File size và checksum trả lời hai câu hỏi khác nhau

- **Size match:** Số byte bằng con số manifest khai báo; giúp phát hiện nhiều lỗi truncate/khác phiên bản, nhưng **không chứng minh byte giống nhau**.
- **SHA-256 match:** Byte nội dung khớp digest đã xác thực thuộc đúng expected manifest; giúp phát hiện thay đổi byte, dù **không chứng minh nội dung đúng nghiệp vụ**.
- **ETag:** Có thể là dấu hiệu nhận dạng object ở một hệ, nhưng **không nên mặc định ETag chính là MD5** (multipart/encryption/provider semantics có thể khác).
- **Footer/trailer count:** Giúp kiểm tra cấu trúc/số bản ghi theo hợp đồng; vẫn cần manifest và bằng chứng tệp đúng version.

Hash chỉ có ý nghĩa chứng cứ nếu expected digest đến từ **nguồn được xác thực**, được gắn **đúng manifest/version** và cách tính digest thống nhất: hash **bytes nén** khác hash **bytes đã giải nén**. Đừng lấy checksum SHA-256 của plaintext rồi so với digest của file `.gz`.

### 4.3. Tránh đọc tệp còn đang được ghi

Một file mới xuất hiện với kích thước tăng dần chưa nên đem đi publish. Các chiến lược:

1. **Upload vào staging rồi rename/commit** một cách nguyên tử khi storage hỗ trợ phù hợp; chỉ đưa object finalized vào manifest.
2. Dùng **completion marker/_SUCCESS** có contract rõ: marker được tạo sau khi mọi file và metadata đã durable.
3. Dùng **manifest finalized** do producer phát hành sau khi tính size, checksum, row counts.
4. Nếu chỉ có file share không bảo đảm atomicity, quan sát metadata ổn định qua khoảng thời gian được thiết kế; đây là **heuristic yếu**, không thay được dấu đóng tệp đáng tin.
5. Sau khi producer finalize, **verify lại** bytes/metadata và lưu immutable version.

**Một tệp ổn định kích thước không chứng minh upload đã hoàn tất.** Producer có thể tạm dừng rồi tiếp tục; phải có producer contract hoặc completion signal. Tương tự, file tồn tại nhưng size=0 chỉ hợp lệ nếu manifest và chính sách xác nhận đây là empty dataset.

### 4.4. Tệp rỗng và kỳ không có giao dịch

| Manifest/kỳ | Actual file | Kết luận có thể hỗ trợ |
| --- | --- | --- |
| Kỳ được xác nhận expected 0 logical rows | File 0 rows với schema hợp lệ | `PASS_EMPTY` nếu hợp đồng cho phép |
| Kỳ expected 2.000 rows | File 0 bytes | `SIZE/ROW_COUNT_MISMATCH` |
| Chưa có expected manifest | File 0 bytes | `INDETERMINATE`, không tự PASS |
| Kỳ không cần file theo lịch đã chốt | Không có file | `NOT_APPLICABLE` có bằng chứng |
| File chưa tới khi deadline đã qua | Không có file | `MISSING_EXPECTED_FILE` / timeliness |

**Không được `COALESCE(expected_count,0)`** rồi biến “chưa có kỳ vọng” thành “kỳ vọng bằng 0”.

## 5. Kiểm tra cấu trúc: CSV, JSONL, Parquet và định dạng nén

### 5.1. CSV — không dùng số dòng vật lý thay cho logical records

CSV có thể chứa dấu phẩy trong dấu nháy và xuống dòng trong field:

```csv
order_id,amount_minor,comment
O-001,10000,"Khách nói: ""giao sau""."
O-002,20000,"Giao hai đợt,
không tính là bản ghi mới."
```

Nội dung trên có **2 logical data records** sau header dù có thêm dòng vật lý trong quoted field. Với CSV cần kiểm:

- Encoding được thỏa thuận: UTF-8 strict, BOM tùy contract.
- Dấu phân cách (`,`/`;`/tab`), quote `"`, escape doubled quote, CR/LF và final newline.
- Header: tên cột, số cột, thứ tự (nếu positional), trùng tên, chữ hoa/thường, dấu cách.
- Mỗi logical record có đúng số field sau parse, kể cả empty trailing fields.
- Type parsing: ngày giờ, số nguyên, decimal, currency, boolean theo policy.
- Record count **không tính header**, thống nhất cách xử lý blank lines, comments, trailer.
- Schema version: đổi cột phải có hợp đồng/version thay vì tự bỏ qua.

**Không parse CSV bằng `line.split(",")`.** Điều đó sai khi dấu phẩy nằm trong quoted field hoặc có embedded newline. Cũng không dùng thư viện “lenient” tự bỏ dòng lỗi mà không lưu reason/source locator.

### 5.2. JSONL/NDJSON

Giả sử contract quy định **mỗi dòng vật lý là một JSON object độc lập**:

```json
{"order_id":"O-001","amount_minor":10000}
```

Đây là một dòng hợp lệ. Tuy nhiên:

- File JSONL không phải JSON array; mỗi dòng phải parse độc lập, không được ghép các object không có boundary.
- Một chuỗi JSON chứa newline thực bên trong string là **invalid JSONL** nếu không escape; ký tự newline trong nội dung phải có dạng escape `\n`.
- Kiểm cả missing keys, type mismatch, nullability, duplicate JSON keys theo parser policy, schema version.
- Với JSON parser permissive, dữ liệu có hai key `"amount"` có thể bị overwrite một giá trị; phải quyết định reject/record warning và bảo đảm evaluator thống nhất.
- Đối soát logical record count từ **parser đã xác nhận** thay vì chỉ `number_of_lines` khi blank/comment lines không được phép.

### 5.3. Parquet / Avro và định dạng có schema

Đối với Parquet:

- Kiểm dấu nhận dạng tệp và footer metadata, khả năng đọc row groups, compressed pages, declared schema.
- Kiểm logical/physical types, nullable/required, precision/scale, timestamp semantics, field IDs nếu có.
- So `row_count` trong metadata với số rows được đọc/kiểm và expected manifest theo contract; metadata tự nó có thể là nguồn chưa đáng tin.
- Một file Parquet **có footer hợp lệ** vẫn có thể chứa corrupt pages/encoding issue; cần chọn mức xác minh đầy đủ/kiểm page hoặc sampling có risk policy.

Đối với Avro/Schema Registry:

- Kiểm writer/reader schema compatibility, schema ID/version, nullable/default semantics.
- Không xem schema “backward compatible” là đảm bảo mọi quy tắc nghiệp vụ vẫn đúng.

Vì API/library cho Parquet, Avro và compressed formats phụ thuộc phiên bản và runtime, bài dùng **hợp đồng kiểm tra** thay vì giả tạo một parser JDK “thuần” cho định dạng vốn cần thư viện.

### 5.4. GZIP/ZIP và rủi ro decompression

- Xác nhận format thực qua signature/header và decoder phù hợp, không chỉ đuôi `.gz`.
- Kiểm checksum của **compressed object** trước khi decompression nếu manifest định nghĩa như vậy.
- Giới hạn kích thước giải nén, số entry, depth, thời gian, số field/record để phòng decompression bombs.
- Với ZIP, chặn path traversal (`../`), absolute entry paths, symlinks/hành vi extraction ngoài sandbox.
- Nếu chỉ đọc metadata mà không giải nén và parse, không được tự đánh `FILE_VERIFIED` ở mức “nội dung đầy đủ”.

**Không tự mở/chạy executable hoặc macro từ file nguồn lạ.** Chỉ xử lý theo loại file đã cho phép và sandbox/quyền tối thiểu.

## 6. Dấu hiệu lô nạp không đầy đủ

Một batch có thể thiếu theo nhiều chiều:

| Dấu hiệu | Cần so với nguồn kỳ vọng nào? | Phân loại |
| --- | --- | --- |
| Thiếu một expected file | Finalized file manifest | `MISSING_EXPECTED_FILE` |
| Có file nhưng chưa finalized | Producer completion marker / manifest | `UPLOAD_NOT_FINALIZED` |
| File đúng tên nhưng version/hash khác | Manifest version + digest | `WRONG_VERSION` / `CHECKSUM_MISMATCH` |
| File có 1.800 thay vì 2.000 rows | Expected logical row count | `RECORD_COUNT_MISMATCH` |
| Thiếu partition theo country/day | Expected partition calendar/source contract | `MISSING_PARTITION` |
| File lặp/retry được tính hai lần | Qualified file/record identity | `DUPLICATE_FILE_DELIVERY` |
| Có file ngoài danh mục | Expected manifest + source scope | `UNEXPECTED_FILE` |
| Trailer báo 2.000 nhưng parser có 1.900 | Trailer/line parser/schema | `TRAILER_COUNT_MISMATCH` |
| Số header fields đổi đột ngột | Schema registry/approved contract | `SCHEMA_MISMATCH` |
| CSV chỉ có header, expected records >0 | Expected count + schema | `EMPTY_DATA_FILE` |
| Latest watermark chậm hơn deadline | Expected event-time/watermark contract | `WATERMARK_LAG` |
| Một tenant không xuất hiện | Tenant/partition manifest | `TENANT_COVERAGE_GAP` |
| Processed output thiếu rows so với accepted input | Input/output ledger + quarantine counts | `PIPELINE_RECONCILIATION_GAP` |
| Hàng nguồn đến sau as-of | Valid as-of snapshot | `LATE_ARRIVAL` |

### 6.1. Không đếm tệp đã đến làm mẫu số

Một metric đúng cần hiển thị:

\[
\text{Verified File Coverage}
=\frac{\#\text{expected logical files có một version được xác minh hợp lệ}}
{\#\text{expected logical files trong manifest finalized}}.
\]

Nếu mẫu số không xác định hoặc manifest chưa chốt, kết quả là **`INDETERMINATE`**, không phải 100%. Nếu nguồn có thể phát hành 0 file hợp lệ vào ngày nghỉ, cần policy/calendar và evidence để quyết định `NOT_APPLICABLE`, không tự chia cho 0.

### 6.2. Input, rejected, published và lost rows phải đối soát

Một invariant thường hữu ích, khi các tập được định nghĩa **không chồng nhau** ở cùng grain:

\[
\text{Captured Logical Records}
=\text{Accepted Records}
+\text{Quarantined Records}
+\text{Pending/Evaluation-error Records}.
\]

Tương tự sau khi quyết định phát hành:

\[
\text{Accepted Records}
=\text{Published}
+\text{Held For Release}
+\text{Explicitly Excluded By Policy}.
\]

**Điều kiện:** Các trạng thái được đo tại **cùng snapshot/cutoff** và mỗi record version thuộc đúng một bucket tại thời điểm đó. Nếu hệ thống có nhiều retries, output versions hoặc một record nhiều findings, phải đối soát theo **distinct record identities**, không sum số attempts hoặc findings.

**Không dùng invariant này để che record không bao giờ được capture.** Cần một tầng đối soát **expected vs captured** dựa trên manifest/source ledger riêng.

## 7. State machine cho lô và cho tệp

**Không nên có một boolean `is_loaded` duy nhất.** Việc tải xong vào staging, kiểm hash thành công và phát hành bản dữ liệu cho downstream là **những sự kiện khác nhau**.

### 7.1. Trạng thái tệp đề xuất

| Trạng thái | Điều kiện để ghi nhận | Có được coi đã verified? |
| --- | --- | --- |
| `EXPECTED` | Có trong manifest kỳ vọng đã chốt | Chưa |
| `NOT_OBSERVED` | Chưa thấy object version tại cutoff | Chưa |
| `RECEIVING` | Đang upload hoặc chưa có completion signal | Chưa |
| `OBSERVED` | Có source locator/version và received_at | Chưa |
| `INTEGRITY_CHECKED` | Đã kiểm size/digest/identity | Chưa, nếu cấu trúc chưa kiểm |
| `STRUCTURE_CHECKED` | Decoder/parser/schema đã kiểm | Chưa, nếu record count chưa kiểm |
| `VERIFIED` | Mọi required file gate đạt, evidence đầy đủ | Có |
| `REJECTED` | Có lỗi xác minh và policy yêu cầu chặn | Không |
| `EVALUATION_ERROR` | Job kiểm thất bại, chưa kết luận data | Không |
| `REFERENCE_NOT_READY` | Chưa có contract/reference để kết luận | Không |
| `SUPERSEDED` | Version cũ đã được thay bằng version mới | Không dùng thay version mới nếu chưa verify |

**State cần đi kèm `outcome/reason codes`, không thay thế chúng.** Một tệp có `SIZE_MISMATCH` và `INVALID_UTF8`; state hiện hành là REJECTED, còn hai findings phải được lưu riêng.

### 7.2. Trạng thái batch đề xuất

```mermaid
flowchart TD
    A["BATCH_EXPECTED"] --> B["COLLECTING"]
    B --> C{"Manifest và completion signal ready?"}
    C -->|"Không"| N["NOT_READY / WAITING_SOURCE"]
    C -->|"Có"| D["VERIFYING_FILE_SET"]
    D --> E{"Missing/extra/conflicting files?"}
    E -->|"Có"| F["INCOMPLETE_OR_CONFLICTING"]
    E -->|"Không"| G["VERIFYING_CONTENT"]
    G --> H{"Any confirmed gate fail?"}
    H -->|"Có"| I["BLOCKED"]
    H -->|"Không"| J{"Any required gate unknown/error?"}
    J -->|"Có"| K["INDETERMINATE"]
    J -->|"Không"| L["READY_FOR_RELEASE_APPROVAL"]
    F --> M["Recover/backfill -> new version"]
    I --> M
    K --> M
    M --> D
    L --> O["PUBLISHED by separate controlled action"]
```

Một số hệ thống phải chặn ngay khi phát hiện **một lỗi bắt buộc**, đồng thời giữ toàn bộ tình trạng còn pending. Ví dụ `PARTNER file missing` và `WEB checksum failed` ⇒ batch **BLOCKED/INCOMPLETE**, có **hai lý do**. Khi PARTNER về sau, không tự sửa kết quả cũ; tạo run mới và gắn `supersedes_run_id` nếu cần.

### 7.3. Kết luận “tại cutoff” khác “hiện đã xong”

Giả sử batch `2026-12-09` có deadline `2026-12-10 07:00 +07`, nhưng PARTNER đến `07:35`:

- **Ảnh chụp tại deadline 07:00:** PARTNER chưa có, outcome `MISSING_EXPECTED_FILE/LATE`, SLA thất bại.
- **Ảnh chụp tại 07:40:** PARTNER đã có và qua verify, batch có thể đạt điều kiện **content-complete**, nhưng sự kiện **late arrival vẫn tồn tại** cho chỉ số timeliness.
- **Nếu chỉ nhìn bảng latest:** có thể thấy ba file VERIFIED và tưởng không có lỗi lịch sử. Phải lưu `observed_at, available_at, as_of` và state-event history.

Đối với dữ liệu tài chính, backfill thay đổi tổng tiền của một kỳ đã công bố có thể yêu cầu **adjustment/reconciliation và thông báo downstream**; không nên âm thầm thay bảng đích rồi gọi “đã đủ”.

## 8. Thiết kế batch manifest và các bằng chứng

Một manifest cấp batch tối thiểu có thể được mô tả:

```json
{
  "batch_id": "orders-20261209-v1",
  "manifest_version": "manifest-v3",
  "manifest_state": "FINALIZED",
  "source_owner": "sales-data-producer",
  "business_date": "2026-12-09",
  "source_timezone": "Asia/Ho_Chi_Minh",
  "expected_file_count": 3,
  "expected_logical_record_count": 10000,
  "record_count_kind": "CSV_LOGICAL_DATA_RECORDS",
  "deadline": "2026-12-10T00:00:00Z",
  "files": [
    {
      "file_id": "WEB",
      "source_system": "WEB",
      "object_version": "web-object-v1",
      "format": "CSV",
      "encoding": "UTF-8",
      "schema_version": "orders-csv-v2",
      "expected_records": 5000,
      "expected_size_bytes": null,
      "expected_sha256": null
    },
    {
      "file_id": "POS",
      "source_system": "POS",
      "object_version": "pos-object-v1",
      "format": "CSV",
      "encoding": "UTF-8",
      "schema_version": "orders-csv-v2",
      "expected_records": 3000,
      "expected_size_bytes": null,
      "expected_sha256": null
    },
    {
      "file_id": "PARTNER",
      "source_system": "PARTNER",
      "object_version": "partner-object-v1",
      "format": "CSV",
      "encoding": "UTF-8",
      "schema_version": "orders-csv-v2",
      "expected_records": 2000,
      "expected_size_bytes": null,
      "expected_sha256": null
    }
  ]
}
```

Trong JSON này, `expected_size_bytes=null` và `expected_sha256=null` có nghĩa **manifest ví dụ chưa có số để so integrity**. Chúng **không** có nghĩa actual size/hash bằng 0 và **không được đánh size/hash gate là PASS**. Trong production, nếu contract yêu cầu size/hash, manifest phải chứa giá trị thật được xác minh hoặc outcome `REFERENCE_NOT_READY` cho gate tương ứng.

**Deadline trong JSON:** `2026-12-10T00:00:00Z` tương đương `07:00:00+07:00` ở Việt Nam. Đừng sử dụng local timestamp thiếu timezone cho thời hạn timeliness, đặc biệt khi producer ở nhiều quốc gia.

### 8.1. Bằng chứng file-level

```json
{
  "evaluation_run_id": "batch-check-20261210-0700-v1",
  "batch_id": "orders-20261209-v1",
  "manifest_version": "manifest-v3",
  "expected_file_id": "PARTNER",
  "file_identity": null,
  "source_locator": null,
  "object_version": null,
  "verification": {
    "availability": "MISSING",
    "integrity": "NOT_EVALUATED",
    "structure": "NOT_EVALUATED",
    "record_count": "NOT_EVALUATED"
  },
  "reason_code": "MISSING_EXPECTED_FILE",
  "expected_records": 2000,
  "observed_records": null,
  "as_of": "2026-12-10T00:00:00Z",
  "owner": "partner-ingestion"
}
```

**`observed_records=null` khác 0**: chưa có file để đếm, không phải “tệp hợp lệ chứa 0 dòng”. Đối với metric record coverage tại cutoff, có thể tính **0 records received from PARTNER**, nhưng phải giữ nhãn `MISSING_FILE` và **không tính số 0 đó như một phép kiểm nội dung đã chạy**.

### 8.2. Bằng chứng batch-level

```json
{
  "batch_id": "orders-20261209-v1",
  "evaluation_run_id": "batch-check-20261210-0700-v1",
  "source_manifest_version": "manifest-v3",
  "expected_files": 3,
  "verified_files": 2,
  "missing_expected_files": 1,
  "expected_logical_records": 10000,
  "observed_verified_logical_records": 8000,
  "unverified_observed_records": 0,
  "unexpected_files": 0,
  "evaluation_unknown_files": 1,
  "file_coverage_pct": "66.6667",
  "record_coverage_pct": "80.0000",
  "decision": "INCOMPLETE_BATCH",
  "publication_allowed": false,
  "as_of": "2026-12-10T00:00:00Z",
  "evidence_refs": [
    "restricted:manifest-orders-20261209-v3",
    "restricted:file-verification-results-v1"
  ]
}
```

**Mẫu số từ manifest đã duyệt** mới khiến các tỷ lệ có ý nghĩa. Đừng dùng `SUM(actual_records)` làm expected total; khi file thiếu, tỷ lệ sẽ giả tạo thành 100%.

### 8.3. Quy tắc bảo mật cho manifest và evidence

Manifest có thể chứa đường dẫn nội bộ, tên đối tác, credential-adjacent metadata hoặc business IDs. Dùng:

- **Source refs hạn chế quyền**, không lưu access tokens/password trên file manifest.
- Object version ID/digest và path được phân quyền, chống thay đổi sau finalize.
- Bằng chứng ra dashboard chỉ gồm source ID, rule code, counts và refs ở mức cần biết.
- Audit ai xác nhận manifest và ai yêu cầu rerun/release.
- Retention theo dữ liệu gốc; tránh nhân bản PII trong cảnh báo/quarantine logs.

## 9. Công thức đối soát và điều kiện ra quyết định

### 9.1. Đủ số tệp không đơn thuần là `COUNT(*)`

Cho tập file kỳ vọng `E` và tập observed eligible versions `O` tại cutoff:

\[
\mathrm{MissingFiles} = E \setminus \operatorname{logicalKeys}(O),
\]

\[
\mathrm{UnexpectedFiles} = \operatorname{logicalKeys}(O) \setminus E.
\]

Nếu một logical file `WEB` có **hai object versions cùng được coi current**, hệ thống không được chọn ngẫu nhiên một version và nói đã đủ. Phải kiểm **`duplicate/conflicting versions`**, chính sách `supersedes` và completion evidence.

Một điều kiện batch đơn giản:

```text
manifest finalized and not revoked
AND expected sources/partitions resolved and trusted
AND exactly one eligible finalized file version per expected file
AND all required file gates PASS with full evidence
AND no unexpected/conflicting files (unless explicitly authorized)
AND per-file logical row counts and control totals reconcile
AND batch-level expected vs captured/accepted/rejected reconcile
AND policy/reference/watermark dependencies finalized
=> READY_FOR_RELEASE_APPROVAL
```

**`READY_FOR_RELEASE_APPROVAL` không phải `PUBLISHED`.** Phát hành có thể yêu cầu owner approval, kiểm soát quyền, transaction/outbox và downstream manifest riêng.

### 9.2. Ba mẫu số cần trình bày riêng

| Metric | Tử số | Mẫu số |
| --- | --- | --- |
| **Observed file coverage** | Số expected file identities có ít nhất một observed version | Số expected logical files trong finalized manifest |
| **Verified file coverage** | Số expected file identities có đúng một version qua required gates | Số expected logical files |
| **Verified record coverage** | Số logical records của verified expected files đã được capture | Số logical records expected theo manifest |

Với các file bị lỗi:

- `Observed file coverage` có thể 3/3.
- `Verified file coverage` chỉ 2/3.
- `Verified record coverage` có thể 8.000/10.000.

**Không lấy record coverage >100% làm “rất tốt”.** Nó báo mất định nghĩa grain, trùng dữ liệu, tệp thừa hoặc manifest sai; cần kiểm tra.

### 9.3. Điểm và gate là hai công cụ khác nhau

Một hệ thống có thể chấm `completeness_score=99,9/100` trên các bản ghi đã nạp, nhưng hard gate `ALL_EXPECTED_PARTITIONS_PRESENT` **FAIL** vì thiếu nguồn trọng yếu. Không có phép **trung bình bù trừ** nào cho phép bỏ qua file thiếu nếu contract yêu cầu toàn bộ source.

Ngược lại, một tệp đến muộn nhưng nội dung đúng có thể qua **integrity/structure**, vẫn bị **timeliness gate** chặn ở cutoff của SLA. Tách từng chiều giúp biết **cần sửa dữ liệu, khôi phục nguồn hay điều chỉnh lịch vận hành**.

### 9.4. Tình huống expected_count khác observed_count

Không tự xóa file/bản ghi cho đến khi count khớp. Điều tra theo thứ tự:

1. Xác nhận **cùng grain và count_kind**.
2. Xác nhận **manifest version/recorded_at** và nguồn phát hành count.
3. Xác nhận file **đúng object version và không còn upload**.
4. Xác nhận parser **không bỏ blank/invalid rows** mà không có rejected count.
5. Đối chiếu **accepted + quarantined + pending = captured**, trên distinct record identities.
6. Kiểm tra **duplicate/retry/late arrivals** có làm tăng/giảm count.
7. Nếu count manifest sai do producer, yêu cầu **manifest correction phiên bản mới**, không cập nhật ngầm expected_count cũ.

**Không được “sửa” record_count bằng cách loại những dòng khó parse khỏi mẫu số.** Điều đó làm metric chất lượng tăng giả và mất dấu vết.

## 10. Kiểm soát temporal completeness, watermark và batch trễ

### 10.1. Đồng hồ khác nhau trả lời khác nhau

```text
business_date   = kỳ nghiệp vụ của orders
event_at        = thời điểm đơn hàng phát sinh
producer_at     = khi producer tạo/gửi file
object_created_at = khi storage ghi nhận object version
received_at     = khi ingestion nhìn thấy file
available_at    = khi file có thể dùng cho đánh giá
evaluation_as_of = cutoff của phép kiểm
deadline_at     = SLA mà producer và downstream cam kết
finalized_at    = khi manifest/file set được đóng
published_at    = khi data product thực sự công bố
```

**Không dùng `object_created_at` làm `event_at` nghiệp vụ.** Một file chứa dữ liệu ngày 09/12 nhưng upload ngày 10/12; kiểm freshness theo event time và availability cần cả hai.

### 10.2. Watermark không chứng minh file đã đủ

Watermark có nhiều ngữ nghĩa tùy producer/stream processor:

- **Maximum observed event time** chỉ nói event lớn nhất đã nhìn thấy, không bảo đảm mọi event trước mốc đều đến.
- **Completeness watermark** do producer có thẩm quyền xác nhận mọi bản ghi trước mốc đã phát hành (theo contract) mạnh hơn nhưng vẫn cần đối soát partition/source.
- **Processing offset/checkpoint** nói consumer tiến đến offset nào, không tự chứng minh các messages đã được ghi durable vào đích.

Vì vậy, không kết luận `no_missing_records` chỉ vì `MAX(event_at)` đã qua deadline. Cần **expected manifest, offset ranges/producer commitments** và lineage.

### 10.3. Batch đến muộn và backfill

Ở cutoff 07:00 file PARTNER thiếu, đến lúc 07:35:

| Chỉ số/kết luận | 07:00 | 07:40 |
| --- | --- | --- |
| Tệp PARTNER quan sát | MISSING | OBSERVED |
| File set complete | NO | Có thể YES nếu đúng version |
| Content verified | Không | Chỉ YES sau kiểm hash/schema/count |
| Timeliness SLA | FAIL | Vẫn ghi FAIL lịch sử |
| Release eligibility | NOT_READY | Kiểm lại mọi batch gates |

Để tái hiện, mỗi evaluation phải lưu `source_manifest_id`, `file_versions`, `as_of`, `rule_version` và `evaluation_run_id`. Không dùng bảng chỉ có `latest_status` để trả lời một báo cáo “lúc 07:00”.

### 10.4. Khi nào được phép partial/provisional?

Có thể một dashboard vận hành cho phép xem 8.000 dòng WEB+POS khi PARTNER chưa đến. Tuy nhiên phải có:

- `coverage_scope = {WEB, POS}`, nguồn PARTNER missing được ghi rõ.
- Label `PROVISIONAL/INCOMPLETE` và hạn chế downstream.
- Mẫu số không tự thay từ expected 10.000 thành 8.000.
- Owner/policy cho phép và lịch thông báo correction/republish.
- Bản đầy đủ sau backfill phải tạo **snapshot/release version mới** nếu đã có consumers của bản tạm.

Với quyết toán hoặc dữ liệu rủi ro cao, partial release có thể **bị cấm**. Khả năng kỹ thuật đọc 8.000 dòng không đồng nghĩa quyền công bố số liệu cuối kỳ.

## 11. PostgreSQL: thiết kế bảng manifest, file version và lần kiểm

Các truy vấn dùng **PostgreSQL** trong môi trường thực hành. Đây là mô hình tham khảo có thể dùng làm nền cho bài lab, không phải DDL production hoàn chỉnh. Đặc biệt, bảng **đã finalized** phải được quản trị quyền **không sửa đè**; cần audit, immutable source references, transaction/outbox và quy tắc phê duyệt manifest ở hệ thống thật.

### 11.1. Bảng batch manifest và file kỳ vọng

```sql
CREATE TABLE dq_batch_manifests (
    batch_id              TEXT PRIMARY KEY,
    manifest_version      TEXT NOT NULL,
    manifest_state        TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    source_owner          TEXT NOT NULL,
    business_date         DATE NOT NULL,
    deadline_at           TIMESTAMPTZ NOT NULL,
    finalized_at          TIMESTAMPTZ,
    source_manifest_ref   TEXT NOT NULL,
    count_kind            TEXT NOT NULL,
    CHECK (
        manifest_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);

CREATE TABLE dq_expected_batch_files (
    batch_id             TEXT NOT NULL
        REFERENCES dq_batch_manifests(batch_id),
    file_key             TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    expected_version     TEXT NOT NULL,
    expected_schema      TEXT NOT NULL,
    expected_encoding    TEXT NOT NULL,
    expected_format      TEXT NOT NULL,
    expected_rows        BIGINT NOT NULL
        CHECK (expected_rows >= 0),
    expected_size_bytes  BIGINT
        CHECK (
            expected_size_bytes IS NULL
            OR expected_size_bytes >= 0
        ),
    expected_sha256      TEXT
        CHECK (
            expected_sha256 IS NULL
            OR expected_sha256 ~ '^[0-9a-fA-F]{64}$'
        ),
    required             BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (batch_id, file_key)
);
```

**Lưu ý:** `expected_size_bytes` và `expected_sha256` được cho phép NULL trong schema để mô phỏng contract chưa đầy đủ; nếu integrity gate bắt buộc, **NULL ⇒ chưa đủ điều kiện kiểm chứng**, không phải PASS. Trong production, nên có bảng policy cho biết checks nào required theo từng source/format và ràng buộc manifest đã chốt phải đáp ứng đủ required fields.

`count_kind` phải định nghĩa thống nhất: chẳng hạn `CSV_LOGICAL_DATA_RECORDS_EXCLUDING_HEADER`. Nếu PARTNER dùng Parquet và WEB dùng CSV, manifest cấp file nên chứa `count_kind` riêng; ví dụ dùng một kiểu trên toàn batch cho đơn giản. Một khái niệm `expected_rows` có thể là **số bản ghi logic**, không phải số line trong object.

### 11.2. Bản tệp thật và lần kiểm theo cutoff

```sql
CREATE TABLE dq_observed_file_versions (
    batch_id              TEXT NOT NULL
        REFERENCES dq_batch_manifests(batch_id),
    file_key              TEXT NOT NULL,
    object_version        TEXT NOT NULL,
    object_ref            TEXT NOT NULL,
    source_system         TEXT NOT NULL,
    object_state          TEXT NOT NULL
        CHECK (object_state IN (
            'RECEIVING', 'FINALIZED', 'REVOKED'
        )),
    received_at           TIMESTAMPTZ NOT NULL,
    available_at          TIMESTAMPTZ,
    PRIMARY KEY (batch_id, file_key, object_version)
);

CREATE TABLE dq_batch_check_runs (
    check_run_id          TEXT PRIMARY KEY,
    batch_id              TEXT NOT NULL
        REFERENCES dq_batch_manifests(batch_id),
    check_as_of           TIMESTAMPTZ NOT NULL,
    rules_version         TEXT NOT NULL,
    run_state             TEXT NOT NULL
        CHECK (run_state IN (
            'RUNNING', 'FINALIZED', 'FAILED', 'REVOKED'
        )),
    started_at            TIMESTAMPTZ NOT NULL,
    finalized_at          TIMESTAMPTZ,
    UNIQUE (check_run_id, batch_id),
    CHECK (
        run_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);

CREATE TABLE dq_file_inspections (
    check_run_id          TEXT NOT NULL,
    batch_id              TEXT NOT NULL,
    file_key              TEXT NOT NULL,
    object_version        TEXT NOT NULL,
    inspection_state      TEXT NOT NULL
        CHECK (inspection_state IN (
            'PASS', 'STRUCTURE_FAIL', 'DECODE_FAIL',
            'EVALUATION_ERROR', 'NOT_EVALUATED'
        )),
    actual_size_bytes     BIGINT
        CHECK (
            actual_size_bytes IS NULL
            OR actual_size_bytes >= 0
        ),
    actual_sha256         TEXT
        CHECK (
            actual_sha256 IS NULL
            OR actual_sha256 ~ '^[0-9a-fA-F]{64}$'
        ),
    actual_schema         TEXT,
    actual_encoding       TEXT,
    actual_format         TEXT,
    parsed_logical_rows   BIGINT
        CHECK (
            parsed_logical_rows IS NULL
            OR parsed_logical_rows >= 0
        ),
    evidence_ref          TEXT,
    inspected_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        check_run_id, batch_id, file_key, object_version
    ),
    FOREIGN KEY (check_run_id, batch_id)
        REFERENCES dq_batch_check_runs(check_run_id, batch_id),
    FOREIGN KEY (batch_id, file_key, object_version)
        REFERENCES dq_observed_file_versions(
            batch_id, file_key, object_version
        )
);
```

**Vì sao inspection gắn với run?** Cùng tệp có thể được chạy lại bởi parser/rules phiên bản khác. Bản raw object `V1` vẫn bất biến, nhưng inspection ở `run_1` và `run_2` có thể khác; cần giữ lịch sử và **không overwrite old outcome**. Một `EVALUATION_ERROR` chưa phải bằng chứng dữ liệu gốc sai.

**Giới hạn schema minh họa:** Chưa enforce `dq_observed_file_versions.source_system` trùng expected source; truy vấn sẽ kiểm nó. Cũng chưa bảo đảm hai bản của cùng logical file không cùng active ở cutoff; query sẽ gắn **CONFLICTING_VERSIONS**. Một metadata table với `object_state='FINALIZED'` không thay bằng chứng đã đóng upload đáng tin hoặc quyền giữ object version không bị overwrite.

### 11.3. Bảng findings và publication decisions

Nếu muốn giữ **nhiều lỗi của cùng file**, không chỉ một trạng thái:

```sql
CREATE TABLE dq_file_check_findings (
    check_run_id       TEXT NOT NULL
        REFERENCES dq_batch_check_runs(check_run_id),
    file_key           TEXT NOT NULL,
    rule_id            TEXT NOT NULL,
    finding_key        TEXT NOT NULL,
    outcome            TEXT NOT NULL
        CHECK (outcome IN (
            'FAIL', 'REVIEW', 'EVALUATION_ERROR'
        )),
    reason_code        TEXT NOT NULL,
    source_ref         TEXT,
    evidence_json      JSONB NOT NULL DEFAULT '{}'::jsonb,
    evidence_ref       TEXT,
    PRIMARY KEY (
        check_run_id, file_key, rule_id, finding_key
    )
);

CREATE TABLE dq_batch_release_decisions (
    decision_id        TEXT PRIMARY KEY,
    check_run_id       TEXT NOT NULL
        REFERENCES dq_batch_check_runs(check_run_id),
    decision           TEXT NOT NULL,
    reason_code        TEXT NOT NULL,
    evidence_ref       TEXT NOT NULL,
    decided_at         TIMESTAMPTZ NOT NULL,
    actor_ref          TEXT NOT NULL
);
```

Trạng thái file-level chỉ là **tóm tắt**. `dq_file_check_findings` giữ chi tiết checksum, schema, count, timeliness cùng lúc. Một file có thể có hai hoặc nhiều findings. Một quyết định phát hành phải có **quyền, approval và kết quả của toàn bộ batch gates**; bảng quyết định đơn giản chỉ thể hiện việc lưu decision/audit, không tự có chức năng publish.

## 12. PostgreSQL: tạo dữ liệu ví dụ với một file còn thiếu

Fixture này chứa metadata **mô phỏng**, không phải bằng chứng checksum của những tệp tồn tại ngoài đời. Digest `repeat('a',64)` và `repeat('b',64)` là chuỗi hex hợp lệ để kiểm logic **so sánh metadata**, **không phải SHA-256 được tính từ bytes thật**. Trong production phải hash bytes từ source immutable và kiểm với digest manifest đã xác thực.

```sql
INSERT INTO dq_batch_manifests (
    batch_id, manifest_version, manifest_state,
    source_owner, business_date, deadline_at,
    finalized_at, source_manifest_ref, count_kind
) VALUES (
    'orders-20261209-v1', 'manifest-v3', 'FINALIZED',
    'sales-producer',
    DATE '2026-12-09',
    TIMESTAMPTZ '2026-12-10 07:00:00+07',
    TIMESTAMPTZ '2026-12-10 06:40:00+07',
    'restricted:orders-manifest-v3',
    'CSV_LOGICAL_DATA_RECORDS_EXCLUDING_HEADER'
);

INSERT INTO dq_expected_batch_files (
    batch_id, file_key, source_system,
    expected_version, expected_schema,
    expected_encoding, expected_format,
    expected_rows, expected_size_bytes,
    expected_sha256, required
) VALUES
('orders-20261209-v1','WEB','WEB','web-object-v1',
 'orders-csv-v2','UTF-8','CSV',5000,1000000,
 repeat('a',64), TRUE),
('orders-20261209-v1','POS','POS','pos-object-v1',
 'orders-csv-v2','UTF-8','CSV',3000,600000,
 repeat('b',64), TRUE),
('orders-20261209-v1','PARTNER','PARTNER','partner-object-v1',
 'orders-csv-v2','UTF-8','CSV',2000,400000,
 repeat('c',64), TRUE);

INSERT INTO dq_batch_check_runs (
    check_run_id, batch_id, check_as_of,
    rules_version, run_state,
    started_at, finalized_at
) VALUES (
    'batch-check-v1',
    'orders-20261209-v1',
    TIMESTAMPTZ '2026-12-10 07:00:00+07',
    'batch-controls-v2',
    'FINALIZED',
    TIMESTAMPTZ '2026-12-10 07:00:00+07',
    TIMESTAMPTZ '2026-12-10 07:02:00+07'
);

INSERT INTO dq_observed_file_versions (
    batch_id, file_key, object_version,
    object_ref, source_system, object_state,
    received_at, available_at
) VALUES
('orders-20261209-v1','WEB','web-object-v1',
 'restricted:raw/web-v1','WEB','FINALIZED',
 TIMESTAMPTZ '2026-12-10 06:05:00+07',
 TIMESTAMPTZ '2026-12-10 06:06:00+07'),
('orders-20261209-v1','POS','pos-object-v1',
 'restricted:raw/pos-v1','POS','FINALIZED',
 TIMESTAMPTZ '2026-12-10 06:20:00+07',
 TIMESTAMPTZ '2026-12-10 06:21:00+07');

INSERT INTO dq_file_inspections (
    check_run_id, batch_id, file_key, object_version,
    inspection_state, actual_size_bytes, actual_sha256,
    actual_schema, actual_encoding, actual_format,
    parsed_logical_rows, evidence_ref, inspected_at
) VALUES
('batch-check-v1','orders-20261209-v1',
 'WEB','web-object-v1','PASS',
 1000000,repeat('a',64),'orders-csv-v2','UTF-8','CSV',
 5000,'restricted:evidence-web-v1',
 TIMESTAMPTZ '2026-12-10 07:01:00+07'),
('batch-check-v1','orders-20261209-v1',
 'POS','pos-object-v1','PASS',
 600000,repeat('b',64),'orders-csv-v2','UTF-8','CSV',
 3000,'restricted:evidence-pos-v1',
 TIMESTAMPTZ '2026-12-10 07:01:10+07');
```

**Không insert PARTNER** vào `dq_observed_file_versions` hoặc `dq_file_inspections` ở run `batch-check-v1`: đó là chủ đích để phép **expected LEFT JOIN actual** thấy thiếu nguồn. Nếu thêm một row giả PARTNER có `parsed_logical_rows=0`, hệ thống có thể nhầm “file rỗng” với “file chưa đến”.

**Kết quả sơ bộ:** Manifest có 3 file expected; 2 observed files đủ metadata verified và 1 file missing ở cutoff. Mặc dù trạng thái `run_state='FINALIZED'` nghĩa **kết quả kiểm tra đã đóng**, **không phải batch được phép publish**.

## 13. PostgreSQL: truy vấn kiểm file thiếu, trùng version và sai cấu trúc

Để tránh lặp một `LEFT JOIN` phức tạp trong mọi truy vấn, ta có thể tạo **view chẩn đoán theo từng check run**. Nó kiểm **một logical file expected** chứ không đếm từng bản upload như một file expected mới.

```sql
CREATE VIEW dq_batch_expected_file_audit AS
WITH candidate_versions AS (
    SELECT
        r.check_run_id, r.batch_id, e.file_key,
        COUNT(o.object_version) AS version_n,
        MAX(o.object_version) AS only_version
    FROM dq_batch_check_runs AS r
    JOIN dq_expected_batch_files AS e
      ON e.batch_id = r.batch_id
     AND e.required
    LEFT JOIN dq_observed_file_versions AS o
      ON o.batch_id = e.batch_id
     AND o.file_key = e.file_key
     AND o.received_at <= r.check_as_of
     AND o.available_at <= r.check_as_of
     AND o.object_state <> 'REVOKED'
    GROUP BY r.check_run_id, r.batch_id, e.file_key
),
details AS (
    SELECT
        r.check_run_id, r.batch_id, r.check_as_of,
        r.run_state, m.manifest_state,
        e.file_key, e.source_system,
        e.expected_rows,
        e.expected_version, e.expected_schema,
        e.expected_encoding, e.expected_format,
        e.expected_size_bytes, e.expected_sha256,
        v.version_n,
        o.object_version AS observed_version,
        o.source_system AS observed_source_system,
        o.object_state,
        i.inspection_state,
        i.actual_size_bytes,
        i.actual_sha256,
        i.actual_schema,
        i.actual_encoding,
        i.actual_format,
        i.parsed_logical_rows,
        i.evidence_ref
    FROM dq_batch_check_runs AS r
    JOIN dq_batch_manifests AS m
      ON m.batch_id = r.batch_id
    JOIN dq_expected_batch_files AS e
      ON e.batch_id = r.batch_id
     AND e.required
    JOIN candidate_versions AS v
      ON v.check_run_id = r.check_run_id
     AND v.batch_id = e.batch_id
     AND v.file_key = e.file_key
    LEFT JOIN dq_observed_file_versions AS o
      ON o.batch_id = e.batch_id
     AND o.file_key = e.file_key
     AND o.object_version = v.only_version
     AND v.version_n = 1
    LEFT JOIN dq_file_inspections AS i
      ON i.check_run_id = r.check_run_id
     AND i.batch_id = e.batch_id
     AND i.file_key = e.file_key
     AND i.object_version = o.object_version
)
SELECT
    d.*,
    CASE
        WHEN manifest_state <> 'FINALIZED'
            THEN 'MANIFEST_NOT_READY'
        WHEN run_state <> 'FINALIZED'
            THEN 'EVALUATION_NOT_FINALIZED'
        WHEN version_n = 0
            THEN 'MISSING_EXPECTED_FILE'
        WHEN version_n > 1
            THEN 'CONFLICTING_FILE_VERSIONS'
        WHEN object_state <> 'FINALIZED'
            THEN 'UPLOAD_NOT_FINALIZED'
        WHEN observed_version <> expected_version
          OR observed_source_system <> source_system
            THEN 'WRONG_FILE_IDENTITY'
        WHEN expected_size_bytes IS NULL
          OR expected_sha256 IS NULL
            THEN 'INCOMPLETE_INTEGRITY_MANIFEST'
        WHEN inspection_state IS NULL
          OR inspection_state IN (
              'EVALUATION_ERROR', 'NOT_EVALUATED'
          ) THEN 'FILE_EVALUATION_NOT_READY'
        WHEN inspection_state <> 'PASS'
            THEN 'STRUCTURE_OR_DECODE_FAILURE'
        WHEN actual_size_bytes IS NULL
          OR actual_sha256 IS NULL
          OR parsed_logical_rows IS NULL
          OR actual_schema IS NULL
          OR actual_encoding IS NULL
          OR actual_format IS NULL
          OR NULLIF(BTRIM(evidence_ref),'') IS NULL
            THEN 'MISSING_INSPECTION_EVIDENCE'
        WHEN actual_size_bytes <> expected_size_bytes
            THEN 'FILE_SIZE_MISMATCH'
        WHEN LOWER(actual_sha256) <> LOWER(expected_sha256)
            THEN 'CHECKSUM_MISMATCH'
        WHEN actual_schema <> expected_schema
          OR actual_encoding <> expected_encoding
          OR actual_format <> expected_format
            THEN 'FILE_STRUCTURE_MISMATCH'
        WHEN parsed_logical_rows <> expected_rows
            THEN 'RECORD_COUNT_MISMATCH'
        ELSE 'VERIFIED'
    END AS file_audit_outcome
FROM details AS d;
```

**Đọc đúng logic:**

1. Bắt đầu từ **tất cả expected files bắt buộc**, nên thiếu actual sẽ vẫn có hàng và `version_n=0`.
2. Khi cùng logical file có **hai non-revoked versions đủ điều kiện tại cutoff**, `version_n>1` ⇒ `CONFLICTING_FILE_VERSIONS`. Không lấy `MAX(version)` làm “bản mới nhất hợp lệ”.
3. File chưa finalize (`object_state='RECEIVING'`) **không** được tính VERIFIED dù có bytes và parse result.
4. Không có `expected_sha256/size` bắt buộc hoặc inspection evidence ⇒ **chưa đủ chứng cứ**, không phải PASS.
5. `FILE_SIZE_MISMATCH`, `CHECKSUM_MISMATCH`, `RECORD_COUNT_MISMATCH` là **dấu hiệu cụ thể**, không tự kết luận producer cố ý làm sai.
6. View chỉ phát hiện **lỗi đầu tiên theo thứ tự ưu tiên** cho mỗi expected file. Để giữ **mọi findings đồng thời**, sử dụng bảng `dq_file_check_findings` hoặc các check riêng rồi tổng hợp; một tệp sai hash và schema cần có **cả hai evidence** nếu cả hai đã được kiểm.

**Giới hạn thực tế:** Một object mới `received_at≤cutoff` nhưng `available_at=NULL` sẽ không vào candidate set và xuất hiện như `MISSING_EXPECTED_FILE` trong view. Khi cần phân biệt **“object đã xuất hiện nhưng chưa sẵn sàng”**, hãy kiểm riêng observed arrivals (kể cả `available_at NULL`) và hiển thị `UPLOAD_NOT_FINALIZED`. Trong reporting, đây là hai trạng thái quan sát quan trọng; view này ưu tiên đánh giá **đủ file dùng được tại cutoff**, không thay thế arrival monitoring.

### 13.1. Chạy view trên fixture

```sql
SELECT
    check_run_id, batch_id, file_key, source_system,
    expected_rows, parsed_logical_rows,
    version_n, file_audit_outcome
FROM dq_batch_expected_file_audit
WHERE check_run_id = 'batch-check-v1'
ORDER BY file_key;
```

**Kỳ vọng:**

| File | Expected | Verified observed rows | `file_audit_outcome` |
| --- | ---: | ---: | --- |
| PARTNER | 2.000 | `NULL` | `MISSING_EXPECTED_FILE` |
| POS | 3.000 | 3.000 | `VERIFIED` |
| WEB | 5.000 | 5.000 | `VERIFIED` |

Không có file nào được coi là `0` dòng PARTNER **đã kiểm**. Khi hiển thị tỷ lệ coverage, **0 đóng góp từ PARTNER** chỉ là con số cho phạm vi đã nhận, còn `NULL` ở số liệu inspection được giữ để minh bạch.

### 13.2. File thừa không có trong manifest

Một query xuất phát từ **observed file versions** để phát hiện file keys không expected:

```sql
SELECT
    o.batch_id, o.file_key,
    o.object_version, o.object_ref,
    o.source_system, o.received_at, o.object_state
FROM dq_batch_check_runs AS r
JOIN dq_observed_file_versions AS o
  ON o.batch_id = r.batch_id
LEFT JOIN dq_expected_batch_files AS e
  ON e.batch_id = o.batch_id
 AND e.file_key = o.file_key
WHERE r.check_run_id = 'batch-check-v1'
  AND o.received_at <= r.check_as_of
  AND e.file_key IS NULL
ORDER BY o.file_key, o.object_version;
```

**Kỳ vọng fixture:** 0 hàng. Nếu có `file_key='UNKNOWN'`, cần xác minh producer gửi tệp thừa, tên mapping sai, upload của kỳ khác hoặc manifest thiếu. Không tự ingest vào output chính rồi sửa expected set theo observed.

### 13.3. File có mặt nhưng chưa hoàn tất upload

```sql
SELECT
    o.file_key,
    o.object_version,
    o.object_state,
    o.received_at,
    o.available_at
FROM dq_batch_check_runs AS r
JOIN dq_observed_file_versions AS o
  ON o.batch_id = r.batch_id
WHERE r.check_run_id = 'batch-check-v1'
  AND o.received_at <= r.check_as_of
  AND (
      o.available_at IS NULL
      OR o.available_at > r.check_as_of
      OR o.object_state = 'RECEIVING'
  );
```

**Điểm mạnh của query bổ trợ:** Tách được “producer chưa gửi file” khỏi “đã thấy file nhưng file chưa usable”. Cả hai có thể làm batch incomplete, nhưng **owner/runbook và điều kiện retry khác nhau**.

## 14. PostgreSQL: tổng hợp coverage và quyết định theo batch

Từ view đã tạo, ta tính số file expected, số verified, số thiếu, số lỗi và tỷ lệ record coverage. Nhờ view có một hàng cho mỗi file expected, số lượng không bị phóng đại bởi một file có nhiều attempts/versions.

```sql
WITH per_file AS (
    SELECT *
    FROM dq_batch_expected_file_audit
    WHERE check_run_id = 'batch-check-v1'
),
summary AS (
    SELECT
        check_run_id,
        batch_id,
        COUNT(*) AS expected_file_n,
        COUNT(*) FILTER (
            WHERE file_audit_outcome = 'VERIFIED'
        ) AS verified_file_n,
        COUNT(*) FILTER (
            WHERE file_audit_outcome = 'MISSING_EXPECTED_FILE'
        ) AS missing_file_n,
        COUNT(*) FILTER (
            WHERE file_audit_outcome <> 'VERIFIED'
              AND file_audit_outcome <> 'MISSING_EXPECTED_FILE'
        ) AS other_unready_or_failed_n,
        SUM(expected_rows) AS expected_logical_rows,
        SUM(
            CASE
                WHEN file_audit_outcome = 'VERIFIED'
                THEN parsed_logical_rows
                ELSE 0
            END
        ) AS verified_logical_rows
    FROM per_file
    GROUP BY check_run_id, batch_id
)
SELECT
    expected_file_n, verified_file_n,
    missing_file_n, other_unready_or_failed_n,
    expected_logical_rows, verified_logical_rows,
    ROUND(
        100.0 * verified_file_n
            / NULLIF(expected_file_n, 0), 2
    ) AS verified_file_coverage_pct,
    ROUND(
        100.0 * verified_logical_rows
            / NULLIF(expected_logical_rows, 0), 2
    ) AS verified_record_coverage_pct,
    CASE
        WHEN expected_file_n = 0
            THEN 'NO_EXPECTED_FILES_REVIEW_POLICY'
        WHEN verified_file_n <> expected_file_n
            THEN 'INCOMPLETE_OR_INVALID_FILE_SET'
        WHEN verified_logical_rows <> expected_logical_rows
            THEN 'RECORD_SET_NOT_RECONCILED'
        ELSE 'FILE_SET_VERIFIED_PENDING_OTHER_BATCH_GATES'
    END AS file_set_status
FROM summary;
```

**Kỳ vọng fixture:** `expected_file_n=3`, `verified_file_n=2`, `missing_file_n=1`, `expected_logical_rows=10000`, `verified_logical_rows=8000`, file coverage **66,67%**, record coverage **80,00%**, status `INCOMPLETE_OR_INVALID_FILE_SET`.

**Hạn chế quan trọng của truy vấn tổng hợp:** Khi **tất cả files VERIFIED**, status chỉ là `FILE_SET_VERIFIED_PENDING_OTHER_BATCH_GATES`. Trước khi `ELIGIBLE_TO_PUBLISH`, cần kiểm **unexpected files, manifest cross-check với hợp đồng nguồn độc lập, input/output reconciliation, duplicate logical records, critical record-level DQ rules, timeliness/SLA và quyền/phê duyệt**. Không dùng câu `ELSE 'PASS'` ở cuối rồi coi batch toàn diện đã đạt.

### 14.1. Nếu expected total = 0

Khi manifest hợp lệ xác nhận kỳ nghỉ không có logical records, tổng expected rows có thể bằng 0 và hoàn toàn hợp lệ. Phải có policy:

- **`NO_EXPECTED_FILES`:** Có thể N/A khi lịch và nguồn chuẩn xác nhận, hoặc lỗi nếu bắt buộc phải có control file.
- **`EXPECTED_FILES_WITH_ZERO_ROWS`:** Có thể vẫn yêu cầu file header/trailer hợp lệ dù record count=0.
- **`expected_rows NULL`:** Không phải 0, cần bổ sung manifest/nguồn trước khi kết luận.

Query dùng `NULLIF(expected_logical_rows,0)` để không chia 0; phần hiển thị record coverage `NULL` cần trạng thái riêng, không ép 100%.

### 14.2. Đối soát accepted, rejected, pending

Giả sử file WEB đã parse 5.000 logical records và tầng DQ ghi:

```text
accepted = 4.970
quarantined = 25
pending_evaluation = 5
expected_parsed = 5.000
```

Phép đối soát:

\[
4.970+25+5=5.000.
\]

Nếu result `accepted=4970`, `quarantined=25` và không có record pending được lưu, còn 5 record “rơi” khỏi pipeline. Chúng không được coi PASS; cần incident `OUTPUT_RECONCILIATION_GAP` và kiểm checkpoint/transaction.

```sql
WITH accounting (
    file_key, parsed_n, accepted_n, quarantined_n,
    pending_n
) AS (
    VALUES
        ('WEB',5000::bigint,4970::bigint,25::bigint,5::bigint),
        ('POS',3000::bigint,2980::bigint,20::bigint,0::bigint)
)
SELECT
    file_key, parsed_n,
    accepted_n, quarantined_n, pending_n,
    accepted_n + quarantined_n + pending_n
        AS accounted_n,
    parsed_n -
      (accepted_n + quarantined_n + pending_n)
        AS unaccounted_n,
    CASE
        WHEN parsed_n = accepted_n
              + quarantined_n + pending_n
        THEN 'RECONCILED'
        ELSE 'OUTPUT_RECONCILIATION_GAP'
    END AS reconciliation_state
FROM accounting
ORDER BY file_key;
```

**Điều kiện khi dùng thực tế:** Các buckets phải **rời nhau trên cùng tập record-version IDs**, không phải đếm các retries hoặc nhiều error findings của một record. Nếu source có 10.000 dòng raw nhưng 500 dòng không parse được, cần một mô hình **captured source record → parsed/rejected/unknown** trước khi đối soát output trên parsed records.

## 15. Java 17+: kiểm file có SHA-256, UTF-8 nghiêm ngặt và CSV logical rows

Ví dụ sau có thể biên dịch bằng **Java 17+ chỉ với JDK**. Nó minh họa một file gate cho **hợp đồng CSV UTF-8** cụ thể:

1. Tệp phải nằm ở vị trí staging đã được cấp quyền, **không là symbolic link trực tiếp** và được producer xác nhận hoàn tất bằng cơ chế riêng.
2. `expectedSize` và `expectedSha256` phải đến từ **manifest đã chốt và xác thực**, **không được tính từ actual file rồi tự đặt thành expected**.
3. Kiểm đúng số byte và SHA-256; chỉ sau đó mới đọc UTF-8 bằng decoder `REPORT` để phát hiện bytes không hợp lệ.
4. Parser CSV hỗ trợ **comma delimiter**, `"quoted fields"`, `""` escape quote, CR/LF, **newline trong quoted field**, trailing empty columns và có thể có BOM UTF-8 ở đầu. Một dòng header phải khớp đúng danh sách cột (theo thứ tự).
5. Nếu parse thành công, so **số logical records không tính header** với manifest.
6. Trả **trạng thái có cấu trúc**, không tự upload/publish, không xóa nguồn và không coi một file qua gate là batch hoàn tất.

**Giới hạn hợp đồng:** Đây là parser bài tập có intentional restrictions: không hỗ trợ schema evolution, comment/trailer lines, nhiều dialect CSV, escape bằng backslash, kiểm dữ liệu type-level, CSV streaming ở kích thước rất lớn hoặc parser oracle chuẩn. Production nên dùng thư viện CSV được duyệt, cấu hình dialect chính xác, giới hạn tài nguyên, fuzz tests, đồng thời vẫn ghi **source locator và rule versions**. Mục đích code là làm rõ logic **byte integrity + logical record count**.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class CsvBatchFileVerifier {
    private static final long MAX_FILE_BYTES =
        256L * 1024L * 1024L;
    private static final int MAX_CELL_CHARS = 100_000;
    private static final long MAX_LOGICAL_ROWS = 2_000_000L;

    enum Verdict {
        VERIFIED,
        MISSING_EXPECTED_FILE,
        NOT_A_REGULAR_FILE,
        FILE_TOO_LARGE_FOR_THIS_EXAMPLE,
        FILE_SIZE_MISMATCH,
        CHECKSUM_MISMATCH,
        INVALID_UTF8,
        CSV_STRUCTURE_FAILURE,
        RECORD_COUNT_MISMATCH,
        EVALUATION_ERROR
    }

    enum CsvState {
        START_FIELD, UNQUOTED, QUOTED, AFTER_QUOTE
    }

    record ExpectedFile(
        String fileKey,
        long expectedSizeBytes,
        String expectedSha256Hex,
        List<String> expectedHeader,
        long expectedDataRecords
    ) {
        ExpectedFile {
            Objects.requireNonNull(fileKey);
            Objects.requireNonNull(expectedSha256Hex);
            Objects.requireNonNull(expectedHeader);
            expectedHeader = List.copyOf(expectedHeader);
            if (fileKey.isBlank()
                    || expectedSizeBytes < 0
                    || expectedDataRecords < 0
                    || expectedHeader.isEmpty()
                    || !expectedSha256Hex.matches(
                        "[0-9a-fA-F]{64}"
                    )) {
                throw new IllegalArgumentException(
                    "Manifest file expectation is invalid"
                );
            }
        }
    }

    record FileCheck(
        String fileKey,
        Verdict verdict,
        String reasonCode,
        Long actualBytes,
        Long parsedDataRecords
    ) {}

    static final class CsvStructureException
        extends Exception {
        CsvStructureException(String reasonCode) {
            super(reasonCode); // Chỉ gọi với mã kiểm soát.
        }
    }

    static String sha256Hex(Path file) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossibleInJava17) {
            throw new IllegalStateException(
                "SHA-256 unavailable", impossibleInJava17
            );
        }
        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) {
                if (read > 0) digest.update(buffer, 0, read);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    static void appendLimited(
        StringBuilder cell, int character
    ) throws CsvStructureException {
        if (cell.length() >= MAX_CELL_CHARS) {
            throw new CsvStructureException(
                "CSV_FIELD_EXCEEDS_LIMIT"
            );
        }
        cell.append((char) character);
    }

    static final class CsvAccumulator {
        private final List<String> expectedHeader;
        private boolean headerSeen;
        private long dataRecords;

        CsvAccumulator(List<String> expectedHeader) {
            this.expectedHeader = expectedHeader;
        }

        void completeRecord(List<String> columns)
            throws CsvStructureException {
            if (!headerSeen) {
                if (!expectedHeader.equals(columns)) {
                    throw new CsvStructureException(
                        "CSV_HEADER_MISMATCH"
                    );
                }
                headerSeen = true;
                return;
            }
            if (columns.size() != expectedHeader.size()) {
                throw new CsvStructureException(
                    "CSV_COLUMN_COUNT_MISMATCH"
                );
            }
            dataRecords++;
            if (dataRecords > MAX_LOGICAL_ROWS) {
                throw new CsvStructureException(
                    "CSV_RECORD_COUNT_EXCEEDS_LIMIT"
                );
            }
        }

        long result() throws CsvStructureException {
            if (!headerSeen) {
                throw new CsvStructureException(
                    "CSV_HEADER_MISSING"
                );
            }
            return dataRecords;
        }
    }

    static long countCsvLogicalDataRecords(
        Path file,
        List<String> expectedHeader
    ) throws IOException, CsvStructureException {
        var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

        try (PushbackReader input = new PushbackReader(
            new BufferedReader(
                new InputStreamReader(
                    Files.newInputStream(file), decoder
                )
            ), 1
        )) {
            // UTF-8 BOM nếu có chỉ được bỏ ở vị trí đầu.
            int first = input.read();
            if (first != -1 && first != '\uFEFF') {
                input.unread(first);
            }

            CsvAccumulator accumulator =
                new CsvAccumulator(expectedHeader);
            List<String> columns = new ArrayList<>();
            StringBuilder cell = new StringBuilder();
            CsvState state = CsvState.START_FIELD;
            boolean recordHasCharacters = false;
            int ch;

            while ((ch = input.read()) != -1) {
                if (state == CsvState.QUOTED) {
                    if (ch == '"') {
                        int next = input.read();
                        if (next == '"') {
                            appendLimited(cell, '"');
                        } else {
                            state = CsvState.AFTER_QUOTE;
                            if (next != -1) input.unread(next);
                        }
                    } else {
                        // CR/LF trong quoted field thuộc về cell.
                        appendLimited(cell, ch);
                    }
                    continue;
                }

                if (ch == ',') {
                    columns.add(cell.toString());
                    cell.setLength(0);
                    state = CsvState.START_FIELD;
                    recordHasCharacters = true;
                    continue;
                }

                if (ch == '\r' || ch == '\n') {
                    if (ch == '\r') {
                        int next = input.read();
                        if (next != '\n' && next != -1) {
                            input.unread(next);
                        }
                    }
                    if (!recordHasCharacters
                            && columns.isEmpty()
                            && cell.isEmpty()) {
                        throw new CsvStructureException(
                            "CSV_BLANK_RECORD"
                        );
                    }
                    columns.add(cell.toString());
                    accumulator.completeRecord(columns);
                    columns.clear();
                    cell.setLength(0);
                    state = CsvState.START_FIELD;
                    recordHasCharacters = false;
                    continue;
                }

                recordHasCharacters = true;
                switch (state) {
                    case START_FIELD -> {
                        if (ch == '"') {
                            state = CsvState.QUOTED;
                        } else {
                            appendLimited(cell, ch);
                            state = CsvState.UNQUOTED;
                        }
                    }
                    case UNQUOTED -> {
                        if (ch == '"') {
                            throw new CsvStructureException(
                                "CSV_QUOTE_IN_UNQUOTED_FIELD"
                            );
                        }
                        appendLimited(cell, ch);
                    }
                    case AFTER_QUOTE ->
                        throw new CsvStructureException(
                            "CSV_TRAILING_CHAR_AFTER_QUOTE"
                        );
                    default ->
                        throw new IllegalStateException(
                            "Unexpected CSV parser state"
                        );
                }
            }

            if (state == CsvState.QUOTED) {
                throw new CsvStructureException(
                    "CSV_UNTERMINATED_QUOTE"
                );
            }
            if (recordHasCharacters || !columns.isEmpty()
                    || !cell.isEmpty()) {
                columns.add(cell.toString());
                accumulator.completeRecord(columns);
            }
            return accumulator.result();
        }
    }

    private static FileCheck outcome(
        ExpectedFile expected, Verdict verdict,
        String reason, Long size, Long rows
    ) {
        return new FileCheck(
            expected.fileKey(), verdict, reason, size, rows
        );
    }

    static FileCheck verify(
        ExpectedFile expected, Path materializedFile
    ) {
        Objects.requireNonNull(expected);

        if (materializedFile == null
                || !Files.exists(
                    materializedFile,
                    LinkOption.NOFOLLOW_LINKS
                )) {
            return outcome(
                expected, Verdict.MISSING_EXPECTED_FILE,
                "MISSING_EXPECTED_FILE", null, null
            );
        }
        if (!Files.isRegularFile(
                materializedFile,
                LinkOption.NOFOLLOW_LINKS
            )) {
            return outcome(
                expected, Verdict.NOT_A_REGULAR_FILE,
                "NOT_A_REGULAR_FILE", null, null
            );
        }
        Long actualSize = null;
        try {
            actualSize = Files.size(materializedFile);
            if (actualSize > MAX_FILE_BYTES) {
                return outcome(
                    expected,
                    Verdict.FILE_TOO_LARGE_FOR_THIS_EXAMPLE,
                    "EXAMPLE_SIZE_LIMIT_REACHED",
                    actualSize, null
                );
            }
            if (actualSize != expected.expectedSizeBytes()) {
                return outcome(
                    expected, Verdict.FILE_SIZE_MISMATCH,
                    "FILE_SIZE_MISMATCH", actualSize, null
                );
            }

            String actualHash = sha256Hex(materializedFile);
            if (!actualHash.equalsIgnoreCase(
                    expected.expectedSha256Hex()
                )) {
                return outcome(
                    expected, Verdict.CHECKSUM_MISMATCH,
                    "CHECKSUM_MISMATCH", actualSize, null
                );
            }

            long parsed = countCsvLogicalDataRecords(
                materializedFile, expected.expectedHeader()
            );
            // Kiểm tra tối thiểu mutation trong lúc scan.
            if (Files.size(materializedFile) != actualSize) {
                return outcome(
                    expected, Verdict.EVALUATION_ERROR,
                    "FILE_CHANGED_DURING_SCAN", actualSize,
                    parsed
                );
            }
            if (parsed != expected.expectedDataRecords()) {
                return outcome(
                    expected, Verdict.RECORD_COUNT_MISMATCH,
                    "RECORD_COUNT_MISMATCH", actualSize,
                    parsed
                );
            }
            return outcome(
                expected, Verdict.VERIFIED,
                "ALL_REQUIRED_FILE_CHECKS_PASSED",
                actualSize, parsed
            );
        } catch (MalformedInputException invalidEncoding) {
            return outcome(
                expected, Verdict.INVALID_UTF8,
                "INVALID_UTF8", actualSize, null
            );
        } catch (CsvStructureException invalidStructure) {
            return outcome(
                expected, Verdict.CSV_STRUCTURE_FAILURE,
                invalidStructure.getMessage(),
                actualSize, null
            );
        } catch (IOException ioFailure) {
            // Không đưa raw path, stack trace hoặc PII ra log.
            return outcome(
                expected, Verdict.EVALUATION_ERROR,
                "FILE_IO_OR_DECODE_EVALUATION_ERROR",
                actualSize, null
            );
        }
    }

    public static void main(String[] args) {
        // Usage: java CsvBatchFileVerifier <staged-file>
        //        <expected-size> <expected-sha256>
        //        <expected-logical-records>
        if (args.length != 4) {
            System.out.println(
                "Usage: <file> <expectedBytes> "
                + "<expectedSHA256> <expectedRecords>"
            );
            return;
        }
        ExpectedFile manifestFile = new ExpectedFile(
            "ORDERS_WEB",
            Long.parseLong(args[1]),
            args[2],
            List.of(
                "order_id", "amount_minor", "comment"
            ),
            Long.parseLong(args[3])
        );
        FileCheck result = verify(
            manifestFile, Path.of(args[0])
        );
        System.out.printf(
            Locale.ROOT,
            "File=%s outcome=%s reason=%s bytes=%s rows=%s%n",
            result.fileKey(), result.verdict(),
            result.reasonCode(), result.actualBytes(),
            result.parsedDataRecords()
        );
    }
}
```

### 15.1. Kết quả kỳ vọng khi kiểm file

| Điều kiện | Outcome |
| --- | --- |
| Không có file trong staging đã materialize đúng cutoff | `MISSING_EXPECTED_FILE` |
| Kích thước file khác manifest | `FILE_SIZE_MISMATCH` |
| Kích thước khớp nhưng digest khác | `CHECKSUM_MISMATCH` |
| Bytes UTF-8 không hợp lệ trong khi đọc | `INVALID_UTF8` hoặc lỗi decode được phân loại có căn cứ |
| Thiếu header/sai thứ tự/sai số cột/quote không đóng | `CSV_STRUCTURE_FAILURE` |
| CSV hợp lệ nhưng có 1.800 thay vì 2.000 logical records | `RECORD_COUNT_MISMATCH` |
| Metadata, digest, CSV và record count đều đúng | `VERIFIED` ở **cấp một file** |

**Một hạn chế chủ ý:** Nếu expected SHA-256 không khớp, code **dừng trước khi parse**. Khi cần thu thập nhiều reason codes, có thể chạy các validators độc lập sau khi bảo đảm giới hạn an toàn, nhưng **không** nên parse một tệp không tin cậy nếu policy yêu cầu chặn ngay ở integrity.

### 15.2. Những điểm production cần bổ sung

- **Không tự chạy trên tệp còn mutable**: JDK code đọc qua vài lượt (size/hash/parser), nên có rủi ro time-of-check/time-of-use khi file đang bị thay. Kiểm tra `Files.size` lại không chứng minh mọi bytes ổn định nếu một file bị ghi đè cùng size. Giải pháp là **immutable object version + staged snapshot/freeze** với quyền và provenance, không phải chỉ thêm sleep.
- **Không dùng output `VERIFIED` của Java để khẳng định producer hợp pháp**. Manifest digest/owner cần được xác thực.
- **Parser dialiect:** Ví dụ CSV không có comment/metadata/trailer, UTF-8 bắt buộc và không có cột nhạy cảm ngoài mẫu. Nếu file thực tế dùng `;`, có quoted header phức tạp, multi-byte separators hoặc escape khác, phải có parser/dialect chuyên dụng được kiểm thử.
- **Encoding errors:** Decoder có thể phát sinh các loại `CharacterCodingException`/`IOException` khác nhau, tùy runtime và đường đọc. Example phân loại `MalformedInputException` riêng, các IO còn lại là `EVALUATION_ERROR`; production nên nhận diện thêm các loại lỗi decoder được chuẩn hóa, không tự coi mọi IO là lỗi nguồn.
- **Giới hạn:** 256 MiB, 100.000 ký tự/field, 2 triệu logical rows chỉ là **giới hạn bảo vệ của bài tập**, không phải ngưỡng universal. File lớn hơn phải dùng pipeline streaming/parallel phù hợp, không mặc định là dữ liệu sai.
- **Bằng chứng nguồn:** `FileCheck` hiện chỉ chứa fileKey, size và rows; production phải bổ sung `batch_id, object_version, raw_ref, checksum, check_run_id, rule_version, as_of, evidence_ref, inspected_at`.
- **Tổng batch:** Sau khi có FileCheck cho mọi expected file, lớp batch policy phải kiểm file-set, uniqueness, expected counts, source completeness, approval. Code không tự làm điều này.

## 16. Java 17+: tổng hợp từ expected file manifest, không từ files đã đến

Lớp tổng hợp batch chỉ được xét **sau khi có một tập expected files đã xác thực**. Ví dụ thuật toán tối giản:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class BatchDecisionSketch {
    enum FileState {
        VERIFIED, MISSING, FAILED, UNKNOWN
    }

    record ExpectedFile(String fileKey, long expectedRecords) {}

    record FileResult(
        String fileKey, FileState state, Long verifiedRecords
    ) {}

    record BatchOutcome(
        String decision, long expectedRows,
        long verifiedRows, int expectedFiles,
        int verifiedFiles, Set<String> missingFiles
    ) {}

    static BatchOutcome evaluate(
        boolean manifestFinalized,
        List<ExpectedFile> expected,
        Map<String, FileResult> byExpectedKey
    ) {
        if (!manifestFinalized || expected.isEmpty()) {
            return new BatchOutcome(
                "MANIFEST_NOT_READY_OR_EMPTY_SCOPE",
                0, 0, expected.size(), 0, Set.of()
            );
        }
        Set<String> expectedKeys = new HashSet<>();
        Set<String> missing = new HashSet<>();
        long nExpected = 0;
        long nVerified = 0;
        int verifiedFiles = 0;
        boolean anyFailure = false;
        boolean anyUnknown = false;

        for (ExpectedFile file : expected) {
            if (!expectedKeys.add(file.fileKey())
                    || file.expectedRecords() < 0) {
                return new BatchOutcome(
                    "INVALID_EXPECTED_MANIFEST",
                    0, 0, expected.size(), 0, Set.of()
                );
            }
            nExpected += file.expectedRecords();
            FileResult checked =
                byExpectedKey.get(file.fileKey());
            if (checked == null
                    || checked.state() == FileState.MISSING) {
                missing.add(file.fileKey());
            } else if (checked.state() == FileState.FAILED) {
                anyFailure = true;
            } else if (checked.state() == FileState.UNKNOWN) {
                anyUnknown = true;
            } else if (checked.state() == FileState.VERIFIED) {
                if (checked.verifiedRecords() == null
                        || checked.verifiedRecords()
                           != file.expectedRecords()) {
                    anyFailure = true;
                } else {
                    verifiedFiles++;
                    nVerified += checked.verifiedRecords();
                }
            }
        }
        // Không bỏ qua file keys ngoài manifest.
        if (!expectedKeys.containsAll(
                byExpectedKey.keySet()
            )) {
            anyFailure = true;
        }
        String decision;
        if (!missing.isEmpty() || anyFailure) {
            decision = "INCOMPLETE_OR_INVALID_FILE_SET";
        } else if (anyUnknown) {
            decision = "INDETERMINATE";
        } else if (verifiedFiles != expected.size()
                || nVerified != nExpected) {
            decision = "FILE_RECONCILIATION_GAP";
        } else {
            decision =
                "FILE_SET_VERIFIED_PENDING_BATCH_GATES";
        }
        return new BatchOutcome(
            decision, nExpected, nVerified,
            expected.size(), verifiedFiles, Set.copyOf(missing)
        );
    }

    public static void main(String[] args) {
        var expected = List.of(
            new ExpectedFile("WEB", 5000),
            new ExpectedFile("POS", 3000),
            new ExpectedFile("PARTNER", 2000)
        );
        var actual = Map.of(
            "WEB", new FileResult(
                "WEB", FileState.VERIFIED, 5000L
            ),
            "POS", new FileResult(
                "POS", FileState.VERIFIED, 3000L
            )
        );
        System.out.println(
            evaluate(true, expected, actual)
        );
        // expectedRows=10000, verifiedRows=8000,
        // expectedFiles=3, verifiedFiles=2,
        // missingFiles=[PARTNER],
        // decision=INCOMPLETE_OR_INVALID_FILE_SET.
    }
}
```

**Mức bảo đảm:** `FileResult.VERIFIED` trong mã trên là **đầu vào đã được tầng file verifier xác minh**; hàm batch không tính lại checksum. Production cần xác nhận FileResult gắn đúng `file_key, object_version, check_run, source manifest, rule version, as_of` và không có conflicting versions. Bản sketch ngắn không thay các ràng buộc đó.

**Không tự sửa nguồn:** Nếu PARTNER thiếu, hàm phải báo thiếu. Không thêm `new FileResult("PARTNER",VERIFIED,0)` để bảng đủ ba rows. Nếu manifest không FINALIZED, không đo coverage như thể kỳ vọng đã có căn cứ.

## 17. Giám sát batch: số tệp, cấu trúc, thời gian và hậu quả downstream

Một dashboard chất lượng batch nên hiển thị **cả chỉ số lỗi lẫn trạng thái chưa đủ bằng chứng**:

| Metric | Định nghĩa | Tại sao quan trọng? |
| --- | --- | --- |
| `expected_logical_file_n` | Số expected file identities trong manifest FINALIZED | Mẫu số độc lập với observed |
| `observed_expected_file_n` | Số logical expected files có ít nhất một version đến cutoff | Phân biệt chưa đến và lỗi nội dung |
| `verified_expected_file_n` | Số expected files có **đúng một version** qua required gates | Coverage đủ điều kiện |
| `missing_file_n` | Số expected file keys chưa có object usable | Phát hiện nguồn thiếu |
| `unexpected_file_n` | File keys không có trong expected manifest | Phát hiện nhầm kỳ/nguồn/thừa |
| `conflicting_file_version_n` | File key có nhiều versions chưa supersede rõ | Tránh chọn nhầm file |
| `file_integrity_fail_n` | Số files fail size/hash/immutable identity | Chất lượng bytes |
| `structure_fail_n` | Số files fail encoding/parser/schema | Chất lượng serialization |
| `manifest_not_ready_n` | Batch manifest còn DRAFT/không xác thực | Không khẳng định đầy đủ |
| `expected_logical_rows` | Tổng records expected theo cùng count_kind | Mẫu số coverage record |
| `parsed_logical_rows` | Tổng records parser đọc được từ files đủ điều kiện | Phân biệt raw và parsed |
| `verified_logical_rows` | Chỉ records của files đã VERIFIED | Bằng chứng file-level hoàn chỉnh |
| `quarantined_record_n` | Distinct records bị cách ly do DQ | Không tính như chưa tới nguồn |
| `evaluation_error_file_n` | File không đánh giá được do engine | Không đổ lỗi lên producer |
| `input_output_reconciliation_gap` | Chênh giữa accepted/rejected/pending và captured | Phát hiện rơi dòng khi pipeline |
| `batch_completion_latency` | `finalized_at - deadline_at` hoặc ngữ nghĩa được duyệt | SLA và nguồn đến muộn |
| `unresolved_batch_age` | Thời gian batch NOT_READY/BLOCKED kéo dài | Ưu tiên xử lý |
| `file_verification_duration` | Thời gian digest/parse/validation trên một file | Capacity và performance |
| `backfill_count` / `superseded_run_n` | Số lần cần tạo snapshot/run mới | Độ ổn định nguồn và quy trình |
| `published_partial_count` | Số release tạm có giới hạn | Rủi ro downstream dùng thiếu dữ liệu |

### 17.1. Hai chỉ số giống nhau nhưng ý nghĩa khác

```text
Expected files: 3
Observed expected files: 3
Verified expected files: 2
```

Điều đó có thể nghĩa **đã đủ tên tệp, nhưng một tệp checksum hoặc cấu trúc sai**. `Observed coverage=100%` còn `Verified coverage=66,67%`. Nếu dashboard chỉ hiển thị “tải đủ 3/3” thì sẽ bỏ qua rủi ro file không dùng được.

### 17.2. SQL: phân bố lỗi file theo batch và lý do

```sql
SELECT
    a.batch_id,
    a.check_run_id,
    a.file_audit_outcome,
    COUNT(*) AS expected_file_n,
    SUM(a.expected_rows) AS expected_logical_rows_n,
    SUM(
        CASE
            WHEN a.file_audit_outcome = 'VERIFIED'
            THEN a.parsed_logical_rows
            ELSE 0
        END
    ) AS verified_logical_rows_n
FROM dq_batch_expected_file_audit AS a
GROUP BY
    a.batch_id, a.check_run_id, a.file_audit_outcome
ORDER BY
    a.batch_id, a.check_run_id, a.file_audit_outcome;
```

**Kỳ vọng trên fixture:** một dòng `MISSING_EXPECTED_FILE` có expected 2.000 và verified 0; một dòng `VERIFIED` có expected 8.000 và verified 8.000.

### 17.3. SQL: tìm batch quá deadline mà chưa đủ file

```sql
WITH per_run AS (
    SELECT
        r.check_run_id, r.batch_id, r.check_as_of,
        m.deadline_at,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (
            WHERE a.file_audit_outcome = 'VERIFIED'
        ) AS verified_n
    FROM dq_batch_check_runs AS r
    JOIN dq_batch_manifests AS m
      ON m.batch_id = r.batch_id
    JOIN dq_batch_expected_file_audit AS a
      ON a.check_run_id = r.check_run_id
    WHERE m.manifest_state = 'FINALIZED'
    GROUP BY
        r.check_run_id, r.batch_id, r.check_as_of,
        m.deadline_at
)
SELECT
    check_run_id, batch_id,
    deadline_at, check_as_of,
    expected_n, verified_n,
    check_as_of - deadline_at AS time_since_deadline
FROM per_run
WHERE check_as_of >= deadline_at
  AND verified_n < expected_n
ORDER BY check_as_of - deadline_at DESC;
```

**Giới hạn:** Query báo **run đã kiểm quá deadline** mà file-set chưa VERIFIED. Nó không thể phân biệt “chậm một lần nhưng hiện đã xong” khi có nhiều runs; muốn **trạng thái hiện tại**, chọn run finalized mới nhất phù hợp policy theo quy trình bất biến. Muốn **SLA tại chính deadline**, chọn evaluation snapshot/checkpoint đủ thông tin ở deadline; không đọc status hiện tại rồi thay thế lịch sử.

### 17.4. Điều kiện cảnh báo theo mức độ rủi ro

| Tín hiệu | Owner/hành động |
| --- | --- |
| Một file expected thiếu và đã qua deadline | Ingestion/source owner, truy vấn producer manifest và SLA |
| Một file chỉ có `RECEIVING` quá lâu | Object storage/upload owner, kiểm completion marker |
| SHA-256 khác expected trên immutable version | Integrity incident, cách ly object, xác minh manifest/bytes |
| Schema thay đổi đột ngột sau release producer | Schema evolution review, so parser/version |
| 0 parsed rows dù expected >0 | Ngăn publish, kiểm header/decoder/rejected rows |
| Tỷ lệ verified coverage giảm, tổng file count vẫn ổn | Phân tích integrity/structure thay vì file arrival |
| `COUNT(*)` output tăng gấp đôi | Idempotency/retry/duplicate delivery check |
| File trễ khiến dashboard đột ngột mất tenant | Cảnh báo downstream và bật provisional restriction nếu được duyệt |
| Bản kiểm lỗi vì timeout | Evaluation system alert, retry, không gắn “dữ liệu sai” |
| Nhiều source cùng thiếu sau thay đổi lịch | Calendar/timezone/expected manifest version review |

Để tránh hàng nghìn email cho một sự cố, nhóm alert theo `batch_id,source_system,rule_id,reason_code,cutoff` và giữ source file/record references riêng cho điều tra. Một grouped incident **không được xóa các bằng chứng chi tiết**.

## 18. Quy trình điều tra khi batch không đầy đủ

Một runbook có thể theo trình tự sau.

### Bước 1 — Xác nhận kỳ vọng độc lập

Xác định `batch_id`, `manifest_version`, nguồn đã chốt, `business_date`, `deadline_at` và `record_count_kind`. Kiểm:

- Manifest có **FINALIZED** và được phát hành bởi nguồn có thẩm quyền không?
- File PARTNER có thực sự bắt buộc cho kỳ đó hay là một nguồn `NOT_APPLICABLE` theo calendar/contract?
- Expected record count đo **logical orders** hay raw source rows?
- Có cơ chế source corrections làm manifest v3 thay manifest v2 không?

**Nếu manifest sai, sửa bằng phiên bản manifest mới có phê duyệt**, không làm sai kết quả lịch sử hoặc âm thầm sửa số kỳ vọng để dashboard xanh.

### Bước 2 — Kiểm byte và hoàn tất upload

Đối với file missing hoặc invalid, tìm:

```text
source/object locator
object version + content length
producer completion signal
upload/commit timestamp
expected vs actual SHA-256
expected vs actual byte size
compression/encoding
evidence refs
```

Nếu một file có tên đúng nhưng version sai, phân biệt **producer overwrite** với **ingestion chọn nhầm object**. Không tự xóa object sai khi chưa giữ evidence.

### Bước 3 — Kiểm cấu trúc và số logical records

Chạy parser đúng dialect/schema version, ghi:

```text
parser_build
schema_version
header_evidence
decode/parse failure counts
logical_record_count (excluding header)
trailer count if defined
blank/rejected/duplicate rows
```

Nếu parser fail ở record 1.801 trong tổng 2.000, không tự xuất `parsed_count=1800` như một tập hợp hợp lệ đã chốt. Có thể báo **1.800 rows parsed trước lỗi + FILE_PARSE_FAIL + unknown remainder**, trong đó toàn file chưa được VERIFIED. Muốn quarantine per-row, cần tiếp tục theo policy, giữ raw locator và mọi lần thử, không tự bỏ phần khó.

### Bước 4 — Đối soát từ nguồn tới output

Hỏi xem missing records nằm ở:

- **Producer chưa phát sinh hoặc gửi:** expected vs delivered.
- **Upload/object store:** file bị truncate hoặc chưa commit.
- **Decoder/parser:** raw có nhưng records bị từ chối/chưa parse.
- **Transform/dedupe:** records bị loại sai chính sách, join làm rơi dòng.
- **Output/publish:** accepted có nhưng chưa ghi đích hoặc retry nhân đôi.

Lưu kết quả ở cấp **file và batch**. Cùng con số thiếu 200 có thể có **nguyên nhân rất khác nhau**, nên không dùng một action “nạp lại mọi thứ” mà không kiểm idempotency.

### Bước 5 — Phục hồi có kiểm soát

Khi nhận bản sửa hoặc file đến muộn:

1. Ghi nhận **source object version mới** và raw evidence, không overwrite bytes cũ.
2. Chạy lại file checks (size/hash/schema/parser/count) theo manifest/correction có thẩm quyền.
3. Đối soát **tập file expected** và các partition/source, không chỉ file vừa sửa.
4. Re-evaluate record-level DQ rules và reconciliation tổng batch, nhất là checksum/count/duplicate.
5. Tạo **check_run_id/version mới** và link `supersedes_run_id`; giữ trạng thái ở cutoff trước.
6. Nếu đủ điều kiện, owner/phê duyệt release theo risk policy, thông báo consumers cần refresh/backfill.

**Không tuyên batch đã xong ngay khi thấy một file mới**. File mới có thể chỉ có header, sai schema, hoặc là phiên bản cũ được gửi lại.

### Bước 6 — Post-incident và ngăn tái phát

Ghi root cause đã xác minh (khác **reason code được phát hiện ban đầu**), producer/deployment versions, thời gian tác động, downstream impact, cách sửa, dữ liệu đã điều chỉnh, thiếu sót ở manifest/alert và kiểm soát cần cải thiện.

Ví dụ:

```text
Observed reason: MISSING_EXPECTED_FILE
Hypothesis: producer export failed
Verified root cause: export scheduled under wrong timezone
Correction: re-export PARTNER object v2
Preventive action: timezone-aware deadline and producer success marker
Validation: new check_run v2, all source file and record gates PASS
Historical SLA: still late at original deadline
```

**Không đồng nhất kết quả “đã sửa xong” với việc sự cố SLA chưa từng xảy ra.**

## 19. Tính đúng đắn khi retry, parallel ingest và backfill

### 19.1. Phân biệt delivery attempt, logical file và object version

Một đối tác có thể gửi cùng file ba lần vì retry:

```text
Attempt A1 -> object V1 -> timeout khi ghi checkpoint
Attempt A2 -> cùng V1 -> việc kiểm lại thành công
Attempt A3 -> cùng V1 -> duplicate delivery event
```

Nếu mỗi attempt tạo một expected file hoặc cộng rows vào tổng, hệ thống sẽ báo **3 tệp và 15.000 orders** thay vì một file WEB với 5.000 logical records. Khóa idempotency nên gắn **batch, logical file key, immutable object version và hoạt động kiểm**:

```text
file_identity = (source_system, batch_id, file_key, object_version)
verification_identity = (check_run_id, file_identity, rule_version)
delivery_attempt_identity = (ingestion_job_id, attempt_id)
```

**Retry:** cùng bytes/version, không tăng số file/logical records. **Correction:** object version mới, cần policy chọn version effective và audit supersession. **Re-evaluation:** cùng raw object nhưng rule version/run mới, không sửa lại result run cũ.

### 19.2. Checkpoint ordering và trạng thái durable

Khi một file được phát hiện:

```text
1. Capture raw immutable object reference / verify durable
2. Persist observed file envelope with source locator
3. Execute checks; persist structured findings + evidence
4. Persist batch decision or outbox event
5. Advance durable checkpoint only after required writes confirmed
```

Nếu checkpoint được ghi trước khi findings/quarantine/batch state durable, một crash có thể làm mất hồ sơ file lỗi. Nếu checkpoint không được ghi dù việc lưu thành công, retry có thể lặp lại: cần **unique keys, compare-on-conflict và idempotent writes**, không tuyên bố exactly-once xuyên mọi hệ thống nếu chưa có cơ chế tương ứng.

### 19.3. Đừng giấu conflict bằng `ON CONFLICT DO NOTHING`

Khi cùng `(batch_id,file_key,object_version)` xuất hiện với **checksum, size hoặc source khác nhau**, đây là **integrity conflict** cần báo, không được nuốt:

```text
same file identity + same immutable content metadata -> benign replay
same file identity + different bytes/owner/checksum -> CONFLICT
new version after approved correction -> new envelope + link
```

Với SQL, `ON CONFLICT DO NOTHING` chỉ an toàn nếu application **kiểm lại existing row đồng nhất**. Không lấy “có UNIQUE constraint” làm bằng chứng mọi retry hợp lệ.

### 19.4. Parallel processing và bản snapshot nhất quán

Khi WEB, POS, PARTNER được kiểm song song:

- Mỗi task ghi inspection theo **same `check_run_id/batch_id/manifest_version`**.
- Task chạy trên **immutable object versions**, không mở một đường dẫn `latest` có thể đổi giữa tasks.
- Batch aggregator chỉ đọc **finalized results** sau khi đủ expected tasks và có quyền quyết định.
- Nếu một worker timeout, outcome `EVALUATION_ERROR/NOT_EVALUATED`; không tự lấy `COUNT(PASS)=2` và kết luận 2/2 hoàn tất.
- Nếu task thứ hai thay kết quả cũ, cần revision/supersession/audit, không update status thành PASS không evidence.

**Tất cả gate PASS** là một phép hội trên **tập expected gates có nguồn gốc**. Không dùng các kết quả tình cờ được trả về làm danh mục expected.

## 20. Bảo mật, lưu giữ và khả năng tái hiện

### 20.1. File lỗi có thể chứa dữ liệu chưa được làm sạch

Một file parse fail có thể chứa text chưa kiểm soát, PII, thông tin tài khoản hoặc bytes đặc biệt. Không ghi:

```text
logger.error("Bad file: " + entireRawFileContent);
alert("Invalid row: " + fullCustomerRecord);
```

Ưu tiên:

```text
batch_id
source_system
file_key and restricted object reference
immutable object version
rule_id and rule_version
reason_code
observed/expected counts
sanitized field or byte-range reference
evidence_ref with RBAC/ABAC
```

Không tạo public download link tới tệp lỗi và không dùng checksum của email/PII như bằng chứng đã ẩn danh. Evidence service phải thực thi kiểm quyền và lưu audit các lần truy hồi raw.

### 20.2. Retention không được mâu thuẫn với lời hứa replay

Khi raw files bị xóa sau retention hợp lệ:

- Manifest/check-run metadata có thể còn nhưng **không còn đủ bytes để tái tính hash/parse**.
- Cần đánh dấu `EVIDENCE_EXPIRED`/`REPLAY_LIMITED`, không tuyên bố có thể “re-run toàn bộ” nếu thiếu nguyên liệu.
- Không tự phục hồi từ backups/DLQ trái chính sách xóa hoặc quyền riêng tư.
- Nếu luật/hợp đồng cần lưu nguồn dài hơn, phải có cơ sở và quyền trước khi giữ, không tự bật lưu vô hạn.

### 20.3. Chứng cứ hoàn tất không phải một dòng status

Một `batch_state='READY'` không đủ kiểm toán nếu không còn:

```text
manifest id/version/state + authority
source batch id, business date and timezone
all expected file identities
observed object versions and raw refs
byte size/hash provenance
parser/schema/rules version
expected vs observed logical rows
source arrival/availability/finalization as-of
file/batch findings, unknown results and required gate coverage
reconciliation evidence and release decision
approval actor/time and downstream publication version
```

Nên giữ **event history hoặc versioned snapshots** sao cho báo cáo của ngày hôm trước có thể được giải thích, kể cả khi một file đến muộn đã được sửa vào ngày hôm sau.

## 21. Các sai lầm thường gặp khi kiểm soát file và batch

| Sai lầm | Điều gì bị che hoặc phát hiện sai? | Cách kiểm soát |
| --- | --- | --- |
| Đếm `COUNT(files_loaded)` rồi kết luận đủ | Không biết expected files đã không đến | Finalized manifest + expected LEFT JOIN observed |
| Expected count tự lấy từ observed | Mọi batch luôn trông 100% | Nguồn kỳ vọng độc lập |
| `file_exists=true` ⇒ file complete | File đang upload, chưa đóng | Producer completion marker/immutable version |
| Size ổn định 30 giây ⇒ đã upload xong | Producer tạm dừng có thể làm size đứng yên | Completion contract, không chỉ heuristic |
| Trùng tên ⇒ cùng tệp | Object versions có thể khác bytes | Version ID + digest + source namespace |
| Tin ETag luôn là MD5 | ETag phụ thuộc provider/upload semantics | SHA-256 theo hợp đồng nguồn |
| Hash file nén so với expected hash file giải nén | So hai loại bytes khác nhau | Định nghĩa hash stage rõ |
| Dùng `wc -l` đếm CSV records | Quoted newline, header/trailer/blank lines | CSV logical parser và count kind |
| Dùng `String.split(",")` parse CSV | Quoted comma, escaped quote, multiline | Parser đúng dialect |
| CSV header có đủ tên cột ⇒ record hợp lệ | Field type, order, nullability có thể sai | Schema contract + field validation |
| Parquet đọc được footer ⇒ mọi page không hỏng | Corrupt row groups/pages chưa đọc | Mức kiểm page/record theo policy |
| File `.gz` giải nén được ⇒ an toàn | Zip bombs và nguồn không tin cậy | Size/decompression limits, ACL |
| JSON parser permissive tự chấp nhận duplicate keys | Giá trị bị overwrite âm thầm | Parser settings và domain rule |
| Có `MAX(event_at)` mới nhất ⇒ đủ mọi sự kiện cũ | Một phần event trước đó có thể còn thiếu | Producer completeness watermark/manifest |
| File 0 bytes ⇒ kỳ expected=0 | Manifest có thể chưa có hoặc kỳ bị thiếu | Chứng minh lịch/calendar/expected count |
| `COALESCE(expected,0)` | Biến chưa biết thành kỳ rỗng hợp lệ | MISSING_EXPECTATION/INDETERMINATE |
| Đọc 1.800 rows rồi bỏ 200 parse errors | Dataset “sạch” nhưng thiếu dữ liệu | Rejected/pending counts, quarantine refs |
| Duplicate delivery được đếm là 2 file | Coverage/rows >100% sai | Logical file/version identity, idempotency |
| Một expected file có hai active versions ⇒ lấy MAX | Chọn sai version hoặc che conflict | Explicit supersession/selection policy |
| File sai schema nhưng đủ count ⇒ VERIFIED | Hỏng ngữ nghĩa có thể im lặng | Schema/version/decoder checks |
| Một file VERIFIED ⇒ batch PASS | Có thể thiếu file khác hoặc batch gate | Tất cả expected files và reconciliation |
| Source bị thiếu cả partition ⇒ ghi “0 lỗi” | Không có dữ liệu để kiểm | MISSING_PARTITION/NOT_READY |
| Batch chữa xong ⇒ xóa SLA fail lịch sử | Mất chứng cứ lateness | Append-only evaluation runs |
| Rerun trên `latest` thay immutable object | Không tái hiện được quyết định | Object version + source manifest id |
| Ghi chỉ status hiện tại, không lưu findings | Không biết checksum/schema/count sai lúc nào | Rule-level reason codes/evidence |
| Publish tạm 80% nhưng gắn tên “final” | Downstream hiểu sai mức đầy đủ | PROVISIONAL và scope restriction |
| Commit checkpoint trước khi persist findings | Crash làm mất file lỗi | Transaction/outbox và checkpoint ordering |
| `ON CONFLICT DO NOTHING` không xác minh content | Có thể nuốt checksum khác | Compare-on-conflict, integrity incident |
| Số lỗi tăng khi parser được sửa ⇒ nguồn xấu hơn | Rule/version change làm đổi counts | Shadow run, versioned metrics |
| Gửi raw rows vào alert/DLQ | Rò dữ liệu nhạy cảm | Minimal sanitized evidence refs |

## 22. Bộ kiểm thử nhận diện batch thiếu và sai cấu trúc

Các kiểm thử dưới đây nên được tự động hóa ở **file gate**, **batch gate**, **lineage** và **publish policy**. Outcome là **kỳ vọng nghiệp vụ trong ví dụ**, không phải một hệ mã áp đặt cho mọi tổ chức.

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Manifest 3 tệp, WEB/POS có, PARTNER chưa đến | `MISSING_EXPECTED_FILE`, batch incomplete |
| T02 | Có 3 observed files, một upload `RECEIVING` | `UPLOAD_NOT_FINALIZED`, chưa VERIFIED |
| T03 | Cùng file key có hai non-revoked object versions | `CONFLICTING_FILE_VERSIONS` |
| T04 | File đúng tên nhưng sai version | `WRONG_FILE_IDENTITY` |
| T05 | Size actual khác expected | `FILE_SIZE_MISMATCH` |
| T06 | Size khớp, digest khác | `CHECKSUM_MISMATCH` |
| T07 | Manifest không có expected digest nhưng gate yêu cầu | `INCOMPLETE_INTEGRITY_MANIFEST` |
| T08 | Digest chưa tính vì evaluator timeout | `EVALUATION_ERROR/NOT_READY` |
| T09 | UTF-8 malformed bytes | `INVALID_UTF8`/decode failure evidence |
| T10 | CSV thiếu header | `CSV_HEADER_MISSING/MISMATCH` |
| T11 | CSV header đảo vị trí hai cột quan trọng | `SCHEMA_MISMATCH` với positional contract |
| T12 | CSV có quoted comma | Tính đúng số cột, không tách nhầm |
| T13 | CSV có newline trong quoted field | Tính đúng logical record count |
| T14 | CSV quote chưa đóng | `CSV_STRUCTURE_FAILURE` |
| T15 | CSV có trailing empty field | Parser giữ field rỗng cuối; validity rule xử lý |
| T16 | CSV blank line nhưng contract cấm | `CSV_BLANK_RECORD` hoặc controlled rejection |
| T17 | JSONL có invalid JSON ở dòng 321 | Parse failure kèm source locator |
| T18 | JSONL có duplicate key trái policy | Reject/warning theo parser contract có version |
| T19 | Parquet footer đọc được, một row group corrupt | Full content check thất bại; không coi verified |
| T20 | File `.gz` chứa payload phình quá giới hạn | Chặn giải nén, ghi resource/security issue |
| T21 | File expected 2.000 logical rows, parsed 1.800 | `RECORD_COUNT_MISMATCH` |
| T22 | 2.000 physical lines nhưng CSV quoted multiline | Không dùng line count để kết luận |
| T23 | Kỳ không có giao dịch, manifest FINALIZED expected 0 | `PASS_EMPTY/N_A` theo contract có bằng chứng |
| T24 | Không có manifest, actual file 0 bytes | `MANIFEST_NOT_READY` |
| T25 | Có file ngoài manifest `EXTRA` | `UNEXPECTED_FILE` và release policy xử lý |
| T26 | Một source gửi file của ngày 10 vào batch ngày 09 | `WRONG_PARTITION/FILE_IDENTITY` |
| T27 | Hai delivery attempts cùng object bytes/version | Idempotent, chỉ một logical file |
| T28 | Cùng object version nhưng digest thay đổi | `INTEGRITY_CONFLICT`, không tự `DO NOTHING` |
| T29 | Captured 5.000, accepted 4.970, quarantined 25, pending 5 | Reconciliation PASS trên cùng grain |
| T30 | Captured 5.000, accepted 4.970, quarantined 25, pending 0 | `OUTPUT_RECONCILIATION_GAP` =5 |
| T31 | File được nhận lúc 07:35, deadline 07:00 | Late history FAIL; run mới có thể content-complete |
| T32 | Mất toàn một partition của source | Partition-level incident, không bịa row ID |
| T33 | Một gate thiếu result, các gate khác PASS | Batch `INDETERMINATE`, không coi toàn bộ PASS |
| T34 | Một mandatory gate FAIL, score tổng 99,9 | Batch BLOCKED, score không bù |
| T35 | Retry đã lưu results, crash trước checkpoint | Rerun idempotent, không nhân records |
| T36 | Raw object hết hạn lưu trữ | Replay limited/expired evidence, không bịa raw |
| T37 | Một file đúng byte hash nhưng dữ liệu nghiệp vụ sai | Integrity PASS; business DQ FAIL riêng |
| T38 | Source producer đổi timezone tính business date | Manifest/partition validation phát hiện lệch kỳ |
| T39 | Run hiện tại PASS nhưng report cần trạng thái ở deadline cũ | Truy hồi run/checkpoint cũ, giữ late finding |
| T40 | Quarantine 120 records rồi tính KPI trên 9.880 còn lại | Giữ expected/captured denominator, không “100% sạch” giả |

### 22.1. Kiểm thử SQL–Java parity

Một bộ fixtures dùng chung nên gồm:

1. Cùng `batch_id, manifest_version, expected file keys`, dữ liệu sources và cutoff.
2. Cùng normalized `object version, byte size, SHA-256` đã kiểm bằng nguồn, không chỉ cùng tên file.
3. Cùng CSV dialect/encoding/schema version và **logical record counting contract**.
4. Cùng parser acceptance/rejection và xử lý `NULL`, file missing, 0-row files, incomplete upload.
5. Cùng ngưỡng và phép so: `expected_bytes = actual_bytes`, `expected_rows = parsed_rows`, checksum case normalization.
6. Cùng quy tắc cho hai active versions, unexpected files và source/partition not applicable.
7. Cùng tổng hợp `expected_file_n, verified_file_n, missing_file_n, verified_rows` và decision.
8. Cùng quy tắc về `MANIFEST_NOT_READY`, `EVALUATION_ERROR` và cutoff; không coi hai trạng thái là PASS.
9. Replay trên **cùng immutable objects** và compare evidence refs/version nếu được phép truy hồi.

**Quan trọng:** SQL ở bài đang nhận `actual_sha256` như metadata kết quả; Java minh họa **cách tính SHA-256 trên bytes**. Trong production, phải tin cậy **nguồn cung cấp metadata và evaluator version**: nếu chỉ so hai ô text giả, hai engine có thể cùng PASS trên dữ liệu không thực sự được xác minh.

### 22.2. Kiểm thử hiệu năng và resilience

- **Large file:** đọc streaming, giới hạn RAM/cell sizes, không `Files.readAllBytes` cả file lớn vô hạn.
- **Backpressure:** quarantine sink/DB chậm không làm ingestion drop file hoặc commit checkpoint sớm.
- **Network flapping:** object availability thay đổi có evidence attempts; không tự đổi READY khi file tạm biến mất.
- **Object-store consistency/version:** kết quả resolve đúng version dưới quyền đọc; fallback “latest” không được ngầm áp dụng.
- **Batch partial failure:** 1 trong 100 tasks lỗi không làm 99 PASS đánh dấu batch complete.
- **Huge duplicate events:** dedup trước khi tính count; nhận diện conflict metadata nếu cùng key khác bytes.
- **Many partitions:** kiểm expected partition set mà không sinh hàng triệu alerts, grouped incident vẫn giữ per-file refs.
- **Retention:** raw expiring và metadata tồn tại được báo rõ replay capability.
- **Security:** malformed compressed files được giới hạn decompression; zip path traversal không ghi ngoài vùng cho phép.
- **Time:** daylight saving/UTC offsets/source timezone không làm sai business date và deadline (ví dụ ở nhiều quốc gia).

## 23. Bài tập thực hành

### 23.1. Bài toán A — phân biệt các mẫu số

Một batch có finalized manifest:

| File key | Expected logical records | Trạng thái | Verified rows |
| --- | ---: | --- | ---: |
| WEB | 6.000 | VERIFIED | 6.000 |
| POS | 3.000 | VERIFIED | 3.000 |
| PARTNER | 1.000 | MISSING | Chưa đo |
| **Tổng** | **10.000** | | **9.000** |

**Câu hỏi:**

1. Tính verified file coverage và verified record coverage tại cutoff.
2. Nếu cả hai file đã đến parse thành công, có thể công bố “100% tệp đã tải hợp lệ” không? Có thể công bố “batch hoàn tất” không?
3. Nếu PARTNER đến với 1.000 records nhưng checksum khác manifest, file coverage verified là bao nhiêu? Observed coverage là bao nhiêu?
4. Nếu có thêm file `WEB-V2` chưa được producer xác nhận supersede `WEB-V1`, bạn xử lý hai versions thế nào?
5. Nếu expected record count của PARTNER không có vì manifest chưa finalized, có thể giả định bằng 0 để tính coverage không?

### 23.2. Bài toán B — cấu trúc và tính toàn vẹn

Cho CSV:

```csv
order_id,amount_minor,comment
O-001,1000,"Có dấu phẩy, trong nội dung"
O-002,2000,"Giao nhiều dòng:
đến kho sau 2 ngày"
O-003,3000,"""Trích dẫn"" trong ghi chú"
```

6. Có bao nhiêu **logical data records** và bao nhiêu **dòng vật lý**? Vì sao hai số khác nhau?
7. Khi dùng `String.split(",")` cho dòng O-001, điều gì sai?
8. Với file có size đúng manifest nhưng SHA-256 khác, có đủ căn cứ nói byte nội dung giống nhau không?
9. Nếu expected checksum là hash của bytes đã giải nén, còn bạn hash `.gz`, kết quả mismatch có chứng minh data corruption không?
10. Nếu header đổi `amount_minor` thành `amount` mà không có migration, gate nào cần cảnh báo?
11. Một file chỉ chứa header nhưng manifest expected_rows=0 và đã finalized. Khi nào có thể PASS?
12. Nếu đối tác gửi Parquet, vì sao kiểm “file có magic/footer” chưa chứng minh mọi rows đọc được?

### 23.3. Bài toán C — số record và sự cố thiếu

Trong một file expected 5.000 logical records:

```text
Captured source records: 5.000
Successfully parsed:    4.900
Parse-failed:              100
Accepted:                4.870
Quarantined parsed:         20
Pending parsed:             10
```

13. Hai phép đối soát nào đúng? `parsed+parse_failed=captured` và `accepted+quarantined+pending=parsed` có khớp không?
14. Có được nói 4.870 rows accepted nghĩa là source expected chỉ 4.870 không?
15. Nếu 100 parse-failed bị loại khỏi bảng đầu vào DQ, invalid rate trên 4.900 records có đại diện chất lượng của nguồn 5.000 records không?
16. Nếu 5.000 rows được parse nhưng source manifest expected 5.200, thiếu 200 có thể nằm ở những bước nào?
17. Nếu một record do retry bị đếm ba lần, tại sao `accepted+quarantined+pending=captured` trên `COUNT(*)` vẫn có thể khớp giả?
18. Nếu một source hoàn toàn không gửi file, dùng `record_id=UNKNOWN` tạo một record lỗi giả có phù hợp không?

### 23.4. Bài toán D — SQL/Java và as-of

19. Từ `dq_expected_batch_files`, viết SQL trả các file không có observed version tại cutoff bằng `LEFT JOIN`, không xóa row expected.
20. Viết SQL phát hiện file key xuất hiện trong `dq_observed_file_versions` nhưng không trong expected manifest.
21. Viết SQL nhận biết `version_n>1` cho một logical file key chưa có supersession policy.
22. Trình bày vì sao SQL view dùng `available_at≤check_as_of` và có thể không nhìn thấy object đang upload.
23. Vì sao Java dùng `MessageDigest SHA-256`, `CharsetDecoder REPORT` và parser CSV theo logical record thay vì `Files.readAllLines` + `split`?
24. Trong Java, vì sao chỉ kiểm lại `Files.size` sau scan **không** đủ chống object mutable?
25. File PARTNER đến 07:35 nhưng deadline 07:00. Tại 07:40 đủ checksum/schema/count: bạn ghi kết quả history thế nào?
26. Nếu consumer crash sau khi lưu inspection nhưng trước khi commit offset, cơ chế nào ngăn duplicate findings?

### 23.5. Bài toán E — chính sách phát hành và giám sát

27. Đề xuất chính sách riêng cho **dashboard marketing theo giờ** và **ledger quyết toán cuối ngày** khi một source còn thiếu 20% records.
28. Thiết kế evidence JSON cho `MISSING_EXPECTED_FILE` gồm manifest/version, file key, source, cutoff, expected count, actual count trạng thái unknown, reason, owner và refs.
29. Nếu file verified count 3/3, record count khớp 10.000/10.000 nhưng một rule uniqueness phát hiện 2.000 duplicate logical IDs, có được publish không?
30. Nêu ít nhất tám fields để có thể tái hiện kết luận “batch chưa đầy đủ ở 07:00” sau khi source đã backfill vào 07:35.
31. Thiết kế alert grouping cho 100.000 parser errors từ một producer release, nhưng vẫn cho phép tra cứu từng record.
32. Nếu expected manifest có đầy đủ file keys nhưng thiếu một source bắt buộc do chính manifest bị xây sai, vì sao `expected LEFT JOIN observed` không tự phát hiện? Cần đối chiếu độc lập nào?

### 23.6. Đáp án định hướng

**Bài toán A — câu 1–5**

- Verified file coverage: `2/3≈66,67%`. Verified record coverage: `(6000+3000)/(6000+3000+1000)=90%`.
- Có thể nói **2/2 tệp đã đến qua kiểm tra file**, nhưng phải ghi rõ **2/3 expected files**. Không được tuyên bố cả batch complete khi PARTNER chưa có.
- Nếu PARTNER đến nhưng checksum khác, observed expected-file coverage **3/3=100%**, trong khi verified file coverage vẫn chỉ **2/3≈66,67%** (giả định WEB/POS giữ VERIFIED). Có tệp không đồng nghĩa có tệp đạt kiểm.
- WEB-V1 và WEB-V2 cùng active cần **CONFLICTING_FILE_VERSIONS** hoặc quy trình xác định version superseded có bằng chứng và as-of. Không chọn `MAX(version)` tùy ý; không cộng dữ liệu cả hai.
- Expected manifest chưa chốt/thiếu count ⇒ `MANIFEST_NOT_READY/INDETERMINATE` cho phép đo cần số kỳ vọng. Không tự thay bằng 0.

**Bài toán B — câu 6–12**

- Có **3 logical data records**: O-001, O-002, O-003. Có **5 dòng vật lý** nếu tính header và newline embedded trong ghi chú O-002: header 1, O-001 1, O-002 2, O-003 1.
- `String.split(",")` tách dấu phẩy bên trong `"Có dấu phẩy, trong nội dung"` thành hai field giả, làm sai cấu trúc.
- Size match nhưng checksum khác là **byte content mismatch** nếu digest expected được tính/cấp đúng cách; không thể tuyên byte giống nhau.
- Hash file nén khác hash file giải nén vì so khác representation; trước tiên phải thống nhất **digest stage**, không tự kết luận corruption.
- `SCHEMA_MISMATCH` trừ khi có **schema evolution/mapping version** đã được duyệt.
- Header-only file có thể PASS khi **manifest finalized**, expected logical data rows = 0, header/schema đúng, file version/integrity đúng và empty-file policy cho phép.
- Parquet footer chỉ là một phần kiểm cấu trúc; pages/row groups có thể vẫn corrupt. Chọn mức full scan/parse phù hợp chính sách.

**Bài toán C — câu 13–18**

- `4900+100=5000` và `4870+20+10=4900`, hai invariant khớp ở **cùng grain và thời điểm**.
- Accepted 4.870 không biến `expected=5000` thành 4.870. Phải báo số parse failures, quarantined, pending.
- Không: nếu bỏ 100 parse-failed khỏi mẫu số, phép đo trên 4.900 chỉ phản ánh nhóm **parse thành công**, che một phần lỗi nguồn. Cần tỷ lệ trên captured 5.000 và breakdown theo loại.
- Thiếu 200 có thể do producer export thiếu, file truncate, parser drop/reject, dedupe sai, output loss hoặc manifest count sai; phải lần theo boundary từng tầng.
- Nếu retries vừa làm tăng captured vừa tăng accepted giống nhau, phương trình số đếm **vẫn khớp** nhưng grain sai. Cần distinct source record versions / business identity và replay checks.
- Nguồn không gửi file là **expected file/batch/partition-level incident**; không tạo record giả có `UNKNOWN ID` để thay dữ liệu nguồn chưa tồn tại.

**Bài toán D — câu 19–26**

- Query mục 13 bắt đầu từ `dq_expected_batch_files`, `LEFT JOIN` observed theo `batch_id,file_key` và cutoff. `version_n=0` báo thiếu. Không dùng bảng observed làm driving table vì missing expected sẽ biến mất.
- Query mục 13.2 chọn observed rồi `LEFT JOIN` expected và lọc `e.file_key IS NULL`.
- Query mục 13 định danh conflicting versions khi `COUNT(o.object_version)>1` cho cùng expected file tại cutoff.
- `available_at≤as_of` chỉ chọn bản có thể dùng lúc cutoff; object mới nhìn thấy nhưng chưa usable có thể không được chọn. Query mục 13.3 tìm arrivals chưa usable để phân biệt.
- `SHA-256` xác nhận byte integrity so với manifest, `CharsetDecoder REPORT` phát hiện UTF-8 không hợp lệ, CSV parser xử lý quote/newline đúng để tránh đếm sai logical records. `Files.readAllLines` tốn bộ nhớ với file lớn và không giải quyết quoted newline.
- Size recheck chỉ phát hiện một số mutations, không bắt file bị overwrite với cùng size, race hoặc đổi nội dung giữa hash và parse. Cần immutable version/staging snapshot đã đóng và provenance.
- Tại cutoff 07:00: giữ `MISSING/LATE` và bằng chứng SLA fail. Tại 07:40 tạo run mới, sau kiểm file có thể content-complete; **không xóa trạng thái cũ**.
- Checkpoint sau durable writes; khi retry dùng `(batch,file,object version,rule version,run)` làm logical idempotency key và so nội dung khi conflict, không tạo thêm kết quả.

**Bài toán E — câu 27–32**

- Dashboard marketing có thể cho xem số tạm `PROVISIONAL` nếu policy cho phép, ghi 80% coverage, missing source và hạn chế suy luận. Ledger quyết toán có thể phải **BLOCKED** tới khi đủ nguồn, đối soát và tất cả hard gates đạt.
- Evidence nên chứa `batch_id,manifest_id/version,state,source_owner,expected_file_key,source_system,source_object_version(if known),as_of,expected_logical_rows,observed_rows=null,verification_status,reason_code,source/evidence refs,owner,evaluated_at`.
- Không được publish chỉ vì file-level counts đầy đủ. Uniqueness gate có thể FAIL; 10.000 rows có thể chứa 2.000 duplicates, nên **quality business gate riêng** phải được đánh giá.
- Để replay 07:00 cần `batch_id,manifest_version,expected_files,expected_counts,source object versions (nếu có),received_at/available_at,as_of,rule/schema/parser versions,inspection outcomes,evidence_refs,check_run_id,state history`.
- Gom incident theo `source_system,producer_version,business_window,batch_id,rule_id,reason_code`; lưu số rows bị ảnh hưởng, first/last seen, owner, severity và danh sách/references tới từng file/record IDs ở vùng phân quyền.
- `Expected LEFT JOIN actual` chỉ phát hiện thiếu **so với chính expected manifest**. Nếu manifest bị bỏ quên một source, cần đối chiếu với **hợp đồng nguồn đã duyệt, source registry, lịch/partition calendar, expected tenants hoặc upstream delivery control totals độc lập**. Khung kỳ vọng sai không thể tự xác minh bằng chính nó.

## 24. Checklist trước khi công bố kết quả kiểm soát theo lô

- [ ] Xác định **business date, source timezone, batch ID, target population, record grain, cutoff và deadline**.
- [ ] Có **manifest kỳ vọng độc lập, có phiên bản, nguồn có thẩm quyền và trạng thái FINALIZED**.
- [ ] Đối chiếu manifest với registry/lịch nguồn/expected partitions để tránh mất nguồn ngay trong danh sách kỳ vọng.
- [ ] Lưu từng expected file key, source, object version, schema, encoding, count kind và expected rows.
- [ ] Không suy expected count từ observed files; không dùng `COALESCE(NULL,0)` khi nguồn chưa xác nhận.
- [ ] Phân biệt **observed/receiving/finalized/verified/missing/rejected/evaluation error**.
- [ ] Chỉ đọc tệp sau producer completion signal hoặc contract atomic commit có hiệu lực.
- [ ] Định danh object bằng **source namespace + logical key + immutable version/ref**, không chỉ filename.
- [ ] Tính và so đúng digest của **cùng representation bytes** theo manifest; không coi ETag là MD5 mặc định.
- [ ] Kiểm size, SHA-256, compression, UTF-8/encoding và file signature với bằng chứng riêng.
- [ ] Giới hạn file size, decompression expansion, parser field/record lengths, memory và CPU.
- [ ] Kiểm header/schema name/order/type/nullability/version theo contract, không chỉ đếm số cột.
- [ ] Với CSV, đếm **logical records** (quoted comma/newline/escaped quote); không dùng physical line count.
- [ ] Với JSONL, kiểm mỗi JSON object, duplicate keys/schema và blank-line policy.
- [ ] Với Parquet/Avro, kiểm footer/row groups/schema compatibility và đọc data ở mức cần thiết.
- [ ] Ghi rõ cách xử lý file rỗng, kỳ expected=0, record count mismatch và source đến muộn.
- [ ] Phát hiện **missing, unexpected, duplicate/conflicting file versions** từ expected/observed sets.
- [ ] Đảm bảo mỗi expected file bắt buộc có đúng một eligible verified version tại cutoff.
- [ ] Đối soát per-file expected vs parsed logical rows, trailer counts nếu áp dụng.
- [ ] Đối soát source captured = accepted + quarantined + pending trên **distinct record versions**.
- [ ] Theo dõi source manifest coverage trước khi kết luận file-level/record-level DQ; không giấu raw parse failures.
- [ ] Không cho file integrity/structure PASS tự động bù trừ record-level hoặc batch-level DQ FAIL.
- [ ] Cần output `INDETERMINATE` khi một gate bắt buộc không chạy, timeout hoặc thiếu reference.
- [ ] Phân biệt byte integrity, serialization validity, data accuracy và timeliness; chúng không đồng nghĩa.
- [ ] Lưu expected vs actual counts/versions/hash, source refs, rule versions, evidence, as-of và run IDs.
- [ ] Giữ **historical evaluation** tại SLA deadline kể cả khi backfill sau đó thành công.
- [ ] Có **idempotent delivery/checkpoint/outbox**, conflict detection và run/snapshot revisions khi retry.
- [ ] Khi nhận correction, chạy lại toàn bộ affected file/batch gates và gắn supersession, không sửa đè kết quả cũ.
- [ ] Nếu partial release được phép, ghi `PROVISIONAL`, scope bị thiếu và giới hạn downstream; nếu không, chặn.
- [ ] Tách trạng thái `READY_FOR_RELEASE_APPROVAL` khỏi `PUBLISHED`.
- [ ] Giám sát coverage, missing/extra/conflicting files, checksum/parser failures, record gaps và lateness theo source.
- [ ] Thêm cảnh báo cho **evaluator failures**, source manifest errors và evidence retention gaps.
- [ ] Không log raw/PII trong alerts; dùng evidence refs có phân quyền và audit.
- [ ] Chứng minh checksum/size từ bytes thật, không chỉ so các chuỗi metadata chưa xác thực.
- [ ] Test cả SQL/Java, edge cases, replay, mutable-file race, delayed arrivals và schema changes.

## 25. Ghi nhớ

**Kiểm soát theo lô có nhiều tầng: danh sách kỳ vọng → tệp được nhận → bytes và phiên bản tệp → cấu trúc và logical records → đối soát toàn batch → quyền phát hành.** Một file parse được chưa bảo đảm nó đúng version; đủ ba file chưa bảo đảm số dòng hoặc nội dung đủ; và một lô “đã nạp hết phần có sẵn” không có nghĩa đã đủ tất cả nguồn kỳ vọng.

Trong **DATA_QUALITY**, hãy lấy **manifest có thẩm quyền và cutoff** làm nền, tách **MISSING**, **FAILED**, **NOT_READY** với **PASS**, kiểm checksum/encoding/schema/record count bằng bằng chứng, và ghi lịch sử khi nguồn đến muộn hoặc được sửa. PostgreSQL giúp đối chiếu expected với observed và tính coverage theo grain đúng; Java giúp xác minh bytes, UTF-8 và cấu trúc CSV; còn **source provenance, idempotency, reconciliation, giám sát và chính sách phát hành** quyết định liệu một batch có thực sự đáng tin để sử dụng hay chưa.






