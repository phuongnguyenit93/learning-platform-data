# Chọn ranh giới công bố theo bản ghi, khối hoặc toàn công việc

> **Chương:** Công bố đầu ra  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **ranh giới xử lý** (processing boundary), **ranh giới ghi bền vững** (durability boundary), **ranh giới commit** và **ranh giới công bố** (visibility/publication boundary).
2. Mô tả tác động của việc công bố **theo từng bản ghi**, **theo khối/chunk**, hoặc **một lần cho toàn công việc/job/run** tới độ trễ, tính toàn vẹn kết quả, khả năng kiểm chứng, retry và chi phí.
3. Chọn ranh giới công bố phù hợp với **output contract**: event log append-only, materialized upsert, file partitions, snapshot toàn kỳ, dashboard tạm thời hoặc báo cáo kế toán phải đủ nguồn.
4. Giải thích tại sao **ghi một tệp**, **đóng một chunk**, **commit một DB transaction**, **ACK một offset** và **publish một manifest** không tự tương đương với nhau.
5. Thiết kế cơ chế **staging → validate → commit → publish** cùng **runId/source cut/rule version/output revision**, kiểm soát duplicate attempts và kết quả một phần sau crash.
6. Viết ví dụ **Java 17 chạy độc lập** mô phỏng ngắt khi đã xử lý bốn bản ghi, so sánh dữ liệu người đọc thấy tại ba ranh giới và xác minh replay an toàn.
7. Nhận biết những khác biệt khi pipeline dùng **batch, micro-batch, event-time windows, incremental CDC, distributed workers, multi-sink publication** hoặc có late events/corrections.
8. Xây dựng test, metric và quy trình đối soát theo **số bản ghi, số nhóm, tổng tiền, phiên bản, tính đầy đủ nguồn và ranh giới được phép quan sát**.

## 2. Bài toán: kết quả đúng nhưng bị nhìn thấy quá sớm

Một pipeline đọc sự kiện thanh toán từ một snapshot bất biến, thực hiện:

~~~text
Source → validate → normalize → filter CAPTURED → dedup
       → groupBy(accountId, minuteStartUtc)
       → sum/count → publish output
~~~

Giả sử tập nguồn có **9 bản ghi**, trong đó **8 CAPTURED** hợp lệ và **1 FAILED** bị loại khỏi KPI đã thu:

| Vị trí nguồn | eventId | accountId | Trạng thái | amountVnd | Phút UTC |
| ---: | --- | --- | --- | ---: | --- |
| 0 | E01 | A | CAPTURED | 100000 | 10:00 |
| 1 | E02 | B | CAPTURED | 70000 | 10:00 |
| 2 | E03 | A | CAPTURED | 50000 | 10:00 |
| 3 | E04 | B | CAPTURED | 40000 | 10:00 |
| 4 | E05 | A | FAILED | 90000 | 10:01 |
| 5 | E06 | A | CAPTURED | 30000 | 10:01 |
| 6 | E07 | B | CAPTURED | 10000 | 10:01 |
| 7 | E08 | A | CAPTURED | 20000 | 10:01 |
| 8 | E09 | B | CAPTURED | 5000 | 10:01 |

Tất cả event times thuộc ngày **29/11/2026 UTC**. `eventId` là duy nhất trong snapshot ví dụ; nếu nguồn thực có delivery lặp, cần **dedup trước khi tính đóng góp hoặc tại sink bằng identity bền vững**. `FAILED` không phải một khoản tiền bị xóa âm: theo hợp đồng minh họa, nó không tham gia KPI CAPTURED.

Kết quả **cuối cùng khi nguồn đã đầy đủ**:

| GroupKey | count | totalVnd |
| --- | ---: | ---: |
| A / 10:00 | 2 | 150000 |
| B / 10:00 | 2 | 110000 |
| A / 10:01 | 2 | 50000 |
| B / 10:01 | 2 | 15000 |
| **Toàn kỳ** | **8** | **325000** |

Bất biến nguồn:

\[
9\ \text{source records}
=8\ \text{CAPTURED hợp lệ}+1\ \text{FAILED}.
\]

\[
100000+70000+50000+40000+30000+10000+20000+5000
=325000\ \mathrm{VND}.
\]

Hãy xét một lỗi **sau khi xử lý xong vị trí nguồn 0–3**, trước vị trí 4. Khi đó trong bộ nhớ đã có **4 CAPTURED**, tổng **260000 VND**. Có thể người tiêu dùng báo cáo đã nhìn thấy:

- **Công bố theo bản ghi:** 4 bản ghi, 260000 VND.
- **Công bố theo khối 3 bản ghi nguồn:** chỉ khối đầu tiên (vị trí 0–2), 3 CAPTURED, 220000 VND; vị trí 3 chưa thuộc khối hoàn tất.
- **Công bố toàn job:** chưa có snapshot cuối được công bố từ run này, nên **không có dữ liệu mới của run**; nếu đã có snapshot phiên bản trước, người đọc vẫn thấy phiên bản trước.

Ba trạng thái này không nhất thiết là lỗi. Điều quyết định là **người đọc có được thông báo rõ dữ liệu đang PARTIAL/PROVISIONAL hay được phép coi là FINAL hay không**.

## 3. Bốn ranh giới không được đánh đồng

### 3.1. Xử lý xong một bản ghi

*Processing completion* có thể chỉ nghĩa handler đã tính toán xong trong heap:

~~~java
Summary next = add(summary, payment);
~~~

Nếu JVM crash trước khi ghi trạng thái bền vững, kết quả có thể mất. `map/filter/reduce` chạy xong không đồng nghĩa output đã đến sink.

### 3.2. Ghi bền vững

*Durability* nghĩa là dữ liệu đã được lưu theo các cam kết của hệ thống lưu trữ và có thể phục hồi theo fault model đã định. Ví dụ:

- Database transaction đã commit bền vững theo cấu hình DB.
- Object đã được lưu và xác minh thành công trong object store.
- Changelog/state checkpoint được ghi bền vững.
- Tệp/manifest được flush/sync theo protocol và loại storage phù hợp.

**Ghi vào buffer, gọi `write()` thành công hoặc thấy tệp trong thư mục không tự bảo đảm sống sót sau mất điện.** Phải dùng contract của filesystem/object store/DB cụ thể.

### 3.3. Commit

*Commit* là việc chấp nhận một kết quả/attempt/transaction vào lịch sử hợp lệ. Có thể là:

- Commit transaction một hàng hoặc nhiều hàng trong DB.
- Chốt một partition attempt làm **winner**, loại attempts còn lại.
- Commit checkpoint gồm source position và keyed state.
- Chốt một output manifest/run version.

Commit của một thành phần **không tự bao phủ thành phần khác**. Ví dụ database đã commit nhưng nguồn chưa được ACK; khi replay phải giữ output idempotent. Một `Map.copyOf` không phải commit bền vững.

### 3.4. Công bố

*Publication/visibility* là thời điểm **consumer được phép nhìn thấy và sử dụng** một output như một phần của contract. Một số hệ có dữ liệu lưu ở staging từ lâu trước khi publish.

~~~mermaid
flowchart LR
    I["Input snapshot / offsets"] --> P["Parse + validate + transform"]
    P --> S["Write staging / durable state"]
    S --> V["Verify counts, sums, schema, versions"]
    V --> C["Commit winner / transaction"]
    C --> U["Publish visible result"]
    U --> R["Consumer / dashboard / API"]
~~~

Các bước có thể được gộp ở một transaction đơn giản, nhưng không được **mặc định** rằng đã ghi staging tức là đã công bố. Thiết kế cần chỉ rõ đường người đọc sử dụng và các chỉ số `IN_PROGRESS / PARTIAL / FINALIZED / SUPERSEDED`.

## 4. Ba lựa chọn ranh giới công bố

### 4.1. Công bố theo bản ghi (record-level)

Mỗi record hợp lệ được publish ngay sau khi effect của nó được commit an toàn:

~~~text
E01 commit/publish
E02 commit/publish
E03 commit/publish
E04 commit/publish
...
~~~

Phù hợp khi:

- Consumer chấp nhận **dữ liệu tăng dần** hoặc luôn hiểu đầu ra là event stream/changelog.
- Mỗi record có **ID ổn định**, apply có idempotency.
- Các record tương đối độc lập, hoặc transaction của từng record được bảo đảm.
- Yêu cầu độ trễ thấp, gần real time.

Đánh đổi:

- Độc giả có thể nhìn thấy **một phần của ngày hoặc một phần của nhóm**.
- Nhiều transactions/requests nhỏ, chi phí overhead cao.
- Các update nhiều hàng cần cơ chế riêng để tránh snapshot nửa cập nhật.
- “Record đã thấy” **không** bảo đảm “toàn nguồn đã được xử lý”.
- Nếu ghi sớm một bản tổng tạm, phải dùng versioned upsert hoặc delta có change ID; không cộng các **tổng thay thế** như khoản mới.

### 4.2. Công bố theo khối (chunk/micro-batch/partition)

Gộp nhiều source records hoặc nhiều output records thành một đơn vị **hoàn tất** rồi cho consumer nhìn thấy cùng nhau:

~~~text
source records 0..2 → chunk 0 commit/publish
source records 3..5 → chunk 1 commit/publish
source records 6..8 → chunk 2 commit/publish
~~~

Phù hợp khi:

- Cần giảm overhead ghi/commit.
- Consumer chấp nhận kết quả **tăng theo chunk**.
- Một chunk có thể được ghi/commit bằng transaction hoặc **một object bất biến + publish marker**.
- Retry theo chunk có **định danh và commit winner**.

Nhưng chunk là khái niệm phải chốt bằng contract:

- **Chunk nguồn**: tập bản ghi theo source partition và source range.
- **Chunk output**: một file/DB transaction với số dòng theo batch writer.
- **Micro-batch theo thời gian xử lý**: các event được gom theo tick/size.
- **Window theo event time**: tất cả event liên quan một khoảng thời gian nghiệp vụ.

Chúng **không tương đương**. Một micro-batch có thể chứa nhiều event-time windows; một window có thể nhận dữ liệu từ nhiều micro-batches.

Nếu một chunk được ghi thành **nhiều lệnh không nằm trong cùng transaction**, nó **không tự có công bố nguyên khối**. Consumer có thể thấy phần đầu của chunk nếu được phép đọc trực tiếp từ những hàng đã commit riêng.

### 4.3. Công bố toàn công việc (job/run-level)

Toàn bộ job xuất dữ liệu vào **staging**, kiểm tra đủ mọi partition và bất biến, rồi công bố **một version/manifest**:

~~~text
Run R42:
    stage part-000
    stage part-001
    stage part-002
    validate expected source cut + rules + counts/sums
    choose winning attempts
    publish manifest R42
~~~

Phù hợp khi:

- Báo cáo ngày/tháng, snapshot kế toán, bảng sự thật toàn kỳ.
- Consumer yêu cầu **một bộ dữ liệu hoàn chỉnh, không nửa kỳ**.
- Có thể chấp nhận độ trễ chờ job hoàn tất.
- Cần thay thế atomically một báo cáo cũ bằng **một phiên bản mới**.

Đánh đổi:

- Output mới chưa thấy trước khi job kết thúc.
- Nếu một partition rất chậm, toàn bộ job bị chặn.
- Staging giữ bytes/trạng thái tới lúc commit, cần ngân sách lưu trữ và dọn dẹp.
- Nếu không có cơ chế publish atomic thực tế, đổi nhãn `FINAL` sau khi nhiều bảng đã lộ dữ liệu từ trước **không thể xóa được cửa sổ đọc dở**.

**Kỹ thuật thường dùng:** ghi một số lượng part files bất biến và làm **một thao tác thay con trỏ/manifest version** mà mọi readers tuân theo. Atomicity ở cấp publication pointer khác với việc mọi part file được ghi trong cùng một filesystem transaction.

## 5. Bảng so sánh để chọn ranh giới

| Tiêu chí | Theo bản ghi | Theo khối | Toàn job |
| --- | --- | --- | --- |
| Độ trễ dữ liệu mới | Thấp | Trung bình, theo kích thước/tần suất chunk | Chờ đủ job |
| Kết quả người đọc thấy khi crash giữa job | Phần đã commit | Các chunk đã commit | Snapshot trước hoặc chưa có run mới |
| Atomicity cần chứng minh | Từng effect/record | Từng chunk | Một tập toàn run nhìn thấy |
| Đối soát trước khi nhìn thấy | Theo record, thường chưa đủ toàn kỳ | Theo chunk, chưa chắc đủ toàn nguồn | Có thể đối soát đủ run trước publish |
| Overhead requests/commits | Cao nếu mỗi record một request | Giảm nhờ batching | Stage + một lần publish metadata |
| Khả năng rollback kết quả đã thấy | Cần retraction/correction | Cần thay chunk/revision | Thay/revert manifest version |
| Retry identity | Event/operation ID | Run + source partition + chunk ID | Run/version + commit manifest |
| Phù hợp consumer | Stream/changelog | Incremental downstream | Snapshot/report nguyên vẹn |
| Late events/corrections | Delta/upsert rõ | Chunks bổ sung/correction | Recompute hoặc snapshot version mới |
| Backpressure | Giới hạn số write in-flight | Bounded chunk queues | Giới hạn staging/task slots |
| Nhược điểm chính | Đọc nhầm partial thành final | Chunk không đồng nghĩa toàn kỳ | Latency và straggler |

Một **file 10 GB** chưa chắc là một chunk có thể commit nguyên tử trên storage; một **DB transaction** có thể chứa 1000 records và cho atomic visibility trong DB nhưng không atomic trên một hệ phân tán ngoài DB. Luôn đo/kiểm chứng **contract của sink**.

## 6. Chọn theo yêu cầu người dùng kết quả

### 6.1. Đầu ra là event log hay bảng tổng hợp?

- **Event log append-only:** record-level thường tự nhiên. Mỗi event có ID ổn định; consumer tự duy trì watermark/cut nếu cần tổng toàn kỳ.
- **Bảng KPI tăng dần:** per-key upsert sau mỗi event hoặc chunk, kèm `outputRevision`/`isFinal` và source progress.
- **Báo cáo tài chính cuối ngày:** thường cần job-level snapshot, tránh để người dùng tải báo cáo thiếu một phần nguồn.
- **Bảng enrichment tạm:** chunk publication có thể phù hợp nếu downstream chấp nhận lỗ hổng có báo trạng thái và tham chiếu nguồn.
- **Dashboard thời gian thực:** record/chunk publication với thông báo provisional và chính sách late correction.
- **Dữ liệu machine learning cho một lần training:** snapshot/run-level giúp tái lập feature set và tránh train trên nửa tập.

Không có một ranh giới “nhanh và đúng cho tất cả”. Yêu cầu **completeness, freshness, consistency, latency và fault tolerance** quyết định trước.

### 6.2. Phép toán có độc lập giữa bản ghi không?

Một phép `map/filter` thuần có thể publish per-record với identity ổn định. Nhưng:

- **Group-by sum/count:** mỗi input góp vào một accumulator; snapshot giữa chừng là *partial aggregate*.
- **Top-K:** một item mới có thể thay đổi toàn bộ danh sách top; output record cũ có thể cần retract.
- **Join:** một event có thể chưa đủ hai phía để quyết định match; cần pending state và lateness policy.
- **Session window:** event muộn có thể **gộp hai session đã publish**.
- **CDC UPDATE chuyển key:** phải rút khỏi group cũ và cộng vào group mới; công bố từng hàng riêng có thể tạo **trạng thái nửa correction**.
- **Global sort:** chỉ nối từng chunk đã sort không tạo thứ tự toàn cục.

Khi phép toán **không hoàn chỉnh tại record/chunk**, công bố sớm vẫn có thể đúng **nếu output contract là changelog/provisional**, nhưng sai nếu được quảng bá như một snapshot final không thể thay đổi.

### 6.3. Bốn câu hỏi trước khi chọn

1. **Consumer cần thấy bao sớm?** Sớm nhất từng event, chờ vài giây, hay chỉ lúc đủ dữ liệu?
2. **Consumer có chấp nhận partial không?** Nếu có, phải đọc được trạng thái, source cut và revision.
3. **Đơn vị có thể commit an toàn là gì?** Một record, một transaction chunk, một immutable partition file hay một atomic manifest pointer?
4. **Sau crash/retry/correction, làm sao thu hồi hoặc thay dữ liệu đã thấy?** Identity/idempotency, tombstone, versioned upsert, retract hoặc snapshot replacement.

Nếu không trả lời được câu 4, việc chọn record-level publication chỉ vì latency thấp là rất rủi ro với KPI tiền tệ.

## 7. Ranh giới công bố và tiến trình nguồn

### 7.1. ACK/offset không phải nhãn FINAL

Trong một nguồn at-least-once, ACK/commit source progress phải dựa trên **điểm đã xử lý an toàn theo contract**. Ranh giới công bố có thể là **sau đó**:

~~~text
Read source chunk
Compute and write durable staging
Checkpoint source progress consistently with durable state
...
After all chunks:
Validate and publish manifest R42
~~~

Với một run-level snapshot, việc đã checkpoint các chunks vào staging **không có nghĩa dữ liệu đã lộ cho consumer**. Nó chỉ giúp job phục hồi mà không phải tính lại mọi thứ.

Nếu source ACK trước khi có dữ liệu bền vững đủ tái lập phần việc, crash có thể làm mất đóng góp. Nếu sink đã commit nhưng source chưa ACK, replay có thể gửi lại: cần **idempotency** ở record/chunk/manifest.

### 7.2. Offset theo partition và lỗ hổng xử lý

Giả sử offsets 10,11,12 cùng source partition:

~~~text
10: processed and safely staged
11: failed before safe stage
12: processed and safely staged
~~~

Không được commit một **next offset** ngầm nói rằng tất cả qua 12 đã hoàn tất nếu 11 còn lỗ hổng. Khi xử lý nhiều task bất đồng bộ, cần theo dõi **highest contiguous completed position**, hoặc dùng checkpoint/state progress chính thức của engine.

Với job có nhiều partitions, phải chốt một **vector of source positions/snapshot identity** và kiểm tra completeness trước publication; một số offset duy nhất không đại diện mọi partition.

### 7.3. Tiến trình xử lý không phải tính đầy đủ của kết quả

Các trạng thái nên được tách rõ:

| Trạng thái | Cái gì đã hoàn tất? | Có được consumer coi là báo cáo cuối? |
| --- | --- | --- |
| `RECEIVED` | Đã nhận input | Không |
| `PROCESSED` | Handler đã tính trong worker | Không |
| `STAGED` | Đã lưu tạm, có thể khôi phục theo contract | Không |
| `PARTIAL_PUBLISHED` | Một phần được nhìn thấy có đánh dấu | Không |
| `VALIDATED` | Đã kiểm tra invariant trong phạm vi định nghĩa | Chưa, nếu chưa commit/publication |
| `COMMITTED` | Kết quả/attempt được chấp nhận | Chỉ khi publication contract cho phép |
| `PUBLISHED` | Consumer được đọc version hợp lệ | Có, nếu version là final |
| `SUPERSEDED` | Có version mới thay thế | Không dùng như version mới nhất |

**Metadata phải nói rõ ranh giới và phiên bản**. Nếu dashboard thiếu `PARTIAL/FINAL`, người dùng dễ hiểu **260000 VND đã nhìn thấy** là doanh thu cuối ngày trong khi nguồn đúng phải là **325000 VND**.


## 8. Thiết kế commit và publication theo đơn vị được chọn

### 8.1. Contract của một đơn vị công bố

Dù chọn record, chunk hay job, một đơn vị output nên có metadata:

~~~text
publicationUnit:
    publicationId       # ID ổn định qua retry
    runId / sourceCut    # nguồn mà kết quả đại diện
    schemaVersion
    ruleVersion
    referenceVersion
    outputMode           # append / delta / upsert / snapshot
    status               # STAGED / COMMITTED / PUBLISHED / SUPERSEDED
    completeness         # PARTIAL / FINAL; phạm vi dữ liệu đã bao phủ
    rowCount / groupCount
    sumVnd / checksum    # chỉ khi phù hợp contract
    sourcePartition/range
    outputRevision
    committedAt          # metadata phục vụ audit, không phải event time
~~~

Chỉ có `rowCount` hoặc `checksum` riêng lẻ không chứng minh nghiệp vụ đúng; cần biết **rowCount của tập nào** và có đủ input partitions/validations không.

### 8.2. Record-level: ledger theo event/operation ID

Một hệ record-level có thể ghi canonical event vào bảng có `UNIQUE(sourceNamespace,eventId)`. Nếu replay cùng eventId, insert lặp không thêm bản ghi mới. Nếu payload khác cùng ID, cần báo conflict hoặc business revision policy.

Nếu đồng thời cộng vào materialized sum/count, ghi **event ledger và aggregate update trong cùng transaction** hoặc chọn cách **recompute aggregate từ canonical events**. Nếu hai việc commit tách nhau, crash sau ledger trước aggregate có thể làm mất đóng góp khi replay; crash sau aggregate trước ledger có thể cộng hai lần.

Từng record đã publish không làm một snapshot **toàn kỳ** tự hoàn chỉnh. Consumer cần biết watermark/source cut và có thể phải chờ tín hiệu hoàn tất.

### 8.3. Chunk-level: commit nguyên khối là yêu cầu phải chứng minh

Hai cách thường gặp:

- **Database transaction:** tất cả rows thuộc chunk được ghi trong một transaction; chỉ sau COMMIT chúng mới lộ ra theo isolation của DB.
- **Object storage/files:** ghi chunk vào một object key bất biến trong staging, xác minh hash/size rồi xuất **commit marker** hoặc thêm object đó vào manifest mà consumer tuân theo.

Nếu batch writer chia một chunk 1000 rows thành 10 requests và mỗi request tự commit, người đọc có thể thấy 100 rows đầu trước khi đủ 1000. Khi đó “chunk 1000 records” chỉ là **đơn vị buffer**, không phải **ranh giới publication**.

Một chunk có thể chứa 0 CAPTURED sau filter; vẫn cần đánh dấu nguồn chunk **đã xử lý hợp lệ** để completeness manifest không tưởng nhầm thiếu input.

### 8.4. Job-level: atomic switch của snapshot pointer

Một mô hình snapshot:

~~~text
Published pointer -> R41 (report hôm qua)

Run R42:
    stage R42/part-000
    stage R42/part-001
    stage R42/part-002
    validate 3/3 partitions + source cut + totals
    commit R42 manifest
    atomically switch published pointer R41 -> R42

Reader:
    lấy pointer một lần -> dùng cùng manifest/parts của version đó
~~~

Điều kiện quan trọng:

- Mọi part mà manifest tham chiếu đã tồn tại và có thể đọc theo storage contract.
- Manifest bất biến sau commit hoặc có version/hash cố định.
- Thay pointer phải có atomic/conditional update (ví dụ transaction hoặc compare-and-swap) theo storage được dùng.
- Reader phải **pin version** cho một phiên đọc; nếu giữa hai queries reader tự lấy pointer mới, một màn hình có thể trộn R41/R42.
- Retry R42 với một attempt khác không được thay nội dung đã commit một cách lặng lẽ.
- Sau fail/cancel, cần garbage collection staging **chỉ khi** chắc chắn nó không còn được manifest/reader nào tham chiếu.

Một `ATOMIC_MOVE` ở filesystem có hỗ trợ có thể giúp đổi **một đường dẫn**, không tạo transaction trên nhiều files, không bảo đảm cross-volume và không thay thế protocol durability/consumer caching. Một atomic pointer trong RAM Java cũng **không phải** metadata bền vững của cluster.

### 8.5. Reader contract quyết định atomicity thực sự

Việc ghi staging và manifest đúng vẫn vô ích nếu consumer:

- Quét trực tiếp cả thư mục staging.
- Duyệt bucket và lấy mọi part có tên mới nhất mà không qua manifest.
- Đọc một nửa R41, giữa chừng đổi sang R42.
- Xem `PARTIAL_PUBLISHED` như `FINAL`.
- Cộng hai output snapshots R41 và R42 như hai lô giao dịch độc lập.
- Cache pointer quá lâu mà không có freshness/version SLA.

**Nguyên tắc:** thiết kế **người ghi và người đọc cùng một giao thức**. Publication boundary là thuộc tính của *đường nhìn dữ liệu*, không phải chỉ của writer.

## 9. Java 17: mô phỏng ba ranh giới và phục hồi sau ngắt

### 9.1. Phạm vi và giả định mô phỏng

Chương trình `PublicationBoundaryExample.java` chạy trong **một JVM**, sử dụng Java 17 `record`, `Map`, `List` và Stream API. Nó mô phỏng:

1. Input snapshot có **9 records**, 8 CAPTURED duy nhất, tổng đúng **325000 VND**.
2. Cả ba cách công bố xử lý **cùng bốn bản ghi nguồn đầu tiên** rồi giả lập crash.
3. Một **RecordPublisher** lưu từng CAPTURED dưới `eventId`, tránh thêm lại khi replay.
4. Một **ChunkPublisher** chỉ publish **khối đủ 3 bản ghi nguồn**, chunk ID ổn định và idempotent.
5. Một **JobPublisher** không publish R42 trước khi nhận đủ nguồn; lúc hoàn tất, chuyển **một atomic reference** tới snapshot R42.
6. Sau “restart” mô phỏng, đọc lại **toàn bộ 9 source records** để kiểm tra replay không nhân output.
7. Đối soát count/sum từng GroupKey và toàn bộ.

Điều chương trình **không chứng minh**: lưu bền vững khi JVM chết thật, database transactions, atomic file rename, multi-process concurrency, network shuffle, offset/checkpoint hay hiệu ứng exactly-once trên sink thực. Các publisher là **mô hình in-memory về visibility**; production phải hiện thực đúng contract DB/object store/engine.

### 9.2. Code đầy đủ

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public class PublicationBoundaryExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || kind == null || occurredAt == null
                    || amountVnd < 0L
                    || (kind == Kind.CAPTURED
                        && amountVnd == 0L)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) {}

    record Summary(long count, long sumVnd) {

        static Summary one(Event event) {
            return new Summary(1L, event.amountVnd());
        }

        static Summary combine(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.sumVnd(), b.sumVnd())
            );
        }
    }

    static List<Event> captured(List<Event> events) {
        return events.stream()
            .filter(e -> e.kind() == Kind.CAPTURED)
            .toList();
    }

    static Map<GroupKey, Summary> group(
        List<Event> visible
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();
        for (Event event : visible) {
            if (event.kind() != Kind.CAPTURED) {
                continue;
            }

            GroupKey key = new GroupKey(
                event.accountId(),
                event.occurredAt().truncatedTo(
                    ChronoUnit.MINUTES
                )
            );
            result.merge(key,
                Summary.one(event), Summary::combine);
        }
        return Map.copyOf(result);
    }

    static Summary grand(List<Event> visible) {
        return group(visible).values().stream()
            .reduce(new Summary(0L, 0L), Summary::combine);
    }

    static void check(
        List<Event> visible,
        long expectedCount,
        long expectedTotal,
        String label
    ) {
        Summary actual = grand(visible);
        if (!actual.equals(
                new Summary(expectedCount, expectedTotal))) {
            throw new AssertionError(
                label + " -> " + actual
            );
        }
    }

    // Mỗi CAPTURED đã hoàn tất được công bố riêng.
    static final class RecordPublisher {
        private final Map<String, Event> committed =
            new LinkedHashMap<>();

        void processPrefix(List<Event> source, int count) {
            for (int i = 0; i < count; i++) {
                Event event = source.get(i);
                if (event.kind() != Kind.CAPTURED) {
                    continue;
                }

                Event before = committed.putIfAbsent(
                    event.eventId(), event
                );

                if (before != null && !before.equals(event)) {
                    throw new IllegalStateException(
                        "Record ID conflict"
                    );
                }
            }
        }

        List<Event> visible() {
            return List.copyOf(committed.values());
        }
    }

    // Một part được công bố nếu đã xử lý ĐỦ
    // ba source records (không phải ba CAPTURED).
    static final class ChunkPublisher {
        private final int chunkSize;
        private final Map<Integer, List<Event>> committedParts =
            new HashMap<>();

        ChunkPublisher(int chunkSize) {
            if (chunkSize <= 0) {
                throw new IllegalArgumentException(
                    "chunkSize must be positive"
                );
            }
            this.chunkSize = chunkSize;
        }

        private void commitChunk(
            int chunkId, List<Event> sourceRows
        ) {
            List<Event> canonical = List.copyOf(
                captured(sourceRows)
            );

            List<Event> before = committedParts.putIfAbsent(
                chunkId, canonical
            );
            if (before != null && !before.equals(canonical)) {
                throw new IllegalStateException(
                    "Chunk ID conflict"
                );
            }
        }

        void processPrefix(List<Event> source, int count) {
            // Các chunks đã ĐẦY mới có thể publish.
            for (int from = 0;
                    from + chunkSize <= count;
                    from += chunkSize) {
                commitChunk(
                    from / chunkSize,
                    source.subList(from, from + chunkSize)
                );
            }

            // Chunk cuối không đủ size chỉ được chốt
            // khi biết CHẮC source đã kết thúc.
            if (count == source.size()
                    && count % chunkSize != 0) {
                int start =
                    (count / chunkSize) * chunkSize;
                commitChunk(
                    start / chunkSize,
                    source.subList(start, count)
                );
            }
        }

        List<Event> visible() {
            return committedParts.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .flatMap(entry -> entry.getValue().stream())
                .toList();
        }

        int committedChunkCount() {
            return committedParts.size();
        }
    }

    record PublishedSnapshot(
        String version,
        List<Event> events
    ) {
        PublishedSnapshot {
            events = List.copyOf(events);
        }
    }

    // Công bố một pointer tới snapshot hoàn chỉnh.
    static final class JobPublisher {
        private final AtomicReference<PublishedSnapshot>
            current = new AtomicReference<>(
                new PublishedSnapshot(
                    "NONE", List.of()
                )
            );

        void processPrefix(List<Event> source, int count) {
            // Các rows đã tính trước thời điểm này
            // vẫn là staging, CHƯA công bố.
            if (count != source.size()) {
                return;
            }

            List<Event> canonical = captured(source);
            PublishedSnapshot before = current.get();

            if (!before.version().equals("NONE")) {
                if (!before.version().equals("R42")
                        || !before.events().equals(canonical)) {
                    throw new IllegalStateException(
                        "Published version conflict"
                    );
                }
                return; // replay cùng run, no-op
            }

            current.set(new PublishedSnapshot(
                "R42", canonical
            ));
        }

        List<Event> visible() {
            return current.get().events();
        }

        String version() {
            return current.get().version();
        }
    }

    static List<Event> source() {
        return List.of(
            new Event("E01", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 100_000),
            new Event("E02", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:10Z"), 70_000),
            new Event("E03", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:20Z"), 50_000),
            new Event("E04", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:30Z"), 40_000),
            new Event("E05", "A", Kind.FAILED,
                Instant.parse("2026-11-29T10:01:00Z"), 90_000),
            new Event("E06", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:05Z"), 30_000),
            new Event("E07", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:10Z"), 10_000),
            new Event("E08", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:20Z"), 20_000),
            new Event("E09", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:30Z"), 5_000)
        );
    }

    static void print(
        String label, List<Event> events
    ) {
        Summary summary = grand(events);
        System.out.printf(
            "%s count=%d totalVnd=%d%n",
            label, summary.count(), summary.sumVnd()
        );
    }

    public static void main(String[] args) {
        List<Event> input = source();

        RecordPublisher records = new RecordPublisher();
        ChunkPublisher chunks = new ChunkPublisher(3);
        JobPublisher job = new JobPublisher();

        int crashCut = 4;

        // Lần 1: đã đọc/xử lý 4 source records.
        records.processPrefix(input, crashCut);
        chunks.processPrefix(input, crashCut);
        job.processPrefix(input, crashCut);

        check(records.visible(), 4L, 260_000L, "RECORD");
        check(chunks.visible(), 3L, 220_000L, "CHUNK");
        check(job.visible(), 0L, 0L, "JOB");

        System.out.printf(
            "CRASH_CUT processedSource=%d%n", crashCut
        );
        print("RECORD partial", records.visible());
        print("CHUNK partial", chunks.visible());
        print("JOB partial", job.visible());
        System.out.println(
            "JOB partialVersion=" + job.version()
        );

        // Giả lập restart: các committed outputs còn đó
        // và nguồn được replay lại từ đầu.
        records.processPrefix(input, input.size());
        chunks.processPrefix(input, input.size());
        job.processPrefix(input, input.size());

        Map<GroupKey, Summary> expected = Map.of(
            new GroupKey("A",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(2L, 150_000L),
            new GroupKey("A",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(2L, 50_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:00:00Z")),
                new Summary(2L, 110_000L),
            new GroupKey("B",
                Instant.parse("2026-11-29T10:01:00Z")),
                new Summary(2L, 15_000L)
        );

        for (List<Event> visible : List.of(
                records.visible(),
                chunks.visible(),
                job.visible())) {
            if (!group(visible).equals(expected)) {
                throw new AssertionError(
                    "Publication results mismatch"
                );
            }
        }

        if (chunks.committedChunkCount() != 3
                || !job.version().equals("R42")) {
            throw new AssertionError("Commit metadata mismatch");
        }

        System.out.printf(
            "REPLAY sourceRecords=%d capturedUnique=%d%n",
            input.size(), captured(input).size()
        );
        print("RECORD final", records.visible());
        print("CHUNK final", chunks.visible());
        System.out.println(
            "CHUNK committedParts="
                + chunks.committedChunkCount()
        );
        print("JOB final", job.visible());
        System.out.println(
            "JOB finalVersion=" + job.version()
        );

        group(job.visible()).entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Summary> entry) ->
                        entry.getKey().accountId()
                ).thenComparing(
                    entry -> entry.getKey().minuteStartUtc()
                )
            )
            .forEach(entry -> System.out.printf(
                "%s@%s count=%d sumVnd=%d%n",
                entry.getKey().accountId(),
                entry.getKey().minuteStartUtc(),
                entry.getValue().count(),
                entry.getValue().sumVnd()
            ));

        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Lưu thành `PublicationBoundaryExample.java`, có thể biên dịch và chạy trên **Java 17**:

~~~text
javac PublicationBoundaryExample.java
java PublicationBoundaryExample
~~~

Kết quả **dự kiến**:

~~~text
CRASH_CUT processedSource=4
RECORD partial count=4 totalVnd=260000
CHUNK partial count=3 totalVnd=220000
JOB partial count=0 totalVnd=0
JOB partialVersion=NONE
REPLAY sourceRecords=9 capturedUnique=8
RECORD final count=8 totalVnd=325000
CHUNK final count=8 totalVnd=325000
CHUNK committedParts=3
JOB final count=8 totalVnd=325000
JOB finalVersion=R42
A@2026-11-29T10:00:00Z count=2 sumVnd=150000
A@2026-11-29T10:01:00Z count=2 sumVnd=50000
B@2026-11-29T10:00:00Z count=2 sumVnd=110000
B@2026-11-29T10:01:00Z count=2 sumVnd=15000
RECONCILIATION=PASS
~~~

### 9.3. Vì sao 4 bản ghi đã xử lý nhưng chỉ 3 bản ghi được công bố theo chunk?

`ChunkPublisher(3)` công bố theo **khối ba bản ghi nguồn**:

- Khối 0: E01, E02, E03; đủ 3 rows nguồn, đóng góp **220000 VND**.
- E04 là bản ghi đầu của khối 1; chưa đủ 3 rows nguồn nên **chưa publish** tại crash cut.
- Sau khi replay đủ 9 rows, khối 1 chứa E04, E05 FAILED, E06; nó hợp lệ dù chỉ có **2 CAPTURED**.
- Khối 2 chứa E07, E08, E09; đủ 3 CAPTURED.

Định nghĩa này đặc biệt quan trọng: **chunk size tính trên source rows**, không phải số CAPTURED còn lại sau filter. Một chunk không có output CAPTURED vẫn phải có dấu hiệu **đã xử lý nguồn** để kiểm chứng completeness.

### 9.4. Vì sao record-level không cộng trùng sau replay?

`RecordPublisher` lưu canonical events theo `eventId` và dùng `putIfAbsent`. E01..E04 đã ghi ở lần trước, khi replay từ đầu chỉ gặp lại cùng ID/payload nên không thêm bản thứ hai. E06..E09 được thêm trong lần xử lý tiếp theo.

Trong sản phẩm thật, một `LinkedHashMap` trên heap **không bền vững** qua crash JVM. Cần một event ledger/DB hoặc state store có unique constraint và transaction/restore tương thích. Demo này giữ object publisher sống qua “tạo lần xử lý thứ hai” để mô phỏng một sink bên ngoài.

### 9.5. Vì sao chunk-level không cộng trùng sau replay?

Mỗi chunk được định danh bằng `chunkId` và có danh sách canonical rows bất biến. Lần retry cùng source snapshot tạo cùng nội dung chunk, `putIfAbsent` coi là no-op. Nếu cùng chunk ID nhưng nội dung khác, chương trình fail thay vì im lặng ghi đè.

Trong hệ thật cần key đủ phạm vi, ví dụ `(runId, sourcePartitionId, chunkRange, ruleVersion)`; riêng `chunkId=0` không đủ khi có nhiều partitions/runs. Cũng cần commit winner/fencing cho **hai attempts đồng thời**, không chỉ một map trong một luồng.

### 9.6. Vì sao job-level không xuất hiện trước khi đủ nguồn?

`JobPublisher` chỉ chuyển pointer tới R42 khi số source records đã xử lý bằng kích thước nguồn đã biết. Trong ví dụ source là `List.of` hữu hạn nên việc “đủ nguồn” dễ kiểm tra.

Trong production, phải dựa vào **manifest/source cut, tập partitions expected, row counts, rule/version validations và commit status**. Không chỉ tin số records do một worker đếm được, bởi worker có thể chưa hề thấy một partition bị mất. `AtomicReference` chỉ là atomic pointer **trong một JVM**, không phải publication pointer bền vững của object store/database.

### 9.7. Phép so sánh về tính đúng, không phải benchmark hiệu năng

Ba cách cùng đạt **8 CAPTURED/325000 VND** khi replay hoàn tất. Nhưng từ đó **không thể suy** chúng có cùng latency, throughput, RAM, độ tin cậy hoặc chi phí trên storage thực.

Nếu run bị ngắt ở vị trí 4 và **không bao giờ hoàn tất**, record/chunk publisher có thể tiếp tục để lộ partial results (theo contract), trong khi job publisher không lộ R42. Nếu đã có một snapshot R41, job-level reader có thể vẫn dùng **R41 hoàn chỉnh** thay vì thấy “0 doanh thu”. Con số 0 trong chương trình chỉ có nghĩa **không có rows mới của R42 đang được publish trong mô phỏng**.


## 10. Chứng minh tính đầy đủ trước khi công bố toàn công việc

### 10.1. Queue trống không có nghĩa nguồn đã đầy đủ

Một worker báo hết công việc trong queue chưa chứng minh:

- Tất cả source partitions đã được khám phá và phân công.
- Tất cả source offsets đến điểm chốt đã được xử lý.
- Không có chunk hoặc task attempt đang retry.
- Không còn event hợp lệ ở durable retry topic.
- Không có file nguồn bị bỏ sót trong manifest.
- Không còn record bị quarantine cần điều tra hoặc có chính sách rõ.
- Không có business revision chưa được cập nhật.

Để publish **job-level final**, cần một **source cut** và bằng chứng đầy đủ tương ứng, không dựa trên cảm giác “worker đã dừng”.

### 10.2. Nguồn batch có snapshot và manifest

Ví dụ metadata của một run:

~~~yaml
runId: R42
sourceSnapshot: S2026-11-29
schemaVersion: v3
ruleVersion: v5
referenceSnapshot: customers-C17
expectedSourceParts: 3
expectedSourceRows: 9000000
outputMode: snapshot-replacement
~~~

Mỗi worker gửi kết quả kiểm chứng:

~~~text
partition=part-0001
acceptedAttempt=R42:P1:A3
rowsRead=3000000
rowsAccepted=2935000
rowsFiltered=64000
rowsQuarantined=1000
outputUri=staging/R42/P1-A3
outputHash=...
~~~

Nếu policy phân nhóm records vào các nhánh **loại trừ nhau và đầy đủ**, phải có:

\[
rowsRead=rowsAccepted+rowsFiltered+rowsQuarantined.
\]

Với `3\,000\,000` bản ghi: \(2\,935\,000+64\,000+1\,000=3\,000\,000\).

Không suy `outputRows=rowsAccepted` khi phép join/`flatMap` có thể sinh nhiều rows từ một input hoặc phép aggregation gom nhiều input về một output.

Một job được coi đủ khi **tập logical input partitions** hoàn tất theo source manifest, mỗi partition chỉ có **một attempt hợp lệ được chọn**, và các bất biến đầu vào/đầu ra khớp.

### 10.3. Streaming có source cut nhưng không có “hết nguồn” vĩnh viễn

Trong streaming, một snapshot có thể chốt theo mốc:

~~~text
checkpoint C42
    payments partition 0 -> nextOffset 1060
    payments partition 1 -> nextOffset 2075
    stateVersion C42
    ruleVersion v5
~~~

Đây là mô hình minh họa. **Final theo source cut C42** không đồng nghĩa final cho mọi events sẽ đến sau. Cũng không đồng nghĩa final theo một cửa sổ event time nếu dữ liệu có lateness/correction.

Cần phân biệt:

1. **Đầy đủ source cut:** mọi input đến các offsets/manifest đã chốt.
2. **Đầy đủ cửa sổ:** thỏa window trigger, watermark và late policy.
3. **Đầy đủ kỳ báo cáo:** thỏa reporting contract về mọi nguồn, business revisions và sự kiện điều chỉnh.

### 10.4. Dedup, business revision và output cardinality

Một `eventId` có thể được giao lại nhiều lần nhưng chỉ tạo **một effect**. Trong CDC, hai events với cùng paymentId nhưng revision khác nhau có thể là một business correction hợp lệ; phải rút before và cộng after, không đếm hai snapshots như hai khoản thu.

Nếu 1 fact join với 3 dimension rows hợp lệ, có thể sinh 3 output rows. Nếu hợp đồng yêu cầu join 1:1, đây có thể là **lỗi nhân bản**. Chỉ so tổng row count hoặc byte size không đủ; phải đối soát **grain và tính duy nhất theo khóa**.

## 11. Công bố qua database, file và object storage

### 11.1. Database transaction định nghĩa atomicity trong DB

Một chunk có thể được ghi trong một transaction:

~~~sql
-- Pseudocode: cú pháp upsert/lock tùy DB.
BEGIN TRANSACTION;

-- Validate unique(run_id, chunk_id, logical_record_id).
-- Insert/upsert mọi row thuộc chunk.
-- Check constraints và metadata trong phạm vi DB.

COMMIT;
~~~

Nếu một writer thực tế chia chunk thành 10 HTTP requests mà mỗi request tự commit, **chunk không còn là một đơn vị publication atomic**, dù chương trình chỉ gọi nó là “batch 1000 records”.

Với snapshot toàn job, có thể **stage toàn bộ rows** dưới `run_id=R42`, validate đầy đủ, rồi cập nhật **một active version pointer** trong DB transaction. Reader lấy `active_run_id` một lần và dùng chính version ấy cho toàn báo cáo.

### 11.2. Schema tối giản cho versioned report

~~~sql
CREATE TABLE report_versions (
    report_name       VARCHAR(100) NOT NULL,
    run_id            VARCHAR(100) NOT NULL,
    status            VARCHAR(30) NOT NULL,
    source_snapshot   VARCHAR(100) NOT NULL,
    rule_version      VARCHAR(50) NOT NULL,
    expected_parts    BIGINT NOT NULL,
    committed_parts   BIGINT NOT NULL,
    PRIMARY KEY (report_name, run_id)
);

CREATE TABLE active_reports (
    report_name   VARCHAR(100) PRIMARY KEY,
    active_run_id VARCHAR(100) NOT NULL
);

CREATE TABLE report_rows (
    run_id      VARCHAR(100) NOT NULL,
    group_key   VARCHAR(200) NOT NULL,
    count_value BIGINT NOT NULL,
    total_vnd   BIGINT NOT NULL,
    PRIMARY KEY (run_id, group_key)
);
~~~

Publication protocol:

~~~text
Transaction:
  ASSERT R42.status == VALIDATED
  ASSERT R42.committed_parts == R42.expected_parts
  ASSERT active_reports[report] == R41
  SET active_reports[report] = R42
COMMIT

Reader:
  PIN active_run_id once
  SELECT rows WHERE run_id = pinned_run_id
~~~

Thao tác chuyển con trỏ cần **compare-and-set/transaction** trong DB thực để tránh hai publishers cạnh tranh. Một constraint trên `run_id` **không tự chứng minh** có đủ mọi partitions hay đúng tiền.

### 11.3. File và object store: staging và immutable manifest

~~~text
staging/R42/part-0000.tmp
staging/R42/part-0001.tmp
staging/R42/part-0002.tmp

verify size, checksum, row counts, source coverage
finalize immutable parts
write manifest-R42.json
atomically/conditionally publish active-manifest -> R42
~~~

Reader **không** quét staging hoặc lấy mọi file mang tiền tố R42. Nó phải đọc manifest **đã commit**, dùng đúng các URI/bytes/revisions được tham chiếu.

`Files.move(..., ATOMIC_MOVE)` chỉ có tác dụng trong điều kiện filesystem/provider hỗ trợ cho **một thao tác move**, không tạo transaction nhiều files hay bảo đảm durability đa hệ thống. Trên object store, rename có thể là copy+delete; vì vậy thường dùng **immutable objects + conditional manifest/pointer publish** theo consistency contract của provider.

### 11.4. Directory listing không phải tín hiệu hoàn tất

Một consumer chỉ thấy:

~~~text
R42/part-0000.csv
R42/part-0001.csv
~~~

Không thể suy từ đó rằng job đã đủ ba parts. Một worker có thể đang chạy chậm hoặc chết trước khi ghi part thứ ba. Ngay cả nếu directory listing luôn nhất quán, danh sách có hai files **không chứng minh** expected count là hai.

Manifest cần metadata như **expected parts, winning attempts, hashes, source cut, rule/schema/reference versions, validation status, output revision**. “Thư mục đã im lặng 30 giây” không phải commit protocol an toàn.

### 11.5. Nhiều sink không chia sẻ transaction

Nếu job ghi đồng thời data lake, database và HTTP notification, một DB transaction không bao phủ các hệ còn lại. Có thể cần:

- **Outbox/inbox với idempotent consumers** cho event thông báo.
- **Versioned outputs ở mỗi sink** và metadata để consumer đọc cùng epoch.
- **Transactional sink** trong phạm vi engine/DB hỗ trợ.
- **Compensating changes** hoặc reconciliation khi không có transaction chung.

Không hứa “atomic publication tới mọi consumer ở mọi hệ” trừ khi đã định nghĩa và kiểm chứng transaction/visibility protocol cấp hệ thống.

## 12. Batch, micro-batch và cửa sổ sự kiện

### 12.1. Batch snapshot có nguồn hữu hạn

Trong batch, một cách tổ chức hợp lý:

~~~mermaid
flowchart TD
    A["Immutable source snapshot"] --> B["Compute partitions"]
    B --> C["Durable staging"]
    C --> D["Verify source coverage/count/sum"]
    D --> E{"All expected parts valid?"}
    E -->|No| F["Retry/fail; published version unchanged"]
    E -->|Yes| G["Commit winning attempts + manifest"]
    G --> H["Switch active report version"]
    H --> I["Reader sees complete snapshot"]
~~~

Nếu 2/3 partitions đã stage đúng, worker có thể chỉ tính lại partition thứ ba, **không cần lộ hai parts đầu cho consumer**. Staging phục vụ khôi phục nội bộ; publication boundary phục vụ tính nhất quán của người đọc.

### 12.2. Micro-batch không phải event-time window

Một micro-batch 5 giây có thể chứa events thuộc 10:00, 10:01 và 10:04 UTC do input đến sai thứ tự. Công bố micro-batch hoàn tất chỉ nói **những deliveries trong lô này** đã được commit, không bảo đảm tất cả records của cửa sổ 10:00 đã đến.

Một cửa sổ event time có thể nhận dữ liệu từ **nhiều micro-batches** và có thể thay đổi vì late events. Nếu consumer yêu cầu KPI final theo phút, phải dựa trên window trigger/allowed lateness và correction policy.

### 12.3. Incremental aggregate theo revision

Một bảng báo cáo có thể công bố sớm:

~~~text
revision R1: A/day total=100000 status=PROVISIONAL
revision R2: A/day total=150000 status=PROVISIONAL
revision R3: A/day total=200000 status=FINAL
~~~

Đây là **ba giá trị tổng thay thế**, không phải ba khoản thu để cộng thành 450000. Reader phải lấy revision phù hợp và pin snapshot nếu cần nhất quán giữa các nhóm.

Ngược lại, nếu xuất **delta**:

~~~text
changeId C01: A/day delta=+100000
changeId C02: A/day delta= +50000
changeId C03: A/day delta= +50000
~~~

reader phải áp dụng mỗi change ID **tối đa một lần**. Output mode phải rõ: **snapshot/upsert** hay **delta/changelog**, không tự trộn.

### 12.4. Event time, watermark và công bố final

E03 xảy ra lúc 10:00:20 UTC, dù được nhận vào lúc 10:03 vẫn thuộc minuteStartUtc=10:00. Watermark hỗ trợ tiến triển event time nhưng **không chứng minh tuyệt đối không còn late events**.

Một output có thể **final tại checkpoint C42** nhưng bị **supersede khi có correction hợp lệ** theo contract. Vì vậy `FINAL` phải đi kèm phạm vi source cut/window policy/revision chứ không ngầm có nghĩa “không bao giờ sửa lại”.

### 12.5. Session window có thể làm đổi group identity

Một event muộn có thể nối hai session cũ thành một session mới, tùy inactivity-gap policy. Nếu các session cũ đã publish, phải **retract/supersede** chúng và **upsert phiên hợp nhất**. Nếu chỉ append thêm session mới, consumer có thể đếm cả hai cũ lẫn mới.

Khi yêu cầu báo cáo không có provisional sessions, có thể hoãn publication tới thời điểm hoàn tất đủ theo policy; nếu cần dashboard nhanh, chọn **versioned incremental publication** và chấp nhận corrections.


## 13. CDC UPDATE/DELETE và ranh giới của một thay đổi nghiệp vụ

### 13.1. Một business change có thể sửa hai GroupKeys

Payment P1 ở revision 1 thuộc **A/10:00, 50000 VND**. Revision 2 chuyển thành **B/10:01, 80000 VND**:

~~~text
Rút from A@10:00:
    count -= 1
    sum   -= 50000

Áp dụng to B@10:01:
    count += 1
    sum   += 80000
~~~

Nếu công bố hai rows độc lập, reader có thể thấy **A đã trừ nhưng B chưa được cộng**. Điều này có thể chấp nhận ở một **changelog có revision/commit group**, nhưng sai khi người đọc được hứa một snapshot luôn nhất quán. Publication unit lúc này phải bao **đủ thay đổi của một business operation**, hoặc reader phải tái tạo bản chốt theo commit marker.

### 13.2. Logical record có thể gồm nhiều physical rows

“Công bố theo bản ghi” phải xác định **bản ghi logic**. Một nghiệp vụ chuyển tiền có thể phát sinh hai bút toán debit/credit. Một event CDC UPDATE có thể sinh retract-before và apply-after. Không được công bố từng dòng vật lý như hai transaction độc lập nếu hợp đồng yêu cầu **hai vế cùng tồn tại**.

Nếu database hỗ trợ, có thể dùng một transaction cho tất cả rows của logical event. Với changelog, có thể dùng một `changeGroupId` và commit marker để consumer chỉ coi group là hoàn chỉnh khi tất cả parts có mặt.

### 13.3. Định danh theo đúng đơn vị

| Định danh | Phạm vi | Công dụng |
| --- | --- | --- |
| `eventId` | Một sự kiện canonical | Dedupe delivery lặp |
| `paymentId + businessRevision` | Một business state/change | Ordering của UPDATE/DELETE |
| `GroupKey + outputRevision` | Một phiên bản tổng hợp | Upsert/retract |
| `runId + sourcePartitionId` | Một logical input part | Chọn đúng một result |
| `runId + sourcePartitionId + attemptId` | Một lần xử lý cụ thể | Audit/fencing retry |
| `manifestVersion` | Một snapshot đã công bố | Reader pin version/rollback |

Nếu dùng `accountId + minute` làm dedup key cho **từng khoản thu**, hai giao dịch thật cùng group có thể bị loại nhầm. Nếu tạo UUID mới mỗi lần retry cùng một delta, sink khó nhận ra duplicate effect.

### 13.4. Snapshot replacement khác changelog

**Snapshot replacement:**

~~~text
R41: A=50000, B=0
R42: A=0, B=80000
~~~

Reader chỉ dùng **R42**, không cộng R41 vào R42.

**Changelog:**

~~~text
C101: A delta=-50000
C102: B delta=+80000
commitGroup=G42: cả hai changes được chốt
~~~

Reader phải áp dụng mỗi `changeId` đúng một lần và tuân `commitGroup` nếu cần snapshot nhất quán tức thời. Hai HTTP requests gửi theo thứ tự không tự tạo transaction giữa hai rows.

## 14. Phân tán, retry và stale publisher

### 14.1. Hai attempts của một source partition

Khi coordinator timeout, attempt A có thể còn chạy lúc attempt B được sinh ra:

~~~text
Attempt A:
    part-002 -> staging/R42/part-002-A
    coordinator timeout

Attempt B:
    part-002 -> staging/R42/part-002-B
    coordinator nhận success
~~~

Nếu reducer gộp **cả hai** như hai nguồn khác nhau, count/sum bị **nhân đôi**. Cần chọn một `commit winner`/fencing và manifest chỉ tham chiếu một output của logical source partition.

### 14.2. Partition, worker và output part là các đơn vị khác nhau

Một run có thể có 100 input partitions, 8 workers, 25 output files sau compaction và **một manifest cuối**. Thay số workers không được làm đổi identity nguồn hoặc tạo hai bản kết quả cuối cho cùng partition. Compaction/merge cần giữ count/sum và grain đúng.

### 14.3. Straggler và hot key

Nếu 99/100 partitions đã xong còn một partition nóng cần 30 phút:

- **Job-level:** hoãn publish tới khi partition cuối đủ theo contract.
- **Chunk-level:** có thể để consumer thấy 99/100 phần đã chốt, phải gắn `PARTIAL`.
- **Record-level:** stream vẫn phát được, nhưng toàn kỳ chưa thể ghi `FINAL`.

Nhiều workers không chắc tăng tốc một hot key có yêu cầu single-owner/DB row lock. Có thể pre-aggregate/two-stage merge nếu giữ đúng dedup và associative combine.

### 14.4. Rebalance và fencing

Worker X có thể mất quyền sở hữu, worker Y restore state và tiếp tục. Nếu X tỉnh dậy sau timeout rồi ghi output, nó có thể overwrite version mới. Cần:

1. Ownership epoch/fencing token.
2. Sink conditional write hoặc commit winner theo epoch.
3. State/source offsets/timers khôi phục nhất quán.
4. Writer cũ bị từ chối hoặc staging của nó không được manifest tham chiếu.
5. Đối soát theo source partitions và output revisions.

`synchronized` trong JVM X **không** ngăn JVM Y ghi cùng sink.

### 14.5. Data locality, residency và quyền đọc

Manifest chỉ nên tham chiếu output parts bền vững, có thể đọc bởi consumer được chỉ định, với ACL/encryption/retention tương thích. Nếu các parts ở nhiều vùng, publication còn cần xét network cost, consistency và data residency. Không ghi payload tài chính nhạy cảm vào logs chỉ để debug.

## 15. Đánh đổi latency, chi phí và bộ nhớ

### 15.1. Đếm số lần công bố không đồng nghĩa đếm bytes đã ghi

Gọi \(N\) là số source rows, \(C\) là chunk size. Số chunks một partition có \(N_p\) records là:

\[
chunks_p=\left\lceil\frac{N_p}{C}\right\rceil.
\]

- Record-level có thể cần gần số output records lần commit/publication.
- Chunk-level có thể giảm số commits xuống gần số chunks.
- Job-level vẫn phải **ghi tất cả parts ở staging**, nhưng có thể chỉ cần **một active-pointer switch** để publish một version.

**Không được suy job-level ghi O(1) bytes** — chỉ *publication metadata update* có thể nhỏ.

### 15.2. Chunk quá nhỏ hoặc quá lớn

Một triệu rows, nếu mỗi row một DB transaction thì overhead lớn. Chunk 1000 rows có thể giảm số transactions xuống khoảng 1000 nếu một chunk thật sự được commit trong một transaction.

Chunk quá lớn có thể giữ lock, memory hoặc WAL quá lâu, gây timeout, GC, replay tốn kém. Chọn theo benchmark **per-chunk latency, peak RAM, lock wait, WAL/IOPS, sink QPS và p99**, không mặc định lớn hơn là tốt.

### 15.3. Job-level không yêu cầu giữ cả job trong heap

Có thể stream input, ghi partials vào disk/object storage/DB staging, giữ metadata và aggregate state có cận. Ngân sách khái niệm:

\[
M\approx M_\text{runtime}
+M_\text{input buffers}
+M_\text{aggregate state}
+M_\text{output buffers}
+M_\text{inflight queue}.
\]

Queue giới hạn số records **không giới hạn số bytes** nếu payload không có cận kích thước; cần limits cho record size, bytes in flight, tasks/concurrency và staging storage.

### 15.4. Backpressure vẫn cần ở mọi ranh giới

Nguồn tạo 12000 events/s nhưng sink chỉ commit 9000 events/s. Backlog tăng:

\[
12000-9000=3000\ \text{events/s},
\]

tức **180000 events trong một phút** nếu điều kiện không đổi. Tăng chunk hoặc chuyển toàn job **không tự làm tăng sink throughput**. Phải dùng bounded queues, pause/pull nguồn, durable broker/spool, batch I/O, retries có backoff+jitter và đo source lag/retention.

Không được bỏ event CAPTURED hợp lệ rồi công bố báo cáo thiếu như FINAL.

### 15.5. Giữ snapshot cũ khi run mới thất bại

Với job-level, nếu R42 fail, **R41 vẫn có thể là snapshot active**. Điều này tốt cho consistency nhưng có rủi ro **freshness**: dashboard phải hiển thị rõ version/as-of time, không ngầm giả R41 là dữ liệu của R42. Staging R42 cần cleanup có điều kiện, không xóa parts còn được retry/manifest/reader tham chiếu.


## 16. Chọn ranh giới theo hợp đồng đầu ra

### 16.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Chốt output contract"] --> B{"Consumer chấp nhận partial?"}
    B -->|Không| C["Snapshot toàn job/kỳ hoặc transaction đủ phạm vi"]
    B -->|Có| D{"Cần latency gần mỗi event?"}
    D -->|Có| E["Record-level + stable ID + revision"]
    D -->|Không| F["Chunk-level + atomic chunk commit"]
    C --> G["Staging + validate + active pointer"]
    E --> H["Idempotent upsert/changelog"]
    F --> I["Chunk ID + winner + completeness"]
    G --> J["Inject crash, replay và đối soát"]
    H --> J
    I --> J
    J --> K{"Correctness, latency, cost đạt?"}
    K -->|Không| L["Điều chỉnh boundary/contract/sink"]
    K -->|Có| M["Canary rollout + monitoring"]
~~~

Đầu tiên phải hỏi **consumer được phép nhìn thấy gì**, sau đó mới chọn cách flush/chia tasks. Với một business change cần hai hàng nhất quán, “record-level” có thể phải là **logical transaction**, không phải từng dòng vật lý.

### 16.2. Ma trận lựa chọn

| Kịch bản | Ranh giới thường nên đánh giá trước | Kiểm chứng bắt buộc |
| --- | --- | --- |
| Canonical append event có stable eventId | Bản ghi | Unique ID, replay và durable commit |
| Dashboard thời gian thực chấp nhận số tạm | Bản ghi/khối | Provisional/final, upsert/retract |
| Sink yêu cầu batch writes, consumer chấp nhận partial | Khối | Atomic chunk commit, chunk identity |
| Báo cáo doanh thu cuối ngày | Toàn job | Source cut, all parts, reconciliation |
| Feature export cho một lần train ML | Toàn job | Immutable snapshot và manifest |
| CDC UPDATE đổi từ A sang B | Transaction/commit group | Two-key consistency |
| Session window có early results | Changelog bản ghi/khối | Retract/supersede sessions |
| HTTP notification theo event | Logical record | Idempotency key, unknown commit |
| Multi-sink release | Versioned publication protocol | Consistency/failure behavior giữa sinks |
| Xuất file lớn, cần resume từ chunks | Chunk staging + job-level publish | Không lộ staging làm final |

**Có thể kết hợp nhiều ranh giới**: xử lý/checkpoint **theo chunk** để tiết kiệm thời gian phục hồi, nhưng **chỉ công bố toàn job**. Không có mâu thuẫn vì **durability/progress boundary** khác **visibility boundary**.

### 16.3. Quy trình triển khai từng bước

1. **Xác định người đọc và output mode:** append, delta, upsert, snapshot; partial có được phép không?
2. **Chốt grain và nguồn:** eventId, business revision, GroupKey, event time, currency và source cut.
3. **Tạo oracle tuần tự:** đối soát count/sum từng group trước khi song song hóa.
4. **Chọn logical publication unit:** record, chunk hoặc run; identity và scope rõ ràng.
5. **Thiết kế staging:** không để reader nhìn nhầm dữ liệu chưa publish.
6. **Thiết kế atomic commit theo sink:** transaction, immutable parts/manifest, conditional pointer, fencing.
7. **Thiết kế retries:** duplicate event/attempt không được nhân effect; timeout sau commit không làm hỏng output.
8. **Định nghĩa completeness:** expected logical partitions, source positions, counts/checksums và error routing.
9. **Xử lý stateful corrections:** UPDATE/DELETE, late event, window/session merge.
10. **Định nghĩa reader contract:** pin version, không quét staging, xử lý PROVISIONAL/FINAL.
11. **Đặt ngân sách tài nguyên:** in-flight bytes, chunk size, staging retention, sink QPS, source lag.
12. **Inject lỗi và canary:** crash trước/sau commit, missing parts, stale writers, checksum mismatch; chỉ publish khi validation đạt.

## 17. Kiểm thử, bất biến và observability

### 17.1. Những bất biến cần giữ

**Bất biến 1 — Đúng nguồn:** `9 source records = 8 CAPTURED + 1 FAILED` trong dữ liệu mẫu.

**Bất biến 2 — Đúng tổng:**

\[
\sum_{\text{canonical CAPTURED}}amountVnd
=\sum_{\text{final groups}}totalVnd=325000.
\]

**Bất biến 3 — Đúng từng khóa:** A/10:00=(2,150000), B/10:00=(2,110000), A/10:01=(2,50000), B/10:01=(2,15000). Chỉ kiểm grand total có thể bỏ sót chuyển nhầm giữa các group.

**Bất biến 4 — Partial không giả final:** output theo record/chunk giữa job phải được gắn phạm vi/source cut/status phù hợp.

**Bất biến 5 — Record replay idempotent:** cùng eventId/payload không sinh thêm effect.

**Bất biến 6 — Chunk replay idempotent:** cùng logical chunk chỉ một committed result trong một run.

**Bất biến 7 — Job snapshot nhất quán:** reader pin một run/version; không trộn rows R41 và R42 trong một logical read.

**Bất biến 8 — Complete source:** không publish full run nếu thiếu expected source partitions/offsets hoặc có validation failure ngoài policy.

**Bất biến 9 — Source/state/sink recoverable:** crash sau sink trước ACK không double-apply; crash trước durable stage không mất event sau replay.

**Bất biến 10 — Output mode đúng:** các snapshots không được cộng như deltas, deltas cần unique change IDs.

**Bất biến 11 — Corrections đúng:** UPDATE/DELETE/rút thêm theo revision và ranh giới nhất quán.

**Bất biến 12 — Event time ổn định:** retry không tự chuyển event sang window processing time.

**Bất biến 13 — Retention đủ:** nguồn, dedup ledger, checkpoint, staging và active/rollback versions được giữ theo RTO/replay policy.

**Bất biến 14 — Bounded resources:** buffers, in-flight chunks, staging bytes, sink calls và source lag có ngưỡng rõ.

### 17.2. Ma trận kiểm thử

| Kịch bản | Kỳ vọng | Lỗi cần bắt |
| --- | --- | --- |
| Crash sau bốn source records | Record visible 4/260000 | Thiếu record đã commit |
| Cùng cut, chunk size 3 | Chunk visible 3/220000 | Lộ chunk chưa đầy |
| Cùng cut, toàn run | R42 chưa visible | Publish quá sớm |
| Replay record từ đầu | Final 8/325000 | Double record effect |
| Replay chunk từ đầu | Final 8/325000, 3 chunks | Double partial output |
| Replay toàn run | Một R42, final 8/325000 | Trùng version |
| Chunk chứa FAILED | Chunk nguồn vẫn hoàn tất | Nhầm chunk size theo CAPTURED |
| Source thiếu một partition | Không publish final | False completeness |
| Hai attempts cùng input partition | Một commit winner | Merge gấp đôi |
| One-to-many join | Fan-out theo contract | Nhân bản fact ngoài ý muốn |
| Timeout sau sink commit | Retry không thêm effect | Unknown commit |
| Crash sau staging trước pointer | Active version cũ | Reader quét staging |
| Pointer đã commit, client timeout | Retry no-op/conditional | Ghi trùng version |
| Reader nhiều queries giữa lúc publish | Một pinned run | Version skew |
| Snapshot revision R2 sau R1 | Thay thế, không cộng | Double-reporting |
| CDC đổi A thành B | Nhất quán theo revision | Half-correction |
| Late event thuộc window cũ | Upsert/retract đúng policy | Group sai theo processing time |
| Session merge | Supersede phiên cũ | Đếm cả cũ và mới |
| Rebalance old/new writer | Epoch/fencing hợp lệ | Stale overwrite |
| Nhiều chunks in-flight | Memory/bytes có cận | OOM |
| Sink chậm hơn nguồn | Backpressure và lag quan sát | Backlog vô hạn |
| Part file hỏng checksum | Không publish final | Manifest trỏ output lỗi |
| Staging cleanup | Không xóa part đang dùng | Reader lỗi sau publish |
| FINAL nhưng không rõ source cut | Từ chối/cảnh báo | Không audit được |

### 17.3. Quy trình kiểm thử có tiêm lỗi

1. Pin snapshot `S1` chứa chín records, cùng schema/rule/reference version.
2. Tạo oracle tuần tự từ canonical events.
3. Với từng publication mode, inject crash sau số source records **0, 2, 4, 8, 9**.
4. Kiểm tra **visible rows và status trước retry**.
5. Reprocess cùng source snapshot nhiều lần; không nhân output.
6. Inject timeout sau durable sink write nhưng trước ACK; idempotency giữ count/sum.
7. Cho hai task attempts cùng input part chạy song song; chỉ một attempt thắng.
8. Làm thiếu một part hoặc sai checksum; toàn job không chuyển active pointer.
9. Inject CDC correction đổi hai groups, kiểm tra commit/retract/revision.
10. Cho reader pin R41 trong lúc publisher chuyển R42; reader không được trộn hai versions.
11. Rebalance keyed owner; verify fencing và checkpoint/source positions.
12. Đo latency, resource, lag và đối soát theo eventId/GroupKey/outputVersion trước go-live.

**Stress test không chứng minh atomicity bằng cách “không thấy lỗi”.** Cần chủ động tạo lỗi tại các ranh giới **durable write → validation → commit → visible pointer → ACK**.

### 17.4. Metrics vận hành

| Metric | Dùng để biết |
| --- | --- |
| `records_in/accepted/filtered/quarantined` | Phạm vi input/routing |
| `expected_partitions/committed_partitions` | Run đã đầy đủ chưa |
| `source_cut / output_revision` | Report đại diện dữ liệu nào |
| `staging_bytes/staging_age` | Chi phí và rác staging |
| `published_run_id/published_at` | Version active và độ mới |
| `publication_status/completeness` | PARTIAL hay FINAL |
| `record_commit_latency` | Độ trễ record-level |
| `chunk_commit_duration/chunk_size` | Hiệu năng chunk-level |
| `job_end_to_publish_latency` | Validation và release delay |
| `manifest_validation_failures` | Part thiếu/hỏng |
| `duplicate_attempts/fencing_rejections` | Retry/ownership |
| `dedup_hits/business_revision_conflicts` | Replay/corrections |
| `sink_timeout_after_write` | Ambiguous result |
| `source_lag/queue_bytes/inflight_chunks` | Backpressure |
| `heap_peak/RSS/GC/spill_bytes` | Resource budget |
| `reconciliation_mismatch_by_group` | Sai KPI không ném exception |
| `reader_version_skew` | Đọc lẫn phiên bản |

Không ghi toàn bộ payload thanh toán vào logs nếu không cần; chỉ lưu ID đã bảo vệ, run/partition/attempt/offset và metadata hỗ trợ kiểm chứng theo chính sách truy cập.

## 18. Bài tập vận dụng và tổng kết

**Bài 1 — Crash cut.** Đã xử lý E01=100000, E02=70000, E03=50000, E04=40000 rồi crash. Record-level đã công bố bao nhiêu?

**Đáp án:** 4 CAPTURED, **260000 VND**, giả sử mỗi effect record đã commit và output visible.

**Bài 2 — Chunk size.** Vẫn crash sau E04, chunk size=3 source records. Chunk-level đã công bố bao nhiêu?

**Đáp án:** Chỉ chunk đầu E01–E03: 3 CAPTURED, **220000 VND**. E04 thuộc chunk chưa hoàn tất.

**Bài 3 — Toàn job.** R42 cần đủ 9 source records, crash ở vị trí 4. Được xem R42 là FINAL chưa?

**Đáp án:** Chưa. Reader vẫn thấy R41 hoặc chưa có snapshot mới của run R42.

**Bài 4 — Một phần nguồn.** 9/10 expected source partitions đã xong, một worker mất heartbeat. Có được công bố full job không?

**Đáp án:** Không. Phải hoàn tất/khôi phục partition còn thiếu hoặc theo chính sách báo cáo partial có đánh dấu rõ.

**Bài 5 — Duplicate attempts.** Hai workers đều ghi output của part-002 sau retry. Reducer gộp cả hai có hợp lệ không?

**Đáp án:** Không. Phải chọn **một committed attempt** cho một logical source partition.

**Bài 6 — Snapshot vs delta.** Dashboard có ba tổng A/day R1=100000, R2=150000, R3=200000. Có cộng ra 450000 không?

**Đáp án:** Không khi đó là **tổng thay thế**; chọn revision hợp lệ mới nhất, ví dụ 200000.

**Bài 7 — Delta retry.** ChangeId C01 mang +100000 gửi hai lần. Consumer nên áp dụng mấy lần?

**Đáp án:** Một lần theo idempotency ledger, không cộng thành 200000.

**Bài 8 — Atomic chunk.** 1000 rows ghi bằng 10 requests autocommit. Có atomic publication cho cả chunk không?

**Đáp án:** Không. Reader có thể nhìn thấy phần đầu trước khi 1000 rows hoàn tất.

**Bài 9 — Directory listing.** Folder có 2 files, liệu đủ chứng minh đó là toàn bộ output của run?

**Đáp án:** Không. Cần expected parts và manifest/commit marker, validation.

**Bài 10 — Pin version.** Reader lấy R41 cho query A nhưng lấy lại R42 cho query B. Nguy cơ gì?

**Đáp án:** **Version skew**. Cần pin một run cho toàn logical report read.

**Bài 11 — CDC.** P1 từ A/10:00 50000 chuyển sang B/10:01 80000. Nếu chỉ rút khỏi A rồi crash, hậu quả?

**Đáp án:** Reader thấy trạng thái **nửa cập nhật**; cần transaction/changelog commit group/versioned snapshot.

**Bài 12 — Window time.** Event xảy ra 10:00 nhưng nằm trong micro-batch chạy lúc 10:03. Nhóm nào đúng?

**Đáp án:** 10:00 nếu KPI nhóm theo event time. Micro-batch không thay đổi event time.

**Bài 13 — Session merge.** Event muộn gộp hai phiên đã publish. Có thể giữ hai phiên cũ cùng phiên mới như final không?

**Đáp án:** Không nếu yêu cầu tập phiên cuối đúng. Cần retract/supersede phiên cũ.

**Bài 14 — Atomic move.** `ATOMIC_MOVE` một file có tự commit atomically 20 files và DB rows không?

**Đáp án:** Không. Một move có phạm vi/điều kiện của filesystem, không là transaction nhiều hệ.

**Bài 15 — Backpressure.** Nguồn 12000 events/s, sink 9000 events/s. Backlog tăng bao nhiêu sau 60 giây?

**Đáp án:** **180000 events** nếu tải và năng lực không đổi.

**Bài 16 — Staging.** Chunk outputs đã được ghi nhưng job validation fail. Có được reader quét staging để làm báo cáo FINAL?

**Đáp án:** Không. Ranh giới công bố chưa đạt; phải giữ version active trước đó.

**Bài 17 — Đúng theo khóa.** A đúng 200000, B đúng 125000. Nếu kết quả A=190000, B=135000, grand total vẫn 325000. Có đạt không?

**Đáp án:** Không. Có lỗi **phân nhóm**. Phải so từng GroupKey và input identities.

**Bài 18 — Kết hợp boundary.** Báo cáo quyết toán cuối ngày cần snapshot đầy đủ, nhưng worker muốn checkpoint mỗi 10000 records. Có mâu thuẫn không?

**Đáp án:** Không. Có thể **checkpoint/stage theo chunk**, nhưng **công bố toàn job** sau validation.

---

**Ghi nhớ:** **Ranh giới công bố** là thời điểm **người đọc được phép sử dụng một kết quả**, không đồng nghĩa code đã xử lý xong, buffer đã flush hay offset đã ACK. Chọn **bản ghi** khi dữ liệu tăng dần được chấp nhận và có ID/idempotency; chọn **khối** khi chấp nhận partial theo chunk và có atomic chunk commit; chọn **toàn công việc** khi cần snapshot hoàn chỉnh theo **source cut → staging → validation → commit winner → manifest/version pointer → publication**. Dù chọn cách nào, phải xử lý replay, UPDATE/DELETE, late events, distributed ownership, backpressure và đối soát để dữ liệu **nhìn thấy được là đúng theo contract**.
