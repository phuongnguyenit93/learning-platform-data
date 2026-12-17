# Đo truy vấn và khối lượng dữ liệu trước khi đổi cấu trúc lưu

**Chương:** Đo hiệu năng  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình với ViewModel và luồng dữ liệu; lưu trữ bằng Room; đồng bộ offline-first với WorkManager; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
**Mục tiêu cụ thể:** Xây dựng **baseline có thể lặp lại** về chi phí truy vấn và dung lượng dữ liệu trước khi đổi cấu trúc lưu trữ; chọn giải pháp bằng chứng thay vì cảm tính; kiểm chứng không mất dữ liệu và không làm chậm hành vi cốt lõi.

> **Quy tắc:** Trước khi tách bảng, thêm chỉ mục, đổi kiểu trường, chuyển BLOB sang file hay refactor Room schema, hãy đo **khối lượng dữ liệu thật sự phải xử lý**, **độ trễ truy vấn**, **chi phí đọc/ghi**, **tình trạng query plan** và **dung lượng DB + WAL + tệp liên quan** trên một workload đại diện. Sau thay đổi, lặp lại **đúng kịch bản, dữ liệu, thiết bị và chính sách cache** để biết cải tiến là thật hay chỉ do môi trường.

Ví dụ xuyên suốt là **“Sổ tay học Android”**: người dùng xem danh sách ghi chú trong Compose, ViewModel nhận `Flow` từ Room; lưu/sửa draft khi offline; WorkManager đồng bộ outbox qua HTTPS khi có mạng. Một phiên bản ứng dụng đang chậm khi mở màn hình **Chưa đọc** với nhiều note. Đội phát triển đề xuất thay schema; bài học sẽ tìm ra **điều cần đo trước**, cách kiểm kết quả và thời điểm chỉ cần đổi SQL/index thay vì migration lớn.

Tất cả account, số dòng, kích cỡ, mốc thời gian và kết quả benchmark nêu trong bài là **dữ kiện giả lập dành cho học tập** nếu không ghi rõ khác. Chúng **không** phải kết quả đã đo trong repository hay thiết bị của người dùng. `SPECIAL_NOTE` được giao rỗng, không có yêu cầu học thuật bổ sung.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Đưa ra **câu hỏi hiệu năng có thể đo** thay vì “database này chậm”.
2. Chọn **workload thực tế**: mở danh sách, tìm kiếm, sửa note, lưu draft, thêm attachment, đồng bộ outbox và migrate.
3. Lấy **baseline trước schema change** theo số dòng, độ chọn lọc, kích cỡ body/attachment, tỷ lệ read/unread và tỷ lệ outbox pending.
4. Phân biệt **kích cỡ dữ liệu logic** trong cột, **dung lượng DB file**, **WAL/SHM**, **attachment files** và **tổng dung lượng app**.
5. Đọc `PRAGMA page_size`, `page_count`, `freelist_count`, `journal_mode` mà không nhầm chúng với tổng bộ nhớ của ứng dụng.
6. Dùng `SELECT COUNT(*)`, `SUM(LENGTH(CAST(body AS BLOB)))` và truy vấn phân phối để nắm khối lượng thực.
7. Sử dụng `EXPLAIN QUERY PLAN` để nhận diện `SCAN`, `SEARCH USING INDEX`, `COVERING INDEX`, `USE TEMP B-TREE`.
8. Biết rằng query plan là **gợi ý cách thực thi**, không phải số đo thời gian hoặc bảo đảm index luôn tốt hơn.
9. Đo một truy vấn bằng `SystemClock.elapsedRealtimeNanos`/`measureNanoTime` đúng phạm vi và tách setup khỏi phép đo.
10. Dùng AndroidX `BenchmarkRule.measureRepeated` trên thiết bị khi cần microbenchmark đáng tin cậy.
11. Biết cách xác định median/p95, số mẫu, jitter, warm/cold cache và cấu hình build/device.
12. Đo cả **query + cursor materialization + mapping** nếu người dùng thực sự chờ tới UI state.
13. Hiểu vì sao `SELECT *`, `OFFSET` lớn, thiếu `LIMIT`, sort và per-row queries có thể làm tăng latency.
14. Đánh giá index theo **read benefit**, **write overhead**, **dung lượng tăng** và tính tương thích migration.
15. Phân biệt tối ưu query, projection, index, Paging với đổi schema và chuyển attachment sang filesystem.
16. Kiểm tra Room `Flow` invalidation, emission và tác động lên Compose khi bảng thay đổi.
17. Đánh giá chi phí transaction, insert/update, delete/tombstone, FTS và đồng bộ WorkManager.
18. Thiết kế **thử nghiệm trước/sau có dữ liệu giống nhau** và tách cold-start/end-to-end khỏi microbenchmark.
19. Bảo vệ note/account/outbox trước migration; không dùng destructive fallback cho dữ liệu người dùng để “tăng tốc”.
20. Xây dựng ma trận test trên dataset nhỏ, trung bình, lớn và phân phối lệch, có thiết bị và phiên bản OS rõ.
21. Biết giới hạn của Database Inspector, Room QueryCallback, Query Plan và filesystem measurements.
22. Viết báo cáo quyết định `GIỮ / THÊM INDEX / SỬA QUERY / PAGING / MIGRATE` dựa trên bằng chứng.
23. Không đưa nội dung ghi chú, token, đường dẫn private, vị trí hoặc dữ liệu tài khoản thật vào benchmark/log.
24. Phân biệt thời gian phần mềm/SQLite với **I/O, flash, nhiệt, bộ nhớ và scheduling** của thiết bị.

**Điều kiện tiên quyết:** Kotlin, Room `@Entity`/`@Dao`/`Flow`, SQLite SQL cơ bản, Jetpack Compose/ViewModel, JUnit instrumentation và khả năng kiểm tra Database Inspector. Không cần chạy Gradle hay mở code dự án thật trong bài học này.

## 2. Đặt câu hỏi đúng trước khi sửa schema

### 2.1. Vấn đề sản phẩm không tự chỉ ra nguyên nhân SQL

Người dùng nói: “Màn hình Chưa đọc mở quá chậm khi có nhiều ghi chú.”

Các nguyên nhân có thể khác nhau:
- Query SQLite quét quá nhiều bản ghi.
- Query trả cột `body` vài MB dù màn list chỉ cần `title`.
- `ORDER BY` tạo temporary B-tree vì không có index phù hợp.
- Query dùng `OFFSET 20000` và phải bỏ qua nhiều rows.
- ViewModel tạo lại/`collect` nhiều lần hoặc một DAO `Flow` bị invalidated sau mọi update.
- Mapping list lớn thành UI state/Compose hiển thị quá nhiều items.
- Room mở database/migrate lần đầu; đây là **cold path**, không giống warm query.
- Main thread bị chặn bởi CPU/serialization, image decode hoặc logic khác.
- WorkManager sync outbox đang cạnh tranh I/O với thao tác đọc.
- Thiết bị thiếu RAM, flash chậm hoặc đang thermal throttling.

**Không chọn “tách bảng Notes thành 5 bảng” chỉ vì màn hình chậm.** Đầu tiên định nghĩa **đường đi người dùng** và đo từng chặng.

### 2.2. Một pipeline có thể đo

```text
User chạm tab "Chưa đọc"
       |
       v
Compose event / Navigation
       |
       v
ViewModel -> Repository
       |
       +---- Room DAO query SQL --------------+
       |                                       |
       |                                  SQLite planner
       |                                       |
       |                               Read table/index pages
       |                                       |
       +<--- Cursor/result mapping ------------+
       |
       v
StateFlow emits UI state
       |
       v
Compose collectAsStateWithLifecycle
       |
       v
LazyColumn hiển thị trang dữ liệu
       |
       v
User thấy note đầu tiên / UI sẵn sàng cuộn

Nền song song: Room outbox <-> WorkManager <-> HTTPS sync
```

**Ba mức độ đo khác nhau**:
1. **SQL engine**: query plan, cursor traversal, số rows/bytes.
2. **Repository/Room**: call DAO, materialize, map Flow, transaction.
3. **User-visible**: thao tác đến frame UI/scroll phản hồi; có thể cần Macrobenchmark/Perfetto.

Nếu chỉ benchmark SQL, không thể tuyên bố startup hay Compose jank đã giảm cùng tỷ lệ.

### 2.3. Một hypothesis có thể bác bỏ

Ví dụ:

> H1: `SELECT * FROM notes WHERE accountId=? AND isRead=0 ORDER BY updatedAtMs DESC LIMIT 50` đang đọc body không cần thiết và scan/sort nhiều rows. Query projection + index kết hợp sẽ giảm p95 của **warm list query** trên fixture lớn mà không đổi kết quả.

Không phải mọi index đều được SQLite dùng trong mọi phân phối. H1 chỉ đúng nếu cả query plan và benchmark sau thay đổi hỗ trợ.

## 3. Dữ kiện cho phép đo minh họa

### 3.1. Dataset cố định, các nhóm không cộng trùng

| Hạng mục | Dữ kiện giả định |
| --- | ---: |
| Tài khoản A | 48.000 ghi chú |
| Tài khoản B | 12.000 ghi chú |
| **Tổng ghi chú** | **60.000** |
| A chưa đọc | 12.000 |
| A đã đọc | 36.000 |
| B chưa đọc | 3.000 |
| B đã đọc | 9.000 |
| **Tổng chưa đọc** | **15.000** |
| Attachment metadata | 3.000 bản ghi |
| Attachment payload | Lưu **ngoài SQLite** trong app-private files, kích cỡ giả lập 256 KiB mỗi tệp |
| Outbox entries | 8.000 `ACKED`, 2.000 `PENDING` (tổng 10.000) |
| Ngày cập nhật | Trải đều và có cụm ghi chú mới; cần phân phối gần user thực |
| Query trang đầu | `accountId=A`, `isRead=0`, sắp mới nhất, `LIMIT 50` |
| UI | Compose `LazyColumn` hiện preview chỉ cần ID, title, updatedAt |
| Dữ liệu body text (tổng) | 180.000.000 bytes UTF-8 từ phép tính fixture (`SUM(LENGTH(CAST(body AS BLOB)))`) |
| Database chính tại snapshot giả định | 240 MiB |
| WAL tại snapshot giả định | 16 MiB |
| SHM tại snapshot giả định | 32 KiB |
| Độ trễ query baseline | Cung cấp riêng ở mục số liệu sau, **không phải đo thực** |

**Phân biệt:** “Attachment metadata 3.000 bản ghi” **không** phải 3.000 ghi chú mới; một note có thể có 0 hoặc nhiều attachment. Outbox 10.000 entries thuộc bảng riêng, không cộng vào số note. Số liệu thân note 180.000.000 bytes là **tổng byte**, không phải median, vì median × số hàng thường không bằng tổng.

### 3.2. Kích thước attachment ví dụ

```text
3.000 files × 256 KiB/file = 768.000 KiB
                               = 750 MiB

Database chính           = 240 MiB
WAL tại thời điểm chụp    = 16 MiB
SHM tại thời điểm chụp    = 32 KiB = 0,03125 MiB
Attachment files          = 750 MiB

Tổng quan sát của riêng các hạng mục trên
                         = 1.006,03125 MiB

Chưa bao gồm cache, backup staging, thumbnails,
journal ngoài snapshot, tệp khác hoặc filesystem overhead.
```

**Quan trọng:** `page_count × page_size` xấp xỉ kích cỡ **file chính** theo page layout, **không** cộng được WAL/attachment. Ngược lại, lấy `File.length(db) + File.length(-wal) + File.length(attachments)` đo **snapshot physical files**, không chỉ phần dữ liệu logic đang dùng.

### 3.3. Không lấy P50 của body làm phép nhân ra tổng

Ví dụ phân phối body:
- 45.000 note ngắn;
- 12.000 note trung bình;
- 3.000 note rất dài.

Nếu median body 2 KiB nhưng các note dài chứa hàng chục KiB, `60.000 × 2 KiB` sẽ **đánh giá thấp tổng payload**. Đo cả tổng bytes, max, p50/p95 và phân phối histogram; payload thường lệch mạnh (*long tail*).

### 3.4. Định nghĩa các kịch bản workload

| Ký hiệu | Công việc | Input chính | Metric cần đo |
| --- | --- | --- | --- |
| Q1 | Danh sách unread A, trang đầu | A, `isRead=0`, `LIMIT 50` | Warm query latency, rows/bytes |
| Q2 | Mở chi tiết N01 | A + noteId | Lookup latency, body bytes |
| Q3 | Tìm note theo từ khóa | A + query | Search latency, output bounded |
| Q4 | Tải trang tiếp theo | cursor `updatedAtMs, noteId` | Latency theo độ sâu |
| W1 | Cập nhật body/draft | A/N01 + body | Write latency, WAL growth |
| W2 | Insert 1.000 note mới | batch transaction | Throughput, index/write overhead |
| W3 | 2.000 pending outbox | bounded batch | Worker query latency, lock contention |
| S1 | Snapshot storage | DB/WAL/SHM/files | MiB, page count, free pages |
| M1 | Nâng schema version | DB lớn đại diện | Migration time, data integrity |
| UX1 | Từ chạm tới list hiển thị | Compose/Navigation/Room | UI latency, frames/jank |

**Không trộn Q1 và UX1 vào một metric.** Chúng cùng liên quan user journey nhưng đo các boundaries khác nhau.

## 4. Lập kế hoạch đo trước/sau

### 4.1. Một baseline có thể tái tạo phải lưu metadata

Ghi lại:
- build variant và Git SHA/schema version đang đo;
- Room/SQLite library version, Android API level, model/ABI/RAM;
- nguồn database fixture và seed (không kèm dữ liệu thật);
- row count và phân phối `accountId`/`isRead`/`updatedAtMs`;
- SQL query text (có placeholders, không ghi values cá nhân);
- cache policy (warm/cold), journal mode và data source;
- các tác vụ nền có bật hay không (WorkManager sync, indexing);
- nguồn cấp điện, nhiệt độ/thermal status khi có thể, pin saver, network;
- tập thống kê (số lần chạy, median/p95/min/max, spread);
- storage snapshot DB/WAL/SHM/file metadata và thời điểm chụp.

**Đánh giá không công bằng:** baseline đo trên emulator debug có Database Inspector bật, candidate đo trên điện thoại Release-like sau khi warm caches. Kết quả khác nhau không đủ chứng minh schema mới nhanh hơn.

### 4.2. Mẫu biên bản trước khi thay schema

```text
Feature: Notes / unread first page
Build: old-schema-v1 / candidate-schema-v2
Device: TEST_DEVICE_01 (model/API to be recorded)
Account: A / 48,000 notes / 12,000 unread
SQL: SELECT noteId,title,updatedAtMs ...
Result: 50 rows ordered stable
Journal: WAL (check actual status)
Warmup: method documented
Runs: 30 measured repetitions after warmup
Metrics: median_ms / p95_ms / max_ms / returned_bytes
Storage: db_bytes / wal_bytes / shm_bytes / files_bytes
Plan: EXPLAIN QUERY PLAN (store sanitized detail)
Correctness: note IDs/order/filter equal
Decision: keep/query/index/schema/further investigation
```

“30 lần” là **ví dụ chiến lược thu mẫu**, không phải ngưỡng thống kê bắt buộc; `BenchmarkRule` có cơ chế đo và sampling của nó. Cần phân biệt các chạy liên tiếp trên cùng DB với các trial độc lập trước/sau.

### 4.3. Định nghĩa cold/warm

- **Warm query:** DB đã mở, SQLite statement/page caches có thể đã sẵn; phù hợp list refresh khi app đang chạy.
- **Cold DB open:** mở database lần đầu kể từ launch/process, có thể gồm verify schema, migrations, WAL recovery.
- **Cold storage cache:** rất khó bảo đảm “xoá sạch OS page cache” trên thiết bị tiêu dùng không root; kill process **không đồng nghĩa** xoá page cache của kernel.
- **First run after migration:** có chi phí đổi schema không xuất hiện trong Q1 warm.
- **Background contention:** sync outbox/attachment download có thể ảnh hưởng tail latency dù median warm query thấp.

Nêu rõ điều kiện nào đo được trong test harness; đừng quảng cáo “cold cache tuyệt đối” khi chỉ restart Activity.

## 5. Query nào đang làm ứng dụng chậm?

### 5.1. Ví dụ SQL thường gặp

```sql
-- Query A: dễ có chi phí cao khi bảng lớn
SELECT *
FROM notes
WHERE accountId = 'A'
  AND isRead = 0
ORDER BY updatedAtMs DESC
LIMIT 50;
```

Vấn đề tiềm ẩn:
- `SELECT *` trả cả `body`/sync metadata dù danh sách chỉ cần ID/title/time.
- Nếu thiếu index phù hợp, SQLite có thể scan nhiều row và tạo sort.
- `ORDER BY updatedAtMs` không đủ deterministic khi nhiều note cùng timestamp; thêm `noteId` làm tie-breaker.
- Nếu tính năng list dùng Paging, cần hợp đồng sort stable và đúng page semantics.

### 5.2. Query projection đúng nhu cầu màn list

```sql
SELECT noteId, title, updatedAtMs
FROM notes
WHERE accountId = ?
  AND isRead = 0
ORDER BY updatedAtMs DESC, noteId DESC
LIMIT ?;
```

Đây là câu truy vấn **đề xuất để thử nghiệm**. Chỉ projection có thể giảm dữ liệu đưa sang Cursor/Room, không tự đảm bảo planner tránh scan/sort. Phải đo.

### 5.3. Đặt câu hỏi kết quả logic trước tốc độ

- Câu query có trả đúng 50 rows không?
- Từng row có `accountId=A` không?
- Từng row có `isRead=0` không?
- Có note bị xóa logic/tombstone cần loại trừ không?
- Có thứ tự ổn định khi `updatedAtMs` bằng nhau không?
- Nếu note vừa được update trong lúc Paging, keyset/cursor có áp dụng policy nhất quán không?

**Một query nhanh nhưng trả nhầm note B hoặc hiện note đã xóa là regression, không phải tối ưu thành công.**

### 5.4. Đếm không thể thay đo thời gian

`SELECT COUNT(*)` biết volume; `EXPLAIN QUERY PLAN` biết kế hoạch; duration biết latency. Không suy từ `COUNT=12.000` rằng query chắc mất 120 ms. Index, storage cache, page locality, row width và thiết bị làm thay đổi chi phí.

## 6. Dùng SQL để khảo sát khối lượng dữ liệu

### 6.1. Số dòng theo tài khoản và trạng thái

```sql
-- Tổng số note.
SELECT COUNT(*) AS note_count
FROM notes;

-- Phân phối theo account và unread.
SELECT accountId, isRead, COUNT(*) AS row_count
FROM notes
GROUP BY accountId, isRead
ORDER BY accountId, isRead;

-- Tổng outbox theo trạng thái.
SELECT state, COUNT(*) AS row_count
FROM outbox
GROUP BY state
ORDER BY state;

-- Tổng số attachment metadata.
SELECT COUNT(*) AS attachment_rows
FROM attachments;
```

**Không** chạy queries này tràn lan trong startup cho mỗi user session; chúng phục vụ **snapshot profiling** trong môi trường test có dữ liệu đại diện, không phải UI production.

### 6.2. Tổng bytes cột text và giới hạn

```sql
SELECT
    COUNT(*) AS note_count,
    COALESCE(
        SUM(LENGTH(CAST(body AS BLOB))), 0
    ) AS utf8_body_bytes,
    MAX(LENGTH(CAST(body AS BLOB))) AS max_body_bytes
FROM notes;
```

- `LENGTH(body)` với TEXT thường là số **ký tự**, không trực tiếp là số byte UTF-8.
- `LENGTH(CAST(body AS BLOB))` cho số byte của biểu diễn blob theo encoding SQLite đang lưu, phù hợp khi fixture dùng UTF-8; nếu DB dùng encoding khác, cần ghi rõ.
- Đây là **payload cột logic**, không phải file size vì còn page/header/index/free pages/overflow pages.
- Với bảng lớn và BLOB payload, phép tổng này có thể yêu cầu đọc nhiều dữ liệu, bản thân profiling query tốn thời gian/I/O; **không chạy trong production hot path**.
- Nếu body có thể null, `SUM` bỏ qua null; dùng `COALESCE` để không nhận null với tập rỗng.

### 6.3. Nhóm kích thước body để thấy đuôi dài

```sql
SELECT
    CASE
        WHEN LENGTH(CAST(body AS BLOB)) < 1024
            THEN 'under_1_kib'
        WHEN LENGTH(CAST(body AS BLOB)) < 8192
            THEN '1_to_8_kib'
        WHEN LENGTH(CAST(body AS BLOB)) < 65536
            THEN '8_to_64_kib'
        ELSE '64_kib_or_more'
    END AS size_bucket,
    COUNT(*) AS rows_in_bucket
FROM notes
GROUP BY size_bucket
ORDER BY size_bucket;
```

Đây là phân phối buckets, chưa phải percentile chính xác. Với dữ liệu ứng dụng thật, có thể xuất **kích thước đã tổng hợp**, không xuất body/note title; cần xin phép và đảm bảo môi trường đo tuân thủ quyền riêng tư.

### 6.4. Query fan-out và N+1

Nếu list 50 note cần hiển thị `attachmentCount` và app chạy thêm một query cho từng note, tổng là **1 + 50 = 51 queries**. Cân nhắc:
- Một truy vấn aggregate `GROUP BY noteId` hoặc subquery theo tập 50 IDs;
- Lưu summary field chỉ nếu chứng minh được lợi ích lớn hơn chi phí write/consistency;
- Quan sát Room Flow invalidation khi join nhiều tables;
- Đảm bảo accountId trong join và group key.

Không tạo cột `attachmentCount` được “cache” vào note mà không có cơ chế cập nhật đúng khi user thêm/xóa attachment.

## 7. Snapshot dung lượng SQLite và dữ liệu liên quan

### 7.1. Ba PRAGMA an toàn để đọc

```sql
PRAGMA page_size;
PRAGMA page_count;
PRAGMA freelist_count;
PRAGMA journal_mode;
```

- `page_size`: bytes cho mỗi database page.
- `page_count`: số trang của database chính theo trạng thái SQLite connection.
- `freelist_count`: số trang hiện nằm trên freelist và có thể tái sử dụng bên trong DB.
- `journal_mode`: chế độ journal, ví dụ `wal` hoặc `delete`.

Một phép ước lượng:
```text
main_database_bytes ≈ page_size × page_count
freelist_bytes      ≈ page_size × freelist_count

Nếu page_size = 4096 bytes, page_count = 61.440 pages:
main_database_bytes ≈ 251.658.240 bytes = 240 MiB

Nếu freelist_count = 2.048 pages:
freelist_bytes ≈ 8.388.608 bytes = 8 MiB
```

**Không trừ 8 MiB rồi gọi phần còn lại “payload thực”.** Các trang không nằm trên freelist vẫn chứa table, index, B-tree structure, metadata, free cells bên trong page hoặc overflow; `freelist_count` chỉ cho thấy một phần cơ hội tái sử dụng.

### 7.2. WAL/SHM không nằm trong page_count

Với chế độ WAL:
- `database.db` là file chính.
- `database.db-wal` chứa WAL frames; nó có thể phát triển khi ghi và phụ thuộc checkpoint/readers.
- `database.db-shm` chứa shared-memory WAL index; không phải lưu trữ note payload độc lập.
- Attachment file ngoài DB nằm ở thư mục khác.

Kích cỡ WAL tại một thời điểm **không phải bytes dữ liệu chưa đồng bộ server**. WAL liên quan SQLite transaction journaling, khác hoàn toàn **Room outbox** dùng để đồng bộ HTTP.

### 7.3. Đếm file bytes trong môi trường test

```kotlin
package com.example.notes.perf

import java.io.File

data class SqliteFilesSnapshot(
    val mainBytes: Long,
    val walBytes: Long,
    val shmBytes: Long
) {
    val totalBytes: Long
        get() = mainBytes + walBytes + shmBytes
}

fun snapshotSqliteFiles(main: File): SqliteFilesSnapshot {
    fun lengthOrZero(file: File): Long =
        if (file.isFile) file.length() else 0L

    return SqliteFilesSnapshot(
        mainBytes = lengthOrZero(main),
        walBytes = lengthOrZero(File(main.path + "-wal")),
        shmBytes = lengthOrZero(File(main.path + "-shm"))
    )
}
```

Với Room, `context.getDatabasePath("notebook.db")` là đường dẫn app-private. Dùng ở **test process** sau khi database/fixture đã được tạo, chỉ đo metadata. `File.length()` có thể thấy giá trị thay đổi khi transaction/checkpoint đồng thời đang chạy; khi so sánh trước/sau, ghi thời điểm, quiescence policy và trạng thái mở DB. **Không** xóa/di chuyển/đổi tên WAL/SHM khi database đang mở.

### 7.4. Attachments: payload và metadata là hai chỗ khác nhau

Nếu file ảnh/audio lưu vào `filesDir/attachments`:
- SQLite giữ `attachmentId`, `noteId`, `mimeType`, `relativePath`, `byteSize`, `syncState`.
- Filesystem chứa bytes thật; không suy tổng payload từ `COUNT(*)` metadata.
- Tổng metadata `SUM(byteSize)` có thể khác tổng file `File.length` nếu file bị thiếu, trùng metadata, bị nén hoặc chưa commit.
- Cache thumbnails có thể có thêm kích thước; cần đo riêng.
- External content URI từ Photo Picker không thuộc database file hoặc app-private attachment folder, và có permission/lifecycle khác.

Nếu cân nhắc chuyển BLOB ra file, phải đánh giá **atomicity, cleanup/orphan, backup/restore, mã hóa và quyền truy cập**, không chỉ so hai con số MB.

### 7.5. Không lạm dụng WAL checkpoint/VACUUM khi đo

`PRAGMA wal_checkpoint` và `VACUUM` thay đổi trạng thái/dung lượng, có thể tốn I/O và ảnh hưởng người đang đọc. **Không** chạy chúng trên database production chỉ để đẹp số đo. Nếu muốn đo “sau checkpoint/VACUUM”, dùng **bản sao test có backup an toàn**, ghi thao tác đó là một **kịch bản khác**, không lẫn snapshot tự nhiên.

### 7.6. Bộ đơn vị phải nhất quán

- `1 KiB = 1.024 bytes`; `1 MiB = 1.048.576 bytes`.
- `1 kB = 1.000 bytes`; `1 MB = 1.000.000 bytes`.
- “240 MiB” khác “240 MB”; không ghi chung “MB” rồi tính bằng 1.048.576.
- Với Android `File.length()`, đơn vị là **bytes**. Chuyển sang MiB khi báo cáo.

## 8. Dùng EXPLAIN QUERY PLAN để thấy SQLite định thực thi ra sao

### 8.1. Query plan không phải số đo milliseconds

Câu lệnh:

```sql
EXPLAIN QUERY PLAN
SELECT noteId, title, updatedAtMs
FROM notes
WHERE accountId = 'A'
  AND isRead = 0
ORDER BY updatedAtMs DESC, noteId DESC
LIMIT 50;
```

cho biết SQLite dự kiến dùng scan hay index, có cần sort tạm không. **Nó không tự chạy toàn bộ truy vấn để đo latency** và có thể thay đổi theo SQLite version, schema/stats, data distribution và biểu thức SQL.

Một kết quả **có thể** thấy trên schema thiếu index:

```text
SCAN notes
USE TEMP B-TREE FOR ORDER BY
```

Sau khi tạo index phù hợp, kết quả **có thể** là:

```text
SEARCH notes USING INDEX idx_notes_account_unread_recent
```

Đây là **kết quả minh họa**, không phải output được chụp từ thiết bị. SQLite documentation nói định dạng `EXPLAIN QUERY PLAN` chỉ dành cho debug và có thể thay đổi, **không parse detail text làm hợp đồng ổn định trong production**.

### 8.2. Các tín hiệu cần hiểu

| Tín hiệu | Ý nghĩa thường gặp | Không nên kết luận quá mức |
| --- | --- | --- |
| `SCAN notes` | Đọc qua nhiều/all rows hoặc quét index có kế hoạch | Luôn chậm; bảng nhỏ scan có thể tối ưu |
| `SEARCH notes USING INDEX ...` | Sử dụng index để thu hẹp/tìm rows | Query chắc chắn nhanh hơn mọi baseline |
| `SEARCH ... USING COVERING INDEX ...` | Cột cần trả đều được lấy qua index trong kế hoạch | Index miễn phí về write/storage |
| `USE TEMP B-TREE FOR ORDER BY` | SQLite cần cấu trúc sort tạm | Có thể luôn loại bỏ dễ dàng |
| `USING AUTOMATIC INDEX` | Planner có thể tạo index tạm trong một số truy vấn/join | Đây là index bền có trong schema |
| `SCAN ... USING INDEX` | Quét theo thứ tự index | Giống hệt `SEARCH` có predicate chọn lọc |

**Đặc biệt:** `SEARCH USING INDEX` có thể vẫn phải tra bảng để lấy cột `title` chưa nằm trong index. Thêm `title` vào index để thành covering có thể giảm lookup nhưng lại tăng kích thước index và chi phí mỗi lần sửa title; chỉ cân nhắc sau khi đo.

### 8.3. Tại sao một composite index có thể giúp Q1

Query:
```sql
SELECT noteId, title, updatedAtMs
FROM notes
WHERE accountId = ?
  AND isRead = 0
ORDER BY updatedAtMs DESC, noteId DESC
LIMIT 50;
```

Index candidate:

```sql
CREATE INDEX idx_notes_account_unread_recent
ON notes(
    accountId ASC,
    isRead ASC,
    updatedAtMs DESC,
    noteId DESC
);
```

Lập luận:
1. `accountId = ?` là equality filter đầu.
2. `isRead = 0` là equality filter tiếp.
3. `updatedAtMs DESC, noteId DESC` khớp thứ tự list và tie-breaker.
4. `LIMIT 50` cho planner cơ hội dừng sau số rows phù hợp, nếu điều kiện/filter/index cho phép.
5. Query chỉ đọc `noteId,title,updatedAtMs` thay vì cột `body` dài.

**Không phải một định lý đúng với mọi query:** SQLite planner có thể chọn kế hoạch khác nếu stats/data khác; index có thể làm write chậm và tăng file size. Hãy so EXPLAIN lẫn đo thời gian **trên cả dữ liệu nhỏ và lớn**.

### 8.4. Kiểm tra index thực sự tồn tại

```sql
PRAGMA index_list('notes');

-- Tên index đã biết, kiểm những cột thuộc key:
PRAGMA index_info('idx_notes_account_unread_recent');

-- Kiểm tra metadata chi tiết hơn khi cần:
PRAGMA index_xinfo('idx_notes_account_unread_recent');
```

`index_list` còn hiển thị index tạo vì PRIMARY KEY/UNIQUE. Đừng tạo một index trùng chức năng với index có sẵn chỉ vì tên khác; kiểm tra thứ tự cột, collation, sort order và workload. Index cho `(accountId, noteId)` phục vụ point lookup chưa chắc thay index cho `(accountId,isRead,updatedAtMs)`.

### 8.5. Đọc plan cho Q2 (chi tiết) và W3 (outbox)

**Q2** nên lookup theo primary key/unique key:

```sql
EXPLAIN QUERY PLAN
SELECT body, title, updatedAtMs
FROM notes
WHERE accountId = 'A'
  AND noteId = 'N01'
LIMIT 1;
```

Nếu schema có composite primary key, planner thường có thể dùng primary-key index. Nếu body rất lớn, index vẫn không thay chi phí tải body cần cho Detail; đừng thêm body dài vào index để “cover” không cần thiết.

**W3**:

```sql
EXPLAIN QUERY PLAN
SELECT operationId, noteId, payloadType
FROM outbox
WHERE accountId = 'A' AND state = 'PENDING'
ORDER BY createdAtMs ASC, operationId ASC
LIMIT 100;
```

Có thể cần index riêng `(accountId,state,createdAtMs,operationId)` nếu đo chứng minh Worker scan/sort. Không dùng index Notes để suy Worker query sẽ nhanh, vì chúng truy vấn **bảng khác**.

### 8.6. Tránh đánh tráo truy vấn khi so trước/sau

Để kiểm hiệu quả **index riêng**, dùng **cùng query text, projection, predicate, LIMIT, data, device** trước và sau index. Nếu đồng thời đổi `SELECT *` thành projection và thêm index, kết quả phản ánh **hai thay đổi**; muốn biết đóng góp từng phần, đo thành thí nghiệm riêng:
1. V1: query cũ + schema cũ.
2. V1b: query projection + schema cũ.
3. V2: query projection + index candidate.
4. V3: nếu vẫn chưa đạt ngân sách, khảo sát thay schema.

## 9. Công cụ quan sát: Database Inspector, query callback và trace

### 9.1. Android Studio Database Inspector

Database Inspector có thể:
- xem schema, bảng và rows của một database ứng dụng **đang chạy**;
- thực thi SQL và kiểm kết quả;
- chạy truy vấn từ DAO và khảo sát sự thay đổi khi app cập nhật;
- giúp xác minh count/index/sort trong debug.

**Giới hạn thực tế:** Tài liệu Android Studio nêu Database Inspector cho SQLite platform database trên **API 26+** và không hỗ trợ mọi SQLite implementation được bundle tùy chọn. Công cụ có thể khiến thiết bị/app chạy dưới debugger/debug build, thêm overhead; **không dùng số ms trong Inspector làm benchmark release cuối**.

### 9.2. QueryCallback của Room không phải “query duration profiler”

RoomDatabase.Builder có `setQueryCallback` (signature có thể là `QueryCallback + Executor` hoặc `CoroutineContext + QueryCallback` tùy phiên bản), giúp biết câu SQL đã được thực thi. Chạy callback có **overhead** và dễ lộ bind args.

Snippet **debug-only**, cần ghép vào Builder thật theo version đang dùng:

```kotlin
// Ví dụ với RoomDatabase.Builder và Executor overload.
// Chỉ bật ở debug/test; không log giá trị bind của ghi chú.
if (BuildConfig.DEBUG) {
    builder.setQueryCallback(
        { sql, _ ->
            // Chỉ phân loại truy vấn, tránh raw SQL có literal
            // và tuyệt đối không in bind args chứa dữ liệu user.
            val category = when {
                sql.contains("FROM notes", ignoreCase = true) ->
                    "NOTES"
                sql.contains("FROM outbox", ignoreCase = true) ->
                    "OUTBOX"
                else -> "OTHER"
            }
            Log.d("RoomQueryType", category)
        },
        java.util.concurrent.Executor { runnable ->
            runnable.run()
        }
    )
}
```

**Hạn chế:**
- `QueryCallback` báo query đã chạy; bản thân callback **không đo chính xác tổng thời gian thực thi, cursor traversal và mapping**.
- Phân loại bằng `contains("FROM notes")` chỉ là ví dụ có thể sai với SQL viết khác; không nên dùng làm analytics hợp đồng.
- Không gọi log/format tốn CPU trong một benchmark vì callback làm lệch số đo.
- Với Room 2.7+ có thêm overload dùng `CoroutineContext`; dùng API phù hợp với version catalog, không mix signatures tùy tiện.
- Việc debug ghi SQL/bindArgs thật trong logs có nguy cơ lộ note content/token, nên chọn tối thiểu.

### 9.3. Trace cho đường đi từ Repository tới Compose

Nếu Q1 microbenchmark tốt nhưng UI vẫn chậm, dùng `android.os.Trace` quanh **đoạn đồng bộ ngắn** như mapping kết quả, rồi xem trong Perfetto/System Trace:

```kotlin
import android.os.Trace

fun <T> tracePreviewMapping(
    block: () -> T
): T {
    Trace.beginSection("note-preview-map")
    return try {
        block()
    } finally {
        Trace.endSection()
    }
}
```

**Chú thích quan trọng:** Trace sections Android platform thường được gắn với thread; một suspend coroutine có thể resume trên thread khác. Vì vậy với suspend end-to-end, cần đo bằng clock monotonic quanh `await`/DAO call, đặt trace sections **đúng tại các đoạn đồng bộ ngắn** (hoặc dùng tracing có async events phù hợp). Trace chỉ để phân tích cấu trúc và scheduling, không thay thống kê benchmark.

### 9.4. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ phù hợp | Giới hạn |
| --- | --- | --- |
| Query trả bao nhiêu rows? | SQL `COUNT(*)`/`LIMIT` | Không nói latency |
| Có index/sort tạm không? | `EXPLAIN QUERY PLAN` | Không nói thời gian chính xác |
| File DB có bao nhiêu bytes? | `PRAGMA` + `File.length` | Không nói payload ngoài DB |
| Statement nào được gọi? | Room `setQueryCallback` | Callback có overhead, không tự cho duration |
| SQL query/cursor mất bao lâu trên thiết bị? | Microbenchmark + timing monotonic | Chưa phản ánh UI full journey |
| Từ click tới UI ready thế nào? | Macrobenchmark/Perfetto/UI tracing | Cần xây workload/capture đúng |
| Database đúng owner/rows không? | Room instrumentation tests | Không chứng minh p95 tốt |
| Migration có giữ dữ liệu không? | MigrationTestHelper và fixture đầy đủ | Không thay production rollout validation |

## 10. Đo thời gian bằng clock monotonic, đúng phạm vi

### 10.1. Không dùng wall-clock để benchmark micro path

Sai:
```kotlin
val start = System.currentTimeMillis()
repository.loadNotes()
val elapsed = System.currentTimeMillis() - start
```

`System.currentTimeMillis()` là đồng hồ lịch có thể thay đổi do đồng bộ thời gian người dùng/NTP; độ phân giải không phù hợp nhiều phép đo ngắn. Dùng `SystemClock.elapsedRealtimeNanos()` hoặc `System.nanoTime()`/`measureNanoTime` cho **duration**; vẫn phải kiểm thiết bị/overhead.

### 10.2. Đo suspend DAO call trong Repository

```kotlin
package com.example.notes.perf

import android.os.SystemClock
import kotlinx.coroutines.CancellationException

data class TimedValue<T>(
    val value: T,
    val elapsedNanos: Long
)

suspend fun <T> measureSuspend(
    block: suspend () -> T
): TimedValue<T> {
    val started = SystemClock.elapsedRealtimeNanos()
    val result = try {
        block()
    } catch (cancelled: CancellationException) {
        // Cancellation không phải kết quả thành công.
        throw cancelled
    }
    val elapsed = SystemClock.elapsedRealtimeNanos() - started
    return TimedValue(
        value = result,
        elapsedNanos = elapsed
    )
}
```

Dùng trong coroutine scope thích hợp, ví dụ:

```kotlin
val measured = measureSuspend {
    notesDao.firstUnreadPage(
        accountId = "A",
        limit = 50
    )
}

val latencyMs = measured.elapsedNanos / 1_000_000.0
val rows = measured.value.size
```

**Phạm vi:** Đo “thời gian từ trước đến sau `suspend DAO`”, gồm dispatcher scheduling/wait và mapping Room nếu nằm trong call. Không đo Compose render. Nếu đang dùng TestCoroutineScheduler trong unit test, duration lấy Android `elapsedRealtimeNanos` vẫn là clock thật; **không dùng unit test với fake delay để tuyên bố latency vật lý**.

### 10.3. Tại sao không in log giữa mỗi câu đo?

`Log.d`, format timestamps, debug tooling, stdout và query callback có thể tự tạo overhead; mỗi lần log 50 rows thường còn chậm hơn query cần đo. Lưu samples vào array trong **test build không có PII** rồi xuất summary **sau vòng đo**. Với `BenchmarkRule`, để benchmark library quản lý warmup/measurement và tránh logic setup/logging nằm trong phần được timed.

### 10.4. Đo query + cursor traversal mới đúng “đã đọc”

Với SQLiteDatabase:

```kotlin
fun readPreviewRows(
    db: android.database.sqlite.SQLiteDatabase,
    accountId: String
): Int {
    val sql = """
        SELECT noteId, title, updatedAtMs
        FROM notes
        WHERE accountId = ?
          AND isRead = 0
        ORDER BY updatedAtMs DESC, noteId DESC
        LIMIT 50
    """.trimIndent()

    return db.rawQuery(sql, arrayOf(accountId)).use { cursor ->
        var rowsRead = 0
        while (cursor.moveToNext()) {
            val id = cursor.getString(0)
            val title = cursor.getString(1)
            val whenUpdated = cursor.getLong(2)

            // Trong benchmark thực, consumer phải quan sát
            // dữ liệu cần thiết, không chỉ tạo cursor rồi đóng.
            if (id.isNotEmpty() && title.isNotEmpty()) {
                rowsRead++
            }
            check(whenUpdated >= 0)
        }
        rowsRead
    }
}
```

**Cần phân biệt:** `rawQuery` có thể tạo Cursor trước khi đọc toàn bộ; thời gian tạo cursor **không** bằng thời gian query + materialize rows. Thực thi `moveToNext/get...` trong vùng timed nếu muốn đo “đọc hết 50 rows”.

### 10.5. Tách ba chặng latency

Đặt ký hiệu:
- `Tsql`: chạy SQL + chuyển Cursor/Room model.
- `Tmap`: Repository map model thành UI preview (nếu riêng).
- `Tui`: StateFlow/Compose tới frame UI hữu ích.

Có thể ghi:
```text
T_user_visible = T_queue + T_sql + T_map
               + T_state + T_recompose + T_draw + ...
```

Không cộng p95 riêng của từng thành phần rồi tuyên bố bằng p95 tổng; **percentile của tổng** không bằng **tổng percentiles** trừ những giả định đặc biệt. Để có user-visible p95, đo end-to-end cho mỗi trial.

## 11. Microbenchmark trên thiết bị với BenchmarkRule

### 11.1. Vì sao không chỉ dùng một System.nanoTime quanh một lần query?

Một sample đơn lẻ có thể chịu:
- JIT/class loading, database connection warmup;
- page cache lạnh/nóng;
- GC, CPU scheduler, thermal throttling;
- fsync/flash I/O và read/write concurrency;
- overhead của instrumentation/debugger.

AndroidX Benchmark cung cấp `BenchmarkRule` để thu số đo code path trên Android device, hỗ trợ warmup/repetitions/report. **Không tự chọn số lần benchmark trùng với cơ chế library**, và không chạy dưới debugger nếu muốn so hiệu năng đáng tin.

### 11.2. Thư viện ở module benchmark phù hợp

Ví dụ cấu hình (placeholder):

```kotlin
dependencies {
    androidTestImplementation(
        "androidx.benchmark:benchmark-junit4:<benchmark-version>"
    )
    androidTestImplementation(
        "androidx.test.ext:junit:<androidx-test-version>"
    )
}
```

Trong project thật, dùng version catalog được duy trì; cấu hình benchmark build variant, runner và debuggable settings theo hướng dẫn AndroidX Benchmark. Không thêm dependency này vào APK production chỉ để gọi `BenchmarkRule`.

### 11.3. Benchmark template đo SQL + cursor trên fixture đã seed

```kotlin
package com.example.notes.perf

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.benchmark.junit4.BenchmarkRule
import androidx.benchmark.junit4.measureRepeated
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import java.io.File
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class UnreadFirstPageBenchmark {

    @get:Rule
    val benchmarkRule = BenchmarkRule()

    private lateinit var db: SQLiteDatabase

    @Volatile
    private var observedRows: Int = 0

    @Before
    fun openSeededDatabase() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        // TEST-ONLY fixture, KHÔNG phải database người dùng.
        val file: File =
            context.getDatabasePath("benchmark_notes_v1.db")

        require(file.isFile) {
            "Pre-seed benchmark_notes_v1.db before measuring"
        }

        db = SQLiteDatabase.openDatabase(
            file.absolutePath,
            null,
            SQLiteDatabase.OPEN_READONLY
        )
    }

    @Test
    fun unreadFirstPageWarmSqlCursor() {
        benchmarkRule.measureRepeated {
            // Không seed / tạo index / log ở trong vùng đo.
            observedRows = readPreviewRows(
                db = db,
                accountId = "A"
            )
        }
    }

    @After
    fun closeDatabase() {
        if (::db.isInitialized) db.close()
    }
}
```

**Chú thích tích hợp:**
- Fixture `benchmark_notes_v1.db` phải **được tạo/seeding trước test** trong app-private test context, đúng schema SQL `notes` và đúng dữ kiện 60.000 rows; code cố tình fail rõ nếu fixture thiếu.
- Benchmark này **không tự tạo fixture** và không phải lệnh đã được thực thi trong bài. Seed/tải fixture phải tránh lấy note thật.
- Dùng một test riêng cho candidate v2 với dataset tương đương, index/schema khác theo mục tiêu.
- `@Volatile observedRows` ngăn kết quả hoàn toàn không được quan sát, nhưng vẫn nên assert row count bằng **test correctness độc lập**, không làm assertion/log mỗi lần đo.
- Vùng đo gồm raw query và Cursor traversal, không gồm database open/Room mapping/Compose.
- SQLite mở ở mode read-only nhưng WAL/DB snapshot cần được chuẩn bị **nhất quán**; tuyệt đối không dùng file đang được app production viết vào để benchmark.

### 11.4. Warm/cold và cache không được gộp

`BenchmarkRule` phù hợp microbenchmark repeated code path; số đo thường phản ánh **điều kiện đã warm** sau các lần lặp. Nếu cần “mở database lần đầu” thì phải thiết kế benchmark riêng với reset process/file/open behavior hoặc Macrobenchmark, không đưa `db.openDatabase` vào giữa mỗi iteration rồi coi là OS cold-cache thực sự. Chú thích đúng loại workload trên biểu đồ.

### 11.5. Đọc kết quả, không chỉ xem số nhỏ nhất

Nếu có N samples:
- **median (p50):** mốc giữa của phân phối; bớt nhạy với vài lần bị scheduler chen.
- **p95:** 95% mẫu không vượt mức này theo quy ước tính đã chọn, chú trọng tail latency.
- **max:** rất dễ bị outlier; luôn ghi nhưng không dùng độc lập để quyết định.
- **spread/CI:** độ phân tán, thay đổi giữa nhiều runs/devices.
- **rows/bytes:** kiểm phép đo candidate có xử lý cùng lượng dữ liệu logic không.

Đừng so “fastest of 100” ở candidate với median 30 của baseline; đó là thay quy tắc thống kê.

## 12. Chọn cách tạo dataset đại diện

### 12.1. Dataset quá nhỏ có thể đảo kết luận

Nếu test chỉ có 100 notes, full table scan có thể rẻ hơn dùng index do overhead. Trên 60.000 notes với `accountId=A` và 12.000 unread, một index phù hợp có thể giảm lượng công việc. Dù vậy phân phối title/body, cập nhật và ordering vẫn ảnh hưởng, nên cần nhiều mức kích thước.

| Profile | Tổng notes | Đặc điểm |
| --- | ---: | --- |
| SMALL | 100 | Kiểm path đúng và chi phí constant |
| MEDIUM | 5.000 | Dễ tái hiện trên nhiều emulator |
| LARGE | 60.000 | Đúng fixture chính |
| SKEWED | 60.000 | 90% rows cùng một account, body có long tail |
| GROWTH | 120.000 | Thử khả năng tăng gấp đôi |
| HIGH_WRITE | 60.000 + nhiều draft updates | Đo index write overhead/WAL |
| OFFLINE_OUTBOX | 60.000 + 2.000 pending operations | Tranh chấp I/O với sync |

**Không cộng 100 + 5.000 + 60.000** thành một database duy nhất. Đây là **những profiles độc lập**.

### 12.2. Seed có thể lặp lại

Một fixture generator cần:
- pseudo-random seed được cố định; **không** dùng `UUID.randomUUID()` cho mọi run mà không lưu seed;
- đúng tỷ lệ account A/B, unread/read;
- phân phối body size có cả small/long tail;
- `updatedAtMs` có timestamp trùng để kiểm tie-breaker;
- số attachment theo distribution thực tế;
- 2.000 outbox pending và 8.000 ACKED nếu profile đó được chọn;
- schema v1 và v2 nhận **cùng dữ liệu logic**;
- transaction batch khi seed, nhưng phần seed nằm **ngoài benchmark timed block**;
- checksum/result snapshot trước/sau để bảo đảm dữ liệu bằng nhau.

Không seed vào `Room.databaseBuilder(..., "production.db")`, không upload note thật lên CI, và không chạy benchmark bằng cách xóa dữ liệu ứng dụng trên máy người dùng.

### 12.3. “Data volume” còn là độ lệch và locality

Hai database đều có 60.000 rows nhưng khác:
- phần lớn rows của một account hay chia đều;
- rất nhiều tombstones/outbox pending hay đã dọn;
- body BLOB/text được lưu trực tiếp trong Notes hay file;
- thứ tự timestamp có tương quan với rowid/insert order;
- tỷ lệ item vừa sửa (WAL/freelist);
- phân mảnh pages và index statistics.

Khi profile khác, hãy **đặt tên khác**, không so lẫn kết quả như cùng một dataset.

### 12.4. Correctness baseline trước đo nhanh

Trước mỗi benchmark:
```text
COUNT(notes)          = 60.000
COUNT(notes A)        = 48.000
COUNT(A unread)       = 12.000
COUNT(notes B)        = 12.000
COUNT(B unread)       = 3.000
COUNT(outbox)         = 10.000
COUNT(outbox PENDING) = 2.000
COUNT(attachments)    = 3.000

Query Q1 rows       = 50
Q1 owner            = A cho mọi row
Q1 isRead           = 0 cho mọi row
Q1 stable ordering  = updatedAtMs DESC, noteId DESC
```

Số 50 chỉ là limit; đúng 50 khi có ≥50 matching rows. Với profile SMALL không đủ 50 unread, không nên assert 50 vô điều kiện.

## 13. Room Query và projection: đo thứ màn hình thật cần

### 13.1. Entity ví dụ phiên bản baseline

```kotlin
package com.example.notes.storage

import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val isRead: Boolean,
    val updatedAtMs: Long,
    val deletedAtMs: Long?
)
```

Đây là schema minh họa tối thiểu, không phản ánh schema thật của dự án. Nếu app có xóa logic, query list cần thêm `deletedAtMs IS NULL` và index phải được cân nhắc lại theo predicate thực, không bỏ điều kiện chỉ để query nhanh.

### 13.2. DTO projection cho list

```kotlin
package com.example.notes.storage

data class NotePreview(
    val noteId: String,
    val title: String,
    val updatedAtMs: Long
)
```

DAO:

```kotlin
package com.example.notes.storage

import androidx.room.Dao
import androidx.room.Query

@Dao
interface NotesDao {
    @Query(
        """
        SELECT noteId, title, updatedAtMs
        FROM notes
        WHERE accountId = :accountId
          AND isRead = 0
        ORDER BY updatedAtMs DESC, noteId DESC
        LIMIT :limit
        """
    )
    suspend fun firstUnreadPage(
        accountId: String,
        limit: Int = 50
    ): List<NotePreview>

    @Query(
        """
        SELECT body, title, updatedAtMs
        FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun detail(
        accountId: String,
        noteId: String
    ): NoteDetail?
}

data class NoteDetail(
    val body: String,
    val title: String,
    val updatedAtMs: Long
)
```

**Vì sao projection có thể rẻ hơn:** List không phải copy toàn bộ `body` từ SQLite sang Cursor/Room models. Nhưng vì SQLite index có thể vẫn phải đọc table row để lấy `title`, độ lợi phụ thuộc storage layout/cache; **benchmark kết quả thật**.

### 13.3. Compose chỉ cần dữ liệu preview

ViewModel có thể nhận `List<NotePreview>` qua Repository rồi đưa vào `StateFlow`. UI dùng `LazyColumn`/`items(key=noteId)` thay vì compose 12.000 items cùng lúc. Cần đo:
- SQL latency;
- mapping/StateFlow latency;
- thời gian Compose render 50 rows;
- frame drops/scroll jank.

Nếu SQL p95 12 ms mà màn hình vẫn mất 450 ms, tập trung Profile Compose/image decode/scheduler thay vì tiếp tục đổi Room schema.

### 13.4. Projection và partial updates

Nếu màn list hiển thị badge unread/attachment count, bổ sung cột hoặc aggregate **đúng nhu cầu**, không quay về `SELECT *` chỉ vì dễ code. Với entity tổng hợp, cập nhật badge đồng bộ với Room transaction để không tạo stale UI. Một index covering rộng có thể làm write latency tăng; so W1/W2 trước khi quyết.

## 14. Index candidate và Room Migration

### 14.1. Candidate Room @Index

Ví dụ candidate schema v2, giữ mọi trường dữ liệu như v1 và thêm index:

```kotlin
package com.example.notes.storage

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(
            value = [
                "accountId", "isRead",
                "updatedAtMs", "noteId"
            ],
            orders = [
                Index.Order.ASC,
                Index.Order.ASC,
                Index.Order.DESC,
                Index.Order.DESC
            ],
            name = "idx_notes_account_unread_recent"
        )
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val isRead: Boolean,
    val updatedAtMs: Long,
    val deletedAtMs: Long?
)
```

`Index.Order`/`orders` cần Room phiên bản tương thích; nếu module dùng API cũ hoặc Room 3, kiểm phiên bản và syntax phù hợp. Với index này, truy vấn equality trên `accountId` + `isRead`, order theo `updatedAtMs`/`noteId` là ứng viên hợp lý để đo, **không** là lời hứa hiệu năng cho mọi query.

### 14.2. Thay schema có nghĩa là migration thật

Trong Room 2.x dùng `SupportSQLiteDatabase`, migration từ version 1 → 2:

```kotlin
package com.example.notes.storage

import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS
              idx_notes_account_unread_recent
            ON notes(
              accountId ASC,
              isRead ASC,
              updatedAtMs DESC,
              noteId DESC
            )
            """.trimIndent()
        )
    }
}
```

**Quan trọng:**
- Ví dụ này chỉ minh họa **thêm index** trên schema giữ nguyên; nếu thật sự đổi bảng/column, cần migration phức tạp hơn.
- Room schema version, exported JSON và SQL tạo index phải **khớp** với Entity được compiler kỳ vọng; **MigrationTestHelper** mới xác minh thực thi và validation.
- Đăng ký `.addMigrations(MIGRATION_1_2)` trên Builder đúng database. Không bật destructive fallback để bỏ qua migration làm mất notes.
- Với Room đời mới dùng SQLiteDriver/SQLiteConnection, chữ ký Migration có thể khác; chọn API theo dependency project thay vì trộn snippets.
- Test migration trên bản sao database lớn với outbox/attachments data integrity, không chỉ database 0 rows.

### 14.3. Chi phí index cần đo cả hai chiều

Một composite index có:
- thêm disk pages;
- làm `INSERT`/`UPDATE`/`DELETE` phải duy trì index;
- có thể làm WAL lớn hơn dưới workload update;
- có thể thay lựa chọn query plan cho những queries khác;
- cần thời gian xây index ở lần migrate.

Do đó:
```text
Benefit:
  Q1 median/p95 giảm?
  Q4 deep-page latency cải thiện?
  UI latency thực sự giảm?

Costs:
  W1 update latency tăng?
  W2 batch throughput giảm?
  DB index bytes tăng?
  Migration time chấp nhận được?
  Battery/I/O trên thiết bị thấp cấp?
```

Không “tối ưu” 1 query nhanh 2 lần nhưng khiến autosave 10 lần chậm hơn mà không đánh giá tần suất hai loại thao tác.

### 14.4. Có thể chọn sửa SQL mà không đổi schema

Các cách ít rủi ro hơn:
- Chuyển `SELECT *` thành projection.
- Thêm `LIMIT` thật vào SQL thay vì tải hết rồi `take(50)` trong Kotlin.
- Đảm bảo `WHERE accountId=?`/`isRead=0` push xuống DB.
- Dùng keyset pagination cho danh sách sâu.
- Tránh N+1 queries, join không cần và sort trong Kotlin.
- Sửa Room observer subscription để không query lặp không cần.
- Chuyển xử lý ảnh/file ra background đúng lifecycle thay vì ép tất cả vào Room list query.

**Thứ tự thử**: đo baseline → tối ưu query/loop/limit → thử index → chỉ khi cần mới đổi schema lớn. Đây là cách giảm rủi ro migration/dữ liệu.

## 15. Phân trang: LIMIT/OFFSET hay keyset trước khi đổi schema?

### 15.1. OFFSET lớn có thể là nguyên nhân chậm

Truy vấn:

```sql
SELECT noteId, title, updatedAtMs
FROM notes
WHERE accountId = ?
  AND isRead = 0
ORDER BY updatedAtMs DESC, noteId DESC
LIMIT 50 OFFSET 10000;
```

khác `LIMIT 50` ở trang đầu. SQLite có thể cần duyệt/bỏ qua nhiều kết quả phù hợp trước khi lấy 50 rows, ngay cả khi có index. Độ trễ thường tăng theo độ sâu và phân phối.

**Không quyết định tách bảng vì trang thứ 201 chậm** trước khi đo:
- Q1 đầu trang;
- Q4 ở offset 50, 500, 5.000 và 10.000;
- số rows scanned và plan;
- semantics khi list thay đổi trong lúc user cuộn.

### 15.2. Keyset pagination với thứ tự ổn định

Đối với thứ tự `updatedAtMs DESC, noteId DESC`, cursor của trang cuối có timestamp và ID của row cuối vừa hiển thị. Trang sau:

```sql
SELECT noteId, title, updatedAtMs
FROM notes
WHERE accountId = ?
  AND isRead = 0
  AND (
       updatedAtMs < ?
       OR (
           updatedAtMs = ?
           AND noteId < ?
       )
  )
ORDER BY updatedAtMs DESC, noteId DESC
LIMIT 50;
```

Tham số lần lượt là accountId, cursorUpdatedAtMs, cursorUpdatedAtMs, cursorNoteId. So sánh cùng timestamp bằng `noteId` giúp giữ thứ tự xác định nếu tie. Cursor chỉ nên dùng cho **trang tiếp theo**, còn trang đầu dùng query Q1 không có điều kiện cursor.

**Cần bảo vệ:** Cursor/anchor chỉ dùng trong tập dữ liệu của account/filter hiện tại. Nếu user chuyển account hoặc đổi filter, reset cursor. Nếu dữ liệu được thêm/xóa/đánh dấu read trong khi cuộn, phải chấp nhận/định nghĩa semantics về item di chuyển, duplicates hoặc item bị bỏ.

### 15.3. Hai DAO methods rõ ràng

```kotlin
@Dao
interface NotesPagingDao {

    @Query(
        """
        SELECT noteId, title, updatedAtMs
        FROM notes
        WHERE accountId = :accountId
          AND isRead = 0
        ORDER BY updatedAtMs DESC, noteId DESC
        LIMIT :limit
        """
    )
    suspend fun first(
        accountId: String,
        limit: Int
    ): List<NotePreview>

    @Query(
        """
        SELECT noteId, title, updatedAtMs
        FROM notes
        WHERE accountId = :accountId
          AND isRead = 0
          AND (
            updatedAtMs < :cursorTime
            OR (updatedAtMs = :cursorTime
                AND noteId < :cursorId)
          )
        ORDER BY updatedAtMs DESC, noteId DESC
        LIMIT :limit
        """
    )
    suspend fun after(
        accountId: String,
        cursorTime: Long,
        cursorId: String,
        limit: Int
    ): List<NotePreview>
}
```

Đây là alternative DAO interface trong cùng schema ví dụ; **không** copy cùng các DAO names conflicting vào project thật. Với Room Paging `PagingSource<Int, T>`, query generation/offset strategy phụ thuộc implementation và cần đo riêng. `Paging 3` không tự bảo đảm keyset pagination; nó chủ yếu cung cấp cơ chế tải trang, invalidation, UI adapters và caching.

### 15.4. Tối ưu paging không nhất thiết đổi storage

Cùng schema Notes có thể cho:
- trang đầu nhanh bằng projection + composite index;
- trang sâu nhanh hơn bằng keyset;
- UI mượt nhờ `LazyColumn`/`PagingData`;
- giảm allocation nhờ DTO nhỏ.

Nếu các biện pháp trên đáp ứng budget, **chưa có lý do đổi sang hệ lưu khác chỉ vì tăng số rows**. Chỉ chọn migration khi dữ liệu đo chỉ ra giới hạn không thể giải quyết với truy vấn/index hiện tại.

## 16. Room Flow và invalidation có thể tạo khối lượng truy vấn ẩn

### 16.1. Một sửa đổi có thể khiến list query chạy lại

Ứng dụng dùng:

```kotlin
@Query(
    """
    SELECT noteId, title, updatedAtMs
    FROM notes
    WHERE accountId = :accountId
      AND isRead = 0
    ORDER BY updatedAtMs DESC, noteId DESC
    LIMIT 50
    """
)
fun observeUnread(
    accountId: String
): kotlinx.coroutines.flow.Flow<List<NotePreview>>
```

Đây là ví dụ method thêm vào DAO phù hợp.

Room `Flow` quan sát các bảng được sử dụng trong truy vấn. Khi bảng bị invalidated, Room có thể chạy lại query, **kể cả update cột không ảnh hưởng output** (tùy query/table tracking và version). Một ứng dụng autosave body thường xuyên có thể tạo nhiều lần reload list `notes` không cần thiết.

### 16.2. Đếm frequency thay vì chỉ timing một query

Đo song song:
- số lần Q1 được execute khi user mở list;
- số lần Q1 khi user chỉ sửa body (title/isRead không đổi);
- số lần Q1 sau khi WorkManager cập nhật syncState/outbox;
- số lần ViewModel resubscribe vì navigation;
- number of emissions sau `distinctUntilChanged`;
- allocation/recomposition count của list UI.

**Chú ý:** `distinctUntilChanged` trên Flow chỉ có thể bỏ emission có kết quả bằng nhau, nhưng **không bảo đảm SQLite query đã không thực thi**. Không kết luận “query đỡ tốn I/O” chỉ vì UI không emit lại.

### 16.3. Đo query count không nên làm thay workload

Room QueryCallback debug có thể đếm nhóm SQL, nhưng cần kiểm callback overhead và bảo mật, đặc biệt với query parameters. Một proxy repository/DAO fake có thể đếm method invocations **ở test logic** nhưng không đếm mọi SQL mà Room chạy ở tầng nội bộ. Với kết luận tối ưu, kết hợp trace/profiler + query plan + benchmark trên DB thật.

### 16.4. Đừng dùng Flow.first() để đo full observer lifecycle

`flow.first()` trả phần tử đầu rồi hủy subscription. Điều này khác UI sống nhiều phút, liên tục nhận invalidation từ autosave/sync. Đo hai loại:
- **One-shot Q1**: DAO suspend list query.
- **Continuous Q1**: Flow collect trong khi phát W1/W3 updates theo lịch định trước.

Thống kê tail latency và query count có thể khác mạnh. Trong test instrumentation, cleanup collectors/cancel scope và đóng DB đúng lúc; không để background jobs từ trial trước làm sai số.

### 16.5. Compose side hiệu năng phải đo riêng

Nếu `Room` emit List lớn, UI có thể:
- so sánh/diff lại 12.000 items;
- cấp phát nhiều strings/format dates;
- decode avatar/attachment thumbnails;
- recompose nhiều rows không cần;
- render UI state thay vì trang 50 items.

Dù SQL query 10 ms, mỗi emission vẫn có thể gây jank. Dùng projection, `LazyColumn`, keys ổn định, Paging và trace UI theo cần thiết. Đừng làm schema migration để sửa một lỗi recomposition không liên quan SQL.

## 17. Đo chi phí ghi, transaction và đồng bộ outbox

### 17.1. Index là chi phí trên mỗi ghi

Mỗi lần `UPDATE notes SET isRead=1` có thể đổi vị trí của row trong index `(accountId,isRead,updatedAtMs,noteId)`. Mỗi lần `UPDATE updatedAtMs` cũng làm key di chuyển. Nếu user autosave liên tục và mỗi edit bump updatedAtMs, index phải cập nhật nhiều lần.

Bộ đo W1:
- update 1 note body/title/updatedAtMs theo policy thật;
- xác nhận transaction commit thành công;
- đo median/p95 của commit;
- đo số rows thực sự updated;
- quan sát WAL file growth trước/sau batch.

Không chỉ đo SQL `UPDATE` CPU; với yêu cầu durable write cần xem transaction/fsync semantics và journal mode.

### 17.2. Batch inserts nên dùng transaction

```kotlin
suspend fun importNotesInBatch(
    db: androidx.room.RoomDatabase,
    dao: BulkNotesDao,
    notes: List<NoteEntity>
) {
    db.withTransaction {
        dao.insertAll(notes)
    }
}
```

Đây là **integration sketch**: cần `import androidx.room.withTransaction`, một `BulkNotesDao.insertAll` đúng schema và repository error/cancellation handling; không copy nếu app đang dùng Room SQLiteDriver API khác. So với 1.000 transactions đơn lẻ, batching thường giảm overhead, nhưng kích thước transaction lớn có thể tăng latency/locks và gây peak memory; benchmark các batch sizes 50, 200, 1.000 theo workload.

### 17.3. W2: đo throughput và thời gian giao dịch

Ghi:
```text
W2 inserted_rows = 1.000
elapsed_ms       = đo thật
throughput       = inserted_rows / (elapsed_ms / 1.000)
unit             = rows / second
transaction      = yes/no, batch size
db/wal growth    = bytes before/after
```

Không so W2 của candidate dùng một transaction với baseline dùng 1.000 transaction rồi quy công cho index. **Giữ chính sách transaction giống nhau** để đánh giá index.

### 17.4. W3: outbox scanning đúng mục tiêu

Worker sync trong app offline-first có thể đọc:

```sql
SELECT operationId, noteId, payloadType
FROM outbox
WHERE accountId = ?
  AND state = 'PENDING'
ORDER BY createdAtMs ASC, operationId ASC
LIMIT 100;
```

Nếu query W3 chậm, đo bảng **outbox** và index của nó. Không vì W3 chậm mà tách Notes body nếu không có bằng chứng liên quan. WorkManager network constraint không thể làm `EXPLAIN QUERY PLAN` tự tối ưu; đó là bài toán schedule.

### 17.5. Lặp ACK và tombstone làm database lớn theo thời gian

Một app offline-first có thể giữ:
- outbox đã ACK;
- tombstone đã sync;
- conflict history;
- log chuyển đổi dữ liệu;
- attachment metadata còn orphan.

Đo count/bytes theo **age/state** trước khi “dọn sạch”. Retention và purge policy phải tôn trọng thiết bị offline lâu, cursor/remote sync contract và account isolation. **Không xóa tombstone/ACK history chỉ để giảm DB size** khi có nguy cơ thiết bị khác hồi sinh note đã xóa hoặc gửi trùng operation.

### 17.6. W1 + Q1 chạy đồng thời

Một phép đo thực tế:
1. UI vừa mở Notes(unread).
2. Autosave 10 drafts trong một khoảng kiểm thử.
3. Worker xử lý outbox 100 operations.
4. Đo Q1 p95 dưới contention.
5. Đo W1 p95/timeout.
6. Ghi journal mode và concurrent reader/writer behavior.

Đây là **mixed workload**, khác W1 single update và Q1 warm isolated. WAL hỗ trợ concurrency theo một số quy tắc SQLite nhưng không xóa mọi lock contention; cần test trên thiết bị thật.

## 18. Khi nào phải đổi cấu trúc lưu thay vì tối ưu SQL?

### 18.1. Thang can thiệp từ rủi ro thấp tới cao

| Lựa chọn | Công việc | Rủi ro kỹ thuật | Khi nào cân nhắc |
| --- | --- | --- | --- |
| A — Giữ | Không thay gì, thêm quan sát | Thấp | Baseline đạt budget, biến động do UI/network |
| B — Sửa query | Projection, LIMIT, sort, join đúng | Thấp–trung bình | Query trả dữ liệu dư/scan không cần |
| C — Thêm index | Composite index khớp workload | Trung bình | Read p95 giảm đáng kể, write/size trong budget |
| D — Paging/keyset | Query theo trang/cursor | Trung bình | Sâu trang/OOM/UI list lớn |
| E — Tách summary table | Denormalize metadata theo giao dịch | Cao | Nhiều JOIN/COUNT lặp, đã đo được lợi ích |
| F — Tách body vào bảng detail | List row nhẹ hơn, detail riêng | Cao | Body lớn gây I/O/row locality, projection/index chưa đủ |
| G — Chuyển attachment BLOB ra file | Metadata DB, payload filesystem | Cao | BLOB lớn ảnh hưởng I/O/backup/WAL, có test atomicity |
| H — FTS/search index | FTS4/FTS5 tùy hỗ trợ, sync index | Cao | Tìm text thực sự là nút thắt, có workload search cụ thể |
| I — Chuyển storage engine | Thay Room/SQLite hoặc kiến trúc lưu | Rất cao | Đã chứng minh giới hạn không khắc phục được ở các tầng trên |

**Không thực hiện nhiều thay đổi một lượt** nếu muốn quy kết tác động hiệu năng. Có thể xây các biến thể A/B/C rồi so ở cùng fixture.

### 18.2. Tách body có thể chỉ tăng JOIN

Nếu list query đã projection chỉ `noteId,title,updatedAtMs`, việc body còn trong table chưa nhất thiết tạo I/O lớn; SQLite có thể tránh đọc payload dài tùy storage/page layout. Tách body sang bảng `note_body` khiến Detail cần JOIN/query thứ hai, phức tạp transaction/migration và có thể mất locality. **Đo** Q1 lẫn Q2 trước khi chọn.

### 18.3. Attachment BLOB vs file: trade-off thật

**BLOB trong SQLite:**
- transactional consistency với metadata dễ hơn;
- backup/copy theo DB;
- có thể làm DB/WAL lớn khi cập nhật blob;
- ảnh/audio lớn có thể gây allocation nếu đọc toàn bộ.

**File ngoài SQLite:**
- stream đọc/ghi tệp thuận tiện;
- tách payload khỏi DB pages;
- phải quản orphan/crash consistency, file permissions và backup/restore;
- không có atomic transaction chung giữa SQLite và filesystem theo mặc định.

Nếu chuyển attachment ra file, chiến lược thực tế cần:
1. Ghi file vào đường tạm app-private.
2. Flush/close theo policy, xác minh checksum/size.
3. Atomic rename khi cùng filesystem nếu semantics hỗ trợ; xử lý rename failure.
4. Trong Room transaction cập nhật metadata/trạng thái.
5. Cleanup tệp mồ côi bằng job có quy tắc, không xóa file đang được dùng.
6. Migrate theo từng batch/restart-safe với rollback/error flags.
7. Test crash ở mọi boundary.

Bài học chỉ đưa định hướng; **không** khuyến nghị chạy chuyển BLOB/file trên dữ liệu production mà chưa có migration design và testing.

### 18.4. Cẩn trọng full-text search

Nếu Q3 dùng `LIKE '%keyword%'` với 60.000 bodies, một index B-tree thường không giúp tìm substring mọi vị trí. FTS có thể phù hợp nhưng:
- thêm index/storage và sync overhead;
- tokenizer/Unicode/ngôn ngữ Việt phải kiểm;
- phải xử lý body cập nhật/xóa/tombstone và account security;
- FTS version và Room FTS annotations phụ thuộc engine/OS;
- đo quality relevance/correctness chứ không chỉ milliseconds.

**Không dùng FTS để giải quyết Q1 unread sort** nếu vấn đề nằm ở index/account filter.

## 19. Đo đường đi người dùng: Macrobenchmark và Perfetto

### 19.1. Khi nào microbenchmark không đủ?

Nếu người dùng thấy màn list mở chậm nhưng Q1 đã xuống 15 ms, phần lớn thời gian còn lại có thể là:
- cold app startup;
- DI/Room initialization;
- Compose composition/measure/draw;
- image decode/thumbnail;
- tải quá nhiều items;
- I/O contention;
- Garbage collection;
- Binder/system scheduling.

Cần đo **trọn hành trình** bằng Macrobenchmark và system trace, không tiếp tục thêm index một cách mù quáng.

### 19.2. Macrobenchmark metrics gắn với câu hỏi

Ví dụ:
- `StartupTimingMetric` để đo app startup (định nghĩa cold/warm/hot theo API).
- `FrameTimingMetric` cho tương tác mở tab, cuộn danh sách hoặc đổi filter; có `frameDurationCpuMs`, `frameOverrunMs` trên API hỗ trợ.
- Tracing bằng Perfetto/Android Studio System Trace để xem main thread/RenderThread, SQLite worker threads, disk I/O, GC.
- Tự đặt trace sections vào các đoạn đồng bộ có ý nghĩa, tránh tạo span không đúng khi coroutine suspend/resume.

**Không nhầm:** p95 query latency (ms) là một phân phối khác p95 frame duration (ms). Một query 20 ms trên background có thể không làm rớt frame nếu UI dùng Loading/async thích hợp; một operation 8 ms trên Main lại có thể ảnh hưởng khung hình.

### 19.3. Macrobenchmark skeleton mô tả đúng boundary

```kotlin
// Đây là pseudocode cấu trúc Macrobenchmark, không phải
// một test hoàn chỉnh (cần module benchmark, imports,
// package target, fixture và UiAutomator selectors).
//
// @RunWith(AndroidJUnit4::class)
// class NotebookListMacrobenchmark {
//   @get:Rule val rule = MacrobenchmarkRule()
//
//   @Test fun openUnreadList() = rule.measureRepeated(
//       packageName = "com.example.notebook",
//       metrics = listOf(FrameTimingMetric()),
//       iterations = 10,
//       startupMode = StartupMode.WARM,
//       setupBlock = {
//           startActivityAndWait()
//           // Seeded fixture, signed-in account A.
//       }
//   ) {
//       device.findObject(By.text("Chưa đọc")).click()
//       device.wait(Until.hasObject(By.text("Kotlin cơ bản")),
//                   5_000L)
//   }
// }
```

**Không copy pseudocode vào codebase rồi coi là chạy:** `MacrobenchmarkRule`, `FrameTimingMetric`, `StartupMode`, `UiDevice` imports, mode/startup lifecycle và test setup phải được cấu hình đầy đủ. Nếu mỗi iteration không reset navigation/data state, lần hai có thể đang ở tab unread và metric không còn đo cùng user journey. Cần test harness quay về Home và reset cache/compilation policy có chủ đích.

### 19.4. Debug tracing khác benchmark release-like

Trace thường bổ sung overhead và phục vụ **chẩn đoán**; benchmark release-like phục vụ **so sánh số liệu**. Không so candidate trong perfetto tracing với baseline không tracing và kết luận chênh lệch chỉ do schema. Khi cần, đo dưới cùng instrumentation/tracing settings cho cả hai.

### 19.5. Baseline Profile là yếu tố gây nhiễu

AndroidX Baseline Profiles có thể cải thiện tốc độ khởi chạy/thực thi code nóng. Nếu baseline build chưa có profile mà candidate có, user-visible metrics khác nhau không thể quy hết cho SQL/index. Ghi compilation mode, Baseline Profile và startup warmup policy. Với bài này, mục tiêu chính là đo storage/queries, nên giữ runtime compile settings **cố định**.

## 20. Đọc bảng kết quả giả lập trước/sau và tính toán đúng

### 20.1. Thử nghiệm ba cấu hình, **không** phải kết quả đã đo

Ba biến thể **độc lập** dùng cùng fixture LARGE (60.000 notes):
- **V1:** baseline `SELECT *` + schema cũ.
- **V1b:** projection + `LIMIT 50`, chưa có index mới.
- **V2:** projection + index candidate.

| Metric | V1 (cũ) | V1b (chỉ SQL) | V2 (SQL + index) |
| --- | ---: | ---: | ---: |
| Q1 warm median | 86 ms | 62 ms | 14 ms |
| Q1 warm p95 | 210 ms | 170 ms | 35 ms |
| Q1 rows returned | 50 | 50 | 50 |
| Q1 result columns | Toàn entity | 3 | 3 |
| W1 update p95 | 12 ms | 12 ms | 16 ms |
| W2 throughput | 1.000 rows/s | 1.000 rows/s | 910 rows/s |
| Database main file | 240 MiB | 240 MiB | 255 MiB |
| WAL snapshot | 16 MiB | 16 MiB | 18 MiB |
| Attachment files | 750 MiB | 750 MiB | 750 MiB |
| Migration time | Không có | Không có | 7,2 s trên fixture |
| Correctness A unread | PASS giả định | PASS giả định | PASS giả định |

**Nhãn bắt buộc:** Đây là **số liệu mô phỏng cho bài học**, không phải benchmark được chạy trên máy. Nếu người học triển khai, phải thay toàn bộ các giá trị bằng số đo thực cùng thiết bị/cấu hình và chỉ đánh PASS sau test.

### 20.2. Tính cải thiện p95 và trade-off

```text
Q1 p95 V1   = 210 ms
Q1 p95 V2   = 35 ms

Giảm tuyệt đối = 210 - 35 = 175 ms
Tỷ lệ giảm     = 175 / 210 × 100% ≈ 83,33%
Speedup        = 210 / 35 = 6,0 lần

W1 update p95: 12 -> 16 ms
Tăng tuyệt đối = 4 ms
Tỷ lệ tăng     = 4 / 12 × 100% ≈ 33,33%

W2 throughput: 1.000 -> 910 rows/s
Giảm           = 90 rows/s = 9%

DB main: 240 -> 255 MiB
Tăng           = 15 MiB = 6,25%

WAL snapshot: 16 -> 18 MiB
Tăng           = 2 MiB tại thời điểm chụp
KHÔNG kết luận WAL sẽ luôn tăng 12,5%.
```

**Không bỏ qua V1b:** Projection riêng đã giúp p95 `210→170 ms` (giảm ~19,05%). Chỉ số V2 còn thêm 135 ms từ V1b, nhưng đây là so sánh **kết hợp** trong fixture; muốn quy cho index ở điều kiện cụ thể, phải giữ query giống V1b khi đo V2.

### 20.3. Số liệu nhanh hơn không đồng nghĩa migration đáng làm

Giả sử ngân sách dự kiến (do nhóm đặt cho bài, **không phải quy định Android**):
- Q1 warm p95 ≤ 60 ms trên TEST_DEVICE_01.
- W1 p95 ≤ 25 ms.
- DB main tăng ≤ 10% so baseline.
- Migration phải không mất note/outbox và có recovery strategy.
- User-visible list open p95 vẫn phải được đo riêng.

V2 **đạt** các ngưỡng giả định cho Q1, W1 và DB growth. Nhưng trước khi quyết định rollout còn cần:
- W2 throughput giảm 9% có chấp nhận không?
- Migration 7,2 s có gây splash/ANR/tắt app khi upgrade không?
- Dữ liệu rất lớn (GROWTH) có p95/migration time thế nào?
- Q2/detail/Outbox có bị regress không?
- Query plan trên OS API khác có khác không?
- Chênh lệch có ổn định giữa runs không?
- Có vấn đề người dùng đang offline, pending outbox, process death trong migration không?

**Kết luận của bài có điều kiện:** Với bảng giả lập, ứng viên V2 **đáng thử thêm** vì lợi ích đọc lớn và chi phí trong một số budget. Không được gọi là “đã chứng minh nên phát hành” khi đây chưa phải số thực nghiệm.

### 20.4. Nếu V1b đã đạt SLA thì sao?

Nếu kết quả thực cho thấy chỉ sửa projection đã đưa Q1 p95 xuống ≤ 60 ms, index có thể không cần vì nó tăng storage/write/migration risk. Một dữ liệu “không cần đổi schema” **là kết quả đo thành công**, không phải bài học chưa làm xong.

### 20.5. Đừng diễn giải percentiles như trung bình

Nếu Q1 có 30 lần chạy, p95 theo quy tắc nearest-rank là giá trị sắp xếp thứ `ceil(0,95 × 30)=29` (đếm từ 1). Tuy nhiên tool có thể dùng interpolation/statistical convention khác; luôn ghi **cách tính percentile** hoặc ưu tiên kết quả Benchmark library xuất cùng method. Đừng chỉ ghi “p95=35 ms” mà không ghi số runs/device/conditions.

## 21. Migration và an toàn dữ liệu sau khi đã có số đo

### 21.1. Schema không chỉ chứa ghi chú

Ứng dụng offline-first có thể lưu note, draft, attachment metadata, outbox chưa ACK, tombstone, revision và sync cursor. Migration tăng tốc Q1 nhưng làm mất một `PENDING` operation có thể khiến thiết bị **không đồng bộ được sửa đổi**; xóa tombstone có thể khiến thiết bị offline lâu hồi sinh ghi chú đã xóa.

**Correctness là điều kiện cứng**: không cân bằng một lỗi mất dữ liệu bằng vài milliseconds giảm p95.

### 21.2. Các bất biến của fixture phải còn nguyên sau migration

```text
notes              = 60.000
  account A        = 48.000
  account B        = 12.000
  A unread         = 12.000
  B unread         = 3.000
attachments        = 3.000 metadata
outbox             = 10.000
  PENDING          = 2.000
  ACKED            = 8.000
body UTF-8 total   = 180.000.000 bytes
```

Với migration **chỉ thêm index**, mọi giá trị và nội dung phải giữ nguyên. Với migration tách body hoặc tệp:
- kiểm mapping `accountId + noteId`;
- kiểm `isRead` và tombstone;
- so checksum/sampled content theo policy bảo mật;
- kiểm cả attachments tồn tại, bytes và quyền truy cập;
- kiểm outbox operation IDs/payloads/status, không tạo ACK giả;
- kiểm mở được bản cũ qua Room version mới.

Đếm đủ 60.000 note **chưa đủ** nếu body A/N01 bị tráo với B/N01. Nên có assertions cho những ID trùng giữa các account.

### 21.3. MigrationTestHelper và chính sách rollback

Room `MigrationTestHelper` có thể tạo DB theo schema cũ, insert fixture rồi chạy migration/validation. Dùng phiên bản helper tương thích Room/SQLite driver của project. Trình tự:
1. Khởi tạo DB v1 test từ exported schema.
2. Seed SMALL/LARGE với account A/B, outbox và attachment metadata.
3. Chạy `MIGRATION_1_2`; fail nếu thiếu migration.
4. Kiểm Room mở v2 và schema hợp lệ.
5. Kiểm counts, owner, content hash, index, query Q1/Q2/W3.
6. Đo thời gian nâng schema trên LARGE/GROWTH ở thiết bị phù hợp.
7. Kiểm ít dung lượng trống, process interruption và restart theo test setup.
8. Không dùng `fallbackToDestructiveMigration` để “qua test” bằng cách xóa dữ liệu người dùng.

**Cảnh báo:** Không chạy benchmark index build trên DB production để đo thời gian; sử dụng fixture test hoặc bản sao đã được khử dữ liệu cá nhân, có quy trình backup/rollback. Không mở/copy SQLite file bằng cách di chuyển WAL trong khi DB đang mở.

### 21.4. Migration time là một user journey riêng

Nếu fixture báo migration 7,2 s, đó là **chi phí upgrade**, không phải Q1 14 ms sau upgrade. Thiết kế UI chờ/notification và policy recovery, test:
- upgrade lần đầu trên thiết bị yếu;
- database 120.000 rows;
- outbox đang pending;
- hệ thống kill/restart ở điểm cho phép tái hiện;
- thiếu storage;
- old version → new version bằng nhiều migration paths.

Không chuyển migration sang WorkManager tùy tiện nếu app mở Room v2 không thể đọc DB v1; hãy tuân thủ contract schema initialization. Quan sát thất bại rollout bằng telemetry tổng hợp, không log note body/token.

## 22. Ma trận đo hiệu năng và kiểm thử hồi quy

### 22.1. Mỗi phép đo giữ đúng một câu hỏi

| ID | Profile | Workload | Điều cần ghi |
| --- | --- | --- | --- |
| PM01 | SMALL (100) | Q1 | Query đúng; p50/p95 |
| PM02 | MEDIUM (5k) | Q1 | Scaling |
| PM03 | LARGE (60k) V1 | Q1 SELECT * | Baseline latency + rows/columns |
| PM04 | LARGE V1b | Q1 projection | So với V1, **không** thêm index |
| PM05 | LARGE V2 | Q1 projection + index | So với V1b, cùng SQL |
| PM06 | LARGE V1/V2 | `EXPLAIN QUERY PLAN` | SCAN/SEARCH/sort, ghi OS |
| PM07 | LARGE | Q2 Detail(A,N01) | Body và owner đúng |
| PM08 | LARGE | Q3 Search | Query plan/latency riêng |
| PM09 | LARGE | Q4 OFFSET 10.000 | Deep-page cost |
| PM10 | LARGE | Q4 keyset | Correctness + latency |
| PM11 | SKEWED | Q1 | Ảnh hưởng phân phối rows |
| PM12 | GROWTH (120k) | Q1 | Quy mô tăng gấp đôi |
| PM13 | LARGE | `COUNT(*)` | 60k, A/B đúng |
| PM14 | LARGE | UTF-8 body bytes | 180.000.000 bytes |
| PM15 | LARGE | `PRAGMA page_count/size` | DB main file |
| PM16 | LARGE | `File.length` | DB/WAL/SHM riêng |
| PM17 | LARGE | Attachment files | Thống kê 750 MiB riêng |
| PM18 | HIGH_WRITE | W1 update | p95 và transaction |
| PM19 | HIGH_WRITE | W2 insert 1k | Throughput/write overhead |
| PM20 | OFFLINE_OUTBOX | W3 pending | Đọc theo state/order/batch |
| PM21 | MIXED | Q1 + W1 + W3 | p95 contention |
| PM22 | LARGE | Room Flow initial | Query count/latency |
| PM23 | LARGE | Room Flow sau update body | Invalidation/requery |
| PM24 | LARGE | Compose list | Frame jank/visual result |
| PM25 | LARGE | Migrate v1→v2 | Time/schema correctness |
| PM26 | LARGE | Migration integrity | Counts/content/account/outbox |
| PM27 | GROWTH | Migration v1→v2 | Peak time/storage |
| PM28 | Device low-end | Q1/W1/migration | Thermal/IO variance |
| PM29 | Device high-end | Q1/W1/migration | Relative benefit |
| PM30 | Emulator | Query logic | Không suy p95 cho máy thật |
| PM31 | LARGE | Warm query repeated | BenchmarkRule reports |
| PM32 | LARGE | Cold DB open | Không nhầm page-cache cold |
| PM33 | LARGE | Checkpoint/VACUUM on copy | Đo riêng, không can thiệp prod |
| PM34 | LARGE | Index storage | DB bytes + index page effect |
| PM35 | LARGE | Index write regression | Autosave/insert p95 |
| PM36 | LARGE | User logout giữa callback | Không commit sai account |
| PM37 | LARGE | Worker 503→ACK fake | Outbox pending→ACK đúng ID |
| PM38 | LARGE | Process interrupted upgrade | Không mất dữ liệu |
| PM39 | LARGE | Low storage test | Recovery/error policy |
| PM40 | LARGE | Query/UI correctness | N01/N03, no B data |
| PM41 | LARGE | Profiler enabled/disabled | Nhận biết overhead |
| PM42 | LARGE | Thermal cool/hot | Không kết luận một lần |
| PM43 | LARGE | Cross-OS SQLite | Plan variation |
| PM44 | LARGE | DB body long-tail | Memory/bytes/latency |
| PM45 | LARGE | FTS nếu dùng | Quality/storage/write trade-off |

**Ma trận chỉ là kế hoạch; không có ca nào được coi PASS vì đã viết code mẫu.** Mỗi case cần `PASS/FAIL/NOT_RUN`, benchmark artifacts hoặc test assertions và environment metadata.

### 22.2. Form kết quả cho một phép đo

```text
Test ID       = PM05
Device/API    = <device-model> / API <number>
Build         = <git-revision> / release-like
Variant       = V2
Fixture       = LARGE_60000_seed42
Account       = A
Query         = Q1_UNREAD_FIRST50
SQL params    = sanitized (không log note payload)
Cache policy  = WARM, documented warmup
Rows/columns  = 50 / 3
Samples       = <N>
Median ms     = <measured>
p95 ms        = <measured>
Max ms        = <measured>
Plan          = <sanitized EXPLAIN details>
DB/WAL/SHM    = <MiB each>
Correctness   = PASS/FAIL
Budget        = PASS/FAIL
Evidence      = <benchmark-json-or-trace-id>
```

Đừng so V1 trên emulator debug với V2 trên release high-end, hay so fastest V2 với median V1. Nên chạy nhiều trials có điều khiển, ghi nhiệt/cache/compilation, rồi đánh giá độ ổn định.

## 23. Các sai lầm thường gặp khi đo trước migration

| Dấu hiệu | Lỗi / nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Q1 nhanh với 100 rows | Fixture không đại diện | Thử 5k/60k/120k |
| Candidate nhanh vì body ngắn hơn | Dữ liệu khác nhau | Seed/checksum cùng nguồn |
| V1 cold, V2 warm | So sai cache | Phân loại warm/cold riêng |
| Kết quả 0 ms | Clock không đủ độ phân giải | Monotonic nanos/repetitions |
| QueryCallback có SQL nhưng không có duration | Callback không phải profiler | Benchmark query/cursor riêng |
| Tracing làm chậm query | Instrumentation overhead | Tách diagnosis và measurement |
| SCAN bị coi luôn sai | Bảng nhỏ có thể scan nhanh | Đo latency/rows |
| SEARCH USING INDEX mà vẫn chậm | Đọc body, lock, sort khác | Projection/trace và validate plan |
| LIMIT ở Kotlin, không ở SQL | Đã tải dữ liệu dư | Push LIMIT xuống DAO |
| OFFSET 10k quá chậm | Deep offset | Thử keyset |
| N+1 queries | Mỗi note lookup attachment | Batch query/aggregate |
| Flow không emit mà SQLite vẫn query | `distinctUntilChanged` chỉ bỏ emission | Đo query count |
| Page_count coi là tổng storage | Không gồm WAL/files | Tách DB/WAL/SHM/attachments |
| WAL 16 MiB coi là pending outbox | Nhầm hai loại log | Phân biệt SQLite journal và sync outbox |
| Freelist pages coi là bytes có thể xóa tùy ý | Hiểu sai SQLite pages | Không VACUUM bừa trên prod |
| Tổng size suy từ median body | Sai với long-tail | SUM bytes + histogram |
| DB nhỏ nhưng attachment nặng | Chỉ đo SQLite file | Đo app-private files |
| Index giảm Q1 nhưng tăng W1 | Write amplification | Đo cả hai với tần suất thực |
| Migration pass trên DB rỗng | Không có large real-world fixture | MigrationTestHelper với dữ liệu đại diện |
| Dùng destructive migration | Có nguy cơ mất user data | Tạo/test migration path |
| Q1 p95 giảm, UI không cải thiện | Bottleneck ở Compose/bitmap/scheduler | Perfetto/Macrobenchmark |
| Lấy tổng p95 các tầng làm p95 E2E | Sai thống kê | Đo E2E distribution riêng |
| Test chỉ trên emulator | CPU/IO khác thiết bị thật | Cross-device benchmark |
| Benchmark test bị nhiệt | Thermal throttling | Ghi nhiệt và lặp lại |
| Ghi dữ liệu user vào logs | Vi phạm privacy | Sanitized fixtures/metrics |
| Outbox mất sau migration | Quên data contract | Invariants + idempotency tests |
| Body A ghi nhầm sang B | Lọc sai owner | Composite keys/Room query tests |

### 23.1. Chuỗi debug ngắn

1. Người dùng thấy chậm ở thao tác nào — Q1, Q2, W1 hay UI?
2. Query đã có `WHERE`/`ORDER BY`/`LIMIT` đúng chưa?
3. Bảng có bao nhiêu rows, bytes, tỷ lệ unread/account?
4. `EXPLAIN QUERY PLAN` nói gì, trên OS nào?
5. Có `SELECT *`/join/N+1/temporary sort không?
6. Có tách được thời gian SQL, mapping, Flow và UI không?
7. Warm/cold/thermal/devices được so công bằng chưa?
8. Q1 có bị requery liên tục do body update không?
9. Index tác động W1/W2/DB/WAL ra sao?
10. Migration có giữ notes, outbox, tombstones, attachments và account?
11. Tiêu chí rollout/rollback ra sao?
12. Có đủ bằng chứng chưa, hay nên giữ schema hiện tại?

**Nếu chưa đủ bằng chứng**, quyết định đúng có thể là **hoãn đổi schema** để đo thêm. Đó là một kết luận đo hiệu năng hợp lệ.

## 24. Bài thực hành: ra quyết định trước khi thay Room schema

### 24.1. Bối cảnh và dữ kiện bắt buộc

Bạn phụ trách ứng dụng Sổ tay học Android (Kotlin + Compose + ViewModel/Room/WorkManager). Màn hình **Chưa đọc** load chậm với dữ liệu lớn. Nhóm định chuyển body sang bảng khác, nhưng chưa biết nguyên nhân. Bạn phải **đo, phân tích và chọn thay đổi nhỏ nhất đủ chứng minh lợi ích**.

**Fixture độc lập** cho bài:

| Thành phần | Số lượng/kích cỡ |
| --- | ---: |
| Notes tổng | 60.000 |
| Notes A | 48.000; unread A = 12.000 |
| Notes B | 12.000; unread B = 3.000 |
| Body tổng | 180.000.000 bytes |
| Attachments | 3.000 tệp ngoài DB, 256 KiB/tệp |
| Outbox | 8.000 ACKED và 2.000 PENDING |
| Database chính V1 | 240 MiB |
| WAL V1 snapshot | 16 MiB |
| SHM V1 snapshot | 32 KiB |
| Page size V1 | 4.096 bytes |
| Page count V1 | 61.440 |
| Freelist V1 | 2.048 pages |
| List query | A/unread, mới nhất, `LIMIT 50` |
| Detail query | A/N01 |
| Sort | `updatedAtMs DESC, noteId DESC` |
| Target list budget (giả định) | Warm Q1 p95 ≤ 60 ms |
| Target update budget (giả định) | W1 p95 ≤ 25 ms |
| DB growth budget (giả định) | ≤ 10% so V1 |
| Data correctness | Bắt buộc, không được mất outbox hoặc trộn account |

**Kết quả thử nghiệm giả lập để tự tính, không phải số đo trên thiết bị:**

| Metric | V1 | V1b | V2 |
| --- | ---: | ---: | ---: |
| Warm Q1 p50 | 86 ms | 62 ms | 14 ms |
| Warm Q1 p95 | 210 ms | 170 ms | 35 ms |
| W1 update p95 | 12 ms | 12 ms | 16 ms |
| W2 throughput | 1.000 rows/s | 1.000 rows/s | 910 rows/s |
| DB main size | 240 MiB | 240 MiB | 255 MiB |
| WAL snapshot | 16 MiB | 16 MiB | 18 MiB |
| Migration cost | 0 | 0 | 7,2 s |
| Q1 output | 50 rows | 50 rows | 50 rows |

Biến thể:
- V1: `SELECT *`, schema v1.
- V1b: chỉ projection 3 cột và `LIMIT` trong SQL, schema v1.
- V2: query giống V1b và thêm index `(accountId,isRead,updatedAtMs DESC,noteId DESC)`.

**Không cộng số đo V1+V1b+V2:** Đây là **ba thử nghiệm trên database có cùng dữ liệu logic**, không phải ba batch trong cùng một phiên cộng thời gian.

### 24.2. Phần A — xác định phép đo và ranh giới

1. Mô tả vì sao một màn UI chậm chưa chứng minh SQL chậm.
2. Tách Q1 list, Q2 detail, Q4 deep-page, W1 update, W2 insert và W3 outbox.
3. Nêu output columns và row count cần thiết cho Q1.
4. Ghi điều kiện warm/cold, device/API, build và background load.
5. Nêu sự khác nhau giữa query p95 và UI frame p95.
6. Giải thích tại sao benchmark phải tách seed/setup khỏi vùng đo.
7. Chọn 3 profiles SMALL/MEDIUM/LARGE và ít nhất 1 SKEWED/GROWTH.

### 24.3. Phần B — khảo sát volume bằng SQL

8. Viết query đếm notes A/B và unread A/B.
9. Viết query đếm outbox theo state.
10. Viết SQL tính `SUM(LENGTH(CAST(body AS BLOB)))`.
11. Tính tổng attachment bytes với `3.000 × 256 KiB`.
12. Đổi `page_size × page_count` sang MiB.
13. Đổi `freelist_count × page_size` sang MiB.
14. Cộng DB + WAL + SHM + attachments tại snapshot; nêu những hạng mục **chưa** bao gồm.
15. Giải thích vì sao không lấy median body × 60.000 để suy tổng payload.
16. Nêu vì sao WAL 16 MiB không đồng nghĩa có 16 MiB outbox pending.

### 24.4. Phần C — truy vấn và index

17. Viết Q1 dùng `SELECT noteId,title,updatedAtMs`, lọc account/unread, sort ổn định và `LIMIT 50`.
18. Chạy `EXPLAIN QUERY PLAN` trên V1 và V2 **khi có môi trường**, ghi detail. Nếu chưa chạy, ghi `NOT_RUN` chứ không sao chép kết quả minh họa thành kết quả thật.
19. Giải thích `SCAN` vs `SEARCH USING INDEX` và khi nào `USE TEMP B-TREE` xuất hiện.
20. Viết index candidate và chỉ rõ prefix equality, suffix ordering.
21. Viết `Room @Entity(indices=...)` phù hợp với Room version đang dùng.
22. Viết `Migration(1,2)` tạo index trong SQLite.
23. Nêu một trade-off write/storage khi thêm index.
24. Viết một query keyset cho trang tiếp theo.
25. Vì sao query dùng `LIMIT 50 OFFSET 10000` có thể chậm dù có index?

### 24.5. Phần D — công cụ đo

26. Dùng `SystemClock.elapsedRealtimeNanos` đo suspend DAO call, output nanoseconds/ms.
27. Thiết kế `BenchmarkRule.measureRepeated` cho Q1 sau khi seed fixture; có cursor traversal.
28. Nêu phạm vi microbenchmark không bao gồm Compose UI hay backend.
29. Chọn Macrobenchmark/Perfetto khi Q1 tốt mà UI vẫn lag.
30. Phân biệt Database Inspector và QueryCallback với benchmark release-like.
31. Ghi rõ p50, p95, number of runs, warmup và cache policy.
32. Không log body, title riêng tư, token, địa chỉ attachment hoặc credential.

### 24.6. Phần E — tính toán trên bảng giả lập

33. Tính mức giảm tuyệt đối Q1 p95 từ V1 tới V2.
34. Tính tỷ lệ phần trăm giảm p95.
35. Tính speedup tương đối.
36. Tính giảm p95 do **chỉ projection** V1→V1b.
37. Tính W1 p95 tăng bao nhiêu milliseconds/phần trăm.
38. Tính W2 throughput giảm bao nhiêu phần trăm.
39. Tính DB main growth MiB và phần trăm.
40. V2 có đạt ba budgets giả định Q1/W1/DB growth không?
41. Vì sao chưa nên khẳng định “V2 sẵn sàng phát hành”?
42. Nếu V1b thực tế đã đạt Q1 p95 ≤ 60 ms, có cần index không?

### 24.7. Phần F — migration correctness

43. Dùng Room MigrationTestHelper trên DB v1 fixture.
44. Sau migration, assert 60.000 notes và đúng A/B/unread distribution.
45. Assert 3.000 attachments metadata còn nguyên.
46. Assert 2.000 pending outbox không tự bị ACK/xóa.
47. Assert random/sampled content hashes và `(accountId,noteId)` owner.
48. Đo migration time cả LARGE/GROWTH, trên thiết bị ít RAM/ít dung lượng trống.
49. Thiết kế failure recovery nếu OS kill process giữa nâng version.
50. Nêu vì sao `fallbackToDestructiveMigration` không phù hợp khi dữ liệu offline có giá trị.

### 24.8. Bảng kết quả cần người học điền

| Hạng mục | Expected | Actual |
| --- | --- | --- |
| Q1 output | 50 rows, A/unread, sort stable | PASS/FAIL/NOT_RUN |
| Q1 query plan | Cần ghi detail từ đúng device/version | Giá trị/NOT_RUN |
| P95 budget V2 (bảng giả lập) | 35 ≤ 60 ms | Tính toán |
| W1 budget V2 (bảng giả lập) | 16 ≤ 25 ms | Tính toán |
| DB growth budget | 6,25% ≤ 10% | Tính toán |
| Tổng attachment size | 750 MiB | Tính toán |
| Main page count x size | 240 MiB | Tính toán |
| Freelist | 8 MiB | Tính toán |
| Room integrity | Counts/content/owner/outbox preserved | PASS/FAIL/NOT_RUN |
| Migration on device | Không có lỗi, time ghi thật | PASS/FAIL/NOT_RUN |
| Q1 microbenchmark | Run on real device, JSON/report | PASS/FAIL/NOT_RUN |
| UI macrobenchmark | Frame/journey metrics on device | PASS/FAIL/NOT_RUN |

**Không điền PASS cho các test chưa thực thi**. Với phần tính toán trên số liệu giả lập, ghi “đáp án toán học” khác với “benchmark PASS”.

### 24.9. Rubric chấm bài

| Tiêu chí | Điểm | Dấu hiệu đạt |
| --- | ---: | --- |
| Xác định workload/metrics | 15 | Q1/Q2/W1/W2/W3/UX phân biệt |
| Khảo sát data/storage | 20 | Counts/bytes/pages/WAL/files đúng |
| Query plan/index | 15 | EXPLAIN + index hợp lý, không kết luận vội |
| Benchmark methodology | 15 | Monotonic clock/BenchmarkRule, fair variants |
| Tính toán và quyết định | 15 | Correct percentages, budgets, trade-offs |
| Migration/data integrity | 15 | No loss/account/outbox checks |
| Báo cáo/privacy | 5 | Evidence thật, không log PII |
| **Tổng** | **100** | Có lý do để thay hoặc giữ schema |

## 25. Đáp án và diễn giải tự đối chiếu

### 25.1. Đếm dữ liệu không bị cộng nhầm

```text
A total    = 48.000 = 12.000 unread + 36.000 read
B total    = 12.000 =  3.000 unread +  9.000 read
All notes  = 60.000
All unread = 15.000
Outbox     =  2.000 PENDING + 8.000 ACKED = 10.000
Attachments=  3.000 metadata entries (không phải notes)
```

`3.000 attachment files × 256 KiB = 768.000 KiB = 750 MiB`.

### 25.2. Phép toán pages và file size

```text
page_size  = 4.096 bytes
page_count = 61.440

main DB bytes = 4.096 × 61.440
              = 251.658.240 bytes
              = 240 MiB

freelist pages = 2.048
freelist bytes = 2.048 × 4.096
               = 8.388.608 bytes = 8 MiB

DB  = 240 MiB
WAL = 16 MiB
SHM = 32 KiB = 0,03125 MiB
Files = 750 MiB

Snapshot sum = 240 + 16 + 0,03125 + 750
             = 1.006,03125 MiB
```

Các MiB ở đây là bội 1.048.576 bytes. `WAL` có thể thay đổi nhanh theo workload/checkpoint. **Không trừ freelist** khi tính disk file snapshot; freelist pages vẫn thuộc file chính.

### 25.3. Query Q1 đúng

```sql
SELECT noteId, title, updatedAtMs
FROM notes
WHERE accountId = ?
  AND isRead = 0
ORDER BY updatedAtMs DESC, noteId DESC
LIMIT 50;
```

Điều kiện account/read đặt trong SQL, không lọc bằng Kotlin sau khi tải toàn bộ database. Nếu app hỗ trợ tombstone, thêm `AND deletedAtMs IS NULL` và đánh giá lại index/query plan.

### 25.4. Candidate index

```sql
CREATE INDEX idx_notes_account_unread_recent
ON notes (
  accountId ASC,
  isRead ASC,
  updatedAtMs DESC,
  noteId DESC
);
```

`accountId/isRead` là equality predicates, `updatedAtMs/noteId` là ordering. Kết quả `EXPLAIN QUERY PLAN` **phải đọc từ thiết bị**, không thể ghi chắc `SEARCH` chỉ vì vừa tạo index; SQLite optimizer chọn theo data/engine.

### 25.5. Tính toán hiệu năng

```text
Giảm p95 V1 → V2:
  210 - 35 = 175 ms
  175 / 210 × 100 = 83,333...%
  Speedup 210 / 35 = 6 lần

Giảm p95 chỉ projection V1 → V1b:
  210 - 170 = 40 ms
  40 / 210 × 100 ≈ 19,05%

Tăng W1 p95 V1 → V2:
  16 - 12 = 4 ms
  4 / 12 × 100 = 33,333...%

Giảm throughput W2:
  1.000 - 910 = 90 rows/s
  90 / 1.000 × 100 = 9%

DB growth:
  255 - 240 = 15 MiB
  15 / 240 × 100 = 6,25%
```

V2 đáp ứng **ba budget trong đề**: Q1 p95 35 ≤ 60; W1 p95 16 ≤ 25; DB growth 6,25% ≤ 10%. Tuy nhiên còn chi phí migration 7,2 s và W2 throughput giảm 9%. Chưa có benchmark thật trên nhiều thiết bị, test Room migration toàn dữ liệu hay end-to-end UI measurement; do đó kết luận đúng là **V2 đáng thử thêm**, chưa phải “ship ngay”.

### 25.6. Kết luận chính sách để viết trong báo cáo

```text
Decision (provisional): TEST V2 FURTHER

Evidence (synthetic for lesson):
  - Q1 p95: 210 -> 35 ms
  - W1 p95: 12 -> 16 ms
  - DB main: 240 -> 255 MiB
  - W2 throughput: 1000 -> 910 rows/s

Open risks:
  - Migration p95 on low-end devices is unknown
  - User-visible Compose latency not measured
  - Query plans may differ across Android SQLite versions
  - Room/Outbox/Attachment integrity needs real test
  - No real device benchmark evidence yet

Release gate:
  - Reproducible device benchmarks
  - Correct account/notes/outbox migration
  - No unexpected write regressions
  - Staged rollout/observability strategy
```

**Nếu projection riêng đạt budget trên thiết bị thật**, ưu tiên giữ schema và tránh chi phí index/migration không cần thiết.

## 26. Câu hỏi tự kiểm tra

**1. Vì sao phải đo trước khi đổi cấu trúc lưu?**  
Vì UI chậm có thể do SQL, Room Flow, Compose, I/O contention hay thiết bị, không nhất thiết do schema.

**2. Baseline phải ghi những gì?**  
Workload/SQL, data profile, device/API/build, cache policy, sample count, p50/p95, query plan, file bytes và correctness.

**3. Tại sao dataset 100 rows không đủ?**  
Planner/cache/scan trên bảng nhỏ có thể khác mạnh so với 60.000 rows và long-tail body.

**4. Q1 trong bài là gì?**  
Danh sách chưa đọc của account A, sắp `updatedAtMs DESC,noteId DESC`, 50 rows đầu.

**5. Q2 khác Q1 chỗ nào?**  
Q2 mở một note cụ thể và cần body, trong khi Q1 chỉ cần preview columns.

**6. COUNT(notes)=60k có nghĩa 60k unread không?**  
Không. Tổng unread 15k, account A unread 12k.

**7. Vì sao phải ghi accountId trong mọi query?**  
Để ngăn trộn/lộ ghi chú giữa tài khoản A và B.

**8. `SELECT *` có thể làm list chậm thế nào?**  
Trả body/metadata dài không dùng, tăng I/O và cursor/mapping bytes.

**9. Có thể dùng `take(50)` sau query lấy 12k rows không?**  
Không tốt; đưa `LIMIT 50` vào SQL để giảm work.

**10. `EXPLAIN QUERY PLAN` đo được gì?**  
Kế hoạch scan/search/index/sort dự kiến, **không phải** milliseconds thực.

**11. `SCAN` luôn là lỗi không?**  
Không, table nhỏ/full scan có thể hiệu quả; phải đo.

**12. `SEARCH USING INDEX` luôn nhanh hơn không?**  
Không; cần xét selectivity, table lookups, cache, sort và device.

**13. `COVERING INDEX` nghĩa gì?**  
Query có thể lấy những cột cần thiết từ index theo plan, giảm table lookup trong một số trường hợp.

**14. `USE TEMP B-TREE FOR ORDER BY` gợi ý gì?**  
SQLite đang cần cấu trúc sort tạm; có thể cần index/query phù hợp nếu đo cho thấy tốn kém.

**15. Index candidate của Q1 có thứ tự cột nào?**  
`(accountId,isRead,updatedAtMs DESC,noteId DESC)`.

**16. Vì sao đặt noteId làm tie-breaker?**  
Để thứ tự ổn định khi nhiều note có cùng updatedAtMs.

**17. Index có làm insert/update miễn phí không?**  
Không. Index phải được duy trì, có thể tăng W1/W2 latency và database size.

**18. `page_size` cho biết gì?**  
Số byte cho một SQLite database page.

**19. `page_count` cho biết gì?**  
Số pages của database file theo connection state.

**20. `freelist_count` có nghĩa file sẽ nhỏ lại ngay không?**  
Không. Pages vẫn nằm trong DB và có thể tái sử dụng; không mặc định được trả về filesystem.

**21. WAL có phải outbox để gửi server không?**  
Không. WAL là SQLite journaling; outbox là ứng dụng lưu operation đồng bộ.

**22. DB file 240 MiB có bao gồm 750 MiB attachments ngoài DB không?**  
Không.

**23. Tổng attachments 3.000 × 256 KiB bằng bao nhiêu?**  
750 MiB.

**24. Vì sao không lấy median body 2 KiB × 60k làm tổng?**  
Vì phân phối lệch và long-tail; cần tổng byte thực `SUM(LENGTH(...))`.

**25. `LENGTH(body)` có chắc là bytes UTF-8 không?**  
Không với TEXT; dùng biểu diễn BLOB phù hợp/đúng SQLite encoding để đếm bytes.

**26. Vì sao `System.currentTimeMillis` không lý tưởng cho duration nhỏ?**  
Đó là wall-clock có thể điều chỉnh; dùng monotonic clock.

**27. `BenchmarkRule.measureRepeated` đo gì?**  
Code block ở microbenchmark trên Android, có warmup/repetitions/tooling, không tự đo Compose UI toàn hành trình.

**28. Vì sao phải consume Cursor?**  
Tạo cursor không đảm bảo đã đọc hết rows; cần traverse/mapping đúng boundary.

**29. Room QueryCallback có phải duration profiler không?**  
Không; callback nhận thông tin executed SQL và có overhead.

**30. Database Inspector có nên là nguồn p95 release cuối cùng?**  
Không; debug/inspector có thể thay đổi performance.

**31. Keyset hơn OFFSET sâu ở điểm nào?**  
Dùng anchor sort key thay vì bỏ qua nhiều kết quả; cần stable order và cursor semantics.

**32. `PagingSource` có mặc định đảm bảo keyset không?**  
Không; tùy implementation/query, phải đo/policy riêng.

**33. Vì sao Room Flow có thể requery nhiều lần?**  
Table invalidation sau update và các lần subscription/recreation.

**34. `distinctUntilChanged` có chắc tránh SQL chạy lại không?**  
Không, nó có thể chỉ bỏ các emissions bằng nhau.

**35. SQL p95 12 ms nhưng UI vẫn lag phải làm gì?**  
Đo mapping/StateFlow/Compose frame và Perfetto/Macrobenchmark.

**36. p95 tổng có bằng tổng các p95 phần không?**  
Không nói chung; phải đo end-to-end distribution.

**37. Vì sao 2.000 pending outbox quan trọng khi migration?**  
Vì mất queue có thể mất offline edits và tạo sync không nhất quán.

**38. `fallbackToDestructiveMigration` có phù hợp để cứu migration lỗi không?**  
Không khi phải bảo toàn note/outbox; nó có thể xóa dữ liệu.

**39. Index-only migration cần kiểm nội dung không?**  
Có, counts/owner/content/outbox và schema validation.

**40. Trong bảng giả lập, V2 p95 giảm mấy ms?**  
175 ms.

**41. V2 p95 Q1 giảm bao nhiêu phần trăm?**  
Khoảng 83,33%.

**42. V2 W1 p95 tăng bao nhiêu?**  
4 ms, khoảng 33,33%.

**43. DB main tăng bao nhiêu?**  
15 MiB, tương ứng 6,25%.

**44. W2 throughput giảm bao nhiêu?**  
9% từ 1.000 xuống 910 rows/s.

**45. V2 đạt budget giả định có đồng nghĩa đã nên release không?**  
Không; còn cần real-device results, migration safety, UI measurement và monitoring.

**46. Tại sao SQL projection V1b cần đo riêng?**  
Để biết lợi ích của sửa query không làm migration, tránh quy hết cho index.

**47. Migration 7,2 s có làm mỗi lần query chậm 7,2 s không?**  
Không. Đó là chi phí upgrade riêng, không cộng vào mọi Q1 warm.

**48. Khi nào chuyển attachment BLOB sang file đáng xem xét?**  
Khi đo thấy BLOB trong DB gây I/O/WAL/backup cost đáng kể và đã thiết kế atomicity/recovery/backup.

**49. Vì sao test mỗi variant cần cùng data profile?**  
Để hiệu số do code/index thay đổi, không do dữ liệu/bộ cache khác.

**50. Kết luận tốt khi chưa đủ bằng chứng là gì?**  
Giữ schema hiện tại/hoãn migration, thu thêm số đo ở đúng workload/device trước khi quyết.

## 27. Tài liệu tham khảo chính thức

### Android Developers — SQLite, Room và hiệu năng

- [Best practices for SQLite performance](https://developer.android.com/topic/performance/sqlite-performance-best-practices) — projection, `LIMIT`, parameters, index và tools như `EXPLAIN QUERY PLAN`.
- [Database Inspector](https://developer.android.com/studio/inspect/database) — xem schema, dữ liệu, chạy SQL/Room DAO trong Android Studio, giới hạn tooling.
- [Room — Introduction](https://developer.android.com/training/data-storage/room) — ORM, entities, DAOs, architecture.
- [Room @Index](https://developer.android.com/reference/androidx/room/Index) — composite index, order và Room schema metadata.
- [RoomDatabase.Builder](https://developer.android.com/reference/androidx/room/RoomDatabase.Builder) — `setQueryCallback`, journal mode, migration registration.
- [Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions) — migration paths, auto/manual migrations và destructive fallback warnings.
- [MigrationTestHelper](https://developer.android.com/reference/androidx/room/testing/MigrationTestHelper) — kiểm schema migration theo Room version.
- [Testing Room database](https://developer.android.com/training/data-storage/room/testing-db) — instrumentation/in-memory databases.
- [Room observable queries](https://developer.android.com/training/data-storage/room/async-queries) — `Flow`, quan sát biến động data.
- [Android Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview) — tải dữ liệu theo trang, integration với UI.

### SQLite core — query plan và storage

- [EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html) — `SCAN`, `SEARCH`, temporary B-tree, định dạng output chỉ để debug.
- [SQLite PRAGMA statements](https://www.sqlite.org/pragma.html) — `page_size`, `page_count`, `freelist_count`, `journal_mode`.
- [SQLite Write-Ahead Logging](https://www.sqlite.org/wal.html) — WAL files, readers/writers, checkpoint và file-size behavior.
- [SQLite Query Optimizer Overview](https://www.sqlite.org/optoverview.html) — index selection, WHERE predicates, sort.
- [SQLite DBSTAT Virtual Table](https://www.sqlite.org/dbstat.html) — page allocation analysis khi SQLite build hỗ trợ, không phải API bắt buộc trên mọi Android device.

### Benchmark và user-visible performance

- [Microbenchmark overview](https://developer.android.com/topic/performance/benchmarking/microbenchmark-overview) — đo code nóng trên thiết bị, warmup/cache/thermal pitfalls.
- [BenchmarkRule API](https://developer.android.com/reference/androidx/benchmark/junit4/BenchmarkRule) — `measureRepeated` cho Kotlin.
- [Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) — đo user journeys trong app.
- [Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics) — startup và frame timing metrics.
- [UI jank detection](https://developer.android.com/studio/profile/jank-detection) — System Trace/Perfetto, main thread và frames.
- [Compose performance](https://developer.android.com/develop/ui/compose/performance) — state reads, recomposition/scroll performance.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room local source of truth và synchronization.
- [WorkManager guide](https://developer.android.com/topic/libraries/architecture/workmanager) — background sync constraints và retry.
- [Security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — tránh rò data/PII và kiểm dữ liệu qua account boundaries.

**Điều cần ghi nhớ:** **Đo trước, đổi cấu trúc sau.** Với Android/Kotlin/Room, hãy xác định **workload**, đếm **rows và bytes**, xem **EXPLAIN QUERY PLAN**, đo **latency p50/p95 của query/cursor trên thiết bị**, và tách **database chính, WAL/SHM, attachment files**. Khi thử projection/index/paging, luôn so **cùng dữ liệu, câu truy vấn, sort/limit, thiết bị, cache policy**; đo cả **write overhead, disk growth và migration time**. Nếu chỉ sửa query đã đạt budget, giữ schema là một kết quả tốt. Nếu phải migrate, **correctness của note/account/outbox/attachments là bắt buộc**: kết quả nhanh hơn nhưng làm mất dữ liệu không phải cải tiến hiệu năng. Cuối cùng, **một số đo SQL không chứng minh UI mượt**; dùng Macrobenchmark/Perfetto khi câu hỏi nằm ở trải nghiệm người dùng và chỉ tuyên bố “đã đo” khi có báo cáo thật, không dùng số liệu giả lập của bài học.








